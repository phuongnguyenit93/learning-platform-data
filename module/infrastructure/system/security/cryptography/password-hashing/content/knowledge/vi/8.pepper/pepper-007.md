# Pepper trong hệ thống nhiều node

## 1. Mục tiêu: một bí mật chung, nhiều nơi xử lý đăng nhập

Trong module **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING**, mục tiêu xuyên suốt là lưu và xác minh mật khẩu an toàn khi đối mặt nguy cơ **dò đoán ngoại tuyến**, phân biệt password hashing với mã hóa thông thường, so sánh Argon2id, bcrypt, scrypt và PBKDF2, thực hành salt, chi phí tính toán, nâng cấp hash và bảo vệ luồng đăng nhập. Chủ đề **Pepper trong hệ thống nhiều node** bổ sung câu hỏi vận hành: *nhiều máy chủ xác thực cùng một tài khoản bằng cách nào khi cần dùng một bí mật pepper mà cơ sở dữ liệu không được nắm giữ?*

Giả sử dịch vụ có ba node `auth-a`, `auth-b`, `auth-c` sau load balancer. Người dùng đăng ký qua `auth-a`, đăng nhập sau đó có thể đến `auth-c`. Nếu mỗi node có một pepper khác nhau nhưng tất cả dùng chung bảng hash, phép xác minh sẽ thất bại ngẫu nhiên tùy node nhận request. Nếu pepper được lưu ngay trong DB cạnh hash, việc đánh cắp DB đồng thời lấy được pepper sẽ làm mất lợi ích bổ sung mà pepper được kỳ vọng mang lại.

Một thiết kế hợp lý cần đạt đồng thời các yêu cầu:

1. **Nhất quán:** mọi node phục vụ đăng nhập đều xác minh được bản ghi được tạo bởi bất kỳ node nào đang hoạt động.
2. **Cô lập bí mật:** pepper nằm ngoài DB hash, image/container, repository và log; mỗi node chỉ nhận quyền dùng những phiên bản pepper cần thiết.
3. **Nâng cấp được:** triển khai node không đồng thời, đổi phiên bản pepper và tăng cost KDF mà không làm tài khoản bị khóa bất ngờ.
4. **Thất bại an toàn:** khi kho bí mật hoặc HSM không khả dụng, dịch vụ không bỏ qua pepper, không tự hạ thuật toán hoặc cấp phiên chưa xác minh.
5. **Có thể quan sát và khôi phục:** biết lúc nào cần rehash, tài khoản còn dùng phiên bản cũ, chi phí KDF/KMS và quy trình ứng phó khi pepper bị lộ hoặc mất.

Pepper là **biện pháp phòng vệ bổ sung**, không phải yêu cầu bắt buộc cho mọi dịch vụ. Hệ thống không nên triển khai pepper nếu không có năng lực quản lý, phân phối, luân chuyển và khôi phục bí mật tương xứng.

## 2. Pepper khác salt và khác khóa mã hóa như thế nào?

**Salt** được tạo ngẫu nhiên **riêng cho từng lần hash** và có thể công khai. Nó thường nằm ngay trong chuỗi hash, giúp những tài khoản dùng cùng mật khẩu có hash khác nhau và ngăn dùng chung bảng hash tính sẵn. Khi cần xác minh, thư viện đọc lại salt đã lưu.

**Pepper** là một **bí mật bổ sung**, thường dùng chung theo phiên bản khóa cho một nhóm tài khoản hoặc toàn dịch vụ. Nó phải được giữ **tách khỏi cơ sở dữ liệu lưu hash**, ví dụ bằng secret manager, KMS hoặc HSM. Trong thiết kế sử dụng pepper, việc xác minh cần có cả mật khẩu người dùng cung cấp lẫn quyền sử dụng phiên bản pepper tương ứng.

| Thuộc tính | Salt | Pepper |
| --- | --- | --- |
| Cần giữ bí mật | Không | Có |
| Phạm vi | Riêng từng hash, sinh mới | Một khóa dùng theo chính sách và phiên bản |
| Vị trí lưu | Trong chuỗi hash hoặc trường dữ liệu liên quan | Kho bí mật/HSM, tách khỏi DB |
| Tác dụng chính | Hạn chế hash trùng và phép tính dùng chung giữa các salt | Tạo thêm rào cản khi **chỉ DB hash bị đánh cắp** |
| Khi rehash | Sinh salt mới | Chọn phiên bản pepper theo chính sách hiện hành |
| Khi mất | Đã lưu cùng hash nên vẫn xác minh được | Có thể khiến tài khoản không thể xác minh cho đến khi khôi phục khóa hoặc đặt lại mật khẩu |
| Khi bị lộ | Không phải sự cố “lộ khóa salt” | Là sự cố bí mật; đánh giá phạm vi và luân chuyển |

Pepper cũng **không phải khóa giải mã mật khẩu**. Password hashing không lưu dạng mật khẩu có thể giải mã. Pepper có thể được dùng làm khóa HMAC hoặc tham gia một cơ chế peppering được thiết kế rõ ràng; nó không biến hash thành dữ liệu mã hóa đối xứng.

### Pepper bảo vệ điều gì?

