# Mục đích code signing và xác minh nguồn ứng dụng

## 1. Code signing giải quyết bài toán nào trong vòng đời ứng dụng di động?

Một gói Android `APK` có thể chạy đúng chức năng, một gói iOS `IPA` có thể được thiết kế giao diện đẹp, nhưng người dùng và hệ điều hành vẫn cần biết: **những byte chương trình này có bị sửa sau khi bên sở hữu khóa ký đã ký hay không, chúng có thuộc danh tính được cho phép cài đặt/cập nhật hay không, và ai có thẩm quyền phân phối chúng?** Đó là phạm vi chính của **code signing** (ký số mã ứng dụng). Ký số không phải là mã hóa toàn bộ ứng dụng, không bảo đảm code không có lỗi và cũng không chứng minh người dùng đang đăng nhập là chủ sở hữu của mọi dữ liệu.

Bài **“Mục đích code signing và xác minh nguồn ứng dụng”** thuộc chương **“Ký và phân phối”** của module **MOBILE_APPLICATION_DEVELOPMENT**: thiết kế, kiểm thử và phát hành ứng dụng Android/iOS bằng SDK gốc, xử lý vòng đời, quyền, lưu trữ ngoại tuyến và công việc nền, đồng thời đánh giá khi nào giải pháp đa nền tảng phù hợp. Chữ ký số là **một ranh giới tin cậy** trong cả chuỗi nguồn → CI → binary → store → cài đặt → cập nhật; không thể thay bằng lời hứa “file tải từ đường dẫn quen thuộc”.

### 1.1. Fixture Delivery dùng trong bài

Ứng dụng **Delivery** (giả định, không có dữ liệu người dùng thật) có:
- Android package `com.example.delivery`; iOS bundle identifier `com.example.delivery`.
- Bản đang cài `2.4.0 (420)` và bản cập nhật `2.4.1 (421)`; Android dùng `versionCode` dạng số, iOS dùng `CFBundleVersion` theo định dạng của dự án. **Đây là hai tuyến phiên bản độc lập**, số giống chỉ để dễ học.
- Phát hành Android qua Google Play sử dụng **Play App Signing**: khóa **upload U1** để gửi AAB lên Play, khóa **app-signing S1** ký APK được phân phối. Fingerprint ký hiệu `FP-U1` và `FP-S1` chỉ là **nhãn tượng trưng**, không phải SHA-256 thực.
- Một tệp APK giả mạo cùng tên package nhưng được ký bằng khóa **X1** với fingerprint `FP-X1`, không nằm trong danh tính được dự án/Play cho phép.
- iOS dùng Team ID giả định `DEMO123456`, app identifier `DEMO123456.com.example.delivery`, chứng chỉ distribution và provisioning/entitlements đúng kênh; mọi dữ liệu đó là **fixture**, không phải chứng chỉ Apple hợp lệ.
- Nhân viên **A/`org-1`** quản lý đơn **73**, có `proof-73` dung lượng **18 MiB = 18.874.368 byte** và operation upload `op-73`. Nhân viên **B/`org-2`** chỉ quản lý đơn **91**. B không được xem chứng từ A; server ghi tối đa **một receipt `BB-73`** cho `op-73` kể cả retry.

Mọi test, lệnh và báo cáo bên dưới là **mẫu kiến thức, chưa chạy trên project thực**. Nếu một nhánh nói khóa, kênh hoặc thiết bị khác, đó là **tình huống độc lập**; không cộng số sự kiện giữa các nhánh.

### 1.2. Mục tiêu học tập

Sau bài, người học có thể:
1. Giải thích cơ chế chữ ký số: private key, public key/certificate, nội dung được bảo vệ và trình xác minh của OS.
2. Phân biệt **integrity**, **identity theo khóa**, **provenance phân phối**, **permission/capability** và **authorization dữ liệu**.
3. Xác định Android signing schemes `v1/v2/v3/v4` và công cụ `apksigner`/`jarsigner` đúng artifact.
4. Giải thích sự khác nhau giữa **Google Play upload key** và **app-signing key trên APK thiết bị nhận**.
5. Hiểu certificate fingerprint, signing continuity, rotation/upgrade, rủi ro mất khóa và quy trình phát hành nhiều store.
6. Hiểu Apple development/distribution certificates, Team ID, App ID, provisioning profiles, entitlements, Xcode archive/export và việc store xử lý chữ ký.
7. Kiểm binary/signing identity bằng CLI có evidence thay vì suy từ tên file hoặc logo.
8. Thiết kế CI bảo vệ khóa, xác minh artifact không đổi sau QA và lưu nguồn gốc có thể kiểm lại.
9. Phân biệt chữ ký cài đặt với **Play Integrity API/App Attest** và backend authentication/tenant authorization.
10. Đặt test âm cho giả mạo gói, certificate mismatch, thiết bị cũ, cập nhật, dữ liệu ngoại tuyến và quyền A/B.

## 2. Cơ chế chữ ký số ở mức mật mã: cái gì được ký và kiểm bằng gì?

Trong lược đồ ký số, bên ký giữ **private key** bí mật; hệ thống xác minh sử dụng **public key** cùng thông tin certificate/trust policy phù hợp. Một mô hình đơn giản:

~~~text
SOURCE + COMPILER + DEPENDENCIES + BUILD OPTIONS
                 |
                 v
             App binary
                 |
       hash / signed metadata
                 |
       sign using PRIVATE KEY
                 |
                 v
       Binary + signature + cert(s)
                 |
             Distribution
                 |
                 v
     OS/installer signature verification
       - bytes protected have not changed
       - signature matches public key
       - signer/chain/profiles/updates allowed
                 |
             install / reject
~~~

Trong thực tế Android APK v1/v2/v3/v4 và Apple Mach-O CodeDirectory có **quy tắc băm, vị trí chữ ký và metadata khác nhau**. Không mô tả việc ký đơn giản thành “mã hóa file bằng private key”; chữ ký là một phép tính xác thực mật mã theo thuật toán, và chỉ những phần định dạng được thiết kế đưa vào vùng ký mới được bảo vệ. `SHA-256` fingerprint của certificate khác với hash SHA-256 của **toàn bộ APK/IPA**.

### 2.1. Các thành phần thường bị nhầm

| Thành phần | Cần giữ bí mật? | Công dụng | Không chứng minh |
| --- | --- | --- | --- |
| Private signing key | **Có**, asset đặc quyền | Tạo chữ ký | Code không có bug |
| Public key | Không | Xác minh chữ ký | Bên nào thực sự sở hữu khóa nếu không có trust context |
| X.509 certificate | Thường không; tùy nền tảng trust model | Mang public key/metadata, liên kết identity | Cùng là “CA-issued” trên Android; Android app cert thường self-signed |
| Certificate fingerprint | Không | Nhận diện certificate/key tương ứng trong policy | Nội dung APK/IPA nào đã được ký nếu không verify |
| Artifact SHA-256 | Không | Kiểm bytes file có trùng manifest đã tin cậy | Ai đã ký file, file có an toàn hay không |
| Package/bundle ID | Không | Định danh app trong hệ sinh thái | Chỉ cần trùng tên là được phép update |
| Store listing URL | Không | Đường khám phá phân phối | Người dùng đã cài đúng artifact |
| Server auth token | **Có** | Xác thực phiên/người dùng | Binary được ký bởi khóa release chính thức |
| Attestation/assertion | Theo giao thức | Hỗ trợ đánh giá app/device runtime theo challenge | Thay được authorization hoặc toàn bộ cơ chế OS signing |

### 2.2. Ba phép kiểm độc lập

Giả sử tải một APK tên `delivery-421.apk` và manifest tin cậy ghi digest `D421`, signing cert fingerprint `FP-S1`.

1. **Integrity file:** tính SHA-256 file và đối chiếu `D421` từ **nguồn manifest tin cậy**. Nếu file đổi một byte, digest thường đổi; nhưng attacker có thể thay cả file **và manifest không được xác thực**.
2. **Signature verification:** dùng `apksigner verify` để kiểm APK có chữ ký hợp lệ cho Android API target, in certificate, đối chiếu `FP-S1`. Một APK ký bằng **X1** có thể tự có chữ ký **hợp lệ về mật mã** nhưng vẫn **không đúng danh tính Delivery**.
3. **Allowed distribution/provenance:** đối chiếu package/track, release manifest và store-managed signing; một APK sideload có certificate đúng vẫn không tự chứng minh nó được phát hành qua Play chính thức.

**Kết luận logic:** `signatureValid=true` là điều kiện về **chữ ký**, không đủ để suy `officialDistribution=true` hoặc `appSecure=true`.

## 3. Năm lớp “đáng tin” cần phân định khi nói về nguồn ứng dụng

1. **File integrity:** các byte đã kiểm trùng artifact được tham chiếu; SHA-256 có nguồn đối chiếu đáng tin.
2. **Cryptographic signer identity:** chữ ký verify qua certificate/public key tương ứng; Android thường dùng certificate app self-signed, Apple áp trust policy/certificate chain của nền tảng.
3. **Install/update continuity:** OS xét liệu gói có quyền thay thế app đã cài hay không, theo package/bundle và ký số/lineage cùng các quy tắc cụ thể.
4. **Authorized distribution:** Play/App Store/TestFlight/enterprise/MDM có quyền/track/approval phù hợp; nguồn tải và người vận hành là vấn đề riêng của transport/supply chain.
5. **Runtime/backend trust:** server yêu cầu authentication, authorization, schema validation, idempotency, và khi cần risk signal như Play Integrity/App Attest; một app được ký chính thức vẫn có thể gửi request trái quyền.

### 3.1. Ví dụ hai yêu cầu tưởng giống nhau

- “APK này có thể cập nhật Delivery trên thiết bị Android không?” → xem `packageName`, signing certificate/lineage, versionCode, install rules và phân phối.
- “Người dùng B có quyền xem chứng từ A không?” → backend tenant authorization, client owner-scoped cache/session epoch. **Không thể** trả lời bằng fingerprint chữ ký.

Nếu QA chỉ kiểm app ký đúng nhưng không test B→order73 trả 403, đó là **hai rủi ro chưa được liên kết**. Nếu app chống tamper thất bại trên một thiết bị bị can thiệp, server vẫn phải từ chối B đọc dữ liệu của A.

## 4. Threat model: ai đang cố làm gì với artifact mobile?

| Tác nhân/tình huống | Mục tiêu | Code signing giải quyết được gì? | Vẫn cần |
| --- | --- | --- | --- |
| Người sửa bytes APK trong quá trình tải | Cấy code hoặc đổi resources | OS từ chối nếu chữ ký vùng được bảo vệ sai | HTTPS, nguồn phân phối đáng tin |
| APK giả mạo package dùng khóa X1 | Cài/giả thương hiệu | Không thể update in-place app ký S1 theo quy tắc signing phù hợp | Official store, brand abuse, user guidance |
| Bên tấn công chiếm **private release key** | Ký bản độc hại trông đúng signer | **Không chặn được** nếu khóa bị lộ | HSM/vault, rotation/incident response, approvals |
| Nhà phát hành bị lộ upload key U1 | Upload artifact trái phép tới Play nếu có quyền bổ sung | Play vẫn dùng S1 cho distributed APK | Play Console IAM/MFA, revoke/reset U1, monitor releases |
| CI dependency bị cài backdoor trước khi ký | Binary độc hại được ký hợp lệ | Signature chứng minh **đúng signer ký**, không chứng minh source sạch | Dependency review, SCA, reproducible provenance |
| Mã độc dùng logo/tên giống app | Lừa tải từ website | OS policy phần nào phân biệt cert; user vẫn bị lừa | Domain/store verification và truyền thông |
| API bị gọi bằng script, không qua app | Truy cập dữ liệu trái quyền | Mobile app signature **không bảo vệ endpoint này** | Server auth/authorization, rate limits, replay controls |
| App chính thức chứa lỗi tenant isolation | B thấy ảnh A | Signature không ngăn bug | P0 privacy E2E/backend tests |
| Client sửa app để gửi phiên bản giả | Vượt min-build prompt | OS code signing có thể hạn chế cài, nhưng client request có thể bị giả | Server protocol/capability enforcement, optional attestation |
| Certificate/profile hết hạn trong CI | Build/IPA export thất bại | Công cụ signing xác minh trạng thái phù hợp | Expiry monitoring, policy/rotation |
| Keychain/Keystore không restore được sau reinstall | Mất quyền đọc dữ liệu local | Code signing không tự phục hồi encryption key | Data recovery design, backup/test |

### 4.1. “Có chữ ký hợp lệ” không đồng nghĩa “được tin là ứng dụng chính thức”

Android thường dùng **developer-controlled, self-signed certificates** để nhận diện ứng dụng. Bất kỳ ai cũng có thể tạo cặp khóa và ký **một APK của chính họ**; khi `apksigner verify` PASS với X1, kết luận chỉ là bytes phù hợp chữ ký X1. Để xác nhận **đây là Delivery chính thức** phải đối chiếu signer/lineage với **trust anchor độc lập**, ví dụ app-signing certificate đã lưu từ Play Console hoặc manifest release đã được bảo vệ; không dùng chính fingerprint mà APK không tin cậy tự khai là “đúng”.

Trên iOS, code signing có certificate identity, trust chain, provisioning và OS code-signing policy. Một executable bên thứ ba không thể tùy tiện ký và cài như App Store app chính thức chỉ bằng việc đặt đúng bundle ID. Nhưng **một app iOS được store phân phối vẫn có thể có bug hoặc phụ thuộc độc hại đã được ký**, nên QA và backend security không được bỏ.

## 5. Android bắt buộc ký APK như thế nào và khi cập nhật hệ thống kiểm gì?

Android yêu cầu APK được ký trước khi cài/cập nhật. Trong mô hình triển khai phổ biến, Package Manager kiểm chữ ký/định dạng phù hợp platform version rồi áp quy tắc cập nhật: **app identity (package)**, certificate/signing lineage theo nền tảng và versionCode/installer policy. Bản `com.example.delivery` ký X1 **không được tự thay thế** bản cùng package ký S1 nếu không có quan hệ rotation được OS chấp nhận.

### 5.1. Hai loại signing thường gặp

- **Debug signing:** Android Gradle Plugin/Android Studio thường tạo debug keystore để chạy/test. Khóa này **không** dùng làm signing identity production; có thể khác theo môi trường.
- **Release signing:** khóa có lifecycle, bảo vệ và governance; dùng cho Play upload hoặc tự phân phối APK tùy kênh, cần continuity và recovery plan.

Trong app triển khai qua Google Play với Play App Signing, **upload key** và **app-signing key** có thể là hai khóa khác nhau. **Không** dùng local upload certificate fingerprint để so với certificate của APK cuối được Play phân phối rồi kết luận “bị giả” chỉ vì chúng khác.

### 5.2. Cài ứng dụng mới khác với cập nhật app đã cài

~~~text
Thiết bị Android chưa cài com.example.delivery:
  - APK ký X1 có thể được cài bằng sideload khi policy/user cho phép
    (KHÔNG có nghĩa là ứng dụng chính thức của Delivery).

Thiết bị đã cài com.example.delivery ký S1:
  - APK ký S1 với versionCode mới: xét update constraints khác.
  - APK ký X1, không nằm trong signing lineage S1: expected reject
    cho update-in-place; không thay thế dữ liệu sandbox cũ.
  - App ký S2 có proof-of-rotation: phụ thuộc Android OS/API,
    signing lineage/capabilities và chính sách store.
~~~

**Không đề nghị người dùng “gỡ bản cũ để cài APK X1”** khi đang có chứng từ `proof-73` chưa đồng bộ. Gỡ ứng dụng có thể xóa sandbox/outbox 18 MiB và biến sự cố chữ ký thành mất dữ liệu.

## 6. Android APK Signature Schemes v1, v2, v3, v4

