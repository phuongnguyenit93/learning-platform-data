# Lưu access token và refresh token trong vùng lưu trữ an toàn

## 1. Token là quyền truy cập, không chỉ là một chuỗi cấu hình

Một kỹ thuật viên đăng nhập vào ứng dụng di động **FieldNotes** để xem công việc, lưu biên bản ngoại tuyến và đồng bộ khi có mạng. Sau đăng nhập, backend có thể phát **access token** để gọi API và **refresh token** để xin access token mới khi token cũ sắp hết hạn. Nếu người khác lấy được một bearer token còn hiệu lực, họ có thể thử sử dụng quyền mà token đại diện, dù không biết mật khẩu. Vì thế, lưu token trong một biến toàn cục, tệp JSON không mã hóa hoặc log debug không phải là một lựa chọn vô hại.

Bài thuộc chương **Danh tính và phiên** của học phần **MOBILE_APPLICATION_DEVELOPMENT**. Phạm vi học phần là thiết kế, kiểm thử và phát hành ứng dụng Android/iOS; làm việc với SDK gốc, vòng đời ứng dụng, quyền truy cập, lưu trữ ngoại tuyến và tác vụ nền, đồng thời cân nhắc giải pháp đa nền tảng. Trọng tâm của bài là **lưu access token và refresh token trong vùng lưu trữ thích hợp, bảo vệ vòng đời phiên và không trộn token với dữ liệu nghiệp vụ**.

### Kết quả học tập

Sau bài này, người học có thể:

1. Phân biệt access token, refresh token, ID token, cookie phiên và dữ liệu hồ sơ người dùng.
2. Giải thích vì sao token phải được xem như **bí mật phiên** và hạn chế tối đa lưu/truyền/log.
3. Sử dụng **Keychain Services** trên iOS, chọn accessibility class phù hợp.
4. Hiểu **Android Keystore giữ khóa mật mã**, còn token được mã hóa rồi lưu ciphertext trong vùng dữ liệu riêng của ứng dụng.
5. Thiết kế repository/vault có hợp đồng **save/read/delete**, xử lý lỗi và phạm vi theo tài khoản.
6. Phối hợp **access-token lifetime, refresh-token rotation, single-flight refresh, expiry clock skew** và phản ứng HTTP 401/403.
7. Xử lý đăng xuất, chuyển tài khoản, xóa phiên, backup/restore, khóa màn hình và thay đổi trạng thái bảo mật thiết bị.
8. Bảo vệ việc lưu nháp ngoại tuyến, pending sync và tác vụ nền khi phiên hết hạn hoặc bị thu hồi.
9. Viết kiểm thử và tiêu chí nghiệm thu cho token theft, logging, callback muộn, refresh race và khôi phục sau process death.

**Lưu ý về ví dụ:** tên server, phiên bản token, thời hạn và dữ kiện FieldNotes trong bài đều **giả định để học tập**. Các mẫu Swift/Kotlin tập trung vào API nền tảng, không tự tạo một hệ thống xác thực hoàn chỉnh. Việc lựa chọn biện pháp thực tế phụ thuộc mô hình đe dọa, yêu cầu sản phẩm, backend và phiên bản iOS/Android hỗ trợ.

## 2. Access token và refresh token phục vụ hai mục đích khác nhau

| Thành phần | Dùng để làm gì? | Ai phát / xác minh? | Nguyên tắc lưu |
|---|---|---|---|
| **Access token** | Cho phép gọi API trong phạm vi quyền được cấp | Authorization server/resource server theo hợp đồng | Giữ ngắn hạn; ưu tiên trong bộ nhớ nếu đủ cho UX, hoặc lưu an toàn khi thật sự cần. |
| **Refresh token** | Xin access token mới mà không yêu cầu người dùng đăng nhập lại mỗi lần | Authorization server | Bảo vệ nghiêm ngặt trong Keychain/vault được mã hóa; quản lý rotation và revocation. |
| **ID token (OIDC)** | Mang thông tin xác nhận đăng nhập dành cho client theo OIDC | OpenID Provider | Không thay access token khi gọi API; validate claims theo OIDC. |
| **Session cookie** | Mang trạng thái phiên theo cơ chế cookie | Web/backend | Có chính sách Secure/HttpOnly/SameSite và cookie jar riêng; không mặc nhiên là cùng mô hình bearer token. |
| **User profile** | Hiển thị tên/vai trò và dữ liệu ứng dụng | Backend/repository | Có thể cache theo quyền riêng tư, không dùng thay bằng chứng token hợp lệ. |
| **Device identifier** | Nhận diện cài đặt/thiết bị theo policy | Ứng dụng/OS | Không phải bí mật truy cập và không dùng làm refresh token. |

**Access token thường có tuổi thọ ngắn hơn refresh token**, nhưng thời lượng cụ thể do server quyết định. **Không giả định mọi hệ thống OAuth đều cấp refresh token**; có thể có hệ thống chỉ cấp access token hoặc dùng cơ chế khác.

### 2.1. Bearer token và ý nghĩa của việc bị lộ

Trong mô hình **bearer**, ai sở hữu token hợp lệ có thể thử dùng nó theo quyền/hạn của token. Một số hệ thống có **sender-constrained token** như DPoP hoặc mTLS để ràng buộc token với bằng chứng khóa, nhưng đó là hợp đồng bảo mật **hai phía**, không thể đạt chỉ bằng đặt chuỗi bearer token trong Keystore/Keychain.

Ngay cả access token chỉ sống vài phút vẫn cần tránh log, clipboard, query string và dữ liệu analytics. Refresh token có thể cho phép tạo ra nhiều access token mới, nên hậu quả bị lộ có thể kéo dài hơn.

### 2.2. ID token không được dùng như access token

Một lỗi thường gặp là lấy **ID token** sau đăng nhập OIDC rồi gửi vào header **Authorization: Bearer** tới mọi backend. ID token có **audience** dành cho ứng dụng khách theo OIDC, không mặc định có hiệu lực cho resource server. API phải xác minh loại token, issuer, audience, expiry, signature và quyền theo hợp đồng xác thực; không dùng một JWT bất kỳ chỉ vì parse được ba phần.

## 3. Token đến từ đâu: OAuth 2.0/OIDC cho ứng dụng native

Mô hình phổ biến cho app native dùng **Authorization Code Flow + PKCE**, thực hiện qua **system browser hoặc cơ chế xác thực hệ thống** thay vì thu thập mật khẩu người dùng trực tiếp trong một WebView tùy ý.

~~~mermaid
sequenceDiagram
    participant U as Người dùng
    participant A as Ứng dụng mobile
    participant B as System browser/auth session
    participant S as Authorization server
    A->>A: Tạo state, PKCE verifier/challenge và nonce nếu OIDC cần
    A->>B: Mở authorization request qua OS
    B->>S: Đăng nhập và cấp quyền theo policy
    S-->>B: Redirect authorization code + state
    B-->>A: Callback/redirect được kiểm soát
    A->>A: Kiểm tra state và ràng buộc flow
    A->>S: Exchange code + code_verifier qua TLS
    S-->>A: Access token, optional refresh token và metadata
    A->>A: Lưu vào vault theo policy rồi công nhận session
~~~

Các điều kiện quan trọng:

- **PKCE** bảo vệ code exchange khi ứng dụng native không có khả năng giữ client secret thực sự bí mật.
- Dùng **state** chống lẫn kết quả redirect; **nonce** khi phù hợp OIDC, cùng các kiểm tra issuer/redirect/audience theo hợp đồng.
- Không nhúng **client secret tĩnh** trong APK/IPA rồi coi là bí mật; binary có thể bị phân tích.
- Dùng HTTPS và redirect URI được đăng ký/kiểm soát. Android App Links và iOS Universal Links có thể phù hợp tùy nhà cung cấp.
- Với iOS, có thể dùng **ASWebAuthenticationSession**; trên Android ưu tiên system browser/Custom Tabs hoặc giải pháp native được khuyến nghị.
- Việc nhận token chỉ được xem là thành công sau khi kiểm tra dữ liệu phản hồi và xử lý lưu trữ phù hợp.

**Không lưu mật khẩu của người dùng** chỉ để tự phát lại login nhằm xin token mới. Nếu provider không hỗ trợ refresh token, thiết kế lại flow đăng nhập/reauth theo giao thức của họ.

## 4. Mô hình đe dọa: vùng lưu trữ an toàn bảo vệ điều gì?

| Rủi ro | Ví dụ FieldNotes | Hướng kiểm soát |
|---|---|---|
| Người khác đọc storage app/backup | Tệp preferences chứa refresh token nguyên văn | Keychain hoặc Android Keystore + ciphertext; backup policy. |
| Log và crash report lộ token | Interceptor log header Authorization | Redaction, không log secret, kiểm tra telemetry. |
| App độc hại/overlay/clipboard | Token bị sao chép ra clipboard hoặc UI | Không hiển thị/copy token; bảo vệ luồng đăng nhập. |
| Thiết bị bị compromise/root/jailbreak | Attacker có quyền sâu hoặc hook tiến trình | Defense in depth, revocation và risk policy; không hứa an toàn tuyệt đối. |
| Lộ access token qua HTTP không an toàn | Proxy/MITM đọc traffic | HTTPS, chứng thực TLS đúng, ATS/Network Security Config. |
| Refresh token bị đánh cắp | Attacker xin access token mới | Rotation/reuse detection khi server hỗ trợ, thời hạn và thu hồi. |
| Race refresh cùng lúc | Nhiều API 401 cùng đổi refresh token | Single-flight refresh và cập nhật bundle có kiểm soát. |
| Cache/token của tài khoản A xuất hiện ở B | Điện thoại dùng chung, logout/login | Vault/repository theo account, hủy request cũ. |
| Sao lưu ciphertext không kèm khóa | Khôi phục lên thiết bị mới không giải mã được | Exclude backup hoặc xử lý reauth/recovery đúng. |
| Lỗi định danh người dùng | Dùng token của A để gửi bản nháp của B | Kiểm tra session owner, authorization và local data scope. |

**Vùng lưu trữ an toàn không bảo vệ token khi ứng dụng đã giải mã token để dùng trong RAM.** Thiết bị bị kiểm soát ở mức tiến trình, code injection hoặc hệ điều hành bị compromise có thể vẫn lấy được token/bằng chứng dùng token. Phải giới hạn quyền, tuổi thọ, phạm vi audience và khả năng thu hồi phía server.

### 4.1. Ranh giới tin cậy

~~~mermaid
flowchart TD
    LOGIN["OS browser / Authorization server"] --> REPO["Session repository"]
    REPO --> VAULT["Secure token vault"]
    VAULT --> K["iOS Keychain hoặc Android Keystore-protected ciphertext"]
    REPO --> CLIENT["HTTP client: attach access token khi cần"]
    CLIENT --> API["Backend: xác minh token và phân quyền"]
    REPO --> UI["UI chỉ thấy SignedIn / Reauth / SignedOut"]
    UI --> DRAFT["Bản nháp công việc, không chứa token"]
    API --> REPO
~~~

UI **không nên nhận refresh token qua state**, còn domain sử dụng một giao diện như **SessionManager.authorizedRequest(...)** thay vì cho mọi Composable/ViewController tự đọc secret từ vault. Tránh để token nằm trong savedState, bundle/Intent, URL, SwiftUI @AppStorage hoặc Compose rememberSaveable.

## 5. Nguyên tắc lưu token tối thiểu

1. **Chỉ lưu những gì cần:** nếu access token có thể nằm trong RAM và refresh an toàn trong vault, không phải luôn persist cả hai.
2. **Không bao giờ lưu nguyên văn** vào UserDefaults, @AppStorage, SharedPreferences, DataStore, Room không được bảo vệ, SQLite thường hoặc tệp public.
3. **Không cho token vào URL**, notification payload, deep link, clipboard, screenshot, analytics, log hoặc crash attachment.
4. **Chỉ dùng token đúng mục đích:** access token gửi tới resource server đúng audience; refresh token chỉ gửi tới token endpoint của nhà cung cấp.
5. **Tách theo account và môi trường:** production/staging, user A/B, token class; tránh lấy nhầm.
6. **Xử lý lỗi đọc vault như một trạng thái riêng:** khóa thiết bị hoặc khóa bị vô hiệu không phải lúc nào cũng có nghĩa người dùng chưa đăng nhập.
7. **Không tự mã hóa kiểu “Base64 rồi coi là encrypted”.** Base64 là encoding, không bảo mật.
8. **Không hardcode khóa AES trong APK/IPA** hay lấy hằng số từ source code để tự mã hóa refresh token.
9. **Thu hồi/đăng xuất:** gọi server nếu có thể và xóa token cục bộ theo policy; phân biệt local logout và remote revocation.
10. **Bảo vệ backend:** rotation, expiry, permissions và risk policies vẫn cần hoạt động nếu thiết bị mất kiểm soát.

