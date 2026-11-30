# Chặn mật khẩu khỏi log: thiết kế logging và telemetry an toàn cho xác thực

## 1. Vì sao một dòng log có thể vô hiệu hóa password hashing?

Một hệ thống có thể lưu mật khẩu rất đúng: dùng **Argon2id** với salt ngẫu nhiên, work factor được benchmark, database có phân quyền chặt và xác minh qua TLS. Nhưng nếu middleware ghi nguyên request body:

```text
POST /login  {"email":"user@example.invalid","password":"DEMO-CANARY-NOT-REAL"}
```

thì **mật khẩu dạng rõ đã xuất hiện ngoài vòng bảo vệ của password KDF**. Kho log thường được sao chép tới hệ thống tìm kiếm, cảnh báo, APM, bộ nhớ đệm, bản sao lưu hoặc bên cung cấp dịch vụ quan sát. Người có quyền đọc log có thể không hề có quyền truy cập database credential, nhưng vẫn thấy bí mật mà database cố gắng bảo vệ.

**Chặn mật khẩu khỏi log** là thiết kế để mật khẩu và những secret xác thực **không được đưa vào sự kiện logging, tracing, metrics, crash reports hoặc hệ thống thu thập telemetry ngay từ đầu**. Nếu một bản sao bí mật đã vào log, xóa plaintext khỏi RAM sau khi verify **không thu hồi được** bản sao ấy.

Bài **“Chặn mật khẩu khỏi log”** nằm trong chương **Log và telemetry** của module **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING**. Module giúp lưu và xác minh mật khẩu an toàn trước dò đoán ngoại tuyến; phân biệt password hashing với mã hóa thông thường; so sánh Argon2id, bcrypt, scrypt, PBKDF2; sử dụng salt, điều chỉnh chi phí, nâng cấp hash và bảo vệ đăng nhập. Trong hệ thống ấy, logging phải cho phép quan sát lỗi KDF, brute force, MFA và migration **mà không biến hệ thống giám sát thành kho bí mật xác thực**.

### Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt **secret**, password hash record, metadata vận hành và dữ liệu định danh.
- Xác định các điểm có thể làm lộ mật khẩu trong browser, gateway, WAF, framework, ORM, trace, APM, job queue và CI.
- Áp dụng **không thu thập từ nguồn**, **allowlist sự kiện** và **redaction phòng thủ bổ sung** thay vì chỉ lọc từ khóa.
- Thiết kế log có cấu trúc và metric/tracing để điều tra xác thực mà không thu plaintext password, token, pepper hoặc OTP.
- Viết ví dụ Python logger theo schema cố định, không truyền DTO/request/exception tùy ý.
- Kiểm thử luồng thành công, sai mật khẩu, timeout, KDF lỗi, đổi mật khẩu, reset và MFA bằng **canary giả**.
- Xây dựng kế hoạch kiểm soát quyền, retention, phát hiện rò rỉ và ứng phó khi log đã chứa bí mật.

## 2. Trước tiên, xác định dữ liệu nào không được log

Trong một request xác thực có nhiều loại dữ liệu. Không nên dùng quy tắc “chỉ không log trường có tên `password`”, vì tên trường có thể thay đổi theo API, ngôn ngữ hay phiên bản.

| Dữ liệu | Ví dụ | Chính sách logging | Lý do |
| --- | --- | --- | --- |
| **Mật khẩu dạng rõ** | `password`, `current_password`, `new_password` | **Không log** ở bất kỳ tầng nào. | Có thể trực tiếp chiếm tài khoản hoặc tái sử dụng ở nơi khác. |
| **Mật khẩu xác nhận** | `confirm_password` | **Không log**. | Là một bản sao của bí mật mới, không phải metadata vô hại. |
| **Token xác thực** | Cookie session, access/refresh token, bearer token, API key. | **Không log toàn bộ giá trị**. | Có thể cho phép chiếm phiên mà không cần password. |
| **MFA/recovery secret** | TOTP seed, OTP, mã dự phòng, reset token, challenge secret. | **Không log**. | Có thể vượt MFA hoặc tiếp quản tài khoản. |
| **Pepper/khóa** | HMAC key, KMS plaintext key, private key. | **Không log**. | Là bí mật dùng chung, có phạm vi ảnh hưởng lớn. |
| **Password hash record** | PHC Argon2id, bcrypt MCF, PBKDF2/scrypt record. | **Không log nguyên record**. | Là dữ liệu verifier nhạy cảm, có thể phục vụ dò đoán ngoại tuyến. |
| **Salt riêng của record** | Random bytes/hex/base64 trong PHC. | Không cần che như password, nhưng **không log đầy đủ record/salt gắn người dùng** nếu không cần. | Salt không bí mật; vẫn có rủi ro liên kết dữ liệu và làm lộ credential record. |
| **Tên thuật toán/profile** | `argon2id-v19-m65536-t3-p1`, `bcrypt-legacy`. | Có thể log **mã profile từ allowlist** ở hệ thống nội bộ. | Hỗ trợ phân tích cost và migration mà không chứa digest. |
| **Kết quả xác minh** | `matched`, `rejected`, `verifier_error`. | Có thể log theo mã chuẩn hóa và quyền truy cập phù hợp. | Quan sát bảo mật; không để lộ trạng thái tài khoản ở API công khai. |
| **Thời gian KDF** | `duration_ms=87` (giá trị minh họa). | Có thể log/metric dưới giới hạn cardinality. | Giám sát hiệu năng; không cần password. |
| **Account ID, IP, user-agent** | Dữ liệu định danh/ngữ cảnh. | **Dữ liệu nhạy cảm theo quyền riêng tư**; chỉ thu theo mục đích cụ thể. | Có thể liên kết hành vi và nhận diện người dùng. |
| **Request/trace ID ngẫu nhiên** | ID do server sinh, không chứa bí mật. | Thường phù hợp cho correlation có thời hạn. | Giúp ghép sự kiện mà không truyền password. |

**Salt không phải pepper.** Salt được lưu cùng hash để verifier tái lập KDF; pepper là khóa bí mật ngoài database trong các thiết kế có dùng. Tuy vậy, việc salt không bí mật **không** có nghĩa có thể log toàn bộ PHC string hoặc row chứa thông tin người dùng.

### Không biến mật khẩu thành một “giá trị log an toàn” bằng SHA-256

```text
SAI:
  log("pw_sha256", SHA256(password))
  log("password_prefix", password[:3])
  log("masked", password[:2] + "****" + password[-2:])
```

Hash nhanh của password do người dùng chọn vẫn có thể là **verifier phụ để tấn công offline**. Một phần tiền tố/hậu tố có thể giảm không gian đoán; với mật khẩu ngắn, thậm chí vài ký tự là thông tin lớn. Dùng HMAC(password, key) chỉ để “được phép log” cũng tạo một kho nhận diện mật khẩu, phụ thuộc bảo vệ khóa và không phù hợp nguyên tắc tối thiểu hóa. **Không cần log bất kỳ hàm biến đổi nào của password để quan sát một lần verify.**

## 3. Bề mặt rò rỉ: không chỉ có dòng logger trong code

