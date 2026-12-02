# Gắn giao dịch đăng ký với tài khoản, phương tiện và mục đích cụ thể

**Đăng ký yếu tố xác thực (*authenticator enrollment/binding*)** là quá trình thiết lập mối liên kết giữa **một tài khoản** và **một phương tiện xác thực** (authenticator), để phương tiện đó có thể tạo bằng chứng trong các lần xác thực sau. Đây là thao tác có rủi ro cao: nếu kẻ tấn công gắn được authenticator của mình vào tài khoản nạn nhân, những lần xác thực tiếp theo có thể trở thành cách chiếm quyền hợp lệ trên danh nghĩa.

Không đủ để hiển thị mã QR, yêu cầu người dùng nhấn “Thêm thiết bị” rồi lưu một credential mới. Hệ thống phải bảo đảm **đăng ký cho đúng tài khoản, đúng authenticator, đúng mục đích, trong đúng phiên và đúng thời hạn**. Mỗi yêu cầu phải có trạng thái, bằng chứng và điều kiện kích hoạt được kiểm soát từ phía bộ xác minh (*verifier*).

Bài thuộc chương **Đăng ký và vòng đời yếu tố** của mô-đun bảo mật **xác thực đa yếu tố (MFA)**. Nội dung mô tả các nguyên tắc chung áp dụng cho TOTP, WebAuthn/FIDO2, khóa phần cứng và ứng dụng phê duyệt qua push; không phụ thuộc ngôn ngữ lập trình hoặc nền tảng cụ thể.

## 1. Cần ràng buộc những gì?

Một giao dịch đăng ký an toàn phải có ít nhất các liên kết sau:

| Liên kết | Ý nghĩa | Rủi ro nếu thiếu |
| --- | --- | --- |
| **Tài khoản (account binding)** | Credential mới được gắn vào **tài khoản mục tiêu đã được xác định ở phía server**. | Credential được thêm vào tài khoản khác do đổi phiên, sửa request hoặc nhầm định danh. |
| **Authenticator (authenticator binding)** | Thiết bị/ứng dụng/khóa thực sự chứng minh đang kiểm soát credential sẽ được đăng ký. | Attacker tự cung cấp device ID, push token hoặc khóa công khai của mình mà chưa được kiểm chứng. |
| **Mục đích (purpose binding)** | Yêu cầu chỉ dành cho **thêm yếu tố**, **thay yếu tố**, **khôi phục** hoặc một tác vụ cụ thể. | Một challenge dùng cho đăng nhập bị sử dụng để đăng ký, hoặc một quyền recovery bị biến thành quyền quản trị. |
| **Phiên và người khởi tạo (session/initiator binding)** | Yêu cầu được tạo từ một phiên có quyền thao tác với tài khoản đó. | Một trình duyệt hoặc phiên khác dùng lại enrollment token để thêm thiết bị. |
| **Thời hạn và tính dùng một lần** | Challenge/token đăng ký còn hạn, chưa bị hoàn tất hoặc hủy. | Replay sau khi đăng ký xong, tái sử dụng link/QR bị lộ. |
| **Chính sách mức bảo đảm** | Người dùng đã xác thực lại hoặc đạt mức kiểm tra cần thiết để thêm một yếu tố mới. | Người chỉ biết mật khẩu bị lộ có thể tự thêm yếu tố thứ hai. |

**Ba ràng buộc trung tâm** của bài là **tài khoản – phương tiện – mục đích**. Những ràng buộc còn lại là điều kiện giúp chúng không bị đánh tráo giữa các phiên hoặc thời điểm.

### Phân biệt ba định danh

- **Account ID:** định danh tài khoản nội bộ, ổn định ở phía dịch vụ; không nên lấy từ một tham số tùy ý do trình duyệt gửi rồi tin ngay.
- **Enrollment transaction ID:** định danh **một lần yêu cầu đăng ký**, có thời hạn và trạng thái; không đồng nghĩa với credential đã được kích hoạt.
- **Credential ID:** định danh của authenticator/credential sau khi đăng ký, được dùng để tìm khóa công khai, TOTP seed hoặc metadata cần cho xác minh.

Ví dụ cùng tài khoản `account-17` có thể đăng ký hai khóa FIDO2 là `credential-A` và `credential-B` qua **hai enrollment transactions khác nhau**. Không dùng một định danh thiết bị mơ hồ thay thế tất cả ba loại định danh này.

## 2. Mô hình chức năng và ranh giới tin cậy

```mermaid
flowchart TD
    U["Chủ tài khoản"] --> C["Client / trình duyệt đang có phiên"]
    C --> I["IdP / Account Service"]
    I --> P["Enrollment Policy / Step-up"]
    P --> T["Enrollment Transaction Store"]
    I --> V["MFA Verifier"]
    V <--> T
    V <--> R["Credential Registry"]
    C <--> A["Authenticator mới<br/>TOTP / FIDO2 / Push"]
    A -. "Bằng chứng sở hữu, đăng ký<br/>qua luồng được bảo vệ" .-> V
    V --> I
    I --> N["Audit & thông báo bảo mật"]
```

Các chức năng có thể nằm chung hệ thống hoặc tách thành nhiều dịch vụ. Quan trọng là **ai có quyền quyết định**:

1. **Account service/IdP** xác định tài khoản và phiên hiện tại có quyền yêu cầu đăng ký hay không.
2. **Policy engine** yêu cầu xác thực lại (*reauthentication/step-up*) dựa trên quyền và mức rủi ro.
3. **Enrollment service/verifier** phát challenge, kiểm bằng chứng từ authenticator và quản lý trạng thái.
4. **Credential registry** chỉ lưu credential ở trạng thái **active** sau khi toàn bộ điều kiện đã đạt.
5. **Ứng dụng (Relying Party – RP)** có thể ủy thác đăng ký cho IdP, nhưng phải hiểu kết quả và quyền truy cập liên quan.

