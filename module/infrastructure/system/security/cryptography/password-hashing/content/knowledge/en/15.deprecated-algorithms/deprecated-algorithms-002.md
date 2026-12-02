# Lưu mật khẩu bằng SHA-1: vì sao lỗi thời và cách chuyển đổi an toàn

> **Chương:** Thuật toán lỗi thời
>
> **Học phần:** SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING — hiểu cách lưu và xác minh mật khẩu trước nguy cơ dò đoán ngoại tuyến, phân biệt password hashing với mã hóa, so sánh Argon2id, bcrypt, scrypt, PBKDF2; thực hành salt, chi phí tính toán, nâng cấp hash và bảo vệ luồng đăng nhập.
>
> **Mục tiêu:** Nhận diện những hệ thống còn lưu mật khẩu bằng SHA-1, giải thích chính xác vì sao phương án này không phù hợp, phân biệt vấn đề tốc độ hash với tấn công va chạm SHA-1, và thiết kế lộ trình thay thế bằng Argon2id mà không làm mất tài khoản hiện hữu.

## 1. SHA-1 là gì và vì sao từng được dùng để lưu mật khẩu?

**SHA-1 (Secure Hash Algorithm 1)** là hàm băm mật mã tạo ra kết quả dài 160 bit (20 byte) từ dữ liệu đầu vào có độ dài thay đổi. Kết quả thường được hiển thị dưới dạng 40 ký tự thập lục phân. SHA-1 được thiết kế để xử lý dữ liệu **nhanh và có tính xác định**: cùng đầu vào luôn cho cùng kết quả.

Trong các hệ thống cũ, lập trình viên có thể từng lưu mật khẩu theo một trong các cách:

~~~text
SHA1(password)
SHA1(salt || password)
SHA1(password || salt)
SHA1(SHA1(password))
SHA1(SHA1(...SHA1(password)...))  # Tự lặp nhiều vòng
~~~

Dấu **||** ở đây chỉ phép nối dữ liệu theo một thứ tự cụ thể. Các biểu thức là **mẫu triển khai cần nhận diện để sửa**, không phải hướng dẫn dùng cho tài khoản mới.

SHA-1 xuất hiện trong hệ thống cũ vì dễ gọi qua thư viện có sẵn, nhanh và tạo chuỗi cố định thuận tiện lưu vào database. Nhưng các ưu điểm đó **không đủ để làm password hashing an toàn**. Khi xác minh mật khẩu, ứng dụng cần một phép tính đủ tốn tài nguyên để hạn chế người tấn công thử hàng loạt mật khẩu dự đoán được.

**Kết luận thiết kế hiện nay:** Không tạo password hash mới bằng SHA-1 đơn thuần, dù có thêm salt, nối chuỗi bí mật hoặc tự băm lặp. Dùng thư viện password hashing chuyên dụng với thuật toán và thông số chi phí phù hợp; **Argon2id** thường là lựa chọn ưu tiên cho hệ thống mới nếu không có ràng buộc triển khai đặc biệt.

## 2. Vì sao SHA-1 không phù hợp với password hashing?

### 2.1. SHA-1 quá nhanh để chống dò đoán ngoại tuyến

Giả sử kẻ tấn công đánh cắp bảng tài khoản gồm tên đăng nhập và giá trị SHA-1 của mật khẩu. Họ có thể lấy một danh sách mật khẩu phổ biến, tính SHA-1 trên các ứng viên bằng phần cứng của mình rồi đối chiếu với database đã lấy. Đây là **offline password guessing**: quá trình thử đoán không đi qua API đăng nhập, vì vậy rate limiting của website không thể trực tiếp ngăn chặn.

SHA-1 được tối ưu để xử lý dữ liệu hiệu quả. Trên phần cứng hiện đại, các phép SHA-1 có thể được thực hiện với thông lượng rất cao so với password hashing chuyên dụng. Kẻ tấn công có thể thử nhiều mật khẩu thông dụng và những biến thể dự đoán được với chi phí tương đối thấp.

**Độ dài 160 bit của SHA-1 không có nghĩa mật khẩu có 160 bit entropy.** Nếu người dùng đặt mật khẩu yếu hoặc thông dụng, tập ứng viên cần thử vẫn nhỏ. Mật khẩu có thể bị đoán được dù biểu diễn hash trông dài và ngẫu nhiên.

