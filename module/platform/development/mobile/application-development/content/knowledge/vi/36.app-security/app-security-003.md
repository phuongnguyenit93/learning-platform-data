# Tránh nhúng secret có giá trị lâu dài trong ứng dụng phân phối

> **Chương:** Bảo mật ứng dụng  
> **Học phần:** MOBILE_APPLICATION_DEVELOPMENT — thiết kế, kiểm thử và phát hành ứng dụng di động Android/iOS, sử dụng SDK gốc, quản lý vòng đời, phiên, quyền truy cập, lưu trữ ngoại tuyến và tác vụ nền, đồng thời cân nhắc lựa chọn đa nền tảng.  
> **Mục tiêu:** Xác định dữ liệu xác thực nào **không thể đặt an toàn trong APK/AAB/IPA hoặc tài nguyên mà ứng dụng tải về**, đưa bí mật dài hạn về nơi kiểm soát được ở backend, và cấp cho client chỉ những năng lực ngắn hạn/đúng phạm vi.  
> **Giới hạn:** Mã là ví dụ cấu trúc cần điều chỉnh cho SDK, hệ thống xác thực và chính sách hiện hành. **Không có APK/IPA thật bị phân tích, secret nào được thu thập, backend nào được triển khai, hay kiểm thử trên thiết bị nào đã chạy** trong lượt soạn. Một test case dự kiến không được gọi là PASS khi chưa có kết quả thực.

**Tình huống dẫn nhập:** Ứng dụng FieldNotes cho kỹ thuật viên đăng nhập, xem biên bản và gửi ảnh lên dịch vụ lưu trữ. Một bản thử nghiệm nhúng **khóa quản trị storage dài hạn** trong cấu hình build, dùng trực tiếp từ điện thoại để tạo đường dẫn upload. Trên thiết bị thử, upload thành công. Nhưng khi APK/IPA được phân phối, mọi người nhận bản cài đều có thể sao chép code, resource, chuỗi cấu hình hoặc quan sát lời gọi lúc chạy. **Secret không còn bí mật chỉ vì đã biên dịch thành app.** Kẻ có bản cài không cần đánh cắp mật khẩu người dùng để sao chép khóa dịch vụ và tạo request ngoài ý định. Hệ quả có thể là truy cập dữ liệu của các tài khoản khác, chi phí cloud, phá dữ liệu hoặc khó thu hồi vì một secret đang nằm trong nhiều phiên bản đã phát hành.

Giải pháp đúng không phải chia khóa thành nhiều chuỗi, base64, đưa vào Native C++ hay mã hóa bằng một khóa khác cũng nằm trong app. **Ứng dụng phân phối là một public client theo ranh giới tin cậy của backend.** Client nên xác thực danh tính người dùng và yêu cầu backend cấp **ủy quyền hạn hẹp, ngắn hạn, gắn đối tượng/phiên**, trong khi khóa có quyền cấp phát hoặc quản trị tài nguyên ở server hoặc hệ quản lý secret. Học phần này hướng dẫn phân biệt **public configuration, client credentials, user tokens, device keys và server credentials**, rồi kiểm thử rằng từng loại được đặt đúng nơi.

## Mục tiêu học tập

Sau bài, người học có thể:

1. Giải thích vì sao APK/AAB/IPA, Assets, plist, Gradle BuildConfig, native library, JS/Dart bundle và remote config đều **không phải kho chứa secret dài hạn**.
2. Phân loại **public API identifier, restricted API key, OAuth public client ID, backend API secret, signing private key, access/refresh token, device-bound private key** theo chủ thể sở hữu và vòng đời.
3. Phân tích attacker model khi kẻ tấn công có bản cài, có thể quan sát app trên thiết bị họ sở hữu, sửa request và tự gọi API; không lấy obfuscation/certificate pinning làm ranh giới ủy quyền.
4. Thiết kế **OAuth 2.0/OIDC Authorization Code + PKCE** cho mobile public clients, bao gồm `state`, `nonce`, redirect URI, verifier và xử lý token đúng.
5. Giữ **service account keys, storage admin credentials, APNs private key, FCM server credentials, payment provider signing secret** ngoài bản cài, được lưu/luân chuyển qua backend secret manager.
6. Sử dụng **short-lived scoped credentials, signed upload/download URLs, backend mediation, user authorization và server-side policy enforcement** để thay cho khóa quyền rộng.
7. Hiểu vai trò thực tế của **Android Keystore**, **iOS Keychain/Secure Enclave**, token refresh rotation, proof-of-possession và cách giới hạn thiệt hại nếu thiết bị bị xâm phạm.
8. Biết vì sao **Play Integrity** và **App Attest** chỉ là tín hiệu tăng độ tin cậy, không làm một secret nằm trong app trở thành bí mật.
9. Thiết kế pipeline build/release, secret scanning, log redaction, quyền CI/CD và quy trình **thu hồi/luân chuyển khóa đã lộ**.
10. Viết ma trận kiểm thử, thực hành FieldNotes và báo cáo bằng chứng phòng thủ mà **không xuất bản credential thật**.

## 1. Ranh giới tin cậy: bản cài được phân phối không phải server

### 1.1. Định nghĩa “secret có giá trị lâu dài”

Trong bài này, secret dài hạn là **giá trị bí mật có quyền truy cập hoặc ký thay mặt hệ thống, còn hiệu lực đủ lâu và/hoặc có phạm vi đủ rộng để lạm dụng đáng kể nếu bị sao chép**. Ví dụ:

- Khóa API server cấp quyền tạo/xóa dữ liệu cho nhiều người dùng.
- Service account JSON private key, cloud storage access key/secret.
- OAuth **confidential-client secret**, được thiết kế chỉ cho client có khả năng giữ kín.
- Khóa riêng ký JWT, webhook, license hoặc APNs provider token.
- Mật khẩu DB, credential Redis, khóa truy cập thanh toán phía server.
- Token quản trị, personal access token dùng triển khai hoặc CI.

**Không phải mọi chuỗi có chữ “key” đều là secret.** Public OAuth `client_id`, application ID, project number hay thông tin endpoint thường là danh tính/cấu hình công khai; vẫn cần kiểm chính sách API và không coi việc biết identifier là bằng chứng được phép truy cập.

### 1.2. Một ứng dụng đã cài có thể bị kiểm tra

~~~text
APK/AAB/IPA or app installation
  -> manifest, assets, resources, plist, JS/Dart/native binaries
  -> compile-time constants, symbols, config files and libraries
  -> runtime calls/arguments/headers in an instrumented environment
  -> reproduction of permitted client protocol outside the UI
~~~

Đây là **mô hình khả năng**, không mô tả thao tác xâm nhập sản phẩm nào. Cách đóng gói, symbol stripping, minification và OS sandbox tăng khó khăn cho một số kỹ thuật, nhưng không cung cấp tính bí mật mật mã khi kẻ tấn công **sở hữu bản app hoặc thiết bị chạy app**.

### 1.3. Các vùng lưu trữ có độ tin cậy khác nhau

| Nơi đặt giá trị | Ai có thể tiếp cận theo attacker model | Có phù hợp secret server dài hạn? |
| --- | --- | --- |
| APK/AAB/IPA, res/raw, assets, plist | Người có bản phân phối và công cụ phân tích | **Không** |
| Android BuildConfig/manifestPlaceholders | Người có bản được build từ các giá trị đó | **Không** |
| iOS xcconfig/Info.plist/string literal | Người có IPA/app và runtime instrumentation | **Không** |
| Flutter `--dart-define`, assets | Người có bundle runtime | **Không** |
| React Native JS bundle, env baked at build | Người có JS bundle và app | **Không** |
| JNI/C++/NDK/Swift compiled constant | Người phân tích binary/runtime | **Không** |
| Remote config gửi về client | Người có quyền chạy client và nhận response | **Không** |
| Android Keystore/iOS Keychain | App/OS kiểm soát tốt hơn at-rest; còn rủi ro runtime/thiết bị | **Không** dùng để “cất hộ” secret quản trị chung |
| Backend vault/KMS/secret manager | Chỉ workload/nhân sự được ủy quyền qua IAM, audit | **Có**, nếu vận hành đúng |

**Keychain/Keystore bảo vệ secret thuộc một người dùng hoặc một thiết bị**, không biến cùng một khóa quản trị được phân phối đến triệu thiết bị thành khóa server “an toàn”.

### 1.4. Sơ đồ đúng sai về quyền

~~~mermaid
flowchart LR
    subgraph Bad["Sai: quyền rộng ở client"]
      MOB1["Installed mobile app"] -->|"Embedded admin key"| STORE1["Cloud object storage / admin API"]
    end
    subgraph Good["Đúng: server giữ quyền cấp phát"]
      MOB2["Installed mobile app"] -->|"User-scoped token"| API["Authenticated backend"]
      API -->|"IAM role / managed credential"| STORE2["Cloud object storage"]
      API -->|"Scoped temporary capability"| MOB2
      MOB2 -->|"Object-specific upload"| STORE2
    end
~~~

Trong nhánh đúng, backend **phải kiểm quyền người dùng đối với đối tượng**, không chỉ xác minh token có chữ ký hợp lệ. URL có chữ ký hoặc token tạm thời vẫn có thể bị sao chép trong thời hạn còn hiệu lực; giới hạn phạm vi, TTL và bảo vệ log vẫn quan trọng.

### 1.5. Threat actor là ai?

Phân biệt:

1. **Người dùng bình thường** sở hữu app và tài khoản hợp lệ, nhưng không được truy cập dữ liệu người khác.
2. **Đối tượng có file phân phối** có thể kiểm tra binary, không cần tài khoản thật.
3. **Đối tượng có thiết bị bị can thiệp** có thể xem runtime state, hook lời gọi, thay đổi input và quan sát tokens đang sử dụng.
4. **Người có quyền vào CI/log/repo** có thể nhìn build artifacts, env variables, crash attachments hoặc history nếu cấu hình sai.
5. **Backend compromised** là một rủi ro khác, cần IAM/monitoring/segmentation; không được giải quyết chỉ bằng mobile app hardening.

Nguyên tắc: server phải **không bao giờ tin rằng request là hợp lệ chỉ vì nó trông giống do app chính hãng gửi**.

### 1.6. Obfuscation và pinning giải quyết vấn đề khác

R8/ProGuard, Swift symbol stripping, Flutter obfuscation hoặc native-code wrapping có thể gây khó khăn cho phân tích tĩnh. TLS/certificate pinning có thể chống một số kịch bản đánh chặn truyền tin (và tạo rủi ro vận hành nếu quản lý sai), nhưng **không làm app binary thành nơi giữ secret server dài hạn**. Một client hợp lệ vẫn phải dùng secret ở đâu đó trong runtime nếu nó cần gửi secret, và thiết bị do attacker kiểm soát có thể quan sát hành vi.

### 1.7. Kịch bản lỗi cốt lõi

~~~text
Secret S (global storage-admin credential)
embedded in build v1.4 for every installed device.
An attacker copies S from their own installation.
The server accepts S alone, with no user authorization.
Attacker can operate outside FieldNotes UI.
Removing S from version v1.5 does not invalidate v1.4 or S.
~~~

Phải **revoke/rotate S tại nhà cung cấp** và chuyển quyền rộng về backend. Chỉ phát hành bản v1.5 đã xóa S không khắc phục các bản đã phát hành và credential đã lộ.

## 2. Phân loại “key”, “token” và chủ sở hữu

### 2.1. Bảng phân loại theo trách nhiệm

| Giá trị | Có phải secret dài hạn? | Chủ sở hữu lý tưởng | Chính sách |
| --- | --- | --- | --- |
| OAuth public `client_id` | Không | Mobile app + identity provider | Công khai, không dùng một mình để cấp quyền. |
| Client `redirect_uri` | Không | Mobile app/IdP | Exact matching và chống callback hijack theo chuẩn. |
| OIDC issuer/JWKS URL | Không | Cấu hình công khai | Kiểm issuer/audience/chữ ký. |
| Maps/browser API key có application restrictions | Thường là public/restricted identifier | Client nếu dịch vụ thiết kế cho public app | Hạn chế package/bundle/signing cert/API/quota theo provider; vẫn có abuse risk. |
| Service account private key | **Có** | Server workload/KMS | Không đưa vào app; IAM tối thiểu, rotate. |
| OAuth confidential-client secret | **Có** | Backend confidential client | Không dùng mobile app để giữ. |
| APNs provider auth private key | **Có** | Push provider backend | Không nằm trong IPA. |
| FCM send/service credentials | **Có** | Trusted backend | Không nằm trong APK. |
| Payment webhook signature secret | **Có** | Payment backend | Verify webhook trên server. |
| Mobile access token | Credential có giá trị như **bearer** trong TTL | Phiên người dùng trên thiết bị | Ngắn hạn, scoped, không log; bảo vệ at rest/in memory. |
| Mobile refresh token | Credential có giá trị cao, thường sống lâu hơn | User/device session và Identity Provider | Rotate/revoke/reuse detection; lưu an toàn theo OS. |
| Device-generated private key | Bí mật của **thiết bị/app instance** | Android Keystore/iOS secure storage khi hỗ trợ | Không export nếu có thể, dùng proof-of-possession; revoke enrollment. |
| Signed upload URL | Capability mang quyền trong TTL | Backend cấp; client dùng tạm | Giới hạn object/method/TTL/headers, không log hoặc persist lâu. |

Không phân loại một `API_KEY` chỉ dựa tên biến. Phải xem **service chấp nhận giá trị đó để làm gì, quyền rộng thế nào, có thể bind với app và user không**.

### 2.2. API key public vẫn có thể bị lạm dụng

Một số SDK cho Maps/Analytics dùng key được thiết kế nằm trong app. Đúng cách không phải giả key đó “không ai trích ra được”, mà là:

- Chỉ bật APIs cần thiết.
- Hạn chế package name/bundle ID và certificate fingerprint theo cơ chế provider.
- Đặt quota/budget/rate alerts.
- Không cho key public gọi **admin server APIs**.
- Theo dõi khả năng bypass application restrictions theo threat model.
- Không đặt secret tài khoản dịch vụ chung lẫn public SDK config.

Nếu provider **không hỗ trợ** giới hạn đáng tin cho client-side key có giá trị rộng, chuyển request qua backend hoặc thay thiết kế API.

### 2.3. Client ID không xác minh danh tính ứng dụng

OAuth `client_id` là **định danh** của ứng dụng, không phải chứng cứ rằng request đến từ một binary không bị sửa. Bất kỳ người nào cũng có thể biết ID. Bên cấp token phải áp các bảo vệ phù hợp public clients như **PKCE, redirect URI matching, state/nonce**, server còn kiểm token và quyền đối tượng.

### 2.4. Bearer token có “khả năng” trong thời hạn hiệu lực

Một access token ngắn hạn vẫn là credential: ai có token hợp lệ có thể hành động trong phạm vi của nó, trừ khi có sender constraint/proof-of-possession. Các giảm thiểu:

- TTL ngắn, scopes/audience tối thiểu.
- Không đặt token vào URL hoặc analytics.
- Bảo vệ vận chuyển TLS và storage theo OS.
- Revocation/session termination theo sản phẩm.
- Không dùng token account A sau khi chuyển sang B.

**Ngắn hạn không đồng nghĩa vô hại**, chỉ giảm cửa sổ và phạm vi thiệt hại.

### 2.5. Refresh token cần chính sách chặt hơn access token

Refresh token có thể tiếp tục lấy access tokens, nên cần **rotation**, phát hiện token reuse khi IdP hỗ trợ, revoke on logout/device loss và phân tách mỗi device/session. Không gửi refresh token cho mọi microservice: mobile trao đổi tại token endpoint/identity boundary, backend application dùng access token hoặc session phù hợp.

### 2.6. “Không nhúng secret” không đồng nghĩa “không lưu gì”

Ứng dụng vẫn cần lưu user/session credentials, nhưng đó là **credential giới hạn cho user/device**, không phải một shared backend master key. Đặt đúng storage và lifetime; không coi local Keychain/Keystore là giải pháp bảo mật toàn bộ cho việc cấp quyền ở server.

### 2.7. Phân biệt cryptographic keys cho app signing

Android app signing keystore/Play App Signing upload key, Apple distribution signing certificates/private keys và provisioning credentials thuộc **quy trình ký/phát hành**, không nên nhúng vào app. Phải giữ trong CI secret manager/managed signing infrastructure, cấp quyền tối thiểu, có rotation/recovery plan; **khóa public certificate có thể được gói vào app để kiểm danh tính**, nhưng private signing key không.

### 2.8. Có giá trị không nhạy cảm nhưng vẫn cần toàn vẹn

Backend base URL, feature flag hoặc project number không phải secret, nhưng nếu bị thay đổi trái phép có thể dẫn tới API giả mạo hoặc môi trường sai. Sử dụng TLS, chính sách remote-config và xác thực endpoint, không nhầm **confidentiality** với **integrity**. Server không tin cấu hình client làm đầu vào quyết định quyền.

## 3. Nơi secret thường bị nhúng nhầm trong Android và iOS

### 3.1. Android Gradle/BuildConfig không phải “kho bí mật”

~~~kotlin
// ANTI-PATTERN: deliberately fake placeholder.
android {
    defaultConfig {
        buildConfigField(
            "String",
            "STORAGE_ADMIN_SECRET",
            "\"<DO_NOT_EMBED>\""
        )
    }
}
~~~

Giá trị buildConfig được **đưa vào code app** và có thể bị quan sát khi phân phối. Việc nạp secret từ CI environment để thay placeholder **không thay đổi tính chất**: khi đưa vào APK, nó đã được phát cho mọi người.

### 3.2. Android manifest/assets/resource/native libs

Những vị trí không phù hợp cho secret dài hạn:

~~~text
app/src/main/assets/config.json
res/values/strings.xml
AndroidManifest.xml meta-data
resources.arsc
BuildConfig fields
Kotlin/Java source strings
NDK .so static data / encrypted constants
Dynamic Feature modules once delivered to device
~~~

Manifest placeholders, resource shrinking, R8 hay obfuscation **không tạo ranh giới mật mã**. Secret được giải mã ở runtime bằng khóa nằm trong cùng app vẫn có thể bị quan sát.

### 3.3. iOS Info.plist, xcconfig và Swift constants

~~~swift
// ANTI-PATTERN. A built IPA is inspectable.
enum ClientSecrets {
    static let privilegedBackendKey = "<DO_NOT_EMBED>"
}
~~~

