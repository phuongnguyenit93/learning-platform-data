# Authentication data

## 1. Dữ liệu xác thực là gì và vì sao phải kiểm kê riêng?

Một nền tảng học trực tuyến cho phép học viên đăng nhập bằng mật khẩu, ứng dụng xác thực đa yếu tố (MFA), hoặc tài khoản của nhà cung cấp định danh. Để hoạt động, hệ thống có thể xử lý email đăng nhập, bản băm mật khẩu, định danh passkey, mã xác minh một lần, session cookie, refresh token, bản ghi đăng nhập thất bại và thông tin phục hồi tài khoản.

Các dữ liệu này không giống nhau về độ nhạy cảm, mục đích và vòng đời. **Lộ một địa chỉ email** có thể gây xâm phạm quyền riêng tư và tạo cơ sở cho phishing; **lộ mật khẩu hoặc bearer token còn hiệu lực** có thể trực tiếp dẫn đến chiếm quyền; **sửa sai thuộc tính trạng thái MFA hoặc khóa công khai đã đăng ký** có thể làm hỏng quyết định xác thực ngay cả khi không có bí mật nào bị đọc.

**Authentication data (dữ liệu xác thực)** là dữ liệu được thu thập, tạo ra hoặc xử lý nhằm **kiểm tra lời khẳng định về danh tính hoặc tính hợp lệ của một phiên/chủ thể truy cập**. Nhóm này bao gồm:

- **Bí mật hoặc yếu tố xác thực:** mật khẩu được người dùng nhập, khóa bí mật được thiết bị/dịch vụ dùng trong giao thức, giá trị OTP đang hiệu lực.
- **Bộ xác minh và tham chiếu:** bản băm mật khẩu đúng chuẩn, khóa công khai của passkey, định danh credential, thông tin đăng ký MFA.
- **Chứng cứ và token phiên:** session ID, access token, refresh token, thông tin ràng buộc thiết bị hoặc phiên.
- **Metadata an ninh:** thời điểm xác thực, phương thức, kết quả, trạng thái khóa, sự kiện đặt lại yếu tố xác thực, các tín hiệu chống lạm dụng cần thiết.
- **Dữ liệu khôi phục:** mã khôi phục một lần, yêu cầu reset, yếu tố hoặc quy trình chứng minh quyền kiểm soát tài khoản.

Trong module `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION`, kiểm kê và phân loại nhóm dữ liệu này giúp quyết định **trường nào được phép thu, trường nào cần lưu dưới dạng bộ xác minh thay vì bí mật gốc, ai có thể sử dụng, dữ liệu nào không được vào log, giữ bao lâu và xử lý thế nào ở cache, bản sao, backup và môi trường kiểm thử**.

### Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt dữ liệu **định danh**, **xác thực**, **phân quyền** và **nhật ký an ninh** dù chúng thường xuất hiện cùng một luồng.
2. Phân loại mật khẩu, password hash, token, session, MFA, passkey và dữ liệu liên kết định danh theo mức độ bí mật và tác động nếu bị sửa.
3. Xây dựng inventory và data flow cho dữ liệu xác thực với owner, mục đích, nhãn, nguồn/đích và retention.
4. Áp dụng minimization để không thu bí mật, yếu tố sinh trắc, lịch sử thiết bị hoặc thông tin cá nhân dư thừa.
5. Thiết kế xử lý an toàn cho đăng ký, đăng nhập, reset, chuyển đổi MFA, phiên, liên kết SSO và kết thúc tài khoản.
6. Xác định biện pháp bảo vệ cho logging, telemetry, event, backup, data warehouse và test.
7. Đánh giá rủi ro chiếm quyền, sửa trạng thái xác thực, token replay và việc xóa/thu hồi chưa hoàn tất.

## 2. Phân biệt identity, authentication và authorization

Ba khái niệm thường bị trộn lẫn:

| Khái niệm | Câu hỏi | Dữ liệu minh họa |
| --- | --- | --- |
| **Identity — định danh** | Chủ thể đang được tham chiếu là ai trong hệ thống? | `learner_id`, tên hiển thị, tài khoản liên kết |
| **Authentication — xác thực** | Có đủ chứng cứ chủ thể hiện tại kiểm soát danh tính/credential đã đăng ký không? | Bộ xác minh mật khẩu, passkey challenge, session/token hợp lệ |
| **Authorization — phân quyền** | Chủ thể đã xác thực được phép làm gì với tài nguyên nào trong ngữ cảnh hiện tại? | Role, scope, policy, quyền theo khóa học/tenant |

Một email có thể được dùng làm **định danh đăng nhập**, nhưng chỉ biết email chưa chứng minh người gọi sở hữu tài khoản. Một access token hợp lệ có thể cung cấp ngữ cảnh đã xác thực, nhưng **không tự cho phép đọc mọi tài nguyên**. Backend vẫn cần kiểm tra quyền cho từng thao tác, ví dụ học viên chỉ được xem hồ sơ và tiến độ được phép.

### 2.1. Bốn lớp dữ liệu trong một lần đăng nhập

```mermaid
flowchart LR
    USER["Người dùng / authenticator"]
    AUTH["Authentication service"]
    VER[("Credential verifier store")]
    SESSION[("Session / token state")]
    APP["Business API / policy"]
    AUDIT[("Security audit đã lọc")]
    USER -->|"username + bằng chứng xác thực"| AUTH
    AUTH -->|"đọc verifier / credential metadata"| VER
    AUTH -->|"tạo hoặc gia hạn phiên"| SESSION
    SESSION -->|"ngữ cảnh phiên đáng tin"| APP
    AUTH -->|"kết quả, phương thức, request ID"| AUDIT
    APP -->|"kiểm tra quyền riêng"| APP
```

Sơ đồ là khái niệm; không nhất thiết mọi hệ thống dùng một kho credential riêng. Quan trọng là các đường dữ liệu được **giới hạn theo mục đích**: Business API không cần nhận mật khẩu gốc; service phân tích sản phẩm không cần token phiên; hệ thống audit không nên lưu nội dung yếu tố xác thực.

### 2.2. Credential, authenticator và verifier

- **Authenticator:** phương tiện hoặc thành phần dùng để chứng minh quyền kiểm soát, ví dụ thiết bị chứa khóa riêng cho passkey, ứng dụng sinh mã TOTP hoặc một mật khẩu mà người dùng biết.
- **Credential:** dữ liệu ràng buộc một authenticator với tài khoản, hoặc chứng cứ có thể được kiểm tra theo giao thức. Nghĩa cụ thể phụ thuộc cơ chế.
- **Verifier:** dịch vụ hoặc dữ liệu cần thiết để kiểm tra chứng cứ, như password hash, khóa công khai đăng ký hoặc thông tin xác minh yếu tố.

Không phải mọi credential đều là bí mật có thể sử dụng như bearer token. Khóa công khai passkey có thể được lưu để xác minh chữ ký, trong khi khóa riêng được thiết kế để nằm ở authenticator. Mức bảo vệ giữa **tính bí mật của giá trị** và **tính toàn vẹn của liên kết credential–tài khoản** phải được đánh giá riêng.

## 3. Taxonomy dữ liệu xác thực

Một inventory thực tế nên chia nhóm nhỏ thay vì gán toàn bộ thành `auth_data`.

