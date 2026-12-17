# Lưu mật khẩu bằng cơ chế băm dành cho mật khẩu và quy trình đặt lại

> **Trọng tâm bài học:** Lưu bản ghi băm có salt và tham số rõ ràng, đồng thời thiết kế quy trình đặt lại mật khẩu bằng bằng chứng ngắn hạn gắn với đúng tài khoản. **Nguyên tắc cốt lõi:** Chỉ ghi mật khẩu mới khi bằng chứng còn hợp lệ ở bước quyết định, và phải cập nhật mật khẩu, tiêu thụ token cùng trạng thái thu hồi quyền cũ trong một giao dịch nhất quán.

## Mục tiêu học tập

- Phân biệt mật khẩu, salt, kết quả dẫn xuất, token đặt lại và phiên đăng nhập để chọn cách lưu phù hợp cho từng loại.
- Tạo và phân tích bản ghi PBKDF2 có phiên bản định dạng, chi phí trong danh sách cho phép và giới hạn kích thước rõ ràng.
- Kiểm chứng mật khẩu tổng hợp bằng đúng chuỗi đầu vào và giải thích điều kiện nâng cấp bản ghi sau đăng nhập thành công.
- Mô hình hóa luồng đặt lại được chủ tài khoản cho phép, gồm thời hạn, ràng buộc tài khoản, dùng một lần và cập nhật nguyên tử.
- Xây dựng phép kiểm tra cục bộ cho mốc hết hạn, vô hiệu hóa token cũ và sự phối hợp giữa phiên bản thông tin xác thực với tầng kiểm chứng phiên.

## Bối cảnh áp dụng

Trong ứng dụng Python, mật khẩu là dữ liệu cần kiểm chứng, không phải dữ liệu cần lấy lại. Ứng dụng chỉ nên lưu một bản ghi băm dành cho mật khẩu; khi người dùng quên mật khẩu, hệ thống cho phép đặt một mật khẩu mới qua một bằng chứng ngắn hạn, thay vì gửi lại mật khẩu cũ.

Bài học này thuộc phần **Xác thực và phân quyền**, áp dụng cho tài khoản của ứng dụng dòng lệnh, dịch vụ web và API Python. Ví dụ chỉ dùng thư viện chuẩn, tài khoản giả và bộ nhớ cục bộ. Không có máy chủ, gửi thư, kết nối mạng hay cơ sở dữ liệu thật. Mục tiêu là hiểu hai bất biến:

- Biết bản ghi trong cơ sở dữ liệu không đồng nghĩa với biết mật khẩu.
- Đổi mật khẩu qua luồng đặt lại chỉ thành công khi có bằng chứng còn hạn, đúng mục đích, chưa dùng, và toàn bộ thay đổi được ghi nhận nguyên tử.

## 1. Phân biệt mật khẩu, bản ghi băm và bằng chứng đặt lại

| Thành phần | Đặc điểm | Cách xử lý |
| --- | --- | --- |
| Mật khẩu do con người chọn | Có thể dễ đoán, tái sử dụng hoặc xuất hiện trong dữ liệu đã lộ | Không lưu nguyên văn; dùng hàm dẫn xuất khóa dành cho mật khẩu với salt ngẫu nhiên và chi phí phù hợp |
| Salt | Ngẫu nhiên, riêng cho mỗi lần tạo bản ghi | Lưu cùng bản ghi; không phải bí mật |
| Kết quả dẫn xuất | Dãy byte cố định được tính từ mật khẩu, salt và tham số | Lưu cùng tên thuật toán, phiên bản định dạng và tham số |
| Token đặt lại | Bí mật do bộ sinh ngẫu nhiên mật mã tạo ra, không phải mật khẩu do người dùng chọn | Gửi qua kênh khôi phục đã được xác minh; chỉ lưu digest ở phía máy chủ; hết hạn và dùng một lần |
| Phiên đăng nhập | Quyền truy cập đã được cấp sau khi xác thực | Có cơ chế thu hồi khi mật khẩu bị thay đổi hoặc tài khoản cần bảo vệ |

**Băm không phải mã hóa.** Mã hóa có khóa giải mã; lưu mật khẩu bằng mã hóa có nghĩa là tồn tại cách lấy lại toàn bộ mật khẩu khi khóa bị lộ. Bản ghi băm không có thao tác giải mã tương ứng. Dù vậy, bản ghi băm vẫn là dữ liệu nhạy cảm, không được đưa vào log hay phản hồi API.

**Không dùng SHA-256 trực tiếp cho mật khẩu.** SHA-256 được thiết kế để tính nhanh, trong khi việc kiểm chứng mật khẩu cần một cơ chế cố ý tốn tài nguyên. Thêm salt vào một hàm băm nhanh vẫn không biến nó thành hàm băm mật khẩu phù hợp.

Với thư viện chuẩn Python, `hashlib.pbkdf2_hmac` là một lựa chọn cho ví dụ tự chứa. `hashlib.scrypt` là một lựa chọn khác, có các tham số tài nguyên khác và phụ thuộc khả năng của bản dựng Python/OpenSSL. Không đổi thuật toán chỉ bằng cách thay tên trong chuỗi lưu trữ: định dạng, tham số, kiểm thử và kế hoạch chuyển đổi đều phải tương thích. Trong dự án thật, ưu tiên cơ chế băm mật khẩu do framework hoặc thư viện được duy trì cung cấp thay vì mang parser minh họa này vào vận hành; đối chiếu lựa chọn thuật toán và chi phí với [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html).

## 2. Thiết kế bản ghi có thể nâng cấp

Một bản ghi không chỉ chứa kết quả băm:

```text
pbkdf2_sha256$1$900000$<salt-base64>$<derived-key-base64>
│              │ │       │             └─ kết quả dẫn xuất
│              │ │       └─ salt ngẫu nhiên
│              │ └─ số vòng lặp
│              └─ phiên bản định dạng do ứng dụng quy định
└─ thuật toán được ứng dụng hỗ trợ rõ ràng
```

Cần phân biệt phiên bản định dạng `1` với phiên bản ứng dụng hoặc Python. Chuỗi Base64 chỉ là cách biểu diễn byte bằng ký tự; nó không làm dữ liệu bí mật hơn.

Ví dụ bên dưới dùng salt 16 byte và kết quả dẫn xuất 32 byte. Hai giá trị chi phí `600000` và `900000` là hai hồ sơ minh họa của ứng dụng: hồ sơ hiện tại tạo bản ghi với `900000`; hồ sơ còn lại chỉ được chấp nhận để chuyển đổi dữ liệu cũ của chính ứng dụng. Đây không phải một mức hiệu năng đảm bảo hay bộ tham số đúng cho mọi triển khai.

Khi đưa vào vận hành:

1. Đo thời gian và mức dùng CPU trên cấu hình triển khai thực tế, với số yêu cầu xác thực đồng thời dự kiến.
2. Chọn ngân sách độ trễ và tài nguyên phù hợp với yêu cầu bảo mật; giới hạn đồng thời và giới hạn tần suất ở biên dịch vụ.
3. Lưu tham số của từng bản ghi, nhưng chỉ chấp nhận các thuật toán và mức chi phí nằm trong danh sách cho phép của máy chủ.
4. Khi đổi chính sách, tiếp tục đọc định dạng cũ được hỗ trợ và tạo định dạng mới cho tài khoản mới hoặc lần đăng nhập thành công tiếp theo.

Không nhận tên thuật toán hay số vòng lặp tùy ý từ request. Ngay cả bản ghi đọc từ cơ sở dữ liệu cũng phải được kiểm tra: dữ liệu lỗi không được khiến máy chủ tính toán với một số vòng lặp vô hạn hoặc không được hỗ trợ.

Salt mới phải được tạo mỗi lần lưu mật khẩu, kể cả khi người dùng chọn cùng một chuỗi như lần trước. Không dùng email, ID tài khoản, thời gian hiện tại hay một salt chung cho toàn bộ ứng dụng.

## 3. Băm và kiểm chứng bằng thư viện chuẩn

