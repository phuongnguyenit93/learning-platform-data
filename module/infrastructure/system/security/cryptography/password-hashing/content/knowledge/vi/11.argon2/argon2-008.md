# Migration sang Argon2: chuyển đổi hệ thống lưu mật khẩu an toàn

> **Chương:** Argon2
>
> **Phạm vi học phần:** SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING — lưu và xác minh mật khẩu an toàn trước dò đoán ngoại tuyến; phân biệt password hashing với mã hóa; so sánh Argon2id, bcrypt, scrypt, PBKDF2; sử dụng salt, điều chỉnh chi phí, nâng cấp hash và bảo vệ đăng nhập.
>
> **Mục tiêu bài học:** Thiết kế và triển khai quy trình chuyển password hash hiện hữu sang **Argon2id** mà vẫn xác minh được mật khẩu cũ trong thời gian chuyển tiếp, không cần biết hay lưu mật khẩu gốc, không vô tình làm mất quyền truy cập tài khoản.

## 1. Migration sang Argon2 là gì?

Một hệ thống xác thực có thể đã lưu mật khẩu bằng bcrypt, scrypt, PBKDF2 hoặc thuật toán cũ như SHA-256. Khi yêu cầu an toàn thay đổi, nhóm phát triển muốn dùng **Argon2id**, biến thể Argon2 thường được ưu tiên cho password hashing nhờ đặc tính *memory-hard*: mỗi lần thử đoán mật khẩu cần một lượng bộ nhớ đáng kể cùng chi phí tính toán.

**Migration sang Argon2id** gồm hai việc khác nhau:

1. **Mọi mật khẩu mới** (đăng ký, đổi, đặt lại mật khẩu) được hash bằng Argon2id với salt ngẫu nhiên riêng và các tham số chi phí hiện hành.
2. **Các hash đã lưu** được chuyển đổi dần bằng cách xác minh mật khẩu người dùng nhập theo thuật toán cũ, sau đó tạo hash Argon2id **từ chính mật khẩu vừa xác minh**.

Việc này không giống đổi tên trường hay thay chuỗi tiền tố của hash. Password hashing là phép biến đổi một chiều, **không thể khôi phục mật khẩu gốc từ hash cũ**. Chẳng hạn:

~~~text
Hash cũ  = bcrypt(password, salt_cu, cost_cu)
Hash mới = Argon2id(password, salt_moi, m, t, p)

Không thể tính đúng Hash mới chỉ từ Hash cũ.
~~~

Nếu không có mật khẩu gốc do người dùng nhập lại, ứng dụng thường không thể chuyển bản ghi sang Argon2id theo đúng nghĩa. Băm tiếp hash cũ bằng Argon2id tạo một cơ chế *hash lồng*, có ngữ nghĩa xác minh và mô hình rủi ro khác; không được xem đó là thay thế trực tiếp cho Argon2id(password) và không nên sử dụng như giải pháp migration mặc định.

### Vì sao cần chuyển?

| Tình huống hiện tại | Rủi ro hoặc giới hạn | Hướng xử lý |
| --- | --- | --- |
| SHA-256/MD5 mật khẩu (kể cả tự ghép salt) | Hàm hash chung tính rất nhanh; kẻ có bảng hash dễ thử số lượng lớn ứng viên ngoại tuyến. | Ưu tiên lộ trình chuyển khẩn trương, có thể buộc đặt lại mật khẩu theo mức độ rủi ro. |
| bcrypt | Được dùng rộng rãi nhưng không memory-hard như Argon2id; nhiều phiên bản chỉ xử lý 72 byte đầu vào. | Duy trì verifier cũ có thời hạn, giải quyết rõ quy tắc 72 byte, rồi rehash khi người dùng đăng nhập. |
| PBKDF2-HMAC | Có thể phù hợp yêu cầu tuân thủ nhưng chủ yếu tiêu thụ CPU; không memory-hard theo cách của Argon2id. | Xem xét yêu cầu FIPS/certification trước khi chuyển; giữ metadata PRF, salt và số vòng khi xác minh hash cũ. |
| scrypt | Đã có tính memory-hard, nhưng cách điều chỉnh tham số và hỗ trợ thư viện khác Argon2id. | Chuyển nếu có lý do vận hành/chính sách rõ; duy trì định dạng verifier cũ trong thời gian cần thiết. |
| Argon2id với m/t/p quá thấp | Chưa đạt chính sách hiện tại dù đúng thuật toán. | **Nâng tham số** bằng rehash sau xác minh thành công; không cần đổi thuật toán. |

Migration không xóa được mật khẩu đã bị lộ. Nếu trước đó bảng hash đã bị đánh cắp, đối thủ vẫn có thể giữ và tấn công bản sao cũ. Tùy sự cố, người dùng có thể cần đổi mật khẩu, phiên đăng nhập cần thu hồi và hệ thống cần tăng cường các lớp phòng vệ.

