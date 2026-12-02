# Hash trước khi lưu

Khi người dùng nhấn **Đăng ký**, máy chủ nhận được mật khẩu để thiết lập thông tin xác thực cho tài khoản. Nếu ứng dụng đưa mật khẩu dạng rõ vào cơ sở dữ liệu rồi dự định “hash sau”, thì ngay tại thời điểm đó mật khẩu đã có thể lọt vào transaction log, backup, truy vết lỗi hoặc bản sao dữ liệu. **Đúng nguyên tắc là tạo password verifier bằng thuật toán password hashing phù hợp _trước khi_ ghi bản ghi credential vào bất kỳ nơi lưu trữ bền vững nào.**

Bài **“Hash trước khi lưu”** thuộc chương **Đăng ký tài khoản** của module `SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING`. Module hướng tới lưu và xác minh mật khẩu an toàn trước dò đoán ngoại tuyến; phân biệt password hashing với mã hóa thông thường; so sánh Argon2id, bcrypt, scrypt, PBKDF2; và thực hành salt, tham số chi phí, nâng cấp hash, bảo vệ luồng đăng nhập. Bài này tập trung vào **quy trình đăng ký**: mật khẩu đi qua những thành phần nào, hash ở đâu, lưu cái gì, tránh rò rỉ ra sao và làm thế nào bảo vệ cả tính đúng đắn lẫn khả năng chịu tải.

## 1. Nguyên tắc cốt lõi: DB chỉ nhận verifier, không nhận plaintext

Một thiết kế đăng ký cơ bản gồm các bước:

1. Client thu thập mật khẩu qua giao diện được bảo vệ và gửi yêu cầu **qua HTTPS/TLS** đến máy chủ.
2. Máy chủ kiểm tra dữ liệu và chính sách mật khẩu theo cách không để lộ mật khẩu trong log.
3. **Tại phía máy chủ**, thư viện password hashing tạo salt ngẫu nhiên riêng, thực hiện thuật toán có chi phí phù hợp và xuất ra password verifier.
4. Ứng dụng ghi **verifier** cùng dữ liệu tài khoản cần thiết vào DB; tuyệt đối không ghi mật khẩu rõ.
5. Hệ thống hoàn tất thủ tục xác minh địa chỉ liên hệ/kích hoạt tài khoản theo chính sách và trả kết quả phù hợp, không phản hồi mật khẩu hoặc hash về client.

```mermaid
flowchart TD
    U[Người dùng nhập mật khẩu] --> T[HTTPS/TLS đến máy chủ]
    T --> V[Kiểm tra dữ liệu và chính sách]
    V --> H[Password hasher trên server]
    H --> S[Thư viện tạo salt ngẫu nhiên]
    S --> K[Argon2id hoặc password hasher phù hợp]
    K --> P[Verifier gồm thuật toán, cost, salt, hash]
    P --> D[(DB: chỉ lưu verifier)]
    D --> C[Luồng xác nhận tài khoản nếu cần]
    X[Plaintext password] -. Không ghi .-> L[(DB, log, queue, backup)]
```

Sơ đồ nét đứt ở cuối biểu thị **hành vi phải tránh**. Salt thường không bí mật; chính password verifier vẫn là dữ liệu nhạy cảm vì người lấy được nó có thể thử đoán mật khẩu ngoại tuyến. Không đưa verifier vào API hồ sơ, log ứng dụng hoặc kho phân tích không cần thiết.

### Trước và sau khi hash

| Thời điểm | Dữ liệu nên tồn tại | Điều phải tránh |
| --- | --- | --- |
| Client đang nhập | Mật khẩu tạm thời trong form | Gửi qua URL/query string, console log, analytics hoặc công cụ phiên ghi lại input |
| Request đến server | Mật khẩu trong bộ nhớ cần thiết để xử lý yêu cầu qua kênh TLS | Ghi body chứa mật khẩu vào access log, tracing, crash dump có thể truy cập rộng |
| Trước thao tác INSERT | Verifier do thư viện tin cậy sinh | Lưu tạm mật khẩu rõ vào bảng staging, object storage, cache hoặc queue |
| Sau khi INSERT thành công | Bản ghi tài khoản chứa verifier và metadata xác thực | Persist mật khẩu gốc vào DB, audit log, backup hoặc báo cáo |
| Khi đăng nhập về sau | Lấy verifier đã lưu, dùng API verify của thư viện | Tạo hash mới với salt mới rồi so sánh chuỗi theo cách thủ công |

**“Hash trước khi lưu” không có nghĩa mật khẩu không bao giờ đi qua bộ nhớ.** Server phải xử lý đầu vào trong thời gian cần thiết, và trong những ngôn ngữ quản lý bộ nhớ như Python không thể cam kết xóa ngay mọi bản sao chuỗi. Mục tiêu là **giảm thời gian tồn tại và ngăn mọi bản sao bền vững hoặc truyền sang thành phần không cần quyền truy cập mật khẩu**.

## 2. Password hashing khác mã hóa và hash nhanh

Trong quá trình đăng ký, hệ thống không cần có khả năng đọc lại mật khẩu cũ. Khi đăng nhập, chỉ cần biết mật khẩu vừa nhập **có khớp** verifier đã lưu hay không.

