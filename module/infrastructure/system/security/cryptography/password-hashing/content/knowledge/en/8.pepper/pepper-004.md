# Pepper trong secret manager: bảo vệ bí mật bổ sung cho password hashing

Một cơ sở dữ liệu người dùng được thiết kế đúng sẽ lưu **password hash** chứ không lưu mật khẩu bản rõ. Mỗi bản ghi có salt ngẫu nhiên riêng và một thuật toán password hashing như **Argon2id**, scrypt, bcrypt hoặc PBKDF2 với tham số chi phí phù hợp. Tuy nhiên, nếu bản sao lưu hoặc bảng người dùng bị lấy cắp, kẻ tấn công vẫn có thể thử đoán mật khẩu **ngoại tuyến** bằng dữ liệu hash mà họ nắm giữ.

**Pepper** là một bí mật bổ sung do hệ thống quản lý, được đưa vào quy trình tạo và xác minh password hash. Điểm khác với salt: **pepper phải được giữ bí mật và nằm ngoài miền lưu trữ của cơ sở dữ liệu hash**. Một cách triển khai là lưu pepper trong **secret manager** (kho quản lý bí mật) với quyền truy cập tách biệt, thay vì hardcode trong mã nguồn hoặc đặt cùng bản backup. Khi chỉ hash và salt bị lộ, đối thủ thiếu pepper để tự kiểm tra ứng viên theo đúng quy trình hệ thống đã dùng.

Pepper là một lớp phòng vệ bổ sung, không thay thế thuật toán password hashing chậm, salt riêng, mật khẩu khó đoán, MFA hoặc bảo vệ luồng đăng nhập. Bài học này tập trung vào câu hỏi: **lưu pepper ở đâu, ứng dụng lấy và sử dụng pepper thế nào, ai được quyền truy cập, và phải làm gì khi pepper bị lộ hoặc cần xoay vòng?**

## 1. Phân biệt mật khẩu, salt, pepper và khóa mã hóa

| Thành phần | Ai tạo hoặc nắm giữ? | Có bí mật không? | Thường lưu ở đâu? | Vai trò |
| --- | --- | --- | --- | --- |
| **Mật khẩu** | Người dùng chọn hoặc tạo bằng password manager | Có | Không lưu bản rõ; chỉ tồn tại tạm thời khi đăng ký/xác minh | Bí mật cần xác minh |
| **Salt** | Thư viện password hashing tạo ngẫu nhiên riêng cho mỗi bản ghi | Không | Cùng chuỗi hash hoặc bản ghi xác minh | Ngăn dùng lại phép tính và các bảng hash tính sẵn giữa nhiều tài khoản |
| **Pepper** | Hệ thống tạo bằng nguồn ngẫu nhiên an toàn | **Có** | Secret manager/KMS/HSM hoặc miền quản lý bí mật độc lập | Bổ sung yếu tố bí mật cho phép tính xác minh |
| **Tham số chi phí** | Nhóm vận hành cấu hình và hiệu chỉnh | Không | Trong định dạng hash hoặc metadata | Quy định lượng tài nguyên cần cho mỗi phép thử |
| **Khóa mã hóa backup** | Hệ thống quản lý khóa | Có | KMS/HSM hoặc cơ chế quản lý khóa chuyên dụng | Cho phép mã hóa và giải mã bản sao lưu khi được cấp quyền |

**Salt không phải một pepper nhỏ.** Hai tài khoản có thể dùng cùng pepper hệ thống nhưng phải có salt độc lập; ngược lại, biết salt không giúp kẻ tấn công lấy được pepper. Không dùng email, username, timestamp hoặc một chuỗi cấu hình công khai làm pepper.

Pepper cũng không phải khóa mã hóa để “giải mã password hash”: password hashing không có thao tác giải mã. Khi pepper bị lộ, các bản ghi hash vẫn phải được xử lý bằng thuật toán Argon2id/scrypt/bcrypt/PBKDF2 và mật khẩu ứng viên; chỉ có lớp bí mật bổ sung đã mất tác dụng.

## 2. Secret manager giải quyết bài toán gì?

Secret manager là hệ thống lưu giữ, kiểm soát truy cập và cung cấp bí mật cho danh tính ứng dụng được cấp quyền. Tùy nền tảng, hệ thống có thể hỗ trợ phiên bản bí mật, nhật ký truy cập, chính sách xoay vòng và tích hợp danh tính workload.

### Vì sao pepper không nên nằm cạnh hash?

Giả sử ứng dụng lưu hash, salt và pepper trong cùng cơ sở dữ liệu. Khi đối thủ lấy một bản dump, họ có **toàn bộ đầu vào** cần thiết để thử đoán ngoại tuyến; pepper không còn tạo ra ranh giới bảo vệ độc lập. Tương tự, việc đặt pepper trong file `.env`, cấu hình xuất chung, image container, tài liệu triển khai hoặc cùng bộ backup với hash có thể khiến cả hai lộ trong một sự cố.