**Client không phải nguồn tin cậy tuyệt đối.** Tham số account ID, nút “Đã xác minh” hoặc một payload JSON khai báo `verified=true` không thể thay thế quyết định ở phía server.

## 3. Vì sao đăng ký yếu tố là thao tác nhạy cảm?

Một lần đăng nhập bình thường dùng **credential đã tin cậy** để chứng minh danh tính. Ngược lại, đăng ký yếu tố là hành động **tạo một con đường xác thực mới cho tương lai**.

### Đường tấn công điển hình

```mermaid
flowchart LR
    A["Kẻ tấn công biết mật khẩu nạn nhân"] --> B["Đăng nhập đạt yếu tố đầu"]
    B --> C{"Thêm yếu tố mới<br/>có cần xác thực lại mạnh?"}
    C -->|Không| D["Attacker đăng ký authenticator của mình"]
    D --> E["Credential mới được kích hoạt"]
    E --> F["Attacker có thể xác thực về sau"]
    C -->|Có| G["Chặn khi thiếu bằng chứng được phép"]
```

Ngay cả hệ thống yêu cầu MFA cho đăng nhập vẫn có thể thất bại nếu **trang quản lý yếu tố**, **API thêm thiết bị**, hoặc **đường khôi phục khi mất máy** cho phép bỏ qua yêu cầu đó.

Vì vậy, cần phân biệt:

- **Authentication:** chứng minh danh tính để tạo hoặc nâng mức phiên.
- **Enrollment:** đăng ký một authenticator mới cho danh tính đã được kiểm tra.
- **Replacement:** thay một phương tiện đang có, thường kèm thu hồi phương tiện cũ.
- **Recovery:** lấy lại khả năng xác thực khi không còn dùng được phương tiện đã đăng ký.
- **Authorization:** quyết định ai được quyền thực hiện thao tác đăng ký hoặc thay yếu tố cho tài khoản nào.

Các hành động này có thể dùng chung một số giao diện nhưng **không được dùng chung quyền hoặc challenge một cách mặc nhiên**.

## 4. Cấu trúc của một enrollment transaction

Giao dịch đăng ký nên được quản lý **tại server** với một bản ghi bền vững hoặc trạng thái tương đương.

| Trường logic | Công dụng |
| --- | --- |
| `transaction_id` | Định danh ngẫu nhiên, khó đoán cho một giao dịch đăng ký. |
| `account_id` | Tài khoản đã được xác định từ phiên/ủy quyền ở phía server. |
| `initiator_session_id` | Ràng buộc với phiên khởi tạo; xử lý hợp lý khi phiên hết hạn hoặc bị thu hồi. |
| `purpose` | Ví dụ `ADD_AUTHENTICATOR`, `REPLACE_AUTHENTICATOR` hoặc `RECOVERY_ENROLLMENT`. |
| `authenticator_type` | Ví dụ `WEBAUTHN`, `TOTP`, `PUSH`; không tự thay giữa chừng. |
| `challenge` hoặc `nonce` | Giá trị ngẫu nhiên mật mã cho phép thử phù hợp với phương thức. |
| `created_at`, `expires_at` | Giới hạn thời gian cho toàn bộ quy trình. |
| `required_assurance` | Chính sách về độ mới xác thực, phương thức đã sử dụng, UV hoặc phê duyệt bổ sung. |
| `proposed_credential` | Khóa công khai/seed metadata đang chờ kiểm chứng, **chưa được dùng đăng nhập**. |
| `status` | Trạng thái `PENDING`, `VERIFIED`, `ACTIVE`, `EXPIRED`, `CANCELLED` hoặc `FAILED`. |
| `attempt_count` | Giới hạn đoán mã, thử ghép thiết bị và lạm dụng yêu cầu. |
| `audit_context` | Metadata tối thiểu để điều tra: initiator, thời điểm, kết quả, phương thức. |

Đây là **mô hình dữ liệu minh họa**, không phải schema bắt buộc của NIST/WebAuthn. Không lưu plaintext của secret, OTP, session token hoặc dữ liệu sinh trắc trong audit.

### Hai nguyên tắc quyết định

**Không để client chọn lại tài khoản lúc hoàn tất.** Nếu account đã được cố định tại thời điểm tạo transaction, server không được đổi chủ sở hữu credential chỉ vì payload hoàn tất chứa một `account_id` khác.

**Không đổi mục đích khi chuyển bước.** Giao dịch tạo để thêm TOTP không được sử dụng để thay passkey quản trị; giao dịch recovery có quyền hạn chế không được tự nâng thành một lần đăng nhập đặc quyền.

## 5. Vòng đời giao dịch: từ yêu cầu đến kích hoạt

```mermaid
stateDiagram-v2
    [*] --> PENDING: Tạo giao dịch sau kiểm tra quyền
    PENDING --> PROOF_RECEIVED: Nhận bằng chứng từ authenticator
    PROOF_RECEIVED --> VERIFIED: Kiểm chứng thành công
    PROOF_RECEIVED --> PENDING: Bằng chứng sai, còn lượt thử
    PENDING --> FAILED: Quá giới hạn thử
    PROOF_RECEIVED --> FAILED: Quá giới hạn hoặc vi phạm policy
    PENDING --> EXPIRED: Hết hạn
    PROOF_RECEIVED --> EXPIRED: Hết hạn
    PENDING --> CANCELLED: Người dùng hủy / phiên bị thu hồi
    VERIFIED --> ACTIVE: Ghi credential nguyên tử và đóng transaction
    VERIFIED --> CANCELLED: Không còn đủ điều kiện kích hoạt
    ACTIVE --> [*]
    FAILED --> [*]
    EXPIRED --> [*]
    CANCELLED --> [*]
```

