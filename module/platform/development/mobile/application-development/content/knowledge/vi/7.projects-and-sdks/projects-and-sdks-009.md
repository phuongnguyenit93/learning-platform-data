# Phân biệt debug build, release build và artifact phân phối

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **cấu hình build** (debug/release) với **artifact** được tạo ra và **kênh phân phối** đến người dùng.
2. Giải thích những khác biệt quan trọng về tối ưu hóa, khả năng gỡ lỗi, ghi log, ký ứng dụng và kiểm thử giữa build phục vụ phát triển và build chuẩn bị phát hành.
3. Chọn đúng đầu ra Android (**APK**, **AAB**) và iOS (**.app**, **.xcarchive**, **.ipa**) theo tình huống sử dụng.
4. Nhận diện những việc phải thực hiện trước khi phát hành, bao gồm bảo vệ cấu hình, phiên bản ứng dụng, symbol file, quyền truy cập, SDK và kiểm thử trên thiết bị thật.
5. Phác thảo pipeline CI/CD tạo bản build có thể truy vết từ mã nguồn đến artifact và bản phát hành.

Trong module **MOBILE_APPLICATION_DEVELOPMENT**, việc thiết kế, kiểm thử và phát hành ứng dụng trên Android/iOS gắn liền với SDK gốc, vòng đời ứng dụng, quyền truy cập, dữ liệu ngoại tuyến và tác vụ nền. Một chức năng chạy đúng khi nhấn **Run** trong IDE chưa đủ để kết luận rằng bản phát hành cho người dùng cũng chạy đúng. Chế độ build, cách ký, bộ thư viện, cơ chế tối ưu hóa và thiết bị cài đặt có thể làm thay đổi hành vi.

## 1. Ba khái niệm phải tách bạch

| Khái niệm | Trả lời câu hỏi | Ví dụ |
| --- | --- | --- |
| **Cấu hình/biến thể build** | Mã nguồn sẽ được biên dịch, tối ưu hóa, cấu hình và ký theo cách nào? | Android `debug`/`release`, build type kết hợp product flavor; iOS configuration `Debug`/`Release`, scheme và destination. |
| **Artifact build** | Công cụ tạo ra tệp hoặc bộ tệp gì? | Android `.apk`, `.aab`; iOS `.app`, `.xcarchive`, `.ipa`, symbol files. |
| **Kênh phân phối** | Ai nhận phiên bản ứng dụng và nhận bằng cách nào? | Cài trực tiếp để thử nghiệm, phân phối nội bộ, Google Play testing/production, TestFlight, App Store hoặc kênh doanh nghiệp phù hợp. |

**Debug build** và **release build** mô tả **cách tạo ra ứng dụng**. **Artifact phân phối** là kết quả đóng gói và ký để đưa đến thiết bị, kho ứng dụng hoặc hệ thống phát hành. Vì vậy, artifact không phải “chế độ build thứ ba”: một APK có thể là debug hoặc release, trong khi AAB thường dùng để nộp cho Google Play sau khi build ở cấu hình thích hợp.

```mermaid
flowchart TD
    A["Mã nguồn và cấu hình dự án"] --> B{"Chọn nền tảng, biến thể và môi trường"}
    B --> C["Build debug / phát triển"]
    B --> D["Build release / ứng viên phát hành"]
    C --> E["APK debug hoặc ứng dụng chạy thử"]
    D --> F["Android: APK release / AAB"]
    D --> G["iOS: archive, ứng dụng đã ký / IPA"]
    E --> H["Thiết bị và kiểm thử nội bộ"]
    F --> I["Kênh kiểm thử hoặc phân phối Android"]
    G --> J["TestFlight, App Store hoặc kênh iOS phù hợp"]
```

Sơ đồ mô tả một quy trình thường gặp, không có nghĩa chỉ build release mới có thể archive hoặc không có biến thể khác như staging/profile. Những lựa chọn cụ thể tùy hệ sinh thái và mục đích nhóm phát triển.

## 2. Debug build dùng để phát triển và tìm lỗi

Một **debug build** thường ưu tiên khả năng quan sát, đặt breakpoint, xem biến và thay đổi mã nhanh. Ví dụ:

- Có thể kết nối debugger, xem stack trace và dùng công cụ kiểm tra UI, mạng, hiệu năng.
- Có thể cài thêm công cụ hỗ trợ phát triển, dữ liệu giả, logging hoặc endpoint thử nghiệm.
- Tối ưu hóa compiler/minifier thường khác release, khiến thời gian chạy, kích thước và stack trace không hoàn toàn giống.
- Cấu hình ký thường phục vụ phát triển: Android có debug keystore do công cụ tạo; iOS khi chạy trên thiết bị thật cần cơ chế signing/provisioning phát triển phù hợp.

Các thuộc tính cụ thể phụ thuộc build system và cài đặt dự án. Không mặc định rằng **mọi** debug build luôn ghi log chi tiết, bỏ tối ưu hóa, hay có sẵn tất cả tính năng quan sát.

### 2.1. Ví dụ lỗi dễ bị che khuất bởi debug

Nhóm phát triển ứng dụng kiểm kê. Khi dùng debug build, yêu cầu mạng nhanh, thao tác đồng bộ hoạt động và người dùng có thể chụp ảnh. Nhưng release build có thể khác ở những điểm sau:

| Trường hợp | Nguyên nhân thường cần kiểm tra |
| --- | --- |
| Chỉ bản release lỗi khi giải mã JSON bằng reflection. | Minifier/obfuscator loại bỏ hoặc đổi tên thành phần được truy cập động; thiếu quy tắc giữ cần thiết. |
| Chỉ bản release lỗi đăng nhập hoặc kết nối máy chủ. | Khác cấu hình backend, OAuth redirect URI, chứng chỉ/ký hoặc network security; phải kiểm tra đúng môi trường. |
| Bản debug quét camera tốt nhưng release lỗi. | Khác quyền, tối ưu hóa, native SDK, bundle resource hoặc cấu hình manifest/entitlements. |
| Release đôi khi mất dữ liệu offline khi bị hệ điều hành đóng. | Thiết kế lưu trạng thái/bộ đồng bộ chưa bền vững; debug thường được giữ mở trong lúc phát triển nên khó tái hiện. |
| Animation mượt hơn hoặc chậm hơn giữa hai bản. | Tối ưu hóa và công cụ debug gây overhead khác nhau; cần đo đúng bản và thiết bị mục tiêu. |

Không nên kết luận lỗi là do “release” chỉ từ việc debug chạy ổn. Cần so sánh cấu hình đầu vào, signing, dependency graph, quyền truy cập, log và đường đi của nghiệp vụ.

## 3. Release build: tối ưu và chuẩn bị cho người dùng thật

**Release build** là cấu hình hướng đến vận hành trong môi trường sử dụng thực tế. Tùy nền tảng, nó có thể bật các mức tối ưu hóa, giảm thông tin gỡ lỗi, tối ưu tài nguyên và dùng quy trình ký khác. Tuy nhiên **release build chưa đồng nghĩa đã đủ điều kiện phát hành**: còn cần kiểm thử, versioning, quyền truy cập, đánh giá bảo mật, ký và chọn kênh phân phối.

### 3.1. Khác biệt thường gặp

| Tiêu chí | Debug | Release |
| --- | --- | --- |
| Mục tiêu | Phát triển, quan sát, sửa lỗi. | Hiệu năng, ổn định và phân phối. |
| Debugger | Thường thuận tiện để attach và đặt breakpoint. | Thường vô hiệu khả năng debug ứng dụng phân phối cho người dùng, trừ cấu hình kiểm thử chuyên biệt. |
| Tối ưu mã | Thường ưu tiên tốc độ build/khả năng debug. | Thường bật tối ưu compiler và có thể thu nhỏ/làm rối mã. |
| Ghi log | Có thể chi tiết hơn để phát hiện lỗi. | Giới hạn dữ liệu nhạy cảm, giữ telemetry cần thiết và kiểm soát chi phí. |
| Ký ứng dụng | Chữ ký/cấu hình phục vụ phát triển. | Chữ ký và cấu hình phân phối đáp ứng kênh đích. |
| Dữ liệu và backend | Có thể trỏ môi trường test/dev. | Trỏ đúng môi trường dự kiến của phiên bản phát hành. |
| Kiểm thử bắt buộc | Unit/UI test nhanh, debug tiện lợi. | Smoke test, regression, kiểm thử thiết bị/OS, phát hành thử và giám sát thực tế. |

**Không có quy tắc “release luôn an toàn hơn” chỉ vì đặt tên release.** Nếu đóng gói API key bí mật trong app, tắt kiểm tra chứng chỉ hoặc bật hành vi không an toàn, release vẫn có thể chứa lỗ hổng. Android và iOS đều là môi trường người dùng có thể phân tích ứng dụng đã phát hành; không đặt secret máy chủ hoặc private key vào binary.

### 3.2. Tối ưu hóa có thể làm thay đổi hành vi

Trong Android, **R8** có thể loại mã/tài nguyên không cần thiết và làm rối tên. Mã dùng reflection, serialization, callback JNI hoặc SDK phụ thuộc tên lớp cần quy tắc keep phù hợp. Nếu dùng thư viện hỗ trợ quy tắc riêng, vẫn phải kiểm tra tác động theo phiên bản thực tế.

Trên iOS, compiler Swift/Clang có chế độ tối ưu hóa khác giữa Debug và Release; việc đưa ứng dụng vào kênh phân phối còn phụ thuộc entitlements, provisioning và signing. Khi lỗi chỉ xuất hiện trong Release, cần kiểm tra cả tối ưu hóa và sự khác biệt cấu hình dữ liệu/network/SDK, không mặc định compiler bị lỗi.

**Kiểm thử release là hoạt động độc lập với unit test debug.** Đặc biệt cần chạy các luồng camera, Bluetooth, quyền, tác vụ nền, lưu/đọc dữ liệu cục bộ, nâng cấp database và mở lại ứng dụng sau khi hệ điều hành chấm dứt tiến trình.

## 4. Android: build type, build variant và APK/AAB

### 4.1. Build type không đồng nghĩa product flavor

Một dự án Android Gradle có thể xác định các **build type** như `debug` và `release`. Có thể định nghĩa **product flavor** như `demo`/`full` hoặc `staging`/`production`. Build type và flavor tạo nên **build variants**: ví dụ `stagingDebug` hay `productionRelease`.

| Thành phần | Thường xác định | Ví dụ |
| --- | --- | --- |
| Build type | Có cho gỡ lỗi, tối ưu/minify, cấu hình signing tương ứng. | `debug`, `release`. |
| Product flavor | Thị trường, môi trường backend, thương hiệu, tính năng hoặc định danh ứng dụng. | `staging`, `production`. |
| Build variant | Tổ hợp build type với flavor. | `stagingDebug`, `productionRelease`. |

Ví dụ cấu hình rút gọn trong module **Android application** dùng Kotlin DSL:

```kotlin
// app/build.gradle.kts - minh họa các khối của android { ... }
android {
    namespace = "com.example.inventory"

    defaultConfig {
        applicationId = "com.example.inventory"
        minSdk = 26
        targetSdk = 35
        versionCode = 42
        versionName = "1.3.0"
    }

    buildTypes {
        getByName("debug") {
            isDebuggable = true
            applicationIdSuffix = ".debug"
            versionNameSuffix = "-debug"
        }
        getByName("release") {
            isDebuggable = false
            isMinifyEnabled = true
            proguardFiles(
                getDefaultProguardFile("proguard-android-optimize.txt"),
                "proguard-rules.pro"
            )
            // Signing của bản phân phối được cấu hình an toàn riêng.
        }
    }
}
```

Các số API và version trên **chỉ minh họa cú pháp**, không phải yêu cầu mới nhất của Google Play hay cấu hình đề xuất cho mọi dự án. Lệnh `isMinifyEnabled` là lựa chọn cần kiểm chứng với thư viện, reflection và SDK gốc đang dùng. Việc thêm `applicationIdSuffix` làm debug trở thành một định danh ứng dụng khác, thường có thể cài cạnh bản release, nhưng đồng thời phải cấu hình đúng redirect URI, Firebase, deep link, provider authority hoặc các dịch vụ phụ thuộc package name.

Nếu bật flavor, tên task Gradle thay đổi theo variant. Luôn xem đúng variants của dự án trước khi đưa lệnh vào CI.

### 4.2. Tạo và dùng APK

**APK (Android Package)** là gói có thể cài lên thiết bị Android nếu đáp ứng yêu cầu hệ điều hành, chữ ký, version và các điều kiện cài đặt. Dùng APK phù hợp cho cài thử trên thiết bị, QA, phân phối riêng được phép hoặc các kênh cần tệp cài trực tiếp.

Ví dụ chạy trong thư mục gốc dự án Android có module `app`:

```bash
./gradlew :app:assembleDebug
./gradlew :app:assembleRelease

# Ví dụ cài một APK đã build bằng Android Debug Bridge (ADB)
adb install -r app/build/outputs/apk/debug/app-debug.apk
```

Các lệnh và đường dẫn trên giả định một dự án Android Gradle thông thường, không có flavor, và ADB đang kết nối thiết bị/emulator cho phép cài. Với PowerShell trên Windows có thể dùng `.\gradlew.bat` thay cho `./gradlew`. Release APK cần signing tương ứng để cài hoặc phân phối; tùy cấu hình Gradle, việc `assembleRelease` chỉ tạo ra APK chưa ký hoặc có thể thất bại khi thiếu thông tin ký.

**Một debug APK có thể cài được không có nghĩa phù hợp để phát hành cho người dùng cuối.** Nó thường dùng khóa phát triển, có thể cho phép debug và chứa cơ chế hỗ trợ nhà phát triển; cần xác nhận môi trường backend, logging và quyền truy cập.

### 4.3. Tạo và dùng AAB

**AAB (Android App Bundle)** là định dạng xuất bản chứa mã và tài nguyên để hệ thống phân phối, chẳng hạn Google Play, tạo ra các APK phù hợp theo cấu hình thiết bị. Nó **không phải tệp APK để cài trực tiếp bằng** `adb install`.

Ví dụ:

```bash
./gradlew :app:bundleRelease
```

Đường dẫn đầu ra điển hình của dự án không có flavor:

```text
app/build/outputs/bundle/release/app-release.aab
```

Tệp AAB được nộp lên hệ thống phân phối phù hợp. Google Play xử lý bundle để tạo và phân phối APK được tối ưu theo thiết bị, sử dụng cơ chế signing của Play theo cấu hình ứng dụng. Nếu cần tạo APK từ AAB để kiểm thử, có thể dùng **bundletool** và quy trình ký/cài thích hợp; không đổi phần mở rộng từ `.aab` thành `.apk`.

### 4.4. APK và AAB khác nhau ở đâu?

| Tiêu chí | APK | AAB |
| --- | --- | --- |
| Vai trò chính | Gói cài đặt trên thiết bị. | Đầu vào cho hệ thống sinh các APK phân phối. |
| Cài trực tiếp với ADB | Có, khi APK hợp lệ và thiết bị chấp nhận. | Không, phải tạo APK phù hợp bằng công cụ/luồng phân phối. |
| Kiểm thử nội bộ | Tiện cho QA hoặc cài thủ công. | Nên kiểm thử luồng bundle/split APK khi dự kiến phát hành qua Play. |
| Phân phối qua Google Play | Tùy điều kiện kênh và chính sách hiện hành. | Dạng xuất bản phổ biến và là yêu cầu trong nhiều trường hợp phát hành ứng dụng mới. |
| Rủi ro riêng | Dùng APK có ABI/resource không tương thích hoặc ký không đúng. | Chỉ thử APK debug rồi bỏ qua việc kiểm thử APK được sinh từ bundle. |

Không nên suy rằng “AAB = release” hoặc “APK = debug”. **Loại artifact và cấu hình build là hai chiều khác nhau.**

### 4.5. Ký ứng dụng Android và versioning

Android dùng chữ ký ứng dụng để nhận dạng bản cập nhật phù hợp. Khi cài đè/cập nhật một app, thiết bị và hệ thống phân phối kiểm tra quan hệ chữ ký theo quy tắc Android hiện hành; việc thay đổi khóa không có kế hoạch có thể khiến quá trình nâng cấp thất bại.

- **Debug signing:** công cụ thường tạo và quản lý debug keystore phục vụ phát triển. Không dùng debug key như bí mật phân phối đáng tin cậy.
- **Release/upload signing:** dự án dùng khóa phù hợp quy trình phát hành. Với Google Play App Signing, cần phân biệt **app signing key** mà Google Play dùng để ký APK phân phối và **upload key** dùng xác thực bản nộp, theo cấu hình ứng dụng.
- **`versionCode`:** số nguyên đơn điệu phù hợp quy tắc cập nhật/kênh phân phối; một bản cập nhật thường phải có versionCode mới cao hơn bản hiện có.
- **`versionName`:** chuỗi phiên bản nhìn thấy bởi người dùng, ví dụ `1.3.0`; không thay cho versionCode.

