# Account lockout: giới hạn đăng nhập sai mà không biến khóa tài khoản thành công cụ DoS

**Account lockout** là cơ chế tạm thời hạn chế hoặc yêu cầu xác minh bổ sung khi một tài khoản có quá nhiều lần xác thực thất bại trong một khoảng thời gian. Mục tiêu là làm chậm brute-force, password spraying và credential stuffing, đồng thời cảnh báo người dùng và đội vận hành về hoạt động bất thường.

Lockout có thể giúp bảo vệ luồng đăng nhập, nhưng **khóa tài khoản chỉ dựa trên số lần nhập sai cũng có thể bị kẻ tấn công lợi dụng để từ chối dịch vụ (DoS)**. Nếu bất kỳ ai cũng có thể gửi vài mật khẩu sai để khóa tài khoản của người khác, attacker không cần biết password vẫn có thể ngăn nạn nhân đăng nhập. Vì vậy, account lockout cần được thiết kế cùng **rate limiting, progressive delay, risk-based authentication, MFA, giới hạn tài nguyên password KDF và recovery an toàn**.

Bài thuộc chương **Account security** của module **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING**. Phạm vi module là lưu và xác minh mật khẩu an toàn trước dò đoán ngoại tuyến, phân biệt password hashing một chiều với mã hóa thông thường, so sánh Argon2id/bcrypt/scrypt/PBKDF2, dùng salt, điều chỉnh work factor, nâng cấp hash và bảo vệ đăng nhập. Bài này tập trung vào **kiểm soát số lần xác thực thất bại và trạng thái khóa tài khoản** trong ứng dụng thực tế.

**Nguyên tắc chính:** lockout là một lớp giảm rủi ro online, không thay thế password KDF mạnh, salt riêng, MFA hay rate limiting. Chính sách tốt phải **làm chậm kẻ tấn công mà không cho phép họ dễ dàng khóa người dùng hợp lệ**, và phải hoạt động nhất quán trên toàn hệ thống.

## 1. Account lockout giải quyết vấn đề gì?

Kẻ tấn công có thể thử đoán mật khẩu theo nhiều cách:

- **Brute-force:** thử nhiều tổ hợp cho một tài khoản.
- **Password spraying:** thử một số mật khẩu phổ biến trên nhiều tài khoản để tránh vượt ngưỡng theo từng account.
- **Credential stuffing:** thử cặp username/password đã bị lộ từ dịch vụ khác.
- **Distributed guessing:** phân tán request qua nhiều IP, thiết bị hoặc node để vượt bộ đếm cục bộ.
- **Targeted guessing:** thử một số password có liên quan đến nạn nhân, thường với tốc độ thấp.

Account lockout chủ yếu làm giảm số lần thử đối với **một định danh tài khoản** trong một khoảng thời gian. Nó hữu ích khi kẻ tấn công tập trung vào một account, nhưng có thể không đủ trước password spraying hoặc credential stuffing phân tán.

| Kỹ thuật | Đối tượng giới hạn | Vai trò |
|---|---|---|
| **Account lockout** | Một account hoặc credential identity | Hạn chế thử lặp lại trên cùng tài khoản |
| **IP/source rate limit** | Địa chỉ nguồn hoặc mạng | Giảm request dồn dập từ một nguồn |
| **Device/session throttling** | Client/device/browser context | Làm chậm một client cụ thể, nếu tín hiệu đủ tin cậy |
| **Global rate limit** | Toàn dịch vụ/tenant/route | Bảo vệ capacity và giảm tấn công phân tán |
| **Progressive delay** | Một account hoặc luồng xác thực | Tăng thời gian chờ sau nhiều lần sai |
| **MFA/step-up challenge** | Tài khoản có tín hiệu rủi ro | Yêu cầu thêm bằng chứng xác thực |
| **Password KDF** | Mỗi phép thử mật khẩu | Tăng chi phí đoán hash ngoại tuyến |

Không cơ chế nào thay thế hoàn toàn cơ chế khác. **KDF mạnh bảo vệ password hash khi database bị lộ; lockout và rate limit kiểm soát các lần thử online**. Nếu database hash bị đánh cắp, attacker có thể thử offline mà không gọi endpoint login nên account lockout không tham gia.

## 2. Threat model: khóa tài khoản cũng có thể là một cuộc tấn công

Giả sử hệ thống khóa account sau 5 lần nhập sai. Attacker biết email nạn nhân nhưng không biết password:

~~~text
Attacker -> POST /login, username=victim, password=wrong-1
Attacker -> POST /login, username=victim, password=wrong-2
Attacker -> POST /login, username=victim, password=wrong-3
Attacker -> POST /login, username=victim, password=wrong-4
Attacker -> POST /login, username=victim, password=wrong-5

Result: victim bị khóa, dù attacker không hề đoán được password.
~~~

Đây là **lockout denial of service**. Nếu account có quyền cao hoặc được dùng cho nghiệp vụ quan trọng, attacker có thể làm gián đoạn công việc bằng một request script đơn giản.

### Những tài sản và hành động cần bảo vệ

- **Khả năng đăng nhập:** người dùng hợp lệ vẫn có thể truy cập khi bị nhập sai vô tình hoặc bị nhắm mục tiêu.
- **Credential:** không để brute-force/password spraying dễ dàng.
- **Tính sẵn sàng của auth service:** không để hàng triệu phép KDF làm cạn CPU/RAM.
- **Trạng thái account:** không bị đổi từ ACTIVE sang LOCKED bởi một request không đáng tin mà không có kiểm soát.
- **Recovery:** attacker không thể dùng lockout để ép nạn nhân đi qua luồng khôi phục yếu hơn.
- **Quyền admin/support:** nhân viên không thể tùy tiện mở khóa hoặc bỏ MFA mà không có audit.

### Các kịch bản tấn công

| Kịch bản | Mục tiêu | Rủi ro |
|---|---|---|
| Gửi password sai cho một nạn nhân | Kích hoạt lockout | DoS nhắm vào account |
| Password spraying trên nhiều account | Tránh ngưỡng mỗi account | Không account nào vượt threshold nhưng nhiều người bị thử |
| Credential stuffing phân tán | Tận dụng mật khẩu tái sử dụng | Đăng nhập trái phép nếu credential đúng |
| Đánh vào endpoint login/reset | Làm quá tải KDF, DB, limiter | DoS toàn dịch vụ |
| Gửi login cho account không tồn tại | Đo phản hồi và latency | Account enumeration |
| Gây khóa admin rồi giả danh support | Tận dụng quy trình mở khóa | Social engineering và privilege escalation |
| Tấn công shared rate limiter | Làm limiter lỗi hoặc tăng latency | Fail-open hoặc khóa nhầm diện rộng |

**Lockout không được xem là bằng chứng account đã bị chiếm quyền.** Nó chỉ là một tín hiệu: có nhiều lần xác thực thất bại theo cách đếm của hệ thống. Nguyên nhân có thể là người dùng quên mật khẩu, thiết bị cũ, autofill sai, password manager lỗi hoặc tấn công.

## 3. Chọn loại lockout phù hợp

Không phải mọi chính sách khóa đều giống nhau. Trước khi đặt threshold, cần xác định chính xác hệ thống sẽ khóa gì, trong bao lâu và ai có thể gỡ.

