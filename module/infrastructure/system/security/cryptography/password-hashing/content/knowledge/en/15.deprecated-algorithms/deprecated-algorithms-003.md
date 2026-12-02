# Lưu mật khẩu bằng SHA-256: vì sao không nên và cách nâng cấp an toàn

## 1. Vấn đề: SHA-256 tốt cho hash, nhưng không đủ cho password hashing

**SHA-256** là hàm băm mật mã thuộc họ SHA-2, nhận dữ liệu đầu vào có độ dài biến đổi và trả về kết quả **256 bit**. Nó được dùng rộng rãi trong các giao thức, cấu trúc dữ liệu và cơ chế kiểm tra toàn vẹn. Bản thân SHA-256 **không phải thuật toán đã bị phá vỡ hoàn toàn** hay bị cấm dùng cho mọi mục đích.

Tuy nhiên, việc lưu mật khẩu theo công thức:

~~~text
password_hash = SHA256(password)
~~~

là một **cách lưu mật khẩu lỗi thời, không phù hợp cho hệ thống mới**. Điểm yếu cốt lõi không phải “SHA-256 giải mã được”, mà là **SHA-256 tính quá nhanh**: nếu dữ liệu hash bị sao chép, kẻ tấn công có thể thử một số lượng lớn mật khẩu ứng viên ngoại tuyến.

Trong module **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING**, mục tiêu là lưu và xác minh mật khẩu trước nguy cơ dò đoán ngoại tuyến, phân biệt **password hashing** với băm mật mã và mã hóa thông thường, đồng thời biết khi nào nên dùng Argon2id, bcrypt, scrypt hoặc PBKDF2.

> **Kết luận trước:** Không dùng SHA-256 trực tiếp, dù có thêm một salt đơn giản, làm bộ xác minh mật khẩu. Dùng **password KDF chuyên dụng** với salt ngẫu nhiên, tham số chi phí được đo đạc, chính sách mật khẩu và cơ chế bảo vệ đăng nhập. Nếu hệ thống cũ đã lưu SHA-256, cần **xác minh tương thích rồi chuyển đổi an toàn** hoặc yêu cầu đặt lại mật khẩu.

## 2. SHA-256 giải quyết bài toán nào, password hashing giải quyết bài toán nào?

### Hash mật mã thông thường

SHA-256 có tính chất tính thuận hiệu quả và hướng tới các mục tiêu bảo mật như chống tìm tiền ảnh (*preimage resistance*), chống tìm tiền ảnh thứ hai và chống va chạm. Đầu vào thay đổi nhỏ thường tạo digest khác đáng kể.

Ví dụ:

~~~text
"hello" --> SHA-256 --> 256 bit digest
"Hello" --> SHA-256 --> 256 bit digest khác
~~~

Không có lệnh “giải mã SHA-256” tương tự lệnh giải mã ciphertext khi có khóa. Tuy vậy, nếu một người **đoán được thông điệp đầu vào**, họ có thể tính SHA-256 của thông điệp ấy và so sánh với digest đã biết.

### Password hashing

Mật khẩu thường do con người chọn. Nhiều mật khẩu thuộc một tập ứng viên rất không đồng đều: tên, ngày tháng, chuỗi bàn phím, từ phổ biến hoặc biến thể như thêm số và dấu câu. Password hashing phải được thiết kế với giả định attacker sẽ **thử nhiều ứng viên có xác suất cao trước**.

| Tiêu chí | SHA-256 thông thường | Password KDF như Argon2id |
| --- | --- | --- |
| Mục tiêu chính | Tạo digest mật mã nhanh, cố định độ dài | Khiến mỗi lần đoán mật khẩu tốn tài nguyên |
| Đầu vào thường gặp | Thông điệp hoặc dữ liệu bất kỳ | Mật khẩu có thể có entropy thấp |
| Tốc độ | Được thiết kế để tính hiệu quả | Chủ động tăng chi phí thời gian và/hoặc bộ nhớ |
| Salt riêng cho mỗi password hash | Không tự cung cấp trong phép SHA-256 đơn giản | Thư viện password hashing thường hỗ trợ salt |
| Điều chỉnh chi phí | Không có tham số work factor chuyên dụng | Có tham số cost/bộ nhớ/vòng lặp phù hợp thuật toán |
| Phù hợp lưu mật khẩu trực tiếp | **Không** | **Có**, khi dùng đúng cấu hình |

**256 bit đầu ra không đồng nghĩa mật khẩu có 256 bit entropy.** Độ khó đoán của mật khẩu đến từ cách chọn bí mật, không tự tăng lên chỉ vì đầu ra của hàm băm dài.

## 3. Kẻ tấn công khai thác SHA256(password) như thế nào?

Xét hệ thống minh họa có bảng `users` chứa:

~~~text
user_id  | password_hash
---------|----------------------------------------------------
an       | SHA256("123456")
binh     | SHA256("123456")
chi      | SHA256("mat-khau-pho-bien")
~~~

