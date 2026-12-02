# Salt và Argon2: tạo, lưu và xác minh password hash

## 1. Vai trò của salt trong Argon2

**Argon2** là họ hàm dẫn xuất khóa từ mật khẩu được thiết kế để tăng chi phí của việc thử đoán mật khẩu. Trong hệ thống đăng nhập, biến thể **Argon2id** thường được ưu tiên vì kết hợp những đặc điểm của Argon2i và Argon2d. Mỗi lần tạo một password hash, Argon2 nhận **salt** làm đầu vào bên cạnh mật khẩu và các tham số thuật toán.

**Salt** là chuỗi byte ngẫu nhiên, được tạo mới cho **mỗi lần băm mật khẩu**, lưu cùng bản hash và dùng lại đúng giá trị đó khi xác minh. Salt không phải bí mật. Hai người dùng chọn cùng một mật khẩu vẫn có thể tạo ra hai Argon2id hash khác nhau vì salt độc lập.

Bài **“Salt và Argon2”** thuộc chương **Argon2** của module **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING**. Mục tiêu chung là lưu và xác minh mật khẩu an toàn trước dò đoán ngoại tuyến, phân biệt password hashing với mã hóa thông thường, so sánh Argon2id, bcrypt, scrypt, PBKDF2; thực hành dùng salt, chỉnh chi phí tính toán, nâng cấp hash và bảo vệ luồng đăng nhập. Bài này đi sâu vào cách **Argon2 thực sự tiếp nhận, lưu và sử dụng salt**.

Sau bài học, bạn có thể:

- Giải thích vì sao Argon2id cần salt ngẫu nhiên riêng thay vì salt cố định, username hoặc thời gian.
- Đọc chuỗi hash Argon2id dạng PHC để nhận biết vị trí của salt và tham số `m`, `t`, `p`.
- Sử dụng API `hash` và `verify` để thư viện quản lý salt đúng cách.
- Biết thời điểm giữ nguyên salt khi xác minh và thời điểm sinh salt mới khi tạo hash thay thế.
- Nhận diện giới hạn của salt: nó giảm khả năng dùng lại phép tính, nhưng không bù cho mật khẩu yếu hay tham số Argon2id quá thấp.

## 2. Vì sao Argon2id cần salt riêng cho mỗi bản hash?

Một hàm băm có tính xác định: cùng đầu vào, thuật toán và tham số sẽ cho cùng đầu ra. Nếu mọi tài khoản đều được băm với cùng một salt, những người dùng có cùng mật khẩu vẫn có thể có hash giống nhau, và đối thủ có thể tận dụng cùng phép tính để kiểm tra nhiều tài khoản.

Argon2id dùng salt để phân biệt các phép băm:

```text
Người dùng A:
  mật khẩu = "demo-password"   salt = random_salt_A
  hash_A   = Argon2id(mật khẩu, random_salt_A, m, t, p)

Người dùng B:
  mật khẩu = "demo-password"   salt = random_salt_B
  hash_B   = Argon2id(mật khẩu, random_salt_B, m, t, p)

Với salt_A khác salt_B, hash_A và hash_B thông thường khác nhau.
```

Các chuỗi chỉ phục vụ minh họa, không phải mật khẩu để sử dụng thực tế. Salt làm giảm lợi thế của *precomputation* (tính trước bảng kết quả) và khiến đối thủ phải thực hiện phép Argon2id tương ứng cho salt của từng bản ghi. Khi bảng xác thực bị đánh cắp, đối thủ thường đã biết cả salt lẫn hash. Họ vẫn có thể thử một mật khẩu ứng viên bằng cách chạy lại Argon2id với salt công khai ấy.

