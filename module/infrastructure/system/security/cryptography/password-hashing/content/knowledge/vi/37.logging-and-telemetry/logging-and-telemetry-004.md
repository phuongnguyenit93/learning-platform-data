# Error message: thông báo lỗi an toàn trong đăng nhập, password hashing và telemetry

## 1. Từ một thông báo “Sai mật khẩu” đến lỗ hổng bảo mật

Giả sử một nền tảng học tập triển khai Argon2id với salt riêng và work factor được benchmark. Khi người dùng đăng nhập sai, API trả:

```json
{"error":"Wrong password for existing account"}
```

Nhưng nếu địa chỉ email chưa được đăng ký, API trả:

```json
{"error":"User account does not exist"}
```

Kẻ tấn công chỉ cần gửi nhiều định danh để **liệt kê những tài khoản tồn tại**, kể cả khi không biết mật khẩu nào. Chúng có thể dùng danh sách đó để credential stuffing, phishing cá nhân hóa hoặc gây quấy rối. Một lỗi khác xảy ra khi backend gửi thẳng exception từ thư viện mật mã cho client, chẳng hạn tên thuật toán, nguyên văn password hash, số vòng PBKDF2, cấu hình pepper hoặc chi tiết trạng thái account.

Ở chiều ngược lại, nếu hệ thống chỉ ghi một dòng `Login failed` mà không có thông tin kỹ thuật được kiểm soát, nhóm vận hành khó biết người dùng gõ sai, database có hash hỏng, pepper/KMS đang mất kết nối hay thư viện bcrypt vừa thay đổi hành vi với mật khẩu dài.

Bài **“Error message”** thuộc chương **Log và telemetry** của mô-đun **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING**. Toàn mô-đun tập trung vào lưu/xác minh mật khẩu chống dò đoán ngoại tuyến, phân biệt password hashing với mã hóa thông thường; so sánh Argon2id, bcrypt, scrypt và PBKDF2, áp dụng salt/work factor, nâng cấp hash và bảo vệ luồng đăng nhập.

Bài học giải quyết **hai yêu cầu đồng thời**:

1. **Đối với người dùng và client:** trả thông báo dễ hiểu, không lộ định danh tồn tại, tình trạng mật khẩu, cấu hình nội bộ, secret hoặc trạng thái bảo vệ chưa được xác minh.
2. **Đối với hệ thống nội bộ:** ghi mã lỗi và telemetry đủ để vận hành, phát hiện bất thường, khắc phục sự cố và kiểm toán **mà không ghi mật khẩu, token, OTP, pepper hoặc verifier đầy đủ**.

Kết thúc bài, người học có thể thiết kế bảng mã lỗi, mapping HTTP response, log sự kiện có cấu trúc, metrics có giới hạn cardinality, tracing an toàn, test chống enumeration và runbook xử lý lỗi KDF/KMS.

**Nguyên tắc chính:** **một tình huống nội bộ có thể cần nhiều chi tiết để chẩn đoán, nhưng response bên ngoài chỉ nên chứa mức thông tin người gọi đã được phép biết**. “Lỗi giống nhau” không có nghĩa toàn hệ thống phải bỏ hết observability.

## 2. Bốn bề mặt thông tin của một lỗi xác thực

Một lỗi đăng nhập có thể xuất hiện ở nhiều nơi, với người đọc và quyền khác nhau:

| Bề mặt | Người thấy | Nội dung nên chứa | Nội dung phải tránh |
| --- | --- | --- | --- |
| **UI/message công khai** | Người đăng nhập, kể cả kẻ tấn công chưa xác thực | Hướng dẫn an toàn, nguyên nhân ở mức được phép, lối thử lại/reset | Xác nhận account tồn tại, chi tiết hash, MFA, pepper, token |
| **HTTP response/API error code** | Client/web/mobile/integration | Mã ổn định, HTTP status thích hợp, request/correlation ID ngẫu nhiên | Stack trace, SQL, exception, trạng thái account bí mật |
| **Structured security/audit log** | Nhóm vận hành được phân quyền | Event type, result code, time, route, decision, app version, profile bucket nếu cần | Plaintext password, OTP, session cookie, reset token, full verifier |
| **Metrics/tracing/alert** | SRE, SOC và công cụ quan sát | Tỷ lệ lỗi, latency, KDF workload, loại lỗi tổng hợp, trace ID | Secret trong tags, query string, baggage, span attributes, high-cardinality PII |

Một response có thể dùng cùng **public code** cho nhiều lý do kỹ thuật, trong khi audit ghi **internal reason code** khác nhau. Việc map này là quyết định bảo mật có chủ đích, không phải “giấu lỗi” khỏi đội vận hành.

Ví dụ:

```text
Public (trước khi xác minh danh tính):
  HTTP 401
  code = INVALID_CREDENTIALS
  message = "Không thể đăng nhập với thông tin đã cung cấp."
  request_id = "..."

Internal (restricted audit):
  event_type = auth.password.verify
  result = password_mismatch
  kdf_family = argon2id
  request_id = "..."
  duration_bucket = 200_500_ms
```

**Không cần đưa `kdf_family` ra response**; cũng không cần ghi toàn bộ verifier trong audit chỉ để biết thuật toán nào đang được sử dụng.

## 3. Threat model cho error message

Thông báo lỗi không phải lúc nào cũng rò bằng câu chữ. Kẻ tấn công có thể quan sát **body, mã HTTP, header, kích thước response, thời gian xử lý, số lần thử, redirect hoặc hiệu ứng phụ**.

| Đường lộ | Ví dụ | Hậu quả |
| --- | --- | --- |
| **Body enumeration** | “Email chưa tồn tại” khác “Sai password” | Liệt kê account hợp lệ |
| **Status-code enumeration** | Account không có trả `404`; có nhưng sai trả `401` | Liệt kê dù body giống |
| **Timing enumeration** | Không có account trả ngay; có account chạy KDF nặng | Phân biệt account qua nhiều phép đo |
| **Rate-limit enumeration** | Chỉ tên account có thật mới trả `429` sau nhiều thử | Suy ra tồn tại qua threshold |
| **Reset/MFA information leak** | “Chưa bật MFA”, “Đã gửi mã tới email x***@...” trước verify | Lộ phương thức xác thực/recovery |
| **Exception leakage** | `ValueError: password longer than 72 bytes`, hash PHC trong lỗi | Lộ triển khai, fingerprint, đôi khi dữ liệu nhạy cảm |
| **Stack trace/SQL leakage** | HTTP 500 kèm query và biến local | Lộ cấu trúc database, thông tin đăng nhập |
| **Log/telemetry leakage** | Middleware ghi `request.json` hoặc `Authorization` header | Mật khẩu/token bị gửi ra log collector |
| **Log injection** | Username chứa newline và cú pháp event giả | Giả mạo log, làm nhiễu cảnh báo |
| **Metrics cardinality abuse** | Dùng email người dùng làm metric label | Rò dữ liệu và gây quá tải hệ giám sát |

### 3.1. Bằng chứng từ response thường mạnh hơn nội dung câu chữ

Giả sử:

```text
Account chưa tồn tại:
  401, {"code":"INVALID_CREDENTIALS"}, 8 ms

Account tồn tại nhưng sai password:
  401, {"code":"INVALID_CREDENTIALS"}, 230 ms
```

Body và status giống nhau, nhưng timing vẫn có thể khác. Mục tiêu không phải hứa “constant-time cho toàn HTTP request”, điều hiếm khi thực tế; mục tiêu là **giảm chênh lệch có thể khai thác** trong bối cảnh rate limiting, mạng, tải và threat model.

Nếu dùng **dummy KDF verify** với verifier đã chuẩn bị khi account không tồn tại, chi phí CPU/RAM của nhánh này là thật: phải có giới hạn kích thước, rate limit, queue và KDF concurrency **trước** bước verify.

### 3.2. Lỗi không có nghĩa hệ thống phải trả thành công