### 2.2. Bản chất một chiều không đủ

Một hàm băm không được thiết kế để có thao tác giải mã ngược trực tiếp. Nhưng **không giải mã được hash** khác với **không đoán được mật khẩu**. Kẻ tấn công chỉ cần tạo hash của mật khẩu ứng viên rồi so với hash đã biết.

Password hashing an toàn không dựa vào việc giấu thuật toán. Thuật toán, salt và tham số cost thường nằm trong định dạng lưu trữ; khả năng chống dò đoán đến từ độ mạnh mật khẩu và **chi phí CPU/RAM cho từng phép thử**.

### 2.3. Không nhầm với các tấn công va chạm SHA-1

SHA-1 còn không đáp ứng các yêu cầu an toàn hiện đại về **chống va chạm**: các tấn công thực tế đã tạo được hai dữ liệu khác nhau có cùng digest SHA-1 trong những bối cảnh nhất định. Điều này đặc biệt quan trọng với chữ ký số, chứng thực tài liệu và các hệ thống dựa vào tính chống va chạm.

Tuy vậy, **vấn đề trực tiếp nhất khi lưu mật khẩu bằng SHA-1 là tốc độ dò đoán quá cao**, không phải kẻ tấn công cần tạo một va chạm SHA-1. Khi đoán mật khẩu, đối thủ thường tìm một ứng viên có hash đúng với giá trị của tài khoản mục tiêu, dựa trên mật khẩu con người hay chọn; việc đó khác với bài toán tìm *hai* thông điệp tùy ý va chạm.

| Khái niệm | Bài toán | Liên quan tới lưu mật khẩu SHA-1 |
| --- | --- | --- |
| **Collision** | Tìm hai đầu vào khác nhau có cùng hash. | Một lý do SHA-1 bị loại bỏ ở nhiều ứng dụng mật mã, nhưng không giải thích đầy đủ tấn công đoán mật khẩu. |
| **Preimage** | Cho một hash, tìm một đầu vào tạo ra hash đó. | Khả năng chống preimage của hash dài không cứu được mật khẩu có entropy thấp. |
| **Offline password guessing** | Thử các mật khẩu ứng viên từ danh sách/định dạng dự đoán được. | **Mối đe dọa cốt lõi**: mỗi phép SHA-1 quá rẻ để cản số lượng lớn lần thử. |

Không nên mô tả đơn giản rằng “SHA-1 có collision nên mọi password hash SHA-1 có thể giải ngược ngay”. Cách diễn đạt đó sai về cơ chế và dễ dẫn đến lựa chọn sửa chữa không phù hợp.

## 3. Thêm salt có khiến SHA-1 đủ an toàn không?

**Không.** Salt ngẫu nhiên, riêng cho từng bản ghi là thành phần cần thiết của thiết kế password hashing, nhưng salt không biến một hàm băm nhanh thành thuật toán password hashing có chi phí cao.

Nếu hệ thống lưu **SHA1(salt || password)** với salt riêng:

1. Hai tài khoản có cùng mật khẩu thường sẽ có hash khác nhau.
2. Bảng hash tính sẵn dùng chung không thể áp dụng trực tiếp cho mọi salt.
3. Đối thủ có bản sao database thường **đã có salt**, vì salt được lưu cùng hash. Họ vẫn có thể tính SHA-1 trên từng mật khẩu ứng viên kết hợp đúng salt.
4. Mỗi phép thử vẫn rất nhanh; một mật khẩu yếu có thể bị đoán chỉ sau số ít ứng viên.

| Thiết kế | Salt riêng | Chi phí tính toán có điều chỉnh | Mức phù hợp cho password storage |
| --- | --- | --- | --- |
| SHA1(password) | Không | Không | **Không chấp nhận cho thiết kế mới.** |
| SHA1(salt || password) | Có | Không | **Vẫn không phù hợp.** |
| SHA1 lặp thủ công nhiều vòng | Có thể | Tự chế, khó đánh giá | **Không nên triển khai.** |
| Argon2id(password, salt, m, t, p) | Có | CPU và RAM | **Ưu tiên khi thư viện và môi trường hỗ trợ.** |
| scrypt(password, salt, N, r, p) | Có | CPU và RAM | Lựa chọn memory-hard có giá trị khi phù hợp. |
| bcrypt(password, cost) | Salt tích hợp | CPU, theo cost | Có thể tiếp tục dùng cho hệ thống hiện hữu; lưu ý giới hạn đầu vào ở nhiều triển khai. |
| PBKDF2-HMAC(password, salt, iterations) | Có | Số vòng PRF | Phù hợp một số yêu cầu tương thích/tuân thủ, cần tham số mạnh và PRF phù hợp. |