| Nhóm | Ví dụ | Vai trò | Rủi ro chính |
| --- | --- | --- | --- |
| **User-entered secret** | Mật khẩu đang nhập, mã khôi phục được trình ra | Chứng minh quyền kiểm soát | Lộ giá trị cho phép thử hoặc chiếm quyền |
| **Stored verifier** | Salted password hash; metadata thuật toán và work factor | Xác minh lần đăng nhập sau | Offline guessing nếu kho verifier bị lộ; sửa verifier gây chiếm quyền |
| **One-time challenge** | OTP, liên kết reset, nonce/challenge | Chứng minh trong một luồng ngắn hạn | Replay, dùng lại, đoán mã, lộ qua URL/log |
| **MFA credential** | TOTP secret được bảo vệ, trạng thái đăng ký MFA, bộ xác minh recovery code | Bổ sung yếu tố xác thực/phục hồi | Vượt MFA hoặc làm mất khả năng phục hồi |
| **Public-key credential** | Public key, credential ID, trạng thái đăng ký passkey | Kiểm tra chữ ký của authenticator | Gán khóa sai cho tài khoản, xóa/sửa trái phép |
| **Session data** | Session ID, cookie phiên, trạng thái đăng nhập, thời điểm hết hạn | Duy trì phiên đã xác thực | Hijacking, fixation, reuse, không thu hồi đúng |
| **Token data** | OAuth access token, refresh token, API token | Mang quyền truy cập theo giao thức | Bearer token bị đánh cắp và replay |
| **Federated identity metadata** | Issuer, subject, audience, thời điểm xác thực, claims cần thiết | Liên kết đăng nhập từ IdP/SSO | Tin nhầm issuer/subject, nhận claims thừa, token bị xử lý sai |
| **Authentication events** | Đăng nhập thành công/thất bại, đổi MFA, khóa tài khoản | Điều tra và phát hiện lạm dụng | Lộ lịch sử truy cập, sai audit, lưu quá lâu |
| **Risk signals** | IP, thiết bị, nhịp yêu cầu, dấu hiệu bất thường | Chống tấn công, đánh giá rủi ro | Theo dõi quá mức, sai suy luận, dữ liệu nhạy cảm lan rộng |

**Lưu ý phân loại:** đây là danh mục kỹ thuật, không phải quy định pháp lý hay nhãn bảo mật cố định. Ví dụ IP và identifier thiết bị có thể là dữ liệu cá nhân trong bối cảnh nhất định; token còn hạn cần được bảo vệ như bí mật truy cập; một khóa công khai có thể không bí mật nhưng cần bảo vệ mạnh khỏi sửa đổi.

## 4. Phân loại mức độ bảo vệ theo Confidentiality và Integrity

### 4.1. Không gắn một nhãn duy nhất cho tất cả

Một taxonomy minh họa có thể gồm:

- `PUBLIC`: dữ liệu công khai theo quyết định được phép công bố.
- `INTERNAL`: dữ liệu vận hành chỉ dành cho phạm vi nội bộ đã xác định.
- `CONFIDENTIAL`: dữ liệu cá nhân hoặc nghiệp vụ cần quyền truy cập giới hạn.
- `RESTRICTED`: bí mật truy cập và dữ liệu có hậu quả nghiêm trọng nếu lộ hoặc bị sửa.

Nhãn cuối cùng do chính sách tổ chức quyết định. Bảng sau nhấn mạnh rằng **confidentiality impact** và **integrity impact** có thể khác nhau.

| Dữ liệu | Yêu cầu bí mật | Yêu cầu toàn vẹn | Giải thích |
| --- | --- | --- | --- |
| Mật khẩu gốc trong lúc xử lý | Rất cao | Cao | Lộ có thể cho phép chiếm quyền; phải hạn chế vòng đời |
| Bản băm mật khẩu có salt | Cao | Rất cao | Lộ hỗ trợ đoán offline; bị sửa có thể thay đổi cách đăng nhập |
| Refresh token còn hiệu lực | Rất cao | Rất cao | Có thể tạo access token mới nếu không có kiểm soát khác |
| Session cookie/ID còn hiệu lực | Rất cao | Cao | Có thể bị dùng để chiếm phiên |
| TOTP secret | Rất cao | Rất cao | Lộ làm suy yếu yếu tố bổ sung; sửa làm mất/chiếm khả năng xác thực |
| Recovery code chưa sử dụng | Rất cao | Rất cao | Có thể vượt phương thức MFA/phục hồi thông thường |
| Public key passkey | Không nhất thiết bí mật | Rất cao | Đăng ký hoặc gán sai khóa cho tài khoản làm hỏng xác thực |
| Credential ID | Phụ thuộc khả năng liên kết | Cao | Cần đúng liên kết giữa tài khoản, credential và relying party |
| Audit đổi MFA | Hạn chế theo dữ liệu cá nhân | Rất cao | Sửa/xóa dấu vết cản trở phát hiện chiếm quyền |
| Trạng thái tài khoản bị khóa | Trung bình hoặc cao tùy ngữ cảnh | Rất cao | Bị sửa có thể tạo truy cập trái phép hoặc từ chối truy cập |

Không nên tự động công khai public key/credential ID chỉ vì bản thân khóa công khai không phải bí mật. Metadata có thể liên kết người dùng, thiết bị và các hoạt động. Ngược lại, việc mã hóa một dữ liệu không làm mất nghĩa vụ gắn nhãn và quản lý retention.

### 4.2. Metadata điều khiển xác thực cũng nhạy cảm

Các thuộc tính như `mfa_enabled`, `credential_revoked_at`, `password_reset_required`, `session_version`, `failed_attempt_count` và `trusted_device_state` có thể quyết định ai được đăng nhập. Nếu chúng bị chỉnh trái phép, hệ thống có thể cho phép bỏ qua bước xác minh hoặc khóa nhầm tài khoản.

Vì vậy phải kiểm soát quyền **ghi** và nguồn cập nhật, không chỉ che dữ liệu khi hiển thị. Sự kiện bật/tắt MFA, thêm credential và reset tài khoản thường cần audit có bằng chứng, cảnh báo thích hợp và xác minh lại danh tính theo rủi ro.

## 5. Dữ liệu xác thực nào thực sự cần thu?

Mỗi phương thức xác thực nên có **hợp đồng dữ liệu theo mục đích**, tránh “cứ thu tất cả các yếu tố để sau này dùng”.

### 5.1. Bảng mục đích–dữ liệu

| Mục đích | Dữ liệu cần xem xét | Dữ liệu không nên mặc định yêu cầu | Khi nào thu? |
| --- | --- | --- | --- |
| Đăng nhập bằng mật khẩu | Định danh đăng nhập, mật khẩu do người dùng cung cấp để xác minh | Ngày sinh, địa chỉ nhà, nghề nghiệp | Tại bước đăng nhập |
| Tạo tài khoản có mật khẩu | Thông tin tài khoản, mật khẩu để tạo verifier | Giấy tờ tùy thân nếu không có yêu cầu riêng | Khi chọn phương thức này |
| Đăng nhập bằng passkey | Credential ID, public key đã đăng ký, challenge và kết quả xác minh | Mật khẩu riêng của ứng dụng, ảnh sinh trắc của người dùng | Khi đăng ký và dùng passkey |
| MFA bằng TOTP | Thông tin đăng ký yếu tố, secret được bảo vệ, mã ngắn hạn để xác minh | Nội dung lưu trữ cá nhân trên thiết bị | Khi người dùng kích hoạt MFA |
| Email magic link | Địa chỉ email, token/tham chiếu hết hạn, trạng thái sử dụng | Mật khẩu nếu phương thức không yêu cầu | Khi người dùng yêu cầu liên kết |
| SSO/OIDC | Issuer, subject, claims cần thiết, kết quả kiểm tra token | Toàn bộ profile/contacts từ IdP | Khi đăng nhập liên kết |
| Phát hiện brute-force | Lượt thất bại, tốc độ, metadata kỹ thuật có giới hạn | Toàn bộ nội dung request, lịch sử vị trí chính xác vô thời hạn | Khi phát sinh sự kiện an ninh |
| Phục hồi tài khoản | Chứng cứ phục hồi phù hợp với rủi ro | Hỏi thêm bí mật tĩnh không cần thiết hoặc ảnh giấy tờ mặc định | Khi bắt đầu quy trình phục hồi |

