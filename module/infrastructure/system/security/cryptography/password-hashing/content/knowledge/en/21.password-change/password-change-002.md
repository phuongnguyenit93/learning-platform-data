# Tạo hash mới khi đổi mật khẩu: từ xác minh đến cập nhật an toàn

> **Chương:** Đổi mật khẩu
>
> **Học phần:** SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING — lưu và xác minh mật khẩu an toàn trước nguy cơ dò đoán ngoại tuyến, phân biệt password hashing với mã hóa thông thường; so sánh Argon2id, bcrypt, scrypt, PBKDF2; thực hành salt, điều chỉnh chi phí, nâng cấp hash và bảo vệ luồng đăng nhập.
>
> **Mục tiêu bài học:** Nắm rõ tại sao mỗi lần đổi mật khẩu phải **tạo một password hash mới từ mật khẩu mới**, sử dụng salt và tham số bảo mật phù hợp, bảo vệ bước xác minh mật khẩu cũ, cập nhật dữ liệu nguyên tử và quản lý các phiên đăng nhập sau thay đổi.

## 1. “Tạo hash mới” nghĩa là gì trong luồng đổi mật khẩu?

Người dùng đang đăng nhập muốn thay mật khẩu cũ bằng mật khẩu mới. Server không cần và **không được lưu mật khẩu cũ dưới dạng bản rõ**. Thay vào đó, nó giữ một password hash đã tạo trong quá khứ, rồi dùng trình xác minh của thuật toán tương ứng để kiểm tra ứng viên mật khẩu cũ do người dùng vừa nhập.

Khi xác minh thành công, ứng dụng phải tạo **một hash mới từ mật khẩu mới**. Hash này phải có **salt mới**, thông số chi phí của chính sách hiện hành và định dạng lưu trữ đủ thông tin để kiểm tra trong tương lai.

~~~text
Trước khi đổi:
    stored_hash = Argon2id(old_password, old_salt, old_m/t/p)

Khi người dùng đổi:
    verify(old_password_input, stored_hash)
    validate(new_password_input)
    new_hash = Argon2id(new_password_input, new_random_salt, current_m/t/p)

Sau khi commit thành công:
    stored_hash = new_hash
~~~

Không thể tính hash mới một cách đúng nghĩa từ hash cũ vì password hashing là **phép biến đổi một chiều**. Thực hiện **Argon2id(old_hash)** hoặc tự sửa tham số/salt trong chuỗi hash không tương đương với tạo hash của mật khẩu mới.

Đổi mật khẩu cũng khác với **rehash để nâng chi phí**:

| Thao tác | Người dùng cung cấp gì? | Dữ liệu được hash | Mục đích |
| --- | --- | --- | --- |
| **Đổi mật khẩu** | Mật khẩu hiện tại và mật khẩu mới (thường kèm tái xác thực/MFA). | **Mật khẩu mới**. | Thay bí mật đăng nhập người dùng biết. |
| **Nâng cấp work factor** | Mật khẩu hiện tại tại lần đăng nhập hợp lệ. | **Cùng mật khẩu**, nhưng cost/salt mới. | Nâng sức chống dò đoán ngoại tuyến mà không thay bí mật người dùng. |
| **Quên mật khẩu / reset** | Bằng chứng khôi phục hợp lệ và mật khẩu mới; không cần biết mật khẩu cũ. | **Mật khẩu mới**. | Khôi phục quyền truy cập qua luồng tách biệt, có token/chứng thực riêng. |
| **Xoay pepper** | Tùy thiết kế; với pre-hash pepper thường cần mật khẩu đã xác minh hoặc reset. | Mật khẩu dùng với pepper mới, salt mới. | Thay bí mật bổ sung do server quản lý. |

Trong mọi trường hợp, **không gửi mật khẩu gốc hay hash để client tự xác minh**. Hash và việc xác minh thuộc backend; client gửi yêu cầu qua kết nối TLS.

## 2. Các điều kiện phải hoàn tất trước khi tạo hash

Luồng đổi mật khẩu là thao tác có tác động lớn lên quyền kiểm soát tài khoản. Chỉ có một session cookie hợp lệ đôi khi **chưa đủ**, vì session có thể đã bị đánh cắp hoặc bị để mở trên máy dùng chung.

Quy trình phù hợp với phần lớn hệ thống dựa trên mật khẩu:

1. **Xác thực phiên và quyền thay đổi:** xác định đúng user từ server-side session/access token, không tin user_id do request body tự khai báo.
2. **Bảo vệ yêu cầu:** dùng HTTPS/TLS, kiểm tra CSRF đối với phiên dựa trên cookie, kiểm soát origin khi phù hợp, và giới hạn tốc độ thay mật khẩu.
3. **Tái xác thực theo chính sách:** yêu cầu mật khẩu hiện tại hoặc một cơ chế step-up được chấp nhận; bổ sung MFA khi rủi ro cao hoặc chính sách yêu cầu. Mật khẩu hiện tại **không thay thế MFA**, và MFA không nhất thiết cho phép bỏ qua toàn bộ chính sách xác minh thay đổi mật khẩu.
4. **Lấy trạng thái mới nhất của credential:** bao gồm scheme, encoded hash và revision; tránh dựa vào bản sao được cache quá lâu.
5. **Xác minh mật khẩu hiện tại** bằng API verify tương ứng với hash đã lưu; nếu sai, không tạo thay đổi tài khoản.
6. **Kiểm tra mật khẩu mới** theo chính sách mật khẩu hiện hành; rồi mới tạo hash mới.

Ví dụ, khi tài khoản đang lưu Argon2id, gọi **PasswordHasher.verify(stored_hash, current_password_input)**; thư viện đọc salt và m/t/p từ bản ghi cũ. Nếu trước đó dùng bcrypt, scrypt hoặc PBKDF2, cần chọn đúng legacy verifier theo metadata tin cậy của server; không cố xác minh bcrypt hash bằng Argon2id.

**Giới hạn quan trọng:** Không dùng quyền truy cập email đơn thuần để âm thầm coi như người dùng đã chứng minh mật khẩu hiện tại. Nếu thật sự không nhớ mật khẩu cũ, áp dụng **luồng reset riêng** với bằng chứng khôi phục, token đủ mạnh, thời hạn ngắn, một lần sử dụng và các bước chống chiếm quyền.

### Vì sao không xác minh bằng cách so hash mới tạo?

~~~python
# SAI: hàm hash thông thường tạo salt mới trên mỗi lần gọi.
candidate_hash = hasher.hash(current_password_input)
if candidate_hash == stored_hash:
    ...  # Có thể sai dù mật khẩu giống nhau.
~~~

Đúng là gọi **verify()** trên hash đã lưu, không tạo một encoded hash với salt mới rồi so hai chuỗi. Với KDF mà ứng dụng tự lưu salt và cost, phải tính digest ứng viên bằng **salt/cost cũ** rồi so digest bằng API timing-safe hoặc dùng verifier cấp cao của thư viện.

## 3. Kiểm tra mật khẩu mới trước khi hash

Mật khẩu mới cần đủ mạnh và sử dụng được trong thực tế. Một số kiểm tra phù hợp:

- **Độ dài và tính hợp lệ:** khuyến khích passphrase dài; cho phép khoảng trắng và các ký tự phù hợp. Giới hạn kích thước request/input có kiểm soát để phòng cạn tài nguyên; đừng âm thầm cắt mật khẩu dài.
- **Mật khẩu yếu hoặc đã bị lộ:** đối chiếu với danh sách mật khẩu phổ biến/đã lộ theo giải pháp bảo vệ dữ liệu phù hợp. Không chỉ dựa vào yêu cầu có chữ hoa, số và ký tự đặc biệt.
- **Quy tắc Unicode/encoding nhất quán:** xác định rõ cách xử lý input. Không tự ý lowercase, trim khoảng trắng hoặc biến đổi mật khẩu do người dùng nhập nếu chính sách không định nghĩa rõ.
- **Mật khẩu mới khác mật khẩu hiện tại:** nếu chính sách yêu cầu, có thể dùng **verify(stored_hash, new_password_input)** để xác định người dùng đang nhập lại cùng mật khẩu. Không so chuỗi encoded hash vì salt khác nhau.
- **Mật khẩu và xác nhận mật khẩu:** client có thể so hai trường để giảm lỗi gõ; backend vẫn phải kiểm tra giá trị theo hợp đồng API và không bao giờ lưu trường xác nhận.

Một hệ thống có yêu cầu kiểm tra lịch sử mật khẩu cần giải quyết vấn đề riêng: so mật khẩu ứng viên với **các hash lịch sử được lưu theo chính sách**, bảo vệ quyền truy cập và thời hạn lưu. Không lưu danh sách mật khẩu gốc hoặc hash nhanh của các mật khẩu cũ chỉ để so lịch sử. Quy định không tái sử dụng phải được cân nhắc theo mô hình rủi ro, không áp dụng tùy tiện.

**Không ghi mật khẩu mới vào log, telemetry, message queue, outbox, crash dump có thể truy cập rộng rãi hay email thông báo.** Cần chú ý cả cơ chế ghi body request tự động của web framework hoặc reverse proxy.

## 4. Tạo hash mới bằng Argon2id

