# Kiểm tra định dạng đầu vào khi xác minh mật khẩu

## 1. Mục tiêu và phạm vi

Trong một hệ thống đăng nhập, **kiểm tra định dạng đầu vào** (*input format validation*) là bước xác nhận rằng dữ liệu được đưa vào quy trình xác minh mật khẩu có **kiểu, cấu trúc, cách mã hóa và kích thước hợp lệ** trước khi thực hiện các thao tác tốn tài nguyên hoặc nhạy cảm về bảo mật. Bước này **không đồng nghĩa** kiểm tra mật khẩu đúng hay sai, cũng không có nhiệm vụ đánh giá lại độ mạnh của một mật khẩu người dùng đã đặt từ trước.

Bài **“Kiểm tra định dạng đầu vào”** thuộc chương **Xác minh mật khẩu**, trong module **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING**. Module hướng tới lưu và xác minh mật khẩu an toàn trước nguy cơ dò đoán ngoại tuyến; phân biệt password hashing với mã hóa thông thường; so sánh Argon2id, bcrypt, scrypt và PBKDF2; thực hành dùng salt, điều chỉnh chi phí, nâng cấp hash và bảo vệ luồng đăng nhập. Kiểm tra định dạng là lớp bảo vệ cần thiết để các password KDF được gọi **đúng dữ liệu, đúng thuật toán và trong ngân sách tài nguyên cho phép**.

Sau bài này, bạn có thể:

- Phân biệt **kiểm tra cấu trúc request**, **kiểm tra biểu diễn mật khẩu**, **kiểm tra password hash record** và **xác minh mật mã**.
- Giải thích vì sao không được tự ý `trim`, cắt bớt, đổi chữ hoa/thường hoặc chuẩn hóa Unicode không nhất quán trên mật khẩu.
- Kiểm tra kiểu dữ liệu, UTF-8, chiều dài byte và giới hạn kích thước request trước khi chạy KDF.
- Nhận diện record Argon2id/bcrypt/scrypt/PBKDF2 bị lỗi hoặc có tham số chi phí quá lớn.
- Phân biệt lỗi định dạng, lỗi thông tin xác thực và lỗi tài nguyên, đồng thời tránh lộ sự tồn tại của tài khoản.
- Thực hiện ví dụ Python kiểm tra đầu vào và xác minh Argon2id theo tập tham số được cho phép.

## 2. Hai nguồn đầu vào cần được kiểm soát

Khi người dùng gửi yêu cầu đăng nhập, có ít nhất **hai nhóm dữ liệu** đi đến bộ xác minh:

1. **Dữ liệu request do người dùng gửi:** định danh tài khoản và mật khẩu, thường nằm trong body HTTPS đã được parse từ JSON hoặc form.
2. **Password hash record lấy từ kho lưu trữ:** chuỗi hoặc cấu trúc chứa thuật toán, salt, tham số work factor và kết quả dẫn xuất. Dù lấy từ database nội bộ, record vẫn có thể bị hỏng, sai định dạng hoặc bị chỉnh sửa.

```mermaid
flowchart TD
    A["HTTPS login request"] --> B["Giới hạn body, parse và kiểm tra schema"]
    B --> C{"Kiểu dữ liệu, UTF-8, kích thước hợp lệ?"}
    C -- "Không" --> X["Từ chối theo chính sách lỗi request"]
    C -- "Có" --> D["Tra cứu tài khoản theo định danh đã xử lý riêng"]
    D --> E["Đọc password hash record"]
    E --> F{"Thuật toán, salt, cost và format được hỗ trợ?"}
    F -- "Không" --> Y["Từ chối an toàn, ghi lỗi nội bộ"]
    F -- "Có" --> G["Verify bằng KDF, salt và cost của record"]
    G --> H{"Mật khẩu khớp?"}
    H -- "Không" --> I["Lỗi xác thực chung, rate limit"]
    H -- "Có" --> J["Chính sách tài khoản, MFA, quản lý phiên"]
```

**Không nên tin hoàn toàn một trong hai nguồn.** Request có thể chứa số, mảng, đối tượng lồng nhau hoặc chuỗi rất dài; record có thể chứa work factor cực lớn làm hết RAM/CPU. Ngược lại, quá trình kiểm tra cũng không được tùy tiện **sửa đổi mật khẩu** khiến một mật khẩu hợp lệ trở thành mật khẩu khác.

| Nhóm kiểm tra | Ví dụ câu hỏi | Hành động đúng |
| --- | --- | --- |
| **Cấu trúc request** | Body có đúng loại nội dung, JSON hợp lệ, trường `password` là chuỗi? | Từ chối request sai cấu trúc; không chuyển đối tượng thành chuỗi. |
| **Kích thước** | Body hoặc mật khẩu có vượt mức tài nguyên cho phép? | Chặn trước thao tác cấp phát lớn và trước khi gọi KDF. |
| **Biểu diễn mật khẩu** | Chuỗi UTF-8 có hợp lệ và giữ đúng các byte theo chính sách ban đầu? | Chuyển mã nhất quán; không tự `trim`, lowercase hoặc cắt âm thầm. |
| **Định danh tài khoản** | Tên đăng nhập/email có thuộc dạng được hỗ trợ? | Áp dụng quy tắc định danh **riêng**, không áp dụng lên mật khẩu. |
| **Password hash record** | Scheme, phiên bản, salt, tag và cost có thuộc cấu hình cũ được hỗ trợ? | Kiểm tra giới hạn trước khi chạy KDF; từ chối record lỗi. |
| **Xác minh** | Mật khẩu ứng viên có tạo kết quả khớp record? | Dùng API `verify` hoặc phép so sánh digest an toàn. |