Một hệ thống có thể cần nhiều hơn một yếu tố vì rủi ro hoặc nghĩa vụ thật sự; **tối thiểu hóa không có nghĩa bỏ MFA hoặc loại bỏ tín hiệu an ninh thiết yếu**. Nhưng nếu sản phẩm dùng SSO và không có đăng nhập mật khẩu nội bộ, không nên thu mật khẩu riêng chỉ vì thư viện có sẵn trường password.

### 5.2. Progressive enrollment

Người học có thể tạo tài khoản bằng email hoặc phương thức phù hợp, rồi đăng ký passkey/MFA tại bước rõ ràng; hệ thống không nhất thiết yêu cầu số điện thoại, ảnh giấy tờ và câu hỏi bảo mật ngay khi đăng ký.

Khi thêm yếu tố mới, cần giải thích lợi ích, xác minh lại tài khoản nếu cần và cung cấp đường phục hồi an toàn. Đừng làm “thu ít” thành “không thể lấy lại tài khoản” khi mất thiết bị. **Khả năng phục hồi và khả năng chống chiếm quyền** là các yêu cầu cần cân bằng theo mô hình rủi ro.

### 5.3. Không dùng thông tin cá nhân ít biến động làm bí mật mặc định

Ngày sinh, địa chỉ nhà, tên cha mẹ hoặc trường dữ liệu dễ tra cứu có thể không phải chứng cứ đủ mạnh cho việc xác thực. Thu thêm câu hỏi bảo mật tĩnh có thể làm tăng dữ liệu cá nhân nhưng vẫn không tăng bảo vệ tương xứng.

Nếu hệ thống hiện hữu còn dùng cơ chế như vậy, cần đánh giá chuyển sang phương thức phục hồi an toàn hơn theo chính sách; không tự thêm một danh sách thông tin cá nhân “chỉ biết chủ tài khoản” khi độ bí mật không được bảo đảm.

## 6. Vòng đời của một password

### 6.1. Mật khẩu gốc không phải dữ liệu cần lưu để “sử dụng sau”

Đường xử lý khái niệm:

```mermaid
flowchart LR
    CLIENT["Giao diện nhập password"]
    TLS["Kênh bảo vệ truyền tải"]
    VERIFY["Auth service / password verifier"]
    STORE[("Password hash + salt/params")]
    RESULT["Quyết định xác thực"]
    CLIENT -->|"password ngắn hạn"| TLS
    TLS --> VERIFY
    VERIFY -->|"đọc verifier"| STORE
    VERIFY --> RESULT
```

Ứng dụng cần nhận giá trị gốc đủ lâu để kiểm tra mật khẩu, nhưng **không cần lưu giá trị gốc, gửi sang analytics, xuất ra log, email hay trả lại client**. Password reset nên thiết lập verifier mới thông qua luồng xác minh, không gửi lại mật khẩu cũ cho người dùng.

### 6.2. Hash cho mật khẩu khác hash dữ liệu thông thường

Không lưu plaintext, mã hóa có thể giải mã để lấy lại mật khẩu, hoặc hash nhanh không có cơ chế chống đoán phù hợp. Nên dùng cơ chế **password hashing thích hợp** theo hướng dẫn bảo mật hiện hành, như Argon2id hoặc phương án được tổ chức chấp thuận, với salt riêng, cấu hình chi phí thích hợp và cơ chế nâng cấp khi cần.

Các điểm cần nhớ:

- **Salt** không cần bí mật; nó giúp làm khác verifier giữa các mật khẩu giống nhau và hỗ trợ chống tấn công bảng tính sẵn.
- **Work factor/cost** cần theo năng lực hệ thống, hướng dẫn bảo mật và rủi ro; không dùng một con số bất biến cho mọi hệ thống.
- **Pepper**, nếu áp dụng, phải được quản lý như bí mật độc lập trong cơ chế quản lý khóa/phần bí mật; không để ngay trong cùng cơ sở dữ liệu mật khẩu.
- **So sánh verifier** nên do thư viện có bảo đảm xử lý phù hợp thực hiện; tránh tự xây dựng thuật toán hash hoặc so sánh bí mật thủ công.
- **Credential store** cần quyền đọc/ghi tối thiểu, log truy cập có kiểm soát và kế hoạch thay đổi thuật toán khi cần.

Trong ứng dụng Spring Boot sử dụng Spring Security, ví dụ minh họa về cách dùng giao diện `PasswordEncoder`:

```java
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.security.crypto.factory.PasswordEncoderFactories;

public final class PasswordExample {
    private final PasswordEncoder encoder =
            PasswordEncoderFactories.createDelegatingPasswordEncoder();

    public String createStoredVerifier(String rawPassword) {
        // Chỉ dùng trong quy trình đăng ký/đổi mật khẩu đã xác thực.
        // Không ghi rawPassword hoặc giá trị verifier vào log.
        return encoder.encode(rawPassword);
    }

    public boolean verify(String rawPassword, String storedVerifier) {
        return encoder.matches(rawPassword, storedVerifier);
    }
}
```

Đây là **minh họa API**, không phải cấu hình triển khai đầy đủ. Cần kiểm tra encoder mặc định thực tế của phiên bản thư viện, cấu hình thuật toán/cost được tổ chức phê duyệt, xác thực người gọi, kiểm soát brute-force, xử lý lỗi thống nhất và việc nâng cấp verifier. Không mặc định rằng dùng một factory là hoàn tất an ninh mật khẩu.

### 6.3. Retention của verifier

Verifier có thể cần tồn tại khi tài khoản dùng đăng nhập mật khẩu. Khi người dùng đổi phương thức, reset hoặc đóng tài khoản, xác định có còn mục đích và nghĩa vụ giữ verifier cũ không; không tích lũy lịch sử hash mật khẩu vô hạn “để phòng điều tra”.

Nếu chính sách cần ngăn dùng lại mật khẩu, phải đánh giá phương pháp và vòng đời của dữ liệu đối chiếu riêng, không lưu mật khẩu gốc. Đối với tài khoản bị khóa hoặc bị nghi chiếm quyền, retention và bằng chứng điều tra có thể có ngoại lệ được quản trị, nhưng không tự chuyển thành lý do giữ mọi credential mãi mãi.

## 7. MFA và dữ liệu phục hồi

### 7.1. TOTP: bí mật dài hạn khác với mã ngắn hạn

TOTP thường dựa trên bí mật được chia sẻ giữa ứng dụng xác thực và verifier. Giá trị secret đó có khả năng giúp sinh mã xác thực nên cần **bảo vệ mạnh khi lưu**, hạn chế hệ thống/nhân sự có thể truy cập, không gửi qua analytics hoặc log.

Mã TOTP người dùng nhập có giá trị trong cửa sổ thời gian ngắn, không phải dữ liệu cần lưu lâu dài. Hệ thống cần kiểm tra giới hạn thử, thời gian chấp nhận và các biện pháp chống sử dụng lại khi giao thức và rủi ro yêu cầu; không hiển thị secret sau khi hoàn tất đăng ký chỉ để tiện cho người dùng.

### 7.2. Recovery code và backup factor

Recovery code có thể dùng để khôi phục quyền truy cập khi người dùng mất authenticator. Vì nó có thể mở đường vượt bước xác thực thường ngày, phải được xem như bí mật cao:

- Sinh bằng nguồn ngẫu nhiên an toàn, giới hạn số lượng và mục đích.
- Hiển thị/cung cấp qua luồng được bảo vệ; không tự gửi trong log hoặc email thông thường.
- Lưu bộ xác minh phù hợp thay vì plaintext nếu phương thức cho phép.
- Một code chỉ được sử dụng theo quy tắc một lần; đánh dấu đã dùng bằng thao tác nguyên tử.
- Có quy trình thu hồi và phát lại bộ mã khi người dùng chứng minh quyền kiểm soát tài khoản.

Không lưu recovery code trong hệ thống báo cáo hoặc data warehouse. Nếu cần audit, log sự kiện “recovery code used”, tài khoản, thời điểm và kết quả theo chính sách, **không log giá trị code**.

