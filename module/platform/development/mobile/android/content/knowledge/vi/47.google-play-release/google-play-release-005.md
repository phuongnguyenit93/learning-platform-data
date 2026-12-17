# Tải AAB và kiểm tra cấu hình phân phối thiết bị

Một ứng dụng Android chạy tốt trên điện thoại của lập trình viên **chưa chắc được Google Play phân phối đến thiết bị của người học**. Tệp Android App Bundle (AAB) có thể hợp lệ, được ký đúng và tải lên thành công, nhưng một số mẫu máy vẫn bị đánh dấu không tương thích do `minSdk`, khai báo phần cứng, ABI/native libraries, loại thiết bị hoặc quy tắc loại trừ trong Play Console. Ngược lại, một AAB có thể đưa ứng dụng tới nhiều thiết bị hơn dự kiến nếu manifest khai báo tính năng phần cứng không bắt buộc nhưng mã ứng dụng lại ngầm giả định mọi máy đều có tính năng đó.

Bài **“Tải AAB và kiểm tra cấu hình phân phối thiết bị”** thuộc chương **Phát hành Google Play**, nằm trong lộ trình **ANDROID_APPLICATION_DEVELOPMENT**. Ứng dụng ví dụ dùng **Kotlin và Jetpack Compose** để hiển thị màn hình, **ViewModel/Flow** để quản lý trạng thái, **Room** để giữ ghi chú ngoại tuyến, **WorkManager** để đồng bộ khi đủ điều kiện. Chúng ta sẽ lần theo một bản phát hành cụ thể từ artifact build, Play App Signing, track kiểm thử, các tập thiết bị được hỗ trợ đến xác nhận một bản cập nhật **không xóa nháp Room hoặc gửi nhầm dữ liệu tài khoản**.

> **Ba cổng kiểm tra độc lập:** **(1)** AAB hợp lệ và đủ điều kiện upload, **(2)** bản phát hành được thiết lập đúng track/đối tượng/quốc gia, **(3)** thiết bị nhận đúng tập APK và ứng dụng hoạt động đúng sau cài hoặc nâng cấp. Không được suy cổng (3) đã đạt chỉ vì cổng (1) thành công.

**Lưu ý về thông tin thay đổi theo thời gian:** Tên menu Play Console, yêu cầu API mục tiêu, hạn mức, chính sách thử nghiệm và thời gian duyệt có thể thay đổi. Mọi mốc target/SDK, màn hình minh họa và cấu hình dưới đây là **dữ kiện học tập**, không phải khẳng định chính sách hiện hành. Khi phát hành thực, phải kiểm tài liệu Play Console/Android Developers và trạng thái của ứng dụng tại thời điểm upload.

## 1. Mục tiêu học tập

Sau bài, bạn có thể:

1. Giải thích sự khác biệt giữa `.aab` và `.apk`; vì sao Play dùng AAB để tạo các APK phù hợp thiết bị.
2. Phân biệt Play App Signing, **app signing key**, **upload key** và các chứng chỉ công khai.
3. Chuẩn bị bản phát hành có `applicationId`, `versionCode`, `versionName` và target API nhất quán.
4. Tạo Android App Bundle release đúng variant, kiểm artifact thực được build và tránh lộ khóa ký.
5. Kiểm AAB cục bộ bằng Android Studio/`bundletool` và thử tập APK sinh cho một device spec.
6. Thực hiện quy trình tải AAB lên một track thử nghiệm trong Play Console mà không nhầm “đã tải” với “đã phát hành”.
7. Đọc App Bundle Explorer để hiểu modules, split delivery, native libraries, metadata và phiên bản.
8. Dùng Device Catalog để phân biệt thiết bị được hỗ trợ, không tương thích và bị loại trừ theo chính sách.
9. Phân tích ảnh hưởng của `minSdk`, ABI, screen density, language resources và phần cứng bắt buộc lên khả năng phân phối.
10. Nhận ra các khai báo `uses-feature` vô tình loại máy dù chức năng camera/GPS chỉ là tùy chọn.
11. Phân biệt **khả năng cài** với **được nhìn thấy bản phát hành** bởi track, quốc gia, tài khoản hoặc chính sách.
12. Kiểm cả fresh install và in-place update với cùng `applicationId`, chữ ký và dữ liệu Room.
13. Kiểm module động, tài nguyên và native libraries khi app sử dụng chúng; không giả định mọi AAB đều có dynamic features.
14. Thiết kế test matrix, pre-launch checks, internal testing và rollback/forward-fix phù hợp.
15. Viết một báo cáo release gate có bằng chứng cho trạng thái AAB, phân phối và chức năng trên thiết bị.

## 2. Tình huống thực hành cố định: StudyNotes 1.7.0

Dùng các dữ kiện **giả định** sau để không nhầm với một ứng dụng hoặc Play Console thật:

| Thuộc tính | Giá trị ví dụ |
|---|---|
| Tên hiển thị | StudyNotes |
| `applicationId` | `com.example.studynotes` |
| Tên module Android | `:app` |
| Bản đang được dùng ở nhóm test | `versionCode=106`, `versionName="1.6.0"` |
| Bản chuẩn bị upload | `versionCode=107`, `versionName="1.7.0"` |
| `minSdk` | API **26** |
| `compileSdk` | API **35** (mốc ví dụ) |
| `targetSdk` | API **35** (mốc ví dụ, phải kiểm yêu cầu Play hiện hành) |
| Artifact muốn tạo | `app-release.aab` |
| Kênh thử nghiệm đầu tiên | **Internal testing** của ứng dụng ví dụ |
| Nội dung app | Compose editor, Room, WorkManager; ảnh qua Photo Picker là tùy chọn |
| Không phụ thuộc bắt buộc | Camera vật lý, GPS, NFC |
| Nếu có native code | Phải đánh giá ABI/64-bit/page-size theo thực tế; giả sử **không có mã native tự viết** trong baseline |
| Hai thiết bị ví dụ | D1: Android API35 arm64; D2: Android API26 arm64, không có camera |
| Dữ liệu cập nhật | Account A, note A/N42, localRevision6, ackedLocalRevision5, command C6 chưa ACK |
| Account đối chứng | B/N42 có nội dung khác, không được truy cập A/N42 |

### 2.1. Hai mục tiêu cần chứng minh

**Mục tiêu phát hành:** AAB 107 được chấp nhận ở track thử nghiệm và được phân phối đúng tới D1/D2 nếu chúng đáp ứng các điều kiện tương thích đã chủ định. Không có yêu cầu rằng mọi máy Android trên thế giới phải được hỗ trợ.

**Mục tiêu dữ liệu:** Khi người học nâng từ bản 106 lên 107, note A/N42 vẫn có nội dung local, `C6` còn pending khi server chưa ACK, và session B không xem được A. Đây là regression bắt buộc vì **một bản phát hành phân phối đúng vẫn có thể làm hỏng dữ liệu**.

### 2.2. Các ca cài đặt phải tách

- **Fresh install 107:** không có dữ liệu Room từ bản 106, kiểm launcher/permission/startup.
- **In-place update 106 → 107:** cùng `applicationId`, chữ ký/đường phân phối hợp lệ, **không xóa dữ liệu**, kiểm migration và outbox.
- **Cài bằng bundletool cục bộ:** kiểm split APK trên device spec, **không đồng nhất với Play đã duyệt/phân phối**.
- **Cài từ Play testing track:** kiểm cả eligibility của tester/track/thiết bị và cách Play giao APK.

Không cộng dồn kết quả từ các ca riêng; đặc biệt, không dùng dữ liệu đã được server ACK từ ca online cho ca đòi kiểm trạng thái offline.

## 3. AAB là artifact phân phối, không phải APK cài trực tiếp

`Android App Bundle (.aab)` là định dạng xuất bản chứa code và tài nguyên để hệ thống phân phối tạo **tập APK tối ưu cho thiết bị**. Một người dùng thường nhận base APK và những configuration splits liên quan, thay vì cài trực tiếp file `.aab` qua Android package installer.

~~~mermaid
flowchart LR
    Code["Code và resources của StudyNotes"] --> Bundle["Release AAB 107"]
    Bundle --> Upload["Play Console: upload"]
    Upload --> Signing["Play App Signing / generated APKs"]
    Signing --> Choice{"Thiết bị và eligibility"}
    Choice --> D1["D1: arm64 + density/lang phù hợp"]
    Choice --> D2["D2: arm64 + config phù hợp"]
    Choice --> NotEligible["Thiết bị/đối tượng không đủ điều kiện"]
~~~

**Đây là sơ đồ khái niệm.** Play thực tế còn xét track, quốc gia, trạng thái rollout, chính sách, manifest constraints và cấu hình phân phối khác. Đừng suy rằng server Play nhận AAB rồi gửi **cùng một APK universal** đến tất cả người dùng.

### 3.1. Phân biệt artifact và việc cài

| Đối tượng | Vai trò | Điểm cần kiểm |
|---|---|---|
| `.aab` | Artifact upload lên Play | Hợp lệ, modules, manifest, version và upload signature |
| `.apk` / split APKs | Được cài trên thiết bị | Split set hoàn chỉnh, ABI/resources, signing và runtime |
| `.apks` (bundletool archive) | Tập APK tạo từ bundle để test | Device spec, install tool đúng, không mở như một APK đơn |
| Play testing release | Một bản phát hành trên track | Tester, version, distribution, review/status |
| Play production release | Phân phối tới người dùng thuộc đối tượng | Staged rollout, quốc gia, chính sách và giám sát sau phát hành |

### 3.2. Vì sao dùng split APK?

Một app có thể chứa tài nguyên cho nhiều density, ngôn ngữ hoặc native ABI. Với Android App Bundle, Play có thể cung cấp những splits tối ưu cho một thiết bị cụ thể, giúp tránh tải một số tài nguyên không cần. Cấu hình này phụ thuộc bundle options và cách module/asset được đóng gói; không mặc định mọi tài nguyên đều là một split riêng ở tất cả build.

### 3.3. AAB không tự bảo đảm tương thích

Bundle hợp lệ về cấu trúc không có nghĩa app thực thi được trên API26, UI Compose không bị che hay WorkManager chạy đúng. Tính đúng lúc chạy cần các test độc lập. Một manifest `uses-feature required=true` có thể giới hạn thiết bị trước cả khi người dùng thử cài.

## 4. Play App Signing: upload key và app signing key

Với Play App Signing, Google Play quản lý khóa ký ứng dụng dùng để ký APK phân phối tới thiết bị; developer ký bản AAB upload bằng **upload key** phù hợp để xác nhận quyền upload. Hai vai trò này cần phân biệt, kể cả khi trong một số quy trình khóa/chứng chỉ ban đầu có liên hệ theo tùy chọn enrollment.

| Thành phần | Dùng vào việc gì? | Hậu quả khi nhầm |
|---|---|---|
| **Upload key** | Xác thực artifact developer tải lên Play | Upload bị từ chối nếu chữ ký không đúng khóa đăng ký |
| **App signing key** | Ký APK cuối được Play phát tới thiết bị | Chữ ký của APK người dùng phải duy trì theo cơ chế update/rotation hợp lệ |
| **Upload certificate** | Chứng chỉ công khai tương ứng upload key | Không phải private key, dùng để Play kiểm chữ ký upload |
| **App signing certificate** | Chứng chỉ của khóa ký APK phát hành | Có thể cần cho OAuth, API providers, app links/integrations |
| **Debug key** | Ký bản debug để phát triển | Không nên dùng thay release upload key |

### 4.1. Không phát tán khóa riêng

Không ghi private key, keystore password, `keyAlias` nhạy cảm hoặc service account credentials vào mã nguồn công khai, bài học, logs hay thư mục artifact chia sẻ. Dùng secret management/CI signing phù hợp. Một tệp `.aab` đã ký không chứa lý do để chia sẻ keystore private cho mọi thành viên.

### 4.2. Reset upload key không đồng nghĩa reset app signing key

Khi upload key mất/bị lộ, có quy trình yêu cầu thay/reset upload key theo Play App Signing và quyền tài khoản liên quan. Điều đó khác với thay khóa ký APK của người dùng; không hứa có thể tự đổi app signing key bằng cách thay một file `.jks` trong Gradle.

### 4.3. Kiểm chứng chỉ cho tích hợp bên ngoài

Nếu StudyNotes dùng Google Sign-In, OAuth hoặc Android App Links có kiểm chứng, môi trường Play-signed APK có thể mang app signing certificate khác với APK upload/local. Cấu hình fingerprints/API credentials cần xét đúng chứng chỉ theo kênh cài. Không lấy certificate của debug APK rồi kết luận Play install sẽ dùng chung.

### 4.4. Chứng chỉ và khả năng update

Android xác minh tính liên tục/chính sách rotation của chữ ký khi cập nhật cùng package. In-place update có thể thất bại nếu thử chèn một APK ký bằng key không phù hợp lên bản Play-signed đã cài. Đó là vấn đề **đường ký/cài đặt**, không phải lỗi Room migration. Tách test install strategy trước khi quy blame cho database.

## 5. VersionCode, versionName, package name và target API

Ví dụ cấu hình release trong `app/build.gradle.kts`:

~~~kotlin
android {
    namespace = "com.example.studynotes"
    compileSdk = 35

    defaultConfig {
        applicationId = "com.example.studynotes"
        minSdk = 26
        targetSdk = 35
        versionCode = 107
        versionName = "1.7.0"
    }
}
~~~

