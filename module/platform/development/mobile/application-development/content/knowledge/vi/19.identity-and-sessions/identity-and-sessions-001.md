# Thiết kế luồng đăng nhập, đăng xuất và trạng thái chưa xác thực

## 1. Tại sao một màn hình đăng nhập không đủ tạo nên hệ thống phiên?

Người dùng mở ứng dụng **Sổ tay công việc** trên Android hoặc iOS. Lúc này app phải trả lời nhiều câu hỏi trước khi hiển thị dữ liệu: thiết bị đã từng đăng nhập chưa, thông tin phiên còn dùng được không, đang không có mạng hay token đã hết hạn, người dùng có chuyển tài khoản không, có một deep link chờ mở ghi chú riêng tư không? Nếu chỉ đặt biến Boolean `isLoggedIn` trong màn hình, ứng dụng rất dễ **nháy dữ liệu của người dùng cũ**, mở màn hình sai khi process được tái tạo hoặc gửi request bằng token đã bị thu hồi.

Bài học thuộc chương **Danh tính và phiên**, trong module **MOBILE_APPLICATION_DEVELOPMENT**: thiết kế, kiểm thử và phát hành ứng dụng mobile Android/iOS với SDK gốc, quản lý vòng đời, quyền truy cập, dữ liệu ngoại tuyến và tác vụ nền; khi đánh giá giải pháp đa nền tảng, những invariant của session vẫn phải được giữ ở lớp dùng chung hoặc backend.

### Mục tiêu

Sau bài này, người học có thể:

1. Phân biệt **xác thực (authentication)**, **phân quyền (authorization)**, **thông tin danh tính**, **credential**, **access token**, **refresh token** và **phiên ứng dụng**.
2. Thiết kế state machine có trạng thái **đang kiểm tra, chưa xác thực, đang đăng nhập, đã xác thực, đang làm mới, hết phiên, bị khóa** và **không xác định do offline** khi cần.
3. Giải thích vì sao OAuth 2.0/OIDC native dùng Authorization Code + PKCE, external user-agent và callback được kiểm tra; phân biệt với passkey và local biometric unlock.
4. Phân vùng secure storage, cache dữ liệu, in-flight requests và background work theo tài khoản/phiên.
5. Xây SessionRepository/AuthCoordinator có **refresh single-flight**, chống race giữa refresh/logout/login và không hiển thị dữ liệu sai owner.
6. Tổ chức UI Android bằng Kotlin/Compose hoặc Views và iOS bằng SwiftUI/UIKit, không nhúng secrets hay HTTP refresh vào View.
7. Kiểm thử cold start, offline, 401/403, đổi tài khoản, deep link chờ, background và remote revocation.

### Một tình huống xuyên suốt

Ứng dụng có tài khoản `U-17` và `U-28`, lưu các ghi chú riêng tư theo workspace. Người dùng U-17 đã đăng nhập hôm qua, hôm nay mở link:

~~~text
https://notes.example.org/notes/N-101
~~~

Access token đã hết hạn, thiết bị có thể mất mạng, và có một background sync đang giữ những thay đổi chưa gửi. App cần xử lý **trạng thái phiên** trước khi tải N-101. Nếu người dùng chuyển sang U-28, nó không được hiển thị note cache hoặc callback còn chờ của U-17.

**Domain, mã tài khoản, ghi chú, URL và API trong bài là ví dụ đào tạo**, không phải một dịch vụ có thật. Các khóa, token và mã xác thực được mô tả theo cấu trúc, **không cung cấp credential thật**.

## 2. Thuật ngữ phải tách rõ

| Khái niệm | Câu hỏi trả lời | Ví dụ | Điều không thể suy ra |
|---|---|---|---|
| **Identity** | “Đây là chủ thể nào?” | Stable subject `sub=U-17` trong phạm vi issuer. | ID có quyền với mọi note. |
| **Authentication** | “Chủ thể có chứng minh quyền đăng nhập không?” | Passkey assertion hoặc một OIDC sign-in được xác minh. | Được phép xem N-101. |
| **Authorization** | “Chủ thể được làm hành động này trên tài nguyên này không?” | Backend kiểm tra membership workspace/ACL. | User đã biết mật khẩu hay có session ở device khác. |
| **Credential** | “Thông tin hoặc cơ chế nào được dùng để chứng minh danh tính?” | Mật khẩu, private key của passkey, session credential. | Nên đặt credential trong JSON hoặc URL. |
| **Access token** | “Client được trình bày quyền truy cập đến API nào?” | Bearer token có scope/audience/thời hạn. | Token là ID Token hoặc phiên không thể thu hồi. |
| **Refresh token** | “Có thể lấy access token mới theo chính sách?” | Token dài hạn hơn, có rotation hoặc sender constraint. | Phải phát hành refresh token cho mọi ứng dụng. |
| **ID token (OIDC)** | “Client nhận thông tin sự kiện xác thực từ issuer?” | JWT có `iss`, `sub`, `aud`, `exp` và các claim áp dụng. | Dùng ID token như access token gửi mọi resource API. |
| **Local session state** | “App hiện đang được phép hiển thị luồng nào?” | `Checking`, `Authenticated(U-17)`, `Unauthenticated`. | Một Boolean đủ phân biệt tất cả trường hợp. |
| **Server session** | “Máy chủ còn công nhận phiên/refresh family không?” | Session record/revocation state hoặc token policy. | Client xóa token đã làm mọi access token ngoài hệ thống vô hiệu ngay. |

Một *identity provider* (IdP) hoặc authorization server có thể chịu trách nhiệm đăng nhập/cấp token; **resource server/backend** vẫn xác thực token và phân quyền từng request. Một ứng dụng có thể dùng cookie-based session, OAuth 2.0/OIDC hoặc cơ chế backend khác. **Kiến trúc session state không phụ thuộc việc mọi API nhất thiết dùng JWT**.

### 2.1. OAuth 2.0 và OpenID Connect phục vụ hai mục đích liên quan

- **OAuth 2.0:** framework ủy quyền cho client truy cập tài nguyên được bảo vệ; nó không tự định nghĩa một giao thức xác thực danh tính người dùng đầy đủ.
- **OpenID Connect (OIDC):** một lớp danh tính dựa trên OAuth 2.0, với ID Token, issuer metadata, discovery, user info và các quy tắc validation.
- **Passkey (WebAuthn/FIDO2):** cơ chế xác thực dựa trên khóa công khai/challenge được server xác minh. Sau khi xác thực thành công, backend/IdP có thể tạo **phiên ứng dụng**, nhưng passkey bản thân nó không phải access token.
- **Sinh trắc học cục bộ** (Face ID/Touch ID/BiometricPrompt): có thể dùng để giải khóa secret đã lưu hoặc tái xác nhận người dùng tại thiết bị, **không thay thế backend authentication** khi API cần phiên.

