# Ngăn ghi log mật khẩu trong quy trình đăng ký tài khoản

## 1. Vì sao password hashing tốt vẫn có thể bị vô hiệu hóa bởi log?

Trong quy trình **đăng ký tài khoản**, người dùng phải cung cấp mật khẩu cho hệ thống qua một kênh bảo mật để hệ thống tạo password hash. Mật khẩu dạng rõ chỉ nên xuất hiện tạm thời tại những thành phần thực sự cần xử lý nó. Nếu bất kỳ tầng nào ghi giá trị ấy vào **application log, access log, trace, error report hoặc analytics**, kẻ có quyền đọc log có thể lấy được mật khẩu **mà không cần dò đoán password hash**.

**Ngăn ghi log mật khẩu** là thực hành bảo đảm mật khẩu và các bí mật xác thực không bị sao chép vào hệ thống quan sát, thông báo lỗi, bản ghi kiểm toán hoặc dữ liệu hỗ trợ kỹ thuật. Đây là yêu cầu **xuyên suốt nhiều tầng**, không chỉ là việc xóa một câu lệnh `print(password)`.

Bài **“Ngăn ghi log mật khẩu”** thuộc chương **Đăng ký tài khoản**, trong module **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING**. Module giúp lưu và xác minh mật khẩu an toàn trước nguy cơ dò đoán ngoại tuyến, phân biệt password hashing với mã hóa thông thường, so sánh Argon2id, bcrypt, scrypt, PBKDF2 và thực hành salt, work factor, nâng cấp hash, bảo vệ luồng đăng nhập. Nếu password đã lộ trong log thì việc chọn KDF mạnh, salt riêng và cost phù hợp **không bảo vệ được chính bản mật khẩu dạng rõ đó**.

Sau bài này, bạn có thể:

- Nhận diện những điểm dễ vô tình ghi mật khẩu trong luồng đăng ký từ trình duyệt đến database và hệ thống giám sát.
- Phân biệt **ghi sự kiện đăng ký an toàn** với **ghi payload, exception hoặc dữ liệu xác thực**.
- Thiết kế log theo **danh sách trường cho phép** (*allowlist*) và dùng che giấu dữ liệu (*redaction*) như lớp phòng vệ bổ sung.
- Viết ví dụ dịch vụ tạo Argon2id hash mà không log password hoặc confirmation password.
- Kiểm thử bằng mật khẩu canary và kiểm soát log tại gateway, middleware, APM, ORM, hàng đợi và nền tảng báo lỗi.
- Xây dựng phương án xử lý khi phát hiện mật khẩu đã bị ghi vào log.

## 2. Mô hình đe dọa: log là một bản sao dữ liệu khác

Một kho dữ liệu xác thực được thiết kế tốt chỉ lưu **salt + password hash + tham số KDF**, không lưu mật khẩu dạng rõ. Tuy nhiên, log thường có vòng đời riêng:

- Được chuyển đến máy thu log tập trung, công cụ APM, hệ thống SIEM hoặc dịch vụ bên thứ ba.
- Được nhiều nhóm người truy cập hơn database xác thực.
- Có thể được sao lưu, nhân bản, lập chỉ mục tìm kiếm và giữ lại lâu hơn dự kiến.
- Có thể xuất hiện trong alert, ticket hỗ trợ, ảnh chụp màn hình hay trao đổi nhóm.
- Có thể chứa request body **trước khi** ứng dụng kịp băm mật khẩu.

Vì vậy, một log chứa password dạng rõ tạo thêm đường lộ dữ liệu bên cạnh rủi ro bị đánh cắp password hash.

```mermaid
flowchart TD
    A["Form đăng ký: mật khẩu dạng rõ"] --> B["HTTPS, CDN, gateway, reverse proxy"]
    B --> C["Middleware / framework / validation"]
    C --> D["Registration service"]
    D --> E["Password KDF: Argon2id, scrypt, bcrypt, PBKDF2"]
    E --> F["Database: chỉ lưu hash record"]
    B -. "Rủi ro: body logging" .-> L["Log / trace / APM / SIEM"]
    C -. "Rủi ro: debug, exception" .-> L
    D -. "Rủi ro: object dump, audit" .-> L
    F -. "Rủi ro: SQL bind logging" .-> L
```

Các đường nét đứt là **điểm cần ngăn rò rỉ**, không phải luồng dữ liệu nên triển khai. Trong một thiết kế hợp lệ, thông tin đi vào log chỉ là **metadata cần thiết và đã được kiểm soát**.

### Phân loại dữ liệu cần bảo vệ

| Loại dữ liệu | Ví dụ | Quy tắc ghi log |
| --- | --- | --- |
| **Mật khẩu dạng rõ** | `password`, `new_password`, `confirm_password`, `passphrase` | **Không bao giờ ghi giá trị.** |
| **Bí mật xác thực tương đương** | OTP, recovery code, reset token, session token, API key, pepper | **Không ghi giá trị**; áp dụng chính sách bí mật riêng. |
| **Password hash record** | Chuỗi Argon2id PHC, bcrypt MCF, các trường salt/hash của scrypt hoặc PBKDF2 | Không xuất nguyên record vào log; bản hash bị lộ có thể bị thử đoán ngoại tuyến. |
| **Định danh cá nhân** | Email, số điện thoại, địa chỉ IP | Ghi tối thiểu và theo chính sách riêng tư; tránh đưa nguyên giá trị vào log chung khi không cần. |
| **Metadata sự kiện** | Mã sự kiện, kết quả, thời điểm, request ID do máy chủ sinh, nhóm lỗi | Có thể ghi nếu cần vận hành, đã giới hạn trường và thời gian lưu. |
| **Tham số KDF tổng hợp** | Thuật toán đang dùng, nhóm cost, số lượng record cần nâng cấp | Có thể dùng cho metric/giám sát nếu không kèm hash, salt và mật khẩu. |