Đây là cấu hình **minh họa của một bản build**, không phải phiên bản target API mới nhất hay cấu hình plugin hoàn chỉnh. Để chạy thật, cần Android Gradle Plugin/dependencies, signing configuration và flavor/build type tương ứng.

### 5.1. Vì sao versionCode quan trọng?

`versionCode` là mã phiên bản dạng số mà Android/Play dùng để phân biệt và sắp xếp đường cập nhật. Bản release mới phải đáp ứng quy tắc tăng/không trùng mã phiên bản đã sử dụng trong phạm vi ứng dụng và track liên quan. **Đừng chỉ đổi versionName từ 1.6.0 thành 1.7.0** rồi giữ nguyên versionCode 106.

### 5.2. VersionName không quyết định cài bản mới hơn

`versionName` là chuỗi hiển thị cho người dùng, có thể dùng định dạng của dự án. Bản 1.7.0 với code 106 không tự được xem là update hợp lệ của bản code 106 chỉ vì số tên trông lớn hơn. Lịch sử release Play và yêu cầu versionCode phải kiểm độc lập.

### 5.3. ApplicationId là định danh ứng dụng

`com.example.studynotes` trong ví dụ là package giả định. Một khi app đã xuất bản, thay applicationId thường được hệ thống/Play xem như **một ứng dụng khác**, không phải bản cập nhật trực tiếp cho người dùng cũ. Đừng “sửa lỗi upload” bằng cách đổi applicationId rồi làm mất đường nâng cấp dữ liệu.

### 5.4. Target API requirements luôn có thời điểm áp dụng

Google Play có chính sách target API theo năm, loại ứng dụng, loại thiết bị và mốc áp dụng. Không thể kết luận API35 chắc chắn đạt yêu cầu Play tại thời điểm đọc bài. Trước upload, kiểm trang chính sách hiện hành và các thông báo trong chính Play Console của ứng dụng.

## 6. Chuẩn bị một release candidate đáng kiểm

Một AAB “build thành công” chưa đủ để upload. Trước tiên chốt **release candidate**:

| Nhóm | Việc chuẩn bị |
|---|---|
| Source | Commit/tag cố định, dependency lock/provenance phù hợp |
| Variant | `release`, không nhầm `debug` hoặc `staging` |
| Version | App ID, versionCode107, versionName1.7.0 |
| Signing | Upload key đã thiết lập đúng, secret không lộ |
| Manifest | min/target SDK, permissions, exported, `uses-feature` có chủ đích |
| Data | Room migration, outbox/Worker, app-private storage kiểm thử |
| UI | Compose editor, Back, IME/insets trên các API hỗ trợ |
| Policy | Data safety, privacy policy, content/app access, target requirements và form liên quan |
| Distribution | Internal testing track, tester group, quốc gia/đối tượng được phép |
| Evidence | Test reports, release notes, artifact checksum, blockers |

### 6.1. Đóng băng thay đổi cho thử nghiệm

Nếu giữa lúc tạo bản AAB và lúc kiểm Device Catalog nhóm lại đổi `minSdk`, camera `uses-feature` hoặc native libraries, kết quả của AAB cũ không còn đại diện cho bản mới. Ghi rõ SHA của artifact và build; nếu thay đổi các điều kiện phân phối, **build/upload bản mới và kiểm lại**.

### 6.2. Phân biệt local validation và Play validation

Gradle, bundletool và lint tìm một số lỗi trong artifact. Play Console còn có quy tắc server-side, ký, device catalog, policy review và release workflow. Một lệnh local pass không có quyền thay kết quả Play Console.

### 6.3. Không upload bản chứa endpoint/secret thử nghiệm nhầm

Đảm bảo bản production hoặc testing track dùng backend/test data phù hợp mục đích, không nhúng API private key/địa chỉ debug gây rò dữ liệu. App có thể là release variant nhưng vẫn trỏ tới dev endpoint do build config sai; kiểm phần này như một release gate riêng.

## 7. Tạo AAB bằng Android Studio hoặc Gradle

Với project Android dùng Gradle và module `:app`, lệnh ví dụ:

~~~bash
# macOS / Linux
./gradlew :app:bundleRelease
~~~

~~~powershell
# Windows PowerShell
.\gradlew.bat :app:bundleRelease
~~~

Đường dẫn artifact thường gặp cho variant đơn giản:

~~~text
app/build/outputs/bundle/release/app-release.aab
~~~

**Không xem đường dẫn là bất biến:** build flavors, variant name và AGP có thể tạo tên/thư mục khác. Hãy xác nhận bằng output của Gradle hoặc Android Studio, tránh upload AAB của lần build cũ.

### 7.1. Android Studio và signing wizard

Android Studio có quy trình tạo signed app bundle/APK. Chọn **Android App Bundle**, chọn đúng release variant, đúng upload key/keystore và cấu hình ký. Không nhầm với hành động **Run** trong Studio, thường cài bản debug APK lên thiết bị.

### 7.2. Chữ ký release và bảo vệ secret

CI có thể lấy keystore/password từ secret store; developer cục bộ có thể dùng protected local properties theo chính sách dự án. Không commit `upload-key.jks` hoặc password vào repository. Nếu upload key chưa enrollment đúng trên Play, việc file được ký thành công không bảo đảm Play chấp nhận.

### 7.3. Kiểm build output

Một bước checklist nhỏ sau build:

~~~text
Candidate: StudyNotes 1.7.0 / versionCode 107
Expected: :app bundleRelease artifact
File: app-release.aab (đúng variant, mới tạo)
Package: com.example.studynotes
minSdk: 26
targetSdk: 35 (mốc ví dụ)
Signing: upload certificate phù hợp Play Console
Checksum: SHA-256 của artifact đã chọn
~~~

Các giá trị trên phải được **đọc từ artifact/build metadata thực**, không chỉ ghi theo dự định trong ticket.

## 8. Bundletool: kiểm định artifact trước khi upload

`bundletool` là công cụ Android tạo/kiểm tập APK từ AAB để giúp đánh giá cách bundle được phân phối. Cú pháp thay đổi theo phiên bản tool; ví dụ dưới đây là dạng lệnh minh họa, cần dùng bản bundletool tương thích và xác nhận output.

### 8.1. Validate cấu trúc AAB

~~~bash
java -jar bundletool.jar validate \
  --bundle=app-release.aab
~~~

Trên Windows PowerShell, có thể dùng **một dòng** tránh khác biệt ký tự nối dòng:

~~~powershell
java -jar bundletool.jar validate --bundle=app-release.aab
~~~

`validate` kiểm tính hợp lệ về mặt bundle format; nó **không** thay Play Console upload checks, policy review hoặc kiểm app chạy đúng trên thiết bị.

### 8.2. Đọc manifest trong AAB

~~~powershell
java -jar bundletool.jar dump manifest --bundle=app-release.aab --module=base
~~~

Dùng kết quả để đối chiếu `package/applicationId`, min/target SDK, permissions và khai báo features trong manifest đã đóng gói. Với dynamic feature modules, inspect thêm phần phù hợp, không chỉ nhìn manifest nguồn.

### 8.3. Sinh device spec từ máy kết nối

~~~powershell
java -jar bundletool.jar get-device-spec --output=device-d1.json
~~~

Cần `adb` kết nối đúng một thiết bị/thiết bị được chọn theo tùy chọn tool. Device spec có thể chứa thuộc tính máy; khi lưu artifact cần tuân thủ chính sách dữ liệu thiết bị.

### 8.4. Tạo tập APK cho một spec

~~~powershell
java -jar bundletool.jar build-apks --bundle=app-release.aab --output=d1.apks --device-spec=device-d1.json
~~~

Tập `d1.apks` phù hợp spec đang kiểm, không tự chứng minh D2 hoặc mọi máy khác được hỗ trợ. Tùy bundletool/signing options, các APK tạo cục bộ có thể được ký bằng khóa kiểm thử khác Play; điều đó phù hợp với test cấu trúc/cài, nhưng **không** thể dùng để kết luận chữ ký Play cuối cùng.

### 8.5. Cài tập APK lên thiết bị kiểm thử

~~~powershell
java -jar bundletool.jar install-apks --apks=d1.apks
~~~

Chạy trên D1 có device config tương ứng; nếu archive tạo cho D1 mà thử cài trên D2 khác ABI/density/API, kết quả không đại diện cho cách Play sẽ chọn APK cho D2. Nếu đã có app Play-signed trên thiết bị, vấn đề signature mismatch có thể khiến lệnh cài không cho update; dùng môi trường sạch hoặc đường cài đúng để test.

## 9. Những gì AAB có thể tách theo cấu hình

Play có thể tạo configuration splits từ AAB theo nhiều chiều, tùy bundle cấu hình và tài nguyên có mặt:

| Chiều cấu hình | Ví dụ | Ý nghĩa thực tế |
|---|---|---|
| **ABI** | arm64-v8a, armeabi-v7a, x86_64 | Native libraries nào được giao tới thiết bị |
| **Screen density** | mdpi, hdpi, xhdpi, xxhdpi | Tài nguyên density phù hợp |
| **Language** | vi, en... | Một số language resources được phân phối theo cấu hình ngôn ngữ |
| **Dynamic features** | Module chỉ cài khi cần hoặc có điều kiện | Tính năng không nhất thiết có ngay trong base |
| **Asset delivery** | Asset packs, điều kiện/kiểu delivery | Tài nguyên lớn có thể được giao theo quy tắc khác base APK |

### 9.1. Language splits và fallback

Nếu người dùng Việt Nam đổi ngôn ngữ điện thoại, app phải có string resources/fallback đúng. Không coi thiếu một language split ở local test là bằng chứng người dùng không bao giờ thấy màn tiếng Việt; kiểm cấu hình bundle, app languages và install path thực.

### 9.2. Density không phải thiết bị hỗ trợ hay không

Việc Play chọn density resources khác nhau thường là tối ưu kích thước/giao diện, không có nghĩa một máy bị loại chỉ vì không có bitmap đúng density. Android có thể scale/fallback theo tài nguyên. Device compatibility còn phụ thuộc `minSdk`, required features, ABI và các quy tắc khác.

### 9.3. Dynamic modules cần test tải khi mất mạng

Nếu StudyNotes đặt tính năng đính kèm ảnh trong on-demand dynamic feature, một máy offline sau cài base module có thể chưa có feature đó. UX phải hiển thị yêu cầu tải hoặc đường dự phòng, không crash vì gọi class/resource từ module chưa được cài. **Nếu dự án không có dynamic feature, đánh dấu N/A**, không tự sáng tạo dependency.

## 10. Tải AAB lên Play Console: các bước và ranh giới quyền

Khi đã có `app-release.aab` được ký, hãy mở **ứng dụng đúng package** trong Google Play Console bằng một tài khoản có quyền phù hợp. Giao diện và tên menu thay đổi theo thời điểm; quy trình khái quát:

1. Xác định ứng dụng `com.example.studynotes`, xem tên package, app signing setup và track muốn dùng.
2. Chọn một **testing track** phù hợp, ví dụ **Internal testing** trong mục Test and release/Testing.
3. Chọn tạo một bản release mới hoặc tiếp tục draft release hiện có theo giao diện.
4. Upload `app-release.aab` đã kiểm; chờ Play xử lý bundle.
5. Đọc thông báo **errors, warnings, version code, target SDK, signing** và mọi yêu cầu từ trang release.
6. Kiểm đúng versionCode 107/variant/commit; điền release notes và thông tin cần thiết.
7. Kiểm lại tester eligibility, phân phối và các bước review/publishing trước khi submit thay đổi theo quy trình.
8. Sau khi release có trạng thái cho phép, cài từ **đường Play testing track thực** trên thiết bị đủ điều kiện và xác nhận bản được phân phối.

**Không có nghĩa là upload tự động publish:** Tải tệp, lưu bản nháp release, gửi xét duyệt, phê duyệt và thực sự đến người dùng có thể là các trạng thái khác nhau. Một số ứng dụng dùng **managed publishing**, App content declarations hoặc bước review bổ sung. Phải đọc trạng thái hiển thị trong chính Play Console.

### 10.1. Chọn đúng track

| Track / cơ chế | Mục tiêu thường gặp | Cần hiểu |
|---|---|---|
| **Internal testing** | Kiểm nhanh nhóm phát triển/QA giới hạn | Chỉ tester đủ điều kiện; không phải production |
| **Closed testing** | Nhóm người dùng giới hạn, kiểm nghiệm rộng hơn | Eligibility, feedback và thủ tục từng app |
| **Open testing** | Tiếp cận rộng hơn tùy trạng thái app | Có thể có yêu cầu/quy tắc review khác |
| **Production** | Người dùng đủ điều kiện phát hành chính thức | Cần review, rollout và giám sát rõ |
| **Internal app sharing** | Chia sẻ artifact test theo một cơ chế riêng | Không đồng nghĩa release của testing track và có các quy tắc signing/eligibility riêng |

Tên menu và giới hạn thành viên/điều kiện từng track có thể thay đổi; không gán một con số tester hoặc mốc review cố định cho mọi tài khoản.

### 10.2. Kiểm artifact hiển thị sau upload

~~~text
Application: com.example.studynotes
Expected bundle: versionCode 107
Expected user version: 1.7.0
Artifact: đã ký bằng upload key đăng ký hợp lệ
Expected minSdk: 26
Expected targetSdk: 35 (mốc học tập)
Track intended: Internal testing
Upload/release status: đọc từ Play Console
~~~

