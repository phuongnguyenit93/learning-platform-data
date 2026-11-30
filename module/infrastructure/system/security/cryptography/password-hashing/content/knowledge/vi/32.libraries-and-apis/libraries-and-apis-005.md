# API đọc parameter của password KDF: hiểu hash đã lưu trước khi verify và nâng cấp

> **Chương:** Thư viện và API
>
> **Học phần:** SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING — lưu và xác minh mật khẩu an toàn trước dò đoán ngoại tuyến; phân biệt password hashing với mã hóa thông thường; so sánh Argon2id, bcrypt, scrypt, PBKDF2; dùng salt, điều chỉnh chi phí tính toán, nâng cấp hash và bảo vệ luồng đăng nhập.
>
> **Mục tiêu:** Biết **đọc và diễn giải các parameter** từ encoded password hash hoặc metadata credential; sử dụng API thư viện thay vì tự đoán format; phân biệt *parse parameters*, *verify password* và *check cần rehash*; đặt giới hạn tài nguyên trước khi gọi KDF; version hóa chính sách và thực hiện nâng cấp có điều kiện mà không khóa nhầm người dùng.

## 1. API đọc parameter là gì?

Trong password hashing, **parameter** là các thông số điều khiển thuật toán: lượng bộ nhớ, số vòng xử lý, hệ số công việc, mức song song, biến thể thuật toán, salt và độ dài đầu ra. Thông số quyết định cả **chi phí dò đoán ngoại tuyến** với kẻ lấy được database lẫn **CPU/RAM** mà server phải chi khi người dùng đăng nhập.

Một password hash phải cung cấp đủ metadata để server xác minh mật khẩu **theo cấu hình đã dùng khi tạo hash**, không phải theo cấu hình mặc định của phiên bản thư viện hôm nay.

Ví dụ, ứng dụng tạo hash Argon2id năm trước với **m=32768 KiB, t=3, p=1**. Hôm nay chính sách tạo hash mới đổi thành **m=65536 KiB, t=3, p=1**. Người dùng vẫn phải đăng nhập được bằng hash cũ; verifier đọc tham số **m=32768** từ bản ghi, xác minh thành công rồi mới có thể nâng cấp.

**API đọc parameter** làm nhiệm vụ trích xuất hoặc diễn giải những thông số này, chẳng hạn:

- Argon2id: loại thuật toán, version, **m/t/p**, độ dài salt và digest.
- bcrypt: tiền tố phiên bản và **cost**.
- scrypt: **N/r/p**, salt và độ dài digest từ metadata định dạng lưu trữ.
- PBKDF2: **PRF/HMAC digest**, iterations, salt, độ dài khóa dẫn xuất.

**Đọc parameter không phải xác minh mật khẩu.** Một chuỗi nhìn có vẻ là PHC hash, có đúng format và tham số hợp lệ vẫn có thể bị giả mạo. Chỉ sau khi **verify** với mật khẩu ứng viên và các điều kiện xác thực khác thành công mới được xem người dùng đã chứng minh bí mật.

### Ba API tuyệt đối không đánh đồng

| API/hoạt động | Đầu vào | Kết quả | Có chứng minh người dùng biết mật khẩu? |
| --- | --- | --- | --- |
| **Parse / extract parameters** | Encoded hash hoặc metadata. | Scheme, version, salt length, work factor... | **Không.** |
| **Verify** | Mật khẩu ứng viên + hash đã lưu. | Khớp/không khớp hoặc lỗi format. | **Có thể**, nếu còn đáp ứng chính sách phiên và bản ghi hiện hành. |
| **Needs rehash / policy comparison** | Hash/parameter đã lưu + policy tạo mới. | Cấu hình có khác chính sách hiện hành không. | **Không.** |
| **Hash new password** | Mật khẩu mới hoặc mật khẩu vừa xác minh + policy mới. | Hash mới có salt mới. | Tạo credential, **không tự cho phép login**. |

Mặc dù việc đọc parameter có thể được thực hiện **trước verify** để áp giới hạn tài nguyên, các giá trị đọc được vẫn chỉ là **dữ liệu từ bản ghi**, chưa phải bảo đảm an toàn của bản ghi đó.

## 2. Dữ liệu KDF được lưu dưới dạng nào?

Thực tế có hai nhóm thiết kế:

1. **Encoded self-describing hash:** một chuỗi chứa scheme, version, cost, salt và digest, ví dụ dạng **PHC string** của Argon2id hoặc **Modular Crypt Format** thường dùng cho bcrypt.
2. **Metadata tách cột/đối tượng:** ứng dụng lưu scheme, PRF, iterations/N/r/p, salt, digest trong nhiều trường (thường gặp ở các triển khai scrypt/PBKDF2 tự thiết kế format).

~~~mermaid
flowchart LR
    A["Credential record từ DB"] --> B{"Định dạng đã được cho phép?"}
    B -->|"Argon2id PHC"| C["Library extract_parameters"]
    B -->|"bcrypt MCF"| D["Parser cost/version có kiểm soát"]
    B -->|"scrypt / PBKDF2"| E["Đọc schema version + metadata"]
    B -->|"Không hỗ trợ"| F["Fail closed"]
    C --> G["Kiểm tra giới hạn tài nguyên"]
    D --> G
    E --> G
    G --> H["Chọn verifier đúng scheme"]
    H --> I["Verify password"]
    I --> J{"Khớp và state hợp lệ?"}
    J -->|"Không"| K["Không cấp session"]
    J -->|"Có"| L["So policy / needs rehash"]
    L --> M["Có thể hash mới + CAS, rồi hoàn tất MFA/session"]
~~~

Việc dùng một chuỗi tự mô tả giúp giảm nguy cơ quên tham số, nhưng không loại bỏ nhu cầu **kiểm tra scheme, kích thước, định dạng và giới hạn resource**. Nếu app có thêm cột scheme độc lập, cần định nghĩa cách đối chiếu giữa **scheme trong cột** và **tiền tố hash**; không tự động tin một nguồn khi hai nguồn mâu thuẫn.

### Những trường metadata thường có

