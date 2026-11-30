# Version của định dạng lưu trữ password hash

> **Chương:** Định dạng lưu trữ
>
> **Học phần:** SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING — lưu và xác minh mật khẩu an toàn trước nguy cơ dò đoán ngoại tuyến; phân biệt password hashing với mã hóa thông thường; so sánh Argon2id, bcrypt, scrypt, PBKDF2; thực hành salt, hiệu chỉnh chi phí, nâng cấp hash và bảo vệ luồng đăng nhập.
>
> **Mục tiêu:** Hiểu vì sao password hash cần thông tin version, phân biệt các lớp version, đọc metadata định dạng PHC của Argon2id và xây dựng quy trình xác minh/nâng cấp nhiều thế hệ hash mà không làm mất khả năng đăng nhập.

## 1. Version của định dạng là gì?

Một dịch vụ tồn tại nhiều năm có thể lưu mật khẩu được tạo ở các giai đoạn khác nhau: tài khoản cũ sử dụng PBKDF2, nhóm khác dùng bcrypt, tài khoản mới dùng Argon2id. Ngay cả những hash Argon2id cũng có thể được tạo với các tham số m/t/p khác nhau. Nếu chỉ lưu một chuỗi digest mà không có thông tin diễn giải, hệ thống khó biết cách xác minh từng bản ghi.

**Storage format version** (phiên bản định dạng lưu trữ) xác định cách ứng dụng **đọc và hiểu cấu trúc** một bản ghi password hash: trường nào được lưu, định dạng byte/Base64/PHC nào được dùng, thuật toán nào hợp lệ và trình xác minh cần được chọn ra sao.

Ví dụ mô hình minh họa:

~~~text
Hệ thống đời đầu:
  format_version = 1
  scheme = pbkdf2_sha256
  iterations = 200000
  salt = <Base64>
  digest = <Base64>

Hệ thống mới:
  format_version = 2
  scheme = argon2id
  encoded_hash = $argon2id$v=19$m=65536,t=3,p=1$...$...

Khi tăng chi phí Argon2id:
  vẫn format_version = 2, scheme = argon2id
  encoded_hash chứa giá trị m/t/p mới và salt mới
~~~

Các giá trị trên chỉ diễn giải cấu trúc, **không phải hash hợp lệ**. Version giúp chọn đúng phương thức đọc, nhưng **version cao hơn không tự động đồng nghĩa bảo mật hơn**: an toàn vẫn phụ thuộc thuật toán, chi phí, salt, entropy mật khẩu và biện pháp bảo vệ đăng nhập.

## 2. Phân biệt version của định dạng, thuật toán và chính sách

Cụm từ “version của hash” có thể ám chỉ nhiều khái niệm khác nhau:

| Loại thông tin | Chức năng | Ví dụ | Khi thay đổi |
| --- | --- | --- | --- |
| **Format/schema version** | Cách ứng dụng đóng gói và đọc bản ghi. | format 1 lưu nhiều cột PBKDF2, format 2 lưu PHC Argon2id. | Khi thay đổi cấu trúc dữ liệu hoặc quy tắc đọc. |
| **Algorithm identifier** | Tên thuật toán xác minh. | argon2id, bcrypt, scrypt, pbkdf2_sha256. | Khi chuyển thuật toán. |
| **Algorithm version** | Phiên bản của chính thuật toán. | Argon2 v=19, tương ứng 0x13. | Khi định nghĩa thuật toán thay đổi. |
| **Cost/work factor** | Tài nguyên phải dùng để hash và verify. | Argon2id m=65536, t=3, p=1; bcrypt cost=12. | Khi muốn tăng độ khó dò đoán và đủ tài nguyên. |
| **Policy revision** | Chính sách hiện hành để đánh giá hash có cần nâng cấp. | password-policy-2026-11. | Khi ngưỡng chi phí hoặc quy định đổi. |
| **Pepper key version** | Chọn bí mật pepper nằm ngoài database. | pepper_version=3. | Khi luân chuyển pepper. |
| **Record revision** | Phát hiện cập nhật đồng thời trên cùng bản ghi. | password_revision=17. | Sau mỗi lần thay mật khẩu hoặc rehash. |

Không nên sử dụng chung một trường mang tên version cho nhiều mục đích:

- **format_version = 2** nghĩa là ứng dụng sử dụng schema số 2.
- **Argon2id v=19** chỉ phiên bản thuật toán, không phải schema 19 hay năm 2019.
- **Argon2id t=3** là số lượt xử lý bộ nhớ, không phải version thứ ba.
- **pepper_version = 3** là định danh khóa bí mật, không phải số vòng băm.
- **password_revision** hữu ích cho cập nhật có điều kiện, không phản ánh sức mạnh của hash.

Ứng dụng không bắt buộc phải tạo tất cả những trường trên. Chỉ lưu metadata cần thiết; tránh nhân bản cùng một thông số vào hai nơi nếu có nguy cơ chúng mâu thuẫn.

## 3. Version trong định dạng PHC của Argon2id

Argon2id thường lưu theo **PHC string format**, một chuỗi tự mô tả có thuật toán, phiên bản, chi phí, salt và kết quả:

~~~text
$argon2id$v=19$m=65536,t=3,p=1$<salt-base64>$<digest-base64>
~~~

| Thành phần | Ý nghĩa |
| --- | --- |
| **argon2id** | Biến thể Argon2 dùng cho password hashing. |
| **v=19** | Phiên bản Argon2, viết thập phân của 0x13. |
| **m=65536** | Memory cost theo KiB: 65.536 KiB = 64 MiB. |
| **t=3** | Time cost: số lượt xử lý, không phải số giây. |
| **p=1** | Parallelism/lane của phép hash. |
| **salt** | Dữ liệu ngẫu nhiên riêng cho lần tạo hash. |
| **digest** | Kết quả mật mã dùng để kiểm tra ứng viên mật khẩu. |

Một số dữ liệu Argon2 cũ có thể sử dụng **v=16** (0x10). Không được chỉ thay chuỗi v=16 thành v=19 rồi coi là nâng cấp thành công: hai phiên bản có quy tắc tính toán khác nhau, cần **verify bằng đúng phiên bản cũ** nếu được thư viện/chính sách hỗ trợ rồi hash lại **mật khẩu vừa nhập** bằng phiên bản hiện hành.

Đổi m, t, p có thể **không cần tăng format_version** của ứng dụng. Chẳng hạn hai hash:

~~~text
$argon2id$v=19$m=19456,t=2,p=1$...$...
$argon2id$v=19$m=65536,t=3,p=1$...$...
~~~

cùng thuộc thuật toán Argon2id v=19; sự khác biệt là tham số chi phí và salt/digest. Trong lần verify, thư viện lấy **m/t/p đã lưu** từ chuỗi hash cũ. Khi cần, ứng dụng tạo một hash mới với thông số hiện tại và salt mới sau khi mật khẩu được xác minh thành công.

### Ví dụ thư viện cấp cao

~~~python
from argon2 import PasswordHasher, Type

hasher = PasswordHasher(
    time_cost=3,
    memory_cost=65536,  # KiB, 64 MiB
    parallelism=1,
    salt_len=16,
    hash_len=32,
    type=Type.ID,
)

password = "Mat khau minh hoa du dai 2026!"
encoded = hasher.hash(password)
assert encoded.startswith("$argon2id$v=19$")
assert hasher.verify(encoded, password)
~~~

Thư viện **argon2-cffi** tự tạo salt, lưu các tham số cùng digest và cung cấp API verify. Mật khẩu trong ví dụ là giả lập. Không tự nối mật khẩu và salt rồi chạy SHA-256; SHA-256 là hàm băm nhanh, không phải password hashing chuyên dụng có chi phí cao.

## 4. Version ở bcrypt, scrypt và PBKDF2

Không có một cách đóng gói version dùng chung bắt buộc cho mọi thuật toán.

| Thuật toán | Cách nhận diện thường gặp | Metadata phải giữ để verify |
| --- | --- | --- |
| **Argon2id** | Chuỗi PHC bắt đầu bằng tên thuật toán. | Algorithm version, m, t, p, salt, digest. |
| **bcrypt** | Tiền tố như $2a$, $2b$, $2y$ tùy hệ thống. | Biến thể bcrypt, cost, salt, hash. |
| **scrypt** | Có thể là chuỗi tự mô tả theo thư viện hoặc nhiều cột riêng. | N, r, p, salt, digest length, encoding. |
| **PBKDF2-HMAC** | Thường là định dạng do framework/ứng dụng quy định. | PRF (ví dụ HMAC-SHA256), iterations, salt, digest. |