**Pepper** cũng không làm cho SHA-1 trở thành lựa chọn mặc định an toàn. Pepper là một bí mật bổ sung nằm ngoài cơ sở dữ liệu, có thể giúp khi chỉ bảng hash bị lộ; nhưng nếu pepper bị lộ hoặc hệ thống xử lý không đúng, hash SHA-1 vẫn quá nhanh. Pepper **không thay thế** salt và một thuật toán password hashing có cost.

## 4. Phân biệt SHA-1 trực tiếp với PBKDF2-HMAC-SHA1

Tên SHA-1 có thể xuất hiện trong một thuật toán dẫn xuất khóa khác. Cần phân biệt **SHA-1 trực tiếp trên mật khẩu** với **PBKDF2-HMAC-SHA1**:

- **SHA1(password)** là một phép hash nhanh và không có work factor; không dùng làm password hash.
- **PBKDF2-HMAC-SHA1** dùng HMAC-SHA1 làm hàm giả ngẫu nhiên bên trong PBKDF2, có salt và số vòng lặp. Đây **không phải** cùng cơ chế với SHA1(password).
- PBKDF2 có thể tăng công việc CPU theo số vòng lặp nhưng thường không memory-hard như Argon2id/scrypt. Khi thiết kế mới và không có yêu cầu tương thích đặc biệt, ưu tiên PRF hiện đại như **HMAC-SHA256** trong PBKDF2 với số vòng lặp theo hướng dẫn hiện hành.
- Việc SHA-1 không còn phù hợp cho các ứng dụng cần chống va chạm không có nghĩa mọi cấu trúc **HMAC-SHA1** lập tức có cùng kiểu phá vỡ như SHA-1 độc lập; cần đánh giá đúng cấu trúc và mục đích sử dụng. Tuy vậy, các hồ sơ triển khai mới thường ưu tiên thuật toán và cấu hình cập nhật hơn.

Nếu trong database có bản ghi khai báo **pbkdf2_sha1**, đừng định tuyến nó qua hàm xác minh SHA-1 trực tiếp hoặc cho rằng digest dài 20 byte nghĩa là SHA1(password). Bộ xác minh phải đọc đúng **thuật toán, salt, iterations, PRF, encoding và định dạng lưu trữ** của bản ghi thực tế.

## 5. Nhận diện mật khẩu SHA-1 trong hệ thống cũ

Một đợt kiểm tra hệ thống nên bắt đầu từ **quy trình tạo và xác minh hash**, metadata và lịch sử triển khai, không chỉ tìm chuỗi dài 40 ký tự trong database.

| Dấu hiệu | Có thể gợi ý điều gì? | Vì sao chưa đủ để kết luận? |
| --- | --- | --- |
| Trường hash chứa 40 ký tự hex | Có thể là SHA-1 digest biểu diễn hex. | Có nhiều giá trị khác cũng dài 40 ký tự; có thể là token, ID hoặc một định dạng tự chế. |
| Tên cột là password_sha1 | Cho biết ý định của một phiên bản schema. | Dữ liệu có thể đã thay thuật toán ở những lần migration trước. |
| Mã cũ gọi SHA1(password) | Gợi ý đường lưu trữ mật khẩu không an toàn. | Cần biết có salt, pepper hoặc tiền xử lý ở các tầng khác hay không. |
| SHA1(salt + password) | Có salt, vẫn dùng thuật toán quá nhanh. | Cần xác định byte order, encoding và cách biểu diễn salt để verify đúng. |
| Một số tài khoản có nhiều dạng hash | Có nhiều thế hệ thuật toán. | Cần lưu/đối chiếu scheme riêng thay vì thử tùy ý các thuật toán. |

