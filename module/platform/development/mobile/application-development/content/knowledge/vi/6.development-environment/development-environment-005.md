# Quản lý phiên bản công cụ, SDK và phụ thuộc theo dự án

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích vì sao ứng dụng Android/iOS cần quản lý **chuỗi công cụ** (toolchain), **SDK nền tảng** và **thư viện phụ thuộc** như một tập phiên bản tương thích.
2. Phân biệt phiên bản dùng để **biên dịch**, mức hệ điều hành **tối thiểu hỗ trợ**, và mức API **mục tiêu** mà ứng dụng khai báo.
3. Áp dụng cơ chế cố định phiên bản, lockfile, wrapper và kiểm tra tính toàn vẹn cho Android, iOS và các giải pháp đa nền tảng.
4. Thiết lập quy trình phát triển trên máy cá nhân và CI để phát hiện lệch môi trường, hỗ trợ tái tạo bản build.
5. Lập kế hoạch nâng cấp công cụ/SDK/thư viện có kiểm thử, phương án khôi phục và theo dõi rủi ro.

Trong module **MOBILE_APPLICATION_DEVELOPMENT**, nhóm không chỉ viết tính năng mà còn cần **kiểm thử và phát hành** ứng dụng trên Android/iOS. Việc làm việc với SDK gốc, vòng đời ứng dụng, quyền truy cập, lưu trữ ngoại tuyến, tác vụ nền và giải pháp đa nền tảng đều chịu ảnh hưởng của phiên bản môi trường. Hai lập trình viên có thể cùng một mã nguồn nhưng nhận kết quả build khác nhau nếu dùng JDK, Xcode, SDK hoặc phiên bản thư viện không tương thích.

**Nguyên tắc trung tâm:** một dự án phải mô tả đủ rõ **dùng công cụ nào, ở phiên bản nào, các phiên bản phụ thuộc liên hệ ra sao, cách tái tạo chúng và cách kiểm chứng**. Chọn phiên bản mới nhất ở mọi máy thường không đạt mục tiêu này.

## 1. Ba lớp phiên bản phải được quản lý riêng

| Lớp | Ví dụ | Trả lời câu hỏi |
| --- | --- | --- |
| **Công cụ build và ngôn ngữ** | JDK, Gradle, Android Gradle Plugin (AGP), Kotlin plugin, Xcode, Swift toolchain, Node.js, package manager, Flutter SDK. | Mã nguồn được phân tích, biên dịch, liên kết và đóng gói bằng công cụ nào? |
| **SDK và mục tiêu nền tảng** | Android SDK Platform, Android API level, Android NDK nếu dùng, iOS SDK đi kèm Xcode, iOS deployment target. | Ứng dụng được phép gọi API nào, có thể chạy trên thiết bị/OS nào? |
| **Phụ thuộc ứng dụng và công cụ đi kèm** | Thư viện AndroidX, Compose, networking/database, Swift Package Manager, CocoaPods, plugin Flutter, gói npm, native SDK của bên thứ ba. | Mã nguồn đang dùng chính xác tập thư viện nào và tập đó có tương thích nhau không? |

Chẳng hạn, **nâng compile SDK** cho Android không tự động nâng **minSdk**; đồng thời nó có thể khiến một số cảnh báo hoặc yêu cầu cập nhật plugin/công cụ build xuất hiện. **Nâng Xcode** có thể thay đổi compiler và bộ SDK đi kèm, nhưng không tự động đổi deployment target của ứng dụng. **Nâng Flutter** có thể kéo theo thay đổi phiên bản Dart và cơ chế build native. Các quyết định này liên quan nhưng không đồng nhất.

### 1.1. Vì sao chỉ ghi “chạy Android 12 trở lên” là chưa đủ?

Thông tin đó mô tả một phần **phạm vi thiết bị**. Nó chưa nói:

- Dự án dùng Gradle và AGP phiên bản nào, cần JDK nào?
- Biên dịch với Android SDK Platform/API level nào?
- Nhóm đặt `targetSdk` bao nhiêu để áp dụng hành vi và chính sách Android tương ứng?
- SDK camera, BLE, cơ sở dữ liệu và thư viện nền được khóa ở phiên bản nào?
- Có yêu cầu NDK, CMake hoặc SDK của nhà sản xuất thiết bị không?
- Bản build được chạy trên máy cá nhân, CI và máy kiểm thử bằng cấu hình nào?

Tương tự, ghi “hỗ trợ iOS 16+” chưa xác định phiên bản Xcode, Swift compiler, iOS SDK hay tập Swift Package được resolve.

## 2. Tạo hợp đồng môi trường cho từng dự án

Trước khi cài thêm gói hoặc nâng một plugin, nhóm nên thống nhất **hợp đồng phiên bản**: tập yêu cầu tối thiểu để một người mới có thể tải mã, chuẩn bị máy, build, kiểm thử và tạo artifact.

### 2.1. Mẫu bảng kiểm kê

| Nhóm | Mục cần ghi | Nguồn sự thật hoặc nơi lưu |
| --- | --- | --- |
| Máy build | Hệ điều hành host, kiến trúc CPU, quyền cần thiết, phiên bản runner CI. | Tài liệu dự án và cấu hình CI. |
| Android | JDK, Gradle wrapper, AGP, Kotlin/Compose compiler nếu có, compileSdk, targetSdk, minSdk. | Wrapper và tệp build trong repository. |
| Android SDK | SDK Platform/API level, command-line tools, build tools theo yêu cầu, NDK/CMake nếu có. | Cấu hình dự án và bước chuẩn bị SDK. |
| iOS | Xcode, Swift toolchain, iOS SDK, iOS deployment target, phiên bản simulator dùng kiểm thử. | Thiết lập Xcode/project, tài liệu và runner macOS. |
| Phụ thuộc | Khai báo trực tiếp, phiên bản đã resolve, nguồn phân phối, hash/metadata kiểm tra nếu có. | Manifest, lockfile và cấu hình xác minh. |
| Đa nền tảng | Flutter/Dart; hoặc Node, npm/Yarn/pnpm, React Native; hoặc Kotlin Multiplatform. | File cấu hình dự án và lockfile tương ứng. |
| Phát hành | Build flavor/scheme, số phiên bản ứng dụng, mã build, ký ứng dụng và kênh phân phối. | Cấu hình build/CI và kho bí mật được quản lý. |