| Tình huống | Salt cố định hoặc dùng chung | Salt ngẫu nhiên riêng |
| --- | --- | --- |
| Hai tài khoản cùng mật khẩu | Có thể có cùng hash nếu các tham số cũng giống nhau. | Thường cho hash khác nhau. |
| Một ứng viên được thử trên nhiều tài khoản | Có thể tận dụng phép tính KDF chung với cùng salt và tham số. | Phải tính riêng theo salt của bản ghi mục tiêu. |
| Bảng kết quả tính sẵn cho salt đã biết | Có thể có giá trị với các tài khoản cùng salt. | Không áp dụng trực tiếp cho salt ngẫu nhiên khác. |
| Một mật khẩu yếu như `123456` | Có thể bị đoán rất sớm. | **Vẫn có thể bị đoán rất sớm**; Argon2id chỉ tăng chi phí từng phép thử. |

**Salt không cộng thêm entropy bí mật cho mật khẩu** khi đối thủ đã lấy được bản hash. Sức chống dò đoán còn phụ thuộc độ khó đoán của mật khẩu và chi phí của phép Argon2id.

## 3. Salt là một đầu vào của chính thuật toán Argon2

Argon2 không yêu cầu ứng dụng tự tạo chuỗi `salt || password` rồi đưa qua SHA-256. Salt là một **đầu vào được định nghĩa trong thuật toán**; triển khai Argon2 tiếp nhận salt, mật khẩu và cấu hình, sau đó xử lý chúng theo thiết kế của Argon2.

Ở mức khái niệm:

```text
                  +-----------------+
Mật khẩu -------->|                 |
Salt ngẫu nhiên ->|    Argon2id     |----> Tag / derived hash
m, t, p --------->|                 |
                  +-----------------+
```

Theo thiết kế Argon2, các dữ liệu như mật khẩu, salt, tham số, phiên bản và những đầu vào tùy chọn được đưa vào bước khởi tạo trước khi tính toán trên bộ nhớ. Argon2 còn định nghĩa các đầu vào tùy chọn cho bí mật bổ sung và dữ liệu liên kết, nhưng **không phải API cấp cao nào cũng hỗ trợ chúng**. Không tự giả định có thể truyền pepper bằng cách nối thêm chuỗi tùy ý vào salt.

Ba tham số chi phí thường được thấy:

| Ký hiệu | Vai trò | Ví dụ minh họa |
| --- | --- | --- |
| `m` | Tổng ngân sách bộ nhớ làm việc của phép Argon2, thường tính bằng KiB. | `65536` KiB = 64 MiB. |
| `t` | Số lượt xử lý, còn gọi time cost. | `3` lượt. |
| `p` | Mức song song (số làn). | `1` làn. |
| `salt` | Dữ liệu ngẫu nhiên riêng cho lần băm. | 16 byte ngẫu nhiên. |

Giá trị salt không phải work factor: thay salt từ chuỗi ngẫu nhiên này sang chuỗi khác **không làm tăng trực tiếp** lượng CPU hoặc RAM của một phép Argon2id cùng tham số. Ngược lại, tăng `m` hoặc `t` có thể khiến mỗi phép thử đắt hơn, nhưng cũng tiêu tốn thêm tài nguyên máy chủ đăng nhập.

### Argon2i, Argon2d và Argon2id

- **Argon2d** có các truy cập bộ nhớ phụ thuộc dữ liệu, phù hợp một số mô hình chống tấn công bằng phần cứng nhưng cần xem xét nguy cơ kênh kề khi dùng với dữ liệu bí mật.
- **Argon2i** có mẫu truy cập bộ nhớ độc lập dữ liệu, chú trọng giảm một số kiểu rò rỉ qua kênh kề.
- **Argon2id** kết hợp hai đặc điểm và thường là lựa chọn cho password hashing trong ứng dụng đăng nhập.

Cả ba biến thể đều có cơ chế sử dụng salt. Việc thêm salt không tự chuyển Argon2d thành Argon2id; phải chọn đúng biến thể và thư viện khi triển khai.

## 4. Tạo salt: nguồn ngẫu nhiên và độ dài

