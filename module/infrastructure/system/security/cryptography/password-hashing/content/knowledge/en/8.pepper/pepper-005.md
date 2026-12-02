# Pepper rotation: luân chuyển bí mật dùng trong password hashing

> **Chương:** Pepper
>
> **Phạm vi học phần:** `SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING` — lưu và xác minh mật khẩu an toàn trước dò đoán ngoại tuyến, phân biệt password hashing với mã hóa thông thường; hiểu Argon2id, bcrypt, scrypt, PBKDF2, sử dụng salt, hiệu chỉnh chi phí, nâng cấp hash và bảo vệ luồng đăng nhập. Bài này tập trung vào **pepper rotation**: thay bí mật pepper mà vẫn kiểm soát được khả năng xác minh các tài khoản đã đăng ký.

## 1. Pepper rotation là gì và vì sao cần thực hiện?

**Pepper** là một bí mật bổ sung do dịch vụ xác thực quản lý, nằm **ngoài cơ sở dữ liệu mật khẩu**. Không giống salt ngẫu nhiên riêng cho từng bản ghi, một pepper thường được dùng chung cho một nhóm tài khoản hoặc phiên bản triển khai. Pepper có thể bổ sung lớp phòng vệ khi kẻ tấn công chỉ đánh cắp bảng password hash mà chưa lấy được bí mật do ứng dụng quản lý.

**Pepper rotation** là quy trình thay pepper cũ bằng pepper mới, cập nhật cách xác minh mật khẩu và cuối cùng **ngừng sử dụng khóa cũ**. Việc này cần thiết khi chính sách yêu cầu luân chuyển bí mật, khi thay đổi hạ tầng quản lý khóa hoặc đặc biệt khi nghi ngờ pepper đã bị lộ.

| Thành phần | Có bí mật không? | Cách sử dụng | Khi thay đổi |
| --- | --- | --- | --- |
| **Mật khẩu** | Có, chỉ người dùng biết. | Đầu vào xác minh; không lưu bản rõ. | Khi người dùng đổi hoặc đặt lại mật khẩu. |
| **Salt** | Không cần bí mật. | Ngẫu nhiên riêng cho mỗi hash; lưu cùng hash. | Tạo salt mới mỗi lần hash hoặc rehash. |
| **Pepper** | **Phải bí mật.** | Lưu trong secret manager/HSM/KMS, tách biệt cơ sở dữ liệu; ứng dụng dùng khi hash/verify. | Có kế hoạch rotation và thu hồi phiên bản cũ. |
| **Work factor** | Không bí mật. | Chi phí CPU/bộ nhớ của Argon2id, scrypt, bcrypt hoặc PBKDF2. | Điều chỉnh theo chính sách và benchmark; rehash khi có mật khẩu hợp lệ. |

Pepper là **lớp bảo vệ tùy chọn**, không thay thế salt, Argon2id hay các biện pháp chống dò đoán. Nếu ứng dụng chỉ dùng `HMAC(pepper, password)` rồi lưu kết quả, phép thử sẽ quá nhanh khi pepper lộ. Thiết kế đúng phải tiếp tục sử dụng một **password hashing/KDF chuyên dụng với chi phí tính toán cao**.

Trong bài này, ví dụ triển khai chọn cách **pre-hash pepper**: tính `HMAC-SHA-256` với khóa pepper trên mật khẩu, rồi dùng đầu ra làm đầu vào cho Argon2id. Đây là một phương án cụ thể để giải thích rotation; không phải mọi hệ thống đều có cùng định dạng hoặc cùng cách xoay khóa.

```text
Mật khẩu người dùng
       |
       v
HMAC-SHA-256(key = pepper phiên bản v, message = password)
       |
       v
Argon2id(đầu ra HMAC, salt ngẫu nhiên, work factor)
       |
       v
Lưu { password_hash, pepper_version } trong database

Pepper thực tế: lưu trong kho bí mật, KHÔNG lưu trong bản ghi trên.
```

