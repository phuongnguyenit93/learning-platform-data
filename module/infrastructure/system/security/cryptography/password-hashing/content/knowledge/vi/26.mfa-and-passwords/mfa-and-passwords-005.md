# Fallback về mật khẩu: giữ vững mức bảo đảm khi MFA hoặc passkey không khả dụng

**Chương:** MFA và password  
**Chủ đề:** Fallback về mật khẩu  
**Phạm vi module:** `SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING` — lưu và xác minh mật khẩu an toàn trước nguy cơ dò đoán ngoại tuyến; phân biệt password hashing với mã hóa hai chiều; so sánh Argon2id, bcrypt, scrypt, PBKDF2; thực hành dùng salt, điều chỉnh work factor, nâng cấp hash và bảo vệ luồng đăng nhập.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích **fallback về mật khẩu** trong hệ thống có passkey, MFA và các phương thức khôi phục, phân biệt với việc **bỏ qua MFA**.
2. Xác định khi nào cho phép dùng **mật khẩu + yếu tố bổ sung**, khi nào phải đi qua **recovery flow** và khi nào phải từ chối yêu cầu.
3. Phân tích **authentication downgrade**, phishing, credential stuffing, brute force trực tuyến và ngoại tuyến khi tồn tại một đường đăng nhập yếu.
4. Thiết kế **trạng thái xác thực phía server**, mức bảo đảm của phiên, kiểm soát số lần thử, bước xác minh lại và việc thay đổi phương thức MFA.
5. Áp dụng Argon2id/scrypt/bcrypt/PBKDF2, salt, work factor và migration để bảo vệ **đường mật khẩu dự phòng**, kể cả khi mật khẩu ít được dùng.
6. Xây dựng checklist kiểm thử chống bypass, replay, account enumeration, hạ cấp mức bảo đảm và khóa tài khoản do tấn công.

## 1. Fallback về mật khẩu là gì?

Trong ứng dụng hỗ trợ nhiều cách đăng nhập, **fallback về mật khẩu** là việc người dùng chuyển sang nhánh xác thực sử dụng mật khẩu khi một phương thức chính, thường là **passkey**, không dùng được hoặc không có trên thiết bị hiện tại.

Ví dụ người dùng thường đăng nhập bằng passkey trên điện thoại. Khi dùng máy mới không có passkey đồng bộ, ứng dụng đưa ra một phương án dự phòng: **mật khẩu + MFA đã đăng ký**. Sau khi hoàn thành đủ bước, người dùng có thể truy cập theo mức bảo đảm mà hệ thống cho phép.

Điểm cốt lõi là:

> **Fallback thay đổi phương thức xác thực, không tự động cho phép giảm số bước xác thực hoặc bỏ yêu cầu bảo đảm bảo mật.**

Có ít nhất ba trường hợp dễ bị gọi nhầm cùng một tên:

- **Từ passkey sang mật khẩu:** thay một phương thức đăng nhập bằng một đường khác. Đường thay thế có thể cần mật khẩu **và** một yếu tố độc lập.
- **Từ TOTP/MFA sang chỉ mật khẩu:** bỏ một yếu tố bắt buộc vì thiết bị MFA không khả dụng. Đây là **downgrade nguy hiểm** nếu không có cơ chế recovery được phê duyệt.
- **Từ quên/mất mọi phương thức sang account recovery:** một luồng chứng minh quyền sở hữu, có hạn chế, thông báo và cấp lại phương thức xác thực; không đồng nghĩa “đăng nhập bình thường bằng password”.

Vì vậy nút UI “Dùng mật khẩu thay thế” phải được ánh xạ tới một **chính sách server-side cụ thể**, không chỉ là đường URL khác có ít điều kiện hơn.

## 2. Vì sao đường fallback có thể là mắt xích yếu nhất?

Một hệ thống có passkey chống phishing rất tốt vẫn có thể bị chiếm tài khoản nếu kẻ tấn công chỉ cần chọn “Đăng nhập bằng mật khẩu” rồi nhập mật khẩu đã lộ.

```text
Đường đăng nhập chính:
  Passkey được xác minh đúng bằng WebAuthn
  + kiểm tra user verification / policy phù hợp
  -> cấp phiên

Đường fallback bị thiết kế sai:
  Username + mật khẩu đúng
  -> bỏ qua MFA vì "không có thiết bị"
  -> cấp cùng một phiên, cùng quyền
```

Đối phương thường không cần phá WebAuthn. Họ chỉ cần **chọn đường yếu hơn** còn tồn tại trên server. Đây là **authentication downgrade** hoặc **fallback bypass**.

### Mô hình đe dọa

| Rủi ro | Đường khai thác | Hậu quả |
| --- | --- | --- |
| Mật khẩu đã lộ từ dịch vụ khác | Credential stuffing vào endpoint fallback | Chiếm tài khoản nếu thiếu MFA |
| Phishing | Lừa nhập mật khẩu và OTP vào trang giả | Vượt đường fallback không chống phishing |
| Mất thiết bị MFA | Client tự báo “thiết bị hỏng” | Nếu server tin client, có thể bỏ yếu tố thứ hai |
| Chiếm email khôi phục | Reset mật khẩu rồi đổi MFA quá dễ | Đối phương biến fallback thành đường takeover |
| API mobile/legacy | Endpoint cũ chỉ xác minh password | Bypass chính sách MFA trên web |
| Khôi phục mã dự phòng | Code dùng lại nhiều lần hoặc không ràng buộc tài khoản | Replay/cross-account |
| Database password hash bị lộ | Thử mật khẩu offline trên máy của kẻ tấn công | Cần password KDF và salt, API rate limit không đủ |
| Lỗi KMS/MFA provider | Hệ thống tự “tạm bỏ MFA” | Sự cố khả dụng biến thành lỗ hổng bảo mật |
| Hard lockout | Kẻ tấn công cố thử sai để khóa nạn nhân | Denial of service cho người dùng hợp lệ |

Đường fallback cần được xem như **một phương thức xác thực chính thức có cùng tiêu chuẩn review** với đường đăng nhập thường, không phải ngoại lệ UX ít được kiểm thử.

## 3. “Mật khẩu” không tự động đồng nghĩa “MFA”

MFA đòi hỏi sự kết hợp của các **loại yếu tố độc lập** theo chính sách, thường là:

1. **Something you know:** mật khẩu hoặc PIN thuộc vai trò yếu tố kiến thức trong đúng giao thức.
2. **Something you have:** thiết bị/khóa bảo mật/authenticator có khả năng tạo bằng chứng sở hữu.
3. **Something you are:** yếu tố sinh trắc học khi được hệ thống sử dụng đúng trong một cơ chế xác thực.

Mật khẩu + câu hỏi bảo mật (“tên thú cưng”) thường vẫn chỉ là **hai bí mật kiến thức**, không phải hai loại yếu tố độc lập. Tương tự, mật khẩu + một OTP được gửi đến chính email đã bị chiếm có thể có **độ độc lập và khả năng chống phishing hạn chế**, cần đánh giá theo kiến trúc và threat model.

**Passkey/WebAuthn** sử dụng mật mã khóa công khai và ràng buộc với nguồn gốc web (origin/RP ID). Nó có khả năng chống phishing theo giao thức nếu xác minh đúng challenge, origin, RP ID và các thuộc tính yêu cầu. Nhưng **không mặc nhiên mọi lần dùng passkey đều có cùng mức bảo đảm MFA**: hệ thống phải xét thuộc tính user verification, loại authenticator và chính sách của mình.

### Mức bảo đảm không chỉ là đếm số màn hình

Ví dụ hai luồng đều có “hai bước”:

```text
Luồng A: mật khẩu + TOTP nhập từ app
Luồng B: mật khẩu + một câu hỏi kiến thức cố định
```

Không thể coi A và B có mức bảo đảm tương đương chỉ vì có hai form. Tương tự, đường fallback mật khẩu + OTP có thể thỏa yêu cầu hai yếu tố ở một ngữ cảnh nhưng **không giữ được tính chống phishing** như passkey/WebAuthn. Các hành động nhạy cảm có thể cần **step-up bằng phương thức mạnh hơn**.

