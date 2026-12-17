# Quy trình signing Android và bảo vệ keystore

## Mục tiêu học tập

Trong học phần **MOBILE_APPLICATION_DEVELOPMENT** — thiết kế, kiểm thử và phát hành ứng dụng Android/iOS bằng SDK gốc, quản lý vòng đời, quyền truy cập, lưu ngoại tuyến và tác vụ nền, đồng thời cân nhắc giải pháp đa nền tảng — **ký ứng dụng Android** là một bước kiểm soát danh tính phát hành. Ứng dụng không chỉ cần chạy được: gói được giao tới người dùng phải có chữ ký hợp lệ, có thể được cập nhật theo mô hình tin cậy của Android, đồng thời khóa riêng dùng để ký phải được quản lý an toàn trong nhiều năm.

Sau bài học, người học có thể:

1. Giải thích mục đích của **chữ ký APK**, certificate, private/public key, package name và chuỗi cập nhật ứng dụng.
2. Phân biệt **Java keystore/PKCS#12 chứa release signing key**, **Android Keystore trên thiết bị để bảo vệ khóa ứng dụng** và **Google Play App Signing**.
3. Phân biệt **app signing key** với **upload key**, cùng chứng chỉ/fingerprint tương ứng và các trách nhiệm không thể hoán đổi.
4. Lập quy trình tạo upload keystore, chọn alias/thuật toán/hiệu lực, sao lưu có kiểm soát và ký Android App Bundle (AAB) hoặc APK.
5. Cấu hình signing trong **Android Studio, Gradle Kotlin DSL và CI/CD** mà không commit keystore hoặc secret.
6. Giải thích APK Signature Schemes **v1, v2, v3, v3.1 và v4** theo khả năng hệ điều hành, không tự bật/tắt scheme tùy ý.
7. Dùng `keytool`, `apksigner`, công cụ Android SDK và kiểm thử cài đặt/cập nhật để xác minh đúng certificate, package và artifacts.
8. Xử lý tình huống **debug keystore khác release, upload key bị mất/lộ, app signing key nâng cấp, phân phối đa cửa hàng, sai fingerprint với Firebase/Google APIs**.
9. Thiết kế **threat model, quyền truy cập, backup/restore, key rotation/reset, audit và quy trình ứng phó khi lộ khóa**.
10. Thiết lập **release gates, biểu mẫu bàn giao, ma trận kiểm thử và kế hoạch vận hành lâu dài** cho Android signing.

**Phạm vi:** Bài tập trung vào *ký gói Android và bảo vệ vật liệu khóa của quy trình phát hành*. iOS dùng code-signing certificate/provisioning profile theo hệ thống riêng và chỉ được nhắc ở phần so sánh. Các số phiên bản, account, alias, file và mốc thời gian trong ví dụ là **dữ liệu đào tạo**, không phải bản phát hành thực hay cam kết chính sách Google Play tại một ngày cụ thể. `SPECIAL_NOTE` của bài được giao là rỗng; không có liên kết thực hành bên ngoài do Prime cung cấp.

## 1. Vì sao Android bắt buộc ứng dụng có chữ ký?

### 1.1. Danh tính gói và tính toàn vẹn

Android yêu cầu APK được **ký bằng chứng chỉ** trước khi được cài đặt/cập nhật. Khi cài bản cập nhật cho cùng package, hệ thống kiểm **tương thích danh tính ký** theo quy tắc Android/OS và signing lineage (nếu dùng). Ký giúp phát hiện APK đã bị sửa sau khi ký và hạn chế việc một bên không sở hữu khóa hợp lệ phát hành bản cập nhật thay thế.

Chữ ký **không** chứng minh mã ứng dụng không có lỗi, không chứa phần mềm độc hại, đáp ứng mọi chính sách cửa hàng hoặc không thể bị tấn công khi chạy.

### 1.2. Bốn câu hỏi khác nhau

| Câu hỏi | Cơ chế liên quan | Không được nhầm |
| --- | --- | --- |
| Đây là package nào? | `applicationId`/package name | Version của app |
| Artifact có bị sửa sau ký không? | Xác minh chữ ký APK | Hash file được gửi qua chat |
| Bản cập nhật có cùng danh tính tin cậy không? | Certificate/signing lineage + OS | Chỉ giống tên hoặc logo |
| Ai được phép upload lên Play? | Upload key, Play Console account/permissions | Private app signing key |

### 1.3. Chữ ký số không phải mã hóa APK

Signing sử dụng **private key** để tạo chữ ký số; Android dùng **public certificate** và cấu trúc chữ ký để xác minh. Thao tác ký không biến toàn bộ source/assets thành bí mật. APK vẫn có thể được phân tích; obfuscation, lưu token, network security, chống sửa đổi và server authorization là các chủ đề độc lập.

### 1.4. Vì sao cần giữ liên tục danh tính ký?

Giả sử `com.example.fieldinspection` 1.8.0 đã được cài. Nhóm build 1.9.0 từ cùng mã nguồn, cùng package nhưng ký bằng **một release key mới hoàn toàn không có lineage/migration hợp lệ**. Thiết bị có thể từ chối cài đè vì chữ ký không tương thích; việc tăng `versionCode` không tự chữa lỗi này.

### 1.5. Khóa bị lộ là sự cố lâu dài

Người sở hữu private app signing key có thể ký artifact với danh tính đó; hậu quả phụ thuộc khả năng phát tán/cài đặt và kiểm soát cửa hàng/thiết bị. Vì vậy bảo vệ khóa không chỉ là “đặt mật khẩu dài”: còn liên quan phân quyền CI, backup, audit, giảm blast radius và quy trình đổi khóa.

### 1.6. Vai trò trong quy trình

- **Developer:** viết mã, cấu hình build; không nhất thiết được đọc production signing private key.
- **Build/release engineer:** vận hành CI, signing configuration, artifacts và review.
- **Security/IAM:** cấp/thu hồi quyền, key custody, secret management, incident response.
- **Play Console owner:** app signing enrollment, upload certificate, tracks/release permissions.
- **QA:** kiểm chữ ký/manifest, thử clean install và upgrade-in-place.
- **Product/support:** người dùng còn thiết bị cũ, multiple-store và đường khôi phục nếu update không thành công.

Không nên để một laptop của một người vừa là **bản sao khóa duy nhất**, vừa là **nguồn duy nhất có thể tạo bản release**.

## 2. Tình huống xuyên suốt: Field Inspection

### 2.1. Bối cảnh

Giả định đội phát triển ứng dụng **Field Inspection** trên Android bằng Kotlin, Jetpack Compose, Room và WorkManager; có ảnh hiện trường, vị trí và dữ liệu chờ đồng bộ. Ứng dụng có bản iOS song hành nhưng bài này chỉ ký **Android artifact**.

| Thuộc tính | Giá trị synthetic | Ghi chú |
| --- | --- | --- |
| Android `applicationId` | `com.example.fieldinspection` | Không là package thật |
| Bản đang cài | 1.8.0 / versionCode 1800 | Đã được phân phối |
| Bản sắp phát | 1.9.0 / versionCode 1900 | Candidate |
| Android minSdk | API 26 | Fixture |
| Phân phối chính | Google Play App Signing | Mô hình mẫu |
| Upload keystore | `fieldinspection-upload.p12` | Không tạo trong bài này |
| Upload key alias | `fi-upload-prod-01` | Tên giả định |
| App signing key | Do Play quản lý | Khác upload key |
| Account fixture | U7/U8 | Tách data theo user |
| Dữ liệu cũ | 1.000 phiếu, 200 pending | Phải bảo toàn khi upgrade |
| Phiếu trọng yếu | INSP-0204, revision 7, 120 kPa | Kiểm migration |

Không dùng **mật khẩu thật, private key, file signing production, token hoặc dữ liệu người dùng thật** trong ví dụ/bài tập.

### 2.2. Hai đường phân phối khác nhau

**Đường A: Google Play** dùng upload key để nộp AAB và **Play App Signing** ký APK giao đến thiết bị bằng app signing key. **Đường B: phát APK trực tiếp/cửa hàng khác** đòi nhóm tự quản chữ ký APK và cập nhật certificate continuity theo điều kiện của từng kênh. Không được mặc định một AAB ký bằng upload key chính là APK cuối được Play gửi cho người dùng.

### 2.3. Yêu cầu không thể phá

~~~text
INV-SIGN-01: App 1.9.0 updates installed 1.8.0 through intended channel.
INV-SIGN-02: Android package identity remains com.example.fieldinspection.
INV-SIGN-03: The relevant installed APK has the expected app-signing cert.
INV-SIGN-04: The uploaded AAB is authenticated using expected upload cert.
INV-SIGN-05: Signing private keys never appear in repository/build logs.
INV-SIGN-06: CI release signing can be audited and access revoked.
INV-SIGN-07: Update preserves U7 1000 records and 200 pending operations.
INV-SIGN-08: A lost upload key has an approved recovery procedure.
INV-SIGN-09: No update path bypasses Android signature verification.
~~~

### 2.4. Hình dung chuỗi phân phối

~~~mermaid
flowchart TD
    A["Source + locked toolchain"] --> B["Build Android App Bundle"]
    B --> C["Sign AAB with upload private key"]
    C --> D["Google Play authenticates upload"]
    D --> E["Play generates device APKs"]
    E --> F["Play signs APKs with app signing key"]
    F --> G["Android verifies install/update"]
    G --> H["User data and session preserved"]
    I["Upload certificate (public)"] -. "Registered in Play" .-> D
    J["App signing certificate (public)"] -. "Identity on device" .-> G
~~~

### 2.5. Cách ghi chứng cứ

Mọi bài test signing nên lưu: commit, build variant, app versionCode, `applicationId`, AAB checksum, upload cert SHA-256, **Play app signing cert SHA-256**, APK/install source, target device/API, expected update result, actual result và owner. Không đính kèm private key hoặc password vào report.

## 3. Khóa, certificate, fingerprint và keystore

### 3.1. Private/public key pair

**Private key** dùng ký và phải giữ bí mật. **Public key** phục vụ xác minh và có thể được phân phối dưới dạng certificate. Mất private key không thể “tính lại từ SHA-256 certificate” hay export lại từ public certificate.

### 3.2. Certificate ký ứng dụng

Chứng chỉ công khai đi cùng danh tính ký Android. Android không dựa đơn giản vào việc chứng chỉ được một public Certificate Authority thương mại tin cậy như HTTPS; **developer có thể dùng chứng chỉ tự ký** theo quy tắc app signing. Không dùng tiêu chí “CA-trusted” của TLS để quyết định một APK release hợp lệ.

### 3.3. Keystore file

`.jks` và `.p12`/PKCS#12 là các định dạng/container lưu khóa và certificates trên máy build theo provider/tool hỗ trợ. Một file có thể có nhiều entries; cần chọn **alias** đúng. Mật khẩu keystore và mật khẩu private-key entry có thể có semantics khác nhau theo store type/provider, nên không giả chúng luôn độc lập hoặc giống nhau.

### 3.4. Alias không phải khóa riêng

`fi-upload-prod-01` chỉ là tên tham chiếu entry trong keystore. Thay alias trong Gradle mà không tạo/copy entry tương ứng làm signing thất bại; tạo alias mới với key mới có thể tạo danh tính khác. **Tên alias giống nhau không chứng minh private key giống nhau.**

### 3.5. Certificate fingerprint

SHA-256 fingerprint là hash đại diện certificate công khai, thường dùng cho Google APIs, OAuth Android client restrictions, Firebase, App Links và kiểm đối chiếu release. Fingerprint không dùng để tái tạo signing private key. SHA-1 đôi khi còn được các dịch vụ yêu cầu cho tích hợp/legacy, nhưng nên ưu tiên SHA-256 ở nơi hỗ trợ và không coi SHA-1 là bí mật.

### 3.6. Phân biệt đường dẫn và vai trò

| Thuật ngữ | Chứa gì? | Có thể công khai? |
| --- | --- | --- |
| `upload-keystore.p12` | Private upload key + certificate | **Không** |
| App signing private key | Private key ký APK giao user | **Không** |
| `upload_certificate.pem` | Public certificate | Có thể chia sẻ theo nhu cầu |
| `app_signing_certificate.der` | Public certificate | Có thể chia sẻ theo nhu cầu |
| SHA-256 fingerprint | Hash certificate | Không phải bí mật |
| `keystorePassword`/`keyPassword` | Credentials mở container/key | **Không** |
| `applicationId` | Android package identity | Công khai |
| `versionCode` | Thứ tự version | Công khai |

### 3.7. KeyStore file không phải AndroidKeyStore

**Java Keystore/PKCS#12** trong pipeline release là nơi giữ signing private key để build/APK signer sử dụng. **Android Keystore** qua `AndroidKeyStore` provider trên thiết bị/Android OS hỗ trợ bảo vệ key material cho **ứng dụng lúc chạy** (ví dụ AES-GCM cho token). Hai hệ thống có mục đích, quyền truy cập, quy trình backup và khả năng export khác nhau.

### 3.8. Android app signing khác Play Console account

Play Console IAM và upload-key verification bảo vệ quyền nộp bản mới; app signing certificate bảo vệ update identity trên thiết bị. Nếu một tài khoản Play Console bị chiếm, chỉ bảo vệ file signing key chưa đủ; nếu private key bị lộ, chỉ đặt MFA cho Console cũng chưa đủ. Cần threat model ở cả hai ranh giới.

### 3.9. Khóa app có thể dùng cho signature permissions

Một số cơ chế Android kiểm signing certificate để cấp quyền giữa ứng dụng, kiểm chữ ký hoặc liên kết trusted-app relationship. Khi nâng/rotate signing key, **tất cả tích hợp phụ thuộc certificate** cần đánh giá; không chỉ test cài đè. Cần tránh phát triển mới dựa vào `sharedUserId` đã deprecated và có nhiều ràng buộc.

### 3.10. Tư duy vòng đời nhiều năm

Signing key có thể cần sử dụng lâu hơn phiên Android Studio/Gradle hiện tại. Tài liệu bàn giao phải nói rõ **owner, nơi lưu an toàn, nguyên tắc backup, date/certificate validity và đường recovery**, thay vì chỉ hướng dẫn “click Create new key”.

## 4. Ba danh tính cần tách: package, app signing và upload

### 4.1. Package name là địa chỉ, không phải bằng chứng sở hữu

`applicationId = "com.example.fieldinspection"` định danh gói khi cài và trên cửa hàng; app khác có thể cố dùng cùng tên, nhưng khi nâng bản **Android còn kiểm signer compatibility**. Cùng package name **không** đủ để cài đè app có signer khác.

### 4.2. Chữ ký APK là danh tính trên thiết bị

Play App Signing dùng app signing key để ký các APK được giao. Các APK này có certificate được Android đánh giá khi cài/cập nhật; nó có thể **khác fingerprint** của AAB mà developer ký khi upload.

### 4.3. Upload certificate là xác thực người gửi cho Play

Google Play xác minh package/bundle upload bằng upload certificate đã đăng ký. Upload key không nhất thiết là key dùng ký APK cuối cài trên máy. Vì vậy việc chạy `apksigner verify` trên **một APK tự ký bằng upload key** rồi nhìn thấy fingerprint không khớp app trên Play **không tự là lỗi Play** — đang so hai artifact khác mục đích.

### 4.4. Không thể dùng lại một fingerprint cho mọi tích hợp

| Ngữ cảnh | Certificate thường cần đăng ký |
| --- | --- |
| Google Play-installed app, runtime API restriction | **Play app signing certificate** |
| APK nội bộ trực tiếp ký với release key riêng | Certificate của **APK thực cài** |
| Android Studio debug build | Debug certificate (riêng môi trường test) |
| Verify AAB upload vào Play | Upload certificate |
| Account/team phân phối nhiều stores | Certificate từng distribution path |

Tích hợp cụ thể có thể yêu cầu SHA-1 hoặc SHA-256, package name, OAuth client ID, app identifier hoặc thêm metadata; đọc provider docs. Không nhập upload fingerprint chỉ vì file `upload.jks` đang có trên laptop.

### 4.5. Dấu hiệu lỗi thường gặp

App tải từ Play đăng nhập OAuth thất bại trong khi debug chạy: có thể Firebase/Google APIs chỉ đăng ký fingerprint **debug hoặc upload**, chưa thêm **Play app signing** fingerprint. Tuy nhiên còn nhiều nguyên nhân như OAuth client package, redirect URI, backend config; kiểm evidence thay vì quy chụp.

### 4.6. Chọn upload key riêng

Khuyến nghị của Google Play là tách upload key khỏi app signing key; khi upload key mất hoặc lộ có thể làm **reset upload key** theo quy trình Play mà không đổi app signing key trên thiết bị. Nếu dùng chung một private key cho cả hai, rủi ro lộ và recovery khó hơn.

### 4.7. Signer khác nhau giữa nhiều tracks?

Các track của cùng app Play App Signing thường dùng danh tính app signing do Play quản lý theo cấu hình/chính sách; không suy từ **người upload** hoặc track rằng certificate APK đã đổi. Muốn biết, kiểm artifact phân phối thật hoặc certificate Play Console cho đúng app.

### 4.8. Update continuity không chỉ là signature

Để cài cập nhật, còn phải xét cùng package name, đúng signer/lineage, versionCode phù hợp, min/target requirements, splits/ABI, OS support và installer/distribution constraints. Cài đè release bằng debug APK với same `applicationId` sẽ gặp xung đột chữ ký trong đa số trường hợp.

### 4.9. Không khuyến nghị uninstall để vượt signing mismatch

Gỡ app trước khi cài APK ký bằng key khác có thể cho **fresh install** nhưng làm mất data trong app-private storage, bao gồm 200 phiếu offline chưa đồng bộ. Đây **không phải sửa lỗi cập nhật** cho sản phẩm đã phát hành. Cần sửa signing continuity/artifact.

### 4.10. Mẫu đối chiếu danh tính

~~~text
Package: com.example.fieldinspection
Play app-signing SHA-256: [READ_FROM_PLAY_CONSOLE]
Play upload SHA-256:      [READ_FROM_PLAY_CONSOLE]
Debug SHA-256:            [READ_FROM_LOCAL_DEBUG_CERT]
Direct-store SHA-256:     [READ_FROM_ACTUAL_DIRECT_APK]

Expected update 1.8.0 -> 1.9.0:
  same package ID
  compatible signer/rotation lineage per Android version
  higher allowed versionCode
  local DB and outbox preserved
~~~

Placeholders chỉ được điền từ **chứng cứ có thật**, không bịa fingerprint trông giống SHA-256 rồi gắn nhãn production.

## 5. Hai mô hình phân phối: Google Play và ký APK tự quản

### 5.1. Nhánh Google Play App Signing

Với app mới xuất bản qua Google Play theo mô hình hiện hành, Play App Signing được sử dụng để Google quản lý **app signing key** và ký các APK phân phối đến devices. Nhà phát triển tạo, bảo vệ và dùng **upload key** ký AAB nộp lên Play; Play dùng upload certificate đã đăng ký để xác minh uploader. Các ứng dụng cũ được phát hành trước khi Play App Signing thành yêu cầu có trường hợp ngoại lệ và đường opt-in riêng. Đối chiếu tài liệu Play lúc áp dụng.

### 5.2. Vì sao AAB khác APK?

**Android App Bundle** chứa mã/tài nguyên để hệ thống phân phối tạo APK phù hợp thiết bị (base/config/feature splits). AAB **không phải APK mà điện thoại cài trực tiếp bằng Package Installer**. Trong nhánh Play, AAB được upload-signed; Google tạo APKs và ký bằng app signing key. Bản thân `apksigner` ký và kiểm **APK**, không dùng để coi AAB như APK.