### 7.3. SMS/email OTP và rủi ro riêng

Mã gửi qua SMS hoặc email có thể phù hợp với một số trường hợp và hạn chế thực tế, nhưng mức chống phishing, chiếm kênh, chuyển SIM hoặc email bị xâm nhập khác với phương thức ràng buộc mật mã và nguồn xác thực khác. Không nên trình bày tất cả MFA như có độ mạnh ngang nhau.

Quyết định dùng số điện thoại cũng là quyết định thu thập dữ liệu cá nhân: có cần cho phương thức đã chọn không, có phương thức thay thế phù hợp không, và số điện thoại có bị gửi cho bên nhận ngoài mục đích không?

### 7.4. Thay đổi yếu tố xác thực là thao tác nhạy cảm

Thêm passkey mới, tắt MFA, thay email khôi phục hoặc cấp lại recovery code có thể quyết định quyền kiểm soát tài khoản. Cần kiểm tra:

1. Chủ thể hiện tại đã xác thực ở mức phù hợp với thao tác nhạy cảm chưa?
2. Có cần xác minh lại bằng yếu tố độc lập hoặc cơ chế phục hồi không?
3. Credential mới được gắn đúng tài khoản và relying party không?
4. Có gửi thông báo bảo mật qua kênh thích hợp không?
5. Có ghi audit và theo dõi hành vi bất thường, không lộ bí mật không?

Không cho một request với `mfaEnabled=false` tự sửa trạng thái MFA mà không qua policy và xác minh backend.

## 8. Passkey/WebAuthn và dữ liệu sinh trắc

Passkey dựa trên cơ chế khóa công khai và giao thức xác thực phù hợp. Trong một luồng WebAuthn, relying party thường lưu **public key và metadata cần thiết**; authenticator giữ khóa riêng và thực hiện thao tác có thể yêu cầu người dùng mở khóa thiết bị.

**Một hiểu nhầm quan trọng:** đăng nhập bằng passkey có thể sử dụng vân tay/khuôn mặt hoặc PIN tại thiết bị, nhưng ứng dụng web thường **không cần nhận và lưu ảnh vân tay hoặc mẫu khuôn mặt** để xác minh chữ ký WebAuthn. Việc xác minh người dùng tại authenticator và dữ liệu mà relying party nhận là hai lớp khác nhau.

### 8.1. Inventory tối thiểu cho credential kiểu public key

| Thuộc tính | Mục đích | Lưu ý |
| --- | --- | --- |
| `user_id` | Liên kết credential với tài khoản | Kiểm soát owner và truy cập |
| `credential_id` | Tìm credential đã đăng ký | Có khả năng liên kết, không mặc nhiên công khai |
| `public_key` | Xác minh assertion/chữ ký | Cần integrity rất cao |
| `created_at` và trạng thái | Quản lý thêm/thu hồi credential | Chỉ thu metadata thực sự dùng |
| `sign_count` hoặc metadata giao thức nếu có | Đánh giá một số tín hiệu theo đặc tả và thiết bị | Không giả định mọi authenticator đều tăng counter như nhau |
| `transports`/`aaguid` nếu cần | Hỗ trợ thao tác hoặc policy cụ thể | Đánh giá tính cần thiết và khả năng liên kết |
| `last_used_at` nếu dùng | Quản lý credential và phát hiện bất thường | Có retention và mục đích rõ ràng |

Không cần lưu mọi thông tin về thiết bị, cảm biến hoặc khả năng định danh người dùng chỉ vì giao thức có thể cung cấp metadata. Tôn trọng giới hạn quyền riêng tư và khả năng ràng buộc của các loại authenticator.

### 8.2. Flow và kiểm tra quan trọng

```mermaid
sequenceDiagram
    participant U as Người dùng
    participant B as Browser / Authenticator
    participant RP as Relying Party
    participant DB as Credential store
    U->>RP: Yêu cầu xác thực
    RP-->>B: Challenge và tùy chọn giao thức
    B->>B: Authenticator xác minh người dùng nếu cần
    B-->>RP: Assertion chứa chữ ký và thông tin xác minh
    RP->>DB: Lấy public key đã đăng ký
    DB-->>RP: Verifier và metadata
    RP->>RP: Kiểm tra challenge, origin, RP ID, chữ ký, policy
    RP-->>U: Kết quả và phiên theo chính sách
```

Thực tế phải dùng thư viện triển khai WebAuthn đáng tin cậy và tuân thủ đặc tả giao thức, thay vì tự viết một phép so sánh chữ ký đơn giản. **Credential ID hoặc public key bị thay trái phép** có thể phá vỡ liên kết tài khoản ngay cả khi không lộ khóa riêng.

## 9. Session, access token và refresh token

### 9.1. Phân biệt ba nhóm

- **Session ID/cookie phiên:** định danh hoặc chứng cứ để server tra phiên; nếu là bearer credential, người giữ có thể được nhận diện như phiên đó.
- **Access token:** chứng cứ truy cập tài nguyên theo scope/audience/thời hạn và điều kiện hệ thống xác minh.
- **Refresh token:** cho phép yêu cầu access token mới theo giao thức; thường có vòng đời và tác động rủi ro khác access token.

Một token JWT có cấu trúc đọc được không đồng nghĩa dữ liệu trong nó đã được mã hóa. **JWT có chữ ký thông thường vẫn có payload có thể đọc**; không đưa mật khẩu, OTP, số giấy tờ hay thông tin cá nhân không cần thiết vào claims. Nếu có yêu cầu bảo mật nội dung, phải thiết kế cơ chế phù hợp riêng.

### 9.2. Quy tắc tối thiểu hóa claims

| Claim/metadata | Khi nào cần | Không nên suy diễn |
| --- | --- | --- |
| `sub` | Định danh chủ thể theo issuer | Không dùng làm quyền truy cập toàn cục mặc định |
| `iss` | Xác minh nơi phát hành | Không tin token từ issuer bất kỳ |
| `aud` | Xác định đối tượng nhận dự kiến | Không dùng token của dịch vụ A tại dịch vụ B |
| `exp`, `iat`, `nbf` nếu áp dụng | Quản lý tính hợp lệ theo thời gian | Không bỏ kiểm tra đồng hồ/cửa sổ hợp lệ |
| `scope` hoặc claim quyền cần thiết | Hạn chế thao tác được yêu cầu | Không thay backend authorization trên tài nguyên |
| `jti` hoặc ID được thiết kế | Liên kết/revocation/dedup nếu cần | Không thu định danh vô hạn nếu không có mục đích |
| Email, tên, nhóm, role | Chỉ khi consumer thực sự cần và được phép | Không nhồi toàn bộ hồ sơ cá nhân |

Mỗi consumer cần xác minh token theo **thuật toán được cấu hình tin cậy, chữ ký/khóa, issuer, audience, thời gian và điều kiện giao thức**, không chỉ decode JSON. Tránh cơ chế tự chọn thuật toán theo header chưa được kiểm soát.

### 9.3. Bảo vệ token trong client và server

Trên ứng dụng web, cân nhắc cookie có các thuộc tính `Secure`, `HttpOnly` và `SameSite` thích hợp nếu dùng cookie; đánh giá nguy cơ CSRF và cách phòng vệ phù hợp với kiến trúc. Không coi `HttpOnly` là biện pháp chống mọi hình thức XSS hoặc cho phép bỏ qua kiểm soát nội dung.

Ở backend:

- Giới hạn audience, scope và hạn sử dụng theo mục đích.
- Quản lý token/secret khi lưu, cân nhắc chỉ lưu bộ xác minh/định danh tham chiếu nếu phù hợp.
- Refresh token rotation và cơ chế phát hiện reuse có thể được áp dụng theo thiết kế được phê duyệt; kiểm tra cả trường hợp race/thiết bị nhiều phiên.
- Khi logout, đổi mật khẩu, thu hồi credential hoặc phát hiện chiếm quyền, xác định cách vô hiệu phiên và token liên quan. Không giả định mọi access token tự biến mất ngay khi database đổi trạng thái.
- Token không được xuất vào URL, log, analytics, error report, tệp test hoặc thông báo hỗ trợ khi không có lý do đặc biệt được kiểm soát.