Pepper có lợi khi kẻ tấn công **đọc được DB hash nhưng không có pepper**. Khi thiết kế đúng, bản sao DB một mình chưa đủ để họ tự kiểm tra ứng viên mật khẩu ngoại tuyến.

Nếu máy chủ ứng dụng, kho bí mật hoặc đường sử dụng HSM cũng bị chiếm, kẻ tấn công có thể lấy hoặc lạm dụng pepper. Pepper không ngăn phishing, malware, lộ phiên, credential stuffing qua API, và không thay thế mật khẩu khó đoán hay MFA/passkeys. Vì thế phải phân biệt rõ **ranh giới tin cậy** của DB, node xác thực và hệ thống quản lý khóa.

## 3. Kiến trúc nhiều node: ai được giữ và sử dụng pepper?

Một mẫu kiến trúc điển hình:

```mermaid
flowchart TD
    U["Người dùng"] --> LB["Load balancer / API gateway"]
    LB --> A["Auth node A"]
    LB --> B["Auth node B"]
    LB --> C["Auth node C"]
    A --> DB[("DB: PHC hash + pepper_key_id")]
    B --> DB
    C --> DB
    A --> S["Secret manager / KMS / HSM"]
    B --> S
    C --> S
```

Các node đọc cùng định dạng bản ghi và sử dụng **cùng phiên bản pepper ứng với tài khoản**, theo quyền được cấp qua danh tính dịch vụ. Không nhân bản pepper bằng tay vào DB, mã nguồn hay tệp cấu hình được commit. Load balancer không cần biết nội dung pepper.

### 3.1. Ba cách tiếp cận phân phối

| Cách tiếp cận | Hoạt động | Ưu điểm | Rủi ro / điều kiện |
| --- | --- | --- | --- |
| Secret manager cấp khóa cho node | Node được ủy quyền lấy phiên bản pepper về bộ nhớ tiến trình qua kết nối bảo mật | HMAC tại node, độ trễ thấp khi có cache | Node bị chiếm có thể làm lộ khóa trong bộ nhớ; phải giới hạn quyền và vòng đời cache |
| KMS/HSM **thực hiện MAC thay cho node** | Node gửi dữ liệu cần MAC vào dịch vụ khóa; khóa không xuất khỏi vùng được bảo vệ | Giảm khả năng rò rỉ raw key sang node | Tăng độ trễ, phụ thuộc mạng, quota/chi phí; mật khẩu đi qua thêm ranh giới cần bảo vệ |
| Dịch vụ xác thực tập trung | Các node ứng dụng gọi một dịch vụ xác thực giữ quyền sử dụng pepper | Thu hẹp số thành phần được phép truy cập khóa | Dịch vụ trung tâm thành phụ thuộc quan trọng; cần HA, giới hạn tải và cô lập luồng dữ liệu |

Không có phương án nào tự động “an toàn nhất” trong mọi bối cảnh. Nếu cấp key bytes về node, phải coi máy chủ đó là thành phần nhạy cảm; nếu dùng HSM thực hiện HMAC, phải bảo vệ kênh truyền và kiểm soát số lượng lời gọi. Hệ thống cần cân nhắc **khả năng sẵn sàng, độ trễ và mô hình đe dọa**.

### 3.2. Quyền truy cập bí mật của node

- Dùng **workload identity** hoặc danh tính máy chủ riêng cho từng dịch vụ/môi trường. Node production không mặc nhiên được đọc pepper của staging.
- Chỉ cho phép đọc hoặc gọi thao tác MAC đối với **các phiên bản khóa được duyệt**; tách quyền quản trị/luân chuyển khóa khỏi quyền xác minh.
- Truyền dữ liệu qua TLS và xác thực dịch vụ; dùng biện pháp bảo vệ nội bộ bổ sung theo hạ tầng.
- Tránh đưa raw pepper vào container image, image layer, biến môi trường bị log ra, lệnh command line, cấu hình public hoặc bản sao lưu DB.
- Không ghi raw pepper, mật khẩu, HMAC đầu vào/đầu ra, toàn bộ hash hoặc token xác thực vào log, trace, crash report hay analytics.

Nếu khóa nằm trong RAM của worker, giới hạn quyền truy cập hệ điều hành, core dump và phạm vi tiến trình. Với runtime quản lý bộ nhớ, việc xóa hoàn toàn mọi bản sao bí mật khỏi RAM thường **không thể được bảo đảm**; cần thừa nhận giới hạn và dựa vào cô lập tiến trình, kiểm soát truy cập, vòng đời ngắn và cập nhật bảo mật.

## 4. Thiết kế thuật toán: pepper phải thực sự chặn thử ngoại tuyến bằng DB đơn lẻ

Một thiết kế có thể đánh giá cho ứng dụng mới là dùng **HMAC có khóa pepper trước KDF**:

```text
input       = UTF8(password)        # theo chính sách chuẩn hóa nhất quán
intermediate = HMAC-SHA256(key=pepper, message=input)
encoded     = Base64(intermediate)   # biểu diễn ổn định, không phải mã hóa bí mật
stored_hash = Argon2id(encoded, random_salt, cost)

DB lưu: pepper_key_id + stored_hash
Kho bí mật lưu: key bytes hoặc khả năng thực hiện HMAC bằng pepper_key_id
```

