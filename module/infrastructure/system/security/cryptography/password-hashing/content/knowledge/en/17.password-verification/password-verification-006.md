# Xử lý hash không hợp lệ

Khi xác minh mật khẩu, không phải mọi kết quả thất bại đều có nghĩa là **“người dùng nhập sai mật khẩu”**. Có lúc mật khẩu đúng nhưng *password verifier* trong cơ sở dữ liệu đã bị cắt mất một phần, dùng thuật toán không còn được hỗ trợ hoặc chứa tham số vượt giới hạn an toàn. Cũng có lúc hệ thống không đọc được bản ghi hoặc gặp lỗi thư viện. Nếu ứng dụng gộp những tình huống này một cách tùy tiện, nó có thể khóa tài khoản hợp lệ, tạo đường hạ cấp sang cơ chế băm yếu hoặc làm cạn CPU/RAM khi cố xử lý dữ liệu hỏng.

**Nguyên tắc trọng tâm:** phải phân biệt nguyên nhân ở **bên trong hệ thống**, nhưng không tiết lộ qua API rằng tài khoản nào đang tồn tại, mật khẩu nào gần đúng hay thuật toán nào được lưu. Khi verifier sai định dạng hoặc không đáng tin, **từ chối xác thực an toàn (*fail closed*)**, ghi nhận sự cố bằng dữ liệu đã khử nhạy cảm và đưa người dùng sang quy trình phục hồi hợp lệ khi cần.

Bài **“Xử lý hash không hợp lệ”** thuộc chương **Xác minh mật khẩu**, module `SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING`. Module tập trung vào lưu/xác minh mật khẩu trước dò đoán ngoại tuyến, phân biệt password hashing với mã hóa thông thường, so sánh Argon2id, bcrypt, scrypt, PBKDF2, sử dụng salt, điều chỉnh chi phí, nâng cấp hash và bảo vệ luồng đăng nhập. Bài này tập trung vào **phân loại lỗi verifier, kiểm tra an toàn trước khi chạy KDF, cách phản hồi và phục hồi, và cách không biến lỗi dữ liệu thành lỗ hổng xác thực**.

## 1. Hash không hợp lệ là gì?

Ở bước đăng nhập, hệ thống thường lấy một bản ghi *password verifier* có thể chứa thuật toán, phiên bản, tham số chi phí, salt và kết quả hash, ví dụ:

```text
$argon2id$v=19$m=65536,t=3,p=1$<salt-encoded>$<hash-encoded>
```

Các trường `<...>` là **chỗ giữ chỗ minh họa**, không phải chuỗi PHC thật có thể xác minh. Một verifier đúng định dạng giúp thư viện tái tạo phép tính bằng salt và chi phí từng dùng; ứng dụng **không cần và không thể giải mã ngược** để lấy mật khẩu gốc.

Trong bài này, **hash không hợp lệ** là tên gọi thực dụng cho tình trạng *verifier không thể được diễn giải hoặc sử dụng an toàn theo chính sách xác thực*. Nó không đồng nghĩa với “mật khẩu do người dùng nhập sai”.

| Trạng thái | Điều xảy ra | Có phải hash không hợp lệ? | Xử lý chính |
| --- | --- | --- | --- |
| **Sai mật khẩu** | Verifier đầy đủ, thuật toán được hỗ trợ, phép verify chạy thành công nhưng không khớp | **Không** | Từ chối đăng nhập; áp dụng kiểm soát thử sai |
| **Đúng mật khẩu** | Verifier hợp lệ và phép kiểm tra khớp | Không | Tiếp tục MFA/kiểm tra phiên; xét rehash |
| **Bản ghi rỗng, bị cắt hoặc sai cú pháp** | Không phân tích được cấu trúc, salt/hash thiếu hoặc hỏng mã hóa | **Có** | Không đoán lại cấu trúc, không xác thực; ghi lỗi nội bộ |
| **Thuật toán/phiên bản không hỗ trợ** | Parser đọc được tên nhưng hệ thống không có bộ xác minh được cho phép | Không dùng được theo chính sách | Từ chối an toàn; quy trình legacy/khôi phục |
| **Tham số bất thường** | Cost, memory, iterations, chiều dài dữ liệu vượt giới hạn | Không được phép xử lý | Từ chối **trước khi gọi** KDF đắt tài nguyên |
| **Thiếu pepper hoặc secret manager lỗi** | Bản ghi có thể nguyên vẹn nhưng bí mật máy chủ không sẵn sàng | **Không nhất thiết**; đây là lỗi phụ thuộc | Không bỏ qua pepper; xử lý như lỗi hạ tầng |
| **Cơ sở dữ liệu, HSM hoặc thư viện gặp sự cố** | Không thể hoàn tất phép xác minh đáng tin cậy | Không kết luận hash sai | Không cấp phiên; theo dõi và xử lý lỗi hệ thống |

Điều phân biệt đặc biệt quan trọng: **một verifier hợp lệ với mật khẩu sai không phải là “corrupt hash”**. Ngược lại, thư viện báo lỗi phân tích hoặc thuật toán không được hỗ trợ **không chứng minh mật khẩu người dùng sai**.

## 2. Tại sao không được đoán hoặc tự sửa hash hỏng?

Ví dụ một hệ thống lưu hash Argon2id, nhưng cột database bị giới hạn khiến phần cuối bị cắt:

```text
Đúng về hình dạng:
$argon2id$v=19$m=65536,t=3,p=1$<salt>$<hash>

Bị cắt / hỏng:
$argon2id$v=19$m=65536,t=3,p=1$<salt>$
```