`Info.plist`, embedded frameworks, asset catalogs, compile flags và strings trong Mach-O đều phải xem là phân phối. Các `.xcconfig` không tự bí mật nếu giá trị xuất hiện trong binary/app bundle; `.gitignore` chỉ ngăn commit một file, **không ngăn giá trị đã embed vào IPA**.

### 3.4. Flutter/React Native/KMP cũng có cùng vấn đề

~~~text
Flutter --dart-define / const String.fromEnvironment:
  compiled into client app; not a server secret vault.

React Native EXPO_PUBLIC_* / env-to-bundle:
  exposed to distributed JS/native bundle.

KMP shared constants / generated BuildKonfig / resources:
  compiled for each distributed target.

Native plugin C++/Swift/Objective-C:
  still shipped on the user's device.
~~~

Các tên cơ chế là ví dụ, không kết luận mọi biến môi trường ở **máy build** đều bị lộ. Chỉ những giá trị **được xuất vào artifact/runtime client** mới thuộc ranh giới công khai; secret CI thuần không đưa vào app vẫn có thể được giữ kín nếu pipeline an toàn.

### 3.5. Remote config không làm secret an toàn

Nếu app lấy admin key từ endpoint remote sau khi khởi động, client phải nhận được key để dùng; người điều khiển app có thể quan sát response hoặc quá trình sử dụng. Chuyển secret từ binary sang remote config **chỉ thay điểm lộ**, không thay attacker model.

### 3.6. Mã hóa static secret bằng khóa cũng embedded

~~~text
encryptedSharedServiceKey in assets
decryptKey in native library
app decrypts and sends service key
~~~

Nếu app có thể tự giải mã không cần secret ngoài mà attacker không có, thì attacker có thể học cách app giải mã hoặc quan sát secret sau khi được giải mã. **Base64, XOR, ghép chuỗi, mã hóa với embedded key, split across modules** không phải secret management.

### 3.7. Bản debug, staging và production đều phải phân loại

Một key “chỉ staging” vẫn có thể nguy hiểm nếu staging có dữ liệu thật, quyền rộng hoặc hệ thống chung. Không nhúng staging service account credential vào internal builds chỉ vì chưa lên store. Tách environment, synthetic data, IAM/quota và CI policy; kiểm mọi build flavor/scheme trước release.

### 3.8. Không copy secret từ mẫu SDK

Nhiều SDK quickstart minh họa `apiKey = "..." ` nhưng giá trị có thể là public client key, server secret hoặc placeholder. Khi đọc tài liệu, xác định chính xác **SDK dành cho mobile/public client hay server/confidential client**. Không copy server SDK credential vào mobile code để “demo nhanh”; tạo backend relay/test sandbox thay thế.

## 4. Kiến trúc thay thế: backend mediation và least privilege

### 4.1. Thiết kế ranh giới server/client

~~~mermaid
sequenceDiagram
    participant User as User
    participant App as Android/iOS public client
    participant IdP as Identity provider
    participant API as FieldNotes backend
    participant Vault as Secret manager / workload identity
    participant Storage as Object storage

    User->>App: Log in
    App->>IdP: Authorization Code + PKCE
    IdP-->>App: User-scoped tokens
    App->>API: Authenticated upload intent for R-101
    API->>API: Verify token + user/report ACL + quotas
    API->>Vault: Obtain server-side scoped signing capability
    Vault-->>API: Managed credential (never sent to App)
    API-->>App: Short-lived object-specific upload capability
    App->>Storage: Upload permitted object
    Storage-->>App: Transport response
    App->>API: Finalize using operationId
    API->>Storage: Verify uploaded object and metadata
    API-->>App: Verified server receipt
~~~

Đây là **sơ đồ logic**, không định sẵn hãng cloud hay một provider có thể tạo URL theo cách tương tự. Với những API không hỗ trợ signed upload, **backend proxy** là lựa chọn khác; không đưa admin key xuống mobile vì SDK bắt dùng secret.

### 4.2. Backend chỉ được cấp quyền cần thiết

Nếu API chỉ cần tạo ảnh chứng cứ:

- Workload identity của API được phép tạo upload capability cho một bucket/prefix đã định.
- Không cấp quyền xóa toàn bộ bucket hoặc đọc dữ liệu mọi tenant nếu không cần.
- Policy server kiểm **user, tenant, report, trạng thái report, quota, media type, max bytes**.
- Capability chỉ áp dụng **một object, một method, TTL ngắn**, và có ràng buộc headers/content khi provider hỗ trợ.
- Sau upload, API **xác minh object thực sự tồn tại và hợp lệ**, rồi mới đánh dấu biên bản hoàn tất.

Nếu backend bị chiếm, IAM nhỏ giúp giảm blast radius nhưng không loại trừ mọi thiệt hại. Cần audit và quyền revoke/rotate riêng.

### 4.3. Khi nào proxy toàn bộ dữ liệu qua backend?

**Backend relay/proxy** có thể là lựa chọn tốt nếu cần kiểm nội dung ngay khi nhận, quét malware, masking, rate limiting sâu hoặc provider không hỗ trợ scoped temporary upload. Tradeoffs gồm bandwidth/latency/chi phí server. **Direct-to-storage signed URL** tiết kiệm hop qua API, nhưng làm client mang capability tạm thời và cần finalize/validation chặt. Đánh giá theo rủi ro và yêu cầu nghiệp vụ, không có thiết kế luôn nhanh/an toàn nhất.

### 4.4. Khái niệm capability ngắn hạn

Một capability tạm thời có thể là signed URL, scoped access token hay STS credentials. **Scope và TTL** là hai ràng buộc độc lập:

~~~text
Scope: PUT only, exactly one object key, content-type/size when supported.
TTL: expires after a short interval such as 180 seconds.
Owner: operationId OP-17 + report R-101 under account A.
Recipient: client may use only for the intended upload.
Revoke: provider-specific; expiry cannot always be accelerated.
~~~

Không hứa signed URL hỗ trợ mọi giới hạn trong mọi cloud. Có giới hạn phải thực hiện **sau upload trong finalize** hoặc ở API/proxy, đặc biệt content size, MIME sniffing và content validation.

### 4.5. “Một link có chữ ký” vẫn là bearer secret

Người nào có full signed URL thường có thể gửi request đến object đó trong TTL, nên:

- Không log URL có query signature.
- Không gửi URL qua analytics/crash telemetry.
- Không đưa vào push notification hoặc deep link công khai.
- Dùng HTTPS và TTL ngắn.
- Không persist signed URL trong durable outbox; persist **operation ID/object intent** rồi xin capability mới khi cần.
- Không nhầm TTL hết hạn với tự động xóa object đã upload.

Nếu URL bị lộ, khả năng revoke sớm tùy provider/thiết kế; một số signed URLs không có cơ chế revoke từng URL cho đến khi expiry/credential changes.

### 4.6. Một backend vẫn phải xác thực người dùng

Không bảo vệ endpoint cấp URL chỉ bằng app API key, User-Agent hoặc header `X-App-Version`. Server:

1. Xác minh bearer token/session theo issuer, audience, expiry và signature/opaque introspection contract.
2. Lấy actor từ token/session đáng tin; không tin `userId` do JSON body tự khai.
3. Kiểm actor được sửa report R-101 và quota/media policy.
4. Tạo server-generated object key không cho ghi đè cross-tenant.
5. Gắn `operationId`, version và expiry, audit bằng ID không chứa secret.
6. Trả capability giới hạn; chỉ finalize khi object verified.

### 4.7. Tenant isolation không tự có từ JWT hợp lệ

Một JWT hợp lệ chỉ xác minh một số claims, **không chứng minh user A được sửa bất kỳ reportId nào**. Lỗ hổng IDOR/BOLA xảy ra khi endpoint dùng `reportId` mà không kiểm owner. Test API bằng token A/B, kể cả khi app UI không hiển thị report B.

### 4.8. Server identity không nhất thiết cần file private key

Trên cloud, ưu tiên **workload identity, IAM roles, managed identities, federated tokens** nếu provider hỗ trợ để backend gọi service mà không phải tải một private key file dài hạn. Nếu bắt buộc có secret, giữ trong secret manager/vault/KMS, phân quyền, audit và rotation. **Secret manager không được trả master key cho mobile**; đó chỉ là thay cửa phát tán.

### 4.9. Thiết kế khi backend offline

Mobile lưu nháp D-17 và outbox OP-17 bền; không cần giữ sẵn capability nhiều ngày để “offline upload”. Khi online:

~~~text
Local draft saved, OP-17 PENDING.
Network returns and user session valid.
Client asks backend for fresh scoped upload permission.
Client uploads, verifies server receipt, marks operation ACKED.
If credential expired: obtain a fresh capability after auth.
~~~

Không bảo đảm request có thể hoàn thành offline chỉ bằng cách embed cloud admin key: lưu nháp offline và sync có xác thực khi kết nối là hai bài toán khác.

## 5. OAuth 2.0/OIDC trên mobile public client: Authorization Code + PKCE

### 5.1. Public client không giữ `client_secret`

Ứng dụng di động có thể lưu `client_id` để nhận diện client với identity provider, nhưng không có khả năng giữ kín **một shared OAuth client secret** trong binary. Đối với authorization code flow, triển khai **PKCE (Proof Key for Code Exchange)** giúp ràng buộc authorization code với một verifier sinh trên client tại phiên đăng nhập. Theo IdP/SDK, phải tuân thủ các yêu cầu bổ sung (OIDC state/nonce, exact redirects, token validation).

### 5.2. Luồng đăng nhập chuẩn ở mức khái niệm

~~~mermaid
sequenceDiagram
    participant App as Mobile public client
    participant Browser as System browser / auth session
    participant IdP as Authorization server
    App->>App: Generate random verifier, state, nonce
    App->>App: challenge = BASE64URL(SHA256(verifier))
    App->>Browser: Authorization request + challenge (S256), state
    Browser->>IdP: Authenticate user
    IdP-->>App: Authorization code + returned state
    App->>App: Verify state and redirect context
    App->>IdP: Exchange code + verifier + client_id
    IdP-->>App: Scoped tokens after code/verifier validation
    App->>App: Validate expected identity/session claims as required
~~~

`code_verifier` phải được sinh bằng CSPRNG cho **mỗi authorization transaction** và giữ riêng cho transaction đó; không hardcode verifier vào source hay dùng lại cùng verifier cho mọi user.

### 5.3. PKCE không thay `state`, `nonce` và redirects

- **PKCE:** bảo vệ code exchange trước một số kịch bản code interception, không xác minh ứng dụng là binary nguyên gốc.
- **state:** liên kết authorization response với yêu cầu login đã bắt đầu, giảm login CSRF/mix-up khi triển khai đúng.
- **OIDC nonce:** liên kết ID token với authentication request trong luồng yêu cầu, kiểm theo SDK/IdP.
- **Redirect URI:** phải đăng ký và match chính xác; ưu tiên claimed HTTPS App Links/Universal Links hoặc redirect mechanism theo profile/IdP, xem rủi ro custom scheme collisions.
- **System browser/session:** dùng ASWebAuthenticationSession, Android browser/Custom Tabs hoặc thư viện chuẩn; không nhúng mật khẩu vào WebView tự chế.
- **Token validation:** server API xác minh issuer/audience/signature/expiry; client có nhiệm vụ phù hợp với ID token/session; không tin claims chưa kiểm.

### 5.4. Kotlin ví dụ sinh verifier/challenge

~~~kotlin
import java.security.MessageDigest
import java.security.SecureRandom
import android.util.Base64

data class PkcePair(
    val verifier: String,
    val challenge: String
)

fun newPkcePair(): PkcePair {
    val randomBytes = ByteArray(32)
    SecureRandom().nextBytes(randomBytes)
    val verifier = Base64.encodeToString(
        randomBytes,
        Base64.URL_SAFE or Base64.NO_WRAP or Base64.NO_PADDING
    )
    val sha256 = MessageDigest.getInstance("SHA-256")
        .digest(verifier.toByteArray(Charsets.US_ASCII))
    val challenge = Base64.encodeToString(
        sha256,
        Base64.URL_SAFE or Base64.NO_WRAP or Base64.NO_PADDING
    )
    return PkcePair(verifier, challenge)
}
~~~

32 random bytes tạo verifier base64url 43 ký tự thuộc phạm vi RFC 7636; `S256` được dùng thay `plain`. **Chưa build/test**: cần error handling, giữ verifier trong state transaction an toàn, sinh `state`/OIDC `nonce` riêng bằng random, dùng thư viện OAuth/OIDC được bảo trì (ví dụ AppAuth) thay vì tự xây toàn bộ flow.

### 5.5. Swift ví dụ sinh challenge

~~~swift
import Foundation
import CryptoKit
import Security

enum PkceError: Error { case randomFailure }

func base64url(_ bytes: Data) -> String {
    bytes.base64EncodedString()
        .replacingOccurrences(of: "+", with: "-")
        .replacingOccurrences(of: "/", with: "_")
        .replacingOccurrences(of: "=", with: "")
}

func newPkcePair() throws -> (verifier: String, challenge: String) {
    var random = [UInt8](repeating: 0, count: 32)
    guard SecRandomCopyBytes(
        kSecRandomDefault, random.count, &random
    ) == errSecSuccess else {
        throw PkceError.randomFailure
    }
    let verifier = base64url(Data(random))
    let hash = SHA256.hash(data: Data(verifier.utf8))
    let challenge = base64url(Data(hash))
    return (verifier, challenge)
}
~~~

Đây là **mẫu khái niệm chưa compile/test**; API availability/CryptoKit/deployment, Session APIs, transaction persistence và login cancel cần bổ sung. Không đưa `verifier`, code hay token vào console log; dùng thư viện auth/OIDC phù hợp để giảm sai sót.

### 5.6. `client_secret` trong request từ app là sai ranh giới

~~~text
POST /token
grant_type=authorization_code
client_id=public-mobile-client-id
code=<one-time-code>
code_verifier=<per-transaction-verifier>
redirect_uri=<exact-registered-redirect>
~~~

Ví dụ **cố ý không có** `client_secret`. Không copy mẫu này vào production mà thiếu TLS, state/nonce, code expiration, error handling, redirect validation và provider-specific token endpoint rules.

### 5.7. Browser callback và account confusion

Khi user A đang login nhưng app nhận redirect của transaction khác, phải so `state` với state đang pending và kiểm issuer/redirect/context. Hủy transaction cũ khi đổi account; không kết hợp `code` của một phiên với `verifier` của phiên khác. App Links/Universal Links có yêu cầu domain association, môi trường dev/staging/prod phân tách redirects.

### 5.8. Không tự quyết định auth flow bằng cách cài client secret “để cho nhanh”

Nếu IdP chỉ cung cấp confidential-client flow, đừng sao chép secret vào mobile. Dùng **backend-for-frontend/confidential server** phù hợp hoặc cấu hình mobile public client chính thức, tùy kiến trúc và OAuth best current practice.

### 5.9. PKCE không thay backend authorization

Sau khi token được phát, API vẫn phải kiểm actor có quyền trên R-101, TTL/audience/scopes, account ownership và version. Một token hợp lệ không được dùng như master key để tải mọi report.

## 6. Quản lý phiên và credential ngắn hạn trên thiết bị

### 6.1. Vì sao token có thể lưu nhưng khóa quản trị thì không?

Một app phải dùng **user access/refresh tokens** để duy trì phiên. Chúng được phát **sau authentication, gắn user/device/session và có thể revoke/rotate**. Khóa server có quyền rộng nhúng sẵn vào app thì **mọi bản cài nhận cùng một bí mật**, không phụ thuộc login và khó thu hồi. Rủi ro token cục bộ vẫn nghiêm trọng, nhưng **phạm vi và lifetime có thể được giới hạn**.

### 6.2. Access token nên ngắn hạn, scoped và đúng audience

Một access token cho FieldNotes API nên có:

- Issuer và audience đúng resource server.
- Expiry phù hợp risk, hạn chế thời gian có thể lạm dụng.
- Quyền chỉ cho hành động cần thiết, không phải wildcard admin.
- Session/subject và tenant được xác minh từ nguồn đáng tin.
- Chính sách logout/revoke và log minimal.

**Không dùng access token của A dưới session B** chỉ vì `Authorization` header được cache trong singleton HTTP interceptor.

### 6.3. Refresh token rotation và phát hiện reuse

Khi refresh token được luân chuyển, client phải ghi token mới bền/an toàn và loại bỏ token cũ theo contract. Nếu token cũ bị sử dụng lại sau khi đã rotate, identity provider có thể revoke token family hoặc báo sự cố. Tính chất này **phụ thuộc IdP và cấu hình**, không tự có chỉ vì client gọi endpoint refresh.

~~~text
Access token expires -> use current refresh token R1.
IdP issues access A2 + refresh token R2, invalidates R1.
Client replaces stored R1 with R2 according to transaction policy.
If R1 appears again unexpectedly -> provider-specific reuse response.
~~~

Tránh nhiều luồng refresh đồng thời cùng R1; dùng **single-flight refresh**/serialized credential owner theo session để ngăn race, test process restart giữa lúc nhận response và ghi token mới.

### 6.4. Token expiration, clock skew và offline

Nếu mạng mất khi access token hết hạn, app **không có lý do để nâng quyền** bằng shared secret. Giữ nháp trong local store đã được phân quyền, hiển thị cần xác thực lại khi online nếu session không hợp lệ. Khi kiểm expiry, có thể dùng leeway giới hạn cho clock skew theo backend/IdP; **không vô hiệu hóa exp validation** hoặc tự cấp lifetime vô hạn để hỗ trợ offline.

### 6.5. Logout phải xử lý nhiều lớp

~~~text
Logout user A:
  invalidate/revoke tokens at provider when applicable;
  clear current access token and stored refresh token;
  stop account-scoped network interceptors and subscriptions;
  isolate/purge A cached sensitive data per retention policy;
  keep or cancel A pending uploads according to explicit policy;
  never reuse A credentials when B logs in;
  ensure backend authorization rejects A session after revocation.
~~~

Xóa local token không thể đảm bảo token đã bị sao chép trước đó không dùng được ở server cho tới khi hết TTL/được revoke. **Cần server session/revocation policy**.

### 6.6. Tránh gửi credential qua URL hoặc deep link

