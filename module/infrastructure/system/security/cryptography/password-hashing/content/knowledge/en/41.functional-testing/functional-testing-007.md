# Test đổi mật khẩu: kiểm thử chức năng và bảo mật cho password change

## 1. Mục tiêu của chức năng đổi mật khẩu

**Đổi mật khẩu (password change)** là luồng đã xác thực, cho phép người dùng thay password hiện tại bằng một bí mật mới. Hệ thống phải xác minh người yêu cầu có quyền thay đổi credential, kiểm tra password mới theo policy, tạo password verifier bằng KDF được phê duyệt và cập nhật trạng thái xác thực một cách nhất quán.

Trong module **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING**, chức năng này liên quan trực tiếp đến:

- **Argon2id, bcrypt, scrypt hoặc PBKDF2** để tạo và xác minh password verifier.
- **Salt ngẫu nhiên riêng** cho mỗi verifier mới.
- **Work factor** được benchmark và lưu trong định dạng hash.
- Unicode normalization/encoding và giới hạn đầu vào của thư viện.
- Pepper (nếu sử dụng) được quản lý ngoài database.
- Nâng cấp verifier legacy và thu hồi session/token sau khi thay password.

Một chức năng đổi password có thể trả HTTP 200 nhưng vẫn không an toàn nếu nó lưu plaintext, bỏ qua current password, ghi đè một lần reset vừa diễn ra hoặc để session cũ tiếp tục truy cập trái policy. Vì vậy, kiểm thử phải xác nhận **hành vi quan sát được và trạng thái bảo mật cuối cùng**, không chỉ kiểm tra response thành công.

> **Nguyên tắc:** Chỉ đổi credential sau khi xác minh quyền yêu cầu; chỉ lưu verifier mới được tạo bằng policy hiện hành; khi có lỗi phải giữ trạng thái nhất quán; và áp dụng session revocation theo chính sách đã công bố.

## 2. Phạm vi và ranh giới của bài kiểm thử

Một bài test password change nên xem xét toàn bộ đường đi:

~~~mermaid
flowchart TD
    A["Authenticated request"] --> B["CSRF / session / rate-limit checks"]
    B --> C["Resolve account from trusted identity"]
    C --> D["Load credential and auth version"]
    D --> E["Verify current password or step-up"]
    E --> F{"Current proof valid?"}
    F -->|"No"| X["Reject; credential unchanged"]
    F -->|"Yes"| G["Validate new password policy"]
    G --> H{"New password allowed?"}
    H -->|"No"| Y["Reject; credential unchanged"]
    H -->|"Yes"| I["Hash with current KDF policy + fresh salt"]
    I --> J["CAS/transaction credential update"]
    J --> K{"Commit successful?"}
    K -->|"No"| Z["Resolve conflict; no stale overwrite"]
    K -->|"Yes"| L["Revoke/rotate sessions as policy requires"]
    L --> M["Audit event + notification"]
    M --> N["Return success"]
~~~

### Trong phạm vi

- API/UI đổi password cho account đã đăng nhập.
- Xác minh password hiện tại, re-authentication hoặc step-up.
- Kiểm tra password mới và chính sách breached-password.
- Tạo, lưu và xác minh password verifier.
- Race condition giữa password change, reset và rehash.
- Session, refresh token, JWT và thông báo bảo mật.
- Rate limit, CSRF, replay, error handling và audit.
- Khả năng hoạt động với verifier legacy còn được hỗ trợ.

Password reset không có session hợp lệ, đăng ký tài khoản và MFA enrollment là các luồng riêng. Tuy vậy, cần kiểm thử tương tác của chúng với password change vì reset/change có thể xảy ra đồng thời và cùng sửa credential.

## 3. Phân biệt unit, integration, API và end-to-end test

| Loại test | Thành phần | Ví dụ |
| --- | --- | --- |
| **Unit test** | Hàm validation, policy, password encoder adapter | Password mới đạt/không đạt policy; needs-rehash |
| **Integration test** | KDF thật, repository, transaction, session store | Hash mới verify được; CAS không ghi đè |
| **API/contract test** | HTTP endpoint, auth middleware, schema | Thiếu current password, CSRF sai, response lỗi chung |
| **End-to-end test** | Trình duyệt và các dịch vụ cần thiết | Người dùng đổi password rồi đăng nhập lại bằng password mới |
| **Security regression test** | Abuse và race condition | IDOR, replay, brute force, stale session |
| **Operational test** | Timeout, retry, dependency outage | DB commit không rõ, session revoke backlog |

Không mock toàn bộ KDF trong mọi test. Unit test có thể mock adapter để kiểm tra nhánh logic, nhưng cần integration test với **thư viện password hashing thật** để xác minh format, salt, cost, encoding và hành vi verify.

Ngược lại, không cần chạy KDF cost production cho hàng nghìn lần trong unit suite. Dùng test parameters có kiểm soát trong integration test, đồng thời có một tập kiểm thử cấu hình gần production để phát hiện sai lệch hiệu năng và compatibility.

## 4. Xác định hợp đồng API trước khi viết test

Ví dụ một endpoint:

~~~http
POST /v1/me/password
Authorization: Bearer <session-access-token>
Content-Type: application/json
X-CSRF-Token: <csrf-token-if-cookie-auth>

{
  "current_password": "old-password-from-test-fixture",
  "new_password": "new-password-from-test-fixture"
}
~~~

Đây là ví dụ hợp đồng, không bắt buộc mọi ứng dụng dùng cùng đường dẫn hoặc token scheme. Hợp đồng cần xác định:

- Account được lấy từ **session/identity đã xác minh**, không tin user ID do client gửi.
- Có cần current password, MFA hoặc step-up theo risk không?
- Quy tắc password mới, giới hạn byte và Unicode policy.
- HTTP status/error code cho success, validation, re-auth, rate limit và dependency failure.
- Session nào bị revoke hoặc giữ lại sau khi đổi?
- Có yêu cầu notification, audit và idempotency không?
- Response có tiết lộ account tồn tại, password đúng/sai hoặc policy nội bộ quá chi tiết không?

Nếu endpoint cho phép body chứa user ID, backend phải bỏ qua hoặc xác minh chặt rằng nó trùng với principal đã xác thực. Test thay user ID sang account khác phải **không thể đổi password của nạn nhân**. Đây là kiểm thử IDOR/authorization, không chỉ validation.

## 5. Bộ dữ liệu test an toàn

Tạo account và credential giả trong database test riêng:

| Fixture | Mục đích |
| --- | --- |
| Account active, verifier hiện hành | Happy path |
| Account có verifier bcrypt/PBKDF2 legacy | Kiểm tra tương thích và nâng cấp |
| Account bị locked/disabled/suspended | Kiểm tra state policy |
| Account có nhiều session | Kiểm tra revocation |
| Account có MFA bật | Kiểm tra step-up |
| Account không có MFA | Kiểm tra policy fallback |
| Hai account khác nhau | Kiểm tra IDOR/cross-account |
| Account có reset đang diễn ra | Kiểm tra race với password reset |
| Password test bị denylist | Kiểm tra breached/common password |

**Không dùng password thật của nhân viên hoặc người dùng**, không copy verifier production vào fixture và không đưa bí mật test vào log/CI artifact. Dùng secret giả chỉ trong môi trường test, với quyền database và retention giới hạn.

Chọn password test có chủ đích: đủ dài, Unicode, ký tự đặc biệt, quá ngắn, trong denylist giả lập, giống current password, nhiều byte UTF-8 hơn số ký tự hiển thị, gần giới hạn input và vượt giới hạn rõ ràng.

Không ghi literal password vào tên test, assertion message, snapshot hoặc report công khai. Có thể dùng fixture tạo runtime và redaction cho test output.

## 6. Happy path: đổi password thành công

**Given:** người dùng đã đăng nhập, account active, current password hợp lệ và password mới đạt policy.

**When:** gửi request đổi password hợp lệ.

**Then:** hệ thống phải:

1. Xác minh principal và current password/step-up.
2. Kiểm tra password mới theo policy.
3. Tạo verifier mới bằng writer KDF policy.
4. Dùng **salt mới ngẫu nhiên** cho verifier mới.
5. Lưu scheme/version/cost/salt/derived key trong format được hỗ trợ.
6. Cập nhật credential revision và auth version theo session policy.
7. Thu hồi hoặc giữ session theo thiết kế.
8. Ghi audit event không chứa bí mật.
9. Trả response thành công không chứa verifier.

### Những assertion quan trọng

- Password mới verify thành công với verifier vừa lưu.
- Password cũ không còn verify thành công với verifier mới.
- Verifier mới khác verifier cũ.
- Salt mới khác salt cũ trong fixture test.
- Database không lưu password plaintext.
- Response không chứa password, salt, derived key hoặc full encoded hash.
- Audit event được tạo đúng một lần cho một lần commit thành công.

**Không chỉ assert HTTP 200.** Cần đọc trạng thái authoritative trong database test và xác minh bằng API password verifier.

## 7. Current password sai hoặc thiếu

| Trường hợp | Kết quả mong đợi |
| --- | --- |
| Current password sai | Từ chối, không thay verifier |
| Thiếu current password khi policy yêu cầu | Validation/re-auth failure |
| Current password là chuỗi rỗng | Từ chối |
| Current password sai encoding | Từ chối an toàn, không crash |
| Current password vượt giới hạn input | Từ chối trước KDF theo policy |
| Session không còn hợp lệ | Từ chối trước khi thay credential |
| Account đã disabled/suspended | Không cho thay đổi theo luồng thường |
| Step-up/MFA bắt buộc nhưng chưa hoàn tất | Không commit password mới |

Khi current password sai:

- password verifier phải giữ nguyên.
- verifier revision và auth version không tăng.
- Không revoke session như thể password đã đổi thành công, trừ policy bảo vệ riêng sau nhiều lần thất bại.
- Không gửi thông báo “password đã đổi”.
- Có event thất bại đã redact và rate limit.

### Kiểm tra không có side effect

Một test tốt chụp trạng thái trước request, gửi request sai, rồi so sánh sau request:

~~~text
before = {
  verifier,
  verifier_revision,
  auth_version,
  credential_state,
  session_ids
}

send_change(current_password="wrong", new_password=valid_new)

after = read_authoritative_state()
assert after.verifier == before.verifier
assert after.verifier_revision == before.verifier_revision
assert after.auth_version == before.auth_version
assert after.credential_state == before.credential_state
~~~

Nếu hệ thống cố tình tăng counter chống brute force, hãy assert riêng counter đó và bảo đảm nó không bị nhầm là password change.

## 8. Kiểm thử password policy của mật khẩu mới

Password policy có thể bao gồm độ dài tối thiểu/tối đa, denylist, password reuse, Unicode handling và giới hạn input. Test nên xác minh **cả ranh giới hợp lệ và không hợp lệ**.