Các ô trên là **ký hiệu để giải thích**, không phải giá trị digest thực. Nếu An và Bình cùng dùng mật khẩu và cả hai bản ghi lưu `SHA256(password)` không có salt, hai giá trị hash của họ **giống nhau**.

Trong một sự cố, attacker lấy được bản sao bảng dữ liệu. Họ có thể thực hiện quy trình:

1. Chọn một mật khẩu ứng viên phổ biến.
2. Tính SHA-256 của ứng viên với đúng quy tắc mã hóa ký tự mà hệ thống dùng.
3. So kết quả với hash đã đánh cắp.
4. Nếu không khớp, thử ứng viên tiếp theo; nếu khớp, có thể đã tìm được mật khẩu.

~~~mermaid
flowchart TD
    A["Bản sao bảng SHA256(password) bị lộ"] --> B["Chọn một mật khẩu ứng viên"]
    B --> C["SHA-256(ứng viên)"]
    C --> D{"Hash có khớp bản ghi?"}
    D -->|"Không"| B
    D -->|"Có"| E["Ứng viên có thể là mật khẩu thực"]
~~~

Attacker **không cần truy cập API đăng nhập cho mỗi phép thử**, nên rate limit hay CAPTCHA của hệ thống không giới hạn số lần thử trên bản sao hash. Đó là **offline cracking**. Khi có danh sách ứng viên tính trước, cùng một kết quả SHA-256 có thể dùng đối chiếu nhiều tài khoản hoặc nhiều cơ sở dữ liệu không dùng salt.

### Vì sao không cần “phá SHA-256”?

Giả sử mật khẩu được sinh đều trong một tập chỉ có một triệu ứng viên. Độ khó đoán lý thuyết của nó là:

\[
H=\log_2(10^6)\approx19{,}9\ \text{bit}.
\]

Attacker chỉ cần xét tập nhỏ này thay vì không gian \(2^{256}\) digest giả định. Với mật khẩu do con người tự nghĩ, việc chọn **không đều** còn làm các ứng viên phổ biến có khả năng được thử sớm. Khả năng chống tìm tiền ảnh của SHA-256 với một giá trị đích ngẫu nhiên **không cứu được mật khẩu đầu vào yếu**.

## 4. Những biến thể SHA-256 dễ tạo cảm giác an toàn sai

Không phải chỉ công thức không salt mới có vấn đề. Nhiều hệ thống cũ đã từng thử “gia cố” SHA-256 theo cách tùy biến.

| Công thức lưu trữ | Vấn đề chính | Đánh giá |
| --- | --- | --- |
| `SHA256(password)` | Rất nhanh; người dùng trùng mật khẩu có hash trùng | **Không phù hợp** |
| `SHA256(salt \|\| password)` | Salt ngăn nhiều bảng tính trước dùng chung, nhưng mỗi phép thử vẫn nhanh | **Chưa đủ** |
| `SHA256(password \|\| salt)` | Có salt nhưng vẫn dùng một hash nhanh và cách ghép tùy ý | **Chưa đủ** |
| `SHA256(SHA256(password))` | Hai lượt hash nhanh vẫn không tạo work factor đủ lớn | **Không phù hợp** |
| Lặp SHA-256 một số lần do ứng dụng tự đặt | Dễ tạo thiết kế tùy biến khó kiểm định, thiếu định dạng và quy tắc nâng cấp | **Không thay cho password KDF** |
| `HMAC_SHA256(secret, password)` đơn lẻ | Có khóa bí mật bổ sung nhưng phép thử vẫn nhanh nếu khóa bị lộ hoặc dịch vụ xác minh bị lạm dụng | **Không thay cho KDF có cost** |
| **PBKDF2-HMAC-SHA-256** với salt và số vòng được phê duyệt | Là **KDF chuyên dụng**, dùng HMAC-SHA-256 làm thành phần bên trong | **Có thể phù hợp** |

Ký hiệu `\|\|` nghĩa là ghép chuỗi byte. Các công thức này phải tính trên **byte** cụ thể; thay đổi Unicode normalization hoặc cách mã hóa có thể làm kết quả khác đi. Đây là lý do không tự suy thuật toán cũ chỉ từ tên cột `password_hash`.

### Tại sao “SHA-256 có salt” vẫn chưa đủ?

Salt ngẫu nhiên, riêng cho từng hash **là điều cần**, nhưng nó không làm một lần SHA-256 tốn thêm đáng kể CPU hoặc bộ nhớ. Khi attacker có bản ghi salt và hash, họ vẫn có thể kiểm tra các ứng viên tương ứng một cách hiệu quả.

Salt chủ yếu hạn chế **tái sử dụng các kết quả tính trước giữa các bản ghi**, bao gồm rainbow table. Salt không làm mật khẩu yếu trở nên khó đoán, không phải khóa bí mật và không thay tham số chi phí KDF.

