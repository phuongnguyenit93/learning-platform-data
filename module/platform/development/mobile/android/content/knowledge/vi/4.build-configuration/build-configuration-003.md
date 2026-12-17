# Quản lý phiên bản thư viện bằng Gradle Version Catalog

> **Chương:** Cấu hình bản dựng  
> **Module:** ANDROID_APPLICATION_DEVELOPMENT — phát triển Android với Kotlin và Jetpack Compose; tổ chức màn hình bằng ViewModel, luồng dữ liệu, Room, WorkManager; kiểm thử và phát hành ứng dụng.

Khi ứng dụng mới chỉ có một module `app`, bạn có thể khai báo trực tiếp `implementation("group:artifact:version")` trong `app/build.gradle.kts`. Nhưng khi dự án dần có thêm module màn hình, dữ liệu, kiểm thử hoặc tác vụ nền, cùng một thư viện có thể được khai báo ở nhiều nơi. Nếu một module dùng phiên bản Room khác module còn lại, việc cập nhật và tìm nguyên nhân lỗi phụ thuộc trở nên khó khăn.

**Gradle Version Catalog** giải quyết việc tổ chức khai báo: tập trung tên thư viện, tọa độ phụ thuộc, phiên bản và plugin vào một catalog, thường là tệp `gradle/libs.versions.toml`. Các module tham chiếu bằng tên có gợi ý kiểu (`libs.androidx.room.runtime`) thay vì lặp chuỗi tọa độ. Catalog giúp quản lý và kiểm tra thay đổi nhất quán; nó **không tự đảm bảo** mọi thư viện đều tương thích hoặc khóa cứng phiên bản thực tế được Gradle chọn.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt vai trò `settings.gradle.kts`, `gradle/libs.versions.toml`, `build.gradle.kts` ở gốc và của từng module.
2. Khai báo và sử dụng đủ bốn phần `[versions]`, `[libraries]`, `[plugins]`, `[bundles]`.
3. Áp dụng catalog cho Android Gradle Plugin, Jetpack Compose BOM, ViewModel, Room và WorkManager.
4. Chuyển một dependency đang viết trực tiếp sang alias mà không làm thay đổi hành vi bản dựng.
5. Kiểm tra dependency được giải quyết, nhận biết lỗi alias, plugin, repository và sự không tương thích phiên bản.

## 1. Version Catalog nằm ở đâu trong dự án Android?

Một dự án dùng Gradle Kotlin DSL thường có cấu trúc:

```text
FirstApp/
├── settings.gradle.kts
├── build.gradle.kts                 # Cấu hình plugin ở mức dự án
├── gradle/
│   ├── libs.versions.toml           # Danh mục phiên bản/phụ thuộc
│   └── wrapper/
│       └── gradle-wrapper.properties
├── gradlew
├── gradlew.bat
└── app/
    └── build.gradle.kts             # Plugin và dependency của app
```

| Thành phần | Trách nhiệm chính |
| --- | --- |
| `gradle/libs.versions.toml` | Khai báo các alias, tọa độ và phiên bản thư viện/plugin; Gradle tự nhận diện tệp ở vị trí mặc định. |
| `settings.gradle.kts` | Khai báo các module, repository để tìm plugin và dependency; có thể đăng ký catalog nếu dùng vị trí hoặc tên khác. |
| `build.gradle.kts` ở gốc | Thường đăng ký plugin bằng `alias(... ) apply false` để các module sử dụng khi cần. |
| `app/build.gradle.kts` | Áp dụng plugin và chỉ ra thư viện cần đưa vào các cấu hình như `implementation`, `testImplementation`, `androidTestImplementation`. |
| `gradle-wrapper.properties` | Xác định **phiên bản Gradle**; đây là cấu hình riêng, không được thay thế bằng Version Catalog. |

Luồng hoạt động:

```mermaid
flowchart LR
    A["gradle/libs.versions.toml"] --> B["Gradle tạo truy cập libs.*"]
    B --> C["app/build.gradle.kts"]
    C --> D["Giải quyết phụ thuộc từ repository"]
    D --> E["Classpath thực tế của biến thể bản dựng"]
```

Khi tệp `gradle/libs.versions.toml` tồn tại đúng vị trí, bạn thường **không cần** tự thêm `versionCatalogs { create("libs") ... }` vào `settings.gradle.kts`. Gradle cung cấp sẵn đối tượng `libs` trong các build script tương ứng. Sau khi chỉnh catalog, hãy **Sync Project with Gradle Files** để Android Studio cập nhật mã truy cập và nhận diện alias.