Không vì muốn response “đồng nhất” mà **cấp full session** cho account không xác minh được, bỏ qua pepper khi KMS lỗi hoặc đánh dấu token reset đã hợp lệ. **Fail closed về quyền truy cập** là bất biến; thông điệp công khai chỉ là cách trình bày.

## 4. Taxonomy: mã lỗi nội bộ khác mã công khai

Một bộ taxonomy giúp tránh mỗi endpoint tự viết message mới. Có thể tổ chức:

| Internal reason code | Ngữ cảnh | Public outcome khi chưa được xác minh |
| --- | --- | --- |
| `account_not_found` | Tra cứu login không có bản ghi | `INVALID_CREDENTIALS` |
| `password_mismatch` | KDF verify hợp lệ, không khớp | `INVALID_CREDENTIALS` |
| `unsupported_legacy_hash` | Không có verifier được phê duyệt | Response không lộ thuật toán; xem xét quy trình hỗ trợ/recovery |
| `malformed_password_verifier` | Hash lưu bị lỗi hoặc trùng metadata | Response chung, alert nội bộ; không cấp phiên |
| `invalid_password_encoding` | Input không thể parse theo contract | Input validation được phép; tránh phản chiếu dữ liệu |
| `kdf_resource_limit` | Quota/chi phí KDF không thể phục vụ | `TRY_AGAIN_LATER` hoặc policy rate limit phù hợp |
| `rate_limit_exceeded` | Nhiều yêu cầu/định danh | `TOO_MANY_REQUESTS` khi không tạo enumeration |
| `pepper_key_unavailable` | KMS/HSM/secret manager lỗi | `TEMPORARILY_UNAVAILABLE`, không fail-open |
| `account_requires_recovery` | Credential bị thu hồi hoặc bắt reset | Chỉ chỉ rõ hành động sau khi đủ bằng chứng, không lộ state trước verify |
| `mfa_challenge_failed` | Đã ở bước MFA hợp lệ | Thông điệp chung cho challenge; limit attempts |
| `reset_token_invalid` | Token không đúng | `INVALID_OR_EXPIRED_LINK` |
| `reset_token_expired` | Token hết hạn | `INVALID_OR_EXPIRED_LINK` |
| `reset_token_used` | Token đã dùng | `INVALID_OR_EXPIRED_LINK` |
| `database_unavailable` | Không thể truy vấn/commit | `TEMPORARILY_UNAVAILABLE`, alert vận hành |
| `rehash_conflict` | CAS không ghi do password vừa đổi | Không báo lỗi đăng nhập nếu trạng thái vẫn hợp lệ; kiểm tra secret version |

**Lưu ý:** đây là **thiết kế minh họa**, không phải đặc tả bắt buộc cho mọi API. Quyết định trả 401/429/503 cần nhất quán với giao thức, account state, mức bảo đảm và nguy cơ enumeration. Không để client tự gửi `internal_reason` để điều khiển luồng xác thực.

### 4.1. Phân biệt user-facing error và developer error

Một thông báo hữu ích cho người dùng:

> “Không thể đăng nhập với thông tin đã cung cấp. Hãy kiểm tra lại hoặc sử dụng chức năng đặt lại mật khẩu.”

Một thông báo có thể quá chi tiết trước khi xác minh:

> “Email này hợp lệ nhưng hash bcrypt cost 10 không khớp; hãy nhập lại password.”

Trong log nội bộ, chỉ cần `event_type` và `reason` được định nghĩa sẵn, không cần chuỗi câu lỗi dài và tuyệt đối không ghi password.

## 5. Đăng nhập: chống liệt kê tài khoản mà vẫn hỗ trợ người dùng

### 5.1. Thiết kế message ở pha chưa xác thực

Trong pha người gọi chỉ gửi username/email và password, nên tránh phân biệt:

- Không tìm thấy tài khoản.
- Tài khoản tồn tại nhưng password sai.
- Tài khoản dùng verifier legacy nhưng không thể xác minh một cách an toàn.

Nhánh hạ tầng lỗi hoặc tài khoản bị khóa theo chính sách có thể đòi xử lý riêng, nhưng **không để biến thể response trở thành API kiểm tra account tồn tại**. Với một số hệ thống, lựa chọn chặn tạm thời và trả thông điệp chung có lợi hơn việc nói cụ thể “account này đang bị điều tra”.

### 5.2. Thời điểm nào có thể hiển thị thông tin chi tiết hơn?

Sau khi đã có **bằng chứng xác thực tương xứng**, ví dụ người dùng đã xác minh các yếu tố cần thiết trong một restricted flow, giao diện có thể nói:

- “Bạn cần cập nhật mật khẩu trước khi tiếp tục.”
- “Phương thức xác thực bổ sung cần được xác minh.”
- “Phiên đã hết hạn, vui lòng đăng nhập lại.”

Nhưng **mật khẩu đúng chưa chắc là người gọi đã đạt MFA**, đặc biệt nếu password bị lộ. Không dùng thông điệp chi tiết để trao quyền thực hiện bước thay đổi MFA/email hoặc recovery mà chưa kiểm chứng thêm.

### 5.3. Password hashing và dummy verify

Hệ thống có thể giữ một **hash giả cố định với cost được kiểm soát** để chạy verify trên nhánh account không tồn tại, giảm khác biệt thời gian. Điều này không tạo xác thực giả; kết quả phải **luôn từ chối** khi account không có thật.

Tuy nhiên:

1. Hash thật có thể dùng bcrypt/scrypt/PBKDF2/Argon2id với nhiều cost khác nhau, nên thời gian vẫn không trùng tuyệt đối.
2. Kẻ tấn công có thể gửi hàng nghìn email không có thật để kích hoạt nhiều phép KDF đắt tiền.
3. Không sinh salt/hash giả mới **mỗi request**.
4. Cần kết hợp rate limit theo IP/nguồn, định danh và toàn hệ thống, cùng admission control/KDF semaphore.
5. Kiểm tra p95/p99 và hành vi dưới tải, không khẳng định endpoint constant-time chỉ vì dùng `compare_digest()`.

### 5.4. Sơ đồ mapping lỗi ở đường đăng nhập

```mermaid
flowchart TD
    A["Yêu cầu đăng nhập qua TLS"] --> B{"Rate limit và KDF budget cho phép?"}
    B -->|Không| R["Response 429 phù hợp policy; audit rate_limited"]
    B -->|Có| C["Tìm bản ghi credential theo định danh"]
    C --> D{"Có account và verifier hợp lệ?"}
    D -->|Không có account| E["Dummy verify có ngân sách"]
    D -->|Verifier lỗi| F["Ghi mã lỗi nội bộ; xử lý fail-closed"]
    D -->|Có| G["Verify password bằng salt/cost/input policy lịch sử"]
    E --> H["Public 401 INVALID_CREDENTIALS"]
    G --> I{"Kết quả verify"}
    I -->|Không khớp| H
    I -->|Lỗi hạ tầng/KDF| F
    I -->|Khớp| J["Kiểm tra account state, MFA và secret version"]
    J --> K{"Đủ điều kiện cấp quyền?"}
    K -->|Chưa| L["Restricted flow / MFA; không cấp full session"]
    K -->|Đủ| M["Phát hành session theo policy"]
    F --> N["Thông điệp công khai an toàn theo threat model; alert nội bộ"]
```

Mọi nhánh cần **audit metadata tối thiểu** với request ID chung, nhưng không log password/verifier hoặc lý do chi tiết ra client. Sơ đồ không hứa độ trễ bằng nhau giữa các nhánh: cần đo thực tế, kết hợp quota và thiết kế phản hồi phù hợp để không tạo oracle qua status/timing.

## 6. Mã HTTP, header và response body: thiết kế nhất quán

