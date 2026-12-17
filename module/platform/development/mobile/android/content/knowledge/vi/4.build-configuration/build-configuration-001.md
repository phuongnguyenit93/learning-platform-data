# Phân biệt Gradle, Gradle Wrapper và Android Gradle Plugin

Trong một dự án Android viết bằng Kotlin và Jetpack Compose, Android Studio có thể hiển thị nút **Run** hoặc **Build**, nhưng công việc biên dịch, xử lý tài nguyên, kiểm thử và đóng gói ứng dụng được điều phối bởi hệ thống bản dựng. Ba tên dễ gây nhầm lẫn là **Gradle**, **Gradle Wrapper** và **Android Gradle Plugin (AGP)**.

Ba thành phần này liên quan chặt chẽ nhưng đảm nhận **ba trách nhiệm khác nhau**: Gradle là công cụ điều phối bản dựng, Gradle Wrapper quyết định và khởi chạy bản Gradle dành cho dự án, còn AGP bổ sung hiểu biết và tác vụ dành riêng cho Android. Nắm được sự phân biệt này giúp bạn chỉnh sửa cấu hình đúng nơi, đọc lỗi đồng bộ Gradle chính xác và giữ bản dựng nhất quán giữa máy cá nhân với máy CI.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích Gradle, Gradle Wrapper và AGP bằng một câu cho mỗi thành phần, kèm ví dụ cụ thể.
- Xác định tệp hoặc câu lệnh nào thuộc trách nhiệm của từng thành phần trong dự án Android.
- Mô tả luồng từ câu lệnh `./gradlew :app:assembleDebug` đến khi sinh APK.
- Phân biệt **phiên bản Gradle** với **phiên bản AGP**, cùng các phiên bản Kotlin, JDK và Android SDK liên quan.
- Chạy một vài lệnh Gradle Wrapper, nhận diện cấu hình plugin và xử lý các lỗi sai phiên bản thường gặp.
- Giải thích vì sao dự án Jetpack Compose, ViewModel, Room và WorkManager vẫn cần cả cơ chế bản dựng chung và plugin Android.

**Bối cảnh:** Bạn có dự án Android đầu tiên được mở trong Android Studio, dùng Kotlin/Compose, có module ứng dụng thường được đặt tên `app`. Các đường dẫn và mã minh họa dùng **Gradle Kotlin DSL** (đuôi `.gradle.kts`). Nếu dự án dùng Groovy DSL (đuôi `.gradle`), cú pháp sẽ khác nhưng vai trò của ba thành phần không thay đổi.

## 2. Nhìn nhanh: ba thành phần làm gì?

| Thành phần | Bản chất | Nhiệm vụ chính | Dấu hiệu thường gặp |
| --- | --- | --- | --- |
| **Gradle** | Công cụ tự động hóa bản dựng, hỗ trợ nhiều loại dự án, không chỉ Android. | Đọc cấu hình build, xây dựng đồ thị tác vụ, giải quyết dependency, thực hiện biên dịch/kiểm thử/đóng gói thông qua task và plugin. | Các task như `help`, `tasks`, `:app:assembleDebug`; các tệp `settings.gradle.kts` và `build.gradle.kts`. |
| **Gradle Wrapper** | Bộ script và tệp hỗ trợ đi kèm **mỗi repository** để khởi chạy một phiên bản Gradle đã định. | Tìm hoặc tải Gradle distribution được cấu hình rồi dùng nó để chạy lệnh. | `gradlew`, `gradlew.bat`, `gradle/wrapper/gradle-wrapper.jar`, `gradle/wrapper/gradle-wrapper.properties`. |
| **Android Gradle Plugin (AGP)** | Plugin của hệ sinh thái Android chạy **bên trong Gradle**. | Cung cấp mô hình module Android, build variants, xử lý manifest/resources, đóng gói APK/AAB, tích hợp SDK, tạo task Android. | Plugin id `com.android.application`, `com.android.library` và khối `android { ... }`. |

Cách ghi nhớ:

- **Gradle** trả lời: “Công cụ nào tổ chức và thực thi quá trình build?”
- **Wrapper** trả lời: “Dự án này phải dùng bản Gradle nào và khởi động nó thế nào?”
- **AGP** trả lời: “Gradle phải hiểu và thực hiện bản dựng **Android** như thế nào?”

**Gradle không phải AGP.** Bạn có thể dùng Gradle cho dự án Java, Kotlin/JVM hoặc công cụ khác mà không cần AGP. Ngược lại, AGP cần chạy trong một phiên bản Gradle tương thích. **Wrapper cũng không phải một công cụ build thứ hai**; nó chỉ là cửa vào để chạy Gradle đã được dự án lựa chọn.

### 2.1. Sơ đồ quan hệ