## 2. Kiểm kê và phân loại dữ liệu trước khi chuyển

Không thể viết một verifier cũ chung cho mọi hệ thống. Trước khi thay đổi mã, phải lập bản đồ **thuật toán, định dạng và hành vi thực tế** của các bản ghi hiện hữu.

Các câu hỏi cần trả lời:

- Bản ghi đang dùng bcrypt, PBKDF2, scrypt, Argon2i/Argon2id hay một định dạng tự chế? Có nhiều đời hệ thống cùng ghi dữ liệu không?
- Hash có chứa đầy đủ salt, thuật toán, số vòng/cost và phiên bản hay không? Nếu lưu ở nhiều cột, tên và kiểu dữ liệu ra sao?
- Mật khẩu đã từng bị thay đổi trước khi hash chưa: trim khoảng trắng, lowercase, chuẩn hóa Unicode, mã hóa UTF-8/UTF-16, cắt byte hoặc pre-hash?
- Hệ thống có **pepper** hay bí mật ngoài DB không? Bản ghi nào phụ thuộc phiên bản khóa nào, verifier cũ có còn sử dụng được không?
- Có giới hạn độ dài (đặc biệt bcrypt 72 byte), độ dài đầu vào phi lý hoặc hash lỗi không?
- Bao nhiêu tài khoản còn hoạt động, rất lâu không đăng nhập, bị khóa, chưa xác minh email, hoặc đã yêu cầu reset mật khẩu?
- Có tiêu chuẩn tuân thủ bắt buộc, ví dụ sử dụng bộ mật mã đã được xác nhận FIPS, làm ảnh hưởng lựa chọn Argon2id không?

Nếu hệ thống đã có cột **password_scheme**, hãy lưu/đối chiếu một giá trị định danh rõ ràng cho từng bản ghi. Nếu chưa có, có thể cần **backfill metadata từ định dạng hash đã được xác minh** trước khi bật dual verifier; không được suy đoán tùy tiện chỉ từ độ dài chuỗi hoặc dữ liệu tên tài khoản.

Ví dụ dữ liệu mong đợi:

~~~text
user_id | password_scheme | password_hash
------- | --------------- | -------------------------------
1001    | bcrypt          | $2b$... (salt + cost + hash)
1002    | pbkdf2_sha256   | định dạng cũ có salt + iterations
1003    | argon2id        | $argon2id$v=19$m=...,t=...,p=...$...
~~~

Đây là **mô hình minh họa**, không phải các chuỗi hash hoàn chỉnh. Các tiền tố có thể giúp định tuyến trong những định dạng chuẩn đã được chấp nhận; **không** tin vào một tiền tố bất kỳ do client gửi hay tự chọn. Thuật toán và dữ liệu xác minh phải đến từ bản ghi lưu trữ tin cậy được kiểm soát quyền ghi.

### Phân loại để chọn đường migration

| Nhóm tài khoản | Có thể verify bằng hệ thống cũ? | Phương án |
| --- | --- | --- |
| Hash chuẩn, có salt/tham số và verifier còn hoạt động | Có | Rehash sang Argon2id khi đăng nhập thành công. |
| Hash Argon2id đúng định dạng nhưng cost thấp | Có | Verify theo tham số lưu trong hash, sau đó nâng m/t/p. |
| Hash cũ thiếu salt, hash quá nhanh hoặc có bằng chứng bị lộ | Có thể | Đánh giá mức khẩn cấp; có thể yêu cầu reset thay vì chờ đăng nhập thông thường. |
| Hash không xác định thuật toán, dữ liệu bị hỏng, pepper cũ không còn | Không đáng tin cậy | Dùng quy trình khôi phục danh tính và đặt lại mật khẩu. |
| Tài khoản không quay lại trong thời hạn migration | Không có mật khẩu vừa nhập | Hạn chế/khóa cơ chế cũ theo chính sách và yêu cầu reset khi quay lại. |

Không cố gắng “sửa” hash thiếu dữ liệu bằng cách đoán salt hoặc ép thuật toán khác xác minh.

## 3. Chọn định dạng Argon2id đích

**Argon2** có các biến thể Argon2d, Argon2i và **Argon2id**. Với password hashing trong ứng dụng web, Argon2id thường là lựa chọn phù hợp nhờ cân bằng giữa chống dò đoán trên phần cứng song song và giảm một số rủi ro kênh kề. Hãy dùng thư viện có API cấp cao để tạo/verify hash, tránh tự hiện thực Argon2.

Ví dụ định dạng PHC:

~~~text
$argon2id$v=19$m=65536,t=3,p=1$<salt-encoded>$<hash-encoded>
~~~