### 5.1. So sánh cách lưu

| Vị trí | Access token | Refresh token | Nhận xét |
|---|---|---|---|
| **RAM trong session owner** | Có thể phù hợp | Chỉ nếu flow không đòi sống qua restart và chính sách cho phép | Mất khi process death; tránh mở rộng lifetime vô cớ. |
| **iOS Keychain** | Phù hợp nếu cần persist | **Lựa chọn thông dụng** | Chọn accessibility và access group đúng. |
| **Android Keystore trực tiếp** | Không lưu chuỗi token như Keychain | Không lưu chuỗi token như Keychain | Keystore lưu/giữ **khóa mật mã**; mã hóa dữ liệu ở ngoài. |
| **Ciphertext app-private + khóa Android Keystore** | Phù hợp nếu cần persist | **Lựa chọn thiết kế phổ biến** | AES-GCM, IV/nonce riêng, AAD, backup và key loss. |
| **UserDefaults/SharedPreferences nguyên văn** | Không khuyến nghị | Không chấp nhận cho secret lâu sống | App-private không đồng nghĩa mã hóa. |
| **LocalStorage/WebView/AsyncStorage thường** | Không khuyến nghị | Không chấp nhận khi thiếu cơ chế bảo vệ | Phụ thuộc JS runtime/backup/bridge, dễ vượt phạm vi sở hữu. |
| **Tệp công khai, external storage** | Không | Không | Có nguy cơ lộ dữ liệu đáng kể. |

## 6. iOS Keychain: secret là item được OS quản lý

**Keychain Services** quản lý những item như generic password, certificate, key và credential. Với access/refresh token, cách phổ biến là dùng **kSecClassGenericPassword**, xác định item bằng **kSecAttrService** và **kSecAttrAccount**, gắn dữ liệu **kSecValueData** và một **kSecAttrAccessible** phù hợp.

### 6.1. Chọn accessibility class

| Accessibility | Ý nghĩa thực tế | Khi xem xét |
|---|---|---|
| **kSecAttrAccessibleWhenUnlocked** | Truy cập khi thiết bị mở khóa; item có hành vi backup/migration theo Keychain policy | Nhiều flow foreground. |
| **kSecAttrAccessibleWhenUnlockedThisDeviceOnly** | Tương tự nhưng không di chuyển item sang thiết bị khác bằng cơ chế migration tương ứng | Refresh token thiết bị này, foreground-only. |
| **kSecAttrAccessibleAfterFirstUnlock** | Có thể truy cập sau lần mở khóa đầu kể từ boot, bao gồm khi thiết bị đang khóa theo policy | Một số tác vụ nền cần secret sau lần unlock đầu. |
| **kSecAttrAccessibleAfterFirstUnlockThisDeviceOnly** | Kết hợp truy cập sau unlock đầu và không di chuyển item | Background theo policy và token theo thiết bị. |
| **kSecAttrAccessibleWhenPasscodeSetThisDeviceOnly** | Yêu cầu passcode thiết bị và tính chất ThisDeviceOnly; item có thể không khả dụng khi điều kiện không còn | Sản phẩm có yêu cầu bảo mật passcode chặt, cần UX reauth. |

**Không có một class tối ưu cho mọi ứng dụng.** Với FieldNotes dùng token chủ yếu khi người dùng đang thao tác, **WhenUnlockedThisDeviceOnly** là một lựa chọn cần đánh giá. Nếu một nhiệm vụ mạng nền được phép chạy sau khi người dùng khóa máy, class này có thể làm secret không khả dụng; khi đó cần phân tích **AfterFirstUnlockThisDeviceOnly** và rủi ro chấp nhận được thay vì tự tắt bảo vệ.

### 6.2. Keychain không đồng nghĩa Secure Enclave cho chuỗi token

**Secure Enclave** chủ yếu được dùng cho các thao tác khóa mật mã phù hợp trên phần cứng hỗ trợ; không có nghĩa mỗi chuỗi refresh token lưu trong Keychain được đặt trực tiếp “bên trong enclave”. Keychain kiểm soát truy cập và bảo vệ dữ liệu theo kiến trúc OS; nếu hệ thống sử dụng device-bound signing key/DPoP, phải thiết kế giao thức riêng giữa client và server.

### 6.3. Service/account/access group

**kSecAttrService** nên mô tả namespace ổn định của ứng dụng và môi trường; **kSecAttrAccount** nên phân biệt token type hoặc owner theo policy. Nếu nhiều ứng dụng/extension cần chia sẻ, Keychain Access Groups yêu cầu **entitlement được cấu hình đúng**. Không bật chia sẻ tùy tiện vì mở rộng phạm vi truy cập secret.

Không đọc một refresh token từ Keychain rồi ghi ra UserDefaults chỉ để dễ dùng trong SwiftUI. Thay vào đó, expose session state như **authenticated/reauthRequired** và giữ việc thao tác secret trong SessionManager.

## 7. Swift: lưu, đọc và xóa item trong Keychain

Ví dụ sau minh họa các thao tác của **Keychain Services** với generic-password item. Trong dự án thực tế, **service/account** phải được định nghĩa theo môi trường và chủ thể; không dùng số điện thoại, email thật trong log. Lớp này chỉ làm nhiệm vụ storage, **không tự xử lý OAuth flow hoặc gia hạn phiên**.

~~~swift
import Foundation
import Security

enum TokenVaultError: Error {
    case keychain(OSStatus)
    case invalidEncoding
}

struct KeychainTokenVault {
    private let service = "com.example.fieldnotes.session.production"

    private func selector(for storageID: String) -> [String: Any] {
        [
            kSecClass as String: kSecClassGenericPassword,
            kSecAttrService as String: service,
            kSecAttrAccount as String: storageID
        ]
    }

    func save(_ token: String, storageID: String) throws {
        let query = selector(for: storageID)
        let values: [String: Any] = [
            kSecValueData as String: Data(token.utf8),
            kSecAttrAccessible as String:
                kSecAttrAccessibleWhenUnlockedThisDeviceOnly
        ]

        let status = SecItemUpdate(
            query as CFDictionary,
            values as CFDictionary
        )
        if status == errSecSuccess {
            return
        }
        if status != errSecItemNotFound {
            throw TokenVaultError.keychain(status)
        }

        var addQuery = query
        for (key, value) in values {
            addQuery[key] = value
        }
        let addStatus = SecItemAdd(addQuery as CFDictionary, nil)
        if addStatus == errSecDuplicateItem {
            // Trường hợp concurrent writer vừa tạo item.
            let retry = SecItemUpdate(
                query as CFDictionary,
                values as CFDictionary
            )
            guard retry == errSecSuccess else {
                throw TokenVaultError.keychain(retry)
            }
        } else if addStatus != errSecSuccess {
            throw TokenVaultError.keychain(addStatus)
        }
    }

    func read(storageID: String) throws -> String? {
        var query = selector(for: storageID)
        query[kSecReturnData as String] = true
        query[kSecMatchLimit as String] = kSecMatchLimitOne

        var item: CFTypeRef?
        let status = SecItemCopyMatching(
            query as CFDictionary,
            &item
        )
        if status == errSecItemNotFound { return nil }
        guard status == errSecSuccess else {
            throw TokenVaultError.keychain(status)
        }
        guard
            let data = item as? Data,
            let token = String(data: data, encoding: .utf8)
        else {
            throw TokenVaultError.invalidEncoding
        }
        return token
    }

    func delete(storageID: String) throws {
        let status = SecItemDelete(
            selector(for: storageID) as CFDictionary
        )
        guard status == errSecSuccess ||
              status == errSecItemNotFound else {
            throw TokenVaultError.keychain(status)
        }
    }
}
~~~

**Giả định phiên bản:** ví dụ sử dụng API Foundation/Security thông dụng; **OSStatus** là mã kết quả Keychain và cần xử lý theo loại lỗi. Hàm **save** xử lý cạnh tranh cơ bản giữa update và add, nhưng **không làm các ghi nhiều item trở thành một transaction**. Nếu cần lưu access/refresh token cùng revision nhất quán, nên xây **một credential bundle** lưu atomically trong **một item** hoặc một giao thức update/recovery có kiểm soát.

### 7.1. Ý nghĩa của các kết quả Keychain

| Kết quả | Nên hiểu thế nào? |
|---|---|
| **errSecSuccess** | Thao tác OS báo thành công; vẫn phải tuân thủ owner và vòng đời session. |
| **errSecItemNotFound** | Không tìm thấy item với selector hiện tại, có thể do chưa từng lưu hoặc đã xóa. |
| **errSecDuplicateItem** | Có item trùng khóa định danh; phải dùng update/retry, không tạo bản khác tùy tiện. |
| **errSecInteractionNotAllowed** và lỗi không khả dụng tương tự | Có thể do item không truy cập được trong trạng thái khóa/interaction hiện tại. |
| **errSecMissingEntitlement** | Cấu hình entitlement/access group có thể sai, không phải token server hết hạn. |
| **Lỗi dữ liệu hỏng/không decode** | Cần trạng thái recovery/reauth phù hợp, không ghi log secret để chẩn đoán. |

**Đặc biệt:** khi điện thoại đang khóa và item được bảo vệ theo **WhenUnlocked**, thất bại đọc không có nghĩa phải xóa token hoặc báo logout ngay. App nên chờ điều kiện hợp lệ hoặc cho người dùng mở khóa theo UX, tránh vòng lặp xóa/refresh không cần thiết.

### 7.2. Lựa chọn lưu một bundle thay vì hai token rời

~~~text
CredentialBundle:
  accountID: field-technician-A
  accessToken: [secret]
  accessExpiresAt: 2027-02-01T10:15:00Z
  refreshToken: [secret]
  refreshGeneration: 8
  issuerID: https://identity.example.test/
~~~

Đây là **định dạng logic minh họa**, không phải một payload thực phải ghi nguyên vào file YAML. Lưu một blob mã hóa/token bundle trong **một Keychain item** giúp tránh trường hợp access token đã mới nhưng refresh token vẫn cũ do app bị ngắt giữa hai lần ghi. Nếu ứng dụng **không cần persist access token**, bundle chỉ cần refresh token + metadata phục hồi và access token có thể nằm ngắn hạn trong bộ nhớ.

### 7.3. Các giới hạn của Keychain và memory

- Item có thể không khả dụng trong một số trạng thái **device lock, entitlement, passcode hoặc thay đổi thiết bị**.
- Keychain không biến một **String trong RAM** thành secret không thể đọc được; hạn chế sao chép, log, debug print và lifetime.
- Không đưa Keychain data vào **SwiftUI @AppStorage, UserDefaults, @SceneStorage** hoặc notification.
- **Keychain Access Group** phải được kiểm tra trong cả app và extension; không cấp chia sẻ nếu không cần.
- Nếu quyền truy cập item gắn user presence/biometric, background refresh có thể không chạy khi người dùng không có mặt.
- Nếu sử dụng Keychain item có khả năng migration/backup, phải định nghĩa hành vi khi người dùng đổi máy; **ThisDeviceOnly** thể hiện một lựa chọn không chuyển item tương ứng, thường dẫn đến reauthentication trên thiết bị mới.

## 8. Android Keystore: khóa mật mã và ciphertext nằm ở hai nơi

**Android Keystore** là cơ chế tạo/lưu và sử dụng khóa mật mã thông qua Android OS. Với khóa AES đối xứng được tạo trong Keystore, ứng dụng có thể dùng khóa để **mã hóa/giải mã token**, nhưng **không thể coi Keystore như một map lưu trực tiếp refresh-token String** tương tự Keychain.

Một thiết kế cụ thể:

~~~mermaid
flowchart LR
    TOKEN["Refresh token trong RAM, tồn tại ngắn"] --> AES["AES-GCM encrypt"]
    KEY["Android Keystore: AES key"] --> AES
    AES --> BLOB["IV + ciphertext + authentication tag"]
    BLOB --> STORE["App-private storage, chỉ lưu blob mã hóa"]
    STORE --> DEC["AES-GCM decrypt khi cần refresh"]
    KEY --> DEC
    DEC --> CLIENT["Token endpoint qua HTTPS"]
~~~

### 8.1. Keystore bảo vệ điều gì?

