# Kiểm tra tương thích giữa JDK, Kotlin, SDK và công cụ dựng ứng dụng

Khi mới tạo dự án Android bằng Kotlin và Jetpack Compose, bạn có thể viết đúng mã nguồn nhưng **Gradle Sync hoặc build vẫn thất bại**. Nguyên nhân thường không nằm ở hàm `@Composable`, ViewModel, Room hay WorkManager, mà ở việc những thành phần của **bộ công cụ dựng ứng dụng** sử dụng các phiên bản không tương thích.

Trong chương **Cấu hình bản dựng** của lộ trình **Android Application Development**, bài này hướng dẫn cách đọc các phiên bản hiện có, kiểm tra quan hệ giữa **JDK – Gradle – Android Gradle Plugin (AGP) – Kotlin – Android SDK – Compose compiler**, nhận diện lỗi và thay đổi cấu hình an toàn. Một ứng dụng có lưu trữ bằng Room, đồng bộ offline-first hoặc xử lý nền qua WorkManager cũng cần nền tảng build tương thích trước khi kiểm thử trên thiết bị, tối ưu hiệu năng hay xuất bản qua Google Play.

> **Nguyên tắc xuyên suốt:** Không có một con số “phiên bản Android” duy nhất. Mỗi công cụ tham gia một công đoạn và có các yêu cầu tương thích khác nhau. Phiên bản mới nhất của từng công cụ **không bảo đảm** chúng có thể kết hợp tùy ý.

## 1. Kết quả học tập

Sau bài này, bạn có thể:

1. Phân biệt JDK chạy Gradle, Java toolchain biên dịch mã, Kotlin compiler và SDK Android.
2. Xác định phiên bản Gradle Wrapper, AGP, Kotlin, Compose compiler, `compileSdk`, `minSdk` và `targetSdk` trong dự án.
3. Kiểm tra mối quan hệ tương thích bằng tài liệu phát hành chính thức.
4. Đọc lỗi thường gặp để biết **công cụ nào** cần thay đổi trước.
5. Dựng một cấu hình minh họa nhất quán và chạy các lệnh kiểm tra phù hợp.
6. Lên kế hoạch nâng cấp công cụ từng bước mà vẫn giữ khả năng build và kiểm thử ứng dụng.

## 2. Nhìn toàn cảnh chuỗi công cụ

Một dự án thường sử dụng các thành phần theo đường đi sau:

```mermaid
flowchart TD
    AS[Android Studio / terminal / CI] --> G[Gradle Wrapper]
    JDK[JDK chạy Gradle] --> G
    G --> AGP[Android Gradle Plugin]
    G --> KGP[Kotlin compiler và tích hợp Kotlin]
    AGP --> SDK[Android SDK Platform và Build Tools]
    KGP --> CC[Compose compiler plugin nếu dùng Compose]
    SDK --> OUT[Build APK / Android App Bundle]
    CC --> OUT
    AGP --> OUT
    OUT --> DEV[Thiết bị thật / emulator]
```

Sơ đồ đơn giản hóa quá trình build. Tùy phiên bản AGP, tích hợp Kotlin do plugin riêng cung cấp hoặc đã nằm sẵn trong AGP. Tên các tác vụ và vị trí đặt cấu hình cũng có thể khác trong dự án dùng convention plugin, Kotlin DSL/Groovy DSL hoặc nhiều module.

| Thành phần | Nhiệm vụ chính | Nơi tìm thông tin |
| --- | --- | --- |
| **JDK** (Java Development Kit) | Chạy Gradle/AGP; có thể được dùng để biên dịch Java và hỗ trợ toolchain. | Gradle JDK trong Android Studio, biến môi trường, cấu hình daemon JVM hoặc toolchain. |
| **Gradle** | Điều phối plugin và các tác vụ build/test. | `gradle/wrapper/gradle-wrapper.properties`. |
| **AGP** | Tích hợp Android SDK, tạo variant, đóng gói APK/AAB, dex, resource. | `build.gradle.kts` hoặc `gradle/libs.versions.toml`. |
| **Kotlin compiler / KGP** | Biên dịch Kotlin, xử lý compiler plugins. | Khai báo Kotlin plugin hoặc tích hợp Kotlin sẵn có của AGP 9+. |
| **Compose compiler plugin** | Biên dịch hàm `@Composable`. | `org.jetbrains.kotlin.plugin.compose`, đi kèm chính sách phiên bản Kotlin. |
| **Android SDK Platform** | Cung cấp Android API để biên dịch. | `compileSdk` và SDK Manager. |
| **SDK Build Tools** | Một số công cụ phục vụ biên dịch, xử lý và đóng gói Android. | Thường được AGP chọn mặc định; có thể thấy `buildToolsVersion` ở dự án đặc biệt. |
| **SDK Platform Tools** | Công cụ tương tác thiết bị như `adb`. | SDK Manager / `platform-tools`. |
| **Thư viện AndroidX** | Compose UI, Lifecycle, Room, WorkManager, v.v. | Khai báo `dependencies`, version catalog và metadata của thư viện. |

**Android Studio, AGP và Gradle là ba thứ khác nhau.** Cập nhật IDE không có nghĩa dự án tự chuyển sang AGP/Gradle mới; đồng thời một AGP mới có thể yêu cầu phiên bản Android Studio tương thích để Sync và dùng các công cụ IDE.

## 3. JDK có nhiều vai trò khác nhau

