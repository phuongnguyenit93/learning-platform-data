# Test reset flow: kiểm thử chức năng quy trình đặt lại mật khẩu an toàn

**Chương:** Kiểm thử chức năng  
**Chủ đề:** Test reset flow  
**Phạm vi module:** SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING — lưu và xác minh mật khẩu an toàn trước nguy cơ dò đoán ngoại tuyến; phân biệt password hashing với mã hóa thông thường; so sánh Argon2id, bcrypt, scrypt và PBKDF2; dùng salt, điều chỉnh work factor, nâng cấp hash và bảo vệ luồng đăng nhập.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Mô tả state machine của quy trình quên mật khẩu và đặt lại mật khẩu, từ yêu cầu reset đến khi credential mới được commit.
2. Viết functional tests cho reset request, token issuance, email delivery, token validation, password update và hậu xử lý session.
3. Kiểm tra token reset có entropy đủ, gắn đúng account/purpose, có TTL, chỉ dùng một lần và được tiêu thụ nguyên tử.
4. Xác minh hệ thống không tiết lộ account tồn tại hay không qua response, timing, email side effects hoặc rate-limit behavior.
5. Kiểm thử password policy, Unicode input profile, Argon2id/bcrypt/scrypt/PBKDF2 hashing và việc lưu verifier mới.
6. Kiểm tra reset không vô tình thay đổi email, MFA factor, recovery methods hoặc quyền account ngoài phạm vi được phép.
7. Kiểm thử concurrency, replay, expiry, token guessing, CSRF, host-header injection, open redirect và lỗi gửi email.
8. Kiểm tra session revocation, refresh token, audit event và notification theo policy sau khi reset thành công.
9. Thiết kế test fixtures, fake mail provider, isolated database và automation không đưa password/token/hash thật vào logs.
10. Xây dựng ma trận functional, negative, security regression và failure-injection tests cho reset flow.

## 1. Reset flow là gì và vì sao phải kiểm thử toàn luồng?

Password reset là quy trình cho phép người dùng lấy lại quyền đặt mật khẩu mới khi không nhớ hoặc không thể dùng mật khẩu hiện tại. Quy trình thường bắt đầu từ địa chỉ email, số điện thoại hoặc một kênh recovery đã đăng ký. Hệ thống tạo token hoặc mã xác minh có thời hạn, gửi qua kênh đã xác minh, kiểm tra token khi người dùng xác nhận và cập nhật password verifier.

Một reset flow điển hình:

~~~text
Người dùng chọn "Quên mật khẩu"
        ↓
Gửi identifier đã đăng ký
        ↓
Server trả response chung
        ↓
Nếu account đủ điều kiện:
  tạo reset token ngẫu nhiên
  lưu trạng thái token
  tạo notification/outbox event
        ↓
Gửi email/SMS qua provider
        ↓
Người dùng mở link reset
        ↓
Nhập password mới + xác nhận
        ↓
Server xác minh token và password policy
        ↓
Tạo salt mới + password KDF verifier
        ↓
Atomic consume token + cập nhật credential
        ↓
Thu hồi session theo policy
        ↓
Gửi thông báo bảo mật
~~~

Kiểm thử chỉ một endpoint hoặc chỉ kiểm tra email đã gửi là chưa đủ. Một flow có thể trả HTTP 200 nhưng token được tạo cho account không tồn tại, không hết hạn, được dùng nhiều lần, hoặc password mới được ghi nhưng token vẫn chưa bị đánh dấu used. Session cũ cũng có thể tiếp tục hoạt động dù policy yêu cầu thu hồi.

**Mục tiêu functional testing là xác minh kết quả và các bất biến của toàn quy trình**, gồm trạng thái database, email side effect, session và hành vi khi có lỗi.

## 2. Phạm vi và giả định

Bài học dùng mô hình reset qua email với token ngẫu nhiên. Hệ thống thực tế có thể dùng SMS, authenticator, helpdesk-assisted recovery hoặc nhiều yếu tố kết hợp. Các nguyên tắc về purpose, expiry, replay, atomic consume và không tiết lộ account cần được điều chỉnh theo kênh.

Giả định minh họa:

- Account có email đã được xác minh.
- Server sinh token bằng cryptographically secure random generator.
- Token gắn với account ID và mục đích PASSWORD_RESET.
- Database lưu token verifier/digest hoặc reference an toàn, không lưu token plaintext nếu kiến trúc không yêu cầu.
- Email chứa link reset một lần, có TTL.
- Password mới được lưu bằng password KDF đã phê duyệt, ưu tiên Argon2id khi môi trường hỗ trợ.
- Token consume và password update có transaction/CAS phù hợp.
- Session revocation và notification theo policy sản phẩm.
- Test dùng account, email, token và password giả trong môi trường cô lập.

Đây là mô hình học tập, không phải yêu cầu duy nhất cho mọi hệ thống. Nếu sản phẩm có recovery policy khác, test phải phản ánh policy đã được phê duyệt và các security invariants tương ứng.

## 3. Xác định state machine trước khi viết test

Một state machine rõ giúp tránh test chỉ dựa vào status code.

~~~mermaid
stateDiagram-v2
    [*] --> NoRequest
    NoRequest --> Requested: valid request accepted
    Requested --> TokenIssued: account eligible
    Requested --> GenericAccepted: unknown or ineligible account
    TokenIssued --> LinkOpened: GET reset page
    LinkOpened --> TokenPresented: POST new password
    TokenPresented --> Rejected: invalid, expired or used
    TokenPresented --> PasswordValidated: token valid
    PasswordValidated --> Committed: atomic consume + credential update
    PasswordValidated --> Rejected: policy or transaction failure
    Committed --> SessionsRevoked: according to policy
    SessionsRevoked --> NotificationQueued
    NotificationQueued --> Completed
    Completed --> [*]
    GenericAccepted --> [*]
    Rejected --> [*]
~~~

| Trạng thái | Ý nghĩa |
| --- | --- |
| NO_REQUEST | Chưa có yêu cầu reset |
| REQUEST_ACCEPTED | Request được tiếp nhận với response chung |
| TOKEN_ISSUED | Token đã được tạo và lưu an toàn |
| DELIVERY_PENDING | Email/SMS đang chờ gửi |
| DELIVERY_FAILED | Provider báo gửi thất bại hoặc chưa xác nhận |
| LINK_OPENED | Trang reset được mở |
| TOKEN_VALID | Token đúng purpose, account, TTL và chưa dùng |
| TOKEN_REJECTED | Token sai, hết hạn, đã dùng hoặc không hợp lệ |
| PASSWORD_VALIDATED | Password mới vượt policy và input checks |
| RESET_COMMITTED | Token được consume và credential mới commit |
| SESSION_REVOCATION_PENDING | Session invalidation đang được thực hiện theo policy |
| COMPLETED | Các side effects bắt buộc đã được ghi nhận |
| BLOCKED/REVIEW | Backend hoặc security state không thể xác minh an toàn |

Không nhất thiết ứng dụng phải lưu từng trạng thái trong một cột. Đây là mô hình để thiết kế test và quan sát; implementation có thể dùng token record, transaction, outbox và event.

## 4. Xác định các bất biến bảo mật

Trước khi viết test case, xác định những điều phải luôn đúng.