Salt vẫn được Argon2id sinh **ngẫu nhiên cho từng hash**. Bản ghi ở DB chỉ có PHC string của **giá trị đã qua HMAC với pepper**; nó không chứa khóa pepper. Người đánh cắp DB không thể đơn giản tính Argon2id trên mật khẩu ứng viên mà không biết đầu ra HMAC tương ứng.

Đây là **một thiết kế minh họa có chủ đích**, không phải lời khuyên tự phát minh thuật toán mật mã. Khi đưa vào sản xuất, chọn thư viện/KMS hỗ trợ primitives đã được chuẩn hóa, lập tài liệu chính xác cách mã hóa đầu vào, định dạng lưu, phiên bản khóa, kiểm tra thông số và có đánh giá bảo mật. Đặc biệt, không thay Argon2id bằng SHA-256 trực tiếp.

### 4.1. Cẩn trọng với phương án post-hash pepper

Một số hệ thống dùng `HMAC(pepper, KDF(password, salt))` thay vì HMAC trước KDF. Điều quan trọng là **không lưu cùng lúc kết quả KDF thô và giá trị HMAC bảo vệ nó trong DB**:

```text
KHÔNG ĐẠT mục tiêu bảo vệ DB-only:
  DB lưu raw_kdf = KDF(password, salt)
  DB lưu tag = HMAC(pepper, raw_kdf)
```

Khi DB vẫn chứa `raw_kdf`, kẻ tấn công có thể dùng chính `raw_kdf` để thử đoán mật khẩu ngoại tuyến mà không cần pepper. Cơ chế post-hash chỉ có ý nghĩa chống đoán với DB đơn lẻ nếu DB **không cung cấp một verifier độc lập không cần pepper**. Cần lưu salt/cost/phiên bản theo cách cho phép tính lại khi xác minh mà không làm lộ giá trị KDF thô; chọn scheme và thư viện được đánh giá kỹ lưỡng.

Không tự nối pepper vào password tùy tiện (`password + pepper`) rồi giả định mọi thư viện xử lý byte, giới hạn độ dài hay Unicode giống nhau. Đặc biệt với **bcrypt**, có các giới hạn đầu vào theo byte ở nhiều cách triển khai; cần kiểm tra trước khi xây cơ chế pre-hash hoặc di trú. Ví dụ trong bài dùng Argon2id để không phụ thuộc hành vi cắt đầu vào của bcrypt.

### 4.2. Salt và cost vẫn là yêu cầu độc lập

HMAC với pepper không biến mật khẩu yếu thành mạnh. Nếu pepper bị lộ, hash vẫn cần **salt riêng** để tránh phép tính dùng chung và **cost KDF đủ cao** để làm mỗi lần đoán tốn tài nguyên. Với Argon2id, `memory_cost`, `time_cost` và `parallelism` phải được benchmark trên hạ tầng nhiều node. scrypt, bcrypt, PBKDF2 có đặc điểm chi phí và ràng buộc riêng; lựa chọn theo nhu cầu kỹ thuật, chính sách và khả năng vận hành, không theo giả định pepper có thể thay thế các biện pháp đó.

## 5. Thiết kế dữ liệu: lưu tham chiếu phiên bản, không lưu khóa

Một bản ghi tối thiểu có thể là:

```sql
CREATE TABLE users (
    id BIGINT PRIMARY KEY,
    login_id VARCHAR(255) NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    pepper_key_id VARCHAR(64) NOT NULL
);
```

`password_hash` chứa chuỗi hash có thuật toán, salt và tham số. `pepper_key_id` là **định danh phiên bản**, chẳng hạn `auth-pepper-v3`, không phải pepper bytes. Biết `pepper_key_id` không được phép giúp khôi phục khóa; định danh này có thể được lưu và bảo vệ cùng dữ liệu tài khoản.

Khi xác minh, server **chỉ dùng các key ID trong allowlist do chính sách server kiểm soát**. Không để client gửi `pepper_key_id` hoặc tự chọn KDF/cost. Một cột DB không đáng tin cậy tuyệt đối: nếu key ID hỏng, không được chấp nhận giá trị mặc định yếu hoặc đi đường xác minh không dùng pepper.

Về vận hành, cần phân biệt hai thông tin:

- **Phiên bản đang dùng để tạo hash mới** (`active_key_id`): cấu hình chung, thay đổi có kiểm soát cho toàn cụm.
- **Phiên bản của hash đã lưu** (`pepper_key_id`): đọc theo bản ghi để lấy đúng khóa cũ khi xác minh.

Một bản hash cũ có thể cần pepper v1 ngay cả khi hệ thống đã chuyển sang v2. Không xóa v1 khỏi kho bí mật trước khi các tài khoản phụ thuộc đã được nâng cấp hoặc có kế hoạch reset.

## 6. Ví dụ Python: cùng logic cho mọi node

Mẫu dưới đây minh họa *pre-hash HMAC* với Argon2id và **tiêm phụ thuộc kho bí mật** vào hàm xử lý. Các node phải sử dụng cùng phiên bản code, cách chuẩn hóa và chính sách khóa. Đây là ví dụ lõi xác minh, chưa phải endpoint đăng nhập hoàn chỉnh.