Nếu ứng dụng gặp lỗi rồi **thử tạo salt mới**, chuyển sang `SHA-256(password)`, đoán chuỗi salt còn thiếu hoặc tự rút ngắn hash, nó không phục hồi được verifier gốc. Tệ hơn, một nhánh fallback yếu có thể biến lỗi định dạng thành lỗ hổng xác thực.

Những nguyên tắc bất biến:

1. **Không sửa metadata để “khớp” mật khẩu.** Thay `argon2id` thành `bcrypt` hoặc đổi `m,t,p` trong chuỗi đã lưu không tạo được hash hợp lệ mới.
2. **Không tạo verifier mới từ một mật khẩu chưa được xác minh.** Chỉ rehash sau khi mật khẩu được kiểm tra đúng bằng bản ghi hiện có, hoặc sau một quy trình đặt lại mật khẩu đã xác thực chủ sở hữu.
3. **Không thử thuật toán ngẫu nhiên đến khi có kết quả khớp.** Chỉ dùng algorithm identifier và các định dạng legacy **được phê duyệt, có nguồn gốc rõ ràng**.
4. **Không biến lỗi thư viện thành “đăng nhập thành công”.** Ngoại lệ phải dẫn tới từ chối hoặc lỗi có kiểm soát, không đi qua nhánh tạo session.
5. **Không ghi đè verifier hỏng bằng dữ liệu tự đoán.** Bảo tồn thông tin phục vụ kiểm tra nội bộ theo chính sách, hạn chế truy cập và phục hồi đúng cách.

## 3. Chuỗi xác minh mật khẩu có kiểm tra lỗi

Một thiết kế xác thực nên có các bước rõ ràng thay vì gọi một hàm hash và chỉ bắt một ngoại lệ chung.

```mermaid
flowchart TD
    A[Nhận yêu cầu đăng nhập qua TLS] --> B[Kiểm soát input, rate limit]
    B --> C[Đọc credential phía server]
    C --> D{Có password verifier hợp lệ để xử lý?}
    D -->|Không, thiếu hoặc hỏng| X[Từ chối an toàn, phân loại lỗi nội bộ]
    D -->|Có| E[Parse và kiểm tra thuật toán/phiên bản/cost]
    E --> F{Thuộc allowlist và giới hạn tài nguyên?}
    F -->|Không| X
    F -->|Có| G[Verify bằng thư viện phù hợp và tham số đã lưu]
    G --> H{Kết quả?}
    H -->|Không khớp| J[Từ chối đăng nhập, kiểm soát thử sai]
    H -->|Lỗi hệ thống| X
    H -->|Khớp| K[Xét rehash nếu cần]
    K --> L[MFA, kiểm tra chính sách và tạo phiên]
```

Phần **parse và kiểm tra trước khi gọi KDF** rất quan trọng: một verifier chứa cost cực lớn có thể khiến việc gọi thư viện tiêu tốn nhiều RAM/CPU. Trong ứng dụng có nhiều thuật toán, cần chọn API xác minh đúng cho từng loại, chứ không để client gửi `algorithm=...` tùy ý.

### Dữ liệu cần kiểm tra

| Nhóm kiểm tra | Ví dụ | Mục đích |
| --- | --- | --- |
| Kiểu và kích thước tổng | Chuỗi ASCII/UTF-8 đúng schema, không dài bất thường | Tránh parser nhận dữ liệu khổng lồ hoặc sai kiểu |
| Algorithm identifier | `argon2id`, biến thể bcrypt, `pbkdf2-hmac-sha256` | Không chấp nhận thuật toán không được duyệt hoặc hạ cấp |
| Phiên bản | `v=19` với Argon2id; biến thể bcrypt mà thư viện hỗ trợ | Xác minh đúng phép tính lịch sử |
| Cost và tài nguyên | Argon2id `m,t,p`; bcrypt cost; scrypt `N,r,p`; PBKDF2 iterations | Chặn giá trị tiêu thụ CPU/RAM quá lớn |
| Salt và hash | Đúng cú pháp mã hóa, chiều dài và tập ký tự | Không đưa byte lỗi/thiếu vào verify |
| Dữ liệu legacy | Định dạng từng được hệ thống thực sự tạo ra | Duy trì tương thích có kiểm soát |
| Quy tắc mật khẩu thành byte | UTF-8, chuẩn hóa nếu được áp dụng theo chính sách cũ | Không tự làm biến đổi dữ liệu đầu vào gây lỗi xác minh |

**Đừng đặt một tập giới hạn mới rồi tự động khóa mọi bản ghi cũ nằm ngoài tập ấy.** Cần thống kê cấu hình legacy đã phát hành, cho phép xác minh những cấu hình hợp lệ nhưng cần nâng cấp và có kế hoạch khôi phục cho cấu hình không còn an toàn/không thể hỗ trợ. Tuy nhiên, không được chạy một cost vô hạn chỉ để “cố giữ tương thích”.

## 4. Phân loại lỗi theo nội bộ, phản hồi kín đáo ra bên ngoài

API đăng nhập không nên có những câu như “tài khoản này lưu bcrypt hỏng”, “email tồn tại nhưng hash sai” hoặc “thuật toán quá cũ”. Những chi tiết đó giúp người ngoài suy luận dữ liệu xác thực hoặc trạng thái tài khoản.

