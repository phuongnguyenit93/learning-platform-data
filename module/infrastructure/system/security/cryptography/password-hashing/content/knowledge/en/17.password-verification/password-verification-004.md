# Recompute với salt: xác minh mật khẩu bằng chính tham số đã lưu

## 1. Bài toán: kiểm tra mật khẩu mà không lưu mật khẩu rõ

Trong chương **Xác minh mật khẩu**, bài **“Recompute với salt”** giải thích cơ chế cốt lõi của đăng nhập dựa trên password hashing: khi người dùng nhập mật khẩu ứng viên, hệ thống **tính lại hàm password hashing với salt và các tham số của bản ghi đã lưu**, sau đó đối chiếu kết quả theo phương pháp an toàn.

Điểm dễ nhầm nhất là hai thao tác trông rất giống nhau nhưng có yêu cầu trái ngược:

- **Tạo password hash mới:** sinh **salt ngẫu nhiên mới** rồi tính password KDF với bộ tham số chính sách hiện hành.
- **Xác minh một password hash đã lưu:** sử dụng **đúng salt và tham số vốn gắn với hash đó**. **Không sinh salt mới** để đem kết quả vừa tạo so với digest cũ.

Trong module **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING**, cơ chế này nối kết các kiến thức về lưu và xác minh mật khẩu trước dò đoán ngoại tuyến, sự khác nhau giữa password hashing với mã hóa, lựa chọn **Argon2id, bcrypt, scrypt, PBKDF2**, cách dùng salt, điều chỉnh chi phí, nâng cấp hash và bảo vệ luồng đăng nhập.

Sau bài học, bạn có thể:

1. Mô tả được quá trình recompute từ password ứng viên, salt, thuật toán và cost lưu trong credential.
2. Giải thích tại sao hai lần hash cùng mật khẩu với **hai salt khác nhau** không thể so trực tiếp.
3. Chọn đúng API `verify`/ `checkpw` của thư viện, tránh tự phát minh thuật toán so sánh.
4. Minh họa phép tính lại bằng PBKDF2 và đối chiếu digest an toàn.
5. Xử lý lỗi định dạng, encoding, tham số quá lớn và nguy cơ liệt kê tài khoản/DoS.
6. Phân biệt phép xác minh bằng **salt cũ** với phép **rehash có salt mới** sau đăng nhập hợp lệ.

## 2. Salt giữ vai trò gì khi recompute?

### 2.1. Salt không phải mật khẩu bí mật thứ hai

**Salt** là dữ liệu ngẫu nhiên được tạo riêng cho mỗi lần tạo password hash, thường bằng CSPRNG. Salt làm cho hai bản ghi cùng mật khẩu thường có digest khác nhau, ngăn việc tái sử dụng hàng loạt kết quả băm tính sẵn và hạn chế lợi thế dùng chung phép thử trên nhiều tài khoản.

Salt **không cần bí mật**: một password hash Argon2id hay bcrypt thường chứa salt ngay trong chuỗi lưu. Kẻ tấn công có bản dump vẫn có thể biết salt; lớp bảo vệ bổ sung nằm ở chi phí password KDF và độ khó đoán của mật khẩu.

Trong quá trình **xác minh**, salt giống một tham số đầu vào đã được chốt khi tạo hash, chứ không phải giá trị cần được tạo lại bằng random. Nếu thay salt, hàm KDF thường tạo ra một digest khác ngay cả khi mật khẩu không đổi.

### 2.2. Biểu diễn logic của một bản ghi

Có thể hình dung một credential được lưu với các thành phần:

```text
stored_credential = {
    algorithm: "argon2id" | "bcrypt" | "scrypt" | "pbkdf2",
    version: algorithm_or_record_version,
    cost: algorithm_specific_parameters,
    salt: random_bytes_used_at_creation,
    digest: derived_result
}
```

Đây là **mô hình logic**, không phải định dạng bắt buộc cho mọi thư viện. Argon2id và bcrypt thường tự đóng gói các trường quan trọng trong một chuỗi hash. scrypt/PBKDF2 có thể dùng định dạng do framework quy định hoặc lưu ở các cột riêng. Khi verify, ứng dụng phải tái tạo **chính xác** cách tính của bản ghi đó.

Về mặt khái niệm, nếu hash tạo lúc đăng ký là:

```text
digest_saved = KDF(
    password_original,
    salt_saved,
    algorithm_saved,
    cost_saved
)
```

thì lúc đăng nhập hệ thống tính:

```text
digest_candidate = KDF(
    password_entered,
    salt_saved,
    algorithm_saved,
    cost_saved
)
```

và kiểm tra `digest_candidate` có khớp `digest_saved` không. **Salt và tham số đã lưu được dùng lại cho phép verify; mật khẩu ứng viên là biến duy nhất về bản chất.**

Thực tế nên dùng API verifier của thư viện thay vì tự giải mã, recompute rồi so byte đối với Argon2id/bcrypt.

## 3. Quy trình xác minh từ đầu đến cuối