Những chi tiết bắt buộc xác minh trước khi viết migration:

1. **Hàm thực tế:** SHA-1 một lần, nhiều lần, HMAC, hay PBKDF2-HMAC-SHA1?
2. **Salt:** không có, cùng một salt hay salt riêng? Salt lưu dạng byte, hex, Base64 hay text? Nối trước hay sau mật khẩu?
3. **Mã hóa đầu vào:** UTF-8, UTF-16, encoding cũ, chữ hoa/thường, chuẩn hóa Unicode hoặc cắt khoảng trắng?
4. **Cách lưu digest:** hex chữ thường/chữ hoa, Base64, byte nhị phân; có cắt ngắn hoặc ghép phiên bản?
5. **Pepper hoặc khóa bí mật:** có được dùng hay không, đang lưu ở secret manager nào, có còn khả năng truy cập không?
6. **Tính toàn vẹn dữ liệu:** tài khoản nào có hash lỗi, thiếu salt hoặc chưa biết nguồn tạo?

Sai một byte trong đầu vào hoặc thứ tự nối salt có thể khiến người dùng bị từ chối đăng nhập dù mật khẩu họ nhập là đúng theo hệ thống cũ. Vì vậy không nên “đoán” scheme từ độ dài digest hoặc thử một danh sách biến thể SHA-1 đến khi khớp.

## 6. Thực hành kiểm tra một bản ghi SHA-1 legacy

Mã minh họa dưới đây dành **riêng cho xác minh một định dạng cũ đã được xác nhận**: SHA1(salt_bytes || UTF8(password)), trong đó salt lưu dạng hex và digest lưu 40 ký tự hex. Nó **không** dùng SHA-1 để tạo tài khoản mới. Hệ thống sản xuất chỉ nên dùng trình xác minh legacy trong thời gian chuyển đổi có kiểm soát.

~~~python
import hashlib
import hmac
import re


class InvalidLegacyHash(Exception):
    """Dữ liệu hash/salt cũ không có định dạng đã được phê duyệt."""


def verify_legacy_sha1(
    candidate_password: str,
    salt_hex: str,
    digest_hex: str,
) -> bool:
    """
    CHỈ dùng để xác minh bản ghi legacy đã kiểm chứng:
    SHA1(salt_bytes || password_utf8), digest lưu dạng hex.
    """
    if re.fullmatch(r"[0-9a-fA-F]{40}", digest_hex) is None:
        raise InvalidLegacyHash("Legacy digest format invalid")

    if re.fullmatch(r"(?:[0-9a-fA-F]{2})+", salt_hex) is None:
        raise InvalidLegacyHash("Legacy salt format invalid")

    salt = bytes.fromhex(salt_hex)
    expected_digest = bytes.fromhex(digest_hex)
    candidate_digest = hashlib.sha1(
        salt + candidate_password.encode("utf-8")
    ).digest()

    # Tránh so sánh digest bằng toán tử == thông thường.
    return hmac.compare_digest(candidate_digest, expected_digest)
~~~

**Giới hạn của ví dụ:**

- Hàm chỉ tương thích với **một** quy tắc legacy đã xác nhận. Nếu hệ thống cũ lưu SHA1(password) không có salt, nối salt ở cuối, dùng một encoding khác hoặc tiền xử lý password, phải thiết kế verifier **đúng quy tắc có thật**.
- Mã không sinh hash SHA-1 mới và không chứng minh SHA-1 an toàn. Nó chỉ giúp một người dùng có bản ghi cũ chứng minh mật khẩu để sau đó được nâng cấp.
- Hàm mã hóa password bằng UTF-8 vì giả định legacy nói rõ như vậy; không tự động chuyển lowercase, trim khoảng trắng hay gộp ký tự Unicode trong những hệ thống chưa có quy tắc chuẩn hóa nhất quán.
- **hmac.compare_digest** hỗ trợ so sánh digest mà không dựa vào so khớp ký tự dừng sớm, nhưng không giải quyết account enumeration, rate limiting hoặc tấn công đoán ngoại tuyến.
- Mã production cần xử lý thêm kích thước input, các kiểu dữ liệu sai, giới hạn tác vụ hash đồng thời, lỗi truy xuất secret và logging không tiết lộ password/hash. Nếu bản ghi thiếu salt hoặc định dạng không được hỗ trợ, **không** tự tạo salt mới để xác minh.

