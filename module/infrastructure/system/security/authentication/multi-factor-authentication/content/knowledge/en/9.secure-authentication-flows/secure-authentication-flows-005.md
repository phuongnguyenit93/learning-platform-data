# Điều kiện cấp phiên và token sau khi hoàn tất MFA

## 1. Câu hỏi quan trọng: “MFA thành công” đã đủ để đăng nhập chưa?

Một người dùng nhập mật khẩu, sau đó mã TOTP sáu chữ số. Hệ thống hiển thị thông báo “MFA thành công” và cấp cookie đăng nhập. Cách làm này nghe hợp lý, nhưng còn thiếu các câu hỏi: **Mã vừa xác minh thuộc đúng tài khoản không? Yêu cầu MFA có còn hiệu lực không? Mã đã được dùng lần trước chưa? Phiên đăng nhập có bị tráo hoặc chiếm không? Token được cấp cho ứng dụng và quyền nào?**

MFA là một phần của quy trình **chứng minh quyền kiểm soát danh tính**; việc **cấp phiên (session issuance)** hoặc **cấp token** là quyết định bảo mật riêng ngay sau đó. Nếu ranh giới này được thiết kế sai, hệ thống có thể cấp quyền đầy đủ khi mới qua mật khẩu, khi bằng chứng MFA thuộc giao dịch khác hoặc khi người dùng vừa bị lừa xác thực qua trang giả.

Bài học thuộc chương **Thiết kế luồng xác thực an toàn** trong lĩnh vực xác thực đa yếu tố (MFA). Nội dung mô tả nguyên lý **bảo mật chung**, không phụ thuộc ngôn ngữ lập trình, framework hoặc nhà cung cấp danh tính.

Sau khi học, bạn có thể:

1. Phân biệt **phiên chờ xác thực**, **phiên đã hoàn tất MFA**, **cookie phiên**, **access token**, **ID token** và **refresh token**.
2. Nêu các **điều kiện bắt buộc** trước khi chuyển từ trạng thái MFA đang chờ sang quyền truy cập đầy đủ.
3. Thiết kế phát hành và kiểm tra session/token đúng ngữ cảnh, chống **session fixation**, phát lại mã và sai lệch giữa các request đồng thời.
4. Hiểu cách truyền/kiểm chứng **phương thức, mức bảo đảm và thời điểm xác thực** trong hệ thống SSO/OIDC.
5. Biết khi nào cần **reauthentication/step-up**, thu hồi phiên và ứng phó khi token bị lộ.

## 2. Những đối tượng dễ bị đánh đồng

| Đối tượng | Vai trò chính | Điều không được suy ra |
|---|---|---|
| **Account/subject** | Danh tính mà hệ thống dự định xác thực | Email hoặc username không tự chứng minh danh tính |
| **Authenticator** | Bí mật, thiết bị hoặc cơ chế chứng minh một yếu tố | Hai màn hình không mặc định tương ứng hai yếu tố |
| **Bằng chứng MFA** | OTP, chữ ký WebAuthn, xác nhận push theo giao thức... | “Có một mã đúng” chưa chắc là bằng chứng cho giao dịch hiện tại |
| **Giao dịch xác thực chờ (pending transaction)** | Ràng buộc tài khoản, phương thức và trạng thái xác minh đang thực hiện | Không được coi là một phiên đã đăng nhập đầy đủ |
| **Session phía dịch vụ** | Trạng thái đã xác thực cho phép duy trì truy cập | Phiên tồn tại không chứng minh MFA vừa được thực hiện |
| **Session cookie** | Giá trị phía trình duyệt giúp truy xuất phiên | Cookie không phải yếu tố MFA mới |
| **Access token** | Credential để gọi tài nguyên/API trong phạm vi cho phép | Không phải bằng chứng mặc định rằng người cầm token vừa thực hiện MFA |
| **ID token (OIDC)** | Assertion về sự kiện xác thực dành cho ứng dụng client cụ thể | Không dùng thay access token để gọi API |
| **Refresh token** | Credential để xin token mới theo chính sách | Làm mới token không mặc nhiên thực hiện lại MFA |

**Ví dụ:** Một trình duyệt có thể giữ cookie “đang làm bước MFA” để duy trì giao dịch. Cookie này phải có **quyền rất hạn chế**: hiển thị thử thách, nộp bằng chứng hoặc hủy đăng nhập. Nó **không** được mở API tài khoản, thông tin cá nhân hoặc thao tác quản trị.

### 2.1. Authentication khác authorization

**Authentication** quyết định một chủ thể có đáp ứng yêu cầu xác thực không. **Authorization** quyết định chủ thể ấy được sử dụng tài nguyên/hành động nào. Sau khi người dùng hoàn tất MFA, dịch vụ vẫn phải xác định **account trạng thái tốt**, quyền hợp lệ, ứng dụng đích và chính sách cấp quyền; không có nguyên tắc “MFA xong thì được mọi quyền”.

## 3. Mô hình trạng thái an toàn

Một thiết kế nên biểu diễn rõ **ranh giới nâng quyền** từ xác minh chưa đầy đủ sang xác minh hoàn chỉnh.

```mermaid
stateDiagram-v2
    [*] --> Anonymous
    Anonymous --> Pending: Đúng bước xác thực ban đầu
    Anonymous --> Denied: Không đạt kiểm tra
    Pending --> Pending: Bằng chứng phụ chưa hợp lệ, còn lượt thử
    Pending --> Denied: Hết hạn / vượt giới hạn / hủy
    Pending --> Verified: MFA hợp lệ và chính sách đạt
    Verified --> SessionIssued: Tạo phiên mới / cấp token được duyệt
    Verified --> Denied: Phát hành thất bại / chính sách thay đổi
    SessionIssued --> StepUpPending: Yêu cầu hành động nhạy cảm
    StepUpPending --> SessionIssued: Step-up thành công, cập nhật assurance
    StepUpPending --> Denied: Hết hạn / thất bại theo chính sách
    SessionIssued --> Revoked: Đăng xuất / thu hồi / hết hạn
    Denied --> [*]
    Revoked --> [*]
```

Sơ đồ phân biệt **đã kiểm tra được MFA** với **đã cấp credential sử dụng dịch vụ**. Hai việc có thể diễn ra rất gần nhau, nhưng mọi điều kiện phải được bảo đảm nhất quán: nếu không thể tạo phiên/token an toàn thì không trả về một token có quyền đầy đủ “để dùng tạm”.

### 3.1. Trạng thái Pending không phải phiên đăng nhập

Sau mật khẩu đúng, hệ thống có thể tạo một `auth_transaction_id` ngẫu nhiên, có hạn sử dụng và được lưu phía server, hoặc một phiên trước xác thực có quyền rất hạn chế. Bản ghi này phải gắn với **account ID**, phương thức xác thực cần hoàn tất, các bước đã qua, giới hạn thử và các tham số chống phát lại.

