# Quản lý khóa ký, chứng chỉ và danh tính nhóm phát triển

Một ứng dụng di động có thể biên dịch thành công, vượt qua kiểm thử và vẫn **không thể cập nhật cho người dùng đang cài đặt** nếu nhóm đánh mất khóa ký, chọn sai danh tính phát hành hoặc tạo một bản build bằng chứng chỉ không khớp. Với Android, danh tính chữ ký gắn chặt khả năng cập nhật APK theo quy tắc nền tảng; với iOS, Team ID, App ID, certificate, private key, provisioning profile và entitlements cùng tham gia quá trình ký/phân phối. Các tài sản này phải được quản lý như **tài sản vận hành dài hạn của sản phẩm**, không phải “mấy file dev giữ trên laptop”.

Bài **“Quản lý khóa ký, chứng chỉ và danh tính nhóm phát triển”** thuộc chương **Ký và phân phối**, module **MOBILE_APPLICATION_DEVELOPMENT**. Phạm vi module là thiết kế, kiểm thử và phát hành ứng dụng Android/iOS bằng SDK gốc, xử lý vòng đời, quyền truy cập, lưu trữ ngoại tuyến, tác vụ nền và đánh giá giải pháp đa nền tảng. Bài này tập trung vào **danh tính pháp lý/kỹ thuật, chuỗi ký, quản trị khóa và khả năng phát hành liên tục**; CI/CD chỉ là một nơi tiêu thụ danh tính được cấp quyền. Ghi chú bổ sung `SPECIAL_NOTE` được giao rỗng. Không có `PRACTICE_CONTEXT` riêng; dữ kiện lab phía dưới do bài xây dựng và được đánh dấu giả định.

## 1. Bài toán xuyên suốt và mục tiêu học tập

Ứng dụng mẫu **Sổ tay hiện trường** có package Android `com.example.fieldnotes`, bundle ID iOS `com.example.fieldnotes`. Nhóm chuẩn bị phát hành bản có camera, ảnh đính kèm, vị trí, đồng bộ offline và push notifications. Ban đầu có ba người Android/iOS, một người quản lý phát hành và một tổ chức sở hữu tài khoản Google Play/Apple Developer. Một developer nghỉ việc; chiếc Mac của họ từng chứa Apple Distribution private key, còn laptop khác chứa `upload-release.jks`. Nhóm cần chứng minh:

- Bản cập nhật tiếp theo **thực sự thuộc cùng ứng dụng**, được phép cài lên bản cũ theo OS/store.
- Quyền ký và quyền **tải bản phát hành lên store** không bị nhập nhằng.
- Không ai dùng credential của cá nhân đã nghỉ để tiếp tục phát hành; không cần lấy private key bằng cách chia sẻ file qua chat.
- Certificate/profile hết hạn hoặc khóa bị thất lạc có **đường khôi phục được dự liệu**, không phải đổi package/bundle ID tùy tiện.
- Khi chuyển app sang một team/tài khoản khác, danh tính ký, APNs, Keychain/App Groups, Sign in with Apple và các phụ thuộc khác được đánh giá trước.

Sau bài, người học có thể:

1. Phân biệt **private key, public key, certificate, certificate fingerprint, keystore, provisioning profile, API credential và danh tính nhóm**.
2. Phân biệt **code signing / integrity / update continuity / authorization / distribution trust**, không nhầm ký ứng dụng với mã hóa dữ liệu.
3. Giải thích **Google Play App Signing**: app signing key khác upload key, khác tài khoản Play Console/API publishing và fingerprint dùng cho SDK/OAuth.
4. Quản lý JKS/PKCS#12 và public certificate an toàn; kiểm APK signing schemes và khả năng đổi khóa theo Android/Google Play.
5. Hiểu các thành phần Apple: **Apple Developer Team, Team ID, App ID, Bundle ID, Apple Development/Distribution certificates, private key, profiles, entitlements, App Store Connect roles**.
6. Chọn **automatic signing, manual signing hoặc cloud-managed signing** theo nhu cầu phát hành, không mặc định mọi CI đều cần P12.
7. Thiết kế quản lý owner/backup/access/rotation/expiry/incident cho signing assets, bao gồm tình huống nhân viên nghỉ việc.
8. So sánh phát hành Google Play, APK ngoài Play, App Store/TestFlight, Ad Hoc, development và doanh nghiệp mà không trộn sai danh tính.
9. Xây ma trận kiểm thử **signing identity + OS/device + account/permission + update + recovery**.
10. Tự giải tình huống và xác minh định lượng thời gian cảnh báo/coverage/failure impacts có đơn vị rõ.

### 1.1. Fixture độc lập sử dụng trong bài

| Nhãn | Nghĩa | Ghi chú |
|---|---|---|
| `APP-101` | Ứng dụng Sổ tay hiện trường. | Sản phẩm minh họa, không gắn tài khoản thật. |
| `PKG-101` | Android application ID `com.example.fieldnotes`. | Định danh Android, không phải tên khóa. |
| `BID-101` | iOS bundle ID `com.example.fieldnotes`. | Có thể giống chữ với package Android nhưng hệ thống quản lý khác. |
| `PLAY-ORG-A` | Tổ chức sở hữu Play Console của APP-101. | Identity quản trị kênh Play. |
| `APPLE-TEAM-A` | Apple Developer Program team sở hữu app, Team ID giả `TEAMA12345`. | Không phải user Apple Account cá nhân. |
| `UPLOAD-A` | Android upload private key của team khi dùng Play App Signing. | Dùng ký AAB tải lên Play. |
| `APP-SIGN-A` | Android app signing private key do Play quản lý trong fixture. | Dùng ký APK phân phối bởi Play. |
| `CERT-UP-A`, `CERT-APP-A` | SHA-256 fingerprints giả của hai public certificates. | Cố ý khác nhau; không phải fingerprint hợp lệ. |
| `IOS-DIST-A` | Apple Distribution signing identity của Team A. | Chứng chỉ + private key nếu ký local. |
| `PROFILE-APP-A` | App Store Connect distribution profile của APP-101. | Phải khớp Team/App ID/cert/capabilities. |
| `ASC-KEY-A` | API credential riêng để gọi App Store Connect. | Không phải iOS code-signing key. |
| `APNS-KEY-A` | Credential cho backend gửi APNs. | Không phải App Store Connect key. |
| `REL-42` | Release đã được bảo vệ/duyệt ở môi trường học. | Không phải một release đang tồn tại. |
| `A`, `B` | Hai tài khoản người dùng giả để kiểm migration. | Đừng nhầm với developer Team A/B. |
| `DRAFT-101` | Bản nháp offline của tài khoản A. | Phải còn nguyên sau update. |

Các ví dụ khóa, số liệu, tiền tệ, ID, thời gian và kết quả kiểm thử đều **mang tính huấn luyện**, không phải bằng chứng một phát hành thực đã chạy.

## 2. Ký mã là gì, và chữ ký không bảo đảm điều gì?

### 2.1. Mô hình bất đối xứng đơn giản

~~~mermaid
flowchart LR
  CODE[App package bytes] --> HASH[Cryptographic hashing]
  HASH --> SIGN[Sign with approved private key]
  KEY[Private key in approved custody] --> SIGN
  SIGN --> OUT[Signed APK / app bundle]
  CERT[Public certificate / public key] --> VERIFY[Verify signature and identity]
  OUT --> VERIFY
  VERIFY --> POLICY{Platform/store update and distribution policy}
  POLICY --> RESULT[Accept / reject / update decision]
~~~

Private key **ký** thông điệp/hash theo thuật toán và định dạng platform; public key/certificate liên quan dùng **xác minh**. Quy trình thực tế phức tạp hơn sơ đồ: Android có các APK Signature Schemes, iOS dùng hệ thống code signing và trust/provisioning, Play có thể ký lại APK từ AAB. Sơ đồ **không** có nghĩa mọi APK được ký đều được store tin cậy.

### 2.2. Năm khái niệm không thể hoán đổi

| Thuộc tính | Ý nghĩa | Ký mã có tự bảo đảm? |
|---|---|---|
| **Integrity** | Gói code được xác minh không bị sửa trái phép sau ký. | Có trong phạm vi nội dung được scheme bao phủ và khi verify đúng. |
| **Signing identity** | Public key/certificate xác định signer ứng với quy tắc nền tảng. | Có cơ chế identity, nhưng ownership/business authority phải xác minh riêng. |
| **Update continuity** | OS cho phép gói mới cập nhật app đã cài. | Cần cùng hoặc tương thích signing lineage, package/bundle/channel rules. |
| **Publish authorization** | Một account/API principal có quyền đưa bản lên store. | **Không.** Private key ký không tự tạo Play/ASC publisher permissions. |
| **Confidentiality / safe runtime** | Source, API secrets, dữ liệu người dùng không lộ và code không có lỗi. | **Không.** APK/IPA có thể được phân tích; signing không thay security testing. |

### 2.3. Chứng chỉ công khai không chứa quyền ký

Một file `.cer`/`.pem` chứa **public certificate** thường có thể chia sẻ cho bên cần fingerprint/verify. Một file `.p12`/`.pfx` có thể chứa **private key** cùng certificate và cần bảo vệ. Android `.jks`/`.keystore` cũng thường chứa key entry; định dạng không phải bằng chứng lớp phần cứng bảo vệ key. `.p8` của App Store Connect/APNs chứa private key cho **mục đích API**, không dùng như Apple Distribution certificate để ký IPA.

### 2.4. Certificate fingerprints và identity continuity

SHA-256 certificate fingerprint là hash của **certificate được định dạng/encode cụ thể**, không phải password, token hoặc “hash của private key”. Fingerprint hữu ích để đăng ký OAuth/Maps và audit signer, nhưng certificate fingerprint có thể khác khi cùng public key được cấp certificate mới, tùy thiết kế. Khi so cần biết đang fingerprint **certificate nào**: Android upload cert, Android app signing cert, debug cert, hay Apple Distribution cert. Tránh lấy fingerprint của file bất kỳ rồi kết luận app update trust.

### 2.5. App package identity ≠ danh tính người dùng

Android `applicationId`/package + signing identity, iOS Bundle ID/Team ID/App ID/entitlements, và tài khoản người dùng đăng nhập backend là các tầng khác nhau. Việc team đổi khóa signing không được tự động làm DRAFT-101 thuộc user A biến thành dữ liệu user B; data access cần owner/session checks và server authorization độc lập.

## 3. Phân loại tài sản cần quản lý và mức độ nhạy cảm

| Tài sản | Bí mật? | Ai dùng? | Chức năng |
|---|---|---|---|
| Android app signing **private key** | Rất nhạy cảm. | Play App Signing hoặc tổ chức tự giữ theo kênh. | Ký APK và update continuity. |
| Android **upload private key** | Rất nhạy cảm. | Trusted upload/signing job. | Chứng minh upload identity với Google Play. |
| Android public upload/app signing cert | Thường public metadata. | Auditor, API provider, Play Console. | Verify/fingerprint. |
| `.jks`/`.p12` có private key | Nhạy cảm dù có password. | Được cấp quyền ký. | Chứa identity cần bảo quản. |
| Key store/password/passphrase | Secret. | Key custodian/secure workflow. | Mở kho/key. |
| Apple Development private key | Nhạy cảm. | Dev/Xcode theo quyền. | Ký development builds. |
| Apple Distribution private key | Rất nhạy cảm. | Team signing custodian/cloud-managed signing. | Ký distribution builds khi workflow phù hợp. |
| Apple Development/Distribution `.cer` public | Không phải private key. | Xcode/verify/audit. | Public certificate, chain/expiry metadata. |
| Provisioning `.mobileprovision` | Không phải private key, nhưng không public hóa tùy tiện. | Xcode/devices/CI. | App ID/team/cert/entitlements/devices theo loại. |
| `ASC-KEY-A` API `.p8` | Rất nhạy cảm. | App Store Connect automation. | Gọi API, không code-sign. |
| `APNS-KEY-A` API `.p8` | Rất nhạy cảm. | Push provider/server. | Gửi APNs, không upload IPA. |
| Google Play publisher API credential | Secret. | Publish automation. | Quyền app/track theo Play Console. |
| Team ID, package/bundle ID, cert SHA-256 | Public/metadata theo ngữ cảnh. | Build metadata/audit. | Nhận diện tổ chức/app/signing version. |
| Private key backup/escrow artifact | Nhạy cảm bậc cao. | Người/role được ủy quyền theo recovery policy. | Khả năng khôi phục khi mất thiết bị/người quản lý. |

“Đưa vào secret manager” chỉ giải quyết **một phần**: phải bảo vệ cả nơi dùng key, người có quyền sửa mã/build scripts, lifecycle thu hồi, backup và khả năng khôi phục. Ngược lại, certificate/public fingerprint không nhất thiết phải đưa vào kho secret cùng cấp độ, nhưng cần chống sửa metadata đã được phê duyệt.

## 4. Danh tính nhóm phát triển: quyền sở hữu không phải tài khoản cá nhân

### 4.1. Phân tách các lớp danh tính

~~~text
Organization / legal owner
    |
    +-- Google Play developer account
    |       +-- app ownership and Play Console permissions
    |       +-- app signing / upload cert registrations
    |       +-- publishing API principal (scoped to app/track)
    |
    +-- Apple Developer Program Team
            +-- Account Holder / Admin / Developer roles
            +-- Team ID and registered App IDs/capabilities
            +-- signing certificates, keys, provisioning profiles
            +-- App Store Connect account and app-specific roles
            +-- App Store Connect API keys
~~~

Không dùng Apple Account cá nhân của một developer làm “tài khoản công ty” hay giữ Play Console chỉ bằng email riêng khi sản phẩm cần chuyển giao nhân sự. **Quyền sở hữu tổ chức, quyền quản trị tài khoản và quyền dùng một signing key** phải được ghi nhận và kiểm chứng riêng. Apple Developer Program membership, App Store Connect và Developer account access có giao nhau nhưng không phải mọi role cho cùng một quyền.

### 4.2. Asset inventory mẫu

~~~yaml
app: APP-101
organization: MobileProductCompany-Fictional
platforms:
  android:
    applicationId: com.example.fieldnotes
    publisherAccount: PLAY-ORG-A
    playAppSigningEnabled: true
    uploadKeyCustodianRole: mobile-release-custodian
    uploadCertificateFingerprint: CERT-UP-A
    appSigningCertificateFingerprint: CERT-APP-A
    rotationPlaybook: play-upload-key-reset
  ios:
    bundleId: com.example.fieldnotes
    developerTeam: APPLE-TEAM-A
    teamId: TEAMA12345
    signingAsset: IOS-DIST-A
    distributionProfile: PROFILE-APP-A
    appStoreConnectApiKeyHandle: ASC-KEY-A
    pushProviderKeyHandle: APNS-KEY-A
owners:
  accountable: release-owner
  custodian: security-vault-team
  backupApprover: engineering-director
nextReview: "2027-01-15"
~~~

Mẫu này là **bản kê khai metadata giả**, không phải YAML bài học hoặc khóa thực. Không lưu file P12/JKS, secret values, key passwords, recovery phrases hay token vào inventory. Asset handles cần trỏ đến secure store có quyền phù hợp. Trường `uploadCertificateFingerprint: CERT-UP-A` là **ký hiệu**, chưa phải SHA-256 hex fingerprint.

### 4.3. RACI không gộp hết vào một người

| Công việc | Account owner | Signing custodian | Release manager | Developer |
|---|---|---|---|---|
| Chấp thuận điều khoản/duy trì tài khoản. | Chịu trách nhiệm cuối. | Theo dõi liên hệ. | Nhận thông báo. | Không cần quyền owner. |
| Tạo/custody private signing key. | Phê chuẩn quy trình. | Quản lý bảo vệ/backup/revocation. | Chỉ gọi signing service. | Không mặc định có bản sao. |
| Đăng ký upload cert/capability/profile. | Cấp quyền theo platform. | Đối chiếu identity. | Đối chiếu release. | Cung cấp yêu cầu kỹ thuật. |
| Phê duyệt version đưa production. | Theo governance. | Không tự duyệt nội dung. | Điều phối/approve. | Implement và chạy tests. |
| Khóa bị lộ/nhân sự rời nhóm. | Quản lý quyền account. | Thu hồi/rotate và audit. | Dừng/phục hồi release. | Phối hợp test. |

Một nhóm nhỏ có thể gộp chức danh, nhưng **tách quyền theo chức năng và bằng chứng phê duyệt** là điều quan trọng. Developer có thể sử dụng Xcode Automatic Signing dưới quyền được cấp mà không cần sở hữu tất cả distribution keys. Apple/GitHub/Play roles thay đổi theo chương trình và account, phải kiểm entitlement/quyền thực có trước khi tạo/revoke asset.

### 4.4. Nhân sự nghỉ việc: thu quyền chứ không chỉ đổi mật khẩu

Gỡ user khỏi Apple Developer/App Store Connect/Play Console, Git host, CI, vault, key backup access, signing service và push/backend systems theo **tập quyền đã kiểm**. Kiểm người đó có từng export P12/JKS hoặc API keys không; nếu private key có thể nằm ngoài hệ thống kiểm soát, đánh giá **rotation/revocation và store impact**, không tin chỉ xóa account là bản sao đã biến mất. Giữ audit history, người kế nhiệm và recovery approvals để không làm release dừng vì mất sole owner.

## 5. Android: khóa ký ứng dụng và khóa upload là hai quyền khác nhau

### 5.1. Chuỗi Google Play App Signing

~~~mermaid
sequenceDiagram
  participant TEAM as APP-101 release team
  participant UP as UPLOAD-A private key
  participant PLAY as Google Play
  participant AS as APP-SIGN-A Play-managed key
  participant USER as Android device
  TEAM->>UP: Sign AAB from approved release
  UP-->>TEAM: Upload-signed AAB
  TEAM->>PLAY: Submit AAB with publisher authorization
  PLAY->>PLAY: Verify registered upload certificate
  PLAY->>AS: Generate/sign delivery APKs
  AS-->>PLAY: APKs signed with app signing identity
  PLAY-->>USER: Device-specific signed APKs
~~~