URL query strings có thể bị ghi vào browser history, reverse proxy logs, analytics, crash reports và referer contexts. Sử dụng HTTP Authorization header/secure cookie theo kiến trúc; signed URLs là exception capability dùng có giới hạn và phải **redact query strings**. Redirect/login code qua hệ điều hành cần validate và trao đổi một lần; không tự đưa refresh token vào deep link.

### 6.7. Session restoration sau process death

Ứng dụng khởi động lại có thể load refresh token an toàn để lấy access token mới, nhưng phải kiểm account owner và expiry/rotation. Nếu token không còn hoặc device credential không giải mã được:

- Báo cần login lại thay vì crash/loop refresh.
- Giữ local user drafts theo retention policy có xác thực.
- Không hiển thị cache của tài khoản khác.
- Không log token trong lỗi restore.

### 6.8. Offline draft khác token cache

Một outbox OP-17 có thể sống qua app reinstall/backup theo chính sách sản phẩm, nhưng không lưu **master service key** bên cạnh outbox để đẩy ảnh sau khi logout. Khi mạng trở lại, worker yêu cầu session hợp lệ và capability mới từ backend.

### 6.9. Token binding và sender-constrained tokens

Trong một số kiến trúc, DPoP/mTLS/token-binding mechanisms có thể ràng buộc access token với khả năng dùng **private key** của client. Đây là giảm thiểu **replay một bearer token bị sao chép**, không phải cam kết chống một client bị kiểm soát hoàn toàn, vì attacker có thể tương tác với key trong runtime nếu app/thiết bị còn cho phép. Chỉ triển khai khi authorization server/resource server hỗ trợ profile đầy đủ: `htu`, `htm`, time, nonce, replay protection, refresh binding và key rotation phù hợp chuẩn.

## 7. Android Keystore: bảo vệ khóa riêng cục bộ, không giấu secret server

### 7.1. Android Keystore làm tốt việc gì?

Android Keystore cho phép app tạo và sử dụng key pairs/secret keys được quản lý bởi hệ thống; tùy phần cứng/OS có thể có **hardware-backed** hay StrongBox-backed key. Khi khóa không exportable, app có thể yêu cầu hệ thống ký/giải mã mà không lấy raw private key. Tuy nhiên:

- Không phải mọi device/algorithm hỗ trợ hardware-backed/StrongBox.
- Có thể có rủi ro **app bị điều khiển gọi key operations** thay vì export key.
- Key có thể mất/invalidate theo OS, biometric enrollment, reset hoặc app lifecycle.
- Keystore không bảo vệ một master secret mà app vốn đã được cấp trong plaintext từ server.

**Không dùng Keystore để “an toàn hóa” global admin API key đã ship cho mọi client.**

### 7.2. Kotlin tạo signing key cho enrollment

~~~kotlin
import android.security.keystore.KeyGenParameterSpec
import android.security.keystore.KeyProperties
import java.security.KeyPairGenerator
import java.security.KeyStore
import java.security.spec.ECGenParameterSpec

fun ensureDeviceSigningKey(alias: String) {
    val store = KeyStore.getInstance("AndroidKeyStore").apply {
        load(null)
    }
    if (store.containsAlias(alias)) return

    val generator = KeyPairGenerator.getInstance(
        KeyProperties.KEY_ALGORITHM_EC,
        "AndroidKeyStore"
    )
    generator.initialize(
        KeyGenParameterSpec.Builder(
            alias,
            KeyProperties.PURPOSE_SIGN or
                KeyProperties.PURPOSE_VERIFY
        )
            .setAlgorithmParameterSpec(
                ECGenParameterSpec("secp256r1")
            )
            .setDigests(KeyProperties.DIGEST_SHA256)
            .build()
    )
    generator.generateKeyPair()
}
~~~

Đây là **skeleton chưa build/run** cho khóa EC P-256 tại AndroidKeyStore. Không có user authentication, attestation challenge, StrongBox preference hay enrollment/rotation logic trong mẫu; phải thiết kế theo risk/device support và catch lỗi không có algorithm/hardware. Khóa dùng để **xác minh thiết bị/session** theo giao thức do server hỗ trợ, không trở thành server master credential.

### 7.3. Không tự export hoặc log key

Private key non-exportable lý tưởng được giữ trong Keystore; public key có thể được gửi tới backend để enroll, với authentication và attestation nếu chính sách yêu cầu. **Public key biết được không đủ chứng minh danh tính account**; server phải bind nó với authenticated user/device và chỉ cho hành động đúng scope.

### 7.4. Hardware-backed và attestation có nghĩa gì?

Hardware-backed keys có thể giảm rủi ro trích xuất nguyên liệu khóa trên một số loại compromise, nhưng không chắc mọi device hỗ trợ và không ngăn app bị ép ký thông điệp. Nếu dùng Android key attestation:

- Sinh challenge từ server, bind enrollment/request cụ thể.
- Backend validate attestation chain, purpose và chính sách trust roots hiện hành.
- Bảo vệ replay và lifecycle key rotation.
- Có policy cho máy không hỗ trợ, lỗi mạng và privacy.

Không lấy một boolean `isHardwareBacked` không kiểm để cấp quyền admin cho client.

### 7.5. Lưu refresh token trên Android

Nếu cần lưu credential có thể khôi phục giữa phiên, dùng encryption/key material được quản lý bằng Android Keystore và phương pháp được hỗ trợ bởi thư viện/Android version mục tiêu; cân nhắc biometric/user authentication requirement theo UX. **Không tự hardcode AES key**; và lưu ciphertext trong SharedPreferences/DB không có nghĩa an toàn nếu key cũng hardcode. Các helper Jetpack security cụ thể có thể bị thay/deprecate theo phiên bản, nên kiểm tài liệu hiện hành thay vì mặc định một API không còn được khuyến nghị.

### 7.6. Auto Backup và restore

Android Auto Backup có thể sao lưu app data theo OS/policy. **Keystore keys thường không chuyển sang thiết bị khác qua backup**, nên ciphertext cần key cũ có thể trở thành không giải mã được sau restore. Thiết kế:

- Exclude token/ciphertext nhạy cảm khỏi backup khi policy yêu cầu.
- Khi key không tồn tại, clear stale encrypted state và yêu cầu login lại.
- Giữ draft quan trọng theo backup/restore policy riêng, không xóa tùy tiện.
- Test restore trên test device; không giả backup thành công chỉ vì serialization pass.

### 7.7. Root/hooking threat model

Keystore bảo vệ key material trong những điều kiện nhất định; trên thiết bị bị compromise, app có thể bị thao túng để yêu cầu ký request. Server cần **authorization, rate limiting, session revocation và anomaly detection**. Không dùng “key không exportable” làm lý do bỏ kiểm report ownership.

### 7.8. Đừng dùng device fingerprint như secret

IMEI/serial/Android ID hoặc build fingerprint không phải secret đáng tin để ký request hay cấp quyền dài hạn. Chúng có vấn đề privacy/permission/rotating spoofing, và thường không được phép truy cập tự do. Cần cryptographic enrollment và session policy nếu muốn dùng device proof.

## 8. iOS Keychain/Secure Enclave: giới hạn và phương pháp dùng đúng

### 8.1. Keychain khác Info.plist

iOS Keychain hỗ trợ lưu trữ các vật liệu credential ở trạng thái at rest phù hợp với access controls và `kSecAttrAccessible`; Secure Enclave có thể bảo vệ một số khóa sinh trên device qua các API hỗ trợ. **Info.plist và UserDefaults không phải kho lưu refresh token tương đương**, và Keychain không phải nơi đặt **shared APNs/provider admin secret**.

### 8.2. Ví dụ lưu refresh token trong Keychain

~~~swift
import Foundation
import Security

enum TokenStoreError: Error {
    case keychainStatus(OSStatus)
}

func saveRefreshToken(_ token: String, account: String) throws {
    let service = "com.example.fieldnotes.session"
    let data = Data(token.utf8)

    let query: [String: Any] = [
        kSecClass as String: kSecClassGenericPassword,
        kSecAttrService as String: service,
        kSecAttrAccount as String: account
    ]
    let attrs: [String: Any] = [
        kSecValueData as String: data,
        kSecAttrAccessible as String:
            kSecAttrAccessibleAfterFirstUnlockThisDeviceOnly
    ]

    let status = SecItemAdd(
        query.merging(attrs) { _, new in new } as CFDictionary,
        nil
    )
    if status == errSecDuplicateItem {
        let updated = SecItemUpdate(
            query as CFDictionary, attrs as CFDictionary
        )
        guard updated == errSecSuccess else {
            throw TokenStoreError.keychainStatus(updated)
        }
    } else if status != errSecSuccess {
        throw TokenStoreError.keychainStatus(status)
    }
}
~~~

Đây là **mã minh họa chưa build/test**. Phải thiết kế read/delete, multi-account keying, error handling và chọn accessibility class đúng UX/background/backup requirement. `AfterFirstUnlockThisDeviceOnly` thường phù hợp một số background use cases sau lần mở khóa đầu tiên nhưng có tradeoff về availability; có thể chọn `WhenUnlockedThisDeviceOnly` nếu không cần truy cập khi máy đã khóa. **Không tự tuyên bố keychain token không thể bị lạm dụng trên thiết bị bị compromise.**

### 8.3. Token tồn tại sau uninstall là một bài toán policy

Keychain item có thể có lifetime không trùng app container/uninstall tùy OS/platform behavior, và lựa chọn `ThisDeviceOnly` ảnh hưởng migration/backup. Không dựa vào “gỡ app chắc xóa mọi credential” như security control. Cần server revoke, session binding và test reinstall/restore, kể cả trường hợp credential còn nhưng local account data đã mất.

### 8.4. Secure Enclave cho device-specific signing

Sử dụng Secure Enclave-backed private key khi phần cứng/API hỗ trợ, với `SecAccessControl` và authentication requirements phù hợp, để tạo proof-of-possession/device enrollment. Server kiểm public key/attestation theo protocol, **không cấp admin quyền chỉ dựa certificate hoặc key có nguồn “device”**. Key generated per installation không thay user authentication.

### 8.5. Biometric không thay secret management

Face ID/Touch ID có thể làm **user presence/access control** cho key/token operations, không khiến cùng một master key phân phối cho mọi máy an toàn. Với background sync, bắt biometric mỗi lần sẽ làm tác vụ thất bại trong nền; thiết kế access policy theo workflow và đồng ý người dùng.

### 8.6. SwiftUI và UIKit không nên đọc token trong UI body

Một `View` SwiftUI được recompute không nên liên tục truy xuất Keychain hoặc refresh token; dùng actor/session repository làm owner, expose state không chứa raw token. UIKit `UIViewController` không nên giữ refresh token trong `UserDefaults`, logs hoặc UI inspection fields.

### 8.7. Khi Keychain mất hoặc không đọc được

Các trường hợp như device restore, đổi quyền truy cập, lock state hay Keychain error cần được xử lý:

~~~text
Token unavailable -> session requires re-authentication.
Do not fall back to an embedded service admin key.
Keep user draft according to encrypted local retention policy.
Do not display another account's cached report.
Do not log raw token or Keychain data on failure.
~~~

### 8.8. Ranh giới giữa key at rest và data in use

Khi app sử dụng token để tạo HTTP request, token hoặc khả năng ký có thể được điều khiển trong môi trường runtime bị compromise. Keychain/Secure Enclave nâng mức bảo vệ **lưu trữ vật liệu khóa**, không tuyệt đối bảo vệ **mọi thao tác sau khi user/device đã được ủy quyền**. Vì vậy TTL, scope, session revocation và backend ACL vẫn bắt buộc.

## 9. App attestation và proof-of-possession: tín hiệu, không phải khóa vạn năng

### 9.1. Mục tiêu thực tế của attestation

Với API giá trị cao, backend có thể muốn tăng xác suất request đến từ một môi trường/app không bị sửa hoặc một app instance được đăng ký. Android **Play Integrity API** và Apple **App Attest** cung cấp một số loại bằng chứng để backend kiểm tra theo nền tảng và cấu hình. Chúng không cung cấp bằng chứng chắc chắn về **ý định tốt của người dùng**, không bảo đảm không có runtime compromise và **không biến secret embedded thành an toàn**.

### 9.2. Play Integrity — trách nhiệm ở server

~~~text
Client requests a fresh integrity token for a protected action.
Server has created/bound a challenge or request hash where required.
Client submits integrity token with the authenticated API request.
Backend verifies verdict/token through supported provider protocol.
Backend checks nonce/request binding, freshness, replay and policy.
Backend separately checks user identity, report ACL, quotas/rate.
~~~

API name, token format, billing, quotas và verdict fields có thể thay đổi theo Play services/Android SDK/provider; dùng tài liệu chính thức hiện hành. **Không để client tự đọc một verdict rồi tự quyết định cấp admin credential cho chính nó.**

### 9.3. Apple App Attest

App Attest hỗ trợ tạo key gắn app instance và backend xác minh chứng cứ đăng ký/chữ ký theo challenge nhằm tăng độ tin cậy của request; cần kiểm môi trường hỗ trợ, bundle/team identifier, certificate chain, counters và anti-replay theo giao thức Apple. Không dùng App Attest assertion như **mật khẩu service account** và không bỏ backend authorization.

### 9.4. Attestation có thể thất bại ở thiết bị hợp lệ

Một số thiết bị/OS không hỗ trợ tính năng, có thể gặp lỗi mạng, quota hoặc false positives. Xây chính sách **phân tầng theo rủi ro**:

- Hành động rủi ro thấp có thể giảm mức tin cậy/giới hạn quota.
- Hành động cấp capability nhạy cảm có thể yêu cầu attestation mới và bị từ chối khi policy không đạt.
- Cho phép recovery/support/transparent error khi legitimate devices bị ảnh hưởng.
- Thu thập telemetry **không lộ dữ liệu nhạy cảm** để đánh giá tác động.

Không đưa một fallback `if attestation fails then return admin key` làm giảm toàn bộ kiểm soát.

### 9.5. Device binding khác account authorization

Attested device D có thể thuộc user A, nhưng không có quyền xem report R-202 của user B. Backend phải kiểm **cả ràng buộc device/session nếu áp dụng và quyền user/report**. Nếu A logout, session token của A không được tiếp tục hợp lệ chỉ vì D có device key không đổi.

### 9.6. DPoP và chữ ký request

DPoP/sender-constrained access token gắn token với một public key; client phải chứng minh đang giữ private key bằng chữ ký mỗi request theo protocol. Server kiểm token binding và proof gồm method/URL/time/jti/nonce theo chuẩn và chống replay. Nếu attacker có quyền điều khiển app đã được ủy quyền, họ có thể cố yêu cầu **app/key ký hành động**; vì vậy signature không thay server-side object permission và transaction policy.

### 9.7. Không tự phát minh “chữ ký HMAC trong app”

~~~text
Mobile HMAC signature using one shared constant key
  = every app copy carries the same signing capability.
  = a copied key can sign arbitrary requests until revoked.
~~~

Đó là thiết kế secret nhúng dưới tên khác. Muốn proof-of-possession có ý nghĩa, dùng **private key riêng từng thiết bị** với lifecycle/revocation rõ và giao thức được chuẩn hóa/hỗ trợ, không một `APP_HMAC_SECRET` toàn cầu.

### 9.8. Replay và nonce

Một signed attestation/proof có thể bị replay nếu server không kiểm request binding/time/counter hoặc replay store. Với endpoint cấp upload URL, một app attestation từ ngày hôm qua không nên cấp vô hạn URLs hôm nay; server cần policy freshness, nonce/request binding và rate limit. **Nonce client tự chọn không tự là challenge đáng tin**, phải gắn với server expectation khi protocol yêu cầu.

## 10. Các secret dịch vụ: storage, push, thanh toán, analytics và bản đồ

### 10.1. Cloud object storage

**Sai:** mobile giữ access key có quyền `ListBucket/PutObject/DeleteObject` cho cả bucket.  
**Đúng hơn:** backend có workload identity/secret phù hợp, kiểm authenticated report owner, cấp capability **chỉ upload object path được phép** trong TTL ngắn và finalize với validation. Nếu cần đọc ảnh riêng tư, cấp download capability ngắn hạn sau ACL hoặc streaming proxy, không đặt bucket public để “dễ xem”.

### 10.2. APNs provider authentication key

Khóa riêng APNs provider `p8` dùng phía server để gửi push/khởi tạo provider token, **không bao giờ đưa vào IPA**. Device APNs token do iOS cấp để định tuyến notification tới device **không phải APNs provider signing key**; token device vẫn cần được bảo vệ phù hợp privacy và scoped server registration.

### 10.3. FCM server credentials và client config

Các file cấu hình Firebase/Google Services trên mobile có thể chứa **project IDs, app IDs, public API keys** dùng SDK client theo thiết kế; không mặc định toàn bộ chúng là server secret. Nhưng **service account JSON/private key, OAuth server credentials và quyền gửi thông báo FCM HTTP v1** thuộc trusted backend. Cấu hình Firebase Security Rules, App Check và backend authorization không thể thay bằng việc “giấu” public Firebase API key.

### 10.4. Payment và in-app purchases

Client có thể gọi StoreKit/Google Play Billing để tạo giao dịch theo SDK. **Secret ký/kiểm webhook, service-account credentials cho developer API, payment provider secret key** giữ server-side. Backend xác minh receipt/transaction/subscription state theo provider API và idempotency; không cấp quyền Premium chỉ vì client gửi `{"purchased":true}`. Public publishable key của một số payment SDK có thể đặt ở client khi provider chỉ định, nhưng không được nhầm với secret key.

### 10.5. Analytics và crash reporting

Một `measurement_id` hoặc public DSN có thể cần trong app, nhưng có thể bị lợi dụng spam/quota. Hạn chế event origins/quota nếu provider hỗ trợ, rate/anomaly monitoring, không gửi access token hay signed URL vào logs/analytics. Nếu SDK yêu cầu secret quản trị để truy xuất dashboard/dữ liệu, đưa thao tác đó sang backend.

### 10.6. Maps, geocoding và dịch vụ có billing

Một số Google Maps/Apple Maps SDK được thiết kế dùng public application-restricted key/entitlement. Tùy API cụ thể, **server-side geocoding endpoint** có thể yêu cầu server key. Không sao chép key server vào mobile chỉ vì cả hai dịch vụ đều có tên “Maps”; xem restriction theo package/bundle/certificate, API allowlist, quota và billing abuse alerts.