Khi sử dụng secret manager, pepper được lưu dưới **đường dẫn hoặc định danh bí mật** (ví dụ minh họa `auth/password-pepper/v2`), còn CSDL chỉ chứa **định danh phiên bản không bí mật**, thuật toán, salt, tham số và dữ liệu xác minh. Danh tính chạy dịch vụ đăng nhập phải chứng minh được quyền truy cập đúng bí mật cần thiết.

### Ranh giới tin cậy cần có

```mermaid
flowchart LR
    U[Người dùng] -->|Mật khẩu qua TLS| A[Dịch vụ xác thực]
    A -->|Đọc hash, salt, pepper_id| D[(CSDL người dùng)]
    A -->|Danh tính workload và quyền đọc hạn chế| S[Secret manager]
    S -->|Pepper theo phiên bản được phép| A
    A -->|HMAC với pepper và Argon2id| V[Xác minh]
    V --> R{Khớp?}
    R -->|Có| OK[Tiếp tục đăng nhập]
    R -->|Không| NO[Từ chối]
    X[Kẻ tấn công chỉ lấy backup CSDL] -.-> D
```

Một đường tách biệt trên sơ đồ không tự động tạo ra bảo mật. Nếu cùng một tài khoản có thể tải backup, đọc secret manager và giải mã mọi khóa, kẻ tấn công chiếm tài khoản đó vẫn có thể lấy cả hash lẫn pepper. Vì vậy cần kiểm tra quyền thực tế của từng danh tính, không chỉ vị trí vật lý của tệp.

## 3. Mô hình đe dọa: pepper giúp được trong trường hợp nào?

| Kịch bản | Điều đối thủ có thể sở hữu | Giá trị của pepper lưu riêng |
| --- | --- | --- |
| Lộ **CSDL/backup chứa hash**, nhưng không lộ pepper và quyền đọc secret manager | Hash, salt, thuật toán, tham số, pepper ID | Hữu ích: đối thủ thiếu bí mật cần để tính đúng giá trị xác minh theo thiết kế |
| Lộ CSDL và **pepper** | Tất cả yếu tố cần cho xác minh ngoại tuyến | Lợi ích của pepper hầu như mất; chi phí KDF và độ mạnh mật khẩu còn quan trọng |
| Chiếm máy chủ ứng dụng đang chạy | Có thể đọc bộ nhớ, lấy bí mật đang được dùng hoặc gọi chức năng xác minh | Pepper không phải ranh giới chắc chắn trước việc chiếm quyền ứng dụng |
| Lộ file backup **đã mã hóa** nhưng không có quyền giải mã | Có file mã hóa, chưa đọc được hash | Mã hóa backup có thể chặn truy cập dữ liệu ngay từ trước lớp pepper |
| Đối thủ thử mật khẩu qua API đăng nhập | Có thể gửi ứng viên trực tuyến | Cần rate limiting, giám sát, MFA; pepper không tự giới hạn lượt thử |
| Lộ token phiên/API key còn hiệu lực | Có thể sử dụng bí mật khác trực tiếp | Pepper không bảo vệ các loại token/khóa không đi qua quy trình password hashing |

**Điều kiện quan trọng:** bản ghi lưu trong CSDL không được chứa một **verifier không cần pepper** mà đối thủ có thể dùng để tự kiểm tra mật khẩu. Nếu lưu nguyên chuỗi hash Argon2id độc lập rồi chỉ bổ sung một mã HMAC ở cột khác, kẻ tấn công có thể bỏ qua HMAC và thử đoán trực tiếp trên chuỗi Argon2id. Một thiết kế pepper đúng phải bảo đảm yếu tố bí mật tham gia vào chính **đường xác minh được lưu**, hoặc chỉ lưu đầu ra đã bảo vệ bằng pepper.

## 4. Thiết kế pepper kết hợp với thuật toán password hashing

Có nhiều thiết kế khả thi; chúng không nên được tự ghép tùy tiện mà cần một sơ đồ cụ thể, được xem xét và kiểm thử. Hai kiểu thường được thảo luận:

### 4.1. Pre-hashing pepper: HMAC trước Argon2id

Ở một thiết kế minh họa, ứng dụng dùng pepper làm **khóa HMAC**, chuyển mật khẩu thành một giá trị trung gian cố định rồi dùng giá trị này làm đầu vào của Argon2id:

```text
Mật khẩu người dùng
  -> mã hóa theo chính sách ổn định (ví dụ UTF-8)
  -> HMAC-SHA-256(key=pepper, data=nhãn-ngữ-cảnh || mật-khẩu)
  -> biểu diễn digest nhất quán (ví dụ hex ASCII)
  -> Argon2id với salt riêng và tham số chi phí
  -> lưu Argon2id hash + pepper_id (KHÔNG lưu pepper)
```

HMAC là hàm xác thực có khóa; không thay nó bằng phép nối bí mật rồi gọi SHA-256 theo một công thức tự nghĩ. Vì Argon2id nhận đầu vào đã qua HMAC có khóa bí mật, kẻ tấn công có CSDL nhưng không có pepper không thể trực tiếp kiểm tra các mật khẩu ứng viên theo đúng quy trình. Tuy nhiên, nếu pepper bị lộ, Argon2id và salt vẫn phải đủ mạnh để làm chậm thử đoán.