## 4. Ma trận quyết định fallback

Một chính sách an toàn nên tách **những gì người dùng có**, **mục đích đăng nhập** và **mức quyền cần cấp**.

| Tình huống | Nhánh phù hợp để đánh giá | Điều không được tự động làm |
| --- | --- | --- |
| Có passkey hoạt động | Ưu tiên WebAuthn với kiểm tra origin/challenge/UV theo policy | Không buộc tạo mật khẩu yếu để “phòng xa” |
| Không dùng được passkey nhưng có mật khẩu + MFA | Verify mật khẩu và yếu tố MFA đã đăng ký | Không cấp full session sau riêng password |
| Mất TOTP nhưng biết mật khẩu và có recovery code | Password + mã recovery chưa dùng, theo chính sách; có thể cấp **phiên giới hạn** để đăng ký lại MFA | Không coi recovery code là vé bỏ mọi kiểm soát |
| Biết mật khẩu nhưng không còn MFA hay recovery code | Quy trình account recovery có bảo đảm độc lập | Không cho nút “Bỏ qua MFA lần này” |
| Quên mật khẩu nhưng còn passkey hợp lệ | Tùy policy, dùng passkey/step-up để đặt mật khẩu mới | Không coi mật khẩu cũ có thể “giải mã” từ hash |
| Mất cả mật khẩu lẫn passkey/MFA | Account recovery được thẩm định, có giám sát và hạn chế | Không cấp quyền chỉ từ một email/username |
| Tài khoản passkey-only, không có mật khẩu | Chỉ các phương thức đã đăng ký hoặc recovery phù hợp | Không kích hoạt login bằng mật khẩu mặc định |
| Tài khoản đặc quyền hoặc thao tác rủi ro cao | Yêu cầu mức bảo đảm/step-up tương ứng, có thể không cho fallback password | Không hạ yêu cầu chỉ để giảm ticket hỗ trợ |
| MFA provider/KMS lỗi diện rộng | Chế độ sự cố đã phê duyệt, có thể tạm dừng xác thực nhạy cảm | Không “fail open” sang password-only |
| Tài khoản đã vô hiệu hóa | Từ chối mọi nhánh không được cho phép | Không coi fallback là cách mở lại tài khoản |

**Không có một ma trận mặc định phù hợp mọi dịch vụ.** Bảng hướng dẫn cách tư duy; đội kỹ thuật cần định nghĩa mức bảo đảm, loại tài khoản, rủi ro và quy định ngành đang áp dụng.

## 5. Ba trường hợp cụ thể

### 5.1. Từ passkey sang password + MFA

Người dùng chưa thể sử dụng passkey trên một thiết bị mới.

```text
1. Người dùng chọn "Dùng phương thức khác".
2. Server liệt kê/cung cấp các phương thức được phép theo policy.
3. Người dùng nhập mật khẩu.
4. Server xác minh password verifier đã lưu.
5. Nếu mật khẩu đúng, server cấp pre-auth session ngắn hạn.
6. Người dùng hoàn thành MFA độc lập đã đăng ký.
7. Server kiểm tra trạng thái account, risk policy, credential version.
8. Chỉ khi đủ điều kiện mới cấp phiên đầy đủ.
```

Đường này có thể chấp nhận được trong ứng dụng có chính sách cho phép password + MFA. **Nhưng** nếu user cần quyền đòi hỏi **phishing-resistant authentication**, password + TOTP không tự động đáp ứng điều kiện đó; phải hạn chế quyền hoặc yêu cầu passkey/security key.

### 5.2. Mất thiết bị MFA, còn mật khẩu

Một thiết kế nguy hiểm:

```text
if password_correct and user_clicked("I lost my MFA device"):
    login_success()     # SAI: client tự bỏ MFA
```

Đường đúng phải yêu cầu **bằng chứng khôi phục được phép**: recovery code chưa dùng, authenticator dự phòng, hoặc một quy trình account recovery có kiểm tra quyền riêng. Nếu người dùng chỉ có password, **không được tự cấp full session chỉ vì họ báo mất MFA**.

Với recovery code dự phòng, hệ thống thường phải ràng buộc mã với account và purpose, giới hạn thử, kiểm tra đã dùng chưa và **tiêu thụ nguyên tử** trước khi cho đi tiếp. Sau đó có thể yêu cầu người dùng đăng ký lại MFA và kiểm tra thiết bị/phiên đáng ngờ.

### 5.3. Không còn mật khẩu hoặc passkey

Đây là **account recovery**, không phải login thông thường.

Chính sách có thể yêu cầu liên kết reset ngẫu nhiên đủ mạnh, một hoặc nhiều bằng chứng độc lập, thời gian chờ cho thay đổi nhạy cảm, thông báo tới kênh đã xác minh trước đó, quy trình support có audit hoặc các cơ chế tương ứng. Những lựa chọn này phải được đánh giá theo nguy cơ chiếm quyền và quyền riêng tư.

Một mã email reset có thể cho phép **đặt mật khẩu mới**, nhưng không mặc nhiên phải được phép **vô hiệu hóa MFA**, đổi email và cấp một phiên đầy đủ trong cùng một yêu cầu. Đó là những quyền khác nhau cần xác minh riêng.

## 6. Thiết kế trạng thái xác thực trên server

Một lỗi phổ biến là chỉ lưu hai biến boolean `is_logged_in` và `mfa_disabled`. Những biến này không diễn đạt được sự khác biệt giữa:

- Đã nhập đúng password nhưng chưa xác minh yếu tố thứ hai.
- Đã verify passkey có user verification.
- Đã tiêu thụ recovery code nhưng chưa hoàn tất thiết lập lại MFA.
- Đã reset mật khẩu nhưng chưa đủ quyền cấp phiên đầy đủ.
- Đã đăng nhập trước khi account bị khóa hoặc authenticator bị thu hồi.

Một **state machine rõ ràng** giúp tránh bypass.

```mermaid
flowchart TD
    A["Anonymous"] --> B{"Phương thức được phép?"}
    B -->|Passkey| C["Verify WebAuthn challenge/origin/RP ID"]
    B -->|Password fallback| D["Validate input + rate limit + password KDF verify"]
    B -->|Account recovery| E["Recovery flow riêng có bằng chứng"]
    C --> F{"Passkey đáp ứng policy?"}
    F -->|Không| X["Từ chối/chuyển recovery có kiểm soát"]
    F -->|Có| G["Đánh giá assurance + trạng thái tài khoản"]
    D --> H{"Password đúng?"}
    H -->|Không| X
    H -->|Có| I["Pre-auth session ngắn hạn, quyền hạn hạn chế"]
    I --> J{"Bằng chứng bổ sung?"}
    J -->|MFA được đăng ký| K["Verify MFA"]
    J -->|Recovery code| L["Verify + atomic consume recovery code"]
    J -->|Không có| E
    K --> M{"Đủ policy?"}
    L --> M
    E --> N["Recovery-limited session hoặc reset có kiểm soát"]
    M -->|Không| N
    M -->|Có| G
    G --> O{"Đủ quyền cho mục tiêu?"}
    O -->|Có| P["Full session + giới hạn/step-up phù hợp"]
    O -->|Không| N
```

### Trạng thái phiên nên được biểu diễn thế nào?

| Trạng thái | Ý nghĩa | Quyền cần giới hạn |
| --- | --- | --- |
| `anonymous` | Chưa có bằng chứng xác thực | Chỉ truy cập công khai và bắt đầu flow |
| `password_verified` | Đã biết password nhưng chưa qua MFA | Chỉ hoàn tất/chuyển hướng MFA; không truy cập API tài khoản |
| `recovery_in_progress` | Đã có bằng chứng trong flow khôi phục | Chỉ tác vụ khôi phục đã phê duyệt, không gọi API thường |
| `mfa_verified` | Đã qua các yếu tố MFA theo scheme tương ứng | Có thể cấp quyền theo mức bảo đảm và rủi ro |
| `phishing_resistant_verified` | Đã xác minh phương thức chống phishing theo policy | Có thể được phép thao tác đòi hỏi mức bảo đảm cao |
| `restricted_session` | Chỉ có quyền thiết lập lại/bảo vệ account | Không coi là full session |
| `full_session` | Đủ điều kiện đăng nhập hiện tại | Vẫn cần step-up cho thao tác nhạy cảm |