**Salt không cần bí mật về mặt mật mã**, nhưng điều đó không có nghĩa phải ghi salt hoặc cả password hash record vào log. Log chỉ nên chứa những dữ liệu thực sự có giá trị vận hành.

## 3. Những nơi mật khẩu dễ bị ghi ngoài ý muốn

| Thành phần | Nguồn rò rỉ thường gặp | Kiểm soát ưu tiên |
| --- | --- | --- |
| **Frontend / mobile app** | `console.log(formValues)`, devtools, analytics, crash report chứa state của form. | Không log form chứa password; cấm gửi trường nhạy cảm vào analytics, lỗi và telemetry. |
| **CDN / WAF / API gateway** | Ghi toàn bộ body để debug, ghi request mẫu khi phát hiện bot hoặc lưu bản HAR. | Tắt body capture cho endpoint đăng ký/đăng nhập/đổi mật khẩu; kiểm tra cấu hình của nhà cung cấp. |
| **Reverse proxy / web server** | Access log tùy biến chứa POST body, header bí mật hoặc query có credential. | Chỉ log method/path đã lọc, mã trạng thái, latency, request ID; không log body hoặc header Authorization/Cookie. |
| **Middleware** | Middleware “log mọi request/response” hoặc `repr(request)`. | Đặt chính sách loại trừ auth route; không đọc và ghi `request.body` vào logger. |
| **Framework validation** | Lỗi schema kèm `input` là toàn bộ giá trị người dùng gửi. | Không serialize toàn bộ validation error cho auth route; chỉ dùng mã lỗi an toàn. |
| **Application / service** | `logger.debug(payload)`, `model_dump()`, `asdict(command)`, dump biến cục bộ. | Không log DTO chứa bí mật; chỉ xây log event theo allowlist. |
| **Exception handler / APM** | Stack trace có `locals`, request body, breadcrumb hay đối số hàm. | Vô hiệu hóa capture bí mật; cấu hình lọc ở SDK **và** máy thu. |
| **ORM / database driver** | SQL bind parameters, truy vấn raw chứa mật khẩu hoặc bản hash. | Chỉ lưu **hash**, không truyền password rõ vào SQL; giới hạn SQL parameter logging. |
| **Queue / event bus** | Phát `RegistrationRequested` chứa password rồi lưu/trace message. | Không đưa mật khẩu vào sự kiện, job hoặc hàng đợi không cần bí mật; hash trong boundary phù hợp. |
| **Hỗ trợ và vận hành** | HAR export, ảnh chụp request, ticket, chatbot nội bộ, bản tái hiện lỗi. | Có hướng dẫn không thu thập mật khẩu, quy trình làm sạch trước khi chia sẻ. |

**Không được hiểu “chỉ cần tắt log trong application” là đủ.** Một gateway được đặt trước backend vẫn có thể ghi request body; error tracker có thể lấy form state mà backend không hề biết.

### Phân biệt một vài kiểu ghi log

```python
# KHÔNG AN TOÀN: có thể chứa password/confirmation.
logger.debug("register payload=%s", request_json)
logger.info("registration=%r", registration_form)
logger.error("invalid registration: %s", validation_exception_with_input)

# KHÔNG AN TOÀN: tự động dump toàn DTO dù chỉ muốn debug.
logger.debug("payload=%s", registration_model.model_dump())

# TỐT HƠN: chỉ phát event có mã và định danh truy vết an toàn.
logger.info(
    "registration_rejected",
    extra={"event_code": "invalid_registration_data", "request_id": request_id},
)
```

Mẫu cuối chỉ an toàn nếu logger, formatter, middleware và hệ thống thu log **không tự động nối thêm body hoặc biến cục bộ** vào cùng bản ghi.

## 4. Nguyên tắc chính: chỉ ghi những trường được phép

Thay vì ghi toàn bộ request rồi tìm cách xóa các trường nhạy cảm, hãy **tạo sự kiện log mới từ đầu bằng các trường đã được phê duyệt**:

```text
registration_succeeded:
    event_code: "registration_created"
    request_id: "<server-generated-id>"
    result: "success"
    duration_bucket: "100-250ms"

registration_rejected:
    event_code: "registration_invalid_input"
    request_id: "<server-generated-id>"
    result: "rejected"
```

Đây là những mẫu metadata minh họa; không chứa request body, password, password confirmation, reset token, access token hoặc full hash record. Tùy hệ thống, có thể thêm loại client được cho phép, mã phiên bản API hoặc nhóm lỗi đã chuẩn hóa; vẫn phải tuân thủ chính sách quyền riêng tư và hạn chế định danh người dùng.

### Allowlist tốt hơn chỉ dựa vào denylist