| Input test | Assertion |
| --- | --- |
| Đúng ngưỡng tối thiểu | Hợp lệ nếu các điều kiện khác đạt |
| Dưới ngưỡng tối thiểu | Từ chối |
| Đúng ngưỡng tối đa | Xử lý theo policy |
| Vượt ngưỡng tối đa | Từ chối có kiểm soát, không truncate |
| Password phổ biến/bị breach | Từ chối nếu policy denylist yêu cầu |
| Password mới trùng current | Từ chối nếu policy cấm reuse |
| Password có khoảng trắng đầu/cuối | Không tự trim trừ khi policy được định nghĩa |
| Password Unicode | Encoding/normalization nhất quán |
| Password có NUL/control character | Xử lý theo contract, không cắt ngầm |
| Password quá nhiều byte UTF-8 | Từ chối theo byte limit đã công bố |

Không giả định “mật khẩu phải có chữ hoa, số và ký tự đặc biệt” là quy tắc bắt buộc cho mọi sản phẩm. Test phải phản ánh **policy được tổ chức chọn**, không tự bịa một policy riêng trong test.

### Không âm thầm sửa mật khẩu đầu vào

Không tự lowercase, trim, cắt chuỗi hoặc normalize password mà không có quy tắc versioned. Nếu ứng dụng sử dụng Unicode normalization, quy tắc phải áp dụng nhất quán cho registration, login, change và reset; test các chuỗi có dạng Unicode tương đương để xác minh hành vi.

## 9. Unicode, encoding và byte length

Một password hiển thị một số ký tự có thể có số byte UTF-8 khác nhau. Ví dụ một chữ cái có dấu có thể được biểu diễn bằng một code point dựng sẵn hoặc ký tự gốc cộng combining mark.

Test cần xác minh:

- Input đi qua HTTP parser và backend không bị đổi encoding.
- Quy tắc normalization (nếu có) được version hóa và áp dụng nhất quán.
- Mật khẩu mới được hash từ đúng byte sequence theo policy.
- Login bằng biểu diễn được policy hỗ trợ sẽ verify như mong đợi.
- Không truncate theo số byte rồi vô tình biến hai password khác nhau thành cùng một chuỗi.
- Error response không echo password hoặc raw bytes.

### bcrypt và giới hạn input

Một số triển khai bcrypt có giới hạn xử lý password ở **72 byte**; hành vi với input dài có thể khác nhau theo thư viện/version (từ từ chối tới cắt ngầm hoặc quy tắc tương thích riêng). Test cần:

1. Xác định behavior chính xác của thư viện đang dùng.
2. Test ở ranh giới 71/72/73 byte UTF-8 và các chuỗi đa byte.
3. Không cho phép silent truncation tạo ra password tương đương ngoài ý muốn.
4. Nếu migration khỏi bcrypt, giữ compatibility policy được thẩm định cho verifier cũ.

Không áp giới hạn 72 byte cho Argon2id, scrypt hay PBKDF2 theo kiểu suy diễn; mỗi implementation có giới hạn riêng và phải kiểm tra tài liệu thư viện.

## 10. Kiểm thử password KDF và verifier mới

Test password change cần chứng minh verifier mới được tạo đúng, chứ không chỉ có một chuỗi trông giống hash.

| Kiểm tra | Kết quả mong đợi |
| --- | --- |
| Scheme | Đúng writer policy được cấu hình |
| Version/format | Parser của hệ thống đọc lại được |
| Salt | Salt mới được sinh bằng CSPRNG và có độ dài theo policy |
| Work factor | Đúng cost hiện hành, nằm trong allowlist |
| Derived key | Verify được password mới |
| Current password | Không còn verify với verifier mới |
| Hai lần đổi cùng password | Salt/verifier khác nhau theo lần tạo |
| Pepper (nếu có) | Không xuất hiện trong DB/log; key lookup đúng version |
| Error khi KDF hash | Không lưu hash rỗng/plaintext; không báo thành công |

### Không assert hash có chuỗi cố định

Do salt ngẫu nhiên, hai lần hash cùng password thường tạo verifier khác nhau. Test không nên so sánh với một hash hardcode, trừ khi đang kiểm tra parser/known vector của primitive trong một test mật mã riêng.

Đối với chức năng, assertion phù hợp là:

~~~python
new_verifier = password_hasher.hash(new_password)
assert password_hasher.verify(new_verifier, new_password)
assert not password_hasher.verify(new_verifier, old_password)
assert new_verifier != old_verifier
~~~

Tên API trong ví dụ là pseudocode; dùng đúng thư viện encoder của ứng dụng. **Không tự viết password KDF** để làm test pass.

## 11. Kiểm thử nâng cấp verifier legacy khi đổi password

Người dùng có thể đang dùng verifier legacy, nhưng khi họ đặt password mới, hệ thống nên tạo verifier bằng writer policy hiện hành.

Fixture có thể gồm bcrypt cost cũ còn được hỗ trợ, PBKDF2 iteration count cũ, scrypt parameter set cũ, Argon2id parameter set thấp hơn target và format không còn trong allowlist.

Khi password change thành công:

- Password mới phải dùng **scheme/cost writer hiện hành**.
- Không cần giữ thuật toán legacy chỉ vì verifier cũ dùng nó.
- Không được chỉ sửa metadata cost trong DB.
- Nếu password hiện tại không thể verify vì format đã bị loại bỏ, dùng recovery/reset được xác minh; không fallback sang hash nhanh.
- Nếu writer KDF không khả dụng, không commit password plaintext hoặc hash không hợp lệ.

### Phân biệt rehash và password change

Password change thay bí mật người dùng chọn. Opportunistic rehash sau login giữ nguyên bí mật nhưng thay cách lưu. Cả hai cần CAS, song session policy và audit reason có thể khác nhau.

