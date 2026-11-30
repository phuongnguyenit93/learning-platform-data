# Lưu pepper ngoài database

**Chương:** Pepper  
**Chủ đề:** Lưu pepper ngoài database  
**Phạm vi module:** `SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING` — lưu và xác minh mật khẩu an toàn trước nguy cơ dò đoán ngoại tuyến; phân biệt password hashing với mã hóa thông thường; sử dụng salt, chọn Argon2id/bcrypt/scrypt/PBKDF2, điều chỉnh chi phí, nâng cấp hash và bảo vệ luồng đăng nhập.

## Mục tiêu học tập

Sau khi học, người học có thể:

1. Giải thích pepper là gì và vì sao **pepper phải được bảo vệ ở ranh giới khác với cơ sở dữ liệu chứa password hash**.
2. Phân biệt salt, pepper, khóa mã hóa dữ liệu và chi phí tính toán của password KDF.
3. Chọn cách lưu pepper trong **secret manager, KMS hoặc HSM**, giới hạn quyền truy cập và kiểm soát cách ứng dụng sử dụng bí mật.
4. Minh họa quy trình tạo/xác minh hash có pepper mà không lưu mật khẩu gốc, không làm lộ pepper và không làm mất vai trò của salt/Argon2id.
5. Xây dựng phương án xử lý **pepper bị lộ, thất lạc, xoay vòng**, cũng như cân bằng tính sẵn sàng với phòng vệ dò đoán ngoại tuyến.

## 1. Pepper là gì?

**Pepper** là một giá trị bí mật do hệ thống quản lý, được kết hợp vào quy trình tạo và xác minh password hash. Nó có thể dùng chung cho nhiều tài khoản trong cùng một phạm vi, khác với **salt ngẫu nhiên riêng cho từng mật khẩu**. Pepper được dùng như một lớp phòng vệ bổ sung trong trường hợp kẻ tấn công chỉ sao chép được dữ liệu password verifier ở database.

Giả sử bảng tài khoản chứa hash, salt và tham số Argon2id. Nếu bảng bị rò rỉ, kẻ tấn công có thể thử ứng viên offline. **Khi có thêm pepper mà DB không chứa và không cấp quyền đọc bí mật đó**, bản sao bảng hash thường không đủ để tính bộ xác minh tương ứng cho một ứng viên mật khẩu. Kẻ tấn công cần tiếp cận pepper hoặc tìm đường tấn công khác.

Khả năng này **phụ thuộc mô hình đe dọa**:

- Nếu **chỉ DB và backup DB bị lộ**, pepper được giữ riêng có thể làm khó hoặc ngăn việc kiểm tra mật khẩu ứng viên offline từ dữ liệu đó.
- Nếu **DB và pepper cùng bị lộ**, lớp phòng vệ bổ sung của pepper không còn; password KDF, salt riêng và mật khẩu khó đoán vẫn phải đủ mạnh.
- Nếu đối phương có thể **gọi dịch vụ có pepper không giới hạn**, bí mật có thể không bị đọc trực tiếp nhưng dịch vụ lại trở thành công cụ thử đoán. Cần xác thực, hạn chế quyền và kiểm soát tần suất sử dụng.
- Nếu đối phương có **quyền thực thi mã hoặc đọc bộ nhớ tiến trình ứng dụng**, pepper được nạp trong bộ nhớ có thể bị trích xuất. Dùng HSM/KMS không xuất khóa có thể thu hẹp rủi ro nhất định, song vẫn cần bảo vệ quyền gọi phép MAC/verify.

**Pepper là lớp phòng vệ bổ sung, không thay thế password KDF.** Kết hợp pepper với SHA-256 trực tiếp không biến SHA-256 thành một password hash đủ an toàn nếu pepper bị lộ. Với hệ thống mới, Argon2id có salt độc lập và tham số phù hợp là nền tảng; pepper tăng thêm khả năng chống chịu khi kẻ tấn công chỉ lấy được DB.

## 2. Salt, pepper, password KDF và mã hóa: khác nhau ở đâu?

| Thành phần | Có cần giữ bí mật? | Vị trí điển hình | Mục đích |
| --- | --- | --- | --- |
| **Salt** | Không | Lưu cùng password hash trong DB | Làm hash của hai mật khẩu giống nhau khác nhau; hạn chế việc dùng bảng tính trước chung |
| **Pepper** | **Có** | Secret manager, KMS/HSM hoặc cơ chế giữ bí mật riêng | Tăng sức chống chịu khi DB hash bị lộ nhưng bí mật hệ thống chưa bị lộ |
| **Tham số KDF** | Không | Trong định dạng hash hoặc metadata DB | Xác định chi phí bộ nhớ, thời gian hoặc vòng lặp để xác minh |
| **Password hash/verifier** | Dữ liệu nhạy cảm; cần hạn chế truy cập | DB xác thực | Kiểm tra mật khẩu ứng viên mà không lưu mật khẩu gốc |
| **Khóa mã hóa dữ liệu** | Có | KMS/HSM hoặc vault theo yêu cầu | Mã hóa/giải mã dữ liệu cần khôi phục bản rõ; khác với việc hash mật khẩu |

