# Quy trình signing iOS với certificate, provisioning profile và entitlement

## 1. Vì sao ứng dụng iOS phải được ký?

Một ứng dụng có thể **biên dịch thành công nhưng không cài được lên iPhone**, hoặc đã cài rồi nhưng một tính năng như **App Groups, Push Notifications hay Keychain Sharing** không hoạt động. Nguyên nhân có thể không nằm ở Swift/UI: danh tính ký, provisioning profile, quyền được cấp hoặc kênh phân phối không tương thích với nhau.

**Code signing** giúp hệ thống xác thực nguồn ký và phát hiện mã bị chỉnh sửa sau khi ký. **Provisioning** quy định mã do ai ký, ứng dụng nào được phép chạy, ở đâu, trong bao lâu và với quyền gì. **Entitlement** là quyền đặc biệt mà executable yêu cầu khi ký. Ba thành phần liên kết nhưng **không thể thay thế cho nhau**. Đặc biệt, một certificate hợp lệ **không tự cho app dùng mọi capability**.

Bài thuộc chương **Ký và phân phối** trong học phần **MOBILE_APPLICATION_DEVELOPMENT**: thiết kế, kiểm thử, phát hành ứng dụng mobile native Android/iOS, quản lý SDK, lifecycle, permissions, offline storage, background work và lựa chọn đa nền tảng. Dù học phần có Android, **phạm vi bài này tập trung iOS signing**; Android APK/AAB signing chỉ xuất hiện ở phần đối chiếu ngắn. **SPECIAL_NOTE được giao rỗng**, không có PRACTICE_CONTEXT; mọi ví dụ FieldNotes đều là **fixture giả định**, không dùng thông tin tài khoản Apple thật.

### 1.1. Mục tiêu đầu ra

Sau bài học, người học có thể:

1. Giải thích **certificate + private key**, **signing identity**, **App ID/bundle ID/Team ID**, **provisioning profile** và **signed entitlements**.
2. Phân biệt **Apple Development**, **Apple Distribution**, **APNs certificate**, **App Store Connect API key** và tài khoản developer.
3. Chọn đúng kênh **Development, Ad Hoc, TestFlight/App Store Connect, Enterprise In-House** và giới hạn device của từng loại.
4. Cấu hình **Signing & Capabilities** bằng automatic hoặc manual signing với app chính và app extension.
5. Kiểm tính tương thích theo **team, bundle, certificate, device, hạn profile, loại phân phối và entitlements**.
6. Đọc **archive, embedded provisioning profile và chữ ký code** bằng công cụ Xcode/macOS phù hợp.
7. Chẩn đoán các lỗi **missing private key, profile stale/expired, device chưa đăng ký, entitlement không được cấp, extension sai team, export sai method**.
8. Quản lý certificate/profiles an toàn trong **CI, keychain, cloud-managed signing, rotation/revocation**.
9. Thiết kế **release signing gate, test matrix và bằng chứng artifact** trước khi phân phối.
10. Tự giải fixture FieldNotes, test cases, Gherkin và bài tập có đáp án.

## 2. Code signing xác minh điều gì và không xác minh điều gì?

| Tình huống | Code signing xử lý | Không tự bảo đảm |
|---|---|---|
| Mã executable bị thay đổi sau khi ký | Signature không còn hợp lệ nếu đổi nội dung được bảo vệ | Code đã ký không chứa bug hoặc hành vi độc hại. |
| Kiểm ai đứng sau identity ký | Certificate gắn public key với danh tính/team được Apple quản lý | Người sở hữu private key không bao giờ bị compromise. |
| Cho phép cài/chạy trên iOS | Chữ ký và provisioning/distribution authorization phải hợp lệ | Người dùng đã cấp quyền camera, vị trí, notifications. |
| App yêu cầu App Groups | Signed entitlement cần được profile cho phép | Container chia sẻ đã được dùng đúng, dữ liệu có owner protection. |
| App gửi API HTTPS | Signing giúp xác định binary được phân phối | Không thay TLS/hostname validation hay backend authorization. |
| Người dùng tải từ App Store | Apple kiểm bản tải lên, ký lại để phân phối | App Review là chứng minh không có lỗi bảo mật hoặc đã đạt mọi test. |

### 2.1. Code signing không mã hóa nội dung ứng dụng

Chữ ký số và hash dùng để kiểm **toàn vẹn/xuất xứ**, không phải **encrypt toàn bộ IPA** nhằm giấu mọi tài nguyên. Không nhúng signing private key, App Store Connect credentials, refresh tokens hay server secrets vào bundle và nghĩ rằng code signing làm chúng bí mật.

### 2.2. App chạy trong Simulator khác app cài lên iPhone

Simulator có cơ chế build/cài đặt khác thiết bị iOS vật lý, và **một build chạy Simulator thành công không chứng minh signing/provisioning trên iPhone đúng**. Test provisioning cần **device phù hợp**, profile/entitlements đúng và distribution channel tương ứng.

### 2.3. App Store phát hành lại bằng cơ chế Apple