**Argon2id** thường là lựa chọn ưu tiên cho password hashing mới khi hệ thống có thư viện và hạ tầng phù hợp. Nó là thuật toán password hashing *memory-hard*: phép thử mật khẩu phải tiêu thụ cả thời gian lẫn bộ nhớ, giúp tăng chi phí dò đoán **ngoại tuyến** khi database bị lấy cắp.

Chuỗi hash theo định dạng PHC có dạng minh họa:

~~~text
$argon2id$v=19$m=65536,t=3,p=1$<salt-base64>$<digest-base64>
~~~

| Thành phần | Ý nghĩa | Hành động lúc đổi mật khẩu |
| --- | --- | --- |
| **argon2id** | Biến thể Argon2. | Dùng theo chính sách hiện hành. |
| **v=19** | Phiên bản thuật toán Argon2, không phải số lần rehash. | Thư viện mới ghi phiên bản được hỗ trợ. |
| **m** | Memory cost, đơn vị KiB ở API phổ biến. | Chọn theo khuyến nghị và benchmark tài nguyên. |
| **t** | Time cost — số lượt xử lý, không phải số giây. | Chọn cùng m/p, đo độ trễ thực tế. |
| **p** | Parallelism/lane. | Chọn theo khả năng hạ tầng và tải đồng thời. |
| **salt** | Dữ liệu ngẫu nhiên, riêng cho **mỗi hash**. | **Sinh mới**, không tái sử dụng salt từ hash cũ. |
| **digest** | Kết quả password hashing. | Lưu cùng metadata PHC, không lưu mật khẩu bản rõ. |

Một cấu hình **minh họa**:

~~~text
Argon2id: m = 65536 KiB (64 MiB), t = 3, p = 1
Salt: 16 byte ngẫu nhiên cho từng lần tạo hash
~~~

Đây không phải tuyên bố rằng mọi hệ thống phải có t = 3 hoặc một mức latency cố định. Cần đối chiếu hướng dẫn hiện hành của OWASP/RFC 9106, benchmark trên môi trường triển khai thực tế và đánh giá cả độ trễ ở tải đỉnh.

### Python với argon2-cffi

~~~bash
pip install argon2-cffi
~~~

~~~python
from argon2 import PasswordHasher, Type

hasher = PasswordHasher(
    time_cost=3,
    memory_cost=65536,  # KiB = 64 MiB
    parallelism=1,
    salt_len=16,
    hash_len=32,
    type=Type.ID,
)


def create_new_password_hash(new_password: str) -> str:
    # Sinh salt mới bằng nguồn ngẫu nhiên an toàn trong thư viện.
    return hasher.hash(new_password)


example_password = "Passphrase moi chi de minh hoa 2026!"
hash_a = create_new_password_hash(example_password)
hash_b = create_new_password_hash(example_password)

assert hasher.verify(hash_a, example_password)
assert hasher.verify(hash_b, example_password)
assert hash_a != hash_b  # Xác suất trùng salt ngẫu nhiên rất nhỏ.
~~~

Lưu **hash_a hoặc hash_b** khi tạo tài khoản hoặc đổi mật khẩu; đoạn thử nghiệm chỉ chứng minh hai lần hash cùng mật khẩu thường khác nhau nhờ salt riêng. Không lưu cả hai cho một lần đổi mật khẩu trừ khi có yêu cầu tương thích riêng được thiết kế rõ.

Không tự sinh salt bằng timestamp, email, user ID hoặc bộ sinh số ngẫu nhiên không dành cho mật mã. Với API cấp cao như **PasswordHasher.hash()**, **không cần tự nối salt** vào mật khẩu; thư viện đã thực hiện việc tạo salt và lưu trong encoded hash.

## 5. Salt mới, pepper và cost: thành phần nào thay đổi?

Khi đổi mật khẩu, nguyên tắc là **mỗi lần tạo hash dùng salt ngẫu nhiên mới**. Salt không cần bí mật; nó nằm cùng encoded hash. Mật khẩu mới có thể trùng một chuỗi mà người dùng đã từng dùng (nếu không có chính sách lịch sử), nhưng encoded hash vẫn phải có salt mới. Salt giúp ngăn tái sử dụng kết quả tính sẵn giữa các bản ghi; nó **không thay thế work factor**.

**Pepper** là bí mật bổ sung, lưu ngoài database trong secret manager/HSM/KMS. Nếu hệ thống đã dùng pepper thì luồng tạo hash mới phải tuân theo **cùng thiết kế đã được kiểm chứng**, ví dụ pre-hash HMAC bằng khóa pepper version hiện hành trước khi gọi Argon2id. Trong trường hợp đó:

1. Xác minh mật khẩu hiện tại với **pepper version của bản ghi cũ**.
2. Tạo hash cho mật khẩu mới với **pepper version đang hoạt động**.
3. Lưu encoded hash mới và pepper_version mới **trong cùng cập nhật atomically**.
4. Không lưu nội dung pepper trong DB, không tự đưa pepper vào URL/log và không bỏ qua pepper nếu secret manager tạm lỗi.

Nếu hệ thống **không sử dụng pepper**, không cần tự thêm cơ chế tùy tiện chỉ vì đổi mật khẩu. Pepper không biến SHA-256(password) thành password hashing an toàn khi khóa bị lộ.

| Thuật toán | Khi tạo hash mới | Lưu ý |
| --- | --- | --- |
| **Argon2id** | Sinh salt mới, dùng m/t/p hiện hành. | Ưu tiên cho hệ thống mới khi phù hợp. |
| **scrypt** | Sinh salt mới, cấu hình N/r/p và lưu đầy đủ metadata. | Memory-hard; cần giới hạn RAM và concurrency. |
| **bcrypt** | Dùng salts/cost mới qua API thư viện. | Nhiều triển khai xử lý tối đa 72 byte; cần chú ý Unicode và passphrase dài. |
| **PBKDF2-HMAC** | Salt mới, PRF được chấp nhận, iterations hiện hành. | Chủ yếu dựa vào CPU; có thể dùng khi ràng buộc tuân thủ/triển khai yêu cầu. |
| **SHA-1/SHA-256 đơn thuần** | **Không dùng để lưu mật khẩu mới.** | Quá nhanh trước dò đoán ngoại tuyến dù có so digest timing-safe. |

Nếu bản ghi cũ dùng bcrypt hoặc PBKDF2, lần đổi mật khẩu là cơ hội **chuyển sang Argon2id**: verify cũ bằng đúng verifier legacy, sau đó hash trực tiếp mật khẩu mới bằng thuật toán hiện hành. **Không hash lại chuỗi bcrypt/PBKDF2 cũ** để thay cho mật khẩu mới.

## 6. Luồng đổi mật khẩu an toàn

Một luồng tham chiếu:

~~~mermaid
flowchart TD
    A["Nhận yêu cầu đổi mật khẩu qua TLS"] --> B["Kiểm tra session, CSRF, rate limit, step-up"]
    B --> C["Tải hash/scheme/revision hiện hành"]
    C --> D["Verify mật khẩu hiện tại theo đúng hash đã lưu"]
    D --> E{"Mật khẩu cũ hợp lệ?"}
    E -- "Không" --> F["Lỗi chung, không thay đổi credential"]
    E -- "Có" --> G["Kiểm tra chính sách mật khẩu mới"]
    G --> H{"Mật khẩu mới hợp lệ?"}
    H -- "Không" --> I["Trả lỗi validation an toàn"]
    H -- "Có" --> J["Tạo hash Argon2id mới, salt mới"]
    J --> K["BEGIN transaction ngắn"]
    K --> L["CAS cập nhật hash/revision + policy phiên"]
    L --> M{"Ghi thành công và trạng thái còn hợp lệ?"}
    M -- "Không" --> N["ROLLBACK hoặc recheck; không ghi đè"]
    M -- "Có" --> O["Ghi outbox thông báo, COMMIT"]
    O --> P["Thu hồi/đánh giá các phiên khác, xác thực lại nếu cần"]
    O --> Q["Worker gửi thông báo sau commit"]
~~~

**Không nên giữ database transaction mở** trong lúc Argon2id đang dùng CPU/RAM để tạo hash. Phép hash nên thực hiện sau khi verify và validate thành công, **trước** transaction ghi. Transaction chỉ cập nhật những trường cần nhất quán: password hash, scheme, pepper_version nếu có, password_revision, dấu thời gian đổi mật khẩu, dấu phiên/token cần thu hồi và event outbox.

Nếu request bị gián đoạn **trước commit**, hash mới chưa được áp dụng. Nếu commit đã thành công nhưng HTTP response thất lạc, request retry không được mặc định đổi mật khẩu lần nữa chỉ dựa trên dữ liệu cũ; cần tải trạng thái mới nhất và thực hiện tái xác minh hoặc xử lý idempotency theo chính sách.

## 7. Thực hành Python: verify mật khẩu cũ rồi chuẩn bị hash mới

Mẫu dưới đây minh họa phần **password hashing** độc lập với framework và database. Nó giả định tài khoản đã dùng Argon2id; hệ thống thật có nhiều thuật toán phải có bộ định tuyến scheme tin cậy của server và bộ xác minh tương ứng.

~~~python
from dataclasses import dataclass