## 2. Bốn phần trong `libs.versions.toml`

TOML là định dạng cấu hình có các bảng đặt trong dấu ngoặc vuông. Bốn phần cơ bản của Version Catalog là:

| Phần | Lưu gì? | Ví dụ |
| --- | --- | --- |
| `[versions]` | Đặt tên cho số phiên bản dùng lại nhiều lần. | `room = "2.8.5"` |
| `[libraries]` | Ánh xạ tên dễ nhớ sang tọa độ `group:artifact`, kèm phiên bản nếu cần. | `androidx-room-runtime` |
| `[plugins]` | Ánh xạ alias sang **plugin ID** và phiên bản plugin. | `android-application` |
| `[bundles]` | Gom nhiều alias **thư viện** để khai báo cùng lúc. | `android-ui` |

**`version.ref` là một tham chiếu** tới khóa trong `[versions]`: nhiều thư viện có thể cùng dùng một phiên bản mà không phải sửa nhiều chỗ. Dấu gạch nối trong alias thường tạo nhóm khi truy cập từ Kotlin DSL; chẳng hạn `androidx-room-runtime` thành `libs.androidx.room.runtime`.

Một bản dựng Android thường cần cả phiên bản **plugin** (AGP, Compose Compiler hoặc KSP) lẫn phiên bản **thư viện** (Room, WorkManager). Chúng là hai loại khai báo riêng, không thể thay `plugins { ... }` bằng `implementation(...)`.

## 3. Ví dụ catalog cho ứng dụng Kotlin và Jetpack Compose

Giả sử dự án Android sử dụng **AGP 9.x** và Gradle Kotlin DSL. Tạo hoặc cập nhật `gradle/libs.versions.toml`:

```toml
[versions]
# Giá trị ví dụ; kiểm tra tương thích trước khi áp dụng vào dự án thật.
agp = "9.5.0"
kotlin = "2.4.10"
composeBom = "2026.12.00"
core = "1.19.1"
activity = "1.13.0"
lifecycle = "2.11.1"
room = "2.8.5"
work = "2.11.2"

[libraries]
androidx-core = { module = "androidx.core:core", version.ref = "core" }
androidx-activity-compose = { module = "androidx.activity:activity-compose", version.ref = "activity" }
androidx-lifecycle-viewmodel-compose = { module = "androidx.lifecycle:lifecycle-viewmodel-compose", version.ref = "lifecycle" }

androidx-compose-bom = { module = "androidx.compose:compose-bom", version.ref = "composeBom" }
androidx-compose-ui = { module = "androidx.compose.ui:ui" }
androidx-compose-material3 = { module = "androidx.compose.material3:material3" }

androidx-room-runtime = { module = "androidx.room:room-runtime", version.ref = "room" }
androidx-room-compiler = { module = "androidx.room:room-compiler", version.ref = "room" }
androidx-work-runtime-ktx = { module = "androidx.work:work-runtime-ktx", version.ref = "work" }

[plugins]
android-application = { id = "com.android.application", version.ref = "agp" }
kotlin-compose = { id = "org.jetbrains.kotlin.plugin.compose", version.ref = "kotlin" }

[bundles]
android-ui = [
    "androidx-core",
    "androidx-activity-compose",
    "androidx-lifecycle-viewmodel-compose"
]
```

Ví dụ sử dụng các bản phát hành có sẵn tại thời điểm biên soạn để minh họa **cú pháp và quan hệ phiên bản**. Không coi đây là bộ phiên bản có thể áp dụng cho mọi dự án: cần đối chiếu phiên bản Gradle Wrapper, JDK, `compileSdk`, `minSdk` và yêu cầu của thư viện trước khi nâng cấp. Các bản Room và WorkManager trong ví dụ yêu cầu tối thiểu Android API 23; `compileSdk` dùng cho thư viện Compose mới cũng phải đáp ứng yêu cầu riêng.

Giải thích một số dòng:

- `androidx-room-runtime` và `androidx-room-compiler` cùng dùng `version.ref = "room"`, nên cập nhật phiên bản Room ở một chỗ.
- `androidx-compose-ui` và `androidx-compose-material3` **không ghi `version`** vì ví dụ dùng **Compose BOM** để cung cấp phiên bản phù hợp.
- `android-ui` chứa tên alias trong `[libraries]`, không chứa tọa độ Maven, plugin hay tên khóa phiên bản.
- `android-application` và `kotlin-compose` nằm ở `[plugins]`; phần này không tự thêm plugin vào module nếu chưa gọi `alias(...)`.