| Mã nội bộ minh họa | Nguyên nhân | Hành vi máy chủ | Phản hồi người dùng |
| --- | --- | --- | --- |
| `CREDENTIAL_MISMATCH` | Verifier hợp lệ, mật khẩu không khớp | Từ chối, ghi nhận thử sai theo chính sách | Thông báo đăng nhập không thành công mang tính chung |
| `CREDENTIAL_RECORD_MISSING` | Không có password credential; có thể là tài khoản dùng phương thức khác | Không tự tạo mật khẩu; xử lý theo mô hình tài khoản | Không tiết lộ trực tiếp sự tồn tại tài khoản |
| `VERIFIER_MALFORMED` | Chuỗi bị cắt, sai encoding hoặc thiếu trường | Từ chối, cảnh báo dữ liệu, hỗ trợ phục hồi | Thông báo không thể xác thực, chỉ dẫn kênh khôi phục |
| `VERIFIER_UNSUPPORTED` | Thuật toán hoặc phiên bản không được phép | Từ chối, kích hoạt quy trình legacy/khôi phục | Không công bố thuật toán |
| `VERIFIER_COST_REJECTED` | Chi phí vượt giới hạn đã phê duyệt | Từ chối **trước KDF**, cảnh báo | Thông báo không thể xác thực |
| `DEPENDENCY_UNAVAILABLE` | DB, pepper service hoặc HSM gián đoạn | Không thử bypass; báo lỗi vận hành | Thông báo chung, đề nghị thử lại sau |
| `VERIFY_INTERNAL_ERROR` | Lỗi thư viện hoặc lỗi logic không dự kiến | Từ chối, đo mức ảnh hưởng, điều tra | Thông báo chung, không hiện stack trace |

Các mã là **ví dụ thiết kế nội bộ**, không phải chuẩn bắt buộc cho mọi sản phẩm. Trong một hệ thống thật, chính sách response có thể dùng cùng mã HTTP hoặc nhóm mã phù hợp, nhưng cần tránh lộ thông tin qua body, headers, thời gian và thông báo lỗi khác nhau một cách có thể khai thác.

Điểm quan trọng: **ghi nhận khác biệt ở phía server** để vận hành phát hiện dữ liệu hỏng, nhưng **đừng nói sai với người dùng rằng mật khẩu của họ chắc chắn không đúng** nếu hệ thống thực ra không xác minh được.

## 5. Ví dụ với Argon2id: phân biệt mismatch và verifier lỗi

Thư viện `argon2-cffi` cung cấp `PasswordHasher` và các lớp lỗi để phân biệt mật khẩu không khớp với chuỗi verifier sai định dạng/không xác minh được. Đây là cách triển khai thuận lợi hơn việc tự tính lại hash rồi so sánh chuỗi thủ công.

### Mã Python minh họa

```python
import re
from dataclasses import dataclass
from enum import Enum

from argon2 import PasswordHasher
from argon2.exceptions import (
    InvalidHashError,
    VerificationError,
    VerifyMismatchError,
)
from argon2.low_level import Type


class VerifyStatus(str, Enum):
    MATCH = "match"
    MISMATCH = "mismatch"
    INVALID_VERIFIER = "invalid_verifier"


@dataclass(frozen=True)
class VerifyResult:
    status: VerifyStatus
    needs_rehash: bool = False


# Policy chỉ minh họa cho một tập legacy được hỗ trợ.
# Trong production: dùng định dạng/parser chuẩn và policy đã kiểm thử.
ARGON2ID_FORMAT = re.compile(
    r"\$argon2id\$v=19\$m=([0-9]{1,7}),t=([0-9]{1,2}),p=([0-9]{1,2})"
    r"\$[A-Za-z0-9+/]{16,64}\$[A-Za-z0-9+/]{16,128}"
)

hasher = PasswordHasher(
    time_cost=3,
    memory_cost=65536,  # KiB (64 MiB): ví dụ, không phải policy chung.
    parallelism=1,
    hash_len=32,
    salt_len=16,
    type=Type.ID,
)


def preflight_argon2id(saved: object) -> bool:
    if not isinstance(saved, str) or len(saved) > 512:
        return False
    match = ARGON2ID_FORMAT.fullmatch(saved)
    if match is None:
        return False

    m, t, p = map(int, match.groups())
    # Ví dụ giới hạn tài nguyên, PHẢI điều chỉnh cho dữ liệu legacy hợp lệ.
    return (
        16384 <= m <= 262144
        and 1 <= t <= 10
        and 1 <= p <= 4
        and m >= 8 * p
    )


def verify_password(password: str, saved: object) -> VerifyResult:
    if not preflight_argon2id(saved):
        return VerifyResult(VerifyStatus.INVALID_VERIFIER)

    try:
        hasher.verify(saved, password)
        return VerifyResult(
            VerifyStatus.MATCH,
            needs_rehash=hasher.check_needs_rehash(saved),
        )
    except VerifyMismatchError:
        # Verifier đủ cấu trúc để kiểm tra, nhưng mật khẩu không khớp.
        return VerifyResult(VerifyStatus.MISMATCH)
    except (InvalidHashError, VerificationError):
        # Bao gồm trường hợp lỗi định dạng hoặc thư viện không xác minh được.
        return VerifyResult(VerifyStatus.INVALID_VERIFIER)


# Phác thảo luồng tầng ứng dụng:
# saved = credentials_repo.find_password_verifier(user_id)
# result = verify_password(password_input, saved)
# if result.status is VerifyStatus.MATCH:
#     if result.needs_rehash:
#         new_value = hasher.hash(password_input)  # salt mới
#         credentials_repo.replace_if_unchanged(user_id, saved, new_value)
#     continue_with_mfa_and_session()
# else:
#     respond_with_generic_authentication_failure()
```