**Allowlist**: chỉ tạo và ghi các trường biết trước như `event_code`, `request_id`, `result`, `duration_bucket`. Nếu DTO đăng ký có thêm trường `recovery_code` trong tương lai, nó **không tự xuất hiện** trong log.

**Denylist/redaction**: nhận toàn bộ đối tượng rồi lọc những khóa có tên `password`, `pass`, `confirmPassword`, `secret`… Cách này dễ bỏ sót kiểu đặt tên mới, trường lồng nhau, giá trị nằm trong chuỗi tự do, bản mã hóa/serialize khác hoặc dữ liệu bí mật trong exception.

Do đó:

1. **Ưu tiên không thu thập bí mật ngay từ đầu**.
2. Dùng **redaction ở nhiều tầng** làm lớp phòng vệ bổ sung khi hệ thống giám sát có thể vô tình nhận dữ liệu nhạy cảm.
3. Kiểm thử cấu hình redaction với khóa lồng nhau, mảng, JSON, form data, lỗi parse, trường đổi tên và exception.
4. Tuyệt đối không coi regex thay chuỗi `password=.*` là biện pháp đủ để bảo vệ mọi định dạng.

Một mô-đun ghi log tập trung có thể chỉ cho phép trường được liệt kê rõ ràng, từ chối `payload`, `raw_body`, `stack_locals` và các trường tự do chứa dữ liệu không kiểm soát.

### Request ID không phải giấy phép ghi mọi thứ

Request ID giúp nối các sự kiện giữa nhiều dịch vụ mà không phải ghi password. Nên dùng **ID do hệ thống sinh hoặc xác thực**, tránh tin và phát lại vô hạn một header tùy ý do client gửi, vì dữ liệu đầu vào có thể chứa ký tự điều khiển dùng để chèn log (*log injection*).

Nếu cần tương quan theo tài khoản, sử dụng ID nội bộ đã được phân quyền truy cập, hoặc một mã định danh được tạo bằng **HMAC có khóa quản lý riêng** theo quy trình quản trị log. Đừng coi hash SHA-256 không khóa của email là ẩn danh mạnh: email phổ biến có thể bị dò theo từ điển.

## 5. Thiết kế luồng đăng ký không ghi mật khẩu

Luồng mong muốn:

```mermaid
flowchart TD
    A["Người dùng nhập password và confirmation"] --> B["Frontend không log form state"]
    B --> C["POST qua TLS; gateway không capture body"]
    C --> D["Server parse và kiểm tra đầu vào"]
    D --> E{"Chính sách tài khoản/mật khẩu hợp lệ?"}
    E -- "Không" --> F["Log mã sự kiện an toàn; trả lỗi phù hợp"]
    E -- "Có" --> G["Password KDF + salt ngẫu nhiên + cost hiện hành"]
    G --> H["Lưu password hash record, không lưu password"]
    H --> I["Log registration_created với request ID"]
    I --> J["Thực hiện xác minh email/điều kiện cấp phiên theo chính sách"]
```

Các bước quan trọng:

1. **Client:** trường password/confirmation không được đưa vào analytics, console, error breadcrumbs, URL hoặc thuộc tính tự động theo dõi tương tác.
2. **Network edge:** áp dụng TLS, giới hạn body; cấu hình gateway/WAF/reverse proxy không chụp body của những tuyến nhạy cảm.
3. **Backend:** parse JSON/form có giới hạn; kiểm tra schema/kiểu dữ liệu/UTF-8/độ dài. Không `trim`, lowercase hay âm thầm cắt mật khẩu.
4. **Chính sách mật khẩu mới:** kiểm tra độ dài và mật khẩu yếu/đã bị lộ theo chính sách phù hợp. Nếu có dịch vụ kiểm tra bên ngoài, không gửi nguyên mật khẩu lên hệ thống chưa được đánh giá.
5. **KDF:** dùng password hashing library được bảo trì (thường ưu tiên Argon2id khi phù hợp), salt ngẫu nhiên riêng và work factor đã benchmark.
6. **Persistence:** chỉ ghi hash record và metadata tài khoản vào DB; không lưu confirmation, không phát event chứa password.
7. **Observability:** chỉ log kết quả và mã lỗi an toàn. Tránh dùng thông báo lỗi có nhúng input hoặc `repr` dữ liệu.
8. **Quyền truy cập:** giới hạn việc xem log, trace và bản lưu; xây chính sách giữ/xóa phù hợp.

**Phân biệt bảo vệ trong DB và bảo vệ trong log:** Argon2id/bcrypt/scrypt/PBKDF2 làm chậm thử đoán ngoại tuyến trên **hash record**; chúng không bảo vệ mật khẩu nếu giá trị dạng rõ bị ghi trong access log.

## 6. Ví dụ Python: đăng ký và ghi audit event an toàn

Ví dụ sau minh họa một hàm *registration core* sử dụng `argon2-cffi` để sinh password hash. Hàm lưu dữ liệu được **truyền vào** để tránh giả vờ rằng demo đã có database thật. Quan trọng nhất là các lệnh ghi log **không bao giờ nhận bản DTO hoặc trường password**.