```mermaid
sequenceDiagram
    participant U as Người dùng
    participant A as Auth service
    participant DB as Credential store
    participant K as Password hashing library

    U->>A: Nhập identifier và candidate password
    A->>A: Giới hạn đầu vào, chống lạm dụng, admission control
    A->>DB: Đọc password_hash và metadata của tài khoản
    DB-->>A: Stored hash (algorithm, cost, salt, digest)
    A->>A: Kiểm tra scheme, định dạng và cost hợp lệ
    A->>K: verify(stored_hash, candidate_password)
    Note over K: Dùng lại salt/cost của stored hash
    K-->>A: Khớp / không khớp / lỗi kỹ thuật
    alt Khớp
        A->>A: Kiểm tra trạng thái, MFA và tín hiệu rủi ro
        A-->>U: Cấp phiên khi xác thực đầy đủ
    else Không khớp
        A-->>U: Lỗi đăng nhập chung
    else Lỗi hash/cost/tài nguyên
        A->>A: Ghi telemetry an toàn
        A-->>U: Phản hồi thất bại hoặc lỗi có kiểm soát
    end
```

**Các bước chi tiết:**

1. **Nhận đầu vào qua kết nối an toàn:** mật khẩu rõ chỉ tồn tại tạm thời trong luồng xử lý cần thiết; không đưa vào URL, log, analytics hoặc queue công khai.
2. **Chống lạm dụng sớm:** kiểm tra giới hạn kích thước request, tốc độ thử theo tài khoản/nguồn và sức chứa của worker pool KDF.
3. **Đọc bản ghi:** lấy nguyên vẹn password hash và metadata gắn với **đúng tài khoản**; không đi tìm salt từ một bản ghi khác hay dùng một salt toàn hệ thống.
4. **Xác minh tính hợp lệ của bản ghi:** xác định scheme, version, cost và độ dài các trường trong phạm vi cho phép; không cấp phát tài nguyên vô hạn vì metadata lỗi.
5. **Recompute:** thư viện dùng password ứng viên, **salt cũ**, **cost cũ** và đúng thuật toán để kiểm chứng.
6. **Xử lý kết quả:** khớp thì tiếp tục các bước xác thực bổ sung; không khớp thì trả lỗi chung; lỗi kỹ thuật được báo nội bộ an toàn.
7. **Nâng cấp khi phù hợp:** nếu hash cũ đã lỗi thời và người dùng được xác minh hợp lệ, tạo **một hash mới với salt mới** theo chính sách hiện hành.
8. **Cấp phiên:** chỉ thực hiện sau khi tất cả các bước xác thực, chính sách tài khoản và điều kiện rủi ro được đáp ứng.

Đăng nhập thành công **không đồng nghĩa** phải phát lại password hash hoặc salt cho client. Dữ liệu credential được giữ phía dịch vụ và việc tạo phiên phải được bảo vệ độc lập.

## 4. Tại sao “hash lại rồi so chuỗi” thường sai?

Một lỗi mới học rất phổ biến:

```text
# MÃ GIẢ SAI — KHÔNG DÙNG
candidate_hash = password_hasher.hash(password_entered)
return candidate_hash == stored_hash
```

Nhiều thư viện password hashing tự sinh salt ngẫu nhiên mới ở mỗi lần `hash`. Cho cùng một mật khẩu, kết quả mới **thường khác** chuỗi cũ vì salt khác. Kể cả nếu `hash()` dùng cost hiện hành, bản ghi cũ có thể dùng cost khác.

Vì vậy, cần:

```text
# MÃ GIẢ ĐÚNG Ở MỨC THIẾT KẾ
return password_hasher.verify(stored_hash, password_entered)
```

Thư viện sẽ đọc đúng thông số của stored hash và thực hiện việc so sánh phù hợp, thay vì ứng dụng tự đoán cách ghép salt/digest.

### 4.1. Cùng mật khẩu, khác salt

Ví dụ định tính, không phải hash thật:

| Lần tạo | Mật khẩu | Salt | Digest |
|---|---|---|---|
| Đăng ký A | `correct-horse-example` | `salt_A` | `digest_A` |
| Đăng ký B | `correct-horse-example` | `salt_B` | `digest_B` |
| Verify A | `correct-horse-example` | **`salt_A`** | Kết quả khớp `digest_A` |
| Verify A bị lỗi | `correct-horse-example` | **salt mới C** | Thường không khớp `digest_A` |

**Không sinh salt mới** ở bước Verify A. Salt mới chỉ phù hợp khi tạo **credential mới**, ví dụ đăng ký, đổi mật khẩu, reset mật khẩu hoặc nâng cấp hash.

### 4.2. Sai salt, sai cost và sai encoding

Không chỉ salt: nếu mật khẩu đã được tạo hash với `N/r/p` của scrypt, `iterations` của PBKDF2 hay `m/t/p` của Argon2id, đổi tham số trong bước recompute sẽ thay kết quả. Nếu hệ thống thay đổi encoding hoặc chính sách Unicode, byte của mật khẩu đầu vào có thể thay đổi dù người dùng thấy chuỗi giống nhau.

Do đó phải **ghi và đọc đúng metadata**, đồng thời giữ quy tắc xử lý mật khẩu nhất quán. Đừng tự `trim()`, chuyển chữ hoa/thường hay chuẩn hóa Unicode một cách âm thầm ở bước verify nếu khi tạo hash không dùng quy tắc đó.