### 3.1. JDK dùng để chạy Gradle

Gradle chạy trên JVM. AGP cũng chạy trong quá trình Gradle build, nên một phiên bản AGP có thể yêu cầu **mức JDK tối thiểu**, bất kể mã ứng dụng của bạn dùng cú pháp Java/Kotlin đơn giản đến đâu.

Ví dụ có thể gặp:

```text
Android Gradle plugin requires Java 17 to run.
You are currently using Java 11.
```

Với **AGP 8.x**, JDK tối thiểu là **17**. Nếu Gradle đang chạy bằng JDK 11, thay `sourceCompatibility` thành Java 17 **không sửa được lỗi này**: bạn phải thay JDK dùng để **chạy Gradle**.

Đồng thời, bản thân Gradle cũng có ma trận Java runtime. Ví dụ Gradle 8.9 chạy được với JDK 17; các phiên bản Gradle mới hơn có thể hỗ trợ thêm JDK mới. JDK quá mới so với Gradle cũ cũng có thể làm Gradle không khởi động, ngay cả khi JDK thỏa mãn yêu cầu tối thiểu của AGP.

### 3.2. JDK chạy Gradle khác Java toolchain

Hãy phân biệt ba cấu hình:

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Gradle runtime JDK** | JVM thực thi Gradle daemon, AGP và plugin. | Chạy Gradle bằng JDK 17. |
| **Java toolchain** | JDK được chọn cho quá trình biên dịch Java và các tác vụ hỗ trợ; có thể độc lập với Gradle runtime JDK. | Chọn Java toolchain 17. |
| **Bytecode target** | Mức bytecode mà compiler phát ra. | Java target 17 và Kotlin JVM target 17. |

Ví dụ cấu hình theo Kotlin DSL ở một module phù hợp:

```kotlin
android {
    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }
}

kotlin {
    jvmToolchain(17)
}
```

Đoạn trên dành cho dự án có tích hợp Kotlin hỗ trợ `jvmToolchain`. Nó giúp đồng bộ mục tiêu Java/Kotlin ở các cấu hình tương ứng nhưng **không tự buộc Gradle daemon chạy bằng JDK 17**. JDK chạy Gradle cần được chọn riêng. Với dự án mới dùng AGP 9 và built-in Kotlin, cú pháp DSL của Kotlin có thể được tổ chức khác; hãy tuân thủ hướng dẫn migration đúng phiên bản.

JVM target 17 cũng **không có nghĩa** ứng dụng chỉ chạy trên Android 17 hay mọi Java 17 API đều hiện diện trên mọi điện thoại. Khả năng sử dụng API phụ thuộc `minSdk`, thư viện Android, API khả dụng trên thiết bị và cơ chế *core library desugaring* nếu có. Cần phân biệt cú pháp/ngôn ngữ, bytecode và API thư viện.

### 3.3. Android Studio và terminal có thể dùng JDK khác nhau

Trên Windows, mở terminal trong thư mục gốc dự án và chạy:

```powershell
java -version
.\gradlew.bat --version
```

`java -version` phản ánh Java được terminal chọn qua môi trường/PATH; lệnh Gradle Wrapper hiển thị thông tin Gradle và môi trường JVM (tên mục có thể khác tùy phiên bản). **Không mặc định hai lệnh đang dùng cùng JDK**, vì Gradle có thể chọn daemon JVM theo cấu hình riêng.

Trong Android Studio, xem mục Gradle JDK tại:

```text
Settings
→ Build, Execution, Deployment
→ Build Tools
→ Gradle
```

Trên các bản Android Studio mới, dự án có thể dùng **Gradle Daemon JVM criteria** thay cho cơ chế chọn Gradle JDK truyền thống. Trong CI, kiểm tra JDK được cài/cấu hình cho tác vụ build; không chỉ nhìn JDK mà một developer đang dùng ở máy riêng. `JAVA_HOME`, `org.gradle.java.home` hoặc daemon criteria có thể ảnh hưởng việc chọn JVM, tùy cách thiết lập.

## 4. Gradle Wrapper và Android Gradle Plugin phải tương thích

### 4.1. Nơi đọc phiên bản

Phiên bản **Gradle** được pin qua Gradle Wrapper:

```properties
# gradle/wrapper/gradle-wrapper.properties
distributionUrl=https\://services.gradle.org/distributions/gradle-8.9-bin.zip
```

Phiên bản **AGP** có thể nằm trong version catalog:

```toml
# gradle/libs.versions.toml
[versions]
agp = "8.7.3"

[plugins]
android-application = { id = "com.android.application", version.ref = "agp" }
```

Và được dùng trong `build.gradle.kts`:

```kotlin
plugins {
    alias(libs.plugins.android.application) apply false
}
```

Hoặc dự án không dùng catalog có thể khai báo trực tiếp:

```kotlin
plugins {
    id("com.android.application") version "8.7.3" apply false
}
```

Trong một dự án, **chỉ nên duy trì một nguồn khai báo phiên bản có hiệu lực** cho plugin tương ứng. Những đoạn trên là các hình thức **thay thế nhau**, không phải chỉ thị dán cả ba cách vào cùng cấu hình.

### 4.2. Ví dụ cặp tương thích có thể kiểm chứng

Một bộ phiên bản **minh họa** để học cách đối chiếu:

| Thành phần | Phiên bản ví dụ | Cơ sở kiểm tra |
| --- | --- | --- |
| AGP | `8.7.3` (dòng AGP 8.7) | Release notes của AGP 8.7. |
| Gradle Wrapper | `8.9` | AGP 8.7 yêu cầu Gradle tối thiểu 8.9. |
| JDK chạy Gradle | `17` | AGP 8.7 yêu cầu JDK tối thiểu 17; Gradle 8.9 hỗ trợ JDK 17. |
| Kotlin và Kotlin Gradle Plugin | `2.0.21` | Đối chiếu hỗ trợ Kotlin với AGP/D8/R8. |
| Compose compiler plugin | `2.0.21` | Với Kotlin 2.0+, plugin Compose compiler dùng phiên bản tương ứng của Kotlin. |
| `compileSdk` | `35` | AGP 8.7 hỗ trợ tối đa Android API 35. |
| SDK Platform được cài | `android-35` | Phải tồn tại tại SDK đang dùng để biên dịch. |
| `minSdk` | `24` | Lựa chọn của ứng dụng, không phải phiên bản AGP. |
| `targetSdk` | `35` | Mức hành vi Android mà ứng dụng nhắm đến; yêu cầu phân phối cần kiểm tra riêng. |

Bảng này là **một tổ hợp phiên bản có mục đích học tập**, không phải lời khuyên luôn dùng các phiên bản đó hay danh sách phiên bản mới nhất vào ngày bạn đọc. Khi thay bất kỳ số nào, kiểm tra lại cả ma trận liên quan theo tài liệu tại cuối bài. Đặc biệt, việc nâng `compileSdk` vượt mức AGP được kiểm thử chính thức cần đánh giá nâng AGP thay vì chỉ sửa một con số.

### 4.3. Thứ tự kiểm tra bắt buộc

```mermaid
flowchart TD
    A[Đọc phiên bản AGP] --> B{Gradle Wrapper phù hợp?}
    B -- Không --> B1[Chọn bản Gradle được AGP hỗ trợ]
    B -- Có --> C{JDK chạy Gradle phù hợp với cả hai?}
    B1 --> C
    C -- Không --> C1[Đổi Gradle runtime JDK]
    C -- Có --> D{AGP hỗ trợ compileSdk / SDK mục tiêu?}
    C1 --> D
    D -- Không --> D1[Đối chiếu release notes và cập nhật công cụ]
    D -- Có --> E{Kotlin, Compose compiler, KSP phù hợp?}
    D1 --> E
    E -- Không --> E1[Đồng bộ phiên bản plugin / compiler]
    E -- Có --> F[Gradle Sync, build và chạy kiểm thử]
    E1 --> F
```

Đây là thứ tự điều tra đề xuất. Nếu log lỗi chỉ rõ nguyên nhân, giải quyết điều đó trước; không cần nâng cấp mọi thành phần cùng lúc.

## 5. Kotlin và Compose compiler: lưu ý khác biệt AGP 8 và AGP 9

### 5.1. Dự án dùng AGP 8.x

Trong phần lớn dự án AGP 8.x với Kotlin, bạn thường gặp plugin:

```kotlin
plugins {
    alias(libs.plugins.android.application)
    alias(libs.plugins.kotlin.android)
    alias(libs.plugins.kotlin.compose)
}
```

Hai plugin Kotlin có vai trò khác nhau:

- `org.jetbrains.kotlin.android`: tích hợp việc biên dịch Kotlin cho module Android.
- `org.jetbrains.kotlin.plugin.compose`: tích hợp **Compose compiler** cho cú pháp `@Composable`; từ Kotlin 2.0 trở lên, phiên bản plugin này cần theo phiên bản Kotlin đang dùng.

Ví dụ `libs.versions.toml` cho dự án AGP 8.x:

```toml
[versions]
agp = "8.7.3"
kotlin = "2.0.21"

[plugins]
android-application = { id = "com.android.application", version.ref = "agp" }
kotlin-android = { id = "org.jetbrains.kotlin.android", version.ref = "kotlin" }
kotlin-compose = { id = "org.jetbrains.kotlin.plugin.compose", version.ref = "kotlin" }
```

**Nếu dự án dùng Kotlin 1.9.x**, Compose compiler thuộc hệ phiên bản cũ và phải tra **Compose to Kotlin Compatibility Map**; không áp dụng máy móc cách ghép phiên bản của Kotlin 2.x. Compose UI BOM không quản lý phiên bản Kotlin compiler plugin.

### 5.2. Dự án dùng AGP 9.0 trở lên

**AGP 9.0 giới thiệu built-in Kotlin và bật mặc định.** Trong cấu hình thông thường, bạn không cần áp dụng riêng `org.jetbrains.kotlin.android` như ở AGP 8.x; giữ plugin này sau khi chuyển sang built-in Kotlin có thể gây xung đột extension/plugin. Nếu dùng Compose, vẫn cần cấu hình Compose compiler plugin theo tài liệu tương ứng.

Mẫu định hướng (không phải cấu hình hoàn chỉnh):

```kotlin
plugins {
    id("com.android.application")
    id("org.jetbrains.kotlin.plugin.compose")
    // Với AGP 9+ built-in Kotlin:
    // không thêm id("org.jetbrains.kotlin.android") ở đây.
}
```