Sơ đồ mô tả trạng thái logic. Việc kích hoạt credential và đánh dấu giao dịch đã tiêu thụ phải **nhất quán và chống đồng thời**; không được để hai request hoàn tất tạo hai credential ngoài ý định hoặc cùng sử dụng một enrollment token.

### Quy trình chuẩn

1. **Khởi tạo:** chủ tài khoản yêu cầu thêm một phương thức trong phiên hợp lệ; service tự xác định account ID.
2. **Kiểm tra quyền:** xác định có được phép thêm yếu tố hay không; yêu cầu reauthentication/step-up nếu cần.
3. **Tạo transaction:** ghi account, purpose, loại authenticator, challenge, TTL và trạng thái `PENDING`.
4. **Provision/challenge:** cung cấp dữ liệu cần thiết cho authenticator qua kênh an toàn, không cấp quyền đăng nhập cho credential đang chờ.
5. **Thu bằng chứng:** nhận OTP chứng minh sở hữu seed hoặc phản hồi WebAuthn/thiết bị có thể kiểm chứng.
6. **Verify:** kiểm tra account, purpose, challenge, trạng thái, số lần thử, quyền của phiên và yêu cầu phương thức.
7. **Kích hoạt nguyên tử:** tạo credential active đúng tài khoản, tiêu thụ transaction, ngăn replay.
8. **Hậu kiểm:** gửi thông báo bảo mật, ghi audit, hướng dẫn phương thức dự phòng và xử lý mọi phiên đăng ký chưa hoàn tất.

**Không kích hoạt credential chỉ vì màn hình provisioning đã được mở** hoặc hệ thống push báo đã gửi thông báo.

## 6. Ràng buộc theo từng phương thức

Các giao dịch đều cần account/purpose binding, nhưng **bằng chứng sở hữu authenticator khác nhau** theo công nghệ.

### 6.1. Đăng ký TOTP

Đối với TOTP (RFC 6238), verifier tạo một **seed bí mật** mới cho đúng tài khoản và transaction; ứng dụng xác thực nhập seed bằng QR hoặc provisioning URI.

```text
Server tạo transaction:
  account       = account-17
  purpose       = ADD_TOTP
  transaction   = enroll-opaque-01
  seed          = secret ngẫu nhiên chỉ dùng cho credential đang chờ
  expires_at    = thời hạn ngắn theo policy
  state         = PENDING

Người dùng quét mã QR vào authenticator
          |
Người dùng nhập mã TOTP đang hiển thị
          |
Verifier kiểm mã, hạn giao dịch và giới hạn thử
          |
Đúng --> ghi credential active, đóng transaction
Sai  --> không kích hoạt; giới hạn số lần thử
```

**Những yêu cầu không được bỏ qua:**

- Seed được tạo từ nguồn ngẫu nhiên mật mã, **riêng cho credential**; không tái sử dụng seed giữa tài khoản hoặc các giao dịch thất bại.
- QR/provisioning URI **chứa seed nhạy cảm**. Hạn chế hiển thị, không đẩy vào analytics, log, ticket hoặc URL bị lưu lịch sử ngoài ý định.
- Mã thử phải được xác minh với **seed của chính transaction đang chờ**, không phải seed từ một account khác.
- Có **rate limiting** và cửa sổ thời gian hợp lý; mã đúng nhưng transaction hết hạn vẫn không đủ.
- Nếu giao dịch hủy/thất bại, **hủy seed đang chờ** theo chính sách. Seed đã rò rỉ trong quá trình enrollment không nên được đem kích hoạt lại.
- Nếu nhiều tab mở các giao dịch TOTP cùng lúc, xác nhận chính xác **giao dịch nào** đang được hoàn tất.

TOTP **không chống phishing theo origin**: mã có thể bị kẻ tấn công thu và chuyển tiếp. Với tài khoản rủi ro cao, chính sách có thể yêu cầu WebAuthn/FIDO2 hoặc authenticator mạnh hơn thay vì chỉ dùng TOTP.

### 6.2. Đăng ký WebAuthn/FIDO2 hoặc passkey

Trong WebAuthn registration, RP/verifier tạo **challenge** ngẫu nhiên và xác định đúng **RP ID**, origin được phép, tài khoản và yêu cầu chính sách. Authenticator tạo credential và trả dữ liệu đăng ký có **khóa công khai**, credential ID, authenticator data cùng thông tin attestation nếu có.

```mermaid
sequenceDiagram
    actor U as Người dùng
    participant C as Client / trình duyệt
    participant RP as RP / IdP
    participant A as Authenticator FIDO2
    U->>C: Thêm passkey
    C->>RP: Yêu cầu đăng ký trong phiên đã đủ quyền
    RP->>RP: Xác định account, purpose, step-up
    RP-->>C: WebAuthn creation options + challenge
    C->>A: WebAuthn create() cho RP ID
    A->>A: Tạo credential; kiểm UP/UV theo policy
    A-->>C: Credential ID + public key + authenticator data
    C->>RP: Gửi kết quả đăng ký
    RP->>RP: Kiểm challenge, origin, RP ID, flags, policy
    RP->>RP: Gắn public key với đúng account/transaction
    RP-->>C: Thành công, gửi thông báo bảo mật
```

**Verifier cần xác minh:**

