# Passwordless transition: Chuyển từ mật khẩu và MFA sang passkey an toàn

## 1. Passwordless transition giải quyết vấn đề gì?

Trong chương **MFA và password**, chủ đề **“Passwordless transition”** mô tả cách một hệ thống đang dùng tên đăng nhập, mật khẩu và có thể cả MFA từng bước chuyển sang **đăng nhập không cần nhập mật khẩu**, điển hình là **passkey dựa trên WebAuthn/FIDO2**.

“Chuyển đổi” ở đây không chỉ là thêm nút “Đăng nhập bằng passkey”. Hệ thống phải thay đổi cách **đăng ký phương thức xác thực, chứng minh quyền sở hữu tài khoản, quản lý thiết bị, xử lý mất thiết bị, thu hồi phiên, chống hạ cấp về đường yếu và dần loại bỏ password verifier** mà không làm người dùng hợp lệ mất quyền truy cập.

Mục tiêu của module **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING** là lưu và xác minh mật khẩu an toàn trước nguy cơ dò đoán ngoại tuyến; phân biệt password hashing với mã hóa thông thường; so sánh **Argon2id, bcrypt, scrypt, PBKDF2**, dùng salt và work factor phù hợp, nâng cấp hash và bảo vệ luồng đăng nhập. Passkey có thể giảm sự phụ thuộc vào mật khẩu, nhưng **trong thời gian chuyển đổi, toàn bộ phần mật khẩu còn hoạt động vẫn phải được bảo vệ bằng những nguyên tắc đó**.

**Sau bài học, bạn có thể:**

1. Phân biệt passwordless, password + MFA, passkey và một lần đăng nhập chỉ dùng magic link/OTP.
2. Giải thích **challenge–response với khóa công khai** và cơ chế ràng buộc với website của WebAuthn.
3. Hiểu khác biệt giữa passkey **đồng bộ hóa** và credential **gắn với một thiết bị**, cũng như giới hạn của lời hứa “không thể bị tấn công”.
4. Thiết kế quá trình **enroll passkey** cho người dùng hiện có và người dùng mới.
5. Giữ cả hai luồng password/passkey trong một giai đoạn chuyển tiếp mà không tạo đường **downgrade**.
6. Đảm bảo các hành động như đăng ký thêm passkey, xóa passkey và đổi phương thức recovery có xác minh bổ sung.
7. Lập kế hoạch account recovery khi mất thiết bị, passkey hoặc quyền truy cập tài khoản đồng bộ.
8. Xây dựng chính sách session, thu hồi quyền, triển khai canary và đo lường hiệu quả theo giai đoạn.

## 2. Định nghĩa: không nhập mật khẩu chưa chắc đã có bảo mật mạnh

Một số mô hình đăng nhập có thể được gọi là “passwordless” trong ngôn ngữ sản phẩm, nhưng tính chất bảo mật khác nhau.

| Mô hình | Người dùng làm gì? | Bí mật/chứng cứ phía hệ thống | Điều cần cảnh giác |
|---|---|---|---|
| **Password only** | Nhập mật khẩu | Server giữ password hash + salt/cost | Phishing, credential stuffing, offline guessing nếu DB bị lộ |
| **Password + OTP/TOTP/SMS MFA** | Mật khẩu rồi nhập mã bổ sung | Password hash và secret/luồng MFA | OTP có thể bị phishing hoặc bị chiếm qua SIM swap |
| **Push MFA** | Xác nhận thông báo trên thiết bị | Password/identity state và MFA device binding | MFA fatigue, chấp thuận nhầm hoặc luồng hỗ trợ yếu |
| **Passkey / WebAuthn** | Chọn tài khoản/thiết bị rồi xác nhận bằng PIN, sinh trắc hoặc thao tác phù hợp | Server giữ **khóa công khai + credential metadata**, không giữ private key | Recovery, sync account, thiết bị bị chiếm, enrollment sai và fallback yếu |
| **Magic link qua email** | Nhấp liên kết trong hộp thư | Bearer token ngẫu nhiên một lần, TTL và trạng thái | Nếu email bị chiếm thì đường đăng nhập cũng bị chiếm |
| **SMS/email OTP làm đăng nhập chính** | Nhập mã nhận được | Token/code tạm thời | Phụ thuộc kênh liên lạc, phishing, SIM swap, đoán mã và rate limiting |
| **SSO/federated login** | Chuyển đến IdP để đăng nhập | Ứng dụng tin assertion/token IdP theo giao thức | Mức bảo đảm do IdP và cách recovery của IdP quyết định |

**Quan trọng:** không phải phương pháp nào bỏ ô nhập mật khẩu cũng tự động **phishing-resistant**. Một mã OTP có thể được người dùng đọc và nhập vào website giả. Với WebAuthn, credential được ràng buộc với **RP ID/origin** và ký challenge cho đúng relying party, nên giảm đáng kể khả năng dùng credential tại tên miền giả mạo, nếu được triển khai và kiểm tra đúng.

### 2.1. Passwordless khác MFA như thế nào?

- **Passwordless** diễn đạt trải nghiệm: người dùng không cần nhập mật khẩu trong luồng xác thực.
- **MFA** diễn đạt tính chất xác minh dựa trên nhiều yếu tố độc lập theo chính sách (ví dụ thiết bị/khóa và thao tác xác minh người dùng cục bộ).
- **Phishing-resistant authentication** diễn đạt khả năng chống việc người dùng bị lừa cung cấp bằng chứng xác thực có thể sử dụng lại ở origin của kẻ tấn công.

Một passkey được dùng với **user verification (UV)** như PIN hoặc sinh trắc cục bộ có thể đáp ứng yêu cầu MFA trong những chính sách nhất định; không nên tuyên bố **mọi WebAuthn assertion đều mặc nhiên tương đương MFA**. Cần xét cờ UV, loại authenticator, chính sách assurance và phương thức recovery.

### 2.2. Passkey không phải là mật khẩu được băm trên điện thoại

Passkey thường dựa trên một cặp khóa mật mã bất đối xứng:

- **Khóa riêng:** được quản lý bởi authenticator/thiết bị hoặc hệ sinh thái đồng bộ passkey; không gửi tới backend ứng dụng.
- **Khóa công khai:** được đăng ký tại dịch vụ để xác minh chữ ký.
- **Credential ID:** định danh credential để server tìm khóa công khai tương ứng.
- **Relying Party (RP):** website/dịch vụ sở hữu định danh WebAuthn hợp lệ.

Không dùng chuỗi `SHA256(password)` trên client rồi gọi nó là passkey. Một hash có thể tái sử dụng như token đăng nhập vẫn mang rủi ro “mật khẩu tương đương”.

## 3. WebAuthn authentication hoạt động thế nào?

Khi người dùng đã đăng ký một passkey, một lần xác thực điển hình như sau:

```mermaid
sequenceDiagram
    participant U as Người dùng
    participant B as Trình duyệt/OS
    participant A as Authenticator/passkey
    participant S as Relying Party server
    U->>B: Chọn đăng nhập bằng passkey
    B->>S: Yêu cầu authentication options
    S->>S: Sinh challenge ngẫu nhiên, ngắn hạn
    S-->>B: Challenge + RP ID + UV policy
    B->>A: navigator.credentials.get(options)
    A->>U: Xác minh cục bộ khi được yêu cầu
    U-->>A: Xác nhận bằng PIN/sinh trắc/thao tác phù hợp
    A-->>B: Credential ID + assertion đã ký
    B->>S: Gửi WebAuthn authentication response
    S->>S: Kiểm tra challenge, origin, RP ID, chữ ký, UP/UV, trạng thái
    S-->>B: Phiên mới chỉ khi mọi điều kiện đạt
```