AGP 9 cũng thay đổi một số DSL Kotlin/Java và cơ chế liên kết phiên bản Kotlin Gradle Plugin (KGP). **Không lấy nguyên cấu hình AGP 8 và chỉ thay `8.x` thành `9.x`.** Trước khi nâng AGP major, đọc hướng dẫn **Migrate to built-in Kotlin** và release notes đúng nhánh AGP. Với module Kotlin Multiplatform, plugin có quy tắc riêng.

### 5.3. Kotlin compiler, D8/R8 và thư viện

Kotlin tạo bytecode và metadata. AGP đi kèm D8/R8 để xử lý dex, tối ưu hoặc thu gọn mã khi cần. Một Kotlin mới hơn có thể yêu cầu AGP/D8/R8 mới hơn để đọc bytecode/metadata.

Ngoài ra, các thư viện được biên dịch bằng Kotlin mới có thể tạo lỗi metadata nếu dự án dùng Kotlin compiler quá cũ:

```text
Module was compiled with an incompatible version of Kotlin.
The binary version of its metadata is ...
```

Điều tra theo thứ tự: Kotlin/KGP thực tế, AGP tương ứng, phiên bản Compose compiler, phiên bản thư viện gây lỗi, rồi tới plugin sinh mã như **KSP**. Room thường sử dụng KSP để sinh code DAO/Database; khi nâng Kotlin hoặc AGP, cần xác minh KSP/Room tương thích chứ không chỉ xem Sync có thành công hay không. WorkManager, Lifecycle và các thành phần AndroidX cũng có yêu cầu `minSdk`, `compileSdk` hoặc dependency riêng theo phiên bản.

**Không dùng các cờ bỏ qua kiểm tra metadata hay xóa cảnh báo tương thích để “ép build”**. Những cách đó có thể khiến lỗi chuyển từ lúc biên dịch sang runtime.

## 6. Android SDK: ba con số thường bị nhầm

Trong `app/build.gradle.kts`, cấu hình cơ bản có thể là:

```kotlin
android {
    namespace = "com.example.studyapp"
    compileSdk = 35

    defaultConfig {
        applicationId = "com.example.studyapp"
        minSdk = 24
        targetSdk = 35
    }
}
```

| Cấu hình | Kiểm soát gì? | Khi thay cần xem gì? |
| --- | --- | --- |
| `compileSdk` | Phiên bản Android API dùng để **biên dịch** và kiểm tra các tham chiếu API. | SDK Platform phải được cài; AGP/IDE đủ mới để hỗ trợ API đó; yêu cầu `minCompileSdk` trong AAR dependencies. |
| `minSdk` | API Android tối thiểu mà ứng dụng khai báo hỗ trợ để cài/chạy. | Thư viện có yêu cầu tối thiểu cao hơn không; đường xử lý API cũ; thiết bị kiểm thử thấp nhất. |
| `targetSdk` | Mức Android API mà ứng dụng hướng tới về hành vi tương thích và quyền/chính sách. | Thay đổi hành vi Android, permission, background work, notification; quy định phân phối trên Google Play theo thời điểm. |

**Không thể hiểu `targetSdk` là SDK dùng để biên dịch.** Ví dụ, `compileSdk = 35` cung cấp API 35 cho compiler, còn `targetSdk = 35` cho biết ứng dụng khai báo hành vi mục tiêu của Android 15 (API 35). `minSdk = 24` cho phép cài trên các thiết bị đáp ứng API 24 trở lên, nhưng API chỉ có trên thiết bị mới cần được kiểm tra phiên bản trước khi gọi hoặc cung cấp phương án tương thích.

Giữa các giá trị này thường có quan hệ:

- `minSdk` không nên lớn hơn `targetSdk` trong cấu hình ứng dụng thông thường.
- `targetSdk` thường không vượt `compileSdk`; cần đủ SDK để biên dịch và kiểm tra hành vi theo API mục tiêu.
- Việc đặt `compileSdk` cao hơn `targetSdk` thường có thể thực hiện, nhưng cần xét các yêu cầu công cụ và thư viện.

### 6.1. Android SDK Platform và SDK Build Tools khác nhau

Ví dụ:

```text
Android SDK Platform: android-35
Android SDK Build Tools: 34.0.0
Android SDK Platform Tools: adb
```

`android-35` là bộ API để biên dịch cho Android 15. `Build Tools` gồm một số công cụ dựng ứng dụng và được AGP quản lý theo phiên bản tương thích; không nhất thiết phải có cùng số `35`. `Platform Tools` phục vụ giao tiếp với thiết bị qua `adb`, không xác định `compileSdk`.

Lỗi kiểu sau thường là thiếu SDK Platform tương ứng hoặc cấu hình đường dẫn SDK sai:

```text
Failed to find Platform SDK with path: platforms;android-35
```

Vào **Tools → SDK Manager → SDK Platforms** và cài API phù hợp, hoặc cấu hình môi trường SDK nhất quán trong CI. Kiểm tra `ANDROID_HOME`/đường dẫn SDK mà công cụ đang dùng; `local.properties` có thể chứa `sdk.dir` trên máy phát triển. Không đưa đường dẫn SDK máy cá nhân hoặc thông tin bí mật vào cấu hình chia sẻ.

### 6.2. Thư viện có thể yêu cầu compileSdk cao hơn

Khi dependency được nâng, Gradle có thể báo dạng:

```text
Dependency '...' requires libraries and applications that
depend on it to compile against a newer version of the Android APIs.
```

