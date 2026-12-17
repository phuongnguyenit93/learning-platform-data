# So sánh cách tạo và sử dụng passkey với Credential Manager trên Android và AuthenticationServices trên iOS

## 1. Bài toán: cùng một danh tính, hai nền tảng, một máy chủ xác minh

Trong ứng dụng di động **Sổ tay công việc**, người dùng muốn đăng nhập nhanh mà không phải nhập lại mật khẩu. Trên Android, nhóm dùng **Jetpack Credential Manager**; trên iOS/iPadOS, nhóm dùng **AuthenticationServices**. Cả hai đều có thể yêu cầu hệ điều hành hoặc credential provider thực hiện thao tác với passkey, nhưng **không nền tảng nào được tự quyết định rằng tài khoản đã đăng nhập vào dịch vụ** chỉ vì người dùng vừa xác nhận dấu vân tay, khuôn mặt, mã khóa máy hoặc chọn một credential.

Lý do: ứng dụng di động chỉ nhận **kết quả tạo credential (registration)** hoặc **bằng chứng xác thực (assertion)**. **Máy chủ của relying party (RP)** phải kiểm tra phản hồi theo WebAuthn, ràng buộc challenge với giao dịch, xác minh nguồn gọi/RP ID/chữ ký, rồi mới cấp **phiên ứng dụng** cho tài khoản tương ứng. Hộp thoại thành công trên điện thoại không thay thế bước đó.

Bài thuộc chương **Danh tính và phiên** của module **MOBILE_APPLICATION_DEVELOPMENT**, tập trung thiết kế, kiểm thử và phát hành ứng dụng Android/iOS với SDK gốc, vòng đời ứng dụng, quyền truy cập, dữ liệu ngoại tuyến và tác vụ nền. Đây là một bài **so sánh có thể áp dụng** giữa hai API nền tảng, không chỉ là hướng dẫn vẽ nút “Đăng nhập”.

### 1.1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **tạo passkey** với **dùng passkey để đăng nhập**, cũng như phân biệt passkey, WebAuthn, credential provider, biometric unlock và session token.
2. So sánh API và prerequisite của **Credential Manager** trên Android với **AuthenticationServices** trên iOS.
3. Mô tả đúng trách nhiệm **client → hệ điều hành/provider → RP server** trong hai WebAuthn ceremonies.
4. Đọc và tạo request/response mẫu ở mức cần thiết, nhưng **không viết logic xác minh chữ ký ở UI** hoặc tự tạo challenge trong app.
5. Xử lý **hủy hộp thoại, không có passkey, đổi thiết bị, đổi phương thức đăng nhập giữa chừng và phản hồi đến muộn** mà không mở nhầm phiên.
6. Xây kiểm thử chống **replay** ở server với challenge mới cho từng lần thử và ghi nhận challenge đã sử dụng theo cơ chế atomic.
7. Thiết kế nhật ký kiểm thử **chỉ có mã ca, loại kết quả, thời gian**, không thu credential/response thô.

### 1.2. Tình huống thực hành bắt buộc

Tình huống được giao có mã **`dang-nhap-bang-passkey`**, tiêu đề **“Theo dõi một lượt đăng nhập bằng passkey”**:

- Chỉ dùng **tài khoản thử A** và **hai thiết bị thử**. Không áp dụng thử nghiệm trên tài khoản thật hoặc dữ liệu cá nhân.
- Máy chủ thử **cấp challenge mới**, **xác minh phản hồi** và **đánh dấu yêu cầu đã dùng**.
- Có **hai cột đối chiếu** cho Credential Manager và AuthenticationServices.
- Thực hiện năm ca: **tạo passkey rồi đăng nhập**, **hủy hộp thoại chọn tài khoản**, **đổi thiết bị**, **đổi phương thức đăng nhập giữa chừng**, **gửi lại phản hồi đã xử lý**.
- Nộp **sơ đồ tương tác** và **bảng trạng thái từng ca**.
- Nhật ký chỉ giữ **mã ca, loại kết quả và thời gian**; **không lưu dữ liệu xác thực**.

Các ca thực hành được triển khai đầy đủ tại mục 22–26. Các mã `C1`–`C5` trong bài chỉ là **nhãn kiểm thử gợi ý** cho năm ca đã giao, không thêm tình huống bắt buộc mới. Bài trình bày **kết quả kỳ vọng và mẫu ghi chép**, không khẳng định đã chạy thử nghiệm trên thiết bị thật.

## 2. Passkey là gì và không phải là gì?

**Passkey** là một credential xác thực dựa trên **mật mã khóa công khai**, dùng trong hệ sinh thái WebAuthn/FIDO. Khi đăng ký, authenticator/credential provider tạo một cặp khóa gắn với **relying party ID (RP ID)**; **khóa riêng được bảo vệ bởi authenticator/provider**, còn RP server lưu public key và metadata cần thiết. Khi đăng nhập, authenticator tạo chữ ký đáp ứng một challenge mới. Server dùng public key đã lưu để xác minh.

| Thuật ngữ | Vai trò | Điều dễ nhầm |
|---|---|---|
| **Relying party (RP)** | Dịch vụ/server chấp nhận passkey cho tài khoản. | Không phải chỉ là màn hình login. |
| **RP ID** | Tên miền xác định phạm vi credential. | Không phải Android package name hay iOS bundle ID. |
| **Authenticator** | Thành phần tạo/sử dụng private key và thực hiện user presence/verification. | Không nhất thiết là sinh trắc học; PIN/mã khóa thiết bị có thể được dùng. |
| **Credential provider** | Nơi người dùng quản lý, lưu/đồng bộ passkeys theo khả năng và chính sách. | Không phải mọi provider/thiết bị đều đồng bộ chéo nhau. |
| **Credential ID** | Định danh của public-key credential tại RP. | Không phải access token hoặc password. |
| **Public key** | Lưu trên server để xác minh assertion. | Không phải private key; server không cần private key. |
| **Challenge** | Byte ngẫu nhiên mới do server cấp cho một ceremony. | Không phải OTP hiển thị cho user và không được dùng lại. |
| **Attestation response** | Phản hồi khi **tạo credential**. | Khác với authentication assertion. |
| **Assertion response** | Bằng chứng chữ ký khi **dùng credential**. | Chưa phải một session token đã được chấp nhận. |
| **Session/access token** | Credential do dịch vụ/IdP cấp **sau khi** xác minh đăng nhập. | Không nằm sẵn trong passkey private key. |

**Mấu chốt:** passkey giúp **chứng minh quyền sử dụng private key gắn với RP và tài khoản** theo WebAuthn. App không đọc private key từ Credential Manager/AuthenticationServices và không được tự tạo “phiên đã xác thực” từ việc hộp thoại hệ điều hành báo thành công.

### 2.1. Passkey, Face ID và BiometricPrompt không đồng nghĩa

Face ID/Touch ID hoặc xác thực thiết bị trong Android có thể đóng vai trò **user verification** để authenticator cho phép ký, nhưng đó không phải một access token. Một phiên backend vẫn cần kiểm tra assertion. Cũng có passkey được mở bằng **PIN/mã khóa thiết bị** hoặc phương thức khác tùy provider. Không thiết kế UI “passkey = bắt buộc phải có vân tay” vì điều này loại người dùng không sử dụng sinh trắc học hoặc thiết bị không hỗ trợ.

### 2.2. Passkey và OAuth/OIDC

Passkey là **phương thức xác thực**, còn OAuth 2.0/OIDC là các protocol có thể được dùng để **phát hành/nhận thông tin token và session**. Nếu hệ thống dùng IdP, app có thể nhận phiên bằng OAuth/OIDC **sau khi IdP xác thực passkey**. Nếu RP backend trực tiếp xác minh WebAuthn, backend cũng có thể cấp session riêng. **Không buộc client phải tạo OAuth flow chỉ vì có passkey**, nhưng khi dùng OAuth thì phải tuân thủ native-app security policy tương ứng.

## 3. Hai ceremonies tách biệt: registration và authentication

### 3.1. Registration — tạo passkey cho tài khoản đã được phép quản lý

1. Người dùng chọn **“Tạo passkey”** khi đang ở một trạng thái đã xác minh quyền quản lý tài khoản A, hoặc trong một signup flow có chính sách tương đương.
2. App gửi yêu cầu **bắt đầu registration** đến server.
3. Server tạo **challenge ngẫu nhiên mới**, RP ID, user handle, thuật toán và các tùy chọn WebAuthn; ràng buộc với **tài khoản A, loại ceremony và thời hạn**.
4. App gọi Credential Manager hoặc AuthenticationServices với options.
5. Credential provider/authenticator tạo cặp khóa, trả **registration response**; private key **không rời provider**.
6. App gửi response về server.
7. Server xác minh challenge/type/origin/RP ID/flags/attestation theo policy, kiểm tra credential trùng và lưu **public key + credential ID** cho A trong transaction.
8. Chỉ sau **server ACK** app mới thông báo “Đã tạo passkey”.

**Không có quy tắc “tạo passkey tự động đồng nghĩa đăng nhập thành công”.** Nếu registration diễn ra trong một phiên đã đăng nhập, session hiện tại có thể tiếp tục; nếu trong signup flow, backend phải quyết định khi nào phát session mới.

### 3.2. Authentication — dùng passkey đã đăng ký

1. User chọn **“Đăng nhập bằng passkey”** (hoặc một lựa chọn credential gợi ý).
2. Server cấp **challenge mới cho authentication** (không lấy challenge registration cũ).
3. App đưa options cho provider; user chọn credential và xác nhận theo khả năng hệ điều hành.
4. Authenticator ký dữ liệu gắn với challenge/RP và trả **assertion**.
5. App gửi assertion về backend, **chưa thay đổi session**.
6. Server tra cứu credential ID/public key, xác minh WebAuthn response và **chưa dùng challenge**, ràng buộc credential với tài khoản A.
7. Server **tiêu thụ challenge bằng một thao tác atomic**, tạo/ghi nhận đúng một login decision/session theo contract.
8. App chỉ chuyển **Authenticated(A)** sau **kết quả xác minh thành công** từ server, không sớm hơn.

### 3.3. Phân biệt dữ liệu của hai ceremony

| Bước | Registration | Authentication |
|---|---|---|
| WebAuthn `clientData.type` | `webauthn.create` | `webauthn.get` |
| Options chính | `PublicKeyCredentialCreationOptions` | `PublicKeyCredentialRequestOptions` |
| Thông tin user/RP | `rp`, `user`, `pubKeyCredParams`, `challenge`. | `challenge`, `rpId`, `allowCredentials` khi áp dụng. |
| Kết quả | Credential mới, attestation object và client data. | Credential đã có, authenticator data, signature và client data. |
| Server | Verify, lưu credential public key cho A. | Verify signature bằng public key đã lưu, xác định account A. |
| Điều không được phép | Báo đã tạo khi chưa nhận server ACK. | Đăng nhập từ UI callback chưa được server verify. |

## 4. Điều kiện nền tảng: cùng RP nhưng hai cách liên kết ứng dụng

Giả định RP thử là `notes.example.org`, và người dùng có **tài khoản thử A**. Đây chỉ là ví dụ tên miền; khi triển khai phải dùng domain do nhóm kiểm soát và các cấu hình HTTPS thật.

| Thành phần | **Android — Credential Manager** | **iOS — AuthenticationServices** |
|---|---|---|
| SDK client chủ đạo | Jetpack `androidx.credentials.CredentialManager`. | `AuthenticationServices`, đặc biệt `ASAuthorizationPlatformPublicKeyCredentialProvider` và `ASAuthorizationController`. |
| Registration API | `CreatePublicKeyCredentialRequest` → `createCredential()`. | `createCredentialRegistrationRequest(challenge:name:userID:)` → `performRequests()`. |
| Authentication API | `GetPublicKeyCredentialOption` → `getCredential()`. | `createCredentialAssertionRequest(challenge:)` → `performRequests()`. |
| Kết quả | `CreatePublicKeyCredentialResponse.registrationResponseJson`; `PublicKeyCredential.authenticationResponseJson`. | `ASAuthorizationPlatformPublicKeyCredentialRegistration` / `...Assertion` từ delegate. |
| App ↔ website association | **Digital Asset Links** ở `https://RP/.well-known/assetlinks.json`, liên kết Android package và signing certificate. | **Associated Domains**, entitlement `webcredentials:RP` và file Apple App Site Association hợp lệ. |
| Nhận diện origin từ app | Server cho phép origin Android `android:apk-key-hash:...` tương ứng certificate được phép. | Server xác minh origin/RP theo WebAuthn và cấu hình domain/ứng dụng đã liên kết; không lấy bundle ID thay RP ID. |
| UI account chooser | System/provider sheet, có thể hỗ trợ nhiều credential options (passkey/password/federation). | System authorization sheet, có thể phối hợp requests phù hợp, AutoFill khi cấu hình. |
| Cancellation | Exception theo `CreateCredentialException`/`GetCredentialException`; có loại cancellation riêng. | `ASAuthorizationControllerDelegate` nhận lỗi, thường phân biệt `ASAuthorizationError.canceled`. |
| Credential storage | Credential provider do người dùng/hệ thống chọn, ví dụ Google Password Manager hoặc provider khác. | iCloud Keychain hoặc provider/kiểu credential được hệ điều hành hỗ trợ theo cấu hình. |
| Cross-device | Có thể dùng passkey được đồng bộ hoặc cơ chế xác thực từ thiết bị khác khi supported. | Tương tự theo nhà cung cấp/thiết bị/OS; không bảo đảm mọi passkey tự xuất hiện trên Android và iOS. |
| Backend | **Cùng một hệ kiểm tra WebAuthn cho RP A**, phân biệt allowed origins đúng từng client. | **Cùng một hệ kiểm tra WebAuthn cho RP A**, phân biệt allowed origins đúng từng client. |