Không được để rehash request chạy chậm ghi đè password mới vừa được đổi. Ngược lại, password change cũng không được ghi đè một reset mới hơn.

## 12. Kiểm thử current password và new password giống nhau

Nếu policy cấm tái sử dụng password hiện tại, test:

- New password đúng bằng current password → từ chối.
- New password khác về chữ hoa/thường → xử lý theo exact password bytes, không tự case-fold.
- New password chỉ khác khoảng trắng → theo policy, không tự trim.
- New password Unicode tương đương sau normalization → theo normalization policy version.
- New password giống một password trong history nếu sản phẩm có policy history → từ chối theo đúng phạm vi history.

Password history không phải yêu cầu phổ quát cho mọi sản phẩm. Nếu áp dụng, cần lưu verifier theo cách an toàn và hiểu rằng kiểm tra reuse phải có plaintext mới vừa được người dùng gửi; không lưu danh sách password plaintext để so sánh.

## 13. Authorization: người dùng chỉ đổi được password của chính mình

Kiểm thử các trường hợp:

1. User A gọi endpoint với session của A → chỉ credential A có thể đổi.
2. User A gửi user ID của B trong body → không được đổi B.
3. User A sửa path parameter thành B → bị từ chối.
4. Session hết hạn/revoked → không được đổi password.
5. Access token của account disabled/suspended → không được dùng luồng thường.
6. Support/admin không được đổi password người khác nếu không qua quy trình delegated reset được phê duyệt.

Nếu có chức năng admin reset, đó là **một quyền nghiệp vụ riêng**, cần audit actor, reason, approval và thông báo cho chủ tài khoản. Không tái sử dụng endpoint “đổi password của tôi” bằng cách cho phép client chọn account ID.

## 14. Re-authentication, MFA và step-up

Tùy mức rủi ro, password change có thể yêu cầu current password, MFA, passkey hoặc re-authentication gần đây. Test phải khớp chính sách:

| Trạng thái | Kết quả mong đợi |
| --- | --- |
| Current password hợp lệ, không cần step-up theo policy | Được tiếp tục |
| Current password sai | Từ chối |
| MFA bắt buộc nhưng thiếu challenge | Không commit |
| MFA sai hoặc hết hạn | Không commit; ghi event phù hợp |
| Step-up thành công nhưng session đã bị revoke | Từ chối |
| Re-authentication quá cũ | Yêu cầu xác minh lại |
| Account có risk flag/high-risk change | Yêu cầu step-up theo policy |

Không log OTP, seed, recovery code hoặc private key. Chỉ ghi factor type, challenge ID và outcome.

## 15. CSRF, replay và request integrity

Nếu endpoint dùng cookie session, cần kiểm thử CSRF:

- Thiếu CSRF token → từ chối.
- CSRF token không hợp lệ → từ chối.
- Origin/Referer không được chấp nhận theo policy → từ chối.
- SameSite cookie không thay thế mọi kiểm tra CSRF trong mọi kiến trúc.

Nếu dùng bearer token trong Authorization header, threat model khác nhưng vẫn phải bảo vệ XSS, token storage và origin. Không áp CSRF test máy móc mà bỏ qua cơ chế xác thực thực tế.

### Replay

Password change không nên cho phép một request cũ bị replay vô hạn. Xác định cách hệ thống xử lý:

- Session/auth version thay đổi sau khi password đổi.
- Re-auth proof/challenge có TTL và purpose binding.
- Request retry sau timeout không tạo nhiều audit event hoặc gửi nhiều notification.
- Idempotency key (nếu có) được ràng buộc với principal và payload digest an toàn, không lưu plaintext password.

Không lưu password mới trong idempotency store hoặc event queue để hỗ trợ retry. Nếu client không biết commit có thành công hay không, phải đọc trạng thái authoritative hoặc dùng protocol trả kết quả phù hợp, không thử gửi password qua log.

## 16. Rate limiting và brute-force protection

Password change có thể bị lạm dụng để thử current password hoặc gây tải KDF. Cần test limiter ở các chiều phù hợp:

- Account/principal đã pseudonymized.
- IP/source từ proxy chain đáng tin.
- Cặp account-source.
- Tenant và toàn hệ thống.
- MFA challenge và recovery path liên quan.

Test:

- Vượt quota current-password failures → bị throttle theo policy.
- Request bị rate limit **trước KDF** không bị tính là password mismatch.
- Retry sau thời gian quota phù hợp được xử lý lại.
- Một IP chung NAT không khiến mọi người dùng hợp lệ bị khóa vô thời hạn.
- Không thể thay đổi X-Forwarded-For tự gửi để né limiter.
- Rate limit không tiết lộ account existence.

Không đặt một ngưỡng cố định trong bài test như chuẩn toàn cầu. Dùng cấu hình policy của ứng dụng và kiểm thử boundary trước/sau ngưỡng.

## 17. Transaction, CAS và cập nhật credential

Một password change thường cập nhật nhiều trường: password verifier, verifier revision, auth version, password changed timestamp, credential state và audit/outbox event.

SQL minh họa:

~~~sql
UPDATE identity.credentials
SET password_verifier = :new_verifier,
    verifier_revision = verifier_revision + 1,
    auth_version = auth_version + 1,
    password_changed_at = CURRENT_TIMESTAMP,
    updated_at = CURRENT_TIMESTAMP
WHERE user_id = :authenticated_user_id
  AND verifier_revision = :observed_verifier_revision
  AND auth_version = :observed_auth_version
  AND credential_state = 'ACTIVE';
~~~

