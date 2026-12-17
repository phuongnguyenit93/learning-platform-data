# Tích hợp OAuth, OpenID Connect và luồng phù hợp ứng dụng native

## Mục tiêu và bối cảnh

Một ứng dụng di động có thể cần cho nhân viên đăng nhập qua nhà cung cấp danh tính của doanh nghiệp, dùng tài khoản đã có trong trình duyệt, sau đó gọi API lấy phiếu kiểm kê hoặc đồng bộ thao tác đã lưu offline. Câu hỏi không chỉ là “hiện màn hình đăng nhập nào?”, mà còn là **ai xác thực người dùng, ứng dụng nhận loại token nào, token đó được dùng ở đâu, cách quay trở lại app ra sao và điều gì xảy ra khi phiên hết hạn**.

Việc tự thu thập mật khẩu trên một form native rồi POST đến API chưa phải một tích hợp OpenID Connect đúng chuẩn. Ngược lại, việc nhận một chuỗi `access_token` và coi nó là bằng chứng danh tính của người dùng cũng có thể sai nghiêm trọng. Ứng dụng native là một **public client**: mã và cấu hình nằm trên thiết bị người dùng, vì vậy không thể bảo vệ một `client_secret` cố định như backend kín.

Bài thuộc chương **Danh tính và phiên** của module **MOBILE_APPLICATION_DEVELOPMENT**: thiết kế, kiểm thử và phát hành ứng dụng Android/iOS bằng SDK gốc; quản lý vòng đời, quyền, lưu trữ ngoại tuyến, công việc nền và đánh giá giải pháp đa nền tảng. Trọng tâm trực tiếp là **tích hợp OAuth 2.0, OpenID Connect (OIDC) và luồng phù hợp ứng dụng native**, không phải triển khai một nhà cung cấp danh tính mới.

Sau bài, bạn có thể:

- Phân biệt **OAuth 2.0 (ủy quyền)**, **OIDC (xác thực)** và phiên nội bộ của ứng dụng.
- Giải thích vai trò client, người dùng, authorization server/identity provider và resource server.
- Chọn **Authorization Code Flow + PKCE S256** với external user-agent cho ứng dụng Android/iOS native.
- Xây authorization request với `state`, `nonce`, `code_challenge`, `redirect_uri` và phạm vi `scope` phù hợp.
- Hiểu cách quay lại app qua **Android App Links**, **iOS Universal Links** hoặc custom URI scheme được đăng ký và kiểm soát.
- Đổi authorization code lấy token theo token endpoint, hiểu **access token**, **ID token** và **refresh token**.
- Đặt ra đúng trách nhiệm **kiểm tra ID token** và **kiểm tra access token** ở những nơi khác nhau.
- Thiết kế lưu token an toàn, làm mới phiên không bị đua, đăng xuất, đổi tài khoản, xử lý deep link/notification và hàng đợi đồng bộ.
- Kiểm thử callback giả, `state` sai, code dùng lại, token rotation, offline, app recreation và những trường hợp khác biệt giữa Android/iOS.

## 1. OAuth 2.0 khác OpenID Connect ở mục đích

**OAuth 2.0** là một framework **ủy quyền**: cho phép một ứng dụng nhận quyền truy cập tới tài nguyên trên một resource server theo những điều kiện mà authorization server cấp. **OpenID Connect** là lớp **xác thực danh tính** xây trên OAuth 2.0, quy định thêm ID token và các cơ chế để client biết một người dùng đã được xác thực theo giao thức.

| Câu hỏi | OAuth 2.0 | OpenID Connect (OIDC) |
|---|---|---|
| Bài toán chính | Ứng dụng được phép gọi tài nguyên/API nào? | Người dùng là ai theo Identity Provider? |
| Kết quả chính | Quyền truy cập gắn với **access token** | **ID token** gắn với thông tin xác thực người dùng, cộng access token tùy mục đích |
| Có chứng minh danh tính người dùng cho client không? | **Không mặc định** | Có, khi ID token được kiểm tra đúng |
| `scope` minh họa | `inventory.read`, `inventory.write` theo API | `openid` (bắt buộc để yêu cầu OIDC), có thể thêm `profile`, `email` |
| Ai dùng token? | Resource server kiểm tra access token | OIDC client kiểm tra ID token; API vẫn dùng access token |
| Dữ liệu user | Có thể không có, phụ thuộc API | Có thể nhận claims từ ID token/UserInfo theo contract |

**Không dùng ID token làm bearer token mặc định để gọi API.** ID token có audience là **OIDC client**, không tự là quyền đọc phiếu trên resource server. API thường yêu cầu **access token** dành cho đúng audience/resource và scope. Cũng **không coi access token là ID token**: một access token có thể là chuỗi opaque, không phải JWT, và dù có dạng JWT, claims/đối tượng kiểm tra vẫn do authorization server và resource server định nghĩa.

### 1.1. Authentication, authorization và session là ba lớp

- **Authentication:** người dùng được xác thực bởi identity provider (IdP)/authorization server theo chính sách.
- **Authorization:** người dùng/client được cấp scope, audience và quyền cụ thể để thao tác tài nguyên.
- **Application session:** app quản lý trạng thái đã đăng nhập, khả năng sử dụng token, tài khoản đang active và dữ liệu có thể truy cập.

Một người đã đăng nhập **không tự có quyền sửa mọi phiếu**. Backend phải kiểm tra phân quyền thực tế dựa trên danh tính, tổ chức, vai trò và tài nguyên; client-side guard chỉ cải thiện điều hướng, không phải hàng rào bảo mật duy nhất.

### 1.2. Ví dụ ứng dụng Kiểm Kê Nhanh

Giả sử ứng dụng cho nhân viên:

1. Chọn **Đăng nhập công ty**.
2. Được đưa tới trang đăng nhập của IdP trong trình duyệt an toàn do hệ thống điều phối.
3. Sau khi xác thực, trở về ứng dụng qua redirect URI đã đăng ký.
4. App đổi **authorization code** lấy token, kiểm tra phản hồi OIDC.
5. App dùng **access token** gọi `GET /v1/forms` với scope tài nguyên phù hợp.
6. App có thể lưu phiếu khi offline: dữ liệu cục bộ và outbox độc lập với việc một màn hình đăng nhập còn đang mở.

Các endpoint trong bài, ví dụ `https://login.example.com`, `https://api.example.com` hay `https://app.example.com`, **chỉ minh họa**, không phải dịch vụ thực hoặc cấu hình tự chạy.

## 2. Các vai trò và ranh giới tin cậy

| Vai trò | Trách nhiệm | Trong ví dụ |
|---|---|---|
| **Resource owner / end user** | Đồng ý hoặc thực hiện đăng nhập theo chính sách | Nhân viên kho |
| **Native client** | Bắt đầu yêu cầu authorization, xử lý redirect và token, gọi API đúng quyền | Ứng dụng Android/iOS |
| **Authorization server / OpenID Provider** | Xác thực, cấp authorization code/token, công bố metadata và signing keys | IdP doanh nghiệp |
| **Resource server** | Nhận access token, kiểm tra quyền với tài nguyên | Backend phiếu kiểm kê |
| **Backend for Frontend (BFF)** (nếu có) | Có thể nắm giữ token server-side và cung cấp session/cookie cho client theo kiến trúc riêng | Tầng backend bổ sung, không bắt buộc |

```mermaid
flowchart LR
    USER["Nhân viên"] --> NATIVE["Native app: public client"]
    NATIVE -->|"Mở external browser"| AUTH["OpenID Provider / Authorization Server"]
    AUTH -->|"Authorization code qua redirect"| NATIVE
    NATIVE -->|"code + PKCE verifier"| TOKEN["Token endpoint"]
    TOKEN -->|"Token response"| NATIVE
    NATIVE -->|"Access token"| API["Resource server / API"]
    API -->|"Dữ liệu đã phân quyền"| NATIVE
    NATIVE --> LOCAL["Local DB + Outbox"]
```

**Thành phần public và confidential khác nhau:**

- App cài trên thiết bị là **public client**: binary, strings và cấu hình có thể bị kiểm tra, sao chép hoặc chỉnh sửa trên thiết bị bị xâm phạm.
- Backend có thể là **confidential client** nếu chạy trong môi trường server được kiểm soát và bảo vệ secrets.
- `client_id` là **định danh client, không phải bí mật**.
- **Không hard-code `client_secret` cố định vào ứng dụng native** và coi đó là bảo mật. PKCE giải quyết một rủi ro quan trọng của authorization code interception nhưng không biến app thành confidential client.

### 2.1. Authorization server không phải resource server

Authorization server cấp quyền; API thực thi quyền đó khi truy cập dữ liệu. Hai thành phần có thể do một tổ chức vận hành, nhưng đó vẫn là **hai trách nhiệm**. Access token phát hành cho API A không mặc nhiên có quyền sử dụng ở API B; resource server phải kiểm tra issuer/audience/scope và những điều kiện của hệ thống.

### 2.2. Scope không phải quyền tuyệt đối

`inventory.read` có thể cho phép gọi chức năng đọc danh sách, nhưng backend vẫn phải kiểm tra **người dùng được xem phiếu nào**. Cấp ít quyền nhất (*least privilege*), yêu cầu scope theo nhu cầu thực, và không thêm `offline_access` chỉ vì SDK có hỗ trợ—scope này có ý nghĩa tùy nhà cung cấp và chính sách cấp refresh token.

## 3. Chọn luồng đăng nhập phù hợp cho native app

Với ứng dụng native muốn đăng nhập người dùng qua OIDC Provider, **Authorization Code Flow với PKCE (S256) và external user-agent** là lựa chọn chuẩn cần ưu tiên. Các hướng dẫn OAuth dành cho ứng dụng native (đặc biệt RFC 8252) yêu cầu phân biệt public client và sử dụng browser phù hợp thay vì nhúng login form vào một WebView không được tin cậy.

| Cách tiếp cận | Đánh giá cho native client | Lý do |
|---|---|---|
| **Authorization Code + PKCE S256** | **Ưu tiên** | Code đổi qua token endpoint, PKCE bảo vệ code interception |
| Authorization Code **không PKCE** | Không nên cho public native app | Dễ bị đánh cắp/đổi authorization code |
| Implicit Flow trả token trên redirect | Không chọn cho tích hợp native mới | Token trên front channel và hạn chế bảo mật |
| Resource Owner Password Credentials (password grant) | Không chọn cho login thông thường | App thu mật khẩu; không hỗ trợ nhiều chính sách SSO/MFA đúng cách |
| Embedded WebView tự xử lý password | Tránh | App có thể quan sát credentials, mất lợi ích SSO và không tuân thủ thực hành native |
| External browser + custom/claimed redirect | Phù hợp khi IdP/OS hỗ trợ | Hệ điều hành điều phối phiên và callback |
| Device Authorization Grant | Có thể hợp lý trên thiết bị nhập liệu hạn chế | Không thay thế mặc định cho điện thoại có browser |
| BFF/session cookie | Lựa chọn kiến trúc riêng | Cần bảo vệ cookie/CSRF và vận hành backend tương ứng |

**Không gọi mọi dịch vụ “Sign in with …” là OIDC chuẩn chỉ vì có access token.** Kiểm tra provider có hỗ trợ OIDC discovery, scopes, ID token và cơ chế validation nào. Một SDK proprietary có thể che một số bước; app vẫn cần hiểu token dùng ở đâu và session được quản lý thế nào.

### 3.1. Vì sao trình duyệt hệ thống quan trọng?

Với iOS, có thể dùng **`ASWebAuthenticationSession`** để hệ thống quản lý phiên xác thực và callback phù hợp. Với Android, thông thường dùng **Custom Tabs** hoặc browser được hệ thống chọn, có thể qua thư viện **AppAuth for Android** để quản lý giao thức. External user-agent:

- Giữ credentials trong môi trường browser/IdP thay vì cho app quan sát.
- Có thể tận dụng phiên SSO/MFA/passkey theo khả năng browser và chính sách nhà cung cấp.
- Được hệ điều hành/IdP kiểm soát một phần semantics callback và hiển thị danh tính website.
- Hạn chế lỗi khi tự nhúng màn đăng nhập, tự quản cookie hoặc bắt OTP bằng cách không an toàn.

**Không dùng `WKWebView` hoặc Android `WebView` như browser đăng nhập OAuth mặc định** để ứng dụng có thể đọc cookie, nhập mật khẩu hoặc bỏ qua môi trường SSO. Một số IdP chủ động chặn embedded user-agent.

### 3.2. Luồng người dùng tổng thể

```mermaid
sequenceDiagram
    actor U as Người dùng
    participant APP as Android/iOS native app
    participant BROWSER as External user-agent
    participant OP as OpenID Provider
    participant TOKEN as Token endpoint
    participant API as Resource server
    U->>APP: Nhấn Đăng nhập
    APP->>APP: Tạo state, nonce, PKCE verifier/challenge
    APP->>BROWSER: Mở authorization URL
    BROWSER->>OP: Authorization request
    OP->>U: Xác thực / MFA / consent nếu cần
    U->>OP: Hoàn tất
    OP-->>BROWSER: Redirect với code + state
    BROWSER-->>APP: OS chuyển callback đã đăng ký
    APP->>APP: Kiểm tra redirect + state + attempt còn hiệu lực
    APP->>TOKEN: POST code + redirect_uri + code_verifier + client_id
    TOKEN-->>APP: access_token, id_token, optional refresh_token
    APP->>APP: Kiểm tra ID token, cập nhật session an toàn
    APP->>API: API request với access_token
    API-->>APP: Dữ liệu theo quyền
```