| Cơ chế | Ví dụ | Có phù hợp lưu mật khẩu không? | Vì sao |
| --- | --- | --- | --- |
| **Mật khẩu rõ** | `password = "..."` | **Không** | Đọc DB là biết trực tiếp mật khẩu |
| **Mã hóa hai chiều** | AES-encrypted password | Không nên dùng làm dạng lưu verifier thông thường | Nếu khóa giải mã lộ, mật khẩu có thể bị khôi phục |
| **Hash nhanh đơn lẻ** | `SHA-256(password)` | **Không** | Tính quá nhanh, thuận lợi cho dò đoán hàng loạt |
| **Hash nhanh + salt tự ghép** | `SHA-256(salt || password)` | **Không đủ** | Salt không thay thế work factor của password hasher |
| **Password hashing chuyên dụng** | Argon2id, scrypt, bcrypt, PBKDF2 cấu hình phù hợp | **Có** | Salt và chi phí tính toán/bộ nhớ nâng giá mỗi phép thử offline |

**Argon2id** thường là lựa chọn ưu tiên cho hệ thống mới khi có thư viện và tài nguyên phù hợp. **scrypt** cũng là lựa chọn memory-hard; **bcrypt** có hệ sinh thái lâu đời nhưng cần chú ý giới hạn đầu vào thường **72 byte**; **PBKDF2-HMAC** hữu ích khi có yêu cầu tương thích hoặc chuẩn/tuân thủ đặc thù. Không thể so sánh work factor chỉ bằng số đơn lẻ giữa các thuật toán: Argon2id có `m,t,p`, scrypt có `N,r,p`, bcrypt có cost logarit, PBKDF2 có PRF và iterations.

Không tự phát minh thuật toán bằng cách nối salt/pepper với mật khẩu rồi hash vài lần. **Ưu tiên API password hashing cấp cao** để thư viện tự sinh salt, tạo định dạng verifier và xử lý xác minh đúng.

## 3. Hash trên server: tại sao không chỉ hash ở trình duyệt?

Một ý tưởng dễ gặp là: “Browser hash mật khẩu trước, rồi chỉ gửi hash lên server; như vậy an toàn hơn.” Điều này **không thay thế** password hashing ở máy chủ.

Nếu ứng dụng dùng `SHA-256(password)` ở client làm thông tin đăng nhập mà server lưu/so sánh trực tiếp, thì giá trị hash được gửi **trở thành một dạng mật khẩu tương đương** (*password-equivalent secret*). Ai lấy được giá trị đó có thể dùng nó để đăng nhập theo cùng giao thức, không cần biết plaintext gốc. Nếu server lưu giá trị đó mà không áp dụng password KDF phù hợp, cơ sở dữ liệu vẫn có nguy cơ bị khai thác.

Mô hình phù hợp cho ứng dụng thông thường là:

```text
Client: người dùng nhập password
  -- HTTPS/TLS -->
Server: password_hasher.hash(password)
  --> Verifier đã bao gồm salt/algorithm/cost/hash
  --> Database
```

HTTPS bảo vệ **đường truyền**, password hashing bảo vệ **dữ liệu lưu khi DB bị lộ**, MFA và rate limiting giúp bảo vệ **luồng xác thực online**. Ba lớp không thay thế nhau. Không đưa mật khẩu vào header do công cụ phân tích tự thu thập, URL, query parameter hay error monitoring.

Có những giao thức xác thực đặc biệt như PAKE có mục tiêu và mô hình khác, nhưng chúng không phải lý do để tự chế client-side SHA-256 thành cơ chế đăng nhập. Nếu sản phẩm cần giao thức tránh gửi mật khẩu rõ đến server ở tầng ứng dụng, đó là một thiết kế giao thức riêng cần được đánh giá đầy đủ, không phải thay thế ngẫu nhiên cho `PasswordHasher.hash()`.

## 4. Salt được tạo vào thời điểm nào?

**Tạo salt mới khi tạo verifier mới**: lúc đăng ký, đổi mật khẩu, đặt lại mật khẩu hoặc rehash theo chính sách. Với Argon2id và nhiều thư viện hiện đại, API cấp cao tự tạo salt từ bộ sinh số ngẫu nhiên mật mã (*CSPRNG*).

Một chuỗi verifier Argon2id thường có định dạng PHC như sau:

```text
$argon2id$v=19$m=65536,t=3,p=1$<salt-encoded>$<hash-encoded>
  │        │    │                 │                │
  │        │    │                 │                └─ Giá trị hash
  │        │    │                 └─ Salt riêng
  │        │    └─ Cost (memory KiB, lượt xử lý, song song)
  │        └─ Phiên bản Argon2
  └─ Algorithm identifier
```

Đây là **mẫu để đọc cấu trúc**, các chuỗi `<...>` không phải dữ liệu hợp lệ. `m=65536` tương ứng khoảng **64 MiB** bộ nhớ làm việc; ví dụ không phải một bộ tham số bắt buộc cho production. Các tham số cần được lấy từ khuyến nghị an ninh hiện hành và kết quả benchmark.

