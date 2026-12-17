# Đọc cấu hình Kotlin DSL của dự án và module ứng dụng

Khi mở một dự án Android dùng Kotlin và Jetpack Compose, bạn có thể thấy nhiều tệp có đuôi `.gradle.kts`. Có tệp ở **thư mục gốc**, có tệp trong **`app/`**, có tệp `settings.gradle.kts` và một bảng `libs.versions.toml`. Nếu không biết mỗi tệp trả lời câu hỏi nào, người học dễ thêm dependency sai chỗ, sửa nhầm phiên bản plugin hoặc tin rằng `compileSdk` quyết định Android tối thiểu được hỗ trợ.

Bài học thuộc chương **Cấu hình bản dựng** trong lộ trình **ANDROID_APPLICATION_DEVELOPMENT**: xây dựng ứng dụng Android bằng **Kotlin và Jetpack Compose**, dùng **ViewModel/Flow**, **Room**, **WorkManager**, kiểm thử trên thiết bị và phát hành qua **Google Play**. Trọng tâm là **đọc hiểu Kotlin DSL** của *dự án* và *module ứng dụng*: xác định chỗ khai báo, chỗ áp dụng, các lớp cấu hình và cách lần theo một giá trị tới bản build cuối cùng.

> **Nguyên tắc đọc:** `settings.gradle.kts` xác định cấu trúc build/repositories; `build.gradle.kts` ở gốc thường khai báo plugin chung; `app/build.gradle.kts` áp plugin và cấu hình Android/app/dependencies; `gradle/libs.versions.toml` đặt tên các phiên bản/plugin/library dùng lại. Không phải dự án nào cũng tổ chức giống hệt nhau. Luôn đọc **dự án thực tế và phiên bản AGP thực tế**, không đoán chỉ từ tên tệp.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **project/root** với **module `:app`** trong một build Android.
2. Tìm đúng vai trò của `settings.gradle.kts`, root `build.gradle.kts`, module `build.gradle.kts`, Gradle Wrapper, `gradle.properties` và `libs.versions.toml`.
3. Giải thích phần đuôi `.kts` và phân biệt Kotlin DSL với Groovy DSL.
4. Đọc `pluginManagement.repositories` và `dependencyResolutionManagement.repositories` mà không nhầm hai loại repositories.
5. Hiểu `rootProject.name` và `include(":app")`.
6. Đọc `plugins { alias(...) apply false }` trong root file.
7. Phân biệt **đăng ký plugin/version** và **thực sự áp plugin cho một module**.
8. Đọc `plugins` của module ứng dụng và xác định `com.android.application`.
9. Nhận ra khác biệt cấu hình **AGP 8.x + Kotlin Android plugin** và **AGP 9.0+ built-in Kotlin**.
10. Đọc các khóa `namespace`, `applicationId`, `compileSdk`, `minSdk`, `targetSdk` và lý giải từng khóa.
11. Hiểu `versionCode` và `versionName` khi phát hành cập nhật.
12. Đọc `buildTypes`, `debug`, `release` và ý nghĩa `isMinifyEnabled`.
13. Biết product flavors có thể tạo ra nhiều variants như `demoDebug`, `prodRelease`.
14. Đọc `buildFeatures { compose = true }` và vai trò Compose Compiler Gradle plugin trên Kotlin 2.x.
15. Phân biệt Compose BOM với phiên bản Kotlin/Compose Compiler/AGP.
16. Đọc `dependencies` và các configuration như `implementation`, `api`, `testImplementation`, `androidTestImplementation`, `debugImplementation`, `ksp`.
17. Nhận biết dependency Room runtime khác Room compiler/code generation.
18. Biết vị trí khai báo WorkManager, Lifecycle và Compose UI.
19. Phân biệt Java source/target compatibility, JVM target và JDK chạy Gradle.
20. Đọc version catalog TOML và lần theo một alias tới Maven coordinate thật.
21. Phát hiện các lỗi cấu hình thường gặp trước khi build: sai nơi khai báo, plugin không tương thích, thiếu repository, thiếu Compose compiler, scope sai.
22. Hiểu tại sao thay `targetSdk` không đồng nghĩa hỗ trợ Android thấp hơn.
23. Đọc cấu hình signing/release một cách an toàn mà không để lộ khóa.
24. Nêu đúng command/task Gradle cần kiểm trong bài tập, nhưng không nhầm tệp cấu hình với kết quả build đã chạy.
25. Phân tích một bộ tệp giả lập để trả lời các câu hỏi về phiên bản SDK, package, variant, dependencies và cách phát hành.

## 2. Mô hình trong đầu: Gradle nhìn một ứng dụng Android như thế nào?

**Gradle** điều phối công việc build và dependency; **Android Gradle Plugin (AGP)** cung cấp Android DSL, tạo tasks xây APK/AAB; **Kotlin/Compose tooling** biên dịch Kotlin và Compose; các thư viện như Room/WorkManager được tải thành dependencies.

```mermaid
flowchart TD
    A["Gradle Wrapper: chọn phiên bản Gradle"] --> B["settings.gradle.kts: cấu trúc, repositories"]
    B --> C["Root build.gradle.kts: plugin declarations chung"]
    C --> D["app/build.gradle.kts: plugins và Android DSL"]
    E["gradle/libs.versions.toml: plugin/library aliases"] --> C
    E --> D
    D --> F["Gradle + AGP: cấu hình các variants và tasks"]
    F --> G["Kotlin/Compose/R8/Resources/Manifest"]
    G --> H["APK / AAB để kiểm thử hoặc phát hành"]
```

### 2.1. Khác biệt project và module

- **Project (build root)**: thư mục chứa `settings.gradle.kts`, `gradlew`, root `build.gradle.kts`. Có thể chứa nhiều modules.
- **Module `:app`**: nơi áp plugin `com.android.application`, chứa AndroidManifest, mã Compose, resources, test code và cấu hình để tạo ứng dụng.
- **Module `:core:data`**: một Android/Kotlin library tùy chọn. Nó thường không có `applicationId` riêng để cài app; app có thể phụ thuộc `implementation(project(":core:data"))`.
- **Gradle task path**: `:app:assembleDebug` có nghĩa chạy task `assembleDebug` trên module `:app`, không có nghĩa tệp cấu hình phải đặt ở project root.

### 2.2. “Cấu hình” không phải “mã chạy trên điện thoại”

Câu lệnh `android { compileSdk = 35 }` được Gradle thực thi khi cấu hình build trên máy phát triển/CI; không phải một dòng chạy trong `MainActivity` trên điện thoại. Phân biệt **build-time DSL** với **runtime Kotlin application code** để tránh cố đọc `Context`/ViewModel trong Gradle scripts.

## 3. Cây thư mục mẫu của dự án Notebook

```text
Notebook/
├── settings.gradle.kts
├── build.gradle.kts
├── gradle.properties
├── local.properties
├── gradlew
├── gradlew.bat
├── gradle/
│   ├── libs.versions.toml
│   └── wrapper/
│       ├── gradle-wrapper.properties
│       └── gradle-wrapper.jar
├── app/
│   ├── build.gradle.kts
│   ├── proguard-rules.pro
│   └── src/
│       ├── main/
│       │   ├── AndroidManifest.xml
│       │   ├── java/com/example/notebook/
│       │   └── res/
│       ├── test/
│       └── androidTest/
└── core/
    └── data/
        ├── build.gradle.kts
        └── src/
```

Cây trên là **mẫu hướng dẫn**, không tuyên bố bạn đang có đúng các thư mục đó. Một dự án Compose thuần có thể đặt mã ở `src/main/kotlin/` thay vì `java/`; cả hai đều có thể chứa Kotlin sources tùy cấu hình. Một dự án đơn module có thể hoàn toàn không có `core/`.

### 3.1. Chỗ mở đầu khi được hỏi về build

| Câu hỏi | Nơi đọc đầu tiên | Đọc tiếp khi cần |
| --- | --- | --- |
| Dự án có các modules nào? | `settings.gradle.kts` | Tree modules. |
| Gradle tìm plugins ở đâu? | `pluginManagement.repositories` trong settings | Plugin/dependency management rules. |
| Tìm libraries ở đâu? | `dependencyResolutionManagement.repositories` | Version catalogs, module dependencies. |
| AGP đang dùng phiên bản nào? | Root `plugins` hoặc `libs.versions.toml` | Gradle/plugin compatibility. |
| App dùng `compileSdk` bao nhiêu? | `app/build.gradle.kts` → `android` | Convention plugins nếu có. |
| Android tối thiểu là mấy? | `app/build.gradle.kts` → `defaultConfig.minSdk` | Product flavor overrides. |
| Package dùng để cài Play là gì? | `defaultConfig.applicationId` | `applicationIdSuffix`/flavors. |
| Compose có được bật không? | `buildFeatures.compose` và plugins | Compose compiler plugin, Kotlin version. |
| Room được thêm ở scope nào? | Module `dependencies` | Catalog `libraries`, KSP plugin. |
| Ký bản release ở đâu? | `android.signingConfigs`, build type (nếu dùng) | Secret provider/CI config; không mở file chứa khóa. |
| Build bằng Gradle mấy? | `gradle/wrapper/gradle-wrapper.properties` | AGP/Gradle/JDK requirements. |

## 4. Kotlin DSL là gì và đọc như thế nào?

`Kotlin DSL` sử dụng cú pháp Kotlin để viết build scripts. Tệp có đuôi `.gradle.kts`, trong khi Groovy DSL thường là `.gradle`.

```kotlin
// Kotlin DSL
android {
    namespace = "com.example.notebook"
    compileSdk = 35
}
```

Dạng Groovy thường thấy:

```groovy
// Groovy DSL — để nhận diện, không trộn vào file .kts
android {
    namespace 'com.example.notebook'
    compileSdk 35
}
```

### 4.1. Những dấu hiệu cú pháp

- `=` gán giá trị cho property trong Kotlin DSL.
- Chuỗi dùng dấu nháy kép `"..."`.
- Block `plugins { ... }`, `android { ... }`, `dependencies { ... }` là DSL blocks do Gradle/plugins cung cấp, không phải Kotlin classes của app.
- `getByName("release")` chọn phần tử đã tồn tại trong container, không tự tạo bản release mới.
- `create("prod") { ... }` hoặc `register(...)` có thể tạo đối tượng/biến thể tùy DSL.
- `alias(libs.plugins.android.application)` tham chiếu một **plugin alias**, không phải package Kotlin `libs`.
- `implementation(libs.androidx.room.runtime)` là một **configuration dependency**, không phải hàm thư viện Room chạy trong app.
- `apply false` nói plugin được khai báo/resolve trong build nhưng không áp dụng tại project hiện tại.

### 4.2. Kotlin script chạy ở phía Gradle

Một tệp `.kts` có thể chứa `val`, `if`, function calls và references tới Gradle API. Nhưng không phải mọi Kotlin code trong ứng dụng có thể gọi ở đó; classpath và lifecycle của **Gradle build script** khác source code Android.

### 4.3. Đọc trước khi sửa

Không copy cú pháp Groovy `minifyEnabled true` vào Kotlin DSL. Và không sửa một file có convention plugin chỉ vì snippet trên Internet khác; cần hiểu **nguồn cấu hình thực có hiệu lực** trong project.

## 5. `settings.gradle.kts`: Gradle biết modules và repositories

Một cấu hình dễ nhận diện:

```kotlin
pluginManagement {
    repositories {
        google()
        mavenCentral()
        gradlePluginPortal()
    }
}

dependencyResolutionManagement {
    repositoriesMode.set(
        RepositoriesMode.FAIL_ON_PROJECT_REPOS
    )
    repositories {
        google()
        mavenCentral()
    }
}

rootProject.name = "Notebook"
include(":app")
include(":core:data")
```

Đây là **settings snippet minh họa**. `RepositoriesMode` cần type/API Gradle phù hợp; code được đặt trong `settings.gradle.kts`, không phải trong `MainActivity.kt`.

### 5.1. `pluginManagement.repositories`

Hỏi: “Gradle tra/tải **plugins** dùng trong `plugins { }` ở đâu?” `google()` cho AGP, `gradlePluginPortal()` cho nhiều Gradle plugins, `mavenCentral()` cho các artifacts trong plugin resolution.

### 5.2. `dependencyResolutionManagement.repositories`

Hỏi: “Gradle tìm **libraries** như Compose, Room, WorkManager ở đâu?” Đây là phần repositories cho dependency resolution ở các modules (trong mô hình tập trung). Không thể nhìn thấy `google()` ở đây rồi suy mọi plugin đều được resolve từ đây.

### 5.3. `RepositoriesMode.FAIL_ON_PROJECT_REPOS`

Đây là chính sách Gradle nhằm hạn chế modules tự khai repository riêng ngoài nơi tập trung. Nếu module `:app` cố khai `repositories { ... }`, build có thể báo lỗi. Không “sửa nhanh” bằng cách xóa chính sách nếu nhóm đang kiểm soát supply chain; kiểm nơi Gradle yêu cầu khai báo repo.

### 5.4. `include(":app")`

`include(":app")` đưa module `:app` vào build. File `app/build.gradle.kts` dù tồn tại vẫn không mặc nhiên là module của build nếu settings không include hoặc có cấu hình đặc biệt. `include(":core:data")` ứng với module path `:core:data`, không đồng nghĩa một Maven coordinate.

### 5.5. `rootProject.name`

Đặt tên build root để hiển thị trong IDE/log; không phải `applicationId` cài đặt và không phải tên hiển thị của app trên launcher.

### 5.6. Phiên bản catalog mặc định

Với cấu trúc chuẩn, Gradle tự nhận catalog mặc định `gradle/libs.versions.toml` dưới tên `libs`. Một project có thể định nghĩa thêm version catalogs hoặc tên khác trong settings; hãy đọc cấu hình thực, không giả định mọi alias bắt đầu bằng `libs` nếu team đã đổi.

## 6. Root `build.gradle.kts`: nơi khai báo plugins chung

Một mẫu thường thấy:

```kotlin
// build.gradle.kts ở thư mục gốc
plugins {
    alias(libs.plugins.android.application) apply false
    alias(libs.plugins.android.library) apply false
    alias(libs.plugins.compose.compiler) apply false
    alias(libs.plugins.ksp) apply false
}
```

Mẫu giả định version catalog có bốn aliases tương ứng. **AGP 9.0+** trong ví dụ này dùng built-in Kotlin cho Android modules; phần `plugins` vì vậy **không khai `org.jetbrains.kotlin.android`**. Nếu dự án bạn đọc vẫn dùng AGP 8.x, pattern có thể khác (xem mục 12).

### 6.1. Vì sao có `apply false`?

Nếu plugin áp dụng ngay trên root project, root `build.gradle.kts` có thể bị yêu cầu cấu hình Android module dù root không phải app/library. `apply false` cho phép khai version/giải quyết plugin ở cấp build để modules dùng lại, **không apply vào root**.

### 6.2. `apply false` có tải plugin mà chưa build app không?

Nó tham gia plugin resolution ở mức build, nhưng không kích hoạt Android plugin để biến root thành app. Không đồng nghĩa plugin đã được áp lên mọi module. Để biết `:app` có plugin hay không, **mở `app/build.gradle.kts` và đọc block `plugins` của nó**.

### 6.3. Root script không phải nơi khai tất cả app dependencies

Nhiều dự án đặt khai báo phiên bản plugin tại root, còn Room/Compose/WorkManager dependencies nằm trong `app/build.gradle.kts` hoặc library modules cần chúng. Đừng thêm `implementation(libs.androidx.room.runtime)` vào root chỉ vì root có `plugins`. Một multi-project build có thể dùng convention plugins hoặc `subprojects { ... }`, nhưng cần nhận diện đó là pattern riêng, không mặc định.

### 6.4. Có thể không có root `plugins` không?

Có. Một dự án dùng `build-logic`/convention plugins, version catalogs đặc biệt, legacy `buildscript` hoặc composite builds có thể có root khác đáng kể. Bài này dạy cách **theo vết nguồn cấu hình**, không yêu cầu mọi dự án refactor về cùng một template.

## 7. Module ứng dụng `app/build.gradle.kts`: nơi các giá trị Android có hiệu lực

Ví dụ **mô hình đọc** của một module `:app` dùng AGP 9.x và Kotlin built-in, có Compose, Room, WorkManager. Các alias phải được định nghĩa trong version catalog, và versions phải phù hợp toolchain trước khi build thực tế.

```kotlin
plugins {
    alias(libs.plugins.android.application)
    alias(libs.plugins.compose.compiler)
    alias(libs.plugins.ksp)
}

android {
    namespace = "com.example.notebook"
    compileSdk = 35

    defaultConfig {
        applicationId = "com.example.notebook"
        minSdk = 26
        targetSdk = 35
        versionCode = 1
        versionName = "1.0"
        testInstrumentationRunner =
            "androidx.test.runner.AndroidJUnitRunner"
    }

    buildTypes {
        getByName("release") {
            isMinifyEnabled = true
            proguardFiles(
                getDefaultProguardFile(
                    "proguard-android-optimize.txt"
                ),
                "proguard-rules.pro"
            )
        }
    }

    buildFeatures {
        compose = true
    }

    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }
}

dependencies {
    implementation(platform(libs.androidx.compose.bom))
    androidTestImplementation(platform(libs.androidx.compose.bom))

    implementation(libs.androidx.activity.compose)
    implementation(libs.androidx.compose.ui)
    implementation(libs.androidx.compose.material3)
    implementation(libs.androidx.lifecycle.runtime.compose)

    implementation(libs.androidx.room.runtime)
    implementation(libs.androidx.room.ktx)
    ksp(libs.androidx.room.compiler)

    implementation(libs.androidx.work.runtime.ktx)

    testImplementation(libs.junit)
    androidTestImplementation(libs.androidx.compose.ui.test.junit4)
    debugImplementation(libs.androidx.compose.ui.tooling)
}
```

### 7.1. Đọc thành ba tầng

1. **`plugins`:** Module này là một Android app, bật Compose compiler plugin, và có code generation bằng KSP.
2. **`android`:** Định nghĩa package/SDK/release variant/Compose feature/Java compatibility.
3. **`dependencies`:** Module cần các libraries nào ở compile/runtime/test và annotation/code processing.

### 7.2. Đây là mẫu mang tính giải thích

- `compileSdk=35`, `minSdk=26`, `targetSdk=35` và versionCode 1 là **giá trị học tập**, không phải khuyến nghị phát hành vào một thời điểm cụ thể. Dự án thật phải theo yêu cầu Play/SDK/toolchain hiện hành.
- Version catalog chưa được liệt kê đầy đủ ở đoạn này; xem mục 8.
- Các dependency và plugin versions phải được kiểm tra tương thích; không có Gradle/Android tests nào được chạy khi soạn bài.
- Đoạn code là một **mảnh Gradle đọc hiểu**, không chứa mọi cấu hình signing, unit test, Hilt, Room schema và plugin ecosystem cần cho sản phẩm hoàn chỉnh.

### 7.3. Module nào cần `com.android.application`?

Thông thường chỉ module tạo **ứng dụng cài đặt**. Các module tái sử dụng code Android resources sử dụng `com.android.library`; Kotlin/JVM modules có plugin khác. Không copy `applicationId` hay `versionCode` vào mỗi library module.

## 8. `libs.versions.toml`: từ alias sang phiên bản thật

Khi thấy `alias(libs.plugins.android.application)`, câu hỏi tiếp theo là: “Alias này trỏ tới plugin ID và version nào?” Với default catalog, xem `gradle/libs.versions.toml`.

Mẫu **rút gọn để giải thích**, các phiên bản dưới đây là mốc minh họa và **không phải bảng phiên bản chuẩn cho mọi thời điểm**:

```toml
[versions]
agp = "9.0.1"
kotlin = "2.2.10"
composeBom = "2026.01.00"
activityCompose = "1.12.2"
lifecycle = "2.10.0"
room = "2.8.4"
work = "2.11.0"
junit = "4.13.2"
ksp = "2.2.10-2.0.2"

[plugins]
android-application = { id = "com.android.application", version.ref = "agp" }
android-library = { id = "com.android.library", version.ref = "agp" }
compose-compiler = { id = "org.jetbrains.kotlin.plugin.compose", version.ref = "kotlin" }
ksp = { id = "com.google.devtools.ksp", version.ref = "ksp" }

[libraries]
androidx-compose-bom = { module = "androidx.compose:compose-bom", version.ref = "composeBom" }
androidx-compose-ui = { module = "androidx.compose.ui:ui" }
androidx-compose-material3 = { module = "androidx.compose.material3:material3" }
androidx-activity-compose = { module = "androidx.activity:activity-compose", version.ref = "activityCompose" }
androidx-lifecycle-runtime-compose = { module = "androidx.lifecycle:lifecycle-runtime-compose", version.ref = "lifecycle" }
androidx-room-runtime = { module = "androidx.room:room-runtime", version.ref = "room" }
androidx-room-ktx = { module = "androidx.room:room-ktx", version.ref = "room" }
androidx-room-compiler = { module = "androidx.room:room-compiler", version.ref = "room" }
androidx-work-runtime-ktx = { module = "androidx.work:work-runtime-ktx", version.ref = "work" }
junit = { module = "junit:junit", version.ref = "junit" }
androidx-compose-ui-test-junit4 = { module = "androidx.compose.ui:ui-test-junit4" }
androidx-compose-ui-tooling = { module = "androidx.compose.ui:ui-tooling" }
```

**Quan trọng:** Đoạn TOML minh họa cấu trúc và một mốc plugin để dễ đọc; các versions thực tế và khả năng kết hợp AGP/Kotlin/KSP/AndroidX có thể khác. Khi đem vào dự án, phải đối chiếu tài liệu release/requirements và chọn một bộ phiên bản đã được build/test. Một dependency mới có thể không tồn tại ở mốc ví dụ hoặc có `minSdk` yêu cầu cao hơn. Bài này **không xác nhận mẫu đã build thành công**.

### 8.1. Cách alias được ánh xạ

- `[plugins] android-application` → `libs.plugins.android.application` → plugin ID `com.android.application` và version từ `agp`.
- `[plugins] compose-compiler` → `libs.plugins.compose.compiler` → plugin ID `org.jetbrains.kotlin.plugin.compose`.
- `[libraries] androidx-room-runtime` → `libs.androidx.room.runtime` → Maven coordinate `androidx.room:room-runtime`.
- `[libraries] androidx-room-compiler` → `libs.androidx.room.compiler` → `ksp(...)`; **khác runtime**.
- `androidx-compose-ui` không đặt version trực tiếp bởi `platform(libs.androidx.compose.bom)` cung cấp version alignment cho nhóm Compose artifacts hỗ trợ.

### 8.2. Vì sao TOML không đủ để biết dependency đã được dùng?

Catalog **chỉ định nghĩa aliases**; nếu `app/build.gradle.kts` không gọi `implementation(libs.androidx.room.runtime)` thì việc alias tồn tại không tự thêm Room vào app. Ngược lại, một module khác có thể dùng alias này dù `:app` không dùng trực tiếp.

### 8.3. Không đoán alias từ tên Maven

Alias được **team đặt**, không nhất thiết trùng Maven group/artifact. Ví dụ `roomRuntime` cũng có thể là tên alias hợp lệ nếu được định nghĩa. Hãy mở catalog và đọc `module`, `version.ref`.

### 8.4. Plugin ID không phải Maven library

`id = "com.android.application"` là plugin; `module = "androidx.room:room-runtime"` là thư viện. Cùng dùng TOML nhưng thuộc hai namespace và được gọi qua `alias(...)` hoặc `implementation(...)` với trách nhiệm khác nhau.

## 9. `namespace` và `applicationId`: gần giống nhưng không đồng nghĩa

Trong đoạn module:

```kotlin
android {
    namespace = "com.example.notebook"

    defaultConfig {
        applicationId = "com.example.notebook"
    }
}
```

- **`namespace`:** Java/Kotlin package của mã được tạo ra như `R`/`BuildConfig` (nếu tính năng tương ứng được bật) và cách AGP tổ chức code namespace của module; đây không phải ID dùng để cài ứng dụng.
- **`applicationId`:** định danh ứng dụng trên thiết bị và Google Play, liên quan installation/update identity và quyền phân phối. Trong app module, manifest merger có thể thiết lập package của manifest kết quả từ app ID theo AGP.
- Một dự án thường để hai giá trị giống nhau, nhưng **có thể khác**. Thay `namespace` không tự đổi ứng dụng trên Play; thay `applicationId` có thể khiến Android xem đó là app khác.

### 9.1. Ví dụ tách namespace và package

```kotlin
android {
    namespace = "com.example.notebook.internal"

    defaultConfig {
        applicationId = "com.example.notebook"
    }
}
```

Ở đây source/gen code có namespace `com.example.notebook.internal`, nhưng APK/AAB được nhận diện bằng `com.example.notebook`. Không dùng `package` trong file Kotlin để suy Play app ID.

### 9.2. `applicationIdSuffix` có thể thay ID của debug variant

```kotlin
android {
    defaultConfig {
        applicationId = "com.example.notebook"
    }

    buildTypes {
        getByName("debug") {
            applicationIdSuffix = ".debug"
        }
    }
}
```

Khi đó debug có thể cài song song release, vì effective ID là `com.example.notebook.debug`. Không nhầm package debug với app production; backend auth, Firebase app registration, deep links và testing cần map đúng app ID.

### 9.3. Thứ tự ưu tiên phải xét toàn bộ variant

`defaultConfig` cung cấp giá trị cơ sở; product flavors/build types có thể override hoặc thêm suffix. Đừng chỉ đọc dòng `applicationId` ở defaultConfig rồi khẳng định effective ID của mọi APK.

## 10. `compileSdk`, `minSdk`, `targetSdk`: ba câu hỏi khác nhau

```kotlin
android {
    compileSdk = 35

    defaultConfig {
        minSdk = 26
        targetSdk = 35
    }
}
```

| Thuộc tính | Câu hỏi | Không có nghĩa |
| --- | --- | --- |
| **`compileSdk`** | Dùng API level nào để **biên dịch** Android framework references? | App chỉ chạy trên API đó. |
| **`minSdk`** | Phiên bản Android tối thiểu mà app tuyên bố hỗ trợ cài/chạy? | App tự hoạt động chính xác trên mọi thiết bị ≥ mức đó. |
| **`targetSdk`** | App hướng tới mức behavior/platform policy nào khi chạy? | Tự cài được xuống Android thấp hơn hoặc tự nâng compile API. |

### 10.1. Ví dụ đọc nhanh

`minSdk=26` → app được cấu hình hỗ trợ từ Android API 26 trở lên. `compileSdk=35` → build có thể tham chiếu API của SDK 35 khi có guard phù hợp. `targetSdk=35` → app opt in vào hành vi/security restrictions liên quan target API 35. Điều này **không bảo đảm code chạy được trên API 26** nếu bạn gọi API mới không có guard.

### 10.2. Ví dụ runtime version guard

```kotlin
if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU) {
    // Gọi API chỉ có từ Android 13/API 33
    // với các permission/contract phù hợp.
} else {
    // Fallback cho thiết bị cũ được hỗ trợ.
}
```

Đây là logic **runtime source**, không đặt trong build script. `compileSdk` đủ mới giúp biên dịch references, nhưng **kiểm runtime** vẫn cần khi APIs không có trên các thiết bị cũ.

### 10.3. Google Play target API policy

Yêu cầu `targetSdk` của Google Play thay đổi theo thời gian, loại thiết bị và mốc phát hành. Không lấy `targetSdk=35` trong ví dụ rồi kết luận luôn hợp lệ vào ngày phát hành tương lai. Kiểm Play Console policy hiện hành trước upload.

## 11. `versionCode` và `versionName` khi update