- **Salt** phải được sinh ngẫu nhiên riêng cho mỗi bản ghi mật khẩu, thông thường bằng thư viện password hashing đáng tin cậy. Không dùng username, thời gian hiện tại hay một salt cố định chung.
- **Pepper** cần đủ ngẫu nhiên, khó đoán và được quản lý như bí mật. Chẳng hạn khóa HMAC ngẫu nhiên **256 bit (32 byte)** là một thiết kế thông dụng khi cơ chế pepper sử dụng HMAC-SHA-256. Kích cỡ cụ thể phải phù hợp thuật toán và chính sách mật mã.
- **Argon2id, scrypt, bcrypt, PBKDF2** làm mỗi lần thử mật khẩu tốn tài nguyên theo cách khác nhau. Pepper không thay đổi việc phải benchmark và nâng cấp tham số KDF.
- **Mã hóa hai chiều** cho phép giải mã khi có khóa. Password hashing không lưu mật khẩu gốc có thể giải mã được. Pepper không phải “chìa khóa giải mã password hash”.

Một lỗi khái niệm thường gặp là gọi pepper là “salt bí mật” rồi cất cả hai trong một hàng DB. Nếu kẻ tấn công lấy được cả pepper lẫn salt từ cùng bản sao DB, **ranh giới bảo vệ đã thất bại**.

## 3. Vì sao bắt buộc tách pepper khỏi database?

Tách pepper khỏi DB chỉ hữu ích khi tạo ra **sự khác biệt thực sự về quyền truy cập và đường lộ dữ liệu**.

Ví dụ về các đường gây lộ DB mà không nhất thiết làm lộ bí mật riêng: tài khoản chỉ có quyền đọc DB bị xâm phạm, bản sao backup DB bị lấy cắp, export analytics sai quyền, SQL injection cho phép đọc bảng người dùng. Nếu pepper cũng được lưu ở một hàng khác trong DB, một schema khác nhưng cùng quyền đọc hoặc một bản backup chung, kẻ tấn công vẫn có thể lấy cả hai.

### Ranh giới cần thiết

```mermaid
flowchart LR
    A["Ứng dụng xác thực"] -->|Đọc tài khoản| B["Database: hash + salt + metadata"]
    A -->|Quyền hạn tối thiểu| C["Secret Manager / KMS / HSM"]
    C -->|Pepper hoặc phép MAC có kiểm soát| A
    D["Kẻ tấn công có bản sao database"] -.-> B
    D -.->|"Không mặc nhiên có quyền đọc"| C
```

**Tách vị trí lưu thôi chưa đủ.** Nếu bản dump DB tự động kèm `.env`, file cấu hình, secret Kubernetes hay token có quyền gọi KMS, đối phương vẫn có thể lấy hoặc lạm dụng pepper. Ranh giới phải bao gồm quyền, phương thức cấp danh tính workload, network access, log và quản trị.

| Cách lưu | Đánh giá | Lý do |
| --- | --- | --- |
| Pepper nằm cạnh `password_hash` trong bảng người dùng | **Không phù hợp** | Một lần lộ DB có thể lấy toàn bộ dữ liệu xác minh |
| Pepper nằm trong bảng `config` của cùng DB | **Không phù hợp** | Thay đổi tên bảng không tạo ranh giới an toàn |
| Pepper hardcode trong mã nguồn hoặc image | **Không phù hợp** | Có thể lộ qua repository, artifact, máy developer, pipeline hoặc log |
| Pepper đặt trong cùng file backup với DB | **Không phù hợp** | Một sự cố backup đánh bại lớp bảo vệ của pepper |
| Pepper trong biến môi trường do secret manager cấp | Có thể sử dụng tùy mô hình rủi ro | Cần hạn chế quyền đọc env, process dump, debug, log và vòng đời secret |
| Pepper lưu trong secret manager tách biệt với DB | **Lựa chọn thường dùng** | Có kiểm soát truy cập, audit, versioning và cơ chế phân phối bí mật |
| Khóa HMAC không xuất được từ KMS/HSM, ứng dụng gọi phép MAC | Phù hợp khi có yêu cầu bảo vệ khóa cao hơn | Hạn chế lộ khóa trong bộ nhớ ứng dụng; phải kiểm soát quyền gọi, độ trễ, quota và tính sẵn sàng |

### Secret manager, KMS, HSM khác nhau thế nào?

- **Secret manager** lưu và phân phối bí mật như byte khóa HMAC cho workload được cấp phép; ứng dụng thường đọc khóa về bộ nhớ khi cần. Đây là cách tích hợp tương đối đơn giản nhưng tiến trình vẫn phải bảo vệ giá trị pepper trong bộ nhớ.
- **KMS** quản lý khóa mật mã, cấp quyền theo danh tính và có thể cung cấp API HMAC/MAC tùy nhà cung cấp, loại khóa và dịch vụ. Không phải mọi dịch vụ KMS đều có cùng tính năng, tốc độ hoặc cách sử dụng.
- **HSM** bảo vệ khóa bằng phần cứng chuyên dụng và có thể thực hiện thao tác mật mã mà khóa không cần xuất ra ứng dụng, tùy thiết bị và cấu hình. Khóa không xuất được **không** đồng nghĩa phép xác minh có thể gọi không giới hạn hoặc hệ thống không thể bị lạm dụng.

Trong cả ba trường hợp, phải quản lý **quyền gọi**. Một token ứng dụng có thể gọi HMAC cho mọi ứng viên dù không thể xem giá trị khóa; nếu API không có ràng buộc phù hợp, đó vẫn là một đường tấn công.

## 4. Thiết kế luồng tạo và xác minh mật khẩu có pepper