```python
from dataclasses import dataclass
from typing import Callable
import logging
import secrets

from argon2 import PasswordHasher
from argon2.low_level import Type


audit = logging.getLogger("auth.registration")

hasher = PasswordHasher(
    type=Type.ID,
    memory_cost=64 * 1024,  # 64 MiB: cấu hình minh họa
    time_cost=3,
    parallelism=1,
    salt_len=16,
    hash_len=32,
)


@dataclass(frozen=True)
class RegistrationCommand:
    account_key: str
    password: str
    confirmation: str


class InvalidRegistration(ValueError):
    pass


def register_account(
    command: RegistrationCommand,
    save_password_hash: Callable[[str, str], None],
    derive_hash: Callable[[str], str] = hasher.hash,
) -> str:
    request_id = secrets.token_hex(12)

    if (
        not isinstance(command, RegistrationCommand)
        or type(command.account_key) is not str
        or type(command.password) is not str
        or type(command.confirmation) is not str
    ):
        audit.info(
            "registration_rejected",
            extra={"event_code": "invalid_shape", "request_id": request_id},
        )
        raise InvalidRegistration("invalid_registration_data")

    try:
        account_bytes = command.account_key.encode("utf-8", "strict")
        password_bytes = command.password.encode("utf-8", "strict")
        confirmation_bytes = command.confirmation.encode("utf-8", "strict")
    except UnicodeEncodeError:
        audit.info(
            "registration_rejected",
            extra={"event_code": "invalid_encoding", "request_id": request_id},
        )
        raise InvalidRegistration("invalid_registration_data") from None

    if (
        not account_bytes
        or len(account_bytes) > 320
        or not password_bytes
        or len(password_bytes) > 1024
        or len(confirmation_bytes) > 1024
        or command.password != command.confirmation
    ):
        audit.info(
            "registration_rejected",
            extra={"event_code": "invalid_registration_data", "request_id": request_id},
        )
        raise InvalidRegistration("invalid_registration_data")

    # TODO tại tầng nghiệp vụ thật: kiểm tra mật khẩu yếu/đã lộ, duy nhất
    # của định danh, rate limit và các điều kiện đăng ký khác.
    stored_hash = derive_hash(command.password)  # Salt mới từ thư viện.

    # Chỉ chuyển account key và hash vào lớp lưu trữ, không chuyển password.
    save_password_hash(command.account_key, stored_hash)

    # Không log command, stored_hash, account_key, password, confirmation.
    audit.info(
        "registration_created",
        extra={"event_code": "registration_created", "request_id": request_id},
    )
    return request_id
```

Các điểm thiết kế cần chú ý:

- `save_password_hash` là **giao diện của lớp lưu trữ**, không phải implementation database đầy đủ. Lớp DB thực tế cần truy vấn tham số hóa, xử lý trùng tài khoản và transaction phù hợp.
- `derive_hash` có thể thay bằng test double khi kiểm thử việc ghi log; môi trường production phải sử dụng password KDF đúng chính sách.
- `PasswordHasher.hash` tạo salt ngẫu nhiên cho mỗi password hash mới. Ví dụ `m=64 MiB,t=3,p=1` là **cấu hình minh họa**, không phải ngưỡng bắt buộc cho mọi dịch vụ.
- `password` và `confirmation` được kiểm tra khớp nhưng không lưu confirmation. `command.password != command.confirmation` chỉ so sánh hai giá trị do cùng một request gửi, không phải phép so sánh hash đã lưu; không dùng cách so sánh chuỗi thông thường thay cho API `verify` ở luồng đăng nhập.
- Hàm chưa chứa **chính sách mật khẩu mới**, xác minh email, chống đăng ký tự động, quản lý ngoại lệ DB hoặc cấp phiên. Các bước đó phải được bổ sung tại boundary thích hợp nhưng **không thêm ghi log bí mật**.
- Log formatter và hệ thống thu log cần được cấu hình để chỉ lấy những trường cho phép. Hàm an toàn không thể sửa việc một APM độc lập tự thu đối số hàm hoặc request body.

### Những điều không nên làm khi xảy ra lỗi lưu database

```python
# SAI: thông tin gửi tới log có thể chứa mật khẩu.
try:
    save(command)
except Exception as exc:
    logger.exception("registration failed: payload=%r; error=%r", command, exc)

# HƯỚNG PHÙ HỢP: chỉ log mã sự kiện/định danh request an toàn.
try:
    save_password_hash(account_key, stored_hash)
except KnownStorageError:
    logger.error(
        "registration_storage_failed",
        extra={"event_code": "storage_unavailable", "request_id": request_id},
    )
    raise RegistrationUnavailable("registration_unavailable") from None
```

Đoạn thứ hai là **pseudocode minh họa**: `KnownStorageError` và `RegistrationUnavailable` phải được định nghĩa/ánh xạ theo tầng ứng dụng. Không ghi chi tiết exception khi chưa kiểm soát được việc exception/driver có chứa câu SQL, bind parameter hay request data. Có thể thu stack trace trong một kênh nội bộ **chỉ sau khi đã đánh giá cách loại bỏ local variables, payload và secrets**.

## 7. Lỗi framework, validation và error tracker

Một nguồn rò rỉ khó nhận thấy là **lỗi validation**: một số framework có thể trả về cấu trúc chứa giá trị input lỗi, và middleware lại tự động log toàn bộ response hoặc exception. Điều đó rất nguy hiểm nếu trường password có kiểu sai hoặc quá dài.

