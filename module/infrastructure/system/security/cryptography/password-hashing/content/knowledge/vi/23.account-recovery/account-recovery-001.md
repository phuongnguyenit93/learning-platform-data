# Account recovery: Khôi phục tài khoản an toàn khi mất quyền truy cập

## 1. Account recovery là gì và vì sao là một phần của bảo mật mật khẩu?

Trong chương **Khôi phục tài khoản**, bài **“Account recovery”** tập trung vào những tình huống người dùng hợp pháp **không còn sử dụng được phương thức xác thực thông thường**: quên mật khẩu, mất thiết bị lưu passkey hoặc ứng dụng MFA, mất quyền truy cập email đã đăng ký, tài khoản bị chiếm quyền hoặc tất cả phương thức dự phòng đều không còn khả dụng.

**Account recovery (khôi phục tài khoản)** là tập hợp quy trình giúp một người **chứng minh đủ quyền kiểm soát tài khoản** để khôi phục khả năng truy cập mà **không biến cơ chế hỗ trợ thành cửa hậu cho kẻ tấn công**.

Trong module **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING**, mục tiêu là lưu và xác minh mật khẩu an toàn trước dò đoán ngoại tuyến; phân biệt password hashing với mã hóa thông thường; so sánh **Argon2id, bcrypt, scrypt và PBKDF2**; dùng salt, điều chỉnh chi phí tính toán, nâng cấp hash và bảo vệ đăng nhập. Recovery bổ sung một phần quan trọng: **một tài khoản dùng password hash rất mạnh vẫn có thể bị chiếm qua luồng đặt lại mật khẩu yếu**.

Một điều căn bản: **không thể “đọc lại” mật khẩu gốc từ password hash đúng chuẩn**. Khi quên mật khẩu, dịch vụ phải giúp người dùng **thiết lập mật khẩu mới** sau khi đã chứng minh quyền truy cập; không gửi mật khẩu cũ qua email, không giải mã mật khẩu và không lưu một bản plaintext “phòng khi quên”.

### Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **password change**, **password reset**, **MFA recovery** và **full account recovery**.
2. Lập mô hình đe dọa cho recovery, gồm chiếm hộp thư, SIM swap, social engineering và lạm dụng bộ phận hỗ trợ.
3. Chọn phương thức khôi phục theo **mức tin cậy của bằng chứng**, không chỉ độ tiện lợi.
4. Thiết kế reset token **ngẫu nhiên mạnh, ngắn hạn, một lần**, lưu dạng hash và tiêu thụ nguyên tử.
5. Chống **user enumeration, email bombing, token leakage, CSRF, race condition** và DoS.
6. Tạo password hash mới bằng KDF phù hợp và **salt mới**, thu hồi session/refresh token cũ.
7. Thiết kế xử lý khi mất cả mật khẩu lẫn yếu tố thứ hai, hoặc không còn phương thức khôi phục hợp lệ.
8. Xây dựng audit, thông báo, kiểm thử và quy trình hỗ trợ bảo mật mà không lộ credential.

## 2. Phân biệt các bài toán khôi phục

| Quy trình | Người dùng đang có gì? | Bằng chứng và hành động chính |
|---|---|---|
| **Đổi mật khẩu (password change)** | Phiên đăng nhập hợp lệ, thường còn biết mật khẩu hiện tại | Reauthentication/step-up; verify mật khẩu cũ rồi hash mật khẩu mới |
| **Quên mật khẩu (password reset)** | Không nhớ hoặc không nhập được mật khẩu hiện tại | Chứng minh quyền qua kênh recovery đã đăng ký, sau đó đặt mật khẩu mới |
| **Khôi phục MFA** | Có thể biết mật khẩu nhưng mất authenticator/passkey/khóa bảo mật | Dùng yếu tố dự phòng hoặc thủ tục assurance tương xứng; thay đổi enrollment MFA |
| **Khôi phục toàn bộ tài khoản** | Mất nhiều hoặc tất cả yếu tố đã đăng ký | Đánh giá chứng cứ mạnh hơn, trì hoãn/kiểm tra bổ sung hoặc từ chối nếu không đủ bằng chứng |
| **Xử lý account takeover** | Có dấu hiệu người khác đang kiểm soát tài khoản, email hoặc session | Ngăn truy cập trái phép, khôi phục danh tính, sửa các phương thức recovery, thu hồi phiên/grant |
| **Phục hồi tài khoản bị khóa** | Có thể biết credential nhưng không vượt được kiểm soát chính sách | Kiểm tra trạng thái và nguyên nhân; không biến recovery thành cách bỏ qua cấm truy cập |

Không dùng một endpoint “forgot password” để giải quyết tất cả. Reset mật khẩu qua email **không nhất thiết đã khôi phục MFA**; ngược lại, sở hữu một mã khôi phục MFA **không mặc nhiên có quyền vô hiệu hóa mật khẩu** nếu chính sách chưa cho phép.

### 2.1. Recovery không được là con đường yếu hơn quá mức

Một hệ thống yêu cầu passkey hoặc MFA mạnh trong đăng nhập nhưng cho phép bất kỳ ai biết **ngày sinh và câu hỏi bảo mật** đặt lại mọi yếu tố sẽ có điểm yếu nằm ở recovery.

Nguyên tắc thiết kế là **mức bảo đảm của quy trình recovery phải tương xứng với giá trị tài khoản và rủi ro của hành động được cho phép**. Khi không đủ bằng chứng, hệ thống nên yêu cầu bước kiểm tra bổ sung, giới hạn hành động hoặc từ chối tự động phục hồi thay vì dự đoán người yêu cầu là chủ tài khoản.

Đối với tài khoản đặc quyền hoặc dữ liệu nhạy cảm, có thể cần nhiều bằng chứng độc lập, phê duyệt theo quy trình tổ chức, thời gian chờ và thông báo tới kênh cũ còn an toàn.

## 3. Mô hình đe dọa trong account recovery

Recovery là điểm tấn công hấp dẫn vì nó được thiết kế để **thay thế credential mà người dùng không còn sử dụng được**.

```mermaid
flowchart TD
    A["Kẻ tấn công muốn chiếm tài khoản"]
    B["Biết email/username của nạn nhân"]
    C["Gửi yêu cầu recovery"]
    D{"Bằng chứng nào được chấp nhận?"}
    E["Hộp thư bị chiếm hoặc link bị lộ"]
    F["SIM swap / số điện thoại bị thu hồi"]
    G["Social engineering helpdesk"]
    H["Mã recovery bị đánh cắp"]
    I["Đặt mật khẩu/MFA mới"]
    J["Chiếm session và dữ liệu"]
    A --> B --> C --> D
    D --> E --> I
    D --> F --> I
    D --> G --> I
    D --> H --> I
    I --> J
```

### 3.1. Những năng lực đối thủ cần xét

- **Biết định danh:** email/username có thể là thông tin công khai. Không coi biết định danh là đủ để chứng minh danh tính.
- **Kiểm soát email:** có thể đọc reset link hoặc xóa email cảnh báo.
- **Kiểm soát số điện thoại:** SIM swap, chuyển mạng, số bị thu hồi hoặc thiết bị dùng chung có thể khiến SMS không còn là bằng chứng đáng tin.
- **Sở hữu phiên hoặc thiết bị:** một session bị chiếm có thể yêu cầu đổi email recovery hoặc tạo recovery codes mới.
- **Tấn công helpdesk:** dùng thông tin cá nhân lấy từ mạng xã hội để thuyết phục nhân viên bỏ qua chính sách.
- **Thử token và gây quá tải:** gửi nhiều reset request, đo sự tồn tại tài khoản, đoán mã ngắn hoặc gây email bombing.
- **Khai thác website:** lấy token qua log, referer, analytics, open redirect, XSS hoặc script bên thứ ba.
- **Tấn công đồng thời:** hai request dùng một reset token hoặc đổi email/password trong lúc recovery đang diễn ra.