Đây là **tên trạng thái minh họa**, không phải chuẩn bắt buộc. Trong production nên lưu **bằng chứng đã xác minh và phương thức được dùng**, không chỉ một chuỗi `assurance=high` do client tự gửi.

### Các ràng buộc không được bỏ qua

- Phiên pre-auth phải **ngắn hạn**, ràng buộc một account/flow/challenge và không cấp API thông thường.
- Sau khi MFA/recovery thành công, nên **rotate session identifier** và áp dụng bảo vệ chống session fixation.
- Kiểm tra `credential_version`, `authenticator_version` hoặc trạng thái thu hồi khi chuyển từ pre-auth sang full session.
- Nếu người dùng đổi mật khẩu, reset MFA hoặc account bị khóa trong lúc flow đang chạy, **không được cấp phiên dựa trên snapshot cũ**.
- Bằng chứng xác thực phải được **server tạo và cập nhật**, không nhận `mfa_completed=true` từ request.
- MFA, passkey hoặc recovery challenge phải ràng buộc **purpose**, thời hạn, số lần thử và trạng thái sử dụng.

## 7. Cần giữ password verifier an toàn ngay cả khi ưu tiên passkey

Một sai lầm phổ biến: “Người dùng chủ yếu dùng passkey nên mật khẩu chỉ là dự phòng; chúng ta có thể hash nhanh hơn”. Thực tế, **đường dự phòng vẫn là đường tấn công được kẻ xấu chọn**.

Nếu có mật khẩu cục bộ, bộ xác minh phải được lưu an toàn:

| Phương án | Đặc tính | Ghi chú cho fallback |
| --- | --- | --- |
| **Argon2id** | Memory-hard, điều chỉnh memory/time/parallelism | Thường ưu tiên cho hash mới nếu thư viện và năng lực cho phép |
| **scrypt** | Memory-hard với tham số N/r/p | Phương án phù hợp khi Argon2id không khả dụng |
| **bcrypt** | CPU work factor, có lịch sử triển khai lâu | Chú ý giới hạn 72 **byte**, tiền xử lý và migration legacy |
| **PBKDF2-HMAC** | Chi phí CPU theo iterations, không memory-hard | Phù hợp ràng buộc thư viện/tuân thủ cần thiết |
| **SHA-256/512 một vòng** | Quá nhanh để thử ứng viên password | **Không lưu mật khẩu theo cách này** |
| **Mã hóa hai chiều password** | Có thể giải mã khi có khóa | Không dùng để lưu password verifier thông thường |

Tất cả các password KDF cần chính sách về **salt ngẫu nhiên riêng**, lựa chọn tham số dựa trên benchmark, định dạng chứa scheme/version/cost và rehash khi đã xác minh thành công.

### Vì sao rate limit không đủ?

Nếu DB chứa password hash bị lộ, kẻ tấn công có thể tự chạy dictionary attack **offline**. Không một rate limiter ở `/login` có thể nhìn thấy quá trình này. Dùng Argon2id/scrypt/bcrypt/PBKDF2 làm **từng phép thử** tốn tài nguyên, trong khi MFA/passkey giảm tác hại của việc đoán được password.

Nhưng nếu fallback chỉ cần password, kẻ tấn công có thể dùng một mật khẩu đã đoán được. **Password KDF mạnh không thể biến password-only thành MFA.**

### Nếu tài khoản passkey-only không có mật khẩu?

Không tạo `password_hash=SHA256("")`, đặt mật khẩu mặc định, dùng mật khẩu từ email hoặc tự bật một đường password fallback. Nếu cho phép người dùng **thêm mật khẩu sau này**, việc đăng ký credential mới là một **thao tác nhạy cảm**, cần xác minh lại bằng phương thức đã đăng ký đủ mức bảo đảm, kiểm tra rủi ro, ghi audit và thông báo.

## 8. Chính sách tạo/kiểm tra mật khẩu cho nhánh fallback

Một nhánh mật khẩu dự phòng cần hưởng **toàn bộ chính sách password**:

1. Chấp nhận passphrase đủ dài, hỗ trợ Unicode theo quy tắc nhất quán; không tự trim/cắt ký tự ngoài quy tắc được công bố.
2. Kiểm tra các mật khẩu thường gặp hoặc đã bị lộ bằng cơ chế phù hợp; không ép các quy tắc ký tự phức tạp chỉ để tăng tính hình thức.
3. Hash mới bằng Argon2id hoặc KDF được phê duyệt, salt mới từ CSPRNG và tham số đã benchmark.
4. Lưu scheme/version, salt và work factor cùng verifier; **không lưu plaintext** hoặc mật khẩu mã hóa hai chiều.
5. Verify theo algorithm đã lưu, không tin `algorithm` từ request.
6. Nếu hash legacy được phép, verify đúng rồi **rehash từ mật khẩu vừa xác minh** vào cấu hình mới, với cập nhật có điều kiện.
7. Bảo vệ pepper (nếu có) ngoài database; **không bỏ pepper** khi secret manager lỗi.
8. Không gửi mật khẩu, hash, salt, pepper hoặc recovery code qua email thông báo.

**Bcrypt legacy:** nếu một thư viện cũ từng cắt mọi password ở byte 72, verify thành công đối với một chuỗi dài **không chứng minh suffix đã được kiểm tra**. Không tự rehash toàn bộ ứng viên dài thành Argon2id như thể mọi byte đều đã được xác nhận; cần chính sách migration/step-up/reset rõ.

### Đăng nhập bằng passkey không “nâng cấp” password hash

Nếu người dùng chỉ đăng nhập bằng passkey, server không có mật khẩu gốc trong request nên **không thể tính lại Argon2id(password)** để nâng cấp hash cũ. Nếu cần nâng cấp password hash, hệ thống có thể thực hiện khi người dùng đăng nhập bằng mật khẩu đúng hoặc đặt password mới qua một luồng được xác thực đủ mạnh. Không bọc `Argon2id(old_hash)` rồi coi đó là hash trực tiếp của mật khẩu.

## 9. Đừng để fallback làm đường bỏ MFA

Một thiết kế lỗi thường thấy:

```python
# VÍ DỤ SAI: không dùng trong ứng dụng thật.
def insecure_login(password_ok, mfa_available):
    if not password_ok:
        return False
    if not mfa_available:
        return True  # SAI: mất yếu tố -> bỏ yêu cầu MFA
    return verify_second_factor()
```

Điểm sai là **độ sẵn có của yếu tố do client báo** bị dùng như quyết định giảm chính sách. Khi biết được mật khẩu đã lộ, đối phương chỉ cần yêu cầu “không có MFA” để đăng nhập.

Một thiết kế khác cũng sai:

```text
/password-login: password + TOTP
/legacy-login:  password-only
/mobile-login:  password-only
/support-login: "đã hỏi ngày sinh" -> bypass MFA

=> Nút web có thể an toàn, nhưng cùng account vẫn bị chiếm từ endpoint khác.
```

**Chính sách phải nằm trong service xác thực chung**, áp dụng cho web, mobile, API, admin, SSO bridge và các bản triển khai cũ. Không được tạo một exception không có kiểm soát chỉ vì một client gặp khó với MFA.

## 10. Ví dụ Python-like: chính sách server-side cho fallback

Đây là **pseudocode có kiểu dữ liệu minh họa**, không phải hệ thống authentication hoàn chỉnh. Những hàm `identity_store`, `password_kdf`, `mfa_service`, `recovery_store`, `session_service` và `risk_policy` cần có implementation an toàn riêng.