- **Account privacy:** phản hồi công khai không tiết lộ identifier có tồn tại hay không.
- **Token entropy:** token được sinh bằng CSPRNG, không dự đoán được và đủ entropy theo thiết kế.
- **Purpose binding:** token chỉ dùng cho PASSWORD_RESET của đúng account.
- **Expiration:** token chỉ hợp lệ trong thời gian đã định và kiểm tra theo server time.
- **Single use:** token chỉ được consume thành công một lần, kể cả khi nhiều request đến đồng thời.
- **Atomic update:** token consume và password verifier update không để lại trạng thái nửa vời.
- **KDF correctness:** password mới được hash bằng scheme/policy hiện hành, salt mới và input profile nhất quán với login.
- **Scope limitation:** reset password không tự động đổi email, tắt MFA hoặc cấp quyền quản trị.
- **Session policy:** session/refresh token được thu hồi hoặc xử lý đúng chính sách sau reset.
- **Secret minimization:** password, reset token, OTP, encoded verifier và pepper không xuất hiện trong logs/traces/metrics.
- **Failure safety:** backend error, timeout hoặc transaction conflict không dẫn đến xác thực yếu hơn.
- **Notification integrity:** thông báo reset chỉ được phát theo trạng thái commit thực tế; event được xử lý idempotently.

Test chức năng cần kiểm tra từng bất biến ở happy path, negative path và failure path.

## 5. Test reset request với identifier hợp lệ

Một người dùng có account active và email đã xác minh gửi yêu cầu quên mật khẩu.

~~~http
POST /password/forgot
Content-Type: application/json

{
  "email": "user@example.test"
}
~~~

### Kết quả mong đợi

- API trả response chung theo contract.
- Không trả password hash hoặc account security metadata.
- Một token reset được sinh bằng CSPRNG.
- Token gắn với đúng account và purpose.
- Token có expiry theo policy.
- Token verifier/reference được lưu theo thiết kế.
- Notification/outbox event được tạo sau khi request đủ điều kiện.
- Email được gửi qua fake mail provider trong test.
- Audit event không chứa token hoặc password.

### Kiểm tra database

Có thể xác minh:

- Có reset-token record mới.
- Account ID đúng.
- Purpose là PASSWORD_RESET.
- Created_at và expires_at hợp lệ.
- Used_at/revoked_at chưa có.
- Token digest/reference không phải raw token nếu thiết kế yêu cầu hash token.
- Không có password verifier nào bị thay đổi trong bước request.

Không assert token plaintext phải nằm trong database. Fake mail provider có thể nhận link để test, trong khi DB chỉ lưu digest hoặc token reference.

## 6. Test identifier không tồn tại: chống account enumeration

Gửi yêu cầu với email chưa đăng ký:

~~~http
POST /password/forgot
Content-Type: application/json

{
  "email": "unknown@example.test"
}
~~~

Response nên có cùng public contract với identifier hợp lệ:

~~~http
HTTP/1.1 202 Accepted
Content-Type: application/json

{
  "message": "Nếu tài khoản đủ điều kiện, hướng dẫn đặt lại mật khẩu sẽ được gửi."
}
~~~

### Các điểm cần kiểm tra

- HTTP status và response schema không tiết lộ account existence.
- Nội dung message không khác biệt.
- Không trả account ID, trạng thái active, email verified hoặc MFA enrollment.
- Không tạo reset token có thể dùng được cho account không tồn tại.
- Không gửi email đến địa chỉ chưa đăng ký.
- Không có log công khai ghi rõ UNKNOWN_ACCOUNT trong response path.
- Internal telemetry có thể phân biệt kết quả bằng mã hạn quyền, nhưng không được làm lộ qua API.

### Timing

Không yêu cầu mọi response có thời gian giống hệt từng millisecond. Nhưng cần đánh giá các khác biệt timing lớn có thể làm lộ account existence, đặc biệt khi account tồn tại kích hoạt DB/KMS/email work còn account không tồn tại trả ngay.

Có thể dùng asynchronous delivery, bounded dummy work hoặc response scheduling phù hợp, nhưng không chạy KDF đắt vô hạn cho mọi identifier ngẫu nhiên. Functional test nên đo phân phối timing trên nhiều mẫu và đặt ngưỡng regression hợp lý; một sample không chứng minh timing constant.

## 7. Test identifier không hợp lệ và input normalization

Test request nên bao gồm:

- Field email thiếu.
- Empty string hoặc chỉ có khoảng trắng.
- Email quá dài.
- Unicode trong identifier.
- Ký tự control hoặc newline.
- JSON malformed.
- Content-Type không hỗ trợ.
- Request body vượt giới hạn.
- Email format không hợp lệ.
- Alias/case handling theo quy tắc identity của sản phẩm.

Kết quả mong đợi:

- Input được validate trước khi truy vấn hoặc gửi email.
- Không crash hoặc trả stack trace.
- Không log nguyên request body nếu có dữ liệu nhạy cảm.
- Không normalize identifier theo cách làm hai account khác nhau bị nhập nhằng.
- Không thay đổi password/account state.
- Response không cung cấp thông tin account existence.

Email normalization phải theo chính sách identity đã xác định. Không tự lowercase toàn bộ local-part hoặc biến đổi Unicode tùy tiện nếu hệ thống không dùng cùng quy tắc khi đăng ký/login.

## 8. Test token generation: entropy và uniqueness

Token reset cần khó đoán. Một thiết kế phổ biến tạo token ngẫu nhiên bằng CSPRNG với entropy đủ lớn, ví dụ 256 bits, rồi encode an toàn cho URL.

### Functional assertions

- Token có đúng format và chiều dài theo encoding.
- Token được sinh từ CSPRNG, không phải timestamp, sequential ID hoặc random không bảo mật.
- Nhiều token liên tiếp không bị trùng trong test sample.
- Token mới không giống token của account khác.
- Token không chứa account ID/email hoặc thông tin dễ đoán.
- Token gắn với purpose/account/expiry.
- Không đưa token vào application logs hoặc analytics.

### Uniqueness test không chứng minh entropy

Sinh nhiều token không trùng nhau là tín hiệu hữu ích nhưng **không chứng minh CSPRNG có entropy đủ**. Cần code review/provider validation cho random generator và test integration ở mức hành vi.

Test không nên tự đánh giá entropy bằng cách nhìn vài token. Nếu cần, kiểm tra API CSPRNG được dùng, cấu hình runtime và cách encode.

## 9. Test token storage

Một cách triển khai là lưu digest/HMAC của reset token, còn raw token chỉ được đưa vào link gửi qua email. Khi người dùng gửi token, server tính digest tương ứng và lookup/compare.

~~~text
Raw reset token:
  chỉ có trong response email provider/test fixture

Database:
  token_digest
  account_id
  purpose
  created_at
  expires_at
  used_at
  revoked_at
~~~

Assertions:

- DB không lưu raw reset token trong trường token_digest.
- Token digest được tạo bằng cách phù hợp với entropy token và threat model.
- Token lookup không cho phép đổi account ID từ request.
- Purpose được kiểm tra phía server.
- Token record không chứa password candidate hoặc password verifier mới.
- Logs, traces và metrics không có raw token hoặc digest.
- Database backup và access control bảo vệ reset-token records.

Với token ngẫu nhiên entropy cao, hash một chiều có thể đủ cho lookup; HMAC với secret server-side cũng là một lựa chọn thiết kế. Cần chọn theo threat model, key lifecycle và cách xác minh. Không dùng fast hash để lưu human-chosen password; token reset ngẫu nhiên có entropy khác password người dùng.

## 10. Test TTL và expiration