### 3.2. Những bất biến bảo mật

Một thiết kế tốt nên bảo đảm:

1. **Không có bằng chứng hợp lệ → không thể đổi credential.**
2. Một reset token hoặc recovery code bị dùng thành công **không thể dùng lại**.
3. Token dành cho **một tài khoản, một mục đích, trong một thời hạn** không được dùng để thực hiện việc khác.
4. Không có cách khôi phục password hash thành mật khẩu gốc.
5. Thay password thành công phải tạo **hash mới và salt mới**, không giữ plaintext.
6. Sau recovery theo chính sách, những **session/refresh token cũ không còn được chấp nhận**.
7. Chỉ có một request được tiêu thụ cùng bằng chứng một lần; các request cạnh tranh không được ghi đè nhau.
8. Lỗi DB, lỗi mail hoặc xác minh recovery không đủ **không được dẫn tới cấp quyền**.
9. Trạng thái và sự kiện quan trọng được audit ở mức tối thiểu, không ghi bí mật.
10. Người dùng được thông báo bằng kênh phù hợp, nhưng thông báo **không tự cấp lại quyền truy cập**.

## 4. Các phương thức khôi phục và giới hạn độ tin cậy

| Phương thức | Điểm mạnh | Rủi ro hoặc điều kiện |
|---|---|---|
| **Mã recovery đã cấp trước, lưu an toàn** | Có thể khôi phục khi mất thiết bị MFA; mỗi mã dùng một lần | Mã có thể bị sao chép; phải có entropy, rate limit và revoke |
| **Passkey/khóa bảo mật dự phòng** | Có thể giữ mức bảo đảm mạnh, đặc biệt với credential chống phishing | Người dùng phải đăng ký từ trước; cần quy tắc thu hồi thiết bị mất |
| **Email reset link tới kênh đã xác minh** | Dễ triển khai cho tài khoản password truyền thống | An toàn phụ thuộc quyền kiểm soát mailbox; không tự chứng minh sở hữu MFA |
| **Ứng dụng authenticator dự phòng** | Người dùng có thêm yếu tố đã đăng ký | Thiết bị dự phòng phải được bảo vệ; không dùng mã OTP như mật khẩu dài hạn |
| **SMS/điện thoại** | Phổ biến, thuận tiện ở một số bối cảnh | SIM swap, chuyển số, chặn/đọc tin nhắn; không phù hợp như bằng chứng mạnh duy nhất cho tài khoản rủi ro cao |
| **Quy trình hỗ trợ được kiểm soát** | Xử lý trường hợp hiếm khi người dùng mất mọi phương thức | Rất dễ bị social engineering; cần quy trình assurance, kiểm toán và giới hạn quyền nhân viên |
| **Giấy tờ hoặc quy trình xác minh danh tính** | Có thể là lựa chọn cho dịch vụ yêu cầu danh tính thực | Tốn chi phí/quyền riêng tư; giấy tờ hoặc ảnh có thể giả mạo, không tự chứng minh quyền kiểm soát tài khoản |
| **Câu hỏi bảo mật, thông tin tiểu sử** | Có vẻ dễ nhớ | Thông tin có thể công khai/đoán được; không nên dùng làm yếu tố chứng minh độc lập |

**Không coi email và SMS là hai bằng chứng luôn độc lập.** Một tài khoản email có thể được khôi phục qua số điện thoại; kẻ tấn công chiếm SIM có thể đồng thời chiếm hộp thư và recovery flow.

Các lựa chọn cần dựa trên mô hình rủi ro, cách người dùng đăng ký yếu tố, nguồn danh tính và mức assurance, không chỉ số lượng bước trên giao diện.

### 4.1. Khuyến khích chuẩn bị trước khi sự cố xảy ra

Phòng ngừa tốt hơn một luồng recovery yếu:

- Cho phép đăng ký **nhiều passkey hoặc khóa bảo mật** trên thiết bị riêng biệt.
- Cấp **recovery codes** một lần với entropy đủ cao và hướng dẫn lưu ngoại tuyến an toàn.
- Duy trì phương thức thông báo độc lập, kiểm tra quyền sở hữu khi thay đổi email/điện thoại.
- Hiển thị danh sách thiết bị, phiên và phương thức MFA với thao tác thu hồi đã xác minh.
- Thông báo kịp thời khi thêm/xóa yếu tố, thay recovery channel hoặc vô hiệu hóa MFA.

Không để người dùng chỉ có một yếu tố rồi tới lúc mất nó mới yêu cầu một “mật khẩu dự phòng” lưu plaintext ở server.

## 5. Luồng quên mật khẩu qua email: thiết kế chuẩn ở mức khái niệm

```mermaid
sequenceDiagram
    participant U as Người dùng
    participant W as Web/App
    participant A as Recovery service
    participant DB as Credential DB
    participant M as Email service
    U->>W: Yêu cầu reset với identifier
    W->>A: POST /recovery/start
    A->>A: Rate limit, generic response policy
    A->>DB: Tìm tài khoản và kênh đã xác minh
    opt Tài khoản đủ điều kiện và không bị giới hạn
        A->>A: Sinh reset token CSPRNG
        A->>DB: Lưu hash token, TTL, scope, trạng thái
        A->>M: Gửi link tới email đã đăng ký
        M-->>U: Email reset
    end
    A-->>W: Thông báo chung, không lộ account existence
    U->>W: Mở link và nhập password mới
    W->>A: POST token + password mới
    A->>DB: Kiểm tra token scope/TTL/single-use
    A->>A: Kiểm tra policy password, tạo KDF hash + salt mới
    A->>DB: Transaction tiêu thụ token + đổi hash + tăng auth epoch
    DB-->>A: Commit/Conflict
    A->>A: Thu hồi session/grants và ghi audit
    A-->>W: Kết quả phù hợp, không cấp phiên ngoài chính sách
```

### 5.1. Bước gửi yêu cầu

Client chỉ gửi định danh qua HTTPS. Server:

1. Giới hạn kích thước request, xác định định danh theo chính sách và chống spam.
2. Tìm tài khoản có kênh recovery **đã được xác minh trước**.
3. Tạo token ngẫu nhiên đủ mạnh nếu yêu cầu đủ điều kiện.
4. Ghi bản ghi token kèm thời điểm hết hạn, trạng thái chưa dùng, account ID, mục đích `password_reset`.
5. Gửi link bằng một dịch vụ email đáng tin cậy; **không trả token trong HTTP response** cho người gửi request.
6. Trả thông báo chung để không lộ tài khoản có tồn tại hay không.

Thời gian gửi email có thể biến động và mail có thể bị chậm hoặc thất bại. Không dùng sự kiện “HTTP trả 200” làm bằng chứng chắc chắn thư đã tới người nhận.

### 5.2. Bước mở link

Trình duyệt có thể hiển thị form để chọn mật khẩu mới, nhưng **GET mở link không nên tự tiêu thụ token hoặc thay password**. Email client và công cụ bảo mật có thể quét/pre-fetch URL trước khi người dùng mở.