from argon2 import PasswordHasher, Type
from argon2.exceptions import (
    InvalidHashError,
    VerificationError,
    VerifyMismatchError,
)


@dataclass(frozen=True)
class StoredCredential:
    user_id: str
    encoded_hash: str
    password_revision: int


class InvalidCredentialRecord(Exception):
    """Bản ghi hash bị lỗi hoặc không được hỗ trợ."""


class PasswordPolicyViolation(Exception):
    """Mật khẩu mới chưa thỏa điều kiện của ứng dụng."""


hasher = PasswordHasher(
    time_cost=3,
    memory_cost=65536,
    parallelism=1,
    salt_len=16,
    hash_len=32,
    type=Type.ID,
)


def check_password_hash(stored_hash: str, password: str) -> bool:
    try:
        return hasher.verify(stored_hash, password)
    except VerifyMismatchError:
        return False
    except (InvalidHashError, VerificationError) as exc:
        raise InvalidCredentialRecord("Cannot verify stored hash") from exc


def prepare_password_change(
    credential: StoredCredential,
    current_password: str,
    new_password: str,
) -> str | None:
    # Xác thực session, CSRF, step-up/MFA và rate limit
    # phải được thực hiện ở tầng điều phối trước khi gọi hàm.
    if not check_password_hash(credential.encoded_hash, current_password):
        return None

    # Hàm validate sản phẩm cần kiểm tra độ dài, mật khẩu lộ/yếu,
    # chính sách Unicode và các quy tắc liên quan.
    if not new_password or len(new_password.encode("utf-8")) > 4096:
        raise PasswordPolicyViolation("Invalid password input")

    # Không cho dùng lại đúng mật khẩu hiện tại nếu policy yêu cầu.
    if check_password_hash(credential.encoded_hash, new_password):
        raise PasswordPolicyViolation("New password must be different")

    # Chỉ tạo hash từ mật khẩu MỚI, với salt mới/cost hiện hành.
    return hasher.hash(new_password)
~~~

Trong ví dụ, giới hạn 4.096 byte là **giới hạn vận hành minh họa**, không phải ngưỡng phổ quát được tiêu chuẩn hóa. Validation production cần thống nhất với API và chính sách mật khẩu; không tự truncate. Việc verify mật khẩu mới để kiểm tra trùng lặp cũng tốn tài nguyên, nên cần tính vào ngân sách CPU/RAM và hạn mức request.

Giá trị trả về là **hash mới đã chuẩn bị** hoặc None khi mật khẩu hiện tại sai. **Không** tự xem kết quả hash là một lần đổi mật khẩu đã commit. Tầng điều phối cần cập nhật database có điều kiện, thu hồi phiên, ghi notification event và chỉ trả thành công khi thay đổi bền vững đã được ghi.

### Lưu ý về lỗi và thời gian xử lý

- **VerifyMismatchError** nghĩa là mật khẩu ứng viên không khớp; không tạo hash mới.
- Hash lỗi, thuật toán chưa hỗ trợ hoặc thiếu pepper phải **fail closed** và được cảnh báo qua hệ thống vận hành; không bỏ qua bước xác minh mật khẩu hiện tại.
- API ngoài có thể trả thông báo lỗi chung khi tái xác thực thất bại, không tiết lộ metadata hash/pepper. Không dùng lỗi khác biệt để gợi ý tài khoản có tồn tại.
- Dùng giới hạn tốc độ và số tác vụ hashing chạy đồng thời để giảm brute force trực tuyến và DoS. **Rate limiting không ngăn dò đoán ngoại tuyến** khi kẻ tấn công có bản sao database.
- **Không log** mật khẩu hiện tại, mật khẩu mới, encoded hash, pre-hash HMAC hoặc bí mật pepper.

## 8. Cập nhật nguyên tử, tránh race condition

Một tình huống nguy hiểm: user bấm đổi mật khẩu ở hai thiết bị hoặc một yêu cầu reset diễn ra song song. Cả hai request có thể đã xác minh được mật khẩu cũ trước khi request đầu ghi hash mới.

Nếu ứng dụng chỉ cập nhật theo user_id:

~~~sql
-- KHÔNG ĐỦ AN TOÀN trước thay đổi đồng thời.
UPDATE password_credentials
SET encoded_hash = :new_hash
WHERE user_id = :user_id;
~~~

Request chậm có thể **ghi đè mật khẩu mới của request nhanh**, khiến người dùng không biết cuối cùng mật khẩu nào đang có hiệu lực.

Sử dụng cập nhật có điều kiện (**compare-and-swap, CAS**) dựa trên phiên bản và/hoặc hash cũ:

~~~sql
BEGIN;

