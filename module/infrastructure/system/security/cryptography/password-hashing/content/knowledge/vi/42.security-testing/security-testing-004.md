# Test account enumeration: kiểm thử khả năng dò tìm tài khoản qua luồng xác thực

## 1. Vì sao phải kiểm thử account enumeration?

Trong chương **Kiểm thử bảo mật**, bài **“Test account enumeration”** hướng dẫn kiểm tra xem một người chưa được xác thực có thể suy ra tài khoản nào tồn tại trong hệ thống hay không thông qua phản hồi của ứng dụng.

**Account enumeration** là việc thu thập hoặc xác nhận danh sách định danh tài khoản hợp lệ như email, username, số điện thoại hoặc mã nhân viên. Kẻ tấn công có thể dùng danh sách đó để nhắm phishing, credential stuffing, password spraying, social engineering hoặc dò tìm người dùng có quyền cao.

Một endpoint login có thể trả cùng HTTP status nhưng vẫn làm lộ tài khoản qua:

- Message khác nhau giữa “không tìm thấy tài khoản” và “password sai”.
- Response body, độ dài JSON hoặc mã lỗi khác nhau.
- Thời gian phản hồi khác nhau do chỉ tài khoản tồn tại mới chạy password KDF.
- Header, cookie, redirect hoặc bước MFA khác nhau.
- Rate-limit, retry-after hoặc trạng thái lockout khác nhau.
- Endpoint reset password cho biết email có đăng ký hay không.

Trong module **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING**, người học cần hiểu cách lưu và xác minh mật khẩu an toàn trước nguy cơ dò đoán ngoại tuyến, phân biệt password hashing với mã hóa thông thường, so sánh **Argon2id, bcrypt, scrypt, PBKDF2**, sử dụng salt, điều chỉnh chi phí tính toán, nâng cấp hash và bảo vệ luồng đăng nhập. Kiểm thử account enumeration kết nối trực tiếp với các nội dung đó: nếu username không tồn tại thì hệ thống có thể bỏ qua KDF, tạo ra một timing side channel; nếu log hoặc response trả về hash/profile thì verifier cũng có thể bị lộ.

### Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích account enumeration và tác động đến bảo mật tài khoản.
2. Nhận diện tín hiệu rò rỉ qua status, body, headers, redirects, cookies và timing.
3. Kiểm thử login với tài khoản tồn tại và không tồn tại bằng dữ liệu synthetic.
4. Hiểu vì sao nhánh “user không tồn tại” có thể nhanh hơn nhánh password sai.
5. Dùng dummy password hash để làm cân bằng công việc KDF ở nhánh không tìm thấy account.
6. Phát hiện rò rỉ do KDF profile legacy có cost khác nhau.
7. Kiểm thử password reset, signup, MFA enrollment và API lookup.
8. Đánh giá timing bằng nhiều mẫu có kiểm soát thay vì một request đơn lẻ.
9. Thiết kế rate limiting mà không tạo thêm oracle hoặc lockout denial-of-service.
10. Viết integration/security regression tests và bảo vệ telemetry khỏi secret.

**Phạm vi kiểm thử:** chỉ dùng hệ thống và tài khoản synthetic mà bạn được phép kiểm thử. Không thu thập danh sách email thật, không password-spray và không gửi lượng lớn request vào production.

## 2. Account enumeration là gì?

Một dịch vụ có endpoint login nhận định danh và password. Nếu response khác nhau theo việc định danh có tồn tại hay không, endpoint trở thành một **oracle** giúp xác nhận account.

Ví dụ phản hồi không an toàn:

~~~http
POST /auth/login
Content-Type: application/json

{"email":"unknown@example.test","password":"synthetic-password"}
~~~

~~~http
HTTP/1.1 404 Not Found
Content-Type: application/json

{"error":"ACCOUNT_NOT_FOUND"}
~~~

Trong khi định danh có tồn tại nhưng password sai lại trả:

~~~http
HTTP/1.1 401 Unauthorized
Content-Type: application/json

{"error":"INVALID_PASSWORD"}
~~~

Kẻ tấn công không cần đoán password để lập danh sách account. Chỉ cần gửi một candidate identifier và quan sát response.

Một phản hồi phù hợp hơn cho các trường hợp không xác thực được có thể là:

~~~http
HTTP/1.1 401 Unauthorized
Content-Type: application/json

{"error":"INVALID_CREDENTIALS","message":"Email hoặc mật khẩu không đúng."}
~~~

Phản hồi công khai cần được chuẩn hóa theo threat model. Hệ thống nội bộ vẫn có thể ghi reason code khác nhau trong security audit được phân quyền.

### 2.1. Enumeration khác brute force

| Kỹ thuật | Mục tiêu | Cần đoán password không? |
|---|---|---|
| Account enumeration | Xác nhận định danh nào tồn tại | Không |
| Credential stuffing | Thử credential đã bị lộ | Có |
| Password spraying | Thử một số password phổ biến trên nhiều account | Có |
| Brute force | Thử nhiều password trên một account | Có |
| Password reset abuse | Tìm account hoặc lạm dụng recovery flow | Không nhất thiết |