Một lần **đăng nhập** thành công đòi hỏi server dùng **khóa công khai đã lưu** để kiểm tra chữ ký trên dữ liệu WebAuthn phù hợp, bao gồm challenge và những thông tin ràng buộc. Không chỉ kiểm tra rằng browser đã trả về một `credentialId` hợp lệ.

### 3.1. Vai trò của challenge

Server tạo challenge bằng bộ sinh số ngẫu nhiên mật mã (CSPRNG), ràng buộc nó với một ceremony cụ thể và giữ trạng thái đủ để xác minh response. Challenge phải:

1. Có entropy đủ mạnh và **không dự đoán được**.
2. Dành cho đúng mục đích **registration** hoặc **authentication**.
3. Có TTL hữu hạn và chính sách **single-use** phù hợp.
4. Được so khớp với challenge trong `clientDataJSON` đã xác minh.
5. Không bị dùng lại để hoàn tất ceremony khác hoặc cho tài khoản khác.

Nếu chỉ kiểm tra chữ ký mà **không xác minh challenge hiện hành**, hệ thống có thể chấp nhận lại assertion cũ trong một số điều kiện. Đó là lỗi nghiêm trọng.

### 3.2. Relying Party ID và origin

WebAuthn gắn credential với một **RP ID** (thường là tên miền của dịch vụ hoặc miền cha hợp lệ) và kiểm tra origin của ngữ cảnh browser. Server phải xác minh:

- `clientDataJSON.type` đúng loại thao tác.
- `challenge` khớp yêu cầu đã cấp và chưa được dùng.
- `origin` thuộc danh sách origin chính xác được cho phép.
- `rpIdHash` trong authenticator data khớp hash của RP ID mong đợi.
- **User presence (UP)**, **user verification (UV)** nếu policy yêu cầu.
- Chữ ký assertion khớp public key của **đúng credential**.

Không lấy `rpId` hoặc `origin` từ request người dùng rồi tin ngay. Các giá trị kỳ vọng phải xuất phát từ **cấu hình server** và ngữ cảnh tenant/RP được xác nhận. Nếu nhiều domain/tenant cùng được hỗ trợ, cần có danh sách tin cậy và ràng buộc tài khoản rõ ràng.

### 3.3. User presence không giống user verification

- **UP:** bằng chứng authenticator ghi nhận một thao tác có mặt của người dùng; ví dụ tương tác với thiết bị.
- **UV:** authenticator đã thực hiện xác minh người dùng cục bộ theo cơ chế phù hợp, chẳng hạn PIN hoặc sinh trắc.

Một hệ thống muốn yêu cầu trải nghiệm passkey có xác minh mạnh phải cấu hình và **kiểm tra cờ UV trong response**, thay vì chỉ đặt tùy chọn trong JavaScript rồi giả định client đã thực hiện.

Server **không nhận ảnh vân tay hoặc khuôn mặt** trong ceremony WebAuthn thông thường. Sinh trắc dùng để mở khóa/cho phép thao tác cục bộ tại authenticator. Tuy vậy, cần bảo vệ thiết bị, PIN và hệ sinh thái đồng bộ vì chúng ảnh hưởng quyền sử dụng credential.

## 4. Passkey đồng bộ và passkey gắn thiết bị

Không phải mọi passkey đều có cùng cách lưu private key hoặc khôi phục sau mất thiết bị.

| Thuộc tính | Credential gắn với thiết bị (device-bound) | Passkey đồng bộ hóa (synced) |
|---|---|---|
| Vòng đời private key | Thường không được xuất khỏi authenticator/thiết bị đó | Có thể được đồng bộ theo cơ chế bảo vệ của nhà cung cấp |
| Đăng nhập trên thiết bị mới | Cần đăng ký credential mới hoặc dùng phương thức được hỗ trợ | Có thể dùng passkey được khôi phục/đồng bộ |
| Rủi ro khi mất thiết bị | Cần khóa/passkey dự phòng hoặc quy trình recovery | Phụ thuộc khả năng khôi phục và bảo vệ sync account |
| Quản trị doanh nghiệp | Có thể thuận tiện cho một số chính sách hardware-bound | Phải xem chính sách quản lý thiết bị, nhà cung cấp và assurance |
| Khả năng chống phishing | Dựa vào RP/origin binding khi thực hiện WebAuthn | Cũng dựa vào RP/origin binding khi thực hiện WebAuthn |

**Cả hai đều có thể dùng WebAuthn**, nhưng yêu cầu bảo đảm về quản lý khóa và khả năng thiết bị thay thế có thể khác. Không suy rằng mọi passkey đều là khóa không thể sao chép; cũng không suy rằng passkey đồng bộ là “mật khẩu lưu trên cloud”.

Một số authenticator trả về **backup eligibility (BE)** và **backup state (BS)** trong dữ liệu xác thực. Các tín hiệu này có thể hỗ trợ quản lý chính sách, nhưng việc dùng chúng phải dựa trên cách thư viện WebAuthn diễn giải, khả năng tương thích và threat model; không biến một cờ thành bằng chứng tuyệt đối về nguồn gốc thiết bị.

### 4.1. Cross-device authentication

Người dùng có thể xác thực trên máy tính bằng passkey đặt ở thiết bị khác qua cơ chế cross-device do nền tảng hỗ trợ. Đây vẫn là ceremony WebAuthn có challenge và RP binding; nó **không** đơn giản là gửi private key từ điện thoại vào website.

Khi thiết kế UX, cần kiểm thử cả thiết bị cũ/mới, nhiều hệ điều hành, trình duyệt, authenticator hỗ trợ/nếu không hỗ trợ discoverable credentials, cũng như tình huống người dùng không có smartphone.

### 4.2. Thiết bị bị chiếm vẫn là rủi ro

Phishing resistance **không ngăn mọi hình thức chiếm quyền**. Mã độc trên thiết bị, phiên đăng nhập bị lấy cắp, kẻ tấn công kiểm soát OS/credential provider hoặc lạm dụng recovery vẫn có thể gây nguy hiểm. Passkey giảm đáng kể nguy cơ **bị lừa nhập lại bí mật dùng chung**, nhưng bảo vệ session và thiết bị vẫn cần thiết.

## 5. Dữ liệu nào cần lưu khi đăng ký WebAuthn?

Một password credential thường được lưu như một password hash cùng salt/cost. Một WebAuthn credential được lưu khác:

```text
webauthn_credentials (
    credential_id,        # bytes/encoded, unique
    user_id,              # internal account ID
    public_key,           # COSE public key hoặc định dạng thư viện hỗ trợ
    sign_count,           # trạng thái counter nếu dùng
    created_at,
    last_used_at,
    revoked_at,
    transports,           # tùy chọn/metadata
    backup_eligibility,   # nếu có và được xử lý đúng
    backup_state,         # nếu có và được xử lý đúng
    device_label          # nhãn UX do ứng dụng quản lý
)
```

**Không lưu private key** của người dùng. Public key và credential ID thường không phải bí mật như password hay token bearer, nhưng vẫn có thể là thông tin định danh liên kết với một cá nhân; cần phân quyền, quản lý dữ liệu và tránh hiển thị quá mức.