## 3. Kiểm tra định dạng request đăng nhập

### 3.1. Giới hạn từ rìa hệ thống

Các giới hạn có hiệu quả nhất khi được áp dụng **trước** khi request có thể tiêu tốn nhiều tài nguyên:

- **HTTPS/TLS** cho kênh chứa thông tin xác thực; không đưa mật khẩu vào URL hoặc query string.
- **Giới hạn kích thước HTTP body** tại gateway/web server và tại ứng dụng; một body rất lớn không nên được parse hoặc lưu đầy đủ vào bộ nhớ trước khi kiểm tra.
- **Loại nội dung được hỗ trợ** như `application/json` hoặc `application/x-www-form-urlencoded`; triển khai rõ cách xử lý charset, trường lặp và request lỗi.
- **Giới hạn độ sâu JSON, số trường và số phần tử** theo khả năng framework; không nhận dữ liệu lồng nhau vô hạn vào endpoint đăng nhập.
- **Chỉ cho phép phương thức/đường dẫn đã định nghĩa**. Endpoint đăng nhập không cần chấp nhận request với nội dung bất kỳ.

Ví dụ body hợp lệ theo một API minh họa:

```json
{
  "account": "member@example.test",
  "password": "  mật khẩu minh họa 🔐  "
}
```

Trong ví dụ trên, các dấu cách đầu/cuối thuộc **giá trị mật khẩu**. Nếu chính sách xác minh của hệ thống từ đầu coi chúng là ký tự mật khẩu, backend phải **giữ nguyên**; không được xóa chỉ vì giao diện muốn “làm sạch” dữ liệu.

Ví dụ body **sai kiểu**:

```json
{
  "account": "member@example.test",
  "password": {"value": "guess"}
}
```

Backend không nên chuyển đối tượng thành chuỗi kiểu `"[object Object]"`, `"{'value': 'guess'}"` hoặc gọi `str(password)` một cách mù quáng. Tương tự, `null`, `true`, số hoặc mảng không phải giá trị mật khẩu dạng chuỗi theo hợp đồng API.

### 3.2. Tách riêng quy tắc định danh và mật khẩu

Định danh tài khoản có thể có quy tắc sản phẩm riêng, như so khớp email không phân biệt hoa/thường ở miền, hoặc chuẩn hóa username theo chính sách đăng ký. **Không sao chép quy tắc đó sang trường mật khẩu**.

| Xử lý dữ liệu | Định danh tài khoản | Mật khẩu |
| --- | --- | --- |
| Loại bỏ khoảng trắng đầu/cuối | Có thể thuộc chính sách định danh, nếu được định nghĩa rõ và nhất quán. | **Không tự động**: khoảng trắng có thể là ký tự mật khẩu. |
| Chuyển chữ hoa thành thường | Có thể áp dụng theo hệ thống account. | **Không**; mật khẩu có phân biệt chữ hoa/thường. |
| Chuẩn hóa Unicode | Nếu có, phải nhất quán với cách tạo/tra cứu account. | Chỉ áp dụng khi **chính sách password gốc** quy định và dùng cùng cách ở lúc tạo/verify. |
| Giới hạn chiều dài | Cần chống DoS và phù hợp cơ sở dữ liệu định danh. | Cần chặn đầu vào cực lớn nhưng không bí mật làm thay đổi mật khẩu đã tồn tại. |
| Log giá trị gốc | Hạn chế theo phân loại dữ liệu cá nhân. | **Không log** mật khẩu trong mọi trường hợp. |

Không dùng giá trị mật khẩu đã bị thay đổi để thử lại nhiều quy tắc theo cách tùy hứng, ví dụ thử cả bản `trim`, bản lowercase và bản gốc để “tăng tỷ lệ đăng nhập thành công”. Điều đó có thể vô tình làm **nhiều mật khẩu khác nhau trở nên tương đương**, mở rộng tập giá trị được chấp nhận và gây khó khăn khi migration.

## 4. Biểu diễn mật khẩu: ký tự, byte và Unicode

### 4.1. Một ký tự không nhất thiết là một byte

Mật khẩu có thể chứa Unicode. Độ dài đếm theo **ký tự** hoặc **code point** và độ dài **byte UTF-8** là hai đại lượng khác nhau:

| Ví dụ | Số code point trong ví dụ | Độ dài UTF-8 | Ý nghĩa |
| --- | ---: | ---: | --- |
| `abc` | 3 | 3 byte | Ký tự ASCII thường chiếm 1 byte. |
| `đ` | 1 | 2 byte | Ký tự có dấu có thể chiếm nhiều byte. |
| `🔐` | 1 | 4 byte | Emoji thường chiếm nhiều byte UTF-8. |
| `é` (chữ `e` + dấu kết hợp) | 2 | 3 byte | Có thể hiển thị giống một ký tự đã ghép. |