## 2. Điểm khó của rotation: hệ thống không biết mật khẩu gốc

Giả sử một tài khoản được lưu bằng `Argon2id(HMAC(K1, password), salt1, cost1)`. Khi thay pepper từ `K1` thành `K2`, server **không thể tính** `Argon2id(HMAC(K2, password), salt2, cost2)` chỉ từ hash đã lưu: Argon2id là hàm một chiều, còn mật khẩu gốc không được lưu.

Vì vậy, với mô hình **pre-hash pepper** hoặc một lớp **HMAC không thể đảo ngược trên kết quả hash**, muốn đổi pepper cho một tài khoản thường phải:

1. Nhận lại mật khẩu gốc hợp lệ lúc người dùng đăng nhập, đổi mật khẩu hoặc đặt lại mật khẩu.
2. Xác minh mật khẩu đó theo pepper và thông số hash **đúng phiên bản cũ**.
3. Khi xác minh thành công, tạo hash mới từ **mật khẩu vừa nhập**, dùng pepper mới, salt mới và work factor hiện hành.
4. Cập nhật bản ghi an toàn, rồi ngừng dựa vào pepper cũ sau khi xử lý hết tài khoản liên quan.

Không được “rehash trực tiếp hash cũ” và cho rằng đã chuyển sang pepper mới. Ví dụ `Argon2id(HMAC(K2, old_hash), new_salt)` chỉ hash một chuỗi khác, không còn cùng ý nghĩa với hash được tạo từ mật khẩu người dùng.

### Hai phương án rotation cần phân biệt

| Thiết kế lưu trữ | Có thể đổi pepper khi không có mật khẩu gốc? | Ghi chú |
| --- | --- | --- |
| Pre-hash HMAC với pepper rồi Argon2id | **Không.** Cần mật khẩu hợp lệ hoặc đặt lại mật khẩu. | Có thể chuyển đổi dần khi đăng nhập; cần hỗ trợ khóa cũ có thời hạn. |
| HMAC khóa pepper **không thể đảo ngược** trên kết quả password hash, chỉ lưu giá trị đã HMAC | **Không**, nếu không giữ được đầu ra hash gốc. | Phải tính lại từ mật khẩu; không lưu hash gốc công khai cạnh MAC nếu mục tiêu là ngăn kẻ chỉ có DB thử đoán ngoại tuyến. |
| Mã hóa có xác thực toàn bộ chuỗi password hash bằng khóa bí mật bên ngoài DB | **Có thể** đổi *khóa bọc* bằng giải mã và mã hóa lại mà không biết mật khẩu. | Là kiến trúc khác với HMAC pepper; cần thiết kế AEAD/KMS và không lưu bản hash gốc lộ ra cùng ciphertext. Không tự viết mật mã. |

Bài này tiếp tục với pre-hash HMAC vì minh họa rõ mối quan hệ giữa pepper, password hash và việc xác minh thông qua đăng nhập.

## 3. Thiết kế hệ thống để hỗ trợ nhiều phiên bản pepper

Muốn rotation an toàn, trước hết cần biết **bản ghi nào đang dùng phiên bản nào**. Cách đơn giản là lưu `pepper_version` cạnh `password_hash`:

```text
users
  id
  email
  password_hash      # Ví dụ chuỗi PHC của Argon2id, chứa salt/cost
  pepper_version     # Ví dụ: 1 hoặc 2; không phải bí mật
  password_changed_at

Secret manager / KMS / HSM
  pepper/v1          # Bí mật K1, chỉ dịch vụ xác thực được đọc
  pepper/v2          # Bí mật K2, chỉ dịch vụ xác thực được đọc
```

`pepper_version` là **định danh phiên bản**, không phải chính pepper. Không bao giờ lưu `K1`, `K2`, khóa HMAC, hoặc biến thể có thể suy ra khóa vào bảng người dùng, log hay mã nguồn. Với kiến trúc quản lý bí mật phù hợp, kho khóa có thể cấp khóa theo ID/phiên bản và ghi nhận truy cập của dịch vụ.