Ví dụ pseudo-event không an toàn:

```json
{
  "error": "invalid_type",
  "field": "password",
  "input": "MY-SECRET-PASSWORD-CANARY"
}
```

Hệ thống đăng ký nên ghi **mã lỗi** như `invalid_password_type` hoặc `invalid_registration_data` mà không đưa `input` hay `request_body` vào log/response. Cần kiểm tra **cả validation middleware** vì lỗi có thể xảy ra trước khi hàm register được gọi.

Ví dụ phần xử lý lỗi trong FastAPI (các import/framework được cung cấp chỉ để minh họa):

```python
import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

app = FastAPI()
log = logging.getLogger("auth.registration")


@app.exception_handler(RequestValidationError)
async def safe_validation_error(request: Request, exc: RequestValidationError):
    # Không log exc.errors(), exc.body hoặc request.body().
    # Giá trị input có thể nằm trong chi tiết validation error.
    if request.url.path == "/register":
        request_id = getattr(request.state, "request_id", "unavailable")
        log.info(
            "registration_invalid_payload",
            extra={"event_code": "invalid_registration_data", "request_id": request_id},
        )
        return JSONResponse(
            status_code=400,
            content={"error": "invalid_registration_data"},
        )

    # Ứng dụng thật phải định nghĩa quy tắc xử lý lỗi của route khác.
    return JSONResponse(status_code=422, content={"error": "invalid_request"})
```

Ở đây `request_id` phải do middleware máy chủ tạo/gắn an toàn từ trước; không tự tin tưởng header tùy ý. **Không dùng handler này như ứng dụng FastAPI hoàn chỉnh**: vẫn cần route thực, cấu hình body limit, authentication policy, test middleware và quan sát lỗi. Một lớp APM ngoài tiến trình vẫn có thể ghi dữ liệu nếu được cấu hình chụp request body.

### Những cấu hình cần kiểm tra trước khi triển khai

- Chế độ debug/development có bật `request.body`, `form`, `local variables` hoặc SQL bind logging không?
- Framework có tự đưa phần tử `input` vào response validation hay exception serialization không?
- Error tracker có tự gắn breadcrumb, transaction payload, HTTP headers nhạy cảm hoặc request data không?
- APM SDK có cơ chế `before_send` / processor để xóa thông tin bí mật **trước khi truyền ra ngoài** không?
- Log forwarder có vô tình ghi raw payload vào “dead-letter” hoặc file tạm không?
- Các tuyến `/register`, `/login`, `/change-password`, `/reset-password` có được bảo vệ nhất quán không?

Kiểm tra **cấu hình thực tế trên từng môi trường**, không chỉ dựa vào mặc định của thư viện vì phiên bản và tùy chọn thu thập có thể khác nhau.

## 8. Frontend, analytics và bản ghi hỗ trợ kỹ thuật

Đăng ký tài khoản không chỉ có backend. Một giá trị password có thể bị ghi trước khi đến máy chủ:

```javascript
// SAI: vô tình đưa mật khẩu vào developer console và hệ thống log.
console.debug("registration form", formValues);
analytics.track("registration_attempt", { form: formValues });

// TỐT HƠN: chỉ gửi metadata sự kiện đã được phép.
analytics.track("registration_attempt", {
  form_version: "v2",
  source: "web_registration",
});
```

Những điểm cần lưu ý ở frontend:

- Không đưa password/confirmation vào URL, router state được serialize, localStorage, sessionStorage, analytics hoặc error event.
- Không ghi toàn bộ state form trong Redux/Vue devtools export hoặc replay session có thu nội dung ô nhập nhạy cảm.
- Dùng input type `password` và cấu hình **mask/ignore** cho công cụ session replay; chỉ `type="password"` không tự bảo đảm mọi SDK đều bỏ qua giá trị.
- Khi cần kiểm tra lỗi, ưu tiên mô tả mã lỗi, trạng thái HTTP, request ID và thời điểm; không yêu cầu người dùng gửi mật khẩu qua chat hoặc ticket.
- Kiểm soát HAR/network trace trước khi chia sẻ. Bản HAR có thể chứa request body, cookie và token; phải làm sạch bằng quy trình đã phê duyệt.

**Ẩn ký tự trên giao diện không phải là bảo vệ log**. Mật khẩu vẫn tồn tại trong state và HTTP body; an toàn phụ thuộc các thành phần có quyền đọc giá trị không lưu/đẩy giá trị ra ngoài.

## 9. Gateway, ORM và audit pipeline: phòng vệ nhiều lớp

### Gateway / WAF / reverse proxy

- Cấu hình access log theo trường cố định như method, route template, status, elapsed time, request ID; **không ghi raw query nếu query có thể mang bí mật**.
- Tắt request/response body capture đối với mọi endpoint xử lý mật khẩu, token hoặc OTP. Kiểm tra chức năng lấy mẫu khi hệ thống phát hiện bất thường.
- Cấu hình loại bỏ header `Authorization`, `Cookie`, `Set-Cookie` và credential khác khỏi log.
- Kiểm tra cả chính sách tạm lưu và nhà cung cấp bên thứ ba, vì dữ liệu có thể được chuyển đi trước khi bộ lọc của ứng dụng chạy.

### ORM / database