**Những giới hạn cần đọc kỹ trước khi áp dụng:**

- Regex là **bộ lọc thử nghiệm** cho một định dạng Argon2id mà hệ thống giả định sử dụng; không phải parser PHC tiêu chuẩn đầy đủ. Không sao chép nó như một chuẩn kiểm tra tất cả verifier Argon2 hợp lệ. Nên ưu tiên API/parser của thư viện uy tín và **có thêm kiểm tra tài nguyên trước phép tính**.
- Các ngưỡng `m,t,p` là **ví dụ chống quá tải**, không phải cấu hình tối thiểu hoặc tối ưu cho production. Chính sách thật phải xét cả dữ liệu legacy và giới hạn tài nguyên của từng instance.
- `VerifyMismatchError` cần được bắt **trước** `VerificationError` vì nó là một trường hợp lỗi xác minh cụ thể. Sai mật khẩu phải được phân loại riêng với bản ghi hỏng.
- `VerificationError` có thể đại diện những nguyên nhân sâu hơn mà một đoạn mã ngắn không tự chẩn đoán được; cần lưu mã lỗi nội bộ của thư viện theo cách đã khử nhạy cảm và theo dõi tần suất. Không khẳng định mọi ngoại lệ thuộc loại này đều chứng minh dữ liệu DB bị hỏng.
- Các lỗi không dự kiến như sự cố bộ nhớ, dependency hoặc lỗi lập trình không nên bị im lặng coi là mật khẩu sai. Ở lớp điều phối, cần catch/ghi nhận đúng loại lỗi, **không tạo session** và cảnh báo vận hành.
- Đoạn mã chưa xử lý tài khoản không tồn tại, phân biệt tài khoản không có mật khẩu, rate limiting, lockout, fake verification chống enumeration hoặc chính sách khôi phục; nó chỉ minh họa ranh giới **parse → verify → phân loại lỗi**.

Với bcrypt, scrypt hoặc PBKDF2, nguyên tắc tương tự nhưng **ngoại lệ, định dạng và tên API khác nhau**. Bcrypt có chuỗi modular crypt và cost; scrypt có `N,r,p`, PBKDF2 có PRF và iterations. Không lấy regex Argon2id áp dụng cho định dạng khác.

## 6. Verifier sai định dạng, sai mật khẩu và tài khoản không tồn tại

Ba tình trạng này dễ bị gộp khi lập trình:

```text
A. user không tồn tại / không có password credential
B. user tồn tại, verifier đúng định dạng nhưng password sai
C. user tồn tại, verifier lỗi hoặc thuật toán không còn được hỗ trợ
```

Ứng dụng phải **giữ ba tình huống khác nhau trong giám sát nội bộ**. Tuy nhiên, phản hồi ra bên ngoài cần hạn chế **user enumeration**: không được tạo API giúp người ngoài phân biệt tài khoản tồn tại với không tồn tại thông qua thông điệp hoặc khác biệt thời gian hiển nhiên.

### Có cần dummy password hash không?

Một kỹ thuật phòng thủ là dùng **verifier giả đã được tạo sẵn và hợp lệ**, với tham số an toàn, để thực hiện một phép verify giả trong một số đường xử lý không có credential. Mục đích là giảm chênh lệch lớn giữa trường hợp tài khoản có hash (tốn thời gian KDF) và trường hợp không có tài khoản (trả lời ngay).

Nhưng phải hiểu giới hạn của kỹ thuật này:

- Dummy verifier phải **được tạo trước**, cấu hình và lưu trong môi trường kiểm soát; không tạo hash mới tốn công việc cho mỗi request chỉ để giả lập.
- Cần **giới hạn tốc độ và concurrency**; dummy verify cũng tiêu thụ CPU/RAM và có thể bị lạm dụng để gây từ chối dịch vụ.
- Một phép dummy không đảm bảo **constant-time cho cả API**. Phân phối độ trễ còn phụ thuộc DB, hàng đợi, cache, ứng dụng, mạng và thuật toán/cost của từng tài khoản.
- Khi verifier lỗi hoặc dependency không sẵn sàng, phải xem có nên thực hiện dummy hay không dựa trên tài nguyên và mô hình đe dọa; tuyệt đối không dùng dummy làm căn cứ cấp phiên.

Các tài khoản chỉ dùng passkey hoặc đăng nhập liên kết có thể **không có password verifier theo thiết kế**. Không được xem mọi trường rỗng là dữ liệu hỏng hay tự tạo một mật khẩu để “sửa” trạng thái. Cần phân biệt loại tài khoản và luồng xác thực được hỗ trợ.

## 7. Bảo vệ tài nguyên trước verifier có cost cực lớn

Một biến thể nguy hiểm của hash “không hợp lệ” là chuỗi có cú pháp nhìn đúng nhưng tham số yêu cầu **tài nguyên quá lớn**. Ví dụ:

```text
$argon2id$v=19$m=999999999,t=99,p=32$<salt>$<hash>

pbkdf2-hmac-sha256:
  iterations = 10^12

scrypt:
  N = 2^30, r = 8, p = 16
```