**Điểm đánh đổi:** thay pepper sẽ làm thay đổi giá trị HMAC của mọi mật khẩu. Không thể cập nhật mọi hash cũ chỉ bằng cách đổi pepper ID khi máy chủ không biết mật khẩu gốc; cần xác minh với pepper cũ rồi rehash, hoặc yêu cầu đặt lại mật khẩu.

### 4.2. Post-hashing pepper: HMAC trên đầu ra KDF

Một thiết kế khác là:

```text
Mật khẩu --[Argon2id + salt]--> kết quả KDF dạng byte
                                    |
                                    v
                       HMAC-SHA-256(key=pepper, data=KDF-output)
                                    |
                                    v
                      LƯU HMAC + salt + tham số + pepper_id
```

Trong cách này, **không được lưu thêm kết quả Argon2id chưa qua HMAC**, bởi nó sẽ trở thành điểm để thử đoán mà không cần pepper. Thiết kế cần giao diện KDF trả byte thô, định dạng bản ghi và so khớp an toàn được triển khai có kiểm soát; việc dùng sai hàm cấp thấp hoặc tự thiết kế định dạng có thể tạo lỗi nghiêm trọng. Nếu ứng dụng không có hỗ trợ thư viện và quy trình đánh giá thích hợp, nên ưu tiên một sơ đồ đã được hỗ trợ ổn định và kiểm chứng thay vì tự xây dựng tùy hứng.

### Khi nào nên chọn mỗi cách?

Pre-hashing với HMAC có thể tận dụng API `hash/verify` của thư viện Argon2id thông thường. Post-hashing có ưu điểm là đầu ra cuối cùng được bảo vệ bằng pepper, nhưng đòi hỏi xử lý KDF byte thô và định dạng bản ghi cẩn thận. Cả hai đều cần **pepper độc lập**, salt riêng, tham số chi phí phù hợp, quy tắc Unicode nhất quán, chính sách phiên bản và cơ chế khôi phục khi mất bí mật.

## 5. Quy tắc lưu pepper trong secret manager

### Sinh bí mật đủ mạnh

Pepper phải được tạo bằng **bộ sinh số ngẫu nhiên an toàn cho mật mã**. Với HMAC-SHA-256, có thể dùng **32 byte ngẫu nhiên** làm khóa pepper cho một phiên bản, thay vì một từ khóa do con người tự nghĩ. Thực hiện sinh và nhập bí mật qua quy trình được bảo vệ; không chép giá trị thật vào bài hướng dẫn, mã nguồn, commit, log hoặc ticket công khai.

### Phân quyền tối thiểu

- Dùng **danh tính workload** của dịch vụ xác thực thay cho thông tin xác thực lâu dài được nhúng trong code khi nền tảng hỗ trợ.
- Cấp quyền chỉ đọc **đúng các phiên bản pepper được phép dùng**; dịch vụ đăng nhập không cần quyền tạo, xóa, chỉnh sửa hoặc xuất mọi bí mật của tổ chức.
- Tách vai trò **người quản lý chính sách/phiên bản** với vai trò **dịch vụ xác minh**, đồng thời giới hạn các dịch vụ khác không được đọc pepper.
- Hạn chế quyền của tác vụ sao lưu CSDL: không cấp quyền đọc pepper cho công cụ backup chỉ vì nó cần đọc dữ liệu người dùng.
- Với môi trường dev/test, dùng pepper riêng không có giá trị trong production; không sao chép pepper production sang môi trường kiểm thử.
- Đặt cảnh báo khi truy cập secret bất thường, sửa chính sách IAM, thay quyền KMS hoặc đọc nhiều phiên bản cũ ngoài dự kiến.

### Không gắn pepper với image hoặc backup

Pepper không nên nằm trong Git, tệp cấu hình đóng gói trong container, biến môi trường được xuất vào artifact, ảnh snapshot máy, log khởi động, crash dump không được bảo vệ hoặc file `.env` sao lưu cùng CSDL.

**Biến môi trường không phải secret manager.** Một biến môi trường có thể là kênh đưa bí mật vào tiến trình, nhưng phạm vi truy cập, sự tồn tại trong process memory, khả năng bị ghi lại và vòng đời của nó vẫn phải được phân tích. Tương tự, một cơ chế gắn Kubernetes Secret chưa tự bảo đảm rằng dữ liệu và quyền truy cập đã tách khỏi backup hoặc tài khoản có đặc quyền.

### Dùng KMS/HSM khi phù hợp

Một số môi trường hỗ trợ **khóa HMAC không thể xuất** trong KMS/HSM và cho phép ứng dụng yêu cầu dịch vụ tính MAC. Khi đó thiết kế có thể giảm nguy cơ phải đưa byte pepper vào bộ nhớ ứng dụng, nhưng phải đánh giá giới hạn API, chi phí, độ trễ, khả năng sẵn sàng và dữ liệu được gửi tới dịch vụ. Không giả định mọi secret manager đều có API MAC hoặc đặc tính khóa không thể xuất.