Điều kiện thiết kế cần chuẩn bị:

- **Mỗi phiên bản có một khóa mới được sinh an toàn:** ví dụ khóa HMAC-SHA-256 ngẫu nhiên 32 byte từ nguồn CSPRNG hoặc hệ thống quản lý khóa; không chỉ đổi tên khóa hay dùng lại cùng chuỗi bí mật.
- **Định dạng hash vẫn tự mô tả:** Argon2id lưu salt ngẫu nhiên riêng mỗi hash và các tham số chi phí. `pepper_version` chỉ định khóa HMAC phía ngoài.
- **Khả năng đọc các phiên bản cũ có kiểm soát:** trong giai đoạn chuyển tiếp, dịch vụ hỗ trợ những key ID còn hợp lệ; một tài khoản cụ thể chỉ xác minh bằng **phiên bản được gắn với bản ghi đó**, không thử mọi pepper để “may ra khớp”.
- **Nhiều bản triển khai phải tương thích:** trước khi hệ thống bắt đầu ghi bằng `v2`, tất cả instance có thể xử lý đăng nhập phải đã biết cách xác minh `v2`. Tránh triển khai chia nửa làm máy cũ không xác minh được hash mới.
- **Không để quản trị viên tùy ý thay `pepper_version`:** trường này là metadata xác thực nhạy cảm về tính toàn vẹn; giới hạn quyền ghi và kiểm tra key ID theo danh sách cho phép.
- **Thực hiện fail closed khi thiếu khóa:** nếu bí mật tương ứng không lấy được, phát lỗi vận hành có cảnh báo; không xác minh bằng khóa mặc định, không bỏ qua HMAC và không “thử đăng nhập không pepper”.

## 4. Quy trình rotation có kế hoạch, không làm gián đoạn đăng nhập

Ví dụ dịch vụ đang chạy `pepper/v1` và cần chuyển sang `pepper/v2`:

| Giai đoạn | Thao tác | Tiêu chí đi tiếp |
| --- | --- | --- |
| **1. Chuẩn bị** | Tạo khóa `v2` trong kho bí mật; kiểm tra phân quyền, truy cập, sao lưu và cơ chế rollback. | Tất cả môi trường mục tiêu đọc được `v2` theo quyền tối thiểu. |
| **2. Phổ biến khả năng verify** | Triển khai mã đọc được cả `v1` lẫn `v2`, nhưng vẫn tạo hash mới bằng `v1`. | Các instance, worker đăng nhập, xử lý đổi/reset mật khẩu đều hỗ trợ `v2`. |
| **3. Chuyển khóa ghi hiện hành** | Đặt `v2` làm phiên bản dùng khi đăng ký, đổi/reset mật khẩu hoặc rehash. | Mọi hash mới dùng `v2`, hash cũ vẫn xác minh bằng `v1`. |
| **4. Nâng cấp dần** | Khi đăng nhập đúng với hash `v1`, tạo hash mới bằng `v2` và salt mới rồi cập nhật bằng điều kiện so khớp bản ghi cũ. | Tỷ lệ bản ghi `v1` giảm, không tăng lỗi xác thực bất thường. |
| **5. Xử lý tài khoản không đăng nhập** | Thông báo và đặt hạn cho tài khoản còn dùng `v1`; dùng quy trình xác minh/đặt lại mật khẩu phù hợp. | Không còn tài khoản hoạt động phụ thuộc `v1`, hoặc có chính sách buộc reset rõ ràng. |
| **6. Thu hồi** | Ngừng khả năng tạo hash bằng `v1`, chấm dứt kiểm tra bằng `v1`, thu hồi quyền và hủy/khóa khóa cũ theo chính sách lưu trữ. | Không cần `v1` trong production; có kế hoạch xử lý ảnh chụp/sao lưu cũ. |