Đây là **dữ liệu tấn công minh họa**, không phải các tham số hợp lệ mà ứng dụng nên thử chạy. Một bản ghi bất thường có thể đến từ import sai, lỗi lưu trữ hoặc kẻ tấn công có quyền sửa dữ liệu. Nếu server chạy KDF trước khi giới hạn cost, yêu cầu đăng nhập có thể gây **CPU/RAM exhaustion**.

Kiểm soát cần có:

1. **Hạn chế định dạng và độ dài bản ghi** trước khi phân tích, bao gồm kích thước chuỗi và các trường nhị phân.
2. **Allowlist thuật toán, phiên bản và PRF** mà hệ thống thực sự hỗ trợ, có chính sách riêng cho legacy.
3. **Validate số nguyên và miền giá trị** trước khi tính tích hoặc cấp phát: giới hạn `m,t,p` của Argon2id; `cost` của bcrypt; `N,r,p` của scrypt; `iterations` của PBKDF2; độ dài salt/hash.
4. **Chặn giá trị vượt ngân sách tài nguyên** trước khi gọi thư viện; kiểm tra overflow khi nhân số nguyên hoặc tính vùng nhớ.
5. **Giới hạn số verify chạy đồng thời**, queue, timeout và rate limiting cho login/signup/reset; đo RAM, CPU và số lỗi.
6. **Ghi nhận sự kiện dữ liệu bất thường** mà không lộ verifier; nếu cần, xác minh bản ghi đã được tạo theo chính sách nào và khôi phục qua kênh được phép.

```mermaid
flowchart LR
    A[Verifier đầu vào từ DB] --> B[Giới hạn kích thước/định dạng]
    B --> C[Allowlist algorithm + version]
    C --> D[Giới hạn cost và tài nguyên]
    D --> E{Hợp lệ?}
    E -->|Không| F[Fail closed + ghi sự kiện]
    E -->|Có| G[Gọi KDF/verify trong ngân sách]
```

Không coi việc verifier lưu trong DB là bằng chứng nó **luôn đáng tin**. Ngay cả database nội bộ vẫn có thể chứa dữ liệu hỏng, bản ghi legacy không tương thích hoặc dữ liệu do một quá trình có quyền cao nhưng lỗi tạo ra.

## 8. Logging và giám sát: cần thấy lỗi mà không lộ bí mật

Lỗi verifier thường hiếm hơn mật khẩu sai thông thường, nên **không được chỉ cộng chung vào bộ đếm “wrong password” rồi bỏ qua**. Nếu một đợt triển khai làm hàng nghìn verifier không parse được, đội vận hành cần phát hiện để tránh khóa hàng loạt người dùng.

Một log bảo mật/an toàn có thể có dạng:

```json
{
  "event": "password_verify_failure",
  "reason": "verifier_malformed",
  "credential_record_id": "internal-id-with-access-control",
  "request_correlation_id": "opaque-correlation-id",
  "verifier_format_family": "argon2id",
  "service_version": "deployed-version",
  "outcome": "denied"
}
```

Các chuỗi trên là **giá trị minh họa**; không phải định dạng log bắt buộc. Việc ghi nhận account/record ID trong telemetry phải tuân chính sách quyền truy cập và dữ liệu cá nhân của hệ thống.

**Không log** mật khẩu nhập, salt và hash nguyên vẹn, pepper, byte khóa dẫn xuất, token đặt lại mật khẩu hoặc bản dump toàn bộ record credential. Mặc dù salt và algorithm identifier không phải bí mật, việc đưa **nguyên verifier** vào telemetry làm tăng bề mặt bị đánh cắp để dò đoán ngoại tuyến.

| Chỉ số/điều cần quan sát | Tác dụng |
| --- | --- |
| Tỉ lệ `verifier_malformed` theo phiên bản triển khai | Phát hiện lỗi parser hoặc dữ liệu bị cắt |
| Tỉ lệ `unsupported_algorithm` và `cost_rejected` | Nhận diện legacy và dữ liệu bất thường |
| Lỗi dependency/KMS/HSM | Phân biệt sự cố hạ tầng với dữ liệu hỏng |
| Tỉ lệ password mismatch, account lockout và reset | Theo dõi đăng nhập sai mà không lẫn với lỗi dữ liệu |
| p50/p95/p99, CPU/RAM, số verify đồng thời | Theo dõi khả năng chịu tải và nguy cơ DoS |
| Lượng credential được rehash sau verify thành công | Kiểm tra tiến độ nâng cấp thuật toán |

Khi sự cố tăng đột biến, cần **điều tra trước khi “sửa” hàng loạt**: liệu chỉ có một phiên bản ứng dụng không hiểu định dạng mới, một bản import bị sai encoding, hay thực sự dữ liệu lưu trữ đã hỏng? Xử lý root cause quyết định phương án phục hồi đúng.

## 9. Phục hồi sau khi xác định verifier không thể sử dụng

Không có thuật toán thần kỳ nào tái tạo được password hash hợp lệ từ một chuỗi đã bị mất salt/hash hoặc từ một bản ghi dùng thuật toán không còn được xác minh. Các lựa chọn an toàn tùy tình huống:

| Nguyên nhân | Cách xử lý ưu tiên |
| --- | --- |
| **Lỗi rollout**, node cũ không hiểu format mới | Khôi phục tương thích: triển khai khả năng đọc/verify định dạng được phê duyệt trên mọi node |
| **Sao lưu/restore bị cắt dữ liệu** | Đánh giá khôi phục nguyên verifier từ **backup tin cậy**, kiểm tra lịch sử và tính nhất quán trước khi thay dữ liệu |
| **Dữ liệu legacy nhưng thuật toán còn có thể verify an toàn** | Cho phép đọc legacy có kiểm soát, verify đúng rồi rehash thành thuật toán hiện hành |
| **Verifier hỏng không phục hồi được** | Buộc xác thực chủ tài khoản qua **luồng đặt lại mật khẩu hợp lệ**, tạo verifier mới từ mật khẩu mới |
| **Pepper không truy cập được** | Khôi phục secret manager/HSM hoặc xử lý mất khóa theo kế hoạch, **không bỏ pepper** để cố verify |
| **Nghi dữ liệu bị kẻ tấn công sửa** | Cô lập sự cố, xem xét quyền DB, audit log, phiên và tác động tới các tài khoản |

### Luồng đặt lại mật khẩu khác luồng verify

Một verifier không xác minh được **không tạo quyền đặt lại mật khẩu** cho người đang gửi login request. Quy trình reset cần xác thực chủ sở hữu thông qua kênh/tác nhân độc lập và có các thuộc tính:

- Token hoặc chứng cứ phục hồi đủ ngẫu nhiên, có thời hạn ngắn và dùng một lần; kiểm tra quyền sở hữu trước khi thay credential.
- Không tiết lộ tài khoản tồn tại chỉ qua phản hồi của endpoint yêu cầu reset.
- Khi đặt lại thành công, sinh **salt mới** và password verifier theo thuật toán/chi phí hiện hành.
- Áp dụng chính sách session/token thích hợp sau thay mật khẩu, ghi nhận sự kiện an toàn và thông báo cho chủ tài khoản theo cơ chế sản phẩm.
- Không cho phép người chỉ biết một verifier hỏng hoặc một request ID thực hiện reset.

Nếu cần khôi phục từ backup, phải xét nguy cơ **rollback credential**: bản backup cũ có thể chứa hash của mật khẩu đã bị thay đổi hoặc một mật khẩu bị lộ. Không thay một record bằng bản sao cũ nếu chưa kiểm tra sự kiện đổi mật khẩu và tình trạng tài khoản. Trong một số trường hợp, reset mật khẩu an toàn hơn khôi phục hash lịch sử.

## 10. Nâng cấp hash chỉ sau khi verify thành công

**Hash hợp lệ nhưng cost cũ** khác **hash không hợp lệ**. Ví dụ một tài khoản còn dùng bcrypt cost cũ hoặc PBKDF2 ít vòng lặp, song verifier vẫn đầy đủ, đúng định dạng và được phép verify để chuyển đổi. Đây là trường hợp có thể thực hiện **lazy rehash**:

```text
saved = database.get_password_verifier(user_id)
result = verify_by_supported_legacy_or_current_algorithm(
    saved, password_input
)

if result == INVALID_OR_UNSUPPORTED:
    record_internal_error_without_secrets()
    return generic_auth_failure()

if result == PASSWORD_MISMATCH:
    record_rate_limit_event()
    return generic_auth_failure()

# Chỉ tới đây khi mật khẩu đã được kiểm tra đúng.
if needs_rehash(saved):
    fresh = password_hasher.hash(password_input)  # thuật toán và salt mới
    database.update_if_unchanged(user_id, old=saved, new=fresh)

continue_mfa_and_establish_session()
```

Đây là **mã giả**, không phải API hoàn chỉnh. Hàm phân loại và thư viện phải được triển khai riêng cho mỗi thuật toán. Việc cập nhật có điều kiện (*compare-and-swap*) ngăn rehash từ request cũ ghi đè một lần đổi mật khẩu mới vừa diễn ra. Nếu cập nhật thất bại do cạnh tranh, không được vô điều kiện ghi đè credential; phải xử lý theo chính sách phiên và xác thực lại khi cần.

Với bản ghi bị cắt hoặc parser không hỗ trợ, không có cơ sở để xác nhận mật khẩu đúng. **Không được tự động rehash từ mật khẩu nhập vào chỉ để “chữa” dữ liệu.**

### Nhiều thuật toán và lỗi định danh

| Loại verifier | Chiến lược |
| --- | --- |
| Argon2id hiện hành, format hợp lệ | Verify; nếu cost cũ thì rehash khi đúng |
| Bcrypt/scrypt/PBKDF2 legacy **được phép** | Verify đúng thuật toán và tham số được lưu, sau đó migrate |
| Định danh không rõ hoặc thuộc thuật toán không được cho phép | Từ chối an toàn, xử lý legacy/khôi phục |
| Chuỗi “algorithm=none” hoặc yêu cầu client ép thuật toán | Từ chối; không cho phép bypass xác minh |

Hệ thống nhiều instance nên **triển khai khả năng đọc định dạng mới trước khi tạo hash mới**. Một node cũ không hiểu verifier mới không có nghĩa hash hỏng; nguyên nhân có thể nằm ở sự khác biệt phiên bản phần mềm.

## 11. Những hiểu nhầm và lỗi triển khai phổ biến