Một request có thể đi qua nhiều lớp trước khi vào Argon2id/PBKDF2:

```mermaid
flowchart TD
    A["Browser/Mobile: form và state"] --> B["CDN/WAF/API gateway"]
    B --> C["Load balancer / reverse proxy"]
    C --> D["Framework body parser, middleware"]
    D --> E["Login service: verifier/KDF, MFA"]
    E --> F["Database/secret manager"]
    D -. "Logs / trace / crash dump" .-> G["Observability pipeline"]
    B -. "Inspection / body capture" .-> G
    C -. "Access logs" .-> G
    E -. "Events / metrics / APM" .-> G
    A -. "RUM / session replay / JS analytics" .-> H["Third-party telemetry"]
    G --> I["Collector / queue / search / SIEM / backup"]
```

Mỗi điểm chấm trên sơ đồ là một nơi **cần kiểm soát việc thu thập**, không phải kết luận thành phần đó luôn ghi password. Trong thực tế, các nguồn log có cấu hình khác nhau và đôi khi chịu quản lý bởi các nhóm độc lập.

### Bản đồ nguồn rò rỉ

| Tầng | Ví dụ hành vi nguy hiểm | Kiểm tra cần thực hiện |
| --- | --- | --- |
| **Web/mobile UI** | Analytics thu form value, session replay ghi thao tác gõ, crash reporter chụp state. | Disable/mask field nhạy cảm **trước capture**, kiểm soát SDK và script bên thứ ba. |
| **URL/routing** | Mật khẩu/reset token nằm trong query/path, bị đưa vào history, referrer, proxy access log. | Không đặt password trong URL; thiết kế recovery token và chính sách không ghi URL chứa token. |
| **Edge/WAF/CDN** | Debug request sampling hoặc WAF event chứa body/Authorization header. | Kiểm tra policy body sampling, header capture, tài khoản người dùng có quyền xem sự kiện. |
| **Reverse proxy** | Access log tùy chỉnh ghi `request_body`, query string hoặc header. | Chỉ log method, route đã chuẩn hóa, status, duration và request ID. |
| **Framework/middleware** | `logger.debug(request.json)`, auto-log DTO, validation error chứa input. | Chặn ghi body và dữ liệu field nhạy cảm từ điểm chung. |
| **Application/KDF** | Log password khi Argon2id mismatch hoặc log cả hash record lúc nâng cost. | Event schema allowlist; không in plaintext hoặc PHC/MCF. |
| **ORM/DB driver** | SQL bind parameters bị log trong debug mode, row credential được dump. | Tắt parameter logging với auth/credential và bảo vệ SQL diagnostics. |
| **APM/distributed tracing** | Span attributes chứa request body, headers, exception locals, ORM values. | Allowlist span attributes, cấu hình collector/agent và sampling phù hợp. |
| **Exception/crash** | `repr(request)`, stack locals, heap/core dump ghi ra artifact. | Sanitized errors, vô hiệu/hạn chế dump theo threat model, phân quyền retention. |
| **Queue/retry/dead-letter** | Job payload password rõ được ghi lại khi xử lý thất bại. | Không đưa password vào queue; thiết kế workflow không giữ plaintext lâu. |
| **CI/deploy/support** | Test secret thật in console, shell tracing hoặc ticket có ảnh body. | Test với secret giả, che stdout/stderr, review quyền xem artifact. |

**Log an toàn ở ứng dụng không bảo đảm toàn bộ hệ thống an toàn.** Ví dụ, service có thể chỉ log `auth_error`, nhưng gateway đã gửi bản chụp body sang hệ thống quan sát bên ngoài. Mọi điểm kết thúc TLS và mọi nơi xử lý request payload đều nằm trong phạm vi đánh giá.

## 4. Thứ tự phòng thủ: chặn ngay từ nguồn rồi mới lọc dự phòng

Thực hành an toàn hơn một bộ regex “thay password bằng ***” gồm bốn lớp:

1. **Không thu thập:** không đưa form values, request bodies, raw headers, password hash records hoặc exception locals vào logger/tracer ngay từ đầu.
2. **Allowlist trường sự kiện:** chỉ xây event từ các trường được phê duyệt, với kiểu/giá trị được kiểm tra, thay vì chuyển một object tùy ý vào sink.
3. **Lọc dự phòng ở collector/sink:** xử lý dữ liệu nhạy cảm vô tình vượt lớp đầu, có test và metric để cảnh báo; không coi đây là tuyến bảo vệ chính.
4. **Giới hạn hậu quả:** mã hóa, phân quyền, retention tối thiểu, kiểm toán truy cập, xóa dữ liệu theo quy trình, bảo vệ bản sao và nhà cung cấp.

```text
Password nằm trong request body
      |
      +--> Handler CHỈ dùng cho verify hoặc tạo KDF
      |       |
      |       +--> event builder chọn các trường KHÔNG chứa secret
      |               |
      |               +--> audit logger / metrics / traces
      |
      +--> KHÔNG đi vào request-body logger / APM capture / raw queue
```

### Vì sao redaction bằng blacklist thường thất bại?

Một bộ lọc chỉ tìm `password` có thể bỏ sót `pwd`, `currentPassword`, `credentials.secret`, `passwordConfirmation`, `variables.input.passphrase`, key dạng URL-encoded, multipart, chuỗi trong exception hoặc giá trị đã bị chuyển sang base64. Trường nhạy cảm cũng có thể nằm trong:

- Nested JSON và arrays.
- GraphQL variables, RPC/protobuf hoặc một object tùy ý.
- Header `Authorization`, `Cookie`, `Set-Cookie`.
- Query parameters và redirect URL chứa recovery token.
- Exception message hoặc chuỗi định dạng do thư viện sinh.
- Payload của third-party SDK không chịu cùng serializer.

**Không thể chứng minh blacklist đầy đủ** nếu bất kỳ đối tượng nào cũng được phép đi vào logger. Vì vậy **allowlist trường được xác định trước** và **không capture dữ liệu nguồn** là điểm xuất phát; redaction chỉ là lớp hỗ trợ.

## 5. Thiết kế event xác thực có cấu trúc, an toàn để quan sát

Một event đăng nhập cần trả lời được: *thao tác gì, diễn ra lúc nào, ở phiên bản nào, kết quả thuộc nhóm gì, mất bao lâu, có chạm giới hạn hay lỗi hạ tầng không?* Nó **không cần** password hay toàn bộ credential row.

### Event schema minh họa

```json
{
  "event": "auth.password_verify",
  "outcome": "rejected",
  "reason": "credential_mismatch",
  "request_id": "81b9f01e7cd84dd7bd1e47dd2863d3ae",
  "profile": "argon2id_current",
  "duration_ms": 94,
  "environment": "production"
}
```

Đây là **sự kiện giả lập**, với `duration_ms` minh họa, không phải số đo benchmark. Nó không có password, email, OTP, hash record, salt hay IP. `reason` nên là **mã nội bộ từ tập giá trị cố định**; không đưa reason chi tiết trực tiếp cho người dùng nếu có thể gây account enumeration.