UPDATE password_credentials
SET scheme = 'argon2id',
    encoded_hash = :new_phc_hash,
    pepper_version = :new_pepper_version,
    password_revision = password_revision + 1,
    password_changed_at = now()
WHERE user_id = :user_id
  AND password_revision = :old_password_revision
  AND encoded_hash = :previous_hash;

-- Ứng dụng PHẢI kiểm tra số hàng vừa cập nhật:
-- nếu không đúng 1 hàng -> ROLLBACK, không ghi outbox/commit thành công.

-- Nếu cập nhật đúng 1 hàng:
-- ghi password_revoked_after/session epoch trong cùng DB nếu được thiết kế;
-- INSERT outbox notification event không chứa mật khẩu/hash.

COMMIT;
~~~

Đây là **pseudocode SQL theo ý tưởng**, không phải transaction độc lập có thể chạy nguyên văn: việc kiểm tra row count và quyết định COMMIT/ROLLBACK phải được thực hiện bởi ứng dụng hoặc thủ tục DB. Cột pepper_version chỉ dùng khi hệ thống thực sự có pepper; schema không có pepper thì bỏ trường này.

Nếu CAS ảnh hưởng **0 hàng**, phải kiểm tra lại: có thể một request khác vừa đổi/reset mật khẩu hoặc đã nâng hash. **Không** retry bằng UPDATE không điều kiện; cũng không cấp thêm phiên đăng nhập dựa trên mật khẩu cũ vừa bị vô hiệu hóa.

### Hash mới và thông báo phải nhất quán

Trong cùng transaction có thể cập nhật:

1. Bản ghi credential mới và password_revision.
2. Dấu mốc khiến phiên/token cũ bị vô hiệu hóa theo chính sách hệ thống.
3. Sự kiện outbox **password_changed** chứa user ID/event ID và metadata không bí mật cần cho thông báo.

Email/SMS thông báo người dùng **không chạy trong transaction**. Worker đọc outbox **sau commit** và gửi thông báo theo mô hình at-least-once với retry/deduplication. Không gửi password mới, password cũ hoặc encoded hash trong email.

Nếu hệ thống dùng session/token store khác DB, việc thu hồi có thể không atomically cùng hash mới. Cần chiến lược để đảm bảo hiệu lực (ví dụ session epoch/password_revision được kiểm tra trong mỗi request, hoặc outbox cập nhật tới session store với độ trễ được giám sát). Không tuyên bố tất cả thiết bị đã bị đăng xuất nếu việc thu hồi mới chỉ nằm trong hàng đợi.

## 9. Phiên đăng nhập sau khi đổi mật khẩu

Đổi mật khẩu không chỉ là ghi một hash. Nó còn liên quan đến các phiên đăng nhập, refresh token, thiết bị đã đăng nhập và cảnh báo bảo mật.

| Thành phần | Điều cần quyết định | Rủi ro khi bỏ qua |
| --- | --- | --- |
| **Session hiện tại** | Có tiếp tục phiên sau step-up hay yêu cầu đăng nhập lại? | Phiên bị đánh cắp có thể tiếp tục thao tác. |
| **Session trên thiết bị khác** | Thu hồi ngay, cho người dùng chọn, hoặc xử lý theo rủi ro/chính sách. | Kẻ đã có session cũ vẫn truy cập dù password mới được tạo. |
| **Refresh token** | Có rotate/revoke các token cũ tương ứng không? | Thiết bị cũ có thể tạo access token mới. |
| **API key/ủy quyền ứng dụng** | Có bị ảnh hưởng theo thiết kế không? | Mật khẩu đã đổi nhưng credential độc lập vẫn còn hiệu lực. |
| **Thông báo bảo mật** | Gửi sau commit, không chứa password. | Người dùng không phát hiện thay đổi trái phép. |
| **Audit event** | Ghi thời điểm, user, loại thao tác và thông tin rủi ro có giới hạn. | Khó truy vết sự cố; không được ghi bí mật. |

Với tình huống nghi ngờ chiếm quyền hoặc reset mật khẩu, chính sách thường nghiêng về **thu hồi các phiên khác và yêu cầu xác thực lại**. Tuy nhiên, lựa chọn phải được định nghĩa rõ và thực thi nhất quán ở session database, cache, access token hoặc hệ thống xác thực ngoài.

**Đặc biệt với JWT tự chứa:** đổi hash trong database **không tự làm JWT đã phát hành hết hiệu lực**. Nếu yêu cầu thu hồi ngay, cần thiết kế thời hạn token ngắn và cơ chế kiểm tra trạng thái thu hồi/session epoch hoặc một hạ tầng thu hồi phù hợp.

## 10. Hiệu năng Argon2id và nguy cơ gây quá tải