```bash
pip install argon2-cffi
```

```python
import base64
import hashlib
import hmac
from collections.abc import Callable

from argon2 import PasswordHasher
from argon2.exceptions import (
    InvalidHashError,
    VerificationError,
    VerifyMismatchError,
)
from argon2.low_level import Type

# Giá trị minh họa, cần benchmark trên node thực tế.
hasher = PasswordHasher(
    type=Type.ID,
    memory_cost=65536,  # KiB = 64 MiB
    time_cost=3,
    parallelism=1,
    hash_len=32,
    salt_len=16,
)

# load_pepper do lớp secret manager/HSM adapter cung cấp.
# Bắt buộc reject key ID không được duyệt và raise lỗi khi khóa thiếu.
LoadPepper = Callable[[str], bytes]


def peppered_input(password: str, pepper: bytes) -> str:
    # Không trim, không đổi chữ thường; phải cùng chính sách Unicode.
    mac = hmac.new(
        pepper,
        password.encode("utf-8"),
        hashlib.sha256,
    ).digest()
    return base64.urlsafe_b64encode(mac).decode("ascii")


def create_hash_record(
    password: str,
    active_key_id: str,
    load_pepper: LoadPepper,
) -> tuple[str, str]:
    pepper = load_pepper(active_key_id)
    value = peppered_input(password, pepper)
    # Argon2id tự sinh salt mới và lưu metadata trong PHC string.
    return hasher.hash(value), active_key_id


def verify_and_plan_rehash(
    password: str,
    stored_phc: str,
    stored_key_id: str,
    active_key_id: str,
    load_pepper: LoadPepper,
) -> tuple[bool, tuple[str, str] | None]:
    # Nếu key ID không hợp lệ/khóa không khả dụng, load_pepper PHẢI raise.
    # Không thay lỗi hạ tầng bằng bước xác minh bỏ pepper.
    old_key = load_pepper(stored_key_id)
    try:
        hasher.verify(stored_phc, peppered_input(password, old_key))
    except (VerifyMismatchError, VerificationError, InvalidHashError):
        return False, None

    # check_needs_rehash xét tham số Argon2id, không xét pepper_key_id.
    if (
        stored_key_id != active_key_id
        or hasher.check_needs_rehash(stored_phc)
    ):
        new_phc, new_key_id = create_hash_record(
            password, active_key_id, load_pepper
        )
        return True, (new_phc, new_key_id)

    return True, None
```

Khi node A tạo `(PHC, key_id)`, node B sẽ xác minh được nếu có quyền truy cập **cùng key bytes theo `key_id`** và dùng đúng mã hóa đầu vào. `load_pepper` là ranh giới bảo mật quan trọng: cần tra cứu theo allowlist và cấp quyền qua danh tính workload, không lấy khóa từ client, DB hay biến môi trường không được kiểm soát.

**Xử lý lỗi:** Sai mật khẩu hoặc hash hỏng là thất bại xác minh; không lấy được pepper là lỗi phụ thuộc của hệ thống và phải **fail closed**, trả thông báo phù hợp cho người dùng, ghi metric/cảnh báo kỹ thuật mà không lộ bí mật. Không gom lỗi mất key vào logic “đăng nhập thất bại, hãy thử lại nhiều lần” nếu gây thêm tải hoặc che khuất sự cố.

### 6.1. Lưu rehash an toàn khi nhiều node cùng cập nhật

Sau xác minh đúng, nếu có hash mới, cập nhật **có điều kiện** để không ghi đè một lần đổi mật khẩu xảy ra đồng thời:

```sql
UPDATE users
SET password_hash = :new_phc,
    pepper_key_id = :new_key_id
WHERE id = :user_id
  AND password_hash = :old_phc
  AND pepper_key_id = :old_key_id;
```

Nếu không bản ghi nào được cập nhật, có thể đã có request khác đổi mật khẩu hoặc rehash trước đó. Đừng ghi đè mù quáng. Cần **kiểm tra lại trạng thái xác thực/phiên theo chính sách** trước khi cấp phiên từ một chứng thực đã cũ; một lần thay mật khẩu đồng thời không được biến thành đường chấp nhận mật khẩu cũ.

### 6.2. Cần kiểm thử đồng nhất giữa các node

Chuẩn hóa Unicode, chuyển thành bytes UTF-8, HMAC (thuật toán, encoding), Argon2id, salt format và mapping `pepper_key_id` phải được xác định chính xác. Chỉ cần một node tự `trim()` mật khẩu, dùng HMAC đầu vào khác hoặc tải pepper sai phiên bản là có thể khiến cùng tài khoản đăng nhập được ở node này nhưng thất bại ở node khác.

Tốt nhất dùng một thư viện hoặc package xác thực chung có version cố định cho các node, kèm kiểm thử tương thích xuyên phiên bản khi rolling deployment.

## 7. Triển khai cuốn chiếu và luân chuyển pepper

Giả sử cụm có ba node và đang tạo hash với `pepper-v1`. Muốn chuyển sang `pepper-v2` mà không làm gián đoạn đăng nhập, **thứ tự phát hành rất quan trọng**.