| Field | Kiểu/ràng buộc | Lợi ích | Cảnh báo |
| --- | --- | --- | --- |
| `event` | Enum từ service. | Nhận diện login, change, reset, MFA. | Không lấy tên event từ request. |
| `outcome` | `matched/rejected/error/throttled`. | Phân loại kết quả. | Không đồng nhất `error` với password sai. |
| `reason` | Enum được review. | Điều tra lỗi theo nhóm. | Không đưa exception string hoặc username vào reason. |
| `request_id` | Opaque random ID của server. | Ghép sự kiện trên nhiều service. | Không dùng ID là password/token/session; không tin chuỗi client bất kỳ. |
| `profile` | Mã KDF profile từ allowlist. | Theo dõi Argon2id/bcrypt/scrypt/PBKDF2 và migration. | Không dùng full PHC string hoặc tham số tùy ý chưa validate. |
| `duration_ms` | Số đo giới hạn, không âm. | Theo dõi hiệu năng KDF. | Không đưa password vào label. |
| `environment` | Enum `production/staging`. | Phân biệt deployment. | Không dump toàn bộ environment. |

Một số hệ thống cần **security audit** theo account. Khi đó, cân nhắc tách **kho audit có phân quyền và retention chặt** khỏi metrics/log kỹ thuật. Một account reference định danh giả bằng HMAC có thể giảm lộ trực tiếp email, nhưng **vẫn có thể liên kết hoạt động** và không nên xem là ẩn danh hoàn toàn.

### Phản hồi API khác log nội bộ

```text
Log nội bộ có kiểm soát:
    outcome=rejected reason=credential_mismatch

Response gửi client:
    "Thông tin đăng nhập không hợp lệ"
```

Nếu account không tồn tại và password sai có thông báo hoặc thời gian phản hồi khác nhau đáng kể, có thể bị dò tồn tại tài khoản. Cần đánh giá anti-enumeration mà không tạo dummy KDF không giới hạn gây DoS.

## 6. Ví dụ Python: logger chỉ nhận trường đã cho phép

Ví dụ sau dùng **standard library**, cố tình không nhận `request`, `password`, `credential` hay arbitrary `extra` object làm tham số logging. Nó ghi **một JSON event đã được giới hạn kiểu và giá trị**.

```python
import json
import logging
import re
import time
import uuid


EVENTS = frozenset({
    "auth.password_verify",
    "auth.password_rehash",
    "auth.mfa_verify",
    "auth.password_reset",
})
OUTCOMES = frozenset({"matched", "rejected", "error", "throttled"})
REASONS = frozenset({
    "none",
    "credential_mismatch",
    "rate_limit",
    "unsupported_record",
    "verifier_unavailable",
    "mfa_incomplete",
    "rehash_conflict",
})
PROFILES = frozenset({
    "argon2id_current",
    "argon2id_legacy",
    "bcrypt_legacy",
    "scrypt_legacy",
    "pbkdf2_legacy",
    "not_applicable",
})
REQUEST_ID = re.compile(r"[0-9a-f]{32}\Z")


def new_request_id() -> str:
    return uuid.uuid4().hex  # Opaque server-generated ID.


def record_auth_event(
    logger: logging.Logger,
    *,
    event: str,
    outcome: str,
    reason: str,
    profile: str,
    duration_ms: int,
    request_id: str,
) -> None:
    if event not in EVENTS:
        raise ValueError("invalid_event")
    if outcome not in OUTCOMES or reason not in REASONS:
        raise ValueError("invalid_auth_result")
    if profile not in PROFILES:
        raise ValueError("invalid_profile")
    if type(duration_ms) is not int or not 0 <= duration_ms <= 600_000:
        raise ValueError("invalid_duration")
    if type(request_id) is not str or REQUEST_ID.fullmatch(request_id) is None:
        raise ValueError("invalid_request_id")

    safe_event = {
        "event": event,
        "outcome": outcome,
        "reason": reason,
        "profile": profile,
        "duration_ms": duration_ms,
        "request_id": request_id,
    }
    logger.info(json.dumps(safe_event, separators=(",", ":")))


def observe_password_stage(logger, verifier, candidate_password):
    # verifier được giả định trả bool trong ví dụ, không phải API
    # hoàn chỉnh của argon2-cffi (mismatch có thể raise exception).
    request_id = new_request_id()
    started = time.monotonic()
    outcome = "error"
    reason = "verifier_unavailable"
    try:
        matched = bool(verifier.verify(candidate_password))
        outcome = "matched" if matched else "rejected"
        reason = "none" if matched else "credential_mismatch"
        return matched
    finally:
        elapsed_ms = max(0, int((time.monotonic() - started) * 1000))
        record_auth_event(
            logger,
            event="auth.password_verify",
            outcome=outcome,
            reason=reason,
            profile="argon2id_current",
            duration_ms=min(elapsed_ms, 600_000),
            request_id=request_id,
        )
```

### Hợp đồng bảo mật của ví dụ

- Logger **chỉ** nhận các trường đã định nghĩa, không có tham số `password` hoặc `raw_request` được chuyển vào `record_auth_event`.
- Mã `profile` và `reason` phải do service chọn từ tập giá trị tin cậy, không lấy nguyên giá trị lỗi do client hoặc database record không hợp lệ.
- `request_id` do server sinh và được validate, không mặc định đưa trực tiếp giá trị từ một header client vào log.
- Hàm ví dụ không log object exception hoặc chuỗi `str(exc)`; tuy nhiên, **middleware phía trên vẫn có thể ghi exception và request body** nếu không được cấu hình an toàn.
- `observe_password_stage` là minh họa vòng đời logging; ứng dụng thực phải có rate limit trước KDF, tra cứu/validate hash record, chuyển lỗi verify thành loại chuẩn, bảo vệ MFA, session, dữ liệu người dùng và giới hạn secret trong bộ nhớ.
- Kết quả `matched` ở **password stage không có nghĩa hoàn thành đăng nhập** nếu còn MFA.
- Nếu bắt buộc **audit phải ghi thành công trước khi cho phép hành động đặc quyền**, cần một chính sách giao dịch/outbox riêng; code ví dụ không bảo đảm durability của log.
- Không nên ghi mỗi attempt vào hệ thống analytics công khai. Tách kho log vận hành và security audit có phân quyền, retention khác nhau.

### Ví dụ nguy hiểm đặt cạnh mã an toàn

```python
# KHÔNG LÀM:
logger.info("login input=%s", request.json)
logger.exception("verify failed for password=%r", candidate_password)
logger.debug("credential_record=%s", stored_phc_hash)
logger.info("bad password sha256=%s", hashlib.sha256(
    candidate_password.encode("utf-8")
).hexdigest())

# NÊN LÀM:
record_auth_event(
    logger,
    event="auth.password_verify",
    outcome="rejected",
    reason="credential_mismatch",
    profile="argon2id_current",
    duration_ms=42,  # Chỉ là số minh họa.
    request_id=new_request_id(),
)
```

Những dòng trong nhánh `KHÔNG LÀM` chỉ để nhận diện **anti-pattern**. Không triển khai, không chạy với dữ liệu thật và không sử dụng để “debug tạm” trong production.

## 7. Đừng để exception path trở thành đường vòng rò rỉ