```kotlin
defaultConfig {
    versionCode = 7
    versionName = "1.2.0"
}
```

- **`versionCode`:** số nguyên dùng để so phiên bản cập nhật/distribution; một bản mới trên Play cần tuân quy tắc versionCode cao hơn các bản phù hợp đã phát hành. Không chỉ đổi versionName.
- **`versionName`:** chuỗi thân thiện với người dùng để mô tả phiên bản như `1.2.0`. Không tự xác định thứ tự update.
- **Version of AGP:** phiên bản build plugin trong catalog/root; không phải app `versionCode`.
- **Gradle Wrapper version:** phiên bản tool Gradle; không phải app version.

### 11.1. Tại sao có bốn “version” khác nhau?

| Tên version | Ví dụ | Nơi thường tìm |
| --- | --- | --- |
| App code | `7` | `defaultConfig.versionCode` hoặc variant config. |
| App name | `1.2.0` | `defaultConfig.versionName` hoặc variant config. |
| AGP | `9.0.1` | Plugin alias/config. |
| Gradle | Ví dụ `9.x` | Wrapper distribution URL. |
| Kotlin/Compose compiler | Ví dụ `2.2.10` | Kotlin/Compose plugin versions. |
| Room | Ví dụ `2.8.x` | Library alias. |

Không có lý do để chúng cùng tăng theo một chuỗi số. Mỗi hệ thống có compatibility rules riêng.

## 12. AGP 9.0+ built-in Kotlin khác mẫu AGP 8.x

Đây là **điểm phải đọc theo toolchain**, không trộn nguồn hướng dẫn cũ và mới.

### 12.1. AGP 9.0+ hiện đại

Từ Android Gradle Plugin 9.0, Kotlin support cho Android modules được AGP **tích hợp và bật mặc định**. Vì vậy một module app dùng Kotlin **không cần áp** `org.jetbrains.kotlin.android`/`kotlin-android` như một plugin riêng, khi built-in Kotlin đang bật.

Ví dụ nhận diện:

```kotlin
// AGP 9.0+ module, built-in Kotlin enabled:
plugins {
    alias(libs.plugins.android.application)
    alias(libs.plugins.compose.compiler)
}
```

**Compose Compiler Gradle plugin** vẫn là plugin riêng khi dùng Kotlin 2.x/Compose; không nhầm built-in Kotlin với việc tự động không cần Compose compiler configuration.

### 12.2. AGP 8.x hoặc dự án chưa migrate

Một dự án sử dụng AGP 8.x và Kotlin 2.x thường có:

```kotlin
// Chỉ là pattern cho project AGP 8.x:
plugins {
    alias(libs.plugins.android.application)
    alias(libs.plugins.kotlin.android)
    alias(libs.plugins.compose.compiler)
}
```

Trong catalog, `kotlin-android` sẽ trỏ `org.jetbrains.kotlin.android`. Khi nâng lên AGP 9.0 với built-in Kotlin, giữ plugin này **có thể dẫn tới lỗi plugin conflict/duplicate Kotlin extension**. Đọc migration guide thay vì chỉ nâng AGP version.

### 12.3. Không tắt built-in Kotlin để né lỗi mãi mãi

AGP 9.x có cơ chế migration/opt-out trong một số hoàn cảnh. Đó là đường chuyển tiếp và có tác động tương thích. Khi tiếp nhận dự án, **đọc `gradle.properties` và các convention plugins** để biết built-in Kotlin thực sự đang bật hay opt-out. Không tự đổi flag khi chưa biết mọi module/plugins đã migrate hay chưa.

### 12.4. Nguồn phiên bản