Không sử dụng cookie/ID của phiên trước xác thực như một **full session** chỉ bằng cách bật cờ phía trình duyệt. Phần quyền API chỉ được mở **sau** khi server xác nhận kết quả và phát hành credential đầy đủ theo chính sách.

### 3.2. Một giao dịch xác thực không được “đi lạc”

Nếu người dùng mở hai tab đăng nhập hai tài khoản, mã OTP hoặc kết quả xác minh từ tab A **không** được kích hoạt tài khoản của tab B. Việc đối chiếu phải diễn ra giữa **bằng chứng → giao dịch → account ID đã được cố định → chính sách**. Không tin trường `user_id`, `mfa_ok` hoặc `role` được gửi từ client làm nguồn ra quyết định.

## 4. Điều kiện bắt buộc trước khi cấp phiên đầy đủ

| Điều kiện | Kiểm tra tại server/verifier | Nếu sai thì sao? |
|---|---|---|
| **Đúng tài khoản** | Account gắn giao dịch đã xác định, không bị thay bằng input client | Không cấp phiên |
| **Bước xác thực ban đầu hợp lệ** | Bằng chứng ban đầu hợp lệ và nằm trong cùng transaction | Không cấp phiên |
| **MFA thực sự hoàn tất** | Phương tiện đã đăng ký được xác minh, gồm yếu tố/UV đúng policy | Không nâng quyền |
| **Bằng chứng đúng ngữ cảnh** | Challenge/nonce, RP ID/origin, phiên hoặc mục đích theo phương pháp | Từ chối response không khớp |
| **Chưa hết hạn, chưa phát lại** | Giao dịch còn hiệu lực; OTP/challenge/approval không bị sử dụng lại | Từ chối hoặc hủy giao dịch |
| **Chưa vượt giới hạn thử** | Rate limit, chống brute force và trạng thái khóa theo chính sách | Không thử vô hạn |
| **Mức bảo đảm đạt yêu cầu** | Hai loại yếu tố phù hợp hoặc authenticator đa yếu tố; chính sách rủi ro hiện hành | Step-up hoặc từ chối |
| **Tài khoản được phép truy cập** | Không bị khóa/thu hồi; quyền và trạng thái hợp lệ | Không cấp quyền vượt chính sách |
| **Đích nhận và phạm vi hợp lệ** | Ứng dụng/client, redirect URI, audience, scope, tài nguyên theo policy | Không cấp token sai đối tượng |
| **Phát hành không thể bị đua trạng thái** | Transaction chỉ hoàn tất một lần, phiên/toàn quyền được cấp nhất quán | Từ chối phát hành trùng hoặc thiếu kiểm chứng |

Các kiểm tra phải dựa trên **dữ liệu phía server hoặc assertion từ nhà cung cấp danh tính được tin cậy**, không dựa vào trạng thái UI như “nút Continue đã sáng”, “đã hiển thị trang Success” hay trường JSON `mfa_completed: true` tự khai báo.

### 4.1. “MFA hợp lệ” là một nhận định theo chính sách

Nhập hai mật khẩu hoặc mật khẩu cộng câu hỏi bảo mật thường vẫn chỉ là **yếu tố kiến thức**. Một khóa FIDO2 chỉ yêu cầu chạm (*user presence*) không tự khẳng định có bước **user verification** bằng PIN/sinh trắc. Nếu chính sách cần authenticator đa yếu tố, verifier phải kiểm tra **đúng loại bằng chứng và cờ/protocol**.

Điều kiện này phải được đánh giá tại thời điểm phát hành, không chỉ lúc cấu hình tài khoản. Một tài khoản đã **đăng ký** hai authenticator không có nghĩa phiên hiện tại đã **sử dụng** hai yếu tố.

### 4.2. Dữ liệu không được phép “điền cho đủ”

Nếu không xác định được `auth_time`, mức assurance hoặc phương thức mà một chính sách bắt buộc cần biết, **không tự giả định giá trị tốt nhất**. Nên từ chối cấp quyền cần mức đó hoặc yêu cầu reauthentication/step-up. Mất kết nối với verifier/MFA service cũng không phải lý do để tự phát full session dựa trên password vừa đúng.

## 5. Kiểm tra đúng bằng chứng cho từng phương thức MFA

Quy trình phát hành phiên chỉ được chạy sau khi verifier đã **kết luận về bằng chứng cho chính giao dịch đang chờ**.

| Phương thức | Việc cần xác minh | Giới hạn cần nhận thức |
|---|---|---|
| **TOTP** | Mã từ seed đã liên kết, khớp cửa sổ thời gian được phép; giới hạn thử và chống phát lại cùng mã/bước đã nhận | Mã có thể bị phishing và chuyển tiếp thời gian thực |
| **HOTP** | Seed, bộ đếm/cửa sổ đồng bộ được duyệt; cập nhật bộ đếm khi chấp nhận một cách nguyên tử | Bộ đếm cập nhật sai có thể chấp nhận lại mã |
| **SMS/out-of-band OTP** | Mã/challenge đúng account, kênh đã đăng ký, hạn, mục đích, số lần thử, sử dụng một lần | Chiếm SIM/kênh, mã chuyển tiếp; yêu cầu assurance phụ thuộc chuẩn |
| **Push approval** | Yêu cầu đang chờ thuộc đúng tài khoản/thiết bị, challenge/transaction ID, trạng thái chấp thuận hợp lệ | Push fatigue; number matching không tự tạo phishing resistance |
| **FIDO2/WebAuthn** | Chữ ký với public key đã đăng ký; challenge, origin, RP ID, credential và UP/UV theo policy | Chống phishing tốt khi kiểm tra đúng; không tự bảo vệ mọi session đã cấp |

### 5.1. TOTP: “đúng mã” chưa đủ nếu giao dịch không đúng

Verifier phải kết hợp **mã OTP** với seed thuộc **account đang xác thực**, thời gian/cửa sổ cho phép và trạng thái sử dụng. Nếu cùng mã đã được chấp nhận, cần từ chối sử dụng lại theo yêu cầu chống phát lại. Trong hệ thống có nhiều instance, kiểm soát phát lại không thể chỉ nằm trong RAM của một máy chủ.

Không lưu seed TOTP hoặc OTP dạng rõ trong log. Không sử dụng mã do người dùng vừa nhập cho account khác chỉ vì mã ngẫu nhiên trùng. Mã hợp lệ có thời gian sống ngắn **không chống được AiTM** nếu nạn nhân bị lừa nhập và kẻ tấn công chuyển tiếp ngay.

### 5.2. WebAuthn: kết luận từ assertion, không từ giao diện sinh trắc