Nhiều chương trình không log password ở nhánh thành công, nhưng lại làm lộ dữ liệu khi:

- Hash record bị hỏng và thư viện ném exception.
- KDF trả timeout hoặc hết RAM.
- ORM mất kết nối và framework in `locals()`/SQL parameters.
- JSON validation lỗi và exception chứa toàn bộ request body.
- Có `logger.exception("handler failed: %s", request)` trong một middleware tổng.
- Mã kiểm thử hoặc cờ debug bật ghi body/header khi gặp HTTP 500.

### Phân loại lỗi có cấu trúc

| Lỗi nội bộ | Mã event được phép | Nội dung không được gắn vào event |
| --- | --- | --- |
| Password không khớp | `credential_mismatch` | Password, hash ứng viên, hash đã lưu. |
| KDF record không nhận diện | `unsupported_record` | Raw PHC/MCF và mọi trường chứa digest. |
| KDF thiếu CPU/RAM hoặc backend lỗi | `verifier_unavailable` | Dump request, stack locals chứa password. |
| Rate limit chặn | `rate_limit` | Raw token, account credential, toàn IP ở metrics labels. |
| MFA chưa hoàn thành | `mfa_incomplete` | OTP/seed/challenge secret. |
| Rehash CAS conflict | `rehash_conflict` | Old hash, new hash, plaintext, full DB row. |

**Đừng bắt mọi exception rồi coi như password sai**: lỗi hạ tầng cần quan sát riêng để phát hiện outage, đồng thời không được cấp quyền khi verification thất bại. API công khai vẫn nên trả thông báo phù hợp không lộ cấu trúc nội bộ.

### Debug có cần “bật log toàn bộ” không?

Không. Khi điều tra một record không verify, sử dụng:

- Mã scheme/profile hợp lệ và trạng thái parser.
- Thời gian/KDF resource consumption ở mức tổng hợp.
- Số lần verify thất bại và code lỗi thư viện đã chuẩn hóa.
- Request ID để liên kết trace.
- Test vector giả mô phỏng cùng định dạng/cost.

**Không lấy plaintext password, pepper hoặc hash thật từ production rồi chép vào ticket, chat hoặc log** chỉ để tái hiện lỗi. Nếu phải điều tra nội dung nhạy cảm trong trường hợp đặc biệt, cần quy trình truy cập/kiểm toán/giữ bí mật riêng, không phải một cờ bật debug đại trà.

## 8. Bảo vệ URL, header, cookie và HTTP body

### URL và query string

Mật khẩu **không nên đi trong URL**. URL có thể xuất hiện trong browser history, referrer, reverse proxy, WAF, telemetry, analytics và nhiều hệ thống trung gian. Với reset password dùng token trong link, phải thiết kế cách giảm nguy cơ token rò qua URL logs, referrer và third-party resources; **không đưa full URL có token vào sự kiện**.

Nếu hệ thống cần biết route để làm metric, dùng **route template** thay vì URL thô:

```text
Không nên:
  request_url=/reset?token=<sensitive-token>
  request_url=/accounts/someone@example.invalid/password

Nên:
  http.route=/reset
  http.route=/accounts/{account_id}/password
```

### Header

Các header thường phải bị loại khỏi telemetry hoặc chỉ thu allowlist được phê duyệt: `Authorization`, `Cookie`, `Set-Cookie`, `Proxy-Authorization`, API key headers và các custom credential headers. Không ghi toàn bộ `request.headers` chỉ vì HTTP body đã được bảo vệ.

### Body

Các endpoint cần chặn capture theo nghĩa rộng:

- `/login`, `/register`, `/change-password`, `/reset-password`.
- MFA verify/enrollment, backup codes và recovery factor.
- OAuth/token exchange, session refresh hoặc endpoint nhận client secrets.
- Admin provisioning và account invitation có bí mật.

Không chỉ chặn `POST /login`; cùng endpoint có thể tồn tại ở API version, GraphQL mutation, RPC call, mobile SDK và chức năng hỗ trợ cũ. Nếu một endpoint trả mật khẩu tạm thời hoặc recovery code, **response body cũng là bí mật**.

### Framework và proxy

Đường tiếp cận ổn định là **cấu hình schema hoặc route-level allowlist**, không phải một danh sách URL bị chặn thủ công dễ thiếu sót. Ở một số proxy, có thể log mã HTTP, thời gian xử lý, trace ID và route template mà không log body hay sensitive headers. WAF có thể cần **inspect request để phát hiện tấn công**, nhưng khả năng inspect **không đồng nghĩa** phải lưu bản sao payload vào log.

## 9. OpenTelemetry, APM và distributed traces

**Trace** giúp nối các span từ edge → auth service → DB → KMS. Trong triển khai kém an toàn, trace có thể trở thành luồng di chuyển mật khẩu rõ giữa nhiều tổ chức.

### Trường span được phép và không được phép

| Nguồn | Span attributes nên có | Tránh |
| --- | --- | --- |
| HTTP server span | HTTP method, **route template**, status, duration, request ID. | Full request/response body, raw full URL chứa token, auth headers. |
| KDF span | Algorithm/profile allowlisted, duration, success/error class, resource budget. | Plaintext password, full PHC/MCF string, pepper, input bytes. |
| DB span | Operation class, duration, DB error code đã chuẩn hóa. | SQL bind values, password hash row, raw query chứa secret. |
| KMS span | Operation type, key version **định danh không bí mật** khi cần, latency. | Plaintext key material, full secrets response. |
| MFA span | Factor type, outcome, latency, throttled/replay state. | OTP, seed, authenticator secret, recovery token. |

### Sampling không phải biện pháp chống rò rỉ

Nếu thu payload bí mật trước rồi **chỉ giữ 1% trace**, vẫn có thể lưu password của một tỷ lệ người dùng. Tail sampling ở collector thường diễn ra **sau khi dữ liệu đã được tạo**, nên secret có thể đã đi qua agent, bộ đệm hoặc mạng. Hãy loại dữ liệu nhạy cảm tại **instrumentation source**, rồi áp filtering tại collector như lớp dự phòng.

### Collector là một trust boundary

Khi dùng collector/agent và nhà cung cấp SaaS:

1. Xác định nơi dữ liệu được tạo, truyền, lưu, nhân bản và xóa.
2. Chỉ cấp các trường đã cho phép; cấm raw bodies/headers.
3. Bảo vệ đường truyền và quyền service-to-service.
4. Kiểm tra processors/transform/redaction theo **cấu hình thật và thứ tự pipeline**.
5. Đánh giá quyền của vendor, tài khoản SRE, alerting, search, export và backup.
6. Kiểm thử lỗi exception và “debug capture” vì đây là lúc nhiều sản phẩm thu thêm dữ liệu.

Một log có nhãn `masked=true` không chứng minh tất cả sink đều được che. Một lỗi ở ingestion, queue, dead-letter hoặc exporter có thể lưu bản **trước redaction**.

## 10. Metrics để bảo vệ KDF và login mà không cần bí mật

Metric thường là dữ liệu tổng hợp, nhưng có thể làm lộ account nếu gắn định danh người dùng vào label có cardinality lớn.