## 6. Tích hợp ứng dụng: lấy pepper theo phiên bản và xác minh

Thiết kế bản ghi người dùng có thể tách metadata:

```yaml
# Minh họa cấu trúc logic, không chứa dữ liệu xác thực thật
password_verifier:
  algorithm: argon2id
  encoded_hash: "$argon2id$v=19$m=65536,t=3,p=1$<salt>$<hash>"
  pepper_id: "pepper-v2"
  input_policy: "utf8-exact-v1"
```

`pepper_id` là **định danh công khai**, dùng để chỉ đúng phiên bản cần lấy từ secret manager, không phải giá trị pepper. Bản ghi Argon2id chứa salt và tham số chi phí. Trường `input_policy` giúp kiểm soát quy tắc mã hóa/chuẩn hóa Unicode, tránh vô tình đổi bí mật khi nâng cấp hệ thống.

### Ví dụ Python với argon2-cffi và HMAC-SHA-256

Ví dụ dưới đây minh họa **pre-hashing pepper** và dùng giao diện `PasswordHasher` của `argon2-cffi`. Lớp `PepperProvider` là hợp đồng tích hợp: phần cài đặt thực tế phải lấy bí mật từ secret manager theo danh tính workload và quyền đã cấp. Mã ví dụ **không tạo pepper cố định**, không in pepper và không cung cấp cơ chế lưu pepper tại chỗ.

```python
import hashlib
import hmac
from dataclasses import dataclass
from typing import Protocol

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError


class PepperUnavailable(Exception):
    """Không thể dùng pepper: lỗi hạ tầng, cần xử lý riêng."""


class PepperProvider(Protocol):
    def get_pepper(self, pepper_id: str) -> bytes:
        """Đọc phiên bản pepper được phép từ secret manager."""
        ...


@dataclass(frozen=True)
class PasswordRecord:
    encoded_hash: str
    pepper_id: str


hasher = PasswordHasher(
    time_cost=3,
    memory_cost=65536,  # KiB; ví dụ khoảng 64 MiB mỗi phép tính
    parallelism=1,
)

CURRENT_PEPPER_ID = "pepper-v2"  # ID không bí mật
DOMAIN = b"password-pepper:v1\x00"


def prep_with_pepper(password: str, pepper: bytes) -> str:
    # Chính sách ví dụ: giữ nguyên chuỗi Unicode, mã hóa UTF-8.
    # Hệ thống thật cần giới hạn độ dài và quy tắc Unicode đồng nhất.
    if len(pepper) < 32:
        raise PepperUnavailable("Pepper configuration invalid")
    digest = hmac.new(
        pepper,
        DOMAIN + password.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()
    return digest  # 64 ký tự ASCII; không phải password hash lưu vào CSDL


def register_password(
    password: str, provider: PepperProvider
) -> PasswordRecord:
    pepper = provider.get_pepper(CURRENT_PEPPER_ID)
    prepared = prep_with_pepper(password, pepper)
    return PasswordRecord(
        encoded_hash=hasher.hash(prepared),
        pepper_id=CURRENT_PEPPER_ID,
    )


def verify_and_upgrade(
    candidate: str,
    record: PasswordRecord,
    provider: PepperProvider,
) -> tuple[bool, PasswordRecord | None]:
    # Chỉ đọc pepper theo ID của bản ghi, không thử đoán phiên bản.
    # Lỗi đọc secret phải được truyền lên để xử lý như lỗi dịch vụ.
    old_pepper = provider.get_pepper(record.pepper_id)
    prepared = prep_with_pepper(candidate, old_pepper)

    try:
        hasher.verify(record.encoded_hash, prepared)
    except (VerificationError, InvalidHashError):
        return False, None

    need_upgrade = (
        record.pepper_id != CURRENT_PEPPER_ID
        or hasher.check_needs_rehash(record.encoded_hash)
    )
    if not need_upgrade:
        return True, None

    # Sau xác minh thành công, dùng pepper hiện hành và salt mới.
    new_record = register_password(candidate, provider)
    return True, new_record
```

Khi tích hợp vào đăng nhập, ứng dụng lưu `PasswordRecord` trong CSDL. Nếu `verify_and_upgrade` trả `(True, new_record)`, hãy cập nhật hash **có điều kiện theo bản ghi cũ** trong một giao dịch phù hợp, tránh ghi đè một lần đổi mật khẩu vừa xảy ra. Nếu `new_record` là `None`, không cần cập nhật.

Hàm `get_pepper` chưa có cài đặt; việc kết nối tới secret manager phụ thuộc nền tảng. Cài đặt cần phân biệt rõ **không tìm được phiên bản**, **không có quyền**, **hết hạn xác thực**, **timeout** và **secret manager tạm thời không sẵn sàng**. Các lỗi đó không phải bằng chứng người dùng nhập sai mật khẩu. Không tự động bỏ qua HMAC hoặc chuyển sang kiểm tra một hash không pepper để “cứu” đăng nhập.