```mermaid
flowchart TD
    A["V1: mọi node đọc/ghi pepper-v1"] --> B["Cấp pepper-v2 trong kho bí mật"]
    B --> C["Deploy mọi node đọc được cả v1 và v2; vẫn ghi v1"]
    C --> D{"Tất cả node đang phục vụ đã hỗ trợ v2?"}
    D -- "Chưa" --> C
    D -- "Rồi" --> E["Đổi active_key_id chung sang v2"]
    E --> F["Hash mới dùng v2; verify tiếp tục hỗ trợ v1"]
    F --> G["Đăng nhập hợp lệ v1 -> rehash với v2 và salt mới"]
    G --> H{"Còn tài khoản phụ thuộc v1?"}
    H -- "Có" --> I["Tiếp tục hỗ trợ v1 hoặc reset theo kế hoạch"]
    I --> H
    H -- "Không" --> J["Thu hồi quyền dùng v1, loại bỏ key theo quy trình"]
```

### 7.1. Quy trình từng giai đoạn

1. **Chuẩn bị:** lập danh sách phiên bản hash/pepper đang có, đo tỷ lệ tài khoản phụ thuộc v1, bảo đảm cơ chế backup và khôi phục khóa được phê duyệt. Không đưa giá trị khóa vào ticket hoặc bản ghi thay đổi.
2. **Tạo v2:** sinh bí mật đủ ngẫu nhiên bằng hệ thống quản lý khóa; cấu hình quyền cho node và xác nhận khóa sử dụng được trong môi trường kiểm thử.
3. **Deploy khả năng đọc:** triển khai code có thể đọc **cả v1 và v2** nhưng vẫn tạo hash v1. Kiểm tra thực tế mọi node sau load balancer, không chỉ một instance.
4. **Chuyển phiên bản ghi:** chỉ khi không còn node đang phục vụ không biết v2, đổi `active_key_id` sang v2 bằng cấu hình chung có kiểm soát.
5. **Chuyển đổi dần:** hash mới dùng v2; đăng nhập hợp lệ với v1 sẽ xác minh bằng v1 rồi tạo bản hash v2 có salt mới, cập nhật có điều kiện.
6. **Xử lý tài khoản không đăng nhập:** giữ v1 trong thời gian có chính sách hoặc yêu cầu đặt lại mật khẩu an toàn cho tài khoản còn phụ thuộc. Không thể đổi từ hash cũ sang hash mới của mật khẩu gốc khi không có mật khẩu đó.
7. **Gỡ v1:** chỉ thu hồi, vô hiệu hóa hoặc hủy khóa khi đã chứng minh không còn bản ghi hợp lệ cần v1, hoặc có kế hoạch khóa/reset và hỗ trợ người dùng tương ứng.

Đổi pepper là bài toán **tính tương thích của verifier**, không phải chỉ thay một biến môi trường trên từng node. Việc chuyển tất cả node sang v2 không đúng thứ tự có thể khiến một node mới tạo hash v2 trong khi node cũ không đọc được khóa v2.

### 7.2. Nếu phải rollback?

Rollback code chỉ an toàn khi phiên bản rollback **vẫn đọc được các hash v2** đã được phát hành. Nếu code cũ không hiểu v2, quay lại code đó có thể khóa người dùng vừa đổi mật khẩu. Hãy duy trì bản rollback tương thích với **định dạng và key version mới nhất đã xuất hiện trong DB**.

Không rollback bằng cách “đổi nhãn v2 thành v1” trong DB. Pepper v1 và v2 khác nhau; chỉ đổi `pepper_key_id` sẽ làm mất khả năng xác minh. Không lưu mật khẩu rõ để phục vụ rollback.

## 8. Hành vi khi bí mật hoặc dịch vụ khóa không khả dụng

Pepper tạo thêm một **phụ thuộc vận hành**. Phải thiết kế nó trước khi triển khai production nhiều node.

| Sự cố | Hành vi đúng | Cần tránh |
| --- | --- | --- |
| Một node không truy cập được secret manager | Tạm không phục vụ xác minh cần khóa; báo lỗi phụ thuộc, phát hiện và chuyển tải khi có thể | Tự bỏ pepper hoặc chuyển sang xác minh raw Argon2id |
| Pepper của phiên bản cũ bị xóa quá sớm | Khôi phục từ phương án quản lý khóa đã duyệt hoặc dùng quy trình đặt lại mật khẩu | Đổi `pepper_key_id` trong DB cho “khớp” khóa mới |
| Node cũ không biết phiên bản mới | Đảm bảo reader v2 được deploy trước writer v2; ngăn node cũ nhận request liên quan nếu không tương thích | Chuyển active version khi còn node chỉ đọc v1 |
| KMS/HSM chậm hoặc bị rate limit | Giới hạn đồng thời, theo dõi độ trễ, chọn cache/chính sách gọi phù hợp | Cho request tạo vô hạn lời gọi đến KMS hoặc KDF |
| Pepper nghi bị lộ | Kích hoạt ứng phó sự cố, giới hạn quyền, luân chuyển và xử lý tài khoản ảnh hưởng | Cho rằng “chỉ cần đổi key là hash cũ lập tức an toàn” |
| Mất kết nối mạng tới kho bí mật | Fail closed; áp dụng timeout và phục hồi có kiểm soát | Tự chuyển sang một khóa hardcoded dự phòng |