| Trường | Ý nghĩa | Nguyên tắc |
| --- | --- | --- |
| **v** | Phiên bản định dạng/thuật toán. | Giữ trong hash để thư viện biết cách verify. |
| **m** | Dung lượng bộ nhớ của một phép hash (KiB trong API ví dụ). | Chọn theo khả năng RAM và mức bảo vệ mong muốn. |
| **t** | Số lượt xử lý trên vùng nhớ. | **Không phải số giây**; đo độ trễ thực tế. |
| **p** | Số lane/mức song song. | Cân nhắc với CPU và số phép verify đồng thời. |
| **salt** | Giá trị ngẫu nhiên riêng cho mỗi lần tạo hash. | Để thư viện tự sinh bằng CSPRNG; không dùng chung giữa các tài khoản. |
| **hash** | Kết quả tạo từ mật khẩu và các tham số. | Chỉ lưu hash, không lưu mật khẩu bản rõ. |

Một cấu hình **minh họa để benchmark**, không phải mặc định phù hợp mọi hệ thống:

~~~text
Argon2id: m = 65536 KiB (64 MiB), t = 3, p = 1, salt = 16 byte
~~~

Nên đối chiếu mức tối thiểu hiện hành từ OWASP và hồ sơ tham số trong RFC 9106, rồi đánh giá tài nguyên thực tế. Cần tính cả **concurrency**: 30 phép hash ở m = 64 MiB có thể cần khoảng 1,875 GiB bộ nhớ hashing, chưa tính overhead. Mức t cao tăng thời gian giữ tài nguyên; tăng chi phí quá mạnh có thể biến API đăng nhập thành điểm từ chối dịch vụ.

Không nên tự nối salt với mật khẩu rồi chạy SHA-256 thay cho Argon2id. Hash thông thường như SHA-256 là phép băm nhanh, khác **password hashing có chi phí cao**; mã hóa đối xứng như AES là phép biến đổi có thể giải mã bằng khóa, cũng không thay thế cơ chế xác minh mật khẩu một chiều.

## 4. Chiến lược chuyển đổi: ghi mới trước, đọc cả cũ lẫn mới

Một migration có kiểm soát thường sử dụng **dual verifier** trong khoảng thời gian hữu hạn: bộ xác minh đọc được cả hash cũ và Argon2id, còn mọi thao tác **ghi hash mới** dùng Argon2id.

~~~mermaid
flowchart TD
    A["Nhận yêu cầu đăng nhập qua TLS"] --> B["Áp dụng rate limit và kiểm soát tài nguyên"]
    B --> C["Tìm tài khoản, lấy scheme + hash đã lưu"]
    C --> D{"Scheme đã lưu?"}
    D -- "argon2id" --> E["Verify bằng Argon2id với salt/cost đã lưu"]
    D -- "bcrypt hoặc PBKDF2/scrypt cũ" --> F["Verify bằng thuật toán và quy tắc cũ"]
    D -- "Không hỗ trợ hoặc dữ liệu hỏng" --> G["Không cấp phiên; khôi phục/đặt lại mật khẩu"]
    E --> H{"Mật khẩu đúng?"}
    F --> H
    H -- "Không" --> I["Báo lỗi đăng nhập chung"]
    H -- "Có" --> J["Hoàn tất MFA và các kiểm tra bắt buộc"]
    J --> K{"Scheme/cost đã đạt chính sách mới?"}
    K -- "Chưa" --> L["Hash mật khẩu vừa nhập bằng Argon2id + salt mới"]
    L --> M["Cập nhật hash bằng compare-and-swap"]
    K -- "Rồi" --> N["Hoàn tất phiên đăng nhập an toàn"]
    M --> O{"Bản ghi có thay đổi đồng thời?"}
    O -- "Không" --> N
    O -- "Có" --> P["Kiểm tra lại trạng thái; từ chối nếu không còn hợp lệ"]
~~~

Các trạng thái cần phân biệt:

1. **Tài khoản mới:** Argon2id ngay từ đầu, không tạo thêm hash bằng thuật toán cũ.
2. **Tài khoản bcrypt/PBKDF2/scrypt:** verify bằng đúng thuật toán, salt, cost và quy tắc xử lý đầu vào tương ứng với hash đã lưu. Chỉ khi mật khẩu đúng mới tạo Argon2id hash mới.
3. **Tài khoản Argon2id nhưng chi phí thấp:** verify bằng tham số trong hash cũ, sau đó dùng kiểm tra cần rehash để nâng chi phí.
4. **Tài khoản không tồn tại/sai mật khẩu:** trả cùng kiểu thông báo thất bại; xử lý chống account enumeration và credential stuffing.
5. **Thiếu thuật toán/secret bắt buộc:** dừng xác thực bản ghi đó một cách có kiểm soát; không bỏ qua kiểm tra cũ để “cứu” đăng nhập.