**Authorization code là dữ liệu ngắn hạn để đổi token, không phải access token.** Không đưa code vào log hoặc lưu như phiên dài hạn. Cơ chế bảo vệ quan trọng nằm ở **redirect URI chính xác, state, PKCE, nonce, token validation và resource-server authorization**.

## 4. PKCE: bảo vệ authorization code cho public client

**Proof Key for Code Exchange (PKCE, RFC 7636)** dùng một bí mật ngẫu nhiên **`code_verifier`** riêng cho mỗi lần authorization attempt. Client gửi **`code_challenge`** ở authorization request, rồi chứng minh nắm giữ verifier ở token request. Server đối chiếu và chỉ cấp token khi khớp.

Với `S256`:

```text
code_verifier = chuỗi ngẫu nhiên bí mật, 43..128 ký tự hợp lệ
code_challenge = BASE64URL_NO_PADDING(SHA256(ASCII(code_verifier)))
code_challenge_method = S256
```

Yêu cầu verifier phải có entropy cao, tạo bằng **CSPRNG**; không dùng `Math.random()`, timestamp, username hay UUID liên tục từ một seed dự đoán. Một bộ verifier/challenge chỉ nên dùng **cho một authorization attempt**. Không gửi `code_verifier` lên authorization URL; nó chỉ đi trong **token request** qua HTTPS.

### 4.1. Vì sao có thể bị chặn code?

```text
Native app A yêu cầu code, định trở về com.example.inventory:/callback
App khác có thể đăng ký cùng private URI scheme
OS có thể chuyển code tới app sai nếu dispatch không bảo đảm

Không PKCE:
    app nhận code có thể thử đổi thành token

Có PKCE:
    token endpoint yêu cầu verifier khớp challenge ban đầu
    app chỉ có code nhưng không có verifier không được đổi token
```

PKCE **không thay thế state, OIDC nonce, issuer validation hay TLS**. Nếu máy bị chiếm quyền hoặc chính app rò verifier, PKCE không đủ chống mọi hình thức tấn công.

### 4.2. Swift: tạo verifier và challenge bằng Security + CryptoKit

```swift
import Foundation
import Security
import CryptoKit

enum PKCEError: Error {
    case randomGenerationFailed(OSStatus)
}

extension Data {
    func base64URLWithoutPadding() -> String {
        base64EncodedString()
            .replacingOccurrences(of: "+", with: "-")
            .replacingOccurrences(of: "/", with: "_")
            .replacingOccurrences(of: "=", with: "")
    }
}

func secureRandomURLToken(byteCount: Int = 32) throws -> String {
    precondition(byteCount >= 32)
    var bytes = [UInt8](repeating: 0, count: byteCount)
    let status = bytes.withUnsafeMutableBytes { buffer in
        SecRandomCopyBytes(
            kSecRandomDefault,
            buffer.count,
            buffer.baseAddress!
        )
    }
    guard status == errSecSuccess else {
        throw PKCEError.randomGenerationFailed(status)
    }
    return Data(bytes).base64URLWithoutPadding()
}

func pkceS256Challenge(verifier: String) -> String {
    let digest = SHA256.hash(data: Data(verifier.utf8))
    return Data(digest).base64URLWithoutPadding()
}
```

`secureRandomURLToken()` tạo 32 bytes ngẫu nhiên và mã hóa base64url thành **43 ký tự không padding**, đáp ứng độ dài tối thiểu của verifier. Sử dụng generator này riêng cho `code_verifier`, `state` và `nonce` theo từng attempt. Mã là minh họa cho iOS dùng CryptoKit/Security; **không log verifier hoặc các tokens**. Trong production, thư viện OIDC đã kiểm chứng thường cung cấp PKCE implementation phù hợp, giảm rủi ro tự cài sai.

### 4.3. Android Kotlin: SecureRandom, SHA-256, base64url

```kotlin
import android.util.Base64
import java.security.MessageDigest
import java.security.SecureRandom

private fun base64UrlNoPadding(input: ByteArray): String =
    Base64.encodeToString(
        input,
        Base64.URL_SAFE or Base64.NO_WRAP or Base64.NO_PADDING
    )

fun newCodeVerifier(): String {
    val bytes = ByteArray(32)
    SecureRandom().nextBytes(bytes)
    return base64UrlNoPadding(bytes)
}

fun s256Challenge(verifier: String): String {
    val sha = MessageDigest.getInstance("SHA-256")
    return base64UrlNoPadding(
        sha.digest(verifier.toByteArray(Charsets.US_ASCII))
    )
}
```

Đây là Kotlin Android dựa trên SDK Java/Android. Với thư viện AppAuth for Android, ưu tiên dùng hỗ trợ PKCE sẵn có theo tài liệu phiên bản dự án, thay vì tự ghép URL/token exchange tại nhiều nơi.

## 5. state, nonce, PKCE và redirect URI có nhiệm vụ khác nhau

| Thành phần | Nằm ở bước nào | Bảo vệ gì | Không thay thế |
|---|---|---|---|
| `state` | Authorization request và callback | Gắn callback vào **đúng phiên yêu cầu** / chống CSRF, login injection | PKCE hoặc nonce |
| `nonce` | Authorization request và ID token | Gắn ID token với authentication request, chống token replay/substitution trong OIDC | `state` hoặc access-token authorization |
| `code_verifier` | Token request | Bằng chứng cho PKCE challenge | Client secret hoặc password |
| `code_challenge` + `S256` | Authorization request | Cam kết với verifier | Kiểm tra issuer/redirect |
| `redirect_uri` | Authorization request và token exchange | Đích callback đăng ký, phải khớp contract | Chứng thực người dùng |
| `client_id` | Authorization/token request | Xác định registration của public client | Bí mật có thể giữ trong binary |
| `scope` | Authorization request | Phạm vi quyền xin cấp | Quyền truy cập từng tài nguyên |
| `issuer` | Provider metadata/ID token | Nhận diện IdP đúng | Validation chữ ký hay audience |

Đừng dùng một chuỗi `state = "123"` cho mọi lần đăng nhập hoặc dùng `nonce` của lần trước. Mỗi attempt cần **ngữ cảnh tạm thời riêng** và được đánh dấu **đã tiêu thụ** khi callback/token exchange kết thúc, kể cả thất bại.

### 5.1. Mô hình một login attempt

```text
LoginAttempt:
    attemptID        = ID nội bộ để phân biệt lần đăng nhập
    issuer           = IdP đã chọn
    clientID         = public client registration
    redirectURI      = exact registered URI
    state            = high-entropy random string
    nonce            = high-entropy random string
    codeVerifier     = high-entropy random string
    createdAt        = thời điểm bắt đầu, dùng timeout policy
    pendingTarget    = route định quay lại sau login, tối thiểu
    status           = waiting / exchanging / consumed / cancelled
```

Nếu người dùng nhấn Đăng nhập hai lần, app phải có quy tắc **single active attempt** hoặc quản lý nhiều attempt theo ID, không giữ một biến global `lastState` rồi dùng cho tất cả callbacks. Khi người dùng cancel, đổi account hoặc app khởi chạy lại, dữ liệu attempt cũ phải bị vô hiệu hóa theo chính sách.

### 5.2. Kiểm tra redirect không chỉ so sánh `state`

Khi OS đưa callback về app:

1. Kiểm tra callback thuộc **redirect URI đã đăng ký**: scheme, host, path, port nếu cần; không nhận URI ngoài allowlist.
2. Kiểm tra có **attempt đang chờ** và chưa được xử lý.
3. Nếu callback chứa `error`, xử lý theo protocol, không ép phải có code.
4. Nếu có `code`, so sánh `state` **exactly**, không để nil/empty mặc định được chấp nhận.
5. Xác định đúng authorization server/issuer theo quy tắc chống **mix-up**, nhất là khi app hỗ trợ nhiều IdP.
6. Đánh dấu attempt đang trao đổi và không cho cùng code callback kích hoạt nhiều token requests.
7. Đổi code ở token endpoint đã chọn, với **đúng redirect URI và verifier** của attempt.
8. Sau khi nhận token, kiểm tra ID token đầy đủ rồi mới coi login thành công.

**Không parse bất kỳ `code` nào từ một intent/URL rồi đem đổi token ngay.** Route handler và login coordinator phải cùng kiểm tra context đã khởi tạo; callback ngoài là **untrusted input** cho tới khi các điều kiện được chứng minh.

## 6. OIDC discovery và metadata của nhà cung cấp

Với OIDC, provider thường có tài liệu discovery theo issuer:

```text
Issuer (ví dụ):
    https://login.example.com

Discovery (theo contract):
    https://login.example.com/.well-known/openid-configuration
```

Metadata có thể chỉ ra:

- `issuer`
- `authorization_endpoint`
- `token_endpoint`
- `jwks_uri`
- `userinfo_endpoint` nếu provider hỗ trợ
- `end_session_endpoint` khi tính năng logout được công bố
- `response_types_supported`
- `code_challenge_methods_supported`
- `id_token_signing_alg_values_supported`

Ứng dụng cần kiểm tra **issuer chính xác** và những endpoint được trả đúng nguồn tin cậy, không lấy `issuer` hoặc `jwks_uri` tùy ý từ một deep link do người dùng nhập. Nếu app hỗ trợ nhiều IdP, danh sách trusted issuers/registrations phải được cấu hình và ánh xạ rõ.

### 6.1. Không tự dựng mọi URL từ issuer

Một provider có thể đặt `authorization_endpoint` và `token_endpoint` ở các đường dẫn hoặc host được kiểm soát khác. **Đọc từ metadata đã xác minh**, không tự ghép `issuer + "/authorize"` rồi coi chắc đúng. Cũng không lấy discovery từ nguồn HTTP plaintext hoặc cho đối tượng không tin cậy chọn bất cứ domain nào để tránh SSRF/mix-up/credential leakage trong kiến trúc có backend.

### 6.2. Khóa ký và JWKS

`jwks_uri` chỉ ra tài liệu công khai chứa public keys phục vụ xác minh chữ ký token ký số theo contract. Provider có thể **rotate signing keys**, nên ứng dụng/validator cần cache hợp lý và cập nhật theo `kid`/policy, thay vì hard-code một public key vĩnh viễn. **JWKS không chứa private key**; không nhầm nó với nơi lấy refresh token.

Phần kiểm tra ID token sẽ được trình bày riêng. Với production, ưu tiên **thư viện OIDC đã được kiểm chứng và bảo trì** cho discovery, PKCE, token response và validation thay vì tự viết JWT verifier chỉ bằng base64 decode.

## 7. Tạo authorization request đúng hợp đồng

Authorization request thường là **HTTP GET navigation** tới authorization endpoint trong external browser. Với OIDC Authorization Code + PKCE, các tham số tiêu biểu:

```text
response_type=code
client_id=<public-client-id>
redirect_uri=<registered-redirect-uri>
scope=openid profile inventory.read
state=<random-per-attempt>
nonce=<random-per-attempt>
code_challenge=<S256-output>
code_challenge_method=S256
```

`scope` trong ví dụ có `openid` để bật OIDC, `profile` xin thông tin bổ sung nếu cần, và `inventory.read` là scope **do API giả định công bố**. Một IdP có thể không cho client yêu cầu scope API trực tiếp như thế; cần tuân thủ client registration và chính sách audience/resource của provider. Đừng xin `email`, `phone`, `offline_access` nếu nghiệp vụ không cần.

### 7.1. Swift: Authorization URL bằng URLComponents

```swift
import Foundation

struct OAuthAuthorizationConfig {
    let authorizationEndpoint: URL
    let clientID: String
    let redirectURI: String
    let scopes: [String]
}

struct OAuthLoginAttempt {
    let state: String
    let nonce: String
    let codeVerifier: String
    let redirectURI: String
}

enum OAuthRequestError: Error {
    case invalidAuthorizationURL
}

func buildAuthorizationURL(
    config: OAuthAuthorizationConfig,
    attempt: OAuthLoginAttempt
) throws -> URL {
    guard config.authorizationEndpoint.scheme == "https",
          config.redirectURI == attempt.redirectURI,
          var components = URLComponents(
              url: config.authorizationEndpoint,
              resolvingAgainstBaseURL: false
          ) else {
        throw OAuthRequestError.invalidAuthorizationURL
    }

    components.queryItems = [
        URLQueryItem(name: "response_type", value: "code"),
        URLQueryItem(name: "client_id", value: config.clientID),
        URLQueryItem(name: "redirect_uri", value: attempt.redirectURI),
        URLQueryItem(
            name: "scope",
            value: config.scopes.joined(separator: " ")
        ),
        URLQueryItem(name: "state", value: attempt.state),
        URLQueryItem(name: "nonce", value: attempt.nonce),
        URLQueryItem(
            name: "code_challenge",
            value: pkceS256Challenge(verifier: attempt.codeVerifier)
        ),
        URLQueryItem(name: "code_challenge_method", value: "S256")
    ]
    guard let url = components.url else {
        throw OAuthRequestError.invalidAuthorizationURL
    }
    return url
}
```

Ví dụ này phụ thuộc `pkceS256Challenge` đã định nghĩa ở mục 4. Với endpoint có query parameters riêng hợp lệ từ discovery, không được **xóa các tham số cần thiết** một cách vô ý; có thể chọn thêm vào `components.queryItems` sau khi kiểm tra conflicts/duplicate. Không cho dữ liệu ngoài tùy ý thêm các tham số bảo mật như `redirect_uri`, `state`, `code_challenge` hoặc `client_id`.

### 7.2. Chú ý response mode, audience và provider-specific parameters