Salt phải được tạo bằng **bộ sinh số ngẫu nhiên mật mã** (*cryptographically secure pseudorandom number generator*, CSPRNG). Khi dùng `argon2-cffi`, thư viện có thể tự tạo salt mỗi lần `PasswordHasher.hash` được gọi; cách này giảm nguy cơ vô tình dùng lại một salt do ứng dụng quản lý.

RFC 9106 cho phép salt có độ dài tối thiểu **8 byte**; trong thiết kế password hashing mới, dùng **16 byte (128 bit) ngẫu nhiên** là một lựa chọn thực tế phổ biến và tạo xác suất va chạm rất nhỏ. Luôn tuân theo yêu cầu và giới hạn của thư viện đang sử dụng.

Nếu cần minh họa cách tạo byte ngẫu nhiên ở tầng ứng dụng:

```python
import secrets

salt = secrets.token_bytes(16)
assert len(salt) == 16
```

Với API cấp cao đã tự sinh salt, **không cần tự tạo salt như đoạn mã trên**. Chỉ dùng chức năng sinh salt thủ công khi API hoặc định dạng tích hợp thực sự yêu cầu.

Những cách **không phù hợp** để tạo salt:

- Đặt salt là hằng số trong mã nguồn hoặc một biến cấu hình chung cho tất cả tài khoản.
- Dùng email, username, user ID hay ngày sinh làm salt; đó là dữ liệu có thể đoán, thay đổi hoặc bị trùng.
- Dùng timestamp, bộ đếm tuần tự hoặc `random.random()` thay CSPRNG.
- Tạo một salt lúc khởi động dịch vụ rồi tái sử dụng cho mọi lượt đăng ký.
- Sao chép salt của bản hash cũ khi tạo một bản hash mới chỉ để tiết kiệm công việc.

### Salt có cần bí mật hay không?

**Không.** Salt có thể nằm ngay trong chuỗi hash lưu ở cơ sở dữ liệu. Giá trị bí mật cần giữ là **mật khẩu gốc**, không phải salt. Một **pepper** có thể được dùng như lớp bí mật bổ sung theo thiết kế riêng, nhưng phải được quản lý tách khỏi cơ sở dữ liệu hash và không thay thế được salt.

Không vì salt công khai mà cho phép toàn bộ bảng xác thực bị truy cập tùy ý: lộ hash và salt vẫn mở đường cho dò đoán ngoại tuyến, nhất là khi người dùng chọn mật khẩu phổ biến hoặc hệ thống dùng cost thấp.

### Xác suất hai salt độc lập bị trùng

Nếu sinh độc lập `q` salt, mỗi salt gồm `b` bit ngẫu nhiên đồng đều, xác suất có ít nhất một cặp salt trùng nhau khi xác suất còn nhỏ có thể ước lượng:

\[
P(\text{trùng salt}) \approx \frac{q(q-1)}{2^{b+1}}.
\]

Với một tỷ lần tạo salt 128 bit độc lập, xác suất ước tính khoảng `1,47 × 10^-21`. Đây là phép tính theo mô hình nguồn ngẫu nhiên lý tưởng, **không phải bảo đảm CSPRNG thực tế không thể gặp lỗi**. Việc quan trọng hơn là dùng nguồn ngẫu nhiên mật mã đúng cách và tránh tái sử dụng salt có chủ đích.

## 5. Salt nằm ở đâu trong chuỗi hash Argon2id?

Nhiều thư viện lưu Argon2id hash dưới dạng **PHC string** tự mô tả, gồm tên thuật toán, phiên bản, các tham số chi phí, salt và kết quả băm:

```text
$argon2id$v=19$m=65536,t=3,p=1$<salt_encoded>$<hash_encoded>
```