```mermaid
flowchart TD
    A["Lập trình viên / Android Studio / CI"] --> B["gradlew hoặc gradlew.bat"]
    B --> C["Gradle Wrapper"]
    C --> D["Gradle distribution theo distributionUrl"]
    D --> E["Đọc settings và build scripts"]
    E --> F["Nạp Android Gradle Plugin"]
    E --> G["Nạp các plugin Kotlin / Compose phù hợp"]
    F --> H["Tạo các tác vụ Android"]
    G --> H
    H --> I["Biên dịch mã và tài nguyên, kiểm thử, đóng gói"]
    I --> J["APK / AAB / báo cáo"]
```

Mũi tên từ “Gradle” sang “AGP” thể hiện rằng **Gradle nạp và vận hành plugin**. Plugin đóng góp logic Android; phần thực thi, điều phối task, dependency resolution, cache và nhiều khả năng khác thuộc môi trường Gradle.

## 3. Gradle: bộ máy bản dựng tổng quát

Gradle cung cấp cơ chế khai báo và chạy các **task**. Một task có thể phụ thuộc task khác. Khi chạy một nhiệm vụ cấp cao, Gradle xác định những công việc cần thực hiện và thứ tự phụ thuộc giữa chúng.

Ví dụ, lệnh:

```bash
./gradlew :app:assembleDebug
```

yêu cầu thực thi task `assembleDebug` thuộc project/module `app`. Gradle xây dựng đồ thị task và sử dụng các task do plugin Android cùng plugin liên quan cung cấp để tạo bản APK debug. Tên và tập task cụ thể phụ thuộc các plugin, module và phiên bản dự án.

Gradle cũng đảm nhiệm nhiều công việc tổng quát:

1. **Đọc cấu hình:** project nào tồn tại, plugin nào được dùng, dependency nằm ở đâu.
2. **Giải quyết dependency:** tìm các thư viện, plugin, metadata và artifact từ những repository được khai báo.
3. **Điều phối task:** chạy những task cần thiết theo quan hệ phụ thuộc.
4. **Tối ưu build:** hỗ trợ incremental build, build cache, cấu hình và cơ chế daemon theo khả năng, cài đặt của dự án.
5. **Phục vụ automation:** cùng một hệ thống lệnh có thể dùng trong terminal của lập trình viên và trong CI.

Gradle có thể hoạt động bên ngoài Android Studio. Android Studio là IDE có khả năng gọi Gradle, hiển thị kết quả Sync/Build/Run và hỗ trợ giao diện cấu hình Android.

**Phân biệt hai thao tác hay gặp:**

- **Gradle Sync:** IDE nhập mô hình dự án, plugin, dependency và cấu hình bản dựng để hiểu dự án; quá trình này có thể tải dependency và phát hiện lỗi cấu hình. Sync không tương đương với việc đã tạo APK thành công.
- **Build task:** ví dụ `:app:assembleDebug`, thực thi những công đoạn cần thiết để tạo artifact. Build có thể chạy từ Android Studio hoặc terminal.

Việc một project “Sync thành công” không bảo đảm ứng dụng có thể biên dịch, chạy hoặc phát hành. Cần kiểm tra riêng task phù hợp với mục tiêu.

## 4. Gradle Wrapper: giữ phiên bản Gradle của dự án

Gradle Wrapper là tập hợp tệp nằm trong repository. Hai máy tính có thể chưa cài Gradle toàn cục nhưng vẫn chạy đúng phiên bản Gradle của một dự án nếu có Wrapper, Java/JDK phù hợp và quyền truy cập distribution cần thiết.

Cấu trúc quen thuộc:

```text
MyAndroidProject/
├── gradlew
├── gradlew.bat
├── gradle/
│   └── wrapper/
│       ├── gradle-wrapper.jar
│       └── gradle-wrapper.properties
├── settings.gradle.kts
├── build.gradle.kts
└── app/
    └── build.gradle.kts
```

Vai trò của từng tệp Wrapper:

| Tệp | Tác dụng |
| --- | --- |
| `gradlew` | Script khởi chạy Wrapper trên macOS/Linux. |
| `gradlew.bat` | Script khởi chạy Wrapper trên Windows. |
| `gradle/wrapper/gradle-wrapper.jar` | Mã Java thực hiện logic khởi chạy Wrapper. |
| `gradle/wrapper/gradle-wrapper.properties` | Khai báo đường dẫn/URL distribution của phiên bản Gradle và một số tùy chọn tải/xác minh. |

Ví dụ **minh họa** của `gradle/wrapper/gradle-wrapper.properties`, lược bỏ các trường khác:

```properties
distributionUrl=https\://services.gradle.org/distributions/gradle-8.13-bin.zip
```

Điều đó có nghĩa **Wrapper nhắm đến Gradle 8.13** trong ví dụ. Nó **không cho biết** dự án đang sử dụng AGP phiên bản nào. Con số 8.13 chỉ nhằm minh họa cấu trúc URL, không phải khuyến nghị phiên bản cho mọi dự án hoặc cam kết tương thích với AGP bạn đang dùng.

### 4.1. Điều gì xảy ra khi chạy `gradlew`?