Một số hệ thống bổ sung `webauthn_user_id` (opaque user handle) riêng với username/email. User handle cần ổn định theo thiết kế nhưng không nhất thiết phải chứa email/PII. Nó hỗ trợ luồng **discoverable credential** và username-less authentication.

### 5.1. Registration options và authentication options khác nhau

| Bước | Server cấp | Server phải kiểm tra response |
|---|---|---|
| **Registration / create** | Challenge mới, RP info, user handle, thuật toán được hỗ trợ, policy UV/resident key | Challenge, type, origin/RP ID, attestation/authenticator data, UP/UV, public key, credential ID, account binding |
| **Authentication / get** | Challenge mới, RP ID, user verification policy, danh sách credential cho phép nếu áp dụng | Challenge, type, origin/RP ID, signature, credential ID, UP/UV, trạng thái credential, counter policy |
| **Recovery / enrollment lại** | Một thủ tục recovery được ủy quyền trước khi cho phép create | Bằng chứng recovery, step-up, session scope, audit và không vượt chính sách |

Có thể **bỏ `allowCredentials` hoặc dùng cấu hình hỗ trợ discoverable credential** để tạo trải nghiệm chọn tài khoản mà không nhập username, tùy thư viện/browser và chính sách. Khi đó server xác định đúng account qua credential ID/user handle đã xác minh, không tin một `user_id` tùy ý do client gửi.

### 5.2. Attestation: không phải mọi hệ thống đều cần

Attestation có thể cung cấp thông tin về authenticator trong những môi trường yêu cầu thiết bị thuộc danh sách tin cậy. Nhưng việc thu thập/đánh giá attestation có đánh đổi về khả năng tương thích, quyền riêng tư và vận hành.

Đối với nhiều ứng dụng thông thường, không nhất thiết yêu cầu attestation chặt để cho người dùng tạo passkey. Với hệ thống quản trị đặc quyền hoặc có yêu cầu tuân thủ riêng, có thể cần chính sách loại thiết bị/nguồn khóa và cách kiểm tra được kiểm chứng.

**Không nhầm attestation với chữ ký xác thực trong mỗi lần đăng nhập**. Chữ ký authentication assertion vẫn phải được kiểm tra trong mọi ceremony, dù attestation có được sử dụng khi đăng ký hay không.

## 6. Lộ trình chuyển đổi từ hệ thống đang dùng password + MFA

Một kế hoạch chuyển đổi nên được chia thành các trạng thái có thể kiểm soát, không bật cờ “passwordless=true” rồi xóa bảng password hash ngay.

```mermaid
flowchart TD
    A["Hiện trạng: password và MFA đang hoạt động"]
    B["Đánh giá threat model, thư viện WebAuthn và recovery"]
    C["Pilot passkey opt-in cho nhóm nhỏ"]
    D["Dual-stack: password+MFA và passkey"]
    E["Passkey-first: khuyến khích đăng nhập bằng passkey"]
    F{"Account đủ điều kiện bỏ password?"}
    G["Giữ password + MFA có giới hạn"]
    H["Disable password login theo chính sách và xác minh recovery"]
    I["Theo dõi, xử lý sự cố, mở rộng rollout"]
    A --> B --> C --> D --> E --> F
    F -- "Chưa" --> G --> I
    F -- "Đủ" --> H --> I
```

### Giai đoạn 0 — Kiểm kê và thiết kế

Trước khi code, cần biết:

- Hệ thống hiện lưu hash bằng Argon2id, bcrypt, scrypt hay PBKDF2? Có credential legacy không?
- Người dùng đang dùng MFA gì? MFA nào có thể bị phishing? Có passkey/hardware key dự phòng không?
- Có các luồng SSO, ứng dụng mobile, API clients, tài khoản dịch vụ, browser cũ hay thiết bị chia sẻ không?
- Mức bảo đảm của recovery: mất smartphone, mất email, thay số điện thoại, tài khoản đặc quyền?
- Nếu disable password, người dùng có ít nhất một phương thức dự phòng phù hợp hay không?
- IdP/RP ID và domain nào sở hữu ceremony WebAuthn?
- Toàn bộ resource server có tuân thủ session revocation và account status không?

**Chỉ chọn công nghệ sau khi đã xác định bề mặt rủi ro và khả năng người dùng.**

### Giai đoạn 1 — Cho phép đăng ký passkey khi người dùng đã xác thực

Giữ hệ thống password/MFA đang hoạt động, triển khai passkey enrollment ở phần quản lý bảo mật tài khoản. Yêu cầu **recent reauthentication hoặc step-up** theo chính sách trước khi cho phép thêm credential mới.

Những người dùng thử nghiệm có thể tạo passkey trong khi vẫn giữ phương thức cũ. Kiểm tra backend xác minh registration response bằng thư viện đã được kiểm toán và **gắn credential với đúng tài khoản**.

### Giai đoạn 2 — Dual-stack

Cho phép:

- Đăng nhập bằng passkey.
- Đăng nhập bằng password + MFA đã được phê duyệt.
- Xử lý login với tài khoản có **nhiều passkey** trên nhiều thiết bị.
- Thu hồi passkey theo credential ID.
- Khôi phục khi một passkey không còn khả dụng.

Đây là giai đoạn nhạy cảm: **kẻ tấn công sẽ lựa chọn con đường yếu nhất còn được phép**. Nếu password fallback chỉ cần mật khẩu và SMS yếu trong khi luồng passkey mạnh, rủi ro tài khoản có thể vẫn bị quyết định bởi đường fallback.

### Giai đoạn 3 — Passkey-first

Giao diện ưu tiên passkey và giảm số lần người dùng phải tự chọn phương thức. Có thể hỗ trợ conditional mediation/autofill khi môi trường tương thích, nhưng phải có đường thay thế được bảo vệ để người dùng không bị mắc kẹt.

**Đừng làm mất khả năng tiếp cận:** không phải ai cũng có thiết bị cá nhân hoặc nền tảng hỗ trợ passkey đồng bộ. Hệ thống cần chính sách cho thiết bị dùng chung, thiết bị bị quản lý và người dùng mất quyền sử dụng thiết bị.

### Giai đoạn 4 — Passwordless có điều kiện

Khi chính sách và dữ liệu thực tế cho phép, **vô hiệu đường đăng nhập bằng password** với tài khoản đã chuyển đủ điều kiện, chẳng hạn sau khi có passkey hoạt động và phương thức recovery đáp ứng assurance.

Chuyển đổi này cần thay đổi **quyền xác thực**, không chỉ ẩn nút password trên giao diện. Password login API, legacy verifier và recovery không được vẫn mở đường vào tài khoản đã tắt mật khẩu.

### Giai đoạn 5 — Giảm/loại bỏ credential legacy

Chỉ xóa password hash sau khi biết chắc:

- Không còn luồng hợp lệ cần verify password cho account đó.
- Recovery, re-enrollment, mobile/desktop và IdP integration đều đã được xử lý.
- Đã có quy trình rollback **không yêu cầu hồi sinh mật khẩu cũ** hoặc hạ cấp bảo mật.
- Các token/session hiện hữu được quản lý theo chính sách.

Không hủy password hash cho mọi tài khoản cùng lúc nếu còn nhóm không có cách khôi phục an toàn.

## 7. Enrollment an toàn: đừng cho kẻ tấn công thêm passkey vào tài khoản

Một passkey mới gắn với tài khoản là **một quyền truy cập lâu dài**. Nếu session bị chiếm có thể thêm passkey mà không cần xác minh, kẻ tấn công có thể duy trì quyền truy cập ngay cả khi người dùng đổi mật khẩu.