```python
from dataclasses import dataclass
from enum import Enum

class AuthMethod(Enum):
    PASSKEY = "passkey"
    PASSWORD_MFA = "password_plus_mfa"
    PASSWORD_RECOVERY_CODE = "password_plus_recovery_code"
    ACCOUNT_RECOVERY = "account_recovery"

class AccessLevel(Enum):
    DENIED = "denied"
    RECOVERY_ONLY = "recovery_only"
    STANDARD = "standard"
    PHISHING_RESISTANT = "phishing_resistant"

@dataclass(frozen=True)
class VerifiedEvidence:
    # Bằng chứng được TẠO BỞI SERVER sau khi verify, không từ client.
    account_id: str
    method: AuthMethod
    password_verified: bool
    factor_verified: bool
    webauthn_origin_verified: bool
    user_verification_satisfied: bool
    credential_version: int
    authenticator_version: int
    recovery_code_consumed: bool = False

def evaluate_access(
    evidence: VerifiedEvidence,
    account_policy,
    current_credential_version: int,
    current_authenticator_version: int,
) -> AccessLevel:
    if evidence.credential_version != current_credential_version:
        return AccessLevel.DENIED
    if evidence.authenticator_version != current_authenticator_version:
        return AccessLevel.DENIED

    if account_policy.disabled_or_locked:
        return AccessLevel.DENIED

    if evidence.method == AuthMethod.PASSKEY:
        if not evidence.webauthn_origin_verified:
            return AccessLevel.DENIED
        # Thực tế WebAuthn phải verify cả challenge, RP ID,
        # signature, authenticator data và policy liên quan.
        if not evidence.user_verification_satisfied:
            return AccessLevel.RECOVERY_ONLY  # Hoặc DENIED theo policy.
        return AccessLevel.PHISHING_RESISTANT

    if evidence.method == AuthMethod.PASSWORD_MFA:
        if evidence.password_verified and evidence.factor_verified:
            return AccessLevel.STANDARD
        return AccessLevel.DENIED

    if evidence.method == AuthMethod.PASSWORD_RECOVERY_CODE:
        if (
            evidence.password_verified
            and evidence.recovery_code_consumed
            and evidence.factor_verified
        ):
            # Minh họa lựa chọn thận trọng: dùng flow này để
            # thiết lập lại MFA, không tự cấp quyền cao nhất.
            return AccessLevel.RECOVERY_ONLY
        return AccessLevel.DENIED

    if evidence.method == AuthMethod.ACCOUNT_RECOVERY:
        # Chính sách recovery độc lập; không cấp full login ở đây.
        return AccessLevel.RECOVERY_ONLY

    return AccessLevel.DENIED
```

### Những chỗ không được hiểu sai trong ví dụ

- `VerifiedEvidence` phải do **backend** tạo sau khi verify thực sự. Nếu client tự gửi object với tất cả cờ `True`, thiết kế là vô nghĩa.
- `PASSKEY` trong ví dụ chỉ được cấp mức cao khi bên ngoài đã **xác minh đầy đủ WebAuthn**, không chỉ kiểm tra `origin` và `user_verification`. Hàm này là **policy gate**, không thay cho WebAuthn verifier.
- `RECOVERY_ONLY` phải là **session thực sự bị giới hạn**, không phải full session với một nhãn để hiển thị.
- Nhánh recovery code có thể cấp mức khác theo threat model, nhưng không được tự giả định tương đương passkey phishing-resistant.
- `disabled_or_locked` ở pseudocode cần phân biệt **khóa do rủi ro**, **đình chỉ tài khoản** và **hạn mức đăng nhập tạm thời** theo policy thực tế.
- Quyền `STANDARD` và `PHISHING_RESISTANT` không phải thứ bậc đủ diễn đạt mọi chuẩn assurance; triển khai thực phải mang các thuộc tính phương thức và thời gian xác minh thích hợp.

### Pseudocode điều phối login

```text
start_password_fallback(login_identifier, password):
    enforce_request_size_and_source_rate_limit()
    account = server_resolve_identity(login_identifier)
    enforce_account_attempt_limit_before_expensive_KDF(account)

    if no_local_password_credential(account):
        return generic_auth_response()

    record = validate_password_verifier_scheme_and_cost(account.record)
    password_ok = verify_password_by_record_scheme(record, password)

    if not password_ok:
        record_failure_and_return_generic_error()

    pending = create_short_lived_preauth_session(
        account_id=account.id,
        evidence="password_verified",
        credential_version=account.credential_version,
        authenticator_version=account.authenticator_version,
        allowed_next_steps=server_policy_allowed_factors(account),
    )
    return next_challenge(pending)

finish_password_fallback(preauth_session, factor_proof):
    require_valid_and_unexpired_preauth(preauth_session)
    enforce_factor_attempt_limit()
    require_factor_is_registered_and_allowed_for_account()
    verify_factor_and_consume_replay_sensitive_proof_if_needed()
    require_credential_and_authenticator_versions_unchanged()
    access = evaluate_server_evidence_against_policy()

    if access == RECOVERY_ONLY:
        rotate_session_and_issue_limited_recovery_grant()
    elif access == STANDARD:
        rotate_session_and_issue_normal_session()
    else:
        reject_without_full_session()
```

**Quan trọng:** không có chỗ nào trong luồng này mang ý nghĩa “người dùng bảo không có MFA nên bỏ qua bước”. Nếu không còn yếu tố phù hợp, hệ thống chuyển sang **account recovery** với bằng chứng độc lập hoặc từ chối.

## 11. Recovery code là lối dự phòng cho MFA, không phải mật khẩu thứ hai

Một backup recovery code thường được sinh bằng CSPRNG và cung cấp trước cho người dùng khi họ bật MFA. Nếu thiết kế cho mục đích này, code thay thế **một lần** cho yếu tố MFA bị mất **sau khi mật khẩu được xác minh**.

Các yêu cầu cốt lõi:

- Code có **entropy cao**, được sinh ngẫu nhiên; không phải mã 6 chữ số từ ngày sinh hoặc email.
- Máy chủ lưu **digest/HMAC hoặc verifier** của code thay vì mã gốc, ràng buộc với account, purpose và bộ mã đang hoạt động.
- Rate limit theo account, nguồn và flow; không tiết lộ “mã đã dùng”, “mã sai” hay “mã của tài khoản khác” qua thông báo khác biệt.
- **Atomic consume:** hai request dùng cùng code đồng thời chỉ một request thành công.
- Người dùng được khuyến khích lưu code tại password manager hoặc bản sao ngoại tuyến an toàn, không gửi mã nguyên bộ vào email mặc định.
- Sau sử dụng, ghi audit và cân nhắc thông báo qua kênh đã xác minh; cho phép tạo bộ mã mới/đăng ký lại MFA sau step-up đủ mạnh.
- Không cho mã của `purpose=mfa-recovery` được chấp nhận tại `purpose=password-reset` trừ khi thiết kế đã phê duyệt một sơ đồ quyền hạn riêng.

### Vì sao một lần dùng cần thao tác nguyên tử?

```text
Request A: kiểm tra recovery_code_X chưa dùng -> có
Request B: kiểm tra recovery_code_X chưa dùng -> có
Request A: cho phép qua MFA
Request B: cho phép qua MFA
Sau đó cả hai mới đánh dấu code đã dùng
```

Cách “đọc rồi ghi” này cho phép **replay trong race window**. Nên dùng DB transaction/UPDATE có điều kiện hoặc một primitive nguyên tử tương đương:

```sql
-- SQL minh họa, không phải lược đồ bắt buộc.
UPDATE recovery_codes
SET used_at = CURRENT_TIMESTAMP
WHERE account_id = :account_id
  AND code_set_version = :active_version
  AND purpose = 'mfa-recovery'
  AND verifier_digest = :candidate_digest
  AND used_at IS NULL
  AND revoked_at IS NULL
RETURNING id;
```

Chỉ coi là thành công nếu **đúng một hàng** được cập nhật, kèm kiểm tra active set/version phù hợp trong giao dịch. Khi cơ sở dữ liệu không hỗ trợ `RETURNING`, cần dùng tính năng transaction và affected-row count tương đương.

### SHA-256 cho recovery code có mâu thuẫn với bài password hashing?

Không nhất thiết. Một code ngẫu nhiên **128 bit từ CSPRNG** có nguồn entropy khác mật khẩu do người dùng chọn. Digest SHA-256 hoặc HMAC-SHA256 ngoài DB có thể phù hợp để lưu verifier của **token cao entropy**, trong khi `SHA256(password)` một vòng vẫn **không phù hợp** cho mật khẩu vì offline guessing theo từ điển.