Không phải dự án nào cũng dùng toàn bộ hàng trong bảng. Ví dụ ứng dụng native thuần Kotlin/Swift không cần Node.js; dự án không có C/C++ có thể không cần NDK. Ghi **“không áp dụng”** khi đã xác nhận thay vì thêm công cụ không cần thiết.

### 2.2. Các tiêu chí của một bản mô tả phiên bản tốt

1. **Có giá trị cụ thể:** “JDK 17” hoặc phiên bản chính xác được nhóm duyệt có ý nghĩa hơn “Java mới”.
2. **Có nguồn sự thật duy nhất cho mỗi nhóm thông tin:** phiên bản Gradle lấy từ wrapper, dependency từ manifest/lockfile; tài liệu hướng dẫn đối chiếu các tệp này.
3. **Có quan hệ tương thích:** AGP phải hỗ trợ Gradle/JDK đang dùng; Kotlin/Compose plugin phải tương thích với build tool; Xcode phải phù hợp với SDK và framework.
4. **Có phạm vi:** máy phát triển, CI, debug và release có thể cần cấu hình khác nhau nhưng khác biệt phải được ghi rõ.
5. **Có cách xác minh:** lệnh in phiên bản, build sạch, unit test, kiểm thử chức năng trên thiết bị hoặc simulator.
6. **Có quy trình thay đổi:** ai đề xuất nâng cấp, ai duyệt, bằng chứng kiểm thử và cách quay về trạng thái trước đó.

Các mức tương thích chính thức có thể thay đổi theo từng phiên bản. Khi nâng công cụ, hãy đọc **release notes và compatibility matrix của chính nhà cung cấp** cho bộ phiên bản đang định áp dụng; không suy từ ví dụ trong tài liệu đào tạo thành tổ hợp luôn được hỗ trợ.

## 3. Android: quản lý từ JDK đến SDK và Gradle dependencies

Một chuỗi build Android điển hình:

```mermaid
flowchart TD
    A["Máy phát triển / CI"] --> B["JDK"]
    A --> C["Android SDK Platform / SDK tools"]
    B --> D["Gradle Wrapper"]
    D --> E["Android Gradle Plugin và Kotlin plugin"]
    C --> E
    E --> F["Cấu hình minSdk, targetSdk, compileSdk"]
    F --> G["Thư viện Gradle và SDK bên thứ ba"]
    G --> H["Build, test và đóng gói APK/AAB"]
```

Sơ đồ thể hiện **quan hệ cần kiểm soát**, không có nghĩa mọi công cụ chạy theo một chuỗi tuần tự như hình vẽ.

### 3.1. Gradle Wrapper: dùng Gradle của dự án

Tệp `gradle/wrapper/gradle-wrapper.properties` xác định bản phân phối Gradle mà wrapper tải. Cùng với script `gradlew` trên Unix/macOS và `gradlew.bat` trên Windows, nhóm có thể chạy bản Gradle của dự án thay vì phụ thuộc vào bản cài toàn máy.

```bash
# macOS/Linux: chạy trong thư mục gốc dự án Android
./gradlew --version
./gradlew help

# Trên Windows (PowerShell)
.\gradlew.bat --version
```

**Nên commit** tệp wrapper, scripts và các tệp cần thiết của wrapper do Gradle sinh ra. Khi cập nhật wrapper, lấy bản phân phối từ nguồn đáng tin cậy, kiểm tra checksum (có thể cấu hình `distributionSha256Sum` trong wrapper properties), rà soát thay đổi và chạy build/test. Không thay nội dung wrapper bằng tệp không rõ nguồn gốc.

Wrapper **chỉ cố định Gradle**. Nó không tự cố định JDK, Android SDK, AGP, Kotlin plugin hoặc thư viện tải từ repository.

### 3.2. Android Gradle Plugin, Kotlin và JDK phải khớp nhau

Một dự án Android có thể dùng cấu hình phiên bản tập trung qua **version catalog**:

```toml
# gradle/libs.versions.toml
# Các số dưới đây chỉ là ví dụ minh họa cấu trúc.
# Không dùng làm khuyến nghị phiên bản hiện hành nếu chưa kiểm tra tương thích.
[versions]
agp = "8.7.3"
kotlin = "2.0.21"

[plugins]
android-application = { id = "com.android.application", version.ref = "agp" }
kotlin-android = { id = "org.jetbrains.kotlin.android", version.ref = "kotlin" }
```

Khi nhóm muốn đổi AGP hoặc Kotlin, người review có thể nhận diện thay đổi ở chỗ tập trung. Tuy nhiên mỗi plugin, Compose compiler và thư viện vẫn cần kiểm tra yêu cầu tương thích riêng. Không nên giả định phiên bản AGP và Kotlin trong ví dụ luôn là lựa chọn phù hợp ở thời điểm triển khai.

Trong dự án thật, hãy kiểm tra ít nhất:

- AGP hỗ trợ bản Gradle nào và yêu cầu JDK tối thiểu/khuyến nghị nào?
- Kotlin plugin tương thích với AGP, Gradle, Compose (nếu dùng) và các thư viện áp dụng?
- Có thư viện native nào yêu cầu NDK/CMake hoặc ABI cụ thể?
- IDE và CI có cùng toolchain cho bản build phát hành không?

Lệnh chẩn đoán cơ bản:

```bash
java -version
./gradlew --version

# Liệt kê SDK Android đã cài (nếu sdkmanager có trong PATH)
sdkmanager --list_installed
```

Lệnh `java -version` cho biết Java mặc định của shell, trong khi Gradle có thể được cấu hình dùng một JDK khác thông qua IDE, `JAVA_HOME` hoặc thiết lập Gradle. Vì vậy cần đối chiếu **JVM thực sự chạy Gradle**, không chỉ nhìn bản Java toàn hệ thống.