Một bài kiểm thử phù hợp có thể dùng các **test vector từ chính thuật toán lưu trữ cũ**, được tạo với mật khẩu giả lập. Tránh kiểm thử bằng mật khẩu thật hoặc chép dump hash sản xuất vào repository, báo cáo và log.

## 7. Chuyển từ SHA-1 sang Argon2id theo luồng đăng nhập

**Không thể chuyển tất cả SHA-1 hash thành Argon2id hash đúng nghĩa chỉ bằng một lệnh cập nhật database**, vì mật khẩu gốc không được lưu. Quy trình thông dụng là verify theo thuật toán cũ rồi rehash từ **mật khẩu người dùng vừa nhập**.

~~~mermaid
flowchart TD
    A["Người dùng đăng nhập qua TLS"] --> B["Rate limiting và giới hạn tài nguyên"]
    B --> C["Tải user, password_scheme, hash, salt legacy"]
    C --> D{"Scheme của bản ghi?"}
    D -- "legacy_sha1" --> E["Verify đúng quy tắc SHA-1 legacy"]
    D -- "argon2id" --> F["Verify bằng Argon2id theo salt/cost đã lưu"]
    D -- "không rõ/hỏng" --> X["Không cấp phiên; hướng dẫn reset mật khẩu"]
    E --> G{"Mật khẩu đúng?"}
    F --> G
    G -- "Không" --> H["Lỗi xác thực chung"]
    G -- "Có" --> I["Kiểm tra MFA và chính sách tài khoản"]
    I --> J{"Scheme/cost cần nâng cấp?"}
    J -- "Có" --> K["Argon2id hash mật khẩu vừa nhập với salt mới"]
    K --> L["Cập nhật bằng compare-and-swap"]
    L --> M["Xử lý cập nhật đồng thời trước khi tạo phiên"]
    J -- "Không" --> N["Thiết lập session an toàn"]
    M --> N
~~~

Các bước triển khai:

1. **Tạo schema chứa metadata:** phân biệt rõ **legacy_sha1** và **argon2id**, lưu phiên bản bản ghi nếu cần. Đối với legacy có salt riêng, tiếp tục giữ salt cho đến khi nâng cấp xong.
2. **Phát hành khả năng đọc cả hai scheme:** mọi instance xác thực phải có thể verify Argon2id **trước khi** bất kỳ instance nào ghi hash mới bằng Argon2id.
3. **Chuyển đường ghi mới sang Argon2id:** đăng ký, đổi và đặt lại mật khẩu đều tạo hash chuyên dụng với salt mới, cost hiện hành; tuyệt đối không tạo thêm SHA-1 password hash.
4. **Khi đăng nhập:** dùng đúng verifier của scheme đã lưu. Chỉ sau khi xác minh thành công và đáp ứng các bước xác thực bắt buộc, hash lại **mật khẩu vừa nhập** bằng Argon2id.
5. **Cập nhật có điều kiện:** so sánh scheme/hash/phiên bản cũ để không ghi đè một lần đổi hoặc reset mật khẩu vừa xảy ra đồng thời.
6. **Theo dõi số bản ghi legacy**, lỗi verify, nhu cầu reset, hiệu năng và áp dụng thời hạn ngừng hỗ trợ SHA-1.

### Ví dụ tạo hash Argon2id mới

Ví dụ dùng thư viện Python **argon2-cffi**:

~~~bash
pip install argon2-cffi
~~~

~~~python
from argon2 import PasswordHasher, Type

# Tham số minh họa, phải đối chiếu hướng dẫn bảo mật và benchmark thực tế.
argon2 = PasswordHasher(
    time_cost=3,
    memory_cost=65536,  # 64 MiB, đơn vị KiB
    parallelism=1,
    salt_len=16,
    hash_len=32,
    type=Type.ID,
)


def hash_password_for_new_record(password: str) -> str:
    # Thư viện tự tạo salt ngẫu nhiên mới cho từng lần hash.
    return argon2.hash(password)


def upgrade_after_verified_legacy(password: str) -> tuple[str, str]:
    # Chỉ gọi SAU KHI verify legacy và các kiểm tra bắt buộc thành công.
    return "argon2id", hash_password_for_new_record(password)