Với một số nền tảng, hàm lấy độ dài chuỗi có thể đếm đơn vị UTF-16 thay vì code point. Vì vậy, cần hiểu chính xác thư viện và framework đang giới hạn **đơn vị nào**. Một ví dụ quan trọng là nhiều triển khai bcrypt chỉ xử lý **72 byte đầu vào**, không phải 72 “chữ” Unicode; không bao giờ áp dụng cắt âm thầm để ép vừa giới hạn.

### 4.2. Có nên chuẩn hóa Unicode trước khi verify?

Unicode cho phép những chuỗi byte khác nhau hiển thị gần giống nhau. Ví dụ:

```text
Chuỗi 1: "é"         -> một code point được ghép sẵn
Chuỗi 2: "e" + "◌́"  -> chữ e rồi dấu kết hợp
```

Nếu hệ thống tạo password hash từ **byte UTF-8 nguyên trạng**, hai chuỗi này có thể cho hai hash khác nhau. Một sản phẩm có thể lựa chọn quy tắc chuẩn hóa Unicode được nghiên cứu (chẳng hạn NFC) theo chuẩn và chính sách áp dụng, nhưng phải dùng **cùng quy tắc lúc tạo, lúc verify và trong mọi client/server liên quan**.

**Không tự thêm chuẩn hóa vào một hệ thống đã có mật khẩu cũ** nếu lịch sử tạo hash không chuẩn hóa, vì người dùng có thể không đăng nhập được. Cũng không tự loại dấu, bỏ ký tự vô hình hay biến đổi mật khẩu thành ASCII để “dễ xử lý”. Nếu cần migration quy tắc biểu diễn, phải thiết kế phiên bản verifier và cách chuyển đổi an toàn sau khi xác minh đúng với quy tắc cũ.

### 4.3. Khoảng trắng và ký tự điều khiển

- `"secret"`, `" secret"`, `"secret "` và `"secret\n"` là những chuỗi khác nhau nếu chính sách lưu mật khẩu phân biệt các ký tự đó.
- Không tự gọi `strip()`/`trim()`, `replace("\n", "")` hoặc xóa ký tự không hiển thị ở một phía mà không làm tương tự theo quy tắc đã định khi tạo hash.
- Nếu ứng dụng có chính sách **từ chối** một loại ký tự điều khiển vì lý do vận hành, cần định nghĩa và kiểm thử chính sách đó ở **lúc đặt mật khẩu và xác minh**, không sửa âm thầm đầu vào.
- Không cắt mật khẩu thành chuỗi rỗng hoặc giá trị mặc định nếu parsing gặp byte/chuỗi không hợp lệ; phải từ chối có kiểm soát.

Nên hỗ trợ thao tác **dán mật khẩu** và trình quản lý mật khẩu. Không đặt quy tắc giới hạn tùy tiện quá ngắn khiến các passphrase dài hoặc mật khẩu ngẫu nhiên không thể sử dụng.

## 5. Giới hạn chiều dài: bảo vệ tài nguyên mà không phá tương thích

Mật khẩu cần đủ dài và hệ thống nên hỗ trợ passphrase, nhưng vẫn có lý do để đặt một **giới hạn trên đủ rộng** để tránh việc một request cực lớn ép backend cấp phát/encode dữ liệu hoặc thực hiện KDF ngoài ngân sách.

Một chính sách minh họa là:

- Giới hạn body ở gateway trước khi parse, tùy đặc thù API.
- Giữ nguyên giá trị trường `password`, không `trim` hoặc tự cắt.
- Giới hạn **số byte UTF-8** của password ở một ngưỡng sản phẩm đã công bố, ví dụ **1.024 byte** trong đoạn mã minh họa bên dưới. Đây **không phải** ngưỡng bắt buộc hay khuyến nghị cố định cho mọi sản phẩm.
- Tại **đăng ký/đổi mật khẩu**, đánh giá các điều kiện tạo mật khẩu (độ dài tối thiểu, kiểm tra mật khẩu đã lộ) theo chính sách và hướng dẫn hiện hành.
- Tại **đăng nhập**, không bất ngờ áp dụng quy tắc tạo mật khẩu mới làm các mật khẩu cũ hợp lệ không thể xác minh; quy trình chuyển đổi cần được thiết kế riêng.

**Giới hạn byte phải được áp dụng trước KDF**, nhưng nhớ rằng request parser đã có thể tiêu thụ tài nguyên nếu body không bị chặn ở tầng trước. Trong hệ thống nhiều thuật toán, một mật khẩu dài hợp lệ theo Argon2id có thể gặp vấn đề tương thích với một số phiên bản bcrypt; cần xử lý theo chính sách và kế hoạch nâng cấp đã định, không cắt đầu vào một cách lặng lẽ.

## 6. Ví dụ Python: kiểm tra payload mà không làm biến đổi mật khẩu

Đoạn mã dưới đây mô phỏng lớp nhận request **sau khi JSON đã được parse**, không thay thế kiểm soát HTTP body, content-type, TLS hay schema của framework. Ngưỡng kích thước chỉ là **ví dụ để học**. Việc lựa chọn giới hạn cho hệ thống thật cần kiểm tra tương thích với các mật khẩu đã lưu và các phiên bản client.