Một số hệ thống chọn thực hiện rehash **sau khi toàn bộ MFA/chính sách đăng nhập thành công** để tránh ghi vào cơ sở dữ liệu cho yêu cầu chưa hoàn tất xác thực. Khi đó, mật khẩu chỉ được giữ tạm thời trong bộ nhớ trong phạm vi request để phục vụ rehash; tuyệt đối không đưa vào hàng đợi, log hoặc storage lâu dài. Nếu rehash ngay sau bước xác minh mật khẩu nhưng trước MFA, cần có lý do và giới hạn tác động rõ ràng.

## 5. Thực hành Python: từ bcrypt sang Argon2id

Giả sử hệ thống cũ dùng bcrypt và hiện lưu hai trường **password_scheme** và **password_hash**. Mục tiêu là xác minh bcrypt khi cần, nhưng **mọi hash mới** đều tạo bằng Argon2id. Ví dụ này không tự chạy thao tác database hay cấp session; phần cập nhật nguyên tử sẽ được mô tả riêng.

Cài thư viện:

~~~bash
pip install argon2-cffi bcrypt
~~~

~~~python
from dataclasses import dataclass

import bcrypt
from argon2 import PasswordHasher, Type
from argon2.exceptions import (
    InvalidHashError,
    VerificationError,
    VerifyMismatchError,
)


@dataclass(frozen=True)
class StoredPassword:
    scheme: str
    encoded_hash: str


class PasswordRecordError(Exception):
    """Hash không hợp lệ hoặc thuật toán không hỗ trợ."""


class PasswordResetRequired(Exception):
    """Không thể xác minh một cách tương thích và an toàn."""


argon = PasswordHasher(
    time_cost=3,
    memory_cost=65536,  # KiB = 64 MiB
    parallelism=1,
    salt_len=16,
    hash_len=32,
    type=Type.ID,
)


def hash_new_password(raw_password: str) -> StoredPassword:
    # Thư viện sinh salt mới cho từng lần hash.
    return StoredPassword("argon2id", argon.hash(raw_password))


def verify_and_prepare_upgrade(
    raw_password: str,
    stored: StoredPassword,
) -> tuple[bool, StoredPassword | None]:
    """Kết quả: (mật khẩu khớp, bản ghi mới nếu cần nâng cấp)."""

    if stored.scheme == "argon2id":
        if not stored.encoded_hash.startswith("$argon2id$"):
            raise PasswordRecordError("Argon2id record has invalid format")
        try:
            argon.verify(stored.encoded_hash, raw_password)
        except VerifyMismatchError:
            return False, None
        except (InvalidHashError, VerificationError) as exc:
            raise PasswordRecordError("Invalid Argon2id hash") from exc

        if argon.check_needs_rehash(stored.encoded_hash):
            return True, hash_new_password(raw_password)
        return True, None

    if stored.scheme == "bcrypt":
        encoded_input = raw_password.encode("utf-8")

        # Nhiều hệ thống bcrypt cũ đã cắt ngầm input sau 72 byte.
        # Không được tự cắt trong migration khi chưa biết quy tắc gốc.
        if len(encoded_input) > 72:
            raise PasswordResetRequired("Legacy bcrypt input exceeds 72 bytes")

        try:
            matched = bcrypt.checkpw(
                encoded_input,
                stored.encoded_hash.encode("ascii"),
            )
        except (ValueError, UnicodeEncodeError) as exc:
            raise PasswordRecordError("Invalid legacy bcrypt hash") from exc

        if not matched:
            return False, None
        return True, hash_new_password(raw_password)

    raise PasswordRecordError("Unknown password scheme")
~~~

Điểm cần kiểm tra trong ví dụ:

- Với bản ghi **Argon2id**, thư viện xác minh theo salt/m/t/p được lưu trong chuỗi hash. Phương thức **check_needs_rehash** so sánh với cấu hình hiện tại để quyết định có cần nâng cấp.
- Với bản ghi **bcrypt**, thư viện xác minh hash cũ; nếu đúng, mật khẩu vừa nhập được hash **trực tiếp** bằng Argon2id với salt mới. Hash bcrypt cũ không được dùng làm mật khẩu đầu vào cho Argon2id.
- Chỉ hai scheme đã được thiết kế rõ mới được chấp nhận. Nếu hệ thống có PBKDF2 hoặc scrypt, triển khai verifier riêng theo định dạng **có thật**, kèm thử nghiệm tương thích; không viết nhánh “đoán thuật toán” một cách tùy tiện.
- Lỗi hash hỏng hoặc thiếu thuật toán khác với sai mật khẩu về mặt vận hành: cần cảnh báo nội bộ và quy trình đặt lại mật khẩu, nhưng phản hồi bên ngoài không được tiết lộ trạng thái tài khoản.
- **Giới hạn bcrypt 72 byte:** các phiên bản/thư viện cũ có thể đã âm thầm cắt byte. Một ứng dụng không biết chính xác quy tắc cũ không được tùy tiện cắt mật khẩu hiện tại rồi chuyển hash theo giả định. Ví dụ chọn luồng reset cho đầu vào vượt 72 byte; nếu có dữ liệu và kiểm thử chứng minh quy tắc tiền xử lý cũ, migration phải được thiết kế riêng, có đánh giá rủi ro.
- Nếu trước đây bcrypt nhận **pre-hash**, pepper hoặc chuỗi Unicode được chuyển đổi, ví dụ không thể áp dụng nguyên xi: phải bảo toàn chính xác quy tắc xác minh cũ trước khi tính Argon2id từ mật khẩu người dùng.

