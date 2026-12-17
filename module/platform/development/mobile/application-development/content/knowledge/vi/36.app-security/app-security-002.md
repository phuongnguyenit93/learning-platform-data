# Bảo vệ thông tin xác thực bằng Android Keystore hoặc Keychain

## Mục tiêu học tập

Trong học phần **MOBILE_APPLICATION_DEVELOPMENT** — thiết kế, kiểm thử và phát hành ứng dụng Android/iOS bằng SDK native, quản lý vòng đời, quyền truy cập, dữ liệu ngoại tuyến và tác vụ nền — bảo vệ thông tin xác thực là một yêu cầu xuyên suốt: đăng nhập, khôi phục phiên, gọi API, đồng bộ ngoại tuyến, đăng xuất và xử lý mất thiết bị. Bài này tập trung vào hai cơ chế nền tảng: **Android Keystore** và **Apple Keychain**.

Sau khi học, bạn có thể:

1. Lập **threat model** cho access token, refresh token, mật khẩu, khóa mã hóa và khóa ký thiết bị.
2. Phân biệt **Android Keystore, Android KeyChain API, SharedPreferences/DataStore, iOS Keychain và Secure Enclave**.
3. Giải thích vì sao **Keystore thường giữ *khóa*, không trực tiếp giữ chuỗi refresh token**, còn Keychain có thể lưu mục generic password.
4. Chọn chính sách lưu phù hợp: **chỉ RAM**, **Keychain WhenUnlocked/AfterFirstUnlock**, hoặc **Android Keystore AES-GCM + ciphertext trong private storage**.
5. Sử dụng **KeyGenParameterSpec**, AES-GCM với nonce/IV duy nhất và AAD để bảo vệ token trong Android app data.
6. Thao tác **SecItemAdd, SecItemCopyMatching, SecItemUpdate, SecItemDelete** với `kSecClassGenericPassword` trên iOS.
7. Giải thích tradeoff giữa **biometric gating**, vòng đời phiên, đồng bộ nền và khả năng khôi phục sau lỗi.
8. Thiết kế **token rotation**, logout, revoke, account switch, backup/restore và xử lý key invalidation.
9. Kiểm các tình huống **lỗi giải mã, device reboot, khóa màn hình, reinstall, multi-account, crash, race giữa refresh/logout**.
10. Xây ma trận test an toàn và báo cáo giới hạn: công cụ lưu trữ bảo vệ khóa nhưng **không thay server-side authorization, kiểm soát vòng đời token, TLS và an toàn mã ứng dụng**.

**Phạm vi:** Nội dung tập trung bảo vệ thông tin xác thực trong ứng dụng di động. Không có `SPECIAL_NOTE` bổ sung. Các tên account, token, endpoint và dữ liệu sau đây đều **giả định**; chúng không phải credentials dùng được trong hệ thống thật.

## 1. Tình huống xuyên suốt: Field Inspection

Ứng dụng giả định **Field Inspection** phục vụ kỹ thuật viên kiểm tra thiết bị tại hiện trường, hoạt động trên Android và iOS, có thể lưu phiếu ngoại tuyến rồi đồng bộ khi có mạng.

| Thành phần | Fixture đào tạo | Mục đích |
| --- | --- | --- |
| User A | `U7`, account test | Chứng minh phân vùng phiên |
| User B | `U8`, account test | Kiểm đăng xuất/chuyển tài khoản |
| Phiếu | `INSP-0204`, revision local `7` | Dữ liệu công việc cần bảo vệ |
| API | `https://api.example.invalid` | Tên miền **không hoạt động** minh họa |
| Access token | `ACCESS_EXAMPLE_NOT_REAL` | Credential ngắn hạn |
| Refresh token | `REFRESH_EXAMPLE_NOT_REAL` | Credential sống lâu hơn |
| Local state | 200 bản ghi chờ đồng bộ | Kiểm nhu cầu background |
| Android | API 23+ cho mẫu AES-GCM Keystore | Phiên bản tối thiểu của ví dụ |
| iOS | App có quyền Keychain riêng | Ví dụ native Swift |

Giả sử backend dùng **access token sống ngắn và refresh token quay vòng (rotation)**; lựa chọn thời hạn cụ thể thuộc hợp đồng sản phẩm/server, không được quyết định chỉ bằng một thư viện Android/iOS.

### 1.1. Nhu cầu bảo vệ thực

- Người dùng **U7** đóng app và mở lại: nếu sản phẩm hỗ trợ phiên bền, có thể phục hồi bằng refresh token còn hợp lệ.
- User U7 tắt mạng: ứng dụng vẫn xem/ghi phiếu local theo chính sách, **không gửi credential vào log hoặc DB phiếu**.
- Hệ điều hành kill tiến trình: token bền có thể được đọc lại khi điều kiện bảo vệ cho phép.
- U7 đăng xuất, U8 đăng nhập: **không dùng refresh token U7** để gọi API hoặc đồng bộ dữ liệu U8.
- Người dùng đổi máy/khôi phục backup: kết quả có thể phải **đăng nhập lại**, đặc biệt khi credential bị ràng buộc thiết bị.
- Access token bị thu hồi hoặc refresh token không còn hợp lệ: ứng dụng xóa trạng thái phiên tương ứng và hiển thị đăng nhập, không retry vô hạn.

### 1.2. Nguyên tắc phân tách ba nơi

~~~mermaid
flowchart TD
    A["Đăng nhập HTTPS"] --> B["Access token ngắn hạn"]
    A --> C["Refresh token nhạy cảm"]
    B --> D["RAM: dùng trong phiên khi có thể"]
    C --> E{"Nền tảng?"}
    E -->|Android| F["AES-GCM bằng khóa Android Keystore"]
    F --> G["Ciphertext trong private app storage"]
    E -->|iOS| H["Keychain generic-password item"]
    D --> I["API client"]
    G --> J["Session manager / refresh coordinator"]
    H --> J
    J --> I
    I --> K["Server xác thực và phân quyền"]
~~~

Sơ đồ là một **mẫu kiến trúc**, không phải yêu cầu mọi ứng dụng phải lưu refresh token. Một app có phiên rất ngắn hoặc yêu cầu đăng nhập lại mỗi lần có thể không lưu token bền; quyền chọn phụ thuộc threat model và trải nghiệm.

### 1.3. Bất biến bảo mật cần nghiệm thu

~~~text
S1: Credentials không xuất hiện trong app logs, crash reports,
    analytics, clipboard hay screenshot không cần thiết.
S2: Secret bền không được lưu plaintext trong SharedPreferences,
    DataStore, UserDefaults hoặc SQLite thông thường.
S3: U8 không thể đọc hoặc dùng credential của U7.
S4: Tampered ciphertext -> authentication/decryption failure,
    không biến thành một token khác được chấp nhận.
S5: Logout xóa credential local được quản lý và yêu cầu server revoke
    theo policy, dừng jobs có thể dùng phiên cũ.
S6: Device restore / key invalidation -> recover bằng login mới,
    không crash loop, không coi file restore là secret hợp lệ.
S7: Background sync chỉ dùng phiên khi keychain/keystore policy
    và OS execution constraints cho phép.
S8: Server vẫn kiểm audience, expiry, session, scope và tenant
    cho mọi request; client-side storage không thay authorization.
~~~

## 2. Threat model: đang chống lại điều gì?

### 2.1. Tài sản cần bảo vệ

| Tài sản | Rủi ro nếu lộ | Chính sách gợi ý |
| --- | --- | --- |
| Access token | Gọi API trong thời gian còn hiệu lực | Short-lived, RAM khi khả thi |
| Refresh token | Duy trì hoặc chiếm phiên lâu hơn | Secure storage, rotation, revocation |
| Username | Dữ liệu định danh | Hạn chế log/analytics, không đồng nghĩa secret |
| Mật khẩu gốc | Có thể dùng trên nhiều hệ thống | Tránh lưu; nếu cần thì Keychain/secure policy rõ |
| Private signing key | Ký/chứng minh sở hữu thiết bị | Keystore/Secure Enclave nếu use case hỗ trợ |
| API key nhúng trong app | Có thể bị trích xuất từ binary | Không coi là secret phía client |
| Local draft | Dữ liệu riêng tư/công việc | App-private storage/encryption theo mức nhạy cảm |

### 2.2. Kẻ tấn công và điều kiện

- **Đọc file app data từ bản backup:** plaintext token trong preferences/file có thể bị lộ.
- **Thiết bị bị mất khi khóa:** khả năng đọc phụ thuộc mức khóa, phần cứng và chính sách.
- **Ứng dụng độc hại khác:** sandbox của OS giúp cô lập app; không miễn nhiễm trước cấu hình chia sẻ sai.
- **Root/jailbreak hoặc thiết bị đã bị chiếm quyền:** bảo vệ giảm đáng kể, không hứa an toàn tuyệt đối.
- **Code execution trong process app:** attacker có thể lợi dụng app để dùng khóa/đọc plaintext sau giải mã, dù khóa không thể export.
- **Log/analytics/network proxy không an toàn:** token có thể lộ ngoài secure storage.
- **Session hijacking qua backend:** Keystore/Keychain không ngăn server chấp nhận token đã đánh cắp ở nơi khác.

### 2.3. Không có cơ chế nào “bảo vệ mọi trường hợp”

**Android Keystore** giảm khả năng trích xuất raw key material; **Keychain** cung cấp encrypted storage và access controls cho items. Nhưng app có quyền sử dụng credentials khi điều kiện cho phép, nên attacker đã kiểm soát chính process có thể **kích hoạt thao tác hợp lệ** hoặc thấy secret trong RAM. Cần kết hợp app hardening, TLS, server policy, token scopes và incident response.

### 2.4. Chọn rủi ro và mức kiểm soát

| Điều kiện | Thay đổi lựa chọn |
| --- | --- |
| Không cần phiên bền | Chỉ giữ access token trong RAM, yêu cầu login lại |
| Cần “nhớ đăng nhập” | Lưu refresh token trong secure storage |
| Background sync cần đọc token | Tránh user-presence prompt mỗi lần background |
| Hành động tài chính/nhạy cảm | User verification gần thời điểm hành động, xác nhận phía server |
| Thiết bị chia sẻ | Tenant/account partition, explicit logout và server revocation |
| Cần chuyển sang máy mới | Cân nhắc backup/sync **có chủ đích**, không mặc định device-only |
| Không thể khôi phục khóa | Luồng re-authentication, bảo vệ dữ liệu local chưa đồng bộ |

### 2.5. Bí mật trong binary không thực sự bí mật

Không hardcode refresh token, client secret của OAuth confidential client, API signing key dài hạn hoặc “password AES” trong source/`BuildConfig`/`Info.plist`. Kẻ có binary có thể phân tích; obfuscation và string encryption không tạo ranh giới bảo mật như server.

### 2.6. Phân biệt authentication với authorization

Authentication trả lời **“đây là phiên của ai?”**; authorization trả lời **“phiên này có quyền xem/sửa tài nguyên nào?”**. Keychain lưu token U7 tốt nhưng backend trả nội dung U8 vì thiếu kiểm tenant sẽ là **lỗi phân quyền nghiêm trọng** không được secure storage tự sửa.

## 3. Khác nhau giữa Android Keystore, Android KeyChain và iOS Keychain

### 3.1. Các tên gần nhau, nhiệm vụ khác nhau

| Cơ chế | Chủ yếu lưu gì? | App dùng thế nào? |
| --- | --- | --- |
| **Android Keystore system / AndroidKeyStore provider** | Key mật mã private/symmetric với giới hạn sử dụng | Tạo/lấy handle khóa, encrypt/decrypt/sign |
| **Android KeyChain API** | Chứng chỉ/danh tính và khóa được người dùng/quản trị chia sẻ qua hệ thống | Chọn client certificate/private key cho TLS/client auth |
| **Android SharedPreferences/DataStore** | Cấu hình và dữ liệu app | Có thể lưu **ciphertext**, không nên lưu token plaintext |
| **iOS Keychain Services** | Passwords, keys, certificates, identities; generic secret items | `SecItemAdd/CopyMatching/Update/Delete` |
| **iOS Secure Enclave** | Bảo vệ một số loại khóa mật mã khi phần cứng/API hỗ trợ | CryptoKey/key references và access policy, không phải “text vault” chung |
| **iOS UserDefaults** | Settings thường | Không dùng làm nơi lưu plaintext refresh token |

Tên “KeyChain” trên Android **không phải bản sao 1:1 của Apple Keychain**. Cho trường hợp lưu OAuth refresh token thông thường, Android thường dùng **Keystore-backed encryption + storage trong app**, còn iOS dùng **Keychain generic password item**.

### 3.2. Android Keystore không tự mã hóa cả Preferences

Keystore quản lý **khóa**. Bạn vẫn phải thiết kế:

1. AES key alias và giới hạn mục đích sử dụng.
2. Cách tạo IV/nonce duy nhất mỗi lần mã hóa.
3. Dạng serialization gồm version, IV, ciphertext và authentication tag.
4. Nơi lưu ciphertext (private app data) cùng backup rules.
5. Luồng xử lý lỗi key bị mất/không hợp lệ và ciphertext bị sửa.
6. Xóa/rotate/re-authentication và multi-account boundaries.

Không lưu `SecretKey.encoded` ra file; với Keystore key material thường không export được. **“Không export key” không có nghĩa token không xuất hiện ở RAM** khi mã hóa/giải mã.

### 3.3. iOS Keychain cung cấp sẵn item storage

Một refresh token là `Data` trong `kSecClassGenericPassword` với `service`, `account`, `accessibility` và optional `access group/synchronizable`. Để cập nhật/xóa, dùng đúng query định danh item; không gọi “Keychain đã mã hóa” rồi bỏ qua policy when locked/background.

### 3.4. Hardware-backed và Secure Enclave

- **Android:** khóa Keystore có thể backed by TEE hoặc StrongBox theo thiết bị/thuật toán/cấu hình; không đảm bảo mọi key trên mọi device đều StrongBox. Kiểm khả năng/hardware backing nếu threat model cần và có fallback.
- **iOS:** Secure Enclave phù hợp bảo vệ các **private keys** được hỗ trợ; Keychain generic-password token **không đồng nghĩa token bytes nằm trong Secure Enclave**. Keychain có data protection/access policies riêng.
- Cả hai đều yêu cầu cân nhắc **thiết bị bị compromise, khóa bị invalidated, việc backup và user experience**.

### 3.5. So sánh quyền sử dụng khi thiết bị khóa

Android có thể tạo khóa yêu cầu user authentication cho mỗi lần hoặc trong một khoảng thời gian; iOS Keychain item có `WhenUnlocked` hoặc `AfterFirstUnlock`, và access control yêu cầu user presence. **Chúng không có một bảng ánh xạ 1:1**. Thiết kế theo tác vụ: foreground re-auth khác background sync.

## 4. Lựa chọn token và vòng đời phiên đúng

### 4.1. Chỉ lưu thứ thật sự cần

Với OAuth/OIDC khi backend cấp access và refresh token:

- **Access token:** ưu tiên short-lived, lưu RAM nếu phù hợp; nếu phục hồi session cần bền, có thể lấy access mới qua refresh token.
- **Refresh token:** nếu “remember me” cần sống qua process death, bảo vệ bằng secure storage.
- **ID token:** dùng cho authentication claims theo protocol; không lấy thay access token để gọi mọi API.
- **Mật khẩu gốc:** tránh lưu dài hạn nếu flow token-based cho phép.

Không dựa vào tên “token” để mặc định đó là secret dài hạn: phải hiểu **audience, scope, expiry, revocation và replay risk** theo backend.

### 4.2. Session state machine

~~~mermaid
stateDiagram-v2
    [*] --> SignedOut
    SignedOut --> SigningIn: User login
    SigningIn --> Active: Tokens accepted / refresh token protected
    SigningIn --> SignedOut: Cancel/error
    Active --> Refreshing: Access expired
    Refreshing --> Active: Rotate and persist new refresh token
    Refreshing --> ReauthRequired: Invalid grant / credential unavailable
    Active --> SigningOut: Logout/account switch
    SigningOut --> SignedOut: Local delete + server revocation attempted
    ReauthRequired --> SigningIn: Login again
~~~

### 4.3. Refresh token rotation phải có thứ tự

Một refresh response có thể trả refresh token **mới**, làm token cũ không còn dùng được. Trình tự:

1. Đọc token cũ trong secure storage bằng SessionManager.
2. Gửi refresh qua HTTPS tới backend theo contract.
3. Xác minh response/session/account generation đúng.
4. Lưu token mới **bền vững** trước khi phát state dùng token mới cho các jobs cần persistence, hoặc áp recovery policy server cho khoảng lỗi crash.
5. Xóa token cũ và tránh callback cũ ghi đè token mới.
6. Nếu backend rotation dùng family/reuse detection, xử lý invalid grant theo policy và yêu cầu re-login khi cần.

**Không có giao dịch nguyên tử xuyên server và secure storage**; cần server recovery semantics nếu process crash ngay sau server rotate nhưng trước local persistence. Không hứa exactly-once bằng một local lock.

### 4.4. Token không đồng nghĩa người dùng hiện diện

Một token có thể đủ để app gọi API nền mà không cần Face ID mỗi lần. Với thao tác nhạy cảm, có thể cần **step-up authentication** hoặc xác thực giao dịch theo backend, không chỉ đọc token trong Keychain rồi suy user vừa xác nhận.

### 4.5. Token refresh và lưu trữ là hai mối quan tâm khác nhau

Secure storage trả lời **bí mật được bảo vệ khi nằm trên đĩa thế nào**; SessionManager trả lời **khi nào đọc, refresh, hủy hoặc thay token**. Nếu UI, WorkManager, background task và networking interceptor cùng tùy ý đọc/ghi credentials, dễ xảy ra refresh trùng và kết quả cũ ghi đè.

### 4.6. Bất biến phiên của hai tài khoản

~~~text
t0: U7 đã đăng nhập, refresh token U7 nằm ở vùng U7.
t1: Request /inspections/INSP-0204 của U7 đang chạy.
t2: U7 logout và U8 login.
t3: Response hoặc refresh U7 trả về muộn.

Required:
  - Không ghi token U7 trở lại slot phiên hiện hành.
  - Không hiển thị dữ liệu U7 cho U8.
  - Backend vẫn kiểm tenant/account trên mọi request.
  - Worker chạy với sessionGeneration cũ phải bị hủy/bỏ kết quả.
~~~

**Xóa một Keychain item không tự hủy response đã bay trên mạng.** Cần phối hợp session generation, cancellation và server revocation.

## 5. Android Keystore: tạo khóa AES đúng mục đích

### 5.1. Vì sao chọn AES-GCM?

**AES-GCM** là chế độ mã hóa có xác thực (*authenticated encryption*): khi giải mã, authentication tag giúp phát hiện ciphertext hoặc associated data không hợp lệ. Với refresh token cần bảo mật, không nên dùng **AES/ECB**, IV cố định, mã hóa không xác thực hoặc thuật toán tự chế.

Mẫu dùng:

- `KeyGenParameterSpec` với AES, `PURPOSE_ENCRYPT | PURPOSE_DECRYPT`.
- `BLOCK_MODE_GCM`, `ENCRYPTION_PADDING_NONE` và khóa 256 bit khi hỗ trợ.
- `Cipher("AES/GCM/NoPadding")`, không hardcode provider trừ nơi dùng Android Keystore.
- IV/nonce mới do cipher sinh cho **mỗi lần encrypt** cùng khóa.
- AAD gắn ciphertext với mục đích/định danh account.

Android Keystore AES-GCM xuất hiện từ **API 23** trong mẫu này. Ứng dụng hỗ trợ phiên bản cũ hơn phải có thiết kế khác được thẩm định riêng; không tự dùng fallback plaintext.

### 5.2. Sinh khóa không xuất raw key material

~~~kotlin
import android.security.keystore.KeyGenParameterSpec
import android.security.keystore.KeyProperties
import java.security.KeyStore
import javax.crypto.KeyGenerator
import javax.crypto.SecretKey

private const val KEY_ALIAS = "inspection.refresh.aes.v1"