Có nhiều cách kết hợp pepper, cần dùng phương án **được thiết kế và đánh giá phù hợp**, với định dạng lưu có phiên bản. Hai mẫu thường gặp:

### 4.1. HMAC trước password KDF (*pre-hash pepper*)

Một cách là tính:

```text
prehash = HMAC-SHA-256(key = pepper, message = domain || password_bytes)
verifier = Argon2id(prehash_encoded, random_salt, m, t, p)

Lưu trong DB:
  - verifier ở định dạng Argon2id có salt + tham số
  - pepper_id (mã phiên bản bí mật, không phải bí mật)
  - scheme_version (định dạng tiền xử lý/normalization)
Không lưu:
  - password gốc
  - prehash
  - pepper
```

`domain` là nhãn ngữ cảnh cố định để tách mục đích sử dụng khóa; ví dụ `pwd-prehash-v1\x00`. HMAC nhận cả mật khẩu và pepper, nên đối phương **chỉ có DB** không thể tái tạo `prehash` cho từng ứng viên. Sau đó Argon2id dùng salt riêng và tham số chi phí như thông thường.

Cần lưu ý:

- Nếu dùng bcrypt với tiền xử lý, phải xem xét kỹ giới hạn **72 byte**, byte NUL và cách mã hóa đầu vào; không tự đưa raw digest dạng nhị phân vào bcrypt rồi giả định mọi thư viện xử lý giống nhau.
- Khóa pepper có thể ảnh hưởng **mọi tài khoản** cùng dùng một phiên bản khóa. Vì vậy quy trình phân quyền và xoay vòng có tính hệ thống.
- Khi xác minh, phải dùng **đúng pepper và chính sách tiền xử lý** đã dùng lúc tạo bản ghi. Đổi cơ chế mà không giữ khả năng verify phiên bản cũ có thể khóa người dùng hợp lệ.
- Giá trị `prehash` trong mô hình này có khả năng sử dụng như một bí mật thay thế để kiểm tra password hash; **không ghi prehash vào log, metric hay DB**.

### 4.2. HMAC sau password KDF (*post-hash pepper*)

Mẫu thứ hai là tính giá trị dẫn xuất bằng password KDF với salt và tham số, rồi dùng pepper làm khóa HMAC cho kết quả:

```text
derived = Argon2id(password, random_salt, m, t, p)
tag = HMAC-SHA-256(pepper, domain || metadata || derived)

Lưu:
  - salt + tham số + phiên bản scheme + pepper_id
  - tag
Không lưu:
  - password
  - derived chưa được bảo vệ
  - pepper
```

**Điểm rất dễ sai:** nếu DB lưu cả `derived` (hash chưa pepper) **và** `tag`, kẻ tấn công có thể bỏ qua `tag` và thử mật khẩu trực tiếp với `derived`, nên pepper hầu như không giúp chống lộ DB. Phải thiết kế bộ xác minh để **không còn đường so khớp offline chỉ bằng dữ liệu trong DB**. Ví dụ post-hash đơn giản cần tự quản lý nhiều metadata và thao tác mật mã hơn; chỉ triển khai khi đã đánh giá kỹ và có kiểm thử độc lập.

Cả hai cách đều phụ thuộc bí mật pepper thực sự tách khỏi DB. Không nên tự sáng tạo chuỗi hash lồng nhau, ghép pepper bằng phép nối tùy tiện hoặc dùng pepper thay cho salt.

## 5. Ví dụ Python: pepper trong secret manager, Argon2id trong database

Ví dụ sau minh họa phương án **HMAC-SHA-256 trước Argon2id**. Thư viện `argon2-cffi` sinh salt và lưu tham số trong chuỗi PHC. Mã nhận pepper từ một hàm cung cấp bí mật **bên ngoài DB**; cách gọi secret manager/KMS thực tế tùy môi trường.

```python
# Minh họa: python -m pip install argon2-cffi
import hashlib
import hmac
from collections.abc import Callable

from argon2 import PasswordHasher, Type
from argon2.exceptions import InvalidHashError, VerificationError

SCHEME = "argon2id-hmac-sha256-prehash-v1"
DOMAIN = b"password-prehash-v1\x00"

hasher = PasswordHasher(
    type=Type.ID,
    memory_cost=65536,  # KiB: 64 MiB, giá trị minh họa
    time_cost=3,         # Benchmark trước khi dùng thật
    parallelism=1,
    hash_len=32,
    salt_len=16,
)

def _prepare(password: str, pepper_key: bytes) -> str:
    if not isinstance(password, str):
        raise ValueError("Mật khẩu không hợp lệ")
    if len(pepper_key) < 32:
        raise ValueError("Pepper key không đủ độ dài")

    # Chính sách UTF-8/Unicode phải nhất quán ở mọi luồng và phiên bản.
    # hexdigest() tạo chuỗi ASCII cố định, không chứa byte NUL.
    digest = hmac.new(
        pepper_key,
        DOMAIN + password.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()
    return digest

def create_verifier(
    password: str, *, pepper_id: str, pepper_key: bytes
) -> dict[str, str]:
    return {
        "scheme": SCHEME,
        "pepper_id": pepper_id,       # ID phiên bản khóa, không phải khóa
        "password_hash": hasher.hash(_prepare(password, pepper_key)),
    }

def verify_password(
    password: str,
    record: dict[str, str],
    get_pepper: Callable[[str], bytes],
) -> bool:
    if record.get("scheme") != SCHEME:
        raise ValueError("Định dạng password verifier không hỗ trợ")

    # get_pepper() phải lấy khóa theo ID từ hệ thống bí mật ngoài DB.
    # Nếu kho bí mật không truy cập được: fail closed, xử lý lỗi dịch vụ;
    # KHÔNG thử xác minh không cần pepper hoặc biến lỗi thành đăng nhập đúng.
    pepper_key = get_pepper(record["pepper_id"])
    candidate = _prepare(password, pepper_key)

    try:
        return hasher.verify(record["password_hash"], candidate)
    except (VerificationError, InvalidHashError):
        return False
```