## 5. API xác minh trên từng thuật toán

| Thuật toán | Bản ghi thường chứa | Cách recompute phù hợp | Lỗi thường gặp |
|---|---|---|---|
| **Argon2id** | Chuỗi PHC: variant/version, `m/t/p`, salt, digest | Dùng `PasswordHasher.verify(stored, password)` của `argon2-cffi` hoặc verifier của framework | Gọi `hash(password)` với salt mới rồi so chuỗi; bỏ qua các hash có cost cũ hợp lệ |
| **bcrypt** | Chuỗi `$2b$...` hoặc biến thể tương thích: cost, salt, digest | Dùng `bcrypt.checkpw(password_bytes, stored_hash_bytes)` | Cắt mật khẩu >72 byte không kiểm soát; encoding/phiên bản không tương thích |
| **scrypt** | Scheme/version, `N/r/p`, salt và derived key; định dạng tùy thư viện | Dùng verifier của framework; nếu tự quản schema thì dẫn xuất lại với **đúng N/r/p, salt** | Dùng `N` mới để verify hash cũ; đọc cost không giới hạn từ DB |
| **PBKDF2** | PRF/HMAC, iterations, salt, digest và version | Dùng verifier đã có; nếu minh họa tự tính, `pbkdf2_hmac` với tham số cũ + so digest an toàn | Quên lưu iterations/PRF, dùng salt mới hoặc so sánh không phù hợp |

Không có cơ chế chung có thể chuyển giữa hai thuật toán bằng cách so hai chuỗi hash. `bcrypt(password)` và `Argon2id(password)` là các đầu ra của hai scheme khác nhau; việc di trú cần **xác minh theo scheme cũ trước**.

### 5.1. Mẫu chuỗi Argon2id

```text
$argon2id$v=19$m=65536,t=3,p=1$<salt-encoded>$<digest-encoded>
```

Đây là ví dụ cú pháp PHC, **không phải chuỗi hash hợp lệ** vì có placeholder. Với nhiều thư viện, `m` được biểu diễn theo KiB, `t` là thời gian/lượt xử lý, `p` là mức song song. Các số trên **chỉ dùng minh họa định dạng**, không phải ngưỡng production cố định.

Khi verify, ứng dụng cần để thư viện xử lý đúng salt/cost nhúng trong chuỗi. Việc cấu hình `PasswordHasher` ở phiên bản mới với cost hiện hành **không có nghĩa verifier dùng cost mới để kiểm tra hash cũ**; cost mới thường được dùng khi tạo một hash mới.

## 6. Ví dụ Python: Argon2id verify dùng lại salt của hash đã lưu

Package minh họa là `argon2-cffi`. Code sử dụng API mức cao để tránh tự parse PHC hoặc so digest. Trong hệ thống thật, code còn cần DB, secret handling, anti-abuse, MFA, giới hạn tác vụ KDF đồng thời và quản lý phiên.

```python
from argon2 import PasswordHasher
from argon2.exceptions import (
    InvalidHashError,
    VerificationError,
    VerifyMismatchError,
)
from argon2.low_level import Type

# Các tham số chỉ để minh họa API; phải benchmark trước production.
hasher = PasswordHasher(
    time_cost=3,
    memory_cost=64 * 1024,  # KiB: 64 MiB
    parallelism=1,
    hash_len=32,
    salt_len=16,
    type=Type.ID,
)

def create_password_hash(password: str) -> str:
    # Salt mới do thư viện sinh, được nhúng trong chuỗi PHC.
    return hasher.hash(password)

def verify_password(password: str, stored_hash: str) -> bool:
    try:
        # Tự đọc salt, variant và cost từ stored_hash.
        return hasher.verify(stored_hash, password)
    except VerifyMismatchError:
        return False
    except (InvalidHashError, VerificationError):
        # Production: lỗi dữ liệu/thuật toán cần telemetry an toàn riêng.
        return False

stored = create_password_hash("cum-tu-vi-du-khong-dung-that")
assert verify_password("cum-tu-vi-du-khong-dung-that", stored)
assert not verify_password("chuoi-sai", stored)

# Hai lần tạo mới sẽ sinh salt mới, nên chuỗi thường khác nhau.
second = create_password_hash("cum-tu-vi-du-khong-dung-that")
assert second != stored
assert verify_password("cum-tu-vi-du-khong-dung-that", second)
```

Trong code, `hasher.verify(stored_hash, password)` minh họa đúng ý nghĩa **recompute với salt**: ứng dụng không tự sinh salt mới hoặc dựng lại chuỗi PHC thủ công. Mẫu code phân loại sai mật khẩu và lỗi định dạng cho hai mục đích vận hành khác nhau, nhưng trả `False` ra tầng gọi để không cấp phiên khi hash lỗi.

**Giới hạn:** hai lần hash cùng mật khẩu thường khác nhờ salt mới, nhưng việc chỉ kiểm tra `stored != second` không phải kiểm định chất lượng RNG. Salt phải được tạo bằng CSPRNG của thư viện đáng tin và được quản lý theo chính sách.