Account enumeration thường là bước chuẩn bị cho các cuộc tấn công khác. Chặn enumeration không thay thế MFA, KDF mạnh, password policy hoặc rate limiting.

### 2.2. Vì sao account existence là dữ liệu nhạy cảm?

Tùy dịch vụ, việc một người có tài khoản có thể tiết lộ:

- Quan hệ lao động, khách hàng hoặc nhà cung cấp.
- Việc sử dụng dịch vụ tài chính, y tế hoặc hỗ trợ.
- Tình trạng thành viên của một tổ chức/nhóm.
- Danh tính quản trị viên hoặc nhân viên hỗ trợ.
- Sự tham gia vào một chương trình hoặc dịch vụ nhạy cảm.

Không phải mọi ứng dụng đều cần che giấu account existence trong mọi luồng. Nhưng quyết định công khai thông tin này phải là chủ đích sản phẩm/privacy, không phải tác dụng phụ của message lỗi.

## 3. Threat model và bề mặt kiểm tra

Một attacker chưa đăng nhập có thể gọi API từ internet, quan sát status/body/headers và đo thời gian. Attacker có thể lặp lại yêu cầu ở tốc độ thấp, phân tán nguồn gửi hoặc so sánh nhiều luồng.

### 3.1. Những đối tượng và tài nguyên liên quan

- **Account directory:** email, username, phone, tenant member IDs.
- **Credential records:** scheme, salt, cost, encoded password hash.
- **Authentication state:** enabled, locked, disabled, password expired, MFA enrolled.
- **Recovery state:** reset eligibility, verified email/phone, recovery factor.
- **Rate-limit state:** failed-attempt counters, lockout windows, challenge state.
- **Public interface:** HTTP response, GraphQL errors, redirects, cookies, timing.
- **Telemetry:** access logs, application logs, traces, metrics, support events.

### 3.2. Luồng dữ liệu

~~~mermaid
flowchart LR
    A["Client / attacker"]
    B["Gateway / rate limiter"]
    C["Auth endpoint"]
    D["Account lookup"]
    E["Password KDF verify"]
    F["MFA / session service"]
    G["Response"]
    H["Logs / metrics / audit"]
    A --> B --> C --> D
    D --> E
    E --> F
    F --> G
    C -.-> H
    D -.-> H
    E -.-> H
    F -.-> H
~~~

Nếu account không tồn tại, lookup có thể trả về sớm từ D và bỏ qua E. Nếu account tồn tại nhưng password sai, server phải chạy Argon2id/bcrypt/scrypt/PBKDF2. Sự khác biệt này có thể đo được qua thời gian.

### 3.3. Các giả định cần ghi rõ

Trước khi test, xác định:

- Endpoint và phiên bản API trong scope.
- Account synthetic tồn tại, account synthetic không tồn tại và tenant test.
- KDF/profile đang dùng cho fixture.
- Rate limit và lockout policy trong môi trường test.
- Mức tải nền, network path và cache state.
- Những response field/header nào được coi là contract.
- Số request tối đa được phép và người chịu trách nhiệm dừng test.

Không dùng dữ liệu tài khoản thật để tạo fixture. Đừng tự động suy ra email hợp lệ bằng cách thử hàng loạt địa chỉ.

## 4. Các kênh rò rỉ account existence

Một kiểm thử đầy đủ cần so sánh nhiều đặc điểm, không chỉ message.

| Kênh | Ví dụ rò rỉ | Cách kiểm tra |
|---|---|---|
| HTTP status | 404 cho unknown, 401 cho wrong password | So sánh status |
| Response body | ACCOUNT_NOT_FOUND khác INVALID_PASSWORD | So sánh JSON schema, value và length |
| Response headers | Retry-After, Set-Cookie, challenge khác nhau | So sánh allowlist headers |
| Redirect | Unknown về login, existing sang MFA | So sánh Location/redirect chain |
| Cookie | Chỉ account tồn tại được cấp pre-auth cookie khác | So sánh cookie names/attributes |
| Timing | Unknown bỏ qua KDF nên nhanh hơn | Đo phân bố latency |
| Rate limit | Chỉ account tồn tại bị tăng failed counter | So sánh behavior trong test riêng |
| MFA | Response tiết lộ account đã đăng ký factor | Kiểm tra trước và sau xác thực |
| Reset email | “Email không tồn tại” so với “đã gửi” | So sánh response public |
| Registration | Báo “email đã được sử dụng” | Kiểm tra duplicate-account flow |
| GraphQL/API | Error path hoặc object shape khác | So sánh errors/data/extensions |
| Cache | Hit/miss tạo latency hoặc header khác | Kiểm tra cold/warm path |

### 4.1. Body giống nhau chưa chắc an toàn

Hai response có cùng message nhưng một response dài hơn, có thêm field, timestamp, account ID hoặc MFA flag vẫn có thể tiết lộ thông tin.

So sánh canonical JSON sau khi bỏ các trường ngẫu nhiên được phép như request correlation ID. Không bỏ những field có thể là side channel chỉ để làm test pass.