fun loadOrGenerateAesKey(): SecretKey {
    val keyStore = KeyStore.getInstance("AndroidKeyStore").apply {
        load(null)
    }
    val existing = keyStore.getKey(KEY_ALIAS, null) as? SecretKey
    if (existing != null) return existing

    val generator = KeyGenerator.getInstance(
        KeyProperties.KEY_ALGORITHM_AES,
        "AndroidKeyStore"
    )
    val spec = KeyGenParameterSpec.Builder(
        KEY_ALIAS,
        KeyProperties.PURPOSE_ENCRYPT or KeyProperties.PURPOSE_DECRYPT
    )
        .setKeySize(256)
        .setBlockModes(KeyProperties.BLOCK_MODE_GCM)
        .setEncryptionPaddings(KeyProperties.ENCRYPTION_PADDING_NONE)
        .setRandomizedEncryptionRequired(true)
        .setUserAuthenticationRequired(false)
        .build()

    generator.init(spec)
    return generator.generateKey()
}
~~~

**Vì sao `setUserAuthenticationRequired(false)`?** Mẫu này dành cho refresh token có thể cần được dùng bởi tác vụ nền sau khi thiết bị đã khởi động và app được OS phép hoạt động; không yêu cầu hộp thoại biometric mỗi lần refresh. Đây là **quyết định theo use case**, không có nghĩa mọi secret đều nên bỏ xác thực người dùng.

### 5.3. Không tự tuyên bố “hardware-backed” trên mọi thiết bị

Một key thuộc provider `AndroidKeyStore` có thể dùng phần cứng bảo mật khi thiết bị hỗ trợ; mức backing thay đổi theo model/OS/algorithm. Nếu chính sách bắt buộc hardware-backed, kiểm metadata/security level bằng APIs phù hợp theo version, thử StrongBox khi có thể và thiết kế **fail closed hoặc fallback được policy chấp thuận**. Không dùng `isInsideSecureHardware`/StrongBox như điều kiện mặc định mà không kiểm khả năng thiết bị.

### 5.4. Khóa chỉ cho phép thao tác đã khai báo

`PURPOSE_ENCRYPT | PURPOSE_DECRYPT` không cấp quyền ký; AES-GCM không cung cấp asymmetric identity. Nếu cần device-bound signing/DPoP/mTLS, thiết kế khóa bất đối xứng, enrollment và attestation theo protocol khác. **Không tái sử dụng một AES key cho mọi mục đích** chỉ để đơn giản hóa lưu trữ.

### 5.5. Khi đọc phải phân biệt key missing và key generation

**Đừng tự sinh khóa mới khi đang giải mã một ciphertext cũ.** Nếu backup khôi phục ciphertext nhưng Android Keystore key không tồn tại trên thiết bị mới, việc sinh key khác sẽ khiến authentication tag fail. Đây là tình huống **credential unrecoverable → re-login**, không phải lỗi có thể “sửa” bằng cách tắt xác thực.

~~~kotlin
fun existingAesKeyOrNull(): SecretKey? {
    val ks = KeyStore.getInstance("AndroidKeyStore").apply { load(null) }
    return ks.getKey(KEY_ALIAS, null) as? SecretKey
}
~~~

Chỉ dùng `loadOrGenerateAesKey` khi **lưu secret mới đã được xác thực hợp lệ**. Khi mở bản ghi cũ, dùng `existingAesKeyOrNull` và xử lý missing key ở SessionManager.

### 5.6. Chú ý tính đồng thời

Hai coroutine có thể đồng thời thấy alias chưa tồn tại và cùng generate, gây lỗi hoặc tranh chấp. Bọc key creation trong lớp quản lý có lock/coroutine mutex theo process và quy trình xử lý key đã tồn tại. **Lock trong một process không tự bảo đảm đồng bộ giữa nhiều Android processes**; app nên có một process sở hữu credential store hoặc cơ chế IPC rõ.

## 6. Android: mã hóa token với IV và AAD

### 6.1. Cấu trúc “envelope” version 1

~~~text
base64(
  byte[0] = version = 1
  byte[1] = IV length
  byte[2..] = IV | GCM ciphertext-and-tag
)

AAD (not stored in ciphertext):
  "inspection.refresh|v1|account=" + opaqueAccountRef
~~~

**AAD không được giữ bí mật** nhưng phải được truyền **giống hệt** khi decrypt; nó giúp chặn hoán đổi ciphertext U7 sang slot U8 trong phạm vi cùng key. Account reference cần là opaque ID ổn định, không phải email được ghi vào log. Nếu đổi format/AAD, thêm version và migration/re-auth plan.

### 6.2. Hàm mã hóa

~~~kotlin
import android.util.Base64
import java.nio.ByteBuffer
import javax.crypto.Cipher
import javax.crypto.SecretKey

private const val ENVELOPE_VERSION = 1
private const val GCM_TRANSFORMATION = "AES/GCM/NoPadding"

fun aadFor(accountRef: String): ByteArray =
    "inspection.refresh|v1|account=$accountRef"
        .toByteArray(Charsets.UTF_8)

fun encryptRefreshToken(
    key: SecretKey,
    accountRef: String,
    refreshToken: String
): String {
    require(accountRef.isNotBlank())
    val cipher = Cipher.getInstance(GCM_TRANSFORMATION)
    cipher.init(Cipher.ENCRYPT_MODE, key)
    val iv = cipher.iv // Provider tạo IV mới cho operation.
    require(iv.size == 12) { "Unexpected GCM IV length" }

    cipher.updateAAD(aadFor(accountRef))
    val sealed = cipher.doFinal(refreshToken.toByteArray(Charsets.UTF_8))
    val bytes = ByteBuffer.allocate(2 + iv.size + sealed.size)
        .put(ENVELOPE_VERSION.toByte())
        .put(iv.size.toByte())
        .put(iv)
        .put(sealed)
        .array()

    return Base64.encodeToString(bytes, Base64.NO_WRAP)
}
~~~

Trong AES-GCM, `sealed` bao gồm ciphertext và authentication tag theo provider JCA. **IV phải khác nhau cho mỗi encryption với cùng key**; dùng IV sinh ra từ cipher thay vì IV cố định hoặc nonce tăng trong biến RAM sẽ bị reset sau process death.

### 6.3. Hàm giải mã có kiểm định envelope

~~~kotlin
import android.util.Base64
import java.nio.ByteBuffer
import javax.crypto.Cipher
import javax.crypto.SecretKey
import javax.crypto.spec.GCMParameterSpec

fun decryptRefreshToken(
    key: SecretKey,
    accountRef: String,
    encodedEnvelope: String
): String {
    require(accountRef.isNotBlank())
    val bytes = Base64.decode(encodedEnvelope, Base64.NO_WRAP)
    require(bytes.size >= 2 + 12 + 16) { "Invalid envelope" }

    val input = ByteBuffer.wrap(bytes)
    val version = input.get().toInt() and 0xff
    require(version == ENVELOPE_VERSION) { "Unsupported version" }
    val ivLength = input.get().toInt() and 0xff
    require(ivLength == 12) { "Invalid IV length" }
    require(input.remaining() >= ivLength + 16) {
        "Missing GCM authentication tag"
    }

    val iv = ByteArray(ivLength).also { input.get(it) }
    val sealed = ByteArray(input.remaining()).also { input.get(it) }
    val cipher = Cipher.getInstance(GCM_TRANSFORMATION)
    cipher.init(Cipher.DECRYPT_MODE, key, GCMParameterSpec(128, iv))
    cipher.updateAAD(aadFor(accountRef))
    val plaintext = cipher.doFinal(sealed)
    return String(plaintext, Charsets.UTF_8)
}
~~~

Mẫu dùng IV 12 byte, là cấu hình GCM phổ biến; nếu provider trả kích thước khác, **encrypt và decrypt phải cùng contract** thay vì âm thầm chấp nhận một IV không được kiểm nghiệm. Mã ví dụ dành cho thiết bị/API 23+ và chỉ giải mã ciphertext do ứng dụng tạo; production code nên giới hạn độ dài envelope, kiểm lỗi Base64 và có parser/exception mapping đã được test.

### 6.4. Ciphertext bị sửa không được “cứ trả token rỗng”

`AEADBadTagException` hoặc authentication failure báo dữ liệu/khóa/AAD không khớp. **Không trả lại chuỗi rỗng rồi thử login với credential khác** hoặc tiếp tục như authenticated. Ghi reason code đã redacted, xóa phiên không thể dùng theo policy, yêu cầu đăng nhập lại, đồng thời **không xóa phiếu offline chưa đồng bộ**.

### 6.5. Input lớn không thuộc use case token

Refresh token thường có kích thước vừa phải. Hãy giới hạn dung lượng accepted input/envelope theo hợp đồng để tránh xử lý payload vô hạn trong secure storage; không dùng mẫu này làm API mã hóa file gigabyte. Với file lớn, dùng streaming AEAD design đã được kiểm nghiệm và tách metadata.

### 6.6. AAD không thay server authorization

Việc decrypt U7 bằng accountRef U8 bị lỗi tag là lớp phòng vệ local. Nhưng nếu server nhận token U7 và API `/users/U8/inspections` không kiểm owner, đó vẫn là lỗ hổng server. Bắt buộc server kiểm access token, scope, audience và resource ownership.

## 7. Android: lưu ciphertext trong private storage và sao lưu

### 7.1. Từ hàm crypto tới một credential store

Sau khi encrypt, có thể lưu **envelope Base64** bằng `SharedPreferences` với `MODE_PRIVATE` hoặc DataStore/files trong app-private storage. Tệp này là **ciphertext**, không phải nơi cất khóa. Quyền private storage giúp giảm bề mặt truy cập, còn AES-GCM bảo vệ nội dung khi dữ liệu file bị trích xuất mà không kèm khóa hợp lệ.

~~~kotlin
import android.content.Context
import java.io.IOException

class AndroidRefreshTokenStore(context: Context) {
    private val prefs = context.getSharedPreferences(
        "inspection_sealed_credentials_v1",
        Context.MODE_PRIVATE
    )

    private fun slot(accountRef: String): String {
        require(accountRef.matches(Regex("[A-Za-z0-9_-]{1,80}")))
        return "refresh_$accountRef"
    }

    fun save(accountRef: String, token: String) {
        val key = loadOrGenerateAesKey()
        val encrypted = encryptRefreshToken(key, accountRef, token)
        if (!prefs.edit().putString(slot(accountRef), encrypted).commit()) {
            throw IOException("Credential persistence failed")
        }
    }

    fun read(accountRef: String): String? {
        val encoded = prefs.getString(slot(accountRef), null)
            ?: return null
        val key = existingAesKeyOrNull()
            ?: throw IllegalStateException("Credential key unavailable")
        return decryptRefreshToken(key, accountRef, encoded)
    }

    fun delete(accountRef: String) {
        if (!prefs.edit().remove(slot(accountRef)).commit()) {
            throw IOException("Credential deletion failed")
        }
    }
}
~~~

Các hàm crypto ở `5–6` được dùng lại. Ví dụ **đồng bộ để dễ đọc**, cần chạy khỏi main thread (trong repository/dispatcher thích hợp), dùng một SessionManager quản lý lock/rotation và chuyển exceptions thành error types không lộ bí mật. `commit()` cho biết kết quả ghi của preferences trong tiến trình, **không bảo đảm giao dịch nguyên tử với server** hay các dữ liệu Room khác.

### 7.2. Account slot không được dùng email trần

`accountRef` trong ví dụ phải là **opaque stable identifier** được kiểm soát, không chứa email, số điện thoại, tenant name hoặc token. Trong app thực, còn cần ràng buộc environment `prod/staging`, issuer và token purpose để tránh một bản thử nghiệm dùng nhầm refresh token production.

### 7.3. Đừng đặt token plaintext cạnh ciphertext

Sai:

~~~kotlin
prefs.edit()
    .putString("refresh_token", refreshToken) // Plaintext.
    .putString("encrypted_backup", encrypted)
    .apply()
~~~

Việc có một bản mã hóa không giảm rủi ro nếu bạn vẫn lưu bản plaintext trong `SharedPreferences`/DataStore/Room, log debug hoặc crash attachments. Cần kiểm cả những paths cũ sau migration.

### 7.4. Vì sao Android Auto Backup là điểm nguy hiểm?

App data có thể được **Auto Backup** hoặc device-to-device transfer sao chép theo OS/target SDK và quy tắc cấu hình. Keystore key được ràng buộc với môi trường thiết bị/app nên **không thể giả ciphertext đã backup sẽ giải mã được trên thiết bị mới**. Khi restore chỉ có ciphertext mà không có key, app phải phát hiện và login lại; tốt hơn nên **loại tệp chứa encrypted credential khỏi backup** nếu policy không cần phục hồi secret.

### 7.5. Android 12+ data extraction rules

Ví dụ khai báo trong manifest của app:

~~~xml
<application
    android:dataExtractionRules="@xml/data_extraction_rules"
    android:fullBackupContent="@xml/backup_rules">
    <!-- other app attributes -->
</application>
~~~

Ví dụ rules cho Android 12+ khi target phù hợp:

~~~xml
<?xml version="1.0" encoding="utf-8"?>
<data-extraction-rules>
    <cloud-backup>
        <exclude
            domain="sharedpref"
            path="inspection_sealed_credentials_v1.xml" />
    </cloud-backup>
    <device-transfer>
        <exclude
            domain="sharedpref"
            path="inspection_sealed_credentials_v1.xml" />
    </device-transfer>
</data-extraction-rules>
~~~

Ví dụ Android 11 trở xuống:

~~~xml
<?xml version="1.0" encoding="utf-8"?>
<full-backup-content>
    <exclude
        domain="sharedpref"
        path="inspection_sealed_credentials_v1.xml" />
</full-backup-content>
~~~

Đây là **đoạn minh họa cho file rules nằm trong dự án Android**, không phải yêu cầu Worker tạo thêm file. Tên tệp `sharedpref` thực tế, phiên bản Android, target SDK, cloud/device-transfer modes và policy doanh nghiệp cần được kiểm trên build thật. Nếu có lưu ciphertext ở file/DB khác, phải đưa vào rules phù hợp; test backup/restore là bằng chứng cuối, không chỉ đọc XML.

### 7.6. “allowBackup=false” không thay kiểm thử

Một số đường chuyển dữ liệu và chính sách OEM/OS có behavior riêng, nhất là device-to-device transfer. Không dựa vào duy nhất `android:allowBackup="false"` mà bỏ qua việc kiểm data extraction rules, bản Android target và flows restore. Đọc tài liệu Android backup theo OS đang hỗ trợ và chạy test thiết bị.

### 7.7. Nếu cần chuyển phiên sang máy mới

Thông thường an toàn hơn là **re-authentication trên thiết bị mới** và phát tokens mới. Nếu sản phẩm có tính năng khôi phục phiên xuyên thiết bị, phải thiết kế protocol server-side và rủi ro riêng; **không gửi Android Keystore key hoặc bản plaintext refresh token qua backup tùy tiện**.

### 7.8. Dữ liệu offline khác token

Khi backup không chứa credential, có thể vẫn có nhu cầu backup **phiếu chưa đồng bộ** với chính sách bảo mật khác. Không xóa offline drafts chỉ vì key refresh không thể giải mã; nhưng cũng không được cho phép đồng bộ bản ghi U7 dưới phiên U8. Phân tách lifecycle dữ liệu nghiệp vụ với lifecycle authentication.

### 7.9. Kiểm ciphertext bị sửa

Thí nghiệm trên fixture test: thay một byte trong Base64 envelope, chạy `read` và xác nhận không có token nào được trả ra; app chuyển sang trạng thái “Không thể khôi phục phiên, vui lòng đăng nhập lại”, không crash loop, không xóa DB phiếu không liên quan. **Chỉ thực hiện trên dữ liệu synthetic do test sở hữu.**

## 8. Android: xác thực người dùng và khóa bị mất hiệu lực

### 8.1. Key không bắt buộc user authentication

Khóa ở `5` có `setUserAuthenticationRequired(false)`, hợp với use case **background refresh** theo chính sách và khi OS cho task hoạt động. Điều này cho phép mã app có quyền sử dụng key khi process đủ điều kiện. **Không có nghĩa token an toàn trước mọi code execution bên trong process.**

### 8.2. Key yêu cầu unlock/biometric

Với dữ liệu cực nhạy cảm chỉ truy cập khi user hiện diện, có thể tạo key:

~~~kotlin
import android.security.keystore.KeyGenParameterSpec
import android.security.keystore.KeyProperties
import android.os.Build

val builder = KeyGenParameterSpec.Builder(
    "inspection.sensitive.v1",
    KeyProperties.PURPOSE_ENCRYPT or KeyProperties.PURPOSE_DECRYPT
)
    .setBlockModes(KeyProperties.BLOCK_MODE_GCM)
    .setEncryptionPaddings(KeyProperties.ENCRYPTION_PADDING_NONE)
    .setKeySize(256)
    .setUserAuthenticationRequired(true)

if (Build.VERSION.SDK_INT >= 30) {
    builder.setUserAuthenticationParameters(
        0,
        KeyProperties.AUTH_BIOMETRIC_STRONG
    )
} else {
    // Với Android 23-29: cần chọn API auth validity phù hợp,
    // kiểm capability và BiometricPrompt trên phiên bản hỗ trợ.
}
val spec = builder.build()
~~~

Đây là phần **cấu hình key spec**, chưa phải flow hoàn chỉnh. Với auth mỗi lần, thường cần `BiometricPrompt.CryptoObject` và xử lý `UserNotAuthenticatedException`, key invalidation, fallback theo API/device. Không gọi `Cipher.doFinal` từ worker background rồi kỳ vọng UI biometric tự hiện.

### 8.3. Hai kiểu auth policy khác nhau

| Policy | Hành vi | Đổi lại |
| --- | --- | --- |
| Auth per operation | User phải xác thực khi dùng key | Khó cho background tasks |
| Auth với timeout hợp lệ | Một lần user auth cho phép dùng key trong khoảng cấu hình | Khoảng cửa sổ mở có rủi ro khác |
| Không auth-bound | App được phép dùng key theo OS sandbox/Keystore rules | Không yêu cầu user presence mỗi lần |

Từ API 30, `setUserAuthenticationParameters(timeout, type)` cho phép chọn `AUTH_BIOMETRIC_STRONG` và/hoặc `AUTH_DEVICE_CREDENTIAL`. Các phiên bản cũ cần APIs thích hợp, kiểm khả năng trước khi cấu hình và test với passcode/vân tay thật.

### 8.4. BiometricPrompt không phải nơi lưu token

`BiometricPrompt` dùng để xác minh user hoặc authorize crypto operation khi được ràng buộc đúng. Mở prompt rồi tự coi `onAuthenticationSucceeded` đủ để giải mã một key **không auth-bound** có thể tạo UX “cần sinh trắc” nhưng không có hạn chế cryptographic tương ứng. Quy định bảo mật phải dựa vào **key authorization**, không chỉ một nút prompt ở giao diện.

### 8.5. Khi sinh trắc hoặc khóa màn hình thay đổi

Auth-bound keys có thể bị vô hiệu khi user tắt secure lock screen, reset phương thức khóa hoặc enrollment sinh trắc thay đổi, tùy policy/API. Hãy chuẩn bị xử lý:

- `UserNotAuthenticatedException`: cần user xác thực.
- `KeyPermanentlyInvalidatedException`: key không còn dùng được.
- `UnrecoverableKeyException` hoặc key missing: credential không thể đọc.
- GCM/tag failure: ciphertext/AAD/key không hợp lệ.

Không gộp mọi loại lỗi thành “Không có Internet”. Cần UI/telemetry reason codes, cho phép **đăng nhập lại**, không buộc xóa dữ liệu offline một cách mù quáng.

### 8.6. StrongBox không có trên mọi máy

Nếu yêu cầu StrongBox-backed key, thử tạo key với `setIsStrongBoxBacked(true)` ở API được hỗ trợ và xử lý `StrongBoxUnavailableException` đúng chính sách; không fallback ngầm xuống key yếu hơn khi chính sách cấm. **Key attestation/hardware security level** là chủ đề riêng, không được suy từ manufacturer/model string.