**Không tự đặt salt theo email, username, timestamp hoặc một chuỗi cấu hình chung.** Salt cần ngẫu nhiên, riêng cho từng phép tạo hash và thường có thể được lưu ngay trong verifier. Salt **không phải pepper**: pepper là bí mật tùy chọn phía máy chủ, có thể được lưu ở kho bí mật tách khỏi DB nếu hệ thống thiết kế cơ chế này.

Khi đăng nhập về sau, hệ thống phải **đọc lại salt đã lưu**, không tạo salt mới để thử khớp mật khẩu. Đối với verifier tự mô tả, thư viện sẽ xử lý chính xác việc này.

## 5. Quy trình đăng ký chi tiết: đúng thứ tự và tránh lưu tạm

Quy trình an toàn không chỉ có một lệnh `hash()`. Cần thiết kế cả các bước đứng trước và sau nó để mật khẩu không bị đưa tới nơi không cần thiết.

### Giai đoạn A — Nhận và kiểm tra yêu cầu

1. **Bắt buộc HTTPS/TLS** và các cài đặt bảo vệ ứng dụng phù hợp, như HSTS ở web.
2. **Định nghĩa giới hạn input** cho request và password để chống request cực lớn gây cạn bộ nhớ/tài nguyên, nhưng không đặt giới hạn quá nhỏ làm hỏng khả năng dùng passphrase dài.
3. **Kiểm tra mật khẩu theo chính sách:** hỗ trợ passphrase dài, kiểm tra mật khẩu phổ biến/bị lộ khi có điều kiện, không ép quy tắc phức tạp thiếu căn cứ và không tự cắt đầu vào.
4. **Xử lý Unicode/byte nhất quán:** mật khẩu là bí mật đầu vào; nếu có quy tắc chuẩn hóa, nó phải được xác định rõ và áp dụng giống nhau lúc tạo và xác minh. Đừng âm thầm `strip()` hoặc thay đổi hoa/thường của mật khẩu.
5. **Chuẩn hóa email/username theo policy riêng**, không dùng quy tắc đó cho password. Khóa duy nhất của DB phải bảo vệ trường định danh sau chuẩn hóa phù hợp.
6. **Giới hạn lạm dụng đăng ký**: rate limiting, abuse detection, giới hạn số tác vụ KDF và bảo vệ endpoint để tránh bị ép thực hiện nhiều phép hashing tốn CPU/RAM.

Việc kiểm tra một password có nằm trong danh sách bị lộ cũng cần được triển khai mà **không ghi hoặc truyền toàn bộ mật khẩu sang một dịch vụ thứ ba không được tin cậy**. Đối với giải pháp kiểm tra qua dịch vụ bên ngoài, phải đánh giá riêng cơ chế bảo vệ thông tin và chính sách dữ liệu.

### Giai đoạn B — Tạo verifier trong bộ nhớ tiến trình xử lý

Sau khi yêu cầu đã được đánh giá đủ điều kiện, gọi API password hashing tin cậy. **Không ghi một record tạm với password rõ rồi lên lịch chuyển sang hash.** Nếu cần xử lý không đồng bộ vì KDF nặng, nên dùng worker nội bộ có luồng dữ liệu được kiểm soát hoặc giới hạn worker trong cùng dịch vụ; không đưa plaintext password vào message queue hoặc job store bền vững.

Một verifier vừa tạo phải bao gồm hoặc liên kết chính xác với:

| Thành phần | Cách xử lý |
| --- | --- |
| Algorithm identifier | Do thư viện/policy hiện hành chọn, không do client tùy ý yêu cầu |
| Phiên bản thuật toán | Giữ nguyên thông tin cần cho verify, ví dụ `v=19` của Argon2 |
| Work factor | Cost đã thật sự dùng; phải lưu đủ để verify đời sau |
| Salt | Ngẫu nhiên, sinh cho verifier mới; không bí mật |
| Hash | Dữ liệu dẫn xuất từ mật khẩu, lưu và kiểm soát truy cập |

### Giai đoạn C — Lưu account và credential nhất quán

Ứng dụng có thể tạo verifier **trước khi mở transaction DB** để tránh giữ transaction/khóa DB trong suốt thời gian KDF tốn tài nguyên. Sau đó thực hiện ghi account, verifier và trạng thái xác minh email trong một giao dịch ngắn, có **UNIQUE constraint** ở định danh cần duy nhất.

Nếu hai request đăng ký cùng email cùng lúc, một truy vấn “email đã tồn tại chưa?” trước đó **không đủ** để chống race condition. DB phải thực thi ràng buộc duy nhất; ứng dụng bắt và xử lý lỗi trùng một cách an toàn. Không dùng cách cập nhật tài khoản đã có bằng verifier của request mới, vì điều đó có thể trở thành lỗ hổng chiếm quyền tài khoản.

Các tác vụ gửi email xác nhận nên sử dụng **ID tài khoản, trạng thái và token thích hợp** thay vì mật khẩu. Token xác nhận/đặt lại cần đủ ngẫu nhiên, có thời hạn và dùng một lần; việc lưu token hoặc bản băm token là một bài toán bảo vệ dữ liệu khác, không được đồng nhất với password verifier.