~~~

**Không** lưu mật khẩu gốc trong database hoặc log để phục vụ migration. Hash mới chứa metadata thuật toán, salt và tham số chi phí theo định dạng PHC. Thư viện Argon2id cần được dùng thông qua API **verify**, thay vì tự tính hash với salt mới rồi so hai chuỗi hash.

Khi di chuyển sang Argon2id, nên benchmark **m, t, p** theo tải thực. Với **m = 64 MiB**, 40 phép verify đồng thời có thể dùng khoảng **2,5 GiB vùng nhớ hashing**, chưa tính overhead; phải giới hạn concurrency, kích thước đầu vào và rate limit.

### Ghi dữ liệu nguyên tử

Giả sử bản ghi legacy có cột **password_scheme**, **password_hash**, **password_salt** và **password_version**. Pseudocode SQL cho bước nâng cấp:

~~~sql
UPDATE users
SET password_scheme = 'argon2id',
    password_hash = :new_argon2id_phc,
    password_salt = NULL,
    password_version = password_version + 1
WHERE id = :user_id
  AND password_scheme = 'legacy_sha1'
  AND password_hash = :old_sha1_digest
  AND password_salt = :old_legacy_salt
  AND password_version = :old_version;
~~~

Nếu cập nhật ảnh hưởng **0 dòng**, có thể một yêu cầu khác đã đổi/reset mật khẩu hoặc đã nâng cấp bản ghi. Không retry bằng lệnh ghi đè không điều kiện; tải lại trạng thái và xác minh lại khi chính sách yêu cầu, không cấp phiên dựa trên thông tin xác thực đã bị thay thế.

Trong thực tế, hệ thống cần bảo đảm cách xử lý **MFA** và phiên đăng nhập trước/sau rehash được nhất quán. Đường rehash phải có quyền ghi giới hạn và metric tổng hợp, không log mật khẩu, hash cũ, hash mới hoặc pepper.

## 8. Khi nào cần buộc đặt lại mật khẩu thay vì chờ đăng nhập?

Rehash khi đăng nhập là lộ trình hữu ích với những tài khoản hoạt động thường xuyên, nhưng không chuyển được các tài khoản **không đăng nhập trong thời gian dài**. Hơn nữa, vì SHA-1 quá nhanh, tiếp tục giữ các hash cũ có thể tạo rủi ro đáng kể nếu dữ liệu bị lộ.

| Tình huống | Hướng xử lý hợp lý |
| --- | --- |
| Hệ thống legacy SHA-1 vẫn hoạt động, chưa có bằng chứng lộ dữ liệu | Hỗ trợ verify legacy trong **thời hạn xác định**, rehash khi đăng nhập, thông báo kế hoạch reset cho tài khoản chưa chuyển. |
| SHA-1 không salt hoặc salt cố định dùng chung | Đánh giá mức rủi ro cao hơn; ưu tiên chuyển sớm, có thể yêu cầu reset theo chính sách. |
| Hash SHA-1 bị lộ hoặc nghi đã bị đánh cắp | Kích hoạt quy trình ứng phó sự cố: đánh giá phạm vi, cân nhắc buộc đổi mật khẩu, thu hồi phiên và theo dõi đăng nhập bất thường. |
| Không còn verifier legacy đáng tin hoặc mất pepper/định dạng | Không đoán quy tắc và không bỏ qua kiểm tra; **khôi phục danh tính rồi reset**. |
| Tài khoản chưa quay lại khi kết thúc thời hạn migration | Không tiếp tục phụ thuộc SHA-1 vô hạn; chuyển sang luồng reset khi người dùng quay lại. |

**Điểm giới hạn:** Việc rehash thành Argon2id ở server mới không làm biến mất những bản sao SHA-1 hash đã bị kẻ khác đánh cắp trước đó. Nếu một mật khẩu cũ đã bị đoán, nó có thể tiếp tục gây nguy hiểm ở nơi khác khi người dùng dùng lại mật khẩu. Phản ứng sự cố và hướng dẫn người dùng thay mật khẩu là nhiệm vụ riêng của migration.