Token có thể được kiểm tra theo policy khi chuẩn bị form; thao tác tiêu thụ và cập nhật credential chỉ diễn ra khi **người dùng chủ động gửi POST** với password mới, kèm CSRF/Origin protections phù hợp.

### 5.3. Bước hoàn tất

Recovery service phải:

- Xác định token hợp lệ, chưa dùng, chưa hết hạn, đúng purpose/account.
- Kiểm tra policy password mới, bao gồm độ dài, mật khẩu phổ biến/bị lộ theo khả năng hệ thống và khả năng sử dụng passphrase.
- Tạo password hash bằng thư viện đã được phê duyệt, với **salt mới**, tham số hiện hành.
- Trong một ranh giới transaction, **tiêu thụ token một lần**, cập nhật hash và tăng auth epoch.
- Vô hiệu các reset token cũ khác theo chính sách; thu hồi phiên/refresh grants cần thu hồi.
- Ghi audit event an toàn, thông báo thay đổi qua kênh phù hợp.
- Đưa người dùng trở lại đăng nhập/step-up hoặc quy trình session mới được bảo vệ; **không mặc nhiên cấp phiên toàn quyền chỉ vì có reset link**.

## 6. Reset token: entropy, phạm vi, thời hạn và cách lưu

### 6.1. Token phải không thể đoán được

Dùng bộ sinh số ngẫu nhiên mật mã **CSPRNG**, ví dụ:

```python
import secrets

token = secrets.token_urlsafe(32)
# 32 random bytes cung cấp 256 bit entropy trước khi được encode.
# Token chỉ được gửi qua kênh đã xác minh, không log hoặc hiển thị trong API response.
```

**Không dùng** thời gian hiện tại, user ID, email, bộ đếm tự tăng, `Math.random()` hoặc UUID theo kiểu có thể đoán để làm token reset. Token không cần dễ nhớ: nó là **bearer secret** được tạo để sử dụng một lần.

Với mã ngắn người dùng phải gõ tay (OTP), entropy có thể thấp hơn nhiều nên cần **giới hạn số lần thử, TTL chặt và kiểm soát rủi ro**. Không tráo đổi chính sách của reset link entropy cao cho một mã sáu chữ số.

### 6.2. Lưu hash của token, không lưu token gốc

Vì token ngẫu nhiên có entropy cao, có thể lưu **digest SHA-256 của token** làm khóa tra cứu, thay vì lưu raw token:

```python
import hashlib

def reset_token_digest(token: str) -> bytes:
    return hashlib.sha256(token.encode("ascii")).digest()
```

Điều này **không có nghĩa SHA-256 thuần phù hợp để lưu mật khẩu người dùng**. Mật khẩu do người dùng chọn thường có entropy thấp và cần password KDF chậm như Argon2id/scrypt/bcrypt/PBKDF2. Reset token 256 bit do CSPRNG sinh có mô hình đoán hoàn toàn khác.

Có thể sử dụng HMAC với khóa phía server cho token fingerprint nếu thiết kế yêu cầu, nhưng phải quản lý khóa/version đúng cách; vẫn cần TTL, single-use, purpose binding và quyền truy cập DB.

### 6.3. Những trường bắt buộc có thể lưu

```text
recovery_requests (
    id,
    user_id,
    purpose,                 # password_reset / mfa_recovery / ...
    token_digest,            # KHÔNG lưu raw token
    issued_at,
    expires_at,
    consumed_at,
    auth_epoch_at_issue,
    delivery_channel_id,
    attempt_count,
    ...
)
```

**Trạng thái hợp lệ** về mặt khái niệm:

```text
valid =
    token_digest_matches
    AND purpose == "password_reset"
    AND consumed_at IS NULL
    AND now < expires_at
    AND account_is_eligible
    AND issued_epoch == current_account_epoch
    AND other_policy_checks_pass
```

Những trường cần được kiểm tra trong **một transaction phù hợp** khi tiêu thụ; chỉ `SELECT` trước rồi `UPDATE` không có điều kiện có thể bị race.

### 6.4. TTL và vòng đời

Token cần thời hạn ngắn phù hợp với độ trễ gửi thư và UX. Ví dụ **15–30 phút** có thể được dùng để minh họa chính sách, nhưng **không phải mức cố định cho mọi dịch vụ**. TTL chính xác phụ thuộc rủi ro, kênh vận chuyển, loại thao tác và yêu cầu tổ chức.

Khi tạo yêu cầu mới, cần quyết định có vô hiệu token trước đó hay không. Vô hiệu tất cả token mỗi lần ai đó nhập email có thể biến chức năng request reset thành **cách gây DoS với người dùng hợp lệ**. Một cách là hạn chế số yêu cầu, cho phép một số token hữu hạn chưa hết hạn, nhưng sau **một lần reset thành công** thì vô hiệu toàn bộ token cũ và tăng epoch.

## 7. Chống lộ token qua URL, email và trình duyệt

Một reset link chứa token là một **đường dẫn mang credential**, nên mọi nơi chạm tới URL đều có thể trở thành bề mặt lộ bí mật.

### 7.1. Các đường lộ thường bị bỏ sót

- Access logs của reverse proxy hoặc web server ghi nguyên query string.
- Công cụ analytics, tag manager, session replay hoặc error reporting gửi URL đến bên thứ ba.
- HTTP `Referer` khi trang reset tải ảnh/script/link ngoài.
- Browser history, clipboard, screenshot hoặc phần mềm đồng bộ trình duyệt.
- Link preview, mail gateway/security scanner và hệ thống chống phishing.
- Open redirect cho phép chuyển token hoặc đường dẫn đến domain do kẻ tấn công kiểm soát.
- XSS lấy token từ DOM/URL hoặc từ form.
- Email forwarding tới hộp thư không còn nằm trong quyền kiểm soát chủ tài khoản.

### 7.2. Kiểm soát trên trang reset

- Chỉ dùng HTTPS và domain recovery cố định, được kiểm soát.
- Cấu hình `Referrer-Policy: no-referrer` cho trang có token.
- Tránh third-party scripts, analytics và tài nguyên bên ngoài ở màn hình chứa token.
- Không cho client chọn tùy ý `returnUrl`/redirect đích hoặc domain reset.
- Không dựng URL từ HTTP `Host` chưa được xác minh; dùng **base URL đã cấu hình tin cậy**.
- Làm sạch log/proxy/APM để không lưu token trong URL hoặc body.
- Có thể dùng một trang trung gian an toàn để chuyển token từ URL sang **POST một lần** rồi làm sạch thanh địa chỉ, nhưng phải phân tích rủi ro XSS/cookie/CSRF; không coi thao tác này là “token không bao giờ lộ”.

**GET không được thay đổi mật khẩu.** Nếu có link scanner tự truy cập, chỉ việc mở link không được phá hỏng trạng thái tài khoản hoặc tiêu thụ quyền đặt lại. POST xác nhận là ranh giới thay đổi credential.

### 7.3. Email khôi phục

Email phải hướng dẫn người dùng:

- Chỉ thao tác nếu chính họ đã yêu cầu.
- Không chia sẻ link/token cho bất kỳ ai, kể cả người tự xưng là nhân viên hỗ trợ.
- Xem đúng domain chính thức và tránh link khả nghi.
- Nếu không yêu cầu reset, có thể bỏ qua email, nhưng khi thấy hoạt động bất thường nên kiểm tra bảo mật tài khoản qua kênh chính thức.