Argon2id dùng memory hardness để làm mỗi lần thử mật khẩu trở nên đắt đỏ hơn với kẻ tấn công ngoại tuyến. Nhưng server cũng phải thực hiện các phép verify/hash đó.

Với **m = 64 MiB**, các phép tính cùng lúc cần ngân sách bộ nhớ tương ứng:

~~~text
1 phép hash               ~64 MiB vùng nhớ hashing
10 phép hash đồng thời    ~640 MiB vùng nhớ hashing
20 phép hash đồng thời    ~1.280 MiB (~1,25 GiB)
40 phép hash đồng thời    ~2.560 MiB (~2,5 GiB)
~~~

Đây chỉ là **ước lượng vùng hashing**, chưa tính RAM của ứng dụng, thread, DB client và cache. Một yêu cầu đổi mật khẩu có thể chạy **nhiều phép verify cộng thêm một phép hash mới**; không nên bỏ qua tổng chi phí khi benchmark.

Đặt giới hạn:

- **Rate limiting** theo user, IP và ngữ cảnh rủi ro cho endpoint đổi mật khẩu.
- **Giới hạn concurrency** của tác vụ password hashing dựa trên bộ nhớ/CPU khả dụng.
- **Giới hạn độ dài request và kích thước password** theo chính sách công khai để ngăn input bất thường; không cắt chuỗi mật khẩu âm thầm.
- **Giới hạn thời gian request/hàng đợi** có kiểm soát, tránh để kết nối DB bị giữ mở trong lúc KDF chạy.
- **Đo latency p50/p95/p99, CPU, RSS/peak RAM** trên hạ tầng thực tế trước khi tăng work factor.

Không “tối ưu” bằng cách giảm cost tùy theo người dùng, dùng SHA-256 thay Argon2id, hoặc bỏ bước xác minh mật khẩu cũ để tăng thông lượng. Nếu hạ tầng quá tải, cần điều chỉnh khả năng xử lý, hàng đợi và giới hạn tải thay vì hạ cấp bảo mật không kiểm soát.

## 11. Khi tài khoản đang dùng bcrypt, scrypt hoặc PBKDF2

Một hệ thống nhiều năm có thể chứa hash thuộc nhiều thuật toán. **Đổi mật khẩu** là thời điểm phù hợp để chuyển bản ghi cũ sang Argon2id:

1. Đọc metadata tin cậy của bản ghi cũ: thuật toán, salt, iterations/cost, format version và pepper version nếu có.
2. Verify **mật khẩu hiện tại** bằng đúng thuật toán và cách xử lý đầu vào của dữ liệu cũ; không thử đoán ngẫu nhiên scheme dựa vào số ký tự.
3. Kiểm tra mật khẩu mới theo chính sách hiện hành. Khi phù hợp, không cho dùng lại mật khẩu hiện tại.
4. Hash **mật khẩu mới** trực tiếp bằng Argon2id với salt mới, cost mới. Không lấy hash bcrypt/scrypt/PBKDF2 cũ làm đầu vào.
5. Cập nhật atomically cả **scheme + encoded_hash + pepper_version + revision** theo CAS.
6. Dừng phát sinh hash legacy từ mọi luồng ghi; theo dõi số tài khoản chưa nâng cấp và có quy trình reset cho tài khoản không hoạt động.

**Các bẫy thường gặp:**

| Hệ cũ | Vấn đề cần quan tâm lúc verify mật khẩu hiện tại |
| --- | --- |
| bcrypt | Tiền tố phiên bản và giới hạn 72 byte ở nhiều triển khai; encoding/pre-hash cũ. Không tự cắt mật khẩu mà chưa biết quy tắc gốc. |
| scrypt | N/r/p và salt phải dùng đúng bản ghi; giới hạn memory từ metadata để tránh cấp phát quá mức. |
| PBKDF2 | PRF HMAC, iterations, salt, digest length và encoding phải khớp bản ghi cũ. |
| SHA-1/SHA-256 legacy | Hash nhanh, không phù hợp lưu trữ mới; cân nhắc ưu tiên reset nếu nguy cơ lộ dữ liệu cao. |
| Argon2id v/cost cũ | Verify theo thông số trong PHC; tạo hash mới bằng policy hiện hành. |

Không thể dùng một thao tác **bulk update** để đổi tất cả hash cũ sang Argon2id đúng nghĩa nếu server không biết mật khẩu gốc. Với tài khoản lâu không đăng nhập, cần luồng reset có xác minh danh tính thay vì giữ verifier lỗi thời vô hạn.

## 12. Kiểm thử: thế nào là đổi mật khẩu thành công?