Bản ghi ví dụ chỉ cần các thông tin:

```json
{
  "scheme": "argon2id-hmac-sha256-prehash-v1",
  "pepper_id": "pepper-2026-q4",
  "password_hash": "$argon2id$v=19$m=65536,t=3,p=1$<salt>$<hash>"
}
```

Chuỗi `<salt>` và `<hash>` chỉ là chỗ giữ chỗ, **không phải** giá trị hash thật. Pepper và mật khẩu gốc không nằm trong bản ghi. Trình quản lý bí mật có thể gắn nhãn version và quyền của workload; application DB chỉ lưu **ID phiên bản không bí mật**.

**Giới hạn cố ý của ví dụ:**

1. Chưa kiểm tra **độ dài đầu vào**, rate limit, MFA, bảo vệ phiên và xử lý Unicode đầy đủ. Ứng dụng phải áp dụng chính sách nhận/chuẩn hóa mật khẩu nhất quán trước `_prepare`.
2. Chưa minh họa gọi KMS/HSM thực tế. Nếu khóa là non-exportable và chỉ có thể gọi MAC qua API, cần adapter thực hiện HMAC đúng ngữ nghĩa, có xác thực và kiểm soát quota.
3. Các hash cũ dùng scheme khác cần bộ xác minh tương ứng; không thay đổi `DOMAIN` cho bản ghi đã tồn tại.
4. Cấu hình `64 MiB / 3 passes / 1 lane` là minh họa. Cần benchmark dưới tải và đối chiếu khuyến nghị hiện hành.
5. Cách này dùng một **tiền xử lý có khóa** trước Argon2id; cần review thiết kế, thư viện và cơ chế nâng cấp trước triển khai production.
6. Trường hợp `get_pepper` lỗi nên trả **lỗi xác thực tạm thời hoặc lỗi dịch vụ thích hợp**, không khẳng định mật khẩu người dùng sai. Đồng thời không tiết lộ chi tiết bí mật ở phản hồi.

### Vì sao không để `get_pepper` đọc từ bảng DB?

Giả sử ứng dụng gọi `SELECT key FROM app_config WHERE name = 'pepper'`. Khi kẻ tấn công dump DB, họ lấy được cả khóa và hash. Thay vào đó, `get_pepper` phải nhận dạng workload đã được cấp quyền, đọc từ **kho bí mật có chính sách độc lập** hoặc gọi phép mật mã không xuất khóa ở KMS/HSM.

## 6. Quyền truy cập và cách cấp bí mật cho ứng dụng

### 6.1. Nguyên tắc ít quyền nhất

Chỉ workload cần tạo/xác minh password hash mới được **sử dụng pepper**. Không tự động cấp quyền đọc cho công cụ analytics, job báo cáo, tài khoản database migration, nhân viên hỗ trợ người dùng hoặc mọi service cùng cluster.

Một chính sách triển khai có thể phân biệt:

| Vai trò / thành phần | Quyền liên quan đến pepper |
| --- | --- |
| Auth service production | Đọc đúng phiên bản bí mật cần thiết hoặc gọi phép MAC theo chính sách |
| Registration / password reset service | Quyền dùng pepper để tạo password verifier nếu hoạt động riêng với auth |
| Công cụ báo cáo và analytics | Không có quyền đọc hoặc gọi pepper |
| Database service account | Không có quyền truy cập pepper |
| CI chạy unit test | Chỉ dùng pepper **giả lập riêng**, không có quyền bí mật production |
| Operator khôi phục sự cố | Quyền tạm thời, có phê duyệt/giám sát theo quy trình |
| Phần mềm frontend/mobile | **Không bao giờ** nhận pepper; chỉ backend được xử lý |

### 6.2. Danh tính workload và đường cấp khóa

Thực hành nên cân nhắc:

- Dùng danh tính workload/role được cấp ngắn hạn để truy cập secret manager, KMS hoặc HSM.
- Tách khóa giữa **production, staging và development**, tránh dùng cùng pepper nhiều môi trường.
- Chỉ cho phép đọc những secret path/key ID được phân công; không cấp wildcard truy cập toàn kho.
- Giới hạn network egress và quyền API liên quan đến kho bí mật; bật audit cho những lần đọc hoặc gọi MAC đáng ngờ.
- Nếu phải cache pepper trong bộ nhớ để giảm độ trễ, xác định thời hạn, cơ chế tải lại, thu hồi quyền và giới hạn số nơi giữ bản sao.
- Tránh ghi pepper vào `.env` được commit, container image, build artifact, dashboard cấu hình, crash dump, trace, log hoặc trang debug.

**Biến môi trường không phải tự thân là “secret manager”.** Có môi trường an toàn khi inject biến từ hệ thống quản lý bí mật với quyền giới hạn, nhưng giá trị vẫn có thể bị đọc bởi quy trình debug, tiện ích quan sát hoặc process khác có quyền thích hợp. Mức phù hợp phụ thuộc mô hình đe dọa.