| Kiểu chính sách | Hành vi | Ưu điểm | Nhược điểm |
|---|---|---|---|
| **Hard lockout** | Khóa tới khi admin hoặc recovery mở | Chặn thử tiếp trên account | Dễ bị lợi dụng để DoS; tăng tải support |
| **Temporary lockout** | Khóa trong thời gian hữu hạn | Tự phục hồi sau cooldown | Có thể gây gián đoạn; attacker có thể lặp lại |
| **Progressive delay** | Tăng thời gian chờ theo số lần sai | Ít gây lockout tuyệt đối, giảm tốc độ thử | Phải kiểm soát retry và trạng thái phân tán |
| **Risk-based step-up** | Yêu cầu MFA/challenge khi có tín hiệu rủi ro | Hạn chế khóa account vô cớ | Cần thiết kế challenge và recovery an toàn |
| **Hybrid** | Kết hợp delay, limiter, challenge và khóa ngắn khi cần | Cân bằng bảo vệ và UX | Phức tạp hơn, cần quan sát và kiểm thử |

Với nhiều ứng dụng, **temporary lockout ngắn hoặc progressive delay kết hợp rate limit và MFA** có thể ít gây DoS hơn hard lockout vô thời hạn. Nhưng không có một ngưỡng hay thời gian khóa phù hợp cho mọi sản phẩm. Cần căn cứ threat model, loại tài khoản, mức độ rủi ro, yêu cầu tuân thủ và dữ liệu vận hành.

### Lockout account khác khóa credential

Một account có thể có nhiều phương thức đăng nhập: password, passkey, SSO, recovery hoặc MFA. Nếu khóa toàn bộ account sau password sai, có thể vô tình chặn một phương thức an toàn khác. Cần xác định trạng thái áp dụng cho:

- **Password credential:** giới hạn riêng số lần verify password.
- **Account authentication:** trạng thái chung của account.
- **MFA factor:** số lần nhập OTP/recovery code sai.
- **Recovery challenge:** số lần thử token hoặc thông tin khôi phục.
- **Admin/security hold:** khóa do quyết định bảo mật hoặc điều tra.

Không dùng chung một counter cho tất cả yếu tố nếu không có lý do rõ. Một kẻ tấn công không nên có thể làm mất khả năng dùng passkey chỉ bằng cách gửi password sai.

## 4. Threshold, time window và lock duration

Một chính sách cần ít nhất ba khái niệm:

1. **Failure threshold:** số lần thất bại được tính trước khi kích hoạt delay/lockout/challenge.
2. **Observation window:** khoảng thời gian dùng để đếm thất bại.
3. **Lock duration/cooldown:** thời gian hạn chế xác thực sau khi vượt ngưỡng.

Ví dụ minh họa:

~~~text
failure_threshold = 5
observation_window = 10 minutes
temporary_lock_duration = 5 minutes
~~~

Các số này **chỉ để minh họa cách mô tả policy**, không phải khuyến nghị mặc định. Nếu một account có 5 lần sai trong 10 phút, hệ thống có thể chuyển sang cooldown hoặc step-up challenge theo policy.

### Sliding window và fixed window

| Cách đếm | Mô tả | Điểm cần chú ý |
|---|---|---|
| **Fixed window** | Đếm theo các ô thời gian cố định | Có thể thử nhiều lần sát ranh giới hai window |
| **Sliding window** | Chỉ tính sự kiện trong khoảng thời gian trượt | Chính xác hơn nhưng cần lưu/ước lượng timestamp |
| **Token bucket** | Tích lũy token, mỗi request tiêu thụ token | Phù hợp rate limiting, không tự đồng nghĩa account lockout |
| **Exponential backoff** | Tăng delay theo số lần thất bại | Cần cap thời gian và quy tắc reset |

Fixed window dễ triển khai nhưng có thể có hiệu ứng ranh giới: nếu window 10 phút reset đúng lúc, attacker có thể gửi một nhóm request cuối window và nhóm khác ngay đầu window. Sliding window hoặc thuật toán limiter phù hợp có thể giảm hiệu ứng này.

### Đếm những gì?

Policy nên quy định rõ:

- Sai password có tăng counter không? **Có**, thường là sự kiện chính.
- Sai username/account không tồn tại có được xử lý với chi phí và phản hồi tương đương không? Cần chống enumeration.
- MFA sai có dùng counter riêng không? **Nên tách theo factor/challenge**.
- Request bị rate limit trước khi chạy KDF có tăng password failure counter không? Thường không nên coi là một lần verify password sai; ghi nhận limiter event riêng.
- Timeout mạng, DB lỗi hoặc KMS không khả dụng có tăng counter không? **Không nên tự động coi là password sai**, vì người dùng có thể không hề được xác minh.
- Account disabled/locked có tăng counter login sai không? Cần quy tắc rõ, tránh cho attacker tạo metric giả hoặc kéo dài lockout vô hạn.

Không cộng mọi HTTP 401/429/5xx vào một counter. Phải phân biệt **password mismatch**, **MFA mismatch**, **rate-limit rejection**, **service error** và **policy denial**.

## 5. Progressive delay và exponential backoff

Thay vì khóa cứng ngay sau một số lần sai, hệ thống có thể tăng thời gian chờ:

~~~text
failure 1-2: no extra delay (still subject to normal rate limit)
failure 3:   1 second
failure 4:   2 seconds
failure 5:   4 seconds
failure 6:   8 seconds
...
cap:         15 minutes
~~~

Đây là ví dụ mô tả cơ chế, không phải policy mặc định. Một hàm khái niệm:

\[
d(n)=\min(d_{\max},d_0 \times 2^{\max(0,n-n_0)})
\]

Trong đó:

- `n` là số lần xác thực sai liên tiếp hoặc số mức đã vượt.
- `d_0` là delay ban đầu.
- `n_0` là ngưỡng bắt đầu tăng delay.
- `d_{\max}` là giới hạn tối đa để tránh thời gian chờ tăng vô hạn.

### Các điều cần kiểm soát

- **Cap delay:** không để một lỗi cũ khiến account bị chờ hàng ngày hoặc hàng tháng.
- **Reset policy:** xác định khi nào counter/delay giảm hoặc xóa sau xác thực thành công.
- **Attacker-triggered delay:** nếu delay áp dụng toàn account, attacker vẫn có thể làm chậm nạn nhân. Cần kết hợp tín hiệu khác.
- **Concurrent requests:** hai node cùng đọc counter có thể tính delay sai nếu cập nhật không nguyên tử.
- **Retry storm:** client tự động retry liên tục có thể làm tăng tải; trả hướng dẫn thử lại an toàn khi có thể mà không lộ thông tin account.
- **Timing:** delay không nên tạo khác biệt rõ giúp attacker dò account tồn tại.

**Progressive delay không phải hàm chờ đồng bộ trong request handler để bảo vệ hệ thống.** Giữ worker/connection mở trong thời gian chờ có thể làm cạn tài nguyên. Tốt hơn là ghi thời điểm được thử lại và từ chối sớm hoặc yêu cầu thử lại sau, theo thiết kế.

## 6. Không để attacker dễ khóa nạn nhân

Đây là yêu cầu thiết kế quan trọng nhất của account lockout.

### 6.1. Hạn chế hard lockout do password sai đơn thuần