Android có nhiều cơ chế ký để hỗ trợ các OS versions và tối ưu cài đặt. Cần **hiểu đúng phạm vi** hơn là chỉ nhớ chữ “v4 mạnh nhất”.

| Scheme | Giới thiệu/hỗ trợ | Bảo vệ và mục đích | Điều cần tránh hiểu sai |
| --- | --- | --- | --- |
| **v1 (JAR signing)** | Android đời đầu | Ký các JAR entries theo cơ chế legacy | Một số ZIP metadata không được bảo vệ như v2 |
| **v2** | Android 7.0 / API24+ | APK Signing Block, bảo vệ phần lớn cấu trúc APK định nghĩa bằng digest/signature | Không đơn thuần “ký tên thư viện .so” |
| **v3** | Android 9 / API28+ | Gần giống v2 và thêm signing certificate lineage/proof-of-rotation | Rotation cần OS/platform compatibility và policy |
| **v3.1** | Các OS/SDK mới với key-rotation improvements | Hỗ trợ lựa chọn signer theo SDK range/rotation workflow | Không mặc định mọi API cũ nhận key mới |
| **v4** | Android 11 / API30+ | File `.idsig` riêng hỗ trợ incremental/streamed installation | **Cần v2/v3 bổ trợ**; không thay chữ ký APK nền |