### 6.1. Rehash sau verify không phải verify

Thư viện còn có thể cung cấp hàm đánh giá hash có cần nâng cấp theo cấu hình hiện tại hay không:

```python
def maybe_rehash_after_success(password: str, stored_hash: str) -> str | None:
    # Chỉ gọi sau khi verify(stored_hash, password) đã thành công.
    if hasher.check_needs_rehash(stored_hash):
        return hasher.hash(password)  # Salt MỚI, cost hiện hành.
    return None
```

Hàm trên **chỉ trả về hash mới**, không tự ghi DB. Khi dùng thật, cần cập nhật có điều kiện so với version/hash cũ để không ghi đè một thay đổi mật khẩu đồng thời; đồng thời tính thêm chi phí RAM/CPU của phép rehash.

## 7. Ví dụ Python: tự recompute có kiểm soát bằng PBKDF2

Để thấy rõ đầu vào, ta minh họa PBKDF2-HMAC-SHA-256 vì API trực tiếp cho phép truyền `salt` và số vòng lặp. Đây là **mẫu học tập** cho cấu trúc password KDF, không phải khuyến khích tự xây hệ thống password hashing khi framework đã cung cấp verifier được kiểm thử.

**Nguyên tắc:** tại thời điểm tạo hash, salt được sinh ngẫu nhiên; tại thời điểm verify, chương trình **giải mã salt đã lưu**, đọc đúng iterations và tái tính digest từ password ứng viên.

```python
import base64
import binascii
import hashlib
import hmac
import secrets

# Tham số minh họa, không phải khuyến nghị cost production.
ITERATIONS = 250_000
SALT_LEN = 16
DK_LEN = 32
MAX_PASSWORD_BYTES = 2048

def as_password_bytes(password: str) -> bytes:
    value = password.encode("utf-8")
    if len(value) > MAX_PASSWORD_BYTES:
        raise ValueError("Mật khẩu vượt giới hạn byte của ứng dụng")
    return value

def encode64(value: bytes) -> str:
    return base64.b64encode(value).decode("ascii")

def decode64(text: str, length: int) -> bytes:
    if not isinstance(text, str) or len(text) > 128:
        raise ValueError("Dữ liệu hash sai định dạng")
    raw = base64.b64decode(text, validate=True)
    if len(raw) != length:
        raise ValueError("Độ dài không hợp lệ")
    return raw

def create_record(password: str) -> dict:
    salt = secrets.token_bytes(SALT_LEN)   # Sinh salt MỚI.
    digest = hashlib.pbkdf2_hmac(
        "sha256", as_password_bytes(password), salt,
        ITERATIONS, dklen=DK_LEN,
    )
    return {
        "scheme": "pbkdf2-hmac-sha256",
        "version": 1,
        "iterations": ITERATIONS,
        "salt": encode64(salt),
        "digest": encode64(digest),
    }

def verify_record(candidate: str, record: dict) -> bool:
    try:
        if not isinstance(record, dict):
            return False
        if record.get("scheme") != "pbkdf2-hmac-sha256":
            return False
        if type(record.get("version")) is not int or record["version"] != 1:
            return False

        # Profile cho phép được kiểm tra TRƯỚC khi chạy KDF.
        # Hệ thống có nhiều profile phải dùng allowlist legacy được duyệt.
        if type(record.get("iterations")) is not int:
            return False
        if record["iterations"] != ITERATIONS:
            return False

        salt_saved = decode64(record["salt"], SALT_LEN)
        digest_saved = decode64(record["digest"], DK_LEN)

        # Điểm cốt lõi: dùng lại salt_saved và ITERATIONS của record.
        candidate_digest = hashlib.pbkdf2_hmac(
            "sha256", as_password_bytes(candidate), salt_saved,
            record["iterations"], dklen=DK_LEN,
        )
        return hmac.compare_digest(candidate_digest, digest_saved)
    except (ValueError, TypeError, KeyError, binascii.Error):
        return False

stored = create_record("mat-khau-gia-lap-khong-dung-thuc-te")
assert verify_record("mat-khau-gia-lap-khong-dung-thuc-te", stored)
assert not verify_record("mat-khau-khac", stored)
```

### 7.1. Vì sao code lưu iterations?

Giả sử hệ thống tạo hash cũ với `iterations=250000`, rồi năm sau nâng chính sách lên số vòng mới. **Verify hash cũ phải dùng 250000**, không lấy mặc định mới để tạo digest candidate. Sau khi xác minh thành công mới có thể tạo một hash mới bằng cấu hình hiện hành và **salt mới**.

Ví dụ trên cố tình chỉ hỗ trợ **một profile được cho phép** để tránh chạy cost không kiểm soát. Khi triển khai thật, có thể duy trì registry gồm các profile được duyệt (thuật toán/PRF, iterations, độ dài, version) và có hạn mức tài nguyên. Không chấp nhận bất kỳ số vòng nào chỉ vì được ghi trong record.

### 7.2. Vì sao dùng compare_digest?

`hmac.compare_digest` được thiết kế để giảm rò rỉ do so sánh digest bằng cách dừng sớm ở byte đầu khác nhau. Tuy nhiên:

- Nó chỉ xử lý **bước so sánh digest**, không biến toàn bộ login thành constant-time.
- Nếu đầu vào sai kiểu hoặc khác độ dài, việc xử lý có thể khác; ví dụ đã kiểm tra đúng độ dài `DK_LEN`.
- Đọc DB, parse hash, tính KDF, kiểm tra tài khoản và đường lỗi vẫn có thể gây khác biệt thời gian.
- Phải kết hợp phản hồi lỗi chung và biện pháp giảm **user enumeration**, không chỉ dựa vào `compare_digest`.

Với Argon2id hoặc bcrypt, **ưu tiên thư viện verify**; không bắt buộc tự gọi `compare_digest` sau đó, vì thư viện quản lý cách xử lý digest và định dạng.

## 8. Những nhầm lẫn thường gặp về salt khi xác minh

| Nhầm lẫn | Hệ quả | Cách làm đúng |
|---|---|---|
| Sinh salt mới mỗi lần login | Digest mới thường khác, người dùng hợp lệ bị từ chối | Dùng salt trong stored hash |
| Dùng một salt chung cho mọi tài khoản để dễ verify | Làm giảm khả năng tách biệt phép đoán giữa tài khoản | Mỗi lần **tạo hash mới** sinh salt riêng |
| Salt phải bí mật mới an toàn | Nhầm salt với pepper | Salt có thể nằm cùng hash; pepper nếu có phải được quản lý bí mật riêng |
| Đưa username làm salt thay cho CSPRNG | Salt dự đoán được, có thể trùng hoặc khó di trú | Để thư viện tạo salt ngẫu nhiên phù hợp |
| Tự ghép salt với password rồi dùng SHA-256 | Mỗi phép đoán ngoại tuyến vẫn rất rẻ | Dùng password KDF chuyên dụng |
| Dùng cost hiện tại để recompute mọi hash cũ | Hash cũ có thể không được xác minh | Đọc cost/algorithm đã lưu và dùng verifier phù hợp |
| Hash digest cũ bằng thuật toán mới rồi so với password | Không tương đương phép dẫn xuất từ password | Verify theo scheme cũ, rehash từ password hợp lệ |
| So sánh cả chuỗi hash sau một lần `hash()` mới | Salt ngẫu nhiên mới khiến chuỗi khác | Dùng `verify` hoặc tính lại với salt/cost cũ |
| Thay salt mà giữ nguyên digest khi nâng cấp | Hash không còn verify đúng | Rehash toàn bộ từ password với salt mới |
| Không kiểm tra metadata hash | Cost quá cao hoặc format hỏng có thể gây DoS | Parser và allowlist profile trước KDF |

### Pepper khác salt ở bước verify

Nếu hệ thống sử dụng **pepper** (bí mật phía máy chủ giữ ngoài DB), bước xác minh cũng phải sử dụng **đúng cơ chế pepper** mà scheme đã quy định. Pepper không được phát sinh ngẫu nhiên cho từng phép login, và không thể tùy tiện bỏ/thêm pepper mà vẫn xác minh các bản ghi cũ.

Thay đổi pepper cần kế hoạch quản lý khóa, version và migration/reset riêng; không tự nối password, pepper và salt rồi gọi đó là scheme chuẩn. Pepper không thay thế salt hoặc work factor phù hợp.

## 9. Kiểm tra định dạng, cost và byte encoding trước recompute

### 9.1. Vì sao không tin mọi tham số trong stored hash?

Các định dạng tự mô tả cho phép lưu cost cùng hash để hỗ trợ verify bản ghi cũ. Nhưng nếu bản ghi bị sai dữ liệu hoặc bị sửa, tham số `memory_cost` hoặc `iterations` quá lớn có thể khiến server tiêu tốn RAM/CPU ngoài dự kiến.

Do đó cần:

1. Xác nhận thuật toán/phiên bản nằm trong nhóm được hỗ trợ.
2. Xác minh cấu trúc, kích thước và phương pháp giải mã salt/digest.
3. Kiểm tra cost theo **allowlist chính sách**, có cân nhắc những profile legacy hợp lệ.
4. Hạn chế kích thước password/request trước KDF, không chấp nhận chuỗi vô hạn.
5. Điều phối giới hạn số phép KDF đồng thời và timeout/backpressure.
6. Phản hồi an toàn nếu dữ liệu sai, không cố thử thuật toán khác theo suy đoán.
7. Không chuyển lỗi kỹ thuật thành trạng thái “xác minh thành công”.

**Không khóa toàn bộ người dùng legacy** bằng cách chỉ cho phép tham số mới nhất. Hãy có profile cũ được kiểm tra và kế hoạch rehash; nếu một bản ghi không còn thể verify an toàn, dùng quy trình đặt lại mật khẩu được bảo vệ.

### 9.2. UTF-8, Unicode và mật khẩu dài

Mật khẩu là đầu vào byte của KDF sau encoding. Hai chuỗi trông giống nhau có thể có biểu diễn Unicode khác nhau; số ký tự không nhất thiết bằng số byte UTF-8.