Quy trình đặt lại mật khẩu phải dùng **token ngẫu nhiên, thời hạn ngắn và sử dụng một lần**, bảo vệ khỏi lộ trong log/URL ngoài ý muốn, kiểm tra danh tính đúng quy trình. Mật khẩu mới được hash trực tiếp bằng Argon2id với salt mới; không gửi mật khẩu gốc qua email hoặc cho nhân viên hỗ trợ tra cứu.

## 9. Những lỗi thường gặp khi sửa hệ thống SHA-1

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| “SHA-1 có 160 bit nên mật khẩu đã an toàn.” | Đánh đồng độ dài digest với entropy mật khẩu. | Đánh giá khả năng dò đoán của mật khẩu yếu và chi phí mỗi phép thử. |
| “Thêm salt là đủ, tiếp tục SHA-1.” | SHA-1 vẫn rất nhanh sau khi đối thủ có salt. | Dùng Argon2id hoặc thuật toán password hashing chuyên dụng. |
| “Thêm thật nhiều vòng SHA-1 tự viết.” | Chi phí và tính an toàn khó chuẩn hóa/kiểm toán. | Dùng KDF có thiết kế được phân tích, salt và work factor phù hợp. |
| “SHA-1 đã có collision nên có thể giải ngược mọi mật khẩu.” | Sai cơ chế, dẫn tới giải thích và đối sách thiếu chính xác. | Phân biệt collision với password guessing. |
| “Cứ thấy digest dài 40 hex thì gọi SHA-1 verifier.” | Có thể chọn sai scheme hoặc xử lý dữ liệu không phải mật khẩu. | Xác định scheme từ metadata/nguồn dữ liệu đáng tin. |
| “Đổi hàm tạo hash mới sang Argon2id rồi xóa verifier cũ ngay.” | Người dùng còn hash SHA-1 không thể đăng nhập. | Phát hành khả năng đọc cả hai định dạng trước khi chuyển ghi và đặt mốc gỡ legacy. |
| “Chạy batch Argon2id(hash_SHA1) sẽ chuyển toàn bộ tài khoản.” | Không tạo được hash Argon2id của mật khẩu gốc, thay đổi ngữ nghĩa verify. | Rehash **từ mật khẩu vừa được xác minh** hoặc dùng quy trình reset. |
| “Đăng ký giữ mật khẩu nguyên vẹn, đăng nhập trim để hợp legacy.” | Một số chuỗi được đối chiếu không nhất quán hoặc bị sửa bí mật. | Duy trì đúng quy tắc cũ cho verify; thiết kế chuyển đổi minh bạch, không âm thầm đoán input. |
| “Đổi toàn bộ instance về bản chỉ biết SHA-1 nếu rollback.” | Không verify được những tài khoản đã chuyển sang Argon2id. | Rollback phải **tiếp tục đọc được Argon2id**. |
| “Rate limit ngăn được attacker đã đánh cắp bảng SHA-1.” | Dò đoán offline không cần gửi yêu cầu đến server. | Kết hợp thuật toán hash mạnh, salt, mật khẩu khó đoán và phản ứng sự cố. |

## 10. Kịch bản triển khai và kiểm thử

Một ứng dụng cũ lưu **SHA1(salt || password)** cho 50.000 tài khoản. Nhóm muốn chuyển sang Argon2id mà không yêu cầu mọi người đổi mật khẩu cùng lúc.

**Lộ trình khả thi:**

1. Kiểm kê định dạng SHA-1 và salt trong dữ liệu thật; xác định byte encoding/chuẩn hóa, so sánh được với **test vector giả lập** của hệ thống cũ.
2. Thêm metadata **password_scheme**, triển khai verifier SHA-1 legacy có phạm vi hẹp và verifier Argon2id, cùng cơ chế cập nhật có điều kiện.
3. Thử đăng nhập SHA-1 đúng/sai, Unicode, khoảng trắng, salt thiếu hoặc hash lỗi; không cho các trường hợp lỗi trở thành bypass.
4. Benchmark Argon2id trên hạ tầng đích, giới hạn tài nguyên xác minh; bật **ghi mới chỉ bằng Argon2id**.
5. Rehash khi hoàn tất xác thực bằng mật khẩu hợp lệ; theo dõi số tài khoản còn SHA-1 qua chỉ số tổng hợp không chứa hash.
6. Lập thời hạn kết thúc verifier legacy; đưa tài khoản chưa chuyển vào luồng reset, rồi loại bỏ mã SHA-1 dành cho password storage.