Với hệ thống mới, cần kiểm tra mật khẩu yếu/đã lộ, cho phép passphrase dài và khoảng trắng, giới hạn kích thước đầu vào để ngăn cạn tài nguyên, dùng chuẩn hóa Unicode nhất quán nếu có chính sách, và truyền **nguyên giá trị mật khẩu theo quy tắc đã công bố** vào hàm hash/verify.

### Kiểm tra nhanh các tính chất cơ bản

Các kiểm thử sau dùng mật khẩu giả lập và giả định bcrypt cũ đã xử lý đầu vào dưới giới hạn 72 byte:

~~~python
test_password = "ViDuMatKhauDuDai2026!"

legacy_hash = bcrypt.hashpw(
    test_password.encode("utf-8"),
    bcrypt.gensalt(rounds=12),
).decode("ascii")
legacy = StoredPassword("bcrypt", legacy_hash)

ok, upgrade = verify_and_prepare_upgrade(test_password, legacy)
assert ok and upgrade is not None
assert upgrade.scheme == "argon2id"

ok_again, another_upgrade = verify_and_prepare_upgrade(
    test_password, upgrade
)
assert ok_again and another_upgrade is None

bad, none_upgrade = verify_and_prepare_upgrade("mat-khau-sai", legacy)
assert not bad and none_upgrade is None

assert hash_new_password(test_password).encoded_hash != (
    hash_new_password(test_password).encoded_hash
)  # Salt riêng cho mỗi lần hash.
~~~

Dòng kiểm tra hai hash khác nhau có xác suất sai cực nhỏ do trùng salt, phù hợp để minh họa nhưng không nên dùng làm cam kết toán học tuyệt đối. Độ mạnh thực tế còn phụ thuộc mật khẩu, tham số, thư viện và bảo vệ luồng đăng nhập.

## 6. Cập nhật dữ liệu nguyên tử, tránh ghi đè khi đăng nhập đồng thời

Nếu hai thiết bị đăng nhập cùng lúc, hoặc người dùng vừa đặt lại mật khẩu trong khi một yêu cầu đăng nhập đang rehash, câu lệnh ghi đơn giản theo **user_id** có thể ghi đè hash mới hơn bằng mật khẩu vừa được xác minh từ **bản ghi đã cũ**.

Giải pháp thường dùng là cập nhật có điều kiện (*compare-and-swap*, CAS), so khớp đầy đủ scheme/hash và/hoặc phiên bản bản ghi:

~~~sql
UPDATE users
SET
    password_scheme = 'argon2id',
    password_hash = :new_hash,
    password_version = password_version + 1
WHERE id = :user_id
  AND password_scheme = :old_scheme
  AND password_hash = :old_hash
  AND password_version = :old_version;
~~~

**Chỉ khi đúng một hàng được cập nhật**, migration mới áp dụng lên bản ghi đã xác minh. Nếu số hàng cập nhật bằng 0, hệ thống phải kiểm tra lại trạng thái: có thể người dùng vừa đổi/reset mật khẩu, hoặc một request khác đã nâng cấp hash. **Không** tự động ghi đè sau đó; không cấp session dựa trên trạng thái xác thực đã bị thay thế mà chưa kiểm tra lại theo chính sách.

Trong ứng dụng thực tế, cột **password_version** cũng hỗ trợ đánh dấu lần thay đổi mật khẩu và điều phối việc thu hồi session. Cần thiết kế chính sách tăng phiên bản, xác thực lại và phiên đang hoạt động thống nhất giữa các API.

### Đối với hash Argon2id cũ và hash mới

Một cột **password_hash** đủ dài để lưu toàn bộ chuỗi PHC thường đã chứa salt, tham số và kết quả Argon2id. Có thể lưu thêm **password_scheme** để định tuyến giữa nhiều thuật toán, nhưng không nhân bản salt hoặc tự cắt chuỗi PHC thành các đoạn nếu thư viện không yêu cầu. **Không lưu mật khẩu bản rõ hoặc một bản mã hóa có thể giải mã của nó để tiện migration**.