Một bài thực hành tốt cần kiểm thử cả chức năng lẫn an toàn vận hành:

| Trường hợp | Kết quả mong đợi |
| --- | --- |
| Mật khẩu hiện tại đúng, mật khẩu mới đạt chính sách | Tạo Argon2id hash với salt mới, CAS/commit thành công, áp dụng chính sách phiên. |
| Mật khẩu hiện tại sai | Không thay đổi credential, không cấp đặc quyền; thông báo an toàn. |
| Mật khẩu mới quá yếu hoặc đã lộ | Từ chối theo chính sách, không ghi hash mới. |
| Mật khẩu mới trùng mật khẩu hiện tại | Xử lý theo chính sách cấm tái sử dụng; không so encoded hash với salt mới. |
| Mật khẩu có dấu cách/Unicode hợp lệ | Bảo toàn giá trị theo quy tắc nhất quán, không âm thầm trim/truncate. |
| Hai yêu cầu đổi mật khẩu đồng thời | Tối đa một CAS dựa trên revision cũ thành công; không ghi đè dữ liệu mới. |
| Reset mật khẩu xảy ra giữa verify và commit | CAS thất bại, không cấp phiên dựa vào credential cũ. |
| Bản ghi bcrypt/PBKDF2 cũ, mật khẩu hiện tại đúng | Verify bằng legacy verifier rồi tạo hash Argon2id từ mật khẩu **mới**. |
| Hash cũ hỏng hoặc thiếu pepper | Fail closed, cảnh báo nội bộ, sử dụng quy trình khôi phục phù hợp. |
| DB lỗi trước commit | Password hash cũ vẫn nguyên vẹn, không báo đổi thành công. |
| Commit thành công nhưng gửi email lỗi | Password mới có hiệu lực; outbox retry thông báo sau commit. |
| Phiên thiết bị khác theo chính sách phải bị thu hồi | Các phiên cũ không tiếp tục có quyền sau khi trạng thái thu hồi có hiệu lực. |
| Nhiều yêu cầu KDF đồng thời | Không vượt ngân sách RAM/CPU đã cấu hình; rate limit và hàng đợi hoạt động. |

### Checklist trước khi đưa vào production

1. Endpoint đổi mật khẩu có **session hợp lệ, CSRF protection, rate limit và tái xác thực/step-up** theo rủi ro.
2. Mật khẩu hiện tại được verify bằng **đúng thuật toán và salt/cost đã lưu**; không so hai encoded hash với salt khác.
3. Mật khẩu mới được kiểm tra về độ dài, chất lượng, dữ liệu đã lộ và quy tắc input; không tự cắt hoặc ghi log.
4. Hash mới tạo **trực tiếp từ mật khẩu mới** bằng Argon2id hoặc thuật toán chuyên dụng được phê duyệt; **salt mới mỗi lần**.
5. Cấu hình m/t/p hoặc cost đã được benchmark trên hạ tầng đích, có giới hạn hash concurrency.
6. Nếu dùng pepper, khóa được giữ ngoài DB, version được cập nhật **cùng** hash mới và không fallback không pepper.
7. Cập nhật **scheme/hash/revision** atomically bằng CAS, tránh ghi đè thay đổi mật khẩu khác.
8. Có chính sách thu hồi session/refresh token và thông báo bảo mật chỉ sau commit, qua outbox nếu phù hợp.
9. Legacy bcrypt/scrypt/PBKDF2 được verify đúng và nâng sang format hiện hành; không hash lại digest cũ để giả làm password.
10. Đã kiểm thử lỗi, concurrency, retry, tài khoản bị chiếm quyền và khả năng khôi phục khi database/secret manager gặp sự cố.

**Ghi nhớ:** Đổi mật khẩu an toàn nghĩa là **xác minh quyền thay đổi, xác minh mật khẩu hiện tại theo hash cũ, rồi hash trực tiếp mật khẩu mới với salt và chi phí hiện hành**. Bản ghi mới phải được ghi nguyên tử, không ghi đè yêu cầu đổi/reset đồng thời, và cần đi kèm chính sách thu hồi phiên. Việc tạo hash mới bảo vệ trước dò đoán ngoại tuyến; nó **không thay thế** xác thực phiên, MFA, CSRF, rate limiting và các biện pháp bảo vệ luồng đăng nhập.

**Tài liệu tham khảo:** [OWASP Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html), [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html), [OWASP Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html), [RFC 9106 — Argon2 Memory-Hard Function](https://www.rfc-editor.org/rfc/rfc9106), [argon2-cffi API](https://argon2-cffi.readthedocs.io/en/stable/api.html). Đối chiếu tài liệu thư viện và chính sách bảo mật hiện hành trước khi triển khai thực tế.