Tất cả các dòng là **expected data** của bài, không phải thông báo Play đã chấp nhận bản thật. Nếu Play báo versionCode duplicate, package mismatch, signing mismatch hoặc policy blocker, phải xử lý nguyên nhân; không đổi package/khóa hoặc tăng versionCode ngẫu nhiên rồi mất provenance.

### 10.3. Quyền console là một phần cấu hình phát hành

Developer, release manager và reviewer có thể có các quyền khác nhau với ứng dụng/track. Đảm bảo người upload có quyền được cấp theo nguyên tắc tối thiểu. Không chia sẻ password Play Console hoặc service account JSON trong chat/issues; dùng quyền/quy trình được tổ chức chấp thuận.

### 10.4. Nhận lỗi upload và hướng điều tra

| Thông báo/vấn đề giả định | Kiểm trước |
|---|---|
| APK/AAB version code đã dùng | Lịch sử release/track và versionCode trong artifact |
| Chữ ký upload không phù hợp | Upload certificate, keystore/CI signing variant |
| App ID không khớp | `applicationId`, flavor và app đang chọn trong Console |
| Target API không đạt | Chính sách Play tại thời điểm upload, OS/target của bundle |
| App content chưa hoàn tất | Form Data safety, content rating, app access, privacy, declarations |
| Artifact có code/resources không hợp lệ | Local bundle validation, merged manifest, lint |
| Bị cảnh báo thiết bị không hỗ trợ | Device Catalog, minSdk/uses-feature/ABI và exclusions |

Không phải mọi cảnh báo đều là một lỗi kỹ thuật trong AAB; có thể là chính sách tài khoản, nội dung cửa hàng hoặc một thay đổi đang chờ duyệt.

## 11. Cách xử lý errors và warnings sau upload

Một thực hành tốt là chia những gì Play Console hiển thị thành ba cấp:

- **Blocker:** console không cho tiếp tục/submit release; phải sửa chính xác điều kiện báo lỗi.
- **Warning:** có nguy cơ ảnh hưởng phân phối/chất lượng, cần điều tra và ghi quyết định chấp nhận hoặc sửa.
- **Informational:** thay đổi về tối ưu, kích thước hoặc định dạng; không suy toàn bộ đều không quan trọng.

### 11.1. Đừng biến error thành warning bằng cách giảm target

Nếu Play yêu cầu mức target API mới hơn, hạ target để né hành vi hệ thống không giải quyết yêu cầu và có thể khiến bản upload bị từ chối. Cần nâng target theo lộ trình phù hợp, kiểm Android behavior changes và chạy regression.

### 11.2. Đừng đổi versionCode mà không ghi tương ứng source

Nếu build AAB 107 bị lỗi policy, nhóm sửa code rồi tạo AAB 108, phải ghi lại source commit/build ID và tester sẽ dùng bản nào. Không lưu hai AAB khác nhau cùng versionCode mà team không phân biệt được artifact; Play có các ràng buộc về mã phiên bản và release history.

### 11.3. Kiểm trạng thái review và publishing

Một release có thể ở bản nháp, đang chờ review, đã được duyệt nhưng chưa publish theo managed publishing, đang rollout hoặc đã hoàn tất. Nếu tester không thấy app, không tự chẩn đoán Device Catalog trước khi kiểm **release đã có hiệu lực với tester chưa**.

### 11.4. Thu bằng chứng hạn chế dữ liệu riêng tư

Ghi console status, error code/message, versionCode, package, track, device model và timestamp. Che thông tin tài khoản không liên quan, email tester, signing credentials và dữ liệu app trong screenshot/issue khi chia sẻ.

## 12. App Bundle Explorer: nhìn artifact Play đang xử lý

Sau khi upload/processing phù hợp, Play Console cung cấp công cụ kiểu **App Bundle Explorer** hoặc trang chi tiết app bundle để xem artifacts, cấu trúc, modules và thông tin phân phối. Vị trí menu và các chỉ số có thể đổi theo phiên bản console.

### 12.1. Các điều cần ghi cho bản 107

| Mục | Câu hỏi |
|---|---|
| Application ID | Đúng `com.example.studynotes` chưa? |
| Version code/name | Đúng 107/1.7.0 và không nhầm artifact? |
| Base module | Có code/resources cần để khởi chạy và đọc Room? |
| Min/target API | Phù hợp điều kiện sản phẩm và chính sách hiện hành? |
| ABI/native code | Các thiết bị mục tiêu có library tương thích? |
| Languages/densities | Có resources cần thiết, fallback đúng? |
| Delivery modules | Dynamic module/asset pack nào được giao khi nào? |
| Download size/install size | Có bất thường so với bản trước, đúng định nghĩa chỉ số? |
| Signing | Hiển thị certificate/Play App Signing phù hợp |
| Generated APKs | Tập APK được giao cho thiết bị/spec quan tâm có đúng? |

### 12.2. Đừng đánh đồng upload size và download size

File `.aab` chứa tài nguyên cho nhiều cấu hình; download size Play báo cho một thiết bị có thể thấp hơn do splits. Install size cũng khác compressed download size. Khi so sánh 106 với 107, ghi **cùng loại metric và device configuration**; không lấy AAB bytes của bản này so với APK download bytes bản kia.

### 12.3. Chỉ số kích thước theo thiết bị

Nếu bản AAB 107 có native libraries cho nhiều ABI hoặc ảnh density lớn, kích thước người dùng thực tải phụ thuộc cấu hình và split delivery. Kiểm size representative devices như D1/D2 và lưu giới hạn. Một con số “app nặng 80 MB” không đủ kết luận tất cả máy tải 80 MB.

### 12.4. Khi phân phối có module động

Nếu một feature được giao on-demand, App Bundle Explorer cho thấy module có tồn tại, nhưng phải thử runtime request/cài feature dưới mạng chậm, offline, user cancel và thiếu dung lượng. Không thể chỉ nhìn module list rồi kết luận UX on-demand hoạt động.

### 12.5. Cẩn thận tài nguyên nội dung nhạy cảm

Tệp asset đưa vào AAB có thể đến tay người dùng trên một số thiết bị. Không đặt API secrets, private DB seed, khóa ký, hoặc nội dung ghi chú cá nhân vào assets/modules với hy vọng chỉ Play Console nhìn thấy chúng.

## 13. Device Catalog: phân biệt “supported”, “excluded” và “unsupported”

**Device Catalog** trong Play Console là nơi quan sát các mẫu thiết bị Android và lý do ứng dụng có hoặc không thể được phân phối/cài theo cấu hình. Các nhãn/chỉ số/tập device models phụ thuộc thời điểm, ứng dụng, loại thiết bị và console UI.

| Nhóm khái niệm | Ý nghĩa thực hành |
|---|---|
| **Supported/compatible** | Thiết bị đáp ứng các điều kiện kỹ thuật mà Play biết cho phiên bản/cấu hình app |
| **Unsupported/incompatible** | Không thỏa điều kiện như minSdk, features, ABI hoặc quy tắc liên quan |
| **Excluded** | Thiết bị bị loại khỏi phân phối bởi quyết định/quy tắc exclusion trong Console |
| **Unknown/not listed** | Model/variant chưa được catalog thể hiện theo dữ liệu hiện tại hoặc không thuộc phạm vi tìm kiếm |
| **Eligible to receive this release** | Ngoài hỗ trợ kỹ thuật còn cần track, thị trường, trạng thái phát hành và account phù hợp |

Các trạng thái này **không hoàn toàn đồng nghĩa**. Một máy được đánh dấu supported có thể không nhìn thấy release internal testing nếu user chưa tham gia track hoặc release còn draft. Một máy bị excluded có thể có phần cứng đủ chạy nhưng vẫn không được Play phân phối do chính sách phân phối.

### 13.1. Bộ câu hỏi khi D2 không tìm thấy app

1. D2 chạy OS API nào? Có thấp hơn `minSdk=26` không?
2. ABI, hardware features, screen/device category có thỏa manifest không?
3. Device Catalog có hiển thị lý do unsupported/excluded?
4. Tester đã opt in đúng track, dùng đúng tài khoản trên thiết bị?
5. Release 107 có trạng thái phát hành phù hợp với tester chưa?
6. Quốc gia/khu vực/thiết bị có bị giới hạn ở release/app settings liên quan?
7. User có đang thấy bản code106 do rollout/track/version eligibility?
8. Máy có Play Store/Google Play services được hỗ trợ và trạng thái device certification phù hợp?
9. Cache/synchronization của storefront có làm kết quả chưa cập nhật? Có cần kiểm lại trạng thái sau khi release được hệ thống xử lý?
10. Có quy tắc managed device/enterprise/parental controls hoặc hình thức phân phối khác liên quan không?

Không nhảy thẳng tới “sửa `minSdk`” nếu vấn đề là user chưa đủ điều kiện testing track.

### 13.2. Kiểm theo model và variant

Một tên thương mại có thể có nhiều cấu hình RAM, ABI, Android version hoặc tính năng phần cứng. Không suy một model D2 duy nhất đại diện tất cả variants. Ghi model identifier, API, ABI, density và catalog reason nếu có; đặc biệt khi chỉ một số biến thể không tương thích.

### 13.3. Exclusion chủ động cần có lý do

Loại trừ thiết bị chỉ vì một crash chưa điều tra có thể làm giảm phạm vi người dùng. Có những trường hợp exclusion tạm thời hợp lý (lỗi phần cứng/driver nghiêm trọng, bảo mật hoặc tính năng không thể hỗ trợ), nhưng cần bằng chứng, owner, thời điểm xem lại và chính sách phát hành phù hợp. Không dùng exclusions để che lỗi quá rộng mà người dùng đáng lẽ có thể được hỗ trợ.

### 13.4. Quan sát thời điểm trước và sau upload

AAB mới có thể thay đổi minSdk/required features/ABI, dẫn đến số lượng máy supported thay đổi. Ghi snapshot Device Catalog hoặc báo cáo so sánh bản trước/sau nếu công cụ cung cấp; xác định **lý do thiết bị mất hoặc được hỗ trợ**, không chỉ báo một con số tổng.

## 14. Manifest là hợp đồng phân phối, không chỉ runtime

Play dựa vào thông tin trong manifest/bundle để xác định điều kiện tương thích. Một số permissions có thể hàm ý hardware features nếu bạn không khai báo `uses-feature` rõ; thiết bị thiếu feature đó có nguy cơ bị lọc dù chức năng thực tế chỉ là tùy chọn.

### 14.1. Camera tùy chọn phải khai báo đúng

StudyNotes dùng Photo Picker để chọn ảnh, **không cần camera vật lý** để đọc ghi chú. Nếu có một chức năng chụp ảnh tùy chọn về sau, có thể khai báo:

~~~xml
<manifest xmlns:android="http://schemas.android.com/apk/res/android">
    <uses-feature
        android:name="android.hardware.camera"
        android:required="false" />

    <application>
        <!-- Các thành phần ứng dụng -->
    </application>
</manifest>
~~~

Nếu app dùng `android.permission.CAMERA` cho một tính năng optional, cần kiểm **các hardware features có thể được Play suy ra từ permission**, chẳng hạn camera/autofocus khi applicable, và khai báo required false cho tất cả những feature thực sự không bắt buộc. Không chỉ thêm một dòng rồi khẳng định mọi máy không camera đã được hỗ trợ.

### 14.2. Runtime guard cho phần cứng tùy chọn

~~~kotlin
val hasCamera = context.packageManager
    .hasSystemFeature(
        PackageManager.FEATURE_CAMERA_ANY
    )

if (hasCamera) {
    // Có thể hiển thị chức năng chụp ảnh khi user muốn.
} else {
    // Chỉ cho chọn ảnh/đính kèm từ tệp được phép.
}
~~~

Đoạn code là một kiểm tra capability phần cứng, **không thay runtime CAMERA permission** hoặc xử lý lifecycle camera. Phần mềm cần có fallback thực sự khi thiết bị không có camera, không chỉ bỏ cờ required rồi crash sau khi người dùng mở tính năng.

### 14.3. GPS/NFC/Bluetooth có thể lọc máy

Nếu ứng dụng không cần GPS/NFC/Bluetooth để mở note, tránh tuyên bố các feature đó là bắt buộc do copy manifest từ template khác. Khi app có một tính năng chỉ dành cho hardware đặc biệt, quyết định rõ **có loại thiết bị không có hardware** hay thiết kế fallback. Kiểm permission và uses-feature cùng nhau.

### 14.4. Merged manifest quyết định

Đọc manifest của **AAB thật**, không chỉ manifest nguồn module app. SDK library có thể thêm permissions, services hoặc features; điều đó ảnh hưởng Play filtering. Một dependency nâng cấp có thể làm số máy compatible giảm dù code StudyNotes không đổi. Review diff merged manifest và Bundle Explorer.

### 14.5. Không dùng `maxSdkVersion` để che các máy chưa test

Tùy use case có những API/manifest attributes giúp giới hạn OS, nhưng một giới hạn maxSdk cứng có thể làm app không còn được cài/update trên máy mới dù vẫn chạy được. Không dùng maxSdk như thay thế việc kiểm target behavior changes và sửa tương thích.

## 15. minSdk và OS version: ranh giới rõ nhất

Với `minSdk=26`, một thiết bị chạy Android API25 nằm ngoài phạm vi cài đặt của bản app theo cấu hình. Đây là quyết định hỗ trợ thiết bị, không phải lỗi Play Console khi user không thấy app.