Một WebAuthn authentication response cần được kiểm tra theo giao thức, gồm **challenge mới**, **origin hợp lệ**, **RP ID hash**, chữ ký với public key đã đăng ký, thông tin credential và cờ **UP/UV** theo chính sách. Đặc điểm như *user verified* phải được verifier xác nhận từ dữ liệu đáng tin, không dựa vào một hình ảnh vân tay hiển thị trên giao diện.

Nên phân biệt:

- **User presence (UP):** có tương tác vật lý với authenticator; không mặc định có yếu tố sinh trắc.
- **User verification (UV):** authenticator thực hiện bước xác minh người dùng cục bộ như PIN/sinh trắc theo khả năng và policy.
- **Credential đăng ký:** public key và credential ID đã ràng buộc với account; không phải bất kỳ khóa công khai do request tự gửi.

Không được cấp session vì một lần **đăng ký** passkey thành công nếu luồng còn yêu cầu **xác thực** hoặc policy phát hành riêng. Registration và authentication là hai sự kiện khác nhau, phục vụ mục đích khác nhau.

## 6. Cấp phiên một cách nhất quán: pseudo-flow độc lập ngôn ngữ

Đoạn dưới là **mã giả về chính sách**, không phải API hay triển khai cụ thể của framework. Nó cho thấy vị trí kiểm tra và **ranh giới nâng quyền**.

```text
BEGIN_LOGIN(account_identifier):
    xác định account theo quy tắc chống enumeration
    xác minh yếu tố ban đầu
    tạo auth_transaction:
        id = ngẫu nhiên khó đoán
        account_id = account cố định
        method_required = chính sách của account + tài nguyên
        initial_proof = verified
        status = PENDING_MFA
        expires_at = thời hạn ngắn
        attempts_remaining = giới hạn
    trả về khả năng hoàn tất giao dịch CHỈ với quyền pending

COMPLETE_MFA(transaction_id, authenticator_response):
    đọc giao dịch từ kho tin cậy và kiểm tra binding với phiên pending
    nếu không còn PENDING_MFA hoặc đã hết hạn: từ chối
    xác minh response với authenticator của đúng account
    kiểm tra replay, rate limits, phương thức và assurance của policy
    kiểm tra account hiện vẫn hợp lệ và hành động cấp phiên được phép
    trong một thao tác nhất quán/atomic:
        đánh dấu giao dịch đã được tiêu thụ (không thể dùng lại)
        tạo session MỚI với id ngẫu nhiên mới, account_id cố định
        ghi authentication_time, method, assurance và policy version
        đặt expiry/idle timeout phù hợp
    cấp cookie/token được phê duyệt cho đúng client/audience/scope
    nếu phát hành không thành công: không trả credential toàn quyền

ON_ANY_ERROR:
    không biến PENDING_MFA thành authenticated
    không cấp full session/access token/refresh token
    ghi sự kiện kiểm toán đã làm sạch dữ liệu nhạy cảm
```

**Cần tính nguyên tử:** Nếu hai request đồng thời nộp cùng bằng chứng, chỉ một request được phép tiêu thụ giao dịch thành công; giao dịch khác phải thất bại. Tùy thiết kế, tạo bản ghi session và cập nhật transaction cần được bảo vệ bằng transaction database hoặc cơ chế điều phối tin cậy khác. Nếu bước đẩy cookie qua mạng lỗi **sau khi session đã tạo**, hệ thống cần TTL ngắn cho session chưa sử dụng và cleanup thích hợp; không thể biến việc gửi HTTP thành một database transaction tuyệt đối.

**Không phát hành full token trước rồi “nếu OTP sai thì thu hồi”.** Khoảng thời gian trước khi thu hồi đã là cửa sổ truy cập trái phép. Nếu phải sử dụng token tạm để điều phối bước MFA, token đó phải **giới hạn rõ chỉ cho endpoint xác thực**, không có scope đọc/sửa tài nguyên người dùng.

### 6.1. Chống session fixation

Kẻ tấn công đôi khi cố khiến nạn nhân sử dụng một session ID mà kẻ tấn công đã biết. Khi từ trạng thái chưa xác thực hoặc pending chuyển sang authenticated, hệ thống phải **tạo/luân chuyển session identifier**, không giữ nguyên session ID có thể đã bị “định sẵn” trước login.

Đối với một số thiết kế, server tạo **phiên mới hoàn toàn**, chuyển đúng thông tin cần thiết như account/assurance, hủy quyền sử dụng phiên pending và bỏ những trạng thái tạm không cần giữ. Không sao chép nguyên dữ liệu phiên cũ hoặc đặc quyền do client cung cấp vào phiên mới.

### 6.2. Tránh “đã MFA” tồn tại vĩnh viễn trong trình duyệt

Biến JavaScript `mfaPassed=true`, localStorage ghi `isAdmin=true` hoặc cookie không có bảo vệ toàn vẹn không phải nguồn tin cậy. Nếu hệ thống dùng session stateless có chữ ký, phải kiểm tra chữ ký, issuer, audience, thời hạn và các claims liên quan khi sử dụng; mọi **mức bảo đảm** cũng có thời gian và ngữ cảnh, không tự tồn tại mãi.

## 7. Session cookie sau MFA: cấu hình và vòng đời

Với ứng dụng web giữ trạng thái phiên ở server, có thể cấp **session ID không thể đoán** rồi đặt vào cookie bảo vệ. Cookie chỉ là **một dạng session credential**; hệ thống phải quản lý cả vòng đời record phía server.

Ví dụ header có tính minh họa:

```http
Set-Cookie: __Host-session=<opaque-random-session-id>; Secure; HttpOnly; Path=/; SameSite=Lax
Cache-Control: no-store
```

Chuỗi `<opaque-random-session-id>` là placeholder, không phải ID dùng thật. Tiền tố `__Host-` yêu cầu cookie có `Secure`, `Path=/` và **không có thuộc tính `Domain`** ở các trình duyệt hỗ trợ; điều này giúp giới hạn cookie vào hostname đã đặt. Cần chọn `SameSite=Lax` hay `Strict` theo luồng thực tế; `SameSite=None` đòi `Secure` và có rủi ro/phụ thuộc khi dùng xuyên site.

| Kiểm soát | Mục đích | Điều cần nhớ |
|---|---|---|
| **ID ngẫu nhiên mạnh** | Khó đoán session của người khác | Không dùng account ID, timestamp hoặc chuỗi có thể dự đoán |
| **Luân chuyển ID sau MFA** | Ngăn session fixation qua ID cũ | Không biến pre-auth ID thành full-auth ID |
| **`Secure`** | Chỉ gửi cookie qua kết nối HTTPS thích hợp | Cũng cần HSTS/TLS và cấu hình reverse proxy đúng |
| **`HttpOnly`** | Hạn chế JavaScript đọc cookie | Không ngăn mọi kiểu mất phiên như malware hoặc AiTM ở đường khác |
| **`SameSite` + CSRF protection** | Hạn chế gửi cookie ngoài ý muốn giữa các site | SameSite không thay thế mọi kiểm tra CSRF/origin |
| **Cookie host-only, path hợp lý** | Giới hạn nơi cookie được gửi | Tránh `Domain` rộng không cần thiết |
| **Idle + absolute timeout** | Giới hạn thời gian hữu dụng của session | Không chỉ dựa vào thời hạn cookie trên trình duyệt |
| **Server-side revocation** | Kết thúc quyền phiên khi logout/sự cố | Có thể cần chặn refresh token/phiên IdP liên quan |
| **Session inventory/audit** | Phát hiện đăng nhập bất thường | Không ghi nguyên session ID trong log phổ thông |