```python
class InputFormatError(ValueError):
    pass


MAX_ACCOUNT_BYTES = 320   # Giá trị minh họa, không phải giới hạn email chuẩn.
MAX_PASSWORD_BYTES = 1024  # Giới hạn sản phẩm minh họa, đủ rộng cho passphrase.


def validate_login_payload(payload: object) -> tuple[str, str]:
    if type(payload) is not dict:
        raise InputFormatError("Invalid request shape")

    # Hai trường bắt buộc; quy tắc cho phép thêm trường tùy API.
    account = payload.get("account")
    password = payload.get("password")

    if type(account) is not str or type(password) is not str:
        raise InputFormatError("Invalid field type")

    try:
        account_bytes = account.encode("utf-8", errors="strict")
        password_bytes = password.encode("utf-8", errors="strict")
    except UnicodeEncodeError:
        raise InputFormatError("Invalid text encoding") from None

    if not account_bytes or len(account_bytes) > MAX_ACCOUNT_BYTES:
        raise InputFormatError("Invalid account size")

    if len(password_bytes) > MAX_PASSWORD_BYTES:
        raise InputFormatError("Password exceeds size limit")

    # Không strip(), lower(), tự đổi Unicode hoặc cắt password.
    # Hàm lookup account có thể xử lý định danh theo chính sách riêng.
    return account, password


value = {
    "account": "member@example.test",
    "password": "  có dấu và 🔐  ",
}
account, password = validate_login_payload(value)
assert password == value["password"]  # Giữ nguyên khoảng trắng và Unicode
```

Một số lựa chọn trong ví dụ cần được phân biệt:

- `type(password) is str` loại cả boolean, số, danh sách và đối tượng lồng nhau; không ép kiểu tự động.
- `encode("utf-8", errors="strict")` phát hiện chuỗi không thể biểu diễn đúng bằng UTF-8 (chẳng hạn surrogate đứng lẻ trong một số trường hợp parser).
- `len(password_bytes)` đo **byte UTF-8**, không phải số đơn vị hiển thị. Phần `password` trả về **vẫn nguyên văn**.
- Không có điều kiện **độ dài tối thiểu** tại đăng nhập trong ví dụ. Việc chặn mật khẩu yếu thuộc quy trình tạo/đổi và xử lý migration, không phải lý do mặc nhiên từ chối mọi mật khẩu lịch sử.
- Code chưa kiểm tra định dạng email hoặc account canonicalization; đó là quy tắc khác, tùy hệ thống.

**Không trả các thông báo chi tiết ở ví dụ ra trực tiếp cho người dùng** nếu chúng có thể lộ hành vi nội bộ. Endpoint có thể phân biệt lỗi request sai schema và thông tin xác thực không đúng ở mức HTTP theo thiết kế API, nhưng mọi phản hồi về việc tài khoản có tồn tại, bị khóa hoặc mật khẩu đúng/sai cần được cân nhắc để tránh enumeration.

## 7. Kiểm tra định dạng password hash record trước KDF

Ngoài dữ liệu nhập của người dùng, một phần rất quan trọng của “kiểm tra đầu vào” là **record xác minh đã lưu**. Record có thể tự mô tả thuật toán và chi phí, ví dụ:

```text
$argon2id$v=19$m=65536,t=3,p=1$<salt_b64>$<hash_b64>
```

Đây là mẫu cấu trúc **không phải hash hợp lệ**; dấu ngoặc nhọn chỉ giữ chỗ. Verifier phải nhận diện format và giới hạn mọi giá trị có thể ảnh hưởng đến tính toán.

| Định dạng | Các trường phải được kiểm soát | Rủi ro khi thiếu kiểm tra |
| --- | --- | --- |
| **Argon2id PHC** | Tên biến thể, `v`, `m,t,p`, salt, tag và chiều dài dữ liệu. | `m` quá lớn có thể gây cấp phát RAM ngoài ngân sách; `t` cao gây chờ lâu. |
| **bcrypt MCF** | Prefix biến thể, cost hợp lệ, encoding salt/hash. | Cost quá lớn gây tiêu thụ CPU; parser sai prefix gây lỗi tương thích. |
| **scrypt record** | Scheme/schema, `N,r,p`, salt, `dklen`, digest. | Tham số có thể buộc CPU/RAM chạy quá tải. |
| **PBKDF2-HMAC record** | PRF, iterations, salt, `dklen`, digest. | Iteration count cực lớn có thể làm cạn CPU; nhầm SHA-256 với SHA-512 dẫn đến kết quả sai. |

Không xem record từ DB là “luôn đúng” chỉ vì nó được tạo bởi ứng dụng: quá trình migration, thao tác thủ công, sự cố dữ liệu hoặc kẻ tấn công sửa DB đều có thể tạo dữ liệu không hợp lệ.

### Các nguyên tắc bắt buộc tại ranh giới record