| Thiết bị | OS API | Với minSdk26 | Cần kiểm gì thêm? |
|---|---:|---|---|
| D0 | 25 | **Không được hỗ trợ** theo minSdk | Không phải lỗi nếu đây là chính sách |
| D2 | 26 | Đạt điều kiện minSdk | ABI/features/device category/track |
| D3 | 33 | Đạt điều kiện minSdk | Runtime permissions và tương thích |
| D1 | 35 | Đạt điều kiện minSdk | Edge-to-edge/target rules và device-specific issues |

### 15.1. Target SDK không quyết định min OS

App target35 vẫn có thể chạy trên API26 khi minSdk26 và code có guards. Việc tăng targetSdk không tự khiến mọi thiết bị API34 trở xuống bị Play loại. Nếu một máy API26 mất khả năng cài sau release, kiểm minSdk/features/ABI và Play settings trước khi đổ lỗi cho target35.

### 15.2. Dùng API guards đúng

Một API Android mới chỉ có trên OS mới cần có fallback/guard hoặc AndroidX compatibility API thích hợp. Compile với SDK35 không có nghĩa API35 tồn tại trên máy API26. Cài thành công trên D2 rồi mở từng feature cần test mới chứng minh compatibility runtime.

### 15.3. Khi tăng minSdk có chủ đích

Nếu nhóm quyết định bỏ hỗ trợ API26 để tăng minSdk lên 28, cần đánh giá số người dùng ảnh hưởng, chính sách cập nhật và thông báo/đường duy trì của bản cũ. Đừng gộp quyết định đó với việc “upload AAB” như một thay đổi kỹ thuật vô tình.

## 16. Native ABI: Android app không có mã C++ vẫn cần kiểm dependencies

Nếu AAB chứa native `.so` files từ SDK, Play có thể chọn libraries theo ABI của thiết bị. Tương thích ABI là yếu tố lớn ảnh hưởng khả năng cài/chạy dù Kotlin/Compose hoạt động tốt về mặt ngôn ngữ.

### 16.1. Ví dụ ABI trong artifact

~~~text
base/lib/
  arm64-v8a/libexample.so
  armeabi-v7a/libexample.so
  x86_64/libexample.so
~~~

Đây là **cây thư mục minh họa**. Nếu StudyNotes không có thư viện native, có thể không có phần này và rủi ro ABI native thấp hơn. Không tự coi mọi app Android đều buộc có thư mục `lib/`.

### 16.2. Các câu hỏi trước upload

- Có ABI nào được app/SDK hỗ trợ, và thiết bị mục tiêu dùng ABI nào?
- Bản release có vô tình loại `arm64-v8a` hoặc x86_64 do Gradle ABI filters không?
- SDK native của một nhà cung cấp chỉ có 32-bit có vi phạm yêu cầu 64-bit áp dụng không?
- Trên thiết bị OS mới/16 KB page size, native binaries có đáp ứng yêu cầu kỹ thuật hiện hành không?
- Native libraries có được đóng gói/align/compress đúng điều kiện hệ thống/Play không?

### 16.3. 64-bit và 16 KB là các vấn đề có điều kiện

Google Play có các yêu cầu hỗ trợ 64-bit cho ứng dụng chứa native code thuộc phạm vi áp dụng; Android mới còn có các thiết bị dùng **16 KB memory page size**, có thể đòi native libraries và packaging tương thích. Điều kiện/chính sách thời hạn phải đối chiếu tài liệu chính thức theo thời điểm và loại app. **Không** suy việc Kotlin chạy trên Android15 có nghĩa mọi `.so` cũ đều tải được.

### 16.4. Bundletool local khác Play device eligibility

Bundletool có thể tạo một tập APK cho ABI phù hợp device spec. Play còn xét những rule device catalog/policy khác. Nếu một device không có ABI mà app cung cấp, cần giải quyết bằng library ABI support/thiết bị phạm vi, không chỉ tạo universal APK rồi kỳ vọng Play tự khắc phục native code không có.

## 17. Screen/density/form factor: tránh lọc sai thiết bị

Các tài nguyên density khác nhau giúp UI sắc nét, còn **device form factor** và các yêu cầu màn hình/hardware có thể ảnh hưởng catalog. Không đồng nhất hai việc.

### 17.1. Một ảnh xxhdpi không loại máy mdpi

Android có cơ chế chọn/tỷ lệ density resources. Nếu app chỉ có một bitmap density không tối ưu, hệ điều hành có thể scale; vấn đề có thể là chất lượng/hình ảnh, không phải tự động Play “unsupported”. Kiểm manifest screen support và device catalog reason thay vì suy từ `drawable-xxhdpi`.

### 17.2. Điện thoại, tablet, Chromebook, TV, Wear và ô tô

Không phải mọi ứng dụng điện thoại đều tự phù hợp với thiết bị không có touch input hoặc một loại launcher khác. Với mỗi form factor cần:

- Xác định sản phẩm có chủ đích hỗ trợ hay không.
- Kiểm manifest required features, screen capabilities và input controls.
- Kiểm UI/UX/rotation/navigation trên thiết bị thật hoặc emulator đại diện.
- Đọc yêu cầu phân phối đặc thù nếu sản phẩm phát hành tới loại thiết bị đó.

Đừng “bật mọi thiết bị” trong Play Console khi app chỉ được thiết kế/test cho điện thoại, nhưng cũng đừng loại tablet không lý do chỉ vì một màn Compose chưa được kiểm.

### 17.3. Orientation không thay layout linh hoạt

Nếu editor cố định portrait và thiết bị cần landscape/multi-window, có thể có giới hạn trải nghiệm/hành vi riêng. Việc Play coi thiết bị compatible phụ thuộc khai báo/phạm vi; một app được cài không có nghĩa UX phù hợp. Kiểm hai lớp **catalog eligibility** và **runtime layout**.

## 18. Required features: một cờ có thể làm mất hàng nghìn thiết bị

Một anti-pattern hay gặp:

~~~xml
<uses-permission
    android:name="android.permission.CAMERA" />

<uses-feature
    android:name="android.hardware.camera"
    android:required="true" />
~~~

Nếu camera chỉ để thêm ảnh cho note, required=true có thể khiến Play **lọc thiết bị không có camera** dù chúng vẫn đọc/sửa ghi chú được.

### 18.1. Sửa có chủ đích

~~~xml
<uses-feature
    android:name="android.hardware.camera"
    android:required="false" />
~~~

Nhưng thay thành false chỉ hợp lệ nếu **app có UI fallback và không crash khi thiếu camera**. Nếu chức năng cốt lõi thực sự bắt buộc camera, required=true có thể là quyết định đúng; khi ấy phạm vi supported devices phải thể hiện đúng yêu cầu sản phẩm.

### 18.2. Trước/sau trong Device Catalog

1. Ghi baseline versionCode106, tỷ lệ/đếm thiết bị supported theo nhóm.
2. Inspect merged manifest của AAB107; xác định camera required đang là true hay false.
3. Tạo bản sửa đúng `uses-feature` và tăng versionCode cho artifact mới theo quy trình.
4. Upload bản sửa vào track thử nghiệm và xem phân phối/catalog update.
5. Chạy trên D2 **không có camera**, thực hiện mở note và chọn ảnh qua picker, không crash.
6. Xác minh các thiết bị camera vẫn hoạt động trong tính năng chụp ảnh nếu app có hỗ trợ.

Số thiết bị supported tăng **không tự chứng minh** mọi thiết bị mới có trải nghiệm tốt. Cần test một mẫu máy ở nhóm vừa được hỗ trợ.

### 18.3. Permission có thể ám chỉ required feature

Một số Android permissions khiến Google Play suy ra yêu cầu phần cứng khi manifest không khai `uses-feature` tường minh. Do đó cần xem cả permission + manifest merged + filter result. Không tự diễn giải từ riêng `uses-permission CAMERA` rồi bỏ qua rule cụ thể của Play.

## 19. Khả năng phân phối không chỉ là tương thích kỹ thuật

Một máy có thể được Device Catalog đánh dấu compatible nhưng vẫn không nhận release:

| Lớp điều kiện | Ví dụ | Nơi cần kiểm |
|---|---|---|
| **Artifact** | AAB107 đã xử lý/chấp nhận chưa? | Bundle/release status |
| **Track** | Tester có thuộc internal/closed testing? | Testers/opt-in/track |
| **Publishing state** | Release còn draft/review/managed publishing? | Publishing overview/status |
| **Vùng phân phối** | Có giới hạn quốc gia/đối tượng? | App/track availability settings phù hợp |
| **Version eligibility** | Thiết bị đang cài code cao hơn? | Installed version/track priorities |
| **Thiết bị** | SDK/ABI/features/exclusions | Device Catalog |
| **Tài khoản/thiết bị** | Play Store/certification/profile restriction | Store/test account/device |
| **Policy** | App access/data safety/target API chưa được xử lý | Play Console notifications/policy |

### 19.1. User không thấy app trong Search chưa chắc app incompatible

Bản internal testing có thể chỉ truy cập qua invitation/opt-in/tester link, không xuất hiện như production listing với mọi tài khoản. Trước khi sửa manifest, xác minh tester đã nhận lời mời, tham gia đúng track, dùng đúng account trên thiết bị và bản phát hành đã có hiệu lực.

### 19.2. Track và versionCode có thể ảnh hưởng bản được cài

Người dùng có thể đang tham gia nhiều tracks hoặc đã cài một versionCode cao hơn bản bạn đang thử. Không suy rằng Play sẽ tự “downgrade” xuống code107 khi máy đã cài code108. Ghi versionCode thực đang cài, account và eligibility của release để giải thích.

### 19.3. Quốc gia/khu vực không là thông số phần cứng

Một nước không được chọn phân phối có thể khiến người dùng không thấy app dù thiết bị hỗ trợ hoàn toàn. Ngược lại, chọn phân phối rộng không tự làm APK tương thích với ABI thiếu. Giữ bảng riêng cho **country/track access** và **device compatibility**.

### 19.4. Loại trừ thiết bị và chính sách managed

Có thể có device exclusions/targeting rules do chủ ứng dụng quản lý và các quy định theo form factor. Kiểm ai đã cấu hình, khi nào, phạm vi và lý do. Không chỉnh exclusions trên production app khi mục tiêu chỉ là chẩn đoán một bản internal test chưa được Play review.

## 20. Cài từ Play testing track để kiểm đúng đường phân phối

Kiểm bằng `bundletool` hữu ích nhưng chưa phản ánh toàn bộ Play App Signing, backend chọn splits, track eligibility và update flow. Trước khi đưa bản 107 ra rộng hơn, cần ít nhất một lượt cài **qua Google Play** trong track thử nghiệm phù hợp.

### 20.1. Quy trình kiểm trên D1

~~~text
D1: Android API35, arm64, account tester T1.

1. Xác minh internal testing release 107 đã có hiệu lực.
2. T1 được thêm đúng tester group và opt in theo quy trình.
3. Trên D1, mở đường dẫn test bằng tài khoản Play T1.
4. Kiểm trang ứng dụng hiển thị Install/Update khi hợp lệ.
5. Cài bản 107 qua Play.
6. Mở ứng dụng, xác minh package/versionCode=107.
7. Kiểm khởi động, Compose editor, Room và WorkManager.
8. Ghi OS, ABI, certificate/method of install khi cần.
~~~

Đây là **kịch bản expected**; chưa có thao tác Play thật nào được thực hiện trong bài. Thời gian hệ thống cập nhật trạng thái tester/release có thể khác nhau, không dùng một deadline cứng để coi upload thất bại.

### 20.2. Kiểm trên D2 không có camera

Nếu manifest tuyên bố camera **không bắt buộc**, D2 (API26, arm64, không camera) phải được kiểm **phân phối và chức năng**:

- Xác định model/variant trong Device Catalog không bị lọc do camera/GPS khác.
- Đảm bảo tài khoản tester của D2 tham gia đúng track.
- Cài được bản phân phối phù hợp minSdk26 và ABI.
- Mở/sửa ghi chú offline không có camera.
- Nút đính kèm chọn ảnh có fallback thích hợp (nếu picker/backend khả dụng trên OS tương ứng).
- Không crash khi code kiểm camera capability trả false.

Tức là một quyết định `required=false` trong manifest phải được kiểm tới **đường runtime**, không dừng ở số liệu Catalog.

### 20.3. Xác nhận bản cài thực

Trong debug/test harness có thể đọc:

~~~kotlin
val packageInfo = context.packageManager.getPackageInfo(
    context.packageName,
    0
)
val code = PackageInfoCompat.getLongVersionCode(
    packageInfo
)
val target = context.applicationInfo.targetSdkVersion

check(code == 107L) {
    "Không phải bản StudyNotes 107"
}
~~~

Ví dụ dùng AndroidX Core `PackageInfoCompat` và PackageManager; trên bản Android thực có thể cần cách gọi overload flags tùy SDK. Không hiển thị những metadata kỹ thuật này cho người học trừ khi có màn thông tin/debug hợp lệ. Chỉ dùng assertion `107L` trong test dành cho artifact107; nâng release sau phải cập nhật fixture.

### 20.4. Đường Play và đường local có thể khác chứng chỉ

Một APK test local ký bằng debug key không thể tự update bản Play-signed có chữ ký không tương thích. Không coi `INSTALL_FAILED_UPDATE_INCOMPATIBLE` trong trường hợp này là lỗi app versionCode hoặc Room. Để kiểm update qua Play, hãy cài base 106 từ đường phù hợp với app signing certificate rồi nhận 107 qua track tương ứng.