Một số provider dùng tham số `resource` hoặc `audience` để yêu cầu access token cho API cụ thể, hoặc hỗ trợ `prompt`, `login_hint`, `max_age` và những extension khác. Những tham số đó **không mặc định là chuẩn chung của mọi IdP**; chỉ dùng khi tài liệu provider xác nhận. `login_hint` không thay bằng chứng xác thực; tuyệt đối không gắn mật khẩu/OTP vào query parameters.

Khi backend/provider hỗ trợ nâng cao như **Pushed Authorization Requests (PAR)** hoặc ký authorization request, app cần tuân thủ chính sách cụ thể. Không tự thêm một tham số vì đọc thấy tên tương tự ở nhà cung cấp khác.

### 7.3. Authorization request nên được đăng ký và ràng buộc

Một client registration có thể quy định:

- Exact `redirect_uris` được chấp nhận.
- Các authorization grant/response types được phép.
- PKCE S256 bắt buộc.
- Scopes/audiences có thể xin.
- IdP/issuer cố định.
- Tùy chính sách, thời gian sống code và refresh token.

Server phải kiểm tra redirect URI **theo registration**; app cũng phải kiểm tra callback theo attempt. Không cho client tự chọn một redirect URI tùy ý ở runtime chỉ vì nó có cùng tiền tố với URI đã đăng ký.

## 8. iOS: ASWebAuthenticationSession và callback

Trên iOS, `ASWebAuthenticationSession` là API hệ thống dành cho xác thực web. Nó có trách nhiệm mở trải nghiệm browser phù hợp và chuyển callback cho ứng dụng; **không tự thay thế OIDC client logic** như tạo PKCE, đổi code, kiểm tra token, làm mới phiên.

### 8.1. Ví dụ dùng custom scheme để minh họa API

Giả sử provider đã đăng ký một redirect URI:

```text
com.example.inventory:/oauth2redirect
```

App phải khai báo URL scheme tương ứng trong cấu hình iOS và bảo đảm scheme không bị chọn tùy tiện từ dữ liệu ngoài. Private-use scheme có nguy cơ **collision** nếu app khác đăng ký cùng scheme; vì thế PKCE/state và các kiểm tra callback là bắt buộc. Khi IdP và phiên bản nền tảng hỗ trợ **claimed HTTPS redirects/Universal Links** và API xác thực web thích hợp, cân nhắc dùng chúng để giảm rủi ro tranh chấp scheme.

Một coordinator đơn giản nhận callback:

```swift
import AuthenticationServices
import UIKit

@MainActor
final class BrowserLoginCoordinator:
    NSObject, ASWebAuthenticationPresentationContextProviding {

    private let anchorWindow: UIWindow
    private var session: ASWebAuthenticationSession?

    init(anchorWindow: UIWindow) {
        self.anchorWindow = anchorWindow
        super.init()
    }

    func presentationAnchor(
        for session: ASWebAuthenticationSession
    ) -> ASPresentationAnchor {
        return anchorWindow
    }

    func start(
        authorizationURL: URL,
        onCompletion: @escaping (URL?, Error?) -> Void
    ) -> Bool {
        guard session == nil else { return false }
        let auth = ASWebAuthenticationSession(
            url: authorizationURL,
            callbackURLScheme: "com.example.inventory"
        ) { [weak self] callbackURL, error in
            Task { @MainActor [weak self] in
                self?.session = nil
                onCompletion(callbackURL, error)
            }
        }
        auth.presentationContextProvider = self
        session = auth
        if !auth.start() {
            session = nil
            return false
        }
        return true
    }

    func cancel() {
        session?.cancel()
        session = nil
    }
}
```

**Phạm vi ví dụ:** dùng initializer với `callbackURLScheme` cho **custom URI scheme**. Những phiên bản iOS mới cung cấp các cơ chế callback web được hệ thống hỗ trợ khác nhau; với claimed HTTPS redirects, phải dùng **API callback và association phù hợp với deployment target**, không chỉ đổi chuỗi `callbackURLScheme` thành `https`. App production phải gắn coordinator với **UIWindowScene đang active** và chỉ gọi `start` khi window hợp lệ. Coordinator giữ `anchorWindow` để có một presentation anchor thật trong suốt phiên; chủ sở hữu phải giải phóng coordinator/session khi scene đóng.

**Trách nhiệm của `onCompletion`:** đó chỉ là cửa nhận `callbackURL` hoặc lỗi/cancel. Login coordinator ở cấp cao hơn phải kiểm tra redirect URI, `state`, `error`, issuer, code dùng một lần, rồi **gửi token request** và kiểm tra OIDC. Không đánh dấu `SignedIn` ngay khi callback có `code`.

### 8.2. Xử lý người dùng hủy phiên

Khi người dùng đóng cửa sổ xác thực, `ASWebAuthenticationSession` có thể trả về lỗi hủy. Đây là **hành động bình thường**, không phải chứng cứ mạng bị lỗi hoặc mật khẩu sai. App nên trở về màn thích hợp, không báo “Đăng nhập thất bại do Internet” sai ngữ cảnh và không giữ một `LoginAttempt` được phép nhận callback vĩnh viễn.

### 8.3. Không đặt trình duyệt xác thực trong SwiftUI body

`body` của SwiftUI có thể được tính lại nhiều lần. Khởi tạo `ASWebAuthenticationSession` trong `body` sẽ tạo nhiều phiên, đổi state/verifier giữa chừng hoặc xuất hiện prompt lặp. Hãy bắt đầu từ **sự kiện người dùng**, giữ coordinator/session ở owner phù hợp và gắn với scene/lifecycle. Nếu user chọn nhiều tài khoản hoặc provider, phải kết thúc/đánh dấu attempt cũ rồi mới khởi động attempt mới theo policy.

### 8.4. AppAuth for iOS

Trong nhiều dự án, có thể sử dụng **AppAuth for iOS** (hoặc một OIDC SDK bảo trì tốt, có hỗ trợ native public client) để xử lý authorization request, PKCE, callback, token exchange và refresh state. Nên đánh giá theo:

- Tương thích deployment target, Swift/concurrency và SDK.
- Hỗ trợ external user-agent đúng yêu cầu.
- Hỗ trợ OIDC discovery/issuer/nonce/token validation theo contract.
- Xử lý concurrent login/refresh, redirect registration và lỗi.
- Lịch cập nhật bảo mật, khả năng test với IdP thực.

Không coi một SDK “có phương thức login()” là bằng chứng nó kiểm tra **ID token signature, issuer, audience, nonce** đúng yêu cầu. Cần xác minh theo tài liệu và test tích hợp.

## 9. Android: Custom Tabs, AppAuth và verified redirect

Trên Android, ứng dụng thường mở authorization endpoint bằng **browser/Custom Tabs**, có thể thông qua **AppAuth for Android** thay vì tự viết tất cả cơ chế giao thức và task restoration.

### 9.1. Dựng authorization URL bằng Android Uri

```kotlin
import android.net.Uri

data class NativeAuthAttempt(
    val state: String,
    val nonce: String,
    val codeVerifier: String
)

fun buildAndroidAuthorizeUri(
    authorizationEndpoint: String,
    clientID: String,
    redirectURI: String,
    attempt: NativeAuthAttempt
): Uri {
    val base = Uri.parse(authorizationEndpoint)
    require(base.scheme == "https")
    require(base.host != null)

    return base.buildUpon()
        .appendQueryParameter("response_type", "code")
        .appendQueryParameter("client_id", clientID)
        .appendQueryParameter("redirect_uri", redirectURI)
        .appendQueryParameter("scope", "openid profile inventory.read")
        .appendQueryParameter("state", attempt.state)
        .appendQueryParameter("nonce", attempt.nonce)
        .appendQueryParameter(
            "code_challenge",
            s256Challenge(attempt.codeVerifier)
        )
        .appendQueryParameter("code_challenge_method", "S256")
        .build()
}
```

Ví dụ dùng `s256Challenge` ở mục 4; **không** chứa toàn bộ logic IdP discovery, URI allowlist, redirect capture hay token validation. `authorizationEndpoint`, `redirectURI` và client registration phải đến từ cấu hình tin cậy. Nếu endpoint có query sẵn, xử lý các tham số trùng và ràng buộc bảo mật rõ; không cho bên ngoài chèn `state` mới vào request.

Một Custom Tab có thể được mở bằng browser API tương ứng, nhưng việc tự mở URL **không tự tạo một client OIDC đầy đủ**. Thư viện AppAuth giúp phối hợp launcher, pending intent/redirect, request state và token exchange; kiểm tra phiên bản/dependency cụ thể của dự án trước khi viết mã integration.

### 9.2. App Links: callback qua HTTPS domain đã liên kết

Ví dụ domain ứng dụng đã được tổ chức kiểm soát:

```text
https://app.example.com/oauth2redirect
```

Trong AndroidManifest.xml, Activity được đăng ký để nhận đúng route:

```xml
<activity
    android:name=".AuthRedirectActivity"
    android:exported="true">
    <intent-filter android:autoVerify="true">
        <action android:name="android.intent.action.VIEW" />
        <category android:name="android.intent.category.DEFAULT" />
        <category android:name="android.intent.category.BROWSABLE" />
        <data
            android:scheme="https"
            android:host="app.example.com"
            android:path="/oauth2redirect" />
    </intent-filter>
</activity>
```

Đoạn XML chỉ là fragment manifest, giả định `.AuthRedirectActivity` có implementation, task/launch mode đúng thư viện auth và app có configuration đầy đủ. **Đặt `autoVerify` chưa đủ để xác minh domain**: cần xuất bản tài liệu **Digital Asset Links (`assetlinks.json`)** đúng vị trí với application ID và certificate fingerprint của đúng bản build. Người dùng hoặc OS có thể chọn browser khi association không hợp lệ; app cần xử lý trường hợp callback không tới.

### 9.3. Private-use URI scheme

Một redirect dạng:

```text
com.example.inventory:/oauth2redirect
```

có thể dùng khi provider hỗ trợ private-use scheme. Nhưng app Android khác có thể đăng ký cùng scheme; OS dispatch không phải bằng chứng callback đáng tin. Phải dùng PKCE, `state`, xác minh redirect/issuer và tránh nhiều Activity cùng xử lý một code. Nếu provider hỗ trợ **claimed HTTPS redirect**, nên đánh giá ưu tiên theo hướng dẫn native-app và khả năng xác minh thực tế của môi trường phát hành.

### 9.4. Callback qua Activity không phải dấu hiệu đăng nhập thành công

Khi `AuthRedirectActivity` nhận `Intent.data`:

1. Xác minh URI đúng scheme/host/path đã đăng ký.
2. Đưa URI vào **login coordinator** đang giữ `LoginAttempt`, không tự đổi code không kiểm tra.
3. So sánh `state`, xử lý `error`, token exchange và OIDC validation.
4. Không dùng `intent.getStringExtra("access_token")` từ Activity exported như nguồn token tin cậy.
5. Bảo đảm một callback xử lý **một lần** dù Activity nhận qua `onCreate` hoặc `onNewIntent`, hoặc app bị tạo lại.
6. Không ghi code/state/URI đầy đủ vào logcat.

Nếu app bị hệ thống kết thúc trong lúc browser đang mở, login attempt có thể không còn trong RAM. Có thể **khôi phục một attempt nhỏ, có thời hạn và được bảo vệ** theo cơ chế phù hợp, hoặc hủy attempt và yêu cầu người dùng đăng nhập lại. **Không được bỏ qua state validation** chỉ vì hệ thống vừa khởi chạy lại app.

### 9.5. Lựa chọn thư viện và kết nối Activity

Một tích hợp AppAuth for Android thông thường cần:

- `AuthorizationServiceConfiguration` từ discovery hoặc endpoint tin cậy.
- `AuthorizationRequest` với client ID, redirect URI, `code`, PKCE và scope OIDC.
- Browser/Custom Tabs do thư viện điều phối.
- Receiver/callback handling theo manifest và phiên bản SDK.
- Token request, token state/refresh policy và listener lỗi.
- API client chỉ dùng token có audience/scope phù hợp; UI nhận state từ repository/session owner.

Không copy một snippet từ phiên bản thư viện khác rồi suy rằng `AuthorizationRequest.Builder` hoặc activity redirect APIs vẫn giữ cùng signature. Phiên bản runtime và cấu hình provider là **phần cần khóa và test** khi xây ứng dụng.

## 10. Parse callback một cách phòng thủ

Callback URL là **dữ liệu nhập ngoài** dù được OS chuyển tới ứng dụng. Nó có thể có tham số trùng, thiếu `state`, `error`, `code` sai hoặc được gửi khi không có attempt đang chờ.

### 10.1. Swift: parser cho một redirect URI đã đăng ký

```swift
import Foundation

enum OAuthCallbackError: Error {
    case wrongRedirect
    case invalidParameters
    case stateMismatch
    case providerError(String)
}

func readAuthorizationCode(
    from callback: URL,
    registeredRedirect: URL,
    expectedState: String
) throws -> String {
    // So sánh components định danh callback, không cho query
    // chứa credentials tự đổi host/path/port.
    guard callback.scheme == registeredRedirect.scheme,
          callback.host == registeredRedirect.host,
          callback.path == registeredRedirect.path,
          callback.port == registeredRedirect.port,
          callback.fragment == nil,
          let components = URLComponents(
              url: callback,
              resolvingAgainstBaseURL: false
          ) else {
        throw OAuthCallbackError.wrongRedirect
    }

    let params = components.queryItems ?? []
    func onlyValue(_ key: String) -> String? {
        let matches = params.filter { $0.name == key }
        guard matches.count == 1,
              let value = matches.first?.value,
              !value.isEmpty else { return nil }
        return value
    }

    guard let state = onlyValue("state"), state == expectedState else {
        throw OAuthCallbackError.stateMismatch
    }
    if let providerError = onlyValue("error") {
        throw OAuthCallbackError.providerError(providerError)
    }
    guard params.filter({ $0.name == "error" }).isEmpty,
          let code = onlyValue("code") else {
        throw OAuthCallbackError.invalidParameters
    }
    return code
}
```