## 7. Tài khoản không đăng nhập, đặt lại mật khẩu và xử lý sự cố

Migration theo đăng nhập chỉ diễn ra cho các tài khoản có mật khẩu vừa được **xác minh thành công**. Những tài khoản lâu không đăng nhập sẽ giữ hash cũ cho tới khi người dùng quay lại hoặc hệ thống thực hiện quy trình đặt lại mật khẩu hợp lệ.

Những lựa chọn thực tế:

| Nhóm | Cách xử lý |
| --- | --- |
| Người dùng hoạt động thường xuyên | Rehash Argon2id khi hoàn tất đăng nhập; theo dõi tiến độ bằng số lượng bản ghi theo scheme. |
| Người dùng ít đăng nhập | Cho phép verifier cũ trong thời hạn được phê duyệt; thông báo trước mốc ngừng hỗ trợ. |
| Tài khoản không hoạt động quá lâu | Khi quay lại, đưa vào luồng đặt lại mật khẩu hoặc tái xác minh theo chính sách thay vì giữ thuật toán cũ mãi. |
| Hash không còn xác minh được, thiếu pepper cũ | Dùng kênh khôi phục tài khoản; không bỏ qua kiểm tra hash hoặc dùng salt/pepper mặc định. |
| Thuật toán/hash bị lộ với nguy cơ cao | Cân nhắc buộc reset, thu hồi session, giới hạn rủi ro và thông báo theo quy trình ứng phó sự cố. |

Đặt lại mật khẩu **không được** gửi mật khẩu gốc qua email hoặc cho nhân viên hỗ trợ truy xuất mật khẩu. Quy trình reset dùng token ngẫu nhiên đủ mạnh, ngắn hạn, sử dụng một lần, được bảo vệ và kiểm tra đúng mục đích. Mật khẩu mới sau reset phải được hash **trực tiếp bằng Argon2id** với salt mới.

**Pepper cần xử lý riêng:** Nếu hệ thống cũ bổ sung HMAC bằng khóa pepper ngoài DB, việc verify hash cũ có thể vẫn cần khóa đó. Khi muốn đổi sang Argon2id và đồng thời xoay pepper, phải quản lý **pepper_version**, bảo vệ khóa trong secret manager/HSM và có kế hoạch xử lý tài khoản chưa quay lại. Mất hoặc lộ pepper có thể buộc reset; không thể suy pepper/mật khẩu từ hash cũ.

### Tránh nhầm migration với việc “mã hóa lại”

Mã hóa đối xứng cho phép giải mã nếu có khóa; người ta có thể đổi khóa bọc dữ liệu theo thiết kế. **Password hashing một chiều** không có thao tác giải mã hash. Vì vậy không thể lấy một bộ hash bcrypt rồi “chạy batch đổi sang Argon2id” bằng cách đọc toàn bộ bảng mà không có mật khẩu người dùng. Muốn xử lý hàng loạt tài khoản chưa đăng nhập, thường phải áp dụng **chiến dịch đặt lại mật khẩu**, không phải tác vụ chuyển đổi hash nền.

## 8. Triển khai theo giai đoạn và rollback an toàn

Một chiến lược triển khai nhiều bước giảm nguy cơ lỗi tương thích và khả năng khóa hàng loạt người dùng.

| Giai đoạn | Việc thực hiện | Điều kiện chuyển tiếp |
| --- | --- | --- |
| **0. Chuẩn bị** | Kiểm kê scheme, thiết kế schema, benchmark Argon2id, kiểm tra hiệu năng đăng nhập và khôi phục tài khoản. | Xác định chính xác các biến thể hash cũ và chính sách đích. |
| **1. Phát hành khả năng đọc** | Triển khai ứng dụng có thể **verify cả legacy và Argon2id**, nhưng tạm thời giữ nguyên chế độ ghi cũ nếu cần đồng bộ fleet. | Mọi instance, job đổi mật khẩu và API đăng nhập đều hiểu Argon2id. |
| **2. Chuyển ghi mới** | Bật Argon2id cho đăng ký, đổi/reset mật khẩu; cho phép rehash khi đăng nhập thành công. | Không còn instance chỉ hiểu hash cũ ở luồng đọc. |
| **3. Theo dõi migration** | Quan sát tỷ lệ scheme, số lượng rehash, lỗi xác minh, CAS conflict, độ trễ và tài nguyên. | Tỷ lệ lỗi không tăng bất thường; khả năng chịu tải đạt mục tiêu. |
| **4. Giảm phạm vi legacy** | Đặt hạn cho bản ghi chưa chuyển; mời reset hoặc đặt lại bắt buộc với nhóm cần xử lý. | Không còn tài khoản hoạt động phụ thuộc verifier cũ, hoặc có đường reset hợp lệ. |
| **5. Gỡ legacy** | Ngừng ghi, loại bỏ verifier/thư viện/secret cũ và dữ liệu chuyển tiếp không còn cần. | Chính sách tương thích, backup và quy trình phục hồi đã được phê duyệt. |