### 5.3. Nhánh tự phân phối APK

Nếu phân phối một APK tự ký ngoài Play (website, MDM, enterprise store, nhà phân phối khác), đội phát triển phải tự sở hữu key phù hợp và đảm bảo các bản cập nhật sử dụng signer compatible theo Android/OS. Những kênh khác có thể có yêu cầu riêng về bundle, chứng chỉ, scan và tài khoản.

### 5.4. Đường đi so sánh

~~~mermaid
flowchart LR
    SRC["Source + Gradle"] --> AAB["AAB signed with upload key"]
    AAB --> PLAY["Google Play"]
    PLAY --> APKP["Device APK signed with app signing key"]
    SRC --> APKD["APK signed with self-managed release key"]
    APKD --> DIRECT["Direct store / MDM / sideload"]
    APKP --> DEVICE["Android PackageManager"]
    DIRECT --> DEVICE
    DEVICE --> CHECK{"Signer/update compatible?"}
    CHECK -->|Yes| UPDATE["Install or update"]
    CHECK -->|No| BLOCK["Installation rejected"]
~~~

### 5.5. Khi Play tạo app signing key

Nếu Play tự sinh app signing key, **nhà phát triển không mặc nhiên nhận được bản sao private key để dùng ở cửa hàng khác**. Muốn dùng **cùng signing identity ở nhiều cửa hàng**, cần quyết định cung cấp và quản lý khóa của chính mình từ lúc cấu hình Play App Signing theo quy trình chính thức hoặc có kế hoạch phân phối khác. Đừng thiết lập xong rồi mới nhận ra app signing private key không thể export từ Play.

### 5.6. Khi app có lịch sử ký bằng khóa cũ

App đã phát hành tự ký có thể có quy trình opt-in Play App Signing bằng **khóa app signing hiện có**, bảo toàn identity trên thiết bị. Quá trình xuất khóa để đăng ký với Play phải dùng **công cụ và hướng dẫn bảo mật hiện hành** của Play, không tự gửi raw `.jks` qua email hoặc upload lên website không xác minh.

### 5.7. Một app, nhiều nguồn cài

Nếu version 1.8.0 từ MDM được ký bằng key X còn Play version 1.9.0 được ký bằng key Y, thiết bị có thể từ chối update dù package giống nhau. Test **cross-channel upgrade** bằng hai bản cài thực tế và xem signature compatibility; không yêu cầu uninstall khi còn dữ liệu offline.

### 5.8. Không trộn debug và release

Debug APK thường ký bằng **debug key** tự tạo trên máy. Chứng chỉ debug dễ đổi theo môi trường, không phải release identity dùng cho khách. Product flavor `internal` có thể chọn package ID riêng; nếu dùng **cùng `applicationId` với production nhưng signer khác**, cài đè sẽ có vấn đề. Quản lý ID, signer và distribution rõ.

### 5.9. Tính toàn vẹn không chỉ nằm ở signing

Mã đã ký có thể vẫn gọi backend không an toàn, bỏ qua authZ hoặc log token. CI cần tests, dependency scanning, signed artifact provenance, server-side authorization và privacy review **song song** với chữ ký hợp lệ.

### 5.10. Câu hỏi quyết định trước khởi tạo app

~~~text
Will this app publish on Google Play only, other stores, MDM,
or several channels with in-place updates?
Who will custody the app signing private key?
Will Google generate it or will we supply our own?
Is the upload key separate?
Which public certificates must be registered for external APIs?
What is the recovery plan for upload-key loss?
What is the risk if the app-signing key is compromised?
~~~

Không nên tự động chọn Play-generated key nếu yêu cầu bắt buộc **cùng một signer across multiple non-Play channels** mà team chưa thiết kế được đường quản lý khóa.

## 6. Khởi tạo Play App Signing cho ứng dụng mới

### 6.1. Điều kiện trước khi bắt đầu

- Có quyền phù hợp với app trong Play Console, quản lý MFA và vai trò tối thiểu.
- Đã thống nhất `applicationId` và chính sách versionCode.
- Xác định có **multi-store/common signing identity** hay không.
- Đã có upload key hoặc kế hoạch tạo theo security policy.
- Có release build pipeline được duyệt và môi trường CI bảo vệ secrets.
- Đã đọc chính sách Google Play/App Bundles ở thời điểm xuất bản.

### 6.2. Quy trình khái quát

1. Developer/release owner chuẩn bị source và build AAB.
2. Tạo upload key có identity/alias và lưu an toàn.
3. Ký AAB upload bằng upload key.
4. Vào Play Console tạo/thiết lập app và release theo quyền.
5. Cấu hình Play App Signing: dùng **key do Play tạo** hoặc cung cấp key đang sở hữu **theo lựa chọn đã phê duyệt**.
6. Kiểm **app signing certificate** và **upload certificate** tại trang App signing, không nhầm hai trường.
7. Nộp AAB, theo dõi validation, release track và kiểm cài trên thiết bị.
8. Đăng ký đúng certificate fingerprint cho Firebase/OAuth/Google APIs/Android App Links khi tích hợp cần.
9. Lưu release evidence và quyền/backup/incident runbook.

### 6.3. Vì sao cần xác minh certificate sau enrollment?

Trong nhiều cấu hình, upload cert và app signing cert **khác nhau đúng theo thiết kế**. Nếu copy fingerprint từ local `fieldinspection-upload.p12` sang Google Maps/OAuth service dành cho APK Play-installed, người dùng có thể thấy API unauthorized. Đọc certificate thật trên Play Console cho ứng dụng tương ứng.

### 6.4. Private app signing key có còn nằm trên máy build?

Nếu chọn Google tạo app signing key, máy CI thường **không cần và không có** private key ký APK phân phối qua Play. CI chỉ cần upload key để nộp artifact. Giảm khả năng một pipeline bị chiếm có thể ký APK mang danh tính on-device production. Tuy nhiên attacker có quyền Play Console/uploader vẫn có các rủi ro riêng cần bảo vệ.

### 6.5. Nếu doanh nghiệp sở hữu app signing key

Trong trường hợp tự cung cấp key cho Play, tạo, sao lưu, chuyển và nhập private key theo **quy trình bảo mật được Play hướng dẫn cho bản hiện hành**. Không đưa private key vào source, ticket hoặc email; không dùng công cụ upload khóa cũ/không rõ nguồn vì một screenshot cũ bảo “click ở đây”.

### 6.6. Phân biệt chứng chỉ được download

Google Play cho phép lấy **certificate công khai**, fingerprint (ví dụ SHA-256) từ trang App signing. File certificate `.der`/`.pem` để tích hợp dịch vụ **không chứa private signing key**. Một người được phép tải certificate công khai không có nghĩa được phép phát hành version mới.

### 6.7. Release track vẫn phải kiểm

Internal/closed/open/production tracks có khả năng phân phối và review riêng. Một bản internal test upload được không chứng minh production eligibility; có thể khác permissions, policy, account status hoặc backend environment. Test artifact phân phối trên track mục tiêu, không chỉ APK local.

### 6.8. Khóa upload không được chọn tùy hứng mỗi bản

Nếu AAB 1.8.0 đã gắn upload certificate A, thì AAB 1.9.0 phải dùng upload private key được Play chấp nhận hoặc hoàn tất quy trình **upload key reset** trước. Tự generate key B rồi nộp ngay có thể thất bại validation.

### 6.9. Ghi nhận onboarding

~~~yaml
# Example record only; DO NOT put private keys or passwords here.
app:
  packageId: "com.example.fieldinspection"
  distribution: "Google Play"
playAppSigning:
  enabled: true
  appSigningSha256: "VERIFY_IN_PLAY_CONSOLE"
  uploadSha256: "VERIFY_IN_PLAY_CONSOLE"
  appSigningKeyOwner: "Google Play or approved provider"
  uploadKeyCustodian: "Release Security"
  multiStoreDecision: "APPROVED_SEPARATELY"
artifact:
  expectedType: "AAB"
  expectedVersionCode: 1900
controls:
  mfa: required
  releaseApproval: required
  secretManager: "APPROVED_SECRET_REFERENCE"
~~~

### 6.10. Kết luận nhánh Play

**CI chứng minh nó nộp đúng AAB bằng upload key; Play chứng minh artifact đã được chấp nhận và ký phân phối theo app signing identity.** Cần cả hai dạng chứng cứ để khép kín quy trình.

## 7. Tạo một upload keystore huấn luyện an toàn

### 7.1. Trước khi chạy `keytool`

Chỉ thực hành với **key thử nghiệm không dùng production** trên máy/terminal được phép. Xác minh JDK có `keytool`, đường dẫn output trong sandbox/lab và quy trình xóa/giữ file test. Production key cần key generation/custody theo chính sách doanh nghiệp; ví dụ dòng lệnh không thay HSM, vault hay trách nhiệm bảo vệ khóa.

### 7.2. Lệnh tạo khóa ví dụ

~~~sh
# EXAMPLE ONLY; prompts for passwords interactively.
# Do not use the resulting file to sign a production release.
keytool -genkeypair \
  -keystore fieldinspection-upload-training.p12 \
  -storetype PKCS12 \
  -alias fi-upload-training-01 \
  -keyalg RSA \
  -keysize 3072 \
  -validity 12000 \
  -dname "CN=Training Release, OU=Mobile, O=Example, C=VN"
~~~

Lệnh minh họa shell kiểu Unix; Windows PowerShell cần viết một dòng hoặc dùng cách nối dòng phù hợp. `keytool` có thể prompt để thiết lập store password/entry protection. **Không thêm `-storepass`/`-keypass` với mật khẩu production trực tiếp trong command history/CI logs.** Thuật toán, độ dài khóa và ngày certificate hết hạn phải phù hợp toolchain/app-store policy hiện hành; 12.000 ngày chỉ là ví dụ lab nhằm minh họa chứng chỉ có hiệu lực lâu, không tự coi đây là cấu hình bắt buộc.

### 7.3. `-genkeypair` không đồng nghĩa tạo tài khoản Play

Lệnh tạo một keypair và certificate trong keystore; nó **không** đăng ký upload certificate với Play Console, không cấp quyền release và không bảo đảm package name nào được sở hữu. Quy trình đăng ký/gắn app diễn ra riêng.

### 7.4. Mở và liệt kê thông tin public

~~~sh
keytool -list -v \
  -keystore fieldinspection-upload-training.p12 \
  -storetype PKCS12 \
  -alias fi-upload-training-01
~~~

Kiểm alias, thuật toán, ngày hiệu lực và fingerprints; output không nên in private key. Không paste toàn output vào issue nếu certificate subject chứa thông tin tổ chức không được phép chia sẻ.

### 7.5. Export **chỉ chứng chỉ công khai**

~~~sh
keytool -exportcert -rfc \
  -keystore fieldinspection-upload-training.p12 \
  -storetype PKCS12 \
  -alias fi-upload-training-01 \
  -file fi-upload-training-cert.pem
~~~

File `.pem` này chứa public certificate và có thể dùng đối chiếu đăng ký upload certificate tùy quy trình. **Nó không phải bản backup của private key**; xóa `.p12` sau khi export công khai không thể dùng PEM để ký bản release kế tiếp.

### 7.6. Các tham số cần quyết định

| Tham số | Ý nghĩa | Rủi ro nếu sai |
| --- | --- | --- |
| Keystore path/type | Định dạng/vị trí container | CI không mở được hoặc file lộ |
| Alias | Entry chứa private key | Ký sai key/không tìm thấy |
| Key algorithm/size | Cryptographic signing method | Không được SDK/platform hỗ trợ |
| Validity period | Thời hạn certificate | Không đáp yêu cầu phát hành dài hạn |
| Certificate subject | Thông tin chứng chỉ | PII/organizational metadata không phù hợp |
| Password/entry protection | Bảo vệ khi sử dụng container | Lộ vào logs/command history |
| Owner/backup | Ai có quyền và phục hồi | Single point of failure |

### 7.7. Java keytool mặc định thay đổi theo JDK

Keystore mặc định của Java đời mới thường là PKCS#12, còn nhiều hướng dẫn cũ dùng JKS. **Luôn chỉ rõ loại store mà pipeline dùng** và thử với đúng JDK/AGP CI; không đổi phần mở rộng `.jks` thành `.p12` rồi cho rằng file đã được chuyển định dạng.

### 7.8. Không dùng keystore demo cho nhiều dự án production

Khóa minh họa được tạo bằng máy không kiểm soát, có thể được sao chép vào docs; nó không có quy trình custody/audit. Nếu nhiều apps dùng chung signing key thật, một sự cố lộ ảnh hưởng nhiều app và quan hệ signature-permission. Quyết định reuse phải qua threat model riêng.

### 7.9. Backup phải chứa private key thật nhưng được bảo vệ

Bản backup công khai chỉ có PEM certificate không đủ. Cần backup **encrypted private key container hoặc hình thức custody khác đã phê duyệt**, nhiều người được phép theo quy trình, lưu trong các vùng bảo mật độc lập, kiểm khả năng restore ở lab mà không làm lộ secret.

### 7.10. Điều kiện nghiệm thu tạo khóa

~~~text
Training keystore:
  keytool list shows expected alias, algorithm, validity
  public certificate fingerprint is recorded
  keystore file is not committed or shared publicly
  passwords do not appear in shell history/CI logs
  backup/restore exercise uses synthetic key only
  no Play Console production enrollment was performed
~~~

## 8. Ký Android Studio thủ công: thao tác và kiểm chứng

### 8.1. Khi nào dùng?

Phù hợp cho bài thực hành hoặc ứng dụng quy mô nhỏ, khi operator được phép truy cập signing keystore. Với đội phát hành lặp lại, nên tự động hóa trong CI có kiểm soát, tránh phụ thuộc thao tác máy cá nhân.

### 8.2. Quy trình UI tổng quát

1. Mở project đúng ứng dụng/variant trong Android Studio đã hỗ trợ toolchain.
2. Chọn **Build → Generate Signed Bundle / APK** (tên UI có thể thay theo version).
3. Chọn **Android App Bundle** để nộp Google Play hoặc **APK** cho kênh yêu cầu APK riêng.
4. Chọn module/variant hợp lệ.
5. Chỉ đường dẫn tới keystore, alias, nhập password trong giao diện **được tin cậy**.
6. Chọn build type/product flavor và mục tiêu output.
7. Với APK, xem các lựa chọn Signature Versions phù hợp minSdk/Android SDK docs.
8. Tạo artifact, kiểm certificate/version/package và lưu evidence.

Đừng gửi screenshot đang hiển thị đường dẫn bí mật hoặc password field; màn hình ký chỉ là UI cấu hình, **không phải bằng chứng APK/AAB cuối đã đúng cert**.

### 8.3. Điều Android Studio không tự giải quyết

- Không tự đăng ký upload cert với Play.
- Không đảm bảo AAB upload tương thích Play app signing config hiện có.
- Không tự bảo vệ backup/private keystore khỏi máy bị compromise.
- Không tạo release approval/audit trail theo tổ chức.
- Không kiểm backend OAuth/Firebase/API fingerprint.
- Không chứng minh APK cài trên người dùng được update-in-place.

### 8.4. Khi developer báo “mình có thể Generate Signed APK”

Hỏi **ký bằng alias nào, đúng keystore nào, applicationId/versionCode nào, cho kênh nào, định danh trên thiết bị có tương thích không?** Một output “signed” nhưng dùng debug certificate hoặc upload key không tương thích với installed APK vẫn có thể không dùng làm bản cập nhật.

### 8.5. Release build khác debug build

R8/minification, resource shrinking, manifest placeholders, BuildConfig constants, network endpoints và feature flags có thể khác. Một build release ký thành công nhưng crash khi mở vì reflection rules vẫn chưa đạt release gate. Test **signed release-like artifact**, không chỉ debug.

### 8.6. Bàn giao kết quả ký thủ công

Ghi artifact hash, package ID, variant, versionCode, certificate SHA-256 và nơi lưu có kiểm soát; **không kèm keystore/private key/password**. Nếu operator rời dự án, người thay phải biết cách ký lại theo quy trình custodian, không cần hỏi mật khẩu qua chat.

## 9. Gradle Kotlin DSL: cấu hình signing không chứa bí mật trong source

### 9.1. Nguyên tắc

Trong Android project, `android.signingConfigs` chỉ định nơi lấy key, alias và credentials để Gradle ký release variant. Thông tin **có thể commit** là cấu trúc build, tên biến môi trường, rules và documentation; thông tin **không được commit** là private keystore, mật khẩu, token của Play Console hoặc nội dung private signing key.

### 9.2. Phân biệt local development và release CI

Local debug phải build không cần production keystore. CI release được phép truy cập upload key khi job được phê duyệt; những job PR không tin cậy không nên được cung cấp secret. Nếu thiếu key trên CI release, pipeline phải **fail closed** chứ không tự chuyển sang debug signing.

### 9.3. Kotlin DSL minh họa có cờ release

~~~kotlin
// app/build.gradle.kts -- illustrative fragment.
// Plugin versions/config belong to the real project.
plugins {
    id("com.android.application")
    id("org.jetbrains.kotlin.android")
}

val releaseSigningRequested =
    providers.gradleProperty("releaseSigning").orNull == "true"

fun requiredSigningEnv(name: String): String {
    val value = providers.environmentVariable(name).orNull
    require(!value.isNullOrBlank()) {
        "Missing release signing configuration: $name"
    }
    return value
}

android {
    namespace = "com.example.fieldinspection"
    compileSdk = 35

    defaultConfig {
        applicationId = "com.example.fieldinspection"
        minSdk = 26
        targetSdk = 35
        versionCode = 1900
        versionName = "1.9.0"
    }

    signingConfigs {
        if (releaseSigningRequested) {
            create("uploadRelease") {
                storeFile = file(
                    requiredSigningEnv("FI_UPLOAD_KEYSTORE_PATH")
                )
                storePassword =
                    requiredSigningEnv("FI_UPLOAD_STORE_PASSWORD")
                keyAlias =
                    requiredSigningEnv("FI_UPLOAD_KEY_ALIAS")
                keyPassword =
                    requiredSigningEnv("FI_UPLOAD_KEY_PASSWORD")
            }
        }
    }

    buildTypes {
        getByName("release") {
            isMinifyEnabled = true
            if (releaseSigningRequested) {
                signingConfig =
                    signingConfigs.getByName("uploadRelease")
            }
        }
    }
}
~~~

Đây là **mẫu minh họa**, chưa build/QA với toolchain cụ thể. Hãy điều chỉnh theo Android Gradle Plugin, variant setup, plugin aliases và quy tắc CI thực. Khi không bật `releaseSigning`, release variant có thể được tạo **không có release signing** tùy cấu hình — pipeline **không được coi đó là artifact để publish**. Release job phải yêu cầu flag/credentials, kiểm artifact đã ký và không có fallback sang debug cert.

### 9.4. Câu lệnh build trong CI

~~~sh
# RUN ONLY in a trusted release job with secrets provisioned securely.
./gradlew :app:bundleRelease -PreleaseSigning=true
~~~

Lệnh build từ source không cung cấp mật khẩu trong argument. Pipeline truyền biến môi trường bằng hệ thống secret injection, có redaction và quyền giới hạn; **environment variables không tự an toàn tuyệt đối**, vì child processes/plugins cùng quyền có thể đọc chúng. Cần bảo vệ runner và không chạy build scripts không tin cậy trong job có secrets.