```mermaid
sequenceDiagram
    participant U as Người dùng đã đăng nhập
    participant A as Auth server
    participant B as Browser
    participant P as Authenticator
    participant DB as Credential store
    U->>A: Yêu cầu thêm passkey
    A->>A: Check session, CSRF, recent step-up/risk
    A->>A: Tạo registration challenge, bind user/session/purpose
    A-->>B: PublicKeyCredentialCreationOptions
    B->>P: navigator.credentials.create
    P-->>B: Registration response + public key
    B->>A: Gửi registration response
    A->>A: Verify challenge, type, origin, RP, UP/UV, policy
    A->>DB: Lưu credential ID + public key cho đúng user, unique
    DB-->>A: Commit thành công
    A-->>U: Hiển thị thiết bị mới và thông báo bảo mật
```

### 7.1. Các kiểm tra bắt buộc

1. Tài khoản đăng ký passkey đã được **xác minh qua một phương thức đủ tin cậy**.
2. Session còn hợp lệ, không bị thu hồi, và cần step-up nếu thuộc hoạt động nhạy cảm.
3. Challenge server **duy nhất theo ceremony** và ràng buộc đúng account, session, purpose, TTL.
4. Server kiểm tra **origin/RP ID/type**, UP/UV và thuật toán public key được hỗ trợ.
5. Credential ID phải được kiểm tra uniqueness/ràng buộc. **Không cho cùng credential ID bị gắn âm thầm vào nhiều tài khoản**.
6. Lưu public key/metadata **sau khi** verifier library trả thành công, với transaction phù hợp.
7. Thông báo enrollment tới kênh bảo mật đáng tin cậy, không chứa secret.
8. Có audit và danh sách passkey để người dùng xem/xóa credential đã mất.

### 7.2. Exclude credentials không thay server check

Trong registration options có thể cung cấp `excludeCredentials` để trình duyệt tránh tạo trùng một credential đã đăng ký. Nhưng client-side hint không thay việc server kiểm tra duplicate/account binding.

Nếu người dùng sử dụng passkey đồng bộ, có thể có nhiều thiết bị truy cập **cùng một credential**. Hệ thống không nên giả định “một credential ID = một thiết bị vật lý”.

### 7.3. Không chuyển password sang private key bằng cách tự thiết kế

Không nên lấy `SHA256(password)`, sau đó làm seed cho khóa riêng và tuyên bố người dùng đã có passkey. Thiết kế passwordless đúng nghĩa cần credential được tạo/quản lý theo giao thức và authenticator thích hợp, không tự xây cơ chế crypto mơ hồ.

## 8. Authentication an toàn: kiểm tra hơn một chữ ký

Trong một luồng passkey login, server nhận assertion chứa credential ID và dữ liệu có chữ ký. Bộ xác minh phải sử dụng **public key của credential tương ứng**, trạng thái challenge và policy RP.

### 8.1. Những trường phải được kiểm tra

| Dữ liệu | Cần xác minh điều gì? |
|---|---|
| `credentialId` | Đã đăng ký, chưa bị thu hồi, thuộc account đúng |
| `challenge` | Đúng challenge vừa cấp, chưa hết hạn, chưa dùng, đúng purpose |
| `clientDataJSON.type` | Đúng authentication ceremony |
| `origin` | Origin chính xác được phép |
| `rpIdHash` | Khớp RP ID kỳ vọng từ server |
| `authenticatorData` | Cấu trúc hợp lệ, cờ UP, UV khi policy yêu cầu |
| `signature` | Hợp lệ với khóa công khai đã lưu và dữ liệu ký theo WebAuthn |
| `userHandle` | Nếu có, nhất quán với account/credential đã lưu |
| `signCount` | Xử lý theo chính sách/khả năng authenticator; không coi là chứng cứ duy nhất |
| `account/session policy` | Tài khoản còn hoạt động, MFA/step-up và rủi ro được đáp ứng |

**Không tự xây bộ verify chữ ký từ các phần JSON bằng cách nối chuỗi tùy ý.** WebAuthn có cấu trúc chuẩn cho signed data, COSE key, client data và authenticator data. Dùng thư viện WebAuthn trên server được bảo trì và cập nhật bảo mật.

### 8.2. Signature counter có giới hạn

Một số authenticator cung cấp **sign counter** giúp phát hiện tín hiệu bất thường hoặc credential bị sao chép. Tuy nhiên:

- Có authenticator trả counter bằng 0.
- Passkey đồng bộ có thể tạo hành vi counter không tăng đơn điệu theo cách mà một thiết bị đơn lẻ từng làm.
- Counter bất thường là **tín hiệu rủi ro**, không phải bằng chứng chắc chắn đã clone hoặc chưa clone.

Chính sách cần phù hợp với loại credential, lưu metadata và giám sát; tránh khóa toàn bộ tài khoản passkey đồng bộ chỉ vì một giả định sai về counter.

### 8.3. Username-less và việc ánh xạ tài khoản

Trong luồng discoverable credential, client có thể đưa credential mà không nhập identifier trước. Server cần tìm account dựa trên **credential ID đã đăng ký**, xác minh signature/challenge rồi mới tạo session cho account tương ứng.

Không cho client tự truyền `userId` rồi chọn public key của người khác theo userId đó. Giá trị `userHandle` cần được xác minh nhất quán theo account binding, không phải nguồn tin duy nhất thay server credential store.

## 9. Pseudocode: server dùng thư viện WebAuthn, không tự viết crypto

Ví dụ dưới đây là **pseudocode gần với TypeScript**, cố tình không giả định chữ ký API của một thư viện cụ thể. Tên `webauthnLibrary` đại diện cho thư viện server đã được đánh giá. Không thể sao chép mẫu này nguyên văn thành endpoint production.

```typescript
type Ceremony = {
  challenge: string;
  purpose: "registration" | "authentication";
  userId?: string;
  sessionId?: string;
  expiresAt: number;
  used: boolean;
};

const RP_ID = "login.example.org";
const EXPECTED_ORIGINS = ["https://login.example.org"];

async function beginRegistration(session: Session) {
  requireAuthenticatedSession(session);
  requireRecentStepUp(session);
  requireCsrfProtection(session);
  rateLimitSensitiveAction(session.userId);

  const challenge = generateCsprngChallenge();
  await ceremonyStore.create({
    challenge,
    purpose: "registration",
    userId: session.userId,
    sessionId: session.id,
    expiresAt: now() + REGISTRATION_TTL,
    used: false,
  });

  return webauthnLibrary.buildRegistrationOptions({
    rpID: RP_ID,
    userId: stableOpaqueUserHandle(session.userId),
    challenge,
    userVerification: "required",
    residentKey: "preferred",
    excludeCredentials:
      await credentialStore.idsForAccount(session.userId),
  });
}

async function finishRegistration(
  session: Session,
  response: unknown,
  ceremonyId: string
) {
  requireAuthenticatedSession(session);
  requireRecentStepUp(session);
  requireCsrfProtection(session);

  const ceremony =
    await ceremonyStore.lockAndRead(ceremonyId);
  assertCeremonyBoundTo(
    ceremony, "registration", session.userId, session.id
  );
  assertNotExpiredOrUsed(ceremony);

  const result = await webauthnLibrary.verifyRegistrationResponse({
    response,
    expectedChallenge: ceremony.challenge,
    expectedOrigin: EXPECTED_ORIGINS,
    expectedRPID: RP_ID,
    requireUserVerification: true,
  });
  if (!result.verified) throw new Error("Verification failed");

  await transaction(async (tx) => {
    await tx.credentialStore.insertUnique({
      accountId: session.userId,
      credentialId: result.credential.id,
      publicKey: result.credential.publicKey,
      signCount: result.credential.counter,
      // Other vetted metadata from the library.
    });
    await tx.ceremonyStore.consume(ceremonyId);
    await tx.audit("passkey_added", session.userId);
  });
}

async function finishAuthentication(
  response: unknown,
  ceremonyId: string
) {
  const ceremony =
    await ceremonyStore.lockAndRead(ceremonyId);
  assertNotExpiredOrUsed(ceremony);
  assertPurpose(ceremony, "authentication");

  const credential = await credentialStore.findByCredentialId(
    untrustedCredentialId(response)
  );
  assertCredentialActive(credential);

  const result = await webauthnLibrary.verifyAuthenticationResponse({
    response,
    expectedChallenge: ceremony.challenge,
    expectedOrigin: EXPECTED_ORIGINS,
    expectedRPID: RP_ID,
    authenticator: credential,
    requireUserVerification: true,
  });
  if (!result.verified) throw new Error("Verification failed");

  await transaction(async (tx) => {
    await tx.ceremonyStore.consume(ceremonyId);
    await tx.credentialStore.updateCounterAndAudit(
      credential.id, result.newCounter
    );
  });

  requireAccountEligible(credential.accountId);
  requireRiskAndStepUpPolicy(credential.accountId);
  return createRotatedSecureSession(credential.accountId);
}
```