| Metric | Nhãn được cân nhắc | Không dùng làm nhãn |
| --- | --- | --- |
| `auth_password_verify_total` | `outcome`, `profile`, `region` từ allowlist. | Username, email, hash record, password. |
| `auth_password_verify_duration_seconds` | `profile`, `outcome` theo nhóm rộng. | Password length chính xác gắn user, request ID làm label. |
| `auth_rehash_total` | Old/new **profile ID**, CAS outcome. | Old/new PHC string, salt, account email. |
| `auth_kdf_jobs_inflight` | Instance class, profile ID. | Candidate password hoặc full session ID. |
| `auth_kdf_memory_bytes` | KDF class, deployment version. | Heap dump hoặc raw input bytes. |
| `auth_login_throttled_total` | Limiter scope type, policy version. | Full Redis key chứa định danh, raw IP trong mọi time series. |
| `auth_mfa_outcome_total` | Factor type, outcome nhóm rộng. | OTP, TOTP seed, challenge/recovery token. |
| `auth_password_reset_total` | Outcome, approved channel. | Reset URL/token, email đầy đủ. |

### Quan sát offline/online security khác nhau

- **Password KDF** với Argon2id/bcrypt/scrypt/PBKDF2 làm chậm việc thử đoán **ngoại tuyến** nếu hash database bị lộ. Metric cần đo cost profile và tải tài nguyên mà không lưu verifier.
- **Rate limit/throttling** giảm online guessing/credential stuffing; metric cần đo giới hạn và lỗi nhưng không thu ứng viên password.
- **MFA** bổ sung bằng chứng xác thực; metric cần xác định các lỗi và anti-replay mà không thu OTP/seed.

Không dùng metric KDF latency thấp làm lý do thay sang SHA-256 nhanh; phải giữ profile được bảo mật phê duyệt và kiểm soát ngân sách CPU/RAM.

## 11. Log injection, nội dung do client kiểm soát và định danh

Ngay cả khi không chứa password, dữ liệu như `username`, `user-agent`, tên thiết bị hoặc HTTP header có thể chứa xuống dòng, dấu phân cách và chuỗi được crafted nhằm **giả tạo dòng log** hoặc làm hỏng pipeline.

```text
SAI: logger.warning("Login failed for " + request.username)

Nguy cơ:
  username có ký tự newline/chuỗi giống một event hợp lệ
  -> log collector hiểu nhầm hoặc hiển thị không an toàn
```

Nên:

- Không đưa dữ liệu tự do do client kiểm soát vào log thông thường nếu không thật cần thiết.
- Dùng **structured event serializer** và schema có kiểm tra kiểu/độ dài/charset.
- Giới hạn độ dài trường, mã hóa ký tự điều khiển theo định dạng output.
- Với điều tra tài khoản cần thiết, lưu định danh trong **security audit store riêng** với quyền truy cập và retention phù hợp.
- Không nhúng user input vào **tên metric**, `reason`, `profile` hoặc `span.name`: đó là cả nguy cơ injection lẫn cardinality explosion.

Nếu dùng HMAC để tạo mã đối tượng cho correlation, chỉ HMAC **account ID** trong phạm vi được phê duyệt, không HMAC password rồi đưa vào log. HMAC-based pseudonymization vẫn cần quản lý key và rủi ro liên kết theo thời gian.

## 12. Password hashing, migration và đặc thù log bảo mật

### Với Argon2id, bcrypt, scrypt và PBKDF2

Một record lưu hash thường mang **metadata KDF + salt + digest**. Để điều tra vấn đề tương thích, chỉ log **scheme/profile** sau khi đã validate; không in toàn bộ PHC/MCF hoặc DB row.

Ví dụ:

```text
Nên:
  event=auth.password_verify
  outcome=error
  reason=unsupported_record
  profile=not_applicable

Không nên:
  event=auth.password_verify
  input_password=...
  stored_hash=$argon2id$...
  derived_key_hex=...
```

Khi parser record lỗi, tránh `logger.exception(... raw_record ...)`. Ghi mã `unsupported_record` và định danh request an toàn để điều tra. Nếu record bị sửa thành cost cực lớn, validator phải chặn **trước KDF** và log **loại lỗi**, không log record.

### Với rehash khi đăng nhập

Một login có thể verify hash cũ rồi **hash lại mật khẩu gốc vừa được xác minh** bằng profile hiện hành và salt mới. Các event hữu ích:

- `auth.password_verify`: outcome và old profile ID.
- `auth.password_rehash`: old/new profile IDs và trạng thái `attempted/committed/conflict/error`.
- `auth.mfa_verify`: trạng thái factor, hoàn tất hay không.

Không ghi **password gốc, old/new PHC string, salt ngẫu nhiên, pepper hoặc transaction payload**. Khi CAS rehash conflict với password reset, chỉ log `rehash_conflict` theo schema. **Không coi rehash commit là login thành công** nếu MFA hoặc kiểm tra trạng thái tài khoản chưa hoàn tất.

### Với pepper và secret manager

Khi KMS/secret manager lỗi, log `key_unavailable` hoặc nhóm lỗi được phê duyệt, thời gian và service version. Không log secret response, pepper value, plaintext key, URI chứa secret hoặc environment dump. **Không tắt pepper và xác minh bằng đường yếu hơn chỉ vì muốn giảm lỗi**.

## 13. Kiểm thử canary: chứng minh nhiều sink không thu bí mật

Đừng dùng mật khẩu thật để thử chức năng bảo vệ log. Tạo một **canary giả có độ đặc trưng cao** trong môi trường kiểm thử được kiểm soát, ví dụ:

```text
FAKE-SECRET-LOG-CANARY-TEST-0001
```

Đây không phải mật khẩu nên sử dụng cho tài khoản thật và không nên gắn với người dùng thật. Hãy đưa nó qua tất cả flow có thể tiếp nhận bí mật, sau đó kiểm tra các **sink được phép**: log ứng dụng, proxy, CDN/WAF, APM, trace collector, metrics, database debug logs, CI output, error tracker và các export thường dùng.

### Ma trận kiểm thử bắt buộc

| Kịch bản | Những gì phải kiểm tra |
| --- | --- |
| Login đúng mật khẩu giả trong môi trường test | Không có canary ở client analytics, proxy, logger, APM, trace. |
| Login sai mật khẩu | `credential_mismatch` được log nhưng không có candidate. |
| Tài khoản không tồn tại | Không log credential/body; public response không lộ account enumeration. |
| Argon2id/bcrypt/scrypt/PBKDF2 verifier lỗi | Không ghi exception locals hoặc input; chỉ mã lỗi nội bộ. |
| Hash record hỏng/không hỗ trợ | Không ghi PHC/MCF đầy đủ hoặc SQL row. |
| KDF timeout/OOM/resource limiter từ chối | Không có dump request trong error tracker, limiter logs. |
| Đăng ký/đổi mật khẩu | Không có `new_password`, `confirm_password`, `old_password` trong mọi sink. |
| Reset/recovery qua link | Không ghi full reset URL/token, query string hoặc response secret. |
| MFA TOTP sai/đúng | Không xuất OTP, seed, backup code hoặc challenge secret. |
| Password hash rehash/CAS conflict | Chỉ có old/new profile ID, không có hash record/secret. |
| API validation lỗi kiểu/độ dài | Không echo input vào validation message hoặc exception string. |
| HTTP 4xx/5xx, retry và circuit breaker | Không tự bật body capture khi có lỗi. |
| Client có session replay/RUM bật | Form input/mutation payload bị chặn/mask trước capture. |
| Redis/job queue/dead-letter retry | Không lưu password plaintext trong serialized event. |
| Debug flags hoặc profiler ở staging | Cấu hình không thu secrets và không bật ngoài kiểm soát. |
| Audit export/backup/log archive | Không có bản gốc trước khi redaction. |
| Unicode, URL-encoded và nested JSON | Không bỏ sót một field chỉ vì định dạng khác. |