### 3.3. Phân biệt compileSdk, minSdk và targetSdk

```kotlin
// Ví dụ trong build.gradle.kts; giá trị chỉ để minh họa ý nghĩa.
android {
    namespace = "com.example.stock"
    compileSdk = 35

    defaultConfig {
        applicationId = "com.example.stock"
        minSdk = 26
        targetSdk = 35
    }
}
```

| Thuộc tính | Vai trò | Sai lầm thường gặp |
| --- | --- | --- |
| **compileSdk** | Chọn Android SDK API để biên dịch mã Android; quyết định API nào compiler có thể thấy. | Tưởng tăng `compileSdk` có nghĩa ứng dụng chỉ chạy trên Android mới. |
| **minSdk** | Mức API Android thấp nhất mà ứng dụng tuyên bố hỗ trợ cài/chạy. | Gọi API mới hơn mà không kiểm tra phiên bản runtime hoặc giải pháp tương thích. |
| **targetSdk** | Mức API Android mà ứng dụng tuyên bố nhắm tới; ảnh hưởng những hành vi tương thích và yêu cầu chính sách nền tảng. | Tưởng thay đổi chỉ là tăng số mà không cần kiểm thử quyền, tác vụ nền, thông báo, lưu trữ. |

Nếu `minSdk = 26` và `compileSdk = 35`, dự án có thể dùng API ở mức 35 để biên dịch nhưng khi chạy trên thiết bị API 26, mã phải xử lý điều kiện khả dụng. Cần kiểm tra API runtime, dùng thư viện tương thích khi thích hợp và chạy thử trên mức thấp nhất được hỗ trợ. Mã build ví dụ không đảm bảo mọi API gọi đều hoạt động ở mọi thiết bị.

**Không quyết định targetSdk theo sở thích:** phiên bản target cần đáp ứng quy định hiện hành của kênh phát hành, và việc tăng target có thể thay đổi hành vi quyền truy cập, công việc nền, notification hoặc bảo mật. Quy định của cửa hàng ứng dụng thay đổi theo thời gian, phải xác minh trước mỗi kế hoạch phát hành.

### 3.4. Phiên bản thư viện và lockfile của Gradle

Khai báo cố định thư viện ở version catalog, `build.gradle(.kts)` hoặc cơ chế cấu hình phù hợp. Tránh phụ thuộc động như `1.+` hoặc `latest.release` trong ứng dụng cần build tái tạo được, vì kết quả resolve có thể đổi dù repository không thay đổi.

```toml
# Ví dụ cấu trúc catalog, không phải đề xuất version mới nhất
[versions]
core-ktx = "1.13.1"

[libraries]
androidx-core-ktx = { module = "androidx.core:core-ktx", version.ref = "core-ktx" }
```

Phiên bản **được khai báo trực tiếp** chưa mô tả hết dependency graph: thư viện thường kéo theo các thư viện gián tiếp và Gradle có quy tắc giải quyết xung đột. Có thể dùng **dependency locking** khi cần giữ tập phiên bản đã resolve ổn định; sau khi bật locking cho các cấu hình phù hợp, tạo/cập nhật lockfile bằng quy trình Gradle của dự án:

```bash
./gradlew dependencies

# Chỉ chạy sau khi dự án đã cấu hình dependency locking phù hợp.
./gradlew dependencies --write-locks
```

**Lưu ý:** hành vi ghi lockfile, phạm vi configuration và việc có lockfile hay không phụ thuộc cấu hình Gradle hiện tại. Lệnh `--write-locks` không thay cho việc chủ động bật locking. Sau khi tạo, review diff và commit lockfile áp dụng cho dự án. Với thư viện không đáng tin cậy, có thể tăng bảo vệ bằng **Gradle dependency verification** và metadata/hash xác minh; lockfile chủ yếu cố định **phiên bản đã chọn**, không tự bảo đảm nội dung tải xuống là an toàn.

### 3.5. Android SDK và máy ảo

Phiên bản Android Studio không thay thế việc xác định bộ Android SDK cụ thể. Một máy có thể cài đồng thời nhiều SDK Platform và image cho emulator. Hãy xác định:

- SDK Platform/API level cần cho build.
- Android SDK Command-line Tools và các package build cần thiết.
- NDK/CMake nếu module có C/C++ hoặc plugin native cần đến.
- API level, kiến trúc và loại image của emulator dùng trong kiểm thử.
- Thiết bị thật và bản OS để xác nhận camera, quyền truy cập, lưu trữ offline, tác vụ nền và hiệu năng.

Các đường dẫn riêng của mỗi máy như `local.properties` (thường chứa `sdk.dir`) không nên được dùng làm nguồn phiên bản chung hoặc commit khi chúng chứa đường dẫn cá nhân. CI phải cài SDK qua quy trình xác định, rồi chạy build từ repository.

## 4. iOS: Xcode, Swift toolchain và phụ thuộc

### 4.1. Xcode là một phần của hợp đồng build

Với ứng dụng iOS native, phiên bản Xcode quyết định nhiều thành phần: trình biên dịch và công cụ Swift/Clang, iOS SDK đi kèm, công cụ build, simulator runtime được hỗ trợ và hành vi ký/phát hành. Khác với một gói thư viện Swift, **iOS SDK thường gắn với bộ Xcode đang được chọn**.

Các lệnh kiểm tra trên **macOS đã cài Xcode**:

```bash
xcode-select -p
xcodebuild -version
xcodebuild -showsdks
swift --version
```

Nếu máy có nhiều Xcode, kiểm tra phiên bản nào đang được chọn bằng `xcode-select` hoặc cấu hình `DEVELOPER_DIR` trong CI. Không suy rằng chạy được lệnh `swift` là đã có đầy đủ iOS SDK và khả năng ký ứng dụng.