Ví dụ parse cho **authorization code response qua query** với redirect đã đăng ký, cố ý không hỗ trợ `form_post` hoặc các response modes khác. Trong sản phẩm, cần so sánh redirect canonical theo chính sách provider (bao gồm case/normalization cần thiết), kiểm tra **không có duplicate security params**, bảo vệ mix-up/issuer và giữ attempt single-use. `state` là chuỗi random đủ entropy; so sánh chính xác là bắt buộc. Với error response đôi khi thiếu `state` theo triển khai không tuân chuẩn, app nên **từ chối/hủy login** thay vì xử lý như một attempt hợp lệ.

**Lưu ý:** nếu đăng ký redirect URI có query cố định, parser cần **khớp và giữ các query đã đăng ký** theo contract, không chỉ so scheme/host/path rồi chấp nhận mọi tham số. Trong ví dụ, redirect URI được giả định **không có query cố định**.

### 10.2. Từ callback đến session state

```mermaid
stateDiagram-v2
    [*] --> SignedOut
    SignedOut --> Preparing: User taps Sign in
    Preparing --> WaitingBrowser: PKCE/state/nonce created
    WaitingBrowser --> Exchanging: Valid redirect + matching state
    WaitingBrowser --> SignedOut: Cancel/timeout/invalid callback
    Exchanging --> Validating: Code exchanged
    Exchanging --> SignedOut: Token request rejected
    Validating --> SignedIn: ID token valid + session saved
    Validating --> SignedOut: Invalid token/issuer/nonce
    SignedIn --> Refreshing: Access token expires
    Refreshing --> SignedIn: Refresh succeeded
    Refreshing --> SignedOut: Refresh definitively invalid
    SignedIn --> SignedOut: Logout/account switch
```

Đây là mô hình logic. Nếu app cần khôi phục phiên, `CheckingSession` nên được thể hiện riêng trên UI lúc khởi chạy để **không chớp dữ liệu được bảo vệ trước khi xác minh**. Các thao tác storage/network có thể có `RetryableError` thay vì luôn chuyển thẳng về SignedOut.

## 11. Đổi authorization code lấy token

Sau khi callback hợp lệ, **token request được gửi trực tiếp từ client tới token endpoint của đúng authorization server** qua HTTPS (hoặc qua kiến trúc backend riêng được thiết kế rõ). Với public native client:

```http
POST /oauth/token HTTP/1.1
Host: login.example.com
Content-Type: application/x-www-form-urlencoded
Accept: application/json

grant_type=authorization_code&
client_id=inventory-native-client&
code=example-one-time-code&
redirect_uri=com.example.inventory%3A%2Foauth2redirect&
code_verifier=example-43-char-random-verifier
```

**Đây là cấu trúc minh họa**, không phải HTTP request hợp lệ đầy đủ nếu các giá trị ví dụ không khớp attempt/provider. Token endpoint và body parameters phải lấy theo contract của IdP. **Không thêm client secret hard-code vào binary** để cố coi app là confidential client.

### 11.1. Dữ liệu trả về token endpoint

```json
{
  "access_token": "redacted-access-token",
  "token_type": "Bearer",
  "expires_in": 3600,
  "id_token": "redacted-oidc-id-token",
  "refresh_token": "redacted-refresh-token",
  "scope": "openid profile inventory.read"
}
```

Các chuỗi `redacted-...` chỉ là placeholder. **Không đặt token thật trong tài liệu, log hoặc unit-test snapshots**. `refresh_token` là tùy chọn: provider có thể không cấp, hoặc chỉ cấp khi scope/policy cho phép. `expires_in` là số giây sống còn của access token theo contract; app nên có clock-skew margin phù hợp, không dùng token đã hết hạn để gọi API rồi retry vô hạn.

### 11.2. Swift: encode form request an toàn

```swift
import Foundation

struct OAuthTokenResponse: Decodable {
    let accessToken: String
    let tokenType: String
    let expiresIn: Int?
    let idToken: String?
    let refreshToken: String?
    let scope: String?
}

enum TokenExchangeError: Error {
    case invalidEndpoint
    case unexpectedResponse
    case rejected(Int)
    case malformedResponse
}

func exchangeCode(
    endpoint: URL,
    clientID: String,
    code: String,
    redirectURI: String,
    codeVerifier: String,
    session: URLSession
) async throws -> OAuthTokenResponse {
    guard endpoint.scheme == "https" else {
        throw TokenExchangeError.invalidEndpoint
    }

    var form = URLComponents()
    form.queryItems = [
        URLQueryItem(name: "grant_type", value: "authorization_code"),
        URLQueryItem(name: "client_id", value: clientID),
        URLQueryItem(name: "code", value: code),
        URLQueryItem(name: "redirect_uri", value: redirectURI),
        URLQueryItem(name: "code_verifier", value: codeVerifier)
    ]
    guard let body = form.percentEncodedQuery?
        .data(using: .utf8) else {
        throw TokenExchangeError.malformedResponse
    }

    var request = URLRequest(url: endpoint)
    request.httpMethod = "POST"
    request.setValue(
        "application/x-www-form-urlencoded",
        forHTTPHeaderField: "Content-Type"
    )
    request.setValue(
        "application/json",
        forHTTPHeaderField: "Accept"
    )
    request.httpBody = body
    request.timeoutInterval = 20

    let (bytes, response) = try await session.data(for: request)
    try Task.checkCancellation()
    guard let http = response as? HTTPURLResponse else {
        throw TokenExchangeError.unexpectedResponse
    }
    guard http.statusCode == 200 else {
        throw TokenExchangeError.rejected(http.statusCode)
    }
    let decoder = JSONDecoder()
    decoder.keyDecodingStrategy = .convertFromSnakeCase
    guard let tokenResponse = try? decoder.decode(
        OAuthTokenResponse.self,
        from: bytes
    ), !tokenResponse.accessToken.isEmpty,
       tokenResponse.tokenType.caseInsensitiveCompare("Bearer")
        == .orderedSame else {
        throw TokenExchangeError.malformedResponse
    }
    return tokenResponse
}
```

**Đây là ví dụ token-exchange core, không phải login implementation đầy đủ.** Nó chưa xử lý error body (`invalid_grant`, `invalid_client`, `temporarily_unavailable`), JSON content type, refresh-token rotation, nonce validation hay JWT signature. Quan trọng hơn, **không được chuyển UI sang SignedIn ngay khi hàm này trả về**: phải kiểm tra ID token và session policy ở mục kế tiếp.

Trong thực tế, `URLComponents.percentEncodedQuery` thường tạo percent-encoding phù hợp cho các ký tự URL. Với provider có yêu cầu **application/x-www-form-urlencoded** đặc thù (space thành `+`), cần sử dụng form encoder tuân chuẩn đã được kiểm thử; ví dụ các giá trị code/verifier/client_id/redirect URI ở flow này được biểu diễn bằng percent-encoding, không tự nối chuỗi chưa escape. Không đưa form body vào request logging.

### 11.3. Code dùng một lần và xử lý lỗi

Authorization code thường ngắn hạn và **single-use**. Nếu callback xử lý lặp hoặc token exchange timeout:

- Không tự coi code có thể được đổi lần nữa và tạo session mới.
- Nếu server đã tiêu thụ code, lần thứ hai có thể trả `invalid_grant`.
- Đánh dấu attempt đã xử lý/hết hạn đúng cách và yêu cầu đăng nhập lại khi cần.
- Không phát request khác tới một token endpoint không nằm trong issuer configuration.
- Không hiện error detail chứa token/code trong UI.

Việc có PKCE không làm code có thể tái sử dụng. Mỗi lần login mới tạo **state, nonce, verifier mới**.

## 12. ID token: chứng thực danh tính đúng cách

Trong OIDC, **ID token** thường là JWT được **ký** bởi OpenID Provider. Ứng dụng muốn tin một ID token phải **xác minh toàn bộ những điều kiện có liên quan**, không chỉ base64-decode payload và đọc `email`.

### 12.1. Những claims cốt lõi

| Claim | Ý nghĩa | Kiểm tra |
|---|---|---|
| `iss` | Issuer phát hành token | **Khớp chính xác trusted issuer** |
| `sub` | Định danh subject tại issuer | Có mặt và phù hợp contract |
| `aud` | Audience/client được cấp token | Bao gồm **client_id** đúng |
| `exp` | Thời điểm hết hạn | Token chưa hết hạn (clock skew policy hợp lý) |
| `iat` | Thời điểm phát hành | Có mặt và hợp lệ theo validation policy |
| `nonce` | Gắn token với authorization request | Khớp nonce của attempt khi nonce được gửi |
| `azp` | Authorized party trong trường hợp liên quan | Kiểm tra theo OIDC khi cần, nhất là nhiều audiences |
| `auth_time` | Thời điểm người dùng xác thực | Xem xét khi `max_age` hoặc chính sách yêu cầu |
| `at_hash` | Hash ràng buộc access token ở các response/flow liên quan | Kiểm tra theo trường hợp OIDC yêu cầu |

Ngoài claims, **phải xác minh chữ ký và thuật toán được allowlist** với key hợp lệ của issuer. Không chấp nhận `alg=none` hoặc tin tùy ý `jku`/URL khóa trong token do bên ngoài gửi. Cần xử lý key rotation theo `kid`, `jwks_uri` tin cậy và cache đúng hạn.

### 12.2. Ví dụ token có vẻ hợp lệ nhưng vẫn phải từ chối

```json
{
  "iss": "https://untrusted-idp.example",
  "sub": "user-42",
  "aud": "inventory-native-client",
  "exp": 1893456000,
  "iat": 1893452400,
  "nonce": "redacted-nonce"
}
```

Ngay cả khi `aud` đúng và `exp` chưa hết hạn, **issuer sai** khiến token không được chấp nhận. Hơn nữa, đoạn JSON trên **không phải JWT đã ký**, chỉ minh họa claims; có payload đọc được không có nghĩa chữ ký hợp lệ.

### 12.3. Subject là khóa danh tính tốt hơn email

Trong nhiều hệ thống, nên định danh một tài khoản qua **cặp (`iss`, `sub`)**, không chỉ email:

- Email có thể được đổi, chưa verified hoặc trùng trong chính sách liên kết tài khoản.
- `sub` có ý nghĩa trong **phạm vi issuer**; hai issuers có thể phát cùng chuỗi `sub`.
- Claim `email_verified` chỉ có ý nghĩa theo IdP và chính sách dự án, không thay authorization.
- Khi cần ghép hai tài khoản IdP, phải có quy trình account linking được backend kiểm soát; không ghép tự động chỉ vì email giống nhau.

### 12.4. Kiểm tra access token ở resource server

Resource server (API) phải xác minh token được cấp cho **đúng resource/audience**, đúng issuer/trust, chữ ký hoặc introspection tương ứng, expiration, scope và quyền trên từng tài nguyên. Native client **không thể cấp thêm quyền** bằng cách chỉnh token payload hoặc xem một claim chưa xác thực.

Một access token có thể:

- Là **opaque string** cần introspection ở server.
- Là JWT mà **resource server** có quy tắc validation riêng.
- Bị revoke dù `exp` vẫn còn trong tương lai, tùy mô hình session/provider.

**Không dùng ID token thay access token để gọi API chỉ vì cả hai đều có ba đoạn ngăn bởi dấu chấm.**

### 12.5. Dùng thư viện kiểm chứng thay vì tự viết JWT parser

Mã `String.split(separator: ".")` rồi `JSONDecoder` để lấy claims chỉ là **đọc dữ liệu không được xác thực**. Tích hợp production nên dùng OIDC library/SDK có khả năng validation theo chuẩn, đúng issuer/client registration và chống algorithm confusion, xử lý key rotation và nonce. Những gì được kiểm tra phải được xác minh bằng **test có token giả mạo**, không chỉ qua happy path.

## 13. Phân biệt access token, ID token và refresh token

| Đặc tính | Access token | ID token | Refresh token |
|---|---|---|---|
| Mục đích | Cho phép gọi protected API | Chứng thực danh tính cho OIDC client | Xin access token mới theo chính sách |
| Bên tiêu thụ chính | Resource server | OIDC client | Token endpoint của authorization server |
| Định dạng | Có thể opaque hoặc JWT | Thường là signed JWT | Thường opaque; contract do IdP định nghĩa |
| Có thể gửi tới API phiếu? | **Có**, nếu đúng audience/scope | **Không dùng làm thay thế** | **Không** |
| Có thể lưu bền vững? | Theo threat model/expiry | Theo nhu cầu UI và retention | Chỉ khi thực sự được cấp và lưu cực kỳ cẩn thận |
| Rò rỉ gây rủi ro? | Có: bearer có thể bị dùng tới khi hết hạn/revoke | Có: lộ thông tin/identity assertions | Rất cao: có thể gia hạn phiên |

### 13.1. Token hết hạn không đồng nghĩa người dùng thay đổi

Nếu access token hết hạn, ứng dụng có thể dùng refresh token hợp lệ để lấy token mới mà không yêu cầu user nhập mật khẩu, nếu IdP cho phép. Khi refresh thất bại **tạm thời do mạng**, không nhất thiết xóa mọi dữ liệu đã lưu; có thể giữ trạng thái **NeedsNetwork/SessionTemporarilyUnavailable** và áp chính sách offline. Khi IdP báo refresh token **bị revoke, không hợp lệ hoặc thuộc tài khoản khác**, phải làm sạch phiên bảo mật, không retry vô hạn.