| Sai lầm | Hệ quả | Cách sửa |
| --- | --- | --- |
| Bắt mọi ngoại lệ rồi báo “sai mật khẩu” trong log nội bộ | Che giấu sự cố dữ liệu và hạ tầng | Phân loại mismatch, malformed, unsupported, dependency |
| Gặp verifier lỗi thì mặc định `password == stored_hash` | Có thể bỏ qua password hashing | **Fail closed**; không so sánh mật khẩu rõ với hash |
| Parser lỗi thì thử SHA-256 một vòng | Đường downgrade bảo mật | Chỉ cho phép thuật toán theo policy |
| Mỗi lần hash lỗi đều sinh salt và hash mới từ mật khẩu vừa nhập | Người chưa xác thực có thể đặt lại mật khẩu | Chỉ rehash sau verify thành công hoặc reset có xác thực |
| Gọi KDF trước khi kiểm tra cost | Bị ép tiêu thụ RAM/CPU | Giới hạn `m,t,p`, `N,r,p`, bcrypt cost, iterations |
| Ghi nguyên verifier, password hoặc pepper vào log để debug | Làm lộ dữ liệu giúp tấn công offline hoặc bí mật máy chủ | Ghi mã lỗi/metadata tối thiểu, kiểm soát quyền |
| Dùng thông báo “email tồn tại nhưng hash hỏng” | Rò rỉ trạng thái tài khoản | Phản hồi công khai đủ chung, tách chi tiết vào telemetry |
| Chặn mọi legacy ngoài cost hiện tại | Khóa người dùng hợp lệ | Hỗ trợ đọc legacy được phê duyệt, rehash khi đúng |
| Tự sửa `$2a$` thành `$2b$` hoặc đổi Argon2 version | Có thể mất tính tương thích hoặc sai phép tính | Verify bằng thư viện được kiểm thử, không sửa nhãn tùy tiện |
| Coi pepper service outage là “hash hỏng” | Điều tra sai và có thể bypass bảo vệ | Xử lý dependency outage, giữ bắt buộc dùng pepper |
| Tự restore từ backup mà không xét lịch sử đổi mật khẩu | Rollback credential đã thay/thu hồi | Kiểm tra audit, cân nhắc reset thay vì restore |
| Chỉ benchmark một lần verify | Bỏ qua DoS, queue và sự cố đồng thời | Đo concurrency, SLO, worker và memory limit |

## 12. Tình huống thực tế

### Tình huống A — Cột database bị cắt

Sau một lần migration, cột chứa PHC Argon2id có dung lượng quá nhỏ. Một số bản ghi mất phần hash cuối. Đăng nhập thất bại ngay cả khi mật khẩu đúng.

**Cách xử lý:** không đoán salt, không rehash trực tiếp từ mật khẩu nhập. Kiểm tra lỗi schema, sửa giới hạn lưu, đánh giá backup tin cậy và trạng thái credential; với những record không thể phục hồi, cung cấp quy trình reset có xác thực.

### Tình huống B — Có bản ghi legacy ngoài allowlist hiện hành

Hệ thống mới chỉ tạo Argon2id, nhưng một số tài khoản còn bcrypt cũ. Một nhân viên đề xuất đổi tiền tố bcrypt thành Argon2id để parser mới chấp nhận.

**Cách xử lý:** không đổi tiền tố. Nếu bcrypt cũ còn được cho phép trong chính sách chuyển đổi, verify bằng thư viện tương ứng và rehash sau khi mật khẩu đúng. Nếu biến thể cũ không còn an toàn hoặc không thể xác minh, chuyển sang phục hồi hợp lệ.

### Tình huống C — Cost khổng lồ trong một bản ghi

Một record ghi Argon2id với `m` bất thường hoặc PBKDF2 với iterations cực lớn. Việc verify có thể yêu cầu lượng tài nguyên vượt giới hạn.

**Cách xử lý:** parser kiểm tra kiểu, giới hạn cost và kích thước **trước khi** cấp phát hay gọi KDF. Từ chối an toàn, điều tra nguồn dữ liệu và theo dõi dấu hiệu chỉnh sửa trái phép.

### Tình huống D — Tài khoản chỉ sử dụng passkey

Bản ghi người dùng hợp lệ nhưng không có password verifier. API đăng nhập bằng mật khẩu đang xem trường này là “hash bị hỏng”.

**Cách xử lý:** tách trạng thái **không có phương thức đăng nhập bằng mật khẩu** khỏi **credential data corrupt**. Không tự gán mật khẩu; điều hướng qua các phương thức xác thực được hỗ trợ và hạn chế tiết lộ trạng thái tài khoản.

### Tình huống E — Pepper không còn truy cập được

Ứng dụng lưu hash có sử dụng pepper phía máy chủ, nhưng secret manager gặp sự cố. Một người đề nghị bỏ pepper để khôi phục đăng nhập tạm thời.

**Cách xử lý:** không bỏ qua bí mật đã dùng khi tạo verifier, vì phép xác minh sẽ khác và có thể làm suy yếu thiết kế. Xử lý outage, dự phòng khóa và phục hồi theo kế hoạch; không coi mặc định mọi hash đều bị hỏng.

### Tình huống F — Lộ thông tin qua thông báo lỗi

Endpoint trả “sai mật khẩu” với tài khoản tồn tại và “hash không hợp lệ” với tài khoản có bản ghi hỏng; response còn chứa định danh thuật toán.

**Cách xử lý:** thống nhất mức thông tin trả công khai, không để response tiết lộ cấu trúc credential. Ghi mã lỗi cụ thể ở hệ thống giám sát có kiểm soát quyền, theo dõi rủi ro timing và bảo vệ endpoint bằng rate limiting.

### Tình huống G — Lỗi chỉ xuất hiện trên một node

Node A đã cập nhật để hỗ trợ verifier Argon2id mới, node B vẫn dùng phiên bản thư viện cũ. Người dùng đăng nhập lúc được lúc không.