### 4.2. HTTP status giống nhau chưa chắc an toàn

Status 401 có thể được dùng cho cả unknown account và wrong password, nhưng header, cookie, redirect hoặc thời gian vẫn khác nhau. Kiểm thử cần xem **toàn bộ observable response**.

### 4.3. Không nên cố che mọi khác biệt sau khi đã xác thực

Sau khi người dùng chứng minh được quyền sở hữu credential hợp lệ, ứng dụng có thể hiển thị MFA setup hoặc thông tin tài khoản phù hợp. Mục tiêu là ngăn một người chưa xác thực suy ra trạng thái tài khoản qua các endpoint công khai.

## 5. Kiểm thử login response

Tạo hai fixture:

- **Existing account:** account synthetic đã đăng ký trong tenant test, có password hash hợp lệ.
- **Unknown account:** identifier hợp lệ về cú pháp nhưng không có record trong tenant test.

Dùng cùng password candidate synthetic cho cả hai request. Gửi request tuần tự và so sánh:

1. HTTP status.
2. Response body và JSON fields.
3. Content-Type và Content-Length nếu được gửi.
4. Redirect chain và Location.
5. Cookie names, flags và expiry behavior.
6. Header challenge/rate-limit.
7. Response time.

### 5.1. Ví dụ response contract

~~~json
{
  "error": "INVALID_CREDENTIALS",
  "message": "Email hoặc mật khẩu không đúng."
}
~~~

Không đưa vào public response:

- Account ID hoặc username canonical.
- Password hash, scheme, salt hoặc KDF profile.
- “Account disabled”, “email chưa verify” nếu chính sách cần che trạng thái.
- MFA enrollment status trước khi chứng minh quyền.
- Reset eligibility hoặc recovery method.
- Chi tiết DB lookup, stack trace hoặc internal exception.

### 5.2. Giữ response nhất quán mà vẫn hữu ích

Một UI có thể hiển thị thông điệp chung nhưng cung cấp hướng dẫn hỗ trợ không tiết lộ account existence. Ví dụ: “Nếu thông tin phù hợp với một tài khoản, hệ thống sẽ gửi hướng dẫn đến địa chỉ đã đăng ký.”

Khi người dùng đã xác thực hoặc đang trong một phiên có quyền, ứng dụng có thể hiển thị thông tin cụ thể hơn theo policy. Không biến response generic thành lý do che giấu lỗi vận hành khỏi audit nội bộ.

## 6. Timing side channel từ password KDF

### 6.1. Hai nhánh có chi phí khác nhau

Luồng dễ bị enumeration:

~~~text
if account_not_found:
    return INVALID_CREDENTIALS

if verify_password(candidate, stored_hash):
    return SUCCESS

return INVALID_CREDENTIALS
~~~

Nhánh unknown account kết thúc sau lookup. Nhánh existing account chạy password KDF, vốn được thiết kế chậm và/hoặc tiêu tốn RAM. Kẻ tấn công có thể phân biệt hai phân bố latency.

Luồng có cân bằng công việc cơ bản:

~~~text
record = lookup_account(identifier)

if record exists and account_is_eligible_for_password_check:
    matched = verify(candidate, record.encoded_hash)
else:
    verify(candidate, configured_dummy_hash)
    matched = false

if not record exists or not eligible or not matched:
    return generic_invalid_credentials
~~~

Dummy hash phải là record synthetic được tạo bằng KDF/profile hợp lệ và có thể verify. Không dùng digest nhanh hoặc chuỗi giả để thay thế công việc KDF.

### 6.2. Dummy hash hoạt động thế nào?

- Được tạo một lần trong quá trình cấu hình/deploy hoặc bootstrap an toàn.
- Dùng cùng thuật toán và profile hiện hành với credential mới.
- Có salt ngẫu nhiên hợp lệ.
- Được lưu trong cấu hình nội bộ phù hợp; không trả cho client.
- Không gắn với account thật, không dùng làm password mặc định.
- Không log encoded dummy hash hoặc password dùng để tạo nó.
- Được kiểm tra trong startup/self-test và thay mới theo kế hoạch profile.

Mỗi login không tìm thấy account sẽ chạy verify trên dummy hash với password ứng viên. Kết quả luôn bị bỏ qua và không được coi là xác thực thành công.

### 6.3. Không tạo một đường bypass khi KDF lỗi

Nếu dummy verify ném lỗi hoặc KDF worker quá tải, không trả thành công và không bỏ qua kiểm tra. Trả lỗi tạm thời phù hợp với policy, phát metric/error code nội bộ và giữ response public không tiết lộ account existence.

### 6.4. Dummy KDF không phải giải pháp duy nhất

Dummy verify làm giảm khác biệt giữa unknown account và wrong password, nhưng không tự cân bằng:

- Account có trạng thái disabled/locked.
- Legacy hashes dùng cost khác nhau.
- Database cache hit/miss.
- Account có/không có MFA.
- Rate-limit state.
- Network/queue/worker contention.