Thông tin khóa ký, mật khẩu và token phải nằm trong kho bí mật được kiểm soát. Không commit private key hoặc mật khẩu vào repository. Nếu khóa bị mất/lộ, quy trình thay thế phụ thuộc cấu hình signing/kênh phân phối; cần theo hướng dẫn chính thức của nhà cung cấp.

## 5. iOS: configuration, .app, .xcarchive và .ipa

### 5.1. Debug/Release trong Xcode

Trên iOS, Xcode sử dụng **build configurations** (thường là Debug và Release), **schemes** xác định cách chạy/test/profile/archive và **destinations** chọn simulator hoặc thiết bị/nền tảng. Một scheme có thể chọn configuration khác cho từng action. Vì vậy:

- Chọn **Run** trong IDE thường dùng Debug cho phát triển, nhưng tùy scheme có thể khác.
- Chọn **Archive** thường dùng Release cho ứng viên phát hành, nhưng phải kiểm tra thiết lập scheme thực tế.
- Build chạy trên **simulator** khác về đích biên dịch so với thiết bị iPhone thật; đừng coi app simulator đã đủ điều kiện để ký/phân phối.

Một release archive cần kiểm tra deployment target, entitlements, quyền riêng tư, tài nguyên, ký ứng dụng và chính sách phân phối tại thời điểm nộp. Việc chọn Release configuration không tự tạo ra app được Apple chấp thuận.

### 5.2. Các artifact thường gặp trên iOS

| Artifact | Ý nghĩa | Cách sử dụng |
| --- | --- | --- |
| **`.app`** | Bundle chứa executable, tài nguyên, metadata và cấu hình ứng dụng đã build. | Chạy/cài trên đúng loại destination, với signing phù hợp khi dùng thiết bị thật. |
| **`.xcarchive`** | Archive do Xcode tạo, thường gồm app đã build và các dữ liệu hỗ trợ như dSYM theo cấu hình. | Đầu vào cho bước validate, upload hoặc export ứng dụng. |
| **`.ipa`** | Gói ứng dụng iOS để phân phối/cài qua các phương thức được cho phép, gồm app và metadata liên quan. | Có thể được tạo khi export archive theo phương thức ký/phân phối; không thể tùy ý cài như APK. |
| **`.dSYM`** | Dữ liệu biểu tượng gỡ lỗi cho mã native đã biên dịch. | Phục vụ symbolication crash report; phải gắn với đúng binary/build. |

**Archive không phải một kênh phát hành:** nó là đầu ra trung gian thuận tiện để lưu, xác thực, phân phối hoặc tải lên App Store Connect. **TestFlight** là kênh phân phối bản thử nghiệm qua hệ sinh thái Apple, không phải một kiểu file build riêng.

### 5.3. Ví dụ tạo archive bằng xcodebuild

Ví dụ chạy trên **macOS có Xcode**, trong dự án sử dụng workspace/scheme tương ứng:

```bash
# Kiểm tra đúng bộ công cụ đang được chọn
xcodebuild -version

# Archive cho thiết bị iOS; signing phải được cấu hình hợp lệ
xcodebuild archive \
  -workspace InventoryApp.xcworkspace \
  -scheme InventoryApp \
  -configuration Release \
  -destination 'generic/platform=iOS' \
  -archivePath build/InventoryApp.xcarchive
```

Các tên `InventoryApp` là **giả định minh họa**. Nếu dự án dùng `.xcodeproj` thay cho `.xcworkspace`, hoặc khác scheme, cần sửa lệnh cho khớp. Archive cho thiết bị yêu cầu signing/provisioning phù hợp trong cấu hình dự án; CI có thể cần cung cấp thông tin team và các cài đặt bổ sung.

Khi cần export thành IPA theo một phương thức phân phối được hỗ trợ:

```bash
xcodebuild -exportArchive \
  -archivePath build/InventoryApp.xcarchive \
  -exportPath build/export \
  -exportOptionsPlist ExportOptions.plist
```

`ExportOptions.plist` phải có nội dung hợp lệ cho phương thức phân phối, certificate, profile/team và phiên bản Xcode thực tế. **Không có một ExportOptions.plist chung đúng cho mọi ứng dụng và mọi kênh**; cần lập từ lựa chọn được Xcode hỗ trợ và chính sách phát hành hiện hành. Ngoài export IPA, Xcode Organizer và công cụ được Apple hỗ trợ còn có thể trực tiếp gửi archive/build đến App Store Connect.

### 5.4. TestFlight, App Store và phân phối khác

| Mục tiêu | Luồng thường gặp | Điều kiện quan trọng |
| --- | --- | --- |
| Chạy trên simulator | Build cho simulator rồi cài/chạy trong môi trường phát triển. | Kiến trúc simulator và runtime được hỗ trợ; không đại diện đầy đủ cho camera, cảm biến hoặc khả năng chạy nền trên máy thật. |
| Chạy thử trên iPhone của nhóm | Build và signing phát triển theo cơ chế Apple hỗ trợ. | Team, profile/định danh app, thiết bị và quyền truy cập thích hợp. |
| Mời người thử nghiệm qua TestFlight | Archive/build phù hợp, tải lên App Store Connect, xử lý build và phân phối cho tester. | Quy trình TestFlight, quyền tài khoản và các bước review áp dụng. |
| Phát hành App Store | Upload build, cấu hình metadata, quyền riêng tư và nộp xét duyệt/phát hành. | App Review Guidelines và chính sách hiện hành. |
| Phân phối doanh nghiệp/đặc thù | Chọn phương thức được Apple cho phép đối với tài khoản và đối tượng sử dụng. | Điều kiện chương trình, signing và hạn chế phân phối. |