Không gửi **mật khẩu mới trong email**, không gắn mật khẩu vào URL, không đưa raw reset token vào email thông báo audit sau khi reset đã hoàn tất.

## 8. Chống user enumeration và lạm dụng yêu cầu recovery

### 8.1. Không để người lạ tra xem email có đăng ký hay không

Endpoint request reset nên trả cùng thông báo công khai, ví dụ:

> “Nếu thông tin khớp với một tài khoản đủ điều kiện, chúng tôi sẽ gửi hướng dẫn khôi phục.”

Thông báo giống nhau chưa đủ: khác biệt HTTP status, body length, redirect, response timing, rate-limit behavior hoặc thông tin từ “resend” cũng có thể tiết lộ trạng thái tài khoản.

Tuy nhiên **không có bảo đảm mọi response phải chạy đúng bằng số mili-giây**. Cần đánh giá user enumeration theo threat model và các phép đo, giảm những khác biệt dễ tránh mà không làm server tự tạo DoS.

### 8.2. Rate limiting không chỉ theo IP

Cần có nhiều giới hạn phối hợp:

| Kiểm soát | Mục đích | Điều cần cân bằng |
|---|---|---|
| Theo IP/nguồn | Giảm spam và bot cơ bản | Người dùng NAT có thể chia sẻ IP; bot phân tán qua nhiều IP |
| Theo định danh đích | Hạn chế flood email tới một tài khoản | Không để đối thủ khóa kênh recovery của nạn nhân vô hạn |
| Theo tài khoản đã xác định nội bộ | Điều tiết tần suất tạo token | Không tiết lộ thông tin đích tới người gửi |
| Theo tổng lưu lượng | Bảo vệ mail queue/DB/KDF | Đặt backpressure và giới hạn chi phí |
| Theo rủi ro thiết bị/sự kiện | Tăng bước xác minh ở các tình huống đáng ngờ | Không biến CAPTCHA thành bằng chứng danh tính |
| Theo số lần thử token ngắn | Chống đoán mã khi entropy thấp | Cần TTL, giới hạn lượt thử và lockout thận trọng |

**Không cho người chưa xác thực bắt buộc khóa tài khoản chỉ bằng việc gửi quá nhiều request reset.** Khi quá tải, nên giới hạn và giảm tải theo chính sách, hỗ trợ đường khôi phục hợp lệ và theo dõi bất thường.

### 8.3. Không thực hiện KDF nặng chỉ vì một yêu cầu reset

Yêu cầu **gửi link** thường không cần chạy Argon2id/scrypt để xác minh mật khẩu. Những bước KDF đắt tiền nên xảy ra khi tạo password hash mới hoặc khi cần verify password đã có. Áp dụng admission control và giới hạn số tác vụ để bot không thể làm cạn RAM/CPU bằng recovery request.

## 9. MFA recovery và recovery codes

### 9.1. Mất yếu tố thứ hai không phải là “quên mật khẩu”

Nếu người dùng nhớ mật khẩu nhưng mất điện thoại chứa TOTP, reset mật khẩu **không giải quyết đúng vấn đề** nếu tài khoản vẫn bắt buộc MFA. Luồng recovery phải quản lý **enrollment/khóa MFA**, không chỉ cột `password_hash`.

Phương án ưu tiên là sử dụng một yếu tố dự phòng đã đăng ký hợp lệ, ví dụ passkey/khóa bảo mật thứ hai hoặc recovery code còn hiệu lực. Sau khi chứng minh đủ quyền, người dùng được đăng ký lại MFA và được cảnh báo bảo mật.

### 9.2. Recovery code dùng một lần

Một bộ recovery codes nên:

- Được tạo từ CSPRNG với entropy đủ theo thiết kế.
- Chỉ hiển thị rõ cho người dùng khi phát hành, với hướng dẫn lưu an toàn.
- Được lưu trên server ở dạng **hash/đại diện không để lộ raw code**; phương pháp bảo vệ phụ thuộc entropy của mã.
- Có trạng thái **unused/consumed** và được tiêu thụ nguyên tử.
- Bị vô hiệu hóa hoặc tái phát hành sau một sự kiện recovery quan trọng theo chính sách.
- Có rate limiting, audit và thông báo khi sử dụng.

Nếu code ngắn để nhập bằng tay, cần đặc biệt chú ý giới hạn số lần thử vì không thể giả định entropy tương đương token URL 256 bit. Không để nhân viên hỗ trợ đọc raw recovery codes hoặc cấp code theo email mà không có thủ tục đủ tin cậy.

### 9.3. Enrollment yếu tố mới

Sau recovery thành công, khi thêm authenticator/passkey mới:

1. Xác minh thao tác đăng ký đúng phiên recovery và đúng mục đích.
2. Ràng buộc challenge/origin/RP theo giao thức tương ứng, không chỉ lưu một giá trị do client tự tuyên bố.
3. Thu hồi credential đã mất hoặc bị nghi sao chép theo chính sách.
4. Thông báo qua kênh cũ còn an toàn (nếu có), ghi audit và đánh giá phiên hiện hữu.
5. Với tài khoản đặc quyền, có thể yêu cầu bước xác minh bổ sung hoặc thời gian chờ trước khi cho phép thao tác nhạy cảm.

**Không bỏ MFA tạm thời vô thời hạn** chỉ vì người dùng đã gọi helpdesk. Mọi trạng thái ngoại lệ phải có thời hạn, giới hạn phạm vi và cơ chế giám sát.

## 10. Trường hợp mất cả email và thiết bị MFA

Đây thường là tình huống có mức rủi ro cao nhất. Người yêu cầu có thể cung cấp rất nhiều thông tin về tài khoản, nhưng **biết thông tin không chứng minh quyền kiểm soát**.

### 10.1. Không có bằng chứng phù hợp có thể dẫn tới không thể tự khôi phục

Hệ thống không bắt buộc phải khôi phục tài khoản tự động trong mọi trường hợp. Nếu mọi phương thức đã đăng ký đều mất và không có đường xác minh tương xứng, việc cho phép hỗ trợ đặt lại quyền truy cập chỉ dựa trên lời kể hoặc tài liệu công khai **có thể nguy hiểm hơn việc chưa khôi phục ngay**.

Các lựa chọn tùy sản phẩm:

- Sử dụng recovery code được lưu ngoại tuyến.
- Sử dụng passkey/hardware key dự phòng đã đăng ký.
- Khôi phục quyền truy cập qua IdP/tổ chức chủ quản bằng thủ tục được kiểm toán.
- Quy trình review nhiều bước với nhân viên chuyên trách, tách người xác minh và người phê duyệt.
- Thời gian chờ và thông báo tới các kênh cũ để người dùng có thể phản đối yêu cầu đáng ngờ.
- Giới hạn quyền tạm thời khi danh tính chưa được khẳng định đủ mạnh.

Không mô tả **upload ảnh giấy tờ + selfie** là bằng chứng luôn đủ an toàn. Những phương pháp đó có rủi ro giả mạo, quyền riêng tư, lưu trữ sinh trắc học và pháp lý, nên chỉ áp dụng khi dịch vụ thực sự cần và có thiết kế/tuân thủ phù hợp.

### 10.2. Helpdesk là một phần của bề mặt xác thực