Token cần hết hạn theo thời gian server, không tin clock từ client.

| Thời điểm | Kết quả mong đợi |
| --- | --- |
| Trước expiry | Token có thể hợp lệ |
| Đúng thời điểm expiry | Hành vi được định nghĩa rõ; thường xem là hết hạn khi now >= expires_at |
| Sau expiry 1 giây | Rejected |
| Clock client sai | Không ảnh hưởng server decision |
| Token record thiếu expires_at | Fail closed/review |
| Expiry âm hoặc quá xa bất thường | Reject theo validation |
| Clock source unavailable/invalid | Không chấp nhận token theo cách fail open |

Dùng controllable clock trong tests thay vì sleep thật. Điều này giúp test boundary ổn định, nhanh và không phụ thuộc thời gian chạy CI.

~~~python
def test_token_expires_at_boundary(reset_service, fake_clock, valid_token):
    fake_clock.set("2030-01-01T00:00:00Z")
    assert reset_service.validate(valid_token).is_valid

    fake_clock.set("2030-01-01T00:15:00Z")
    result = reset_service.validate(valid_token)

    assert result.is_valid is False
    assert result.reason == "EXPIRED"
~~~

Ví dụ giả định token TTL 15 phút và semantics expiry tại now >= expires_at. Thời lượng thực phải theo policy sản phẩm.

## 11. Test token purpose binding

Token reset chỉ được dùng cho PASSWORD_RESET. Không dùng token đó để đổi email, disable MFA, enroll authenticator mới, tạo recovery code, đăng nhập trực tiếp, nâng quyền hoặc xóa account.

Negative tests:

- Token purpose PASSWORD_RESET gửi vào endpoint email change.
- Token purpose EMAIL_VERIFY gửi vào reset endpoint.
- Token của account A gửi cùng account ID B.
- Token đã revoke.
- Token được tạo bởi môi trường khác.
- Token của tenant khác.
- Token có issuer/key version không được hỗ trợ.

Server phải lấy account/purpose từ token record đã xác minh, không tin account_id hoặc purpose do client gửi.

## 12. Test GET link và link scanner

Nhiều email security scanners tự động mở URL để kiểm tra phishing/malware. Nếu GET reset link ngay lập tức consume token, người dùng thật có thể không còn dùng được link.

Mô hình thường phù hợp:

- GET hiển thị trang reset và kiểm tra token ở mức không tiêu thụ.
- POST submit password mới mới thực hiện atomic consume.
- Không thay đổi password hoặc revoke token chỉ vì email scanner tải trang.
- Không thực hiện side effect bảo mật chỉ bằng prefetch/link preview.

Functional tests:

1. GET reset link hợp lệ không đánh dấu token used.
2. GET lặp lại vẫn hiển thị trang phù hợp.
3. HEAD/prefetch không tiêu thụ token.
4. Link scanner GET không làm reset hoàn tất.
5. POST xác nhận mới thực hiện token consume.
6. POST token invalid/expired không thay đổi credential.
7. Browser reload không tạo side effect thứ hai.
8. Không trả raw verifier hoặc account details trong HTML.

Nếu sản phẩm cố ý dùng cơ chế khác, test cần phản ánh behavior đó và đánh giá ảnh hưởng từ link scanners.

## 13. Test URL, host header và redirect safety

Reset link thường được tạo từ base URL của ứng dụng. Không tạo link bằng cách tin trực tiếp Host header hoặc X-Forwarded-Host chưa được xác thực.

Attacker có thể gửi:

~~~http
POST /password/forgot HTTP/1.1
Host: attacker.example
X-Forwarded-Host: attacker.example
Content-Type: application/json
~~~

Nếu email được gửi tới attacker.example với reset token, token có thể bị chuyển tới domain attacker.

Tests:

- Host header lạ không thay đổi canonical reset URL.
- X-Forwarded-Host chỉ được tin từ proxy đã allowlist.
- Scheme HTTPS được dùng theo cấu hình canonical.
- Port/path không bị attacker chèn.
- Redirect return_to không được phép trỏ sang external origin không được duyệt.
- URL không chứa password/hash/session token.
- Email link có encoding đúng và không bị newline/header injection.

Dùng configured public origin hoặc URL builder đã được kiểm soát. Test exact hostname, scheme, path và redirect allowlist.

## 14. Test referrer, browser storage và token exposure

Token trong query string có thể xuất hiện trong browser history, reverse proxy/access logs, APM URL capture, Referrer header khi trang tải tài nguyên bên thứ ba, screenshot hoặc support tooling.

Bảo vệ trang reset:

- Dùng HTTPS.
- Đặt Referrer-Policy phù hợp, thường là no-referrer cho trang chứa token.
- Tránh third-party analytics, fonts, scripts và images không cần thiết.
- Không gửi token sang external origins.
- Không lưu token lâu dài trong localStorage nếu không cần.
- Xóa token khỏi URL sau khi đưa vào state phù hợp, nhưng không làm lộ qua logs.
- Không để service worker/cache chia sẻ token giữa accounts.
- Không ghi query string chứa token vào access logs/APM.
- Đặt cache headers phù hợp để trang/token không bị cache công khai.

Tests:

- Response header có Referrer-Policy đã cấu hình.
- Trang reset không tải tài nguyên bên thứ ba ngoài allowlist.
- Redirect không chuyển token sang origin khác.
- Browser console/network test không thấy token trong analytics payload.
- Application/proxy logs không chứa token.
- Cache headers phù hợp với policy.

Việc xóa token khỏi thanh địa chỉ không thay thế việc ngăn capture ở server/proxy.

## 15. Test password policy cho password mới

Reset flow phải áp dụng cùng password policy như signup/change password, tránh tạo đường yếu hơn chỉ vì người dùng quên mật khẩu.

Các nhóm test:

- Password thiếu hoặc rỗng.
- Password quá ngắn theo policy.
- Password vượt giới hạn input.
- Password phổ biến/bị lộ theo blocklist.
- Password trùng identifier hoặc context nếu policy chặn.
- Password có Unicode.
- Composed/decomposed Unicode theo input profile.
- Password có khoảng trắng đầu/cuối.
- Password chứa ký tự điều khiển.
- Password mới và confirm không khớp.
- Password vượt giới hạn bytes của legacy bcrypt adapter nếu có migration.
- Password passphrase dài hợp lệ không bị cắt ngầm.

### Unicode normalization

Nếu login dùng một input profile nhất quán, reset cũng phải dùng đúng profile đó. Test composed/decomposed characters để xác nhận password sau reset có thể login bằng cùng cách xử lý. Không tự thay đổi normalization policy trong reset endpoint.

### Không truncate im lặng

Một số thư viện/format legacy có giới hạn độ dài. Test cần xác định rõ behavior: reject có thông báo phù hợp hoặc dùng policy tương thích đã phê duyệt. Không âm thầm cắt password rồi lưu verifier cho một chuỗi khác với chuỗi người dùng nghĩ mình đã đặt.

## 16. Test confirm password và form validation

Ở UI/API, trường password mới và confirm password giúp tránh lỗi nhập liệu.

Tests:

- Hai trường khớp chính xác theo input profile.
- Hai trường khác nhau bị từ chối.
- Missing field bị từ chối.
- Không echo password trong response.
- Không đưa password vào HTML value sau validation error.
- Không giữ password trong browser storage lâu hơn cần thiết.
- Không gửi password qua query string.
- Không log request body ở frontend analytics.
- Nút submit disable/guard để tránh double-click, nhưng backend vẫn phải chống replay/concurrency.
- Accessibility/error messages không tiết lộ token validity quá mức nếu có thể bị khai thác.