| Trường | Ý nghĩa |
| --- | --- |
| `argon2id` | Biến thể Argon2 đã dùng. |
| `v=19` | Phiên bản Argon2 tương ứng với phiên bản `0x13`. |
| `m=65536,t=3,p=1` | Tham số chi phí dùng khi tạo hash. |
| `<salt_encoded>` | Salt dưới dạng văn bản đã mã hóa, thường theo kiểu Base64 không đệm của định dạng PHC. |
| `<hash_encoded>` | Giá trị đầu ra dẫn xuất được mã hóa; không chứa mật khẩu gốc có thể giải mã. |

Đoạn trong `<...>` chỉ là ký hiệu giữ chỗ, không phải chuỗi hash dùng được. Một salt 16 byte khi mã hóa dạng Base64 không có dấu `=` thường chiếm **22 ký tự**. Độ dài chuỗi salt sau mã hóa không phải độ dài byte salt gốc.

Đặc biệt cần phân biệt:

- **Salt 16 byte**: dữ liệu ngẫu nhiên tham gia phép tính Argon2id.
- **Tag/hash 32 byte**: độ dài kết quả dẫn xuất được cấu hình, không phải độ dài salt.
- **`m=65536` KiB**: ngân sách bộ nhớ làm việc trong lúc tính hash, không phải kích thước lưu trữ của chuỗi hash trong DB.

Với thư viện cấp cao, hãy lưu **nguyên chuỗi PHC** do API tạo ra, tránh cắt hoặc tự tạo các đoạn không đúng định dạng. Khi cần phân tích log hoặc thống kê, có thể đọc metadata thuật toán/chi phí; không cần đưa salt và hash đầy đủ vào log.

## 6. Thực hành với `argon2-cffi`: thư viện tự quản lý salt

Ví dụ dưới đây dùng thư viện `argon2-cffi` và Argon2id. Các giá trị `m=64 MiB`, `t=3`, `p=1` chỉ để **minh họa**, cần được benchmark trên hệ thống thật trước khi vận hành.

```python
from argon2 import PasswordHasher, exceptions
from argon2.low_level import Type

hasher = PasswordHasher(
    type=Type.ID,
    time_cost=3,
    memory_cost=64 * 1024,  # KiB: 64 MiB
    parallelism=1,
    hash_len=32,             # Độ dài derived hash
    salt_len=16,             # Độ dài salt, thư viện tự tạo
)


def create_password_hash(password: str) -> str:
    return hasher.hash(password)


def verify_password(password: str, stored_hash: str) -> bool:
    try:
        return hasher.verify(stored_hash, password)
    except (exceptions.VerificationError, exceptions.InvalidHashError):
        return False


demo_password = "example-only-not-for-use"
first_hash = create_password_hash(demo_password)
second_hash = create_password_hash(demo_password)

# Mỗi lần gọi hash() sinh salt riêng, nên chuỗi hash thông thường khác nhau.
assert first_hash != second_hash
assert verify_password(demo_password, first_hash)
assert verify_password(demo_password, second_hash)
assert not verify_password("incorrect-demo", first_hash)
```

Ở ví dụ này:

1. `create_password_hash` không truyền salt thủ công; `PasswordHasher.hash` tạo một salt ngẫu nhiên mới.
2. `stored_hash` chứa salt cùng thuật toán và tham số đã dùng khi tạo.
3. `verify` đọc salt và tham số từ `stored_hash`, sau đó kiểm tra mật khẩu vừa nhập.
4. Hai hash của cùng một mật khẩu **thường khác nhau** do salt mới; `verify` vẫn nhận diện đúng mật khẩu của từng bản ghi.

Chỉ dùng mật khẩu thử trong môi trường học tập. Trong ứng dụng thật, đừng ghi mật khẩu, pepper, token đăng nhập hoặc bản hash đầy đủ vào log, tracing, analytics hay thông báo lỗi.

### Vì sao không hash lại với salt mới rồi so sánh chuỗi?

Ví dụ sai thường gặp:

```python
# SAI: gọi hash() sinh salt mới, nên chuỗi này thường khác stored_hash.
wrong_result = (hasher.hash(password_from_login) == stored_hash)
```