Nhân viên hỗ trợ có thể bị thuyết phục bằng dữ liệu từ hồ sơ mạng xã hội, email cũ, câu hỏi bảo mật hay thông tin thanh toán. Vì vậy:

- Script hỗ trợ cần phân biệt **điều người yêu cầu biết** với **điều họ thực sự kiểm soát**.
- Nhân viên không được xem hoặc gửi mật khẩu rõ, token reset hay recovery codes.
- Hành động khôi phục đặc quyền nên yêu cầu phê duyệt/audit phù hợp.
- Không thể dùng một cuộc gọi từ số điện thoại trong hồ sơ làm bằng chứng duy nhất nếu đang có dấu hiệu SIM swap.
- Hạn chế quyền cấp link, thay email recovery hoặc vô hiệu MFA trực tiếp.
- Có quy trình báo cáo, rà soát và hoàn tác nếu phát hiện recovery trái phép.

## 11. Password hashing trong quá trình reset

Đổi mật khẩu qua recovery vẫn phải đáp ứng **cùng tiêu chuẩn lưu mật khẩu** như đăng ký hay đổi mật khẩu khi đang đăng nhập.

### 11.1. Không dùng hàm hash nhanh để “tiết kiệm” ở reset

```text
# MÃ GIẢ SAI
password_hash = SHA256(new_password)
```

Mật khẩu do người dùng chọn thường không đủ entropy để chống số lượng lớn phỏng đoán ngoại tuyến bằng một hàm hash nhanh. Sử dụng thư viện password KDF chuyên dụng với salt riêng và chi phí phù hợp.

| Thuật toán | Vị trí phù hợp | Lưu ý recovery |
|---|---|---|
| **Argon2id** | Thường là lựa chọn ưu tiên cho password hashing mới nếu hạ tầng hỗ trợ | Tạo hash mới với salt mới; điều tiết RAM/CPU và KDF worker pool |
| **scrypt** | Memory-hard password KDF được hỗ trợ ở nhiều runtime | Lưu N/r/p, salt, digest; giới hạn bộ nhớ đồng thời |
| **bcrypt** | Hệ thống legacy/cần tương thích | Có giới hạn đầu vào thường 72 byte; không cắt ngầm password mới |
| **PBKDF2** | Một số yêu cầu tuân thủ/tương thích đặc thù | Lưu PRF/HMAC, iterations, salt; benchmark CPU/cost |

Không suy ra một cost phù hợp cho mọi phần cứng. Khi reset, ứng dụng có cơ hội **tạo credential theo profile mới nhất được phê duyệt**, không cần tiếp tục dùng cost yếu của bản ghi cũ để tạo hash mới.

### 11.2. Salt và metadata

Tạo salt ngẫu nhiên mới bằng CSPRNG cho **mỗi lần tạo password hash mới**. Một chuỗi Argon2id PHC tự mô tả có thể chứa version, memory/time/parallelism, salt và digest; bcrypt cũng thường mã hóa cost/salt/digest trong chuỗi của nó. Nếu dùng scrypt/PBKDF2 với schema riêng, lưu đủ algorithm/version/cost/salt/digest.

**Pepper** nếu có là bí mật phía máy chủ giữ ngoài DB và cần phương án key management; không thay salt hoặc KDF. Đừng tự thay đổi preprocessing, Unicode normalization hoặc cách encode mật khẩu giữa create/verify mà không có version/chính sách tương thích.

### 11.3. Chính sách mật khẩu mới

- Khuyến khích passphrase đủ dài và không vô tình cắt bí mật người dùng.
- Hạn chế mật khẩu rất phổ biến hoặc được biết đã lộ theo chính sách tổ chức.
- Không tự trim/xóa dấu/viết thường mật khẩu.
- Có giới hạn kích thước đầu vào phù hợp để tránh DoS, đồng thời giữ trải nghiệm sử dụng passphrase.
- Không gửi password vào email, telemetry, query string hoặc log.
- Không tự tạo password cố định giống nhau cho nhiều tài khoản.

**Chỉ đổi hash và tăng cost không xử lý được mật khẩu đã bị kẻ tấn công biết rõ.** Sau sự cố account takeover phải đặt mật khẩu mới thực sự và xử lý các quyền truy cập tồn tại trước đó.

## 12. Sau recovery phải xử lý session và token như thế nào?

Password reset thường được coi là sự kiện an ninh quan trọng. Nếu chỉ thay `password_hash`, các session/access/refresh token đã cấp trước đó có thể **tiếp tục hoạt động**.

Các đối tượng cần rà soát:

- Session cookie và server-side session store.
- Access token JWT hoặc token thông qua introspection.
- Refresh token family/grant, remember-me token.
- Password reset link, magic link, recovery codes chưa dùng theo chính sách.
- Thiết bị tin cậy, recovery email/phone và MFA enrollment bị nghi chiếm.
- API keys/OAuth grants nếu threat model yêu cầu thu hồi riêng.

### 12.1. Auth epoch

Một cách là lưu `auth_epoch` tăng đơn điệu theo tài khoản. Khi reset thành công, tăng epoch cùng transaction cập nhật hash. Token/session chứa epoch cũ sẽ bị từ chối khi middleware **đọc epoch hiện hành**.

```text
accept_token =
    signature_or_server_session_valid
    AND token_not_expired
    AND token.auth_epoch == current_user.auth_epoch
    AND account_active
    AND token_not_individually_revoked
```

**Không đủ chỉ tăng epoch trong DB:** nếu resource server chỉ xác minh chữ ký JWT mà không kiểm tra epoch, JWT cũ có thể còn được dùng đến `exp`. Tương tự, việc thu hồi refresh token không lập tức làm access JWT đã cấp mất hiệu lực nếu không có state check/denylist/introspection.

Nếu cache epoch, phải đo và giới hạn propagation delay; không hứa “mọi phiên bị thu hồi ngay lập tức” khi thực tế còn cửa sổ stale cache.

### 12.2. Tại sao không mặc nhiên đăng nhập sau password reset?

Sở hữu reset link chứng minh một điều kiện recovery cụ thể, không nhất thiết tương đương **hoàn thành toàn bộ xác thực đa yếu tố**. Một chính sách an toàn thường đưa người dùng trở lại login hoặc bước xác minh/step-up thích hợp, đồng thời thu hồi các phiên cũ.

Nếu sản phẩm chủ động cấp một phiên giới hạn sau reset, phải xác định rõ phạm vi, thời hạn, mức assurance và những hành động không được làm trước khi hoàn tất MFA. Không biến reset link thành bearer credential cho toàn bộ tài khoản ngoài dự kiến.

## 13. Thực hành Python: token ngẫu nhiên, hash-at-rest và tiêu thụ một lần

Đoạn mã dưới đây minh họa **lõi quản lý reset token**, dùng SQLite trong bộ nhớ và thư viện chuẩn Python. Nó **không gửi email, không triển khai HTTP endpoint và không tự hash mật khẩu**: `new_password_hash` phải là kết quả của **password KDF được phê duyệt, tạo từ mật khẩu mới với salt mới** ở một bước đã được xác thực riêng.

Đoạn mã có các ý chính:

- Token được sinh bằng `secrets.token_urlsafe(32)`.
- DB lưu **SHA-256 digest của token**, không lưu token gốc.
- Reset token có `purpose`, TTL và `auth_epoch_at_issue`.
- Bước tiêu thụ dùng `BEGIN IMMEDIATE` để tuần tự hóa write trên SQLite minh họa.
- Password hash và auth epoch được cập nhật cùng transaction với việc tiêu thụ token.
- Các token còn lại của tài khoản bị vô hiệu sau một lần reset thành công.