```mermaid
flowchart TB
    A[Request đăng ký qua HTTPS] --> B[Kiểm tra input, mật khẩu và chống abuse]
    B --> C{Đủ điều kiện xử lý?}
    C -->|Không| D[Từ chối an toàn, không lưu mật khẩu]
    C -->|Có| E[Hash trên server tạo verifier]
    E --> F[Giao dịch DB ngắn: insert account + verifier]
    F --> G{UNIQUE/transaction thành công?}
    G -->|Không| H[Xử lý lỗi trùng/DB, không ghi đè credential]
    G -->|Có| I[Trạng thái pending verification nếu cần]
    I --> J[Gửi xác nhận bằng cơ chế token riêng]
    J --> K[Chỉ cấp quyền phiên theo chính sách xác minh]
```

### Giai đoạn D — Phản hồi và kết thúc request

Không gửi lại mật khẩu hoặc verifier trong response. Ứng dụng nên dùng thông báo đăng ký phù hợp để hạn chế tiết lộ việc một địa chỉ email đã có tài khoản; cách thiết kế có thể khác nhau tùy sản phẩm, nhưng không để **lỗi DB trùng khóa** biến thành lỗ hổng gửi mật khẩu mới đè lên credential cũ.

Sau khi tạo account, hệ thống cần quyết định rõ **có cho đăng nhập trước khi xác minh email hay không**, có cấp session ngay hay chỉ sau khi xác minh. Đây là chính sách danh tính, tách biệt với việc password verifier đã được hash an toàn.

## 6. Ví dụ Python: hash trên server trước khi ghi DB

Đoạn mã sau sử dụng `argon2-cffi` ở tầng dịch vụ và một interface `repository` tượng trưng cho lớp lưu trữ. Mục tiêu là thể hiện **thứ tự thao tác đúng và ranh giới dữ liệu**, không phải xây một endpoint production đầy đủ.

```python
from dataclasses import dataclass
from argon2 import PasswordHasher
from argon2.low_level import Type


hasher = PasswordHasher(
    time_cost=3,
    memory_cost=65536,  # KiB = 64 MiB, chỉ là cấu hình minh họa.
    parallelism=1,
    hash_len=32,
    salt_len=16,
    type=Type.ID,
)


@dataclass(frozen=True)
class RegistrationAccepted:
    # Kết quả hướng ra API; không mang password/verifier.
    request_received: bool = True


def register_user(
    email: str,
    password: str,
    repository,  # API minh họa: insert_pending_account(...)
) -> RegistrationAccepted:
    normalized_email = normalize_email_by_policy(email)
    validate_email_format(normalized_email)
    validate_password_policy(password)

    # Được gọi sau rate limiting/kiểm tra abuse của tầng request.
    # hash() tự sinh salt ngẫu nhiên và trả về chuỗi verifier PHC.
    verifier = hasher.hash(password)

    try:
        # Phải INSERT với UNIQUE constraint bên DB.
        # Hàm repo tự mở giao dịch ngắn, lưu ONLY password_verifier,
        # tuyệt đối không có cột hoặc job chứa plaintext password.
        repository.insert_pending_account(
            email=normalized_email,
            password_verifier=verifier,
        )
    except DuplicateEmailError:
        # Không được UPDATE password_verifier của tài khoản cũ.
        # Tầng API quyết định thông điệp chống enumeration.
        pass

    return RegistrationAccepted()


# normalize_email_by_policy, validate_email_format,
# validate_password_policy, DuplicateEmailError và repository
# là các thành phần của ứng dụng, chưa được định nghĩa tại đây.
# Không ghi exception body chứa request/password vào log.
```

**Lưu ý khi áp dụng:**

- `PasswordHasher.hash()` sinh salt và chuỗi PHC; không cần thêm salt bên ngoài hay tự nối `SHA-256` vào password.
- `time_cost=3, memory_cost=65536, parallelism=1` chỉ minh họa cách đặt cấu hình; cần benchmark, kiểm tra hướng dẫn hiện hành và kiểm thử tải đồng thời.
- Tất cả việc kiểm tra email/password trong ví dụ giả định **không log mật khẩu** và không trả nội dung password trong thông báo lỗi.
- `DuplicateEmailError` là ngoại lệ ứng dụng giả định, phải được ràng buộc với lỗi **unique constraint thật** từ DB. Không bắt mọi lỗi DB rồi coi là trùng email; sự cố hạ tầng cần được ghi nhận và xử lý riêng.
- Phản hồi chung khi trùng email không đồng nghĩa đăng ký đã tạo một account mới. Sản phẩm cần xử lý xác minh địa chỉ, hạn chế spam và phản hồi có kiểm soát.
- Mẫu chỉ tập trung vào lưu mật khẩu. Production còn cần bảo vệ CSRF nếu dùng session/cookie theo bối cảnh, abuse control, token xác minh email, luồng kích hoạt account, secret management và quản lý phiên.

### Ví dụ schema không có cột plaintext