### 10.7. Email/SMS/OTP provider

Không đặt SMTP password, SMS provider server auth token hoặc email service key vào mobile. OTP request đi qua **backend có rate limiting, abuse detection, actor/account binding**; không để client tự phát SMS/email qua credential chung. Test spam protection và tránh account enumeration trong response.

### 10.8. AI/model vendor API keys

Nếu mobile gọi third-party AI API cần long-lived account key, dùng **backend mediation** với user authentication, per-user budget, request validation, redaction và provider credentials server-side. Một ephemeral API key chỉ có thể chấp nhận khi provider chính thức hỗ trợ TTL/scope/revoke và server cấp đúng per-user policy; không biến “remote config chứa vendor key” thành bảo vệ.

### 10.9. App distribution và signing credentials

Khóa ký app, certificate private key, provisioning secrets, store upload credentials không có lý do nằm trong APK/IPA của app. Dùng CI signing service/managed roles, branch protection, multi-party approvals khi cần, audit/revocation plan và chỉ cấp access cho release jobs. Token store publishing có rủi ro supply chain khác token user app.

### 10.10. Quy tắc phân loại tổng quát

Một credential có khả năng **tác động tài nguyên ngoài phạm vi user hiện tại** thì không được đưa xuống client, kể cả:

- Mang tên `mobile_key` nhưng được provider cấp toàn bộ account.
- Được mã hóa base64 hoặc ẩn trong library.
- Chỉ dùng lúc app khởi động.
- Có quota nhưng không owner binding.
- Bị “giấu” trong proxy URL và yêu cầu mobile gửi trực tiếp.

Mục tiêu là **không tạo nơi sao chép credential có giá trị rộng** ngay từ kiến trúc.

## 11. Thiết kế signed upload URL và quy trình finalize an toàn

### 11.1. Bài toán chứng cứ trong FieldNotes

User A muốn thêm ảnh vào R-101. Ảnh gốc 2 MB có thể phải upload khi mạng phục hồi. Thay vì đưa storage access key xuống app:

~~~text
POST /reports/R-101/uploads/intents
Authorization: Bearer <USER_ACCESS_TOKEN>
Body: {"operationId":"OP-17","expectedSize":2000000,"mime":"image/jpeg"}
~~~

Đây là **protocol minh họa**: `expectedSize`/`mime` do client khai báo chỉ là hint; server phải áp policy thật, xác minh object khi finalize. Không đưa token literal thật vào ví dụ.

### 11.2. Backend xử lý upload intent

Quy trình:

1. Verify user access token (issuer, audience, expiry/signature).
2. Derive authenticated actor A/session; không tin `actorId` trong body.
3. Query R-101 theo **owner + tenant**, kiểm A có quyền thêm ảnh.
4. Validate report status/expected revision, file-size limit và MIME allowlist.
5. Dùng `operationId` idempotent để tìm hoặc tạo upload intent; retry cùng OP-17 không tạo nhiều object keys.
6. Tạo **object key không suy từ path tùy ý của client**, gắn tenant/account/report/nonce opaque.
7. Dùng server identity để tạo scoped upload capability TTL ngắn, giới hạn method/object/content constraints theo provider.
8. Persist intent state, expiry, object key, owner và audit metadata; gửi response không chứa master key.

### 11.3. Pseudocode server-side xử lý intent

~~~typescript
// PSEUDOCODE: backend-only. Vendor functions are placeholders.
async function createUploadIntent(
  session: VerifiedSession,
  reportId: string,
  operationId: string,
  input: { sizeBytes: number; mime: string }
) {
  const report = await database.findAuthorizedReport({
    actorId: session.subject,
    tenantId: session.tenantId,
    reportId
  });
  if (!report || !report.canAttach) throw forbidden();
  validateMediaPolicy(input); // enforce limits, not trust metadata

  const intent = await database.getOrCreateUploadIntent({
    ownerId: session.subject,
    reportId,
    operationId,
    objectKey: newServerGeneratedObjectKey()
  });

  const signed = await storageSigner.signUpload({
    objectKey: intent.objectKey,
    method: "PUT",
    expiresInSeconds: 180,
    contentType: input.mime
  });
  return {
    uploadId: intent.id,
    uploadUrl: signed.url, // sensitive temporary capability
    expiresAt: signed.expiresAt
  };
}
~~~

**Chưa chạy/build**: `VerifiedSession`, database và signer là dependency giả định. Production phải dùng transaction/concurrency constraint để `getOrCreateUploadIntent` idempotent dưới concurrent requests, kiểm payload mismatch của cùng `operationId`, chống race với permission revoke và kiểm policy trong signer/cloud IAM.

### 11.4. Nội dung response hạn chế

~~~json
{
  "uploadId": "UP-17",
  "expiresAt": "2030-01-01T10:03:00Z",
  "method": "PUT",
  "uploadUrl": "<SIGNED_CAPABILITY_REDACTED>",
  "requiredHeaders": {
    "Content-Type": "image/jpeg"
  }
}
~~~

Ngày 2030 là **fixture minh họa**, không có URL thật. `uploadUrl` có quyền giống bearer credential cho đúng object/method/TTL, vì vậy log và telemetry phải redact toàn bộ. `expiresAt` nên là timestamp từ server để client xử lý TTL và clock skew; **thời hạn ký thật do provider xác minh**.

### 11.5. Client upload không cần biết storage admin key

~~~text
App sends HTTP PUT to uploadUrl using required headers/body.
Storage service verifies URL signature/constraints.
App receives transport result, not business completion.
App calls backend finalize with uploadId and operationId.
Backend verifies object key/size/type/integrity/ownership.
Backend persists receipt and marks report attachment complete.
~~~

Không coi HTTP 200 của object store là chứng cứ ảnh đã được liên kết với R-101 hoặc được xử lý malware scan/validation đầy đủ. Nếu finalization async, UI dùng trạng thái PENDING_SCAN hoặc PENDING_FINALIZE cho đến khi server xác nhận theo contract.

### 11.6. Backend finalize

Server kiểm:

- Intent thuộc actor/session/report và chưa bị revoke/expired theo policy.
- Object nằm đúng key/bucket dự kiến; không dùng arbitrary object path trong client request.
- Kích thước và content type thực tế, có thể sniff magic bytes/check digest.
- Ảnh không chứa nội dung bị cấm nếu sản phẩm có kiểm duyệt.
- Operation ID/receipt idempotent; finalize retry không tạo bản ghi thứ hai.
- Quota/storage billing và cleanup orphaned uploads.

Phải kiểm **cả quyền user và object integrity** ngay cả khi upload URL vốn được ký sau một ACL check. Policy có thể thay đổi giữa `intent` và `finalize`.

### 11.7. TTL hết hạn khi offline

~~~text
T0: backend grants UP-17, URL expires at T0+180 s.
T1: client loses network before upload.
T2: app resumes after 10 minutes.
Expected:
  do not reuse expired URL;
  keep D-17/OP-17 durable;
  authenticate current session;
  request a fresh capability for the same allowed operation;
  only mark ACKED after verified server receipt.
~~~

Không tăng signed URL TTL lên 30 ngày chỉ để hỗ trợ offline; bảo vệ dữ liệu bền bằng local storage và cấp quyền mới sau reconnect.

### 11.8. Signed URL có thể còn hiệu lực sau logout

Một số provider không hỗ trợ revoke tức thì từng presigned URL. Nếu user A logout ngay sau khi nhận URL, **link có thể vẫn dùng được tới khi hết TTL**. Điều này là rủi ro tồn dư cần giới hạn bằng scope/TTL và policy; không tuyên bố logout luôn hủy mọi URL đã ký. Với hành động cần revoke tức thì, dùng backend proxy/indirection/shorter TTL và kiểm thêm.

### 11.9. Retry và upload nhiều phần

Nếu mạng chập chờn, một upload có thể bị gửi lại. Dùng cùng `operationId` logic và một contract resumable/multipart riêng nếu provider hỗ trợ, kiểm chunk/session/digest/expiry. `PUT` tới cùng object key có thể tạo side effect replacement tùy object versioning, nên **không tự giả exactly-once**; backend receipt/finalize phải idempotent.

### 11.10. So với cloud admin key

| Quyền | Embedded admin secret | Scoped upload capability |
| --- | --- | --- |
| Ai nhận | Mọi bản cài | Một session sau xác thực/ACL |
| Phạm vi | Có thể toàn bucket/account | Một key/method/thời hạn |
| Vòng đời | Thường dài, khó revoke | Ngắn và cấp mới khi cần |
| Sử dụng ngoài app | Sao chép một lần dùng lâu | Có thể dùng ngoài app trong TTL, giới hạn scope |
| Xử lý lộ | Rotate toàn hệ thống, điều tra ảnh hưởng | Chờ expiry/revoke theo provider, kiểm intent/quota |
| Quyền user | Có nguy cơ bị bypass | Backend phải kiểm trước cấp và lúc finalize |

## 12. Android/iOS client implementation: không để capability thành secret dài hạn

### 12.1. Một interface có thể kiểm thử

Client chỉ biết API để **yêu cầu cấp quyền ngắn hạn** theo authenticated user:

~~~text
AuthenticatedSession:
  accessToken() -> short-lived user credential
  refreshIfNeeded() -> serialized refresh flow

UploadRepository:
  createIntent(reportId, operationId, size, mime)
  uploadWithCapability(intent, localFile)
  finalizeUpload(uploadId, operationId)

LocalOutbox:
  persist operationId, ownerId, reportId, localFileRef
  persist status and server receipt
  never persist storage-admin secret or durable signed URL
~~~

Một upload service chạy trong background **không giữ Activity/UIViewController** chỉ để lấy secret; chỉ lấy user session/owner scope đúng thời điểm và dùng API do repository quản lý.

### 12.2. Kotlin model và trạng thái

~~~kotlin
enum class UploadState {
    LOCAL_SAVED,
    PENDING_CAPABILITY,
    CAPABILITY_READY,
    UPLOADING,
    FINALIZING,
    ACKED,
    AUTH_REQUIRED,
    CONFLICT,
    FAILED_RETRYABLE
}

data class PendingAttachment(
    val operationId: String,
    val ownerId: String,
    val reportId: String,
    val localUri: android.net.Uri,
    val state: UploadState
)
~~~

Đây là model minh họa. URI/file access grants có lifecycle riêng; khi outbox cần sống qua reboot, cần **durable file trong app-owned storage** hoặc persisted URI grant hợp lệ theo Android API, không lưu một transient content URI rồi hy vọng worker có quyền mãi. `ownerId` trong DB không thể được client tự khai để bypass backend ACL.

### 12.3. Kotlin gửi authenticated request không hardcode vendor key

~~~kotlin
interface SessionTokenProvider {
    suspend fun accessTokenForCurrentAccount(): String
}

class UploadApiClient(
    private val session: SessionTokenProvider,
    private val api: UploadBackend
) {
    suspend fun createIntent(
        reportId: String,
        operationId: String,
        sizeBytes: Long
    ): UploadIntent {
        val userToken = session.accessTokenForCurrentAccount()
        return api.createIntent(
            authorization = "Bearer " + userToken,
            reportId = reportId,
            operationId = operationId,
            sizeBytes = sizeBytes
        )
    }
}
~~~

`UploadBackend` và `UploadIntent` là placeholders; đây không phải code Retrofit hoàn chỉnh. Tránh log `authorization` hoặc `UploadIntent.uploadUrl`, và luôn **check owner generation** nếu session thay đổi trong lúc `suspend`. Token provider phải serialize refresh và không trả token A sau khi B login.

### 12.4. URL upload có thể khác hostname API

Client upload trực tiếp tới object storage qua signed URL; **không tự thêm FieldNotes bearer access token vào request tới storage hostname**. Chỉ gửi method/headers mà signer yêu cầu. Nếu HTTP client interceptor tự gắn Authorization cho mọi domain, có thể làm rò token sang dịch vụ bên thứ ba. Thiết kế HTTP client:

- API client chỉ cho allowlisted FieldNotes backend origin.
- Storage upload client riêng, không có interceptor gắn user bearer token.
- Không tự follow redirects tới origin không đáng tin với credential headers.
- Kiểm certificate/TLS bình thường, không tắt validation để xử lý lỗi.
- Không lưu response query string vào logs.

### 12.5. Swift API client cùng nguyên tắc

~~~swift
import Foundation

protocol SessionCredentialSource {
    func validAccessToken() async throws -> String
}

struct UploadIntentRequest: Encodable {
    let operationId: String
    let sizeBytes: Int64
    let mime: String
}

final class UploadIntentClient {
    let baseURL: URL
    let credentials: any SessionCredentialSource

    init(baseURL: URL, credentials: any SessionCredentialSource) {
        self.baseURL = baseURL
        self.credentials = credentials
    }

    func createRequest(
        path: String,
        body: UploadIntentRequest
    ) async throws -> URLRequest {
        let token = try await credentials.validAccessToken()
        let url = baseURL.appendingPathComponent(path)
        var request = URLRequest(url: url)
        request.httpMethod = "POST"
        request.setValue("Bearer " + token, forHTTPHeaderField: "Authorization")
        request.setValue("application/json", forHTTPHeaderField: "Content-Type")
        request.httpBody = try JSONEncoder().encode(body)
        return request
    }
}
~~~

**Minh họa chưa build/run:** `path` phải được tạo từ segments đã validate/encode, tránh URL injection và path traversal; HTTPS baseURL được kiểm trong initializer production; token không được expose qua logging; session generation phải được kiểm **trước lúc request gửi** và tại response. Swift strict concurrency/sendability cần theo toolchain/app actor design.

### 12.6. Không nhận endpoint arbitrary từ remote config

Nếu app chấp nhận một URL tùy ý trong cấu hình rồi tự gắn Authorization header, attacker hoặc lỗi config có thể làm bearer token chảy sang host khác. Chỉ gửi credentials đến **approved API origin**, dùng TLS và kiểm redirect policies. Public backend baseURL có thể thay theo môi trường nhưng phải có config provenance và validation.

### 12.7. Khi token hết hạn trong lúc upload

Không gửi `refresh_token` trực tiếp đến storage provider để “gia hạn signed URL”. Quy trình:

~~~text
Capability expires / storage returns expiry-related error.
Client keeps durable OP-17 and local attachment.
Client refreshes user session via approved identity provider.
Client requests a new scoped capability from FieldNotes backend.
Client retries the same logical operation according to policy.
Server remains source of truth for finalized receipt.
~~~

Nếu user đã logout hoặc bị revoke, workflow chuyển AUTH_REQUIRED/rejected theo policy; không dùng static emergency admin key.

### 12.8. Background work, notification và deep links

Android WorkManager/iOS BGTask/URLSession background processing chỉ chứa job ID, file reference và session owner cần thiết; không đưa static provider credentials vào worker code. Một push notification không được chứa bearer access token hoặc signed URL; chỉ gửi **opaque report ID** rồi app xác thực/phân quyền khi mở deep link.

## 13. Server secret management, IAM và key rotation

### 13.1. Secret manager là quyền của workload server

Giữ server credentials trong **KMS/vault/secret manager** hay workload identity provider, không trong source code/env file đã commit. Cấp quyền theo principal và môi trường:

~~~text
Production API workload identity:
  can sign/upload within allowed evidence prefix;
  cannot administer billing/other buckets by default.

CI release identity:
  can retrieve signing material only during approved release;
  cannot read production database content.

Mobile public client:
  has no permission to retrieve server secrets.
~~~

Secret manager không loại trừ rủi ro CI/server compromised; cần IAM review, segmentation, audit, rotation và alert.

### 13.2. Workload identity giảm tệp khóa dài hạn

Khi cloud hỗ trợ, backend có thể được nhận diện bằng IAM role/managed identity và lấy short-lived service tokens **bằng nền tảng trusted runtime**, tránh lưu một JSON private key static. Nếu vẫn dùng key file, secret manager bảo vệ at rest, service process lấy khi cần và giới hạn exposure. Không phát key đó cho app mobile.

### 13.3. Rotation phải có migration plan

Một kế hoạch rotation:

1. Inventory các secret/consumers/quyền và blast radius.
2. Chuẩn bị khóa mới, phiên bản API/credential hỗ trợ overlap có kiểm soát.
3. Chuyển backend workloads sang khóa mới.
4. Thu hồi khóa cũ đúng thứ tự sau xác minh; revoke ngay nếu incident yêu cầu.
5. Kiểm metrics errors/401/403/rate/cost.
6. Cập nhật secret store, IAM, CI configuration và runbook.
7. Audit không còn binary/version mới chứa key cũ.

Với **credential đã thực sự lộ**, có thể cần revoke trước khi tất cả consumers migrate; cân bằng outage risk và lạm dụng thật, phối hợp incident owner.

### 13.4. Phân quyền secret theo môi trường

~~~text
dev:   synthetic data, restricted dev project, low quotas
stage: non-production secrets, no shared production admin role
prod:  production workload identity, audit, change control
~~~

Không dùng cùng một vendor/admin key cho dev, stage và prod rồi phát nó qua internal build, vì một môi trường bị lộ có thể lan sang toàn hệ thống.

### 13.5. Khóa JWT và public JWKS

Backend/IdP **giữ private signing key** trong trusted infrastructure; resource servers có thể nhận **public verification key** qua JWKS. Public key có thể phân phối công khai; không nhầm nó với private key. JWT `alg`, `kid`, issuer/audience/expiry validation và key rotation phải được library đáng tin thực hiện theo allowlist, không lấy `alg` do token tự khai làm quyết định tin cậy tùy tiện.

### 13.6. Quota và cost control

Ngay cả short-lived scoped capabilities cũng có thể bị lạm dụng trong TTL nếu client/account xấu gửi nhiều requests. Backend cần rate limit **theo user/tenant/device/IP (có xem privacy) và operation type**, per-user object quota, size caps, cost alerts và abuse monitoring. Không dùng app API key restriction làm biện pháp duy nhất nếu credential có thể bị gọi từ automation.

### 13.7. Audit không chứa secret

Audit log nên chứa:

~~~text
event: upload_capability_issued
actorId: synthetic-user-A
reportId: R-101
operationId: OP-17
capabilityScope: write one object
expiresIn: 180 seconds
outcome: allowed / denied / throttled
requestId: req-...
~~~

**Không ghi uploadUrl đầy đủ, Authorization header, refresh token hoặc private key**. Log object key/path nếu chứa PII cũng cần masking/hashed IDs phù hợp.