### 8.1. Cache pepper có an toàn không?

Cache bí mật trong RAM của node có thể giảm độ trễ và tránh quá nhiều lời gọi tới secret manager. Nhưng cache làm tăng thời gian pepper tồn tại trong bộ nhớ và kéo dài thời gian node có thể dùng khóa đã bị thu hồi. Cần quyết định **TTL, quyền sử dụng, cơ chế invalidation, giới hạn phạm vi, hành vi khi cache quá hạn và thời điểm rút node khỏi cụm**.

Một cache pepper cũ khi secret manager lỗi có thể tạo ra cơ chế duy trì xác minh trong thời gian giới hạn, **nếu** được thiết kế và phê duyệt trước với ranh giới an toàn rõ ràng. Không âm thầm kéo dài vô hạn việc sử dụng khóa đã hết hạn hoặc bị thu hồi; đặc biệt khi có nghi ngờ lộ pepper, ưu tiên thu hồi quyền truy cập an toàn hơn việc duy trì mọi request bằng mọi giá.

### 8.2. Tính toán năng lực cả KDF lẫn kho bí mật

Ví dụ mỗi phép Argon2id được cấu hình dùng khoảng `64 MiB` bộ nhớ làm việc. Nếu một node xử lý 50 xác minh song song, riêng vùng làm việc của KDF có thể lên đến khoảng `50 × 64 MiB = 3,125 GiB`, chưa tính runtime và ứng dụng. Nếu mỗi xác minh còn phải gọi HSM từ xa, tổng độ trễ gồm cả chi phí mạng, quota và hàng đợi.

Vì vậy benchmark cần đo ít nhất **p50/p95/p99** của cả đường xác minh, CPU/RAM trên mỗi node, giới hạn task KDF, số lời gọi/giây và độ trễ secret manager/HSM, cùng các tình huống khi một node bị loại khỏi cụm. Cost có thể tăng theo thời gian nhưng phải được đánh giá thực tế; pepper không tạo thêm entropy cho mật khẩu.

## 9. Khi pepper bị lộ hoặc bị mất: xử lý thế nào?

### 9.1. Pepper bị lộ

Nếu kẻ tấn công có **cả DB hash lẫn pepper** tương ứng, lớp bảo vệ bổ sung từ pepper coi như đã mất cho những bản ghi liên quan. Salt và KDF phù hợp vẫn có tác dụng tăng chi phí đoán ngoại tuyến, nhưng phải đánh giá mức độ rò rỉ, chi phí KDF, mật khẩu yếu và dấu hiệu khai thác.

Quy trình ứng phó điển hình:

1. Xác định phiên bản key, môi trường và tài khoản chịu ảnh hưởng; tách biệt sự cố **lộ key** với sự cố **mất khả năng truy cập key**.
2. Hạn chế quyền hoặc cô lập thành phần bị chiếm; điều tra phạm vi DB, node, secret manager, HSM và log.
3. Tạo phiên bản pepper mới trong hệ thống quản lý khóa đã được khôi phục tin cậy, triển khai reader trước writer như lộ trình ở trên.
4. Đánh giá việc yêu cầu **đặt lại mật khẩu** cho tài khoản bị ảnh hưởng, bởi hash cũ không thể chuyển thành hash của mật khẩu gốc với pepper mới nếu không có mật khẩu rõ; chỉ đổi khóa mà không thay bản hash cũ không loại bỏ rủi ro lịch sử.
5. Thu hồi phiên hoặc áp dụng kiểm soát bổ sung khi cần, giám sát đăng nhập bất thường và thực hiện nghĩa vụ thông báo theo quy định áp dụng.

Không hứa rằng thay pepper đủ để khắc phục ngay mọi nguy cơ: kẻ tấn công có thể đã lưu cả DB và pepper cũ và tiếp tục thử các hash cũ ngoại tuyến.

### 9.2. Pepper bị mất, không còn bản sao khôi phục được

Mất pepper khác với salt bị lộ. Nếu các hash đã được tạo theo cơ chế thực sự cần pepper mà không còn bất kỳ cách truy cập phiên bản đó, ứng dụng **không thể xác minh mật khẩu cũ** chỉ từ DB và mật khẩu nhập vào. Khi ấy cần quy trình **đặt lại mật khẩu có xác minh danh tính**; không nên bật tạm đường đăng nhập không cần pepper.

Vì thế trước khi đưa vào production, cần thiết kế quản lý vòng đời khóa, phương án khôi phục secret manager/HSM, kiểm tra khôi phục định kỳ và trách nhiệm vận hành rõ ràng.

## 10. Kiểm thử cụm nhiều node