- Challenge đúng **giao dịch tạo credential** và chưa bị dùng.
- Origin và **RP ID hash** đúng quy định WebAuthn.
- Định dạng cấu trúc credential/attestation được kiểm tra đúng theo tiêu chuẩn.
- Credential ID/khóa công khai hợp lệ; **khóa riêng không được gửi** về RP.
- **User Presence (`UP`)** và **User Verification (`UV`)** phù hợp chính sách. Nếu cần xác minh người dùng cục bộ, phải yêu cầu và kiểm tra `UV`.
- Thuộc tính authenticator như **`BE`/`BS`**, attestation hay hardware protection chỉ khi cần cho chính sách; không tự coi `BE=0` là chứng nhận mức bảo đảm cao.
- Account và purpose không đổi giữa thời điểm tạo options và thời điểm xử lý registration response.

**Không coi việc nhận một public key là bằng chứng đủ.** Điều quan trọng là public key/credential đã được tạo trong **đúng WebAuthn registration ceremony**, được kiểm tra và liên kết với đúng account.

### 6.3. Đăng ký thiết bị push approval

Với ứng dụng nhận push, thường có hai luồng song song: **ghép thiết bị** và **cấp quyền dùng thiết bị để phê duyệt**.

- Device/installation ID hoặc **push delivery token** chỉ giúp nhận diện điểm gửi thông báo, **không tự chứng minh sở hữu authenticator**.
- Nên cấp credential riêng cho bản cài/thiết bị; nếu có khóa riêng được bảo vệ trên thiết bị, verifier lưu public key và yêu cầu bằng chứng ký challenge.
- Pairing code/QR phải **ngẫu nhiên, có thời hạn, dùng một lần**, chỉ mở đúng transaction.
- Authenticator mới có thể cần xác minh người dùng cục bộ theo chính sách trước khi hoàn tất ghép nối.
- Sau ghép nối, hệ thống gửi một challenge thử để kiểm tra phản hồi đúng **thiết bị và tài khoản**, không chỉ kiểm push gateway trả `delivered`.

**Number matching** có thể giúp người dùng đối chiếu màn hình đăng ký ở thiết bị chính và phụ, nhưng **số ngắn không được là bằng chứng sở hữu duy nhất**. Nếu hệ thống yêu cầu bảo đảm cao, cần bằng chứng mật mã và quy trình enrollment có khả năng chống lừa đảo phù hợp.

## 7. QR, deep link và đăng ký qua hai thiết bị

Đăng ký MFA có thể sử dụng laptop làm **thiết bị bắt đầu** và điện thoại làm **authenticator mới**. Đây là nơi dễ nhầm lẫn nhất về **tài khoản và mục đích**: điện thoại có thể đang đăng nhập một account khác, hoặc QR từ phiên của kẻ tấn công được đưa cho nạn nhân quét.

### Một luồng pairing an toàn ở mức khái niệm

```mermaid
sequenceDiagram
    actor U as Người dùng
    participant L as Laptop - phiên tài khoản A
    participant S as Enrollment Service
    participant M as Mobile Authenticator
    U->>L: Chọn thêm thiết bị cho tài khoản A
    L->>S: Tạo enrollment transaction sau step-up
    S-->>L: Mã ghép/QR giới hạn hạn và mục đích
    U->>M: Quét QR trong authenticator
    M->>S: Nhận context giao dịch qua kênh bảo vệ
    S-->>M: Hiển thị dịch vụ, account hint, purpose
    U->>M: Kiểm tra và xác nhận đúng tài khoản/mục đích
    M->>M: Tạo credential hoặc chứng minh sở hữu
    M->>S: Bằng chứng gắn với transaction
    S->>S: Verify & tiêu thụ transaction nguyên tử
    S-->>L: Xác nhận thêm thiết bị đúng tài khoản A
```

Để tránh **cross-account binding** và **QR phishing**:

1. **Hiển thị rõ tên dịch vụ và tài khoản đích** trên cả hai màn hình, với dữ liệu do server kiểm soát.
2. **Hiển thị mục đích**: “Thêm ứng dụng xác thực”, “Thêm passkey”, “Thay thiết bị”, không ghi chung chung “Xác nhận”.
3. Không cho QR/deep link mang **quyền tạo credential vĩnh viễn**; nó chỉ khởi tạo/tiếp tục transaction bị ràng buộc thời hạn và trạng thái.
4. Authenticator mới phải chứng minh sở hữu credential trong **đúng transaction**, không chỉ quét QR.
5. Không chuyển credential sang **account khác** nếu điện thoại đang đăng nhập tài khoản khác hoặc client gửi account ID mới.
6. Khi QR bị lộ, hết hạn hoặc đã được sử dụng, server phải **từ chối replay**.
7. Khi người dùng hủy ở laptop, phản hồi đến muộn từ điện thoại **không được kích hoạt credential**.

### Ví dụ sai cần tránh

Người dùng đang mở tài khoản A, nhưng một cửa sổ khác đăng nhập tài khoản B. Ứng dụng gửi kết quả pairing kèm `account_id=B` do client tự chọn và server lưu credential theo trường này. Nếu không đối chiếu với transaction gốc, credential có thể được gắn vào sai tài khoản.

**Cách đúng:** transaction được tạo cho **A** là nguồn chân lý về tài khoản. Mọi lần hoàn tất phải đối chiếu với A; yêu cầu bất nhất thì từ chối và bắt đầu quy trình mới, không “sửa” account trong transaction cũ.

## 8. Bảo vệ mục đích và đặc quyền của giao dịch

Một yêu cầu đăng ký không chỉ phải đúng account: nó còn phải thuộc **loại thao tác đã được duyệt**.