### 9.4. API key và khóa dịch vụ

API key, client secret và credential của workload cũng là dữ liệu xác thực hoặc bí mật truy cập. Không nên đặt trực tiếp trong mã nguồn hoặc file cấu hình được chia sẻ. Dùng cơ chế quản lý bí mật, phạm vi quyền tối thiểu, rotation/revocation và audit phù hợp.

Nếu API key phải được người dùng nhìn thấy một lần khi tạo, có thể lưu verifier thay vì giá trị gốc nếu giao thức và kiến trúc cho phép. Cần thiết kế cách người dùng nhận diện khóa (ví dụ prefix không đủ để dùng như secret) và thu hồi khóa; không lưu bản đầy đủ trong hệ thống hỗ trợ chỉ để nhân viên đọc lại.

## 10. SSO và dữ liệu liên kết từ Identity Provider

Federated login có thể giúp ứng dụng không phải xử lý mật khẩu của một nhà cung cấp khác. Đổi lại, ứng dụng nhận thông tin định danh và assertion/token từ Identity Provider (IdP).

### 10.1. Không thu toàn bộ claims chỉ vì IdP cung cấp

Ví dụ nền tảng học tập chỉ cần biết một người dùng được liên kết với tài khoản nào. Có thể cần `issuer` và `subject`, cùng một số thuộc tính cần cho hiển thị hoặc quy trình liên hệ. Các claims như ngày sinh, địa chỉ, tổ chức, số điện thoại hoặc nhóm rộng không mặc nhiên cần lưu.

Sự khác biệt quan trọng:

- **Token nhận để xác minh:** được xử lý đủ để kiểm tra giao thức.
- **Claims cần cho chức năng:** được trích và sử dụng theo purpose contract.
- **Claims không cần:** không lưu, không đưa vào session dài hạn, không ghi log.

### 10.2. Liên kết tài khoản phải đúng danh tính

Không nên liên kết hai tài khoản chỉ vì email trùng mà chưa đánh giá trạng thái email được xác minh, issuer và điều kiện tin cậy. Trong các giao thức như OIDC, **`iss` kết hợp `sub`** là thành phần định danh đáng chú ý trong phạm vi nhà cung cấp; cần dùng thư viện chính thức để xác minh token và các tham số chống tấn công luồng đăng nhập như `state`/`nonce` khi áp dụng.

Khi người dùng ngừng dùng SSO hoặc tách liên kết, xác định dữ liệu federation nào cần thu hồi/xóa, phiên nào còn hoạt động và liệu ứng dụng có còn đường xác thực/phục hồi an toàn không.

## 11. Data flow và inventory cho Authentication data

### 11.1. Mô hình vòng đời

```mermaid
flowchart TD
    A["Đăng ký tài khoản / phương thức xác thực"]
    B["Xác minh và tạo verifier/credential metadata"]
    C[("Kho dữ liệu xác thực")]
    D["Đăng nhập hoặc xác thực lại"]
    E["Tạo session / token có giới hạn"]
    F["Business API kiểm tra authorization"]
    G[("Security audit có lọc dữ liệu")]
    H["Đổi, thu hồi, recovery, logout"]
    I["Retention / xóa / xử lý backup"]
    A --> B --> C
    C --> D --> E --> F
    D --> G
    H --> C
    H --> E
    G --> I
    C --> I
    E --> I
```

Đường lưu, truyền và quyết định sẽ khác nhau giữa mật khẩu, MFA, passkey và IdP. Không nên gộp tất cả trường vào một đối tượng `User` được serialize sang từng service.

### 11.2. Danh mục tài sản cần rà soát

| Asset | Dữ liệu liên quan | Owner minh họa | Kiểm tra quan trọng |
| --- | --- | --- | --- |
| Credential store | Password verifier, public key, MFA metadata | Identity team | Quyền ghi, mã hóa/bảo vệ bí mật, backup |
| Session store | Session ID hoặc tham chiếu, thời hạn, trạng thái | Identity platform | TTL, revocation, khả năng bị chiếm phiên |
| Token issuer | Khóa ký, cấu hình issuer/audience, token metadata | Security/identity | Quản lý khóa, rotation, quyền phát hành |
| Notification provider | Địa chỉ nhận, nội dung xác minh cần thiết | Identity integration owner | Giới hạn payload và thời hạn |
| Security log | Kết quả, request ID, event type, trạng thái | Security operations | Không chứa secret/token, bảo vệ integrity |
| Analytics | Số lần đăng nhập, xu hướng lỗi tổng hợp | Analytics owner | Tránh mang dữ liệu xác thực cấp người dùng không cần thiết |
| Helpdesk | Ticket phục hồi và trạng thái xác minh | Support owner | Nhân viên không xem mật khẩu/OTP, chống social engineering |
| Backup / snapshot | Bản sao credential store và metadata | Infrastructure owner | Mã hóa, quyền restore, trạng thái thu hồi sau phục hồi |
| Dev/test | Credential giả lập, tài khoản test | Engineering | Không dùng secret sản xuất, không copy verifier thật tùy tiện |

Một hệ thống có thể có nhà cung cấp xác thực bên ngoài, thay vì các tài sản tự quản lý. Khi đó phải kiểm kê data flow và trách nhiệm với nhà cung cấp, không mặc định rằng “đã outsource nên không còn dữ liệu xác thực”.

### 11.3. Mẫu catalog cho từng trường

```yaml
authentication_data_catalog:
  owner: identity-team
  items:
    - field: password_verifier
      category: stored_authentication_verifier
      purpose: verify_password_login
      classification: RESTRICTED
      allowed_recipients: [authentication_service]
      raw_secret_logged: false
      retention_policy: credential_lifecycle
      review_trigger: [authentication_method_changed, account_closed]

    - field: passkey_public_key
      category: public_key_credential
      purpose: verify_webauthn_assertion
      classification: AUTH_INTEGRITY_CRITICAL
      allowed_recipients: [webauthn_verifier]
      retention_policy: registered_credential_lifecycle
      review_trigger: [credential_revoked, account_closed]

    - field: session_reference
      category: session
      purpose: maintain_authenticated_session
      classification: RESTRICTED
      allowed_recipients: [session_service]
      retention_policy: session_expiration_and_revocation
      raw_secret_logged: false
```

Các nhãn và policy ở đây là **ví dụ**. `AUTH_INTEGRITY_CRITICAL` minh họa tag về tác động integrity, không phải level tự có trong taxonomy mọi tổ chức. Metadata catalog nên lưu **tên trường, owner, đường luồng và quy tắc**, không chứa giá trị mật khẩu, token hay secret thực tế.

## 12. Minimization trong logs, metrics và anti-abuse

### 12.1. Đừng “log mọi thứ cho tiện debug”

Một lỗi thường gặp:

```java
// Không làm: request có thể chứa mật khẩu, mã MFA, bearer token.
log.info("login request: {}", loginRequest);
```

Thay bằng một sự kiện an ninh có trường được cho phép:

```java
log.info(
    "authentication_attempt requestId={} method={} outcome={} reasonCode={}",
    requestId,
    method,
    outcome,
    safeReasonCode
);
```

Những định danh và thời điểm vẫn có thể cho phép truy vết hoạt động cá nhân; cần hạn chế quyền và retention. Nếu lưu `user_id` cho phát hiện tấn công, xác định mục đích, phạm vi và người xem thay vì mặc định công bố cho mọi nhóm phân tích.

Không ghi vào log hoặc analytics:

- Mật khẩu gốc, OTP, recovery code, TOTP seed.
- Session cookie, refresh token, bearer access token còn hiệu lực.
- Toàn bộ header `Authorization`, URL chứa reset token, body đăng nhập.
- Private key, signing secret, client secret.
- Trạng thái hoặc nội dung định danh nhạy cảm không phục vụ điều tra đã xác định.

**Đừng chỉ lọc trong code nghiệp vụ.** Reverse proxy, APM, tracing, exception handler, request logging middleware, API gateway và công cụ hỗ trợ khách hàng cũng cần được kiểm tra.

### 12.2. Tín hiệu rủi ro cần được cân đối

Thống kê đăng nhập thất bại, tốc độ thử, thuộc tính địa chỉ mạng hoặc thiết bị có thể cần cho chống brute-force, credential stuffing và phát hiện chiếm quyền. Nhưng dữ liệu đó cũng có thể tạo lịch sử giám sát:

| Mục đích | Thuộc tính có thể cần | Câu hỏi minimization |
| --- | --- | --- |
| Giới hạn thử đăng nhập | Số lần thất bại, khóa định danh phù hợp, cửa sổ thời gian | Cần lưu mọi request chi tiết hay chỉ bộ đếm có TTL? |
| Phát hiện truy cập bất thường | Dấu hiệu thay đổi thiết bị/mạng và ngữ cảnh truy cập | Có cần fingerprint dài hạn hoặc GPS chính xác không? |
| Điều tra chiếm quyền | Event ID, tài khoản, hành động, thời điểm, kết quả | Cần giữ nguyên payload hay chỉ audit có cấu trúc? |
| Báo cáo sức khỏe hệ thống auth | Số đăng nhập thành công/thất bại theo giờ | Có thể phát số liệu tổng hợp thay vì user-level event không? |

Không nên thu mọi thông số thiết bị “để phòng khi có gian lận”. Nếu hệ thống cần tín hiệu an ninh cụ thể, cần định nghĩa rủi ro, phương thức kiểm tra tính hiệu quả, thời hạn và giới hạn truy cập. Các quy định về dữ liệu cá nhân và truyền dữ liệu cũng phải được xem xét khi áp dụng.

## 13. Retention, revocation và xóa Authentication data

### 13.1. Không có một thời hạn cho mọi loại

| Loại | Sự kiện vòng đời quan trọng | Hành động cần đánh giá |
| --- | --- | --- |
| Password verifier | Đổi mật khẩu, bỏ phương thức, đóng tài khoản | Thay, vô hiệu hoặc xóa theo chính sách; không giữ plaintext |
| OTP/reset token | Dùng xong, hết hạn, reset bị hủy | Hết hiệu lực, không được dùng lại, xóa bản tạm |
| TOTP seed | Hủy MFA, thay authenticator | Thu hồi/loại bí mật cũ, rà soát bản sao |
| Recovery code | Đã dùng, thu hồi, phát lại bộ mã | Vô hiệu từng mã/bộ mã theo quy tắc |
| Passkey credential metadata | Xóa passkey hoặc đóng tài khoản | Không chấp nhận assertion với credential đã thu hồi |
| Session | Logout, expiry, đổi mật khẩu hoặc sự kiện nguy cơ | Vô hiệu phiên liên quan theo policy |
| Access/refresh token | Hết hạn, logout, rotation, reuse/compromise | Giới hạn sử dụng và thu hồi theo kiến trúc |
| Security audit | Hết mục đích điều tra/retention | Xóa hoặc giảm định danh theo chính sách, xét ngoại lệ hợp lệ |
| Risk signal | Hết cửa sổ phát hiện/đối soát | Xóa bộ đếm/dữ liệu chi tiết quá hạn |

Các quy tắc cụ thể phụ thuộc cơ chế xác thực, kiến trúc, yêu cầu an ninh và nghĩa vụ. Không nên đưa ra số ngày cố định hoặc hứa “mọi token bị xóa ngay” khi token tự chứa có thể còn hợp lệ cho đến khi hết hạn hoặc cơ chế thu hồi có hiệu lực.

### 13.2. Logout, revoke và delete khác nhau

- **Logout:** kết thúc phiên người dùng đang dùng theo thiết kế.
- **Revoke:** khiến credential/token/phiên không còn được chấp nhận theo cơ chế xác minh.
- **Delete:** xử lý dữ liệu lưu trữ trong hệ thống theo chính sách.

Xóa một hàng database không bảo đảm mọi bản sao của bearer token đang còn được hệ thống khác chấp nhận; đổi mật khẩu cũng không mặc định làm hết hiệu lực mọi token nếu chưa có cơ chế như session version, revocation list hoặc thời hạn phù hợp.

Khi một tài khoản bị nghi chiếm quyền, quy trình có thể cần vô hiệu nhiều phiên, làm mới credential, thu hồi refresh token và kiểm tra thay đổi yếu tố MFA. Những thao tác đó cần audit nhưng không đưa bí mật vào log.

### 13.3. Backup và trạng thái thu hồi sau restore

Đây là rủi ro dễ bỏ sót: backup cũ chứa verifier hoặc trạng thái credential **trước khi bị thu hồi**. Nếu khôi phục snapshot mà không đối chiếu các thay đổi sau đó, hệ thống có thể chấp nhận credential đã bị hủy hoặc tái xuất hiện tài khoản đã đóng.

Cần thiết kế:

1. Xác định tuổi và nguồn tin cậy của bản backup.
2. Kiểm tra integrity của backup và các bất biến dữ liệu sau restore.
3. Đối chiếu/áp lại các sự kiện thu hồi, đổi mật khẩu, vô hiệu MFA, khóa tài khoản và yêu cầu xóa phát sinh sau snapshot.
4. Giới hạn truy cập hệ thống restore trước khi đưa vào hoạt động công khai.
5. Theo dõi bản sao lưu hết hạn, tệp export, cache và test environment có chứa credential hoặc verifier cũ.

Không coi “backup có mã hóa” là đủ; cần kiểm soát **việc khôi phục một trạng thái an ninh đã lỗi thời**.

### 13.4. Yêu cầu xóa tài khoản và bằng chứng an ninh

Khi có yêu cầu xóa hợp lệ, cần xác định dữ liệu xác thực đang nằm ở kho nào, token nào cần thu hồi, liên kết IdP nào cần xử lý, credential public key nào cần bỏ và liệu security log nào còn căn cứ giữ theo chính sách/nghĩa vụ.

Mỗi nhóm có thể có cách xử lý khác nhau. Không xóa tùy tiện bằng chứng bắt buộc hoặc tuyên bố hoàn tất khi backup/đối tác còn trạng thái chưa được giải quyết. Ngược lại, không dùng lý do “giữ log an ninh” để giữ toàn bộ bí mật xác thực hoặc mọi lịch sử tài khoản vô thời hạn.

## 14. Dữ liệu xác thực trong phát triển và kiểm thử

### 14.1. Không sử dụng credential thật như fixture

Không đưa mật khẩu, token, seed MFA, private key hoặc bản sao production chứa verifier thật vào repository, notebook, test report hoặc file chia sẻ. Bản test nên sử dụng:

- Tài khoản và secret **dùng riêng cho test**, không truy cập môi trường thật.
- Token giả lập hoặc token phát bởi hệ thống test, audience/scope tách biệt.
- Cặp khóa public/private chỉ dành cho kiểm thử, quản lý vòng đời thích hợp.
- Dữ liệu tài khoản tổng hợp, không chứa ID, email hoặc thiết bị thật nếu không cần.
- Ca lỗi mô phỏng reset, expiry, revoke và replay mà không sử dụng thông tin thật của người dùng.

Nếu đã phát hiện credential thật trong source hoặc log, cần thực hiện quy trình ứng phó tương ứng: **thu hồi/rotation và điều tra phạm vi**, không chỉ xóa dòng khỏi commit mới. Lịch sử repository và bản sao downstream có thể vẫn lưu bí mật.

### 14.2. Ma trận ca kiểm thử quan trọng