1. Script `gradlew` hoặc `gradlew.bat` gọi phần khởi chạy Wrapper.
2. Wrapper đọc `gradle-wrapper.properties` để biết distribution cần dùng.
3. Nếu distribution chưa có trong bộ nhớ đệm cục bộ, Wrapper tải về từ `distributionUrl`. Vì vậy lần chạy đầu có thể cần internet hoặc một mirror nội bộ đã cấu hình.
4. Wrapper chạy phiên bản Gradle đó.
5. Gradle mới bắt đầu đọc cấu hình dự án, nạp plugin và thực thi các task được yêu cầu.

Nếu đã có distribution trong cache, Wrapper thường có thể tái sử dụng mà không phải tải lại; việc build có hoàn toàn offline hay không còn phụ thuộc **plugin, dependency và artifact** khác có sẵn trong cache hay chưa.

Các tệp Wrapper thường được **commit vào hệ thống quản lý phiên bản** cùng mã nguồn dự án để thành viên nhóm và CI dùng chung điểm khởi chạy. Không nên tự ý chỉnh `gradle-wrapper.jar` hay thay distribution bằng nguồn không đáng tin cậy. Với dự án thật, nên cân nhắc khai báo checksum `distributionSha256Sum` theo hướng dẫn Gradle và kiểm tra thay đổi Wrapper trong code review.

### 4.2. Phân biệt lệnh `gradle` và `gradlew`

| Câu lệnh | Dùng phiên bản Gradle nào? | Khi nào dùng? |
| --- | --- | --- |
| `gradle tasks` | Bản Gradle được cài hoặc tìm thấy từ môi trường hệ thống/PATH. | Khi chủ động quản lý Gradle toàn cục; có thể lệch yêu cầu của repository. |
| `./gradlew tasks` | Bản Gradle do Wrapper của project chỉ định. | Mặc định nên dùng trong dự án có Wrapper, trên macOS/Linux. |
| `.\gradlew.bat tasks` | Bản Gradle do Wrapper của project chỉ định. | Mặc định nên dùng trong PowerShell hoặc terminal Windows. |

Khi cùng làm việc trên một repository, hãy ưu tiên câu lệnh Wrapper. Nếu tài liệu yêu cầu `./gradlew`, đó là script ở **thư mục gốc của dự án**, không phải tên gói/plugin cần cài riêng.

## 5. Android Gradle Plugin: giúp Gradle hiểu dự án Android

Gradle tổng quát không tự biết cách tạo APK Android, đọc `AndroidManifest.xml`, tổ chức build type `debug`/`release` hoặc xử lý tập tài nguyên Android. AGP là plugin bổ sung các khả năng và mô hình này.

Các plugin id phổ biến:

- `com.android.application`: tạo module ứng dụng Android, có thể build thành APK/AAB.
- `com.android.library`: tạo module thư viện Android, thường xuất bản hoặc được phụ thuộc dưới dạng AAR.
- Những plugin Android khác có thể phục vụ các loại module hay nhu cầu kiểm thử riêng, tùy bản AGP.

Một module ứng dụng thường có đoạn sau trong `app/build.gradle.kts`:

```kotlin
plugins {
    id("com.android.application")
}

android {
    namespace = "com.example.buildroles"
    compileSdk = 35

    defaultConfig {
        applicationId = "com.example.buildroles"
        minSdk = 26
        targetSdk = 35
    }
}
```

**Đây là mảnh cấu hình rút gọn để nhận diện vai trò AGP**, chưa phải toàn bộ cấu hình của ứng dụng Compose có thể build độc lập. Các số SDK chỉ là ví dụ, cần thay bằng giá trị phù hợp dự án và chính sách/phạm vi API đang hỗ trợ.

Hai dấu hiệu quan trọng:

1. `id("com.android.application")` yêu cầu Gradle áp dụng **Android Gradle Plugin** cho module ứng dụng.
2. `android { ... }` là **DSL do AGP cung cấp**; nó cho phép cấu hình namespace, compile SDK, defaultConfig, build types, product flavors và nhiều đặc điểm Android.

AGP có thể tạo ra các task Android như `:app:assembleDebug`, `:app:assembleRelease`, `:app:bundleRelease`, `:app:installDebug` hoặc các task kiểm thử, tùy cấu hình. Gradle là bộ máy chạy task; AGP là phần tạo và cấu hình các task đặc thù Android.

Đặc biệt, **APK debug** được tạo bởi `assembleDebug` không đồng nghĩa với gói phát hành đã ký hợp lệ để đưa lên Google Play. Quy trình phát hành yêu cầu thêm cấu hình release, ký ứng dụng, kiểm tra và tuân thủ yêu cầu của Play Console.

### 5.1. AGP đứng ở đâu trong ứng dụng Kotlin và Compose?

Trong dự án Android hiện đại, nhiều mảnh ghép phối hợp với nhau:

| Thành phần | Vai trò trong bản dựng Android |
| --- | --- |
| **AGP** | Mô hình Android, SDK, manifest, resources, variants, đóng gói. |
| **Kotlin / Kotlin Gradle Plugin** | Cấu hình phần biên dịch Kotlin theo cấu trúc và phiên bản plugin đang sử dụng. |
| **Compose Compiler plugin / cấu hình Compose** | Tích hợp phần biên dịch cần thiết cho các composable, tùy thế hệ Kotlin/AGP. |
| **AndroidX dependencies** | Cung cấp API để viết giao diện Compose, ViewModel, Room, WorkManager và những thư viện ứng dụng khác. |
| **KSP hoặc công cụ xử lý mã liên quan** | Có thể cần khi dùng bộ xử lý mã, ví dụ để tạo mã triển khai Room theo cấu hình Room đã chọn. |

Một chi tiết phiên bản quan trọng: cách cấu hình plugin Kotlin thay đổi theo **thế hệ AGP**. Nhiều dự án AGP 8.x khai báo `org.jetbrains.kotlin.android`; các thế hệ AGP mới có thể tích hợp Kotlin theo cách khác. Đừng sao chép máy móc khối `plugins` giữa hai dự án có phiên bản khác nhau: hãy kiểm tra hướng dẫn tương thích của **AGP + Kotlin + Compose Compiler** đang thực sự dùng.

Dù giao diện viết bằng Compose và luồng dữ liệu tổ chức bằng ViewModel, AGP vẫn xử lý việc tạo bản dựng Android. Room và WorkManager là thư viện/tập công cụ của tầng dữ liệu và tác vụ nền; chúng **không thay thế** Gradle hay AGP.

## 6. Tìm phiên bản ở đâu trong một dự án?

Đây là phần quan trọng nhất khi đọc lỗi cấu hình.

### 6.1. Phiên bản Gradle: Wrapper properties

Mở:

```text
gradle/wrapper/gradle-wrapper.properties
```

Tìm `distributionUrl`. Phần `gradle-<version>-...zip` chỉ định Gradle distribution mà Wrapper sẽ dùng.

Để xem bản Gradle được **Wrapper thực sự khởi chạy**, đứng tại thư mục gốc dự án và chạy:

**Windows PowerShell:**

```powershell
.\gradlew.bat --version
```

**macOS/Linux:**

```bash
./gradlew --version
```

Lệnh này cho biết thông tin Gradle runtime và JVM của phiên làm việc. Nếu đầu ra hiển thị một dòng “Kotlin”, đó có thể là phiên bản Kotlin nhúng dùng cho cơ chế Kotlin DSL của **Gradle**, **không đủ để kết luận** phiên bản Kotlin compiler/plugin mà app của bạn sử dụng.

### 6.2. Phiên bản AGP: khai báo plugin

Tùy cấu trúc dự án, phiên bản AGP có thể được khai báo trong:

- `build.gradle.kts` ở thư mục gốc với `plugins { ... version "..." apply false }`;
- `gradle/libs.versions.toml` nếu dùng **Version Catalog** và `alias(libs.plugins.android.application)`;
- `settings.gradle.kts` hoặc cơ chế `pluginManagement`;
- cấu hình `buildscript` / `classpath` của dự án cũ.

Ví dụ minh họa cách khai báo AGP ở **root**:

```kotlin
// build.gradle.kts ở thư mục gốc
plugins {
    id("com.android.application") version "8.11.1" apply false
}
```

Trong ví dụ đó, **8.11.1 là phiên bản AGP**, hoàn toàn khác với phiên bản Gradle 8.13 minh họa ở `distributionUrl`. Cặp số chỉ dùng để minh họa hai nơi cấu hình; trước khi nâng cấp thật, luôn tra yêu cầu tương thích hiện hành và các plugin khác của dự án.

`apply false` cho biết plugin được đưa vào phạm vi phân giải của build ở mức gốc nhưng không được áp dụng cho chính root project. Module `app` có thể áp dụng plugin đó:

```kotlin
// app/build.gradle.kts — ví dụ nhận diện plugin
plugins {
    id("com.android.application")
}
```

Một dự án dùng Version Catalog có thể viết:

```kotlin
// build.gradle.kts ở thư mục gốc
plugins {
    alias(libs.plugins.android.application) apply false
}
```

và:

```kotlin
// app/build.gradle.kts
plugins {
    alias(libs.plugins.android.application)
}
```

Lúc này, version có thể được quản lý tập trung trong `gradle/libs.versions.toml`. Tên alias có thể khác tùy từng repository; các đoạn mã trên **không dùng đồng thời** với cách khai báo `id(... ) version ...` trước đó như những cấu hình bắt buộc phải cùng tồn tại.

### 6.3. Các phiên bản khác cũng ảnh hưởng đến build

| Yếu tố | Nơi thường kiểm tra | Tại sao quan trọng? |
| --- | --- | --- |
| Gradle | Wrapper distribution URL; `gradlew --version`. | AGP và plugin khác yêu cầu một phạm vi Gradle tương thích. |
| AGP | Plugin declaration hoặc Version Catalog. | Quyết định khả năng và yêu cầu bản dựng Android. |
| Kotlin / Compose compiler | Khai báo plugin, các alias/version trong build; cách tích hợp của AGP hiện hành. | Liên quan biên dịch Kotlin và mã Compose. |
| JDK chạy Gradle | Gradle JVM trong IDE, `JAVA_HOME`, toolchain và cấu hình liên quan. | AGP/Gradle có yêu cầu Java runtime cụ thể. |
| Android SDK / `compileSdk` | SDK Manager và `android { compileSdk = ... }`. | Quyết định Android API dùng khi biên dịch. |
| `minSdk` / `targetSdk` | `defaultConfig` hoặc cấu hình variant tương ứng. | Quy định giới hạn Android hỗ trợ và hành vi/policy hướng tới; **không phải phiên bản Gradle**. |