Cần kiểm tra tổng thể response path và có kế hoạch chuẩn hóa profile/migration.

## 7. KDF profile không đồng nhất có thể làm lộ account

Một hệ thống có thể đang di trú:

- Account A dùng Argon2id với profile mới.
- Account B dùng bcrypt cost cũ.
- Account C dùng PBKDF2 iteration count khác.
- Account D chưa từng đăng nhập nên chưa được rehash.

Nếu unknown account luôn chạy dummy Argon2id, còn existing account chạy bcrypt hoặc PBKDF2, latency có thể tiết lộ record tồn tại hoặc nhóm profile của account.

### 7.1. Chiến lược xử lý

1. Đặt một profile mục tiêu cho credential mới.
2. Dùng verify-then-rehash khi password hợp lệ để nâng legacy record.
3. Ưu tiên reset/migration có kiểm soát cho account rủi ro cao hoặc profile quá yếu.
4. Dùng dummy hash/profile hiện hành cho nhánh unknown.
5. Đo timing giữa các cohort profile trong test môi trường được phép.
6. Nếu cần, thiết kế work normalization dựa trên benchmark và threat model.
7. Không hạ cost của credential mới chỉ để làm response nhanh bằng nhau.

### 7.2. Không thể dùng một dummy hash để khớp hoàn hảo mọi legacy profile

Một dummy Argon2id có thể không tốn thời gian giống bcrypt cost thấp hoặc PBKDF2 profile cũ. Có thể cần migration nhanh hơn, policy response timing phù hợp hoặc thêm công việc có giới hạn ở một số nhánh. Mọi biện pháp bổ sung phải được benchmark vì thêm KDF cũng làm tăng khả năng DoS.

Không xây một bảng dummy hashes theo mọi trạng thái account rồi dùng input do client kiểm soát để chọn profile. Điều đó có thể tạo một oracle mới.

### 7.3. Timing floor và jitter

Một số hệ thống dùng thời gian phản hồi tối thiểu hoặc jitter để giảm tín hiệu timing. Đây chỉ là biện pháp bổ sung:

- Jitter ngẫu nhiên không xóa khác biệt nếu attacker có thể lấy đủ mẫu.
- Sleep có thể làm tăng worker occupancy và DoS.
- Một floor thấp hơn nhánh KDF chậm nhất không cân bằng được.
- Floor quá cao làm tăng latency cho tất cả người dùng.

Ưu tiên cân bằng công việc thật, profile migration và bounded resource. Nếu dùng floor/jitter, benchmark và kiểm thử tải trước khi áp dụng.

## 8. Các endpoint khác cần kiểm tra

### 8.1. Password reset / forgot password

Không trả “email không tồn tại” cho unknown account và “email đã gửi” cho existing nếu mục tiêu là bảo vệ account existence.

Phản hồi công khai có thể là: “Nếu địa chỉ này đủ điều kiện, hướng dẫn khôi phục sẽ được gửi.” Thực hiện lookup và gửi email qua job queue để giảm khác biệt thời gian. Không gửi email cho unknown account, nhưng response request nên nhất quán.

Không đưa reset token vào response, URL log, analytics hoặc telemetry. Reset token phải ngẫu nhiên, dùng một lần, có expiry và được lưu/verifier theo thiết kế an toàn.

### 8.2. Registration và duplicate account

Thông báo “email đã được sử dụng” tiết lộ account existence. Tùy sản phẩm, có thể dùng response generic và gửi thông báo đến địa chỉ đã đăng ký, hoặc yêu cầu một bước xác minh email trước khi công bố trạng thái.

Không cho phép attacker đăng ký account giả để chiếm địa chỉ đã tồn tại. Generic response không thay thế uniqueness constraint, ownership verification và transaction an toàn.

### 8.3. MFA enrollment và recovery

Không công khai trước xác thực rằng một email có TOTP, passkey, security key hoặc recovery code. Sau khi password được xác minh, ứng dụng có thể chuyển sang bước MFA tương ứng.

MFA reset và authenticator replacement phải yêu cầu recovery có bảo đảm phù hợp. Không để endpoint “check whether MFA enabled” trở thành directory API.

### 8.4. Username availability và invitation

Username availability checker có thể là tính năng sản phẩm công khai, nhưng phải cân nhắc enumeration. Có thể giới hạn phạm vi, rate limit, yêu cầu invite hoặc chỉ công bố sau khi người dùng bắt đầu đăng ký.

Invitation endpoint cần response nhất quán nếu email đã có account, chưa có account hoặc đã được mời; audit nội bộ ghi trạng thái cụ thể.

### 8.5. API, GraphQL và multi-tenant

Kiểm tra khác biệt giữa 403/404, null/error object, GraphQL extensions, pagination count và response shape. Với resource IDs, không để unauthenticated caller dò user IDs và xác định tenant membership.

Authorization phải kiểm tra tenant/resource scope phía server. Response generic không được thay thế access control.

## 9. Rate limiting không được trở thành account oracle