### Luồng đăng nhập trong thời gian chuyển tiếp

```mermaid
flowchart TD
    A["Nhận mật khẩu đăng nhập qua TLS"] --> B["Tải bản ghi password_hash + pepper_version"]
    B --> C{"Khóa cho phiên bản đã lưu còn hợp lệ?"}
    C -- "Không" --> X["Fail closed; cảnh báo vận hành/khôi phục tài khoản"]
    C -- "Có" --> D["HMAC mật khẩu bằng đúng pepper phiên bản đã lưu"]
    D --> E["Argon2id verify với hash và salt đã lưu"]
    E --> F{"Mật khẩu đúng?"}
    F -- "Không" --> G["Trả lỗi xác thực chung"]
    F -- "Có" --> H{"Pepper/cost đã cũ?"}
    H -- "Có" --> I["Hash lại mật khẩu vừa nhập bằng pepper mới + salt mới"]
    I --> J["Cập nhật có điều kiện; kiểm tra lại nếu có ghi đồng thời"]
    H -- "Không" --> K["Kiểm tra MFA, chính sách, phiên"]
    J --> K
```

Khả năng xác minh `v1` là bước **chuyển tiếp có thời hạn**, không phải bảo đảm sẽ duy trì khóa cũ mãi mãi. Một tài khoản không đăng nhập trong nhiều năm sẽ không tự động được chuyển sang `v2`; cần quyết định rõ thời hạn và cách đặt lại mật khẩu cho nhóm này.

## 5. Ví dụ Python: pre-hash HMAC, Argon2id và nâng cấp khi đăng nhập

Mẫu sau dùng `argon2-cffi` và HMAC-SHA-256 từ thư viện chuẩn Python. Nó giả định trong giai đoạn chuyển tiếp hệ thống cấp cho tiến trình hai bí mật HMAC dạng hex qua biến môi trường, được **inject từ secret manager**. Sau khi thu hồi `v1`, tiến trình chỉ cần nhận `v2`; mã phải hoạt động bình thường khi biến của `v1` không còn. Trong production, ưu tiên tích hợp quản lý khóa trực tiếp nếu hạ tầng hỗ trợ; tuyệt đối không ghi khóa vào source, file cấu hình commit hoặc log.

```bash
pip install argon2-cffi
```

```python
import hmac
import os

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError


def load_pepper(name: str) -> bytes:
    # Biến môi trường chỉ là phương án inject trong ví dụ;
    # ứng dụng production có thể đọc qua secret manager / HSM.
    key = bytes.fromhex(os.environ[name])
    if len(key) < 32:
        raise RuntimeError("Pepper key length is insufficient")
    return key


# v2 bắt buộc; v1 chỉ tồn tại trong giai đoạn chuyển tiếp có kiểm soát.
PEPPERS = {2: load_pepper("AUTH_PEPPER_V2_HEX")}
if "AUTH_PEPPER_V1_HEX" in os.environ:
    PEPPERS[1] = load_pepper("AUTH_PEPPER_V1_HEX")
ACTIVE_PEPPER_VERSION = 2

hasher = PasswordHasher(
    time_cost=3,
    memory_cost=65536,  # KiB: 64 MiB cho mỗi phép hash
    parallelism=1,
    salt_len=16,
    hash_len=32,
)


class PepperUnavailable(Exception):
    """Thiếu phiên bản pepper cần thiết; lỗi vận hành, không được fallback."""


def peppered_input(password: str, version: int) -> bytes:
    key = PEPPERS.get(version)
    if key is None:
        raise PepperUnavailable("Required pepper version is unavailable")
    # HMAC tránh kiểu nối chuỗi pepper + password dễ bị xử lý sai.
    # Giữ quy tắc UTF-8/Unicode nhất quán giữa lúc tạo và verify.
    return hmac.digest(key, password.encode("utf-8"), "sha256")


def create_hash(password: str) -> tuple[str, int]:
    version = ACTIVE_PEPPER_VERSION
    encoded_hash = hasher.hash(peppered_input(password, version))
    # Thư viện Argon2id tự tạo salt riêng cho lần hash này.
    return encoded_hash, version


def verify_and_plan_upgrade(
    password: str,
    stored_hash: str,
    stored_version: int,
) -> tuple[bool, tuple[str, int] | None]:
    try:
        candidate = peppered_input(password, stored_version)
        hasher.verify(stored_hash, candidate)
    except VerifyMismatchError:
        return False, None
    except (InvalidHashError, VerificationError) as exc:
        # Bản ghi lỗi/hỏng phải được xử lý và cảnh báo an toàn.
        # Không log giá trị password, candidate, hash hoặc pepper.
        raise RuntimeError("Stored password hash could not be verified") from exc

    needs_upgrade = (
        stored_version != ACTIVE_PEPPER_VERSION
        or hasher.check_needs_rehash(stored_hash)
    )
    return True, create_hash(password) if needs_upgrade else None
```