## 21. Kiểm thử in-place update: tránh mất dữ liệu người học

Bài này không chỉ nói “cài được”, mà còn kiểm rằng một **AAB release mới** không làm mất ghi chú đã lưu offline của người dùng đang chạy bản trước.

### 21.1. Fixture bản 106

~~~text
Application: com.example.studynotes
Installed versionCode: 106
Account A active, notebook S12, note N42.
Body local: "Kotlin Flow\n- Ôn lại StateFlow"
localRevision: 6
lastAckedLocalRevision: 5
outbox command C6: QUEUED, stable commandId
Network: offline; server chưa ACK C6.

Account B:
  B/N42 body: "Không phải nội dung của A".
~~~

### 21.2. Timeline cập nhật bản 107

~~~text
T0: Người học đã lưu nháp A/N42 trên bản 106.
T1: Tắt network hoặc fake backend không trả ACK.
T2: Qua Play testing track, cập nhật 106 → 107.
T3: App khởi động lại, vào sổ tay S12, mở N42.
T4: Recreate Activity hoặc cold launch thêm một lần.

Expected:
  versionCode=107, package giữ nguyên.
  Room vẫn có body local revision6, ACK floor5.
  C6 còn QUEUED/RETRY_PENDING theo policy, không đổi ID tùy tiện.
  UI hiển thị đúng body và "Chưa đồng bộ".
  WorkManager không nhầm hoàn thành work với ACK.
  Account B không thấy bản nháp A.
~~~

**Điều kiện quan trọng:** Không dùng `pm clear`, uninstall rồi cài lại hay Room in-memory DB cho ca cập nhật giữ dữ liệu. Chúng thay đổi/xóa chính đối tượng cần kiểm.

### 21.3. Room migration là một release gate riêng

Tăng versionCode của APK không đồng nghĩa tăng Room schemaVersion. Nếu đồng thời schema thay đổi, cần cung cấp migration hợp lệ và test từ file database của phiên bản cũ; không bật destructive migration để làm app mở nhanh bằng cách xóa notes/outbox chưa ACK.

### 21.4. Worker cũ được khôi phục sau update

WorkManager có thể có persisted work đã enqueue ở phiên 106. Khi bản 107 khởi động, phải kiểm worker class/type/serialization tương thích với dữ liệu cũ hoặc có chính sách migration/cancel/reschedule an toàn. Một lỗi class name thay đổi có thể làm work cũ fail; quan trọng là **Room outbox vẫn còn và được reconcile**, không bị xóa khi WorkManager hỏng.

### 21.5. ACK cũ không clear bản nháp mới

~~~text
T0: C6 đang upload payload revision6.
T1: Người học sửa tiếp revision7, C7 QUEUED.
T2: Server ACK C6.
Expected:
  C6 ACKNOWLEDGED.
  Note vẫn body revision7.
  lastAckedLocalRevision tối đa tiến tới 6 theo policy.
  C7 còn pending; UI tiếp tục "Chưa đồng bộ".
~~~

Test này bảo vệ trạng thái sync **qua nâng cấp app**, khi code Worker/repository có thể đã refactor cùng lúc.

## 22. Xác thực dữ liệu đa tài khoản trong bản phân phối

Một AAB có thể được Play cài thành công nhưng do Navigation hoặc DataStore/session migration, app mở nhầm ghi chú A của người dùng B. Vì vậy, bản phát hành phải kiểm account isolation.

### 22.1. Bộ ba test quan trọng

| Tình huống | Expected |
|---|---|
| A đang dùng, N42 pending | A thấy nội dung A + badge Chưa đồng bộ |
| A logout, B login, B/N42 tồn tại | B thấy nội dung B, không thấy note/outbox A |
| Notification/deep link cũ trỏ A/N42 khi B active | App gate quyền phù hợp, không lộ A cho B |

### 22.2. Outbox owner không được đổi theo session hiện tại

C6 thuộc A/N42. Nếu Worker thức khi B active, không được lấy token B để gửi payload của A. Chuyển sang WAITING_AUTH/chờ A credentials khi policy yêu cầu. Đừng “đồng bộ cho account đang đăng nhập” bằng cách bỏ trường owner của command.

### 22.3. Play distribution và account domain không trộn

Tài khoản Google Play T1 dùng để nhận bản internal testing **không nhất thiết** là tài khoản StudyNotes A dùng để lưu ghi chú. Test cần phân biệt: Play identity quyết định track eligibility, app identity quyết định quyền đọc/ghi dữ liệu. Không lấy thành công cài từ Play của T1 làm bằng chứng đã đăng nhập đúng StudyNotes A.

## 23. Pre-launch report và kiểm tra tự động sau upload

Play Console có khả năng hỗ trợ các báo cáo kiểm thử tự động/pre-launch ở những quy trình/track phù hợp, với phạm vi, điều kiện và thiết bị do dịch vụ xác định. Không được mặc định mọi internal test upload đều lập tức sinh một báo cáo toàn diện.

### 23.1. Các nhóm phát hiện có thể hữu ích

- Crash khi khởi chạy/điều hướng.
- ANR hoặc tác vụ Main thread bị chặn.
- Vấn đề giao diện, khả năng tiếp cận và bố cục.
- Cảnh báo bảo mật/quyền theo công cụ và phạm vi.
- Sự cố tương thích API/device trong tập test có hỗ trợ.
- Bằng chứng thiết bị nào được chạy, ngôn ngữ, phiên Android và path coverage.

### 23.2. Pre-launch report không chứng minh mọi hành trình

Robot kiểm thử có thể không có tài khoản StudyNotes A với note offline C6 pending. Nó có thể không xử lý đăng nhập, không đi qua nhiều màn hoặc không thử attachment upload. Vì thế “pre-launch report không phát hiện lỗi” **không thay** test Room/outbox, deep link/authorization hoặc offline update.

### 23.3. Crash trên API hoặc ABI cụ thể

Nếu chỉ D2/API26 crash, xem stack trace và device config: API guard thiếu, feature optional chưa có fallback, ABI/native libraries hoặc split resource. Đừng chỉ tăng minSdk lên 35 để làm báo cáo đẹp nếu sản phẩm vẫn cam kết hỗ trợ API26.

### 23.4. Báo cáo không có nghĩa đã publish

Pre-launch check được tạo hoặc pass không chứng minh bản release đã được duyệt/rollout. Theo dõi trạng thái trong Play Console riêng.

## 24. Thiết lập App content và chính sách trước khi release

Phần **App content** và các khai báo Play liên quan quyết định tính đủ điều kiện phát hành, không phải bản thân compatibility của một mẫu máy. Tên form và yêu cầu cập nhật theo thời gian.

| Nhóm | Câu hỏi với StudyNotes |
|---|---|
| **Privacy policy** | Có mô tả xử lý ghi chú, đồng bộ, dữ liệu tài khoản và chia sẻ hay không? |
| **Data safety** | Những loại dữ liệu nào được thu thập, chia sẻ, bảo vệ, xóa theo thực tế? |
| **App access** | Reviewer cần credentials/test account hoặc hướng dẫn để vào màn đăng nhập? |
| **Content rating** | Đã khai báo theo nội dung/chức năng thực? |
| **Ads / monetization** | Ứng dụng có quảng cáo hoặc thanh toán cần khai báo? |
| **Target audience** | App dành cho ai, có tác động policy trẻ em nếu áp dụng? |
| **Permissions/declarations** | Những quyền nhạy cảm/restricted permissions có cần khai báo/phê duyệt? |
| **Store listing** | Tên, mô tả, screenshots, ngôn ngữ/địa phương hóa đúng với tính năng? |
| **Target API policy** | Mức target/dates mới nhất phù hợp thời điểm upload? |

### 24.1. Không để data safety mâu thuẫn tính năng thật

Nếu StudyNotes gửi nội dung ghi chú tới server để sync, khai báo bảo mật/data safety phải phản ánh luồng dữ liệu thực và trách nhiệm của sản phẩm. Không coi việc dữ liệu được mã hóa qua HTTPS là lý do tự động báo “không thu thập dữ liệu” theo mọi định nghĩa policy.

### 24.2. Test account cho reviewer

Nếu app yêu cầu đăng nhập, Play có thể cần hướng dẫn truy cập chức năng chính theo quy trình review. Dùng tài khoản/fixture chỉ dành cho review, không đưa user thật, token production hoặc email/password cá nhân trong release notes công khai.

### 24.3. Mọi policy requirement đều có thể thay đổi

Không tạo checklist “mãi mãi” với deadline/hạn mức cụ thể không được xác minh. Vào tài liệu Google Play Policy Center và các task trong Console của ứng dụng ở đúng thời điểm, lưu quyết định và chứng cứ compliance.

## 25. Dynamic feature delivery và asset packs: khi base APK chưa đủ

Một ứng dụng có thể đóng gói nhiều modules trong AAB. **Base module** cần để app khởi chạy; dynamic features có thể được phân phối lúc cài, theo điều kiện hoặc theo yêu cầu, tùy cấu hình và hỗ trợ.

### 25.1. Ví dụ tình huống StudyNotes có feature OCR tùy chọn

Giả sử nhóm đặt OCR đính kèm ảnh vào dynamic feature `:ocr`. Trên một số thiết bị, feature này có thể chưa được cài khi app offline; người dùng mở màn scan thì app phải:

1. Kiểm feature đã có trên thiết bị hay chưa.
2. Nếu cần download, hiển thị trạng thái và yêu cầu mạng phù hợp.
3. Hỗ trợ user cancel/retry và trường hợp không còn đủ storage.
4. Tránh gọi class/resource trong module chưa được cài.
5. Khi không có feature, **vẫn cho mở, sửa, lưu ghi chú thuần văn bản**.

Nếu sản phẩm không hề có dynamic feature, phần này là **N/A** trong ma trận; không cần tạo module OCR chỉ để sử dụng App Bundle.

### 25.2. Device targeting và install-time conditions

Một feature có thể được phân phối theo điều kiện thiết bị, form factor hoặc requirement riêng. Nếu D1 nhận feature nhưng D2 không, phải kiểm **delivery config/manifest của module**, không vội kết luận Play không hỗ trợ base app trên D2.

### 25.3. Tài nguyên lớn và asset delivery

Play Asset Delivery hoặc cơ chế tài nguyên tương tự có cách giao/cập nhật khác base APK. Nếu app dùng video/ML model/large assets, kiểm on-demand delivery, điều kiện mạng và kích thước trên thiết bị thật. Không suy AAB upload size bằng dung lượng tải lúc người dùng mở feature.

### 25.4. Đồng bộ nội dung không nên phụ thuộc feature optional

C6 outbox chỉ chứa ghi chú text và metadata cần thiết. Nếu OCR feature chưa tải về, WorkManager đồng bộ text không được crash do hard reference tới class OCR. Ranh giới module cần đúng dependency graph và test khi feature vắng mặt.

## 26. Kiểm khả năng cập nhật trên API thấp và API cao

Một AAB có thể khai báo minSdk26 và target35; hệ điều hành API26 không tự “hiểu mọi API35” do target mới, nhưng app phải bảo vệ các lời gọi API mới bằng fallback đúng.

### 26.1. Kiểm D2/API26

~~~text
Given:
  AAB107 minSdk26, targetSdk35.
  D2 chạy API26, arm64, không camera.
When:
  Cài từ Play testing track với tester đủ điều kiện.
  Mở danh sách và editor A/N42.
Then:
  Không crash do gọi API35 không guard.
  Notes Room/Flow hiển thị đúng.
  Camera optional có fallback.
  Outbox/WorkManager hoạt động theo OS API26.
~~~

### 26.2. Kiểm D1/API35

~~~text
Given:
  AAB107 minSdk26, targetSdk35.
  D1 chạy API35, gesture navigation.
When:
  Mở editor, bật IME, lưu bản nháp offline.
Then:
  UI xử lý WindowInsets/edge-to-edge phù hợp.
  Nút Lưu không bị system bars/keyboard che.
  Room commit đúng; pending badge không bị reset.
~~~

### 26.3. Không lấy pass ở D1 chứng minh pass ở D2

Tùy API level, runtime permissions, background execution, notification channels và UI compatibility khác nhau. Test trên một máy API35 có thể bỏ sót một `NoClassDefFoundError` ở API26; chiều ngược lại, test API26 không lộ edge-to-edge behavior trên API35.

### 26.4. Đủ điều kiện cài không đồng nghĩa chạy tốt

Device Catalog chủ yếu giúp xác định khả năng phân phối theo điều kiện biết trước. Nó không thay test app lifecycle, Room migrations, WebView, accessibility, frame/jank hoặc behavior của OEM. Chỉ coi thiết bị “supported in catalog” là **cửa đầu tiên**.

## 27. Điều tra một thiết bị bị lọc sai: phương pháp có đối chứng

Giả sử D2 là Android API26, arm64, **không có camera**. Bản 106 được cài và mở ghi chú, nhưng sau upload AAB107 tester T2 không thấy nút Install.

### 27.1. Ghi sự kiện mà không đoán nguyên nhân

~~~text
Observed:
  D2 không thấy release107 trong Play tester flow.

Unknown:
  - D2 có được Catalog đánh dấu compatible?
  - Tester T2 có opt in đúng track?
  - Release107 đã publish tới tester chưa?
  - Manifest AAB107 có camera required=true?
  - AAB107 có ABI/minSdk phù hợp?