Nếu code ngắn, entropy thấp hoặc do người dùng tự chọn, đừng áp dụng lý luận “SHA-256 đủ vì token ngẫu nhiên”. Cần đánh giá như bí mật có ít ứng viên và xây dựng kiểm soát tương ứng.

## 12. Quên mật khẩu khác với mất MFA

Cần giữ các quy trình độc lập:

| Điều người dùng mất | Điều còn có thể dùng | Quy trình và giới hạn |
| --- | --- | --- |
| Mất passkey trên thiết bị hiện tại | Password + MFA đã đăng ký | Password fallback nếu policy cho phép |
| Mất thiết bị TOTP | Password + recovery code chưa dùng | MFA recovery, có thể restricted session |
| Quên mật khẩu | Passkey đã đăng ký và verify đủ bảo đảm | Có thể **đặt mật khẩu mới** sau step-up theo policy |
| Quên mật khẩu | Email reset token được bảo vệ | Reset password có TTL, một lần dùng; **không mặc nhiên bỏ MFA** |
| Mất password và mọi MFA/passkey | Không còn phương thức đăng nhập chuẩn | Account recovery độc lập, có chống takeover |
| Chỉ email liên hệ bị mất | Password + MFA/passkey | Thay contact qua luồng nhạy cảm có xác minh |
| Không còn phương thức nào và không đủ bằng chứng recovery | Không thể chứng minh quyền sở hữu | Có thể không khôi phục được; không tạo đường bypass |

**Không nên âm thầm vô hiệu hóa MFA chỉ vì mật khẩu đã được reset.** Nếu chính sách muốn cho reset mật khẩu và MFA đồng thời, quy trình đó phải được thiết kế và thẩm định như **khôi phục toàn bộ tài khoản**, không phải một tác dụng phụ không kiểm soát của password reset.

### Đổi email + đổi mật khẩu + reset MFA

Nếu một đường fallback cho phép cả ba thao tác trong cùng một phiên mức thấp, kẻ tấn công có thể **chiếm hoàn toàn các phương thức khôi phục**. Nên phân loại mức rủi ro cao, yêu cầu fresh step-up/phương thức đáng tin, gửi thông báo tới kênh đã xác minh trước thay đổi khi phù hợp và giới hạn tác động trong các tình huống bất thường.

Không gửi thông báo chỉ tới **email mới vừa được khai báo nhưng chưa xác minh**, vì điều này có thể làm chủ tài khoản cũ mất khả năng nhận biết việc chiếm quyền. Đồng thời cần tôn trọng quyền riêng tư và vòng đời sở hữu email cũ.

## 13. Ngăn algorithm confusion và downgrade trong verify mật khẩu

Một trường hợp khác của fallback là **thử thuật toán hash khác** khi xác minh không khớp, điều này có thể trở thành lỗ hổng:

```text
SAI:
  thử Argon2id(password)
  nếu không khớp -> thử SHA256(password)
  nếu không khớp -> thử MD5(password)
  nếu không khớp -> cho retry không giới hạn
```

Server phải định danh scheme/version từ **record đã lưu** và chỉ gọi verifier tương ứng, với allowlist và resource bounds. Không lấy `algorithm=sha256` từ request để quyết định phép xác minh.

Tương tự, fallback authentication method phải tuân theo **policy đã đăng ký của account**. Không cho client tự chọn `amr=["mfa"]`, `acr="high"`, `skip_factor=true` hoặc `passkey_unavailable=true` rồi server công nhận.

### Rehash khi đăng nhập bằng mật khẩu

Nếu password verifier cũ là bcrypt/PBKDF2, sau khi verify mật khẩu đúng và qua các kiểm tra chính sách cần thiết, hệ thống có thể tạo Argon2id hash mới với salt mới và cost hiện hành. Khi ghi DB phải dùng **compare-and-swap/credential version** để không ghi đè lần đổi mật khẩu từ request khác.

Nếu dữ liệu legacy chứa SHA-256 một vòng, cần có chính sách migration rõ, hạn chế thời gian tồn tại và phản ứng sự cố nếu hash cũ đã bị lộ. **Không bật một nhánh SHA-256 để cứu mọi login lỗi**.

## 14. Rate limiting phải bao quanh mọi đường fallback

Fallback thường có ít người dùng hơn, nên dễ bị bỏ sót cấu hình rate limiter. Kẻ tấn công lại có xu hướng nhắm chính đường đó.

Các lớp bảo vệ gồm:

| Lớp | Mục tiêu |
| --- | --- |
| Per-account login attempts | Tổng số lần thử mật khẩu nhắm cùng account từ mọi IP |
| Per-source / IP / device risk | Chặn nguồn thử nhiều account hoặc tự động hóa |
| Per-tenant / global quota | Tránh chiến dịch password spraying hoặc cạn hạ tầng |
| MFA/recovery challenge attempts | Giới hạn thử OTP, backup code và challenge theo flow |
| KDF concurrency limit | Giới hạn CPU/RAM khi chạy Argon2id/scrypt/bcrypt/PBKDF2 |
| Re-enrollment/reset rate limit | Tránh spam, gửi email ồ ạt và cưỡng ép thay yếu tố |
| Session and token limits | Ngăn replay, session fixation và lạm dụng phiên pre-auth |

**Admission trước KDF:** nếu chỉ tăng bộ đếm khi mật khẩu sai **sau** verify, hàng trăm request đồng thời có thể đều đi qua rồi cùng chạy Argon2id. Cần một hạn mức attempt nguyên tử được đặt **trước phép hash/verify đắt tiền**, bên cạnh failure-risk counter.

**Không nên hard-lock account vĩnh viễn** sau vài lần sai để tránh attacker khóa nạn nhân. Ưu tiên điều tiết, step-up và quy trình hỗ trợ hợp lệ; đánh giá riêng account đặc quyền.

### Bài toán tài nguyên Argon2id

Nếu một Argon2id verify dùng khoảng 64 MiB vùng làm việc, 40 verify đồng thời có thể cần xấp xỉ **2,5 GiB**, chưa tính overhead. Account rate limit không ngăn 40 request tới **40 tài khoản khác nhau**. Vì vậy cần KDF pool/semaphore và queue hữu hạn.

**MFA không thay thế password hashing.** Nếu DB bị lộ, rate limit API không chặn offline guessing; Argon2id/scrypt/bcrypt/PBKDF2 với salt và work factor thích hợp vẫn phải được dùng.

## 15. Chống account enumeration qua màn hình lựa chọn phương thức

Một UI như:

```text
Nhập email:
  "Tài khoản này có passkey và TOTP"
  "Email này không tồn tại"
  "Tài khoản này chỉ dùng mật khẩu"
```

có thể giúp kẻ tấn công **liệt kê tài khoản và các phương thức MFA đã đăng ký**. Đây là dữ liệu nhạy cảm về cấu hình xác thực.

Để giảm rò rỉ:

1. Với danh tính chưa được xác minh, tránh tiết lộ chi tiết trạng thái account/factor qua body, status, thông báo hoặc timing nếu threat model yêu cầu.
2. Một số passkey discovery có UX và thuộc tính privacy riêng; phải dùng **WebAuthn đúng giao thức** thay vì công bố danh sách credential cho bất kỳ email nhập vào.
3. Chỉ hiển thị phương thức fallback chi tiết sau **bằng chứng thích hợp** hoặc trong flow đã được server kiểm soát.
4. Không chỉ dựa vào che thông báo: rate limit, auth challenge, cache/timing và recovery email side effects cũng có thể rò thông tin.
5. Với user chưa tồn tại, áp dụng nguồn/global abuse controls để tránh có nhánh hoàn toàn miễn giới hạn; không chạy password KDF vô hạn chỉ để cố làm đều timing.
6. Đánh giá access logs, telemetry và UI analytics; không gắn email/username raw hoặc factor identifiers làm metric labels.

**Lưu ý về UX:** không nhất thiết giấu mọi lựa chọn trên giao diện công khai nếu kiến trúc yêu cầu khám phá phương thức. Mục tiêu là giảm **sự khác biệt có thể bị lạm dụng** dựa trên threat model, đồng thời giữ quy trình sử dụng được.