Nếu `stored_version == 1`, hàm **chỉ dùng `PEPPERS[1]` để xác minh**. Khi mật khẩu đúng và `ACTIVE_PEPPER_VERSION == 2`, hàm tạo một hash mới bằng `PEPPERS[2]`; Argon2id tự tạo **salt mới**. `check_needs_rehash()` còn cho phép nâng chi phí Argon2id cùng lúc chuyển pepper.

`PepperUnavailable` và lỗi hash hỏng phải được xử lý như **sự cố vận hành/xác thực không khả dụng** (trả thông báo chung ra bên ngoài, ghi metric/cảnh báo nội bộ); không được coi đó là lý do để bỏ qua kiểm tra pepper. Để bảo vệ tài nguyên, thực hiện giới hạn kích thước input, rate limiting và giới hạn các phép hash chạy đồng thời trước khi gọi verifier.

### Cập nhật bản ghi bằng điều kiện so khớp (compare-and-swap)

Sau khi verify thành công, việc thay hash phải tránh ghi đè một lần **đổi mật khẩu vừa diễn ra song song**. Ví dụ pseudocode:

```text
user = load_user(identifier)
ok, upgrade = verify_and_plan_upgrade(
    password_input, user.password_hash, user.pepper_version
)

if not ok:
    return generic_authentication_failure()

if upgrade is not None:
    new_hash, new_version = upgrade
    affected_rows = SQL(
        "UPDATE users SET password_hash = ?, pepper_version = ? "
        "WHERE id = ? AND password_hash = ? AND pepper_version = ?",
        new_hash, new_version,
        user.id, user.password_hash, user.pepper_version,
    )
    if affected_rows == 0:
        # Có thay đổi đồng thời (ví dụ reset mật khẩu).
        # Tải lại trạng thái xác thực; nếu không còn hợp lệ thì từ chối,
        # tuyệt đối không cấp phiên dựa trên bản ghi đã bị thay thế.
        return recheck_auth_state_or_fail()

return complete_mfa_and_establish_session()
```

Đối với tài khoản không tồn tại, vẫn áp dụng thông báo lỗi chung và biện pháp giảm rò rỉ thời gian, nhưng không tạo phiên bản pepper mới tùy ý để “đăng nhập hộ”. **Không lưu giá trị đầu ra HMAC như mật khẩu**, không log mật khẩu gốc, không gửi hash hoặc pepper ra trình duyệt.

### Một số trường hợp cần kiểm tra