Nếu policy cho phép bất kỳ request nào khóa account trong thời gian dài, attacker chỉ cần biết identifier. Có thể:

- Ưu tiên **progressive delay hoặc step-up** trước khi hard lock.
- Dùng lockout ngắn, có cap và tự phục hồi.
- Áp dụng threshold khác nhau theo mức rủi ro/tài khoản, nhưng không tiết lộ tier ra ngoài.
- Dùng thêm tín hiệu nguồn, device và hành vi, không chỉ account identifier.
- Có recovery cho người dùng hợp lệ nhưng không cho phép attacker dễ bypass bằng email/SMS yếu.

### 6.2. Không dựa vào IP duy nhất

IP có thể thay đổi, chia sẻ qua NAT/VPN/proxy hoặc được phân tán qua botnet. Một IP limit quá chặt có thể khóa nhầm nhiều người dùng hợp lệ cùng mạng; một IP limit quá rộng không ngăn credential stuffing.

### 6.3. Dùng challenge/step-up đúng cách

Khi có rủi ro, hệ thống có thể yêu cầu MFA/passkey hoặc một challenge bổ sung. Challenge phải:

- Gắn với account, purpose, phiên/attempt và TTL.
- Có single-use/replay protection phù hợp.
- Có rate limit riêng.
- Không biến recovery yếu thành đường vòng bỏ qua password/MFA.
- Không tiết lộ account tồn tại qua phản hồi khác biệt.

### 6.4. Recovery không được trở thành lối bypass

Nếu account bị khóa, đừng tự động mở bằng một link reset có TTL dài, token đoán được hoặc quy trình support chỉ hỏi thông tin cá nhân công khai. Recovery phải có **bằng chứng quyền kiểm soát đủ mạnh**, rate limit và audit.

### 6.5. Thông báo cho người dùng nhưng không tiết lộ cho attacker

Thông báo bảo mật có thể gửi qua kênh đã xác minh, ví dụ email/ứng dụng đã đăng ký. Nội dung nên nói có hoạt động đăng nhập bất thường hoặc tài khoản cần bước xác minh; tránh gửi password, OTP, reset token hoặc chi tiết cho phép attacker xác định threshold chính xác.

## 7. Kết hợp account lockout với rate limiting đa chiều

Một hệ thống vững hơn dùng nhiều giới hạn với phạm vi khác nhau:

| Dimension | Ví dụ key | Mục tiêu |
|---|---|---|
| Account | HMAC(normalized account identifier) | Giảm thử lặp lại trên cùng account |
| Source IP/network | IP prefix hoặc network identity theo policy | Giảm burst từ một nguồn |
| Device/session | Device token hoặc client context đã được đánh giá | Phát hiện client lặp lại |
| Tenant/organization | Tenant ID | Ngăn một tenant bị tấn công làm ảnh hưởng toàn cụm |
| Global route | Login endpoint/service | Bảo vệ tổng capacity |
| KDF capacity | Semaphore/worker pool | Giới hạn CPU/RAM cho verify/hash |
| MFA/recovery challenge | Challenge ID/account/factor | Ngăn brute-force OTP và reset token |

**Không nên dùng raw email/username làm Redis key công khai** nếu không cần. Có thể tạo key nội bộ bằng HMAC với secret được quản lý riêng, trên identifier đã canonicalize theo đúng chính sách định danh. HMAC key không phải password pepper và phải có kế hoạch rotation.

### Ví dụ minh họa tấn công phân tán

Nếu mỗi node cho phép 10 request/phút theo account trong bộ nhớ riêng và có 20 node, attacker có thể phân tán request để vượt giới hạn tổng dự kiến. Con số thực tế phụ thuộc routing và policy, nhưng bài học là **local counter không phải global counter**.

### Các lớp giới hạn

~~~mermaid
flowchart TD
    A["Login request"] --> B["TLS, request size, syntax checks"]
    B --> C["Edge / IP / network limiter"]
    C --> D["Shared account + tenant limiter"]
    D --> E["Per-node KDF admission control"]
    E --> F["Read credential + validate hash metadata"]
    F --> G["Password KDF verify"]
    G --> H{"Password đúng?"}
    H -->|Không| I["Atomic failure state update"]
    H -->|Có| J["MFA / risk / account-state checks"]
    J --> K{"Đủ điều kiện?"}
    K -->|Không| L["Restricted challenge / deny"]
    K -->|Có| M["Issue session with current security state"]
~~~

Limiter phải chạy **trước KDF đắt** nếu có thể. Nhưng không nên trả lời quá sớm theo cách làm lộ account existence; với account không tồn tại, có thể dùng đường xử lý giả phù hợp và giới hạn tài nguyên để giảm khác biệt. Dummy KDF cũng phải có quota, không được biến thành DoS vector.

## 8. Password KDF làm lockout và capacity quan trọng hơn

Password KDF được thiết kế tốn thời gian/tài nguyên cho mỗi phép thử. Argon2id và scrypt còn dùng bộ nhớ đáng kể. Đây là lợi ích trước dò đoán offline, nhưng endpoint login phải kiểm soát số phép KDF đồng thời.

Giả sử một cấu hình Argon2id dùng khoảng **64 MiB** memory cost cho mỗi phép verify và một node cho phép 8 phép đồng thời:

\[
M_{\mathrm{KDF}} \approx 64\ \mathrm{MiB} \times 8 = 512\ \mathrm{MiB}
\]

Đây là ước lượng vùng làm việc cấu hình, chưa gồm heap/runtime, native overhead, HTTP buffers và hệ điều hành. Nếu 10 node đều chạy đủ tải, tổng vùng làm việc có thể khoảng 5 GiB, nhưng **một node vẫn có thể OOM trước khi toàn cụm hết RAM**.

### Thứ tự xử lý login nên rõ

1. Kiểm tra TLS, kích thước request, kiểu dữ liệu và rate limit rẻ.
2. Kiểm tra shared limiter/account risk state.
3. Xin suất KDF từ semaphore/worker pool hữu hạn.
4. Đọc credential theo nguồn có thẩm quyền hoặc consistency phù hợp.
5. Validate thuật toán/cost/salt metadata trước khi chạy.
6. Thực hiện verify bằng thư viện password KDF.
7. Cập nhật failure state nguyên tử nếu mismatch.
8. Nếu đúng, kiểm tra MFA/account state/session epoch trước cấp quyền.

Không để hàng đợi vô hạn chứa request body và plaintext password. Khi quá tải, từ chối hoặc trì hoãn request theo policy thay vì giữ bí mật trong RAM lâu hơn.

### Không được hạ work factor để né lockout/DoS

- Không tự chuyển Argon2id sang SHA-256 trực tiếp khi tải tăng.
- Không tạo hash mới với cost thấp hơn trên một số node.
- Không bỏ KDF verify để “giữ uptime”.
- Không cho client chọn cost.
- Không để metadata KDF trong record bị sửa điều khiển memory allocation không giới hạn.

**Rate limit và admission control bảo vệ dịch vụ online; KDF cost bảo vệ hash offline.** Cần giữ cả hai mục tiêu.

## 9. Đếm thất bại đúng cách

Một failure counter có thể được cập nhật từ nhiều node. Nếu triển khai không nguyên tử, các request đồng thời có thể làm mất hoặc đếm sai sự kiện.