**Giới hạn máy chủ:** có thể phát triển/chạy nhiều phần Android trên Windows, Linux hoặc macOS, nhưng build iOS bằng Xcode cần môi trường **macOS tương thích**. Nếu đội dùng máy Windows, cần có máy Mac hoặc runner macOS cho build, simulator iOS và quy trình phát hành iOS.

### 4.2. Deployment target và SDK dùng để build

Trong cấu hình Xcode, **iOS Deployment Target** xác định phiên bản iOS thấp nhất mà ứng dụng tuyên bố hỗ trợ. SDK để biên dịch đến từ Xcode được chọn. Nhóm có thể biên dịch với SDK mới hơn nhưng vẫn đặt deployment target thấp hơn nếu API sử dụng có nhánh tương thích và toolchain hỗ trợ.

Ví dụ Swift kiểm tra tính khả dụng của API:

```swift
if #available(iOS 17, *) {
    // Dùng API yêu cầu iOS 17 trở lên.
} else {
    // Hành vi thay thế cho bản iOS vẫn được ứng dụng hỗ trợ.
}
```

Đây là **minh họa cú pháp kiểm tra availability**. Dự án thực tế phải kiểm tra API cụ thể, phương án thay thế và bản iOS tối thiểu. Tăng deployment target có thể khiến người dùng thiết bị cũ không cập nhật được ứng dụng; cần quyết định dựa trên dữ liệu người dùng, khả năng bảo trì và yêu cầu sản phẩm.

### 4.3. Swift Package Manager (SPM) và Package.resolved

Khi dùng SPM, dự án khai báo các package và điều kiện phiên bản; bộ giải phụ thuộc sẽ chọn một tập phiên bản cụ thể. Tệp `Package.resolved` ghi lại tập phiên bản/revision đã resolve để các thành viên và CI có thể dùng nhất quán.

Ví dụ khai báo trong `Package.swift` (minh họa một package; không khuyến nghị package cụ thể):

```swift
import PackageDescription

let package = Package(
    name: "StockDomain",
    platforms: [.iOS(.v16)],
    products: [.library(name: "StockDomain", targets: ["StockDomain"])],
    dependencies: [
        .package(url: "https://github.com/example/stock-client.git", exact: "1.4.2")
    ],
    targets: [
        .target(name: "StockDomain", dependencies: [
            .product(name: "StockClient", package: "stock-client")
        ])
    ]
)
```

Địa chỉ `github.com/example/stock-client.git` và tên gói trên chỉ là **giả định để mô tả cú pháp**, không phải một dependency thực để cài đặt. Dự án thật phải khai báo repository có thật và xác minh API/package name trước khi build.

Với ứng dụng dùng Xcode project/workspace, vị trí `Package.resolved` có thể khác nhau theo cách tổ chức dự án và phiên bản Xcode. Hãy xác định **tệp resolved thực sự được Xcode sử dụng**, đưa nó vào quản lý phiên bản của ứng dụng theo quy ước nhóm, review thay đổi khi cập nhật dependency và bảo đảm CI không vô tình bỏ qua nó. Các thư viện độc lập được phát hành cho nhiều người dùng có thể chọn chính sách pin khác ứng dụng vì cần kiểm thử các dải phiên bản hỗ trợ.

### 4.4. CocoaPods, Podfile.lock và công cụ Ruby

Một số ứng dụng iOS hoặc plugin đa nền tảng dùng CocoaPods. Hai tệp quan trọng:

- `Podfile`: mô tả các pod, nguồn và ràng buộc phiên bản.
- `Podfile.lock`: ghi phiên bản pod đã resolve và thông tin liên quan; ứng dụng nên commit để nhóm/CI dùng thống nhất.

Quy trình minh họa cho dự án đã thiết lập CocoaPods:

```bash
# Nếu nhóm đã khóa phiên bản công cụ bằng Gemfile/Gemfile.lock
bundle exec pod install

# Build ứng dụng sử dụng workspace được CocoaPods tạo/cập nhật
xcodebuild -workspace StockApp.xcworkspace -scheme StockApp -showBuildSettings
```

Tên `StockApp` và workspace chỉ là ví dụ. `bundle exec pod install` cần có Ruby/Bundler, `Gemfile` và các gem đã cài theo quy trình dự án. Dùng `bundle exec` giúp đội chạy cùng phiên bản CocoaPods đã khóa thay vì phụ thuộc vào bản pod cài toàn hệ thống.

**Phân biệt cài đặt và nâng cấp:** `pod install` chủ yếu sử dụng khóa hiện có khi có thể, còn `pod update` có thể làm thay đổi tập phiên bản đã resolve. Không chạy cập nhật hàng loạt chỉ để xử lý một lỗi build nếu chưa xác định nguyên nhân. Nếu dự án dùng Swift Package Manager thay cho CocoaPods, không cần tạo thêm Podfile chỉ vì đây là một lựa chọn phổ biến.

### 4.5. Ký ứng dụng và tái tạo bản phát hành

Chứng chỉ ký, provisioning profile, quyền phát hành và cấu hình Apple Developer phải khớp với ứng dụng, thiết bị/kênh và môi trường CI. Tuy nhiên **không commit private key, token truy cập, mật khẩu hoặc tệp chứa bí mật** vào repository.

Tạo bản build từ cùng mã nguồn và bộ phụ thuộc giúp tăng tính tái lập; nhưng binary cuối cùng không nhất thiết trùng từng byte do chữ ký, thời điểm tạo, metadata hoặc môi trường build. Hãy phân biệt:

- **Tái tạo về mặt chức năng:** mã, thư viện, compiler và cấu hình được xác định; build và kiểm thử cho kết quả tương đương.
- **Tái tạo từng byte:** artifact tạo ra hoàn toàn giống nhau ở mức byte; đây là mục tiêu nghiêm ngặt hơn, đòi hỏi kiểm soát thêm nhiều yếu tố.

Đối với phần lớn dự án, ưu tiên đầu tiên là build được từ clean checkout, có cùng dependency graph, vượt kiểm thử và truy vết được nguồn gốc artifact.

## 5. Khi chọn giải pháp đa nền tảng