1. **Giới hạn chiều dài record trước parse**, không nhận chuỗi nhiều megabyte chỉ vì cột database dùng `TEXT`.
2. **Allowlist thuật toán và phiên bản** còn được phép xác minh. Record không nhận diện được phải **fail closed**, không fallback sang MD5, SHA-1 hay SHA-256 nhanh.
3. **Giới hạn tham số chi phí trước khi chạy KDF**: chỉ cho phép các profile đã được phê duyệt hoặc một miền giới hạn rõ ràng có lưu lịch sử cấu hình.
4. **Kiểm tra cách mã hóa và kích thước salt/hash** theo định dạng và thư viện; Base64 lỗi không được biến thành byte im lặng.
5. **Xác minh bằng cấu hình của record cũ**, không bằng cấu hình dùng để tạo record mới. Các profile cũ hợp lệ phải tiếp tục được đọc trong giai đoạn migration.
6. **Phân loại lỗi nội bộ**: record sai cấu trúc/chi phí khác với mật khẩu không khớp, dù client có thể nhận thông báo chung.

Nếu validator chỉ cho phép profile mới, nó có thể làm những tài khoản còn hash cũ bị từ chối. Vì vậy allowlist cần bao gồm **những cấu hình legacy đã được kiểm chứng**, đồng thời có kế hoạch rehash hoặc đặt lại mật khẩu cho tài khoản không còn được hỗ trợ.

## 8. Ví dụ: preflight Argon2id record trước khi xác minh

Với hệ thống mới hỗ trợ Argon2id, API cấp cao `argon2-cffi` có thể quản lý salt và tham số từ chuỗi PHC. Đoạn mã sau minh họa một **validator có chủ đích rất hẹp**: chỉ nhận Argon2id v=19, salt 16 byte, tag 32 byte và hai profile minh họa.

```python
import re

from argon2 import PasswordHasher, exceptions
from argon2.low_level import Type

CURRENT = (65536, 3, 1)  # memory KiB, time, parallelism (demo)
ALLOWED_COSTS = {
    (32768, 2, 1),  # Legacy profile minh họa
    CURRENT,
}

# Định dạng PHC cụ thể của ứng dụng demo:
# salt 16 byte -> 22 ký tự Base64 không đệm
# hash 32 byte -> 43 ký tự Base64 không đệm
PHC_FORMAT = re.compile(
    r"\A\$argon2id\$v=19\$m=([0-9]{1,7}),t=([0-9]{1,3}),"
    r"p=([0-9]{1,3})\$([A-Za-z0-9+/]{22})\$([A-Za-z0-9+/]{43})\Z"
)

hasher = PasswordHasher(
    type=Type.ID,
    memory_cost=CURRENT[0],
    time_cost=CURRENT[1],
    parallelism=CURRENT[2],
    salt_len=16,
    hash_len=32,
)


def valid_argon2id_record(stored_hash: object) -> bool:
    if type(stored_hash) is not str or len(stored_hash) > 256:
        return False
    match = PHC_FORMAT.fullmatch(stored_hash)
    if match is None:
        return False
    params = tuple(int(v) for v in match.group(1, 2, 3))
    return params in ALLOWED_COSTS


def verify_argon2id(password: str, stored_hash: str) -> bool:
    # Không chạy KDF nếu record không thuộc những profile cho phép.
    if not valid_argon2id_record(stored_hash):
        return False
    try:
        # Salt và cost được lấy từ bản ghi cũ, không sinh salt mới.
        return hasher.verify(stored_hash, password)
    except (exceptions.VerificationError, exceptions.InvalidHashError):
        return False


demo_hash = hasher.hash("  password-minh-hoa  ")
assert valid_argon2id_record(demo_hash)
assert verify_argon2id("  password-minh-hoa  ", demo_hash)
assert not verify_argon2id("password-minh-hoa", demo_hash)
```

**Giới hạn của ví dụ:**

- Regex không phải parser PHC tổng quát: thứ tự tham số, độ dài salt/tag hoặc phiên bản khác dù hợp lệ với thư viện khác có thể bị từ chối. Trong production, hãy dùng parser đáng tin, các profile hợp lệ của chính ứng dụng và kiểm thử tương thích.
- Regex chỉ sàng lọc cấu trúc; `verify` của thư viện vẫn phải xử lý một chuỗi mã hóa sai nội dung. Các lỗi hạ tầng (hết RAM, lỗi native runtime) phải được phân loại riêng, **không được mặc nhiên xem như mật khẩu sai**.
- `hasher.hash` **chỉ dùng khi tạo hash mới** hoặc rehash sau khi xác minh đúng. Không gọi `hash(password_vua_nhap)` rồi so chuỗi mới với hash cũ: salt mới sẽ tạo chuỗi khác.
- Ví dụ chưa có rate limit, giới hạn tác vụ KDF đồng thời, lookup account, xử lý account không tồn tại hay MFA. Những lớp này phải có trong dịch vụ thật.

## 9. Xác minh không được biến thành bước “sửa” mật khẩu

Một vấn đề thường gặp là code kiểm tra định dạng vô tình **thay đổi dữ liệu trước khi đối chiếu**:

```python
# SAI nếu hệ thống đặt mật khẩu giữ nguyên khoảng trắng:
candidate = raw_password.strip().lower()

# ĐÚNG theo chính sách giữ nguyên biểu diễn:
candidate = raw_password
# Đưa candidate vào verifier sau khi đã kiểm tra kiểu/UTF-8/giới hạn.
```