### 8.7. Biometric thay đổi không đồng nhất Android/iOS

Không lấy iOS `biometryCurrentSet` thay cho chính sách Android `setInvalidatedByBiometricEnrollment` như một ánh xạ hoàn toàn; hai platform có rules khác nhau và phụ thuộc auth types. Viết test riêng cho add/remove biometrics, change lock screen và credential fallback.

### 8.8. Chiến lược hợp lý cho Field Inspection

Đề xuất hai luồng **khác nhau**:

1. **Refresh token dành cho đồng bộ nền:** được bảo vệ bằng AES-GCM Keystore không auth-bound trong mẫu, giữ phiên theo policy và áp server revocation. Luồng này không đòi user xác thực trên mỗi background task.
2. **Phê duyệt thao tác nhạy cảm như xóa hàng loạt:** yêu cầu user verification ở thời điểm hành động, kết hợp server-side step-up/authorization, có thể dùng auth-bound key nếu protocol cần.

Không lưu refresh token hai lần (một bản background và một bản biometric) trừ khi threat model phân tích đầy đủ, vì **bản yếu hơn có thể phá mục đích bản mạnh hơn**.

## 9. iOS Keychain: service, account và accessibility

### 9.1. Generic password item

Để lưu một refresh token, loại item thông dụng là `kSecClassGenericPassword`. Một item được định danh bằng ít nhất **service và account** trong phạm vi access group. Nếu ứng dụng có staging/prod, account U7/U8 và nhiều loại credentials, nên có **service name phân biệt rõ mục đích và môi trường**.

~~~text
Service: com.example.fieldinspection.auth.refresh.production
Account: opaque-U7
Class: kSecClassGenericPassword
ValueData: UTF-8 bytes of refresh token
Accessibility: AfterFirstUnlockThisDeviceOnly (background policy)
Synchronizable: false
~~~

`com.example...` và `opaque-U7` là ví dụ; không phải Team ID/keychain group thực hoặc dữ liệu người dùng.

### 9.2. Accessibility classes và nhu cầu runtime

| Class | Khi có thể truy cập | Backup/thiết bị |
| --- | --- | --- |
| `kSecAttrAccessibleWhenUnlocked` | Chỉ khi thiết bị unlocked | Có khả năng migrate theo cơ chế backup phù hợp |
| `kSecAttrAccessibleWhenUnlockedThisDeviceOnly` | Chỉ khi unlocked | Không migrate sang thiết bị khác |
| `kSecAttrAccessibleAfterFirstUnlock` | Sau unlock đầu tiên kể từ reboot, kể cả khi khóa lại | Có thể migrate trong encrypted backup |
| `kSecAttrAccessibleAfterFirstUnlockThisDeviceOnly` | Sau unlock đầu tiên kể từ reboot | Không migrate sang thiết bị mới |
| `kSecAttrAccessibleWhenPasscodeSetThisDeviceOnly` | Thiết bị có passcode, đang unlocked | Không migrate; bị xóa khi passcode bị gỡ theo policy |

Không mặc định một class là “an toàn nhất cho tất cả”: **AfterFirstUnlock** tiện cho background access nhưng có cửa sổ sử dụng dài hơn **WhenUnlocked**. **ThisDeviceOnly** hỗ trợ giảm khả năng chuyển secret sang máy mới, đổi lại user có thể phải login lại sau restore.

### 9.3. Chọn AfterFirstUnlockThisDeviceOnly cho mẫu nền

Nếu Field Inspection cần đồng bộ nền, `AfterFirstUnlockThisDeviceOnly` có thể cho phép đọc refresh token sau khi người dùng đã unlock ít nhất một lần sau reboot, nếu OS cho background task chạy. **Ngay sau reboot, trước lần unlock đầu, item vẫn không accessible**; phải trì hoãn/retry thay vì kết luận token bị mất.

### 9.4. Không tự bật iCloud Keychain sync

`kSecAttrSynchronizable` điều khiển synchronizable items; `ThisDeviceOnly` **không tương thích với synchronizable**. Dành cho session device-bound, cấu hình `synchronizable=false` rõ trong ví dụ. Nếu sản phẩm chủ ý sync credentials giữa devices, đây là decision khác về account recovery, revocation, user privacy và entitlement.

### 9.5. Access groups yêu cầu entitlement

Keychain item có thể được chia sẻ giữa các app thuộc access group được cấu hình bằng entitlement phù hợp. Không đặt `kSecAttrAccessGroup` ngẫu nhiên hoặc để debug/production cùng group khi không cần; lỗi `errSecMissingEntitlement` phải được xử lý bằng signing/entitlement review, không phải bỏ bảo mật.

### 9.6. Không đưa password vào UserDefaults để làm cache

Nếu Keychain read có chi phí, có thể giữ access token ngắn hạn trong một **SessionManager trong RAM** thay vì copy refresh token sang `UserDefaults` hoặc `@AppStorage`. Điều này không thay Keychain cho persistence; đồng thời phải xóa state RAM khi logout/account switch.

## 10. iOS Keychain: thêm, đọc, cập nhật và xóa refresh token

### 10.1. Interface dự kiến

Một lớp `RefreshCredentialStore` nên có operations tối thiểu:

~~~text
save(accountRef, refreshToken)   -> success / typed failure
read(accountRef)                 -> value / absent / typed failure
delete(accountRef)               -> success / typed failure

No token in debug logs or error descriptions.
No fallback from Keychain failure to plaintext UserDefaults.
~~~

### 10.2. Swift implementation minh họa

~~~swift
import Foundation
import Security

enum CredentialStoreError: Error {
    case invalidAccount
    case invalidEncoding
    case accessControlCreationFailed
    case keychainStatus(OSStatus)
}

final class KeychainRefreshTokenStore {
    private let service =
        "com.example.fieldinspection.auth.refresh.production"

    private func identityQuery(
        accountRef: String
    ) throws -> [String: Any] {
        guard !accountRef.isEmpty else {
            throw CredentialStoreError.invalidAccount
        }
        return [
            kSecClass as String: kSecClassGenericPassword,
            kSecAttrService as String: service,
            kSecAttrAccount as String: accountRef,
            kSecAttrSynchronizable as String: false
        ]
    }

    func save(
        accountRef: String,
        refreshToken: String
    ) throws {
        let data = Data(refreshToken.utf8)
        let identity = try identityQuery(accountRef: accountRef)
        var add = identity
        add[kSecAttrAccessible as String] =
            kSecAttrAccessibleAfterFirstUnlockThisDeviceOnly
        add[kSecValueData as String] = data

        let status = SecItemAdd(add as CFDictionary, nil)
        switch status {
        case errSecSuccess:
            return
        case errSecDuplicateItem:
            let changes: [String: Any] = [
                kSecValueData as String: data
            ]
            let updated = SecItemUpdate(
                identity as CFDictionary,
                changes as CFDictionary
            )
            guard updated == errSecSuccess else {
                throw CredentialStoreError.keychainStatus(updated)
            }
        default:
            throw CredentialStoreError.keychainStatus(status)
        }
    }

    func read(accountRef: String) throws -> String? {
        var query = try identityQuery(accountRef: accountRef)
        query[kSecReturnData as String] = true
        query[kSecMatchLimit as String] = kSecMatchLimitOne
        var found: CFTypeRef?
        let status = SecItemCopyMatching(
            query as CFDictionary, &found
        )
        if status == errSecItemNotFound { return nil }
        guard status == errSecSuccess else {
            throw CredentialStoreError.keychainStatus(status)
        }
        guard let data = found as? Data,
              let token = String(data: data, encoding: .utf8)
        else {
            throw CredentialStoreError.invalidEncoding
        }
        return token
    }

    func delete(accountRef: String) throws {
        let query = try identityQuery(accountRef: accountRef)
        let status = SecItemDelete(query as CFDictionary)
        guard status == errSecSuccess ||
              status == errSecItemNotFound else {
            throw CredentialStoreError.keychainStatus(status)
        }
    }
}
~~~

Đây là **mẫu logic Keychain trong iOS app**; chưa được build/chạy với SDK hiện tại. Trong production, đưa I/O vào owner/actor hoặc queue thích hợp để tránh UI block; cần xử lý concurrency giữa two saves, login/logout, access-group requirements và OSStatus cụ thể. `SecItemUpdate` ở ví dụ chỉ thay `kSecValueData`; nếu muốn **đổi accessibility policy**, phải thiết kế migration có thể kiểm, không giả lớp policy tự đổi khi code mới được deploy.

### 10.3. Vì sao tách query định danh khỏi attributes tạo item?

`SecItemAdd` cần service/account/class cùng **value data và accessibility**; `SecItemCopyMatching` cần `kSecReturnData`; `SecItemUpdate` cần query để tìm item và dictionary giá trị mới. Nếu đưa `kSecValueData` cũ vào search query cập nhật hoặc xóa, có thể không match item muốn sửa. Query nên đủ cụ thể để không update tất cả credentials của app.

### 10.4. Duplicate item không nên dẫn tới tạo thêm slot mới vô hạn

`errSecDuplicateItem` thường có nghĩa item với identity đó đã tồn tại. Mẫu xử lý bằng `SecItemUpdate`. Nhưng trong token rotation có race, **hai refresh jobs** có thể đồng thời update slot bằng hai tokens mới/cũ. Giải pháp nằm ở serialized SessionManager và session generation, không chỉ ở Keychain add-or-update.

### 10.5. Xử lý OSStatus theo loại

| OSStatus/điều kiện | Ý nghĩa gần đúng | Hành động |
| --- | --- | --- |
| `errSecSuccess` | Operation thành công | Tiếp tục |
| `errSecItemNotFound` | Không tìm thấy item phù hợp | Login/recovery nếu cần |
| `errSecDuplicateItem` | Thêm item đã có identity | Cân nhắc update cùng identity |
| `errSecInteractionNotAllowed` | Không thể tương tác/truy cập ở trạng thái hiện tại | Chờ unlock/foreground theo policy |
| `errSecAuthFailed` | Xác thực/điều kiện truy cập không đạt | Xử lý auth failure/retry phù hợp |
| `errSecMissingEntitlement` | App thiếu quyền/nhóm Keychain tương ứng | Kiểm signing/entitlements |
| Khác | Không dự đoán được chỉ bằng tên | Ghi sanitized code, không plaintext |

Không tự gán mọi lỗi Keychain thành “token hết hạn”. Token expiry phải được backend/protocol xác minh riêng.

### 10.6. Không hiện token trong SwiftUI state

Một `@State var refreshToken: String` lưu token chỉ để show UI là bề mặt rủi ro không cần thiết. UI nên chỉ thấy **SessionState** kiểu `SignedOut/Active/Refreshing/ReauthRequired`, không cầm trực tiếp raw refresh token. Network layer nhận access token qua session coordinator trong phạm vi cần thiết.

### 10.7. Unit test có fake, integration test có Keychain thật

Fake store có thể chứng minh SessionManager gọi save/read/delete đúng thứ tự. Nhưng **Keychain API thật** có entitlements, data protection, khóa màn, OSStatus và restoration. Cần iOS integration tests trên simulator/device phù hợp, đặc biệt khi dùng biometric access control.

### 10.8. Apple Keychain không chỉ là Secure Enclave

`kSecClassGenericPassword` dùng Keychain bảo vệ generic secret. Với khóa bất đối xứng muốn bảo vệ trong Secure Enclave, dùng `SecKey`/CryptoKit và access control phù hợp. Không nói “Keychain cất nguyên refresh token *bên trong Secure Enclave*” nếu chưa thiết kế hardware-backed key wrapping rõ.

## 11. iOS: Face ID/Touch ID, passcode và access control

### 11.1. Accessibility class và access control là hai lớp

`kSecAttrAccessible...` nêu trạng thái khóa máy/khả năng migration. `kSecAttrAccessControl` có thể thêm điều kiện **user presence/biometric** cho việc truy cập item. Khi dùng access control object cho item, **không đồng thời đặt `kSecAttrAccessible` trong cùng add query**, vì accessibility đã nằm trong access control.

### 11.2. Tạo SecAccessControl

~~~swift
import Foundation
import Security

func makePresenceAccessControl() throws -> SecAccessControl {
    var error: Unmanaged<CFError>?
    guard let control = SecAccessControlCreateWithFlags(
        nil,
        kSecAttrAccessibleWhenPasscodeSetThisDeviceOnly,
        .userPresence,
        &error
    ) else {
        // Trong production, chuyển CFError thành lỗi đã redacted.
        throw CredentialStoreError.accessControlCreationFailed
    }
    return control
}
~~~

Ví dụ dùng lỗi riêng `accessControlCreationFailed` để không nhầm với định danh tài khoản sai. Đoạn này minh họa user presence: hệ thống có thể cho phép **biometry hoặc passcode** theo capability. Khi triển khai thật, cần xử lý hoặc giải phóng thông tin `CFError` phù hợp mà không log dữ liệu nhạy cảm.

### 11.3. Kết hợp item và access control

~~~swift
let control = try makePresenceAccessControl()
let item: [String: Any] = [
    kSecClass as String: kSecClassGenericPassword,
    kSecAttrService as String: "com.example.fieldinspection.approval",
    kSecAttrAccount as String: "opaque-U7",
    kSecAttrAccessControl as String: control,
    kSecValueData as String: Data("DEMO_NOT_A_REAL_SECRET".utf8)
]
let status = SecItemAdd(item as CFDictionary, nil)
guard status == errSecSuccess else {
    throw CredentialStoreError.keychainStatus(status)
}
~~~

Ví dụ **mục phê duyệt nhạy cảm**, không phải một refresh token background. Nếu đặt `userPresence` cho refresh token mà worker cần đọc khi app ở background, Keychain có thể không cho truy cập vì không có tương tác; đó là mismatch giữa sản phẩm và access control, không phải lỗi cần “bypass” bằng cách ghi bản plaintext.

### 11.4. `biometryAny` và `biometryCurrentSet` khác nhau

- `biometryAny`: yêu cầu sinh trắc phù hợp nhưng không ràng buộc enrollment hiện tại theo cách của CurrentSet.
- `biometryCurrentSet`: ràng buộc vào bộ enrollment hiện tại; thêm/xóa vân tay hoặc re-enroll Face ID có thể làm item không truy cập được.
- `userPresence`: cho phép sinh trắc hoặc device passcode theo quy tắc hệ thống; phù hợp khi cần fallback.
- `devicePasscode`: yêu cầu device passcode theo access control flags.

Chọn theo threat model, hỗ trợ thiết bị và khả năng khôi phục. Không sử dụng CurrentSet mặc định nếu app không có recovery khi user thay enrollment.

### 11.5. Xử lý user cancel và lockout

User có thể hủy Face ID, authentication fail, lockout hoặc thiết bị chưa thiết lập sinh trắc. **Hủy prompt không đồng nghĩa credential bị xóa**. UI nên cho thử lại/chọn phương thức được policy cho phép, không rơi vào vòng lặp hỏi liên tục hoặc xóa local draft.

### 11.6. LocalAuthentication khác việc Keychain áp policy

`LAContext.evaluatePolicy` có thể cung cấp một bước xác minh UI. Nhưng gọi xác minh trước rồi đọc một Keychain item **không access-controlled** không tạo ràng buộc cryptographic tương đương với item dùng `SecAccessControl`. Với thao tác nhạy cảm, cân nhắc cả access control của key/item và server-side step-up.

### 11.7. Khi app chuyển nền giữa prompt

Face ID prompt có thể bị hủy hoặc điều kiện UI thay đổi khi scene background. Test `active → inactive/background → active`, user cancel, passcode fallback, credential session generation và callback đến muộn. Không update màn phê duyệt đã đóng bằng kết quả prompt cũ.

### 11.8. Không dùng auth mỗi lần cho automation không tương tác

BackgroundTasks/URLSession background transfers không thể giả người dùng sẽ luôn nhìn thấy biometric UI. Nếu sync cần diễn ra không tương tác, phải chọn keychain accessibility không đòi user presence mỗi lần **và** cân nhắc bảo mật/life cycle. Nếu chính sách yêu cầu user presence, thay đổi yêu cầu background sync hoặc thiết kế user-initiated sync, không giảm bảo mật ngầm.

### 11.9. Lưu mã lỗi nhưng không lưu sinh trắc

Không tự lưu ảnh khuôn mặt/vân tay, template sinh trắc hoặc kết quả “Face ID matched” như token không hết hạn. Hệ điều hành quản lý biometric credentials; ứng dụng nhận **kết quả xác thực/khả năng sử dụng khóa**. Log chỉ nên có state/reason code không nhạy cảm.

## 12. Kiến trúc SessionManager không để UI cầm refresh token

### 12.1. Phân lớp trách nhiệm

~~~mermaid
flowchart TD
    UI["Compose / SwiftUI"]
    SM["SessionManager"]
    API["Authenticated HTTP client"]
    ST["CredentialStore"]
    BG["WorkManager / BGTask"]
    BE["Auth server"]
    UI -->|Login / Logout / SessionState| SM
    SM -->|Access token scoped| API
    SM -->|Read/rotate/delete| ST
    BG -->|Request allowed sync| SM
    API --> BE
    SM --> BE
    ST --> A["Android encrypted blob + Keystore<br/>hoặc iOS Keychain"]
~~~

**Không để UI, repository nghiệp vụ và worker tự gọi trực tiếp `getRefreshToken()`** tùy thời điểm. Lớp sở hữu phiên nên kiểm tra account/generation, refresh single-flight, policy và trả access token khi có quyền.

### 12.2. Tách kiểu trạng thái khỏi secret

~~~kotlin
sealed interface SessionState {
    data object SignedOut : SessionState
    data class Active(
        val opaqueAccountRef: String,
        val expiresAtEpochSeconds: Long
    ) : SessionState
    data object Refreshing : SessionState
    data object ReauthRequired : SessionState
}
~~~

UI/StateFlow có thể observe `Active` nhưng **không chứa refresh token**. Dữ liệu model dùng để render không có lý do giữ secret để Compose recomposition, SwiftUI preview hay UI logging nhìn thấy.

### 12.3. Contract giữa SessionManager và CredentialStore

~~~kotlin
interface CredentialStore {
    suspend fun save(
        accountRef: String,
        refreshToken: String
    )
    suspend fun read(accountRef: String): String?
    suspend fun delete(accountRef: String)
}
~~~

Lớp triển khai Android dùng Keystore-backed ciphertext, iOS có interface tương đương dùng Keychain. Nếu dùng Flutter/React Native/KMP, **bridge plugin phải giữ nguyên behavior và error semantics**; không truyền token sang WebView hoặc JS logs chỉ để tiện debug.

### 12.4. Refresh single-flight

Nếu 5 requests đồng thời nhận 401 hoặc nhận thấy access token sắp hết hạn, tránh chạy 5 refresh cùng refresh token quay vòng. Một coordinator nên:

1. Snapshot session account/generation.
2. Nếu refresh đang chạy cho cùng generation, các callers cùng chờ kết quả.
3. Thực hiện request theo protocol và xử lý invalid_grant.
4. Persist token mới thành công trước khi công bố phiên mới bền vững.
5. Kiểm snapshot còn hiện hành trước khi commit kết quả vào active session.
6. Resume waiters bằng access token mới hoặc typed error.

### 12.5. Mutex không thay ranh giới phiên

Một `Mutex` có thể tuần tự hóa refresh trong một process, nhưng không ngăn WorkManager ở process khác, notification callback hoặc logout xảy ra giữa network request. Dùng **một owner cho session**, serialization rõ và **generation token**. Nếu app có nhiều process, thiết kế IPC hoặc single-process store thay vì giả mutex toàn hệ thống.

### 12.6. Pseudo-code bảo vệ race

~~~text
refresh(currentAccount, generation):
    old = store.read(currentAccount)
    response = server.refresh(old)  // Outcome may be unknown.
    lock session owner:
        if active.generation != generation:
            discard response; do NOT re-activate old account.
        else if response valid:
            securely persist new refresh token
            then publish updated access-token state
        else if permanent invalid grant:
            transition to reauth required