- Khi thiết bị hỗ trợ, key material có thể được giữ trong **Trusted Execution Environment** hoặc **StrongBox** theo cấu hình/capability; **không giả định mọi máy đều có StrongBox hoặc mọi key đều hardware-backed**.
- Khóa trong Android Keystore có thể được OS hạn chế khả năng export.
- Ứng dụng vẫn có thể gọi phép giải mã và nhận plaintext trong RAM khi quyền truy cập khóa hợp lệ.
- Nếu app bị compromise tại runtime, attacker vẫn có thể lợi dụng thao tác mã hóa/giải mã của chính app.
- Backup một ciphertext **không tự bao gồm khóa Keystore tương ứng**, nên có thể không giải mã được sau restore lên máy khác.

### 8.2. AES-GCM thay vì mã hóa thủ công thiếu kiểm chứng

**AES-GCM** là chế độ mã hóa có xác thực (authenticated encryption), cung cấp **tính bí mật và kiểm tra toàn vẹn** khi dùng đúng. Với mỗi lần mã hóa bằng một khóa, **nonce/IV phải không bị lặp** theo yêu cầu GCM. Nên để API **Cipher** khởi tạo IV ngẫu nhiên phù hợp, lưu IV cùng ciphertext và kiểm tra authentication tag khi giải mã.

Không dùng AES/ECB, không dùng một IV cố định, không mã hóa token bằng cách XOR/đảo chuỗi, không tự bỏ authentication tag. Khi dữ liệu có nhiều account/loại token, có thể gắn **AAD** là metadata phi bí mật như namespace + loại token + accountID để chống thay blob từ trường này sang trường khác.

## 9. Kotlin: Android Keystore + AES-GCM + app-private storage

Ví dụ dưới đây nhắm tới **Android API 23+**, với **một khóa AES trong Android Keystore** và một blob mã hóa chứa **refresh token** trong SharedPreferences riêng của ứng dụng. SharedPreferences ở đây **chỉ chứa ciphertext**, không chứa plaintext. Đây là ví dụ kỹ thuật nhỏ; sản phẩm có thể dùng một repository/storage abstraction khác nhưng vẫn cần cùng đặc tính bảo mật.

~~~kotlin
import android.content.Context
import android.os.Build
import android.security.keystore.KeyGenParameterSpec
import android.security.keystore.KeyProperties
import android.util.Base64
import androidx.annotation.RequiresApi
import java.security.KeyStore
import java.security.MessageDigest
import javax.crypto.Cipher
import javax.crypto.KeyGenerator
import javax.crypto.SecretKey
import javax.crypto.spec.GCMParameterSpec

@RequiresApi(Build.VERSION_CODES.M)
class AndroidRefreshTokenVault(context: Context) {
    private val prefs = context.applicationContext.getSharedPreferences(
        "fieldnotes_session_ciphertexts",
        Context.MODE_PRIVATE
    )

    private val alias = "fieldnotes.refresh.aes.v1"
    private val keyStore = KeyStore.getInstance("AndroidKeyStore").apply {
        load(null)
    }

    @Synchronized
    private fun getOrCreateKey(): SecretKey {
        (keyStore.getKey(alias, null) as? SecretKey)?.let {
            return it
        }
        val generator = KeyGenerator.getInstance(
            KeyProperties.KEY_ALGORITHM_AES,
            "AndroidKeyStore"
        )
        generator.init(
            KeyGenParameterSpec.Builder(
                alias,
                KeyProperties.PURPOSE_ENCRYPT or
                    KeyProperties.PURPOSE_DECRYPT
            )
                .setBlockModes(KeyProperties.BLOCK_MODE_GCM)
                .setEncryptionPaddings(
                    KeyProperties.ENCRYPTION_PADDING_NONE
                )
                .setKeySize(256)
                .build()
        )
        return generator.generateKey()
    }

    private fun storageKey(accountID: String): String {
        val digest = MessageDigest.getInstance("SHA-256")
            .digest(accountID.toByteArray(Charsets.UTF_8))
        return "refresh_" + Base64.encodeToString(
            digest,
            Base64.URL_SAFE or Base64.NO_WRAP or Base64.NO_PADDING
        )
    }

    private fun aad(accountID: String): ByteArray =
        ("FieldNotes|refresh|" + accountID)
            .toByteArray(Charsets.UTF_8)

    fun save(accountID: String, refreshToken: String) {
        val cipher = Cipher.getInstance("AES/GCM/NoPadding")
        cipher.init(Cipher.ENCRYPT_MODE, getOrCreateKey())
        cipher.updateAAD(aad(accountID))
        val encrypted = cipher.doFinal(
            refreshToken.toByteArray(Charsets.UTF_8)
        )
        val encoded =
            Base64.encodeToString(cipher.iv, Base64.NO_WRAP) + "." +
            Base64.encodeToString(encrypted, Base64.NO_WRAP)
        check(prefs.edit().putString(
            storageKey(accountID),
            encoded
        ).commit()) { "Không ghi được ciphertext" }
    }

    fun read(accountID: String): String? {
        val encoded = prefs.getString(storageKey(accountID), null)
            ?: return null
        val parts = encoded.split('.', limit = 2)
        require(parts.size == 2) { "Blob không hợp lệ" }

        val iv = Base64.decode(parts[0], Base64.NO_WRAP)
        val ciphertext = Base64.decode(parts[1], Base64.NO_WRAP)
        val cipher = Cipher.getInstance("AES/GCM/NoPadding")
        cipher.init(
            Cipher.DECRYPT_MODE,
            getOrCreateKey(),
            GCMParameterSpec(128, iv)
        )
        cipher.updateAAD(aad(accountID))
        val plaintext = cipher.doFinal(ciphertext)
        return String(plaintext, Charsets.UTF_8)
    }

    fun delete(accountID: String) {
        check(prefs.edit().remove(storageKey(accountID)).commit()) {
            "Không xóa được ciphertext"
        }
    }
}
~~~

### 9.1. Đọc đúng những gì mã làm

- **Keystore chỉ giữ khóa AES**, không giữ trực tiếp refresh-token String.
- **Cipher.init(ENCRYPT_MODE, ...)** sinh IV cho lần mã hóa mới; IV được lưu cùng ciphertext và authentication tag do GCM tạo.
- **AAD** gắn blob với account và loại token. Thay ciphertext của account A vào B thường làm kiểm tra tag thất bại nếu dùng cùng khóa/thuật toán như ví dụ.
- **SHA-256 của accountID** dùng làm tên khóa preference để giảm lộ accountID trực tiếp qua tên trường; **hash không thay thế mã hóa** và vẫn có thể bị đoán nếu ID dự đoán được.
- **commit()** được kiểm tra thành công hay thất bại. Vì API và crypto có thể thực hiện disk I/O, **không gọi save/read/delete trên main thread** trong ứng dụng thật; dùng repository với dispatcher phù hợp.
- **Ciphertext không phải dữ liệu công khai**: dù được mã hóa, vẫn hạn chế backup/log/telemetry, bảo vệ key lifecycle và xóa khi logout theo policy.

### 9.2. Những phần cố ý chưa có trong ví dụ

Ví dụ chỉ lưu **một refresh token** mỗi account, chưa có credential bundle atomically gồm access token, refresh token, expiry, generation và issuer; chưa có migration alias, multi-process coordination hoặc chính sách cho hardware-backed key. Khi app sử dụng refresh-token rotation, cần đảm bảo **bundle mới được ghi nhất quán** trước khi các request khác dùng nó, và có giải pháp reauth khi phiên không thể phục hồi.

### 9.3. Lỗi giải mã không đồng nghĩa “chưa đăng nhập”

| Lỗi | Hệ quả và xử lý |
|---|---|
| **AEADBadTagException** hoặc blob không đúng | Dữ liệu có thể bị thay đổi/hỏng, AAD không khớp hoặc dùng khóa sai; không im lặng trả token rỗng. |
| **InvalidKeyException / khóa không còn dùng được** | Cần xác định policy reauthentication và dọn blob sau khi có quyết định phù hợp. |
| **Khóa Keystore không tồn tại sau restore** | Ciphertext cũ không giải mã được trên thiết bị mới; cần recovery/reauth. |
| **Lỗi ghi preference** | Không được thông báo đã bảo vệ phiên thành công. |
| **Tài khoản đổi nhưng key preference không đổi đúng** | Nguy cơ đọc nhầm token; test account isolation và AAD. |
| **Root/process compromise** | Storage encryption không bảo đảm an toàn khi attacker có quyền thực thi trong app. |

Không log token, ciphertext đầy đủ, exception chứa payload hay giá trị AAD nếu chúng có định danh nhạy cảm. Ghi **mã lỗi chung và operation ID không nhạy cảm** để hỗ trợ vận hành.

## 10. Android backup/restore và iOS migration: secret không phải lúc nào cũng đi cùng dữ liệu

### 10.1. Android: ciphertext có thể khôi phục nhưng khóa không khôi phục

Android Auto Backup và quy tắc trích xuất dữ liệu có thể đưa file preference/database vào bản sao lưu tùy cấu hình, phiên bản OS và chính sách ứng dụng. Trong khi đó, **Android Keystore key thường được ràng buộc với cài đặt/thiết bị và không được sao chép như file preferences**. Vì vậy:

~~~text
Thiết bị A:
  Android Keystore chứa khóa KA
  Preferences chứa ciphertext EA = AES-GCM(KA, refreshToken)

Backup/restore sang thiết bị B:
  Preferences có thể chứa EA
  Android Keystore không có KA
  → không thể dùng KB để giải mã EA
  → cần chính sách recovery/reauth
~~~

Không xử lý lỗi này bằng cách **tạo khóa AES giống hệt từ một hằng số trong APK**. Khi backup ciphertext mà không có key, thiết kế nên **loại trừ file ciphertext khỏi backup** nếu không cần khôi phục phiên, hoặc định nghĩa trạng thái **ReauthenticationRequired** khi phát hiện blob không giải mã được. Tùy phiên bản Android, kiểm tra cả **backup rules và data extraction rules** thực tế.

### 10.2. iOS: ThisDeviceOnly và hệ quả đổi máy

Các accessibility class có hậu tố **ThisDeviceOnly** không cho item di chuyển qua những cơ chế migration tương ứng. Khi chuyển sang iPhone mới hoặc restore trên thiết bị khác, người dùng có thể phải đăng nhập lại. Ngược lại, với lớp có cơ chế di chuyển/backup, cần đánh giá rủi ro phiên và yêu cầu bảo mật của nhà cung cấp.

**Không giả định gỡ cài đặt app là lệnh xóa toàn bộ Keychain item** trong mọi tình huống. Lập trình viên cần có xử lý first-run/account owner rõ ràng; chính sách security và UX quyết định có tự phục hồi phiên hay bắt người dùng xác thực lại. Không dùng “đã từng cài app” trong UserDefaults như nguồn sự thật duy nhất của token.

### 10.3. Không dùng token của môi trường khác

Một bản beta dùng **staging issuer** không được đọc refresh token production. Cần namespace theo **issuer/environment, clientID, accountID và token class**, cùng quy tắc cleanup khi thay đổi cấu hình. Nếu cùng app hỗ trợ nhiều tenant, phải kiểm tra token thật sự có audience/issuer/organization đúng, không chỉ khóa lưu có tên giống nhau.

## 11. Bộ lưu trữ nên phơi bày giao diện nào?

UI không cần biết token có nằm trong Keychain hay AES-GCM blob. Có thể định nghĩa một **SessionRepository** ở tầng dữ liệu để thực hiện:

~~~text
SessionRepository
  loadCredentials(owner) -> Credentials? | VaultUnavailable
  saveCredentials(owner, newBundle) -> Result
  deleteCredentials(owner) -> Result
  validAccessToken(owner) -> String | ReauthenticationRequired
  refreshIfNeeded(owner, requestContext) -> SessionState
  logout(owner, policy) -> Result
~~~

**Đừng expose toàn bộ CredentialBundle ra Compose StateFlow hoặc SwiftUI ObservableObject** chỉ để hiển thị “Đã đăng nhập”. UI chỉ cần những trạng thái trừu tượng:

~~~kotlin
sealed interface SessionUiState {
    data object Loading : SessionUiState
    data class SignedIn(val displayName: String) : SessionUiState
    data object ReauthenticationRequired : SessionUiState
    data class Unavailable(val reason: String) : SessionUiState
    data object SignedOut : SessionUiState
}
~~~

Một **displayName** cần xuất phát từ profile đã được xác minh/cache có scope rõ, không phải lấy vài ký tự refresh token hoặc nội dung JWT chưa được validate. Nếu có trạng thái khóa thiết bị, **Unavailable** có thể là lỗi tạm; khi refresh token hết hạn/bị thu hồi, **ReauthenticationRequired** mới có ngữ nghĩa khác.