| Trường | Ví dụ | Mục đích |
| --- | --- | --- |
| **scheme** | argon2id | Chọn đúng thư viện verifier. |
| **format_version** | phc_v1 hoặc schema_v2 | Giải mã đúng quy tắc lưu trữ. |
| **algorithm_version** | v=19 trong Argon2 PHC | Nhận diện phiên bản thuật toán. |
| **work parameters** | m/t/p, cost, N/r/p, iterations | Xác minh và so với policy tạo mới. |
| **salt** | Chuỗi Base64 hoặc byte | Chống tái sử dụng kết quả đoán trước giữa các hash. |
| **derived digest/hash** | Dữ liệu đầu ra từ KDF | So sánh mật khẩu ứng viên. |
| **password_input_profile** | raw_utf8_v0, utf8_nfc_v1 | Quy định cách xử lý Unicode trước khi gọi KDF. |
| **pepper_version** | key-2026-01 | Chọn khóa pepper từ secret manager nếu thiết kế dùng pepper. |
| **credential_revision** | 31 | CAS chống ghi đè đổi/reset mật khẩu đồng thời. |

**Salt không cần bí mật**, nhưng password hash và metadata vẫn là dữ liệu xác thực nhạy cảm: không xuất toàn bộ qua API public, không log nguyên chuỗi PHC/MCF hoặc tập hash để tiện debug. Pepper là bí mật và **không được lưu trong DB**; nếu dùng, chỉ lưu **phiên bản khóa** cần thiết để verifier lấy khóa đúng từ kho bí mật.

## 3. Đọc parameter từ Argon2id PHC string

Một chuỗi PHC Argon2id thường có cấu trúc:

~~~text
$argon2id$v=19$m=65536,t=3,p=1$<salt-base64>$<hash-base64>
~~~

Các thành phần:

| Thành phần | Ý nghĩa | Đọc để làm gì? |
| --- | --- | --- |
| **argon2id** | Biến thể Argon2, khác Argon2i/Argon2d. | Chọn verifier/kiểm tra allowlist scheme. |
| **v=19** | Phiên bản thuật toán Argon2 được biểu diễn dưới dạng số thập phân. | Đảm bảo implementation hỗ trợ version của bản ghi. |
| **m=65536** | Memory cost, thường được thư viện biểu diễn bằng **KiB**. | Kiểm soát RAM và so với policy mới. |
| **t=3** | Time cost: số lượt xử lý/pass; **không phải ba giây**. | So policy và benchmark thời gian thực. |
| **p=1** | Parallelism/lanes theo thuật toán. | Dự trù tài nguyên và cấu hình. |
| **salt-base64** | Salt ngẫu nhiên từng hash, mã hóa để lưu. | Verifier lấy lại salt cũ; không sinh salt mới để verify. |
| **hash-base64** | Digest/password hash output được lưu. | Verifier đối chiếu sau khi tính KDF ứng viên. |

**Đọc m/t/p là thao tác parse**, không đo được password entropy và không xác định một password có bị lộ hay không. Các thông số **đắt tiền hơn** không tự động tốt hơn trong mọi trường hợp: tăng cost có thể gây nghẽn, timeout hoặc OOM nếu không giới hạn concurrency.

Ví dụ:

~~~text
Đã lưu:
    $argon2id$v=19$m=32768,t=3,p=1$...$...

Policy tạo mới:
    Argon2id, m=65536,t=3,p=1

Luồng đúng:
    parse m=32768, t=3, p=1
    verify(password_input, stored_hash) theo tham số cũ
    nếu thành công và được phép: hash(password_input, policy_moi)
    CAS cập nhật encoded hash + revision

Luồng sai:
    thay m=32768 thành m=65536 trực tiếp trong chuỗi PHC
    hoặc hash lại stored_hash để giả làm password mới
~~~

Chỉnh metadata PHC không tái tính được digest; lưu một chuỗi có tham số khác với cách hash thực tế có thể khiến verifier lỗi hoặc người dùng không thể đăng nhập.

## 4. API argon2-cffi: extract_parameters và check_needs_rehash

Trong Python, **argon2-cffi** có API **extract_parameters()** để đọc metadata từ encoded Argon2 hash và **PasswordHasher.check_needs_rehash()** để đối chiếu cấu hình của một hash với cấu hình hasher hiện tại.

~~~bash
pip install argon2-cffi
~~~

Trong ứng dụng thật, hãy **pin dependency và kiểm thử API theo phiên bản được triển khai**, không chạy cập nhật package không kiểm soát trực tiếp trên production.

### Đọc tham số, không cần mật khẩu

~~~python
from dataclasses import dataclass
from argon2 import PasswordHasher, Type, extract_parameters
from argon2.exceptions import InvalidHashError


@dataclass(frozen=True)
class Argon2HashInfo:
    scheme: str
    version: int
    memory_kib: int
    time_cost: int
    parallelism: int
    salt_bytes: int
    digest_bytes: int


class UnsupportedPasswordHash(Exception):
    """Bản ghi không đúng format/scheme được dịch vụ chấp nhận."""


def inspect_argon2id_hash(encoded_hash: str) -> Argon2HashInfo:
    # Giới hạn kích thước trước khi parse; giá trị minh họa.
    if (
        not isinstance(encoded_hash, str)
        or len(encoded_hash) > 1024
        or not encoded_hash.startswith("$argon2id$")
    ):
        raise UnsupportedPasswordHash("Unsupported encoded hash")

    try:
        parameters = extract_parameters(encoded_hash)
    except (InvalidHashError, ValueError) as exc:
        raise UnsupportedPasswordHash("Invalid Argon2 format") from exc

    if parameters.type != Type.ID:
        raise UnsupportedPasswordHash("Only Argon2id is supported")

    return Argon2HashInfo(
        scheme="argon2id",
        version=parameters.version,
        memory_kib=parameters.memory_cost,
        time_cost=parameters.time_cost,
        parallelism=parameters.parallelism,
        salt_bytes=parameters.salt_len,
        digest_bytes=parameters.hash_len,
    )
~~~

Đây là code **đọc metadata**, không verify. Thậm chí một chuỗi có đủ m/t/p nhưng salt/digest bị sửa vẫn có thể vượt qua một số bước parse. Việc gọi API extract_parameters **không thay thế PasswordHasher.verify()**.

**Không ghi log encoded_hash** để phân tích lỗi; chỉ ghi scheme, version, một số chỉ số tổng hợp đã được đánh giá an toàn, mã lỗi và event ID theo quyền quan sát vận hành.

### Validate tham số trước khi cho KDF chạy