Đa nền tảng giảm mã nghiệp vụ hoặc giao diện trùng lặp, nhưng **không xóa các chuỗi công cụ Android/iOS**. Một dự án Flutter hoặc React Native có thể đồng thời yêu cầu phiên bản framework chung, Android Gradle/SDK và Xcode/CocoaPods/SPM.

### 5.1. Flutter: khóa Flutter SDK, Dart và plugin

Các thành phần cần theo dõi:

- **Flutter SDK**, gồm phiên bản/channel hoặc revision được nhóm chọn; Flutter cung cấp phiên bản Dart tương ứng.
- `pubspec.yaml`: khai báo direct dependencies và ràng buộc phiên bản.
- `pubspec.lock`: tập package đã resolve; **nên commit cho ứng dụng**, để CI và thành viên sử dụng nhất quán.
- **Android/iOS project** sinh ra hoặc nằm trong ứng dụng: Gradle/AGP/JDK, SDK Android, Xcode, CocoaPods/Swift Package nếu được tích hợp.
- Plugin có native code: phải kiểm tra yêu cầu minSdk/deployment target, SDK gốc và sự tương thích với Flutter đang dùng.

Ví dụ kiểm tra:

```bash
flutter --version
dart --version
flutter doctor -v
flutter pub get
flutter pub deps
```

Đội có thể dùng công cụ quản lý phiên bản Flutter theo dự án như **FVM**, hoặc một cơ chế được tổ chức chấp nhận, để mỗi máy chạy đúng SDK đã chọn. Nếu dùng FVM, cần ghi cấu hình version của dự án và hướng dẫn chạy lệnh qua trình quản lý đó; không giả định mọi người đang dùng SDK Flutter toàn máy.

Sau khi đổi plugin camera hoặc database, kiểm thử **quyền truy cập, vòng đời, offline và các chức năng native** trên cả Android/iOS. Một thay đổi nhỏ ở Dart có thể làm thay đổi cấu hình native hoặc các dependency bắc cầu.

### 5.2. React Native: Node và JavaScript chỉ là một lớp

Một dự án React Native thường cần:

- Phiên bản **Node.js** và package manager (npm/Yarn/pnpm) được thống nhất; có thể khai báo qua `.nvmrc`, `.node-version`, `engines` và trường `packageManager` trong `package.json` khi phù hợp.
- **Một lockfile nhất quán** với package manager đang dùng: `package-lock.json`, `yarn.lock` hoặc `pnpm-lock.yaml`. Không tùy tiện trộn công cụ làm ghi lại lockfile.
- Phiên bản **React Native**, React và các native modules phải tương thích.
- Gradle/AGP/Kotlin/JDK/Android SDK cho Android và Xcode/CocoaPods hoặc SPM cho iOS.

Ví dụ npm:

```bash
node --version
npm --version

# Cài đúng cây phụ thuộc từ package-lock.json
npm ci
```

`npm ci` dành cho dự án dùng **npm và package-lock.json hợp lệ**, yêu cầu manifest và lockfile khớp nhau; lệnh có thể thất bại nếu lệch, và đó là tín hiệu cần xử lý chứ không nên tự động xóa lockfile. Với Yarn/pnpm, dùng chế độ cài đặt bất biến/frozen lockfile tương ứng theo phiên bản package manager của dự án.

Nếu package JavaScript được nâng nhưng native module Android/iOS chưa tương thích, ứng dụng có thể cài JS package thành công nhưng vẫn không build được hoặc lỗi khi chạy. Vì vậy một PR nâng React Native cần CI và thử nghiệm trên **hai nền tảng**.

### 5.3. Kotlin Multiplatform và các mô hình chia sẻ một phần

Với Kotlin Multiplatform, cần quản lý phiên bản Kotlin và plugin Multiplatform, Gradle, JDK cho phần Android, Xcode và các toolchain Apple cho phần iOS, cùng thư viện đa nền tảng. Nếu dùng Compose Multiplatform hoặc thư viện native khác, bổ sung các điều kiện tương thích tương ứng.

Không suy rằng toàn bộ ứng dụng dùng một công cụ duy nhất vì có mã dùng chung. Bộ thư viện Kotlin/Native và SDK Apple được biên dịch/đóng gói trong ngữ cảnh khác với phần JVM/ART. Khi quyết định dùng chung phần nào, cần đưa **chi phí quản lý phiên bản bridge/plugin/SDK gốc** vào đánh giá công nghệ.

## 6. Phiên bản khai báo, phiên bản đã resolve và nguồn tải

Một dependency có thể trải qua nhiều bước:

```mermaid
flowchart LR
    A["Khai báo dependency trong manifest"] --> B["Ràng buộc và quy tắc giải phiên bản"]
    B --> C["Phiên bản chính xác được resolve"]
    C --> D["Lockfile / metadata xác minh"]
    C --> E["Tải artifact từ registry hoặc repository"]
    E --> F["Biên dịch, liên kết và đóng gói"]
```

Sự khác nhau giữa khai báo và kết quả thực tế rất quan trọng:

| Cơ chế | Mục tiêu | Không tự bảo đảm |
| --- | --- | --- |
| **Pinned version trực tiếp** | Giảm thay đổi ở dependency được khai báo. | Toàn bộ thư viện gián tiếp đều bất biến nếu hệ thống còn giải phiên bản động. |
| **Lockfile** | Ghi tập phiên bản/revision đã resolve. | Mọi artifact được phân phối đều đáng tin cậy hoặc không bị sửa đổi. |
| **Checksum / xác minh metadata** | Kiểm tra tính toàn vẹn của artifact tải về theo chính sách. | Mã nguồn của artifact không có lỗ hổng bảo mật hoặc đã được review. |
| **Version catalog / tập trung khai báo** | Giảm phân tán cấu hình, giúp review và nâng cấp. | Tự động đảm bảo các phiên bản luôn tương thích. |
| **Wrapper / version manager** | Dùng cùng bản công cụ được nhóm chọn. | Toàn bộ SDK, hệ điều hành và signing environment cũng giống nhau. |
| **CI build sạch** | Chứng minh dự án có thể cài và build trong môi trường có kiểm soát. | Mọi hành vi runtime trên thiết bị thực tế đều chính xác. |