Đối với password hash, **khớp đúng byte theo chính sách đã thống nhất** quan trọng hơn ý định “làm sạch” văn bản. Nếu tài khoản được tạo bằng mật khẩu có dấu cách, dùng lowercase lúc verify sẽ khiến tài khoản không thể truy cập hoặc có thể vô tình chấp nhận một biến thể khác.

Không được áp dụng một bộ lọc XSS/SQL injection lên mật khẩu theo cách **xóa hoặc thay thế ký tự trong giá trị bí mật**. Phòng chống SQL injection thuộc tầng truy vấn tham số hóa, còn XSS thuộc cách xuất dữ liệu ra HTML/JS; chúng không yêu cầu chỉnh sửa mật khẩu trước KDF. Phải tránh đặt mật khẩu vào HTML, log hoặc SQL string ghép tay ngay từ đầu.

## 10. Ranh giới giữa đăng ký, đổi mật khẩu và đăng nhập

Các luồng có một số điều kiện chung nhưng mục đích kiểm tra khác nhau:

| Luồng | Kiểm tra định dạng | Kiểm tra chính sách mật khẩu | Tạo hoặc đọc hash |
| --- | --- | --- | --- |
| **Đăng ký** | Kiểu, mã hóa, giới hạn tài nguyên. | Kiểm tra độ dài/mật khẩu phổ biến hoặc đã rò rỉ theo chính sách hiện hành. | Sinh salt mới, băm bằng KDF/cost hiện hành. |
| **Đăng nhập** | Kiểu, mã hóa, giới hạn tài nguyên mà vẫn chấp nhận mật khẩu hợp lệ lịch sử. | **Không tự ý áp chính sách tạo mới** làm mật khẩu cũ không thể verify. | Đọc record cũ; xác minh với salt/cost cũ. |
| **Đổi mật khẩu** | Kiểm tra cả mật khẩu hiện tại (nếu cần) và mật khẩu mới. | Mật khẩu mới theo chính sách hiện hành; không log giá trị cũ/mới. | Verify cũ rồi tạo hash mới với salt mới. |
| **Đặt lại mật khẩu** | Kiểm tra form và token khôi phục, mật khẩu mới. | Mật khẩu mới theo chính sách hiện hành. | Tạo hash mới với salt mới sau khi token/quy trình được xác thực. |
| **Rehash sau đăng nhập đúng** | Không cần biến đổi lại mật khẩu đầu vào. | Không tự động thay đổi mật khẩu người dùng. | Tạo hash mới với cost mới và salt mới; ghi có điều kiện. |

### Di chuyển quy tắc encoding hoặc thuật toán

Nếu hệ thống trước đây dùng một cách biểu diễn mật khẩu khác, không thay verifier cũ bằng quy tắc mới một cách đột ngột. Cần:

1. Biết chính xác quy tắc cũ đã dùng trong quá trình tạo hash, bao gồm encoding và normalization (nếu có).
2. Chỉ chấp nhận những record/phiên bản cũ nằm trong **lộ trình hỗ trợ được phê duyệt**.
3. Verify mật khẩu theo quy tắc **ứng với record cũ**.
4. Sau khi xác minh đúng, tạo hash mới bằng KDF và quy tắc hiện hành, với **salt mới**.
5. Cập nhật record theo phiên bản/hash cũ để tránh ghi đè thao tác đổi mật khẩu diễn ra đồng thời.

Không thể tái tạo password hash của **mật khẩu gốc** chỉ từ một digest cũ nếu không biết mật khẩu. Những account không còn xác minh được phải theo quy trình khôi phục/đặt lại mật khẩu an toàn, không fallback sang phép hash yếu.

## 11. Đầu vào không hợp lệ và an toàn của phản hồi đăng nhập

**Một request sai cấu trúc không giống một mật khẩu sai.** Tuy nhiên, cách phản hồi cũng phải tránh tiết lộ trạng thái account:

- **Sai cấu trúc:** body không phải JSON hợp lệ, mật khẩu không phải string hoặc vượt giới hạn. API có thể dùng lỗi request phù hợp (ví dụ 400) theo hợp đồng công khai, độc lập với việc account có tồn tại hay không.
- **Mật khẩu không khớp:** trả thông báo chung, tránh phân biệt “tên đăng nhập không tồn tại” với “mật khẩu sai” qua nội dung thông báo.
- **Record không được hỗ trợ hoặc bị hỏng:** từ chối an toàn và ghi lỗi nội bộ để điều tra; không công bố thuật toán hoặc nội dung record cho client.
- **Không đủ tài nguyên để verify:** sử dụng giới hạn KDF đồng thời, backpressure/timeout và cơ chế phản hồi phù hợp; không tự ghi nhận tất cả như người dùng nhập sai mật khẩu.

Không có nghĩa mọi nhánh phải có thời gian xử lý **bằng nhau tuyệt đối**. Mục tiêu là giảm các khác biệt có thể khai thác để dò account, nhất là giữa account tồn tại và không tồn tại. Nếu sử dụng **dummy hash** cho account không tồn tại để giảm timing signal, phép KDF giả cũng cần nằm trong ngân sách CPU/RAM và rate limit.