Đây là pseudocode; schema và transaction thực tế có thể khác. Ứng dụng phải kiểm tra row count. Nếu 0 dòng, credential đã đổi, account state thay đổi hoặc request cũ không còn hợp lệ.

### Vì sao CAS quan trọng?

~~~text
T0: Password change đọc verifier revision=12 và auth_version=5.
T1: Một luồng password reset hoàn tất, ghi verifier mới,
    revision=13 và auth_version=6.
T2: Password change cũ đã verify current password, tạo verifier mới.
T3: UPDATE không có CAS có thể ghi đè password reset vừa xong.
~~~

Test race phải xác minh password reset mới hơn không bị ghi đè bởi request password change cũ. Nếu CAS conflict, không retry write mù; đọc lại state và yêu cầu xác thực lại nếu cần.

## 18. Session revocation sau khi đổi password

Policy cần xác định:

- Thu hồi **tất cả session** hay giữ session vừa thực hiện password change?
- Refresh token family nào bị revoke?
- Có gửi thông báo bảo mật tới các session/thiết bị khác không?
- Access JWT tự chứa còn hiệu lực tới khi nào?
- Có tăng auth version hoặc dùng introspection/denylist không?

Test nên đăng nhập trên browser A và browser B, đổi password thành công trên A, rồi kiểm tra B bị revoke hoặc buộc re-auth theo policy. Kiểm tra refresh token cũ không cấp token mới; kiểm tra access JWT cũ theo TTL/introspection/revocation design thực tế.

**Không giả định xóa refresh token làm JWT access token đang phát hành mất hiệu lực ngay.** Nếu resource server không kiểm tra auth version hoặc revocation, access token tự chứa có thể còn dùng được tới expiry.

## 19. Audit và notification

Sau password change thành công, hệ thống có thể tạo event như credential.password_changed. Event nên chứa account reference có kiểm soát, thời điểm, request ID, service, actor type, outcome, policy version, session revocation result hoặc outbox event ID.

Không ghi current/new password, full password verifier, salt, derived key, pepper, reset token, access/refresh token, MFA OTP hoặc request body đầy đủ.

### Test audit

- Thành công → có đúng một event sau commit.
- Current password sai → không có event password_changed.
- DB rollback → không có audit event thành công giả.
- Notification failure → credential state vẫn nhất quán; event được retry theo thiết kế.
- Retry cùng request → không gửi nhiều notification nếu operation đã commit.

Thông báo nên gửi tới kênh đã đăng ký phù hợp, không chứa password hoặc verifier. Nếu email notification service lỗi, không rollback password change đã commit chỉ vì email không gửi được; cần durable event/outbox và alert.

## 20. Lỗi dependency và fail-closed behavior

| Dependency/lỗi | Hành vi mong đợi |
| --- | --- |
| KDF verify không khả dụng | Không xác nhận current password; không đổi credential |
| KDF hash new password lỗi | Không lưu plaintext/hash rỗng; không báo success |
| DB lookup timeout | Không đổi password |
| DB commit rollback | Credential giữ trạng thái cũ |
| Commit outcome không rõ do timeout | Đọc lại authoritative state trước retry |
| Session store lỗi | Theo policy fail closed/đánh dấu revoke pending; không báo đã revoke hoàn tất |
| KMS/pepper unavailable | Không fallback bỏ pepper; không đổi credential nếu pipeline cần key |
| Breached-password service lỗi | Theo policy rõ: fail closed hoặc degraded mode đã phê duyệt; không âm thầm bỏ kiểm tra |
| Audit/outbox write lỗi | Nếu audit bắt buộc cùng transaction thì rollback; nếu outbox được thiết kế, đảm bảo commit nguyên tử |
| Notification provider lỗi | Giữ trạng thái credential đã commit và retry notification an toàn |

Không phân loại lỗi hạ tầng thành “current password sai”. Response công khai có thể chung để tránh enumeration, nhưng telemetry nội bộ cần error class riêng.

## 21. Timing và thông tin rò rỉ

Không nên viết test yêu cầu mọi response mất chính xác cùng số mili giây. Timing phụ thuộc DB, CPU, KDF, queue và network; assertion tuyệt đối dễ flaky.

Thay vào đó, kiểm thử:

- Không trả response khác nhau để lộ account existence.
- Không bỏ qua KDF ở nhánh dễ làm lộ thông tin rõ rệt nếu threat model yêu cầu dummy verification.
- Không có khác biệt lớn do lỗi ứng dụng như trả sớm trước khi kiểm tra session ở một nhánh.
- KDF cost/format ngoài allowlist bị từ chối trước khi tiêu tốn tài nguyên không giới hạn.
- Không dùng delay ngẫu nhiên như biện pháp duy nhất chống timing.

Đối với password change đã xác thực, endpoint vẫn cần hạn chế tiết lộ trạng thái account khác. Không cho phép user A dùng phản hồi lỗi để suy ra verifier hoặc trạng thái của user B.

## 22. Kiểm thử thông báo lỗi và response contract

| Trường hợp | Ví dụ response contract | Điều không được lộ |
| --- | --- | --- |
| Thành công | 200 hoặc 204 | Verifier, salt, password |
| Current password sai | Error code chung cho xác minh thất bại | Account khác có tồn tại hay không |
| Password mới không đạt policy | 400 với mã/field phù hợp | Danh sách mật khẩu nội bộ nhạy cảm |
| Re-auth/MFA cần thiết | 403/challenge contract đã định nghĩa | MFA seed/OTP |
| CSRF thất bại | 403 | Cookie/session token |
| Rate limit | 429 và retry policy nếu phù hợp | Trạng thái account |
| Dependency unavailable | 5xx phù hợp | Stack trace, SQL params, secret |
| CAS conflict | Response yêu cầu xác thực lại/thử lại an toàn | Verifier hoặc auth version nội bộ |