Với bcrypt, ví dụ **$2b$12$...** có phần $2b$ biểu thị biến thể và số **12** là cost; 12 không phải version. Không nên sửa tiền tố các biến thể bcrypt bằng thay chuỗi nếu chưa chứng minh tính tương thích. Nhiều triển khai bcrypt cũ chỉ xử lý **72 byte đầu** của mật khẩu: vấn đề này đặc biệt quan trọng khi hỗ trợ passphrase dài hoặc Unicode.

Với scrypt/PBKDF2, tên thuật toán và số vòng không thể suy ra an toàn chỉ từ độ dài digest. Một giá trị 32 byte cũng có thể do rất nhiều thuật toán tạo ra. Khi hệ thống cũ dùng định dạng riêng, phải kiểm kê đúng tham số và mã hóa trước khi viết verifier tương thích.

Ví dụ một đối tượng legacy tự định nghĩa:

~~~json
{
  "format_version": 1,
  "scheme": "pbkdf2_sha256",
  "iterations": 200000,
  "salt_b64": "<base64-salt>",
  "digest_b64": "<base64-digest>"
}
~~~

Số vòng 200.000 ở đây là **metadata giả định của bản ghi cũ**, không phải khuyến nghị tạo PBKDF2 hash mới. Không được thay iterations của bản ghi cũ bằng cấu hình mới trước khi verify.

## 5. Thiết kế database có format version rõ ràng

Khi có cả hai thế hệ hash, một schema minh họa:

~~~text
users
  id
  password_format_version      # 1 = PBKDF2 nhiều cột, 2 = PHC Argon2id
  password_scheme              # pbkdf2_sha256 | argon2id
  password_hash                # digest legacy hoặc PHC
  legacy_salt_b64              # nullable, chỉ với format 1
  legacy_iterations            # nullable, chỉ với format 1
  password_revision            # quản lý thay đổi đồng thời
  password_changed_at
~~~

Đối với Argon2id, **một chuỗi PHC đã chứa salt và cost**, vì vậy không bắt buộc có thêm cột salt/memory_cost để xác minh. Nếu ứng dụng lưu cả thông số ngoài PHC để làm báo cáo, cần định nghĩa **nguồn sự thật** và từ chối bản ghi mâu thuẫn.

Các ràng buộc quan trọng:

1. Tổ hợp **format_version=2 + scheme=argon2id** phải đi với chuỗi PHC Argon2id hợp lệ. Nếu bên trong bắt đầu bằng tiền tố bcrypt, không thử bcrypt để “cứu” dữ liệu.
2. **Format 1** phải có đúng trường salt, iterations và digest được kiểm chứng; thiếu metadata không thể được thay bằng salt hoặc vòng lặp mặc định.
3. **Pepper version**, nếu có, là trường riêng định tuyến bí mật nằm trong secret manager/HSM. Không đặt chính pepper cạnh password hash.
4. Nếu hệ thống từng trim mật khẩu, chuyển encoding hoặc chuẩn hóa Unicode, **quy tắc legacy** cũng phải được ghi rõ khi verify; đổi format không tự cho phép thay đổi giá trị mật khẩu.
5. Server kiểm soát metadata và quyền ghi; **client không được chỉ định thuật toán/version** để quyết định cách xác minh.

## 6. Version-aware verification: đọc đúng, không tự downgrade

Bộ xác minh nhiều phiên bản cần chọn thuật toán từ **bản ghi tin cậy ở server** thay vì cố đoán từ mật khẩu hoặc thử mọi phương án đến khi khớp.

~~~mermaid
flowchart TD
    A["Yêu cầu đăng nhập"] --> B["Rate limit + giới hạn input"]
    B --> C["Nạp bản ghi format_version + scheme"]
    C --> D{"Version và scheme có hợp lệ?"}
    D -- "format 1 PBKDF2" --> E["Đọc salt + iterations legacy"]
    D -- "format 2 Argon2id" --> F["Kiểm tra PHC và giới hạn m/t/p"]
    D -- "Không hỗ trợ" --> X["Fail closed; khôi phục/reset"]
    E --> G["Verify bằng PBKDF2-HMAC đúng metadata"]
    F --> H["Thư viện Argon2id verify"]
    G --> I{"Mật khẩu khớp?"}
    H --> I
    I -- "Không" --> J["Báo lỗi chung; không rehash"]
    I -- "Có" --> K["Kiểm tra MFA/chính sách"]
    K --> L{"Scheme/cost đã đạt chính sách?"}
    L -- "Chưa" --> M["Rehash mật khẩu vừa nhập, salt mới"]
    M --> N["Cập nhật nguyên tử bằng CAS"]
    L -- "Rồi" --> O["Thiết lập phiên an toàn"]
    N --> O