### 9.1. Những giới hạn phải hiểu rõ

- `beginRegistration`, `finishRegistration` và `finishAuthentication` là **mô hình**, không phải endpoint hoàn chỉnh.
- Cần **cấu hình RP ID, origin, supported algorithms, authenticator policy** từ server; không chấp nhận dữ liệu người dùng tự chọn làm chuẩn.
- Thư viện thật có thể dùng field khác (`credentialPublicKey`, `counter`, cách decode Base64URL, v.v.). Theo đúng API của thư viện đang dùng.
- Authentication ceremony cũng cần endpoint khởi tạo challenge, TTL, binding và rate limiting; phần trên chỉ minh họa bước finish.
- Việc kiểm soát **single-use challenge** phải đúng trong hệ phân tán. Nếu một transaction có thể commit thất bại sau verify, phải có semantics rõ ràng cho retry và phát session.
- Nếu ceremony store và credential store nằm ở các hệ thống khác nhau, không giả định `transaction` của ví dụ sẽ tự bao trùm cả hai.
- Đối với registration, cần bảo đảm key ID không trùng, account vẫn đủ điều kiện và session không đổi khi đang xác minh.
- Đối với authentication, không cấp session nếu account đã bị khóa, credential bị revoke hoặc auth epoch đã đổi.
- Không nên ghi full `clientDataJSON`, assertion, raw challenge, session cookie hay IP/PII vào log không cần thiết.

**Pseudocode không phải bằng chứng mã đã được kiểm toán.** Kiểm thử end-to-end với browser thật và thư viện server thực tế vẫn bắt buộc.

## 10. Giữ mật khẩu trong giai đoạn chuyển đổi mà không hạ mức bảo mật

Trong dual-stack, nhiều tài khoản còn lưu `password_hash`. Khi đó:

1. **Không chuyển hash cũ thành passkey.** Passkey registration phải tạo credential khóa công khai thực sự.
2. Password hash đang hoạt động vẫn phải được verify bằng đúng thuật toán/salt/cost ban đầu.
3. Password mới vẫn phải được tạo bằng **Argon2id/scrypt/bcrypt/PBKDF2** được phê duyệt, salt ngẫu nhiên và cost đã benchmark.
4. Legacy hash yếu cần quy trình verify/migration/reset được kiểm soát, không mở password fallback không giới hạn.
5. Bật passkey không tự chứng minh các session trước đó đã được thu hồi.
6. Khi account đã đặt `password_login_disabled=true`, **mọi endpoint** phải từ chối login bằng password cho account ấy, kể cả API mobile/legacy.

### 10.1. Chọn lúc nào bỏ password verifier?

Không nên quyết định chỉ bằng việc account có ít nhất một credential ID. Cần xem:

- Passkey vừa đăng ký đã được xác minh trong một ceremony thực sự?
- Người dùng có thiết bị khác hoặc phương thức recovery đáp ứng rủi ro không?
- Account có yêu cầu công việc đặc biệt, thiết bị dùng chung, browser tương thích không?
- Đường khôi phục có thể bị social engineering hoặc bị chiếm email không?
- Tất cả client/API được phép có hỗ trợ passkey đúng không?
- Tài khoản có nhiều cách đăng nhập qua IdP/API key cần quản lý không?

Có thể bổ sung một **trạng thái chuyển đổi account** rõ ràng thay vì suy đoán bằng số credential:

```text
authentication_policy =
    "password_with_mfa"
    | "passkey_or_approved_fallback"
    | "passkey_required"
```

Đây là **mô hình khái niệm**; policy thực có thể phức tạp hơn. Dù dùng trạng thái nào, quyết định cho phép phương thức đăng nhập phải được **server enforce**, không chỉ điều khiển UI.

### 10.2. Nâng cấp hash trong quá trình migration

Một tài khoản còn dùng bcrypt cost thấp hoặc PBKDF2 iterations cũ vẫn cần kế hoạch rehash sau khi verify password hợp lệ. Rehash tạo hash mới **từ password vừa nhập**, với salt và cost mới, có cập nhật version có điều kiện.

Tuy nhiên, không bắt buộc **mọi** tài khoản vừa sử dụng passkey phải được hỏi lại password chỉ để nâng cost cũ, nếu sản phẩm đang hướng tới loại bỏ password login. Hãy đánh giá giữa chi phí migration và lịch trình đóng hoàn toàn đường password. Nếu đã vô hiệu password login, việc xóa hash cũ phải theo chính sách dữ liệu và rollback an toàn.

### 10.3. Không nên giữ đường reset mật khẩu bí mật

Một sai lầm là ẩn ô nhập password và nói “passkey-only” nhưng cho phép reset qua email tạo password rồi đăng nhập mà không cần điều kiện bổ sung. Đối thủ sẽ chuyển sang **đường phục hồi yếu** và vượt toàn bộ mục tiêu passwordless.

Mọi phương thức có thể khôi phục quyền truy cập phải được liệt kê và đưa vào đánh giá assurance, kể cả API cũ, magic link, helpdesk và quyền khôi phục của IdP.

## 11. Recovery: phần khó nhất của passwordless transition

### 11.1. Mất thiết bị hoặc mất quyền truy cập passkey sync

Một người dùng có thể:

- Mất chiếc điện thoại duy nhất đang giữ device-bound passkey.
- Bị mất quyền truy cập tài khoản cloud đồng bộ passkey.
- Xóa passkey nhầm trên tất cả thiết bị.
- Thay điện thoại nhưng hệ sinh thái mới không đồng bộ credential.
- Mất cả password cũ, recovery codes và MFA khác.

Không thể chỉ nói “passkey không bị phishing nên không cần recovery”. Nếu recovery yếu hơn đường login chính, nó trở thành mục tiêu tấn công.

### 11.2. Những phương án phục hồi nên chuẩn bị từ trước