Không echo nguyên văn password mới trong validation response. Không trả raw exception hoặc câu SQL. Test response headers/cookies cũng phải bảo đảm không vô tình gửi credential mới hoặc session cũ sai policy.

## 23. Python minh họa: unit test cho policy và password change service

Ví dụ dùng pytest và các interface giả định. Nó minh họa **hợp đồng kiểm thử**, không phải thư viện hashing tự triển khai. Trong dự án thật, inject encoder/hasher đã được phê duyệt.

~~~python
from dataclasses import dataclass


@dataclass
class Credential:
    verifier: str
    verifier_revision: int
    auth_version: int
    state: str = "ACTIVE"


class CurrentPasswordInvalid(Exception):
    pass


class PasswordPolicyRejected(Exception):
    pass


def change_password(
    *,
    credential,
    current_password,
    new_password,
    hasher,
    policy,
    repository,
    account_id,
):
    if credential.state != "ACTIVE":
        raise PermissionError("Account cannot change password")

    if not hasher.verify(credential.verifier, current_password):
        raise CurrentPasswordInvalid()

    policy.validate(new_password)
    new_verifier = hasher.hash(new_password)

    updated = repository.compare_and_swap(
        account_id=account_id,
        expected_verifier_revision=credential.verifier_revision,
        expected_auth_version=credential.auth_version,
        new_verifier=new_verifier,
    )
    if not updated:
        raise RuntimeError("Credential changed; re-authentication required")

    return new_verifier


def test_success_changes_verifier_and_preserves_only_new_password(
    active_credential, fake_hasher, permissive_policy, fake_repository
):
    fake_hasher.valid = {"old-test-password"}
    fake_hasher.hash_result = "test-verifier-for-new-password"
    fake_repository.cas_result = True

    result = change_password(
        credential=active_credential,
        current_password="old-test-password",
        new_password="new-test-password",
        hasher=fake_hasher,
        policy=permissive_policy,
        repository=fake_repository,
        account_id="account-test-1",
    )

    assert result == "test-verifier-for-new-password"
    assert fake_repository.cas_calls == 1
    assert fake_repository.cas_args["new_verifier"] == result


def test_wrong_current_password_does_not_write(
    active_credential, fake_hasher, permissive_policy, fake_repository
):
    fake_hasher.valid = set()

    try:
        change_password(
            credential=active_credential,
            current_password="wrong-test-password",
            new_password="new-test-password",
            hasher=fake_hasher,
            policy=permissive_policy,
            repository=fake_repository,
            account_id="account-test-1",
        )
    except CurrentPasswordInvalid:
        pass
    else:
        raise AssertionError("Expected current password rejection")

    assert fake_repository.cas_calls == 0


def test_policy_rejection_does_not_write(
    active_credential, fake_hasher, rejecting_policy, fake_repository
):
    fake_hasher.valid = {"old-test-password"}

    try:
        change_password(
            credential=active_credential,
            current_password="old-test-password",
            new_password="blocked-test-password",
            hasher=fake_hasher,
            policy=rejecting_policy,
            repository=fake_repository,
            account_id="account-test-1",
        )
    except PasswordPolicyRejected:
        pass
    else:
        raise AssertionError("Expected policy rejection")

    assert fake_repository.cas_calls == 0


def test_cas_conflict_does_not_report_success(
    active_credential, fake_hasher, permissive_policy, fake_repository
):
    fake_hasher.valid = {"old-test-password"}
    fake_repository.cas_result = False

    try:
        change_password(
            credential=active_credential,
            current_password="old-test-password",
            new_password="new-test-password",
            hasher=fake_hasher,
            policy=permissive_policy,
            repository=fake_repository,
            account_id="account-test-1",
        )
    except RuntimeError:
        pass
    else:
        raise AssertionError("Expected CAS conflict")
~~~

### Giới hạn của ví dụ

- fake_hasher, fake_repository, fixture và policy là test doubles, không phải production implementations.
- Không chứng minh được format Argon2id/bcrypt/scrypt/PBKDF2; cần integration test với thư viện thật.
- Chưa bao gồm MFA, CSRF, session revocation, audit/outbox hoặc DB isolation.
- Không chạy mã trong bước soạn bài; test suite thật phải được thực hiện ở môi trường dự án được phép.

## 24. API integration test: kiểm tra trạng thái authoritative

Pseudo-test:

~~~python
def test_password_change_end_to_end(client, db, session_factory):
    user = create_test_user(
        db,
        password="old-password-fixture",
        kdf_policy="test-policy",
    )
    session_a = session_factory(user)
    session_b = session_factory(user)

    before = db.load_credential(user.id)
    response = client.post(
        "/v1/me/password",
        headers=session_a.headers,
        json={
            "current_password": "old-password-fixture",
            "new_password": "new-password-fixture",
        },
    )

    assert response.status_code in (200, 204)
    after = db.load_credential(user.id)
    assert after.verifier != before.verifier
    assert after.verifier_revision == before.verifier_revision + 1
    assert verify_with_real_hasher(
        after.verifier, "new-password-fixture"
    )
    assert not verify_with_real_hasher(
        after.verifier, "old-password-fixture"
    )

    assert_session_behavior_matches_policy(session_a, session_b)
    assert_no_secret_in_audit_or_response(user.id)
~~~

Đây là pseudocode cho test framework của ứng dụng. Test cần dùng DB tạm, thư viện hash thật và session store test; không chạy trên production hoặc tài khoản người dùng thật.