## 16. Lỗi bên ngoài giống nhau, lỗi bên trong cần phân loại

Không phải mọi lần fallback thất bại đều là “sai mật khẩu”.

| Trạng thái nội bộ | Điều xảy ra | Cách xử lý |
| --- | --- | --- |
| `BAD_PASSWORD` | Password verifier hợp lệ nhưng không khớp | Từ chối, ghi nhận thử sai |
| `MFA_REQUIRED` | Password đúng nhưng chưa đủ yếu tố | Chỉ cấp pre-auth session |
| `MFA_PROOF_INVALID` | Bằng chứng MFA không hợp lệ | Giới hạn thử, không cấp full session |
| `RECOVERY_REQUIRED` | Không còn yếu tố phù hợp | Chuyển sang recovery độc lập, không bypass |
| `RECOVERY_CODE_USED` | Code đã tiêu thụ | Từ chối sử dụng lại; thông điệp chung |
| `POLICY_LEVEL_INSUFFICIENT` | Đã login nhưng không đủ bảo đảm cho hành động | Yêu cầu step-up tương ứng |
| `INVALID_HASH_RECORD` | Record không rõ scheme/cost hoặc hỏng | Fail closed; cảnh báo dữ liệu |
| `PEPPER_OR_KMS_UNAVAILABLE` | Không thể verify scheme có pepper | Fail closed; không bỏ pepper |
| `MFA_PROVIDER_UNAVAILABLE` | Không thể kiểm chứng yếu tố | Theo chính sách sự cố, không tự login password-only |
| `ACCOUNT_DISABLED` | Tài khoản bị vô hiệu hóa | Từ chối; recovery không tự mở khóa |
| `CONCURRENT_CREDENTIAL_CHANGE` | Password/factor đã thay khi flow chạy | Hủy hoặc xác minh lại flow theo policy |

HTTP response không nên công bố những lý do chi tiết giúp enumeration hay hướng dẫn bypass. Nhưng **telemetry nội bộ phải phân biệt** sai mật khẩu, lỗi nhà cung cấp MFA, hash dữ liệu hỏng và giới hạn tài nguyên để hỗ trợ điều tra.

Không log plaintext password, OTP, recovery code, hash, pepper hay WebAuthn private key. Các giá trị nhạy cảm trong request phải được loại khỏi trace/APM và audit.

## 17. Khi nhà cung cấp MFA hoặc KMS không khả dụng

Một quyết định tưởng như thực dụng:

> “Nếu MFA server lỗi, tạm cho qua bằng password để người dùng không bị kẹt.”

Đây là rủi ro **fail-open security** nghiêm trọng. Đối phương có thể gây lỗi hoặc tận dụng thời điểm hệ thống suy giảm để đăng nhập bằng mật khẩu đã biết.

### Cách tiếp cận an toàn

- **Không tự hạ yêu cầu bảo mật** vì timeout, lỗi mạng hoặc lỗi nhà cung cấp.
- Có phương thức dự phòng **đã đăng ký trước** (ví dụ security key dự phòng, TOTP offline hoặc recovery code) được phép theo policy.
- Nếu không có yếu tố xác minh đáng tin, **không cấp phiên đầy đủ**; có thể cung cấp recovery-limited flow có xác minh riêng.
- Giới hạn request trong chế độ degraded, tránh retry MFA/KDF vô hạn gây lan rộng sự cố.
- Có kế hoạch ứng phó/outage rõ ràng, giám sát tỷ lệ thất bại và thông báo tình trạng dịch vụ phù hợp.
- Với tài khoản khẩn cấp/break-glass, sử dụng **quy trình riêng có kiểm soát, ghi audit và đánh giá**, không tạo một cờ chung “bypass_mfa=true”.

Tương tự, nếu pepper nằm ở KMS và KMS lỗi, **không bỏ pepper** để verify password bằng một scheme khác. Một nhánh fallback về mật khẩu không đồng nghĩa fallback về **mật mã yếu hơn**.

## 18. Thay đổi và xóa phương thức MFA là thao tác nhạy cảm

Sau khi hoàn tất fallback, người dùng có thể muốn thêm passkey mới hoặc thay TOTP đã mất. Đây là bước nguy hiểm: kẻ tấn công có thể lợi dụng **phiên recovery có bảo đảm thấp** để xóa yếu tố mạnh và chiếm quyền lâu dài.

Quy trình tốt nên xem xét:

1. Kiểm tra **fresh authentication/step-up** hoặc bằng chứng recovery đủ mức cho thao tác cụ thể.
2. Giới hạn quyền trong phiên phục hồi: ví dụ chỉ cho phép đăng ký một yếu tố mới, không cho đồng thời đổi email, tắt MFA và xuất dữ liệu nhạy cảm.
3. Thông báo qua kênh đã xác minh khi **thêm/xóa authenticator**, đổi password, đổi email hoặc dùng recovery code.
4. Khi có nhiều authenticator, không xóa phương thức cũ trước khi **xác minh thành công** phương thức mới và cập nhật atomically.
5. Quản lý `authenticator_version` và session revocation để các phiên pre-auth cũ không được dùng tiếp sau thay đổi.
6. Với hành động có rủi ro cao, cân nhắc delay, additional approval hoặc manual review theo chính sách, nhưng không tạo lockout không thể khôi phục.
7. Ghi audit actor, sự kiện, thời gian và nguồn ở mức cần thiết; không ghi khóa riêng, mã bí mật hay password.

**Đổi mật khẩu không tự thu hồi mọi phiên hoặc vô hiệu hóa MFA**. Những chính sách đó phải được thực thi riêng, nhất quán qua web/mobile/API.

## 19. Kiểm thử downgrade và bypass

Một bộ kiểm thử hợp lệ cần bao phủ **tất cả** đường bắt đầu, chuyển đổi, xác minh và cấp phiên.

| Kịch bản | Kỳ vọng |
| --- | --- |
| Passkey hợp lệ, policy cho phép | Verify đúng WebAuthn, cấp quyền theo mức bảo đảm |
| Passkey challenge bị replay | Bị từ chối; challenge một lần và có hạn |
| WebAuthn origin/RP ID không khớp | Không chấp nhận assertion |
| Passkey không đạt user verification bắt buộc | Không gán mức bảo đảm yêu cầu UV |
| User chọn password fallback | Server yêu cầu đúng các yếu tố theo policy |
| Password đúng nhưng chưa có MFA | Chỉ có pre-auth, không đọc/sửa tài nguyên account |
| Password sai | Từ chối; rate limit, không tiết lộ trạng thái account |
| Client gửi `skip_mfa=true` | Hoàn toàn không ảnh hưởng chính sách |
| Client sửa `acr=high` hoặc `amr=["mfa"]` | Server không tin; dùng evidence do server verify |
| Client gửi `passkey_not_available=true` | Không tự bỏ MFA |
| Endpoint mobile/legacy chỉ password | Bị chặn full session nếu account yêu cầu MFA |
| Cùng account đăng nhập qua email/username alias | Hạn mức account thống nhất sau identity lookup |
| Password đúng, TOTP sai | Không cấp full session |
| TOTP đúng nhưng challenge thuộc account khác | Không chấp nhận |
| TOTP/recovery proof bị dùng lại | Chống replay theo cơ chế tương ứng |
| Recovery code đúng, chưa dùng, đúng account/purpose | Atomic consume một lần |
| Hai request dùng cùng recovery code | Chỉ một request có thể tiêu thụ thành công |
| Recovery code đã dùng/thu hồi | Không được chấp nhận |
| Password + recovery code khi policy chỉ cho restricted recovery | Không tự cấp quyền API đầy đủ |
| Mất mọi MFA, chỉ còn password | Không có nút bỏ qua; chuyển recovery chính thức |
| Password reset token đã dùng | Không sử dụng lại hoặc tự vô hiệu hóa MFA |
| Tài khoản passkey-only không có password | Không tạo hoặc cho phép mật khẩu mặc định |
| Thêm password vào account passkey-only | Phải qua xác thực lại và thông báo theo policy |
| Bcrypt legacy từng cắt 72 byte | Không rehash suffix chưa xác minh như thể đã chứng minh |
| Hash Argon2id m/t/p cực lớn hoặc PBKDF2 iterations bất thường | Validate resource bounds trước KDF |
| KMS/pepper lỗi | Fail closed, không fallback SHA-256/không pepper |
| MFA provider lỗi | Không cấp password-only full session |
| Account bị vô hiệu hóa trong lúc pending | Không cấp phiên sau khi state thay đổi |
| Credential/authenticator version đổi giữa hai bước | Flow bị hủy/xác minh lại, không dùng snapshot cũ |
| Hai lần thay MFA đồng thời | Transaction/CAS không tạo state không nhất quán |
| Login fallback từ hàng trăm IP nhắm một account | Per-account limiter gộp mọi nguồn |
| Password spraying nhiều account | Source/global budgets và phát hiện chiến dịch |
| Nhiều Argon2id verify cùng lúc | KDF concurrency và RAM budget được bảo vệ |
| Unknown vs known account | Không lộ rõ qua status/body/timing hoặc danh sách MFA |
| Notifications về fallback/recovery | Gửi đúng event, không có password/code/OTP |
| Log/tracing/analytics | Không ghi secrets, thông tin MFA không cần thiết |
| Step-up cho thao tác nhạy cảm | Không chấp nhận phiên fallback có bảo đảm không đủ |