Một bản ghi hỏng hoặc bị thay đổi có thể khai tham số memory/time cực lớn. Nếu app truyền trực tiếp vào verifier và cấp phát theo giá trị đó, có thể bị tiêu thụ tài nguyên bất thường.

~~~python
def guard_argon2_params(info: Argon2HashInfo) -> None:
    # Các giới hạn bên dưới CHỈ MINH HỌA; sản phẩm phải định
    # nghĩa theo legacy hashes thực tế, benchmark và ngân sách.
    if info.version != 19:
        raise UnsupportedPasswordHash("Unsupported Argon2 version")
    if not (8 * 1024 <= info.memory_kib <= 256 * 1024):
        raise UnsupportedPasswordHash("Argon2 memory outside policy")
    if not (1 <= info.time_cost <= 10):
        raise UnsupportedPasswordHash("Argon2 time outside policy")
    if not (1 <= info.parallelism <= 8):
        raise UnsupportedPasswordHash("Argon2 lanes outside policy")
    if not (8 <= info.salt_bytes <= 64):
        raise UnsupportedPasswordHash("Argon2 salt length invalid")
    if not (16 <= info.digest_bytes <= 64):
        raise UnsupportedPasswordHash("Argon2 digest length invalid")
~~~

**Các cận trên/cận dưới là ví dụ vận hành**, không phải tuyên bố một tiêu chuẩn yêu cầu đúng những số này. Nếu database có bản ghi legacy hợp lệ nằm ngoài các giới hạn minh họa, phải **kiểm kê và lập kế hoạch tương thích**, không bật check mới khiến người dùng đồng loạt mất quyền đăng nhập.

API thư viện có thể có cơ chế parse/validate riêng. Nên dùng API chính thức và thử nghiệm trên phiên bản thực tế; không giả định chỉ kiểm tra m/t/p đã loại bỏ mọi dạng malformed hash.

### check_needs_rehash sau khi verify thành công

~~~python
from argon2 import PasswordHasher, Type
from argon2.exceptions import (
    InvalidHashError,
    VerificationError,
    VerifyMismatchError,
)

current_hasher = PasswordHasher(
    time_cost=3,
    memory_cost=65536,  # KiB = 64 MiB, chính sách minh họa.
    parallelism=1,
    salt_len=16,
    hash_len=32,
    type=Type.ID,
)


def verify_and_assess(
    stored_hash: str, supplied_password: str
) -> tuple[bool, bool]:
    info = inspect_argon2id_hash(stored_hash)
    guard_argon2_params(info)

    try:
        verified = current_hasher.verify(
            stored_hash, supplied_password
        )
    except VerifyMismatchError:
        return False, False
    except (InvalidHashError, VerificationError) as exc:
        raise UnsupportedPasswordHash("Verification unavailable") from exc

    if not verified:
        return False, False

    # Có thể gọi check_needs_rehash trên hash đã lưu khi
    # mật khẩu vừa được xác minh.
    needs_rehash = current_hasher.check_needs_rehash(stored_hash)
    return True, needs_rehash
~~~

**Phân biệt rõ:**

- **verify()** đọc salt/cost từ hash đã lưu; tham số mới của current_hasher chủ yếu phục vụ **hash mới**, không được dùng để “thử password với salt mới rồi so chuỗi”.
- **check_needs_rehash()** kiểm tra cấu hình được mã hóa có khác chính sách của PasswordHasher hay không. Nó **không đo độ mạnh thực sự** của mật khẩu và **không tạo hash mới**.
- **needs_rehash=True** nói rằng hash không khớp policy hiện tại; không khẳng định hash cũ **yếu hơn trên mọi phương diện**. Nếu hash cũ dùng cost lớn hơn hoặc cấu hình m/t/p có đánh đổi khác, việc tự động chuyển sang policy mới có thể trở thành **downgrade**. Cần review các profile cho phép migration.
- Chỉ sau khi người dùng verify thành công, policy và tình trạng tài khoản cho phép, mới có thể tạo hash mới **từ chính mật khẩu ứng viên vừa được xác minh**, rồi cập nhật DB có điều kiện.

Lỗi hash hỏng, thuật toán không được hỗ trợ hoặc thiếu pepper phải **fail closed**. Không fallback sang so sánh mật khẩu bản rõ hoặc SHA-256(password) cho tiện.

## 5. Đọc cost từ bcrypt Modular Crypt Format

Một hash bcrypt thường có hình thức:

~~~text
$2b$12$<53-ky-tu-phan-salt-va-digest>
~~~

- **2b** là một định danh phiên bản bcrypt trong một số triển khai.
- **12** là hệ số cost ở dạng số thập phân hai chữ số.
- Phần còn lại mã hóa salt/digest theo bảng ký tự bcrypt.

**Work factor bcrypt** tăng theo hàm mũ với cost: từ cost 12 sang 13 thường làm công việc tính toán tăng gần gấp đôi trong cùng triển khai. Không hiểu cost=12 là **12 vòng lặp đơn giản** hay 12 mili-giây.

Một số hash legacy có thể mang tiền tố **2a** hoặc **2y**. **Khả năng verify từng tiền tố phụ thuộc thư viện/runtime**, nên việc parse thành công không có nghĩa provider hỗ trợ đúng semantics của bản ghi.

### Parser minh họa chỉ đọc version/cost

~~~python
import re

_BCRYPT_RECORD = re.compile(
    r"^\$(2[aby])\$(\d{2})\$[./A-Za-z0-9]{53}$"
)


def read_bcrypt_parameters(stored_hash: str) -> dict:
    if not isinstance(stored_hash, str) or len(stored_hash) != 60:
        raise UnsupportedPasswordHash("Invalid bcrypt record length")

    match = _BCRYPT_RECORD.fullmatch(stored_hash)
    if match is None:
        raise UnsupportedPasswordHash("Invalid bcrypt record")

    version = match.group(1)
    cost = int(match.group(2))

    # Chỉ minh họa, cần kiểm kê cost của dữ liệu legacy.
    if not (4 <= cost <= 16):
        raise UnsupportedPasswordHash("bcrypt cost not approved")

    return {"scheme": "bcrypt", "version": version, "cost": cost}
~~~

**Quan trọng:** Regex chỉ đọc các trường và kiểm tra dạng bề ngoài. Nó **không chứng minh digest bcrypt hợp lệ**, không thay thế API verify của thư viện và không đảm bảo mọi variant/legacy prefix đều có thể xác minh.