Tên alias không bắt buộc phải giống ví dụ. Điều quan trọng là đặt tên rõ ràng, nhất quán, tránh hai tên tạo ra cùng một nhóm truy cập. Các tên như `room` và `room-runtime` có thể gây khó hiểu vì `libs.room` vừa được dùng làm alias lá vừa làm tiền tố nhóm; hãy chọn cách đặt tên tránh va chạm.

## 4. Dùng alias trong build script

### 4.1. Plugin ở dự án gốc

Trong `build.gradle.kts` ở thư mục gốc:

```kotlin
plugins {
    alias(libs.plugins.android.application) apply false
    alias(libs.plugins.kotlin.compose) apply false
}
```

`apply false` cho phép khai báo plugin và phiên bản tại mức gốc nhưng **chưa áp dụng** plugin vào chính dự án gốc. Module Android cụ thể sẽ áp dụng các plugin cần dùng trong khối `plugins` của nó.

### 4.2. Dependency ở module `app`

Trong `app/build.gradle.kts`, với ví dụ AGP 9.x:

```kotlin
plugins {
    alias(libs.plugins.android.application)
    alias(libs.plugins.kotlin.compose)
}

android {
    namespace = "com.example.firstapp"
    compileSdk = 37

    defaultConfig {
        applicationId = "com.example.firstapp"
        minSdk = 23
        targetSdk = 37
    }

    buildFeatures {
        compose = true
    }
}

dependencies {
    implementation(libs.bundles.android.ui)

    val composeBom = platform(libs.androidx.compose.bom)
    implementation(composeBom)
    androidTestImplementation(composeBom)

    implementation(libs.androidx.compose.ui)
    implementation(libs.androidx.compose.material3)

    implementation(libs.androidx.room.runtime)
    implementation(libs.androidx.work.runtime.ktx)
}
```

Đoạn trên trình bày cách kết nối catalog với build script; nó **chưa phải toàn bộ cấu hình** của một ứng dụng Room hoàn chỉnh. Nếu viết DAO và `@Database` bằng Room, bạn còn cần áp dụng plugin xử lý annotation, thường là **KSP**, với phiên bản tương thích, rồi thêm:

```kotlin
// Chỉ dùng sau khi đã áp dụng plugin KSP tương thích cho module.
dependencies {
    ksp(libs.androidx.room.compiler)
}
```

Chỉ khai báo `room-runtime` chưa đủ để sinh mã Room. Tương tự, bundle `android-ui` chỉ gom các thư viện được liệt kê; nó không tự kích hoạt Compose, ViewModel, database hoặc công việc nền.

> **Phân biệt AGP 8 và AGP 9:** Ví dụ chính áp dụng cho AGP 9.x, nơi Kotlin được tích hợp sẵn (*built-in Kotlin*). Ở dự án AGP 8.x đang dùng `org.jetbrains.kotlin.android`, bạn thường còn cần khai báo plugin `kotlin-android` tương ứng trong `[plugins]` và áp dụng nó cho module. **Không thêm plugin `org.jetbrains.kotlin.android` theo thói quen vào AGP 9** khi built-in Kotlin đang bật; điều này có thể gây lỗi cấu hình. Plugin Compose Compiler `org.jetbrains.kotlin.plugin.compose` là thành phần riêng khi dùng Compose với Kotlin 2.x.

### 4.3. Dùng Gradle trong `settings.gradle.kts`

Để Gradle tìm thấy plugin và AndroidX trong Maven, dự án cần repository phù hợp. Ví dụ phổ biến:

```kotlin
pluginManagement {
    repositories {
        google()
        mavenCentral()
        gradlePluginPortal()
    }
}

dependencyResolutionManagement {
    repositories {
        google()
        mavenCentral()
    }
}

rootProject.name = "FirstApp"
include(":app")
```

Đây là ví dụ **độc lập để giải thích vai trò repository**; khi chỉnh một dự án có sẵn, nên giữ các thiết lập khác trong `settings.gradle.kts` của dự án. Version Catalog không thay thế `pluginManagement`, `dependencyResolutionManagement` hoặc các repository thực tế.

## 5. Vì sao Compose BOM cần dùng cùng catalog?