**Quy tắc repo:** chọn một cơ chế chính để quản lý mỗi lớp phiên bản, tránh hai nơi cùng khai báo mà không kiểm tra đồng bộ. Ví dụ nếu dự án sử dụng version catalog, không tạo thêm một tệp “danh sách dependency chuẩn” độc lập rồi để tệp đó trở nên lỗi thời.

### 6.1. Dải phiên bản và semantic versioning

Một số package dùng **semantic versioning** với định dạng major.minor.patch; thay đổi major thường thể hiện khả năng phá vỡ tương thích theo chính sách của nhà cung cấp. Nhưng không thể coi mọi package tuân thủ SemVer hoàn hảo, và vẫn có thể có lỗi hoặc thay đổi hành vi trong bản minor/patch.

Chẳng hạn ký hiệu:

- `1.4.2`: một phiên bản cụ thể.
- `>=1.4.0 <2.0.0`: dải điều kiện, cách ghi cụ thể phụ thuộc hệ sinh thái.
- `^1.4.2`: phạm vi tương thích theo quy tắc của package manager tương ứng; **không áp dụng giống nhau cho mọi hệ sinh thái**, đặc biệt với major version 0.

Đối với ứng dụng phát hành, có thể khai báo dải hợp lý nhưng dùng lockfile để ổn định **bản build thực tế**. Khi kiểm thử tương thích thư viện được phát hành cho bên thứ ba, yêu cầu hỗ trợ nhiều phiên bản có thể làm chính sách khác so với ứng dụng đơn lẻ.

### 6.2. Không giải quyết lỗi build bằng cách xóa khóa phụ thuộc

Một hướng xử lý hấp tấp thường gặp là xóa lockfile, xóa cache, cập nhật tất cả rồi thử lại. Cách này có thể làm lỗi ban đầu biến mất nhưng đổi cả dependency graph, khiến khó biết thành phần nào gây ra sự cố hoặc làm phát sinh lỗi mới.

Quy trình chẩn đoán có bằng chứng:

1. Ghi **thông báo lỗi đầu tiên có ý nghĩa** và lệnh gây lỗi.
2. So sánh phiên bản toolchain thực tế với hợp đồng dự án.
3. Xác định thành phần thay đổi gần nhất: wrapper, SDK, lockfile, plugin hay chính mã nguồn.
4. Xem dependency graph và nguyên nhân chọn phiên bản khi cần.
5. Cập nhật **đúng thành phần liên quan**, ghi nhận diff manifest/lockfile.
6. Chạy lại build/test và kịch bản runtime chịu ảnh hưởng.

Xóa cache là công cụ chẩn đoán hợp lệ khi có bằng chứng cache hỏng hoặc trạng thái local không nhất quán, nhưng không nên là giải pháp mặc định cho mọi lỗi tương thích phiên bản.

## 7. Onboarding và CI: biến hợp đồng thành phép kiểm tra

### 7.1. Một quy trình nhập dự án có thể lặp lại

Người mới nhận dự án cần:

1. Đọc phiên bản hệ điều hành host và các công cụ dự án yêu cầu.
2. Chọn JDK và Gradle thông qua wrapper; cài SDK Android Platform/API cần thiết.
3. Trên macOS, chọn Xcode tương thích và chấp nhận các bước thiết lập cần thiết trước khi build iOS.
4. Cài dependency từ lockfile; không tự động nâng chúng trong lần setup đầu.
5. Kiểm tra SDK native, quyền, thiết bị/simulator tham chiếu cho chức năng bắt buộc.
6. Chạy build, test và một luồng sử dụng đại diện trước khi bắt đầu thay đổi mã.

Thông tin nội bộ có thể viết thành checklist trong tài liệu dự án, nhưng **nguồn phiên bản thực thi** vẫn nên lấy từ wrapper, manifest, lockfile và cấu hình CI. Tài liệu giải thích cách dùng các nguồn đó và ghi quyết định cần lý do.

### 7.2. Một pipeline CI phù hợp

```mermaid
flowchart TD
    A["Checkout commit"] --> B["Chọn runner và toolchain theo dự án"]
    B --> C["Cài SDK / phụ thuộc từ nguồn tin cậy"]
    C --> D["Kiểm tra manifest + lockfile"]
    D --> E["Build Android và chạy test"]
    D --> F["Build iOS trên runner macOS và chạy test"]
    E --> G["Tập hợp báo cáo, artifact và metadata"]
    F --> G
    G --> H["Kiểm thử thiết bị / phát hành có kiểm soát"]
```

Trên Android, có thể chạy các tác vụ Gradle xác định rõ biến thể và module, chẳng hạn:

```bash
./gradlew :app:assembleDebug :app:testDebugUnitTest
```

Tên `app` và các task trên chỉ đúng nếu dự án có module/variant tương ứng. Với iOS, CI phải xác định Xcode, workspace/project, scheme, configuration, simulator hoặc destination và cơ chế ký nếu archive:

```bash
xcodebuild -version
xcodebuild -workspace StockApp.xcworkspace \
  -scheme StockApp \
  -configuration Debug \
  -destination 'platform=iOS Simulator,name=iPhone 16' \
  build
```

Tên workspace, scheme và simulator **chỉ là ví dụ**: runner cần có đúng simulator runtime/thiết bị tương ứng. Có thể thay bằng destination ID hoặc tên thiết bị thực sự đã cài. Xcode và các simulator thay đổi theo máy; vì vậy tài liệu build phải nêu rõ cách chọn destination thay vì giả định một model luôn tồn tại.

CI nên báo rõ phiên bản compiler/SDK, commit SHA, các lockfile liên quan, cấu hình build, kết quả kiểm thử và định danh artifact. Tránh đưa token, chứng chỉ hoặc mật khẩu vào log.

### 7.3. Môi trường có kiểm soát không đồng nghĩa cứng nhắc mãi mãi