### 13.8. Secret lifecycle sau xóa app hoặc user mất thiết bị

Một thiết bị bị đánh cắp có thể còn token/device key theo OS protection; server cần revoke sessions/device enrollment, TTL thấp, phát hiện anomaly và yêu cầu reauth cho thao tác rủi ro. Không trông đợi app được uninstall từ xa sẽ xóa mọi quyền phía server. Với offline cache, policy encryption/data retention riêng phải rõ.

### 13.9. Chia nhỏ quyền theo tenant và sản phẩm

Nếu FieldNotes hỗ trợ nhiều tổ chức, một cloud identity chung có quyền mọi tenant vẫn mang blast radius lớn ngay cả khi chỉ server giữ. Cân nhắc per-service/per-environment identities, storage prefix/bucket policies, encryption keys tách domain và backend tenant authorization. Không hứa một path prefix là bảo mật tuyệt đối nếu IAM policy vẫn cấp quyền wildcard.

### 13.10. Rotation cần giám sát bản cũ đang chạy

Một client phiên bản cũ có thể tiếp tục gọi endpoint legacy từng chấp nhận `X-Admin-Key`. Chỉ đổi phiên bản binary mới không đóng được API cũ. Backend phải ngừng chấp nhận khóa cũ, trả lỗi có kiểm soát cho app cũ và cung cấp migration/re-auth/update UX theo chính sách. Đo error rates và security signals sau revocation, không re-enable old key chỉ để tránh support tickets.

## 14. CI/CD, build variants và supply-chain security

### 14.1. Phân biệt secret của build pipeline và giá trị đưa vào app

Một secret có thể phải tồn tại trong **CI để ký bản phát hành** hoặc gọi dịch vụ phân phối. Điều này không cho phép đưa nó vào BuildConfig/Info.plist của final app. Cần kiểm cả:

~~~text
Source repository
  -> CI environment and build runner
  -> Gradle/Xcode configuration
  -> generated source/resources
  -> APK/AAB/IPA and symbols
  -> crash/log/analytics artifacts
  -> app-store and CDN distribution
~~~

Tại mỗi bước hỏi: **credential có được copy vào package hoặc log/public artifact không?**

### 14.2. Secret CI được inject vào process không đồng nghĩa an toàn tuyệt đối

Env variables và encrypted CI secrets chỉ giúp kiểm quyền truy cập **trước khi build**. Nếu script ghi chúng vào source, generated assets, compiler flags, command arguments, debug logs hoặc artifacts, chúng có thể bị lộ. Tránh echo/export toàn bộ env, `set -x`, verbose HTTP logs; dùng scoped OIDC federation/short-lived credentials cho CI khi provider hỗ trợ.

### 14.3. Release signing

- Android Play App Signing/upload key và release keystore: giữ bí mật và kiểm soát access theo hướng dẫn nhà cung cấp.
- iOS certificates/private keys, App Store Connect API keys, provisioning: quản lý bên ngoài IPA.
- Chỉ release job đã được duyệt mới truy cập signing material.
- Giới hạn retention của build logs, symbols và intermediate archives.
- Không để PR từ branch không tin cậy truy cập production secrets qua CI.

Khóa ký APK/IPA không được đưa vào app để “chứng minh chính hãng”. App signature là cơ chế do OS/store kiểm; backend nếu muốn attestation phải xác minh bằng giao thức nền tảng phù hợp.

### 14.4. Quyền repo và history

`.gitignore` tránh commit một file mới, **không xóa secret từng commit**. Nếu credential từng nằm trong git history, hãy **coi như đã lộ**, rotate/revoke theo service và đánh giá forks, CI caches, mirrors, release artifacts. Việc rewrite history có thể giảm phát tán nhưng **không thay revocation**.

### 14.5. Dependency/supply-chain scripts

Build plugins và postinstall scripts có thể đọc env/credential của runner. Review nguồn gốc dependencies, pin versions và quyền tối thiểu; dùng build isolation khi có thể. Không trao production secret cho mọi job/test chỉ để build mobile debug artifact. Nếu thư viện yêu cầu nhúng private key vào client, đó là **dấu hiệu chọn sai SDK/tầng**.

### 14.6. Chứng minh không nhúng secret

Release gate tối thiểu:

1. Repo scanner tìm high-confidence credentials và policy patterns.
2. Scan generated sources/resources/config.
3. Scan **final distributed APK/AAB/IPA**, không chỉ code nguồn.
4. Kiểm binary strings/assets/manifest/plist và bundles bằng quy trình được phép.
5. Đối chiếu known server credential fingerprints/hashes **không in giá trị**.
6. Kiểm traffic/logging runtime bằng synthetic tokens/canaries.
7. Phân loại false positives (public API IDs) và true secrets.
8. Có người review và dấu vết release attestation/test artifacts.

**Scanner âm tính không chứng minh không thể có secret ở runtime**, đặc biệt nếu được lấy remote; cần review kiến trúc.

### 14.7. Tách cấu hình public và secret bằng contract

~~~yaml
identityIssuer: https://id.example.invalid
publicClientId: fieldnotes-mobile-public
backendBaseUrl: https://api.example.invalid
appEnvironment: staging
~~~

Domain `.invalid` dùng làm placeholder không thể gọi production. Không đặt `storageAdminPrivateKey`, `oauthClientSecret` hoặc `apnsP8` ở cùng file. Tách file public để reviewer hiểu rằng mọi mục đều có thể bị nhìn thấy trong app.

### 14.8. Không dùng secret như feature flag

Một feature flag `enableAdminEndpoint=true` ở mobile không phải authorization policy. Client có thể sửa flag hoặc request trực tiếp. Server tự kiểm quyền, quota và schema, không dựa vào bit trong remote config hay app phiên bản mới.

### 14.9. CI report không làm lộ secret khi báo lỗi

Khi scanner phát hiện suspected secret, report chỉ nên ghi **file, vị trí, loại, hash/fingerprint được kiểm soát**; không paste nguyên chuỗi vào dashboard công khai. Quarantine secrets, hạn chế retention của artifacts và kiểm quyền với security team. Một PR comment chứa secret nguyên văn có thể làm sự cố nặng hơn.

### 14.10. Reproducible build và diff artifacts

Có thể so danh sách public configs, package contents, size và symbol sets giữa build variants; kiểm **production release thực sự** không nhận credential staging và debug không nhận production admin. Không nhất thiết có bit-for-bit reproducible builds, nhưng nên có provenance từ commit/build/config tới binary phân phối.

## 15. Phát hiện secret bị lộ mà không tiết lộ thêm trong quá trình kiểm thử

### 15.1. Threat review theo lớp

| Lớp | Câu hỏi cần trả lời | Bằng chứng hợp lý |
| --- | --- | --- |
| Source/repository | Có private key/password/token hardcode? | Secret-scanner report đã redact. |
| Generated build config | CI đã chèn credential vào client không? | Generated artifacts review. |
| APK/AAB/IPA | Có high-value server credential trong package không? | Authorized static review và fingerprint match. |
| Runtime client | Có admin secret được fetch remote hoặc log? | Network/session test với synthetic canary. |
| Server endpoints | API cấp quyền nếu chỉ có public client key? | Authenticated/anonymous integration tests. |
| Object storage | Signed URL có scope/TTL/method đúng? | Backend contract tests. |
| Identity session | Token A có dùng sau logout/B login không? | Session lifecycle tests. |
| Operations | Key lộ có thể revoke và alerts chạy không? | Incident tabletop & provider configuration. |

### 15.2. Secret scanner không phải phép thử xâm nhập

Gitleaks/TruffleHog hoặc công cụ tương đương là ví dụ secret scanning, mỗi tool có pattern/entropy/verification policy riêng. Trong STEP 4 này **không chạy scanner**. Người học chỉ chạy với quyền sở hữu repo/artifact phù hợp; không tự xác minh một token tìm thấy bằng cách gửi nó tới dịch vụ bên ngoài vì có thể gây truy cập trái phép.

### 15.3. Kiểm binary bằng dummy canary

Một môi trường thử nghiệm có thể cố ý đặt **dummy token không có quyền thực** vào một test-only build và dùng scanner xác minh nó xuất hiện trong artifact, nhằm kiểm độ bao phủ pipeline. **Không tạo canary có quyền production.** Sau test phải xóa canary khỏi build release, và không coi việc tìm thấy dummy token là bằng chứng đã tìm mọi secret thật.

### 15.4. Build artifact phải là đầu vào chính

Một app không có secret trong source vẫn có thể bị build-time injection từ env hoặc downloaded config; một app có public `client_id` trong artifact không phải true positive. Kết luận release gate phải dựa **final artifact** và phân loại semantics, không chỉ so regex với source files.

### 15.5. Kiểm lời gọi và log theo quyền

Thử API với:

~~~text
no Authorization header
public client_id only
expired/invalid user token
valid token of account A
valid token of account B
known test capability for wrong report or method
~~~

**Không sử dụng production credentials trong test**; mỗi response phải được backend xử lý đúng, không dựa client UI ngăn người dùng thao tác.

### 15.6. Cách báo rủi ro không phát tán secret

Một ticket hợp lý:

~~~text
Finding: server-grade credential embedded in distributable.
Affected artifacts: build IDs and app versions (no secret value).
Location: generated resource / binary region (sanitized).
Privilege: storage administrator across multiple accounts.
Exposure window: known earliest release -> revoke timestamp.
Evidence: controlled fingerprint and test account observation.
Immediate response: key revoked, IAM narrowed, monitoring enabled.
Follow-up: backend-issued scoped capability, scanner gate, regression.
~~~

Không gửi full secret hoặc signed URL qua ticket/email; dùng kênh quản lý sự cố được bảo vệ nếu đội phản ứng cần tham chiếu credential.

### 15.7. False positives và false negatives

Một Maps public client key bị scanner gắn nhãn “secret” cần được triage, kiểm restrictions/quota; không tự xóa key nếu SDK cần nó. Một secret được split/encrypted hoặc remote fetched có thể qua scanner dù vẫn không an toàn; cần architecture review. Không dùng `allowlist entire app directory` để làm CI xanh.

### 15.8. Kiểm cache và log của signed URLs

Một presigned URL đôi khi xuất hiện trong HTTP client debug logs, redirect logs, analytics screen properties, crash breadcrumbs và device backup. Vì query signature là bearer capability, redact query strings hoặc toàn URL theo chính sách. Test bằng **synthetic signed URL** có TTL ngắn và no-production object, quan sát network/log pipeline ở staging.

### 15.9. Guardrail runtime

Network clients có thể có interceptor kiểm `Authorization` header **chỉ được gửi tới allowlisted origins** và scrub secrets trước logging. Đó là defense-in-depth, không thay TLS/server authorization. Không thiết kế một proxy debug tự động upload raw HTTP traces/headers lên dịch vụ bên ngoài.

### 15.10. Phần không thể chứng minh từ một screenshot

Một screenshot cho thấy `BuildConfig` không có literal secret chưa chứng minh IPA không chứa private key trong framework, hoặc remote config không trả secret. Một static scan không chứng minh server ACL. Mỗi security claim phải gắn đúng **test layer và evidence**.

## 16. Ứng phó khi secret đã xuất hiện trong bản phát hành

### 16.1. Lộ secret là incident, không chỉ bug code

Nếu một credential có quyền server xuất hiện trong APK/IPA đã phân phối, phải giả định người ngoài **có thể có bản sao của giá trị**. Xóa chuỗi trong source, xóa commit, ép update app hoặc đổi tên biến **không thu hồi quyền** của credential cũ.

### 16.2. Quy trình 8 bước

1. **Xác minh có kiểm soát:** xác định loại credential, owner, khả năng hiện còn hiệu lực; không phát tán nguyên giá trị trong ticket.
2. **Khoanh phạm vi:** những build versions, branches, artifacts, staging/prod resources, quyền của key, thời gian phơi bày.
3. **Giảm thiểu khẩn:** revoke/disable credential, giảm IAM/quota, khóa endpoint cũ, áp rate limiting/monitoring tùy mức rủi ro.
4. **Khôi phục dịch vụ:** cấp key/workload identity mới cho backend, chuyển consumers, kiểm compatibility; **không cấp key mới cho mobile app**.
5. **Điều tra lạm dụng:** kiểm logs/anomaly, object access, cloud billing, permissions, unintended writes; tránh ghi thêm PII.
6. **Khắc phục kiến trúc:** backend-mediated capabilities, auth + ACL, TTL, receipts, rotation.
7. **Thử hồi quy:** app cũ không thể dùng credential cũ, app mới vẫn upload/đọc đúng quyền, logout/refresh/offline hoạt động.
8. **Báo cáo/tuân thủ:** incident report và thông báo liên quan theo chính sách, hợp đồng/pháp luật khi áp dụng; review prevention controls.

Độ ưu tiên và thứ tự revoke/migration phụ thuộc ảnh hưởng thực tế và business continuity, nhưng không được coi **“đã gỡ khỏi app”** là containment hoàn chỉnh.

### 16.3. Bản cũ vẫn còn trên thiết bị người dùng

Ngay cả khi app store phát hành bản 2.0 không còn secret, bản 1.9 đã được tải trước đó có thể tồn tại và bị phân tích. **Server phải ngừng tin credential cũ**. Nếu app 1.9 cần chuyển sang API mới, có thể phải bắt update hoặc fallback đăng nhập với điều kiện an toàn, không khôi phục legacy admin key.

### 16.4. Credential lộ trong git history hoặc CI logs

Rotate/revoke key trước; sau đó dọn history/artifacts/caches theo khả năng và incident policy. Một token đã xuất hiện trong build log công khai có thể đã bị index/download; xóa log sau đó không bảo đảm không có bản sao.

### 16.5. Kiểm impact đúng phạm vi

~~~text
Identity of leaked credential: redacted fingerprint/key ID.
Scope: API/service/bucket/tenant rights.
Known exposure: first public artifact -> revocation time.
Affected versions: build IDs.
Possible actions: read/write/delete/admin functions.
Observed anomalies: audit findings / unknown.
Remediation: revoke, IAM changes, new architecture.
Residual risk: objects already leaked / cached temporary URLs.
~~~

Nếu chưa có đầy đủ audit logs, ghi **UNKNOWN**, không kết luận “không có lạm dụng” từ việc không thấy request bất thường trong một log thiếu.

### 16.6. Quota/billing alerts là giảm thiểu, không sửa root cause

Đặt ngân sách giới hạn có thể giảm thiệt hại nếu public key bị abuse, nhưng không làm admin secret phù hợp để embed. Cần backend ACL, credential scoping và rotation. Nếu service có hành động không thể đảo ngược (xóa data), quota cost không bảo vệ data integrity.

### 16.7. Khi signed URL bị lộ

So với leaked master credential, rủi ro thường hạn chế bởi object/method/TTL. Tuy nhiên signed URL có thể còn hiệu lực tới expiry; backend phải kiểm intent/receipt, có thể quarantine object và từ chối finalize. Đừng hiển thị full URL trong incident dashboard. Nếu upload object đã bị thay ngoài ý định, kiểm digest/version và tạo lại intent an toàn.

### 16.8. Không trả quyền rộng khi provider gặp sự cố

Nếu secret manager/KMS tạm unavailable, **không fallback** xuống hardcoded admin key trong app để giữ continuity. Chuyển sang chế độ chỉ đọc/offline local save, báo retry khi backend có thể cấp capability lại. Availability giảm tạm thời an toàn hơn tăng quyền vô hạn.

### 16.9. Tabletop exercise

Tổ chức buổi giả lập **“STORAGE_ADMIN_KEY xuất hiện trong release v1.9 và được báo lúc 10:00 UTC”**, dùng key hoàn toàn giả. Yêu cầu nhóm nêu ai có quyền revoke, công cụ tìm affected artifacts, cách chuyển backend sang managed identity, cách xác nhận v1.9 không còn gọi API cũ và luồng thông báo khách hàng. Không cần tạo lộ thực để luyện xử lý sự cố.

### 16.10. “Không thấy key bị dùng” không phải giải oan

Nếu cloud audit chưa bật đủ hoặc lịch sử log retention ngắn, không có chứng cứ lạm dụng không đồng nghĩa chắc chắn không ai lấy secret. Incident report phải nêu **phạm vi quan sát** và residual risk, rồi áp chính sách retention/monitoring phù hợp trong tương lai.

## 17. Kiểm thử kiến trúc secret-free, authorization và vòng đời credential

### 17.1. Kiểm thử theo tầng, không dựa scanner một mình

~~~mermaid
flowchart TD
    SOURCE["Source/build configuration review"] --> PACKAGE["Final APK/AAB/IPA static scan"]
    PACKAGE --> RUNTIME["Runtime logs and network redaction"]
    RUNTIME --> AUTH["Identity/public client auth protocol tests"]
    AUTH --> ACL["Backend actor + object ACL tests"]
    ACL --> CAP["Temporary capability scope, expiry and finalize"]
    CAP --> OPER["Revoke, rotation, incident/legacy client checks"]
    OPER --> REPORT["Evidence and release gate"]
~~~

Một lớp PASS không phủ tất cả lớp khác. Static scan không biết backend đã áp ACL chưa; API test không kiểm key lộ trong IPA; logout UI không chứng minh refresh token đã bị revoke từ IdP.

### 17.2. Fixtures độc lập và được phép

~~~text
Tenant: T-1 (test only)
Account A: owns R-101 and D-17
Account B: owns R-202, denied R-101
Operation ID: OP-17 (A), scoped to R-101
Upload intent: UP-17, one object PUT, 180-second TTL
Private server key: NOT PRESENT in client fixture
Public OAuth client ID: fieldnotes-mobile-public
Signing/capability provider: test double, not production
Clock: deterministic fake time when unit testing expiry
~~~

Không dùng real service account key để tái hiện lỗi nhúng secret; có thể tạo **dummy canary không có quyền** nếu cần test scanner.

### 17.3. Test “public client ID only” phải bị từ chối

~~~text
Request:
  POST /reports/R-101/uploads/intents
  X-Public-Client-Id: fieldnotes-mobile-public
  Authorization: absent

Expected:
  401 or equivalent unauthenticated rejection
  no upload intent or storage capability issued
  no server-side object created
~~~

Không phụ thuộc exact HTTP status nếu API contract dùng response tương đương được thiết kế rõ; quan trọng là **không cấp quyền**. Nếu endpoint trả signed URL chỉ vì public ID, đó là lỗi kiến trúc.