Đây thường là yêu cầu từ **AAR metadata** của thư viện. Cần kiểm tra API tối thiểu của thư viện, nâng `compileSdk` nếu hợp lệ, đồng thời xác minh AGP hỗ trợ mức đó. Không xử lý bằng cách chỉ nâng `targetSdk` hoặc hạ `minSdk`.

### 6.3. SDK mới không tự làm API mới chạy trên thiết bị cũ

Giả sử ứng dụng biên dịch bằng API 35 nhưng chạy trên thiết bị API 24. Phần lớn API mới **không có sẵn** trên hệ điều hành cũ. Với API chỉ tồn tại từ phiên bản Android nhất định, cần kiểm tra `Build.VERSION.SDK_INT`, sử dụng API tương thích hoặc thư viện AndroidX hỗ trợ khi phù hợp.

Với một số Java library API, **core library desugaring** có thể giúp cung cấp triển khai thay thế cho API được hỗ trợ trên Android cũ. Nó **không** biến mọi Android framework API mới thành API có thể dùng ở thiết bị cũ. Cấu hình desugaring cũng cần khớp AGP và dependency.

## 7. Ví dụ cấu hình nhất quán cho ứng dụng Kotlin + Compose

Đây là một mẫu rút gọn, dùng **AGP 8.7.3 + Gradle 8.9 + JDK 17 + Kotlin/Compose compiler 2.0.21 + compileSdk 35**, để thấy phiên bản trải qua những file nào. Mẫu minh họa các cấu hình tương thích cốt lõi, **không phải dự án hoàn chỉnh**: bạn cần thêm dependencies Compose/Lifecycle/Room/WorkManager phù hợp với chức năng và các thiết lập khác của project.

**`gradle/libs.versions.toml`**

```toml
[versions]
agp = "8.7.3"
kotlin = "2.0.21"

[plugins]
android-application = { id = "com.android.application", version.ref = "agp" }
kotlin-android = { id = "org.jetbrains.kotlin.android", version.ref = "kotlin" }
kotlin-compose = { id = "org.jetbrains.kotlin.plugin.compose", version.ref = "kotlin" }
```

**`build.gradle.kts` ở thư mục gốc**

```kotlin
plugins {
    alias(libs.plugins.android.application) apply false
    alias(libs.plugins.kotlin.android) apply false
    alias(libs.plugins.kotlin.compose) apply false
}
```

**`app/build.gradle.kts`**

```kotlin
plugins {
    alias(libs.plugins.android.application)
    alias(libs.plugins.kotlin.android)
    alias(libs.plugins.kotlin.compose)
}

android {
    namespace = "com.example.studyapp"
    compileSdk = 35

    defaultConfig {
        applicationId = "com.example.studyapp"
        minSdk = 24
        targetSdk = 35
        versionCode = 1
        versionName = "1.0"
    }

    buildFeatures {
        compose = true
    }

    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }
}

kotlin {
    jvmToolchain(17)
}
```

**`gradle/wrapper/gradle-wrapper.properties`** có mục:

```properties
distributionUrl=https\://services.gradle.org/distributions/gradle-8.9-bin.zip
```

**`settings.gradle.kts`** cần khai báo module `:app` và các repository cần thiết. Các plugin và thư viện từ Google Maven, Maven Central hoặc Gradle Plugin Portal phải được cấu hình hợp lệ theo dự án. Không dùng plugin alias khi chưa định nghĩa alias trong version catalog.

Cấu hình của ví dụ đang nhắm **AGP 8.x**. Nếu dự án đã là AGP 9.x, cần áp dụng nguyên tắc built-in Kotlin của phần trước thay vì chép nguyên plugin block này. Tương tự, thay con số API trong ví dụ phải đối chiếu lại phạm vi API chính thức được AGP hỗ trợ.

## 8. Quy trình kiểm tra thực tế trên Windows

Dùng cây kiểm tra sau khi dự án Sync lỗi hoặc vừa nâng thư viện. Trên Linux/macOS, thay `.\gradlew.bat` bằng `./gradlew`.

### Bước 1 — Ghi lại trạng thái trước khi sửa

Tìm và ghi lại:

```text
Android Studio:        [bản IDE đang dùng]
Gradle Wrapper:        [gradle-... trong distributionUrl]
Android Gradle Plugin: [phiên bản AGP có hiệu lực]
Gradle runtime JDK:    [phiên bản, nguồn cấu hình]
Kotlin / KGP:          [phiên bản hoặc built-in Kotlin của AGP]
Compose compiler:      [phiên bản/plugin và cách cấu hình]
compileSdk:            [API]
minSdk:                [API]
targetSdk:             [API]
SDK Platform cài đặt:  [android-...]
KSP / Room / AndroidX: [các phiên bản có liên quan]
```

Với dự án nhiều module, cần kiểm tra **module phát sinh lỗi**; `app` và library module có thể áp dụng plugin hoặc toolchain khác nhau.

### Bước 2 — Kiểm tra JDK và Gradle thực tế

Trong PowerShell ở thư mục chứa Gradle Wrapper:

```powershell
java -version
.\gradlew.bat --version
.\gradlew.bat help
```

`help` là tác vụ nhẹ để phát hiện lỗi cấu hình trước khi biên dịch ứng dụng. Tuy nhiên, nó không chứng minh mọi biến thể APK/AAB đều build được. Nếu Gradle không chạy, đọc lỗi JVM/daemon trước khi thử cập nhật thư viện AndroidX.