Khi xử lý dữ liệu legacy, có thể phải hỗ trợ đúng tiền tố riêng theo lịch sử ứng dụng. Không tự sửa **2a** thành **2b** hoặc đổi cost trong chuỗi. Việc ấy không phải migration; metadata và digest có thể không còn phản ánh thuật toán tạo hash ban đầu.

**Giới hạn đầu vào:** Nhiều bcrypt implementation có vấn đề giới hạn **72 byte** đầu vào (một số phiên bản truncate, một số từ chối). API đọc cost không nói cho ta biết mật khẩu Unicode đã được xử lý thế nào ở bản cũ. Cần giữ đúng **input profile** để verify legacy, và chọn chính sách mật khẩu mới phù hợp; không âm thầm cắt mật khẩu dài.

## 6. Đọc tham số của scrypt: N, r, p và ngân sách bộ nhớ

Khác Argon2id PHC, nhiều API scrypt cấp thấp **trả về raw derived key**, không tự định nghĩa một chuỗi lưu trữ thống nhất. Vì vậy ứng dụng phải lưu đủ:

| Trường | Vai trò |
| --- | --- |
| **N** | CPU/memory cost, phải là số nguyên lớn hơn 1 và là **lũy thừa của 2** theo API scrypt phổ biến. |
| **r** | Block size parameter; ảnh hưởng bộ nhớ và tính toán. |
| **p** | Parallelization parameter; ảnh hưởng công việc tổng và yêu cầu triển khai. |
| **salt** | Byte ngẫu nhiên riêng cho mỗi password hash. |
| **dklen** | Độ dài derived key output theo byte. |
| **encoding/format** | Cách chuyển mật khẩu thành byte, mã hóa salt/digest và version schema. |

Ước lượng **vùng nhớ lõi** thường được nhắc tới là:

\[
\text{Memory}_{scrypt} \approx 128 \times N \times r \quad \text{byte}.
\]

Ví dụ **N=2^15, r=8** cho khoảng **32 MiB** vùng nhớ lõi, **chưa bao gồm overhead** của thư viện, bộ nhớ nền và các giới hạn bổ sung của provider. Tăng p thường làm tăng lượng công việc tổng, không nên suy diễn memory từ p theo một công thức đơn giản duy nhất cho mọi thư viện.

### Schema JSON minh họa

~~~json
{
  "scheme": "scrypt",
  "format_version": 1,
  "N": 32768,
  "r": 8,
  "p": 1,
  "dklen": 32,
  "salt_b64": "<random-salt-base64>",
  "digest_b64": "<derived-key-base64>",
  "password_input_profile": "utf8_nfc_v1"
}
~~~

Đây là **format do ứng dụng minh họa tự định nghĩa**, không phải định dạng scrypt phổ quát. Sản phẩm phải chọn schema có version, cố định cách Base64, kiểm tra kiểu dữ liệu và giới hạn tham số trước khi đưa vào KDF.

### Python: đọc và giới hạn scrypt metadata

~~~python
import base64


def decode_b64_strict(value: str) -> bytes:
    if not isinstance(value, str) or len(value) > 4096:
        raise UnsupportedPasswordHash("Invalid Base64 field")

    try:
        return base64.b64decode(value, validate=True)
    except (ValueError, base64.binascii.Error) as exc:
        raise UnsupportedPasswordHash("Invalid Base64") from exc


def inspect_scrypt_record(record: dict) -> dict:
    if not isinstance(record, dict):
        raise UnsupportedPasswordHash("Invalid scrypt record")
    if record.get("scheme") != "scrypt":
        raise UnsupportedPasswordHash("Wrong KDF scheme")
    if record.get("format_version") != 1:
        raise UnsupportedPasswordHash("Unsupported record version")

    n, r, p, dklen = (
        record.get("N"), record.get("r"),
        record.get("p"), record.get("dklen"),
    )

    # type(value) is int loại bỏ bool (bool là subclass của int).
    if any(type(x) is not int for x in (n, r, p, dklen)):
        raise UnsupportedPasswordHash("KDF parameters must be integers")

    if n <= 1 or (n & (n - 1)) != 0:
        raise UnsupportedPasswordHash("N must be a power of two")
    if not (1 <= r <= 32 and 1 <= p <= 8):
        raise UnsupportedPasswordHash("scrypt r/p outside policy")
    if not (16 <= dklen <= 64):
        raise UnsupportedPasswordHash("scrypt dklen outside policy")

    # Ngưỡng minh họa: giới hạn vùng nhớ lõi 256 MiB.
    if 128 * n * r > 256 * 1024 * 1024:
        raise UnsupportedPasswordHash("scrypt memory outside policy")

    salt = decode_b64_strict(record.get("salt_b64"))
    digest = decode_b64_strict(record.get("digest_b64"))
    if not (16 <= len(salt) <= 64) or len(digest) != dklen:
        raise UnsupportedPasswordHash("Invalid salt or digest length")

    return {
        "scheme": "scrypt",
        "N": n, "r": r, "p": p,
        "dklen": dklen,
        "salt": salt, "digest": digest,
    }
~~~

**Lưu ý:** Validator trên là **mẫu hướng dẫn**, không thay thế toàn bộ kiểm tra của provider. Phải giới hạn thêm **thời gian CPU, tổng lượng công việc và memory overhead** trên hạ tầng; kiểm tra giới hạn số phép KDF đồng thời và maxmem (nếu API có). Không coi 256 MiB là ngưỡng tiêu chuẩn bắt buộc.

Sau khi metadata hợp lệ, bộ xác minh mới gọi **hashlib.scrypt** hoặc thư viện đã phê duyệt với **chính N/r/p/salt/dklen của bản ghi**. Không dùng cấu hình tạo mới để xác minh hash cũ. Nếu so raw digest cấp thấp, sử dụng **hmac.compare_digest()** với dữ liệu đã kiểm tra độ dài, không dùng phép so chuỗi thông thường rồi tự khẳng định có bảo đảm timing-safe.

## 7. Đọc tham số PBKDF2-HMAC

PBKDF2 thường cần metadata tách riêng, trừ khi ứng dụng chọn một định dạng encoded hash có đầy đủ trường.