Rate limit là kiểm soát cần thiết cho credential stuffing, password spraying và enumeration, nhưng thiết kế sai có thể tiết lộ trạng thái account hoặc cho phép attacker khóa tài khoản nạn nhân.

- Chỉ giới hạn theo username có thể cho attacker cố tình khóa account.
- Chỉ giới hạn theo IP dễ bị phân tán nguồn.
- Chỉ giới hạn theo device cookie có thể bị xóa hoặc giả mạo.
- Response 429 chỉ xuất hiện với account tồn tại có thể tiết lộ record.
- Retry-After khác nhau có thể cho biết counter nội bộ.

Kết hợp nhiều chiều như identity candidate đã chuẩn hóa, IP/network, device/risk signal và tenant. Bucket cho candidate nên tồn tại dù account có thật hay không. Không gửi raw account identifier vào metric label.

Rate limiting phải có policy unlock/recovery an toàn. Đừng dùng hard lockout vô thời hạn làm biện pháp duy nhất; attacker có thể gây denial-of-service cho privileged users.

## 10. Kiểm thử timing có kiểm soát

Timing test cần nhiều mẫu vì latency thay đổi do network, scheduler, cache, KDF worker và tải nền.

Quy trình khuyến nghị:

1. Dùng staging hoặc test environment được kiểm soát.
2. Tạo một account synthetic và một identifier synthetic không tồn tại.
3. Dùng cùng route, payload shape và password candidate.
4. Warm up hệ thống trước khi đo.
5. Xen kẽ thứ tự request: existing, unknown, unknown, existing.
6. Thu nhiều mẫu với giới hạn tốc độ được duyệt.
7. Ghi client-observed latency và, nếu được phép, server-side phase durations.
8. So sánh median, p90/p95, phân bố và effect size.
9. Lặp lại trong điều kiện tải/cache khác nhau.
10. Lưu kết quả aggregate, không lưu password hoặc encoded hash.

### 10.1. Vì sao cần xen kẽ request?

Nếu đo tất cả existing trước rồi unknown sau, thay đổi tải hoặc cache theo thời gian có thể làm kết quả sai. Randomize/interleave thứ tự giúp giảm bias thời gian.

### 10.2. Không kết luận từ một request

Một request chậm có thể do network jitter; một request nhanh có thể do cache. Hãy so sánh phân bố và khoảng tin cậy, không chỉ hai con số đơn lẻ.

### 10.3. Kiểm tra cả client và server

Client-observed latency phản ánh tín hiệu attacker thực sự nhìn thấy. Server-side spans giúp định vị lookup/KDF/queue nhưng không thay thế phép đo ngoài. Không gửi raw trace chứa account/password vào báo cáo test.

### 10.4. Không đặt ngưỡng timing phổ quát

Không có một ngưỡng millisecond đúng cho mọi hệ thống. KDF profile, phần cứng, network, concurrency và SLO khác nhau. Đặt baseline và tolerance theo môi trường; ưu tiên kiểm tra khác biệt có thể phân biệt lặp lại được.

## 11. Ví dụ Python: test response equivalence

Ví dụ sau minh họa test contract với hai fixture synthetic. Tên URL, client và fixture là giả định; hãy thay bằng test harness của ứng dụng.

~~~python
def test_login_does_not_reveal_account_existence(client, synthetic_accounts):
    existing = synthetic_accounts.existing_email
    unknown = synthetic_accounts.unused_email
    candidate = "synthetic-wrong-password"

    existing_response = client.post(
        "/auth/login",
        json={"email": existing, "password": candidate},
    )
    unknown_response = client.post(
        "/auth/login",
        json={"email": unknown, "password": candidate},
    )

    assert existing_response.status_code == unknown_response.status_code
    assert existing_response.json() == unknown_response.json()

    # So sánh các header public ổn định theo contract.
    for header in ("content-type", "cache-control"):
        assert existing_response.headers.get(header) == unknown_response.headers.get(header)

    # Không ghi response body/identifier vào test report nếu có dữ liệu nhạy cảm.
~~~

Test này kiểm tra response contract, chưa chứng minh timing an toàn. Cần test riêng cho header/cookie/redirect và integration path.

### 11.1. Chuẩn hóa những field ngẫu nhiên hợp lệ

Nếu response có request ID ngẫu nhiên, có thể parse JSON và loại đúng field đó trước khi so sánh. Chỉ loại field đã được xác định là random metadata; không xóa error code, account state hoặc MFA state khỏi phép so sánh.

## 12. Ví dụ kiểm tra timing bằng Python

Ví dụ sau dùng client test và đo thời gian request. Chỉ chạy với fixture synthetic trên môi trường bạn được phép kiểm thử. Giới hạn số mẫu và tốc độ; không dùng để dò account thật.

~~~python
import random
import statistics
import time

def measure_login(client, email, password):
    start = time.perf_counter_ns()
    response = client.post(
        "/auth/login",
        json={"email": email, "password": password},
    )
    elapsed_ms = (time.perf_counter_ns() - start) / 1_000_000
    return elapsed_ms, response.status_code