Ngay cả khi record có định dạng hợp lệ và mật khẩu khớp, hệ thống vẫn phải kiểm tra **trạng thái tài khoản, MFA, rủi ro đăng nhập và chính sách phiên** trước khi cấp quyền truy cập.

### Giới hạn tải đối với thuật toán tốn tài nguyên

Argon2id và scrypt có thể yêu cầu bộ nhớ lớn cho mỗi phép verify; PBKDF2-HMAC và bcrypt chủ yếu làm tăng công việc tính toán. Nếu một request chứa record cost rất cao, hoặc một bot gửi nhiều request sai liên tục, hệ thống có thể cạn CPU/RAM:

```text
Body size limit
     -> schema/type/UTF-8/size validation
     -> account lookup
     -> record format/cost allowlist
     -> rate limit + concurrency budget
     -> KDF verify
     -> account policy + MFA
```

Trình tự thực tế có thể áp dụng **rate limit trước và sau lookup** theo thiết kế; không để sơ đồ này ngụ ý rằng chỉ rate limit ở ngay trước KDF là đủ. Rate limit giúp giảm thử đoán **trực tuyến**, còn salt và password KDF có chi phí thích hợp giúp chống **dò đoán ngoại tuyến** sau khi hash bị lộ.

## 12. Bảng lỗi thường gặp

| Lỗi | Vì sao nguy hiểm hoặc gây sai xác minh? | Cách xử lý phù hợp |
| --- | --- | --- |
| `password = str(payload["password"])` cho mọi kiểu | `null`, số, mảng hoặc object có thể thành mật khẩu giả không mong muốn. | Yêu cầu đúng kiểu string; reject dữ liệu sai cấu trúc. |
| `trim()`/`strip()` mật khẩu trước verify | Làm mất khoảng trắng hợp lệ, tạo nguy cơ lệch với lúc tạo hash. | Giữ nguyên biểu diễn theo chính sách đã dùng khi hash. |
| Tự lowercase hoặc loại dấu Unicode | Các mật khẩu khác nhau bị biến thành một giá trị hoặc mật khẩu cũ không khớp. | Không chỉnh sửa tùy ý; version hóa quy tắc normalization nếu cần. |
| Dùng `len(str)` như thể luôn là số byte | Sai với UTF-8, emoji, dấu kết hợp và một số giới hạn bcrypt. | Hiểu byte/code point/UTF-16; đo đúng đơn vị được áp dụng. |
| Cắt im lặng password để vừa giới hạn | Mất dữ liệu xác thực, có thể tạo nhiều password tương đương. | Từ chối đầu vào vượt ngưỡng hoặc xử lý tương thích theo chính sách cũ. |
| Chỉ validate dữ liệu ở JavaScript client | Client có thể bị bỏ qua hoặc gửi API trực tiếp. | Validate bắt buộc ở server; client check chỉ cải thiện UX. |
| Không giới hạn body trước parse | Request rất lớn vẫn tiêu thụ tài nguyên trước bước kiểm tra trường. | Giới hạn tại gateway/web server và framework. |
| Không kiểm tra tham số của hash lưu | `m/t/p`, `N/r/p` hoặc iterations quá lớn có thể tạo DoS. | Kiểm tra record và profile được phê duyệt trước KDF. |
| Chỉ cho phép cost hiện hành khi verify | Account có hash cũ hợp lệ bị khóa ngoài. | Hỗ trợ legacy profile được xác minh và rehash sau thành công. |
| Không nhận diện thuật toán thì fallback SHA-256 | Mở đường hạ cấp và sai ngữ nghĩa xác minh. | Fail closed; không suy từ độ dài digest. |
| Hash lại password lúc login bằng salt mới rồi so chuỗi | Hai chuỗi thường khác nhau dù mật khẩu đúng. | Dùng `verify` với hash/salt/cost đã lưu. |
| Ghi password hoặc raw body vào log lỗi validation | Lộ bí mật ngoài kho hash, tăng bề mặt tấn công. | Log loại lỗi/ID sự kiện an toàn, không log trường password. |

## 13. Tình huống thực hành

**Tình huống A — Người dùng nhập mật khẩu có khoảng trắng.** Tài khoản được tạo với mật khẩu `" secret "`; bản web mới gọi `trim()` trước khi gửi request.

*Phân tích:* Client gửi `"secret"` thay vì mật khẩu thực. Dù backend xác minh đúng chuẩn, kết quả vẫn sai vì client đã thay đổi đầu vào. Cần giữ nguyên giá trị mật khẩu từ form đến verifier; kiểm thử đăng nhập bằng giá trị có khoảng trắng đầu/cuối.

**Tình huống B — API nhận JSON có `password` là mảng.** Một middleware tự động chuyển mọi giá trị sang string để “tránh lỗi type”.

*Phân tích:* Đây là hợp đồng đầu vào không an toàn và không nhất quán giữa các môi trường. Phải từ chối mật khẩu không phải string; không serialize mảng thành một giá trị mật khẩu mới.

**Tình huống C — Nâng work factor rồi người dùng cũ không thể đăng nhập.** Verifier chỉ chấp nhận Argon2id `m=65536,t=3,p=1`, nhưng nhiều tài khoản được tạo bằng profile cũ `m=32768,t=2,p=1`.