### Kiểm thử trạng thái API thay vì chỉ UI

Việc nút “Bỏ qua MFA” không hiển thị **không chứng minh** backend an toàn. Phải kiểm thử trực tiếp bằng request giả tới endpoint hoàn tất phiên, đổi yếu tố, đổi email, password reset và cấp token. Chỉ khi có **bằng chứng server-side** phù hợp mới được đổi trạng thái.

### Kiểm thử đua tranh

Đặc biệt quan trọng:

- **Passkey challenge vs replay:** hai lần submit cùng challenge; chỉ lần hợp lệ đầu tiên được dùng.
- **Recovery code consume vs consume:** hai yêu cầu cùng mã; chỉ một cập nhật thành công.
- **Factor removal vs pending login:** authenticator bị thu hồi khi một flow vẫn còn pre-auth; flow cũ không được cấp full session.
- **Password reset vs rehash:** login cũ không ghi đè password mới.
- **Session issue vs account disable:** kiểm tra trạng thái hiện hành trước khi cấp quyền.

Các kiểm thử phải dùng tài khoản, mã OTP và recovery code **giả** trong môi trường được phép.

## 20. Giám sát đường fallback

Một đường dự phòng ít được dùng có thể trở thành mục tiêu chính của credential stuffing. Cần đo **tần suất và tỷ lệ rủi ro**, không chỉ số lỗi tổng quát.

| Metric / event | Mục tiêu |
| --- | --- |
| `auth_fallback_started_total` | Phát hiện spike người dùng/đối phương chọn fallback |
| `auth_fallback_password_verified_total` | Theo dõi số request qua bước password, không log password |
| `auth_fallback_mfa_failed_total` | Phát hiện thử đoán yếu tố thứ hai |
| `auth_fallback_recovery_consumed_total` | Theo dõi recovery code được dùng |
| `auth_fallback_full_session_issued_total` | Kiểm tra xem full session chỉ được cấp khi đủ policy |
| `auth_downgrade_policy_denied_total` | Phát hiện client yêu cầu mức quyền không hợp lệ |
| `auth_recovery_flow_started_total` | Phát hiện nhiều flow khôi phục bất thường |
| `auth_account_factor_changed_total` | Audit thêm/xóa passkey/MFA |
| `auth_kdf_inflight` | Theo dõi áp lực CPU/RAM của đường password |
| `auth_mfa_provider_error_total` | Phân biệt outage và sai OTP |
| `auth_enumeration_signal_total` | Theo dõi hành vi đoán danh tính |
| `auth_session_assurance_denied_total` | Đánh giá step-up và chặn quyền không đủ |

**Không gắn email, user ID, raw IP, OTP, recovery code hay digest làm nhãn metric**. Nếu cần liên kết sự kiện điều tra, sử dụng audit nội bộ có phân quyền, pseudonym/ID phù hợp, retention rõ và không log secrets.

Các dấu hiệu đáng cảnh báo:

- Số đăng nhập bằng passkey giảm mạnh trong khi fallback password tăng đột ngột.
- Nhiều người dùng cùng gặp thông báo “thiết bị MFA không khả dụng” sau một deploy.
- Số lần tạo lại MFA/đổi email tăng sau khi fallback password thành công.
- Một nhóm nguồn lặp lại cùng chiến dịch đăng nhập fallback cho nhiều account.
- Full session được cấp mà audit không có bước MFA/passkey/recovery tương ứng.
- KDF saturation do botnet dù account limit theo từng người vẫn chưa bị vượt.

## 21. Những sai lầm phổ biến

| Sai lầm | Vì sao nguy hiểm | Cách xử lý |
| --- | --- | --- |
| Passkey thất bại thì chỉ hỏi password rồi cấp quyền như cũ | Tạo đường yếu phá tính chống phishing của passkey | Password fallback phải theo policy, thường kèm MFA/step-up |
| “Không có MFA” là flag do client gửi | Đối phương tự đặt flag rồi bypass | Server dùng trạng thái factor và recovery policy |
| Dùng câu hỏi bảo mật làm “yếu tố thứ hai” | Vẫn là bí mật kiến thức, dễ bị tra cứu | Dùng authenticator độc lập thích hợp |
| OTP email được coi tương đương passkey ở mọi hoàn cảnh | Có thể thiếu phishing resistance và độc lập yếu tố | Đánh giá assurance theo phương thức thực |
| Recovery code MFA dùng thay cả password | Nâng quyền của một bí mật dự phòng | Ràng buộc purpose, pre-auth và policy |
| Recovery code dùng đi dùng lại | Replay và chiếm tài khoản | Atomic consume |
| Một flow pre-auth được dùng để gọi API thường | Password-only vô tình trở thành đăng nhập hoàn chỉnh | Session giới hạn quyền, TTL, rotate session sau MFA |
| Tin `amr`/`acr` từ client | Giả mạo mức bảo đảm | Server sinh claims từ verified evidence |
| Ứng dụng web có MFA nhưng mobile endpoint không có | Bypass qua client khác | Chung chính sách backend |
| Provider MFA lỗi thì cho qua password-only | Outage biến thành lỗ hổng | Fail closed, phương thức dự phòng đã đăng ký |
| Tài khoản passkey-only được tự tạo password fallback | Mở rộng bề mặt chiếm quyền ngoài ý muốn | Thêm credential qua step-up có kiểm soát |
| Password fallback lưu bằng SHA-256 một vòng | Offline guessing rẻ sau lộ DB | Argon2id/scrypt/bcrypt/PBKDF2 + salt và cost |
| Tăng Argon2id mà không giới hạn concurrent | Bot có thể DoS CPU/RAM | Admission rate limit + KDF pool |
| Hard-lock nạn nhân vì 5 lần sai | Tạo denial-of-service | Điều tiết/step-up và recovery an toàn |
| Reset password tự xóa MFA | Luồng reset một yếu tố phá hai yếu tố | Tách các quyền recovery và review step-up |
| Không kiểm tra credential_version trước cấp phiên | Dùng phiên đã bị vô hiệu hóa | CAS/version check và revocation |
| Chỉ kiểm thử UI nút fallback | API vẫn có thể bị gọi trực tiếp | Kiểm thử backend state machine |
| Không ghi audit khi thay authenticator | Khó phát hiện chiếm tài khoản | Security events/notifications có kiểm soát |

## 22. Bài tập tình huống

Một ứng dụng có ba nhóm tài khoản:

- **Nhóm A:** passkey có user verification theo policy và thêm password + TOTP đã đăng ký.
- **Nhóm B:** password + TOTP, đã in sẵn các recovery codes một lần.
- **Nhóm C:** chỉ đăng ký passkey, **không** có password verifier trong DB.