def collect_samples(client, existing_email, unknown_email, password, rounds=40):
    cases = (
        [("existing", existing_email)] * rounds
        + [("unknown", unknown_email)] * rounds
    )
    random.shuffle(cases)

    samples = {"existing": [], "unknown": []}
    for label, email in cases:
        elapsed_ms, _ = measure_login(client, email, password)
        samples[label].append(elapsed_ms)

    return samples

def summarize(samples):
    return {
        label: {
            "count": len(values),
            "median_ms": statistics.median(values),
            "min_ms": min(values),
            "max_ms": max(values),
        }
        for label, values in samples.items()
    }
~~~

Đây là harness đơn giản. Trong kiểm thử thực tế, hãy lưu raw timing ở môi trường test có kiểm soát, báo cáo aggregate và dùng phân tích thống kê phù hợp. Không coi median gần nhau là bằng chứng tuyệt đối; cũng không coi chênh lệch nhỏ trong một lần chạy là lỗ hổng đã xác nhận.

## 13. Kiểm tra thống kê và diễn giải kết quả

Một phép timing test có thể so sánh:

- Median và quantiles như p50, p90, p95.
- Histogram/distribution plots.
- Khoảng tin cậy bootstrap của chênh lệch median.
- Effect size hoặc khả năng phân loại hai nhóm.
- Kết quả qua nhiều lần chạy, cache state và mức tải.

Mục tiêu là đánh giá attacker có thể phân biệt hai nhóm với số mẫu thực tế và ngân sách request hợp lý hay không.

### 13.1. Tránh p-value đơn độc

Một kiểm định thống kê có thể báo khác biệt rất nhỏ là “có ý nghĩa” khi số mẫu lớn, nhưng khác biệt đó không nhất thiết khai thác được. Ngược lại, test nhỏ có thể bỏ sót side channel. Cần kết hợp effect size, phân bố, threat model và khả năng lấy mẫu.

### 13.2. Không huấn luyện classifier trên dữ liệu thật

Nếu muốn đánh giá khả năng phân loại latency, dùng fixture synthetic. Không thu email/account thật để xây dataset. Báo cáo nên chứa aggregate và mô tả môi trường, không chứa định danh hoặc credential.

### 13.3. Nhiễu không đồng nghĩa không có lỗ hổng

Network jitter lớn có thể che tín hiệu trong một lần đo, nhưng attacker có thể lặp lại request hoặc đo từ vị trí gần server hơn. Đừng kết luận an toàn chỉ vì hai boxplot chồng lấn một phần.

## 14. Test các trạng thái account và response nhất quán

Ngoài existing/unknown, cần kiểm tra:

- Password sai.
- Account disabled.
- Account locked hoặc throttled.
- Password expired/needs reset.
- Email chưa verify.
- MFA chưa đăng ký hoặc đã đăng ký.
- Account bị soft-deleted.
- Tenant không tồn tại hoặc account thuộc tenant khác.
- Credential record malformed.
- Legacy KDF profile.
- KDF service/database tạm unavailable.

Không nhất thiết mọi trạng thái đều có cùng response sau khi user đã xác thực. Nhưng trước khi chứng minh quyền, phải đánh giá thông tin nào có thể bị tiết lộ.

### 14.1. Disabled/locked account

Nếu account disabled trả “account disabled” còn unknown trả “not found”, enumeration vẫn tồn tại. Public response có thể generic. Internal audit ghi disabled/locked với reason code riêng.

Timing path cũng cần xem xét: account disabled có thể bị return sớm, còn existing account chạy KDF. Một thiết kế có thể thực hiện dummy verify cho account không được phép tiếp tục để giảm chênh lệch, tùy threat model và tài nguyên.

### 14.2. Account có MFA

Không tiết lộ MFA state trước khi password được xác minh. Sau khi password hợp lệ, challenge MFA là một bước xác thực cần thiết; lúc đó việc yêu cầu factor là một phần của flow đã được chứng minh quyền sở hữu credential đầu tiên.

## 15. Kiểm thử normalization và canonicalization của identifier

Email/username có thể được chuẩn hóa trước khi lookup. Các nhánh không nhất quán có thể tạo enumeration hoặc account confusion.

Kiểm tra:

- Case folding theo đúng policy.
- Unicode normalization nếu hệ thống hỗ trợ.
- Leading/trailing whitespace.
- Domain normalization/IDNA nếu áp dụng.
- Username alias và email alias.
- Tenant scope.
- Null byte/control characters.
- Encoding invalid hoặc input quá dài.

Không tự lower-case mọi phần của email hoặc normalize Unicode nếu hệ thống chưa định nghĩa semantics. Test phải khớp contract của identity store. Hai dạng identifier được coi tương đương phải có cùng lookup và response behavior.

### 15.1. Invalid syntax và unknown account

Một identifier sai cú pháp có thể bị từ chối trước lookup. Đây không nhất thiết là enumeration vì nó không phản ánh record có tồn tại. Tuy nhiên, response validation không nên để lộ parser/database details; giới hạn độ dài và format trước khi truy cập KDF để tránh resource abuse.