Ví dụ lỗi:

~~~text
Counter hiện tại = 4, threshold = 5

Node A đọc 4
Node B đọc 4
Node A ghi 5
Node B ghi 5

Hai lần sai nhưng counter chỉ tăng một lần.
~~~

Đây là **lost update**. Nếu trạng thái khóa được tính từ counter, attacker có thể khai thác concurrency để vượt threshold.

### Atomic increment và window

Có thể dùng:

- Redis Lua script/atomic command với TTL và policy rõ.
- Database transaction với row lock hoặc atomic update.
- Một dịch vụ limiter chuyên dụng có semantics được kiểm thử.

Không tách lệnh tăng counter và đặt TTL thành hai thao tác không bảo vệ nếu crash giữa chừng có thể để counter không hết hạn. Dùng script/transaction đảm bảo increment và TTL được thiết lập theo logic nguyên tử.

### Mã giả cập nhật trạng thái

~~~text
function recordPasswordFailure(accountKey, now):
    atomically:
        state = loadOrCreateState(accountKey)

        if state.windowExpired(now):
            state.failureCount = 0
            state.windowStartedAt = now

        state.failureCount += 1

        if state.failureCount >= policy.threshold:
            state.nextAllowedAt = max(
                state.nextAllowedAt,
                now + policy.cooldownFor(state.failureCount)
            )

        saveWithTTL(state, policy.stateRetention)
        return publicDecisionWithoutAccountDetails(state)
~~~

Đây là mã giả; implementation phải xử lý atomicity, clock source, TTL, key rotation và concurrency. Hàm quyết định phản hồi công khai không nên trả ra threshold/counter hoặc tiết lộ account tồn tại.

### Khi nào reset counter?

Không có một quy tắc duy nhất. Các lựa chọn:

- Xóa counter sau đăng nhập password thành công.
- Giảm dần theo thời gian thay vì xóa ngay.
- Giữ một tín hiệu rủi ro trong thời gian dài hơn, nhưng tách khỏi counter lockout đang ảnh hưởng UX.
- Giữ audit event riêng ngay cả khi counter được reset.

**Đăng nhập thành công không nhất thiết xóa mọi bằng chứng rủi ro.** Nếu một tài khoản vừa có nhiều lần thử bất thường rồi đăng nhập đúng, có thể cần MFA, thông báo hoặc theo dõi tăng cường.

## 10. Account không tồn tại và chống enumeration

Nếu endpoint phản hồi:

~~~text
Account tồn tại, password sai: "Tài khoản đã bị khóa."
Account không tồn tại:         "Không tìm thấy người dùng."
~~~

attacker có thể liệt kê tài khoản. Khác biệt về status code, body, kích thước response, header hoặc thời gian xử lý cũng có thể làm lộ thông tin.

### Phản hồi công khai

Nên dùng thông điệp trung tính, ví dụ:

> Không thể đăng nhập bằng thông tin đã cung cấp. Hãy kiểm tra lại hoặc sử dụng quy trình khôi phục tài khoản.

Với trạng thái có rủi ro cao, có thể yêu cầu step-up mà không nêu cụ thể account có bị khóa hay không. Thông báo chi tiết có thể gửi qua **kênh đã xác minh** của người dùng.

### Dummy state cho account không tồn tại

Một hệ thống có thể duy trì state giả hoặc dùng đường xử lý tương tự cho định danh không tồn tại để giảm timing enumeration. Nhưng:

- Không cần lưu một hàng account giả lâu dài trong database.
- Dummy KDF phải nằm trong global/per-node capacity budget.
- Không tạo counter giả không giới hạn cho mọi chuỗi identifier do attacker gửi.
- Không trả ra counter, threshold hoặc thời gian khóa chính xác.
- Đừng cố làm mọi request có latency giống hệt tuyệt đối bằng cách chờ đồng bộ dài; điều đó có thể tạo DoS.

Chống enumeration cần phối hợp **response design, timing, rate limit và monitoring**, không chỉ một câu thông báo chung.

## 11. Tách password failure khỏi MFA và recovery failure

Password, OTP, recovery code, passkey và reset token có entropy/đặc tính khác nhau. Dùng chung một counter có thể khiến chính sách khó hiểu hoặc dễ bị DoS.

| Sự kiện | Counter/state nên theo dõi | Ghi chú |
|---|---|---|
| Password sai | Password failure state theo account | KDF đã chạy và mismatch |
| Password đúng | Success event, có thể giảm/reset counter theo policy | Chưa đủ nếu MFA bắt buộc |
| TOTP sai | MFA challenge attempt state | Gắn với challenge/factor, TTL ngắn |
| Recovery code sai | Recovery attempt state | Rate limit rất chặt, không lộ code |
| Reset token sai/hết hạn | Reset challenge state | Không tăng password failure counter |
| Request bị limiter từ chối | Rate-limit event | Không coi là password mismatch |
| DB/KMS timeout | Infrastructure failure | Không coi là người dùng nhập sai |
| MFA provider lỗi | Dependency failure | Không bypass MFA, không đổ lỗi người dùng |

### Không khóa toàn bộ account chỉ vì một OTP sai

Nếu OTP có một số lượng mã có thể đoán trong cửa sổ ngắn, cần limiter riêng và chống replay. Nhưng một OTP sai không nên mặc nhiên làm password credential bị khóa dài hạn nếu người dùng còn đường xác thực khác và threat model không yêu cầu.

Tương tự, không để người biết username gửi nhiều reset token sai để khóa password login. Các luồng cần **tách state và có rate limit phù hợp**.

## 12. Khi đăng nhập thành công, xử lý counter thế nào?

Một số chính sách:

### Reset ngay

Sau khi password và MFA thành công, xóa failure counter hiện hành. Đơn giản và dễ hiểu, nhưng có thể mất tín hiệu nếu attacker liên tục thử rồi có một lần đăng nhập hợp lệ.

### Giảm dần

Giảm counter hoặc để hết hạn theo thời gian. Có thể giữ tín hiệu rủi ro lâu hơn, nhưng cần tránh account bị delay quá dài do lịch sử xa.

### Tách counter khỏi risk history

Đây thường là cách phân tách rõ:

- **Lockout counter:** state ngắn hạn quyết định delay/temporary restriction.
- **Security event history:** audit các lần thất bại đáng chú ý theo retention.
- **Risk score:** tín hiệu tổng hợp cho step-up/alert, không trực tiếp là nguồn duy nhất để khóa.

Không giữ raw password hoặc password hash trong event history. Lưu loại sự kiện, timestamp, account pseudonymous key, source metadata theo chính sách và kết quả xử lý.

## 13. Recovery và mở khóa an toàn

Một cơ chế lockout hữu ích phải có cách khôi phục cho người dùng hợp lệ. Nhưng mở khóa không được trở thành đường tắt bỏ qua xác thực.

### Các lựa chọn recovery

- Chờ temporary lockout hết hạn.
- Xác minh bằng MFA/passkey đã đăng ký.
- Thực hiện password reset qua token đủ entropy, TTL, single-use.
- Dùng recovery code được cấp trước và có cơ chế chống replay.
- Với account đặc quyền, yêu cầu quy trình support/admin có phê duyệt và audit.

### Những điều không nên làm