### SHA-256 có còn được sử dụng bên trong hệ thống mật khẩu an toàn?

**Có.** Ví dụ, PBKDF2-HMAC-SHA-256 dùng SHA-256 làm thành phần mật mã trong cơ chế **có salt và số vòng lặp**. Có thể dùng HMAC-SHA-256 trong một thiết kế pepper được đánh giá. Điều bị phản đối ở đây là **lưu trực tiếp digest nhanh của mật khẩu** như một password verifier, không phải mọi sự xuất hiện của SHA-256.

## 5. Lưu mật khẩu đúng cách cần những lớp nào?

Một bản ghi password hash hiện đại thường được tạo theo sơ đồ:

\[
\text{verifier}=
\operatorname{PasswordKDF}(\text{password},\text{salt},\text{cost}).
\]

**Salt:** giá trị ngẫu nhiên riêng cho mỗi lần tạo hash, thường do thư viện tự sinh. Salt được phép lưu công khai cùng hash và tham số. Khi đổi/đặt lại mật khẩu, tạo salt mới. Khi xác minh, dùng **salt đã lưu**.

**Cost:** tham số khiến mỗi lần thử tốn CPU và/hoặc bộ nhớ; phải benchmark trên máy phục vụ đăng nhập thực tế để cân bằng chống dò ngoại tuyến và khả năng chịu tải.

**Chính sách mật khẩu:** khuyến khích mật khẩu dài hoặc passphrase khó đoán, chặn mật khẩu phổ biến/bị lộ, hỗ trợ password manager và không buộc công thức ký tự hình thức không cần thiết.

**Bảo vệ đăng nhập:** TLS, giới hạn số lần thử trực tuyến, MFA khi phù hợp, thông báo lỗi không lộ thông tin tài khoản, quản lý và thu hồi phiên khi mật khẩu bị thay đổi.

~~~mermaid
flowchart LR
    A["Mật khẩu hợp lệ theo chính sách"] --> B["Password KDF"]
    S["Salt ngẫu nhiên riêng + tham số cost"] --> B
    B --> C["Lưu hash + salt + thuật toán + cost"]
    D["Đăng nhập: mật khẩu người dùng nhập"] --> E["Thư viện verify"]
    C --> E
    E --> F["Đúng/sai; tiếp tục MFA và điều kiện cấp phiên"]
~~~

Một password hash chuyên dụng **không phải ciphertext mã hóa** có thể giải mã bằng khóa. Ứng dụng không cần lấy lại mật khẩu gốc để kiểm tra; người dùng quên mật khẩu phải đi qua quy trình **đặt lại**, không phải “gửi lại mật khẩu đang dùng”.

## 6. Chọn thuật toán thay thế SHA-256 trực tiếp

| Thuật toán | Đặc điểm chính | Lưu ý khi lựa chọn |
| --- | --- | --- |
| **Argon2id** | Tốn bộ nhớ và thời gian, cho phép điều chỉnh bộ nhớ `m`, số lượt `t` và song song `p` | Thường ưu tiên cho hệ thống mới khi có thư viện tin cậy và ngân sách RAM phù hợp |
| **scrypt** | KDF dùng bộ nhớ, tham số `N, r, p` | Có thể là lựa chọn tốt khi Argon2id không sẵn có hoặc hệ thống đã dùng scrypt |
| **bcrypt** | Password hashing với tham số `cost`, thời gian tăng xấp xỉ lũy thừa 2 | Phù hợp trong nhiều hệ thống hiện có, nhưng chú ý giới hạn khoảng **72 byte** ở nhiều triển khai |
| **PBKDF2** | KDF tính nhiều vòng HMAC, ví dụ HMAC-SHA-256 | Có thể phù hợp khi có yêu cầu tuân thủ/tương thích; cần số vòng lặp phù hợp hướng dẫn hiện hành |

**Không có phép chuyển cost trực tiếp** giữa các thuật toán: `bcrypt cost=12` không có cùng ý nghĩa với `Argon2id t=3` hoặc `scrypt N=32768`. Mọi cấu hình cần được đối chiếu tiêu chuẩn hiện hành và đo thời gian, bộ nhớ, CPU cùng tải đồng thời.

Một điểm đáng lưu ý khi giữ bcrypt: **72 byte khác 72 ký tự**, nhất là với mật khẩu Unicode tiếng Việt. Nếu chuyển từ SHA-256 sang bcrypt mà không kiểm soát giới hạn này, có thể vô tình chấp nhận nhiều đầu vào tương đương sau khi bị cắt hoặc khóa người dùng khi thư viện từ chối đầu vào dài. Với ứng dụng mới cần passphrase dài, Argon2id có thể thuận lợi hơn.

## 7. Ví dụ Python: tạo và xác minh hash mới với Argon2id