Tài liệu chính thức: [Migrate to built-in Kotlin](https://developer.android.com/build/migrate-to-built-in-kotlin) và [AGP 9.0 release notes](https://developer.android.com/build/releases/agp-9-0-0-release-notes). Các plugin APIs thay đổi theo AGP; bài học dạy **nhận diện** chứ không khẳng định một snippet duy nhất chạy trên mọi version.


## 13. `buildFeatures { compose = true }` và Compose Compiler

Trong Android module dùng Jetpack Compose, thường cần:

```kotlin
android {
    buildFeatures {
        compose = true
    }
}
```

`compose = true` bật hỗ trợ liên quan Compose ở Android Gradle Plugin. Nhưng **không phải một dependency UI**: để hiển thị `Text`, `LazyColumn` hoặc Material 3, app vẫn cần `implementation(...)` cho các libraries tương ứng.

### 13.1. Compose Compiler plugin có phải Compose BOM không?

Không:

| Thành phần | Đóng vai trò | Ví dụ nơi khai báo |
| --- | --- | --- |
| **Compose Compiler Gradle plugin** | Tích hợp compiler xử lý `@Composable` với Kotlin toolchain. | `plugins { alias(libs.plugins.compose.compiler) }`. |
| **Compose BOM** | Đồng bộ version nhóm Compose UI/runtime/foundation/material artifacts hỗ trợ. | `implementation(platform(libs.androidx.compose.bom))`. |
| **Compose UI dependency** | Cung cấp các classes/functions UI. | `implementation(libs.androidx.compose.ui)`. |
| **Material3 dependency** | Cung cấp Material Design 3 composables. | `implementation(libs.androidx.compose.material3)`. |
| **Activity Compose** | Tích hợp Compose với Activity (ví dụ `setContent`). | `implementation(libs.androidx.activity.compose)`. |

Tăng BOM **không tự đổi Kotlin compiler version**, và thêm compiler plugin **không tự thêm Material 3** vào classpath.

### 13.2. Kotlin 2.0+ và Compose Compiler Gradle plugin

Tài liệu Compose cho Kotlin 2.0+ hướng dẫn dùng plugin `org.jetbrains.kotlin.plugin.compose` với version **phù hợp Kotlin**. Với pattern AGP9 built-in Kotlin, không nên giữ đồng thời các thiết lập Composer cũ chỉ vì một tutorial AGP8 hướng dẫn như vậy.

Đọc catalog:

```toml
[versions]
kotlin = "2.2.10"

[plugins]
compose-compiler = { id = "org.jetbrains.kotlin.plugin.compose", version.ref = "kotlin" }
```

Ở module:

```kotlin
plugins {
    alias(libs.plugins.compose.compiler)
}

android {
    buildFeatures {
        compose = true
    }
}
```

Đây là cấu trúc cần nhận diện. Tính tương thích với phiên bản AGP, JDK và Compose libraries thực vẫn cần kiểm trước khi nâng cấp.

### 13.3. Nhận biết hướng dẫn cũ

Một số project Kotlin/Compose cũ có:

```kotlin
android {
    composeOptions {
        // kotlinCompilerExtensionVersion = "..."
    }
}
```

Đối với Kotlin 2.0+ sử dụng Compose Compiler Gradle plugin, cách điều khiển compiler đã thay đổi; không copy `kotlinCompilerExtensionVersion` từ một bài cũ rồi vừa bật plugin mới vừa ép phiên bản extension cũ. Khi đọc repo legacy, cần xác định version Kotlin và theo tài liệu migration phù hợp.

### 13.4. Compose BOM không thay version của tất cả AndroidX

BOM chỉ quản lý một tập Compose artifacts. Các libraries `androidx.activity:activity-compose`, `androidx.lifecycle:lifecycle-runtime-compose`, Room và WorkManager có thể có version **riêng**, không nằm trong Compose BOM. Tránh viết “BOM tự đồng bộ toàn bộ Jetpack”.

## 14. `platform(libs.androidx.compose.bom)` trong dependencies

Trong module:

```kotlin
dependencies {
    implementation(platform(libs.androidx.compose.bom))
    androidTestImplementation(platform(libs.androidx.compose.bom))

    implementation(libs.androidx.compose.ui)
    implementation(libs.androidx.compose.material3)
    androidTestImplementation(libs.androidx.compose.ui.test.junit4)
}
```

### 14.1. Vì sao có `platform(...)`?

BOM khai báo constraints/versions tương thích cho các Compose libraries nó quản lý. `platform(...)` đưa constraints đó vào **configuration** có khai báo. Để `androidTest` cũng nhận constraints khi test sử dụng Compose artifacts, mẫu có `androidTestImplementation(platform(...))` riêng.

### 14.2. Nếu chỉ khai BOM mà không khai `ui`?

App **không tự có** mọi Compose library. BOM cung cấp version alignment, còn `implementation(libs.androidx.compose.ui)` yêu cầu module UI thực. Đừng suy rằng import `androidx.compose.material3.Text` sẽ hoạt động chỉ nhờ `platform(libs.androidx.compose.bom)`.

### 14.3. Nếu version catalog đặt version riêng cho Compose UI?

Gradle có thể resolve theo rules/constraints/conflicts, nên cần kiểm resolved dependency graph, không chỉ đọc catalog rồi kết luận chính xác version cuối. Tốt hơn nên sử dụng một chính sách version management nhất quán và tránh overrides ngoài ý muốn.

### 14.4. Test scope cũng cần đọc

Nếu Compose UI test dùng `ui-test-junit4` nhưng không có `androidTestImplementation`, build tests có thể báo unresolved symbols dù app production build được. Không “sửa” bằng cách chuyển toàn bộ test libraries sang `implementation` vì sẽ đưa dependency test vào runtime app.

## 15. Java 17, Kotlin compiler target và JDK chạy Gradle

Một cấu hình có thể chứa:

```kotlin
android {
    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }
}
```

### 15.1. Cần phân biệt ba lớp

- **Java source compatibility:** Cú pháp Java source được phép khi biên dịch Java code.
- **Java target compatibility:** Bytecode target của Java compilation trước khi Android build tool xử lý.
- **Kotlin JVM target:** JVM bytecode target của Kotlin compiler. Tên DSL khác giữa toolchain/Kotlin plugin versions; không giả định chỉ cần đổi `compileOptions` là Kotlin target sẽ tự đúng trong mọi project.
- **Gradle runtime JDK:** JDK thực sự chạy Gradle/AGP trên máy phát triển/CI; phải đáp ứng yêu cầu của version AGP đang dùng.

### 15.2. Khi đọc AGP 9 built-in Kotlin

Kotlin settings có thể được AGP quản lý qua built-in Kotlin DSL hoặc Kotlin compiler tooling; cấu hình `kotlinOptions { jvmTarget = "17" }` từ legacy project có thể không phù hợp. Theo **migration to built-in Kotlin**, dự án cần chuyển sang cách cấu hình `compilerOptions`/Kotlin DSL mà version đang hỗ trợ.

Không copy một block `kotlin { compilerOptions { ... } }` không tương thích vào mọi project rồi coi build failure là do Kotlin source. Hãy xem toolchain docs và build script thực tế.

### 15.3. JDK 17 không phải `minSdk=17`

Một project cấu hình Java target 17 có thể chạy trên Android API 26 (nếu AGP/desugaring/runtime APIs được cấu hình phù hợp). `JavaVersion.VERSION_17`, JDK Gradle và `minSdk` là ba đại lượng khác nhau. Không viết “Java 17 nghĩa Android 17”.

### 15.4. JDK version có cần giống AGP major version?

Không. AGP 9 không có nghĩa phải cài JDK 9; AGP yêu cầu một hoặc vài mức JDK được hỗ trợ theo release notes. Xem **AGP/Gradle compatibility table** để chọn đúng, không đoán từ số version.

## 16. `dependencies`: hiểu configuration trước khi đọc tên library

Một module có thể khai báo:

```kotlin
dependencies {
    implementation(libs.androidx.room.runtime)
    implementation(libs.androidx.work.runtime.ktx)
    testImplementation(libs.junit)
    androidTestImplementation(libs.androidx.compose.ui.test.junit4)
    debugImplementation(libs.androidx.compose.ui.tooling)
    ksp(libs.androidx.room.compiler)
}
```

### 16.1. Bảng scope đọc nhanh

| Configuration | Ý nghĩa chính | Ví dụ |
| --- | --- | --- |
| **`implementation`** | Dependency cho implementation/module; không phơi dependency như API transitive đối với consumers theo cách `api` làm. | Room runtime, WorkManager. |
| **`api`** | Library module phơi types cần thiết ở public API cho consumers; dùng có cân nhắc. | Library công bố public model type của dependency. |
| **`compileOnly`** | Cần khi compile, không đóng gói như runtime dependency thông thường. | Một annotation/compile contract phù hợp. |
| **`runtimeOnly`** | Chỉ cần ở runtime, không là compile API. | Một provider được load runtime theo contract. |
| **`testImplementation`** | JVM/local unit tests trong `src/test`. | JUnit, kotlin-test, fake libraries. |
| **`androidTestImplementation`** | Instrumented/device tests trong `src/androidTest`. | Compose UI test, AndroidX Test. |
| **`debugImplementation`** | Dependency chỉ cho debug variants. | Compose UI tooling/debug helpers. |
| **`releaseImplementation`** | Dependency chỉ cho release (nếu cấu hình hỗ trợ/được dùng). | Release-specific adapter. |
| **`ksp`** | Symbol-processing/code-generation dependency do KSP plugin cung cấp. | Room compiler. |

**Lưu ý:** `api` chỉ dùng ở các plugins/configurations có hỗ trợ (thường Android/Kotlin library modules), và nên hiểu **API exposure** hơn là “dependency tốt hơn implementation”.

### 16.2. `implementation` không đồng nghĩa runtime-only

`implementation` thường tham gia cả compile/runtime dependency path của module. `runtimeOnly` là một configuration khác. Không suy rằng `implementation` sẽ “chỉ chạy lúc runtime”.

### 16.3. `ksp` không tương đương `implementation`

Room compiler là code generation tool. Nếu chỉ thêm:

```kotlin
implementation(libs.androidx.room.compiler)
```

thì app không có nghĩa đã cấu hình KSP để generate `@Database`/DAO implementation. Trong pattern KSP, cần áp plugin KSP **và** khai `ksp(libs.androidx.room.compiler)`. Chi tiết về KSP/Room xem mục 17.

### 16.4. Đọc `project(":core:data")`

```kotlin
dependencies {
    implementation(project(":core:data"))
}
```

Đây là **project dependency** trong cùng multi-project build. Cần `include(":core:data")` (hoặc mechanism phù hợp trong settings) và module đó có build logic hợp lệ; khác với Maven coordinate `group:artifact:version`.

### 16.5. Đừng thêm mọi library vào `:app`

Nếu `core:data` đóng gói Room repository và DAO, có thể khai Room ở module đó; `:app` chỉ phụ thuộc module. Ngược lại, nếu `:app` trực tiếp dùng `Room.databaseBuilder` và `@Database`, app có thể cần các dependencies tương ứng. **Scope theo nơi code được compile**, không copy toàn bộ dependency từ tutorial vào tất cả modules.

## 17. Room: vì sao có runtime, KTX và KSP compiler?

Một ứng dụng Notebook có entities `NoteEntity`, `NoteDao` và `NotebookDb`:

```kotlin
@Database(
    entities = [NoteEntity::class],
    version = 1
)
abstract class NotebookDb : RoomDatabase() {
    abstract fun notes(): NoteDao
}
```

Trong `app/build.gradle.kts` nếu Room được định nghĩa ngay trong `:app`:

```kotlin
plugins {
    alias(libs.plugins.android.application)
    alias(libs.plugins.ksp)
}

dependencies {
    implementation(libs.androidx.room.runtime)
    implementation(libs.androidx.room.ktx)
    ksp(libs.androidx.room.compiler)
}
```

**Đây là phần trích riêng để tập đọc, không thay `plugins` và `dependencies` hoàn chỉnh ở mục 7**. Nếu app có Compose, Compose Compiler plugin cũng cần được áp theo toolchain.

### 17.1. Đọc theo ba vai trò

- `room-runtime`: Room database runtime/annotations/APIs.
- `room-ktx`: các Kotlin extensions/coroutine helpers tùy phiên bản Room (một số chức năng đã được hợp nhất vào runtime ở phiên bản mới).
- `room-compiler`: compile-time processor tạo code implementation; dùng trong `ksp(...)` với KSP plugin.

### 17.2. Room entities trong library module

Nếu `NoteDao`/`@Database` nằm trong `:core:data`, thì module đó thường là nơi cần Room compiler/KSP; `:app` không nhất thiết phải chạy processor cho generated database code của library. Hãy đọc Gradle files của **module sở hữu annotations/source**, không đoán theo tên app.

### 17.3. KSP plugin version tương thích Kotlin

KSP là compiler plugin và sự tương thích có thể thay đổi theo Kotlin/AGP. Nếu update Kotlin/AGP, kiểm KSP release matrix/documentation; đừng tự lấy bất cứ KSP artifact mới nhất rồi ghép với Kotlin cũ. Nếu thấy `Unresolved reference: ksp`, trước tiên kiểm module có áp KSP plugin.

### 17.4. Room schema và migrations là phần khác với việc khai dependency

`version = 1` ở `@Database` không liên quan `versionCode=1` của ứng dụng. Room schema version tăng theo thay đổi schema, và migration phải được kiểm tra để không mất note chưa sync. Một dòng Gradle Room dependency **không tự tạo migration**.

## 18. WorkManager: thư viện runtime khác WorkRequests đã chạy

```kotlin
dependencies {
    implementation(libs.androidx.work.runtime.ktx)
}
```

Dòng này cung cấp APIs để ứng dụng sử dụng WorkManager/Kotlin coroutine integration. Nó **không tự tạo lịch công việc** hoặc đồng bộ note. Runtime Kotlin app vẫn phải xây `Worker`/`WorkRequest`/`enqueueUniqueWork` và policy tương ứng.

### 18.1. WorkManager không nằm trong Gradle plugins

`work-runtime-ktx` là library qua `implementation(...)`, không phải plugin `alias(libs.plugins.workmanager)`. Vì vậy nếu người học tìm một plugin WorkManager trong `plugins` mà không thấy, điều đó **không chứng minh app chưa dùng WorkManager**.

### 18.2. Khi dùng Hilt/DI

Một app có thể thêm libraries `work-hilt`/`hilt-work` và KSP/compiler của Hilt tùy stack. Hãy đọc plugin/dependency and initialization setup theo module và phiên bản, không tự khẳng định mọi `CoroutineWorker` sẽ được WorkManager tạo với constructor custom mà không có `WorkerFactory`.

### 18.3. Kết hợp offline-first

WorkManager retry theo scheduling/constraints; Room giữ source of truth/outbox. Việc ghi:

```kotlin
implementation(libs.androidx.work.runtime.ktx)
```

**không bảo đảm** mọi bản nháp sẽ được đồng bộ. Test riêng Room transaction, idempotency, network constraints và process death.

## 19. `buildTypes`: đọc debug và release

```kotlin
android {
    buildTypes {
        getByName("debug") {
            applicationIdSuffix = ".debug"
            isDebuggable = true
        }

        getByName("release") {
            isMinifyEnabled = true
            proguardFiles(
                getDefaultProguardFile(
                    "proguard-android-optimize.txt"
                ),
                "proguard-rules.pro"
            )
        }
    }
}
```

### 19.1. `debug` và `release` là build types

Android app plugin thường có sẵn `debug` và `release`. `getByName(...)` lấy một build type hiện có để cấu hình, không biến file name thành build type mới. Ngoài ra, project có thể tạo các kiểu riêng như `benchmark` tùy nhu cầu.

### 19.2. `isMinifyEnabled = true`

Bật R8 code shrinking/optimization/obfuscation cho variant khi build phù hợp. Bản release có thể sinh tệp `mapping.txt` tại `app/build/outputs/mapping/<variant>/`; muốn đọc crash obfuscated của bản đã phát hành cần lưu **mapping đúng của chính binary** cùng release artifacts.

### 19.3. `proguardFiles(...)`

Đọc default optimized rules và file `proguard-rules.pro` chứa rules của app. Đây **không** phải signing key hoặc đường dẫn Keystore. Một keep rule rộng có thể giảm hiệu quả optimize; đọc source/test thực tế trước khi thay.

### 19.4. `isDebuggable` và build của người dùng

Debug build dễ test hơn nhưng hành vi khác release optimized. Không lấy thành công của `assembleDebug` làm bằng chứng chắc chắn `bundleRelease` sẽ pass các đường Room/reflection/Worker. Cần test ít nhất một build release-like minified theo policy.

### 19.5. Resource shrinking không đồng nghĩa code shrinking

Một DSL property như `isShrinkResources` liên quan loại bỏ resources không dùng, thường phối hợp với code shrinking theo yêu cầu AGP. Không nhầm nó với `isMinifyEnabled`, cũng không tuyên bố chỉ bật shrinkResources là có Java/Kotlin mapping.

## 20. `productFlavors` và build variants

App thương mại có thể có flavors `demo` và `prod`:

```kotlin
android {
    flavorDimensions += "environment"

    productFlavors {
        create("demo") {
            dimension = "environment"
            applicationIdSuffix = ".demo"
        }
        create("prod") {
            dimension = "environment"
        }
    }
}
```

Khi ghép hai flavors với hai build types, thường có variants:

| Flavor | Build type | Variant | Application ID giả định |
| --- | --- | --- | --- |
| demo | debug | `demoDebug` | `com.example.notebook.demo.debug` nếu debug suffix `.debug`. |
| demo | release | `demoRelease` | `com.example.notebook.demo`. |
| prod | debug | `prodDebug` | `com.example.notebook.debug`. |
| prod | release | `prodRelease` | `com.example.notebook`. |

Bảng giả định default `applicationId=com.example.notebook` và debug suffix `.debug`. Dự án thực có thể override flavor/build type/config nên effective ID có thể khác.

### 20.1. Nơi đọc target release

Để biết release đưa lên Play là `prodRelease` hay `release`, không dựa vào tên “release” chung chung: đọc product flavors, buildTypes, pipeline và Gradle tasks. `:app:bundleProdRelease` (khi variant tồn tại) không tương đương `:app:bundleDemoRelease`.

### 20.2. Flavor dimension là gì?

Khi có nhiều dimensions như `environment` và `tier`, Android Gradle Plugin ghép tổ hợp thành variants theo rules. `flavorDimensions` cũng ảnh hưởng priority merge. Cần xem đầy đủ code thực, không đoán chỉ từ một `create("prod")`.

### 20.3. Effective configuration có thể được override

Một `targetSdk` hoặc `applicationIdSuffix` ở flavor có thể sửa effective variant. Nếu team dùng convention plugin hoặc build logic theo môi trường CI, phải tìm **điểm cuối giá trị được tính**, không chỉ nhìn một dòng `defaultConfig` rồi kết luận.

## 21. `signingConfigs`, build outputs và Google Play

Bản `release` trên Google Play cần quy trình signing phù hợp (upload key/Play App Signing tùy setup), versionCode tăng hợp lệ, và build artifacts chuẩn. Kotlin DSL có thể chứa:

```kotlin
android {
    signingConfigs {
        create("release") {
            // Không hardcode password/key vào Git.
            // Production: lấy từ secret provider/CI.
        }
    }
    buildTypes {
        getByName("release") {
            // signingConfig = signingConfigs.getByName("release")
        }
    }
}
```

**Đây là skeleton minh họa**, không phải signing config có thể dùng trực tiếp. Không chỉ đọc thấy `create("release")` mà kết luận artifact đã được ký đúng; cần biết build type sử dụng config nào và kiểm output từ release pipeline.

### 21.1. Phân biệt những thứ liên quan phát hành

| Giá trị | Nơi thường nằm | Chức năng |
| --- | --- | --- |
| `applicationId` | Module DSL | Định danh ứng dụng. |
| `versionCode`/`versionName` | `defaultConfig` và overrides | Định danh update/hiển thị version. |
| Signing config | Module DSL hoặc CI | Chọn cơ chế ký artifact. |
| `isMinifyEnabled` | Build type | Bật code shrinking/obfuscation. |
| `mapping.txt` | Build output | Retrace crashes của đúng binary. |
| AAB/APK | Build output | Phân phối/cài đặt. |
| Play Console release track | Play/CI workflow | Kênh người dùng nhận phiên bản. |

### 21.2. Không lưu signing secrets trong source

`local.properties`, `gradle.properties`, variables hoặc CI secrets có thể được dùng theo policy, nhưng **không commit upload keystore/private signing keys/passwords** lên Git. `local.properties` thường là thông tin máy cục bộ như `sdk.dir`; nó không nên trở thành kho bí mật công khai. Khi bài tập cần nhìn signing config, xem cấu trúc DSL, không yêu cầu đọc hoặc in secret value.

## 22. Gradle Wrapper: phiên bản công cụ nào chạy build?

Các tệp thường gặp:

```text
gradlew
gradlew.bat
gradle/wrapper/gradle-wrapper.properties
gradle/wrapper/gradle-wrapper.jar
```

Trong `gradle-wrapper.properties`, có thể thấy:

```properties
distributionUrl=https\://services.gradle.org/distributions/gradle-9.1.0-bin.zip
```

Đường trên là **giá trị mẫu**, không chứng minh bản Gradle đó tương thích với AGP/Kotlin/plugin của một project bất kỳ. Wrapper giúp mọi người và CI dùng phiên bản Gradle tương đối nhất quán, thay vì dựa vào Gradle tự cài global.

### 22.1. Bốn lớp cần tương thích

```text
Gradle Wrapper version
    ↕ compatibility
Android Gradle Plugin version
    ↕ compatibility
Gradle runtime JDK
    ↕ compatibility
Kotlin / Compose Compiler / KSP toolchain
```

Ngoài ra, AndroidX library versions có yêu cầu compileSdk/minSdk hoặc metadata/toolchain; kiểm release notes khi nâng.

### 22.2. Đọc `distributionUrl` không giải thích mọi lỗi Gradle

Nếu một plugin API không hỗ trợ AGP mới, chỉ thay Wrapper chưa chắc giải quyết. Ngược lại nếu Gradle quá cũ so với AGP, build có thể fail trước cả khi compile Kotlin. Cần đối chiếu **cặp AGP–Gradle–JDK** từ tài liệu chính thức.

## 23. `gradle.properties` và `local.properties`

Ví dụ ``gradle.properties` phổ biến:

```properties
org.gradle.jvmargs=-Xmx2048m -Dfile.encoding=UTF-8
android.useAndroidX=true
```

- `org.gradle.jvmargs` cấu hình JVM cho **Gradle daemon/build process**, không phải heap của app chạy trên điện thoại.
- `android.useAndroidX` cấu hình AndroidX support trong build.
- Project có thể có properties dành cho CI, build cache, Kotlin/KSP/AGP compatibility; đọc tài liệu đúng plugin/version trước khi thay.
- `local.properties` thường ghi local SDK location, có thể là file ignore của máy; không nên phụ thuộc vào đường dẫn tuyệt đối của một máy trong CI.

### 23.1. Đừng nhầm Gradle heap với memory leak Android

`org.gradle.jvmargs=-Xmx2048m` đặt giới hạn JVM khi Gradle chạy trên máy phát triển, **không** có nghĩa Android app sẽ xin 2 GiB RAM hoặc chạy hiệu năng giống máy đó. Memory app có cơ chế/limits khác.

### 23.2. Secrets và Gradle properties

Có thể dùng Gradle providers/CI secret stores để đưa signing credentials một cách kiểm soát, nhưng cần tránh:
- Commit secrets vào `gradle.properties` được Git track.
- In key passwords trong task logs.
- Truyền credentials bằng arguments/commands bị lưu lịch sử không kiểm soát.
- Chèn secret vào `BuildConfig` trong APK nếu nó phải giữ bí mật.
- Mở file machine-local khác không thuộc phạm vi được cấp quyền chỉ để “xem thử”.

## 24. Gradle xử lý cấu hình và tasks như thế nào?

Một cách hiểu đơn giản:

1. **Initialization/settings**: biết những projects/modules nào tham gia, plugin/dependency repositories và catalogs.
2. **Configuration**: áp plugins; đánh giá Gradle DSL; đăng ký cấu hình variants/tasks.
3. **Execution**: khi chọn task, Gradle chạy những tasks liên quan theo dependency graph để tạo outputs.

### 24.1. Đi từ script tới một file AAB

```mermaid
flowchart LR
    S["settings.gradle.kts"] --> P["Root/plugin resolution"]
    P --> A["app/build.gradle.kts"]
    A --> V["prodRelease variant"]
    V --> C["Compile Kotlin + Compose"]
    C --> R["Resources + R8 + packaging/signing pipeline"]
    R --> O["AAB/APK output + mapping"]
```

Sơ đồ giản lược; thực tế tasks có thể chạy song song, incremental/cache và thứ tự phụ thuộc DAG phức tạp hơn.

### 24.2. Task tên thường gặp

| Task hoặc lựa chọn | Ý nghĩa | Giới hạn cần nhớ |
| --- | --- | --- |
| `:app:tasks` | Xem tasks module có. | Task list thay theo plugins/versions. |
| `:app:assembleDebug` | Xây APK debug nếu variant tồn tại. | Không test release minification. |
| `:app:assembleRelease` | Xây outputs release theo cấu hình. | Tên task khác nếu flavors/tổ hợp. |
| `:app:bundleRelease` | Xây AAB release nếu cấu hình hỗ trợ. | Không tự upload Play. |
| `:app:bundleProdRelease` | Xây AAB variant prodRelease nếu có. | Không là tên universal. |
| `:app:testDebugUnitTest` | Chạy local unit tests cho debug variant. | Không chạy instrumented tests trên máy. |
| `:app:connectedDebugAndroidTest` | Chạy Android instrumented tests trên thiết bị/emulator nối. | Cần device/environment. |
| `:app:dependencies` | In dependency graph của cấu hình được chỉ định/khả dụng. | Không tự chứng minh app runtime đúng. |
| `:app:dependencyInsight` | Điều tra vì sao dependency/version được resolve. | Cần `--dependency` và `--configuration` phù hợp. |

### 24.3. Câu lệnh chỉ để người học nhận biết, chưa thực thi

Linux/macOS:

```bash
./gradlew :app:tasks
./gradlew :app:assembleDebug
./gradlew :app:dependencies --configuration debugRuntimeClasspath
./gradlew :app:dependencyInsight \
  --dependency androidx.room \
  --configuration debugRuntimeClasspath
```

Windows PowerShell:

```powershell
.\gradlew.bat :app:tasks
.\gradlew.bat :app:assembleDebug
.\gradlew.bat :app:dependencies --configuration debugRuntimeClasspath
```

Tên configuration/task có thể khác theo variant, AGP version và plugin. **Các lệnh là ví dụ thực hành**, không được chạy trong bước soạn nội dung. Muốn báo PASS phải chạy trên workspace hợp lệ và giữ exit code/log evidence.

### 24.4. “Sync Gradle Project” là bước xác minh, không phải chứng minh logic app

Gradle Sync thành công nghĩa cấu hình/dependencies IDE được nhận diện ở mức cần thiết; chưa đảm bảo app không crash, Room migration chính xác, WorkManager retry an toàn hay build release đã ký đúng. Cần builds/tests theo mục tiêu.

## 25. Lần theo một giá trị: từ TOML tới artifact

Cho cấu hình:

```toml
[versions]
agp = "9.0.1"

[plugins]
android-application = { id = "com.android.application", version.ref = "agp" }
```

Và root:

```kotlin
plugins {
    alias(libs.plugins.android.application) apply false
}
```

Và `:app`:

```kotlin
plugins {
    alias(libs.plugins.android.application)
}

android {
    namespace = "com.example.notebook"
    compileSdk = 35

    defaultConfig {
        applicationId = "com.example.notebook"
        minSdk = 26
        targetSdk = 35
    }
}
```

### 25.1. Các câu hỏi và lời giải

1. **Plugin thực sự được áp ở đâu?** Ở `:app`, không phải root vì root dùng `apply false`.
2. **ID plugin là gì?** `com.android.application`, theo TOML.
3. **Version plugin được khai ở đâu?** `[versions].agp`, giá trị minh họa `9.0.1`.
4. **App được định danh cài đặt là gì?** `com.example.notebook` theo `applicationId`, chưa xét flavor overrides.
5. **Compile SDK?** API 35.
6. **Min SDK?** API 26.
7. **Target SDK?** API 35.
8. **Có biết versionCode không?** Không có trong mảnh snippet này. Cần đọc phần `defaultConfig` hoàn chỉnh và build logic khác; không tự đoán.
9. **App có Compose không?** Chưa biết vì snippet chưa có `buildFeatures.compose` và Compose Compiler plugin.
10. **App có Room không?** Chưa biết vì snippet không có dependencies/source.

### 25.2. Kỹ năng cốt lõi: không tự điền phần chưa thấy

Khi người khác đưa một đoạn `build.gradle.kts`, câu trả lời đúng đôi khi là **“chưa đủ thông tin”** thay vì đoán. Ví dụ thấy `room-runtime` trong catalog mà không thấy module dependencies → chưa thể kết luận `:app` đã khai Room. Thấy `compileSdk=35` nhưng không thấy `targetSdk` → không suy target bằng 35.


## 26. Cách đọc một dự án có nhiều modules mà không lạc

Giả sử ứng dụng Notebook mở rộng:

```text
Notebook/
  settings.gradle.kts
  build.gradle.kts
  app/build.gradle.kts
  core/model/build.gradle.kts
  core/data/build.gradle.kts
  feature/editor/build.gradle.kts
```

Một tệp `:app` có thể khai:

```kotlin
dependencies {
    implementation(project(":core:model"))
    implementation(project(":core:data"))
    implementation(project(":feature:editor"))
}
```

Cần tự hỏi:

1. `settings.gradle.kts` đã `include` tất cả modules chưa?
2. `:app` là ứng dụng, còn `:feature:editor` là Android library hay dynamic feature?
3. Các modules có plugin riêng hay được áp từ convention plugin?
4. Room entities/DAO nằm ở module nào và ở đó có áp KSP/code generator không?
5. Các Compose composables nằm ở `:app` hay `:feature:editor`, module đó có Compose compiler không?
6. Code nào cần API exposure từ `:core:model`? Có phải `api` ở library module không?
7. Có dependency cycle giữa modules không?
8. Build variant được propagate/match thế nào khi modules có flavor dimension khác nhau?

### 26.1. Đừng nhầm thư mục lồng nhau với Gradle module

Một thư mục `app/src/main/java/com/example/notebook/data` **chỉ là thư mục source package**, không tự là module `:data`. Gradle modules được nhận qua settings và cấu hình build. `implementation(project(":core:data"))` trỏ vào **Gradle project path**, không trỏ tới package Kotlin `com.example.notebook.data`.

### 26.2. Có thể thấy `alias(libs.plugins.notebook.android.library)`

Khi nhóm dùng convention plugin tự tạo trong `build-logic`, alias này có thể đại diện nhiều cấu hình Kotlin/Compose/Android tập trung, không chỉ một plugin chuẩn. Để biết nó làm gì, cần đọc source plugin **khi được phép trong dự án thật**. Trong bài hiện tại, ta chỉ biết nguyên tắc: **đừng kết luận module chưa cấu hình Compose chỉ vì `buildFeatures` không xuất hiện trực tiếp trong file module**.

### 26.3. `api` ở library module có thể quan trọng

Ví dụ `:core:model` công khai:

```kotlin
interface NoteSource {
    fun notes(): kotlinx.coroutines.flow.Flow<List<Note>>
}
```

Nếu public API chứa `Flow`, library cần policy dependency hợp lý để consumer compile được. Không có công thức “luôn dùng api cho mọi library”; nhiều dependencies implementation không cần phơi ra. Dùng `api` quá rộng kéo theo dependency surface lớn, có thể làm build chậm và khó kiểm soát phiên bản.

### 26.4. Đọc trước khi chuyển code sang module mới

Khi tách Room DAO từ `:app` sang `:core:data`, phải chuyển/cấp codegen và dependency phù hợp; chỉ copy source mà không sửa module `plugins`/`dependencies` có thể làm generated classes không xuất hiện. Build script nói về **module sở hữu source**, không chỉ “thư viện ở đâu trong app”.

## 27. Bảng lỗi thường gặp khi đọc và chỉnh Kotlin DSL

Đây là **hướng chẩn đoán**, không phải lỗi đang xảy ra trên workspace người học.

| Thông báo/hiện tượng | Giả thuyết có căn cứ | Kiểm tra đầu tiên |
| --- | --- | --- |
| `Plugin [id: 'com.android.application'] was not found` | Plugin repos/versions/mạng/proxy. | `pluginManagement.repositories`, catalog plugin ID/version. |
| `Unresolved reference: libs` | Catalog không được đăng ký, name khác, script context khác. | `gradle/libs.versions.toml` và settings. |
| `Unresolved reference: android` | AGP chưa được áp ở module đang sửa. | `plugins` của module, không chỉ root `apply false`. |
| `Could not find androidx.room:room-runtime:...` | Dependency version/repository/network sai. | `dependencyResolutionManagement.repositories`, catalog module/version. |
| `Unresolved reference: ksp` | KSP plugin chưa áp/không tương thích. | `plugins { alias(libs.plugins.ksp) }` ở module cần KSP. |
| `Cannot add extension with name 'kotlin'` khi nâng AGP 9 | Built-in Kotlin và legacy Kotlin Android plugin xung đột. | AGP9 migration + plugin declarations. |
| `Unresolved reference: composeCompiler` | Compose plugin chưa áp hoặc version không hỗ trợ. | Plugin ID/Kotlin 2.x/AGP. |
| `@Composable invocations can only happen...` | Sai runtime code hoặc compiler config. | Tách lỗi code `@Composable` và plugin/compiler setup. |
| `Unresolved reference: Text` | Thiếu/nhầm Compose UI/Material dependency hoặc import. | `implementation`/BOM/import. |
| `No matching variant ...` | Flavor/build type/attributes/JDK khác. | Variant matching, library plugin configuration. |
| `Namespace not specified` | Library/app module thiếu namespace theo AGP. | `android.namespace` trong đúng module. |
| `Duplicate class ...` | Hai dependencies đưa class trùng. | `dependencies` và `dependencyInsight`. |
| `Manifest merger failed` | Manifest placeholders/permissions/app ID conflict. | Effective manifests, flavors/build types. |
| `Unsupported class file major version` | JDK/Gradle/bytecode mismatch. | Wrapper/JDK/AGP/Kotlin target. |
| `Minimum supported Gradle version is ...` | Wrapper quá cũ cho AGP. | `gradle-wrapper.properties` vs AGP compatibility. |
| `Android Gradle plugin requires Java ...` | Gradle JDK không đúng yêu cầu. | Gradle JDK setting/CI runtime JDK. |
| `compileSdkVersion is not specified` | `compileSdk` thiếu hoặc plugin/config không apply. | Module `android` và convention plugins. |
| `AAR metadata requires compileSdk ...` | Dependency yêu cầu API compile cao hơn. | Resolved library version + compileSdk/AGP requirements. |
| `minSdkVersion X cannot be smaller ...` | Dependency/library minSdk cao hơn. | Library manifest/metadata; product constraints. |
| `Manifest package differs from applicationId` | Lẫn namespace, app ID hoặc manifest expectations. | Effective ID/namespace & manifest merge. |
| `Room cannot find implementation for ...` | Codegen/KSP/processor không chạy đúng. | Room compiler scope, KSP plugin/module. |
| `NoSuchMethodException Worker` chỉ trên release | Reflection/DI/WorkerFactory hoặc R8 rules. | Minified build + WorkerFactory/keep rules. |
| `Unresolved reference: implementation` ở root | Khai dependencies ở project không có library/app configuration. | Kiểm plugin/module context, không đoán. |
| `Unknown property 'minifyEnabled'` trong `.kts` | Copy Groovy DSL sang Kotlin DSL. | `isMinifyEnabled = true` theo DSL version. |
| Gradle Sync pass nhưng Play reject AAB | Build config hợp lệ nhưng target API/version/signing/policy không đạt. | Play policy, release metadata và artifact. |
| Chạy `:app:bundleProdRelease` không có task | Không có flavor `prod`, task name khác. | `:app:tasks` và variants. |
| JVM build OOM | `org.gradle.jvmargs`/workers/daemon, project size. | Gradle memory/logs; **khác** app heap. |
| App chạy debug nhưng release crash | R8/reflection, release-specific config, signing/backend. | `buildTypes`, minified integration tests. |
| Test `androidTest` không tìm thư viện | Dependency nằm ở `testImplementation` chứ không `androidTestImplementation`. | Source set/configuration. |
| Thay `targetSdk` rồi app không cài trên Android cũ | Có thể do `minSdk`/library API/manifest restrictions. | Phân biệt minSdk và targetSdk. |

### 27.1. Quy trình chẩn đoán tám bước

1. Xác định lỗi xảy ra ở **settings**, **plugin resolution**, **configuration**, **dependency resolution**, **Kotlin compilation**, **R8/packaging**, hay **runtime**.
2. Đọc module/task được nhắc trong error, không nhầm `:app` và `:core:data`.
3. Đối chiếu actual plugin ID/version trong catalog.
4. Kiểm repositories phù hợp với **plugin** hoặc **library**.
5. Kiểm Gradle/AGP/JDK/Kotlin/KSP compatibility.
6. Đọc effective variant; tránh sửa defaultConfig rồi test nhầm flavor khác.
7. Áp một thay đổi nhỏ, giữ regression tests và không xóa dữ liệu/secret.
8. Chạy lại đúng task trên môi trường được phép và lưu log nếu thực hành; **không báo pass trước khi chạy**.

### 27.2. Không “fix” bằng cách xóa cả cache hoặc nâng mọi thứ cùng lúc

Xóa cache không chữa sai plugin ID hay thiếu `include(":app")`. Nâng Gradle, AGP, Kotlin, Compose, Room và KSP cùng lúc làm khó xác định nguyên nhân. Nên phân loại lỗi và nâng theo migration guides có kiểm chứng.

## 28. Khi cùng một thuộc tính xuất hiện nhiều nơi

Cấu hình Android được ghép từ `defaultConfig`, product flavors, build types, manifests, convention plugins và đôi khi Gradle properties/CI build logic. **Một giá trị đọc ở đoạn đầu chưa chắc là effective value cuối**.

### 28.1. Mẫu overrides

```kotlin
android {
    namespace = "com.example.notebook"
    compileSdk = 35

    defaultConfig {
        applicationId = "com.example.notebook"
        minSdk = 26
        targetSdk = 35
        versionCode = 20
    }

    flavorDimensions += "environment"
    productFlavors {
        create("demo") {
            dimension = "environment"
            applicationIdSuffix = ".demo"
            versionNameSuffix = "-demo"
        }
        create("prod") {
            dimension = "environment"
        }
    }

    buildTypes {
        getByName("debug") {
            applicationIdSuffix = ".debug"
        }
    }
}
```

### 28.2. Tự tính effective ID

| Variant | Effective ID theo cấu hình trên | Chú thích |
| --- | --- | --- |
| `demoDebug` | `com.example.notebook.demo.debug` | Suffix từ flavor và build type. |
| `demoRelease` | `com.example.notebook.demo` | Chỉ demo suffix. |
| `prodDebug` | `com.example.notebook.debug` | Chỉ debug suffix. |
| `prodRelease` | `com.example.notebook` | Không suffix. |

Câu trả lời phụ thuộc **đúng snippet**; nếu build logic khác còn override, phải tính tiếp.

### 28.3. `versionNameSuffix` không tăng `versionCode`

`versionNameSuffix="-demo"` chỉ thay display version name của variant tương ứng. Không biến `versionCode=20` thành 21 và không làm Gradle tự phát hành một bản mới. Quản lý Play update bằng effective versionCode thích hợp.

### 28.4. Source sets không phải modules

Thư mục `src/demo/` có thể chứa resources/manifest riêng cho demo flavor; `src/debug/` cho debug build type; `src/demoDebug/` cho variant cụ thể. Chúng là **source sets** trong cùng module, không phải `:demo` và `:debug` Gradle projects riêng. Đọc thứ tự merge/resources khi có conflict.

## 29. Đọc dependency graph thay vì chỉ tin khai báo

Có thể xảy ra:

```kotlin
dependencies {
    implementation(libs.androidx.room.runtime)
    implementation(libs.androidx.work.runtime.ktx)
    implementation(project(":core:data"))
}
```

Nhưng `:core:data` lại có một dependency transitively kéo phiên bản library khác. Gradle resolution có thể chọn version không đúng như người đọc nhìn ở một dòng TOML. Vì vậy:

1. Đọc explicit dependencies ở module cần điều tra.
2. Đọc dependencies của các modules nội bộ được thêm qua `project(...)` (trong thực hành repo khi được phép).
3. Xác định configuration thực của variant, ví dụ `debugRuntimeClasspath` hoặc `releaseCompileClasspath`.
4. Dùng dependency graph/insight **khi thực sự được phép chạy build**.
5. Ghi resolved version cùng lý do version selection.
6. Không tự cố định `force` hoặc exclude tùy tiện khi chưa hiểu nguyên nhân.

### 29.1. `implementation` và dependency transitive

`implementation` có thể kéo các runtime dependencies cần thiết, nhưng trong library module nó không tự phơi toàn bộ dependency như public compile API cho consumers. “Không thấy Room trong app dependencies” không đủ để kết luận app không có Room runtime nếu `:core:data` sử dụng Room và cung cấp đúng dependency edges.

### 29.2. Version catalog không cưỡng chế một phiên bản duy nhất

`libs.versions.toml` làm tập trung định nghĩa, **không phải khóa bắt buộc mọi dependency resolved**. Có thể có constraints, BOMs, transitive edges, dependency locking hoặc overrides. Khi điều tra lỗi, resolved graph là bằng chứng mạnh hơn một alias string.

### 29.3. Dependency locking và reproducibility

Nhiều dự án dùng dependency locking/verification để bảo đảm build tái lập. Đọc cấu hình thực trước khi xóa lock files hoặc thay version ranges. Bài này chỉ giới thiệu cách nhận biết; không chạy tasks thay đổi lockfiles ngoài phạm vi.

## 30. Phân biệt build-time configuration với runtime configuration

Ví dụ:

```kotlin
android {
    defaultConfig {
        applicationId = "com.example.notebook"
        versionCode = 20
    }
}
```

Đó là các giá trị Gradle dùng để tạo package metadata. Nhưng một tính năng như “người dùng đang đăng nhập account nào?” thuộc **runtime**, lấy từ session/auth repository, không đặt cứng vào module script.

### 30.1. Một số anti-pattern

- Đặt backend API secret dưới dạng plain `BuildConfig` string rồi tin nó an toàn vì app được R8 obfuscate.
- Đọc local Room database trong `settings.gradle.kts` để quyết định `minSdk`.
- Tạo WorkManager `enqueue` trong `build.gradle.kts`; WorkManager là runtime Android library.
- Dùng `versionCode` để xác định Room schema version.
- Dùng `rootProject.name` như applicationId.
- Dùng `namespace` để quyết định account/user scopes.
- Coi `org.gradle.jvmargs` là memory cap của app trên điện thoại.

### 30.2. `BuildConfig` có thể không bật mặc định như hướng dẫn cũ

Một số dự án sử dụng build-time constants qua `buildConfigField(...)`. Tùy AGP/version, `BuildConfig` generation có thể cần bật `buildFeatures { buildConfig = true }`. Nếu code báo `Unresolved reference: BuildConfig`, kiểm namespace/generated source/config và plugin version trước khi đoán thiếu Kotlin import. Đừng lưu API token bí mật vào field này.

### 30.3. Những giá trị khác trong môi trường CI

URL test/backend có thể được chọn theo flavor và buildType, nhưng **quyền truy cập** phải dựa vào server auth, không chỉ khác URL. Xem xét cách flavor configs đi vào artifact trước khi đưa test endpoint vào production.

## 31. Nâng AGP/Kotlin: đọc diff theo thứ tự có ý nghĩa

Một PR đổi từ AGP 8.x sang AGP 9.x không nên review chỉ bằng dòng:

```toml
agp = "9.0.1"
```

Cần xem:

1. Gradle Wrapper version có đúng compatibility không?
2. JDK của Gradle trên CI và local có đáp ứng không?
3. Root/plugin aliases có còn legacy Kotlin Android plugin không?
4. `:app`/library modules dùng built-in Kotlin hay opt-out?
5. Compose Compiler plugin/Kotlin version có hợp lý không?
6. KSP/Room processor và Hilt/serialization plugins tương thích không?
7. DSL cũ `kotlinOptions`/`kotlin.sourceSets` có cần migration không?
8. Các convention plugins hoặc third-party Gradle plugins đã hỗ trợ AGP 9/new DSL chưa?
9. Android DSL `namespace`/`compileSdk`/`defaultConfig` có bị override khác sau migration không?
10. Các variants/features/signing/manifest placeholders còn giống ý đồ không?
11. Code gen KSP/Room và tests có chạy thành công không?
12. Release-like minified build có được xác minh, mapping có được lưu không?

### 31.1. Dấu hiệu chuyển đổi chưa hoàn thành

Nếu AGP9 đã built-in Kotlin mà trong module vẫn thấy:

```kotlin
plugins {
    id("com.android.application")
    id("org.jetbrains.kotlin.android")
}
```

và không có opt-out/chế độ tương thích được thiết kế, đây là **cờ cần kiểm migration**. Không sửa bằng cách xóa `id("org.jetbrains.kotlin.android")` tùy tiện mà bỏ qua KSP/serialization/Compose/plugin khác; cần kiểm toàn bộ Kotlin build logic.

### 31.2. Không kết luận update thành công từ Gradle Sync

Sau khi nâng plugin, cần ít nhất build các variants quan trọng, local/instrumented tests, KSP/Room schema checks và minified release validation. Kotlin DSL được đánh giá thành công không chứng minh data migration/Worker behavior/Play readiness.

## 32. CI/CD: ai quyết định effective build configuration?

Một công ty có thể có:

```text
Source checkout: commit abc123...
Gradle Wrapper: version X
AGP: version Y
Kotlin/KSP/Compose Compiler: version set Z
Environment: CI release job
Gradle task: :app:bundleProdRelease
Artifact: app-prod-release.aab
VersionCode: 247
Application ID: com.example.notebook
R8 mapping: build/outputs/mapping/prodRelease/mapping.txt
```

Đây là **template provenance**, không phải log build đã chạy.

### 32.1. Tại sao chỉ đọc `app/build.gradle.kts` chưa đủ cho CI?

- Task được chọn xác định variant.
- CI environment có thể cấp Gradle properties hoặc version values.
- Plugin aliases và versions được resolve từ catalog/Gradle init/settings.
- Convention plugins có thể thay defaults.
- Build output tên/path khác nhau theo flavors và AGP.
- Release pipeline có thể re-sign/upload artifacts, cần checksum/provenance.

### 32.2. Cách viết báo cáo build chính xác

Một báo cáo cần phân biệt:

| Loại nhận định | Ví dụ |
| --- | --- |
| **Đọc từ source** | “Module khai `minSdk=26` trong `defaultConfig`.” |
| **Suy ra có điều kiện** | “Nếu không có flavor override, effective minSdk = 26.” |
| **Xác minh bằng build** | “Build prodRelease PASS, artifact SHA-256 đã lấy từ output thực.” |
| **Chưa xác minh** | “Chưa chạy Gradle, chưa biết resolved dependencies và exact binary.” |

Không viết `BUILD=PASS` khi chỉ mới xem snippets trong một tài liệu.

### 32.3. Mapping phải đi theo artifact

Đối với app phát hành bằng R8, thư mục `build/outputs/mapping/<variant>/mapping.txt` có thể bị ghi đè. CI cần archive đúng mapping cùng binary, versionCode/variant/commit/hashes, không dựa vào file “mới nhất” khi truy lỗi người dùng.


## 33. Bộ đề thực hành: đọc một dự án Notebook đa module

**Bộ tệp sau là fixture học tập độc lập**, không phải cấu hình từ máy người học và không mặc nhiên build được khi copy. Chỉ dùng dữ kiện trong đề; không tự thêm thuộc tính chưa xuất hiện. Các mốc version/SDK là ví dụ phải kiểm toolchain thực trước khi sử dụng production.

### 33.1. Tệp A — `settings.gradle.kts`

```kotlin
pluginManagement {
    repositories {
        google()
        mavenCentral()
        gradlePluginPortal()
    }
}

dependencyResolutionManagement {
    repositoriesMode.set(
        RepositoriesMode.FAIL_ON_PROJECT_REPOS
    )
    repositories {
        google()
        mavenCentral()
    }
}

rootProject.name = "NotebookLab"
include(":app")
include(":core:data")
```

### 33.2. Tệp B — `gradle/libs.versions.toml` (trích đoạn)

```toml
[versions]
agp = "9.0.1"
kotlin = "2.2.10"
room = "2.8.4"
work = "2.11.0"
composeBom = "2026.01.00"

[plugins]
android-application = { id = "com.android.application", version.ref = "agp" }
android-library = { id = "com.android.library", version.ref = "agp" }
compose-compiler = { id = "org.jetbrains.kotlin.plugin.compose", version.ref = "kotlin" }
ksp = { id = "com.google.devtools.ksp", version = "2.2.10-2.0.2" }

[libraries]
androidx-compose-bom = { module = "androidx.compose:compose-bom", version.ref = "composeBom" }
androidx-compose-ui = { module = "androidx.compose.ui:ui" }
androidx-room-runtime = { module = "androidx.room:room-runtime", version.ref = "room" }
androidx-room-compiler = { module = "androidx.room:room-compiler", version.ref = "room" }
androidx-work-runtime-ktx = { module = "androidx.work:work-runtime-ktx", version.ref = "work" }
```

### 33.3. Tệp C — root `build.gradle.kts`

```kotlin
plugins {
    alias(libs.plugins.android.application) apply false
    alias(libs.plugins.android.library) apply false
    alias(libs.plugins.compose.compiler) apply false
    alias(libs.plugins.ksp) apply false
}
```

### 33.4. Tệp D — `app/build.gradle.kts`

```kotlin
plugins {
    alias(libs.plugins.android.application)
    alias(libs.plugins.compose.compiler)
}

android {
    namespace = "com.example.notebook.ui"
    compileSdk = 35

    defaultConfig {
        applicationId = "com.example.notebook"
        minSdk = 26
        targetSdk = 35
        versionCode = 27
        versionName = "2.7.0"
    }

    flavorDimensions += "environment"
    productFlavors {
        create("demo") {
            dimension = "environment"
            applicationIdSuffix = ".demo"
        }
        create("prod") {
            dimension = "environment"
        }
    }

    buildTypes {
        getByName("debug") {
            applicationIdSuffix = ".debug"
        }
        getByName("release") {
            isMinifyEnabled = true
        }
    }

    buildFeatures {
        compose = true
    }
}

dependencies {
    implementation(platform(libs.androidx.compose.bom))
    implementation(libs.androidx.compose.ui)
    implementation(project(":core:data"))
    implementation(libs.androidx.work.runtime.ktx)
}
```

**Chú ý:** `isMinifyEnabled` không tự cung cấp signing config hay các rules tùy biến. Tệp D là trích đoạn và không chứa mọi dependency Compose/Hilt/Test; người học chỉ được kết luận những thứ có trong fixture.

### 33.5. Tệp E — `core/data/build.gradle.kts`

```kotlin
plugins {
    alias(libs.plugins.android.library)
    alias(libs.plugins.ksp)
}

android {
    namespace = "com.example.notebook.data"
    compileSdk = 35

    defaultConfig {
        minSdk = 26
    }
}

dependencies {
    implementation(libs.androidx.room.runtime)
    ksp(libs.androidx.room.compiler)
}
```

### 33.6. Tệp F — Gradle Wrapper (trích đoạn)

```properties
distributionUrl=https\://services.gradle.org/distributions/gradle-9.1.0-bin.zip
```

**Giới hạn đề:** Không có CI task log, AndroidManifest, signing credentials, Room schema, source app thật hoặc kết quả Gradle build nào được cung cấp. Không khẳng định bộ tệp mẫu đã được sync/build thành công.

## 34. Bốn nhiệm vụ đọc cấu hình

### 34.1. T1 — Vai trò từng tệp

1. Tệp nào quyết định project/modules tham gia build?
2. Những modules nào được include?
3. `rootProject.name` là gì? Nó có phải applicationId không?
4. Plugin và library repositories nằm ở những blocks nào?
5. `RepositoriesMode.FAIL_ON_PROJECT_REPOS` có tác dụng gì?
6. Root đăng ký `com.android.application` bằng cách nào?
7. Module nào thực sự áp dụng Android Application plugin?
8. Dùng TOML để suy plugin ID/version của alias này.
9. `:core:data` là app hay library? Dựa vào dòng nào?
10. Các tệp xây dựng sử dụng Kotlin DSL hay Groovy DSL?
11. Việc catalog chứa alias có nghĩa module tự dùng dependency không?
12. Có đủ bằng chứng các modules đã biên dịch thành công chưa?

**Đầu ra:** sơ đồ từ settings → root → module → catalog và câu trả lời có vị trí tệp/block hỗ trợ.

### 34.2. T2 — Suy Android identities và variants

1. App `namespace` và `applicationId` mặc định?
2. Compile SDK, minSdk, targetSdk?
3. `versionCode` và `versionName`?
4. Hai build types và hai product flavors là gì?
5. Kể tên bốn variants từ tổ hợp 2×2.
6. Tính effective `applicationId` của `demoDebug`, `demoRelease`, `prodDebug`, `prodRelease`.
7. Những variants nào bật `isMinifyEnabled`?
8. `compileSdk=35` có nghĩa app không cài được trên Android API26 không?
9. `namespace=com.example.notebook.ui` có làm package cài đặt thành tên đó không?
10. Có đủ chứng cứ `prodRelease` đã được ký và upload Google Play không?
11. `versionName` có được tự nối hậu tố `-demo` theo fixture không?
12. Nếu người dùng thêm `applicationIdSuffix` mới ở release, effective app ID đổi ra sao?

**Đầu ra:** bảng variants và giải thích từng giá trị đến từ block nào.

### 34.3. T3 — Compose, Room, WorkManager và KSP

1. `:app` có bật `buildFeatures.compose` không?
2. `:app` áp Compose Compiler Gradle plugin không?
3. Compose BOM ở configuration nào?
4. `:app` có trực tiếp khai Room runtime không?
5. `:app` có phụ thuộc module `:core:data` không?
6. `:core:data` khai Room runtime và compiler ở scopes nào?
7. KSP plugin được áp ở module nào?
8. App khai WorkManager dependency không?
9. Điều đó đã chứng minh WorkManager đang sync note trên thiết bị chưa?
10. Có cơ sở yêu cầu Compose Compiler plugin ở `:core:data` không?
11. `:app` có đủ dependency Material3/Activity Compose trong fixture chưa?
12. Khi code `@Database` được chuyển từ `:core:data` sang `:app`, cần đánh giá lại điều gì?

**Đầu ra:** bảng plugin/dependency/module/nguồn và điểm còn thiếu bằng chứng.

### 34.4. T4 — Review trước phát hành

1. AGP9 built-in Kotlin giải thích vì sao không thấy `org.jetbrains.kotlin.android`?
2. Compose Compiler plugin lấy version từ đâu?
3. Wrapper đang mô tả Gradle phiên bản nào?
4. Có thể khẳng định các version AGP/Kotlin/KSP/Room build thành công chưa?
5. Cần xem gì để biết signing config effective của `prodRelease`?
6. Nếu phát hành 2.7.1, thuộc tính version nào cần cập nhật?
7. Nếu bug chỉ có trên release minified, nên test gì?
8. Với crash đã obfuscate, cần lưu mapping nào?
9. Muốn biết resolved WorkManager version thực, dùng phương pháp nào?
10. Những dữ liệu nào không được in vào CI logs?
11. Khác biệt giữa Gradle Sync, assemble, instrumented test và Play upload?
12. Viết báo cáo với `READ_CHECK PASS`, `GRADLE_BUILD NOT RUN`, `PLAY_UPLOAD NOT RUN` nếu chỉ đọc snippets.

**Đầu ra:** release checklist phân biệt source-reading, inference và verified execution.

## 35. Hướng dẫn tự đối chiếu

### 35.1. Đáp án T1

1. `settings.gradle.kts`.
2. `:app` và `:core:data`.
3. `NotebookLab`; không phải applicationId.
4. `pluginManagement.repositories` cho plugins; `dependencyResolutionManagement.repositories` cho libraries.
5. Chính sách hạn chế project-level repositories, tập trung quản lý.
6. Root `build.gradle.kts` khai alias `android.application` với `apply false`.
7. `app/build.gradle.kts` áp alias không có `apply false`.
8. Catalog `android-application` → plugin ID `com.android.application`, version.ref `agp` → `9.0.1` theo fixture.
9. `:core:data` áp plugin `com.android.library`.
10. Kotlin DSL vì `.gradle.kts` và syntax.
11. Không; module phải khai dependency hoặc nhận dependency khác qua build logic.
12. **Chưa**, không có build logs.

### 35.2. Đáp án T2

| Giá trị | Theo fixture |
| --- | --- |
| App namespace | `com.example.notebook.ui` |
| Base applicationId | `com.example.notebook` |
| compileSdk | 35 |
| minSdk | 26 |
| targetSdk | 35 |
| versionCode | 27 |
| versionName | `2.7.0` |
| Flavors | `demo`, `prod` |
| Build types | `debug`, `release` |
| Minify enabled | `demoRelease`, `prodRelease` |

Effective application IDs:

| Variant | ID |
| --- | --- |
| `demoDebug` | `com.example.notebook.demo.debug` |
| `demoRelease` | `com.example.notebook.demo` |
| `prodDebug` | `com.example.notebook.debug` |
| `prodRelease` | `com.example.notebook` |

`compileSdk=35` không giới hạn cài trên API 35; `minSdk=26` mới là mức tối thiểu theo app (runtime correctness còn phải test). `namespace` không là installed ID. Fixture không có signing/upload evidence. Không có `versionNameSuffix` trong fixture nên **không được tự thêm `-demo`**. Nếu thêm suffix ở release, những variants release tương ứng có app ID thay đổi theo hiệu lực DSL.

### 35.3. Đáp án T3

- `:app` áp Android Application, Compose Compiler plugin và `compose=true`.
- Compose BOM được khai trong `implementation`; BOM không tự thêm những artifacts chưa khai.
- `:app` không trực tiếp khai Room runtime nhưng có `implementation(project(":core:data"))`.
- `:core:data` áp Android Library và KSP; Room runtime ở `implementation`, Room compiler ở `ksp`.
- WorkManager runtime KTX được khai trực tiếp ở `:app`; chưa chứng minh có Worker nào enqueue/run.
- Không có Compose sources/config trong `:core:data`, nên **chưa có lý do** áp Compose compiler tại module này.
- Fixture chưa thấy Activity Compose, Material3 hay test dependencies; không thể kết luận UI sản phẩm có đủ mọi thư viện.
- Nếu `@Database`/`@Dao` chuyển sang app, phải kiểm lại nơi chạy Room processor/KSP, Android plugin, source set và dependencies.

### 35.4. Đáp án T4

1. AGP9 có built-in Kotlin support; việc không khai Kotlin Android plugin riêng có thể đúng.
2. Alias `compose-compiler` lấy version.ref `kotlin` (fixture là `2.2.10`).
3. `gradle-9.1.0-bin.zip`.
4. Không, cần tương thích toolchain/Gradle build xác minh; số trong fixture không phải evidence.
5. Effective signing config và CI release/upload pipeline cùng output thật.
6. Cập nhật versionCode hợp lệ (và versionName theo release policy), kiểm applicationId/target API/signing.
7. Minified/release-like build và regression tests cho code affected; mapping đúng binary.
8. `mapping.txt` của chính prodRelease binary đã phát hành.
9. Resolved dependency graph/`dependencyInsight` trên configuration của variant liên quan.
10. Signing passwords/private keys, tokens, note body, credential files và dữ liệu cá nhân.
11. Sync xác nhận IDE/configuration ở mức cần thiết; assemble tạo outputs; device test chạy trên thiết bị; Play upload là hành động phân phối riêng.
12. Ghi đúng `READ_CHECK PASS` (khi đã kiểm source), `GRADLE_BUILD NOT RUN` và `PLAY_UPLOAD NOT RUN`.

### 35.5. Điểm mấu chốt

Nếu người học tìm đúng `applicationId` trong source thì đã đạt **source-reading objective**, nhưng chưa biết bản được build có đúng ID đó nếu pipeline còn overrides. Trả lời “chưa đủ thông tin” đúng nơi là một kỹ năng quan trọng, không phải sự thiếu hiểu biết.

## 36. Ma trận 36 tình huống đọc cấu hình

Đây là **ma trận dự kiến kiểm**, chưa có test Gradle/device nào được chạy chỉ nhờ viết bảng.

| Mã | Tình huống | Kết luận cần kiểm |
| --- | --- | --- |
| **BC-01** | Settings include `:app`. | `:app` thuộc build. |
| **BC-02** | Folder `core/data` tồn tại nhưng chưa include. | Không tự là module `:core:data`. |
| **BC-03** | Plugin repo không có nguồn AGP. | Kiểm `pluginManagement`. |
| **BC-04** | Library repo thiếu Google Maven. | Kiểm AndroidX dependency resolution. |
| **BC-05** | Root plugin alias `apply false`. | Root chưa apply plugin đó. |
| **BC-06** | `:app` không áp Application plugin. | `android` DSL có thể không tồn tại. |
| **BC-07** | Catalog có Room alias. | Không chứng minh Room được dùng. |
| **BC-08** | Module khai `implementation(room-runtime)`. | Có Room runtime dependency. |
| **BC-09** | Khai `ksp(room-compiler)` nhưng không áp KSP. | Codegen configuration có vấn đề. |
| **BC-10** | DAO ở `:core:data`, KSP chỉ ở `:app`. | Kiểm processor module sở hữu DAO. |
| **BC-11** | Namespace khác app ID. | Hai khái niệm khác, có thể hợp lệ. |
| **BC-12** | Root project name giống app name. | Không là installed ID. |
| **BC-13** | compileSdk35, minSdk26. | Compile API35, cài từ API26 theo khai báo. |
| **BC-14** | targetSdk35. | Target behavior/policy, không phải minSdk. |
| **BC-15** | versionName đổi nhưng versionCode giữ. | Chưa đủ để là Play update hợp lệ. |
| **BC-16** | Demo flavor thêm suffix. | Effective app ID demo khác prod. |
| **BC-17** | Debug build type thêm suffix. | Debug và release có thể cài song song. |
| **BC-18** | Release `isMinifyEnabled=true`. | Có R8 code minify path, cần mapping. |
| **BC-19** | `compose=true` nhưng không có UI libs. | Compose build feature không tự thêm UI libs. |
| **BC-20** | BOM có, Material3 dependency không có. | Không tự có Material3 API. |
| **BC-21** | Compose compiler plugin với Kotlin2. | Kiểm version alignment. |
| **BC-22** | AGP9 và legacy `kotlin-android`. | Kiểm built-in Kotlin migration. |
| **BC-23** | Wrapper quá cũ. | Đối chiếu AGP–Gradle. |
| **BC-24** | Gradle chạy sai JDK. | Đối chiếu AGP/JDK. |
| **BC-25** | Java target17, minSdk26. | Không mâu thuẫn chỉ do số khác. |
| **BC-26** | Test Compose UI ở `testImplementation`. | Cần xem `androidTestImplementation`. |
| **BC-27** | WorkManager dependency có mặt. | Chưa bảo đảm có Worker chạy. |
| **BC-28** | Custom WorkerFactory + release minify. | Test DI/constructor/keep rules. |
| **BC-29** | `RoomDatabase.version=8`. | Không là app versionCode8. |
| **BC-30** | `org.gradle.jvmargs=-Xmx2048m`. | Đặt heap Gradle, không app RAM. |
| **BC-31** | CI chạy `bundleDemoRelease`. | Không đồng nghĩa publish prodRelease. |
| **BC-32** | `local.properties` có `sdk.dir`. | Machine-specific, không portable. |
| **BC-33** | BuildConfig chứa secret. | Có thể trích từ APK; không bảo mật. |
| **BC-34** | Debug pass, release chưa thử. | Không báo release verified. |
| **BC-35** | Catalog version X, runtime resolves Y. | Xem graph/constraints. |
| **BC-36** | Chưa chạy Gradle nhưng báo BUILD PASS. | Sửa thành NOT RUN. |

### 36.1. Các kỹ năng trọng tâm

- Đúng **cấp tệp**: BC-01–06.
- Đúng **plugin/dependency scope**: BC-07–10, BC-19–22, BC-26–28.
- Đúng **identity/SDK/toolchain**: BC-11–18, BC-23–25, BC-29–30.
- Đúng **artifact/bằng chứng**: BC-31–36.

## 37. Phiếu nghiệm thu 20 mục

| Mã | Bằng chứng học viên trình bày | Kết quả |
| --- | --- | --- |
| **E01** | Vai trò settings/root/module/catalog chính xác. | PASS/FAIL/NOT RUN |
| **E02** | Kotlin DSL khác Groovy DSL. | PASS/FAIL/NOT RUN |
| **E03** | Plugin repo khác library repo. | PASS/FAIL/NOT RUN |
| **E04** | Alias plugin ra đúng ID/version. | PASS/FAIL/NOT RUN |
| **E05** | Giải thích `apply false` ở root. | PASS/FAIL/NOT RUN |
| **E06** | Chỉ ra plugin áp tại `:app`. | PASS/FAIL/NOT RUN |
| **E07** | Namespace khác app ID. | PASS/FAIL/NOT RUN |
| **E08** | Compile/min/target SDK đúng ý nghĩa. | PASS/FAIL/NOT RUN |
| **E09** | VersionCode/Name rõ vai trò. | PASS/FAIL/NOT RUN |
| **E10** | Bốn app IDs theo variants đúng. | PASS/FAIL/NOT RUN |
| **E11** | AGP9 built-in Kotlin khác AGP8 plugin. | PASS/FAIL/NOT RUN |
| **E12** | Compose compiler khác BOM. | PASS/FAIL/NOT RUN |
| **E13** | Room runtime/compiler/KSP đúng module. | PASS/FAIL/NOT RUN |
| **E14** | Biết nơi app khai WorkManager. | PASS/FAIL/NOT RUN |
| **E15** | Đọc scope implementation/test/debug/ksp. | PASS/FAIL/NOT RUN |
| **E16** | Wrapper, AGP, JDK, Kotlin versions khác nhau. | PASS/FAIL/NOT RUN |
| **E17** | Nêu release minified và mapping. | PASS/FAIL/NOT RUN |
| **E18** | Không log/commit secrets. | PASS/FAIL/NOT RUN |
| **E19** | Gradle Sync khác builds/tests/runtime. | PASS/FAIL/NOT RUN |
| **E20** | Báo trạng thái theo bằng chứng, không bịa build. | PASS/FAIL/NOT RUN |

**Quy tắc chấm:** Người học có thể PASS các mục đọc source theo đáp án, nhưng không báo **BUILD PASS**, **DEVICE TEST PASS** hay **PLAY UPLOAD PASS** khi chưa thực hành trên công cụ thật. **NOT RUN** là kết quả hợp lệ cho phần nằm ngoài môi trường học.


## 38. Câu hỏi tự kiểm tra

1. Vì sao trong một project lại có hai tệp cùng tên `build.gradle.kts`?
2. Vai trò khác nhau của `settings.gradle.kts` và root `build.gradle.kts` là gì?
3. Tệp nào thông thường khai những Gradle modules tham gia build?
4. `include(":app")` có làm app tự build ngay không?
5. `rootProject.name` có là package cài đặt không?
6. Plugin repositories có khác library repositories không?
7. `RepositoriesMode.FAIL_ON_PROJECT_REPOS` có ý nghĩa gì?
8. `.gradle.kts` khác `.gradle` ở cú pháp nào?
9. `alias(libs.plugins.android.application)` tham chiếu đâu?
10. `apply false` có nghĩa plugin đã áp cho module `:app` không?
11. Làm sao biết `:app` là application module?
12. `namespace` và `applicationId` có luôn bắt buộc giống nhau không?
13. Thay `namespace` có tự biến app thành ứng dụng mới trên Play không?
14. `applicationIdSuffix` ở debug dùng làm gì?
15. `compileSdk` quyết định điều gì?
16. `minSdk` quyết định điều gì?
17. `targetSdk` quyết định điều gì?
18. `compileSdk=35` có cấm cài trên API26 không?
19. Vì sao `targetSdk` cao không thay cho runtime API guards?
20. `versionCode` khác `versionName` như thế nào?
21. `versionCode` có là phiên bản Room database không?
22. `isMinifyEnabled=true` thường ảnh hưởng gì ở release?
23. Tệp nào cần lưu để retrace crashes của bản đã rút gọn?
24. `buildFeatures.compose=true` có tự thêm Material3 không?
25. Compose Compiler Gradle plugin khác Compose BOM ở đâu?
26. BOM có tự quản lý version Room và WorkManager không?
27. Tại sao `implementation(platform(composeBom))` không tự thêm `ui`?
28. `implementation` có là runtimeOnly không?
29. `testImplementation` có tự làm UI instrumentation test compile không?
30. `debugImplementation` có áp trong release không?
31. `api` dùng khác `implementation` trong library ở điểm nào?
32. `ksp(room-compiler)` cần plugin nào để hoạt động?
33. Vì sao Room runtime không tự tạo DAO implementation?
34. WorkManager library dependency có tự tạo Worker/enqueue không?
35. AGP 9.0+ built-in Kotlin thay đổi gì với legacy Kotlin Android plugin?
36. Kotlin 2.x Compose project thường cần plugin nào riêng?
37. `JavaVersion.VERSION_17` có nghĩa `minSdk=17` không?
38. `gradle-wrapper.properties` cho biết gì?
39. `org.gradle.jvmargs=-Xmx...` điều khiển memory Android app hay Gradle daemon?
40. Tại sao Gradle Sync PASS chưa chứng minh release AAB hoạt động?
41. Vì sao version catalog có `room-runtime` chưa đủ chứng minh `:app` dùng Room?
42. Nếu `:core:data` sở hữu `@Dao`, cần đọc build script module nào cho KSP?
43. Cần kiểm gì khi `demoRelease` và `prodRelease` có IDs khác nhau?
44. Nếu một version catalog ghi Room version X, resolved runtime chắc là X không?
45. Khi chưa chạy build hoặc test, nên báo `PASS` hay `NOT RUN` cho các bước đó?

### 38.1. Hướng dẫn làm

Không cần học thuộc toàn bộ tên property. Khi gặp một câu hỏi, lần theo **chính tệp đang cung cấp dữ kiện**, nêu giá trị và phạm vi hiệu lực, rồi nói rõ điều chưa có bằng chứng. Nếu câu hỏi dùng chữ “đã build/đã upload/chạy trên thiết bị”, source configuration đơn thuần **không đủ**.

## 39. Đáp án ngắn và lý do

1. Một file ở root cấu hình project chung; file trong module cấu hình module riêng.
2. Settings quyết định cấu trúc/repositories; root script thường khai plugin/build logic chung.
3. `settings.gradle.kts` với `include`.
4. Không; nó tham gia build, task execution là chuyện khác.
5. Không, đó là tên root build.
6. Có; `pluginManagement` resolve plugins, `dependencyResolutionManagement` resolve libraries.
7. Hạn chế project-level repositories, kiểm soát nơi resolve tập trung.
8. Kotlin DSL dùng Kotlin syntax `=`/calls, Groovy có cú pháp khác.
9. Version catalog `[plugins]`, tới plugin ID và version.
10. Không; `apply false` không áp plugin tại project đó; module phải apply riêng.
11. Module áp `com.android.application`.
12. Không; chúng có trách nhiệm khác.
13. Không; ID cài đặt được xác định bởi effective `applicationId`.
14. Thêm suffix vào package/app ID của debug variant để tách khỏi production.
15. Android API level dùng khi compile framework references.
16. API thấp nhất app khai hỗ trợ.
17. Platform behavior/compatibility target.
18. Không; minSdk và runtime guards quyết định tính cài/tương thích.
19. API mới không tồn tại trên Android cũ nếu không guard/fallback.
20. versionCode là số thứ tự update; versionName là chuỗi hiển thị.
21. Không; Room có schema version riêng.
22. R8 code shrinking/obfuscation/optimization nếu build pipeline tương ứng.
23. `mapping.txt` đúng binary/version/variant.
24. Không; phải thêm Compose libraries ở dependencies.
25. Compiler plugin tích hợp compile `@Composable`; BOM đồng bộ version Compose libraries.
26. Không, Room/WorkManager version riêng.
27. BOM chỉ cung cấp constraints, không tự thêm từng artifact.
28. Không; implementation thường dùng compile/runtime path của module.
29. Không; UI instrumented tests thường dùng `androidTestImplementation`.
30. Thông thường không; chỉ debug variants.
31. `api` expose compile API tới consumers theo công nghệ plugin hỗ trợ.
32. KSP plugin `com.google.devtools.ksp` trong module phù hợp.
33. Room cần code generator/processor được cấu hình đúng.
34. Không; runtime code vẫn cần Worker/WorkRequest/enqueue.
35. Không cần áp legacy `org.jetbrains.kotlin.android` với AGP9 built-in Kotlin bật mặc định.
36. `org.jetbrains.kotlin.plugin.compose` phù hợp Kotlin version.
37. Không; Java compilation target khác Android minSdk.
38. Distribution/version Gradle Wrapper sẽ dùng.
39. Gradle JVM process, không phải Android app heap.
40. Sync không chạy hết code/tests/R8/signing/distribution.
41. Alias có thể tồn tại nhưng module chưa khai hoặc dùng thông qua module khác.
42. `core/data/build.gradle.kts`, vì processor thường chạy tại module có annotation source.
43. Effective app ID, Firebase/backends/deep links/signing/release track đúng variant.
44. Không chắc; BOM/transitive/constraints/locking có thể ảnh hưởng resolution.
45. **NOT RUN** cho những bước chưa thực thi; source review có thể báo riêng.

### 39.1. Năm cặp khái niệm cần thuộc

| Dễ nhầm | Phân biệt một câu |
| --- | --- |
| Root `build.gradle.kts` và `app/build.gradle.kts` | Khai/điều phối ở root, áp/cấu hình Android ở app. |
| `namespace` và `applicationId` | Generated code namespace so với định danh cài ứng dụng. |
| `compileSdk` và `minSdk` | Compile framework APIs so với mức Android cài thấp nhất. |
| Compose Compiler plugin và Compose BOM | Biên dịch composables so với version alignment libraries. |
| Gradle source config và executed build | “Khai báo” khác “đã chạy và xác minh”. |

## 40. Tổng kết và nguồn tham khảo

Khi được giao đọc `build.gradle.kts` của một dự án Android, hãy làm theo thứ tự:

1. **Xem settings:** Có những modules nào; plugin repositories và library repositories ở đâu.
2. **Xem catalog:** Aliases trỏ plugin ID/library coordinate/versions nào.
3. **Xem root:** Plugins nào chỉ được đăng ký với `apply false`, có convention logic riêng không.
4. **Xem module `:app`:** Plugins thực sự áp; Android DSL và dependency scopes.
5. **Xem effective variant:** `defaultConfig` cộng flavors/buildTypes/suffixes; phân biệt app ID và namespace.
6. **Xem toolchain:** Wrapper, AGP, Gradle JDK, Kotlin/Compose Compiler/KSP compatibility.
7. **Xem các modules khác:** Room/Compose code thuộc module nào, project dependencies và codegen chạy ở đâu.
8. **Xem release:** versionCode, signing, R8 minification, mapping và Play target API policy.
9. **Chỉ kết luận những gì có bằng chứng:** Không tự suy runtime correctness từ cấu hình hay Gradle Sync.
10. **Sau khi thực sự chạy mới báo thành công:** Build/tests/artifact cần log, exit code và xác minh phù hợp.

### 40.1. Nguồn tài liệu chính thức

- [Android Developers — Configure your build](https://developer.android.com/build): cấu trúc settings/root/module Gradle scripts, SDK config và Kotlin DSL.
- [Android Developers — Android Gradle plugin release notes](https://developer.android.com/build/releases/gradle-plugin): compatibility và thay đổi DSL theo phiên bản.
- [Android Developers — AGP 9.0 release notes](https://developer.android.com/build/releases/agp-9-0-0-release-notes): built-in Kotlin và điều kiện migrate.
- [Android Developers — Migrate to built-in Kotlin](https://developer.android.com/build/migrate-to-built-in-kotlin): khác biệt AGP9 và `kotlin-android`, compiler settings.
- [Android Developers — Set up Compose Compiler Gradle plugin](https://developer.android.com/develop/ui/compose/setup-compose-dependencies-and-compiler): plugin và Compose BOM.
- [Android Developers — Manage dependencies](https://developer.android.com/build/dependencies): dependencies và Gradle configuration.
- [Android Developers — Configure build variants](https://developer.android.com/build/build-variants): build types, product flavors, source sets, variant combinations.
- [Android Developers — Configure app module](https://developer.android.com/build/configure-app-module): namespace/app ID, SDK và defaultConfig.
- [Android Developers — Shrink, obfuscate, and optimize app](https://developer.android.com/build/shrink-code): release minification và R8.
- [Android Developers — Sign your app](https://developer.android.com/studio/publish/app-signing): signing configuration và upload/app signing keys.
- [Android Developers — Room](https://developer.android.com/training/data-storage/room): runtime/database/DAO codegen.
- [Android Developers — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager): runtime/background work setup.
- [Android Developers — Test Android apps](https://developer.android.com/training/testing): unit/device/instrumentation tests.
- [Gradle User Manual — Gradle Kotlin DSL](https://docs.gradle.org/current/userguide/kotlin_dsl.html): cú pháp Kotlin DSL, type-safe accessors.
- [Gradle User Manual — Version catalogs](https://docs.gradle.org/current/userguide/version_catalogs.html): aliases, plugin/library versions.
- [Gradle User Manual — Dependency configurations](https://docs.gradle.org/current/userguide/declaring_configurations.html): cách configuration ảnh hưởng dependency scopes.
- [Gradle User Manual — Gradle Wrapper](https://docs.gradle.org/current/userguide/gradle_wrapper.html): wrapper scripts và distribution version.

### 40.2. Phạm vi và giới hạn

Tất cả code snippets, package names, module names, versionCode, SDK levels, plugin/library versions, commands và file trees trong bài đều là **dữ kiện minh họa**. Những snippet bị rút gọn không thay thế một dự án được cấu hình hoàn chỉnh; phiên bản AGP/Kotlin/KSP/Compose/Room/WorkManager cần được kiểm tra tính tương thích theo tài liệu hiện hành **trước khi chạy trên môi trường thật**. Bài này chỉ soạn và đọc cấu hình; **không có Gradle Sync, Kotlin compilation, APK/AAB build, Android tests hay Google Play upload nào được thực thi trong bước viết bài**. Khi chưa chạy kiểm chứng, phải ghi `NOT RUN` thay vì khẳng định thành công.