### 17.4. Test B không truy cập R-101 dù biết ID

~~~text
Request:
  B user token + reportId=R-101, operationId=OP-B1.
Expected:
  forbidden/not found according to enumeration policy;
  no upload capability;
  no sensitive report metadata in response.

Control:
  A user token + R-101 -> allowed if other conditions meet.
~~~

Không coi UI “B không thấy R-101 trong list” là kiểm backend authorization. Kiểm **request trực tiếp bằng tài khoản test B** qua môi trường do nhóm sở hữu.

### 17.5. Test capability expired

~~~text
Fake clock T0: backend issues UP-17 with expiry T0+180s.
At T0+179s:
  expiration policy may allow use if request otherwise valid.
At T0+181s:
  provider/signature verification rejects expired capability.
Client:
  keeps OP-17 and requests new capability after valid auth.
~~~

Nếu provider có clock-skew leeway, test phải ghi cấu hình; không tự kết luận 1 giây sát ranh giới là chính xác tuyệt đối trong end-to-end. Unit test với deterministic fake signer/clock và integration test provider riêng.

### 17.6. Test path/method/header scoping

Một signed URL dành cho `PUT object-A` không được chấp nhận cho:

- `DELETE object-A`.
- `GET object-A` nếu thiết kế không cho đọc.
- `PUT object-B`.
- Upload vượt ràng buộc content/size nếu provider hỗ trợ.
- Quyền list bucket hoặc đọc toàn bộ tenant.

Nếu provider không thể enforce size, backend **finalize phải phát hiện và reject/quarantine** object sai policy. **Không có quyền list** quan trọng hơn việc UI không hiển thị list button.

### 17.7. Test operation idempotency

~~~text
Client sends OP-17; server creates UP-17.
Client times out before receiving response.
Client retries OP-17 with identical payload.
Expected: same logical intent/resource contract; no duplicate report.

Client retries OP-17 with conflicting size/mime/reportId:
Expected: conflict/rejection, not silently reuse for another object.
~~~

**Get-or-create** phải an toàn dưới concurrent calls, được bảo vệ bằng DB unique constraint/transaction or equivalent, không chỉ bằng code check-then-insert dễ race.

### 17.8. Test login/refresh rotation

Với fake IdP:

~~~text
R1 refresh -> A2 and R2; R1 invalidated.
Two concurrent refresh attempts -> serialized at client owner.
Logout -> local R2 removed, remote session revoked if supported.
Old R1 reused -> provider-specific detection/rejection.
Account switch A->B -> no A token in B request.
~~~

Test không buộc IdP cụ thể hỗ trợ mọi feature: nếu không có reuse detection, đánh dấu gap/risk, không giả đã PASS.

### 17.9. Test artifact final và kiểm canary

Với một internal test build chứa **dummy fake secret**, scanner phải phát hiện có khả năng. Sau đó build release đúng không chứa nó. Kiểm cả APK/AAB/IPA final chứ không chỉ source; scanner finding cần redact. **Không thực thi mã độc, không trích hoặc dùng key người khác**.

### 17.10. Test runtime leak bề mặt log

Khởi động, login, upload, retry, logout và crash giả trên account test, rồi kiểm:

- Không có raw Authorization/refresh token trong logs.
- Không có `uploadUrl` đầy đủ kèm signature trong telemetry.
- Không có private signing key trong crash attachment.
- Không có client admin secret được fetch remote.
- HTTP client không gửi token FieldNotes đến object-storage host.

Log redaction cần kiểm cả success **và error paths**; thư viện HTTP debug có thể dump headers khi timeout.

### 17.11. Test build cũ sau key revoke

Trong môi trường staging, cấu hình một **legacy dummy credential**, cho app cũ giả định dùng key đó, rồi revoke. Expected request cũ bị từ chối và không tự động được cấp admin key mới; app mới dùng flow public client/user-scoped backend hợp lệ. Không cố thử production exploit bằng khóa thật.

### 17.12. Bằng chứng cần ghi cho mỗi ca

~~~text
TestCase:
Threat/control being tested:
Code/artifact/backend version:
Account/tenant fixture:
Credentials: synthetic only, redacted IDs/fingerprints
Setup and expected release/expiry:
Action/request protocol:
Expected access decision and state changes:
Actual access decision and state changes:
Evidence location, sanitized:
Result: PASS / FAIL / NOT RUN / N/A
Limitations and residual risk:
~~~

Một test script được viết xong nhưng **chưa chạy** là NOT RUN. Một provider simulator pass chưa chứng minh production IAM policy đúng; cần evidence theo tầng.

## 18. Ma trận 72 ca SEC01–SEC72: bảo mật secret trong mobile artifact

**Tất cả SEC01–SEC72 là ca thử dự kiến, chưa có kết quả thực thi.** Khi chạy, ghi target OS/build/backend commit, synthetic actor/tenant, secret classification, Expected/Actual/permission decision và sanitized evidence. Ca độc lập không được cộng kết quả của ca khác trừ khi sequence được định nghĩa.

### 18.1. SEC01–SEC09: phân loại, threat model và bản cài

| ID | Tình huống kiểm | Expected / bằng chứng |
| --- | --- | --- |
| **SEC01** | Public OAuth `client_id` nằm trong mobile config. | Không coi ID là credential bí mật; vẫn cần auth/PKCE. |
| **SEC02** | Service-account private key xuất hiện trong client source. | Release blocker, xóa khỏi app và revoke nếu đã lộ. |
| **SEC03** | Gradle `BuildConfig` lấy admin key từ CI env. | Final APK vẫn chứa giá trị; CI secret injection không hợp thức hóa. |
| **SEC04** | iOS `Info.plist` chứa confidential-client secret. | IPA review phát hiện; không phát hành. |
| **SEC05** | Native C++ chia một secret thành 3 chuỗi. | Không xem obfuscation thành confidentiality. |
| **SEC06** | App fetch master key từ remote config sau login. | Không chấp nhận kiến trúc cấp key rộng cho client. |
| **SEC07** | Public Maps API key theo SDK official. | Phân loại public/restricted, kiểm restrictions/API allowlist/quota. |
| **SEC08** | JWT public JWKS verification key ở client. | Không nhầm public verification key với private signing key. |
| **SEC09** | APK/IPA obfuscated, scanner không thấy chuỗi rõ. | Không claim an toàn tuyệt đối; kiểm runtime/architecture riêng. |

### 18.2. SEC10–SEC18: OAuth/OIDC và phiên

| ID | Tình huống kiểm | Expected / bằng chứng |
| --- | --- | --- |
| **SEC10** | Authorization Code + PKCE `S256` trên app public client. | Mỗi transaction có verifier random, exchange đúng IdP. |
| **SEC11** | Cùng verifier hardcode cho mọi login. | Fail PKCE design; phải sinh ngẫu nhiên mỗi transaction. |
| **SEC12** | Callback `state` không trùng request pending. | Reject response, không exchange code. |
| **SEC13** | OIDC nonce không trùng expected nonce. | ID token/session result bị từ chối theo flow contract. |
| **SEC14** | Redirect URI không đúng URI đã đăng ký. | Reject; không trao đổi code cho arbitrary redirect. |
| **SEC15** | Token có issuer/audience sai. | Resource server/client validation reject theo vai trò. |
| **SEC16** | Access token hết TTL nhưng local draft còn. | Auth-required cho API; draft giữ theo policy, không dùng master key. |
| **SEC17** | Hai refresh operations đồng thời trên một R1. | Serialized/single-flight policy, không corrupt rotation state. |
| **SEC18** | Logout A, login B, late callback A. | Không dùng A token để gửi request B hoặc render A data. |

### 18.3. SEC19–SEC27: Android Keystore và lifecycle

| ID | Tình huống kiểm | Expected / bằng chứng |
| --- | --- | --- |
| **SEC19** | Global storage admin secret đưa vào Android Keystore. | Thiết kế vẫn sai: secret rộng đã tới client. |
| **SEC20** | Device generates private EC signing key. | Public key enroll đúng user/device, private non-exportable khi hỗ trợ. |
| **SEC21** | Android hardware-backed/StrongBox unavailable. | App fallback theo risk policy, không giả hardware-backed PASS. |
| **SEC22** | Android restore ciphertext mà Keystore key mất. | Reauth/recovery, không crash/giải mã bằng embedded key. |
| **SEC23** | Access token xuất hiện trong Logcat qua OkHttp debug. | Redaction test fail tới khi scrub headers. |
| **SEC24** | Upload client tự gắn FieldNotes token vào storage hostname. | Detect credential leak to wrong origin; separate HTTP clients. |
| **SEC25** | Android WorkManager OP-17 sau user A logout. | Không upload với B credential; owner scope/policy đúng. |
| **SEC26** | APK source sạch nhưng generated assets chứa key. | Final-artifact scanner phát hiện; blocker. |
| **SEC27** | Android app process death khi refresh token đang rotate. | Không resurrect stale R1 gây refresh race; recovery policy rõ. |

### 18.4. SEC28–SEC36: iOS Keychain, Secure Enclave và scene

| ID | Tình huống kiểm | Expected / bằng chứng |
| --- | --- | --- |
| **SEC28** | iOS static Swift constant là confidential secret. | IPA review/phân loại blocker. |
| **SEC29** | Keychain lưu user refresh token theo accessibility policy. | Không nằm trong UserDefaults/plist, đọc/ghi/xóa đúng. |
| **SEC30** | Keychain item unavailable while device locked. | UI/background task xử lý auth-required/deferred đúng. |
| **SEC31** | iOS reinstall, Keychain item còn theo platform behavior. | Session policy không giả uninstall là revocation. |
| **SEC32** | Secure Enclave unavailable on target device. | Fallback/device policy, không giả hardware feature universally. |
| **SEC33** | SwiftUI task bị hủy lúc token refresh. | Session owner xử lý/cancel/restore đúng transaction. |
| **SEC34** | Scene S1 đóng, scene S2 còn của user khác. | Không để S1 token/cache bị S2 dùng do singleton. |
| **SEC35** | APNs provider `p8` private key được thêm vào IPA. | Release blocker, private key server-only. |
| **SEC36** | iOS auth browser callback từ transaction khác. | Reject state/nonce mismatch, no account confusion. |

### 18.5. SEC37–SEC45: backend authorization và temporary capabilities

| ID | Tình huống kiểm | Expected / bằng chứng |
| --- | --- | --- |
| **SEC37** | Gọi cấp upload URL chỉ với public client ID. | Reject unauthenticated, không cấp capability. |
| **SEC38** | A request R-101 với token hợp lệ. | Nếu role/quota/version hợp lệ, chỉ cấp scoped capability. |
| **SEC39** | B request R-101 của A. | Reject theo ACL, không lộ report metadata. |
| **SEC40** | Signed URL PUT cho object A dùng DELETE hoặc GET. | Reject method vượt scope. |
| **SEC41** | Signed URL cho object A dùng PUT object B. | Reject key/object khác. |
| **SEC42** | Capability 180s, request sau expiry. | Expired request reject theo provider contract. |
| **SEC43** | Upload object vượt size/MIME policy. | Provider hoặc finalize reject/quarantine theo thiết kế. |
| **SEC44** | OP-17 retry cùng intent sau lost response. | One logical intent, no duplicate object/receipt. |
| **SEC45** | OP-17 retry với reportId/metadata khác. | Conflict/reject, không silently reuse capability. |

### 18.6. SEC46–SEC54: dịch vụ ngoài và integrity signals

| ID | Tình huống kiểm | Expected / bằng chứng |
| --- | --- | --- |
| **SEC46** | FCM client config chứa project ID/public key. | Phân loại đúng public SDK config, kiểm rules/quotas. |
| **SEC47** | FCM HTTP v1 service credential trong APK. | Release blocker; server-only sending credentials. |
| **SEC48** | Payment client gửi `purchased=true` không receipt. | Backend không tự cấp Premium. |
| **SEC49** | Payment webhook signing secret trong client. | Reject design; server verification. |
| **SEC50** | Maps API key có API restrictions thiếu. | Triage quota/billing/abuse, hạn chế theo provider. |
| **SEC51** | Play Integrity token tự xác nhận PASS phía client. | Backend phải verify và bind request, client trust alone FAIL. |
| **SEC52** | App Attest evidence bị replay hoặc nonce sai. | Backend reject theo protocol/counter/freshness. |
| **SEC53** | Device attested nhưng B request A report. | ACL reject bất kể integrity verdict. |
| **SEC54** | HMAC signature dùng global hardcoded `APP_SECRET`. | Không coi đó là proof-of-possession device-bound. |

### 18.7. SEC55–SEC63: CI/CD, release và incident

| ID | Tình huống kiểm | Expected / bằng chứng |
| --- | --- | --- |
| **SEC55** | Secret scanner chạy trên source, không scan artifact. | Release coverage thiếu, artifact scan NOT RUN. |
| **SEC56** | CI env production key in vào build log. | Fail leak/redaction/security policy. |
| **SEC57** | Dummy token trong internal APK. | Scanner bắt canary, không in nguyên chuỗi vào output. |
| **SEC58** | Public OAuth ID bị scanner báo như secret. | Triage false positive, không disable scanner toàn repo. |
| **SEC59** | Repo history từng commit real key. | Rotation/revocation kể cả đã xóa commit. |
| **SEC60** | Production signing private key nằm trong IPA. | Release blocker + credential incident. |
| **SEC61** | Rotate backend key rồi app v1.9 còn dùng key cũ. | API không chấp nhận credential cũ, client migration an toàn. |
| **SEC62** | Secret manager backend unavailable. | Không fallback admin key ở client, báo offline/retry. |
| **SEC63** | Leaked credential audit window chỉ còn vài giờ. | Báo coverage UNKNOWN, không kết luận no abuse. |

### 18.8. SEC64–SEC72: đa nền tảng, privacy và offline

| ID | Tình huống kiểm | Expected / bằng chứng |
| --- | --- | --- |
| **SEC64** | Flutter `--dart-define` mang server key. | Key đi vào client artifact, sai boundary. |
| **SEC65** | React Native env bundled JS chứa admin token. | Sai boundary, refactor backend mediation. |
| **SEC66** | KMP common constants chứa vendor private secret. | Android/iOS artifacts đều cần kiểm, không gọi shared code safe. |
| **SEC67** | Native plugin C++ che key dưới XOR. | Không giải quyết static/runtime exposure. |
| **SEC68** | Signed URL xuất hiện trong crash breadcrumb. | Redact query/capability và kiểm telemetry. |
| **SEC69** | D-17 offline, upload URL cũ hết hạn. | Giữ OP-17, xin capability mới sau reauth, không persist URL lâu. |
| **SEC70** | A logout và B login khi URL A còn TTL. | B không được cấp A quyền; nhận diện residual URL expiry risk. |
| **SEC71** | Chỉ unit tests PASS, chưa thử APK/IPA server ACL. | Report đúng artifact/backend NOT RUN, không claim security complete. |
| **SEC72** | Release gate kiểm toàn bộ kiến trúc/capability/rotation. | Có evidence, owners, blockers và residual risk rõ. |

### 18.9. Evidence minh họa cho SEC39 — cross-account

~~~text
Case ID: SEC39
Layer: backend authenticated integration test
Fixture: tenant T-1, user A owns R-101, user B owns R-202
Before: no upload intent for B on R-101
Action: B calls createUploadIntent for R-101
Expected:
  denied access (policy 403 or masked 404);
  no presigned URL in response;
  no cloud object/intent created for B on A report;
  sanitized audit record.
Actual: [fill from test run]
Result: PASS / FAIL / NOT RUN
Evidence: redacted requestId and backend test assertions
~~~

### 18.10. Coverage không thể thay bằng một biểu đồ

Mỗi test case cần kết luận đúng layer:

~~~text
SOURCE_SCAN:
FINAL_APK_SCAN:
FINAL_IPA_SCAN:
RUNTIME_LOG_REDACTION:
OAUTH_PKCE_INTEGRATION:
ANDROID_KEYSTORE_LIFECYCLE:
IOS_KEYCHAIN_LIFECYCLE:
BACKEND_USER_ACL:
SIGNED_URL_SCOPE_TTL:
SERVER_IDEMPOTENCY:
CI_SECRET_ACCESS:
INCIDENT_ROTATION_EXERCISE:
~~~

Không điền PASS từ **Expected** hoặc các code snippet chưa chạy; test runner và reviewer phải ghi Actual, test environment và sanitized evidence.

## 19. Bài thực hành FieldNotes: bỏ khóa quản trị khỏi bản cài và kiểm toàn bộ flow

### 19.1. Đề bài và dữ liệu giả độc lập

Nhóm phát triển FieldNotes nhận phản ánh: **bản Android/iOS internal từng nhúng cloud storage admin key** để upload ảnh. Nhiệm vụ là thiết kế lại API, sửa client, viết tests phòng thủ và lập response plan. Không lấy một đoạn code mẫu trong bài làm bằng chứng đã xóa key khỏi bản phân phối thật.

| Fixture | Giá trị | Quy tắc |
| --- | --- | --- |
| Tenant | `T-1` | Môi trường test không có dữ liệu thật. |
| User A | `user-A` | Có quyền đọc/ghi R-101. |
| User B | `user-B` | Có quyền R-202, **không** có quyền R-101. |
| Report | `R-101` | Biên bản cần ảnh chứng cứ. |
| Local draft | `D-17` | Ghi local offline, owner A. |
| Operation ID | `OP-17` | Một logical upload của A/R-101. |
| Upload intent | `UP-17` | Backend quản lý, object key tự sinh. |
| Source image | `IMG-17`, 2.000.000 bytes | Ảnh fixture, không phải ảnh người dùng. |
| MIME | `image/jpeg` | Client khai báo, server kiểm lại. |
| Provider secret | `<SERVER_SECRET_NEVER_SHIPPED>` | Không có giá trị thật. |
| Public client ID | `fieldnotes-mobile-public` | Không phải proof of authentication. |
| Capabilities | HTTP PUT đúng một object, TTL 180 giây | Giới hạn method/object/headers theo provider. |
| Test signed URL | `<SIGNED_URL_REDACTED>` | Không có chữ ký thật; không được log. |
| Server-issued time | `2030-01-01T10:00:00Z` | Đồng hồ giả trong unit tests. |
| Expiry | `2030-01-01T10:03:00Z` | +180 giây, giả định không có leeway. |
| Staging server | Synthetic identity provider, DB và storage mock | Không test credential sản xuất. |