| Trường | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| **scheme** | pbkdf2-hmac | Chọn đúng nhóm thuật toán. |
| **prf** | sha256 | Hàm HMAC/PRF của PBKDF2, không phải hash password một lần. |
| **iterations** | 300000 | Số vòng lặp KDF; **minh họa**, không phải khuyến nghị cố định. |
| **salt** | 16 byte ngẫu nhiên | Salt riêng cho từng bản ghi. |
| **dklen** | 32 byte | Độ dài kết quả dẫn xuất. |
| **format_version** | 1 | Diễn giải schema và byte encoding. |

PBKDF2-HMAC-SHA256 **khác** với SHA-256(password). PBKDF2 dùng nhiều vòng HMAC với salt và tham số lưu rõ; SHA-256 đơn thuần quá nhanh để dùng làm password hash trước dò đoán ngoại tuyến.

~~~json
{
  "scheme": "pbkdf2-hmac",
  "format_version": 1,
  "prf": "sha256",
  "iterations": 300000,
  "dklen": 32,
  "salt_b64": "<random-salt-base64>",
  "digest_b64": "<derived-key-base64>",
  "password_input_profile": "raw_utf8_v0"
}
~~~

### Python: đọc metadata rồi xác minh qua API chuẩn

~~~python
import hashlib
import hmac


def inspect_pbkdf2_record(record: dict) -> dict:
    if not isinstance(record, dict):
        raise UnsupportedPasswordHash("Invalid PBKDF2 record")
    if (
        record.get("scheme") != "pbkdf2-hmac"
        or record.get("format_version") != 1
    ):
        raise UnsupportedPasswordHash("Unsupported PBKDF2 format")

    prf = record.get("prf")
    iterations = record.get("iterations")
    dklen = record.get("dklen")

    if prf not in ("sha256", "sha512"):
        raise UnsupportedPasswordHash("Unsupported PBKDF2 PRF")
    if type(iterations) is not int or not (
        100_000 <= iterations <= 5_000_000
    ):
        raise UnsupportedPasswordHash("Iterations outside policy")
    if type(dklen) is not int or not (16 <= dklen <= 64):
        raise UnsupportedPasswordHash("Invalid PBKDF2 dklen")

    salt = decode_b64_strict(record.get("salt_b64"))
    digest = decode_b64_strict(record.get("digest_b64"))
    if not (16 <= len(salt) <= 64) or len(digest) != dklen:
        raise UnsupportedPasswordHash("Invalid PBKDF2 salt/digest")

    return {
        "prf": prf,
        "iterations": iterations,
        "dklen": dklen,
        "salt": salt,
        "digest": digest,
    }


def verify_pbkdf2(
    password_bytes: bytes, record: dict
) -> bool:
    info = inspect_pbkdf2_record(record)

    candidate = hashlib.pbkdf2_hmac(
        info["prf"],
        password_bytes,
        info["salt"],
        info["iterations"],
        dklen=info["dklen"],
    )
    return hmac.compare_digest(candidate, info["digest"])
~~~

Các cận **100.000 đến 5.000.000 iterations** trong code chỉ là **giới hạn minh họa**, không phải khẳng định mức nào là đúng cho mọi hồ sơ tuân thủ và bản ghi cũ. Tham số thật phải dựa trên hướng dẫn hiện hành, mức rủi ro, benchmark và sự tương thích. Với tài khoản legacy ít iterations hơn, hãy xử lý bằng chính sách migration/reset được kiểm thử, không bật một rule mới rồi âm thầm khóa hết.

Phải chuẩn bị **password_bytes theo input profile đã lưu** trước khi gọi verify_pbkdf2; đừng mặc định mọi mật khẩu legacy từng dùng NFC hoặc UTF-8 theo cùng cách.

## 8. Thư viện nào có API đọc parameter, thư viện nào cần schema riêng?

**Không có một API chung cho tất cả KDF và mọi ngôn ngữ.**

| Thuật toán | Cách đọc parameter thường gặp | Khuyến nghị |
| --- | --- | --- |
| **Argon2id** | PHC string và API **extract_parameters()** của argon2-cffi. | Ưu tiên thư viện parse; kiểm tra Type.ID, version, cost và độ dài. |
| **bcrypt** | MCF prefix/cost có thể parse bằng thư viện hoặc parser allowlisted. | Đọc cost/version, nhưng verify bằng đúng bcrypt provider hỗ trợ variant. |
| **scrypt** | Một số library tạo format có metadata; API cấp thấp chỉ trả raw derived key. | Lưu N/r/p/salt/dklen trong schema có version hoặc dùng format đã chuẩn hóa của thư viện. |
| **PBKDF2-HMAC** | Phụ thuộc framework/adapter; API lõi có thể không đọc encoded string. | Định nghĩa PRF/iterations/salt/dklen và format version một cách tường minh. |
| **Legacy tùy biến** | Có thể cần parser tương thích có giới hạn. | Chỉ chấp nhận định dạng đã được kiểm kê và kiểm thử; không thử đoán vô hạn. |

Một adapter mật khẩu có thể cung cấp interface:

~~~text
read_parameters(stored_credential) -> ParameterSummary
verify(candidate_password, stored_credential) -> Result
needs_upgrade(ParameterSummary, CurrentPolicy) -> Decision
hash_new(new_password, CurrentPolicy) -> NewStoredCredential
~~~

**Không xuất interface read_parameters như một endpoint public trả salt/digest/cost chi tiết** nếu không có nhu cầu nghiệp vụ rõ ràng. Những thông số này không cần bí mật theo cùng nghĩa với password, nhưng việc tiết lộ credential metadata có thể hỗ trợ kẻ tấn công lập hồ sơ mục tiêu, phân biệt account tồn tại và gây rủi ro riêng tư.

## 9. Parse, validate, verify và rehash phải theo đúng thứ tự

Một luồng đăng nhập có nhiều thuật toán nên được thiết kế tách bạch:

~~~mermaid
sequenceDiagram
    participant User as Người dùng
    participant API
    participant DB as Credential DB
    participant KDF as KDF Adapter

    User->>API: Gửi credential qua TLS
    API->>API: Rate limit, validate kích thước input
    API->>DB: Đọc credential có scheme/revision
    DB-->>API: Stored record
    API->>KDF: read_parameters(record)
    KDF-->>API: Scheme/cost/version/length
    API->>API: Guard tài nguyên và chọn verifier
    API->>KDF: verify(password, stored hash)
    KDF-->>API: Match / mismatch / invalid format
    API->>API: Account state, MFA, session policy
    opt Password khớp và policy cho nâng cấp
        API->>KDF: needs_rehash + hash_new(password)
        KDF-->>API: Hash mới, salt mới
        API->>DB: CAS theo old_hash/revision
        DB-->>API: Updated hoặc conflict
    end
    API-->>User: Kết quả đăng nhập phù hợp