Pin phiên bản giúp **ổn định ngắn hạn** nhưng để quá lâu có thể gây lỗi bảo mật, thiếu khả năng hỗ trợ OS mới hoặc vi phạm yêu cầu kênh phát hành. Hợp đồng môi trường cần đi kèm **lịch xem xét nâng cấp** và trách nhiệm duy trì.

Một số phần có thể kiểm soát tốt bằng file trong repository (Gradle wrapper, package manager, lockfile). Những phần khác phụ thuộc host (Xcode, Android SDK, signing, simulator runtime). Với nhóm lớn, cân nhắc runner image được quản lý, script cài đặt, máy build được chuẩn hóa và bản ghi phiên bản theo mỗi bản phát hành.

## 8. Quy trình nâng cấp công cụ, SDK và phụ thuộc

Không nên nâng mọi tầng cùng một lúc nếu không có nhu cầu rõ ràng: quá nhiều thay đổi làm khó quy nguyên nhân khi build hoặc kiểm thử thất bại.

### 8.1. Quy trình đề xuất

| Bước | Hành động | Bằng chứng cần có |
| --- | --- | --- |
| 1. Xác định động cơ | Cần tính năng mới, vá bảo mật, hỗ trợ OS mới, chính sách phát hành hay nâng hiệu năng? | Ticket hoặc ADR ngắn ghi mục tiêu. |
| 2. Kiểm tra tương thích | Xem release notes, compatibility matrix, các API bị bỏ và bản SDK tối thiểu. | Danh sách ràng buộc giữa JDK/Gradle/AGP/Kotlin hoặc Xcode/Swift/SPM. |
| 3. Chọn phạm vi cập nhật | Chỉ nâng những thành phần cần thiết và các phiên bản phụ thuộc phải đi cùng. | Diff dự kiến của wrapper, manifest, lockfile, cấu hình CI. |
| 4. Chạy kiểm thử tự động | Build sạch, unit tests, UI/integration tests có liên quan. | Log CI trên Android/iOS. |
| 5. Kiểm thử thực tế | Quyền truy cập, tác vụ nền, vòng đời, cơ sở dữ liệu offline, camera, crash/performance. | Ma trận thiết bị, OS và kết quả pass/fail. |
| 6. Review và phát hành | Kiểm tra bảo mật, changelog, ảnh hưởng kênh phân phối và rollback. | PR được duyệt, bản ghi version và artifact. |
| 7. Theo dõi sau phát hành | Crash, ANR, lỗi API/SDK và chỉ số lỗi đồng bộ. | Báo cáo vận hành và kế hoạch xử lý nếu phát sinh hồi quy. |

**Cách quay lại:** nếu nâng cấp gây lỗi nghiêm trọng, dùng commit/nhánh chứa phiên bản wrapper/manifest/lockfile đã được kiểm thử; build lại trong môi trường còn hỗ trợ toolchain cũ. Chỉ quay về lockfile mà không quay về công cụ liên quan có thể không đủ.

### 8.2. Trường hợp thay đổi target SDK hoặc Xcode

Khi tăng **targetSdk** Android, cần kiểm tra hành vi theo phiên bản target, ví dụ quyền thông báo, quyền truy cập file/media, vị trí, camera và giới hạn công việc nền theo API/policy áp dụng. Khi đổi **Xcode** hoặc iOS SDK, kiểm tra cảnh báo compiler, hành vi API, quyền riêng tư, cấu hình ký, simulator và yêu cầu phát hành tương ứng.

Không khẳng định một tính năng cụ thể thay đổi tại “phiên bản mới nhất” nếu chưa xem tài liệu thời điểm nâng cấp. Chính sách Google Play/App Store và bộ công cụ cập nhật thường xuyên; các con số trong ví dụ học tập không thay cho kiểm tra nguồn chính thức.

### 8.3. Đừng quên dữ liệu đã tồn tại trên máy người dùng

Đổi phiên bản thư viện lưu trữ offline hoặc ORM có thể yêu cầu **migration schema**. Khi nâng crypto/networking SDK, cần kiểm tra hợp đồng máy chủ, dữ liệu cũ và cơ chế phát lại thao tác. Việc build thành công chưa chứng minh ứng dụng nâng cấp trên thiết bị đang có dữ liệu thật hoạt động đúng.

Thử nghiệm tối thiểu nên gồm:

- Cài mới trên thiết bị được hỗ trợ.
- Nâng từ phiên bản ứng dụng đang phát hành, với dữ liệu cục bộ và hàng đợi chưa đồng bộ.
- Chuyển nền/mở lại, tắt/mở mạng và cấp/thu hồi quyền trong luồng quan trọng.
- Kiểm tra dữ liệu cũ không mất, không nhân đôi hoặc bị ghi sai khi thư viện thay đổi.

## 9. Ví dụ tình huống: hai máy build ra kết quả khác nhau

**Bối cảnh giả định:** nhóm đang phát triển ứng dụng quản lý giao hàng trên Android và iOS. Một lập trình viên mới tải mã nguồn và chạy thành công trên máy Android. Trên CI, bản build Android lỗi do plugin Kotlin không tương thích với Gradle đang được cài. Phía iOS, một thành viên tự nâng Xcode và chạy cập nhật package; máy của người khác vẫn dùng bộ resolved cũ. Nhóm muốn phát hành tính năng chụp ảnh xác nhận giao hàng và đồng bộ phiếu offline.

### 9.1. Điều tra

| Triệu chứng | Câu hỏi đầu tiên | Hướng xác minh |
| --- | --- | --- |
| Build Android chỉ lỗi trên CI | CI có chạy `./gradlew` của dự án không, đang dùng JDK nào? | In Gradle/JVM version và so sánh wrapper, AGP, Kotlin plugin với ma trận tương thích. |
| Android máy cá nhân thành công nhưng không có SDK trên runner | Runner có Android SDK Platform/API level phù hợp `compileSdk` không? | Kiểm tra SDK package đã cài và log setup SDK. |
| iOS đổi package sau khi chạy cập nhật | `Package.resolved`, manifest và Xcode được chọn khác nhau không? | Review diff lockfile và output `xcodebuild -version`. |
| Plugin camera biên dịch nhưng runtime lỗi | Native SDK/plugin có hỗ trợ các bản OS và quyền ứng dụng hiện tại không? | Thử quyền camera, đóng/mở màn hình, chuyển nền trên thiết bị thật. |
| Dữ liệu offline lỗi sau nâng thư viện database | Schema migration có được chạy trên dữ liệu phiên bản cũ không? | Nâng ứng dụng với database mẫu từ bản phát hành hiện tại. |