**Rollback phải tương thích với dữ liệu đã ghi.** Sau khi một instance tạo hash Argon2id, rollback về phiên bản ứng dụng **chỉ biết bcrypt/PBKDF2** sẽ khiến tài khoản đó không đăng nhập được. Vì vậy phát hành khả năng đọc Argon2id trước khi bật ghi là bước then chốt. Khi xảy ra sự cố triển khai, có thể tạm ngừng **rehash tự động** hoặc giới hạn lưu lượng trong khi giữ khả năng verify Argon2id; **không ép hash Argon2id mới trở về thuật toán yếu** chỉ để thuận tiện rollback.

Trong migration, có thể xuất hiện dịch vụ đăng ký, đổi mật khẩu, luồng mobile, worker hỗ trợ và API quản trị cùng dùng chung bảng người dùng. Mọi nơi **ghi hoặc xác minh mật khẩu** cần dùng chính sách nhất quán. Nếu một đường ghi cũ vẫn tạo bcrypt sau thời điểm chuyển, số bản ghi legacy sẽ tăng trở lại dù luồng web chính hoạt động đúng.

## 9. Kiểm thử trước khi phát hành

Khi migration thay đổi lớp xác thực, cần kiểm thử cả **đúng chức năng** lẫn **khả năng vận hành dưới tải**.

| Tình huống | Kết quả mong đợi |
| --- | --- |
| Tài khoản bcrypt cũ, mật khẩu đúng | Verify bằng bcrypt, tạo Argon2id hash mới, CAS thành công, hoàn tất xác thực. |
| Tài khoản bcrypt cũ, mật khẩu sai | Thất bại; **không** rehash hoặc thay đổi bản ghi. |
| Tài khoản Argon2id mới, mật khẩu đúng | Verify thành công; không rehash nếu tham số đạt chính sách. |
| Tài khoản Argon2id cost thấp | Verify bằng tham số cũ từ PHC, sau đó rehash bằng tham số hiện hành. |
| Salt khác nhau cho cùng mật khẩu | Hai lần tạo Argon2id hash thường cho chuỗi khác nhau; cả hai đều verify được. |
| Đổi mật khẩu xảy ra cùng lúc với rehash | CAS thất bại cho bản ghi cũ; không ghi đè mật khẩu mới và không cấp phiên từ trạng thái đã lỗi thời. |
| Hash lỗi/không biết scheme | Fail closed, không thử thuật toán tùy tiện; cảnh báo nội bộ và dùng luồng reset. |
| Tài khoản không tồn tại | Thông báo thất bại chung; xử lý độ trễ để giảm tiết lộ sự tồn tại tài khoản. |
| Legacy có khoảng trắng/Unicode | Xác minh đúng theo quy tắc thực tế của dữ liệu cũ; hash mới lưu mật khẩu vừa xác minh theo chính sách rõ ràng. |
| Bcrypt cũ với đầu vào dài hơn 72 byte | Đường xử lý tương thích/đặt lại mật khẩu theo quy tắc đã kiểm chứng; không âm thầm cắt input. |
| Nhiều request login đồng thời | Giới hạn CPU/RAM, rate limiting, hàng đợi có hạn và không gây tăng lỗi nghiêm trọng. |
| Rollback trong khi đã có hash Argon2id | Verifier của phiên bản rollback vẫn đọc được Argon2id. |

Không đo bảo mật bằng việc một request hash mất nhiều mili giây. Phải xác minh số liệu **latency p95/p99**, CPU, RAM, lượng tác vụ hash đồng thời, tỷ lệ rehash và thời gian chờ. Với Argon2id m = 64 MiB, 40 tác vụ đồng thời có thể cần gần **2,5 GiB RAM** cho bộ nhớ hashing, chưa tính chi phí của dịch vụ.

Về bảo vệ đăng nhập, duy trì HTTPS/TLS, rate limiting, cơ chế giảm account enumeration (thông báo chung và xử lý chênh lệch thời gian), MFA phù hợp, cookie/session an toàn và giới hạn input để không cho phép yêu cầu quá lớn gây cạn tài nguyên. **Rate limiting của API không ngăn việc thử hash ngoại tuyến** nếu bản sao cơ sở dữ liệu bị lấy cắp.

### Các chỉ số cần theo dõi