~~~

### Các yêu cầu ở mỗi bước

1. **Nhận request:** HTTPS; giới hạn request body và độ dài mật khẩu hợp lý, không âm thầm truncate hoặc trim.
2. **Chống đoán trực tuyến/DoS:** rate limit theo IP và account, giới hạn số phép KDF memory-hard đồng thời **trước verify**.
3. **Đọc credential mới nhất:** backend lấy scheme/hash/format_version/pepper_version từ DB tin cậy, không tin tham số do client đưa lên.
4. **Parse parameters:** dùng thư viện cấp cao/adapter để đọc thông số, nhưng chỉ coi là **metadata**.
5. **Validate tài nguyên và scheme:** allowlist thuật toán/phiên bản, cận m/t/p/N/r/p/iterations, input profile và kích thước bản ghi.
6. **Verify:** chọn **đúng** KDF và salt/cost **của bản ghi**. Hash sai hoặc thiếu pepper phải fail closed.
7. **Áp chính sách:** account status, MFA và điều kiện cấp session; một verify thành công cũ có thể mất hiệu lực nếu reset/password revision đã thay đổi đồng thời.
8. **Đánh giá nâng cấp:** đọc cost hiện tại và policy hiện hành, chỉ rehash khi có mật khẩu đã xác minh và quy trình cho phép.
9. **Cập nhật nguyên tử:** ghi scheme/hash/profile/revision/pepper_version bằng CAS để không ghi đè reset hoặc đổi mật khẩu khác.

### Không cho KDF tự lấy tham số từ request body

Một API thiết kế sai có thể nhận:

~~~json
{
  "username": "demo@example.test",
  "password": "<candidate>",
  "memory_cost": 2097152,
  "time_cost": 999
}
~~~

**Không sử dụng các trường memory_cost/time_cost do người dùng gửi để chọn công việc xác minh.** Server phải đọc tham số từ **stored credential đã kiểm tra**, rồi áp **cận resource**. Với API tạo hash, chính sách tạo mới do server quyết định. Chấp nhận cost tùy ý từ client có thể khiến một request ép server chi hàng gigabyte RAM hoặc chạy KDF quá lâu.

## 10. Parameter khác policy hiện hành không đồng nghĩa “hash yếu”

Một ứng dụng có thể đổi cấu hình vì bảo mật, tài nguyên hoặc mục tiêu triển khai. Nhưng tham số không phải lúc nào cũng có một thứ tự mạnh/yếu đơn giản.

Ví dụ Argon2id:

| Hash đang lưu | Policy tạo mới | Có thể kết luận ngay? |
| --- | --- | --- |
| m=32768, t=2, p=1 | m=65536, t=3, p=1 | Có thay đổi đáng kể; cần benchmark và lên kế hoạch nâng. |
| m=131072, t=2, p=1 | m=65536, t=3, p=1 | M nhiều hơn nhưng t ít hơn: **không kết luận mức bảo vệ chỉ bằng một phép so**. |
| m=65536, t=3, p=1 | m=65536, t=3, p=1 | Khớp ba tham số chính, nhưng còn algorithm version, salt/hash length, input profile và pepper. |
| bcrypt cost=14 | bcrypt cost=12 | Tự động đưa xuống 12 có thể là downgrade; không làm chỉ vì config mới khác. |
| PBKDF2 PRF=sha1, iterations cao | PBKDF2 PRF=sha256, iterations khác | So sánh PRF/iterations cần chính sách và hồ sơ tương thích, không chỉ đếm vòng. |

**check_needs_rehash()** thường cho biết **không khớp cấu hình** hiện hành, không tự đánh giá mật khẩu có yếu/bị lộ hay không. Với các profile có cost lớn hơn hiện hành, cần quy tắc chống hạ cấp vô ý.

Thay đổi cost cũng không thể thực hiện bằng:

~~~text
stored_hash.parameters = current_policy.parameters
save(stored_hash)
~~~

Muốn tạo hash với cost mới, cần **mật khẩu ứng viên ở dạng đầu vào hợp lệ**, tính lại KDF với **salt mới**, rồi lưu kết quả. Password hashing một chiều nên không thể nâng cost toàn bộ DB khi không biết mật khẩu người dùng.

## 11. Đọc parameter phục vụ migration và rehash-on-login

Giả sử hệ thống đang tồn tại:

- Tài khoản A: bcrypt cost=10.
- Tài khoản B: Argon2id m=32768,t=3,p=1.
- Tài khoản C: Argon2id m=65536,t=3,p=1.
- Tài khoản D: PBKDF2-HMAC-SHA256 với iterations legacy.
- Tài khoản E: bản ghi lỗi hoặc scheme không được hỗ trợ.

Khi đăng nhập:

1. **A:** parse bcrypt cost; verify bằng bcrypt legacy verifier đúng input profile; nếu thành công, tạo **Argon2id mới trực tiếp từ password vừa verify** với salt mới và CAS ghi scheme/hash/revision.
2. **B:** parse Argon2id, verify theo m/t/p cũ; đánh giá nâng cấp và CAS nếu policy cho phép.
3. **C:** verify bình thường, thường không cần rehash nếu toàn bộ profile khớp.
4. **D:** parse PRF/iterations/salt/dklen; verify bằng PBKDF2; sau đó có thể chuyển sang Argon2id theo kế hoạch tương thích.
5. **E:** fail closed, ghi mã lỗi vận hành an toàn và hướng recovery phù hợp; **không tự chấp nhận password** khi đọc parameter lỗi.

### SQL CAS minh họa

~~~sql
UPDATE password_credentials
SET scheme = 'argon2id',
    encoded_hash = :new_argon2id_phc,
    password_input_profile = :new_input_profile,
    pepper_version = :new_pepper_version,
    credential_revision = credential_revision + 1,
    updated_at = now()
WHERE user_id = :user_id
  AND credential_revision = :old_revision
  AND encoded_hash = :old_encoded_hash
  AND scheme = :old_scheme;
~~~

**Chỉ coi cập nhật thành công nếu affected_rows = 1**. Nếu 0 hàng, một thao tác đổi/reset hoặc rehash khác có thể đã đi trước: không được retry UPDATE không điều kiện và không cấp phiên dựa vào trạng thái credential đã bị vô hiệu hóa.