Client validation chỉ cải thiện UX; server luôn phải validate lại.

## 17. Test KDF integration: verifier mới phải xác minh được

Sau khi token hợp lệ và password mới vượt policy, service phải tạo verifier theo target policy.

Assertions:

- Scheme mới đúng target policy, ví dụ Argon2id.
- Salt mới được tạo bằng CSPRNG.
- Salt không bị dùng lại giữa hai lần reset.
- Encoded verifier chứa parameters/version đúng.
- Verify password mới với verifier vừa tạo trả true.
- Verify password cũ với verifier mới trả false.
- Không lưu plaintext password.
- Không log salt, digest hoặc PHC string.
- Không dùng fast hash như SHA-256 một vòng làm password verifier.
- KDF metadata được validate và có resource bounds.

### Kiểm thử Argon2id

Có thể kiểm tra:

- Variant là Argon2id.
- Version được thư viện hỗ trợ.
- m/t/p bằng target policy.
- Salt đủ độ dài theo policy.
- Encoded format có thể parse/verify.
- KDF call chạy trong worker/resource budget đã cấu hình.

Không hardcode một bộ tham số vào bài test nếu policy được quản lý qua config; thay vào đó assert theo policy fixture/version.

### Legacy compatibility

Nếu hệ thống cho phép bcrypt/scrypt/PBKDF2 legacy, reset password thường nên tạo verifier mới theo target scheme. Test đảm bảo reset không tiếp tục tạo hash theo legacy scheme chỉ vì account cũ dùng scheme đó, trừ khi có policy migration được phê duyệt.

## 18. Test atomicity: consume token và update password phải cùng kết quả

Một lỗi nghiêm trọng là đánh dấu token used rồi password update thất bại, khiến người dùng mất token nhưng password vẫn cũ. Lỗi ngược lại là password update thành công nhưng mark token used thất bại, khiến token có thể replay.

Trong một transaction hoặc protocol tương đương có consistency guarantee:

- Xác minh token record đúng account/purpose/expiry/unused.
- Atomic consume token theo điều kiện.
- Update password verifier và credential revision.
- Update password secret version/session epoch theo policy.
- Ghi security outbox event.
- Commit.

Nếu bất kỳ bước bắt buộc nào thất bại, transaction rollback để không có trạng thái nửa vời.

### SQL minh họa

~~~sql
BEGIN;

UPDATE password_reset_tokens
SET used_at = CURRENT_TIMESTAMP
WHERE token_digest = :token_digest
  AND account_id = :account_id
  AND purpose = 'PASSWORD_RESET'
  AND used_at IS NULL
  AND revoked_at IS NULL
  AND expires_at > CURRENT_TIMESTAMP;

-- Phải xác nhận đúng một row đã được consume.
-- Nếu 0 rows: ROLLBACK.

UPDATE account_credentials
SET password_verifier = :new_verifier,
    password_scheme = 'argon2id',
    verifier_revision = verifier_revision + 1,
    password_secret_version = password_secret_version + 1,
    updated_at = CURRENT_TIMESTAMP
WHERE account_id = :account_id
  AND verifier_revision = :observed_revision;

-- Kiểm tra affected rows. Nếu không đúng một, ROLLBACK.

UPDATE account_security_state
SET session_revocation_epoch = session_revocation_epoch + 1
WHERE account_id = :account_id;

INSERT INTO security_outbox(event_id, account_id, event_type)
VALUES (:event_id, :account_id, 'PASSWORD_RESET_COMPLETED');

COMMIT;
~~~

Đây là SQL minh họa, cần điều chỉnh schema/isolation của DB. Nếu consume token và credential update nằm ở hai hệ thống không cùng transaction, cần protocol được thiết kế và kiểm thử để đảm bảo không cấp quyền trong trạng thái trung gian.

### KDF nên chạy ở đâu trong transaction?

Argon2id có thể tốn CPU/RAM đáng kể. Thường tính verifier mới **trước khi mở transaction**, sau khi password policy được kiểm tra, rồi transaction kiểm tra lại token/revision và atomic consume. Không giữ DB transaction mở trong lúc chạy KDF đắt tiền.

Nếu transaction thất bại, verifier vừa tính không được ghi; có thể bỏ kết quả và yêu cầu người dùng thử lại. Không ghi password hoặc verifier vào durable queue để tiếp tục sau.

## 19. Test single-use và replay

Sau khi reset thành công, gửi lại cùng token phải thất bại.

Kịch bản:

1. Tạo account và reset token.
2. Dùng token đặt password P1.
3. Xác nhận transaction commit.
4. Dùng lại token với password P2.
5. Xác nhận request thứ hai bị reject.
6. Kiểm tra verifier vẫn là P1.
7. Kiểm tra session/security versions không tăng ngoài policy.
8. Không gửi notification success lần hai.

Replay ở nhiều endpoint:

- Gửi token vào endpoint confirm hai lần.
- Gửi token qua hai server instances.
- Gửi cùng token ở hai regions.
- Dùng lại token sau khi logout.
- Dùng lại token sau khi password đã đổi từ nơi khác.
- Dùng token đã revoke bởi request reset mới hơn.

Token single-use phải được enforce ở authoritative store bằng atomic update/unique constraint/transaction. Chỉ đánh dấu used trong memory của một app instance là không đủ.

## 20. Test concurrency: hai request cùng tiêu thụ một token

Hai request gần như đồng thời có thể cùng đọc token state là unused nếu implementation không atomic.

~~~text
Request A: read token unused
Request B: read token unused
Request A: update password P1
Request B: update password P2
~~~

Kết quả sai có thể là cả hai request trả success, một request ghi đè request kia hoặc session state không nhất quán.

Expected behavior:

- Tối đa một request consume token thành công.
- Request còn lại nhận rejection/conflict.
- Credential cuối cùng tương ứng đúng một transaction thành công.
- Password secret version chỉ tăng theo số lần commit hợp lệ.
- Notification/outbox không bị phát trùng ngoài idempotency policy.
- Không có token nào còn active sau reset thành công.
- Không có full session được cấp cho request thất bại.

Dùng barrier/latch để khởi chạy hai request cùng lúc, không dùng sleep ngẫu nhiên. Kiểm tra trạng thái DB sau khi cả hai kết thúc. Test trên DB engine gần production vì locking/isolation khác nhau giữa SQLite, PostgreSQL, MySQL và distributed stores.

## 21. Test nhiều reset request và token invalidation policy

Một account có thể yêu cầu reset nhiều lần. Chính sách phổ biến là request mới revoke token reset cũ; một số hệ thống cho phép một số token song song trong thời gian ngắn. Khi reset thành công, thường cần revoke token reset còn active cho account.

| Kịch bản | Kết quả theo policy single-active-token |
| --- | --- |
| Request reset lần 1 | Token T1 active |
| Request reset lần 2 | T1 revoked, T2 active |
| Dùng T1 | Rejected |
| Dùng T2 | Thành công nếu còn TTL |
| Sau reset thành công | T2 used, token khác revoked |
| Request mới sau reset | Token mới chỉ được tạo theo policy |

Không giả định mọi sản phẩm phải chỉ có một active token. Điều cần test là token lifecycle không tạo token cũ có quyền ngoài ý muốn.

## 22. Test rate limiting và abuse controls