Ngay cả khi người dùng nhập đúng mật khẩu, salt mới làm chuỗi hash khác nhau. Cách đúng là:

```python
# ĐÚNG: verify() đọc và sử dụng salt của stored_hash đã lưu.
password_is_correct = hasher.verify(stored_hash, password_from_login)
```

Trong ứng dụng thật, gọi `verify` bên trong phần xử lý lỗi tương ứng như ví dụ trước, vì mật khẩu sai hoặc hash lỗi có thể khiến thư viện ném exception.

Không cần tự bóc Base64 salt rồi tự gọi `hash` với salt thủ công để kiểm tra: API `verify` đã thực hiện thao tác đó theo cấu trúc hợp lệ và cơ chế xác minh của thư viện.

## 7. Thực hành ở mức thấp: khi nào cần truyền salt trực tiếp?

Một số tích hợp chuyên dụng có thể cần API Argon2 mức thấp, ví dụ làm việc với định dạng dữ liệu hiện hữu hoặc giao thức dẫn xuất khóa được thiết kế riêng. API này cho phép truyền salt byte trực tiếp, nhưng phải tự chịu trách nhiệm về việc tạo, lưu, khớp tham số và xử lý dữ liệu.

Ví dụ giáo dục với `argon2.low_level.hash_secret_raw`:

```python
import secrets
from argon2.low_level import Type, hash_secret_raw

password = b"example-only-not-for-use"
salt = secrets.token_bytes(16)

derived = hash_secret_raw(
    secret=password,
    salt=salt,
    time_cost=3,
    memory_cost=64 * 1024,
    parallelism=1,
    hash_len=32,
    type=Type.ID,
)

# Lưu salt, tham số, biến thể, phiên bản và derived cùng một record.
# derived chỉ là bytes; API này không tự tạo chuỗi PHC chứa salt.
```

Nếu hệ thống tự lưu các trường riêng và sau này xác minh, phải dẫn xuất lại từ **salt cũ**, đúng `m/t/p`, phiên bản và cùng cách mã hóa mật khẩu, rồi so sánh với hàm so sánh an toàn như `hmac.compare_digest`. Tự xây dựng định dạng record làm tăng rủi ro mất metadata, nhập nhằng phiên bản hoặc vô tình lộ dữ liệu; với dịch vụ đăng nhập thông thường, **ưu tiên `PasswordHasher.hash` và `PasswordHasher.verify`**.

Đầu vào `secret` ở API mức thấp chỉ là tên tham số chứa dữ liệu mật khẩu để dẫn xuất; không tự đồng nhất nó với **pepper** hoặc khóa bí mật tùy chọn được mô tả trong đặc tả Argon2.

## 8. Vòng đời salt với Argon2id

Salt gắn với **một phiên bản của password hash**, không phải một tài khoản vĩnh viễn. Vì vậy mỗi lần thực sự tạo hash thay thế thì nên sinh salt mới.

| Sự kiện | Salt sử dụng | Giải thích |
| --- | --- | --- |
| Tạo tài khoản | **Salt ngẫu nhiên mới** | Tạo hash đầu tiên cho mật khẩu đã chọn. |
| Đăng nhập và xác minh | **Salt cũ nằm trong hash đã lưu** | Phải dùng lại đúng salt và tham số để kiểm tra. |
| Đổi mật khẩu | **Salt ngẫu nhiên mới** | Tạo hash cho mật khẩu mới, không tái sử dụng salt cũ. |
| Đặt lại mật khẩu sau khôi phục | **Salt ngẫu nhiên mới** | Không dùng lại bản hash/salt của mật khẩu đã bị thay thế. |
| Nâng memory/time cost của Argon2id | Verify bằng salt cũ; tạo hash mới bằng **salt mới** | Có thể rehash khi biết mật khẩu vừa được xác minh. |
| Di chuyển từ bcrypt/PBKDF2/scrypt | Verify theo thuật toán cũ; tạo Argon2id hash với **salt mới** | Không chuyển trực tiếp từ hash cũ thành hash mới nếu không biết mật khẩu gốc. |
| Khôi phục bản sao lưu hash | **Giữ nguyên salt tương ứng với hash** | Đổi riêng salt sẽ làm phép xác minh không còn khớp. |