logout():
    atomically mark current generation invalid
    block new authorized client requests
    attempt revoke according to online/offline policy
    delete local secret; handle deletion failure
    transition UI to signed-out state
~~~

Pseudocode **không phải transaction xuyên network và Keychain**; nó thể hiện invariant chống callback cũ. Cần test crash trong khoảng server rotate → local persist và thiết kế backend token-family recovery phù hợp.

### 12.7. Access token trong HTTP interceptor

Interceptor không nên tự làm **blocking Keychain/Keystore read trên mọi request** trên Main. Nên lấy snapshot access token hiện hành từ session owner, gọi refresh có kiểm soát ngoài UI, áp request-scoped account/generation và không ghi nguyên `Authorization` header vào logs.

### 12.8. Không lẫn session với user profile cache

Profile (tên hiển thị/avatar), access token và refresh token có vòng đời khác nhau. Logout cần invalidate active session và tránh profile cache U7 hiển thị cho U8, nhưng có thể phải giữ bản ghi offline U7 theo chính sách. **Không lấy thao tác xóa credential để suy toàn bộ local database đã được phân vùng đúng.**

### 12.9. Kiểm chống replay kết quả cũ

~~~text
Start: generation=41, account=U7.
Logout: generation becomes 42, account none.
Login U8: generation=43, account=U8.
Old U7 refresh response completes for generation=41.
Expected: no credential for generation 41 installed as active.
~~~

Đây là invariant phải test bằng fake delayed server, không phụ thuộc “thường logout nhanh hơn refresh”.

## 13. Token rotation: lỗi gián đoạn, crash và retry

### 13.1. Hai hệ thống không có atomic transaction chung

Backend có thể vô hiệu hóa refresh token cũ **trước khi** Android/iOS kịp ghi token mới. Nếu tiến trình bị kill giữa hai thao tác, local secure storage còn token cũ đã invalid; user phải login lại trừ khi backend hỗ trợ rotation grace/recovery hợp lý.

### 13.2. Sơ đồ failure window

~~~mermaid
sequenceDiagram
    participant A as App SessionManager
    participant S as Secure store
    participant B as Auth server
    A->>S: Read refresh token T1
    S-->>A: T1
    A->>B: Rotate T1
    B-->>A: Access A2 + Refresh T2
    Note over A,S: Process kill here loses T2 unless persist completed
    A->>S: Persist T2
    S-->>A: Saved
    A-->>A: Publish session A2
~~~

### 13.3. Lưu token mới không được bị callback cũ ghi đè

Ví dụ request A và B đều lấy token T1, B trả T2 trước, A trả một lỗi hoặc token cũ muộn. Nếu storage chỉ “last write wins”, app có thể ghi lùi. Cần **single-flight** theo phiên, durable version/generation và policy server-side rotation.

### 13.4. Server trả invalid_grant

Đừng retry mãi với token chắc chắn invalid; có thể khiến token-family reuse detection khóa thêm các sessions. Ghi sanitized reason code, bảo vệ dữ liệu chưa đồng bộ, chuyển `ReauthRequired` và yêu cầu đăng nhập hợp lệ.

### 13.5. Timeout là outcome không xác định

Nếu refresh request bị timeout, server có thể đã rotate. Tự gửi lại T1 có thể bị xem là reuse. Cần hợp đồng backend cho **idempotent refresh/grace interval hoặc recovery**, không giải quyết chỉ bằng backoff/retry. Phân biệt network timeout với authentication rejected.

### 13.6. Thời hạn access token

Không coi đồng hồ thiết bị là nguồn thời gian tuyệt đối; clock skew có thể làm refresh sớm/muộn. Có thể lưu expiry cùng phiên dưới dạng metadata không nhạy cảm, áp safety margin, kiểm HTTP 401/WWW-Authenticate theo API contract. Không giải mã JWT ở client rồi coi claims là đủ để server ủy quyền.

### 13.7. Nếu persist token mới thất bại

Không tuyên bố phiên đã phục hồi bền vững. UI có thể đang dùng access token A2 trong RAM một lúc, nhưng sau restart có thể phải re-login. App cần quyết định **fail closed, reauth** hoặc backend-assisted recovery; không lưu T2 plaintext tạm vào preferences để “cứu”.

### 13.8. Recovery không được xóa dữ liệu chưa đồng bộ

Không thể đọc refresh token ≠ cần xóa phiếu INSP-0204 đang pending. Có thể giữ dữ liệu local đã được bảo vệ riêng dưới account U7, yêu cầu U7 login lại mới được sync. Cần chính sách dữ liệu cá nhân, giữ/xóa theo yêu cầu sản phẩm, không trộn key authentication với key mã hóa toàn bộ local DB.

### 13.9. Ghi dấu đủ để điều tra nhưng không lộ token

~~~text
session.refresh.started: generation=41, op=op-82
session.refresh.response: result=ok, op=op-82
credential.persisted: slot=opaque-U7, version=2
session.refresh.completed: generation=41
~~~

Không ghi giá trị T1/T2, bearer headers, JWT payload chứa PII hoặc full Keychain/Keystore dump.

## 14. Logout, account switch và server revocation

### 14.1. Logout không chỉ là đổi màn

Một luồng logout tối thiểu cần:

1. Ngăn phát request mới dưới phiên cũ.
2. Tăng session generation, hủy/không chấp nhận kết quả async cũ.
3. Thực hiện server-side revoke theo protocol và tình trạng mạng.
4. Xóa credential local (Android ciphertext/Keychain item); kiểm kết quả.
5. Xóa access token khỏi session owner và giải phóng references có thể kiểm.
6. Xử lý cache/ảnh/work queue theo account và chính sách retention.
7. Đưa UI về SignedOut và không rò data U7 sang U8.

### 14.2. Offline logout có giới hạn thật

Nếu offline, app có thể xóa token local ngay để chặn sử dụng tiếp trên máy; **server chưa nhất thiết biết phải revoke token**. Không tuyên bố “đã vô hiệu hóa server ngay” nếu request revoke chưa đến nơi. Cần expiry ngắn, backend risk controls hoặc hàng đợi revoke theo cơ chế an toàn riêng; vì đã xóa token, thiết kế cần xem cách một pending revocation còn được xác thực.

### 14.3. Keychain delete không xóa mọi copies bên ngoài

`SecItemDelete` xóa item match query trong local Keychain policy tương ứng, không xoá token từng bị sao chép vào log, RAM, proxy hoặc backend. Android xóa ciphertext preference cũng không bảo đảm mọi bản sao trong backup/telemetry biến mất ngay. Vì vậy server revocation và kiểm phòng ngừa leakage vẫn cần.

### 14.4. Scope delete theo account

Sai: “Đăng xuất U7 → delete all Keychain generic passwords”. Thao tác có thể xóa secret khác của app/access group. Đúng: **service + account + synchronizable/access-group phù hợp**, theo đúng credential type.

### 14.5. Key alias chia sẻ nhiều accounts

Trong ví dụ Android, key alias AES dùng chung cho nhiều account slots, AAD bảo vệ không tráo ciphertext. Khi U7 logout, xóa **slot U7**; không xóa toàn key alias nếu U8 còn ciphertext đang cần. Nếu muốn per-account aliases, quản lý key lifecycle/version và garbage collection theo account.

### 14.6. Đăng xuất trong khi upload offline

Nếu U7 có 200 outbox records, không cho worker tiếp tục dùng token U7 sau logout theo policy. Có thể giữ 200 records gắn với U7 cho lần U7 đăng nhập lại, hoặc xóa khi user chọn “xóa dữ liệu máy”; nhưng **không dùng token U8 để sync 200 records của U7**.

### 14.7. Phân loại xóa theo tác động

| Hành động | Credentials | Dữ liệu địa phương | Server |
| --- | --- | --- | --- |
| Logout thông thường | Delete/revoke theo policy | Giữ hoặc xóa theo lựa chọn đã công bố | Revoke nếu thành công/được hẹn xử lý |
| Đổi tài khoản U7→U8 | U7 không còn active | Tách partition U7/U8 | AuthZ bắt buộc |
| Xóa account vĩnh viễn | Invalidate tất cả phiên liên quan | Xóa dữ liệu theo yêu cầu/pháp lý | Xóa/vô hiệu theo backend workflow |
| Mất/đổi thiết bị | Keychain/Keystore có thể không phục hồi | Reauth/data recovery theo policy | Revoke thiết bị cũ nếu có cơ chế |

### 14.8. Local deletion failure phải được báo đúng

Nếu `SecItemDelete` trả lỗi không phải not-found hoặc Android commit xóa preference thất bại, app không nên tuyên bố **mọi bí mật local đã xóa**. Phải chặn dùng phiên cũ trong RAM ngay, theo dõi cleanup retry khi điều kiện phù hợp, ghi lỗi redacted và cho user hướng dẫn an toàn.

### 14.9. Kiểm đăng xuất ở nhiều vị trí

Test logout khi app foreground, offline, background worker đang chạy, refresh đang pending, camera external callback sắp về, và khi device vừa unlock. Mục tiêu không chỉ “login screen xuất hiện” mà **không có request/data cũ tái xuất**.

## 15. Khôi phục backup, reinstall và đổi máy

### 15.1. Android restore ciphertext nhưng mất key

Thử restore dữ liệu app sang device mới, với encrypted preferences nhưng không có Keystore key alias cũ. Expected: `credential_unavailable`, re-login; **không decrypt bằng key mới** và không crash loop. Đây là lý do backup rules cần ngăn chuyển encrypted credential không giải mã được.

### 15.2. iOS ThisDeviceOnly

Item `ThisDeviceOnly` không di chuyển sang thiết bị mới bằng cơ chế backup migration. Sau khi user đổi iPhone, app có thể nhận `errSecItemNotFound` và hiển thị login; đây là behavior dự kiến, không phải Keychain malfunction.

### 15.3. iOS Keychain và gỡ ứng dụng

Không giả rằng uninstall/reinstall **luôn** xóa sạch mọi Keychain item, hoặc **luôn** giữ nguyên dưới mọi OS/security configuration. Hãy test trên versions mục tiêu và triển khai chính sách “first-run after reinstall” nếu sản phẩm yêu cầu làm sạch session cũ, chú ý không xóa item của app khác trong access group.

### 15.4. First-run marker cần cẩn thận

Một app có thể dùng marker nằm trong app container để nhận biết cài mới, đối chiếu với Keychain cũ và yêu cầu login lại. Nhưng nếu marker bị restore từ backup, logic phải tính đến backup behavior; nếu dùng shared Keychain access group, việc xóa item không nên ảnh hưởng app khác. Thiết kế test reinstall, upgrade và restore riêng.

### 15.5. Sau khởi động lại nhưng chưa mở khóa

Item iOS `AfterFirstUnlock...` chưa đọc được cho đến khi user unlock lần đầu sau reboot. Android với auth-bound key cũng có giới hạn theo trạng thái bảo vệ. Background worker cần xử lý **tạm thời không truy cập được**, không xóa credential hoặc login-loop ngay khi thấy một lỗi tương tác do khóa máy.

### 15.6. Ràng buộc token với thiết bị

Device-bound token hoặc proof-of-possession key có thể khiến token từ backup không dùng được trên thiết bị mới (đây có thể là đặc tính mong muốn). Server phải biết device key registration/rotation/revocation; **secure storage đơn lẻ không tự biến bearer token thành device-bound token**.

### 15.7. Mất khóa và mất dữ liệu nghiệp vụ

Nếu dùng cùng một khóa Keystore để mã hóa **cả refresh token và 200 bản nháp**, mất key có thể khiến bản nháp không đọc được. Nên phân tích data encryption keys, backup/recovery policy và token keys riêng theo threat model; đừng hứa vừa “ThisDeviceOnly không bao giờ xuất” vừa “mọi dữ liệu sẽ tự khôi phục trên máy mới”.

### 15.8. Migration phải giữ tính bảo mật

Nâng bản app từ plaintext preferences sang Keystore encryption:

1. Đọc dữ liệu legacy trong luồng migration có kiểm soát.
2. Validate token/account/purpose.
3. Persist secure item mới và verify readback.
4. Xóa legacy plaintext bằng cơ chế phù hợp.
5. Kiểm backup cũ, logs, caches, crash behavior.
6. Phát hành migration có rollback plan không đưa secret trở lại plaintext.

**Xóa file logic không tương đương chứng minh mọi block vật lý đã bị xóa an toàn** trên flash storage; quản trị rủi ro theo OS encryption, lifecycle và server revocation.

## 16. Offline-first, đồng bộ nền và trạng thái khóa thiết bị

### 16.1. Vì sao bài toán bảo vệ token liên quan WorkManager/BGTask?

Field Inspection cần đồng bộ các phiếu đã lưu khi thiết bị có mạng. Worker có thể chạy **sau process recreation** hoặc khi UI không mở. Nếu refresh token được đặt trong kho đòi **biometric prompt mỗi lần đọc**, tác vụ nền có thể không thực hiện được; nếu bỏ bảo mật hoàn toàn để worker hoạt động, lại mở rủi ro mất credential.

### 16.2. Tách ba thời điểm

~~~text
T0: User nhập phiếu, network OFFLINE.
    -> Ghi phiếu + outbox dưới U7. Không cần refresh server.

T1: Network trở lại, OS cho worker chạy.
    -> SessionManager kiểm U7 còn active hợp lệ,
       secure-store accessibility cho phép read,
       token/session không bị logout/revoked.

T2: Backend accepted operation.
    -> Reconcile outbox, chỉ báo "Đã đồng bộ" sau xác nhận.
~~~

Không cho worker gửi token vào log để “biết token nào đang dùng”. Không biến `SavedLocal` thành `Synced` chỉ vì request được enqueue.

### 16.3. Android Direct Boot và storage state

Android hỗ trợ phân biệt **device-protected storage** và **credential-protected storage**, cùng trạng thái trước/sau user unlock. Credential/phiếu nhạy cảm thường không nên được chuyển vào device-protected storage chỉ để truy cập trước unlock. Nếu worker được gọi lúc user chưa unlock, kiểm availability và **reschedule/chờ user unlock** theo OS/policy thay vì lưu bản token plaintext ở Direct Boot storage.

### 16.4. iOS sau first unlock

`AfterFirstUnlockThisDeviceOnly` có thể hỗ trợ background access **sau** user unlock lần đầu kể từ reboot, nhưng OS vẫn có quyền không chạy task do quota/battery/scheduling. “Keychain readable” không đồng nghĩa “BGTask chắc chắn chạy lúc 03:00”.

### 16.5. UserPresence là khác use case

Nếu người dùng cần phê duyệt gửi báo cáo nhạy cảm, có thể yêu cầu xác thực sinh trắc **trong UI foreground** rồi server xác nhận quyền. Đừng thiết kế “mọi WorkManager cần hiện BiometricPrompt” vì worker có thể không có Activity hợp lệ.

### 16.6. Dữ liệu hàng đợi cần tenant scoping

Outbox row nên gắn `accountRef`, stable operation ID, record revision và policy:

~~~text
outbox:
  accountRef: opaque-U7
  operationId: op-82
  inspectionId: INSP-0204
  localRevision: 7
  status: PENDING
~~~

Đây là metadata, **không chứa refresh token/access token**. Nếu U8 đang active, worker không được tự nhận outbox U7 là của U8. Có thể chờ U7 đăng nhập lại hoặc xử lý theo policy server hỗ trợ nhiều accounts.

### 16.7. Không dùng auth token làm khóa định danh local data

Access/refresh tokens có thể thay mỗi lần rotation. Nếu DB file name, local encryption AAD hoặc outbox partition phụ thuộc **chính token value**, mỗi lần rotation sẽ làm “mất” dữ liệu hoặc tạo partition mới. Dùng opaque account ID ổn định tách khỏi credential value.

### 16.8. Logout trong lúc background worker chạy

Test:

1. Worker U7 đọc token và chuẩn bị request.
2. U7 logout, session generation tăng.
3. Worker vẫn đang chờ network response.
4. Response cũ trở về; app không mark outbox U8 là synced, không render nội dung U7.
5. Server vẫn áp kiểm quyền/revocation theo contract.

Nếu một request đã được gửi trước logout, **không giả client cancellation bảo đảm server rollback**; cần idempotency/reconciliation và diễn giải kết quả đúng account.

### 16.9. Backoff và token failure

Với lỗi offline transient, có thể retry có kiểm soát. Với `invalid_grant`, key unavailable permanently hoặc account revoked, **không retry vô hạn**; chuyển `ReauthRequired`, giữ drafts theo policy và dừng sync cho tới khi phiên mới hợp lệ.

### 16.10. Nguyên tắc tối thiểu hóa credential access

Nếu worker có thể thực hiện bước local (lọc outbox/chuẩn bị metadata) mà không đọc refresh token, hãy làm trước rồi mới yêu cầu SessionManager access khi chuẩn bị network call. Giảm số lần lấy plaintext token trong RAM và thu hẹp code paths có quyền.

## 17. Bảo vệ trên đường truyền và tầng backend

### 17.1. Keystore/Keychain không thay TLS

Token được bảo vệ trên đĩa nhưng vẫn có thể bị lộ nếu HTTP client gửi qua cleartext, TLS verification bị tắt hoặc header bị log. Mọi request credential phải dùng HTTPS với kiểm certificate/trust theo nền tảng. Không chấp nhận “bật debug proxy rồi tắt kiểm TLS trong release”.

### 17.2. Bearer token nguy hiểm khi bị sao chép

Bearer token thường cho phép bên nắm token sử dụng trong phạm vi token đó, cho tới khi hết hạn hoặc bị revoke. Giảm tác động bằng **scope nhỏ, thời hạn ngắn, refresh rotation, revocation/reuse detection, device/session management**; với yêu cầu cao hơn có thể cân nhắc proof-of-possession keys theo protocol.

### 17.3. Không hardcode client secret trong mobile app

Ứng dụng public client (Android/iOS) không giữ được một **client secret dùng chung** như server. Nếu dùng OAuth, đánh giá Authorization Code + PKCE và redirect/deep link security theo chuẩn phù hợp; không coi chuỗi trong APK/IPA là confidential credential.

### 17.4. Token không được gửi cho host không tin cậy

HTTP client cần giới hạn destinations: không tự đính `Authorization: Bearer ...` vào URLs tùy ý, CDN ảnh, redirect sang domain thứ ba hoặc WebView navigation. Kiểm redirect policy và token audience; nếu request đổi origin, không forward credential nhạy cảm mà không có quy tắc xác định.

### 17.5. Server-side tenant authorization

~~~text
Request: U7 token requests /inspections/INSP-0204.
Backend:
  validates signature/introspection as protocol requires,
  checks expiry, issuer, audience, scope,
  checks resource belongs to U7/authorized tenant,
  applies rate limits, session revocation and audit.
~~~

Một malicious client hoặc app đã bị chỉnh sửa có thể vượt UI filters. **Mọi quyền với dữ liệu quan trọng phải được kiểm trên server.**

### 17.6. Kết quả refresh phải gắn account

Không chấp nhận một refresh response vì “HTTP 200” rồi ghi vào active slot bất kể account. Kiểm protocol/issuer/audience/session metadata và **generation**; nếu trả token cho user/tenant khác thì fail closed và điều tra.

### 17.7. Account recovery và mất thiết bị

User mất điện thoại có thể cần chức năng xem/thu hồi sessions trên server, rotate secrets và đăng nhập lại ở máy mới. Android Keystore hoặc iOS ThisDeviceOnly không tự thu hồi token đã phát trước đó. Kết hợp server session inventory/device revocation với chính sách access token lifetime.

### 17.8. API response không được vô tình chứa refresh token

Tránh đưa refresh token vào URL query params (dễ lọt vào logs/history), analytics events, error pages, notification payload, deep links, clipboard, exported Intents hoặc push text. Nên dùng token response qua TLS và chỉ đưa vào SessionManager.

### 17.9. Credentials dùng cho mTLS/client certificates