### Kiểm thử unit cho event builder

```python
import io
import logging
import json
import pytest


def test_auth_event_has_only_approved_fields():
    stream = io.StringIO()
    logger = logging.getLogger("test_safe_auth_event")
    logger.handlers.clear()
    logger.setLevel(logging.INFO)
    logger.propagate = False
    logger.addHandler(logging.StreamHandler(stream))

    record_auth_event(
        logger,
        event="auth.password_verify",
        outcome="rejected",
        reason="credential_mismatch",
        profile="argon2id_current",
        duration_ms=12,
        request_id=new_request_id(),
    )
    event = json.loads(stream.getvalue())
    assert set(event) == {
        "event", "outcome", "reason",
        "profile", "duration_ms", "request_id"
    }
    assert "password" not in event


def test_rejects_untrusted_reason():
    logger = logging.getLogger("test_safe_auth_event")
    with pytest.raises(ValueError):
        record_auth_event(
            logger,
            event="auth.password_verify",
            outcome="error",
            reason="attacker-controlled raw exception",
            profile="argon2id_current",
            duration_ms=1,
            request_id=new_request_id(),
        )
```

Các test này **chỉ xác minh sự kiện do `record_auth_event` tạo**. Chúng không chứng minh proxy, framework, APM hay vendor đã ngừng ghi dữ liệu nhạy cảm. Muốn kết luận phù hợp production cần **integration/canary test với nhiều điểm thu thập và kiểm tra cấu hình thực tế**.

### Kiểm thử fail-closed của telemetry

Nếu collector lỗi, đăng nhập không được **fail-open** về xác thực. Ngược lại, **telemetry không khả dụng** thông thường không nhất thiết phải làm người dùng không thể đăng nhập; quyết định này phụ thuộc mức bảo đảm **security audit** của dịch vụ.

- **Operational metrics/traces:** có thể giảm quan sát theo chính sách, nhưng vẫn không tạo session nếu password/MFA chưa xác thực.
- **Audit bắt buộc cho hành động đặc quyền:** cần thiết kế buffer/outbox và chính sách khi không thể ghi audit; không bỏ qua nghĩa vụ audit một cách im lặng.
- **Collector retry/dead-letter:** không ghi raw secret hoặc full request vào hàng đợi trong lúc xử lý lỗi.

## 14. Giám sát và cảnh báo hành vi rò bí mật

Không nên đặt quy trình “quét log để tìm password của người dùng” thành kiểm soát chính: muốn biết password nào cần tìm sẽ phải **sở hữu hoặc tái tạo bí mật**, làm vấn đề tệ hơn.

Các tín hiệu tốt hơn:

- Kiểm thử định kỳ với **canary giả và test account** được quản lý.
- Kiểm tra cấu hình không cho phép `request_body` capture ở tuyến xác thực.
- Phát hiện rollout bật debug/exception locals/trace request payload trái policy.
- Inventory SDK telemetry và processors, đảm bảo yêu cầu bảo vệ secret xuyên qua exporter.
- Kiểm tra thay đổi route/API schema để cập nhật **allowlist**, thay vì chỉ tăng blacklist.
- Theo dõi audit về người đọc, export, chia sẻ log hoặc thay đổi retention.
- Cảnh báo khi lưu lượng body capture hoặc kích thước sự kiện xác thực tăng bất thường.

Một scanner có thể phát hiện **mẫu thông dụng** như `Authorization: Bearer`, `password=` hoặc PHC prefix, nhưng không chứng minh mọi secret đã được loại bỏ. Phải xử lý false positive, false negative và bảo vệ chính kết quả scanner.

## 15. Nếu password đã xuất hiện trong log: ứng phó như sự cố

Khi phát hiện sự kiện chứa plaintext password hoặc token, không chỉ sửa dòng logger rồi kết luận đã xử lý.

### Các bước ứng phó

1. **Ngăn rò rỉ tiếp diễn:** vô hiệu hóa body capture/debug path, triển khai cấu hình đã được kiểm thử và kiểm tra những thành phần liên quan.
2. **Giới hạn phạm vi truy cập:** thu hẹp quyền đọc/export kho log, collector, file dump, backup; bảo vệ bằng chứng theo quy trình điều tra.
3. **Xác định dữ liệu bị ảnh hưởng:** loại secret, thời điểm, số bản sao, môi trường, endpoint, nhà cung cấp và nhóm người có khả năng truy cập. Không tạo thêm bản sao raw log không cần thiết để điều tra.
4. **Đánh giá tác động:** plaintext password, OTP còn hiệu lực, reset token, session token, pepper hoặc private key có mức ảnh hưởng và cách thu hồi khác nhau.
5. **Thu hồi/khắc phục phù hợp:** token/session có thể cần revoke/rotate; mật khẩu người dùng có thể cần reset có kiểm soát, MFA và cảnh báo; pepper/key leak cần quy trình khóa riêng. Không áp một thao tác “đổi khóa” cho tất cả loại dữ liệu.
6. **Dọn các bản sao và retention:** phối hợp chính sách xóa, backup, export, vendor và yêu cầu giữ bằng chứng/tuân thủ. Không hứa có thể xóa sạch mọi bản đã từng được truy cập.
7. **Phòng tái diễn:** cập nhật schema allowlist, kiểm thử canary, quyền thay config, review middleware/APM và release gate.
8. **Ghi lại quyết định và thông báo:** theo quy trình security incident, pháp lý/quyền riêng tư và nghĩa vụ thông báo áp dụng cho tổ chức.

### Vì sao mã hóa log không đủ?

Mã hóa at rest và TLS bảo vệ log trong lưu trữ/di chuyển, nhưng người đọc có quyền hợp lệ vào SIEM/APM vẫn có thể xem plaintext đã thu. Khi log được sao chép sang nhiều sink hoặc tải xuống máy cá nhân, phạm vi tiếp cận tăng lên. **Giải pháp ưu tiên là không để secret đi vào log**, rồi mới thêm mã hóa và phân quyền.

## 16. Quản lý quyền, retention và ranh giới các đội