### 13.2. Refresh token rotation

Một số IdP triển khai **refresh token rotation**: mỗi lần dùng refresh token, server cấp refresh token **mới** và token cũ có thể không còn hợp lệ. Nếu hai API requests cùng gặp `401` rồi đều refresh bằng token cũ, chúng có thể gây:

- Một refresh thành công, refresh còn lại bị `invalid_grant`.
- Ứng dụng ghi token cũ sau token mới do completion sai thứ tự.
- Session bị đánh dấu SignedOut nhầm vì kết quả muộn từ refresh request thất bại.

Giải pháp: **một refresh owner và single-flight**. Các request chờ cùng một lần làm mới, sau đó dùng access token mới; refresh token mới được lưu **atomically theo khả năng secure store/transaction** trước khi coi phiên đã cập nhật. Khi app đổi tài khoản/logout, token generation phải thay đổi để response cũ không ghi vào session mới.

### 13.3. Refresh token không nên bị gửi đến resource server

```text
API request:
    Authorization: Bearer <access-token>

Refresh request:
    POST <trusted-token-endpoint>
    grant_type=refresh_token
    refresh_token=<refresh-token>
    client_id=<public-client-id>
```

Mỗi thông điệp có **đích và policy khác nhau**. Refresh token không nên đặt trong request headers/query tới API resource hoặc vào deep link. Với provider có yêu cầu token binding/DPoP, mTLS hay proof-of-possession khác, phải sử dụng thư viện và key management phù hợp; không chỉ thêm một header tự chế.

## 14. Lưu credential an toàn trên iOS và Android

Token là dữ liệu nhạy cảm. Một phiên được khởi tạo thành công chưa có nghĩa ứng dụng nên ghi mọi token vào storage vĩnh viễn.

### 14.1. iOS: Keychain và chính sách truy cập

**Keychain Services** hỗ trợ lưu items nhạy cảm; ứng dụng có thể chọn accessibility class, access group/entitlement và policy theo UX:

- Khi nào token cần truy cập: chỉ khi thiết bị được mở khóa hay hỗ trợ một số tác vụ nền theo chính sách?
- Có cho phép token được sao lưu/chuyển sang thiết bị khác không?
- Có cần yêu cầu sinh trắc học hoặc passcode **khi truy cập một hành động nhạy cảm** không?
- Khi logout/đổi account, keychain item nào phải bị xóa?
- Có cần phân tách staging/production và nhiều issuer/client registrations không?

Ví dụ wrapper Keychain được **cố ý thu nhỏ**:

```swift
import Foundation
import Security

enum CredentialStoreError: Error {
    case osStatus(OSStatus)
}

struct KeychainCredentialStore {
    let service: String

    func put(_ data: Data, account: String) throws {
        let query: [String: Any] = [
            kSecClass as String: kSecClassGenericPassword,
            kSecAttrService as String: service,
            kSecAttrAccount as String: account
        ]
        let updates: [String: Any] = [
            kSecValueData as String: data
        ]
        let updateStatus = SecItemUpdate(
            query as CFDictionary,
            updates as CFDictionary
        )
        if updateStatus == errSecSuccess { return }
        guard updateStatus == errSecItemNotFound else {
            throw CredentialStoreError.osStatus(updateStatus)
        }

        var insertion = query
        insertion[kSecValueData as String] = data
        insertion[kSecAttrAccessible as String] =
            kSecAttrAccessibleWhenUnlockedThisDeviceOnly

        let status = SecItemAdd(insertion as CFDictionary, nil)
        guard status == errSecSuccess else {
            throw CredentialStoreError.osStatus(status)
        }
    }

    func load(account: String) throws -> Data? {
        let query: [String: Any] = [
            kSecClass as String: kSecClassGenericPassword,
            kSecAttrService as String: service,
            kSecAttrAccount as String: account,
            kSecReturnData as String: true,
            kSecMatchLimit as String: kSecMatchLimitOne
        ]
        var result: CFTypeRef?
        let status = SecItemCopyMatching(
            query as CFDictionary,
            &result
        )
        if status == errSecItemNotFound { return nil }
        guard status == errSecSuccess,
              let data = result as? Data else {
            throw CredentialStoreError.osStatus(status)
        }
        return data
    }

    func remove(account: String) throws {
        let query: [String: Any] = [
            kSecClass as String: kSecClassGenericPassword,
            kSecAttrService as String: service,
            kSecAttrAccount as String: account
        ]
        let status = SecItemDelete(query as CFDictionary)
        guard status == errSecSuccess ||
              status == errSecItemNotFound else {
            throw CredentialStoreError.osStatus(status)
        }
    }
}
```

**Chú ý thiết kế:** khi item tồn tại, `SecItemUpdate` thay `kSecValueData` mà **không xóa item trước**, tránh cửa sổ mất credential của chiến lược delete-then-add. Mẫu vẫn cần xử lý `errSecDuplicateItem` khi có nhiều writers, migration accessibility attributes và thiết kế atomic persistence cho **nhiều trường session/refresh rotation**. `SecItemUpdate` ở đây không tự thay accessibility class của item cũ. Đặc biệt, phải kiểm tra nhu cầu background sync: `WhenUnlockedThisDeviceOnly` có thể không phục vụ một số trường hợp app được chạy khi máy đang khóa. Mã chưa triển khai access group, migration, multi-account namespace nâng cao hay logging policy.

**Không dùng `UserDefaults` để lưu refresh token** và không đưa token vào `@SceneStorage`, screenshot, analytics hoặc plain JSON file. Một Keychain item cũng **không bảo đảm tuyệt đối** an toàn trên thiết bị đã bị kiểm soát hoặc khi code app xử lý token không đúng.

### 14.2. Android: Keystore và storage có mã hóa

Android **Keystore** cung cấp cơ chế quản lý key, đôi khi có bảo vệ bởi phần cứng tùy thiết bị. Ứng dụng có thể dùng một key Keystore-backed để mã hóa dữ liệu credential trước khi lưu ở storage phù hợp. Thiết kế phải tính:

- Loại key và thuật toán được hỗ trợ ở phiên bản Android/thiết bị mục tiêu.
- Khả năng key trở nên không truy cập được sau thay đổi lock screen hoặc restore.
- Không đồng bộ ciphertext sang máy khác nếu key không đi kèm.
- Quy tắc backup/restore và xóa dữ liệu khi logout.
- Ranh giới giữa account A/B, staging/production và application ID.
- Đừng lưu refresh token vào **plain SharedPreferences**, logcat, Intent extras hoặc notification payload.

Nhiều thư viện lưu trữ mã hóa thay đổi tình trạng bảo trì hoặc API theo thời gian. **Chọn giải pháp đang được hỗ trợ** trong phiên bản SDK của dự án, kiểm tra cryptographic provider và backup behavior; không khẳng định một helper thư viện cũ luôn là thực hành tối ưu.

### 14.3. Credential store không thay session manager

Secure storage chỉ trả lời **bytes nằm ở đâu và được bảo vệ thế nào**. Session manager vẫn phải:

1. Kiểm tra **issuer/client/account** của session record.
2. Biết access token hết hạn lúc nào, với clock-skew margin.
3. Giữ refresh token rotation/version đúng khi nhiều request đến đồng thời.
4. Không để callback cũ ghi đè session mới.
5. Xử lý logout và token revocation.
6. Kiểm soát token trước khi gửi vào HTTP header tới đúng resource server.
7. Quyết định khi offline được xem dữ liệu cached nào và khi nào cần đăng nhập lại.

## 15. Session state machine và single-flight refresh

**Session state** nên là một đối tượng/app service có owner rõ, không phải hàng chục boolean `isLoggedIn` rời rạc trong từng view. Các trạng thái ví dụ:

```text
CheckingStoredSession
SignedOut
Authorizing(attemptID)
ExchangingCode(attemptID)
SignedIn(accountID, expiresAt)
Refreshing(accountID)
TemporarilyUnavailable(accountID, reason)
NeedsReauthentication
SigningOut
```

Một trạng thái `SignedIn` có thể vẫn cần phân biệt **access token còn dùng được** hay **refresh đang chờ mạng**. Một phiên đã được xác thực hôm qua không chứng minh người dùng hiện vẫn còn quyền với tài nguyên đang xem; backend phân quyền trên mỗi API request.

### 15.1. Luồng khi nhiều requests cùng gặp 401

```mermaid
sequenceDiagram
    participant R1 as API request A
    participant R2 as API request B
    participant SM as SessionManager
    participant OP as Token endpoint
    R1->>SM: accessToken()
    R2->>SM: accessToken()
    SM->>SM: Token hết hạn / refresh đang chạy?
    SM->>OP: Một refresh request
    Note over SM,OP: Refresh token rotation có thể trả token mới
    OP-->>SM: New tokens
    SM->>SM: Update session atomically, kiểm tra generation
    SM-->>R1: Access token mới
    SM-->>R2: Cùng access token mới
    R1->>R1: Tiếp tục request nếu hợp lệ
    R2->>R2: Tiếp tục request nếu hợp lệ
```

Nếu refresh request thất bại do `temporarily_unavailable` hoặc offline, **không mặc định logout** nếu policy cho phép chờ thử lại. Nếu refresh token bị từ chối dứt khoát, không retry vòng vô tận. Nếu người dùng logout trong lúc refresh đang chạy, kết quả đến muộn phải bị bỏ qua.

### 15.2. Swift: actor mô hình hóa một refresh đang thực hiện

```swift
import Foundation

struct TokenPair: Sendable {
    let accessToken: String
    let refreshToken: String?
    let expiresAt: Date
}

protocol TokenRefreshing: Sendable {
    func refresh(using token: String) async throws -> TokenPair
}

actor SingleFlightTokenManager {
    private struct PendingRefresh {
        let sessionVersion: UUID
        let requestID: UUID
        let task: Task<TokenPair, Error>
    }

    private var tokens: TokenPair?
    private var pending: PendingRefresh?
    private var sessionVersion = UUID()
    private let provider: any TokenRefreshing

    init(provider: any TokenRefreshing) {
        self.provider = provider
    }

    func install(_ newTokens: TokenPair) {
        sessionVersion = UUID()
        pending?.task.cancel()
        pending = nil
        tokens = newTokens
    }

    func clearSession() {
        sessionVersion = UUID()
        pending?.task.cancel()
        pending = nil
        tokens = nil
    }

    func usableAccessToken(now: Date = Date()) async throws -> String? {
        if let current = tokens,
           current.expiresAt.timeIntervalSince(now) > 60 {
            return current.accessToken
        }
        guard let refresh = tokens?.refreshToken else {
            return nil
        }

        let expectedSession = sessionVersion
        let request: PendingRefresh
        if let existing = pending {
            request = existing
        } else {
            let task = Task { [provider] in
                try await provider.refresh(using: refresh)
            }
            let created = PendingRefresh(
                sessionVersion: expectedSession,
                requestID: UUID(),
                task: task
            )
            pending = created
            request = created
        }

        do {
            let updated = try await request.task.value
            guard expectedSession == sessionVersion else { return nil }
            if pending?.requestID == request.requestID {
                tokens = updated
                pending = nil
            }
            // Các callers cùng đợi một refresh thấy cùng token
            // đã công bố; waiter thứ hai không mất kết quả.
            return tokens?.accessToken
        } catch {
            if expectedSession == sessionVersion &&
               pending?.requestID == request.requestID {
                pending = nil
            }
            throw error
        }
    }
}
```

**Đây là mô hình học tập về actor + single-flight**, giải quyết cả trường hợp **hai callers cùng chờ một refresh**: chỉ waiter đầu tiên được quyền publish token khi request ID còn active; waiter tiếp theo đọc lại token đã publish mà không mất kết quả. Vẫn chưa đủ điều kiện sử dụng trực tiếp trong production vì:

- `install`/`clearSession` ở đây không cập nhật Keychain; session production cần **persist refresh token rotation an toàn trước khi công bố token mới**, và xác định khi provider bỏ trường refresh token thì giữ lại token cũ hay bỏ theo contract.
- Nếu một caller hủy việc chờ của mình, không phải lúc nào cũng cần hủy refresh chung cho các callers khác; cần chính sách cancellation của **shared refresh task**.
- `now`, clock skew, issuer/audience, retry classification, revoked refresh token và multi-account cần xử lý rõ.

**Bài học chính:** một actor loại trừ data race nhưng **không tự loại bỏ logical race ở `await`**. Với refresh token rotation, phải thiết kế owner của phiên, generation, atomic persistence và cách chia sẻ kết quả đúng cách, không chỉ `if refreshing { await task }`.

### 15.3. Một thiết kế refresh ổn định hơn

Thay vì mỗi waiter tự ghi session sau `await`, thiết kế:

```text
SessionManager actor:
    sessionGeneration
    refreshGeneration
    currentTokens
    inFlightRefresh

getAccessToken():
    if current token còn đủ hạn: return current access token
    if inFlightRefresh exists: await kết quả của nó
    else: start ONE refresh for current session generation
    after await:
        if user session changed: reject old result
        if currentTokens already updated by another waiter:
            return currentTokens.accessToken
        else if this is the unique refresh owner:
            safely persist rotated tokens, publish state once
        return currently published access token
```

Các đường `catch` cần xóa `inFlightRefresh` chỉ cho **đúng generation**. Nếu refresh báo invalid/revoked và đó vẫn là phiên hiện tại, chuyển NeedsReauthentication. Nếu lỗi network tạm và đã có dữ liệu offline, cho phép UI hiển thị trạng thái hạn chế theo policy, không cố gọi backend bằng token hết hạn.