*Phân tích:* Profile cũ đã được phê duyệt cần còn trong allowlist trong giai đoạn chuyển tiếp. Verify bằng salt và tham số của record cũ; khi mật khẩu đúng, tạo hash mới với cost hiện hành/salt mới và cập nhật có điều kiện.

**Tình huống D — Dữ liệu DB bị sửa thành `m=999999999`.** Backend đưa chuỗi Argon2id thẳng vào thư viện không có bước kiểm tra resource limit.

*Phân tích:* Đây là rủi ro từ chối dịch vụ, không phải sự cố “mật khẩu khó”. Cần giới hạn format, cost, số phép KDF chạy đồng thời, timeout và theo dõi lỗi record; không để dữ liệu lưu quyết định cấp phát tài nguyên không giới hạn.

**Tình huống E — Một mật khẩu Unicode bị lỗi sau migration.** Ứng dụng cũ đã hash byte UTF-8 nguyên trạng, ứng dụng mới tự dùng NFC trước mọi phép verify.

*Phân tích:* Một số chuỗi Unicode có hiển thị tương tự nhưng byte khác nhau. Không được đổi quy tắc với record cũ. Cần phiên bản hóa chính sách biểu diễn, verify đúng quy tắc của record và rehash sau khi xác minh thành công.

### Checklist kiểm tra định dạng đầu vào

- [ ] Bảo vệ endpoint bằng TLS, giới hạn body trước parse và áp dụng schema rõ ràng.
- [ ] Server yêu cầu `password` đúng kiểu chuỗi; không ép `null`, số, bool, mảng hoặc object.
- [ ] Kiểm tra khả năng mã hóa UTF-8, giới hạn chiều dài byte hợp lý trước KDF.
- [ ] Không tự `trim`, lowercase, bỏ dấu, normalize hoặc cắt mật khẩu trái với chính sách đã dùng khi tạo hash.
- [ ] Quản lý quy tắc định danh tài khoản **tách riêng** quy tắc biểu diễn mật khẩu.
- [ ] Không áp chính sách mật khẩu **mới** để loại mật khẩu cũ hợp lệ ngay tại bước đăng nhập.
- [ ] Kiểm tra độ dài, thuật toán, phiên bản, salt, tag và work factor của hash record trước khi chạy KDF.
- [ ] Duy trì các profile legacy được hỗ trợ; không fallback sang thuật toán yếu khi gặp record lạ.
- [ ] Verify bằng **salt/cost cũ**; tạo salt mới chỉ khi tạo hash mới hoặc rehash sau mật khẩu đúng.
- [ ] Phân biệt lỗi dữ liệu và lỗi tài nguyên trong quan sát nội bộ, hạn chế lộ thông tin account ở phản hồi.
- [ ] Không log mật khẩu/raw body/pepper/hash đầy đủ; dùng truy vấn tham số hóa và kiểm soát quyền DB.
- [ ] Có rate limit, giới hạn KDF đồng thời, MFA, kiểm tra trạng thái tài khoản và quản lý phiên.
- [ ] Kiểm thử chuỗi rỗng (nếu có legacy), khoảng trắng, emoji, Unicode kết hợp, sai kiểu JSON, quá dài và hash hỏng.

## 14. Ghi nhớ

**Kiểm tra định dạng đầu vào khi xác minh mật khẩu có hai mục tiêu đồng thời:** từ chối những dữ liệu không hợp lệ hoặc vượt ngân sách xử lý và **giữ nguyên chính xác giá trị mật khẩu theo quy tắc đã được dùng để tạo hash**. Các phép biến đổi thuận tiện như `trim`, lowercase hay chuẩn hóa Unicode không kiểm soát có thể làm thay đổi bí mật hoặc khiến người dùng cũ mất quyền đăng nhập.

Mặt khác, password hash record phải được kiểm tra thuật toán, phiên bản, salt và giới hạn work factor **trước khi chạy KDF**. Khi record hợp lệ, xác minh bằng đúng tham số cũ, rồi mới cân nhắc rehash với cost/salt mới. Kiểm tra định dạng chỉ là một phần của hệ thống: salt, Argon2id/bcrypt/scrypt/PBKDF2 phù hợp, rate limit, MFA và bảo vệ dữ liệu xác thực vẫn cần được triển khai đồng thời.

### Tài liệu tham khảo

- OWASP, [Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html) — kiểm soát xác thực, thông báo lỗi và bảo vệ đăng nhập.
- OWASP, [Input Validation Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Input_Validation_Cheat_Sheet.html) — phân biệt kiểu, schema và giới hạn đầu vào.
- OWASP, [Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html) — password KDF, salt, tham số, chi phí và nâng cấp hash.
- NIST, [SP 800-63B: Digital Identity Guidelines](https://pages.nist.gov/800-63-4/sp800-63b.html) — xác minh mật khẩu, giới hạn và xử lý bí mật xác thực.
- RFC 9106, [Argon2 Memory-Hard Function](https://www.rfc-editor.org/rfc/rfc9106) — tham số và phiên bản Argon2.
- [argon2-cffi documentation](https://argon2-cffi.readthedocs.io/) — `PasswordHasher.verify` và cấu trúc Argon2id hash.