~~~

**Nguyên tắc fail closed:** gặp version lạ, thiếu salt, scheme không hỗ trợ hoặc hash hỏng thì không được bỏ qua mật khẩu, không chuyển sang so sánh SHA-1 đơn thuần và không tự thử tất cả thuật toán. Trả thông báo xác thực chung cho bên ngoài, cảnh báo lỗi metadata ở kênh vận hành và đưa tài khoản hợp lệ vào luồng khôi phục khi cần.

**Kiểm soát tài nguyên:** Format tự mô tả có thể chứa cost. Nếu m/t/p hay iterations cực lớn, một verifier không kiểm soát có thể tiêu thụ CPU/RAM nghiêm trọng. Hãy kiểm tra độ dài bản ghi, dạng ký tự, version và **giới hạn cost của từng phiên bản hỗ trợ** trước phép hash nặng. Không tin nguyên vẹn vào metadata hash bị lỗi hoặc do đối thủ có quyền sửa DB tạo ra.

## 7. Ví dụ Python: đọc hai version và chuẩn bị nâng cấp

Ví dụ sau minh họa một hệ thống **đã xác định chính xác** rằng format 1 lưu PBKDF2-HMAC-SHA256 với UTF-8 và một phạm vi iterations cụ thể; format 2 lưu chuỗi PHC Argon2id. Phạm vi legacy trong code là **phạm vi tương thích được khảo sát cho ví dụ**, không phải mức khuyến nghị sản xuất. Khi áp dụng cho cơ sở dữ liệu thực, phải điều chỉnh theo inventory, test vector và hạn mức vận hành đã kiểm chứng.

~~~bash
pip install argon2-cffi
~~~

~~~python
import base64
import binascii
import hashlib
import hmac
import re
from dataclasses import dataclass

from argon2 import PasswordHasher, Type
from argon2.exceptions import (
    InvalidHashError,
    VerificationError,
    VerifyMismatchError,
)


@dataclass(frozen=True)
class PasswordRecord:
    format_version: int
    scheme: str
    hash_value: str
    legacy_salt_b64: str | None = None
    legacy_iterations: int | None = None


class UnsupportedPasswordRecord(Exception):
    """Bản ghi hỏng hoặc không thuộc phiên bản được phép."""


argon = PasswordHasher(
    time_cost=3,
    memory_cost=65536,  # KiB = 64 MiB
    parallelism=1,
    salt_len=16,
    hash_len=32,
    type=Type.ID,
)


def create_current_record(password: str) -> PasswordRecord:
    return PasswordRecord(
        format_version=2,
        scheme="argon2id",
        hash_value=argon.hash(password),
    )


def strict_b64(value: str, max_chars: int) -> bytes:
    if not isinstance(value, str) or len(value) > max_chars:
        raise UnsupportedPasswordRecord("Invalid encoded field")
    try:
        return base64.b64decode(value, validate=True)
    except (binascii.Error, ValueError) as exc:
        raise UnsupportedPasswordRecord("Invalid Base64") from exc


def verify_legacy_pbkdf2(password: str, rec: PasswordRecord) -> bool:
    rounds = rec.legacy_iterations
    # Đã khảo sát dữ liệu legacy của ví dụ; không dùng để tạo hash mới.
    if type(rounds) is not int or not 50_000 <= rounds <= 1_000_000:
        raise UnsupportedPasswordRecord("Unsupported legacy iterations")

    salt = strict_b64(rec.legacy_salt_b64, max_chars=64)
    expected = strict_b64(rec.hash_value, max_chars=64)
    if not (16 <= len(salt) <= 32 and len(expected) == 32):
        raise UnsupportedPasswordRecord("Invalid salt/digest length")

    actual = hashlib.pbkdf2_hmac(
        "sha256", password.encode("utf-8"), salt, rounds, dklen=32
    )
    return hmac.compare_digest(actual, expected)