**BOM (Bill of Materials)** và **Version Catalog** có hai nhiệm vụ khác nhau:

| Version Catalog | Compose BOM |
| --- | --- |
| Đặt alias và yêu cầu phiên bản trong cấu hình Gradle. | Cung cấp bộ phiên bản được quản lý cho các thư viện thuộc phạm vi Compose BOM. |
| Có thể quản lý Room, WorkManager, Activity, plugin và nhiều thư viện khác. | Chỉ quản lý các thư viện thuộc BOM tương ứng; không quản lý AGP, WorkManager hay Kotlin Compiler. |
| `libs.androidx.compose.bom` là một alias được khai báo trong TOML. | `platform(libs.androidx.compose.bom)` đưa ràng buộc phiên bản của BOM vào cấu hình dependency. |

Trong catalog:

```toml
[versions]
composeBom = "2026.12.00"

[libraries]
androidx-compose-bom = { module = "androidx.compose:compose-bom", version.ref = "composeBom" }
androidx-compose-ui = { module = "androidx.compose.ui:ui" }
```

Trong module:

```kotlin
dependencies {
    implementation(platform(libs.androidx.compose.bom))
    implementation(libs.androidx.compose.ui)
}
```

**Tạo alias cho BOM chưa đủ**: bạn phải đưa BOM vào cấu hình dependency bằng `platform(...)` thì các ràng buộc phiên bản mới có hiệu lực ở đó. BOM cũng **không tự thêm** tất cả thư viện Compose vào ứng dụng; vẫn phải khai báo từng dependency mà bạn sử dụng. `androidTestImplementation` có đồ thị phụ thuộc riêng; thêm BOM vào đó khi kiểm thử Compose cần nó.

Nếu vừa áp dụng BOM vừa gắn cứng một phiên bản trực tiếp cho thư viện Compose, kết quả chọn phiên bản có thể khác dự kiến. Hãy kiểm tra đồ thị phụ thuộc trước khi quyết định override BOM.

## 6. Chuyển từ chuỗi Maven sang Version Catalog

Giả sử module hiện đang viết:

```kotlin
dependencies {
    implementation("androidx.room:room-runtime:2.8.5")
    implementation("androidx.work:work-runtime-ktx:2.11.2")
}
```

Quy trình chuyển đổi an toàn:

1. **Ghi nhận cấu hình đang chạy được** và các phiên bản hiện hành trong module; kiểm tra xem chúng có được dùng ở module khác hay không.
2. **Thêm alias** vào `[versions]` và `[libraries]` của `gradle/libs.versions.toml`, giữ **đúng phiên bản cũ** ở lần chuyển đổi đầu tiên.
3. **Gradle Sync** để cập nhật mã truy cập `libs.*`; sửa lỗi TOML hoặc tên alias nếu xuất hiện.
4. **Thay từng khai báo** dạng chuỗi bằng accessor đã sinh, không giữ cả hai dependency trùng nhau.
5. **Build và kiểm thử** các module/biến thể chịu ảnh hưởng; xem dependency được chọn thực tế. Chỉ sau đó mới nâng phiên bản nếu có yêu cầu riêng.

Trong `gradle/libs.versions.toml`:

```toml
[versions]
room = "2.8.5"
work = "2.11.2"

[libraries]
androidx-room-runtime = { module = "androidx.room:room-runtime", version.ref = "room" }
androidx-work-runtime-ktx = { module = "androidx.work:work-runtime-ktx", version.ref = "work" }
```

Khi thay thế xong, module có:

```kotlin
dependencies {
    implementation(libs.androidx.room.runtime)
    implementation(libs.androidx.work.runtime.ktx)
}
```

Tính đúng đắn ở đây là **tọa độ và phiên bản yêu cầu không đổi** sau di chuyển; Version Catalog tự nó không làm dependency mới hơn. Nên tách thay đổi “chuyển sang catalog” và “nâng phiên bản” để dễ phát hiện nguyên nhân nếu có lỗi.

## 7. Kiểm tra Gradle thực sự chọn phiên bản nào

Catalog là tập **phiên bản được yêu cầu** (*requested versions*). Gradle còn giải quyết phiên bản dựa trên các dependency bắc cầu, BOM, constraints và quy tắc xung đột. Ví dụ, một module yêu cầu `lifecycle 2.11.1` nhưng thư viện khác đưa thêm ràng buộc có thể khiến phiên bản được chọn trong classpath cần được kiểm tra riêng.