### 15.4. 401 khác 403 trong tầng API client

- **401:** có thể thử refresh **một lần** theo provider policy; sau đó yêu cầu đăng nhập lại nếu không thể.
- **403:** thường phải trả **AccessDenied**, không tự refresh vô hạn.
- **429/503:** thuộc rate limit/service availability; dùng backoff và UX khác.
- **403 ở một phiếu:** không có nghĩa toàn bộ phiên đã hết hạn; backend mới là nơi xác định quyền theo từng resource.

Đừng để 20 request `401` tự tạo 20 refresh token requests; đặc biệt khi refresh token rotation, hành vi này có thể làm phiên bị vô hiệu hóa.

## 16. Đăng xuất, revoke và đổi tài khoản

Logout có thể có nhiều phạm vi:

| Thao tác | Điều thực hiện | Điều không tự bảo đảm |
|---|---|---|
| **Local logout** | Xóa token/active session khỏi app; vô hiệu hóa UI protected | Browser/IdP SSO session cũng bị xóa |
| **Token revocation** | Gửi yêu cầu revoke access/refresh token nếu provider hỗ trợ | Mọi resource server dừng nhận ngay lập tức nếu cache còn hạn |
| **RP-initiated logout** | Điều hướng tới end-session endpoint qua cơ chế provider hỗ trợ | Mọi ứng dụng của tổ chức đều bị đăng xuất |
| **Account switch** | Kết thúc hoặc tách phiên A, bắt đầu phiên B | Dữ liệu offline của A tự chuyển sang B |

### 16.1. Quy trình local logout tối thiểu

1. Chặn tạo API requests mới với phiên cũ.
2. Tăng **session generation** và hủy các visible-only tasks/callback login chưa hoàn tất.
3. Xóa hoặc vô hiệu hóa token/keychain items theo account/env đúng.
4. Xóa/đặt lại navigation stack protected và pending redirect target chứa nội dung nhạy cảm.
5. Đóng hoặc ngăn đọc dữ liệu offline của tài khoản cũ theo chính sách.
6. Nếu provider hỗ trợ, thực hiện revocation/end-session flow đã được cấu hình.
7. Đặt trạng thái UI về SignedOut; không cho Back hoặc notification mở lại protected content khi chưa xác thực.

Logout không nên **xóa outbox của một tài khoản đang có các thao tác chưa đồng bộ mà không có chính sách sản phẩm**. Có thể cần hỏi người dùng, giữ dữ liệu đã mã hóa/tách theo account và ngăn đồng bộ dưới phiên khác. Tính toàn vẹn của phiếu và bảo mật đa tài khoản đều quan trọng.

### 16.2. Đổi tài khoản khi callback cũ đến muộn

```text
10:00 user bắt đầu login tài khoản A
10:01 user hủy và bắt đầu login tài khoản B
10:02 callback/login A đến muộn

Đúng:
    state/attempt của A đã invalid
    không đổi code của A thành token dùng cho session B
    không ghi refresh token A vào secure store của B
    không mở deep link phiếu của A trong data scope B
```

Một request API trả response thuộc A sau khi B đã đăng nhập cũng phải bị chặn trước khi áp UI/domain state. **Generation guard** và dữ liệu cache theo account giúp tránh leak giữa các phiên.

### 16.3. Browser SSO và “đăng xuất thật sự”

Người dùng logout khỏi app nhưng browser hoặc IdP vẫn có **SSO cookie**. Lần nhấn Đăng nhập sau có thể vào lại nhanh mà không yêu cầu mật khẩu. Đây là hệ quả của hai session khác nhau, không nhất thiết là app còn giữ access token.

Nếu sản phẩm cần logout khỏi IdP, dùng **end-session endpoint**/OIDC RP-Initiated Logout theo khả năng provider, không tự xóa cookie trình duyệt trên thiết bị hoặc dùng WebView để quản lý cookie trái mục đích. Một số IdP có confirmation UI hoặc không hỗ trợ logout toàn cục; phải đặt kỳ vọng cho người dùng đúng.

## 17. Điều hướng, deep link và phiên trong vòng đời ứng dụng

Ứng dụng không phải lúc nào cũng được mở từ launcher. Có thể nhận **Universal Link/App Link**, notification, shortcut hoặc được OS khôi phục Activity/scene. Route tới phiếu và thông điệp OIDC callback **không có cùng quyền truy cập**, dù cả hai đều là URL.

### 17.1. Tách hai bộ điều phối

```text
AppEntryResolver:
    https://app.example.com/forms/{formID}
        -> PendingRoute.Form(formID)

AuthRedirectResolver:
    com.example.inventory:/oauth2redirect?code=...&state=...
        -> OAuthCallback (chỉ khi có active LoginAttempt)
```

Không tạo một generic “nếu URL có `code` thì login, nếu không thì mở screen” parser dùng chung mà không validate scheme/host/path. Đặc biệt, đừng để public content link tự chèn `access_token`, `refresh_token` hoặc `issuer` rồi cập nhật session.

### 17.2. Mở chi tiết phiếu khi chưa đăng nhập

```mermaid
sequenceDiagram
    actor U as Người dùng
    participant OS as iOS/Android OS
    participant ROUTER as App entry router
    participant AUTH as Session/Login coordinator
    participant IDP as OIDC Provider
    participant REPO as Inventory repository
    U->>OS: Chạm link phiếu X
    OS->>ROUTER: HTTPS deep link X
    ROUTER->>AUTH: SignedIn?
    alt Chưa đăng nhập
        AUTH->>AUTH: Giữ pending target X tối thiểu
        AUTH->>IDP: Authorization Code + PKCE
        IDP-->>AUTH: Code / tokens hợp lệ
        AUTH->>AUTH: Verify OIDC session
    end
    AUTH->>REPO: Load X với access token hợp lệ
    REPO-->>AUTH: Content / Forbidden / NotFound
    AUTH-->>U: Mở X hoặc fallback an toàn
```

**Pending target không phải quyền truy cập.** Sau login, phải kiểm tra quyền với phiếu X trong phiên hiện tại; nếu user đã đổi sang tài khoản khác hoặc link đã hết hiệu lực, bỏ target hoặc hiển thị thông báo phù hợp. Không lưu access token hay toàn bộ dữ liệu phiếu bên trong pending route.

### 17.3. Cold start, warm start và nhiều scene

| Bối cảnh | Rủi ro | Thiết kế |
|---|---|---|
| Cold start từ OIDC callback | App mất attempt trong RAM | Khôi phục attempt an toàn/có hạn hoặc yêu cầu login mới, không bỏ state check |
| Warm start từ callback | Hai lần giao redirect/callback | Đánh dấu attempt single-use; không đổi code lặp |
| Notification mở phiếu | Session hết hạn/đổi account | Auth gate và phân quyền lại trước khi xem |
| Android Activity recreation | Token exchange đang chạy | Session owner có lifecycle rõ, không tạo lại auth request tùy tiện |
| iOS scene inactive | Browser xác thực được mở ngoài app | Giữ coordinator theo scene/owner, không đóng sai vì `onDisappear` đơn giản |
| iPad hai cửa sổ | Hai scene cùng nhận auth callback | Gắn attempt với scene hoặc điều phối app-level rõ, không tự áp vào mọi scene |
| Đăng xuất sau khi background sync chờ | Worker vẫn có dữ liệu thuộc account cũ | Không dùng credential của account mới để gửi outbox cũ |

Một app có thể có **nhiều scene nhưng chỉ một active account** hoặc nhiều account profiles; dù thiết kế nào, token và data scope phải nhất quán. Không đặt một biến global `pendingURL` rồi cho tất cả scenes cùng tiêu thụ.

## 18. Offline-first và bảo vệ dữ liệu sau xác thực

OAuth/OIDC không có nghĩa app cần mạng cho **mọi thao tác**. Nếu sản phẩm cho phép tạo phiếu offline, dữ liệu đã commit trong local DB vẫn tồn tại khi access token hết hạn. Nhưng ai **được phép đọc dữ liệu offline** lúc không thể liên lạc IdP là một quyết định bảo mật và sản phẩm.

### 18.1. Mô hình lưu cục bộ và outbox

```mermaid
sequenceDiagram
    actor U as Người dùng
    participant UI as Form
    participant DB as Local DB + Outbox
    participant SYNC as Sync service
    participant SESS as SessionManager
    participant API as Backend
    U->>UI: Lưu phiếu khi không có mạng
    UI->>DB: Transaction(form + operationID + accountScope)
    DB-->>UI: SavedLocally
    UI-->>U: Đã lưu trên máy — Chờ đồng bộ
    Note over DB,SYNC: Dữ liệu bền vững, độc lập màn hình
    SYNC->>SESS: Access token phù hợp accountScope?
    alt Session hợp lệ và OS cho phép chạy
        SESS-->>SYNC: Access token mới hoặc còn hạn
        SYNC->>API: POST với token + Idempotency-Key
        API-->>SYNC: ACK / Conflict / Retryable error
        SYNC->>DB: Update Synced / NeedsAttention / Pending
    else Chưa xác thực, mất mạng, phiên không còn hợp lệ
        SESS-->>SYNC: Không có token đủ quyền
        SYNC->>DB: Giữ thao tác chờ theo chính sách
    end
```

**Quan trọng:** local DB + outbox phải được ghi trong một transaction atomic thực sự; account scope của operation không thể chỉ là email. Một operation thuộc account A **không được** gửi với access token B chỉ vì người dùng đổi tài khoản.

### 18.2. Auth state và sync state khác nhau

| Tình huống | Auth/session state | Data/sync state |
|---|---|---|
| Phiếu đã commit offline | SignedIn hoặc offline-limited theo policy | PendingSync |
| Access token hết hạn nhưng refresh có thể thực hiện sau | TemporarilyUnavailable / Refreshing | Phiếu local vẫn PendingSync |
| Server ACK khi sync thành công | Session đã được kiểm tra | Synced |
| Server trả 403 cho thao tác | Session có thể vẫn hợp lệ | NeedsAttention/Forbidden |
| Server trả 409 | SignedIn | Conflict, cần xử lý |
| Logout | SignedOut | Data bị khóa/tách theo account policy; outbox không gửi với token mới |
| Đổi account | Session B active | A và B có data scopes riêng |

Không đổi trạng thái từ `PendingSync` thành `Synced` chỉ vì login refresh thành công; cần **ACK cho chính operation dữ liệu**.

### 18.3. Background execution khác native login flow

Trên Android, `WorkManager` có thể đọc outbox theo các điều kiện có sẵn; trên iOS, các cơ chế như `BGTaskScheduler`/background transfer có giới hạn. Không scheduler nào ở đây có quyền **mở trình duyệt đăng nhập tương tác tùy ý khi ứng dụng đang background**. Nếu refresh không thể thực hiện hoặc cần MFA mới, worker nên giữ outbox ở Pending/NeedsLogin và thông báo phù hợp khi người dùng quay lại.

**Không gắn một vòng refresh token vô hạn vào background worker.** Chọn retry policy hữu hạn, bảo vệ rotation, kiểm tra session/account generation và tôn trọng giới hạn pin/mạng của nền tảng.

### 18.4. Dữ liệu offline protected

Các rủi ro cần thiết kế:

- Người dùng đăng xuất nhưng màn Back còn hiển thị phiếu.
- Account B mở cache của A do cùng route `/forms/{id}`.
- Bản ghi cục bộ nằm trong backup mà policy bảo mật không cho phép.
- Token bị revoke nhưng app vẫn cho phép đọc dữ liệu nhạy cảm offline quá lâu.
- Một operation đồng bộ A được replay dưới phiên B.

Giải pháp có thể gồm **mã hóa dữ liệu nhạy cảm khi lưu**, namespace/tenant/account IDs, quyền truy cập UI sau logout, retention và remote/session revalidation policy. Nếu sản phẩm yêu cầu offline access, phải mô tả **quy tắc cho phép và giới hạn**; không tự giả định offline đồng nghĩa không cần xác thực.

## 19. Sai lầm bảo mật thường gặp trong tích hợp native

| Sai lầm | Vì sao nguy hiểm | Cách sửa |
|---|---|---|
| Native app hard-code client secret | Có thể trích xuất khỏi binary | Public client + PKCE, confidential backend khi thực sự cần |
| Dùng Implicit Flow cho tích hợp mới | Token xuất hiện trên redirect/front channel | Authorization Code + PKCE |
| Dùng embedded WebView làm trang login | App có thể quan sát credentials/cookie; mất chuẩn SSO | External browser/ASWebAuthenticationSession/Custom Tabs |
| Không có `state` | Callback giả/login CSRF | Random state, verify và single-use attempt |
| Dùng `code_challenge_method=plain` không cần thiết | Không tận dụng bảo vệ S256 | PKCE S256 |
| Dùng cùng verifier cho mọi attempt | Rủi ro tái sử dụng/truy đoán | CSPRNG verifier mới mỗi attempt |
| Không có `nonce` trong OIDC | Thiếu liên kết giữa ID token và login attempt | Nonce random, kiểm tra trong ID token theo flow |
| Đăng nhập ngay khi callback có code | Code chưa chứng minh xác thực thành công | Token exchange + ID token validation |
| Chỉ base64-decode JWT | Claims có thể bị giả mạo | Kiểm tra signature, issuer, aud, exp, nonce, key |
| Chấp nhận `iss` từ link ngoài | Có thể bị issuer mix-up | Trusted issuer registration và issuer validation |
| Dùng ID token để gọi API | Audience không phải resource server | Access token đúng audience/scope |
| Ghi refresh token vào plain prefs | Credential dễ bị lộ | Keychain/Keystore-backed protected storage |
| Gửi token tới host redirect mới | Credential leakage | Host allowlist, redirect/auth policy |
| Tự refresh 20 lần đồng thời | Refresh rotation làm token xung đột | Session owner + single-flight |
| Để refresh response cũ ghi lại token sau logout | Session/account cross-contamination | Session generation guard |
| Coi `403` là hết hạn token | Retry vô hạn/không xử lý quyền | AccessDenied và backend authorization |
| Dùng email làm khóa account duy nhất | Email có thể đổi/trùng/chưa verified | Identity theo `iss` + `sub` |
| Không tách outbox theo account | Gửi dữ liệu A bằng token B | Gắn account scope và kiểm tra trước sync |
| Dùng `Task.detached` để đảm bảo refresh nền | Task không bền vững khi process chết | Durable state, OS background APIs đúng |
| Log redirect URI có code | Code/PII vào telemetry | Redact, chỉ ghi event type/correlation ID |
| Tin rằng App Links đã verified chỉ vì manifest | Có thể bị dispatch sai/chọn browser | Tài liệu association + test bản ký thật |