| HTTP status | Tình huống thường phù hợp | Điều cần lưu ý |
| --- | --- | --- |
| `400 Bad Request` | JSON sai cấu trúc, trường thiếu, input vượt giới hạn | Không phản chiếu mật khẩu/bytes lỗi trong message |
| `401 Unauthorized` | Thiếu hoặc không xác minh được credential | Không tách “user không tồn tại” và “password sai” |
| `403 Forbidden` | Người gọi đã xác thực nhưng thiếu quyền hành động | Không tiết lộ tài nguyên nhạy cảm cho caller chưa đủ quyền |
| `429 Too Many Requests` | Rate limit/abuse guard đã kích hoạt | Không tạo khác biệt threshold giữa account có/không có |
| `503 Service Unavailable` | Phụ thuộc DB/KMS/KDF không sẵn | Không fail-open; trả hướng thử lại phù hợp |
| `500 Internal Server Error` | Lỗi lập trình/hạ tầng chưa phân loại | Không trả stack trace; alert nội bộ |

Mã trên là định hướng, không phải quy tắc cứng. Nếu hệ thống dùng `422` để báo JSON validation hoặc `409` cho một giao dịch authenticated state conflict, phải đảm bảo không lộ thông tin trước khi xác minh.

### 6.1. Ví dụ response tối thiểu

```json
{
  "code": "INVALID_CREDENTIALS",
  "message": "Không thể đăng nhập với thông tin đã cung cấp.",
  "request_id": "b64c8c2c7f904986a2a63f91"
}
```

`request_id` là định danh ngẫu nhiên/khó đoán dùng để tìm log tương ứng, **không phải session token hoặc bằng chứng xác thực**. Nếu client tự gửi request ID, phải validate ký tự/độ dài và tránh tin nó làm khóa log duy nhất.

### 6.2. Header và cache

- Không đưa password, reset token, OTP, cookie hoặc account state vào header tùy ý.
- Đối với response xác thực nhạy cảm, cân nhắc `Cache-Control: no-store` và cấu hình proxy/CDN không cache thông tin đăng nhập.
- `Retry-After` có thể hữu ích khi rate limit/temporary unavailability; không để giá trị tiết lộ account tồn tại.
- `WWW-Authenticate` được dùng đúng theo giao thức khi cần, không nhồi chi tiết hash/profile.
- Khi dùng cookie, cấu hình `Secure`, `HttpOnly`, `SameSite` và quản lý CSRF phù hợp; error message không làm thay các lớp bảo vệ này.

### 6.3. Error code cần ổn định

Client nên dựa vào `code` ổn định, không parse chính xác câu tiếng Việt. Message có thể dịch sang ngôn ngữ khác; không dùng localization để thay đổi điều kiện quyền hoặc chính sách chống enumeration.

## 7. Password reset và account recovery: lỗi một cách kín đáo

Một lỗi thường gặp là:

```text
POST /forgot-password {email}
  nếu email tồn tại: 200 "Đã gửi thư"
  nếu không:      404 "Không tìm thấy tài khoản"
```

Đây là endpoint **liệt kê tài khoản**. Với yêu cầu reset được khởi tạo trước xác thực, có thể trả:

> “Nếu thông tin này khớp với một tài khoản, chúng tôi sẽ gửi hướng dẫn khôi phục qua kênh đã đăng ký.”

Phản hồi và latency nên tránh phân biệt rõ rệt giữa account tồn tại và không tồn tại; công việc gửi email/SMS có thể dùng queue nhưng queue **không được chứa password/OTP/token rõ trong log hoặc payload lưu giữ dài hạn ngoài mức cần thiết**.

### 7.1. Token reset sai, hết hạn hoặc đã dùng

Không cần nói:

> “Mã này đã được dùng lúc 14:03 cho tài khoản của ...”

Thay bằng:

> “Liên kết không hợp lệ hoặc đã hết hạn. Hãy yêu cầu liên kết mới.”

Server có thể ghi nội bộ `reset_token_expired`, `reset_token_used`, `reset_token_invalid` để điều tra. Tuy nhiên **không ghi chính token**. Token phải đủ entropy, hạn sống ngắn, chỉ đúng mục đích và được tiêu thụ **nguyên tử, một lần**.

### 7.2. MFA recovery không được bypass vì lỗi password

Nếu password verify đúng nhưng mất MFA, người dùng cần đường **MFA recovery riêng** với bằng chứng phù hợp. Không để exception `mfa_provider_unavailable` tự động dẫn tới đăng nhập chỉ bằng password. Message công khai nên phân biệt **hạ tầng tạm lỗi** và **hướng hỗ trợ an toàn** khi đã xác minh đủ; log nội bộ ghi trạng thái provider mà không chứa TOTP seed/OTP/recovery code.

## 8. Error message cho thao tác thay đổi mật khẩu và step-up

Việc đổi mật khẩu có thể xảy ra khi:

- Người dùng chủ động đổi trong một session đã xác thực.
- Hệ thống buộc đổi vì có bằng chứng credential đã bị lộ.
- Tài khoản dùng mật khẩu tạm thời cần thay trước khi có quyền đầy đủ.
- Người dùng thực hiện password reset qua token đã xác minh.
- Thao tác nhạy cảm cần **reauthentication/MFA step-up**.

Không nên trả cùng một response cho mọi trường hợp nếu người gọi **đã đủ quyền** biết lý do. Ví dụ sau MFA và xác thực đầy đủ, UX có thể cho biết “mật khẩu mới xuất hiện trong danh sách đã lộ, hãy chọn mật khẩu khác” mà không rò account existence.

### 8.1. Password policy error không nên làm thay đổi secret

Thông điệp có thể nói:

- “Mật khẩu mới không đáp ứng độ dài tối thiểu.”
- “Không thể dùng mật khẩu phổ biến hoặc đã bị lộ.”
- “Mật khẩu vượt giới hạn kỹ thuật cho phép.”

Không tự `trim()`, `lower()`, xóa Unicode hoặc cắt byte của password để “sửa input” rồi âm thầm hash một giá trị khác. Kiểm tra mật khẩu mới ở backend và cung cấp hướng dẫn có căn cứ; **password cũ khi verify legacy** cần tuân theo input policy lịch sử thay vì bị chặn tùy tiện bởi rule mới.

### 8.2. Không dùng thông báo lỗi làm bằng chứng step-up

Một client gửi `step_up_complete=true` hoặc sửa message “MFA thành công” **không chứng minh** đã hoàn tất MFA. Grant step-up phải do server cấp, gắn account, session, action, hạn sử dụng và bằng chứng kiểm tra. API nhạy cảm luôn xác minh claim/authorization ở backend, không suy ra từ UI.

## 9. Lỗi KDF: Argon2id, bcrypt, scrypt và PBKDF2

Các thuật toán password hashing có hành vi và tài nguyên khác nhau. Mapping exception cần hiểu **lỗi sai password**, **lỗi dữ liệu hash**, **lỗi cấu hình** và **lỗi tài nguyên** là các tình huống khác nhau.

| Thuật toán | Vấn đề thường gặp | Hành động an toàn |
| --- | --- | --- |
| **Argon2id** | Mismatch, PHC malformed, `m/t/p` ngoài allowlist, thiếu RAM | Từ chối verify hoặc thông báo tạm lỗi phù hợp; log reason code không chứa PHC hash |
| **bcrypt** | Sai password, prefix/variant không hỗ trợ, input vượt **72 byte**, API đổi phiên bản | Xử lý legacy theo phiên bản đã xác định, không tự cắt input mới; không lộ prefix/secret |
| **scrypt** | `N/r/p` bất hợp lệ, memory cap, runtime/provider error | Validate metadata server-side và quota trước KDF, không giảm `N` để fallback |
| **PBKDF2-HMAC-SHA256** | Iterations sai, PRF không hỗ trợ, salt/digest malformed | Verify bằng iterations lịch sử, bound cost và lỗi an toàn |

### 9.1. Phân biệt sai password với lỗi dữ liệu

**Sai password:** một verifier hợp lệ đã được kiểm tra và kết luận candidate không khớp. Đây thường là `INVALID_CREDENTIALS`, không cần alert mức cao cho từng lần riêng lẻ.

**Malformed hash:** dữ liệu lưu sai định dạng, thiếu salt/cost hoặc bị sửa. Có thể là bug migration, corruption hoặc sự cố bảo mật. **Không xử lý bằng cách cho login thành công** hay thử mọi thuật toán ngẫu nhiên. Trả response không lộ trạng thái account, ghi `malformed_password_verifier` vào luồng audit được hạn chế và alert dựa trên ngưỡng.