**Không tồn tại quy tắc “số AGP phải bằng số Gradle”**. Mỗi phiên bản AGP chỉ hỗ trợ các phiên bản Gradle/JDK nhất định, và phiên bản Kotlin/Compose cũng cần được xem xét. Hãy dựa trên **bảng tương thích chính thức** của AGP và Gradle khi nâng cấp, thay vì tự suy ra từ số phiên bản.

## 7. Các tệp cấu hình Gradle thường gặp

Một dự án Android điển hình dùng Gradle Kotlin DSL có thể được tổ chức:

```text
MyAndroidProject/
├── settings.gradle.kts
├── build.gradle.kts
├── gradle.properties
├── gradle/
│   ├── libs.versions.toml
│   └── wrapper/
│       ├── gradle-wrapper.properties
│       └── gradle-wrapper.jar
├── gradlew
├── gradlew.bat
└── app/
    ├── build.gradle.kts
    └── src/main/...
```

`gradle/libs.versions.toml` là **tùy chọn**; không phải mọi dự án đều có. Ngoài ra còn có thể có `local.properties` ở máy phát triển để chỉ đường dẫn Android SDK; đây thường là cấu hình cục bộ, không nên sử dụng làm nơi lưu các phiên bản chung của toàn đội.

| Tệp | Vai trò cụ thể | Ai chủ yếu xử lý? |
| --- | --- | --- |
| `settings.gradle.kts` | Đặt tên root project, khai báo các module `include(":app")`, repository và plugin management. | Gradle. |
| `build.gradle.kts` gốc | Cấu hình chung, phiên bản hoặc alias plugin, convention áp dụng cho nhiều module. | Gradle và các plugin được khai báo. |
| `app/build.gradle.kts` | Áp dụng Android plugin, khai báo cấu hình module, dependency, các build variants. | Gradle đọc script; AGP cung cấp `android { }`. |
| `gradle/libs.versions.toml` | Danh mục phiên bản, thư viện và plugin được tham chiếu qua alias nếu có. | Gradle Version Catalog. |
| `gradle.properties` | Thuộc tính Gradle và một số thuộc tính Android/AGP được hỗ trợ. | Gradle, plugin hoặc công cụ liên quan. |
| `gradle/wrapper/gradle-wrapper.properties` | Phiên bản Gradle distribution mà Wrapper dùng. | Gradle Wrapper. |

**Ví dụ một project có nhiều module:** `:app` dùng `com.android.application`, `:core:data` có thể dùng `com.android.library`. Gradle điều phối dependency giữa các module; AGP hiểu cách tạo artifact Android cho từng module. Dấu hai chấm trong `:core:data` là ký hiệu đường dẫn project của Gradle, không phải đường dẫn tệp Windows/Linux.

## 8. Luồng chạy thực tế: từ nút Run đến APK

Giả sử dự án Compose đã được cấu hình đúng và máy có Android SDK/JDK tương thích:

1. Bạn nhấn **Run** trong Android Studio hoặc chạy `./gradlew :app:assembleDebug` trong terminal.
2. Nếu gọi bằng Wrapper, script xác định bản Gradle theo `gradle-wrapper.properties`.
3. Gradle đọc `settings.gradle.kts`, nhận biết module `:app`, plugin repositories và dependency repositories.
4. Gradle phân giải plugin Android; AGP được áp dụng vào module app, cung cấp các thiết lập `android { }` và task Android.
5. Gradle kết hợp task của AGP, Kotlin/Compose và các plugin có liên quan; những công đoạn cần thiết có thể bao gồm sinh tài nguyên, biên dịch Kotlin, xử lý dex và đóng gói.
6. Nếu thành công, đầu ra debug APK thường nằm tại `app/build/outputs/apk/debug/app-debug.apk` (đường dẫn có thể khác với custom build variants hoặc cấu hình module).
7. Android Studio có thể tiếp tục cài ứng dụng lên emulator/thiết bị và mở Activity nếu bạn chọn **Run**, trong khi chỉ gọi `assembleDebug` thì **không tự cài ứng dụng**.

```mermaid
sequenceDiagram
    participant U as Người phát triển
    participant W as Gradle Wrapper
    participant G as Gradle
    participant P as Android Gradle Plugin
    participant O as APK
    U->>W: ./gradlew :app:assembleDebug
    W->>G: Khởi chạy Gradle đúng distribution
    G->>P: Nạp và áp dụng plugin Android
    P-->>G: Đăng ký task / mô hình Android
    G->>G: Giải dependency, thực thi các task cần thiết
    G-->>O: Tạo APK debug khi build thành công
```