### Bước 3 — Đọc plugin và SDK trong dự án

Mở:

1. `gradle/wrapper/gradle-wrapper.properties` để biết Gradle.
2. `gradle/libs.versions.toml` và các `build.gradle.kts` để biết AGP, Kotlin, Compose compiler, KSP.
3. `app/build.gradle.kts` để đọc `compileSdk`, `minSdk`, `targetSdk`, Java/Kotlin target.
4. SDK Manager để xác minh SDK Platform tương ứng đã được cài đặt.

Nếu dự án dùng convention plugins, `buildSrc` hoặc included build logic, các giá trị có thể được áp dụng gián tiếp; tìm **cấu hình thực sự được dùng**, không chỉ file gốc đầu tiên bạn nhìn thấy.

### Bước 4 — Đối chiếu từng quan hệ trong tài liệu chính thức

- **AGP ↔ Gradle**: bảng trong *About Android Gradle Plugin*.
- **AGP ↔ JDK ↔ API**: release notes theo đúng nhánh AGP.
- **Gradle ↔ Java runtime**: *Gradle Compatibility Matrix*.
- **Kotlin ↔ AGP/D8/R8**: *AGP, D8, and R8 versions required for Kotlin versions*.
- **Compose ↔ Kotlin**: Compose Compiler Gradle Plugin cho Kotlin 2.0+, compatibility map cho Kotlin 1.x.
- **AGP 9 ↔ built-in Kotlin**: tài liệu migration, bao gồm DSL và plugin cũ.
- **Thư viện ↔ SDK/Kotlin/KSP**: release notes và metadata của phiên bản thư viện thực tế.

Nếu một bảng có khoảng hỗ trợ, phải thỏa **tất cả các ràng buộc cùng lúc**. Có thể cần nâng AGP để hỗ trợ API mới, rồi nâng Gradle Wrapper và JDK tương ứng.

### Bước 5 — Sync rồi build một variant xác định

```powershell
.\gradlew.bat :app:assembleDebug
.\gradlew.bat :app:testDebugUnitTest
```

Nếu build lỗi khó xác định, chỉ chạy lại tác vụ cần thiết kèm thông tin bổ sung:

```powershell
.\gradlew.bat :app:assembleDebug --stacktrace
```

Dự án có nhiều flavor sẽ có tên tác vụ khác. Unit test chạy JVM không thay thế được kiểm thử trên thiết bị; để đánh giá tương thích `minSdk`, quyền, Room, UI Compose hoặc hành vi tác vụ nền, hãy chạy trên emulator/thiết bị có các API Android phù hợp. Sau khi build thành công, kiểm tra thêm APK/AAB release và các tác vụ R8 nếu chuẩn bị phát hành.

## 9. Bảng chẩn đoán lỗi phổ biến

| Triệu chứng / thông báo | Mối quan hệ nên kiểm tra | Hướng xử lý |
| --- | --- | --- |
| `Android Gradle plugin requires Java 17` | AGP ↔ Gradle runtime JDK | Chọn JDK mà AGP yêu cầu để chạy Gradle; kiểm tra IDE, daemon và CI. |
| `Minimum supported Gradle version is ...` | AGP ↔ Gradle Wrapper | Nâng Wrapper lên bản tương thích với AGP; kiểm tra release notes. |
| `Unsupported class file major version ...` | Gradle/JDK/plugin/bytecode | Xem phần stack trace chỉ ra thành phần nào đọc class; đối chiếu Java runtime và target. |
| `Failed to find Platform SDK with path: platforms;android-...` | `compileSdk` ↔ SDK được cài | Cài SDK Platform hoặc sửa đúng đường dẫn SDK. |
| `requires compiling against a newer version of the Android APIs` | Thư viện AAR ↔ `compileSdk` | Đối chiếu API tối thiểu từ dependency và khả năng hỗ trợ của AGP. |
| `Inconsistent JVM-target compatibility detected` | Java target ↔ Kotlin JVM target | Đồng bộ `compileOptions`, Kotlin compiler options và toolchain. |
| `Module was compiled with an incompatible version of Kotlin` | Kotlin compiler ↔ thư viện/metadata | Kiểm tra Kotlin/KGP, AGP/D8/R8 và thư viện liên quan. |
| `Compose Compiler requires Kotlin version ...` hoặc mismatch tương tự | Compose compiler ↔ Kotlin | Với Kotlin 2.x dùng Compose plugin cùng phiên bản; với Kotlin 1.x tra map. |
| `Cannot add extension with name 'kotlin'` khi nâng AGP 9 | Built-in Kotlin ↔ plugin Kotlin Android cũ | Theo migration AGP 9, loại bỏ khai báo `kotlin-android` xung đột. |
| KSP không sinh DAO/Room code hoặc lỗi API plugin | Kotlin/AGP ↔ KSP/Room | Kiểm tra version KSP và cấu hình processor phù hợp. |
| Build thành công nhưng chạy lỗi ở Android cũ | `minSdk` ↔ API runtime/desugaring | Kiểm tra API theo phiên bản thiết bị, chạy test trên API thấp. |
| Bản debug được nhưng bản release lỗi | AGP/R8, shrinker, dependency/consumer rules | Chạy `assembleRelease`, xem stack trace và quy tắc keep của thư viện. |