### 9.2. Quyết định đề xuất

Nhóm nên:

1. Đưa Gradle về **wrapper của repository**, chọn một tập AGP/Kotlin/JDK được xác minh tương thích và cập nhật cấu hình CI tương ứng.
2. Cố định Android SDK Platform cần thiết; phân biệt rõ `compileSdk`, `minSdk` và `targetSdk`.
3. Thống nhất Xcode được dùng cho bản build iOS hiện tại; giữ `Package.resolved` và mọi lockfile được dự án dùng dưới quản lý phiên bản.
4. Chỉ nâng plugin camera/database khi đã có test trên cả hai OS; đặc biệt thử quyền truy cập, migration và lưu phiếu offline.
5. Chạy clean checkout + build/test trên CI, ghi bộ phiên bản và commit SHA để mọi người tái hiện được.

**Lưu ý:** đây là tình huống giả định. Chỉ quyết định phiên bản số cụ thể sau khi có mã nguồn, yêu cầu thiết bị và ma trận tương thích thật; không thể giải lỗi “không tương thích” bằng cách đoán một bản mới bất kỳ.

## 10. Bài tập thực hành

Một đội xây dựng ứng dụng đặt lịch trên Android và iOS bằng Flutter. Đội có bốn người làm trên Windows và hai người làm trên Mac. Khi một người chạy `flutter pub get`, `pubspec.lock` thay đổi; một lập trình viên iOS báo lỗi khi cài CocoaPods; người khác chạy Android với một SDK Platform mới nhưng CI chưa cài. Bản phát hành sắp tới cần hỗ trợ người dùng nâng cấp từ bản đang có dữ liệu offline.

Hãy thực hiện:

1. **Lập bảng hợp đồng phiên bản** tối thiểu cho Flutter/Dart, Android (JDK/Gradle/AGP/Kotlin/SDK) và iOS (Xcode/SDK/SPM hoặc CocoaPods), ghi nguồn sự thật của mỗi giá trị.
2. **Phân loại ít nhất sáu loại tệp** thành “nên quản lý trong repository”, “không nên commit vì phụ thuộc máy hoặc chứa bí mật”, hoặc “tùy cấu hình dự án”; giải thích lý do.
3. **Thiết kế quy trình onboarding** để một thành viên dùng Windows build Android và một thành viên dùng Mac build iOS nhất quán với CI.
4. **Đề xuất kế hoạch nâng phiên bản Flutter và một plugin database**, gồm bước kiểm tra tính tương thích, lockfile, migration offline, test và rollback.
5. **Chỉ ra ba bằng chứng** giúp phân biệt lỗi do công cụ build, SDK thiếu, hay thư viện phụ thuộc đã đổi phiên bản.

### Gợi ý tự đối chiếu

- `pubspec.lock`, Gradle wrapper và các lockfile ứng dụng thực sự dùng thường nên được review/commit; `local.properties` có đường dẫn SDK cá nhân và khóa ký riêng không nên commit.
- Máy Windows có thể phát triển và build Android; iOS cần Mac/Xcode hoặc runner macOS tương thích.
- Flutter/Dart được ghim theo dự án, nhưng Android SDK và Xcode phải được xác định riêng; mọi plugin native cần kiểm tra trên cả hai OS.
- CI cần cài SDK đúng, resolve dependency từ lockfile, build/test và lưu metadata của phiên bản.
- Migration dữ liệu đã có và tác vụ đồng bộ offline phải được kiểm thử bằng kịch bản nâng cấp từ bản phát hành thật.

## 11. Checklist quản lý môi trường phát triển

- [ ] Dự án xác định hệ điều hành host và các chuỗi công cụ cần cho Android/iOS.
- [ ] Android có Gradle wrapper; JDK, AGP, Kotlin plugin và compileSdk/minSdk/targetSdk được khai báo, kiểm chứng tương thích.
- [ ] Android SDK Platform, command-line tools và NDK/CMake nếu cần được cài bằng quy trình có thể lặp.
- [ ] iOS có Xcode/Swift toolchain và deployment target thống nhất; runner macOS đủ điều kiện build.
- [ ] Manifest và lockfile phụ thuộc được review; không dùng phiên bản động tùy tiện cho bản phát hành.
- [ ] Nếu dùng CocoaPods/SPM, nhóm quản lý `Podfile.lock`/`Package.resolved` theo cấu hình dự án.
- [ ] Nếu dùng Flutter/React Native/Kotlin Multiplatform, toolchain chung và hai phần build native đều được xét đến.
- [ ] CI dùng phiên bản theo dự án, có build/test sạch và lưu metadata truy vết artifact.
- [ ] Không commit token, private key, mật khẩu ký hoặc đường dẫn cá nhân không cần chia sẻ.
- [ ] Có quy trình nâng cấp dựa trên compatibility matrix, review diff, kiểm thử native/offline và rollback.
- [ ] Lần nâng cấp vẫn hoạt động với dữ liệu offline đã lưu trên máy người dùng.

**Ghi nhớ:** khả năng tái tạo bản build không xuất hiện chỉ nhờ “khóa một thư viện”. Nó đòi hỏi kiểm soát **cả công cụ biên dịch, SDK nền tảng, dependency graph, môi trường chạy build và quy trình nâng cấp**. Khi mọi thay đổi phiên bản đều có lý do, bằng chứng kiểm thử và cách khôi phục, đội sẽ giảm được những lỗi “chỉ xảy ra trên máy của bạn” và phát hành Android/iOS đáng tin cậy hơn.