| Mục đích | Quyền/điều kiện điển hình | Không được suy rộng thành |
| --- | --- | --- |
| **`ADD_AUTHENTICATOR`** | Chủ tài khoản có phiên đủ mạnh, có quyền thêm yếu tố. | Đổi quyền tài khoản hoặc thu hồi mọi authenticator khác. |
| **`REPLACE_AUTHENTICATOR`** | Xác thực lại; xác định credential cũ cần thay. | Tự động reset toàn bộ yếu tố không liên quan. |
| **`RECOVERY_ENROLLMENT`** | Quy trình khôi phục với xác minh danh tính riêng, quyền có giới hạn. | Phiên quản trị đầy đủ trước khi hoàn thành recovery. |
| **`ENROLL_HARDWARE_KEY_FOR_ADMIN`** | Đáp ứng chính sách mạnh hơn, thiết bị/attestation phù hợp khi cần. | Chấp nhận bất kỳ phương thức OTP/phần mềm nào để thay thế. |
| **`ADD_BACKUP_METHOD`** | Cho phép thêm yếu tố dự phòng theo policy. | Tạo một đường bỏ qua yếu tố chính mà không kiểm soát. |

### Vì sao challenge phải dùng đúng mục đích?

Nếu một challenge được tạo cho **đăng nhập**, nó chứng minh một authenticator đã phản hồi một yêu cầu authentication. Nó **không tự cho phép thêm một authenticator mới**. Tương tự, một liên kết dùng cho recovery không thể được dùng để phê duyệt tăng quyền hoặc tạo session đặc quyền ngoài phạm vi.

Mỗi transaction cần có **purpose cố định phía server**, không đổi bởi query parameter, deep link hoặc màn hình UI. Chính sách có thể buộc **xác thực lại gần thời điểm thao tác**, kể cả người dùng đã đăng nhập hợp lệ từ nhiều giờ trước.

## 9. Các bất biến kỹ thuật quan trọng

Một hệ thống enrollment đáng tin cậy phải giữ các bất biến sau:

1. **Account bất biến:** account ở lúc hoàn tất phải bằng account đã chốt khi khởi tạo.
2. **Purpose bất biến:** loại thao tác đang hoàn tất phải đúng loại đã được cấp quyền.
3. **Credential được chứng minh sở hữu:** không chỉ dựa vào device ID, QR scan hoặc public key chưa kiểm tra.
4. **Không active sớm:** credential chưa đạt kiểm chứng phải giữ trạng thái pending hoặc bị hủy.
5. **Hạn dùng thực thi phía server:** transaction hết hạn không thể được hoàn tất dù client còn giữ màn hình.
6. **Một lần tiêu thụ:** cùng transaction/challenge không được tạo nhiều credential ngoài ý định.
7. **Gắn phiên/ủy quyền:** phiên tạo transaction bị thu hồi hoặc không còn đủ quyền phải khiến việc hoàn tất bị chặn theo policy.
8. **Đáp ứng mức bảo đảm:** phương thức được đăng ký và cách người dùng chứng minh quyền phải phù hợp nhóm rủi ro.
9. **Không ghi secret vào log:** seed, OTP, token ghép nối, session cookie và private key không được xuất ra hệ thống ghi log thông thường.
10. **Thu hồi khả thi:** credential đã tạo phải có ID/trạng thái riêng để thu hồi và audit.

### Pseudocode độc lập ngôn ngữ

```text
begin_enrollment(session, purpose, authenticator_type):
    account = resolve_account_from_trusted_session(session)
    require session.valid
    require authorize(session.subject, account, purpose)
    require reauthentication_meets_policy(session, purpose)
    require authenticator_type_allowed(account, purpose)

    transaction = create_pending_transaction(
        account_id = account.id,
        initiator_session_id = session.id,
        purpose = purpose,
        authenticator_type = authenticator_type,
        challenge = cryptographically_random_challenge(),
        expires_at = short_policy_ttl(),
        attempt_limit = policy_limit()
    )
    return protected_enrollment_options(transaction)


complete_enrollment(session, transaction_id, proof):
    transaction = load_pending_transaction(transaction_id)
    require transaction.exists_and_not_expired
    require transaction.bound_to_authorized_session_or_recovery_context(session)
    require transaction.account_id == resolve_account_from_trusted_context(session)
    require transaction.purpose_is_still_authorized
    require transaction.attempts_remaining

    result = verify_method_specific_proof(
        transaction.authenticator_type,
        transaction.challenge,
        transaction.account_id,
        proof
    )
    if not result.valid:
        record_failure_without_sensitive_data()
        return DENY

    # Thực hiện dưới ranh giới nhất quán/transaction của server
    success = atomically_activate_credential_and_consume_transaction(
        account_id = transaction.account_id,
        purpose = transaction.purpose,
        credential = result.verified_credential,
        require_transaction_still_pending = true
    )
    if not success:
        return DENY

    notify_account_owner_and_audit()
    return ENROLLED_FOR_THIS_ACCOUNT_ONLY
```

Đây là **pseudocode thể hiện điều kiện bảo mật**, không phải thư viện hoặc giải pháp triển khai sẵn. Với recovery, `resolve_account_from_trusted_context` phải dùng **ngữ cảnh recovery đã được xác minh** chứ không phải một phiên đăng nhập thông thường chưa đủ quyền. Các phương thức cần verifier chuyên biệt, không dùng hàm “mã đúng là xong” cho WebAuthn hoặc push.

### Đồng thời và cập nhật nguyên tử

Hai request `complete` có thể đến gần như cùng lúc, hoặc một request `cancel` chạy đồng thời với `complete`. Phải bảo đảm transaction **chỉ có một kết quả cuối cùng hợp lệ**. Cơ chế có thể là database transaction, row lock, compare-and-swap hay mô hình có tính nhất quán tương đương.

Một thao tác hoàn tất thành công nhưng phản hồi mạng thất lạc **không cho phép client gửi lại yêu cầu và tạo credential thứ hai**. Client cần hỏi trạng thái hoặc bắt đầu transaction mới theo chính sách; không làm cho token dùng một lần trở thành dùng nhiều lần để khắc phục lỗi trải nghiệm.