**Giới hạn ví dụ:** phần mã chỉ minh họa đường tính hash/verify/rehash. Trong sản phẩm còn cần xử lý kích thước đầu vào để chống cạn tài nguyên, giới hạn yêu cầu đồng thời, thông báo lỗi không lộ tài khoản, TLS, MFA, quản lý phiên, chính sách Unicode có phiên bản và kiểm tra rò rỉ mật khẩu phổ biến. Không log mật khẩu, HMAC trung gian, pepper hoặc bản dump bộ nhớ.

## 7. Đọc bí mật theo mỗi yêu cầu hay dùng cache?

Cả hai cách đều có đánh đổi về độ trễ, khả năng sẵn sàng và phạm vi ảnh hưởng nếu tiến trình ứng dụng bị chiếm.

| Cách truy cập | Lợi ích | Rủi ro và lưu ý |
| --- | --- | --- |
| Gọi secret manager cho **mỗi lần xác minh** | Quyền truy cập và trạng thái bí mật có thể được kiểm tra gần thời điểm sử dụng; ít phải giữ cache ứng dụng | Độ trễ, chi phí API, rate limit, lỗi mạng; gây áp lực lên secret manager khi đăng nhập tăng đột biến |
| Cache pepper **trong bộ nhớ tiến trình** có thời hạn và giới hạn | Giảm độ trễ và phụ thuộc vào API trên mỗi đăng nhập | Bí mật tồn tại trong RAM; thay đổi quyền/xoay vòng không có hiệu lực ngay với cache cũ; cần quản lý timeout, TTL, làm mới và khởi động lại |
| Dùng **MAC API của KMS/HSM** nếu hỗ trợ | Có thể không cần xuất khóa thô vào tiến trình | Phụ thuộc tính năng nhà cung cấp, chi phí/độ trễ mỗi phép MAC và ranh giới dữ liệu gửi tới dịch vụ |

Hãy chọn theo SLO xác thực và mô hình đe dọa cụ thể. Với cache, cần giới hạn phiên bản được phép đọc và thời gian lưu, tránh vô tình giữ toàn bộ lịch sử pepper vô hạn. Với mọi lựa chọn, phải bảo đảm secret manager không trở thành điểm nghẽn hoặc đích DoS khi hệ thống chịu tải.

### Khi secret manager không sẵn sàng

- Nếu không thể lấy pepper cần thiết và không có cache còn hợp lệ, **không thể xác minh đúng**; trả lỗi dịch vụ hoặc tạm từ chối đăng nhập với thông điệp chung, giữ nguyên trạng thái mật khẩu.
- **Không fail-open** bằng cách bỏ pepper, dùng khóa mặc định, trả thành công hoặc tự tạo pepper mới rồi ghi đè hash.
- Thử lại có giới hạn với backoff ở tầng truy cập secret; không nhân số lần gọi vô hạn từ mỗi lượt đăng nhập và gây quá tải dây chuyền.
- Giám sát độ trễ, số lần thất bại, tuổi cache và lỗi theo phiên bản; log metadata vận hành đủ để điều tra nhưng không log byte bí mật hoặc mật khẩu.
- Xác định kế hoạch khôi phục quyền truy cập và các kịch bản mất bí mật trong diễn tập vận hành.

## 8. Xoay vòng pepper: điểm khó nhất của vòng đời

Một pepper dùng chung cho nhiều tài khoản khác với mật khẩu người dùng. Thay pepper khiến giá trị trung gian HMAC (hoặc đầu ra đã bảo vệ bằng pepper) thay đổi, nên hash lưu cũ **không tự chuyển sang phiên bản mới**.

### Mô hình phiên bản và chuyển đổi dần

Giả sử hệ thống đang dùng `pepper-v1` và cần chuyển sang `pepper-v2`:

1. **Tạo `pepper-v2` bằng nguồn ngẫu nhiên an toàn** và lưu vào secret manager với chính sách quyền mới. Không ghi bí mật thật vào migration, mã nguồn hoặc bản backup CSDL.
2. **Đổi phiên bản hiện hành** để đăng ký/đổi mật khẩu mới dùng `pepper-v2`; giữ quyền đọc `pepper-v1` cho các bản ghi cũ theo thời hạn chuyển đổi đã phê duyệt.
3. **Mỗi lần đăng nhập với bản ghi v1**, lấy v1 để xác minh; chỉ sau khi đúng mới dùng v2 để tạo hash mới với salt mới và cập nhật `pepper_id = v2`.
4. **Theo dõi tỷ lệ bản ghi đã chuyển** qua metadata `pepper_id`, không phân tích mật khẩu hay HMAC trung gian. Xem xét tài khoản lâu không đăng nhập hoặc đã vô hiệu hóa.
5. **Ngừng đọc v1 khi xử lý hết hoặc đặt lại mật khẩu** của những tài khoản còn phụ thuộc vào v1. Việc xóa bí mật cũ phải được phối hợp với chính sách phục hồi backup và điều tra.