Sơ đồ triển khai:

```mermaid
flowchart TD
    A["Nhận mật khẩu đăng nhập qua TLS"] --> B["Đọc hash Argon2id đã lưu"]
    B --> C["verify dùng salt và tham số cũ từ hash"]
    C --> D{"Mật khẩu đúng?"}
    D -- "Không" --> E["Trả lỗi chung, giới hạn thử và ghi sự kiện"]
    D -- "Có" --> F{"Cần nâng cấp thuật toán hoặc tham số?"}
    F -- "Không" --> I["Kiểm tra trạng thái tài khoản và MFA"]
    F -- "Có" --> G["hash tạo salt mới và dùng tham số hiện hành"]
    G --> H["Cập nhật có điều kiện theo hash cũ"]
    H --> I
    I --> J["Chỉ tạo phiên khi hoàn tất mọi điều kiện"]
```

Khi hash đã cũ, có thể dựa vào `check_needs_rehash` của thư viện để nhận biết. Việc tạo hash mới cần có mật khẩu người dùng **vừa nhập và đã được xác minh đúng**; không thể tạo Argon2id hash tương đương của mật khẩu ban đầu chỉ từ một hash cũ.

```python
from argon2 import PasswordHasher, exceptions
from argon2.low_level import Type

current_hasher = PasswordHasher(
    type=Type.ID,
    time_cost=3,
    memory_cost=64 * 1024,
    parallelism=1,
    hash_len=32,
    salt_len=16,
)


def verify_and_prepare_rehash(password: str, old_hash: str):
    try:
        current_hasher.verify(old_hash, password)
    except (exceptions.VerificationError, exceptions.InvalidHashError):
        return False, None

    if current_hasher.check_needs_rehash(old_hash):
        return True, current_hasher.hash(password)  # Salt mới
    return True, None
```

Ở tầng lưu trữ, tránh ghi đè một hash vừa được thay đổi bởi yêu cầu khác. Có thể dùng cập nhật có điều kiện:

```sql
UPDATE user_accounts
SET password_hash = :new_hash
WHERE user_id = :user_id
  AND password_hash = :old_hash;
```

Nếu truy vấn cập nhật 0 dòng thì bản ghi có thể đã thay đổi; không tự ép ghi `new_hash` đè lên mật khẩu mới của người dùng. Việc xác minh mật khẩu thành công cũng **chưa đủ** để cấp phiên nếu tài khoản yêu cầu MFA hoặc các bước kiểm tra rủi ro bổ sung.

## 9. Salt, work factor và pepper: ba lớp khác nhau

| Thành phần | Có cần bí mật? | Điều gì được giải quyết? | Điều gì không được giải quyết? |
| --- | --- | --- | --- |
| **Salt ngẫu nhiên riêng** | Không. | Hạn chế hash giống nhau và tính toán dùng lại giữa nhiều bản ghi. | Không ngăn thử đoán một mật khẩu yếu khi đã lộ salt và hash. |
| **Memory/time cost của Argon2id** | Không. | Tăng lượng CPU/RAM và chi phí mỗi lần thử mật khẩu. | Không làm một mật khẩu rất phổ biến trở nên khó đoán. |
| **Pepper được bảo vệ riêng** | Có. | Có thể tăng trở ngại khi chỉ cơ sở dữ liệu hash bị lộ, pepper còn bí mật. | Không thay thế salt hoặc password KDF; mất pepper gây vấn đề khôi phục/xoay vòng. |
| **Mật khẩu dài, duy nhất** | Có. | Giảm xác suất trúng trong các lượt thử đầu và giảm rủi ro tái sử dụng. | Vẫn cần hash an toàn nếu dữ liệu bị lộ. |