Android **KeyChain** có use case quản lý danh tính/chứng chỉ client TLS, khác cách lưu refresh token đã mô tả. Nếu app dùng mTLS, xem Android KeyChain/Keystore và iOS Keychain identities/SecKey theo flow riêng; không ép cùng helper AES-GCM vào private certificate key.

### 17.10. Remote config không được hạ bảo mật âm thầm

Một feature flag có thể tắt UI login để hỗ trợ test, nhưng production không được phép chuyển secure-store failures sang plaintext fallback chỉ vì lỗi crash. Flags security-sensitive cần review, allowlist environments và audit.

## 18. Logging, crash reports và quyền riêng tư

### 18.1. Những nơi dễ rò token ngoài kho lưu

| Nơi | Ví dụ sai | Thay bằng |
| --- | --- | --- |
| Logcat/Xcode console | `Log.d("auth", refreshToken)` | `auth.refresh.started op=...` |
| HTTP debug logging | In toàn bộ `Authorization` | Redact header; log status/host/path đã kiểm |
| Crash attachments | JSON response chứa token | Error code, sanitized trace |
| Analytics | `login_success: {token: ...}` | Boolean/session cohort không định danh |
| UI state | Text field chứa token trong debug panel | SessionState không chứa secret |
| Clipboard | Copy refresh token để debug | Không hỗ trợ trong production |
| Screenshot/recording | Login form và secrets | Che dữ liệu; fixtures |
| Deep link/URL | Token trong query string | Authorization Code + PKCE theo protocol |
| Notifications | JWT/phiếu ID nhạy cảm ở lock screen | Nội dung tối thiểu/ẩn thông tin |

### 18.2. Cấm log thô `Throwable.message` nếu nguồn không kiểm

Một lỗi OAuth/HTTP có thể kèm URL với code hoặc response body chứa secret. Logger nên map exception types sang **reason codes**, không tự in toàn bộ object/token/headers hoặc body. Chỉ chạy debug logging trên test fixtures có permissions phù hợp.

### 18.3. Redaction trước khi gửi telemetry

Định nghĩa allowlist:

~~~text
event=credential_read
platform=android
result=auth_required
account_bucket=anonymous_hash
session_generation=43
build=1.9.0-test

NEVER:
  refresh_token, access_token, Authorization,
  password, OTP, raw account email, photo GPS metadata
~~~

Hash cố định của email/ID đôi khi vẫn có thể bị liên kết hoặc đoán; dùng opaque ID/rotating identifier theo privacy policy, hạn chế lưu khi không cần. Không coi “đã hash” tự động là không phải dữ liệu cá nhân.

### 18.4. Memory lifetime

Token có thể tồn tại trong `String` immutable sau khi đã dùng. Java/Kotlin/Swift không bảo đảm lập trình viên có thể zeroize mọi bản sao trong runtime và framework. Giảm phạm vi bằng **không giữ lâu, không copy không cần thiết, không đưa secret vào UI/log, giữ owner rõ và dùng memory-safe APIs**, nhưng không tuyên bố xóa RAM hoàn toàn bằng một lệnh `clear()`.

### 18.5. Thiết bị root/jailbreak

Root/jailbreak làm suy giảm sandbox và có thể cho attacker instrument process. Có thể dùng attestation/device integrity signals theo threat model, nhưng **chúng là tín hiệu rủi ro**, không phải chứng minh không thể bị khai thác. Không khóa người dùng hợp lệ một cách mù quáng nếu thiết bị không hỗ trợ một phương pháp hardware.

### 18.6. Screen overlay và UI phishing

BiometricPrompt/LocalAuthentication giúp đưa bước xác thực vào UI hệ thống, nhưng app vẫn cần chống điều hướng sai, deep link spoofing và lừa người dùng nhập secret vào màn giả. Không tự làm ô “Face ID password” bắt người dùng nhập mật mã thiết bị.

### 18.7. Clipboard

Không copy refresh token vào clipboard để “debug thuận tiện”; clipboard có thể được OS/ứng dụng khác truy cập theo chính sách và hiển thị preview. Nếu có tính năng xuất thông tin chẩn đoán, hãy xuất **reason codes và operation IDs**, không xuất credentials.

### 18.8. Lưu nhật ký revocation

Server có thể ghi user session ID, device registration ID, revoke reason, timestamp và audit subject theo quyền/retention phù hợp. Không cần ghi raw refresh token để biết phiên nào bị revoke; hash/token identifier chỉ dùng theo thiết kế backend an toàn.

### 18.9. Privacy review là một phần của security review

Đánh giá dữ liệu auth có đi vào hệ thống third-party analytics/crash reporting không, dữ liệu nào thu và bao lâu, ai được phép truy cập, có cần consent/thông báo hay không. Một secure store đúng API vẫn có thể không phù hợp nếu ứng dụng gửi token vào telemetry ngoài phạm vi.

## 19. Bảo vệ credentials qua lifecycle, process death và OS changes

### 19.1. Cần test cold start thực

Android process death/iOS app termination làm biến RAM mất; ứng dụng có thể đọc refresh token bền sau restart nếu device/OS policy cho phép. Nhưng **đọc được token không đồng nghĩa phiên server còn hợp lệ**. Thử refresh và xử lý invalid session thay vì hiển thị Active vĩnh viễn.

### 19.2. Nếu Keychain item chưa accessible

Trên iOS sau reboot và trước first unlock, có thể gặp lỗi tương tác/không có quyền đọc. Đừng xóa item hoặc tạo credential mới chỉ vì read thất bại ở thời điểm này. Cần phân loại **temporarily unavailable vs absent vs revoked**.

### 19.3. Android biometric enrollment change

Với auth-bound keys, biometric enrollment/secure lock changes có thể invalidated key tùy policy. Test đổi vân tay trên thiết bị test, và kiểm app hiển thị recovery chứ không crash. Với key không auth-bound như `5`, **đừng giả mọi thay đổi biometric đều invalidates key**.

### 19.4. iOS passcode removed

Item dùng `WhenPasscodeSetThisDeviceOnly` có thể bị xóa khi passcode bị gỡ. Trải nghiệm hợp lệ là yêu cầu user login/thiết lập bảo vệ lại theo policy. Không có lý do ứng dụng phải giữ plaintext backup để “giúp đỡ”.

### 19.5. Permission không liên quan trực tiếp

Keystore/Keychain credential storage không cần xin **camera/location runtime permission**. Không trộn quyền OS truy cập camera với quyền sử dụng cryptographic key. Biometric prompt và key authorization có điều kiện hệ thống riêng; app phải xử lý theo API.

### 19.6. Clock skew và session expiry

Nếu user đổi giờ, app có thể nghĩ token còn hạn trong khi server đã hết hạn; đây là vấn đề session policy/time sync, không phải Keychain không bảo vệ token. Dùng expiration metadata/clock skew handling và HTTP auth errors theo protocol.

### 19.7. App upgrade và key alias

Nếu build mới đổi alias từ `inspection.refresh.aes.v1` sang `v2` mà không migration, ciphertext cũ không thể decrypt bằng key mới. Thiết kế versioned key aliases và migration an toàn: đọc v1, mã hóa v2, verify, xóa v1 theo policy. Không vô tình phá phiên mọi user vì rename constant.

### 19.8. Android provider/StrongBox behavior

Một số devices không hỗ trợ combination key size/auth requirements/StrongBox. Khi key generation fail, không fallback plaintext hoặc tự chuyển xuống software key nếu policy không cho phép; return typed error, giải thích khả năng thiết bị và chọn supported policy.

### 19.9. Face ID passcode prompt và scene transitions

iOS có thể hủy authentication khi app chuyển background. Chặn callback cũ và không giữ màn loading vô hạn; cho user retry sau khi foreground. Không gọi biometric prompt từ background scheduler chỉ để thử nhiều lần.

### 19.10. Process death trong khi rotation

Test kill ngay:

1. Trước server refresh.
2. Sau server trả T2, trước local save.
3. Sau Keychain/Keystore ciphertext save T2.
4. Sau UI/SessionManager publish.

Với mỗi điểm, xác định server token family và local token trạng thái, recovery theo contract; không giả có atomic transaction xuyên hệ thống.

## 20. Các tình huống sự cố và cách phân loại

### 20.1. Sự cố A — Token lưu plaintext cạnh ciphertext

**Triệu chứng:** App có AES-GCM Keystore nhưng `SharedPreferences` vẫn chứa `refresh_token` plaintext từ code cũ. **Nguyên nhân:** migration thiếu xóa bản cũ. **Đối chứng:** synthetic fixture chứa giá trị định danh giả; tìm trong app-private files, backup manifest và test logging. **Fix:** migrate đúng thứ tự, xóa trường cũ, kiểm backup rules; **không** đưa raw production token vào script quét rồi xuất public log.

### 20.2. Sự cố B — Restore sang Android khác, không giải mã được

**Triệu chứng:** Ciphertext file hiện diện nhưng `AndroidKeyStore` alias không có. **Nguyên nhân:** backup/restore giữ dữ liệu mã hóa nhưng key không chuyển máy. **Fix:** loại sealed credentials khỏi backup, xử lý MissingKey → ReauthRequired, không tự sinh key rồi retry mãi. **Test:** device restore với synthetic token và assertions cho local drafts không bị xóa.

### 20.3. Sự cố C — iOS background sync sau reboot

**Triệu chứng:** BGTask đã được phép thử chạy trước lần unlock đầu, Keychain `AfterFirstUnlockThisDeviceOnly` không đọc được. **Nguyên nhân:** accessibility policy, **không phải token hết hạn**. **Fix:** reschedule/đợi unlock theo OS lifecycle; không xóa item hoặc hiển thị SignedOut sai. **Test:** physical iPhone test môi trường được phép với tình trạng reboot/unlock.

### 20.4. Sự cố D — Đổi Face ID làm item mất quyền

**Triệu chứng:** Item iOS dùng `biometryCurrentSet` không truy cập được sau khi người dùng re-enroll Face ID. **Nguyên nhân:** access control ràng buộc enrollment cũ. **Fix:** theo policy cho phép đăng nhập lại và tạo item mới; không downgrade sang plaintext. **Test:** thay enrollment trong lab và xác nhận không rơi vào vòng lặp prompt.

### 20.5. Sự cố E — Android khóa auth-bound bị vô hiệu hóa

**Triệu chứng:** `KeyPermanentlyInvalidatedException` sau user tắt secure lock screen. **Nguyên nhân:** key policy. **Fix:** typed recovery, xóa credential không thể dùng theo policy, yêu cầu login lại; giữ local pending drafts nếu quy định cho phép. **Không** catch rồi mở chế độ “skip passcode” với cùng secret.

### 20.6. Sự cố F — Hai refresh requests cạnh tranh

**Triệu chứng:** Cả A/B nhận `401`, gửi T1 gần đồng thời; server trả T2 và invalid_grant. Lần về muộn ghi token cũ vào Keychain. **Nguyên nhân:** thiếu single-flight/generation guard, không phải “Keychain update chậm”. **Fix:** SessionManager serialized refresh, version check và retry/recovery theo server contract.

### 20.7. Sự cố G — User U8 dùng token của U7

**Triệu chứng:** Sau logout/login nhanh, network interceptor vẫn giữ bearer token U7 trong một object singleton. **Nguyên nhân:** stale memory/session ownership. **Fix:** scoped session snapshot, invalidation generation, tenant-bound repositories; server phải authZ từng tài nguyên. **Test:** delayed callback và account switch với fixture U7/U8.

### 20.8. Sự cố H — Keychain query xóa quá rộng

**Triệu chứng:** Logout một tài khoản xóa cả credentials của nhiều account/service. **Nguyên nhân:** `SecItemDelete` query chỉ có `kSecClassGenericPassword`. **Fix:** query theo class + service + account (+ access group/synchronizable policy phù hợp). **Test:** tạo U7/U8 test items, xóa U7 và xác minh U8 còn nguyên.

### 20.9. Sự cố I — Logout offline nhưng UI nói đã revoke server

**Triệu chứng:** Thiết bị offline và xóa local token, màn hiển thị “Phiên đã được vô hiệu trên tất cả thiết bị”. **Nguyên nhân:** UI diễn giải quá mức. **Fix:** thông báo logout local đã hoàn tất, server revocation status nếu thực sự được xác nhận hoặc có workflow riêng. **Test:** server mock vẫn giữ token hợp lệ tới expiry và UI không nói sai.

### 20.10. Sự cố J — Token in ra log HTTP

**Triệu chứng:** App dùng Keychain đúng nhưng network logging interceptor in `Authorization` vào crash attachment. **Nguyên nhân:** bí mật thoát ngoài secure store. **Fix:** redact headers/bodies, sampling/policy, rotate/revoke token đã lộ theo quy trình incident; review telemetry retention. **Test:** kiểm logs bằng synthetic marker, không thử xuất token thật.

### 20.11. Sự cố K — Android provider không hỗ trợ policy

**Triệu chứng:** Tạo StrongBox AES key thất bại trên model không có StrongBox. **Nguyên nhân:** capability không tương thích, không tự là device “hỏng”. **Fix:** capability detection và policy fallback rõ/deny nếu bắt buộc hardware. **Test:** device matrix StrongBox-capable và non-capable.

### 20.12. Sự cố L — Access token hết hạn khi ứng dụng offline

**Triệu chứng:** 200 draft local vẫn nhập được offline, nhưng app coi access token expired và lập tức xóa mọi phiếu. **Nguyên nhân:** nhầm session expiry với data retention. **Fix:** tách trạng thái offline permission và data scope; khi có mạng yêu cầu reauth, không mất dữ liệu đã lưu. **Test:** expiry, reconnect, logout/account switch.

## 21. Thiết kế hệ thống không phụ thuộc API bảo mật duy nhất

### 21.1. Các lớp của một ứng dụng production

| Lớp | Công việc | Không nên làm |
| --- | --- | --- |
| UI | Hiển thị SignedOut/Active/ReauthRequired | Giữ raw refresh token |
| Auth/Session owner | Login, refresh, rotation, logout | Gọi Keychain từ mọi screen |
| CredentialStore | Encrypt/store/read/delete theo platform | Gửi token qua network |
| API client | Đính access token đúng request/origin | Log Authorization |
| Local repository | Phiếu, revisions, outbox theo account | Ghi token trong Room |
| Background worker | Sync khi đủ điều kiện, qua SessionManager | Tự đọc refresh token từ preferences |
| Backend | Issuer/audience/scope/tenant, revocation | Tin UI client tự kiểm quyền |

### 21.2. Interface tách nền tảng

~~~text
common/session:
  CredentialStore.save/read/delete
  SessionManager.login/refresh/logout
  SessionState observable (without secrets)

android:
  AndroidKeyStoreAesKeyProvider
  AndroidEncryptedCredentialStore
  WorkManager integration

ios:
  KeychainCredentialStore
  LAContext or SecAccessControl for sensitive actions
  BGTask integration
~~~

Nếu dùng giải pháp đa nền tảng, bridge/plugin phải bảo đảm storage semantics, backup, account scoping và error handling tương tự. **“Cùng tên secure_storage” không chứng minh Android/iOS có cùng lifecycle behavior**.

### 21.3. Error taxonomy cho CredentialStore

~~~text
NotFound
TemporarilyUnavailable (locked / needs interaction)
AuthenticationRequired
PermanentlyInvalidated
CorruptOrTamperedCiphertext
UnsupportedSecurityPolicy
PersistenceFailure
ConfigurationOrEntitlementError
UnknownFailure
~~~

Đừng gộp hết vào `null`; missing item khác trạng thái “không thể đọc lúc này”. UI/SessionManager phải phản ứng khác nhau với **retry after unlock** so với **login lại**.

### 21.4. Dữ liệu nền không nên xóa khi credential lỗi

CredentialStore có thể báo `PermanentlyInvalidated` nhưng local repository vẫn có 200 unsynced items. Tùy chính sách, giữ dữ liệu đã mã hóa/partition theo U7 cho tới reauth thay vì xóa tự động. Nếu dữ liệu chứa thông tin nhạy cảm, cần quy trình retention/remote wipe riêng.

### 21.5. Dependency injection giảm quyền rộng

Inject `SessionManager`/API client với interface cần thiết vào repository; chỉ module auth được inject `CredentialStore` trực tiếp. Giảm nguy cơ một màn debug hoặc thư viện bên thứ ba lấy token chỉ vì cả app đều biết đường dẫn SharedPreferences/Keychain.

### 21.6. Boundary của SDK bên thứ ba

Không chuyển refresh token cho analytics SDK, map SDK hoặc image processing SDK chỉ để chúng “dễ gọi API”. SDK thật sự cần user auth có protocol riêng, scope riêng và least privilege; API tokens không nên dùng như quyền truy cập toàn hệ thống.

### 21.7. Nếu backend không cấp refresh token

Một số auth flows không dùng refresh token hoặc dùng session cookies/DPoP keys. Hãy lưu **thông tin xác thực thực tế theo giao thức** trong secure store nếu cần, không tạo refresh token giả để khớp kiến trúc bài học. Một session cookie nhạy cảm cần bảo vệ tương đương và xử lý web cookie jar/WebView policy phù hợp.

### 21.8. Nếu app dùng Passkeys

Passkeys thường dùng FIDO/WebAuthn credential flows với hỗ trợ từ OS/platform credential managers. Không lấy passkey private key ra rồi lưu như chuỗi refresh token. Dùng APIs chuyên biệt cho passkey registration/assertion; credential storage và session token tiếp theo là những lớp riêng.

### 21.9. Biometric không chứng minh “người dùng U7”

Face ID/Touch ID/BiometricPrompt có thể xác nhận một người đã được device enrollment cho phép; điều này không luôn chứng minh **đó là account U7 của backend**. Ràng buộc hành động vào active account/session và server-side checks, đặc biệt trên thiết bị được nhiều người dùng.

## 22. Công cụ kiểm thử và phân tầng chứng cứ

### 22.1. Unit test: hợp đồng và lỗi

Với fake CredentialStore, test:

- Save → read trả token đúng account.
- Missing item không giả authenticated.
- Unavailable tạm thời không bị diễn giải thành revoked.
- Logout invalidates generation trước late callback.
- Refresh single-flight không cập nhật stale generation.
- Các lỗi persistence/cancellation không bị nuốt.

**Unit fake không chứng minh Android Keystore/Apple Keychain thực sự bảo vệ bytes trên đĩa.**

### 22.2. Android integration

Chạy instrumentation trên API/device mục tiêu:

1. Generate Keystore AES key.
2. Encrypt/decrypt synthetic token và verify round trip.
3. Re-encrypt nhiều lần, IV không trùng trong test sample.
4. Ciphertext tamper hoặc dùng accountRef khác → GCM authentication failure.
5. Logout xóa slot U7, slot U8 còn (nếu cùng alias).
6. Restart app process, đọc được token còn hợp lệ khi key tồn tại.
7. Auto Backup/restore sang device khác → session recovery đúng policy.

Không dùng thiết bị khách hàng để thay khóa màn, root máy hoặc xóa dữ liệu thật.

### 22.3. iOS integration

Trên simulator/device lab:

1. `SecItemAdd` item test service/account.
2. `SecItemCopyMatching` trả giá trị đã thêm.
3. `SecItemUpdate` refresh T1→T2.
4. `SecItemDelete` xóa chính account, không xóa item khác.
5. Kiểm `WhenUnlocked` vs `AfterFirstUnlock` khi khóa/reboot thiết bị thật phù hợp.
6. Kiểm biometric `userPresence`/`CurrentSet` theo device hỗ trợ.
7. Test signing/access-group entitlement với release-like build.

**Simulator không tái hiện đầy đủ phần cứng biometric, Secure Enclave, reboot/restore và mọi hành vi backup**; ghi NOT_RUN khi thiếu thiết bị thật.

### 22.4. Security test không phải pentest toàn diện

Những tests này kiểm luồng credential của app; chúng không chứng minh bảo mật trước kẻ tấn công có quyền kernel/root, runtime instrumentation, lỗi TLS/back end hoặc social engineering. Đánh giá sâu hơn cần security architecture review, pentest được ủy quyền và threat modeling cập nhật.