```mermaid
flowchart TD
    A[(Bản ghi: pepper_id=v1)] --> B[Người dùng nhập mật khẩu]
    B --> C[Secret manager cấp pepper-v1]
    C --> D[HMAC với v1 rồi verify Argon2id]
    D --> E{Khớp?}
    E -->|Không| F[Từ chối đăng nhập]
    E -->|Có| G[Secret manager cấp pepper-v2]
    G --> H[HMAC với v2 rồi hash Argon2id và salt mới]
    H --> I[(Cập nhật có điều kiện: pepper_id=v2)]
```

**Tài khoản không đăng nhập** không thể được tự động rehash sang pepper mới nếu ứng dụng không có mật khẩu bản rõ. Khi muốn vô hiệu hóa hoàn toàn v1, có thể yêu cầu những tài khoản còn dùng v1 hoàn tất quy trình đặt lại mật khẩu an toàn trước khi đăng nhập trở lại.

### Khi pepper bị lộ thì khác gì xoay vòng định kỳ?

Nếu nghi ngờ pepper bị lộ, hãy giả định đối thủ có thể thử đoán ngoại tuyến trên mọi hash đã lấy được và được bảo vệ bởi pepper đó. **Đổi pepper sau sự cố không thu hồi được file/hash đã bị đánh cắp cùng pepper cũ.** Cần đánh giá thời gian lộ, tập người dùng ảnh hưởng, độ mạnh password hashing, nguy cơ mật khẩu yếu và các dấu hiệu chiếm tài khoản.

Hướng ứng phó có thể gồm: cô lập quyền truy cập bí mật, thu hồi danh tính hoặc phiên bị chiếm, tạo pepper mới, yêu cầu đặt lại mật khẩu theo mức rủi ro, nâng cấp hash, giám sát đăng nhập bất thường và phối hợp thông báo sự cố theo quy định. Đừng đơn giản xóa pepper cũ ngay khi vẫn còn tài khoản phụ thuộc vào nó mà chưa có phương án reset, trừ khi mức độ sự cố yêu cầu vô hiệu hóa truy cập khẩn cấp.

## 9. Backup, khôi phục và mất pepper

Backup CSDL thường chứa `pepper_id` và hash, **không được chứa giá trị pepper**. Mặt khác, hệ thống cần có khả năng khôi phục các **phiên bản pepper cần thiết** khi restore một bản backup hợp lệ.

Hai yêu cầu tưởng mâu thuẫn nhưng phải cùng được đáp ứng:

- **Tách miền tin cậy:** sao lưu pepper (nếu chính sách yêu cầu) trong một cơ chế bí mật được bảo vệ và cấp quyền **độc lập** với backup CSDL, có mã hóa và kiểm soát truy cập riêng.
- **Khả năng phục hồi:** quy trình restore phải biết bản backup chứa những phiên bản `pepper_id` nào, ai được quyền khôi phục phiên bản đó và cách kiểm tra mà không xuất pepper ra log hoặc file tạm.

Nếu một phiên bản pepper bị mất vĩnh viễn và không còn bản sao bảo vệ hoặc cơ chế truy cập hợp lệ, ứng dụng **không thể xác minh mật khẩu** của các bản ghi phụ thuộc phiên bản đó bằng quy trình cũ. Giải pháp thực tế là quy trình khôi phục tài khoản/đặt lại mật khẩu với xác minh danh tính phù hợp; không nên lưu một bản “phương án dự phòng” không pepper trong CSDL vì điều đó vô hiệu hóa mục tiêu của pepper.

Nếu có yêu cầu lưu trữ dài hạn vì tuân thủ, cần đánh giá trách nhiệm bảo vệ những phiên bản pepper cũ. Giữ bí mật vĩnh viễn làm tăng bề mặt bị lộ; xóa quá sớm khiến backup lịch sử không thể restore xác minh. Quyết định cần dựa trên vòng đời backup, nhu cầu phục hồi và chính sách bảo mật, không chọn bằng một thời hạn chung cho mọi dự án.

## 10. Quan sát và kiểm thử thiết kế pepper

### Các dấu hiệu cần giám sát

| Chỉ số hoặc sự kiện | Câu hỏi cần trả lời |
| --- | --- |
| Số lần đọc pepper theo workload và phiên bản | Có truy cập bất thường từ một dịch vụ hoặc môi trường không được phép không? |
| Lỗi quyền truy cập, timeout, phiên bản không tồn tại | Dịch vụ có thể xác minh ổn định không? |
| Độ trễ xác minh và tiêu thụ RAM/CPU | Tham số Argon2id có gây nghẽn khi tải tăng không? |
| Tỷ lệ bản ghi theo `pepper_id` | Migration sang pepper mới đã tiến đến đâu? |
| Số lượt login bị lỗi hạ tầng khác với sai mật khẩu | Có đang biến lỗi secret manager thành cảnh báo sai mật khẩu không? |
| Thay đổi chính sách IAM/KMS, audit thất bại | Có sự kiện nào ảnh hưởng ranh giới bảo mật của pepper không? |