## 16. Kiểm thử rate limit, lockout và concurrency

Test trong môi trường được duyệt với quota nhỏ:

- Request dưới ngưỡng.
- Request tại ngưỡng.
- Request vượt ngưỡng.
- Hai identifier synthetic khác nhau.
- Nhiều request đồng thời vào một fixture.
- Rate limit theo IP/device/account candidate/tenant.
- Reset counter sau thời gian.
- Recovery/unlock có kiểm soát.

Xác minh unknown và existing không có response/header khác nhau chỉ vì internal counter. Nếu rate limiter có bucket cho normalized candidate, bucket đó phải được tạo cho mọi candidate hợp lệ, không chỉ account đã tồn tại.

Không dùng test để khóa tài khoản production. Không gửi hàng nghìn request đồng thời để thử DoS; kiểm tra capacity bằng performance test được phê duyệt riêng.

## 17. GraphQL, mobile và các bề mặt phụ

Account enumeration không chỉ xảy ra ở REST login.

### 17.1. GraphQL

Kiểm tra:

- Error message và error code trong extensions.
- Null object so với permission error.
- Resolver timing.
- Pagination totals và search suggestions.
- Field-level authorization.

Không trả object User đầy đủ chỉ vì client biết một ID. Resolver cần kiểm tra authorization ở server cho từng resource.

### 17.2. Mobile

Kiểm tra response mapping, deep links, push notifications và local cache. Một app mobile có thể hiển thị generic message nhưng API response vẫn tiết lộ account state. Crash breadcrumbs/analytics cũng không được chứa email hoặc reset token không cần thiết.

### 17.3. Support/admin APIs

Endpoint hỗ trợ có thể cần xác định account tồn tại, nhưng phải yêu cầu nhân viên được xác thực, có role phù hợp và audit. Không để endpoint nội bộ trở thành unauthenticated directory search chỉ vì “không public”.

## 18. Logging và telemetry trong quá trình test

Giữ hai mục tiêu riêng:

- **Public response:** không tiết lộ account existence hoặc credential state ngoài policy.
- **Internal security audit:** đủ phân biệt unknown account, wrong password, locked account, KDF failure và rate limit để phát hiện abuse.

Telemetry chỉ nên dùng event code/phase/profile bucket và correlation ID độc lập. Không log password candidate, full encoded hash, salt/digest, reset token, OTP hoặc raw session cookie.

Khi test timing, lưu kết quả aggregate như median/p95 và test cohort synthetic. Không đính kèm request body hoặc full trace chứa credential vào bug ticket.

## 19. Case study: login tiết lộ account do bỏ qua KDF

Một dịch vụ giả định có:

- Argon2id cho password mới.
- Endpoint login lookup email trước.
- Nếu không tìm thấy account, server trả 401 ngay.
- Nếu tìm thấy, server chạy Argon2id verify rồi trả 401 khi password sai.
- Response body giống nhau, nhưng latency unknown thấp hơn rõ rệt.
- Forgot-password endpoint trả 404 cho email không tồn tại.
- APM ghi raw URL của reset flow.

### 19.1. Tác động

Attacker có thể:

1. Thu thập danh sách email tồn tại qua login timing.
2. Xác nhận thêm account qua forgot-password response.
3. Dùng danh sách để phishing hoặc credential stuffing.
4. Khai thác URL reset token nếu telemetry chứa token ở một số luồng.

Password hash vẫn có thể được tạo đúng bằng Argon2id, nhưng public auth flow và telemetry đã làm lộ dữ liệu khác.

### 19.2. Khắc phục

- Thêm dummy Argon2id verify cho unknown/disabled path theo policy.
- Chuẩn hóa status, body, headers, cookies và reset response.
- Chuyển reset email sang queue bất đồng bộ.
- Di trú legacy profile và đo timing giữa các cohort.
- Giới hạn request theo nhiều chiều, tránh account lockout DoS.
- Loại query token/body/headers khỏi gateway và APM.
- Thêm integration test response-equivalence và timing regression.
- Dùng audit nội bộ có reason code riêng nhưng không log secret.

### 19.3. Kết quả mong đợi

Một client chưa xác thực không thể phân biệt account tồn tại chỉ bằng response contract hoặc một timing signal ổn định trong threat model đã kiểm thử. Người dùng hợp lệ vẫn đăng nhập, thực hiện MFA và recovery theo flow; đội vận hành vẫn có audit cần thiết.

## 20. Ma trận kiểm thử account enumeration

| Test case | Existing account | Unknown account | Kỳ vọng |
|---|---|---|---|
| Login response | Password sai | Candidate password giống | Public response tương đương |
| Login timing | KDF verify thật | Dummy KDF verify | Phân bố khó phân biệt trong điều kiện test |
| Disabled account | Account bị disable | Unknown | Không tiết lộ trạng thái qua public response |
| Password reset | Request reset | Unknown identifier | Message/status tương đương |
| Signup duplicate | Email đã dùng | Email mới | Không tiết lộ qua response ngoài policy |
| MFA state | Có factor | Không có factor | Không lộ trước khi password đúng |
| Rate limit | Candidate có record | Candidate không record | Policy response không làm lộ record |
| Legacy KDF | Profile cũ | Dummy profile mới | Đánh giá timing cohort và migration |
| Tenant scope | Account ở tenant A | Không có trong tenant B | Không tiết lộ membership ngoài quyền |
| GraphQL lookup | ID hợp lệ | ID không tồn tại | Error/data shape theo policy |
| Telemetry | Event existing | Event unknown | Internal reason code riêng, không có secret |
| Malformed record | Hash hỏng | Unknown | Không fail-open, không lộ dữ liệu |