### 9.5. Không lưu `keystore.properties` trong Git

Một số hướng dẫn Android dùng local `keystore.properties` để chứa paths/passwords. Cách này có thể dùng trong môi trường bị kiểm soát với file **ngoài repo, không được backup vô tội vạ, không commit**, nhưng secret manager/CI injection thường phù hợp hơn cho tổ chức. `.gitignore` chỉ ngăn một số lần commit, không thay quyền file, vault, audit hoặc phục hồi khi đã lộ.

### 9.6. Hạn chế in secret trong lỗi

Code cấu hình nên báo **tên biến thiếu** như `FI_UPLOAD_KEY_ALIAS`, không in `storePassword`, `keyPassword` hoặc dump toàn `System.getenv()`. Nếu bật Gradle `--debug` hay build scan, review xem plugin có ghi sensitive properties/paths không.

### 9.7. Mật khẩu và đường dẫn có thể rò khi chạy

Với khóa file-based, Gradle/JVM cần truy cập key material để ký. Keystore path/password có thể bị lộ qua working dir, logs, artifact upload, process environment hoặc compromised runner. Đường dẫn không nhất thiết là secret mạnh, nhưng tiết lộ vị trí container có thể giúp kẻ tấn công; bảo vệ cả file và secret.

### 9.8. Không đổi alias tự động theo build number

Nếu mỗi lần build sinh `fi-upload-1900` bằng private key mới, Play có thể từ chối upload vì certificate không khớp đăng ký. Tách **key lifecycle** khỏi **app version lifecycle**; certificate rotation/reset phải theo thủ tục được phê duyệt, không là side effect của Gradle build.

### 9.9. Multiple flavors phải ánh xạ signer đúng

~~~text
development:
  applicationId = com.example.fieldinspection.dev
  signer = debug or dedicated nonproduction
staging:
  applicationId = com.example.fieldinspection.staging
  signer = test/release-like key approved for staging
production:
  applicationId = com.example.fieldinspection
  upload signer = registered Play upload key
~~~

Nếu staging và production dùng cùng package ID trên một device, khác signer sẽ gây update conflict. Tốt hơn có package ID riêng cho staging hoặc thiết kế testing track đúng Play signing model.

### 9.10. Kiểm Gradle signing thực

Không chỉ đọc `build.gradle.kts`. Kiểm artifact cuối: AAB/JAR signer certificate, APK certificate sau phân phối, package ID/versionCode và CI provenance. Build logic có thể bị variant overrides hoặc environment khác chi phối.

## 10. CI/CD: khóa ký đi qua đường nào?

### 10.1. Chuỗi quyền tối thiểu

~~~mermaid
flowchart TD
    A["Reviewed, protected branch + release tag"] --> B["Trusted release CI runner"]
    C["Approval / IAM / MFA"] --> D["Secret manager or HSM service"]
    D -->|Scoped, short-lived access| B
    B --> E["Gradle builds signed AAB"]
    E --> F["Verify cert + version + artifact hash"]
    F --> G["Controlled Play upload"]
    G --> H["Play App Signing distributed APK"]
    E --> I["Audit/provenance without secrets"]
    I --> J["Retention / revocation / incident process"]
~~~

Đây là mô hình logical. Một số hệ thống dùng **remote signing/HSM**, số khác mount file keystore được giải mã tạm trong job. Không khẳng định Gradle/AGP mặc định hỗ trợ mọi HSM/remote signer; cần plugin/provider phù hợp và chứng cứ.

### 10.2. Quản lý bí mật theo lớp

| Lớp | Kiểm soát |
| --- | --- |
| Source repo | Protected branches, code review, no keystore |
| CI identity | Workload identity/short-lived permissions |
| Signing container | Encrypted custody, least access, backup |
| Keystore credentials | Secret manager, redaction, rotation/review |
| Build runner | Isolated trusted job, clean workspace, patched tools |
| Artifact repository | Access controls, integrity hash, retention |
| Play Console | MFA, least-privilege release roles, audit |
| Recovery | Approved restore/reset, dual control when appropriate |

### 10.3. Không đưa secret vào pull request không tin cậy

Một PR từ fork hoặc branch chưa review có thể sửa Gradle script để in environment variables. CI phải thiết kế protected workflows nơi untrusted code **không được đọc signing credentials**; chạy tests/build unsigned cho PR, ký chỉ sau merge/approval vào trusted release ref.

### 10.4. Temporary keystore trên runner

Nếu cần giải mã file signing tại CI, dùng workspace riêng có quyền hạn phù hợp; dọn file tạm khi job kết thúc **theo phương thức runner hỗ trợ**. Xóa file logic không đảm bảo mọi block storage/backup đã xóa vĩnh viễn; vì vậy còn cần ephemeral runners, disk encryption, artifact allowlist và credential isolation.

### 10.5. Đừng upload cả workspace làm artifact

Một lệnh `archiveArtifacts '**/*'` có thể vô tình đóng gói keystore, `local.properties`, debug logs và secret files. Chỉ upload **allowlisted release outputs**: AAB/APK, mapping, native symbols, SBOM, test summary, provenance không nhạy cảm. Kiểm artifact scanner trước publish.

### 10.6. Tách signer và uploader

Người có quyền ký AAB không nhất thiết phải có quyền đổi signing configuration trong Play Console, và người có quyền upload không cần xem private key nếu CI thực hiện ký. Cơ chế phê duyệt hai người cho production release/keys giúp giảm rủi ro nội bộ và tài khoản bị chiếm.

### 10.7. Không nhúng khóa vào ứng dụng

File `.jks`/`.p12` là **build-time secret**, không được copy vào `src/main/assets`, `res/raw` hoặc package APK/AAB. Đừng nhầm việc Android app *trong runtime* dùng Android Keystore với việc *build* cần release keystore; private release key không có lý do nằm trong binary.

### 10.8. Build reproducibility và artifact hashes

Ghi toolchain, Gradle/AGP/JDK versions, resolved dependencies, commit, build variant và SHA-256 của AAB. Hai artifact từ cùng commit có thể khác nếu toolchain/dependency/signing config khác; hash chứng minh **artifact cụ thể**, không tự chứng minh quy trình build hoàn toàn reproducible.

### 10.9. Không để HSM trở thành single point of failure

Nếu công ty dùng HSM/remote signer, cần policy về key backup/HA, emergency access, quorum và monitoring, nhưng không biến key thành exportable chỉ để “khôi phục dễ hơn”. Khả năng phục hồi phải đáp ứng threat model và operational SLO.

### 10.10. Runbook khi CI ký thất bại

~~~text
Detect: signing task failed or certificate mismatch.
Do not: print passwords, copy private keystore to ticket,
        bypass by signing with debug key.
Check (read-only): expected alias, provider/store type,
                  mounted secret path, key permission,
                  CI identity, cert fingerprint.
If secrets missing: fail release gate and contact custodian.
If cert changed: investigate unauthorized rotation/reset.
After correction: rebuild and verify the exact artifact.
~~~

## 11. APK Signature Schemes v1, v2, v3, v3.1 và v4

### 11.1. Tại sao có nhiều scheme?

Android phát triển từ JAR-based signing sang ký cấu trúc APK đầy đủ hơn, hỗ trợ key rotation và tối ưu incremental installation. **Scheme không phải versionCode của app**, cũng không phải “version của Java Keystore”.

### 11.2. Bảng phân biệt

| Scheme | Đặc trưng | Phiên Android có hỗ trợ cơ bản |
| --- | --- | --- |
| **v1 (JAR)** | Ký các entry theo cơ chế JAR, dùng cho Android cũ | Các phiên Android đầu |
| **v2** | APK Signing Block bảo vệ cấu trúc/contents APK tốt hơn v1 | Android 7.0+ (API 24+) |
| **v3** | Phát triển v2 với metadata/key rotation lineage | Android 9+ (API 28+) |
| **v3.1** | Hỗ trợ target theo SDK cho key rotation | Android 13+ (API 33+) |
| **v4** | Sidecar `.idsig` phục vụ incremental install, dùng cùng v2/v3 | Android 11+ (API 30+) khi hỗ trợ |

**v4 không thay chữ ký install truyền thống v2/v3**; nó phục vụ cách cài incremental và có yêu cầu đối chiếu APK tương ứng. Không coi “v4 cao hơn nên xóa v2/v3” là tối ưu bảo mật.

### 11.3. v1: hạn chế của JAR signing

v1 ký nội dung các ZIP entries nhưng không bảo vệ mọi metadata cấu trúc ZIP như các scheme mới hơn. Android OS cũ cần v1; ứng dụng có `minSdk=26` không cần hỗ trợ API trước 24, nên phiên toolchain thường có thể chọn scheme tương thích theo minimum OS. Tuy nhiên **không ép tắt v1 tùy tiện** khi build thực tế có distribution requirements khác.

### 11.4. v2 và v3: sửa APK sau ký là hỏng

Khi ký v2/v3, nội dung được xác thực toàn vẹn qua cấu trúc chữ ký APK. Nếu một tool chèn file, chỉnh manifest, zipalign lại hoặc thay ZIP metadata sau signing, chữ ký có thể invalid. **Zipalign trước khi ký bằng apksigner; không sửa artifact sau signing**. Nếu Gradle/AGP ký tự động, đừng chạy một bước hậu xử lý APK không hiểu signing order.

### 11.5. v3 rotation proof

v3 chứa thông tin signing lineage cho key rotation; không đơn giản “ký lại bằng private key mới là mọi thiết bị tự tin”. Hệ điều hành và kiểu phân phối quyết định nhận signer mới theo policy/SDK level. Với thiết bị Android 12 trở xuống, key rotation có các caveats và không được giả hoạt động giống Android 13+.

### 11.6. v3.1 và SDK-targeted rotation

v3.1 giúp các bản Android mới dùng signer đã rotate trong khi bản cũ có thể tiếp tục dùng signer ban đầu theo kế hoạch. **Cụ thể block và mức API phải được xác minh theo công cụ/lineage**. Đừng tự lập chuỗi signer cho production bằng một lệnh không qua review.

### 11.7. v4 sidecar không phải file keystore

File `app.apk.idsig` chứa thông tin v4 để hỗ trợ incremental installation; nó **không chứa release private key** và không biến APK unsigned thành signed. Nếu upload APK lên cửa hàng, scheme/sidecar support tùy kênh; test installer cụ thể.

### 11.8. Đừng đặt scheme theo cảm tính “mới hơn là đủ”

Khi ký APK, `apksigner`/AGP có thể chọn scheme theo min/max SDK/toolchain và options. Cần xác minh ký trên **toàn bộ Android versions app thực sự hỗ trợ**. Vấn đề signer rotation là trường hợp cần matrix đặc biệt theo OS, không chỉ chọn checkbox mới nhất.

### 11.9. Các phương án hỗ trợ key rotation phụ thuộc kênh

**Google Play App Signing** có quy trình upgrade app signing key do Play vận hành; **tự quản APK** có cách quản lý `apksigner rotate`/lineage và tương thích thiết bị riêng. Không coi quy trình reset upload key là thay thế lineage của APK tự phân phối.

### 11.10. Bản tóm tắt

~~~text
v1: older Android JAR verification path
v2: stronger APK block verification on Android 7+
v3: signer rotation proof on Android 9+
v3.1: rotation targeting newer OS versions (Android 13+)
v4: supplemental incremental installation signature sidecar

Release gate:
  Actual artifact verifies on min/target Android OS matrix,
  with expected signer identity and update continuity.
~~~

## 12. Dùng đúng công cụ: `keytool`, `apksigner`, `jarsigner`, `bundletool`

### 12.1. Vai trò ngắn gọn

| Công cụ | Công việc chính | Không nên dùng để làm gì |
| --- | --- | --- |
| `keytool` | Tạo/list/export keys/certificates trong Java keystore | Coi fingerprint là private key |
| `apksigner` | Ký, verify APK và quản lý một số signing lineage operations | Giả nó ký AAB như APK |
| `jarsigner` | JAR signing/verification, liên quan định dạng bundle JAR | Thay thế v2/v3 APK signing mặc định |
| `bundletool` | Validate AAB, tạo APK set cho testing/phân phối theo cấu hình | Tự bảo đảm certificate Play-installed giống local |
| Gradle/AGP | Build/sign variants dựa signingConfigs | Thay IAM/approval/backup |
| Play Console | Upload auth, app-signing keys, release tracks | Thay tests, privacy/security controls |

### 12.2. `apksigner verify`

~~~sh
# Only inspect a test/release APK you are authorized to access.
apksigner verify --verbose --print-certs app-release.apk
~~~

Kiểm exit status cùng fields về signer certificates và scheme verification. `apksigner` có trong Android SDK Build Tools, yêu cầu toolchain phù hợp. Với minSdk cụ thể:

~~~sh
apksigner verify --verbose --print-certs \
  --min-sdk-version 26 app-release.apk
~~~

Đây là kiểm chữ ký cho API minimum đưa vào; release QA vẫn cần **cài thử** trên thiết bị/OS được hỗ trợ. Không dùng fingerprint output để suy ai đang sở hữu private key.

### 12.3. `apksigner sign` trên APK lab

~~~sh
# TRAINING ONLY: tool may prompt for passwords.
# Sign after zipalign; do not modify APK afterward.
apksigner sign \
  --ks fieldinspection-upload-training.p12 \
  --ks-type PKCS12 \
  --ks-key-alias fi-upload-training-01 \
  --out app-training-signed.apk \
  app-training-aligned-unsigned.apk

apksigner verify --verbose --print-certs app-training-signed.apk
~~~

Nếu file đầu vào đã ký bởi Gradle, **không tự ký lại lần hai** khi không biết lý do. Khi sign một APK, đảm bảo alias/keystore và scheme phù hợp OS; với AAB dùng quy trình Gradle/JAR signing của bundle.

### 12.4. Thứ tự `zipalign`

~~~text
Unsigned APK
   -> zipalign (if manually managing that stage)
   -> apksigner sign
   -> apksigner verify
   -> install/update test
~~~

Nếu sử dụng Android Gradle Plugin chuẩn, packaging/alignment/signing thường đã được orchestrated; **không chạy zipalign sau ký** vì thay bytes có thể làm signature fail.

### 12.5. `bundletool validate`

~~~sh
bundletool validate --bundle=app-release.aab
~~~

Validation kiểm cấu trúc bundle, không thay bằng chứng upload certificate/Play app signing identity, không xác nhận backend credentials hoặc update-in-place. Với `bundletool build-apks` tự tạo APKs có thể dùng signer nội bộ để thử; certificate local không nhất thiết bằng certificate Play phát hành.

### 12.6. `jarsigner` với bundles

Android App Bundle sử dụng cơ chế ký dựa trên JAR signatures để xác thực artifact upload; Gradle/Android Studio thường thực hiện tự động. Không dùng `jarsigner` để “bổ sung v2/v3 cho AAB” — các scheme APK áp dụng cho APK cài trên thiết bị.

### 12.7. Kiểm package/version độc lập

~~~sh
# Actual tool path/availability depends on Android SDK.
aapt dump badging app-release.apk
~~~

`aapt`/`aapt2` và bundle metadata tools giúp xác nhận `package`/`versionCode`/minSdk nhưng **không thay `apksigner verify`**. Đối chiếu signed artifact mà pipeline đã phát hành, không chỉ `build.gradle.kts` source.

### 12.8. Không lẫn check hash và check signer

SHA-256 hash của toàn artifact giúp xác nhận file A trên CI giống file được upload/lưu kho. SHA-256 fingerprint của **certificate** xác nhận signer identity. Hai giá trị khác vai trò và không thể dùng thay cho nhau.

### 12.9. Các bước kiểm chữ ký tối thiểu

1. Kiểm build/variant/package/version.
2. Kiểm signing config kết thúc đúng alias/certificate.
3. Kiểm AAB upload cert theo Google Play đã đăng ký.
4. Kiểm APK distributed cert theo Play app signing cert.
5. Kiểm `apksigner verify` trên APK cần cài.
6. Cài version cũ và **update in-place** bằng kênh đúng.
7. Kiểm dữ liệu người dùng không mất và core flow hoạt động.

### 12.10. Bản địa hóa lệnh