| Chủ thể/hệ thống | Quyền cần giới hạn | Lý do |
| --- | --- | --- |
| Developer | Chỉ metadata cần debug; hạn export raw event. | Giảm tiếp xúc với credential và dữ liệu định danh. |
| SRE/Operations | Quan sát tài nguyên, KDF latency, rollout và lỗi hạ tầng. | Không cần plaintext password/OTP/hash record. |
| Security analyst | Truy cập audit có phân quyền, điều tra các tín hiệu bất thường. | Có thể cần correlation chi tiết nhưng phải có kiểm toán. |
| Customer support | Trạng thái yêu cầu và quy trình recovery, không được xem mật khẩu. | Tránh hỗ trợ viên trở thành đường lộ bí mật. |
| External APM/vendor | Trường kỹ thuật tối thiểu, hợp đồng retention/region/access rõ. | Kiểm soát chuyển dữ liệu sang bên thứ ba. |
| CI/CD pipeline | Log build/test và metadata deploy, không được in production secrets. | Bảo vệ credentials trong artifacts và job console. |

Một policy có thể đặt **retention khác nhau** cho metric tổng hợp, log vận hành và security audit. Thời hạn cụ thể phải dựa vào mục đích, nguy cơ, yêu cầu pháp lý và tiêu chuẩn tổ chức; không có một con số mặc định phù hợp cho mọi hệ thống.

### Đừng bỏ toàn bộ log vì sợ lộ secret

Không logging gì khiến khó phát hiện brute force, credential stuffing, KDF quá tải, migration thất bại, MFA abuse và sự cố KMS. Mục tiêu là **ghi đúng dữ liệu cần thiết**:

- Event type và kết quả chuẩn hóa.
- Profile KDF từ allowlist và thời gian xác minh.
- Rate limiter/MFA/recovery state ở mức an toàn.
- Correlation ID do server tạo và policy version.
- Metric tổng hợp ít cardinality.
- Audit thông tin định danh có kiểm soát khi có mục đích chính đáng.

Đó là sự khác biệt giữa **observability có ý thức bảo mật** với việc thu toàn bộ request “để về sau tiện tra cứu”.

## 17. Các lỗi thường gặp

| Sai lầm | Tác động | Cách làm đúng |
| --- | --- | --- |
| Log request body nguyên vẹn ở auth middleware. | Thu plaintext password và recovery token. | Chặn body capture tại nguồn, event allowlist. |
| Chỉ redact key `password` ở collector. | Bỏ sót nested DTO, alias, header, exception, URL, binary. | Không gửi payload gốc tới telemetry, scrub dự phòng. |
| Dùng `SHA256(password)` trong log. | Tạo verifier nhanh cho dò đoán ngoại tuyến. | Chỉ log outcome, KDF profile và latency. |
| Log 4 ký tự đầu/cuối của password. | Tiết lộ một phần bí mật, giảm không gian đoán. | Không log bất kỳ phần nào. |
| In PHC/MCF hash record để biết thuật toán. | Mở rộng nơi lưu credential verifier. | Chỉ log scheme/profile ID đã validate. |
| Cho rằng salt công khai nên log toàn bộ record. | Salt không bí mật nhưng digest vẫn nhạy cảm. | Chỉ thu metadata tối thiểu. |
| Tắt logger ứng dụng nhưng để APM capture form fields. | Secret đi qua một sink khác. | Kiểm thử end-to-end mọi tầng thu thập. |
| Ghi toàn bộ `exception` hoặc `locals()` khi KDF lỗi. | Có thể chứa password và secret manager output. | Log mã lỗi và trace ID; hạn locals/body capture. |
| Đưa `Authorization`/cookie vào distributed trace. | Token phiên bị lộ qua collector/vendor. | Allowlist headers/attributes, loại credentials. |
| Log full URL reset với query token. | Recovery token lưu trong access logs/analytics. | Route template, bỏ token và giảm referrer leakage. |
| Chỉ kiểm tra flow login thành công. | Nhánh sai password, timeout, 500 thường lộ hơn. | Canary test mọi nhánh, kể cả edge/collector. |
| Dùng `user_id`/email làm mọi metric label. | Cardinality cao và rủi ro liên kết người dùng. | Dùng nhãn tổng hợp; audit riêng có phân quyền. |
| Gửi payload auth vào dead-letter queue khi telemetry lỗi. | Secret tiếp tục được nhân bản trong queue. | Chỉ queue sanitized event; kiểm soát retry/retention. |
| Bật debug body logging trong production rồi quên tắt. | Rủi ro kéo dài không theo dõi. | Cấu hình production fail-safe, review và cảnh báo drift. |
| Cho rằng TLS/mã hóa log giải quyết lộ password. | Người có quyền đọc log vẫn thấy plaintext. | Chặn capture ngay từ nguồn. |
| Không có quy trình khi phát hiện password trong log. | Secret tồn tại trong backups/exports và có thể tiếp tục bị sử dụng. | Incident response, thu hồi/khắc phục, dọn bản sao. |

## 18. Tình huống thực hành

**Tình huống A — Password hashing đúng nhưng reverse proxy ghi body.** Ứng dụng lưu Argon2id có salt ngẫu nhiên, nhưng proxy bật debug và ghi cả JSON `/login`.

*Phân tích:* Password rõ đã rời khỏi trust boundary của credential service. Phải tắt body capture ở proxy, kiểm tra các bản log đã lưu, hạn quyền và đánh giá cần reset/ứng phó sự cố. Nâng Argon2id cost không chữa được một mật khẩu đã lộ.

**Tình huống B — Developer log SHA-256(password) để so lỗi.** Nhóm cho rằng digest không phải plaintext nên an toàn.

*Phân tích:* SHA-256 nhanh có thể thành kho verifier phục vụ dò đoán offline. Không log hash của ứng viên; dùng mã `credential_mismatch`, profile và request ID.

**Tình huống C — APM thu locals chỉ khi exception.** Một lỗi `VerificationError` ném stack trace và lưu object chứa candidate password.

*Phân tích:* Bình thường không lộ nhưng đường lỗi lộ. Cần hạn locals capture, scrub ở instrumentation và collector, test canary với exception, kiểm tra quyền và retention của APM.

**Tình huống D — Đổi mật khẩu có ba trường bí mật.** Service đã ẩn `password` nhưng logger vẫn ghi `oldPassword` và `confirmPassword`.

*Phân tích:* Blacklist thiếu alias; cần không ghi DTO, tránh `repr` object và chỉ dùng allowlist kết quả kiểm tra/mã lỗi.

**Tình huống E — Rehash sang Argon2id.** Một request đăng nhập đúng tạo hash mới, logger in old PHC và new PHC để chứng minh migration.

*Phân tích:* Hai verifier bị nhân bản vào log. Chỉ ghi `old_profile`, `new_profile`, `rehash_committed` và `cas_conflict` nếu cần; hash thực chỉ nằm ở credential store.

**Tình huống F — Password sai và tài khoản không tồn tại trả lỗi khác nhau.** Log chi tiết phân biệt hai trường hợp được gửi về frontend.

*Phân tích:* Internal event có thể phân biệt nếu thực sự cần và được kiểm soát, nhưng public response không nên tạo account enumeration. Dùng mã kết quả public chung và xem xét timing/limiter.

**Tình huống G — Link reset chứa token trong query URL.** Hệ thống không log body, nhưng proxy và browser telemetry ghi full URL.

*Phân tích:* Recovery token vẫn bị lộ. Không dùng raw URL trong logs; áp dụng route template, referrer policy, single-use, TTL và quy trình thu hồi.