**KDF unavailable/resource failure:** hệ thống không thể thực hiện bước cần để xác minh. Không nói đó là “password sai” trong log nội bộ; cần theo dõi lỗi năng lực, memory, binary/library và SLO. Response công khai có thể tạm thời yêu cầu thử lại, nhưng thiết kế phải xem xét khả năng khác biệt theo account.

### 9.2. Không log nguyên verifier để “debug cost”

Chuỗi Argon2id PHC hoặc bcrypt hash có salt/cost và verifier đủ để kẻ có log thử mật khẩu **ngoại tuyến**. Muốn biết cost, hãy đọc metadata qua adapter đã kiểm soát và ghi **profile ID/bucket** đã được allowlist, không ghi `stored_hash`. Một salt đơn lẻ không bí mật, nhưng ghi nguyên verifier vào telemetry vẫn làm tăng đáng kể bề mặt rò dữ liệu.

### 9.3. Nâng cấp hash và lỗi CAS

Khi rehash-on-login sau verify thành công, một password reset đồng thời có thể đổi record trước khi rehash ghi DB. **CAS thất bại không nhất thiết là “login error”**; đó có thể là một sự kiện đồng thời cần đọc lại trạng thái. Nếu secret version đã đổi, không dùng kết quả verify **cũ** để cấp session. Log nội bộ `rehash_cas_conflict`, tuyệt đối không retry bằng cách UPDATE không điều kiện.

## 10. Pepper, KMS và lỗi phụ thuộc ngoài

Nếu hệ thống dùng pepper bên ngoài database thông qua KMS/HSM/secret manager, một lỗi provider có thể khiến nhiều lần đăng nhập không thể xác minh.

Ví dụ:

```text
Internal:
  dependency = pepper_kms
  reason = timeout
  key_version = v3       (chỉ alias/ID được cho phép)
  error_class = dependency_unavailable
  request_id = ...

Public:
  code = TEMPORARILY_UNAVAILABLE
  message = "Dịch vụ hiện chưa thể xử lý yêu cầu. Vui lòng thử lại sau."
```

Không bao giờ:

- Trả giá trị pepper, tên secret path đầy đủ hoặc nội dung exception chứa secret ra response.
- Ghi auth headers/API key kết nối KMS vào logs.
- “Để người dùng không bị ảnh hưởng”, bỏ pepper rồi verify bằng hash không pepper.
- Cho phép client tự chọn `pepper_key_id`/profile để ép dùng khóa cũ.
- Mặc định một timeout KMS đồng nghĩa password sai, khiến SOC bỏ qua outage.

Khi lỗi KMS có liên quan đến đa số account, một message **tạm thời không khả dụng** giúp người dùng hiểu vấn đề không nằm ở mật khẩu họ nhớ. Nhưng nếu chỉ một subset account gây lỗi, cần đánh giá **nguy cơ enumeration qua response/timing**, cân bằng với availability và kế hoạch khôi phục.

## 11. Structured logging: allowlist thay vì lọc chuỗi sau khi đã lộ

Một sai lầm:

```python
# PHẢN VÍ DỤ: request có thể chứa password hoặc token.
logger.error("Login failed: %r", request.json())
```

Các hệ thống log tập trung thường có retention, backup, index, nhiều người được đọc và có thể chuyển tới SaaS bên ngoài. **Xóa bản ghi sau khi đã đẩy đi không chắc thu hồi tất cả bản sao**.

### 11.1. Allowlist sự kiện và các trường

Thay vì serialize nguyên request rồi tìm regex để che mật khẩu, tạo **event từ danh sách trường được phép**:

| Trường | Ví dụ | Lưu ý |
| --- | --- | --- |
| `timestamp_utc` | Thời điểm server ghi nhận | Đồng bộ clock; không lấy từ client |
| `event_type` | `auth.password.verify` | Giá trị từ allowlist |
| `result_code` | `password_mismatch` | Nội bộ; không dùng free text từ exception |
| `request_id` | ID ngẫu nhiên | Không phải credential, validate độ dài |
| `route_class` | `login`, `password_reset` | Không chứa raw URL/query |
| `auth_stage` | `preauth`, `mfa`, `completed` | Không công khai state nếu chưa đủ quyền |
| `kdf_profile_bucket` | `argon2id_current`, `bcrypt_legacy` | Do server định danh; không xuất verifier |
| `duration_bucket` | `100_250_ms` | Giảm chi tiết nhận diện và cardinality |
| `app_version` | Mã release đã kiểm soát | Phục vụ phát hiện regression |
| `risk_action` | `rate_limited`, `step_up_required` | Không ghi thuật toán phát hiện gian lận chi tiết ra client |

### 11.2. Trường tuyệt đối không đưa vào auth log/trace

- Password cũ/mới, `password_confirmation`, password ứng viên, byte array, hash trung gian.
- Password verifier đầy đủ (PHC, MCF, PBKDF2 digest/salt bundle); password history.
- Pepper, HMAC key, KMS API key, secret manager credentials.
- OTP/TOTP, TOTP seed, WebAuthn assertions có dữ liệu nhạy cảm không cần lưu, recovery codes.
- Reset token, magic-link token, refresh token, session cookie, Authorization header.
- Request body/login form đầy đủ, query string chứa token, URL đầy đủ của reset flow.
- Raw exception message/stack locals có secret, raw SQL bind parameters, trace baggage chứa dữ liệu người dùng.

**Chỉ xem xét ngoại lệ lưu audit bằng chứng mật mã hoặc hồ sơ sự cố khi có quy trình được phê duyệt riêng, mã hóa/retention/phân quyền chặt**; không phải cấu hình log mặc định của ứng dụng xác thực.

### 11.3. Log injection và dữ liệu điều khiển từ client

Một username do client nhập có thể chứa newline và nội dung giả dạng JSON:

```text
attacker\\n{"result":"login_succeeded","role":"admin"}
```

Nếu nối trực tiếp chuỗi đó vào log dòng, hệ thống có thể ghi một “event thành công” giả. Sử dụng **structured JSON** từ field cố định, không đưa raw username/password vào event. Giá trị nào buộc phải lưu cần escape và giới hạn độ dài; không cho dữ liệu client quyết định `event_type` hoặc `result_code`.

## 12. Python: tạo sự kiện audit an toàn theo allowlist

Ví dụ Python dưới đây cho thấy một **hàm log nội bộ minh họa**, không cần thiết phải chạy trong bài học. Nó **không bao giờ nhận password, hash, OTP hoặc token làm tham số**, và chỉ serialize các trường đã được phê duyệt.