Reset endpoint có thể bị lạm dụng để gửi email hàng loạt tới nạn nhân, tìm account tồn tại, gây chi phí SMS/email, làm nghẽn DB/token generation hoặc tạo social engineering fatigue.

Các lớp limit:

- Source/IP/device rate limits.
- Account-level request budget.
- Tenant/global notification budget.
- Provider spend/velocity limits.
- Token verification attempt budget.
- CAPTCHA/risk step-up khi phù hợp.
- Backoff và abuse monitoring.

Không dùng hard lockout đơn giản cho account reset vì attacker có thể khóa recovery của nạn nhân.

Tests:

- Vượt source limit bị throttle.
- Một account bị request lặp được kiểm soát.
- Nhiều account từ một source bị phát hiện.
- Token guessing nhiều lần bị chặn trước khi tạo KDF work không cần thiết.
- Rate-limit store unavailable không dẫn tới unlimited requests.
- Rate-limit error không tiết lộ account existence.
- Email provider budget/quotas hoạt động.
- Retry không tạo hàng loạt token/email trùng.

Reset token có entropy cao nên không cần dùng password KDF để hash token như password con người; tuy nhiên phải bảo vệ token lookup, rate-limit và comparison theo thiết kế.

## 23. Test CSRF và browser flow

Nếu reset confirm dùng cookie/session hoặc trạng thái browser, cần xác định CSRF model.

- POST reset form có CSRF protection phù hợp.
- SameSite cookie được cấu hình theo thiết kế.
- Token reset không tự động tạo authenticated session không giới hạn.
- Một trang khác không thể ép browser submit password mới ngoài ý muốn.
- CORS không cho origin không tin cậy đọc/điều khiển flow.
- Link GET không tiêu thụ token.
- Double-submit và refresh không làm đổi password hai lần.
- Browser back/forward không làm token đã dùng trở lại hợp lệ.

Token trong URL là bearer secret. Không gửi token qua third-party scripts hoặc referrer. Nếu sử dụng CSRF token riêng, nó không thay thế reset token; hai thứ có purpose khác nhau.

## 24. Test session revocation sau reset

Password reset thường là tín hiệu bảo mật mạnh: người dùng có thể đang khôi phục account bị chiếm. Session policy phải được định nghĩa.

Một số hệ thống thu hồi tất cả session/refresh tokens sau reset. Hệ thống khác giữ session hiện tại nếu reset bắt đầu từ authenticated password change. **Reset flow và password change flow có thể có policy khác nhau.**

Functional tests:

- Session/refresh token cũ bị từ chối theo policy.
- Session epoch/version tăng khi reset commit nếu kiến trúc dùng versioning.
- Access tokens tự chứa được kiểm tra revocation/expiry theo policy.
- Không cấp full session chỉ vì reset token hợp lệ nếu policy yêu cầu login lại.
- Reset token không trở thành access token.
- MFA factors không bị xóa trừ khi recovery policy riêng cho phép.
- Device trust và remembered sessions được xử lý đúng policy.
- Logout toàn bộ devices được phản ánh trong các regions/cache cần thiết.
- Token refresh race với reset không thể tạo phiên mới từ state cũ.

### Test stale replica/cache

Nếu auth service đọc security state từ replica hoặc cache, test reset commit ở primary rồi cố dùng session/password cũ qua các node khác. Không cấp quyền dựa trên verifier/session state stale khi policy yêu cầu revocation có hiệu lực.

## 25. Test MFA và account recovery boundaries

Reset password **không mặc nhiên chứng minh MFA đã được khôi phục**.

Test đảm bảo:

- Password reset không tắt MFA.
- Không xóa passkey/authenticator đã đăng ký.
- Không tự tạo recovery codes mới.
- Không thay email/phone recovery.
- Không bypass step-up khi thêm authenticator.
- Nếu user mất cả password và MFA, phải đi qua recovery flow riêng có assurance phù hợp.
- Recovery code dùng một lần được consume atomically.
- MFA reset có audit event và notification riêng.
- Admin-assisted recovery có approval/audit theo policy.

Nếu sản phẩm có flow “reset password và reset MFA” kết hợp, đó phải là policy rõ ràng với xác minh mạnh hơn; không để endpoint password reset vô tình thực hiện cả hai.

## 26. Test email delivery và outbox

Reset email là side effect bên ngoài DB. Nếu gửi email trước khi token record commit, người dùng có thể nhận link không tồn tại. Nếu commit token nhưng email provider lỗi, cần trạng thái retry có kiểm soát.

~~~text
DB transaction:
  insert reset token verifier
  insert notification outbox event
  commit
       ↓
Outbox worker:
  fetch pending event
  build link from canonical origin
  send email
  mark delivered/retry
~~~

Tests:

- Token và outbox event commit cùng transaction.
- Rollback không gửi email.
- Provider timeout không làm tạo token khác vô hạn.
- Retry dùng cùng event ID/idempotency key theo provider capability.
- Duplicate delivery không làm token dùng nhiều lần.
- Email link có canonical HTTPS origin.
- Recipient đúng account đã xác minh.
- Subject/body không chứa password hoặc password hash.
- Event payload không chứa raw token nếu kiến trúc có thể build/send an toàn qua reference.
- Delivery failure được ghi nhận nhưng không lộ account existence qua public response.
- Dead-letter queue không chứa credential material ngoài phạm vi được phép.

Nếu raw reset token phải đi qua worker để gửi email, cần thiết kế bảo vệ payload/secret transport, retention ngắn và không log. Không giả định outbox plaintext token là an toàn chỉ vì queue nội bộ.

## 27. Test notification sau reset thành công

Sau reset commit, hệ thống có thể gửi thông báo rằng password đã được đặt lại.

Nội dung phù hợp:

- Thông báo password đã được thay đổi.
- Thời điểm sự kiện theo server.
- Hướng dẫn liên hệ support nếu không phải người dùng thực hiện.
- Link tới trang bảo mật canonical.
- Không chứa password mới.
- Không chứa password hash.
- Không chứa reset token.
- Không tiết lộ dữ liệu account không cần thiết.

Tests:

- Notification chỉ được gửi sau commit thành công.
- Transaction rollback không gửi “reset thành công”.
- Retry không gửi trùng ngoài idempotency policy.
- Notification failure không rollback credential đã commit.
- Event có correlation ID và audit reference.
- Email provider response không log body/token.
- Không gửi thông báo đến email mới do request chưa xác minh kiểm soát.

## 28. Test error handling và failure injection

Một functional suite cần cố tình tạo lỗi tại các bước quan trọng.

| Failure point | Kết quả mong đợi |
| --- | --- |
| Database lookup unavailable | Generic public response hoặc temporary failure theo contract; không tạo token |
| CSPRNG unavailable | Không tạo token yếu; fail closed |
| Token store write failure | Không gửi link không có token record |
| Outbox insert failure | Transaction rollback hoặc protocol recovery rõ |
| Email provider timeout | Retry idempotent; không lộ token trong logs |
| Email provider rejects recipient | Không tiết lộ account state công khai |
| KDF backend error | Không cập nhật password; không fallback fast hash |
| KMS/pepper unavailable | Fail closed nếu scheme phụ thuộc pepper |
| Credential update conflict | Token consume rollback/được reconcile |
| Token already used | Rejected |
| Token expired trong lúc KDF chạy | Transaction recheck expiry, không commit |
| DB commit response timeout | Reconcile bằng authoritative state/request ID |
| Session revocation store unavailable | Hành vi theo security policy, không cấp quyền sai |
| Notification queue unavailable | Credential commit vẫn được phản ánh; retry/outbox theo policy |
| Replica lag | Không dùng stale state để xác nhận reset |
| Worker crash sau email send | Idempotency tránh duplicate side effects |