Một bản TestFlight thường là ứng viên được build bằng release configuration và đi qua xử lý phân phối của Apple; nó vẫn có thể dùng endpoint staging nếu nhóm cấu hình như vậy, nhưng phải kiểm tra cẩn thận để không phát tán dữ liệu thử hoặc ghi nhầm dữ liệu production.

### 5.5. Versioning và signing trên iOS

Ứng dụng iOS có các giá trị thường gặp:

- **`CFBundleShortVersionString`**: chuỗi phiên bản hiển thị, tương ứng *Marketing Version* trong Xcode.
- **`CFBundleVersion`**: định danh build, tương ứng *Build Number*.
- **Bundle Identifier**: nhận dạng ứng dụng trong hệ sinh thái Apple; phải nhất quán với signing và các dịch vụ liên quan.

Quy tắc hợp lệ và so sánh phiên bản/build number có thể khác theo kênh, loại phiên bản và thời điểm phát hành; nên dùng một chiến lược tăng số build nhất quán và kiểm tra yêu cầu App Store Connect trước khi upload.

Chữ ký **phát triển** và chữ ký **phân phối** phục vụ mục đích khác nhau. Entitlements như push notifications, keychain groups hoặc app groups phải phù hợp với App ID, provisioning và khả năng được cấp. Nếu thay đổi một capability mà debug chạy được nhưng archive không ký hoặc app phát hành bị lỗi, hãy kiểm tra cả entitlements và môi trường ký.

## 6. Khi sử dụng Flutter, React Native hoặc mã chia sẻ

Framework đa nền tảng có thể có thêm chế độ build riêng; kết quả cuối vẫn phải đi qua quy trình Android/iOS.

### 6.1. Flutter: debug, profile và release

Flutter thường có ba chế độ **debug**, **profile** và **release**:

- **Debug:** phục vụ lập trình, hot reload và kiểm tra trạng thái.
- **Profile:** phục vụ đo hiệu năng với mức đo đạc hỗ trợ thích hợp; không nên dùng debug để kết luận hiệu năng người dùng sẽ nhận.
- **Release:** tối ưu hóa và tạo đầu ra chuẩn bị phân phối.

Lệnh minh họa trong thư mục dự án Flutter:

```bash
flutter run --debug
flutter run --profile
flutter build apk --release
flutter build appbundle --release

# Tạo build iOS trên macOS có Xcode và signing phù hợp
flutter build ipa --release
```

Các chế độ và lệnh có điều kiện theo nền tảng/thiết bị, phiên bản Flutter và cấu hình dự án. **Profile mode không phải một kênh phát hành riêng.** Flutter iOS vẫn phải thỏa mãn điều kiện Xcode, signing, App Store Connect và quản lý symbol khi phát hành.

### 6.2. React Native: JavaScript và native cùng tham gia

Trong React Native, mã JavaScript/TypeScript được đóng gói vào ứng dụng theo quy trình build; bản chạy phát triển có thể lấy bundle từ dev server, trong khi bản release thường đóng gói JavaScript bundle/assets vào artifact theo cấu hình. Lỗi chỉ xảy ra khi không có dev server, minify JavaScript, native module hoặc Hermes thường phải kiểm thử qua **release build thực**.

Một bản phát hành React Native có thể đồng thời cần:

- Cấu hình Gradle/AGP, Android SDK, Android signing và AAB/APK.
- Cấu hình Xcode, Swift/Objective-C bridge, archive, ký và phân phối iOS.
- JavaScript bundling, minification, Hermes/runtime nếu dùng, source map tương ứng để đọc crash stack trace.
- Kiểm tra phiên bản native SDK/plugin và quyền camera/vị trí/Bluetooth trên thiết bị thật.

Đối với Kotlin Multiplatform hoặc kiến trúc chia sẻ logic nghiệp vụ, nguyên tắc tương tự: việc dùng chung mã **không thay thế** Android release package hoặc iOS archive/signing.

## 7. Thông tin nào nên có trong một artifact phát hành?

Ngoài tệp ứng dụng, nhóm cần lưu **metadata để truy vết**, ở nơi được phân quyền phù hợp:

| Dữ liệu | Mục đích |
| --- | --- |
| Commit SHA/tag và trạng thái nhánh nguồn | Biết chính xác mã nguồn nào được build. |
| Phiên bản ứng dụng và build number | Ghép crash/telemetry và yêu cầu hỗ trợ với bản người dùng. |
| Build variant/configuration | Phân biệt staging, production, debug, release. |
| Phiên bản JDK/Gradle/AGP/Xcode/SDK và dependency lockfiles | Tái hiện hoặc điều tra khác biệt môi trường. |
| Định danh artifact, checksum | Kiểm tra artifact được chuyển giao đúng phiên bản, không bị thay thế ngoài ý muốn. |
| Signing identity/đường đi xử lý ký (không lưu private key) | Theo dõi luồng ký và phương thức phát hành. |
| Mapping file, dSYM, JavaScript source maps nếu liên quan | Giải mã stack trace và crash theo đúng bản build. |
| Kết quả kiểm thử, người phê duyệt, thời điểm và kênh phát hành | Chứng minh bản phát hành đã qua các cổng kiểm tra. |

### 7.1. Giữ đúng symbol để đọc lỗi production

Một stack trace release có thể không dễ đọc do tối ưu hóa, làm rối mã hoặc biên dịch native. Khi phát hành:

- Android R8: giữ **mapping file** chính xác cho variant/version đã minify; chỉ dùng mapping đó để deobfuscate đúng bản.
- iOS native: giữ **dSYM** phù hợp với binary được phát hành và dùng để symbolicate crash.
- React Native: giữ JavaScript **source map** phù hợp với bundle release; nếu có Android/iOS native crash, vẫn cần native symbols.
- Flutter: nếu bật **obfuscation** và **split-debug-info**, lưu đúng symbol files theo cấu hình đã dùng; nếu không bật, không tự suy rằng luôn có bộ symbol riêng.

Các tệp này có thể tiết lộ thông tin mã nguồn nên phải có chính sách lưu trữ và truy cập phù hợp. Đừng chỉ giữ file APK/IPA mà bỏ tất cả symbol và metadata build: khi người dùng gặp lỗi, nhóm có thể không xác định được vị trí trong mã nguồn.

### 7.2. Artifact có thể tái tạo không?

Một release cần có khả năng **lặp lại quá trình build từ commit đã biết** với phiên bản SDK, compiler và dependency đã cố định. Tuy nhiên **tái tạo hành vi** và **trùng từng byte** không phải một yêu cầu: timestamp, chữ ký, metadata hoặc quy trình phân phối có thể khiến hash của hai tệp khác nhau dù cùng mã. Hãy xác định mức tái tạo dự án cần và lưu metadata để giải thích khác biệt.

Nếu phát hiện bản CI và bản tải lên kho ứng dụng có hash khác nhau, phải xác định có bước ký, export, xử lý AAB/IPA hoặc tái đóng gói nào tạo ra khác biệt trước khi kết luận mã bị thay đổi.

## 8. Kiểm thử build ứng viên phát hành

**Không dùng kết quả debug làm bằng chứng duy nhất cho release.** Bản ứng viên phát hành cần kiểm thử trong điều kiện càng gần production càng tốt, kể cả những phần đặc thù di động.

### 8.1. Ma trận kiểm thử tối thiểu

| Kiểm tra | Android | iOS |
| --- | --- | --- |
| Cài mới và nâng cấp | Cài APK/split APK tạo từ quy trình phân phối, cập nhật từ bản đã phát hành và xác minh chữ ký/version. | Cài theo phương thức tester được hỗ trợ, nâng từ build hiện hành và xác minh bundle ID/build number. |
| Khởi động và điều hướng | Mở lạnh/mở lại, chuyển nền, xoay thiết bị nếu có, xử lý process death. | Mở lạnh/mở lại, background/foreground, xử lý việc hệ điều hành hủy tiến trình. |
| Quyền truy cập | Camera, vị trí, thông báo, Bluetooth, tệp/media theo API và target SDK đã chọn. | Camera, ảnh, vị trí, Bluetooth, notification và entitlements tương ứng. |
| Ngoại tuyến và đồng bộ | Tạo/sửa dữ liệu không mạng, tắt app, mở lại, gửi lại không nhân bản. | Tương tự, lưu ý iOS hạn chế công việc nền theo cơ chế hệ thống. |
| Native SDK/thiết bị | BLE, NFC, camera hoặc SDK hãng thứ ba, ABI và điều kiện phần cứng. | Native framework, quyền và phần cứng tương ứng. |
| Ghi log và bảo mật | Không lộ token/PII qua log hoặc artifact; kiểm tra network config/release signing. | Không lộ dữ liệu qua log/diagnostics; kiểm tra entitlements/signing. |
| Crash và giám sát | Crash reporting theo release, mapping R8 và metadata chính xác. | Crash reporting, dSYM và liên kết đúng build. |
| Hiệu năng | Khởi động, cuộn, memory, pin trên thiết bị trung bình. | Khởi động, cuộn, memory, pin trên iPhone thực tế. |

**Dữ liệu offline là điểm đặc biệt cần thử khi nâng cấp.** Khi phát hành phiên bản mới, cần kiểm tra migration schema, dữ liệu tồn tại từ bản cũ, hàng đợi chưa đồng bộ, token/phiên và cách giải quyết xung đột. Build pass không chứng minh migration sẽ an toàn.

### 8.2. So sánh debug và release có kiểm soát

Để tìm nguyên nhân lỗi chỉ xuất hiện trong release:

1. Dùng **cùng kịch bản, thiết bị, tài khoản, dữ liệu đầu vào và trạng thái mạng**.
2. Ghi khác biệt về biến thể, build configuration, endpoint, signing, app ID và quyền.
3. Xác minh version library, minifier, native plugin, resource đóng gói và metadata crash.
4. Tái hiện bằng ứng viên phát hành đã cài theo luồng thật (không chỉ simulator hoặc bản Run từ IDE).
5. Thay đổi một nhóm cấu hình mỗi lần để xác định nguyên nhân; không tắt toàn bộ bảo vệ release rồi kết luận đã sửa lỗi.

Đo hiệu năng trên release/profile build thích hợp vì debugger, hot reload và logging của debug có thể làm sai số đo. Với lỗi vòng đời/tác vụ nền, cần thử khi app bị hệ điều hành đưa về nền hoặc dừng, không chỉ đóng màn hình trong lúc debugger vẫn đang gắn.

## 9. Pipeline CI/CD: từ commit đến bản phát hành

Một quy trình phát hành có thể chia thành các cổng kiểm tra:

```mermaid
flowchart TD
    A["Commit/tag được chọn"] --> B["Cài toolchain + dependency đã khóa"]
    B --> C["Lint, unit test và static checks"]
    C --> D["Build ứng viên release Android/iOS"]
    D --> E["Kiểm thử thiết bị và luồng nâng cấp"]
    E --> F["Ký, export và kiểm tra artifact"]
    F --> G["Lưu artifact + symbol + metadata"]
    G --> H["Phê duyệt kênh thử nghiệm/phát hành"]
    H --> I["Upload lên nền tảng phân phối"]
    I --> J["Theo dõi crash, lỗi nghiệp vụ và rollback/khắc phục"]
```