- **Passkey hoặc security key thứ hai** trên thiết bị độc lập.
- **Recovery codes** có entropy phù hợp, chỉ hiển thị khi tạo, lưu dưới dạng verifier an toàn và mỗi mã chỉ dùng một lần.
- **IdP/tổ chức** với quy trình khôi phục danh tính và phê duyệt được kiểm toán.
- **Tạm giữ password + MFA** cho nhóm chưa đủ điều kiện, thay vì buộc bật passkey-only quá sớm.
- **Helpdesk assurance cao** cho tài khoản đặc quyền, có quy trình nhiều người phê duyệt, giới hạn quyền và thông báo.
- **Thời gian chờ và cảnh báo tới kênh cũ** đối với thay đổi recovery nhạy cảm, khi phù hợp.

Email link hoặc SMS OTP có thể là một thành phần của recovery ở những hệ thống nhất định, nhưng không mặc nhiên tương đương việc sở hữu một passkey có UV. Cần đánh giá **chiếm email, SIM swap, số điện thoại bị chuyển chủ và sự phụ thuộc lẫn nhau giữa các kênh**.

### 11.3. Recovery flow không được âm thầm bypass passkey requirement

Nếu policy yêu cầu passkey cho thao tác nhạy cảm, một session “đã xác minh qua email recovery” có thể chỉ có **quyền giới hạn** để đăng ký lại credential, không nhất thiết được truy cập ngay mọi dữ liệu và giao dịch.

Sau recovery thành công, nên xem xét:

1. Thu hồi session, refresh grants và các token cũ theo rủi ro.
2. Vô hiệu credential đã mất/đáng nghi; tránh xóa những credential hợp lệ khi không đủ bằng chứng.
3. Đăng ký passkey mới bằng ceremony WebAuthn đầy đủ.
4. Bảo vệ việc thay đổi email, số điện thoại và yếu tố MFA.
5. Ghi audit, thông báo bảo mật và đánh giá session/token hiện hành.

**Nguyên tắc:** recovery là một đường xác thực đặc biệt, không được biến thành “nút bỏ qua MFA” luôn sẵn có.

## 12. Step-up và thao tác nhạy cảm sau khi đăng nhập bằng passkey

Dù login ban đầu bằng passkey đã đáp ứng policy, một số thao tác vẫn có thể yêu cầu **xác minh lại gần thời điểm thực hiện**:

- Thêm hoặc xóa passkey.
- Thay email/điện thoại recovery.
- Tắt MFA hoặc đổi chính sách đăng nhập.
- Xem/tạo API key.
- Thay thiết lập bảo mật hoặc chuyển dữ liệu nhạy cảm.
- Đăng xuất toàn bộ thiết bị hoặc thu hồi grant quan trọng.

### 12.1. Không dùng sự tồn tại của cookie làm step-up

Một session đã đăng nhập nhiều giờ có thể bị lấy cắp. Chỉ có cookie hợp lệ không nhất thiết là bằng chứng đủ cho việc thêm một authenticator mới.

Cần **fresh reauthentication** bằng phương thức đủ tin cậy, bind challenge với session/account/action và cập nhật dấu thời gian/mức assurance sau khi thực sự xác minh thành công. Không tin một field client tự gửi như `mfa_passed=true`.

### 12.2. Step-up có thể yêu cầu WebAuthn UV

Nếu sản phẩm dùng passkey với `userVerification="required"`, cần xác minh cờ UV trong assertion. Có thể phát challenge mới cho hành động nhạy cảm, với purpose cụ thể, TTL và single-use.

Không coi một assertion từ đăng nhập trước đó là token có thể phát lại để xác nhận mọi thao tác. Challenge phải chống replay và kết quả step-up gắn đúng account, session, purpose.

### 12.3. Giảm nguy cơ session takeover

Phishing-resistant authentication không làm session cookie trở nên không thể lấy cắp. Vì vậy vẫn cần:

- HTTPS, cookie `Secure`, `HttpOnly`, `SameSite` phù hợp và CSRF protection.
- Rotate session khi đăng nhập, sau recovery hoặc khi thay mức assurance theo chính sách.
- Token TTL và giới hạn quyền.
- Phát hiện thiết bị/địa điểm bất thường và hành vi nhạy cảm.
- Cơ chế logout-all, session inventory và revocation có hiệu lực trên mọi API.

## 13. Ranh giới privacy, attestation và việc theo dõi thiết bị

WebAuthn giảm việc trao đổi bí mật dùng chung, nhưng credential ID, metadata authenticator và dữ liệu đăng nhập vẫn có thể hỗ trợ liên kết hoạt động với cá nhân.

**Nên thu thập ở mức tối thiểu:**

- Credential ID/public key/counter và những metadata cần cho vận hành.
- Thời điểm đăng ký/sử dụng và trạng thái revoked.
- Nhãn thiết bị do người dùng tự quản lý nếu phục vụ UX.
- Backup flags/transport nếu thực sự cần cho policy và được thư viện hỗ trợ.

**Không nên:**

- Thu thập thông tin attestation chi tiết chỉ để theo dõi thiết bị người dùng.
- Ghi nguyên WebAuthn assertion hoặc challenge vào hệ thống analytics không được phép.
- Đoán danh tính người dùng từ thông tin fingerprint thiết bị mà không có cơ sở bảo mật và quyền riêng tư.
- Ghi lại sinh trắc; WebAuthn không yêu cầu server nhận ảnh/vân tay.
- Dùng dữ liệu recovery cho mục tiêu quảng cáo hoặc phân tích ngoài phạm vi cho phép.

Với passkey đồng bộ, người dùng cần hiểu passkey có thể xuất hiện ở nhiều thiết bị mà không phải mỗi thiết bị tương ứng một credential ID mới. UX “xóa một thiết bị” và “thu hồi một passkey” phải được mô tả chính xác để không đưa ra lời hứa thu hồi không thực hiện được.

## 14. Kiến trúc hệ thống: passwordless vẫn cần quản lý phiên

```mermaid
flowchart TD
    A["Browser/mobile bắt đầu WebAuthn"]
    B["Auth service phát challenge"]
    C["Authenticator tạo assertion ký"]
    D["WebAuthn verifier kiểm tra cryptography và origin"]
    E["Credential store: public key + trạng thái"]
    F["Account policy và risk engine"]
    G["Session/Token issuer"]
    H["Resource servers kiểm tra token và auth epoch"]
    I["Recovery & enrollment được bảo vệ"]
    A --> B --> C --> D
    E --> D
    D --> F --> G --> H
    I --> E
    I --> F
```

Khi passkey được verify, server thường vẫn tạo **session cookie hoặc access token** để người dùng sử dụng API. Những credential này có vòng đời độc lập với passkey.

### 14.1. Token bị đánh cắp không tự vô hiệu chỉ vì dùng passkey

Nếu một JWT access token được cấp sau passkey login bị lấy cắp, resource server có thể vẫn chấp nhận token cho đến khi hết hạn nếu chỉ kiểm tra chữ ký/`exp`. Cần xác định session TTL, refresh token rotation, auth epoch, denylist/introspection hoặc state check theo yêu cầu.

### 14.2. Xóa passkey có cần thu hồi session?

Xóa một passkey hoặc phát hiện credential bị chiếm là sự kiện có thể yêu cầu:

- Thu hồi credential trong store để không được dùng trong ceremony sau.
- Thu hồi session/refresh token đã phát hành theo rủi ro và chính sách.
- Tăng `auth_epoch` nếu cần chặn các token cũ.
- Thông báo tới người dùng/kênh bảo mật.