Không tự gọi pepper là salt “bí mật”, không lưu pepper ngay cạnh bảng hash. Một số thiết kế dùng HMAC có khóa theo quy trình được thẩm định để bổ sung bí mật, hoặc dùng tính năng của thư viện hỗ trợ đầu vào bí mật; cách triển khai cụ thể phải được đánh giá về bảo mật và xoay vòng khóa. API cấp cao `PasswordHasher` trong ví dụ không tự cung cấp một cơ chế pepper đầy đủ.

## 10. Sai lầm thường gặp

| Lỗi hoặc hiểu lầm | Hệ quả | Cách xử lý |
| --- | --- | --- |
| Dùng cùng salt cho toàn bộ tài khoản Argon2id | Dễ nhận ra cùng mật khẩu và tận dụng phép thử giữa các bản ghi có cùng tham số. | Để thư viện sinh salt riêng ở từng lần `hash`. |
| Sinh salt từ `username` hoặc `time()` | Giá trị dễ dự đoán, có thể bị trùng hoặc thay đổi. | Dùng CSPRNG; không dùng định danh làm nguồn salt. |
| Hash lại mật khẩu đăng nhập rồi so hai chuỗi PHC | Salt mới làm hai chuỗi thường khác nhau dù mật khẩu đúng. | Dùng `verify(stored_hash, password)`. |
| Cho rằng salt không được lưu trong database | Mất salt làm không thể xác minh hash một cách bình thường. | Lưu salt cùng hash theo PHC string hoặc record đầy đủ. |
| Lưu salt mà bỏ `m,t,p` và phiên bản | Khó xác minh hash từ nhiều thế hệ tham số. | Giữ nguyên chuỗi PHC hoặc metadata có phiên bản. |
| Tăng salt từ 16 lên 32 byte để “làm Argon2 mạnh gấp đôi” | Độ dài salt không tương đương work factor hay entropy của mật khẩu. | Ưu tiên salt đủ ngẫu nhiên, chọn cost theo benchmark và mô hình đe dọa. |
| Dùng Argon2id với salt tốt nhưng mật khẩu `123456` | Mật khẩu vẫn có thể bị đoán ngay ở phép thử đầu tiên. | Kiểm tra mật khẩu yếu/đã lộ, hỗ trợ trình quản lý và MFA. |
| Chuyển đổi hash cũ sang Argon2id bằng cách lấy hash cũ làm mật khẩu đầu vào | Thay đổi ngữ nghĩa xác minh; không tạo được hash của mật khẩu gốc. | Verify với thuật toán cũ rồi rehash mật khẩu thật khi đăng nhập thành công. |
| Tin rằng tăng memory cost không ảnh hưởng hệ thống | Nhiều phép verify đồng thời có thể gây cạn RAM/CPU hoặc DoS. | Benchmark, giới hạn đồng thời, rate limit và giám sát tài nguyên. |

## 11. Bài tập tình huống

**Tình huống A — Hai hash khác nhau dù cùng mật khẩu.** Bạn gọi `PasswordHasher.hash("example-only")` hai lần và nhận được hai chuỗi PHC khác nhau.

*Giải thích:* Thư viện sinh hai salt độc lập. Đây là hành vi mong đợi, không phải lỗi. Dùng `verify` cho từng hash để xác minh cùng mật khẩu.

**Tình huống B — Đăng nhập luôn thất bại sau refactor.** Code mới sinh salt ngẫu nhiên ở endpoint rồi gọi lại `hash` để so với chuỗi lưu.

*Giải thích:* Chạy Argon2 với salt mới sẽ tạo hash mới. Phải truyền chuỗi hash **đã lưu** vào `verify`, để thư viện lấy đúng salt và cost của bản ghi.

**Tình huống C — Muốn nâng `m` từ 32 MiB lên 64 MiB.** Nhiều tài khoản cũ còn có PHC string chứa `m=32768`.