Theo Apple, App Store Connect **kiểm chữ ký/provisioning của bản upload rồi ký lại ứng dụng bằng identity của Apple** trước khi cung cấp tới người dùng. Vì thế app được tải cuối cùng từ App Store **không nhất thiết chứa embedded.mobileprovision như IPA Development/Ad Hoc**, và một IPA upload có App Store distribution profile **không được suy là có thể sideload trực tiếp lên máy bất kỳ**. Tham khảo [TN3125 — Provisioning Profiles](https://developer.apple.com/documentation/technotes/tn3125-inside-code-signing-provisioning-profiles).

## 3. Bảy thành phần trong chuỗi signing iOS

~~~mermaid
flowchart TD
    TEAM["Apple Developer Team & Team ID"] --> APPID["Registered App ID + capabilities"]
    TEAM --> CERT["Apple Development/Distribution certificate"]
    KEY["Private key: local Keychain or Apple cloud signing"] --> ID["Signing identity"]
    CERT --> ID
    APPID --> PROFILE["Provisioning profile: who/what/where/when/how"]
    CERT --> PROFILE
    DEV["Registered devices where required"] --> PROFILE
    PROFILE --> SIGN["Xcode archive/export/sign"]
    ID --> SIGN
    ENT["Target entitlements + build configuration"] --> SIGN
    SIGN --> CHECK{"Signature & profile compatibility?"}
    CHECK -- "No" --> FAIL["Build/install/upload failure or capability denial"]
    CHECK -- "Yes" --> DIST["Development/Ad Hoc/ASC/TestFlight/Enterprise"]
~~~

### 3.1. Apple Developer Team

**Team** là chủ thể được Apple cấp quyền phát triển/phân phối; **Team ID** thường là chuỗi nhận dạng dạng **10 ký tự**. Membership, role và quyền quản lý **Certificates, Identifiers & Profiles** ảnh hưởng ai có thể tạo/thu hồi tài nguyên. Không chia sẻ Apple Account/password của Account Holder giữa mọi developer để tránh lỗi permission.

### 3.2. Bundle Identifier

**CFBundleIdentifier / PRODUCT_BUNDLE_IDENTIFIER**, ví dụ **com.example.fieldnotes**, là định danh bundle. Nó ảnh hưởng **App ID, provisioning match, App Store Connect record, capability scope và update identity**. Đổi Bundle ID để chữa signing error có thể biến bản phát hành thành **một app khác** với container/updating semantics khác; cần product/migration review.

### 3.3. App ID

Một App ID thường gồm **App ID prefix** (thường trùng Team ID trong trường hợp thông thường) và Bundle ID; ví dụ giả định **ABCDE12345.com.example.fieldnotes**. Có **explicit App ID** cho app cụ thể và **wildcard App ID** cho nhóm app trong trường hợp được hỗ trợ. Capabilities được bật tại App ID là **allowlist**, không tự động đồng nghĩa signed entitlements của mọi target.

### 3.4. Certificate và private key

Certificate chứa public key và thông tin danh tính/chữ ký do Apple cấp; **private key** tương ứng cần thiết để ký bằng **local signing identity**. Chỉ có file **.cer** trên máy mà không có private key tương ứng thì **không đủ ký local**. Xcode/Apple có thể hỗ trợ **cloud-managed signing**, khi đó private key do Apple quản lý và không nằm trong keychain của CI Mac.

### 3.5. Provisioning profile

Profile do Apple cấp, thường có đuôi **.mobileprovision**, ghi nhận các điều kiện được phép ký/chạy: certificate(s), App ID, devices khi áp dụng, expiration, entitlements. Nó **không phải private key** và **không thay certificate**; một profile tải lại không làm xuất hiện private key đã mất.

### 3.6. Signed entitlements

**Signed entitlements** là các key-value được nhúng trong chữ ký executable. Chúng phải phù hợp các quyền **profile/App ID đã cho phép**. File **.entitlements trong source** là input; thứ quyết định kiểm chứng cuối cùng là **entitlements thực được ký vào artifact**.

### 3.7. Target, archive và kênh phân phối

Mỗi **app executable hoặc extension** cần danh tính và authorization thích hợp. **.xcarchive** là kết quả archive; bước distribution có thể ký/đóng gói lại theo method được chọn. **.ipa** chỉ là container phân phối, tên file IPA không chứng minh nó là **Development/Ad Hoc/App Store**.

## 4. Quy tắc năm câu hỏi: Who, What, Where, When, How

Apple giải thích provisioning profile bằng năm chiều **Who/What/Where/When/How**. Đây là một sơ đồ thực dụng để phân tích đa số lỗi signing.

| Chiều | Profile chỉ ra | Câu hỏi kiểm chứng |
|---|---|---|
| **Who** | **DeveloperCertificates** và identity được phép ký | Chữ ký dùng cert có mặt trong profile không? Private key có khả dụng khi ký local không? |
| **What** | App ID trong **application-identifier** | Team/App ID prefix và bundle có match target không? |
| **Where** | **ProvisionedDevices** hoặc **ProvisionsAllDevices** khi áp dụng; App Store được phân phối qua Apple | iPhone có UDID nằm trong Ad Hoc/Development profile? Method có đúng không? |
| **When** | **CreationDate/ExpirationDate**, certificate validity và revoke state | Profile/cert còn hiệu lực ở thời điểm cần ký/chạy không? |
| **How** | **Entitlements** profile cho phép | Signed entitlements có nằm trong allowlist với giá trị tương thích không? |

### 4.1. Một điều kiện đúng không cứu điều kiện sai

Một app có đúng Bundle ID nhưng **UDID chưa đăng ký** vẫn có thể không cài được qua Ad Hoc. Một IPA có đúng UDID nhưng **private key không khớp certificate** có thể không ký được. Một app có certificate và profile đúng nhưng **request App Groups chưa được profile cấp** có thể gặp signing/installation/capability failure.

### 4.2. Không phải profile nào cũng liệt kê UDID

**Development và Ad Hoc** thường liệt kê thiết bị được phép; **App Store Connect distribution profile** không có danh sách ProvisionedDevices vì app không được phân phối bằng cách sideload trực tiếp profile đó lên thiết bị bất kỳ. **Enterprise In-House** có cơ chế thiết bị theo chương trình doanh nghiệp/giám sát trust riêng; không biến nó thành App Store distribution hoặc “ai cũng tải được”.

### 4.3. Profile payload không phải public API ổn định

Apple cho phép xem profile bằng **security cms** và các trường property list để **diagnose**, nhưng cấu trúc nội bộ có thể đổi; provisioning profile hiện đại còn có biểu diễn **DER-Encoded-Profile** có vai trò quan trọng. Không viết một hệ thống bảo mật phụ thuộc vĩnh viễn vào một field plist undocumented; dùng tooling/Xcode/Apple APIs được hỗ trợ cho quy trình chính.

## 5. Development, Distribution và certificate cho dịch vụ khác nhau

| Loại vật liệu | Dùng vào đâu | Không tự làm được |
|---|---|---|
| **Apple Development certificate + private key** | Ký để phát triển/debug trên devices được profile cho phép | Upload bản phát hành App Store bằng cách giữ nguyên development signing. |
| **Apple Distribution certificate + private key** | Ký để phân phối/submit bằng workflow phù hợp | Biến một app thành Ad Hoc mà không có registered UDIDs/profile đúng. |
| **Cloud-managed distribution signing** | Xcode Organizer/Xcode Cloud ký bằng tài nguyên Apple quản lý | Cung cấp .p12 private key local để bạn tùy ý xuất. |
| **APNs certificate hoặc APNs auth key** | Backend xác thực khi gửi remote push tới APNs | Ký executable iOS để cài App Store. |
| **App Store Connect API key** | Xác thực automation với App Store Connect theo quyền | Là certificate ký binary hoặc profile. |
| **Apple Pay/Pass/Developer ID certificates** | Các dịch vụ/phân phối khác theo scope | Thay Apple Distribution certificate để ký iOS App Store IPA. |

### 5.1. Tên certificate có thể có legacy variants

Tài liệu cũ dùng **iOS Development/iOS Distribution**; chứng chỉ mới có thể ghi **Apple Development/Apple Distribution**. Đọc **certificate type trong Developer portal và mục đích hiện hành** thay vì grep duy nhất tên hiển thị cũ.

### 5.2. Quyền tạo/revoke không đồng đều

Apple phân biệt developer cá nhân, Account Holder, Admin và role được cấp quyền signing. Một developer có thể tạo development identity theo quyền nhưng **không có quyền revoke distribution certificate của cả team**. Thiếu quyền portal là **ACCOUNT_ROLE_PROBLEM**, không phải lỗi cần giải bằng cách dùng tài khoản chủ sở hữu trên CI.

### 5.3. Chứng chỉ mới không tự sửa profile cũ

Nếu distribution certificate bị revoke hoặc thay, profile liên kết có thể **invalid** và cần **regenerate/update**. Nếu app signed bằng old certificate đã upload lên App Store, ảnh hưởng có thể khác apps **In-House/Ad Hoc**; không áp một quy tắc “thu hồi cert sẽ làm mọi app App Store đã cài lập tức chết”.

## 6. Signing identity local: CSR, public certificate và private key

~~~mermaid
flowchart LR
    GEN["Generate keypair in controlled Keychain"] --> CSR["CSR contains public key"]
    CSR --> PORTAL["Apple signs development/distribution certificate"]
    PORTAL --> CER["Download .cer public certificate"]
    GEN --> IDENT["Local signing identity = cert + matching private key"]
    CER --> IDENT
    IDENT --> XCODE["Xcode code signing"]
    XCODE --> ART["Signed app/archive"]
~~~

### 6.1. Private key không nằm trong .mobileprovision hoặc .cer

Một profile có thể chứa certificate nhưng **không chứa private key ký**. Nếu Mac CI mới chỉ được copy **profile và .cer**, lệnh build có thể báo **No signing certificate / missing private key**. Cần tạo lại identity hợp lệ hoặc import **.p12 được quản lý bí mật** nếu chính sách công ty cho phép.

### 6.2. .p12 là vật liệu nhạy cảm

File **PKCS#12 .p12** có thể chứa **private key và certificate**. Khi dùng trong CI, bảo vệ bằng **encrypted secret store, strong password, short-lived access, audit, cleanup after build**; không commit .p12, password hoặc **base64-encoded .p12** vào Git/issue logs. Base64 **không phải mã hóa**.

### 6.3. Xcode cloud signing không có private key local

Apple có **cloud-managed certificates** cho distribution qua Organizer, giúp tránh quản lý .p12 local trong một số workflow. Chọn **cloud vs local signing** phải dựa vào **CI provider, network/role access, team policies và workflow Apple hỗ trợ**; không tự suy mọi xcodebuild CLI với remote CI đều dùng cloud signing.

### 6.4. Không export private key để “kiểm chứng”

Để kiểm identity, dùng **Keychain Access** hoặc **security find-identity** xem certificate hợp lệ và private key đang được liên kết, không in private key ra terminal/log. Với cloud-managed cert, tra **Apple account/Xcode signing settings**, không cố tải một secret mà Apple không cho xuất.

## 7. App ID, Bundle ID và Team ID trong hệ thống nhiều targets

Ví dụ **FieldNotes** có hai targets:

| Target | Bundle Identifier | App ID giả định | Vai trò |
|---|---|---|---|
| **FieldNotes** (main app) | **com.example.fieldnotes** | **ABCDE12345.com.example.fieldnotes** | Editor, sync, notifications. |
| **FieldNotesShare** (Share Extension) | **com.example.fieldnotes.ShareExtension** | **ABCDE12345.com.example.fieldnotes.ShareExtension** | Nhận chia sẻ văn bản/ảnh. |

Team ID **ABCDE12345** và mọi tên ở đây là **placeholder**, không gắn tài khoản Apple thật. **Extension không tự dùng App ID chính** chỉ vì nằm trong bundle app; nó có signing/entitlement requirements riêng.

### 7.1. Explicit App ID và wildcard

**Explicit App ID** được ưu tiên khi app cần nhiều capabilities hoặc gửi App Store Connect; một số entitlement/app services không hỗ trợ wildcard theo cách giống explicit. Một wildcard profile không có nghĩa **mọi target/capability đều được cấp**, và việc đổi wildcard sang explicit phải cập nhật portal/profile.

### 7.2. Bundle ID là yếu tố cập nhật ứng dụng

Nếu version 1 có **com.example.fieldnotes**, version 2 đổi thành **com.example.fieldnotes.beta**, iOS coi đó là danh tính app khác, không tự hiểu đây là bản cập nhật giữ nguyên local container/keychain semantics. Muốn có beta song song, cần thiết kế **bundle ID, App ID, app group và keychain sharing** riêng có chủ đích.

### 7.3. Đổi Team cần kế hoạch dữ liệu và store

Chuyển app giữa Developer Teams không đơn giản là đổi **DEVELOPMENT_TEAM**: App ID prefixes, App Groups, keychain access groups và một số capabilities/data access có thể thay. Với App Store app transfer, đọc điều kiện của Apple và migration plan, không đổi team để “fix signing” rồi kỳ vọng keychain/local data không bị ảnh hưởng.

## 8. Provisioning profile chứa gì?

**Apple Developer** phát hành provisioning profiles, mỗi profile gắn với **một App ID** và một phương thức phân phối cụ thể. Có profile do Xcode tự tạo/tự quản lý và profile được team tạo trong portal; **tên profile** là nhãn thao tác, không phải ID duy nhất chứng minh nó đúng.

### 8.1. Các trường kiểm chứng khi chẩn đoán

| Trường thường thấy khi giải mã profile | Công dụng | Ghi chú |
|---|---|---|
| **UUID** | Phân biệt profile cụ thể | Không thay App ID. |
| **Name** | Tên dễ đọc | Có thể trùng/không phản ánh capability thực. |
| **TeamIdentifier** | Team có thẩm quyền | Phải phù hợp app/signer. |
| **ApplicationIdentifierPrefix** | Prefix dùng trong App ID | Thường trùng Team ID, nhưng kiểm giá trị thực. |
| **DeveloperCertificates** | Cert identities được phép ký | Certificate tương ứng phải còn valid. |
| **Entitlements** | Tập quyền và giá trị được profile cho phép | Là allowlist, không phải tất cả signed claims. |
| **ProvisionedDevices** | Danh sách UDID cho dev/Ad Hoc | Không có với App Store Connect distribution profile. |
| **ProvisionsAllDevices** | Loại phân phối áp mọi devices như In-House trong scope tương ứng | Không được coi đồng nghĩa App Store public. |
| **CreationDate/ExpirationDate** | Thời gian profile hợp lệ | Đồng thời còn phụ thuộc cert/revocation. |
| **DER-Encoded-Profile** | Cấu trúc signed mới hơn | Không được bỏ qua rồi tin mọi field plist là authoritative forever. |

### 8.2. Profile được Apple ký

File **.mobileprovision** là payload được bao trong cấu trúc **CMS signature**. Khi iOS xác minh provisioning, hệ thống kiểm nguồn profile do Apple cấp trước khi dùng điều kiện của nó. Người phát triển **không thể tự sửa plist rồi dùng profile đã chỉnh** vì chữ ký Apple không còn tương ứng.

### 8.3. Vì sao profile có entitlement nhiều hơn app?

Profile **cho phép** một số quyền, còn **signed entitlements** thực tế chỉ nên chứa những quyền app cần. Nếu profile có App Groups **G** nhưng app không claim G, quyền có thể **không được cấp cho executable**. Mặt khác app claim App Groups **H** không nằm trong profile allowlist sẽ không hợp lệ. Xem [Apple TN3125 — The how](https://developer.apple.com/documentation/technotes/tn3125-inside-code-signing-provisioning-profiles).

## 9. Chọn đúng provisioning profile theo kênh

| Kênh | Certificate/phương thức | Cần UDID đã đăng ký trong profile? | Dùng khi |
|---|---|---|---|
| **Development / Debugging** | Apple Development signing phù hợp | **Có**, khi cài trên device qua workflow profile đó | Lập trình, debug thực thiết bị. |
| **Ad Hoc / Release Testing** | Apple Distribution + Ad Hoc profile | **Có** | Test bản gần release trên nhóm devices có đăng ký. |
| **App Store Connect / TestFlight** | Distribution signing/upload đúng Team/App ID; Apple xử lý phân phối tiếp | **Không có UDID list trong ASC profile** | Internal/external TestFlight, App Store phát hành chính thức. |
| **Enterprise In-House** | Chứng chỉ/profile In-House của **Apple Developer Enterprise Program** | Không theo list Ad Hoc thông thường; chỉ trong tổ chức được phép | Phân phối nội bộ theo điều khoản Enterprise/MDM. |

### 9.1. TestFlight không phải Ad Hoc đổi tên

**TestFlight** được phân phối thông qua **App Store Connect/Apple**, với cơ chế testing/internal/external permissions và processing/review phù hợp. Tester **không cần được thêm vào UDID của Ad Hoc profile** chỉ để cài bằng TestFlight. Đổi method từ Ad Hoc sang App Store Connect không chỉ sửa một dòng tên file IPA.

### 9.2. Ad Hoc không phải tùy ý phân phối đại trà

Ad Hoc profile có **device list** và giới hạn quản lý thiết bị theo chương trình. Không cho user tải Ad Hoc IPA rồi hứa “cài được lên mọi iPhone miễn còn certificate”. Một profile không chứa **UDID D2** không cho direct-install D2 theo Ad Hoc dù D2 là máy trong team.

### 9.3. Enterprise không thay App Store public distribution

Apple Developer Enterprise Program dành cho **ứng dụng nội bộ của tổ chức đủ điều kiện**, với quản trị trust/revocation/certificate. Không dùng Enterprise IPA để phục vụ người dùng công cộng hoặc lách App Review; khi certificate In-House hết hạn/revoke, **ứng dụng đã cài có thể ngừng chạy**, khác bản tải xuống từ App Store.

### 9.4. Xcode Organizer có nhãn method mới theo phiên bản

Các Xcode hiện đại hiển thị **TestFlight & App Store, TestFlight Internal Only, Release Testing, Debugging, Enterprise** trong workflow được khuyến nghị, và **App Store Connect, Ad Hoc, Development** trong custom distribution. UI/method names có thể thay; trước khi tự động hóa, kiểm Xcode version, project requirements và **xcodebuild -help** chứ không sao chép một exportOptionsPlist từ Xcode cũ.

## 10. Entitlements: requested, allowed và thực sự signed

Hãy hình dung ba lớp:

1. **Xcode target + file .entitlements** yêu cầu những capabilities cần thiết.
2. **Developer account/App ID + provisioning profile** cho phép một tập giá trị.
3. **Code signature của build cuối** chứa **signed entitlement claims** mà iOS sẽ xét.

~~~mermaid
flowchart LR
    REQ["Target Signing & Capabilities / .entitlements"] --> SIGNED["Signed entitlements"]
    PORTAL["App ID enabled capabilities"] --> PROFILE["Profile Entitlements allowlist"]
    PROFILE --> MATCH{"Every signed claim authorized?"}
    SIGNED --> MATCH
    MATCH -- "No" --> FAIL["Mismatch: reject/fail capability"]
    MATCH -- "Yes" --> RUNTIME["May use capability, subject to runtime/service policy"]
    RUNTIME --> USER["Permissions, backend config, user choices still apply"]
~~~

### 10.1. Quy tắc về quyền là quan hệ tương thích, không phải bằng nhau tuyệt đối

Với một profile cho phép key/value **A, B và C**, app có thể chỉ claim **A và B** nếu có thể và đúng loại entitlement; việc profile cho phép C **không ép app claim C**. Nhưng app không được claim **D** ngoài allowlist. Một số giá trị trong profile có wildcard hợp lệ như **keychain-access-groups prefix**; quy tắc match mang tính entitlement-specific, **không phải phép so sánh string equality cho mọi key**.

### 10.2. get-task-allow

**get-task-allow** được dùng trong môi trường Development và thông thường **true cho debug profile**; build phân phối App Store/Ad Hoc thường **false**. Nếu app Release claim **true** trong khi distribution profile chỉ cho phép **false**, đó là mismatch/nguy cơ debug permission. Không cố bật true để debugger attach một release binary bằng cách sửa signature.

### 10.3. application-identifier

Giá trị ví dụ **ABCDE12345.com.example.fieldnotes** kết hợp App ID prefix và bundle identifier. Một profile cho phép **ABCDE12345.com.example.other** không hợp lệ cho FieldNotes main app mặc dù certificate cùng Team và cùng hạn.

### 10.4. aps-environment

**aps-environment** liên quan khả năng nhận Apple Push Notifications và giá trị **development/production** tương ứng với kênh/cấu hình được Apple cho phép. App dùng distribution release/ASC cần capability/push environment phù hợp; **APNs provider token/certificate phía backend** là vật liệu khác. Và kể cả đã có aps-environment, user có thể **từ chối hiển thị notification**.

### 10.5. App Groups và keychain-access-groups không giống nhau

**App Groups** cho phép app/extension chia sẻ một container theo App Group ID; **Keychain Sharing** kiểm nhóm keychain được truy cập. Cả hai cần authorization đúng nhưng **không phải cùng một entitlement** và không tự thay cho phân quyền user/account trong dữ liệu bên trong.

## 11. Những capabilities cần cấu hình ở đâu?

| Capability | App ID / Developer account | Entitlement/code signature | Thành phần ngoài signing |
|---|---|---|---|
| **Push Notifications** | Enable cho app phù hợp | **aps-environment** được profile cho phép và app signed | App đăng ký APNs/device token; backend APNs auth; runtime notification authorization. |
| **App Groups** | Register group, gán targets/App IDs theo policy | **com.apple.security.application-groups** | Chia sẻ container và data owner isolation. |
| **Keychain Sharing** | Quyền/Access Group phù hợp | **keychain-access-groups** | Keychain item accessibility, access control và session. |
| **Associated Domains** | Enable capability cho target/ID nếu cần | **com.apple.developer.associated-domains** | Website hợp lệ có **apple-app-site-association** và verification; không chỉ sign xong là Universal Link chạy. |
| **iCloud/CloudKit** | Enable containers/services cho App ID | iCloud entitlements tương ứng | CloudKit environment, user iCloud access, schema/backend policy. |
| **Sign in with Apple** | Enable/Configure theo App ID requirement | Entitlement liên quan theo framework/capability | Identity token backend validation, nonce/state, account flow. |
| **Background Modes** | Xcode/project capability và dịch vụ liên quan | Không phải mọi background mode là signed entitlement riêng; nhiều mode ghi vào **Info.plist UIBackgroundModes** | OS scheduler/permission/service restrictions. |

### 11.1. Mỗi entitlement có điều kiện riêng

Một số capabilities/managed entitlements cần **Apple approval**, một số chỉ có cho **development hoặc Ad Hoc** và không cấp cho App Store release. Đừng suy “Developer portal cho bật thử nghiệm = App Store profile mặc định có luôn”. Tra quyền ở **đúng distribution option**.

### 11.2. Info.plist purpose strings không thay entitlements

Ví dụ **NSCameraUsageDescription** là usage description cho quyền camera theo API privacy, **không đồng nghĩa** một signed entitlement cho App Groups. Tương tự **UIBackgroundModes** khai báo mục đích tác vụ nền, không thể tự cấp mọi background execution privilege mà OS không cho.

### 11.3. Runtime user authorization là lớp khác

App push entitlement đúng nhưng user chọn **Denied** trong notification permission prompt thì UX vẫn phải xử lý denied. Code signing **không tự tạo consent**; tests cần kiểm granted/denied/limited và data security riêng.

## 12. FieldNotes app và Share Extension: ví dụ entitlement hai targets

Team ID giả định **ABCDE12345**. App Group dùng chung **group.com.example.fieldnotes.shared**. Main app cần Push Notifications; Share Extension chỉ cần App Groups để lưu input chia sẻ, **không tự copy aps-environment từ main nếu extension không dùng**.

### 12.1. Main app .entitlements minh họa

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN"
 "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
    <key>com.apple.security.application-groups</key>
    <array>
        <string>group.com.example.fieldnotes.shared</string>
    </array>
    <key>aps-environment</key>
    <string>development</string>
</dict>
</plist>
~~~

**Dữ liệu là template DEVELOPMENT**, không phải file project thật. **Xcode thường sinh/nhúng một số entitlements khi ký** (như application-identifier/team ID/get-task-allow) và có thể điều chỉnh aps-environment theo profile/build channel; **không copy nguyên văn XML này rồi coi là signed Release entitlements**. Kiểm final signature qua codesign.

### 12.2. Share Extension .entitlements minh họa

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN"
 "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
    <key>com.apple.security.application-groups</key>
    <array>
        <string>group.com.example.fieldnotes.shared</string>
    </array>
</dict>
</plist>
~~~

### 12.3. Hai targets cần riêng App ID/profile

| Target | App ID | App Groups claim | Push claim |
|---|---|---|---|
| **Main** | ABCDE12345.com.example.fieldnotes | group.com.example.fieldnotes.shared | development hoặc production theo distribution |
| **Share Extension** | ABCDE12345.com.example.fieldnotes.ShareExtension | group.com.example.fieldnotes.shared | Không trong fixture |

Để Share Extension có thể dùng shared container, **cả hai targets** phải được cấp và claim App Group theo scope. Main đúng nhưng extension dùng profile của main là **sai App ID**. Main và extension có thể có **các profile khác nhau trong cùng bundle IPA**, và cần được ký đúng trước khi app mẹ được đóng gói.

### 12.4. Owner isolation vẫn phải được bảo vệ

Share Extension ghi tệp chờ xử lý vào App Group, nhưng app chính có thể đang ở USER-A rồi người dùng chuyển USER-B trước khi import. Container chia sẻ không tự phân vùng theo login; repository cần **owner/session binding, input validation và lifecycle cleanup**.

## 13. Cấu hình automatic signing trong Xcode

**Automatic signing** phù hợp khi Xcode được cấp đủ quyền developer account và project không yêu cầu manual control đặc biệt. Xcode có thể quản lý App IDs, certificates và profiles; với distribution có thể dùng **cloud-managed signing**.

### 13.1. Các bước trong UI Xcode

1. Mở project/workspace với **scheme/target đúng**.
2. Chọn target **FieldNotes → Signing & Capabilities**.
3. Chọn **Apple Developer Team** có quyền với App ID.
4. Bật **Automatically manage signing**.
5. Kiểm **Bundle Identifier** đúng App Store/TestFlight identity đã đăng ký.
6. Thêm **Push Notifications**, **App Groups** ở target chính và chọn chính xác **group.com.example.fieldnotes.shared**.
7. Chọn target **FieldNotesShare**, đặt Bundle ID riêng, bật automatic signing và gán cùng App Group trong capability đã được duyệt.
8. Kiểm **Debug và Release configurations**, extension targets, Xcode-generated entitlements và thông báo trong signing editor.
9. Build lên **registered test device** cho development; sau đó **Archive** và chọn đúng distribution channel để thử Release.

### 13.2. Khi Xcode yêu cầu quyền tạo resource

Nếu account có role hạn chế hoặc team quản lý certificates/profiles qua quản trị viên, automatic signing có thể báo không tạo được App ID/profile. Đừng dùng thông tin Account Holder trong shared CI để chữa. Yêu cầu người có quyền tạo/approve capability rồi **download/refresh** hoặc chuyển sang manual signing theo policy.

### 13.3. Automatic không đồng nghĩa không cần kiểm

Một app compile/run ở Debug nhưng archive Release có thể dùng **distribution cert/profile khác**, aps-environment khác hoặc extension profile thiếu App Group. **Kiểm final archive/exported artifact** chứ không chỉ tin thông báo màu xanh trong Signing editor.

### 13.4. Cloud-managed signing và CI

Trong các workflow Xcode Organizer/Xcode Cloud được Apple hỗ trợ, Xcode có thể **cloud sign**. Việc quản trị access vào cloud certificates qua App Store Connect/Developer account cần **least privilege và audit**. Không mặc định remote key có thể export dưới dạng .p12 hoặc mọi third-party CI được dùng cloud signing theo cùng một cách.

## 14. Cấu hình manual signing qua Developer portal

**Manual signing** hữu ích khi team cần repeatable CI, phân vai signing assets, cố định profile names/UUID và kiểm soát nhiều targets. Nó tăng nghĩa vụ bảo trì khi thiết bị/capability/cert thay đổi.

### 14.1. Trình tự đúng

1. Xác định **Team ID, Bundle IDs cho main/extension**, loại distribution, capabilities, App Group.
2. Tạo/kiểm **explicit App IDs** tại Certificates, Identifiers & Profiles.
3. Bật **Push/App Groups/other capabilities** trên đúng App IDs và gán App Group cho các targets.
4. Tạo **Development/Distribution certificate**, hoặc cấu hình cloud-managed workflow. Nếu local CSR, giữ private key ở Keychain được quản lý.
5. Với **Development**, chọn **App ID, development cert(s), registered devices** để tạo profile; với **Ad Hoc**, chọn **distribution cert, App ID và registered devices**; với **App Store Connect**, dùng **distribution cert và App ID** (không có device list).
6. Tạo **profile riêng cho main và Share Extension** phù hợp từng distribution type; download đúng bản mới sau capability changes.
7. Trong Xcode target **Signing & Capabilities**, tắt Automatically manage signing cho các configurations cần manual và chọn đúng **Team, Signing Certificate, Provisioning Profile**.
8. Archive/export, xem **signed entitlements thực**, profile/embedded target và verify on-device/ASC upload theo kênh.

### 14.2. App Store Connect requires explicit App ID

Theo Apple, upload cần **app record** trong App Store Connect và **explicit App ID** phù hợp Bundle Identifier. Profile development wildcard nếu từng đủ để debug **không được suy dùng nguyên cho App Store submission**. Tham khảo [Create an App Store provisioning profile](https://developer.apple.com/help/account/provisioning-profiles/create-an-app-store-provisioning-profile/).

### 14.3. Thêm thiết bị mới cho Ad Hoc

Nếu đã đăng ký UDID D3 sau khi profile **ADHOC_MAIN_OLD** được tạo, profile cũ **không tự có D3**. Regenerate/update profile chứa device được chọn, ký/phân phối lại **cả app chính và các extensions cần Ad Hoc**. Không vá thông tin UDID bên trong file .mobileprovision bằng editor.

### 14.4. Nâng capability cần profile mới

Khi team vừa thêm App Groups/Associated Domains, profile lưu trong CI có thể chưa chứa các quyền. Regenerate đúng profiles sau khi cập nhật App ID, đảm bảo signed claims phù hợp; đừng xóa entitlement khỏi source chỉ để signing build xanh nếu app thật sự cần khả năng đó.

## 15. Những build settings ký cần kiểm theo target và configuration

| Build setting | Vai trò | Dễ sai ở đâu? |
|---|---|---|
| **DEVELOPMENT_TEAM** | Team được chọn | CI dùng team cá nhân, release dùng team công ty. |
| **PRODUCT_BUNDLE_IDENTIFIER** | Bundle ID của target | Extension copy bundle ID của app chính. |
| **CODE_SIGN_STYLE** | Automatic hoặc Manual | Manual Release nhưng CI đợi Xcode tự tạo profile. |
| **CODE_SIGN_IDENTITY** | Loại/danh tính cert ký | Development identity dùng để export phân phối. |
| **PROVISIONING_PROFILE_SPECIFIER** | Chọn tên profile manual | Tên cũ/stale hoặc sai App ID. |
| **CODE_SIGN_ENTITLEMENTS** | Đường dẫn file entitlement input | Release đọc nhầm Debug file hoặc extension file. |
| **CODE_SIGNING_ALLOWED** | Cho phép thực hiện signing trong build | Build artifact unsigned rồi cố cài device. |
| **CODE_SIGNING_REQUIRED** | Yêu cầu ký theo toolchain/target context | Dùng override tùy tiện làm kết quả không đại diện Release. |

### 15.1. File .xcconfig minh họa cho main app

~~~text
// FieldNotes-Release-Manual.xcconfig - chỉ là ví dụ, không có key thật.
DEVELOPMENT_TEAM = ABCDE12345
PRODUCT_BUNDLE_IDENTIFIER = com.example.fieldnotes
CODE_SIGN_STYLE = Manual
CODE_SIGN_IDENTITY = Apple Distribution
PROVISIONING_PROFILE_SPECIFIER = FieldNotes ASC Main RC
CODE_SIGN_ENTITLEMENTS = FieldNotes/FieldNotes.entitlements
~~~

**Không dùng đúng file này để ký Share Extension**: extension cần bundle ID **com.example.fieldnotes.ShareExtension**, file .entitlements riêng và profile **ASC Share RC**. Xcode build settings có **levels/overrides** từ project, target, config, xcconfig và command line; luôn đọc **resolved build settings**, không chỉ một file source.

### 15.2. Debug và Release không có nghĩa distribution channel cố định

Thông thường Debug dùng **development signing**, Release archive dùng **distribution signing**, nhưng việc **chọn method ở Organizer/export** cũng ảnh hưởng signing. App có Release optimization chưa chắc đã là App Store-signed; đừng kiểm chỉ **SWIFT_OPTIMIZATION_LEVEL** rồi kết luận profile.

### 15.3. Build metadata khác entitlement

**CFBundleShortVersionString, CFBundleVersion, iOS Deployment Target và Supported Architectures** là cấu hình phát hành quan trọng nhưng không đồng nghĩa quyền App Groups. Một app có bundle version đúng nhưng signing entitlement sai vẫn có thể bị cấm cài hoặc không dùng được service.

### 15.4. Chọn đúng team ở extension

Xcode có thể cho main và extension sử dụng **các build settings độc lập**. Nếu main TEAM A và extension TEAM B nhưng lại cùng yêu cầu App Group của TEAM A, việc chỉ sửa main Signing editor không giải quyết được extension. Kiểm **từng target/configuration**.

## 16. Quy trình tạo archive rồi phân phối đúng phương thức

~~~mermaid
flowchart TD
    PR["Code freeze + locked Xcode/SDK/team/profile policy"] --> TEST["Build and device tests on Development"]
    TEST --> ARC["Product → Archive (correct scheme/configuration)"]
    ARC --> VALID["Organizer: validate archive + inspect signing"]
    VALID --> METHOD{"Distribution method?"}
    METHOD -- "App Store Connect / TestFlight" --> ASC["Upload, Apple processing/re-signing, testing/review"]
    METHOD -- "Ad Hoc" --> AD["Export correctly signed IPA, registered UDIDs"]
    METHOD -- "Enterprise" --> ENT["Authorized In-House workflow and MDM/trust"]
    METHOD -- "Development" --> DEV["Debugging on permitted devices"]
    ASC --> EVID["Artifact ID + owner + verification + feedback"]
    AD --> EVID
    ENT --> EVID
    DEV --> EVID
~~~

### 16.1. Archive trước, export sau

Trong Xcode, chọn **scheme** chứa main app và extensions tương ứng, chọn run destination thích hợp, rồi **Product → Archive**. **.xcarchive** có app bundle, symbol information và metadata. Từ **Organizer → Distribute App**, chọn **TestFlight & App Store, Ad Hoc/Release Testing, Enterprise hoặc Development/Debugging** theo Xcode version/workflow.

### 16.2. Validation là một gate, không phải security certificate

Xcode/ASC validation giúp phát hiện một số lỗi signing, metadata, SDK và entitlement, nhưng **không chứng minh** runtime permissions đã granted, Share Extension import đúng owner, hay backend an toàn. Sau validation cần **on-device flows, installation/test channel checks và app review**.

### 16.3. Phân phối qua App Store Connect

Để upload, app cần **App Store Connect app record**, đúng explicit App ID/bundle và quyền account. Sau upload, Apple **processing** build; tiếp đó TestFlight internal/external hoặc App Review có bước quản lý riêng. Một build **upload success** chưa mặc định **được App Review chấp nhận hay đã tới toàn bộ người dùng**.

### 16.4. Export Ad Hoc khác app đã được Apple ký lại

Một Ad Hoc IPA cần **certificate/profile cho Ad Hoc và UDIDs**. Không lấy **App Store export IPA** rồi cố cài trực tiếp lên iPhone D4 ngoài TestFlight/Store và gọi là lỗi provisioning của D4: đây là **sai kênh phân phối**, không phải vì Apple Distribution certificate sai.

### 16.5. dSYM và build identity

Để điều tra crash sau TestFlight/App Store rollout, giữ **dSYM/symbols, archive UUID, app build/version, Xcode version và upload evidence**. Một dSYM của archive khác không giúp symbolicate chính xác crash của binary đã phân phối; signing pass không thay symbol/mapping provenance.

## 17. Các lệnh kiểm ký trên macOS (chỉ đọc, dùng trong lab được phép)

**Không chạy các lệnh sau trong STEP 4**; đây là ví dụ cho Mac có Xcode và app artifact thực. Thay mọi path/target bằng dữ liệu dự án được phép, **không in private key**. Những lệnh đọc profile có thể hiện **device UDIDs, certificate metadata**, nên bảo vệ output.

### 17.1. Xem signing identities local Keychain

~~~bash
# Liệt kê identities code signing hợp lệ trong keychain được truy cập.
security find-identity -v -p codesigning
~~~

**Đọc kết quả:** nếu không có Apple Distribution identity hợp lệ và local CI đang dùng manual distribution, nghi **private key/certificate/keychain access**. Đừng paste toàn bộ identity/password/output chứa dữ liệu nội bộ lên issue công khai.

### 17.2. Giải mã provisioning profile để chẩn đoán

~~~bash
# Chỉ profile test do team sở hữu, output được giữ trong môi trường an toàn.
security cms -D -i "/path/to/FieldNotes.mobileprovision"
~~~

Quan sát **UUID, TeamIdentifier, DeveloperCertificates, Entitlements, ExpirationDate, ProvisionedDevices** khi áp dụng. Vì profile chứa metadata nhạy cảm, **redact device IDs và account details** trước khi chia sẻ. Apple lưu ý **plist không phải nguồn chân lý bảo mật duy nhất của profile hiện đại**; đây là cách inspect, không phải phương pháp tạo/chỉnh quyền.

### 17.3. Xem entitlements được ký trong app đã archive/export

~~~bash
# Theo ví dụ Apple TN3125: xuất entitlement claims từ signature.
codesign --display --entitlements - --xml \
  "/path/to/FieldNotes.app" | plutil -convert xml1 -o - -
~~~

Kiểm **application-identifier, get-task-allow, aps-environment, com.apple.security.application-groups** và các capabilities cần dùng. Lặp lại với extension ở **FieldNotes.app/PlugIns/FieldNotesShare.appex** trong artifact tương ứng. Một **.entitlements source XML đúng** nhưng signature cuối claim sai vẫn là lỗi.

### 17.4. Verify signature integrity local

~~~bash
codesign --verify --strict --verbose=2 "/path/to/FieldNotes.app"
codesign --verify --strict --verbose=2 \
  "/path/to/FieldNotes.app/PlugIns/FieldNotesShare.appex"
~~~

**Verify tại Mac là bước inspect**, không thay được thử cài thật trên iOS, profile/device/entitlement compatibility hoặc App Store Connect validation. Với bundle có nested frameworks, phải kiểm **các code objects liên quan**; không phụ thuộc duy nhất một lệnh **--deep** để khẳng định mọi nested sign hợp lệ.

### 17.5. Inspect resolved Xcode build settings

~~~bash
# Chỉ khi đang ở workspace/project của chính bạn:
xcodebuild -showBuildSettings -scheme FieldNotes \
  -configuration Release |
  grep -E 'DEVELOPMENT_TEAM|CODE_SIGN_STYLE|CODE_SIGN_IDENTITY|PRODUCT_BUNDLE_IDENTIFIER|PROVISIONING_PROFILE_SPECIFIER|CODE_SIGN_ENTITLEMENTS'
~~~

Nếu dùng workspace khác hay scheme cần **-workspace/-project**, truyền theo dự án. Output có thể liệt kê nhiều targets; không lấy một dòng **DEVELOPMENT_TEAM** của main làm đại diện cho extension. Xcode có thể in nhiều setting phụ, nên kiểm **theo target/configuration**.

## 18. Phép kiểm signing compatibility nhiều điều kiện

Với một **target T**, **profile P**, **signing identity I** và **distribution method M**, điều kiện kiểu mẫu:

\[
\mathrm{Eligible}(T,P,I,M)=
\mathrm{TeamMatch}\land
\mathrm{AppIDMatch}\land
\mathrm{SignerAllowed}\land
\mathrm{ValidAtTime}\land
\mathrm{MethodMatch}\land
\mathrm{DeviceAllowedIfRequired}\land
\mathrm{EntitlementsAuthorized}.
\]

**Mỗi vế là boolean có ngữ nghĩa riêng.** Với App Store Connect, **DeviceAllowedIfRequired** không đòi UDID vì Store xử lý phân phối; với Ad Hoc phải kiểm UDID. Và **Eligible** theo bảng này chỉ là **mô hình học tập của profile matching**, chưa tính Apple signatures, binary architecture, OS support, bundle resources, App Review và các yếu tố runtime khác.

### 18.1. Swift pure policy skeleton

~~~swift
import Foundation

enum DistributionChannel {
    case development
    case adHoc
    case appStoreConnect
}

struct TargetRequest {
    let teamId: String
    let bundleId: String
    let signerKeyId: String
    let channel: DistributionChannel
    let deviceId: String?
    let requiredAppGroups: Set<String>
}

struct ProfileSnapshot {
    let teamId: String
    let bundleId: String
    let allowedSignerKeyIds: Set<String>
    let channel: DistributionChannel
    let provisionedDevices: Set<String>
    let allowedAppGroups: Set<String>
    let expiresAt: Date
}

func eligible(
    _ request: TargetRequest,
    under profile: ProfileSnapshot,
    at now: Date
) -> Bool {
    guard request.teamId == profile.teamId,
          request.bundleId == profile.bundleId,
          profile.allowedSignerKeyIds.contains(request.signerKeyId),
          request.channel == profile.channel,
          now < profile.expiresAt,
          request.requiredAppGroups.isSubset(of: profile.allowedAppGroups)
    else { return false }

    switch request.channel {
    case .development, .adHoc:
        guard let id = request.deviceId else { return false }
        return profile.provisionedDevices.contains(id)
    case .appStoreConnect:
        return true
    }
}
~~~

**Đây là thuật toán domain để dạy matching, KHÔNG phải code thay Apple validation**. Nó không xét đầy đủ **certificate trust/revocation, app identifier wildcard semantics, push/get-task-allow, DER profile signatures, all entitlements, Apple Developer account roles, device trust hoặc enterprise rules**. Không dùng function này để quyết định bỏ qua iOS provisioning check.

### 18.2. Tại sao tách logic này khỏi UI?

Bạn có thể unit-test các điều kiện team, bundle, device, profile expiry và app group trước khi chạy Xcode. **Policy tests** giúp hiểu sai ở đâu nhưng **không thay ký cryptographic thực** hoặc test cài đặt trên iPhone.

### 18.3. Không lấy timestamp từ máy client làm nguồn sự thật

Fixture dùng ngày giờ để tính điều kiện nhưng quyền cài/chạy theo hệ thống Apple có thể phụ thuộc **time validation, certificate revocation và device policy**. Không “chỉnh ngày điện thoại” để cứu một profile expired; regenerate profile hợp lệ.

## 19. Fixture FieldNotes: Team, certificates, profiles và devices

**Giả định độc lập của bài**, tại thời điểm đánh giá **2026-12-15**. Tất cả IDs và chứng chỉ là **tưởng tượng**, không phải tài nguyên Apple thực. Team **ABCDE12345**; main bundle **com.example.fieldnotes**; extension **com.example.fieldnotes.ShareExtension**; App Group **G = group.com.example.fieldnotes.shared**.

### 19.1. Certificates và key availability

| ID tượng trưng | Loại | Thuộc Team | Private key ở build machine | Trạng thái giả định |
|---|---|---|---|---|
| **DEV-A** | Apple Development | ABCDE12345 | **Có** | Active, valid. |
| **DEV-B** | Apple Development | ABCDE12345 | **Có** | Active, valid nhưng **không được tất cả profiles cho phép**. |
| **DIST-A** | Apple Distribution | ABCDE12345 | **Có** | Active, valid. |
| **DIST-B** | Apple Distribution | ABCDE12345 | **Không** (local) | Certificate valid nhưng chưa có private key local. |
| **DIST-X** | Distribution | ZZZZZ99999 | **Có** | Khác Team; không phù hợp FieldNotes Team A. |

### 19.2. Thiết bị trong fixture

**D1, D2, D3, D4** là nhãn tượng trưng, **không phải UDID thật**. Giả định **D1/D2** được profile Development chọn, **D1/D3** được profile Ad Hoc chọn, còn **D4 không nằm trong bất kỳ device list** ở bảng. Một device có thể đã đăng ký ở portal mà **không được chọn trong profile cụ thể**, vẫn không thể tự suy eligible.

### 19.3. Profile fixtures

| Profile ID | Target/App ID | Channel | Allowed signer | Devices | Allowed capabilities | Expires |
|---|---|---|---|---|---|---|
| **DEV-MAIN** | Main | Development | DEV-A | D1,D2 | App Group G, aps development, get-task-allow=true | 2027-06-30 |
| **DEV-SHARE** | Extension | Development | DEV-A | D1,D2 | App Group G, get-task-allow=true | 2027-06-30 |
| **ADHOC-MAIN** | Main | Ad Hoc | DIST-A | D1,D3 | App Group G, aps production, get-task-allow=false | 2027-06-30 |
| **ADHOC-SHARE** | Extension | Ad Hoc | DIST-A | D1,D3 | App Group G, get-task-allow=false | 2027-06-30 |
| **ASC-MAIN** | Main | App Store Connect | DIST-A | Không theo UDID | App Group G, aps production, get-task-allow=false | 2027-06-30 |
| **ASC-SHARE** | Extension | App Store Connect | DIST-A | Không theo UDID | App Group G, get-task-allow=false | 2027-06-30 |
| **DEV-MAIN-STALE** | Main | Development | DEV-A | D1,D2 | **Không có App Group G** | 2027-06-30 |
| **DEV-MAIN-EXPIRED** | Main | Development | DEV-A | D1,D2 | App Group G, aps development | **2026-11-30** |

Mỗi target còn cần **application-identifier/team matches** được cho là đúng **nếu** target trong cột Target/App ID tương ứng. Profile Main **không cấp quyền cho Extension** dù cùng Team và private key. App Group G phải được **App ID của main/extension cho phép và signed target claim** để flow chia sẻ thực sự hoạt động.

### 19.4. Những điều fixture cố tình tách riêng

- **Certificate valid khác private key local available**: DIST-B có cert nhưng máy không thể local-sign bằng nó.
- **Portal-registered device khác profile-listed device**: cần chọn đúng D1/D3 theo profile.
- **Entitlement allowed khác entitlement claimed**: profile cho G nhưng target không claim G thì feature có thể không hoạt động.
- **Development allowed khác App Store method**: profile Development không biến thành ASC distribution profile khi đổi Xcode scheme.
- **App main và Share Extension là hai authorization scopes**: phải kiểm cả hai để đánh dấu whole-app eligible.

## 20. Giải từng trường hợp signing từ fixture

**Mọi kết quả sau là expected trong mô hình FieldNotes, không phải kết quả iPhone/Apple đã xác nhận.** Giả sử certificate/profile còn hợp lệ, binary không bị sửa, Team/Bundle và entitlements khác đều đúng trừ dữ kiện được nêu.

| Trường hợp | Main profile/identity | Extension profile/identity | Kênh và thiết bị | Kết luận mô hình |
|---|---|---|---|---|
| **C01** | DEV-MAIN / DEV-A | DEV-SHARE / DEV-A | Development trên **D1** | **Đủ điều kiện** cho cả hai targets. |
| **C02** | DEV-MAIN / DEV-A | DEV-SHARE / DEV-A | Development trên **D3** | **Không**: D3 không trong Dev profiles. |
| **C03** | ADHOC-MAIN / DIST-A | ADHOC-SHARE / DIST-A | Ad Hoc trên **D3** | **Đủ điều kiện** theo profile/device. |
| **C04** | ADHOC-MAIN / DIST-A | ADHOC-SHARE / DIST-A | Ad Hoc trên **D2** | **Không**: D2 không trong Ad Hoc profiles. |
| **C05** | ASC-MAIN / DIST-A | ASC-SHARE / DIST-A | Upload App Store Connect | **Đúng hướng** signing; còn build/ASC validation. |
| **C06** | ASC-MAIN / DIST-A | ASC-SHARE / DIST-A | Sideload IPA trực tiếp lên D4 | **Sai kênh**; ASC profile không cấp direct-install Ad Hoc. |
| **C07** | DEV-MAIN-STALE / DEV-A | DEV-SHARE / DEV-A | Development D1, app yêu cầu G | **Không**: main claim G ngoài allowlist. |
| **C08** | DEV-MAIN / DEV-B | DEV-SHARE / DEV-A | Development D1 | **Không**: main profile chỉ cho DEV-A. |
| **C09** | DEV-MAIN-EXPIRED / DEV-A | DEV-SHARE / DEV-A | Development D1 ngày 2026-12-15 | **Không**: main profile hết hạn 2026-11-30. |
| **C10** | ASC-MAIN / DIST-B | ASC-SHARE / DIST-A | Local manual signing | **Không ký được main local**: DIST-B thiếu private key và không có trong profile. |
| **C11** | ASC-MAIN / DIST-X | ASC-SHARE / DIST-X | Upload bằng Team ABCDE12345 | **Không**: khác Team/cert authorization. |
| **C12** | ASC-MAIN / DIST-A | **DEV-SHARE / DEV-A** | Upload ASC | **Không**: extension dùng Development profile/identity. |

### 20.1. Trạng thái “đủ điều kiện” chưa là “cài đặt PASS”

C01/C03/C05 chỉ có **profile/certificate/entitlement matching** trong fixture. Cài trên thiết bị còn cần **platform OS support, binary architecture, app trust/Developer Mode, code signature integrity, device state và Xcode/store processing**. Không ghi **INSTALLED_SUCCESS** nếu chưa có device run thật.

### 20.2. Profile của app chính không thay extension

C12 có main app đúng App Store profile nhưng extension vẫn dùng DEV-SHARE. Một bước kiểm chỉ inspect main app có thể **false-positive**. Hãy kiểm cả executable extension, profile, get-task-allow và embedded code signatures.

### 20.3. Lỗi thiếu private key khác lỗi profile hết hạn

C10 thất bại tại **local signing identity setup** trước khi có IPA hợp lệ, còn C09 là **expired authorization**. Không xử lý cả hai bằng cách “tạo certificate mới” mà không xác định nguyên nhân; certificate mới có thể làm profile hiện tại càng không khớp.

## 21. Application identifier, App Group và Share Extension chạy qua những lớp nào?

Trong fixture, user chia sẻ text từ ứng dụng ngoài vào **FieldNotesShare**. Extension ghi vào container **G**, còn app chính mở container và nhập vào local source of truth. Để hoạt động:

1. **Main App ID** cho phép **G** trong Developer account.
2. **Share Extension App ID** cũng cho phép **G**.
3. **Main profile** và **Extension profile** đều authorize G cho đúng build channel.
4. **Signed entitlements** của cả hai executables claim G.
5. Runtime mở đúng container bằng API được hỗ trợ; dữ liệu có **owner/session checks**.

### 21.1. Nếu G có trong profile nhưng không signed?

Profile cho G không đồng nghĩa executable claim G. Nếu extension source đã mất capability ở Release config và signature không chứa G, **shared container access** có thể thất bại dù các profile vẫn đúng. Xem **codesign --display --entitlements** trên final extension để phát hiện.

### 21.2. Nếu G signed nhưng profile không cho?

**DEV-MAIN-STALE** thiếu G; main signature claim G làm các giá trị entitlement không tương thích. Cần **bật App Group ở App ID và regenerate/refresh provisioning profile**, không xóa group khỏi extension khi sản phẩm thật sự cần chia sẻ.

### 21.3. App Groups không phân quyền theo username

Một Shared App Group container có thể tồn tại qua session switch. USER-A ghi nội dung nhạy cảm, USER-B login không được tự thấy nội dung A; signing chỉ cấp quyền process truy cập container, **không bảo vệ owner-level business authorization**.

### 21.4. Phân phối app chính sang Team mới

Khi Team ID đổi, **App ID prefix/App Groups/Keychain Sharing** có thể phải chuyển/được Apple hỗ trợ theo điều kiện. **App transfer/entitlement migration** cần kế hoạch riêng: test user cũ/đã cài, dữ liệu mã hóa/Keychain, extension, Universal Links, APNs; không coi đổi Team là một PR build setting thuần túy.

## 22. Push Notifications: ba đường xác thực khác nhau

Để FieldNotes nhận push, cần:

- **App signing:** Bundle ID/Team/App ID, profile cho phép và signed **aps-environment** đúng kênh.
- **APNs provider authentication:** backend dùng **APNs token-based .p8 key** hoặc **APNs certificate** theo Apple, quản lý key ID/team/topic và môi trường.
- **User/device runtime:** app đăng ký remote notifications, nhận device token và xử lý **authorization state** cho hiển thị notifications; OS/lifecycle/Focus/policy có thể ảnh hưởng hiển thị.

### 22.1. Production vs development environment

Development signing thường gắn **aps-environment=development**. Distribution phù hợp App Store/TestFlight/Ad Hoc thường gắn **production**. Nếu client token thuộc một môi trường nhưng backend gửi sang APNs endpoint khác, push có thể thất bại **dù app cài được**. Đây là **service configuration issue**, không nhất thiết invalid code signature.

### 22.2. APNs auth key không ký IPA

Key **.p8** APNs dùng backend xác thực với APNs **không phải** Apple Distribution private key và **không nên nhúng vào client**. Tương tự, App Store Connect API key phục vụ upload/automation API, không thay profile/certificate.

### 22.3. Runtime permission độc lập

App có entitlement đúng nhưng user chọn **Denied** cho notifications thì UI phải có degraded mode. Ngược lại, app thiếu aps-environment có thể không đăng ký remote push được dù quyền hiển thị notifications đã được cấp. Test cần phân biệt **SIGNING_ELIGIBILITY, APNS_SERVICE, USER_AUTHORIZATION**.

### 22.4. Extension không tự cần Push entitlement của app chính

Vì FieldNotesShare trong fixture **không nhận APNs trực tiếp**, không sao chép aps-environment từ main sang extension chỉ để hai XML giống nhau. Cấp quyền tối thiểu cho từng executable giúp audit và tránh entitlement mismatch.

## 23. Entitlement ngoài App Group: những bẫy phụ thuộc dịch vụ

### 23.1. Associated Domains

Một signed entitlement có **applinks:example.com** không đủ để Universal Links hoạt động: website phải triển khai **apple-app-site-association**, SSL/TLS và content format/association phù hợp. Nếu Universal Links fail nhưng signing đúng, cần kiểm **domain configuration/caching/OS routing**, không tạo thêm distribution cert.

### 23.2. Keychain Sharing

Keychain access groups gắn prefix/Team và entitlements; app cũ chuyển team/bundle có thể không truy cập item cũ. Không lưu refresh token vào một App Group file chung chỉ để tránh keychain entitlement lỗi; dùng Keychain và **migration/transfer policy hợp lệ**, bảo vệ owner/session.

### 23.3. iCloud/CloudKit

Capability trong Developer account và signed entitlements cần phù hợp **CloudKit container/environment**. Sandbox/development vs production CloudKit schema có thể khác; test database/record owner, không dùng một user iCloud có quyền cao để suy production build sẽ chạy cho mọi người.

### 23.4. Sign in with Apple

Apple ID/credential identity flow yêu cầu **registered identifier, capability/service setup và backend validation**. Nếu login fail sau đổi Team hoặc bundle, kiểm **identifier/service config, entitlement, nonce/state, tokens và transfer procedures**, không mặc định do certificate code signing hết hạn.

### 23.5. Managed entitlements

Một số quyền như CarPlay/multicast networking cần **Apple approval** và có thể chỉ xuất hiện cho một số distribution methods. Nếu Developer profile cho capability nhưng ASC không cho, **không dùng Developer profile để upload** nhằm bypass review.

## 24. Archive/export với nhiều code targets

Một app bundle có thể chứa **Share Extension, Notification Service Extension, Watch app/extension, App Clip, embedded frameworks**. Chúng không nhất thiết cần **cùng entitlement set**; những executables có Bundle ID/app services riêng cần profile/identity thích hợp.

### 24.1. Ký nested content đúng thứ tự

Để xử lý manual re-sign trường hợp cực kỳ đặc biệt, Apple lưu ý ký nested executable items trước rồi app mẹ cuối; **framework không nên bị nhồi entitlements/profiles của app**. Trong thực tế iOS, **Apple khuyến nghị ký bằng Xcode**, không dựng script codesign -f --deep rồi hy vọng framework đã đúng. Xem [Using the latest code signature format](https://developer.apple.com/documentation/xcode/using-the-latest-code-signature-format).

### 24.2. Extension cần một profile tương thích riêng

Main có ASC-MAIN và extension có ASC-SHARE trong fixture. Nếu extension vẫn chứa DEV-SHARE hay group ID không được profile cấp, archive/export có thể thất bại hoặc bị validation reject. Kiểm **signed entitlements** của extension bằng codesign ngay sau export.

### 24.3. App Clip là app identity/entitlement scope riêng

Nếu có App Clip, phải đọc Apple docs về App Clip ID/provisioning/capabilities và quan hệ app mẹ. Không copy production main app profile cho mọi child target. Tương tự WatchKit/watchOS có rules/platform profiles riêng.

### 24.4. Chữ ký bị invalid sau chỉnh sửa IPA

Thay một resource hoặc sửa **Info.plist** bên trong signed .app sau export có thể phá chữ ký. Đừng unzip IPA, patch URL rồi zip lại và gọi đó là một bản release hợp lệ. Phải thay config **trước signing/export** và rebuild/re-sign theo Xcode workflow được hỗ trợ.

## 25. Troubleshooting theo thời điểm lỗi

| Khi nào lỗi? | Triệu chứng thường gặp | Kiểm đầu tiên |
|---|---|---|
| **Xcode signing preparation** | No profiles found, team inaccessible | Account role, App ID, bundle, automatic/manual mode. |
| **Local codesign** | Signing certificate missing/no private key | Keychain signing identity, local vs cloud signing method. |
| **Archive** | One target cannot sign | Extension/child target profile & entitlements. |
| **Export Ad Hoc** | Profile không có devices/invalid | Ad Hoc method, UDIDs, certificate and profile expiry. |
| **Direct device install** | Installation/provisioning validation failed | Device list, app signature, profile validity, Developer Mode/trust as applicable. |
| **App Store Connect upload** | Invalid signing/provisioning/bundle/capability | Distribution/App ID, child targets, ASC account policy. |
| **TestFlight processing** | Build processing failure/warning | ASC records, upload processing details, SDK/export method. |
| **Runtime capability** | Shared container unavailable, push token missing | Actual signed entitlement + service config/user authorization. |
| **Certificate rotation** | Profile suddenly invalid | Revoked/expired cert, regenerate/update profiles. |

### 25.1. “No profiles for bundle ID” không đồng nghĩa “tạo cert mới”

Có thể thiếu **registered App ID**, thiếu profile cho đúng configuration/method, role không đủ hoặc bundle identifier sai. Một cert mới không sửa App ID hay entitlement mapping. Kiểm **What/How** trước khi sửa **Who**.

### 25.2. “Missing private key” không chữa bằng download lại .cer

File **.cer** có public key, private key nằm ở **Keychain do CSR/Xcode sinh** hoặc trong cloud signing workflow. Phải lấy identity đúng từ secure store/approval hoặc tạo cert phù hợp rồi cập nhật profiles. **Không xin private key qua chat**.

### 25.3. “Invalid entitlements” cần so ba nguồn

Đối chiếu **target Signing & Capabilities/source .entitlements**, **provisioning profile Entitlements allowlist** và **signed entitlements trên archive/export**. Nếu extension khác main thì kiểm **mỗi executable**. Đừng tắt capability quan trọng chỉ để hết lỗi mà làm app mất tính năng.

### 25.4. “App works in Debug but not in TestFlight”

Development và ASC builds có **signer, profiles, get-task-allow, aps-environment, network service config, optimization, backend environment** khác. Có thể code signing hoàn toàn đúng nhưng lỗi là APNs production backend hoặc runtime permission. Xác định **lớp lỗi** bằng actual logs/installation/processing phase.

### 25.5. Lỗi device trust hoặc Developer Mode

Trên iOS hiện đại, deployment development có thể yêu cầu **Developer Mode/device trust/pairing** theo OS/Xcode. Một lỗi phát triển trên D1 có thể không phải profile; kiểm cách cài, OS/device settings **đúng quy trình Apple**, không hướng dẫn người dùng tải cấu hình lạ hay bỏ bảo mật thiết bị.

## 26. Certificate hết hạn, revoke và rotation: đừng xử lý theo cảm tính

### 26.1. Phân biệt chứng chỉ App Store với In-House

Apple nêu rằng khi **iOS App Store distribution certificate** hết hạn/revoked, **app đang phát hành trên App Store thường không bị ảnh hưởng nếu membership vẫn hợp lệ**, nhưng build mới/update không thể upload bằng certificate invalid; một số build đã upload chưa review có thể bị đánh Invalid Binary nếu cert revoked. Với **In-House distribution certificate**, hết hạn/revoke có thể khiến apps nội bộ đã cài **không chạy được**. Xem [Apple — Certificates overview](https://developer.apple.com/help/account/certificates/certificates-overview/).

### 26.2. Expired profile và revoked certificate khác nhau

Một profile có **ExpirationDate** và chứa cert(s). Khi cert bị revoke, profiles chứa cert đó có thể **invalid**. Không “gia hạn” bằng cách sửa ngày trong profile; **reissue/regenerate profile** qua Developer account/Xcode, ký lại artifact nếu cần, theo kênh phân phối.

### 26.3. Inventory trước khi rotation

Ghi **certificate type, issuer/serial/fingerprint, Team, expiration, private-key custody, referenced profiles, channels, child targets và owning CI jobs**. Không revoke cert production đang phục vụ Enterprise rollout khi chưa có **re-signing/redeployment strategy** và người có quyền chấp thuận.

### 26.4. Cloud-managed rotation

Apple hỗ trợ rotation cloud-managed certificates trong workflow được Apple quản lý, có thể tự tạo certificate mới theo điều kiện khi gần hết hạn. Tuy nhiên team vẫn cần theo dõi **role, signing access, profile validity và distribution output**; đừng coi cloud-managed là không cần vận hành.

### 26.5. Incident key compromise

Nếu private key **.p12** bị lộ, xử lý như **security incident**: hạn chế truy cập, điều tra phạm vi signing, quyết định revoke theo tác động kênh, tạo identity mới, regenerate profiles, phát/redeploy artifact hợp lệ và theo dõi user impact. Không chỉ đổi password file .p12 đã bị leak rồi xem như key an toàn.

## 27. Vận hành signing an toàn trong CI

CI có thể dùng **Xcode Cloud, cloud-managed signing qua workflow Apple hỗ trợ**, hoặc **local signing identity trên macOS runner**. Các hệ thống khác nhau về secrets/roles và khả năng network; chọn theo thực tế.

### 27.1. Mô hình local manual CI

1. Dùng macOS runner quản lý, **Xcode build và Apple Developer Team** cố định.
2. Truy cập encrypted secret store qua short-lived authorization để lấy **.p12 + password** và profiles cần thiết.
3. Import vào **temporary keychain** có permissions hạn chế; không in private key, không commit secrets.
4. Chạy build/archive/export theo **release scheme/configuration và correct target profiles**.
5. Kiểm codesign/provisioning/entitlements cho **main/extension**, rồi upload qua approved App Store Connect auth.
6. Lưu **archive hash, Xcode version, Git commit, profile IDs, cert fingerprints, signing audit trail** đã redacted.
7. Dọn **temp keychain, .p12 files, caches và build agent workspace** theo secret hygiene policy.

### 27.2. Xcode Cloud

Xcode Cloud có workflow **cloud-managed signing**, giúp không cần tự giữ distribution private key trong mọi CI job. Vẫn phải quản lý **Apple team roles, access to cloud-managed certs, App IDs/capabilities, profile renewal và artifact evidence**.

### 27.3. App Store Connect API key khác signing key

**App Store Connect API key** dùng để xác thực upload/app management automation theo role. Hệ thống cần tách **who may upload** khỏi **who may issue/revoke signing certificates**. Một API key **.p8** bị lộ là sự cố credential dù nó không tự là identity code signing.

### 27.4. Không bật “codesign -s -” cho production iOS

**Ad hoc code signature** theo nghĩa kỹ thuật của lệnh **codesign -s -** (không certificate) **khác hoàn toàn** với **Ad Hoc distribution** của Apple. Đừng nhầm hai chữ “ad hoc” để tạo IPA release; iOS device/App Store có authorization rules riêng.

### 27.5. Reproducible nhưng không lộ secrets

Pin **Xcode/SDK, dependencies, scheme, export method, app/extension bundle IDs, target capabilities**. Có thể audit bằng **certificate fingerprint/profile UUID/expiration** thay vì ghi nguyên **.p12, UDIDs và API keys** vào logs. Nếu profile được tạo tự động, chụp metadata **sau khi signing** để tránh số liệu không đúng thực tế.

## 28. Phân biệt lỗi signing và lỗi dịch vụ sau cài đặt

Ví dụ một app TestFlight đã cài thành công mà **Push Notifications không nhận**. Root cause có thể là **token thuộc APNs environment không khớp server**, **user denied**, **APNs provider credentials**, **bundle topic** hoặc **notifications scheduling**, chứ không nhất thiết profile invalid. Tương tự, Universal Links có thể fail vì **AASA file**, không phải signed Associated Domains entitlement.

### 28.1. Phân loại có thể hành động

| Bucket | Điều kiện điển hình | Chẩn đoán |
|---|---|---|
| **CERT_IDENTITY_MISSING** | Local cert/private key không khớp hoặc Keychain inaccessible | security find-identity, CI keychain permissions. |
| **PROFILE_NO_MATCH** | Bundle/team/channel/device sai | Profile who/what/where, resolved build settings. |
| **PROFILE_EXPIRED_REVOKED** | Profile hết hạn hoặc cert revoked | Apple account status, expiry metadata. |
| **ENTITLEMENT_NOT_AUTHORIZED** | Signed claims vượt profile allowlist | codesign entitlements vs profile entitlements. |
| **NESTED_CODE_MISMATCH** | Main đúng, Share Extension sai | Inspect từng .appex/framework, profile/cert per target. |
| **DISTRIBUTION_METHOD_WRONG** | ASC IPA sideload như Ad Hoc | Correct export method/Store or TestFlight path. |
| **DEVICE_TRUST_OR_OS** | Developer Mode/pairing/OS compatibility | Device logs and official deployment instructions. |
| **SERVICE_CONFIG_RUNTIME** | App cài, push/links/service thất bại | APNs environment/AASA/User consent/backend. |
| **ASC_PROCESSING_REVIEW** | Upload thành công nhưng build chưa phân phối | App Store Connect status/metadata/review. |

### 28.2. Không sửa bằng một cert mới nếu nguyên nhân là device list

Nếu Ad Hoc **ADHOC-MAIN** cho D1,D3, việc tạo DIST-B sẽ không thêm D2. Chọn đúng devices rồi regenerate **main và extension** profiles theo approval; CI cần signer tương thích với profiles mới.

### 28.3. Không xử lý runtime denied bằng tăng entitlement vô hạn

Ngay cả khi signing hợp lệ, iOS có thể áp **user consent, privacy purpose strings, network restrictions và app lifecycle policies**. Cấp entitlement nhiều hơn không làm permission prompt thành Authorized, còn có thể tăng bề mặt bảo mật.

## 29. Threat model signing iOS và quyền kiểm soát khóa

Signing bảo vệ chuỗi **developer identity → artifact → iOS/App Store**, nhưng có những tấn công không bị ngăn chỉ bằng một signature hợp lệ: private key bị lộ, developer account bị takeover, CI được phép ký code không review, extension có quyền App Groups quá rộng, hoặc phiên bản đã được ký chứa logic xấu.

### 29.1. Tài sản nhạy cảm

| Tài sản | Mức bảo vệ mong muốn | Vì sao |
|---|---|---|
| **Apple Developer Account** | MFA, least privilege, alert thay role/cert | Có thể quản lý identities/profiles/capabilities. |
| **Distribution signing private key/.p12** | Encrypted secret store, access audit, rotation plan | Có thể ký giả artifact đại diện Team theo scope. |
| **App Store Connect API key** | Scope upload/API tối thiểu, rotate/revoke | Có thể gửi/quản trị builds theo role. |
| **APNs provider auth key** | Chỉ backend secret manager | Có thể gửi push theo authorization; không phải IPA signer. |
| **Provisioning profiles** | Quản lý phiên bản, privacy metadata/UDIDs | Cho biết danh tính, devices và quyền; không chứa private key. |
| **Signed archive/IPA** | Immutable artifact + checksum, controlled distribution | Ngăn nhầm RC/extension/method hoặc file bị thay. |
| **Entitlement/capability policy** | Reviewed change requests | Quyền privileged access rộng có thể lộ dữ liệu. |

### 29.2. Least privilege cho extension

Share Extension cần **App Group G**, không tự cần Push/CloudKit/Keychain privileges của main. Ít quyền giúp giảm rủi ro, tránh invalid entitlement values và giúp reviewer hiểu chính xác lý do truy cập container.

### 29.3. Tách build và release approval

Một CI job có thể compile IPA nhưng không nên tự có tất cả quyền **tạo/revoke production certificate** hoặc tự approve phát hành nếu chính sách yêu cầu review. Kiểm **protected branches, signed commit/build provenance, authorized signing jobs, approvers, secret audit và artifact integrity**.

### 29.4. Chứng chỉ hợp lệ không chứng minh code an toàn

Nếu source chứa hardcoded token, xóa local notes hoặc gọi HTTP insecure, binary vẫn có thể được ký hợp lệ. Signing là **supply-chain/authentication control**, không thay code review, App Store privacy compliance, data storage/cryptography và runtime security tests.

## 30. Yêu cầu App Store Connect năm 2026 và phân biệt các phiên bản

**Đối chiếu tại ngày 15/12/2026**: Apple công bố kể từ **28/04/2026**, apps upload lên App Store Connect phải được build bằng **Xcode 26 trở lên** và SDK phù hợp **iOS 26/iPadOS 26** hoặc platform SDK 26 tương ứng. Apple cũng nêu từ **09/09/2026** ứng dụng iOS/iPadOS upload phải **target iOS 13 trở lên**. Những chính sách này **có thể được Apple cập nhật trong tương lai**; kiểm lại ngay trước release từ [Apple Upcoming Requirements](https://developer.apple.com/support/upcoming-requirements/).

### 30.1. Ba khái niệm khác nhau

| Khái niệm | Ý nghĩa | Có phải signing entitlement? |
|---|---|---|
| **Xcode/iOS SDK version** | Toolchain và headers/framework dùng để build | Không. |
| **iOS deployment target** | OS tối thiểu app dự kiến hỗ trợ | Không. |
| **Apple Distribution signing/profile** | Xác thực code và cấp quyền distribution | Có liên quan trực tiếp tới signing. |

App build bằng **Xcode 26 SDK iOS26** vẫn có thể có deployment target **iOS 16** nếu framework/project support. Một IPA có Development profile **không trở thành ASC-compliant chỉ vì build bằng Xcode26**; cả toolchain và signing/capabilities/store metadata phải đúng.

### 30.2. Không coi upload thành publication

**Archive → Validate → Upload → Processing → TestFlight/Review → Release** là các state khác nhau. Build có thể upload thành công nhưng **processing invalid** hoặc TestFlight được phân phối có hạn trước khi App Review hoàn tất. Mọi status phải gắn **App Store Connect build number và processing record**, không chỉ log xcodebuild exit 0.

### 30.3. Kênh TestFlight không yêu cầu UDID Ad Hoc

Từ App Store Connect, TestFlight cho phép phân phối beta theo chính sách Apple. Không đăng ký UDID của mọi external tester vào Ad Hoc profile, cũng không đưa developer certificate lên web tải IPA cho người dùng phổ thông.

## 31. Bằng chứng signing cần lưu theo từng artifact

Một báo cáo tốt phải cho reviewer trả lời: **Bản nào đã ký, ai/Team nào cấp, profile nào được dùng cho main/extension, entitlements nào thực sự signed, kênh phân phối nào, và test trên device nào?**

### 31.1. Evidence manifest minh họa, chưa phải kết quả thực

~~~yaml
isSynthetic: true
runId: SIGN-RUN-001
buildId: FIELDNOTES-IOS-RC01
gitCommit: TO_BE_FILLED
xcodeVersion: TO_BE_DETECTED
sdkVersion: TO_BE_DETECTED
teamId: ABCDE12345
distribution: APP_STORE_CONNECT
mainTarget:
  bundleId: com.example.fieldnotes
  profileId: ASC-MAIN
  signerId: DIST-A
  signedAppGroup: group.com.example.fieldnotes.shared
  apsEnvironment: production
  getTaskAllow: false
extensionTarget:
  bundleId: com.example.fieldnotes.ShareExtension
  profileId: ASC-SHARE
  signerId: DIST-A
  signedAppGroup: group.com.example.fieldnotes.shared
actualSigning: NOT_EXECUTED
actualUpload: NOT_EXECUTED
testResult: NOT_RUN
artifacts:
  archiveUri: TO_BE_UPLOADED
  ipaSha256: TO_BE_CALCULATED_FROM_FINAL_BYTES
  profileInspection: TO_BE_ATTACHED
privacyClassification: SYNTHETIC_NO_USER_ACCOUNTS
~~~

**Đây là template bằng chứng**, không có file IPA và không có mã hash thật. Khi chạy thực, cần kiểm **signature/profile/entitlements trong artifact cuối**, artifact URI truy xuất được, checksum đúng bytes và Apple Store processing status. Không gán **PASS** chỉ vì đã điền expected fields.

### 31.2. Mỗi target một dấu vết

Main có thể đúng nhưng Share Extension sai; evidence nên có **target, bundle ID, profile UUID, cert fingerprint, signature verification result và entitlements claim** cho mỗi executable có quyền cần audit. Tránh log full provisioning profile nếu chứa UDIDs của tester chưa được phép chia sẻ.

### 31.3. Không hash trước khi sửa artifact

Nếu team thay Info.plist/entitlements hoặc export theo method khác sau khi lấy checksum, checksum cũ không còn đại diện file đã phân phối. Hash **final IPA bytes** và lưu **archive ID và exported artifact ID** riêng vì quá trình export có thể re-sign/repackage.

### 31.4. Không tự tạo “ký thành công” từ policy calculation

Một hàm pure Swift trả **eligible=true** trên fixture không chứng minh Apple đã ký certificate, build pass hay iPhone cài app. Evidence signing phải đến từ **tool/actual bundle inspection**, còn test policy là **kỳ vọng**.

## 32. Chọn regression testing theo kênh phân phối

| Nhóm test | Development trên registered device | Ad Hoc | TestFlight/App Store Connect | Enterprise |
|---|---|---|---|---|
| Certificate + Team | Có | Có | Có, cùng ASC validation | Có, theo Enterprise program |
| Bundle ID/App ID | Có | Có | Có, gồm ASC record | Có |
| Device list | Đúng UDID | Đúng UDID | **Không** dùng Ad Hoc UDID list | Theo cơ chế trust/MDM, không Ad Hoc list |
| Entitlement match | Signed vs allowed | Signed vs allowed | Signed vs allowed + Apple processing | Signed vs allowed |
| get-task-allow | Development thường true | Distribution false | Distribution false | Theo distribution policy |
| Push environment | Development | Production | Production | Theo app/channel service setup |
| Extension signing | Check riêng | Check riêng | Check riêng | Check riêng |
| Install/run acceptance | On physical device | On registered device | TestFlight/Store install | Managed/internal deployment |
| Certificate rotation effect | Developer/profile renewal | IPA re-sign/redeploy | App Store installed apps thường không phụ thuộc cert local mới | Có thể làm apps nội bộ đang cài ngừng chạy |

### 32.1. Release candidate không giống debug build

Để quyết định phát hành, cần **Release-like ASC-signed archive và TestFlight** cho luồng chính. Ad Hoc có thể là bước thử cài trên thiết bị chọn trước, nhưng không thể thay hoàn toàn **ASC processing, TestFlight service configuration và final entitlements**.

### 32.2. Kiểm cả paths người dùng thật

Sau khi cài TestFlight, kiểm **cold launch, login, local note save, Share Extension import, App Group owner isolation, APNs production token và permission denied/deep link**. Signing eligibility PASS không chứng minh những hành vi này.

### 32.3. Thiết bị và bản build phải đồng nhất

Đừng test Development IPA trên D1 rồi gắn ảnh screenshot đó vào báo cáo “ASC-RC01 TestFlight PASS”. Kết quả cần ghi **install channel, app build, OS version, device, user state và timestamp**.

## 33. Ma trận 56 tình huống kiểm thử signing iOS

**E01–E56 là thiết kế acceptance tests**, không phải 56 lần thực thi. Những trường hợp có chữ **Accept/Reject** mô tả kỳ vọng từ profile/entitlement policy hoặc kết quả cần kiểm trên thiết bị theo scope. Để xác nhận thật, cần **Mac/Xcode, Apple signing resources được cấp phép, archive và device/TestFlight**.

| ID | Điều kiện kiểm thử | Expected hoặc oracle |
|---|---|---|
| **E01** | Apple Development cert hợp lệ và private key có trong local Keychain | Có local identity để ký Development nếu profile cũng phù hợp. |
| **E02** | Chỉ cài .cer, private key không còn trên Mac | Local signing identity **không đủ**. |
| **E03** | Certificate trong profile không trùng certificate ký | Reject/signing configuration fail. |
| **E04** | Certificate Team ZZZZZ99999 ký app Team ABCDE12345 | Team/signer mismatch → Reject. |
| **E05** | Distribution certificate hợp lệ nhưng thiếu private key local | Local manual signing không thể hoàn thành; kiểm cloud workflow riêng. |
| **E06** | APNs auth key .p8 được nhập thay code-signing private key | Không phải identity để ký IPA. |
| **E07** | App Store Connect API key dùng như certificate | Không được; API auth ≠ code signing. |
| **E08** | Development cert dùng cho ASC distribution profile | Mismatch method/cert type → Không hợp lệ. |
| **E09** | DEV-MAIN profile, main bundle đúng, DEV-A, device D1 | Eligible nếu entitlements/profile/time đúng. |
| **E10** | DEV-MAIN, DEV-A, device D3 | Reject vì D3 không được profile liệt kê. |
| **E11** | ADHOC-MAIN và ADHOC-SHARE, DIST-A, device D3 | Eligible theo profile/device, chưa là install PASS. |
| **E12** | ADHOC-MAIN và ADHOC-SHARE, DIST-A, device D2 | Reject vì D2 không được Ad Hoc profiles liệt kê. |
| **E13** | ASC-MAIN và ASC-SHARE với DIST-A upload ASC | Đúng signing direction, còn Apple processing. |
| **E14** | ASC IPA sideload trực tiếp trên D4 | Không suy install được; phải qua Store/TestFlight hoặc đúng Ad Hoc channel. |
| **E15** | DEV-MAIN-EXPIRED sử dụng ngày 2026-12-15 | Reject vì hết hạn 2026-11-30. |
| **E16** | Profile bị sửa ExpirationDate bằng text editor | CMS signature invalid; không “gia hạn” được. |
| **E17** | App claim G, main DEV-MAIN profile allow G | Entitlement G đủ điều kiện theo profile main. |
| **E18** | App claim G, DEV-MAIN-STALE không allow G | Entitlement mismatch, cần regenerate. |
| **E19** | Profile allow G nhưng signed entitlements không claim G | Không suy app có quyền dùng shared container. |
| **E20** | Signed entitlement có G và profile allow H khác G | Không phù hợp; không dùng H thay G. |
| **E21** | Release app claim get-task-allow=true nhưng profile false | Không phù hợp release signing policy. |
| **E22** | Development main aps=development và profile DEV-MAIN cho phép | Phù hợp signing fixture, backend phải dùng APNs environment tương ứng. |
| **E23** | ASC main aps=development nhưng ASC-MAIN chỉ production | Entitlement mismatch/environment sai. |
| **E24** | Profile cho quyền extra capability mà app không claim | Không bắt app claim quyền dư; audit privilege. |
| **E25** | Main app signed ASC-MAIN nhưng extension DEV-SHARE | Whole-app export/validation fail. |
| **E26** | Main/Share đúng App ID riêng và cùng G | Đủ nền tảng signing cho App Group shared flow. |
| **E27** | Extension dùng bundle ID của main | Wrong App ID/identity mapping, fix target settings. |
| **E28** | Extension không claim G dù main claim G | Không thể suy extension đọc được App Group. |
| **E29** | App Group chứa note USER-A, USER-B đăng nhập | Signing không thay owner isolation; phải bảo vệ dữ liệu. |
| **E30** | Main có Push entitlement nhưng backend APNs key sai | Signing có thể pass, push service fail. |
| **E31** | Main App Group đúng nhưng container API trỏ group khác | Runtime access fail; không tự là profile lỗi. |
| **E32** | Associated Domains entitlement đúng, website AASA thiếu | Universal Links có thể fail ở service configuration. |
| **E33** | Xcode automatic signing dùng đúng Team/capabilities | Verify actual generated cert/profiles sau signing. |
| **E34** | Manual signing Release vẫn chọn Dev profile | Build/export should reject or fail validation. |
| **E35** | Xcode Archive có main/extension nhưng export chỉ main profile đúng | Phát hiện extension signature/profile mismatch. |
| **E36** | Source .entitlements đúng, final signature G mất | Final artifact entitlement test fail. |
| **E37** | Xcode project có Team A nhưng resolved setting extension Team B | Per-target audit phát hiện mismatch. |
| **E38** | CI không truy cập được temporary keychain | CERT_IDENTITY_MISSING, không tạo fake signature. |
| **E39** | CI dùng cloud signing nhưng script đợi local .p12 | Workflow mismatch; sửa method/permissions. |
| **E40** | IPA sau export bị patch Info.plist rồi phát | Signature integrity phải được re-verified/rebuild hợp lệ. |
| **E41** | Development profile hết hạn | Regenerate/deploy theo approved flow; không bypass time check. |
| **E42** | Distribution cert được revoke | Profiles chứa cert có thể invalid; cần update/re-sign. |
| **E43** | App Store cert hết hạn nhưng app đã phát hành trên Store | Theo Apple, existing Store apps thường không bị ảnh hưởng nếu membership valid. |
| **E44** | Enterprise In-House certificate revoke | Internal installed apps có thể ngừng chạy; cần incident plan. |
| **E45** | Private key .p12 xuất hiện trong Git repo | Security incident, revoke/rotate theo risk review; secret removal alone insufficient. |
| **E46** | Profile upload chứa tester UDIDs trong public logs | Privacy security failure, redact/restrict. |
| **E47** | App Store Connect API key có quyền upload bị leak | Revoke/rotate credential; không nhầm distribution private key. |
| **E48** | Update App ID capabilities nhưng vẫn dùng cached profile cũ | Refresh/regenerate và verify signed entitlements. |
| **E49** | Debug app chạy D1 nhưng Release TestFlight push fail | Phân loại signing vs APNs production/permission. |
| **E50** | iOS Simulator build thành công | Không là bằng chứng device signing/provisioning. |
| **E51** | TestFlight processing build thành công | Chưa là App Review/public release approval. |
| **E52** | App Store Connect báo build signing invalid | Ghi processing state, bundle/cert/profile/entitlement audit. |
| **E53** | Evidence manifest chưa có actual IPA URI/hash | **NOT_VERIFIED**, không ghi PASS. |
| **E54** | Test runner lỗi device trust/Developer Mode | ENV/DEVICE_BLOCKED trước khi kết luận app signing fail. |
| **E55** | RC-02 fix vấn đề của RC-01 | Tạo run mới; giữ history FAIL RC-01. |
| **E56** | Ký đúng nhưng HTTP API gửi token không có TLS | Signing không cứu runtime transport security; release gate fail. |

### 33.1. Những ca kiểm đúng lớp của vấn đề

**E01–E08** kiểm certificate/key identity; **E09–E16** là profile/device/time; **E17–E24** là entitlements; **E25–E32** là multi-target/runtime services; **E33–E40** là Xcode/CI/export; **E41–E48** là rotation/security; **E49–E56** là evidence và release behavior.

### 33.2. Case “Reject” có thể là PASS của negative test

Nếu E10 kỳ vọng **cài Ad Hoc/Dev thất bại do D3 không được Dev profile cấp**, việc thiết bị đúng chuẩn từ chối cài có thể là **PASS cho negative test**. Đừng lẫn **expected rejection** với **test runner FAIL**; báo đủ expected, actual, outcome.

### 33.3. Các ca liên quan sản phẩm thật cần thực thi riêng

Một policy table đủ để suy E09/C01 tương thích, nhưng E26 Share Extension read/write và E49 push token **cần on-device integration**. Không coi codesign thành công là bằng chứng tất cả capability services hoạt động.

### 33.4. Các kịch bản quản lý chứng chỉ là diễn tập, không revoke bừa

E42/E44/E45 không yêu cầu revoke **certificate production thật** để làm bài. Dùng **fixture, test teams/test certificates có quyền**, mô phỏng logic và lập runbook; chỉ thực hiện revoke khi security/change owner phê duyệt.

## 34. Hai mươi kịch bản Gherkin cho signing regressions

Đây là **scenario specifications**, chưa có automated step bindings hoặc Mac/device runs. Mỗi Given phải gắn đúng **target, signer, profile, channel và thời điểm**. Mỗi Then là expected result.

~~~gherkin
Feature: iOS signing, provisioning and capability authorization

  Scenario: Development main and extension install on allowed D1
    Given Team ABCDE12345 owns both FieldNotes bundle IDs
    And main is signed with DEV-A under DEV-MAIN
    And extension is signed with DEV-A under DEV-SHARE
    When a Development build is installed on device D1
    Then both profiles match their targets and registered device
    And the actual installation must still be verified on a device

  Scenario: Development profile rejects D3
    Given DEV-MAIN and DEV-SHARE list only D1 and D2
    When a Development package is installed directly on D3
    Then provisioning authorization should reject the installation
    And a correct rejection counts as expected negative behavior

  Scenario: Ad Hoc package allows registered D3
    Given main and extension use ADHOC profiles and DIST-A
    And both profiles list D1 and D3
    When the package is installed on D3 using the Ad Hoc channel
    Then profile eligibility is satisfied
    And real device installation is verified separately

  Scenario: Ad Hoc package rejects unlisted D2
    Given both ADHOC profiles list D1 and D3 only
    When a tester attempts direct installation on D2
    Then installation must not be authorized by those profiles
    And nobody silently edits the signed profile

  Scenario: Missing local private key prevents manual signing
    Given DIST-B certificate is valid
    But the CI Mac does not have the matching private key
    When CI performs manual local distribution signing with DIST-B
    Then a local signing identity must be unavailable
    And the job must not print or request private keys in logs

  Scenario: A certificate not listed in a profile is rejected
    Given DEV-MAIN authorizes signer DEV-A only
    And the main target requests signer DEV-B
    When the build attempts to sign for Development
    Then signer authorization fails
    And making a new certificate does not automatically update the profile

  Scenario: Expired profile is not rescued by changing device clock
    Given DEV-MAIN-EXPIRED ended on 2026-11-30
    When signing eligibility is evaluated on 2026-12-15
    Then the profile is expired
    And it must be regenerated using an approved Apple workflow

  Scenario: Main app must not claim a group missing from profile
    Given main app signed entitlements require group G
    But DEV-MAIN-STALE does not allow G
    When release signing checks the app
    Then entitlement authorization is not satisfied
    And the App ID and provisioning profile need review

  Scenario: Profile allowing a group does not force app to claim it
    Given a provisioning profile allows App Group G
    But an executable does not claim G in its code signature
    When the team inspects signed entitlements
    Then runtime group access is not assumed
    And profile allowlist is not confused with actual claims

  Scenario: Share Extension needs its own App ID
    Given FieldNotes main uses com.example.fieldnotes
    And FieldNotesShare uses com.example.fieldnotes.ShareExtension
    When the archive is prepared for App Store Connect
    Then each executable has a matching App ID and profile
    And the extension does not reuse the main profile

  Scenario: Extension signed for Development cannot accompany ASC release
    Given main is signed under ASC-MAIN using DIST-A
    But extension remains signed under DEV-SHARE using DEV-A
    When Xcode exports the bundle for App Store Connect
    Then the bundle must be treated as invalid for the intended channel
    And the extension needs compatible distribution signing

  Scenario: Release build must not enable debugging entitlement
    Given a distribution profile authorizes get-task-allow false
    When signed entitlements request get-task-allow true
    Then entitlement values are incompatible
    And the release cannot be accepted as a valid signed build

  Scenario: APNs environment matches distribution channel
    Given main App Store profile authorizes aps-environment production
    When FieldNotes is prepared for TestFlight
    Then the signed main entitlement uses the compatible environment
    And backend APNs configuration is tested separately

  Scenario: Notification denial is not a signing failure
    Given TestFlight installation and signed push entitlement are valid
    And the user denies notification display permission
    When FieldNotes tries to show a notification
    Then the app handles denied authorization correctly
    And no new distribution certificate is generated to fix permission denial

  Scenario: App Store upload differs from IPA sideload
    Given an app uses ASC-MAIN and ASC-SHARE profiles
    When someone tries to install its export directly on D4
    Then the team does not assume ASC allows Ad Hoc sideload
    And the app should be installed by the intended Apple distribution channel

  Scenario: Profile regeneration follows App Groups capability change
    Given App Group G was newly enabled for the main App ID
    And an old cached profile does not authorize G
    When the release is rebuilt
    Then a refreshed profile must include the permitted capability
    And the final code signature must be inspected

  Scenario: Distribution certificate compromise follows incident policy
    Given a local distribution private key may have been exposed
    When the security owner triages the incident
    Then signing access and impacted profiles are inventoried
    And rotation or revocation is approved with channel-specific impact

  Scenario: Cloud signing does not require dumping a local p12
    Given Xcode Cloud manages the distribution identity
    When a CI workflow uses supported cloud signing
    Then the private key remains in approved managed infrastructure
    And the job must not invent a local private-key export

  Scenario: Signing evidence must identify the final artifact
    Given a release candidate includes main and Share Extension
    When reviewer audits the exported IPA
    Then both targets have recorded signer and entitlement results
    And archive or IPA checksum is from the actual final bytes

  Scenario: A new RC does not overwrite an old failed signing run
    Given RC-01 has failed profile or entitlement checks
    And RC-02 has new signing assets and passed executed checks
    When RC-02 is reviewed for release
    Then a new run ID and evidence are recorded
    And the RC-01 failure history remains unchanged
~~~

### 34.1. Kịch bản cần thiết bị thật và kịch bản chỉ cần policy model

**Device install/profile enforcement** (D1/D2/D3), Share Extension share-container, TestFlight push và UI trust yêu cầu **Mac/Xcode và thiết bị/kênh thật**. Pure Swift eligibility tests có thể kiểm điều kiện **cert/team/bundle/device/expiry** nhưng không chứng minh Apple cryptographic signature hoặc App Store processing.

### 34.2. Không thực nghiệm revoke production cert để chạy Gherkin

Kịch bản compromise/rotation phải chạy qua **mocked certificate states, test signing team và incident exercise** nếu không có phê duyệt; tuyệt đối không tự revoke distribution cert đang dùng bởi đội khác để có một test PASS.

### 34.3. Kỳ vọng trong Then không phải kết quả

Nếu một scenario chưa được thực thi, ghi **DESIGNED/NOT_RUN**. Nếu test runner thiếu iPhone hay quyền Developer portal, ghi **INFRA_BLOCKED**. Nếu Apple validation thật báo entitlement mismatch, ghi **PRODUCT_CONFIG_FAIL** với logs được redacted.

## 35. Thực hành FieldNotes P1–P9: đề bài

### 35.1. Quy ước giải bài

Các bài **P1–P9 độc lập**, ngoài dữ kiện chung **Team ABCDE12345, main/extension IDs, App Group G** và profile fixtures mục 19. **Ngày đánh giá là 2026-12-15** khi đề không ghi ngày khác. Những trường hợp **không đề cập** được giả định hợp lệ theo fixture; **không tự suy App Store đã processing hay app đã cài** từ một kiểm tra signing eligibility. Hãy giải đề trước khi đọc đáp án tại mục 36.

### 35.2. P1 — Phân biệt certificate và vật liệu xác thực

**Năm vật liệu độc lập:**

- **A:** File public certificate **Apple Distribution .cer**.
- **B:** File **.p12** chứa Apple Distribution cert kèm matching private key, lưu trong secret manager.
- **C:** File **.mobileprovision** với Team/App ID/allowed certificate/device/entitlements.
- **D:** File **APNs .p8 authentication key** dành cho backend gửi notification.
- **E:** File **App Store Connect API key .p8** để upload/automation.

**Yêu cầu:** chỉ rõ vật liệu nào có thể là **local signing identity** khi kết hợp đúng điều kiện, vật liệu nào là **authorization profile**, vật liệu nào dùng cho dịch vụ khác; liệu có thể import chỉ A+C lên Mac mới rồi tự ký được không; nêu hai biện pháp bảo vệ private key.

### 35.3. P2 — Tính đủ điều kiện cài từ profile fixtures

**Sáu nhánh độc lập**, cả app chính và extension có entitlements G phù hợp trừ khi đề nêu khác:

1. **D1** nhận Development build với **DEV-MAIN/DEV-SHARE**, DEV-A.
2. **D3** nhận Development build với **DEV-MAIN/DEV-SHARE**, DEV-A.
3. **D3** nhận Ad Hoc build với **ADHOC-MAIN/ADHOC-SHARE**, DIST-A.
4. **D2** nhận Ad Hoc build với **ADHOC-MAIN/ADHOC-SHARE**, DIST-A.
5. Upload với **ASC-MAIN/ASC-SHARE**, DIST-A, đúng Team/App IDs.
6. D4 cố **sideload** IPA đã export cho ASC thay vì qua TestFlight/App Store.

**Yêu cầu:** ghi **Eligible/Not eligible for the intended workflow** và giải thích theo **Where/Channel**; chỉ rõ nhánh nào còn phải qua **Apple processing/on-device test** để thực sự gọi PASS.

### 35.4. P3 — Entitlements requested, allowed và signed

**Ba nhánh độc lập:**

- **A:** Profile cho phép **G và H** nhưng signed app chỉ claim **G**.
- **B:** Profile cho phép **H** nhưng signed app claim **G**.
- **C:** ASC profile cho **get-task-allow=false, aps-environment=production** nhưng exported app claim **get-task-allow=true, aps-environment=development**.

**Yêu cầu:** xác định outcome/logic cho A/B/C; nêu vì sao **profile allow G** mà app **không claim G** vẫn không đủ kết luận shared container dùng được; giải thích một entitlement trong **Info.plist** không nhất thiết là signed entitlement.

### 35.5. P4 — App chính đúng nhưng Share Extension sai

**Tình huống:** Main đã dùng **ASC-MAIN/DIST-A** và signed group G đúng; Share Extension vẫn dùng **DEV-SHARE/DEV-A** từ Debug configuration. Nhóm muốn phát qua TestFlight vì main signing editor báo màu xanh.

**Yêu cầu:** xác định bug, mô tả các **App ID/profile/certificate/entitlement** cần sửa, chỉ cách **kiểm artifact cuối bằng công cụ read-only**, và đưa ra hai kiểm thử runtime bảo vệ luồng share/import mà signing PASS không tự chứng minh.

### 35.6. P5 — Kiểm tra một IPA khi không thể cài

**Tình huống giả định:** Ad Hoc IPA dùng profiles **ADHOC-MAIN/ADHOC-SHARE** và cert DIST-A. D1 cài được nhưng D2 không cài; một developer kết luận iOS trên D2 bị lỗi, đề xuất tạo Apple Distribution certificate mới.

**Yêu cầu:** tìm root cause có khả năng nhất theo fixture, viết một checklist **Who/What/Where/When/How**, nêu các công cụ macOS read-only cần dùng để kiểm signer/profile/entitlements, và giải thích vì sao **tạo certificate mới** không tự thêm D2 vào profile.

### 35.7. P6 — CI với local p12 và cloud-managed signing

**Hai nhánh độc lập:**

- **A:** Manual signing CI có .p12 được tải qua secret manager nhưng **temporary Keychain chưa được unlock/cho codesign access**.
- **B:** Team dùng workflow **Xcode Cloud cloud-managed signing**, một script yêu cầu xuất private key remote thành file .p12 rồi gửi qua Slack để backup.

**Yêu cầu:** phân loại lỗi A, nêu cách kiểm an toàn; phản hồi yêu cầu B, đề xuất policy **least privilege, rotation, artifact provenance**; phân biệt **App Store Connect API key** với cert signing.

### 35.8. P7 — Hết hạn và revoke theo kênh

**Ba nhánh độc lập**:

- **A:** Apple Distribution cert used for App Store uploads expired; app đã được phát hành trên App Store, membership team vẫn valid.
- **B:** Certificate của app **Enterprise In-House** bị revoke.
- **C:** Dev profile **DEV-MAIN-EXPIRED** có hạn 2026-11-30 nhưng người dùng cần build/cài ngày 2026-12-15.

**Yêu cầu:** dự đoán tác động đối với **existing installs, new uploads/new distribution**, nêu hành động an toàn; giải thích vì sao **revoke production cert tùy tiện** không phải cách kiểm thử rotation tốt.

### 35.9. P8 — Tính release gate 14 kiểm thử

**Fixture RC-01** gồm các kết quả **giả định để học toán**, **không phải CI đã chạy**:

| Test ID | Điều kiểm | Kết quả RC-01 |
|---|---|---|
| **S01** | Development main+extension eligibility D1 | **PASS** |
| **S02** | Development profile reject D3 đúng kỳ vọng | **PASS** |
| **S03** | Ad Hoc main+extension eligibility D3 | **PASS** |
| **S04** | Ad Hoc reject D2 đúng kỳ vọng | **PASS** |
| **S05** | ASC main App ID/signature match | **PASS** |
| **S06** | ASC extension signed App Group G | **FAIL** |
| **S07** | ASC get-task-allow=false | **PASS** |
| **S08** | ASC aps-environment production | **PASS** |
| **S09** | Distribution signer/private-key custody verified | **PASS** |
| **S10** | Certificate/profile expiration and revocation checks | **PASS** |
| **S11** | TestFlight Share Extension import App Group G | **FAIL** |
| **S12** | ASC upload and TestFlight processing verified | **PASS** |
| **S13** | Physical-device push denial/deeplink test | **BLOCKED** (device lab unavailable) |
| **S14** | Final exported IPA main+extension signature audit | **NOT_RUN** |

**Policy SIGN-GATE-V1 xác định trước**: execution coverage **≥95%**, pass among executed **≥95%**, mandatory **S05/S06/S07/S08/S09/S11/S12/S14** phải PASS, không có critical BLOCKED/NOT_RUN trừ waiver được phê duyệt; privacy/security and Apple channel constraints phải đạt.

**Yêu cầu:**

1. Tính planned, PASS, FAIL, BLOCKED, NOT_RUN và **executed=PASS+FAIL**.
2. Tính **execution coverage**, **pass among executed**, **pass among planned**.
3. Nếu ai đó tính BLOCKED là executed, coverage sai bằng bao nhiêu?
4. Có thể **GO RC-01** không? Nêu tối thiểu ba lý do.
5. Trong **RC-02 độc lập giả định**, cả S01–S14 đã thực thi đúng scope và **14 PASS**, mandatory security/data/ASC/evidence đều được xác minh; có thể đề xuất GO không? Có được thay lịch sử RC-01 FAIL bằng PASS không?

### 35.10. P9 — Phân phối và thay đổi Team

**Tình huống độc lập:** FieldNotes có App Group G, Keychain group chứa session secrets và Share Extension. Team dự kiến chuyển App Store app tới một tổ chức khác, đồng thời bật **Associated Domains**; một kỹ sư đề xuất chỉ sửa DEVELOPMENT_TEAM, bundle identifier, tạo Distribution cert mới rồi phát ngay.

**Yêu cầu:** liệt kê ít nhất **sáu yếu tố** cần review/kiểm theo Apple app transfer process; đánh giá nguy cơ mất Keychain/local data, extension App Groups, Universal Links và user update identity; đề xuất staged release/evidence plan, phân biệt signing eligibility với runtime data preservation.

### 35.11. Hồ sơ bài làm

Mỗi nhóm nộp **signing asset inventory, profile compatibility table, entitlement matrix, main/extension artifact audit plan, CI secret policy, certificate incident plan, release gate calculation và app transfer risk review**. Dùng tài liệu Apple chính thức; mọi fixture đều **synthetic**, không cần/tuyệt đối không thu thập private key/UDID của người dùng ngoài phạm vi cho phép.

## 36. Đáp án tự đối chiếu P1–P9

### 36.1. P1 — Chứng chỉ khác private key và service credentials

| Vật liệu | Bản chất | Dùng làm gì? |
|---|---|---|
| **A: .cer** | Public certificate, không có private key | Chỉ riêng nó **không đủ local signing**. |
| **B: .p12** | Có thể đóng gói certificate + private key tương ứng | Sau import an toàn có thể tạo local signing identity, còn phụ thuộc profile/Team/cert validity. |
| **C: .mobileprovision** | Authorization profile được Apple cấp | Xác định signer/App ID/device/time/entitlements; không ký thay private key. |
| **D: APNs .p8** | Backend APNs auth secret | Gửi notification theo APNs, **không ký app**. |
| **E: ASC API .p8** | App Store Connect API authentication | CI upload/quản trị theo role, **không ký app**. |

**A+C không đủ** local signing trên Mac mới nếu private key không có; Xcode Cloud/cloud signing là workflow riêng. Bảo vệ **.p12 bằng encrypted secret manager và strong secret password, least-privilege/machine audit, ephemeral keychain và cleanup**, tuyệt đối không đưa vào Git hay gửi cả file lẫn password cùng kênh.

### 36.2. P2 — Channel/device compatibility

| Nhánh | Kết quả policy | Lý do |
|---|---|---|
| **1** Development D1 | **Eligible** | DEV-MAIN/DEV-SHARE có D1 và DEV-A. |
| **2** Development D3 | **Not eligible** | Dev profiles chỉ liệt kê D1,D2. |
| **3** Ad Hoc D3 | **Eligible** | ADHOC profiles liệt kê D1,D3 và DIST-A. |
| **4** Ad Hoc D2 | **Not eligible** | Ad Hoc profiles không liệt kê D2. |
| **5** ASC upload | **Eligible for signing/upload path** | ASC profiles dùng DIST-A, không cần UDID list. |
| **6** ASC IPA direct-install D4 | **Wrong channel/not eligible via that method** | App Store Connect distribution không tương đương Ad Hoc sideload. |

Nhánh **1 và 3** cần device install thật mới khẳng định INSTALL_PASS. Nhánh **5** cần archive validation, App Store Connect processing và TestFlight/App Review tùy mục tiêu, không suy PUBLIC_RELEASED từ signing.

### 36.3. P3 — Entitlement logic

- **A:** Profile **cho phép G+H**, app chỉ claim **G** → **hợp lệ đối với App Group claim trong phạm vi fixture**. Không bắt buộc claim H vì được allow.
- **B:** Profile chỉ allow **H** nhưng app claim **G** → **không được authorize**. Cần App ID capability/profile đúng G, không tự xóa yêu cầu G nếu sản phẩm cần.
- **C:** ASC profile allow **get-task-allow=false, aps=production**, app claim **true/development** → **mismatch cả hai key**; phải xuất/ký lại đúng distribution entitlements.

Profile cho G nhưng **không signed claim G** không cấp runtime shared container. **UIBackgroundModes** hoặc privacy purpose strings trong Info.plist là **app configuration**; chúng không tự tương đương signed entitlements (một số capabilities có entitlement, một số ghi Info.plist). Kiểm từng API/capability.

### 36.4. P4 — Main đúng không cứu extension

Main **ASC-MAIN/DIST-A** phù hợp nhưng Share Extension dùng **DEV-SHARE/DEV-A** sai kênh, sai get-task-allow/signer so với ASC. Cần **extension App ID explicit** đúng Bundle ID, **ASC-SHARE** profile cho G, **Apple Distribution identity** tương thích và signed group G. Trong artifact cuối, dùng **security cms -D** trên profile liên quan, **codesign --display --entitlements - --xml** cho main/Share, **codesign --verify** và resolved Xcode build settings cho từng target.

Hai runtime tests: (1) Share Extension thực sự ghi import payload vào App Group container và main đọc đúng khi đăng nhập **USER-A**; (2) sau chuyển sang **USER-B**, app không đọc nội dung A từ container chỉ vì hai processes cùng có quyền G. Signing đúng chỉ là điều kiện trước để app thực thi.

### 36.5. P5 — Chẩn đoán Ad Hoc D2

Theo fixture **D2 không nằm trong ADHOC-MAIN/ADHOC-SHARE** (cả hai chỉ cho **D1,D3**), nên **Where** sai. Checklist:

1. **Who:** DIST-A trong profiles, có private key local và cert hợp lệ.
2. **What:** Main/Share bundle IDs và Team ABCDE12345 chính xác.
3. **Where:** D2 đã được **chọn vào từng Ad Hoc profile mới** chưa? D1/D3 không thay D2.
4. **When:** Profiles/cert chưa expired/revoked.
5. **How:** Signed G, aps production, get-task-allow false đúng.

Sau khi thêm/chọn D2 qua Apple Developer portal theo quyền, **regenerate/export Ad Hoc profiles của main và extension rồi re-sign**. Tạo distribution certificate mới không tự đưa D2 vào ProvisionedDevices.

### 36.6. P6 — CI signing và credential hygiene

**A:** Có .p12 nhưng temporary keychain chưa unlock/chưa cho codesign access → **CI_KEYCHAIN_ACCESS/LOCAL_IDENTITY_UNAVAILABLE**, chưa chắc certificate invalid. Kiểm **security find-identity**, keychain path/permissions và CI secret import policy **mà không xuất private key**; dùng authorized runner, cleanup sau job.

**B:** Cloud-managed certificate/private key do Apple quản lý theo workflow; không yêu cầu export remote secret thành .p12 để gửi Slack. Dùng **role-based access, audit, Apple-managed rotation, encrypted approved recovery processes** nếu có. Giữ **ASC API key** (upload role) riêng với **signing identity**; leak .p8 cũng cần incident response nhưng không đồng nghĩa leak distribution private key.

### 36.7. P7 — Expiry và revoke theo kênh

**A — App Store:** Khi distribution certificate expired/revoked, **App Store apps đã được phát hành thường không bị tác động nếu Developer Program membership còn hợp lệ**, nhưng **không upload app/update mới bằng expired certificate**; cần renew/replace và profiles đúng. Build đã upload nhưng chưa review có thể cần xem lại trạng thái ASC nếu cert revoked.

**B — In-House:** Revoke/expiration của in-house signing certificate có thể làm apps nội bộ **ngừng chạy**, đòi **incident communication, re-sign/redeployment và quản trị trust/MDM**. Không dùng kết luận App Store cho Enterprise.

**C — DEV-MAIN-EXPIRED:** Profile hết hạn **2026-11-30**, ngày kiểm **2026-12-15** → **không hợp lệ**. Regenerate profile qua Xcode/portal, xác nhận device/capability/identity và ký lại Development build; không chỉnh ngày máy hay file profile.

Để diễn tập rotation, dùng **mock/test identities, planned staging workflow**, không revoke cert production mà đội khác đang dùng.

### 36.8. P8 — Kết quả SIGN-GATE-V1

| Chỉ số | Phép tính | Kết quả |
|---|---|---:|
| **Planned** | S01–S14 | **14** |
| **PASS** | S01–S05, S07–S10, S12 | **10** |
| **FAIL** | S06, S11 | **2** |
| **BLOCKED** | S13 | **1** |
| **NOT_RUN** | S14 | **1** |
| **Executed** | PASS + FAIL = 10 + 2 | **12** |
| **Execution coverage** | 12 / 14 | **85,71%** |
| **Pass among executed** | 10 / 12 | **83,33%** |
| **Pass among planned** | 10 / 14 | **71,43%** |
| **Sai khi tính BLOCKED là executed** | 13 / 14 | **92,86%** |

**RC-01 NO-GO**: (1) S06 extension entitlement **FAIL**; (2) S11 runtime sharing **FAIL**, cả hai thuộc mandatory gates; (3) coverage **85,71% <95%**; (4) pass among executed **83,33% <95%**; (5) S14 mandatory **NOT_RUN**, S13 **BLOCKED** chưa có waiver/evidence. **S02/S04 tính PASS vì negative expected rejection** đã được mô phỏng đúng; không gọi chúng là lỗi product.

**RC-02 độc lập giả định 14/14 executed và 14/14 PASS** có **100% coverage/pass rate** và đủ mandatory gates theo đề, nên **có thể đề xuất GO cho authorized release owner** với evidence thực và điều kiện Apple processing/Store security/metadata được xác minh. **Không sửa RC-01 FAIL thành PASS**: giữ separate run IDs và snapshots để audit.

### 36.9. P9 — App transfer và thay Team

Ít nhất sáu nhóm cần review: **(1) Apple app transfer eligibility/quy trình**, **(2) Team ID và App ID prefixes**, **(3) Bundle Identifier/update continuity**, **(4) main và Share Extension App IDs/profiles**, **(5) App Groups/Keychain Sharing và dữ liệu cũ**, **(6) Push/APNs team/topic/backend config**, **(7) Associated Domains/AASA và Universal Links**, **(8) Sign in with Apple/iCloud/other Apple services nếu dùng**, **(9) app user data encryption/keys**, **(10) archive/ASC/TestFlight signing và rollback plan**.

Không tự đổi **Bundle Identifier** vì có thể tạo app identity khác, làm mất đường cập nhật/local data access. Chuyển Team phải tuân **Apple approved app transfer rules**, có thể yêu cầu kế hoạch đặc biệt cho **keychain/app group migration**. Thử trên **existing installed users/old builds, fresh install, extension/share, login, notifications, deep links**, giữ snapshots và **owner/security approval**. Signing eligibility không chứng minh dữ liệu session cũ đã bảo toàn.

### 36.10. Rubric tự học

| Trọng số | Tiêu chí |
|---:|---|
| **20%** | Phân biệt certificate/private key/profile/App ID chính xác. |
| **15%** | Development/Ad Hoc/ASC/Enterprise và UDID đúng. |
| **15%** | Entitlement allowlist vs signed claims, app/extension. |
| **10%** | Xcode automatic/manual/CLI chẩn đoán đúng lớp. |
| **10%** | CI secrets/cloud signing và cert rotation. |
| **10%** | Push/associated domains/runtime permissions tách signing. |
| **10%** | Release gate toán học và audit evidence. |
| **10%** | App transfer/data isolation/incident recovery. |

Rubric chỉ để học, **không phải xác nhận Xcode hoặc TestFlight đã chạy**.

## 37. Runbook khi signing, provisioning hoặc entitlement gây sự cố phát hành

Một sự cố như **TestFlight upload bị từ chối, Ad Hoc app không cài được hoặc Enterprise app đột ngột không chạy** cần tách rõ **scope, loại profile, hết hạn/revoke, signed entitlements và user data impact**. Không revoke/ngắt certificate đang dùng chung khi chưa biết blast radius.

~~~mermaid
flowchart TD
    ALERT["Archive/export/install/upload failure"] --> SCOPE["Record build, Team, Bundle IDs, targets, method, OS"]
    SCOPE --> WHEN{"Which phase failed?"}
    WHEN -- "Build/sign" --> KEY["Check Keychain/cloud identity, roles, profiles"]
    WHEN -- "Install" --> DEV["Check UDID, profile expiry, signature, Developer Mode"]
    WHEN -- "ASC/TestFlight" --> ASC["Check method, child targets, entitlements, processing"]
    WHEN -- "After install" --> SERVICE["APNs, App Groups, user permission, backend state"]
    KEY --> COMPARE["Compare who/what/where/when/how"]
    DEV --> COMPARE
    ASC --> COMPARE
    SERVICE --> COMPARE
    COMPARE --> SEC{"Private-key compromise or revoked cert?"}
    SEC -- "Yes" --> IR["Security incident owner: rotation/revocation/redeploy"]
    SEC -- "No" --> FIX["Correct profile/identity/capability and rearchive"]
    IR --> VERIFY["Inspect final signature + target entitlements"]
    FIX --> VERIFY
    VERIFY --> TEST["Real device/TestFlight regression + evidence"]
    TEST --> GATE{"All mandatory release gates PASS?"}
    GATE -- "Yes" --> RELEASE["Authorized staged rollout"]
    GATE -- "No" --> PAUSE["Hold release; preserve artifacts/history"]
~~~

### 37.1. Pha 1 — Xác minh không lộ secrets

Ghi **build ID, archive UUID, Xcode version, Team, certificate fingerprint, profile UUID, bundle IDs, distribution channel và bước fail**. Không thu nguyên private keys, API keys, passwords hoặc tester UDIDs trong ticket công khai; dùng redacted logs.

### 37.2. Pha 2 — Định vị chính xác tầng lỗi

- **Không tạo local signature** → Keychain/cert/private key/CI access.
- **Đúng signer nhưng wrong App ID** → Bundle/Team/profile mapping.
- **Đúng App ID nhưng wrong entitlement** → Signed claims vs App ID/profile allowlist.
- **Đúng profile nhưng device install fail** → UDID/device/OS/trust method.
- **ASC upload đã nhận nhưng processing fail** → Apple validation/SDK/bundle/extension details.
- **Sau cài app push/Share fail** → Kiểm service/backend/runtime trước khi blame signing.

### 37.3. Pha 3 — Nếu cần cấp lại profile

Sau thay **capability/device/certificate**, tạo/regenerate **đúng loại profile cho từng target**, cập nhật CI secrets/profile mapping và **rearchive/re-export**. Kiểm lại **profile expiry, certificate chosen, App ID, App Groups, get-task-allow, aps-environment và extension bundle**.

### 37.4. Pha 4 — Nếu private key compromise

Security owner quyết định hành động theo **App Store vs Ad Hoc vs In-House impact**, hạn chế distribution pipeline, tạo identity mới, kiểm lại profile/capabilities, ký/redeploy sau approval và thông báo theo incident policy. Không cố “giữ app chạy” bằng cách phổ biến compromised certificate cho người khác.

### 37.5. Pha 5 — Không sửa dữ liệu người dùng vì lỗi ký

Một lỗi signing có thể cản cập nhật ứng dụng; nếu app đã có local notes/outbox chưa sync, **không hướng dẫn uninstall/clear app data mặc định** để cài lại bản mới. Cần compatibility/migration plan nếu thay **Bundle ID, Team ID hoặc App Group/Keychain entitlements**; verified backups và owner checks quan trọng.

## 38. Những sai lầm dễ gặp

| Sai lầm | Hệ quả | Phương án đúng |
|---|---|---|
| Coi file .cer là private key | Mac khác không local-sign được | Kiểm matching identity, secure .p12 hoặc cloud signing. |
| Coi .mobileprovision chứa private key | Chia profile nhưng vẫn thiếu signer | Profile là authorization, không chứa secret ký. |
| Dùng APNs .p8 làm signing identity | Signing vẫn fail | Tách provider auth khỏi code signing. |
| Dùng ASC API key như Apple Distribution cert | Sai role/cryptographic purpose | Dùng API key cho upload, cert cho signing. |
| Không kiểm Team ID | Certificate/profile khác team | Resolved DEVELOPMENT_TEAM + App ID prefix. |
| Đổi Bundle ID để xóa Xcode warning | App update identity/local data có thể bị ảnh hưởng | Giữ stable bundle, sửa profile mapping. |
| Dùng wildcard App ID cho mọi capability | Thiếu quyền explicit service | Kiểm Apple capability support và explicit IDs. |
| Chỉ ký main, bỏ extension | App Store export/installation fail | Per-target profiles/signatures/entitlements. |
| Extension dùng main profile | Wrong App ID | Profile riêng cho extension. |
| App Groups chỉ bật ở main | Extension không có shared access | Enable/claim G ở cả hai targets. |
| Cho App Group G trong profile mà không signed | Chức năng share không có quyền | Inspect signed entitlements. |
| Claim G không có trong profile | Entitlement mismatch | Regenerate profile đúng capabilities. |
| Lấy profile allowlist làm signed claims | Tuyên bố có quyền giả | So profile và actual signature. |
| Dùng get-task-allow=true ở ASC Release | Debug entitlement không hợp lệ | Distribution false, kiểm final artifact. |
| Dùng aps-development cho ASC production | Mismatch/push environment errors | Correct profile/channel/backend. |
| Coi notification Denied là signing fail | Sửa cert vô ích | Kiểm runtime user authorization. |
| Cho backend APNs key vào client | Lộ secret backend | Secret chỉ ở server. |
| Quên AASA website cho Associated Domains | Universal Links fail | Test domain/service configuration. |
| Coi iOS Simulator pass là device signing pass | Thiếu chứng minh provisioning/install | Device test theo profile/UDID. |
| Coi Dev profile dùng được cho ASC | Upload/export validation lỗi | Distribution profile/method đúng. |
| Coi ASC IPA sideload được như Ad Hoc | Direct installation bị từ chối | TestFlight/App Store hoặc Ad Hoc đúng UDID. |
| Ad Hoc D2 không cài thì tạo cert mới | Vẫn thiếu D2 trong profile | Update registered devices/profile. |
| Dùng Enterprise certificate để phát hành công khai | Vi phạm chương trình/trust | App Store/Apple Business Manager theo điều kiện. |
| Revoke distribution cert không kiểm ảnh hưởng | Enterprise apps có thể ngừng chạy | Channel-specific incident planning. |
| Chỉnh file mobileprovision expiry bằng text editor | Chữ ký Apple không hợp lệ | Regenerate qua Apple. |
| Download lại .cer để sửa missing private key | Không tạo private key tương ứng | Secure key recovery/new identity. |
| Commit .p12 base64 lên Git | Secret bị lộ | Secret manager + rotation/incident. |
| Cấp toàn bộ role Account Holder cho CI | Blast radius quá lớn | Least-privilege API/CI roles. |
| Nghĩ cloud-managed cert export được .p12 | Sai mô hình custody | Dùng workflow quản lý của Apple. |
| Build settings source đúng nhưng override CI sai | Sai profile khi export | Inspect resolved settings/artifact. |
| Patch Info.plist trong signed IPA | Làm invalid signature | Rebuild/export lại. |
| Chỉ chạy codesign --verify là đủ release | Không test iOS install/capabilities | Verify actual device/TestFlight. |
| Xóa App Group capability chỉ để archive PASS | Mất tính năng và dữ liệu share | Cấp đúng entitlement với owner review. |
| Tin App Store upload success là PUBLIC_RELEASED | Processing/review chưa xong | Theo dõi ASC statuses tách biệt. |
| Mở profile/UDIDs trong public CI logs | Rò metadata thiết bị | Redact/restrict access. |
| Tính NOT_RUN/BLOCKED vào PASS | Báo cáo không đáng tin | Executed=PASS+FAIL, mandatory gates riêng. |
| Xóa RC-01 FAIL khi RC-02 PASS | Mất audit history | Immutable run/build evidence. |

### 38.1. Một nhận định nguy hiểm: “ký đúng nghĩa là mọi dữ liệu an toàn”

App signing đảm bảo một số thuộc tính code integrity và authorization, nhưng developer có thể **ký nhầm build debug có token**, hoặc một app signed có bug lộ dữ liệu qua share container. Vì vậy **data-security gates** vẫn phải kiểm ngay cả khi profile/entitlement match 100%.

### 38.2. Không hứa sửa lỗi của người dùng bằng cách tắt bảo vệ

Nếu thiết bị không cài được Ad Hoc IPA vì UDID thiếu, giải pháp là **profile đúng**, không hướng dẫn cài cấu hình trust bất minh, jailbreak hoặc giảm chính sách iOS. Nếu app đã tồn tại và chứa draft chưa đồng bộ, không dùng uninstall như bước khắc phục mặc định.

## 39. Checklist hoàn tất signing trước khi phân phối

### 39.1. Account và identity

- [ ] Apple Developer Program membership đúng phạm vi và **Team ID**.
- [ ] Người/CI có quyền **Certificates, Identifiers & Profiles** cần thiết, không dư.
- [ ] Development và Distribution certificates đúng loại, còn hạn/không revoked.
- [ ] Nếu local signing, **matching private key** hiện diện trong secure Keychain.
- [ ] Nếu cloud signing, workflow/roles được hỗ trợ và không đòi export private key.
- [ ] .p12/ASC API keys/APNs keys không có trong Git, logs hoặc issue tracker.

### 39.2. App ID, profile và entitlements

- [ ] Main và từng extension có **Bundle ID/App ID** đúng Team.
- [ ] **Explicit App IDs** khi App Store/capabilities yêu cầu.
- [ ] Profile có **certificate, distribution type, UDIDs (nếu cần), expiration** phù hợp.
- [ ] Profile **cho phép** mọi signed entitlements cần thiết và giá trị đúng.
- [ ] Main/extension claim **App Group G** khi thực sự cần chia sẻ.
- [ ] Release **get-task-allow=false** và **aps-environment=production** theo kênh.
- [ ] Managed entitlements được Apple approved nếu là loại phải phê duyệt.
- [ ] Info.plist/privacy purpose strings và backend service settings được kiểm riêng.

### 39.3. Xcode/CI/archive

- [ ] Xcode/project/SDK versions đáp ứng chính sách ASC **tại ngày submit**.
- [ ] Scheme/configuration và **resolved build settings** đúng trên mọi target.
- [ ] Archive/Export chọn đúng **Development, Ad Hoc, ASC/TestFlight hoặc Enterprise**.
- [ ] Nested extensions/frameworks có code signatures hợp lệ.
- [ ] **codesign --display --entitlements** kiểm final artifact, không chỉ source XML.
- [ ] **security cms**/portal kiểm profiles và expiry, output redacted.
- [ ] Kiểm final IPA/archive checksum; không sửa file sau signing.
- [ ] Test dSYM/symbol provenance để hỗ trợ crash investigation.

### 39.4. Device và product behavior

- [ ] Development và Ad Hoc được thử trên **UDIDs thực trong profile**.
- [ ] Device trust/Developer Mode/OS compatibility theo Apple, không dùng bypass.
- [ ] TestFlight/ASC **processing** và tester access được xác minh.
- [ ] Share Extension import vào group G và main đọc đúng owner.
- [ ] APNs production token/backend + permission denied path được kiểm.
- [ ] Universal Links/CloudKit/Sign in with Apple được test khi có.
- [ ] User update/local notes/keychain session còn hoạt động qua release signing changes.

### 39.5. Release decision và incident readiness

- [ ] Mandatory tests có **expected/actual/outcome** và evidence đúng build.
- [ ] **BLOCKED/NOT_RUN** không được tính PASS.
- [ ] Release owner/security owner phê duyệt risk/waivers theo policy.
- [ ] Có runbook **certificate rotation/revocation, profile regeneration, CI secret compromise**.
- [ ] Có canary/TestFlight monitoring và hỗ trợ người dùng khi install fails.
- [ ] Không sửa FAIL history của RC cũ, không công bố PASS cho build chưa test.

## 40. Lệnh archive/export và tài liệu chính thức

### 40.1. xcodebuild command-line workflow cho dự án thật

~~~bash
# Ví dụ dành cho Mac CI của team có quyền, chưa chạy trong STEP 4.
# Thay workspace/scheme/paths theo project. Không lưu credentials trong code.
xcodebuild archive \
  -workspace FieldNotes.xcworkspace \
  -scheme FieldNotes \
  -configuration Release \
  -destination 'generic/platform=iOS' \
  -archivePath '/secure/builds/FieldNotes.xcarchive'

# ExportOptions.plist phải được Xcode version hiện tại hỗ trợ,
# method/profiles/options phải khớp App Store Connect/Ad Hoc channel.
xcodebuild -exportArchive \
  -archivePath '/secure/builds/FieldNotes.xcarchive' \
  -exportPath '/secure/builds/export' \
  -exportOptionsPlist '/secure/config/ExportOptions.plist'
~~~

**Đây là quy trình mẫu chứ không phải lệnh đã được chạy.** Phiên bản Xcode, project, signing mode và **ExportOptions.plist syntax** thay đổi theo thời gian; chạy **xcodebuild -help** và xem Apple docs trước khi dùng. Với CI automatic signing, quyền cập nhật profiles có thể cần **-allowProvisioningUpdates** theo workflow/roles, nhưng không thêm cờ tùy tiện vào mọi pipeline hoặc expose account credentials.

### 40.2. Cách dùng kiểm chứng ở đúng ba thời điểm

- **Trước archive:** inspect **resolved build settings** cho main và Share Extension; đảm bảo signing mode/Team/capabilities.
- **Sau archive/export:** dùng **codesign**, **security cms** và Xcode Organizer/validation để xem **code signature, App IDs, profiles, entitlements** trên artifact cuối.
- **Sau upload/TestFlight:** kiểm **App Store Connect processing status, test device installation, Share Extension runtime, APNs production and user authorizations**. Không suy bước trước thay cho bước sau.

### 40.3. Apple Developer — nguồn signing và provisioning

- [TN3125 — Inside Code Signing: Provisioning Profiles](https://developer.apple.com/documentation/technotes/tn3125-inside-code-signing-provisioning-profiles): năm chiều Who/What/Where/When/How, signed entitlements/profile allowlist, App Store re-sign và profile inspection.
- [TN3161 — Inside Code Signing: Certificates](https://developer.apple.com/documentation/technotes/tn3161-inside-code-signing-certificates/): public certificate, private key, CSR, Xcode-managed/cloud signing.
- [Certificates overview](https://developer.apple.com/help/account/certificates/certificates-overview/): Development vs Distribution và tác động expired/revoked certificates, đặc biệt App Store/In-House.
- [Register an App ID](https://developer.apple.com/help/account/identifiers/register-an-app-id): explicit/wildcard IDs và capabilities.
- [Create a Development provisioning profile](https://developer.apple.com/help/account/provisioning-profiles/create-a-development-provisioning-profile/): App ID, development certs và devices.
- [Create an Ad Hoc provisioning profile](https://developer.apple.com/help/account/provisioning-profiles/create-an-ad-hoc-provisioning-profile): distribution certificate và registered device list.
- [Create an App Store Connect provisioning profile](https://developer.apple.com/help/account/provisioning-profiles/create-an-app-store-provisioning-profile/): explicit App ID, distribution certificate, ASC upload.
- [Edit, download, regenerate profiles](https://developer.apple.com/help/account/provisioning-profiles/edit-download-or-delete-profiles): cập nhật khi capabilities/devices/cert thay đổi.
- [Revoke a certificate](https://developer.apple.com/help/account/certificates/revoke-a-certificate): role/impact tới profiles.

### 40.4. Apple Xcode và entitlement documentation

- [Distributing your app for beta testing and releases](https://developer.apple.com/documentation/xcode/distributing-your-app-for-beta-testing-and-releases): archive, distribution methods và TestFlight/ASC.
- [Xcode Build Settings Reference](https://developer.apple.com/documentation/xcode/build-settings-reference): DEVELOPMENT_TEAM, CODE_SIGN_STYLE, CODE_SIGN_ENTITLEMENTS và profile settings.
- [Entitlements](https://developer.apple.com/documentation/bundleresources/entitlements): signed entitlement claims và cách Xcode tạo.
- [Diagnosing Issues with Entitlements](https://developer.apple.com/documentation/bundleresources/diagnosing-issues-with-entitlements): so target/profile/signed entitlements.
- [Using the latest code signature format](https://developer.apple.com/documentation/xcode/using-the-latest-code-signature-format): DER entitlements và cách ký nested code.
- [Cloud-managed certificates](https://developer.apple.com/help/account/certificates/cloud-managed-certificates/): quản lý/chuyển vòng cloud signing.
- [Sharing your team's signing certificates](https://developer.apple.com/documentation/xcode/sharing-your-teams-signing-certificates): Xcode Accounts, local certificate identity và bí mật PKCS#12.
- [Apple upcoming SDK requirements](https://developer.apple.com/support/upcoming-requirements/): mốc build SDK/OS tối thiểu tại thời điểm submit, cần kiểm lại khi chính sách đổi.
- [Overview of app transfer](https://developer.apple.com/help/app-store-connect/transfer-an-app/overview-of-app-transfer/): app transfer giữ Bundle ID, ảnh hưởng App Groups, Keychain, APNs, CloudKit và các dịch vụ khác.
- [Accept an app transfer](https://developer.apple.com/help/app-store-connect/transfer-an-app/accept-an-app-transfer): người nhận cần tạo lại provisioning profiles gắn với transferred App ID và distribution cert.

### 40.5. Cập nhật quan trọng về chuyển Team và Keychain

Apple cho biết **app transfer giữ nguyên Bundle ID** để người dùng tiếp tục nhận cập nhật; sau khi chuyển, người nhận phải tạo **provisioning profiles mới**. Với **Keychain Sharing**, cơ chế chia sẻ cũ có thể còn hoạt động **chỉ tới khi app được cập nhật**, sau đó cần tạo group mới theo Team người nhận và user có thể phải **đăng nhập lại** do token cũ không còn truy cập được. Với **App Groups**, cần quản lý lại registration phù hợp theo Apple; nếu app có **Sign in with Apple**, Apple có quy trình **transfer identifiers**. Vì vậy P9 không được giải bằng cách đổi mỗi DEVELOPMENT_TEAM và phát ngay.

### 40.6. Mười lăm câu hỏi tự kiểm

| Câu hỏi | Đáp án ngắn |
|---|---|
| **1.** File .cer có chứa private key local? | **Không**. |
| **2.** File .mobileprovision có ký thay app? | **Không**, cấp authorization. |
| **3.** Profile xác định mấy chiều theo Apple TN3125? | **Năm**: Who/What/Where/When/How. |
| **4.** App Store profile chứa UDID Ad Hoc list không? | **Không**. |
| **5.** D3 có trong DEV-MAIN fixture? | **Không**, Dev chỉ D1,D2. |
| **6.** D3 có trong ADHOC-MAIN fixture? | **Có**, Ad Hoc D1,D3. |
| **7.** App main profile có ký thay Share Extension? | **Không**, cần matching target identity/profile. |
| **8.** Profile cho G, app không claim G thì đã được App Group access chưa? | **Chưa**; xem signed entitlements. |
| **9.** Profile cho H, app claim G có hợp lệ? | **Không** nếu G không authorized. |
| **10.** Debug get-task-allow thường true hay false? | **True**, theo development policy. |
| **11.** ASC distribution get-task-allow thường true? | **Không**, thường false. |
| **12.** APNs .p8 có dùng ký app không? | **Không**, backend APNs authentication. |
| **13.** TestFlight có phải Ad Hoc với UDID list không? | **Không**. |
| **14.** RC-01 P8 executed/pass là bao nhiêu? | **12/14, 10 PASS/12 executed**. |
| **15.** App transfer giữ Bundle ID nhưng Keychain có thể cần xử lý lại? | **Đúng**, theo quy tắc Apple. |

## 41. Kết luận

Quy trình signing iOS là một **hợp đồng giữa Team, certificate/private key, App ID, provisioning profile, signed entitlements, từng executable target và kênh phân phối**. Certificate trả lời **ai có identity ký**, profile quyết định **ai/app nào/ở đâu/khi nào/được cấp quyền gì**, còn chữ ký thực tế phải claim đúng entitlement được cho phép. Một yếu tố sai có thể khiến archive, install hoặc upload thất bại ngay cả khi Swift code compile hoàn toàn.

**Development, Ad Hoc, TestFlight/App Store Connect và Enterprise** không chỉ là các nhãn xuất file; chúng khác nhau ở **certificate/profile, danh sách thiết bị, Apple processing, vận hành và tác động khi certificate hết hạn/revoke**. Đặc biệt khi có **Share Extension/App Groups**, cần kiểm **main và extension riêng**. Push, Universal Links và Keychain còn có yêu cầu runtime/backend/privacy **ngoài phạm vi chữ ký**.

Với FieldNotes, các trường hợp **D1 Development và D3 Ad Hoc** đáp ứng profile trong mô hình, nhưng **D2 Ad Hoc không được cấp UDID, profile stale thiếu G, extension dùng Development profile khi upload ASC hoặc local CI mất private key** đều có nguyên nhân khác nhau. Điều tra hiệu quả cần kiểm **Who → What → Where → When → How**, cùng **certificate/entitlement trên artifact cuối**, không liên tục tạo certificate mới để thử may.

Một bản phát hành chỉ được đánh giá **GO** khi đã có **bằng chứng kiểm ký của mọi target, đúng distribution method, artifact integrity, TestFlight/device installation, runtime capability tests, secret custody và release owner approval**. Trong fixture RC-01, **10 PASS/12 executed** vẫn là **NO-GO** vì lỗi extension App Group và coverage còn thấp. Để làm tốt hơn, hãy **đảm bảo nhất quán signing assets trước khi archive, kiểm artifact thật sau export, giữ khóa ký an toàn và chuẩn bị rotation/incident runbook**, thay vì xem thông báo “Build Succeeded” là đã hoàn tất phân phối.