- Mở khóa chỉ bằng cách trả lời thông tin cá nhân dễ tìm.
- Cho support đọc hoặc yêu cầu người dùng gửi password/OTP qua ticket.
- Gửi reset token raw vào log hoặc kênh chat.
- Cho phép reset password nhưng giữ mọi refresh token nghi bị lộ mà không đánh giá.
- Tự động bỏ MFA khi account bị lockout.
- Đặt thời hạn recovery quá dài mà không có rate limit.

### Mở khóa bởi admin/support

Nếu tổ chức cho phép nhân viên mở khóa:

1. Phân quyền theo vai trò và scope; không phải mọi support agent đều mở khóa admin.
2. Ghi audit ai yêu cầu, ai duyệt, account nào và lý do.
3. Với tài khoản nhạy cảm, dùng dual control hoặc phê duyệt bổ sung.
4. Không cho phép thao tác này tắt MFA, xóa security event hoặc thay recovery channel trong cùng một bước không kiểm soát.
5. Thông báo qua kênh tin cậy khi có hành động quản trị bất thường.

## 14. Account lockout trong hệ thống phân tán

Nếu mỗi node chỉ giữ counter trong RAM, attacker có thể luân phiên request qua load balancer để vượt ngưỡng. Ngược lại, nếu mỗi node nhận một phần counter nhưng TTL hoặc clock khác nhau, account có thể bị khóa không nhất quán.

### Mô hình trạng thái chia sẻ

~~~text
Auth node A ----+
Auth node B ----+---- Shared atomic limiter / account security state
Auth node C ----+
                        |
                        +-- failure count / window
                        +-- next_allowed_at
                        +-- risk signals
                        +-- TTL / policy version
~~~

Shared store cần có:

- **Atomic increment/compare/update**.
- TTL và expiration semantics rõ.
- Chống key collision và identifier normalization sai.
- Phân quyền network/service account tối thiểu.
- Giới hạn cardinality để attacker không tạo hàng triệu key rác.
- Backup/retention phù hợp, không lưu dữ liệu nhạy cảm không cần thiết.
- Kịch bản khi shared store chậm hoặc mất kết nối.

### Local + global controls

Một kiến trúc thường dùng:

- **Local KDF semaphore:** bảo vệ RAM/CPU từng node.
- **Shared account limiter:** chống thử lặp lại trên account qua nhiều node.
- **Edge/source limiter:** giảm burst theo nguồn.
- **Global route/tenant budget:** bảo vệ toàn dịch vụ.

Không dựa vào sticky session như cơ chế chính. Node có thể restart, scale down, failover hoặc request có thể được định tuyến lại.

### Khi shared limiter không khả dụng

Chính sách fail-open có thể làm brute-force tăng đột biến; fail-closed có thể khiến login của cả hệ thống ngừng hoạt động. Cần thiết kế degraded mode trước:

- Hạ quota local tạm thời trong phạm vi được phê duyệt.
- Giữ KDF concurrency chặt.
- Ưu tiên chức năng recovery/MFA theo mức rủi ro.
- Từ chối hoặc trì hoãn request mới khi không thể áp dụng kiểm soát bắt buộc.
- Phát cảnh báo vận hành và đo thời gian lỗi.

Không tự động bỏ toàn bộ rate limit hoặc khóa mọi account khi shared limiter timeout. Đây là quyết định security/availability cần có policy và diễn tập.

## 15. Password KDF và lockout: hai tầng chống đoán khác nhau

Password KDF như Argon2id, bcrypt, scrypt và PBKDF2 có nhiệm vụ làm **mỗi phép đoán offline** tốn tài nguyên. Account lockout và rate limit làm giảm **số lần thử online** trên dịch vụ.

| Kịch bản | KDF | Lockout/rate limit |
|---|---|---|
| Database password hash bị lấy | Rất quan trọng | Không tham gia nếu attacker đoán offline |
| Attacker gọi login endpoint liên tục | Tăng cost mỗi lần verify | Giới hạn số request và thời gian thử |
| Password spraying nhiều account | Mỗi record có KDF riêng | Cần global/tenant/source controls, không chỉ per-account lockout |
| Credential stuffing bằng password đúng | KDF verify sẽ thành công | Cần MFA/risk/device/session controls |
| DoS bằng password sai | KDF có thể làm server quá tải | Admission control, rate limit và cooldown |
| Attacker cố khóa nạn nhân | Không ngăn được việc gửi request sai | Thiết kế tránh hard lockout dễ kích hoạt |

### Đừng nhầm số lần sai với cost của KDF

Tăng Argon2id memory/time cost không phải cách thay thế lockout. Giảm threshold không phải cách làm hash chống cracking tốt hơn. Hai cơ chế cần được hiệu chuẩn độc lập:

- KDF theo benchmark, RAM/CPU và yêu cầu bảo mật.
- Rate limit/lockout theo threat model online, UX và năng lực dịch vụ.

### Rehash không nên làm tăng failure counter

Khi password đúng, hệ thống có thể cần rehash bản ghi cũ sang policy mới. Nếu thao tác rehash/DB commit lỗi, **đừng ghi nhận là password sai**. Đây là lỗi hạ tầng/migration riêng. Tương tự, nếu verify timeout do KDF worker quá tải, không tự động tăng failure count như người dùng nhập sai.

## 16. Pseudocode: login có rate limit và lockout

Ví dụ dưới đây mô tả luồng tổng quát. Các hàm limiter, store, KDF semaphore và session là interface giả định, không phải code có thể copy trực tiếp vào production.

~~~text
function login(identifier, candidatePassword, requestContext):
    validateRequestShapeAndSize(candidatePassword)
    applyEdgeRateLimit(requestContext.source)

    accountKey = keyedIdentifier(identifier)
    accountState = sharedState.get(accountKey)

    if accountState.isTemporarilyRestricted(now()):
        return genericLoginFailureWithSafeRetryGuidance()

    applySharedAccountAttemptBudget(accountKey)
    applyTenantAndGlobalBudget(requestContext.tenant)

    withBoundedKdfPermit():
        credential = authoritativeCredentialLookup(accountKey)
        record = credential or approvedDummyCredential
        validateHashFormatAndCostBounds(record)
        matched = passwordVerifier(record.algorithm).verify(
            record,
            prepareByStoredEncodingPolicy(candidatePassword, record)
        )

    if not credential or not matched:
        if credential:
            atomicRecordPasswordMismatch(accountKey, now())
        else:
            applyBoundedDummyFailureHandling(accountKey)
        return genericLoginFailure()

    if accountState.requiresStepUp or account.requiresMfa:
        challenge = createRestrictedChallenge(accountKey, credential.version)
        return genericStepUpResponse(challenge)

    currentState = authoritativeAccountSecurityState(accountKey)
    if currentState.credentialVersion != credential.version:
        return genericLoginFailureOrFreshAuthentication()
    if currentState.disabled or currentState.resetRequired:
        return genericLoginFailureOrRecovery()

    atomicClearOrReduceLockoutCounter(accountKey)
    return issueSessionBoundToCurrentSecurityState(currentState)
~~~

### Những điều mã giả chưa triển khai