Lớp lưu trữ chỉ được nhận **password hash record**, không nhận mật khẩu rõ. Tránh những câu truy vấn đại loại `INSERT ... password_plaintext` dù định xóa cột sau đó. Dùng SQL có tham số hóa và phân quyền tối thiểu.

Một số công cụ debug SQL có thể ghi cả bind values; mặc dù hash không phải mật khẩu dạng rõ, **hash vẫn là dữ liệu đủ để thử đoán ngoại tuyến**. Vì vậy không ghi bind parameters của những thao tác tạo/sửa password hash.

### Event bus, hàng đợi, audit

Một sự kiện `AccountRegistered` chỉ cần những dữ liệu nghiệp vụ tối thiểu như internal account ID hoặc mã sự kiện, không cần password/confirmation hay full hash. Nếu tác vụ đăng ký phải bất đồng bộ, phải thiết kế ranh giới bí mật và vòng đời dữ liệu cẩn thận; **không gửi mật khẩu vào queue chung chỉ để worker tính hash sau**.

Audit log cần trả lời “ai thực hiện thao tác gì, kết quả thế nào, khi nào?” chứ không phải “người dùng đã nhập mật khẩu nào?”. Ghi thông tin vừa đủ để phát hiện lạm dụng, đối chiếu lỗi và đáp ứng yêu cầu kiểm toán mà không làm mất lợi thế của password hashing.

## 10. Kiểm thử để chứng minh password không xuất hiện trong log

Không thể kết luận cấu hình an toàn chỉ vì đã xem code. Cần có kiểm thử **thực sự chạy qua các điểm thu log** với mật khẩu giả có marker dễ nhận biết.

### 10.1. Test đơn vị cho registration core

Ví dụ kiểm thử dưới đây dùng một giá trị **canary** và test double cho KDF/lớp lưu trữ để đo việc hàm đăng ký có đưa secret vào Python logger hay không. Nó không kiểm tra gateway/APM; cần thêm kiểm thử tích hợp.

```python
import logging

def test_registration_does_not_log_password(caplog):
    canary = "TEST-ONLY-NO-LOG-PASSWORD-9f4c"
    saved = {}

    def save_hash(account_key, hash_record):
        saved[account_key] = hash_record

    def fake_hash(password):
        assert password == canary
        return "fake-hash-for-log-unit-test"

    command = RegistrationCommand(
        account_key="test-account",
        password=canary,
        confirmation=canary,
    )
    with caplog.at_level(logging.INFO, logger="auth.registration"):
        register_account(command, save_hash, derive_hash=fake_hash)

    assert canary not in caplog.text
    assert saved["test-account"] == "fake-hash-for-log-unit-test"
```

Đây là ví dụ pytest dùng các hàm/kiểu đã định nghĩa ở phần trước. Không dùng test double cho việc kiểm tra thuật toán password hashing; cần test riêng cho `PasswordHasher.hash` và `verify` với cấu hình được hỗ trợ. Một test chỉ kiểm tra nội dung `caplog` **không chứng minh** hệ thống giám sát bên ngoài an toàn.

### 10.2. Ma trận kiểm thử tích hợp

| Trường hợp kiểm thử | Điều cần quan sát |
| --- | --- |
| Đăng ký thành công với mật khẩu canary | DB chỉ có hash; log, trace, APM, analytics không có canary. |
| Mật khẩu và confirmation không khớp | Error event không chứa hai giá trị đã nhập. |
| `password` là số, mảng, `null` hoặc object | Validation error/response không lặp lại nội dung trường nhạy cảm. |
| Mật khẩu quá dài hoặc chứa Unicode | Không log body, không cắt hoặc sửa dữ liệu một cách im lặng. |
| Account trùng hoặc DB từ chối giao dịch | Exception, SQL bind logging và error tracker không chứa password/hash. |
| Gateway trả 4xx/5xx hoặc rate limit | Access/WAF log không thu raw body, auth header, cookie. |
| Crash/restart trong quá trình đăng ký | Crash report không kèm request body, local variables hoặc password. |
| Tạo audit event hoặc đẩy event sang queue | Payload chỉ gồm trường được phép; không chứa secret. |
| Xuất HAR/ticket hỗ trợ | Có bước làm sạch và kiểm tra trước khi chia sẻ. |

Trong môi trường staging, có thể sử dụng nhiều canary riêng để xác nhận dữ liệu không đi qua các kênh không mong muốn. **Không đưa mật khẩu thật** của nhân viên/khách hàng vào test và không truy vấn/xuất nội dung log nhạy cảm ra những hệ thống khác để “chứng minh” lỗi.

### 10.3. Các mức kiểm tra

1. **Unit test**: đảm bảo logger của registration core chỉ nhận metadata.
2. **Integration test**: chạy qua framework validation, middleware, exception handler và DB driver với các lỗi giả lập.
3. **End-to-end trên môi trường kiểm thử**: quan sát gateway, APM, SIEM, error tracker và analytics bằng canary.
4. **Review cấu hình production**: xác nhận tính tương đương của chính sách thu log và quyền truy cập, không sử dụng dữ liệu bí mật thật để thử.
5. **Kiểm tra định kỳ** khi thay SDK, middleware, gateway, schema DTO, logging formatter hoặc nhà cung cấp quan sát.