~~~

### 27.2. So artifact 106 và 107

Đối chiếu package, versionCode, minSdk, target, `uses-feature`, native libraries và device exclusions trong Play. Nếu chỉ 107 bổ sung required camera dù StudyNotes vẫn hoạt động không camera, đó là giả thuyết mạnh. Nhưng phải còn **test fix**.

### 27.3. Phép thử sửa camera required

1. Xác định camera chỉ là tính năng tùy chọn.
2. Đổi manifest `uses-feature android.hardware.camera` thành required=false theo phạm vi.
3. Đảm bảo mọi lời gọi camera có capability/permission check và fallback.
4. Tạo một artifact phiên bản mới có versionCode theo quy trình, upload track test.
5. Kiểm Play Device Catalog D2 và tester eligibility.
6. Cài trên D2, thử mở/edit note và luồng ảnh phù hợp.

Nếu D2 vẫn không thấy bản, tìm **tầng track/release/country/device certification**, không tiếp tục chỉnh manifest ngẫu nhiên.

### 27.4. Kết luận chỉ khi bằng chứng đủ

Ví dụ kết luận đúng dạng:

~~~text
Finding:
  Manifest AAB107 added required camera feature.
  D2 lacks camera and was reported incompatible
  in Device Catalog for that build.
Experiment:
  Make camera optional, rebuild new version,
  Play accepts and D2 becomes supported.
Runtime:
  D2 launches editor and Photo Picker fallback works.
Confidence:
  Strong for camera filtering in this case.
Remaining:
  Test broader devices; monitor rollout.
~~~

Toàn bộ đây là **mẫu báo cáo giả định**, không phải kết quả đã thực hiện. Nếu không có dữ liệu Catalog/hành vi trước–sau, chỉ được viết hypothesis, không điền Finding như kết luận đã xác minh.

## 28. Các rủi ro bảo mật quanh tải AAB và phân phối

### 28.1. Không tải lên nhầm applicationId/flavor

Một flavor dùng dev endpoint, debug permissions hoặc test OAuth certificates có thể hoạt động ở máy dev nhưng không phù hợp người dùng. Đọc manifest, BuildConfig/backend config và artifact provenance trước upload.

### 28.2. Không đặt secrets vào AAB

Các secret nhúng vào app có thể bị phân tích bởi người cài APK. Đừng cho private keys, admin token, server secrets, database credentials hoặc Play service account credentials vào assets/resources/BuildConfig với niềm tin rằng AAB không thể giải nén.

### 28.3. Không chia sẻ keystore trong ticket

Các thông báo Play signing error nên gửi **certificate fingerprint hoặc error code phù hợp**, không gửi private key/keystore password. Khi cần reset upload key, dùng quy trình chính thức và quyền được kiểm soát.

### 28.4. Device catalog không phải hệ thống cấp quyền truy cập dữ liệu

Một máy được Play hỗ trợ có thể cài app; quyền đọc ghi chú A/N42 vẫn do session/backend và local owner isolation quyết định. Không dùng model name, Play tester status hoặc package installer source làm bằng chứng user được phép xem dữ liệu A.

### 28.5. Link testing track không thay security

Một người có link internal app sharing hoặc opt-in testing phù hợp vẫn có thể là người không thuộc hệ thống StudyNotes; app phải xác thực và bảo vệ dữ liệu theo thiết kế. Test releases không được nhúng dữ liệu sản xuất thật chỉ vì người nhận dự kiến là “nhóm nội bộ”.

## 29. Quản lý vòng đời release và tránh phát hành nhầm track

Sau khi tải lên AAB, đội phải phân biệt **artifact**, **release draft**, **review/publishing state** và **rollout thực**.

~~~mermaid
flowchart TD
    AAB["Upload AAB 107"] --> Checks["Play processing/checks"]
    Checks -->|Lỗi| Fix["Sửa issue, tạo artifact đúng"]
    Checks -->|Đạt điều kiện| Draft["Release draft / ready to submit"]
    Draft --> Review["Các bước review/publishing"]
    Review --> Available["Release có hiệu lực với đối tượng"]
    Available --> Install["Tester cài từ Play"]
    Install --> Runtime["Kiểm Room/Compose/WorkManager trên máy"]
    Runtime --> Decision{"Có nên mở rộng rollout?"}
    Decision -->|Chưa| Fix
    Decision -->|Đạt| Next["Track tiếp theo / staged rollout theo quy trình"]
~~~

Sơ đồ mô tả **các cổng kiểm**, không cam kết mọi ứng dụng đều đi qua đúng tên trạng thái hay thứ tự review giống nhau. Một track thử nghiệm có thể có cơ chế và quy định khác production.

### 29.1. Dữ liệu phát hành cần lưu

~~~text
Release candidate: StudyNotes 1.7.0 (versionCode 107).
Package: com.example.studynotes.
Source commit/build ID: ghi từ CI.
AAB checksum (SHA-256): tính trên đúng file upload.
Upload key certificate: so với Play App Signing setup.
Track: internal testing.
Play release status: đọc ở thời điểm kiểm.
Device Catalog: snapshots/unsupported reasons.
Test devices: D1 API35 arm64, D2 API26 arm64 no camera.
QA result: PASS/FAIL/N/A có evidence.
Owner decision: ai phê duyệt mở rộng rollout.
~~~

### 29.2. Không lấy release notes thay báo cáo QA

Release notes mô tả thay đổi cho người dùng/tester, không phải nơi lưu private keystore, bản dump SQL hoặc tên nội bộ nhạy cảm. Báo cáo QA nên nằm trong hệ thống công việc được bảo vệ với test steps, artifact hashes và evidence phù hợp.

### 29.3. Staged rollout không bảo đảm mọi người dùng nhận đồng thời

Khi sử dụng staged rollout ở track hỗ trợ, một phần người dùng/thiết bị đủ điều kiện có thể chưa nhận bản ngay. Không suy “máy T2 không thấy 107 nên không supported” khi rollout chưa phủ tới đối tượng đó. Ghi rollout percentage/state và thời điểm quan sát.

### 29.4. Dừng/giảm rollout không xóa bản đã cài

Nếu bản 107 gây lỗi nghiêm trọng, việc dừng rollout có thể hạn chế người dùng mới nhận bản nhưng không tự đưa người đã cài 107 về 106. Cần kế hoạch **forward fix** và migration an toàn. Không phát hành bản có versionCode thấp hơn rồi kỳ vọng Android tự downgrade.

### 29.5. Quản lý thay đổi sau review

Nếu phải sửa manifest hoặc Room code sau khi AAB đã upload, tạo artifact mới có provenance/version phù hợp rồi chạy lại các cổng cần thiết. Không gắn nhãn “QA PASS cho 107” lên bundle mới chưa được kiểm chỉ vì cả hai có cùng tên release note.

## 30. Chọn đúng loại kiểm thử cho từng câu hỏi

Các kiểm thử liên quan AAB và phân phối không cùng chạy ở một nơi.

| Câu hỏi | Test phù hợp | Không thể thay bằng |
|---|---|---|
| AAB có hợp lệ về format? | `bundletool validate` / build checks | Một screenshot Play listing |
| Upload signature đúng? | Play Console upload checks/keystore records | Debug APK cài được |
| `versionCode` mới hợp lệ? | AAB metadata + Play release history | Chỉ nhìn `versionName` |
| Min SDK/ABI/features ảnh hưởng thiết bị nào? | Bundle manifest + Device Catalog | UI test trên một máy |
| APK splits phù hợp D1? | Bundletool device spec + Play test install | Chỉ mở AAB bằng zip |
| Tester T1 thấy app không? | Opt-in/track/release state + Play Store trên T1 | Device Catalog supported |
| Editor chạy đúng trên API26 không? | Device/instrumented UI tests | AAB upload thành công |
| In-place update không mất Room? | Install update từ bản cũ + file DB/DAO asserts | Fresh install 107 |
| Worker còn xử lý offline? | WorkManager/integration tests | App đã khởi động |
| A/B không lộ nội dung? | Auth/session/DAO/deep link tests | Play App Signing PASS |
| App đáp ứng chính sách? | Play Console tasks/policy documents hiện hành | Bundletool validate |
| Rollout ổn định? | Phân tích crash/ANR/feedback sau phát hành | Một pre-launch report |

### 30.1. Công cụ và quyền khác nhau

- Local artifact tools: Android Studio, Gradle, bundletool, một phần kiểm chữ ký.
- Android device tools: ADB, instrumentation, UIAutomator, Compose UI tests.
- Google Play tools: release management, App Bundle Explorer, Device Catalog, testing eligibility.
- Backend/security tests: authorization, ACK, idempotency, account scoping.

Người thực hiện phải được cấp quyền phù hợp, không lách qua track hoặc phê duyệt. Worker tạo lesson này **không thực hiện upload hay release thực tế**.

### 30.2. Test tự động và kiểm thủ công bổ sung nhau

Có thể tự động build/validate AAB, kiểm Room/Compose và một số thiết bị; tình trạng tester opt-in, chính sách App content hoặc màn hình Console thay đổi có thể cần bước kiểm thủ công có bằng chứng. Một script tự động không thay việc quyết định phát hành.

### 30.3. Định nghĩa PASS theo mục tiêu

“Pass” với một device catalog check nghĩa là model được supported theo catalog, **không** có nghĩa app không crash. “Pass” với internal testing nghĩa là tester nhận/cài được release, **không** có nghĩa người dùng production đã nhận. Tên kết quả nên kèm lớp kiểm để tránh hiểu nhầm.

## 31. Ma trận 80 tình huống kiểm tra AAB và phân phối

Các dòng dưới đây là các kiểm tra có thể dùng cho StudyNotes. **Mỗi hàng là một case hoặc nhóm precondition riêng**, không cộng dồn kết quả từ các nhánh offline/online, Allow/Deny hoặc fresh/update. Với tính năng không tồn tại (ví dụ dynamic feature), ghi **N/A có lý do**.

| # | Tình huống | Kết quả mong đợi |
|---:|---|---|
| 1 | Build `:app:bundleRelease` | Có artifact đúng variant và nguồn build |
| 2 | Tệp AAB được tạo nhưng timestamp cũ | Không upload nhầm artifact |
| 3 | `bundletool validate` | Không có lỗi định dạng bundle |
| 4 | Đọc manifest base từ AAB | Package/min/target SDK đúng |
| 5 | VersionCode của bundle | Đúng 107, chưa bị dùng trong phạm vi cấm |
| 6 | VersionName | Đúng 1.7.0, không dùng thay versionCode |
| 7 | Debug vs release bundle | Không upload nhầm debug/staging |
| 8 | Upload key hợp lệ | Play chấp nhận chữ ký upload |
| 9 | Upload key không khớp | Có lỗi rõ, không tự đổi app signing key |
| 10 | App signing certificate | Tích hợp OAuth/links dùng đúng fingerprint |
| 11 | Keystore password trong logs | Test bảo mật phát hiện và chặn |
| 12 | CI artifact có checksum | Nhận diện đúng file upload |
| 13 | Upload đúng package trong Console | Không phát hành nhầm ứng dụng khác |
| 14 | Upload sai applicationId/flavor | Console check hoặc release gate fail |
| 15 | Bundle thiếu điều kiện policy | Tách policy blocker khỏi bundle format |
| 16 | Tạo internal testing release draft | Chưa gọi là đã publish |
| 17 | Release vẫn chờ review | Tester chưa thấy app không suy incompatible |
| 18 | Managed publishing chưa mở | Không báo đã phát rộng |
| 19 | Tester T1 chưa opt in | Không xem là lỗi device hardware |
| 20 | Tester T1 đã opt in đúng track | Có đường cài khi release có hiệu lực |
| 21 | User đồng thời tham gia tracks | Kiểm version eligibility thực nhận |
| 22 | Máy đã cài versionCode cao hơn | Không kỳ vọng downgrade tự động |
| 23 | Track không phân phối tới khu vực | Chẩn đoán availability, không sửa minSdk |
| 24 | Country availability phù hợp | Không nhầm với device compatibility |
| 25 | D1 API35 arm64 | Đạt minSdk26 và ABI nếu có |
| 26 | D2 API26 arm64 no camera | Camera optional không làm mất hỗ trợ |
| 27 | D0 API25 | Bị loại đúng do minSdk26 |
| 28 | D2 không xuất hiện trong Search | Kiểm track/tester/catalog/status từng lớp |
| 29 | Device Catalog báo unsupported | Đọc reason, không chỉ nhìn tổng số |
| 30 | Device Catalog báo excluded | Kiểm exclusion rules/owner |
| 31 | Supported devices giảm sau AAB107 | So merged manifest/ABI/minSdk |
| 32 | Camera required=true không cần thiết | D2 có thể bị lọc; phát hiện sai |
| 33 | Camera required=false + fallback | D2 được kiểm chạy được |
| 34 | CAMERA permission tự hàm ý feature | Kiểm các required features liên quan |
| 35 | GPS/NFC không là chức năng cốt lõi | Không bắt buộc trong manifest |
| 36 | minSdk tăng nhầm thành 28 | Phát hiện mất API26 devices |
| 37 | TargetSdk tăng lên 35 | Không tự suy loại các máy API26+ |
| 38 | API mới gọi trên D2 thiếu guard | Test runtime phát hiện crash |
| 39 | ABI filter bỏ arm64 | Phát hiện device support/Play warnings |
| 40 | 32-bit-only native dependency | Kiểm chính sách 64-bit khi áp dụng |
| 41 | Native .so trên thiết bị 16 KB page | Kiểm alignment/runtime riêng |
| 42 | Không có native libs | Không tự phát minh lỗi ABI native |
| 43 | Density khác với ảnh nguồn | Kiểm resource fallback |
| 44 | Language vi/en splits | UI có chuỗi phù hợp và fallback |
| 45 | Tablet supported | Layout/keyboard được test |
| 46 | Chromebook/no touchscreen | Kiểm input/form-factor/feature requirements |
| 47 | App không hỗ trợ Wear/TV/Auto | Không tuyên bố tương thích vô căn cứ |
| 48 | Base module có nội dung tối thiểu | App launch offline được |
| 49 | Dynamic feature chưa tải | Không crash khi feature optional vắng |
| 50 | Dynamic module có install condition | D2 nhận/chưa nhận đúng config |
| 51 | Asset pack on demand ở offline | Có UX retry/fallback |
| 52 | Download size trong Explorer | Đúng metric theo device |
| 53 | So AAB bytes với APK download bytes | Không kết luận sai về kích thước |
| 54 | Bundletool device spec D1 | Sinh tập split phù hợp D1 |
| 55 | Cài `.apks` lên thiết bị khác spec | Không coi mismatch là lỗi Play |
| 56 | Debug-signed local APK update Play app | Xử lý chữ ký không tương thích |
| 57 | Cài 107 qua Play thật | VersionCode thiết bị là 107 |
| 58 | Fresh install 107 | Startup và permissions đúng |
| 59 | In-place update 106→107 | Giữ dữ liệu Room của A/N42 |
| 60 | Test update nhưng `pm clear` | Test bị coi không hợp lệ |
| 61 | Outbox C6 chưa ACK sau update | Badge vẫn Chưa đồng bộ |
| 62 | WorkManager persisted work từ 106 | Không mất command/reconciliation |
| 63 | Worker trả Success nhưng còn C6 | UI không tự báo SYNCED |
| 64 | ACK C6 khi rev7 còn pending | Rev7 không bị clear |
| 65 | Logout A, login B | B không thấy nội dung A |
| 66 | Notification cũ mở A/N42 khi B active | Session/authorization gate |
| 67 | Play tester T1 khác app account A | Không nhầm eligibility với app quyền |
| 68 | Play pre-launch không vào được editor | Bổ sung test account/manual test |
| 69 | Pre-launch phát hiện API26 crash | Điều tra runtime guards/ABI |
| 70 | Pre-launch không báo lỗi | Không thay offline/end-to-end regression |
| 71 | Data safety còn thiếu | Ghi policy blocker, không publish |
| 72 | App access reviewer chưa có | Cung cấp đường truy cập test an toàn |
| 73 | Privacy policy không đúng dữ liệu sync | Sửa khai báo trước release |
| 74 | Chính sách target API thay đổi | Kiểm yêu cầu hiện hành |
| 75 | Upload xong nhưng release vẫn draft | Không nói đã phát hành |
| 76 | Staged rollout mới ở tỷ lệ giới hạn | Người chưa nhận không tự suy unsupported |
| 77 | Stop rollout bản lỗi | Lên kế hoạch forward fix cho người đã cài |
| 78 | Upload artifact mới sau sửa manifest | Build hash/version + kiểm lại catalog |
| 79 | Lộ keystore/tester credentials trong report | Chặn và redaction |
| 80 | Đội quyết định mở production | Có evidence cả artifact/eligibility/runtime/policy |