*Giải thích:* Khi đăng nhập, verifier cần chấp nhận cấu hình cũ được cho phép, xác minh bằng salt cũ, sau đó tạo hash mới với `m=65536` và salt mới. Cần benchmark tác động RAM khi có nhiều yêu cầu và dùng cập nhật có điều kiện.

**Tình huống D — Database xác thực bị lộ.** Từng bản ghi có salt riêng và Argon2id cost phù hợp; một số người dùng lại chọn mật khẩu rất phổ biến.

*Giải thích:* Salt buộc đối thủ tính theo từng bản ghi, còn Argon2id làm phép thử đắt hơn. Nhưng mật khẩu dễ đoán vẫn có thể bị tìm thấy sớm. Tổ chức cần đánh giá phạm vi rò rỉ, quy trình thay mật khẩu, thu hồi phiên, thông báo và MFA theo rủi ro.

### Checklist triển khai

- [ ] Dùng Argon2id từ thư viện password hashing được bảo trì, không tự ghép salt vào hàm hash thông thường.
- [ ] Salt riêng được tạo bằng CSPRNG cho **từng lần tạo password hash**, thường dùng 16 byte.
- [ ] Lưu nguyên chuỗi PHC hoặc đủ thuật toán/phiên bản/`m,t,p`/salt/hash.
- [ ] Verify bằng hash cũ để dùng lại đúng salt đã lưu; không hash với salt mới rồi so chuỗi.
- [ ] Khi đổi, khôi phục hoặc nâng cấp mật khẩu, tạo hash mới với **salt mới**.
- [ ] Không nhầm độ dài salt, độ dài hash và memory cost; tham số chi phí phải được benchmark.
- [ ] Cập nhật hash có điều kiện để tránh ghi đè thao tác đổi mật khẩu đồng thời.
- [ ] Giới hạn KDF đồng thời, rate limit và kiểm soát lỗi đăng nhập; không log password/hash đầy đủ.
- [ ] Duy trì khả năng verify hash cũ được phép trong giai đoạn chuyển đổi; chỉ cấp phiên sau khi đạt đầy đủ MFA/chính sách.
- [ ] Có kế hoạch ứng phó nếu bản hash và salt bị lộ, vì salt công khai không ngăn offline guessing.

## 12. Ghi nhớ

Với **Argon2id**, salt là đầu vào **ngẫu nhiên, công khai và riêng cho từng bản hash**. Thư viện có thể tự tạo và mã hóa salt ngay trong chuỗi hash PHC. Khi tạo hash mới, cần salt mới; khi đăng nhập, phải dùng lại salt đã lưu thông qua API `verify`. Việc thay đổi cost hoặc thuật toán cần xác minh hash cũ trước rồi mới rehash mật khẩu gốc bằng salt mới.

Salt bảo vệ khỏi nhiều hình thức dùng chung phép thử giữa các tài khoản; **memory/time cost** tăng chi phí từng phép thử; mật khẩu dài, duy nhất, MFA và biện pháp bảo vệ luồng đăng nhập xử lý các rủi ro còn lại. Các lớp này cùng góp phần giảm thiểu thiệt hại khi cơ sở dữ liệu xác thực bị lộ.

### Tài liệu tham khảo

- RFC 9106, [Argon2 Memory-Hard Function for Password Hashing and Proof-of-Work Applications](https://www.rfc-editor.org/rfc/rfc9106) — định nghĩa các đầu vào Argon2, yêu cầu salt và tham số `m,t,p`.
- OWASP, [Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html) — khuyến nghị salt, Argon2id, pepper và nâng cấp hash.
- [argon2-cffi documentation](https://argon2-cffi.readthedocs.io/) — API `PasswordHasher`, `verify` và `check_needs_rehash`.
- NIST, [SP 800-63B: Digital Identity Guidelines](https://pages.nist.gov/800-63-4/sp800-63b.html) — các nguyên tắc lưu trữ và xác minh mật khẩu.