Tùy thiết kế CI, ký/export có thể nằm trong bước build, test trước hoặc sau một giai đoạn signing riêng; thứ tự phải bảo đảm **đúng artifact cuối cùng đã được kiểm thử và phê duyệt**. Không đánh tráo bản vừa kiểm thử với một binary được build lại bằng cấu hình khác mà không có kiểm chứng.

### 9.1. Ví dụ các lệnh build trên CI

**Android** (dự án Gradle module `app` không có flavor):

```bash
./gradlew :app:lint :app:testDebugUnitTest
./gradlew :app:bundleRelease
```

Nếu cần xác minh release-specific logic, có thể bổ sung task kiểm thử của đúng variant khi dự án hỗ trợ; lint và unit test debug không tự thay thế QA bản release. Ký AAB/release APK phải được cấu hình trong môi trường CI một cách an toàn.

**iOS** (runner macOS, workspace/scheme hợp lệ):

```bash
xcodebuild -version
xcodebuild archive \
  -workspace InventoryApp.xcworkspace \
  -scheme InventoryApp \
  -configuration Release \
  -destination 'generic/platform=iOS' \
  -archivePath build/InventoryApp.xcarchive
```

Sau build, pipeline xác minh bundle ID, version/build number, signing, entitlements và symbol file; tiếp tục xuất hoặc tải lên kênh phù hợp. Tệp chứng chỉ, provisioning và các biến môi trường chứa bí mật cần lấy từ hệ thống secrets được phân quyền, không in ra CI log.

### 9.2. Cổng phát hành gợi ý

- **Cổng kỹ thuật:** mã được review; lint/test/build pass; dependency và toolchain truy vết được; không có lỗi nghiêm trọng chưa được xử lý.
- **Cổng ứng dụng:** các luồng nghiệp vụ chính, offline/online, quyền, vòng đời và tác vụ nền đã được kiểm thử trên Android/iOS mục tiêu.
- **Cổng artifact:** đúng version, định danh, ký, môi trường backend; symbol và metadata đã lưu; có thể truy ra commit nguồn.
- **Cổng phân phối:** test track/TestFlight phù hợp, quyền và tài khoản phát hành hợp lệ, metadata quyền riêng tư đáp ứng yêu cầu, có kế hoạch theo dõi và xử lý sự cố.

Nếu một cổng thất bại, báo rõ **điều kiện nào chưa đạt và bằng chứng**. Không đổi tên một debug APK thành “production-release.apk” để vượt quy trình.

## 10. Tình huống xuyên suốt: ứng dụng giao hàng offline

Một nhóm phát triển ứng dụng Android/iOS cho nhân viên giao hàng. Người dùng đăng nhập, chụp ảnh xác nhận giao hàng, lưu dữ liệu khi mất mạng và gửi đồng bộ khi có kết nối. Nhóm dùng một số SDK gốc cho camera và thông báo. Các dữ kiện sau là **giả định phục vụ học tập**:

| Nhu cầu | Lựa chọn phù hợp | Kiểm tra cần làm |
| --- | --- | --- |
| Lập trình viên sửa UI và đặt breakpoint trên Android. | Debug build, APK cho máy kiểm thử. | Debug signing, endpoint phát triển và khả năng debug. |
| QA kiểm tra lỗi R8 chỉ xuất hiện ở bản sản xuất. | Release build có minify theo cấu hình thật. | Reflection/serialization, mapping file, crash reproduction. |
| Nhóm muốn phát hành Android qua Google Play. | Release AAB, ký/upload đúng quy trình Play của ứng dụng. | Bundle tạo APK phù hợp, signing, versionCode và kênh test. |
| QA thử trên iPhone từ bản chuẩn bị phát hành. | iOS archive được ký và phân phối bằng kênh thử nghiệm thích hợp, ví dụ TestFlight. | Bundle ID, version/build, entitlements, xử lý TestFlight. |
| Trước phát hành cần điều tra crash trên máy người dùng. | Lưu bản release và các symbol tương ứng. | Android mapping hoặc iOS dSYM, thêm source map nếu có JS. |
| Người dùng nâng phiên bản khi còn phiếu chưa đồng bộ. | Thử **nâng cấp từ bản đang phát hành** bằng ứng viên release. | Dữ liệu cũ còn nguyên, migration đúng, không nhân bản phiếu. |

### 10.1. Vì sao “debug chạy ổn” chưa đủ?

Giả sử bản debug gửi ảnh thành công nhưng bản release Android không tải lên được vì SDK dùng reflection đã bị R8 làm thay đổi cấu trúc được truy cập động. Nếu nhóm chỉ dùng debug APK để test, lỗi sẽ bị bỏ qua. Sau khi điều chỉnh quy tắc tối ưu của thư viện, cần **build lại release AAB/APK, chạy thử trên thiết bị và xác minh mapping**, không chỉ chạy unit test.

Trên iOS, một bản chạy bằng development signing có thể dùng cấu hình quyền khác bản archive dự định cho TestFlight. Nếu push notifications hoặc app groups không hoạt động, cần kiểm tra cấu hình signing/entitlements đúng với phương thức phân phối, không suy rằng “cùng mã Swift thì hành vi luôn giống”.

### 10.2. Lập biên bản artifact tối thiểu