## 25. Kiểm thử concurrency và retry

Các request có thể chạy đồng thời:

- Hai lần password change từ hai browser.
- Password change và password reset.
- Password change và opportunistic rehash khi login.
- Password change và admin disable/suspend.
- Password change và session revocation worker.

| Race | Kết quả cần bảo đảm |
| --- | --- |
| Hai change cùng verifier revision | Tối đa một CAS commit; request còn lại xử lý conflict |
| Change cạnh tranh với reset | Không ghi đè password reset mới hơn |
| Change cạnh tranh với rehash | Không mất update; đọc lại và xác thực phù hợp |
| Change cạnh tranh với disable | Không kích hoạt lại account disabled |
| Commit thành công nhưng client timeout | Retry không tạo trạng thái credential không nhất quán |
| Outbox consumer chạy lặp | Revoke/notification idempotent |
| Session store chậm | Không báo revocation hoàn tất khi chưa xác nhận |

### Cách kiểm thử

1. Tạo account test và đọc credential revision ban đầu.
2. Dùng barrier để hai request cùng đọc cùng revision.
3. Cho hai request tiếp tục ghi gần như đồng thời.
4. Kiểm tra chỉ update hợp lệ được commit theo CAS.
5. Xác minh password cuối cùng là password của operation đã commit, không phải hash stale.
6. Kiểm tra auth version/session state và audit/outbox event.

Không dùng sleep ngẫu nhiên để giả lập race nếu có thể dùng barrier/latch và transaction control; test cần tái lập được.

## 26. Kiểm thử session, notification và audit end-to-end

Một password change thành công thường kéo theo các tác động phụ. Cần xác định chính sách và test:

| Thành phần | Assertion |
| --- | --- |
| Session hiện tại | Giữ hoặc buộc đăng nhập lại đúng policy |
| Session thiết bị khác | Revoke/expire theo policy |
| Refresh token family | Token cũ không cấp session mới |
| Access JWT | Hành vi đúng với TTL/introspection/version check |
| Trusted device | Giữ/revoke theo risk policy |
| Audit | Event thành công sau commit, không có secret |
| Notification | Gửi tới kênh phù hợp, không chứa password/hash |
| Outbox | Có thể retry, không mất event hoặc tạo duplicate side effect |
| Rate limit counter | Cập nhật đúng, không bị reset trái phép |
| Password history | Cập nhật theo policy, không lưu plaintext |

Nếu session store hoặc notification provider nằm ngoài DB, test cả tình huống **DB commit thành công nhưng dependency phụ lỗi**. Hệ thống cần trạng thái pending/retry có quan sát, không trả lời sai rằng mọi side effect đã hoàn tất.

## 27. Test automation, CI và dữ liệu kiểm thử

Một pipeline kiểm thử có thể chia:

1. **Pull request:** unit tests policy, validation, authorization và mock KDF adapter.
2. **Integration stage:** chạy KDF thật, DB migrations, repository, CAS và outbox.
3. **API security stage:** CSRF, IDOR, rate limit, response contract và redaction.
4. **End-to-end stage:** browser/session, password change, login lại và revoke session.
5. **Scheduled suite:** legacy verifier matrix, dependency outage, concurrency và performance.

### Quản lý fixture

- Dùng password giả và database riêng cho CI.
- Không export production verifier để làm test vector.
- Không ghi secrets vào test report, snapshot hoặc failed assertion.
- Xóa dữ liệu test sau job hoặc dùng database ephemeral.
- Kiểm soát quyền artifact và retention.
- Cấu hình test KDF cost đủ để phát hiện behavior nhưng không làm CI quá tải.
- Có benchmark riêng; không biến performance test thành unit test flaky.

Test runner có thể in object/fixture khi assertion lỗi. Đảm bảo repr của credential/request đã redact password, verifier và token. Tắt capture body nhạy cảm trong HTTP client/debug log.

## 28. Những sai lầm thường gặp

**“API trả 200 là đổi password thành công.”** Chưa đủ. Phải verify verifier mới, password cũ thất bại và session state đúng.

**“Chỉ test password policy, không cần test KDF.”** Sai. Format, salt, cost, Unicode và thư viện thật có thể lỗi dù validation đúng.

**“Hash mới phải bằng chuỗi hash mẫu cố định.”** Sai. Salt ngẫu nhiên khiến verifier thay đổi giữa các lần tạo.

**“Current password sai nhưng vẫn có thể update hash rồi báo lỗi sau.”** Sai. Không được ghi credential mới khi proof không hợp lệ.

**“Có thể tin user ID trong request body.”** Sai. Account phải lấy từ principal đã xác thực; test IDOR.

**“Chỉ cần xóa refresh token là mọi JWT cũ bị revoke ngay.”** Sai nếu access JWT tự chứa chưa hết hạn và resource server không kiểm tra revocation.

**“Đổi password và rehash là cùng một thao tác.”** Sai. Rehash giữ nguyên bí mật; password change thay bí mật và thường tăng auth version.

**“Có thể sửa iterations/cost trong DB để nâng hash.”** Sai. Phải tạo verifier mới từ password hợp lệ với salt mới.

**“bcrypt luôn xử lý password dài giống nhau ở mọi thư viện.”** Sai. Cần test giới hạn byte và behavior của implementation/version.

**“Trim/lowercase password là tiện ích vô hại.”** Sai. Nó có thể thay đổi bí mật người dùng; normalization phải có policy nhất quán và version.

**“Race condition hiếm nên không cần test.”** Sai. Reset/change/rehash đồng thời có thể làm password mới bị ghi đè.