```sql
-- Ví dụ theo cú pháp PostgreSQL, mang tính minh họa.
CREATE TABLE accounts (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    email_normalized TEXT NOT NULL UNIQUE,
    password_verifier TEXT NOT NULL,
    email_verified_at TIMESTAMPTZ NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- Trong ứng dụng:
-- INSERT INTO accounts(email_normalized, password_verifier)
-- VALUES (:normalized_email, :verifier_from_hasher);
-- Parameter binding cần dùng theo driver thực tế.
```

**Không có cột `password`, `raw_password` hoặc `temporary_password`.** Một chuỗi verifier tự mô tả cho phép một thời gian dài hệ thống vẫn đọc được cost/algorithm cũ khi cần nâng cấp, miễn là parser/thư viện và chính sách hỗ trợ chúng. Không trả cột `password_verifier` trong các API xem hồ sơ hoặc xuất dữ liệu không dành cho xác thực.

## 7. Tránh rò rỉ mật khẩu trước khi gọi `hash()`

Nhiều sự cố không xuất phát từ việc lưu DB chính, mà từ **các hệ thống phụ** đã lưu plaintext trước khi mật khẩu được hash:

| Đường rò rỉ | Ví dụ lỗi | Cách phòng |
| --- | --- | --- |
| **URL / query parameter** | `POST /signup?password=...` bị lưu vào proxy log và history | Dùng body của request HTTPS, không đặt password vào URL |
| **Access log / APM / tracing** | Middleware ghi toàn bộ request body | Xóa/che trường nhạy cảm từ tầng thu thập; không dựa vào việc lọc ở bước sau |
| **Crash/error monitoring** | Exception dump chứa input của form | Sanitize log, giảm quyền truy cập, kiểm tra SDK/auto-capture |
| **Message queue / background job** | Đưa `password` vào payload bền vững để hash sau | Hash ở đường xử lý tin cậy **trước** nơi lưu bền vững; job chỉ nhận dữ liệu cần thiết |
| **Cache / session store** | Lưu password để tiếp tục bước xác minh email | Không giữ mật khẩu trong session hoặc cache; dùng account pending và token xác nhận riêng |
| **Audit log / analytics** | Trường `password` nằm trong event “signup” | Chỉ log event type, account ID hoặc mã trạng thái được phép |
| **DB staging / backup** | Ghi password vào bảng tạm rồi cập nhật hash | Chỉ ghi verifier; xử lý dữ liệu tạm trong bộ nhớ cần thiết |
| **Giao diện client** | Trình ghi hành vi phiên quay lại mọi input | Mask input, không gửi mật khẩu tới analytics/telemetry |
| **Response API** | Trả verifier hoặc toàn bộ model account | Sử dụng DTO/serializer chỉ cho phép các trường công khai |

Những thành phần như proxy, service mesh, WAF và API gateway **có thể quan sát request** tùy cấu hình, nên cần xem chính sách thu thập dữ liệu của cả đường truyền, không chỉ controller tạo tài khoản.

**Đừng thử “bảo vệ” bằng cách ghi bcrypt hash hoặc salt vào log thay cho password**. Verifier bị lộ vẫn hỗ trợ thử đoán ngoại tuyến; log/analytics thường có vòng đời truy cập và sao chép rộng hơn DB xác thực.

## 8. Khi hash nặng: bảo vệ tính sẵn sàng của hệ thống đăng ký

Password hashing có work factor cố ý tốn tài nguyên. Một endpoint đăng ký có thể bị lạm dụng để gửi hàng loạt yêu cầu tạo account, khiến máy chủ tính KDF liên tục.

Ví dụ giả định, mỗi lần Argon2id cần khoảng **64 MiB vùng nhớ làm việc**. Nếu có **120 phép hash đang chạy cùng lúc**, riêng bộ nhớ làm việc có thể cần gần:

```text
120 × 64 MiB = 7.680 MiB = 7,5 GiB
```

Số này chưa tính overhead của thư viện, application heap, DB connection, runtime và các tiến trình khác. Đây chỉ là **phép tính dung lượng**, không phải kết quả đo hay cam kết về mức dùng RAM thật. Cần benchmark trên instance/container gần production.

Các biện pháp vận hành:

1. **Rate limiting và abuse detection** cho đăng ký, đổi và đặt lại mật khẩu; không chỉ login.
2. **Giới hạn concurrency của KDF** bằng worker pool/semaphore và hàng đợi có hạn, phù hợp CPU/RAM.
3. **Kiểm tra request/input sớm**, trước khi dành tài nguyên KDF cho dữ liệu không đủ điều kiện.
4. **Giới hạn thời gian và kích thước payload**, theo dõi CPU, memory peak, OOM, timeout và p95/p99.
5. **Benchmark cấu hình hashing** trên máy chủ thực, tính cả tải đồng thời và thời gian giao dịch DB.
6. **Không hạ cost tùy tiện khi quá tải** vì verifier mới sẽ rẻ hơn để dò đoán offline; điều chỉnh hạ tầng/queue và policy theo quy trình.

```mermaid
flowchart LR
    A[Signup request] --> B[Rate limit + validate trước KDF]
    B --> C{Có ngân sách tài nguyên?}
    C -->|Không| D[Từ chối hoặc backpressure có kiểm soát]
    C -->|Có| E[Bounded password-hash worker]
    E --> F[Verifier]
    F --> G[Transaction DB ngắn]
```