| Kịch bản | Kết quả mong đợi |
| --- | --- |
| Mật khẩu đúng/sai | Chỉ quyết định xác thực, không log giá trị gốc |
| Thử nhiều lần thất bại | Cơ chế giới hạn/giám sát theo chính sách không bị vượt |
| OTP hết hạn hoặc đã sử dụng | Bị từ chối; không tái dùng |
| Recovery code dùng hai lần | Lần sau không còn hiệu lực |
| TOTP seed bị thay/hủy | Bộ xác minh cũ không còn được chấp nhận |
| Passkey bị thu hồi | Assertion từ credential cũ bị từ chối |
| Token sai `iss`/`aud`/chữ ký/`exp` | Không được dùng để truy cập |
| Logout / revoke refresh token | Cơ chế làm mới và phiên tuân thủ chính sách vô hiệu |
| Restore snapshot cũ | Không khôi phục quyền đã thu hồi ngoài chính sách |
| Truy cập log/analytics | Không chứa password, OTP, token hoặc seed |
| API cập nhật MFA thiếu xác minh | Không cho phép thay đổi |
| Consumer nhận event cấp tài khoản lặp | Không tạo credential hoặc trạng thái trùng sai |

Kiểm thử bảo mật cần sử dụng môi trường và dữ liệu được ủy quyền. Không chạy hoạt động thử đoán mật khẩu vào tài khoản người dùng thật ngoài phạm vi được phép.

## 15. Tình huống thực hành: nền tảng học có password, MFA và SSO

### 15.1. Bối cảnh

Ứng dụng hiện có:

- `learners`: `learner_id`, `email`, `display_name`.
- `password_credentials`: verifier, thuật toán/metadata và trạng thái.
- `mfa_credentials`: loại MFA, thông tin đăng ký, bộ xác minh/secret được bảo vệ.
- `sessions`: tham chiếu phiên, trạng thái, hạn và metadata kỹ thuật cần thiết.
- `auth_events`: đăng nhập, reset, đổi MFA, vô hiệu tài khoản.
- Đăng nhập SSO qua một Identity Provider đã được tổ chức phê duyệt.
- Kho báo cáo số lượt đăng nhập để theo dõi tính ổn định hệ thống.

Nhóm sản phẩm đề xuất sao chép toàn bộ đối tượng tài khoản, danh sách credential và IP lịch sử vào data warehouse “để tiện phân tích”. Nhóm hỗ trợ muốn đọc lại mật khẩu hoặc mã MFA khi học viên bị khóa tài khoản.

### 15.2. Phân loại và quyết định tối thiểu hóa

| Đề xuất | Đánh giá | Phương án phù hợp hơn |
| --- | --- | --- |
| Cho helpdesk xem mật khẩu cũ | Không cần và không nên có khả năng lấy plaintext | Quy trình reset/khôi phục có xác minh, không tiết lộ secret |
| Gửi verifier và TOTP seed sang warehouse | Vượt mục đích báo cáo ổn định hệ thống | Chỉ tổng hợp số đăng nhập, lỗi và loại phương thức nếu cần |
| Lưu IP chính xác của mọi phiên mãi mãi | Chưa có mục đích và retention cụ thể | Xác định tín hiệu chống lạm dụng cần thiết, cửa sổ và quyền |
| Lưu private key passkey trên backend | Trái với mô hình xác thực dự kiến | Lưu public key/metadata cần thiết tại relying party |
| Lưu toàn bộ claims IdP | Không chứng minh mọi claim đều cần | Chỉ giữ issuer, subject và thuộc tính nghiệp vụ thật sự cần |
| Log header `Authorization` để debug | Tạo nguy cơ lộ bearer token | Log event ID, request ID, outcome và mã lỗi an toàn |
| Dùng mật khẩu production trong test | Tạo đường lộ credential | Test identity và credential riêng, data synthetic |
| Giữ token đã revoke trong backup không có kế hoạch restore | Có nguy cơ tái mở quyền | Hạn backup, đối chiếu trạng thái thu hồi sau restore |

### 15.3. Thiết kế các luồng tách biệt

```mermaid
flowchart LR
    USER["Người học"]
    AUTH["Identity service"]
    CRED[("Credential store")]
    SESS[("Session store")]
    AUDIT[("Auth audit")]
    METRIC["Bộ tổng hợp metrics"]
    BI["Dashboard"]
    IDP["IdP được tin cậy"]
    USER -->|"mật khẩu/passkey proof/MFA theo phương thức"| AUTH
    IDP -->|"token/claims cần xác minh"| AUTH
    AUTH <-->|"verifier/metadata, không gửi password gốc"| CRED
    AUTH -->|"phiên có giới hạn"| SESS
    AUTH -->|"event type, outcome, request ID"| AUDIT
    AUDIT -->|"thống kê đã giảm định danh"| METRIC
    METRIC -->|"số đếm theo giờ/phương thức"| BI
```

Điểm cần kiểm chứng khi triển khai: không có token/secret trong log; ACL trên credential store cho phép ít workload nhất; trạng thái credential được bảo vệ integrity; dashboard chỉ nhận dữ liệu phù hợp; luồng xóa và revoke cập nhật cả session, backup và hệ thống downstream.

### 15.4. Hai sự cố mô phỏng

**Sự cố A — token xuất hiện trong error log.** Một exception handler ghi nguyên header HTTP. Khi một request lỗi, access token được đưa sang nền tảng APM của bên thứ ba.

Biện pháp xử lý: nhận diện luồng log và đối tượng ảnh hưởng, giới hạn truy cập log, thu hồi token nếu cần và còn hiệu lực, cấu hình lọc header nhạy cảm trước nơi nhận, đánh giá retention/xóa ở log provider và cập nhật test chống tái diễn. Không kết luận đã khắc phục chỉ vì sửa code ghi log; các bản log đã phát sinh phải được xem xét.

**Sự cố B — passkey cũ hoạt động trở lại sau restore.** Người học đã thu hồi một passkey nhưng snapshot cũ được phục hồi sau sự cố database. Hệ thống bỏ qua các sự kiện thu hồi sau thời điểm snapshot.

Biện pháp xử lý: chặn xác thực từ trạng thái chưa đối soát, áp lại các thay đổi/biện pháp thu hồi đáng tin cậy, xác minh credential còn hiệu lực, rà soát phiên đã tạo và thêm bài test restore. Đây là vấn đề **integrity của trạng thái xác thực**, không chỉ bảo mật backup.

### 15.5. Kế hoạch triển khai gợi ý

1. Kiểm kê mọi phương thức xác thực và tài sản liên quan, kể cả SSO provider, cache, log, backup, email/SMS provider.
2. Gắn mục đích và owner cho từng trường; phân loại confidentiality và integrity.
3. Kiểm tra input/output schema từng flow; bỏ bí mật khỏi payload không cần thiết.
4. Cấu hình credential verification và session/token theo các thư viện/giao thức được tổ chức phê duyệt.
5. Thiết lập kiểm soát đổi MFA, cấp/revoke credential, recovery và audit.
6. Chọn các chỉ số an ninh cần cho giám sát; giới hạn độ hạt và retention.
7. Kiểm thử lại các ca replay, token expiry, account takeover và restore.
8. Lập quy trình đáp ứng yêu cầu xóa, tài khoản đóng và credential lộ.

## 16. Các lỗi thiết kế thường gặp