### 11.1. Bộ thông tin phiên có phiên bản

| Thuộc tính | Ý nghĩa | Tại sao cần? |
|---|---|---|
| **ownerID** | Account/tenant đang sử dụng | Chống lẫn A/B. |
| **issuer + audience** | Token thuộc hệ thống và API nào | Không gửi token tới endpoint lạ. |
| **accessToken** | Bearer token ngắn hạn | Chỉ gắn vào request đúng domain. |
| **accessExpiresAt** | Thời hạn theo server response | Chủ động refresh trước khi dùng nếu phù hợp. |
| **refreshToken** | Credential để lấy token mới | Bảo vệ bền vững, rotation. |
| **refreshGeneration** | Thế hệ token/phiên theo contract nếu có | Phát hiện cập nhật cũ đến muộn. |
| **sessionRevision** | Version state cục bộ | Đồng bộ nhiều request/callback. |
| **grantedScopes** | Phạm vi được cấp | Không coi token có mọi quyền. |

Không nhất thiết phải lưu mọi thuộc tính nếu backend không cung cấp; phải phân biệt metadata tin cậy với claim trong một JWT không được xác minh.

## 12. Vòng đời token: cấp mới, sử dụng, xoay vòng và thu hồi

~~~mermaid
stateDiagram-v2
    [*] --> SignedOut
    SignedOut --> Authenticating: Đăng nhập qua OS
    Authenticating --> Active: Exchange code, lưu token thành công
    Authenticating --> SignedOut: Cancel/lỗi
    Active --> Refreshing: Access token gần hết hạn/401 hợp lệ
    Refreshing --> Active: Lưu bundle mới thành công
    Refreshing --> ReauthenticationRequired: Refresh bị thu hồi/hết hạn
    Refreshing --> TemporarilyUnavailable: Vault khóa/mạng lỗi tạm
    TemporarilyUnavailable --> Refreshing: Thử lại đúng policy
    TemporarilyUnavailable --> ReauthenticationRequired: Không thể phục hồi
    Active --> SigningOut: Người dùng đăng xuất
    ReauthenticationRequired --> SigningOut: Xóa phiên không còn sử dụng
    SigningOut --> SignedOut: Hủy request, xóa local và revocation theo policy
~~~

### 12.1. Access token hết hạn là tình huống bình thường

Không nên hiện màn hình đăng nhập mỗi lần access token sắp hết hạn khi còn refresh token hợp lệ và policy cho phép refresh. SessionManager có thể kiểm tra **expiresAt** trước khi gọi API, chừa một **khoảng dự phòng (clock skew)** để token không hết hạn giữa đường truyền.

**ExpiresAt không phải lời hứa rằng quyền luôn tồn tại đến thời điểm đó**. Backend có thể thu hồi token/phiên, thay quyền hoặc account bị vô hiệu. Vì vậy, mỗi API vẫn phải xác minh token và authorization.

### 12.2. Refresh token rotation

Một authorization server có thể dùng **refresh token rotation**: mỗi lần refresh thành công trả **refresh token mới**, làm token cũ không còn dùng được theo chính sách provider. Thiết bị cần:

1. Gửi token hiện hành tới đúng token endpoint qua HTTPS.
2. Nhận response có access token mới và refresh token mới nếu provider cấp.
3. **Ghi nhất quán credential bundle mới** vào vùng lưu trữ bảo vệ.
4. Chỉ sau đó cho những request khác dùng phiên mới.
5. Không dùng lại refresh token cũ từ một callback đến muộn.
6. Nếu server phát hiện **token reuse**, thực hiện reauth/revocation theo chính sách thay vì tiếp tục retry.

**Không được tự định nghĩa refresh token cũ luôn hợp lệ thêm vài giây**: rotation grace và reuse detection thuộc hợp đồng authorization server.

### 12.3. Timeout khi refresh là một trạng thái khó

Ví dụ server đã xoay refresh token từ **R7 sang R8**, nhưng phản hồi mang R8 bị mất. Client chỉ giữ R7 và không biết server đã chuyển. Một retry bằng R7 có thể bị coi là reuse. **Không có phép mã hóa storage nào tự phục hồi R8 khi client chưa nhận được**; giải pháp phải đến từ provider/backend: chính sách retry/grace an toàn, session recovery hoặc yêu cầu đăng nhập lại.

Đây là lý do cần phân biệt **lỗi mạng tạm, refresh invalid_grant và phiên bị thu hồi**. Không tạo vòng lặp refresh vô hạn mỗi khi một API trả 401.

## 13. Nhiều request cùng nhận HTTP 401: single-flight refresh

Giả sử màn hình chính đồng thời tải 6 endpoint. Access token vừa hết hạn, cả 6 request đều trả HTTP 401. Nếu mỗi request tự refresh bằng cùng **R7**, server có thể phát các response R8/R9 cạnh tranh, khiến client lưu token cũ hoặc bị cơ chế reuse detection chặn.

**Single-flight** nghĩa là những request cần cùng một thao tác refresh sẽ chia sẻ một lượt refresh/đợi một kết quả, thay vì mỗi request tự tạo một refresh độc lập.

~~~mermaid
sequenceDiagram
    participant A as GET A
    participant B as GET B
    participant C as GET C
    participant M as SessionManager
    participant S as Authorization server
    A->>M: 401 với access token cũ
    B->>M: 401 với access token cũ
    C->>M: 401 với access token cũ
    M->>M: Lock / kiểm tra generation mới nhất
    M->>S: Một refresh bằng R7
    S-->>M: Access mới + R8
    M->>M: Lưu bundle mới vào vault
    M-->>A: Access mới
    M-->>B: Access mới
    M-->>C: Access mới
    Note over A,C: Retry theo policy, không retry vô hạn
~~~

### 13.1. Kotlin: khung single-flight dùng Mutex riêng cho refresh

~~~kotlin
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.sync.Mutex

class TokenBundle(
    val ownerID: String,
    val access: String,
    val refresh: String,
    val expiresAtEpochSeconds: Long,
    val generation: Long
)

interface CredentialStore {
    suspend fun read(): TokenBundle?
    // Phải kiểm owner/generation nguyên tử tại ranh giới lưu phiên.
    suspend fun replaceIfCurrent(
        expected: TokenBundle,
        replacement: TokenBundle
    ): Boolean
}

interface AuthorizationApi {
    suspend fun rotate(refreshToken: String): TokenBundle
}

class ReauthenticationRequired : Exception()

class SessionCoordinator(
    private val store: CredentialStore,
    private val authorizationApi: AuthorizationApi
) {
    private val refreshMutex = Mutex()

    suspend fun refreshAfter401(
        ownerID: String,
        accessTokenUsedByFailedRequest: String
    ): TokenBundle {
        refreshMutex.lock()
        try {
            val current = store.read()
                ?: throw ReauthenticationRequired()
            if (current.ownerID != ownerID) {
                throw ReauthenticationRequired()
            }

            // Request khác đã refresh trong lúc ta chờ mutex.
            if (current.access != accessTokenUsedByFailedRequest) {
                return current
            }

            val rotated = try {
                authorizationApi.rotate(current.refresh)
            } catch (cancel: CancellationException) {
                throw cancel
            }

            if (rotated.ownerID != ownerID) {
                throw ReauthenticationRequired()
            }
            // Không được ghi bundle A nếu logout/login đã thay đổi phiên.
            if (!store.replaceIfCurrent(current, rotated)) {
                throw ReauthenticationRequired()
            }
            return rotated
        } finally {
            refreshMutex.unlock()
        }
    }
}
~~~

**Giới hạn rất quan trọng của ví dụ:**

- Mutex này **chỉ bảo vệ refresh của một SessionCoordinator instance trong một process**. Nếu ứng dụng có nhiều process/worker dùng chung phiên, phải có chiến lược đồng bộ đa tiến trình hoặc một session owner tập trung.
- Mã **giữ mutex trong khi gọi mạng** để minh họa single-flight; mutex phải dành riêng cho refresh, có deadline phù hợp và không được dùng để khóa toàn bộ thao tác UI.
- Nếu coroutine refresh bị hủy sau khi server rotation nhưng trước khi **store.write** thành công, phiên có thể cần **reauth/recovery**. Trong sản phẩm thật, thao tác refresh nên được một **session-owned coordinator** quản lý, không bị hủy tùy tiện chỉ vì một màn hình rời đi; requester có thể ngừng đợi nhưng hoạt động session phải có owner và policy riêng.
- **replaceIfCurrent** phải có ngữ nghĩa kiểm tra nguyên tử tại tầng lưu phiên: cùng owner và session revision/generation, chưa bị logout/đổi phiên; nếu không khớp, không được ghi. Code chưa triển khai primitive này; **SecItemUpdate và SharedPreferences đơn lẻ không tự cung cấp compare-and-swap trên toàn bộ một session**. Nếu đa tiến trình, cần thiết kế giao thức đồng bộ phù hợp.
- TokenBundle được định nghĩa là **class thường**, tránh data-class tự sinh toString in raw token khi vô tình debug; vẫn tuyệt đối không log toàn bộ object chứa secret.
- Mẫu không tự retry mọi HTTP 401; retry request gốc tối đa theo chính sách. **Không tự replay POST chưa rõ kết quả khi thiếu idempotency**, ngay cả khi đã refresh thành công.

### 13.2. Vì sao không dùng MutableStateFlow làm kho token?

StateFlow có thể hữu ích cho **SignedIn/SignedOut/NeedsReauth**, nhưng không phải secure storage. Nếu một StateFlow chứa TokenBundle được expose cho UI, nhiều observer và debug tooling có thể đọc token hơn mức cần. Giữ bearer secret trong session coordinator; public state không chứa secret.

### 13.3. Android Authenticator và interceptor

OkHttp hỗ trợ **interceptor/authenticator**, nhưng nếu refresh từ Authenticator chạy blocking trên thread network, cần tránh deadlock, refresh lặp, race và rò credential; không gọi lại cùng client theo cách làm nghẽn connection pool. Có thể thiết kế một coordinator async ở repository hoặc dùng integration đã được kiểm thử. Điểm cốt lõi không phải chọn hook nào mà là **một lượt refresh, timeout, cancellation và cập nhật bundle đúng**.

## 14. iOS: actor quản lý phiên thay vì để từng View tự refresh

Trong Swift concurrency, một **actor** là lựa chọn hợp lý để cô lập trạng thái session. Actor giúp bảo vệ việc truy cập một số biến trạng thái, nhưng vì actor có thể **reentrant qua await**, vẫn cần một cơ chế **in-flight Task** hoặc generation check để tránh nhiều refresh chồng lên nhau.

~~~swift
import Foundation

struct SessionTokens: Sendable, CustomStringConvertible {
    let ownerID: String
    let access: String
    let refresh: String
    let expiry: Date
    let generation: Int

    var description: String {
        "SessionTokens(secrets redacted)"
    }
}

protocol SessionTokenBackend: Sendable {
    func refresh(using token: String) async throws -> SessionTokens
}

protocol SessionTokenStore: Sendable {
    func load() async throws -> SessionTokens?
    func replaceIfCurrent(
        expected: SessionTokens,
        replacement: SessionTokens
    ) async throws -> Bool
}

enum ReauthError: Error {
    case missingSession
    case sessionChanged
}

actor TokenCoordinator {
    private let store: any SessionTokenStore
    private let backend: any SessionTokenBackend
    private var inFlight: Task<SessionTokens, Error>?
    private var inFlightOwnerID: String?

    init(store: any SessionTokenStore, backend: any SessionTokenBackend) {
        self.store = store
        self.backend = backend
    }

    func refreshIfNeeded(ownerID: String, failedAccess: String) async throws
        -> SessionTokens {
        if let inFlight {
            guard inFlightOwnerID == ownerID else {
                throw ReauthError.sessionChanged
            }
            return try await inFlight.value
        }

        // Gán inFlight trước điểm await đầu tiên để các caller khác chia sẻ.
        let store = self.store
        let backend = self.backend
        let task = Task {
            guard let current = try await store.load() else {
                throw ReauthError.missingSession
            }
            guard current.ownerID == ownerID else {
                throw ReauthError.sessionChanged
            }
            if current.access != failedAccess {
                return current
            }
            let updated = try await backend.refresh(
                using: current.refresh
            )
            guard updated.ownerID == ownerID else {
                throw ReauthError.sessionChanged
            }
            guard try await store.replaceIfCurrent(
                expected: current,
                replacement: updated
            ) else {
                throw ReauthError.sessionChanged
            }
            return updated
        }
        inFlight = task
        inFlightOwnerID = ownerID
        defer {
            inFlight = nil
            inFlightOwnerID = nil
        }
        return try await task.value
    }
}
~~~