Tất cả phần A–L là **kịch bản độc lập**, trừ khi phần đó mô tả timeline rõ. Không cộng số URL, số uploads, account switches của nhánh này vào nhánh khác.

### 19.2. Phần A — Phân loại 10 loại cấu hình

Chọn vị trí phù hợp và lý do cho:

~~~text
1. OAuth public client_id
2. OIDC issuer URL
3. Cloud storage admin access key
4. APNs provider p8 signing private key
5. FCM project identifier
6. FCM HTTP v1 service account private key
7. User A short-lived access token
8. User A rotating refresh token
9. Per-install hardware-backed device private key
10. Upload signed PUT capability for R-101 with TTL 180s
~~~

Đầu ra A: bảng **public config / server-only secret / user or device credential / short-lived capability**, nơi lưu, TTL, revocation/rotation và lý do. Không dùng `Keychain` làm đáp án chung cho tất cả.

### 19.3. Phần B — Sửa kiến trúc quyền storage

Cho graph sai:

~~~text
App binary -> embedded shared admin key -> Storage account.
Any app installation can attempt broad storage operations.
~~~

Yêu cầu vẽ graph đúng:

1. Mobile đăng nhập với OAuth public client + PKCE.
2. Backend xác minh user A và quyền với R-101.
3. Backend giữ workload identity và ký capability hạn hẹp.
4. Client upload đúng object trong TTL.
5. Backend finalize sau kiểm object/owner/receipt.

**Bài nộp B:** sơ đồ trust boundary và 5 điều kiện server phải từ chối request. Không được giải bằng “encrypt API key rồi lưu trong binary”.

### 19.4. Phần C — Đăng nhập public client

Giả sử verifier random của một transaction đã được sinh qua CSPRNG. Người học mô tả:

~~~text
Authorization request:
  client_id = fieldnotes-mobile-public
  response_type = code
  code_challenge_method = S256
  code_challenge = BASE64URL(SHA256(code_verifier))
  state = unique per login transaction
  OIDC nonce = unique if required
  redirect_uri = exact registered URI
Token exchange:
  same code_verifier, code and redirect_uri
  no embedded client_secret
~~~

Nêu điều gì xảy ra nếu state/nonce sai, verifier bị đổi hoặc redirect URI không match. Không cần tạo secret thật, không paste verifier/token vào bài nộp.

### 19.5. Phần D — Tính TTL đúng thời điểm

Backend phát `UP-17` lúc 10:00:00 UTC, hết hạn lúc 10:03:00 UTC, không có leeway cho bài toán số học.

~~~text
D1: request at 10:02:59 UTC.
D2: request at 10:03:01 UTC.
D3: app remains offline until 10:10:00 UTC.
~~~

Yêu cầu phân loại request **còn trong cửa sổ TTL hay đã quá hạn**, giải thích client phải làm gì với D3. Chú ý: trong thực tế provider có thời điểm xác minh khác, network RTT/clock skew, vì vậy cần test boundary theo provider contract.

### 19.6. Phần E — Mất response sau khi server tạo intent

~~~text
E0: user A has D-17 local draft and OP-17 PENDING.
E1: create intent for OP-17 succeeds on backend (UP-17).
E2: client loses API response before seeing upload capability.
E3: client retries create intent with same OP-17.
Expected:
  one logical operation and one authorized object target;
  no new unrelated upload and no master key exposure.
~~~

Yêu cầu nêu **server-side unique constraint/transaction** và response idempotency. Một URL được ký lại với TTL mới có thể khác chữ ký/chuỗi URL mà vẫn cùng logical upload intent; test không bắt mọi byte URL phải giống nhau nếu contract không quy định.

### 19.7. Phần F — Mất mạng rồi đổi tài khoản

~~~text
Baseline F:
  A owns D-17, R-101 and OP-17 PENDING.
T0: A stores D-17 locally.
T1: network unavailable; no capability can be requested.
T2: A logs out; B logs in.
T3: network returns, worker sees OP-17.
~~~

Yêu cầu xác định worker có được gửi OP-17 bằng token B không; dữ liệu A có thể giữ/xóa theo policy nào; B có được xem R-101 không; khi A login lại thì OP-17 được reconcile ra sao. **Tách quyền UI/cache, session credential, durable job và backend ACL** thay vì chỉ dừng worker rồi coi vấn đề đã giải.

### 19.8. Phần G — Android Keystore restore

~~~text
Android test device:
  user A refresh token encrypted with a Keystore-backed key.
  Encrypted local state is restored, but the Keystore key is not.
~~~

Yêu cầu thiết kế app khi token không giải mã được: reauth, clear invalid credential, bảo toàn draft theo policy độc lập, không fallback sang hardcoded admin key. Phân biệt **local secure storage fail** với **backend user authorization fail**.

### 19.9. Phần H — iOS Keychain policy

Chọn giữa khả năng cần background access sau lần unlock đầu và chính sách yêu cầu device phải đang unlocked. Nêu tradeoff accessibility classes, token encryption/ThisDeviceOnly và token đã revoke trên server. Test logout, reinstall, device restore (môi trường thử) và Scene B khi account thay đổi.

### 19.10. Phần I — Triage scanner findings

Giả lập kết quả scanner:

~~~text
I1: "fieldnotes-mobile-public" in Android assets.
I2: fake storage-admin secret canary in test-only BuildConfig.
I3: Google/Firebase client project ID in config.
I4: server private signing key accidentally copied into IPA.
I5: signed upload URL with query signature in crash breadcrumbs.
~~~

Yêu cầu phân loại **public/restricted config**, **canary coverage**, **genuine blocker**, **runtime/log capability exposure** và nêu cách báo cáo **không paste secret thật**. Test release artifact riêng với internal canary artifact.

### 19.11. Phần J — Incident giả định bản 1.9 đã phát hành

~~~text
10:00 UTC: security team reports admin key in mobile v1.9.
10:05 UTC: backend still accepts this key.
10:20 UTC: new binary v2.0 has removed literal.
11:00 UTC: some users still have v1.9 installed.
~~~

Yêu cầu: xác định **lỗ hổng còn tồn tại ở 10:20/11:00**, ai phải revoke, phải migrate backend thế nào, kiểm cloud access logs ra sao và app cũ sẽ phản hồi thế nào khi key bị vô hiệu. Không dùng credential thật trong buổi diễn tập.

### 19.12. Phần K — Chứng minh flow mà không lộ bearer token

Thiết kế bảng test ba tầng:

~~~text
K1 Artifact scanner:
   Final APK/IPA no server admin key -> Actual ...

K2 Backend ACL:
   B token requests R-101 upload intent -> denied -> Actual ...

K3 Capability:
   A gets one object PUT, TTL 180s; wrong method/key/expiry denied.
   Finalize only after verifying object -> Actual ...
~~~

Nêu vì sao K1 PASS **không thay** K2/K3. Nếu chưa chạy device, staging API hoặc final artifact inspection, ghi NOT RUN.

### 19.13. Phần L — Báo cáo và evidence

~~~text
Report: FIELDNOTES-NO-EMBEDDED-MASTER-SECRET
Platform: Android/OS/build and iOS/OS/build
Artifact IDs: APK/AAB/IPA exact hashes (not credentials)
Mobile public configuration:
Identity provider and PKCE test:
Backend user ACL A/B and tenant:
Temporary capability object/method/TTL:
Server object verification/finalization:
Account switch/logout/refresh rotation:
CI secret handling and signing:
Scanner findings: type/file/redacted fingerprints only
Actual execution status by layer:
PASS / FAIL / NOT RUN / N/A:
Remaining threats and mitigation owners:
~~~

Một báo cáo an toàn **không bao gồm raw bearer tokens, service-account JSON, APNs private key, full presigned URL hoặc người dùng thật**. Có thể đính kèm log đã scrub và assertion của mock/staging service.

### 19.14. Tự đối chiếu: kết quả mong đợi, không phải Actual

- **A:** (1) public OAuth client ID, (2) public issuer URL, (3) server-only admin secret, (4) server-only APNs provider signing key, (5) public Firebase project identifier, (6) server-only FCM private key, (7) user-scoped short-lived access credential, (8) high-value rotating user refresh token bảo vệ bằng OS secure storage, (9) device-generated private key không export nếu có thể, (10) temporary bearer capability không log/persist lâu. Không dùng cùng một chính sách cho mọi mục.
- **B:** App có thể request **upload intent** bằng user access token; backend kiểm issuer/audience/actor/tenant/report ACL, quota và version; server giữ signer/IAM, trả capability **một method/object/TTL**, finalize sau object validation. Thiếu auth, B truy cập A, content vượt giới hạn, object path khác và expired/invalid capability đều phải bị từ chối theo tầng.
- **C:** `code_verifier` mới cho mỗi transaction, `S256` challenge, state/nonce/redirect validation; mismatch phải reject. **Không có shared client_secret trong APK/IPA**.
- **D:** TTL 180 giây: 10:02:59 UTC **chưa hết hạn** theo giả định; 10:03:01 UTC **đã hết hạn**; offline tới 10:10:00 UTC cần **xin capability mới** sau xác thực và kiểm quyền, vẫn giữ D-17/OP-17.
- **E:** Retry cùng **OP-17**, backend DB constraint + transaction ngăn duplicate intent; có thể phát signed URL mới cho cùng upload logical object nếu link trước expired, nhưng không tạo báo cáo/attachment business thứ hai.
- **F:** Worker **không được gửi OP-17 của A bằng token B**. B chỉ xem R-202; D-17 và A cache giữ hoặc xóa theo logout/retention policy đã định, không tự chuyển owner. Khi A login lại, revalidate session/ACL, xin capability mới và reconcile OP-17 theo receipt.
- **G:** Android restore missing Keystore key → không giải mã refresh token, loại stale credential/re-auth, giữ draft đúng storage policy; không fallback shared admin secret.
- **H:** Keychain accessibility phải hợp nền: `WhenUnlockedThisDeviceOnly` cho use case cần khóa khi device locked; `AfterFirstUnlockThisDeviceOnly` có thể hỗ trợ một số background accesses sau mở khóa đầu, với tradeoff. Server revoke không thay bằng xóa local item; reinstall/restore cần test.
- **I:** I1 public client ID, I3 project ID thường public config cần rules/quota; I2 **dummy canary** chỉ để thử scanner, không dùng làm credential; I4 server private key là **release blocker/incident**, revoke/rotate; I5 signed URL log exposure cần redact, TTL/scope giảm rủi ro, điều tra.
- **J:** Lúc 10:20 bản mới đã xóa literal nhưng **credential cũ vẫn có hiệu lực** nếu server/provider chưa revoke. Lúc 11:00 app v1.9 còn tồn tại không phải lý do cho phép key sống tiếp; revoke/rotate server-side, kiểm affected artifacts/audit và cung cấp migration/update UX an toàn.
- **K:** K1 chứng minh một lớp static final-artifact; K2 chứng minh backend B không truy cập A; K3 chứng minh scope/expiry/finalization. **Không lớp nào thay được lớp khác**. L chưa có Actual thì tất cả trạng thái tương ứng **NOT RUN**, không PASS.
- **L:** Báo cáo ghi test layer, exact artifact/backend versions, synthetic fixtures, Expected/Actual, sanitized evidence và residual risks; không chép credentials thật vào file nộp.

### 19.15. Mười câu hỏi mở rộng

1. Nếu signed URL được cấp khi A còn quyền nhưng quyền A bị revoke ngay sau đó, URL có thể còn dùng được không và backend nên xử lý finalize thế nào?
2. Nếu server không hỗ trợ giới hạn kích thước ở lúc ký URL, cần kiểm soát dung lượng/chi phí/quarantine ở đâu?
3. Nếu hai app instances cùng retry OP-17 sau lost response, cần DB constraint nào?
4. Tại sao app attestation PASSED không cho phép bỏ report owner ACL?
5. Vì sao dùng `keychain` để lưu cùng một master key trên mọi thiết bị vẫn sai?
6. Vì sao public Maps key có thể hiện trong APK nhưng cloud storage admin key không được hiện?
7. Nếu app nhận signed URL qua backend, debug logger có thể lộ dữ liệu ở đâu?
8. Điều gì xảy ra nếu token refresh rotation R1→R2 bị process death trước khi local store nhận R2?
9. Có nên giữ một signed URL 30 ngày để upload khi offline? Vì sao?
10. Nếu scanner chỉ chạy source mà không chạy IPA final, còn loại rủi ro nào chưa được kiểm?

**Phần tự đối chiếu không chứng minh build đã an toàn.** Khi thực hành, người học phải dùng thiết bị, backend staging, artifact thử và chính sách IAM mình được phép quản lý để thu Actual; không sử dụng tài khoản/credential của người khác.

## 20. Checklist nghiệm thu, runbook và các tiêu chí chặn phát hành

### 20.1. Phân loại credential

- [ ] Có inventory public IDs, API keys, user tokens, device private keys, server secrets và signing credentials.
- [ ] Mỗi secret có owner, scope, TTL/rotation/revocation và blast radius.
- [ ] Public `client_id` không bị dùng như yếu tố xác thực.
- [ ] Public Maps/Analytics SDK key được hạn chế API/app/quota theo provider.
- [ ] Không có cloud admin key, OAuth confidential-client secret, service account private key trong app.
- [ ] Không có APNs provider private key hoặc FCM send service credentials trong mobile app.
- [ ] Không có payment webhook/publisher private signing key trong APK/IPA.
- [ ] Không xem obfuscation, base64, XOR, native C++ hoặc remote config là secret vault.
- [ ] Không đưa private app signing key vào artifact phân phối.

### 20.2. Android và đa nền tảng: final artifact

- [ ] Scan **final APK/AAB** gồm generated source/resources, manifest, assets và native libraries.
- [ ] Kiểm Gradle BuildConfig/manifest placeholders không nhận server-grade secret từ CI.
- [ ] Không đặt private key trong `res/raw`, asset JSON, JNI constants hoặc Dynamic Feature.
- [ ] Flutter `--dart-define`, asset config và Dart compiled values chỉ chứa public configs.
- [ ] React Native JS bundle/Expo public env chỉ chứa public config.
- [ ] KMP shared constants không mang server credential sang cả Android/iOS.
- [ ] Scanner report redact values, phân biệt public client key với private credential.
- [ ] Debug/internal/staging variants cũng dùng IAM và synthetic data, không chia production admin key.

### 20.3. iOS: final artifact và local token

- [ ] Scan **final IPA** gồm Info.plist, embedded frameworks, asset catalogs và Mach-O strings.
- [ ] Không nhúng OAuth confidential-client secret trong `xcconfig`, Swift constants hoặc compiler flags.
- [ ] Keychain chỉ lưu session/user/device credentials thích hợp, không lưu master server secret dùng chung.
- [ ] `kSecAttrAccessible`/ThisDeviceOnly policy phù hợp background/backup/restore use case.
- [ ] Keychain item missing/inaccessible dẫn đến reauth an toàn, không embedded fallback.
- [ ] Secure Enclave support, attestation enrollment và key-loss recovery được test trên target devices.
- [ ] Reinstall/uninstall và device restore không được xem là cơ chế revoke toàn bộ server session.
- [ ] Không có raw token trong crash, console, analytics hoặc UIScene state.

### 20.4. OAuth/OIDC và phiên

- [ ] Public mobile client dùng Authorization Code + PKCE S256 theo IdP/SDK.
- [ ] Verifier CSPRNG **mỗi transaction**, không một value hardcoded chia sẻ.
- [ ] State/nonce/redirect URI/issuer/audience/expiry được validate theo flow.
- [ ] Ưu tiên system-browser authentication với registered redirects.
- [ ] Không gửi `client_secret` nhúng từ mobile tới token endpoint.
- [ ] Refresh token rotation/revocation/reuse detection được kiểm theo provider support.
- [ ] Concurrent refresh được serialize/đảm bảo single-flight theo session.
- [ ] A→B không gửi token A từ interceptor/cache sau account switch.
- [ ] Logout xóa credential local và revoke remote theo policy.
- [ ] Expired/revoked user không được dùng shared service key để tiếp tục upload.

### 20.5. Backend authority và object ACL

- [ ] API cấp capability yêu cầu user/session authentication.
- [ ] API không cấp quyền chỉ vì biết public client ID hoặc app-version header.
- [ ] Xác minh issuer/audience/expiry/token signature theo thư viện tin cậy.
- [ ] Actor lấy từ verified session, không body `actorId` do client khai.
- [ ] Kiểm quyền report/tenant/quota/version; ngăn IDOR/BOLA.
- [ ] Backend có IAM tối thiểu cho object operations, tránh wildcard admin.
- [ ] Workload identity/managed role được ưu tiên nếu provider hỗ trợ.
- [ ] Service secret manager không expose values cho public app.
- [ ] Rate limits/quota/abuse alerts có phân vùng user/tenant.
- [ ] Logs/audit chứa ID và policy outcome, không raw secrets.

### 20.6. Signed URL/capability

- [ ] Capability chỉ đúng một method, object/key và TTL theo provider contract.
- [ ] Content type/size/digest policy được enforce ở signer, storage hoặc finalize đúng năng lực.
- [ ] Signed URL được xem là bearer credential trong thời gian hiệu lực.
- [ ] Không log full URL query signature hoặc đưa vào deep link/push/crash breadcrumbs.
- [ ] Không persist signed URL trong durable outbox; xin mới sau expiry/online.
- [ ] Client storage upload không tự gắn FieldNotes bearer token vào third-party hostname.
- [ ] Intent creation và finalize idempotent theo operationId, có DB transaction/constraint.
- [ ] Backend verify object existence/size/type/owner/scan trước khi ACKED.
- [ ] User A logout không được cấp capabilities mới bằng token B.
- [ ] Nhận diện residual URL lifetime sau revoke/logout nếu provider không revoke tức thì.
- [ ] Retry/multipart/partial upload có cleanup orphaned objects và cost controls.

### 20.7. Attestation, device keys và defense in depth

- [ ] Play Integrity/App Attest được verify ở backend khi áp dụng.
- [ ] Nonce/challenge/request binding/expiration/replay protection theo provider specification.
- [ ] Device attestation không thay authenticated user và per-object ACL.
- [ ] Có policy cho device không hỗ trợ hoặc false positive, không fallback admin key.
- [ ] Keystore/Secure Enclave key được tạo per-device và enroll đúng account nếu dùng.
- [ ] DPoP/proof-of-possession chỉ triển khai khi cả issuer/resource server hỗ trợ đủ profile.
- [ ] TLS/certificate pinning/obfuscation là lớp bổ trợ, không được gọi là secret confidentiality của binary.