Theo [AOSP: APK signing](https://source.android.com/docs/security/features/apksigning) và [v3](https://source.android.com/docs/security/features/apksigning/v3), rotation không được khuyến nghị cho Android 12/API31 trở xuống theo cơ chế v3, và các hành vi liên quan `checkSignatures` khác nhau theo API; do đó không thiết kế một phép đổi khóa rồi tuyên bố mọi thiết bị cũ đều update được. [AOSP: v4](https://source.android.com/docs/security/features/apksigning/v4) chỉ ra `v4` lưu ở `<apk name>.apk.idsig` riêng và phụ thuộc chữ ký v2/v3.

### 6.1. Kiểm algorithm/SDK theo artifact thật

Không chọn “bật v1/v2/v3/v4 hết” chỉ để thỏa một checklist chung; cấu hình phụ thuộc `minSdk`, signer, AGP/build tools và distribution method. CI cần kiểm **APK thực được phân phối** trên những API levels được hỗ trợ. Với AAB trên Play, Google có thể tạo nhiều split APKs; signing verification phải xem gói mà thiết bị nhận (và đúng app-signing certificate), không chỉ AAB upload.

### 6.2. Chữ ký sau khi ký rất dễ bị phá bởi việc “sửa ZIP”

Nếu workflow `zipalign`, chỉnh AndroidManifest.xml, inject resource hoặc repack APK **sau khi ký**, chữ ký v2/v3 có thể trở nên vô hiệu. Thứ tự cho APK manual signing thường là: đóng gói → align/chuẩn hóa theo toolchain → ký bằng `apksigner` → verify → **không sửa APK sau ký**. Với AGP nên ưu tiên pipeline signing chính thức; không tự thêm hậu xử lý binary mà không có kiểm chứng.

## 7. Android keystore, certificate và fingerprint: quản lý ba danh tính riêng

Một Android `.jks` hay `.keystore` chứa khóa riêng (thường cùng certificate và alias) để ký artifact. **Alias** là tên mục trong keystore, không phải package ID hoặc danh tính developer được Google bảo đảm. **Certificate fingerprint** như SHA-256 được tính từ certificate DER và thường dùng để đối chiếu signer với API provider hoặc Play Console.

| Trường | Ví dụ giả định | Ý nghĩa |
| --- | --- | --- |
| App package | `com.example.delivery` | Tên ứng dụng Android |
| Local upload keystore alias | `delivery-upload` | Chọn entry private key để ký AAB |
| Upload cert SHA-256 | `FP-U1` | Dấu vân tay certificate của khóa upload |
| Play app-signing cert SHA-256 | `FP-S1` | Certificate ký APK do Play phân phối |
| Unknown APK signer fingerprint | `FP-X1` | Đối tượng ký không được phê duyệt |
| AAB SHA-256 | `DIGEST-AAB-421` | Kiểm bytes AAB, **không là cert fingerprint** |
| Play-delivered APK SHA-256 | `DIGEST-APK-421-DEVICE-A` | Hash APK/split cụ thể cho thiết bị |
| `versionCode` | `421` | Nhận diện cập nhật, không là cryptographic key |

Các chuỗi `FP-*`/`DIGEST-*` trong bảng **không** phải mã băm hợp lệ; khi CI thật phải tính từ binary/certificate rồi gắn với manifest có nguồn gốc đáng tin. Một fingerprint certificate có thể ổn định qua nhiều builds, trong khi mỗi APK/AAB thay đổi sẽ có hash khác.

### 7.1. Tách certificate public và khóa bí mật

Google Play Console cung cấp certificate của upload key và app signing key để cấu hình API providers; **certificate có thể chia sẻ**, còn **private key không bao giờ được chia sẻ trong issue/ticket/log**. Một hệ thống liên kết OAuth/Firebase/Maps có thể yêu cầu package name + SHA-1/SHA-256 của **app signing certificate** chạy trên thiết bị, không phải upload certificate. Cấu hình sai gây lỗi đăng nhập/API khi phát hành qua Play dù debug build chạy tốt. <https://developer.android.com/studio/publish/app-signing>.

### 7.2. Tạo khóa không phải công việc cần chạy trong bài

Một ví dụ tham khảo cho môi trường phát hành đã được kiểm soát:

~~~bash
# Ví dụ tương tác trên máy xây dựng an toàn; không chạy thật trong bài.
# Không ghi passwords hay keystore private vào repository.
keytool -genkeypair \
  -keystore delivery-upload.jks \
  -alias delivery-upload \
  -keyalg RSA \
  -keysize 3072 \
  -validity 9125

# In thông tin public certificate đã có:
keytool -list -v \
  -keystore delivery-upload.jks \
  -alias delivery-upload
~~~

Công cụ có thể hỏi password qua bàn phím, và số ngày `9125` chỉ là **ví dụ policy nội bộ**; thuật toán/độ dài/độ hạn certificates phải theo guidance hiện hành và loại release. Không chuyển password sang tham số CLI nếu lệnh sẽ lộ trong logs/process list. Với Play-managed app signing, không tự nghĩ phải tạo khóa S1 private tại CI; thiết kế custody của S1 nằm ở mô hình Play đã chọn.

## 8. Google Play App Signing: hai chặng khác nhau của chữ ký

Theo [Android Developers: Sign your app](https://developer.android.com/studio/publish/app-signing), với mô hình Play App Signing hiện hành:

~~~mermaid
flowchart LR
  A["CI build Delivery 421 AAB"]
  U["Upload key U1 / signed AAB"]
  P["Google Play receives + verifies upload"]
  S["Play App Signing key S1"]
  D["Play generates/sends signed APK splits"]
  O["Android OS verifies installed APK"]
  A --> U --> P --> S --> D --> O
~~~

**Vai trò:**
- **Upload key U1**: dùng ký AAB (hoặc upload APK theo workflow có hỗ trợ) trước khi gửi Play. Google kiểm nguồn upload theo certificate và quyền truy cập Play Console.
- **App signing key S1**: Play dùng ký APK được cài trên thiết bị. Certificate/fingerprint của **S1** mới là định danh thiết bị thấy cho APK được Play phân phối theo cấu hình.
- **App Bundle AAB**: upload artifact phục vụ bundletool/Play tạo APKs theo thiết bị. AAB không phải file cài trực tiếp qua `adb install`.
- **Release/track authorization**: quyền Play Console/API credentials/approval; **không được suy** chỉ bằng việc file AAB ký đúng U1.

### 8.1. Ví dụ nhận diện đúng trên ba chặng

| Chặng | Artifact | Signer cần kiểm | Failure cần chặn |
| --- | --- | --- | --- |
| CI→Play | `delivery-421.aab` | `FP-U1` | Key khác U1 hoặc upload tài khoản/track sai |
| Play→thiết bị | Device-targeted APKs | `FP-S1` hoặc lineage được phê duyệt | APK X1 giả mạo; fingerprint không khớp |
| Thiết bị có build420→421 | APK từ Play, package same | Signing continuity S1, versionCode tăng | Không update in-place nếu signer mismatch |
| Kênh khác Play (nếu có) | APK theo nhà phân phối khác | Signer **đã được lập kế hoạch xuyên store** | “Cùng source SHA” nhưng key khác gây lỗi cập nhật |
| App security API | Runtime client identity signal | Package + **right signing certificate** | Chỉ đăng ký `FP-U1` làm OAuth/Maps lỗi |

Lưu ý đối với ứng dụng phát hành trước 2021 có các đường signing lịch sử: không tự áp mô hình U1/S1 cho mọi APK cũ. Phải inventory thực tế Play Console và install population trước khi kết luận.

### 8.2. Mất khóa upload khác mất khóa app signing

- **Upload key bị mất/compromised**: có thể yêu cầu **reset upload key** trong Play Console theo quy trình hỗ trợ và quyền tài khoản; không tự sửa AAB để Play chấp nhận X1.
- **App signing key compromise/upgrade**: cần thủ tục **app signing key upgrade** do Play hỗ trợ, tính tương thích API level và tập người dùng; không phải đổi một alias trong Gradle.
- **App tự phát hành ngoài Play với một khóa duy nhất**: mất private signing key có thể khiến các cập nhật không còn được nhận bởi người dùng cũ; có thể cần planned key rotation theo OS tương thích hoặc migration khó khăn.

Không gửi khóa private tới nhân viên hỗ trợ qua email/chat, không copy file `.jks` vào ZIP bug report.

## 9. Android AAB khác APK: công cụ ký và xác minh không được dùng lẫn

**AAB** là app bundle theo chuẩn phân phối; **APK** là gói Android được cài. Chúng có cấu trúc, cách ký và công cụ kiểm khác.

| Nhiệm vụ | AAB | APK |
| --- | --- | --- |
| Build bằng AGP | `:app:bundleRelease` | `:app:assembleRelease` |
| Dùng để cài trực tiếp vào thiết bị | **Không** | Có nếu compatible/signed |
| Ký trong workflow Play | Ký bundle với **upload key** bằng AGP hoặc JAR signing khi phù hợp | Play ký APK phân phối bằng **app-signing key** |
| Verify chữ ký | Công cụ JAR signing (`jarsigner -verify`)/bundle tooling phù hợp | `apksigner verify --print-certs` |
| So certificate với thiết bị | Upload cert U1 **không nhất thiết** giống runtime signer | So với S1 của signed APK Play |
| Mức kiểm ngoài chữ ký | package/manifest/track/bundle validation | versionCode, package, signature/lineage/install policy |
| Hash | Tính theo AAB bytes | Tính theo từng APK/split bytes |

**Không chạy `apksigner sign` để ký AAB**. Nếu dự án cần upload Play App Bundle, dùng AGP signing đúng cấu hình hoặc JAR signing theo quy trình tài liệu; rồi xác minh **upload keystore** và giao diện Play Console. `jarsigner -verify` trên AAB cũng không thay Play approval, target API policy hoặc entitlement phân phối.

### 9.1. Ví dụ build qua Gradle

~~~bash
#!/usr/bin/env bash
set -euo pipefail

# Chỉ trong protected release environment đã cấu hình signing.
# Không lưu secrets trong source/CI logs.
./gradlew --console=plain --no-daemon \
  :app:lintRelease \
  :app:testReleaseUnitTest \
  :app:bundleRelease \
  :app:assembleRelease

# Outputs thường tùy module/flavor:
# app/build/outputs/bundle/release/*.aab
# app/build/outputs/apk/release/*.apk
# Một "assembleRelease" PASS không chứng minh ký đúng U1/S1.
~~~

Task names/outputs khác nhau theo flavor và AGP; không bỏ qua lệnh bị thiếu bằng `|| true`. Một APK local signed bằng **upload key U1** không tự có cùng signer với Play-delivered APK signed bằng **S1**, nên không thể dùng local artifact này làm **ứng viên cập nhật trực tiếp** cho thiết bị đang cài bản Play S1.

## 10. Android `apksigner verify`: xác thực chữ ký trước khi tin fingerprint

Android SDK Build Tools cung cấp `apksigner` để ký/verify **APK**, hỗ trợ các signing schemes được định nghĩa và API levels. [Android Developers: apksigner](https://developer.android.com/tools/apksigner).

### 10.1. Lệnh kiểm chữ ký APK cụ thể

~~~bash
#!/usr/bin/env bash
set -euo pipefail

APK="artifacts/delivery-421-device.apk"
BUILD_TOOLS="$ANDROID_HOME/build-tools/REPLACE_VERIFIED_VERSION"

# Chỉ kiểm APK thật được lấy từ nguồn được phép.
"$BUILD_TOOLS/apksigner" verify \
  --verbose \
  --print-certs \
  "$APK"

# CI đọc exit code và certificate SHA-256 in ra,
# so với signed release manifest/Play signing cert.
# Không nhận một SHA-256 tự khai bên trong APK làm trust root.
~~~

Ở thực tế `apksigner verify` có cờ `--min-sdk-version`/`--max-sdk-version` để kiểm signature compatibility theo dải API (mặc định min lấy từ manifest theo tool), `--print-certs` để in certs và `-Werr` nếu policy coi warning là error. CI phải lưu tool version, output và exit status.

### 10.2. Tư duy fail-closed khi kiểm signer

~~~text
Input: APK B chưa tin, packageName = com.example.delivery
1. Verify APK signature with apksigner + supported SDK range.
2. Read actual certificate SHA-256 from verification output.
3. Verify package ID, variant, versionCode and expected channel.
4. Look up expected signer/approved signing lineage from a
   *trusted* Play/organization registry.
5. Compare B's signer against allowed identity for that channel.
6. If not match: REJECT or route to explicit rotation investigation.
7. If match: verify artifact SHA-256 against immutable release
   manifest; check testing/approval evidence before distribution.
8. Never conclude "secure code" or "server auth valid" from PASS.
~~~

**Thứ tự quan trọng:** một kịch bản “đã match fingerprint” trên một string không đáng tin nhưng không kiểm `apksigner` trước có thể bỏ qua file đã bị chỉnh sau khi ký. Ngược lại, chỉ chạy `apksigner verify` mà không đối chiếu **known-good signer** có thể nhận nhầm gói X1 đã tự ký đúng thuật toán.

### 10.3. Các dấu hiệu signature lỗi

| Quan sát | Khả năng | Cách xử lý |
| --- | --- | --- |
| `apksigner verify` exit nonzero | File hỏng, unsupported/invalid signature, scheme issue | Quarantine artifact; không publish |
| Verify PASS, signer `FP-X1` | APK được ký hợp lệ bằng khóa lạ | **REJECT** theo policy Delivery, điều tra nguồn |
| Verify PASS, signer `FP-U1` nhưng là Play-installed target | Đang so **upload** key với **app-signing** key | Truy Play-distributed APK/cert S1 |
| APK signed S1 nhưng versionCode không tăng | Cập nhật có thể bị OS từ chối | Sửa versioning, không xóa app data |
| APK signed S1 nhưng hash không bằng manifest | Artifact không phải candidate approved | Block release, điều tra packaging/rebuild |
| Verified signature nhưng package sai | Đúng chữ ký cho **ứng dụng khác** | Không áp vào Delivery |
| V4 `idsig` thiếu khi incremental install | Phải xem cơ chế cài đặt | V4 không thay v2/v3; dùng supported installer |
| Báo cáo vendor là “signature mismatch” | Có thể sai installer/cert lineage | Thu signer fingerprints thực, OS API và channel |

## 11. Signing continuity và thay khóa Android: đừng biến cập nhật thành mất dữ liệu

Nếu bản 420 được cài với signer S1, việc phát hành 421 ký với signer S2 có thể bị OS từ chối cập nhật nếu không có **lineage/rotation** được hỗ trợ. User có thể thấy yêu cầu “gỡ bản cũ rồi cài mới”, nhưng với Delivery điều đó nguy hiểm vì `proof-73` 18 MiB chưa đồng bộ có thể bị xóa khi uninstall.

### 11.1. Các loại thay khóa và sự khác nhau

- **Đổi khóa upload U1→U2** trong Play App Signing: thay credential cho chặng upload, **không nhất thiết** đổi app signing cert S1 trên thiết bị. Cần thủ tục xác minh của Play.
- **App signing key upgrade S1→S2**: thay signer mà thiết bị nhận trong một số trường hợp; tương thích tùy Play/OS/API/lineage. Với thiết bị không hỗ trợ cách upgrade, provider có thể tiếp tục một chiến lược signer cũ phù hợp.
- **APK sideload tự ký ngoài Play đổi S1→S2**: không thể giả Play giải quyết continuity; cần kiểm `apksigner rotate`/lineage tooling và API support thật, kèm test migration.
- **Đổi chứng chỉ iOS developer/distribution**: quy tắc cập nhật theo Apple trust/profile/team khác Android; không suy y hệt logic certificate fingerprint Android.

Theo [AOSP v3 signature scheme](https://source.android.com/docs/security/features/apksigning/v3), bằng chứng ký số về **chuỗi thay khóa** (*proof-of-rotation*) nằm trong signed data, cho phép hệ thống biết quan hệ giữa các certificate phiên bản. Nhưng tùy API range/capabilities, không tự kết luận toàn bộ devices cũ chấp nhận. Phải test **installed 420 S1 → update 421 S2** trên devices/OS/kênh thật; đây là **release migration test**, không chỉ unit test.

### 11.2. Không thử xử lý mismatch bằng uninstall

Nếu upgrade 421 fail do certificate X1, hành động an toàn là:
1. Chặn artifact X1 và điều tra pipeline/store source.
2. Đối chiếu signer S1 từ 420 và expected signer của 421; kiểm khả năng rotation chính thức.
3. Kiểm `versionCode`, package ID, split APKs, device OS API.
4. Duy trì **backup/recovery có phân quyền**, không đề nghị người dùng xóa app khi còn unsynced proof.
5. Nếu cần migration sang app ID mới, thiết kế app-to-app transfer **có xác thực, mã hóa và tenant-scope**, không nhầm nó với update-in-place.

## 12. Android nhiều nguồn phát hành và các tính năng phụ thuộc certificate

Một số nhóm phân phối vừa qua Google Play vừa qua enterprise/MDM hay alternative app stores. Nếu hai store ký cùng package bằng **hai app-signing keys khác nhau**, thiết bị có thể **không cập nhật qua lại** cùng package. Điều này phải được quyết định **trước release đầu tiên**: chọn chiến lược signing/custody xuyên stores và ghi rõ khả năng update giữa các kênh, không “fix” bằng cách đổi package name âm thầm.

### 12.1. API provider và signature-level permissions

- Các API ngoài ứng dụng có thể dựa trên package + signing cert fingerprints. Khi Play APK signer là S1, chỉ đăng ký fingerprint của U1 có thể làm OAuth/Maps/Firebase authentication setup thất bại.
- Android **signature permissions** có thể được cấp dựa trên quan hệ signing certificates/signing lineage phù hợp theo OS. **Không** coi bất kỳ app nào có tên package gần giống là cùng quyền.
- Legacy `sharedUserId` đã deprecated và có nhiều rủi ro compatibility; không dùng để thiết kế mới chỉ vì hai app cùng certificate.
- Khóa ký sử dụng ở nhiều app làm tăng blast radius khi bị lộ; không mặc định “dùng một key cho toàn bộ tổ chức” là an toàn.

### 12.2. Khi test trên cùng thiết bị có ba bản

~~~text
App đã cài: Delivery 420, package P, signer S1
Candidate A: Delivery 421, package P, signer S1
Candidate B: Delivery 421, package P, signer X1
Candidate C: Delivery 421, package Q, signer S1

A: có thể vượt signature continuity check, còn cần
   version code, OS/installer và data migration.
B: không có quan hệ rotation nên expected update-in-place reject.
C: package khác: là app identity khác, không phải update của P.
~~~

Phải test cả **update từ 420 có dữ liệu sandbox thật dạng synthetic** và fresh install. Một fresh install của X1 có thể thành công theo sideload policy, nhưng **không chứng minh cập nhật an toàn** của ứng dụng chính thức.

## 13. iOS code signing: hệ điều hành không chỉ kiểm một chuỗi fingerprint

Apple dùng cơ chế ký mã ứng dụng kết hợp **code signature trong Mach-O/bundle**, chứng chỉ và trust policy của nền tảng, **App ID**, **provisioning profile** trong các kênh yêu cầu profile và những **entitlements** cụ thể. iOS không cho chạy một app thiếu chữ ký hoặc chữ ký không hợp lệ theo policy của hệ điều hành. Một chữ ký đúng có thể chứng minh **code được ký bởi một identity được chấp nhận trong hoàn cảnh đó** và không bị sửa ở phạm vi bảo vệ; nó không khẳng định API backend an toàn hay tài khoản B có quyền đơn73.

Theo [Apple: Using the latest code signature format](https://developer.apple.com/documentation/xcode/using-the-latest-code-signature-format), App Store Connect xác minh chữ ký của binary được gửi rồi **ký lại bằng Apple identity** trước khi cho tải App Store/TestFlight. Vì vậy **không được** suy từ một certificate trong `.xcarchive` local rằng mọi byte/signature identity trong app đã tải từ App Store sẽ y hệt artifact CI.

### 13.1. Các thực thể iOS cần đặt đúng quan hệ

~~~text
Apple Developer Team (Team ID)
     |
     +-- App ID: prefix / bundle identity / capabilities
     |       |
     |       +-- com.example.delivery
     |       +-- permitted entitlements
     |
     +-- Development signing certificate/private key
     |       |
     |       +-- dev builds on registered test devices
     |
     +-- Distribution signing certificate/private key
     |       |
     |       +-- App Store Connect / Ad Hoc / enterprise
     |           workflows with distinct provisioning rules
     |
     +-- Provisioning profile (when distribution mode uses it)
             - App ID/allowed certificate(s)
             - environment, devices (for eligible modes)
             - entitlements, expiration
                |
                v
        Xcode Archive → Export/Sign → IPA
                |
       App Store / TestFlight / MDM
                |
                v
             iOS verify
~~~

Không phải mỗi IPA đều chứa mọi thành phần giống nhau. Provisioning profiles được nhúng/kiểm theo **kiểu phân phối**, ví dụ app từ App Store có chuỗi xử lý khác app development/ad hoc cài trực tiếp. Khi kiểm phải biết **file đang là archive, exported IPA hay binary người dùng nhận**.

### 13.2. Danh tính “Team ID + Bundle ID” quan trọng hơn tên file

App giả định có:
- `CFBundleIdentifier = com.example.delivery`;
- Apple Team ID fixture `DEMO123456`;
- application identifier entitlement giả định `DEMO123456.com.example.delivery`.

Nếu một người đặt tên `Delivery.app` cho binary ký bằng Apple Team ID khác và bundle ID khác, tên file **không** biến nó thành app của dự án. Nếu đúng bundle ID nhưng team/cert/profile/entitlements không hợp lệ, quá trình cài đặt, quyền capability hoặc cập nhật theo kênh có thể thất bại. Không cố suy iOS update continuity chỉ từ fingerprint một certificate vì trust chain và quy tắc phân phối của Apple khác Android.

## 14. Apple certificates và provisioning profiles: ai ký, ký cho mục đích nào?

Theo [Apple: Certificates overview](https://developer.apple.com/help/account/certificates/certificates-overview), chứng chỉ **development** giúp phát triển/test trên thiết bị trong điều kiện hợp lệ; chứng chỉ **distribution** phục vụ phát hành/upload. Quyền quản trị chứng chỉ thuộc vai trò trong Apple Developer Program. [Apple: App Store Connect provisioning profile](https://developer.apple.com/help/account/provisioning-profiles/create-an-app-store-provisioning-profile/) yêu cầu chọn đúng App ID và distribution certificate; Xcode có thể **quản lý signing tự động** nếu được cấp quyền.

| Asset | Development | Distribution | Bẫy cần kiểm |
| --- | --- | --- | --- |
| Certificate/private key | Apple Development | Apple Distribution (hoặc loại đúng channel) | Không dùng development cert để giả production signing |
| Provisioning profile | Development profile phù hợp thiết bị/Team | App Store Connect, Ad Hoc hoặc loại enterprise tương ứng | Không dùng profile một channel cho channel khác |
| App ID | Định danh app + capabilities | Cùng app identity đúng team/phân phối | Bundle ID mismatch |
| Device list | Thường liên quan dev/ad hoc modes | App Store distribution không phải whitelist UDID ad hoc | Không tuyên bố mọi profile chứa danh sách thiết bị |
| Entitlements | Phải khớp capabilities đang test | Phải khớp production capabilities | Push environment/Associated Domains/Keychain groups sai |
| Expiration/rotation | Dev builds có đời hạn | Phụ thuộc certificate/profile/trust rules | CI export fail, installed behavior khác nhau |
| Role và key custody | Dev accounts riêng/CI test | Protected release identities | Không copy private key ra artifact/report |

Một **certificate file `.cer`** chứa phần public/metadata không đồng nghĩa với **private key** của signing identity. Một **`.p12`** thường mang cả private key và certificate nên phải đối xử như secret. Không commit `.p12`, provisioning material có dữ liệu nhạy cảm hoặc App Store Connect API token vào Git, không in base64 lên CI logs.

### 14.1. Sơ đồ chọn signing asset

~~~text
"Mục tiêu là chạy iOS Simulator":
  -> development/simulator build theo Xcode toolchain; không phải
     bằng chứng signing/provisioning trên thiết bị vật lý.

"Mục tiêu là iPhone lab":
  -> Development signing, app/device/team/profile và
     capabilities đúng để cài trên physical device.

"Mục tiêu là Ad Hoc":
  -> đúng Ad Hoc distribution profile và thiết bị đủ điều kiện;
     không mặc định IPA cài được trên iPhone bất kỳ.

"Mục tiêu là TestFlight/App Store":
  -> archive/export/upload theo App Store Connect workflow,
     Apple review/distribution và store signing/trust policy.

"Mục tiêu là enterprise/MDM":
  -> signing, entitlement, certificate và quyền phân phối phù hợp;
     không dùng cách enterprise như đường tránh App Store policy.
~~~

## 15. Entitlements: quyền hệ thống được ký gắn với danh tính app

Một iOS app có thể yêu cầu **Keychain Sharing**, **App Groups**, **Associated Domains**, **Push Notifications**, **Background Modes** hoặc capability khác. Nhiều quyền cần App ID/configuration/profile phù hợp và entitlements được đưa vào **code signature**.

Theo [Apple Xcode build settings](https://developer.apple.com/documentation/xcode/build-settings-reference), `CODE_SIGN_ENTITLEMENTS` chỉ định file entitlement và `CODE_SIGN_STYLE` quy định automatic/manual management. Nhưng việc một file `Delivery.entitlements` nằm trong source **không có nghĩa binary đã được cấp quyền đó**: phải kiểm **signed entitlements trong final app**.

### 15.1. Một fixture entitlement khác môi trường

~~~xml
<!-- MẪU MINH HỌA, không phải entitlement production hợp lệ -->
<dict>
  <key>application-identifier</key>
  <string>DEMO123456.com.example.delivery</string>
  <key>com.apple.developer.team-identifier</key>
  <string>DEMO123456</string>
  <key>keychain-access-groups</key>
  <array>
    <string>DEMO123456.com.example.delivery</string>
  </array>
</dict>
~~~

Trong thực tế file entitlement có cấu trúc plist, một số keys được Xcode inject hoặc hệ thống điều chỉnh theo mode. **Không copy** một entitlement private/capability lạ vào plist với hy vọng OS sẽ chấp nhận: cần App ID/Team/profile/phê duyệt thích hợp. Không thêm App Groups để chia sẻ proof giữa các tài khoản; tenant isolation của Delivery vẫn là trách nhiệm ứng dụng/server.

### 15.2. Các khác biệt thường chỉ lộ khi ký bản release

- APNs development và production environment khác nhau theo app signing/distribution và setup provider; debug token không luôn dùng được production.
- Associated Domains/Universal Links cần entitlement, domain association và app signing identity phù hợp.
- Keychain access group sai có thể làm token migration sau update thất bại, dù UI compile vẫn chạy.
- App Group entitlement không đồng nghĩa dữ liệu an toàn cho mọi extension: extension cùng nhóm phải áp owner isolation.
- iOS app extensions/embedded frameworks là **nested signed code** với yêu cầu signer/entitlements riêng tùy loại; không được sửa file trong bundle sau ký.
- Xuất IPA bằng export options khác có thể thay signing/provisioning/entitlements; vì vậy **kiểm sau export**, không chỉ dựa vào archive trước khi export.

## 16. Xcode build, archive, export: chỗ nào đã ký và chỗ nào là binary phân phối?

Quy trình thường dùng:
1. Chọn **shared scheme, Release configuration và generic iOS device destination**.
2. Lấy signing assets từ keychain/quản lý automatic signing trong môi trường được ủy quyền.
3. Chạy `xcodebuild archive` tạo `.xcarchive` chứa app và artifacts như `dSYM`.
4. Chạy `xcodebuild -exportArchive` với `ExportOptions.plist` hợp lệ cho channel và ký khi export theo configuration.
5. Verify **exported IPA**, archive/dSYM UUID, bundle ID, Team ID, entitlements, certificate/provisioning và digest.
6. Gửi đúng IPA tới kênh App Store Connect/MDM, lưu immutable manifest và không “rebuild cùng SHA” sau QA mà không kiểm lại.

### 16.1. Lệnh minh họa trên macOS runner

~~~bash
#!/usr/bin/env bash
set -euo pipefail

# Chỉ chạy trong protected macOS release environment.
# Paths/Team/certificates/ExportOptions phải có thật,
# và KHÔNG lưu password/private key trong script.
xcodebuild -version

xcodebuild \
  -workspace "Delivery.xcworkspace" \
  -scheme "Delivery" \
  -configuration Release \
  -destination "generic/platform=iOS" \
  -archivePath "artifacts/Delivery-421.xcarchive" \
  archive

xcodebuild -exportArchive \
  -archivePath "artifacts/Delivery-421.xcarchive" \
  -exportOptionsPlist "ci/ExportOptions.plist" \
  -exportPath "artifacts/Delivery-421-export"

# Tách archive identity và final IPA identity:
shasum -a 256 "artifacts/Delivery-421-export/Delivery.ipa"
~~~

Ví dụ không cài certificates/CI dependencies, không có private signing assets thực, không khẳng định file `ExportOptions.plist` tồn tại. Không tự sinh một file profile hoặc signing key bằng cách đọc source khi chưa có authority; các assets phải được cấp bởi tổ chức. **Archive digest và exported IPA digest khác nhau là bình thường**, vì chúng là artifacts khác loại. Dùng manifest **archive ID → export config → final IPA hash**, không yêu cầu hai hashes bằng nhau.

## 17. Xác minh iOS signing bằng `codesign` và provisioning metadata

macOS có `codesign` để hiển thị/kiểm code signatures. Khi điều tra, chọn binary **đúng source** (archive/exported IPA/installed binary) và OS/toolchain. Tệp `.ipa` thường là ZIP chứa `Payload/<App>.app`; để đọc bằng `codesign` cần giải nén vào **thư mục tạm đã kiểm soát**, không biến tên file trong archive chưa tin cậy thành path traversal hoặc tự chạy binary.

### 17.1. Mẫu lệnh verify app trong archive đã được xác thực nguồn

~~~bash
#!/usr/bin/env bash
set -euo pipefail

APP="artifacts/Delivery-421.xcarchive/Products/Applications/Delivery.app"

# Verify signature of this code object (exit code matters).
codesign --verify --strict --verbose=2 "$APP"

# Display signer and code identity metadata:
codesign -dv --verbose=4 "$APP" 2>&1

# Print entitlements embedded in signed executable/app bundle;
# flags/output differ by macOS/Xcode version, check "codesign -h".
codesign -d --entitlements :- "$APP" 2>&1

# Verify embedded dynamic frameworks/extensions separately
# according to project inventory, rather than assuming a
# main-app-only check proves all nested content.
~~~

**Lưu ý:** lệnh trên đọc bản **trong archive**, chưa chứng minh final IPA export giống nó. Với final IPA, phải giải nén an toàn và kiểm lại app bundle/nested code, identity và digest. Có thể dùng `codesign --verify --deep --strict ...` cho một số kiểm rộng, nhưng Apple/cộng đồng kỹ thuật khuyến cáo cẩn trọng việc dựa chỉ vào `--deep` hoặc dùng `--deep --force` để *ký lại hàng loạt* thay cho quản lý nested code đúng thiết kế; CI nên kiểm rõ **từng signed code object cần thiết**.

### 17.2. Provisioning profile xem khi có trong artifact

~~~bash
# Nếu app signing mode chứa embedded.mobileprovision:
security cms -D \
  -i "Payload/Delivery.app/embedded.mobileprovision"

# Trong dữ liệu decode, đối chiếu TeamIdentifier,
# ApplicationIdentifierPrefix, Entitlements,
# ExpirationDate, ProvisionedDevices/ProvisionsAllDevices
# chỉ khi các fields đó áp dụng cho kênh đang kiểm.
~~~

Không phải mọi final App Store-distributed app đều có đúng `embedded.mobileprovision` mà developer IPA ban đầu có. Không xem missing field trong một hình thức phân phối **hợp lệ** là bằng chứng giả mạo khi chưa đối chiếu đúng trust model. `security cms` kiểm/giải profile container; **không tự chứng minh** final code signature, upload authorization hay user auth.

### 17.3. Hai phép kiểm ký số khác nhau

| Kiểm | Kết quả cho | Không cho |
| --- | --- | --- |
| `codesign --verify` | Code object có chữ ký hợp lệ theo tool/policy đang kiểm | Chắc chắn app được Apple duyệt/distributed |
| `codesign -dv` | Identifier, TeamIdentifier, authority information có thể đọc | Server B→73 auth được phép |
| Signed entitlements inspection | Quyền/capabilities khai báo trong app ký | Actual backend push/Universal Link cấu hình đúng |
| Provisioning profile inspection | Allowed app/team/certs/devices theo channel (khi áp dụng) | Thay full code signature verification |
| IPA SHA-256 vs manifest | File bytes chưa đổi so nguồn tham chiếu tin cậy | App có lỗ hổng hay không |
| App Store Connect receipt/approval | Store đã nhận/chấp nhận phát hành theo trạng thái | Từng user device đã cài build mới |

## 18. Kênh phân phối iOS và hệ quả đối với “nguồn chính thức”

| Kênh | Ai quản lý cài đặt | Signing/provisioning liên quan | Bài test quan trọng |
| --- | --- | --- | --- |
| Xcode development device | Developer/Xcode + iPhone đã được phép | Development cert/profile theo Team | Cài/chạy trên device đích |
| Xcode Simulator | macOS/Xcode simulator | Simulator code signing/trust khác device | Không giả test signing production |
| Ad Hoc | Nhà phát hành cho thiết bị đủ điều kiện | Distribution signing + device profile | Device allowlist/profile expiration |
| TestFlight | App Store Connect/TestFlight | Submission distribution workflow, Apple processing | TestFlight entitlement/APNs/auth flows |
| App Store production | Apple App Store + user/store account | App Store Connect approval/Apple signature trust | App Store installed build, auth redirects, migration |
| Managed enterprise/MDM | Organization/device management | Enterprise/distribution policy phù hợp | Trust/profile/device policy/renewal |
| App Clip/extension | Host app/OS/store theo loại | Nested code identity/entitlements/profile | Đúng App ID, Team/capability và data group |

**Không suy** từ một Developer Team certificate có thể ký IPA “cài được cho mọi iPhone”. Phân phối ra ngoài App Store bằng Ad Hoc hoặc enterprise có chính sách/điều kiện khác; sử dụng sai channel có thể gây không cài được, vi phạm điều khoản hoặc cập nhật gián đoạn. Kênh chính thức phải được xác minh bằng **cấu hình nhà phát hành + Apple workflow + signing evidence**, không bằng logo.

### 18.1. Chứng chỉ iOS hết hạn có làm mọi app đã cài lập tức chết?

Không trả lời bằng một mệnh đề tuyệt đối. Hành vi phụ thuộc **kênh phân phối, certificate/profile type, OS validation rules và thời điểm**. Development/Ad Hoc/enterprise builds có các ràng buộc khác App Store-distributed apps; App Store Connect xác minh và ký lại theo quy trình. Khi certificate/profile sắp hết hạn, team phải test **đường export/upload/install/update cụ thể**, theo dõi hạn và quy trình renew/revoke, không tự khẳng định “mọi app production lập tức hết chạy vào đêm certificate hết hạn”.

## 19. iOS update continuity, Keychain và App Groups: ký đúng vẫn cần kiểm dữ liệu

Một iOS update bình thường của **cùng ứng dụng và channel phù hợp** được kỳ vọng giữ lại sandbox/local data theo mô hình cập nhật của nền tảng; tuy nhiên thay Team ID/App ID/bundle ID, Keychain access groups, provisioning hoặc chuyển kênh phân phối có thể gây lỗi cài/cập nhật hay truy cập dữ liệu. Không thiết kế migration dữ liệu dựa trên khẳng định **tất cả trường hợp** giữ sandbox/Keychain giống nhau.

### 19.1. Một ví dụ Delivery có signing đúng nhưng dữ liệu vẫn lỗi

~~~text
Build420:  Team ID DEMO123456, bundle com.example.delivery
           Keychain group DEMO123456.com.example.delivery
           pending proof-73 encrypted; owner A/org-1

Build421:  Team ID DEMO123456, same bundle
           BUG: entitlement Keychain group đổi thành group khác

Kết quả có thể:
  - 421 được ký/cài theo kênh hợp lệ,
  - nhưng token/key từ Keychain group cũ không truy cập được;
  - upload pending op-73 bị kẹt dù binary signing verified.
~~~

**Cần test** continuity của Keychain item, encryption key access, app-private file availability, DB migration và account isolation trên signed distribution build thực. Nếu user B login sau nâng cấp, không được lấy khóa/token A ra giải file A chỉ vì Keychain group có quyền truy cập.

### 19.2. Những trường hợp cần release gate riêng

- `CFBundleIdentifier` đổi: thường là ứng dụng khác, cần chiến lược transfer riêng.
- Developer Team/App ID prefix đổi: ảnh hưởng Keychain/app groups và quyền ký; cần quy trình transfer/migration của Apple phù hợp, không xem chỉ là thay string.
- App extension thêm App Groups: kiểm host app và extension chỉ chia sẻ dữ liệu đã được phép, không mở toàn bộ local evidence.
- Provisioning/certificate renewal: test archive/export/install/upgrade, không suy profile cũ “không quan trọng”.
- TestFlight→App Store và Ad Hoc→store: có thể khác build/signature/distribution behavior; test kênh thực.
- Reinstall thay vì update: app sandbox/data/attestation keys có thể thay hoặc mất; tuyệt đối không đề nghị uninstall khi còn proof chưa ACK.
- Device restore/migration: Keychain/Data Protection và file backup rules có giới hạn; cần dữ liệu tổng hợp để test.

## 20. Play Integrity và Apple App Attest không thay được code signing khi cài đặt

Một server xử lý `proof.upload` có thể muốn kiểm khả năng request đến từ app chính thức trong môi trường phù hợp. Nhưng **chữ ký binary được OS verify lúc cài/chạy** khác **runtime attestation/assertion mà backend kiểm**.

| Hệ | Cơ chế | Bên xác minh | Không thay thế |
| --- | --- | --- | --- |
| Android `apksigner`/Package Manager | Kiểm chữ ký trên APK và update continuity | OS/installer và CI checker | Google Play source verification, backend auth |
| **Play Integrity API** | Token/signal về app recognition/device/account environment theo yêu cầu và policy | Backend kiểm token từ Google/protocol | Signature installation, server tenant auth, mọi loại gian lận |
| iOS `codesign`/code signing trust | Xác minh bundle/Mach-O và entitlements/profile | Apple OS và CI tools | Server security policy |
| **Apple App Attest** | Sinh device-backed key, attestation và request assertions gắn challenge | Backend kiểm Apple attestation và signatures/counters | OS install signing, authorization, khả năng hoạt động trên mọi thiết bị |
| Backend access token | Xác thực user/session | Backend auth middleware | App binary provenance |
| Tenant/data rules | Bị giới hạn A/org-1 vs B/org-2 | Backend resource authorization | Rủi ro app bị chỉnh sửa/trang giả |

[Apple: Validating apps that connect to your server](https://developer.apple.com/documentation/devicecheck/validating-apps-that-connect-to-your-server) hướng dẫn App Attest gắn key với ứng dụng, kiểm attestation và challenge/counter/assertions. [Apple: Establishing your app's integrity](https://developer.apple.com/documentation/devicecheck/establishing-your-app-s-integrity) nhấn mạnh không thể dùng **client app logic** để tự chứng minh an toàn nếu app bị can thiệp, và cần xử lý thiết bị **không hỗ trợ**. Với Android, [Play Integrity overview](https://developer.android.com/google/play/integrity/overview) mô tả một lớp tín hiệu rủi ro để quyết định ở backend.

### 20.1. Attestation nên là tín hiệu nhiều lớp

~~~text
Client → TLS → API Gateway
             |
             +-- validate auth token/user session
             +-- verify tenant ownership of order/proof
             +-- enforce API/protocol schema and idempotency
             +-- optional Play Integrity/App Attest risk check:
             |     server-supplied fresh challenge/request binding,
             |     token authenticity, app identity, freshness,
             |     device/risk signal according to policy
             |
             +-- allow or reject protected operation
~~~

**Không coi** Play Integrity PASS là chứng cứ B được xem order73. **Không coi** App Attest FAIL trên thiết bị unsupported là bằng chứng người dùng độc hại mà không có policy/fallback; và cũng không chấp nhận một “attestation passed” string do client tự gửi mà backend không xác minh bằng mật mã.

### 20.2. Replay và phiên bản cũ

Một attestation token/counter/request binding phải theo hướng dẫn provider; server cần tránh replay và kiểm đúng app identity/env trong verification. Khi app420 không còn hỗ trợ giao thức upload cũ, một attestation thành công **không cấp quyền vượt min protocol**. Ngược lại, app421 có chữ ký hợp lệ nhưng B cố upload proof của A phải bị 403 theo tenant authorization.

## 21. Ký số trong CI/CD: khóa ký là quyền phát hành, không phải file tiện ích

Một script `gradle bundleRelease` hoặc `xcodebuild -exportArchive` được chạy trong CI sẽ tiếp xúc với khóa hoặc credential có quyền tác động đến sản phẩm. **Ranh giới quan trọng nhất:** code từ PR chưa được tin cậy không được thực thi trong job đã cấp bí mật ký số hoặc quyền upload production.

### 21.1. Chính sách bảo vệ bí mật

- Dùng **protected release environments**, approval theo vai trò, branch/tag protection và IAM tối thiểu.
- Đối với Play, tách upload private key U1 khỏi Play Console API credential; **có U1 chưa đủ** để được phép xuất bản track nếu không có quyền console, nhưng rò cả hai nguy hiểm.
- Đối với Apple, `.p12`/private key, provisioning assets, App Store Connect API key và keychain credentials được cấp cho **macOS protected job** có quyền.
- Không ghi `.jks`, `.p12`, App Store Connect `.p8`, mật khẩu, private key PEM/base64 vào Git, job logs, `.xcresult`, Gradle cache hoặc untrusted PR artifacts.
- Không tự động in `env` hay chạy `set -x` trong job có secrets; masking log chỉ là một lớp hỗ trợ, không chặn mã độc trong job đọc secrets.
- Cân nhắc HSM/KMS/managed signing hoặc signing service để **giới hạn nơi private key xuất hiện**, theo khả năng toolchain/provider.
- CI runners ephemeral, cache isolation, log retention và access audit; nghiêm cấm restore privileged artifacts vào job PR từ fork.
- Theo dõi hạn certificate/profile, quyền Apple Developer Team, key rotation và incident rollback plan.
- Tách **khóa thử nghiệm** khỏi **production**; không upload APK debug/IPA dev-signed vào track chính thức.

### 21.2. Ví dụ pipeline có cổng xác minh trước và sau ký

~~~mermaid
flowchart TD
 A["Protected source commit + lockfiles"]
 B["Android/iOS lint, tests, SCA and security review"]
 C{"All required gates PASS?"}
 D["Protected release runner + restricted signing keys"]
 E["Sign AAB or archive/export IPA"]
 F["Verify signer, package/bundle, entitlements"]
 G["Read final binary digest + signing evidence"]
 H["Immutable release registry / manifest"]
 I{"Approval + provenance verified?"}
 J["Upload exactly approved artifacts"]
 K["Store processing / distributed signature checks"]
 X["FAIL/BLOCKED; never fake PASS"]
 A --> B --> C
 C -->|Yes| D --> E --> F --> G --> H --> I
 C -->|No| X
 I -->|Yes| J --> K
 I -->|No| X
~~~

**Bất biến:** sau khi ký và kiểm, **không rebuild cùng Git SHA** rồi upload artifact khác nếu chưa tái kiểm; binary hash và signer cuối là bằng chứng cho artifact cụ thể, không cho dòng source chung. Android Play-generated APK và iOS App Store-re-signed app **có thể** có signature/bytes khác artifact upload; manifest phải ghi **đúng quan hệ chuyển đổi bởi store**, không buộc bytes từ các chặng bằng nhau.

### 21.3. “Ký đúng” vẫn cần test QA release

App release được ký hợp lệ nhưng chưa chắc:
- R8/ProGuard minification giữ serialization/reflection đúng;
- iOS Associated Domains/Keychain/APNs entitlements đúng;
- Android SHA-256 fingerprint đăng ký với OAuth/API provider đúng S1;
- offline proof file/DB migration không mất;
- WorkManager/background URLSession được khôi phục qua app update;
- ký xong nhưng upload track/Apple Team sai;
- MDM sideload và store app update in-place tương thích.

Vì vậy các cổng **signing verification** và **functional security testing** đều bắt buộc theo release policy; không lấy gate này thay gate kia.

## 22. Software supply chain: app hợp lệ có thể chứa mã độc trước khi ký

Code signing bảo vệ binary **sau bước ký**, không đánh giá đạo đức/mức an toàn của compiler, plugin Gradle, package SwiftPM, C++ SDK, signing job script hay upload service. Nếu dependency độc hại đã được liên kết vào app trước signing, nó vẫn nằm trong **binary được ký hợp lệ**.

### 22.1. Những thành phần đầu vào cần gắn provenance

| Thành phần | Android | iOS | Kiểm soát |
| --- | --- | --- | --- |
| Source revision | Git commit/tag | Git commit/tag | Protected full SHA |
| Compiler/toolchain | JDK/Gradle/AGP/Kotlin/NDK | macOS/Xcode/Swift | Pin/record actual |
| Dependencies | Gradle lock/verification, native AAR/.so | SwiftPM `Package.resolved`, XCFramework/CocoaPods lock | Versions/checksums/vendor |
| Build variant | `release`/flavor/ABI | Scheme/Release/config/platform | Manifest exact inputs |
| Signing authority | U1/Play S1/local APK key | Team ID/cert/profile/App Store | Identity and custody |
| Output | AAB/upload and APK splits | XCArchive/exported IPA/App Store | Digest and processing lineage |
| Crash diagnostics | R8 mapping, unstripped ELF Build IDs | dSYM Mach-O UUID per image | Exact build retention |
| Approval/evidence | Tests/scan/upload receipt | XCTest/xcresult/upload receipt | Audit + immutable registry |

**SHA-256 match** chỉ có ích khi bên đối chiếu lấy expected digest từ manifest đã xác thực. Một manifest do cùng attacker có quyền thay file upload tạo ra sẽ không là trust anchor. Khi có thể, dùng signed provenance/attestations, separation of duties, auditable CI run IDs và registry immutable/retention.

### 22.2. Không nhầm ba loại hash/certificate

~~~text
SHA-256(APK bytes)              = artifact integrity digest
SHA-256(certificate DER bytes)  = signing certificate fingerprint
ELF Build ID / Mach-O UUID      = identity of compiled native image

Các giá trị này KHÔNG thay được nhau.
Ví dụ: cùng signing certificate S1 ký hai APK420/421;
       certificate fingerprint có thể giống,
       APK SHA-256 khác và native Build IDs khác.
~~~

Không chọn R8 mapping hoặc dSYM của bản 421 để giải crash 420 chỉ vì app dùng **cùng signing key**. Native symbols nhận diện bằng ELF Build ID/Mach-O UUID; code signing giải bài toán khác.

## 23. Release manifest bất biến: nối bằng chứng chữ ký với artifact và nguồn

Một manifest release nên được CI tạo từ **actual file bytes và tool outputs**, không điền `PASS` thủ công:

~~~json
{
  "schemaVersion": 1,
  "releaseId": "delivery-2.4.1-421",
  "sourceRevision": "REPLACE_VERIFIED_GIT_SHA",
  "android": {
    "packageName": "com.example.delivery",
    "versionCode": 421,
    "channel": "play-production",
    "uploadAabSha256": "REPLACE_REAL_AAB_DIGEST",
    "uploadCertificateSha256": "REPLACE_REAL_FP_U1",
    "playSigningCertificateSha256": "REPLACE_REAL_FP_S1",
    "playDistributedPackageEvidence": "NOT_VERIFIED",
    "r8Mapping": "REPLACE_IF_MINIFIED",
    "nativeBuildIds": "REPLACE_IF_NDK_ENABLED"
  },
  "ios": {
    "bundleId": "com.example.delivery",
    "build": "421",
    "teamId": "DEMO123456",
    "channel": "app-store",
    "archiveId": "REPLACE_ARCHIVE_ID",
    "exportedIpaSha256": "REPLACE_REAL_IPA_DIGEST",
    "exportSigningEvidence": "NOT_VERIFIED",
    "dSymUuids": "REPLACE_REAL_PER_IMAGE_UUIDS",
    "storeProcessingEvidence": "NOT_VERIFIED"
  },
  "requiredTests": {
    "signatureAndInstall": "NOT_RUN",
    "updateWithPendingProof": "NOT_RUN",
    "accountIsolation": "NOT_RUN",
    "backendIdempotency": "NOT_RUN"
  },
  "approvals": [],
  "decision": "NO_GO_UNTIL_EVIDENCE"
}
~~~

Những chuỗi `REPLACE_*`, `NOT_RUN` và Team ID fixture **không phải dữ liệu release thật**. Với App Store/Play, phân biệt **signature của artifact upload** và **chữ ký store-distributed binary**; một file manifest không được phép tự tuyên bố hai chặng đã xác minh khi mới upload.

### 23.1. Quy trình chứng minh một file đã được approve

1. CI build từ protected SHA và khóa toolchain/deps.
2. Chạy required tests/static analysis/security gates, lưu reports và statuses.
3. Protected signer tạo AAB/IPA (hoặc archive/export).
4. Kiểm file exists, signature verify, certificate/Team/app ID, entitlements, bundle version và vulnerability/provenance policy.
5. Tính SHA-256 **của final upload artifact**.
6. Ghi release manifest và store/registry object URI theo immutable version key.
7. Phê duyệt dựa trên **đúng digest** và test evidence.
8. Job upload tải chính artifact từ registry và kiểm hash **trước upload**, không rebuild.
9. Lưu Play/App Store upload processing result và (nếu khả thi) bằng chứng installed/distributed signer.
10. Khi điều tra crash, khớp native image ID với symbols lưu theo build; khi điều tra nguồn, so signing identity với trusted policy.

## 24. Signing và dữ liệu ngoại tuyến: hai bảo đảm độc lập nhưng cùng một bước update

Khi Delivery 420 được ký S1 đã cài và A còn `proof-73` **18 MiB = 18.874.368 byte**, một update 421 cùng package/signing identity đúng phải bảo đảm không bỏ qua **migration/session/isolation tests**. Code signing **không** tự:
- giữ mọi file nếu người dùng **uninstall** thay vì update;
- migrate Room/Core Data/SwiftData schema;
- giữ token Keychain/Keystore khi entitlement/access group sai;
- bảo vệ asynchronous callback của A khỏi cập nhật UI B;
- đảm bảo upload exactly-once; network có thể retry, server cần idempotent `op-73`;
- cấp quyền B đọc order73; backend B→73 phải trả 403.

### 24.1. Kịch bản có hai nhánh tách biệt

~~~text
Nhánh A — update hợp lệ:
Device: Delivery 420 ký S1 / iOS Team DEMO123456
Owner: A/org-1, op-73, proof-73 staged, chưa ACK
CI: Build 421 signed/verified đúng identity, migration tested
User: update in-place qua channel được phép
App421: migrate DB, reauthenticate A nếu cần, reconcile op-73
Server: one BB-73 receipt, no data loss

Nhánh X — giả mạo APK:
Device: Delivery 420 ký S1, pending proof
URL lạ: "Delivery421.apk", package giống, signer X1
apksigner verify: PASS (signature of X1 only)
Expected: official-signer policy REJECT; update-in-place blocked
Unsafe suggestion: uninstall 420 rồi sideload X1 (KHÔNG LÀM)
~~~

**Hai nhánh độc lập**, không cộng số receipts giữa chúng. Với iOS, một binary từ developer/team khác cũng không biến thành bản cập nhật chính thức bằng cách đặt tên giống nhau; sử dụng kênh/provisioning trust đúng Apple.

### 24.2. Khi khách hàng báo “không cập nhật được vì lỗi chữ ký”

- Ghi platform, installed build, package/bundle, installer/channel, OS, signing identity của binary đang cài nếu OS/tooling cho phép, candidate signing identity và exact error.
- Không hỏi họ gửi private keystore/certificate `.p12`/token về support.
- Không bảo gỡ app nếu có chứng từ chưa upload.
- Truy CI/store release manifest, xác minh certificate U1/S1 đúng kênh hoặc Apple Team/signing/entitlement.
- Nếu cần thay signing key chính thức, làm theo protocol key upgrade và test population/devices.
- Bảo vệ tính đúng ứng dụng: test giữ `op-73`/proof18MiB, account B isolation và backend idempotency riêng với signature fix.

## 25. Kotlin/JUnit: bộ kiểm danh tính signer của APK trong release pipeline

Ví dụ sau là **pure Kotlin policy gate** dùng ở bước tổng hợp evidence của CI. Nó **không tự giải chữ ký APK** và không được dùng làm “chống sửa ứng dụng” chỉ bằng so một string trên client. Trước khi gọi, CI phải:
1. thực thi `apksigner verify` và xác minh exit code trên artifact **thật**;
2. trích package, versionCode, certificate SHA-256 và artifact digest từ công cụ đáng tin;
3. lấy expected package, channel, signer và digest từ **manifest/registry đã xác thực**, không từ APK đang kiểm;
4. không coi ký S2 là đúng chỉ vì cùng product name trừ khi đã validate **rotation/lineage** theo OS/store.

### 25.1. Gate “fail closed”

~~~kotlin
enum class AndroidSignatureCheck {
    MATCH,
    SIGNATURE_INVALID,
    EVIDENCE_MISSING,
    PACKAGE_MISMATCH,
    CHANNEL_MISMATCH,
    SIGNER_MISMATCH,
    VERSION_MISMATCH,
    ARTIFACT_MISMATCH
}

data class ApkSignatureEvidence(
    val packageName: String,
    val channel: String,
    val cryptographicVerificationPassed: Boolean,
    val certificateSha256: String,
    val versionCode: Long,
    val artifactSha256: String
)

data class ApprovedApkRelease(
    val packageName: String,
    val channel: String,
    val allowedSignerFingerprints: Set<String>,
    val versionCode: Long,
    val expectedArtifactSha256: String
)

fun verifyApprovedApk(
    evidence: ApkSignatureEvidence?,
    approved: ApprovedApkRelease
): AndroidSignatureCheck {
    if (evidence == null) {
        return AndroidSignatureCheck.EVIDENCE_MISSING
    }
    if (!evidence.cryptographicVerificationPassed) {
        return AndroidSignatureCheck.SIGNATURE_INVALID
    }
    if (evidence.packageName != approved.packageName) {
        return AndroidSignatureCheck.PACKAGE_MISMATCH
    }
    if (evidence.channel != approved.channel) {
        return AndroidSignatureCheck.CHANNEL_MISMATCH
    }
    val signer = evidence.certificateSha256.trim()
    if (signer.isEmpty() ||
        evidence.artifactSha256.isBlank() ||
        approved.expectedArtifactSha256.isBlank()
    ) {
        return AndroidSignatureCheck.EVIDENCE_MISSING
    }
    if (approved.allowedSignerFingerprints.none {
            it.equals(signer, ignoreCase = true)
        }
    ) {
        return AndroidSignatureCheck.SIGNER_MISMATCH
    }
    if (evidence.versionCode != approved.versionCode) {
        return AndroidSignatureCheck.VERSION_MISMATCH
    }
    if (!evidence.artifactSha256.equals(
            approved.expectedArtifactSha256,
            ignoreCase = true
        )
    ) {
        return AndroidSignatureCheck.ARTIFACT_MISMATCH
    }
    return AndroidSignatureCheck.MATCH
}
~~~

**Giới hạn có chủ đích:**
- `allowedSignerFingerprints` do **trusted release policy** cung cấp. Nếu Play key rotation được phê duyệt, set signer phải kèm **API-level lineage/rollout evidence** từ provider; không tự thêm X1.
- Mẫu dùng string `FP-S1`/`DIGEST` cho fixture; production cần **canonicalize SHA-256 bytes đúng 32 byte**, phân biệt fingerprint certificate với artifact digest và chống dữ liệu parser không hợp lệ.
- Một Boolean `cryptographicVerificationPassed` chỉ đáng tin nếu đến từ tool output/exit code **do CI thực thi**. Attacker không được tự gửi JSON `true` để vượt qua gate.
- Đây là gate verify **release artifact**. Đánh giá APK từ Play có thể cần tập split APK và expected signer S1, không dùng U1 upload signer nhầm chỗ.
- `MATCH` không chứng minh app không bị gắn dependency backdoor trong nguồn trước signing.

### 25.2. JUnit với cả trường hợp xấu

~~~kotlin
import org.junit.Assert.assertEquals
import org.junit.Test

class ApprovedApkSignaturePolicyTest {
    private val approved = ApprovedApkRelease(
        packageName = "com.example.delivery",
        channel = "play-installed",
        allowedSignerFingerprints = setOf("FP-S1"),
        versionCode = 421L,
        expectedArtifactSha256 = "DIGEST-APK-421"
    )

    private val verified = ApkSignatureEvidence(
        packageName = "com.example.delivery",
        channel = "play-installed",
        cryptographicVerificationPassed = true,
        certificateSha256 = "FP-S1",
        versionCode = 421L,
        artifactSha256 = "DIGEST-APK-421"
    )

    @Test fun exactVerifiedArtifactCanBeApproved() {
        assertEquals(
            AndroidSignatureCheck.MATCH,
            verifyApprovedApk(verified, approved)
        )
    }

    @Test fun validSignatureFromUnknownX1IsNotOfficial() {
        val unknownSigner = verified.copy(
            certificateSha256 = "FP-X1"
        )
        assertEquals(
            AndroidSignatureCheck.SIGNER_MISMATCH,
            verifyApprovedApk(unknownSigner, approved)
        )
    }

    @Test fun uploadKeyU1IsNotPlayInstalledSignerS1() {
        val uploadSignedApk = verified.copy(
            certificateSha256 = "FP-U1"
        )
        assertEquals(
            AndroidSignatureCheck.SIGNER_MISMATCH,
            verifyApprovedApk(uploadSignedApk, approved)
        )
    }

    @Test fun modifiedBytesFailArtifactIdentity() {
        assertEquals(
            AndroidSignatureCheck.ARTIFACT_MISMATCH,
            verifyApprovedApk(
                verified.copy(artifactSha256 = "WRONG-DIGEST"),
                approved
            )
        )
    }

    @Test fun signatureVerificationFailureIsNeverAccepted() {
        assertEquals(
            AndroidSignatureCheck.SIGNATURE_INVALID,
            verifyApprovedApk(
                verified.copy(cryptographicVerificationPassed = false),
                approved
            )
        )
    }

    @Test fun missingEvidenceDoesNotBecomeSuccess() {
        assertEquals(
            AndroidSignatureCheck.EVIDENCE_MISSING,
            verifyApprovedApk(null, approved)
        )
    }
}
~~~

**Đây là source code mẫu và các expected assertions**, chưa gọi thực `apksigner` hoặc build Android. Trong production, test harness còn nên biến output CLI thành typed evidence, bắt lỗi exit status/parse/empty-certs, multi-signer/lineage cases, min/max SDK, track/installer differences, và bảo vệ trusted manifest khỏi sửa đồng thời.

## 26. Swift/XCTest: policy kiểm exported iOS app theo signer và entitlements

Trên Apple platform, không xác thực nguồn bằng cách chỉ so hash SHA-256 của `.ipa` với một giá trị người dùng gửi. Chúng ta cần **code-signing verification** bằng Apple tooling, Team/bundle identity, entitlements/profile/channel phù hợp, artifact digest **từ registry được phê duyệt**, và (nếu cần) nested signed code validation. Mẫu sau là reducer của **CI evidence đã thu được**, **không** thay `codesign` hay kiểm Apple trust chain.

### 26.1. Swift policy riêng cho distribution

~~~swift
import Foundation

struct IosDistributionEvidence {
    let bundleId: String
    let teamId: String
    let channel: String
    let codeSignatureVerified: Bool
    let entitlementsValidated: Bool
    let provisioningValidatedWhenRequired: Bool
    let nestedCodeValidated: Bool
    let exportedIpaSha256: String
}

struct ApprovedIosDistribution {
    let bundleId: String
    let teamId: String
    let channel: String
    let exportedIpaSha256: String
}

enum IosSignCheck: Equatable {
    case approved
    case missingEvidence
    case codeSignatureInvalid
    case bundleMismatch
    case teamMismatch
    case channelMismatch
    case entitlementsInvalid
    case provisioningInvalid
    case nestedCodeInvalid
    case artifactMismatch
}

func checkIosDistribution(
    evidence: IosDistributionEvidence?,
    expected: ApprovedIosDistribution
) -> IosSignCheck {
    guard let evidence else { return .missingEvidence }
    guard evidence.codeSignatureVerified else {
        return .codeSignatureInvalid
    }
    guard evidence.bundleId == expected.bundleId else {
        return .bundleMismatch
    }
    guard evidence.teamId == expected.teamId else {
        return .teamMismatch
    }
    guard evidence.channel == expected.channel else {
        return .channelMismatch
    }
    guard evidence.entitlementsValidated else {
        return .entitlementsInvalid
    }
    guard evidence.provisioningValidatedWhenRequired else {
        return .provisioningInvalid
    }
    guard evidence.nestedCodeValidated else {
        return .nestedCodeInvalid
    }
    let artifact = evidence.exportedIpaSha256.trimmingCharacters(
        in: .whitespacesAndNewlines
    )
    guard !artifact.isEmpty,
          !expected.exportedIpaSha256.isEmpty else {
        return .missingEvidence
    }
    return artifact.caseInsensitiveCompare(
        expected.exportedIpaSha256
    ) == .orderedSame
        ? .approved
        : .artifactMismatch
}
~~~

Trong ví dụ, `provisioningValidatedWhenRequired` phải được tool adapter gán `true` khi **hoặc profile đúng và đã verify, hoặc loại phân phối không yêu cầu profile đó theo policy đã chứng minh**. Không tự mặc định true vì file profile không tìm thấy. `entitlementsValidated` cũng phải bao gồm expected entitlement set chứ không chỉ `codesign -d` in ra text.

### 26.2. XCTest tách signature, Team, entitlement và IPA digest

~~~swift
import XCTest

final class IosSigningPolicyTests: XCTestCase {
    private let expected = ApprovedIosDistribution(
        bundleId: "com.example.delivery",
        teamId: "DEMO123456",
        channel: "app-store-upload",
        exportedIpaSha256: "IPA-421-DIGEST"
    )

    private var valid: IosDistributionEvidence {
        IosDistributionEvidence(
            bundleId: "com.example.delivery",
            teamId: "DEMO123456",
            channel: "app-store-upload",
            codeSignatureVerified: true,
            entitlementsValidated: true,
            provisioningValidatedWhenRequired: true,
            nestedCodeValidated: true,
            exportedIpaSha256: "IPA-421-DIGEST"
        )
    }

    func testVerifiedExactIpaCanBeApproved() {
        XCTAssertEqual(
            checkIosDistribution(
                evidence: valid, expected: expected
            ),
            .approved
        )
    }

    func testDifferentTeamIdIsNotOfficial() {
        let wrongTeam = IosDistributionEvidence(
            bundleId: valid.bundleId,
            teamId: "OTHER12345",
            channel: valid.channel,
            codeSignatureVerified: true,
            entitlementsValidated: true,
            provisioningValidatedWhenRequired: true,
            nestedCodeValidated: true,
            exportedIpaSha256: valid.exportedIpaSha256
        )
        XCTAssertEqual(
            checkIosDistribution(
                evidence: wrongTeam, expected: expected
            ),
            .teamMismatch
        )
    }

    func testInvalidEntitlementCannotBePromoted() {
        let bad = IosDistributionEvidence(
            bundleId: valid.bundleId,
            teamId: valid.teamId,
            channel: valid.channel,
            codeSignatureVerified: true,
            entitlementsValidated: false,
            provisioningValidatedWhenRequired: true,
            nestedCodeValidated: true,
            exportedIpaSha256: valid.exportedIpaSha256
        )
        XCTAssertEqual(
            checkIosDistribution(
                evidence: bad, expected: expected
            ),
            .entitlementsInvalid
        )
    }

    func testDifferentExportedBytesAreRejected() {
        let bad = IosDistributionEvidence(
            bundleId: valid.bundleId,
            teamId: valid.teamId,
            channel: valid.channel,
            codeSignatureVerified: true,
            entitlementsValidated: true,
            provisioningValidatedWhenRequired: true,
            nestedCodeValidated: true,
            exportedIpaSha256: "DIFFERENT-IPAHASH"
        )
        XCTAssertEqual(
            checkIosDistribution(
                evidence: bad, expected: expected
            ),
            .artifactMismatch
        )
    }

    func testMissingEvidenceFailsClosed() {
        XCTAssertEqual(
            checkIosDistribution(
                evidence: nil, expected: expected
            ),
            .missingEvidence
        )
    }
}
~~~

**Không dùng sample Swift để tự kiểm trust trên một client đã bị sửa**: attacker có thể patch Boolean và bypass local conditional. Trong CI phải thu evidence từ signing/Apple provider tools và lưu exit statuses trước khi pass vào policy. Sau IPA được upload, App Store có thể ký lại app cho distribution; muốn biết thiết bị thực sự nhận gì, cần **Store/TestFlight install evidence** và trust model tương ứng, không bắt final device binary có IPA hash bằng upload artifact.

## 27. Ma trận 48 tình huống kiểm chữ ký, nguồn phân phối và khả năng cập nhật

Ma trận **SG-01…SG-48** là **kế hoạch kiểm thử**, chưa có ứng dụng thực được ký/cài. Các ca **độc lập**, trừ khi chính hàng mô tả một quá trình update. Mặc định: Android `com.example.delivery`, Play upload U1 (`FP-U1`), Play device signer S1 (`FP-S1`), APK giả X1 (`FP-X1`); iOS Team `DEMO123456`/bundle `com.example.delivery`, 420→421; khi nói dữ liệu A, proof18MiB/`op-73` thuộc `org-1`, B ở `org-2`. Các nhãn FP/digest không phải hash thật.

| ID | Điều kiện đầu vào | Expected và evidence cần có |
| --- | --- | --- |
| **SG-01** | APK421 từ Play, `apksigner verify` PASS, signer S1 | Match known `FP-S1` và package/version |
| **SG-02** | APK tên Delivery ký X1, cryptographic verify PASS | **SIGNER_MISMATCH**, không là bản chính thức |
| **SG-03** | APK được sửa bytes sau khi ký | **SIGNATURE_INVALID**, reject artifact |
| **SG-04** | APK đúng signer S1 nhưng digest khác approved | **ARTIFACT_MISMATCH**, không upload |
| **SG-05** | Certificate fingerprint U1 được đưa vào field artifact SHA-256 | **WRONG_IDENTITY_TYPE**, so riêng hash file |
| **SG-06** | CI ký AAB bằng upload key U1 rồi gửi Play | Kiểm AAB/JAR signing + upload permission |
| **SG-07** | Play cài APK ký S1 nhưng QA so với U1 | Không cáo buộc giả; dùng Play app-signing cert S1 |
| **SG-08** | File `.aab` đưa trực tiếp cho `adb install` | Sai định dạng cài; dùng bundletool/Play APKs |
| **SG-09** | U1 mất, S1 vẫn do Play quản lý | Yêu cầu reset upload key theo Play process |
| **SG-10** | U1 bị lộ nhưng attacker không có Play Console permission | Security incident U1; không tự suy đã phát hành bản độc hại |
| **SG-11** | U1 + Play Console upload quyền cao đều bị lộ | Security P0, revoke/rotate/audit releases |
| **SG-12** | App signing upgrade S1→S2 có lineage | Test OS API/Play rules, không giả all devices |
| **SG-13** | Thiết bị API31 với key rotation chỉ tối ưu API33+ | Test compatibility/grace plan theo AOSP v3 |
| **SG-14** | APK có file `.idsig` v4 nhưng không có v2/v3 | V4 không thay base APK signature |
| **SG-15** | APK v1-only có ZIP metadata bị sửa | Hiểu hạn chế bảo vệ v1; không tuyên bố tương đương v2 |
| **SG-16** | `zipalign`/repack sau `apksigner sign` | Verify lại, thường phá chữ ký v2/v3 |
| **SG-17** | APK package `com.other.delivery` ký S1 | **PACKAGE_MISMATCH**, không là update cùng app |
| **SG-18** | APK package đúng nhưng versionCode giảm | OS/update constraints cần kiểm, không giả replace |
| **SG-19** | Play signer S1 nhưng alternative store ký T1 cùng package | Chuyển store update có thể mismatch; kế hoạch cross-store |
| **SG-20** | Signature permission dùng certificate mới chưa tương thích | Kiểm lineage/OS và permission behavior |
| **SG-21** | OAuth provider đăng ký chỉ `FP-U1` | App Play S1 có thể auth fail, đăng ký correct runtime cert |
| **SG-22** | Gradle debug keystore dùng cho AAB production | Signing/release gate **NO_GO** |
| **SG-23** | Download từ URL HTTPS lạ, APK S1 thật | Certificate match nhưng **store provenance chưa chứng minh** |
| **SG-24** | Chính binary và “trusted” manifest đều nằm trên site bị chiếm | Không trust hash từ cùng nguồn bị xâm phạm; signed registry |
| **SG-25** | iOS `codesign --verify` fail ở app bundle | **SIGNATURE_INVALID**, không phát hành |
| **SG-26** | iOS build Dev-signed được gắn nhãn App Store release | Wrong signing/distribution mode, reject |
| **SG-27** | iOS provisioning profile App ID khác bundle | Profile mismatch, archive/export/install fail |
| **SG-28** | iOS profile/certificate không còn dùng được | Signing gate fail, renew đúng channel; không suy mọi installed app chết |
| **SG-29** | App signed nhưng Associated Domains entitlement thiếu | Capability/release validation FAIL |
| **SG-30** | Build421 đổi Keychain access group ngoài ý muốn | Token/data migration test FAIL; signing có thể vẫn valid |
| **SG-31** | iOS Team ID đổi ngoài phê duyệt nhưng bundle giữ nguyên | **TEAM_MISMATCH**, investigation transfer/identity |
| **SG-32** | iOS bundle ID đổi nhưng app name vẫn Delivery | **BUNDLE_MISMATCH**, ứng dụng khác |
| **SG-33** | iOS embedded framework/extension bị sửa sau ký | Verify nested code, không tin chỉ main app |
| **SG-34** | `.xcarchive` và exported IPA có hash khác | Hai artifact khác, kiểm archive→export provenance |
| **SG-35** | App Store Connect chấp nhận rồi ký lại iOS app | Không so device app signature mù với local archive cert |
| **SG-36** | App TestFlight và Ad Hoc cùng tên | Kênh/trust/provisioning khác, test riêng |
| **SG-37** | Ad Hoc IPA cài trên iPhone ngoài danh sách được phép | Distribution eligibility FAIL theo kênh |
| **SG-38** | MDM enterprise app dùng profile không đúng channel | Install/security gate FAIL, không sideload lách policy |
| **SG-39** | Apple distribution cert hết hạn sau khi app đã tới App Store | Kiểm đúng OS/store/channel rules, không phán mọi app dừng ngay |
| **SG-40** | App Attest unsupported trên device hợp lệ | Graceful supported policy/risk fallback, không giả hostile |
| **SG-41** | Play Integrity PASS nhưng token B gọi order73 | Backend **403**; attestation không thay tenant auth |
| **SG-42** | PR từ fork chạy script có production `.p12`/`.jks` | **SECURITY BLOCKER**, tách privileged signing job |
| **SG-43** | Artifact được QA có hash C1; job upload rebuild thành C2 | **NO_GO**, verify đúng C2 hoặc promote C1 bytes |
| **SG-44** | Dependency độc hại được link trước khi ký S1 | Signature PASS nhưng supply-chain security FAIL |
| **SG-45** | APK420 và APK421 cùng certificate fingerprint S1 | Khác artifact hash/nội dung, không dùng cert hash làm digest |
| **SG-46** | Native crash420, symbols421 nhưng cùng S1 | Build ID/UUID khác; **không** symbolicate bằng 421 |
| **SG-47** | A có proof18MiB; update bị từ chối do signer X1 | Không uninstall/xóa dữ liệu, phục hồi đúng release signer |
| **SG-48** | App421 signed đúng, B login rồi callback ảnh A đến | Privacy gate **FAIL** nếu B thấy A; chữ ký không cứu bug |

### 27.1. Nhóm theo ranh giới tin cậy

| Nhóm | Các ca | Chủ sở hữu và bằng chứng |
| --- | --- | --- |
| Android signer/Play | SG-01…SG-13 | Android/Play Console, APK signatures, lineage and account |
| Android format/update/store/API | SG-14…SG-24 | Platform, store channel, artifact and runtime certificate |
| Apple signing/distribution | SG-25…SG-39 | iOS/macOS CI, Team/cert/profile/entitlements and installed build |
| Attestation, CI/provenance, data | SG-40…SG-48 | Security/backend/release QA, trust/tenant and outbox |

**Hai lỗi riêng**: SG-02 chứng minh APK X1 không đúng signer S1, trong khi SG-48 chứng minh app ký đúng S1 vẫn có thể rò dữ liệu A sang B. **Không bỏ test SG-48 vì SG-01 đã PASS**.

### 27.2. Kết quả thực nghiệm khác expected trong tài liệu

Một testcase thực phải ghi ít nhất: `caseId`, nguồn artifact, package/bundle/version/architecture, signing tool/version, signing fingerprint/Team ID, binary SHA-256, device OS/channel, **expected**, **actual**, `status`, log redacted, owner và timestamp. Nếu chưa chạy, ghi `NOT_RUN`. Nếu key/runner/provider unavailable, ghi `BLOCKED_INFRA`. Nếu artifact sai signer, `FAIL_SIGNING`; nếu B thấy A, `FAIL_PRIVACY`. Một kết quả test **chỉ parse được certificate string** không được ghi `MATCH` trước khi cryptographic verification hoàn tất.

### 27.3. Một record giả định có trạng thái trung thực

~~~json
{
  "caseId": "SG-02",
  "release": "delivery-2.4.1-421",
  "platform": "android",
  "installedChannel": "play-production",
  "apkSignerEvidence": "NOT_COLLECTED",
  "expectedSigner": "FP-S1 (fixture)",
  "candidateSigner": "FP-X1 (fixture)",
  "cryptographicVerification": "NOT_RUN",
  "expected": "REJECT_UNAPPROVED_SIGNER",
  "actual": null,
  "status": "NOT_RUN",
  "evidenceUri": null
}
~~~

Không đổi status thành PASS chỉ vì ta biết đáp án lý thuyết. Khi chạy với APK thật, phải verify artifact và lấy **fingerprints thực**; các mã `FP-S1`/`FP-X1` trong bài chỉ giúp phân biệt ý nghĩa.

## 28. Bài thực hành: điều tra nguồn hai bản Delivery 421 và quyết định phát hành

### 28.1. Dataset tự chứa — mọi danh tính đều giả lập

Người học nhận bốn hồ sơ. **Mỗi nhánh P01–P20 là bài toán độc lập**, trừ khi đề nói rõ tiếp nối dữ liệu trong một hồ sơ. Đừng cộng số receipts, files hoặc test results ở các nhánh khác nhau.

**D1 — Android chính thức và APK giả mạo**

~~~text
Installed: Delivery 2.4.0 (420)
Package: com.example.delivery
Installer: Google Play
Installed APK signer: S1, cert fingerprint FP-S1

CI release421 uploads:
  delivery-421.aab signed by upload key U1, cert FP-U1
  Google Play signing key S1, cert FP-S1
  approval/source SHA recorded but actual digests not in fixture

Other candidate:
  delivery-421.apk from unknown website
  Package: com.example.delivery
  versionCode: 421
  apksigner cryptographic verification: PASS
  Signer: X1, certificate FP-X1
  No signing lineage from S1 to X1

All FP-* names are labels, not actual SHA-256 hashes.
~~~

**D2 — iOS distribution identity**

~~~text
App: Delivery 2.4.1 (421), bundle com.example.delivery
Approved development Team ID: DEMO123456 (fiction)
Expected App ID: DEMO123456.com.example.delivery

Archive A:
  Mac/Xcode Release archive for Team DEMO123456
  App bundle and embedded framework have valid signatures
  exported App Store Connect IPA has verified entitlements
  digest IPA-A (label only)

Archive B (independent candidate):
  Same visible name "Delivery", same bundle
  Signed with Team OTHER12345
  Profile/capabilities do not match approved Team

App Store processing may re-sign the app after submission;
local IPA-A bytes/signature need not equal store-installed app.
~~~

**D3 — Dữ liệu tồn đọng và môi trường CI**

~~~text
A / org-1 → order73, proof-73 staged 18 MiB
Operation ID: op-73; backend must create <= 1 BB-73 receipt
B / org-2 → order91 only
B requesting order73 must receive HTTP 403

CI PR job: untrusted changes submitted by an outside contributor
CI Release job: Play upload key U1, Apple distribution identity,
  App Store Connect and Play Console publishing permissions
Test matrix: A/B privacy and outbox migration are P0 release gates
~~~

**D4 — Ba phép tính định lượng độc lập**

~~~text
D4-A: proof-73 = 18 MiB; upload chunks 64 KiB (exact division).
D4-B: 8 required signed code objects/images reviewed in
      a hypothetical release inventory:
      6 verified signer+package+policy, 1 mismatch, 1 NOT_VERIFIED.
D4-C: 10,000 eligible accounts; staged rollout 5% then 20%
      cumulative, if all are actually eligible at each stage.
~~~

Định nghĩa `MiB=1.048.576 byte` và `KiB=1.024 byte`. D4-B là tỷ lệ **đối tượng signing được kiểm**, không phải tỷ lệ người dùng an toàn. D4-C là số người dùng tối đa theo phép nhân tỉ lệ trong fixture, **không** bảo đảm store đã phân phối tới đủ số người dùng.

### 28.2. Hai mươi nhánh thực hành

| Nhánh | Input | Câu hỏi người học phải quyết định |
| --- | --- | --- |
| **P01 — D1** | APK X1 tự ký, `apksigner verify` PASS | Có phải bản Delivery chính thức không? |
| **P02 — D1** | Bản Play cài có signer S1, AAB upload signer U1 | Hai certificate khác nhau có luôn là giả mạo không? |
| **P03 — D1** | Người dùng đã cài420/S1, định update APK421/X1 | Update-in-place và dữ liệu có rủi ro gì? |
| **P04 — D1** | U1 bị lộ nhưng Play Console quyền vẫn an toàn | Phản ứng nào phù hợp, có tự suy đã upload độc hại không? |
| **P05 — D1** | S1→S2 theo key upgrade | Cần kiểm những OS/channel/lineage nào? |
| **P06 — D1** | CI gọi `apksigner sign` trên file `.aab` | Chọn tool/quy trình nào thay thế? |
| **P07 — D1** | File APK có `FP-S1` nhưng SHA-256 khác approved | Có được release không? |
| **P08 — D2** | App IPA Team `OTHER12345`, tên/bundle trùng | Verdict signing identity? |
| **P09 — D2** | Archive A và exported IPA-A có SHA-256 khác | Có mặc định coi sửa trái phép không? |
| **P10 — D2** | Một extension bị sửa sau khi app ký | Kiểm chỉ main app đã đủ chưa? |
| **P11 — D2** | Keychain group của build421 đổi ngoài ý muốn | Chữ ký đúng có bảo vệ token/proof không? |
| **P12 — D2** | App Store re-signs app sau khi upload | Có bắt store app signature bằng local archive cert không? |
| **P13 — D3** | PR từ fork có script in toàn bộ env | Có cấp signing secrets cho PR job không? |
| **P14 — D3** | Signed app được backend gửi token B đọc order73 | Code signing xác minh quyền tài khoản không? |
| **P15 — D3** | A pending proof18MiB, update bị signer mismatch | Có đề nghị uninstall để thử cài APK khác không? |
| **P16 — D3** | Retry `op-73` ba lần sau ACK-loss | Native signing gate có chứng minh chỉ một receipt không? |
| **P17 — D4-A** | 18 MiB, chunk64 KiB | Tính bytes/chunks chính xác? |
| **P18 — D4-B** | 8 required images, 6 verified, 1 mismatch, 1 unverified | Signing evidence coverage? |
| **P19 — D4-C** | 10.000 eligible, rollout 5%→20% cumulative | Số nhắm tới ở mỗi stage? |
| **P20 — Release** | Android signer đúng, iOS entitlement sai, B thấy A thumbnail | GO/NO_GO cả hai; bằng chứng nào cần thêm? |

### 28.3. Thực hành mở rộng: nộp một release-evidence packet

1. Viết hai biểu đồ trust boundary: **AAB ký U1 → Play ký APK S1 → Android OS**; **iOS Release archive → export IPA → App Store Connect → store-installed app**.
2. Cho D1, ghi expected signer, artifact hash source, packageName/versionCode, tool `apksigner verify` và kết quả giả X1.
3. Phân biệt certificate fingerprint của S1/U1/X1 với SHA-256 của AAB và APK; không dùng placeholder như hash thật.
4. Thiết kế test cập nhật từ Android420 S1 sang421 S1, với local `op-73` vẫn pending.
5. Viết policy cho Play upload key reset và app-signing key upgrade, tách credential chủ động thay.
6. Với D2, mô tả `codesign --verify`, `codesign -dv`, signed entitlements và profile inspection khi áp dụng.
7. Inventory nested iOS code (framework/extension) để không chỉ kiểm main app.
8. Tạo test thay đổi App ID/Keychain access group và xem token/file migration có lỗi không.
9. Vẽ CI job có PR read-only, protected release signing và immutable artifact store.
10. Thiết kế một release manifest chứa source SHA, Android AAB+S1/U1 certs, iOS Team/cert/profile/IPA, binary digests và test outcomes.
11. Tạo ba negative tests: APK ký X1, IPA Team OTHER, artifact digest sau QA khác approved.
12. Tạo API integration test B GET order73 trả 403 dù có Play Integrity/App Attest success.
13. Tạo idempotency test `op-73` retry và assert receipt `BB-73` chỉ một lần.
14. Tạo script/report check `apksigner` exit code + `--print-certs`, không bao giờ bỏ lỗi bằng `|| true`.
15. Thiết kế how-to support cho người dùng bị package signature mismatch, cảnh báo không uninstall khi proof pending.
16. Xác định ranh giới trusted source của hash expected (manifest ký/protected registry), không lấy từ website APK không tin cậy.
17. Đề xuất metric/cảnh báo nếu Play upload cert U1 xuất hiện ở runtime APK trông như Play S1 (theo policy).
18. Phân biệt SLSA/signed provenance, Store upload approval, OS signature, attestation, backend auth bằng năm nhóm chứng cứ.
19. Nêu các release gates P0: chữ ký/Team ID sai, entitlement critical sai, tenant data leak, duplicate receipt.
20. Ghi quyết định GO/NO_GO kèm fields đã chạy/thực tế; không biến thông số fixture thành observed evidence.

### 28.4. Đáp án tự đối chiếu

| Nhánh | Kết quả/giải thích |
| --- | --- |
| **P01** | **Không**; signer X1 không nằm trong expected S1, dù cryptographic signature của X1 hợp lệ |
| **P02** | **Không**; Play App Signing tách U1 upload và S1 device signer theo mô hình đã cấu hình |
| **P03** | **Reject update-in-place** nếu không có valid lineage; không uninstall khi proof pending |
| **P04** | Incident về upload credential, request Play reset U1 theo quy trình, audit permissions/releases; không tự khẳng định malicious upload |
| **P05** | Kiểm Play key upgrade/lineage, device Android OS/API levels, install populations và test update bằng real channels |
| **P06** | AAB dùng AGP signing hoặc JAR signing theo workflow; `apksigner` dành cho APK |
| **P07** | **NO_GO**, dù signer đúng, final artifact digest không khớp trusted candidate |
| **P08** | **TEAM_MISMATCH**; tên/bundle không thay expected approved Team |
| **P09** | **Không mặc định**; archive/IPA là hai artifacts khác, cần provenance archive→export và final digest |
| **P10** | **Chưa đủ**; verify nested frameworks/extensions và entitlements theo inventory |
| **P11** | **Không**; Keychain access-group/provisioning changes có thể phá data access dù code signature valid |
| **P12** | **Không**; App Store Connect có bước re-sign, kiểm đúng signer/trust của từng chặng |
| **P13** | **Không cấp**; tách untrusted PR khỏi protected signing and upload jobs |
| **P14** | **Không**; server vẫn enforce token/user/tenant, B→73 trả **403** |
| **P15** | **Không uninstall**; giữ proof file/outbox, điều tra signer/official distribution trước |
| **P16** | **Không**; backend unique idempotency key `op-73` + DB/contract tests mới chứng minh tối đa một `BB-73` |
| **P17** | **18.874.368 bytes** và **288 chunks 64 KiB** (`18×1024/64=288`) |
| **P18** | **6/8=75%** signing-evidence coverage, không là 75% crashes/user apps secure |
| **P19** | **500** ở 5%, **2.000** ở 20% cumulative; không cộng thêm 500 |
| **P20** | **NO_GO**; cần sửa iOS entitlement, xử lý B thấy A P0, ký lại/retest full release; signer Android đúng không cứu privacy |

### 28.5. Rubric đánh giá

- **Danh tính ký và tính toàn vẹn (30%)**: signer vs artifact hash, U1/S1/X1, iOS Team/certificate/trust và app ID.
- **Phân phối và khả năng cập nhật (25%)**: Play/App Store processing, OS signing/rotation, file sandbox continuity.
- **Bảo mật release (25%)**: CI secrets/approval, attestation vs auth, P0 tenant isolation/idempotency.
- **Tính toán/evidence trung thực (20%)**: 18MiB/64KiB, 6/8, 5%→20%, test status và release packet.

Bài đạt khi người học phân biệt chính xác: **“chữ ký số hợp lệ về mật mã” ≠ “đúng nguồn chính thức” ≠ “app sạch lỗi” ≠ “người dùng được phép đọc tài nguyên”**. Mọi field actual ban đầu phải `NOT_RUN` cho tới khi có execution evidence.

## 29. Runbook điều tra chữ ký sai, khôi phục khóa và checklist phát hành

### 29.1. Mười tám bước xử lý sự cố “bản này không được phép cài/cập nhật”

1. **Dừng hướng dẫn gỡ app** khi có khả năng còn chứng từ/file ngoại tuyến chưa đồng bộ; làm rõ đây là cài mới hay cập nhật trên app đã cài.
2. **Phân loại kênh:** Android Play/sideload/MDM/alternative store hay iOS Dev/Ad Hoc/TestFlight/App Store/enterprise.
3. **Ghi exact package/bundle ID**, versionCode/CFBundleVersion, device OS/API, architecture, installer/source, build/track.
4. **Bảo quản evidence gốc đã redact:** APK/AAB/IPA (khi được phép), hash/digest, CI run ID, signing command log **không chứa secret**, store upload receipts.
5. **Android:** dùng `apksigner verify --print-certs` trên APK cụ thể; kiểm exit code, certificate fingerprint, schemes/API range.
6. **Android Play:** tách certificate của AAB upload (U1) với certificate của APK user cài (S1); đối chiếu Play Console/known-good manifest.
7. **Android update:** kiểm signing lineage/rotation, packageName/versionCode, OS API, split APK/installer. Không kết luận sai signer chỉ từ app name/logo.
8. **Android alternative store:** kiểm có thống nhất app-signing key qua stores hay không; nếu khác, liên hệ release engineer để xác định migration chính thức.
9. **iOS:** xác minh code signature của **đúng app bundle/nested code** bằng `codesign`; đọc TeamIdentifier/Identifier, signed entitlements.
10. **iOS profile:** nếu channel dùng profile, kiểm App ID, certificate, Team, thiết bị/expiry và capabilities; không dùng profile của kênh khác.
11. **iOS export:** kiểm archive→IPA export provenance, `ExportOptions.plist`, IPA SHA-256 và signing identity; không suy archive và IPA hashes phải bằng nhau.
12. **Phân biệt store processing:** Play ký APK bằng S1, App Store Connect verify/re-signs; không bắt device binary có upload-signer fingerprint.
13. **Khoanh nguồn lỗi:** file sửa sau ký, key mismatch, provision fail, app ID change, runtime permission/Keychain access error hay store permission.
14. **Nếu phát hiện key compromise:** dừng privileged release jobs, cô lập/cắt IAM, rotate/reset key qua **provider-approved procedure**, đánh giá đã upload gì và thông báo incident owners.
15. **Nếu chưa có quyền ký:** không tạo release key khác rồi buộc người dùng uninstall để “sửa”, không gửi private key qua support chat.
16. **Phục hồi release:** build/test/verify đúng signer & entitlements, kiểm old→new install có staged synthetic proof, migrates và backend idempotency.
17. **Quyết định GO/NO_GO:** required signature/provenance/privacy tests PASS, final artifact hash immutable, approval/rollback plan và Store channel đúng.
18. **Postmortem:** certificate ID/lineage, impacted users/API levels/channels, root cause, mitigation, owner và test âm để ngăn tái diễn.

### 29.2. Phân biệt tình huống nguy hiểm

| Symptom | Chẩn đoán cần kiểm | Không nên làm |
| --- | --- | --- |
| Android báo “App not installed” khi update | Package/signature mismatch, API, versionCode, install conflicts, storage | Gỡ app ngay khi có local proof |
| APK verified nhưng Play app S1 không update được bằng local APK U1 | Upload vs device app-signing key khác | Gọi APK U1 “bản chính thức thay thế S1” |
| Play Console từ chối AAB | U1/permission/track/AAB signing/metadata | Dùng `apksigner` ký AAB |
| APK X1 trùng tên/logo Delivery | Self-signed khác known-good S1 | Tin vào logo hay website giả |
| CI Android ký debug nhưng tên file `release` | Wrong signing config | Dựa vào filename để promote |
| iOS archive thành công, export IPA fail | Signing/provisioning/Team/entitlement mismatch | Gọi archive PASS = ready for App Store |
| iOS IPA cài Dev nhưng không TestFlight | Sai distribution/certificate/profile/app record | Giả cùng một IPA mọi channel |
| Universal Links/Push hỏng release-only | Entitlement/capability/team/server fingerprint mismatch | Bỏ signed entitlement validation |
| User B nhìn thấy proof A sau update | Tenant-scoping/session/DB migration defect | Đổ lỗi cho code signing rồi bỏ privacy gate |
| `op-73` tạo hai `BB-73` sau cập nhật | Backend idempotency/outbox operation ID defect | Chỉ kiểm rằng APK ký S1 |
| iOS `.xcarchive` khác IPA hash | Packaging/export là hai artifacts | Gắn `TAMPERING` trước khi kiểm provenance |
| App Store đã chấp nhận nhưng cert local khác device | Store re-signing/trust chain | So hai chặng như byte-identical |
| Chỉ có hash SHA-256 từ source download lạ | Không có independent trust root | Xem hash công bố cùng site như chứng nhận |
| Keychain tokens biến mất sau signed upgrade | Keychain group/Team/provisioning/migration | Kết luận ký hợp lệ là đủ bảo vệ data |
| CI log có private certificate | Security incident | Đính kèm file `.p12`/`.jks` vào ticket public |

### 29.3. Checklist công nghệ Android

- [ ] `applicationId`/versionCode/flavor đúng release và tăng hợp lệ khi cập nhật.
- [ ] `apksigner verify` kiểm actual APK, exit0, signature schemes phù hợp min/max API.
- [ ] Certificate SHA-256 lấy từ tool verification, không tự khai trong APK.
- [ ] Known-good fingerprint S1 được đối chiếu từ Play/registry được bảo vệ.
- [ ] AAB ký bằng upload key U1 và xác minh bằng bundle/JAR workflow đúng.
- [ ] **Không** so fingerprint U1 với Play-installed APK signer S1 rồi kết luận giả.
- [ ] Key rotation có kế hoạch theo Android OS/API, Play policy và signing lineage.
- [ ] Các API providers (OAuth/Maps) được đăng ký đúng runtime signer fingerprint.
- [ ] Alternative stores có strategy đồng nhất signing key hoặc migration tương ứng.
- [ ] Local APK debug/U1 không được tự đưa làm update cho máy đang cài Play S1.
- [ ] R8 mapping và native symbols lưu theo build/image, không theo fingerprint S1 duy nhất.
- [ ] Không repack/zipalign/sửa APK sau khi ký mà không tái ký và verify lại.
- [ ] Play upload track/permissions/app ID được kiểm qua receipt và approval.
- [ ] Device test cài bản 420 rồi update 421 có file `proof-73` pending.
- [ ] Test Android key loss/compromise và rollback/incident process.

### 29.4. Checklist công nghệ iOS

- [ ] Xcode shared scheme/Release configuration/Team ID đúng được ghi trong manifest.
- [ ] `CFBundleIdentifier`/`CFBundleVersion` và App ID khớp release policy.
- [ ] Development vs Distribution certificate rõ và đúng kênh; không copy private `.p12` vào Git.
- [ ] Provisioning profile hợp lệ theo channel/app ID/Team/entitlements khi được yêu cầu.
- [ ] Signed entitlements đã so với expected capability set, không chỉ source `.entitlements` file.
- [ ] App và nested frameworks/extensions có signing verification evidence.
- [ ] `codesign --verify` và signer metadata đọc từ binary đúng chặng.
- [ ] Archive và IPA có digest/identity **riêng**, có mapping archive→export options→IPA.
- [ ] App Store Connect processing/re-signing được xem là một chặng phân phối khác.
- [ ] TestFlight/App Store/Ad Hoc/MDM được test theo kênh tương ứng.
- [ ] Keychain/App Group/Associated Domains/APNs/Background modes hoạt động trên signed release.
- [ ] dSYM đúng UUID từng Mach-O image, archive đủ lâu để symbolicate crash.
- [ ] Reinstall/old→new update có dữ liệu local synthetic và tenant isolation tests.
- [ ] Certificate/profile expiration/renewal được theo dõi theo channel; không suy tất cả installed app chết ngay.
- [ ] App Store Connect API keys/certificates và signing roles được bảo vệ và audit.

### 29.5. Checklist release & privacy dùng chung

- [ ] Source SHA, dependencies/toolchain, test report và security scan outcomes theo candidate.
- [ ] Private signing keys chỉ trong protected environment; PR từ fork không được cấp quyền.
- [ ] Artifact bytes được tính hash sau sign/export và lưu trong registry immutable.
- [ ] Trusted manifest được phê duyệt, có exact package/bundle, signer/Team, channel và hash.
- [ ] Upload job dùng **same approved final bytes**, kiểm lại SHA-256 trước upload.
- [ ] Không ghi `PASS` khi signature check/Apple export/Play upload chưa chạy.
- [ ] Tách `SIGNATURE_VALID`, `OFFICIAL_PROVENANCE_CONFIRMED` và `SERVER_AUTHORIZED`.
- [ ] Native/JVM symbols đúng build (R8 mapping, ELF Build ID, Mach-O UUID).
- [ ] App A→B không lộ proof/đơn A trong UI B dù đã được ký chính thức.
- [ ] Server B GET order73 trả 403; không bypass bằng spoofed app version/attestation.
- [ ] Retry `op-73` sau ACK loss ghi duy nhất một `BB-73`.
- [ ] Local `proof-73` 18 MiB giữ qua update bình thường và có hướng phục hồi khi signing mismatch.
- [ ] Có response plan cho signing key compromise, lost upload key, certificate expiry, store incident.
- [ ] Logs/CI evidence không chứa private keys, bearer tokens, raw proof/customer data.
- [ ] Chỉ report **COMPLETED** cho bước viết Markdown nếu readback đủ; **không** tự báo đã chạy store/device/SDK tests.
- [ ] Content QA chuyên môn, quiz và case-study thuộc các bước tiếp theo; bước này **không tự thực hiện STEP6**.

### 29.6. Mẫu báo cáo signing incident với trạng thái chưa thực thi

~~~yaml
incidentId: "DELIVERY-SIGNATURE-001"
evidenceStatus: "NOT_RUN"
platform: "android"
installedVersionCode: 420
candidateVersionCode: 421
packageName: "com.example.delivery"
installedChannel: "play-production"
installedSigner: "FP-S1 (fixture)"
candidateSigner: "FP-X1 (fixture)"
candidateCryptographicSignature: "NOT_VERIFIED"
knownGoodRegistry: "NOT_QUERIED"
artifactDigest: "NOT_CAPTURED"
updateInPlaceResult: "NOT_RUN"
pendingProofBytes: 18874368
tenantIsolation: "NOT_RUN"
receiptIdempotency: "NOT_RUN"
impact: "UNKNOWN"
decision: "NO_GO_PENDING_EVIDENCE"
owner: "release-engineering"
~~~

Không đưa giá trị `FP-S1`/`FP-X1` của bài học vào report production như hash SHA-256 thật. Trong incident thật, raw crash/install logs, signer certificate, APK/IPA byte hashes, device OS, signed registry record và CI run ID mới tạo thành evidence. **Không có gì trong YAML mẫu tự chứng minh một khóa đã bị đánh cắp hoặc một user mất dữ liệu.**

## 30. Nguồn chính thức, câu hỏi tự đánh giá và kết luận

### 30.1. Android: app signing, schemes, Play và kiểm chứng APK

- Android Developers — [Sign your app](https://developer.android.com/studio/publish/app-signing): Android release signing, upload key, app signing key và Play App Signing, reset upload key và key upgrade.
- Android Developers — [apksigner](https://developer.android.com/tools/apksigner): `sign`/`verify` APK, `--print-certs`, `--min-sdk-version`/`--max-sdk-version`, signature algorithms và lỗi verify.
- Android Open Source Project — [App signing](https://source.android.com/docs/security/features/apksigning): cách Android dùng signing certificate, update continuity, và các signing schemes.
- AOSP — [APK Signature Scheme v2](https://source.android.com/docs/security/features/apksigning/v2): APK Signing Block, integrity of ZIP structures và logic verification.
- AOSP — [APK Signature Scheme v3](https://source.android.com/docs/security/features/apksigning/v3): proof-of-rotation, relationship giữa signer certificates và Android OS versions.
- AOSP — [APK Signature Scheme v4](https://source.android.com/docs/security/features/apksigning/v4): incremental install, `.idsig` và yêu cầu có v2/v3 chữ ký nền.
- Android Developers — [Build your app from command line](https://developer.android.com/build/building-cmdline): Gradle build variants, AAB/APK outputs, signing và build tasks.
- Android Developers — [Android App Bundles](https://developer.android.com/guide/app-bundle): phân phối AAB, APK splits và lý do AAB không phải installed APK.
- Android Developers — [Include native symbols in release builds](https://developer.android.com/build/include-native-symbols): `SYMBOL_TABLE/FULL`, NDK symbols và khớp ELF Build ID, không thay thế app signing.
- Android Developers — [Play Integrity API](https://developer.android.com/google/play/integrity/overview): tín hiệu app/device integrity và backend validation; không thay user/resource authorization.

### 30.2. Apple: code signature, certificate, provisioning và phân phối

- Apple Developer — [Using the latest code signature format](https://developer.apple.com/documentation/xcode/using-the-latest-code-signature-format): hệ điều hành kiểm code signature, entitlements và App Store Connect xác minh/ký lại app.
- Apple Developer — [Certificates overview](https://developer.apple.com/help/account/certificates/certificates-overview): Apple Development vs Distribution certificates, roles và bảo vệ private signing identity.
- Apple Developer — [Create an App Store Connect provisioning profile](https://developer.apple.com/help/account/provisioning-profiles/create-an-app-store-provisioning-profile/): App ID, distribution certificate, profile và automatic signing.
- Apple Developer — [Xcode build settings reference](https://developer.apple.com/documentation/xcode/build-settings-reference): `CODE_SIGN_IDENTITY`, `CODE_SIGN_STYLE`, `CODE_SIGN_ENTITLEMENTS`.
- Apple Developer — [Distribute an app through the App Store](https://developer.apple.com/documentation/xcode/distributing-your-app-for-beta-testing-and-releases): archive/export signing, App Store Connect và TestFlight theo workflow hiện có.
- Apple Developer — [Add capabilities to your app](https://developer.apple.com/documentation/xcode/adding-capabilities-to-your-app): entitlements và App ID/capability configuration.
- Apple Developer — [Locating a missing debug symbol file](https://developer.apple.com/documentation/xcode/locating-a-missing-debug-symbol-file): dSYM/UUID đối chiếu, độc lập với code-signing certificate.
- Apple Developer — [TestFlight](https://developer.apple.com/testflight/): beta distribution và cơ chế khác với IPA Ad Hoc/enterprise.
- Apple Developer — [App Store Connect account help](https://developer.apple.com/help/app-store-connect/): roles, app record, build upload, version/review/distribution controls.
- Apple Developer — [Establishing your app's integrity](https://developer.apple.com/documentation/devicecheck/establishing-your-app-s-integrity): App Attest, availability và request assertions.
- Apple Developer — [Validating apps that connect to your server](https://developer.apple.com/documentation/devicecheck/validating-apps-that-connect-to-your-server): backend challenge, certificate chain và signed assertions, không thay identity/authz của user.

### 30.3. Tài liệu an toàn CI và nguồn gốc phần mềm

- GitHub Docs — [Secure use reference for GitHub Actions](https://docs.github.com/en/actions/reference/security/secure-use): least privilege, workflow dependencies, secrets, untrusted pull requests và protected environments.
- OWASP — [Mobile Application Security](https://mas.owasp.org/): integrity/trust threat model và test rủi ro mobile.
- SLSA — [Software supply-chain security framework](https://slsa.dev/): provenance evidence, build dependencies và artifact integrity.
- Gradle — [Dependency verification](https://docs.gradle.org/current/userguide/dependency_verification.html): xác minh dependencies bằng metadata/certificates/checksums.
- Apple Developer — [Xcode Cloud](https://developer.apple.com/documentation/xcode/xcode-cloud): Build/Test/Analyze/Archive và cloud signing/artifact workflow theo Apple.

**Lưu ý về phiên bản:** tài liệu và hành vi có thể thay đổi theo Android SDK/Build Tools, AGP, Google Play App Signing, Apple Xcode/codesign và Apple Developer Program. Trước khi sao chép lệnh, kiểm `--help` của tool phiên bản thực, quyền workspace, signing assets và đúng channel. App Store/Google Play có thể ký/đóng gói lại sản phẩm upload; phải xác minh đúng **artifact của từng chặng**, không đòi certificate/hash ở mọi chặng giống nhau. Các fixtures `DEMO123456`/`FP-S1`/`FP-U1`/`FP-X1` không là signing credential có thật.

### 30.4. Hai mươi câu hỏi tự kiểm

1. Chữ ký số bảo vệ những yếu tố nào, và vì sao nó không chứng minh code không có bug?
2. Tại sao một APK ký X1 vẫn có thể được `apksigner verify` báo hợp lệ nhưng không là Delivery chính thức?
3. SHA-256 của APK khác SHA-256 fingerprint của certificate như thế nào?
4. Tại sao package name/logo giống nhau không đủ để cập nhật bản Android đã cài?
5. Upload key U1 và app signing key S1 trong Play khác nhau ở chặng nào?
6. Vì sao người dùng có thể thấy signer S1 trên thiết bị trong khi CI ký AAB bằng U1?
7. Khi upload key U1 bị mất, có nhất thiết mất khả năng cập nhật app Play không?
8. Android APK signature v1/v2/v3/v4 giải những bài toán gì khác nhau?
9. V4 `.idsig` có thể thay hoàn toàn v2/v3 signing APK không?
10. Tại sao key upgrade S1→S2 cần kiểm Android OS/API và signing lineage?
11. Có được dùng `apksigner` để ký AAB không; công cụ nào phù hợp hơn?
12. Một Android OAuth provider đã đăng ký `FP-U1` có thể hỏng trên bản Play S1 vì sao?
13. Trên iOS, Team ID/App ID, certificate và provisioning profile liên hệ thế nào?
14. Vì sao signed entitlements sau export quan trọng hơn file `.entitlements` trong source?
15. Có nên khẳng định archive và exported IPA phải có SHA-256 bằng nhau không?
16. Vì sao certificate hết hạn không cho phép suy mọi App Store app đã cài lập tức chết?
17. Play Integrity và App Attest thay được backend B→73 authorization không?
18. Vì sao app ký hợp lệ S1 vẫn có thể chứa dependency độc hại trước bước ký?
19. Nếu APK update mismatch trong lúc A còn proof18MiB, vì sao không nên đề nghị uninstall?
20. Khi mọi signing checks PASS nhưng B xem được chứng từ A, release được phép GO không?

**Hướng trả lời:** (1) integrity/signing identity ở trust boundary, không tự bảo đảm đúng chức năng; (2) self-signed X1 không nằm trong known-good signer registry; (3) file bytes vs DER certificate; (4) OS signing/update rules, lineage/package/version; (5) chặng upload vs Play device APK; (6) Play signs distributed APKs S1; (7) Play có thủ tục reset upload key tùy điều kiện; (8) legacy JAR, APK block integrity, rotation, incremental install; (9) không; (10) compatibility/lineage varies; (11) không, AGP/JAR signing AAB; (12) runtime signer của Play là S1; (13) đúng team/app identity/capability/channel; (14) signed binary mới là chứng cứ quyền system; (15) không, hai artifacts; (16) phụ thuộc distribution trust policy; (17) không, server authz riêng; (18) signing diễn ra sau build; (19) uninstall có thể xóa sandbox/outbox; (20) **NO_GO P0 privacy**.

### 30.5. Mười nguyên tắc chốt bài

1. **Ký số xác minh integrity và danh tính theo khóa/trust policy, không xác nhận app không có lỗi.**
2. **Đọc actual signer certificate từ binary đã verify**, đừng tin một string trong package hoặc tên file.
3. **Đối chiếu signer với nguồn tin cậy độc lập**: Play app-signing cert, Apple Team/trust workflow hoặc signed release manifest.
4. **U1 để upload Play AAB; S1 ký APK được Play phân phối** trong mô hình hai khóa đã cấu hình.
5. **AAB và APK không ký/xác minh bằng cùng một công cụ**, và APK splits khác AAB upload.
6. **Apple certificates, provisioning, Team ID, App ID và entitlements tạo thành một hệ thống**, không chỉ fingerprint.
7. **Archive, exported IPA và App Store-installed app là các chặng khác nhau** có signer/hash provenance riêng.
8. **Mất hoặc lộ private key là security incident**; thiết kế rotation, quyền tối thiểu và khóa bất biến.
9. **Attestation khác code signing; code signing khác authentication/tenant authorization.**
10. **Không dùng cách sửa chữ ký khiến mất dữ liệu ngoại tuyến**, không bỏ test A/B privacy và idempotency.

**Kết luận:** mục đích của **code signing** không chỉ để một APK/IPA vượt qua màn cài đặt. Nó tạo bằng chứng mật mã để hệ điều hành/công cụ kiểm xem code được bảo vệ có còn nguyên và được ký bằng danh tính phù hợp hay không; kết hợp với certificate, provisioning/entitlements, store processing và signing continuity để quyết định cài đặt/cập nhật. Trên Android cần tách **upload key U1** khỏi **Play app-signing key S1**, đọc `apksigner` thật và kiểm key lineage theo Android API. Trên iOS cần hiểu **Team ID + Bundle ID + certificate/profile + signed entitlements**, kiểm `codesign` trên đúng archive/exported app, và nhớ App Store có bước xử lý/ký lại. Trong cả hai, **một chữ ký hợp lệ không cấp quyền cho tài khoản B đọc chứng từ A, không chống được dependency độc hại đã ký, không thay runtime attestation và không tự bảo vệ file ngoại tuyến `proof-73` qua update**. Chuỗi đúng là **nguồn mã/phụ thuộc được kiểm → artifact build xác định → ký trong môi trường an toàn → verify identity và bytes → phê duyệt chính artifact ấy → phân phối đúng channel → test signed update/authorization/data migration**. Các câu hỏi và mã trong bài là **bằng chứng thiết kế chưa thực thi**: không tuyên bố đã ký ứng dụng, chạy Android/iOS SDK/device/store pipeline hoặc hoàn thành vòng QA học thuật STEP 6.