Metric và log nên dùng **định danh và kết quả vận hành**, không ghi byte pepper, password, HMAC đầu vào/đầu ra hoặc nguyên chuỗi xác minh nhạy cảm. Quyền xem audit log cũng cần giới hạn.

### Ma trận kiểm thử tối thiểu

| Kiểm thử | Kỳ vọng |
| --- | --- |
| Đăng ký rồi đăng nhập với cùng mật khẩu và đúng pepper ID | Xác minh thành công |
| Sai mật khẩu khi pepper đúng | Từ chối, không tạo hash mới |
| Không có quyền đọc pepper ID của bản ghi | Từ chối xác minh do lỗi hạ tầng, không fail-open |
| Hash bị lộ nhưng không có pepper | Không có verifier độc lập để thử trực tiếp không dùng pepper |
| Hai tài khoản dùng cùng mật khẩu | Hash khác nhau nhờ salt ngẫu nhiên riêng |
| Xoay pepper từ v1 sang v2 | Verify v1 thành công rồi ghi hash/salt mới với v2 |
| Tài khoản chưa đăng nhập trong quá trình xoay | Vẫn xác minh được khi còn v1 hoặc đi qua luồng reset nếu v1 đã được thu hồi |
| Đổi tham số Argon2id nhưng pepper không đổi | Rehash sau đăng nhập hợp lệ, không cần đổi mật khẩu |
| Lỗi timeout của secret manager | Có retry giới hạn và thông báo chung; không tự động chấp nhận |
| Restore backup với bản ghi pepper ID cũ | Có quy trình khôi phục phiên bản bí mật độc lập hoặc reset mật khẩu |

Đặc biệt, cần kiểm tra **tính nhất quán giữa các replica dịch vụ đăng nhập**: mọi replica phải nhận cùng phiên bản cấu hình và có quyền đọc những pepper cần thiết. Nếu một replica dùng v1 và replica khác dùng v2 mà không dựa vào `pepper_id` của bản ghi, các lỗi đăng nhập gián đoạn rất khó chẩn đoán.

## 11. Các sai lầm phổ biến

| Sai lầm | Tại sao nguy hiểm? | Cách sửa |
| --- | --- | --- |
| Lưu pepper chung bảng hoặc cùng backup với hash | Đối thủ có cả dữ liệu để thử đoán | Giữ pepper ở secret manager độc lập, tách quyền và backup |
| Hardcode pepper trong mã nguồn hoặc image | Bí mật lan sang Git, artifact và nhiều môi trường | Phát hành bí mật bằng quy trình quản lý và danh tính workload |
| Gọi `SHA256(pepper || password)` rồi cho rằng đủ để lưu mật khẩu | Hash nhanh vẫn có thể bị thử đoán nếu pepper lộ; công thức MAC tùy biến dễ mắc lỗi | Dùng HMAC có khóa và password hashing chuyên dụng với salt/chi phí |
| Lưu cả hash Argon2id chưa pepper và HMAC bổ sung | Đối thủ có thể bỏ qua lớp HMAC để thử trực tiếp | Chỉ lưu verifier phụ thuộc pepper theo sơ đồ được thiết kế |
| Coi `pepper_id` phải giữ bí mật | ID thường nằm trong metadata và không có vai trò của bí mật | Giữ bí mật **byte pepper**, bảo vệ quyền truy cập secret |
| Cho job backup CSDL quyền đọc pepper | Một tài khoản bị chiếm lấy được cả hash lẫn pepper | Tách quyền theo nhiệm vụ và môi trường |
| Cứ đổi pepper là mọi hash đã lưu tự an toàn hơn | Hash cũ không thay đổi nếu không có mật khẩu để tạo lại | Rehash sau đăng nhập đúng hoặc đặt lại mật khẩu |
| Mất pepper nhưng vẫn giữ một đường verify không pepper | Đường dự phòng phá hủy lớp bảo vệ | Dùng quy trình khôi phục bí mật hoặc reset mật khẩu |
| Ghi pepper, HMAC hoặc mật khẩu vào log để debug | Tạo nguồn rò rỉ mới, thường tồn tại lâu trong hệ thống giám sát | Ghi sự kiện và mã lỗi đã lọc bí mật |
| Đặt chi phí Argon2id quá cao để bù mật khẩu yếu | Tăng nguy cơ cạn CPU/RAM và DoS mà không sửa được mật khẩu dễ đoán | Đo tải, chặn mật khẩu phổ biến, hỗ trợ MFA và password manager |

## 12. Bài tập tình huống

### Tình huống A — Có secret manager nhưng vẫn mất lợi ích

Ứng dụng lưu pepper trong secret manager và hash Argon2id không pepper trong CSDL; khi đăng nhập, hệ thống kiểm tra Argon2id rồi mới tính thêm HMAC để ghi log thành công.

**Câu hỏi:** Kẻ tấn công lấy backup CSDL có cần pepper để thử đoán ngoại tuyến không?