- Hàm keyed identifier phải dùng canonicalization identifier nhất quán và HMAC key được quản lý riêng; không dùng password hoặc pepper.
- Shared state cần atomic operations, TTL và policy version.
- Attempt budget không nên khóa account chỉ vì request chưa tới KDF nếu điều đó mở DoS.
- Dummy credential cần có cost được giới hạn và quota.
- Password verifier phải validate algorithm/cost trước KDF.
- Failure state cần cập nhật nguyên tử trên toàn cụm.
- Current security state phải có freshness guarantee phù hợp; một lần đọc cache stale không đủ cho account vừa reset.
- Challenge MFA có scope hẹp, TTL và replay protection; không phải full session.
- Response công khai phải hạn chế account enumeration.

## 17. Ví dụ Redis: counter nguyên tử có TTL

Một lỗi triển khai phổ biến là:

~~~javascript
const count = await redis.incr(key);
if (count === 1) {
  await redis.expire(key, windowSeconds);
}
~~~

Nếu tiến trình chết sau lệnh tăng counter nhưng trước khi đặt TTL, key có thể tồn tại lâu hơn dự kiến. Cần gói thao tác increment + TTL trong **một script/transaction atomic** theo semantics của Redis đang sử dụng.

Mã giả Lua minh họa:

~~~lua
-- KEYS[1] = limiter key
-- ARGV[1] = window TTL seconds
-- Return the updated count.
local count = redis.call('INCR', KEYS[1])
if count == 1 then
  redis.call('EXPIRE', KEYS[1], tonumber(ARGV[1]))
end
return count
~~~

Script này chỉ minh họa **fixed-window counter**. Nó chưa triển khai sliding window, lock duration, atomic compare với account state, key cardinality controls hay degraded mode. Nếu cần cập nhật nhiều trường cùng nhau, phải thiết kế một script/transaction phù hợp và kiểm tra semantics/cluster key-slot của Redis deployment.

### Key nên được tạo thế nào?

Ví dụ khái niệm:

~~~text
accountLimiterKey =
  "auth-fail:" + HMAC(rateLimitKeyVersion, canonicalAccountIdentifier)
~~~

Không dùng raw password, raw email hoặc session token làm key. Canonicalization phải theo chính sách định danh tài khoản; không áp dụng quy tắc chuẩn hóa password cho email/username và ngược lại.

## 18. Mã giả state machine của lockout

Một state machine giúp phân biệt trạng thái tài khoản và quyết định public response:

~~~mermaid
stateDiagram-v2
    [*] --> ACTIVE
    ACTIVE --> DELAYED: failures cross soft threshold
    DELAYED --> ACTIVE: cooldown / valid auth
    DELAYED --> STEP_UP: risk threshold
    STEP_UP --> ACTIVE: challenge success + policy checks
    STEP_UP --> TEMP_LOCKED: repeated challenge failures
    ACTIVE --> TEMP_LOCKED: hard threshold / high risk
    TEMP_LOCKED --> ACTIVE: expiry + fresh checks
    TEMP_LOCKED --> RECOVERY_REQUIRED: repeated abuse / policy
    RECOVERY_REQUIRED --> ACTIVE: approved recovery + security checks
    RECOVERY_REQUIRED --> DISABLED: account deactivation decision
~~~

### State không đồng nghĩa HTTP response

Một account có thể ở trạng thái TEMP_LOCKED, nhưng response công khai vẫn là thông báo đăng nhập chung. Một account không tồn tại có thể nhận response tương tự mà không tạo record account thật. Không để frontend quyết định trạng thái khóa dựa trên text hoặc một field do client tự gửi.

### TTL và state retention

- Failure counter có thể có TTL ngắn theo observation window.
- Lock state có thể tồn tại tới next_allowed_at hoặc thời điểm được phê duyệt.
- Security audit history có retention khác, không xóa khi counter reset.
- Risk signal có thể hết hạn theo policy riêng.
- Recovery-required state cần được lưu bền vững và có đường xử lý rõ, không phụ thuộc key Redis tạm.

Không đặt toàn bộ trạng thái account security trong cache có thể mất khi restart nếu việc mất cache khiến account đang bị hạn chế trở lại trạng thái không hạn chế mà không có kiểm tra khác.

## 19. Tài khoản đặc quyền và tenant quan trọng

Tài khoản admin, operator, service owner hoặc người có quyền truy cập dữ liệu nhạy cảm có thể cần policy mạnh hơn. Tuy nhiên, hard lockout đơn giản vẫn có thể tạo DoS hoặc làm gián đoạn vận hành.

Có thể áp dụng:

- MFA/passkey bắt buộc và phishing-resistant authentication nếu phù hợp.
- Threshold/delay riêng theo risk tier, không công khai tier.
- Alert sớm hơn khi có password spraying hoặc login bất thường.
- Quy trình mở khóa dual-control và audit.
- Giới hạn login theo mạng quản trị đáng tin nếu có, nhưng không xem IP là bằng chứng duy nhất.
- Break-glass account được quản lý riêng, giám sát mạnh và kiểm thử định kỳ.

**Không tạo một tài khoản break-glass có password yếu hoặc không MFA để tránh lockout.** Nếu cần đường khẩn cấp, nó phải có credential mạnh, quản lý ngoại tuyến phù hợp, quyền tối thiểu, cảnh báo và quy trình hậu kiểm.

## 20. Observability: đo tấn công mà không tạo thêm rủi ro

Một hệ thống cần biết lockout có đang chặn tấn công hay đang làm phiền người dùng hợp lệ.

| Metric | Ý nghĩa | Lưu ý |
|---|---|---|
| Password mismatch count | Số lần verify password sai | Phân biệt với timeout/service failure |
| Temporary lockout count | Số account bị hạn chế | Không log identifier thô trong metric label |
| Progressive delay distribution | Tác động UX và hiệu quả throttling | Quan sát p95/p99 thời gian đăng nhập |
| MFA step-up rate | Tỷ lệ yêu cầu thêm yếu tố | Theo dõi challenge failure/replay |
| Recovery request/success | Khả năng người dùng tự phục hồi | Cảnh giác recovery abuse |
| Source/ASN/device risk | Dấu hiệu tấn công phân tán | Tuân thủ privacy và retention |
| Shared limiter latency/error | Tình trạng dependency | Có degraded-mode alert |
| KDF queue depth/rejections | Quá tải CPU/RAM | Theo dõi từng node và toàn cụm |
| Lockout support tickets | False positive/DoS impact | Phân loại theo nguyên nhân |
| Admin unlock events | Rủi ro lạm quyền | Audit actor, approver và reason |

### Không log dữ liệu nhạy cảm

Không log:

- Plaintext password hoặc password hash đầy đủ.
- OTP, recovery code, reset token, session/refresh token.
- Pepper, API key hoặc raw secret.
- Full request body của endpoint login/reset.

Có thể ghi event code, thời gian, policy version, account pseudonymous ID, source metadata được phép và outcome. Nếu dùng HMAC identifier cho correlation, cần key version và quyền truy cập phù hợp.

### Cảnh báo false positive

Một đợt lockout tăng có thể do:

- Password manager lưu password cũ trên nhiều thiết bị.
- Một mobile client lỗi retry.
- SSO/password migration thay đổi luồng xác thực.
- Bot đang khóa nạn nhân.
- Credential stuffing thực sự.
- Shared limiter hoặc replica lỗi tạo counter sai.

Không tự động kết luận mọi account bị khóa đều đã bị chiếm quyền. Phải phân tích telemetry và các dấu hiệu độc lập.