- Không tự `trim`, chuyển chữ thường hoặc chuẩn hóa Unicode ở login nếu tạo hash không làm như vậy.
- Nếu sản phẩm có chính sách chuẩn hóa được công bố, phải áp dụng cùng quy tắc ở cả create/verify và có version khi thay đổi.
- Với **bcrypt**, nhiều triển khai chỉ xử lý tối đa **72 byte**, hoặc báo lỗi khi vượt giới hạn tùy thư viện. Hành vi cắt ngầm của hash legacy đòi hỏi di trú thận trọng; verify khớp phần tiền tố không chứng minh phần đuôi chưa từng được xử lý.
- Với Argon2id/scrypt/PBKDF2, vẫn phải có giới hạn đầu vào **hợp lý** nhằm tránh lạm dụng tài nguyên, dù không dùng cùng quy tắc 72 byte như bcrypt.

## 10. Phòng vệ luồng login khi KDF đắt tiền

Password KDF mạnh tăng chi phí của kẻ tấn công có bản dump hash, nhưng mỗi lần thử trực tuyến cũng buộc **máy chủ** làm công việc tương tự. Điều đó tạo nguy cơ từ chối dịch vụ nếu hệ thống không giới hạn tác vụ.

```mermaid
flowchart TD
    A["Nhận login request"]
    B["Giới hạn kích thước và anti-abuse"]
    C{"Đủ điều kiện?"}
    D["Challenge / từ chối kiểm soát"]
    E["Nhận slot KDF có giới hạn"]
    F{"Còn ngân sách?"}
    G["Backpressure hoặc phản hồi quá tải"]
    H["Đọc + kiểm tra stored hash"]
    I["Verify bằng salt và cost cũ"]
    J["MFA / risk check / trạng thái"]
    K["Cấp phiên hoặc lỗi chung"]
    A --> B --> C
    C -- "Không" --> D
    C -- "Có" --> E --> F
    F -- "Không" --> G
    F -- "Có" --> H --> I --> J --> K
```

Các lớp bảo vệ quan trọng:

- **Rate limiting nhiều chiều:** theo tài khoản, nguồn, thiết bị/tín hiệu rủi ro và tổng lưu lượng. Không chỉ dựa vào IP.
- **KDF worker pool/semaphore:** giới hạn đồng thời theo CPU và RAM thực sự của process/pod, kể cả tác vụ rehash hoặc dummy hash.
- **Bounded queue và backpressure:** không để request chờ vô hạn hoặc retry làm khuếch đại tải.
- **Xử lý cancellation đúng:** permit chỉ được trả khi phép KDF native **thực sự kết thúc**, không chỉ khi HTTP request bị hủy.
- **MFA/passkey:** ngăn hệ thống phụ thuộc hoàn toàn vào một mật khẩu đã có thể bị lộ.
- **Telemetry an toàn:** đo số KDF, độ trễ, CPU, RAM, timeout, lỗi format và tỷ lệ nâng cấp; không log mật khẩu/hash đầy đủ.

### 10.1. User enumeration và dummy hash

Nếu hệ thống trả nhanh khi tài khoản không tồn tại nhưng chạy KDF khi tồn tại, chênh lệch thời gian có thể tiết lộ thông tin tài khoản. Có thể cân nhắc một **dummy hash** được chuẩn bị trước, với cost phù hợp, để thực hiện một phép verify cho đường không tồn tại. Nhưng dummy KDF cũng tốn CPU/RAM và phải nằm trong ngân sách.

Không thể bảo đảm thời gian phản hồi đồng nhất hoàn toàn chỉ bằng một dummy hash: việc tìm DB, định dạng hash cũ, MFA, cơ chế khóa tài khoản và tải hệ thống đều có ảnh hưởng. Hãy kiểm tra rò rỉ ở mức toàn bộ API, thiết kế thông báo lỗi chung và áp dụng rate limiting.

### 10.2. Mismatch và lỗi kỹ thuật phải được phân biệt nội bộ

- **Mismatch:** password ứng viên không khớp digest của record hợp lệ.
- **Invalid hash:** bản ghi thiếu trường, hỏng encoding, sai scheme/version hoặc ngoài profile được hỗ trợ.
- **Resource error:** thiếu RAM, hết slot, timeout hoặc giới hạn cost không cho phép.
- **Account policy failure:** tài khoản bị khóa, chưa hoàn thành MFA hoặc trạng thái không đủ điều kiện.

Client công khai có thể nhận phản hồi không tiết lộ chi tiết, nhưng **telemetry nội bộ cần phân loại đúng** để người vận hành phát hiện các vấn đề dữ liệu hoặc DoS. Không nên che lỗi thiếu RAM bằng cách đếm là người dùng nhập sai mật khẩu rồi bỏ qua sự cố vận hành.

## 11. Nâng cấp hash: khi nào dùng salt cũ, khi nào sinh salt mới?

Quy trình nâng cấp chuẩn:

```text
login_attempt(password):
    stored = credential_store.load(account)

    # Bước A: VERIFY hash CŨ.
    verified = verify_with_stored_algorithm_cost_salt(password, stored)
    if not verified:
        return login_failure

    # Hoàn tất các chính sách xác thực và kiểm tra rủi ro thích hợp.
    enforce_account_policy_and_required_factors()

    if hash_policy.needs_upgrade(stored):
        # Bước B: HASH MỚI, dùng salt MỚI từ CSPRNG.
        upgraded = current_password_hasher.hash(password)
        credential_store.compare_and_swap(stored, upgraded)

    return authenticated_session
```

**Bước A** bắt buộc dùng salt/cost cũ vì cần biết mật khẩu vừa nhập có khớp credential hiện tại không. **Bước B** sinh salt mới để tạo một bản ghi mới với thuật toán/cost phù hợp.

Không tự tạo salt mới rồi trộn với digest cũ. Không thể đổi trực tiếp `old_digest` thành một hash Argon2id từ mật khẩu gốc mà không có mật khẩu đầu vào. Nếu tài khoản lâu không đăng nhập hoặc scheme cũ quá yếu để tiếp tục verify, cần quy trình reset an toàn.

### Rehash có thể đòi hỏi thêm tài nguyên

Một request nâng cấp có thể phải thực hiện **verify bằng KDF cũ và hash bằng KDF mới**. Nếu cost mới dùng nhiều RAM hơn, cần tính ngân sách đồng thời, nhất là trong rollout có nhiều tài khoản hash legacy. Cập nhật DB có điều kiện để tránh ghi đè thay đổi mật khẩu từ một phiên khác.

**Lưu ý khi rollback:** một số hash mới đã được tạo sau canary vẫn cần được verify khi ứng dụng rollback. Quay lại cấu hình tạo hash cũ không làm dữ liệu đã nâng cấp tự đổi về scheme trước đó.

### Dữ liệu đã lộ không được bảo vệ hồi tố

Nếu một bản dump hash cũ đã bị lấy cắp, việc tăng cost và rehash hôm nay **không làm bản dump cũ khó đoán hơn**. Khi có sự cố, cần điều tra, yêu cầu đổi mật khẩu khi phù hợp, thu hồi phiên nghi vấn, tăng cường MFA và bảo vệ credential store.

## 12. Tình huống thực hành: 3 tài khoản và hai thuật toán

Một nền tảng học tập đang chuyển từ PBKDF2 sang Argon2id. Nhóm phát triển phát hiện các bản ghi sau (dữ liệu **giả định**):

| Tài khoản | Stored scheme | Salt | Cost |
|---|---|---|---|
| A | PBKDF2-HMAC-SHA-256 | `salt_A` | 200.000 iterations |
| B | PBKDF2-HMAC-SHA-256 | `salt_B` | 200.000 iterations |
| C | Argon2id | `salt_C` | m/t/p theo PHC |

Người dùng A và B tình cờ chọn **cùng một mật khẩu**. Một lập trình viên mới đề xuất:

> “Vì chúng ta đã đổi policy sang Argon2id, ở mọi lần login cứ tính Argon2id(password) rồi so với hash DB, nếu khác thì coi là sai.”

**Vì sao sai?** Hash A và B thuộc PBKDF2, còn thuật toán mới là Argon2id. Chúng không thể so như cùng một dạng digest. Ngay cả khi cả hai đều là PBKDF2, salt A khác salt B và phải dùng **đúng salt từng tài khoản**; đồng thời cost của hash cũ phải được giữ ở bước verify.

**Quy trình đúng:**

1. Khi A đăng nhập, xác định scheme PBKDF2 đã được lưu và kiểm tra iterations trong profile legacy cho phép.
2. Dùng `password_A_entered`, **salt A** và **200.000 iterations** để recompute; so với digest A bằng cơ chế phù hợp.
3. Sau khi verify và hoàn tất chính sách xác thực, tạo **Argon2id hash mới với salt mới** cho A.
4. Khi B đăng nhập, dùng **salt B** để verify độc lập dù B có cùng password với A.
5. Khi C đăng nhập, dùng **Argon2id verifier** theo m/t/p nằm trong hash C.
6. Nếu bất kỳ hash nào sai định dạng hoặc yêu cầu chi phí bất thường, không chạy KDF theo tham số tùy tiện; ghi lỗi và sử dụng luồng khôi phục an toàn.

**Điểm kiểm tra:** B không thể lấy salt A để xác minh password của mình. Dù cùng một mật khẩu, hai bản ghi được tạo đúng cách phải có salt riêng và digest tương ứng khác nhau.

## 13. Những lỗi triển khai dễ mắc