### Ma trận kiểm thử tối thiểu

| Trường hợp | Kết quả mong đợi |
| --- | --- |
| Tài khoản SHA-1 legacy, mật khẩu đúng | Verify đúng quy tắc cũ, tạo hash Argon2id với salt mới, cập nhật CAS rồi hoàn tất đăng nhập. |
| Tài khoản SHA-1 legacy, mật khẩu sai | Thất bại; không đổi hash, không rehash. |
| Tài khoản Argon2id, mật khẩu đúng | Verify Argon2id; chỉ nâng cost khi chính sách yêu cầu. |
| Tài khoản Argon2id, mật khẩu sai | Lỗi chung; không tiết lộ tài khoản, không thay đổi dữ liệu. |
| SHA-1 hash lỗi/thiếu salt/bản ghi không rõ scheme | Fail closed, cảnh báo nội bộ, hướng dẫn reset thích hợp. |
| Hai yêu cầu đăng nhập/đổi mật khẩu đồng thời | CAS ngăn ghi đè, trạng thái phiên được xác minh nhất quán. |
| Client nhập mật khẩu có khoảng trắng hoặc Unicode | Legacy verify theo chính sách gốc đã kiểm chứng; hash mới có quy tắc đầu vào rõ ràng. |
| Tài khoản không tồn tại | Phản hồi chung và biện pháp hạn chế account enumeration qua thời gian/response. |
| Endpoint bị nhiều yêu cầu hash đồng thời | Rate limit, giới hạn concurrency và RAM giữ dịch vụ trong ngân sách. |
| Rollback sau khi đã tạo hash Argon2id | Bản rollback vẫn đọc được Argon2id, không ép trở lại SHA-1. |

### Checklist chốt bài

- **Không** dùng SHA-1 trực tiếp, salted SHA-1 hoặc các vòng SHA-1 tự chế cho password hash mới.
- Hiểu **SHA-1 collision** là vấn đề mật mã riêng; với password storage, trọng tâm là **offline guessing nhanh**.
- Xác minh SHA-1 legacy đúng định dạng thật và giới hạn phạm vi; không phỏng đoán thuật toán từ độ dài digest.
- Dùng Argon2id với salt ngẫu nhiên riêng, cost được benchmark; cân nhắc scrypt, bcrypt, PBKDF2 theo ràng buộc phù hợp.
- Phát hành verifier Argon2id tới mọi instance trước khi bắt đầu ghi mới; hỗ trợ migration có thời hạn.
- Chỉ rehash từ **mật khẩu đã được xác minh**, cập nhật dữ liệu bằng điều kiện so khớp và xử lý tài khoản lâu không đăng nhập.
- Duy trì TLS, rate limiting, chống account enumeration, MFA nếu phù hợp, bảo vệ phiên và giám sát tài nguyên.
- Có phương án phản ứng sự cố nếu SHA-1 hash cũ đã bị lộ; bảo vệ người dùng kể cả sau migration.

**Ghi nhớ:** SHA-1 là hàm hash nhanh, không phải cơ chế lưu mật khẩu phù hợp. Salt giúp ngăn tái sử dụng kết quả tính trước nhưng không làm SHA-1 chậm. Chuyển đổi an toàn đòi hỏi xác minh đúng bản ghi legacy, tạo Argon2id hash mới từ mật khẩu vừa nhập hợp lệ, và xử lý những tài khoản không thể chuyển bằng quy trình đặt lại mật khẩu.

**Tài liệu tham khảo:** [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html), [NIST SP 800-63B](https://pages.nist.gov/800-63-4/sp800-63b.html), [RFC 3174 — US Secure Hash Algorithm 1 (SHA1)](https://www.rfc-editor.org/rfc/rfc3174), [RFC 9106 — Argon2 Memory-Hard Function](https://www.rfc-editor.org/rfc/rfc9106) và [argon2-cffi API](https://argon2-cffi.readthedocs.io/en/stable/api.html). Khi triển khai, đối chiếu khuyến nghị và phiên bản thư viện hiện hành với chính sách vận hành của tổ chức.