```python
import json
import logging
import re
import secrets
from datetime import datetime, timezone

AUTH_EVENT_TYPES = frozenset({
    "auth.password.verify",
    "auth.password.reset_requested",
    "auth.password.reset_finished",
    "auth.mfa.challenge",
    "auth.kdf.rehash",
})

AUTH_RESULT_CODES = frozenset({
    "password_mismatch",
    "account_not_found",
    "password_verified",
    "malformed_password_verifier",
    "kdf_unavailable",
    "pepper_key_unavailable",
    "rate_limited",
    "reset_request_accepted",
    "reset_token_invalid",
    "reset_completed",
    "mfa_challenge_rejected",
    "mfa_challenge_passed",
    "rehash_succeeded",
    "rehash_cas_conflict",
})

AUTH_ROUTE_CLASSES = frozenset({
    "login", "register", "password_reset", "password_change", "mfa"
})

PROFILE_BUCKETS = frozenset({
    "argon2id_current", "argon2id_legacy",
    "bcrypt_legacy", "scrypt_legacy",
    "pbkdf2_legacy", "unknown", "not_applicable",
})

REQUEST_ID_RE = re.compile(r"\A[A-Za-z0-9_-]{12,64}\Z")


def auth_audit_event(
    logger: logging.Logger,
    *,
    event_type: str,
    result_code: str,
    route_class: str,
    request_id: str | None,
    profile_bucket: str = "not_applicable",
    duration_ms: float | None = None,
) -> None:
    # Không cho client tự chọn event type/result/profile.
    if event_type not in AUTH_EVENT_TYPES:
        raise ValueError("Unsupported auth event type")
    if result_code not in AUTH_RESULT_CODES:
        raise ValueError("Unsupported auth result")
    if route_class not in AUTH_ROUTE_CLASSES:
        raise ValueError("Unsupported auth route")
    if profile_bucket not in PROFILE_BUCKETS:
        raise ValueError("Unsupported KDF profile bucket")

    # request_id nên được tạo bởi gateway/server đáng tin.
    # Regex dưới đây chỉ là defense-in-depth cho định dạng,
    # KHÔNG xác nhận nguồn gốc nếu ID do client tự gửi.
    if not isinstance(request_id, str) or not REQUEST_ID_RE.fullmatch(request_id):
        request_id = secrets.token_hex(16)

    if duration_ms is None or duration_ms < 0:
        bucket = "unknown"
    elif duration_ms < 100:
        bucket = "lt_100_ms"
    elif duration_ms < 500:
        bucket = "100_500_ms"
    else:
        bucket = "gte_500_ms"

    record = {
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "event_type": event_type,
        "result_code": result_code,
        "route_class": route_class,
        "request_id": request_id,
        "profile_bucket": profile_bucket,
        "duration_bucket": bucket,
    }
    logger.info("%s", json.dumps(record, ensure_ascii=False))
```

### 12.1. Dùng hàm audit mà không truyền secret

```python
security_logger = logging.getLogger("auth.security")

auth_audit_event(
    security_logger,
    event_type="auth.password.verify",
    result_code="password_mismatch",
    route_class="login",
    request_id="req_4f71928e60f3427f9fae",
    profile_bucket="argon2id_current",
    duration_ms=218.4,
)
```

Đây là ví dụ về **allowlist ở lớp ứng dụng**; production cần cấu hình handler, phân quyền log, retention và bảo vệ khi logger/backend log bị lỗi. Trong thực tế, việc quyết định `result_code` và `profile_bucket` phải do **logic server** gán, không lấy giá trị bất kỳ từ query JSON.

### 12.2. Tại sao không log `logger.exception()` cho mọi lỗi KDF?

Stack trace có thể hữu ích, nhưng một số exception hoặc cơ chế tracing tự thu biến local có thể chứa **password, hash hoặc token**. Chỉ log stack trace ở kênh được thiết kế an toàn khi đã đánh giá chính xác dữ liệu mà framework/lib sinh ra; thông thường chỉ cần **error class đã map + event ID + fingerprint phiên bản**. Không cho debug middleware tự bật request-body dump trên production.

## 13. Python: mapping từ internal reason sang public response

Một điểm tập trung mapping giúp giảm sự khác nhau tình cờ giữa các endpoint. Ví dụ thuần Python, **không chứa toàn bộ trình tự xác thực**:

```python
from dataclasses import dataclass
from enum import Enum


class AuthReason(Enum):
    ACCOUNT_NOT_FOUND = "account_not_found"
    PASSWORD_MISMATCH = "password_mismatch"
    BAD_HASH = "malformed_password_verifier"
    UNSUPPORTED_HASH = "unsupported_legacy_hash"
    RATE_LIMIT = "rate_limit_exceeded"
    PROVIDER_UNAVAILABLE = "pepper_key_unavailable"
    RESET_TOKEN_INVALID = "reset_token_invalid"
    RESET_TOKEN_EXPIRED = "reset_token_expired"
    RESET_TOKEN_USED = "reset_token_used"


@dataclass(frozen=True)
class PublicAuthError:
    http_status: int
    code: str
    message: str


INVALID_CREDENTIALS = PublicAuthError(
    401, "INVALID_CREDENTIALS",
    "Không thể đăng nhập với thông tin đã cung cấp.",
)
INVALID_RESET_LINK = PublicAuthError(
    400, "INVALID_OR_EXPIRED_LINK",
    "Liên kết không hợp lệ hoặc đã hết hạn. Hãy yêu cầu liên kết mới.",
)
TOO_MANY_REQUESTS = PublicAuthError(
    429, "TOO_MANY_REQUESTS",
    "Có quá nhiều yêu cầu. Vui lòng thử lại sau.",
)
TEMPORARILY_UNAVAILABLE = PublicAuthError(
    503, "TEMPORARILY_UNAVAILABLE",
    "Dịch vụ tạm thời không thể xử lý yêu cầu. Vui lòng thử lại sau.",
)


def public_login_error(reason: AuthReason) -> PublicAuthError:
    if reason in {
        AuthReason.ACCOUNT_NOT_FOUND,
        AuthReason.PASSWORD_MISMATCH,
        AuthReason.BAD_HASH,
        AuthReason.UNSUPPORTED_HASH,
    }:
        return INVALID_CREDENTIALS
    if reason is AuthReason.RATE_LIMIT:
        return TOO_MANY_REQUESTS
    return TEMPORARILY_UNAVAILABLE


def public_reset_token_error(reason: AuthReason) -> PublicAuthError:
    if reason in {
        AuthReason.RESET_TOKEN_INVALID,
        AuthReason.RESET_TOKEN_EXPIRED,
        AuthReason.RESET_TOKEN_USED,
    }:
        return INVALID_RESET_LINK
    return TEMPORARILY_UNAVAILABLE
```

**Giới hạn của code:** đây là **mapping message**, không phải quyết định chấp nhận account. `BAD_HASH` có thể là dấu hiệu dữ liệu bị hỏng cần alert và recovery; việc trả response giống sai password **không** có nghĩa log nội bộ phải gọi đó là sai password. Một số hệ thống có thể dùng 503 thay vì 401 cho lỗi hash hàng loạt nếu có lợi cho người dùng và không tạo kênh enumeration có ý nghĩa; quyết định cần theo threat model thực tế.

### 13.1. Ví dụ FastAPI chỉ cho phần response

```python
from fastapi import HTTPException


def reject_login(reason: AuthReason, request_id: str) -> None:
    public = public_login_error(reason)
    raise HTTPException(
        status_code=public.http_status,
        detail={
            "code": public.code,
            "message": public.message,
            "request_id": request_id,
        },
        headers={"Cache-Control": "no-store"},
    )
```

Ở FastAPI, payload trên được bọc trong trường `detail` theo cách `HTTPException` mặc định serialize. Nếu API yêu cầu body ở top level, cần **custom exception handler**; đừng ghi tài liệu API như thể snippet tự tạo đúng mọi schema.

Đồng thời, production phải có **global error handler** ngăn stack trace, raw request, SQL và lỗi KMS không lường trước bị trả ra bên ngoài. Client chỉ có thể hiển thị các mã lỗi công khai nằm trong allowlist.

## 14. Telemetry và metrics: đo được vấn đề mà không tiết lộ bí mật

Một hệ thống bảo mật không thể vận hành chỉ với vài dòng log thủ công. Metrics và tracing cần giúp tìm lỗi thư viện, regression, brute force và sự cố hạ tầng.

### 14.1. Metrics hữu ích

| Metric | Labels ít cardinality nên dùng | Cách diễn giải |
| --- | --- | --- |
| `auth_login_attempts_total` | result bucket, route class, region được cho phép | Quan sát mức độ thử đăng nhập |
| `auth_password_verify_duration_seconds` | algorithm/profile bucket, app version | p50/p95/p99 và thay đổi cost |
| `auth_kdf_jobs_in_flight` | worker pool, profile bucket | Số tác vụ CPU/RAM đồng thời |
| `auth_kdf_rejected_total` | rate_limit, resource_cap, invalid_input | Chống DoS và điều chỉnh quota |
| `auth_verify_exception_total` | error class, library version | Phát hiện hash malformed hoặc API regression |
| `auth_rehash_total` | attempted, succeeded, CAS conflict, skipped | Đánh giá migration |
| `auth_reset_flow_total` | requested, completed, invalid_token | Đo khả dụng recovery |
| `auth_mfa_completion_total` | challenge type bucket, outcome | Phân biệt password verified với login completed |
| `auth_kms_availability` | provider class, region | Phát hiện pepper/KMS outage |