**Cách xử lý:** kiểm tra tương thích phần mềm và rollout, không tự sửa database. Đảm bảo mọi node đọc/verify được định dạng mới trước khi bật chính sách tạo verifier mới, đồng thời giám sát lỗi theo service version.

## 13. Bảng kiểm triển khai và kiểm thử

| Câu hỏi | Kết quả mong đợi |
| --- | --- |
| Hệ thống có phân biệt password mismatch với verifier invalid không? | Có mã nội bộ và kiểm thử riêng |
| Verifier rỗng/null có được diễn giải theo phương thức tài khoản? | Có; không nhầm passkey-only với dữ liệu hỏng |
| Parser có giới hạn kích thước và cho phép đúng thuật toán được duyệt? | Có, kiểm tra trước khi gọi KDF |
| Có kiểm tra phiên bản, cost, salt/hash encoding và độ dài? | Có; không chấp nhận giá trị gây quá tải |
| Nếu verifier sai cú pháp, hệ thống có fail closed? | Không bypass, không fallback hash nhanh, không tạo session |
| Có ngăn client tự chỉ định thuật toán hoặc cost? | Verify dựa trên dữ liệu do server quản lý |
| Lỗi hệ thống có được tách khỏi lỗi dữ liệu? | DB, KMS/HSM, thư viện được giám sát riêng |
| API có tránh tiết lộ tài khoản/thuật toán qua lỗi hoặc timing hiển nhiên? | Có phản hồi chung, kiểm thử enumeration và giới hạn online |
| Log có che mật khẩu, verifier, salt/hash và pepper? | Chỉ ghi metadata cần thiết; phân quyền telemetry |
| Có quy trình phục hồi khi hash thực sự không thể verify? | Reset có xác thực, kiểm tra backup và lịch sử credential |
| Có rehash chỉ sau verify thành công? | Có; salt/cost mới, cập nhật có điều kiện |
| Có kiểm tra đa node trước rollout? | Mọi node verify format mới trước khi bật tạo hash mới |
| Có đo tải và giới hạn công việc hashing? | Theo dõi CPU/RAM, worker pool, rate limit, p95/p99, OOM |

### Gợi ý bộ test chức năng

```text
1. Verifier Argon2id hợp lệ + password đúng   -> MATCH
2. Verifier Argon2id hợp lệ + password sai    -> MISMATCH
3. Verifier bị cắt/thiếu salt                 -> INVALID_VERIFIER
4. Identifier không được hỗ trợ              -> DENIED; không fallback
5. Cost vượt policy                          -> DENIED trước KDF
6. Thư viện/DB unavailable                   -> DENIED; internal error riêng
7. Verifier legacy hợp lệ + password đúng    -> MATCH; lên kế hoạch rehash
8. Verifier hỏng + password bất kỳ           -> KHÔNG rehash
9. Rehash cạnh tranh với đổi mật khẩu        -> KHÔNG ghi đè mật khẩu mới
10. User không tồn tại/passkey-only           -> KHÔNG tạo credential từ request
```

## 14. Ghi nhớ

- **Mật khẩu sai khác với hash không hợp lệ.** Mismatch là kết quả bình thường của phép verify hợp lệ; malformed, unsupported, cost bất thường và dependency failure cần được phân loại khác nhau.
- **Hash hỏng phải fail closed.** Không tự đoán salt, đổi algorithm identifier, sửa cost, fallback sang hash yếu hoặc cho phép đăng nhập khi parser gặp lỗi.
- **Kiểm tra cấu trúc và giới hạn tài nguyên trước khi gọi KDF.** Argon2id, scrypt, bcrypt, PBKDF2 đều có tham số có thể bị cấu hình sai hoặc bị lạm dụng.
- **Phản hồi bên ngoài giữ kín thông tin; bên trong phải quan sát được lỗi.** Tránh user enumeration, ghi mã lỗi an toàn và không ghi mật khẩu hay nguyên verifier.
- **Rehash chỉ sau khi xác minh thành công.** Với verifier thật sự không thể dùng, phải giải quyết tương thích hoặc dùng quy trình khôi phục/đặt lại mật khẩu hợp lệ.
- **Bảo vệ tính sẵn sàng và vòng đời credential.** Giới hạn concurrent verify, xử lý sự cố KMS/DB, kiểm thử rollout nhiều node và tránh rollback credential từ backup cũ.

### Tài liệu tham khảo

- [OWASP — Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html): lưu password verifier, salt, work factor, rehash và migration.
- [OWASP — Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html): phản hồi đăng nhập chung, quản lý lỗi, ngăn user enumeration và bảo vệ luồng xác thực.
- [argon2-cffi — PasswordHasher API](https://argon2-cffi.readthedocs.io/en/stable/api.html): `verify`, `check_needs_rehash` và các ngoại lệ xác minh.
- [RFC 9106 — Argon2 Memory-Hard Function](https://www.rfc-editor.org/rfc/rfc9106): phiên bản Argon2, cấu trúc tham số và yêu cầu bộ nhớ.
- [RFC 7914 — The scrypt Password-Based Key Derivation Function](https://www.rfc-editor.org/rfc/rfc7914): các tham số scrypt `N, r, p` và chi phí bộ nhớ.
- [RFC 8018 — PKCS #5: Password-Based Cryptography Specification](https://www.rfc-editor.org/rfc/rfc8018): PBKDF2, PRF, iterations và salt.
- [NIST SP 800-63B — Authentication and Lifecycle Management](https://pages.nist.gov/800-63-4/sp800-63b/): yêu cầu xác thực, quản lý password verifier và vòng đời đăng nhập.