### 6.3. HSM/KMS không xuất khóa vẫn cần chống lạm dụng

Khi mọi phép HMAC đi qua một API, khối lượng yêu cầu đăng nhập có thể tạo áp lực lên quota, độ trễ và chi phí gọi. Trước khi cho phép request đến KMS/HSM, ứng dụng phải kiểm soát rate limit, xác thực dịch vụ gọi, concurrency và retry có giới hạn.

Không dùng quyền gọi MAC không hạn chế như một “oracle” có thể thử nhiều giá trị tùy ý. Hệ thống cần kiểm soát cả các điểm gọi nội bộ, đồng thời không tạo tác dụng phụ khiến người dùng hợp lệ bị khóa khi kho bí mật quá tải.

## 7. Các tình huống lộ dữ liệu và phạm vi bảo vệ

| Kẻ tấn công chiếm được | Khả năng sau sự cố | Vai trò của pepper |
| --- | --- | --- |
| Bản sao DB gồm hash, salt, thuật toán và tham số | Có dữ liệu để thử ứng viên nếu không có bí mật bổ sung | Pepper được giữ riêng có thể ngăn kiểm tra ứng viên offline bằng bản sao đó |
| Backup DB, không có secret manager | Tương tự trường hợp chỉ lộ DB | Lợi ích còn nếu backup không kèm bí mật và credential truy cập bí mật |
| DB cùng file cấu hình chứa pepper | Có cả hash và pepper | Lợi ích của pepper gần như mất; KDF vẫn cần mạnh |
| DB và quyền truy cập service tới KMS | Có thể gọi phép mật mã tùy quyền; có nguy cơ thử đoán qua dịch vụ | Cần kiểm soát danh tính, quota, mục đích sử dụng và audit |
| DB và quyền đọc bộ nhớ auth service | Có khả năng trích xuất pepper đã tải vào bộ nhớ | Thiết kế non-exportable key có thể giảm phạm vi lộ khóa, nhưng không ngăn mọi lạm dụng |
| Mật khẩu gốc người dùng đã bị lộ nơi khác | Có thể credential-stuffing vào endpoint hợp lệ | Pepper không ngăn đăng nhập bằng mật khẩu đúng; cần MFA/passkey và giám sát |
| Toàn quyền điều khiển ứng dụng xác thực | Có thể thay đổi code, cấp phiên, đọc bí mật nếu có quyền | Pepper không phải biện pháp bảo vệ độc lập trước toàn quyền chiếm ứng dụng |

Do đó phải ghi rõ **giả định lộ DB nhưng chưa lộ kho bí mật** trong threat model. Pepper không giúp đáng kể nếu mọi thành phần dùng cùng một quyền quản trị và được sao lưu chung.

## 8. Quản lý phiên bản pepper và xoay vòng

Pepper thường được chia sẻ cho nhiều tài khoản, nên **xoay vòng phức tạp hơn đổi salt**. Khi người dùng đổi mật khẩu hoặc password verifier được tạo mới, hệ thống có thể dùng pepper phiên bản mới. Nhưng không thể tự tính lại giá trị tiền xử lý của một mật khẩu không biết từ hash cũ.

Để hỗ trợ chuyển đổi từng bước, lưu **`pepper_id`** cạnh mỗi bản ghi. ID là metadata không bí mật, chẳng hạn `pepper-2026-q4`, và giúp ứng dụng chọn đúng khóa khi xác minh. Tại thời điểm chuyển đổi, kho bí mật có thể phải duy trì **phiên bản hiện hành và một số phiên bản cũ**, với quyền hạn và mốc hết hạn được kiểm soát.

```mermaid
flowchart TD
    A["Bắt đầu dùng pepper mới cho hash mới"] --> B["Tài khoản cũ đăng nhập"]
    B --> C["Lấy đúng pepper_id gắn với hash cũ"]
    C --> D{"Verify mật khẩu thành công?"}
    D -->|Không| E["Phản hồi lỗi xác thực chung"]
    D -->|Có| F["Dùng mật khẩu vừa xác minh để tạo hash mới"]
    F --> G["Salt mới + pepper hiện hành + KDF policy hiện hành"]
    G --> H["Cập nhật có điều kiện; tránh đè lên đổi mật khẩu đồng thời"]
    H --> I["Ghi nhận tiến độ, giảm phụ thuộc pepper cũ"]
```

### Quy trình xoay vòng có kế hoạch

1. Tạo pepper mới bằng cơ chế ngẫu nhiên an toàn và lưu ở kho bí mật độc lập với DB.
2. Gắn **ID phiên bản** cho khóa; cấp quyền đọc/gọi khóa mới cho auth service.
3. Hash mới dùng pepper mới. Các tài khoản chưa chuyển đổi vẫn verify bằng pepper cũ.
4. Sau khi đăng nhập **thành công**, tạo verifier mới từ mật khẩu vừa xác minh với salt mới, pepper mới và cấu hình password KDF hiện hành.
5. Ghi DB có điều kiện (*compare-and-swap*) để không ghi đè thay đổi mật khẩu xảy ra đồng thời.
6. Theo dõi số bản ghi còn tham chiếu pepper cũ. Với tài khoản ít hoạt động, lập kế hoạch yêu cầu đổi mật khẩu/khôi phục thay vì giữ pepper cũ mãi.
7. Chỉ vô hiệu hóa và hủy quyền dùng khóa cũ khi đã xử lý chính sách truy cập của các tài khoản còn phụ thuộc khóa đó.