def validate_supported_argon2id_phc(encoded: str) -> None:
    if not isinstance(encoded, str) or len(encoded) > 512:
        raise UnsupportedPasswordRecord("Invalid PHC size/type")

    # Định dạng PHC chuẩn do thư viện ở bài này tạo ra.
    # Parser production nên do thư viện mật mã đáng tin cậy cung cấp.
    match = re.fullmatch(
        r"[$]argon2id[$]v=19[$]m=([1-9][0-9]*),"
        r"t=([1-9][0-9]*),p=([1-9][0-9]*)"
        r"[$]([A-Za-z0-9+/]+)[$]([A-Za-z0-9+/]+)",
        encoded,
    )
    if match is None:
        raise UnsupportedPasswordRecord("Unsupported Argon2id PHC")

    m, t, p = (int(match.group(i)) for i in (1, 2, 3))
    # Giới hạn cho môi trường DEMO, không phải quy tắc chung.
    if not (8192 <= m <= 131072 and 1 <= t <= 8 and 1 <= p <= 4):
        raise UnsupportedPasswordRecord("Argon2id cost outside limits")


def verify_and_prepare_upgrade(
    password: str, rec: PasswordRecord
) -> tuple[bool, PasswordRecord | None]:
    if rec.format_version == 1 and rec.scheme == "pbkdf2_sha256":
        if not verify_legacy_pbkdf2(password, rec):
            return False, None
        return True, create_current_record(password)

    if rec.format_version == 2 and rec.scheme == "argon2id":
        if rec.legacy_salt_b64 is not None or rec.legacy_iterations is not None:
            raise UnsupportedPasswordRecord("Inconsistent Argon2id fields")
        validate_supported_argon2id_phc(rec.hash_value)

        try:
            argon.verify(rec.hash_value, password)
        except VerifyMismatchError:
            return False, None
        except (InvalidHashError, VerificationError) as exc:
            raise UnsupportedPasswordRecord("Invalid Argon2id hash") from exc

        if argon.check_needs_rehash(rec.hash_value):
            return True, create_current_record(password)
        return True, None

    raise UnsupportedPasswordRecord("Unknown format version/scheme")
~~~

Các điểm cần lưu ý:

- **V1**: server lấy iterations và salt **đã lưu** để verify. Khi đúng, tạo một bản ghi **format 2** từ mật khẩu vừa nhập.
- **V2**: kiểm tra PHC Argon2id v=19 và giới hạn m/t/p; thư viện verify bằng salt/cost trong hash. Nếu chính sách mới yêu cầu, sử dụng API **check_needs_rehash** để tạo hash mới.
- **Argon2id v=19** và **format_version=2** mang ý nghĩa hoàn toàn khác nhau.
- Vùng chấp nhận cost ở đây là **giới hạn minh họa cho một hệ thống**, không thay thế hồ sơ an toàn của tổ chức. Nếu phát hiện dữ liệu Argon2id v=16 hoặc chi phí vượt phạm vi đã hỗ trợ, cần handler riêng được kiểm tra hoặc quy trình khôi phục; **không âm thầm sửa version**.
- Code không kết nối DB hoặc cấp session. Trong thực tế, phải có rate limiting, giới hạn tác vụ hash đồng thời, kiểm soát độ dài input, MFA khi phù hợp, quản lý pepper nếu có và các bước xử lý lỗi kín thông tin người dùng.

### Thử các phiên bản và mật khẩu sai

~~~python
record_v2 = create_current_record("Passphrase minh hoa du dai 2026")
assert record_v2.format_version == 2
assert record_v2.scheme == "argon2id"
assert record_v2.hash_value.startswith("$argon2id$v=19$")

ok, next_record = verify_and_prepare_upgrade(
    "Passphrase minh hoa du dai 2026", record_v2
)
assert ok and next_record is None

bad, next_record = verify_and_prepare_upgrade(
    "Mat khau khong dung", record_v2
)
assert not bad and next_record is None

try:
    verify_and_prepare_upgrade(
        "Bat ky", PasswordRecord(99, "argon2id", record_v2.hash_value)
    )
except UnsupportedPasswordRecord:
    pass
else:
    raise AssertionError("Unsupported version was accepted")
~~~

Đây là ví dụ học tập có thể chạy khi thực hành, **chưa phải bộ kiểm thử đầy đủ của ứng dụng**. Với format 1, cần bổ sung test vector giả lập từ chính hệ thống legacy đã được xác nhận để tránh sai khác encoding, salt, PRF hoặc số vòng.

## 8. Cập nhật version nguyên tử bằng compare-and-swap