Tài liệu xác minh: [Android — Choose the right passkey implementation](https://developer.android.com/identity/passkeys/architecture), [Android — Create a passkey](https://developer.android.com/identity/passkeys/create-passkeys), [Apple — Supporting passkeys](https://developer.apple.com/documentation/authenticationservices/supporting-passkeys).

### 4.1. Android Digital Asset Links không chỉ là “có file JSON”

Backend/domain cần cung cấp file association chính xác, gồm quan hệ `delegate_permission/common.get_login_creds`, đúng package name và fingerprint SHA-256 của **certificate đang ký build thực tế**. Build debug, release và Play App Signing có thể có fingerprint khác nhau. Cần kiểm tra việc host file HTTPS đúng đường dẫn và JSON theo hướng dẫn chính thức.

Ở server, origin Android cho native Credential Manager có dạng `android:apk-key-hash:ENCODED_SHA256_HASH` (hash certificate được mã hóa Base64URL theo contract), **không phải `https://notes.example.org`** như origin web. Không tự chấp nhận mọi Android origin chỉ vì RP ID đúng; dùng allowlist của build/certificate được phép.

### 4.2. iOS Associated Domains có bắt buộc

Để dùng platform passkeys qua AuthenticationServices cho RP `notes.example.org`, app cần Associated Domains entitlement với `webcredentials:notes.example.org` và quan hệ domain-app được hệ thống xác minh. Nếu domain association sai, registration/assertion có thể lỗi trước khi server nhận response. Cấu hình **App ID/Team ID, bundle identifier, entitlement, AASA** phải khớp build đã ký; không chỉ thiết lập một biến String `rpId` trong Swift là đủ.

### 4.3. Hai nền tảng dùng cùng RP ID không có nghĩa dùng cùng private key

Mỗi provider có thể tạo một credential ID/public key khác nhau cho A. Một passkey được tạo trên Android **không mặc nhiên xuất hiện trong Apple iCloud Keychain**, và ngược lại. Tài khoản A có thể đăng ký **nhiều passkeys** (mỗi cái có credential ID riêng), dùng một provider đồng bộ hỗ trợ nhiều hệ hoặc xác thực chéo thiết bị khi available. RP server phải quản lý **danh sách credential của A**, không coi “A = đúng một passkey”.

## 5. Phạm vi bảo mật: client là người vận chuyển, server là người xác minh

~~~mermaid
flowchart LR
    U[Người dùng / tài khoản thử A] --> UI[Ứng dụng Android hoặc iOS]
    UI --> OS[Credential Manager / AuthenticationServices]
    OS --> P[Authenticator / credential provider]
    UI <--> RP[RP server: challenge, verification, session]
    P -->|Registration hoặc assertion response| OS
    OS -->|Trả response| UI
    RP -->|Chỉ sau verify| S[Session A]
    S --> UI
~~~

**Điểm đặt niềm tin:** client có thể gửi JSON/bytes nhưng **không đáng tin để tự xác nhận chữ ký**. Server phải xác minh response cho đúng challenge, type, RP ID, allowed origin, user presence/verification policy và public key đã lưu. Credential provider không cấp quyền xem mọi dữ liệu của A; backend tiếp tục kiểm tra authorization của tài nguyên.

### 5.1. Những gì không nên tự làm

- Không tự tạo/giữ passkey private key trong `SharedPreferences`, `UserDefaults` hoặc database app thay credential provider.
- Không lưu WebAuthn assertion vào log để “debug”: response chứa dữ liệu xác thực cần tránh thu thập và có thể làm lộ thông tin nhạy cảm.
- Không tự quyết định login thành công từ `onSuccess` của Android/iOS UI.
- Không dùng challenge hardcode hoặc một challenge dùng lại cho nhiều đăng nhập.
- Không dùng biometric-local-unlock như bằng chứng backend đã cấp session.
- Không chấp nhận mọi origin/`rpIdHash` vì chữ ký có vẻ hợp lệ.
- Không làm mọi thiết bị cùng tạo một credential ID nếu chúng thực ra đăng ký các key riêng.

### 5.2. Session là kết quả khác với WebAuthn

Sau server verify, RP có thể cấp session cookie hoặc access/refresh tokens theo kiến trúc sản phẩm. Việc lưu và làm mới token phải được SessionRepository/AuthCoordinator điều phối. **Không lưu WebAuthn private key trong Keychain app chỉ vì app cũng dùng Keychain lưu refresh token**: hai loại credential có owner và API khác nhau.

## 6. Sơ đồ tương tác tạo passkey: đăng ký là một giao dịch riêng

~~~mermaid
sequenceDiagram
    autonumber
    participant A as Tài khoản thử A
    participant App as Android/iOS app
    participant RP as Máy chủ thử RP
    participant OS as Credential Manager/AuthenticationServices
    participant Auth as Authenticator/provider
    A->>App: Chọn Tạo passkey
    App->>RP: Begin registration cho A
    RP->>RP: Challenge C-reg mới, ràng buộc A và thời hạn
    RP-->>App: PublicKeyCredentialCreationOptions
    App->>OS: createCredential / registration request
    OS->>Auth: Yêu cầu tạo public-key credential
    Auth->>A: Chọn provider, xác minh người dùng
    A-->>Auth: Đồng ý
    Auth->>Auth: Tạo khóa, giữ private key
    Auth-->>OS: Credential ID + attestation response
    OS-->>App: Registration result
    App->>RP: Finish registration (result)
    RP->>RP: Verify challenge, origin, RP ID, policy
    RP->>RP: Atomic lưu public key và tiêu thụ C-reg
    RP-->>App: Registration verified
    App-->>A: Đã tạo passkey cho A
~~~

**Chỗ dễ hiểu sai:** dù hệ điều hành đã hiển thị “Tạo passkey thành công”, máy chủ vẫn có thể từ chối do challenge hết hạn, RP ID không đúng, origin không được phép hoặc credential record xung đột. Khi đó app **không** báo “Passkey đã được đăng ký cho A trên server”. Provider có thể đã lưu một credential cục bộ mà server chưa ghi nhận; UX cần cung cấp **thử đăng ký lại hoặc xử lý credential không khớp**, không giả định có thể tự xóa private key từ app.

### 6.1. Thành phần của creation options

Một response bắt đầu registration ở phía server có cấu trúc khái quát:

~~~json
{
  "challenge": "<base64url-challenge-moi-do-server-tao>",
  "rp": {
    "id": "notes.example.org",
    "name": "So tay cong viec - test RP"
  },
  "user": {
    "id": "<base64url-opaque-user-handle-cua-A>",
    "name": "account-A",
    "displayName": "Tai khoan thu A"
  },
  "pubKeyCredParams": [
    { "type": "public-key", "alg": -7 }
  ],
  "authenticatorSelection": {
    "residentKey": "preferred",
    "userVerification": "preferred"
  },
  "attestation": "none"
}
~~~

Các giá trị trong ngoặc nhọn là **placeholder không sử dụng được**; challenge và user ID là **byte đã mã hóa Base64URL theo WebAuthn JSON**, không phải chuỗi dấu ngoặc nguyên văn. `-7` là ví dụ định danh thuật toán COSE (ES256), không phải danh sách thuật toán bắt buộc duy nhất. `residentKey`, `userVerification` và `attestation` phải được backend quyết định theo policy hỗ trợ passkey và rủi ro.

**Không dùng `user.name`/`displayName` làm quyền truy cập**. Server đã biết tài khoản A được phép đăng ký qua session/signup flow, còn `user.id` là opaque handle gắn với A theo định danh server quản lý. Không nhận tham số A do app tự khai rồi đăng ký key vào tài khoản bất kỳ.

### 6.2. Public key và private key đi về đâu?

| Thành phần | Nơi lưu/đi qua | Thời điểm |
|---|---|---|
| Private key | Authenticator/credential provider bảo vệ. | Sau khi tạo và trong các lần ký tương lai; **app không đọc key**. |
| Credential ID | Provider và RP record. | Registration result và về sau assertion. |
| Public key | RP server sau khi verify registration. | Dùng để verify assertion. |
| Challenge C-reg | Server lưu trạng thái pending ngắn hạn, app chuyển đến provider. | Một ceremony registration; **không dùng cho login**. |
| Attestation/credential response | Provider → app → backend để xác minh. | Không ghi vào nhật ký ca thực hành. |
| Session A | Theo policy backend/app. | Không tự sinh từ callback của OS. |

## 7. Sơ đồ tương tác đăng nhập bằng passkey

~~~mermaid
sequenceDiagram
    autonumber
    participant A as Tài khoản thử A
    participant App as Android/iOS app
    participant RP as Máy chủ thử RP
    participant OS as Credential Manager/AuthenticationServices
    participant Auth as Authenticator/provider
    A->>App: Chọn Đăng nhập bằng passkey
    App->>RP: Begin authentication
    RP->>RP: Challenge C-auth mới, trạng thái PENDING
    RP-->>App: PublicKeyCredentialRequestOptions
    App->>OS: getCredential / assertion request
    OS->>Auth: Chọn credential phù hợp RP
    Auth->>A: Xác minh người dùng / thiết bị
    A-->>Auth: Đồng ý
    Auth->>Auth: Ký authenticatorData + hash(clientDataJSON)
    Auth-->>OS: Assertion
    OS-->>App: Assertion result
    App->>RP: Finish authentication (assertion)
    RP->>RP: Verify type, challenge, origin, RP ID, signature, flags
    RP->>RP: Atomic PENDING -> USED và commit một login decision
    RP-->>App: Success + session A
    App->>App: Kiểm tra request hiện hành, commit session A
    App-->>A: Mở màn hình đã xác thực
~~~

Nếu user **hủy hộp thoại ở bước chọn credential**, phía app nhận cancellation/error tương ứng; chuỗi **Finish authentication** và **commit session A** không được xảy ra. Nếu callback thành công **đến sau khi user chuyển sang phương thức đăng nhập khác**, coordinator phải bỏ kết quả của giao dịch passkey cũ ngay cả khi server đã chấp nhận assertion; tránh thay thế phiên đã chọn.

### 7.1. Request options cho login

~~~json
{
  "challenge": "<base64url-challenge-dang-nhap-moi>",
  "rpId": "notes.example.org",
  "userVerification": "preferred",
  "allowCredentials": []
}
~~~

`allowCredentials=[]` có thể dùng trong trải nghiệm **discoverable credential/username-less** theo contract; nếu user nhập account A trước, server có thể trả danh sách credential IDs được phép. Không hardcode danh sách từ UI, không lấy credential A rồi gán cho tài khoản B chỉ vì người dùng gõ username B.

### 7.2. Thứ tự kết quả được tin cậy

~~~text
OS/provider báo thành công
  != Backend đã xác minh
  != Được phép mở phiên

Backend xác minh WebAuthn, chấp nhận challenge chưa dùng,
và tạo session gắn đúng account
  -> Client kiểm tra flow ID + owner hiện hành
  -> Lưu session/token theo chính sách
  -> Authenticated(A)
~~~

Điểm này áp dụng **giống hệt trên Android và iOS** dù hình thức sheet và callback khác nhau.

## 8. Máy chủ thử: challenge mới, ngắn hạn, gắn đúng loại yêu cầu

Đây là phần bắt buộc của tình huống `dang-nhap-bang-passkey`. Máy chủ thử cần có khả năng **phát yêu cầu mới, xác minh phản hồi và đánh dấu yêu cầu đã dùng**. Nếu thiếu một phần, kết luận “PASS chống replay” sẽ không có cơ sở.

### 8.1. Mô hình pending ceremony

~~~text
PendingCeremony:
  ceremonyId: opaque unique ID
  kind: REGISTRATION | AUTHENTICATION
  accountBinding: A khi đã biết, hoặc chính sách discoverable login
  challengeHash / protected challenge bytes
  rpId: notes.example.org
  allowedOrigins: theo build Android/iOS/web được phép
  createdAt, expiresAt
  status: PENDING | PROCESSING | USED | EXPIRED | REJECTED
  acceptedCredentialId: metadata nội bộ khi đã xác minh
~~~

Đây là **schema logic**, không phải cấu trúc log được phép ghi. `challengeHash`/bytes gốc ở đây là **trạng thái bảo vệ trong backend cần cho xác minh**, không phải dữ liệu được phép đưa vào nhật ký ca thực hành. Không công khai challenge, credential ID hay chữ ký trong output kết quả nộp.

### 8.2. Sinh challenge

- Server dùng **CSPRNG** để cấp giá trị mới, có độ ngẫu nhiên đủ cho WebAuthn; các mẫu triển khai thường dùng **ít nhất 16 byte** và có thể dùng 32 byte theo policy server.
- Challenge có **TTL ngắn** phù hợp trải nghiệm và được ràng buộc với đúng **ceremony type, RP và giao dịch/đối tượng liên quan**.
- Server giữ trạng thái `PENDING` để kiểm tra. Không để client tự phát challenge và không dùng timestamp đếm tăng làm challenge.
- Registration và authentication là hai ceremony khác nhau; challenge **không dùng chung**.
- Challenge không cần là bí mật tuyệt đối để hoạt động như token truy cập, nhưng phải **khó đoán, ràng buộc đúng giao dịch và không tái sử dụng**.

### 8.3. Pseudocode bắt đầu yêu cầu

~~~text
beginWebAuthn(kind, authenticatedAccountOrContext):
    authorize this ceremony kind
    challenge = CSPRNG.randomBytes(policyLength)
    ceremonyId = randomUniqueId()
    saveProtectedPendingCeremony(
        ceremonyId, kind, accountBinding, challenge,
        rpId, originPolicy, expiresAt, status=PENDING
    )
    return WebAuthnOptions(challenge, rpId, userOrAllowList, policy)
~~~

`beginWebAuthn` phải có bảo vệ **rate limit, anti-abuse và TTL**; không cho một app không tin cậy tạo vô hạn pending challenges. Thông tin `user handle` dùng cho registration phải lấy từ tài khoản A được xác minh hợp lệ, không từ một string không được xác thực do client gửi.

### 8.4. Vì sao `requestId` và challenge khác nhau?

App có thể dùng một **flow ID/generation** để tránh callback cũ ghi UI mới; server dùng **challenge** để ràng buộc bằng chứng chữ ký với một ceremony. Flow ID do app tạo **không thay** challenge server, còn server challenge **không thay** guard chống kết quả đến muộn tại UI. Muốn an toàn phải có **cả hai phía**.

## 9. Server-side verify registration: chính sách quyết định ở RP

Một registration response kiểu WebAuthn thường chứa `clientDataJSON`, `attestationObject`, credential ID và những trường liên quan. Server cần dùng **thư viện WebAuthn/FIDO uy tín** tương thích thuật toán, attestation policy và encoding; không nên tự phân tích CBOR/COSE và tự so chữ ký bằng các đoạn mã ad-hoc trong ứng dụng mobile.

Quy trình xác minh khái quát:

1. Tra cứu pending ceremony, xác nhận **`kind=REGISTRATION`, chưa hết hạn, status phù hợp**, gắn account A có quyền đăng ký.
2. Decode `clientDataJSON`, kiểm tra `type="webauthn.create"` và **challenge đúng** byte server phát.
3. Kiểm tra `origin` theo allowlist **phù hợp client**: HTTPS website hoặc Android app origin đã được xác minh; không chấp nhận tùy ý mọi origin.
4. Phân tích `attestationObject`/authenticator data; kiểm tra **`rpIdHash = SHA-256(rpId)`**, user-present (UP) và user-verified (UV) theo yêu cầu.
5. Đánh giá `attestation` theo policy đã chọn; với `attestation="none"`, không mặc định có chứng cứ danh tính/phần cứng của authenticator.
6. Lấy **credential ID, credential public key/COSE algorithm, signCount và metadata**; kiểm tra định dạng, thuật toán được phép, credential chưa liên kết sai tài khoản.
7. **Atomic commit** kết quả: lưu record credential cho A và tiêu thụ challenge; nếu có request trùng, **không thêm credential mới** ngoài ý định đã chấp nhận.
8. Trả **registration accepted** cho app; SessionCoordinator chỉ phát hành/giữ session theo backend contract.

**Attestation không phải authentication assertion.** Trong nhiều ứng dụng người tiêu dùng, passkey có thể đăng ký với attestation `none` vì ưu tiên quyền riêng tư và tính tương thích; backend không vì thế được bỏ qua challenge/origin/RP checks.

### 9.1. Cấu trúc credential record trên server

~~~text
PasskeyCredential:
  credentialId: unique bytes
  accountId: A
  publicKey: COSE public key
  allowedAlgorithms / key metadata
  signCount: metadata với policy tương thích synced credentials
  backupEligible / backupState (nếu hỗ trợ)
  createdAt, lastUsedAt, revokedAt
  friendlyLabel (nếu tính năng quản lý passkeys hỗ trợ)
~~~

RP phải hỗ trợ **nhiều credentials cho một tài khoản**, có công cụ xóa/thu hồi credential đã mất hoặc bị xâm phạm và cơ chế khôi phục tài khoản an toàn. Không dùng friendly label do client đặt để thay account authorization.

## 10. Server-side verify authentication và chống replay

Khi nhận authentication assertion, server không thể chỉ tìm thấy credential ID rồi tin là đủ. Nó cần:

1. Tra cứu challenge của đúng **`AUTHENTICATION` ceremony**, chưa hết hạn và chưa tiêu thụ.
2. Đọc `clientDataJSON` và kiểm tra `type="webauthn.get"`, challenge, origin được phép và ràng buộc transaction.
3. Kiểm tra `rpIdHash` và các cờ `UP/UV` theo user verification policy; nếu yêu cầu `UV=required` thì phải kiểm tra UV flag thực sự có.
4. Tìm record credential theo ID, xác định account A; nếu có `userHandle` thì kiểm tra sự nhất quán theo WebAuthn contract.
5. Xác minh `signature` bằng public key đã lưu trên **`authenticatorData || SHA-256(clientDataJSON)`**, đúng thuật toán.
6. Đánh giá `signCount` và trạng thái backup theo policy phù hợp; **signCount không phải bằng chứng đơn độc chống replay**.
7. Trong transaction/cơ chế atomic, chuyển challenge **PENDING → USED** và ghi một login decision/session cho đúng yêu cầu. Nếu một response thứ hai dùng challenge này, **từ chối mở thêm phiên**.
8. Khi đã được chấp nhận, trả session/token theo contract và kiểm tra quyền cho API sau login như bình thường.

### 10.1. Replay response bị từ chối ngay cả khi chữ ký vẫn đúng

Một assertion đã từng hợp lệ vẫn mang chữ ký đúng cho **challenge cũ**. Khi gửi lại, server phải phát hiện challenge **đã dùng** hoặc không còn pending và từ chối. Nếu chỉ kiểm tra chữ ký mà không kiểm tra challenge, một response bị sao chép có thể mở thêm phiên.

~~~mermaid
stateDiagram-v2
    [*] --> PENDING: Phát challenge mới
    PENDING --> VERIFYING: Nhận assertion
    VERIFYING --> USED: Verify PASS + atomic accept
    VERIFYING --> REJECTED: Verify FAIL / không khớp
    PENDING --> EXPIRED: Vượt TTL
    USED --> REPLAY_REJECTED: Response cũ đến lần nữa
    EXPIRED --> REPLAY_REJECTED: Dùng challenge hết hạn
    REJECTED --> [*]
    REPLAY_REJECTED --> [*]
~~~

Sơ đồ làm rõ kết quả nghiệp vụ; trong hệ thống đồng thời thật, **VERIFYING không nhất thiết là một trạng thái DB dài hạn**. Server có thể verify rồi thực hiện compare-and-swap có transaction tại commit. Điều bắt buộc là **hai request đồng thời không được cùng thấy PENDING rồi cùng tạo session**.

### 10.2. Pseudocode finish authentication an toàn

~~~text
finishAuthentication(ceremonyId, assertion):
    pending = readPending(ceremonyId)
    require pending.kind == AUTHENTICATION
    require pending.status == PENDING && notExpired

    verification = WebAuthnLibrary.verifyAssertion(
        assertion,
        expectedChallenge=pending.challenge,
        expectedRpId=pending.rpId,
        allowedOrigins=pending.allowedOrigins,
        registeredCredentialStore,
        userVerificationPolicy
    )
    require verification.passed
    require verification.accountId == expectedAccountByPolicy

    BEGIN ATOMIC TRANSACTION:
        consumed = changeStatusIfEquals(
            ceremonyId, from=PENDING, to=USED
        )
        require consumed == true
        session = createExactlyOneSessionForCeremony(
            ceremonyId, verification.accountId
        )
        updateCredentialMetadataPerPolicy()
    COMMIT
    return session
~~~

Nếu phiên được lưu ở một hệ khác DB pending ceremony, cần **idempotent session issuance/outbox hoặc coordination** để crash giữa các bước không gây hai phiên. Pseudocode mô tả invariant, không phải một implementation SQL chạy được. Để kiểm thử replay theo yêu cầu, sau một `finish` thành công phải có cách chứng minh **số phiên mở mới không tăng** khi replay cùng response.

### 10.3. `signCount` và passkey đồng bộ

WebAuthn cho phép authenticator trả `signCount=0` khi không có bộ đếm hữu ích. Passkeys được đồng bộ qua nhiều thiết bị có thể gặp tình huống counter bằng 0, hoặc counter không tăng tuần tự theo từng thiết bị. Vì thế **không thiết kế chống replay chỉ bằng điều kiện “counter phải tăng”**. Dùng **challenge mới và trạng thái tiêu thụ một lần** là lớp bắt buộc, còn signCount/BE/BS là **tín hiệu đánh giá rủi ro** theo chính sách và spec.

Nguồn: [W3C WebAuthn Level 3](https://www.w3.org/TR/webauthn-3/), gồm registration/authentication verification, backup flags và signCount.

## 11. Android: chuẩn bị Credential Manager và liên kết domain

Jetpack **Credential Manager** là lối tích hợp native được Android khuyến nghị cho passkeys, và có thể phối hợp các loại credential khác theo khả năng nền tảng/provider. Các hướng dẫn Android hiện hành nêu hỗ trợ passkeys từ **Android 9 (API 28)** trong phạm vi nền tảng cần thiết; **khả năng có provider, cấu hình tài khoản, API/UI nâng cao và OEM** còn phụ thuộc thiết bị/phiên bản.

### 11.1. Checklist cấu hình Android

1. Backend có endpoint bắt đầu/kết thúc **WebAuthn registration và authentication**, có trạng thái challenge một lần.
2. RP domain dùng HTTPS thật; cấu hình `assetlinks.json` theo **Android package và SHA-256 signing certificates** được phép.
3. App thêm dependency **`androidx.credentials:credentials`** và component provider/backward-compat cần thiết theo tài liệu phiên bản được chọn; không hardcode một version khi chưa kiểm tra AGP/minSdk.
4. Tạo `CredentialManager` ở lớp adapter/UI coordinator khi cần; **không tạo mới trong mỗi lần Compose recompose**.
5. Dùng đúng `CreatePublicKeyCredentialRequest`/`GetPublicKeyCredentialOption` với **JSON options do server phát**, không tự dựng random challenge trong ViewModel.
6. Tách `PasskeyAdapter` nhận credential response khỏi `AuthRepository` gửi verify và `SessionCoordinator` commit session.
7. Kiểm tra thiết bị có credential provider hỗ trợ; nếu không có, cung cấp **phương thức dự phòng** theo sản phẩm.
8. Thử trên build debug và release đã ký, vì association/origin có thể khác nhau.

### 11.2. Data flow Android

~~~text
SignInScreen
  → AuthCoordinator.beginPasskeyLogin()
  → RP.beginAuthentication() trả JSON options
  → CredentialManager.getCredential(GetPublicKeyCredentialOption)
  → PublicKeyCredential.authenticationResponseJson
  → RP.finishAuthentication(responseJson)
  → server verify + commit session A
  → AuthCoordinator kiểm tra flow ID rồi cập nhật session
  → Authenticated(A)
~~~

**Một nhận xét quan trọng:** `getCredential` trả một credential **từ provider**, còn `finishAuthentication` trả kết quả **từ RP**. Đây là hai kết quả khác nhau, không được gộp thành một Boolean `isSuccess`.

## 12. Android: ví dụ đăng ký passkey bằng Kotlin

### 12.1. Contract để UI không cầm response xác thực

~~~kotlin
// Các interface phía app, không phải SDK Android cung cấp sẵn.
interface PasskeyRelyingParty {
    suspend fun beginRegistration(): String  // JSON options do server cấp
    suspend fun finishRegistration(
        responseJson: String
    ): RegistrationDecision
    suspend fun beginAuthentication(): String
    suspend fun finishAuthentication(
        responseJson: String
    ): VerifiedSession
}

data class RegistrationDecision(
    val verified: Boolean
)

data class VerifiedSession(
    val accountId: String,
    val sessionCredential: String
)

sealed interface PlatformPasskeyResult {
    data class ResponseJson(
        val transientJson: String
    ) : PlatformPasskeyResult

    data object Cancelled : PlatformPasskeyResult
    data object Unavailable : PlatformPasskeyResult
    data class Failed(
        val errorType: String
    ) : PlatformPasskeyResult
}
~~~

`sessionCredential` là token/session response do backend xác minh và phát hành; **không ghi nó ra log**. Trong sản phẩm thực, dùng typed models và secure persistence. Các interface không giả định `finishRegistration` luôn mở session mới, vì user A có thể đã đăng nhập khi đăng ký passkey bổ sung.

### 12.2. Credential Manager adapter

~~~kotlin
import android.app.Activity
import androidx.credentials.CredentialManager
import androidx.credentials.CreatePublicKeyCredentialRequest
import androidx.credentials.CreatePublicKeyCredentialResponse
import androidx.credentials.exceptions.CreateCredentialCancellationException
import androidx.credentials.exceptions.CreateCredentialException
import kotlinx.coroutines.CancellationException

class AndroidPasskeyCreator(
    private val manager: CredentialManager
) {
    suspend fun create(
        activity: Activity,
        optionsJson: String
    ): PlatformPasskeyResult {
        return try {
            val result = manager.createCredential(
                context = activity,
                request = CreatePublicKeyCredentialRequest(
                    requestJson = optionsJson
                )
            )
            when (result) {
                is CreatePublicKeyCredentialResponse ->
                    PlatformPasskeyResult.ResponseJson(
                        result.registrationResponseJson
                    )
                else -> PlatformPasskeyResult.Failed(
                    "unexpected_credential_type"
                )
            }
        } catch (c: CancellationException) {
            throw c
        } catch (c: CreateCredentialCancellationException) {
            PlatformPasskeyResult.Cancelled
        } catch (e: CreateCredentialException) {
            PlatformPasskeyResult.Failed(
                "credential_provider_error"
            )
        }
    }
}
~~~

Ví dụ dành cho **suspend Jetpack Credential Manager API** và có thể cần import/dependency theo version sử dụng. Nó **không tự giao tiếp backend**, cũng không lưu `registrationResponseJson` ngoài RAM trong khoảng ngắn cần gửi. App gọi:

~~~kotlin
suspend fun registerPasskeyForA(
    activity: Activity,
    creator: AndroidPasskeyCreator,
    rp: PasskeyRelyingParty
): Boolean {
    val options = rp.beginRegistration()
    return when (val result = creator.create(activity, options)) {
        is PlatformPasskeyResult.ResponseJson -> {
            // Không đặt session A ở đây.
            rp.finishRegistration(
                result.transientJson
            ).verified
        }
        PlatformPasskeyResult.Cancelled -> false
        PlatformPasskeyResult.Unavailable -> false
        is PlatformPasskeyResult.Failed -> false
    }
}
~~~

**Không viết `session = Authenticated(A)` ngay khi adapter trả `ResponseJson`.** Chỉ khi server xác minh registration và trả ACK mới báo đã đăng ký thành công. Nếu server mất mạng sau khi provider tạo key, trạng thái có thể **chưa xác nhận** và cần giải quyết theo server policy. `false` trong ví dụ chỉ là return đơn giản cho dạy API, **không đủ để UX phân biệt hủy, provider lỗi và server chưa xác minh**; production phải dùng typed outcome.

### 12.3. Gửi JSON đúng contract

Credential Manager đưa `registrationResponseJson` theo WebAuthn JSON representation. HTTP adapter gửi JSON theo contract RP, có thể bọc trong object với một opaque ceremony ID/transaction reference nếu backend yêu cầu. **Không parse rồi đổi thứ tự/cấu trúc những byte mà signature hoặc attestation cần**, không tự tái mã hóa base64url bằng base64 chuẩn có padding và không bỏ thuộc tính required.

## 13. Android: ví dụ dùng passkey để đăng nhập

~~~kotlin
import android.app.Activity
import androidx.credentials.CredentialManager
import androidx.credentials.GetCredentialRequest
import androidx.credentials.GetPublicKeyCredentialOption
import androidx.credentials.PublicKeyCredential
import androidx.credentials.exceptions.GetCredentialCancellationException
import androidx.credentials.exceptions.GetCredentialException
import androidx.credentials.exceptions.NoCredentialException
import kotlinx.coroutines.CancellationException

class AndroidPasskeyGetter(
    private val manager: CredentialManager
) {
    suspend fun get(
        activity: Activity,
        optionsJson: String
    ): PlatformPasskeyResult {
        return try {
            val request = GetCredentialRequest(
                credentialOptions = listOf(
                    GetPublicKeyCredentialOption(
                        requestJson = optionsJson
                    )
                )
            )
            val response = manager.getCredential(
                context = activity,
                request = request
            )
            when (val credential = response.credential) {
                is PublicKeyCredential ->
                    PlatformPasskeyResult.ResponseJson(
                        credential.authenticationResponseJson
                    )
                else -> PlatformPasskeyResult.Failed(
                    "unexpected_credential_type"
                )
            }
        } catch (c: CancellationException) {
            throw c
        } catch (c: GetCredentialCancellationException) {
            PlatformPasskeyResult.Cancelled
        } catch (n: NoCredentialException) {
            PlatformPasskeyResult.Unavailable
        } catch (e: GetCredentialException) {
            PlatformPasskeyResult.Failed(
                "credential_provider_error"
            )
        }
    }
}
~~~

### 13.1. Đưa assertion tới backend, không tự đăng nhập trong View

~~~kotlin
suspend fun requestPasskeyLogin(
    activity: Activity,
    getter: AndroidPasskeyGetter,
    rp: PasskeyRelyingParty
): VerifiedSession? {
    val requestJson = rp.beginAuthentication()
    return when (val result = getter.get(
        activity, requestJson
    )) {
        is PlatformPasskeyResult.ResponseJson -> {
            // RP phải verify clientData, origin, rpId, signature,
            // challenge chưa dùng và account binding.
            rp.finishAuthentication(result.transientJson)
        }
        PlatformPasskeyResult.Cancelled,
        PlatformPasskeyResult.Unavailable -> null
        is PlatformPasskeyResult.Failed -> null
    }
}
~~~

**Chỉ `VerifiedSession` do RP trả** mới đủ điều kiện để AuthCoordinator xét cập nhật session. Ngay cả khi server trả success, ứng dụng còn phải kiểm tra **flow generation hiện hành** (ví dụ user chưa chuyển sang OTP khi response đang đến) rồi mới commit token một cách an toàn. Không đưa `VerifiedSession.sessionCredential` vào log, route params hoặc Compose state.

### 13.2. Xử lý cancellation và không có credential

| Kết quả Credential Manager | Ý nghĩa | Hành động UI |
|---|---|---|
| `CreateCredentialCancellationException` | Tạo passkey không hoàn tất do user/luồng xác thực bị hủy. | Không báo đã tạo; giữ nút Thử lại theo ý định user. |
| `GetCredentialCancellationException` | Chọn/sử dụng credential không được hoàn tất. | **Không tạo phiên mới**, không tự bật lại popup liên tục. |
| `NoCredentialException` | Không có credential phù hợp khả dụng theo điều kiện request/provider. | Hướng dẫn dùng phương thức dự phòng hoặc tạo passkey sau khi đăng nhập khác. |
| `GetPublicKeyCredentialDomException` và lỗi cấu hình khác | Request/protocol/provider có vấn đề theo chi tiết. | Phân loại, kiểm tra DAL/RP ID, không che lỗi cấu hình thành “Sai mật khẩu”. |
| Coroutine `CancellationException` | App/owner yêu cầu hủy tác vụ coroutine. | Ném lại tín hiệu cancel, không tự hiện lỗi đăng nhập sai. |
| RP verify fail | Server không chấp nhận WebAuthn response. | Không mở session, thông điệp phù hợp, không retry replay response. |

Tài liệu: [Android Credential Manager troubleshooting](https://developer.android.com/identity/sign-in/credential-manager-troubleshooting-guide).

`GetCredentialCancellationException` có thể bao hàm user chủ động đóng sheet hoặc request không được authorize vì lý do kỹ thuật; analytics chỉ phân loại kết quả ở mức đã định, **không tự gán mọi cancellation thành người dùng từ chối**. Trong bài thực hành, có thể ghi loại kết quả `cancelled` sau khi thật sự thực hiện thao tác hủy trên UI, nhưng không phỏng đoán lý do từ exception trong production.

## 14. Android: UI, lifecycle và Credential Manager

### 14.1. Không chạy request vì Compose recompose

Sai:

~~~kotlin
@Composable
fun BadLogin(getter: AndroidPasskeyGetter) {
    // SAI: Mỗi lần hàm composable chạy lại,
    // có nguy cơ mở một luồng đăng nhập mới.
    // getter.get(activity, optionsJson)
}
~~~

Đúng về hướng thiết kế:

~~~kotlin
@Composable
fun PasskeySignInButton(
    inProgress: Boolean,
    onSignInClick: () -> Unit
) {
    Button(
        onClick = onSignInClick,
        enabled = !inProgress
    ) {
        Text(
            if (inProgress) "Đang đăng nhập bằng passkey"
            else "Đăng nhập bằng passkey"
        )
    }
}
~~~

`onSignInClick` gọi ViewModel/AuthCoordinator, nơi kiểm soát **một luồng đang xử lý** và giữ flow ID; không gọi Credential Manager ngay trong thân Composable. Nút phải dễ chạm, có nhãn cho TalkBack và không trở nên “treo” khi user chọn hủy.

### 14.2. Owner của Activity khác owner của phiên

Credential Manager cần một `Activity`/context phù hợp để hiển thị UI, nhưng **session business logic** không nên thuộc một `Activity` tồn tại tạm thời. Nếu Activity bị tái tạo, tránh tạo một login flow mới chỉ vì `onCreate` chạy lại. Callback muộn phải so flow generation trước khi lưu session; nếu OS/protocol không khôi phục được request an toàn, **kết thúc flow cũ** và để user chủ động thử lại bằng challenge mới.

Không giữ reference đến Activity trong singleton `AuthRepository`, vì dễ gây leak. Coordinator có thể nhận host Activity cho từng invocation; kết quả nên trả thành domain outcome, không giữ `View` bên trong network callback.

### 14.3. Đăng nhập nhiều phương thức trong cùng màn hình

Một Credential Manager `GetCredentialRequest` có thể bao gồm passkey và password/Google options theo cấu hình của ứng dụng; nếu user chủ động chuyển sang phương thức khác đang có một passkey flow, app cần:

1. **Vô hiệu flow ID cũ** ở state holder ngay.
2. Yêu cầu cancel UI/task cũ khi API cho phép, không giả định luôn dừng một callback đã gần hoàn tất.
3. Tạo một **challenge/transaction mới** cho phương thức được chọn (nếu phương thức yêu cầu).
4. Không commit session từ callback cũ cho dù nó trở về sau.
5. Khi backend có thể đã cấp session cho flow cũ, có cơ chế **revoke/discard token hoặc reconcile** theo policy mà không ghi ra log.

### 14.4. Khi nào dùng `preferImmediatelyAvailableCredentials`?

Một số phiên bản API hỗ trợ truy vấn các credential có thể dùng ngay để gợi ý đăng nhập ít gây gián đoạn. Tuy nhiên, bật lựa chọn “chỉ credential sẵn có” có thể khiến luồng **không hiện đường xác thực từ thiết bị khác** và báo không có credential sớm. Với ca đổi thiết bị trong thực hành, hãy chạy **luồng đăng nhập chủ động phù hợp hỗ trợ cross-device**, không dùng cờ tối ưu hóa UI rồi kết luận passkey không tồn tại.

Phân biệt **NoCredential** với **chưa cài provider**, **chưa đồng bộ account**, **không được phép domain**, **credential chỉ có trên thiết bị khác**; mỗi nguyên nhân cần cách khắc phục khác.

## 15. iOS: chuẩn bị AuthenticationServices và Associated Domains

Apple cung cấp **AuthenticationServices** để tạo và dùng passkeys trong native app. Phần chủ đạo của nền tảng là:

- `ASAuthorizationPlatformPublicKeyCredentialProvider(relyingPartyIdentifier:)` để tạo request cho RP.
- `createCredentialRegistrationRequest(challenge:name:userID:)` cho đăng ký.
- `createCredentialAssertionRequest(challenge:)` cho xác thực.
- `ASAuthorizationController(authorizationRequests:)` để hệ điều hành điều phối sheet.
- `ASAuthorizationControllerDelegate` nhận kết quả thành công/lỗi.
- `ASAuthorizationControllerPresentationContextProviding` trả presentation anchor thuộc **scene/window hiện hành**.

**Không nhúng private key vào ứng dụng.** `AuthenticationServices` đưa ra credential representation cần gửi cho RP; server vẫn quyết định acceptance/session.

### 15.1. Checklist iOS

1. RP domain, user handle và server challenge được định nghĩa theo WebAuthn.
2. App bật **Associated Domains** entitlement, có `webcredentials:notes.example.org`; domain phục vụ Apple App Site Association với cấu hình ứng dụng đúng.
3. Signing Team/Bundle ID và server RP ID đúng; thử trên build đã ký tương ứng.
4. Server xác minh origin và RP ID theo client/đúng contract, không bỏ qua vì request đến từ iOS.
5. Controller/delegate/presentation anchor được **giữ sống** trong thời gian sheet chạy; không tạo một controller mỗi lần SwiftUI `body` được đánh giá.
6. Token/session response từ server được lưu qua **SessionRepository/Keychain** theo policy, không lẫn với passkey private key đang do provider giữ.
7. Có luồng hủy và fallback khi người dùng không có credential phù hợp hoặc thiết bị/provider chưa sẵn sàng.
8. Test trong **nhiều window scenes** nếu iPadOS app hỗ trợ, để login response không đi nhầm cửa sổ/tài khoản.

### 15.2. Tham số registration cần được giải mã đúng

Android nhận **JSON options** do server trả. Trên iOS, các API platform provider thường cần **`Data` của challenge và user ID**. Nếu server trả Base64URL, client phải **giải mã Base64URL thành bytes**, không truyền chuỗi ký tự ASCII của Base64URL như challenge.

Ví dụ minh họa helper:

~~~swift
import Foundation

enum Base64URLError: Error {
    case invalidEncoding
}

func decodeBase64URL(_ value: String) throws -> Data {
    let normalized = value
        .replacingOccurrences(of: "-", with: "+")
        .replacingOccurrences(of: "_", with: "/")
    let padding = String(
        repeating: "=",
        count: (4 - normalized.count % 4) % 4
    )
    guard let data = Data(
        base64Encoded: normalized + padding
    ) else {
        throw Base64URLError.invalidEncoding
    }
    return data
}

func encodeBase64URL(_ data: Data) -> String {
    data.base64EncodedString()
        .replacingOccurrences(of: "+", with: "-")
        .replacingOccurrences(of: "/", with: "_")
        .replacingOccurrences(of: "=", with: "")
}
~~~

Đây là helper cho **định dạng Base64URL không padding**. Production cần giới hạn độ dài và schema validation theo WebAuthn, không đưa blob thô vào log/analytics.

## 16. iOS: tạo passkey bằng Registration Request

### 16.1. Tạo request, rồi mở controller

~~~swift
import AuthenticationServices
import Foundation

func makePlatformRegistrationRequest(
    rpID: String,
    challenge: Data,
    userHandle: Data
) -> ASAuthorizationPlatformPublicKeyCredentialRegistrationRequest {
    let provider =
        ASAuthorizationPlatformPublicKeyCredentialProvider(
            relyingPartyIdentifier: rpID
        )
    return provider.createCredentialRegistrationRequest(
        challenge: challenge,
        name: "account-A",
        userID: userHandle
    )
}

// Code gọi bên trong presentation coordinator có owner:
let registrationRequest = makePlatformRegistrationRequest(
    rpID: "notes.example.org",
    challenge: serverChallengeBytes,
    userHandle: serverUserHandleBytes
)
let controller = ASAuthorizationController(
    authorizationRequests: [registrationRequest]
)
controller.delegate = passkeyDelegate
controller.presentationContextProvider = passkeyPresenter
// Giữ controller/delegate/presenter sống cho tới completion.
controller.performRequests()
~~~

`serverChallengeBytes` và `serverUserHandleBytes` là **Data được decode từ response của máy chủ**; `passkeyDelegate`/`passkeyPresenter` là đối tượng do ứng dụng xây dựng, với lifetime đủ dài và presentation anchor đúng scene. Mẫu trên là **đoạn hướng dẫn nối API**, chưa phải tệp Swift độc lập có thể build vì các dependency/instance nằm ở coordinator.

**Không tạo passkey của A bằng cách tự chọn userHandle random tại client.** Server đã biết tài khoản A và phải phát handle đúng; client chỉ truyền vào request.

### 16.2. Kết quả registration từ delegate

Khi `authorizationController(controller:didCompleteWithAuthorization:)` chạy, kiểm tra credential type:

~~~swift
func handleRegistrationAuthorization(
    _ authorization: ASAuthorization
) throws -> RegistrationPayload {
    guard let credential = authorization.credential
        as? ASAuthorizationPlatformPublicKeyCredentialRegistration,
          let attestation = credential.rawAttestationObject
    else {
        throw PasskeyFlowError.unexpectedCredential
    }

    return RegistrationPayload(
        credentialId: encodeBase64URL(credential.credentialID),
        clientDataJSON: encodeBase64URL(
            credential.rawClientDataJSON
        ),
        attestationObject: encodeBase64URL(attestation)
    )
}

struct RegistrationPayload {
    let credentialId: String
    let clientDataJSON: String
    let attestationObject: String
}

enum PasskeyFlowError: Error {
    case unexpectedCredential
}
~~~

`ASAuthorizationPlatformPublicKeyCredentialRegistration` chứa những trường cần thiết để gửi về RP; `rawAttestationObject` là optional theo API nên phải xử lý thiếu dữ liệu dựa trên contract/server. Kiểu `RegistrationPayload` ở đây mô tả **payload nội bộ tạm**, không phải log. Server tiếp tục verify `webauthn.create`, challenge, origin, RP ID và các chính sách. **Chỉ sau server ACK** mới báo “Đã tạo passkey”.

### 16.3. Không mặc định registration tạo session mới

Nếu A đang đăng nhập bằng phương thức khác để thêm passkey, bước này chỉ gắn credential vào A. Nếu đăng ký passkey là một phần tạo tài khoản, backend có thể cấp session sau khi hoàn tất một flow signup được xác thực. Cả hai cách đều phải **có định nghĩa ở server**, không phải “cứ delegate success là Login”.

## 17. iOS: sử dụng passkey bằng Assertion Request

### 17.1. Yêu cầu đăng nhập

~~~swift
import AuthenticationServices

func makePlatformAssertionRequest(
    rpID: String,
    challenge: Data
) -> ASAuthorizationPlatformPublicKeyCredentialAssertionRequest {
    let provider =
        ASAuthorizationPlatformPublicKeyCredentialProvider(
            relyingPartyIdentifier: rpID
        )
    return provider.createCredentialAssertionRequest(
        challenge: challenge
    )
}

let assertionRequest = makePlatformAssertionRequest(
    rpID: "notes.example.org",
    challenge: loginChallengeBytes
)
let controller = ASAuthorizationController(
    authorizationRequests: [assertionRequest]
)
controller.delegate = passkeyDelegate
controller.presentationContextProvider = passkeyPresenter
controller.performRequests()
~~~

`loginChallengeBytes` là challenge **mới cho authentication**, không dùng lại bytes từ registration. Tương tự Android, server phải có pending ceremony record gắn với challenge đó.

### 17.2. Chuyển assertion về format server hiểu

~~~swift
struct AssertionPayload {
    let credentialId: String
    let clientDataJSON: String
    let authenticatorData: String
    let signature: String
    let userHandle: String?
}

func handleAssertionAuthorization(
    _ authorization: ASAuthorization
) throws -> AssertionPayload {
    guard let credential = authorization.credential
        as? ASAuthorizationPlatformPublicKeyCredentialAssertion
    else {
        throw PasskeyFlowError.unexpectedCredential
    }

    return AssertionPayload(
        credentialId: encodeBase64URL(credential.credentialID),
        clientDataJSON: encodeBase64URL(
            credential.rawClientDataJSON
        ),
        authenticatorData: encodeBase64URL(
            credential.rawAuthenticatorData
        ),
        signature: encodeBase64URL(
            credential.signature
        ),
        userHandle: credential.userID.map(encodeBase64URL)
    )
}
~~~

Ví dụ là **payload logic**, không bảo đảm JSON key giống hệt thư viện WebAuthn server đang dùng. HTTP adapter cần map field sang định dạng WebAuthn response đúng contract, kiểm soát Base64URL và optional values, **không serialize `Data` thành description string**. Một số framework/API dùng implicitly unwrapped optional cho `signature`/`rawAuthenticatorData`; cần xử lý malformed result đúng kiểu và không crash nếu dữ liệu thiếu.

**Không bao giờ tạo `Authenticated(A)` ở đây.** App phải gọi RP server `finishAuthentication`, nhận kết quả đã được verify và kiểm tra **flow generation** vẫn hiện hành trước khi commit session.

### 17.3. Delegate callback có hai kết cục rõ

~~~swift
// Skeleton của delegate, dùng bên trong coordinator có owner.
func authorizationController(
    controller: ASAuthorizationController,
    didCompleteWithAuthorization authorization: ASAuthorization
) {
    // 1. Xác định flow ID hiện hành và loại registration/assertion.
    // 2. Chuyển credential đúng kiểu thành transient payload.
    // 3. Gửi server verify, không log payload.
    // 4. Chỉ commit session khi verify PASS và flow còn là current.
}

func authorizationController(
    controller: ASAuthorizationController,
    didCompleteWithError error: Error
) {
    // 1. Phân biệt cancel và lỗi cấu hình/provider.
    // 2. Kết thúc flow hiện hành, không tạo session.
    // 3. Cho user chủ động thử lại hoặc chọn fallback.
}
~~~

Trên Swift 6 strict concurrency, delegate, callback từ framework và actor isolation của ViewModel phải được tổ chức đúng; đừng tùy ý gán `@MainActor` vào một protocol delegate rồi coi như callback framework tự được gọi trên actor đó theo mọi target. Đẩy việc cập nhật UI sang MainActor và dùng flow identity để kiểm soát kết quả đến muộn.

## 18. iOS: cancellation, presentation context và tài khoản khác

### 18.1. Xử lý user hủy

Hộp thoại chọn passkey có thể được đóng mà không chọn credential. AuthenticationServices báo lỗi theo `ASAuthorizationControllerDelegate`, thường với `ASAuthorizationError.Code.canceled` cho trường hợp hủy do user. UI nên:

- Kết thúc trạng thái đang chọn passkey.
- **Không gửi assertion giả và không mở phiên mới**.
- Giữ nút **“Thử lại”** hoặc đường **“Dùng phương thức khác”**.
- Không mở lại sheet ngay trong callback lỗi (tránh vòng popup).
- Không xóa dữ liệu tài khoản đã có hay logout một session đang hoạt động nếu đó chỉ là hủy thêm credential.

Một `canceled` trong framework là **thông tin về một authorization attempt**, không tự chứng minh người dùng muốn xóa tài khoản hoặc hủy tất cả phiên. Nếu request đã kịp gửi server trước khi UI bị cancel, phải theo dõi **kết quả backend và flow ownership** một cách riêng.

### 18.2. Presentation anchor đúng scene

`ASAuthorizationControllerPresentationContextProviding` yêu cầu app cung cấp **`ASPresentationAnchor`** (thường là `UIWindow` tương ứng). Trong ứng dụng iPad hỗ trợ nhiều cửa sổ, không tùy tiện lấy `UIApplication.shared.windows.first` của scene khác. Coordinator nhận window/scene từ nơi user đã bấm login và giữ strong reference đến controller/delegate cho tới completion; tránh sheet không hiển thị hoặc callback gắn owner sai.

### 18.3. AutoFill/conditional UI và chủ động đăng nhập

AuthenticationServices có cơ chế passkey AutoFill gợi ý cho input phù hợp khi ứng dụng hỗ trợ. Một màn hình đăng nhập còn có lựa chọn passkey chủ động, giúp user thực hiện **cross-device authentication/fallback** theo provider/OS. Khi ca thử yêu cầu đổi thiết bị, đừng chỉ thử AutoFill và kết luận “không có passkey” vì provider chưa đưa gợi ý.

### 18.4. AuthenticationServices không chỉ có platform passkeys

Hệ sinh thái Apple còn có các request cho security key và các loại credential khác. `ASAuthorizationPlatformPublicKeyCredentialProvider` tập trung vào platform credential; nếu sản phẩm cần thiết bị/hardware security key hoặc phương thức ngoài platform, phải dùng API/flow được hỗ trợ tương ứng. **Không bảo đảm mọi loại passkey/security key được trả cùng Swift class**; delegate cần xét credential type thực.

## 19. Đổi thiết bị: có thể đồng bộ, xác thực chéo hoặc cần fallback

Đây là ca **C3 — Đổi thiết bị** trong tình huống thực hành. Cần ghi rõ **thiết bị thứ hai có truy cập được passkey không**, không tự suy luận “đã tạo trên thiết bị 1 thì thiết bị 2 chắc chắn dùng được”.

### 19.1. Những khả năng hợp lệ

| Kết quả ở thiết bị thứ hai | Giải thích có thể | Hướng UX |
|---|---|---|
| **Passkey xuất hiện và đăng nhập được** | Provider hỗ trợ **synced passkey** và dữ liệu đã có mặt trên thiết bị 2. | Gửi assertion server; verify rồi mở phiên A. |
| **Passkey không hiển thị cục bộ nhưng có cross-device option** | Hệ điều hành/provider có cơ chế dùng thiết bị khác (ví dụ QR/hybrid) khi phù hợp. | Hướng dẫn dùng thiết bị giữ passkey; xác minh RP server như thường. |
| **Không có passkey sẵn có/cross-device không hỗ trợ** | Provider/account/OS/config chưa đồng bộ hoặc policy không cho phép. | Cho A **đăng nhập bằng phương thức dự phòng**, rồi đăng ký passkey mới trên thiết bị 2. |
| **Có credential nhưng server từ chối** | Challenge/origin/RP/credential có vấn đề, credential revoked hoặc không thuộc A. | Không mở phiên; chẩn đoán hợp đồng, không đổ lỗi cho “sinh trắc học”. |
| **Người dùng hủy chuyển thiết bị** | Không hoàn tất assertion. | Giữ Unauthenticated, có nút thử lại. |

**Quan trọng:** cơ chế cross-device có thể dùng QR và xác minh gần thiết bị qua Bluetooth theo **hybrid protocol** nếu nền tảng/provider hỗ trợ; một số flow yêu cầu cả hai thiết bị kết nối mạng và các điều kiện thiết bị khác. Không khẳng định mọi cặp Android ↔ iOS đều có QR, không hứa passkey tự được sao chép sang provider kia.

### 19.2. Synced passkey khác device-bound credential

Một credential có thể được đồng bộ bởi nhà cung cấp hoặc chỉ nằm trên một authenticator/thiết bị. Những cặp thiết bị/provider khác nhau không luôn có cùng bộ thông tin. Backend nên cho A quản lý **nhiều credential records**, thu hồi thiết bị mất và có **recovery/fallback** phù hợp; không giả định một credential ID tồn tại trên tất cả thiết bị.

### 19.3. So sánh hai nền tảng khi thử đổi thiết bị

| **Credential Manager — Android** | **AuthenticationServices — iOS** |
|---|---|
| Quan sát có `PublicKeyCredential` được provider đề xuất trên thiết bị Android thử hay không. | Quan sát có `ASAuthorizationPlatformPublicKeyCredentialAssertion` được cung cấp cho RP trên thiết bị iOS thử hay không. |
| Nếu không có, kiểm tra provider/account, Digital Asset Links và đường đăng nhập từ thiết bị khác khi supported. | Nếu không có, kiểm tra Keychain/provider, Associated Domains, OS setup và đường đăng nhập bằng thiết bị khác khi supported. |
| Khi đăng nhập bằng credential từ thiết bị khác, vẫn phải gửi assertion server verify; UI success không đủ. | Tương tự, server verify trước khi commit session A. |
| Nếu không khả dụng, dùng phương thức dự phòng của A, sau đó có thể tạo thêm passkey mới. | Tương tự; không nhầm fallback login thành “passkey đã đồng bộ”. |

Nguồn tham khảo: [passkeys.dev — Device Support](https://passkeys.dev/device-support/), [Android passkey architecture](https://developer.android.com/identity/passkeys/architecture) và [Apple Supporting passkeys](https://developer.apple.com/documentation/authenticationservices/supporting-passkeys).

## 20. Đổi phương thức đăng nhập giữa chừng: callback cũ không được thay phiên mới

Ca **C4 — Thay phương thức đăng nhập giữa chừng** yêu cầu **đóng luồng cũ** và bảo đảm phản hồi về trễ **không thay phiên đã chọn**. Đây là bài toán **async concurrency và quyền sở hữu login transaction**, không riêng Credential Manager hay AuthenticationServices.

### 20.1. Một race có thể xảy ra

~~~mermaid
sequenceDiagram
    participant U as Người dùng A
    participant SC as AuthCoordinator
    participant P as Passkey provider
    participant RP as Server
    participant F as Phương thức dự phòng
    U->>SC: Chọn passkey: flow P1
    SC->>RP: Begin passkey -> challenge C1
    SC->>P: Chờ chọn credential
    U->>SC: Chuyển sang dự phòng: flow F2
    SC->>SC: Generation tăng, P1 bị superseded
    SC--xP: Yêu cầu đóng/cancel UI cũ khi có API
    SC->>F: Bắt đầu F2
    F-->>SC: F2 đã được server xác minh
    SC->>SC: Commit session của flow F2
    P-->>SC: Callback của P1 về muộn
    SC->>SC: Ignore stale P1; không thay session F2
~~~

**Không dựa duy nhất vào việc bấm Cancel:** cancellation của UI/task có thể xảy ra sau khi provider đã tạo response hoặc RP đã chấp nhận request. Vì thế, response nào cũng phải có **flow ID/generation** ở app; server cần TTL và có thể invalidate pending challenge nếu client thông báo hủy, nhưng vẫn phải đảm bảo chống replay/double session bằng trạng thái một lần.

### 20.2. State machine phía client

~~~mermaid
stateDiagram-v2
    [*] --> Unauthenticated
    Unauthenticated --> RequestingChallenge: Chọn passkey
    RequestingChallenge --> AwaitingProvider: Nhận challenge mới
    AwaitingProvider --> VerifyingServer: OS/provider trả assertion
    VerifyingServer --> AuthenticatedA: Server PASS và flow current
    AwaitingProvider --> Cancelled: User đóng sheet
    AwaitingProvider --> Superseded: Chọn phương thức khác
    RequestingChallenge --> Superseded: Chọn phương thức khác
    VerifyingServer --> Superseded: Chọn phương thức khác
    Superseded --> AlternativeInProgress: Bắt đầu flow mới
    AlternativeInProgress --> AuthenticatedA: Alternative verify PASS
    Cancelled --> Unauthenticated: Cho user thử lại
    VerifyingServer --> Unauthenticated: Verify FAIL xác định
    AuthenticatedA --> [*]
~~~

Nếu đã có **phiên cũ** trước khi bắt đầu thêm passkey hoặc reauthentication, state “Cancelled” có thể quay lại **phiên cũ** theo policy thay vì Unauthenticated. Bài thực hành dùng flow đăng nhập chưa có phiên A mới, nên kỳ vọng **không có phiên mới khi hủy**.

### 20.3. Generation guard dạng Kotlin

~~~kotlin
// Được gọi từ Main dispatcher, không gọi đồng thời từ nhiều threads.
class LoginAttemptGate {
    private var generation: Long = 0L
    private var activeMethod: String? = null

    fun begin(method: String): Long {
        generation += 1
        activeMethod = method
        return generation
    }

    fun isCurrent(captured: Long, method: String): Boolean =
        captured == generation && method == activeMethod

    fun cancelCurrent() {
        generation += 1
        activeMethod = null
    }
}
~~~

Áp dụng ở state holder:

~~~kotlin
val attemptId = gate.begin("passkey")
val options = relyingParty.beginAuthentication()
if (!gate.isCurrent(attemptId, "passkey")) return

val result = getter.get(activity, options)
if (!gate.isCurrent(attemptId, "passkey")) return

if (result is PlatformPasskeyResult.ResponseJson) {
    val verified = relyingParty.finishAuthentication(
        result.transientJson
    )
    if (!gate.isCurrent(attemptId, "passkey")) return
    sessionCoordinator.commitVerifiedSession(
        attemptId, verified
    )
}
~~~

`sessionCoordinator.commitVerifiedSession` là API kiến trúc minh họa; **nó cần tự thực hiện guard và cập nhật credential một cách atomic theo session generation**, không được dựa vào kiểm tra `isCurrent` phía trước rồi `await`/ghi storage không đồng bộ sau đó. Trong app nhiều process/scene, gate phải có owner/synchronization rõ hơn một field thông thường.

### 20.4. Swift và actor isolation

~~~swift
@MainActor
final class LoginAttemptGate {
    private var generation = 0
    private var activeMethod: String?

    func begin(method: String) -> Int {
        generation += 1
        activeMethod = method
        return generation
    }

    func isCurrent(_ id: Int, method: String) -> Bool {
        id == generation && method == activeMethod
    }

    func cancelCurrent() {
        generation += 1
        activeMethod = nil
    }
}
~~~

`@MainActor` serialize truy cập của gate, nhưng Swift actor có thể **reentrant qua `await`**. Khi nhận response từ server, chỉ commit session nếu một **operation/session version** vẫn hợp lệ tại điểm lưu credential, kể cả khi user đã chuyển từ passkey sang password/OTP trong thời gian đó.

### 20.5. Kết quả server của flow cũ cần xử lý thế nào?

Nếu app đã gửi assertion và server **đã cấp session** trước khi người dùng đổi phương thức, client phải **không hiển thị phiên cũ**. Nếu backend có revocation và trả token/session ID, coordinator có thể từ chối hoặc thu hồi credential của abandoned flow theo policy. Không ghi token cũ vào storage rồi mới xóa không chắc chắn; tránh log response thô. **Chống replay tại server** vẫn bắt buộc, vì bỏ callback ở client không đủ chặn request bị gửi lại.

## 21. Thiết kế UI và khả năng tiếp cận

### 21.1. UX không giả định tất cả user có sinh trắc học

Màn hình đăng nhập nên hiển thị lựa chọn rõ **“Đăng nhập bằng passkey”**, đồng thời có **“Dùng phương thức khác”** nếu sản phẩm hỗ trợ. Tránh chỉ ghi “Dùng Face ID” cho một flow passkey dùng được trên nhiều thiết bị: người dùng có thể mở bằng vân tay, PIN, mã khóa hoặc dùng điện thoại khác.

| Trạng thái | Thông báo nên dùng | Hành động |
|---|---|---|
| Chưa bắt đầu. | “Đăng nhập bằng passkey”. | Bắt đầu khi user nhấn. |
| Đang lấy challenge. | “Đang chuẩn bị xác thực”. | Có thể dừng/hủy theo policy. |
| Đang chọn credential. | Hộp thoại hệ thống; app có trạng thái chờ. | Không mở nhiều sheet. |
| Đã nhận assertion, chờ server. | “Đang kiểm tra đăng nhập”. | Không báo đã đăng nhập ngay. |
| Server verify PASS. | “Đã đăng nhập”. | Mở phiên A nếu flow hiện hành. |
| User hủy. | “Bạn chưa đăng nhập. Có thể thử lại”. | Thử lại **chủ động**, không tự popup. |
| Không có passkey. | “Không tìm thấy passkey khả dụng trên thiết bị này”. | Thử thiết bị khác hoặc fallback. |
| Server từ chối assertion. | “Không xác minh được lượt đăng nhập. Hãy thử lại”. | Challenge **mới**, không gửi response cũ. |
| Flow bị thay thế. | Trạng thái thuộc phương thức vừa chọn. | Không cho callback cũ đổi màn hình. |

### 21.2. Accessibility

- Android: nút `Button`/`Compose Button` có text rõ, trạng thái loading bằng chữ; TalkBack có tên hành động. Không dùng chỉ màu xanh để báo login thành công.
- iOS: SwiftUI/UIKit có accessible label, VoiceOver; không tự chiếm focus của system passkey sheet hoặc lặp announcement khi UI re-render.
- Cả hai: chữ lớn, màn hình hẹp, iPad window resized, điều hướng bằng bàn phím/AssistiveTouch/Switch Control vẫn truy cập được “Dùng phương thức khác”.
- Khi hủy, không đổ lỗi “Bạn đăng nhập sai” nếu user chỉ đóng chooser.
- Khi không có credential, không tiết lộ một passkey/account cụ thể đang tồn tại ở server nếu threat model chống enumeration yêu cầu ẩn.
- Không buộc người dùng phải đăng nhập lại từ đầu mỗi lần mất mạng trong khi đang ở trạng thái credential không cần refresh, trừ chính sách session thật sự yêu cầu.

### 21.3. Không spam trình đọc màn hình

Nếu RP verify lâu, hãy cho người dùng biết “Đang kiểm tra” nhưng không phát hàng chục live-region announcements mỗi giây. Khi kết quả đến, hiển thị **đã đăng nhập**, **đã hủy** hoặc **chưa xác minh**. UI state nên được map từ domain outcome, không từ nội dung thô của WebAuthn assertion.

## 22. Bài thực hành “Theo dõi một lượt đăng nhập bằng passkey” — thiết lập

**Mã tình huống:** `dang-nhap-bang-passkey`. Đây là phần thực hành được giao, dùng **tài khoản thử A** và **hai thiết bị thử**, không thêm tài khoản bắt buộc hoặc tình huống nghiệp vụ khác. Để dễ đối chiếu hai SDK, có thể bố trí:

- **Thiết bị thử 1:** Android với Credential Manager và credential provider được thiết lập phù hợp.
- **Thiết bị thử 2:** iPhone/iPad với AuthenticationServices và Associated Domains hợp lệ.

Nếu lab có hai thiết bị cùng nền tảng để kiểm tra một SDK trước, vẫn giữ hai cột so sánh và **không điền kết quả thực tế của nền tảng chưa chạy**. Khi sử dụng passkey giữa Android/iOS, khả năng sử dụng phải dựa trên **provider/cross-device support thực tế**, không coi là đương nhiên.

### 22.1. Điều kiện bắt đầu

1. Backend thử kiểm soát RP `notes.example.org` (thay bằng domain lab hợp lệ), có khả năng **begin registration**, **finish registration**, **begin authentication**, **finish authentication**.
2. Mỗi begin cấp **challenge mới**, bảo vệ pending state theo ceremony type, TTL, account A/không có account khi discoverable, RP ID và allowed origins.
3. Server có dữ liệu phân biệt **chưa xử lý** và **đã dùng**, có cơ chế **atomic consume**; kiểm tra không tạo thêm session khi replay.
4. Có thể chuẩn bị A ở trạng thái được phép đăng ký passkey qua signup hoặc một phương thức đăng nhập hiện có. Nếu passkey đã tồn tại, cần biết điều đó để chọn flow phù hợp, **không cần ghi credential ID vào nhật ký**.
5. Client có hai nhánh **Credential Manager** và **AuthenticationServices**, UI có nút “Đăng nhập bằng passkey” và phương thức dự phòng được lab hỗ trợ.
6. Có cách **đổi phương thức đang chọn** và tạo tình huống response đến chậm để test stale callback.
7. Nếu cần phát lại assertion ở C5, test harness chỉ **giữ WebAuthn response tạm trong bộ nhớ** với quyền truy cập kiểm soát; xóa khỏi bộ nhớ sau test, không ghi vào log/file/báo cáo.
8. Chuẩn bị quan sát rằng phiên A chỉ mở **sau khi backend verify**, không dùng việc sheet đóng làm điều kiện PASS.

### 22.2. Hợp đồng nhật ký và quyền riêng tư

Chỉ lưu **ba trường** trong nhật ký thực hành:

~~~text
case_code,result_type,time
~~~

Ví dụ **định dạng dự kiến, không phải các lần thử đã chạy**:

~~~text
C1,verified_success,<thoi-diem-thuc-te>
C2,cancelled,<thoi-diem-thuc-te>
C3,fallback_used,<thoi-diem-thuc-te>
C4,superseded_ignored,<thoi-diem-thuc-te>
C5,replay_rejected,<thoi-diem-thuc-te>
~~~

Khi chạy thật, thay placeholder bằng kết quả **đã quan sát** và thời gian thực theo một format thống nhất (ví dụ ISO 8601 với timezone offset). Nếu C3 thực tế đăng nhập được bằng synced passkey, **không ghi `fallback_used`**; ghi loại kết quả chính xác như `cross_device_success` hoặc `synced_passkey_success` theo taxonomy nhóm đã thống nhất. Những dòng trên **chỉ là mẫu format**, không tuyên bố đã kiểm thử.

Không lưu `credentialID`, raw assertion/attestation, `clientDataJSON`, authenticator data, public/private key, chữ ký, challenge, user handle, access/refresh token, QR/OTP, email hay mật khẩu trong nhật ký hoặc báo cáo. **Máy chủ vẫn cần lưu challenge/credential record được bảo vệ để verify**, nhưng đó là **state vận hành** chứ không thuộc log thực hành. Để đối chiếu backend, dùng kết quả chấp nhận/từ chối và **số phiên mới trước/sau** qua test assertion hoặc thống kê có kiểm soát; không in payload.

### 22.3. Quy tắc chấm PASS/FAIL

Một ca PASS khi **state UI, số phiên mới ở server và kết quả verify** phù hợp với yêu cầu ca, không phải chỉ vì app không crash. Với C3, PASS có thể là **đăng nhập thành công bằng passkey trên thiết bị 2** hoặc **ghi nhận chính xác việc không khả dụng và hoàn thành fallback theo chính sách**, tùy điều kiện thiết bị. **Không ép kết quả “đồng bộ thành công” khi provider thực tế không hỗ trợ**.

### 22.4. Không đo nhiều ca trên cùng một trạng thái phiên chưa dọn

Trước mỗi ca, xác định trạng thái session của tài khoản A và backend challenge store. Nếu C1 vừa đăng nhập thành công, **kết thúc phiên thử theo cách an toàn** trước khi kiểm tra C2 hủy đăng nhập, nếu không C2 có thể trông như đã đăng nhập vì phiên **cũ**, không phải vì lần hủy mở phiên mới.

Không tái dùng challenge **giữa các ca**. Ngoại lệ C5 cố ý **gửi lại chính response đã xử lý** để xác nhận bị từ chối; đó là phép thử replay đối với **cùng challenge đã dùng**, không phải một lần begin mới.

### 22.5. Mốc thời gian cần ghi như thế nào?

Người thực hành không phải đo độ trễ network nếu đề không yêu cầu; trường `time` chỉ ghi **thời điểm xảy ra kết quả**. Có thể ghi một timestamp cho mỗi event cuối theo mã ca. Nếu ghi nhiều lần trong cùng ca, vẫn chỉ gồm ba trường `case_code,result_type,time` trên mỗi dòng, không thêm nội dung bí mật.

## 23. Thực hành năm ca: quy trình và hai cột đối chiếu bắt buộc

Phần này triển khai **đúng năm ca đã giao**. Thực hiện từng ca độc lập ở Android và iOS trong khả năng lab; **không ghi “đạt” thay cho phần chưa thử**. Trong mỗi ca, kiểm tra cả **trạng thái app** và **server đã cấp phiên A mới hay chưa**.

### C1. Tạo passkey và đăng nhập thành công

**Chuẩn bị:** tài khoản thử A có quyền tạo passkey theo backend; chọn thiết bị thử có provider và association RP hợp lệ.

1. Server cấp **challenge registration mới** cho A.
2. App mở UI provider để tạo passkey; người thử đồng ý.
3. App gửi registration response cho RP; RP verify và lưu public key, đánh dấu challenge dùng.
4. Chỉ sau RP ACK mới ghi nhận “đã tạo passkey”. Nếu A đang có session để đăng ký, kết thúc phiên thử đó trước lượt login độc lập.
5. Server cấp **challenge authentication mới** (khác registration).
6. App gọi đăng nhập passkey, người thử chọn credential của A; gửi assertion về RP.
7. Server verify assertion và tiêu thụ challenge; **chỉ lúc này** app mở **phiên A mới**.
8. Đối chiếu dữ liệu của phiên mới thuộc đúng A, không phải account khác hoặc session đã tồn tại từ setup.

**Điểm quan sát quan trọng:** tại thời điểm OS provider trả response nhưng server chưa verify, state vẫn là `VerifyingServer`, **chưa được xem là Authenticated(A)**.

### C2. Hủy trong hộp thoại chọn tài khoản

**Chuẩn bị:** app ở trạng thái **không có phiên A mới**, bắt đầu một authentication challenge mới.

1. Nhấn “Đăng nhập bằng passkey” để mở account chooser.
2. Trong sheet, **hủy/đóng hộp thoại**, không chọn credential.
3. Kiểm tra app nhận callback/exception hủy và trở về **Unauthenticated hoặc trạng thái trước khi bắt đầu**.
4. Kiểm tra RP **không có session A mới** do lần hủy; challenge có thể để hết hạn hoặc invalidated theo policy.
5. Nút “Thử lại”/“Đăng nhập bằng passkey” vẫn khả dụng và chỉ mở flow mới **khi user chủ động bấm**.

**Không chấp nhận:** app tự mở lại sheet vô hạn, thông báo “Sai mật khẩu”, hoặc đánh dấu Authenticated(A) dù không có assertion được server chấp nhận.

### C3. Đổi thiết bị

**Chuẩn bị:** passkey của A đã được tạo trên thiết bị 1; chuyển sang thiết bị thử 2. **Không tự tạo một passkey mới trên thiết bị 2 trước khi thử khả năng truy cập credential cũ**, nếu mục tiêu đang quan sát tính khả dụng qua thiết bị.

1. Ghi nhận **thiết bị 2 có nhìn thấy/sử dụng được passkey không**: `Có`, `Không` hoặc `Chưa kiểm thử`. Đây là **dữ kiện quan sát**, không phải suy luận theo OS logo.
2. Nếu **có passkey đã đồng bộ**, thực hiện login và chỉ mở A sau RP verify.
3. Nếu **không có passkey cục bộ nhưng có xác thực chéo thiết bị được hỗ trợ**, thử flow sử dụng thiết bị giữ passkey theo hướng dẫn OS/provider, rồi verify server.
4. Nếu **không có đường passkey khả dụng**, dùng **phương thức dự phòng đã chuẩn bị**, đăng nhập A theo backend policy. Sau đó có thể tạo thêm passkey riêng cho thiết bị 2 nếu sản phẩm cho phép — nhưng phải ghi rõ đây là **credential mới**, không phải chứng cứ credential cũ đã đồng bộ.
   **Dù thiết bị 2 dùng được passkey**, trong môi trường thử vẫn cần **thực hiện riêng đường dự phòng** bằng cách chủ động chọn phương thức khác theo UI và policy; không cần xóa credential hoặc cố tình phá cấu hình provider để tạo lỗi.
5. Kiểm tra trên cả Android và iOS khả năng không xuất hiện gợi ý AutoFill không đồng nghĩa chắc chắn provider không có passkey; thử đường đăng nhập chủ động/cross-device khi phù hợp.

**Đầu ra cần có:** phát biểu rõ **“Thiết bị 2: có/không/chưa kiểm thử truy cập passkey ban đầu”** và **“Có/không dùng phương thức dự phòng”** trong bảng trạng thái. Khi ghi log, chỉ dùng loại kết quả tổng hợp như `synced_passkey_success`, `cross_device_success`, `fallback_success` hoặc `no_credential`, **không ghi credential ID/provider account**.

### C4. Thay phương thức đăng nhập giữa chừng

**Chuẩn bị:** có một phương thức dự phòng hợp lệ cho A và có khả năng làm chậm một phần request/callback trong môi trường thử.

1. Bắt đầu login bằng passkey với challenge mới, ký hiệu nội bộ **P1**.
2. Trước khi P1 hoàn thành, người thử chọn **phương thức đăng nhập khác**, ký hiệu **F2**.
3. Coordinator **đóng/hủy UI flow P1 khi có thể**, tăng session/flow generation và bắt đầu F2.
4. Hoàn thành F2 bằng backend verify hợp lệ, mở phiên A từ F2.
5. Cố ý cho callback P1 về **muộn**; app phải bỏ callback lỗi thời và **không thay phiên vừa chọn**.
6. Nếu P1 đã kịp được backend chấp nhận trước khi bị bỏ, xử lý server-issued session của P1 theo policy (discard/revoke/reconcile) **không làm lộ token**.

**Điểm quan sát quan trọng:** app có thể hủy popup thành công nhưng network callback vẫn về; **cả hủy và generation guard** cần đúng. Không khẳng định chỉ việc gọi `cancel()` tự động thu hồi session đã phát ở RP.

### C5. Gửi lại phản hồi đã được xử lý trong bộ thử

**Chuẩn bị:** dùng một assertion từ **lượt authentication đã được server chấp nhận** trong môi trường thử. Nếu cần, giữ response **tạm trong bộ nhớ test harness** để phát lại; **không lưu nó trong file/log/report**.

1. Xác nhận lượt đầu đã dùng một **challenge authentication mới** và server đã ghi trạng thái `USED`.
2. Gửi lại **chính response đã xử lý** đến endpoint finish authentication của máy chủ thử, không tạo begin/challenge mới.
3. RP phải phát hiện `USED`/không còn pending hoặc transaction hết hiệu lực và **từ chối tạo thêm phiên**.
4. Kiểm tra **số phiên A mới không tăng** so với trước replay. App không tự mở phiên mới từ HTTP response đã bị từ chối.
5. Xóa bản response tạm khỏi bộ nhớ sau khi chạy test, chỉ ghi **`C5,replay_rejected,time`** nếu đúng kết quả quan sát.

**Nếu server trả lỗi khác nhưng vẫn không tạo phiên**, cần ghi loại kết quả thực, **không tự mặc định “PASS chống replay”** nếu chưa kiểm tra server đã thực sự đối chiếu challenge used. Một test bổ trợ trong cùng ca có thể gửi **hai finish requests gần như đồng thời** đến server để xác minh atomic claim, nhưng đó **không phải ca thực hành bắt buộc thứ sáu**.

### 23.1. Bảng hai cột: đúng hai SDK cần đối chiếu

| **Credential Manager (Android)** | **AuthenticationServices (iOS)** |
|---|---|
| **C1 — Tạo/đăng nhập:** `CreatePublicKeyCredentialRequest` → `createCredential` → server verify registration; `GetPublicKeyCredentialOption` → `getCredential` → server verify assertion rồi mở A. | **C1 — Tạo/đăng nhập:** `createCredentialRegistrationRequest`/`ASAuthorizationController` → server verify registration; `createCredentialAssertionRequest` → server verify assertion rồi mở A. |
| **C2 — Hủy chooser:** kiểm tra `GetCredentialCancellationException` hoặc domain cancellation hợp lệ; không có session A mới, nút thử lại hiện. | **C2 — Hủy chooser:** kiểm tra `ASAuthorizationError.canceled`/delegate theo API; không có session A mới, nút thử lại hiện. |
| **C3 — Đổi thiết bị:** ghi **có/không** credential/provider hỗ trợ trên thiết bị 2; thử cross-device nếu có, nếu không dùng fallback. | **C3 — Đổi thiết bị:** ghi **có/không** platform/provider credential trên thiết bị 2; thử cross-device nếu có, nếu không dùng fallback. |
| **C4 — Đổi phương thức:** tăng `generation` ở coordinator, cancel/close UI cũ nếu được; callback `getCredential` muộn không được commit. | **C4 — Đổi phương thức:** đóng/cancel `ASAuthorizationController` cũ theo flow, dùng `generation`/session owner; delegate muộn không được commit. |
| **C5 — Replay:** test harness gửi lại assertion cũ; backend từ chối, app không tạo phiên A mới. | **C5 — Replay:** test harness gửi lại assertion cũ; backend từ chối, app không tạo phiên A mới. |

Đây là **bảng hành vi kỳ vọng**, **không phải bảng kết quả đã đo**. Sau khi thực hiện, đánh dấu bên nào đã kiểm thử và loại kết quả ghi nhận theo quy tắc nhật ký ở mục 22.

## 24. Sơ đồ tương tác cần nộp trong bài thực hành

Người học cần **nộp sơ đồ tương tác** cho các lượt đăng ký/đăng nhập, thể hiện rõ **thời điểm server verify**, cách cancel/đổi phương thức và việc từ chối replay. Có thể dùng hai sơ đồ ở mục 6–7 rồi bổ sung nhánh lỗi theo quan sát. Một bản mẫu tổng hợp:

~~~mermaid
sequenceDiagram
    participant A as Người thử tài khoản A
    participant App as App Android/iOS
    participant OS as Credential Manager/AuthenticationServices
    participant RP as Máy chủ thử
    A->>App: C1 - Đăng ký passkey
    App->>RP: Begin registration
    RP-->>App: Challenge C-reg mới
    App->>OS: Create passkey
    OS-->>App: Registration response
    App->>RP: Finish registration
    RP->>RP: Verify + đánh dấu C-reg đã dùng
    RP-->>App: Registration accepted
    A->>App: C1 - Đăng nhập passkey
    App->>RP: Begin authentication
    RP-->>App: Challenge C-auth mới
    App->>OS: Chọn passkey và tạo assertion
    alt C1 - User hoàn tất
        OS-->>App: Assertion
        App->>RP: Finish authentication
        RP->>RP: Verify + atomic consume C-auth
        RP-->>App: Verified session A
        App-->>A: Authenticated(A)
    else C2 - User hủy chooser
        OS-->>App: Cancelled
        App-->>A: Unauthenticated, có thể thử lại
        Note over RP: Không tạo session A mới
    else C4 - User chuyển phương thức
        A->>App: Chọn fallback, vô hiệu passkey flow
        App-->>A: Kết quả theo flow mới
        OS-->>App: Passkey callback cũ về muộn
        App->>App: Ignore stale result
    end
    opt C5 - Replay assertion đã xử lý
        App->>RP: Gửi lại response với C-auth đã USED
        RP->>RP: Reject challenge đã dùng
        RP-->>App: Replay rejected, không thêm session
    end
~~~

**Lưu ý:** đây là **template**, không phải bằng chứng quá trình thử đã diễn ra. C3 đổi thiết bị cần có một **nhánh hoặc chú thích bổ sung**: “passkey khả dụng?” → nếu Có, xác minh bằng assertion; nếu Không, dùng fallback. Với hai thiết bị thử, có thể trình bày cùng sơ đồ bằng nhãn thiết bị 1/thiết bị 2, nhưng **không ghi thông tin credential hoặc QR vào bản nộp**.

### 24.1. Các điểm phải có trong sơ đồ được nộp

- **A**, app native, OS/provider và RP server là các participant khác nhau.
- Registration và authentication dùng **hai challenge mới khác nhau**.
- OS/provider response **đi qua app tới RP**, không có mũi tên “OS → Authenticated” bỏ qua RP.
- Sau server verify thành công mới mở phiên A.
- Nhánh cancel **không tạo session mới**.
- Nhánh đổi phương thức có **flow generation/owner check** và bỏ callback cũ.
- Nhánh replay **từ chối tạo thêm phiên** dù phản hồi từng được chấp nhận.
- Nhánh đổi thiết bị xác nhận tính khả dụng **được quan sát**, không tự giả định đồng bộ.

## 25. Bảng trạng thái theo từng ca — mẫu và điều kiện đối chiếu

**Bảng sau là trạng thái dự kiến để tự đối chiếu**, không chứa dữ liệu xác thực. Khi nộp, người học cần ghi lại trạng thái thật quan sát được cho **từng ca và từng SDK đã thử**. Các giá trị “Có/Không” chỉ được điền sau quan sát.

### 25.1. State table của client và server

| Ca | Trạng thái bắt đầu | Client sau thao tác chính | Server challenge / verify | Phiên A **mới** | Dấu hiệu đạt |
|---|---|---|---|---|---|
| **C1** | A được phép đăng ký; sau đó logout để thử login mới. | Registration accepted → `AwaitingProvider` → `VerifyingServer` → `Authenticated(A)`. | C-reg mới → USED khi verify registration; C-auth mới → USED khi verify assertion. | **Có, nhưng chỉ sau server verify login**. | Không mở A ngay khi chỉ có provider response. |
| **C2** | `Unauthenticated`, challenge login mới. | `AwaitingProvider → Cancelled → Unauthenticated` (hoặc state trước flow). | Không có finish login thành công; challenge có thể bị hủy/hết hạn. | **Không**. | User có thể chủ động thử lại. |
| **C3** | Passkey A đã tồn tại ở thiết bị 1, thiết bị 2 cần quan sát. | `AwaitingProvider` hoặc `Unavailable`; nếu verify passkey/fallback thành công → `Authenticated(A)`. | Challenge mới và verify khi có response; không tự suy ra dùng passkey khi chỉ fallback. | **Phụ thuộc kết quả đăng nhập thực**. | Ghi rõ thiết bị 2 có truy cập passkey không, fallback có dùng không. |
| **C4** | `AwaitingProvider(P1)`. | `Superseded(P1) → AlternativeInProgress(F2)`; callback P1 muộn bị bỏ. | P1 không được phép ghi đè phiên F2; xử lý server session P1 cũ theo policy. | **Chỉ phiên được chọn/verified hiện hành**. | Session cuối cùng không bị callback P1 thay. |
| **C5** | Assertion cho challenge C-auth đã verify, challenge `USED`. | Không có transition sang Authenticated mới do replay. | `USED → REPLAY_REJECTED` theo policy; **không tạo thêm session**. | **Không tăng**. | Backend từ chối replay một cách có thể chứng minh. |

### 25.2. Bảng quan sát hai cột cần điền

**Không điền sẵn kết quả chưa chạy.** Khi thực hành, có thể dùng bảng sau; điền trạng thái/loại kết quả **không chứa credential** vào ô của từng nền tảng:

| **Credential Manager (Android)** | **AuthenticationServices (iOS)** |
|---|---|
| **C1 —** Registration RP verify: ___; login RP verify: ___; phiên A mới sau verify: ___. | **C1 —** Registration RP verify: ___; login RP verify: ___; phiên A mới sau verify: ___. |
| **C2 —** Hộp thoại hủy: ___; phiên A mới: ___; thử lại chủ động: ___. | **C2 —** Hộp thoại hủy: ___; phiên A mới: ___; thử lại chủ động: ___. |
| **C3 —** Thiết bị 2 có truy cập passkey ban đầu? **Có/Không/Chưa thử:** ___; fallback: ___. | **C3 —** Thiết bị 2 có truy cập passkey ban đầu? **Có/Không/Chưa thử:** ___; fallback: ___. |
| **C4 —** Flow cũ được đóng/invalidated: ___; callback về trễ có đổi phiên? ___. | **C4 —** Flow cũ được đóng/invalidated: ___; callback về trễ có đổi phiên? ___. |
| **C5 —** Response đã xử lý bị server từ chối: ___; số phiên mới tăng? ___. | **C5 —** Response đã xử lý bị server từ chối: ___; số phiên mới tăng? ___. |

Để tránh phát sinh một log phụ nhiều trường, coi **bảng trạng thái này là báo cáo quan sát** về các state/kết quả không nhạy cảm; còn **nhật ký thời gian** vẫn chỉ dùng `case_code,result_type,time`. Không đưa raw provider/server response vào bất kỳ ô nào.

### 25.3. Không đánh đồng trạng thái “đã có phiên cũ” với “đã tạo phiên mới”

Nếu bắt đầu C2 khi app vẫn đang Authenticated(A) từ C1, nhìn thấy Home sau khi user hủy **không chứng minh C2 đã đăng nhập**. Phải đối chiếu trạng thái session mới theo backend test fixture trước và sau ca, hoặc logout/clear test session trước khi chạy. Với C5, một session đã được tạo từ lần xử lý đầu **có thể vẫn tồn tại**, nhưng test yêu cầu **không thêm phiên từ replay**; không nhất thiết yêu cầu xóa session đầu trước khi đo.

## 26. Cách đánh giá và tự đối chiếu năm ca

### 26.1. Quy tắc không cộng dồn các ca độc lập

Các ca **C1–C5** kiểm tra **những thuộc tính khác nhau**. Không lấy việc C1 đăng nhập thành công để tự coi C2 hủy cũng PASS; không lấy C3 không có passkey trên thiết bị 2 để kết luận C4 fail; không coi số session tổng tăng sau **C1** là lỗi của **C5** nếu không đo trước/sau replay riêng.

Trước mỗi lần đo, thiết lập rõ **initial state** của ca. Khi cần bảo toàn passkey đã đăng ký, chỉ reset **session và pending challenges**, không tự xóa passkey khỏi provider khi chưa cần vì có thể phá dữ liệu chuẩn bị cho C3. C5 cố ý giữ một response được xử lý trong bộ nhớ của test harness, **không chạy lại begin**.

### 26.2. Mẫu checklist pass/fail theo ca

| Ca | Điều kiện PASS bắt buộc | Điều kiện FAIL rõ ràng |
|---|---|---|
| **C1** | RP verify registration và assertion; phiên A **chỉ** mở sau verify login. | UI mở A trước backend verify hoặc server lưu credential không kiểm tra challenge. |
| **C2** | Hủy chooser **không mở phiên mới**; user có thể chủ động thử lại. | App tự retry/vòng popup, hoặc state chuyển Authenticated từ cancellation. |
| **C3** | **Ghi rõ** passkey có/không khả dụng trên thiết bị 2; nếu không khả dụng, fallback rõ; phiên chỉ mở sau verify. | Tuyên bố có đồng bộ không cần thử, hoặc cho phép login A không cần verify. |
| **C4** | Đóng/vô hiệu flow cũ; callback muộn không thay session mới. | Callback P1 ghi đè phiên F2 hoặc app chỉ khóa nút mà không kiểm tra owner. |
| **C5** | Assertion cũ gửi lại **không mở thêm phiên** vì server nhận ra challenge đã xử lý. | Server chấp nhận replay và cấp thêm session; chỉ dựa vào client bỏ callback. |

### 26.3. Một phép đối chiếu server không lộ dữ liệu

Trong môi trường test, server có thể cung cấp **assertion nội bộ** để trả loại kết quả và số session mới theo ca, ví dụ:

~~~text
beforeReplayNewSessionCount = 1
submitSameAlreadyAcceptedAssertionFromMemory()
afterReplayNewSessionCount = 1
assert(afterReplayNewSessionCount == beforeReplayNewSessionCount)
assert(replayDecision == REJECTED_USED_CHALLENGE)
~~~

Đây là **pseudocode minh họa điều kiện kiểm tra**, không phải log, không phải kết quả đã chạy. Trong nhật ký thực hành chỉ ghi `C5,replay_rejected,time` nếu test thực tế cho đúng kết quả. Số phiên và kiểm tra DB thuộc **test assertion bảo vệ**, không cần in ra log nhạy cảm.

### 26.4. Nếu thiếu một khả năng ở thiết bị thử

- **Provider không hỗ trợ passkey**: ghi loại kết quả `no_provider` hoặc `unsupported` tùy quan sát, dùng fallback theo chính sách; không xem mọi trường hợp là lỗi user.
- **Association sai**: sửa cấu hình/build/host trong môi trường thử và chạy lại; không vô hiệu RP/origin validation để được PASS.
- **Không có synced passkey trên thiết bị 2**: ghi `not_available`, thử cross-device nếu có rồi fallback; không báo “mất passkey”.
- **Không mô phỏng được response về trễ**: ghi **chưa kiểm chứng C4**, không tự đánh PASS dựa vào manual cancel.
- **Không có backend kiểm tra challenge used**: C5 **chưa đủ điều kiện nghiệm thu**, không tự diễn giải “bị HTTP 400” là an toàn nếu không có server invariant.

### 26.5. Các câu trả lời mẫu để tự đối chiếu

**C1:** Hai ceremony độc lập với challenge riêng; RP verify credential registration trước khi ghi public key; chỉ sau assertion được server verify mới mở phiên A.

**C2:** User hủy chooser tạo trạng thái Cancelled; không có session A mới; có thể bấm thử lại, nhưng app không tự mở lại sheet.

**C3:** Kết quả phải ghi **khả năng dùng passkey trên thiết bị thứ hai có/không thật sự**. Có thể là synced passkey, cross-device authentication, hoặc phải dùng fallback; không có câu trả lời “cả hai OS luôn tự đồng bộ”.

**C4:** Dừng/vô hiệu P1 và chuyển F2; callback P1 đến muộn không commit credentials/session vì flow generation không khớp. Backend vẫn phải quản lý challenge/session theo policy.

**C5:** Server đã đánh dấu challenge được dùng; replay response cũ bị từ chối và **không mở thêm phiên**. Kiểm tra bằng trạng thái server và invariant, không chỉ bằng UI.

## 27. Kiểm thử tự động và rà soát cấu hình hai nền tảng

### 27.1. Không cần test UI để chứng minh mọi thuộc tính bảo mật

| Tầng kiểm thử | Nên thay gì bằng fake/stub? | Thuộc tính có thể xác minh |
|---|---|---|
| **State machine client** | Fake AuthCoordinator/flow gate. | Cancel không đổi sang Authenticated, superseded callback không commit. |
| **Credential provider adapter** | Test doubles hoặc môi trường OS hỗ trợ. | Response type được xử lý đúng, cancellation/no credential/fallback. |
| **Backend WebAuthn integration** | RP server với database test và FIDO library. | Challenge mới, type/origin/RP, verify chữ ký, atomic USED, replay bị từ chối. |
| **Android instrumented tests** | Credential Manager trên thiết bị thử; UI test fake khi cần. | Sheet được mở từ event; không tạo nhiều flow khi double tap. |
| **iOS device/XCUITest** | AuthenticationServices với cấu hình provider thật hoặc fake state holder. | Presentation anchor, cancellation UX, VoiceOver và scene owner. |
| **Hai thiết bị thử** | Thiết lập credential provider thực; không fake việc đồng bộ. | Passkey có sẵn ở thiết bị 2 hay cần cross-device/fallback. |
| **Security test** | Challenge đã USED, hết TTL, sai origin, sai RP, sai key. | Backend không mở session trước verify hoặc khi replay. |

**Một UI test PASS không chứng minh verifier WebAuthn đủ an toàn.** Ngược lại, server trả 401 đúng chưa chứng minh user có nút thử lại dễ dùng khi không có passkey. Các lớp phải kiểm thử theo trách nhiệm.

### 27.2. Android — test luồng hủy không có phiên mới

Một unit test dùng fake `AndroidPasskeyGetter` hoặc port tương đương:

~~~kotlin
// Pseudocode test để minh họa invariant.
val coordinator = FakeAuthCoordinator(
    platformResult = PlatformPasskeyResult.Cancelled
)
val before = coordinator.newSessionCount

coordinator.signInWithPasskey()

assert(coordinator.state == "Unauthenticated")
assert(coordinator.newSessionCount == before)
assert(coordinator.canUserRetry)
~~~

Không cần tạo passkey thật để test việc **cancellation không tự gọi commit session**. Nhưng phải có test trên thiết bị Android cho **exception/provider behavior thực**, vì fake chỉ chứng minh logic của coordinator.

### 27.3. iOS — test callback đã lỗi thời

Ví dụ **pseudocode XCTest**:

~~~swift
let oldId = gate.begin(method: "passkey")
let newId = gate.begin(method: "fallback")

XCTAssertFalse(
    gate.isCurrent(oldId, method: "passkey")
)
XCTAssertTrue(
    gate.isCurrent(newId, method: "fallback")
)

// Fake server trả VerifiedSession từ oldId sau khi newId đã commit.
// Assertion bổ sung:
// oldId không thay token/account/session của newId.
~~~

Test này phải chạy trên **MainActor** vì gate mẫu thuộc MainActor. Một actor/credential store có `await` cần test cả race tại điểm **commit session**, không chỉ gọi `isCurrent` trước khi await.

### 27.4. Backend — test hai finish requests đồng thời

Ngoài replay tuần tự của C5, server nên có test đồng thời:

~~~text
create fresh authentication challenge C
produce one valid assertion response R in memory
barrier: request finish(C, R) từ worker X và Y đồng thời
wait for both server decisions
assert numberOfNewSessionsForCeremony(C) <= 1
assert challenge(C).status == USED
assert exactlyOneDecisionAcceptedPerCeremony(C)
destroy R from test memory
~~~

Đây là **test ở môi trường cô lập**, không phải hướng dẫn tấn công server thật. Nó xác minh **database uniqueness/atomic compare-and-swap**, vì hai HTTP handlers có thể cùng kiểm tra một challenge nếu server chỉ `SELECT` rồi `UPDATE` thiếu khóa/constraint. Đối với hệ thống phát session ngoài DB pending ceremony, cần bảo đảm **idempotent issuance** theo ceremony ID.

### 27.5. Android Digital Asset Links — mẫu cấu trúc

Tệp `https://notes.example.org/.well-known/assetlinks.json` có thể có dạng:

~~~json
[
  {
    "relation": [
      "delegate_permission/common.get_login_creds"
    ],
    "target": {
      "namespace": "android_app",
      "package_name": "org.example.notes",
      "sha256_cert_fingerprints": [
        "<SHA256_FINGERPRINT_CUA_SIGNING_CERT>"
      ]
    }
  }
]
~~~

`<SHA256_FINGERPRINT_CUA_SIGNING_CERT>` là **placeholder không hợp lệ để triển khai trực tiếp**; thay bằng fingerprint đúng theo tài liệu Android và không đưa private signing key vào JSON. Kiểm tra URL **HTTPS 200**, content type `application/json`, không redirect làm hỏng quy trình nhận diện, đúng package và debug/release certificates; xem [Android Credential Manager prerequisites](https://developer.android.com/identity/credential-manager/prerequisites).

### 27.6. iOS Apple App Site Association — mẫu cấu trúc

File `https://notes.example.org/.well-known/apple-app-site-association` (không có phần mở rộng) có thể là:

~~~json
{
  "webcredentials": {
    "apps": [
      "TEAMID1234.org.example.notes"
    ]
  }
}
~~~

`TEAMID1234`/`org.example.notes` là **giá trị mô phỏng**, không phải App ID thực. Cần dùng **Application Identifier Prefix/Team ID và Bundle ID thực** của build đã ký, thêm `webcredentials:notes.example.org` trong entitlement, phục vụ file bằng HTTPS và không redirect. Hệ thống Apple có thể lấy association qua **Apple-managed CDN/cache**, nên việc vừa sửa AASA mà thiết bị chưa nhận thay đổi không tự chứng minh API passkey bị lỗi; xem [Apple — Supporting associated domains](https://developer.apple.com/documentation/xcode/supporting-associated-domains).

### 27.7. Mismatch phổ biến khi cấu hình

| Biểu hiện | Android nên kiểm tra | iOS nên kiểm tra |
|---|---|---|
| Request bị từ chối trước chooser. | Provider/OS hỗ trợ, app association, JSON options. | Associated Domains entitlement, AASA, rpID, API availability. |
| Server báo origin mismatch. | Build signing fingerprint, `android:apk-key-hash:...` allowlist. | Expected origin theo RP/web auth policy, app/domain association. |
| Không nhìn thấy passkey. | Credential provider/account, discoverable credential, immediate-only UI, cross-device options. | Provider/Keychain setup, AutoFill vs chủ động assertion, cross-device options. |
| User hủy nhưng app treo loading. | `GetCredentialCancellationException`/lifecycle state. | `ASAuthorizationError.canceled`/delegate owner state. |
| Tạo passkey rồi server không nhận. | RP JSON serialization, challenge/attestation/origin, transport. | `rawAttestationObject`/`rawClientDataJSON`/credential ID, Base64URL đúng. |
| Login sheet thành công nhưng không có session. | Backend finish assertion verify result, retry/timeout, flow ID. | Tương tự, delegate success không phải RP verified session. |
| Replay vẫn mở session mới. | Không phải lỗi riêng Credential Manager; sửa backend USED/atomic gate. | Không phải lỗi riêng AuthenticationServices; sửa backend USED/atomic gate. |

## 28. Những sai lầm thường gặp và checklist phát hành

### 28.1. Bảng sai lầm

| Sai lầm | Hậu quả | Hướng đúng |
|---|---|---|
| Coi kết quả provider sheet thành công là **Authenticated(A)**. | Session được mở khi server chưa verify. | Chỉ commit sau backend WebAuthn verification và flow identity check. |
| Dùng một challenge hardcode cho tất cả lần thử. | Assertion cũ có thể bị phát lại. | Challenge ngẫu nhiên mới, gắn ceremony, TTL và one-time consumption. |
| Server có challenge mới nhưng không ghi `USED` khi verify. | Replay cùng response có thể mở thêm phiên. | Atomic consume + session issuance theo ceremony ID. |
| Chỉ kiểm tra `credentialId`, không kiểm tra chữ ký. | ID có thể bị giả/mạo. | Verify signature trên authData + hash clientData bằng public key đã lưu. |
| Chỉ kiểm tra chữ ký, bỏ qua `origin` và `rpIdHash`. | Có thể chấp nhận credential từ origin/RP không được phép. | Strict allowlist, RP binding và app association. |
| Xác minh `userHandle` rồi bỏ qua credential record. | Binding account không đáng tin/đủ mạnh. | Tìm record credential/public key, đối chiếu handle và account theo policy. |
| Cho rằng `signCount=0` là chắc chắn bị tấn công. | Từ chối nhầm synced passkeys/provider hợp lệ. | Dùng WebAuthn signCount/backup-state risk policy, vẫn bắt buộc challenge dùng một lần. |
| Coi passkey tương đương vân tay, không có fallback. | User không có biometric/thiết bị khác không đăng nhập được. | OS user verification và phương thức phục hồi phù hợp. |
| Tuyên bố passkey từ Android luôn có trong iCloud. | Kết luận sai ca đổi thiết bị. | Quan sát provider/sync/cross-device thực, ghi Có/Không rõ. |
| Chỉ kiểm tra AutoFill, không thử đăng nhập chủ động. | Kết luận sai “không có passkey” vì UI không gợi ý. | Kiểm tra cả phương thức gọi SDK phù hợp và cross-device khi supported. |
| Hủy chooser rồi app tự mở lại ngay. | Người dùng bị ép xác thực vòng lặp. | Cancelled → Unauthenticated, user chủ động Retry. |
| Chuyển sang OTP nhưng callback passkey cũ vẫn lưu token. | Session bị thay bởi phương thức không còn được chọn. | Flow ID/generation + atomic commit gate + cleanup. |
| Lấy Android signing SHA-256 ở một build khác. | DAL/origin mismatch, test không phản ánh bản release. | Khớp package/certificate debug/release/Play signing. |
| Đặt RP ID là Android package hoặc iOS bundle ID. | Provider/server không dùng cùng RP. | RP ID là domain có quyền, package/bundle chỉ để association. |
| Quên `webcredentials`/AASA khi dùng AuthenticationServices. | Registration/assertion lỗi. | Associated Domains + correct App ID + HTTPS association. |
| Tự tạo `userHandle` ở UI theo username/email. | Đăng ký credential không gắn đúng account. | Server cấp opaque user handle đã được authorized. |
| Chuyển `Data` challenge thành UTF-8 của chuỗi Base64URL. | Challenge client không khớp bytes server. | Decode Base64URL thành bytes trước khi gọi Swift API. |
| Log assertion, credential ID, signature để debug C5. | Trái ràng buộc bảo vệ dữ liệu thực hành. | Chỉ `case_code,result_type,time` trong log; response tạm trong RAM test harness. |
| Gửi lại response cũ nhưng tạo challenge mới trước. | Không còn test đúng replay của yêu cầu đã xử lý. | C5 replay đúng response/challenge đã USED, không begin mới. |
| Dùng result “no credential” làm bằng chứng account A không tồn tại. | Gây enumeration hoặc chẩn đoán sai. | Coi là khả dụng provider/request, không kết luận về account server. |
| Kết luận toàn bộ passkey integration PASS nhờ UI test. | Bỏ qua server replay, origin, concurrency. | Kết hợp test OS, backend verifier, session và hai thiết bị thật. |

### 28.2. Checklist client Android

- [ ] Có dependency Credential Manager đúng phiên bản và thiết bị thử hỗ trợ passkeys.
- [ ] `assetlinks.json` đúng domain, package, signing SHA-256 và association permission.
- [ ] RP server allowlist origin Android `android:apk-key-hash:...` được đối chiếu với certificate đã kiểm tra.
- [ ] Registration dùng `CreatePublicKeyCredentialRequest` và JSON do server cấp.
- [ ] Login dùng `GetPublicKeyCredentialOption`/`PublicKeyCredential`; JSON response được gửi RP verify.
- [ ] `GetCredentialCancellationException`, `NoCredentialException` và lỗi provider được phân loại riêng.
- [ ] UI không tự mở lại chooser khi user hủy, có fallback và retry chủ động.
- [ ] App không lưu private key/attestation/assertion trong local logs, SavedStateHandle hoặc analytics.
- [ ] Flow ID được kiểm tra tại **session commit**, không chỉ khi request bắt đầu.
- [ ] Test với build ký thật, rotation, app recreation và tài khoản thử A.

### 28.3. Checklist client iOS

- [ ] Associated Domains có `webcredentials:RP`, AASA đúng App ID và HTTPS.
- [ ] Registration dùng `createCredentialRegistrationRequest` với challenge/userID bytes do server phát.
- [ ] Authentication dùng `createCredentialAssertionRequest` với challenge login mới.
- [ ] `ASAuthorizationController`/delegate/presentation anchor có lifetime/scene đúng.
- [ ] Result registration/assertion được mã hóa về server contract, không bỏ field bắt buộc.
- [ ] Delegate error cancel không bị hiểu là “sai mật khẩu”; UI cho thử lại chủ động.
- [ ] Phiên chỉ mở sau server verify và session/flow guard còn đúng.
- [ ] Có hỗ trợ/đường đi khi passkey không có ở thiết bị 2, không giả định iCloud sync.
- [ ] Test VoiceOver, Dynamic Type, iPad multiwindow và app resume nếu sản phẩm hỗ trợ.

### 28.4. Checklist backend và thực hành

- [ ] Máy chủ thử cấp **challenge mới** ở mỗi begin, gắn RP/ceremony/account policy/TTL.
- [ ] Verify đúng `clientData.type`, challenge, allowed origin, `rpIdHash`, UP/UV và credential public key.
- [ ] Registration lưu credential ID **duy nhất toàn cục theo yêu cầu WebAuthn**, gắn tài khoản A đã được phép; không upsert đè credential khác.
- [ ] Authentication signature được xác minh bằng public key đã lưu; signCount/backup flags được đánh giá đúng policy.
- [ ] Challenge được **atomic consume**; replay tuần tự/đồng thời không mở thêm phiên.
- [ ] Server cấp session A chỉ sau verify, client không mở session nếu callback cũ/superseded.
- [ ] C1–C5 chạy độc lập theo trạng thái chuẩn bị, không đánh nhầm session cũ thành session mới.
- [ ] **Hai cột Android/iOS** được điền theo điều kiện lab, không bịa kết quả chưa chạy.
- [ ] C3 ghi rõ thiết bị 2 có truy cập passkey không và fallback có dùng không.
- [ ] C4 chứng minh response về trễ không thay session hiện hành.
- [ ] C5 chứng minh số phiên **không tăng** khi replay response đã xử lý.
- [ ] Có sơ đồ tương tác, bảng trạng thái từng ca và nhật ký **đúng ba trường**.
- [ ] Không lưu challenge, assertion, credential ID, user handle, signature, access token hay secret trong log/bản nộp.

## 29. Câu hỏi vận dụng và gợi ý trả lời

### Câu hỏi

**Câu 1.** Sau khi Android `createCredential` thành công, app có được báo ngay “Passkey đã đăng ký cho tài khoản A trên server” không? Vì sao?

**Câu 2.** `GetPublicKeyCredentialOption` và `CreatePublicKeyCredentialRequest` dùng cho ceremony nào? Vì sao không thể dùng lại registration challenge để đăng nhập?

**Câu 3.** Trên iOS, vì sao `ASAuthorizationPlatformPublicKeyCredentialProvider` cần RP ID là domain, không phải bundle ID?

**Câu 4.** Hai kiểu association **Digital Asset Links** và **Associated Domains** khác nhau ở đâu? Server phải chú ý origin nào trên Android?

**Câu 5.** RP server lưu thông tin nào sau registration? Nó có bao giờ cần nhận private key từ app không?

**Câu 6.** Vì sao một passkey có thể mở bằng mã khóa máy mà vẫn là passkey? Face ID/Touch ID/BiometricPrompt đóng vai trò gì?

**Câu 7.** Một assertion có chữ ký đúng nhưng dùng challenge của lần login đã hoàn tất. Server phải xử lý thế nào? Vì sao chỉ kiểm tra chữ ký là chưa đủ?

**Câu 8.** Nếu `signCount=0` cho một synced passkey, có nên kết luận chắc chắn credential bị clone không? Chống replay bằng cách nào?

**Câu 9.** User hủy hộp thoại chọn tài khoản trên Android. Điều gì phải xảy ra với session A và quyền thử lại? iOS khác ở API báo lỗi thế nào?

**Câu 10.** Vì sao không thể nói passkey tạo trên Android chắc chắn đăng nhập trực tiếp trên iPhone mới?

**Câu 11.** Khi thiết bị 2 không có passkey cục bộ nhưng có lựa chọn xác thực bằng thiết bị khác, đó có phải một passkey mới được tự động tạo ở iCloud không?

**Câu 12.** User chuyển từ passkey sang phương thức dự phòng; callback passkey cũ về muộn với server success. Vì sao app không được dùng kết quả đó? Cần kiểm tra gì trước khi commit session?

**Câu 13.** Một test replay tạo challenge mới rồi gửi response cũ đến server. Nó có đang kiểm tra đúng yêu cầu “gửi lại phản hồi đã xử lý” chưa?

**Câu 14.** Trong bài thực hành, vì sao C2 phải loại trừ một session A đã có từ C1 trước khi kết luận “hủy không mở phiên mới”?

**Câu 15.** Nhật ký được phép ghi những trường nào? Có được ghi credential ID hoặc challenge đã mã hóa Base64URL để debug không?

**Câu 16.** Chỉ có hai thiết bị thử và người học không quan sát được passkey trên thiết bị 2. Báo cáo PASS/FAIL nào đúng với C3?

**Câu 17.** Một backend chạy hai instance và cùng nhận assertion cho một challenge PENDING. Vì sao chỉ dùng khóa trong RAM của từng instance là chưa đủ?

**Câu 18.** Trong iOS, `rawClientDataJSON` và `rawAuthenticatorData` có cần được parse, định dạng lại trong SwiftUI để “đẹp” trước khi gửi server không?

**Câu 19.** Passkey login xong, vì sao backend vẫn phải kiểm tra user A có quyền đọc một ghi chú riêng tư?

**Câu 20.** Vì sao một test chạy thành công ở emulator/simulator không thay thử nghiệm provider, association và device switching trên thiết bị thật?

### Gợi ý trả lời

1. **Không**. Provider chỉ trả registration result; RP phải verify challenge, origin, RP ID, policy và lưu public key rồi ACK.
2. `CreatePublicKeyCredentialRequest` cho **registration**, `GetPublicKeyCredentialOption` cho **authentication**. Mỗi ceremony phải có challenge mới, khác loại, không dùng lại.
3. RP ID xác định phạm vi public-key credential theo WebAuthn; bundle ID dùng association/app identity, không thay RP domain.
4. Android dùng `assetlinks.json` với package/signing cert; iOS dùng entitlement `webcredentials` + AASA. Server phải kiểm tra Android app origin `android:apk-key-hash:...` và allowed origins chính xác.
5. Lưu credential ID, public key, account binding, metadata/signCount theo policy. **Không nhận private key**.
6. Passkey là public-key authentication; user verification có thể dùng biometrics hoặc device unlock theo provider. Biometric chỉ hỗ trợ unlock/use key, không phải session backend.
7. **Từ chối replay**, vì challenge đã USED hoặc không còn pending. Chữ ký cho challenge cũ vẫn đúng toán học nhưng không chứng minh một yêu cầu mới.
8. Không. Một số provider không có counter hữu ích/synced keys; dùng challenge duy nhất, one-time atomic consume, signCount chỉ là tín hiệu theo policy.
9. Không có session mới; có nút thử lại chủ động. Android có `GetCredentialCancellationException`; iOS dùng delegate error như `ASAuthorizationError.canceled` khi phù hợp.
10. Credential provider/sync/account/cross-device support khác nhau; hai hệ sinh thái không tự bảo đảm cùng private key.
11. Không. Cross-device authentication có thể dùng credential ở thiết bị 1; chưa chắc tạo hay đồng bộ một passkey mới ở thiết bị 2.
12. Vì user đã chọn flow mới; phải so flow generation/account/session version tại điểm commit, discard/revoke stale result theo policy.
13. Chưa đúng. C5 gửi lại **response đã được xử lý với challenge đã USED**, **không** bắt đầu một challenge mới.
14. Vì Home có thể thuộc session **cũ**. Cần đo session mới trước/sau đúng ca hoặc chuẩn hóa initial state.
15. **Chỉ mã ca, loại kết quả, thời gian.** Không được log credential ID, challenge hay WebAuthn response kể cả đã Base64URL.
16. Ghi **Không khả dụng** theo quan sát; thử cross-device nếu supported và fallback theo policy. Không bịa “đồng bộ thành công”; PASS nếu ghi nhận trung thực và luồng an toàn theo điều kiện ca.
17. Hai instance có thể cùng thấy PENDING rồi đều phát session. Cần unique constraint/atomic status transition/shared persistence hoặc cơ chế transaction tương đương.
18. Không. Gửi đúng encoding/bytes theo WebAuthn contract; UI không parse/rewrite dữ liệu ký, cũng không log những bytes đó.
19. Authentication chứng minh tài khoản, **authorization** quyết định quyền trên tài nguyên cụ thể, có thể thay đổi sau login.
20. OS/provider, credential sync, account setup, passkey availability và domain association là các yếu tố môi trường thực; fake/simulator chỉ xác minh một phần.

## 30. Tài liệu tham khảo, lưu ý và kết luận

### 30.1. WebAuthn, passkeys và server verification

- [W3C — Web Authentication, Level 3](https://www.w3.org/TR/webauthn-3/) — định nghĩa registration/authentication ceremonies, challenge, client data, authenticator data, signature, backup flags và signature counter.
- [Google for Developers — Server-side passkey registration](https://developers.google.com/identity/passkeys/developer-guides/server-registration) — creation options, verification, lưu credential/public key và chống credential ID collision.
- [Google for Developers — Server-side passkey authentication](https://developers.google.com/identity/passkeys/developer-guides/server-authentication) — challenge mới cho từng login, verified assertion và xử lý challenge đã dùng.
- [passkeys.dev — Device support](https://passkeys.dev/device-support/) — bảng hỗ trợ passkeys theo thiết bị/OS, đồng bộ, cross-device và provider. Đây là tham khảo năng lực, **không thay kiểm tra hai thiết bị thật**.
- [FIDO Alliance — Passkeys](https://fidoalliance.org/passkeys/) — giải thích passkey, authenticator, credential portability và UX.

### 30.2. Android — Credential Manager

- [Android Developers — Choose the right passkey implementation](https://developer.android.com/identity/passkeys/architecture) — Credential Manager cho native UI, so sánh Auth Tab/WebView và yêu cầu domain association.
- [Android Developers — Passkeys](https://developer.android.com/identity/passkeys) — khái niệm và phạm vi hỗ trợ theo OS/provider.
- [Android Developers — Create a passkey](https://developer.android.com/identity/passkeys/create-passkeys) — `CreatePublicKeyCredentialRequest`, response và phần backend verify.
- [Android Developers — Sign in with a passkey](https://developer.android.com/identity/passkeys/sign-in-with-passkeys) — `GetPublicKeyCredentialOption`, `getCredential` và các bước đăng nhập.
- [Android Developers — Credential Manager prerequisites](https://developer.android.com/identity/credential-manager/prerequisites) — Digital Asset Links, `assetlinks.json`, signing certificate và liên kết website-app.
- [Android Developers — Credential Manager troubleshooting](https://developer.android.com/identity/sign-in/credential-manager-troubleshooting-guide) — cancellation, no credential, provider và các lỗi cấu hình.
- [Android Developers — Credential Manager API reference](https://developer.android.com/reference/kotlin/androidx/credentials/CredentialManager) — signature/API availability của thư viện hiện hành.

### 30.3. Apple — AuthenticationServices

- [Apple Developer — Supporting passkeys](https://developer.apple.com/documentation/authenticationservices/supporting-passkeys) — đăng ký, authentication, provider, associated domain và callback.
- [Apple Developer — ASAuthorizationPlatformPublicKeyCredentialProvider](https://developer.apple.com/documentation/authenticationservices/asauthorizationplatformpublickeycredentialprovider) — tạo registration/assertion requests.
- [Apple Developer — ASAuthorizationController](https://developer.apple.com/documentation/authenticationservices/asauthorizationcontroller) — thực thi request và delegate callback.
- [Apple Developer — ASAuthorizationPublicKeyCredentialRegistration](https://developer.apple.com/documentation/authenticationservices/asauthorizationpublickeycredentialregistration) — registration response/attestation.
- [Apple Developer — ASAuthorizationPublicKeyCredentialAssertion](https://developer.apple.com/documentation/authenticationservices/asauthorizationpublickeycredentialassertion) — assertion fields.
- [Apple Developer — Supporting associated domains](https://developer.apple.com/documentation/xcode/supporting-associated-domains) — AASA và entitlement.
- [Apple Developer — ASAuthorizationError.Code](https://developer.apple.com/documentation/authenticationservices/asauthorizationerror-swift.struct/code) — các lỗi hủy, not handled và provider.

### 30.4. Áp dụng cho bài học và môi trường thực hành

| Khía cạnh | Giới hạn cần nhớ |
|---|---|
| **Dữ liệu đào tạo** | A là **tài khoản thử**, hai thiết bị là thiết bị thử; `notes.example.org` chỉ là domain minh họa. |
| **Kết quả thực hành** | Các bảng ghi **điều kiện kỳ vọng**, chưa đại diện cho quá trình chạy thật trên Android/iOS. Không tự đánh dấu PASS khi chưa quan sát. |
| **Challenge** | Server phải phát mới và tiêu thụ một lần, được bảo vệ trong trạng thái backend. Không lưu challenge/response trong **nhật ký thực hành**. |
| **App origin** | Android native có `android:apk-key-hash:...`; Apple uses Associated Domains/WebAuthn expected origin/RP binding theo client. Không bật “accept any origin” cho dễ test. |
| **Cross-device** | Cần đo thực tế ở thiết bị 2; có thể đồng bộ, dùng thiết bị khác hoặc yêu cầu fallback. Không có bảo đảm tự đồng bộ Android ↔ iOS. |
| **Các đoạn mã** | Kotlin/Swift là **ví dụ đào tạo**; còn cần import/dependencies, DI, HTTP API thật, server library, concurrency/storage policy, permissions, availability checks và kiểm thử cụ thể. |
| **API thay đổi theo phiên bản** | Credential Manager, AuthenticationServices, third-party providers, AutoFill và browser integrations tiếp tục phát triển. Khi triển khai, kiểm tra tài liệu SDK/OS và môi trường thử đang dùng. |
| **Phạm vi công việc** | Đây là nội dung kiến thức **STEP 4**. Kiểm tra học thuật chuyên sâu, code compilation, audit bảo mật và Content QA là công việc riêng, không tự tuyên bố hoàn tất. |

### 30.5. Bốn nguyên tắc để nhớ

1. **Android/iOS khác ở API và association**, không khác ở việc server phải verify: Credential Manager và AuthenticationServices là các cơ chế tương tác với credential provider; WebAuthn RP là điểm quyết định account/session.
2. **Tạo passkey khác dùng passkey:** registration lưu public key sau server verify; authentication xác minh chữ ký trên challenge mới và chỉ sau đó mới mở phiên A.
3. **Cancel và callback đến muộn là vấn đề điều phối phiên:** user hủy không có session mới, còn đổi phương thức phải vô hiệu flow cũ bằng generation/owner guard.
4. **Chống replay ở server và ghi nhận tối thiểu:** một challenge đã dùng không thể mở thêm session; kiểm thử chỉ log **mã ca, loại kết quả, thời gian**, không log dữ liệu xác thực.

**Kết luận:** so sánh Credential Manager trên Android với AuthenticationServices trên iOS phải nhìn đồng thời **luồng tạo passkey, luồng xác thực và ranh giới tin cậy của RP server**. Android dùng `CreatePublicKeyCredentialRequest`/`GetPublicKeyCredentialOption` gắn với Digital Asset Links; iOS dùng `ASAuthorizationPlatformPublicKeyCredentialProvider`/`ASAuthorizationController` gắn với Associated Domains. Cả hai đều phải chuyển phản hồi về backend kiểm tra challenge, origin, RP ID, chữ ký và account binding, **không mở phiên từ callback hệ điều hành một cách trực tiếp**. Trong tình huống thực hành tài khoản A với hai thiết bị thử, kết quả quan trọng là **đăng nhập chỉ sau server verify, hủy không tạo phiên, đổi thiết bị được quan sát trung thực và có fallback, chuyển phương thức không nhận callback cũ, replay không mở thêm phiên**. Nếu sơ đồ tương tác, bảng trạng thái và nhật ký tối thiểu chứng minh được năm điều đó, đội mobile đã có một nền tảng rõ ràng để phát triển và kiểm thử passkey trên cả hai hệ sinh thái.