```python
import hashlib
import secrets
import sqlite3
import time

RESET_TTL_SECONDS = 15 * 60  # Chỉ minh họa một policy.

def token_fingerprint(token: str) -> bytes:
    return hashlib.sha256(token.encode("ascii")).digest()

conn = sqlite3.connect(":memory:")
conn.row_factory = sqlite3.Row
conn.execute("""
CREATE TABLE accounts (
    user_id INTEGER PRIMARY KEY,
    password_hash TEXT NOT NULL,
    auth_epoch INTEGER NOT NULL
)
""")
conn.execute("""
CREATE TABLE reset_tokens (
    token_fingerprint BLOB PRIMARY KEY,
    user_id INTEGER NOT NULL,
    purpose TEXT NOT NULL,
    auth_epoch_at_issue INTEGER NOT NULL,
    expires_at INTEGER NOT NULL,
    consumed_at INTEGER,
    FOREIGN KEY (user_id) REFERENCES accounts(user_id)
)
""")
conn.commit()

def issue_password_reset(conn, user_id: int) -> str:
    # Chỉ được gọi sau policy/rate limiting và khi biết đúng
    # kênh đã xác minh để gửi link cho chủ tài khoản.
    row = conn.execute(
        "SELECT auth_epoch FROM accounts WHERE user_id = ?",
        (user_id,),
    ).fetchone()
    if row is None:
        raise ValueError("Không có tài khoản đủ điều kiện")

    token = secrets.token_urlsafe(32)
    fingerprint = token_fingerprint(token)
    expires_at = int(time.time()) + RESET_TTL_SECONDS

    conn.execute(
        """
        INSERT INTO reset_tokens
            (token_fingerprint, user_id, purpose,
             auth_epoch_at_issue, expires_at, consumed_at)
        VALUES (?, ?, 'password_reset', ?, ?, NULL)
        """,
        (fingerprint, user_id, row["auth_epoch"], expires_at),
    )
    conn.commit()
    # Trả token CHỈ cho tầng gửi mail qua kênh đã đăng ký;
    # KHÔNG trả token cho request khởi tạo chưa xác thực.
    return token

def consume_password_reset(
    conn, token: str, new_password_hash: str
) -> bool:
    # Lưu ý: đây KHÔNG phải API public. Tầng gọi phải kiểm tra
    # policy password, KDF hash, kích thước input và anti-abuse.
    if not isinstance(token, str) or len(token) > 256:
        return False
    if not isinstance(new_password_hash, str) or not new_password_hash:
        return False

    try:
        fingerprint = token_fingerprint(token)
    except UnicodeEncodeError:
        return False

    now = int(time.time())
    conn.execute("BEGIN IMMEDIATE")
    try:
        row = conn.execute(
            """
            SELECT user_id, purpose, auth_epoch_at_issue,
                   expires_at, consumed_at
            FROM reset_tokens
            WHERE token_fingerprint = ?
            """,
            (fingerprint,),
        ).fetchone()

        if (
            row is None
            or row["purpose"] != "password_reset"
            or row["consumed_at"] is not None
            or row["expires_at"] <= now
        ):
            conn.rollback()
            return False

        updated = conn.execute(
            """
            UPDATE accounts
            SET password_hash = ?, auth_epoch = auth_epoch + 1
            WHERE user_id = ? AND auth_epoch = ?
            """,
            (
                new_password_hash,
                row["user_id"],
                row["auth_epoch_at_issue"],
            ),
        )
        if updated.rowcount != 1:
            conn.rollback()
            return False

        # Hủy tất cả link reset cùng tài khoản, bao gồm link vừa dùng.
        conn.execute(
            """
            UPDATE reset_tokens
            SET consumed_at = ?
            WHERE user_id = ? AND consumed_at IS NULL
            """,
            (now, row["user_id"]),
        )
        conn.commit()
        return True
    except Exception:
        conn.rollback()
        raise

# CHỈ ĐỂ MINH HỌA transaction, không thực thi với password thật.
# Stored password hash phải do password KDF chính thức tạo.
conn.execute(
    "INSERT INTO accounts VALUES (?, ?, ?)",
    (101, "old-placeholder-not-a-real-password-hash", 4),
)
conn.commit()

token = issue_password_reset(conn, 101)
fake_new_hash = "new-placeholder-not-a-real-password-hash"
assert consume_password_reset(conn, token, fake_new_hash)
assert not consume_password_reset(conn, token, fake_new_hash)
conn.close()
```

### 13.1. Code minh họa chưa có gì?

Code trên **không phải endpoint production**. Nó chưa có:

- Đường tra cứu account, rate limiting và phản hồi chống enumeration.
- Hệ thống gửi email và bảo vệ URL/HTTP headers.
- Quá trình xác minh password policy, chống mật khẩu bị lộ và tính hash Argon2id/scrypt/bcrypt/PBKDF2.
- Cơ chế định danh người yêu cầu và kiểm tra MFA/recovery assurance.
- CSRF protection, Origin validation và session management.
- Thu hồi thực tế của session/refresh/access token ở các store khác.
- Transactional outbox, idempotency và audit ở kiến trúc phân tán.
- Điều tiết concurrency/cost của password KDF trong các request thực tế.
- Xử lý khi mail đã gửi nhưng DB ghi token không thành công, hoặc trạng thái giao dịch không chắc chắn.

Trong DB production, cần transaction isolation/row locking hoặc cập nhật có điều kiện tương đương để bảo đảm **single-use dưới concurrency**, cùng index, cleanup TTL và ràng buộc schema đầy đủ. Lưu placeholder hash trong đoạn minh họa không có giá trị xác minh mật khẩu.

### 13.2. Vì sao dùng SHA-256 cho token nhưng không dùng cho mật khẩu?

Token được CSPRNG sinh với entropy rất cao, trong khi mật khẩu có thể là chuỗi dễ đoán. Lưu digest SHA-256 cho **reset token ngẫu nhiên 256 bit** có thể là một thiết kế phù hợp vì dò token từ digest vẫn bất khả thi trong mô hình thực tế. Lưu **SHA256(password)** là nguy hiểm vì đối thủ có thể đoán từ điển nhanh.

Hai bài toán khác nhau về **độ khó đoán của đầu vào** và chính sách quản lý vòng đời. Token vẫn cần giới hạn số lần thử, TTL, binding và single-use; hash-at-rest không thay tất cả các lớp đó.

## 14. Race condition, idempotency và độ nhất quán

### 14.1. Hai request cùng dùng một token

Nếu code thực hiện:

```text
if reset_token.used == false:
    update_password()
    reset_token.used = true
```

mà không có khóa/transaction hay cập nhật có điều kiện, hai request cùng đọc `used=false` có thể đều được chấp nhận. Một request của kẻ tấn công có thể ghi đè password vừa được người dùng đặt.

Giải pháp: xử lý quyền sử dụng một lần trong **transaction có kiểm soát concurrency**. Nếu sử dụng SQL, có thể dùng row lock hoặc lệnh `UPDATE ... WHERE consumed_at IS NULL AND expires_at > now` kết hợp kiểm tra row count. Chỉ một request được phép hoàn tất.

### 14.2. Hai token hợp lệ cho cùng tài khoản