### 7.1. Lúc nào session được coi là đã có MFA?

Session cần lưu **dữ liệu đã được xác minh** (ví dụ mức assurance, phương thức, `auth_time`, các lần step-up liên quan và thời hạn hiệu lực chính sách). Khi API yêu cầu hành động rủi ro cao, server phải đánh giá **mức hiện tại có còn đủ không**. Một phiên có thể đủ xem dashboard nhưng không đủ đổi email khôi phục, chuyển tiền hoặc thêm khóa xác thực mới.

Một lần **gia hạn phiên** vì người dùng còn hoạt động không được tự động kéo dài vô hạn “thời điểm vừa MFA”. Độ mới của bằng chứng xác thực và thời hạn session là **hai đồng hồ khác nhau**.

### 7.2. Cookie và CSRF sau MFA

Nếu trình duyệt tự gửi cookie theo request, hành động thay đổi dữ liệu cần có biện pháp chống **cross-site request forgery (CSRF)** phù hợp: token chống CSRF hoặc các cơ chế kiểm tra origin/site theo thiết kế, giới hạn method/Content-Type và không đổi trạng thái bằng GET tùy tiện.

MFA đã hoàn tất không ngăn một trang độc hại lừa trình duyệt gửi request có cookie tới ứng dụng thật. Đặc biệt các thao tác như **thêm authenticator, đổi recovery, cấp access token** không nên dựa vào cookie đơn thuần mà bỏ qua ranh giới CSRF/reauthentication.

## 8. Access token, ID token và refresh token sau MFA

Khi ứng dụng dùng OAuth 2.0/OpenID Connect (OIDC), phải phân biệt **ai phát hành token**, **token dành cho bên nào** và **MFA được kiểm tra ở đâu**.

| Loại | Chủ thể/đối tượng sử dụng | Bên nhận phải kiểm tra gì? | Rủi ro hay bị bỏ qua |
|---|---|---|---|
| **ID token (OIDC)** | Assertion để **client** hiểu sự kiện xác thực của người dùng | Chữ ký/issuer, audience là client, hạn sử dụng, nonce khi áp dụng, subject và các yêu cầu liên quan | Dùng ID token làm bearer token để gọi API |
| **Access token** | Trình cho **resource server/API** để được ủy quyền truy cập | Cách xác minh theo định dạng (JWT chữ ký hoặc token opaque qua cơ chế phù hợp), issuer, audience, thời hạn, scope/quyền và chủ thể | Coi token hợp lệ là được mọi quyền hoặc mặc định có MFA |
| **Refresh token** | Trình cho **authorization server** để xin access token mới | Chính sách client, thời hạn, bảo vệ chống sao chép/phát lại và quyền đã cấp | Token sống dài; làm mới liên tục mà không kiểm tra mức bảo đảm khi cần |
| **Session cookie của ứng dụng** | Trình duyệt dùng cho phiên ở một website | Session ID và trạng thái phía server, quyền, thời hạn và điều kiện step-up | Bị đánh cắp hoặc cố định trước MFA |

Một phiên đăng nhập MFA **không tự tạo quyền** cho mọi API. Authorization server cấp token cho **client, audience, scope và thời hạn đã phê duyệt**. Resource server phải kiểm tra token và quyền cần thiết theo chính sách; **không** chấp nhận token chỉ vì được gửi sau màn hình MFA.

### 8.1. Thứ tự phát hành token

Với một quy trình người dùng **bắt buộc MFA trước khi nhận quyền truy cập**, authorization server cần hoàn tất đúng chính sách xác thực rồi mới cấp:

- Authorization code/token cho luồng yêu cầu đăng nhập đã đạt mức cần thiết;
- Access token với quyền chỉ dành cho resource/server được phê duyệt;
- ID token (nếu là OIDC) chứa assertion có phạm vi và phương thức xác thực đã kiểm chứng theo hợp đồng của IdP/client;
- Refresh token **chỉ khi chính sách cho phép**, kèm bảo vệ và vòng đời riêng.

Trong OAuth Authorization Code Flow, authorization code là **credential tạm** để trao đổi tại token endpoint, không phải access token. Client phải kiểm tra các điều kiện ràng buộc và chống giả mạo như **`state`**, redirect URI hợp lệ và **PKCE** theo luồng/loại client tương ứng. Với OIDC, kiểm tra **`nonce`** khi được sử dụng và xác minh ID token theo đặc tả. Không bỏ qua kiểm tra client/token chỉ vì giao diện IdP báo MFA thành công.

### 8.2. Phương thức và mức bảo đảm trong OIDC

Một ID token có thể chứa:

- **`sub`**: định danh chủ thể theo IdP;
- **`auth_time`**: thời điểm xác thực người dùng theo quy tắc OIDC;
- **`amr`**: thông tin về phương thức đã dùng, khi nhà cung cấp hỗ trợ;
- **`acr`**: ngữ cảnh/lớp bảo đảm xác thực đã đạt, khi được hỗ trợ và có định nghĩa tin cậy;
- **`iss`, `aud`, `exp`, `iat`**: thông tin phát hành, đối tượng và thời gian liên quan.

**Không mặc định các claims `amr`/`acr` luôn hiện diện, giống nhau ở mọi nhà cung cấp hoặc chỉ cần có `amr: ["mfa"]` là đủ.** Ứng dụng phải có hợp đồng rõ về giá trị, nguồn tin cậy, mức bảo đảm và phương pháp kiểm tra. Nếu hành động cần phishing-resistant MFA, một chuỗi “mfa” chung chung có thể không đủ chứng minh điều đó.

| Dấu hiệu trong token | Ý nghĩa cần hiểu đúng |
|---|---|
| `iat` vừa mới | **Token** mới được phát hành; không nhất thiết người dùng vừa làm MFA |
| `auth_time` cũ | Xác thực có thể đã diễn ra từ lâu, dù token hiện tại còn hạn |
| `amr` có giá trị được định nghĩa rõ | Có thể mô tả phương thức thực hiện; vẫn phải xét assurance và policy |
| `acr` đạt giá trị chính sách tin cậy | Có thể sử dụng để quyết định quyền theo assurance nếu hợp đồng IdP/RP xác định rõ |
| Không có `auth_time` khi policy cần độ mới | Không thể tự suy ra từ `iat`; yêu cầu xác thực lại hoặc từ chối |