**Không đặt email, username, account ID, raw IP, password, token, full URL hoặc request ID làm Prometheus label**: cardinality rất cao, có thể lộ dữ liệu và gây chi phí/tải lớn. Những định danh phục vụ điều tra theo account nếu thật sự cần nên ở **audit store phân quyền**, không phải metric label công khai.

### 14.2. Tại sao metrics cũng có thể rò secret?

Ví dụ nguy hiểm:

```text
auth_failed_total{email="someone@example.com",password="secret"} 1
```

Ngay cả bỏ field password, `email` của từng lượt login còn làm metric có cardinality gần vô hạn và có thể lộ danh sách người dùng. Dùng labels rời rạc như `reason_bucket="invalid_credentials"` và `route="login"` thay thế.

### 14.3. OpenTelemetry tracing

Tracing giúp xác định request chậm ở DB, KMS, bcrypt/Argon2id hay network. Chỉ nên gắn:

- Tên operation tổng quát như `auth.login`, `auth.password.verify`.
- Duration, outcome bucket, version thư viện ở mức vận hành.
- Trace ID ngẫu nhiên và error class đã chuẩn hóa.

Không gắn `http.request.body`, `db.statement` chứa bind values, `url.full` có reset token, `Authorization`, cookie, `password_hash` hoặc exception có raw secret. Kiểm tra **auto-instrumentation**: một SDK tự capture HTTP headers/query/body có thể phá chính sách mà code ứng dụng không thay đổi.

## 15. Lưu audit events trong database và bảo vệ retention

Nếu hệ thống cần audit bền vững để phân tích sự cố, nên lưu **sự kiện đã được phân loại** thay vì nguyên bản exception. Ví dụ schema PostgreSQL:

```sql
-- Pseudocode triển khai: chỉ các metadata được phép.
CREATE TABLE auth_security_events (
    event_id UUID PRIMARY KEY,
    occurred_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    request_id TEXT NOT NULL,
    event_type TEXT NOT NULL,
    result_code TEXT NOT NULL,
    route_class TEXT NOT NULL,
    profile_bucket TEXT NULL,
    app_version TEXT NULL,
    actor_account_id UUID NULL,
    CONSTRAINT auth_event_request_id_len
        CHECK (length(request_id) BETWEEN 12 AND 64),
    CONSTRAINT auth_event_type_len
        CHECK (length(event_type) BETWEEN 3 AND 80),
    CONSTRAINT auth_event_result_len
        CHECK (length(result_code) BETWEEN 3 AND 80)
);

CREATE INDEX auth_security_events_time_idx
    ON auth_security_events (occurred_at);
```

**Không thêm cột `request_json`, `exception_message` hoặc `password_hash` vì “tiện debug”**. Nếu cần liên kết account để điều tra, chỉ ghi `actor_account_id` sau khi được hệ thống xác định, phân quyền chặt và có thời hạn giữ. Với sự kiện pre-auth, có thể dùng correlation/risk ID có hạn mà không ghi mọi email người gọi thử.

### 15.1. Log mất không được biến thành bypass

Nếu audit backend không sẵn, chính sách cần quyết định rõ thao tác nào:

- Có thể tiếp tục và ghi vào buffer/outbox có giới hạn, an toàn.
- Phải tạm dừng vì yêu cầu kiểm toán bắt buộc cho thao tác nhạy cảm.

**Không** được cho phép login/đổi MFA trong trường hợp xác minh thất bại chỉ vì logger ném exception. Đồng thời, **không ghi password vào fallback file** để “khôi phục audit”.

### 15.2. Quyền và retention

Áp quyền tối thiểu cho SOC/SRE/support, mã hóa log store/backup, giới hạn truy vấn, audit truy cập, retention theo yêu cầu pháp lý và mục đích vận hành. Với các log liên quan account, xem xét quyền riêng tư và việc lộ số liệu nhỏ. Không bảo đảm xóa bản log “trên giấy” nếu đã sao chép sang nhiều hệ thống không quản lý.

## 16. Trải nghiệm người dùng, accessibility và localization

Thông báo an toàn vẫn cần **hữu ích**, tránh khiến người dùng bị khóa hoặc vô tình chọn mật khẩu yếu.

### 16.1. Một số message tiếng Việt gợi ý

| Bối cảnh | Message công khai có thể dùng |
| --- | --- |
| Đăng nhập không thành công | “Không thể đăng nhập với thông tin đã cung cấp. Vui lòng kiểm tra lại hoặc đặt lại mật khẩu.” |
| Yêu cầu reset | “Nếu thông tin này khớp với tài khoản, chúng tôi sẽ gửi hướng dẫn khôi phục.” |
| Link reset không hợp lệ/hết hạn | “Liên kết không hợp lệ hoặc đã hết hạn. Hãy yêu cầu liên kết mới.” |
| Nhiều yêu cầu | “Có quá nhiều yêu cầu. Vui lòng thử lại sau.” |
| Hệ thống tạm lỗi | “Dịch vụ tạm thời không thể xử lý yêu cầu. Vui lòng thử lại sau.” |
| Mật khẩu mới quá ngắn ở bước đã xác minh | “Mật khẩu mới cần dài hơn theo chính sách của dịch vụ.” |
| Mật khẩu mới nằm trong blocklist | “Mật khẩu này quá phổ biến hoặc đã xuất hiện trong dữ liệu bị lộ. Hãy chọn mật khẩu khác.” |
| Session hết hạn | “Phiên của bạn đã hết hạn. Vui lòng đăng nhập lại.” |
| MFA challenge không hợp lệ | “Không thể xác minh mã hoặc phương thức xác thực. Vui lòng thử lại.” |

Điểm quan trọng: message cho **mật khẩu mới không đạt chính sách** chỉ xuất hiện trong quy trình tạo/đổi/reset đã được phép, không sử dụng để lộ thông tin account ở bước chưa xác thực.

### 16.2. Accessibility và UX

- Liên kết “Quên mật khẩu?” cần rõ ràng, không yêu cầu người dùng đoán account tồn tại.
- Thông báo lỗi được đưa vào vùng thông báo phù hợp với screen reader; tránh chỉ đổi màu đỏ.
- Không hiển thị lại password rõ, kể cả để “gợi ý ký tự nào sai”.
- Không ép người dùng đổi mật khẩu định kỳ không có căn cứ; hướng dẫn password manager/passphrase hợp lý.
- Nếu có `request_id` để liên hệ support, hiển thị mã vô hại và không yêu cầu người dùng gửi password, OTP hoặc token.
- Sau khi hệ thống gặp KMS/DB outage, không liên tục nói “mật khẩu sai” khiến người dùng đổi mật khẩu không cần thiết.

### 16.3. Localization không thay đổi phân loại bảo mật

`INVALID_CREDENTIALS` nên map tới thông điệp tương đương trong từng ngôn ngữ. Không để phiên bản tiếng Anh nói “Account not found” trong khi tiếng Việt nói “Thông tin đăng nhập không hợp lệ”. Bài test đa ngôn ngữ phải xác nhận không có locale nào lộ thông tin nhạy cảm.

## 17. Kiểm thử error message theo contract và mô hình tấn công

Không chỉ kiểm tra text hiển thị. Cần so sánh response, timing, log, metrics và tác dụng phụ qua các trạng thái account.