Không nuốt exception thành success. Public response có thể generic, nhưng internal telemetry phải phân biệt failure reason bằng enum đã kiểm soát.

## 29. Test idempotency và retry

Client có thể retry khi timeout, dù server đã commit reset.

Một request idempotency giúp nhận diện cùng một thao tác. Nhưng không nên coi mọi request có cùng email là cùng một request; idempotency key cần gắn đúng request/action scope, expiry và principal/context.

Tests:

- Cùng idempotency key và cùng payload trả kết quả nhất quán theo contract.
- Cùng key nhưng payload khác bị reject.
- Retry sau response timeout không tạo hai credential updates.
- Retry không làm token đã dùng trở thành active.
- Outbox event không phát trùng.
- Provider delivery retry dùng operation/event ID phù hợp.
- Idempotency record hết hạn theo policy.
- Key do client gửi được validate length/format và không cho log injection.

Reset request ban đầu có thể intentionally trả response chung và tạo token theo policy. Idempotency behavior cần xác định rõ để tránh email flood nhưng cũng không làm người dùng không thể yêu cầu token mới.

## 30. Test audit, telemetry và secret leakage

Functional tests cần kiểm tra không chỉ kết quả mà còn dữ liệu được ghi ra các sinks.

Không được xuất hiện trong log thông thường:

- Plaintext password mới.
- Reset token raw.
- OTP/recovery code.
- Encoded password verifier.
- Salt và pepper.
- Session/refresh token.
- Full reset URL chứa token.
- Request body của login/reset/change.
- SQL bind values chứa verifier/token.
- Exception message có secret.

Metadata có thể phù hợp:

- Event type: PASSWORD_RESET_REQUESTED / COMPLETED.
- Outcome enum.
- Scheme và policy version.
- Credential revision.
- Server-generated request ID.
- Timestamp.
- Account reference trong audit store hạn quyền.
- Error code và latency bucket.

### Sentinel test

Dùng password/token/hash fixture giả với marker duy nhất. Chạy reset request, email delivery, confirm, replay và failure path. Kiểm tra app logs, gateway logs, APM, traces, metrics, SQL binds, outbox, email provider test sink và CI artifacts.

Unit test logger không đủ chứng minh mọi middleware không capture body. Cần integration test trên pipeline quan sát thật trong môi trường được phép.

## 31. Test client response và account enumeration

Một flow reset an toàn cần response chung cho account tồn tại/không tồn tại/ineligible. Nhưng bên trong hệ thống vẫn cần phân loại để vận hành.

| Tình huống | Public response | Internal event |
| --- | --- | --- |
| Account tồn tại, request được xử lý | Generic accepted | RESET_REQUEST_ELIGIBLE |
| Account không tồn tại | Cùng generic accepted | RESET_REQUEST_UNKNOWN |
| Account disabled | Theo contract chung | RESET_REQUEST_INELIGIBLE |
| Rate limited | Generic throttle/429 theo policy | RESET_REQUEST_THROTTLED |
| Email provider lỗi | Không tiết lộ existence | RESET_DELIVERY_FAILED |
| Backend unavailable | Temporary failure theo contract | RESET_BACKEND_ERROR |

Không trả message “Email không tồn tại” hoặc “Account đã bị khóa” ở reset request. Nếu có 429, cần đảm bảo cách áp dụng không tạo oracle dễ phân biệt account tồn tại. Timing, response size và side effects cũng phải được xem xét.

## 32. Test multi-region và consistency

Một hệ thống nhiều region có thể có primary database và read replicas. Reset token consume và credential update phải có nguồn có thẩm quyền.

Kịch bản:

1. Tạo token và reset password ở region A.
2. Replica region B chưa cập nhật.
3. Gửi lại token qua region B.
4. Thử login bằng password cũ qua B.
5. Thử login bằng password mới qua B.
6. Kiểm tra session revocation và account security versions.

Expected behavior:

- Token đã dùng không được chấp nhận ở bất kỳ region nào có quyền xử lý reset.
- Password cũ không được cấp full session sau reset theo consistency policy.
- Password mới được xác minh theo read-your-writes/authoritative read contract.
- Không có hai reset transactions cùng thành công từ stale reads.
- Failover không làm token/password state cũ sống lại nếu hệ thống đã xác nhận commit.
- Nếu freshness/authoritative state không thể xác minh, flow fail closed hoặc temporary unavailable theo policy.

Không dùng eventual replica làm nguồn duy nhất để quyết định token còn unused hoặc password verifier còn hiện hành.

## 33. Test UI accessibility và usability

Reset là flow người dùng thường thực hiện khi căng thẳng hoặc trên thiết bị không quen thuộc. Functional tests nên bao gồm:

- Link “Quên mật khẩu” dễ tìm và keyboard accessible.
- Form có label rõ ràng.
- Password manager/autofill hoạt động theo policy.
- Error messages mô tả cách sửa mà không tiết lộ account existence.
- Password strength guidance không chỉ dựa vào composition rules tùy tiện.
- Confirm password có thể hiển thị/ẩn theo UX.
- Screen reader đọc status và lỗi.
- Focus chuyển tới vùng thông báo sau submit.
- Mobile layout không cắt token/URL.
- Token hết hạn có hướng dẫn yêu cầu link mới.
- User không bị yêu cầu nhập password cũ trong recovery flow nếu họ quên, nhưng phải vượt recovery proof.
- Không giữ password/token trong browser storage hoặc analytics.

Usability không được làm giảm token single-use, TTL, MFA hoặc session controls.

## 34. Automation strategy: unit, integration, end-to-end

Không cần đưa mọi trường hợp vào browser E2E chậm và dễ flaky. Chia test theo lớp.

| Lớp | Phạm vi | Ví dụ |
| --- | --- | --- |
| Unit | Token policy, expiry, password policy, URL builder | purpose mismatch, boundary TTL |
| Repository integration | Transaction/CAS/atomic consume | concurrent token consumption |
| API functional | Contract và response | request valid/unknown/invalid |
| Mail integration | Outbox và email content | canonical link, no secret in payload |
| KDF integration | Hash/verify và migration | new verifier matches only new password |
| Session integration | Revocation/version | old refresh token rejected |
| Browser E2E | User journey | forgot → email → set new password → login |
| Security regression | Abuse and leakage | replay, enumeration, CSRF, logs |
| Failure injection | Backend outages | DB/KMS/provider timeout |
| Load/concurrency | Burst and race | simultaneous confirms |

### Fixture isolation

- Tạo account fixture cho từng test hoặc namespace.
- Không dùng email người thật.
- Fake clock thay vì sleep.
- Fake mail provider thu link trong test-only channel.
- Database transaction/cleanup theo test isolation.
- KDF parameters test có thể nhẹ hơn production trong unit tests, nhưng integration test phải xác nhận target policy config.
- Không log token/password/hash trong failure diagnostics.
- Không chia sẻ reset tokens giữa parallel tests.

## 35. Pseudocode: functional test happy path

Ví dụ dưới là pseudocode theo phong cách pytest. API và fixture names cần điều chỉnh theo ứng dụng.