### 22.5. Chứng cứ và riêng tư

Dùng token dạng `TEST_SECRET_TOKEN_...` trong test fixtures, kiểm logs không chứa marker đó. Nếu công cụ phát hiện secret trong test output, không vì “token giả” mà bỏ qua issue; cần sửa logging pipeline trước production.

### 22.6. Không lấy screenshot như bằng chứng duy nhất

Một login UI đúng không chứng minh token đã lưu an toàn. Kết hợp:

- SecureStore API result và test readback.
- On-disk ciphertext/backup rules (Android) bằng synthetic data.
- Keychain item policy/entitlement (iOS) từ instrumentation.
- Server refresh/revocation test theo protocol.
- Account isolation/restart/lock states.
- Kiểm logs/crash attachments không lộ marker.

### 22.7. Bằng chứng hardware backing

Nếu sản phẩm bắt buộc hardware-backed, cần test exact device/API, key characteristics/attestation theo tài liệu chính thức; không đánh giá dựa “điện thoại đời mới thì chắc có”. Trên iOS, **Keychain token item** và **Secure Enclave-backed key** phải được phân biệt về chứng cứ.

### 22.8. Test across versions

Chọn device/OS dựa supported minimum/target, key authorization behavior, Keychain accessibility và device restore scenarios. Cập nhật matrix khi nâng Android target SDK, AndroidX libraries, iOS deployment target hoặc signing/entitlements.

## 23. Những sai lầm phổ biến khi bảo vệ thông tin xác thực

**“Android Keystore lưu trực tiếp chuỗi refresh token.”** Không phải cách dùng thông dụng: Keystore quản lý key material; dùng khóa đó để mã hóa token rồi lưu ciphertext trong private app storage.

**“Android KeyChain và iOS Keychain giống hệt.”** Sai. Android KeyChain API thường liên quan danh tính/chứng chỉ, còn iOS Keychain Services hỗ trợ generic password items.

**“Đã lưu vào SharedPreferences private thì không cần encryption.”** App sandbox giảm rủi ro nhưng không thay chính sách bảo vệ bearer credentials, nhất là backup/extraction.

**“Chỉ cần Base64 token là đã mã hóa.”** Không. Base64 là encoding, giải mã được không cần khóa.

**“SHA-256(refreshToken) rồi lưu thay token là dùng được để refresh.”** Không trong giao thức bearer refresh thông thường; hash một chiều không thể đưa trở lại token gốc.

**“Mã hóa AES-ECB là đủ.”** Không. ECB không bảo đảm bảo mật cấu trúc và không có authentication tag.

**“IV GCM cố định cho dễ decrypt.”** Nguy hiểm. Với cùng key, IV/nonce reuse có thể phá bảo mật nghiêm trọng.

**“IV phải là bí mật nên không lưu cùng ciphertext.”** Không. IV thông thường không cần bí mật nhưng phải được sinh đúng và bảo đảm tính duy nhất theo key.

**“Ciphertext bị thay byte vẫn có thể decrypt thành token mới.”** GCM authentication phải phát hiện dữ liệu/tag không hợp lệ; **không bỏ qua verify**.

**“AAD là mật khẩu thứ hai.”** Không. AAD dùng để xác thực ngữ cảnh, không phải bí mật.

**“Đổi accountRef vẫn decrypt được vì key giống nhau.”** Với đúng AAD account binding, ciphertext chuyển slot phải bị từ chối.

**“Key alias đổi tên không ảnh hưởng ciphertext.”** Có thể làm mất key tham chiếu; cần versioned migration.

**“Tạo key mới khi key cũ mất sẽ giải mã được file cũ.”** Không. Ciphertext dùng key khác phải thất bại authentication.

**“Android Keystore key luôn nằm trong StrongBox.”** Không. Phụ thuộc thiết bị/thuật toán/cấu hình.

**“Có TEE nghĩa là app chống được mọi runtime hook.”** Không. Compromised process vẫn có thể yêu cầu key operation và nhìn plaintext đã được app dùng.

**“Không export key đồng nghĩa token không bao giờ vào RAM.”** Không. Token plaintext phải tồn tại ở đâu đó khi dùng để gửi refresh request.

**“Set biometric prompt trong UI đủ bảo vệ key.”** Không nếu key không bị auth-bound, đây chỉ là UI gating.

**“Mọi refresh token nên yêu cầu biometric mỗi lần đọc.”** Có thể khiến background sync không hoạt động; chọn theo threat model.

**“BiometryCurrentSet không bị ảnh hưởng khi user thêm vân tay.”** Sai. Enrollment changes có thể invalidated item.

**“UserPresence chỉ dùng Face ID và không có passcode fallback.”** Không. Quy tắc có thể dùng biometry hoặc passcode tùy OS/device.

**“Background task luôn có thể hiển thị Face ID.”** Không. Background execution không bảo đảm giao diện xác thực tương tác.

**“Keychain WhenUnlocked và AfterFirstUnlock giống nhau.”** Không. Thời điểm có thể đọc khác, ảnh hưởng background.

**“ThisDeviceOnly đồng nghĩa mọi backup sẽ giải mã được trên máy mới.”** Ngược lại, mục này **không migrate sang thiết bị mới**.

**“ThisDeviceOnly tự động bật iCloud Keychain synchronization.”** Không; các policy này không tương thích.

**“Không đặt kSecAttrAccessible nghĩa là Keychain không an toàn.”** Keychain có defaults, nhưng production cần chọn chính sách rõ để tránh lệch nhu cầu.

**“Token Keychain nằm trực tiếp trong Secure Enclave.”** Không thể khẳng định như vậy với generic-password item.

**“Một SecItemDelete chỉ cần kSecClass.”** Có thể match/xóa nhiều items; cần service + account + scope chính xác.

**“Keychain duplicate item nên tạo thêm tên ngẫu nhiên.”** Dễ tạo nhiều stale tokens; xử lý update theo identity hợp lệ.

**“Lỗi errSecInteractionNotAllowed nghĩa là token đã bị revoke.”** Có thể chỉ là thời điểm lock/không được tương tác.

**“Lỗi errSecItemNotFound giống errSecAuthFailed.”** Không. Absent và auth denied có recovery khác nhau.

**“iOS Keychain bảo đảm xóa sạch sau uninstall ở mọi trường hợp.”** Không nên giả; cần test lifecycle và first-install policy.

**“Android encrypted preferences luôn restore được sang máy khác.”** Ciphertext có thể tồn tại nhưng Keystore key không migrate.

**“Chỉ cần bật allowBackup=false là không cần kiểm transfer.”** Không. Rules/OS behaviors khác nhau, cần test restore thật.

**“Đưa Keystore key vào backup để giải mã cho tiện.”** Trái với mục đích hạn chế export; cần login/recovery design.

**“Xóa app data là cách khôi phục mọi credential error.”** Có thể làm mất unsynced drafts; tách auth recovery khỏi data recovery.

**“Token lưu trong Keychain thì server không cần kiểm scope/tenant.”** Không. Bất kỳ client nào cũng có thể bị giả mạo hoặc sửa đổi.

**“JWT signature được client kiểm là đủ phân quyền.”** Server phải tự xác minh theo protocol, không tin client assertion.

**“Gọi API với access token trong URL giúp debug dễ.”** Dễ rò vào logs/history/referrer; dùng header và HTTPS đúng protocol.

**“HTTPS không cần nếu token đã mã hóa khi lưu.”** Cần cả bảo vệ at rest và in transit.

**“Mobile client secret hardcode vẫn bí mật nếu obfuscate.”** Không phải ranh giới bí mật đáng tin của public client.

**“Biometric success nghĩa là backend user U7 đã xác thực.”** Không; device credential và server identity là các khái niệm khác.

**“Refresh T1 hai lần đồng thời luôn hợp lệ.”** Rotation/reuse detection có thể không cho; dùng single-flight và recovery.

**“HTTP timeout nghĩa là server chưa rotate token.”** Không. Có thể response mất sau khi server đã xử lý.

**“Local Keychain update và server rotate là một transaction.”** Không có atomicity tự nhiên giữa hai hệ thống.

**“Token T2 ghi thất bại thì giữ T1 rồi retry mãi.”** T1 có thể đã bị revoke; cần reauth/recovery theo backend.

**“Logout chỉ cần điều hướng UI về login.”** Chưa revoke/xóa/cancel session cũ.

**“Xóa refresh token local làm server revoke ngay.”** Không, nhất là offline.

**“Logout U7 cho phép dùng token U8 để gửi outbox U7.”** Không. Đây là data isolation/security failure.

**“Cancel coroutine bảo đảm server rollback.”** Không. Request có thể đã commit.

**“Session generation không cần nếu đã xóa Keychain item.”** Callback cũ vẫn có thể re-activate phiên nếu không guard.

**“Access token có thể lưu trong Composable @State để tiện render.”** Không cần thiết, tăng exposure.

**“Một HTTP logging interceptor có thể ghi Authorization ở production.”** Đây là secret leakage dù Keychain/Keystore dùng đúng.

**“Hash email trong telemetry là chắc chắn vô danh.”** Có thể vẫn liên kết/đoán ra, cần privacy review.

**“Xóa một String bảo đảm xóa mọi bản plaintext khỏi memory.”** Java/Swift runtime có copies không kiểm soát hết.

**“Đặt token trong build config rồi mã hóa string là đủ.”** Secret chung trong binary vẫn có thể được trích xuất.

**“Một unit test fake PASS chứng minh StrongBox/Keychain lock behavior.”** Không. Cần integration/device test.

**“Simulator là bằng chứng đầy đủ về Secure Enclave.”** Không, simulator khác physical device.

**“Một test encrypt/decrypt roundtrip chứng minh không rò token.”** Chưa kiểm backup, logs, account scoping, runtime và backend.

**“Do token test là giả nên có thể bỏ qua lỗi log secret.”** Test fixture phải bắt được đường rò trước production.

**“Root/jailbreak detection bảo đảm không bị compromise.”** Chỉ là risk signal; không có cam kết tuyệt đối.

**“Nếu key không hardware-backed, phải lưu plaintext cho tương thích.”** Sai. Xem policy fallback bảo mật hoặc chặn chức năng phù hợp.

**“Đổi SDK/OS không ảnh hưởng Keychain/Keystore.”** Authorization, backup, background và API availability có thể thay.

**“Một item Keychain có thể chia sẻ sang app khác chỉ bằng cùng service name.”** Không; access groups và entitlements kiểm quyền.

**“Bỏ audit logging là tối ưu bảo mật vì không còn dấu vết.”** Cần logs không nhạy cảm để phát hiện/revoke sự cố; không log token.

**“Không có sự cố trong 1 thiết bị test nghĩa là bảo mật mọi thiết bị.”** Chưa đủ device/OS/backup/account coverage.

### 23.1. Ba câu hỏi cốt lõi

Trước khi đánh PASS, hỏi:

1. **Secret nằm ở đâu, ai có quyền đọc, điều kiện nào cho phép và có bản sao nào khác không?**
2. **Khi logout, đổi máy, khóa thiết bị hoặc lỗi token rotation, app có hành vi an toàn và giữ đúng dữ liệu không?**
3. **Server có thực sự kiểm identity, scope và owner, hay toàn bộ an toàn đang dựa vào client?**

## 24. Checklist triển khai và review bảo mật

### 24.1. Quy trình 20 bước

1. Phân loại credentials và mục tiêu/đối thủ.
2. Xác định cần persistence hay có thể chỉ dùng RAM.
3. Quy định access/refresh token lifetime, scopes, rotation/revocation với backend.
4. Chọn Android Keystore AES-GCM hoặc iOS Keychain policy phù hợp.
5. Chọn alias/service/account/environment namespace rõ ràng.
6. Tránh secret hardcode/backup/logging/analytics/UI states.
7. Android: generate key đúng use policy, xác nhận IV GCM không reuse.
8. Android: serialize authenticated envelope, AAD theo account.
9. Android: configure backup exclusions và restore recovery.
10. iOS: chọn accessibility và synchronizable policy có chủ đích.
11. iOS: implement SecItemAdd/CopyMatching/Update/Delete và OSStatus handling.
12. Thiết kế biometric/user presence chỉ khi cần trong foreground.
13. Thiết kế typed credential errors và reauth/retry behavior.
14. Đưa quyền đọc secret vào SessionManager thay vì UI/worker.
15. Implement refresh single-flight và session generation.
16. Thiết kế logout/server revoke/account switch an toàn.
17. Giữ data offline/outbox partition độc lập với token lifecycle.
18. Chạy unit + platform integration/device/restore tests.
19. Review logs, network headers, backup và third-party SDKs.
20. Quan sát rollout, có quy trình xử lý lộ token và key migration.

### 24.2. Checklist Android

- [ ] API level hỗ trợ AES-GCM Keystore và key spec.
- [ ] `AndroidKeyStore` key không export ra app data.
- [ ] Khóa chỉ cho `PURPOSE_ENCRYPT/DECRYPT` đúng nhu cầu.
- [ ] IV mới cho mỗi GCM encryption với cùng key.
- [ ] Ciphertext có authentication tag và schema version.
- [ ] Account/issuer context được ràng buộc qua AAD/slot.
- [ ] Read không tự tạo key khi decrypt ciphertext cũ.
- [ ] `AEADBadTagException`/missing key/invalidated được phân biệt.
- [ ] Không có plaintext token trong Preferences/DataStore/Room.
- [ ] Backup/data extraction rules và device transfer đã kiểm.
- [ ] Không dùng StrongBox giả định cho mọi model.
- [ ] Key auth-bound chỉ dùng khi user presence thực sự cần.
- [ ] Keystore operations không block UI/main thread.
- [ ] Key alias migration có quy trình và recovery.
- [ ] Test API/OS/device matrix cho key/lock states.

### 24.3. Checklist iOS

- [ ] Generic password item dùng đúng `kSecClass`.
- [ ] `service` phân biệt app/environment/credential purpose.
- [ ] `account` là opaque identifier không phải plaintext token.
- [ ] `kSecAttrAccessible` phù hợp foreground/background.
- [ ] `ThisDeviceOnly` dùng có chủ đích, không giả migrate.
- [ ] `kSecAttrSynchronizable` không conflict accessibility policy.
- [ ] `kSecAttrAccessControl` không xung đột `kSecAttrAccessible`.
- [ ] Biometric CurrentSet/UserPresence khác nhau được giải thích.
- [ ] OSStatus absent/unavailable/auth/entitlement được phân biệt.
- [ ] `SecItemUpdate` dùng query đúng identity.
- [ ] `SecItemDelete` không xóa nhầm U8/access group.
- [ ] Signatures/entitlements Keychain Sharing được kiểm.
- [ ] Reinstall/backup/reboot-first-unlock được thử khi có device.
- [ ] Không bảo đảm mọi generic password nằm trong Secure Enclave.
- [ ] XCUITest/fake không thay physical device access-control tests.

### 24.4. Checklist auth/session/backend

- [ ] Token access/refresh không bị nhầm chức năng và lifetime.
- [ ] Refresh single-flight cho cùng session generation.
- [ ] Stale callback sau logout không ghi lại credentials.
- [ ] Persist T2 trước công bố trạng thái bền vững.
- [ ] Refresh timeout có recovery protocol, không retry vô hạn.
- [ ] `invalid_grant` chuyển reauth thay vì vòng lặp.
- [ ] Logout dừng client requests cũ và xóa local credential được kiểm.
- [ ] Server revocation có kết quả thật và trạng thái offline rõ.
- [ ] Account U7/U8 cô lập ở UI, cache, file và outbox.
- [ ] Server kiểm issuer, audience, scope, tenant/resource ownership.
- [ ] HTTPS/certificate validation không bị tắt trong release.
- [ ] Không forward token tới third-party origin/redirect.
- [ ] Không có client secret chung được hardcode vào binary.

### 24.5. Checklist privacy và recovery

- [ ] Không token trong logs, analytics, crash reports hoặc screenshots.
- [ ] Debug HTTP logger redacts Authorization/cookies/redirect params.
- [ ] Backup/restore test không để credential không giải mã được gây crash loop.
- [ ] Android Keystore lost → reauth, không sinh key mới để decrypt cũ.
- [ ] iOS ThisDeviceOnly restore → reauth, không giả item đã migrate.
- [ ] Lock-before-first-unlock → retry after unlock, không tự xóa item.
- [ ] Changing biometric/passcode có recovery flow an toàn.
- [ ] Offline drafts không bị xóa tùy tiện do auth failure.
- [ ] Secure-store migrations xóa legacy plaintext đúng policy.
- [ ] Artifacts test dùng synthetic secrets và quyền truy cập hạn chế.

### 24.6. Exit criteria

~~~text
Storage:
  Android key stays in Keystore; ciphertext authenticated.
  iOS secret uses Keychain item with intentional accessibility.
Isolation:
  Account, environment, and credential purpose never mixed.
Lifecycle:
  Login, refresh, logout, reboot, restore and invalidation recover.
Backend:
  Tokens scoped and revocable; authorization enforced by server.
Privacy:
  No plaintext secret in logs, UI state, backups or third-party SDKs.
Verification:
  Unit + platform integration + device tests; NOT_RUN reported.
Honesty:
  Hardware/simulator/compromised-device limitations documented.
~~~

## 25. Ma trận 80 ca kiểm thử bảo vệ thông tin xác thực

Các hàng dưới đây là **test specifications**, chưa phải kết quả chạy. Mỗi ca cần ghi **platform, OS/API, build, device, account fixture, secure-store policy, precondition, steps, expected/actual, sanitized evidence và PASS/FAIL/NOT_RUN/BLOCKED**. Các ca yêu cầu thiết bị/sinh trắc/restore không được đánh PASS chỉ vì unit test fake đã đạt.

### 25.1. Đe dọa và phân vùng credential (SEC-01 đến SEC-12)

| ID | Given–When | Điều kiện PASS |
| --- | --- | --- |
| SEC-01 | Login U7 rồi inspect app preferences | Không có refresh token plaintext |
| SEC-02 | Lưu access token ngắn hạn | Không ghi dư vào UI state/log/Room |
| SEC-03 | Credential slot U7 và U8 tồn tại | Đọc U7 không trả U8 |
| SEC-04 | Cùng accountRef staging/prod | Service/issuer namespace không lẫn |
| SEC-05 | Token marker synthetic trong API client | HTTP logger không chứa marker |
| SEC-06 | Crash report khi refresh lỗi | Không chứa token, cookie hoặc Authorization |
| SEC-07 | Analytics login event | Không có token/personal secret trong fields |
| SEC-08 | Token trong URL/redirect ngoài | Request bị chặn hoặc xử lý theo protocol an toàn |
| SEC-09 | Local accountRef là email thô | Test phát hiện và đề xuất opaque identifier |
| SEC-10 | Thử dùng token U7 fetch tài nguyên U8 | Backend từ chối đúng authorization |
| SEC-11 | App bị kill lúc Active | Khi restore không render Active nếu token server invalid |
| SEC-12 | Screenshot/debug UI mở | Không có plaintext credential hiện ra |

### 25.2. Android Keystore và AES-GCM (SEC-13 đến SEC-24)

| ID | Given–When | Điều kiện PASS |
| --- | --- | --- |
| SEC-13 | API 23+ generate AES key | Key có alias đúng, operations đúng purpose |
| SEC-14 | Encrypt synthetic refresh token | Ciphertext không bằng plaintext |
| SEC-15 | Encrypt/decrypt cùng account | Round-trip nguyên value |
| SEC-16 | Encrypt hai lần cùng key/token | Mỗi operation có IV riêng trong test và ciphertext hợp lệ |
| SEC-17 | Sửa một byte ciphertext | Authentication failure, không trả token |
| SEC-18 | Sửa GCM tag | Decrypt fail closed |
| SEC-19 | Thay AAD account U7 thành U8 | Decrypt fail closed |
| SEC-20 | Envelope version không hỗ trợ | Parser từ chối có kiểm soát |
| SEC-21 | Envelope IV length/tag truncated | Không crash loop/không trả secret |
| SEC-22 | Encrypted blob tồn tại, Keystore key mất | Phân loại MissingKey, yêu cầu reauth |
| SEC-23 | Ciphertext ở SharedPreferences | Plaintext không nằm ở file app |
| SEC-24 | Encryption key creation concurrent | Có một owner/khóa hợp lệ, không race mất dữ liệu |