Ví dụ sau dùng thư viện `argon2-cffi`. `PasswordHasher` tự sinh salt và lưu đủ metadata trong chuỗi hash để lần xác minh sau đọc lại được thuật toán và tham số.

~~~python
# Cài đặt: python -m pip install argon2-cffi
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError

hasher = PasswordHasher()  # Benchmark và cố định chính sách cost ở production.


def hash_password_for_storage(password: str) -> str:
    # Ứng dụng cần kiểm tra độ dài và blocklist trước khi gọi hàm này.
    return hasher.hash(password)


def verify_password(submitted_password: str, stored_hash: str) -> bool:
    try:
        return hasher.verify(stored_hash, submitted_password)
    except (VerificationError, InvalidHashError):
        return False


demo_hash = hash_password_for_storage("vi-du-mat-khau-khong-su-dung-thuc")
assert verify_password("vi-du-mat-khau-khong-su-dung-thuc", demo_hash)
assert not verify_password("mat-khau-sai", demo_hash)
~~~

Trong hệ thống thực:

1. Chỉ lưu chuỗi hash do thư viện trả về; không lưu plaintext.
2. Không tự tạo salt mới khi gọi `verify()`.
3. Đọc chính sách algorithm/cost từ cấu hình máy chủ; không tin metadata quá lớn hoặc thuật toán không hỗ trợ trong bản ghi bị sửa.
4. Tách lỗi vận hành như hash bị hỏng khỏi thông báo xác thực trả cho người dùng; phản hồi công khai có thể chung, nhưng log nội bộ phải đủ để điều tra mà không chứa bí mật.
5. Không trả hash về trình duyệt, không gửi mật khẩu vào log/analytics và không cố “giải mã” digest.

Đoạn mã chỉ minh họa **cách dùng thư viện**; chưa xử lý rate limiting, MFA, trạng thái tài khoản, cập nhật đồng thời và quy trình quên mật khẩu.

## 8. Nếu đang có hàng triệu tài khoản lưu SHA-256 thì phải làm sao?

Hệ thống không thể tự suy ra mật khẩu gốc từ digest SHA-256 đã lưu. Vì vậy, **không thể chuyển trực tiếp mọi bản ghi thành `Argon2id(password)` đúng nghĩa** nếu không có mật khẩu do người dùng cung cấp lại.

Hai hướng chuyển đổi thường gặp:

### 8.1. Nâng cấp khi đăng nhập thành công

Phù hợp khi không có sự cố khiến mật khẩu cũ phải bị thu hồi ngay và hệ thống có thể duy trì **đường xác minh legacy có giới hạn thời gian**:

1. Nhận mật khẩu người dùng qua TLS và kiểm tra giới hạn tốc độ.
2. Xác định bản ghi đang ở phiên bản **legacy SHA-256** hay **Argon2id** từ metadata đáng tin cậy.
3. Nếu là bản ghi cũ, tính SHA-256 theo **đúng quy tắc byte và salt lịch sử**, dùng phép so sánh an toàn để xác minh.
4. Nếu mật khẩu **đúng**, tạo hash Argon2id mới **từ mật khẩu vừa nhập**, salt mới và cấu hình hiện hành.
5. Cập nhật bản ghi bằng giao dịch/compare-and-swap để không ghi đè một lần đổi mật khẩu khác.
6. Sau cập nhật thành công, lần đăng nhập tiếp theo **chỉ** xác minh Argon2id; không dùng lại đường SHA-256.

~~~mermaid
flowchart TD
    A["Người dùng nhập mật khẩu"] --> B{"Credential scheme?"}
    B -->|"argon2id"| C["Verify bằng Argon2id"]
    B -->|"legacy sha256"| D["Verify theo đúng format legacy"]
    D --> E{"Mật khẩu legacy hợp lệ?"}
    E -->|"Không"| F["Từ chối chung"]
    E -->|"Có"| G["Hash lại mật khẩu vừa nhập bằng Argon2id + salt mới"]
    G --> H["Cập nhật có điều kiện; bỏ scheme legacy"]
    C --> I["Kiểm tra trạng thái, MFA, cấp phiên"]
    H --> I
~~~

**Không được cho phép fallback SHA-256 sau khi tài khoản đã được chuyển sang Argon2id.** Nếu có một endpoint đăng nhập cũ hoặc bản sao DB chậm vẫn xác minh digest lỗi thời, mục tiêu chuyển đổi có thể bị vô hiệu.

### 8.2. Buộc đặt lại mật khẩu

Nên cân nhắc khi có bằng chứng hash đã bị đánh cắp, thuật toán cũ đặc biệt yếu, nhiều mật khẩu dễ đoán hoặc chính sách yêu cầu loại bỏ ngay credential cũ:

- Chuyển trạng thái credential sang **bắt buộc đặt lại** và từ chối đăng nhập bằng mật khẩu cũ.
- Xác minh chủ tài khoản bằng quy trình khôi phục độc lập và phù hợp mức rủi ro, có token một lần, giới hạn thời gian và chống lạm dụng.
- Yêu cầu tạo mật khẩu **mới**, lưu bằng Argon2id (hoặc KDF được phê duyệt), salt mới.
- Thu hồi phiên và token có nguy cơ, gửi thông báo bảo mật theo chính sách.

Nếu hash cũ đã bị attacker sao chép, việc xóa nó khỏi DB hoặc tạo hash mới cho **cùng mật khẩu** không xóa được bản sao mà attacker giữ. Việc thay **bí mật đầu vào** mới là yếu tố cần để vô hiệu hóa mật khẩu đã lộ.

## 9. Ví dụ Python: xác minh SHA-256 legacy rồi chuẩn bị nâng cấp

Đoạn mã sau minh họa **đúng một định dạng legacy giả định**: SHA-256 của byte UTF-8 của mật khẩu, lưu ở dạng hex, **không có salt**. Nếu hệ thống thực đã dùng `SHA256(salt || password)`, định dạng base64, mã hóa ký tự khác hoặc nhiều vòng hash, phải xác định chính xác cách tính trước khi thay code; **không dùng ví dụ này để tự đoán định dạng cũ**.

~~~python
# Cài đặt: python -m pip install argon2-cffi
import hashlib
import hmac
from dataclasses import dataclass
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError

hasher = PasswordHasher()


@dataclass(frozen=True)
class Credential:
    scheme: str
    verifier: str
    version: int


def verify_legacy_sha256(
    submitted_password: str, hex_digest: str
) -> bool:
    try:
        stored = bytes.fromhex(hex_digest)
    except ValueError:
        return False
    if len(stored) != hashlib.sha256().digest_size:
        return False

    # Chỉ dùng đường này cho bản ghi legacy có scheme đã xác nhận.
    candidate = hashlib.sha256(
        submitted_password.encode("utf-8")
    ).digest()
    return hmac.compare_digest(candidate, stored)


def verify_and_prepare_upgrade(
    password: str, record: Credential
) -> tuple[bool, str | None]:
    if record.scheme == "legacy-sha256-hex-v0":
        if not verify_legacy_sha256(password, record.verifier):
            return False, None
        # Không làm điều này nếu mật khẩu cũ đã bị yêu cầu thu hồi.
        return True, hasher.hash(password)

    if record.scheme == "argon2id":
        try:
            hasher.verify(record.verifier, password)
        except (VerificationError, InvalidHashError):
            return False, None
        new_hash = (
            hasher.hash(password)
            if hasher.check_needs_rehash(record.verifier)
            else None
        )
        return True, new_hash

    return False, None  # Không fallback cho scheme lạ.
~~~

Hàm trả về:

- `(False, None)` nếu credential không xác minh được.
- `(True, None)` nếu mật khẩu đúng và bản ghi Argon2id chưa cần nâng cấp.
- `(True, new_hash)` nếu mật khẩu đúng và ứng dụng cần thay verifier.

**Ràng buộc quan trọng:** Đoạn mã **không tự đọc/ghi DB**, không kiểm tra trạng thái `RESET_REQUIRED`, không thay thế quy trình MFA và không xử lý lỗi quá tải. Ứng dụng gọi hàm chỉ sau khi đã kiểm tra trạng thái cho phép đăng nhập và giới hạn lưu lượng. Với tài khoản đang bị buộc đặt lại, **không** xác minh SHA-256 chỉ để cho phép đăng nhập như cũ.

Không áp ngưỡng độ dài mật khẩu **mới** trực tiếp lên mật khẩu legacy khi xác minh: làm thế có thể khóa người dùng hợp pháp chỉ vì mật khẩu trước đây ngắn hơn chính sách mới. Thay vào đó, kiểm tra chính sách khi **đặt mật khẩu mới**, hoặc kích hoạt lộ trình đổi/đặt lại. Khi sử dụng Unicode normalization, cần bảo toàn quy tắc legacy để không đổi bí mật được chấp nhận; chỉ áp quy tắc mới sau khi chuyển đổi thích hợp.

## 10. Cập nhật nguyên tử và chống đường xác minh cũ hoạt động trở lại

Khi một lần đăng nhập SHA-256 đúng, **không nên** cập nhật hash mới bằng lệnh ghi mù. Có thể xảy ra đua trạng thái:

~~~text
T0: Yêu cầu đăng nhập X đọc legacy hash.
T1: Chủ tài khoản đặt lại mật khẩu sang hash Argon2id mới.
T2: Yêu cầu X hoàn tất tính Argon2id từ mật khẩu cũ.
T3: Nếu ghi mù, X có thể ghi đè hash mới bằng hash của mật khẩu cũ.
~~~

Cần dùng điều kiện cập nhật dựa vào **phiên bản credential** (hoặc giá trị hash cũ) và kết hợp kiểm tra trạng thái ở thời điểm cấp phiên.

Ví dụ SQL minh họa:

~~~sql
UPDATE user_password_credentials
SET scheme = 'argon2id',
    verifier = :new_argon2id_hash,
    credential_version = credential_version + 1
WHERE user_id = :user_id
  AND scheme = 'legacy-sha256-hex-v0'
  AND credential_version = :observed_version
  AND verifier = :observed_legacy_digest
  AND password_state = 'ACTIVE';
~~~

Sau câu lệnh, ứng dụng phải **kiểm tra số dòng được cập nhật**. Nếu là 0, có thể bản ghi đã thay đổi hoặc bị thu hồi; phải đọc trạng thái mới và **không cấp phiên dựa trên kết quả xác minh đã lỗi thời**. Điều kiện cập nhật và điều kiện cấp phiên phải đồng bộ trong thiết kế có nhiều node/cache/replica.

Trong hệ thống nhiều bản sao:

- Không để service cũ tự động “đọc SHA-256 nếu Argon2id thất bại”.
- Không cho bản sao dữ liệu chậm cập nhật làm sống lại hash đã được thay.
- Không đổi schema theo cách khiến bản ghi thiếu metadata được ngầm coi là SHA-256 hợp lệ.
- Đặt thời hạn loại bỏ đường xác minh legacy và theo dõi tỷ lệ bản ghi còn dùng nó.
- Lưu audit về việc nâng cấp mà **không ghi mật khẩu, digest hoặc giá trị bí mật**.

## 11. Nếu SHA-256 cũ có salt hoặc pepper thì di chuyển ra sao?

Không thể suy luận công thức xác minh từ cụm từ “SHA-256”. Một hệ thống cũ có thể dùng:

~~~text
SHA256(password)
SHA256(salt || password)
SHA256(password || salt)
HMAC_SHA256(pepper, password)
SHA256(SHA256(password))
~~~

Các công thức trên khác nhau về đầu ra. Cần xác nhận **định dạng lưu, byte encoding, vị trí salt, cách ghép, cách lấy pepper, số lần lặp, cách lưu hex/base64** và hành vi Unicode của từng phiên bản ứng dụng. Không tự sửa công thức rồi tuyên bố đã nâng cấp vì có thể khiến tài khoản cũ không đăng nhập được.

Các nguyên tắc xử lý:

1. Có **scheme identifier** tường minh cho từng loại bản ghi; không đoán thuật toán bằng độ dài của cột hash nếu có thể tránh.
2. Đường xác minh legacy chỉ hỗ trợ **những định dạng thật sự đang có**, và bị giới hạn ở các tài khoản được phép tiếp tục di chuyển.
3. Với bản ghi có salt, lấy **đúng salt cũ** khi xác minh; với pepper, lấy đúng phiên bản bí mật từ nguồn được bảo vệ.
4. Sau xác minh hợp lệ, hash **mật khẩu vừa nhập** bằng KDF mới, với **salt mới** và cost phù hợp.
5. Nếu đã xảy ra sự cố bảo mật, ưu tiên thu hồi/đặt lại mật khẩu theo chính sách thay vì tiếp tục chấp nhận bí mật cũ.

**Không được nhầm** `Argon2id(SHA256(password))` với `Argon2id(password)`. Một số chiến lược bọc hash cũ có thể được nghiên cứu như biện pháp tạm thời trong hệ thống đặc thù, nhưng chúng không tự tạo ra mật khẩu mới, có vấn đề định dạng/tương thích và **không thay việc di chuyển hoặc đặt lại đúng cách**. Không thêm nhiều lớp băm tùy ý mà không có phân tích và quy trình loại bỏ.

## 12. Benchmark chi phí khi rời SHA-256

Một lý do người phát triển từng chọn SHA-256 là **nhanh**. Khi chuyển sang Argon2id, scrypt, bcrypt hoặc PBKDF2, đường đăng nhập phải trả thêm chi phí có chủ đích. Cần lập kế hoạch capacity thay vì chỉ thay một dòng code.

| Hoạt động | Chi phí cần đo |
| --- | --- |
| Đăng ký / đặt lại mật khẩu | Tạo một hash mới với cost hiện hành |
| Đăng nhập legacy sai mật khẩu | Xác minh SHA-256 cũ; các kiểm soát chống lộ tài khoản và giới hạn tốc độ vẫn cần |
| Đăng nhập legacy đúng, có nâng cấp | Xác minh legacy **và** tạo hash KDF mới |
| Đăng nhập Argon2id đúng/sai | Thường một phép verify với cost đã lưu |
| Đăng nhập Argon2id cần tăng cost | Verify bản ghi cũ rồi hash lại bằng cấu hình mới |
| Nhiều lượt đăng nhập đồng thời | Tổng CPU, RAM, hàng đợi và thời gian chờ tăng |