## 11. Nếu phát hiện mật khẩu đã được ghi vào log

Khi log có chứa password dạng rõ, hãy xử lý như một **sự cố lộ thông tin xác thực tiềm ẩn**, không chỉ là lỗi định dạng log.

Một quy trình phù hợp:

1. **Ngăn phát sinh thêm dữ liệu rò rỉ:** tắt body logging/trace capture hoặc áp dụng thay đổi cấu hình đã kiểm thử; cân nhắc biện pháp giảm thiểu tạm thời nếu cần.
2. **Xác định phạm vi:** hệ thống nào thu thập, thời gian, tài khoản có thể bị ảnh hưởng, nơi dữ liệu được chuyển tiếp và quyền truy cập vào các bản sao.
3. **Hạn chế truy cập và bảo tồn dấu vết điều tra** theo quy trình ứng phó, tránh tự sao chép mật khẩu vào ticket, chat hay báo cáo.
4. **Xử lý các bản sao** trong log store, backup, cache, alert, dashboard hoặc bên thứ ba theo chính sách pháp lý, lưu giữ và khả năng kỹ thuật; không tuyên bố dữ liệu đã bị xóa hoàn toàn nếu chưa xác minh.
5. **Đánh giá nguy cơ chiếm tài khoản:** có thể cần vô hiệu hóa phiên, buộc đặt lại mật khẩu, thông báo người dùng và rà soát đăng nhập bất thường tùy phạm vi, thời điểm và quy định.
6. **Phòng tái diễn:** thêm test canary, chính sách allowlist, kiểm soát SDK và bước rà soát logging trong quy trình release.

**Xóa một dòng `logger.debug` sau khi phát hiện sự cố không tự thu hồi các bản sao đã đi vào hệ thống log tập trung.** Đồng thời, chỉ tăng work factor của Argon2id hay PBKDF2 không vô hiệu hóa mật khẩu dạng rõ đã bị lộ; cần quản lý lại chính mật khẩu và phiên đăng nhập khi rủi ro yêu cầu.

## 12. Sai lầm thường gặp

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| “Password đã được hash trước khi lưu DB, vậy log an toàn.” | Request body có thể bị log **trước** lúc hash. | Kiểm tra toàn bộ đường đi từ client đến log collector. |
| Dùng `logger.debug(request.json())` chỉ trong staging. | Staging cũng có thể chứa dữ liệu nhạy cảm hoặc bản sao dữ liệu thật. | Không log auth payload ở mọi môi trường. |
| Log toàn bộ DTO rồi che mỗi khóa `password`. | Bỏ sót `confirm_password`, nested fields, secret mới hoặc exception. | Ghi log theo allowlist; redaction là lớp bổ sung. |
| Chỉ tắt logging trong registration handler. | Gateway, middleware, ORM, APM vẫn có thể thu body/biến cục bộ. | Kiểm soát nhiều tầng và kiểm thử tích hợp. |
| Ghi chi tiết lỗi validation kèm trường `input`. | Mật khẩu lỗi kiểu/format có thể lộ qua log/response. | Chỉ ghi mã lỗi an toàn, không serialize input nhạy cảm. |
| Ghi `logger.exception(..., command)`. | DTO và exception có thể chứa mật khẩu, SQL bind hoặc context. | Ghi mã lỗi và request ID; chỉ dùng stack trace qua kênh đã kiểm soát bí mật. |
| Ghi hash/salt đầy đủ vì “không phải plaintext”. | Dữ liệu đủ để thực hiện dò đoán ngoại tuyến. | Chỉ ghi tên KDF/nhóm cost nếu thật sự cần. |
| Tin rằng `type="password"` chặn SDK thu giá trị. | Session replay/analytics có thể vẫn truy cập state/DOM. | Cấu hình mask/ignore và kiểm thử thực tế. |
| Đưa password vào queue để hash bất đồng bộ. | Bí mật tồn tại ở broker, consumer log, retry và dead-letter. | Băm trong boundary được bảo vệ; không phát event chứa mật khẩu. |
| Xóa log hiện tại rồi kết luận sự cố đã khép lại. | Bản sao, export và người đã xem có thể còn giữ dữ liệu. | Điều tra phạm vi, ứng phó tài khoản và kiểm chứng biện pháp. |
| Dùng hash email không khóa và gọi đó là ẩn danh hoàn toàn. | Email dễ đoán có thể được đối chiếu theo từ điển. | Dùng định danh nội bộ hoặc HMAC có khóa và chính sách truy cập phù hợp. |

## 13. Tình huống thực hành

**Tình huống A — Backend không log mật khẩu, nhưng APM có capture body.** Một người dùng đăng ký, ứng dụng chỉ gọi `PasswordHasher.hash` và lưu Argon2id PHC. Công cụ APM lại hiển thị toàn bộ JSON đăng ký.

*Phân tích:* Password hashing trong DB đúng nhưng **ranh giới quan sát** bị sai. Cần tắt body capture cho auth route, lọc payload trước khi SDK gửi, kiểm tra dữ liệu đã thu và xử lý sự cố nếu là password thật.

**Tình huống B — Validation trả lại input sai.** Người dùng gửi `password` là một mảng; trình xử lý lỗi ghi `exc.errors()`, trong đó có trường `input` chứa cả nội dung.