**Ví dụ:** Ứng dụng tài chính nhận ID token mới lúc 16:00 nhưng `auth_time` chỉ ra lần xác thực thực tế lúc 08:00. Nếu chuyển tiền yêu cầu xác thực lại gần thời điểm giao dịch, ứng dụng không được coi token 16:00 là bằng chứng người dùng đã MFA lại.

### 8.3. Nhận kết quả SSO: bên nhận cần kiểm tra lại điều kiện

Một ứng dụng dựa vào IdP để MFA phải xác minh token/assertion từ **IdP đã tin cậy**, dành cho **đúng client**, còn hạn, không bị tráo luồng; rồi kiểm tra thông tin assurance/freshness mà ứng dụng yêu cầu. Có thể yêu cầu IdP reauthenticate bằng các cơ chế giao thức thích hợp (ví dụ `max_age`, `prompt` hoặc yêu cầu authentication context), **nhưng phải kiểm tra kết quả trả về** chứ không coi việc chuyển hướng qua trang SSO là bằng chứng.

Đối với việc tái sử dụng SSO cookie, IdP có thể đăng nhập người dùng **mà không yêu cầu yếu tố mới**. Vì vậy cần phân biệt “ứng dụng đã có ID token hợp lệ” với “người dùng vừa hoàn tất MFA ở mức đòi hỏi”.

## 9. Refresh token không tự làm mới mức bảo đảm MFA

Refresh token thường giúp ứng dụng duy trì trải nghiệm mà không yêu cầu người dùng đăng nhập lại mỗi khi access token hết hạn. Nhưng việc **đổi refresh token lấy access token mới** là một thao tác dựa vào credential đã có, **không mặc nhiên tạo ra bằng chứng MFA mới**.

Ví dụ:

```text
09:00  Người dùng hoàn tất MFA → IdP cấp session và token
10:00  Ứng dụng dùng refresh token → access token mới
11:00  Ứng dụng tiếp tục refresh → access token mới
16:00  Người dùng yêu cầu đổi phương tiện MFA
       → policy kiểm tra thời điểm xác thực gần nhất
       → có thể yêu cầu reauthentication/step-up
```

Nếu ứng dụng chỉ nhìn **access token vừa cấp**, nó có thể bỏ qua tuổi của sự kiện xác thực ban đầu. Hãy áp dụng đồng thời **thời hạn token**, **thời hạn phiên**, **độ mới của MFA** và **thời hạn yêu cầu cho từng thao tác**.

### 9.1. Giới hạn và bảo vệ refresh token

Nên áp dụng tùy loại client và chính sách:

- Không cấp refresh token khi luồng không cần hoặc không cho phép; chỉ cấp cho client và phạm vi được duyệt.
- Bảo vệ ở nơi lưu trữ thích hợp; tránh đưa vào URL, log, repository hoặc mã nguồn tĩnh.
- Sử dụng **refresh token rotation có phát hiện reuse** hoặc **sender-constrained token** khi có hỗ trợ/phù hợp, đặc biệt với public clients theo chính sách bảo mật OAuth hiện hành.
- Có thời hạn, giới hạn phiên và cơ chế thu hồi khi logout, mất thiết bị, thay đổi credential hoặc nghi bị chiếm.
- Không cho refresh token của client A sử dụng ở client B hoặc gọi API trực tiếp như access token.

**Lưu ý về thu hồi:** Access token tự chứa dưới dạng JWT có thể còn hợp lệ cho tới khi hết hạn nếu resource server không kiểm tra trạng thái thu hồi hoặc có cơ chế khác. Việc thu hồi refresh token ngăn phát token tiếp theo, nhưng **không bảo đảm mọi access token đã cấp lập tức vô hiệu hóa**.

## 10. Khi nào cần xác thực lại hoặc step-up?

MFA ở lúc đăng nhập không có nghĩa mọi hành động trong phiên đều được coi là đã xác thực **đủ mới**. Các hành động nhạy cảm có thể cần assurance cao hơn hoặc một lần xác minh gần thời điểm thực hiện.

| Hành động | Có thể cần gì? | Vì sao? |
|---|---|---|
| Xem dashboard thông thường | Phiên đã xác thực, chưa hết hạn, có quyền xem | Rủi ro thường thấp hơn |
| Đổi mật khẩu, email khôi phục, thêm passkey | Reauthentication/step-up phù hợp với giá trị tài khoản | Ngăn người chiếm session tạo đường truy cập lâu dài |
| Cấp quyền quản trị, tạo API token phạm vi rộng | MFA chống phishing hoặc mức bảo đảm cao hơn theo policy, audit | Giảm nguy cơ leo thang đặc quyền |
| Chuyển tiền hoặc xác nhận giao dịch lớn | Kiểm tra ngữ cảnh, xác thực lại và khi phù hợp **ràng buộc phê duyệt với giao dịch** | “Đã đăng nhập MFA” không chứng minh chấp thuận số tiền/người nhận cụ thể |
| Truy cập từ thiết bị/đường mạng rủi ro bất thường | Kiểm tra bổ sung, hạn chế phiên hoặc từ chối | Rủi ro thay đổi theo ngữ cảnh |
| Khôi phục khi mất toàn bộ authenticator | Quy trình recovery độc lập và được kiểm soát | Không thể dùng cookie cũ hay email yếu để mặc nhiên bỏ qua MFA |

**Step-up phải làm thay đổi quyết định theo chính sách**, không chỉ mở một modal yêu cầu bấm “Đồng ý”. Bằng chứng phải gắn với **đúng người dùng, phiên/yêu cầu, mức bảo đảm và hành động**; sau khi thành công server cập nhật trạng thái assurance hoặc cấp credential mới có hạn phù hợp.

Nếu thực hiện step-up cho quyền cao, nên **luân chuyển session ID hoặc phát hành credential mới được bảo vệ** khi cần thiết để ngăn fixation, và không để phiên có quyền cao tồn tại vô hạn. Các hành động đã phê duyệt có thể phải gắn với **đúng giao dịch** thay vì chỉ cho phép mọi hành động nhạy cảm sau một lần xác thực.

## 11. Mô hình đe dọa ở ranh giới phát hành session/token