Đội sản phẩm muốn giảm số yêu cầu hỗ trợ khi mất thiết bị bằng cách thêm các hành vi sau:

- **Đề xuất 1:** Khi passkey không khả dụng, hiển thị password fallback; nhập password đúng là cấp full session.
- **Đề xuất 2:** Khi mất TOTP, chỉ cần password đúng và tick “Không còn thiết bị” là bỏ MFA.
- **Đề xuất 3:** Đối với nhóm B, yêu cầu password + recovery code còn hiệu lực; sau đó đưa vào một phiên hạn chế quyền để đăng ký lại MFA.
- **Đề xuất 4:** Khi người nhóm C nhấn “Đăng nhập bằng mật khẩu”, tạo một mật khẩu mặc định rồi gửi qua email.
- **Đề xuất 5:** Khi provider MFA lỗi, tạm cho tất cả tài khoản login password-only.

### Câu hỏi 1. Đề xuất nào phù hợp nhất với phòng vệ theo lớp?

**Gợi ý:** **Đề xuất 3** là hướng phù hợp để đánh giá: password vẫn được xác minh, recovery code có mục đích rõ và dùng một lần, phiên chỉ có quyền đăng ký lại MFA. Vẫn phải có rate limit, transaction, audit và chính sách cụ thể.

### Câu hỏi 2. Vì sao đề xuất 1 làm yếu nhóm A?

**Gợi ý:** Nhóm A có passkey và TOTP, nhưng đường fallback password-only cho phép đối phương dùng mật khẩu đã lộ để có toàn quyền. Mức bảo đảm không thể dựa vào phương thức mạnh nhất nếu vẫn còn một đường yếu hơn.

### Câu hỏi 3. Vì sao đề xuất 2 không an toàn?

**Gợi ý:** Checkbox là **lời khai từ client**, không phải bằng chứng sở hữu. Kẻ tấn công biết password sẽ tự báo mất MFA để bypass. Cần recovery code, authenticator dự phòng hoặc account recovery độc lập.

### Câu hỏi 4. Có nên cung cấp password mặc định cho nhóm C?

**Gợi ý:** Không. Nhóm C chưa chọn tạo mật khẩu cục bộ; thêm một đường xác thực yếu ngoài ý muốn làm tăng nguy cơ takeover. Nếu muốn cho phép thiết lập password, cần bước xác thực đủ mạnh và password KDF chuẩn.

### Câu hỏi 5. Vì sao đề xuất 5 là nguy hiểm ngay cả khi outage chỉ kéo dài vài phút?

**Gợi ý:** Kẻ tấn công có thể đợi hoặc chủ động gây suy giảm nhà cung cấp MFA; đường password-only trong thời gian ngắn vẫn đủ để chiếm tài khoản. Dùng phương thức dự phòng **đã đăng ký** hoặc fail closed theo chính sách.

### Câu hỏi 6. Nếu nhóm A dùng password + TOTP, có luôn được truy cập mọi chức năng dành cho passkey không?

**Gợi ý:** Không nhất thiết. Password + TOTP có thể không chống phishing như passkey đúng WebAuthn; những tác vụ đòi mức bảo đảm/phishing resistance cao vẫn cần step-up phù hợp.

### Câu hỏi 7. Vì sao password verifier của nhóm A vẫn cần Argon2id/scrypt/bcrypt/PBKDF2 mạnh?

**Gợi ý:** Vì password fallback còn tồn tại và có thể bị nhắm đến. Nếu DB hash bị lộ, kẻ tấn công thử mật khẩu offline; yếu tố MFA giúp giảm tác động nhưng không thay nhiệm vụ bảo vệ hash.

### Câu hỏi 8. Người nhóm B đổi MFA đồng thời với việc submit recovery code trên thiết bị khác. Cần chống gì?

**Gợi ý:** Race condition, dùng mã đã thu hồi và cấp session dựa trên authenticator version cũ. Cần atomic consume, version check và nhất quán transaction.

## 23. Câu hỏi tự kiểm tra

**1. Fallback về mật khẩu có nghĩa bỏ MFA không?**  
Không. Nó chỉ đổi đường xác thực. Yêu cầu về số loại yếu tố và mức bảo đảm do policy server xác định, không do nút UI.

**2. Tài khoản dùng passkey có cần tạo một mật khẩu dự phòng mặc định không?**  
Không. Chỉ đăng ký credential mới qua luồng được phép và xác thực đủ mạnh; tài khoản passkey-only có thể hoàn toàn không có mật khẩu cục bộ.

**3. Nếu người dùng biết mật khẩu nhưng mất TOTP, có được cấp full session ngay không?**  
Không nếu chính sách yêu cầu MFA. Họ phải dùng recovery code/authenticator dự phòng hoặc quy trình account recovery phù hợp.

**4. Mật khẩu + câu hỏi bảo mật có phải MFA mạnh không?**  
Không. Cả hai thường đều là bí mật kiến thức, không phải bằng chứng hai loại yếu tố độc lập.

**5. Một lần passkey login bất kỳ có chắc chắn đáp ứng MFA không?**  
Không mặc nhiên. Phải verify đúng giao thức và kiểm tra user verification/authenticator properties theo chính sách.

**6. Vì sao password fallback vẫn cần password KDF mạnh dù MFA đã bật?**  
Vì hash có thể bị lộ và đoán offline. MFA không làm password hash nhanh một vòng trở nên an toàn.

**7. Mã recovery đã dùng có thể được chấp nhận lại nếu client timeout không?**  
Không được tự cho phép replay. Cần thiết kế flow state/idempotency an toàn và giữ atomic consume.

**8. Nếu provider MFA lỗi, có thể tạm tắt yêu cầu MFA không?**  
Không nên tự fail open. Dùng phương thức dự phòng được phê duyệt hoặc chế độ sự cố có kiểm soát, không tự cấp full session.

**9. Vì sao phải phân biệt pre-auth session và full session?**  
Để password đúng nhưng chưa có MFA không thể truy cập API hay đổi credential trước khi hoàn tất các điều kiện xác thực.

**10. Rate limit trên `/login` có chống được brute force offline không?**  
Không. Đối phương có DB hash có thể thử ứng viên trên máy riêng; cần Argon2id/scrypt/bcrypt/PBKDF2, salt riêng, work factor phù hợp và chính sách mật khẩu tốt.

## Ghi nhớ cốt lõi

**Fallback về mật khẩu phải được thiết kế như một phương thức xác thực được quản lý chặt, không phải nút “bỏ qua MFA”.** Nếu passkey không khả dụng, password có thể là một yếu tố trong đường thay thế **được chính sách server cho phép**, thường phải đi cùng MFA/step-up phù hợp. Nếu MFA bị mất, dùng recovery code hoặc account recovery có bằng chứng riêng, không coi lời khai từ client là điều kiện giảm bảo mật. Bảo vệ đường password bằng **Argon2id/scrypt/bcrypt/PBKDF2 với salt và work factor**, rate limit theo tài khoản/nguồn, giới hạn KDF đồng thời, state machine pre-auth, atomic consume và session version. Đừng để endpoint legacy, outage, password reset hoặc recovery trở thành đường chiếm tài khoản yếu hơn phương thức đăng nhập chính.

## Tài liệu tham khảo

- [OWASP Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html) — lựa chọn MFA, factor replacement, recovery codes và nguy cơ bypass.
- [OWASP Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html) — tái xác thực, đăng nhập, throttling, MFA và user enumeration.
- [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html) — Argon2id/scrypt/bcrypt/PBKDF2, salt, work factor, pepper và nâng cấp hash.
- [OWASP Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html) — password reset token, một lần dùng và chống lạm dụng recovery.
- [OWASP Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html) — bảo vệ pre-auth/full session, session fixation và revocation.
- [NIST SP 800-63B — Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html) — mức bảo đảm, authenticator và account recovery.
- [W3C Web Authentication (WebAuthn)](https://www.w3.org/TR/webauthn-3/) — mô hình xác minh public-key credentials, origin/RP ID và user verification.
- [RFC 9106 — Argon2 Memory-Hard Function](https://www.rfc-editor.org/rfc/rfc9106) — cơ sở của password KDF memory-hard Argon2id.