| Điều kiện | Kết quả đúng |
| --- | --- |
| Hash `v1`, mật khẩu đúng, khóa `v1` còn hoạt động | Verify `v1` thành công; tạo hash `v2` từ mật khẩu vừa nhập; cập nhật có điều kiện. |
| Hash `v1`, mật khẩu sai | Thất bại; không rehash; không thử `v2` để tìm kết quả khớp. |
| Hash `v2`, chi phí Argon2id đã cũ | Verify bằng `v2`, rehash bằng `v2` với cost mới và salt mới. |
| Hash `v1`, kho bí mật không cấp được `v1` | Fail closed, cảnh báo; có thể phải đặt lại mật khẩu. |
| Hash `v1`, người dùng vừa đổi mật khẩu trên thiết bị khác | CAS không ghi đè hash mới; kiểm tra lại tính hợp lệ trước khi tạo phiên. |
| DB bị đọc nhưng kho pepper không bị lộ | Đối thủ không thể trực tiếp thử ứng viên theo thiết kế HMAC + Argon2id nói trên nếu thiếu khóa pepper. |

## 6. Xử lý tài khoản không đăng nhập và chính sách thu hồi pepper cũ

Đây là vấn đề chính của rotation: sau khi `v2` thành pepper hiện hành, một số bản ghi `v1` vẫn chưa được nâng cấp. Nếu xóa `v1` ngay, những tài khoản đó **không còn xác minh được mật khẩu cũ**. Nếu giữ `v1` vô thời hạn, bí mật cũ tiếp tục là thành phần nhạy cảm trong hệ thống.

Cần xây dựng một **chính sách hết hạn rõ ràng**: quan sát số tài khoản theo `pepper_version`; thông báo đổi/reset mật khẩu cho các tài khoản còn `v1`; xử lý nhóm tài khoản không hoạt động lâu; chặn xác minh bằng `v1` sau hạn phù hợp và buộc reset theo quy trình xác minh danh tính. Sau khi không còn luồng hợp lệ cần khóa `v1`, thu hồi quyền đọc và ngừng phân phối khóa cũ đến runtime.

Không thể chọn thời hạn chuyển tiếp đúng cho mọi dịch vụ. Phải cân đối mức rủi ro, chính sách tài khoản, số lượng người dùng ít đăng nhập, yêu cầu vận hành và khả năng hỗ trợ reset mật khẩu. Trong thời gian chuyển tiếp, chỉ những dịch vụ cần thiết mới được đọc `v1`, và phải theo dõi mọi truy cập bất thường.

**Lưu ý về backup:** một bản backup tạo trước rotation vẫn chứa hash `v1`. Nếu kẻ tấn công đã giữ cả backup cũ và pepper `v1`, việc xóa `v1` khỏi hệ thống hiện tại không xóa được khả năng dò đoán trên bản sao bị đánh cắp. Cần đưa backup, quyền khôi phục và chính sách lưu giữ vào kế hoạch sự cố.

## 7. Rotation định kỳ khác rotation khi nghi ngờ lộ bí mật

| Tình huống | Mục tiêu ưu tiên | Chiến lược |
| --- | --- | --- |
| **Đổi pepper có kế hoạch**, không có dấu hiệu bị lộ | Chuyển dần mà người dùng vẫn đăng nhập bình thường. | Cho phép xác minh bằng `v1` trong một khoảng thời gian giới hạn; hash mới dùng `v2`; theo dõi và xử lý tài khoản còn `v1`. |
| **Pepper cũ bị lộ hoặc có bằng chứng mạnh về khả năng bị lộ** | Ngăn tiếp tục phụ thuộc vào bí mật đã mất tính bảo mật. | Tạo khóa mới ngoài vùng bị ảnh hưởng, điều tra phạm vi, cân nhắc **ngừng chấp nhận `v1` ngay và buộc reset** cho bản ghi liên quan; thu hồi quyền, khóa/phiên theo phạm vi sự cố. |
| **Pepper cũ thất lạc/không truy cập được** | Khôi phục quyền truy cập hợp pháp mà không bỏ qua xác thực. | Không thể verify bằng `v1`; dùng quy trình khôi phục danh tính và đặt lại mật khẩu, lưu hash bằng pepper mới. |
| **Chỉ điều chỉnh cost Argon2id, pepper vẫn an toàn** | Làm mỗi phép dò đoán ngoại tuyến tốn tài nguyên hơn. | Duy trì pepper hiện tại, rehash khi đăng nhập thành công; không nhất thiết xoay pepper. |