- **Tỷ lệ hash theo scheme/cost:** bcrypt, PBKDF2, scrypt, Argon2id, Argon2id đã nâng tham số.
- **Số lần rehash thành công và CAS conflict:** giúp phát hiện đường ghi còn tạo hash cũ hoặc vấn đề đồng thời.
- **Lỗi theo loại đã phân nhóm an toàn:** sai mật khẩu, hash lỗi, thiếu secret, rate limiting, tài khoản cần reset; không ghi mật khẩu hoặc toàn bộ hash vào telemetry.
- **Độ trễ và tài nguyên:** p50/p95/p99 verify, CPU, RSS RAM, số verify đồng thời và tỷ lệ timeout.
- **Tỷ lệ tài khoản lâu không đăng nhập:** để tính toán thời hạn gỡ verifier cũ và chuẩn bị kênh khôi phục.

## 10. Tình huống thực tế: chuyển từ bcrypt sang Argon2id

Một dịch vụ đã dùng bcrypt nhiều năm và muốn dùng Argon2id. Nhóm phát triển định thay hàm hash trong API đăng ký và xóa ngay thư viện bcrypt.

Cách triển khai đó khiến người dùng cũ **không thể đăng nhập**: cơ sở dữ liệu vẫn chứa bcrypt hash và Argon2id verifier không thể xác minh chúng. Thay vào đó, dịch vụ cần hỗ trợ đọc cả hai định dạng trong giai đoạn chuyển tiếp.

Giả sử người dùng Minh có bản ghi bcrypt:

~~~text
Trước migration:
password_scheme = bcrypt
password_hash   = <bcrypt-hash-cũ>
~~~

Minh đăng nhập bằng mật khẩu đúng. Server xác minh bằng bcrypt theo cách ứng dụng cũ thực sự đã dùng. Sau khi hoàn tất xác thực, server gọi Argon2id hash với mật khẩu **vừa nhập**, sinh salt mới và ghi:

~~~text
Sau migration:
password_scheme = argon2id
password_hash   = <PHC-Argon2id-mới-với-salt-và-m-t-p>
~~~

Ở lần đăng nhập tiếp theo, hệ thống dùng Argon2id trực tiếp. Nếu vài năm sau cần tăng m/t, ứng dụng chỉ cần verify hash Argon2id cũ rồi rehash bằng tham số mới khi thích hợp. Minh không cần biết thuật toán backend đã đổi; nhưng người dùng không đăng nhập trong thời hạn migration có thể được yêu cầu đặt lại mật khẩu để ngừng hỗ trợ bcrypt hoàn toàn.

### Checklist triển khai migration

1. **Kiểm kê** đầy đủ thuật toán, salt, tham số, cách xử lý input và pepper của các hash cũ.
2. **Chọn Argon2id và benchmark** m/t/p trên hạ tầng mục tiêu, tính cả tải đồng thời.
3. **Phát hành verifier kép trước** khi ứng dụng bắt đầu lưu hash Argon2id.
4. **Ghi hash mới bằng Argon2id**, sinh salt mới và lưu định dạng chuẩn có metadata đầy đủ.
5. **Chỉ rehash sau khi xác minh mật khẩu hợp lệ**, dùng chính mật khẩu vừa nhập, không dùng hash cũ làm password.
6. **Cập nhật bằng CAS**, xử lý tranh chấp đổi/reset mật khẩu và không cấp phiên theo trạng thái đã lỗi thời.
7. **Giới hạn thời gian hỗ trợ legacy**, có quy trình reset cho tài khoản không hoạt động hoặc không thể verify.
8. **Giám sát và chuẩn bị rollback tương thích**, không đưa mật khẩu, pepper hoặc hash vào log.
9. **Giữ các lớp phòng vệ đăng nhập**: rate limit, MFA, TLS, bảo vệ phiên và kiểm soát DoS.

**Ghi nhớ:** Migration sang Argon2id là một quá trình chuyển **cách xác minh mật khẩu và cách ghi hash**, không phải chuyển đổi hàng loạt một chiều từ hash cũ. Thành công cần tương thích có thời hạn với dữ liệu cũ, tạo hash mới từ mật khẩu đã xác minh, tham số chi phí phù hợp và phương án xử lý tài khoản chưa quay lại.

**Tài liệu tham khảo:** [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html), [RFC 9106 — Argon2 Memory-Hard Function](https://www.rfc-editor.org/rfc/rfc9106), [argon2-cffi API](https://argon2-cffi.readthedocs.io/en/stable/api.html), [NIST SP 800-63B](https://pages.nist.gov/800-63-4/sp800-63b.html). Đối chiếu tài liệu thư viện, các yêu cầu bảo mật và chính sách vận hành hiện hành trước khi lựa chọn tham số triển khai.