| Kịch bản | Lỗi thiết kế bị lợi dụng | Phòng vệ tương ứng |
|---|---|---|
| **MFA bypass** | API đã mở quyền sau khi password đúng, trước OTP | Quyền pending tối thiểu; kiểm tra hoàn tất MFA ở server |
| **Session fixation** | Nâng pre-auth session ID cũ thành full session mà không luân chuyển | Tạo ID mới ở ranh giới xác thực, hủy/giới hạn ID cũ |
| **OTP replay** | Cho cùng mã/challenge kích hoạt nhiều phiên | Chống phát lại theo account/transaction, cập nhật nguyên tử |
| **Tráo giao dịch** | OTP từ tab/tài khoản A dùng cho tài khoản B | Transaction binding tới account cố định và request cụ thể |
| **Phishing/AiTM** | Mã TOTP được chuyển tiếp tới IdP thật khi còn hạn | Ưu tiên WebAuthn/FIDO2 chống phishing; theo dõi phiên và rủi ro |
| **MFA fatigue** | Push được chấp thuận do nhầm lẫn hoặc quấy rối | Xác minh đúng challenge, hạn chế push, phương thức chống phishing |
| **Token substitution** | Client/API nhận token dành cho ứng dụng khác | Kiểm tra issuer, audience, client, chữ ký và mục đích |
| **MFA downgrade** | Luồng fallback yếu vẫn được cấp quyền như MFA mạnh | Gắn assurance với thực tế xác thực; áp chính sách cho mọi đường vào |
| **Chiếm session sau MFA** | Bearer cookie/token bị lộ và dùng lại | Bảo vệ token, timeout, kiểm tra nguy cơ, thu hồi phiên |
| **CSRF ở thao tác nhạy cảm** | Trình duyệt tự gửi cookie, server không kiểm tra ý định | CSRF/origin protection, xác thực lại cho thay đổi quan trọng |
| **Race condition** | Hai lần hoàn tất cùng pending transaction cùng được chấp nhận | Trạng thái và tiêu thụ giao dịch nguyên tử |
| **Lỗi thành công một phần** | MFA backend lỗi nhưng hệ thống vẫn phát full token | Fail closed; không cấp quyền nếu không xác minh được điều kiện |

### 11.1. MFA chống phishing và session bị trộm là hai mối đe dọa khác nhau

WebAuthn kiểm tra **origin/RP ID** giúp ngăn kẻ tấn công lừa người dùng tạo bằng chứng dùng được tại một tên miền khác. Nhưng session cookie do ứng dụng cấp **sau khi xác thực** là credential riêng. Một cookie bị trộm qua malware, lỗ hổng ứng dụng hoặc đường khác vẫn có thể bị lợi dụng nếu không có cơ chế ràng buộc/thu hồi phù hợp.

Do đó câu “Chúng tôi dùng passkey nên không cần bảo vệ cookie” là sai. Tương tự, cookie được đánh dấu `HttpOnly` không phải bảo đảm tuyệt đối rằng session không thể bị đánh cắp bằng cách khác.

### 11.2. Kiểm soát tài khoản đã được xác thực nhưng vừa bị thu hồi

Trong khi người dùng đang nhập OTP, quản trị viên có thể khóa tài khoản hoặc thu hồi credential. Bước phát hành phải **kiểm tra trạng thái account/policy tại thời điểm commit** hoặc có cơ chế nhất quán tương đương, không dựa hoàn toàn vào trạng thái chụp từ khi bắt đầu.

Nếu một authenticator bị gỡ giữa chừng, bằng chứng từ authenticator đó không nên tiếp tục được chấp nhận như thể nó vẫn được đăng ký. Với hệ thống phân tán, cần xác định cơ chế đồng bộ trạng thái, hạn cache và hành vi khi nguồn chính không khả dụng.

## 12. Ba kịch bản triển khai thực tế

### Kịch bản A — Cổng khách hàng dùng password + TOTP

**Luồng mong muốn:**

1. Khách hàng nhập username/password qua HTTPS. Backend xác minh password rồi chỉ cấp **giao dịch `PENDING_MFA`** có hạn ngắn.
2. Trang yêu cầu mã TOTP; mã được xác minh bằng seed của **đúng khách hàng đã được cố định** trong giao dịch.
3. Backend kiểm tra hết hạn, số lượt thử, chống phát lại và chính sách; tài khoản không bị khóa.
4. Backend tiêu thụ giao dịch một lần, **tạo session ID mới**, lưu `auth_time`/assurance, đặt cookie `Secure; HttpOnly; SameSite` theo cấu hình và quyền hạn thích hợp.
5. Trang cá nhân chỉ mở sau khi session mới đã được kiểm tra. Một lần đăng nhập từ trình duyệt khác là **giao dịch riêng**.

**Kiểm tra lỗi có chủ đích trong lab:** thử vào API hồ sơ bằng cookie pending, dùng lại cùng mã/transaction, thay account ID trên form, giữ pre-auth cookie rồi đăng nhập lại, hoặc gửi hai yêu cầu hoàn tất cùng lúc. Kết quả đúng là **không mở quyền trước MFA**, không đổi tài khoản đích và không có hai lần commit từ một giao dịch.

### Kịch bản B — Ứng dụng doanh nghiệp dùng SSO/OIDC

**Bối cảnh:** Nhân viên đã đăng nhập IdP từ sáng và mở ứng dụng quản trị lúc chiều. Ứng dụng cần mức xác thực cao cho chức năng cấp quyền.

Ứng dụng gửi yêu cầu xác thực qua một luồng OIDC được bảo vệ đúng cách, yêu cầu mức assurance/reauthentication phù hợp nếu cần. Khi trở về, nó phải xác minh **state, code/PKCE, ID token, issuer, audience, nonce khi áp dụng và dữ liệu assurance/freshness đáng tin**. Nếu IdP chỉ tái dùng SSO cookie và không đạt yêu cầu, ứng dụng phải **yêu cầu step-up hoặc từ chối chức năng**, không tự đặt `mfa=true` trong session chỉ vì có redirect qua IdP.

**Kết quả:** Nhân viên có thể xem nội dung thường bằng session hợp lệ, nhưng chức năng cấp quyền chỉ mở khi assurance/độ mới đáp ứng policy của riêng chức năng đó. Access token gọi API phải đúng audience/scope được cho phép; ID token không được sử dụng như access token.

### Kịch bản C — Nghi chiếm phiên sau khi MFA thành công

**Bối cảnh:** IdP báo MFA thành công lúc 09:00. Lúc 09:08 có request bất thường dùng session đã cấp, từ thiết bị/đường truy cập không được nhận diện.

Không được kết luận ngay rằng thuật toán TOTP hay WebAuthn đã bị phá. Nguồn gốc có thể là **chiếm session**, endpoint bị nhiễm mã độc, phishing relay hoặc log ngữ cảnh không chính xác. Nhóm phụ trách nên đối chiếu **sign-in, MFA, session issuance, refresh/reuse và hành động sau đăng nhập**.

Khi có đủ tín hiệu theo chính sách, thu hồi phiên/refresh token, kiểm tra thay đổi credential hoặc authenticator mới, bảo vệ thiết bị và thông báo người dùng. **Đổi mật khẩu không mặc định hủy mọi cookie đã cấp**; cần thực thi cơ chế thu hồi riêng của hệ thống.

## 13. Thu hồi, hết hạn và giám sát phiên/token