Khi một đăng nhập đang rehash mật khẩu PBKDF2 sang Argon2id, người dùng có thể đồng thời đổi hoặc reset mật khẩu trên thiết bị khác. Nếu chỉ UPDATE theo user ID, hash mới từ bản ghi cũ có thể ghi đè lần thay đổi gần nhất.

Đối với schema có **password_revision**, dùng lệnh cập nhật có điều kiện:

~~~sql
UPDATE users
SET password_format_version = :new_format_version,
    password_scheme = :new_scheme,
    password_hash = :new_hash,
    legacy_salt_b64 = NULL,
    legacy_iterations = NULL,
    password_revision = password_revision + 1
WHERE id = :user_id
  AND password_format_version = :old_format_version
  AND password_scheme = :old_scheme
  AND password_hash = :old_hash
  AND password_revision = :old_revision;
~~~

Phải tăng **password_revision** ở mọi thao tác thay đổi hash hoặc mật khẩu. Nếu không có hàng nào được cập nhật, có thể một yêu cầu khác đã nâng cấp hoặc đã reset mật khẩu. Không ghi đè vô điều kiện và không cấp phiên dựa vào trạng thái mật khẩu đã bị thay thế mà chưa kiểm tra lại theo chính sách xác thực.

Không được đưa mật khẩu gốc, chuỗi hash hoặc pepper vào log để tìm lỗi migration. Theo dõi bằng mã lỗi và số liệu tổng hợp: số bản ghi theo format, số rehash thành công, CAS conflict, lỗi định dạng, độ trễ và tài nguyên.

## 9. Rollout, rollback và gỡ phiên bản cũ

Trong hệ thống nhiều instance, phiên bản phần mềm cũ có thể không hiểu hash format mới. Vì vậy triển khai cần tuân theo **đọc được trước, ghi mới sau**:

| Giai đoạn | Khả năng đọc | Định dạng ghi | Mục tiêu |
| --- | --- | --- | --- |
| **Chuẩn bị** | Format 1. | Format 1. | Kiểm kê dữ liệu và xác định verifier legacy đúng. |
| **Mở rộng** | Format 1 + 2. | Tạm thời format 1. | Tất cả instance/API đổi mật khẩu đã đọc được Argon2id PHC. |
| **Chuyển ghi** | Format 1 + 2. | Chỉ format 2. | Không tạo thêm hash legacy; bật rehash khi verify thành công. |
| **Di chuyển dần** | Hai format có giới hạn thời gian. | Chỉ format 2. | Theo dõi hash legacy còn lại và chi phí Argon2id. |
| **Ngừng legacy** | Chỉ format 2; format 1 dẫn tới quy trình reset. | Chỉ format 2. | Loại bỏ verifier/secret cũ khi không còn phụ thuộc hợp lệ. |

**Rollback phải tương thích với dữ liệu đã ghi**. Khi đã lưu format 2, không thể quay về ứng dụng chỉ hiểu format 1 mà vẫn mong các tài khoản mới được đăng nhập. Có thể tạm ngừng tự động rehash khi có sự cố, nhưng vẫn phải giữ khả năng verify Argon2id đã lưu.

Với tài khoản lâu không đăng nhập, rehash không tự xảy ra vì server không có mật khẩu gốc. Phải đặt thời hạn hỗ trợ legacy và có luồng đặt lại mật khẩu đã xác minh danh tính. **Không** chuyển bản ghi PBKDF2 sang Argon2id bằng cách hash lại digest PBKDF2 rồi giả định đã có hash mật khẩu gốc.

### Pepper rotation là một phiên bản riêng

Ví dụ một bản ghi có thể mang đồng thời format 2, Argon2id v=19 và pepper_version=1. Đổi pepper sang v2 **không nhất thiết đổi format**, nhưng với kiểu pre-hash HMAC, thường vẫn cần xác minh mật khẩu thật rồi rehash. Chỉ sửa pepper_version trong database không tạo được hash tương ứng với pepper mới. Nội dung pepper phải được quản lý trong secret manager/HSM, tách khỏi bảng password hash.