**Upload key** được nhóm dùng ký AAB gửi Google Play. **App signing key** do Play giữ khi nhóm dùng Play App Signing là signer của APK được phân phối. Hai key có thể khác hoàn toàn. Google Play xác minh upload certificate nhưng dùng app signing key để ký bản tới user. Ngược lại, **publisher API credential** chỉ quyết định account có được tải build lên track/app nào, không thay chức năng private key. Tham khảo [Android Developers — Sign your app](https://developer.android.com/studio/publish/app-signing).

### 5.2. Ba identities cần ghi ở release manifest

~~~text
APP-101 on Google Play:
  applicationId: com.example.fieldnotes
  owner: PLAY-ORG-A
  uploadCertSHA256: CERT-UP-A
  appSigningCertSHA256: CERT-APP-A
  versionCode: (approved build number)
  artifactType: Android App Bundle
  publishAccount: scoped authorized principal

Do not assume CERT-UP-A == CERT-APP-A.
~~~

Nếu dịch vụ OAuth/Maps cần **SHA-1/SHA-256 của app cài trên máy**, tra requirement provider rồi lấy fingerprint của **Play app signing certificate** cho bản phân phối qua Play. Build debug/local sideload có signer khác và có thể cần registered fingerprint riêng cho môi trường thử nghiệm; đừng đăng ký debug fingerprint rộng vào production API chỉ để chữa 403.

### 5.3. Luồng ngoài Google Play

Khi phát APK trực tiếp, qua MDM hoặc cửa hàng khác, bên phân phối cần APK có chữ ký mà Android chấp nhận. Nếu nhóm giữ private app signing key cho kênh đó, việc mất key có thể làm ngắt đường cập nhật; nếu dùng signer khác với Play-distributed APK, việc thay thế/cập nhật qua kênh khác bị giới hạn theo signing identity/lineage/policy. Cần thiết kế **signer continuity đa store** ngay từ đầu: không coi upload key cho Play là app signing key dùng trên mọi store.

### 5.4. Không tự đổi applicationId để vượt mất khóa

Nếu không còn key hợp lệ cho một installed app, đổi `applicationId` thường tạo **một ứng dụng khác**, không phải update bản cũ. Người dùng có thể mất migration path, storage sandbox, notification channels, integration OAuth và store history. Xem key rotation/upgrade capabilities phù hợp API level và kênh phân phối trước; không đổi ID như một “biện pháp cứu” không có kế hoạch dữ liệu.

## 6. Android keystore, alias, public certificate và kiểm tra đúng loại artifact

### 6.1. File keystore không phải là certificate

`release-upload.jks` có thể chứa một hay nhiều entries; một entry có alias, private key và certificate chain. `alias` là tên chọn entry, không phải secret hay fingerprint. `storePassword` có thể khác `keyPassword` tùy loại keystore; hai giá trị này không làm private key an toàn nếu bị lưu cùng JKS trong repo. Một file `upload_certificate.pem` công khai xuất từ keystore không chứa private key và chỉ phục vụ verify/register identity.

### 6.2. Xem public certificate metadata

Trên máy/runner **được phép** có keystore để kiểm:

~~~bash
# Inspect only metadata of an already-authorized keystore.
# This command may ask interactively for the keystore password.
keytool -list -v \
  -keystore /protected/path/to/upload-release.jks \
  -alias upload-key
~~~

Không thêm `-storepass password123` vào shell command history, CI logs hoặc issue tracker. Công cụ có thể in serial, fingerprints, validity và subject; ghi riêng SHA-256/alias/asset ID vào inventory, **không đính kèm JKS**. Công cụ mới/keystore type khác cần kiểm `-storetype` và provider phù hợp.

### 6.3. Xuất public certificate, không xuất private key

~~~bash
keytool -exportcert -rfc \
  -keystore /protected/path/to/upload-release.jks \
  -alias upload-key \
  -file /protected/work/output-upload-cert.pem
~~~

Đây là cách export **public certificate**, không phải cách sao lưu private key. Public PEM dùng để gửi Google Play trong quy trình đăng ký/reset upload key hoặc dùng cho kiểm tra theo quy trình. Không đưa toàn bộ key store vào ticket hỗ trợ để yêu cầu người khác “tự lấy SHA”.

### 6.4. Không nhầm signed AAB với signed APK

~~~bash
# AAB has a JAR-style signing workflow; inspect with jarsigner.
jarsigner -verify -strict -certs app-release.aab

# An APK uses Android APK signature schemes; verify with apksigner.
apksigner verify --verbose --print-certs app-release.apk
~~~

`apksigner verify` dành cho APK; không dùng nó làm công cụ kiểm chuẩn AAB. Ngược lại `jarsigner -verify` trên APK **không** xác minh đầy đủ các Android APK Signature Schemes hiện đại. Muốn biết APK được Play phân phối có signer nào, hãy kiểm exact Play-generated APK/artifact theo khả năng trích xuất và Play Console, không so SHA-256 của AAB với APK.

### 6.5. Tạo key là quyết định dài hạn

Key mới cần thuật toán/độ dài/validity phù hợp tiêu chuẩn Google Play/Android/store hiện hành, kênh phân phối và thiết bị mà sản phẩm hỗ trợ. Chọn custodian, backup, quyền export, recovery trước khi tạo; dùng approved key-generation procedure/vault. **Đừng lấy ví dụ thuật toán/`-validity` cũ trên blog và coi đó là chính sách mặc định**, đặc biệt khi có yêu cầu multi-store signing hoặc key rotation.

### 6.6. Điểm đối chiếu trong Play Console

Ở phần **App integrity / App signing** (tên UI có thể đổi), ghi lại cho APP-101: upload certificate fingerprint, app signing certificate fingerprint, enrollment status, key upgrade/reset history và authorized roles. Không dựa chỉ vào file `release-upload.jks` trên một laptop; keystore có thể đúng file nhưng không còn là upload identity Play đã đăng ký.

## 7. Android APK Signature Schemes và đổi khóa có giới hạn nền tảng

### 7.1. Các schemes có mục đích khác nhau

| Scheme | Ý nghĩa khái quát | Cảnh báo |
|---|---|---|
| **v1 (JAR signing)** | Cơ chế ký tương thích Android cũ theo entries. | Không thay verify v2/v3 trên Android mới. |
| **v2** | APK signature bao phủ nội dung APK ở cấp cấu trúc file. | Không phải phương án đổi signer tự động. |
| **v3** | Tiếp nối v2 và hỗ trợ **proof-of-rotation / signing lineage** trên platform hỗ trợ. | Key rotation không có nghĩa mọi Android đời cũ sẽ chấp nhận. |
| **v3.1** | Android 13+ bổ sung SDK-targeted rotation behavior. | Có thể dùng signer mới trên Android 13+, signer cũ trên các thiết bị cũ hơn. |
| **v4** | Chữ ký phụ trợ cho một số luồng cài đặt tăng dần/incremental install. | Không là thay thế tổng quát của v2/v3 cho release. |

Đây là **mô hình học tập**, không phải hướng dẫn tự chỉnh signer block thủ công. Lựa chọn `minSdkVersion`/`maxSdkVersion` khi verify bằng `apksigner` và cách Play ký, upgrade key cần đối chiếu tài liệu Android build tools đúng phiên bản. Android 13 hỗ trợ v3.1 nhằm giải quyết các tình huống signer rotation theo API level. Tham khảo [Android 13 — APK Signature Scheme v3.1](https://developer.android.com/about/versions/13/features#apk-signature-scheme-v31).

### 7.2. Signing lineage khác việc “có hai certificates”

Android có cơ chế chứng minh lineage/rotation với signature scheme phù hợp trên thiết bị hỗ trợ; chỉ tạo key B và kèm cert A, cert B trong file ZIP **không** làm OS tự tin rằng A→B hợp lệ. Muốn nâng key, phải dùng workflow được SDK/store hỗ trợ và kiểm đường update từ installed app thật trên từng dải OS. Không sửa `.idsig`/APK signature blocks bằng tay để “bổ sung cert”.

### 7.3. Google Play app-signing key upgrade

Google Play có quy trình **upgrade app signing key** riêng. Trong trường hợp được hỗ trợ, Play sử dụng signer mới cho một số thiết bị Android mới, signer cũ cho thiết bị cũ; yêu cầu cụ thể và khả năng tiếp tục update phải kiểm theo chương trình và thời điểm. **Không** đồng nhất quy trình này với reset upload key. Xem [Android Developers — Upgrade your app signing key](https://developer.android.com/studio/publish/app-signing#upgrade_key).

### 7.4. Test đường nâng cấp thực tế

Một bài test phải có **APK/ứng dụng bản cũ đã cài bằng kênh đúng**, sau đó cung cấp bản mới bằng kênh định kiểm và quan sát installed package/signature/update result. Không chỉ install sạch bản mới rồi tuyên bố update continuity. Kiểm rằng local DB, file ảnh, KeyStore-dependent ciphertext, outbox và trạng thái người dùng vẫn còn; không cấp quyền tắt xác minh chữ ký để “cài được”.

## 8. Quy trình xử lý mất hoặc lộ khóa Android

### 8.1. Mất upload key khi dùng Play App Signing

Nếu `UPLOAD-A` đã mất hoặc nghi lộ, nhóm có thể tạo upload key mới và yêu cầu **reset upload key trong Play Console** theo quy trình được hỗ trợ. Google Play **không** tự thay app signing key chỉ vì upload key được reset; installed app continuity vẫn gắn app signing identity trong mô hình đó. Cần xác thực đăng ký upload cert mới trước khi ký/bật release tiếp theo. Xem [Android Developers — Reset a lost or compromised private upload key](https://developer.android.com/studio/publish/app-signing#reset_upload_key).

### 8.2. Mất app signing key tự quản lý

Nếu APP-101 phát APK ngoài Play và key ký chính chỉ có một bản trên laptop đã bị xóa, tình huống có thể rất nghiêm trọng: signing key mới không tự được chấp nhận như update. Xem có **escrow/backup hợp lệ** không, khả năng supported rotation/lineage trên target OS, kênh phát hành và phương án chuyển dữ liệu có được người dùng đồng ý hay không. Không khẳng định có thể “reset key qua Play” khi kênh đó không dùng Play App Signing.

### 8.3. Lộ key khác với mất key

| Sự cố | Xử lý trọng tâm |
|---|---|
| Upload key **mất**, không có bằng chứng bị lấy. | Verify assets/recovery; request upload-key reset; không tự giả rò rỉ. |
| Upload key **đã xuất hiện trong repo/log**. | Chặn phát hành, đánh giá blast radius, reset/revoke, kiểm release history và bản sao. |
| App signing key tự quản lý **nghi bị lộ**. | Incident response cấp cao, đánh giá quyền ký gói độc hại và update options. |
| Publisher API credential **bị lộ**. | Revoke/rotate publisher access, kiểm track/app API actions; thay JKS **không** thay credential này. |
| Certificate public **bị tải về**. | Không tự gọi là compromise private key; xác minh không lộ key/private material. |

### 8.4. Recovery có thể cần nhiều bên

Team release, chủ tài khoản Play, security key custodian, store support và backend phải thống nhất trước khi thực hiện reset/upgrade. Khi app dùng SDK yêu cầu signing cert fingerprints, hãy cập nhật các đăng ký cần thiết sau key upgrade theo **đúng signer xuất hiện ở từng channel/device**, không cho tất cả fingerprints vào production mà không có review.

## 9. Apple Developer Team: Team ID, Bundle ID, App ID và Account Holder

### 9.1. Các lớp định danh iOS

| Thành phần | Minh họa APP-101 | Ý nghĩa |
|---|---|---|
| Apple Developer Program membership | `APPLE-TEAM-A` | Tài khoản cá nhân/tổ chức tham gia chương trình, có người chịu trách nhiệm pháp lý. |
| Team ID | `TEAMA12345` (giả) | Định danh team dùng trong nhiều signing/capability contexts. |
| Bundle ID | `com.example.fieldnotes` | Nhận diện app target trong Xcode. |
| Registered App ID | Explicit App ID gắn bundle ID và capabilities. | Quản lý các dịch vụ Apple/capabilities liên quan ứng dụng. |
| App Identifier Prefix | Thường liên hệ Team ID nhưng **không luôn có thể đồng nhất** với Team ID trong lịch sử/chuyển app. | Xuất hiện trong application-identifier/Keychain entitlements tùy app. |
| App Store Connect app record | Bản ghi APP-101 trên store. | Quản lý builds, metadata, TestFlight, store distribution. |
| Apple Account của developer | User cá nhân được cấp quyền. | Không phải signing identity của tổ chức nếu quyền/role khác. |

Không tạo bundle ID mới chỉ vì thay nhân sự, chứng chỉ hết hạn hoặc chuyển quyền quản trị. Tăng version/build number trong App Store Connect/Xcode có quy tắc riêng, không tự đổi identity app.

### 9.2. Team ID không phải “mật khẩu ký”

Team ID và Bundle ID có thể được đặt trong build configuration/audit manifest; không dùng chúng như secret, cũng không xem biết Team ID là đủ quyền ký. Một app được ký bởi Team A với certificate/profile hợp lệ không thể tùy tiện chuyển sang Team B bằng việc thay chuỗi `DEVELOPMENT_TEAM` trong Xcode mà không quản lý app record/capabilities/transfer chính thức.

### 9.3. Apple roles và khả năng tạo certificate

Các quyền **Account Holder, Admin, Developer, App Manager** có phạm vi khác nhau giữa Apple Developer Program và App Store Connect. Theo tài liệu hiện hành của Apple, distribution certificates gắn với **team**; tạo chúng thường cần quyền **Account Holder/Admin** trong giao diện tài khoản, trong khi Xcode Automatic Signing/cloud-managed resources có quyền và hành vi riêng. Membership cá nhân không có cấu trúc team management giống tổ chức. Kiểm [Apple Developer — Certificates overview](https://developer.apple.com/help/account/certificates/certificates-overview) và [Roles and access](https://developer.apple.com/help/account/access/roles) tại thời điểm cấp quyền.

Không gắn API Team Admin cho một CI upload TestFlight chỉ vì “dễ hoạt động”; dùng least privilege và đánh giá developer/cloud-managed signing permissions theo hệ thống Apple thực.

### 9.4. Khác biệt giữa quyền “tạo profile” và “submit build”

Một developer có thể được phép archive/test app nhưng không có quyền tạo mới distribution assets hoặc quản lý tất cả apps. Ngược lại, Account Holder có quyền rộng về membership/billing nhưng không nên là tài khoản CI thường trực. Quyết định ai có quyền `Certificates, Identifiers & Profiles`, ai được upload build, ai được release TestFlight/prod là những policy **riêng**, có thể cần App Store Connect role và access-to-app permissions.

### 9.5. Extensions và companion apps

Main app, widget extension, notification service extension, App Clip hoặc watch target có thể cần **bundle ID/registered App ID/provisioning/capability** tương ứng. Không dùng main app profile cho mọi target rồi tắt entitlements khi build báo lỗi. App Groups/Keychain sharing/push capabilities có hậu quả runtime và data migration, cần được inventory theo từng target.

## 10. Apple Development và Apple Distribution certificates

### 10.1. Certificate gắn với key pair

Quy trình manual signing truyền thống:

~~~mermaid
sequenceDiagram
  participant MAC as Authorized Mac / key store
  participant CSR as Certificate signing request
  participant APPLE as Apple Developer Account
  participant KC as Signing Keychain identity
  MAC->>MAC: Generate private/public key pair
  MAC->>CSR: Create CSR containing public-key request
  CSR->>APPLE: Submit CSR with proper role
  APPLE-->>MAC: Apple-issued public certificate (.cer)
  MAC->>KC: Install certificate next to matching private key
  KC-->>MAC: Valid signing identity for allowed purpose
~~~

**CSR không chứa bản sao private key có thể dùng để ký**; private key phải được quản lý tại nơi sinh hoặc dịch vụ tạo key. File `.cer` tải về từ Apple thường chỉ là public certificate; khi import `.cer` trên **một Mac khác không giữ private key tương ứng**, Keychain không tự sinh private key trùng. Khi cần chuyển một signing identity **được phép export**, phải có quy trình bảo vệ P12/PKCS#12 hoặc sử dụng cloud-managed signing. Xem [Apple — Create a certificate signing request](https://developer.apple.com/help/account/certificates/create-a-certificate-signing-request/).

### 10.2. Development certificate

Được dùng trong phát triển/chạy app trên thiết bị test theo profile/capability tương ứng. Không nên dùng một key development cá nhân làm căn cứ phân phối production cho cả team. Theo tài liệu Apple, development certificates thường gắn với thành viên cá nhân; phân quyền tạo/chỉnh khác nhau theo role, Xcode automatic signing và loại chương trình.

### 10.3. Distribution certificate

Được dùng với quy trình phân phối App Store Connect/Ad Hoc/enterprise khi applicable. Chứng chỉ có ngày hiệu lực/hết hạn và Team identity; private key của identity phải thực sự accessible cho signing tool hoặc signing service. Không đồng nhất `Apple Distribution` của iOS với `Developer ID` dùng cho ứng dụng macOS ngoài Mac App Store, hay chứng chỉ APNs.

### 10.4. Certificate validity và signing trust

Ngày hết hạn là thuộc tính của **certificate**; private key không tự “hết hạn” theo cách tương tự. Một expired distribution certificate có thể làm không ký/submission mới được nhưng **không suy rằng mọi app iOS đã cài qua App Store ngay lập tức ngừng chạy**; cơ chế phân phối Store, Ad Hoc và Enterprise khác nhau. Cần review từng kênh, thời điểm, profile và trạng thái revoke, không quy một câu cho mọi app.

### 10.5. Khi nào không cần export P12

Xcode Automatic Signing và **Apple cloud-managed certificates** có thể quản lý việc ký distribution thông qua tài khoản/quyền thích hợp; không bắt buộc nhóm luôn xuất private key ra P12. Apple mô tả Xcode có thể cloud-sign trong luồng Xcode Organizer phù hợp và cloud-managed certificate lifecycle có cơ chế xoay vòng của Apple. Kiểm [Apple — Cloud-managed certificates](https://developer.apple.com/help/account/certificates/cloud-managed-certificates/) và quyền account; nếu tự dùng công cụ local signing manual, yêu cầu khác.

### 10.6. Không sao chép private key để “cho cả team dùng”

Một P12 có thể được export hợp lệ cho signing automation được quản lý, nhưng càng nhiều laptop/runner có bản sao private key, blast radius càng lớn. Ưu tiên key custody có inventory/quyền/backup/rotation, hoặc managed signing khi phù hợp. Thay đổi chính sách phải kiểm khả năng ký app extensions, profile compatibility và quy trình khôi phục khi không có internet/cloud access.

## 11. Provisioning profile: thông tin ràng buộc, không phải chìa khóa riêng

### 11.1. Profile có gì?

Provisioning profile là dữ liệu có chữ ký do Apple cấp, gắn **Team/App ID, entitlement/capabilities, kiểu distribution, certificate phù hợp**, và với một số loại còn có danh sách thiết bị UDID được phép cài. Nó không tự chứa private key ký app. Thay bằng text editor để chỉnh Bundle ID/entitlements/device entries sẽ phá tính hợp lệ/chữ ký của profile.

### 11.2. Bảng phân biệt theo kênh

| Profile/phân phối | Phục vụ | Thiết bị | Cần lưu ý |
|---|---|---|---|
| **Development** | Chạy/debug app trên thiết bị trong development workflow. | Thường theo thiết bị được đăng ký khi manual signing. | Development certificate, App ID/capabilities khớp. |
| **Ad Hoc** | Phân phối build test cho thiết bị đã đăng ký ngoài App Store Connect. | UDIDs của devices đã đăng ký. | Distribution certificate + Ad Hoc profile, giới hạn thiết bị chương trình. |
| **App Store Connect** | Upload archive cho App Store/TestFlight. | Không phải danh sách UDID Ad Hoc. | Distribution identity, explicit App ID, entitlements đúng. |
| **Enterprise/In-House** | Phân phối nội bộ cho tổ chức **được phép** tham gia Apple Developer Enterprise Program. | Theo điều khoản và cơ chế quản trị doanh nghiệp. | Không là kênh phát hành công khai cho mọi người dùng. |

Apple có hướng dẫn riêng cho [development profile](https://developer.apple.com/help/account/provisioning-profiles/create-a-development-provisioning-profile), [Ad Hoc profile](https://developer.apple.com/help/account/provisioning-profiles/create-an-ad-hoc-provisioning-profile) và [App Store Connect profile](https://developer.apple.com/help/account/provisioning-profiles/create-an-app-store-provisioning-profile/). Tên mục UI có thể đổi; không lấy profile Ad Hoc làm App Store upload rồi sửa `ExportOptions.plist` để “lách”.

### 11.3. Team + App ID + cert + entitlements + distribution method

~~~text
PROFILE-APP-A is considered compatible only if:
  team            = APPLE-TEAM-A
  registered AppID corresponds to BID-101
  distribution    = App Store Connect for intended upload
  signing cert    = IOS-DIST-A or managed approved identity
  entitlements    = approved capabilities for this target
  valid date/state = not expired/revoked/incompatible

If widget/extension exists:
  validate each extension target and its AppID/profile.
~~~

### 11.4. Profile hết hạn và certificate hết hạn khác nhau

Nếu `PROFILE-APP-A` hết hạn nhưng certificate vẫn hợp lệ, có thể regenerate profile theo Apple workflow mà **không nhất thiết đổi private key**. Nếu certificate bị revoked/expired, profile liên quan có thể cần regenerate với identity mới. Nếu lỗi do App Groups/push/CloudKit capability mới thì cũng cần cập nhật App ID/profile, không tự revoke certificate chỉ vì error message chứa “provisioning”.

### 11.5. Automatic signing và manual signing

**Automatic Signing**: Xcode có thể tạo/quản lý App IDs, profiles, signing assets theo quyền cho phép; giảm thao tác thủ công nhưng cần inventory/approval để tránh drift. **Manual Signing**: nhóm duyệt và provision assets cụ thể, có khả năng tái tạo tốt hơn nếu kiểm version, nhưng phải tự lo expiration/compatibility/backup. Hai cách không tự cho biết bảo mật tốt hơn; phụ thuộc access controls/managed signing/đường cấp quyền.

## 12. Entitlements, Keychain access groups và danh tính app sau chuyển giao

### 12.1. Entitlement là quyền có ràng buộc hệ thống

Entitlements mô tả khả năng app được phép sử dụng: push notifications, App Groups, Keychain sharing, associated domains, iCloud/CloudKit, Apple Pay, Sign in with Apple và các quyền khác khi applicable. Không thể chỉ thêm một entitlement string vào `.entitlements` để tự có quyền; Registered App ID/capability/profile/signature/OS checks còn phải tương thích.

### 12.2. Team ID và app identifier prefix

Ví dụ một entitlement `application-identifier` thường gồm **prefix + bundle ID**, còn Keychain access group dùng prefix và group identifier theo cấu hình. Prefix có thể tương ứng Team ID trong nhiều trường hợp nhưng có ngoại lệ lịch sử và chuyển giao. Khi đổi Apple Developer team, không giả định chỉ đổi `DEVELOPMENT_TEAM` là mọi Keychain item còn đọc được.

### 12.3. Hậu quả chuyển team đối với dữ liệu

Theo tài liệu chuyển app của Apple, với ứng dụng dùng **Keychain sharing**, quyền truy cập nhóm Keychain có thể thay đổi sau khi cập nhật bản build thuộc team nhận, khiến người dùng **phải đăng nhập lại** nếu token cũ không còn truy xuất được. Cần thiết kế auth UX, phục hồi phiên, quản lý offline drafts và backend account ownership. Đọc [Apple — Overview of app transfer](https://developer.apple.com/help/app-store-connect/transfer-an-app/overview-of-app-transfer) để lập danh sách capabilities cụ thể, không tự khẳng định mọi Keychain item đều mất hoặc mọi dữ liệu đều giữ.

### 12.4. APNs, Sign in with Apple, Apple Pay và App Groups

Khi chuyển APP-101 từ Team A sang Team B, việc cấp APNs provider credentials mới, backend token signing, user transfer identifiers cho Sign in with Apple, Apple Pay merchant IDs hoặc App Groups có thể cần chuẩn bị riêng. Các phụ thuộc này không tự đi theo một file certificate hay một lệnh `xcodebuild archive`. Team tiếp nhận phải xác minh điều kiện hỗ trợ/chuyển giao của từng capability/app service với tài liệu Apple cập nhật.

### 12.5. Không làm mất bản nháp offline khi thay signing team

`DRAFT-101` thuộc tài khoản user A, lưu trong private container. Nếu key/auth access thay đổi, app cần có nhánh **session unavailable → reauthenticate → reconcile offline outbox**; không xóa nháp hay dùng token B để đồng bộ dữ liệu A. Trường hợp quyền truy cập Keychain item cũ bị mất có thể cần recovery design trước bản cập nhật đầu tiên của Team B; không thể mặc định khôi phục token cũ nếu OS bảo vệ theo group không còn hợp lệ.

## 13. Kiểm chứng danh tính ký trên macOS và trong gói iOS

### 13.1. Public certificate và signing identity trong Keychain

~~~bash
# Display valid code-signing identities available to this Keychain context.
security find-identity -v -p codesigning

# Inspect signer information of an existing .app without changing it.
codesign --display --verbose=4 /path/to/FieldNotes.app

# Verify code signature. Nested extensions/frameworks also need checking.
codesign --verify --strict --verbose=2 /path/to/FieldNotes.app

# Inspect entitlements; treat output as internal audit metadata.
codesign -d --entitlements :- /path/to/FieldNotes.app
~~~

Các lệnh dùng **đường dẫn giả**, không tạo/xóa certificate và không khẳng định đã chạy. `security find-identity` chỉ trả về identity có sẵn với key và certificate phù hợp trong Keychain search list/current process; **không** chứng minh workflow upload store có quyền. `codesign --verify` trên top-level app không thay kiểm đầy đủ nested code, provisioning profile, App Store Connect processing hoặc runtime entitlements. Đối với Xcode automatic/cloud signing, kiểm report/xcodebuild archive/export và hành vi provider tương ứng.

### 13.2. Xem profile mà không công khai UDIDs

~~~bash
# Decode CMS to inspect an authorized profile, in a restricted lab.
# Profile metadata may include registered device identifiers.
security cms -D -i /path/to/PROFILE-APP-A.mobileprovision
~~~

Profile decode có thể chứa TeamIdentifier, application-identifier entitlements, DeveloperCertificates, UUID, ExpirationDate, ProvisionedDevices tùy loại. Không chuyển toàn bộ output vào issue công khai; chỉ ghi **profile UUID/asset ID, Team/App ID, expiration, cert fingerprints và capability conclusions** theo policy. Đừng tin một profile trên disk là profile đang được Xcode chọn nếu có automatic signing/profiles cache.

### 13.3. Cần xác minh cả archive lẫn IPA

~~~text
Approved release metadata:
  commit             = REL-42 commit SHA
  bundleIdentifier   = com.example.fieldnotes
  developerTeam      = APPLE-TEAM-A
  expectedCert       = IOS-DIST-A public fingerprint
  profile            = PROFILE-APP-A
  distribution       = App Store Connect

Verified output:
  archive success is necessary but not sufficient
  IPA export succeeds under reviewed signing options
  signature/team/entitlements/embedded code match expectation
  App Store Connect accepts and processes exact build
~~~

Không coi tên file `FieldNotes.ipa` hoặc thông báo `ARCHIVE SUCCEEDED` là bằng chứng cuối. Việc upload store thành công cũng không thay kiểm build source, app capabilities và runtime dữ liệu người dùng.

### 13.4. App extensions và quyền cấp phát

Một extension có `com.example.fieldnotes.ShareExt`/App Group riêng cần entitlement/profile phù hợp. Nếu main app ký đúng nhưng extension bị thiếu profile, export có thể fail hoặc chức năng chỉ lỗi trên device. Kiểm từng target trong bundle, nhất là push notification service extension, widgets và các phần chứa dữ liệu bảo vệ.

## 14. App Store Connect API keys và APNs keys không phải certificate ký app

### 14.1. Ba luồng khác nhau

~~~mermaid
flowchart LR
  IPA[IPA code signature] --> DIST[Distribution identity / managed signing]
  ASC[ASC API .p8 private key] --> JWT[Short-lived JWT]
  JWT --> API[App Store Connect API calls]
  APNS[APNs provider .p8 private key] --> PUSH[Backend APNs requests]
  API --> REVIEW[Build/TestFlight/App Store management]
  PUSH --> DEVICE[Push notification delivery]
~~~

`ASC-KEY-A` dùng xác thực App Store Connect API. `APNS-KEY-A` dùng xác thực push provider requests từ backend theo cơ chế được Apple hỗ trợ. Cả hai có thể là `.p8`, nhưng **mục đích, quyền và service endpoints khác nhau**. Không đưa APNs provider private key vào bundle iOS hoặc dùng ASC private key làm đầu vào `codesign`.

### 14.2. App Store Connect key roles

Key quản trị của team có thể ảnh hưởng nhiều apps theo role; individual API key có giới hạn gắn user/app/endpoint khác. Việc API key đủ dùng endpoint “upload build” không chứng minh nó có thể tạo certificate/revoke user. Cấp quyền theo **tác vụ cụ thể và app scope** khi dịch vụ hỗ trợ, kiểm key type/role trong [App Store Connect API documentation](https://developer.apple.com/documentation/appstoreconnectapi) và user access.

### 14.3. Private API key không được tải lại tùy ý

Khi tạo ASC API key, việc tải private key thường chỉ được cho phép theo chính sách một lần; cần secure custody ngay tại thời điểm tạo và chuẩn bị revoke/replacement. Không dựa vào khả năng “đăng nhập portal để tải lại `.p8`” trong runbook. Nếu `ASC-KEY-A` mất và chưa có bản sao hợp lệ, xử lý theo cơ chế **thu hồi/tạo key mới**, không cố gắng tái tạo bytes private key từ Key ID.

### 14.4. Time-bound JWT và quyền người gọi

JWT được tạo bằng private key API và có hạn thời gian theo Apple contract, khác lifetime của private key. Token 401 có thể do key revoked, Issuer/Key ID sai, role/endpoint không tương thích, đồng hồ lệch hoặc JWT expired; không xử lý bằng cách nâng JWT lifetime vô hạn hoặc in private key để debug.

## 15. Kênh phân phối quyết định signing identity, không chỉ file extension

### 15.1. Android và iOS có hệ thống kênh riêng

| Kênh | Gói người dùng nhận | Signer/quyền liên quan | Bài kiểm bắt buộc |
|---|---|---|---|
| Google Play App Signing | Play-generated APKs/device-specific splits | Play app signing key; upload AAB được ký bằng upload key. | Install/update từ Play, fingerprint đúng, store track. |
| APK trực tiếp/MDM/ngoài Play | APK do bên phát hành cung cấp | Private app signing key và Android signature verification. | Update lineage trên OS hỗ trợ, packageId/cert. |
| Android debug/internal | Debug/test build | Debug/test key, không dùng để thay production. | Tách package/track/devices và credentials. |
| App Store iOS | App phân phối qua App Store | Apple distribution/signing và store validation. | Đúng Team/App ID/capabilities, App Store processing. |
| TestFlight | Beta qua App Store Connect/TestFlight | Distribution/upload rights và TestFlight workflow. | Testers/expiry/entitlements, không nhầm Ad Hoc. |
| iOS Ad Hoc | IPA cho devices đã đăng ký | Distribution cert, Ad Hoc profile và UDIDs. | Cài được trên đúng registered test devices. |
| iOS Development | Xcode/development devices | Development cert/profile và code signing. | Developer mode/device/profile và quyền phù hợp. |
| Apple Enterprise/In-House | Ứng dụng nội bộ được phân phối theo chương trình phù hợp | Enterprise identity/profile/cert, quản trị nội bộ. | Tuân chương trình Apple, profile/cert validity, MDM distribution. |

TestFlight builds không được hiểu là Ad Hoc builds chỉ vì đều “gửi cho tester”. Cách Xcode tạo archive và chọn distribution option ảnh hưởng signer/profiles; xem [Apple — Distributing your app for beta testing and releases](https://developer.apple.com/documentation/xcode/distributing-your-app-for-beta-testing-and-releases).

### 15.2. Business continuity gắn với kênh

Đối với Google Play App Signing, mất upload key có hỗ trợ reset. Đối với APK tự quản lý signer ngoài Play, mất key có thể ảnh hưởng đường cập nhật. Với App Store, mất local P12 không nhất thiết cần đổi Bundle ID nếu có managed/reissued certificate/profile theo Apple team, nhưng app transfer/capabilities cần xem riêng. Với Enterprise/iOS internal, certificate/profile hết hạn có thể gây gián đoạn truy cập, nên monitor chính xác kênh và thời hạn.

### 15.3. Cùng tên ứng dụng không phải cùng identity

Android có thể có package `com.example.fieldnotes.demo` và `com.example.fieldnotes` là hai app; iOS có bundle ID khác cho môi trường QA. Không đăng ký cùng push/OAuth credentials cho mọi environment không kiểm soát. Signing identities của test/dev không nên có quyền publish production, dù marketing name và icon giống nhau.

### 15.4. Định nghĩa release lineage sớm

Nếu tổ chức dự định phát nhiều store/tài khoản, hoặc chuyển app cho pháp nhân khác, hãy ghi kênh, application IDs, signing cert identity, package/version migration, key custody và backend app links ngay từ product plan. Đây là một quyết định khó sửa sau khi có hàng triệu installed apps.

## 16. Vòng đời signing asset: tạo, cấp quyền, dùng, sao lưu, thay và huỷ

### 16.1. Vòng đời một asset

~~~mermaid
flowchart TD
  NEED[Approved signing requirement] --> CREATE[Generate or enroll signing identity]
  CREATE --> REGISTER[Register public certificate / App ID / role]
  REGISTER --> STORE[Protected key custody / service]
  STORE --> USE[Use in authorized signing workflow]
  USE --> AUDIT[Record signer fingerprint, artifact digest and owner]
  AUDIT --> REVIEW{Expiry / compromise / team or policy change?}
  REVIEW -->|No| USE
  REVIEW -->|Yes| REPLACE[Safe rotation/reset/reissue plan]
  REPLACE --> VERIFY[Prove update, profile, channel compatibility]
  VERIFY --> REVOKE[Revoke/disable old permission when safe]
  REVOKE --> RETAIN[Retain public audit metadata and approved recovery records]
~~~

Thời điểm revoke không được quyết định bằng “xóa key ngay khi có key mới” trong mọi tình huống. Signing update continuity và các apps/profiles còn phụ thuộc key cũ có thể cần chuyển đổi theo quy trình nền tảng. Nhưng **nghi lộ khóa đang bị lạm dụng** đòi containment nhanh; phải ưu tiên hạn chế tấn công thay vì trì hoãn thu hồi chỉ để tránh lỗi build.

### 16.2. Owner/custodian/consumer

| Vai trò | Trách nhiệm |
|---|---|
| **Account/legal owner** | Duy trì quyền sở hữu app/store, hợp đồng và quyền quản trị. |
| **Key custodian** | Tạo/giữ private key, kiểm backup, access logs, rotation. |
| **Build/signing consumer** | Dùng key thông qua CI/vault/managed signing theo permit, không cần sở hữu bản gốc. |
| **Release approver** | Kiểm source/artifact/signer/track, không tự động đọc private key. |
| **Security incident owner** | Chỉ đạo revoke/forensics, kiểm bản sao và blast radius. |

### 16.3. Khóa được xuất hay không phải rõ

Với một số private keys **non-exportable** hoặc managed HSM/cloud, không thể lấy file P12/JKS về tùy ý. Với identity exportable, backup phải được mã hóa/bảo vệ theo policy, phân quyền riêng và được test restore trên **môi trường được phép**, tránh lộ bản sao trong logs/cache. Không hứa có thể phục hồi bất kỳ key nào khi máy bị mất.

### 16.4. Kế hoạch mất sole custodian

Khi người giữ key nghỉ hoặc không còn quyền truy cập, doanh nghiệp cần tài khoản quản trị thay thế, asset inventory, emergency approver và recovery process. Không thiết kế theo kiểu “một email cá nhân duy nhất được tạo distribution cert và biết password”, vì rủi ro vận hành cao dù mật khẩu rất mạnh.

### 16.5. Rotation phải gắn phép kiểm phát hành thực

Một secret reference trong vault đổi từ `KEY-OLD` sang `KEY-NEW` không chứng minh app sẽ được store chấp nhận. Kiểm public cert fingerprint đúng registered key, profile compatibility, install/update từ bản cũ, app services (push, OAuth, Keychain) và store processing. Kết quả cần có artifact digest + channel/OS/device scope.

## 17. Tự động hóa ký và phân phối có ranh giới quyền

### 17.1. Phân quyền pipeline theo mục đích

| Job | Input tin cậy | Quyền nên có | Không nên có |
|---|---|---|---|
| PR lint/test | Code pull request, kể cả fork. | Source read, synthetic test configs. | Production upload/app signing keys, Apple distribution P12, ASC/Play publish tokens. |
| Protected Android signing | Approved commit/variant + identity metadata. | Upload key/service signing đúng app. | API publish role quá rộng, secret của apps khác. |
| Protected iOS export | Approved commit/Team/App ID/target, macOS signing tools. | Distribution identity/capabilities phù hợp. | APNs provider key nếu không cần, Team Admin full key quản trị. |
| Publishing | Verified signed artifact + approved track. | Store API app/track scoped auth. | Private signing key khi job không cần ký lại. |
| Audit/monitor | Public fingerprints, expiry dates, logs metadata. | Read-only inventory/public certificates. | Private key dump hay credential values. |

### 17.2. Mối nguy không chỉ ở file secret

Một PR sửa Gradle/Xcode build scripts rồi được build trong job có key sẽ có thể đọc key trước khi file bị xóa. Vì vậy build scripts, CI workflows, external actions và dependencies trong privileged job phải thuộc nguồn **đã được review/trusted**, có protected refs và approval phù hợp. Secret masking che log không ngăn mã độc gửi bytes qua mạng/nhét vào artifact.

### 17.3. OIDC không tự ký app

Cloud workload identity/OIDC có thể cung cấp credential ngắn hạn để đọc secret vault, nhưng **không thay** private signing key hay Google Play/App Store Connect authentication nếu provider không hỗ trợ cùng federation. Dùng role được ràng buộc repository/ref/environment/workflow, mỗi signing job lấy đúng tài sản trong thời gian cần, không cấp một cloud admin token cho mọi PR.

### 17.4. Runner tạm và thu hồi quyền

Khi phải materialize JKS/P12 trên runner, chỉ dùng protected temp directory/Keychain, tránh command line password/logs, xóa files/keys và teardown runner ở mọi kết quả. Một script cleanup không có nghĩa key đã an toàn nếu code không tin cậy từng chạy cùng process; cô lập nguồn code trước khi bàn cleanup. Với Xcode cloud-managed signing, quyền signing service phải được hạn theo team/role và audit tương ứng.

### 17.5. Tự động hóa phát hành không được thay quyết định doanh nghiệp

Một pipeline có thể ký đúng cert và gọi store API thành công, nhưng nếu nó bỏ qua release approval, chọn nhầm app/track hoặc đưa bản chứa lỗi dữ liệu offline lên production, hệ thống vẫn không an toàn. Signing policy là **một gate**, không phải toàn bộ release QA.

## 18. Theo dõi hạn chứng chỉ, profile, tài khoản và thời điểm thay thế

### 18.1. Bốn loại hạn không giống nhau

| Đối tượng | Hạn/điều kiện cần theo dõi | Hậu quả cần dự kiến |
|---|---|---|
| Android signing/upload certificate | Certificate validity/Play enrollment/key upgrade state; chính sách platform/store. | Khả năng ký mới, upload và update continuity tùy channel. |
| Apple signing certificate | `notBefore`/`notAfter`, revoke state, quyền team. | Có thể không tạo distribution build mới được bằng certificate cũ. |
| Apple provisioning profile | `ExpirationDate`, app/cert/capability/device inclusion. | Dev/Ad Hoc/enterprise/Store export theo loại có thể fail. |
| Developer Program membership / App Store/Play account | Renewal, agreements, account good standing, access roles. | Khả năng cung cấp/phát hành build bị hạn chế dù private key còn. |
| ASC API key / Play publisher principal | Active/revoked/role, token TTL, rotation policy. | Upload/management API fail dù code đã ký đúng. |
| APNs key/provider settings | Active/revoked, Team/Key ID/server config; rotation policy. | Push có thể ngừng dù app ký và cài bình thường. |

Một key có thể chưa tới ngày hết hạn nhưng đã **bị thu hồi**, hoặc account mất quyền theo policy. Vì thế chỉ đặt cron đo `expiryDate - today` chưa đủ: cần monitor status/role, liên hệ người nhận cảnh báo và test đúng luồng trước kỳ phát hành.

### 18.2. Cảnh báo hai ngưỡng là quyết định nội bộ

Giả định team đặt cảnh báo ở **60 ngày** và escalated warning ở **30 ngày** cho một certificate, kiểm mỗi ngày. Nếu còn 45 ngày thì thuộc ngưỡng cảnh báo đầu, **chưa** thuộc ngưỡng escalated; nếu còn 25 ngày thì thuộc cả hai. Các ngưỡng này **không** là Apple/Google bắt buộc; cần điều chỉnh theo thời gian phê duyệt, slot Xcode runner, mùa release và compliance.

### 18.3. Dùng timestamp có timezone

~~~text
Inputs:
  expiry = 2027-02-01T00:00:00Z
  observedNow = 2027-01-02T00:00:00Z
  remaining = 30 x 24h = 720h = 30 days

Policy:
  if remaining <= 30 days: warn + assign owner
  if expired or revoked: block new use and investigate
~~~

Đây là **fixture tính giờ**, không phải hạn thật của IOS-DIST-A. Chú ý định nghĩa “ngày còn lại” theo UTC/calendar days và daylight-saving/timezone; không dùng so sánh chuỗi theo format locale. Kiểm clock skew và profile/cert metadata theo tools đang được support.

### 18.4. Lên lịch bằng quy trình thay thế có kiểm

Trước hạn hết, kiểm certificate mới/profile mới đã được **registered, installed/managed, usable, đúng Team/App ID và hỗ trợ signing/export**, không chỉ đã upload file vào vault. Nếu một distribution cert được dùng cho nhiều apps/extensions, lập inventory dependencies để tránh đổi một nơi làm các pipeline khác hỏng.

### 18.5. Không revoke một cách tùy tiện

Cert/keys thuộc hệ thống khác nhau và có dependencies: Apple Distribution certificate có thể liên quan nhiều profiles; Google Play upload identity cần đăng ký reset; private app signing key ngoài Play có update continuity; API keys ảnh hưởng nhiều automation. Rà actual impacts trước planned rotation. Khi compromised key có bằng chứng đang bị lạm dụng, ưu tiên containment với security incident owner.

## 19. Chuyển quyền sở hữu app hoặc đổi nhóm phát triển

### 19.1. Chuyển Google Play developer account

Google Play có quy trình **transfer apps between developer accounts** với điều kiện account, app status, payments/compliance và quyền thích hợp. Chuyển APP-101 từ `PLAY-ORG-A` sang `PLAY-ORG-B` **không** đơn giản là đổi email đăng nhập; cần xác minh cả Play App Signing enrollment/keys, publisher API integrations, app links/fingerprints, financial reports và các dependencies. Xem [Google Play Console Help — Transfer apps to a different developer account](https://support.google.com/googleplay/android-developer/answer/6230247).

Không tự cho rằng upload keystore được chuyển giao đầy đủ cho người nhận hoặc signer đã thay. Hãy lập **handover checklist và kiểm certificate identities sau transfer** trong Play Console, thiết lập lại đúng permissions/publisher integrations theo tài liệu tại thời điểm chuyển.

### 19.2. Chuyển App Store Connect app

Apple hỗ trợ **App Transfer** khi hai phía đáp ứng điều kiện và phải xử lý thêm dịch vụ liên quan. App ID có thể được chuyển, nhưng private signing key, Keychain sharing, APNs, Apple Pay, Sign in with Apple, in-app purchases/server notification credentials, push backend, CloudKit và other capabilities có tác động cụ thể cần chuẩn bị. Không hứa “chuyển app xong các token còn nguyên”. Tài liệu [Overview of app transfer](https://developer.apple.com/help/app-store-connect/transfer-an-app/overview-of-app-transfer) liệt kê tình huống theo capability.

### 19.3. Ma trận kiểm trước/sau transfer

| Đối tượng | Trước transfer | Sau transfer cần xác minh |
|---|---|---|
| Store app record | App thuộc source account, có track/build history. | App ở recipient account đúng quyền, metadata và quyền release. |
| Signing identity | APP-SIGN-A/UPLOAD-A hoặc IOS-DIST-A. | Sign/update continuity và registered certificates đúng channel. |
| User authentication | Tokens/Keychain access groups đang theo team hiện tại. | Login recovery, credential migration/re-auth, owner isolation. |
| APNs/server push | Provider keys và topic/team credentials cũ. | Backend credentials mới/hợp lệ và push delivery. |
| Apple Pay/Sign in with Apple | Merchant ID/user identifiers gắn team cũ. | Merchant/transfer identifiers/server mapping được xử lý. |
| Backend/API/store purchases | Server callbacks/tokens/keys/channels hiện tại. | Webhooks/notifications/receipts/permissions theo recipient. |
| Offline data | DRAFT-101, OP-301 của user A. | App update không mất dữ liệu, B không đọc A, operation không bị gửi trùng. |

### 19.4. Chuyển app không đồng nghĩa đổi doanh nghiệp trong mọi dịch vụ

Play Console/app transfer và Apple App Transfer là các workflow riêng của hai store. Backend domains, OAuth clients, Firebase/cloud project ownership, analytics, payments, APNs và app links có thể do bên thứ ba quản lý; cần chuyển quyền **theo từng nhà cung cấp**. Quyết định chuyển domain và certificate HTTPS lại là nhiệm vụ khác, không là kết quả của code signing.

### 19.5. Tiêu chí Go/No-Go transfer

Không transfer khi chưa có người nhận quyền owner, danh mục assets/quyền, kế hoạch signing và release của Team B, phương án reauthentication/Keychain, backend transition, email/support/contact và kiểm trên thiết bị đã cài. Nếu một dịch vụ không thể tiếp tục sau chuyển hoặc có rủi ro mất dữ liệu, cần giải pháp chấp thuận trước; “store hỗ trợ transfer” không có nghĩa tất cả dependencies được chuyển tự động.

## 20. Rò khóa ký và chứng chỉ: quy trình ứng phó sự cố

### 20.1. Phân loại đúng đối tượng bị lộ

| Tín hiệu | Đánh giá | Không được kết luận ngay |
|---|---|---|
| Public `.cer` được lưu ở wiki. | Có thể là dữ liệu không nhạy cảm cần phân loại/đối chiếu đúng certificate. | “Private key đã bị hack.” |
| `.p12` kèm password xuất hiện trong Git history. | **Nguy cơ private signing identity compromise** rất cao. | Chỉ xóa commit là đủ. |
| JKS upload key xuất hiện trong artifacts, password ở logs. | Coi như upload key có thể bị dùng trái phép. | Play app signing key cũng đã lộ nếu hai keys riêng. |
| ASC `.p8` key lộ. | Có thể tạo JWT API theo quyền key; cần revoke tại Apple. | Đổi iOS Distribution certificate tự ngăn API misuse. |
| APNs key lộ. | Push provider authentication có thể bị lạm dụng. | Upload IPA / code signing đồng thời đã bị compromise. |
| Dev cá nhân nghỉ nhưng vẫn ở Play Console. | Access-control/insider risk. | “Thay private JKS là đủ để xoá quyền account.” |

### 20.2. Hành động theo trình tự

~~~mermaid
flowchart TD
  DETECT[Report leak / misuse / lost key] --> FREEZE[Pause at-risk signing or publishing]
  FREEZE --> SCOPE[Identify exact private key, app/channel, users and copies]
  SCOPE --> CONTAIN[Restrict access, revoke API keys, start supported reset/rotation]
  CONTAIN --> AUDIT[Check signed artifacts, store history and CI logs]
  AUDIT --> RECOVER[Register approved replacement and restore correct signing path]
  RECOVER --> TEST[Verify updates, fingerprints, profiles and app services]
  TEST --> RESUME[Approved staged release / monitor]
  RESUME --> RETRO[Root cause, retention/deletion and access review]
~~~

Không in lại password/key để đưa vào incident ticket; dùng asset ID, public cert fingerprint, affected commits/timestamps và controlled evidence. Nếu vendor/log service đã lưu bản copy, xem retention/deletion procedure, nhưng không tuyên bố mọi bản sao bị xóa khỏi Internet.

### 20.3. Hai bước riêng: thu hồi quyền và khôi phục khả năng phát hành

Một tổ chức có thể cần **revoke compromised identity** để chặn lạm dụng, đồng thời chuẩn bị **replacement signing path** để khách hàng còn nhận cập nhật. Với Play App Signing upload key, có thể yêu cầu reset; với Apple Distribution certificate, cần identity/profile hợp lệ theo team, có thể ảnh hưởng nhiều targets. Với app signing key tự quản lý ngoài store, khả năng rotate/update bị giới hạn; không được hứa khôi phục bằng cách thay key bất kỳ.

### 20.4. Điều tra release lịch sử

Xem Play Console/App Store Connect build history, version codes/build numbers, signer identities/digest (nếu có), account actions và CI job provenance. Nếu phát hiện một bản độc hại đã được phát hành, incident response còn bao gồm rollback/hotfix, store support, thông báo cho user và các nghĩa vụ áp dụng; không giới hạn vào “đổi cert”.

### 20.5. Nghi ngờ không phải kết quả xác minh

Một certificate sắp hết hạn không tự là key compromise. Một API 401 có thể do JWT expiry; APK không install được có thể do downgrade versionCode hoặc ABI thiếu, không chỉ chữ ký sai. Triage dựa evidence và scope; ghi tình huống chưa chứng minh là **INVESTIGATING**, không suy đoán dứt khoát.

## 21. Bảo vệ khóa trong thiết bị, kho bí mật và công cụ phát hành

### 21.1. Key custody quyết định blast radius

Nếu private key nằm trong một laptop cá nhân, mất máy có thể khiến build dừng; nếu copy tới tất cả developers thì nguy cơ rò tăng. Phương án cân bằng là **quyền theo role, secure storage, access audit, backup/recovery được kiểm**, và ephemeral signing consumers hoặc cloud-managed signing khi phù hợp.

### 21.2. Secret manager không thay approval

Vault có thể mã hóa JKS/P12/.p8 khi lưu và cấp quyền đọc/rotate, nhưng một script chạy trong job đã được vault cấp secret **có thể lấy nó**. CI release job phải chạy source đã review, branch/tag được bảo vệ, dependencies được tin, protected environment approval và đúng app/track. Không dựa vào mã hóa lưu trữ hay mask log để cấp prod key cho fork PR.

### 21.3. Không cất key và password cùng kênh không được bảo vệ

Ví dụ tệ: `release-upload.jks` commit trong repo private, `release.properties` commit ở nhánh khác và login session của tài khoản cá nhân có quyền tải cả hai. Khi cả bytes lẫn password bị lấy, keystore protection không còn ý nghĩa mong đợi. Ngay cả khi password chưa lộ, offline attack vẫn là rủi ro; phải coi private keystore là asset nhạy cảm.

### 21.4. Public certificate metadata có integrity requirement

Fingerprint không bí mật nhưng **phải đúng**. Nếu người khác sửa approved fingerprint từ `CERT-UP-A` sang cert của họ trong release config, pipeline có thể chấp nhận signer sai. Bảo vệ cấu hình metadata/manifest bằng code review, git access controls, signing/provenance controls, không cần giấu SHA-256 như mật khẩu.

### 21.5. Backup và non-exportable keys

Một khóa nằm trong HSM/managed service/non-exportable secure module có thể không backup dưới dạng file raw; cần **service-level recovery/availability** và chính sách rotate. Một keystore exportable có thể có encrypted/offline escrow với 2-person controls; test khôi phục trong môi trường ủy quyền. Không tạo thêm key bản sao ở nơi không audit chỉ vì “đề phòng mất”.

### 21.6. Push/provider/server keys không nằm trong mobile binary

APNs private `.p8`, Play/ASC publisher credentials, backend private API keys và server TLS private keys thuộc **server/CI/secret storage**, không nằm trong APK/IPA, `BuildConfig`, `Info.plist` hay log. App có thể chứa public API key có restriction phù hợp nhà cung cấp, nhưng không dùng client binary để giấu một private credential.

## 22. Release identity manifest và chất lượng update sau ký

### 22.1. Manifest chỉ ghi public audit metadata

~~~yaml
releaseId: REL-42
sourceCommitSha: "<reviewed source commit>"
android:
  applicationId: com.example.fieldnotes
  channel: google-play
  artifactType: AAB
  uploadCertificateFingerprint: "<public SHA-256>"
  appSigningCertificateFingerprint: "<public SHA-256 from Play>"
  versionCode: 1042
ios:
  bundleId: com.example.fieldnotes
  developerTeam: APPLE-TEAM-A
  distribution: app-store-connect
  certificateFingerprint: "<public SHA-256>"
  provisioningProfileId: "<approved internal ID>"
  buildNumber: "42"
artifacts:
  androidAabSha256: "<digest of exact final AAB>"
  iosIpaSha256: "<digest of exact final IPA>"
approval:
  sourceRef: "approved protected release"
  environment: "production"
~~~

Không có private key, JKS/P12/P8, password, JWT, raw Keychain dump hoặc full provisioning profiles trong manifest. Manifest bản thân cũng phải có **integrity/provenance** nếu dùng làm gate; YAML thuần có thể bị sửa.

### 22.2. Verify theo từng platform

~~~text
Android:
  Check packageId/version/variant
  Verify AAB signing method appropriate for bundle
  Inspect registered upload cert and Play app signing cert
  Verify install/update path on supported OS/channel

iOS:
  Check Bundle ID, Team ID, target/extension capabilities
  Verify archive/export signing identities and profiles
  Inspect entitlements/signature of exact app/IPA
  Verify App Store Connect build processing and TestFlight behavior
~~~

Không dùng SHA-256 AAB so với SHA-256 APK để kiểm reproducible signing. Không kiểm chỉ bằng `BUILD SUCCESSFUL` hoặc `ARCHIVE SUCCEEDED`. Nếu sử dụng managed signing, record provider signing identity và giấy phép/quyền tương ứng theo khả năng truy xuất.

### 22.3. User data qua update

Một bản ký hợp lệ vẫn có thể gây mất dữ liệu do Room/Core Data migration, thay key encryption, outbox retry hoặc Keychain group. Trước release ký mới, test update trên app có DRAFT-101 và OP-301 pending, process death, offline account A/B switch, push notifications và server idempotency. Ký đúng là điều kiện cần cho phát hành an toàn, **không** đủ để bảo vệ dữ liệu.

### 22.4. Phân biệt trust và reproducibility

Hai artifacts có cùng bytes nhưng được publish bởi tài khoản sai hoặc từ ref không được review vẫn là rủi ro. Ngược lại hai artifacts cùng functionality nhưng signer/cert/profile khác có thể không tương thích installed app. Gắn source/verified builder/approved signer/target channel/digest vào một release identity record.

## 23. Chẩn đoán sự cố theo tầng thay vì thay tất cả các khóa

### 23.1. Android: nhìn đúng loại lỗi

| Triệu chứng | Nơi khoanh vùng | Điều **không** nên làm |
|---|---|---|
| Play Console reject AAB vì upload certificate khác. | Đối chiếu registered upload cert, keystore alias, exact AAB signer, reset history. | Đổi package ID/đổi app signing key vô cớ. |
| Play API trả 401/403, AAB đã ký hợp lệ. | Publisher identity, token, Play Console app/track role. | Rotate upload JKS để chữa thiếu API permission. |
| `INSTALL_FAILED_UPDATE_INCOMPATIBLE` khi cài APK. | Installed package/signing identity/lineage, channel, OS version. | Gỡ app và gọi đó là “update test đã pass”; có thể mất data. |
| Một máy cài được, Android đời cũ không update được. | APK Signature Scheme, key rotation/SDK targeting, minSdk. | Suy từ Android 13+ behavior rằng Android cũ giống nhau. |
| OAuth/Maps API chỉ fail với Play build. | Play app signing cert fingerprint, package name, provider restrictions. | Đăng ký mọi debug fingerprint vào prod. |
| APK signature verify fail sau khi công cụ ZIP chỉnh file. | Artifact bị sửa sau ký, build/postprocessing steps. | Cố vá signer block bằng tay. |
| Play App Signing upload key mất. | Upload key reset process và quyền account. | Cố lấy app signing private key từ Play về laptop. |

### 23.2. iOS: phân lớp Xcode signing errors

| Triệu chứng | Nơi kiểm | Điều **không** nên làm |
|---|---|---|
| `No signing certificate found`. | Keychain có private key + public cert, cert validity, Team/account. | Chỉ import một file `.cer` không có private key rồi tin đã sửa. |
| `Provisioning profile doesn't include signing certificate`. | Profile type/cert fingerprint, auto/manual signing state. | Sửa file profile bằng text editor. |
| Bundle ID/App ID mismatch. | Registered App ID, Bundle ID, Team, extensions. | Đổi bundle ID của production app tùy ý. |
| Profile missing entitlement (App Groups, push…). | Capability registration/profile regeneration/target entitlements. | Tắt entitlement mà không xét mất chức năng. |
| App Store Connect API trả 403. | ASC key type, API role/app access, JWT. | Tạo Apple Distribution certificate mới. |
| APNs push ngừng sau chuyển team. | Backend APNs key/team/topic/environment và device token lifecycle. | Re-export IPA bằng cert cũ mà bỏ server config. |
| App Store build upload thành công nhưng users phải login lại. | Keychain group/Team transfer/auth migration và policy. | Xóa nháp offline vì không đọc được token cũ. |

### 23.3. Quy trình debug có giới hạn dữ liệu

~~~text
1. Identify artifact type, channel and exact error category.
2. Read approved package/bundle ID, Team/account ID, variant.
3. Inspect public certificate fingerprint, profile metadata and status.
4. Determine whether the failure is local signing, store auth, or OS update.
5. Verify OS/SDK, installed app signer and store history as applicable.
6. Make the smallest authorized change.
7. Repeat the relevant test with original data preserved.
8. Record evidence without private key/password/credential values.
~~~

Không log `security dump-keychain`, toàn bộ `env`, P12 bytes, JKS base64 hoặc App Store API JWT để chẩn đoán. Một lỗi chứng chỉ hết hạn cần xử lý đúng validity/profile, không bẻ gãy quyền bảo vệ secret.

### 23.4. Điều kiện xác nhận đã sửa

Android: exact signed AAB accepted vào đúng Play track hoặc APK cài/update đúng trên kênh ngoài Play; fingerprint/packaging identity đúng và offline data còn. iOS: archive/export đúng target/cert/profile/entitlements, TestFlight/App Store Connect processing hợp lệ, app services hoạt động và không mất Keychain/offline data. Chỉ báo `PASS` cho các nhánh **đã chạy**; phần chưa kiểm device/real service ghi `INCONCLUSIVE`.

## 24. Architecture review khi ứng dụng có nhiều nhóm hoặc nhiều kênh

### 24.1. Ba quyết định phải chốt trước bản đầu tiên

1. **Ai là owner pháp lý của tài khoản developer?** Tổ chức nào giữ quyền renew/transfer, ai làm người dự phòng khi Account Holder mất quyền.
2. **Ai giữ app signing identity dài hạn?** Với Play App Signing, Play giữ app signing key theo enrollment; với APK ngoài Play, nhóm nào chịu bảo vệ key và upgrade compatibility; với Apple, local P12 hay managed signing dưới Team ID nào.
3. **Nếu phải chuyển quyền trong năm thứ ba, users còn cập nhật/đăng nhập được không?** Kiểm package/bundle ID continuity, App Store transfer eligibility, Keychain/APNs/Apple Pay/Sign in with Apple, offline data migration và backend ownership.

### 24.2. Ma trận rủi ro sản phẩm APP-101

| Quyết định | Lợi thế | Rủi ro cần chấp nhận có chủ |
|---|---|---|
| Play App Signing + upload key riêng. | Có quy trình reset upload key, Play giữ app signer. | Multi-store signing identity, Play account dependence, upgrade-key semantics. |
| App ký APK ngoài Play bằng key công ty tự giữ. | Kiểm soát kênh và signer. | Mất/private key compromise ảnh hưởng installed updates, escrow/backup burden. |
| iOS Xcode Automatic/cloud-managed signing. | Giảm phân phối raw P12, workflow thuận tiện. | Phụ thuộc team roles/service, cần audit asset changes và restore process. |
| iOS manual signing, P12 trong vault. | Signing identity cố định theo quy trình nội bộ. | Expiry/profile drift, private key distribution/runner access, staff handover. |
| Tách publisher key khỏi signing key. | Least privilege, giảm blast radius. | Cần vận hành hai identity sets, verify artifact passing giữa jobs. |
| Chuyển app sang team mới. | Chuyển ownership chính thức. | Keychain/re-auth/capability/server integration impacts và coordination. |

### 24.3. ADR cho quyết định signing

~~~yaml
decisionId: ADR-SIGN-001
product: APP-101
status: approved-for-training
scope:
  androidChannels: [google-play]
  iosChannels: [app-store-connect, testflight]
choice:
  android: play-app-signing-with-separate-upload-key
  ios: organization-owned-team-with-managed-or-approved-local-signing
reason:
  - signer custody and personnel continuity
  - minimum publisher permissions
  - recovery and rotation paths
constraints:
  - no production private keys in repository or app binary
  - no untrusted PR may access signing credentials
  - must test real app update and offline data retention
revisitIf:
  - second Android store is introduced
  - company app ownership changes
  - certificate or access policy changes
  - critical signing/key compromise occurs
~~~

Quyết định kiến trúc **không** được hiểu là mô tả account hiện có; phải lấy actual Play Console/Apple Developer data khi triển khai. Review ADR khi sản phẩm mở thêm kênh phát hành hoặc chuyển pháp nhân.

### 24.4. “Chuyển team” phải có rehearsal

Chuẩn bị môi trường test với APP-101 synthetic accounts, offline DRAFT-101, APNs sandbox, App ID/entitlements được phép và Android installed app đúng channel. Đánh giá workflows của store mà không chạy chuyển ownership thật trên ứng dụng production chỉ để thí nghiệm. Kế hoạch sản phẩm phải có **user communication và reauthentication** khi OS/Apple Keychain migration không thể giữ token theo team cũ.

### 24.5. Sau transfer, không dừng ở chứng chỉ

Đổi account không giải quyết backend access tokens, ownership DB, privacy policies, App Links/universal links, Apple Pay/Sign in with Apple hay crash analytics vendor rights. Lập checklist asset owners và chuyển riêng từng dịch vụ, xác minh sau transfer, không tuyên bố “toàn bộ app đã chuyển” chỉ từ một email chấp nhận trong store.

## 25. Ma trận 48 ca kiểm thử signing identity, team và update continuity

**T01–T48 là các kịch bản đề xuất**, không phải kết quả đã chạy. Mọi keys/Team IDs/cert fingerprints trong fixture đều giả hoặc test-only. Không kiểm mất khóa bằng cách xóa khóa production hay chạy transfer app thật ngoài quy trình được phép. Mỗi ca cần **setup, trigger, expected, observed, cleanup** và xác minh điều kiện thực sự được kích hoạt.

### 25.1. T01–T14: Android signing/Play identities

| Ca | Fixture/trigger | Expected oracle |
|---|---|---|
| **T01** | Android `UPLOAD-A` ký AAB; Play registered upload cert đúng. | AAB upload identity xác minh, không suy là app-signing APK cert. |
| **T02** | Cùng AAB, publisher API principal không có app/track role. | Upload/publish authorization fail; ký đúng không tạo role. |
| **T03** | Build AAB bằng debug key. | Release gate fail và Play không nhận như upload signer đã đăng ký. |
| **T04** | `upload-release.jks` có alias khác expected. | Không tự chọn key đầu tiên; fail closed. |
| **T05** | JKS bytes đúng nhưng store/key password sai. | Không xuất release, không in secret trong log. |
| **T06** | `keytool -exportcert` trên test JKS. | Output chỉ public cert, không private key. |
| **T07** | Chạy `apksigner verify` trên AAB. | Test/review phát hiện sai loại công cụ; dùng AAB verification phù hợp. |
| **T08** | Chạy `apksigner verify` trên APK signed. | Verify actual APK schemes, fingerprint ghi đúng, không dùng JAR-only verification làm kết luận. |
| **T09** | Play app signing cert khác upload cert. | Đăng ký OAuth/Maps fingerprint theo APK thực cài, không theo upload certificate tùy tiện. |
| **T10** | Installed APK signer A, next APK signer B không có supported lineage. | Update bị từ chối trên test device; không yêu cầu uninstall để giả PASS. |
| **T11** | Key rotation v3.1 test trên Android 13+ và phiên bản cũ hơn. | Behavior đúng theo supported scheme/SDK targeting; không áp kết quả Android mới cho cũ. |
| **T12** | Upload key mất khi Play App Signing đang hoạt động. | Kích hoạt upload-key reset; app signing key vẫn thuộc Play flow. |
| **T13** | App signing key tự quản lý của sideload app mất. | Block/higher-risk recovery, không giả Play upload reset áp dụng. |
| **T14** | Cùng APP-101 phân phối Play và APK store khác với signer khác. | Multi-store update/replace implications được ghi và test theo channel. |

### 25.2. T15–T30: Apple Developer, certificate, profile và entitlements

| Ca | Fixture/trigger | Expected oracle |
|---|---|---|
| **T15** | User developer có Bundle ID và Team ID nhưng không private key/cert phù hợp. | Không thể local sign chỉ bằng metadata. |
| **T16** | Tạo CSR, chuyển file CSR sang máy thứ hai không có private key. | Không tạo được matching signing identity chỉ từ CSR. |
| **T17** | Import public Distribution `.cer` trên Mac không có private key. | `security find-identity` không xác nhận identity ký phù hợp. |
| **T18** | P12 có matching private key + certificate, password sai. | Import fail, không in password/P12 bytes. |
| **T19** | Apple Development certificate dùng để xuất App Store production theo manual configuration. | Signing/export gate reject distribution identity sai. |
| **T20** | App Store Connect profile bị thay bằng Ad Hoc profile. | Không coi profile có Distribution cert là đủ; distribution method kiểm riêng. |
| **T21** | Development profile thiếu device UDID trong manual install flow. | Không cài lên thiết bị chưa nằm trong policy/profile. |
| **T22** | Profile expired nhưng signing certificate còn valid. | Regenerate đúng profile; không tự rotate tất cả certificates. |
| **T23** | Distribution cert revoked, profile cũ còn trên disk. | Signing gate fail; thay identity và profiles đúng theo Apple workflow. |
| **T24** | Widget extension dùng profile của main app sai App ID. | Export/capability tests phát hiện target mismatch. |
| **T25** | Push entitlement thêm trong code nhưng App ID/profile chưa hỗ trợ. | Capability/profile validation fail; không chỉ sửa string trong entitlements. |
| **T26** | Automatic signing được bật nhưng user không có đủ role. | Xcode/account reports auth/signing error; kiểm quyền cụ thể. |
| **T27** | Cloud-managed signing dùng cùng team nhưng CI cố export P12 không tồn tại. | Review flow: cloud-managed key có thể không export; dùng supported signing path. |
| **T28** | ASC `.p8` được đưa vào `codesign`. | Fail loại asset; ASC API key không là Distribution private key. |
| **T29** | APNs `.p8` được dùng để gọi App Store Connect API. | Fail provider key role/purpose; không trộn APNs và ASC. |
| **T30** | IPA ký đúng nhưng App Store Connect principal thiếu quyền app. | Store upload fails auth; không tự tạo Distribution certificate mới. |

### 25.3. T31–T42: team ownership, transfer và user data

| Ca | Fixture/trigger | Expected oracle |
|---|---|---|
| **T31** | Developer nghỉ, vẫn còn quyền Play Console. | Offboarding review/revoke, audit account actions. |
| **T32** | Developer nghỉ, đã export P12 từ trước. | Security owner đánh giá private copy và rotation, không tin xóa user portal là đủ. |
| **T33** | Sole owner Google Play account mất quyền, key vẫn còn. | Business continuity blocker cho publishing; restore governance access. |
| **T34** | Transfer Play app giữa two developer accounts. | Có official transfer evidence, correct app ownership, signing/pub roles được kiểm. |
| **T35** | Transfer Apple app qua Team B, thay `DEVELOPMENT_TEAM` mà không transfer app record. | Không coi là transfer hợp lệ; review Apple official process. |
| **T36** | APP-101 chuyển Apple team, Keychain access group thay. | Auth recovery/re-login policy hoạt động, không truy cập nhầm nhóm. |
| **T37** | APP-101 chuyển Apple team, APNs server vẫn dùng Team A key không hợp lệ. | Push backend chuyển sang approved provider credentials, test delivery. |
| **T38** | APP-101 có Sign in with Apple user mapping khi transfer. | User transfer identifier/server migration theo supported flow, không mất liên kết user. |
| **T39** | Apple Pay merchant ID không được transfer cùng app. | Team B chuẩn bị merchant config/certs theo Apple policy; payment regression. |
| **T40** | DRAFT-101 của user A chưa sync qua app update/transfer. | Draft còn durable và chỉ A đọc sau reauth. |
| **T41** | OP-301 server commit, client timeout, retry sau team/app update. | Stable operation ID và server count **1**. |
| **T42** | User B đăng nhập sau A logout, late A callback trả về. | Không ghi A token/data vào B storage/outbox. |

### 25.4. T43–T48: monitoring, incident, provenance và go/no-go

| Ca | Fixture/trigger | Expected oracle |
|---|---|---|
| **T43** | Certificate còn 45 ngày, warning 60 ngày, escalation 30 ngày. | Chỉ warning mức đầu; không báo đã expired. |
| **T44** | Profile còn 12 ngày, alert threshold 30 ngày. | Escalated notice cho owner, renew/test plan. |
| **T45** | Private JKS và password bị lộ, public cert khác không lộ. | Incident reset/revoke đúng upload key, kiểm publisher API riêng. |
| **T46** | ASC private `.p8` lộ qua crash vendor/log. | Revoke API key, audit API requests, kiểm vendor copies; không chỉ delete console log. |
| **T47** | Final IPA/AAB hash khác approved release manifest. | Block publish, không tự sửa manifest để match artifact. |
| **T48** | Unit fake tests PASS, nhưng chưa chạy update từ bản cũ trên Android/iOS thật. | Report **INCONCLUSIVE** về update continuity, không PASS toàn release. |

### 25.5. Chuẩn evidence

Test report phải ghi **artifact type, package/bundle ID, channel, OS/device, installed old version, signer fingerprint loại nào, Team ID, profile/capability state, user data fixture, expected/observed và cleanup**. Những asset nhạy cảm chỉ hiển thị **public metadata/hashed identity**, không tải keystore/P12/JWT/secret store dumps lên test dashboard.

**Các tầng cần test độc lập:** unit/policy role → integration signing tool → app/device update + data migration → store accepted build/track → backend push/OAuth/re-auth → incident and recovery. Không báo store integration đã PASS chỉ vì `codesign --verify` hay `jarsigner -verify` trả 0.

## 26. Bài thực hành: hội đồng kiểm soát khóa ký của APP-101

### 26.1. Dữ kiện chung

Học viên đóng vai người chuẩn bị release `REL-42` của APP-101:

- Android `PKG-101` = `com.example.fieldnotes` dùng **Play App Signing**. `UPLOAD-A` là key ký AAB để upload; `APP-SIGN-A` là key mà Google Play quản lý để ký APK tới thiết bị. Public cert fingerprints tương ứng `CERT-UP-A` và `CERT-APP-A` **khác nhau**.
- iOS `BID-101` = `com.example.fieldnotes` thuộc `APPLE-TEAM-A` (Team ID giả `TEAMA12345`). `IOS-DIST-A` là Distribution signing identity có private key khi ký local, `PROFILE-APP-A` dùng App Store Connect distribution. Key `ASC-KEY-A` dùng quản trị/upload qua API, `APNS-KEY-A` dùng backend push.
- Developer D1 nghỉ việc ở tình huống có đề cập, có thể từng giữ local JKS/P12. Team A và Team B là **tổ chức phát hành**, trong khi user A và user B là **tài khoản đăng nhập ứng dụng**, không có quan hệ đồng nhất.
- User A có `DRAFT-101` chưa sync và `OP-301` có operation ID bền; user B không được đọc nháp A.
- Các key/cert IDs chỉ là tên; không có giá trị private key thật, fingerprint SHA-256 thật hay entitlement Apple account thật.
- Khi cần tính thời gian, dùng thời điểm/ngày trong **chính ca**, không dùng đồng hồ hôm nay hay ngày hết hạn thực.
- **Các ca C1–C20 độc lập tuyệt đối**: khởi tạo lại trạng thái APP-101, quyền, phiên user, profile, key/status và mọi số liệu trước mỗi ca; không lấy kết quả ca trước cộng tiếp.

### 26.2. Đề bài C1–C20

| Ca | Dữ kiện riêng | Yêu cầu |
|---|---|---|
| **C1 — Hai khóa Play** | AAB của REL-42 được ký bằng `UPLOAD-A`, APK người dùng cài từ Play được ký bằng `APP-SIGN-A`. | Giải thích quyền mỗi key và vì sao hai fingerprints khác. |
| **C2 — SHA-256 SDK** | Maps/OAuth trên bản Play production yêu cầu fingerprint của APK thực cài; developer cung cấp `CERT-UP-A`. | Nên đăng ký fingerprint nào? |
| **C3 — Mất upload key** | Laptop giữ `UPLOAD-A` bị mất; Play App Signing đang bật. | Recovery path và điều gì **không** đổi? |
| **C4 — Mất key ngoài Play** | Một APK kênh MDM tự quản lý ký bằng key S; bản duy nhất của S bị hỏng. | Có thể tạo key mới rồi update tự động mọi thiết bị không? |
| **C5 — Lỗi update** | Installed APK ký bằng signer A; bản mới ký signer B, không có supported lineage và package ID giữ nguyên. | Expect install/update outcome gì? |
| **C6 — Rotation API levels** | Quy trình v3.1 được đề xuất cho Android 13+ nhưng app còn Android 12. | Vì sao test riêng hai dải OS? |
| **C7 — Xuất certificate** | D1 gửi file `upload_certificate.pem` được tạo bằng `keytool -exportcert`. | File này có đủ để ký AAB mới không? |
| **C8 — Publisher 403** | AAB signer đã được xác minh, Play Publisher API trả 403 do thiếu quyền. | Đổi JKS hay sửa access policy? |
| **C9 — CSR và private key** | D1 tạo CSR/Apple Distribution cert rồi gửi `.cer` đến Mac CI mới, Mac mới không có matching private key. | Vì sao `codesign` không dùng được cert đó? |
| **C10 — Ad Hoc profile** | Đội chuẩn bị upload TestFlight bằng Ad Hoc profile có đúng Bundle ID. | Profile có đủ chỉ vì Bundle ID đúng không? |
| **C11 — Profile expiry** | `PROFILE-APP-A` hết hạn; Distribution cert vẫn valid và matching App ID/Team. | Cần thay private key hay chỉ regenerate profile? |
| **C12 — Missing entitlement** | Extension đòi App Group, profile hiện tại chưa có capability đó. | Hành động sửa đúng? |
| **C13 — Team roles** | Developer được giao chỉ submit build nhưng đề nghị quyền Account Holder để “dễ ký”. | Quyền nào nên cân nhắc và vì sao? |
| **C14 — Cloud signing** | Team dùng Xcode cloud-managed signing; CI script lại cố tìm P12 locally. | Có nhất thiết P12 phải tồn tại trên runner không? |
| **C15 — Apple app transfer** | APP-101 chuyển từ Team A sang Team B; token user A nằm trong Keychain group gắn prefix cũ. | Có thể đảm bảo mọi user vẫn auto-login sau update không? |
| **C16 — Push sau chuyển team** | APP-101 chuyển Apple team nhưng backend vẫn dùng APNs provider credentials Team A đã không còn hợp lệ. | Cần chuyển những gì và kiểm như thế nào? |
| **C17 — ASC key lộ** | `ASC-KEY-A.p8` bị in vào log, nhưng Apple Distribution P12 không bị lộ. | Thu hồi asset nào? Vì sao không đồng nghĩa P12 compromise? |
| **C18 — Nhân viên nghỉ** | D1 bị xóa khỏi Play Console nhưng đã từng export JKS/P12; vault vẫn còn key cũ. | Có thể coi offboarding hoàn tất không? |
| **C19 — Theo dõi hạn** | Bốn profile độc lập còn 12, 29, 61 và 120 ngày; policy cảnh báo khi còn tối đa 30 ngày. | Bao nhiêu profile cảnh báo, tỷ lệ phần trăm? |
| **C20 — Mất thời gian phát hành** | Quy trình recovery bắt đầu **09:00**, store xác nhận identity mới lúc **11:30**, release tiếp tục **12:15** cùng ngày, múi giờ cố định. | Tổng gián đoạn bao nhiêu phút/giờ-phút; chia đoạn như thế nào? |

### 26.3. Yêu cầu bài nộp

1. **Asset matrix** cho `UPLOAD-A`, `APP-SIGN-A`, `IOS-DIST-A`, `PROFILE-APP-A`, `ASC-KEY-A`, `APNS-KEY-A`: type, public/private, owner, nơi dùng, có thể export không, expiry/recovery/revoke.
2. **Sơ đồ hai chuỗi phát hành**: Android release AAB→Google Play→APK cài đặt và iOS Team/CSR/cert/profile→archive/IPA→App Store Connect/TestFlight; publisher auth riêng.
3. **Bảng quyền của team**: Account Holder/Admin/Developer/Publisher, signing custodian, backup owner và offboarding.
4. **Hành động cho C1–C18**: chọn đúng loại asset/role/certificate/profile/signer/channel; nêu expected test evidence và các thao tác không nên làm.
5. **Tính C19 và C20** có đơn vị, diễn giải rõ boundary giờ và các nhóm độc lập.
6. **Kế hoạch update APP-101**: test từ bản app cũ đã cài, giữ DRAFT-101, không gửi OP-301 sai owner hoặc trùng, kiểm các bên dịch vụ (APNs, Maps/OAuth, Apple Keychain) liên quan.
7. Chọn ít nhất 10 ca trong T01–T48 cho regression plan, chỉ rõ ca nào cần sandbox/Play Internal Track/TestFlight/devices và ca nào chỉ dùng metadata/fake.
8. Tạo một **release manifest không chứa private key**, có artifact digest, public certificate fingerprint, Team/Bundle ID, track, source SHA và verdict `GO/NO-GO`.

### 26.4. Tiêu chí chấm gợi ý

| Nhóm | Trọng số |
|---|---:|
| Android signer/Play update path | 25% |
| Apple team/certificate/profile/entitlements | 25% |
| Quyền nhóm, transfer, offboarding và recovery | 25% |
| Data safety/incident/governance | 15% |
| Test evidence và phép tính | 10% |

Một đáp án làm rò private key, lấy P12/JKS từ PR build không được phép, dùng ASC `.p8` thay Distribution cert, hoặc xóa DRAFT-101 mà không được user đồng ý **không đạt yêu cầu bảo mật/chính xác** dù các phép tính đúng.

## 27. Đáp án và phân tích C1–C20

### 27.1. Bảng đối chiếu nhanh

| Ca | Kết luận | Bằng chứng/điểm cần bảo vệ |
|---|---|---|
| **C1** | UPLOAD-A ký AAB upload; APP-SIGN-A ký Play-delivered APKs. | Hai public cert fingerprints có thể khác, không giả một signer. |
| **C2** | Dùng `CERT-APP-A` khi provider cần signer của Play-installed APK. | Package+cert restriction kiểm trên build Play thực. |
| **C3** | Xin **Play upload-key reset**, tạo/đăng ký upload cert mới. | App signing key của Play **không** tự đổi vì reset upload key. |
| **C4** | Không bảo đảm update nếu mất private app signing key. | Kiểm backup/escrow và supported rotation/lineage/OS. |
| **C5** | Update không được chấp nhận khi signer không tương thích. | Không uninstall app để làm giả test continuity. |
| **C6** | v3.1/OS behavior có phân nhánh Android 13+ và cũ. | Test từng dải OS, package signer lineage. |
| **C7** | Public certificate PEM không ký được AAB. | Cần private upload key/service identity được cấp phép. |
| **C8** | Review Play publisher roles/app/track permissions. | Ký đúng không tự tạo quyền API. |
| **C9** | Mac mới thiếu private key matching cert. | P12 hợp lệ/managed signing, không dùng riêng `.cer`. |
| **C10** | Không; distribution method/profile type phải phù hợp App Store Connect. | Regenerate đúng profile, không đổi Bundle ID bừa. |
| **C11** | Regenerate profile nếu cert vẫn hợp lệ và policy cho phép. | Không bắt buộc rotate private key trong tình huống này. |
| **C12** | Enable App Group/capability đúng Team/App IDs, regenerate profile và test. | Không tự sửa signed profile XML hoặc tắt entitlement. |
| **C13** | Không cấp Account Holder nếu chỉ cần upload. | Least privilege theo Apple Developer/ASC role thực. |
| **C14** | Không nhất thiết có local P12 với managed signing được hỗ trợ. | Verify provider flow, role, signing report và Team identity. |
| **C15** | Không thể cam kết auto-login 100%; Keychain group thay có thể yêu cầu reauth. | Không xóa DRAFT-101, preserve owner A. |
| **C16** | Chuẩn bị provider auth APNs của Team nhận và backend push config. | Device push delivery test, topic/environment đúng. |
| **C17** | Revoke/rotate `ASC-KEY-A`, audit API access/log copies. | Không tự coi IOS-DIST-A lộ nếu không có bằng chứng. |
| **C18** | Chưa; kiểm bản sao exportable JKS/P12, vault/CI/other roles và rotation. | Offboarding inventory/audit and signer continuity. |
| **C19** | 12 và 29 ngày dưới ngưỡng, **2/4=50%**. | 61/120 ngày không cảnh báo theo ngưỡng 30. |
| **C20** | **195 phút = 3 giờ 15 phút**, gồm 150 phút đợi store và 45 phút tiếp tục. | Múi giờ/ngày giống nhau, không cộng ở ca khác. |

### 27.2. C1–C3: xác minh đúng signer và recovery Play

**C1:** Với Google Play App Signing, nhóm dùng upload private key ký AAB; Play kiểm registered upload certificate, sau đó ký APK cho thiết bị bằng app signing key. `CERT-UP-A` khác `CERT-APP-A` là hợp lệ trong mô hình hai khóa. **C2:** nếu Google Maps/OAuth provider xác minh **APK thực cài từ Play**, cần cung cấp `CERT-APP-A` theo chính xác API provider requirement; debug/internal APK có thể có cert khác. **C3:** sau mất upload key, team có quyền tạo upload key mới/yêu cầu reset trong Play Console; việc đó không đổi app signing key mà Google giữ trong mô hình này. Không tạo package ID khác hoặc yêu cầu Play gửi private app signing key để “khôi phục”.

### 27.3. C4–C6: update continuity không là tên file

**C4:** Nếu private app signer S cho APK ngoài Play mất và không có backup, tạo S2 không tự khiến Android chấp nhận update. Kiểm key escrow, target devices và supported rotation/lineage; sản phẩm có thể phải xây recovery/migration channel khác được phép và có user consent. **C5:** installed signer A, new signer B không có lineage hợp lệ → test expect update rejection, không được gỡ app và báo update pass vì cài sạch đã thành công. **C6:** Android 13+ hỗ trợ APK Signature Scheme v3.1 với SDK-targeted behavior; dải Android cũ có thể tiếp tục cần signer khác nên phải kiểm **cả hai**, không ngoại suy từ emulator đời mới.

### 27.4. C7/C8: certificate công khai và publisher permission

**C7:** `keytool -exportcert` xuất **public certificate**, không có private key; dùng để đăng ký/verify identity, không tạo signature mới. Cần signing service/keystore chứa matching private key được cấp phép. **C8:** Play Publisher API 403 dù AAB signer đúng là vấn đề API authorization/app/track/role; sửa theo đúng principal permissions, không đổi JKS để “mở quyền”.

### 27.5. C9/C10: CSR/cert và distribution profile

**C9:** CSR nộp lên Apple dùng public key request; certificate Apple trả về chỉ có public key, không tái tạo private key. CI Mac khác thiếu private key cần identity được chuyển qua P12 theo approved export procedure hoặc dùng managed signing, không tạo private key giả rồi gắn `.cer` cũ. **C10:** Ad Hoc profile được cấp cho registered devices, khác App Store Connect distribution profile; Bundle ID đúng là **chưa đủ**. Sửa loại profile/distribution method và kiểm Apple account/team/entitlements.

### 27.6. C11/C12: hạn và entitlements

**C11:** Profile expired nhưng Distribution certificate vẫn valid → regenerate profile tương thích App ID, cert, team và capabilities. Không bắt buộc tạo key mới vì **profile hết hạn**. **C12:** app extension muốn App Group thì cần đăng ký capability đúng trên App ID/target, provisioning profile updated, entitlement đúng và test runtime sharing. Không edit signed profile file hoặc tắt chức năng.

### 27.7. C13/C14: quyền tối thiểu và cloud signing

**C13:** Developer chỉ submit build có thể cần App Store Connect role/app access và signing resource permissions tương ứng, **không** cần Account Holder. Xác minh quyền với tài khoản tổ chức/loại signing process thay vì tự cấp Admin. **C14:** nếu Xcode thực sự dùng cloud-managed signing được hỗ trợ, private distribution key có thể do Apple quản lý từ xa; không có local P12 là **không tự động lỗi**. Điều cần kiểm là authorization, Team/Bundle ID, signature, profile/export và khả năng khôi phục.

### 27.8. C15/C16: chuyển Team A sang Team B

**C15:** Apple transfer có thể làm Keychain group theo prefix cũ không còn được app updated của team nhận truy cập; người dùng có thể phải đăng nhập lại. Chuẩn bị migration/auth UX, bảo vệ DRAFT-101 và OP-301 thuộc user A; không dùng token B. Không khẳng định **mọi** Keychain item đều sẽ mất nếu chưa xét exact access groups. **C16:** APNs provider credential của team cũ có thể không hợp lệ cho app mới. Team B chuẩn bị APNs key/cert và backend auth/topic/environment phù hợp, test gửi push thật ở môi trường được phép. Không đưa APNs private key vào IPA.

### 27.9. C17/C18: two different insider threats

**C17:** `ASC-KEY-A.p8` bị lộ, cần revoke tại App Store Connect, tạo new key nếu cần, audit API actions, vendor logs, accounts và scopes. `IOS-DIST-A` ký code là tài sản **khác**; chỉ rotate nếu có evidence/policy yêu cầu. **C18:** xóa D1 khỏi Play Console là kiểm soát access trong portal, nhưng D1 có thể giữ copy JKS/P12, cloud access, signing automation credential, APNs/ASC keys. Inventory/risk review, revoke/rotate những identity thực có nguy cơ, xác minh app update continuity trước resume.

### 27.10. C19: tính tỷ lệ profile cần cảnh báo

Theo policy: “còn **tối đa 30 ngày**” nghĩa remaining \(\le30\) ngày.

~~~text
Profile P1: 12 days -> alert
Profile P2: 29 days -> alert
Profile P3: 61 days -> no alert
Profile P4: 120 days -> no alert

Alerted = 2 profiles out of 4
~~~

\[
\mathrm{AlertRate}=\frac{2}{4}\times100\%=\boxed{50\%}.
\]

Không kết luận 50% **đã hết hạn**; các profile còn 12/29 ngày đều chưa hết hạn theo giả định. Mốc 30 ngày là **policy nội bộ fixture**, không là tiêu chuẩn Apple.

### 27.11. C20: tính khoảng gián đoạn phát hành

Giả định cả ba mốc cùng ngày, cùng múi giờ, không qua giờ mùa hè:

~~~text
09:00  Start incident/recovery
11:30  Store confirms new identity -> 2h30 = 150 minutes
12:15  Release resumes -> 45 minutes after confirmation
~~~

\[
T_{\mathrm{total}}=150+45=\boxed{195\ \mathrm{minutes}}.
\]

\[
195\ \mathrm{minutes}
=3\times60+15
=\boxed{3\ \mathrm{hours}\ 15\ \mathrm{minutes}}.
\]

Hai đoạn là thời gian **chờ đăng ký/khôi phục** và **xác minh/khởi động lại** theo fixture; không thể suy đây là SLA của Google Play hoặc Apple, không đo một lần mà coi mọi lần reset key sẽ mất đúng 195 phút. Không cộng thời gian C20 với C19 vì hai ca hoàn toàn độc lập.

## 28. Test harness: kiểm policy danh tính mà không tạo khóa production

### 28.1. Logic “được ký bằng identity nào?” là một contract

Trong APP-101, định nghĩa channel, type signing asset và expected signer. Một fake policy có thể unit test sự khác nhau giữa Android upload/app signing, Apple Distribution và App Store Connect API credentials trước khi dùng key thật.

~~~kotlin
enum class ArtifactChannel {
    GOOGLE_PLAY_AAB,
    DIRECT_ANDROID_APK,
    IOS_APP_STORE,
    IOS_AD_HOC
}

enum class CredentialPurpose {
    ANDROID_UPLOAD_SIGNING,
    ANDROID_APP_SIGNING,
    APPLE_DISTRIBUTION_SIGNING,
    STORE_API_PUBLISH,
    APNS_PROVIDER_AUTH
}

fun expectedSigningPurpose(channel: ArtifactChannel): CredentialPurpose =
    when (channel) {
        ArtifactChannel.GOOGLE_PLAY_AAB ->
            CredentialPurpose.ANDROID_UPLOAD_SIGNING
        ArtifactChannel.DIRECT_ANDROID_APK ->
            CredentialPurpose.ANDROID_APP_SIGNING
        ArtifactChannel.IOS_APP_STORE,
        ArtifactChannel.IOS_AD_HOC ->
            CredentialPurpose.APPLE_DISTRIBUTION_SIGNING
    }

fun maySign(
    purpose: CredentialPurpose,
    channel: ArtifactChannel,
    trustedRelease: Boolean
): Boolean = trustedRelease && purpose == expectedSigningPurpose(channel)
~~~

Hàm là **policy simulation**, không tự ký bất cứ binary nào và chưa xét app owner/role/expiry. Một runner có private key vẫn có thể bị mã độc đọc; cần trusted CI ref, provider permissions và protected signing service. Với iOS, managed signing là một lựa chọn workflow có quyền, không buộc mọi job đọc P12.

### 28.2. Kotlin unit test để ngăn nhầm API key thành signing key

~~~kotlin
import kotlin.test.Test
import kotlin.test.assertFalse
import kotlin.test.assertTrue

class SigningPurposeTest {
    @Test
    fun playUploadRequiresUploadPurpose() {
        assertTrue(
            maySign(
                CredentialPurpose.ANDROID_UPLOAD_SIGNING,
                ArtifactChannel.GOOGLE_PLAY_AAB,
                trustedRelease = true
            )
        )
        assertFalse(
            maySign(
                CredentialPurpose.STORE_API_PUBLISH,
                ArtifactChannel.GOOGLE_PLAY_AAB,
                trustedRelease = true
            )
        )
    }

    @Test
    fun appStoreApiCredentialCannotSignIpa() {
        assertFalse(
            maySign(
                CredentialPurpose.STORE_API_PUBLISH,
                ArtifactChannel.IOS_APP_STORE,
                trustedRelease = true
            )
        )
    }

    @Test
    fun untrustedPullRequestNeverReceivesSigner() {
        assertFalse(
            maySign(
                CredentialPurpose.APPLE_DISTRIBUTION_SIGNING,
                ArtifactChannel.IOS_APP_STORE,
                trustedRelease = false
            )
        )
    }
}
~~~

Đây là test **predicate**, không thay signing artifact signature/Play upload/Apple profile integrity. Trong sản phẩm thật, `trustedRelease` phải được xác minh từ CI/provider trust boundaries, không được lấy từ một boolean do PR tự truyền.

### 28.3. Swift: kiểm profile metadata ở tầng thuần

~~~swift
import Foundation

enum IOSDistributionMethod {
    case appStoreConnect, adHoc, development
}

struct ProfileMetadata {
    let teamId: String
    let bundleId: String
    let method: IOSDistributionMethod
    let expiresAt: Date
}

func mayExportToAppStore(
    profile: ProfileMetadata,
    approvedTeam: String,
    approvedBundle: String,
    now: Date
) -> Bool {
    profile.teamId == approvedTeam &&
        profile.bundleId == approvedBundle &&
        profile.method == .appStoreConnect &&
        now < profile.expiresAt
}
~~~

Pure Swift test (trong test target có XCTest):

~~~swift
import XCTest

final class ProfilePolicyTests: XCTestCase {
    func testAdHocProfileCannotSubstituteAppStoreProfile() {
        let now = Date(timeIntervalSince1970: 1_800_000_000)
        let profile = ProfileMetadata(
            teamId: "TEAMA12345",
            bundleId: "com.example.fieldnotes",
            method: .adHoc,
            expiresAt: now.addingTimeInterval(86_400)
        )
        XCTAssertFalse(mayExportToAppStore(
            profile: profile,
            approvedTeam: "TEAMA12345",
            approvedBundle: "com.example.fieldnotes",
            now: now
        ))
    }
}
~~~

Test dùng struct **do người viết test cung cấp**, không xác minh profile đã được Apple ký hay chứng chỉ chứa trong profile đúng. Integration test phải dùng Apple provisioning/signing toolchain, kiểm certificate/private key availability/entitlements và actual archive/export behavior.

### 28.4. Sentinel để kiểm log và artifact không chứa private material

~~~text
Sandbox only:
  test secret text: "FAKE_SIGNING_KEY_SENTINEL_001"
  test certificate label: "CERT_PUBLIC_TEST_A"
  test profile label: "PROFILE_TEST_A"

PR validation:
  no signing secret is mounted or accessible

Trusted test signing:
  only fake/test signing material is available
  logs/artifacts/cache do not contain sentinel
  manifest may include public label/fingerprint

Cleanup:
  delete temporary keychain/keystore and runner
  report no actual production credentials used
~~~

Không tạo test bằng cách đưa private key production vào PR untrusted rồi xem attacker có lấy được không. Dùng chỉ test secrets/certificates được phép, kiểm paths/base64/URL-encoded variants và review toàn bộ logging/provenance. Sentinel absence không chứng minh mọi rò rỉ bằng memory/network đã được chặn.

### 28.5. Update test cần installed predecessor

~~~text
Android update continuity:
  Install APPROVED OLD APK using channel-specific signature.
  Create DRAFT-101 and queue OP-301 for account A.
  Install/update candidate package without uninstall.
  Verify OS accepted update and signer/lineage correctly.
  Verify DRAFT-101 remains and OP-301 server count == 1.
  Switch to account B; verify B cannot see A local data.

iOS update/transfer readiness:
  Install TestFlight/internal build through approved channel.
  Store synthetic private draft and Keychain-scoped test item.
  Update using correct team/profile/channel flow.
  Verify session outcome (may require reauth on transfer).
  Verify durable draft and owner isolation after reauth.
  Exercise push and relevant capabilities.
~~~

Không coi clean install của candidate là update test. Với Apple app transfer thực, không tự tạo một test Team B bất hợp lệ để giả mô phỏng; những giới hạn của Apple backend phải được kiểm theo môi trường được phép, không khẳng định sandbox chuyển giao đại diện toàn production.

### 28.6. Test chứng chỉ hết hạn và thu hồi theo hai tầng

- **Unit fake:** nhập metadata `ExpirationDate`, expected team, profile method, cert status và verify policy quyết định block/alert.
- **Integration signing:** sử dụng test identity/profile có hạn đúng hoặc injected invalid metadata ở layer verifier, kiểm error class.
- **Store/device:** verify status khi upload/test trên kênh chính thức được phép; không revoke distribution key thật chỉ để chạy negative test.

Nếu chỉ đổi biến `expired=true` ở unit fake, kết quả không chứng minh Apple portal thực sự từ chối certificate và không chứng minh ứng dụng Enterprise đã cài bị ảnh hưởng ra sao. Ghi rõ **scope of evidence**.

### 28.7. Mẫu báo cáo evidence

~~~text
Case: T10
Platform: Android
Channel: direct APK update sandbox
Installed package: com.example.fieldnotes
Old signer public fingerprint: SIGNER-A-TEST
New signer public fingerprint: SIGNER-B-TEST
Rotation lineage: absent
Expected: OS rejects incompatible update
Observed: <fill after actual device test>
Local data after test: <verify, do not delete real data>
Private keys in report: NONE
Verdict: NOT_TESTED until run
~~~

Không điền `PASS` vào `Observed` chỉ từ mô tả đề bài. Một log đăng ký public certificate có thể được sử dụng làm bằng chứng theo quyền và privacy policy, nhưng không bao giờ đính kèm keystore/P12/private API key để “chứng minh” signer.

## 29. Những sai lầm thường gặp khi quản lý signer và danh tính phát triển

| Anti-pattern | Hậu quả | Cách làm đúng |
|---|---|---|
| Tài khoản Play/Apple Developer của công ty do một nhân viên đứng tên riêng, không backup owner. | Mất quyền tổ chức khi người đó rời đi. | Xác định legal owner, roles và business continuity. |
| Chia sẻ mật khẩu Apple Account để cả team ký. | Mất traceability, rủi ro tài khoản/2FA. | Team invites/roles, managed signing/service identity. |
| Developer có quyền Account Holder chỉ để upload TestFlight. | Blast radius lớn không cần thiết. | Least privilege theo Apple role/app access. |
| Gọi Team ID là “mật khẩu signing”. | Nhầm public identifier và secret. | Phân biệt Team/App ID, private key, cert, profile. |
| Coi certificate `.cer` đã có private key. | Mất signing identity khi đổi Mac. | Xác minh Keychain matching private key hoặc managed signing. |
| Lưu CSR rồi xóa private key, tin CSR đủ để ký. | Không có matching private key để sign. | Custody/recovery chính xác từ lúc sinh key. |
| Gửi P12 và password trong cùng ticket/chat. | Dễ compromise distribution signing key. | Secure transfer/managed signing với access logs. |
| Commit release JKS vào repo private. | History/forks/clones giữ private key. | Secret vault/approved signing service, incident rotation nếu đã lộ. |
| Base64 hóa P12 rồi coi đã mã hóa. | Reversible encoding, người đọc có key bytes. | Treat base64 as secret. |
| Không phân biệt upload key với app signing key trên Play. | Phân tích reset, fingerprint và multi-store sai. | Ghi hai identities riêng. |
| Dùng upload cert SHA-256 làm cert của APK cài từ Play. | OAuth/Maps/certificate restrictions sai. | Lấy Play app signing cert cho installed Play APK. |
| Mất upload JKS thì đổi package ID. | Không update app cũ, mất store/data continuity. | Play upload-key reset đúng quy trình. |
| Mất app signing key sideload thì nghĩ Play reset áp dụng. | Không thể update kênh ngoài Play như dự kiến. | Escrow/lineage/channel-specific recovery plan. |
| Tạo key B rồi gắn public cert A để giả signer A. | OS từ chối do lineage không hợp lệ. | Supported signing rotation proof/capabilities. |
| Chỉ test rotation trên Android 13+, bỏ Android cũ. | Legacy installed devices không update được. | Test v3/v3.1/OS matrix và actual channel. |
| Dùng `jarsigner` cho APK rồi gọi đã verify mọi signing schemes. | Bỏ qua APK v2/v3 integrity. | `apksigner verify` với APK. |
| Dùng `apksigner verify` kiểm AAB như APK. | Chọn sai công cụ/định dạng. | AAB JAR-style verification/Play upload verification. |
| Sau ký, ZIP lại APK để thêm file metadata. | Có thể phá chữ ký. | Finalize contents before signing, reverify exact artifact. |
| Nghĩ signer đúng thì quyền Play API tự hợp lệ. | Publish 403 dù bundle ký đúng. | Separate store publisher principal/track permissions. |
| Nghĩ publisher token đúng thì APK signing cert tự đúng. | Store reject signature/identity. | Verify signer independently. |
| Chia sẻ upload/private app-signing key qua mọi CI jobs. | Lộ secret cho untrusted code. | Protected signing job/least privilege. |
| Không xác minh keystore alias, chọn entry đầu tiên. | Ký sai cert, release fail. | Verify expected alias/fingerprint. |
| Không test installed old APK update, chỉ clean install. | Không chứng minh update continuity. | Install old, update without uninstall, verify data. |
| Đặt cùng upload key cho mọi apps không inventory. | Compromise lan rộng, khó rotation. | Scope per app/purpose theo policy được hỗ trợ. |
| Dùng Apple Development certificate xuất App Store build. | Sai distribution identity/profile. | Apple Distribution hoặc supported managed signing. |
| Dùng profile Ad Hoc cho App Store/TestFlight. | Distribution method không khớp. | App Store Connect profile/automatic signing đúng. |
| Đổi Bundle ID để né lỗi profile. | App được coi là app khác. | Sửa registered App ID/profile/capability. |
| App extension dùng main-app profile bất kể Bundle ID. | Signing/entitlement mismatch. | Kiểm từng target/profile/Team ID. |
| Edit `.mobileprovision` bằng text để thêm UDID. | Phá profile signature. | Regenerate official profile. |
| Profile hết hạn ⇒ rotate toàn bộ P12 và API keys. | Gián đoạn không cần, thêm rủi ro. | Phân loại expiry asset, regenerate đúng profile. |
| Certificate revocation chỉ sửa Xcode settings mà không regenerate profiles. | Assets cũ invalid, export fail. | Dependency-aware reissue/reprovision. |
| Nghĩ Xcode Automatic Signing luôn cần P12 trên runner. | Thiết kế CI thừa secret/không dùng cloud path. | Review cloud-managed signing/permissions và actual workflow. |
| Nghĩ manual signing luôn bảo mật hơn automatic signing. | Bỏ qua risk export key nhiều nơi. | So key custody, approval, recovery, audit. |
| Coi Team ID luôn bằng app identifier prefix sau app transfer. | Keychain/entitlement logic sai. | Kiểm actual prefix/access groups theo app lineage. |
| Chuyển Apple app xong hứa mọi user không cần đăng nhập lại. | Token Keychain cũ có thể inaccessible. | Reauth UX + local durable data recovery. |
| Bỏ APNs provider setup sau transfer Team B. | Push bị lỗi. | Team-appropriate APNs key/server/topic regression. |
| Không xử lý Sign in with Apple transfer IDs. | Mất mapping user giữa team. | Follow Apple supported migration. |
| Không xử lý Apple Pay merchant/cert sau app transfer. | Payment capability bị gián đoạn. | Team B merchant setup và regression. |
| Chuyển Google Play app chỉ bằng đổi email. | Thiếu official transfer, account compliance/permissions. | Google Play app transfer workflow. |
| Nhân viên nghỉ thì chỉ xóa Git access. | Store/vault/Keychain copies vẫn có thể tồn tại. | Full access inventory/offboarding/rotation. |
| Lộ `ASC-KEY-A.p8` mà chỉ revoke iOS Distribution cert. | API private key vẫn có thể dùng. | Revoke ASC key đúng service và audit API. |
| Lộ APNs p8 mà đổi upload JKS. | Sai asset, push attack vẫn còn. | APNs provider revoke/rotate/server update. |
| Chỉ xóa Git commit/log chứa P12 rồi cho rằng hết rò. | Forks/cache/vendor copies có thể còn. | Incident containment/credential rotation. |
| Public certificate xuất hiện trong wiki ⇒ thông báo private key leak. | Báo động sai, có thể revoke không cần. | Triage public/private facts. |
| Profile được tạo một lần rồi không monitor expiry. | Release bị chặn đột ngột. | Alert/owner/rotation rehearsal. |
| Dùng team cert cho mọi app mà không có dependency inventory. | Revoke làm nhiều apps fail. | Record per-app/target/certificate links. |
| Xóa tài khoản/Keychain local nhầm với xoá app user data. | Mất nháp/offline state. | Separate session, cryptographic identity, data ownership. |
| Tắt App Groups/push entitlements để Xcode build xanh. | Mất chức năng, sai policy. | Correct capability/App ID/profile. |
| Nhúng ASC/Play/APNs private key trong APK/IPA. | Bất kỳ người dùng có thể trích credentials. | Keys ở backend/vault/managed CI. |
| So hash AAB với hash APK Play rồi cho rằng bị tấn công. | Artifact khác loại, signed/packaged khác. | Compare đúng type/identity/manifest. |
| Chỉ kiểm build xanh, không test update/data continuity. | Release có thể ký được mà app hỏng. | Staged update/device/data tests. |
| Đánh PASS khi test chỉ dùng fake mà chưa thử store. | Khẳng định sai độ tin cậy release. | Report scope và NOT TESTED/INCONCLUSIVE. |

## 30. Checklist quản lý signing identity trước khi đưa bản phát hành

### 30.1. Chủ sở hữu và quyền account

- [ ] APP-101 có legal owner và Account Holder/team backup contact.
- [ ] Play Console/Apple Developer/App Store Connect accounts thuộc đúng tổ chức.
- [ ] Roles theo nhiệm vụ: owner/admin, developer, signing custodian, publisher, auditor.
- [ ] Không dùng shared password cho Apple Account/Google account cá nhân.
- [ ] Người rời nhóm bị revoke ở **mọi** store/vault/CI/signing service.
- [ ] Đã kiểm bản sao JKS/P12/ASC/APNs keys có thể nằm trên laptop cũ.
- [ ] Người kế nhiệm có quyền truy cập runbook/metadata, không cần lấy private key từ nhân viên cũ.
- [ ] Approved signing asset inventory có owner, recovery và review cadence.

### 30.2. Khóa Android và Google Play

- [ ] `applicationId`, versionCode, channel và build variant đúng.
- [ ] Play App Signing status được kiểm và ghi lại.
- [ ] Upload private key/cert tách khỏi Play-managed app signing identity.
- [ ] Registered upload SHA-256 và app signing SHA-256 đều được lấy từ đúng nguồn.
- [ ] Keystore alias/algorithm/validity/private entry đúng approved metadata.
- [ ] Không để JKS/keystore password trong repo/log/cache/artifact không kiểm soát.
- [ ] AAB được verify bằng công cụ thích hợp; APK bằng `apksigner` khi applicable.
- [ ] Đăng ký OAuth/Maps package+fingerprint theo **installed app** thực tế.
- [ ] Không dùng debug signer để thay production signer.
- [ ] Có upload-key reset runbook và hỗ trợ store owner permissions.
- [ ] App signing key upgrade/rotation khác upload reset; test OS compatibility.
- [ ] APK ngoài Play có key custody/escrow/update continuity plan riêng.
- [ ] Cùng ứng dụng nhiều stores có cross-store signing strategy được approve.
- [ ] Install old→update new được kiểm và không mất offline data.

### 30.3. Apple team, certificates và private keys

- [ ] Team ID, registered explicit App ID, Bundle ID đúng target.
- [ ] Account Holder/Admin/App Manager/Developer roles được kiểm theo actual membership.
- [ ] Development và Distribution certificate dùng đúng mục đích.
- [ ] Nếu manual signing, có matching private key cho certificate; `.cer` alone không đủ.
- [ ] P12 export/import, Keychain access, password storage được kiểm và hạn quyền.
- [ ] Nếu automatic/cloud-managed signing, đã kiểm provider access/quy trình không cần raw P12.
- [ ] Certificate expiration và revocation state được monitor.
- [ ] Certificate fingerprint được đối chiếu với approved identity, không có private key trong manifest.
- [ ] Không revoke một certificate dùng chung nhiều apps khi chưa có impact plan.
- [ ] Không dùng Developer ID macOS như Apple Distribution iOS.
- [ ] Signing consumer/runner không có quyền rộng hơn yêu cầu.

### 30.4. Profiles, entitlements, distribution

- [ ] Profile loại đúng: Development, Ad Hoc, App Store Connect, Enterprise khi được phép.
- [ ] Profile Team/App ID/certificate/method/expiration hợp lệ.
- [ ] Device UDIDs đúng với Development/Ad Hoc flow (khi profile yêu cầu).
- [ ] Main app và extension targets có App IDs/profiles/capabilities tương ứng.
- [ ] Push, App Groups, Keychain groups, iCloud, Sign in with Apple, Apple Pay được review.
- [ ] Không edit signed profile bằng tay hoặc tắt entitlement bừa.
- [ ] Xcode archive/export code signature/Team ID/profile được verify.
- [ ] App Store Connect/TestFlight processing acceptance được xác nhận.
- [ ] Enterprise/internal profiles có policy riêng về expiry/distribution.
- [ ] Những yêu cầu Xcode/store thay đổi được đối chiếu tại release date.

### 30.5. API identity và dịch vụ liên quan

- [ ] ASC `.p8` chỉ dùng App Store Connect API và role đủ nhỏ.
- [ ] APNs `.p8` chỉ dùng backend push provider, không embed app.
- [ ] Google Play publisher identity chỉ được app/track tasks cho phép.
- [ ] Store publisher credential không được dùng làm signing private key.
- [ ] Certificate/private signing asset không được cấp cho PR untrusted.
- [ ] OAuth/Maps/Firebase app signature restrictions được kiểm đúng channel.
- [ ] Cloud/vault access dùng scoped role/OIDC nếu hỗ trợ; không giả store tự federate.
- [ ] Token/key revocation/rotation được test đúng service.
- [ ] Logs/CI/artifacts/symbol uploads không chứa secrets.

### 30.6. Chuyển team, backup, recovery và dữ liệu

- [ ] App transfer eligibility/official process được kiểm theo store cụ thể.
- [ ] Signing certificate/key custody sau transfer được inventory.
- [ ] Apple Team/App ID/prefix/Keychain access groups được kiểm.
- [ ] Reauthentication UX chuẩn bị nếu token không còn đọc được.
- [ ] DRAFT-101/OP-301 offline được bảo vệ qua app update/cert transfer.
- [ ] APNs provider key/Team/topic, Sign in with Apple IDs, Apple Pay merchant được đánh giá.
- [ ] Backend OAuth, universal/app links, payments, notifications, cloud services có owner.
- [ ] Developer offboarding bao gồm quyền store, vault, CI, backup copies.
- [ ] Key compromise runbook phân biệt upload vs app signing vs ASC vs APNs.
- [ ] Không tuyên bố “rollback” data/key identity khi side effects không đảo được.

### 30.7. Verification/governance cuối

- [ ] Exact approved source SHA/variant và artifact digest đã ghi.
- [ ] Public signing fingerprint đúng channel, không lộ private key.
- [ ] Store track/app ownership/rights đúng.
- [ ] Installed old version update test trên OS/device support matrix có evidence.
- [ ] Profile/certificate/role expiry/revoke không còn release blocker.
- [ ] Server/backend owner/data/security tests PASS phù hợp scope.
- [ ] Incident/anomaly được xử lý bởi owner có quyền quyết định.
- [ ] NOT TESTED/INCONCLUSIVE không bị ghi thành PASS.
- [ ] Đã cập nhật asset register, reviewer/date, recovery và future expiry alerts.
- [ ] Release decision `GO/NO-GO` có người phê duyệt và lý do, không chỉ CI xanh.

## 31. Câu hỏi tự kiểm tra và đáp án

### 31.1. Câu hỏi

**Câu 1.** Chữ ký ứng dụng chứng minh những điều gì, và không chứng minh điều gì?

**Câu 2.** Private key, public key, certificate, fingerprint và keystore khác nhau như thế nào?

**Câu 3.** Tại sao public certificate xuất hiện trên website chưa chứng minh private key bị lộ?

**Câu 4.** Team ID khác Bundle ID và App ID trên iOS ra sao?

**Câu 5.** Vì sao Apple Account cá nhân không nên là danh tính quản trị duy nhất của app tổ chức?

**Câu 6.** Asset inventory cần những cột nào để ứng dụng vẫn phát hành khi nhân viên nghỉ việc?

**Câu 7.** Với Play App Signing, upload private key dùng việc gì?

**Câu 8.** Trong cùng mô hình, app signing key do Google Play quản lý dùng việc gì?

**Câu 9.** Vì sao fingerprint của AAB upload khác fingerprint APK cài từ Play có thể đúng?

**Câu 10.** Dùng certificate nào cho provider kiểm installed Play APK qua package+SHA fingerprint?

**Câu 11.** Publisher API credential có ký được AAB hay APK không?

**Câu 12.** Mất upload key Play App Signing có thể làm gì? Có tự thay app signing key không?

**Câu 13.** Mất private app signing key của APK tự phân phối nguy hiểm hơn mất Play upload key ở điểm nào?

**Câu 14.** Tại sao đổi Android applicationId không phải cách update app hiện tại?

**Câu 15.** Sự khác nhau giữa APK Signature Schemes v1, v2, v3 và v3.1 là gì ở mức khái quát?

**Câu 16.** Vì sao v3.1 key rotation phải kiểm Android 13+ và OS cũ?

**Câu 17.** `jarsigner -verify` và `apksigner verify` áp dụng cho artifact nào?

**Câu 18.** `keytool -exportcert` có xuất Android private key không?

**Câu 19.** Một CSR có thể được dùng để ký iOS app sau khi mất matching private key không?

**Câu 20.** Vì sao import Apple Distribution `.cer` vào Mac khác có thể chưa đủ để ký IPA?

**Câu 21.** Apple Development certificate và Apple Distribution certificate phục vụ mục đích gì?

**Câu 22.** Team role để tạo Distribution certificates có cần giống quyền upload TestFlight không?

**Câu 23.** Provisioning profile là gì, có chứa private key không?

**Câu 24.** Development, Ad Hoc và App Store Connect provisioning profiles khác nhau ở điểm nào?

**Câu 25.** Nếu profile hết hạn nhưng certificate còn valid, có bắt buộc rotate private key không?

**Câu 26.** Vì sao một extension cần App ID/profile/entitlements riêng?

**Câu 27.** Xcode Automatic Signing/cloud-managed signing có luôn yêu cầu P12 local không?

**Câu 28.** Điều gì xảy ra khi chỉ sửa `DEVELOPMENT_TEAM` để chuyển app sang Team B?

**Câu 29.** Vì sao App Identifier Prefix và Team ID không được coi là tương đương tuyệt đối?

**Câu 30.** Chuyển Apple app có thể ảnh hưởng Keychain access groups và trải nghiệm đăng nhập thế nào?

**Câu 31.** APNs `.p8` và ASC API `.p8` có thể dùng thay nhau không?

**Câu 32.** Một ASC API key bị lộ; chỉ thay distribution certificate có khắc phục không?

**Câu 33.** Trong Apple app transfer, cần xét Sign in with Apple và Apple Pay ra sao?

**Câu 34.** Tại sao Google Play app transfer không chỉ là đổi email?

**Câu 35.** Khi Developer D1 nghỉ, chỉ revoke GitHub account có đủ không?

**Câu 36.** Certificate expired khác revoked và khác mất private key thế nào?

**Câu 37.** Vì sao không báo PASS cho app update nếu chỉ cài sạch bản mới thành công?

**Câu 38.** Trong C19, 4 profiles có 12/29/61/120 ngày còn lại, threshold 30 ngày: kết quả là bao nhiêu?

**Câu 39.** Trong C20, khoảng 09:00→11:30→12:15 dài bao nhiêu phút và phân đoạn?

**Câu 40.** Một release có certificate hợp lệ nhưng source untrusted và data migration làm mất DRAFT-101, có nên phát hành?

### 31.2. Đáp án

1. Chữ ký cung cấp cơ chế kiểm integrity và signer identity theo scheme/platform. Không tự bảo đảm APK/IPA an toàn, mã nguồn không có lỗi, backend token không lộ, quyền publish hoặc dữ liệu local đúng.
2. Private key tạo chữ ký; public key kiểm chữ ký; certificate chứa public key/issuer/metadata; fingerprint hash nhận diện certificate; keystore chứa/giúp quản lý key entries có thể kèm chain/password.
3. Public certificate vốn phục vụ xác minh; phải có evidence private key/password/token được truy cập bởi người không phép mới coi là private key compromise.
4. Team ID định danh Apple developer team; Bundle ID định danh app target; Registered App ID gắn bundle ID với capabilities/services theo Apple workflow.
5. Nhân viên rời nhóm/mất account có thể làm store release dừng; organisation ownership/roles/backup approver giúp tiếp tục quản trị và audit.
6. Asset IDs, type/public/private, account owner, custodian, key/profile/cert fingerprints, channel, expiration, roles, backup/recovery, revoke/rotation history và dependent apps.
7. Ký AAB/APK upload theo registered upload identity trước khi gửi Google Play; không nhất thiết là signer của installed Play APK.
8. Google Play dùng app signing key để ký APK phân phối tới users theo Play App Signing.
9. Play App Signing tách upload cert và app signing cert; chúng có thể là hai key pairs khác nhau.
10. Public fingerprint của Play **app signing certificate** theo requirement provider; debug/local sideload có thể khác.
11. Không. Publisher credential xác thực quyền store API; không tạo cryptographic code signature thay private signing key.
12. Tạo/register upload key mới qua Play Console upload-key reset theo quyền/flow; không tự đổi Play-managed app signing key.
13. Key tự quản lý là signer của installed APK, thiếu private key có thể không tạo được update hợp lệ; reset upload key của Play không chữa kênh đó.
14. Android package/applicationId khác tạo identity app khác, thường không thay thế bản cũ hay giữ app storage continuity như update.
15. v1 là JAR-style signing legacy; v2 APK integrity scheme; v3 thêm proof-of-rotation support; v3.1 trên Android 13+ cải thiện SDK-targeted signer rotation behavior.
16. Các API level nhận signer mới/cũ khác nhau và có hỗ trợ signature scheme khác nhau, nên cần update test theo installed old app và từng OS.
17. `jarsigner` hỗ trợ JAR-style verification, thường liên quan AAB; `apksigner` dành kiểm APK schemes. Không lấy một công cụ xác nhận đầy đủ loại kia.
18. Không. `-exportcert` xuất public certificate để xác minh/đăng ký, không private key.
19. Không. CSR là yêu cầu certificate cho public key, không mang matching private key có thể ký; cần khôi phục identity hoặc cấp identity mới hợp lệ.
20. `.cer` chỉ có public certificate; Mac mới không có matching private key thì `security find-identity`/codesign không thể ký bằng identity đó. P12/managed signing là giải pháp có kiểm soát.
21. Development ký phục vụ dev/test theo profile; Distribution dùng phân phối App Store Connect/Ad Hoc/enterprise theo program và loại cert/profile phù hợp.
22. Không tự đồng nhất. Apple Developer Program roles và App Store Connect app permissions khác nhau; quyền tạo/revoke certificate không bắt buộc cho mỗi người được phép upload build.
23. Profile là tài liệu Apple ký gắn Team/App ID, certificate(s), entitlements, method, đôi khi devices. Profile **không** mang private key.
24. Development dành phát triển/thiết bị theo workflow; Ad Hoc distribution dành registered devices; App Store Connect dành upload store/TestFlight, không phụ thuộc UDID Ad Hoc.
25. Không. Regenerate profile nếu certificate còn hợp lệ và capabilities/app match; không tự đổi key nếu nguyên nhân chỉ là profile expiry.
26. Extensions có bundle ID/capability khác, cần đúng registered App ID/profile và entitlement; main app profile không tự áp cho mọi target.
27. Không. Automatic/cloud-managed signing có thể quản lý key từ Apple theo supported flow/permissions, không cần P12 local cho mọi job. Manual local signing cần key accessible.
28. Không phải transfer chính thức; store app record/capabilities/ownership và Keychain/other services phải theo Apple App Transfer process.
29. Các app legacy/chuyển team có thể có identifier prefix không đơn giản bằng Team ID. Phải kiểm actual entitlements/capabilities, không hardcode phép đổi.
30. Sau transfer/update, app có thể không truy cập được token trong Keychain group cũ; chuẩn bị reauthentication và giữ durable offline data theo user ownership.
31. Không. Cùng extension `.p8` nhưng private keys áp cho API/services khác; APNs phục vụ push, ASC phục vụ App Store Connect.
32. Không. Phải revoke/rotate ASC private API key và audit API access; distribution certificate khác purpose và chưa chứng minh bị lộ.
33. Sign in with Apple user IDs/transfer identifier mapping và Apple Pay merchant IDs/certs có những bước chuyển riêng; phải đọc official capability-specific requirements.
34. Hai Play developer accounts phải đáp ứng điều kiện/quyền/đề nghị chuyển chính thức; app metadata/ownership, payments, permissions, signer integrations cần xác minh.
35. Chưa. Kiểm Play Console, Apple roles, CI/vault, cloud, signing service, API credentials và mọi private key copies mà D1 có thể đã export.
36. Expired: certificate validity hết hạn; revoked: provider vô hiệu hóa; lost key: không còn quyền truy cập private material nhưng certificate có thể còn valid. Quy trình xử lý khác nhau.
37. Clean install không kiểm installed app signer continuity hay data persistence/migration. Phải cài bản cũ trước, update đúng channel và kiểm original local data.
38. Hai profiles (12 và 29 ngày) cảnh báo; \(2/4\times100\%=50\%\). Không phải 50% đã hết hạn.
39. 09:00→11:30 = 150 phút; 11:30→12:15 = 45 phút; tổng 195 phút, tức 3 giờ 15 phút.
40. **Không.** Signer hợp lệ là điều kiện cần, không hợp thức hóa untrusted source hoặc data-loss defect. Dừng release, xử lý source/provenance và migration trước.

## 32. Tài liệu chính thức và những điểm phải xác minh khi triển khai

### 32.1. Android signing, Google Play App Signing và quản lý ứng dụng

- [Android Developers — Sign your app](https://developer.android.com/studio/publish/app-signing): vai trò upload/app signing keys, xuất public upload certificate, reset upload key, upgrade app signing key, Play/other store considerations.
- [Android Developers — Android App Bundle](https://developer.android.com/guide/app-bundle): khác biệt AAB upload và generated APKs, cách Play xử lý packaging/distribution.
- [Android Developers — apksigner](https://developer.android.com/tools/apksigner): xác minh APK signatures/certificates và lưu ý ký lại nếu sửa APK.
- [Android Developers — APK Signature Scheme v2](https://source.android.com/docs/security/features/apksigning/v2): cơ chế hash và verifier cho APK v2.
- [Android Developers — APK Signature Scheme v3](https://source.android.com/docs/security/features/apksigning/v3): proof-of-rotation/signing lineage concepts.
- [Android 13 — APK Signature Scheme v3.1](https://developer.android.com/about/versions/13/features#apk-signature-scheme-v31): v3.1 và khả năng SDK-targeted rotation trên Android 13+.
- [Google Play Console Help — App signing](https://support.google.com/googleplay/android-developer/answer/9842756): app signing key, upload key, key upgrade/reset behavior.
- [Google Play Console Help — Transfer apps](https://support.google.com/googleplay/android-developer/answer/6230247): chuyển quyền app giữa developer accounts và điều kiện bên chuyển/nhận.
- [Google Play Developer API — Getting started](https://developers.google.com/android-publisher/getting_started): API authorization/publisher account/permission requirements riêng với signing.

### 32.2. Apple Developer Team, certificates và provisioning

- [Apple Developer — Certificates overview](https://developer.apple.com/help/account/certificates/certificates-overview): development và distribution certificate/roles, bảo vệ signing identity.
- [Apple Developer — Roles and access](https://developer.apple.com/help/account/access/roles): quyền Account Holder/Admin/Developer và quan hệ Apple Developer Program với App Store Connect.
- [Apple Developer — Create a certificate signing request](https://developer.apple.com/help/account/certificates/create-a-certificate-signing-request/): CSR và quản lý private key.
- [Apple Developer — Create, export, and delete signing certificates](https://developer.apple.com/help/account/certificates/create-certificates): vòng đời chứng chỉ và cách tạo signing identity.
- [Apple Developer — Cloud-managed certificates](https://developer.apple.com/help/account/certificates/cloud-managed-certificates/): cloud-managed distribution signing/rotation và quyền được cấp.
- [Apple Developer — Create a development provisioning profile](https://developer.apple.com/help/account/provisioning-profiles/create-a-development-provisioning-profile): development signing và đăng ký thiết bị khi manual.
- [Apple Developer — Create an Ad Hoc provisioning profile](https://developer.apple.com/help/account/provisioning-profiles/create-an-ad-hoc-provisioning-profile): distribution certificate + registered devices.
- [Apple Developer — Create an App Store Connect provisioning profile](https://developer.apple.com/help/account/provisioning-profiles/create-an-app-store-provisioning-profile/): explicit App ID, distribution signing certificate, Xcode automatic signing.
- [Apple Developer — Edit, download, or delete profiles](https://developer.apple.com/help/account/provisioning-profiles/edit-download-or-delete-profiles): profile regeneration và những trường hợp profile invalid.
- [Apple Developer — Xcode build settings](https://developer.apple.com/documentation/xcode/build-settings-reference): `CODE_SIGN_IDENTITY`, `CODE_SIGN_STYLE`, `CODE_SIGN_ENTITLEMENTS`, team/target configuration.
- [Apple Developer — Distributing your app for beta testing and releases](https://developer.apple.com/documentation/xcode/distributing-your-app-for-beta-testing-and-releases): archive, TestFlight, App Store distribution, automatic/manual signing.

### 32.3. Chuyển app và key riêng cho dịch vụ

- [Apple App Store Connect — Overview of app transfer](https://developer.apple.com/help/app-store-connect/transfer-an-app/overview-of-app-transfer): điều kiện/chuyển app, App ID, Keychain sharing, APNs, Apple Pay, Sign in with Apple và các server credentials.
- [Apple — App Store Connect API](https://developer.apple.com/documentation/appstoreconnectapi): API keys/JWT/roles và endpoints, không phải private code-signing key.
- [Apple — Creating API keys for App Store Connect API](https://developer.apple.com/documentation/appstoreconnectapi/creating-api-keys-for-app-store-connect-api): team/individual keys và quyền.
- [Apple — APNs provider authentication tokens](https://developer.apple.com/documentation/usernotifications/establishing-a-token-based-connection-to-apns): APNs provider keys/backend push auth, khác `ASC .p8`.
- [Apple — Capabilities](https://developer.apple.com/documentation/xcode/adding-capabilities-to-your-app): entitlement/App ID capability configuration trên các targets.
- [Apple — Code Signing Tasks](https://developer.apple.com/library/archive/documentation/Security/Conceptual/CodeSigningGuide/Procedures/Procedures.html): background về code signature/nested code; đây là tài liệu lưu trữ, đối chiếu Xcode hiện hành trước khi dùng lệnh.

### 32.4. Key management, privacy và supply-chain assurance

- [NIST SP 800-57 Part 1](https://csrc.nist.gov/pubs/sp/800/57/pt1/r5/final): key lifecycle, cryptographic protection, operational role separation và recovery controls.
- [OWASP MASVS](https://mas.owasp.org/MASVS/): mobile security/storage/platform/credential handling controls.
- [OWASP MASTG](https://mas.owasp.org/MASTG/): mobile security test methodology, signing/platform data/security cases.
- [SLSA](https://slsa.dev/): build provenance, verified source/builder/subject và artifact integrity.
- [GitHub Docs — Secure use reference](https://docs.github.com/en/actions/reference/security/secure-use): trusted workflow refs, secrets và avoiding untrusted PR code in privileged jobs.

### 32.5. Giới hạn và quy tắc áp dụng trung thực

1. **Bài này chỉ hoàn thành STEP 4 Knowledge writing.** Không có JKS/P12 thật, không tạo CSR/key, chưa chạy `keytool`/`jarsigner`/`apksigner`/`codesign`/`xcodebuild`, không dùng Play Console/App Store Connect accounts, không thực hiện app transfer thật hoặc STEP 6 Content QA.
2. `APP-101`, `UPLOAD-A`, `APP-SIGN-A`, `IOS-DIST-A`, `CERT-UP-A`, `CERT-APP-A`, `TEAMA12345`, `REL-42`, các mốc ngày/giờ và issuer/IDs đều **fixture**; không mô tả tài khoản/key/certificate thật.
3. Play App Signing upload reset, app signing key upgrade, signer rotation và APK Signature Scheme v3/v3.1/v4 có **hạn chế theo OS/API level, Play enrollment/kênh và phiên bản build tools**. Khi phát hành, kiểm tài liệu chính thức đúng package/service state; không tự nâng signer để thử trên users.
4. Apple Developer Program roles, App Store Connect roles, cloud-managed certificates, automatic signing và profile types thay đổi theo **loại chương trình (cá nhân, tổ chức, Enterprise), quyền team, Xcode version và channel**. Không dùng role trong bảng ví dụ như bảng phân quyền pháp lý bất biến.
5. `.cer` public certificate không chứa matching private key; CSR không cung cấp private key. Tuy nhiên key custody/export khả thi hay không còn phụ thuộc key store/managed provider; đừng hứa có thể xuất P12 từ một key non-exportable.
6. iOS `Team ID` và App Identifier Prefix thường có quan hệ nhưng có thể khác trong những tình huống legacy/app transfer; kiểm actual entitlements/access groups, không hardcode assumptions.
7. **App transfer** là quá trình của store và phụ thuộc capabilities/backend. Apple/Google Play có eligibility/account conditions, nên chuẩn bị/kiểm theo hồ sơ thực; không mô phỏng bằng việc đổi Bundle ID/package ID hoặc tự xóa token/nháp của user.
8. Certificate/profile hết hạn không có nghĩa mọi bản iOS App Store cài sẵn lập tức không chạy, và certificate còn hiệu lực không chứng minh profile/entitlement/APNs/API permissions luôn đúng. Tách kênh trước khi mô tả hậu quả.
9. Dữ liệu `DRAFT-101`/`OP-301` cần được kiểm qua update/reauth/server idempotency nếu ứng dụng dùng offline-first. App ký hợp lệ vẫn có thể mất dữ liệu do migration; ký không thay test nghiệp vụ.
10. Test harness và policy functions trong mục 28 là **skeleton**, không chứng minh real OS/store acceptance; mọi kết luận thực phải có device/test-flight/internal-track/backend evidence.
11. Thời hạn “cảnh báo 30 ngày”, bài toán 4 profiles/2 alerts và gián đoạn 195 phút là **các giả định đào tạo**, không phải SLA hay lịch hạn thực tế của Google/Apple.
12. Khi chưa test official upload, APK update trên OS cụ thể, Xcode signing pipeline hoặc Apple/Play app transfer, ghi **NOT TESTED/INCONCLUSIVE**, không dùng lý thuyết/metadata để tuyên bố production hoàn tất.

## 33. Kết luận: quyền ký phải thuộc tổ chức, bản cập nhật phải liên tục

### 33.1. Bảy nguyên tắc cần giữ

1. **Quyền sở hữu app khác với quyền giữ key:** Apple/Play owner, developer member, signer custodian và publisher có những quyền/giới hạn khác nhau.
2. **Private key khác public certificate:** file certificate/fingerprint phục vụ verify/audit; private signing key đòi hỏi bảo vệ, rotation và recovery nghiêm ngặt.
3. **Android có nhiều signer context:** upload AAB và Play-generated APK có thể dùng hai key; APK ngoài Play và Android OS key lineage/rotation cần thiết kế riêng.
4. **iOS cần cả team và profile policy:** Team ID, App ID, certificate+private key, provisioning profile, entitlements và distribution method phải tương thích; managed signing không nhất thiết yêu cầu P12 local.
5. **Không trộn API keys:** ASC API, APNs provider, Play publisher và signing identity khác chức năng, khác blast radius/thu hồi.
6. **Đổi người/đổi team phải bảo vệ người dùng:** offboarding, App Transfer, Keychain/APNs/Sign in with Apple/Apple Pay và offline drafts không tự chuyển hoàn hảo chỉ vì store record thay owner.
7. **Kiểm trước khi phát:** source, signer fingerprint đúng kênh, artifact digest, official store authorization, installed app update, user data preservation và release approvals.

### 33.2. Sơ đồ quyết định

~~~mermaid
flowchart TD
  START[APP-101 release or team change] --> CHANNEL{Distribution channel?}
  CHANNEL -->|Google Play| GPLAY[Use approved upload key and check Play app signer]
  CHANNEL -->|Direct Android APK| DIRECT[Use owned app signer and verified update lineage]
  CHANNEL -->|App Store/TestFlight| APPLE[Verify team, App ID, cert, profile, entitlements]
  GPLAY --> META[Compare public signer identity and approved artifact]
  DIRECT --> META
  APPLE --> META
  META --> ASSET{Assets valid, authorized and in custody?}
  ASSET -->|No| RECOVER[Reset / rotate / regenerate / repair team roles]
  RECOVER --> RETEST[Test again before release]
  ASSET -->|Yes| DATA[Install/update and test offline data/auth/push]
  RETEST --> DATA
  DATA --> GO{Correct identity and data continuity proven?}
  GO -->|No| BLOCK[NO-GO, investigate]
  GO -->|Yes| PUBLISH[Approve store publishing via scoped account]
  PUBLISH --> AUDIT[Record manifest, expiry/review and recovery owners]
~~~

### 33.3. Câu hỏi cuối trước khi bấm phát hành

~~~text
Who legally owns the app and who may sign or publish it?
Is this a private key, public certificate, profile, or API credential?
For Android: is this the upload signer or installed-app signer?
For iOS: does the Team/App ID/profile/entitlement match every target?
Will installed users on supported OS versions accept the update?
Can users retain drafts and authenticate again after account/team changes?
What happens if this key is lost, expired, revoked, or compromised?
Do we have evidence from the real channel, not only a green build?
~~~

**Kết luận:** quản lý khóa ký, chứng chỉ và danh tính nhóm phát triển là quản lý **quyền tiếp tục phát hành một sản phẩm** trong nhiều năm, qua thay đổi nhân sự, hệ điều hành, SDK, store và cả pháp nhân sở hữu ứng dụng. Một hệ thống tốt phải biết **private key nào tạo được chữ ký, public certificate nào xác minh signer, Google Play/Apple team nào chịu trách nhiệm, profile/capability nào cho phép phân phối, ai có quyền upload và cách khôi phục khi quyền đó không còn**. Khi có inventory, custodian/backup, rotation/transfer playbook và kiểm thử cập nhật từ bản cũ cùng dữ liệu offline, đội Android/iOS có thể phát hành liên tục **mà không đánh đổi tính toàn vẹn bản cài đặt, quyền kiểm soát tổ chức hay dữ liệu người dùng**.