**Không thể chỉ sửa `pepper_id` trong DB** rồi coi hash đã chuyển sang pepper mới. Điều đó khiến password verifier hiện tại không còn khớp. Cũng không thể lấy hash đã lưu làm “mật khẩu gốc” và tính hash mới tương đương một cách tùy tiện.

### Lộ pepper khác với hết hạn pepper

- **Xoay vòng định kỳ:** có thể chấp nhận giai đoạn hai phiên bản cùng tồn tại để chuyển đổi dần nếu chính sách rủi ro cho phép.
- **Nghi ngờ pepper bị lộ:** cần đánh giá DB có thể cũng đã lộ hay không, thu hồi quyền bị xâm phạm, thay bí mật, xem xét buộc reset mật khẩu và tăng bảo vệ tài khoản. Giữ pepper bị lộ để xác minh mọi tài khoản cũ quá lâu có thể kéo dài rủi ro.
- **Pepper bị mất hoàn toàn:** khi không còn khả năng truy cập khóa phiên bản cũ, nhiều thiết kế không thể xác minh mật khẩu cũ. Cần quy trình đặt lại mật khẩu đáng tin cậy; không thể khôi phục pepper hoặc mật khẩu gốc từ hash.

## 9. Sẵn sàng dịch vụ và khôi phục sự cố

Pepper tăng khả năng chống chịu của DB nhưng tạo **phụ thuộc hoạt động** vào secret manager/KMS/HSM. Nếu kho bí mật lỗi, thiếu quyền, khóa bị vô hiệu hóa nhầm hoặc quota bị vượt, hệ thống có thể không xác minh được mật khẩu người dùng.

Một số quyết định phải được chốt trước triển khai:

| Câu hỏi vận hành | Gợi ý thiết kế |
| --- | --- |
| Secret manager không phản hồi thì làm gì? | **Fail closed** cho mật khẩu; thông báo lỗi tạm thời phù hợp, không xác minh theo chế độ bỏ pepper |
| Có cache pepper trong bộ nhớ không? | Cân đối độ trễ, độ sẵn sàng và nguy cơ lộ qua memory dump; xác định TTL/thu hồi/khởi động lại |
| Pepper được sao lưu/khôi phục ở đâu? | Backup khóa và khả năng phục hồi **tách quyền, tách khu vực bảo vệ với backup DB** |
| Nếu pepper cũ bị xóa nhầm? | Có runbook phục hồi an toàn từ kho khóa được bảo vệ; nếu không khôi phục được, phải đặt lại mật khẩu |
| Khi key store bị chậm hoặc quota hết? | Timeout, circuit breaker, concurrency limit và giám sát; tránh retry vô hạn |
| Khi rotate key có đứt đăng nhập không? | Kiểm thử xác minh bản ghi cũ/mới, thay phiên bản có điều kiện và kế hoạch rollback |
| Ai được xoay vòng/hủy pepper? | Phân quyền tách biệt, approval và audit, tránh một thao tác đơn lẻ gây khóa toàn bộ tài khoản |

Cần phân biệt **sao lưu bí mật được quản lý đúng cách** với việc vô tình lưu pepper trong cùng DB backup. Bảo vệ được dữ liệu trong lúc lộ DB đòi hỏi kho bí mật và bản sao lưu của nó **không cùng đường truy cập** với bản sao DB.

## 10. Bảo vệ toàn bộ luồng đăng nhập, không chỉ password hash

Một giải pháp có pepper vẫn có thể bị tấn công qua endpoint đăng nhập hoặc luồng khôi phục. Người dùng nhập mật khẩu đúng bị lộ từ nơi khác vẫn có thể đăng nhập dù pepper rất mạnh.

Đặc biệt cần:

- **Rate limit theo nhiều chiều:** tài khoản, nguồn truy cập, thiết bị/risk signal; áp dụng cả API mobile và luồng reset.
- **MFA/passkey:** tăng khả năng bảo vệ trước credential stuffing và mật khẩu bị lộ.
- **Chặn thử đoán online trước các phép KDF tốn tài nguyên:** tránh để request giả làm cạn CPU/RAM của Argon2id hoặc quota KMS/HSM.
- **Thông báo lỗi chung:** tránh lộ tài khoản có tồn tại hay không; không thông báo cho người dùng thông tin về key ID/secret manager.
- **Không ghi bí mật vào log:** cấm password gốc, prehash, pepper, session token và mã khôi phục; hash cũng là dữ liệu nhạy cảm cần tránh đưa vào log tùy tiện.
- **TLS và quản lý phiên:** bảo vệ truyền tải và session; pepper không thay thế transport security, token revocation hoặc CSRF protection.
- **Phát hiện hành vi:** theo dõi thất bại đăng nhập, volume yêu cầu đến KMS/HSM, quyền truy cập secret bất thường và tỷ lệ lỗi verify.

**Chi phí KDF và chi phí gọi kho bí mật cần đo cùng nhau.** Ví dụ Argon2id cấu hình dùng khoảng 64 MiB RAM một lần verify có thể tiêu thụ khoảng 3,2 GiB RAM cho 50 lần chạy đồng thời, chưa tính overhead. Giới hạn đồng thời và rate limit giúp giảm nguy cơ kẻ tấn công cố tình khuếch đại tải xác thực.