**“Notification lỗi thì rollback password đã đổi.”** Không mặc định. Dùng outbox/retry và báo trạng thái chính xác.

**“Có thể log password để debug test.”** Tuyệt đối không; fixture test cũng có thể bị sao chép vào CI artifact.

**“Timing test phải assert đúng 100 ms.”** Sai. Thời gian thay đổi theo môi trường; kiểm thử behavior và phân bố, không hardcode latency tuyệt đối.

## 29. Checklist kiểm thử chức năng đổi mật khẩu

- [ ] Xác định API contract, principal, re-authentication và session policy.
- [ ] Happy path đổi password thành công và xác minh verifier mới bằng thư viện thật.
- [ ] Password cũ không còn verify; password mới verify được.
- [ ] Verifier mới có salt mới, scheme/cost theo writer policy và format đọc lại được.
- [ ] Current password sai/thiếu không thay đổi verifier, revision, auth version hoặc state.
- [ ] Password mới bị policy/denylist từ chối không gây side effect.
- [ ] Test ranh giới độ dài, byte length, Unicode, normalization và input không hợp lệ.
- [ ] Kiểm tra behavior password dài của bcrypt implementation nếu còn dùng.
- [ ] Không tự trim, lowercase, truncate hoặc thay đổi password ngoài policy.
- [ ] Kiểm tra legacy verifier: verify theo metadata cũ, writer mới cho password mới.
- [ ] Unsupported scheme/cost fail closed; không fallback sang hash nhanh.
- [ ] Test IDOR: user A không đổi được password user B.
- [ ] Test session expiry/revocation, account disabled/suspended và MFA step-up.
- [ ] Test CSRF theo authentication mechanism, replay và rate limit.
- [ ] Test CAS với hai change, reset, rehash và disable đồng thời.
- [ ] Test commit timeout/unknown outcome và đọc lại trạng thái authoritative.
- [ ] Test session/refresh/JWT revocation đúng với thiết kế thật.
- [ ] Test audit/outbox/notification đúng sau commit, idempotent khi retry.
- [ ] Test KDF, DB, KMS, session store và notification dependency failures.
- [ ] Response/log/trace/metric không chứa password, verifier, pepper, OTP hoặc token.
- [ ] Test rate-limited được phân biệt với invalid_credentials.
- [ ] Dùng test database, secret fixture giả và CI artifact có retention/access control.
- [ ] Kiểm thử integration KDF thật; không chỉ mock encoder.
- [ ] Có regression test cho bug bảo mật và race condition đã từng xảy ra.

## 30. Câu hỏi tự kiểm tra

1. **Mục tiêu chính của test đổi password là gì?** Xác minh quyền thay đổi, policy, KDF/verifier, transaction và session side effects.
2. **Vì sao không chỉ assert HTTP 200?** Response có thể thành công dù hash sai, password cũ còn dùng được hoặc session chưa revoke.
3. **Current password sai phải để lại trạng thái nào?** Verifier, credential revision, auth version và state giữ nguyên.
4. **Tại sao cần KDF thật trong integration test?** Để kiểm tra format, salt, cost, encoding và verify behavior thực.
5. **Vì sao không so sánh hash với chuỗi cố định?** Salt ngẫu nhiên làm mỗi verifier mới khác nhau.
6. **Password mới nên dùng salt nào?** Salt mới ngẫu nhiên riêng cho verifier mới.
7. **Có thể rehash verifier cũ mà không có password không?** Không; cần password hợp lệ vừa được xác minh hoặc reset có thẩm quyền.
8. **Tại sao phải kiểm tra bcrypt theo byte length?** Một số implementation giới hạn input ở 72 byte và có behavior khác nhau với password dài.
9. **Tại sao không tự trim hoặc lowercase password?** Nó làm thay đổi bí mật và có thể tạo khác biệt giữa registration/login/change.
10. **IDOR test cho password change kiểm tra điều gì?** User không thể thay credential account khác bằng cách sửa user ID/path.
11. **CAS bảo vệ điều gì?** Không để change/rehash cũ ghi đè reset/password change mới hơn.
12. **Xóa refresh token có revoke ngay access JWT không?** Không nhất thiết; phụ thuộc TTL và cơ chế introspection/revocation.
13. **Notification service lỗi sau DB commit thì sao?** Giữ credential commit nhất quán và retry notification qua outbox, không báo sai.
14. **Rate limit trước KDF có được tính là password sai không?** Không; password chưa được xác minh.
15. **KDF hoặc DB lỗi có được cấp session tạm không?** Không; fail closed với credential change.
16. **Có nên log current/new password để debug test không?** Không; cả fixture test cũng cần được redact.
17. **Timing test nên assert gì?** Không để lộ trạng thái/secret qua nhánh rõ rệt; tránh khẳng định thời gian tuyệt đối.
18. **Khi nào cần test session ở browser thứ hai?** Khi policy yêu cầu revoke hoặc re-auth các phiên khác sau khi đổi password.

**Ghi nhớ:** Test đổi mật khẩu phải xác minh **quyền yêu cầu, current password/step-up, password policy, KDF và trạng thái sau commit**. Password mới phải được hash bằng writer policy với **salt mới**, password cũ không còn verify, còn mọi lỗi xác minh hoặc validation phải giữ credential nguyên trạng. Dùng **CAS/transaction** để chống race với reset và rehash; kiểm tra session/refresh/JWT revocation, audit, notification, CSRF và rate limit. Kết hợp unit, integration với KDF thật, API và end-to-end test; tuyệt đối không đưa password, verifier hoặc token vào log và CI artifact.