## 10. Threat model: những đường sai lệch thường gặp

| Đe dọa | Cách xảy ra | Biện pháp trọng tâm |
| --- | --- | --- |
| **Cross-account enrollment** | Đổi account ở client hoặc mở nhiều tab, kết quả gắn sai tài khoản. | Account ID được chốt ở server và đối chiếu khi complete. |
| **Enrollment CSRF** | Trình duyệt đang đăng nhập bị dẫn tới một yêu cầu thêm credential không mong muốn. | Chống CSRF theo kiến trúc, origin/session binding, xác nhận chủ đích và step-up. |
| **QR/pairing phishing** | Kẻ tấn công đưa mã ghép từ phiên của mình cho nạn nhân quét hoặc làm ngược lại. | Hiển thị dịch vụ/account/purpose ở hai bên, challenge dùng một lần, proof và chính sách xác nhận. |
| **Replay enrollment token** | Link/QR/challenge cũ được gửi lại. | TTL, trạng thái server, tiêu thụ nguyên tử. |
| **Device-ID spoofing** | Client khai báo thiết bị đã ghép chỉ bằng định danh có thể sao chép. | Proof of possession; không dùng push token làm yếu tố duy nhất. |
| **Trộn mục đích** | Dùng token login để tạo credential hoặc dùng recovery để nâng quyền. | Purpose binding và kiểm quyền theo từng action. |
| **Session switching** | Khởi tạo cho A, đổi sang B trước khi xác nhận. | Kiểm phiên/account ở cả đầu và cuối, từ chối trạng thái bất nhất. |
| **Yếu tố được active sớm** | QR được mở hoặc push đã gửi → credential được chấp nhận. | Chỉ active sau method-specific verification. |
| **Recovery bypass** | Chỉ biết mật khẩu/email đã lộ cũng thêm được authenticator mới. | Xác minh danh tính/step-up, kiểm soát helpdesk và audit. |
| **Race khi complete/cancel** | Hai request cùng ghi trạng thái; một request đến muộn vẫn kích hoạt. | Transaction/lock/CAS và trạng thái kết thúc không đảo ngược. |
| **Lộ seed/token enrollment** | URL, QR, analytics, log, ticket chứa dữ liệu nhạy cảm. | Không ghi/đưa secret vào log, dùng kênh bảo vệ và phạm vi quyền tối thiểu. |
| **Authenticator không đáp ứng chính sách** | Nhóm đặc quyền cần khóa phần cứng nhưng đăng ký credential yếu hơn. | Kiểm loại authenticator, UV/attestation/assurance khi áp dụng. |

Không có một biện pháp đơn lẻ chặn toàn bộ bảng trên. Tổ chức phải ghép **quy trình định danh – verifier – dữ liệu transaction – quyền – vận hành**.

## 11. Recovery và vòng đời sau khi đăng ký

Đăng ký yếu tố không kết thúc ở trạng thái `ACTIVE`. Hệ thống còn phải quản lý **mất thiết bị, thêm yếu tố dự phòng, thay phương tiện và thu hồi**.

### Khi thay thiết bị

1. Kiểm tra chủ tài khoản đang có **một phương thức còn tin cậy** để xác thực lại hay không.
2. Nếu có, yêu cầu step-up phù hợp trước khi thêm phương tiện mới.
3. Tạo **transaction mới** với purpose `REPLACE_AUTHENTICATOR`, chỉ rõ credential cũ nếu chính sách yêu cầu.
4. Kiểm bằng chứng sở hữu của authenticator mới.
5. Kích hoạt mới và **thu hồi cũ** theo một thứ tự đã thiết kế để vừa an toàn vừa tránh tự khóa tài khoản.
6. Thông báo và ghi audit; đánh giá những phiên đang hoạt động nếu có dấu hiệu xâm nhập.

### Khi mất toàn bộ yếu tố

Không được dùng “không có thiết bị” như lý do cho phép đăng ký trực tiếp bằng chỉ mật khẩu đã lộ. Cần quy trình **recovery** được xác minh danh tính ở mức phù hợp, có thể gồm mã khôi phục dùng một lần, authenticator dự phòng, kênh hỗ trợ được kiểm soát hoặc phê duyệt bổ sung cho tài khoản rủi ro cao.

**Recovery transaction phải có phạm vi hạn chế**: dùng để hoàn tất khôi phục và đăng ký credential mới, không tự cho phép xem dữ liệu nhạy cảm hoặc thực hiện chức năng quản trị trước khi mức bảo đảm được khôi phục.

### Thu hồi credential

- Credential bị báo mất/nghi bị chiếm phải có trạng thái **revoked/disabled**, không được verifier dùng trong lần xác thực mới.
- Thông tin đăng ký và vô hiệu hóa phải được lưu đủ phục vụ audit theo chính sách lưu trữ.
- Với passkey đồng bộ, thu hồi credential ở **RP** khác với xóa bản sao trên thiết bị hoặc kho đồng bộ; khi cần ngăn đăng nhập vào RP, phải vô hiệu hóa credential phía RP.
- Với TOTP, seed đã bị nghi lộ phải được thay bằng seed mới; **không “đổi tên” một credential rồi tiếp tục dùng seed cũ**.
- Khi nghi có chiếm tài khoản, xem xét thu hồi phiên/token còn hiệu lực, không chỉ thu hồi authenticator.

## 12. Quan sát và bảo vệ dữ liệu enrollment

Sự kiện bảo mật có ích gồm:

| Sự kiện | Thông tin phù hợp để ghi | Không nên ghi |
| --- | --- | --- |
| Bắt đầu enrollment | Timestamp, account/transaction ID tối thiểu hóa, purpose, loại credential. | Seed TOTP, QR provisioning URI, access/session token. |
| Yêu cầu step-up | Loại kiểm tra yêu cầu và kết quả ở mức tổng quát. | Mật khẩu, OTP, raw WebAuthn assertion nhạy cảm. |
| Kiểm bằng chứng | Thành công/thất bại, mã lý do tổng quát, số lần thử. | Bản rõ secret hoặc nội dung dùng để tính mã. |
| Kích hoạt credential | Credential ID, loại authenticator, actor, thời điểm. | Private key, mẫu sinh trắc, thông tin ngoài nhu cầu. |
| Hủy/hết hạn | Transaction ID, nguyên nhân và thời điểm. | Mã pairing, challenge còn hiệu lực. |
| Thay/thu hồi | Credential trước/sau, vai trò người thao tác, phê duyệt nếu có. | Recovery code và token khôi phục. |

Ngoài bảo vệ log, cần:

- Giới hạn quyền đọc **credential registry**, seed TOTP và enrollment transaction store.
- Dùng TLS/kênh được xác thực để trao đổi challenge và bằng chứng; bảo vệ session và CSRF theo kiến trúc.
- Đặt TTL hợp lý; xóa/hủy dữ liệu pending sau khi hết hạn.
- Gửi **thông báo khi thêm/xóa yếu tố** qua kênh tin cậy không do chính lần enrollment mới thiết lập một cách duy nhất.
- Có khả năng tìm và vô hiệu hóa **các transaction bất thường đang chờ** khi phát hiện chiếm tài khoản.
- Xem các số liệu về enrollment/recovery bị từ chối, thêm thiết bị mới và thay đổi phương thức ở nhóm đặc quyền.

**Không xem mã hóa dữ liệu lúc lưu là thay thế cho kiểm quyền hoặc account/purpose binding.** Một seed TOTP mã hóa tốt nhưng được gắn nhầm account vẫn là lỗi bảo mật.

## 13. Ma trận kiểm thử ràng buộc đăng ký

Các bài kiểm thử cần kiểm **bản ghi transaction, credential registry và phiên** sau thao tác, không chỉ thông báo “Đăng ký thành công” trên giao diện.

| Tình huống thử | Kỳ vọng |
| --- | --- |
| Chủ tài khoản A đăng ký authenticator đúng cách | Chỉ tạo credential active gắn với **A** sau khi proof hợp lệ. |
| Khởi tạo ở A, đổi client sang tài khoản B trước khi hoàn tất | Từ chối nếu phiên/account không còn khớp, không gắn nhầm sang B. |
| Client tự sửa `account_id` trong request complete | Server bỏ qua/từ chối giá trị không thuộc transaction; không đổi chủ sở hữu. |
| Gửi proof cho transaction khác cùng tài khoản | Từ chối nếu challenge/purpose không khớp. |
| Gửi proof của tài khoản A cho transaction của B | Từ chối cross-account binding. |
| Dùng challenge đăng nhập để đăng ký authenticator | Từ chối vì **purpose sai**. |
| Transaction hết hạn nhưng OTP/chữ ký đúng | Từ chối; credential không active. |
| Transaction đã bị hủy rồi nhận response đến muộn | Từ chối; không kích hoạt. |
| Gửi lại cùng pairing code sau khi đã hoàn tất | Từ chối replay; không tạo credential thứ hai. |
| Hai request complete đồng thời | Tối đa một lần kích hoạt/tiêu thụ thành công. |
| Bỏ qua bước xác thực lại khi thêm yếu tố cho admin | Bị chặn bởi enrollment policy. |
| TOTP QR đã hiển thị nhưng chưa nhập mã xác nhận | Credential tiếp tục pending, không cho đăng nhập bằng seed đó. |
| TOTP proof được gửi cho seed của transaction khác | Từ chối; không dò seed khác để “cứu” giao dịch. |
| WebAuthn registration có origin/RP ID/challenge sai | Từ chối và không lưu credential active. |
| WebAuthn không có UV khi policy bắt buộc UV | Từ chối hoặc thực hiện đúng quy trình yêu cầu xác minh bổ sung. |
| Public key được gửi tùy ý mà không có WebAuthn proof | Từ chối; không coi public key là bằng chứng sở hữu. |
| Push gateway báo delivered nhưng app chưa chứng minh thiết bị | Không kích hoạt authenticator. |
| Thiết bị mới giả danh bằng device ID/push token | Từ chối khi thiếu credential proof hợp lệ. |
| Khởi tạo thay thiết bị nhưng đổi `purpose` sang recovery | Từ chối; cần transaction mới với chính sách đúng. |
| Khôi phục MFA với ngữ cảnh chỉ có quyền recovery | Không được cấp quyền quản trị đầy đủ trước khi đạt điều kiện. |
| Authenticator đã bị revoke cố dùng lại | Verifier từ chối mọi xác thực mới bằng credential đó. |
| Enrollment API không có CSRF/session protection đúng | Kiểm thử phải phát hiện và chặn thao tác không chủ đích. |
| Nhiều tab khởi tạo đăng ký đồng thời | Hệ thống xử lý được giao dịch riêng, không tráo account/challenge. |
| Sự kiện ghi log chứa QR/seed/OTP/pairing token | Bị xem là lỗi kiểm soát dữ liệu; không được để log sản xuất lưu secret. |

Đây là **bộ tình huống kiểm thử phòng vệ**. Chỉ sử dụng tài khoản, thiết bị và môi trường được cấp quyền; không dùng thông tin đăng nhập của người khác để thử enrollment hoặc recovery.

## 14. Ba tình huống phân tích

### Tình huống A — Người dùng quét QR không rõ nguồn

Một người dùng nhận đường link “Xác nhận tài khoản” từ người tự xưng nhân viên hỗ trợ và được yêu cầu quét QR bằng ứng dụng xác thực.