Nếu người dùng yêu cầu reset hai lần, token A và B có thể cùng chưa hết hạn. Sau khi A được dùng:

- Hash mới được tạo.
- Auth epoch tăng.
- Token A bị đánh dấu consumed.
- Token B cũng phải không còn hợp lệ nếu policy là thu hồi tất cả reset token sau lần đổi thành công.

Ràng buộc `auth_epoch_at_issue` là một cách chặn việc token B bị dùng sau khi epoch đã tăng, kể cả khi job cleanup chưa xóa B. Trong đoạn Python, việc tiêu thụ toàn bộ token cùng account được thực hiện trong transaction.

### 14.3. Mail gửi trước DB commit và retry

Để tránh gửi link không thể sử dụng:

1. Ghi trạng thái token/grant đủ điều kiện trong transaction.
2. Có thể ghi **outbox email event** cùng transaction.
3. Worker gửi mail sau commit, retry có kiểm soát và theo dõi lỗi delivery.
4. Không ghi raw reset token vào hệ thống outbox/log có phạm vi rộng.

Đây là điểm cần thiết kế cẩn thận vì **email cần raw token để tạo link**. Có thể dùng một thành phần gửi bảo mật nắm token trong thời gian rất ngắn, hoặc phương án envelope encryption/quản lý secret phù hợp cho một outbox được cô lập; không được tuyên bố một outbox chung chứa plaintext token là an toàn chỉ vì có retry.

### 14.4. DB và session store tách biệt

Sau password reset, DB có thể commit hash mới nhưng Redis/IdP chưa xử lý thu hồi. Một cơ chế **auth epoch được kiểm tra tại thời điểm sử dụng token** có thể làm điểm quyết định, còn event/outbox giúp propagate và dọn phiên.

Nếu một API chỉ tin JWT chữ ký hợp lệ và không kiểm tra epoch, sự kiện thu hồi sẽ không tác dụng cho đến khi được kiểm tra ở nơi dùng token. Cần xác định rõ mức cam kết “revoke immediate” so với “tới hết TTL”.

## 15. Bảo vệ helpdesk, UX và quyền riêng tư

### 15.1. Giao diện cần hỗ trợ người hợp lệ nhưng không tiết lộ trạng thái tài khoản

Thông báo public phải nhất quán về việc có tài khoản hay không. Bên trong, hệ thống vẫn cần phân biệt account not found, rate-limited, email not verified, mail delivery error, token expired, token consumed và KDF failure để vận hành.

Không cho người chưa xác thực sử dụng màn hình “reset password” để biết:
- Tài khoản nào có MFA/passkey.
- Email hoặc số điện thoại recovery đầy đủ của một người.
- Tài khoản nào bị khóa/đang được điều tra.
- Lịch sử đăng nhập hoặc trạng thái thiết bị tin cậy.

Nếu cần hiển thị một phần kênh nhận thông báo cho người đã xác minh bước đầu, phải có threat model riêng, giới hạn dữ liệu và chống enumeration.

### 15.2. Thông báo thay đổi và phát hiện chiếm quyền

Sau recovery thành công, có thể thông báo qua email/kênh khác đã đăng ký (nếu còn tin cậy), kèm:

- Thời điểm và loại thay đổi.
- Hướng dẫn xử lý nếu người nhận không thực hiện.
- Đường truy cập trực tiếp tới trang bảo mật chính thức.
- Khuyến nghị xem lại phiên, MFA, passkey và recovery contacts.

Không gửi password mới hoặc raw token trong notification. Nếu kênh email bị chiếm, email cảnh báo có thể bị xóa; không coi notification là bằng chứng recovery đã an toàn.

### 15.3. Quyền riêng tư và lưu trữ

Recovery có thể phát sinh dữ liệu nhạy cảm như email, số điện thoại, lịch sử thiết bị, giấy tờ và audit event. Chỉ thu thập đủ cho mục tiêu bảo mật, phân quyền theo vai trò, có thời gian lưu và quy trình xóa; tránh sao chép sang công cụ support/chat thiếu kiểm soát.

Nếu dùng xác minh danh tính dựa trên giấy tờ hoặc sinh trắc học, phải đánh giá đầy đủ cơ sở pháp lý, rủi ro sai lệch, bảo vệ dữ liệu và phương án cho người dùng không thể sử dụng phương thức đó.

## 16. Case study: recovery link đúng nhưng tài khoản vẫn bị chiếm

Một nền tảng giả định có:

- Argon2id với salt riêng cho password.
- Endpoint quên mật khẩu gửi reset link 30 phút.
- Access JWT sống 1 giờ và refresh token sống 30 ngày.
- Không có thu hồi session khi password reset.
- Helpdesk có thể bỏ MFA nếu người gọi nói đúng ba thông tin hồ sơ.

Người dùng nhận email reset sau khi nghi ngờ đăng nhập trái phép, đặt mật khẩu mới thành công.

### 16.1. Điểm nào đã được bảo vệ?

- Password hash mới khiến password cũ **không còn qua được verifier**.
- Token reset một lần, ngắn hạn giúp ngăn việc dùng lại nếu quy trình đã thực sự enforce.
- KDF mạnh giúp chống dò đoán offline nếu DB bị lấy cắp.

### 16.2. Điểm nào vẫn chưa an toàn?

1. Kẻ tấn công có refresh token cũ có thể tiếp tục xin access JWT.
2. JWT đã cấp có thể được resource server chấp nhận tới `exp`.
3. Helpdesk có thể bị social engineering bằng thông tin hồ sơ phổ biến.
4. Nếu email recovery đã bị chiếm, đối thủ có thể tạo yêu cầu reset mới.
5. Nếu reset link xuất hiện trong log hoặc analytics, bên thứ ba có thể lấy token.
6. Nếu hai reset request tiêu thụ token không nguyên tử, có thể ghi đè password mới.

### 16.3. Phương án cải tiến

- Tăng auth epoch cùng transaction đổi password và kiểm tra ở mọi điểm xác thực token.
- Thu hồi refresh token family/grant và giới hạn hiệu lực của access token cũ theo cam kết.
- Thay quy trình helpdesk bằng bằng chứng phù hợp, phê duyệt, audit và chống social engineering.
- Đánh giá recovery channel, đăng ký lại MFA/passkey khi cần.
- Dùng URL an toàn, không ghi query token và hạn chế scripts bên thứ ba.
- Dùng transaction/conditional update để bảo đảm single-use và không ghi đè cạnh tranh.
- Đo lường và thông báo thay đổi, không đưa hash/raw token vào log.

**Bài học:** password hashing mạnh là nền tảng cần thiết nhưng **đường yếu nhất trong xác thực có thể nằm ở account recovery**.

## 17. Các sai lầm phổ biến