```text
APP: DeliveryMobile
PLATFORM: Android / iOS
SOURCE_COMMIT: <commit-SHA>
APP_VERSION: 1.3.0 (ví dụ)
BUILD_NUMBER: 42 (ví dụ)
VARIANT_OR_CONFIGURATION: productionRelease / Release
TOOLCHAIN: <JDK + AGP + SDK> hoặc <Xcode + iOS SDK>
ARTIFACT: <tên + checksum>
SIGNING: <định danh/loại ký, không chứa private key>
SYMBOLS: <đường dẫn mapping / dSYM / source map>
TEST_EVIDENCE: <liên kết báo cáo kiểm thử>
DISTRIBUTION: <kênh thử nghiệm hoặc sản xuất>
APPROVAL: <người duyệt và ngày>
```

Các dấu ngoặc nhọn ở đây là **chỗ điền thông tin sau khi build**, không phải giá trị để đưa nguyên xi vào một pipeline. Thông tin nhạy cảm phải được loại khỏi artifact công khai và log chia sẻ.

## 11. Bài tập áp dụng

Nhóm làm ứng dụng chấm công trên Android và iOS, có chụp ảnh xác nhận, định vị theo quyền người dùng và lưu phiếu offline. Đội đang gặp các tình huống:

1. Một lập trình viên gửi file `app-debug.apk` và nói “đã có bản release để nộp Play”.
2. Một người khác chạy `flutter build appbundle --release` nhưng tìm cách cài tệp `.aab` bằng `adb install`.
3. QA xác nhận mọi chức năng trên iOS Simulator, nhưng bản TestFlight trên iPhone thật lỗi quyền camera.
4. Sau khi bật R8, bản Android release bị crash ở chức năng giải mã dữ liệu.
5. Khi cập nhật bản đã phát hành, một số phiếu offline chưa đồng bộ không còn hiển thị.

Hãy giải các yêu cầu:

1. Giải thích **khái niệm sai** trong tình huống (1) và (2); nêu artifact/kênh phù hợp cho mục tiêu Google Play.
2. Chỉ ra ba nguyên nhân cần kiểm tra ở tình huống (3), phân biệt vấn đề simulator, signing/entitlements và quyền runtime.
3. Lập kế hoạch chẩn đoán tình huống (4): giữ lại những symbol nào, so sánh biến thể nào và kiểm thử thế nào.
4. Thiết kế ma trận kiểm thử nâng cấp cho tình huống (5), gồm trạng thái mạng, dữ liệu trước/sau nâng và gửi lại an toàn.
5. Nêu bộ metadata artifact tối thiểu để CI xác định chính xác mã nguồn, phiên bản build, cấu hình ký và bản được phân phối.

### Gợi ý tự đối chiếu

- `app-debug.apk` là APK được tạo từ cấu hình debug; tên file không làm nó trở thành bản phân phối hợp lệ. Với Google Play, thường cần AAB release và quy trình ký, upload, kiểm tra chính sách phù hợp.
- AAB là **gói xuất bản**; muốn thử cài đặt cần tạo/cài APK tương ứng bằng công cụ hoặc qua kênh phân phối, không dùng trực tiếp `adb install` cho AAB.
- Trình giả lập có giới hạn phần cứng và khác môi trường cấp quyền. Kiểm thử camera trên iPhone thật, kiểm tra chuỗi quyền `Info.plist`, lời nhắc quyền và cấu hình release/signing phù hợp.
- Với crash chỉ xuất hiện khi minify, kiểm tra R8 rules cho SDK và sử dụng mapping đúng bản để giải mã stack trace; sửa nguyên nhân sau khi xác nhận bằng tái hiện.
- Với offline, thử upgrade từ bản đã phát hành có **hàng đợi chưa đồng bộ**, kiểm tra migration database và tính idempotent khi gửi lại. Không xóa dữ liệu cũ để “làm sạch” trong lúc test nâng cấp.

## 12. Checklist trước khi gọi một bản là “sẵn sàng phát hành”

- [ ] Đã phân biệt rõ build configuration, artifact và kênh phân phối.
- [ ] Android có đúng build variant, `applicationId`, `versionCode`, `versionName`, signing và artifact APK/AAB thích hợp.
- [ ] iOS có đúng scheme/configuration, bundle ID, deployment target, build number, archive/signing và phương thức phân phối.
- [ ] Release không chứa debug-only tool, endpoint thử nghiệm ngoài ý muốn hoặc log dữ liệu nhạy cảm.
- [ ] Tối ưu hóa/minification/obfuscation đã được kiểm tra với reflection, native SDK và các thư viện.
- [ ] Đã lưu Android mapping, iOS dSYM và source map liên quan theo đúng binary/bundle.
- [ ] Release artifact cuối được cài và kiểm thử trên thiết bị Android/iOS thật, không chỉ debug build hoặc simulator.
- [ ] Quyền truy cập, vòng đời ứng dụng, offline, tác vụ nền và sự khác biệt OS được kiểm thử.
- [ ] Có kịch bản nâng từ phiên bản đang dùng với dữ liệu cục bộ và hàng đợi chưa đồng bộ.
- [ ] CI lưu commit nguồn, phiên bản toolchain, checksum, signing metadata, báo cáo kiểm thử và kết quả phê duyệt.
- [ ] Có kế hoạch theo dõi crash/ANR, phản hồi người dùng và khả năng khắc phục sau phát hành.

**Ghi nhớ:** **Debug** và **Release** là cách **build ứng dụng**; **APK/AAB/.app/.xcarchive/.ipa** là những **đầu ra đóng gói khác nhau**; **Google Play, TestFlight hay App Store** là những **kênh chuyển ứng dụng đến người dùng**. Chỉ khi ba lớp này được cấu hình đúng và kiểm thử trên thiết bị thật, nhóm mới có cơ sở tin tưởng bản phát hành Android/iOS hoạt động đúng như mong đợi.