### Khi có dấu hiệu pepper bị lộ

Điểm khó là **không thể vừa bảo đảm khóa đã lộ lập tức bị vô hiệu hóa, vừa tiếp tục xác minh tất cả hash phụ thuộc khóa đó** nếu không có cơ chế xác thực thay thế. Vì vậy cần chấp nhận lựa chọn theo mức nghiêm trọng:

1. **Khoanh vùng và đánh giá bằng chứng:** khóa nào bị lộ, có bị lộ bảng hash cùng lúc không, có dấu hiệu lạm dụng tài khoản hoặc truy cập hạ tầng bí mật không.
2. **Tạo bí mật mới trong môi trường tin cậy:** kiểm soát quyền đọc, không sao chép khóa cũ, bảo đảm tất cả dịch vụ xác thực đã có thể sử dụng khóa mới.
3. **Dừng sử dụng khóa cũ theo mức rủi ro:** nếu nguy cơ cao, dừng verify bằng khóa nghi lộ và đưa các tài khoản liên quan vào luồng reset mật khẩu; không để đăng nhập “theo khóa cũ” tiếp diễn chỉ để tiện chuyển đổi.
4. **Xử lý phiên và tài khoản bị ảnh hưởng:** có thể cần thu hồi phiên, buộc xác thực lại, rà soát gian lận, hạn chế tài khoản rủi ro và thông báo phù hợp.
5. **Thu hồi, kiểm tra và theo dõi:** thu hồi bí mật cũ, sửa đường rò rỉ, rà soát audit log và backup; theo dõi những lần sử dụng khóa cũ sau khi vô hiệu hóa.

Ngay cả khi mọi tài khoản đã chuyển `v2`, rotation **không đảo ngược việc lộ dữ liệu trong quá khứ**. Nếu đối thủ giữ hash cũ và pepper cũ, họ vẫn có thể dò đoán mật khẩu trong bản sao cũ; việc yêu cầu người dùng đổi sang một mật khẩu mới có thể cần thiết.

## 8. Các lỗi thiết kế rotation thường gặp

| Sai lầm | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Thay pepper trực tiếp trong config, không đánh phiên bản cho hash. | Hash cũ không xác minh được, hàng loạt người dùng bị khóa. | Lưu `pepper_version` và kế hoạch chuyển tiếp. |
| Ghi hash `v2` khi một phần máy chủ chỉ đọc được `v1`. | Đăng nhập thất bại ngẫu nhiên theo instance xử lý. | Phổ biến verifier `v2` tới toàn bộ fleet trước khi chuyển khóa ghi. |
| Giữ `v1` mãi không có thời hạn. | Bề mặt tấn công và phụ thuộc bí mật cũ tăng. | Đặt mốc kết thúc, đo số tài khoản `v1`, buộc reset tài khoản không chuyển. |
| Xóa `v1` trước khi xử lý các bản ghi còn `v1`. | Không thể verify mật khẩu cũ; người dùng phải khôi phục tài khoản đột ngột. | Chuẩn bị reset và thông báo, hoặc thực hiện quy trình khẩn cấp có chủ đích. |
| Lưu pepper cạnh password hash trong DB. | Kẻ chỉ cần DB đã lấy được cả hai lớp thông tin. | Quản lý pepper trong secret manager/HSM/KMS, giới hạn quyền đọc. |
| “Chuyển pepper” bằng cách hash lại chuỗi hash đã lưu. | Không còn tương ứng với mật khẩu gốc, gây lỗi đăng nhập. | Rehash từ mật khẩu vừa verify hoặc dùng luồng reset. |
| Thử mọi phiên bản pepper mỗi lần đăng nhập. | Tăng chi phí xác thực và gây hành vi không rõ ràng khi migration. | Chọn đúng key theo `pepper_version`, từ chối phiên bản không hợp lệ. |
| Chỉ dùng HMAC với pepper, bỏ Argon2id/bcrypt/scrypt/PBKDF2. | Khi pepper lộ, phép thử mật khẩu quá nhanh. | Luôn dùng password hashing chuyên dụng và work factor phù hợp. |
| Ghi chi tiết khóa, đầu ra HMAC hoặc mật khẩu vào log khi migration lỗi. | Tự tạo đường rò rỉ bí mật. | Chỉ ghi ID phiên bản, mã lỗi, metric tổng hợp; kiểm soát quyền xem log. |