Không có một chính sách duy nhất cho mọi sản phẩm, nhưng **chỉ xóa public key khỏi bảng** không tự đảm bảo các session đã phát hành bằng credential đó mất hiệu lực.

### 14.3. Revoke ngay lập tức trong hệ phân tán

Nếu API kiểm tra JWT thuần stateless, thay trạng thái account/passkey tại Auth service không tự làm JWT cũ bị từ chối. Phải có cơ chế trạng thái được **các resource server** thực thi, hoặc công bố rõ cửa sổ TTL khi chấp nhận thiết kế đó.

Cache auth epoch quá lâu hoặc hệ thống xử lý sự kiện thu hồi bất đồng bộ có thể khiến một số node vẫn cho qua token cũ. Kiểm thử khả năng thu hồi **tại điểm tiêu thụ token**, không chỉ kiểm tra DB có `revoked_at`.

## 15. Rollout, đo lường và trải nghiệm người dùng

Một chuyển đổi thành công cần đo cả **mức độ sử dụng**, **an toàn** và **khả năng khôi phục**, không chỉ số người nhấp nút passkey.

### 15.1. Các nhóm đo lường

| Nhóm | Chỉ số đề xuất | Điều cần cảnh giác |
|---|---|---|
| **Adoption** | Tỷ lệ account đã enroll passkey, tỷ lệ login dùng passkey | Một account có passkey chưa chắc đã đủ điều kiện bỏ password |
| **Login success** | Success/failure theo browser/OS/thiết bị, tỷ lệ abandon | Đừng log assertion hoặc thông tin nhạy cảm để điều tra UX |
| **Security** | Phishing-resistant auth share, số lần thử fallback, account takeover và sự cố recovery | Không suy diễn giảm phishing chỉ từ tăng số passkey |
| **Fallback** | Tỷ lệ password login sau enroll, lý do người dùng quay lại | Fallback yếu có thể xóa lợi ích bảo mật tổng thể |
| **Recovery** | Tỷ lệ recovery hợp lệ, số người bị khóa, thời gian khôi phục | Không tối ưu conversion bằng cách hạ mức bằng chứng |
| **Operations** | Challenge verification errors, origin/RP mismatch, DB latency | Không dùng lỗi chi tiết để lộ account existence |
| **Revocation** | Thời gian token cũ bị từ chối trên mọi API | Kiểm tra nhiều vùng/instance, không chỉ token store |
| **Accessibility** | Khả năng dùng trên thiết bị chia sẻ/không có smartphone | Cần lộ trình thay thế đủ an toàn |

### 15.2. Phân tầng rollout

1. **Internal pilot:** người dùng có kỹ năng, thiết bị/OS đã kiểm thử.
2. **Opt-in beta:** nhóm người dùng tự nguyện, có recovery rõ ràng.
3. **Passkey-first UI:** tối ưu discovery và đăng nhập, giữ fallback đủ an toàn.
4. **Passwordless-required theo nhóm rủi ro/phạm vi:** chỉ sau khi đã chuẩn bị recovery và hỗ trợ thiết bị.
5. **Dừng tạo/verify password ở những nhóm phù hợp:** kiểm toán endpoint cũ, mobile clients và IdP.
6. **Theo dõi sau triển khai:** kiểm tra account takeover, ticket recovery, tỷ lệ sử dụng và lỗi chéo thiết bị.

Không tăng “tỷ lệ passwordless” bằng cách ép người dùng vô hiệu phương thức cuối cùng có thể khôi phục hoặc đánh dấu account là đã chuyển khi thực tế chưa có passkey hoạt động.

### 15.3. UX để giảm nhầm lẫn

- Giải thích passkey dùng **thiết bị và thao tác xác minh cục bộ**, không gửi sinh trắc tới dịch vụ.
- Cho người dùng kiểm tra đã đăng ký những passkey nào và cách thêm thiết bị dự phòng.
- Phân biệt “đăng xuất thiết bị”, “xóa passkey” và “xóa tài khoản”.
- Khi gặp lỗi, không thông báo “passkey sai mật khẩu”; giải thích chung nhưng hữu ích trong phạm vi không lộ thông tin.
- Hướng dẫn phục hồi trước khi tắt password login.
- Không lừa người dùng rằng passkey chỉ hoạt động trên một thiết bị nếu credential có thể được đồng bộ.

## 16. Case study: đã bật passkey nhưng vẫn bị chiếm tài khoản

Một ứng dụng thương mại điện tử giả định đang dùng:

- Password hash bằng bcrypt, một số account còn cost thấp.
- TOTP qua ứng dụng xác thực ở những account đã bật MFA.
- Passkey/WebAuthn mới được thêm dưới dạng tùy chọn.
- Password reset qua email cho mọi tài khoản, kể cả account đã chọn passkey-only trên giao diện.
- Thêm passkey mới chỉ cần một session cookie đang hoạt động.
- Access JWT có TTL dài và resource server không kiểm tra trạng thái passkey/epoch.

Nhóm phát triển tuyên bố hệ thống “đã có passwordless” và “chống phishing hoàn toàn”.

### 16.1. Những điểm sai

1. **Giao diện passkey-only nhưng backend password reset vẫn mở**: kẻ tấn công có thể đi đường email recovery yếu.
2. **Thêm passkey không cần step-up**: một session bị lấy cắp đủ để gắn credential mới vào account.
3. **bcrypt cost cũ vẫn còn được dùng trong fallback**: DB hash lộ có thể bị dò ngoại tuyến rẻ hơn chính sách hiện tại.
4. **TOTP fallback có thể bị phishing** nếu không có kiểm soát tương xứng.
5. **JWT không được thu hồi khi passkey bị xóa**: bearer token cũ vẫn hoạt động tới hạn.
6. **Không có phương thức recovery dự phòng mạnh**: người dùng mất thiết bị có thể bị buộc dùng email reset bất kể rủi ro.
7. **Tuyên bố phishing-proof sai phạm vi**: passkey chống nhiều dạng phishing credential, không xóa mọi rủi ro session/recovery.

### 16.2. Kế hoạch sửa

1. Định nghĩa trạng thái account server-side: password+MFA, passkey+approved fallback, passkey required.
2. Khi thêm/xóa passkey, yêu cầu session hợp lệ và step-up phù hợp, có CSRF và audit.
3. WebAuthn registration/authentication phải verify challenge, origin/RP ID, chữ ký, UP/UV theo policy.
4. Giữ password fallback chỉ khi cần thiết; nâng cấp hash legacy hoặc đóng đường password với account đã đủ điều kiện.
5. Thiết kế recovery tương xứng: passkey dự phòng, recovery codes, quy trình hỗ trợ có kiểm soát.
6. Khi thu hồi credential/token, kiểm tra hiệu lực ở **mọi** resource server.
7. Thử nghiệm account takeover qua email reset, thiết bị mất, session theft và retry/concurrency.
8. Công bố bảo mật chính xác: **giảm phụ thuộc password và tăng khả năng chống phishing**, không hứa miễn nhiễm mọi tấn công.

### 16.3. Kết quả thành công phải quan sát được

Một rollout tốt không chỉ có nhiều passkey được tạo. Nó phải cho thấy những người dùng đã chuyển đổi **không còn đăng nhập được qua password API không được phép**, không thể thêm passkey chỉ bằng session bị chiếm mà thiếu bước bảo vệ, có recovery phù hợp và có khả năng thu hồi token/credential thực sự.

## 17. Những sai lầm phổ biến