**Vấn đề:** QR có thể dẫn tới transaction do kẻ tấn công khởi tạo, khác với mục đích người dùng tưởng mình đang làm. Nếu giao diện chỉ hiện “Đã ghép thành công” mà không xác nhận **dịch vụ, tài khoản và mục đích**, người dùng có thể tiếp tay thêm credential sai nơi hoặc phê duyệt yêu cầu không mong muốn.

**Biện pháp:** hiển thị thông tin do server xác thực, chỉ cho tiếp tục transaction hợp lệ được bắt đầu đúng quy trình; hướng dẫn người dùng **không quét QR enrollment từ tin nhắn không đáng tin cậy**.

### Tình huống B — Tạo TOTP cho tài khoản A nhưng xác nhận từ phiên B

Người dùng có hai tài khoản A và B trên cùng hệ thống. Họ tạo QR cho A, sau đó đổi tab và đăng nhập vào B trước khi nhập mã TOTP.

**Điểm kiểm tra:** transaction bắt đầu cho A có account cố định. Nếu màn hình B gửi proof với transaction của A, server phải xác minh ngữ cảnh ủy quyền và **không lưu seed của A thành credential của B**. Có thể yêu cầu quay lại phiên A hoặc hủy giao dịch.

**Bài học:** dùng đúng seed chưa đủ; **account và session phải đúng**.

### Tình huống C — Kẻ tấn công lợi dụng nút “Mất thiết bị”

Một kẻ biết mật khẩu hợp lệ truy cập quy trình recovery, rồi yêu cầu đăng ký một passkey mới để mở quyền quản trị.

**Điểm kiểm tra:** mục đích recovery có quyền hạn chế, yêu cầu xác minh danh tính đủ mạnh, không cho chuyển trực tiếp thành quyền quản trị. Credential mới chỉ active khi quy trình phục hồi và việc chứng minh sở hữu hoàn tất; các phiên/credential cũ phải được đánh giá theo nguy cơ.

**Bài học:** **đường khôi phục** phải có kiểm soát tương xứng với việc thêm một phương thức đăng nhập mới.

## 15. Checklist thiết kế và vận hành

- [ ] Account ID được xác định từ phiên/ngữ cảnh ủy quyền đáng tin cậy ở phía server.
- [ ] Mỗi lần đăng ký có **transaction ID riêng**, trạng thái, TTL và challenge/nonce đủ mạnh.
- [ ] **Purpose cố định**: thêm, thay, recovery hoặc đăng ký yếu tố đặc quyền.
- [ ] Ghi rõ authenticator type, chính sách và yêu cầu step-up/reauthentication.
- [ ] Không cho client sửa account, mục đích hoặc chính sách bằng request hoàn tất.
- [ ] Credential ở trạng thái pending cho tới khi phương thức **chứng minh sở hữu** thành công.
- [ ] TOTP xác minh mã lần đầu với seed riêng của transaction; QR/seed không lọt log.
- [ ] WebAuthn kiểm challenge, origin, RP ID, cấu trúc credential, UP/UV và các chính sách áp dụng.
- [ ] Push/QR pairing không coi delivery token, device ID hoặc “đã quét” là bằng chứng đủ.
- [ ] Với đăng ký qua hai thiết bị, hiển thị đúng **dịch vụ, tài khoản và mục đích** ở nơi người dùng xác nhận.
- [ ] Có chống CSRF/session misuse, replay, race, timeout và các response đến muộn.
- [ ] Kích hoạt credential và tiêu thụ transaction **nguyên tử/nhất quán**.
- [ ] Quy trình recovery không âm thầm hạ thấp mức bảo vệ hoặc tự cấp phiên đặc quyền.
- [ ] Thay và thu hồi authenticator có credential ID riêng, thông báo bảo mật và audit.
- [ ] Mã OTP, seed, QR bí mật, private key, cookie, token ghép nối không được đưa vào log.
- [ ] Các trường hợp sai account, sai purpose, sai challenge, hết hạn và dùng lại được kiểm thử.
- [ ] Có hướng dẫn cho người dùng mất thiết bị, cần yếu tố dự phòng hoặc hỗ trợ tiếp cận.
- [ ] Tổ chức có thể điều tra **ai thêm phương thức nào, vào tài khoản nào, theo quy trình nào** mà không phải ghi secret.

**Kết luận:** Đăng ký MFA an toàn không chỉ là thêm một dòng vào danh sách thiết bị. Hệ thống phải tạo một **giao dịch đăng ký có phạm vi rõ ràng**, gắn **đúng tài khoản, đúng authenticator, đúng mục đích** và chỉ kích hoạt credential sau khi kiểm tra quyền cùng bằng chứng sở hữu. Cơ chế này cần tiếp tục có hiệu lực khi người dùng đổi tab, đổi thiết bị, mất mạng, thực hiện recovery hoặc hệ thống xử lý nhiều yêu cầu đồng thời. Khi ràng buộc và vòng đời được quản lý ở phía server, MFA mới thật sự giảm rủi ro chiếm tài khoản thay vì vô tình mở ra một đường đăng nhập mới cho kẻ tấn công.

### Tài liệu tham khảo

- [NIST SP 800-63B-4 — Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html)
- [W3C WebAuthn Level 3 — Registration Ceremony](https://www.w3.org/TR/webauthn-3/)
- [RFC 6238 — TOTP: Time-Based One-Time Password Algorithm](https://www.rfc-editor.org/rfc/rfc6238)
- [OWASP — Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html)
- [OWASP — Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html)
- [OWASP — Cross-Site Request Forgery Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html)
- [OWASP — Transaction Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Transaction_Authorization_Cheat_Sheet.html)