~~~python
def test_reset_flow_happy_path(
    client,
    account_factory,
    fake_mail,
    credential_repository,
    session_repository,
):
    account = account_factory(
        email="reset-user@example.test",
        password="Old-TEST-only-password",
        email_verified=True,
    )

    request_response = client.post(
        "/password/forgot",
        json={"email": account.email},
    )
    assert request_response.status_code == 202

    reset_link = fake_mail.latest_reset_link_for(account.email)
    token = extract_reset_token(reset_link)
    assert token

    old_revision = credential_repository.get_revision(account.id)

    confirm_response = client.post(
        "/password/reset",
        json={
            "token": token,
            "password": "New-TEST-only-password",
            "confirm_password": "New-TEST-only-password",
        },
    )
    assert confirm_response.status_code in (200, 204)

    new_record = credential_repository.get(account.id)
    assert new_record.verifier_revision == old_revision + 1
    assert password_verifier.verify(
        "New-TEST-only-password",
        new_record,
    )
    assert not password_verifier.verify(
        "Old-TEST-only-password",
        new_record,
    )

    assert session_repository.old_sessions_are_revoked(account.id)
~~~

Test này cần fake mail, fake clock, test KDF adapter và session policy. Không lấy token từ database nếu production design chỉ lưu digest; lấy link từ fake mail sink hoặc test-only notification adapter.

## 36. Pseudocode: replay và concurrent confirm

~~~python
from concurrent.futures import ThreadPoolExecutor

def test_reset_token_can_only_be_used_once(
    reset_client,
    valid_reset_link,
):
    token = extract_reset_token(valid_reset_link)

    def confirm(password):
        return reset_client.post(
            "/password/reset",
            json={
                "token": token,
                "password": password,
                "confirm_password": password,
            },
        )

    with ThreadPoolExecutor(max_workers=2) as pool:
        a = pool.submit(confirm, "First-TEST-only-password")
        b = pool.submit(confirm, "Second-TEST-only-password")
        results = [a.result(), b.result()]

    successes = [
        response for response in results
        if response.status_code in (200, 204)
    ]
    assert len(successes) == 1
~~~

Đây mới là kiểm tra khởi đầu. Cần assert thêm:

- Một token record được consume.
- Credential revision tăng đúng một lần.
- Password cuối cùng khớp với đúng request thành công.
- Outbox/notification không có duplicate success ngoài policy.
- Request còn lại không tạo session.
- Chạy test lặp lại nhiều lần và trên DB gần production.

Không dùng sleep để cố tình tạo race. Dùng barrier/latch hoặc test hook để đồng bộ hai request trước điểm consume.

## 37. Functional test matrix tổng hợp

| Nhóm | Case | Expected |
| --- | --- | --- |
| Request | Email account tồn tại | Generic accepted, token/outbox đúng |
| Request | Email không tồn tại | Response giống public contract, không email |
| Request | Account disabled/ineligible | Không lộ trạng thái |
| Input | Email malformed/oversized | Validation, no side effect |
| Input | JSON/body malformed | Safe error, no stack trace |
| Token | Randomness/format | CSPRNG integration, format đúng |
| Token | Purpose mismatch | Rejected |
| Token | Account mismatch | Rejected |
| Token | Expired | Rejected |
| Token | Revoked | Rejected |
| Token | Used | Rejected |
| Token | Wrong environment/tenant | Rejected |
| Token | Guessing attempts | Rate limited |
| Link | GET | Không consume token |
| Link | HEAD/prefetch | Không consume token |
| URL | Host header spoof | Canonical origin |
| URL | Open redirect | Reject destination |
| Browser | Referrer policy | Không gửi token sang origin khác |
| Password | Empty/short/blocked | Reject |
| Password | Confirmation mismatch | Reject |
| Password | Unicode | Consistent input profile |
| Password | Long input | No silent truncation |
| KDF | Target scheme | New verifier theo policy |
| KDF | New salt | Salt mới |
| KDF | Old password | Verify false |
| KDF | New password | Verify true |
| DB | Token consume | Atomic, đúng một row |
| DB | Credential update failure | Rollback token consume |
| DB | Token expiry during KDF | Recheck before commit |
| DB | CAS conflict | No overwrite |
| Concurrency | Two confirms | At most one success |
| Replay | Same token twice | Second rejected |
| Multiple tokens | New token invalidates old | Theo policy |
| Session | Old refresh token | Rejected/revoked theo policy |
| Session | Old access token | Enforced revocation/expiry policy |
| MFA | Reset password | MFA factors preserved |
| MFA | MFA recovery | Separate approved flow |
| Email | Outbox commit | Send only after commit |
| Email | Provider timeout | Idempotent retry |
| Email | Notification content | No password/hash/token |
| Audit | Reset committed | Event đúng semantics |
| Logs | Application/APM/SQL | No secrets |
| Failure | DB/KMS/KDF unavailable | Fail closed |
| Multi-region | Replica stale | No stale token/password acceptance |
| UX | Expired link | Safe guidance for new request |
| E2E | Full user journey | New password can login |
| Load | Reset burst | Rate limit and bounded resources |

## 38. Những anti-pattern khi kiểm thử reset flow

| Anti-pattern | Vì sao sai | Cách tốt hơn |
| --- | --- | --- |
| Chỉ test HTTP 200 | Không chứng minh DB/token/session state đúng | Assert state và side effects |
| Test account tồn tại bằng response khác | Tạo account enumeration | Public response chung |
| GET link tự consume token | Email scanner có thể phá link | Consume ở confirm POST |
| Token không có purpose | Có thể bị dùng ở endpoint khác | Purpose-bound token |
| Token expiry dựa client clock | Client có thể điều chỉnh | Server-side clock |
| Token check rồi update không atomic | Race và replay | Conditional update/transaction |
| Consume token trước, update password sau ngoài transaction | Có thể mất token nhưng không đổi password | Atomic protocol |
| Update password trước, consume sau | Token có thể replay | Atomic protocol |
| Không test concurrent requests | Bỏ sót double-spend | Barrier/latch race tests |
| Token trong access logs | Bearer secret bị sao chép | Query redaction/no capture |
| Host header tạo email link | Reset link có thể trỏ sang attacker | Canonical origin |
| Email provider lỗi làm tạo token mới vô hạn | Email flood | Outbox/idempotency |
| Gửi email success trước commit | Thông báo sai | Publish after commit |
| Reset tự tắt MFA | Recovery bypass | Separate assurance flow |
| Không revoke sessions theo policy | Kẻ chiếm account giữ session cũ | Version/revocation tests |
| Password reset dùng KDF yếu | Tạo đường lưu password yếu | Target policy chung |
| Test dùng production credential dump | Lộ thêm bí mật | Synthetic fixtures |
| Assert failure in toàn record | Hash/token xuất hiện trong CI | Error code/ID only |
| Test chỉ một region | Bỏ sót stale reads | Multi-region consistency tests |
| Dựa unit test logger | APM/ORM/proxy chưa kiểm tra | End-to-end sentinel |
| Sleep thật để test expiry | Flaky và chậm | Fake clock |
| Random delay để test race | Không ổn định | Barrier/latch |
| Retry POST vô điều kiện | Side effects trùng | Idempotency/reconcile |
| Không test rollback | Trạng thái nửa vời | Failure injection |

## 39. Bài tập tình huống