| Sai lầm | Hậu quả | Cách sửa |
|---|---|---|
| Gọi `hash(password)` rồi so với stored string | Salt mới làm chuỗi khác | Dùng `verify(stored_hash, password)` |
| Sinh salt mới khi verify | Không tái tạo đúng phép tính ban đầu | Dùng lại salt của credential đã lưu |
| Dùng một salt chung để “dễ xử lý” | Giảm lợi ích chống tái sử dụng phép thử giữa bản ghi | Sinh salt riêng mỗi lần tạo hash mới |
| Bỏ qua cost/variant lưu trong record | Dữ liệu legacy không khớp hoặc xử lý sai | Parse đúng metadata bằng thư viện hỗ trợ |
| Thử verifier yếu hơn khi verifier hiện tại thất bại | Có thể tạo đường downgrade và mơ hồ thuật toán | Chọn scheme theo metadata đáng tin |
| So byte theo cách dừng khi gặp khác biệt | Có thể rò rỉ qua thời gian | Dùng API verify/so digest phù hợp |
| Thay đổi encoding/trim Unicode ở login | Người dùng hợp lệ bị từ chối hoặc chuỗi khác trở nên tương đương | Duy trì quy ước input có version |
| Cho phép cost lấy từ request | Có thể tiêu hao CPU/RAM bất thường | Allowlist profile và admission control |
| Xem lỗi KDF/OOM là password sai rồi bỏ qua | Che giấu sự cố và hành vi lạm dụng | Phân loại trong telemetry, phản hồi an toàn |
| Rehash bằng salt cũ và cost mới nhưng không quản lý version | Có thể gây nhầm lẫn/chính sách salt mới không được áp dụng | Tạo credential mới với salt mới qua thư viện |
| Tưởng password KDF thay thế MFA | Mật khẩu bị lộ vẫn dùng để login | MFA/passkey, rate limiting, quản lý phiên |
| Chỉ tăng cost sau rò rỉ và không xử lý tài khoản | Bản dump cũ và mật khẩu lộ vẫn là rủi ro | Đánh giá sự cố, đổi password, thu hồi phiên nếu cần |

## 14. Checklist và câu hỏi tự kiểm tra

**Checklist triển khai:**

- [ ] Kho credential lưu được thuật toán/phiên bản/cost/salt/digest cần thiết cho verify.
- [ ] Mỗi lần **tạo** hash mới dùng salt ngẫu nhiên riêng từ CSPRNG.
- [ ] Mỗi lần **verify** sử dụng đúng salt và cost trong stored hash; không sinh salt mới.
- [ ] Dùng API verify/checkpw của thư viện cho Argon2id/bcrypt và verifier framework cho scheme khác khi có.
- [ ] Với scrypt/PBKDF2 tự quản schema, chỉ dẫn xuất lại sau khi validate scheme, profile, salt và digest.
- [ ] Password encoding và xử lý Unicode nhất quán; bcrypt legacy giới hạn đầu vào được kiểm soát.
- [ ] Digest được đối chiếu qua cơ chế an toàn, tránh tự viết so sánh sớm.
- [ ] Đường không tồn tại tài khoản được xem xét để giảm liệt kê, có anti-abuse và dummy hash nếu phù hợp.
- [ ] Có giới hạn KDF đồng thời, memory/CPU budget, bounded queue và xử lý timeout/cancellation đúng.
- [ ] Lỗi kỹ thuật và mismatch được phân loại nội bộ; client không biết được chi tiết credential.
- [ ] Rehash sau verify từ password hợp lệ bằng **salt mới**, cập nhật có điều kiện và có phương án rollback.
- [ ] Cấp phiên đầy đủ sau chính sách tài khoản, MFA/passkey và các kiểm tra rủi ro.
- [ ] Không log mật khẩu rõ, toàn bộ password hash, reset token hoặc session token.

**Câu hỏi tự kiểm tra:**

1. Vì sao `hasher.hash(password)` gọi lại trong login thường không thể so trực tiếp với chuỗi hash đã lưu?
2. Khi nào sinh salt ngẫu nhiên mới, và khi nào dùng lại salt cũ?
3. Nếu A và B dùng cùng mật khẩu nhưng salt khác nhau, bước verify của B cần salt nào?
4. Tại sao PBKDF2 cần ghi số vòng lặp và PRF bên cạnh salt/digest?
5. `hmac.compare_digest` giúp gì và tại sao nó không đủ bảo đảm toàn bộ login constant-time?
6. Vì sao không được dùng `N` hoặc `memory_cost` tùy ý từ request đăng nhập?
7. Phải xử lý thế nào nếu stored hash bị hỏng hoặc dùng profile KDF không còn được hỗ trợ?
8. Nếu hệ thống đổi chính sách từ bcrypt sang Argon2id, tại sao vẫn phải verify bằng bcrypt cho những bản ghi legacy được cho phép?
9. Vì sao bcrypt giới hạn đầu vào 72 byte có thể tạo vấn đề khi di trú hash?
10. Tại sao sau verify thành công phải cân nhắc MFA và trạng thái tài khoản trước khi cấp phiên?
11. Rehash khi login có tác động gì tới CPU/RAM và cập nhật DB đồng thời?
12. Vì sao nâng cấp hash hôm nay không bảo vệ hồi tố bản dump bị đánh cắp trước đó?

**Ghi nhớ:** `recompute với salt` nghĩa là **tái thực hiện đúng phép password KDF đã tạo credential**: cùng thuật toán, cùng tham số, cùng salt đã lưu, nhưng với mật khẩu ứng viên. Nếu kết quả khớp, hệ thống mới có cơ sở xác minh bước mật khẩu; các lớp bảo vệ tài khoản và phiên vẫn cần được thực hiện. Khi cần **tạo hash mới**, hãy sinh salt mới và ghi đầy đủ metadata, đừng nhầm thao tác verify với rehash.