## 20. Bảo mật nâng cao: threat modeling và defensive controls

### 20.1. Public client không giữ được bí mật lâu dài

Kẻ tấn công có thể kiểm tra binary, dùng device debugging, giả lập network trong môi trường kiểm soát hoặc hook các API trên thiết bị bị chiếm quyền. Vì vậy không nên đặt niềm tin vào client secret giấu trong mã nguồn hoặc chứng minh quyền chỉ dựa vào trạng thái UI.

Những biện pháp bổ sung tùy threat model:

- Device attestation/app integrity cho tín hiệu chống giả mạo, **không thay auth/token validation**.
- Token binding/DPoP khi IdP và resource server hỗ trợ, để giảm giá trị token bị sao chép.
- Step-up authentication cho thao tác nhạy cảm, theo policy của IdP.
- Short-lived access token và refresh rotation, giới hạn scopes.
- Session revocation, audit log và cảnh báo hành vi bất thường ở backend.
- An toàn dữ liệu cục bộ và hạn chế clipboard/screenshot nếu nghiệp vụ yêu cầu.

**DPoP (Demonstration of Proof-of-Possession)** dùng key và proof gắn với request theo giao thức đã định nghĩa, không phải một header hash tự viết. Native app cần quản lý private key, nonce/replay policy và khả năng tích hợp provider/resource server; không thêm phức tạp khi hạ tầng không hỗ trợ.

### 20.2. Redirect code interception và mix-up

Hai loại rủi ro khác nhau:

- **Code interception:** app khác nhận được authorization code. PKCE S256 giúp ngăn app không có verifier dùng code.
- **Authorization server mix-up:** client dùng response/token từ IdP này với assumption IdP khác, đặc biệt khi hỗ trợ nhiều nhà cung cấp. Cần ràng buộc attempt–issuer/authorization endpoint/token endpoint, kiểm tra `iss` authorization response khi được hỗ trợ theo extension tương ứng, và kiểm tra ID token issuer sau token exchange.

Một redirect URI được OS liên kết với app **không tự chứng minh** response đến từ đúng IdP. Đừng chỉ dựa vào OS dispatch.

### 20.3. Khi nào dùng BFF?

Một **Backend for Frontend** có thể phù hợp nếu tổ chức muốn giữ OAuth refresh tokens ở server, thống nhất policy hoặc giảm lượng credential nằm trên thiết bị. Tuy nhiên nó tạo **một kiến trúc phiên khác**, cần:

- Cookie/session token cho native client được bảo vệ hợp lý.
- CSRF protection cho các request dùng cookie nếu cần.
- Device binding/expiration và revoke server-side.
- Điều kiện offline và tác vụ background riêng.
- Quyền truy cập API và authorization không phụ thuộc việc giấu client secret.

Không gọi việc thêm BFF là “tự động an toàn hơn” nếu session cookie từ BFF bị lộ, backend không kiểm tra resource authorization hoặc toàn bộ request bị log.

### 20.4. Dùng tài liệu chuẩn đúng mục đích

Khi xây production, cần đối chiếu tài liệu hiện hành của IdP, thư viện, Android/iOS SDK và các chuẩn liên quan:

- **OAuth 2.0 Authorization Framework**: RFC 6749.
- **PKCE**: RFC 7636.
- **OAuth 2.0 for Native Apps**: RFC 8252.
- **OAuth 2.0 Security Best Current Practice**: RFC 9700.
- **OpenID Connect Core 1.0** và **OIDC Discovery**.
- **OAuth 2.0 Authorization Server Issuer Identification**: RFC 9207.
- **OAuth Token Revocation**: RFC 7009.
- **Demonstrating Proof-of-Possession (DPoP)**: RFC 9449.

Danh sách này là **định hướng đối chiếu tiêu chuẩn**, không chứng minh một provider nhất định đã hỗ trợ tất cả extension. Các thông số thực tế như redirect URI, scopes, PKCE policy, key rotation, end-session và refresh token rotation phải được xác nhận trong tài liệu IdP và hệ thống đang triển khai.

## 21. Kiểm thử OIDC và session không chỉ là bấm “Đăng nhập thành công”

Một login UI chạy tốt với tài khoản thử chưa chứng minh bảo mật callback, token validation, lifecycle hay phân quyền. Cần kết hợp **unit tests cho logic thuần**, **integration tests với fake IdP/backend**, và **device tests** vì browser/redirect association phụ thuộc iOS/Android thực.

### 21.1. Ma trận kiểm thử từ authorization đến logout

| Mã | Tình huống | Kết quả cần chứng minh |
|---|---|---|
| AUTH-01 | Nhấn đăng nhập lần đầu | Tạo verifier/state/nonce mới, mở external browser |
| AUTH-02 | Tạo PKCE verifier 32 random bytes | Base64url 43 ký tự, không có padding, S256 challenge đúng |
| AUTH-03 | Authorization URL có scope | Có `openid`, `response_type=code`, `client_id` đúng |
| AUTH-04 | Auth request không có `client_secret` trong URI | Public client không lộ secret |
| AUTH-05 | Callback với state đúng và code hợp lệ | Cho phép **một** token exchange |
| AUTH-06 | Callback state sai | Từ chối, không gọi token endpoint |
| AUTH-07 | Callback thiếu state | Từ chối, không sử dụng code |
| AUTH-08 | Callback có hai tham số `code` | Từ chối thay vì chọn một ngẫu nhiên |
| AUTH-09 | Callback từ scheme/host/path khác | Từ chối, không tạo session |
| AUTH-10 | Callback user hủy hoặc `access_denied` | SignedOut/cancel state rõ, không lỗi mạng giả |
| AUTH-11 | Callback đến hai lần | Code không bị đổi hai lần |
| AUTH-12 | Callback cũ đến sau login attempt mới | Chỉ attempt hiện tại được áp dụng |
| AUTH-13 | Token endpoint từ chối code dùng lại | Không tự coi là SignedIn |
| AUTH-14 | PKCE verifier không khớp | Token endpoint không cấp token |
| AUTH-15 | Token response thiếu ID token khi OIDC yêu cầu | Không tạo authenticated session |
| AUTH-16 | ID token issuer sai | Từ chối dù `aud` đúng |
| AUTH-17 | ID token `aud` sai | Từ chối |
| AUTH-18 | ID token hết hạn hoặc chưa hợp lệ theo policy | Từ chối |
| AUTH-19 | ID token signature sai/alg không cho phép | Từ chối |
| AUTH-20 | ID token nonce khác request | Từ chối |
| AUTH-21 | Provider xoay signing key | Validator cập nhật JWKS theo policy |
| AUTH-22 | Access token đúng nhưng API trả 403 | Hiển thị AccessDenied, không tự refresh vô hạn |
| AUTH-23 | Access token hết hạn, refresh thành công | Session được cập nhật theo generation đúng |
| AUTH-24 | Hai API calls gặp 401 cùng lúc | **Một** refresh request; cả hai nhận phiên mới hợp lệ |
| AUTH-25 | Refresh token rotation | Token mới được lưu, token cũ không ghi đè |
| AUTH-26 | Refresh tạm thời lỗi mạng | Không xóa dữ liệu đã commit nếu policy cho phép offline |
| AUTH-27 | Refresh trả `invalid_grant` dứt khoát | Session chuyển NeedsReauthentication |
| AUTH-28 | Logout trong lúc refresh chờ | Kết quả muộn không khôi phục token cũ |
| AUTH-29 | App đổi account A → B | Cache/outbox/token của A không mở/gửi bằng B |
| AUTH-30 | Browser SSO còn sau local logout | UI mô tả đúng, không tưởng logout IdP đã xong |
| AUTH-31 | Android custom scheme bị app khác đăng ký | PKCE/state vẫn ngăn đổi code trái phép |
| AUTH-32 | Android App Link chưa verified | Flow phát hiện callback không tới và xử lý hợp lý |
| AUTH-33 | iOS custom URL scheme khai báo sai | ASWebAuthenticationSession có lỗi/fallback đúng |
| AUTH-34 | iOS Universal Link association lỗi | Không coi manifest/entitlement là đủ |
| AUTH-35 | Deep link phiếu X khi chưa login | Giữ target tối thiểu, login xong **revalidate quyền** |
| AUTH-36 | Deep link X thuộc tài khoản A, user login B | Không mở dữ liệu A |
| AUTH-37 | Cold start khi có auth callback nhưng attempt mất | Không bỏ qua state check; yêu cầu thử lại nếu cần |
| AUTH-38 | Android Activity recreation giữa browser/callback | Không tự tạo verifier mới cho callback cũ |
| AUTH-39 | Hai iPad scenes có navigation riêng | Callback/session có owner rõ, không làm cả hai mở nhầm phiếu |
| AUTH-40 | Lưu phiếu offline sau login | Commit form + outbox, hiện PendingSync |
| AUTH-41 | Access token hết hạn khi sync nền | Worker giữ outbox khi không refresh được |
| AUTH-42 | Server ACK bị mất sau POST | Retry **cùng operation ID**, không tạo phiếu trùng |
| AUTH-43 | Force-stop/force-quit sau local commit | DB vẫn có phiếu; không hứa background refresh hoàn tất |
| AUTH-44 | Credential storage bị restore sang thiết bị thiếu key | Session recovery an toàn, không crash |
| AUTH-45 | Release staging/production | Đúng client ID, issuer, redirect URI, ký app, domain association |
| AUTH-46 | Accessibility và login cancellation | Button/alerts đúng label, không khóa focus sau khi browser đóng |

### 21.2. Unit test vector PKCE S256

RFC 7636 cung cấp một test vector PKCE có verifier và challenge tương ứng:

```text
verifier:
dBjftJeZ4CVP-mB92K27uhbUJU1p1r_wW1gFWFOEjXk

S256 challenge:
E9Melhoa2OwvFrEMTJguCHaoeK1t8URWbuGJSstw-cM
```

Một test Swift:

```swift
import XCTest

final class PKCETests: XCTestCase {
    func testS256AgainstKnownVector() {
        let verifier = "dBjftJeZ4CVP-mB92K27uhbUJU1p1r_wW1gFWFOEjXk"
        let challenge = pkceS256Challenge(verifier: verifier)
        XCTAssertEqual(
            challenge,
            "E9Melhoa2OwvFrEMTJguCHaoeK1t8URWbuGJSstw-cM"
        )
    }

    func testVerifierHasExpectedEncoding() throws {
        let verifier = try secureRandomURLToken()
        XCTAssertEqual(verifier.count, 43)
        XCTAssertFalse(verifier.contains("="))
        XCTAssertTrue(
            verifier.allSatisfy {
                $0.isASCII && ($0.isLetter || $0.isNumber ||
                               $0 == "-" || $0 == "_")
            }
        )
    }
}
```

Đây là unit-test code trong XCTest target, dùng `pkceS256Challenge` và `secureRandomURLToken` ở mục 4. Test độ dài và alphabet **không thay việc đảm bảo CSPRNG**, nên implementation vẫn phải dùng API entropy của hệ điều hành. Đừng dùng một số ngẫu nhiên cố định cho verifier trong production chỉ để test dễ pass.

### 21.3. Unit test callback state và duplicate

```swift
import XCTest
import Foundation

final class OAuthRedirectTests: XCTestCase {
    let redirect = URL(
        string: "com.example.inventory:/oauth2redirect"
    )!

    func testValidCallbackReturnsCode() throws {
        let callback = URL(
            string: "com.example.inventory:/oauth2redirect?code=C1&state=S1"
        )!
        let code = try readAuthorizationCode(
            from: callback,
            registeredRedirect: redirect,
            expectedState: "S1"
        )
        XCTAssertEqual(code, "C1")
    }

    func testWrongStateRejected() {
        let callback = URL(
            string: "com.example.inventory:/oauth2redirect?code=C1&state=BAD"
        )!
        XCTAssertThrowsError(
            try readAuthorizationCode(
                from: callback,
                registeredRedirect: redirect,
                expectedState: "S1"
            )
        )
    }

    func testDuplicateCodeRejected() {
        let callback = URL(
            string: "com.example.inventory:/oauth2redirect?code=C1&code=C2&state=S1"
        )!
        XCTAssertThrowsError(
            try readAuthorizationCode(
                from: callback,
                registeredRedirect: redirect,
                expectedState: "S1"
            )
        )
    }
}
```

`state = "S1"` và code ngắn là **giá trị test**, không dùng làm token hay state thực. Parser unit test chỉ chứng minh **format và state equality**, chưa chứng minh single-use attempt hay IdP identity. Cần integration test với login coordinator/IdP fake xác minh **chỉ một token exchange** và không bỏ qua token validation.