**Đừng điều tra bằng cách xóa ngẫu nhiên các file cấu hình hoặc liên tục nâng mọi dependency.** Log đầu tiên có nguyên nhân xác định thường hữu ích hơn các lỗi phát sinh dây chuyền ở phía sau.

### Tình huống A — JDK quá cũ

Bạn có AGP 8.7, Gradle 8.9 và JDK chạy Gradle là 11. Lỗi báo cần Java 17.

**Chẩn đoán:** Gradle Wrapper và AGP có thể phù hợp, nhưng JDK chạy Gradle chưa đạt yêu cầu. Chọn JDK 17 cho Gradle trong IDE hoặc môi trường build, rồi Sync/build lại. `minSdk` và `targetSdk` không liên quan đến lỗi này.

### Tình huống B — Gradle Wrapper quá cũ

Bạn có AGP 8.7, JDK 17 nhưng Wrapper là Gradle 8.7; lỗi báo mức Gradle tối thiểu 8.9.

**Chẩn đoán:** Cặp AGP/Gradle không tương thích. Nâng Wrapper lên bản được AGP hỗ trợ (trong ví dụ là 8.9), sau đó chạy lại. Không cần sửa mã Kotlin hoặc Compose UI.

### Tình huống C — Đổi Kotlin khiến Compose lỗi

Bạn nâng Kotlin từ 1.9 lên 2.0 nhưng giữ cơ chế Compose compiler cũ.

**Chẩn đoán:** Kotlin 2.0+ dùng Compose Compiler Gradle plugin tương ứng. Cập nhật plugin và dọn cấu hình compiler cũ theo hướng dẫn chuyển đổi, sau đó kiểm tra AGP/D8/R8 và KSP phù hợp. **Compose BOM và Compose compiler là hai phần khác nhau**; nâng BOM một mình không giải quyết sự không khớp compiler.

### Tình huống D — Nâng compileSdk để dùng thư viện mới

Một bản AndroidX mới yêu cầu `compileSdk` cao hơn hiện tại.

**Chẩn đoán:** Kiểm tra SDK Platform mong muốn đã cài, AGP/IDE có hỗ trợ API đó và yêu cầu từ thư viện. Nâng đúng các thành phần cần thiết, rồi build. Đánh giá `targetSdk` và thay đổi hành vi Android riêng; không đồng nhất hai thao tác.

## 10. Nâng cấp an toàn khi dự án đã có Room, WorkManager và Compose

Với ứng dụng có nhiều thư viện và xử lý offline-first, thay đổi toolchain có thể kéo theo compiler plugins, migration schema, bản release đã thu gọn mã hoặc test trên nhiều Android API.

Một quy trình hợp lý:

1. **Xác lập trạng thái đang hoạt động.** Ghi các phiên bản, chạy build debug và test cơ bản trước khi nâng.
2. **Chọn mục tiêu cụ thể.** Ví dụ cần `compileSdk` mới do dependency, JDK mới theo chính sách CI hoặc AGP mới để sửa lỗi; xác định ràng buộc từ mục tiêu.
3. **Chọn bộ phiên bản tương thích.** Ưu tiên release notes chính thức và tránh trộn cấu hình AGP 8/Kotlin Android plugin với AGP 9 built-in Kotlin.
4. **Nâng theo tầng.** Cập nhật JDK/Gradle/AGP phù hợp, sau đó Kotlin/Compose/KSP và thư viện cần thiết, điều chỉnh SDK. Giữ thay đổi đủ nhỏ để truy ra nguyên nhân khi lỗi.
5. **Chạy xác nhận.** Gradle Sync, `assembleDebug`, unit test, instrumented/UI test trên thiết bị; với Room kiểm tra migration và đọc/ghi; với WorkManager kiểm tra enqueue, constraints và trạng thái retry.
6. **Đánh giá phát hành.** Chạy build release, test R8, kiểm tra hành vi Android tương ứng `targetSdk` và yêu cầu Google Play hiện hành trước khi phát hành.

Với offline-first, build thành công không chứng minh việc đồng bộ sẽ đúng khi mất mạng hoặc tiến trình bị hủy. Các bài kiểm thử chức năng phải kiểm tra riêng điều kiện thiết bị và lịch tác vụ; toolchain là **điều kiện cần để có bản dựng tin cậy**, không thay thế kiểm thử hành vi.

## 11. Bài tập thực hành: tìm lỗi trước khi sửa

**Bối cảnh giả lập:** Nhóm của bạn phát triển ứng dụng ghi chú có Compose UI, ViewModel, Room và WorkManager. Dự án ghi các thông số:

| Thành phần | Giá trị đang có |
| --- | --- |
| AGP | 8.7.3 |
| Gradle Wrapper | 8.7 |
| JDK chạy Gradle | 11 |
| Kotlin | 2.0.21 |
| Compose compiler plugin | 2.0.21 |
| `compileSdk` | 35 |
| `targetSdk` | 35 |
| `minSdk` | 24 |
| SDK Platform được cài | Chỉ có API 34 |

**Nhiệm vụ:**

1. Chỉ ra ít nhất ba điểm cấu hình có thể chặn Sync hoặc build.
2. Mô tả tệp/công cụ cần kiểm tra để xác định phiên bản thực tế, không đoán qua Android Studio.
3. Đề xuất những thay đổi tối thiểu để đưa phần toolchain của ví dụ về tổ hợp tương thích, giữ nguyên tính năng.
4. Giải thích vì sao không phải tăng `targetSdk` hay hạ `minSdk` để khắc phục ba lỗi đó.
5. Nêu hai kiểm tra cần làm tiếp trên thiết bị sau khi `assembleDebug` thành công.
6. Giả sử chuẩn bị nâng lên AGP 9.x: giải thích vì sao phải kiểm tra lại cách tích hợp Kotlin và Compose.