### 31.1. Phân loại ma trận thành các nhóm

- **Artifact & signing (1–15):** Build, chữ ký, version và compliance cơ bản.
- **Track & publishing (16–24):** Ai được nhận bản nào, trạng thái có hiệu lực.
- **Catalog/manifest/ABI (25–47):** Phần cứng, API, tính năng và form factor.
- **Splits & delivery (48–56):** Base, module, size, device spec và local install.
- **Runtime & data (57–70):** Cài từ Play, nâng cấp Room, WorkManager, account isolation.
- **Policy & release controls (71–80):** App content, target API, rollout, incident response.

Đây là danh mục kiểm tra **không phải khẳng định 80 bài test đã chạy**. Một báo cáo phát hành phải ghi kết quả từng ca có liên quan, bằng chứng và N/A có lý do.

### 31.2. Cách ưu tiên

**P0:** không cài/start được, mất dữ liệu/offline outbox, gửi dữ liệu sai tài khoản, signing/package sai, policy blocker nghiêm trọng. **P1:** thiết bị mục tiêu bị lọc nhầm, attachment/dynamic feature hỏng, tester không nhận được release đúng, chức năng chính không hoạt động. **P2:** vấn đề hiển thị/size nhỏ hơn mà không phá hành trình. Quy tắc severity phải được team xác nhận; không dùng phân nhóm để bỏ qua lỗ hổng bảo mật.

### 31.3. Kết quả có thể chứng minh

Một dòng PASS không chỉ là dấu tích: cần tối thiểu artifact build ID, thiết bị/OS hoặc console view liên quan, điều kiện, bước thực hiện, kết quả quan sát và người xác nhận. Nếu console đang xử lý bundle, trạng thái đúng là **PENDING**, không phải PASS/FAIL tùy cảm giác.

## 32. Bài thực hành: một bản AAB, ba thiết bị và hai đường cài

**Đề bài:** Nhóm StudyNotes có một AAB `versionCode=107` chuẩn bị upload lên **Internal testing**. Phiên đang có ở nhóm người dùng thử là `versionCode=106`. Ứng dụng dùng Compose/Room/WorkManager, chọn ảnh qua Photo Picker, camera không bắt buộc.

### 32.1. Dữ liệu học tập

| Thông số | Giá trị cố định |
|---|---|
| Package | `com.example.studynotes` |
| Mã phiên bản 106 | `versionName="1.6.0"` |
| Mã phiên bản 107 | `versionName="1.7.0"` |
| Min/target SDK của 107 | `minSdk=26`, `targetSdk=35` |
| Compile SDK | 35, mốc giả định |
| AAB | `app-release.aab`, upload key đã đăng ký |
| Track | Internal testing |
| D0 | API25, arm64, có camera |
| D1 | API35, arm64, có camera |
| D2 | API26, arm64, không có camera |
| T1 | Google Play tester đã tham gia đúng track |
| T2 | Google Play tester chưa opt in |
| Account StudyNotes A | A/N42, nội dung `Kotlin Flow\n- Ôn lại StateFlow` |
| Pending dữ liệu A | localRev6/ackedRev5, C6 QUEUED, backend offline |
| Account StudyNotes B | B/N42, body “Không phải ghi chú A” |

**Cấu hình cần sửa nếu có lỗi:** Camera chỉ phục vụ thêm ảnh tùy chọn; chức năng đọc/sửa ghi chú không cần camera. Nhánh thiếu camera phải có fallback. **Không** thay đổi minSdk để chỉ chữa triệu chứng D2 không thấy app.

### Ca A — Kiểm AAB trước khi upload

~~~text
Given:
  File app-release.aab của bản 107 tồn tại.
When:
  Nhóm chạy bundletool validate,
  inspect manifest base, đối chiếu signing/version.
Then:
  Artifact đúng package/versionCode/minSdk/targetSdk.
  Upload certificate phù hợp với Play App Signing.
  Không có private key hoặc secret nhúng vào artifact.
~~~

**Câu hỏi:** Nêu tối thiểu bốn kiểm tra kỹ thuật khác nhau. Vì sao `bundletool validate` pass chưa đủ kết luận Play sẽ nhận/publish AAB?

### Ca B — Tester T2 không thấy bản 107

~~~text
Given:
  Console cho biết bản 107 đang ở Internal testing.
  D1 được Device Catalog hỗ trợ.
  T2 chưa opt in track.
When:
  T2 tìm app trên Play Store nhưng không thấy release107.
Then:
  Kiểm tester eligibility và release state,
  không đổi minSdk hoặc ABI.
~~~

**Câu hỏi:** Vì sao compatible device không đồng nghĩa eligible release? Những trạng thái nào của release cần đọc trước khi kết luận?

### Ca C — D2 bị lọc dù app không cần camera

~~~text
Given:
  D2 API26 arm64 không có camera.
  AAB107 có manifest: camera required=true.
  Camera chỉ là tính năng tùy chọn.
When:
  Play phân tích compatibility cho D2.
Then:
  D2 có thể bị lọc theo required hardware feature.
  Cần sửa manifest + fallback rồi build artifact mới.
~~~

**Câu hỏi:** Viết khai báo `uses-feature` phù hợp và nêu hai kiểm tra runtime bắt buộc. Vì sao không chỉ sửa một dòng XML rồi coi task đã xong?

### Ca D — D0 dùng Android API25

~~~text
Given:
  D0 API25, AAB107 minSdk26.
When:
  T1 thử tìm bản phân phối cho D0.
Then:
  D0 không đủ điều kiện minSdk.
~~~

**Câu hỏi:** Đây có phải lỗi nếu nhóm đã công bố chỉ hỗ trợ API26+? Tại sao hạ minSdk xuống 25 mà không test API guards có thể nguy hiểm?

### Ca E — D1 được phân phối app nhưng mất nháp sau update

~~~text
T0: D1 đang có bản 106 cài từ đường ký hợp lệ.
    A/N42 localRev6, ACK5, C6 QUEUED.
T1: Nhóm cập nhật bản 107 qua Play testing track.
T2: App mở nhưng Room đã mất note và C6.
Expected:
  Đây là P0, không đạt release gate.
  Phải điều tra Room migration/data deletion,
  không lấy việc cài AAB thành công làm PASS.
~~~

**Câu hỏi:** Tại sao fresh install 107 pass không cứu được ca update? Bạn sẽ thu bằng chứng ở những tầng nào?

### Ca F — Worker báo SUCCEEDED nhưng chưa có server ACK

~~~text
Given:
  A/N42 localRev6, ACK5, C6 còn QUEUED.
  Worker kết thúc một lượt Result.success().
When:
  User mở lại ghi chú sau cập nhật 107.
Expected:
  UI vẫn "Chưa đồng bộ" cho tới ACK đúng C6.
~~~

**Câu hỏi:** Sự khác biệt giữa WorkManager thành công và nội dung đã được server xác nhận là gì? Nếu user đã sửa revision7, ACK C6 có thể clear pending không?

### Ca G — Hai đường cài và hai chữ ký

~~~text
T0: D1 đã cài bản 106 qua Play, APK có app signing key.
T1: Developer dùng bundletool tạo bộ APK từ AAB107
    nhưng ký local bằng debug key.
T2: Developer thử cài đè bộ APK này lên bản Play.
Expected:
  Có thể thất bại do signing incompatibility.
  Đây không phải bằng chứng Room migration lỗi.
~~~

**Câu hỏi:** Phân biệt upload key, app signing key, debug key và đường test hợp lệ để xác minh in-place update Play 106→107.

### 32.2. Hướng tự đối chiếu

| Ca | Kết quả quan trọng |
|---|---|
| A | Validate format, manifest fields, version, upload signature, artifact ID; Play còn policy/release checks |
| B | T2 chưa opt in nên không đủ track eligibility dù D1 compatible; xem trạng thái draft/review/publish |
| C | `<uses-feature android:name="android.hardware.camera" android:required="false" />` khi thực sự optional, test no-camera fallback và kiểm Catalog trên artifact mới |
| D | D0 bị loại đúng nếu minSdk26 là cam kết hỗ trợ; hạ min phải test OS25 |
| E | Cài thành công không chứng minh giữ dữ liệu; Room migration, file DB, app update path, outbox status cần kiểm |
| F | Worker Success là trạng thái một work; ACK phải đúng revision/command; ACK6 không clear revision7 |
| G | APK cài thực dùng app signing key; local debug key không cùng chữ ký, cần test cùng signing/update path hợp lệ |

### 32.3. Điều kiện đạt bài thực hành

Người học phải trình bày được **hai loại lý do khác nhau** khiến một máy không nhận release: **lý do kỹ thuật (OS/manifest/ABI)** và **lý do phân phối (tester/track/publishing)**. Đồng thời, họ phải thiết kế được test cập nhật **không mất dữ liệu** và biết cách kiểm chữ ký/phiên bản thực, không chỉ nhìn một nút “Upload successful”.

## 33. Các lỗi phổ biến và cách chẩn đoán

### 33.1. “Tôi đã upload AAB, vậy app đã lên Play”

**Sai.** Upload có thể tạo artifact trong draft release; phải kiểm các bước review, publishing và rollout/track status.

### 33.2. “Play báo device supported, mọi user trên máy đó đều cài được”

**Sai.** Tester account, quốc gia, track, version eligibility, policies và trạng thái release còn ảnh hưởng.

### 33.3. “Đổi versionName lên 2.0 là đủ”

**Sai.** VersionCode mới phải đáp ứng yêu cầu cập nhật/release, không suy từ chuỗi hiển thị.

### 33.4. “Ký bằng bất kỳ key nào cũng upload được”

**Sai.** Play kiểm upload key/certificate tương ứng. Debug key và app signing key có vai trò khác upload key.

### 33.5. “AAB có thể cài trực tiếp bằng adb install”

**Sai với quy trình thông thường.** Bundletool tạo tập APK theo cấu hình; Play tạo/phân phối APK. Không đổi tên `.aab` thành `.apk`.

### 33.6. “Thiết bị không camera không chạy được app ghi chú”