Phát hành thành công mới là **đầu vòng đời**. Sau đó hệ thống cần giới hạn khả năng sử dụng và thu hồi khi trạng thái rủi ro thay đổi.

### 13.1. Những lý do kết thúc hoặc hạ quyền phiên

- Người dùng logout, khóa tài khoản hoặc yêu cầu đăng xuất khỏi mọi thiết bị.
- Phát hiện credential, authenticator, cookie hoặc refresh token nghi bị lộ.
- Thay đổi quyền/nhóm làm session hiện tại không còn được sử dụng chức năng cũ.
- Hết **absolute lifetime**, **idle timeout** hoặc cửa sổ cho phép của MFA/step-up.
- Thiết bị bị mất, session từ endpoint bị xâm phạm, hoặc chính sách rủi ro yêu cầu reauthenticate.

Thu hồi phiên ở ứng dụng và thu hồi phiên ở IdP có thể là **hai thao tác khác nhau**, nhất là trong SSO. Logout một ứng dụng không luôn làm session của các ứng dụng khác tại IdP hết hiệu lực. Khi xử lý sự cố, cần xác định đúng từng loại credential đang còn được chấp nhận.

### 13.2. Những gì nên ghi trong audit log

Nên ghi ở mức phù hợp với quyền riêng tư và chính sách: account ID đã được bảo vệ, ID giao dịch không nhạy cảm, phương thức/assurance được kiểm chứng, thời điểm phát hành, client/audience, trạng thái thành công/thất bại, sự kiện step-up/refresh/revoke và tín hiệu rủi ro cần thiết.

**Không ghi** mật khẩu, seed OTP, mã OTP đang hiệu lực, authorization code, access/refresh token dạng rõ, session cookie hoặc private key vào log, ticket hỗ trợ hay công cụ phân tích. Để liên hệ sự kiện, dùng **định danh sự kiện** hoặc giá trị tham chiếu một chiều/đã che phù hợp, không sử dụng bearer token thật làm khóa theo dõi.

### 13.3. Phát hiện lỗi chính sách

Theo dõi những mẫu bất thường:

- Nhiều full sessions xuất hiện từ **một** pending transaction.
- API nhạy cảm được truy cập bằng phiên chỉ mới hoàn tất password.
- Tăng số lần TOTP thất bại hoặc push bị từ chối trước khi cấp session.
- Token được chấp nhận khi audience/scope không khớp kỳ vọng.
- Hoạt động quản trị xảy ra từ phiên có `auth_time` cũ hơn chính sách cho phép.
- Session tiếp tục hoạt động sau sự kiện thu hồi hoặc sau khi khóa tài khoản.

Cần phân biệt **tín hiệu** với **bằng chứng xác nhận xâm nhập**. VPN, thiết bị mới và đồng hồ lệch có thể tạo false positive; quyết định từ chối/thu hồi phải dựa trên chính sách và nhiều nguồn dữ liệu.

## 14. Các lỗi triển khai hay gặp

| Hiện tượng | Nguyên nhân có thể | Cách kiểm tra hoặc sửa |
|---|---|---|
| Vào được dashboard trước OTP | Cookie/token có quyền đầy đủ được cấp sau password | Tách pending và full-auth; kiểm tra mọi API phía server |
| OTP đúng nhưng tạo nhiều phiên | Transaction không tiêu thụ nguyên tử | Khóa/transaction hoặc compare-and-set tin cậy |
| Sau MFA vẫn giữ nguyên session ID | Không luân chuyển session ở ranh giới xác thực | Tạo ID mới, chấm dứt quyền ID trước xác thực |
| API chấp nhận ID token | Không phân biệt mục đích OAuth/OIDC token | Kiểm tra token loại phù hợp và audience của resource |
| Refresh token cấp quyền khi MFA đã quá cũ | Dựa vào `iat` của token mới | Xét `auth_time` và reauthentication policy |
| Nhấn Back sau lỗi OTP vẫn truy cập được | Frontend giữ cờ `mfaPassed` | Quyết định auth/authorization bắt buộc ở backend |
| SSO redirect xong là coi như MFA | Không kiểm tra IdP assurance/freshness | Xác minh assertion và yêu cầu step-up thực sự |
| Thao tác đổi MFA bị CSRF | Tin cookie gửi tự động mà không kiểm tra yêu cầu | CSRF/origin protection và reauth theo policy |
| Logout nhưng access token còn dùng được | Token JWT còn hạn và không có cơ chế thu hồi | TTL phù hợp, revocation/introspection hoặc chặn theo chính sách |
| MFA service lỗi mà tài khoản vẫn được cấp token | Cấu hình fail-open | Fail closed cho quyền cần MFA; thiết kế recovery riêng |
| Dùng TOTP qua trang giả vẫn bị chiếm tài khoản | OTP có thể chuyển tiếp thời gian thực | Ưu tiên FIDO2/WebAuthn phishing-resistant và bảo vệ session |

## 15. Bài tập tình huống có hướng giải

### Bài 1 — Cookie đã được cấp sau mật khẩu

**Đề:** Ứng dụng tạo cookie đầy đủ ngay sau khi kiểm tra password, sau đó hiển thị form TOTP. API chỉ kiểm tra có cookie hợp lệ.

**Đáp án:** Sai ranh giới cấp quyền: người dùng chưa hoàn tất MFA vẫn có thể gọi API. Phải dùng **giao dịch pending bị giới hạn**, xác minh OTP phía server rồi mới cấp session có quyền đầy đủ.

### Bài 2 — Cùng mã OTP được dùng hai lần

**Đề:** Hai request đồng thời gửi cùng mã TOTP cho một giao dịch. Cả hai đều nhận session mới.

**Đáp án:** Phải kiểm soát **replay** và **transaction consumption** nguyên tử. Bước thời gian/mã đã chấp nhận và trạng thái hoàn tất giao dịch cần được cập nhật nhất quán; chỉ một request có thể thành công.

### Bài 3 — Hai tab, hai tài khoản

**Đề:** Người dùng mở tab A đăng nhập tài khoản Mai, tab B đăng nhập tài khoản Lan; client gửi `account_id=Lan` khi nộp mã của Mai.

**Đáp án:** Account ID dùng để phát session phải lấy từ **giao dịch đã ràng buộc phía server**, không lấy từ form. Bằng chứng không khớp giao dịch bị từ chối, không có session Lan nào được cấp.

### Bài 4 — Mở khóa FIDO2 bằng một cú chạm

**Đề:** Chính sách yêu cầu multi-factor cryptographic authenticator, nhưng website chỉ kiểm tra chữ ký WebAuthn và UP, không kiểm tra UV.

**Đáp án:** Việc kiểm tra chữ ký và UP chưa đủ chứng minh có **xác minh người dùng cục bộ** khi policy yêu cầu. Verifier phải yêu cầu/kiểm tra UV và đặc tính bảo đảm phù hợp; không suy từ việc khóa có nút chạm.