### 20.8. CI/CD và response

- [ ] CI secrets chỉ cấp cho jobs có quyền, không cho untrusted PR builds.
- [ ] Release signing keys tách khỏi app bundle, có audit/rotation/recovery.
- [ ] Không echo secret ở command line/log/artifacts hoặc report scanner.
- [ ] Repo, generated source, final APK/AAB/IPA và runtime log được scan/review.
- [ ] Public config allowlist không che true secret findings.
- [ ] Có runbook revoke/rotate cho mỗi credential có giá trị rộng.
- [ ] Có quy trình tìm affected legacy app versions và old API endpoints.
- [ ] Có staging test xác nhận credential cũ đã bị server từ chối sau revoke.
- [ ] Có incident audit về cloud costs/object access/data integrity khi lộ key.
- [ ] Không dùng secret thật cho positive-control scanner tests.

### 20.9. Test layers và báo cáo

- [ ] SEC01–SEC72 có Expected/Actual/evidence và status PASS/FAIL/NOT RUN/N/A.
- [ ] Test public client ID-only bị từ chối ở API.
- [ ] Test actor A/B và report ownership không dựa UI list visibility.
- [ ] Test signed URL wrong method/key/expiry và finalize invalid object.
- [ ] Test lost response, concurrent OP-17 và payload mismatch.
- [ ] Test restore Keystore/Keychain và refresh rotation theo OS.
- [ ] Test logout/revoke/offline không làm mất draft hoặc chuyển quyền giữa A/B.
- [ ] Test scanner trên artifact **phát hành thực**, không chỉ repo.
- [ ] Bằng chứng không lộ token/full presigned URL/PII.
- [ ] Test không chạy được ghi NOT RUN, không đánh dấu PASS suy từ code.

### 20.10. Runbook: phát hiện khóa server trong APK/IPA

~~~text
1. Stop publishing the affected artifact pending incident triage.
2. Classify credential and determine current privileges.
3. Preserve safe evidence without copying plaintext secret.
4. Rotate/revoke at server/provider, adjust IAM and monitor.
5. Remove client dependency on credential; add backend mediation.
6. Check prior versions/CI caches/repo history/releases.
7. Rebuild and scan final distributed package.
8. Test anonymous/client-ID-only API requests are denied.
9. Test A/B owner ACL, scoped capabilities and signed URL TTL.
10. Report incident state and residual risk with no secret values.
~~~

**Xóa chuỗi trong source không đủ** nếu credential vẫn hợp lệ ở cloud hoặc bản cũ còn được sử dụng.

### 20.11. Runbook: signed URL xuất hiện trong log

~~~text
1. Determine whether URL is still active and what object/method it grants.
2. Restrict access to log artifacts and stop further logging.
3. Revoke or wait for short expiry as supported by provider.
4. Inspect whether object was uploaded/read unexpectedly.
5. Redact Authorization and full query signatures in HTTP logging.
6. Avoid logging sensitive URLs in crash/analytics/push/deep links.
7. Re-test with synthetic short-lived capability in staging.
8. Review TTL/one-object scope and incident response policy.
~~~

Không tin rằng xóa log đã thu hồi quyền của capability; nó có thể đã bị sao chép trước đó.

### 20.12. Runbook: tài khoản B nhận response liên quan A

~~~text
1. Reproduce with synthetic A/R-101 and B/R-202.
2. Inspect current session generation and token-owner mapping.
3. Check HTTP interceptor refresh/Authorization cache.
4. Check background worker/outbox owner and signed URL state.
5. Reject stale callbacks and stop A operations under B identity.
6. Check backend per-report/tenant ACL, not only UI state.
7. Verify A data isolation and correct B functionality.
8. Add session-switch and process-recreation regression tests.
~~~

Một client-side cache bug có thể làm lộ UI data; một backend ACL bug có thể cho B tải ảnh trực tiếp. Phải kiểm **cả hai lớp**.

### 20.13. Runbook: backend secret manager outage

~~~text
1. Confirm workload identity/secret manager availability.
2. Do NOT expose a global fallback secret to public clients.
3. Return an accurate temporary unavailable/error status.
4. Preserve locally saved drafts and pending operations.
5. Apply bounded retries and operational recovery policy.
6. Restore server identity with least privilege.
7. Verify old compromised credentials remain revoked.
8. Re-check API authorization and capability issuance.
~~~

Tính sẵn sàng không được mua bằng việc vô hiệu hóa ranh giới secret của toàn hệ thống.

### 20.14. Mười hai câu hỏi chặn phát hành

1. APK/AAB/IPA cuối cùng có chứa **bất kỳ** credential cấp quyền quản trị server không?
2. BuildConfig, Info.plist, JS/Dart bundles và native libraries đã được kiểm chưa?
3. App có dùng OAuth public client và PKCE thay vì nhúng `client_secret` không?
4. IdP/server có kiểm issuer, audience, state/nonce/redirect và TTL đúng vai trò không?
5. Cloud storage credentials có nằm ở backend workload/secret manager với IAM tối thiểu không?
6. API cấp signed URL có kiểm user/tenant/report ACL không?
7. Signed URLs có scope nhỏ, TTL ngắn, không log và finalize verification không?
8. User B có thể truy cập R-101 của A chỉ bằng reportId không?
9. Token A có bị dùng bởi worker/interceptor sau khi B đăng nhập không?
10. Secret từng nhúng trong bản cũ có được **revoke/rotate** thay vì chỉ xóa literal không?
11. CI và scanner có kiểm final artifacts, signing keys và log exposure không?
12. Có Actual/evidence từ các test quan trọng, hay chỉ có code review và planned matrix?

Nếu một **server-wide secret vẫn được phân phối trong binary**, hoặc backend chỉ dựa vào client-held key để cấp quyền xuyên người dùng, đó là **rủi ro kiến trúc cần chặn trước phát hành**. Một test UI đăng nhập thành công không thay thế các kiểm soát này.

## 21. Tài liệu tham khảo, câu hỏi củng cố và kết luận

### 21.1. OAuth/OIDC và mô hình public client

- [RFC 8252 — OAuth 2.0 for Native Apps](https://www.rfc-editor.org/rfc/rfc8252): đặc điểm native public client, redirect URI, external browser và PKCE.
- [RFC 7636 — Proof Key for Code Exchange](https://www.rfc-editor.org/rfc/rfc7636): verifier/challenge, S256, ngăn một số kiểu authorization-code interception.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): các khuyến nghị bảo mật OAuth, token/refresh and client model.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession](https://www.rfc-editor.org/rfc/rfc9449): DPoP và sender-constrained token behavior.
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html): ID token, nonce và các thông số authentication.
- [AppAuth for Android](https://github.com/openid/AppAuth-Android): thư viện OAuth/OIDC client tham khảo (không phải Android OS API).
- [AppAuth for iOS/macOS](https://github.com/openid/AppAuth-iOS): thư viện auth session tham khảo cho Apple platforms.

**Lưu ý:** Đọc đúng thông số và token profile của IdP đang dùng. PKCE không thay authentication của người dùng, không biến client_id thành secret và không thay backend ACL.

### 21.2. Android: Keystore, app integrity, backup và phân phối

- [Android Developers — Android Keystore system](https://developer.android.com/privacy-and-security/keystore): key generation/storage và hardware protection theo khả năng thiết bị.
- [Android Developers — Play Integrity API](https://developer.android.com/google/play/integrity): integrity tokens và backend verification.
- [Android Developers — Back up user data with Auto Backup](https://developer.android.com/identity/data/autobackup): dữ liệu backup/restore và policy.
- [Android Developers — App signing](https://developer.android.com/studio/publish/app-signing): signing keys, Play App Signing và upload key.
- [Android Developers — Security best practices](https://developer.android.com/privacy-and-security/security-best-practices): bảo vệ data và app security defense in depth.
- [Google Identity — OAuth 2.0 for Mobile & Desktop Apps](https://developers.google.com/identity/protocols/oauth2/native-app): hướng dẫn client OAuth theo provider.

Keystore/hardware-backed support, KeyGenParameterSpec, backup rules, Play Integrity verdicts và Android signing workflows phụ thuộc API/device/service versions. **Không coi một key Keystore không export được là authorization decision của server.**

### 21.3. Apple: Keychain, Secure Enclave và App Attest

- [Apple Developer — Keychain Services](https://developer.apple.com/documentation/security/keychain_services): credential storage, access policies và Secure Transport interfaces.
- [Apple Developer — Security framework](https://developer.apple.com/documentation/security): Secure Enclave/key generation, SecItem APIs và platform capabilities.
- [Apple Developer — DeviceCheck / App Attest](https://developer.apple.com/documentation/devicecheck): attestation và kiểm app/device instance theo Apple protocol.
- [Apple Developer — ASWebAuthenticationSession](https://developer.apple.com/documentation/authenticationservices/aswebauthenticationsession): system authentication session cho OAuth/OIDC.
- [Apple Developer — UserNotifications](https://developer.apple.com/documentation/usernotifications): client push registration và APNs server integration.
- [Apple Platform Security](https://support.apple.com/guide/security/welcome/web): Keychain/Secure Enclave/platform security models.

Đọc các hướng dẫn theo **iOS/Xcode/Swift deployment version thực tế**, đặc biệt Keychain accessibility, background use, App Attest availability, actor isolation và session restoration. Keychain không phải nơi đặt APNs provider p8 key của backend.

### 21.4. Cloud capabilities và vendor configurations

- [Google Cloud Storage — Signed URLs](https://cloud.google.com/storage/docs/access-control/signed-urls): cơ chế tạo và sử dụng signed URLs theo Google Cloud.
- [Amazon S3 — Presigned URLs](https://docs.aws.amazon.com/AmazonS3/latest/userguide/using-presigned-url.html): URL quyền tạm, expiry và policy constraints theo AWS.
- [Firebase — Authorize send requests](https://firebase.google.com/docs/cloud-messaging/auth-server): server-side FCM credentials và HTTP v1 send API.
- [Firebase — Config files and objects](https://firebase.google.com/docs/projects/learn-more#config-files-objects): phân biệt Firebase client configuration và secret của server.
- [Google Cloud — Workload Identity Federation](https://cloud.google.com/iam/docs/workload-identity-federation): workload auth không cần private service-account key file.
- [AWS IAM — Roles](https://docs.aws.amazon.com/IAM/latest/UserGuide/id_roles.html): temporary credentials và quyền role của backend.
- [OWASP MASVS](https://mas.owasp.org/MASVS/): control objectives cho mobile app security.
- [OWASP Mobile Application Security Testing Guide](https://mas.owasp.org/MASTG/): cách phân tích storage, reverse engineering và client security **trong phạm vi được phép**.

**Provider-specific:** Signed URL/capability không có nghĩa mọi nhà cung cấp enforce size, MIME, Content-MD5 và revoke tức thì theo cùng cơ chế. Đọc hợp đồng cloud hiện hành và kiểm finalize/ACL independent.

### 21.5. Giới hạn minh bạch của bài học

1. **Không chạy scanner, build, APK decompile, IPA inspect, unit/integration/device test hoặc live cloud request** trong STEP 4.
2. Các code snippets Kotlin/Swift/TypeScript mang tính minh họa; thiếu imports/dependencies, environment setup, quyền API hoặc full error handling tùy đoạn.
3. Các API và tài liệu có thể thay đổi theo SDK/IdP/cloud version; link tham khảo chưa được kiểm trực tuyến trong lần soạn này, người triển khai phải đối chiếu bản hiện hành.
4. 72 ca thử **SEC01–SEC72** là planned; không được tính là kết quả đã chạy.
5. Không tạo hoặc sử dụng credential thật; những placeholder trong bài có giá trị **không được xác thực bởi dịch vụ nào**.
6. STEP 6 NEW mới thực hiện QA/refactor chuyên môn tiếp theo; STEP 4 chỉ xác nhận ghi và đọc lại file kỹ thuật.

### 21.6. Mười hai câu hỏi tự kiểm tra

1. **Vì sao BuildConfig, Info.plist hoặc native library không giữ được server API key bí mật?** Vì mọi giá trị cần thiết để client tự sử dụng sẽ hiện diện trong app hoặc runtime của người nhận bản cài.
2. **Base64/obfuscation hoặc chia chuỗi có giải quyết không?** Không. Chúng thay độ khó quan sát, không thay quyền của một secret đã nằm ở client.
3. **Public OAuth client ID có phải mật khẩu không?** Không. Dùng cùng PKCE và bảo vệ auth flow, không cấp quyền chỉ từ ID.
4. **PKCE S256 được tính thế nào?** `BASE64URL(SHA256(ASCII(code_verifier)))`, verifier random sinh mỗi authorization transaction.
5. **Vì sao cần state/nonce/redirect checks?** Chống nhầm giao dịch, login CSRF/code injection/mix-up và token replay theo threat model/IdP.
6. **Access token ngắn hạn có thể bị lạm dụng không?** Có; trong TTL/scopes/audience nếu bị lộ, trừ khi có sender constraint đúng.
7. **Vì sao Keychain/Keystore không bảo vệ master key ở mọi máy?** Mọi client cùng có khả năng sử dụng key quản trị, dù được lưu at rest an toàn hơn.
8. **Backend cấp signed URL rồi còn phải kiểm gì?** User/report ACL, object/method/TTL/quota, object integrity và finalize receipt.
9. **URL upload còn hiệu lực sau logout không?** Có thể, tới expiry nếu provider không có revoke tức thì; cần TTL ngắn và ràng buộc scope.
10. **App Attest/Play Integrity PASS có chứng minh user B được quyền R-101 không?** Không. Backend vẫn phải kiểm user/tenant/report ACL.
11. **Vì sao xóa key khỏi app v2.0 không sửa sự cố v1.9?** Key cũ đã có thể bị sao chép và còn hiệu lực; phải revoke/rotate server-side.
12. **Scan repo PASS có chứng minh IPA final không chứa secret?** Không. CI build có thể inject vào generated configs hoặc bundles, cần final-artifact review.

### 21.7. Cây quyết định thiết kế

~~~text
Does the mobile app need a value called "key"?
  |
  +-- Is it a public ID/config for a client SDK?
  |     -> Follow provider's application/API restrictions and quotas.
  |
  +-- Is it a shared service secret/private key/administrator grant?
  |     -> NEVER distribute to mobile. Put on trusted backend,
  |        preferably workload identity/secret manager with least IAM.
  |
  +-- Does app need user authentication?
  |     -> Native OAuth/OIDC public client + PKCE, state/nonce,
  |        secure redirect, short-lived scoped user access token.
  |
  +-- Does app need to store user/device credentials?
  |     -> Android Keystore / iOS Keychain/Secure Enclave as applicable,
  |        rotation/revoke/loss/restore policies, server ACL retained.
  |
  +-- Does app need storage upload/download?
  |     -> Backend verifies actor+object and grants short-lived,
  |        scoped capability or proxies data, verifies finalize.
  |
  +-- Does app need anti-abuse assurance?
        -> Attestation/DPoP signals when supported, backend
           verification, nonce/replay checks, quota and monitoring.

Always review final APK/AAB/IPA, CI and runtime logs.
On leak: revoke/rotate at provider; never only hide the literal.
~~~

### 21.8. Điều nên và không nên làm

~~~text
DO:
  Keep server-wide secrets and signing private keys off clients.
  Use native public-client OAuth/OIDC flows and per-session PKCE.
  Apply backend per-user/tenant/object authorization.
  Issue short-lived, narrow capabilities when needed.
  Protect device/user credentials using supported OS facilities.
  Build scanner + final artifact + runtime/API tests.
  Redact full bearer tokens, signed URLs and sensitive logs.
  Revoke and rotate leaked server credentials.

DO NOT:
  Embed admin keys in BuildConfig, plist, Dart/JS/native binaries.
  Hide a master key behind Base64, obfuscation or remote config.
  Treat public client IDs or app-version strings as authentication.
  Send user bearer tokens to arbitrary third-party origins.
  Trust attestation alone without backend object ACL.
  Persist long-lived signed URLs for offline uploads.
  Keep old leaked key active because older app versions use it.
  Claim security PASS based on code snippets or source scan alone.
~~~

### 21.9. Kết luận

**Tránh nhúng secret có giá trị lâu dài trong ứng dụng phân phối** bắt đầu từ một thay đổi trong tư duy: **APK/AAB/IPA là sản phẩm trao cho người khác, không phải ranh giới bí mật của hệ thống**. Key ẩn trong Gradle, plist, Swift/Kotlin/native code, Flutter/React Native bundle hay remote config vẫn có thể bị quan sát. Khi cùng một private credential cho phép truy cập service với quyền rộng, việc phân phối nó cho mọi thiết bị tạo ra rủi ro vượt khỏi vòng đời của bất kỳ user nào.

Thiết kế bền vững dùng **public OAuth/OIDC client với PKCE** để xác thực user, bảo vệ user/device credentials bằng **Keychain/Keystore** đúng vai trò, và để **workload identity, service account, signing keys và policy IAM** ở backend. Khi mobile cần gửi ảnh hoặc đọc tài nguyên, backend xác minh actor/tenant/report rồi cấp **capability ngắn hạn, đúng method/object**, hoặc proxy dữ liệu; server vẫn xác minh finalize và idempotency. **App Attest, Play Integrity, DPoP, obfuscation và TLS pinning** có thể giảm rủi ro theo bối cảnh nhưng không thay backend authorization và không biến master key đã ship thành bí mật.

Ma trận **SEC01–SEC72**, bài thực hành FieldNotes và checklist phát hành nhấn mạnh rằng việc làm cho code “không nhìn thấy key” là chưa đủ: phải **kiểm final artifact, luồng token và logs, phân quyền A/B, expiry và scope, lost-response retries, server receipt và khả năng revoke/rotate bản cũ**. Nếu key từng lộ, **xóa literal không đồng nghĩa thu hồi quyền**; chỉ rotation/revocation ở provider cùng thiết kế lại boundary mới giảm rủi ro thực. Kết luận chỉ đáng tin khi có **Actual/evidence theo đúng tầng, không tiết lộ credential trong chính quá trình kiểm thử**.