Nên đo **KDF duration**, độ trễ toàn tuyến **p50/p95/p99**, CPU, RAM, số phép KDF đang chạy, throughput hoàn tất, queue wait, lỗi và tỷ lệ đăng nhập cần rehash. Các giá trị tham khảo chỉ có ý nghĩa trên phần cứng và tải cụ thể; không lấy số mili giây của máy phát triển làm chuẩn sản xuất.

Ví dụ: nếu Argon2id yêu cầu 64 MiB cho một phép tính thì **20 phép chạy đồng thời** có thể cần khoảng **1.280 MiB riêng phần KDF**, chưa kể runtime, worker, DB driver và bộ nhớ khác. Vì thế cần rate limit **trước** KDF, giới hạn đồng thời và hàng đợi hữu hạn để tránh bị bot làm cạn RAM/CPU.

Không tối ưu để “trở lại nhanh như SHA-256” bằng cách thay KDF chuyên dụng bằng một digest trực tiếp. Thay vào đó, tăng năng lực cụm máy, điều chỉnh giới hạn xác minh, tối ưu các bước không liên quan và chọn work factor phù hợp với mục tiêu rủi ro.

## 13. Xử lý sự cố nếu bảng SHA-256 đã bị lộ

Đối với dữ liệu hash trực tiếp bằng SHA-256, nguy cơ dò ngoại tuyến có thể lớn hơn nhiều so với KDF có cost phù hợp, đặc biệt nếu không có salt hoặc người dùng sử dụng mật khẩu phổ biến.

Quy trình ứng phó cần xét:

1. **Xác định phạm vi:** thuật toán, có salt/pepper hay không, số tài khoản, thời điểm, các bản sao lưu và log liên quan.
2. **Ngăn tái diễn:** chặn lối rò rỉ, thu hẹp quyền truy cập DB, bảo vệ backup, loại bỏ code tạo SHA-256 trực tiếp cho tài khoản mới.
3. **Đánh giá credential:** cân nhắc chuyển sang `RESET_REQUIRED`, buộc đặt mật khẩu mới và thu hồi phiên/refresh token có nguy cơ theo mức độ sự cố.
4. **Khôi phục an toàn:** token đặt lại ngẫu nhiên, dùng một lần, có thời hạn; xác minh chủ tài khoản theo chính sách, không gửi “mật khẩu cũ” qua email.
5. **Bảo vệ người dùng:** thông báo và hướng dẫn đổi mật khẩu ở những nơi họ có thể đã dùng lại bí mật đó, bật MFA, theo dõi đăng nhập bất thường.
6. **Nâng cấp và giám sát:** chỉ tạo Argon2id (hoặc KDF được phê duyệt) cho mật khẩu mới, theo dõi số tài khoản legacy còn lại và rà soát sự kiện xác thực.

**Xóa hash cũ khỏi database không xóa được bản sao đã bị đánh cắp.** Nếu attacker đã dò được mật khẩu, việc chỉ tăng cost hoặc tạo hash khác cho **cùng mật khẩu** cũng không khiến bí mật đó an toàn trở lại.

## 14. Sai lầm thường gặp

**“SHA-256 đã bị phá nên không được dùng ở đâu nữa.”** Không chính xác. SHA-256 vẫn là hàm băm mật mã dùng cho nhiều mục đích; vấn đề ở đây là **dùng trực tiếp để lưu mật khẩu**.

**“256 bit hash nghĩa là mật khẩu có 256 bit độ mạnh.”** Sai. Entropy của mật khẩu phụ thuộc cách người dùng chọn, không phụ thuộc riêng vào độ dài digest.

**“Thêm salt vào SHA-256 là thành password hashing hiện đại.”** Sai. Salt hạn chế bảng tính trước dùng chung, nhưng vẫn thiếu work factor được thiết kế cho chống dò ngoại tuyến.

**“Lặp SHA-256 hai hoặc mười lần đủ thay Argon2id.”** Sai. Công thức tự chế không thay cho KDF chuyên dụng có tham số bảo mật được nghiên cứu và có thư viện hỗ trợ.

**“PBKDF2-HMAC-SHA-256 cũng chứa SHA-256 nên luôn sai.”** Sai. PBKDF2 là một password-based KDF chuyên dụng với salt và số vòng lặp; nó không phải một lần tính `SHA256(password)`.

**“Đổi tên cột password_hash hoặc sửa cost là đã nâng cấp hash cũ.”** Sai. Phải xác minh mật khẩu người dùng rồi tạo verifier mới, hoặc buộc đặt lại.

**“Hash Argon2id được tạo từ digest SHA-256 cũ chính là Argon2id của mật khẩu.”** Sai. Đầu vào KDF đã thay đổi; tính tương thích và mức bảo vệ phải được đánh giá riêng.

**“MFA giúp lưu SHA-256 trực tiếp trở nên chấp nhận được.”** Không. MFA giảm rủi ro chiếm tài khoản trực tuyến, nhưng không khắc phục việc dữ liệu password hash quá dễ bị dò nếu bị đánh cắp.