**Không nhất thiết.** Camera chỉ là một tính năng có thể tùy chọn; kiểm `uses-feature required` và runtime fallback. Đừng lọc toàn bộ thiết bị chỉ vì một module chụp ảnh không thiết yếu.

### 33.7. “Chỉ có app code Kotlin nên không cần kiểm ABI”

**Chưa chắc.** Dependencies có thể chứa `.so` native; kiểm artifact thực và yêu cầu tương thích khi áp dụng.

### 33.8. “MinSdk26 nghĩa là mọi máy API26+ được Play hỗ trợ”

**Sai.** ABI, phần cứng bắt buộc, form factor, exclusions và policy cũng quan trọng.

### 33.9. “TargetSdk35 làm API26 không được cài”

**Không tự động.** Target và minSdk là hai thông số khác; cài phụ thuộc minSdk, ABI/features và compatibility, còn API mới cần runtime guard.

### 33.10. “Một file APK local cài được chứng minh Play splits đúng”

**Chưa đủ.** Local build có thể dùng universal/debug signing; phải thử device-specific splits và cài qua Play track để kiểm con đường thực.

### 33.11. “Test fresh install là đã kiểm migration”

**Sai.** Cần cài bản cũ có dữ liệu, nâng cùng package/chữ ký mà không xóa app data.

### 33.12. “WorkManager Success nghĩa là note đã sync”

**Sai.** C6 có thể còn pending/WAITING_AUTH/CONFLICT; server ACK và Room outbox summary mới quyết định.

### 33.13. “Người đăng nhập Google Play là account của StudyNotes”

**Không mặc định.** Track eligibility và quyền dữ liệu nội bộ là hai identity systems khác nhau.

### 33.14. “Pre-launch report xanh nghĩa là mọi thiết bị đều ổn”

**Sai.** Coverage hữu hạn và có thể không vào được màn offline/auth. Kết hợp instrumented tests, manual test và Device Catalog.

### 33.15. “Có thể xóa app data cho sạch trước kiểm update”

**Sai.** Làm mất điều kiện giữ Room/outbox, khiến test không còn chứng minh update.

### 33.16. “Đổi minSdk hoặc loại nhiều device để né crash”

**Không phải giải pháp mặc định.** Phải điều tra crash theo device/OS/ABI/feature, cân nhắc phạm vi sản phẩm và mức độ lỗi; exclusions chỉ khi có lý do có thể kiểm.

### 33.17. “Số device supported tăng thì chắc chắn chất lượng tăng”

**Không.** Manifest nới lỏng có thể khiến những máy chưa test nhận app. Cần chạy trên thiết bị đại diện mới được hỗ trợ.

### 33.18. “Dừng rollout sẽ hoàn nguyên bản đã cài”

**Sai.** Dừng phân phối không tự đưa tất cả máy về APK cũ; cần forward fix và theo dõi người đã cập nhật.

## 34. Checklist từ AAB đến quyết định phát hành

### 34.1. Build và artifact

- [ ] Source commit/build variant được ghi rõ.
- [ ] AAB đúng module release, không phải debug/staging.
- [ ] Package/applicationId và versionCode/versionName chính xác.
- [ ] Upload signing key/certificate được cấu hình đúng.
- [ ] Keystore/private credentials được bảo vệ.
- [ ] Có checksum/artifact ID để tránh upload nhầm.
- [ ] `bundletool validate` không phát hiện lỗi format.
- [ ] Đã inspect manifest của AAB thực, không chỉ file nguồn.
- [ ] `minSdk`, `targetSdk` và features có chủ đích.
- [ ] Chính sách target API Play đang áp dụng đã được xác minh.

### 34.2. Play Console và phân phối

- [ ] Chọn đúng application và testing track.
- [ ] Release notes, metadata bắt buộc phù hợp.
- [ ] Upload errors đã xử lý; warnings có đánh giá.
- [ ] App signing state/keys đúng.
- [ ] App content/Data safety/app access tasks hoàn tất theo yêu cầu.
- [ ] Release không còn ở draft nếu mục tiêu là kiểm qua Play.
- [ ] Đã xác định trạng thái review/publishing/managed publishing.
- [ ] Tester được thêm và opt in đúng track theo quy trình.
- [ ] Phân phối theo country/region khi áp dụng được kiểm.
- [ ] Version eligibility và bản đang cài trên máy test được ghi.
- [ ] Device Catalog được đối chiếu cho bản 107 và bản trước.
- [ ] Thiết bị excluded/unsupported có lý do cụ thể.
- [ ] Không loại trừ các thiết bị ngoài chính sách không có bằng chứng.

### 34.3. Thiết bị và APK splits

- [ ] D1 API35 arm64 được kiểm trên đường cài Play.
- [ ] D2 API26 không camera được kiểm nếu app chủ định hỗ trợ.
- [ ] D0 API25 được phân loại không hỗ trợ theo minSdk26, không nhầm lỗi.
- [ ] Required hardware features khớp tính năng thực sự bắt buộc.
- [ ] Optional camera/GPS có fallback thật, không chỉ required=false.
- [ ] ABI/native libraries và 64-bit/page-size được đánh giá khi áp dụng.
- [ ] Density/language resource fallback được kiểm.
- [ ] Có test tablet/form factor khác nếu sản phẩm hỗ trợ.
- [ ] Bundletool device spec và Play install tests không bị đánh đồng.
- [ ] Có kiểm dynamic features/asset packs nếu dự án dùng.
- [ ] Download/install size được so trên cùng định nghĩa/device.
- [ ] App không crash với OS thấp nhất và API guards đúng.

### 34.4. Ứng dụng và dữ liệu

- [ ] Fresh install 107 có startup/permission/Compose UI đúng.
- [ ] In-place update 106→107 không xóa Room.
- [ ] Note A/N42 localRevision6/ACK5 còn, body không đổi.
- [ ] C6 pending giữ commandId/payload/owner.
- [ ] WorkManager xử lý constraints/retry theo policy.
- [ ] WorkInfo Success không làm UI báo ACK giả.
- [ ] ACK revision cũ không xóa nháp revision mới.
- [ ] Account B không đọc được A/N42 qua link/notification.
- [ ] Worker A không dùng token B.
- [ ] Play tester identity và app login identity được tách.
- [ ] Photo Picker/attachment vẫn hoạt động trên thiết bị mục tiêu.
- [ ] Các modules optional có đường offline/fallback đúng.
- [ ] Room migration được kiểm bằng dữ liệu bản cũ, không destructive fallback tùy tiện.

### 34.5. Quyết định phát hành

- [ ] Có báo cáo test PASS/FAIL/N/A với bằng chứng và owner.
- [ ] Không còn P0 về cài đặt, quyền dữ liệu, Room hoặc signing.
- [ ] Pre-launch report được xem với giới hạn coverage rõ.
- [ ] Track thử nghiệm đã có ít nhất những hành trình thiết yếu được kiểm.
- [ ] Chính sách/biểu mẫu Play đang hiệu lực được kiểm lại.
- [ ] Có kế hoạch staged rollout/giám sát và forward fix khi cần.
- [ ] Crash/ANR, thiết bị/OS lỗi và tỷ lệ sync pending được theo dõi theo privacy policy.
- [ ] Không tuyên bố đã publish cho tới khi Console và Play client xác nhận.

## 35. Mẫu báo cáo handoff cho người phê duyệt release

Một báo cáo QA nên ngắn gọn ở phần quyết định nhưng đủ metadata để tái hiện. Ví dụ **chưa phải kết quả đo thực**:

~~~text
Release:
  App: StudyNotes / com.example.studynotes
  Candidate: 1.7.0, versionCode 107
  Artifact SHA-256: <to be filled from actual file>
  Source commit: <to be filled>
  Track: internal testing
  Play publishing status: <to be verified>

Artifact:
  AAB structure: PENDING_VERIFICATION
  Upload signature: PENDING_VERIFICATION
  Min/target: expected 26/35
  Bundle Explorer: PENDING_VERIFICATION

Device distribution:
  D0 API25: expected incompatible due minSdk26
  D1 API35 arm64: expected supported
  D2 API26 arm64 no camera: expected supported
  Device Catalog observed: NOT_YET_RECORDED
  Tester eligibility: NOT_YET_VERIFIED

Runtime:
  Fresh install: NOT_RUN
  In-place update 106→107: NOT_RUN
  Room/offline C6 persistence: NOT_RUN
  Account A/B isolation: NOT_RUN
  WorkManager ACK guard: NOT_RUN

Risks/blockers:
  To be filled with actual evidence.

Decision:
  NO GO until required checks pass.
~~~

### 35.1. Khi nào quyết định Go?

Chỉ khi những cổng **artifact**, **eligibility/target devices**, **runtime/data** và **policy** đã có bằng chứng đạt theo mức rủi ro được nhóm phê duyệt. Không phải mọi dòng N/A đều là lỗi, nhưng phải có lý do tính năng không áp dụng.

### 35.2. Hành động khi phát hiện thiết bị hỗ trợ sai

Nếu Device Catalog cho biết D2 bị loại do camera required trong khi camera optional, đánh dấu blocker, sửa manifest và runtime fallback, tạo candidate mới, test lại bundle/catalog và D2 qua Play. Không “chấp nhận” lý do unsupported vì nó chỉ ảnh hưởng một máy trong phòng QA; quy tắc có thể ảnh hưởng nhiều mẫu máy tương tự.

### 35.3. Hành động khi phát hiện mất dữ liệu

Nếu 107 làm mất A/N42/C6 sau in-place update, **dừng mở rộng phát hành** theo quy trình và ưu tiên xử lý migration/data integrity. Việc bundle nhỏ hơn hoặc pre-launch report không thấy crash không bù được mất dữ liệu người học.

## 36. Tài liệu tham khảo và nơi kiểm thông tin cập nhật

Các trang sau là điểm bắt đầu từ Android Developers và Google Play Help. Tên menu, chính sách và yêu cầu thay đổi theo thời gian; trước khi upload thật cần đọc phiên bản hiện hành của tài liệu và thông báo trong tài khoản Play Console tương ứng.

- [Android Developers — Android App Bundle overview](https://developer.android.com/guide/app-bundle): cấu trúc AAB và phân phối APK tối ưu.
- [Android Developers — Build and release your app](https://developer.android.com/studio/publish): công cụ, signing và quy trình phát hành.
- [Android Developers — Sign your app](https://developer.android.com/studio/publish/app-signing): Play App Signing, upload key, app signing key.
- [Android Developers — bundletool](https://developer.android.com/studio/command-line/bundletool): validate, device spec, build-apks/install-apks và manifest.
- [Android Developers — Android App Bundle FAQ](https://developer.android.com/guide/app-bundle/faq): các câu hỏi thường gặp về định dạng phân phối.
- [Android Developers — App bundle configuration](https://developer.android.com/guide/app-bundle/configure-base): cấu hình modules và delivery.
- [Android Developers — Dynamic feature delivery](https://developer.android.com/guide/playcore/feature-delivery): tính năng tải theo yêu cầu/điều kiện.
- [Android Developers — Play Asset Delivery](https://developer.android.com/guide/playcore/asset-delivery): tài nguyên và cách phân phối.
- [Android Developers — Filters on Google Play](https://developer.android.com/google/play/filters): các điều kiện Play dùng để lọc thiết bị.
- [Android Developers — uses-feature](https://developer.android.com/guide/topics/manifest/uses-feature-element): required/optional hardware feature.
- [Android Developers — uses-sdk](https://developer.android.com/guide/topics/manifest/uses-sdk-element): min/target SDK.
- [Android Developers — 64-bit requirements](https://developer.android.com/google/play/requirements/64-bit): native library ABI và yêu cầu có điều kiện.
- [Android Developers — Support 16 KB page sizes](https://developer.android.com/guide/practices/page-sizes): native binaries, build và test trên thiết bị phù hợp.
- [Android Developers — Test app compatibility](https://developer.android.com/guide/app-compatibility/test-debug): thay đổi hành vi theo phiên bản/target.
- [Android Developers — Migrate Room databases](https://developer.android.com/training/data-storage/room/migrating-db-versions): giữ dữ liệu khi schema đổi.
- [Android Developers — Test a Room database](https://developer.android.com/training/data-storage/room/testing-db): kiểm cập nhật database.
- [Android Developers — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager): công việc nền bền vững, constraints và retry.
- [Google Play Console Help](https://support.google.com/googleplay/android-developer/): release, testing, Device Catalog và quản lý ứng dụng.
- [Google Play — Target API level requirements](https://support.google.com/googleplay/android-developer/answer/11926878): chính sách target hiện hành và các mốc áp dụng.
- [Google Play — Play Console](https://play.google.com/console/): giao diện chính thức kiểm trạng thái ứng dụng/track.
- [Google Play Policy Center](https://play.google.com/about/developer-content-policy/): chính sách và khai báo cần thiết.

**Ghi nhớ:** **Tải AAB thành công** chỉ là bước đầu. Người phát hành phải xác định đúng **upload key, package, versionCode, SDK và modules**, đọc **App Bundle Explorer/Device Catalog**, rồi phân biệt **thiết bị tương thích** với **người dùng đủ điều kiện nhận release**. Cuối cùng, hãy cài từ Play testing track trên các máy đại diện và kiểm cả **fresh install lẫn in-place update**, vì một bản release chỉ đáng tin khi người dùng **cài được, sử dụng được, không mất bản nháp Room và không đồng bộ hoặc hiển thị nhầm dữ liệu tài khoản**.