Lưu ý rằng đường đi từ `Gradle` sang `APK` cần cả AGP và các toolchain khác. Chỉ có Gradle hoặc chỉ có Wrapper không đủ để tự biến mã Kotlin/Compose thành ứng dụng Android.

### 8.1. Bộ lệnh khảo sát an toàn

Mở terminal tại thư mục chứa `gradlew` hoặc `gradlew.bat`. Trên Windows PowerShell:

```powershell
.\gradlew.bat --version
.\gradlew.bat help
.\gradlew.bat projects
.\gradlew.bat :app:tasks --all
.\gradlew.bat :app:assembleDebug
```

Trên macOS/Linux, thay `.\gradlew.bat` bằng `./gradlew`.

Ý nghĩa:

- `--version`: xác nhận phiên bản Gradle đang chạy và thông tin runtime.
- `help`: chạy task hỗ trợ cơ bản của Gradle.
- `projects`: xem các project/module mà bản dựng nhận diện.
- `:app:tasks --all`: xem các task có thể thấy trong module app. Tập task phụ thuộc cấu hình thực tế.
- `:app:assembleDebug`: tạo APK debug nếu dự án có variant và task phù hợp.

Những lệnh này có thể **tải Gradle/plugin/dependency**, cần truy cập SDK và làm phát sinh output/cache của build. Nếu cần kiểm tra chỉ bằng cách đọc, hãy xem trước tệp cấu hình và đối chiếu thông tin với thông báo trong Android Studio.

Nếu dự án không dùng tên module `app`, hãy thay `:app:` bằng đường dẫn module thật, có thể xác định từ `settings.gradle.kts` hoặc lệnh `projects`.

## 9. Vì sao thường lỗi khi nâng cấp phiên bản?

Đổi chỉ một giá trị phiên bản có thể gây lỗi ở nhiều nơi vì các thành phần phải tương thích theo chuỗi:

```text
JDK chạy Gradle
      │
      ▼
Gradle distribution  ◄── chọn bởi Gradle Wrapper
      │
      ▼
AGP + plugin Kotlin/Compose và plugin liên quan
      │
      ▼
Android SDK + cấu hình compileSdk + dependencies
      │
      ▼
Các task build Android và artifact
```

Bảng sau giúp phân biệt nguyên nhân:

| Hiện tượng/thông báo thường gặp | Cần kiểm tra | Thành phần trọng tâm |
| --- | --- | --- |
| “Minimum supported Gradle version is ...” | `distributionUrl` của Wrapper và bảng Gradle tương thích với AGP. | AGP yêu cầu Gradle phù hợp. |
| “Android Gradle plugin requires Java ...” hoặc lỗi không hỗ trợ Java runtime | Gradle JDK trong Android Studio, `JAVA_HOME`, JDK tương thích với AGP/Gradle. | Runtime Java của quá trình build. |
| “Plugin ... was not found” | Plugin id/version, `pluginManagement.repositories`, kết nối mạng, repository và proxy. | Cơ chế giải plugin của Gradle. |
| Không tải được Gradle distribution | `distributionUrl`, kết nối mạng/proxy, chứng chỉ hoặc cache. | Wrapper. |
| “SDK location not found” | Android SDK đã cài chưa; `sdk.dir`/thiết lập môi trường thích hợp. | Android SDK và cấu hình máy. |
| Lỗi biên dịch Kotlin hoặc Compose sau nâng cấp | Cách cấu hình Kotlin/Compose compiler và ma trận tương thích plugin. | Kotlin/Compose + AGP. |
| Task `:app:assembleDebug` không tồn tại | Module có tên khác? Đã áp dụng `com.android.application`? Có variant debug không? | Project/module và AGP. |
| “Cannot find symbol” hoặc dependency unresolved | Repository, dependency declaration, version catalog, source import; phân biệt lỗi Kotlin/Java với lỗi tải thư viện. | Dependency và mã nguồn. |

**Không sửa mọi lỗi bằng cách tăng phiên bản Gradle.** Chẳng hạn, lỗi “SDK location not found” không được giải quyết bằng việc đổi AGP. Đọc thông báo đầu tiên chỉ rõ nguyên nhân, xác định thành phần liên quan, rồi sửa tệp tương ứng.

### 9.1. Một tình huống sai cấu hình điển hình

Giả sử dự án trước đó build được, sau đó một người chỉ sửa:

```properties
# gradle/wrapper/gradle-wrapper.properties — ví dụ minh họa
distributionUrl=https\://services.gradle.org/distributions/gradle-8.13-bin.zip
```

nhưng không đối chiếu với phiên bản AGP đang khai báo. Có hai khả năng:

- Nếu cặp phiên bản tương thích, Gradle có thể khởi chạy và AGP hoạt động bình thường, dù vẫn có thể có lỗi từ plugin khác.
- Nếu AGP không hỗ trợ Gradle distribution đã chọn, cấu hình build có thể dừng với thông báo yêu cầu phiên bản khác.