Không dùng một hàng đợi persistent có chứa mật khẩu rõ để cải thiện throughput. Nếu thực sự cần một kiến trúc worker tách biệt, phải đánh giá ranh giới an toàn, truyền thông, thời gian tồn tại bí mật, crash/retry, log và nơi dữ liệu có thể bị persist; cách đơn giản hơn thường là xử lý password trong một thành phần xác thực tin cậy, kiểm soát concurrency.

## 9. Password policy và byte encoding: tránh tạo verifier không nhất quán

Hash xử lý **byte**, không xử lý “ký tự người dùng nhìn thấy” theo một nghĩa duy nhất. Đối với mật khẩu Unicode, các ứng dụng phải thống nhất cách chuyển dữ liệu nhập thành byte giữa **đăng ký, đăng nhập, đổi mật khẩu và đặt lại mật khẩu**.

```text
"MatKhauViDu"                  -> UTF-8 byte sequence A
"MậtKhẩuVíDụ"                  -> UTF-8 byte sequence B
Các chuỗi có hình thức hiển thị giống nhau
có thể có cách biểu diễn Unicode khác nhau.
```

Không tự động `lower()`, `strip()` hoặc thay thế ký tự trong password như khi chuẩn hóa email. Nếu chính sách hỗ trợ chuẩn hóa Unicode, phải thiết kế/công bố và áp dụng **giống nhau** ở các đường xử lý, kiểm tra tác động đối với hash legacy trước khi thay đổi quy tắc.

Đối với bcrypt, nhiều implementation truyền thống chỉ sử dụng tối đa **72 byte** đầu vào. Không được lặng lẽ cắt một passphrase dài thành 72 byte rồi cho rằng toàn bộ mật khẩu đã được bảo vệ. Argon2id hoặc các API hỗ trợ mật khẩu dài có thể là lựa chọn phù hợp hơn khi thiết kế mới.

Mật khẩu được tạo có salt và hash **không đồng nghĩa mật khẩu gốc mạnh**. Một mật khẩu quá phổ biến có thể bị đoán từ những ứng viên đầu trong trường hợp DB bị lộ; ứng dụng nên hỗ trợ passphrase dài, khuyến khích password manager, tránh mật khẩu đã biết bị lộ và sử dụng MFA khi thích hợp.

## 10. Khi INSERT thất bại hoặc email đã tồn tại

Một vấn đề dễ bỏ sót: chương trình có thể đã tính hash xong nhưng **DB INSERT thất bại**. Trong tình huống đó, không nên lưu mật khẩu ở nơi khác “để thử lại sau”.

| Tình huống | Hành vi nên làm |
| --- | --- |
| Email đã tồn tại, UNIQUE constraint từ chối | Không cập nhật credential tài khoản cũ; phản hồi phù hợp chống enumeration |
| DB tạm thời không sẵn sàng | Không persist plaintext vào queue/cache/log; trả lỗi có kiểm soát và giám sát sự cố |
| Transaction đã commit nhưng email xác nhận lỗi | Giữ account ở trạng thái phù hợp và dùng cơ chế gửi lại token xác nhận riêng |
| Người dùng gửi trùng request | Dựa vào UNIQUE constraint/luồng idempotency được thiết kế; không tạo nhiều account hoặc ghi đè hash |
| Hashing thất bại do thiếu tài nguyên | Không tạo account với cột password rỗng hoặc plaintext; từ chối hoặc thực hiện retry có kiểm soát |
| User đổi mật khẩu trong lúc đăng ký/kích hoạt | Áp dụng trạng thái và phiên bản credential nhất quán, không sử dụng kết quả hash cũ để ghi đè |

Với luồng đăng ký nhiều bước, **không cần giữ mật khẩu chờ xác minh email**. Có thể tạo account pending đã chứa verifier; khi email được xác nhận, chỉ cập nhật trạng thái liên hệ/tài khoản theo policy. Hoặc nếu sản phẩm yêu cầu xác minh địa chỉ trước khi tạo credential, phải dùng một luồng giao thức riêng **không persist mật khẩu** trong thời gian chờ; chẳng hạn xác nhận quyền sở hữu địa chỉ trước, sau đó mới yêu cầu người dùng đặt mật khẩu.

## 11. Khi đăng nhập sau này: dùng `verify()`, không hash mới rồi so sánh

Mật khẩu đã được hash trước khi lưu **không có nghĩa** đăng nhập chỉ việc chạy `hash(password_input)` rồi so sánh chuỗi mới với chuỗi cũ.

Mỗi lần gọi hàm hash cấp cao thường sinh **salt mới**, nên hai chuỗi hash của cùng mật khẩu có thể khác nhau. API `verify(stored_verifier, submitted_password)` đọc salt, algorithm và cost từ verifier đã lưu để kiểm tra. Khi verifier đã cũ, có thể rehash **sau khi xác minh đúng**.