**Đây là một phác thảo nâng cao**, không phải session manager đầy đủ để copy vào sản phẩm. Trong **Swift actor**, **await** cho phép những call khác đi vào actor; vì thế **inFlight** cần được quản lý cùng **logout/generation**, và việc chờ cùng một Task có thể truyền lỗi cho nhiều requester. **replaceIfCurrent** phải được triển khai với so khớp owner, session revision/generation và cập nhật nguyên tử trong session owner; Keychain không tự cung cấp transaction compare-and-swap đa tiến trình. Nếu một requester hủy, phải quyết định session-owned Task có tiếp tục không. Cần xử lý lỗi vault, account switch, 401 retry guard và chính sách refresh rotation. Với Swift 6 strict concurrency, review **Sendable**, actor isolation và dependency implementation theo toolchain của dự án.

### 14.1. Rủi ro của inFlight Task khi đăng xuất

Giả sử A đang refresh, người dùng đăng xuất rồi đăng nhập B. Nếu response của A đến muộn và **store.save** vẫn ghi vào “current session” không kiểm owner, B có thể dùng nhầm token của A. Thiết kế thực tế phải gắn refresh với **ownerID + sessionGeneration**, kiểm trước lúc commit, và khi logout phải vô hiệu các response thuộc thế hệ cũ.

### 14.2. Đồng bộ refresh và Keychain

Một actor bảo vệ **bộ nhớ trong tiến trình**, không thay Keychain. Token mới phải được ghi bền vững theo contract trước khi báo refresh hoàn tất. Nếu một extension hoặc tiến trình khác dùng cùng Keychain Access Group, cần phối hợp multi-process/generation ở mức lưu trữ hoặc backend.

## 15. Gắn access token vào request như thế nào cho an toàn?

**Access token phải được gửi tới đúng resource server**, trong header xác thực theo hợp đồng (thường là **Authorization: Bearer ...**), qua HTTPS với TLS verification còn hiệu lực. Không tự đưa token vào query parameter, deep link hoặc URL của ảnh vì URL có thể xuất hiện trong lịch sử, cache, referrer, proxy hoặc log.

### 15.1. Bộ gửi yêu cầu phải nhận biết endpoint

~~~text
API call tới https://api.fieldnotes.example.test/reports
    → session owner xác minh account/issuer/audience
    → lấy access token hiện hành từ SessionManager
    → gắn Authorization header cho endpoint được phép
    → gửi qua HTTPS
    → phân loại status/transport và token expiry

Request tới https://images.other-service.example.test/
    → KHÔNG tự động đính token FieldNotes
~~~

**Các hostname là tên giả định**. Với redirect hoặc môi trường có nhiều API domain, cần kiểm tra thư viện HTTP xử lý Authorization header khi chuyển host; không dựa vào một interceptor toàn cục có thể làm rò bearer token tới máy chủ ngoài allowlist.

### 15.2. Kotlin: tạo header ở ranh giới repository

~~~kotlin
import okhttp3.Request

fun authenticatedRequest(
    original: Request,
    token: String,
    expectedHost: String
): Request {
    require(original.url.isHttps)
    require(original.url.host == expectedHost)

    return original.newBuilder()
        .header("Authorization", "Bearer " + token)
        .build()
}
~~~

Mẫu trên chỉ minh họa **allowlist một host và HTTPS**; app thật còn phải kiểm scheme, port, redirect, session owner và cách hủy/retry phù hợp. **Không log request headers toàn bộ** khi token đã được gắn. Cần redaction nếu dùng OkHttp logging interceptor hoặc network tracing.

### 15.3. Swift: token chỉ được sử dụng trong request hợp lệ

~~~swift
import Foundation

enum RequestAuthError: Error {
    case invalidDestination
}

func authorizedRequest(
    url: URL,
    accessToken: String
) throws -> URLRequest {
    guard
        url.scheme == "https",
        url.host == "api.fieldnotes.example.test"
    else {
        throw RequestAuthError.invalidDestination
    }
    var request = URLRequest(url: url)
    request.setValue(
        "Bearer " + accessToken,
        forHTTPHeaderField: "Authorization"
    )
    return request
}
~~~

Ở đây, code dùng một host giả định và không xử lý redirect; **URLSession delegate hoặc policy network** phải kiểm soát chuyển hướng tới domain không thuộc trust boundary. Sản phẩm phải xác minh TLS/ATS và tránh chuyển token từ API production sang staging bằng một thay đổi baseURL không được kiểm soát.

### 15.4. Không nên cache response nhạy cảm tùy tiện

Response chứa hồ sơ, công việc hoặc thông tin riêng tư có thể cần **Cache-Control**, storage policy và xử lý logout rõ. **Token được bảo vệ** không đồng nghĩa dữ liệu trả về tự được bảo vệ; khi dùng URLCache/OkHttp Cache, phải bảo đảm dữ liệu đúng account và không còn truy cập được trái quyền sau logout/đổi tenant.

## 16. Biometric và khóa thiết bị: dùng đúng mục đích

Face ID/Touch ID/BiometricPrompt có thể giúp **xác nhận người đang sử dụng thiết bị** trước khi mở dữ liệu nhạy cảm. Tuy nhiên, yêu cầu xác thực sinh trắc ở mỗi lần HTTP refresh có thể làm tác vụ nền không chạy được hoặc tạo UX xấu.

### 16.1. iOS

Keychain hỗ trợ các cấu hình access control liên quan user presence/biometric cho trường hợp phù hợp; việc đọc item có thể yêu cầu interaction của người dùng. **kSecAttrAccessibleWhenPasscodeSetThisDeviceOnly** cũng có điều kiện passcode cụ thể. Nếu refresh cần chạy khi điện thoại khóa, phải xác định token nào được phép truy cập trong trạng thái đó và giới hạn rủi ro.

### 16.2. Android

Android Keystore có các tham số yêu cầu xác thực người dùng (ví dụ **setUserAuthenticationRequired**) và chính sách device credential/biometric tùy Android API. Với **authentication-bound key**, một số tình huống thay đổi khóa máy/đăng ký biometric có thể làm key không khả dụng hoặc phải xác thực lại. Không chọn yêu cầu này cho refresh cần chạy nền nếu không thiết kế giải pháp khi người dùng vắng mặt.

### 16.3. Khóa màn hình không phải logout

Khi thiết bị khóa, một secret có thể **tạm không đọc được** theo class/key policy; không tự xóa phiên và xóa nháp chưa đồng bộ. Khi thiết bị mở khóa, có thể cho phép đọc tiếp theo chính sách. Nếu OS báo key đã bị vô hiệu vĩnh viễn, chuyển sang reauthentication và khôi phục dữ liệu theo quy định.

## 17. Đăng xuất: xóa token cục bộ, thu hồi server và dừng việc cũ

Một nút **Đăng xuất** không chỉ là chuyển UI từ Home về Login. Nó thay đổi ranh giới tin cậy của toàn ứng dụng.

~~~mermaid
flowchart TD
    LOGOUT["Người dùng chọn Đăng xuất tài khoản A"] --> MARK["Đánh dấu session A hết hiệu lực cục bộ"]
    MARK --> CANCEL["Hủy request và refresh thuộc A"]
    CANCEL --> REVOKE["Gửi yêu cầu revocation nếu backend hỗ trợ và policy cho phép"]
    REVOKE --> DELETE["Xóa token/cached credentials A khỏi vault"]
    DELETE --> CLEAN["Cô lập data cache/outbox A theo chính sách"]
    CLEAN --> UI["UI SignedOut, không hiển thị dữ liệu riêng của A"]
    UI --> B["Đăng nhập B dùng session generation mới"]
~~~

### 17.1. Nếu không có Internet khi đăng xuất

UI có thể **ngừng sử dụng token cục bộ ngay**, xóa credentials theo policy và đánh dấu session không còn dùng, nhưng **không được tuyên bố server đã thu hồi thành công** nếu request revocation chưa tới được backend. Cần phân biệt:

- **Local logout:** app không còn dùng credential đó và không hiển thị dữ liệu A cho người khác.
- **Server-side revocation:** backend xác nhận vô hiệu token/refresh family hoặc phiên.
- **Remaining access token lifetime:** access token đã cấp có thể vẫn hợp lệ ở phía server cho tới expiry nếu backend chưa thu hồi.

Nếu revocation yêu cầu refresh token còn tồn tại, sắp xếp luồng phù hợp để không xóa secret trước khi gửi mà cũng **không giữ nó vô hạn** vì thiếu mạng. Có thể cần server-issued revoke mechanism/short-lived token và quy trình hỗ trợ khẩn cấp. Không lưu plaintext refresh token trong một WorkManager task để “gửi revoke sau”.

### 17.2. Thứ tự thao tác và lỗi từng bước

**Không có một thứ tự tuyệt đối cho mọi sản phẩm**, vì policy revocation, offline support và yêu cầu bảo vệ người dùng khác nhau. Điều bất biến là **ngừng dùng session A để tạo request mới và vô hiệu các callback cũ trong UI ngay khi logout được chấp nhận**. Các tác vụ cleanup/revocation có thể trả trạng thái thành công/thất bại riêng, không tự biến trạng thái server thành thành công giả.

### 17.3. Multi-account và Keychain/Keystore cleanup

Nếu app hỗ trợ nhiều account cùng lúc, đừng xóa **toàn bộ Keychain access group** hoặc **Keystore key dùng chung** khi chỉ đăng xuất A nếu thao tác đó làm B mất token. Thay vào đó:

- Xác định token bundle của đúng A và môi trường.
- Xóa secret của A, giữ B nếu chính sách cho phép.
- Vô hiệu các request, pending routes và refresh generation cũ của A.
- Đánh giá quyền truy cập bản nháp A và nơi lưu ảnh ngoại tuyến.
- Khi người dùng chọn **Xóa toàn bộ dữ liệu tài khoản trên máy**, phạm vi cleanup rộng hơn logout thông thường và cần UX rõ.

### 17.4. “Xóa” không luôn đồng nghĩa xóa vật lý tuyệt đối

Xóa Keychain item/ciphertext hoặc mã hóa bằng key đã bị hủy giúp ứng dụng không còn đọc được secret theo cơ chế thông thường, nhưng không nên hứa **mọi bản sao ở RAM, snapshot, backup, server log hoặc lưu trữ flash đã biến mất tuyệt đối**. Chính sách bảo mật còn cần giảm lifetime, loại trừ log/backup và thu hồi phía server.

## 18. Chuyển tài khoản khi request đang chạy: bảo vệ owner và generation

Một lỗi khó nhận ra:

~~~text
T0  Account A đang đăng nhập, GET /reports/A bắt đầu.
T1  User logout A, login B.
T2  Session B đã được ghi vào vault.
T3  Response GET của A đến muộn.
T4  ViewModel dùng response A để cập nhật màn hình đang thuộc B.
~~~

Ngay cả khi token của B đã được lưu an toàn, **dữ liệu A vẫn có thể bị lộ qua callback cũ**. Một thiết kế an toàn cần:

1. Mỗi request gắn **ownerID + sessionGeneration + requestID**.
2. Khi logout/đổi account, vô hiệu generation của A và hủy request còn thuộc A.
3. Trước khi ghi UI state/cache, kiểm owner/generation vẫn khớp.
4. Backend luôn kiểm quyền theo token hiện tại; UI client-side chỉ là lớp phòng vệ bổ sung.
5. Nếu refresh A hoàn tất sau logout, **không cho nó ghi đè bundle B**.

**Không dùng một biến toàn cục currentAccessToken không có owner/generation** khi sản phẩm hỗ trợ multiaccount, multiwindow hoặc nhiều worker.

## 19. Token, lưu trữ ngoại tuyến và tác vụ nền

**Biên bản công việc ngoại tuyến** và **credential để gửi biên bản** là hai tài sản khác nhau. Một bản nháp có thể được phép lưu ngay khi không có Internet; điều đó **không có nghĩa refresh token được gửi, sao chép hoặc nhúng vào bản nháp**.