Lệnh Unix nhiều dòng dùng `\`; trên Windows PowerShell dùng một dòng hoặc continuation tương ứng. Không ghi password vào command line để dễ copy/paste. Các command trong bài chỉ là **mẫu để thực hành trên môi trường được phép** và không được thực thi trong quá trình viết bài này.

## 13. Xác minh chữ ký trên artifact và bản cài thực

### 13.1. Ba tầng chứng cứ

**Tầng 1 — cấu hình:** Gradle/Android Studio nói release variant có signingConfig nào. **Tầng 2 — artifact:** kiểm AAB/APK thực sự có cert/scheme đúng. **Tầng 3 — thiết bị và kênh:** bản Play/MDM cài đúng signer, update từ version cũ được chấp nhận và dữ liệu ứng dụng còn nguyên. Tầng 1 không tự chứng minh tầng 2/3.

### 13.2. Test fresh install

Trên device sạch với OS được hỗ trợ: tải APK/bản từ đúng track, cài, mở ứng dụng, kiểm versionCode/package, login bằng tài khoản test và thao tác core. Fresh install chỉ chứng minh **cài mới**, không kiểm signer continuity đối với người dùng đang có bản cũ.

### 13.3. Test update-in-place

1. Cài bản phát hành 1.8.0 từ **kênh thực sự hỗ trợ update** (Play hoặc APK tự ký tương thích).
2. Tạo 1.000 records synthetic và 200 `PENDING_SYNC`, đăng nhập U7.
3. Cập nhật **đè lên** bằng 1.9.0 qua cùng kênh hoặc kênh đã chứng minh compatible.
4. Xác minh Package Installer không từ chối signer, app data không bị xóa.
5. Mở Room DB schema v3→v4 theo migration nếu có, kiểm phiếu INSP-0204 revision 7, 120 kPa.
6. Thử local save, process death/relaunch, account isolation và sync idempotent.

Nếu ai đó gỡ app trước bước 3, bài test thành fresh install và **không còn chứng minh update continuity**.

### 13.4. Failure `INSTALL_FAILED_UPDATE_INCOMPATIBLE`

Thông báo Android cụ thể có thể khác theo OS/installer, nhưng bản chất thường là signer/package compatibility conflict. Kiểm `applicationId`, installed signer, candidate signer, signing lineage/rotation và nguồn phân phối. Không tự động yêu cầu người dùng xóa app để “thử lại”.

### 13.5. Failure versionCode

Ngay cả khi chữ ký hợp lệ, package installer/store có thể từ chối bản có versionCode không cao hơn theo update rules. Debug/test dùng install options có thể khác; **không dùng khả năng bypass trên lab để suy production sẽ cập nhật được**. Kế hoạch phải giữ versionCode monotonic đúng kênh.

### 13.6. Signing verification và asset authenticity

Một artifact có cert đúng vẫn có thể chứa bản build sai flavor hoặc backend URL không phù hợp. Kiểm merged manifest, app ID, versionCode, network endpoint config/feature flags và binary provenance; chữ ký chỉ xác minh ai đã ký bytes nào, không chứng minh bytes đúng mong muốn.

### 13.7. Ký lại APK do Play phân phối là thay đổi identity

Nếu tải một APK do Play ký rồi tự re-sign bằng upload key, bạn **không còn artifact giống Play-installed**; certificate on-device có thể khác và update fail. Không thực hiện re-sign khi cần điều tra chữ ký đã phân phối; giữ nguyên artifact và hash.

### 13.8. Test OS theo signing scheme

Với `minSdk=26`, thiết bị API 26 hỗ trợ v2, nhưng không hiểu v3/v3.1; Android API 28+ hỗ trợ v3; API 33+ có v3.1. Test install/update theo OS, nhất là sau key rotation. Không mặc định “v3.1 pass trên API 35” chứng minh thiết bị API 26 sẽ cập nhật khi đổi signer.

### 13.9. Mẫu hồ sơ artifact

~~~yaml
buildId: "android-fi-1900-training"
sourceRevision: "RECORD_ACTUAL_COMMIT"
packageId: "com.example.fieldinspection"
versionCode: 1900
artifactType: "AAB_OR_APK"
artifactSha256: "COMPUTE_ACTUAL_HASH"
localUploadCertificateSha256: "VERIFY_CERT"
playAppSigningCertificateSha256: "VERIFY_PLAY_CONSOLE"
installedSignerSha256: "VERIFY_DEVICE_ARTIFACT"
minSdk: 26
apiLevelTested: ["26", "34", "35"]
upgradeFromVersionCode: 1800
result: "NOT_RUN"
~~~

Chỉ điền PASS hoặc fingerprints khi đã kiểm trên artifact/thiết bị thật.

## 14. Firebase, Google APIs, OAuth và Android App Links

### 14.1. Vì sao ký thành công mà tích hợp API lại lỗi?

Nhiều dịch vụ dùng **package name + signing certificate fingerprint** để giới hạn Android client. Khi debug app, local APK, Play-installed app có các certificate khác nhau, việc đăng ký một fingerprint không đúng variant có thể khiến Google Sign-In, Maps SDK, OAuth hoặc các services khác từ chối gọi dù APK được Android chấp nhận cài.

### 14.2. Các fingerprint cần đối chiếu

~~~text
Environment      Installed signer
------------------------------------------------
Local debug      Debug certificate
Play production  Play app signing certificate
Direct APK       Private release key certificate used to sign APK
Play upload      Upload certificate verifies artifact uploaded to Play
~~~

Không mặc định Firebase/Google Maps luôn dùng cùng configuration fields. Xem tài liệu provider hiện hành và cập nhật theo loại SHA-1/SHA-256 mà dịch vụ cụ thể yêu cầu.

### 14.3. `signingReport`

~~~sh
./gradlew :app:signingReport
~~~

Task có thể hiển thị fingerprint cho build variants mà Gradle biết. **Release upload cert** lấy từ local/CI khác **Play app signing cert** nếu Play quản key riêng. Khi phát hiện khác nhau, phải đăng ký đúng cert sử dụng cho môi trường, không sửa signing key chỉ để “cho fingerprint khớp debug”.

### 14.4. Android App Links

File Digital Asset Links `/.well-known/assetlinks.json` trên domain web thường liệt kê package name và **SHA-256 fingerprint của certificate dùng cho app đã cài**, giúp Android xác minh liên kết. Khi Play app signing cert khác upload cert, cần dùng fingerprint đúng danh tính phân phối.

~~~json
[
  {
    "relation": ["delegate_permission/common.handle_all_urls"],
    "target": {
      "namespace": "android_app",
      "package_name": "com.example.fieldinspection",
      "sha256_cert_fingerprints": [
        "REPLACE_WITH_REAL_PLAY_APP_SIGNING_CERT_SHA256"
      ]
    }
  }
]
~~~

Giá trị placeholder không phải fingerprint hợp lệ để triển khai. Với multiple signing certificates/rotation, domain-owner phải cập nhật mapping theo supported behavior. Kiểm HTTPS accessibility, content-type và đúng host/app links configuration.

### 14.5. Debug certificate không thay release certificate

Đăng ký debug fingerprint chỉ để test không chứng minh release login/map works. Nên có staging Google Cloud/Firebase projects và API keys giới hạn theo environment, không dùng rộng rãi production key trên debug builds.

### 14.6. Key rotation có thể ảnh hưởng trust giữa app và domain

Sau upgrade app signing key, các dịch vụ vẫn chấp nhận fingerprint cũ hoặc cần thêm fingerprint mới tùy policy. Không xóa ngay fingerprint cũ nếu Play còn ký APK bằng key cũ cho Android phiên bản thấp; cần kiểm device cohorts và allowed certificates.

### 14.7. Test ba tầng

1. Kiểm manifest/package đúng.
2. Kiểm fingerprint của **đúng installed artifact** và provider config.
3. Thực hiện login/Maps/App Links trên thiết bị qua kênh phát hành thực.

Một screenshot “SHA-256 của upload.jks” chỉ đạt bước 2 cho **upload certificate**, không thay bước 3.

### 14.8. Không đưa API credential vào keystore signing

Signing private key dành cho xác thực artifact; API tokens/refresh tokens là bí mật runtime khác. Không dùng chữ ký APK như cách “mã hóa” một API key hardcode trong app. Server phải tự kiểm authentication/authorization.

## 15. Debug, staging, production và product flavors

### 15.1. Tại sao cần ranh giới?

Một nhóm dev có thể cần cài đồng thời dev, staging và production trên một máy. Nếu cả ba dùng `com.example.fieldinspection` nhưng debug/release certificates khác, chúng thường xung đột update. Dùng `applicationIdSuffix` hoặc package ID riêng cho nonproduction giúp cài cạnh nhau nhưng phải cập nhật OAuth/App Links/backend env tương ứng.

### 15.2. Ví dụ Kotlin DSL chọn package riêng

~~~kotlin
android {
    defaultConfig {
        applicationId = "com.example.fieldinspection"
    }
    buildTypes {
        getByName("debug") {
            applicationIdSuffix = ".debug"
        }
        getByName("release") {
            // Production uses its approved signing configuration.
        }
    }
}
~~~

Fragment này cần ghép vào project thật và build config trước đó, không phải một module độc lập. Debug certificate mặc định do Android SDK/Android Studio hỗ trợ, không dùng làm production signer.

### 15.3. Debug keystore của IDE

Debug keystore thường tự tạo trong user profile. Nó có thể đổi khi người dùng xóa máy/bản cài lại Android Studio, không thích hợp làm certificate cần liên tục trong nhiều năm cho người dùng production. Không sao chép debug keystore của mọi máy vào một secret store production chỉ vì “đã test được”.

### 15.4. Staging ký bằng production upload key?

Về mặt kỹ thuật có thể có pipeline ký các variants, nhưng bảo mật cần **giảm quyền cho staging/dev**. Nếu staging có package khác, nên dùng nonproduction key và provider configs riêng; chỉ job release đáng tin mới cần production upload key. Kiểm constraints của Play testing track cho app production nếu test bằng chính app ID.

### 15.5. Cẩn trọng `applicationIdSuffix`

Suffix thay package ID đã cài, nên `com.example.fieldinspection.debug` **không phải** bản cập nhật của `com.example.fieldinspection`. Không dùng debug variant để “test upgrade-in-place production” rồi kết luận dữ liệu production được giữ; cần dùng đúng package/signer trong môi trường test có thể kiểm soát.

### 15.6. Library modules và app signing

Android library AAR không tương đương APK cài được và không dùng signing identity như ứng dụng độc lập; khi app module đóng gói dependencies, artifact cuối là đối tượng cần kiểm chữ ký. Dynamic feature modules trong AAB phải tuân theo delivery/signing model của ứng dụng.

### 15.7. Multiple applications cùng team

Đừng mặc định dùng một release key cho toàn bộ apps. Nếu có yêu cầu tin cậy liên ứng dụng, xem signature permissions và Android framework behavior; quyết định key sharing/custody theo security architecture. Dùng một key cho nhiều app làm tăng blast radius khi lộ.

### 15.8. CI guards cho variant

~~~text
IF release track is production:
  applicationId must equal com.example.fieldinspection
  versionCode must satisfy distribution/update policy
  AAB signer must equal registered Play upload cert
  artifact must be release, not debug/development flavor
  Play-installed APK must use expected app signing cert
  signing key must not be present in packaged assets/logs
ELSE:
  no production signing credentials in untrusted jobs
~~~

### 15.9. Không trộn môi trường runtime

Release ký đúng nhưng endpoint staging vẫn được cấu hình trong production là lỗi phát hành. Kiểm backend base URL, OAuth client, FCM/APNs? APNs dành iOS; Android tương ứng Firebase project/FCM configuration, feature flags và privacy data. Signing là **một gate**, không là toàn bộ release review.

## 16. Đăng ký và sử dụng certificate trong phân phối đa cửa hàng

### 16.1. Quyết định sớm quan trọng hơn sửa về sau

Nếu doanh nghiệp muốn cùng `applicationId` cài qua Google Play, một cửa hàng OEM và MDM, phải xác định **chữ ký nào sẽ xuất hiện trên thiết bị** ở từng đường và user có cần chuyển kênh cập nhật không. Kế hoạch phải tính trước app signing key của Play có được doanh nghiệp nắm để dùng ngoài Play hay không.

### 16.2. Google-generated app signing key

Nếu Google sinh và giữ private app signing key, nhà phát triển thường **không thể tải key đó về để ký APK ở cửa hàng khác**. Một APK tự ký bằng upload key có thể không thay thế bản Play-installed. Khi multi-store update compatibility là yêu cầu cốt lõi, nghiên cứu lựa chọn **developer-supplied signing key** trước enrollment.

### 16.3. Cùng signing key nhiều stores cũng có rủi ro

Nếu một private app signing key được đưa vào hai pipeline vendor khác nhau, số nơi có thể truy cập khóa tăng. Cân nhắc remote signer, access policy và kiểm chuỗi update; không truyền `.jks` qua email cho từng đối tác.

### 16.4. Hai signer khác nhau thì có chuyển kênh được không?

Không hứa “chỉ cần copy APK vào máy”. Android check signer continuity theo OS/lineage; nếu không compatible, cài đè có thể fail. Người dùng uninstall rồi cài lại có thể mất local drafts. Nếu cần migration giữa stores, phải có **thiết kế data export/sync/recovery được QA và sự đồng ý của user**.

### 16.5. MDM/enterprise và bản offline

Thiết bị doanh nghiệp có thể ở mạng cô lập lâu ngày. Nếu app được cập nhật bằng APK trực tiếp, key continuity càng quan trọng vì store không có Play App Signing làm hộ. Có backup/key recovery policy và test installation/update trên đúng OS, đặc biệt khi token/session hết hạn và 200 pending records.

### 16.6. Tài liệu cho từng kênh

| Kênh | Upload signer | Installed signer | Nơi kiểm |
| --- | --- | --- | --- |
| Google Play | Play upload key | Play app signing key | Play Console + device |
| Direct APK | Khóa do developer quản | Cùng khóa đã ký APK | `apksigner` + device |
| OEM store | Theo policy của store | Theo signing/delivery của store | Store docs + device |
| MDM | Theo doanh nghiệp | APK signer được triển khai | MDM logs + device |

Không tự áp giả định từ Google Play sang mọi cửa hàng OEM; đối chiếu hợp đồng, chứng chỉ và update policy cụ thể.

### 16.7. Hành vi khi đổi installer

Version installed, signature, app data permissions, managed profiles, backup/restore và installer restrictions có thể tác động. Test cross-channel path **trước khi** công bố hỗ trợ; không chỉ test hai fresh installs.

### 16.8. Quy tắc chọn key theo app

Một cây quyết định mẫu:

~~~text
Google Play only?
  -> prefer separate upload key and Play-managed app signing.
Multiple stores with seamless updates required?
  -> plan same installed signing identity and safe key custody
     before Play enrollment; verify current Play options.
Direct/MDM only?
  -> self-managed release signing with robust backup/recovery.
Already published with another signer?
  -> investigate supported key upgrade/lineage/data migration;
     do not simply replace keystore.
~~~

## 17. Mất hoặc lộ **upload key**: xử lý đúng đường

### 17.1. Mất upload key không luôn là mất khả năng phát hành

Với ứng dụng dùng **Play App Signing và upload key riêng**, có thể tạo key mới và yêu cầu **upload key reset** trong Play Console theo quy trình xác minh account. App signing key dùng ký APK giao người dùng **không đổi chỉ vì upload key reset**. Đây là khác biệt cốt lõi với mất private app signing key của mô hình tự ký.

### 17.2. Phân biệt ba tình huống

| Sự cố | Hệ quả chính | Đường xử lý |
| --- | --- | --- |
| Mất password của upload keystore | CI không dùng key | Kiểm approved backup/recovery, có thể reset upload key qua Play |
| Mất file private upload key | Không ký AAB theo cert cũ | Tạo key mới, request reset, verify |
| Nghi upload private key bị lộ | Attacker có thể ký artifact upload; phụ thuộc quyền Play Console | Security incident, revoke/reset, IAM/audit |

Nếu upload key **cũng là app signing key** ở một cấu hình cũ/không tách, đánh giá khác, không áp bảng reset một cách máy móc.

### 17.3. Các bước khái quát

1. Security/Release xác minh app đang enrolled Play App Signing, upload/app signing cert tách hay không.
2. Phân loại mất hay compromise, khóa quyền release bất thường và giữ bằng chứng phù hợp.
3. Tạo **upload key mới** trong môi trường custody được phê duyệt.
4. Export **public certificate** của key mới.
5. Người có quyền tiến hành request **reset upload key** theo Play Console instructions.
6. Chờ hiệu lực/confirmation của reset; không tự đoán đã xong.
7. Cập nhật CI secret references, thu hồi key cũ và quyền không cần thiết.
8. Ký AAB test bằng key mới, kiểm Play chấp nhận trên track phù hợp.
9. Kiểm bản cài Play vẫn ký bằng **app signing certificate đúng** và cập nhật 1.8.0→1.9.0 không mất data.
10. Audit/incident record và cập nhật runbook/custodian/backup.

### 17.4. Đừng ký lại APK installed bằng upload key mới

Upload reset giúp **đưa artifact mới lên Play**, không thay đổi app signing identity trên thiết bị. Một APK tự tạo ký bằng upload key mới thường vẫn **không** cập nhật Play-installed app nếu signer khác. Test qua distribution path thực.

### 17.5. Ngăn người mất quyền tiếp tục phát hành

Nếu nhân viên rời nhóm, chỉ rotate password keystore có thể không đủ nếu họ có bản copy private key. Phải xem IAM/Play Console roles, CI tokens, approved backups và khả năng key reset/custody theo threat model. Không nhầm revoke tài khoản Console với đã làm private key cũ biến mất.

### 17.6. Trạng thái incident cần chính xác

~~~text
UPLOAD_KEY_LOST
UPLOAD_KEY_RESET_REQUESTED
UPLOAD_KEY_RESET_CONFIRMED
CI_UPDATED
TEST_AAB_ACCEPTED
PLAY_INSTALLED_UPDATE_VERIFIED
INCIDENT_CLOSED
~~~

Không viết “fixed” ở bước REQUESTED khi Play chưa xác nhận hoặc CI chưa có artifact mới được chấp nhận.

## 18. Nâng hoặc thay **app signing key**: khác hoàn toàn upload reset

### 18.1. Tại sao đây là thay đổi nhạy cảm?

App signing certificate là danh tính được Android dùng khi cập nhật app. Nếu đổi private signing key mà không có cơ chế rotation/trust được OS/channels hỗ trợ, user có thể mất khả năng cài đè. Vì vậy app signing key **không phải biến cấu hình có thể đổi hằng sprint**.

### 18.2. Play App Signing key upgrade

Google Play hỗ trợ quy trình **app signing key upgrade** trên Play Console khi phù hợp, ví dụ muốn khóa mạnh hơn hoặc xử lý rủi ro key cũ. Theo tài liệu chính thức, với luồng nâng này Play có thể dùng **khóa mới cho cài đặt/cập nhật Android 13+**, trong khi khóa cũ tiếp tục được sử dụng cho các OS cũ hơn. Điều kiện/chi tiết có thể thay đổi theo app, khóa và chính sách; **không tự suy Android 9+ đều dùng khóa mới chỉ vì v3 tồn tại**.

### 18.3. v3/v3.1 và signing lineage

APK Signature Scheme v3 có proof-of-rotation, v3.1 cải thiện rotation targeting các phiên OS mới. Với APK tự ký, `apksigner rotate` và lineage có quy tắc/compatibility riêng; một nhóm OS có thể không hiểu hoặc không coi signer mới tương thích cho mọi quyền. Phải thử **Android API thấp nhất mà app hỗ trợ**, các mốc 28, 32/33 và các kênh phân phối thực.

### 18.4. Signature-based integrations

Nâng app signing key có thể ảnh hưởng:

- Android App Links `assetlinks.json`.
- Google APIs/Firebase/OAuth credentials.
- Signature permissions và ứng dụng liên quan.
- Cross-store/MDM updates.
- Đối tác dùng certificate pinning riêng.
- Debugging/forensics và ký binary cũ để so sánh.

Không xóa tin cậy đối với certificate cũ trước khi biết cohorts nào vẫn nhận app được ký bằng khóa cũ.

### 18.5. Không trộn với upload key reset

**Reset upload key** đổi credential để Google Play xác minh người nộp; **upgrade app signing key** thay đổi signer của APK giao đến user (có thể khác theo OS). Nói “đã đổi khóa ký app” chỉ vì upload key reset là sai về mặt kỹ thuật.

### 18.6. Nếu tự quản release APK

Mất private signing key của app tự phân phối có thể ngăn phát bản cập nhật tiếp theo cho người đã cài, nếu không có backup/rotation strategy được hỗ trợ từ trước. Không khẳng định “Play Console sẽ reset giúp” cho APK không qua Play App Signing.

### 18.7. Tập OS test tối thiểu

~~~text
If minSdk=26:
  API 26: update continuity on legacy supported OS.
  API 28: v3 behavior where applicable.
  API 32: pre-Android 13 rotation path.
  API 33+: v3.1 / Play new-signer path.
Plus:
  direct store/MDM path if supported,
  signature-permission and API fingerprint integration.
~~~

Thêm các OS/OEM/ABI theo phân phối thực. Với Play key upgrade, không tự tạo local APK giả lập signing behavior của Play để coi là chứng cứ Play distribution.

### 18.8. Chỉ nâng khi có threat model và sự phê duyệt

Một quy trình key upgrade cần trigger hợp lý, Play/OS compatibility research, backup và incident owner, kế hoạch test, release window, communication và fail-safe. Đừng tự động rotate production app signing key mỗi lần đổi Gradle/target SDK.

## 19. Threat model: ai có thể chiếm chữ ký hoặc phá luồng phát hành?

### 19.1. Tài sản cần bảo vệ

Không chỉ private `.p12`: Play Console quyền release, CI signing credentials, app signing key custody, keystore backups, release branch, artifact repository, versionCode, signing lineage files và provider certificate mappings đều có thể ảnh hưởng việc cập nhật an toàn.

### 19.2. Mô hình STRIDE giản lược

| Nguy cơ | Ví dụ | Kiểm soát |
| --- | --- | --- |
| Spoofing | Attacker dùng stolen upload key và Play credentials | MFA, IAM, separate keys, approval |
| Tampering | Thay APK/AAB sau build/sign | Signature verification + hash provenance |
| Repudiation | Không biết ai đã upload release | Audit, protected tags, approvers |
| Information disclosure | `upload.p12` bị đưa vào CI artifacts | Allowlist, isolation, encrypted custody |
| Denial of service | Xóa bản sao key duy nhất | Secure backup/recovery, owner |
| Elevation of privilege | PR build script đọc secret môi trường | Trusted workflows, no secrets for untrusted code |

Một signing key bị lộ không tự nghĩa mọi user ngay lập tức bị thay APK; cần **đường phân phối/cài đặt**. Nhưng đây vẫn là high-impact credential vì có thể được lạm dụng qua kênh có quyền hoặc cơ chế sideload.

### 19.3. Đường tấn công qua laptop

Developer download keystore production về máy cá nhân, sao lưu đồng bộ vào cloud drive, screenshot mật khẩu vào ticket hoặc malware đọc file. Khắc phục: release signing chỉ trên môi trường tin cậy, tách production custody, MFA và không để private key trong thư mục dự án.

### 19.4. Đường tấn công qua CI

Một build plugin/Gradle script thay đổi trong pull request có thể chạy code và đọc env secret. Yêu cầu protected branch/tag, approvals, trusted runner, secret scope và log/artifact scanning. Không trao credentials cho untrusted PR workflows.

### 19.5. Đường tấn công qua kho artifact

Nếu CI tự zip workspace và upload, private keystore mount tạm có thể bị đưa vào artifact, dù Git chưa từng chứa nó. Chỉ cho phép AAB/APK, mapping, symbols, SBOM và report được review; không upload env dumps hoặc secret files.

### 19.6. Đường tấn công qua Play Console

Chiếm tài khoản có quyền release/key operations nguy hiểm ngay cả khi không cầm private app signing key. Bảo vệ MFA, least-privilege, theo dõi audit, thu hồi quyền người rời nhóm, tách uploader/release approver khi áp dụng.

### 19.7. Đường tấn công qua backup

Một backup `.jks` nằm trên USB không mã hóa hoặc file zip “đặt mật khẩu yếu” không là custody đáng tin. Mô hình tốt có encrypted backup với quyền/approval, kiểm restore định kỳ trên test environment, key metadata và audit.

### 19.8. Đường tấn công qua certificate pinning sai

Nếu backend hoặc SDK chỉ cho phép fingerprint của upload certificate nhưng APK thực cài từ Play dùng app signing certificate, người dùng bị từ chối; developer có thể “fix” bằng tắt identity checks. Đúng hơn là **đăng ký certificate được phân phối** và kiểm trust boundary, không bỏ bảo mật.

### 19.9. Đường tấn công qua nhật ký

`gradle --debug`, shell `set -x`, exception messages và CI logs có thể lộ password/paths. Nếu có bằng chứng key/password bị lộ, không chỉ xóa dòng log và đóng ticket: phải đánh giá quyền truy cập, retention, reset/rotation và artifact exposure.

### 19.10. Khóa app signing không thay server authorization

Ngay cả APK hợp lệ được Play ký, client có thể bị instrumented/hooked hoặc user có thể chạy trên thiết bị bị compromise. Backend phải kiểm issuer/audience, scopes, account ownership và session revocation; không cấp quyền xem phiếu U8 chỉ dựa package/cert fingerprint hoặc cờ “isOfficialApp”.

## 20. Bảo vệ keystore trên máy phát triển và trong tổ chức

### 20.1. Phân loại secret theo độ nhạy

| Đối tượng | Mức bảo vệ gợi ý |
| --- | --- |
| Private app signing key | Rất cao, custody lâu dài, recovery riêng |
| Private Play upload key | Cao, chỉ trusted release pipeline |
| Keystore password/entry password | Cao, secret manager |
| Play Console API credentials | Cao, scoped upload permissions |
| Signing lineage private operations | Rất cao, review và approved storage |
| Public certificate/fingerprint | Không phải secret, nhưng bảo đảm integrity |
| VersionCode/package | Công khai, cần integrity/approval |

Độ nhạy có thể khác theo doanh nghiệp, nhưng **public certificate không được xử lý như private key**, và ngược lại private key không được copy vào tài liệu chỉ vì “certificate là public”.

### 20.2. Encryption at rest chưa đủ

Keystore file được bảo vệ bằng password giúp giảm rủi ro nếu bị lấy file, nhưng password yếu/bị đặt cùng thư mục hoặc malware cùng user có thể lấy cả hai. Dùng disk encryption, file ACL, secret manager và kiểm đường truy cập, cộng với isolation cho runner.

### 20.3. Phân quyền least privilege

Developer có thể được build/debug không ký production. Release owner có quyền trigger ký nhưng không cần xem raw key. Security custodian quản lý backup/reset. Play Console reviewer có thể duyệt release mà không được reset upload key. Tách duties theo tính năng IAM thực tế, không gán Owner cho cả team.

### 20.4. Dual control cho thao tác ảnh hưởng lớn

Những thay đổi như thay app signing key, chuyển custody, export private key, đăng ký upload certificate mới hoặc xóa backup quan trọng nên qua **two-person review** khi policy áp dụng. Điều này không bảo đảm tuyệt đối, nhưng giảm lỗi đơn lẻ và tạo audit trail.

### 20.5. Backup strategy

~~~text
Private key backup policy:
  at least one approved encrypted backup / custody alternative,
  independent failure domain,
  permission-separated access,
  documented recovery authorizers,
  periodic restore drill on nonproduction key,
  key expiration/custodian review,
  no public link or personal-cloud sync.
~~~

Không đặt số lượng bản backup cứng cho mọi tổ chức; yêu cầu là **không có single point of loss** và không tăng bề mặt lộ một cách vô kiểm soát.

### 20.6. Mật khẩu không phải mã định danh để chia sẻ

Không gửi password qua chat/ticket hoặc ghi trong project README. Nếu team cần cấp quyền release tạm, dùng vault/JIT access và audit. Khi người có quyền rời công ty, kiểm lại custody/recovery. Chỉ đổi mật khẩu của bản keystore trên CI **không vô hiệu** những private key copies trước đó.

### 20.7. HSM và remote signing

HSM/managed signer có thể giữ private key không exportable và ghi audit cho signing operations. Nhưng Gradle `signingConfigs` file-based mặc định không chứng minh tự hỗ trợ HSM/PKCS#11 provider mà không cấu hình thêm; cần một thiết kế tích hợp được vendor hỗ trợ/test và kế hoạch outage/recovery.

### 20.8. Phân loại file không nên backup theo cách thông thường

`upload.p12` không đưa vào repo hoặc public CI artifact, nhưng **cần backup an toàn** theo custody policy. `upload_cert.pem` là public certificate có thể được lưu cùng tài liệu nếu phù hợp. Không xóa mọi bản backup signing key chỉ vì phát hiện public certificate xuất hiện trong source.

### 20.9. Dữ liệu trong certificate subject

Certificate subject có thể có tên tổ chức/email được thiết lập khi tạo key. Dù public certificate có thể chia sẻ, vẫn nên xem xét privacy/organizational metadata trước khi công bố trên issue tracker công khai.

### 20.10. Exit criteria bảo vệ keystore

~~~text
No private key/password in Git, wiki, screenshots or CI logs.
Only trusted release jobs obtain signing material.
Backups have documented custody and tested recovery.
Alias/store type/algorithm/validity and cert identity known.
Access is audited and revocable.
Lost upload key has Play reset runbook if applicable.
Compromised app signing key has explicit incident plan.
Release artifacts verified by cert/hash and installed update test.
~~~

## 21. Chứng chỉ hết hạn, vòng đời khóa và chính sách dài hạn

### 21.1. Certificate validity không là versionCode

Chứng chỉ ký có ngày bắt đầu/kết thúc; app versionCode là số phiên bản cập nhật. Không “gia hạn certificate” bằng cách tăng versionCode hoặc đổi alias. Khi tạo key cần cân nhắc thời gian hỗ trợ sản phẩm và yêu cầu Android/Google Play đối với certificate validity.

### 21.2. Vì sao ngày hết hạn rất xa?

App signing key có thể phải liên tục cho bản cập nhật trong nhiều năm. Android documentation yêu cầu certificate key validity kết thúc **sau một mốc tối thiểu** (và yêu cầu có thể cập nhật), do đó ngày hết hạn vài tháng sau khi phát hành là rủi ro. Chọn theo chính sách hiện hành, không chỉ ví dụ từ một hướng dẫn cũ.

### 21.3. Kiểm ngày trên certificate đang dùng

~~~sh
keytool -list -v \
  -keystore fieldinspection-upload-training.p12 \
  -storetype PKCS12 \
  -alias fi-upload-training-01
~~~

Đối chiếu trường `Valid from ... until ...`, thời điểm UTC/time zone và thời hạn phát hành. Nếu app dùng Play App Signing, **upload cert validity và app signing cert validity là hai hồ sơ riêng**, không thay thế nhau.

### 21.4. Không tự “renew” bằng private key mới

Khi certificate sắp hết hạn, xử lý theo Android signing/update model và policy distribution; tạo certificate mới với private key mới có thể thay identity và cản cập nhật. Nếu dùng Play, xem các lựa chọn upload reset/app signing upgrade phù hợp; nếu self-managed, điều tra lineage/OS compatibility.

### 21.5. Tuổi khóa, lộ khóa và algorithm strength

Cryptographic recommendations có thể thay khi algorithms/key sizes yếu đi hoặc vendor có security advisory. Cần đánh giá threat model, OS support, API provider restrictions, rotation opportunity và backward compatibility; không áp công thức “đổi key mỗi 30 ngày” cho app signing mà bỏ qua continuity.

### 21.6. Metadata phải cập nhật theo người sở hữu

Key custodian nghỉ việc, CI runner đổi, Play IAM changes hay multi-store requirement mới đều là **trigger review custody**; không đợi đến khi release pipeline báo file missing.

### 21.7. Không lẫn keystore password rotation với key rotation

Đổi password bảo vệ container có thể không làm private key/certificate thay đổi. Đổi private key làm signer/fingerprint thay đổi; cần quy trình khác. Trong incident report phải ghi chính xác hành động thực tế đã diễn ra.

### 21.8. Kiểm backup mà không expose production key

Thực hành restore bằng **synthetic training key** với đúng công cụ/quyền, sau đó test ký artifact training, so fingerprint. Nếu quy định bắt buộc thử restore production key, cần nghiêm ngặt theo approved recovery workflow, bảo vệ log và người phê duyệt.

### 21.9. Chốt trách nhiệm dài hạn

Một application có thể tồn tại lâu hơn sự nghiệp của người tạo keystore. Tài liệu bàn giao cần đường tìm vault/custodian, versioned signing identity record, owner phụ, key reset plan và lưu audit — không phụ thuộc mật khẩu ghi trên sticky note của developer.

## 22. Phản ứng khi nghi lộ private signing key hoặc release credentials

### 22.1. Mục tiêu ưu tiên

Giảm khả năng attacker ký/đưa bản xấu lên kênh được tin, bảo toàn evidence, ngăn phát hành tiếp bằng quyền bị chiếm và thiết lập quy trình phục hồi **không phá update continuity/data**. Đây là incident security, không chỉ “CI configuration error”.

### 22.2. Phân loại key bị ảnh hưởng

~~~text
Is it:
  Play upload private key?
  Play app signing private key?
  Self-managed direct APK signing private key?
  Play Console access token/account?
  Keystore password without file?
  Certificate public fingerprint only?

Different secrets => different response and blast radius.
~~~

### 22.3. Nếu chỉ lộ public certificate

Certificate/fingerprint được thiết kế có thể công khai; **chỉ có PEM public cert không đủ để ký bằng private key**. Tuy nhiên điều tra xem có keystore/private key cùng bị kèm theo và nếu metadata tổ chức nhạy cảm đã công bố thì xem privacy policy. Không vội rotate app signing key chỉ vì SHA-256 fingerprint xuất hiện trong Google APIs configuration.

### 22.4. Nếu lộ Play upload key

Khoanh vùng kênh bị rò, đóng băng release đáng ngờ, rà Play IAM và uploads, request upload key reset nếu được hỗ trợ, tạo key mới an toàn, cập nhật CI và test Play acceptance. App signing key **không nhất thiết thay**, nhưng phải xác minh cả Play Console account chưa bị chiếm.

### 22.5. Nếu lộ self-managed app signing private key

Rủi ro lớn hơn vì attacker có thể tạo APK với signer hiện tại để phân phối qua đường bị kiểm soát. Không có câu lệnh chung “reset trong Google Play” cho mọi bản tự phân phối. Cần security/incident commander, đánh giá OS/key rotation, channels, managed devices, user guidance và khả năng nâng signer trong supported policy.

### 22.6. Nếu nghi Play Console bị chiếm

MFA/credential revocation/IAM audit, xem release tracks/upload history, Play app signing settings/key operations và artifact hashes. Thực hiện qua recovery/security processes của Play và tổ chức; không chỉ đổi password Gradle.

### 22.7. Evidence giữ bí mật

Không copy private `.p12`, password hoặc full env vars vào issue. Ghi opaque incident ID, certificate fingerprint (public), access event IDs, checksum artifact, user impact, timestamp và approvals. Nếu cần forensics private material, dùng kênh được cấp quyền và chain-of-custody policy.

### 22.8. Containment và hậu kiểm

| Bước | Dự kiến | Chứng cứ |
| --- | --- | --- |
| Đóng đường truy cập không hợp lệ | Chặn exfil/update | IAM/audit trail |
| Khóa release pipeline đáng ngờ | Không có unauthorized upload | CI/Play records |
| Khôi phục key custody | Khóa mới/đường reset đúng | Secret manager approvals |
| Ký thử artifact test | Cert dự kiến | Signature verification |
| Play acceptance/installed update | Update continuity | Actual track/device test |
| Điều tra ảnh hưởng người dùng | Không bỏ sót third-party channels | Release telemetry/support |
| Postmortem | Phòng ngừa/tăng phát hiện | Actions + owners + evidence |

### 22.9. Thông điệp phải phân biệt “upload” với “on-device”

“Đã reset upload key” không tương đương “đã thay signing certificate của tất cả thiết bị”. Việc thông báo cần chính xác tác động và những hành động người dùng phải làm, nếu có, theo incident/privacy policy.

### 22.10. Không cài hotfix với signer mới ngẫu nhiên

Trong lúc khẩn cấp, tạo keystore mới rồi yêu cầu toàn bộ users uninstall bản cũ có thể làm mất 200 draft offline U7. Thiết kế incident recovery phải giữ dữ liệu và update model, không đánh đổi cả hai để tạo một APK ký được.

## 23. Release runbook: từ commit đến APK trên thiết bị

### 23.1. Preflight trước job release

1. Commit/tag được code review và protected.
2. Gradle wrapper, AGP, JDK, compile/target/minSdk được pin và tested.
3. App `applicationId`/versionCode/release variant được xác nhận.
4. Play App Signing enrollment/certificates có evidence.
5. Secret manager cho upload key/access đúng owner; backup kiểm.
6. Build scripts/dependencies được audit; không có untrusted PR access.
7. Data migration, auth và offline use cases đã pass tests phù hợp.
8. Release approver đã chấp thuận và cửa hàng có quyền upload.

### 23.2. Job thực thi

~~~text
Fetch reviewed source revision.
Provision trusted build environment.
Inject upload signing secret with scoped access.
Build Android App Bundle via Gradle.
Verify bundle structure, signer certificate and version metadata.
Scan artifacts/logs for secrets; save allowlisted outputs.
Obtain release approval and upload to correct Play track.
Confirm Play validation and expected app signing certificate.
Install/update via intended Play track on test devices.
Verify update continuity, application data and core flows.
Monitor staged rollout; retain mappings, hashes and audit.
~~~

### 23.3. Trạng thái phải cụ thể

~~~text
BUILT_UNVERIFIED
SIGNED_LOCAL
UPLOAD_CERT_VERIFIED
PLAY_UPLOAD_ACCEPTED
PLAY_DISTRIBUTED_CERT_VERIFIED
IN_PLACE_UPDATE_PASS
STAGED_ROLLOUT_MONITORING
RELEASED
~~~

Một AAB `SIGNED_LOCAL` không được gắn `RELEASED` khi chưa qua Play validation/rollout và device update checks.

### 23.4. Điều kiện dừng (No-Go)

- Mất/lộ signing key hoặc CI secret mà chưa xử lý.
- Upload cert không khớp Play enrollment.
- Cài update bị signature mismatch.
- Artifact trên Play/MDM khác source revision được phê duyệt.
- Certificate provider mappings gây login/API lỗi nghiêm trọng.
- Release làm mất DB/outbox 200 pending.
- Package/versionCode/target compliance không đúng.
- Release build rò token hoặc plaintext key trong artifacts.

### 23.5. Khi Play từ chối AAB

Đọc **mã lỗi cụ thể**, xác minh package/versionCode, expected upload certificate, app signing setup, bundle validation và policy. Không đoán tất cả là “keystore hỏng” hoặc tạo key mới rồi upload lại. Nếu cert mismatch, kiểm đã đổi key/alias trên CI chưa và upload reset có hoàn tất chưa.

### 23.6. Khi Play accept nhưng user không update được

Xem Play distribution/device requirements, OS, rollout cohort, package version, app signing cert rotation, store installed source, network/device storage và logs. Nếu user đã sideload bản được ký bởi một key khác, bản Play có thể không cài đè được. Không hướng dẫn uninstall khi chưa đồng bộ dữ liệu.

### 23.7. Sau phát hành

Theo dõi crash-free sessions/ANR, login/SDK API errors, Play delivery, update/install success, background work, dữ liệu outbox, OAuth/App Links và app version adoption. Một release đã được ký đúng vẫn có thể lỗi runtime; signing gate không thay QA.

### 23.8. Retention và khả năng kiểm lại

Giữ artifact hash, certificate fingerprints, Play release record, symbols, dependency provenance và QA evidence theo policy. **Không giữ raw private key trong artifact store**. Khi điều tra sau vài tháng, có thể đối chiếu installed signer và nguồn artifact mà không cần tìm lại laptop người ký.

## 24. Quy trình bàn giao signing cho người phụ trách mới

### 24.1. Danh mục bắt buộc bàn giao

| Mục | Nội dung |
| --- | --- |
| Package & distribution | IDs, stores, tracks, update paths |
| Current signer identities | App signing/upload cert SHA-256 |
| Key custody | Vault/HSM reference, owner/backup (không raw secret) |
| Release build | CI job/workflow, protected ref, approvals |
| Artifact verification | `apksigner`/bundle checks, signing report |
| Integration | Firebase/OAuth/Maps/App Links fingerprints |
| Recovery | Upload reset, signing key upgrade, incident contacts |
| Device QA | Update-in-place and OS matrix |
| Known risks | Legacy self-signed/multi-store cohorts |
| Documentation | Last verification, next review and owner |

### 24.2. Bàn giao không có mật khẩu trong note

Người nhận phải được cấp quyền qua vault/JIT access và test quy trình lấy key theo role. Việc dán password/`.p12` vào handover note không là “hoàn thiện tài liệu”, mà mở thêm đường lộ.

### 24.3. Mẫu biên bản

~~~yaml
# Synthetic handover, no private credentials.
handoverId: "SIGN-HND-EXAMPLE-03"
applicationId: "com.example.fieldinspection"
distribution: "Google Play App Signing"
lastReleasedVersionCode: 1800
candidateVersionCode: 1900
appSigningCertificateSha256: "VERIFY_IN_PLAY_CONSOLE"
uploadCertificateSha256: "VERIFY_IN_PLAY_CONSOLE"
uploadKeyReference: "APPROVED_SECRET_REFERENCE"
primaryCustodian: "Release Security role"
backupCustodian: "Backup Security role"
ciWorkflow: "TRUSTED_RELEASE_JOB_REFERENCE"
resetRunbook: "RB-PLAY-UPLOAD-RESET"
multiStoreConstraint: "CONFIRM"
knownIssues: ["NONE_OR_LINKED_ISSUES"]
lastDrillStatus: "NOT_RUN"
receivedBy: "PENDING_ACK"
~~~

### 24.4. Người nhận kiểm điều gì?

Người nhận phải có thể:

1. Tìm đúng certificate fingerprints trong Play/approved records.
2. Xác định AAB ký bằng upload key nào, APK phân phối mang cert nào.
3. Build/test unsigned debug mà không cần production secret.
4. Trigger release trong môi trường được phép khi có approval.
5. Kiểm assetlinks/OAuth registrations.
6. Nhận biết lúc nào phải yêu cầu **upload reset** thay vì **app signing key upgrade**.
7. Không phá dữ liệu nếu update-in-place signer mismatch.

### 24.5. Bàn giao được xác nhận, không phải gửi email

Receiver phải **ACK**, quyền truy cập đã kiểm và có ít nhất một diễn tập signing release trên synthetic/staging key hoặc quy trình được phê duyệt. Nếu release owner nghỉ việc mà không có người restore/custodian được ủy quyền, đây là rủi ro vận hành tồn đọng phải escalate.

### 24.6. Review sau nâng toolchain hoặc app signing settings

Đổi AGP/JDK, Bundletool, Play Console enrollment, signing key rotation hoặc SDK vendor fingerprints có thể khiến lệnh/runbook cũ sai. Có trigger cập nhật tài liệu và ghi ngày/nguồn xác minh, không chỉ một link wiki tồn tại nhiều năm.

## 25. Mười hai tình huống chẩn đoán signing và phát hành

### 25.1. Case A — App ký được nhưng không cài đè bản Play

**Given:** 1.8.0 từ Google Play đang ở máy U7, có 200 pending; 1.9.0 APK được nhóm tạo và ký bằng **Play upload key**. **When:** dùng `adb install -r` để cài đè, PackageManager báo signature incompatibility. **Giả thuyết chính:** Play 1.8.0 mang app signing certificate khác local upload signer. **Cách làm đúng:** đối chiếu hai cert công khai, lấy 1.9.0 từ Play testing track hoặc dùng app signing distribution model thích hợp, không yêu cầu uninstall. **Hậu kiểm:** update-in-place với 1.000/200 records còn nguyên.

### 25.2. Case B — Upload AAB bị từ chối vì key không đúng

**Given:** CI job mới tự tạo `release-1900.p12` thay cho `fi-upload-prod-01`. **When:** Play báo uploaded bundle signed with wrong key. **Nguyên nhân:** upload certificate không đúng đăng ký. **Fix:** restore approved upload key từ custody hoặc dùng upload key reset theo Play nếu mất/lộ, không đổi signing key vô cớ. **Hậu kiểm:** Play upload accepted và cert identity đúng.

### 25.3. Case C — OAuth/Google Maps chạy debug nhưng Play release thất bại

**Given:** Google Cloud/Firebase project chỉ lưu debug SHA-1/SHA-256, app được Play ký bằng app signing key riêng. **When:** release gọi Google service bị unauthorized. **Điều tra:** app package, API credential restrictions, Play app signing SHA, provider config. **Fix:** đăng ký đúng installed signer cho environment và dịch vụ, không tắt authentication để “qua”.

### 25.4. Case D — Bản từ MDM không thể chuyển sang Play

**Given:** MDM ký APK 1.8.0 bằng key X; Play ký 1.9.0 bằng key Y. **When:** users báo signature conflict. **Điều tra:** multi-store design, OS/package identity, signer cert; **không uninstall** khi có offline data. **Fix:** chỉ hứa update seamless nếu signer/lineage compatible; nếu không, thiết kế migration data hoặc giữ kênh phù hợp.

### 25.5. Case E — Private upload keystore xuất hiện trong CI artifact

**Given:** Pipeline zip `workspace/**`, bao gồm file mount `upload.p12`. **When:** artifact được nhiều người tải. **Hành động:** Security incident, hạn chế/truy vết access, đánh giá compromise, reset upload key và cập nhật CI nếu cần. **Phòng ngừa:** artifact allowlist, ephemeral signing job, secret scan.

### 25.6. Case F — Keystore password lộ trong build log

**Given:** script gọi `keytool -storepass real-password` hoặc `echo $FI_UPLOAD_STORE_PASSWORD`. **When:** CI logs lưu dài ngày. **Điều tra:** visibility, retention, key file exposure. **Fix:** secret injection không echo, scrub logs theo policy, reset/change custody phù hợp. **Không** tuyên bố an toàn chỉ vì dòng log đã được xóa khỏi giao diện.

### 25.7. Case G — Mất password nhưng vẫn còn file keystore

**Given:** `upload.p12` còn trên vault nhưng password truy cập thất lạc. **When:** CI không ký được AAB. **Đánh giá:** backup/password escrow trong policy, Play App Signing có upload key riêng, đường reset. **Không** thử phá password bằng công cụ không được phép hay đăng upload cert mới chưa đăng ký. **Hậu kiểm:** upload được chấp nhận, app signing cert không thay ngầm.

### 25.8. Case H — `apksigner verify` FAIL sau tối ưu ZIP

**Given:** APK đã ký v2/v3, pipeline chạy `zipalign` hoặc chèn assets sau signing. **When:** verify fail. **Fix:** xây pipeline unsigned → align → sign → verify, hoặc để AGP orchestrate; không sửa bytes sau signing. **Hậu kiểm:** APK verify và cài được trên min OS.

### 25.9. Case I — Chuyển JKS sang PKCS#12 sai cách

**Given:** Team đổi tên `release.jks` thành `release.p12` rồi Gradle đặt `storeType=PKCS12`. **When:** keytool báo không mở được entry hoặc type conflict. **Fix:** dùng công cụ conversion được hỗ trợ, backup nguyên bản, kiểm alias/private key/cert fingerprint sau chuyển; **đổi extension không phải chuyển định dạng**. Không tự tạo key mới rồi gọi đó là conversion.

### 25.10. Case J — App signing key upgrade làm lệch App Links

**Given:** Play cấp signer mới cho Android 13+, domain assetlinks chỉ nhận certificate cũ. **When:** App Links mở browser trên một cohort. **Fix:** cập nhật Digital Asset Links với đúng fingerprints per installed signer/OS, kiểm host/path/protocol; không xóa cert cũ khi Play còn ký cho thiết bị cũ.

### 25.11. Case K — Bản release bị ký nhầm debug keystore

**Given:** CI không có env secret, pipeline fallback `signingConfigs.debug`. **When:** local APK signed, nhưng Play upload reject hoặc update fail. **Fix:** fail closed khi release signing thiếu, kiểm signed artifact fingerprint trong gate, không chấp nhận “ký là đủ”.

### 25.12. Case L — Upload key reset xong nhưng pipeline tiếp tục dùng key cũ

**Given:** Play đã chấp thuận upload certificate mới, CI secret reference vẫn mount key cũ. **When:** nộp AAB vẫn mismatch. **Fix:** người được phép cập nhật custody/CI, revoke old access, test ký+upload và ghi nhận certificate SHA mới. **Hậu kiểm:** Play acceptance, app signing cert vẫn đúng, update-in-place thành công.

## 26. Checklist signing và bảo vệ keystore trước phát hành

### 26.1. Nhận diện ứng dụng

- [ ] `applicationId` đúng production package.
- [ ] `versionCode` phù hợp update policy, không nhầm với targetSdk.
- [ ] Đúng variant/flavor và endpoint production.
- [ ] Có quyết định kênh Play/direct/MDM/multi-store.
- [ ] Có hiện trạng certificate 1.8.0 đã cài.
- [ ] Có test 1.8.0→1.9.0 **không uninstall**.
- [ ] Có kế hoạch hỗ trợ minSdk/OS devices.

### 26.2. Google Play App Signing

- [ ] Đã xác định Play App Signing enrollment đúng app.
- [ ] App signing certificate SHA-256 có evidence.
- [ ] Upload certificate SHA-256 có evidence.
- [ ] Hai key được tách nếu mô hình/policy cho phép.
- [ ] AAB ký bằng upload key đúng.
- [ ] Play release track và app version được xác nhận.
- [ ] Key reset runbook có owner.
- [ ] App signing key upgrade chỉ qua review riêng.
- [ ] Multi-store signer decision được lập trước.
- [ ] Không cố export Google-generated private app signing key.

### 26.3. Keystore/khóa ký

- [ ] Format/alias/algorithm/validity được kiểm.
- [ ] Không nhầm Java keystore với AndroidKeyStore.
- [ ] Không lưu `.p12`/`.jks` production trong Git.
- [ ] Không có password trong Gradle source hay CI log.
- [ ] Không nhét private key vào APK/AAB assets/resources.
- [ ] Vault/HSM hoặc encrypted custody được phê duyệt.
- [ ] Backup có recovery owner; không có điểm mất duy nhất.
- [ ] Không share key trong chat/ticket/email.
- [ ] Quyền người nghỉ việc đã thu hồi.
- [ ] Có audit và người dự phòng thực hiện release.

### 26.4. Build/CI pipeline

- [ ] Protected branch/tag/review/approval đúng policy.
- [ ] Untrusted PR jobs không nhận signing secrets.
- [ ] Build toolchain/dependencies được pin.
- [ ] Gradle release signing fail closed khi thiếu key.
- [ ] Debug/staging/prod không nhầm signer/package.
- [ ] Build outputs được allowlist.
- [ ] Artifact hash/commit/build/variants có provenance.
- [ ] R8 mapping/native symbols theo release được giữ.
- [ ] APK ký sau align khi dùng manual tooling.
- [ ] Không sửa archive sau `apksigner sign`.

### 26.5. Kiểm chứng chữ ký

- [ ] `keytool` kiểm expected certificate fingerprint.
- [ ] `apksigner verify --verbose --print-certs` PASS trên APK được kiểm.
- [ ] APK signer phù hợp minimum Android API.
- [ ] AAB bundle validated, không nhầm AAB với APK.
- [ ] Upload fingerprint được đối chiếu với Play.
- [ ] Play-installed APK fingerprint được đối chiếu app signing cert.
- [ ] VersionCode/package/signer update continuity PASS.
- [ ] Android API 26/28/32/33+ được xem xét nếu rotation.
- [ ] Cross-store upgrade test nếu sản phẩm hứa hỗ trợ.
- [ ] DB/outbox vẫn còn sau update-in-place.

### 26.6. Tích hợp external APIs

- [ ] Firebase/Google OAuth/Maps đúng package + cert.
- [ ] App Links `assetlinks.json` dùng installed signer fingerprint.
- [ ] Debug/test provider configs không bị nhầm production.
- [ ] App signing key upgrade có plan old/new fingerprints.
- [ ] Signature-based permissions/integrations được đánh giá.
- [ ] Backend authZ không dựa duy nhất vào signing fingerprint.

### 26.7. Sự cố và bàn giao

- [ ] Có runbook mất/lộ upload key.
- [ ] Có runbook app signing key compromised/upgrade.
- [ ] Phân biệt upload reset với app signing key rotation.
- [ ] Có người có quyền ký/approve/upload thay ca.
- [ ] Certificate/secret store pointers đã handover, không raw secrets.
- [ ] Người nhận ACK và có diễn tập signing thử.
- [ ] Có Go/No-Go và plan hỗ trợ users đã update.

### 26.8. Definition of Done

~~~text
BUILD: repeatable, signed AAB/APK with expected artifact metadata.
IDENTITY: upload/app-signing certificates correctly distinguished.
DEVICE: installation and in-place updates verify on supported OS.
DATA: 1000 records / 200 pending U7 remain after upgrade.
SECURITY: no private key/password in code, logs or artifacts.
CUSTODY: backups, IAM, approval, audits and recovery documented.
INTEGRATIONS: OAuth/Firebase/App Links use correct installed signer.
DISTRIBUTION: intended store accepts and delivers intended build.
HANDOVER: next authorized owner knows steps, risks and reset path.
HONESTY: unknown verification or missing hardware marked NOT_RUN.
~~~

## 27. Ma trận 80 ca kiểm thử signing Android

Các mục **SIGN-01 đến SIGN-80** là **test specifications**, không phải kết quả đã chạy. Khi áp dụng phải ghi build/commit, signed artifact hash, certificate SHA-256, Play/CI environment, device OS, đường cài, test fixture, expected/actual, evidence và `PASS/FAIL/NOT_RUN/BLOCKED`. Không ghi PASS chỉ vì đoạn lệnh có mặt trong tài liệu.

### 27.1. Danh tính gói và certificate (SIGN-01 đến SIGN-12)

| ID | Given–When | Điều kiện PASS |
| --- | --- | --- |
| SIGN-01 | Build production `com.example.fieldinspection` | Đúng applicationId/release variant |
| SIGN-02 | Build debug có suffix riêng | Không overwrite production data |
| SIGN-03 | VersionCode 1900 trên candidate | Cao hơn 1800 theo update rules |
| SIGN-04 | Đọc alias fi-upload-prod-01 | Entry/certificate đúng expected record |
| SIGN-05 | Export public certificate | File PEM không chứa private key |
| SIGN-06 | So cert fingerprint A và B | Giống khi phải giữ identity; khác có giải thích |
| SIGN-07 | Dùng SHA-256 toàn file thay cert SHA | Test phát hiện nhầm đại lượng |
| SIGN-08 | Upload key và app signing key tách nhau | Hồ sơ ghi rõ từng fingerprint |
| SIGN-09 | Thay alias bằng tên giống trên key mới | Không tự coi cùng identity |
| SIGN-10 | Certificate validity quá ngắn | Release review chặn trước publish |
| SIGN-11 | Keystore PKCS12 bị đổi extension sang JKS | Không coi rename là conversion |
| SIGN-12 | Chỉ có public cert, không có private key | Không thể ký; test fail an toàn |

### 27.2. Signing tools và schemes (SIGN-13 đến SIGN-24)

| ID | Given–When | Điều kiện PASS |
| --- | --- | --- |
| SIGN-13 | Ký APK lab bằng `apksigner` | Verify trả valid signer |
| SIGN-14 | Chỉnh byte APK sau signing | Verify fail, artifact không phát |
| SIGN-15 | Dùng `zipalign` sau ký | Gate phát hiện signature broken |
| SIGN-16 | APK minSdk 26 với supported signing scheme | Verify/install trên Android API 26 |
| SIGN-17 | APK mới chỉ chứa scheme không hỗ trợ máy cũ | Test từ chối/đổi scheme đúng |
| SIGN-18 | Android API 28 với v3 | Verify/update theo expected policy |
| SIGN-19 | Android API 33+ với v3.1 rotation | Đúng signer theo targeted rotation |
| SIGN-20 | Android API 32 với Play key upgrade | Expected old signer path được kiểm |
| SIGN-21 | APK v4 `.idsig` tồn tại | Không coi sidecar thay v2/v3 |
| SIGN-22 | Dùng `jarsigner` để ký AAB | Không nhầm AAB thành APK installed |
| SIGN-23 | `bundletool validate` PASS | Không tự coi app-signing cert đã được kiểm |
| SIGN-24 | CI tự ký lại APK Play bằng upload key | Gate không giả đó là Play-installed artifact |

### 27.3. Google Play và upload-key operations (SIGN-25 đến SIGN-36)

| ID | Given–When | Điều kiện PASS |
| --- | --- | --- |
| SIGN-25 | Play App Signing enrollment | App signing cert recorded/verified |
| SIGN-26 | AAB ký đúng upload key | Play accepts artifact |
| SIGN-27 | AAB ký key mới chưa đăng ký | Play rejection được phân loại đúng |
| SIGN-28 | Local upload SHA khác Play app signing SHA | Không coi mặc nhiên là lỗi |
| SIGN-29 | Upload key bị mất | Reset request theo approved Play process |
| SIGN-30 | Upload reset chưa confirmed | Pipeline không coi trạng thái Completed |
| SIGN-31 | Upload reset confirmed, CI vẫn dùng key cũ | Detect cert mismatch và sửa custody |
| SIGN-32 | Upload reset xong | Play-installed app signer vẫn expected |
| SIGN-33 | Play-generated app signing private key | Không giả có thể export tải về |
| SIGN-34 | App trước enrollment tự ký | Migration opt-in có continuity plan |
| SIGN-35 | Phát hành qua internal track | Upload/installed identities test trên track |
| SIGN-36 | Play app-signing key upgrade | OS-dependent signer/fingerprint plan |

### 27.4. CI, bí mật và quyền truy cập (SIGN-37 đến SIGN-48)

| ID | Given–When | Điều kiện PASS |
| --- | --- | --- |
| SIGN-37 | Release CI thiếu keystore env | Fail closed, không debug-sign fallback |
| SIGN-38 | Untrusted PR sửa Gradle task | Không nhận production signing secrets |
| SIGN-39 | CI chạy `echo` chứa password | Secret scanning chặn publish |
| SIGN-40 | Upload `workspace/**` làm artifact | Key file không bị export ngoài allowlist |
| SIGN-41 | Keystore bị thêm vào Git | Policy/scanner chặn hoặc kích security incident |
| SIGN-42 | CI artifact chứa file `.p12` | Release bị block; evaluate exposure |
| SIGN-43 | Password và key file nằm cùng public drive | Security review fail |
| SIGN-44 | Developer mất laptop giữ bản sao key | Incident/custody process được kích |
| SIGN-45 | Key backup có nhưng không restore được | Drill fail, recovery được sửa |
| SIGN-46 | Nhân viên rời nhóm | IAM/vault/Play role được thu hồi |
| SIGN-47 | Release tag không được review | Signing job không chạy |
| SIGN-48 | Người mới nhận ca signing | Quyền + ACK + nonproduction drill đầy đủ |

### 27.5. Cài đặt và cập nhật dữ liệu (SIGN-49 đến SIGN-60)

| ID | Given–When | Điều kiện PASS |
| --- | --- | --- |
| SIGN-49 | APK local mới cài trên Android API 26 | Fresh install thành công |
| SIGN-50 | Bản 1.8.0 Play cập nhật 1.9.0 Play | Update in-place, signer compatible |
| SIGN-51 | Bản Play 1.8.0 cài đè APK upload-key-signed | Không hướng dẫn uninstall; chẩn đoán mismatch |
| SIGN-52 | Signature mismatch và có 200 pending | Dữ liệu không bị clear để “fix” |
| SIGN-53 | Sau update có 1.000 phiếu | Count + checksum đúng |
| SIGN-54 | 200 pending trước update | Còn 200 khi offline sau update |
| SIGN-55 | INSP-0204 revision 7, 120 kPa | Giá trị không đổi trái phép |
| SIGN-56 | Bản 1.9.0 DB v4 | Migration không destructive |
| SIGN-57 | U7 logout và U8 login sau update | Không lộ U7 data dưới U8 |
| SIGN-58 | Android API 32/33 signing rotation | Update matrix theo OS đúng |
| SIGN-59 | Sideload signer X rồi update qua Play signer Y | Cross-channel conflict được phát hiện |
| SIGN-60 | Fresh install PASS nhưng upgrade FAIL | Không tuyên bố update support verified |

### 27.6. Tích hợp, multi-store và key rotation (SIGN-61 đến SIGN-72)

| ID | Given–When | Điều kiện PASS |
| --- | --- | --- |
| SIGN-61 | Google Sign-In debug PASS, Play FAIL | Kiểm Play installed cert mapping |
| SIGN-62 | Firebase chỉ có upload SHA-1 | Đăng đúng fingerprint theo provider |
| SIGN-63 | Google Maps API package restriction | App package+installed cert accepted |
| SIGN-64 | Assetlinks chỉ có old cert sau upgrade | Old/new supported certs được quản |
| SIGN-65 | App Links click trên Android API 33+ | Verified host/app opens correctly |
| SIGN-66 | Multiple stores dùng signer khác | Migration/update plan rõ, không hứa sai |
| SIGN-67 | Google tạo key, OEM store cần cùng signer | Constraint được nhận diện từ đầu |
| SIGN-68 | MDM chỉ nhận direct APK | Self-managed key custody và update test |
| SIGN-69 | Signature permission app A↔B | Rotation impact được đánh giá |
| SIGN-70 | App signing key nâng cấp trên Play | Android pre-13 signer path được kiểm |
| SIGN-71 | Đổi signing algorithm/key size | Compatibility + backup/incident reviewed |
| SIGN-72 | Đổi password keystore | Không tuyên bố đã đổi signer/cert |

### 27.7. Incident, release gate và kiểm chứng (SIGN-73 đến SIGN-80)

| ID | Given–When | Điều kiện PASS |
| --- | --- | --- |
| SIGN-73 | Public cert được share với API provider | Không báo private-key compromise vô căn cứ |
| SIGN-74 | Private upload key nghi lộ | Security escalation + Play reset assessment |
| SIGN-75 | Private self-managed signer bị lộ | Incident plan và update continuity rõ |
| SIGN-76 | Play account có upload lạ | IAM/audit/containment đúng |
| SIGN-77 | Release APK hash không khớp approved build | No-Go, tìm origin |
| SIGN-78 | Android test chỉ chạy emulator | Physical/update gaps được ghi NOT_RUN |
| SIGN-79 | Release có signing PASS nhưng data mất | No-Go vì 200 pending violated |
| SIGN-80 | Handover release owner | Key custody, identity, runbook, QA và ACK đầy đủ |

### 27.8. Test Given–When–Then đầy đủ

~~~text
ID: SIGN-50
Platform: Android, actual API/device recorded
Distribution: Google Play internal test track
App A: 1.8.0, versionCode 1800, installed from Play
App B: 1.9.0, versionCode 1900, same Play app
Identity: com.example.fieldinspection
Fixture: account U7; 1000 inspections; 200 PENDING_SYNC;
         INSP-0204 revision 7; pressure 120 kPa
Given:
  A installed with synthetic data and no network.
When:
  Update to B via Play without removing app/data.
Then:
  Android accepts signature-compatible update.
  Installed package and Play app signing signer are correct.
  1000 records and 200 pending remain intact.
  UI, local save, login and sync recovery work.
Evidence:
  Installed build/cert info, test logs, fixture hash,
  Play release record; no token/private key captured.
Status:
  NOT_RUN until executed with required access.
~~~

### 27.9. Những điều test giả không chứng minh

Một fake `SigningConfig` test đúng alias không chứng minh private key file mở được ở CI; một `apksigner verify` trên local APK không chứng minh APK Play signer; một Play upload accepted không chứng minh Android API 26 có thể nâng từ bản MDM signer khác. **Ghi rõ tầng kiểm chứng** và không chuyển NOT_RUN thành PASS theo suy luận.

## 28. Những nhầm lẫn phải tránh khi ký và bảo vệ Android app

**“APK chỉ cần nén ZIP rồi đổi extension.”** Không. Android cần chữ ký hợp lệ trên artifact cài đặt.

**“Ký APK nghĩa là mã hóa source code.”** Không. Ký bảo đảm tính toàn vẹn và ràng buộc signer; APK vẫn có thể bị phân tích.

**“Chữ ký app giống chứng chỉ TLS được CA thương mại cấp.”** Không. Android app signing sử dụng certificates theo update identity của platform và có thể là self-signed certificate.

**“Cùng tên app trên màn hình nghĩa là cùng package.”** Không. Cần `applicationId`/package identity.

**“Cùng applicationId nghĩa là chắc chắn cài đè được.”** Không; signer compatibility/version constraints vẫn cần.

**“Tăng versionCode sẽ bỏ qua lỗi signature mismatch.”** Không. VersionCode và signing identity là hai điều kiện riêng.

**“Tôi đổi alias sang giống tên cũ nên private key vẫn giống.”** Không. Alias chỉ là định danh entry.

**“Fingerprint SHA-256 đủ để tái tạo khóa riêng.”** Không. Fingerprint là hash của certificate, không chứa private key.

**“Public PEM là bản backup của file p12.”** Không. Không thể ký bằng certificate công khai đơn lẻ.

**“AndroidKeyStore trên điện thoại dùng ký các AAB của CI theo mặc định.”** Không. Runtime Keystore và release keystore có ranh giới khác.

**“Java Keystore file luôn là định dạng JKS.”** Không. Có PKCS#12 và các providers khác.

**“Đổi tên .jks thành .p12 là convert keystore.”** Không. Phải chuyển store type bằng công cụ phù hợp và verify.

**“Mật khẩu keystore có thể commit vào Gradle vì repo private.”** Không. Repo access và backups không đảm bảo phù hợp mức độ nhạy cảm.

**“Thêm keystore vào .gitignore bảo đảm chưa từng bị lộ.”** Không. File có thể đã commit trước, nằm trong artifact/logs/backups.

**“Dùng biến môi trường là tuyệt đối an toàn.”** Không. Build scripts/processes có quyền có thể đọc env; cần trusted workflows.

**“Untrusted PR có thể dùng production signing secrets nếu chỉ chạy unit test.”** Không. Scripts/test code có thể đọc và exfiltrate.

**“Chỉ cần khóa file signing bằng password mạnh, không cần IAM.”** Không. Access/audit/backup/CI/release approval đều quan trọng.

**“Người có certificate public cũng có quyền release.”** Không. Certificate public không phải private key hay Play Console IAM.

**“Lộ upload key đồng nghĩa ngay lập tức lộ app signing key.”** Không khi Play dùng hai khóa tách, nhưng vẫn là sự cố phải điều tra.

**“Upload reset tự thay app signing certificate ở mọi thiết bị.”** Không. Đây là hai quá trình khác nhau.

**“App signing key có thể thay mỗi bản như tên file.”** Không. Android update continuity cần cơ chế signer compatible.

**“Google Play luôn đưa private app signing key về cho developer.”** Không. Với Play-managed/generated key, không thể mặc nhiên export.

**“AAB là một APK có thể cài trực tiếp.”** Không. AAB là định dạng bundle dành cho phân phối tạo APKs.

**“AAB ký upload key nghĩa là APK được Play giao cũng ký upload key.”** Không khi app signing key tách riêng.

**“Dùng `apksigner` để ký AAB như APK.”** Không đúng vai trò công cụ.

**“Đã validate AAB bằng bundletool thì chữ ký Play-installed chắc đúng.”** Không. Cần kiểm Play app signing certificate.

**“Mọi file .apk.idsig v4 đều là private key.”** Không. Nó là sidecar cho incremental install, không chứa khóa ký private.

**“v4 thay v2/v3 nên có thể tắt hết scheme cũ.”** Không. v4 bổ sung, không thay các schemes kiểm APK thông thường.

**“APK v3.1 tự tương thích tất cả Android phiên bản thấp.”** Không. Các OS thấp có quy tắc signer/scheme khác.

**“Android 9 hỗ trợ rotation nên Play upgrade luôn dùng signer mới cho Android 9.”** Không. Play app signing upgrade có phân phối/OS policy cụ thể, thường khác giữa trước và sau Android 13.

**“Không cần verify sau `zipalign`.”** Cần verify artifact cuối; align sau sign có thể invalidated signature.

**“Re-sign APK Play bằng upload key vẫn giữ nguyên bản đã phân phối.”** Không. Signer có thể khác.

**“`apksigner verify` trên debug APK chứng minh release signing đúng.”** Không. Phải kiểm đúng release artifact.

**“Debug keystore dùng làm production dễ quản lý.”** Rủi ro identity/backup/lifecycle, không nên.

**“Có Signed APK là chắc đã dùng đúng flavor/endpoint.”** Không. Xem package/version/build config.

**“Play Console upload accepted nghĩa là user update-in-place được từ MDM.”** Không. Cross-channel signer có thể khác.

**“App cài từ store A chắc chắn update được qua store B.”** Chỉ nếu signer/update conditions tương thích.

**“Google Sign-In debug PASS nghĩa Play release cũng PASS.”** Không. Fingerprint installed cert có thể khác.

**“Tôi nên đăng upload cert SHA-256 cho tất cả Android App Links.”** Cần installed signer cert của app thực, thường Play app signing cert.

**“SHA-256 của APK là SHA-256 certificate.”** Hai loại hash khác đối tượng.

**“Hễ Android có chữ ký thì backend không cần kiểm quyền.”** Không. Backend vẫn phải authN/authZ.

**“Khi signing mismatch, uninstall là fix an toàn nhất.”** Có thể xóa dữ liệu chưa sync, không phải fix update identity.

**“Clear data giúp đồng bộ bản update từ cert mới.”** Nó phá local user state và không đổi bản chất khác signer.

**“Private upload key bị mất thì phải xóa app và phát lại từ đầu.”** Play App Signing có upload key reset theo điều kiện thích hợp.

**“Private self-signing key mất thì Play luôn cấp lại đúng khóa đó.”** Không. Đường tự ký có rủi ro mất khả năng cập nhật nếu không có recovery/rotation.

**“Reset upload key không cần xác minh Play đã chấp thuận.”** Cần confirmation và artifact test.

**“Chỉ đổi password của file p12 là đủ nếu private key đã bị sao chép.”** Không. Bản copy vẫn có thể được sử dụng khi attacker có quyền giải mã nó.

**“Public certificate xuất hiện trong source nghĩa là signing key bị lộ.”** Không tự suy như vậy; cần kiểm file private material.

**“Một nhân viên có thể là backup duy nhất cho một key sống 10 năm.”** Có rủi ro single-person failure; cần custody plan.

**“Bảo vệ file p12 nhưng cho mọi CI jobs đọc là least privilege.”** Không. Chỉ trusted release jobs.

**“Người trực nên dán signing password vào Slack để người ca sau ký hotfix.”** Không. Dùng vault/access workflow và audit.

**“CI build cùng commit chứng minh binary upload là đúng.”** Cần artifact hash, signer và provenance.

**“Ký release PASS chứng minh không có lỗi R8, DB và offline.”** Không. Signing là một gate trong nhiều gate.

**“Chỉ cần test fresh install 1.9.0.”** Không kiểm update continuity hay dữ liệu legacy.

**“Một simulator/emulator PASS chứng minh multi-store cập nhật mọi thiết bị.”** Không. Cần OS/device/distribution tests tương ứng.

**“Đổi versionCode không cần tăng theo quy tắc store.”** Có update/version constraints; cần release plan.

**“Mọi khóa hết hạn có thể sửa chỉ bằng việc tạo keypair mới.”** Không. Cần continuity/rotation policy và store/API constraints.

**“Nếu app signed hợp lệ thì app hoàn toàn đáng tin.”** Signing không xác minh toàn bộ nội dung và hành vi; cần supply-chain, privacy và runtime security.

**“Một bài hướng dẫn keytool nghĩa key production đã được tạo an toàn.”** Không. Production custody, backup, access approvals và actual verification là công việc riêng.

**“Không có quyền Play Console mà vẫn ghi test Play accepted là PASS.”** Sai. Ghi NOT_RUN/BLOCKED với lý do.

### 28.1. Bốn câu hỏi trước mọi bản ký release

1. **Đúng cái gì?** Package, version, variant, signer và artifact được phê duyệt.
2. **Ai được làm?** Key custodian, CI/release roles và protected workflow.
3. **Cài cập nhật được không?** OS/lineage/store paths và legacy data.
4. **Nếu key mất/lộ, còn phục hồi được không?** Backup, upload reset/rotation constraints, incident và handover.

## 29. Bài tập thực hành độc lập

**Quy ước:** 20 bài dưới đây là **các tình huống độc lập**. Chỉ dùng tài khoản/keystore/cert synthetic trên môi trường được phép; không lấy private key production để làm bài. Mỗi lời giải cần có **chẩn đoán, thiết kế an toàn, bằng chứng cụ thể, giới hạn OS/Play và điểm dừng nếu có data loss/security**.

### Bài tập 1 — Phân biệt private key và certificate

Một bạn chỉ còn file `upload_cert.pem` và SHA-256 fingerprint, file `upload.p12` đã mất. Bạn ấy nói có thể “khôi phục private key từ PEM rồi ký AAB 1.9.0”. Hãy đánh giá, xác định loại chứng cứ mà PEM cung cấp, và đề xuất hướng xử lý nếu app đang dùng Play App Signing với upload key riêng.

### Bài tập 2 — Vì sao AAB có hai danh tính?

Field Inspection được phát hành trên Google Play. AAB 1.9.0 do CI ký bằng certificate `UPLOAD-A`, Play cài APK có certificate `APP-P`. Hai fingerprint khác nhau. Đây là lỗi hay đúng mô hình? Hãy mô tả vai trò từng khóa và chứng cứ nào xác nhận bản Play đã được ký đúng.

### Bài tập 3 — `applicationId`, versionCode và signer

App A 1.8.0: `com.example.fieldinspection`, versionCode 1800, signer X. App B 1.9.0: same package, versionCode 1900, signer Y không có lineage được hỗ trợ. B có cài đè A được bảo đảm không? Vì sao tăng versionCode không giải quyết? Nêu nguy cơ nếu support đề xuất uninstall trong khi U7 còn 200 pending.

### Bài tập 4 — Dùng keytool đúng mục đích

Viết hai command pattern (có thể thay placeholder) cho: (a) tạo keypair **training-only** trong PKCS#12 không ghi password lên command line, (b) export **public certificate**. Nêu vì sao `-storetype` và `-alias` cần rõ và cách bảo vệ kết quả.

### Bài tập 5 — Khóa ký production trong Gradle

Một `app/build.gradle.kts` chứa:

~~~kotlin
signingConfigs {
    create("release") {
        storeFile = file("secrets/release.jks")
        storePassword = "ProdPass123"
        keyAlias = "release"
        keyPassword = "ProdKeyPass123"
    }
}
~~~

Hãy liệt kê các điểm phải sửa, một thiết kế CI có secret manager và vì sao chỉ thêm `secrets/release.jks` vào `.gitignore` không đủ. Các chuỗi mật khẩu trên là **giá trị giả và không nên được dùng thật**.

### Bài tập 6 — Ký trong untrusted pull request

Một repository chạy workflow ký release cho mọi PR, kể cả fork chưa review. PR có thể sửa Gradle plugin/scripts nhưng CI vẫn inject `FI_UPLOAD_STORE_PASSWORD` và keystore. Hãy xây threat model, các control workflow/IAM và cách cho người đóng góp vẫn chạy tests mà không thấy secrets.

### Bài tập 7 — `zipalign` và `apksigner`

Pipeline tự quản tạo unsigned APK, gọi `apksigner sign`, sau đó gọi `zipalign` để giảm dung lượng rồi upload artifact. `apksigner verify` fail. Nêu vì sao, đúng thứ tự thao tác và test gate. Nếu AGP đã ký APK, nên làm gì thay vì hậu xử lý thủ công?

### Bài tập 8 — v1/v2/v3/v3.1/v4

App `minSdk=26` và có yêu cầu nâng app signing key trên Google Play. Hãy giải thích vai trò từng scheme, vì sao v4 không thay v2/v3, và tại sao phải kiểm signer/update behavior riêng trên Android API 26, 28, 32 và 33+.

### Bài tập 9 — Firebase đăng sai fingerprint

Debug Google Sign-In thành công, nhưng bản cài Play trả lỗi cấu hình OAuth. Developer chỉ đăng SHA-1 của local debug key và upload key. Hãy xác định fingerprint nào còn thiếu khả dĩ, cách xác minh từ Play Console và vì sao không đổi signer release chỉ để làm login hoạt động.

### Bài tập 10 — App Links sau app signing key upgrade

Android App Links hoạt động trước key upgrade. Sau khi Play dùng signer mới cho Android 13+, click link vào browser ở cohort đó, trong khi Android 12 vẫn mở app. Hãy nêu nguyên nhân giả thuyết, file nào cần rà và test matrix không làm mất trust cho OS cũ.

### Bài tập 11 — Mất upload key trong Play App Signing

App có private **upload key U1** khác private **app signing key S1** do Play quản. U1 bị mất sau khi laptop hỏng, nhóm còn account Play đủ quyền. Một người đề xuất bỏ app cũ rồi tạo Play listing mới. Hãy đưa quy trình reset đúng, các trạng thái cần xác minh và điều gì **không thay đổi** ở APK người dùng đang cài.

### Bài tập 12 — Upload key bị lộ trong CI artifact

Một job đã đóng gói toàn workspace, để `upload.p12` và build log trong artifact mà nhiều người tải được. Không biết password có bị lộ không. Hãy phân loại incident, 7 việc nên làm đầu tiên, evidence cần giữ và các việc phải tránh. Có được nói “file p12 có password nên chắc chắn an toàn” không?

### Bài tập 13 — Khóa app signing tự quản bị mất

Doanh nghiệp phát APK trực tiếp qua MDM, không dùng Play App Signing. Release private signing key X bị mất, chỉ còn public cert và người dùng đang chạy bản 1.8.0 ký bằng X. Team tạo key Y và muốn phát 1.9.0. Hãy nêu rủi ro, những đường điều tra hợp lý và vì sao “đặt tên alias=release cũ” không khôi phục update identity.

### Bài tập 14 — Hai cửa hàng, hai signer

App 1.8.0 trên Play đã dùng signer P do Play sinh. App 1.8.0 trên OEM store ký bằng signer M tự quản. Người dùng đang có 200 pending và muốn chuyển app từ OEM sang Play 1.9.0. Hãy lập cây quyết định update/migration, rủi ro dữ liệu và điều bạn phải xác minh với Play/OEM trước khi hứa hỗ trợ.

### Bài tập 15 — Lộ public certificate có cần đổi key?

Một nhân viên đăng `upload_cert.pem` và public SHA-256 fingerprint lên bug tracker nội bộ. Security engineer yêu cầu “rotate tất cả signing keys ngay vì cert đã lộ”. Hãy phân biệt public cert và private key, khi nào mới phải coi là compromise và những loại metadata vẫn nên kiểm hạn chế chia sẻ.

### Bài tập 16 — Signing gate trên CI

Thiết kế một CI release pipeline có **ít nhất 10 checkpoints**, từ protected commit, secret injection, signing AAB đến verify Play-installed APK và giữ 200 pending sau update. Mỗi checkpoint ghi người chịu trách nhiệm/nguồn evidence, cùng điều kiện dừng khi thiếu signing env.

### Bài tập 17 — Phân tích bảng chứng chỉ

Fixture:

| Nguồn | Public signer SHA-256 (ký hiệu) |
| --- | --- |
| Local debug APK | `D` |
| Local upload-signed AAB | `U` |
| Google Play-installed APK | `P` |
| MDM APK tự ký | `M` |

Với `D ≠ U ≠ P ≠ M`, hãy xác định signer nào cần dùng trong: Play upload validation, Android App Links cho Play, local debug OAuth, MDM update và khả năng chuyển MDM→Play. Không tự cho rằng bốn ký hiệu là chuỗi fingerprint thật.

### Bài tập 18 — Nâng app signing key theo Android OS

Play App Signing cho phép nâng signer S1→S2; theo hướng dẫn Play, signer mới áp dụng cho Android 13+ còn OS cũ tiếp tục signer cũ trong cấu hình được mô tả. Hãy xây test matrix API 26/28/32/33+ về installed certificate, update continuity, Google APIs/App Links và signature permissions. Vì sao không thể chỉ kiểm bản API 35?

### Bài tập 19 — Bàn giao keystore cho nhân viên mới

Release owner sắp rời đội; bản sao khóa chỉ ở laptop của họ và họ biết password. Team dự định nhận file qua chat để tiện. Viết handover plan gồm custody, backup, IAM, audit, test signing **trong lab**, Play Console roles, upload reset runbook và receiver ACK. Nêu chính xác mục nào không được viết trong handover note.

### Bài tập 20 — Bộ kiểm thử nghiệm thu 14 ca

Lập **ít nhất 14 Given–When–Then tests** cho signing Android: public/private certificate, `keytool`, release CI no secret leaks, AAB vs APK, `apksigner verify`, signing schemes theo minSdk, Play upload/app-signing certificates, OAuth/App Links, upload key loss/reset, multi-store update, app signing rotation, U7/200 pending update-in-place và incident/handover.

Mỗi test có `platform/OS/build, artifact hash, signer expectation, test actor/permission, fixture, steps, expected, actual evidence, status`. Có ít nhất một **negative test** ký sai key bị từ chối, một test Android API 26, một test Play track thật và một hard No-Go khi 200 pending bị mất. Tests chưa chạy phải ghi `NOT_RUN`.

## 30. Gợi ý đáp án để tự đối chiếu

<details>
<summary>Mở lời giải 20 bài tập</summary>

**Bài 1 — PEM không là private key.** `upload_cert.pem` và SHA-256 fingerprint chứa thông tin công khai giúp so certificate identity, không thể tái tạo private key U1. Với Play App Signing tách upload key, tìm backup hợp lệ hoặc tạo upload key mới, request reset theo Play Console, chờ confirmation, cập nhật CI và test upload. Không cần tạo listing mới chỉ vì mất upload key nếu reset được phép.

**Bài 2 — AAB và APK có hai khóa.** `UPLOAD-A` xác thực artifact do developer nộp Play, `APP-P` ký APK cuối Play phân phối. Chúng khác nhau là bình thường trong mô hình tách key. Verify AAB upload signer với Play registered upload certificate, kiểm Play Console app signing certificate/installed artifact signer và test update trên device. Không lấy SHA local upload keystore để tuyên bố đó là fingerprint installed APK.

**Bài 3 — Update không tự thành công.** Same package và versionCode cao hơn là **chưa đủ**; signer X→Y không có supported lineage nên Android có thể từ chối update. Việc rename alias không sửa private-key difference. Uninstall có thể xóa U7 200 pending chưa sync; ưu tiên sửa signing identity/Play path/rotation strategy hoặc phục hồi dữ liệu trước mọi cài mới.

**Bài 4 — Keytool training.** Ví dụ `keytool -genkeypair -keystore training.p12 -storetype PKCS12 -alias training-release -keyalg RSA -keysize 3072 -validity 12000` với password prompt, và `keytool -exportcert -rfc -keystore training.p12 -storetype PKCS12 -alias training-release -file training_cert.pem`. Nêu certificate subject/key policy phù hợp, không in passwords trong terminal history/log. `.p12` chứa private key phải giữ kín; `.pem` công khai không thể thay backup private key.

**Bài 5 — Gradle secrets.** Không commit `release.jks` hoặc hardcoded `storePassword/keyPassword`. Inject store file/alias/password qua trusted CI/vault với approval; release job fail nếu env thiếu, build debug/PR không có production secrets; kiểm signer certificate thực và scan artifacts/logs. `.gitignore` không đủ vì file có thể đã commit, backup, được CI archive hoặc bị đọc bởi người/malware có quyền.

**Bài 6 — Untrusted PR.** PR có thể chỉnh build scripts để xuất environment/keystore. Không cấp production secrets cho untrusted PR, tách trusted release job chạy protected branch/tag với review/MFA/IAM, giới hạn CI service account/runner và artifact allowlist. Contributor vẫn chạy static/compile/unit tests bằng debug/test signing không có private production key.

**Bài 7 — Signing order.** `apksigner sign` xác thực bytes APK; `zipalign` sau đó thay ZIP representation nên chữ ký v2/v3 có thể không còn hợp lệ. Đúng: unsigned APK → zipalign (nếu tự làm) → apksigner sign → apksigner verify → install test. Với AGP, để build tool tổ chức alignment/signing, không hậu xử lý signed artifact mà không có lý do và verification.

**Bài 8 — Schemes.** v1 JAR cho OS cũ; v2 APK signing block Android 7+; v3 hỗ trợ lineage/rotation Android 9+; v3.1 bổ sung OS-targeted rotation Android 13+; v4 sidecar incremental install, không thay v2/v3. `minSdk=26` có thiết bị chưa hiểu v3/v3.1, và Play app signing key upgrade có logic old/new signer theo OS; test API 26/28/32/33+, Play-distributed APK và update-in-place thật.

**Bài 9 — Fingerprint OAuth.** Khả năng thiếu **Play app signing certificate SHA-1/SHA-256** tương ứng service. Tải/đối chiếu trong Play Console `App signing`, kiểm package/OAuth Android client và provider requirements, thêm đúng cert cho release, test app từ Play track. Đổi private release signer không phải cách chữa provider configuration và có thể phá update continuity.

**Bài 10 — App Links sau rotation.** Có thể `assetlinks.json` trên domain chỉ liệt kê SHA-256 cert cũ; Android 13+ Play-installed APK dùng cert mới nên không xác minh Digital Asset Links. Thêm fingerprint mới theo đúng domain/app package và giữ cert cũ khi các OS cũ còn dùng, test link ở API 26/28/32/33+ và kiểm manifest/host HTTPS.

**Bài 11 — Mất upload key.** Vì U1 khác S1 và app enrolled Play App Signing, không cần bỏ app hiện hữu. Kiểm approved backup; nếu không có, tạo upload key U2 trong custody đúng, export **public cert U2**, người được phép request reset trong Play Console, chờ confirmation, thay CI secret references và thử upload AAB U2. Kiểm APK Play-installed **vẫn dùng S1** theo chính sách hiện hành và update-in-place 1.8.0→1.9.0 giữ data. Record trạng thái REQUESTED/CONFIRMED/CI_UPDATED/PLAY_ACCEPTED.

**Bài 12 — File upload.p12 lọt artifact.** Không thể kết luận an toàn tuyệt đối chỉ vì password-protected; password có thể nằm ở env/log hoặc đã bị lấy từ nơi khác. (1) Mở security incident; (2) hạn chế tải artifacts/CI job; (3) bảo vệ evidence/audit ai đã tải; (4) đánh giá key/password/Play IAM scope; (5) quyết định reset upload key và revoke sessions theo policy; (6) sửa artifact allowlist/PR isolation/secret scan; (7) kiểm Play/CI release identity và thông báo/phòng ngừa. Không post raw p12/password vào public ticket, không xóa audit/forensic evidence trái policy.

**Bài 13 — Mất signer tự quản.** Public cert không ký được bản 1.9.0; Y là private key khác không có compatible signing identity. Điều tra approved encrypted backups/custody, platform-supported signing lineage/key rotation nếu đã được thiết kế, store/MDM channel rules và data migration path cho trường hợp không thể in-place update. Alias `release` không ràng buộc cryptography. Không đề xuất gỡ app có 200 pending trước khi có export/sync/recovery plan.

**Bài 14 — Hai stores.** Kiểm signer P/M, Android installed package, update lineage và OS rules trước; vì P khác M, **không cam kết** Play 1.9.0 tự update bản MDM 1.8.0. Có thể tiếp tục phân phối qua MDM bằng signer M nếu khả thi, hoặc thiết kế export/migrate an toàn và được user đồng ý trước khi cài mới. Không dùng Play upload key để “biến” thành P; Google-generated P private key không được mặc nhiên export. Test 1.000/200 data và owner U7/U8.

**Bài 15 — Public cert không phải secret.** PEM public cert/fingerprint có thể dùng đăng ký provider; việc hiển thị riêng chúng **không chứng minh private key compromise**. Tuy nhiên kiểm có private `.p12`, password, keys trong artifact/screenshot hoặc certificate subject có PII/organizational metadata không cần công khai. Chỉ kích key-compromise process khi có dấu hiệu đáng tin về private material/authorized account exposure, phân loại đúng theo policy.

**Bài 16 — CI 12 checkpoints.** Ví dụ: (1) protected tag/review owner, (2) toolchain/dependency pin, (3) versionCode/package check, (4) Play cert expectations, (5) trusted runner IAM, (6) securely mount upload key, (7) missing env fail closed, (8) Gradle bundleRelease signed, (9) inspect bundle signer and hash, (10) secret scan/artifact allowlist, (11) approval + Play upload, (12) Play installed signer check, (13) device 1.8.0→1.9.0 update, (14) check U7 1.000/200/INSP-0204, (15) monitoring and record. Owner: Release/Security for signing, Android for build, QA/Data for device, Play operator for upload. Each gate giữ build ID/hash/cert and actual result.

**Bài 17 — Bảng D/U/P/M.** Play upload validation dùng `U`, Play-installed Android App Links dùng `P`, debug OAuth dùng `D` theo test project, MDM 1.8.0→1.9.0 dùng compatible `M`. Vì `P ≠ M`, không tự giả MDM→Play update sẽ được chấp nhận; cần OS lineage/channel/data plan. SHA-256 của public cert không phải bản sao private key.

**Bài 18 — Play key upgrade.** Kiểm API 26/28/32 **theo đường signer cũ S1** trong chế độ Play mô tả và API 33+ signer mới S2, cùng versionCode/update compatibility. Register certificates mới/cũ cho Google APIs/App Links và kiểm signature-permission integrations; verify installed artifacts từ Play trên các phiên OS. API 35 only sẽ bỏ các cohorts OS cũ, nơi rotation behavior khác. Actual logic phải đối chiếu Play policy của app đã cấu hình, không dùng fixture làm cam kết.

**Bài 19 — Handover custody.** Chuyển từ single laptop sang approved encrypted key custody/backup, phân quyền theo role, rà Play IAM/MFA, tách release approve/secret access, ghi certificate SHA-256 và secret-manager **reference** nhưng không raw `.p12`/password/private key. Có backup custodian, upload reset runbook, clean CI, staging/training signing drill và update-in-place QA, receiver ACK và điểm review tiếp theo. Nếu key có dấu hiệu đã bị gửi qua chat, xử lý security incident theo policy.

**Bài 20 — Test plan mẫu.** Có thể chọn 16 ca: (1) inspect public cert/alias, (2) private cert không ký được khi thiếu key, (3) keytool training generation, (4) CI env missing fail closed, (5) secret leak negative test, (6) AAB upload cert đúng, (7) APK apksigner verify, (8) tamper byte negative test, (9) API 26 signing/install, (10) API 33+ rotation behavior, (11) Play upload accepted, (12) installed app signing cert check, (13) OAuth/App Links, (14) multi-store mismatch recognized, (15) upload reset drill on approved test app, (16) U7 200 pending update-in-place + handover ACK. Mỗi test ghi exact build/device/OS/hash/actor/evidence và `NOT_RUN` cho tới khi chạy. No-Go: sai signer/cert, rò private key, cài đè không được hoặc mất 200 pending.

</details>

## 31. Nguồn chính thức và các điều phải xác minh khi phát hành

Các nguồn sau đã được dùng để đối chiếu **khái niệm app signing, Play App Signing và các APK signing schemes**; khi triển khai production, người phụ trách vẫn phải mở đúng trang version/policy và ghi **ngày kiểm, đối tượng áp dụng, app/key setup và kết quả thử**. Không tự suy một bản UI Play Console hay yêu cầu phiên bản cố định từ ảnh trong bài.

### 31.1. Android Developers: ký và phát hành

1. **Sign your app:** https://developer.android.com/studio/publish/app-signing
2. **Prepare your app for release:** https://developer.android.com/studio/publish/preparing
3. **apksigner tool reference:** https://developer.android.com/tools/apksigner
4. **Android build configuration:** https://developer.android.com/build
5. **Build from command line:** https://developer.android.com/build/building-cmdline
6. **App Bundles overview:** https://developer.android.com/guide/app-bundle
7. **Google Play target SDK requirements:** https://developer.android.com/google/play/requirements/target-sdk

Lưu ý: Google Play App Signing phân biệt app signing key và upload key; **upload reset không đồng nghĩa app signing key upgrade**. Với Play app signing key upgrade, hệ điều hành mới/cũ có thể nhận APK ký bằng khóa khác theo mô hình Play đang áp dụng — cần chứng cứ từ Play Console và thiết bị.

### 31.2. AOSP Security: signing scheme và rotation

1. **App signing security:** https://source.android.com/docs/security/features/apksigning
2. **APK Signature Scheme v2:** https://source.android.com/docs/security/features/apksigning/v2
3. **APK Signature Scheme v3:** https://source.android.com/docs/security/features/apksigning/v3
4. **APK Signature Scheme v3.1:** https://source.android.com/docs/security/features/apksigning/v3-1
5. **APK Signature Scheme v4:** https://source.android.com/docs/security/features/apksigning/v4

Theo tài liệu AOSP, v2 xuất hiện từ Android 7, v3 từ Android 9, v3.1 cải thiện rotation cho Android 13+; v4 liên quan incremental install sidecar. Các tình huống rotation phải xét SDK-targeted signers và proof-of-rotation, không rút gọn thành “một khóa mới thay tất cả phiên bản OS”.

### 31.3. Bảo mật keys, fingerprints và API providers

1. **Android Keystore system:** https://developer.android.com/privacy-and-security/keystore
2. **Android App Links:** https://developer.android.com/training/app-links
3. **Digital Asset Links specification:** https://developers.google.com/digital-asset-links/v1/getting-started
4. **Firebase Android setup:** https://firebase.google.com/docs/android/setup
5. **Google Maps SDK for Android:** https://developers.google.com/maps/documentation/android-sdk/get-api-key
6. **Google API key restrictions:** https://cloud.google.com/docs/authentication/api-keys
7. **OWASP MASVS:** https://mas.owasp.org/MASVS/
8. **OWASP Mobile Application Security Testing Guide:** https://mas.owasp.org/MASTG/

Các provider có thể yêu cầu **SHA-1, SHA-256, package name, OAuth client/config khác nhau** tùy API. Không nhập ngẫu nhiên SHA-256 của AAB để thay installed APK cert, không tắt provider checks vì fingerprint sai.

### 31.4. Checklist xác minh thông tin có thể thay đổi

| Thông tin | Ai xác minh | Bằng chứng |
| --- | --- | --- |
| Google Play App Signing policy/onboarding | Play release owner | Play docs + Console settings |
| Upload reset process | Play IAM/Security | Current reset docs/confirmation |
| App signing key upgrade applicability | Release/Security | Play settings + OS test |
| AGP/Build Tools/apksigner support | Android build owner | Versioned release notes |
| MinSdk-signature scheme compatibility | Android QA | apksigner verify + device install |
| Store migration/cross-store | Distribution owner | Supported path/update test |
| API fingerprints/App Links | Integration owner | Play cert + provider config + device |
| Key validity/algorithm requirements | Security/Release | Cert inspection + official docs |
| Keystore backup and custody | Security custodian | IAM/audit/restore drill |
| Existing data after update | QA/Data owner | Upgrade-in-place 1.000/200 tests |

### 31.5. Chứng cứ kiểm tra signing theo release

~~~text
Release: Field Inspection 1.9.0 / versionCode 1900
Artifact: android-fi-1900.aab (synthetic filename)
SHA-256 of artifact: COMPUTE_AT_BUILD
Upload certificate SHA-256: VERIFY_IN_PLAY
App-signing certificate SHA-256: VERIFY_IN_PLAY
Registered providers: VERIFY_AS_APPLICABLE
Supported OS test matrix: API 26/28/32/33+ where applicable
In-place upgrade from 1.8.0: NOT_RUN until executed
1000 records / 200 pending preserved: NOT_RUN until executed
Private keystore/password in logs/artifact: MUST_BE_ABSENT
Release approver and operator: PENDING_APPROVAL
Verification date: RECORD_ACTUAL_DATE
~~~

**Không dùng tên synthetic, placeholders hoặc bài học này để khẳng định một AAB đã được Google Play chấp nhận, một key đã được reset, hay một thiết bị đã nâng cấp thành công.** Đây là template phải điền bằng chứng thật.

## 32. Tổng kết

**Signing Android là cơ chế bảo vệ danh tính và tính toàn vẹn của ứng dụng khi cài đặt/cập nhật.** Nó khác mã hóa dữ liệu, khác kiểm tra quyền trên backend và khác việc Android Keystore bảo vệ refresh token lúc runtime. Trong pipeline phát hành, Java keystore/PKCS#12 hoặc hệ thống signer được phê duyệt giữ **private signing material**; certificate/fingerprint công khai được dùng để xác minh.

Với **Google Play App Signing**, phải phân biệt rõ **upload key** dùng xác thực AAB do đội phát triển nộp và **app signing key** dùng ký APK Play phân phối cho thiết bị. File upload certificate hoặc fingerprint không phải private key; `apksigner` xác minh **APK**, còn AAB là định dạng bundle. Các scheme v1/v2/v3/v3.1/v4 phục vụ các OS và khả năng khác nhau, không thể bật một scheme mới rồi giả nó tương thích mọi phiên Android.

Khóa upload có thể cần **reset qua Play** nếu mất/lộ và app đang sử dụng mô hình tách key; nâng **app signing key** là quy trình khác có tác động tới update continuity, Android OS cohorts và tích hợp Firebase/OAuth/App Links. Với APK tự ký/multiple stores, **khóa ký trên thiết bị và chuỗi signer compatible** phải được quản lý riêng; mất private signing key có thể chặn phát hành update. Tạo key mới với alias cũ hoặc tăng versionCode **không tự khôi phục danh tính ký**.

Bảo vệ keystore đòi hỏi **custody lâu dài, secret manager, quyền tối thiểu, CI trusted workflows, backup được thử, phê duyệt release, audit và incident recovery**. Không lưu private `.jks`/`.p12` hay passwords trong Git, logs, package assets hoặc email; không cho untrusted PRs dùng signing secret. Sau build phải kiểm **exact signed artifact**, certificate, package/version, store acceptance và **update-in-place**, không chỉ thấy Android Studio hiển thị “Build Successful”.

Mục tiêu cuối cùng là **bản phát hành có thể cập nhật an toàn mà không làm mất dữ liệu người dùng**. Với Field Inspection, bản 1.9.0 phải cập nhật từ 1.8.0 qua kênh đúng, giữ 1.000 records và **200 pending operations** của U7, không trộn U7/U8 và không yêu cầu uninstall để vượt signature mismatch. Một quy trình signing chỉ được coi hoàn thành khi có **bằng chứng, owner, backup/recovery và người nhận bàn giao đã xác nhận**.

Nguyên tắc ghi nhớ: **đúng khóa, đúng artifact, đúng kênh phân phối, đúng OS, bảo vệ private key và giữ nguyên dữ liệu khi nâng cấp**. Việc ký APK/AAB chỉ là một trong các cổng bảo đảm chất lượng nhưng là cổng **không thể bỏ qua** đối với sự tin cậy lâu dài của ứng dụng Android.