Một ứng dụng dùng Argon2id cho password mới và giữ bcrypt cho một số account legacy. Reset qua email có token TTL 15 phút. Một người dùng yêu cầu reset hai lần trong vòng một phút. Trong lúc đó, email provider bị timeout và hai browser tabs cùng gửi password mới.

Dữ liệu giả:

- Request 1 tạo token T1.
- Request 2 tạo token T2.
- Policy quy định token mới nhất revoke token trước.
- T1 email đã gửi thành công.
- T2 email gửi timeout nhưng outbox còn pending.
- Hai POST confirm với T2 tới hai auth instances gần như đồng thời.
- Instance A đọc primary; instance B vừa đọc replica chưa cập nhật.

### Câu hỏi 1. T1 có được chấp nhận không?

**Gợi ý:** Không, nếu policy single-active-token đã revoke T1 khi tạo T2. Phải kiểm tra trạng thái ở nguồn có thẩm quyền.

### Câu hỏi 2. Email T2 timeout có đồng nghĩa token đã mất?

**Gợi ý:** Không. Outbox/provider state có thể chưa rõ; cần idempotent retry và không tạo token/email vô hạn.

### Câu hỏi 3. Hai confirm T2 có thể cùng thành công không?

**Gợi ý:** Không. Atomic consume/transaction/CAS phải đảm bảo tối đa một request thành công.

### Câu hỏi 4. Có nên tin replica B đang báo T2 unused?

**Gợi ý:** Không nếu replica có thể stale. Token consume phải thực hiện tại authoritative write path hoặc consistency guarantee tương đương.

### Câu hỏi 5. Nếu KDF Argon2id đã tính xong nhưng token hết hạn trước commit?

**Gợi ý:** Recheck expiry trong transaction; không commit password update hoặc consume token sai trạng thái.

### Câu hỏi 6. Reset thành công có cần thu hồi session không?

**Gợi ý:** Theo policy đã định nghĩa. Nếu yêu cầu, tăng revocation epoch hoặc invalidate refresh sessions và test trên các regions.

### Câu hỏi 7. Có thể reset password và tắt MFA cùng lúc vì user đã có email link không?

**Gợi ý:** Không tự động. MFA recovery cần flow và assurance riêng.

### Câu hỏi 8. Những dữ liệu nào được phép xuất hiện trong audit?

**Gợi ý:** Event type, account reference hạn quyền, credential revision, outcome, timestamp và request ID; không password, token, hash hoặc pepper.

## 40. Câu hỏi tự kiểm tra

**1. Vì sao reset flow cần state machine?**  
Để xác định trạng thái, chuyển trạng thái và side effects hợp lệ; tránh chỉ kiểm tra status code.

**2. Vì sao response reset request cần chung cho account tồn tại và không tồn tại?**  
Để giảm account enumeration qua API.

**3. Token reset cần những thuộc tính nào?**  
Entropy cao, purpose binding, account binding, expiry, single-use và storage/transport an toàn.

**4. GET reset link có nên consume token không?**  
Thông thường không, vì email scanners và link previews có thể tự động mở GET.

**5. Vì sao token consume và password update phải atomic?**  
Để tránh token bị mất mà password không đổi hoặc password đổi nhưng token vẫn replay được.

**6. KDF nên chạy trong transaction dài không?**  
Thường không; tính verifier trước transaction rồi recheck token/revision và commit nguyên tử.

**7. Reset password có tự động reset MFA không?**  
Không. MFA recovery là quyền nhạy cảm và cần policy/flow riêng.

**8. Vì sao cần kiểm tra host header khi tạo reset URL?**  
Để attacker không khiến email gửi link reset tới domain của họ.

**9. Vì sao token không nên xuất hiện trong access logs?**  
Token là bearer secret; ai lấy được có thể dùng trong TTL còn lại.

**10. Rate limit reset request cần tránh điều gì?**  
Không tạo account enumeration hoặc cho attacker khóa recovery của nạn nhân.

**11. Rehash có phải password reset không?**  
Không. Rehash thay verifier cho cùng password đã xác minh; reset đặt secret mới.

**12. Vì sao phải test concurrency trên DB gần production?**  
Locking/isolation khác nhau giữa engines; test in-memory có thể bỏ sót race.

**13. Email provider timeout có nghĩa rollback credential không?**  
Không nhất thiết. Outbox và credential transaction có lifecycle riêng; retry phải idempotent.

**14. Vì sao không lưu plaintext password để rehash sau?**  
Tạo thêm nơi lưu secret và kéo dài exposure; rehash cần candidate đã xác minh trong flow an toàn.

**15. Khi replica stale báo token chưa dùng, có thể tin không?**  
Không nếu chưa có consistency guarantee; consume phải ở authoritative store.

**16. Reset flow cần kiểm tra log gì?**  
Không có password, token, verifier, salt, pepper, OTP, session token hoặc full reset URL trong các sinks.

## Ghi nhớ cốt lõi

**Test reset flow phải chứng minh toàn bộ quy trình recovery an toàn, không chỉ endpoint trả thành công.** Kiểm tra request privacy, token entropy/purpose/TTL/single-use, GET không tiêu thụ token, canonical URL, password policy và KDF target. Token consume, password verifier update và security version cần một transaction hoặc protocol tương đương để chống replay/race; recheck expiry và revision ngay trước commit. Sau reset, áp dụng session revocation, MFA boundaries và notification theo policy. Test cả email provider/DB/KMS failures, retry, concurrency, multi-region stale reads, CSRF, host-header injection và secret leakage. Dùng **fake clock, fake mail, synthetic accounts, test KDF adapter và authoritative database fixtures**; không đưa password, reset token, hash, salt hay pepper vào logs/CI. Một reset flow đáng tin cậy là flow trong đó **chỉ một request hợp lệ có thể thay credential, mọi trạng thái thất bại không tạo quyền ngoài ý muốn và người dùng có thể đăng nhập bằng password mới theo đúng policy**.

## Tài liệu tham khảo

- [OWASP Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html) — reset tokens, expiry, response privacy và reset flow.
- [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html) — Argon2id, bcrypt, scrypt, PBKDF2, salt, pepper và work factor.
- [OWASP Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html) — authentication, rate limiting, MFA và account enumeration.
- [OWASP Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html) — session lifecycle, token protection và invalidation.
- [OWASP Cross-Site Request Forgery Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html) — CSRF protection cho browser flows.
- [OWASP Unvalidated Redirects and Forwards Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Unvalidated_Redirects_and_Forwards_Cheat_Sheet.html) — kiểm soát redirect destinations.
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html) — tránh log passwords, tokens và dữ liệu nhạy cảm.
- [RFC 9106 — Argon2 Memory-Hard Function](https://www.rfc-editor.org/rfc/rfc9106) — Argon2id và tham số password KDF.
- [RFC 7914 — scrypt Password-Based Key Derivation Function](https://www.rfc-editor.org/rfc/rfc7914) — scrypt parameters.
- [RFC 8018 — PKCS #5 Password-Based Cryptography](https://www.rfc-editor.org/rfc/rfc8018) — PBKDF2-HMAC.
- [Python secrets module](https://docs.python.org/3/library/secrets.html) — sinh token ngẫu nhiên an toàn cho authentication.
- [pytest documentation](https://docs.pytest.org/en/stable/) — fixtures, parametrization và functional tests.
- [OWASP ASVS](https://owasp.org/www-project-application-security-verification-standard/) — yêu cầu kiểm chứng bảo mật ứng dụng theo mức độ.
- [NIST SP 800-63B — Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html) — authenticator, recovery và xác thực.