Sau khi Sync thành công, mở **Terminal tại thư mục gốc** và xem cây dependency của module `app` (trên Windows):

```powershell
.\gradlew.bat :app:dependencies --configuration debugRuntimeClasspath
```

Để điều tra riêng một thư viện:

```powershell
.\gradlew.bat :app:dependencyInsight --dependency androidx.lifecycle:lifecycle-viewmodel-compose --configuration debugRuntimeClasspath
```

Trên macOS/Linux, sử dụng `./gradlew` thay cho `.\gradlew.bat`. Tên `debugRuntimeClasspath` thường có trong module Android có biến thể `debug`; nếu dự án dùng product flavors, cấu hình có thể mang tên khác. Dùng tên cấu hình thực tế của module khi kiểm tra.

Phân biệt:

- **Requested version:** giá trị trong TOML (hoặc constraints).
- **Selected version:** giá trị Gradle thực sự quyết định trên một classpath.
- **Dependency locking:** cơ chế riêng của Gradle để ghi nhận/khóa phiên bản đã giải quyết; Version Catalog tự nó **không phải lockfile**.

Thực hành quản lý phiên bản tốt là nâng cấp **có chủ đích**, kiểm tra thay đổi dependency graph, build biến thể Debug và Release khi phù hợp, rồi chạy kiểm thử ứng dụng trên thiết bị. Đặc biệt cần đối chiếu AGP – Gradle – JDK – Kotlin – Compose Compiler, cùng yêu cầu `minSdk`/`compileSdk` của Room, WorkManager và các thư viện AndroidX.

## 8. Lỗi thường gặp và cách khoanh vùng

| Triệu chứng | Nguyên nhân cần kiểm tra | Cách xử lý |
| --- | --- | --- |
| `Unresolved reference: libs` | Tệp TOML chưa được nhận diện, đặt sai vị trí, chưa Sync hoặc build script ở build độc lập như `buildSrc`. | Kiểm tra `gradle/libs.versions.toml`, Sync; cấu hình import riêng cho build phụ nếu cần. |
| `Unresolved reference: room` | Alias khác cách viết hoặc truy cập sai nhóm. | So `androidx-room-runtime` với `libs.androidx.room.runtime`; kiểm tra tên vừa đổi sau Sync. |
| `Invalid catalog definition` hoặc lỗi phân tích TOML | Trùng khóa, sai cú pháp TOML, `version.ref` trỏ tới khóa không tồn tại, alias không hợp lệ. | Kiểm tra đúng bảng, dấu ngoặc và tên version được tham chiếu. |
| `Plugin ... was not found` | Sai plugin ID/phiên bản hoặc thiếu repository cho plugin. | Kiểm tra `[plugins]`, `pluginManagement.repositories` và kết nối tới repository. |
| `Could not find androidx....` | Sai tọa độ Maven, thiếu `google()`, hoặc version không tồn tại trong repository. | Xem `[libraries]`, repository và số phiên bản được phát hành. |
| `Could not resolve ... because no version was specified` | Thư viện bỏ `version` nhưng chưa có BOM hoặc constraints có hiệu lực. | Với Compose, thêm `implementation(platform(libs.androidx.compose.bom))`; với thư viện khác, khai báo version phù hợp. |
| Lỗi khi nâng AGP/Kotlin | Phiên bản plugin, Gradle Wrapper, JDK hoặc compiler không tương thích; AGP 9 xung đột plugin Kotlin Android cũ. | Đối chiếu bảng tương thích chính thức và các plugin được áp dụng; nâng theo nhóm tương thích. |
| Build chạy nhưng thư viện khác bản khai báo | Xung đột dependency bắc cầu, BOM hoặc constraints ảnh hưởng selected version. | Chạy `dependencies` và `dependencyInsight` cho đúng configuration. |

**Không giải quyết bằng cách xóa toàn bộ cache Gradle ngay lập tức.** Trước tiên đọc thông báo lỗi, xác định đó là lỗi cú pháp catalog, alias, kết nối repository, plugin hay dependency graph để xử lý đúng nguyên nhân.

Một số giới hạn cần nhớ:

- Catalog không lưu được mọi thuộc tính cấu hình dependency (ví dụ quy tắc `exclude`, `classifier` và `capabilities` theo cách thông thường). Các cấu hình đặc biệt vẫn đặt trong build script.
- Catalog không tự cài plugin, không tự thêm thư viện vào module, không tạo repository, không kiểm tra lỗ hổng bảo mật hoặc khả năng tương thích.
- Không lưu thông tin bí mật như API key, token hay thông tin ký ứng dụng vào `libs.versions.toml`. Catalog chỉ dành cho tọa độ và phiên bản công khai.
- Một dự án đa module thường nên bắt đầu với **một** catalog nhất quán; chỉ tạo thêm catalog khi có nhu cầu tổ chức riêng rõ ràng.

## 9. Thực hành: đưa thư viện dùng chung vào catalog

**Bối cảnh:** Ứng dụng Kotlin/Compose có module `app` dùng ViewModel và Room, module `sync` dùng WorkManager để thực hiện tác vụ đồng bộ khi có mạng. Hiện tại hai module khai báo dependency bằng chuỗi:

```kotlin
// app/build.gradle.kts
dependencies {
    implementation("androidx.room:room-runtime:2.8.5")
}

// sync/build.gradle.kts
dependencies {
    implementation("androidx.work:work-runtime-ktx:2.11.2")
}
```

Yêu cầu:

1. Viết các mục TOML cần thiết trong `[versions]` và `[libraries]` để quản lý riêng phiên bản Room và WorkManager.
2. Viết lại hai khối `dependencies` bằng alias sinh từ catalog.
3. Nếu nâng `room` từ `2.8.5` lên một phiên bản khác có chủ đích, hãy chỉ rõ chỗ nào cần đổi và hai bước xác minh cần làm trước khi chấp nhận thay đổi.
4. Giải thích vì sao thêm alias vào catalog chưa tự thêm Room vào classpath của `app`.

### Tự đối chiếu sau khi làm

Một lời giải cho bước 1 và 2:

```toml
[versions]
room = "2.8.5"
work = "2.11.2"

[libraries]
androidx-room-runtime = { module = "androidx.room:room-runtime", version.ref = "room" }
androidx-work-runtime-ktx = { module = "androidx.work:work-runtime-ktx", version.ref = "work" }
```

```kotlin
// app/build.gradle.kts
dependencies {
    implementation(libs.androidx.room.runtime)
}

// sync/build.gradle.kts
dependencies {
    implementation(libs.androidx.work.runtime.ktx)
}
```

Khi nâng Room, chỉ thay giá trị `room` trong `[versions]` sau khi kiểm tra phiên bản đích. Sau đó **Sync/build** để kiểm tra plugin, repository và khả năng giải quyết dependency; tiếp tục chạy kiểm thử DAO/database (nếu có) và kiểm tra trên thiết bị phù hợp. Alias chỉ là khai báo danh mục; module phải sử dụng nó trong cấu hình `dependencies` tương ứng. Nếu module Room sử dụng annotation processor, ví dụ chưa bao gồm bước khai báo KSP và compiler.

## Ghi nhớ

**Version Catalog = nơi quản lý tên và phiên bản yêu cầu; build script = nơi quyết định module áp dụng plugin và thư viện nào; Gradle dependency resolution = nơi chọn dependency thực tế.** Khi áp dụng cho Android, hãy dùng `libs.versions.toml` làm nguồn khai báo dùng chung, kết hợp Compose BOM đúng chỗ, luôn kiểm tra tương thích của bộ công cụ và dùng `dependencyInsight` khi kết quả giải quyết khác dự kiến.

### Tài liệu tham khảo chính thức

- [Gradle — Version Catalogs](https://docs.gradle.org/current/userguide/version_catalogs.html): cấu trúc TOML, alias, bundle, plugin, giới hạn và quy tắc giải quyết phiên bản.
- [Android Developers — Migrate your build to version catalogs](https://developer.android.com/build/migrate-to-catalogs): quy trình chuyển khai báo thư viện/plugin trong dự án Android.
- [Android Developers — Use a Bill of Materials (Compose)](https://developer.android.com/develop/ui/compose/bom): vai trò Compose BOM và cách dùng với catalog.
- [Android Developers — Set up the Compose Compiler Gradle plugin](https://developer.android.com/develop/ui/compose/setup-compose-dependencies-and-compiler): plugin Compose Compiler cho Kotlin 2.x.
- [Android Developers — Migrate to built-in Kotlin](https://developer.android.com/build/migrate-to-built-in-kotlin): thay đổi plugin Kotlin khi dùng AGP 9.x.
- [Android Developers — About Android Gradle plugin](https://developer.android.com/build/releases/about-agp): bảng tương thích công cụ và yêu cầu cho Android API.