| Trạng thái | Điều được làm | Điều không được suy ra |
|---|---|---|
| **Offline, session đã từng hợp lệ** | Tiếp tục thao tác offline theo quyền/cache policy; lưu bản nháp bền vững | Quyền server chắc chắn vẫn chưa bị thu hồi. |
| **Access token hết hạn khi offline** | Giữ outbox chờ có mạng, có thể hiển thị PendingSync | Không tự tạo token mới hoặc báo Synced. |
| **Refresh token không đọc được vì device lock** | Defer tác vụ hoặc yêu cầu unlock theo policy | Không coi token đã bị revoke và tự xóa nháp. |
| **Worker gặp HTTP 401** | Điều phối refresh một lần nếu còn hợp lệ | Không retry mọi lệnh POST thiếu idempotency. |
| **Refresh token bị thu hồi** | Dừng sync tự động, yêu cầu đăng nhập lại, giữ pending data theo policy | Không gắn token của tài khoản khác để gửi nháp cũ. |
| **Account A logout, outbox A còn bản nháp** | Cô lập bản nháp, xác định chính sách giữ/xóa/export | Không gửi nó với session B. |
| **Process death** | Khôi phục vault state và outbox database | Coroutine/Task cũ vẫn còn sống. |

### 19.1. Android WorkManager

WorkManager thích hợp với nhiều công việc cần lên lịch và tồn tại khi UI đóng, nhưng Worker **không nên chứa refresh token trong inputData**, progress output hoặc notification. Worker có thể gọi **SessionRepository** để lấy access token hợp lệ từ vault trong đúng account, rồi đọc outbox ID/payload theo quyền. Nếu credential không khả dụng do khóa thiết bị/reauth, Worker phải dừng hoặc trả kết quả theo policy, không retry vô hạn gây hao pin.

### 19.2. iOS background URLSession và BGTaskScheduler

Nhiệm vụ nền chỉ có thể đọc Keychain item theo **accessibility** và trạng thái thiết bị cho phép. Nếu cần tiếp tục sau khi máy khóa, lựa chọn Keychain accessibility là quyết định bảo mật có ảnh hưởng trực tiếp. Background transfer, Task async và BGTaskScheduler có semantics khác nhau; **không hứa mọi Task sẽ sống qua terminate** hoặc tự có quyền đọc secret khi máy vừa khởi động nhưng chưa unlock lần đầu.

### 19.3. Không buộc token hết hạn phải xóa bản nháp

Nếu người dùng đã nhấn **Lưu cục bộ** và repository ghi thành công, việc refresh token bị revoke không tự có lý do xóa dữ liệu nghiệp vụ đã cam kết, trừ khi policy bảo mật/retention yêu cầu. Nên đặt bản nháp vào trạng thái **NeedsAuthentication** và bảo vệ quyền truy cập local theo owner, thay vì hiển thị “Đã đồng bộ” sai hoặc xóa âm thầm.

## 20. Bảo vệ secret khỏi log, cache và công cụ hỗ trợ phát triển

### 20.1. Những chỗ thường làm lộ token

| Nguồn rò rỉ | Ví dụ | Phòng vệ |
|---|---|---|
| **HTTP logging interceptor** | In nguyên Authorization header | Redact Authorization, Cookie và token response. |
| **Crash reporting** | Attach request body chứa refresh token | Chặn/che PII/secret trong breadcrumb, attachment. |
| **Debug println/Logcat/os_log** | In token sau khi parse JSON | Không log secret ở mọi build; chỉ trạng thái thành công/mã lỗi. |
| **Analytics event** | Trường tokenExpiresWithJwt chứa raw token | Chỉ gửi expiry bucket hoặc trạng thái không nhạy cảm. |
| **URL/deep link** | Truyền access_token qua query | Không gửi bearer token trong URL; dùng code exchange đúng giao thức. |
| **Clipboard** | Cho nút “Copy token” ở màn debug production | Không expose token, hạn chế debug tools. |
| **Screen/recents snapshot** | Secret hiển thị trong TextField | Không render token; cân nhắc screen protections cho dữ liệu nhạy cảm. |
| **WebView/JavaScript bridge** | Đưa refresh token sang JS context | Giữ token ở native session layer, tránh JS exposure. |
| **Unencrypted backup** | Sao lưu SharedPreferences plaintext | Không lưu plaintext, cấu hình backup đúng. |
| **Code/config** | Hardcode refresh token để thử API | Không commit secret; dùng test credential ngắn hạn, secret management đúng. |

### 20.2. Test và telemetry cũng phải giảm dữ liệu

Không ghi token thật vào test snapshot, fixture repo hoặc video hướng dẫn. Nếu cần kiểm authentication header trong unit test, dùng giá trị giả như **test-access-token** và so sánh qua fake transport; production logs chỉ nên có **operationID không nhạy cảm, HTTP status và loại lỗi**, không có raw JWT/refresh token.

### 20.3. Giữ bí mật ngay cả khi “đã mã hóa”

Ciphertext là dữ liệu có thể bị đoán cấu trúc và copy/replay giữa các bản lưu nếu thiết kế thiếu version/AAD. Vì vậy, tệp encrypted blob vẫn cần giới hạn quyền và lifecycle; không tải ciphertext lên backend/analytics nếu không cần. Key rotation và migration phải được thiết kế cùng cơ chế phiên, tránh để các blob cũ tồn tại vô thời hạn.

## 21. Kiểm thử token vault theo nhiều tầng

**Không chỉ test rằng save rồi read trả cùng String.** Một token vault đúng phải bảo vệ secret khỏi đường lưu sai, xử lý lỗi key/backup, phân biệt account và không ghi đè phiên khi refresh/logout cạnh tranh.

### 21.1. Ma trận kiểm thử 40 tình huống

| Mã | Điều kiện/thao tác | Kỳ vọng |
|---|---|---|
| **T01 — Lưu trên iOS** | Ghi refresh token vào Keychain generic-password item | Đọc lại được khi điều kiện accessibility cho phép; không có bản plaintext trong UserDefaults. |
| **T02 — Update Keychain** | Ghi lại item cùng service/account | Item được cập nhật, không tạo hai bản ghi với ID trùng. |
| **T03 — Delete Keychain** | Xóa item đã có và xóa lại | Xóa đúng scope; lần xóa sau xử lý notFound hợp lệ. |
| **T04 — iOS khóa máy** | Đọc WhenUnlockedThisDeviceOnly khi thiết bị khóa | Không tự kết luận token bị thu hồi; xử lý trạng thái không khả dụng. |
| **T05 — Passcode policy** | Item yêu cầu passcode nhưng điều kiện không thỏa | Chuyển sang recovery/reauth phù hợp. |
| **T06 — Keychain entitlement** | Access group cấu hình sai | Báo lỗi cấu hình; không fallback sang lưu plaintext. |
| **T07 — iOS migration** | Dùng ThisDeviceOnly rồi chuyển sang máy mới | Không giả định item được chuyển; có đường đăng nhập lại. |
| **T08 — iOS reinstall** | Gỡ/cài lại app | Hành vi phục hồi phiên đúng policy, không dựa vào giả định Keychain tự xóa. |
| **T09 — Android lưu** | Mã hóa refresh token và ghi ciphertext | SharedPreferences không chứa token nguyên văn. |
| **T10 — Android read** | Đọc cùng account và khóa Keystore hợp lệ | AES-GCM verify tag, trả token đúng. |
| **T11 — AES-GCM IV** | Ghi cùng token hai lần | Không dùng IV cố định; blob phù hợp authenticated encryption. |
| **T12 — Blob tamper** | Sửa một byte ciphertext/tag | Giải mã thất bại, không trả token giả. |
| **T13 — Wrong account AAD** | Đưa ciphertext A vào khóa lưu B | Không đọc thành refresh token của B. |
| **T14 — Android key loss** | Khóa bị mất/invalidated | Không tạo key mới rồi lặng lẽ xem blob cũ hợp lệ; có reauth. |
| **T15 — Android backup** | Restore ciphertext lên máy khác không có khóa | Có lỗi recovery kiểm soát, không crash/vòng đăng nhập vô hạn. |
| **T16 — Android KeyStore capability** | Thiết bị không có StrongBox | Không hứa hardware-backed/StrongBox trong mọi trường hợp. |
| **T17 — Android storage failure** | Disk commit thất bại | Không báo đã lưu token an toàn. |
| **T18 — Background locked** | Token/key không sẵn trong trạng thái khóa | Worker defer/retry theo policy, không xóa bản nháp. |
| **T19 — Access token expiry** | Token gần hết hạn theo server | Refresh chủ động theo clock-skew policy. |
| **T20 — Session revoked** | Server thu hồi refresh token | ReauthenticationRequired, không retry vô hạn. |
| **T21 — 401 concurrent** | Sáu request cùng thấy token A cũ | Một lượt refresh cho cùng phiên; callers nhận bundle mới. |
| **T22 — Token generation** | Callback refresh generation 7 tới sau generation 8 | Không ghi đè credentials mới bằng bản cũ. |
| **T23 — Rotation** | R7 đổi thành R8 | Lưu bundle mới đúng và không dùng lại R7 trái policy. |
| **T24 — Lost refresh response** | Server đã rotate nhưng response mất | Không tự suy rằng rotation thất bại chắc chắn; reauth/recovery theo provider. |
| **T25 — Refresh storage error** | Backend cấp R8 nhưng vault không ghi được | Không công nhận phiên mới sai; có recovery/reauth rõ. |
| **T26 — Parent cancellation** | User rời màn hình khi refresh đang diễn ra | Session coordinator xử lý lifetime riêng, không nuốt cancel hoặc bỏ rotation nửa chừng. |
| **T27 — Auth error 403** | API trả không có quyền | Không tự dùng refresh như cách mở rộng authorization. |
| **T28 — HTTP 401 loop** | Token mới vẫn bị server từ chối | Giới hạn số lần refresh/replay, không lặp vô hạn. |
| **T29 — Redirect leak** | Authenticated request bị redirect sang host lạ | Không gửi bearer token tới domain ngoài allowlist. |
| **T30 — TLS failure** | Hostname/certificate không hợp lệ | Kết nối thất bại an toàn, không bỏ TLS check. |
| **T31 — Logout offline** | Không có Internet khi logout | Dừng local session và phản ánh server revocation chưa xác nhận. |
| **T32 — Logout in-flight** | A logout khi refresh A đang chạy | Response A tới muộn không khôi phục session A/ghi đè B. |
| **T33 — Account switch** | Đăng nhập B sau A trên cùng thiết bị | B chỉ đọc đúng secret/dữ liệu B. |
| **T34 — Account isolation** | Token A bị thử gắn vào request B | Session owner và backend authorization từ chối. |
| **T35 — Outbox offline** | Ghi bản nháp khi access token hết hạn | Nháp vẫn lưu cục bộ theo policy, sync chờ xác thực. |
| **T36 — Worker auth** | Worker cần token khi khóa máy | Không nhét token vào inputData; xử lý vault unavailable. |
| **T37 — Process death** | Token lưu hợp lệ, app bị OS kill | Có thể phục hồi session theo vault/policy, không lệ thuộc ViewModel RAM. |
| **T38 — Telemetry** | HTTP 401 hoặc exception lúc decrypt | Log không chứa access/refresh token hoặc ciphertext đầy đủ. |
| **T39 — OAuth redirect** | Redirect có state sai / code bị thay | Không exchange hoặc lưu token; flow thất bại an toàn. |
| **T40 — Accessibility** | Người dùng cần đăng nhập lại | Thông báo và nút đăng nhập lại truy cập được bằng VoiceOver/TalkBack. |

### 21.2. Các lớp kiểm thử

| Tầng | Có thể xác minh | Không thể thay thế |
|---|---|---|
| **Unit test SessionManager** | Expiry, clock skew, single-flight, generation và phân loại 401 | Chưa chứng minh Keychain/Keystore trên thiết bị hoạt động. |
| **Vault integration test** | SecItem API, AES-GCM round trip, lỗi tag, xóa đúng account | Chưa chứng minh server đã revoke token. |
| **HTTP contract test** | Authorization header, redirect policy, refresh response/rotation | Chưa chứng minh runtime bị compromise là an toàn. |
| **Android instrumentation** | KeyStore capability, khóa màn hình, backup rules, WorkManager | Không chứng minh server idempotency nếu backend không có hợp đồng. |
| **iOS device test** | Keychain accessibility, app lifecycle, extension/access group khi có | Simulator không thay thiết bị thật trong mọi tình huống. |
| **Backend/security test** | Token expiry/revocation/reuse detection, issuer/audience và authorization | Không chứng minh UX reauth dễ sử dụng. |
| **End-to-end** | Đăng nhập, đổi account, offline, logout, restart | Không thay pentest/threat modeling theo sản phẩm. |

### 21.3. Không dùng token thật trong test

Sử dụng token giả với môi trường/issuer kiểm soát và data fixture không nhạy cảm. Khi kiểm tra log, **scan các output giả định** để xác nhận không có header Authorization hoặc refresh payload. Không commit token production vào source, screenshot hay báo cáo kiểm thử.

## 22. Kịch bản Gherkin để nghiệm thu