| Sai lầm | Vì sao nguy hiểm? | Cách xử lý |
|---|---|---|
| “Quên mật khẩu thì gửi lại mật khẩu cũ” | Password hash đúng chuẩn không thể khôi phục, plaintext storage là rủi ro lớn | Đặt mật khẩu mới sau xác minh recovery |
| “Biết email hoặc số điện thoại là đủ” | Định danh không phải bằng chứng kiểm soát | Gửi bằng chứng tới kênh đã xác minh, đánh giá assurance |
| “Câu hỏi bảo mật chứng minh được chủ tài khoản” | Thông tin có thể công khai hoặc đoán được | Ưu tiên yếu tố dự phòng và quy trình mạnh hơn |
| “SMS luôn độc lập với email” | SIM swap có thể kiểm soát cả hai đường recovery | Xem xét sự phụ thuộc kênh và rủi ro |
| Dùng token dựa trên timestamp/ID | Token có thể đoán được | Sinh CSPRNG đủ entropy |
| Lưu raw reset token trong DB/log | Rò rỉ dữ liệu cho phép dùng token ngay | Lưu digest token, bảo vệ đường phân phối |
| Không có expiration/single-use | Token cũ có thể tiếp tục reset | TTL, consumed state, atomic transaction |
| Dùng GET để đổi password/tiêu thụ token | Link scanners/prefetch có thể gây hành động ngoài ý muốn | GET chỉ hiển thị; POST mới xác nhận |
| Đưa reset token vào analytics/Referer | Credential có thể bị bên thứ ba thu thập | no-referrer, không third-party scripts, redaction |
| Dùng Host từ request để dựng reset URL | Host-header poisoning có thể chuyển link sang domain đối thủ | Canonical base URL được cấu hình tin cậy |
| Trả “email không tồn tại” | Dễ liệt kê tài khoản | Thông báo chung và chống timing enumeration |
| Vô hiệu token cũ mỗi khi ai cũng yêu cầu reset | Người lạ có thể liên tục phá link hợp lệ | Rate limit và policy token issuance tránh DoS |
| Dùng SHA-256 thuần để lưu password mới | Offline guessing rẻ | Dùng password KDF phù hợp với salt mới |
| Reset password nhưng giữ refresh token cũ | Phiên kẻ tấn công vẫn tiếp tục được duy trì | Revoke grants/session, kiểm tra auth epoch |
| Bỏ MFA bằng một cuộc gọi support | Kênh recovery yếu hơn login | Assurance tương xứng và phê duyệt/audit |
| Coi outbox đảm bảo revoke tức thời | Event có thể trễ và resource server vẫn nhận JWT cũ | State check/denylist/introspection tại điểm sử dụng |
| Coi một email thông báo là bằng chứng an toàn | Kênh nhận email có thể bị chiếm | Nhiều lớp kiểm soát và audit |

## 18. Checklist triển khai và câu hỏi tự kiểm tra

**Checklist:**

- [ ] Có phân loại rõ password change, reset, MFA recovery và full account recovery.
- [ ] Recovery dựa vào bằng chứng kiểm soát tài khoản tương xứng với rủi ro, không chỉ dữ liệu tiểu sử.
- [ ] Có recovery codes/passkeys hoặc phương thức dự phòng đã đăng ký trước khi xảy ra sự cố khi phù hợp.
- [ ] Endpoint request reset không để lộ tài khoản tồn tại qua nội dung/status/timing dễ tránh.
- [ ] Rate limit theo nhiều chiều và có backpressure, không cho người lạ tạo DoS/khóa recovery vô hạn.
- [ ] Token reset do CSPRNG sinh đủ entropy, ngắn hạn, single-use và ràng buộc purpose/account.
- [ ] Server lưu digest/fingerprint của reset token, không lưu/log raw token.
- [ ] Reset URL dùng HTTPS, canonical host, `Referrer-Policy: no-referrer`, không có third-party scripts hoặc open redirect.
- [ ] GET mở link không đổi credential; POST xác nhận mới tiêu thụ token.
- [ ] Kiểm tra token và cập nhật password hash trong transaction/conditional update chống race.
- [ ] Sau reset thành công, các reset token cũ khác hết hiệu lực.
- [ ] Password mới được hash bằng password KDF được phê duyệt với **salt mới**, không dùng SHA-256 thuần.
- [ ] Luồng recovery hoàn tất không vô tình bỏ qua MFA/account policy hoặc tự cấp phiên ngoài assurance đã đạt.
- [ ] Session/refresh grants cũ bị thu hồi; JWT access được xử lý theo ràng buộc state/TTL đúng cam kết.
- [ ] Helpdesk có quy trình xác minh/phê duyệt, giới hạn quyền và audit chống social engineering.
- [ ] Email/điện thoại/recovery contacts/MFA enrollment được rà soát nếu nghi ngờ tài khoản bị chiếm.
- [ ] Log/metrics/audit không chứa mật khẩu, raw token, OTP, password hash nguyên vẹn hoặc giấy tờ nhạy cảm ngoài phạm vi cần thiết.
- [ ] Kiểm thử token hết hạn, dùng lại, hai request đồng thời, thay đổi epoch, lỗi gửi mail/DB/cache và thu hồi phiên trên nhiều API.
- [ ] Có quy trình hỗ trợ khi không có đủ bằng chứng recovery, kể cả quyết định không cho khôi phục tự động.

**Câu hỏi tự kiểm tra:**

1. Vì sao password hash đúng chuẩn không cho phép hệ thống gửi lại mật khẩu cũ khi người dùng quên?
2. Phân biệt password reset với MFA recovery và full account recovery.
3. Vì sao biết email, số điện thoại hoặc ngày sinh chưa chứng minh quyền sở hữu tài khoản?
4. Token `secrets.token_urlsafe(32)` có khoảng bao nhiêu bit entropy trước encoding?
5. Vì sao SHA-256 phù hợp để lưu digest của reset token ngẫu nhiên nhưng không phù hợp làm password hash đơn giản?
6. Hai request cùng dùng một reset token có thể tạo lỗi gì nếu kiểm tra `used=false` ngoài transaction?
7. Vì sao mở reset link bằng GET không nên tự tiêu thụ token hoặc đổi password?
8. Những đường nào có thể làm lộ token trong URL dù ứng dụng dùng HTTPS?
9. Vì sao phản hồi chung ở forgot-password endpoint vẫn cần đánh giá timing và rate limiting?
10. Khi mất authenticator nhưng vẫn nhớ password, cần khôi phục yếu tố gì?
11. Sau password reset, vì sao refresh token và access JWT cũ vẫn là rủi ro?
12. `auth_epoch` có tác dụng gì và resource server phải làm gì để cơ chế thu hồi thực sự có hiệu lực?
13. Khi nào nên yêu cầu thời gian chờ hoặc phê duyệt nhiều người thay vì recovery tự động?
14. Vì sao helpdesk có thể là điểm yếu lớn hơn cả password hashing?
15. Nếu email đã bị chiếm, thông báo reset được gửi vào email đó có đủ làm bằng chứng recovery an toàn không?
16. Vì sao một transaction cập nhật hash và auth epoch vẫn không tự làm token bị thu hồi ở một microservice chỉ verify chữ ký JWT?
17. Khi khách hàng yêu cầu “khôi phục bằng mọi giá” nhưng không có bằng chứng phù hợp, chính sách an ninh cần ưu tiên điều gì?

**Ghi nhớ:** **Account recovery là một luồng xác thực đặc biệt, không phải lối tắt bỏ qua xác thực.** Password hash không thể giải mã để lấy mật khẩu cũ; recovery đúng là kiểm tra bằng chứng kiểm soát tài khoản, sử dụng token ngẫu nhiên đủ mạnh và một lần, đặt password mới bằng KDF với salt mới, thu hồi quyền truy cập cũ, xử lý race/an toàn hệ thống phân tán và bảo vệ người dùng khỏi social engineering. Độ mạnh của Argon2id, bcrypt, scrypt hay PBKDF2 chỉ có ý nghĩa đầy đủ khi đường khôi phục tài khoản cũng được thiết kế với mức bảo đảm phù hợp.