### 25.3. Android backup, key auth và hardware (SEC-25 đến SEC-36)

| ID | Given–When | Điều kiện PASS |
| --- | --- | --- |
| SEC-25 | Auto Backup cloud trên API phù hợp | Encrypted credential file excluded theo policy |
| SEC-26 | Device-to-device transfer | Credential không restore thành phiên sai |
| SEC-27 | Android 11 backup rules | Format cũ được kiểm trên target |
| SEC-28 | Android 12+ extraction rules | Cloud/transfer exclusions đúng file |
| SEC-29 | Auth-bound key, chưa xác thực | UserNotAuthenticated được xử lý đúng |
| SEC-30 | Auth per-use BiometricPrompt | Crypto operation chỉ thành công sau authorization đúng |
| SEC-31 | User hủy biometric prompt | Không dùng plaintext fallback, không xóa draft |
| SEC-32 | Secure lock bị xóa, key invalid | Reauth, không crash |
| SEC-33 | Enrollment biometric thay đổi | Kết quả phù hợp key policy trên OS thiết bị |
| SEC-34 | StrongBox không có | Đúng fallback/fail policy, không tự ghi plaintext |
| SEC-35 | App cố export raw Keystore key | Không làm được theo key API; không tạo export backup |
| SEC-36 | Device API thấp/unsupported algorithm | Typed failure, không silently downgrade security |

### 25.4. iOS Keychain basic operations (SEC-37 đến SEC-48)

| ID | Given–When | Điều kiện PASS |
| --- | --- | --- |
| SEC-37 | SecItemAdd U7 generic password | Save thành công, policy đúng |
| SEC-38 | SecItemCopyMatching U7 | Read đúng token synthetic |
| SEC-39 | SecItemAdd cùng service/account lần nữa | Xử lý duplicate bằng update, không tạo orphan |
| SEC-40 | SecItemUpdate T1→T2 | Read trả T2, không T1 |
| SEC-41 | SecItemDelete U7 | U7 absent, U8 vẫn còn |
| SEC-42 | Read service sai environment | Không trả token production |
| SEC-43 | Read item không tồn tại | NotFound riêng, không coi auth failure |
| SEC-44 | Locked device, WhenUnlocked item | Không đọc secret trái policy |
| SEC-45 | AfterFirstUnlock, reboot chưa unlock | TemporarilyUnavailable/retry, không tự delete |
| SEC-46 | Restore ThisDeviceOnly sang máy khác | Không migrate, re-login flow đúng |
| SEC-47 | Kích synchronizable cho ThisDeviceOnly | Cấu hình bị chặn/review, không dùng policy mâu thuẫn |
| SEC-48 | App thiếu Keychain Sharing entitlement | Lỗi được phân loại, không bypass access group |

### 25.5. Biometric, passcode và UI (SEC-49 đến SEC-60)

| ID | Given–When | Điều kiện PASS |
| --- | --- | --- |
| SEC-49 | iOS userPresence item | Access chỉ sau biometry/passcode phù hợp |
| SEC-50 | iOS biometryCurrentSet, re-enroll | Invalidated item có recovery |
| SEC-51 | iOS passcode bị gỡ, passcode-required item | Không restore sai item; login lại |
| SEC-52 | iOS user cancel Face ID | UI không vòng lặp hoặc clear toàn dữ liệu |
| SEC-53 | iOS biometric lockout | Fallback theo policy, không hạ xuống plaintext |
| SEC-54 | App background khi biometric đang mở | Không update stale screen/session |
| SEC-55 | UserPresence item bị đọc bởi background worker | Không cố prompt khi không có foreground UI |
| SEC-56 | Android auth-bound key vs non-auth-bound key | Policy được test riêng, không giả hành vi như nhau |
| SEC-57 | API 30+ auth timeout=0 | Auth per operation đúng hoặc typed failure |
| SEC-58 | Password/biometric policy đổi | Không làm mất unsynced drafts không liên quan |
| SEC-59 | Biometric success rồi logout đồng thời | Late callback không tái kích hoạt U7 |
| SEC-60 | UI hiển thị session state | Không render token plaintext |

### 25.6. Token rotation, logout và dữ liệu ngoại tuyến (SEC-61 đến SEC-72)

| ID | Given–When | Điều kiện PASS |
| --- | --- | --- |
| SEC-61 | 5 HTTP requests cần refresh cùng lúc | Single-flight, không tự gửi 5 refresh T1 |
| SEC-62 | Backend rotate T1→T2 | T2 persist trước khi publish phiên bền |
| SEC-63 | Backend rotate xong, app crash trước persist | Recovery/re-login theo hợp đồng, không dùng T1 vô hạn |
| SEC-64 | Refresh request timeout sau server rotate | Không retry mù gây reuse/invalid family |
| SEC-65 | `invalid_grant` từ server | ReauthRequired, không retry storm |
| SEC-66 | Logout U7 trong lúc refresh pending | Generation guard từ chối callback cũ |
| SEC-67 | U8 login ngay sau U7 logout | HTTP headers/cache/outbox không dùng U7 |
| SEC-68 | Logout offline | Token local xử lý đúng, không nói server đã revoke |
| SEC-69 | Server revoke thành công | Client dừng sử dụng token/session cũ |
| SEC-70 | U7 có 200 pending offline records | Không tự xóa khi secure-store read fail |
| SEC-71 | Background sync khi token unavailable | Queue chờ/re-auth, không tự dùng token tài khoản khác |
| SEC-72 | Re-login U7, token mới hợp lệ | Có thể tiếp tục sync U7 theo policy, không trùng thao tác |

### 25.7. Nâng cấp, incident và kiểm chứng (SEC-73 đến SEC-80)

| ID | Given–When | Điều kiện PASS |
| --- | --- | --- |
| SEC-73 | Nâng app từ plaintext prefs | Secure migration, verify rồi loại plaintext cũ |
| SEC-74 | Đổi Android key alias v1→v2 | Migration/re-auth không phá draft offline |
| SEC-75 | iOS reinstall với Keychain item còn | First-install policy không tự login sai |
| SEC-76 | Android device restore có ciphertext mất key | Login lại an toàn, không crash loop |
| SEC-77 | Token marker trong third-party crash SDK | Detector phát hiện rò và block release |
| SEC-78 | Test code chỉ dùng fake secure store | Ghi hardware/device integration NOT_RUN |
| SEC-79 | OS update thay auth/key behavior | Regression matrix kiểm lại và ghi scope |
| SEC-80 | Security review trước release | Có threat model, evidence, recovery, privacy và known limitations |

### 25.8. Case Given–When–Then mẫu

~~~text
ID: SEC-19
Platform: Android API 34 (synthetic fixture)
Given:
  AndroidKeyStore alias inspection.refresh.aes.v1 exists.
  Encrypted envelope saved for opaque-U7 with AAD:
    inspection.refresh|v1|account=opaque-U7
When:
  Ciphertext is moved into opaque-U8 slot for testing,
  and decrypt is called with accountRef=opaque-U8.
Then:
  GCM authentication fails (no valid refresh token returned).
  App does not authenticate as U8 or erase U7 drafts.
  Error is logged only as a sanitized reason code.
Evidence:
  Instrumentation test result, API/build,
  no raw token in logs.
Status:
  NOT_RUN until actually executed on a device.
~~~

### 25.9. Phân biệt các loại PASS

**Logic PASS:** SessionManager gọi đúng interface fake. **Platform PASS:** Android Keystore/iOS Keychain thực sự lưu/đọc và xử lý lỗi theo OS. **Security architecture PASS:** threat model, logging, backup, server revocation và account isolation đã được kiểm trong phạm vi nêu rõ. **Không dùng một loại PASS thay cho các loại khác.**

### 25.10. Chứng cứ và giới hạn môi trường

Một test `encrypt → decrypt` trên Android emulator không chứng minh key là StrongBox-backed. Một XCUITest `SecItemAdd` trên simulator không chứng minh Face ID enrollment hay ThisDeviceOnly restore behavior trên iPhone. Ghi **NOT_RUN/BLOCKED** cho kiểm thử không thực hiện được và nêu chính xác thiết bị/OS đang thiếu.

## 26. Bài tập thực hành độc lập

**Quy ước:** 20 bài tập sau đây là các tình huống **độc lập**, sử dụng tài khoản/tên miền/token giả lập được nêu trong từng đề. Không giả định tokens có hiệu lực thực, không đưa secret thật vào bài hoặc log. Hãy trả lời theo cấu trúc: **tài sản/rủi ro → cơ chế nền tảng → lỗi hiện tại → thiết kế sửa → phép thử và giới hạn**.

### Bài tập 1 — Chọn nơi lưu access và refresh token

App Field Inspection cần user tiếp tục đăng nhập sau process death và đồng bộ nền. Backend cấp access token sống 15 phút và refresh token có rotation. Hãy đề xuất nơi lưu cho từng token trên Android và iOS, tại sao không dùng `UserDefaults` hoặc `SharedPreferences` plaintext, và phân biệt hai nhu cầu foreground/worker.

### Bài tập 2 — Android Keystore và KeyChain khác nhau

Một thành viên viết: “Trên Android, gọi `KeyChain.getPrivateKey` để lưu refresh token dạng String, giống iOS Keychain.” Phát biểu sai ở đâu? Đề xuất giải pháp native Android đúng chức năng và nêu trường hợp thực sự cần Android KeyChain API.

### Bài tập 3 — AES-GCM IV cố định

Một helper Android dùng khóa Keystore AES-256-GCM nhưng luôn truyền `ByteArray(12) { 0 }` làm IV cho mọi lần encrypt. Giải thích rủi ro, cách tạo/lưu IV, sự khác nhau giữa **IV phải duy nhất** và **IV phải bí mật**. Viết tiêu chí test trên fixture.

### Bài tập 4 — Đổi ciphertext sang slot tài khoản khác

Ciphertext C được mã hóa với AES-GCM key alias `inspection.refresh.aes.v1` và AAD `account=opaque-U7`. Một bug copy C sang slot của U8, decrypt với AAD `account=opaque-U8`. Expected là gì? Điều kiện nào giúp phát hiện việc hoán đổi và tại sao vẫn cần server authZ?

### Bài tập 5 — Restore Android nhưng không có key

Auto Backup phục hồi `inspection_sealed_credentials_v1.xml` lên điện thoại mới, nhưng AndroidKeyStore alias không tồn tại. App gọi create-key rồi decrypt, sau đó crash liên tục vì tag fail. Nêu root cause, sửa trong read path, backup policy và behavior phục hồi cho người dùng.

### Bài tập 6 — StrongBox không được hỗ trợ

Chính sách ứng dụng thử yêu cầu StrongBox cho một loại private signing key, nhưng một thiết bị Android không có StrongBox. Developer đề nghị fallback xuống key trong preferences plaintext. Hãy đánh giá và đề xuất xử lý theo threat model; có thể tùy tiện áp cùng yêu cầu cho refresh token background không?

### Bài tập 7 — iOS chọn accessibility đúng nhu cầu

Một iPhone app cần đọc refresh token để đồng bộ nền **sau người dùng đã unlock ít nhất một lần kể từ reboot**, nhưng không muốn item chuyển sang máy mới. Chọn một `kSecAttrAccessible` phù hợp; mô tả hành vi trước first unlock và liệu userPresence có nên bật cho item này.

### Bài tập 8 — Keychain GenericPassword CRUD

App lưu `service=com.example.auth.refresh.prod`, `account=opaque-U7`; có `T1` đang lưu. Server rotate sang `T2`. Hãy nêu query dùng cho `SecItemUpdate` và `SecItemCopyMatching`, cách xử lý `errSecDuplicateItem` và điều kiện nào có thể khiến query xóa nhầm cả U8.

### Bài tập 9 — Face ID CurrentSet invalidation

Một app dùng `SecAccessControl` với `biometryCurrentSet` cho mục phê duyệt giao dịch. User re-enroll Face ID và item không đọc được. Đây có phải “Keychain bị hỏng” không? Nêu chính sách recovery và test trên simulator so với thiết bị thật.

### Bài tập 10 — BiometricPrompt nhưng key không auth-bound

Android app hiển thị BiometricPrompt rồi đọc ciphertext bằng AES key cấu hình `setUserAuthenticationRequired(false)`. Product tuyên bố “chỉ Face ID/vân tay mới giải mã được token”. Phát biểu sai ở đâu, cần đổi thiết kế nào và background sync bị ảnh hưởng ra sao?

### Bài tập 11 — Refresh hai lần cùng token

Năm API requests đồng thời nhận 401 và cùng dùng refresh token `T1`. Backend cấp T2 cho request đầu, coi việc T1 được dùng lại là nguy cơ. Thiết kế single-flight và typed errors; nêu điều gì phải được serialize và vì sao chỉ dùng Keychain update không giải quyết.

### Bài tập 12 — Crash giữa server rotation và local persist

Server đã trả access A2 + refresh T2 và vô hiệu hóa T1, nhưng process chết trước khi T2 lưu vào Keychain. Khi restart, T1 vẫn ở Keychain. App có thể “retry bình thường” không? Cần hợp đồng backend/recovery nào và cách test process kill theo bốn mốc.

### Bài tập 13 — Logout offline

User U7 nhấn Logout khi không có mạng. App xóa token local, nhưng thông báo “Đã thu hồi quyền trên mọi thiết bị”. Nêu điểm sai và giải thích chính sách server revocation có thể áp dụng khi offline. 200 phiếu offline U7 nên được xử lý thế nào nếu chưa có yêu cầu xóa dữ liệu?

### Bài tập 14 — Đổi tài khoản với callback đến muộn

~~~text
t0: Active U7, sessionGeneration=41.
t1: Refresh U7 gửi request.
t2: Logout U7, login U8 -> generation=43.
t3: Refresh U7 trả T2 muộn.
~~~

Hãy nêu điều kiện để không cài T2 vào phiên hiện tại, cần test ở SessionManager, HTTP interceptor và outbox ra sao. Chỉ `SecItemDelete(U7)` có đủ không?

### Bài tập 15 — iOS Keychain xóa quá rộng

Một helper logout gọi:

~~~swift
SecItemDelete([
    kSecClass as String: kSecClassGenericPassword
] as CFDictionary)
~~~

App có U7 và U8 ở cùng service, cùng access group. Nêu rủi ro; viết những thuộc tính cần có trong query để chỉ xóa refresh token U7 mà không làm ảnh hưởng U8 và các secret khác.

### Bài tập 16 — HTTP logger rò token

Android Keystore đã encrypt refresh token đúng, nhưng OkHttp logging interceptor chạy production ghi toàn bộ `Authorization: Bearer ...` vào analytics crash logs. Bảo vệ at rest đã đủ chưa? Đề xuất fix trước release và cách test bằng synthetic marker không dùng token thật.

### Bài tập 17 — Biometric enrollment và Keychain policy

So sánh `kSecAttrAccessibleWhenUnlockedThisDeviceOnly`, `kSecAttrAccessibleAfterFirstUnlockThisDeviceOnly` và `kSecAttrAccessibleWhenPasscodeSetThisDeviceOnly` cho ba nhu cầu: chỉ foreground, background sau first unlock và key cần passcode. Nêu hậu quả khi user gỡ passcode.

### Bài tập 18 — Key alias migration

Build Android 1.9.0 đổi key alias từ `inspection.refresh.aes.v1` thành `inspection.refresh.aes.v2` và ciphertext vẫn lưu từ v1. Sau update, đọc token fail. Đề xuất migration/re-auth strategy, điều kiện để xóa v1 và tests phải chạy trên upgrade path.

### Bài tập 19 — Secure storage và server authZ

Ứng dụng dùng Keychain đúng, nhưng backend chấp nhận request của token U7 đến `/users/U8/inspections/INSP-0204` mà không kiểm owner. Phân loại severity/nguồn lỗi và xây các tests cả client và server. Có thể fix chỉ bằng AAD U7/U8 trong local storage không?

### Bài tập 20 — Thiết kế bộ kiểm thử release

Lập **ít nhất 14 ca Given–When–Then**, đủ:

1. Android Keystore generate/encrypt/decrypt/AAD/tamper.
2. Android backup/restore, key missing, StrongBox/API limits.
3. iOS Keychain add/read/update/delete, item identity.
4. WhenUnlocked/AfterFirstUnlock/ThisDeviceOnly và biometric.
5. Refresh rotation, retry timeout, single-flight.
6. Logout offline và remote revocation.
7. Multi-account U7/U8, pending offline outbox.
8. Secret scanning trong logs/backup/analytics.
9. Device/simulator differences, missing test evidence.

Với mỗi ca, ghi **platform, OS/build, fixture synthetic, policy, expected/actual, test tier, privacy-safe evidence và status**. Không điền PASS khi chỉ có code hoặc test chưa chạy.

## 27. Gợi ý đáp án và tiêu chí tự đối chiếu

<details>
<summary>Mở đáp án 20 bài tập</summary>

**Bài 1 — Nơi lưu token.** Access token sống 15 phút có thể giữ trong RAM của SessionManager khi phù hợp; refresh token cần sống qua process death thì Android lưu **AES-GCM ciphertext trong private storage, khóa AES ở AndroidKeyStore**, iOS lưu **Keychain generic-password item** với chính sách access phù hợp background. Không đặt refresh token plaintext trong Preferences/UserDefaults/Room. Worker gọi qua SessionManager và chỉ khi chính sách khóa/OS cho phép. Nếu app không cần phiên bền, có thể không lưu refresh token.

**Bài 2 — KeyStore vs KeyChain.** Android `KeyChain.getPrivateKey` liên quan key identity/chứng chỉ đã được quản lý và cho phép app truy cập, không phải API cất một String OAuth refresh token. Với token, dùng Keystore AES key để encrypt và private app storage cho ciphertext; Android KeyChain phù hợp client certificate/mTLS hoặc key identity theo flow hệ thống. Cần test OS/permission/alias.

**Bài 3 — IV GCM.** Dùng IV toàn số 0 với cùng key nhiều lần phá yêu cầu nonce uniqueness của GCM; có thể làm lộ quan hệ/plaintext và gây rủi ro xác thực nghiêm trọng. Để cipher sinh IV mới mỗi operation, lưu cùng ciphertext và tag trong envelope; IV **không cần giữ bí mật**, nhưng phải duy nhất theo key. Test encrypt synthetic token nhiều lần, inspect IV không trùng trong sample, decrypt đúng và reject tampering; sample test không chứng minh tuyệt đối mọi IV tương lai.

**Bài 4 — AAD account.** Với AAD khác, `Cipher.doFinal` phải thất bại authentication, không trả token cho U8. Dùng AAD nhất quán trên encrypt/decrypt và validate accountRef. Backend vẫn phải kiểm token owner/tenant; AAD chỉ bảo vệ không tráo local ciphertext giữa slots, không kiểm quyền API.

**Bài 5 — Android restore.** Keystore key không được backup theo cách app có thể dùng trên thiết bị mới; ciphertext restore nhưng không key → không decrypt. Read path **chỉ load existing key**, không generate mới để decrypt; MissingKey → re-login. Cấu hình backup exclusions cho encrypted credential, kiểm cloud/device transfer và Android 11/12+ rules. Không xóa 200 drafts U7 nếu policy yêu cầu giữ; nhưng cũng không dùng account khác để sync.

**Bài 6 — StrongBox.** Plaintext prefs là fallback không an toàn. Nếu StrongBox là **hard requirement**, báo UnsupportedSecurityPolicy và vô hiệu tính năng cần khóa đó với hướng dẫn rõ. Nếu policy cho phép TEE/software-backed key, cần explicit security review/fallback, không downgrade âm thầm. Refresh token background có risk profile khác private signing key; không áp một chính sách cho mọi asset theo tên.