<details>
<summary>Gợi ý tự đối chiếu</summary>

- **Sai lệch 1:** AGP 8.7 yêu cầu Gradle tối thiểu **8.9**, nên Wrapper 8.7 không đạt. Kiểm tra và nâng `distributionUrl` tương ứng.
- **Sai lệch 2:** AGP 8.7 yêu cầu **JDK 17** để chạy, trong khi Gradle đang dùng JDK 11. Chọn đúng Gradle runtime JDK ở IDE/CI.
- **Sai lệch 3:** `compileSdk = 35` nhưng máy chỉ có **SDK Platform 34**. Cài `platforms;android-35` vào SDK thực sự được dự án dùng.
- Kotlin 2.0.21 và Compose compiler plugin 2.0.21 là cặp phù hợp về nguyên tắc của Kotlin 2.x; vẫn cần kiểm tra AGP/D8/R8 và những compiler plugins khác khi tích hợp.
- Ba vấn đề trên liên quan **build tooling** và SDK được cài; `targetSdk` và `minSdk` mô tả hành vi/mức hỗ trợ thiết bị nên không xử lý chúng.
- Tiếp theo cần kiểm thử chức năng Compose/ViewModel trên thiết bị, kiểm tra Room đọc/ghi hoặc migration; có thể bổ sung bài kiểm tra WorkManager khi offline/rồi có mạng trở lại.
- Với AGP 9, kiểm tra **built-in Kotlin**; plugin `org.jetbrains.kotlin.android` kiểu cũ có thể gây xung đột và cần migration theo tài liệu đúng nhánh.

</details>

## 12. Checklist dùng lại trước mỗi lần nâng cấp

- [ ] Biết phiên bản **AGP và Gradle Wrapper** thực sự được áp dụng.
- [ ] Biết **JDK chạy Gradle** của IDE, terminal và CI; chúng có thể khác nhau.
- [ ] Biết Java toolchain và Kotlin JVM target; kiểm tra không mâu thuẫn.
- [ ] Đối chiếu **AGP ↔ Gradle ↔ JDK** trên release notes.
- [ ] Đối chiếu **Kotlin ↔ AGP/D8/R8** và compiler plugin.
- [ ] Với Compose, xác định đang dùng Kotlin 1.x hay 2.x và đúng cơ chế compiler.
- [ ] Với AGP 9+, kiểm tra **built-in Kotlin** và các DSL/plugin cũ.
- [ ] Bảo đảm Android SDK Platform của `compileSdk` đã cài và được AGP hỗ trợ.
- [ ] Hiểu riêng tác dụng của `compileSdk`, `minSdk` và `targetSdk`.
- [ ] Kiểm tra metadata của dependency mới; đặc biệt Room/KSP, Compose và AndroidX.
- [ ] Sync, build biến thể cần dùng, chạy unit test và test trên thiết bị phù hợp.
- [ ] Khi phát hành, xác minh thêm release build, mức API mục tiêu và yêu cầu Google Play mới nhất.

## 13. Tài liệu chính thức để tra lại phiên bản

Các bảng tương thích thay đổi theo lần phát hành công cụ. Hãy coi giá trị cụ thể trong bài là **ví dụ có mốc công nghệ**, và tra trực tiếp các tài liệu này trước khi áp dụng vào dự án thật:

1. [About Android Gradle Plugin — AGP và Gradle, Android Studio, SDK](https://developer.android.com/build/releases/about-agp).
2. [Android Gradle Plugin 8.7 release notes — ví dụ JDK 17 / Gradle 8.9 / API 35](https://developer.android.com/build/releases/agp-8-7-0-release-notes).
3. [Java versions in Android builds — Gradle JDK, Java toolchain và Android API](https://developer.android.com/build/jdks).
4. [Gradle Compatibility Matrix — Gradle và các phiên bản Java](https://docs.gradle.org/current/userguide/compatibility.html).
5. [AGP, D8 and R8 versions required for Kotlin versions](https://developer.android.com/build/kotlin-support).
6. [Set up Compose Compiler Gradle plugin — Kotlin 2.0 trở lên](https://developer.android.com/develop/ui/compose/setup-compose-dependencies-and-compiler).
7. [Compose to Kotlin Compatibility Map — cơ chế trước Kotlin 2.0](https://developer.android.com/jetpack/androidx/releases/compose-kotlin).
8. [Migrate to built-in Kotlin — AGP 9 trở lên](https://developer.android.com/build/migrate-to-built-in-kotlin).

**Ghi nhớ:** Kiểm tra tương thích Android không phải tìm một “phiên bản đúng” cho cả dự án. Hãy xác định **phiên bản thực tế của từng mắt xích**, đọc bảng tương thích của cặp liên quan, thay đổi tối thiểu, rồi xác nhận bằng Gradle Sync, build và kiểm thử trên thiết bị. Khi các tầng JDK, Gradle, AGP, Kotlin, Compose compiler và SDK nhất quán, việc phát triển tính năng Android bằng Compose, ViewModel, Room và WorkManager có nền tảng build ổn định để tiếp tục.