## 21. Những anti-pattern thường gặp

| Anti-pattern | Vì sao nguy hiểm? | Hướng xử lý |
|---|---|---|
| Khóa vĩnh viễn sau 5 lần sai | Attacker có thể khóa nạn nhân | Temporary lockout, delay và recovery an toàn |
| Chỉ dùng IP rate limit | Botnet/VPN và NAT làm giới hạn sai | Kết hợp account/source/device/global |
| Chỉ dùng account lockout | Password spraying phân tán có thể tránh ngưỡng | Global/tenant/risk controls |
| Counter local trong từng node | Request phân tán vượt ngưỡng | Shared atomic state |
| Tăng counter khi DB/KMS timeout | Người dùng bị phạt dù password chưa được verify | Tách infrastructure failure |
| Đếm 429 như password sai | Counter sai và lockout vô cớ | Phân loại event |
| Đặt TTL bằng hai lệnh không atomic | Counter có thể không hết hạn | Script/transaction atomic |
| Chờ đồng bộ lâu trong request handler | Giữ worker/connection và gây DoS | Lưu next_allowed_at, reject/retry |
| Trả “account bị khóa” công khai | Account enumeration | Response trung tính |
| Cho support mở khóa không audit | Insider abuse/social engineering | RBAC, dual-control, audit |
| Reset password là bỏ MFA | Recovery thành bypass | Giữ policy MFA và recovery độc lập |
| Bỏ limiter khi Redis lỗi | Brute-force tăng đột biến | Degraded mode có policy |
| Dùng dummy KDF vô hạn cho account lạ | Attacker ép KDF resource | Quota và capacity controls |
| Hạ Argon2id cost khi tải cao | Hash mới yếu hơn | Admission control/capacity, không downgrade |
| Coi lockout là bằng chứng ATO | Khóa do lỗi người dùng cũng phổ biến | Kết hợp risk signals |
| Xóa mọi security history khi login thành công | Mất dấu hiệu tấn công | Tách counter ngắn hạn và audit history |
| Cùng counter cho password/MFA/reset | Một luồng gây khóa luồng khác | Tách factor/challenge state |
| Mở full session trước MFA | Có thể bypass MFA ở API khác | Restricted pre-auth state |
| Dựa cache stale sau reset | Password/lock state cũ còn hiệu lực | Authoritative security state check |
| Log raw email/password/hash | Tạo thêm dữ liệu nhạy cảm | Pseudonymous identifiers, redaction |

## 22. Tình huống thực hành

### Tình huống A — Attacker khóa tài khoản giám đốc

Hệ thống khóa account sau 5 password sai và giữ khóa tới khi support mở. Attacker biết email giám đốc, gửi 5 request sai mỗi sáng.

**Phân tích:** Đây là DoS nhắm vào account. Cần temporary restriction có cap, progressive delay, risk-based step-up và recovery an toàn; alert cho hoạt động lặp lại. Không để threshold chính xác trở thành cơ chế khóa vĩnh viễn từ xa.

### Tình huống B — Password spraying dưới threshold

Bot thử một password phổ biến trên 10.000 account, mỗi account chỉ một lần trong ngày.

**Phân tích:** Account lockout theo từng account không phát hiện đủ. Cần global/tenant/source/device signals, breached-password defense và MFA; phân tích pattern mà không công khai danh sách account.

### Tình huống C — Một NAT có nhiều người dùng

Văn phòng có hàng trăm nhân viên cùng dùng một public IP. IP limiter khóa cả mạng sau vài request sai.

**Phân tích:** IP chỉ là một tín hiệu, không phải định danh người dùng. Kết hợp account/device/tenant và quota thích hợp; tránh khóa cứng mọi account sau một lỗi từ NAT.

### Tình huống D — Redis hết kết nối

Shared limiter timeout. Một node fail-open toàn bộ, node khác fail-closed, khiến hành vi login không nhất quán.

**Phân tích:** Cần degraded-mode policy thống nhất, local KDF budget, quota tạm và alert. Không xử lý exception tùy tiện theo từng node.

### Tình huống E — Login request bị timeout khi KDF chạy

Node bị quá tải, verify timeout nhưng code tăng failure counter.

**Phân tích:** Đây không phải password mismatch. Ghi infrastructure/KDF capacity failure riêng, không phạt người dùng bằng lockout. Giới hạn KDF concurrency và trả lỗi thử lại an toàn.

### Tình huống F — Password manager dùng mật khẩu cũ

Người dùng có ba thiết bị; một thiết bị chưa đồng bộ password mới và liên tục login sai.

**Phân tích:** Lockout cứng dài hạn làm người dùng bị gián đoạn. Có thể áp dụng delay/cooldown, thông báo qua kênh đã xác minh và recovery có MFA; không gửi password mới trong email.

### Tình huống G — Attacker tạo hàng triệu identifier giả

Để làm Redis tăng bộ nhớ, bot gửi login với hàng triệu email không tồn tại, mỗi email một lần.

**Phân tích:** Counter key cardinality trở thành DoS vector. Cần quota theo source/global, TTL ngắn, HMAC key, kiểm soát key creation và dummy state có giới hạn; không tạo state vô hạn cho mọi chuỗi.

### Tình huống H — MFA sai làm khóa password

Một người nhập đúng password nhưng nhập OTP sai, counter chung khóa toàn bộ account.

**Phân tích:** Password failure và MFA challenge failure là hai loại sự kiện. Tách limiter/counter, ràng buộc challenge và giữ các phương thức an toàn khác nếu policy cho phép.

### Tình huống I — Admin support mở khóa

Support nhận cuộc gọi và mở khóa account admin chỉ dựa trên tên/email và câu trả lời thông tin cá nhân.

**Phân tích:** Đây là recovery yếu. Cần xác minh danh tính đủ mạnh, role scope, dual-control/audit và không bỏ MFA trong thao tác mở khóa.

### Tình huống J — KDF cost bị hạ khi cụm quá tải

Một node tự chuyển Argon2id memory cost xuống rất thấp để login vẫn phản hồi nhanh.

**Phân tích:** Tạo hash không đồng nhất và yếu hơn, có thể bị attacker kích hoạt bằng DoS. Giữ policy KDF; giảm concurrency/queue hoặc scale capacity, không downgrade.

### Tình huống K — Account không tồn tại phản hồi khác

Account tồn tại trả 423 Locked; account không tồn tại trả 404.

**Phân tích:** Enumeration trực tiếp. Dùng response công khai trung tính, giới hạn timing/side channel và thông báo chi tiết qua kênh tin cậy.

### Tình huống L — Login đúng sau nhiều lần sai

Một account có nhiều failure event rồi đăng nhập đúng với MFA.

**Phân tích:** Có thể reset counter lockout ngắn hạn theo policy, nhưng vẫn giữ security event/risk history đủ retention. Không xóa dấu vết để tránh điều tra hoạt động bất thường.

## 23. Bộ kiểm thử nghiệm thu