| Hiểu nhầm | Hậu quả | Cách hiểu đúng |
| --- | --- | --- |
| “Password hash không phải bí mật nên công khai được.” | Có thể bị đoán offline, còn dữ liệu liên kết tài khoản | Bảo vệ verifier và dùng thuật toán hashing phù hợp |
| “Hash SHA-256 đơn thuần đủ lưu password.” | Hash nhanh không được thiết kế để chống đoán mật khẩu | Dùng password hashing chuyên dụng có salt và cost |
| “Mật khẩu mã hóa có thể giải mã để gửi cho user là tiện nhất.” | Ứng dụng nắm plaintext có thể bị lộ | Dùng verifier một chiều và reset qua quy trình |
| “MFA nào cũng chống phishing như nhau.” | Một số kênh có thể bị chiếm, mã bị lừa nhập | Đánh giá độ mạnh theo giao thức và bối cảnh |
| “Passkey có vân tay nên server phải lưu mẫu vân tay.” | Thu dữ liệu sinh trắc dư thừa và tăng rủi ro | Relying party thường chỉ cần public-key credential và bằng chứng giao thức |
| “Public key không bí mật nên ai cũng được sửa.” | Credential liên kết sai có thể mở quyền trái phép | Bảo vệ integrity và quyền ghi credential store |
| “JWT đã ký là payload được mã hóa.” | Claims có thể bị đọc từ token | Không đưa dữ liệu nhạy cảm không cần vào claims |
| “Decode được JWT nghĩa là xác thực thành công.” | Có thể chấp nhận token giả/sai audience | Phải xác minh chữ ký và điều kiện giao thức |
| “Logout tự thu hồi mọi access token.” | Một số token có thể còn hợp lệ đến hạn | Thiết kế revocation/session semantics rõ |
| “Đổi mật khẩu không liên quan tới phiên hiện có.” | Phiên bị chiếm có thể tiếp tục hoạt động | Đánh giá vô hiệu phiên/token theo policy |
| “Để tiện debug cứ log toàn bộ login request.” | Rò rỉ password, OTP, token, secret | Log metadata an toàn, lọc ở mọi tầng |
| “Lưu fingerprint thiết bị vô thời hạn giúp an toàn.” | Theo dõi quá mức và tăng dữ liệu cá nhân | Chỉ thu tín hiệu có căn cứ, giữ theo thời hạn |
| “Khôi phục DB cũ là đủ lấy lại auth.” | Credential đã thu hồi có thể hoạt động trở lại | Đối chiếu sự kiện thay đổi/revoke sau snapshot |
| “Dùng token thật trong test giúp đáng tin hơn.” | Tạo đường truy cập từ test vào production | Tách hoàn toàn dữ liệu xác thực và môi trường |

## 17. Bài tập tự thực hành

Một doanh nghiệp triển khai cổng học nội bộ cho nhân viên và đối tác. Nhân viên đăng nhập qua SSO; đối tác dùng email và mật khẩu, có TOTP tùy lựa chọn chính sách. Khi đăng nhập thành công hệ thống cấp phiên trình duyệt và access token cho một số API. Dịch vụ hỗ trợ muốn có báo cáo lỗi đăng nhập theo ngày và nhóm người dùng.

**Yêu cầu:**

1. Liệt kê tối thiểu 12 loại dữ liệu liên quan tới xác thực và tách chúng thành secret, verifier, credential metadata, session/token, identity claim và audit.
2. Nêu đối tượng nào thực sự cần lưu password verifier và vì sao nhân viên dùng SSO không nhất thiết cần password nội bộ.
3. Đánh giá tác động confidentiality và integrity riêng cho: TOTP seed, refresh token, public key passkey, `mfa_enabled` và sự kiện reset.
4. Vẽ data flow từ browser/IdP đến auth service, credential store, session store, API và audit.
5. Xác định dữ liệu tối thiểu cho dashboard lỗi đăng nhập, tránh copy token, verifier và email từng người.
6. Xây dựng chính sách ngắn gọn cho việc bật/tắt MFA, đổi phương thức phục hồi và khóa phiên sau sự cố.
7. Thiết kế ca test cho token sai audience, OTP dùng lại, replay sự kiện, revoke credential và restore snapshot cũ.
8. Cho biết sẽ xử lý như thế nào nếu phát hiện token production xuất hiện trong log APM và môi trường test.
9. Đề xuất các retention trigger khác nhau cho reset token, session, security audit và credential đã bị thu hồi.
10. Nêu các dữ liệu **không nên thu** dù hệ thống kỹ thuật có khả năng lấy được.

**Gợi ý đối chiếu:** dữ liệu để **quyết định đăng nhập** khác dữ liệu cần cho **báo cáo hoạt động auth**. Dashboard thường cần số đếm, phương thức và trạng thái theo kỳ; không cần token, seed hoặc verifier. Public key không phải bí mật tương tự private key nhưng phải được bảo vệ integrity. Khi một phương thức bị hủy, cần xem xét cả session/token, cache, backup và trạng thái downstream, không chỉ xóa một hàng credential.

### Checklist kiểm kê và bảo vệ Authentication data

- [ ] Đã phân biệt identity, authentication, authorization và security audit.
- [ ] Đã kiểm kê mọi phương thức đăng nhập, MFA, recovery, SSO, API key và workload credential.
- [ ] Mỗi trường có owner, mục đích, nguồn, đích, mức nhạy cảm và thời hạn phù hợp.
- [ ] Mật khẩu gốc, OTP, recovery code, private key và token không được log hoặc đưa vào analytics.
- [ ] Password verifier dùng cơ chế chuyên dụng, không lưu plaintext hoặc hash nhanh không phù hợp.
- [ ] Public key và trạng thái credential có bảo vệ integrity và quyền ghi tối thiểu.
- [ ] OTP/reset token có expiry, chống replay và quy tắc dùng lại phù hợp.
- [ ] MFA enrollment/disable/recovery có xác minh và audit cho thao tác nhạy cảm.
- [ ] Token/session giới hạn audience, scope, expiry và có cơ chế revoke theo kiến trúc.
- [ ] API kiểm tra authorization riêng, không suy ra quyền chỉ từ đăng nhập thành công.
- [ ] Claims từ IdP được kiểm tra và chỉ giữ những trường cần cho chức năng.
- [ ] Risk signals được thu và lưu có mục đích, không theo dõi quá mức.
- [ ] Log, APM, gateway, queue, backup và file export đã được rà soát đường rò bí mật.
- [ ] Test/dev dùng credential riêng, không sao chép verifier/secret sản xuất tùy tiện.
- [ ] Có quy trình ứng phó lộ credential, rotation, thu hồi phiên và kiểm tra backup/restore.
- [ ] Đã kiểm tra xóa tài khoản, hết retention và ngoại lệ lưu giữ có thẩm quyền.

## 18. Ghi nhớ

**Authentication data không phải một nhóm đồng nhất.** Mật khẩu, verifier, public key, MFA secret, bearer token, session, dữ liệu federation và audit khác nhau về cách sử dụng, nhu cầu bí mật, rủi ro bị sửa và thời hạn tồn tại. Một thiết kế an toàn phải bảo vệ **bí mật cần giữ**, **tính toàn vẹn của credential và trạng thái xác thực**, đồng thời tránh thu thập hoặc chia sẻ dữ liệu không liên quan.

Trong `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION`, hãy đi theo chuỗi: **kiểm kê credential và luồng xác thực → phân loại theo confidentiality/integrity → xác định mục đích và dữ liệu tối thiểu → giảm secret phải lưu/nhận → giới hạn chia sẻ và log → quản lý session/revocation → retention, xóa và kiểm tra backup/test**. Nếu một trường không cần cho quyết định xác thực, vận hành an ninh hoặc nghĩa vụ cụ thể, hãy đánh giá loại bỏ hoặc xử lý ít chi tiết hơn.

**Tài liệu tham khảo định hướng:** NIST SP 800-63 về định danh và xác thực số; OWASP Authentication Cheat Sheet, Password Storage Cheat Sheet, Session Management Cheat Sheet và Logging Cheat Sheet; các đặc tả WebAuthn, OAuth 2.0/OIDC cho phương thức tương ứng; NIST Privacy Framework cho quản trị rủi ro dữ liệu cá nhân. Các ví dụ, nhãn và mã trong bài nhằm phục vụ học tập; khi triển khai phải kiểm tra phiên bản chuẩn, hướng dẫn an ninh và chính sách áp dụng cho hệ thống thực tế.