```python
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError

ph = PasswordHasher()


def verify_login(saved_verifier: str, submitted_password: str):
    try:
        ph.verify(saved_verifier, submitted_password)
    except (InvalidHashError, VerificationError):
        return False, None

    replacement = (
        ph.hash(submitted_password)
        if ph.check_needs_rehash(saved_verifier)
        else None
    )
    return True, replacement


# ok, fresh = verify_login(repo.load_verifier(user_id), password_input)
# if ok and fresh is not None:
#     repo.replace_if_unchanged(user_id, old_verifier, fresh)
```

Đoạn code là ví dụ về **hash/verify/rehash**, không phải toàn bộ cơ chế login: còn cần xử lý tài khoản không tồn tại, bảo vệ enumeration, rate limiting, MFA, session, điều kiện cập nhật và lỗi hạ tầng. Nếu sửa tham số cost trong verifier cũ mà không tính lại từ mật khẩu đã xác minh, đăng nhập có thể thất bại.

## 12. Các lỗi phổ biến khi đăng ký tài khoản

| Sai lầm | Vì sao nguy hiểm/sai | Cách làm đúng |
| --- | --- | --- |
| INSERT plaintext rồi chạy batch hash sau | Plaintext đã vào WAL, backup hoặc log; batch có thể thất bại | Hash **trước mọi ghi bền vững** |
| Hash ở client rồi lưu trực tiếp digest client | Digest có thể trở thành bí mật đăng nhập có thể replay; cost yếu | Dùng HTTPS và password hasher phía server |
| Lưu `SHA-256(password + salt)` | Salt không làm hash nhanh đủ chậm trước dò đoán offline | Dùng password hashing chuyên dụng |
| Tạo salt bằng email/timestamp hoặc dùng chung salt | Mất đặc tính ngẫu nhiên/độc lập | Để thư viện sinh salt CSPRNG riêng |
| Hash hai lần hoặc prehash tùy tiện | Có thể tạo lỗi đầu vào và tương thích, không đồng nghĩa an toàn hơn | Dùng API đã được thiết kế/đánh giá |
| Để middleware log body request đăng ký | Rò rỉ mật khẩu ngoài DB chính | Redact tại nơi thu thập log/tracing |
| Đưa plaintext vào queue để hash “lúc rảnh” | Queue và bản sao là kho plaintext mới | Không persist password trong job; hash ở thành phần tin cậy |
| Hạ cost để đăng ký nhanh hơn mà không đánh giá | Các verifier mới dễ bị dò đoán ngoại tuyến hơn | Benchmark và giới hạn tài nguyên, chọn policy có căn cứ |
| Đăng ký trùng email thì UPDATE hash tài khoản cũ | Cho phép chiếm quyền tài khoản qua signup | UNIQUE constraint, không overwrite credential |
| Không lưu algorithm/salt/cost với hash | Khó verify hoặc nâng cấp khi thư viện thay đổi | Lưu verifier tự mô tả hoặc bộ metadata nhất quán |
| Coi bcrypt cho phép vô hạn byte đầu vào | Có nguy cơ cắt đầu vào, bỏ qua hậu tố mật khẩu | Kiểm tra hành vi thư viện hoặc dùng Argon2id |
| Gửi verifier trả về client để debug | Tạo thêm nơi bị lấy hash để đoán offline | Không trả password verifier trong API |
| Rehash sau đăng ký bằng cách đổi metadata | Verifier không khớp phép tính đã tạo | Tạo hash mới từ mật khẩu đúng, lưu nguyên bộ |

## 13. Tình huống áp dụng

**Tình huống A — Đăng ký lưu password vào bảng `pending_users`, hash sau khi xác minh email.** Đây là thiết kế không an toàn: plaintext có thể nằm trong DB nhiều ngày và xuất hiện trong backup. **Phương án:** hash ngay khi người dùng gửi mật khẩu, lưu verifier trong bản ghi pending và dùng token xác minh email độc lập.

**Tình huống B — Frontend gửi `SHA-256(password)` qua HTTPS; backend lưu digest này.** Hash ở client không thay thế server-side password hashing, và digest trở thành giá trị đăng nhập có thể bị phát lại nếu giao thức chấp nhận nó. **Phương án:** gửi qua HTTPS và tạo verifier bằng Argon2id/scrypt/bcrypt/PBKDF2 phù hợp ở server.

**Tình huống C — Hai request đăng ký cùng email đến đồng thời.** Cả hai đều kiểm tra “email chưa tồn tại”, rồi cố INSERT. **Phương án:** ràng buộc UNIQUE trong DB là nguồn quyết định; chỉ một request tạo account. Không cập nhật hash của account cũ từ request thất bại.

**Tình huống D — KDF tốn 64 MiB/req và có đột biến signup.** Một lần hash riêng lẻ ổn nhưng hàng trăm request có thể làm thiếu RAM. **Phương án:** giới hạn concurrency, rate limit, đo p95/p99 và RAM; không bỏ hashing hoặc tự hạ work factor tùy tiện.

**Tình huống E — Một người dùng nhập passphrase dài có ký tự Unicode.** Backend áp dụng `strip().lower()` và bcrypt mà không xét byte. **Phương án:** không biến đổi mật khẩu như định danh, quản lý encoding/normalization nhất quán và tránh cắt âm thầm; cân nhắc Argon2id cho luồng mới.