~~~gherkin
Feature: Lưu và sử dụng token an toàn trong FieldNotes

  Scenario: Refresh token được bảo vệ khi lưu trên Android
    Given tài khoản A đăng nhập thành công
    And server trả refresh token R7
    When ứng dụng lưu credential cho A
    Then khóa AES được quản lý qua Android Keystore
    And storage chỉ chứa ciphertext và metadata cần thiết
    And không có R7 nguyên văn trong SharedPreferences hoặc log

  Scenario: Refresh token được bảo vệ khi lưu trên iOS
    Given tài khoản A đăng nhập thành công trên iPhone
    When ứng dụng lưu refresh token vào Keychain
    Then item có service, account và accessibility phù hợp
    And không sao chép token sang UserDefaults hoặc SceneStorage

  Scenario: Điện thoại bị khóa không có nghĩa phiên đã bị thu hồi
    Given Keychain item chỉ khả dụng khi iPhone được mở khóa
    And ứng dụng cần token trong khi điện thoại đang khóa
    When truy cập Keychain báo không thể tương tác
    Then ứng dụng không tự khẳng định server đã revoke
    And giữ bản nháp cục bộ theo policy
    And có đường thực hiện lại khi điều kiện truy cập được đáp ứng

  Scenario: Nhiều request 401 dùng chung một refresh
    Given sáu API request đang dùng cùng access token hết hạn
    And vault có refresh token R7 hợp lệ
    When cả sáu request nhận HTTP 401
    Then session coordinator không phát sáu lệnh refresh độc lập
    And bundle mới được lưu trước khi các request dùng lại token
    And các API chỉ retry theo giới hạn và idempotency policy

  Scenario: Mất response sau refresh rotation
    Given server đã thay R7 bằng R8 theo chính sách rotation
    And client không nhận được response mang R8
    When client xử lý timeout refresh
    Then ứng dụng không tự coi R7 vẫn luôn hợp lệ
    And không tạo vòng lặp refresh vô hạn
    And áp dụng provider recovery hoặc yêu cầu xác thực lại

  Scenario: Đổi tài khoản không làm lộ phiên cũ
    Given tài khoản A có một request và refresh chưa hoàn tất
    When người dùng đăng xuất A và đăng nhập B
    And response của A tới muộn
    Then vault của B không bị ghi đè bằng token A
    And màn hình B không hiển thị dữ liệu riêng của A
    And backend vẫn kiểm tra quyền theo account B

  Scenario: Backup ciphertext không có khóa giải mã
    Given Android đã lưu ciphertext bằng khóa Keystore của thiết bị A
    When backup được khôi phục lên thiết bị B không có khóa A
    Then ứng dụng nhận diện secret không thể phục hồi
    And không hardcode khóa để giải mã
    And có đường đăng nhập lại an toàn

  Scenario: Logout khi offline
    Given người dùng muốn đăng xuất A khi không có Internet
    When họ xác nhận đăng xuất
    Then ứng dụng ngừng sử dụng session A cục bộ
    And không tự tuyên bố backend đã thu hồi thành công
    And dữ liệu ngoại tuyến A được xử lý theo chính sách riêng

  Scenario: Worker không chứa token ở inputData
    Given bản nháp A đang chờ đồng bộ
    And WorkManager được lên lịch khi có mạng
    When worker bắt đầu xử lý
    Then worker lấy token qua session owner và vault phù hợp
    And không có refresh token trong inputData hoặc notification
    And nếu cần đăng nhập lại thì thao tác chờ được giữ theo policy

  Scenario: Secret không xuất hiện trong telemetry
    Given một HTTP request thất bại vì quyền hoặc timeout
    When ứng dụng ghi nhận sự kiện chẩn đoán
    Then log chỉ chứa mã lỗi và định danh thử nghiệm không nhạy cảm
    And không ghi JWT, refresh token, Authorization header hay mật khẩu
~~~

## 23. Bài thực hành: session vault cho ứng dụng FieldNotes

### 23.1. Dữ kiện giả định

FieldNotes có hai ứng dụng native: Android API 23+ và iOS với các Keychain/Swift concurrency API tương ứng. Nhân viên bảo trì **A** dùng ứng dụng trên điện thoại công ty; nhân viên **B** đôi khi dùng cùng thiết bị trong một ca khác. Backend hỗ trợ Authorization Code + PKCE, access token ngắn hạn, refresh-token rotation và API thu hồi phiên.

| Dữ kiện | Giá trị hoặc quy tắc của bài thực hành |
|---|---|
| **Tài khoản** | A và B là hai owner khác nhau, không chia sẻ credential bundle. |
| **Phiên A ban đầu** | Access token **AT7**, refresh token **RT7**, generation **7**. |
| **Giờ cấp AT7** | 2027-02-01 10:00:00 UTC (giả định). |
| **Hết hạn AT7** | 2027-02-01 10:15:00 UTC. |
| **Khoảng dự phòng refresh** | **60 giây** trước expiry. |
| **Kết quả refresh thành công** | Backend trả access token **AT8**, refresh token **RT8**, generation **8**. |
| **Backend rotation policy** | Khi RT8 được cấp thành công, RT7 không còn được sử dụng theo quy tắc của bài. |
| **iOS storage** | Keychain generic-password item, **WhenUnlockedThisDeviceOnly** cho phiên foreground. |
| **Android storage** | AES-GCM key trong Android Keystore; ciphertext app-private, không backup file chứa ciphertext. |
| **Kết nối** | Có thể offline sau khi lưu nháp, hoặc mất response lúc refresh. |
| **Outbox** | Có bản nháp **draft-A**, operation **op-A-create-1** đã ghi cục bộ. |
| **Đăng xuất** | UI phải ngừng sử dụng token A ngay; backend revocation có thể thất bại khi offline. |
| **Thông tin nhạy cảm** | Token và mật khẩu không được xuất hiện trong log/analytics/test snapshot. |

**Các ca bên dưới độc lập** trừ khi đề ghi rõ tiếp nối. Đặc biệt, thời điểm refresh chủ động và việc RT7 bị dùng lại không được cộng dồn như một lần chạy duy nhất. Giá trị token ở đây là **chuỗi giả để học tập**, không phải thông tin đăng nhập.

### 23.2. Ca P1 — Refresh chủ động trước khi access token hết hạn

Ở **10:14:10 UTC**, session owner chuẩn bị gọi GET báo cáo. Access token AT7 hết hạn lúc **10:15:00 UTC** và policy dự phòng là **60 giây**.

Nhiệm vụ:

1. Xác định đây có phải thời điểm nên refresh chủ động không.
2. Giải thích vì sao cần chừa thời gian cho độ trễ mạng và chênh lệch đồng hồ.
3. Mô tả cách đọc refresh token RT7 từ vùng lưu trữ bảo vệ để gọi đúng token endpoint.
4. Sau khi nhận AT8/RT8, ghi bundle/generation 8 và chỉ gửi GET bằng token mới theo policy.

**Gợi ý tự đối chiếu:** 10:14:10 nằm trong cửa sổ 60 giây trước 10:15:00 (còn **50 giây**), nên với policy của đề cần refresh. Không dùng một JWT claim chưa xác minh như bằng chứng toàn bộ quyền server vẫn hợp lệ.

### 23.3. Ca P2 — Sáu request cùng trả 401

Sáu request GET bắt đầu gần nhau, đều mang AT7. Vì độ trễ mạng, cả sáu trả 401 sau khi AT7 hết hiệu lực. Backend bật refresh-token rotation.

Nhiệm vụ:

1. Vẽ một sequence diagram cho sáu caller và một **SessionCoordinator**.
2. Thiết kế **single-flight refresh** với mutex/actor và state inFlight.
3. Chỉ ra khi nào caller phải kiểm tra **accessTokenUsed** so với token mới đã lưu.
4. Mô tả phản ứng nếu backend trả **invalid_grant**.
5. Giới hạn retry GET và bảo đảm không tạo vòng lặp 401 → refresh vô hạn.

**Gợi ý tự đối chiếu:** **Sáu request không có nghĩa cần sáu lượt refresh**. Một refresh hợp lệ có thể phục vụ các caller cùng phiên nếu chúng vẫn được phép retry.

### 23.4. Ca P3 — Mất phản hồi sau rotation

Backend nhận RT7 và cấp RT8, nhưng response chứa RT8 **bị mất trên đường mạng**. Client chỉ biết request timeout, không có RT8 trong vault.

Nhiệm vụ:

1. Phân biệt tình huống này với server từ chối RT7 trước khi xử lý.
2. Giải thích vì sao retry RT7 có thể tạo sự kiện reuse/revocation.
3. Đề xuất cách hỏi backend/provider về **grace/recovery** nếu hợp đồng hỗ trợ.
4. Nếu không có recovery an toàn, thiết kế UX **Đăng nhập lại** không làm mất bản nháp đã lưu cục bộ.
5. Giải thích vì sao **mã hóa RT7 bằng AES-GCM/Keychain** không giải quyết mất RT8.

**Gợi ý tự đối chiếu:** không có kết luận “server chưa xoay token” chỉ từ timeout. Biện pháp khôi phục phụ thuộc provider; không tự nới lỏng rotation rule ở client.

### 23.5. Ca P4 — Android backup/restore và lỗi khóa

Máy A đã lưu ciphertext của RT7 bằng Keystore key **KA**. Bộ dữ liệu preferences được phục hồi trên máy B trong khi **KA không có** trên B.

Nhiệm vụ:

1. Vẽ đường mã hóa/giải mã với IV, ciphertext, tag và AAD.
2. Giải thích tại sao tạo khóa mới **KB** không giải mã được ciphertext cũ.
3. Thiết kế backup exclusion hoặc trải nghiệm reauthentication.
4. Viết unit/instrumentation test phát hiện blob sai tag/khóa không có.
5. Giải thích vì sao không dùng hằng số AES key nhúng trong source để “phục hồi”.

### 23.6. Ca P5 — Logout A, login B và callback đến muộn

A bấm Logout khi đang có một refresh request R7 và một GET công việc chưa hoàn tất. B đăng nhập trên cùng máy. Sau đó response của A về muộn.

Nhiệm vụ:

1. Gắn **accountID + sessionGeneration + requestID** cho từng tác vụ.
2. Chỉ ra điểm kiểm tra owner trước khi lưu token/hiển thị dữ liệu.
3. Định nghĩa lệnh hủy request thuộc A và local logout khi mất mạng.
4. Đưa ra chính sách cache/outbox/draft của A, không tự xóa dữ liệu trái hợp đồng.
5. Xác nhận bundle B không thể bị một response của A ghi đè.

### 23.7. Ca P6 — Bản nháp ngoại tuyến và tác vụ nền

Outbox có **draft-A/op-A-create-1**, đã ghi bền vững. Thiết bị không có mạng, access token hết hạn, refresh token có thể không truy cập được khi máy đang khóa.

Nhiệm vụ:

1. Xác định trạng thái UI phù hợp: SavedLocal, PendingSync hoặc NeedsAuthentication.
2. Trên Android, mô tả cách WorkManager lấy token từ SessionRepository thay vì inputData.
3. Trên iOS, phân tích accessibility class hiện tại có đáp ứng background transfer khi máy khóa không.
4. Nếu user logout A khi outbox chưa gửi, không dùng session B để sync dữ liệu A.
5. Xác định điều kiện đủ để báo **Đã đồng bộ**.

### 23.8. Phần triển khai cần nộp

Người học hoàn thiện những sản phẩm sau:

1. **Mô hình đe dọa** tối thiểu 6 đường làm lộ token và biện pháp giảm thiểu.
2. **Sơ đồ kiến trúc** App → SessionManager → SecureVault → AuthorizationServer/ResourceServer.
3. **iOS KeychainTokenVault** có save/read/delete, service/account/accessibility theo scope.
4. **AndroidRefreshTokenVault** với Keystore AES-GCM, IV/tag/AAD và ciphertext ở vùng riêng app.
5. **SessionCoordinator** xử lý expiry, 401, single-flight, rotation và reauth.
6. **Logout policy** tách local invalidation khỏi server revocation.
7. **Test matrix** tối thiểu 12 ca, gồm Keychain locked, Android key lost, 401 burst, logout race, refresh response lost, backup/restore, log redaction, offline sync và account isolation.
8. **Tài liệu quyết định**: vì sao chọn lưu access token trong RAM hoặc trong vault, điều kiện background và giới hạn bảo mật.

### 23.9. Tiêu chí tự đối chiếu