### Phân biệt với mã hóa thông thường

Password hashing là cơ chế **một chiều**. Pepper là bí mật bổ sung cho quy trình hash, còn thuật toán mã hóa như AES-GCM là **có thể giải mã** nếu có khóa. Nếu hệ thống chủ động chọn mã hóa toàn bộ password hash bằng khóa bao (*key wrapping*), hệ thống có thể đổi khóa bao mà không cần mật khẩu gốc; đây là một kiến trúc khác với pre-hash HMAC và yêu cầu thiết kế mã hóa có xác thực, quản lý nonce/AAD/khóa đúng chuẩn. Không suy từ khả năng luân chuyển khóa mã hóa rằng pepper HMAC có thể đổi tùy ý mà không cần mật khẩu.

## 9. Theo dõi rotation và checklist bàn giao vận hành

Trong quá trình rollout, đội vận hành cần quan sát các chỉ số để biết migration có tiến triển và có làm lỗi đăng nhập tăng hay không:

- **Số bản ghi theo `pepper_version`:** còn bao nhiêu tài khoản cần nâng cấp; biểu đồ tiến triển đến thời hạn thu hồi.
- **Tỷ lệ xác minh thất bại và lỗi thiếu khóa:** phân biệt sai mật khẩu với sự cố lấy secret hoặc hash hỏng; chỉ trả lỗi chung cho người dùng.
- **Số lần rehash thành công và cập nhật CAS thất bại:** phát hiện tranh chấp với đổi/reset mật khẩu và xử lý trạng thái đăng nhập đúng cách.
- **Độ trễ và tài nguyên của hashing:** Argon2id dùng RAM/CPU; khi tăng work factor cùng rotation cần benchmark và giới hạn số verify song song.
- **Audit access tới `v1`, `v2`:** ai/dịch vụ nào truy cập khóa, từ môi trường nào và sau thời hạn nào; không ghi nội dung khóa.

Trước khi thu hồi `v1`, hãy trả lời được: tất cả phiên bản ứng dụng đã biết `v2` chưa; không còn bản ghi hợp lệ phụ thuộc `v1` hay đã có quy trình reset chưa; backup cũ được kiểm soát ra sao; người dùng có bị khóa khi deployment rollback không; và có cảnh báo khi yêu cầu đọc khóa đã thu hồi không?

**Nguyên tắc cần nhớ:** Pepper rotation là **thay một bí mật bên ngoài database**, khác với thay salt của từng hash. Với pre-hash HMAC, chuyển phiên bản an toàn cần xác minh mật khẩu thật, tạo password hash mới bằng pepper và salt mới, cập nhật nguyên tử, rồi xử lý tài khoản không quay lại trước khi thu hồi khóa cũ. Khi nghi ngờ lộ pepper, ưu tiên kiểm soát rủi ro và reset thay vì giữ khóa đã mất an toàn vô thời hạn.

**Đọc thêm:** [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html), [OWASP Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html), [RFC 9106 — Argon2](https://www.rfc-editor.org/rfc/rfc9106). Khi triển khai, đối chiếu các yêu cầu cập nhật của thư viện hash, hệ thống quản lý bí mật và quy trình ứng phó sự cố của tổ chức.