## 11. Những lỗi triển khai thường gặp

| Lỗi | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Lưu pepper trong cùng DB với hash | Dump DB làm lộ cả hai thành phần | Dùng kho bí mật với quyền và backup độc lập |
| Hardcode pepper trong mã nguồn hoặc Docker image | Lộ qua repo, artifact, build log, developer access | Cấp bí mật lúc runtime qua hệ thống được quản lý |
| Lưu pepper trong `.env` cùng bản backup DB | Một lần lấy backup có cả secret | Tách luồng sao lưu và quyền truy cập |
| Pepper là chuỗi ngắn đoán được như tên sản phẩm | Kẻ tấn công có thể thử đoán bí mật | Sinh khóa đủ ngẫu nhiên bằng CSPRNG |
| Dùng pepper thay cho salt riêng | Hai người dùng có thể có bộ xác minh trùng, tăng khả năng tái sử dụng kết quả | Dùng cả salt riêng lẫn pepper |
| Dùng SHA-256 trực tiếp vì “đã có pepper” | Nếu pepper lộ, thử đoán offline rất rẻ | Dùng password KDF chuyên dụng |
| Post-hash HMAC nhưng vẫn lưu hash chưa pepper | Kẻ tấn công bỏ qua MAC và thử mật khẩu trên hash gốc | Chỉ lưu bộ xác minh đã được bảo vệ bởi pepper |
| Lưu `prehash` ở log vì “đã băm rồi” | Prehash có thể dùng làm đầu vào tương đương mật khẩu | Xem prehash là bí mật; không log |
| Cấp quyền đọc mọi secret cho auth service | Tăng phạm vi sự cố khi một service bị xâm nhập | Quyền theo key ID/môi trường/chức năng |
| Mất KMS thì bỏ qua pepper cho “đăng nhập tạm” | Tạo đường xác minh yếu hoặc không nhất quán | Fail closed, xử lý lỗi dịch vụ |
| Đổi pepper nhưng quên credential cũ | Nhiều người không thể đăng nhập | Versioning, verify hash cũ và migrate |
| Xóa pepper dùng chung khi xóa một tài khoản | Có thể khóa các tài khoản khác | Xóa verifier/tài khoản; quản lý khóa theo vòng đời độc lập |

## 12. Kiểm thử một hệ thống dùng pepper

Các kiểm thử sau nên dùng khóa thử nghiệm **không phải pepper production**. Thử tình huống lộ DB chỉ trong môi trường kiểm thử hoặc đánh giá được phê duyệt, với dữ liệu giả.

| Tình huống | Kết quả mong đợi |
| --- | --- |
| Hai người dùng chọn cùng mật khẩu | Password verifier khác nhau do salt ngẫu nhiên riêng |
| Mật khẩu đúng, đúng pepper ID | Verify thành công |
| Mật khẩu sai, đúng pepper ID | Verify thất bại an toàn, không rò bí mật |
| Mật khẩu đúng, pepper khác | Verify thất bại; không tự fallback sang chế độ không pepper |
| Cấu hình auth service không có quyền đọc pepper | Không xác minh được; trả lỗi dịch vụ phù hợp, có cảnh báo |
| Bản sao DB không kèm pepper | Không có dữ liệu đủ để tái tạo HMAC prehash cho mật khẩu ứng viên |
| Cơ sở dữ liệu và pepper cùng bị lộ trong giả định threat model | Phải dựa vào độ mạnh KDF, salt và mật khẩu; kế hoạch ứng phó rõ ràng |
| Pepper ID cũ vẫn còn dùng | Xác minh bản ghi cũ được và rehash sang pepper mới sau đăng nhập thành công |
| Xóa khóa cũ quá sớm | Kiểm thử phát hiện tài khoản phụ thuộc không thể đăng nhập; quy trình khóa phải ngăn sự cố |
| Đồng thời đổi mật khẩu và rehash khi đăng nhập | Không ghi đè hash mới bằng kết quả từ thao tác cũ |
| KMS/HSM trả lỗi hoặc vượt quota | Fail closed, retry có giới hạn, không làm hàng đợi vô hạn |
| Log, trace, metric và crash report | Không chứa password, prehash hoặc pepper |
| Backup DB và backup key store | Có phân quyền/đường quản trị riêng; đánh giá đường có thể lộ chung |
| Endpoint reset password | Hash mới dùng salt và pepper đúng phiên bản; reset token một lần dùng và hết hạn |
| Truy cập secret từ workload trái phép | Bị chặn, có log audit/cảnh báo phù hợp |

Một phép thử quan trọng là đảm bảo **không có nơi nào lưu bộ xác minh đủ để kiểm tra offline khi chỉ có DB**. Chỉ kiểm tra rằng khóa được cất ở vault chưa đủ nếu một giá trị hash chưa được bảo vệ vẫn tồn tại trong bảng hoặc log.

## 13. Bài tập tình huống

Một ứng dụng lưu hash Argon2id của 500.000 tài khoản trong PostgreSQL. Đội phát triển muốn thêm pepper để giảm rủi ro khi database backup bị rò rỉ.

Phương án A: lưu chuỗi `PEPPER_VALUE` trong bảng `settings` cùng DB rồi nối vào password trước khi hash.

Phương án B: sinh khóa HMAC ngẫu nhiên, lưu trong secret manager tách quyền với DB, gắn key version cho từng bản ghi, dùng HMAC tiền xử lý trước Argon2id và có quy trình nâng cấp hash.