| Ca kiểm thử | Kết quả mong đợi |
|---|---|
| Một password sai | Ghi đúng password mismatch event |
| DB/KMS timeout | Không bị tính là password mismatch |
| Rate limit từ chối trước KDF | Ghi limiter event riêng, không tăng password failure counter sai |
| Vượt soft threshold | Progressive delay hoặc step-up theo policy |
| Vượt hard threshold | Temporary restriction có cap, không lock vô hạn ngoài policy |
| Cooldown hết hạn | Account trở lại trạng thái cho phép thử theo policy |
| Login đúng và MFA đúng | Counter ngắn hạn được reset/giảm theo policy |
| Login đúng nhưng MFA sai | Không cấp full session; counter MFA riêng |
| Recovery code sai | Counter/restriction riêng cho recovery |
| Reset token sai/hết hạn | Không tăng password failure counter |
| Nhiều request đồng thời ở một node | Atomic counter không lost update |
| Nhiều node cùng tăng counter | Shared state phản ánh tổng số đúng |
| Fixed-window boundary | Không có burst vượt giới hạn ngoài thiết kế |
| Sliding-window expiry | Chỉ tính failure trong window đã định |
| TTL sau crash | Counter không tồn tại vô hạn do thiếu expire |
| Nhiều account giả | Không tạo cardinality/state vô hạn |
| Account không tồn tại | Response không tiết lộ rõ account existence |
| Account locked | Body/status/timing không tạo enumeration rõ |
| IP NAT nhiều người dùng | Không khóa nhầm toàn bộ người dùng chỉ do một IP |
| Bot phân tán qua nhiều node | Shared account/global controls còn hiệu lực |
| Shared limiter timeout | Degraded mode đúng policy và có alert |
| Local KDF pool đầy | Queue hữu hạn/từ chối an toàn, không OOM |
| Argon2id memory budget | Concurrency không vượt ngân sách từng node |
| Password manager gửi password cũ | Có recovery/cooldown hợp lý, không lockout vĩnh viễn |
| Admin account bị nhắm mục tiêu | Step-up/alert/recovery theo policy đặc quyền |
| Support mở khóa | Có RBAC, audit và phê duyệt phù hợp |
| Mở khóa không bỏ MFA | MFA policy vẫn còn hiệu lực |
| Rehash sau login đúng | Không tăng failure counter |
| Rehash DB commit lỗi | Không ghi nhận password sai |
| KDF metadata bị sửa quá lớn | Bị từ chối trước cấp phát tài nguyên |
| Password hash verify đúng nhưng account disabled | Không cấp session |
| Password đúng nhưng credential version stale | Yêu cầu xác thực lại hoặc từ chối |
| MFA pending | Token/state chỉ có quyền hạn chế |
| Session sau lockout/recovery | Chỉ cấp sau kiểm tra security state |
| Counter reset sau success | Audit history vẫn giữ theo retention |
| Log login | Không có plaintext, encoded hash đầy đủ, OTP hoặc token |
| Metric labels | Không chứa raw email/username/session ID nhạy cảm |
| Clock skew giữa node | Window/cooldown dựa nguồn thời gian có kiểm soát |
| Retry storm | Không giữ connection bằng chờ đồng bộ lâu, limiter vẫn ổn định |
| Password spraying | Có metric/risk detection ở cấp tenant/global |
| Recovery flow abuse | TTL, single-use, rate limit và audit hoạt động |

Nên kết hợp unit test cho state machine, integration test shared limiter, concurrency test nhiều node, load test KDF/RAM và diễn tập lỗi Redis/KMS/database. **Không dùng password thật của người dùng trong test**; dùng fixture tổng hợp.

## 24. Checklist triển khai account lockout

- [ ] Đã xác định threat model: brute-force, password spraying, credential stuffing, distributed guessing và lockout DoS.
- [ ] Chính sách ghi rõ threshold, observation window, cooldown và điều kiện reset.
- [ ] Không dùng hard lockout vô thời hạn chỉ dựa trên password sai.
- [ ] Có progressive delay/temporary restriction/step-up phù hợp và cap thời gian.
- [ ] Tách password failure, MFA failure, recovery failure, rate-limit rejection và infrastructure error.
- [ ] Không tăng failure counter khi DB/KMS/KDF service timeout hoặc request chưa được verify.
- [ ] Có rate limit đa chiều: account, source, device/context, tenant và global route.
- [ ] Counter chia sẻ giữa các node với atomic update và TTL rõ.
- [ ] Không dựa local in-memory counter hoặc sticky session làm cơ chế chính.
- [ ] Hạn chế cardinality/key creation từ identifier giả.
- [ ] Account identifier trong limiter key được canonicalize nhất quán và bảo vệ phù hợp.
- [ ] Response công khai không tiết lộ account existence, counter hoặc threshold.
- [ ] Dummy path cho account không tồn tại có quota, không tạo KDF DoS.
- [ ] KDF verify/hash có semaphore, queue hữu hạn và RAM/CPU budget từng node.
- [ ] Không hạ work factor hoặc fallback sang hash nhanh khi quá tải.
- [ ] Account lockout không tự động tắt MFA hoặc cấp recovery yếu hơn.
- [ ] Recovery token/challenge có entropy, TTL, purpose, single-use và limiter riêng.
- [ ] Admin/support unlock có RBAC, audit, dual-control khi cần.
- [ ] Account đặc quyền có policy mạnh và break-glass được quản lý riêng.
- [ ] Login success xử lý lockout counter theo policy nhưng không xóa security history.
- [ ] Rehash lỗi không bị ghi nhận nhầm thành password failure.
- [ ] Account state/credential version được kiểm tra trước khi cấp session.
- [ ] Shared limiter outage có degraded mode đã phê duyệt và diễn tập.
- [ ] Dashboard phân biệt mismatch, lockout, MFA failure, KDF overload và false positive.
- [ ] Logs/metrics không chứa plaintext password, password hash đầy đủ, OTP, recovery code hoặc token.
- [ ] Có quy trình thông báo người dùng và xử lý support khi lockout do tấn công.
- [ ] Có bộ test concurrency, multi-node, clock skew, rate-limit outage và recovery abuse.

## 25. Kết luận

**Account lockout** giúp làm chậm những nỗ lực đoán mật khẩu trực tuyến, nhưng nếu khóa tài khoản quá dễ dàng, chính cơ chế bảo vệ có thể trở thành công cụ DoS. Hệ thống cần định nghĩa rõ **ngưỡng, cửa sổ đếm, thời gian cooldown, loại sự kiện được tính và cách phục hồi**, đồng thời tách password failure khỏi lỗi hạ tầng, MFA và recovery.

Một thiết kế tốt kết hợp **temporary lockout hoặc progressive delay, shared rate limiting, giới hạn KDF CPU/RAM, risk-based step-up và MFA**, với counter nguyên tử trên toàn cụm, phản hồi chống enumeration, recovery có kiểm soát và audit. **Password KDF mạnh vẫn cần thiết** để bảo vệ hash khi database bị lộ; lockout chỉ kiểm soát những lần thử qua dịch vụ online.

**Kết luận:** Mục tiêu không phải khóa người dùng càng nhanh càng tốt, mà là **làm cho việc tấn công trở nên khó và tốn kém trong khi người dùng hợp lệ vẫn có đường truy cập an toàn**. Hãy thiết kế lockout như một phần của hệ thống xác thực nhiều lớp, đo false positive và tác động vận hành, kiểm thử cả tấn công phân tán lẫn lockout DoS, và không bao giờ hạ chuẩn password hashing để bù cho một chính sách giới hạn đăng nhập chưa phù hợp.