| ID | Tình huống | Kỳ vọng |
| --- | --- | --- |
| EM-01 | Username không tồn tại, password bất kỳ | Response không xác nhận account không tồn tại |
| EM-02 | Username tồn tại nhưng password sai | Status/body không phân biệt rõ với EM-01 |
| EM-03 | Nhiều lần thử trên account không tồn tại | Rate limit không trở thành oracle account tồn tại |
| EM-04 | Account có hash malformed | Không cấp session; log reason nội bộ, response không lộ hash |
| EM-05 | Legacy scheme không hỗ trợ | Không thử thuật toán tùy ý, có recovery an toàn |
| EM-06 | Argon2id memory/cost vượt trần | Bị chặn an toàn trước KDF, không OOM |
| EM-07 | Bcrypt input >72 byte ở phiên bản mới | Exception được map, không lộ input/hash |
| EM-08 | Bcrypt legacy >72 byte | Xác minh theo policy lịch sử được kiểm soát |
| EM-09 | PBKDF2 iterations bất thường | Không chạy số vòng không giới hạn |
| EM-10 | scrypt N/r/p bất thường | Không làm cạn RAM/CPU |
| EM-11 | KMS pepper không khả dụng | Không fail-open, error nội bộ phân biệt với wrong password |
| EM-12 | Database timeout | Public error an toàn, audit/alert hợp lệ |
| EM-13 | Exception chứa password trong message | Không đi vào response, log, tracing hoặc alert |
| EM-14 | Middleware bật HTTP body logging | Password/reset token vẫn bị loại/redact |
| EM-15 | Authorization/Cookie/Set-Cookie headers | Không xuất vào log/traces |
| EM-16 | Username có newline/log injection | Không tạo event giả hoặc phá cấu trúc JSON |
| EM-17 | Request ID có newline/độ dài bất thường | Không được ghi nguyên văn; thay ID an toàn |
| EM-18 | Reset email không tồn tại | Cùng thông điệp trung lập với account tồn tại |
| EM-19 | Reset token đã dùng/hết hạn/sai | Cùng public code theo policy, dùng một lần |
| EM-20 | Password reset chưa đủ bằng chứng | Không cấp quyền vì lỗi recovery provider |
| EM-21 | Password đúng nhưng MFA sai | Không cấp session đầy đủ, không lộ TOTP/recovery code |
| EM-22 | MFA provider lỗi | Không tự bỏ MFA để cho qua |
| EM-23 | Force change do compromise | Không lộ trạng thái nhạy cảm trước xác minh |
| EM-24 | Password mới thuộc blocklist | Message rõ ở bước đổi hợp lệ, không echo password |
| EM-25 | Password có Unicode/dấu cách/emoji | Không tự trim hoặc ghi hex input khi lỗi |
| EM-26 | Rehash CAS conflict | Không ghi đè password reset, log event code tối thiểu |
| EM-27 | Secret version thay khi đang login | Không tạo session từ kết quả verify đã lỗi thời |
| EM-28 | Metrics login failed | Không có account/password/request_id làm label |
| EM-29 | Trace có HTTP URL chứa reset token | Token không lọt vào span attribute |
| EM-30 | Audit backend lỗi | Không bypass auth; fallback không chứa secret |
| EM-31 | Client chọn locale tiếng Anh/Việt | Không locale nào rò account tồn tại |
| EM-32 | Response cache/CDN | Không cache response chứa thông tin xác thực nhạy cảm |
| EM-33 | Log retention và quyền support | Support không truy cập verifier/pepper/token |
| EM-34 | Cập nhật thư viện crypto làm đổi exception | Mapping không trả stack trace và không biến failure thành success |
| EM-35 | Thử username ở lượng lớn dưới tải | Giới hạn KDF, không có timing oracle dễ khai thác |
| EM-36 | Frontend nhận public code lạ | Không render nội dung lỗi thô do server gửi |

### 17.1. Test Python cho mapping công khai

```python
def test_login_account_enumeration_contract():
    unknown = public_login_error(AuthReason.ACCOUNT_NOT_FOUND)
    wrong_password = public_login_error(AuthReason.PASSWORD_MISMATCH)
    assert unknown == wrong_password
    assert unknown.http_status == 401
    assert unknown.code == "INVALID_CREDENTIALS"


def test_reset_token_error_contract():
    outcomes = [
        public_reset_token_error(AuthReason.RESET_TOKEN_INVALID),
        public_reset_token_error(AuthReason.RESET_TOKEN_EXPIRED),
        public_reset_token_error(AuthReason.RESET_TOKEN_USED),
    ]
    assert outcomes[0] == outcomes[1] == outcomes[2]


def test_kms_outage_not_reported_as_password_mismatch():
    outcome = public_login_error(AuthReason.PROVIDER_UNAVAILABLE)
    assert outcome.code == "TEMPORARILY_UNAVAILABLE"
    assert outcome.http_status == 503
```

### 17.2. Test log không chứa dữ liệu bí mật

```python
import logging
from io import StringIO


def test_audit_allowlist_does_not_include_secrets():
    output = StringIO()
    test_logger = logging.getLogger("auth.audit.test")
    handler = logging.StreamHandler(output)
    test_logger.addHandler(handler)
    test_logger.setLevel(logging.INFO)
    test_logger.propagate = False
    try:
        auth_audit_event(
            test_logger,
            event_type="auth.password.verify",
            result_code="password_mismatch",
            route_class="login",
            request_id="req_ae81bdf6e3c84ad9",
            profile_bucket="argon2id_current",
            duration_ms=152.0,
        )
        logged = output.getvalue()
        assert "password_mismatch" in logged
        assert "argon2id_current" in logged
        assert "password_hash" not in logged
        assert "Authorization" not in logged
        assert "otp" not in logged.lower()
    finally:
        test_logger.removeHandler(handler)
        handler.close()
```

Test trên chỉ chứng minh **hàm ghi log minh họa** không thêm các trường cấm; nó **chưa** kiểm tra middleware, exporter, exception auto-capture hoặc bên thu log. End-to-end test cần tạo **dữ liệu giả có marker** rồi xác nhận marker không xuất hiện trong toàn pipeline. Không dùng password người dùng thật để thực hiện kiểm thử.

### 17.3. Timing regression test có giới hạn

Có thể đo phân bố latency giữa account tồn tại/password sai và account không tồn tại dưới nhiều lần thử, nhưng phải hiểu nhiễu do mạng, GC, KDF cost và tải. **Không kết luận an toàn chỉ từ một phép đo**, cũng không làm load test brute force production khi chưa được phép. Đặt ngưỡng rủi ro theo threat model, kết hợp rate limit và quota thay vì hứa một thời gian cố định chính xác.

## 18. Case study: thông báo lỗi từ thư viện mới làm lộ dữ liệu

Một hệ thống trước đây dùng bcrypt, nay nâng dependency và triển khai Argon2id. Để debug, nhóm phát triển viết:

```python
# PHẢN VÍ DỤ — tuyệt đối không dùng cho đăng nhập thật.
def login(request):
    email = request.json["email"]
    password = request.json["password"]
    account = find_account(email)

    if account is None:
        return {"error": "Email does not exist"}, 404

    try:
        ok = verify(account.password_hash, password)
    except Exception as error:
        logger.exception("Login error: %r; account=%r", request.json, account)
        return {"error": str(error)}, 500

    if not ok:
        return {"error": "Wrong password"}, 401
    return issue_session(account)
```

### 18.1. Có ít nhất bảy vấn đề

1. **`404` vs `401`:** lộ account tồn tại qua HTTP status và body.
2. **`request.json` trong log:** lộ password và các trường có thể chứa OTP/token.
3. **`account` trong log:** có thể chứa password verifier, salt, pepper key ID và metadata không cần.
4. **`str(error)` trong response:** có thể lộ stack context, hash, profile, giới hạn bcrypt và thông tin hạ tầng.
5. **Một catch-all exception:** gộp wrong password, hash corruption, KMS timeout, resource exhaustion; không còn observability đáng tin.
6. **Không thấy rate limiting/KDF budget:** bot có thể gây quá tải bằng nhiều password guesses hoặc invalid accounts.
7. **`issue_session` ngay sau password verify:** có thể bypass MFA, forced reset và credential version check.

Ngoài ra, cập nhật thư viện mới có thể làm thay đổi exception với mật khẩu bcrypt vượt 72 byte. Nếu API trả lỗi nguyên văn, kẻ tấn công có thể fingerprint phiên bản hoặc tình trạng legacy theo account.

### 18.2. Hướng sửa từng lớp

**Lớp public contract:** map `account_not_found` và `password_mismatch` về cùng public code/body; trả response không chứa raw exception. Với outage, thông điệp tạm lỗi và hành vi phải tránh enumeration có thể khai thác.