**Cách xử lý đúng:** tìm phiên bản AGP thật sự được dùng, tham khảo yêu cầu tương thích, sau đó chọn cặp phiên bản phù hợp và kiểm tra cả JDK, Kotlin/Compose plugin, SDK. Không kết luận chỉ từ một con số trong tên file ZIP.

### 9.2. Nâng cấp phiên bản có phương pháp

1. Ghi lại phiên bản hiện có của Gradle, AGP, Kotlin/Compose plugin, JDK, compile SDK.
2. Đọc hướng dẫn cập nhật và bảng tương thích của **AGP** cùng ghi chú phát hành các plugin liên quan.
3. Chọn bộ phiên bản tương thích với nhu cầu hiện tại của dự án; dùng **AGP Upgrade Assistant** của Android Studio khi thích hợp.
4. Cập nhật vị trí cấu hình tương ứng: Wrapper cho Gradle distribution, plugin declaration/catalog cho AGP và các plugin khác.
5. Sync project, chạy các task kiểm tra cần thiết rồi tạo bản debug; sửa lỗi phát sinh dựa trên thông báo thật.
6. Khi nâng cấp ở dự án nhóm, commit các thay đổi liên quan và để CI chạy trên cùng Wrapper.

Nâng cấp plugin và dependency có thể làm thay đổi API hoặc yêu cầu cấu hình; không nên xem một lần Sync thành công là bằng chứng toàn bộ ứng dụng đã ổn định.

## 10. Tính lặp lại, CI và an toàn chuỗi cung ứng

Wrapper thường được dùng để chạy cùng Gradle distribution trên máy phát triển và CI. Tuy nhiên **cùng phiên bản Gradle chưa bảo đảm cùng artifact**.

Một bản dựng đáng tin cậy còn cần kiểm soát:

- phiên bản AGP, plugin Kotlin/Compose và các plugin khác;
- phiên bản dependency (ưu tiên xác định rõ hoặc dùng cơ chế khóa/xác minh dependency phù hợp);
- JDK và Android SDK/build tools tương thích;
- repository, proxy, cấu hình và nguồn tải đáng tin cậy;
- biến môi trường, cấu hình ký, secret và điều kiện build release;
- khác biệt hệ điều hành, kiến trúc máy, file encoding khi có ảnh hưởng.

Ví dụ CI có thể chạy cùng lệnh Wrapper như máy phát triển:

```bash
./gradlew :app:assembleDebug :app:testDebugUnitTest
```

Tên task kiểm thử thực tế phụ thuộc plugin và variant trong module. CI cần cài JDK/Android SDK phù hợp; Wrapper chỉ cung cấp **Gradle distribution**, không tự cài Android SDK, plugin, JDK hay ký và phát hành app.

Về an toàn:

- Chỉ lấy Wrapper từ repository đáng tin cậy và review khi `gradlew`, `gradlew.bat` hoặc `gradle-wrapper.jar` thay đổi.
- Khi cấu hình mirror hoặc tải distribution, xác minh nguồn và checksum theo chính sách dự án.
- Không commit mật khẩu, khóa ký hay thông tin nhạy cảm vào script build; dùng cơ chế quản lý secret phù hợp.
- Nếu có thể, tái sử dụng cache nhưng vẫn kiểm soát tính toàn vẹn của các phụ thuộc.

## 11. Thực hành: xác định đúng vai trò của từng thành phần

### Bài tập A — Điều tra cấu hình một dự án có sẵn

**Yêu cầu:** Không cần thay đổi cấu hình. Mở dự án Kotlin/Compose trong Android Studio, điền các ô sau từ file thực tế và kết quả lệnh `--version`.

| Câu hỏi | Nơi tìm | Kết quả của bạn |
| --- | --- | --- |
| Dự án dùng Gradle distribution nào? | `gradle/wrapper/gradle-wrapper.properties` và `gradlew --version`. | [Điền phiên bản] |
| AGP dùng phiên bản nào? | Root build script, Version Catalog hoặc cấu hình plugin thực tế. | [Điền phiên bản] |
| Module ứng dụng tên gì? | `settings.gradle.kts`. | [Điền tên module] |
| Plugin Android nào được áp dụng vào module đó? | `<module>/build.gradle.kts`. | [Điền plugin id/alias] |
| Lệnh nào tạo APK debug? | Xem task bằng Wrapper, tìm module và variant phù hợp. | [Điền lệnh] |
| `compileSdk` có giá trị nào? | Khối `android { }` của module. | [Điền API level] |

**Tự giải thích:** Nếu bạn sửa `distributionUrl`, bạn đang lựa chọn phiên bản của thành phần nào? Nếu sửa `com.android.application` từ một phiên bản plugin sang phiên bản khác, bạn đang nâng cấp thành phần nào?

### Bài tập B — Đọc tình huống và chọn hướng xử lý

Một nhóm Android đang có các tình huống độc lập sau:

1. Người A chạy `gradle :app:assembleDebug` thì báo lỗi, trong khi người B chạy `./gradlew :app:assembleDebug` thành công.
2. Android Studio báo AGP yêu cầu phiên bản Gradle mới hơn bản đang được Wrapper sử dụng.
3. Một người đổi `compileSdk` nhưng không thay `distributionUrl`.
4. Nhóm thêm Room vào dự án và phát hiện cần cấu hình dependency, processor và plugin tương ứng cho phiên bản Room sử dụng.