**Bài 7 — Background iOS.** Chọn `kSecAttrAccessibleAfterFirstUnlockThisDeviceOnly`, `kSecAttrSynchronizable=false`. Sau reboot trước unlock đầu item chưa accessible; worker chờ/reschedule. Không dùng `userPresence` cho token nền không tương tác nếu nhu cầu đòi sync tự động, vì có thể không có foreground prompt. Không giả BGTask luôn chạy ngay khi keychain readable.

**Bài 8 — Keychain CRUD.** Identity query gồm `kSecClassGenericPassword` + `kSecAttrService="com.example.auth.refresh.prod"` + `kSecAttrAccount="opaque-U7"` và synchronizable/access group đúng policy. `SecItemUpdate` đổi `kSecValueData` T2; `SecItemCopyMatching` thêm `kSecReturnData=true`. Nếu `SecItemAdd` duplicate thì update cùng identity. Query xóa chỉ có `kSecClass` hoặc service không phân account có thể xóa U8; test U7 deletion leaves U8.

**Bài 9 — CurrentSet.** Invalidation khi biometric enrollment thay đổi là **behavior chính sách dự kiến**. Yêu cầu login lại hoặc re-provision item sau user verification hợp lệ; không fallback plaintext. Simulator cho unit/API smoke; **physical iPhone** có enrollment thực để kiểm Face ID/Touch ID, lockout, passcode, item availability. Ghi NOT_RUN nếu chưa test hardware.

**Bài 10 — BiometricPrompt.** Key không auth-bound vẫn có thể được mã app dùng sau khi qua được UI check hoặc từ code path khác, nên không thể khẳng định cryptography chỉ cho phép biometric. Với tác vụ nhạy cảm, dùng `setUserAuthenticationRequired(true)`, `setUserAuthenticationParameters`/CryptoObject đúng API và server step-up nếu cần. Refresh token cho background cần store/key policy khác, hoặc điều chỉnh yêu cầu sync; không âm thầm giữ bản plaintext song song.

**Bài 11 — Single-flight.** Năm callers cùng generation phải chờ **một refresh operation**. Khi response T2 về, SessionManager lưu T2, công bố access token mới rồi resume waiters; lỗi permanent chuyển reauth. Mutex/actor/singleflight owner xử lý chuỗi refresh **theo session**. Keychain update đơn lẻ không điều phối network requests và không chống token-family reuse detection.

**Bài 12 — Crash giữa rotation.** T1 có thể đã bị vô hiệu; retry T1 có nguy cơ bị coi reuse. Cần server hỗ trợ recovery, idempotent rotation/grace hoặc re-authentication theo protocol. Test kill trước request, sau T2 response trước local persist, sau local persist trước publish và sau publish; xác minh token family/server state, không chấp nhận “không crash” làm đủ evidence.

**Bài 13 — Logout offline.** Xóa token local không đồng nghĩa backend đã revoke trên tất cả thiết bị. UI chỉ được tuyên bố logout local hoàn tất, trạng thái remote revoke chỉ khi được xác nhận; backend có thể tiếp tục chấp nhận token tới expiry/revocation. 200 phiếu U7 nên giữ theo chính sách dữ liệu, cô lập với U8 và chỉ sync khi U7 reauth; không xoá mặc định khi chỉ đăng xuất.

**Bài 14 — Late refresh.** Trước khi persist T2/activate phiên, kiểm `generation==41` còn hiện hành và account U7 còn active. Vì hiện tại U8/generation 43, bỏ response cũ và không reauth U7. HTTP interceptor phải lấy token từ session hiện tại chứ không giữ singleton stale header; outbox U7 không sync bằng U8. `SecItemDelete` không xử lý response đang trên mạng, nên **không đủ**.

**Bài 15 — Xóa Keychain quá rộng.** Query chỉ có class có thể match nhiều items, xóa U7/U8. Cần `kSecClassGenericPassword`, `kSecAttrService` cho refresh/prod, `kSecAttrAccount=opaque-U7`, access group/synchronizable parameters nếu policy dùng; không bao gồm `kSecReturnData` trong delete query. Test U7 absent, U8 và các service khác còn.

**Bài 16 — Log leak.** Keystore bảo vệ **at rest**, không bảo vệ secret đã được HTTP client gửi qua header hay log. Loại/redact `Authorization`, cookies, token response bodies, query strings nhạy cảm; giới hạn HTTP logger trong production, review crash/analytics SDK. Dùng marker `TEST_SECRET_TOKEN_123`, kiểm tất cả artifacts không chứa marker và server vẫn nhận request hợp lệ; nếu lộ token thật, áp quy trình revoke/rotate/incident.

**Bài 17 — Accessibility classes.** Foreground-only: `WhenUnlockedThisDeviceOnly`. Background sau first unlock: `AfterFirstUnlockThisDeviceOnly`. Yêu cầu device passcode: `WhenPasscodeSetThisDeviceOnly`, accessible chỉ khi unlocked; item có thể bị xóa nếu passcode bị gỡ. Tất cả ThisDeviceOnly không migrate sang thiết bị khác. Với yêu cầu biometric còn cần `SecAccessControl`, không tự được kích hoạt chỉ bằng class.

**Bài 18 — Key alias migration.** Cần kiểm alias v1 còn, lấy key v1 và decrypt blob v1, sau đó dùng key v2 mã hóa lại với envelope version/AAD được thiết kế, persist atomically/verify readback, **chỉ xóa v1 và old blob sau khi xác nhận bản mới hợp lệ**. Nếu v1 đã mất, yêu cầu re-login, không generate key v1 khác để decrypt. Test upgrade app trên DB/preferences có sẵn, process death ở từng migration phase, restore, U7/U8 và outbox. Không xóa drafts do token lỗi.

**Bài 19 — Server authorization.** Đây là **lỗi backend authorization nghiêm trọng** có thể gây lộ dữ liệu xuyên tài khoản. Client Keychain/AAD chỉ cô lập local storage, không thay backend scope/tenant checks. Test server: token U7 requests resource U8 → 403/404 theo policy, không trả dữ liệu; test forged client direct API, U7→U8 account switch, cache/outbox partition. Mitigate và điều tra sự cố theo security incident workflow, không chỉ sửa UI.

**Bài 20 — Test plan.** Ví dụ 16 cases: (1) Keystore generate, (2) GCM roundtrip, (3) tamper/IV, (4) account AAD, (5) Android backup/restore, (6) missing key/StrongBox, (7) Keychain save/read, (8) update/delete U7 vs U8, (9) iOS WhenUnlocked/AfterFirstUnlock, (10) ThisDeviceOnly migrate, (11) biometric cancel/enrollment, (12) concurrent rotation, (13) crash refresh-then-persist, (14) offline logout/revocation, (15) outbox U7 isolation, (16) token scan in logs/crash artifacts. Mỗi ca phải có **platform/build/OS, fixtures, real/fake tier, expected/actual/evidence và status**. Test chưa chạy chỉ được ghi NOT_RUN/BLOCKED.

</details>

## 28. Bảng quyết định áp dụng cho ứng dụng thực tế

### 28.1. Chọn cơ chế theo nghiệp vụ

| Câu hỏi | Android | iOS | Hệ quả phải kiểm |
| --- | --- | --- | --- |
| Cần giữ refresh token qua restart? | Keystore AES key + encrypted envelope | Keychain generic password | Recovery, revocation |
| Chỉ cần access token trong phiên? | RAM SessionManager | RAM SessionManager | Xóa khi logout |
| Cần background refresh? | Không auth-bound trong mẫu, worker qua owner | AfterFirstUnlock policy khi thích hợp | Chờ OS/unlock |
| Cần xác nhận user mỗi lần ký? | Auth-bound key, BiometricPrompt/CryptoObject | SecAccessControl userPresence/biometry | Cancel/fallback/invalidated |
| Cần không migrate secret sang máy khác? | Keystore key device bound; backup exclusions | ThisDeviceOnly | Re-login thiết bị mới |
| Cần share Keychain giữa app cùng nhóm? | Thiết kế keystore/IPC/sandbox riêng | Keychain Access Groups entitlement | Review app trust boundary |
| Cần client certificate mTLS? | Android KeyChain API hoặc Keystore theo thiết kế | Keychain identity/SecKey | Certificate provisioning |
| Cần ký bằng khóa hardware-backed? | Keystore/StrongBox khi có và policy cho phép | Secure Enclave key khi hỗ trợ | Key registration/attestation |

### 28.2. Nên dùng khối xây dựng đã kiểm thử

Tự viết crypto dễ sai IV/version/backup. Ưu tiên các APIs nền tảng và thư viện được **duy trì, kiểm thử và phù hợp phiên bản**; nếu tự triển khai envelope phải có review và tests. Không lấy một library cũ chỉ vì nhiều tutorial dùng. Ví dụ AndroidX `EncryptedSharedPreferences` thuộc `androidx.security:security-crypto` hiện có API **được đánh dấu deprecated trong bản 1.1.0**; nên kiểm tài liệu AndroidX version, plan migration và backup rules trước khi copy hướng dẫn cũ. Việc deprecated **không có nghĩa chuyển token thành plaintext SharedPreferences** — vẫn cần bảo vệ secret theo threat model.

### 28.3. Cảnh báo về các điều kiện “không thể đồng thời”

Một thiết kế không thể vừa:

1. Đòi biometric **mỗi** lần đọc refresh token.
2. Hứa sync background ngay lập tức khi UI không hiện.
3. Không có foreground user interaction.

Hãy chọn policy rõ ràng: token không auth-bound cho background với server limits, hoặc user-initiated sync bắt xác thực. Tương tự **ThisDeviceOnly** và “tự chuyển secret sang điện thoại mới” là mục tiêu mâu thuẫn nếu không có re-enrollment/server recovery riêng.

### 28.4. Thiết kế phiên không thể dựa chỉ vào storage

SecureStore xử lý **at-rest confidentiality/integrity** nhưng không thể tự bảo đảm:

- Token chưa bị copy trước đó.
- Server đã revoke credential.
- User U7/U8 đúng owner của API resource.
- Refresh response về đúng thứ tự.
- Các jobs cũ đã dừng sau logout.
- Phiếu offline còn bền qua process death.

Đó là trách nhiệm phối hợp của **SessionManager, Backend, Local Repository và UI**.

### 28.5. Bản tóm tắt áp dụng cho Field Inspection

~~~text
Android:
  Keystore AES-GCM key alias v1, no raw key export.
  Ciphertext envelope in private storage, excluded from backup.
  Per-account AAD + opaque slot; refresh coordinator owns access.

iOS:
  Keychain generic-password item.
  service per environment, account per user.
  AfterFirstUnlockThisDeviceOnly if background access is needed.
  Synchronizable=false, no blanket delete or plaintext UserDefaults.

Shared:
  Access token in RAM when possible.
  Refresh rotation + single-flight + session generation.
  Logout local delete + server revoke outcome management.
  200 pending outbox rows stay account-scoped.
  No secrets in logs/analytics/crash reports.
  Reauth/recovery for backup, missing key, invalid grant.
~~~

**Đây là một phương án tham khảo**, không phải cấu hình bắt buộc cho mọi doanh nghiệp. Cần review theo yêu cầu dữ liệu, pháp lý, các thiết bị hỗ trợ, threat model và backend protocol thực tế.

## 29. Tài liệu chính thức và lưu ý phiên bản

Các nguồn dưới đây dùng để đối chiếu khi triển khai thật. **API/security behaviors thay đổi theo OS, SDK version, thiết bị và signing config**; cần kiểm các tài liệu phù hợp bản app hỗ trợ. Những ví dụ Kotlin/Swift trong bài **chưa được build/run** trong môi trường Android Studio/Xcode của người học.

### 29.1. Android Keystore và cryptography

1. **Android Keystore system:** https://developer.android.com/privacy-and-security/keystore
2. **Cryptography guidance:** https://developer.android.com/privacy-and-security/cryptography
3. **KeyGenParameterSpec:** https://developer.android.com/reference/android/security/keystore/KeyGenParameterSpec
4. **KeyGenParameterSpec.Builder:** https://developer.android.com/reference/android/security/keystore/KeyGenParameterSpec.Builder
5. **KeyProperties:** https://developer.android.com/reference/android/security/keystore/KeyProperties
6. **BiometricPrompt (AndroidX):** https://developer.android.com/identity/sign-in/biometric-auth
7. **Android KeyChain API:** https://developer.android.com/reference/android/security/KeyChain
8. **AndroidX EncryptedSharedPreferences:** https://developer.android.com/reference/androidx/security/crypto/EncryptedSharedPreferences

Android Keystore dùng **non-exportable key material** và giới hạn operation theo key spec; key hardware backing phụ thuộc thiết bị/thuật toán. Với auth-bound key, `setUserAuthenticationParameters` có trên API 30+, còn key invalidation phụ thuộc auth configuration. Đọc tài liệu cho min/target API và không giả cấu hình biometric trên API 30 áp dụng nguyên xi cho API 23–29.

### 29.2. Android backup và dữ liệu ứng dụng

1. **Back up user data with Auto Backup:** https://developer.android.com/identity/data/autobackup
2. **Security recommendations for backups:** https://developer.android.com/privacy-and-security/risks/backup-best-practices
3. **Behavior changes Android 12:** https://developer.android.com/about/versions/12/behavior-changes-12

Kiểm cả `android:fullBackupContent` cho Android 11 và cũ hơn, `android:dataExtractionRules` cho Android 12+ khi target tương ứng, cùng cloud/device-transfer pathways. Thử nghiệm restore phải chứng minh encrypted credential không bị phục hồi vào trạng thái không giải mã được mà không có recovery.

### 29.3. Apple Security và Keychain Services

1. **Using the keychain to manage user secrets:** https://developer.apple.com/documentation/security/using-the-keychain-to-manage-user-secrets
2. **Item class keys and values:** https://developer.apple.com/documentation/security/item-class-keys-and-values
3. **Item attribute keys and values:** https://developer.apple.com/documentation/security/item-attribute-keys-and-values
4. **Restricting keychain item accessibility:** https://developer.apple.com/documentation/security/restricting-keychain-item-accessibility
5. **SecItemCopyMatching:** https://developer.apple.com/documentation/security/secitemcopymatching(_:_:) 
6. **Updating and deleting keychain items:** https://developer.apple.com/documentation/security/updating-and-deleting-keychain-items
7. **SecAccessControlCreateFlags:** https://developer.apple.com/documentation/security/secaccesscontrolcreateflags
8. **kSecAttrSynchronizable:** https://developer.apple.com/documentation/security/ksecattrsynchronizable
9. **AfterFirstUnlockThisDeviceOnly:** https://developer.apple.com/documentation/security/ksecattraccessibleafterfirstunlockthisdeviceonly
10. **WhenUnlockedThisDeviceOnly:** https://developer.apple.com/documentation/security/ksecattraccessiblewhenunlockedthisdeviceonly
11. **LocalAuthentication:** https://developer.apple.com/documentation/localauthentication
12. **Protecting keys with the Secure Enclave:** https://developer.apple.com/documentation/security/protecting-keys-with-the-secure-enclave

Apple phân biệt **item accessibility** và **user-presence access controls**. `AfterFirstUnlockThisDeviceOnly` có thể được truy cập sau unlock đầu tiên nhưng không migrate sang máy mới. `biometryCurrentSet` ràng buộc biometric enrollment; `userPresence` có khả năng sử dụng biometry hoặc passcode tùy chính sách/thiết bị. Đừng gọi Secure Enclave là kho text lưu mọi generic-password item.

### 29.4. Security architecture và tiêu chuẩn liên quan

1. **OWASP Mobile Application Security Verification Standard (MASVS):** https://mas.owasp.org/MASVS/
2. **OWASP Mobile Application Security Testing Guide (MASTG):** https://mas.owasp.org/MASTG/
3. **OAuth 2.0 for Native Apps (RFC 8252):** https://www.rfc-editor.org/rfc/rfc8252
4. **OAuth 2.0 Security Best Current Practice (RFC 9700):** https://www.rfc-editor.org/rfc/rfc9700
5. **OAuth 2.0 Authorization Code + PKCE (RFC 7636):** https://www.rfc-editor.org/rfc/rfc7636

Các tiêu chuẩn hỗ trợ lựa chọn protocol/session threats. Chúng không thay câu hỏi cụ thể: **backend có thật sự revoke được refresh token, xử lý rotation races, kiểm tenant và bảo vệ dữ liệu offline không?** Cần test end-to-end trên implementation thật.

### 29.5. Khi nào phải rà soát lại thiết kế?

Rà soát khi:

- Tăng `targetSdkVersion` hoặc Android API minimum.
- Thêm app process mới, dynamic feature hoặc shared account support.
- Nâng AndroidX security/biometrics, Google Play services hoặc vendor auth SDK.
- Đổi iOS deployment target, signing team, Keychain access groups.
- Bật background sync, iCloud sync hoặc device-to-device restore.
- Chuyển refresh token rotation algorithm, token family, session revocation policy.
- Bổ sung Face ID/Touch ID/biometrics hoặc thay recovery requirements.
- Xuất hiện incident có token lộ ở log, analytics, backup hoặc HTTP redirects.
- Chuyển từ bearer token sang sender-constrained token/mTLS/DPoP.

Mỗi thay đổi này có thể làm **bảo vệ at rest vẫn đúng nhưng lifecycle/session behavior khác**. Cần review threat model và cập nhật regression tests, không chỉ chạy lại một unit encrypt/decrypt.

## 30. Tổng kết

**Android Keystore và iOS Keychain là nền tảng bảo vệ thông tin xác thực, không phải toàn bộ hệ thống xác thực của ứng dụng.** Trên Android, mẫu phù hợp cho refresh token bền là **khóa AES-GCM trong AndroidKeyStore** và **ciphertext có version, IV mới, authentication tag và AAD theo account** được lưu trong vùng riêng; backup/restore phải có chính sách rõ. Trên iOS, có thể lưu refresh token bằng **Keychain generic-password item**, định danh `service/account` và chọn `WhenUnlocked` hoặc `AfterFirstUnlockThisDeviceOnly` theo nhu cầu foreground/background.

Không nên nhầm **Android KeyChain API** với Android Keystore, cũng không nên xem một **Keychain generic-password item** là token được đặt nguyên vẹn trong Secure Enclave. Nếu yêu cầu Face ID/Touch ID/vân tay hoặc device passcode, cần chọn **key authorization/`SecAccessControl`** có chủ đích; một UI prompt đơn thuần không thay điều kiện mật mã. Khóa có thể bị invalidated khi đổi cách khóa máy hoặc sinh trắc, còn ThisDeviceOnly không tự chuyển bí mật sang máy mới.

**Quản lý phiên quan trọng ngang việc lưu secret**: access token hạn ngắn, refresh token rotation có single-flight, xử lý request timeout và crash giữa server/local update, logout xóa local credential đúng scope và yêu cầu revoke server theo tình trạng thực, session generation chặn callback cũ, account U7/U8 cách ly tuyệt đối. Việc không đọc được credential khi máy chưa unlock phải được phân biệt với credential bị thu hồi hoặc không tồn tại; **không xóa 200 phiếu offline chỉ vì token không thể đọc**.

Một triển khai đáng tin còn phải loại bỏ những bản sao ngoài secure store: **không plaintext trong SharedPreferences/UserDefaults, không raw tokens trong logs, crash reports, analytics, URLs hay backup**, và không coi client-side storage thay được TLS/server authorization. Kiểm trên Android/iOS thật, xác minh backup/restore, biometric states, process death, nhiều account, invalid tokens và revocation; ghi **NOT_RUN** khi chỉ có fake/unit test hoặc chưa có phần cứng.

Quy trình tổng quát là: **phân loại tài sản và mối đe dọa → chọn secure storage theo nhu cầu → thiết kế session/rotation/recovery → kiểm logout và account isolation → test failure paths và device conditions → rà soát logging/backup/backend → theo dõi và cập nhật khi OS/SDK thay đổi**. Mục tiêu không phải lời hứa “không bao giờ bị đánh cắp”, mà là **giảm bề mặt tấn công, giới hạn hậu quả khi credentials lộ và khôi phục an toàn khi môi trường thay đổi**.