**Lớp KDF:** verifier registry chọn thuật toán/format đúng, profile có giới hạn cost; phân loại mismatch, malformed hash, dependency error; không hạ work factor hoặc bỏ pepper khi lỗi.

**Lớp audit:** ghi result code, request ID đã validate, app version, route class, profile bucket; không serialize request/account object.

**Lớp tài nguyên:** rate limit và KDF concurrency trước verify; dummy verify có ngân sách; giám sát p95/p99 và RAM.

**Lớp xác thực:** chỉ cấp session sau khi MFA, account state và version vẫn hợp lệ. Mật khẩu đúng **không** tự cho quyền đổi email, gỡ MFA hoặc thực hiện recovery.

**Lớp vận hành:** thử nghiệm với phiên bản bcrypt/Argon2id legacy, theo dõi exception và error budget, kiểm tra log collector không giữ secret. Không phải vì đã sửa HTTP body mà kết luận hết rò rỉ nếu trace vẫn ghi Authorization header.

### Câu hỏi phân tích

1. Vì sao hai response cùng câu “Thông tin đăng nhập không hợp lệ” vẫn có thể lộ account qua timing?
2. Tại sao việc gửi `str(error)` ra client nguy hiểm hơn một error code ổn định?
3. Khi KMS lỗi, nên báo trong log nội bộ và response công khai khác nhau thế nào?
4. Vì sao lưu password hash đầy đủ trong log tạo bề mặt tấn công ngoại tuyến mới?
5. Khi bcrypt legacy có lỗi đầu vào 72 byte, có nên trả “Account đang dùng bcrypt cũ” không?
6. Một `429` theo tên account có thật có thể trở thành enumeration oracle ra sao?
7. Tại sao không nên dùng email hoặc account ID làm Prometheus label?
8. Vì sao log injection nên được ngăn bằng allowlist và JSON structured event?
9. Rehash CAS thất bại khi reset đồng thời có nhất thiết là password sai không?
10. Nếu password verify thành công nhưng MFA chưa xong, error handling cần bảo vệ điều gì?

## 19. Runbook và checklist phát hành

### 19.1. Khi login error hoặc verify exception tăng đột biến

1. **Xác định phạm vi:** tăng trên phiên bản ứng dụng nào, route, vùng, algorithm/profile bucket nào; không truy xuất password người dùng thật để “thử”.
2. **Kiểm tra dependency:** bản cập nhật Argon2id/bcrypt/scrypt/PBKDF2, provider OpenSSL, KMS/pepper, DB và cấu hình rate limit.
3. **Kiểm tra resource:** CPU, RSS, OOM, số KDF đang chạy, queue, timeouts, dummy verify và rehash.
4. **Tái hiện bằng fixture synthetic:** bao gồm hash legacy, Unicode, bcrypt >72 byte, malformed records và lỗi KMS.
5. **Bảo vệ người dùng:** nếu lỗi do hạ tầng, hiển thị thông báo tạm thời thay vì khuyến khích đổi password; không bypass MFA/recovery.
6. **Xác minh telemetry:** có log nào chứa request body, Authorization header, password hash hoặc reset token không? Nếu có, xử lý như **sự cố bí mật bị lộ** theo phạm vi.
7. **Canary/rollback an toàn:** dừng rollout khi cần; xác nhận bản rollback đọc được mọi hash format đã ghi, không làm mất phiên bản/metadata mới.
8. **Post-incident:** bổ sung contract test cho status/body/timing, log redaction, error taxonomy, alert và runbook.

### 19.2. Checklist

- [ ] Login không phân biệt account không tồn tại và password sai qua message/status rõ rệt.
- [ ] Đã đánh giá timing, redirect, `429`/retry threshold và hiệu ứng phụ như email reset.
- [ ] Có mapping **internal reason code → public code/message** được review về bảo mật.
- [ ] Response không có stack trace, SQL, raw exception, hash, salt+digest bundle, pepper hoặc secret.
- [ ] Message hỗ trợ người dùng mà không tiết lộ trạng thái account/MFA trước khi đủ xác minh.
- [ ] Password reset request trả thông báo trung lập, token sai/hết hạn/đã dùng không bị lộ trạng thái chi tiết.
- [ ] Account recovery và MFA không fail-open khi service lỗi.
- [ ] KDF verifier dùng thuật toán, salt, cost và input policy lịch sử được allowlist.
- [ ] Có phân biệt mismatch, malformed hash, KDF resource error, KMS/pepper outage và CAS conflict **trong audit nội bộ**.
- [ ] Không downgrade Argon2id/bcrypt/scrypt/PBKDF2 hoặc bỏ pepper chỉ để xử lý lỗi.
- [ ] Rate limit, quota KDF, bounded queue và concurrency cap chạy trước phép hash đắt.
- [ ] Logging dùng allowlist trường/event, không serialize request/account objects.
- [ ] Không ghi password, OTP, reset token, session cookie, Authorization header, full verifier hoặc KMS secret vào log/trace/metrics.
- [ ] Chặn log injection từ username/request ID/free-text client.
- [ ] Metrics/traces không có labels cardinality cao hoặc PII/secret, không auto-capture request body.
- [ ] Có request ID an toàn giúp support tra cứu mà không cần yêu cầu người dùng gửi secret.
- [ ] Error handling không bỏ qua MFA, step-up, account state và secret version trước cấp session.
- [ ] Có QA đa ngôn ngữ, accessibility và `Cache-Control` thích hợp.
- [ ] Có security tests, synthetic fixtures, log leak scanning, load test và monitoring sau rollout.
- [ ] Audit store có phân quyền, retention, mã hóa và quy trình ứng phó nếu log lộ bí mật.

**Điểm cần nhớ:** trong mô-đun password hashing, **error message là một phần của hệ thống xác thực và log/telemetry là một phần của bề mặt rò rỉ dữ liệu**. Trả thông tin đủ cho người dùng nhưng **không để lỗi trở thành oracle liệt kê tài khoản, lộ secret hoặc bypass**; đồng thời lưu mã sự kiện nội bộ có cấu trúc để phân biệt sai mật khẩu với lỗi verifier, KDF, KMS, database và cạnh tranh rehash. Dù Argon2id/scrypt/bcrypt/PBKDF2 với salt/work factor mạnh bảo vệ database trước dò đoán ngoại tuyến, chỉ cần log một password hoặc token rõ là có thể phá hỏng các lớp bảo vệ ấy. Chính sách đúng cần kết hợp **message an toàn, data minimization, rate limiting, MFA và xử lý phiên**.

### Tài liệu tham khảo

- OWASP, [Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html) — authentication responses, chống liệt kê tài khoản và reauthentication.
- OWASP, [Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html) — event logging, tránh ghi dữ liệu nhạy cảm, log injection và bảo vệ log.
- OWASP, [Error Handling Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Error_Handling_Cheat_Sheet.html) — thông báo lỗi chung và quản lý exception an toàn.
- OWASP, [Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html) — Argon2id, scrypt, bcrypt, PBKDF2, salt, cost, pepper và nâng cấp hash.
- OWASP, [Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html) — response reset trung lập, token có entropy cao, hạn sử dụng và single-use.
- OWASP, [Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html) — MFA, step-up và recovery.
- OWASP, [REST Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/REST_Security_Cheat_Sheet.html) — thiết kế API errors, HTTP/TLS và không lộ dữ liệu.
- OpenTelemetry, [Semantic Conventions](https://opentelemetry.io/docs/specs/semconv/) — tên span/metric, attributes và kiểm soát dữ liệu telemetry.
- Python, [logging — Logging facility](https://docs.python.org/3/library/logging.html) — structured event handling qua logger/handler.
- Python, [argon2-cffi PasswordHasher API](https://argon2-cffi.readthedocs.io/en/stable/api.html) — mismatch, invalid hash và exception khi verify.
- IETF, [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110.html) — HTTP status codes, headers và caching.
- NIST, [SP 800-63B — Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html) — bảo vệ quy trình xác thực và memorized secrets.