**Câu hỏi:** Với từng tình huống, chỉ ra Gradle, Wrapper hay AGP liên quan trực tiếp nhất. Có tình huống nào đòi hỏi kiểm tra thêm Kotlin/JDK/SDK/processor không?

### 11.1. Gợi ý tự đối chiếu

- **Bài A:** `distributionUrl` thuộc **Wrapper**; plugin `com.android.application` thuộc **AGP**. Giá trị phải đọc từ dự án của bạn, không lấy các phiên bản minh họa trong bài.
- **B.1:** `gradle` có thể dùng bản Gradle cài toàn cục khác với Wrapper; nên thử lại bằng **Wrapper** của repository trước khi kết luận lỗi mã nguồn.
- **B.2:** Đây là lỗi **tương thích AGP–Gradle**; đối chiếu yêu cầu AGP và điều chỉnh Wrapper/plugin có kiểm soát.
- **B.3:** `compileSdk` là cấu hình **Android/AGP**, không phải số phiên bản Gradle; cần SDK platform tương ứng và đôi khi yêu cầu AGP phù hợp.
- **B.4:** Phần dependency và công cụ sinh mã được Gradle/plugin liên quan tích hợp; AGP cung cấp mô hình Android nhưng bản thân nó **không thay thế** cấu hình thư viện hoặc processor Room.

## 12. Những nhầm lẫn cần tránh

| Nhận định | Đúng hay sai? | Giải thích |
| --- | --- | --- |
| “Có Gradle rồi thì chắc chắn tạo được APK Android.” | **Sai.** | Cần cấu hình Android và các công cụ tương ứng; AGP cung cấp logic Android. |
| “Wrapper là bản Gradle cài toàn cục trên máy.” | **Sai.** | Wrapper khởi chạy bản Gradle mà dự án cấu hình, có thể tải bản đó khi cần. |
| “AGP và Gradle phải cùng số phiên bản.” | **Sai.** | Đây là hai thành phần có hệ phiên bản riêng, cần tương thích. |
| “Thay AGP có thể làm xuất hiện hoặc thay đổi các task Android.” | **Đúng.** | Plugin đăng ký task và xác định hành vi Android build. |
| “`gradlew --version` đủ để biết phiên bản AGP của app.” | **Sai.** | Lệnh chủ yếu báo phiên bản Gradle/runtime, phải kiểm tra khai báo AGP riêng. |
| “Có Wrapper thì CI không cần JDK hay Android SDK.” | **Sai.** | Wrapper không thay thế các toolchain Android/Java cần thiết. |
| “Dự án Kotlin/Compose vẫn có thể dùng AGP.” | **Đúng.** | Kotlin/Compose xử lý ngôn ngữ và giao diện; AGP tổ chức build Android. |
| “Cùng Gradle distribution thì build luôn ra artifact giống hệt.” | **Sai.** | Plugin, dependency, toolchain, cấu hình và môi trường còn ảnh hưởng. |

## 13. Tóm tắt kiến thức

Để trả lời nhanh khi gặp lỗi hoặc đọc file cấu hình:

- **Gradle = build engine.** Nó thực thi và điều phối task/dependency.
- **Gradle Wrapper = công cụ khởi chạy Gradle cho repository.** Phiên bản Gradle thường nằm trong `gradle-wrapper.properties`.
- **Android Gradle Plugin = Android build logic chạy trên Gradle.** Nó cung cấp `com.android.application`, `android { }`, variants và các task Android.

Hãy xác định **mình đang sửa thành phần nào** trước khi đổi phiên bản. Khi chuyển từ dự án Compose đầu tiên sang dự án có nhiều module, ViewModel, Room, WorkManager, kiểm thử và phát hành Google Play, ranh giới ba thành phần này giúp bạn giữ cấu hình build dễ hiểu và có thể chẩn đoán được.

### Tài liệu tham khảo chính thức

- [Gradle User Manual — Gradle Wrapper](https://docs.gradle.org/current/userguide/gradle_wrapper.html): cấu tạo, cách chạy và quản lý Wrapper.
- [Android Developers — Configure your build](https://developer.android.com/build): cấu hình dự án Android, Gradle và AGP.
- [Android Developers — Android Gradle Plugin release notes](https://developer.android.com/build/releases/gradle-plugin): phiên bản AGP, thay đổi và yêu cầu tương thích.
- [Android Developers — Java versions in Android builds](https://developer.android.com/build/jdks): JDK, cấu hình Gradle JDK và tương thích.
- [Gradle — Compatibility Matrix](https://docs.gradle.org/current/userguide/compatibility.html): yêu cầu về Java/Gradle và công cụ liên quan.
- [Android Developers — Compose compiler Gradle plugin](https://developer.android.com/develop/ui/compose/compiler): cấu hình trình biên dịch Compose theo hệ Kotlin hiện hành.