**Câu hỏi 1.** Phương án nào tạo được ranh giới bảo vệ khi DB bị lộ?

**Gợi ý:** Phương án B, miễn là quyền truy cập và bản sao secret manager không bị lộ cùng DB. Phương án A cho phép người có dump DB lấy cả pepper.

**Câu hỏi 2.** Nếu đội phát triển còn lưu Argon2id hash **không có pepper** trong cột `legacy_hash`, điều gì xảy ra?

**Gợi ý:** Kẻ tấn công có thể đoán mật khẩu offline bằng `legacy_hash`, bỏ qua pepper. Cần có chính sách loại bỏ hoặc bảo vệ các bộ xác minh legacy, không coi việc thêm một trường HMAC là đủ.

**Câu hỏi 3.** Tại sao không thể chuyển ngay mọi hash cũ sang pepper mới chỉ từ DB?

**Gợi ý:** Một cách tiền xử lý HMAC cần mật khẩu gốc; hash cũ không tiết lộ mật khẩu gốc. Có thể nâng cấp khi đăng nhập thành công hoặc yêu cầu đặt lại mật khẩu theo quy trình an toàn.

**Câu hỏi 4.** Nếu secret manager bị lỗi 10 phút, có nên cho ứng dụng thử verify bằng Argon2id không có pepper không?

**Gợi ý:** Không. Điều đó phá vỡ thiết kế xác minh và có thể tạo đường bypass. Nên trả lỗi dịch vụ tạm thời, xử lý khôi phục và giữ hạn mức an toàn.

**Câu hỏi 5.** Nếu pepper version cũ bị lộ nhưng password hash Argon2id vẫn dùng cost cao, có thể kết luận không cần ứng phó không?

**Gợi ý:** Không. Với DB và pepper, đối phương có thể chạy dò đoán offline, dù KDF khiến mỗi lần thử đắt. Cần đánh giá phạm vi lộ, rotation, cảnh báo, tăng biện pháp xác thực và yêu cầu reset nếu cần.

## 14. Câu hỏi tự kiểm tra

**1. Pepper có cần được giữ riêng với salt không?**  
Có. Salt thường công khai và khác nhau theo từng mật khẩu; pepper là bí mật hệ thống, cần quản lý riêng với kho hash.

**2. Pepper có giúp chống credential stuffing khi kẻ tấn công đã biết mật khẩu đúng không?**  
Không trực tiếp. Pepper chủ yếu tăng sức chống chịu trước việc đoán offline khi dữ liệu hash bị lộ. MFA/passkey, rate limit và phát hiện hành vi giải quyết nguy cơ stuffing.

**3. Secret manager có bảo đảm pepper không bao giờ lộ không?**  
Không. Quyền truy cập sai, ứng dụng bị chiếm, log hoặc process memory có thể vẫn làm lộ bí mật. Secret manager giúp tạo ranh giới và quản trị quyền, không thay thế bảo vệ hệ thống.

**4. Tại sao chỉ lưu `pepper_id` trong DB mà không lưu pepper?**  
`pepper_id` là mã để chọn phiên bản khóa tương ứng trong kho bí mật; nó không phải chính khóa. Điều này cho phép verify bản ghi cũ và xoay vòng dần.

**5. Nếu dùng post-hash HMAC mà vẫn lưu raw KDF output thì có được lợi ích chống lộ DB không?**  
Hầu như không. Raw KDF output vẫn cho phép kiểm tra ứng viên offline; phần HMAC có thể bị bỏ qua.

**6. Xóa tài khoản có nên xóa pepper dùng chung ngay không?**  
Không. Cần xóa password verifier và credential liên quan của tài khoản; hủy pepper dùng chung có thể làm các tài khoản khác không đăng nhập được.

**7. Có thể “đổi pepper” bằng cách đổi key ID trong DB không?**  
Không. Cần tạo password verifier mới từ mật khẩu vừa được xác minh với pepper mới hoặc dùng quy trình đặt lại mật khẩu.

## Ghi nhớ cốt lõi

**Lưu pepper ngoài database** chỉ hiệu quả khi pepper thực sự được bảo vệ bởi **ranh giới quyền truy cập và sao lưu độc lập**. Secret manager, KMS hoặc HSM là những cách quản lý phù hợp tùy kiến trúc. Hãy dùng salt riêng và password KDF như Argon2id làm nền tảng, kết hợp pepper bằng một cơ chế đã được đánh giá, không lưu bất kỳ bộ xác minh chưa pepper nào có thể bị dùng để đoán mật khẩu từ DB. Đồng thời phải chuẩn bị quy trình versioning, rotation, xử lý mất/lộ khóa, giới hạn việc gọi dịch vụ bí mật và bảo vệ đầy đủ luồng đăng nhập.

## Tài liệu tham khảo

- [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html) — salt, pepper, password hashing, chiến lược trước/sau KDF và quản lý work factor.
- [OWASP Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html) — vòng đời bí mật, quyền truy cập, rotation, audit và cách quản lý trong dịch vụ.
- [OWASP Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html) — phòng vệ luồng đăng nhập và yêu cầu xác thực.
- [RFC 9106 — Argon2 Memory-Hard Function](https://www.rfc-editor.org/rfc/rfc9106) — nền tảng thuật toán và tham số Argon2id.
- [NIST SP 800-63B — Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html) — hướng dẫn về mật khẩu và bộ xác minh.