- Đã phân biệt access token/refresh token/ID token đúng vai trò.
- Không lưu plaintext refresh token ở UserDefaults/SharedPreferences thường.
- iOS sử dụng Keychain với selector/accessibility hợp lệ, không giả định Secure Enclave trực tiếp lưu String.
- Android dùng Keystore bảo vệ **khóa**; ciphertext, IV và tag được quản lý riêng.
- Có test tampering, backup/restore, khóa máy và tình huống vault tạm không khả dụng.
- Token rotation được ghi nhất quán, có chính sách khi response thất lạc.
- Nhiều caller 401 có single-flight, không tự kích hoạt nhiều refresh bằng cùng token.
- Logout/đổi account hủy/vô hiệu kết quả cũ; B không nhận token/dữ liệu A.
- Bản nháp offline được giữ theo đúng policy dù refresh token hết hạn.
- Không log secret và không coi một callback/toggle UI là bằng chứng backend revoke.

## 24. Những sai lầm phổ biến

| Sai lầm | Rủi ro | Sửa như thế nào? |
|---|---|---|
| Lưu refresh token trong UserDefaults/@AppStorage | Secret ở preference thường, không dùng Keychain | Dùng Keychain Services với accessibility thích hợp. |
| Lưu refresh token nguyên văn trong SharedPreferences/DataStore | Secret đọc được từ dữ liệu app nếu bị trích xuất | Mã hóa bằng key Android Keystore rồi lưu ciphertext, hoặc vault an toàn phù hợp. |
| Nghĩ Android Keystore là nơi ghi String token | Hiểu sai API và thiết kế storage | Keystore giữ khóa; mã hóa token bằng AES-GCM. |
| Dùng Base64 thay mã hóa | Secret vẫn được giải mã dễ dàng | Authenticated encryption hoặc Keychain. |
| Nhúng AES key trong source code | Key có thể bị trích từ APK/IPA | Tạo/giữ key bằng OS secure keystore. |
| AES-GCM dùng IV cố định | Phá giả định an toàn của GCM | IV khác nhau theo encryption/key và quản lý đúng. |
| Bỏ qua authentication tag | Không kiểm được sửa ciphertext | Kiểm tra GCM tag; lỗi là trạng thái bảo mật. |
| Lưu ciphertext nhưng backup khóa không tương thích | Restore tạo lỗi khó hiểu | Exclude backup/recovery/reauth theo policy. |
| Tin mọi máy Android có StrongBox | Feature không có trên nhiều thiết bị | Kiểm tra capability, có fallback phù hợp. |
| Bắt token vault error rồi ghi plaintext fallback | Vô hiệu toàn bộ bảo vệ | Lỗi rõ và reauthentication, không hạ cấp bảo mật. |
| Chọn WhenUnlocked rồi đòi refresh lúc máy khóa | Worker không truy cập được token | Thiết kế accessibility/background/UX nhất quán. |
| Dùng biometric cho mọi lần refresh nền | Tác vụ nền mắc kẹt khi user vắng mặt | Tách yêu cầu user presence và policy nền. |
| Lưu ID token rồi dùng gọi API | Audience/loại token sai | Dùng access token đúng resource server. |
| Hardcode client secret trong app native | Secret không thể được bảo vệ như confidential client | Auth Code + PKCE và contract native app. |
| Login trong WebView tùy ý để lấy mật khẩu | Nguy cơ phishing, lộ credential | System browser/auth session theo chuẩn. |
| Đưa access token vào deep link/query | Token xuất hiện ở URL/log/referrer | Header Authorization qua HTTPS, redirect kiểm soát. |
| Logging interceptor in mọi header | Token lộ ở log/crash report | Redact Authorization/Cookie/token response. |
| Tin encryption-at-rest bảo vệ RAM tuyệt đối | Attacker hook runtime vẫn lấy plaintext | Giảm lifetime/quyền, reauth/revocation, defense in depth. |
| Mỗi API 401 tự refresh riêng | Rotation race, token reuse | Single-flight refresh theo session owner. |
| Refresh token xong ghi access/refresh tách rời không nhất quán | Một token mới, một token cũ | Atomic credential bundle hoặc giao thức recovery. |
| Timeout refresh được hiểu là server chưa rotate | Retry token cũ có thể vi phạm reuse detection | Provider recovery/reauth, không suy diễn. |
| Retry 401 vô hạn | Vòng lặp mạng, hao pin, có thể khóa tài khoản | Giới hạn refresh/replay và error taxonomy. |
| Token A còn được ghi sau khi logout A | Lộ phiên/dữ liệu cho B | Owner/generation guard và cancellation. |
| Xóa tất cả Keystore keys khi logout A | Làm B mất token do dùng key chung | Xóa đúng account scope hoặc thiết kế key per-owner. |
| Logout offline nhưng UI báo server đã revoke | Người dùng có cảm giác an toàn sai | Phân biệt local logout với server revocation. |
| Token hết hạn thì xóa mọi bản nháp | Mất dữ liệu người dùng | PendingSync/NeedsReauth theo policy, giữ dữ liệu bền vững. |
| Worker nhận refresh token qua inputData | Secret có thể lọt vào worker metadata/log | Worker đọc qua SessionRepository/vault theo owner. |
| Xem JWT decode được là đã được xác thực | Có thể dùng claim giả/cũ | Backend kiểm issuer/audience/signature/expiry và permission. |
| Test bằng token production | Rủi ro lộ qua fixture/report | Dùng fake/test tokens và test server cô lập. |

## 25. Checklist trước khi phát hành

### 25.1. OAuth/session contract

- Native app dùng flow xác thực phù hợp, có PKCE/state/redirect validation và OIDC checks khi cần.
- Access token và refresh token có lifetime, audience, scope và issuer rõ.
- Backend hỗ trợ rotation/revocation hoặc có chính sách tương đương với rủi ro chấp nhận được.
- Có mô tả cụ thể cho lỗi refresh **invalid_grant**, mất response và thay đổi quyền.
- HTTP 401 có single-flight/giới hạn replay; HTTP 403 không bị coi là cần refresh.
- Refresh token không gửi tới resource server hoặc endpoint ngoài token endpoint.

### 25.2. Secure storage

- iOS lưu secret qua Keychain, selector và accessibility đúng owner/foreground/background.
- Android Keystore giữ key; secret được mã hóa authenticated, ciphertext app-private.
- Mã hóa có IV riêng, GCM tag/AAD phù hợp, không hardcode key hoặc fallback plaintext.
- Backup/restore, restore sang máy khác, khóa máy, passcode và key invalidation đã được thử.
- Có cách ghi bundle nhất quán và xử lý cạnh tranh/race khi refresh.
- Không cấp access group/extension hoặc nhiều process rộng hơn nhu cầu.

### 25.3. Network, runtime và dữ liệu

- Token chỉ được gửi tới domain/audience hợp lệ qua HTTPS.
- Redirect, HTTP logging, crash report và analytics đã được redaction.
- Logout/đổi account có owner/generation guard, hủy request và phân biệt server revocation.
- Access token in-memory có lifetime ngắn, không expose raw token cho UI.
- WorkManager/iOS background tasks không lưu token trong metadata và có xử lý device lock.
- Offline draft/outbox được tách khỏi secret và không báo Synced trước ACK server.
- Các dữ liệu cache/báo cáo được cô lập theo account/tenant, không chỉ token.

### 25.4. Chất lượng và vận hành

- Có unit/integration/device tests theo ma trận T01–T40.
- Có kịch bản lost refresh response, 401 burst, account switch và backup restore.
- Giao diện reauth có thông điệp dễ hiểu, focus/VoiceOver/TalkBack phù hợp.
- Log chỉ chứa mã lỗi/tình trạng phiên không nhạy cảm; không chứa JWT hoặc refresh token.
- Có quy trình thu hồi phiên khẩn cấp khi thiết bị mất và hướng dẫn người dùng.
- Có kế hoạch migration key alias/schema/Keychain service khi cập nhật ứng dụng.

## 26. Tài liệu kỹ thuật và tiêu chuẩn tham khảo

### 26.1. Tiêu chuẩn OAuth/OIDC và bảo mật ứng dụng

- [RFC 8252 — OAuth 2.0 for Native Apps](https://www.rfc-editor.org/rfc/rfc8252): flow xác thực cho ứng dụng native và external user-agent.
- [RFC 7636 — Proof Key for Code Exchange (PKCE)](https://www.rfc-editor.org/rfc/rfc7636): bảo vệ authorization code flow.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): hướng dẫn bảo mật OAuth, refresh token và rủi ro hiện đại.
- [RFC 6749 — OAuth 2.0](https://www.rfc-editor.org/rfc/rfc6749): thuật ngữ vai trò và grant.
- [RFC 7009 — Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): endpoint và semantics thu hồi token.
- [RFC 9449 — DPoP](https://www.rfc-editor.org/rfc/rfc9449): sender-constrained proof-of-possession khi hệ thống hỗ trợ.
- [OpenID Connect Core](https://openid.net/specs/openid-connect-core-1_0.html): ID token và các kiểm tra khi dùng OIDC.
- [OWASP Mobile Application Security](https://mas.owasp.org/): storage, authentication, network, logging và mobile security testing.

### 26.2. iOS

- [Apple — Keychain Services](https://developer.apple.com/documentation/security/keychain-services): item và API lưu credential.
- [Apple — SecItemAdd](https://developer.apple.com/documentation/security/secitemadd): tạo Keychain item.
- [Apple — SecItemCopyMatching](https://developer.apple.com/documentation/security/secitemcopymatching): đọc item theo selector.
- [Apple — SecItemUpdate](https://developer.apple.com/documentation/security/secitemupdate): cập nhật item.
- [Apple — SecItemDelete](https://developer.apple.com/documentation/security/secitemdelete): xóa item.
- [Apple — Keychain item accessibility](https://developer.apple.com/documentation/security/ksecattraccessible): lớp khả dụng của item theo trạng thái thiết bị.
- [Apple — ASWebAuthenticationSession](https://developer.apple.com/documentation/authenticationservices/aswebauthenticationsession): đăng nhập qua auth session hệ thống.
- [Apple — App Transport Security](https://developer.apple.com/documentation/bundleresources/information-property-list/nsapptransportsecurity): chính sách bảo vệ HTTP/TLS.

### 26.3. Android

- [Android Developers — Android Keystore system](https://developer.android.com/privacy-and-security/keystore): khóa mật mã và sử dụng trong Android.
- [Android Developers — Cryptography](https://developer.android.com/privacy-and-security/cryptography): hướng dẫn xử lý dữ liệu mã hóa.
- [Android Developers — KeyGenParameterSpec](https://developer.android.com/reference/android/security/keystore/KeyGenParameterSpec): thiết lập khóa AES và điều kiện sử dụng.
- [Android Developers — Data backup](https://developer.android.com/identity/data/autobackup): chính sách Auto Backup và cấu hình.
- [Android Developers — Credential Manager](https://developer.android.com/identity/sign-in/credential-manager): hỗ trợ trải nghiệm đăng nhập phù hợp.
- [Android Developers — Network security configuration](https://developer.android.com/privacy-and-security/security-config): cấu hình HTTPS, trust và pinning khi có lý do.
- [Android Developers — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager): tác vụ nền có giới hạn/scheduler OS.

**Lưu ý cập nhật:** chuẩn OAuth, phương thức sender constraint, Keychain attributes, Android Keystore capability và thư viện authentication có thể thay đổi theo SDK/provider. Khi triển khai, kiểm tra tài liệu phiên bản thực tế, chính sách backend, minSdk/deployment target và cách mỗi OS xử lý khóa, backup, biometric và background execution.

## 27. Kết luận

**Bảo vệ access token và refresh token là kết hợp lưu trữ an toàn với quản lý danh tính và vòng đời phiên.** Trên iOS, dùng Keychain Services với service/account/accessibility chính xác; trên Android, Android Keystore bảo vệ **khóa mật mã**, còn token được mã hóa bằng authenticated encryption và lưu ciphertext trong vùng dữ liệu của app. Secret không được đặt trong preference plaintext, URL, state UI, log, clipboard hoặc Worker metadata. Nhưng encryption-at-rest chỉ giải quyết một phần: ứng dụng còn phải dùng OAuth native flow đúng, giới hạn lifetime và scope, kiểm soát HTTP destination, **single-flight refresh**, rotation, cancellation, reauthentication và revocation. Khi mạng mất, thiết bị khóa hoặc tài khoản đổi, bản nháp ngoại tuyến cần được bảo vệ theo owner mà không sử dụng sai token hay đánh mất dữ liệu đã lưu. Một hệ thống có test trên thiết bị thật, backup/restore, 401 burst, logout race và secret-redaction sẽ giúp FieldNotes bảo vệ phiên đáng tin cậy hơn trước các gián đoạn thực tế của Android và iOS.