| Trường hợp kiểm thử | Kết quả kỳ vọng |
| --- | --- |
| Node A tạo hash bằng v1, node B xác minh | Xác minh đúng vì hai node lấy được cùng key version |
| Cùng mật khẩu trên hai tài khoản | Hai hash khác nhau nhờ salt ngẫu nhiên riêng |
| Node A đọc v1, node B đọc v1 và v2, hệ thống vẫn ghi v1 | Không phát sinh hash v2 mà node A không xác minh được |
| Mọi node đã đọc được v2, đổi active version sang v2 | Đăng ký/đổi mật khẩu tạo hash v2; mọi node xác minh được |
| Hash v1, đăng nhập hợp lệ sau khi active v2 | Xác minh bằng v1, rehash v2 với salt mới, cập nhật có điều kiện |
| Hash v1, nhập sai mật khẩu | Không tạo hash v2, không cấp phiên |
| Hai node cùng rehash một tài khoản | Một cập nhật có điều kiện thành công; không ghi đè thay đổi mới hơn |
| Người dùng đổi mật khẩu đồng thời với một request đăng nhập cũ | Không cấp phiên từ kết quả xác minh đã lỗi thời theo quy tắc phiên/xác thực |
| Key ID không có trong allowlist hoặc key không khả dụng | Từ chối an toàn, cảnh báo kỹ thuật; không fallback sang xác minh thiếu pepper |
| KMS/HSM chậm, timeout, quota exceeded | Giới hạn tải, lỗi có kiểm soát, phục hồi theo chính sách |
| Triển khai rollback sau khi đã có hash v2 | Bản code rollback vẫn xác minh được v2 |
| DB bị sao chép nhưng kho pepper không lộ | Bản DB không chứa verifier có thể kiểm thử ứng viên độc lập mà không dùng pepper |
| Pepper v1 bị nghi lộ | Kích hoạt ứng phó, luân chuyển và đánh giá reset cho bản ghi dùng v1 |
| Log/trace khi kiểm thử lỗi | Không chứa mật khẩu, key bytes, HMAC trung gian, hash đầy đủ hoặc token |

**Đo đúng đầu ra:** Đăng nhập thành công/thất bại chỉ là một phần. Hãy theo dõi cả trạng thái key version trên từng node, tỷ lệ lỗi do kho bí mật, độ trễ secret manager/HSM, độ trễ verify, tải KDF, tiến độ rehash và khả năng khôi phục khi một node bị rút khỏi cụm.

## 11. Những ngộ nhận thường gặp

| Ngộ nhận | Cách hiểu đúng |
| --- | --- |
| “Mỗi node nên có pepper riêng cho an toàn hơn.” | Nếu mọi node cùng xác minh một tài khoản, phải có cơ chế sử dụng **đúng key version của bản ghi**, không phụ thuộc node nhận request. |
| “Đưa pepper vào DB cùng hash sẽ dễ đồng bộ nhất.” | Như vậy DB-only leak có thể lấy cả pepper, làm mất mục tiêu cô lập. |
| “Đã có pepper thì không cần salt.” | Salt vẫn phải ngẫu nhiên riêng cho từng hash. |
| “Pepper bí mật nên có thể dùng SHA-256 trực tiếp.” | KDF chuyên dụng và cost phù hợp vẫn cần thiết, đặc biệt nếu pepper có nguy cơ lộ. |
| “Mọi node phải gọi KMS mỗi request.” | Có thể dùng secret manager và cache/ủy quyền thích hợp hoặc HSM remote MAC; phải đánh giá hiệu năng và rủi ro từng phương án. |
| “Chỉ cần thay key v1 bằng v2 là tất cả hash tự chuyển.” | Hash cũ cần xác minh bằng v1; chỉ tạo hash v2 khi biết mật khẩu tại thời điểm đăng nhập hoặc sau reset. |
| “Không tìm thấy key thì thử xác minh không có pepper.” | Đây là downgrade nguy hiểm; lỗi kho bí mật phải fail closed. |
| “DB giữ raw Argon2id và thêm HMAC tag là đủ bảo vệ pepper.” | Nếu raw verifier vẫn dùng được để đoán mật khẩu, pepper bị bỏ qua trong tấn công DB-only. |
| “Pepper giúp chống credential stuffing qua API.” | Nó chủ yếu thêm lớp chống dò ngoại tuyến khi DB bị lộ; API vẫn cần MFA, giới hạn thử và giám sát. |
| “Pepper bị lộ nhưng thay v2 là đủ, không cần xem hash cũ.” | Bản sao DB+v1 cũ có thể tiếp tục bị tấn công; cần đánh giá reset và ứng phó theo phạm vi. |

## 12. Bài tập tình huống có lời giải định hướng

### Bài 1 — Đăng nhập thất bại ngẫu nhiên

**Đề:** Dịch vụ có hai node sau load balancer. Node A dùng pepper `A-secret`, node B dùng `B-secret`, không lưu key ID trong bản ghi. Một tài khoản đăng ký trên A đôi lúc đăng nhập được, đôi lúc không.

**Hướng giải:** Hai node dùng đầu vào KDF khác nhau dù người dùng nhập cùng mật khẩu và bản ghi dùng cùng salt. Cần chọn cơ chế quản lý phiên bản pepper thống nhất cho cả cụm, có key ID phía server/DB và secret manager có quyền truy cập phù hợp. Không sửa bằng cách lưu pepper rõ vào DB.

### Bài 2 — Đổi pepper khi rolling deployment

**Đề:** Một phần node đã chạy code mới hỗ trợ v2, phần còn lại chỉ biết v1. Nhóm vận hành muốn lập tức đổi `active_key_id=v2`.