**Tình huống F — DB commit thành công nhưng gửi email xác minh thất bại.** Phương án sai là lưu mật khẩu rõ để “gửi lại yêu cầu tạo tài khoản”. **Phương án:** giữ account pending có verifier, cho phép gửi lại token xác minh an toàn; không cần truy cập mật khẩu gốc.

**Tình huống G — Phát hiện rằng request logger đã lưu plaintext trong một thời gian.** Việc đổi code hash đúng không tự xóa được dữ liệu trong log cũ. **Phương án:** đánh giá phạm vi lộ dữ liệu, giảm quyền và thời hạn lưu, xóa theo chính sách, xử lý sự cố và cân nhắc yêu cầu đổi mật khẩu nếu có nguy cơ mật khẩu đã bị tiếp cận.

## 14. Bảng kiểm trước khi triển khai

| Câu hỏi kiểm tra | Kết quả mong đợi |
| --- | --- |
| Mật khẩu có đi qua HTTPS/TLS không? | Có; không dùng URL, query string, analytics |
| Máy chủ có hash trước thao tác ghi credential vào DB không? | Có; DB chỉ nhận verifier |
| Có dùng password hasher uy tín, được bảo trì không? | Argon2id ưu tiên khi phù hợp; lựa chọn khác có căn cứ |
| Salt có mới và ngẫu nhiên cho mỗi verifier không? | Thư viện sinh CSPRNG và lưu kèm verifier |
| Có lưu algorithm, version, cost, salt, hash đầy đủ không? | Một chuỗi tự mô tả hoặc bộ cột nhất quán |
| Có kiểm tra mật khẩu mà không tự cắt/biến đổi âm thầm không? | Chính sách rõ ràng về độ dài, Unicode/bytes và passphrase |
| Có kiểm soát input và abuse **trước khi** chạy KDF không? | Rate limiting, giới hạn request/worker/queue |
| Có benchmark cost dưới tải thật không? | Có số liệu CPU/RAM, p95/p99, throughput và kế hoạch đánh giá lại |
| Có ngăn plaintext đi vào log, tracing, queue, cache và backup không? | Có redaction và không persist password |
| Có UNIQUE constraint và xử lý đăng ký trùng an toàn không? | Không overwrite credential cũ, không để race tạo tài khoản trùng |
| Có tách xác minh email/token khỏi password verifier không? | Có; không cần lưu mật khẩu để gửi lại email |
| Có hạn chế quyền đọc verifier và response serialization không? | DB/backup/API/audit chỉ truy cập dữ liệu cần thiết |
| Có quy trình verify/rehash cho đăng nhập về sau không? | Verify theo salt/cost cũ, rehash sau khi mật khẩu đúng |
| Có MFA và kiểm soát phiên theo yêu cầu sản phẩm không? | Có lớp bảo vệ online bổ sung, không nhầm với hashing |

## 15. Ghi nhớ

- **Hash trước khi lưu** nghĩa là password được xử lý bằng **password hasher phía server trước mọi thao tác ghi bền vững**. Không lưu tạm plaintext để batch xử lý về sau.
- **Chỉ lưu verifier**, gồm thuật toán, phiên bản/tham số, salt và hash. Salt không bí mật, nhưng không nên công khai cả verifier.
- **HTTPS, password hashing và MFA/rate limiting là các lớp phòng vệ khác nhau.** Hash nhanh hoặc hash ở client đơn thuần không thay thế Argon2id/scrypt/bcrypt/PBKDF2 cấu hình phù hợp trên server.
- **Không để password rò rỉ ngoài DB.** Middleware log, APM, queue, cache, session và analytics cũng có thể trở thành nơi chứa plaintext nếu cấu hình sai.
- **Thiết kế an toàn cả khi có lỗi và tải cao.** Rate limit signup, giới hạn concurrency KDF, dùng UNIQUE constraint và không cập nhật account cũ khi đăng ký trùng.
- **Sau đăng ký, đăng nhập dùng `verify()`.** Không tạo salt mới để so sánh chuỗi hash; khi cần nâng cost/thuật toán, rehash từ mật khẩu đã xác minh đúng.

### Tài liệu tham khảo

- [OWASP — Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html): password hashing, Argon2id, work factor, salt, pepper và nâng cấp verifier.
- [OWASP — Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html): xây dựng luồng đăng ký/đăng nhập, chính sách mật khẩu, ngăn enumeration và lạm dụng.
- [NIST SP 800-63B — Authentication and Lifecycle Management](https://pages.nist.gov/800-63-4/sp800-63b/): yêu cầu với mật khẩu và password verifier, các biện pháp xác thực bổ sung.
- [RFC 9106 — Argon2 Memory-Hard Function](https://www.rfc-editor.org/rfc/rfc9106): tham số và cơ sở mật mã của Argon2id.
- [argon2-cffi — PasswordHasher API](https://argon2-cffi.readthedocs.io/en/stable/api.html): API tạo password verifier, xác minh và rehash.
- [OWASP — Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): tránh ghi bí mật, password và dữ liệu xác thực nhạy cảm trong log.