| Sai lầm | Tại sao sai? | Cách làm phù hợp |
|---|---|---|
| “Passkey = băm password trên trình duyệt” | Hash tĩnh có thể trở thành credential dùng lại | WebAuthn public-key challenge–response chuẩn |
| “Passwordless tự động có MFA mạnh” | Phụ thuộc UV, policy và recovery | Kiểm tra UV và mức assurance theo bối cảnh |
| “WebAuthn trả credential ID là đã đăng nhập” | Credential ID không chứng minh sở hữu private key | Verify chữ ký, challenge, origin/RP, UP/UV |
| “Chỉ đặt origin ở frontend là đủ” | Client không phải nguồn chuẩn tin cậy | Server xác minh origin/RP ID kỳ vọng |
| “Không cần challenge mỗi lần” | Có thể mở cửa cho replay | Challenge CSPRNG ngắn hạn, đúng purpose, single-use |
| “Synced passkey luôn gắn một thiết bị vật lý” | Có thể hiện diện trên nhiều thiết bị qua sync | UX/policy tách credential khỏi device |
| “Sign counter luôn tăng và phát hiện clone chắc chắn” | Counter có thể 0 hoặc không đồng bộ theo cách cũ | Xem như tín hiệu rủi ro tùy authenticator |
| “Bật passkey thì được xóa ngay password hash” | Có thể khóa account/mobile/legacy/recovery | Dùng migration theo nhóm và ranh giới đủ điều kiện |
| “Ẩn nút password là account đã passwordless” | API password/reset legacy có thể còn mở | Enforce auth policy tại backend |
| “Có passkey thì email reset an toàn như nhau” | Email có thể là kênh recovery yếu | Assurance recovery tương xứng |
| “Session cookie đủ để thêm passkey mới” | Session theft dẫn tới persistence | Recent step-up, CSRF, audit và notification |
| “Thu hồi passkey sẽ vô hiệu JWT cũ” | JWT stateless có thể còn hiệu lực | State check/denylist/introspection/TTL policy |
| “Không cần password KDF trong dual-stack” | Password verifier vẫn hoạt động, vẫn có offline risk | Argon2id/bcrypt/scrypt/PBKDF2 với salt/cost phù hợp |
| “Attestation luôn bắt buộc” | Có thể gây vấn đề privacy/compatibility | Xác định dựa trên risk/compliance |
| “Mọi trình duyệt đều có UX giống nhau” | Khả năng cross-device/autofill khác nhau | Test browser/OS/device và hỗ trợ thay thế |
| “Tỷ lệ enroll cao nghĩa là an toàn hơn chắc chắn” | Fallback/recovery có thể còn yếu | Đo cả enforcement, ATO và recovery outcomes |

## 18. Checklist triển khai và câu hỏi tự kiểm tra

### 18.1. Checklist kỹ thuật và vận hành

- [ ] Đã phân biệt passwordless, MFA và phishing-resistant authentication.
- [ ] Có threat model cho password, passkey, recovery, session và IdP.
- [ ] WebAuthn RP ID/origins được cấu hình tin cậy phía server.
- [ ] Challenge CSPRNG có TTL, purpose/account/session binding và single-use phù hợp.
- [ ] Registration được bảo vệ bằng session đủ tin cậy, recent step-up và CSRF protection khi cần.
- [ ] Thư viện WebAuthn server được dùng để verify registration và authentication; không tự viết crypto.
- [ ] Kiểm tra type, challenge, origin, RP ID, UP và UV theo policy, cùng chữ ký assertion.
- [ ] Public key, credential ID, account binding và trạng thái revoked được lưu nhất quán.
- [ ] Không lưu private key hay dữ liệu sinh trắc của người dùng tại backend ứng dụng.
- [ ] Credential ID unique; account/userHandle mapping chính xác, kể cả username-less flows.
- [ ] Sync/device-bound credential, sign counter và backup flags được xử lý đúng với mô hình.
- [ ] Người dùng có thể quản lý nhiều passkey, đăng ký passkey dự phòng và xóa credential bị mất.
- [ ] Có lộ trình dual-stack, passkey-first và passwordless-required theo nhóm.
- [ ] Password fallback còn hoạt động vẫn dùng KDF chuyên dụng, salt/cost phù hợp.
- [ ] API password/legacy bị tắt **thực sự ở server** khi account chuyển passkey-only.
- [ ] Recovery không tạo đường bypass policy; có recovery codes/passkeys/phê duyệt khi cần.
- [ ] Thao tác thêm/xóa passkey, đổi recovery và sensitive actions có step-up thích hợp.
- [ ] Session/token được quản lý an toàn; xóa passkey/ATO có chính sách thu hồi cụ thể.
- [ ] Tất cả resource server thực thi auth epoch/revocation theo cam kết.
- [ ] Test browser/OS/mobile/cross-device, account bị mất thiết bị, concurrency và error conditions.
- [ ] Audit/metrics không chứa raw session token, private key, WebAuthn assertion đầy đủ hoặc PII không cần thiết.
- [ ] Đo adoption, fallback, ATO, recovery failure, accessibility và revocation end-to-end.

### 18.2. Câu hỏi tự kiểm tra

1. Passwordless khác MFA và phishing-resistant authentication ở điểm nào?
2. Vì sao passkey/WebAuthn không yêu cầu backend lưu mật khẩu hoặc private key?
3. Challenge được sử dụng thế nào để ngăn replay?
4. Vì sao server phải kiểm tra cả `origin` và `rpIdHash`, thay vì chỉ credential ID?
5. UP và UV có ý nghĩa gì? Khi nào cờ UV phải được yêu cầu?
6. Passwordless bằng email OTP có cùng khả năng chống phishing với passkey WebAuthn không?
7. Passkey đồng bộ hóa khác credential gắn thiết bị như thế nào về recovery và quản trị?
8. Vì sao một credential ID không nhất thiết tương ứng đúng một thiết bị?
9. Vì sao không nên tin sign counter như bằng chứng tuyệt đối đã clone private key?
10. Vì sao thêm passkey mới cần recent step-up dù người dùng đã có session cookie?
11. Trong dual-stack, kẻ tấn công có thể khai thác password fallback như thế nào?
12. Khi nào nên vô hiệu password login và xóa password hash?
13. Có thể khôi phục tài khoản passkey-only bằng email reset mà không có assurance bổ sung không?
14. Nếu một người mất thiết bị duy nhất, có những lựa chọn recovery an toàn nào?
15. Vì sao JWT access token cũ có thể còn hoạt động sau khi passkey bị revoke?
16. Khi account được chuyển sang passkey-only, vì sao phải kiểm tra cả API mobile/legacy?
17. Nếu chỉ tăng tỷ lệ enroll passkey mà account takeover không giảm, cần kiểm tra các đường nào?
18. Những chỉ số nào cho thấy chuyển đổi thành công mà không làm tăng tỷ lệ khóa tài khoản hợp lệ?

**Ghi nhớ:** **Passwordless transition là thay đổi toàn bộ đường tin cậy xác thực**, không chỉ thay ô mật khẩu bằng một nút bấm. Passkey/WebAuthn dùng khóa công khai và challenge được ràng buộc với relying party để giảm rủi ro phishing và bí mật dùng chung; tuy nhiên enrollment, recovery, password fallback, session revocation và vận hành đa thiết bị mới quyết định hệ thống có thực sự an toàn hơn hay không. Trong mọi giai đoạn còn password verifier, vẫn phải dùng Argon2id, scrypt, bcrypt hoặc PBKDF2 với salt và cost phù hợp.