**Tình huống H — MFA OTP bị log khi bị từ chối.** Middleware in payload xác minh OTP để hỗ trợ điều tra bot.

*Phân tích:* OTP là secret ngắn hạn có thể vẫn còn hiệu lực; chỉ log `factor_type`, `mfa_rejected`, `throttled` và chống replay, không giá trị OTP/seed.

**Tình huống I — Collector redaction hoạt động nhưng queue trước collector lưu bản gốc.** Nhà cung cấp telemetry báo dashboard không thấy password.

*Phân tích:* Dữ liệu có thể đã tồn tại ở queue/export/spool trước redaction. Cần map toàn đường đi, chặn capture tại nguồn và kiểm thử các artifact trung gian trong phạm vi được phép.

**Tình huống J — Khẩn cấp production, đội kỹ thuật muốn bật `DEBUG_HTTP_BODY=1`.** Dịch vụ đang có lỗi KDF ngẫu nhiên và cần chẩn đoán.

*Phân tích:* Không dùng secret capture làm phương án cứu hỏa. Bật metric KDF latency/RSS, profile ID, error code và trace ID; dùng test fixture giả nếu cần tái hiện, có approval cho bất kỳ diagnostic nhạy cảm nào.

**Tình huống K — Mobile crash reporter tự gửi state của trang đăng nhập.** Application backend không log password nhưng SDK bên thứ ba gửi ảnh/chữ nhập vào khi crash.

*Phân tích:* Cần mask credential fields trước khi SDK thu thập, kiểm thử trên thiết bị và kiểm soát vendor/retention; server-side logging policy không đủ.

**Tình huống L — Log bị lộ và chứa pepper.** Một service ghi nguyên phản hồi secret manager khi lỗi triển khai.

*Phân tích:* Pepper ảnh hưởng nhiều credential verifier, khác với một mật khẩu cá nhân. Giới hạn quyền/log, đánh giá những bản sao đã lộ và kế hoạch rotation/key version theo kiến trúc; không chỉ xóa dòng log hiện tại.

## 19. Checklist trước khi đưa logging xác thực lên production

- [ ] Có phân loại dữ liệu: password rõ, KDF record, salt, pepper, OTP, reset token, cookie/session, dữ liệu định danh.
- [ ] Không có request/response body hoặc full headers ở auth routes trong log, trace, APM và gateway.
- [ ] Không log password, biến thể tên trường, confirmation, tiền tố/hậu tố, SHA-256(password) hoặc HMAC(password).
- [ ] Không log PHC/MCF đầy đủ, derived keys, pepper/KMS secret response hoặc raw credential DB rows.
- [ ] Log cấu trúc có **schema allowlist** với event/result/reason/profile/duration/request ID đã validate.
- [ ] Các trường do client kiểm soát không được nhúng trực tiếp vào event name, reason, span name hoặc metric labels.
- [ ] Không đưa username/email/IP rõ vào high-cardinality metrics; audit định danh nếu cần có mục đích, phân quyền và retention.
- [ ] Tracing dùng route template và mã lỗi chuẩn; không capture raw URL reset hoặc Authorization/Cookie headers.
- [ ] Web/mobile session replay và analytics không thu form/password/autofill hoặc state chứa secret.
- [ ] Exception handler, validation errors, SQL parameter logging, crash/heap dumps và debug mode đã kiểm tra.
- [ ] Logging cấu hình sai/thiếu ở production bị phát hiện qua release gate và config drift alerts.
- [ ] Login, registration, password change, reset/recovery, MFA, rehash và token exchange đều có test canary.
- [ ] Test cả success, mismatch, account not found, parser error, 4xx/5xx, KDF timeout và KMS outage.
- [ ] Canary giả được tìm trong những sink **được phép** gồm proxy, collector, APM, backup/export, không dùng dữ liệu thật.
- [ ] Mật khẩu không được đưa vào job queue, dead-letter payload, retry logs, support tickets hoặc CI stdout.
- [ ] Security audit được tách khỏi operational metrics; event persistence và failure policy được thiết kế.
- [ ] Có giới hạn quyền đọc/export log, TLS/encryption, retention và kiểm toán truy cập.
- [ ] Có runbook khi phát hiện password/pepper/token trong log: stop capture, scope, revoke/reset/rotate, dọn bản sao, báo cáo.
- [ ] Các lớp bảo vệ còn hiệu lực: Argon2id/scrypt/bcrypt/PBKDF2 phù hợp, salt, work factor, rate limit, MFA và session control.
- [ ] Release review nêu rõ **bề mặt đã kiểm tra và những sink chưa có bằng chứng**, không tuyên bố tuyệt đối.

## 20. Ghi nhớ

**Cách chặn mật khẩu khỏi log hiệu quả nhất là không đưa mật khẩu vào telemetry ngay từ đầu.** Logging chỉ nên nhận các **sự kiện có cấu trúc với trường cho phép**, còn redaction ở collector là lớp dự phòng. Phải kiểm tra cả browser/mobile, proxy, gateway, framework, ORM, APM, distributed trace, crash dump, queue và backup — không chỉ một `logger.info` trong dịch vụ.

Password hash bằng Argon2id, bcrypt, scrypt hay PBKDF2 có salt và work factor phù hợp giúp chống **dò đoán ngoại tuyến khi database hash bị lộ**. Nhưng một log chứa **plaintext password** có thể bỏ qua toàn bộ lợi ích ấy. Bảo vệ logging, MFA, giới hạn thử, quản lý phiên, secrets và ứng phó sự cố phải được triển khai như **những lớp bổ sung**, với canary test và kiểm soát quyền thường xuyên.

### Tài liệu tham khảo

- OWASP, [Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html) — dữ liệu không nên ghi log, nguồn sự kiện, log injection và bảo vệ log.
- OWASP, [Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html) — bảo vệ đăng nhập, kiểm soát lỗi và anti-enumeration.
- OWASP, [Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html) — Argon2id, bcrypt, scrypt, PBKDF2, salt, pepper và nâng cấp hash.
- OWASP, [Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html) — vòng đời, phân quyền và bảo vệ dữ liệu bí mật.
- OWASP, [Error Handling Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Error_Handling_Cheat_Sheet.html) — xử lý lỗi và ranh giới thông báo công khai/nội bộ.
- MITRE, [CWE-532: Insertion of Sensitive Information into Log File](https://cwe.mitre.org/data/definitions/532.html) — lỗi ghi bí mật vào log.
- MITRE, [CWE-117: Improper Output Neutralization for Logs](https://cwe.mitre.org/data/definitions/117.html) — log injection/forgery.
- OpenTelemetry, [Documentation](https://opentelemetry.io/docs/) — khái niệm traces, metrics, logs và kiến trúc collector.
- NIST, [SP 800-63B: Digital Identity Guidelines](https://pages.nist.gov/800-63-4/sp800-63b.html) — bảo vệ bí mật xác thực và xác minh mật khẩu.
- RFC 9106, [Argon2 Memory-Hard Function](https://www.rfc-editor.org/rfc/rfc9106) — thuật toán Argon2id và tham số KDF.