## 21. Checklist triển khai và review

### 21.1. Response contract

- [ ] Login unknown và wrong-password có status/body/schema nhất quán theo policy.
- [ ] Headers, redirects và cookies không tiết lộ account state.
- [ ] Reset request dùng phản hồi generic.
- [ ] Signup duplicate không vô tình tạo directory oracle ngoài yêu cầu sản phẩm.
- [ ] MFA enrollment/state không lộ trước xác thực.
- [ ] API/GraphQL không tiết lộ resource tồn tại trước authorization.

### 21.2. Timing và KDF

- [ ] Unknown account chạy dummy verify bằng KDF/profile được phê duyệt.
- [ ] Dummy hash có salt ngẫu nhiên hợp lệ và không gắn với account thật.
- [ ] KDF errors/overload không tạo fail-open.
- [ ] Legacy profile được inventory, migration và timing review.
- [ ] Không hạ cost để làm response nhanh.
- [ ] Timing test có nhiều mẫu, xen kẽ thứ tự và điều kiện tải được ghi rõ.
- [ ] KDF concurrency/queue có giới hạn để chống DoS.

### 21.3. Rate limit, privacy và vận hành

- [ ] Rate limit không chỉ dựa vào account tồn tại.
- [ ] Lockout không cho attacker dễ khóa tài khoản nạn nhân.
- [ ] Identifier normalization có contract rõ.
- [ ] Logs/audit phân biệt nội bộ nhưng không chứa password/hash/token.
- [ ] Synthetic fixtures được dùng cho test.
- [ ] CI không dò email hoặc credential thật.
- [ ] Có alert cho enumeration pattern và recovery abuse.
- [ ] Regression test chạy khi thay KDF library/profile, middleware hoặc gateway.
- [ ] Có runbook khi phát hiện account directory bị thu thập.

## 22. Câu hỏi tự kiểm tra

1. Account enumeration là gì và khác credential stuffing thế nào?
2. Vì sao account existence có thể là dữ liệu nhạy cảm?
3. Những kênh nào ngoài HTTP status có thể tiết lộ account?
4. Vì sao body giống nhau nhưng timing vẫn có thể khác?
5. Tại sao unknown account thường phản hồi nhanh hơn wrong password?
6. Dummy password hash giúp giảm timing side channel ra sao?
7. Vì sao dummy hash phải dùng KDF/profile hợp lệ và salt riêng?
8. Nếu KDF worker quá tải, ứng dụng nên phản hồi thế nào?
9. Legacy bcrypt/PBKDF2 cost có thể làm lộ cohort account ra sao?
10. Vì sao không thể dùng một dummy hash để khớp hoàn hảo mọi legacy profile?
11. Timing floor và jitter có những giới hạn gì?
12. Password reset endpoint cần response contract như thế nào?
13. Signup duplicate có thể trở thành directory oracle ra sao?
14. Khi nào có thể tiết lộ MFA challenge mà không làm lộ account trước xác thực?
15. Rate limit theo username có thể bị lạm dụng để gây lockout thế nào?
16. Vì sao cần rate-limit bucket cho cả identifier không tồn tại?
17. Test timing nên xen kẽ request như thế nào?
18. Vì sao không kết luận từ một hoặc hai lần đo?
19. Median, p95, effect size và khoảng tin cậy giúp phân tích điều gì?
20. Vì sao p-value đơn độc không chứng minh khả năng khai thác?
21. Identifier normalization không nhất quán có thể gây lỗi nào?
22. GraphQL errors và pagination có thể tiết lộ account ra sao?
23. Internal audit có thể phân biệt reason code mà public response vẫn generic như thế nào?
24. Những dữ liệu nào không được lưu trong timing test report?
25. Làm thế nào kiểm thử account enumeration an toàn bằng synthetic accounts?

**Ghi nhớ:** **Account enumeration phải được kiểm tra trên toàn bộ phản hồi mà client quan sát được: status, body, headers, cookies, redirects, rate-limit behavior và timing.** Với password login, nhánh không tìm thấy account thường bỏ qua KDF; dummy verify bằng profile hợp lệ giúp giảm chênh lệch, nhưng legacy cost, account state, cache và queue vẫn cần được đánh giá. Kết hợp response-equivalence tests, timing tests nhiều mẫu, rate limiting đa chiều, recovery flow an toàn và audit nội bộ không chứa secret. Chỉ kiểm thử bằng tài khoản synthetic trong môi trường được phép; không thu thập danh sách account thật.