Trường **pepper_version** chỉ có khi hệ thống dùng pepper; không thêm giá trị giả. Nếu có nhiều bảng cùng tham gia thay đổi credential/session epoch/outbox, thực hiện **transaction ngắn**. Tạo Argon2id hash mới **ngoài transaction** để không giữ lock DB trong lúc KDF tiêu tốn CPU/RAM, nhưng kiểm tra lại revision ở điểm ghi.

### Đọc parameter cho telemetry mà không lộ bí mật

Có thể thống kê nội bộ:

~~~text
argon2id_m_65536_count
argon2id_t_3_count
bcrypt_cost_10_count
pbkdf2_sha256_legacy_count
unsupported_scheme_count
rehash_success_count
rehash_cas_conflict_count
~~~

Không ghi username + encoded hash, salt/digest nguyên vẹn hoặc password input vào log. Với tập người dùng nhỏ, thống kê theo nhóm quá hẹp vẫn có thể tiết lộ cấu hình xác thực cá nhân; cần hạn chế quyền xem, retention và mức tổng hợp phù hợp.

## 12. Lỗi parsing, downgrade và tấn công tiêu thụ tài nguyên

| Sai lầm | Rủi ro | Cách phòng tránh |
| --- | --- | --- |
| Tin scheme/cost từ request body. | Kẻ tấn công có thể chọn thuật toán yếu hoặc ép KDF chạy quá lâu. | Chỉ lấy từ DB/policy server, validate trước dùng. |
| Chỉ check PHC prefix rồi cho login. | Prefix đúng không chứng minh password đúng. | Verify bằng thư viện chính thức và đánh giá account state. |
| Sửa m/t/p/cost trong hash string. | Metadata không khớp digest; khóa nhầm người dùng. | Rehash từ mật khẩu đã được verify với salt mới. |
| Dùng default current cost để verify tất cả hash. | Credential legacy có cost khác bị xác minh sai. | Verify theo tham số của từng bản ghi. |
| Không giới hạn parameter trước KDF. | Metadata bị sửa có thể gây OOM/CPU DoS. | Guard memory/time/cost, hạn mức concurrency, kiểm kê legacy. |
| Parser tùy biến cho mọi format không được kiểm thử. | Nhầm biến thể, overflow, bỏ qua phần trailing hoặc cho phép scheme confusion. | Dùng API thư viện, format version và allowlist rõ ràng. |
| Coi extract_parameters là kiểm tra digest. | Có thể tin một chuỗi giả mạo chưa verify. | Phân biệt parse metadata và xác minh mật khẩu. |
| Rehash khi mật khẩu sai hoặc trước khi kiểm tra policy. | Kẻ tấn công có thể thay credential không được phép. | Chỉ rehash sau verify và điều kiện account hợp lệ. |
| Thấy needs_rehash=True thì luôn hạ về policy mới. | Có thể làm yếu hash cost cao hơn. | Policy migration có review tradeoff và chống downgrade. |
| Không lưu input profile/pepper version legacy. | Password đúng bị từ chối sau thay thư viện. | Version hóa encoding/normalization và pepper. |
| Cho client xem hash/cost của tài khoản bất kỳ. | Hỗ trợ enumeration và phân tích mục tiêu. | Không lộ metadata ra API public; telemetry an toàn. |
| Rehash cũ ghi đè reset mới. | Tài khoản trở lại mật khẩu đã đổi trước đó. | CAS theo revision/old hash; kiểm tra trước cấp session. |
| Bỏ verify khi thư viện không hỗ trợ format cũ. | Hạ cấp xác thực nghiêm trọng. | Fail closed, giữ legacy verifier được kiểm soát hoặc recovery. |
| Đếm iterations của PBKDF2 nhưng bỏ qua PRF. | Dùng sai thuật toán, không thể verify hoặc đánh giá bảo mật sai. | Lưu và đọc PRF/iterations/salt/dklen đầy đủ. |
| Coi scrypt N là số bất kỳ. | API có thể lỗi hoặc cấp phát không phù hợp. | Power-of-two check và cận N/r/p. |

**Rủi ro đặc biệt:** Một parser có thể đọc được record sai và tạo “thông số hợp lệ bề ngoài”, nhưng thư viện verifier lại diễn giải khác. Không tự tạo một parser riêng rồi tuyên bố tương thích hoàn toàn với mọi triển khai; cần **fixture test** giữa parser và thư viện verify thực tế, nhất là bcrypt legacy prefixes và các format PHC hiếm.

**Không tạo khả năng algorithm downgrade:** Nếu hệ thống đã tạo hash mới bằng Argon2id, một lỗi đọc metadata không được khiến server thử SHA-1, MD5 hoặc plaintext equality rồi chấp nhận. Bộ định tuyến verifier phải **allowlist** theo dữ liệu lưu từ nguồn tin cậy và có kế hoạch xóa legacy có kiểm soát.

## 13. Kiểm thử API đọc parameter

Test cần dùng **hash fixture được tạo bằng mật khẩu kiểm thử**, không đọc hash và mật khẩu production để xây dựng bộ test.