Khối mã sau là phần dùng chung cho các ví dụ tiếp theo. Nó không đọc hoặc ghi tệp. Cú pháp yêu cầu Python 3.10 trở lên và bản dựng cần hỗ trợ `hashlib.pbkdf2_hmac`; xem chữ ký hàm tại [tài liệu chính thức của Python](https://docs.python.org/3/library/hashlib.html).

```python
import base64
import binascii
import hashlib
import hmac
import secrets
from dataclasses import dataclass


SCHEME = "pbkdf2_sha256"
FORMAT_VERSION = "1"
CURRENT_ITERATIONS = 900_000  # Hồ sơ minh họa, cần đo trước khi triển khai.
ACCEPTED_ITERATIONS = frozenset({600_000, 900_000})
SALT_BYTES = 16
KEY_BYTES = 32
MAX_PASSWORD_BYTES = 1024
MAX_RECORD_CHARS = 256


@dataclass(frozen=True)
class ParsedRecord:
    iterations: int
    salt: bytes
    expected_key: bytes


def password_bytes(password: str) -> bytes:
    if not isinstance(password, str):
        raise ValueError("Mật khẩu phải là chuỗi")
    try:
        raw = password.encode("utf-8")
    except UnicodeEncodeError as exc:
        raise ValueError("Mật khẩu không mã hóa được bằng UTF-8") from exc
    if not raw or len(raw) > MAX_PASSWORD_BYTES:
        raise ValueError("Độ dài mật khẩu không được hỗ trợ")
    return raw


def validate_new_password(password: str) -> None:
    # Chính sách minh họa của sản phẩm, không phải chuẩn chung cho mọi hệ thống.
    password_bytes(password)
    if len(password) < 15:
        raise ValueError("Mật khẩu mới cần ít nhất 15 ký tự")


def encode_b64(raw: bytes) -> str:
    return base64.b64encode(raw).decode("ascii")


def parse_record(record: str) -> ParsedRecord | None:
    if not isinstance(record, str) or len(record) > MAX_RECORD_CHARS:
        return None
    fields = record.split("$")
    if len(fields) != 5:
        return None
    scheme, version, rounds, salt_text, key_text = fields
    allowed_rounds = {str(value) for value in ACCEPTED_ITERATIONS}
    if scheme != SCHEME or version != FORMAT_VERSION:
        return None
    if rounds not in allowed_rounds:
        return None
    try:
        salt = base64.b64decode(salt_text.encode("ascii"), validate=True)
        expected_key = base64.b64decode(key_text.encode("ascii"), validate=True)
    except (ValueError, UnicodeError, binascii.Error):
        return None
    if len(salt) != SALT_BYTES or len(expected_key) != KEY_BYTES:
        return None
    return ParsedRecord(int(rounds), salt, expected_key)


def hash_password(password: str) -> str:
    # Hàm nội bộ: nơi tạo mật khẩu mới phải gọi validate_new_password trước.
    # Tách chính sách khỏi phép băm để còn đọc được tài khoản cũ hợp lệ.
    raw = password_bytes(password)
    salt = secrets.token_bytes(SALT_BYTES)
    key = hashlib.pbkdf2_hmac(
        "sha256", raw, salt, CURRENT_ITERATIONS, dklen=KEY_BYTES
    )
    return "$".join([
        SCHEME,
        FORMAT_VERSION,
        str(CURRENT_ITERATIONS),
        encode_b64(salt),
        encode_b64(key),
    ])


def verify_password(password: str, record: str) -> bool:
    parsed = parse_record(record)
    if parsed is None:
        return False
    try:
        raw = password_bytes(password)
    except ValueError:
        return False
    candidate_key = hashlib.pbkdf2_hmac(
        "sha256", raw, parsed.salt, parsed.iterations, dklen=KEY_BYTES
    )
    return hmac.compare_digest(candidate_key, parsed.expected_key)


def needs_rehash(record: str) -> bool:
    parsed = parse_record(record)
    return parsed is not None and parsed.iterations != CURRENT_ITERATIONS


# Chỉ dữ liệu tổng hợp trong bộ nhớ.
synthetic_password = "Mat-khau-gia-lap-dau-tien-2030!"
validate_new_password(synthetic_password)
first_record = hash_password(synthetic_password)
second_record = hash_password(synthetic_password)

assert first_record != second_record  # Salt mới cho mỗi lần tạo.
assert verify_password(synthetic_password, first_record)
assert verify_password(synthetic_password, second_record)
```

### Những điểm không nên bỏ qua

- `secrets` dành cho giá trị ngẫu nhiên có yêu cầu bảo mật. Không dùng `random` cho salt hoặc token.
- `hmac.compare_digest` kiểm tra hai dãy byte mà không dùng phép so sánh chuỗi thông thường cho kết quả dẫn xuất. Điều này không làm toàn bộ endpoint có thời gian phản hồi bằng nhau.
- Không tự động `strip()`, chuyển chữ thường hoặc cắt bớt mật khẩu. Người dùng phải được kiểm chứng bằng đúng chuỗi đã chọn. Nếu sản phẩm áp dụng chuẩn hóa Unicode, quy tắc phải được xác định và dùng nhất quán từ lúc tạo đến lúc kiểm chứng, không thêm đột ngột sau khi đã có tài khoản.
- Giới hạn độ dài phải được áp dụng rõ ràng. Ví dụ phân biệt số ký tự dùng trong chính sách với số byte UTF-8 dùng để giới hạn tài nguyên. Không âm thầm rút ngắn mật khẩu quá dài.
- Chính sách mật khẩu mới cần được áp dụng ở cả đăng ký, đổi mật khẩu và đặt lại mật khẩu. Ứng dụng thật còn cần chính sách loại trừ mật khẩu phổ biến hoặc đã lộ và hỗ trợ trình quản lý mật khẩu; không tự phát sinh một mạng truy vấn từ ví dụ này.
- Không đưa mật khẩu, kết quả dẫn xuất hay toàn bộ bản ghi băm vào log, trace, báo lỗi hoặc dữ liệu phân tích.

### Nâng cấp khi đăng nhập thành công

Sau khi `verify_password` trả về `True`, ứng dụng có thể kiểm tra `needs_rehash`. Nếu cần, tạo một bản ghi mới từ mật khẩu vừa được cung cấp và lưu thay thế. Không cần biết hoặc khôi phục mật khẩu cũ từ cơ sở dữ liệu.

Việc cập nhật phải có điều kiện để không ghi đè một thay đổi mật khẩu vừa xảy ra ở request khác. Chẳng hạn, cập nhật chỉ khi ID tài khoản, phiên bản thông tin xác thực và bản ghi băm vẫn khớp với dữ liệu đã đọc. Nếu không khớp, không ghi bản ghi mới đè lên dữ liệu hiện tại. Việc cấp phiên đăng nhập cũng phải kiểm tra lại phiên bản thông tin xác thực, tránh cấp quyền dựa trên một mật khẩu vừa bị thay thế.

Đổi chi phí băm không nhất thiết là đổi mật khẩu. Có thể giữ phiên bản thông tin xác thực khi chỉ nâng cấp cách lưu, nhưng phải tăng phiên bản đó khi mật khẩu thực sự đổi hoặc khi muốn thu hồi phiên. Nếu ngừng hỗ trợ hoàn toàn một định dạng cũ, tài khoản chưa chuyển đổi cần đi qua luồng đặt lại đã được xác minh.

## 4. Quy trình đặt lại mật khẩu an toàn

Luồng đặt lại là một phương thức khôi phục quyền kiểm soát tài khoản, không phải một đường tắt bỏ qua xác thực. Kênh khôi phục phải được liên kết và xác minh trước; request đặt lại không được tự thay email nhận bằng chứng.

```mermaid
flowchart TD
    A["Chủ tài khoản yêu cầu đặt lại"] --> B["Áp dụng giới hạn tần suất và trả thông báo chung"]
    B --> C{"Có tài khoản phù hợp?"}
    C -->|Không| D["Kết thúc, giữ nguyên thông báo chung"]
    C -->|Có| E["Tạo token ngẫu nhiên, lưu digest và hạn dùng"]
    E --> F["Chuyển qua kênh khôi phục đã xác minh"]
    F --> G["Chủ tài khoản gửi token và mật khẩu mới đã xác nhận"]
    G --> H{"Token, chính sách và tài khoản hợp lệ?"}
    H -->|Không| I["Từ chối thay đổi, không tiết lộ tài khoản"]
    H -->|Có| J["Giao dịch: kiểm tra lại, đổi bản ghi, tiêu thụ token, tăng phiên bản"]
    J --> K["Thông báo thay đổi và yêu cầu đăng nhập lại"]
```

Sơ đồ chỉ thể hiện các quyết định của dịch vụ đối với yêu cầu được chủ tài khoản khởi tạo. Các ràng buộc thông báo chung, token ngẫu nhiên, dùng một lần và hết hạn có thể đối chiếu tại [OWASP Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html).

### Khi tiếp nhận yêu cầu

Thông báo ra ngoài nên giống nhau dù định danh có tồn tại hay không, ví dụ: “Nếu tài khoản phù hợp tồn tại, hướng dẫn đặt lại sẽ được gửi qua kênh đã đăng ký.” Không trả thêm ID tài khoản, email đầy đủ hoặc trạng thái tài khoản trong nhánh thành công.

Áp dụng giới hạn tần suất theo nhiều chiều như nguồn yêu cầu và định danh đã chuẩn hóa, cùng giới hạn toàn hệ thống. Tránh thiết kế khiến một loạt yêu cầu đặt lại có thể khóa tài khoản của người dùng hợp lệ. Không thay đổi mật khẩu hoặc vô hiệu hóa phiên chỉ vì có người gửi yêu cầu đặt lại.

Thông báo giống nhau chưa đủ để che giấu sự tồn tại tài khoản: đường xử lý, gửi thư, độ trễ và mã trạng thái cũng cần được thiết kế nhất quán. Giao việc gửi thư cho hàng đợi có thể giúp tách công việc này khỏi phản hồi HTTP, nhưng vẫn cần kiểm tra tính đúng đắn của toàn bộ luồng.

### Khi tạo và chuyển token

- Dùng ít nhất một lượng ngẫu nhiên đủ lớn cho mô hình bảo mật; ví dụ dùng `secrets.token_urlsafe(32)`, lấy đầu vào từ 32 byte ngẫu nhiên.
- Ràng buộc token với tài khoản ở phía máy chủ, mục đích đặt lại mật khẩu và phiên bản thông tin xác thực hiện hành.
- Lưu thời điểm hết hạn từ đồng hồ tin cậy của máy chủ. Khoảng 15 phút trong bài là lựa chọn minh họa, cần điều chỉnh theo kênh chuyển và yêu cầu sản phẩm.
- Chỉ lưu digest của token trong kho xác thực. SHA-256 phù hợp cho token ngẫu nhiên có entropy cao trong ví dụ, khác với mật khẩu do người dùng chọn.
- Dùng địa chỉ gốc cấu hình sẵn khi tạo liên kết. Không suy địa chỉ đó từ header `Host`, tham số chuyển hướng hay dữ liệu request chưa được tin cậy.
- Trên web thật, dùng HTTPS. Tránh đưa token vào log truy cập, telemetry, công cụ phân tích hoặc tài nguyên bên thứ ba. Nếu token đi trong URL, cần kiểm soát log, lịch sử điều hướng và `Referrer-Policy`; sau khi tiếp nhận có thể đổi sang trạng thái đặt lại phía máy chủ rồi chuyển sang URL sạch.
- Trang chỉ được tải bằng `GET` không được tự tiêu thụ token hoặc đổi mật khẩu. Phần mềm xem trước thư có thể mở liên kết trước người dùng. Thay đổi mật khẩu phải là thao tác gửi biểu mẫu có chủ đích.

### Khi hoàn tất

Token phải còn hạn tại thời điểm giao dịch hoàn tất, chưa bị dùng, còn đúng phiên bản và trỏ tới tài khoản còn đủ điều kiện. Không nhận một ID tài khoản mới từ biểu mẫu rồi dùng ID đó để quyết định ai sẽ bị đổi mật khẩu; quan hệ tài khoản phải đến từ bản ghi token đã được xác minh.

Trong cùng một giao dịch cần:

1. Kiểm tra lại các điều kiện có thể thay đổi trong lúc xử lý.
2. Ghi bản ghi mật khẩu mới.
3. Đánh dấu token đã dùng hoặc xóa nó.
4. Vô hiệu hóa các token đặt lại khác của tài khoản.
5. Tăng phiên bản thông tin xác thực và ghi nhận yêu cầu thu hồi phiên/refresh token theo thiết kế của ứng dụng.

Không chỉ kiểm tra token rồi cập nhật bằng những lệnh rời rạc: hai request hợp lệ chạy đồng thời có thể cùng vượt qua bước kiểm tra. Khóa hàng, cập nhật có điều kiện hoặc mức cô lập thích hợp phải bảo đảm chỉ một giao dịch thắng.

Sau khi hoàn tất, gửi thông báo thay đổi qua kênh đã xác minh, không gửi mật khẩu mới và không tự đăng nhập người dùng vào một phiên đặc quyền. Đặt lại mật khẩu cũng không tự động cho phép đổi email khôi phục, tắt MFA hoặc bỏ qua chính sách tài khoản bị đình chỉ.

## 5. Sản phẩm mẫu: đặt lại mật khẩu trọn luồng trong bộ nhớ

**Kịch bản và đầu vào:** Một chủ tài khoản tổng hợp có ID `local-user-001`, địa chỉ `hocvien@example.invalid` và mật khẩu cũ được khai báo trong mã. Đồng hồ cục bộ bắt đầu lúc 09:00 UTC ngày 01/01/2030. Chủ fixture yêu cầu đặt lại, nhận token từ hộp nhận giả và chọn mật khẩu mới; sau đó một yêu cầu khác được dùng để kiểm tra nhánh hết hạn. Không sử dụng thông tin xác thực thật.

**Sản phẩm chạy độc lập:** Ghép nguyên khối Python ở mục 3 và khối Python dưới đây, theo đúng thứ tự, vào một tệp cục bộ `local_reset_demo.py`. Chạy bằng `python local_reset_demo.py` trên môi trường đáp ứng điều kiện ở mục 3, không bật tùy chọn `-O` vì tùy chọn đó bỏ qua các câu `assert`. Kết quả mong đợi là chương trình kết thúc bình thường, không in mật khẩu, token hay bản ghi băm; nếu một bất biến sai, câu `assert` tương ứng báo lỗi. Đây là hướng dẫn thực hiện, không phải khẳng định đã chạy mã trên mọi bản dựng Python.

Nối khối mã sau sau phần băm ở trên. Đây là **mô hình học tập trong một tiến trình**, chỉ có một tài khoản tổng hợp. Danh sách `outbox_fixture` là hộp nhận giả để kiểm thử; không phải API, hàng đợi thật hoặc chức năng gửi thư. Token nguyên văn chỉ nằm tạm trong fixture cục bộ để mô phỏng người sở hữu kênh khôi phục nhận được nó.

```python
import re
from datetime import datetime, timedelta, timezone
from threading import Lock
from typing import Callable


@dataclass
class User:
    user_id: str
    email: str
    password_record: str
    credential_version: int = 0


@dataclass(frozen=True)
class ResetTicket:
    user_id: str
    credential_version: int
    expires_at: datetime
    purpose: str = "password_reset"


@dataclass(frozen=True)
class ResetDeliveryFixture:
    recipient: str
    token: str


GENERIC_REPLY = (
    "Nếu tài khoản phù hợp tồn tại, hướng dẫn đặt lại sẽ được gửi "
    "qua kênh đã đăng ký."
)


def reset_token_digest(token: str) -> bytes | None:
    # token_urlsafe(32) tạo chuỗi 43 ký tự không có padding.
    if not isinstance(token, str):
        return None
    if re.fullmatch(r"[A-Za-z0-9_-]{43}", token) is None:
        return None
    return hashlib.sha256(token.encode("ascii")).digest()


class LocalResetService:
    def __init__(self, user: User, clock: Callable[[], datetime]):
        self._users = {user.user_id: user}
        self._by_email = {user.email: user.user_id}
        self._tickets: dict[bytes, ResetTicket] = {}
        self._clock = clock  # Do máy chủ/fixture cấp, không nhận từ request.
        self._lock = Lock()
        self.outbox_fixture: list[ResetDeliveryFixture] = []
        self.change_notices_fixture: list[str] = []

    def request_reset(self, email: str) -> str:
        # So khớp chính xác chỉ phục vụ dữ liệu giả của bài.
        # Sản phẩm thật dùng cùng quy tắc định danh như lúc đăng ký.
        with self._lock:
            user_id = self._by_email.get(email)
            if user_id is not None:
                user = self._users[user_id]
                raw_token = secrets.token_urlsafe(32)
                digest = reset_token_digest(raw_token)
                assert digest is not None
                self._tickets[digest] = ResetTicket(
                    user_id=user_id,
                    credential_version=user.credential_version,
                    expires_at=self._clock() + timedelta(minutes=15),
                )
                self.outbox_fixture.append(
                    ResetDeliveryFixture(user.email, raw_token)
                )
        return GENERIC_REPLY

    def complete_reset(
        self, token: str, new_password: str, confirmation: str
    ) -> bool:
        if new_password != confirmation:
            raise ValueError("Hai lần nhập mật khẩu mới không khớp")
        validate_new_password(new_password)
        digest = reset_token_digest(token)
        if digest is None:
            return False

        # Khóa này chỉ minh họa một vùng nguyên tử trong một tiến trình.
        with self._lock:
            ticket = self._tickets.get(digest)
            if ticket is None or ticket.purpose != "password_reset":
                return False
            user = self._users.get(ticket.user_id)
            if user is None:
                return False
            if ticket.credential_version != user.credential_version:
                return False
            if self._clock() >= ticket.expires_at:
                return False

            new_record = hash_password(new_password)
            # Phép băm có thể tốn thời gian: kiểm tra hạn dùng lần nữa.
            if self._clock() >= ticket.expires_at:
                return False

            user.password_record = new_record
            user.credential_version += 1
            self._tickets = {
                key: value
                for key, value in self._tickets.items()
                if value.user_id != user.user_id
            }
            # Fixture không lưu mật khẩu hay token trong thông báo.
            self.change_notices_fixture.append(user.user_id)
            return True


# Đồng hồ và tài khoản giả, không liên quan người dùng thật.
fixture_now = datetime(2030, 1, 1, 9, 0, tzinfo=timezone.utc)


def fixture_clock() -> datetime:
    return fixture_now


old_password = "Mat-khau-gia-lap-dau-tien-2030!"
new_password = "Mat-khau-gia-lap-thay-the-2030!"
validate_new_password(old_password)
fixture_user = User(
    user_id="local-user-001",
    email="hocvien@example.invalid",
    password_record=hash_password(old_password),
)
service = LocalResetService(fixture_user, fixture_clock)

reply = service.request_reset("hocvien@example.invalid")
assert reply == GENERIC_REPLY
# Mô phỏng chủ tài khoản đọc hộp nhận giả, không in token ra màn hình.
delivery = service.outbox_fixture.pop()
version_before = fixture_user.credential_version

assert service.complete_reset(delivery.token, new_password, new_password)
assert verify_password(new_password, fixture_user.password_record)
assert not verify_password(old_password, fixture_user.password_record)
assert fixture_user.credential_version == version_before + 1
# Token đã tiêu thụ không thể dùng lại trên chính fixture này.
assert not service.complete_reset(delivery.token, new_password, new_password)

# Một yêu cầu mới có hạn dùng riêng; kiểm tra hết hạn bằng đồng hồ giả.
service.request_reset("hocvien@example.invalid")
expired_delivery = service.outbox_fixture.pop()
fixture_now += timedelta(minutes=16)
assert not service.complete_reset(
    expired_delivery.token, new_password, new_password
)
```

### Đầu ra và phân tích thiết kế

| Chặng trong fixture | Đầu ra mong đợi |
| --- | --- |
| Yêu cầu đầu tiên ở 09:00 | Trả `GENERIC_REPLY`; hộp nhận giả có một giao nhận cho địa chỉ đã liên kết |
| Hoàn tất bằng token chủ fixture vừa nhận | Trả `True`; mật khẩu mới kiểm chứng được, mật khẩu cũ không còn khớp; phiên bản tăng từ 0 lên 1 |
| Hoàn tất lại bằng token đã tiêu thụ | Trả `False`; không có lần đổi mật khẩu thứ hai |
| Yêu cầu mới rồi đẩy đồng hồ tới 09:16 | Token có hạn 09:15 bị từ chối; mật khẩu đã đổi trước đó được giữ nguyên |

Bốn quyết định thiết kế cần giữ khi đọc sản phẩm:

1. **Bản ghi tự mô tả nhưng không tự quyết chính sách:** Parser kiểm tra thuật toán, phiên bản, kích thước và danh sách chi phí trước khi dẫn xuất. Nhờ vậy dữ liệu cũ được hỗ trợ có thể chuyển đổi mà dữ liệu lỗi không quyết định tải tính toán tùy ý.
2. **Tài khoản đến từ bản ghi token:** `complete_reset` không nhận tham số ID tài khoản từ biểu mẫu. Bằng chứng được gắn với đúng chủ thể và phiên bản khi phát hành, tránh thay nhầm chủ thể trong bước cập nhật.
3. **Một điểm quyết định trạng thái:** Khóa bao quanh kiểm tra cuối và cập nhật mô phỏng vùng nguyên tử; tăng phiên bản đồng thời vô hiệu hóa các ticket cũ. Ranh giới này cần được chuyển thành giao dịch thật khi có nhiều tiến trình.
4. **Đồng hồ được tiêm vào:** Fixture chủ động đi qua hạn dùng mà không cần chờ thời gian thật. Điều kiện `now >= expires_at` quy định rõ token đã hết hạn ngay tại mốc bằng nhau, không có khoảng gia hạn ngầm.

**Nhánh ngoại lệ:** Hai lần nhập không khớp hoặc mật khẩu mới không đạt chính sách gây `ValueError` trước khi thay đổi tài khoản; giao diện phải cho chủ fixture sửa đầu vào, không ghi log mật khẩu. Nhánh token hết hạn trả `False`, không thay đổi bản ghi hoặc phiên bản và không tự gia hạn ticket.

Trong mô hình này, tăng `credential_version` chỉ tạo ra tín hiệu thu hồi. Nó **không tự thu hồi phiên** nếu tầng kiểm chứng phiên không dùng tín hiệu đó. Phiên có thể lưu phiên bản lúc được cấp; middleware phải so với phiên bản hiện hành của tài khoản và từ chối khi không còn khớp.

Tương tự, `Lock` chỉ điều phối những luồng cùng dùng một đối tượng trong một tiến trình. Nhiều worker WSGI/ASGI hoặc nhiều máy chủ có bộ nhớ và khóa riêng, nên không thể dùng lớp này như một dịch vụ thật. Ví dụ cũng chưa có hàng đợi, giới hạn tần suất, kiểm soát HTTP, trạng thái đình chỉ tài khoản hoặc kho lưu trữ bền vững.

Không để nguyên phép băm chậm dưới khóa cơ sở dữ liệu như trong mô hình đơn giản. Một triển khai thật thường xác minh sơ bộ, tính bản ghi mới bên ngoài giao dịch, rồi mở giao dịch ngắn để khóa và kiểm tra lại token, thời hạn, phiên bản cùng trạng thái tài khoản trước khi cập nhật. Mọi kiểm tra sơ bộ đều phải được lặp lại ở bước quyết định; kết quả sơ bộ không giữ quyền sử dụng token.

## 6. Tích hợp với cơ sở dữ liệu, API và tác vụ nền

### Dữ liệu cần lưu

| Kho | Trường đáng chú ý | Ràng buộc quan trọng |
| --- | --- | --- |
| Tài khoản | ID, định danh đã xác minh, bản ghi mật khẩu, phiên bản thông tin xác thực, trạng thái | Không có cột mật khẩu nguyên văn |
| Yêu cầu đặt lại | Digest token, ID tài khoản, mục đích, hạn dùng, phiên bản lúc phát hành, thời điểm tiêu thụ nếu giữ lịch sử | Digest duy nhất; tài khoản phải tồn tại; chỉ token chưa tiêu thụ và còn hạn mới hợp lệ |
| Phiên hoặc refresh token | ID phiên, tài khoản, phiên bản lúc cấp, thời hạn, trạng thái thu hồi | Kiểm tra thu hồi ở nơi thực sự cấp quyền |
| Sự kiện thay đổi | Tài khoản, loại sự kiện, thời điểm, kết quả | Không chứa mật khẩu, token hoặc bản ghi băm |

Nếu dùng access token tự chứa, chỉ xóa phiên trong cơ sở dữ liệu có thể không thu hồi được access token đã phát hành. Cần xác định rõ cơ chế kiểm tra phiên bản/thu hồi hoặc khoảng thời gian quyền cũ còn hiệu lực. Không hứa “đăng xuất tất cả thiết bị ngay lập tức” khi thiết kế chưa bảo đảm điều đó.

### Ranh giới HTTP

- Đặt giới hạn kích thước request trước khi giải mã nội dung; kiểm tra kiểu dữ liệu, độ dài và chính sách trước phép tính tốn tài nguyên.
- Với luồng dựa trên cookie, dùng cơ chế chống CSRF phù hợp và cookie an toàn. Không coi token đặt lại là lý do để bỏ qua mọi kiểm soát của phiên và trình duyệt.
- Phản hồi lỗi không tiết lộ token thuộc tài khoản nào. Phân biệt lỗi nội bộ bằng mã sự kiện phục vụ vận hành, không bằng nội dung nhạy cảm gửi cho người gọi.
- Dùng `Cache-Control: no-store` cho phản hồi chứa trạng thái nhạy cảm của quy trình khôi phục; không nhúng token vào trang có quảng cáo, analytics hoặc script bên thứ ba.
- Việc băm tiêu tốn CPU. Trong ASGI, không chạy phép tính này trực tiếp trên event loop; dùng cơ chế thực thi ngoài event loop có giới hạn đồng thời của framework. Với WSGI cũng cần giới hạn tải để không chiếm hết worker.
- Không đưa mật khẩu nguyên văn vào tác vụ nền. Băm và ghi nhận thay đổi trong dịch vụ xác thực; tác vụ nền chỉ nhận phần việc thật sự cần thiết.

### Gửi thư và tính nhất quán

Thư hướng dẫn cần token nguyên văn để người nhận chứng minh quyền khôi phục, nhưng kho xác thực chỉ lưu digest. Vì vậy, payload của hàng đợi gửi thư nếu chứa token vẫn là bí mật: cần hạn chế quyền đọc, bảo vệ khi lưu/chuyển, thời gian lưu ngắn và không ghi log payload.

Chỉ gửi hướng dẫn sau khi bản ghi token đã được lưu thành công. Có thể dùng transactional outbox để phối hợp ghi dữ liệu và sự kiện gửi thư, nhưng phải bảo vệ phần outbox chứa token giống dữ liệu bí mật. Sau khi đặt lại thành công, thông báo thay đổi không cần token; nên gắn với sự kiện đã commit và có cơ chế chống gửi trùng.

Tác vụ dọn token hết hạn giúp giảm dữ liệu lưu, nhưng **không thay thế** kiểm tra thời hạn khi sử dụng. Hàng đợi chậm cũng không được tự gia hạn token. Người dùng nhận thư quá muộn cần tạo một yêu cầu mới qua luồng thông thường.

## Lỗi thường gặp và cách sửa

| Sai lầm | Vì sao không đạt yêu cầu | Cách sửa |
| --- | --- | --- |
| Lưu mật khẩu nguyên văn hoặc mã hóa có thể lấy lại | Rủi ro lộ toàn bộ mật khẩu khi dữ liệu hoặc khóa bị lộ | Dùng cơ chế băm mật khẩu, không xây chức năng gửi lại mật khẩu |
| Dùng một salt chung hoặc salt từ email | Không tạo tính ngẫu nhiên độc lập giữa các bản ghi | Tạo salt mới bằng `secrets` mỗi lần băm |
| Cho request chọn chi phí băm | Người gọi có thể làm thay đổi tải tính toán của dịch vụ | Danh sách tham số do máy chủ quản lý, parser có giới hạn |
| Gửi mật khẩu mới qua thư | Biến hộp thư và hệ thống gửi thành nơi lưu mật khẩu | Gửi bằng chứng đặt lại ngắn hạn, người dùng tự chọn mật khẩu |
| Mã đặt lại cố định, dễ suy ra hoặc không hết hạn | Không còn là bằng chứng bí mật ngắn hạn | Token ngẫu nhiên mật mã, đúng mục đích, hết hạn và dùng một lần |
| Chỉ đổi mật khẩu, để token cũ còn dùng | Quyền khôi phục cũ vẫn còn hiệu lực sau thay đổi | Tiêu thụ token, vô hiệu hóa các token khác và tăng phiên bản trong cùng giao dịch |
| Cập nhật mật khẩu thành công nhưng gửi thư trước khi commit | Người dùng nhận kết quả không khớp trạng thái lưu | Phát sự kiện từ thay đổi đã commit, xử lý gửi có khả năng thử lại |
| Tin rằng tăng phiên bản đồng nghĩa mọi phiên đã bị thu hồi | Quyền cũ còn dùng được nếu nơi kiểm tra không đọc phiên bản | Nối cơ chế phiên bản với middleware, refresh token và chính sách access token |

## 7. Tự đối chiếu bằng dữ liệu giả

Các phép kiểm tra dưới đây chỉ dành cho tài khoản và token do fixture cục bộ của bài tạo ra, không dùng trên tài khoản hoặc hệ thống bên ngoài.

| Tình huống | Kết quả cần đạt |
| --- | --- |
| Tạo hai bản ghi từ cùng mật khẩu tổng hợp | Bản ghi khác nhau; cả hai kiểm chứng đúng mật khẩu đã cho |
| Đọc bản ghi có định dạng hoặc tham số không được hỗ trợ | Không thực hiện phép dẫn xuất tùy ý; trả kết quả thất bại có kiểm soát |
| Nâng cấp bản ghi sau đăng nhập hợp lệ | Không ghi đè lần đổi mật khẩu mới hơn đang diễn ra đồng thời |
| Gửi yêu cầu đặt lại cho định danh trong fixture và định danh không có trong fixture | Nội dung phản hồi công khai giống nhau; chỉ kênh đã liên kết được nhận hướng dẫn |
| Chủ fixture đặt lại với token còn hạn | Chỉ tài khoản gắn với token đổi mật khẩu; phiên bản tăng; token cũ không còn hiệu lực |
| Dùng lại token vừa tiêu thụ của fixture | Không thay đổi dữ liệu |
| Đồng hồ giả đi qua hạn dùng | Token không còn được chấp nhận, kể cả tác vụ dọn dẹp chưa chạy |
| Hai thao tác hoàn tất hợp lệ đồng thời trên cùng token fixture | Chỉ một thao tác được commit; không có trạng thái đổi mật khẩu mà token vẫn dùng được |
| Lỗi lưu dữ liệu giữa quá trình đặt lại | Giao dịch rollback, không có kết quả nửa chừng |
| Phiên được cấp trước lần đổi mật khẩu | Bị xử lý đúng chính sách thu hồi tại tầng kiểm chứng quyền |

Ví dụ mã minh họa trực tiếp việc tạo salt mới, đặt lại thành công, token dùng một lần và hết hạn. Các tình huống về nhiều tiến trình, rollback và ràng buộc cơ sở dữ liệu cần kiểm thử tích hợp trên kho dữ liệu cô lập của chính dự án; khóa trong bộ nhớ không chứng minh được những tính chất đó.

## Bài thực hành

Mỗi bài là một fixture độc lập, khởi tạo tài khoản và dịch vụ mới để không phụ thuộc trạng thái của bài khác. Chỉ dùng dữ liệu tổng hợp, không gửi thư hay kết nối dịch vụ bên ngoài. Khi báo cáo kết quả, ghi tên phép kiểm tra và kết quả đạt/không đạt, không ghi giá trị bí mật.

1. **Cơ bản: kiểm tra cấu trúc bản ghi.** Đầu vào là mật khẩu tổng hợp `Mat-khau-fixture-doc-lap-2030!`. Tạo hai bản ghi bằng `hash_password`, rồi đọc chúng bằng `parse_record`. Đầu ra cần có bảng bốn bất biến: hai bản ghi khác nhau; mỗi salt dài 16 byte; chi phí bằng `CURRENT_ITERATIONS`; cả hai bản ghi đều kiểm chứng được mật khẩu đã cấp. Giải thích vì sao không nên cố định salt để làm hai chuỗi bằng nhau trong kiểm thử.
2. **Biên thời gian và lỗi xác nhận.** Dùng tài khoản tổng hợp mới `u-b2`, địa chỉ `b2@example.invalid`, mật khẩu cũ `Mat-khau-cu-fixture-2030!`, đồng hồ `t0 = 2030-01-01 10:00 UTC`, hạn token 15 phút và phiên bản ban đầu 0. Chủ fixture nhận một token hợp lệ. Ở `t0 + 14 phút`, gửi mật khẩu mới `Mat-khau-moi-fixture-2030!` và xác nhận `Xac-nhan-khong-trung-2030!`. Sau đó ở đúng `t0 + 15 phút`, gửi lại chính token với hai chuỗi mật khẩu mới khớp nhau. Đầu ra: loại kết quả của từng lần, phiên bản cuối, số thông báo thay đổi và bằng chứng bản ghi ban đầu không đổi.
3. **Nhiều yêu cầu của cùng chủ tài khoản.** Tạo fixture riêng cho `u-b3`, địa chỉ `b3@example.invalid`, mật khẩu cũ `Mat-khau-cu-bai-ba-2030!`, ở `t0 = 2030-01-01 11:00 UTC`, phiên bản 0. Chủ fixture yêu cầu và nhận hai ticket `T1`, `T2` cho cùng tài khoản. Hoàn tất `T1` ở phút thứ 1 với mật khẩu mới `Mat-khau-moi-bai-ba-2030!`; sau đó chủ fixture nộp `T2` ở phút thứ 2. Đầu ra: kết quả hai lần, phiên bản cuối, số ticket còn lại và số thông báo thay đổi. Bổ sung phép kiểm tra phản hồi cho định danh giả `vang-mat@example.invalid` không có trong fixture: nội dung phản hồi phải giữ nguyên và hộp nhận giả không tăng phần tử.
4. **Tổng hợp: hợp đồng giao dịch và phiên.** Không triển khai máy chủ. Với tài khoản giả `U4` có phiên bản 7, một ticket hợp lệ gắn phiên bản 7 còn hạn và hai phiên giả cùng mang phiên bản 7, hãy viết giả mã cho giao dịch đặt lại và bảng nghiệm thu. Cùng ticket được nộp qua hai tác vụ hợp lệ được chủ fixture khởi tạo; chỉ một tác vụ được commit. Đầu ra phải mô tả khóa hoặc cập nhật có điều kiện, kiểm tra thời hạn tại bước quyết định, trạng thái sau commit, trạng thái nếu lưu thất bại và cách middleware xử lý hai phiên cũ. Không coi `Lock` trong bộ nhớ là giải pháp cho hai worker.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

1. **Bài 1:** Cả bốn bất biến phải đạt. Hai lần băm dùng salt ngẫu nhiên riêng nên bản ghi khác nhau, còn parser đọc được salt 16 byte và chi phí hiện hành. Dùng `verify_password` trên từng bản ghi phải trả `True` vì thuật toán dùng đúng salt đã lưu. Không so sánh với một chuỗi băm cố định: kiểm thử phải xác nhận thuộc tính và khả năng kiểm chứng, không thay bộ sinh ngẫu nhiên bảo mật bằng một salt chung.
2. **Bài 2:** Lần đầu gây `ValueError` vì xác nhận không khớp, trước bước băm và cập nhật. Lần thứ hai trả `False` vì tại đúng 10:15, điều kiện `now >= expires_at` đã đúng. Phiên bản vẫn 0, số thông báo thay đổi bằng 0 và chuỗi `password_record` bằng ảnh chụp trước khi thực hiện. Lỗi đầu vào không được tiêu thụ ticket; đến lần sau, thời hạn chứ không phải lần nhập sai làm ticket không còn hợp lệ.
3. **Bài 3:** `T1` trả `True`, `T2` trả `False`; phiên bản cuối là 1, kho ticket của tài khoản rỗng và có đúng một thông báo thay đổi. Khi `T1` hoàn tất, dịch vụ xóa mọi ticket của cùng tài khoản trong vùng cập nhật. Với định danh giả vắng mặt, `request_reset` vẫn trả `GENERIC_REPLY` và không tạo giao nhận mới. So sánh nội dung không chứng minh thời gian phản hồi của một endpoint thật đã đồng nhất.
4. **Bài 4:** Tính bản ghi mới sau kiểm tra sơ bộ và ngoài giao dịch dài; sau đó áp dụng hợp đồng sau. Mỗi nhánh lỗi phải giữ dữ liệu nhất quán, vì kết quả kiểm tra sơ bộ không dành riêng quyền dùng ticket cho tác vụ nào.

   | Điều kiện tại điểm quyết định | Kết quả nghiệm thu |
   | --- | --- |
   | Ticket chưa dùng, đúng mục đích, còn hạn, tài khoản đủ điều kiện và phiên bản vẫn 7 | Một commit đổi bản ghi, tăng phiên bản lên 8, tiêu thụ ticket và vô hiệu hóa các ticket cùng tài khoản |
   | Tác vụ thứ hai đọc sau commit thứ nhất | Không commit; ticket không còn hợp lệ, không ghi đè bản ghi mới |
   | Ticket tới hạn trước khi quyết định ghi | Không thay mật khẩu, phiên bản hay trạng thái phiên |
   | Lỗi lưu trước commit | Rollback cả bản ghi, phiên bản và trạng thái tiêu thụ; không phát thông báo thành công |
   | Middleware kiểm tra phiên mang phiên bản 7 sau commit | Từ chối vì phiên bản hiện hành là 8; yêu cầu đăng nhập lại |

   Giả mã ranh giới giao dịch:

   ```text
   Bắt đầu giao dịch ngắn, khóa hàng tài khoản và ticket theo thứ tự nhất quán
   Đọc lại ticket, tài khoản, thời gian máy chủ và phiên bản hiện hành
   Nếu bất kỳ điều kiện hợp lệ nào không đạt: rollback và trả thất bại
   Ghi bản ghi mới, tăng phiên bản, tiêu thụ mọi ticket của tài khoản
   Ghi sự kiện thông báo không chứa bí mật trong cùng giao dịch
   Commit; bên gửi thông báo chỉ xử lý sự kiện đã commit
   ```

   Cơ chế tương đương có thể dùng cập nhật có điều kiện, nhưng phải kiểm tra số hàng thực sự cập nhật và bảo đảm mọi thay đổi còn lại cùng commit. Middleware phải thật sự đọc trạng thái thu hồi hoặc phiên bản; chỉ đổi một cột dữ liệu không tự làm phiên cũ mất hiệu lực.

</details>

## Câu hỏi tự kiểm tra

1. Salt có cần giữ bí mật không, và vì sao vẫn phải khác nhau giữa các lần tạo bản ghi?
2. Vì sao dùng SHA-256 trực tiếp cho mật khẩu không phù hợp, nhưng digest SHA-256 lại có thể dùng cho token ngẫu nhiên của bài?
3. Phiên bản định dạng bản ghi và `credential_version` phục vụ hai mục đích khác nhau như thế nào?
4. Vì sao nâng cấp chi phí băm sau đăng nhập không được ghi đè bản ghi vừa được luồng đặt lại thay đổi?
5. Điều gì xảy ra nếu một liên kết đặt lại tiêu thụ token ngay khi trang được tải bằng `GET`?
6. Vì sao chỉ tăng `credential_version` chưa đủ để tuyên bố mọi phiên đã bị thu hồi ngay lập tức?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. **Câu 1:** Salt được lưu công khai cùng bản ghi, không phải khóa bí mật. Salt ngẫu nhiên mới giúp cùng mật khẩu không tạo ra bản ghi giống nhau giữa các lần lưu; giữ bí mật salt không thay thế yêu cầu dùng hàm dẫn xuất phù hợp và bảo vệ kho dữ liệu.
2. **Câu 2:** Mật khẩu do con người chọn cần hàm dẫn xuất có chi phí chủ động, thay vì một hàm băm nhanh. Token của bài xuất phát từ 32 byte ngẫu nhiên mật mã, có hạn dùng và được dùng một lần, nên digest nhanh dùng để lưu dấu nhận diện mà không lưu token nguyên văn; hai loại đầu vào không có cùng đặc tính.
3. **Câu 3:** Phiên bản định dạng cho parser biết cách đọc cấu trúc bản ghi. `credential_version` đánh dấu thế hệ thông tin xác thực của tài khoản để ràng buộc ticket và phiên. Đổi định dạng không nhất thiết đổi mật khẩu, còn đổi mật khẩu phải cập nhật trạng thái phục vụ thu hồi theo chính sách.
4. **Câu 4:** Phép kiểm chứng có thể đã đọc trạng thái trước lần đặt lại. Nếu ghi vô điều kiện sau đó, tác vụ nâng cấp có thể khôi phục thông tin xác thực đã cũ. Cập nhật có điều kiện theo bản ghi và phiên bản đã đọc giúp phát hiện trạng thái thay đổi, khi đó phải bỏ kết quả cũ và xử lý lại theo chính sách.
5. **Câu 5:** Công cụ xem trước thư có thể tải trang trước chủ tài khoản, làm mất bằng chứng khi họ chưa chủ động xác nhận. `GET` không được đổi mật khẩu hoặc tiêu thụ token; thao tác hoàn tất phải có gửi biểu mẫu có chủ đích và kiểm soát HTTP phù hợp.
6. **Câu 6:** Phiên chỉ bị từ chối nếu nơi cấp quyền đối chiếu được phiên bản hoặc trạng thái thu hồi. Access token tự chứa có thể tiếp tục được chấp nhận cho tới khi hết hạn nếu không có kiểm tra bổ sung; cam kết sản phẩm phải phản ánh đúng cơ chế thực sự triển khai.

</details>

## Checklist trước khi xuất bản

- [ ] Không có cột mật khẩu nguyên văn hoặc chức năng gửi lại mật khẩu cũ; bản ghi lưu đủ thuật toán, phiên bản, tham số và salt.
- [ ] Mỗi lần tạo bản ghi sinh salt mới bằng bộ sinh ngẫu nhiên mật mã; phép kiểm tra hai bản ghi của cùng mật khẩu tổng hợp đạt.
- [ ] Parser từ chối định dạng, độ dài, thuật toán hoặc chi phí ngoài danh sách cho phép trước phép dẫn xuất tốn tài nguyên.
- [ ] Chính sách mật khẩu mới được áp dụng nhất quán ở đăng ký, đổi và đặt lại; không cắt chuỗi hoặc chuẩn hóa ngầm khi kiểm chứng tài khoản cũ.
- [ ] Cập nhật nâng cấp bản ghi dùng điều kiện chống ghi đè trạng thái mới hơn; việc cấp phiên kiểm tra lại thế hệ thông tin xác thực.
- [ ] Token đặt lại được sinh ngẫu nhiên, chỉ lưu digest trong kho xác thực, gắn tài khoản và mục đích; thông báo chung và giới hạn tần suất đã có tiêu chí kiểm tra.
- [ ] Kênh nhận khôi phục đã được xác minh; liên kết dùng gốc cấu hình sẵn và HTTPS; GET không tiêu thụ token.
- [ ] Kiểm tra lại hạn dùng, trạng thái tài khoản và phiên bản tại điểm quyết định; các ca còn hạn, đúng hạn và hết hạn đều có fixture riêng.
- [ ] Giao dịch bảo đảm chỉ một lần hoàn tất được commit, vô hiệu hóa ticket còn lại, rollback đầy đủ khi lỗi và chỉ phát thông báo từ thay đổi đã commit.
- [ ] Tầng phiên thực sự kiểm tra thu hồi theo chính sách đã công bố; log, telemetry, phản hồi và hàng đợi không làm lộ mật khẩu hoặc token ngoài phần chuyển giao được bảo vệ.

## Tổng kết

**Điểm cần giữ:** chất lượng của việc lưu mật khẩu phụ thuộc cả hàm dẫn xuất, tham số, parser và vòng đời nâng cấp. Chất lượng của luồng đặt lại phụ thuộc cả bằng chứng khôi phục, cách chuyển bằng chứng, giao dịch và thu hồi quyền cũ. Một phép băm đúng không bù được một quy trình khôi phục sai.

## Tài liệu tham khảo

- [Python Standard Library: hashlib](https://docs.python.org/3/library/hashlib.html): Tra chữ ký và yêu cầu môi trường của `pbkdf2_hmac`, `scrypt` cùng cách xử lý dữ liệu byte.
- [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html): Tra lựa chọn thuật toán băm mật khẩu, salt, chi phí tính toán và kế hoạch nâng cấp bản ghi.
- [OWASP Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html): Tra vòng đời token, phản hồi nhất quán, chuyển bằng chứng qua kênh phụ và các điều kiện hoàn tất đặt lại.