**Hướng giải:** Chưa được. Node mới có thể tạo hash v2 mà node cũ không xác minh được. Deploy năng lực **đọc cả v1/v2 tới mọi node đang phục vụ** trước, rồi mới chuyển chính sách ghi sang v2 và theo dõi tiến độ rehash.

### Bài 3 — Lỗi secret manager

**Đề:** Kho bí mật timeout trong 30 giây. Một đề xuất là tự động gọi `Argon2id.verify(password, stored_hash)` mà không dùng HMAC pepper.

**Hướng giải:** Không được: stored hash được tạo từ **HMAC(password, pepper)**, nên xác minh bỏ pepper vừa sai kỹ thuật vừa mở đường thiết kế downgrade. Trả lỗi phụ thuộc an toàn, áp dụng timeout/retry có giới hạn, chuyển lưu lượng sang node khả dụng nếu có và kiểm tra kiến trúc cache/HA đã được duyệt. Không ghi mật khẩu để “xử lý sau”.

### Bài 4 — Pepper bị lộ cùng DB

**Đề:** Bản backup DB và secret của v1 cùng bị lộ. Sau đó tổ chức chuyển active sang v2 nhưng vẫn giữ hàng nghìn bản ghi v1 chưa đăng nhập lại.

**Hướng giải:** Kẻ tấn công vẫn có dữ liệu cũ để thử offline, dù hệ thống ghi v2 cho tài khoản mới. Phải đánh giá ảnh hưởng tài khoản v1, ưu tiên xử lý theo rủi ro và quy trình reset khi cần, thu hồi/cô lập quyền v1, nâng cấp hash sau xác minh thành công, và theo dõi số bản ghi v1 còn tồn tại.

### Bài 5 — Bài toán post-hash có lỗ hổng

**Đề:** Thiết kế lưu `argon2_phc = Argon2id(password, salt)` và `mac = HMAC(pepper, argon2_phc)` trong **cùng DB**. Có bảo vệ chống kẻ tấn công chỉ đọc DB kiểm tra ứng viên offline mà không biết pepper không?

**Hướng giải:** Không. Trường `argon2_phc` đã là một verifier độc lập; kẻ tấn công có thể chạy thử ứng viên với salt/param của PHC mà không cần MAC. Cần thiết kế peppering sao cho DB không chứa một kết quả KDF có thể được dùng độc lập để đoán mật khẩu; chọn sơ đồ đã được đánh giá và thử kiểm tra giả định DB-only leak.

## 13. Checklist triển khai và tiêu chí hoàn thành

- [ ] Đã xác định rõ mô hình đe dọa: DB-only leak, chiếm node, chiếm secret manager/HSM và lộ mật khẩu rõ.
- [ ] Chọn cơ chế peppering đã được đánh giá; DB không chứa verifier có thể bỏ qua pepper để dò ngoại tuyến.
- [ ] Salt vẫn được sinh ngẫu nhiên riêng từng hash, KDF được chọn đúng và cost được benchmark trên node thực tế.
- [ ] Mọi node xác minh cùng bản ghi bằng đúng phiên bản pepper và chính sách mã hóa đầu vào.
- [ ] `pepper_key_id` lưu dưới dạng định danh; key bytes chỉ ở secret manager/HSM hoặc bộ nhớ được bảo vệ theo thiết kế.
- [ ] Định danh workload, quyền truy cập key, TLS, audit và quy trình thu hồi được quản lý.
- [ ] Reader của key version mới đã triển khai trên mọi node trước khi đổi writer sang phiên bản mới.
- [ ] Có rehash sau đăng nhập thành công, cập nhật có điều kiện và kế hoạch reset cho tài khoản không thể di trú.
- [ ] Có phương án rollback tương thích, HA/timeout/giới hạn tải KMS/HSM và chính sách cache rõ ràng.
- [ ] Lỗi không có khóa fail closed; không bỏ pepper hoặc cấp phiên khi chưa xác minh.
- [ ] Không ghi mật khẩu, pepper, hash đầy đủ, HMAC trung gian hay token vào log/trace.
- [ ] Có giám sát phiên bản pepper, tiến độ di trú, độ trễ, lỗi phụ thuộc và runbook ứng phó rò rỉ/mất khóa.

**Tiêu chí hoàn thành:** Bạn giải thích được vì sao pepper phải được **chia sẻ theo phiên bản giữa các node có quyền**, nhưng vẫn tách khỏi DB; thực hành mô hình HMAC trước Argon2id, mô tả cách đọc/ghi key version khi rolling deployment, xây chiến lược rotation và fail-closed, đồng thời phân tích giới hạn của pepper trước tấn công ngoại tuyến khi DB hoặc key bị lộ.

### Tài liệu đọc thêm

- [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html): phương án peppering, salt, chi phí thuật toán và nâng cấp hash.
- [OWASP Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html): quản lý bí mật, quyền truy cập, luân chuyển, lưu trữ và giám sát.
- [RFC 9106 — Argon2 Memory-Hard Function](https://www.rfc-editor.org/rfc/rfc9106): Argon2id, salt và tham số tính toán.
- Tài liệu chính thức của **secret manager/KMS/HSM và thư viện KDF đúng phiên bản đang dùng**: kiểm tra quyền thao tác MAC, giới hạn độ trễ, retry, khôi phục khóa, tính tương thích và cam kết không xuất raw key.