| Trường hợp | Kết quả kỳ vọng |
| --- | --- |
| Argon2id PHC hợp lệ có m/t/p/v | extract_parameters đọc đúng trường và độ dài, không yêu cầu mật khẩu. |
| Argon2id PHC bị thiếu trường hoặc sai Base64 | Parser/verifier xử lý an toàn, không cấp session. |
| PHC có prefix Argon2i nhưng policy chỉ cho Argon2id | Phân loại unsupported hoặc legacy theo policy, không ngầm coi là Argon2id. |
| Argon2id memory/time vượt cận | Từ chối hoặc xử lý riêng có giới hạn, không ép server OOM. |
| Argon2id hash cost cũ | verify bằng cost cũ, sau đó đánh giá rehash. |
| Argon2id hash cost cao hơn current | Không tự downgrade vì check_needs_rehash đánh dấu mismatch. |
| bcrypt $2b$12$... hợp lệ | Đọc version=2b và cost=12, verify bằng provider phù hợp. |
| bcrypt $2a$/$2y$ legacy | Chọn verifier có hỗ trợ thật, không đổi prefix tùy tiện. |
| bcrypt cost không hợp lý hoặc format lỗi | Fail closed, không gọi hash với cost nguy hiểm. |
| scrypt N không phải lũy thừa của 2 | Từ chối trước KDF. |
| scrypt r/p/dklen không đúng kiểu hoặc quá cận | Từ chối có kiểm soát, không cạn RAM. |
| PBKDF2 PRF/iterations/dklen khác bản ghi | Dùng metadata thật, không dùng policy tạo mới để verify. |
| PBKDF2 PRF không được hỗ trợ | Fail closed và hướng recovery/migration. |
| Record có scheme mâu thuẫn tiền tố | Từ chối, không tự sửa hoặc bỏ qua mâu thuẫn. |
| Unicode input profile legacy | Chuẩn bị byte đúng profile rồi verify; không normalize vô điều kiện. |
| Missing pepper/version | Fail closed, không tự bỏ pepper khi KMS lỗi. |
| Hai login cùng nâng hash | CAS bảo vệ revision, không ghi đè nhau thiếu kiểm soát. |
| Rehash và password reset đồng thời | Reset mới không bị rehash cũ ghi đè. |
| Dependency upgrade | Parse, verify và rehash policy vẫn đúng với fixture của bản cũ. |
| Bản ghi bị sửa parameter sau khi tạo hash | Verify thất bại hoặc bị chặn bởi validation; không tự cấp quyền. |

### Ví dụ test Python cho Argon2id

~~~python
# Pseudocode pytest: các hàm inspect_argon2id_hash,
# guard_argon2_params và current_hasher lấy từ module ví dụ.

def test_extract_argon2id_parameters():
    encoded = current_hasher.hash(
        "long-passphrase-for-test-only"
    )

    info = inspect_argon2id_hash(encoded)
    assert info.scheme == "argon2id"
    assert info.version == 19
    assert info.memory_kib == 65536
    assert info.time_cost == 3
    assert info.parallelism == 1
    assert info.salt_bytes == 16
    assert info.digest_bytes == 32
    guard_argon2_params(info)


def test_reject_bad_argon2id_metadata():
    import pytest

    with pytest.raises(UnsupportedPasswordHash):
        inspect_argon2id_hash("not-a-password-hash")


def test_verify_and_rehash_are_separate():
    encoded = current_hasher.hash("example-test-password")
    valid, upgrade = verify_and_assess(
        encoded, "example-test-password"
    )
    assert valid
    assert not upgrade

    wrong, upgrade = verify_and_assess(encoded, "wrong-password")
    assert not wrong
    assert not upgrade
~~~

Đây là các ví dụ kiểm thử tài liệu, **không phải kết quả CI đã chạy**. Với bộ test thật, cần thêm **fixture hash từ các phiên bản thư viện và cost cũ** để phát hiện thay đổi tương thích; chỉ hash rồi verify bằng cùng package đang chạy không đủ chứng minh migration an toàn.

## 14. Checklist triển khai API đọc parameter

1. **Định nghĩa rõ nhiệm vụ API:** đọc metadata, verify password và needs_rehash là ba thao tác khác nhau.
2. Chọn **format/algorithm allowlist**; không tự nhận dạng tùy tiện hoặc lấy scheme/cost từ client.
3. Với **Argon2id**, ưu tiên API thư viện như extract_parameters(), đọc m/t/p/v và độ dài, giữ đúng biến thể.
4. Với **bcrypt**, đọc prefix/cost nhưng verify bằng provider hỗ trợ biến thể thực tế; biết giới hạn input legacy.
5. Với **scrypt**, lưu và kiểm tra **N/r/p/salt/dklen** cùng schema version.
6. Với **PBKDF2**, lưu và kiểm tra **PRF, iterations, salt, dklen**; không nhầm PBKDF2-HMAC với fast SHA-256.
7. Validate **kích thước hash, version, cận memory/CPU, kiểu dữ liệu, Base64** trước khi gọi KDF.
8. Giới hạn **request body, rate limit IP/account, KDF concurrency** để giảm brute force trực tuyến và DoS.
9. Verify bằng **salt và cost cũ của bản ghi**; nếu sai mật khẩu thì không rehash.
10. So policy mới có kiểm soát; **needs_rehash không tự khẳng định yếu hơn** và không được vô tình downgrade.
11. Nếu rehash, hash **mật khẩu vừa verify** với salt mới, ghi scheme/hash/profile/revision bằng **CAS/transaction**.
12. Version hóa **Unicode input profile**, pepper key version và format để có thể đọc legacy.
13. Không log **raw password, encoded hash, salt/digest đầy đủ hoặc pepper**; metric tổng hợp chỉ lưu thông số không bí mật cần thiết.
14. Có regression test cho hash cũ, format hỏng, cost quá lớn, algorithm confusion, concurrent reset và dependency upgrade.
15. Triển khai **read-old/read-new trước write-new**, có đường rollback và recovery khi không còn hỗ trợ hash legacy.

**Ghi nhớ:** API đọc parameter giúp hệ thống biết **hash đã lưu được tạo như thế nào**, nhưng tự nó **không chứng minh mật khẩu đúng**. Hãy parse bằng thư viện/format tin cậy, kiểm tra giới hạn tài nguyên, verify theo scheme/salt/cost **của bản ghi**, rồi mới quyết định nâng cấp theo policy. Tạo hash mới luôn cần **mật khẩu vừa được xác minh hoặc mật khẩu mới do người dùng cung cấp**, salt mới và cập nhật có điều kiện. Cách làm đó giữ được tính tương thích, chống DoS và bảo vệ luồng xác thực khi thay đổi Argon2id, bcrypt, scrypt hoặc PBKDF2.

**Tài liệu tham khảo:** [argon2-cffi API — PasswordHasher và extract_parameters](https://argon2-cffi.readthedocs.io/en/stable/api.html), [RFC 9106 — Argon2 Memory-Hard Function](https://www.rfc-editor.org/rfc/rfc9106), [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html), [Python hashlib: scrypt và pbkdf2_hmac](https://docs.python.org/3/library/hashlib.html), [Python hmac.compare_digest](https://docs.python.org/3/library/hmac.html), [Node.js crypto.scrypt](https://nodejs.org/api/crypto.html), [NIST SP 800-63B](https://pages.nist.gov/800-63-4/sp800-63b.html). Khi đưa vào ứng dụng thực, đối chiếu phiên bản API, thư viện verify, dữ liệu legacy và chính sách bảo mật đang áp dụng.