**“Sau nâng cấp, cứ fallback SHA-256 khi Argon2id verify không khớp.”** Nguy hiểm. Nó có thể cho phép mật khẩu cũ hoặc digest legacy tiếp tục được chấp nhận ngoài ý muốn.

**“Tự động áp chính sách độ dài mới vào login legacy là an toàn hơn.”** Không hẳn. Cách này có thể khóa người dùng hợp lệ mà không có quy trình nâng cấp; phải tách **xác minh bí mật cũ** khỏi **chấp nhận bí mật mới**.

## 15. Checklist nâng cấp hệ thống cũ

- [ ] Xác định các điểm tạo/xác minh SHA-256 trực tiếp, phiên bản định dạng và số bản ghi ảnh hưởng.
- [ ] Phân biệt trường hợp không salt, salt, pepper, vòng lặp hoặc quy tắc Unicode lịch sử; không đoán từ tên cột.
- [ ] Chặn tạo bản ghi SHA-256 trực tiếp mới và chọn password KDF phù hợp, thường ưu tiên Argon2id.
- [ ] Dùng salt ngẫu nhiên riêng cho mỗi hash, lưu thuật toán/cost/phiên bản trong record mới.
- [ ] Benchmark CPU, RAM, p50/p95/p99 và tải đồng thời khi dùng cost mục tiêu.
- [ ] Tách đường legacy bằng scheme identifier rõ ràng; không fallback từ hash mới sang hash cũ.
- [ ] Chỉ nâng cấp sang hash mới **sau khi xác minh thành công** và khi credential chưa bị buộc thu hồi.
- [ ] Cập nhật có điều kiện và kiểm tra trạng thái/phiên bản khi cấp phiên; tránh ghi đè mật khẩu mới.
- [ ] Với sự cố hash bị lộ, đánh giá yêu cầu đổi hoặc đặt lại mật khẩu và thu hồi phiên.
- [ ] Giữ tương thích byte encoding/Unicode để verify legacy, nhưng dùng quy tắc và chính sách nhất quán cho mật khẩu mới.
- [ ] Có thời hạn loại bỏ code legacy, giám sát tỷ lệ tài khoản còn lại và quy trình xử lý tài khoản không hoạt động.
- [ ] Bảo vệ đăng nhập trực tuyến bằng TLS, rate limit, MFA và thông báo lỗi chung.
- [ ] Không lưu plaintext, không in mật khẩu/hash/token ra log, không tạo các công thức hashing tự chế.

## 16. Câu hỏi tự kiểm tra

1. **Vì sao SHA-256 không phù hợp lưu mật khẩu trực tiếp dù chống tìm tiền ảnh tốt?** Vì tốc độ tính quá nhanh khi attacker có tập ứng viên mật khẩu phổ biến và thử ngoại tuyến.
2. **Hai tài khoản dùng cùng mật khẩu và cùng công thức `SHA256(password)` có hash giống nhau không?** Có, nếu byte mật khẩu đầu vào giống nhau và không có salt.
3. **Thêm salt giúp gì, và còn thiếu gì?** Salt ngăn tái sử dụng bảng tính trước giữa các bản ghi; vẫn cần KDF có cost phù hợp.
4. **PBKDF2-HMAC-SHA-256 có giống `SHA256(password)` không?** Không. PBKDF2 là KDF với salt và nhiều vòng tính được thiết kế cho bí mật entropy thấp.
5. **Có thể đổi hàng triệu SHA-256 digest thành Argon2id(password) chỉ từ database không?** Không. Cần mật khẩu người dùng khi đăng nhập hợp lệ hoặc quy trình đặt lại.
6. **Vì sao phải dùng compare-and-swap khi nâng cấp hash?** Để ngăn request đang xử lý bằng mật khẩu cũ ghi đè một lần đổi mật khẩu đồng thời.
7. **Nếu đã bị lộ SHA-256 và mật khẩu thực đã bị attacker biết, chỉ rehash đủ chưa?** Chưa. Cần thay hoặc thu hồi mật khẩu, đánh giá và thu hồi các phiên có nguy cơ.
8. **SHA-256 còn có thể xuất hiện trong hệ thống password hashing đúng cách không?** Có, chẳng hạn bên trong PBKDF2-HMAC-SHA-256; không đồng nghĩa lưu trực tiếp digest nhanh.

**Ghi nhớ:** **SHA-256 không phải một password KDF.** Vấn đề của `SHA256(password)` là tốc độ kiểm tra quá nhanh so với đặc điểm dễ đoán của mật khẩu con người, nhất là khi hash bị lộ để dò ngoại tuyến. Hãy dùng **Argon2id, scrypt, bcrypt hoặc PBKDF2** đúng cách với salt và cost phù hợp; đối với dữ liệu cũ, **xác minh legacy có kiểm soát rồi nâng cấp hoặc buộc đặt lại mật khẩu**.