### 21.4. Kotlin test vector cho PKCE

```kotlin
import org.junit.Assert.assertEquals
import org.junit.Test

class PKCEAndroidTests {
    @Test
    fun challengeMatchesKnownVector() {
        val verifier =
            "dBjftJeZ4CVP-mB92K27uhbUJU1p1r_wW1gFWFOEjXk"
        assertEquals(
            "E9Melhoa2OwvFrEMTJguCHaoeK1t8URWbuGJSstw-cM",
            s256Challenge(verifier)
        )
    }
}
```

Đoạn test dựa trên Android `Base64`, nên khi chạy **pure JVM test** có thể cần environment/adapter phù hợp hoặc viết phần base64url bằng Java API hỗ trợ bản JVM mục tiêu. Instrumentation test trên Android runtime có đầy đủ Android SDK APIs; logic SHA-256 vẫn nên được unit test độc lập khi có thể.

### 21.5. Integration test bằng fake authorization server

Một bộ test dùng server stub có thể điều khiển:

```text
GET /.well-known/openid-configuration
    -> issuer, authorization_endpoint, token_endpoint, jwks_uri

GET /authorize
    -> yêu cầu response_type/code_challenge/state/nonce
    -> redirect code + state hoặc error

POST /token
    -> kiểm tra grant_type/client_id/code/redirect_uri/verifier
    -> trả 200 tokens hoặc 400 invalid_grant

GET /jwks
    -> tập khóa signing được phép

GET /api/forms
    -> kiểm tra access token và tài nguyên đã phân quyền
```

Test nên xác nhận **không có client secret** trong request của public client, code dùng một lần, PKCE sai bị từ chối, ID token có chữ ký sai bị loại, refresh token rotation và logout race. Có thể dùng **URLProtocol stub** trên iOS hoặc **MockWebServer** trên Android cho phần network ở test target. **Không dùng production IdP làm nguồn test tự động không kiểm soát**, vì CAPTCHA/MFA/SSO policy và rate limiting có thể khiến CI không ổn định.

### 21.6. Device tests: hệ điều hành là một phần của giao thức

- **Android:** kiểm tra App Links verification thực, certificate fingerprint đúng với debug/release signing, behavior Chrome Custom Tabs hoặc browser được chọn, callback tới đúng Activity và không bị xử lý kép.
- **iOS:** kiểm tra `ASWebAuthenticationSession` trên phiên bản hỗ trợ, presentation anchor theo scene, custom scheme/Universal Link association và người dùng hủy browser.
- **Cả hai:** cold start, warm start, background/foreground, hai lần nhấn login nhanh, network offline trong token exchange, font lớn và screen reader.
- **Đa cửa sổ:** iPad two-scene hoặc Android multiwindow nếu sản phẩm hỗ trợ; không để cùng một callback đẩy hai scenes sang màn protected.
- **Bản phân phối thật:** staging/production **client ID, issuer, bundle ID/application ID, HTTPS association, redirect URI và signing key** phải khớp bản build.

Một simulator nhận được callback **không tự chứng minh** redirect association hoạt động trên thiết bị thật; một unit test PKCE pass **không chứng minh** token đã được validate an toàn.

## 22. Bài thực hành: tích hợp đăng nhập doanh nghiệp cho Kiểm Kê Nhanh

### Đề bài và dữ kiện giả định

Nhóm Mobile xây ứng dụng **Kiểm Kê Nhanh** chạy Android và iOS. Sản phẩm có các yêu cầu:

- Nhân viên đăng nhập qua **OpenID Provider của doanh nghiệp**.
- IdP công bố issuer `https://login.example.com` và discovery document phù hợp; trong bài giả định authorization endpoint `https://login.example.com/authorize`, token endpoint `https://login.example.com/oauth/token`.
- Native client ID giả định: `inventory-native-client`. **Không có client secret** được đóng gói trong app.
- Scope tối thiểu cho đăng nhập và đọc phiếu: `openid profile inventory.read`.
- Android ưu tiên redirect HTTPS được liên kết: `https://app.example.com/oauth2redirect`; cần Digital Asset Links đúng application ID/chứng chỉ ký.
- iOS có thể dùng redirect custom scheme minh họa `com.example.inventory:/oauth2redirect` với `ASWebAuthenticationSession`; nếu chọn claimed HTTPS redirect, phải thiết kế API/association phù hợp với phiên bản iOS.
- API phiếu minh họa: `https://api.example.com/v1/forms`, yêu cầu **access token đúng audience/scope**.
- Người dùng có thể mở phiếu từ link ngoài khi chưa đăng nhập; sau login phải kiểm tra quyền trước khi mở.
- Người dùng có thể tạo và lưu phiếu offline: local transaction ghi **form + outbox(operationID)**, sau đó mới báo `SavedLocally`; backend ACK mới báo `Synced`.
- Khi token hết hạn, app có thể làm mới phiên **nếu IdP cấp refresh token và policy cho phép**; nhiều requests có thể bị `401` cùng thời điểm.
- Hai môi trường staging/production có package/bundle ID, client registration, redirect domain và keys khác nhau; không được gửi token của một môi trường sang môi trường còn lại.

### Những tình huống cần giải quyết

| Mã | Tình huống | Câu hỏi cần trả lời |
|---|---|---|
| A | App nhận `access_token` nhưng chưa có ID token đã validate | Có được coi `SignedIn` theo OIDC không? |
| B | Callback có code nhưng `state` sai | Có gọi token endpoint không? |
| C | App khác nhận code qua private scheme | PKCE giảm rủi ro thế nào? |
| D | Token có `aud` đúng nhưng `iss` khác provider đã chọn | Có được chấp nhận không? |
| E | App có access token hết hạn và hai GET cùng trả `401` | Refresh bao nhiêu lần, cập nhật state ở đâu? |
| F | Refresh response của account A về sau khi user đã login B | Ghi token A vào đâu? |
| G | Access token hợp lệ nhưng API trả `403` khi đọc phiếu X | Có nên refresh và thử mãi không? |
| H | Android App Link không verified | Callback có chắc được mở trong app không? |
| I | iOS user đóng cửa sổ ASWebAuthenticationSession | Đây là lỗi mạng hay hủy login? |
| J | Phiếu A đã lưu offline, user đổi account B | Có gửi phiếu A bằng token B không? |
| K | Server đã commit POST phiếu, ACK bị mất | Retry dùng key nào? |
| L | Logout cục bộ xong mở lại browser login vẫn vào SSO | Có nghĩa local logout thất bại không? |

### Yêu cầu thực hiện

1. **Vẽ sequence diagram** thể hiện app, external browser, IdP/token endpoint, API và local DB.
2. Phân biệt **OAuth authorization**, **OIDC authentication** và **resource authorization**, chỉ rõ nơi dùng access/ID/refresh token.
3. Tạo một bộ `state`, `nonce`, PKCE verifier/challenge **mới cho mỗi attempt**, kiểm tra challenge S256 bằng test vector.
4. Dựng authorization URL an toàn bằng `URLComponents` hoặc `Uri.Builder`; không ghép query chứa ký tự tùy ý.
5. Thiết kế callback cho **Android Custom Tabs + App Links/AppAuth** và **iOS ASWebAuthenticationSession**, bao gồm trường hợp cold start/OS recreation.
6. Viết logic callback validation: đúng redirect URI, chỉ một `state`, code không trùng, attempt single-use và đúng issuer.
7. Viết cấu trúc token exchange `application/x-www-form-urlencoded`, **không có client_secret** trong native binary.
8. Lập checklist xác minh **ID token signature/issuer/audience/expiry/nonce**, và quy định API phải kiểm tra access token ở resource server.
9. Thiết kế session manager có refresh **single-flight và rotation**, không để completion cũ vượt session generation khi user logout/đổi account.
10. Chỉ ra nơi lưu token trên Android/iOS, chiến lược không ghi log, backup và logout.
11. Thiết kế flow **link phiếu X → login → auth gate → API read X → Content/Forbidden/NotFound**.
12. Thiết kế local transaction **form + outbox + account scope** và background sync chỉ khi có token đủ quyền.
13. Đề xuất **ba unit tests, ba integration tests và sáu UI/device tests**; có ít nhất các ca state sai, ID token issuer sai, refresh race, Android App Links, iOS browser cancellation, offline và mất ACK.

### Gợi ý tự đối chiếu

**A:** Không coi đã OIDC-authenticated khi thiếu/không validate được ID token theo flow. **B:** Từ chối và không gọi token endpoint. **C:** PKCE yêu cầu verifier không có ở app nhận code trái phép. **D:** Từ chối issuer sai. **E:** Một refresh owner, chia sẻ kết quả hợp lệ, token rotation và generation. **F:** Bỏ response A, không ghi vào session B. **G:** AccessDenied, không refresh vô tận. **H:** OS/browser có thể không chuyển link vào app. **I:** Cancellation là sự kiện user, không tự là lỗi mạng. **J:** Outbox A không dùng credential B. **K:** Dùng lại cùng operation ID, backend idempotent. **L:** Local app logout và browser SSO logout là hai phạm vi khác nhau.

Một kiến trúc đề xuất:

```text
App entry/scene owner
    -> UI Login / PendingRoute
    -> LoginCoordinator
         trusted issuer configuration
         state + nonce + PKCE attempt
         browser session + callback validator
         token exchange + ID token validator
    -> SessionManager
         Keychain/Keystore-backed credential storage
         account/issuer scope + refresh single-flight
         session generation + logout/revoke policy
    -> InventoryRepository
         API client with access token (not ID token)
         local database / cache / outbox(accountScope)
    -> Sync service
         conditions / background scheduling
         operationID idempotency
         resource server authorization
```

Test gợi ý:

- **Unit:** PKCE known vector, callback state/single-use, token/issuer/audience/nonce validation decision.
- **Integration:** fake IdP authorization-code exchange, concurrent refresh rotation, resource server `403` hoặc outbox ACK mất.
- **UI/device:** iOS external browser cancel/return, Android verified link/callback, cold start from notification, account switch, offline local save, process death và staging/release signature.

**Không** dùng token thật hoặc mật khẩu nhân viên làm dữ liệu học tập/test fixture. Dùng test IdP và accounts riêng, cấu hình có thời hạn, không commit secrets vào repository.

## 23. Checklist phát hành ứng dụng native có OAuth/OIDC

1. **Mục tiêu đúng:** cần đăng nhập OIDC hay chỉ được cấp quyền API OAuth? Không dùng access token như ID token.
2. **Public client rõ:** không cất client secret cố định trong binary.
3. **Luồng phù hợp:** Authorization Code + PKCE **S256**, không implicit/password grant cho tích hợp native mới.
4. **External user-agent:** iOS `ASWebAuthenticationSession`, Android browser/Custom Tabs hoặc SDK chuẩn.
5. **Cấu hình tin cậy:** issuer, authorization/token endpoints, client ID, redirect URI, scopes được allowlist.
6. **Một login attempt một bộ giá trị:** state/nonce/verifier tạo ngẫu nhiên, dùng một lần và có timeout.
7. **Callback được kiểm tra:** redirect exact, state đúng, issuer ràng buộc, xử lý error/cancel và duplicate.
8. **Token exchange đúng:** gửi code + verifier + redirect URI, không gửi client secret từ mobile.
9. **ID token thật sự được validate:** chữ ký, thuật toán, issuer, audience, expiry, nonce và claims liên quan.
10. **API nhận access token:** đúng audience/scope; backend vẫn kiểm tra quyền trên từng resource.
11. **Không rò credentials:** token không nằm trong URL, log, screenshot, plain storage hoặc analytics.
12. **Secure storage có policy:** Keychain/Keystore, backup, accessibility, account namespace và dữ liệu bị xóa theo logout.
13. **Refresh không đua:** single-flight, rotation, atomic persistence, session generation, retry hữu hạn.
14. **401 khác 403:** không lặp refresh vô hạn để vượt phân quyền.
15. **Logout rõ phạm vi:** local sign-out, revocation và IdP SSO/end-session được giải thích chính xác.
16. **Account switch an toàn:** callback/token/cache/outbox thuộc account A không chảy sang B.
17. **Deep link phải qua auth gate:** login xong vẫn kiểm tra quyền và sự tồn tại của bản ghi.
18. **Offline có ranh giới:** data đã commit tồn tại độc lập UI, nhưng quyền xem/sync vẫn theo policy.
19. **Background đúng giới hạn:** không biến `Task.detached`/worker thành browser login tương tác bất chấp OS.
20. **App association được thử:** Android assetlinks + signing fingerprint, iOS entitlement/AASA và callback API hợp lệ.
21. **Môi trường tách biệt:** staging/production client registrations, signing và token scopes không lẫn nhau.
22. **Bộ test có ca xấu:** state sai, code interception, token giả, issuer sai, refresh race, logout race, offline và process death.

**Điểm cần nhớ:** **OAuth 2.0 cấp quyền truy cập**, **OIDC xác thực danh tính**, còn **session của ứng dụng** quản lý cách sử dụng các kết quả đó trong vòng đời Android/iOS. Với native public client, dùng **Authorization Code + PKCE S256** qua browser hệ thống, giữ `state` và `nonce` riêng cho từng lần đăng nhập, kiểm tra token đầy đủ, lưu credential an toàn và phân quyền tại backend. Khi session refresh, deep link, logout và đồng bộ offline đều có owner/điều kiện rõ, ứng dụng mới tránh được login sai tài khoản, callback giả, rò token và mất hoặc gửi nhầm dữ liệu người dùng.