### Bài 5 — ID token dùng để gọi API

**Đề:** API nhận bất kỳ token JWT có chữ ký từ IdP và `sub` hợp lệ, kể cả ID token gửi cho một client khác.

**Đáp án:** API phải xác minh **đúng loại/đích token**, issuer, audience, thời hạn, scope/quyền và ràng buộc cần thiết. ID token dành cho client OIDC không thay access token; chữ ký hợp lệ chưa đủ.

### Bài 6 — Token mới, MFA cũ

**Đề:** Refresh token tạo access token mới lúc 17:00; lần MFA cuối là 08:00. Quy trình đổi email khôi phục chỉ yêu cầu `iat` cách hiện tại chưa lâu.

**Đáp án:** `iat` phản ánh thời điểm **phát hành token**, không phải thời điểm xác thực người dùng. Kiểm tra `auth_time`/thông tin assurance tin cậy và yêu cầu step-up nếu chính sách đòi bằng chứng mới hơn.

### Bài 7 — Logout nhưng token vẫn sống

**Đề:** Người dùng logout, trình duyệt xóa cookie. Một access token đã bị sao chép trước đó vẫn gọi API được.

**Đáp án:** Xóa cookie ở client không tự thu hồi mọi bearer access token. Cần chính sách **thời hạn, revocation/introspection hoặc cơ chế chặn phù hợp** và xử lý refresh token, IdP/app sessions theo phạm vi sự cố.

### Bài 8 — Dịch vụ MFA không phản hồi

**Đề:** Password đúng nhưng verifier OTP mất kết nối. Một đề xuất là cấp full session trong 10 phút để không gián đoạn người dùng.

**Đáp án:** Không được cấp quyền cần MFA khi **chưa có bằng chứng hợp lệ**. Fail closed, thông báo sự cố hoặc chuyển sang **phương tiện/đường khôi phục được phê duyệt**; không biến lỗi hạ tầng thành đường bypass.

## 16. Checklist trước khi phát hành session hoặc token

- [ ] Đã phân biệt **pending authentication**, **MFA verified**, **full session issued** và **step-up**.
- [ ] Mọi API dữ liệu/quản trị kiểm tra quyền phía server, không dựa vào trạng thái UI.
- [ ] Bằng chứng MFA được xác minh với **đúng account, authenticator, giao dịch, phương thức và policy**.
- [ ] Có giới hạn thử, hết hạn, chống phát lại và xử lý transaction một lần/atomic.
- [ ] Đã kiểm tra đúng **mức bảo đảm và điều kiện rủi ro**; không đếm số màn hình thành số yếu tố.
- [ ] Khi dùng WebAuthn, kiểm tra **challenge, origin, RP ID, chữ ký, UP/UV** theo yêu cầu.
- [ ] Khi dùng OTP/push, kiểm tra đúng transaction, hạn, số lần thử và xử lý phishing/replay theo mô hình rủi ro.
- [ ] Chưa cấp full session/token khi MFA còn chờ hoặc verifier bị lỗi.
- [ ] Tạo/luân chuyển **session ID ngẫu nhiên mới** khi nâng trạng thái xác thực; vô hiệu quyền phiên pending.
- [ ] Cookie có **Secure, HttpOnly, SameSite, phạm vi host/path phù hợp**, kèm TLS và chống CSRF.
- [ ] Session có **idle/absolute timeout**, độ mới của MFA được quản lý riêng và khả năng thu hồi.
- [ ] Access token được cấp cho **đúng audience, scope, quyền và client**, không nhầm với ID token.
- [ ] Với OIDC/SSO, kiểm tra **issuer, audience, chữ ký, nonce/state/PKCE theo luồng**, assurance và `auth_time` khi policy đòi hỏi.
- [ ] Refresh token không bị coi là một lần MFA mới; có thời hạn/rotation hoặc bảo vệ tương ứng và kế hoạch thu hồi.
- [ ] Thao tác nhạy cảm có **reauthentication/step-up** và khi cần xác nhận gắn với giao dịch.
- [ ] Khi logout, khóa tài khoản, mất thiết bị hoặc nghi chiếm phiên, biết **credential/phiên nào cần thu hồi**.
- [ ] Log/audit đủ để điều tra nhưng không chứa password, OTP, private key, session cookie hoặc bearer token thật.
- [ ] Đã kiểm thử các trường hợp âm: bỏ qua OTP, sai tài khoản, dùng lại mã, hai request đồng thời, token sai audience, phiên cũ và IdP mất kết nối.

## 17. Tài liệu tham khảo và tổng kết

- [NIST SP 800-63B — Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html): yếu tố xác thực, quản lý authenticator, mức bảo đảm, reauthentication và session.
- [OWASP — Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html): thiết kế đăng nhập, reauthentication và xử lý lỗi.
- [OWASP — Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html): xác minh MFA, phương thức, các đường vượt và khôi phục.
- [OWASP — Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html): session ID, cookie, fixation, timeout và vòng đời phiên.
- [OWASP — Cross-Site Request Forgery Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html): bảo vệ request sử dụng cookie.
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html): ID token, claims `auth_time`/`acr`/`amr`, nonce và xác minh kết quả đăng nhập.
- [OAuth 2.0 Security Best Current Practice — RFC 9700](https://www.rfc-editor.org/rfc/rfc9700): bảo vệ authorization code, client, refresh token và rủi ro OAuth.
- [OAuth 2.0 Token Introspection — RFC 7662](https://www.rfc-editor.org/rfc/rfc7662) và [Token Revocation — RFC 7009](https://www.rfc-editor.org/rfc/rfc7009): cơ chế hỗ trợ kiểm tra/thu hồi trạng thái token theo thiết kế.
- [W3C — Web Authentication (WebAuthn)](https://www.w3.org/TR/webauthn-3/): challenge, RP ID/origin, chữ ký và UP/UV.

Tài liệu chuẩn có thể thay đổi theo phiên bản; khi triển khai một nhà cung cấp IdP, OAuth server hoặc framework cụ thể, cần đối chiếu **đặc tả và hướng dẫn của chính phiên bản đang dùng**, nhất là ý nghĩa `acr`/`amr`, token lifetime và khả năng thu hồi.

**Kết luận:** MFA không kết thúc an toàn chỉ vì màn hình hiển thị “thành công”. **Chỉ cấp phiên và token đầy đủ sau khi phía server xác minh chính xác danh tính, bằng chứng MFA, ngữ cảnh giao dịch, mức bảo đảm, rủi ro và quyền đích.** Sau đó phải phát hành credential mới an toàn, kiểm soát phiên/token, yêu cầu step-up khi cần và có khả năng thu hồi. Đây là ranh giới quyết định liệu MFA thực sự bảo vệ tài khoản hay chỉ là một bước giao diện có thể bị vượt qua.