*Phân tích:* Rò rỉ có thể xảy ra **trước khi hàm đăng ký chạy**. Cần cấu hình handler trả mã lỗi chung, lọc thông tin nhạy cảm tại framework và kiểm thử với trường sai kiểu.

**Tình huống C — Chỉ redaction khóa `password`.** Form được bổ sung `password_confirmation`; hệ thống log toàn bộ form rồi xóa trường `password` bằng regex.

*Phân tích:* Mật khẩu có thể còn nguyên ở trường confirmation. Cần chuyển sang **allowlist event metadata**, không log form; thêm test canary cho trường mới và cập nhật redaction như lớp bảo vệ dự phòng.

**Tình huống D — ORM ghi SQL bind parameters.** Ứng dụng chỉ lưu Argon2id hash trong DB, nhưng debug log chứa `password_hash_record` và query insert.

*Phân tích:* Hash không phải plaintext, nhưng vẫn là dữ liệu có thể bị dò đoán ngoại tuyến. Cần tắt/giới hạn parameter logging trên bảng xác thực và đảm bảo log sink không thu record. Không nhầm với việc phải làm mất metadata trong DB: DB **vẫn cần** lưu hash record đầy đủ để verify.

**Tình huống E — Kỹ sư hỗ trợ yêu cầu người dùng gửi HAR.** HAR có thể chứa body đăng ký, cookie hoặc token phiên.

*Phân tích:* Không yêu cầu hoặc tiếp nhận HAR thô qua kênh không phù hợp; dùng quy trình làm sạch được kiểm chứng, quyền truy cập giới hạn và dữ liệu tái hiện giả. Hỗ trợ viên không được yêu cầu mật khẩu hiện tại của người dùng.

### Checklist trước khi đưa đăng ký tài khoản vào production

- [ ] Frontend/mobile không console log form, password hoặc confirmation; SDK analytics/error/session replay bỏ qua trường nhạy cảm.
- [ ] Gateway/WAF/reverse proxy không ghi request/response body hoặc auth header trên các endpoint xác thực.
- [ ] Middleware/framework không log raw body, DTO hay validation error chứa `input`.
- [ ] Logger chỉ nhận **metadata allowlist** gồm mã sự kiện, request ID, kết quả và số liệu vận hành cần thiết.
- [ ] Không log mật khẩu, confirmation, OTP, reset token, cookie, pepper hoặc toàn bộ password hash record.
- [ ] Lớp registration chỉ chuyển mật khẩu vào KDF; database lưu hash record có salt, thuật toán và cost phù hợp.
- [ ] Trường confirmation chỉ dùng để so khớp rồi bỏ; không lưu hoặc phát lên queue/event.
- [ ] ORM/SQL debug không xuất bind parameter của dữ liệu xác thực; error tracker không capture local variables chứa bí mật.
- [ ] Kiểm thử đăng ký thành công, input sai, mật khẩu không khớp, DB lỗi, gateway lỗi và crash bằng **canary giả**.
- [ ] Hệ thống log/trace có phân quyền, mã hóa phù hợp, thời hạn lưu và quy trình xóa/ứng phó sự cố.
- [ ] Bảo vệ luồng đăng ký bằng TLS, giới hạn body, rate limit, kiểm tra mật khẩu theo chính sách và kiểm soát bot.
- [ ] Có kiểm tra tương tự ở đăng nhập, đổi mật khẩu, đặt lại mật khẩu và xác minh các bí mật khác.

## 14. Kết luận

**Ngăn ghi log mật khẩu** là yêu cầu bảo mật của **toàn bộ quy trình đăng ký**, từ trình duyệt đến hệ thống thu thập log. Cách hiệu quả nhất là **không đưa dữ liệu bí mật vào log ngay từ đầu**: tạo các event có trường được phép, cấu hình mọi tầng không thu request body/biến cục bộ nhạy cảm và kiểm thử bằng mật khẩu canary giả. Redaction là biện pháp bổ sung, không thay thế cho thiết kế log theo allowlist.

Password KDF như **Argon2id, scrypt, bcrypt và PBKDF2** giúp bảo vệ hash khi cơ sở dữ liệu bị lộ, còn **kiểm soát logging** ngăn mật khẩu dạng rõ hình thành một bản sao ở nơi khác. Kết hợp hai lớp này với salt ngẫu nhiên, work factor phù hợp, TLS, rate limit, bảo vệ kho dữ liệu và quản lý phiên mới tạo nên một quy trình đăng ký tài khoản an toàn.

### Tài liệu tham khảo

- OWASP, [Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html) — phân loại thông tin nhạy cảm, lọc dữ liệu và bảo vệ log.
- OWASP, [Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html) — thiết kế và bảo vệ luồng xác thực.
- OWASP, [Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html) — salt, password KDF, work factor và rehash.
- OWASP, [Input Validation Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Input_Validation_Cheat_Sheet.html) — kiểm tra schema/kiểu đầu vào và xử lý dữ liệu không đáng tin cậy.
- NIST, [SP 800-63B: Digital Identity Guidelines](https://pages.nist.gov/800-63-4/sp800-63b.html) — nguyên tắc bảo vệ và xác minh mật khẩu.
- [argon2-cffi documentation](https://argon2-cffi.readthedocs.io/) — API tạo và xác minh Argon2id password hash.