Tài liệu nền: [RFC 6749](https://www.rfc-editor.org/rfc/rfc6749), [RFC 8252 — OAuth 2.0 for Native Apps](https://www.rfc-editor.org/rfc/rfc8252), [RFC 9700 — OAuth 2.0 Security BCP](https://www.rfc-editor.org/rfc/rfc9700) và [OpenID Connect Core](https://openid.net/specs/openid-connect-core-1_0.html).

## 3. Đừng bắt đầu bằng Boolean isLoggedIn

`isLoggedIn=true` có thể được set từ cache trước khi xác minh credential thật; `false` có thể do offline chứ không phải đăng xuất. Nếu dùng trực tiếp Boolean để quyết định route, người dùng dễ thấy màn hình login **chớp lên** khi app mới khởi động, hoặc có thể thấy màn hình ghi chú khi session đang được thu hồi.

### 3.1. Một state machine đủ ý nghĩa

~~~mermaid
stateDiagram-v2
    [*] --> CheckingStoredSession
    CheckingStoredSession --> Unauthenticated: Không có phiên / đã logout
    CheckingStoredSession --> Authenticated: Phiên được chấp nhận
    CheckingStoredSession --> Refreshing: Có credential cần refresh
    CheckingStoredSession --> OfflineUnverified: Không thể xác minh do offline
    Unauthenticated --> SigningIn: Người dùng chọn đăng nhập
    SigningIn --> Authenticated: Server xác minh + session commit
    SigningIn --> Unauthenticated: Hủy / lỗi xác định
    Authenticated --> Refreshing: Cần token mới
    Refreshing --> Authenticated: Refresh thành công
    Refreshing --> Unauthenticated: Invalid grant / session revoked
    Refreshing --> OfflineUnverified: Mất mạng / timeout
    Authenticated --> Locked: Chính sách khóa ứng dụng
    Locked --> Authenticated: Local unlock hợp lệ
    Authenticated --> SigningOut: Đăng xuất
    Locked --> SigningOut: Đăng xuất
    OfflineUnverified --> Refreshing: Có mạng trở lại
    OfflineUnverified --> SigningOut: Người dùng yêu cầu
    SigningOut --> Unauthenticated: Cleanup local / revoke attempt
~~~

Sơ đồ mô tả **trạng thái logic**, không yêu cầu mọi app phải có mọi state. Ví dụ app chỉ online không có offline data thì `OfflineUnverified` có thể là màn hình “Không kiểm tra được phiên” với nút Thử lại. Nếu app có local access theo chính sách, state đó có thể cho phép **đọc cache đã cấp quyền trước đây nhưng ở chế độ hạn chế**, không tự đánh dấu Authenticated cho backend.

### 3.2. Các trạng thái và hành vi UI

| State | Điều app biết chắc | Màn hình nên hiển thị | Điều không nên làm |
|---|---|---|---|
| **CheckingStoredSession** | Chưa kiểm tra xong credential/session. | Splash có ý nghĩa/khung trung tính và trạng thái. | Hiện thẳng ghi chú U-17 hoặc vội nháy Login. |
| **Unauthenticated** | Không có session được app chấp nhận. | Màn hình giới thiệu/Đăng nhập, phần public nếu có. | Gọi API riêng tư bằng token cũ hoặc đọc cache U-17. |
| **SigningIn** | Đang xử lý credential/callback. | Tiến trình, tùy chọn hủy, báo lỗi rõ. | Cho 2 callback login đua nhau cập nhật session. |
| **Authenticated(U-17)** | Có session đáp ứng policy hiện hành. | Home, danh sách thuộc U-17. | Coi mọi note của U-17 đều được backend cấp quyền vĩnh viễn. |
| **Refreshing** | Đang lấy credential mới. | Giữ nội dung được phép, hoặc trạng thái chờ phù hợp. | Tạo 20 refresh request khi 20 API cùng 401. |
| **OfflineUnverified** | Không liên lạc được để xác minh hiện trạng. | Tùy policy: cache offline có nhãn hoặc màn hình thử lại. | Tuyên bố token đã bị thu hồi chỉ vì mạng lỗi. |
| **Locked** | Session có thể tồn tại, UI local bị khóa. | Màn hình xác nhận thiết bị/khóa app. | Coi unlock biometrics là server auth mới. |
| **SigningOut** | App đang dừng luồng cũ và xóa dữ liệu phiên. | Chặn truy cập riêng tư, tiến trình ngắn. | Chờ API revoke vô hạn rồi mới khóa UI. |

**Nguyên tắc quan trọng:** `Unknown` không được tự động quy thành “đã đăng xuất”. Mất mạng, bị hệ điều hành đình chỉ, refresh bị timeout và token bị IdP từ chối vì không hợp lệ là **những kết quả khác nhau**.

## 4. App startup: tránh nháy login và lộ dữ liệu phiên cũ

Một app mới mở cần bootstrap session **trước khi render nội dung riêng tư**. Trình tự gợi ý:

1. Dựng composition root, SessionCoordinator và credential store (không mở network từ mỗi screen).
2. Tạm ở `CheckingStoredSession`; không coi một preference `logged_in=true` là credential.
3. Đọc thông tin phiên tối thiểu từ storage bảo vệ; xác định account/tenant và thời hạn credential theo contract.
4. Nếu không có credential hợp lệ: chuyển `Unauthenticated`.
5. Nếu có access token còn hạn theo policy, app có thể vào `Authenticated` và xác minh authorization từng API; **không suy ra server chưa revoke**.
6. Nếu cần refresh: thực hiện theo **single-flight**. Kết quả refresh quyết định Authenticated, Unauthenticated hoặc OfflineUnverified.
7. Khi session được xác định, mới resolve deep link chờ và khởi tạo repository/cache partition của tài khoản.

~~~mermaid
flowchart TD
    Start[Process / scene bắt đầu] --> Read[Đọc secure credential store]
    Read --> Has{Có credential?}
    Has -->|Không| Guest[Unauthenticated / Public]
    Has -->|Có| Session{Phiên đủ điều kiện?}
    Session -->|Có| User[Authenticated(account)]
    Session -->|Cần kiểm tra| Refresh[Single-flight refresh]
    Refresh -->|Thành công| User
    Refresh -->|Auth bị từ chối xác định| Guest
    Refresh -->|Mạng lỗi / timeout| Offline[OfflineUnverified]
    User --> Route[Resolve pending route theo account + quyền]
    Offline --> Policy[Chỉ cho phép local access theo policy]
~~~

### 4.1. Không chặn main thread chờ mạng

Khởi động phải là **async bootstrap**. Không gọi HTTP đồng bộ trên UI thread. Khi cần thời gian để lấy token, hiển thị trạng thái “Đang kiểm tra phiên” và cung cấp retry/fallback nếu quá lâu; đừng để splash spinner vô hạn.

Một user đã đăng nhập nhưng thiết bị offline có thể được phép đọc note cũ; còn một ứng dụng nhạy cảm (y tế/tài chính) có thể yêu cầu đăng nhập lại để truy cập dữ liệu đặc biệt. Đó là **quyết định sản phẩm và bảo mật có policy rõ**, không phải quy tắc SDK ngầm định.

### 4.2. Không lưu cả state machine dưới dạng một string trong preferences

`Checking`, `Refreshing` hoặc `SigningOut` là trạng thái runtime, thường không nên persist rồi khôi phục như một sự thật. Những thứ nên persist khi thật cần: **credential có thể dùng**, stable account identifier, scope/expiry metadata theo chính sách, pending user command tối thiểu và dữ liệu offline phân vùng. Khi app khởi động lại, **dựng lại runtime state bằng bootstrap**, không đơn giản đọc `"authenticated"` từ một flag không đáng tin.

## 5. Luồng đăng nhập phải có một owner và một kết quả được xác minh

Một thiết kế tách trách nhiệm:

~~~mermaid
flowchart LR
    LoginUI[Login screen / button] --> AUTH[AuthCoordinator]
    AUTH --> IDP[Identity provider / web auth / passkey]
    IDP --> AUTH
    AUTH --> TOKENS[Secure CredentialStore]
    AUTH --> SESSION[SessionRepository / StateFlow]
    SESSION --> NAV[Navigation owner]
    SESSION --> DATA[Repository theo account]
    DATA --> API[HTTP API client]
    API --> BACKEND[Backend auth + authorization]
~~~

| Lớp | Trách nhiệm | Không nên |
|---|---|---|
| Login UI | Thu thập ý định, accessibility, validation UI, hiển thị tiến trình/lỗi. | Tự lưu refresh token vào View state. |
| AuthCoordinator | Phối hợp login callback, PKCE/state, single-flight, logout, session generation. | Trực tiếp render `LoginActivity`/`NavigationStack`. |
| IdP/Auth adapter | Thực hiện OAuth/OIDC/passkey protocol với SDK/hệ thống. | Coi bất kỳ callback URL nào cũng là đã đăng nhập. |
| CredentialStore | Lưu secret an toàn và hỗ trợ đọc/xóa. | Lưu secrets trong plaintext logs hoặc JSON public. |
| SessionRepository | Expose session status/account, điều phối refresh và current credential. | Gắn trực tiếp biến Compose `remember` hoặc SwiftUI `@State`. |
| Feature Repository | Phân vùng cache/outbox theo tài khoản, dùng auth provider khi request. | Tái sử dụng data của account cũ sau logout. |
| Backend | Xác minh token/credential, authorization, session revoke. | Tin client chỉ vì UI đang hiện Home. |

Mục tiêu là **một nguồn dữ liệu phiên có thẩm quyền trong client process**, còn server vẫn là cơ quan cuối cùng quyết định token/quyền. Không nên có `isLoggedIn` riêng lẻ trong SplashActivity, ProfileView, worker và HTTP interceptor rồi cố đồng bộ bằng nhiều Boolean.

### 5.1. Tên hiển thị không phải identity

Hai tài khoản có thể cùng email hiển thị hoặc người dùng đổi email. Repository/cache nên dùng **stable subject identifier được backend/issuer xác nhận** kết hợp tenant/issuer khi cần, không lấy `email` làm partition key bất biến và không tin `userId` từ một deep link.

### 5.2. Phân biệt “đăng nhập ứng dụng” và “đã mở khóa UI”

Nếu user đã có session server nhưng app cần Face ID để mở note, đó thường là **Locked(AuthContext)**. Sau unlock cục bộ, không có nghĩa server đã phát access token mới hoặc cho quyền với note nhạy cảm. Đối với hành động như chuyển tiền hoặc xóa tài khoản, backend có thể yêu cầu **step-up authentication/recent authentication** tách biệt.

## 6. Đăng nhập bằng OAuth 2.0/OIDC trong ứng dụng native

Một native app được phân phối trong APK/IPA là **public client**: người dùng có thể giải nén hoặc phân tích mã. Vì thế, **client secret nhúng cố định vào app không phải bí mật**. Với OAuth/OIDC, hướng tiếp cận được khuyến nghị cho native app là **Authorization Code Flow + PKCE**, dùng **external user-agent** phù hợp nền tảng.

### 6.1. Không tự làm WebView để thu mật khẩu của IdP

Theo RFC 8252, app native nên dùng **external user-agent**, chẳng hạn hệ thống browser/authentication session, để thực hiện authorization request. Không dựng màn hình `WebView`/`WKWebView` tự kiểm soát rồi thu credential của IdP chỉ để “giữ người dùng trong app”. Cách này có thể làm hỏng SSO, passkeys, chính sách bảo mật và khiến app/SDK có khả năng đọc dữ liệu nhạy cảm được nhập.

Các lựa chọn nền tảng:

| Nền tảng | Luồng web authentication phù hợp | Lưu ý |
|---|---|---|
| Android | Browser + **Custom Tabs** qua thư viện OAuth/OIDC được duy trì như AppAuth khi phù hợp. | Cần redirect URI, state, PKCE, Activity callback handling. |
| iOS/iPadOS | **ASWebAuthenticationSession** của AuthenticationServices. | Session điều phối callback và browser context; cần giữ owner của session trong suốt flow. |
| Android/iOS với passkeys | **Credential Manager** / **AuthenticationServices**. | Chứng cứ passkey assertion phải gửi backend/RP để xác minh, không tự suy ra access token. |

**Một số SDK IdP** cung cấp luồng riêng phù hợp OS; ưu tiên SDK được nhà cung cấp và nền tảng duy trì thay vì tự viết toàn bộ OAuth redirect parser/token validation. Mọi tích hợp đều cần kiểm tra contract về client type, issuer, scope, redirect và logout.

### 6.2. Trình tự Authorization Code + PKCE

~~~mermaid
sequenceDiagram
    participant U as Người dùng
    participant App as Mobile AuthCoordinator
    participant Browser as External User-Agent
    participant IdP as Authorization Server
    participant API as Resource Server
    U->>App: Nhấn Đăng nhập
    App->>App: Tạo state + code_verifier + code_challenge(S256)
    App->>Browser: Mở authorization URL
    Browser->>IdP: GET /authorize (client_id, redirect_uri, state, challenge)
    IdP->>U: Xác thực/đồng ý theo policy
    IdP-->>Browser: Redirect ?code=...&state=...
    Browser-->>App: Callback URI
    App->>App: Verify state, redirect, current transaction
    App->>IdP: POST /token(code, code_verifier, redirect_uri)
    IdP-->>App: Token response
    App->>App: Validate protocol response / OIDC claims
    App->>App: Commit credential + Authenticated(account)
    App->>API: API call với access token hợp lệ
    API-->>App: Dữ liệu được phân quyền
~~~

Đường `authorize`/`token`, domain và tên tham số cụ thể phải lấy từ **metadata/hợp đồng IdP** chứ không tự đặt URL trong sản phẩm. Flow có thể bị hủy ở bất kỳ đoạn nào; app cần quay về màn hình đăng nhập với trạng thái dễ hiểu mà không để lại một phiên “đăng nhập nửa chừng”.

### 6.3. PKCE giải quyết nguy cơ authorization code bị chiếm

Native app tạo `code_verifier` ngẫu nhiên đủ entropy, chuyển thành `code_challenge` bằng `S256`:

\[
\text{code\_challenge}=\operatorname{BASE64URL\_NO\_PADDING}
\left(\operatorname{SHA256}(\text{ASCII}(\text{code\_verifier}))\right)
\]

Auth server lưu/kiểm tra challenge ở bước authorize và yêu cầu verifier tương ứng khi đổi code lấy token. **Chỉ người biết verifier gắn với lần đăng nhập ban đầu mới hoàn tất flow**, giúp hạn chế rủi ro code interception. PKCE **không** làm callback tự đáng tin hoặc thay thế mọi validation của issuer/redirect.

Đặc biệt:

- Dùng `code_challenge_method=S256` khi issuer hỗ trợ chuẩn hiện đại; không chọn `plain` nếu có thể dùng `S256`.
- Verifier và `state` phải **mới cho từng giao dịch**, lưu tạm an toàn theo lifetime, xóa sau khi hoàn tất/hủy.
- `state` giúp ràng buộc callback với request hiện tại và chống request giả/cross-flow; trong một số protocol, PKCE có thể cung cấp bảo vệ liên quan CSRF nhưng app vẫn phải tuân theo contract/SDK về `state` và transaction binding.
- Với OIDC, `nonce` và các claim khác được dùng theo flow và requirements; không nhầm `nonce` với một refresh token.
- Nếu hai login flow cùng mở, callback của flow cũ **không được** ghi đè session thuộc flow mới. Nên chỉ cho **một interactive login flow mỗi owner** trừ khi thiết kế hỗ trợ concurrency rõ.

RFC nền tảng: [PKCE — RFC 7636](https://www.rfc-editor.org/rfc/rfc7636), [OAuth for Native Apps — RFC 8252](https://www.rfc-editor.org/rfc/rfc8252), [OAuth 2.0 Security BCP — RFC 9700](https://www.rfc-editor.org/rfc/rfc9700).

### 6.4. Lựa chọn callback URI

Native OAuth có các nhóm redirect URI như **claimed HTTPS URI** (liên kết domain được OS xác minh), **private-use scheme** hoặc một số phương án đặc thù được chuẩn/IdP cho phép. Các lựa chọn có đặc tính bảo mật và tương thích khác nhau:

| Lựa chọn | Ví dụ | Vấn đề cần kiểm tra |
|---|---|---|
| Claimed HTTPS | `https://login.example.org/mobile/callback` | Android App Links/Apple Universal Links, association file, đúng host/path. |
| Private-use scheme | `org.example.fieldnotes:/oauth2redirect` | Có thể trùng scheme với app khác; PKCE và transaction state bắt buộc đúng. |
| Loopback redirect | `http://127.0.0.1:{port}/callback` | Chủ yếu phù hợp một số native desktop/runtime, không tự áp dụng cho mobile nếu SDK/IdP không hỗ trợ. |

**Một URL mở được ứng dụng chưa có nghĩa callback OAuth hợp lệ.** App phải kiểm tra scheme, host, path, request state, token endpoint, issuer và account binding. Không tùy tiện lấy `code` của một callback lạ rồi gọi token endpoint. App Links/Universal Links giúp xác minh liên kết domain, **không thay thế PKCE** hoặc backend authorization.

### 6.5. Validate ID token và access token theo đúng bên chịu trách nhiệm

Khi ứng dụng hoặc backend nhận **ID Token OIDC**, cần kiểm tra theo OIDC contract, gồm issuer (`iss`), audience (`aud`), expiry (`exp`), signature/thuật toán hợp lệ, nonce nếu flow yêu cầu, và các claim liên quan; không chỉ giải mã Base64 rồi tin `email`. Với access token, **resource server** phải xác minh access token theo định dạng/issuer policy tương ứng, kiểm tra scope/audience và authorization của tài nguyên. Access token có thể **opaque**, không phải JWT nên app không được bắt buộc parse JWT.

**Không dùng ID token để gọi resource API thay access token**, trừ khi một API cụ thể có hợp đồng khác được tài liệu hóa. Không lấy `sub` từ input người dùng để tạo account trong cache trước khi kết quả đăng nhập được server xác nhận.

## 7. Các cách đăng nhập khác: passkey, mật khẩu, federation, OTP

### 7.1. Passkey và xác minh bằng public key

Passkey sử dụng cặp khóa công khai/riêng; thiết bị/provider giữ private key, server lưu public key/credential metadata cho relying party. Khi login:

1. App hỏi backend/RP để nhận **challenge ngẫu nhiên có thời hạn** và yêu cầu xác thực.
2. OS credential provider hiển thị chọn account/passkey và xác nhận người dùng theo phương thức hỗ trợ.
3. Client nhận **assertion** (chữ ký, credential ID và các dữ liệu protocol) từ API.
4. Client gửi assertion cho backend; backend phải kiểm tra **challenge, RP ID, origin, chữ ký, credential, counter/flags** theo WebAuthn policy áp dụng.
5. Backend chấp nhận hoặc từ chối, rồi mới tạo session/token cho app.

Không lưu private key passkey trong app JSON và không tự “đăng nhập thành công” chỉ vì popup biometrics đóng. Passkey thường có lợi thế chống phishing nhờ ràng buộc relying party; vẫn cần **khôi phục tài khoản, thu hồi credential và session policy**.

Trên Android, **Credential Manager** là API Jetpack được Google khuyến nghị để tích hợp passkeys, mật khẩu hoặc các phương thức federation được hỗ trợ. Trên iOS, **AuthenticationServices** với `ASAuthorizationController` và provider phù hợp hỗ trợ passkeys; cần Associated Domains `webcredentials:...` theo yêu cầu RP. <https://developer.android.com/identity/credential-manager> và <https://developer.apple.com/documentation/authenticationservices/supporting-passkeys>.

### 7.2. Password-based login

Nếu app hỗ trợ mật khẩu:

- Dùng kết nối HTTPS, input phù hợp hỗ trợ password manager/AutoFill, không tự cản việc paste hoặc password manager.
- Không log mật khẩu, không lưu mật khẩu thô trong ViewModel sau khi login xong; hạn chế lifetime của dữ liệu nhạy cảm.
- Backend dùng password hashing thích hợp, rate limit, chống credential stuffing, MFA/step-up khi cần; **mobile UI không đủ làm lớp bảo vệ server**.
- Thông báo lỗi cân nhắc tránh tiết lộ tài khoản tồn tại hay không trong các flow nhạy cảm; cung cấp đường khôi phục tài khoản.
- Không tự coi `email + password` trong local database là một server session.

### 7.3. Federation và Sign in with Apple/Google

Một federation provider có thể trả **credential hoặc ID token**; backend cần **xác minh token đúng issuer/audience/signature/nonce theo SDK/protocol**, sau đó liên kết với tài khoản nội bộ có policy. Không gộp tài khoản chỉ vì hai provider trả cùng email chưa được xác minh, và không coi tên hiển thị/email là định danh duy nhất.

Sign in with Apple/Google còn có quy định UX, capability, entitlement và chính sách nền tảng có thể thay đổi. Trước release, kiểm tra tài liệu provider và store review hiện hành, thay vì sao chép flow đã lỗi thời.

### 7.4. OTP, MFA, step-up authentication

OTP qua email/SMS, TOTP hoặc authenticator có rủi ro và UX khác nhau. MFA có thể xảy ra **trong phiên login ban đầu** hoặc **khi user thực hiện hành động nhạy cảm**. Tạo state riêng như `RequiresSecondFactor`/`StepUpRequired` khi sản phẩm cần; không cố nhét hết vào `SigningIn` với một spinner vô hạn.

**Không đánh đồng OTP với session token**: code ngắn hạn chỉ là bằng chứng cho một bước kiểm tra, có TTL, hạn mức thử và binding với challenge/transaction. Bất kỳ điều kiện MFA thành công nào cũng phải được **backend xác minh**.

## 8. Secure storage: lưu loại dữ liệu nào, ở đâu?

| Dữ liệu | Thời gian tồn tại | Lưu trữ đề xuất | Cần tránh |
|---|---|---|---|
| **Access token** | Ngắn hạn theo issuer policy. | Ưu tiên memory theo session; nếu persist, bảo vệ phù hợp. | Log, URL/query, `SharedPreferences` plaintext, View state. |
| **Refresh token** | Dài hơn, subject to rotation/revocation. | Credential storage an toàn và chính sách backup/biometric hợp lý. | Nhúng cố định APK/IPA, analytics, copy vào deep link. |
| **OAuth `state`/PKCE verifier** | Chỉ trong interactive auth transaction. | Transient protected state có owner/TTL, xóa sau completion. | Dùng chung verifier cho mọi lần đăng nhập. |
| **Account ID/tenant metadata** | Trong phiên hoặc khi cần khôi phục UI. | Data store có phân vùng và integrity. | Coi string này là bằng chứng authorization. |
| **Session status runtime** | Khi app đang chạy. | SessionCoordinator (StateFlow/ObservableObject/actor). | Persist `"authenticated"` rồi tin mãi. |
| **Note cache riêng tư** | Theo offline policy. | Encrypted-at-rest khi threat model yêu cầu, partition theo user. | Hiển thị cho account kế tiếp sau logout. |
| **Push token/device registration** | Theo platform/đăng ký backend. | Bound với account/session và unregister/rotate theo flow. | Coi push token là credential hoặc gửi thông tin U1 cho U2. |

### 8.1. Android Keystore không phải nơi để nhét string tùy ý

Android **Keystore** giúp tạo/giữ **khóa mật mã** và dùng khóa mà không phơi private material theo khả năng thiết bị. Nếu cần persist credential, dùng cơ chế bảo vệ storage phù hợp dựa trên Keystore hoặc SDK/auth library được duy trì; không tự nghĩ `KeyStore.setEntry("refreshToken", rawString)` như một API lưu string an toàn. Chọn strategy dựa trên **API level, backup/restore, khóa thiết bị, accessibility và logout**.

Android DataStore hữu ích cho preferences/dữ liệu nhỏ không nhạy cảm, **không tự cung cấp mã hóa credential theo mọi threat model**. Các API encrypted-storage cụ thể có thể thay đổi theo phiên bản thư viện; kiểm tra tài liệu/bản phát hành hiện hành.

### 8.2. iOS Keychain và thiết lập khả năng truy cập

Trên iOS, **Keychain Services** lưu những bí mật nhỏ như refresh token. Chọn `kSecAttrAccessible`, access group, device backup/synchronization và LocalAuthentication policy theo yêu cầu: token có được sao lưu/chuyển thiết bị không, app có cần dùng token trong background không, có phải yêu cầu unlock mỗi lần không?

Chẳng hạn mức `kSecAttrAccessibleWhenUnlockedThisDeviceOnly` khiến item chỉ có thể truy cập khi thiết bị đang mở khóa và không di chuyển sang thiết bị khác qua backup/restore theo quy tắc của loại accessibility đó. Đây là **một lựa chọn theo yêu cầu**, không phải cấu hình đúng cho mọi app (background sync khi thiết bị khóa có thể cần thiết kế khác).

**Lưu ý:** Keychain data và UserDefaults/app container không có cùng vòng đời khi gỡ/cài lại trên mọi OS path. Đừng giả định uninstall đã xóa mọi credential trong mọi hoàn cảnh; kiểm thử bootstrap trên **fresh install/reinstall/restore** và policy xoá session phù hợp.

### 8.3. Biometric unlock khác lưu secret

Nếu có khóa ứng dụng bằng Face ID/Touch ID/BiometricPrompt, hãy để hệ điều hành xác minh người dùng và chỉ giải khóa khả năng truy cập credential/dữ liệu theo policy. BiometricPrompt/LocalAuthentication không tự đảm bảo token server còn hiệu lực. Không dùng kết quả local unlock như một backend permission grant.

## 9. Access token, refresh token và vòng đời phiên

### 9.1. Access token có thể hết hạn trước khi người dùng “thoát app”

Một phiên có thể trải qua:

~~~text
Login completed -> access token valid
  -> token nearing expiry
  -> refresh succeeds -> new access token
  -> user keeps working
  -> refresh fails definitively / session revoked
  -> Unauthenticated (or re-authentication required)
~~~

Access token ngắn hạn hạn chế một phần hậu quả khi bị lộ, nhưng **không thay thế** TLS, audience/scope validation, backend authorization hoặc quy trình thu hồi. Nếu dùng JWT, expired claim không phải bằng chứng tự động session server đã bị thu hồi trước hạn; backend phải có token/session revocation strategy hoặc chấp nhận một cửa sổ hiệu lực theo chính sách.

### 9.2. Refresh token rotation và sender constraint

Theo **RFC 9700** (OAuth 2.0 Security BCP, tháng 1/2025), refresh tokens của **public clients** nếu được phát hành cần được bảo vệ bằng **sender-constraining hoặc refresh token rotation** để phát hiện replay. Với rotation, refresh thành công có thể trả **refresh token mới** và làm token cũ không còn hợp lệ; client phải thay thế credential **an toàn theo phiên**.

Nếu hai request đồng thời cùng dùng refresh token cũ, tùy server policy, token reuse có thể kích hoạt **phát hiện replay và revoke cả token family**. Vì vậy **single-flight refresh** không chỉ là tối ưu hiệu năng mà còn tránh race nghiêm trọng.

### 9.3. Refresh token không phải “đăng nhập vĩnh viễn”

Refresh token có thể hết hạn, bị revoke, bị thay đổi do reset mật khẩu, logout thiết bị khác, thay chính sách bảo mật hoặc đổi tài khoản. Client phải chấp nhận kết quả như `invalid_grant`/revoked session và trở về một trạng thái không xác thực rõ, không lặp vô hạn login refresh.

### 9.4. Hạn dùng và chênh lệch đồng hồ

Client có thể dùng `expires_in`/expiry metadata để proactive refresh trước thời hạn với một khoảng **safety margin có giới hạn** theo chính sách. Nhưng đồng hồ của thiết bị có thể lệch; backend/IdP mới có tiếng nói cuối cùng về token validity. Đừng xác định người dùng đã logout chỉ vì client clock nhảy phút hoặc mất mạng; xử lý response server và khả năng refresh.

### 9.5. Không dùng refresh token gọi resource API

Refresh token dùng với **token endpoint theo contract**, không đưa như Authorization bearer cho GET ghi chú. Access token dùng cho đúng **resource server/audience**; ID token không mặc nhiên thay access token. Nếu app gọi nhiều API, cần bảo đảm credential được scope theo host/audience để tránh gửi token của service A sang service B.

## 10. Refresh single-flight và thay phiên không trộn dữ liệu

Khi màn hình danh sách, widget và background worker cùng gọi API lúc token hết hạn, nhiều lời gọi có thể đồng thời nhận 401. Nếu mỗi HTTP interceptor tự refresh và lưu token không đồng bộ, kết quả có thể:

- Tạo nhiều refresh call với cùng refresh token cũ.
- Bị server xác định refresh replay và revoke token family.
- Request A ghi token mới, request B đến muộn ghi lại token cũ.
- Logout đã xảy ra nhưng refresh callback cũ lại khôi phục `Authenticated(U-17)`.
- Một request dùng token của U-17 ngay sau khi user chuyển sang U-28.

### 10.1. Luồng hợp lệ

~~~mermaid
sequenceDiagram
    participant A as Request A
    participant B as Request B
    participant SC as SessionCoordinator
    participant IdP as Token Endpoint
    A->>SC: validAccessToken()
    B->>SC: validAccessToken()
    SC->>SC: acquire refresh lock / join in-flight task
    SC->>IdP: refresh(R-1) đúng 1 lần
    IdP-->>SC: A-2, R-2
    SC->>SC: atomically replace credential if session generation matches
    SC-->>A: A-2
    SC-->>B: A-2
    A->>A: Gửi API bằng A-2
    B->>B: Gửi API bằng A-2
~~~

### 10.2. Invariant cần đảm bảo

1. **Một refresh đang xử lý cho một session family** trong cùng coordinator/process.
2. Refresh chỉ chạy khi credential hiện tại **vẫn là credential cần refresh**; sau khi lấy lock phải kiểm tra lại token có thể đã được request khác cập nhật.
3. Kết quả refresh chỉ được commit nếu **session generation/account identity** chưa thay đổi.
4. Khi logout, tăng generation, xóa credential và không cho callback refresh cũ “đăng nhập lại”.
5. Khi refresh bị network timeout, giữ trạng thái **không xác định/không truy cập online tạm thời** theo policy; khi invalid_grant xác định, chuyển về reauthentication.
6. **401 từ request đã gửi bằng token cũ** có thể đến sau khi refresh thành công; kiểm tra credential hiện tại trước khi refresh lần nữa.
7. Retry request sau refresh chỉ khi **hợp đồng API cho phép**, đặc biệt với POST có side effect cần idempotency.

### 10.3. Single-flight trong một process không đủ cho mọi tình huống

Một coroutine `Mutex` hoặc Swift `actor` bảo vệ vùng state trong process/actor. Nếu ứng dụng có **nhiều process**, extension, background job riêng hoặc nhiều thiết bị, phải phân phối trách nhiệm và dùng backend refresh-token rotation policy/credential store phù hợp. Trên thiết bị đơn một app process, một SessionCoordinator dùng chung thường là thiết kế hiệu quả; không dùng singleton global thiếu account scope.

## 11. Android/Kotlin: mô hình trạng thái phiên có kiểu rõ ràng

Trong Android, một `SessionRepository` có thể công bố `StateFlow<SessionState>` được quan sát bởi root UI, ViewModel của các màn hình và một số use case. **Access/refresh token không cần nằm trong StateFlow**: UI chỉ cần biết tình trạng và tài khoản được phép hiển thị.

### 11.1. Domain model và contract

~~~kotlin
import kotlinx.coroutines.flow.StateFlow

data class AccountSummary(
    val subjectId: String,
    val displayName: String
)

sealed interface SessionState {
    data object Checking : SessionState
    data object Unauthenticated : SessionState
    data object SigningIn : SessionState
    data class Authenticated(
        val account: AccountSummary
    ) : SessionState
    data class Refreshing(
        val account: AccountSummary
    ) : SessionState
    data class OfflineUnverified(
        val account: AccountSummary?
    ) : SessionState
    data class Locked(
        val account: AccountSummary
    ) : SessionState
    data object SigningOut : SessionState
}

interface SessionRepository {
    val state: StateFlow<SessionState>
    suspend fun bootstrap()
    suspend fun beginLogin()
    suspend fun signOut()
    suspend fun validAccessToken(): String
}
~~~

`validAccessToken()` chỉ được gọi ở **HTTP auth/data layer**, không từ Composable. Khi không đủ quyền truy cập online, nó phải trả lỗi typed, yêu cầu refresh theo policy hoặc đưa session vào state thích hợp. Không trả chuỗi token placeholder `""` rồi để client tiếp tục gửi request.

### 11.2. Credential storage tách khỏi session model

~~~kotlin
import java.time.Instant

data class StoredCredentials(
    val account: AccountSummary,
    val accessToken: String,
    val refreshToken: String?,
    val expiresAt: Instant,
    val sessionId: String
)

interface CredentialStore {
    suspend fun read(): StoredCredentials?
    suspend fun replace(
        expectedSessionId: String,
        credentials: StoredCredentials
    ): Boolean
    suspend fun write(credentials: StoredCredentials)
    suspend fun clear()
}

interface TokenEndpoint {
    suspend fun refresh(
        refreshToken: String
    ): StoredCredentials
    suspend fun revoke(
        refreshToken: String
    )
}
~~~

**Lưu ý về `TokenEndpoint.refresh`:** mẫu đơn giản trả nguyên `StoredCredentials`, nhưng implementation thực phải bảo đảm **account, issuer, session family, scope và audience** của response nhất quán với session cũ. Backend không được nhận lại account ID từ client rồi “tin” nó. `replace(expectedSessionId, ...)` là một ví dụ **compare-and-swap contract** cho secure storage; Android SDK không tự cung cấp method này như một hàm có sẵn — app phải tự thực hiện logic an toàn hoặc dùng API/DB coordination thích hợp.

Trong production, **không đưa token vào SavedStateHandle, Bundle, navigation arguments hoặc String resources**. CredentialStore bảo vệ secret, còn StateFlow không chứa secret để tránh UI logging/snapshot.

## 12. Android: bootstrap, refresh và logout ở một coordinator

### 12.1. Invariant trước code

- Tất cả session transition của một app process được **serialize** qua một coordinator hoặc command processor.
- Credential của U-17 không bao giờ được coi là credential của U-28, kể cả callback đến muộn.
- Không cho refresh token cũ ghi đè token mới khi hai request đua nhau.
- Logout **khóa màn hình riêng tư ngay**; server revocation có thể thực hiện bất đồng bộ có kiểm soát.
- Mất mạng không tự xóa credential nếu app còn cho phép local read; **invalid_grant xác định** mới dẫn đến mất phiên theo contract.
- Không có refresh token thì phải thực hiện reauthentication khi access token không còn dùng được.

### 12.2. Ví dụ Kotlin: serialize refresh bằng Mutex

~~~kotlin
import java.time.Clock
import java.time.Duration
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock

class ReauthenticationRequired : Exception()
class SessionConnectivityError : Exception()
class RefreshRejected : Exception()

class DefaultSessionRepository(
    private val store: CredentialStore,
    private val endpoint: TokenEndpoint,
    private val clock: Clock = Clock.systemUTC()
) {
    private val refreshMutex = Mutex()
    private val _state = MutableStateFlow<SessionState>(
        SessionState.Checking
    )
    val state = _state.asStateFlow()

    // Chỉ minh họa đường đọc credentials; tác vụ sign-in/logout
    // phải được serialize và kiểm tra session generation tương ứng.
    suspend fun bootstrap() {
        val current = store.read()
        _state.value = if (current == null) {
            SessionState.Unauthenticated
        } else {
            SessionState.Authenticated(current.account)
        }
    }

    suspend fun validAccessToken(): String =
        refreshMutex.withLock {
            val current = store.read()
                ?: throw ReauthenticationRequired()

            val safetyMargin = Duration.ofMinutes(1)
            if (current.expiresAt.isAfter(
                    clock.instant().plus(safetyMargin)
                )
            ) {
                return@withLock current.accessToken
            }

            val refresh = current.refreshToken
                ?: throw ReauthenticationRequired()

            _state.value = SessionState.Refreshing(current.account)
            try {
                val updated = endpoint.refresh(refresh)
                if (updated.account.subjectId !=
                    current.account.subjectId) {
                    throw ReauthenticationRequired()
                }

                val committed = store.replace(
                    expectedSessionId = current.sessionId,
                    credentials = updated
                )
                if (!committed) {
                    throw ReauthenticationRequired()
                }
                _state.value = SessionState.Authenticated(
                    updated.account
                )
                updated.accessToken
            } catch (cancel: CancellationException) {
                throw cancel
            } catch (rejected: RefreshRejected) {
                _state.value = SessionState.Unauthenticated
                throw ReauthenticationRequired()
            } catch (network: SessionConnectivityError) {
                _state.value = SessionState.OfflineUnverified(
                    current.account
                )
                throw network
            }
        }
}
~~~

**Đây là skeleton giảng dạy, không phải SessionRepository production đầy đủ.** Đặc biệt:

1. `refreshMutex` chỉ serialize những lệnh đi qua `validAccessToken()`. **Mọi login/logout/bootstrap và credential mutation cần cùng cơ chế điều phối**, hoặc epoch/generation gate, nếu không vẫn có race. `bootstrap()` ở đây được đơn giản hóa và không tự refresh token lúc startup.
2. Network call được thực hiện **trong mutex** để giải thích single-flight; nếu logout cần phản hồi ngay, không nên chờ mutex khóa bởi request refresh kéo dài. Production cần invalidate session generation/lock private UI **trước**, cancel refresh task và dùng compare-and-swap trước khi commit.
3. `store.replace` phải có **atomicity hoặc điều phối đủ mạnh**. Chỉ “đọc, so, rồi ghi” không đồng bộ sẽ có race nếu store chia sẻ với nhiều process/extension.
4. `RefreshRejected` cần được phân biệt với timeout, 5xx và lỗi parsing. Khi chắc refresh token bị từ chối hoặc revoked, phải **xóa credential không còn dùng được** theo chính sách; mẫu trên chỉ đặt state để tập trung minh họa luồng.
5. Nếu session bị logout trong khi refresh đang chạy, không được để `_state.value = Authenticated` đưa user quay lại app; cần kiểm tra generation/account ngay tại commit. Code này **chưa triển khai trọn vẹn logout race**, sẽ được phân tích ở mục 17.
6. `clock.instant()` trên thiết bị chỉ để quyết định **khi nào thử refresh**; server mới quyết định token có hợp lệ hay không.

### 12.3. Vì sao single-flight phải nằm ở auth/data layer?

Nếu mọi ViewModel đều gọi `refreshToken()` khi thấy 401, một list có 20 ảnh/tài liệu có thể kích hoạt 20 refresh calls đồng thời. Với refresh token rotation, call đầu dùng R-1 trả R-2, call thứ hai vẫn dùng R-1 có thể bị xem là replay; hậu quả nặng hơn chuyện tốn mạng.

AuthCoordinator nên trả **cùng một token mới** cho các request đang chờ trong cùng session. Sau đó mỗi caller **đánh giá lại việc retry** theo HTTP method/idempotency. Không tự lặp POST tạo ghi chú bằng một operation ID mới.

## 13. Android UI: phân luồng theo trạng thái phiên

### 13.1. Compose root nghe StateFlow

~~~kotlin
@Composable
fun SessionRoot(
    session: SessionRepository,
    onOpenHome: @Composable (String) -> Unit,
    onOpenLogin: @Composable () -> Unit,
    onOpenLocked: @Composable () -> Unit
) {
    val state by session.state.collectAsStateWithLifecycle()

    when (val current = state) {
        SessionState.Checking,
        SessionState.SigningIn,
        SessionState.SigningOut -> {
            CircularProgressIndicator()
        }
        SessionState.Unauthenticated -> {
            onOpenLogin()
        }
        is SessionState.Authenticated -> {
            onOpenHome(current.account.subjectId)
        }
        is SessionState.Refreshing -> {
            // Theo policy có thể hiện nội dung cũ; ví dụ giữ
            // một UI trung tính để tránh lộ dữ liệu ngoài dự kiến.
            CircularProgressIndicator()
        }
        is SessionState.Locked -> {
            onOpenLocked()
        }
        is SessionState.OfflineUnverified -> {
            // Thực tế hiển thị màn hình hạn chế hoặc dữ liệu cache
            // đã được kiểm tra owner, kèm nút Thử kết nối lại.
            Text("Không xác minh được phiên khi ngoại tuyến")
        }
    }
}
~~~

Ví dụ này chỉ minh họa **render gating**, chưa phải một app Navigation Compose đầy đủ. Một sản phẩm nên có navigation graph/pending destination coordinator riêng để giữ back stack phù hợp; không nên recreate toàn bộ navigation host mỗi lần `Refreshing` xuất hiện, làm mất screen state.

**Không để Composable gọi `session.beginLogin()` ngay trong nhánh Unauthenticated**. Điều đó gây side effect mỗi lần render. Login phải xuất phát từ event bấm nút hoặc một command được điều phối rõ.

### 13.2. Màn hình đăng nhập chỉ gọi controller

~~~kotlin
@Composable
fun LoginScreen(
    inProgress: Boolean,
    onSignIn: () -> Unit
) {
    Column(verticalArrangement = Arrangement.spacedBy(12.dp)) {
        Text("Đăng nhập để đồng bộ ghi chú")
        Button(
            onClick = onSignIn,
            enabled = !inProgress,
            modifier = Modifier.sizeIn(minHeight = 48.dp)
        ) {
            Text(if (inProgress) "Đang đăng nhập" else "Đăng nhập")
        }
    }
}
~~~

`onSignIn` do ViewModel/coordinator cấp, không gọi `Retrofit.create(...)` trong Composable. Khi người dùng bấm, coordinator mở Credential Manager hoặc browser auth flow thích hợp. Trình đọc màn hình cần biết nút disabled/đang xử lý, và **không chỉ dùng spinner/đổi màu** để diễn tả tiến trình.

### 13.3. Android Views/Fragment

Với `Fragment`, collect `SessionRepository.state` bằng `viewLifecycleOwner.repeatOnLifecycle(STARTED)` và truyền trạng thái đến navigation owner hoặc UI; không giữ reference Fragment trong auth singleton. `Activity`/`NavController` nên quyết định chuyển Home/Login dựa trên state hiện tại, không dựa vào một callback mạng cũ.

Khi app đang ở background, view không cần giữ collector hoạt động liên tục để biết session đã thay đổi. StateFlow có giá trị mới nhất khi collector tiếp tục, còn công việc refresh/credential cần owner ở data layer hoặc workflow coordinator — không phải view bị hủy.

## 14. Android Credential Manager và OAuth callback

### 14.1. Credential Manager trả credential; backend xác nhận session

Credential Manager hỗ trợ các luồng lấy password/passkey/credential của provider theo API và phiên bản phù hợp. Một skeleton minh họa:

~~~kotlin
// Pseudocode có chủ đích, không phải đoạn có thể build độc lập:
val option = GetPublicKeyCredentialOption(
    requestJson = challengeJsonFromBackend
)
val request = GetCredentialRequest(
    credentialOptions = listOf(option)
)

val response = credentialManager.getCredential(
    context = activity,
    request = request
)

val credential = response.credential
// Chuyển đúng loại credential thành assertion JSON,
// gửi backend để verify challenge/RP/origin/signature.
// Chỉ khi backend xác nhận, commit app session.
~~~

Ví dụ lược bỏ dependency Jetpack Credential Manager, import và nhánh xử lý lỗi. API có thể thay đổi theo thư viện/Google Play services. `challengeJsonFromBackend` phải là một request WebAuthn có thời hạn do server tạo, không phải JSON tự bịa trong UI. **Không coi việc nhận một đối tượng credential ở client là bằng chứng user được backend cấp quyền**.

### 14.2. OAuth trong Custom Tabs/AppAuth

Với OAuth/OIDC native trên Android:

1. Chọn SDK được duy trì có hỗ trợ **Custom Tabs/external browser** và PKCE.
2. Tạo authorization request theo IdP metadata: client ID, redirect URI đã đăng ký, scope, state, S256 challenge; thêm OIDC nonce khi cần.
3. Mở session auth do SDK/OS quản lý; không tự nhúng password form của IdP trong WebView.
4. Nhận callback qua Activity intent filter theo redirect URI, kiểm tra flow transaction và đổi code lấy token.
5. Thực hiện validation response, lưu credential qua CredentialStore; **chỉ lúc này** phát Authenticated.
6. Khi cancel hoặc lỗi, giữ Unauthenticated với lỗi phù hợp, không xóa luôn dữ liệu offline của một phiên cũ chưa được policy xử lý nếu người dùng đang thêm tài khoản.

**Android App Links có xác minh website bằng Digital Asset Links**. Nếu dùng HTTPS redirect URI, cần cấu hình host/path và signing certificate đúng; nếu dùng private-use scheme, cần threat model về scheme collision. Trong cả hai trường hợp, **PKCE và state binding** vẫn phải đúng.

### 14.3. Launcher/callback không được mất vì process recreation

Browser trả callback khi Activity cũ đã bị hệ điều hành loại bỏ có thể gây lỗi nếu code chỉ giữ `codeVerifier` trong một field Activity. SDK/protocol coordinator nên có cơ chế **khôi phục transaction tạm an toàn** nếu sản phẩm cần; dữ liệu đó có TTL, không dùng mã cố định. Nếu không thể khôi phục verifier an toàn, **từ chối flow cũ và yêu cầu user đăng nhập lại**, không bỏ PKCE để “cho chạy”.

### 14.4. Không gọi refresh từ 20 interceptor độc lập

OkHttp `Authenticator`/interceptor có thể tích hợp auth, nhưng logic refresh phải ủy quyền cho coordinator có lock/single-flight và giới hạn vòng retry. Do interceptor thường chạy trên networking threads, không được block main/UI, và cần tránh deadlock nếu token endpoint sử dụng chính một client/interceptor đang chờ refresh. Một cách tổ chức là **separate auth transport** cho token endpoint, không dùng đường Authenticator đệ quy.

Với GET/POST resource, chỉ inject Authorization khi host/audience đúng. Khi 401, không lặp vô hạn; sau một refresh có điều kiện mà vẫn 401, phát AuthenticationRequired theo contract, không tiếp tục bắn cùng credential.

## 15. iOS/Swift: SessionVault bằng actor

Trên iOS, `actor` của Swift concurrency giúp bảo vệ **trạng thái phiên trong một actor instance** khi nhiều Task cần access token. Tuy nhiên actor có thể **reentrant qua `await`**; nó không tự làm các yêu cầu network thành một transaction liên tục. Khi refresh, phải giữ **generation/identity** để không commit kết quả lỗi thời sau logout.

### 15.1. Protocol cho credential store và identity transport

~~~swift
import Foundation

struct Account: Equatable, Sendable {
    let subjectId: String
    let displayName: String
}

struct Credentials: Sendable {
    let account: Account
    let accessToken: String
    let refreshToken: String?
    let expiresAt: Date
    let sessionFamilyId: String
}

enum SessionFailure: Error {
    case requiresLogin
    case offline
    case revoked
    case staleOperation
}

// API đồng bộ dành cho thao tác Keychain nhỏ;
// implementation thật phải xử lý OSStatus/Keychain attributes.
protocol SecretStore {
    func read() throws -> Credentials?
    func save(_ credentials: Credentials) throws
    func clear() throws
}

protocol IdentityTransport: Sendable {
    func renew(refreshToken: String) async throws -> Credentials
    func revoke(refreshToken: String) async throws
}

enum SessionPhase: Sendable {
    case checking
    case unauthenticated
    case authenticated(Account)
    case refreshing(Account)
    case offlineUnverified(Account?)
    case signingOut
}
~~~

Ví dụ dùng `SecretStore` đồng bộ để tránh `await` giữa **kiểm tra generation và ghi credential**, với giả định các thao tác Keychain nhỏ không block dài. Trong một kiến trúc production, nếu storage là actor/database bất đồng bộ, phải dùng **compare-and-swap/transaction hoặc token-generation gate** phù hợp; không thay `save` bằng `await store.save(...)` tùy tiện rồi cho rằng actor giữ lock xuyên suốt.

### 15.2. Actor quản lý refresh và local logout

~~~swift
actor SessionVault {
    private let store: any SecretStore
    private let transport: any IdentityTransport

    private var current: Credentials?
    private var generation: UInt64 = 0
    private var refreshTask: Task<Credentials, Error>?
    private var phase: SessionPhase = .checking

    init(
        store: any SecretStore,
        transport: any IdentityTransport
    ) {
        self.store = store
        self.transport = transport
    }

    func bootstrap() throws {
        let saved = try store.read()
        current = saved
        phase = saved.map {
            .authenticated($0.account)
        } ?? .unauthenticated
    }

    func status() -> SessionPhase {
        phase
    }

    func finishLogin(_ credentials: Credentials) throws {
        // Gọi chỉ sau khi IdP/backend đã xác minh đúng response.
        generation &+= 1
        refreshTask?.cancel()
        refreshTask = nil
        try store.save(credentials)
        current = credentials
        phase = .authenticated(credentials.account)
    }

    func accessToken() async throws -> String {
        guard let initial = current else {
            throw SessionFailure.requiresLogin
        }
        if initial.expiresAt > Date().addingTimeInterval(60) {
            return initial.accessToken
        }
        guard let token = initial.refreshToken else {
            throw SessionFailure.requiresLogin
        }

        let capturedGeneration = generation
        let ongoing: Task<Credentials, Error>
        if let existing = refreshTask {
            ongoing = existing
        } else {
            phase = .refreshing(initial.account)
            let created = Task {
                try await transport.renew(refreshToken: token)
            }
            refreshTask = created
            ongoing = created
        }

        do {
            let renewed = try await ongoing.value
            guard generation == capturedGeneration,
                  current?.sessionFamilyId ==
                    initial.sessionFamilyId,
                  renewed.account.subjectId ==
                    initial.account.subjectId,
                  renewed.sessionFamilyId ==
                    initial.sessionFamilyId else {
                throw SessionFailure.staleOperation
            }

            // Không có await giữa guard và cập nhật credential.
            try store.save(renewed)
            current = renewed
            phase = .authenticated(renewed.account)
            refreshTask = nil
            return renewed.accessToken
        } catch {
            if generation == capturedGeneration {
                refreshTask = nil
                // Phân loại invalid_grant, timeout, TLS, cancellation
                // theo response hợp đồng; không mặc định là logout.
                if error is SessionFailure {
                    throw error
                }
                phase = .offlineUnverified(initial.account)
            }
            throw error
        }
    }

    func signOutLocally() throws -> String? {
        generation &+= 1
        refreshTask?.cancel()
        refreshTask = nil
        let oldRefresh = current?.refreshToken
        current = nil
        phase = .signingOut
        try store.clear()
        phase = .unauthenticated
        return oldRefresh
    }
}
~~~

**Hạn chế cần nhận thức:**

- `Task.value` được nhiều caller `await`; task chung chỉ gọi renew một lần. Nhưng vì actor **reentrant** khi await, một caller có thể resume sau caller khác. Ví dụ lược bỏ cơ chế “commit đúng một lần per task” và typed-error mapping; production nên lưu **operation/task identity và state đồng bộ** để hoàn toàn tránh ghi cùng response nhiều lần.
- Nếu logout diễn ra trong lúc refresh đang chờ, `generation` tăng và `current=nil`; khi refresh callback về, guard ngăn commit credentials cũ. Đó là nguyên tắc chống **session resurrection**.
- `finishLogin` tăng generation **trước** khi `store.save`; nếu Keychain write thất bại, state có thể giữ phiên cũ nhưng generation đã đổi. Production nên dùng một **transition transaction/rollback policy** và không xác nhận login thành công cho UI khi credential chưa được lưu theo yêu cầu.
- Code xử lý lỗi từ `transport.renew` chỉ minh họa; phải phân biệt **revoked/invalid_grant** (clear, reauth) với **network unreachable** (offline-unverified) và cancellation. Không gộp mọi lỗi thành offline như skeleton.
- `signOutLocally()` trả refresh token cũ chỉ để coordinator có thể gọi revoke **theo transport HTTPS an toàn** sau khi đã khóa local session. Không nên ghi token đó ra log, queue không bảo vệ hoặc truyền về SwiftUI.
- `SecretStore` cần được dùng có **single owner**; nếu extension/background actor khác cùng đọc/ghi Keychain, phải có coordination/session-generation chung ngoài actor này.

### 15.3. Tách state UI khỏi actor

SwiftUI có thể dùng một `@MainActor ObservableObject` hoặc Observation model làm adapter trình bày cho `SessionVault`:

~~~swift
import SwiftUI
import Combine

@MainActor
final class AppSessionModel: ObservableObject {
    enum Screen {
        case checking
        case login
        case home(Account)
        case offline
    }

    @Published private(set) var screen: Screen = .checking
    private let vault: SessionVault

    init(vault: SessionVault) {
        self.vault = vault
    }

    func bootstrap() {
        Task {
            do {
                try await vault.bootstrap()
                let phase = await vault.status()
                switch phase {
                case .authenticated(let account):
                    screen = .home(account)
                case .offlineUnverified:
                    screen = .offline
                default:
                    screen = .login
                }
            } catch {
                // Keychain/service error cần được phân loại;
                // ở demo dùng login, production cần retry/repair.
                screen = .login
            }
        }
    }
}
~~~

Đây là **adapter bootstrap tối giản**, chỉ cập nhật một lần. Để UI luôn phản ánh thay đổi từ refresh/logout hoặc scene khác, sản phẩm thực phải **subscribe vào stream trạng thái** từ SessionVault/coordinator (ví dụ `AsyncStream` hoặc Observable state được bridge về MainActor), không chỉ gọi `status()` một lần khi app mở. Nếu không, session có thể bị revoke nhưng UI vẫn giữ màn hình home cũ.

### 15.4. SwiftUI root không tự xác thực người dùng

~~~swift
struct AppRoot: View {
    @ObservedObject var session: AppSessionModel

    var body: some View {
        Group {
            switch session.screen {
            case .checking:
                ProgressView("Đang kiểm tra phiên")
            case .login:
                LoginEntryView()
            case .home(let account):
                HomeView(accountID: account.subjectId)
            case .offline:
                Text("Không xác minh được phiên. Hãy thử lại.")
            }
        }
    }
}
~~~

`LoginEntryView` và `HomeView` là **màn hình do dự án triển khai**. `AppRoot` không gọi token endpoint, không lưu refresh token trong `@State` và không đổi `screen = .home` chỉ vì provider popup đã đóng. Điều hướng cập nhật theo session state sau khi auth protocol đã được xác minh.

## 16. iOS: ASWebAuthenticationSession và passkeys

### 16.1. OAuth/OIDC với ASWebAuthenticationSession

`ASWebAuthenticationSession` cung cấp hệ thống xác thực web dành cho app. Một skeleton dùng private-use URL callback:

~~~swift
import AuthenticationServices
import UIKit

@MainActor
final class WebLoginPresenter:
    NSObject, ASWebAuthenticationPresentationContextProviding {

    private var session: ASWebAuthenticationSession?
    private weak var hostWindow: UIWindow?

    func start(
        authorizationURL: URL,
        callbackScheme: String,
        window: UIWindow,
        onResult: @escaping (Result<URL, Error>) -> Void
    ) {
        hostWindow = window

        let request = ASWebAuthenticationSession(
            url: authorizationURL,
            callbackURLScheme: callbackScheme
        ) { [weak self] callbackURL, error in
            Task { @MainActor in
                self?.session = nil
                if let callbackURL {
                    onResult(.success(callbackURL))
                } else {
                    onResult(.failure(
                        error ?? URLError(.cancelled)
                    ))
                }
            }
        }
        request.presentationContextProvider = self
        session = request
        _ = request.start()
    }

    func presentationAnchor(
        for session: ASWebAuthenticationSession
    ) -> ASPresentationAnchor {
        hostWindow ?? ASPresentationAnchor()
    }
}
~~~

Code là **skeleton về vòng đời API**, chưa bao gồm PKCE, state, nonce, redirect validation, token exchange, cancel policy và handling của `start()` khi không mở được session. App phải giữ **strong reference** đến `ASWebAuthenticationSession` trong lúc flow chạy và dùng một presentation anchor đúng scene/window. Với phiên bản SDK mới, có các initializer/Callback APIs khác; đối chiếu availability phù hợp.

**Không coi `onResult(.success(callbackURL))` là “đã đăng nhập”.** AuthCoordinator cần kiểm tra callback thuộc transaction hiện hành, code/state hợp lệ, đổi code với PKCE rồi xác minh token/issuer. Callback có `error` hoặc user cancel cần đưa UI về trạng thái rõ, không để spinner vô hạn.

### 16.2. Passkeys bằng AuthenticationServices

Apple cung cấp `ASAuthorizationPlatformPublicKeyCredentialProvider` và `ASAuthorizationController` để yêu cầu tạo hoặc xác thực passkey; app cần cấu hình **Associated Domains với `webcredentials:...`** và relying party do server quản lý.

Ví dụ logic:

~~~swift
// Các bước chủ đạo, không phải implementation trọn vẹn:
let challenge: Data = /* challenge do backend cung cấp */
    Data()
let provider =
    ASAuthorizationPlatformPublicKeyCredentialProvider(
        relyingPartyIdentifier: "notes.example.org"
    )
let assertionRequest =
    provider.createCredentialAssertionRequest(
        challenge: challenge
    )
let controller = ASAuthorizationController(
    authorizationRequests: [assertionRequest]
)
// Gắn delegate + presentationContextProvider có lifetime đúng.
// controller.performRequests()
// Khi callback có assertion:
// 1. Gửi dữ liệu assertion đến server.
// 2. Server kiểm tra RP/challenge/origin/signature.
// 3. Backend trả session hợp lệ -> lưu Keychain -> Authenticated.
~~~

`Data()` trong ví dụ **không phải challenge hợp lệ**; chỉ cho thấy chỗ nhận challenge từ backend. Một implementation thực không được tạo empty/constant challenge. Không dùng passkey từ một relying party ngoài domain đã liên kết mà app không được phép xử lý. Xem [Apple — Supporting passkeys](https://developer.apple.com/documentation/authenticationservices/supporting-passkeys).

### 16.3. Sign in with Apple và phương thức đăng nhập thứ ba

Với `ASAuthorizationAppleIDProvider` hoặc các provider được hỗ trợ, app nhận credential/identity token, sau đó phải **verify với backend/IdP theo protocol**. Không tự xây account dựa vào email hiển thị. Một số thuộc tính user profile từ Sign in with Apple có thể chỉ được cung cấp **lần đầu người dùng cấp quyền**; backend cần có chính sách lưu profile và khôi phục tài khoản phù hợp.

### 16.4. Multiple scenes cần một session chung và UI riêng

Trên iPad, hai window scenes có thể cùng tồn tại. Credential/session của cùng account thường được chia sẻ qua một coordinator ở app scope; nhưng navigation, selected note, pending dialog hoặc nhập liệu vẫn là **per-scene state**. Khi session bị revoked/logged out, mọi cửa sổ phải chuyển sang trạng thái không được truy cập dữ liệu riêng tư; đừng chỉ đóng màn hình trong scene vừa nhấn “Đăng xuất”.

## 17. Logout: đóng quyền truy cập cục bộ trước, thu hồi phía server theo hợp đồng

“Đăng xuất” không chỉ là điều hướng về màn hình Login. Nó là một **chuyển trạng thái bảo mật** liên quan token, cache, công việc nền, push registration, nhiều cửa sổ và có thể cả IdP browser SSO.

### 17.1. Một trình tự logout an toàn

~~~mermaid
sequenceDiagram
    participant U as Người dùng
    participant UI as App UI / các scenes
    participant SC as SessionCoordinator
    participant STORE as SecureStore / data partitions
    participant API as Auth server / backend
    U->>UI: Nhấn Đăng xuất
    UI->>SC: signOut()
    SC->>SC: Tăng session generation, khóa private UI
    SC->>SC: Cancel requests / disallow new authenticated calls
    SC->>STORE: Xóa credentials và clear/lock account cache theo policy
    SC-->>UI: Unauthenticated, không hiện dữ liệu cũ
    SC->>API: Revoke refresh token / invalidate server session
    API-->>SC: Kết quả theo contract (có thể lỗi mạng)
    Note over SC,API: Local signout vẫn có hiệu lực khi revoke bị lỗi
~~~

**Thứ tự thao tác phụ thuộc policy về logout bảo đảm server revocation**, nhưng app không nên giữ màn hình riêng tư mở cho đến khi một API revoke treo timeout. Hãy vô hiệu hóa quyền truy cập ở UI trước và thực hiện network cleanup **best effort có kiểm soát**, nếu cần có hàng đợi/chiến lược reconciliation bảo vệ secret.

### 17.2. Xóa token cục bộ không làm access token ngoài hệ thống biến mất

Nếu access token là bearer token chưa hết hạn, xóa nó khỏi Keychain/Keystore-backed storage **chỉ khiến app hiện tại không dùng tiếp**. Token đã bị lộ hoặc đang tồn tại ở nơi khác có thể vẫn hợp lệ đến expiry, trừ khi server có revocation/session enforcement và chấp nhận yêu cầu thu hồi. Với JWT stateless, server cần chiến lược session ID/token version/short TTL/revocation list hoặc mô hình phù hợp nếu sản phẩm đòi logout từ xa có hiệu lực sớm.

### 17.3. Revocation endpoint không thay UX logout

OAuth có [RFC 7009 — Token Revocation](https://www.rfc-editor.org/rfc/rfc7009), nhưng hỗ trợ và hành vi cụ thể phụ thuộc IdP. Không tự giả định revoking refresh token lập tức vô hiệu **mọi** access token đã phát; cần đọc policy provider. Nếu user không có mạng khi logout:

- **Ngay lập tức** không hiện nội dung riêng tư và không cho request mới dùng session cũ.
- Xóa/khóa credential local theo policy; nếu cần retry remote revocation, phải thiết kế **cách lưu trữ credential tạm có bảo vệ** và không cho UI phục hồi phiên từ chúng.
- Nếu app không thể revoke ngay, giải thích giới hạn theo UX/security policy; không coi offline logout là server đã xác nhận thu hồi.
- Server session expiry/remote device management hỗ trợ thu hồi từ nơi khác.

### 17.4. Logout của app không luôn xóa SSO browser

App xóa token của chính mình nhưng external user-agent/IdP có thể vẫn có **SSO cookies**. Vì vậy lần sau nhấn Login, người dùng có thể được đăng nhập lại nhanh mà không nhập mật khẩu. Đó **không nhất thiết là lỗi logout trong app**.

Nếu yêu cầu **federated logout/end-session**, phải dùng cơ chế IdP hỗ trợ (ví dụ OIDC RP-Initiated Logout khi áp dụng), kiểm tra callback và ảnh hưởng đến những ứng dụng khác. Không tự xóa cookie của browser ngoài phạm vi hoặc hứa đăng xuất khỏi mọi dịch vụ.

### 17.5. Dữ liệu pending chưa đồng bộ khi logout

Một ghi chú của U-17 chỉ lưu cục bộ có thể nằm trong outbox. Khi đăng xuất, phải chọn chính sách:

| Policy | Hành vi | Hệ quả |
|---|---|---|
| **Xóa dữ liệu local theo yêu cầu** | Hủy/suspend outbox đúng trạng thái, clear partition U-17. | Có thể mất nội dung chưa sync; cần thông báo xác nhận. |
| **Giữ offline draft riêng theo account** | Encrypt/partition, khóa truy cập khi U-17 logout. | Có thể resume khi U-17 login lại, không lộ cho U-28. |
| **Chờ đồng bộ trước logout** | Cho user lựa chọn nếu có mạng. | Cần timeout/fallback; không ép chờ vô hạn. |

Nếu request đã **đến server**, hủy WorkManager/Task không đảm bảo rollback server. Không xóa operation ID rồi vô tình gửi lại như intent mới khi user đăng nhập lại. Chính sách logout phải phối hợp với module lưu offline và idempotency.

### 17.6. Xóa dữ liệu tài khoản khác với logout

“Đăng xuất” thường kết thúc local session; **“Xóa tài khoản”** là thao tác nghiệp vụ riêng yêu cầu authorization/reauthentication và xử lý dữ liệu theo chính sách pháp lý/sản phẩm. Không tự suy ra logout phải xóa toàn bộ record trên backend, và không dùng API delete account chỉ để logout.

## 18. Chưa xác thực khi offline: đừng đồng nhất mạng lỗi với logout

Một người dùng đã đăng nhập U-17 trên thiết bị có cache ghi chú được bảo vệ. Khi mở ứng dụng trên máy bay, app không truy cập được token endpoint để refresh. Nếu chuyển ngay về Login, người dùng có thể **không dùng được dữ liệu ngoại tuyến** dù sản phẩm hứa hỗ trợ. Ngược lại, nếu mặc định cho xem tất cả dữ liệu nhạy cảm chỉ vì lần trước có token, app có thể vi phạm yêu cầu bảo mật.

### 18.1. Ba chính sách sản phẩm hợp lệ nhưng khác nhau

| Loại ứng dụng/chính sách | Khi offline và token cần refresh | Bảo đảm cần có |
|---|---|---|
| **Online-only** | Màn hình “Không thể xác minh phiên; hãy kết nối lại”. | Không tự báo “sai mật khẩu” hoặc xóa token do timeout. |
| **Offline-first có dữ liệu cá nhân** | Cho phép đọc cache thuộc **đúng account** và ghi local pending, nếu policy chấp nhận. | Local encryption/owner, UI gắn nhãn “Ngoại tuyến”, queue sync không gửi khi session không đủ. |
| **Dữ liệu nhạy cảm/high-risk** | Yêu cầu local unlock hoặc xác minh server trước thao tác cụ thể. | Policy đóng dữ liệu khi hết thời hạn offline, step-up/auth retention rõ. |

Không có một TTL offline chung đúng cho mọi ứng dụng. Một app ghi chú cá nhân có thể cho phép đọc lâu hơn app cung cấp dữ liệu nhạy cảm chịu quy định pháp lý. Đội sản phẩm phải ghi rõ **đối tượng dữ liệu nào được dùng ngoại tuyến, trong bao lâu, với điều kiện thiết bị nào**.

### 18.2. OfflineUnverified không phải Authenticated

Đừng chuyển `OfflineUnverified(U-17)` thành `Authenticated(U-17)` chỉ để đi qua navigation guard. Điều này khiến API gọi Bearer token hết hạn hoặc làm màn hình tưởng dữ liệu đã đồng bộ. Hãy có **capability rõ cho offline**:

~~~text
SessionCapability =
    OnlineAuthenticated(account, scopes)
  | OfflineLocalAccess(account, restrictions, lastVerifiedAt)
  | NoPrivateAccess
~~~

Một use case đọc cache có thể cho phép `OfflineLocalAccess`; use case xóa workspace, thay mật khẩu hoặc chia sẻ ghi chú có thể yêu cầu `OnlineAuthenticated`. Authorization thực cho dữ liệu server vẫn do backend quyết định.

### 18.3. Khi mạng trở lại

1. SessionCoordinator thử refresh/validate theo policy; dùng single-flight.
2. Nếu refresh thành công, chuyển Authenticated và khởi động sync theo đúng account.
3. Nếu IdP báo invalid_grant hoặc revoked session, chuyển Unauthenticated, khóa cache theo policy và yêu cầu đăng nhập lại.
4. Nếu tiếp tục timeout, giữ OfflineUnverified và hiển thị tình trạng; không xóa dữ liệu local không cần thiết.
5. Dữ liệu outbox thuộc tài khoản cũ phải không được gửi bằng access token tài khoản mới.

**Khôi phục kết nối không phải tín hiệu cho mọi worker gửi tất cả dữ liệu bất kể phiên**. Worker phải lấy credential hợp lệ cho account mà pending operation thuộc về.

## 19. Deep link, notification và trạng thái đăng nhập chờ

Người dùng U-17 nhấn link `/notes/N-101` từ email trong lúc app chưa đăng nhập. App phải giữ ý định **mở N-101**, nhưng không được lấy URL làm bằng chứng có quyền.

### 19.1. State machine của pending destination

~~~mermaid
flowchart TD
    Link[Nhận HTTPS link / notification] --> Parser[Validate scheme, host, route, note ID]
    Parser --> Valid{Hợp lệ?}
    Valid -->|Không| Error[Unsupported / safe fallback]
    Valid -->|Có| Pending[PendingDestination.Note(N-101)]
    Pending --> Session{Session state}
    Session -->|Checking / SigningIn| Hold[Giữ pending route đã parse]
    Session -->|Unauthenticated| Login[Đăng nhập]
    Session -->|Authenticated| Permission[Backend check permission]
    Session -->|OfflineUnverified| Offline[Chỉ mở cache nếu offline policy cho phép]
    Login --> Permission
    Permission -->|200| Detail[Chi tiết N-101]
    Permission -->|403/404| Safe[Không đủ quyền / Không tồn tại]
~~~

Pending route cần chứa **đích được parse và validate, tối thiểu theo ID**, không lưu nguyên URL có token và mọi query param không giới hạn vào SavedStateHandle/UserDefaults. Sau login, phải kiểm tra **account/tenant và quyền** trước khi tải note; không tự giả định user vừa đăng nhập chính là chủ của link.

### 19.2. Các cạnh dễ sai

- User nhấn N-101, sau đó hủy login: app trở về Unauthenticated mà không vô tình mở note.
- User đăng nhập **U-28** thay vì U-17: backend có thể trả 403; app không lộ cache U-17.
- Link N-101 đến từ notification U-17 trong lúc U-28 đang active: kiểm tra owner của notification và content; không dùng notification payload làm authentication.
- User nhấn hai link N-101 và N-202 khi đang login: định nghĩa policy **last wins, queue có giới hạn hoặc hỏi chọn**. Không mở ngẫu nhiên hai màn hình.
- User logout khi deep link còn pending: xóa hoặc xử lý pending theo policy, không cho callback cũ đi vào màn hình.
- App bị process death trong login: chỉ khôi phục intent tối thiểu có TTL và validation; auth transaction PKCE cần cơ chế khôi phục đúng, không dùng verifier cố định.

### 19.3. Tránh open redirect và callback injection

Không dùng `?next=https://evil.example` như URL tự do để redirect sau login. Nếu sản phẩm cần điều hướng tiếp, dùng **typed internal destination** như `NoteDetails(noteId)` hoặc allowlist host/path được kiểm tra. Không chuyển `access_token`, refresh token hoặc OAuth authorization code vào deep link chia sẻ.

Verified Android App Links hoặc iOS Universal Links **xác minh quan hệ giữa app và website**, không cấp quyền với tài nguyên và không tự chứng minh callback OAuth đúng transaction.

## 20. Multiwindow, lifecycle và đổi tài khoản

### 20.1. Một app process có thể có nhiều cửa sổ

Trên iPadOS, nhiều `WindowGroup`/`UIWindowScene` có thể cùng mở app. Trên Android, multiwindow, activity/task và một số cấu hình nhiều process có thể tạo nhiều UI owners. Cần phân biệt:

| Trạng thái | Scope hợp lý |
|---|---|
| Current session/credential của app account. | Shared coordinator theo session/account, với synchronization. |
| Scene nào đang mở ghi chú N-101. | Per-window/per-scene. |
| Text chưa gửi trong form của cửa sổ A. | Per-form/per-scene, lưu theo yêu cầu. |
| Cache ghi chú U-17. | Repository/database partition theo U-17. |
| Offline outbox của U-17. | Data-layer bền vững theo U-17, không phụ thuộc một View. |
| Pending deep link đến cửa sổ A. | Per-link/scene navigation owner, không bị xử lý hai lần. |
| Logout/remote revoke U-17. | Broadcast/app-wide session transition khiến mọi scene khóa dữ liệu U-17. |

Một singleton `selectedNoteId` dùng chung cho mọi cửa sổ có thể khiến click trong cửa sổ A đổi màn hình cửa sổ B. Ngược lại, các phiên riêng biệt ở mỗi View cũng sai nếu một cửa sổ logout nhưng cửa sổ khác vẫn dùng token U-17. **Shared auth state, per-scene navigation state** là ranh giới quan trọng.

### 20.2. Race: login mới và refresh cũ

~~~text
t0: App đang ở U-17; refresh request R17 bắt đầu.
t1: User logout; local session generation từ 7 -> 8.
t2: User login U-28; generation 8 -> 9.
t3: R17 trả access token mới của U-17.
t4: R17 phải bị bỏ qua/ghi nhận lỗi thời, không save vào credential store
    và không đổi UI từ U-28 về U-17.
~~~

Phải so **generation + account + session family** trước khi commit response, không chỉ dựa vào thứ tự callback. Nếu storage write là async, cần một cơ chế compare-and-swap thực sự để tránh race giữa kiểm tra và ghi.

### 20.3. Background sync nên bị ảnh hưởng bởi logout

WorkManager (Android) hoặc BGTaskScheduler/background URLSession (iOS) có thể có pending work của U-17. Khi logout:

1. Mark operations U-17 là suspended/cancel requested theo policy.
2. Không cho worker mới lấy token của U-28 để gửi outbox U-17.
3. In-flight requests có thể đã đến backend; cancellation phía client không bảo đảm rollback.
4. Nếu chọn giữ offline draft, khóa truy cập cho tài khoản khác và dùng operation ID để reconcile khi U-17 trở lại.
5. Nếu user yêu cầu xóa dữ liệu, có quy trình confirmation/cleanup và phải không khẳng định remote revoke hoàn tất khi offline.

Một background task không được tự “đăng nhập lại” UI bằng callback refresh sau khi user đã logout.

### 20.4. Process death và khởi động lại

`Activity.onCreate`/SwiftUI `App.body`/`scene(_:willConnectTo:)` có thể chạy lại. Khi app bị loại bỏ khỏi RAM, StateFlow/actor trong memory mất; cần **bootstrap từ secure credential store** và dựng session theo policy. Một flag `"wasAuthenticated"` có thể dùng để hiển thị skeleton nhưng không được dùng làm quyền truy cập vào dữ liệu private.

### 20.5. Session timeout và khóa khi trở lại từ background

Một app có thể có policy:

- Sau thời gian inactivity, **khóa UI cục bộ** để chống nhìn trộm.
- Access token hết hạn, refresh theo auth policy khi app active.
- Sau sự kiện rủi ro, yêu cầu step-up authentication.

Ba hành vi trên khác nhau. Không gọi `logout()` chỉ vì app chuyển background 30 giây, trừ khi policy bảo mật thật sự yêu cầu. iOS/Android có lifecycle callbacks riêng; **không dựa vào một onStop/onDisappear duy nhất** để hoàn tất tác vụ xóa credentials/remote revoke.

## 21. 401/403 và lỗi phiên phải có ngữ nghĩa chính xác

### 21.1. Lỗi API không phải lúc nào cũng làm người dùng mất phiên

| Kết quả | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| HTTP 401 | Access token hết hạn/không hợp lệ. | Thử refresh **theo contract, tối đa có giới hạn**; nếu không phục hồi, yêu cầu login. |
| HTTP 403 | Đã xác thực nhưng **không có quyền** với resource, hoặc policy deny. | Giữ phiên nếu vẫn hợp lệ, báo quyền truy cập; không logout toàn app mù quáng. |
| 404 đối với note | Không tồn tại hoặc backend cố tình che sự tồn tại. | Hiển thị không tìm thấy, không suy ra logout. |
| 429 | Rate limit. | Backoff/`Retry-After`, không đăng xuất. |
| HTTP 500/503 | Backend unavailable. | Retry/báo lỗi tạm thời, không xóa token vì server lỗi. |
| Timeout/DNS fail | Không nhận được response từ mạng. | OfflineUnverified/network state, không coi credential revoked. |
| OAuth `invalid_grant` khi refresh | Refresh token bị từ chối theo contract. | Vô hiệu session, reauth; phân biệt với timeout. |
| OAuth callback `access_denied` | User từ chối/cancel consent, hoặc policy. | Về Login/giải thích, không tự tạo phiên. |
| ID Token issuer/audience/nonce sai | Có thể là attack/configuration issue. | Reject login, không lưu token, ghi telemetry an toàn. |
| Keychain/Keystore read fail | Lỗi storage/accessibility/thiết bị khóa. | State xử lý riêng/retry/hướng dẫn; không giả định không có credential. |

### 21.2. “Đăng xuất tất cả thiết bị” là việc của backend

Một nút “Đăng xuất trên tất cả thiết bị” thường cần backend invalidates **all session families/devices** theo account, kết hợp cơ chế access token revocation phù hợp. Không thể đạt chức năng này bằng cách xóa token của thiết bị đang cầm. UI phải phản ánh **trạng thái đã được backend xác nhận**, và kiểm thử thiết bị khác bị từ chối/đòi reauth theo policy.

### 21.3. Không retry 401 vô hạn

Một vòng:

~~~text
API 401 -> refresh -> retry API 401 -> refresh -> ...
~~~

gây hao pin, rate limiting và có thể kích hoạt refresh token reuse. Auth layer nên có **attempt budget**, request ID/credential version và trạng thái fail-final. Khi refresh thành công mà resource API vẫn 401, không tiếp tục refresh vô hạn; cần phân biệt audience/scope sai, clock skew hoặc server mismatch.

### 21.4. Token có giá trị nhưng quyền đã thay đổi

Người dùng có thể bị xóa khỏi workspace trong khi access token còn hạn. **Backend authorization trên từng request** mới quyết định quyền. Client không thể chỉ giải mã `roles` trong JWT rồi cho phép truy cập note offline mà không có policy về quyền có thể stale; với dữ liệu nhạy cảm, phải cân nhắc thời hạn dữ liệu offline và thu hồi quyền.

## 22. Threat model của đăng nhập và phiên

| Nguy cơ | Ví dụ | Kiểm soát |
|---|---|---|
| **Authorization code interception** | App khác bắt private scheme callback. | Authorization Code + PKCE S256, state/redirect validation, ưu tiên claimed HTTPS khi phù hợp. |
| **Login CSRF/session swapping** | Callback của một flow khác gán account sai cho app. | State/PKCE/nonce theo protocol, transaction binding và session generation. |
| **Token theft** | Token trong log, clipboard, URL, crash report. | Secure storage, redaction, TLS, thời hạn/scope và sender-constrained tokens khi có. |
| **Refresh replay** | Hai refresh đồng thời dùng R-1 sau rotation. | Single-flight, atomic token replacement, server rotation/replay detection. |
| **Open redirect** | Callback/next chuyển sang host ngoài và lộ code. | Exact redirect registration, typed pending destination, allowlist. |
| **Credential stuffing** | Bot thử nhiều mật khẩu. | Rate limiting, monitoring, passkeys/MFA, server security. |
| **Stale UI after logout** | Callback U-17 trả về khi đang ở U-28. | Session generation, account partition, cancel/bỏ late results. |
| **Local cache cross-account** | U-28 mở ghi chú U-17 trong Room/Core Data. | Account-scoped storage/queries, encrypt/lock/clear theo policy. |
| **Biometrics bypass** | UI dùng `biometricSuccess=true` thay quyền server. | Local unlock tách khỏi backend session authorization/step-up. |
| **Revocation delay** | Access token đã rời thiết bị còn hạn. | Short-lived tokens, server session version/revocation architecture. |
| **Phishing IdP** | App tự mở untrusted URL login do deep link cung cấp. | Pinned issuer metadata/allowlisted authorization endpoint, browser auth session. |
| **Background operation leak** | Worker U-17 gửi note bằng token U-28. | Owner/tenant binding của operation, session checks ở worker và server. |

### 22.1. Không dùng token trong URL, QR hoặc notification

Bearer token trong URL có thể lộ qua browser history, referrer, analytics, screenshot hoặc log. OAuth callback dùng **authorization code thời hạn ngắn** và state theo protocol, không tự đặt access token vào link được chia sẻ. Một push notification không phải chứng cứ xác thực dù payload được gửi từ backend; nó phải đi qua **session + permission** khi mở tài liệu.

### 22.2. Không dùng email làm khóa quyền

Email có thể thay đổi, có alias, được tái sử dụng hoặc không được xác minh. Account identity nên là stable `sub` trong phạm vi issuer/tenant sau validation. Nếu kết hợp nhiều IdP, không tự gộp hai account chỉ vì `email` giống nhau.

### 22.3. Cấu hình secrets

Mobile là public client; **không bảo mật được client secret cố định trong APK/IPA**. Các secret dành cho server phải nằm ở backend/secret manager thích hợp. API key public trong app nếu có không được xem là yếu tố đủ để bảo vệ endpoint; backend vẫn cần auth, rate limiting và điều kiện nghiệp vụ.

### 22.4. Dữ liệu sinh trắc học không cần đi qua app/backend

Hãy dùng hệ thống biometric/passkey API để nhận kết quả xác minh do platform quản lý, không thu ảnh khuôn mặt/vân tay trong ứng dụng chỉ để “tự kiểm tra login”. Với passkeys, backend xác minh **cryptographic assertion**, không nhận fingerprint hoặc ảnh mặt của người dùng.

### 22.5. Device integrity không thay người dùng đăng nhập

Play Integrity hoặc App Attest/DeviceCheck có thể cung cấp tín hiệu về app/device theo chính sách, nhưng **không thay OAuth/OIDC authentication, session validation hoặc authorization**. Một thiết bị có tín hiệu integrity tốt vẫn có thể thuộc tài khoản không có quyền xem N-101.

## 23. Kiểm thử đăng nhập, đăng xuất và trạng thái chưa xác thực

### 23.1. Ma trận tình huống cốt lõi

| Nhóm | Kịch bản | Kết quả kỳ vọng |
|---|---|---|
| **Fresh install** | Secure store rỗng, người dùng mới mở app. | `Checking → Unauthenticated`, không gọi API riêng tư. |
| **Cold start** | Credential còn dùng được. | UI không nháy Login; dữ liệu đúng account khi session sẵn sàng. |
| **Expired access token** | Có refresh token hợp lệ. | **Một refresh**, token mới, tiếp tục Home. |
| **Token revoked** | IdP trả invalid_grant xác định. | Xóa/khóa credentials, yêu cầu login, không lặp refresh. |
| **Mất mạng khi refresh** | Token hết hạn, DNS/timeout. | OfflineUnverified/Retry theo policy, không tự coi logout. |
| **Hai API cùng 401** | Hai network requests concurrent. | Single-flight refresh, không dùng R-1 hai lần sau rotation. |
| **Refresh response muộn** | User logout rồi response refresh U-17 đến. | Bỏ response; không khôi phục Authenticated(U-17). |
| **Account switch** | U-17 logout, U-28 login, request U-17 trả muộn. | Không hiển thị/cập nhật U-17 vào UI/cache của U-28. |
| **OAuth callback state sai** | Callback bị thay `state`/redirect. | Reject login, không lưu token. |
| **PKCE verifier sai** | Code bị đưa sang flow khác. | Token exchange bị từ chối bởi IdP, không Authenticated. |
| **Cancel OAuth UI** | User đóng browser auth session. | Trở về Unauthenticated hoặc phiên cũ theo policy, không spinner vô hạn. |
| **Passkey assertion sai** | Challenge/signature/RP không match. | Backend từ chối; không cấp session. |
| **Login chậm/double tap** | Nhấn hai lần khi đang mở browser flow. | Một login transaction mỗi owner, không ghi session đè nhau. |
| **403** | U-28 không có quyền N-101. | Báo thiếu quyền; không logout toàn app và không lộ cache U-17. |
| **Deep link chờ** | Mở N-101 khi chưa đăng nhập. | Giữ typed pending destination, login, kiểm tra quyền, điều hướng. |
| **Deep link sau cancel login** | User từ chối đăng nhập. | Không mở N-101 riêng tư; có fallback. |
| **Logout offline** | Không liên hệ được revoke endpoint. | UI khóa ngay, local session không được dùng tiếp, remote revoke chưa xác nhận. |
| **Reinstall/restore** | App bị gỡ/cài lại, credential storage có thể còn. | Bootstrap và identity policy đúng; không tin preference cũ. |
| **iPad nhiều cửa sổ** | Logout ở scene A khi B đang mở note. | Cả hai scene không hiển thị dữ liệu riêng tư sau logout. |
| **Process death** | Hệ thống kết thúc app trong callback/login/refresh. | Không tạo session từ state chưa xác minh; có recovery hoặc yêu cầu login lại. |
| **Outbox offline** | U-17 có pending sync rồi đổi sang U-28. | Không gửi outbox U-17 bằng token U-28. |
| **Accessibility** | VoiceOver/TalkBack + cỡ chữ lớn. | Sign-in/Retry/Logout có nhãn, focus và thông báo lỗi rõ. |

### 23.2. Phân tầng kiểm thử

| Tầng | Test double/công cụ | Kiểm tra được |
|---|---|---|
| **Session reducer/state machine** | Unit test thuần Kotlin/Swift. | Transition hợp lệ và bất biến Unauthenticated không có credential. |
| **SessionRepository/AuthCoordinator** | Fake credential store + fake token endpoint. | Single-flight, rotation, logout epoch, phân loại 401/timeout. |
| **OAuth/OIDC adapter** | Fake IdP/HTTP stub + SDK integration tests. | PKCE, state, nonce, callback, token response validation. |
| **Passkey integration** | Test RP/WebAuthn server + thiết bị hỗ trợ. | Challenge/assertion/RP và fallback đăng nhập. |
| **HTTP client** | MockWebServer (Android), URLProtocol stub (iOS). | Authorization header đúng host, 401 refresh flow, retry budget. |
| **UI tests** | Compose UI test/Espresso, XCUITest. | Login/Checking/Home/Error render đúng, focus và accessible labels. |
| **Device/integration** | Simulator/emulator + thiết bị thật; staging IdP. | Browser SSO, callback URI, Keychain/Keystore behavior, session lifecycle. |
| **Backend security** | Integration/security test server. | Token audience/scope/expiry, authorization, revocation, passkey verification. |

Không nên test bằng cách gửi credential thật của người dùng lên production. Fake IdP/staging và **test accounts không chứa dữ liệu riêng tư** giúp tái hiện các lỗi hiếm có kiểm soát.

### 23.3. Kotlin: test logout chống callback cũ

Một test logic có thể dùng một fake refresh endpoint trả kết quả theo `CompletableDeferred`. Những bước nên có:

~~~text
Given:
    secure store chứa U-17, access token expired, refresh R-17
    refresh endpoint chưa trả kết quả
When:
    Request A và B cùng gọi validAccessToken()
Then:
    fake endpoint ghi đúng 1 lần refresh R-17
When:
    Người dùng logout -> session generation tăng
    fake endpoint hoàn thành với newAccessToken(U-17)
Then:
    state phải là Unauthenticated
    secure store không chứa U-17
    request cũ không nhận token dùng được sau logout
~~~

**Skeleton ở mục 12 chưa triển khai toàn bộ logout coordination**, nên test này là yêu cầu đối với implementation production, không phải lời khẳng định skeleton đã PASS. Trong unit test coroutine, dùng `StandardTestDispatcher`/`runTest` điều khiển thứ tự và `advanceUntilIdle` khi thích hợp; không dùng `Thread.sleep` làm cơ chế dựng race.

### 23.4. Swift: test actor reentrancy

Một fake `IdentityTransport` có thể:

1. Nhận một lời gọi `renew(R-17)` và treo tại async continuation.
2. Cả Task A và B gọi `vault.accessToken()`, phải dùng một refresh task chung.
3. `vault.signOutLocally()` được gọi khi refresh vẫn treo.
4. Fake trả credential U-17 mới.
5. Assertion kiểm tra `vault.status()` không trở về Authenticated(U-17), Keychain fake rỗng và future API call không dùng U-17.

Với Swift 6 strict concurrency, fake có shared mutable state phải được bảo vệ bằng actor hoặc synchronization; không dùng một static `var renewCallCount` không đồng bộ rồi tin test kết quả.

### 23.5. Các test không nên bị bỏ qua

- **Fresh install** và **reinstall** thực tế trên thiết bị.
- Chuyển mạng Wi-Fi ↔ mobile data ↔ airplane mode giữa refresh.
- Background/foreground khi browser auth session chưa đóng.
- Màn hình được tạo lại/scene khác nhận callback.
- **Tăng font/VoiceOver/TalkBack** ở màn hình login và lỗi.
- IdP không phản hồi, TLS certificate error, token endpoint 429/503, và Keychain temporarily unavailable.
- Token còn hạn nhưng backend đổi quyền (403) — UI không xóa session mù quáng.
- Logout từ thiết bị thứ hai/remote revocation và thay đổi mật khẩu.
- Multi-account/multi-tenant cache partition với cùng note ID nhưng quyền khác.

### 23.6. Quan sát sự cố mà không rò dữ liệu

Log an toàn có thể chứa:

~~~text
event=session_transition
from=refreshing
to=offline_unverified
trigger=network_timeout
auth_flow=oidc_authorization_code_pkce
session_generation=9
device_os=android
duration_ms=...
~~~

Không ghi `access_token`, `refresh_token`, authorization code, PKCE verifier, OTP, mật khẩu hoặc callback URL có thông tin nhạy cảm. Nếu cần định danh request, dùng correlation ID có scope/retention policy và cân nhắc pseudonymization của account ID.

### 23.7. Những tín hiệu sản phẩm nên theo dõi

- **Login success rate** theo phương thức (passkey, federation, password), không lưu credential trong analytics.
- **Time to authenticated Home** từ lần user khởi động hoặc nhấn login.
- **Refresh success/failure** phân biệt invalid_grant, network timeout và server errors.
- **Unexpected logout rate** sau app update/reinstall hoặc token rotation.
- **Auth callback mismatch** (state/redirect không hợp lệ) để phát hiện tích hợp sai hoặc tấn công.
- **Account-switch/cache leakage incidents** có quy trình sự cố riêng, ưu tiên bảo vệ dữ liệu.
- **Pending deep link completion rate** sau login và tỉ lệ 403/404.

**Không biến metrics thành nguồn dữ liệu quyết định phiên**. Session state phải dựa trên credential/server và policy, không dựa vào analytics event “login_success”.

## 24. Bài thực hành: thiết kế phiên cho ứng dụng ghi chú đa nền tảng

### 24.1. Tình huống và dữ liệu bắt buộc

Nhóm phát triển ứng dụng **Sổ tay công việc** cho Android (Kotlin/Compose) và iOS (SwiftUI/UIKit). Hệ thống đăng nhập dùng OIDC Authorization Code + PKCE và backend riêng. Người dùng có thể dùng ghi chú ngoại tuyến đã cache theo **chính sách cho phép đọc local của tài khoản từng xác thực**, với local data partition và cơ chế khóa thiết bị theo threat model.

**Tài khoản và dữ liệu giả định:**

| Account | Workspace | Ghi chú được backend cấp quyền | Ghi chú cache local |
|---|---|---|---|
| **U-17** | `W-RED` | N-101, N-202 | N-101, N-202 |
| **U-28** | `W-BLUE` | N-303 | N-303 |

**Các token và thời điểm mẫu:**

| Đại lượng | Giá trị giả định |
|---|---|
| User active ban đầu | U-17 |
| Access token | `A17-1`, **đã hết hạn** tại thời điểm khởi động. |
| Refresh token | `R17-1`, còn hiệu lực nếu không bị IdP thu hồi. |
| Token rotation khi refresh | `R17-1 → R17-2`; access mới `A17-2`. |
| Access/refresh token U-28 sau login | `A28-1`, `R28-1`. |
| Link người dùng nhấn | `https://notes.example.org/notes/N-101`. |
| Network | Có thể bị ngắt trong khi refresh. |
| Device | Có thể đổi orientation, process death, và iPad có 2 scenes. |
| Background work | Outbox U-17 có một thay đổi ghi chú N-202 chưa sync. |

Mọi token trên đây là **nhãn giả định**, không đủ entropy, không được dùng làm bearer tokens thực. Thời hạn token thực do IdP công bố; bài tập không yêu cầu suy ra TTL từ chuỗi ký hiệu.

### 24.2. Chuỗi sự kiện để phân tích

| Thời điểm | Sự kiện | Kỳ vọng ở app |
|---|---|---|
| **t0** | Mở app, secure store có U-17/R17-1/A17-1 hết hạn. | `Checking → Refreshing` hoặc OfflineUnverified tùy mạng; không flash Login. |
| **t1** | Ba API requests đồng thời cần access token. | **Một refresh R17-1** của coordinator. |
| **t2** | IdP trả A17-2/R17-2. | Atomic replace credential của U-17, Home U-17 nếu generation còn phù hợp. |
| **t3** | User nhấn link N-101. | Kiểm tra quyền U-17, mở note đúng account. |
| **t4** | User chọn Đăng xuất trong khi một GET U-17 đang chờ. | Khóa local UI, tăng generation, cancel/ignore late results. |
| **t5** | User login U-28. | Session U-28, cache/outbox U-17 không hiện ra. |
| **t6** | GET cũ của U-17 trả về N-202. | Không ghi màn hình/cache thuộc U-28. |
| **t7** | User mở link N-101 khi U-28 active. | Backend 403; không tự đọc cache N-101 của U-17. |
| **t8** | Mất mạng khi U-28 cần refresh. | OfflineUnverified U-28, xử lý cache U-28 theo policy. |
| **t9** | Có mạng lại nhưng IdP xác nhận refresh U-28 bị thu hồi. | Unauthenticated U-28, không gọi resource API bằng token cũ. |

### 24.3. Yêu cầu người học

1. Vẽ một state diagram cho `Checking`, `Unauthenticated`, `SigningIn`, `Authenticated`, `Refreshing`, `OfflineUnverified` và `SigningOut`.
2. Phân biệt **server auth**, **local app lock** và **authorization của N-101**.
3. Thiết kế interface của `SessionRepository` và `CredentialStore`, không trả access token trực tiếp từ Composable/SwiftUI View.
4. Mô tả bootstrap khi app mở offline mà access token đã hết hạn: có nên vào Home hay Login ngay?
5. Thiết kế refresh coordinator sao cho `t1` chỉ có **một refresh R17-1**; cho biết vì sao điều này quan trọng khi IdP dùng rotation.
6. Cho biết ở `t4` cần invalidate cái gì **ngay** và điều gì cần backend xác nhận.
7. Giải thích tại sao callback U-17 ở `t6` không được hiển thị trong màn hình U-28, ngay cả khi N-202 có ID hợp lệ.
8. Thiết kế rule cho notification/deep link N-101 ở `t7` và cách hiển thị HTTP 403.
9. Chọn chính sách cho outbox N-202 khi U-17 logout, nêu rõ tình huống chưa gửi và đã in-flight.
10. Tạo test Android coroutines và Swift actor cho race `refresh → logout → login mới → refresh response cũ`.
11. Thiết kế màn hình lỗi offline U-28 ở `t8` với thông báo không chỉ dựa vào màu.
12. Định nghĩa bước xử lý khi server trả `invalid_grant` tại `t9`, không nhầm với timeout.
13. Kiểm tra callback OAuth `state` không đúng hoặc ID Token issuer sai; UI và secure store phải ra sao?
14. Thiết kế cách xử lý khi có **hai cửa sổ iPad** mở hai note của cùng U-28, rồi user logout ở một cửa sổ.
15. Đề xuất ít nhất một integration test backend cho revocation và authorization, không chỉ UI test.

### 24.4. Một kiến trúc có thể chấp nhận

~~~text
presentation/
  AppRoot / SessionRoot
  LoginScreen
  HomeScreen
  AuthUiState

domain/
  Account / SessionCapability
  SessionRepository (interface)
  GetCurrentAccount / SignOut use case

auth/
  SessionCoordinator
  OAuthAuthorizationAdapter (PKCE, callback, token exchange)
  PasskeyAdapter (optional)
  RefreshCoordinator
  CredentialStore (Keychain / Android secure storage)

data/
  AccountScopedNotesRepository
  NotesLocalStore / Outbox
  AuthenticatedHTTPClient

app/
  CompositionRoot (tạo một owner session cho app)
~~~

**Đây là mô tả vai trò**, không bắt buộc mỗi phần thành một class/file riêng. App nhỏ có thể gộp coordinator và SessionRepository khi vẫn giữ rõ ranh giới UI/credential/backend và khả năng kiểm thử.

### 24.5. Gợi ý đáp án

1. Bootstrap đọc credential; nếu không có → Unauthenticated; có token đủ điều kiện → Authenticated theo policy; cần refresh → Refreshing; timeout → OfflineUnverified; invalid_grant → Unauthenticated.
2. Local unlock chỉ cho phép UI đọc dữ liệu được bảo vệ theo policy; backend auth/token xác nhận phiên; authorization riêng quyết định U-17 có xem N-101.
3. View/Composable chỉ quan sát `SessionState` và gửi command; token nằm CredentialStore/AuthRepository, dùng tại HTTP adapter.
4. Không tự ép Login chỉ vì offline. Theo giả định bài tập cho phép local read U-17 theo policy, có thể hiện cache U-17 dưới trạng thái OfflineUnverified có giới hạn, không gửi API online bằng token hết hạn.
5. Single-flight refresh và atomic credential replacement giúp tránh hai call cùng R17-1 bị server coi là replay; các request chờ dùng A17-2.
6. Ở t4, khóa UI, tăng generation, ngăn request mới và clear/lock credential local; revocation thực sự ở backend có thể chưa xong khi offline.
7. Phải kiểm tra session generation + account; callback cũ không được làm U-28 trở lại U-17 hoặc chèn dữ liệu U-17 vào cache U-28.
8. Parse và validate deep link, không dùng URL làm quyền. Với U-28 và N-101, backend trả 403: thông báo không có quyền, không đọc N-101 của U-17 từ cache.
9. Nếu outbox chưa gửi, có thể suspend/giữ theo owner U-17; đã in-flight thì reconciliation/idempotency, không giả định cancel worker là server rollback. Không gửi U-17 outbox bằng token U-28.
10. Fake endpoint treo refresh, logout/login U-28 trước khi trả A17-2/R17-2, assert session vẫn U-28; test concurrent requests chỉ tạo một refresh trong một family.
11. Nêu “Không xác minh được phiên khi ngoại tuyến”, cung cấp Retry và nhãn cache nếu có; không chỉ đổi icon đỏ.
12. `invalid_grant` xác định có thể dẫn đến local clear/re-auth và server session invalid; timeout là Unknown/offline, không tự xóa token.
13. Reject login transaction, không lưu token/Authenticated; log an toàn, cho thử lại.
14. Session shared, navigation per-scene; logout ở A khiến cả A và B khóa note riêng tư.
15. Dùng account U-17 và U-28 trên test server, kiểm tra revocation U-17 làm API từ chối, và 403 với U-28/N-101, không dựa vào màu của màn hình.

### 24.6. Tiêu chí nghiệm thu

- Session state có kiểu rõ, không dùng một Boolean làm toàn bộ source of truth.
- OAuth callback/ID Token được xác minh theo protocol trước khi lưu credential.
- Không có refresh token/access token trong UI state, Bundle, log hoặc deep link.
- Concurrent 401/expiry chỉ tạo một refresh hợp lệ cho session family.
- Logout local khóa UI **ngay**, refresh callback cũ không hồi sinh session.
- Offline read theo đúng account/capability policy, không tự coi mạng lỗi là revoked.
- U-28 không nhìn thấy note/outbox U-17 dù callback đã bắt đầu dưới U-17.
- Deep link và 403/404 tuân theo backend permission, không bỏ qua auth.
- Test bao phủ process death, account switching, multiwindow và accessibility.

## 25. Các lỗi kiến trúc và bảo mật thường gặp

| Sai lầm | Hậu quả | Cách sửa |
|---|---|---|
| Chỉ dùng `isLoggedIn: Boolean` trong Activity/View. | Flash Login, state không phân biệt checking/offline/revoked. | Session state machine typed với một nguồn sự thật. |
| Đọc `logged_in=true` trong SharedPreferences rồi mở Home. | Flag không chứng minh credential/server session còn dùng được. | Bootstrap secure store và policy xác minh phù hợp. |
| Lưu access/refresh token trong Composable `remember` hoặc SwiftUI `@State`. | Lộ secret qua UI lifecycle/debug, mất hoặc rò state. | CredentialStore có bảo vệ, UI chỉ thấy session/account summary. |
| Nhúng OAuth client secret vào APK/IPA. | Có thể bị trích xuất; không phải bí mật với public client. | Authorization Code + PKCE, secret thực giữ ở backend nếu dùng confidential client. |
| Dùng implicit flow trả access token qua URL. | Token lộ trong front channel, không có PKCE code exchange. | Native Authorization Code + PKCE theo RFC 8252/RFC 9700. |
| Dùng WebView tự thu credential của IdP. | Rủi ro phishing/credential capture, SSO/passkey bị hạn chế. | External user-agent/ASWebAuthenticationSession/Custom Tabs SDK phù hợp. |
| Tin OAuth callback chỉ vì scheme đúng. | Scheme collision/authorization code injection. | Verify state, PKCE, registered redirect, issuer và transaction owner. |
| Không tạo state/PKCE mới cho mỗi login. | Flow cũ có thể bị replay/trộn với flow khác. | Random transaction-specific values, TTL và cleanup. |
| Decode ID Token rồi tin `email` mà không xác minh. | Dễ nhận thông tin giả/không phù hợp audience. | OIDC claims/signature/issuer/audience validation và backend verification. |
| Dùng ID Token như Bearer cho mọi API. | Sai audience/protocol. | Dùng access token đúng resource server và scope. |
| Coi popup passkey/biometric đóng thành công là đã đăng nhập backend. | Không có server verification hoặc session hợp lệ. | Backend xác minh assertion/challenge và phát session. |
| Mỗi interceptor tự refresh khi gặp 401. | Refresh storm, rotation replay, token family bị revoke. | Single-flight refresh và atomic replacement. |
| Refresh result cũ được ghi sau khi U-28 login. | Session resurrection, rò dữ liệu U-17. | Generation/account/session family check trước commit. |
| Logout chỉ gọi `navController.navigate("login")`. | Token vẫn tồn tại, request nền còn chạy. | Local invalidation, credential cleanup, revoke/backend policy, cache partition. |
| Logout offline báo “Đã đăng xuất khỏi tất cả thiết bị”. | Không có xác nhận server revoke. | Phân biệt local signout và remote/global session revoke. |
| Xóa mọi ghi chú offline khi user không có mạng. | Mất dữ liệu chưa sync hoặc gây UX sai. | Offline policy và quyền xóa/giữ draft có confirmation. |
| Dùng cache U-17 sau login U-28 vì note ID trùng. | Cross-account data leak. | Account/tenant partitions và owner gate mọi query/result. |
| API 403 tự động logout. | Mất phiên dù chỉ thiếu quyền một resource. | Giữ session, báo thiếu quyền; backend vẫn authorize. |
| Mạng timeout tự xóa refresh token. | User mất session dù server có thể còn chấp nhận. | OfflineUnverified/Retry, phân biệt invalid_grant. |
| Lặp refresh vô hạn sau 401. | Tốn pin/mạng, tăng nguy cơ khóa account/rate limit. | Retry budget, credential version và fail-final. |
| Đưa Bearer token vào query hoặc analytics. | Rò credential qua URL, log, crash report. | Header đúng host, redaction, secure storage. |
| Dùng email làm key duy nhất của tài khoản. | Gộp nhầm identity, đổi email gây trộn cache. | Stable subject + issuer/tenant. |
| Coi local biometric unlock là server permission. | Truy cập tài nguyên chưa được backend cấp quyền. | Tách Locked/Auth/Authorization/Step-up. |
| Worker lấy “current token” của account khác. | Gửi dữ liệu U-17 bằng token U-28. | Operation owner + account-scoped credential/data. |
| Cho rằng iOS Keychain luôn xóa sạch khi uninstall. | Session bootstrap sau reinstall khác dự kiến. | Kiểm thử install/reinstall/restore và chính sách explicit cleanup. |
| `Mutex` hoặc Swift `actor` tự động giải quyết mọi race. | Actor reentrant qua await; logout/refresh/storage write có thể đua. | Generation, identity, CAS/transaction và cancellation owner rõ. |
| Dùng Play Integrity/App Attest thay đăng nhập. | Không xác minh người dùng hoặc quyền dữ liệu. | Integrity chỉ bổ sung tín hiệu rủi ro, không thay auth/authz. |
| Hiển thị lỗi chỉ bằng màn hình đỏ hoặc spinner. | Người dùng không biết chờ, retry hay cần đăng nhập lại. | Thông điệp/role/focus có nghĩa và accessible controls. |

## 26. Checklist trước khi phát hành

### 26.1. Hợp đồng xác thực và backend

- [ ] Đã chọn cơ chế login phù hợp: OAuth/OIDC, passkey, federation, password hoặc kết hợp — không tự sáng chế token protocol.
- [ ] Native OAuth dùng Authorization Code + PKCE `S256`, external user-agent và redirect URI đã đăng ký.
- [ ] `state`, PKCE verifier, OIDC nonce theo flow có owner/TTL, validation trước khi lưu credential.
- [ ] Resource API xác minh access token đúng issuer/audience/scope và authorization theo account/tenant/resource.
- [ ] Backend có policy session expiry, refresh token rotation/sender constraint và replay detection theo chuẩn áp dụng.
- [ ] Có cơ chế server revocation/remote logout theo hợp đồng; app không hứa remote revoke trước khi có xác nhận.
- [ ] Passkey challenge có entropy/TTL và RP verification đầy đủ ở backend khi dùng passkeys.
- [ ] 401/403/invalid_grant/timeout được phân loại, không biến mọi lỗi thành logout.
- [ ] Credential rotation và concurrent requests được kiểm thử với IdP staging.

### 26.2. Client session architecture

- [ ] Không có một Boolean `isLoggedIn` độc lập trong nhiều màn hình làm nguồn sự thật.
- [ ] Có typed SessionState: checking, unauthenticated, signing-in, authenticated, refreshing, offline-unverified, signing-out/locked nếu cần.
- [ ] SessionCoordinator có single-flight refresh và session generation/owner check.
- [ ] Callback login/refresh của session cũ không thể ghi đè session mới sau logout/account switch.
- [ ] CredentialStore có API read/replace/clear và chính sách lưu an toàn.
- [ ] UI không chứa access token, refresh token, mật khẩu hay PKCE verifier.
- [ ] App bootstrap an toàn ở fresh install, restart, process death và reinstall.
- [ ] Session transition không làm mất pending route/draft hợp lệ hoặc bộc lộ dữ liệu cũ.
- [ ] Đã phân biệt account session shared với navigation và form state per-window.

### 26.3. Android

- [ ] Dùng Credential Manager/SDK OAuth được duy trì theo cơ chế login đã chọn; UI không tự parse credential không tin cậy.
- [ ] Callback Activity/deep link được validate và xử lý cả cold/warm start.
- [ ] Token storage dùng cơ chế bảo vệ đúng phiên bản Android, không plaintext SharedPreferences.
- [ ] `StateFlow`/`viewModelScope`/`repeatOnLifecycle` đúng owner; không gọi login trong thân Composable.
- [ ] OkHttp/Retrofit auth layer có refresh coordinator, không vòng lặp interceptor đệ quy.
- [ ] Background workers đọc đúng owner/account và bị chặn sau logout.
- [ ] Test rotation, expired token, Android process death, nhiều Activities và network switching.

### 26.4. iOS/iPadOS

- [ ] Dùng `ASWebAuthenticationSession`/AuthenticationServices phù hợp; session có presentation anchor và lifetime đúng.
- [ ] Passkeys có Associated Domains `webcredentials` và RP verification từ server.
- [ ] Credential lưu Keychain với `kSecAttrAccessible`/backup/synchronization policy có chủ đích.
- [ ] SessionVault/actor cập nhật credential và UI theo generation, không commit callback cũ sau logout.
- [ ] SwiftUI/UIKit chỉ render session state, không gọi token endpoint từ `body`/cell.
- [ ] Multiple window scenes nhận transition logout chung; selected note/focus vẫn per-scene.
- [ ] Test browser SSO, keychain reinstall, Face ID unlock và app background/foreground.

### 26.5. Offline, dữ liệu, quyền riêng tư và UX

- [ ] Có chính sách OfflineUnverified rõ: có cho xem cache, thời hạn, loại dữ liệu và điều kiện khóa máy.
- [ ] Cache/outbox phân vùng theo account/tenant; dữ liệu U-17 không được gửi/hiện dưới U-28.
- [ ] Logout có policy xử lý draft chưa sync và request đã in-flight, không mất dữ liệu im lặng.
- [ ] Pending deep link chỉ chứa typed destination được validate, không phải token trong URL.
- [ ] Login/Logout/Refresh/Offline errors có text dễ hiểu, VoiceOver/TalkBack đọc được và nút retry rõ.
- [ ] Không log access/refresh token, code, OTP, mật khẩu, email nhạy cảm hoặc callback URL nguyên vẹn.
- [ ] Có test user revoke từ thiết bị khác, 403 đúng tài nguyên và remote session expiry.
- [ ] Metrics không chứa credential và không tự trở thành nguồn quyết định Authenticated.

## 27. Câu hỏi vận dụng

**Câu 1.** Vì sao `isLoggedIn=false` không đủ để mô tả việc access token đã hết hạn nhưng thiết bị đang offline? Nên dùng những trạng thái nào?

**Câu 2.** Một app mở màn hình Login trong 300 ms trước khi đọc xong Keychain rồi tự chuyển Home. Vấn đề UX/kỹ thuật là gì và sửa như thế nào?

**Câu 3.** Authentication và authorization khác nhau thế nào? Tại sao U-28 có session hợp lệ vẫn bị từ chối xem ghi chú N-101?

**Câu 4.** OAuth 2.0 có tự cung cấp một ID Token và chuẩn đăng nhập danh tính người dùng đầy đủ không? OIDC bổ sung những gì?

**Câu 5.** Vì sao không nên nhúng client secret vào APK/IPA? Native OAuth nên dùng flow nào và tại sao có PKCE?

**Câu 6.** Điều gì có thể xảy ra nếu một app tự thu mật khẩu IdP trong WebView thay vì dùng external user-agent?

**Câu 7.** Trong Authorization Code + PKCE, `code_verifier` và `code_challenge` liên quan thế nào? Tại sao cần `S256`?

**Câu 8.** Một callback `myapp://callback?code=...` được OS chuyển vào app. Vì sao không thể coi ngay user đã đăng nhập? Cần những validation nào?

**Câu 9.** Mục đích của OAuth `state` và OIDC `nonce` có giống hoàn toàn không? Những giá trị này có được dùng cố định không?

**Câu 10.** Passkey authentication có phải là một access token không? Phía backend cần xác minh gì trước khi tạo session?

**Câu 11.** Face ID mở được màn hình ghi chú local. Điều đó có chứng minh backend token còn hạn và user có quyền xem tất cả note không?

**Câu 12.** Hai API cùng cần refresh token R-1. Nếu IdP dùng rotation, rủi ro nào xuất hiện khi cả hai tự refresh?

**Câu 13.** User logout lúc refresh đang chờ; response mới về sau đó. Làm thế nào để không “hồi sinh phiên”?

**Câu 14.** Một server trả HTTP 403 cho ghi chú N-101. App có nên xóa refresh token và bắt user đăng nhập lại không? Khi nào việc đó có thể khác?

**Câu 15.** HTTP timeout khi refresh có đồng nghĩa IdP đã revoke refresh token không? UI nên phản ánh thế nào?

**Câu 16.** Tại sao xóa token trong Keychain/Keystore-backed storage không đồng nghĩa “đăng xuất khỏi mọi thiết bị”?

**Câu 17.** Logout khi thiết bị offline cần xử lý local UI, refresh token và remote revoke ra sao để không nói sai trạng thái?

**Câu 18.** Vì sao email không phải khóa định danh ổn định khi kết hợp Google, Apple và đăng nhập bằng mật khẩu?

**Câu 19.** Một notification của U-17 mở N-101 khi app đang dùng U-28. Các bước nào cần có trước khi hiển thị dữ liệu?

**Câu 20.** App có hai cửa sổ iPad. User logout ở cửa sổ A. Điều gì phải thay đổi ở B và điều gì phải giữ per-scene?

**Câu 21.** Android WorkManager có outbox U-17, user đã chuyển sang U-28. Tại sao worker không thể chỉ gọi `currentAccessToken()` rồi gửi?

**Câu 22.** Một app dùng `Mutex` cho refresh trên Android hoặc `actor` trên iOS. Có thể khẳng định hoàn toàn tránh race khi storage write/HTTP await và logout xảy ra không?

**Câu 23.** Điều gì khác nhau giữa người dùng logout local và IdP browser SSO logout? Tại sao user có thể login lại mà không nhập mật khẩu?

**Câu 24.** Một hệ thống có thể dùng Play Integrity/App Attest để chứng minh người dùng có quyền với tài liệu cá nhân không?

### Gợi ý tự đối chiếu

1. Không. Hết hạn token + offline là trạng thái chưa xác minh/không có kết nối, không phải chắc người dùng logout. Dùng Checking, Refreshing, OfflineUnverified và Unauthenticated theo kết quả thật.
2. Flash Login gây hiểu nhầm và có thể dẫn tới side effect login không cần thiết. Giữ màn Checking trung tính khi bootstrap; chỉ điều hướng khi đã phân loại session.
3. Auth chứng minh danh tính/phiên; authorization xét quyền với một tài nguyên cụ thể. Backend U-28/N-101 có thể trả 403 dù U-28 đã login.
4. Không. OAuth chủ yếu là ủy quyền; OIDC bổ sung lớp danh tính, ID Token, issuer/claim validation và các endpoint/metadata phù hợp.
5. Native app là public client, secret nhúng có thể trích xuất. Dùng Authorization Code + PKCE S256 để giảm nguy cơ code interception và hỗ trợ session an toàn.
6. App hoặc SDK có khả năng xem credential, gây rủi ro phishing/SSO/passkeys. Dùng Custom Tabs/external user-agent hoặc ASWebAuthenticationSession.
7. App tạo verifier ngẫu nhiên; challenge = Base64URL(SHA256(verifier)). Server yêu cầu verifier khớp challenge; S256 không phơi verifier trong authorize request.
8. URI chỉ là input. Cần xác nhận callback đúng request state/redirect, code+PKCE exchange, token/issuer/audience/nonce theo protocol và account binding.
9. `state` ràng buộc response với authorization request/giảm CSRF; `nonce` gắn ID Token với authentication transaction theo OIDC. Chúng có vai trò khác nhau và phải transaction-specific.
10. Không. Passkey là public-key credential/authenticator; server kiểm tra challenge, RP/origin/signature và policy rồi mới cấp session.
11. Không. Biometric local unlock là điều kiện mở dữ liệu trên thiết bị; backend session và từng quyền cần được kiểm tra riêng.
12. Hai refresh cùng R-1 có thể bị xem là replay, kích hoạt revoke token family. Single-flight/rotation-safe replacement giải quyết.
13. Tăng session generation, clear/lock local trước, cancel request và kiểm tra generation/account/session family trước khi commit callback.
14. Thường không. 403 là thiếu quyền với resource, không nhất thiết session hết hạn. Chỉ logout/re-auth khi backend contract chỉ rõ phiên không hợp lệ.
15. Không. Timeout là thiếu xác nhận; OfflineUnverified/retry với trạng thái đúng. `invalid_grant` xác định khác network failure.
16. Xóa token chỉ tác động local storage; access token ngoài app có thể còn hạn và thiết bị khác có session riêng. Cần server-side revoke/global sessions.
17. Khóa private UI, vô hiệu local credential và background calls theo policy, thông báo server revoke chưa chắc hoàn tất; không giữ Home mở vô hạn đợi mạng.
18. Email có thể đổi, alias/recycle/chưa verify và các issuer có thể trả cùng email. Dùng stable subject gắn issuer/tenant.
19. Parse link, kiểm tra session/owner, authorization backend; không tin notification payload, không lấy cache U-17 dưới U-28.
20. B phải khóa UI riêng tư vì session chung đã logout; selection, scroll, dialog, draft per-scene vẫn được quản lý đúng lifetime, không tự dùng lại token.
21. Outbox có owner U-17; `currentAccessToken` của U-28 là credential sai tài khoản. Worker cần owner binding và session phù hợp, nếu không thì suspend.
22. Không. Mutex/actor chỉ bảo vệ một scope; actor reentrant qua await, storage có thể chia sẻ, logout có thể race. Cần generation, CAS/transaction, cancellation và test.
23. Local logout xóa/khóa session của app; browser IdP có thể giữ SSO cookie. Federated logout cần IdP hỗ trợ và chính sách riêng.
24. Không. Integrity attest có thể bổ sung tín hiệu device/app, **không xác minh danh tính user hoặc quyền với tài nguyên**.

## 28. Tài liệu kỹ thuật và kết luận

### Tiêu chuẩn OAuth/OIDC, WebAuthn

- [IETF RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749)
- [IETF RFC 7636 — PKCE](https://www.rfc-editor.org/rfc/rfc7636)
- [IETF RFC 8252 — OAuth 2.0 for Native Apps](https://www.rfc-editor.org/rfc/rfc8252)
- [IETF RFC 9700 — Best Current Practice for OAuth 2.0 Security (2025)](https://www.rfc-editor.org/rfc/rfc9700)
- [IETF RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009)
- [IETF RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449)
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html)
- [W3C WebAuthn](https://www.w3.org/TR/webauthn-3/)

### Android và Kotlin

- [Android Developers — Credential Manager](https://developer.android.com/identity/credential-manager)
- [Android Developers — Passkeys](https://developer.android.com/identity/passkeys)
- [Android Developers — Credential Manager FAQ](https://developer.android.com/identity/sign-in/credential-manager-faq)
- [Android Developers — Android Keystore](https://developer.android.com/privacy-and-security/keystore)
- [Android Developers — App Architecture](https://developer.android.com/topic/architecture)
- [Android Developers — Lifecycle-aware coroutines](https://developer.android.com/topic/libraries/architecture/coroutines)
- [Android Developers — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager)
- [Kotlin — Mutex](https://kotlinlang.org/api/kotlinx.coroutines/kotlinx-coroutines-core/kotlinx.coroutines.sync/-mutex/)
- [AppAuth for Android — maintained OAuth/OIDC native client reference](https://github.com/openid/AppAuth-Android)

### Apple và Swift

- [Apple Developer — AuthenticationServices](https://developer.apple.com/documentation/authenticationservices)
- [Apple Developer — ASWebAuthenticationSession](https://developer.apple.com/documentation/authenticationservices/aswebauthenticationsession)
- [Apple Developer — Supporting passkeys](https://developer.apple.com/documentation/authenticationservices/supporting-passkeys)
- [Apple Developer — ASAuthorizationController](https://developer.apple.com/documentation/authenticationservices/asauthorizationcontroller)
- [Apple Developer — Keychain Services](https://developer.apple.com/documentation/security/keychain-services)
- [Apple Developer — LocalAuthentication](https://developer.apple.com/documentation/localauthentication)
- [Apple Developer — Swift concurrency](https://developer.apple.com/documentation/swift/concurrency)
- [Apple Developer — URLSession](https://developer.apple.com/documentation/foundation/urlsession)
- [Apple Developer — BackgroundTasks](https://developer.apple.com/documentation/backgroundtasks)
- [AppAuth for iOS — OAuth/OIDC client reference](https://github.com/openid/AppAuth-iOS)

### Ghi chú triển khai

- **Phiên bản:** OAuth 2.0 Security BCP RFC 9700 được công bố tháng 1/2025, cập nhật các thực hành bảo mật so với một số luồng OAuth cũ. Tài liệu Android/iOS/SDK và các yêu cầu credential provider có thể thay đổi; khi phát hành, đối chiếu API availability, các bản cập nhật thư viện và hợp đồng IdP thực.
- **Các đoạn Kotlin/Swift là skeleton học tập:** cần bổ sung Gradle/SPM dependencies, import, token validation, storage implementation, DI, concurrency isolation, error mapping, logout coordinator, account partition và kiểm thử backend/SDK. Những comment nêu các giới hạn chưa được triển khai — không được coi là một giải pháp an toàn hoàn chỉnh chỉ vì đã có `Mutex` hoặc `actor`.
- **Dữ liệu giả định:** domain `example.org`, account IDs, token strings, URLs và ghi chú đều do bài tạo để minh họa, không được dùng như credential thực.
- **Phạm vi STEP 4:** nội dung phục vụ học về thiết kế luồng đăng nhập/đăng xuất và trạng thái chưa xác thực; chưa chạy vòng Content QA, security audit hay phát hành sản phẩm.

**Kết luận:** một luồng đăng nhập tốt không bắt đầu và kết thúc ở nút **Đăng nhập**. Ứng dụng cần một **SessionCoordinator có trạng thái rõ**, biết phân biệt “đang kiểm tra”, “chưa xác thực”, “đã xác thực”, “đang refresh”, “không xác minh được khi offline” và “đã đăng xuất”. OAuth/OIDC native phải dùng flow bảo mật phù hợp như Authorization Code + PKCE; passkey và local biometric unlock có vai trò riêng, không thay backend authorization. Access/refresh token được giữ ngoài UI trong storage bảo vệ; refresh cần single-flight và chống callback lỗi thời; logout phải khóa dữ liệu local ngay, còn thu hồi phiên server theo contract. Khi các nguyên tắc này được nối với deep link, cache offline, background tasks, multiwindow và kiểm thử race/account switching, ứng dụng Android/iOS mới có thể duy trì danh tính người dùng một cách nhất quán, đáng tin cậy và an toàn.