## 10. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Nhầm Argon2id v=19 với format_version=19. | Chọn sai schema và parser. | Tách version thuật toán với version ứng dụng. |
| Nhầm t=3 hoặc bcrypt cost=12 là version. | Hiểu sai việc điều chỉnh độ khó. | Cost là tham số thuật toán, không phải schema version. |
| Thay tiền tố Argon2 v=16 thành v=19. | Hash không được tính lại và có thể không verify. | Verify theo phiên bản hỗ trợ rồi rehash từ mật khẩu đúng. |
| Ép verify mọi hash cũ bằng cost mới. | Mật khẩu đúng bị từ chối. | Lấy cost/salt từ bản ghi cũ. |
| Cho client chọn thuật toán hash để xác minh. | Rủi ro algorithm downgrade. | Server định tuyến theo metadata có kiểm soát. |
| Thử bcrypt/PBKDF2/SHA-1 lần lượt tới khi khớp. | Hành vi không xác định, khó audit. | Allowlist đúng tổ hợp version + scheme. |
| Đọc m/t/p hoặc iterations không giới hạn. | Có thể bị ép cấp phát RAM/CPU quá mức. | Kiểm soát kích thước và ngân sách trước verify. |
| Metadata bên ngoài mâu thuẫn với PHC. | Parser có thể hiểu sai và che giấu lỗi dữ liệu. | Một nguồn sự thật và xác nhận tổ hợp hợp lệ. |
| Rollback về instance chỉ biết legacy. | Tài khoản format mới không thể đăng nhập. | Phát hành khả năng đọc format mới trước khi ghi. |
| Cập nhật hash chỉ dựa trên user ID. | Có thể ghi đè thao tác reset mật khẩu đồng thời. | Dùng CAS với password_revision và hash/schema cũ. |

## 11. Tình huống tự kiểm tra

Một hệ thống chứa ba tài khoản:

~~~text
A: format 1, PBKDF2-HMAC-SHA256 với iterations cũ
B: format 2, Argon2id v=19 nhưng m/t thấp
C: format 2, Argon2id v=19 với m/t hiện hành
~~~

**A** phải được verify theo schema PBKDF2 và iterations đã lưu. Nếu đúng, tạo hash Argon2id mới với salt mới và cập nhật thành format 2 bằng CAS.

**B** phải được verify theo m/t **trong PHC cũ**; nếu đúng và policy hiện hành yêu cầu mạnh hơn, tạo PHC mới với m/t mới. **Format version vẫn là 2** vì cách đóng gói không đổi.

**C** được verify bằng Argon2id và không cần rehash nếu đạt policy. Số lần đăng nhập không phải lý do tăng format version.

### Checklist thiết kế

1. Định nghĩa rõ từng format_version và tổ hợp scheme hỗ trợ.
2. Phân biệt version schema, version thuật toán, cost, pepper key và record revision.
3. Hash mới dùng thuật toán password hashing chuyên dụng với salt ngẫu nhiên riêng.
4. Verifier đọc đúng metadata cũ, dùng allowlist và fail closed với version không hỗ trợ.
5. Kiểm soát kích thước record, m/t/p hoặc iterations, số tác vụ hash chạy đồng thời.
6. Kiểm thử format legacy, PHC v=19, hash hỏng, thiếu salt, cost lớn bất thường và mật khẩu sai.
7. Mọi instance đọc được format mới trước khi bật ghi mới; rollback vẫn đọc được hash đã tạo.
8. Chỉ rehash từ **mật khẩu đã xác minh**, dùng salt mới và cập nhật CAS.
9. Duy trì TLS, rate limiting, MFA khi thích hợp, bảo vệ phiên và log không chứa bí mật.
10. Có thời hạn loại bỏ legacy và luồng reset cho tài khoản không hoạt động.

**Ghi nhớ:** Version của định dạng là **hợp đồng đọc dữ liệu** giúp hệ thống xác minh đúng hash của từng thế hệ. Nó không phải tên thuật toán, cost hay chỉ số độ mạnh. Lưu đủ metadata tự mô tả, giới hạn tài nguyên, định tuyến đúng verifier và nâng cấp hash sau đăng nhập hợp lệ giúp hệ thống tăng sức chống dò đoán ngoại tuyến mà vẫn giữ khả năng đăng nhập cho người dùng hiện hữu.

**Tài liệu tham khảo:** [RFC 9106 — Argon2 Memory-Hard Function](https://www.rfc-editor.org/rfc/rfc9106), [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html), [argon2-cffi API](https://argon2-cffi.readthedocs.io/en/stable/api.html), [RFC 7914 — scrypt](https://www.rfc-editor.org/rfc/rfc7914) và [NIST SP 800-63B](https://pages.nist.gov/800-63-4/sp800-63b.html). Đối chiếu phiên bản thư viện và chính sách bảo mật hiện hành trước khi sử dụng production.