**Gợi ý trả lời:** Không. Hash Argon2id chưa pepper đã là một verifier đầy đủ. HMAC dùng ở bước ghi log không bảo vệ đường xác minh đã bị lộ. Cần thiết kế lại để dữ liệu lưu **phụ thuộc pepper** và không chứa verifier có thể dùng độc lập.

### Tình huống B — Secret manager có lỗi mạng

Một replica không đọc được pepper và nhóm phát triển đề xuất cho đăng nhập dùng `argon2.verify` trực tiếp trên mật khẩu để tránh ảnh hưởng người dùng.

**Câu hỏi:** Có nên dùng đường bỏ pepper không?

**Gợi ý trả lời:** Không. Đó là fail-open hoặc yêu cầu tạo một verifier không pepper, phá vỡ lớp bảo vệ. Nên phân biệt lỗi hạ tầng với sai mật khẩu, dùng cache hợp lệ nếu có theo chính sách, retry giới hạn và phục hồi kết nối.

### Tình huống C — Pepper v1 cần bị thu hồi

Có 200.000 tài khoản dùng `pepper-v1`; sau một tháng triển khai v2 chỉ 60% tài khoản đăng nhập và được rehash.

**Câu hỏi:** Có thể xóa v1 ngay mà vẫn xác minh 40% tài khoản còn lại không?

**Gợi ý trả lời:** Không nếu không còn cơ chế khôi phục bí mật hoặc mật khẩu. Phải giữ v1 trong giai đoạn chuyển đổi có kiểm soát hoặc đưa 40% còn lại qua quy trình đặt lại mật khẩu trước khi thu hồi v1.

### Tình huống D — Bản backup mã hóa và pepper độc lập

Đối thủ lấy được file backup mã hóa, nhưng chưa có khóa giải mã, không có pepper và không có quyền truy cập ứng dụng.

**Câu hỏi:** Lớp bảo vệ nào đang hoạt động?

**Gợi ý trả lời:** Mã hóa backup trước hết ngăn đọc hash. Nếu sau này hash bị lộ, pepper độc lập và chi phí password hashing tạo thêm lớp phòng vệ. Cần kiểm tra chính sách khóa mã hóa và quyền secret manager để xác nhận sự độc lập là có thật.

### Tình huống E — Pepper bị lộ cùng hash

Một tài khoản vận hành có quyền đọc cả CSDL và pepper bị chiếm. Đội vận hành đổi sang pepper mới rồi tuyên bố không còn rủi ro.

**Câu hỏi:** Điều gì còn tồn tại?

**Gợi ý trả lời:** Đối thủ có thể vẫn giữ bản hash và pepper cũ để thử đoán ngoại tuyến. Việc chuyển phiên bản mới bảo vệ dữ liệu về sau khi được rehash, nhưng không xóa dữ liệu đã mất. Cần đánh giá phạm vi sự cố, quyền bị lộ, độ mạnh hash và mật khẩu, xử lý tài khoản/phiên, reset theo rủi ro và giám sát khai thác.

## 13. Checklist áp dụng trong sản phẩm

1. **Xác định mục tiêu:** pepper có bổ sung được ranh giới bí mật khi CSDL hoặc backup bị lộ không, hay các tài khoản đang có quyền truy cập cả hai?
2. **Chọn sơ đồ xác minh:** dữ liệu lưu phải phụ thuộc pepper; không lưu kèm verifier có thể bị thử đoán mà không cần pepper.
3. **Giữ Argon2id hoặc password hashing chuyên dụng:** salt riêng và tham số chi phí được đo đạc; pepper không thay thế chống dò đoán bằng KDF.
4. **Sinh và giữ bí mật:** pepper lấy từ CSPRNG, lưu trong secret manager/KMS/HSM với quyền tối thiểu, tách môi trường và không đưa vào backup CSDL.
5. **Phiên bản hóa:** lưu `pepper_id` không bí mật cho từng bản ghi; xác minh với đúng phiên bản, dùng phiên bản hiện hành để tạo hash mới.
6. **Kế hoạch rotation và recovery:** xác minh được bản ghi cũ trong cửa sổ chuyển đổi, rehash sau đăng nhập đúng, có luồng reset cho tài khoản lâu không hoạt động.
7. **Xử lý lỗi đúng:** secret manager lỗi không được dẫn đến bỏ pepper hoặc chấp nhận đăng nhập; triển khai quan sát, cảnh báo và retry có giới hạn.
8. **Bảo vệ hệ thống:** HTTPS/TLS, MFA, giới hạn tốc độ, quản lý phiên, chống rò rỉ log, bảo vệ backup và giảm quyền trên cả kho dữ liệu lẫn kho bí mật.

**Pepper trong secret manager chỉ phát huy tác dụng khi đó là một bí mật thực sự độc lập với nơi lưu password hash và luôn tham gia đường xác minh.** Thiết kế thành công kết hợp Argon2id/scrypt/bcrypt/PBKDF2 với salt và chi phí phù hợp, quản lý pepper theo phiên bản, phân quyền chặt chẽ, xử lý lỗi an toàn và quy trình chuyển đổi khi xoay vòng hoặc ứng phó sự cố.
