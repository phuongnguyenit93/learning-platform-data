# Chốt JDK, SDK và Gradle Wrapper để tái tạo bản dựng

> **Chương:** Tích hợp liên tục  
> **Module:** ANDROID_APPLICATION_DEVELOPMENT — xây dựng ứng dụng Android bằng Kotlin và Jetpack Compose, tổ chức UI bằng ViewModel/luồng dữ liệu, lưu trữ bằng Room, đồng bộ ngoại tuyến với WorkManager; kiểm thử trên thiết bị, đo hiệu năng và phát hành qua Google Play.

Một pull request của ứng dụng ghi chú **NotePocket** chạy được trên laptop của lập trình viên, nhưng runner CI thất bại với thông báo “Android Gradle plugin requires Java 17” hoặc “Failed to find Build Tools revision”. Có lần cùng commit được build trên một runner, nhưng sau khi runner image cập nhật thì lệnh `gradle assembleDebug` lại dùng một Gradle khác và kết quả thay đổi.

Vấn đề không nhất thiết nằm trong Kotlin/Compose, Room hay WorkManager. Hệ thống xây dựng Android phụ thuộc **một chuỗi công cụ**: JDK chạy Gradle, Android Gradle Plugin (AGP), Gradle distribution, Android SDK Platform/Build Tools và các dependency. Nếu mỗi máy tự chọn phiên bản, bạn có thể có **hai môi trường build khác nhau** dù source code giống hệt.

Bài này hướng dẫn **khóa có chủ đích** các phiên bản JDK, SDK và Gradle Wrapper; tái dựng trên máy mới/CI; kiểm tra bằng chứng build và xác định phần nào còn biến thiên.

```mermaid
flowchart TD
  A["Git commit: code + build configuration"] --> B["Runner image/OS"]
  B --> J["JDK được chọn cho Gradle daemon"]
  J --> W["gradlew + Wrapper JAR + pinned Gradle ZIP"]
  W --> P["Android Gradle Plugin / Kotlin / Compose plugin"]
  P --> S["Android SDK Platform + Build Tools + NDK nếu dùng"]
  S --> D["Dependencies / repositories / verification"]
  D --> T["Tasks: lint + unit test + assemble"]
  T --> O["APK/AAB + logs + provenance"]
```

**Phân biệt hai mục tiêu:**

- **Tái tạo bản dựng về mặt chức năng (repeatable build):** từ cùng source, toolchain và đầu vào, có thể hoàn thành cùng tasks và tạo ứng dụng hoạt động tương đương trên máy mới/CI.
- **Tái tạo từng byte (bit-for-bit reproducible):** hash của artifact đầu ra **giống hệt** sau hai lần build. Yêu cầu này khó hơn: còn timestamps, thứ tự ZIP entries, ký số, metadata, môi trường, native toolchain và một số bước phát hành. **Chỉ khóa JDK/SDK/Wrapper chưa bảo đảm byte-identical APK/AAB.**

## Mục tiêu học tập

Kết thúc bài, bạn có thể:

1. Giải thích vì sao `java -version`, Gradle runtime JDK, Kotlin/JVM toolchain, `compileSdk` và Android runtime API **không phải một phiên bản duy nhất**.
2. Chọn một bộ **JDK ↔ Gradle ↔ AGP ↔ compileSdk/Build Tools** đã được đối chiếu với bảng tương thích của Google/Gradle.
3. Chốt Gradle bằng **Wrapper**: `gradlew`/`gradlew.bat`, `gradle/wrapper/gradle-wrapper.jar` và `gradle-wrapper.properties`.
4. Cấu hình `distributionUrl` **phiên bản cố định** và `distributionSha256Sum` đúng với checksum Gradle phát hành.
5. Xác minh **Wrapper JAR** độc lập; hiểu vì sao checksum của ZIP không tự bảo vệ JAR được commit.
6. Cố định Android SDK Platform, Build Tools, Command-line Tools và khi cần là NDK/CMake; không dựa vào “latest installed”.
7. Phân biệt `compileSdk`, `targetSdk`, `minSdk`, `buildToolsVersion` và `ndkVersion`.
8. Giữ `local.properties`/đường dẫn SDK máy cá nhân **ngoài Git**, dùng `ANDROID_HOME` hoặc SDK setup trên runner.
9. Viết một pipeline CI mẫu dùng GitHub Actions, cài JDK + Android SDK, kiểm tra Wrapper, chạy lint/unit test/assemble bằng **`./gradlew`**.
10. Kiểm soát dependency versions, cache, nguồn artifact và environment fingerprint mà không coi cache là “file khóa phiên bản”.
11. Chẩn đoán lỗi JDK không tương thích, SDK thiếu, checksum mismatch, permission Wrapper, AGP/Gradle mismatch và dependency drift.
12. Ghi lại bằng chứng rebuild và kiểm thử trước khi phát hành APK/AAB qua Google Play.
13. Giải bài thực hành tái dựng NotePocket từ các dữ kiện và log cố định, tách độc lập các nhánh lỗi.

> **Ngữ cảnh phiên bản:** Ngày 15/12/2026, các phiên bản và quy định của Android/Gradle/GitHub Actions có thể tiếp tục thay đổi. Bài dùng **bộ phiên bản mẫu đã được tài liệu chính thức xác nhận tương thích**, không tuyên bố đó là bộ mới nhất hoặc đang áp dụng cho repository thật của bạn. Trước khi nâng phiên bản hoặc phát hành, kiểm tra lại bảng tương thích AGP/Gradle, điều kiện Play Console và tài liệu từng công cụ.

## 1. Vì sao “build được trên máy tôi” không đủ?

Một commit được xây trong nhiều môi trường:

| Yếu tố | Máy của lập trình viên A | Runner CI nếu không khóa | Hệ quả có thể xảy ra |
| --- | --- | --- | --- |
| **JDK** | JDK 17 nằm trong Android Studio | Java 11/21/25 từ PATH | Gradle/AGP fail hoặc xử lý bytecode khác. |
| **Gradle** | Wrapper 8.9 | Lệnh `gradle` dùng Gradle global | Không cùng build engine. |
| **AGP** | 8.7.3 | Dùng `+` hoặc buildscript khác | Khác Android tasks, D8/R8/resources. |
| **compileSdk** | API 35 đã cài | Runner chỉ có API 34 | Không biên dịch được symbol/API. |
| **Build Tools** | Có bản 34.0.0 | Không có gói, hoặc bản được tự nâng | Dễ fail/khác cách đóng gói khi cấu hình không thống nhất. |
| **NDK/CMake** | NDK 27.x | Không cài NDK hoặc bản khác | Native/ABI khác, không build JNI. |
| **Dependencies** | Cache Maven cũ | Cấu hình `1.+` resolve bản mới | Cùng source nhưng thư viện khác. |
| **Signing/env** | Debug keystore của A | Keystore riêng trên CI | APK binary hash khác; release signing không nên hiện trên PR. |

Từ “chốt” không chỉ là viết số vào tài liệu; nó có nghĩa **đầu vào được khai báo trong dự án/CI và được ghi lại hoặc kiểm tra khi build**.

### 1.1. Bốn tầng quyết định phiên bản

```text
(1) JDK chạy Gradle:
    JAVA_HOME / Gradle JDK setting / org.gradle.java.home
         ↓
(2) Gradle Wrapper:
    gradlew → gradle-wrapper.jar →
    distributionUrl=gradle-8.9-bin.zip
         ↓
(3) Build plugins:
    com.android.application 8.7.3
    org.jetbrains.kotlin.android ...
    org.jetbrains.kotlin.plugin.compose ...
         ↓
(4) Android SDK/packages:
    compileSdk=35
    SDK platforms;android-35
    build-tools;34.0.0
    platform-tools / cmdline-tools / NDK (nếu cần)
```

Nếu khóa tầng (2) mà không khóa (1), JDK khác vẫn có thể làm AGP fail. Nếu khóa (1), (2) mà CI không cài SDK Platform đúng, `compileSdk` không tự tải được mọi thứ trong mọi cấu hình. Nếu khóa (1)–(4) nhưng dependencies dùng `latest.release`, nội dung build có thể tiếp tục trôi.

### 1.2. Ví dụ bộ phiên bản xuyên suốt bài

Để dễ học, giả định **một repository mẫu** dùng:

| Thành phần | Giá trị mẫu | Nguồn hoặc lý do |
| --- | --- | --- |
| Android Gradle Plugin | **8.7.3** | Nhánh AGP 8.7 hỗ trợ tối đa API 35. |
| Gradle Wrapper | **8.9** | AGP 8.7 có **Gradle tối thiểu 8.9**. |
| JDK chạy Gradle | **Temurin JDK 17** | AGP 8.7 yêu cầu JDK 17; có thể chọn update patch xác định. |
| Android SDK Platform | **android-35** | Phù hợp `compileSdk = 35`. |
| SDK Build Tools | **34.0.0** | AGP 8.7 công bố min/default Build Tools 34.0.0. |
| Command-line Tools | **22.0 (build 15859902)** | Một phiên bản CLI cụ thể minh họa cho CI. |
| OS CI | **ubuntu-24.04** | Chọn nhãn OS cụ thể hơn `ubuntu-latest`; runner image vẫn cập nhật. |
| Module | **:app** | Module Android app được build trong ví dụ. |

**Đây là bộ minh họa, không được suy là phiên bản repo của người học.** Nếu dự án dùng `compileSdk 36/37`, AGP 9.x hoặc tính năng Compose/Kotlin mới hơn, cần chọn bộ tương thích khác theo [bảng AGP](https://developer.android.com/build/releases/about-agp) và [AGP 8.7 release notes](https://developer.android.com/build/releases/agp-8-7-0-release-notes). **Không tăng riêng `compileSdk` rồi để AGP quá cũ** nếu bảng tương thích không hỗ trợ.

## 2. Ba phiên bản Java thường bị hiểu nhầm

Android sử dụng JDK ở nhiều chỗ, nhưng “Java 17” có thể mang nhiều nghĩa.

### 2.1. Gradle runtime JDK

Đây là JDK chạy **Gradle daemon** và build plugins:

```bash
java -version
./gradlew --version
```

- `java -version` nói về `java` mà shell tìm thấy trên `PATH`, **chưa chắc** chính là JVM của daemon đang dùng khi Gradle được IDE/daemon override.
- `./gradlew --version` ghi phiên bản Gradle và **JVM** cho lần chạy qua Wrapper; xem cả **Launcher JVM** và **Daemon JVM** nếu phiên bản Gradle in hai dòng riêng.
- Nếu Android Studio dùng **Gradle JDK** là JetBrains Runtime/JDK khác với terminal, cùng một dự án có thể sync khác so với CLI.

JDK được chọn phải tương thích với **AGP và bản Gradle**. Với AGP 8.7, **JDK 17** là lựa chọn được xác nhận. Không chọn JDK 11 chỉ vì `sourceCompatibility = JavaVersion.VERSION_11`.

### 2.2. Kotlin/JVM và Java source/target

Ví dụ:

```kotlin
// app/build.gradle.kts — một phần của build script.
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

`jvmToolchain(17)` chọn compiler toolchain JDK 17 cho Kotlin (tùy plugin setup). `sourceCompatibility/targetCompatibility` đặt ngôn ngữ/bytecode Java do app biên dịch; **không buộc mọi máy dùng một Gradle daemon JDK cụ thể**. Đối với Kotlin/Compose plugin và Java/Kotlin targets, phải đảm bảo nhất quán với toolchain và cấu hình được phiên bản plugin đó hỗ trợ.

**Không suy:** đặt `jvmToolchain(17)` là đã sửa lỗi `Android Gradle plugin requires Java 17 to run` khi Gradle **đang chạy dưới JDK 11**. AGP được nạp và chạy trong Gradle daemon trước khi cấu hình compiler toolchain của module.

### 2.3. JDK khác API Android runtime

`compileSdk=35` chỉ cho phép code compile với các API của Android SDK tương ứng. `minSdk=26` nói phiên bản Android thấp nhất app hỗ trợ; `targetSdk=35` nói mức hành vi/giới hạn áp dụng khi app chạy và có yêu cầu Play policy riêng.

Sử dụng Java APIs trong Kotlin có thể còn phụ thuộc **Android runtime API** và **core library desugaring**. Vì vậy không thể thay `minSdk` bằng `jvmToolchain` hay tăng JDK là app tự chạy được mọi Java API trên thiết bị Android cũ.

### 2.4. Đọc các tín hiệu lỗi JDK

```text
Android Gradle plugin requires Java 17 to run.
You are currently using Java 11.
```

Đây là lỗi **Gradle runtime JDK** chứ chưa phải Java source target. Quy trình sửa:

1. Từ terminal/CI, xem `java -version`, `JAVA_HOME` và `./gradlew --version`.
2. Chốt JDK tương thích (ví dụ Temurin 17), đảm bảo shell/runner dùng đúng JDK trước khi gọi Wrapper.
3. Kiểm tra Android Studio **Gradle JDK** nếu IDE sync còn lỗi.
4. Kiểm tra `org.gradle.java.home` hoặc daemon JVM criteria nếu dự án sử dụng; chúng có thể override lựa chọn JDK. **Không commit đường dẫn tuyệt đối** tới `C:\Program Files\...\jdk-17` hoặc `/Users/abc/...` vào cấu hình dùng chung.
5. Nếu nghi daemon cũ, dừng daemon của dự án (`./gradlew --stop`), rồi chạy lại và ghi chứng cứ; không xóa cả `~/.gradle` khi chưa có lý do.

## 3. Gradle Wrapper là hợp đồng phiên bản của cả nhóm

**Gradle Wrapper** là bộ file nhỏ nằm trong chính repository và dùng để tải/chạy **đúng bản Gradle được cấu hình**, thay vì phụ thuộc `gradle` được cài riêng trên runner.

### 3.1. Bốn tệp phải được commit

```text
notepocket/
├── gradlew
├── gradlew.bat
└── gradle/
    └── wrapper/
        ├── gradle-wrapper.jar
        └── gradle-wrapper.properties
```

| Tệp | Vai trò | Có commit? |
| --- | --- | --- |
| `gradlew` | Script POSIX cho Linux/macOS/CI runner. | **Có**, cần executable bit. |
| `gradlew.bat` | Script gọi Wrapper trên Windows. | **Có**. |
| `gradle-wrapper.jar` | Mã bootstrap bắt đầu chạy Wrapper. | **Có**, dù là binary; cần xác minh checksum khi thay. |
| `gradle-wrapper.properties` | `distributionUrl`, loại bản Gradle, checksum ZIP và tùy chọn download. | **Có**. |

**Không commit** cả thư mục `~/.gradle/wrapper/dists` hoặc file `gradle-8.9-bin.zip` đã tải. Wrapper tạo cache khi máy cần; source of truth là URL/phiên bản/hash trong tệp properties và checksum JAR được kiểm tra.

### 3.2. Ví dụ chốt Gradle 8.9 cùng checksum chính thức

```properties
# gradle/wrapper/gradle-wrapper.properties
distributionBase=GRADLE_USER_HOME
distributionPath=wrapper/dists
distributionUrl=https\://services.gradle.org/distributions/gradle-8.9-bin.zip
distributionSha256Sum=d725d707bfabd4dfdc958c624003b3c80accc03f7037b5122c4b1d0ef15cecab
networkTimeout=10000
zipStoreBase=GRADLE_USER_HOME
zipStorePath=wrapper/dists
```

Giá trị SHA-256 ở đây là checksum **`gradle-8.9-bin.zip`** từ trang chính thức [Gradle release checksums](https://gradle.org/release-checksums/), **không phải hash của `gradle-wrapper.jar`**. Đổi sang `-all.zip`, Gradle 8.10 hay mirror khác thì phải xem hash cho **đúng ZIP bytes**; không sao chép checksum từ một bản khác.

`distributionSha256Sum` kiểm tra ZIP khi Wrapper **tải và giải nén distribution chưa có trong cache**. Nó không làm một bản distribution đã giải nén sẵn được kiểm tra lại mọi lần. Khi điều tra supply-chain/CI image, cân nhắc runner sạch và cache provenance.

Lựa chọn `-bin` thường đủ cho build CI; `-all` có thêm source/docs, không phải một Gradle engine khác về tính năng build. `distributionUrl` phải trỏ đến nguồn tin cậy qua HTTPS hoặc mirror đã kiểm soát, không dùng một URL thay đổi nội dung mà không có checksum.

### 3.3. Xác minh Wrapper JAR riêng với ZIP

**Wrapper JAR chạy trước khi Gradle được tải**, nên bản thân nó có thể là bề mặt tấn công. `distributionSha256Sum` **không xác minh file JAR**.

Ví dụ Gradle 8.9, checksum JAR chính thức công bố:

```text
gradle/wrapper/gradle-wrapper.jar
SHA-256:
498495120a03b9a6ab5d155f5de3c8f0d986a449153702fb80fc80e134484f17
```

Kiểm tra JAR từ một máy/CI tin cậy:

```bash
# Linux/macOS, chạy tại root repository:
sha256sum gradle/wrapper/gradle-wrapper.jar

# Chỉ chấp nhận nếu bằng checksum chính thức đã
# kiểm tra trên https://gradle.org/release-checksums/
```

```powershell
# Windows PowerShell, tại root repository:
(Get-FileHash gradle\wrapper\gradle-wrapper.jar -Algorithm SHA256).Hash.ToLower()
```

Nếu SHA không khớp với bản Gradle đã chọn, **đừng tự bỏ qua cảnh báo**. Có thể JAR được sinh từ bản Gradle khác nhưng vẫn là JAR Gradle hợp lệ; kiểm tra release checksum tương ứng trước khi kết luận. Nếu không tìm thấy trong danh sách chính thức, phải điều tra nguồn JAR, không chạy build script từ một checkout lạ.

Một action như `gradle/actions/setup-gradle@v6` có **Wrapper JAR validation** mặc định. Dù vậy:

- Nó không thay việc kiểm tra `distributionSha256Sum` của ZIP.
- Pin bản action bằng **full commit SHA** ở pipeline cần assurance cao; tag `@v6` là minh họa dễ đọc nhưng có thể được cập nhật.
- Không vô hiệu hóa `validate-wrappers` chỉ để pipeline xanh khi JAR có nguồn không rõ.

### 3.4. Tạo/cập nhật Wrapper bằng nguồn đã tin cậy

Trong dự án của nhóm, nâng phiên bản Gradle là một **PR được review**, không phải bước CI tự động chạy bản mới nhất:

```bash
# Chỉ chạy sau khi nguồn Gradle hiện tại/JAR
# đã được xác minh; kiểm tra tương thích AGP trước.
./gradlew wrapper \
  --gradle-version 8.9 \
  --distribution-type bin \
  --gradle-distribution-sha256-sum d725d707bfabd4dfdc958c624003b3c80accc03f7037b5122c4b1d0ef15cecab

# Sau nâng version, chạy lại wrapper task khi cần
# để cập nhật đồng bộ wrapper JAR/scripts theo bản mới.
./gradlew wrapper

# Trước khi merge: so diff của cả bốn file và hash.
./gradlew --version
```

Đối với **checkout chưa tin**, không chạy `./gradlew wrapper` để “sửa” JAR đang đáng ngờ. Hãy dùng một Gradle distribution đã xác thực/isolated environment để tạo lại Wrapper; sau đó đối chiếu checksums và review thay đổi. Nếu AGP hiện tại không tương thích Gradle mới, cần đổi phiên bản theo kế hoạch thống nhất, không ép chạy ngẫu nhiên.

### 3.5. Kiểm tra executable bit và chạy trên Windows

```bash
# Linux/macOS/CI:
git ls-files --stage gradlew
# Mode mong đợi: 100755 đối với script executable.
./gradlew --version

# Khi checkout làm mất quyền execute, sửa trong Git:
git update-index --chmod=+x gradlew
```

```powershell
# Windows:
.\gradlew.bat --version
```

**Không** chữa lỗi `Permission denied` bằng cách luôn chạy `chmod 777 gradlew`. `git update-index --chmod=+x` giúp commit mode chính xác; runner Linux checkout từ Git sẽ giữ mode đó. Dùng `bash ./gradlew` chỉ là workaround có điều kiện, không thay việc lưu executable bit đúng.

### 3.6. Vì sao không dùng `gradle assembleDebug`?

```bash
# Dễ lệch:
gradle :app:assembleDebug

# Đúng hợp đồng repo:
./gradlew :app:assembleDebug
```

Lệnh đầu chạy Gradle global trên PATH, có thể là 9.x khác với dự án. Lệnh sau chọn bản được ghi trong Wrapper. Lệnh `./gradlew --version` là một **bước chứng minh** máy đang dùng đúng phiên bản trước khi chạy tasks thật.

## 4. Android SDK: chốt Platform, Build Tools và Command-line Tools

SDK là tập hợp **nhiều package độc lập**, không có một “SDK version” đơn lẻ cho toàn bộ chức năng build. Một CI job có JDK/Gradle đúng vẫn có thể fail nếu thiếu package mà AGP cần.

### 4.1. Ba chỉ số Android API không thay thế nhau

```kotlin
// app/build.gradle.kts — snippet minh họa.
android {
    namespace = "dev.notepocket.app"
    compileSdk = 35
    buildToolsVersion = "34.0.0"

    defaultConfig {
        applicationId = "dev.notepocket.app"
        minSdk = 26
        targetSdk = 35
    }
}
```

| Trường | Ý nghĩa | Chi tiết cần nhớ |
| --- | --- | --- |
| `compileSdk = 35` | Android platform API dùng **để biên dịch**. | Runner phải có `platforms;android-35`. |
| `targetSdk = 35` | Mức Android behavior/policy app nhắm tới. | **Không** phải tên SDK package cần tải riêng. |
| `minSdk = 26` | Phiên bản Android thấp nhất app hỗ trợ. | Không quyết định JDK nào chạy Gradle. |
| `buildToolsVersion = "34.0.0"` | Android SDK Build Tools cho các bước build. | Runner cần `build-tools;34.0.0`; AGP thường chọn default nếu không set. |
| `ndkVersion = "..."` nếu có | NDK version cho phần native/C++. | Chỉ cần pin và cài khi dự án thật sự dùng NDK. |

Trong AGP 8.7, **Build Tools 34.0.0** là min/default theo release notes, dù `compileSdk` ở **35**. Hai con số **không bắt buộc bằng nhau**. Một bản AGP mới hơn có thể dùng default Build Tools khác; nên ghi rõ trong CI khi cần kiểm soát và không cố pin một bản bị AGP bỏ hỗ trợ.

### 4.2. Package ID của SDK

| Gói SDK | Package ID ví dụ | Dùng để |
| --- | --- | --- |
| SDK Platform | `platforms;android-35` | Android APIs khi compile. |
| SDK Build Tools | `build-tools;34.0.0` | Đóng gói, D8/R8 và công cụ build theo AGP. |
| Platform Tools | `platform-tools` | `adb`, kết nối thiết bị; package ID không ghi số version. |
| Command-line Tools | `cmdline-tools;22.0` | `sdkmanager`/`avdmanager` ở toolchain thông thường. |
| Emulator | `emulator` | Chỉ cần nếu job chạy test trên emulator. |
| System image | `system-images;android-35;google_apis;x86_64` | Emulator API 35 trên host phù hợp, không cần cho unit test. |
| NDK | `ndk;27.0.12077973` | Chỉ khi JNI/CMake/third-party native dùng bản đó. |
| CMake | `cmake;<đúng phiên bản>` | Chỉ khi dự án native yêu cầu. |

**Quan trọng:** package ID `platform-tools` và `emulator` **không tự khóa patch version** của các gói ấy; chúng có thể cập nhật trên repository Google. Muốn khả năng tái tạo nghiêm ngặt hơn, dùng SDK image snapshot/immutable runner hoặc kiểm kê chính xác revisions được cài. `platforms;android-35` và `build-tools;34.0.0` thể hiện phiên bản gói rõ hơn, nhưng vẫn cần nguồn/cấu trúc artifact tin cậy.

### 4.3. Cài từ CLI và xác minh

```bash
# Ví dụ trên Linux runner đã cài Android command-line
# tools và đã hoàn tất chấp thuận license hợp pháp.
sdkmanager --install \
  "platforms;android-35" \
  "build-tools;34.0.0" \
  "platform-tools"

sdkmanager --list_installed

# Chứng minh package thực sự có mặt trên disk:
test -f "$ANDROID_HOME/platforms/android-35/android.jar"
test -d "$ANDROID_HOME/build-tools/34.0.0"
```

`$ANDROID_HOME` trong script được thay thành `$ANDROID_HOME` khi ghi bài; ở đây runner cần có biến đó. Nếu SDK được đặt ở vị trí khác, dùng SDK root chính xác theo tool setup. Một số bản Android CLI mới có lệnh **`android sdk install/list`** thay thế `sdkmanager` đang dần được deprecate; cả hai cách phải được chọn theo phiên bản **Command-line Tools** đã chốt, không đổi CLI chỉ vì “mới nhất”. Tài liệu [sdkmanager/Android CLI](https://developer.android.com/tools/sdkmanager) mô tả trạng thái hiện tại.

### 4.4. SDK location và local.properties

Trong máy dev, Android Studio thường tạo `local.properties`:

```properties
# Ví dụ máy cá nhân, KHÔNG commit.
sdk.dir=/Users/dev/Library/Android/sdk
```

Đường dẫn này khác trên Windows/Linux và CI. `sdk.dir` là **machine-local config**, không phải version lock. Trong repository nên ignore `local.properties` và để Android Studio/CI tự cấu hình SDK root. Trên runner, `ANDROID_HOME` hoặc biến do action setup xác nhận nên chỉ tới SDK root thật. Đừng đặt đồng thời `ANDROID_HOME` và `ANDROID_SDK_ROOT` **mâu thuẫn** rồi mất thời gian debug SDK sai.

Đừng commit `local.properties` chứa đường dẫn của người khác, hay ghi credentials, Android signing secrets và thông tin cá nhân vào đó. Nếu build cần endpoint/token, dùng biến CI secrets/Gradle properties được quản lý an toàn, không đưa secret vào version catalog.

### 4.5. SDK licenses và image CI

`sdkmanager --licenses`/SDK setup có thể yêu cầu chấp thuận điều khoản sử dụng package Google. Trong tổ chức, phải **đảm bảo có quyền sử dụng và đã chấp nhận điều khoản trước khi automation đồng ý thay người dùng**. GitHub action `android-actions/setup-android` hỗ trợ cấu hình license acceptance; hành động đó không thay review pháp lý/nội bộ nếu cần.

Một image Docker/runner “đã có SDK” vẫn không bảo đảm tái tạo nếu tag luôn trôi. Muốn chắc chắn hơn:

- Ghi **image digest** hoặc phiên bản image bất biến, toolchain manifest.
- Ghi `sdkmanager --list_installed` hoặc `android sdk list` tương ứng sau bước install.
- Phân biệt cache download SDK với **nguồn đã chốt**.
- Không mặc định runner `ubuntu-latest` sẽ mãi có cùng JDK/SDK theo thời gian.

## 5. Khóa phiên bản AGP, Kotlin, Compose và dependency

JDK/Gradle/SDK là nền, nhưng app Kotlin/Jetpack Compose còn có **plugin và thư viện**. Nếu plugin phiên bản không tương thích với Gradle hoặc Kotlin Compose Compiler, build vẫn fail dù mọi package SDK có đủ.

### 5.1. Sử dụng Version Catalog cho phần plugin

Ví dụ `gradle/libs.versions.toml` cho **bộ AGP 8.7.3 + Gradle 8.9/JDK 17 mẫu**:

```toml
# gradle/libs.versions.toml — minh họa, không phải
# phiên bản đang dùng trong repo thật.
[versions]
agp = "8.7.3"
kotlin = "2.0.21"

[plugins]
android-application = { id = "com.android.application", version.ref = "agp" }
kotlin-android = { id = "org.jetbrains.kotlin.android", version.ref = "kotlin" }
kotlin-compose = { id = "org.jetbrains.kotlin.plugin.compose", version.ref = "kotlin" }
```

Với **Kotlin 2.0+**, plugin `org.jetbrains.kotlin.plugin.compose` thay cơ chế Compose compiler compatibility cũ; đặt cùng version phù hợp với Kotlin plugin. Phiên bản Kotlin/Compose BOM cụ thể phải được nhóm kiểm tra tương thích và test với AGP của repo thật. Không suy BOM version từ số `compileSdk`.

Root build script có thể dùng:

```kotlin
// build.gradle.kts ở root, đoạn minh họa.
plugins {
    alias(libs.plugins.android.application) apply false
    alias(libs.plugins.kotlin.android) apply false
    alias(libs.plugins.kotlin.compose) apply false
}
```

Module app:

```kotlin
// app/build.gradle.kts — phần liên quan version lock.
plugins {
    alias(libs.plugins.android.application)
    alias(libs.plugins.kotlin.android)
    alias(libs.plugins.kotlin.compose)
}

android {
    namespace = "dev.notepocket.app"
    compileSdk = 35
    buildToolsVersion = "34.0.0"

    defaultConfig {
        applicationId = "dev.notepocket.app"
        minSdk = 26
        targetSdk = 35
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

**Đây là các snippet** chỉ thể hiện cấu hình cần khóa; chưa có toàn bộ project như `settings.gradle.kts`, repository sources, Compose dependencies, build features, Manifest, Activity, Room/WorkManager và signing. Không hứa copy từng block vào một thư mục trống là xây được APK.

### 5.2. Cần kiểm tra ma trận tương thích trước khi upgrade

Giả định:

```text
Bộ A (ví dụ tương thích):
AGP 8.7.3 + Gradle 8.9 + JDK 17 + compileSdk 35

Bộ B (rủi ro):
AGP 8.7.3 + Gradle 8.6 + JDK 17 + compileSdk 35

Bộ C (rủi ro):
AGP 8.7.3 + Gradle 8.9 + JDK 11 + compileSdk 35

Bộ D (phải kiểm tra theo release notes mới):
AGP 8.7.3 + Gradle 8.9 + JDK 17 + compileSdk 37
```

Bộ B sai vì Gradle quá cũ so với AGP 8.7; bộ C sai vì JDK chạy AGP không đạt tối thiểu; bộ D yêu cầu **AGP hỗ trợ API 37**, không được suy có thể dùng chỉ vì SDK Platform 37 cài thành công.

Khi nâng AGP/Kotlin/Compose, nên tạo PR **có ma trận tương thích** và thử trên CI riêng, không thay các trục phiên bản đồng thời theo `latest` mà không ghi lại.

### 5.3. Không dùng dynamic versions trong release pipeline

```kotlin
// PHẢN MẪU: cùng commit có thể resolve dependency khác.
implementation("androidx.room:room-runtime:2.+")
implementation("androidx.work:work-runtime-ktx:latest.release")

// Hướng tốt: phiên bản được khai báo cố định/đồng bộ
// và quản lý qua Version Catalog trong repo:
implementation(libs.androidx.room.runtime)
implementation(libs.androidx.work.runtime.ktx)
```

Đoạn dưới chỉ đúng nếu aliases `libs.androidx.room.runtime` và `libs.androidx.work.runtime.ktx` đã khai báo bằng **version cụ thể** trong `libs.versions.toml`. **Version Catalog không tự khóa transitive dependencies**. Nếu cần tái tạo graph mạnh hơn, xem **Gradle dependency locking**, **dependency verification metadata**, repository pinning và artifacts checksum.

### 5.4. Dependency locking và verification là hai việc khác nhau

| Biện pháp | Nó bảo vệ gì? | Nó không thay thế gì? |
| --- | --- | --- |
| Version Catalog | Chốt version mà project khai báo trực tiếp, tập trung quản lý. | Không tự chốt mọi transitive dependency. |
| Dependency Locking | Ghi lại phiên bản dependency đã được resolve theo cấu hình. | Không chứng minh bytes artifact tải về không bị thay đổi. |
| Dependency Verification | Kiểm tra checksum/signature artifact dependency. | Không tự quyết định graph dependency đúng nghiệp vụ. |
| Gradle Wrapper checksum | Bảo vệ Gradle ZIP, Wrapper JAR được verify riêng. | Không xác minh Maven artifacts, SDK hoặc source. |
| Runner/image digest | Chốt môi trường OS/tools đã dựng. | Không tự khóa Maven repositories hoặc runtime data. |

Trong một Gradle project có thể khai báo:

```kotlin
// build.gradle.kts (trong phạm vi cấu hình tương ứng).
dependencyLocking {
    lockAllConfigurations()
}
```

Sau khi nhóm quyết định chính sách lock, chạy các tasks **có resolve đúng configurations cần khóa** với `--write-locks` và review file lock được tạo. Một lần chạy task `help` không nhất thiết resolve đủ các dependencies dùng bởi `assembleDebug`, `testDebugUnitTest`, annotation processors hay plugins. Với Compose/Kotlin/Room, có thể có cả `ksp`/`kapt` configurations cần xét theo plugin thực tế.

```bash
# Ví dụ khóa các configurations được những tasks này
# resolve; xem tài liệu Gradle trước khi áp dụng.
./gradlew :app:assembleDebug :app:testDebugUnitTest --write-locks
```

Khi đã commit lock files, CI build **không chạy `--write-locks` mặc định** vì như vậy có thể cập nhật graph thay vì phát hiện drift. Dependency verification metadata cũng cần được generate/review từ nguồn tin cậy, không chấp nhận checksum mới một cách tự động khi một artifact bị sửa.

### 5.5. Repository sources và cache

Pin repository đáng tin (`google()`, `mavenCentral()` và private registry đã được kiểm soát). Tránh repository nội bộ URL HTTP không xác thực hoặc một Maven mirror “latest” ghi đè cùng version mà không có checksum. `mavenLocal()` trong CI có thể làm artifact phụ thuộc nội dung trên runner, không nên dựa vào mặc định không rõ.

**Cache là tối ưu tốc độ, không là nguồn sự thật.** Cache `~/.gradle/caches` có thể cũ hoặc khác theo OS/Gradle version; một CI đúng cần có cách **build từ môi trường sạch, khi mạng/artifacts hợp lệ**, và chỉ cache dữ liệu có chính sách provenance. Nếu chỉ build thành công khi cache cũ còn, đó là dấu hiệu dependency không được lưu nguồn/lock đúng.

## 6. Workflow CI hoàn chỉnh minh họa bằng GitHub Actions

Một workflow dưới đây có thể là **khung cho `.github/workflows/android-ci.yml`** trong repository Android mẫu đã có `:app` và Wrapper. Các số phiên bản liên hệ đúng bộ ví dụ mục 1.2; hành động runner/SDK và plugin GitHub có thể cần rà lại khi dùng ở thời điểm khác.

**Mục tiêu PR:** clone commit → chốt JDK 17 → setup Android CLI cụ thể → install SDK Platform/Build Tools → xác minh Gradle Wrapper/JDK → lint/unit tests/assemble → xuất debug APK làm artifact để QA. Workflow **không ký release APK bằng production keystore**, không deploy Play và không cần emulator cho `testDebugUnitTest`.

```yaml
# .github/workflows/android-ci.yml — mẫu minh họa.
name: Android CI

on:
  pull_request:
  push:
    branches: [main]

permissions:
  contents: read

jobs:
  verify-android:
    runs-on: ubuntu-24.04
    timeout-minutes: 35

    steps:
      - name: Checkout exact commit
        uses: actions/checkout@v7

      - name: Set up JDK for Gradle
        uses: actions/setup-java@v6
        with:
          distribution: temurin
          java-version: '17'
          check-latest: false

      - name: Set up Android Command-line Tools
        uses: android-actions/setup-android@v4
        with:
          cmdline-tools-version: 15859902
          packages: 'platform-tools'

      - name: Install required Android SDK packages
        shell: bash
        run: |
          set -euo pipefail
          sdkmanager --install \
            "platforms;android-35" \
            "build-tools;34.0.0"

          SDK_ROOT="${ANDROID_HOME:-${ANDROID_SDK_ROOT:-}}"
          test -n "$SDK_ROOT"
          test -f "$SDK_ROOT/platforms/android-35/android.jar"
          test -d "$SDK_ROOT/build-tools/34.0.0"
          sdkmanager --list_installed

      - name: Set up Gradle and validate Wrapper JAR
        uses: gradle/actions/setup-gradle@v6
        with:
          cache-read-only: ${{ github.event_name == 'pull_request' }}

      - name: Show toolchain fingerprint
        shell: bash
        run: |
          set -euo pipefail
          java -version
          ./gradlew --version
          grep '^distributionUrl=' \
            gradle/wrapper/gradle-wrapper.properties
          grep '^distributionSha256Sum=' \
            gradle/wrapper/gradle-wrapper.properties
          sha256sum gradle/wrapper/gradle-wrapper.jar

      - name: Lint, unit tests and assemble
        shell: bash
        run: |
          ./gradlew --no-daemon --stacktrace \
            :app:lintDebug \
            :app:testDebugUnitTest \
            :app:assembleDebug

      - name: Record output digest
        shell: bash
        run: |
          sha256sum app/build/outputs/apk/debug/app-debug.apk

      - name: Upload test APK
        uses: actions/upload-artifact@v7
        with:
          name: notepocket-debug-apk
          path: app/build/outputs/apk/debug/app-debug.apk
          if-no-files-found: error
          retention-days: 7
```

**Đọc khung này thật chính xác:**

- `actions/checkout@v7` checkout **commit của workflow**, không luôn là HEAD `main`; phù hợp cách kiểm thử pull request.
- `java-version: '17'` khóa **Java feature version** chứ **chưa khóa số patch/vendor build**. `distribution: temurin` khóa vendor family; muốn JDK byte-level phải pin patch cụ thể và kiểm tra hash/image digest.
- `cmdline-tools-version: 15859902` cố định **Android CLI 22.0** cho bước setup; `platform-tools` theo package ID có thể vẫn resolve revision mới khi runner mới.
- `gradle/actions/setup-gradle@v6` cấu hình cache và **Wrapper JAR validation**. Nó mặc định sử dụng Wrapper trong repo, không ngầm nâng Gradle lên bản mới nhất.
- `./gradlew --version` chứng minh **Gradle và JVM đang dùng**; `grep` chứng minh Gradle URL/SHA khai báo. **Log hiện hash không thay việc đối chiếu với bản đã phê duyệt**.
- `lintDebug`, `testDebugUnitTest`, `assembleDebug` không cần emulator. Các **Compose UI tests** trong `androidTest` yêu cầu thiết bị/emulator riêng và được thêm dưới dạng job khác.
- `actions/upload-artifact@v7` tạo artifact QA của job, **không phải phiên bản phát hành Play**. APK được tạo bởi debug build có thể có debug signing key khác giữa runner, vì vậy hash APK **không nhất thiết giống** giữa hai lượt dù source/toolchain giống nhau.
- `cache-read-only` cho PR giúp giảm khả năng PR lạ ghi đè cache dùng chung; workflow vẫn cần review security cho untrusted fork.
- Các action `@v7/@v6/@v4` là **major tags**, có thể trỏ tới bản vá mới; nếu yêu cầu supply-chain mạnh, dùng **full commit SHA đã review**, có cơ chế cập nhật định kỳ và yêu cầu runner version tương ứng.
- `ubuntu-24.04` cố định nhánh OS, nhưng GitHub runner image có thể được vá/thay đổi mà không đổi nhãn; để khóa đến filesystem, dùng **container/runner image digest** và kiểm kê packages.

### 6.1. Không ghép hai cơ chế cache Gradle mà không có lý do

`gradle/actions/setup-gradle` quản lý Gradle User Home cache. Tránh đồng thời khai:

```yaml
# Không nên ghép cùng setup-gradle nếu chưa hiểu
# cơ chế cache và khóa tương ứng:
- uses: actions/setup-java@v6
  with:
    distribution: temurin
    java-version: '17'
    cache: gradle
```

và một `actions/cache` khác cho `~/.gradle`, vì nhiều cache writers có thể tranh nhau ghi/khôi phục trạng thái. Trong workflow chính ta **không** bật `cache: gradle` ở `setup-java`, để `setup-gradle` chịu trách nhiệm.

### 6.2. Nếu dùng GitLab CI, Jenkins hoặc self-hosted runner

Tư duy khóa không phụ thuộc GitHub:

```text
checkout commit
  → provision JDK/SDK đã định danh
  → verify Wrapper JAR/Gradle ZIP SHA
  → print Gradle/JDK/SDK fingerprint
  → ./gradlew lint + test + assemble
  → publish non-sensitive artifact + result
```

GitLab/Jenkins có cú pháp riêng; **không** copy `uses: actions/...` vào `.gitlab-ci.yml`. Với self-hosted runner, kiểm tra runner sạch hoặc cơ chế cleanup để không phụ thuộc biến môi trường/SDK/packages còn sót từ job trước. CI có thể dùng container/image digest để kiểm soát chặt OS.

### 6.3. Cấp bí mật, ký APK và phát hành Play là nhánh khác

Một **PR chưa được tin cậy** không nên được cấp production signing key, Google Play API credential hoặc token backend thật. `assembleDebug` tạo bản QA và không cần secret release.

Khi sau này thêm workflow `bundleRelease`/Play upload:

- Tách job/approval environment/branch permissions cho phát hành.
- Cấu hình signing bằng secret store/bảo vệ khóa, không commit keystore/password.
- Kiểm tra application ID, versionCode, variant/flavor, `targetSdk` và Play policy.
- Ghi nguồn artifact, provenance, SHA-256 và signing identity ở mức an toàn; đừng log giá trị secret.
- Không coi CI build xanh là đã được Play Console chấp thuận hoặc thiết bị thật đã được kiểm thử.

## 7. Bản dựng “tái tạo được” phải có chứng cứ gì?

Mục tiêu thực tế của bước CI đầu tiên là **một commit, một bộ toolchain, một lệnh build được ghi lại**; sau đó mới tiến tới kiểm tra byte-identical artifacts.

### 7.1. Bộ dấu vân tay (build fingerprint)

Mỗi run nên lưu tối thiểu:

| Thông tin | Nơi lấy | Tại sao quan trọng |
| --- | --- | --- |
| **Commit SHA** | `GITHUB_SHA`/`git rev-parse HEAD` (lưu ý PR merge commit) | Biết đúng source nào được build. |
| **JDK vendor/version** | `java -version` và `./gradlew --version` | Phân biệt JDK shell và JVM Gradle daemon. |
| **Gradle version** | `./gradlew --version` + `distributionUrl` | Không dùng Gradle global. |
| **Wrapper ZIP checksum** | `distributionSha256Sum`, đối chiếu trang chính thức | Chứng minh đã khai báo hash đúng. |
| **Wrapper JAR checksum** | `sha256sum gradle/wrapper/gradle-wrapper.jar` | Xác minh bootstrap, không chỉ ZIP. |
| **AGP/Kotlin/Compose versions** | Version Catalog/build scripts, Gradle graph | Plugin khác có thể đổi build process. |
| **SDK packages** | `sdkmanager --list_installed` hoặc Android CLI tương đương | Xác minh Platform/Build Tools/NDK. |
| **OS/architecture/runner image** | CI runner metadata, image digest nếu có | Toolchain có thể phụ thuộc OS/ABI. |
| **Build tasks/flags** | Job definition/log | `assembleDebug` khác `bundleRelease`. |
| **Artifact hash** | `sha256sum`/Get-FileHash cho output | Phát hiện artifact khác; chưa giải thích nguyên nhân. |
| **Test/lint results** | JUnit XML, Lint reports, CI logs | Build thành công không đồng nghĩa test đã chạy. |

Đặc biệt, file `gradle-wrapper.properties` có checksum **được ghi vào** chỉ nói về ý định. Để chứng minh, công cụ cần **verify bytes** lúc tải, kiểm tra hash chính thức và không chạy từ cache đáng ngờ. Một log `SHA256=abc...` chưa đủ nếu không biết giá trị kỳ vọng được phê duyệt.

### 7.2. Lệnh kiểm tra trên một checkout mới

Giả sử project đã được tin cậy và môi trường JDK/SDK đã cài đúng:

```bash
git rev-parse HEAD
java -version
./gradlew --version

# Gradle Wrapper/source files:
git ls-files --stage gradlew
sha256sum gradle/wrapper/gradle-wrapper.jar
cat gradle/wrapper/gradle-wrapper.properties

# SDK package inventory:
sdkmanager --list_installed

# Biên dịch và kiểm thử trên module app:
./gradlew --no-daemon --stacktrace \
  :app:lintDebug :app:testDebugUnitTest :app:assembleDebug

# Artifact:
sha256sum app/build/outputs/apk/debug/app-debug.apk
```

Trên Windows PowerShell, thay `./gradlew` bằng `.\gradlew.bat`, `sha256sum` bằng `Get-FileHash` và cần cú pháp nối dòng PowerShell phù hợp. Không copy nguyên bash với ký tự `\` sang PowerShell rồi giả định nó là continuation hợp lệ.

### 7.3. Khi nào cần chạy không dùng cache?

Có ba tình huống:

| Mục tiêu | Cách làm | Giới hạn |
| --- | --- | --- |
| **CI nhanh thông thường** | Wrapper + cache Gradle được quản lý bởi action. | Không tự chứng minh một máy mới build được. |
| **Phát hiện tác vụ bị đánh dấu up-to-date sai** | `--rerun-tasks` hoặc `--no-build-cache` theo mục tiêu. | Chỉ kiểm soát Gradle task reuse; không xóa dependency caches hoặc SDK. |
| **Tái dựng trong môi trường mới** | Runner/container sạch, dependencies và SDK có thể tải/được provision từ nguồn đã khóa; ghi fingerprint. | Cần network/repository/SDK licenses hợp lệ; vẫn có OS/tool phụ trợ. |

`--offline` **không** có nghĩa “reproducible build”. Nó bảo Gradle không truy cập mạng và chỉ dùng những dependency đã nằm trong cache; nếu runner mới chưa cache, build fail là điều dự kiến, không phải bằng chứng source sai. Có thể test `--offline` riêng như một mục tiêu **offline build cache completeness**, không dùng nó thay build sạch.

`--no-daemon` giúp CI dễ quản lý một invocation, nhưng không tự chốt JDK hay artifact. `--no-build-cache` tắt Gradle build cache cho tasks khi cần chẩn đoán, không tự chốt versions. `--refresh-dependencies` có thể dùng kiểm tra nguồn dependency nhưng có thể làm kết quả khác khi repository chứa metadata/versions động; nó **không thay checksum verification**.

### 7.4. Vì sao hai APK debug có thể khác SHA dù source giống nhau?

Giả sử cả hai runner dùng AGP 8.7.3/Gradle 8.9/JDK 17/SDK 35 và tasks đều PASS, nhưng:

```text
run A sha256(app-debug.apk) = ...a1
run B sha256(app-debug.apk) = ...b7
```

**Không được lập tức kết luận build thất bại về chức năng.** Một số lý do:

- **Debug keystore** được tạo riêng trên từng runner: chứng chỉ/signature trong APK khác.
- **Timestamp/ZIP metadata**, thứ tự đóng gói, đường dẫn tuyệt đối hoặc các trường được nhúng từ môi trường.
- **Generated resources/BuildConfig** gắn timestamp, build number, machine/user ID.
- **Compiler/toolchain patch/NDK** chưa được khóa hoàn toàn.
- **Dependencies** dùng bản động hoặc repository trả byte khác cùng tọa độ.
- **App bundle/APK split/ABI** được tạo theo cấu hình khác nhau.

Quy trình tìm nguyên nhân:

1. So sánh file nguồn/commit và **build fingerprint**; xác minh signing identity có giống nhau hay không.
2. So sánh **unpacked contents** của APK/AAB theo cách an toàn, chú ý bỏ các phần khác do ký nếu mục tiêu là kiểm tra phần code/resources; đừng tuyên bố bỏ chữ ký là bản phát hành hợp lệ.
3. Kiểm tra compiler outputs, DEX, resources, native libs và file generate.
4. Chuẩn hóa những đầu vào có thể kiểm soát như build timestamps, generated IDs, toolchain version và signing config.
5. Nếu product thực sự yêu cầu **bit-for-bit**, thiết kế quy trình riêng cho deterministic packaging/signing, image digest và artifact provenance.

Một APK được ký khác có thể cài đặt/tin cậy khác trên thiết bị, nên “chỉ khác chữ ký” cũng **không** có nghĩa có thể phát hành thay thế mà không xét signature compatibility. Với Google Play App Signing, Play có thể tạo artifacts/phân phối khác với gói AAB upload; cần phân biệt **hash của AAB build** và **APK được Play tạo/gửi đến thiết bị**.

### 7.5. Debug APK, AAB và test artifacts không có cùng ý nghĩa

| Artifact | Lệnh tiêu biểu | Ý nghĩa |
| --- | --- | --- |
| Debug APK | `:app:assembleDebug` | Dùng chạy/test trên thiết bị, thường có debug signing. |
| Unit test results | `:app:testDebugUnitTest` | Chạy JUnit tests trên JVM, không thay instrumented UI tests. |
| Lint report | `:app:lintDebug` | Phát hiện nhóm vấn đề tĩnh; không xác nhận UI cảm nhận. |
| Instrumentation tests | `:app:connectedDebugAndroidTest` | Cần emulator/thiết bị có cài app/test APK. |
| Release AAB | `:app:bundleRelease` | Input cho quy trình Play release, cần signing/credentials/config đúng. |
| Build Scan/trace | Tùy công cụ Gradle/CI | Chẩn đoán/provenance, có thể chứa thông tin nhạy cảm trong môi trường build. |

**Không chạy `connectedDebugAndroidTest` chỉ vì unit tests xanh** nếu runner chưa có emulator/ADB hoặc thiết bị thật. Với UI Compose/Room/WorkManager, nên có job instrumentation riêng có cấu hình API/emulator, điều kiện network và fake backend. Nếu build app dùng product flavors, task names thay đổi (ví dụ `assembleFreeDebug`), phải chọn task phù hợp variant.

## 8. Kiểm thử đúng tầng khi đã khóa toolchain

Một CI tái tạo được chỉ có ý nghĩa khi chạy **bộ kiểm tra phù hợp** với mô-đun Android:

```mermaid
flowchart LR
  A["Checkout + pinned tools"] --> B["Lint + Kotlin/JVM unit tests"]
  B --> C["Build APK/AAB"]
  C --> D["Instrumentation / Compose tests"]
  D --> E["Macrobenchmark / perf smoke"]
  E --> F["Release gates / Play upload"]
```

### 8.1. Tầng nhanh cho pull request

- **Static checks/Lint:** sai Android permission, resource, API usage, một số compatibility issues.
- **Unit tests:** hàm lọc NotePocket, ViewModel với fake repository, coroutine cancellation và mapping Room DTO/domain, idempotency helpers thuần Kotlin.
- **Build Debug:** phát hiện lỗi AGP/Kotlin/Compose plugins, resources, Manifest merging, Room code generation (KSP/kapt), packaging và dependency graph.
- **Giữ kết quả:** JUnit XML/Lint HTML/SARIF nếu có, lưu theo policy và tránh lộ dữ liệu test nhạy cảm.

### 8.2. Tầng instrumentation/emulator

- **Compose UI test:** semantics, điều hướng, trạng thái loading/error, click, nhập liệu.
- **Room integration:** migration trên thiết bị, query owner phân vùng, transaction, file-backed DB restore.
- **WorkManager testing:** fake Worker/constraints và kiểm tra retry/ACK; không phụ thuộc mạng thật.
- **Device API:** camera/location/notifications với môi trường hỗ trợ hoặc fake, không tự coi pass unit test = hoạt động trên phần cứng.

Tầng này thường tốn thời gian hơn, có thể chạy trên PR trọng yếu/main/nightly hoặc test matrix theo năng lực CI. Không bỏ qua mã lỗi chỉ vì emulator khởi động thất bại; phân biệt **infrastructure failure** với **test assertion failure**.

### 8.3. Tầng đo hiệu năng và phát hành

- **Macrobenchmark/Startup/Frame timing:** chạy với build/thiết bị phù hợp, kịch bản cố định, nhiều lượt; không đo FPS production trong một debug build đầy instrumentation overhead.
- **Release bundle:** build từ commit đã review và môi trường xác nhận; ký và gửi Google Play bằng workflow có quyền phê duyệt riêng.
- **Provenance:** ghi commit/tag, toolchain, dependencies, artifact hash và approval trail; bảo vệ signing key/release token.

## 9. Tài liệu hóa một “hợp đồng build” trong repository

Một nhóm có thể dùng bảng dưới đây như **hợp đồng review**; tài liệu chỉ là bản tóm tắt, còn Git-tracked configuration và CI thực thi mới là nguồn kỹ thuật.

| Thành phần | Khóa ở đâu? | Ai review? | Khi đổi cần cập nhật gì? |
| --- | --- | --- | --- |
| JDK major/vendor | CI setup-java, tùy chọn toolchain config. | Android/build maintainers | AGP compatibility, smoke build, CI image. |
| JDK patch/build | Runner image digest/JDK archive checksum nếu cần. | CI/Security | Image registry, hash, build reproducibility evidence. |
| Gradle version | `gradle-wrapper.properties` `distributionUrl`. | Android/build maintainers | ZIP hash, Wrapper JAR, scripts, CI validation. |
| Gradle ZIP hash | `distributionSha256Sum`. | Security/build maintainers | Hash đúng ZIP mới từ Gradle. |
| Wrapper JAR | `gradle-wrapper.jar` trong Git. | Security/build maintainers | Verify official JAR checksum. |
| AGP | `libs.versions.toml`/root plugin declaration. | Android team | Gradle/JDK/SDK compatibility, tests. |
| Kotlin/Compose plugin | Version Catalog/build script. | Android/UI team | Compiler compatibility, Compose tests. |
| compileSdk/targetSdk/minSdk | `app/build.gradle.kts`. | Android/product | SDK installed, platform APIs, Play policy. |
| Build Tools | AGP default hoặc `buildToolsVersion`. | Android/CI | CI SDK package, validation, byte stability. |
| NDK/CMake | `ndkVersion`/`externalNativeBuild` và CI SDK. | Native/Android | ABIs/native reproducibility. |
| Maven dependencies | Catalog + lock files + verification. | Feature teams/security | Lock update, checksum metadata, regression tests. |
| Runner OS | CI `runs-on`/container digest. | CI maintainers | Tool image, security patches, smoke test. |
| Signing/secrets | CI protected env/secret manager. | Release/security | Key rotation, release checks, no PR secrets. |

Một đề xuất nâng **Gradle 8.9 → 9.x** phải kèm **AGP compatibility** và Wrapper checksum, không đơn giản sửa `distributionUrl` rồi xem máy cá nhân còn build được không. Tương tự, tăng `compileSdk` để dùng Android API mới kéo theo kiểm tra **AGP tối thiểu**, SDK packages/target behavior và test thiết bị.

### 9.1. Không biến tài liệu thành “bảng phiên bản mới nhất”

Có thể ghi trong tài liệu này “AGP 8.7.3/Gradle 8.9/JDK 17” vì đây là **ví dụ cố định**. Nhưng việc viết `latest` trong CI không tạo tính tái lập. Khi công cụ cập nhật, ta thực hiện **upgrade PR** có log thử nghiệm, chứ không để phiên bản đổi ngầm theo thời gian.

## 10. Chẩn đoán lỗi CI: đọc tín hiệu rồi sửa đúng trục

Khi một máy build được nhưng CI fail, đừng bắt đầu bằng “xóa cache rồi chạy lại vô hạn”. Đầu tiên đối chiếu **cùng commit, JDK, Wrapper, AGP, SDK, dependencies và lệnh build**.

### 10.1. Bảng lỗi thường gặp

| Dấu hiệu/log | Giả thuyết ưu tiên | Cách kiểm chứng/sửa |
| --- | --- | --- |
| `Android Gradle plugin requires Java 17 to run. You are currently using Java 11.` | **Gradle daemon JDK** quá cũ. | `./gradlew --version`, `JAVA_HOME`, Gradle JDK IDE; setup-java 17 trước Wrapper. |
| `Unsupported class file major version` | JVM/compiler/plugin có bytecode không tương thích. | Kiểm tra JDK thực chạy Gradle, AGP/Kotlin/Gradle matrix, lỗi stacktrace. |
| `Could not determine java version` | Gradle quá cũ để hiểu JDK mới. | Dùng Wrapper đúng version; so bảng Gradle hỗ trợ JDK. |
| `Minimum supported Gradle version is 8.9. Current version is 8.6.` | AGP 8.7 và Gradle 8.6 không tương thích. | Chốt Gradle 8.9 qua Wrapper, review AGP trước nâng. |
| `SDK location not found` | Không có SDK root hoặc `local.properties` sai. | Kiểm tra `ANDROID_HOME`/SDK root trên runner; không commit `sdk.dir` local. |
| `Failed to find Platform SDK with path: platforms;android-35` | Thiếu Android API 35. | Install `platforms;android-35`; xác nhận `android.jar`. |
| `Failed to find Build Tools revision 34.0.0` | Thiếu Build Tools. | Install `build-tools;34.0.0`; đối chiếu `buildToolsVersion`/AGP. |
| `License for package Android SDK ... not accepted` | Chưa chấp nhận SDK license trên runner. | Thực hiện chấp thuận theo quy trình hợp pháp của tổ chức; CI setup SDK phù hợp. |
| `No installed build tools found. Install Android SDK Build-Tools...` | SDK thiếu hoặc root trỏ nhầm. | Xem `sdkmanager --list_installed` và SDK path từ job. |
| `Unsupported compileSdk / minimum AGP` | Compile SDK mới hơn bản AGP hỗ trợ. | Tra [AGP compatibility](https://developer.android.com/build/releases/about-agp); nâng theo bộ. |
| `./gradlew: Permission denied` | Script không có executable bit. | `git ls-files --stage gradlew`; commit mode `100755`. |
| `gradle: command not found` | Dùng Gradle global, runner không cài. | Gọi `./gradlew` từ root checkout. |
| `Could not find or load main class org.gradle.wrapper.GradleWrapperMain` | `gradle-wrapper.jar` thiếu/hỏng. | Kiểm tra đủ 4 Wrapper files; verify JAR checksum; tái tạo từ nguồn tin cậy. |
| `Verification of Gradle distribution failed!` | ZIP tải về không khớp `distributionSha256Sum`. | Kiểm tra URL/sum đúng `-bin`/`-all`; không xóa check, đối chiếu official hash. |
| Setup Gradle action fail Wrapper validation | JAR không khớp checksum Gradle được công bố. | Điều tra diff/JAR; không disable validation vì “build vẫn chạy”. |
| `Could not resolve com.android.tools.build:gradle` | Repository plugin thiếu `google()`/mạng/proxy. | Kiểm tra pluginManagement repositories, certificates/network và version catalog. |
| `Could not resolve dependencies ... +` | Version động/cached metadata/repository. | Pin/lock dependency, kiểm tra artifact verification/provenance. |
| `Plugin [id: org.jetbrains.kotlin.plugin.compose] was not found` | Thiếu plugin repository/phiên bản Kotlin không phù hợp. | Kiểm tra pluginManagement và Kotlin/Compose plugin version cùng bộ. |
| Kotlin JVM target mismatch | Java/Kotlin compile target/toolchain khác nhau. | Căn `jvmToolchain`, `compileOptions` và plugin config. |
| KSP/KAPT error sau đổi Kotlin | Plugin code generation không tương thích. | Kiểm tra KSP/Kotlin version matrix, cập nhật có kiểm thử Room schema. |
| Lint fail vì tài nguyên/Manifest | Android Lint phát hiện vấn đề thật hoặc baseline khác. | Xem lint report, fix code/baseline theo review; không disable lint đại trà. |
| `testDebugUnitTest` fail ngẫu nhiên theo timezone | Tests dùng `now()`/timezone/locale thật. | Fake Clock/dispatcher, đặt timezone fixture, không chữa bằng retry vô hạn. |
| `connectedDebugAndroidTest` không có device | Runner không có emulator/ADB. | Chạy job instrumented riêng có emulator/device và API cố định. |
| Build ổn nhưng debug APK hash khác | Khác debug signing/ZIP metadata/runner. | So signing cert, inputs, DEX/resources và output hash đúng mục đích. |
| CI build bằng Gradle 9.x dù Wrapper ghi 8.9 | Script gọi `gradle` thay `./gradlew`. | Inspect command line, `./gradlew --version`; thay lệnh. |
| `No space left on device` | SDK/Gradle cache/emulator đầy disk. | Giám sát disk, cleanup có giới hạn và sizing runner; không xóa source. |
| NDK missing/clang/CMake fail | App hoặc dependency native cần toolchain chưa pin. | Pin `ndkVersion`/CMake, cài package đúng revision và ABI. |
| Proxy/TLS/HTTP 429 khi tải SDK/Gradle | Hạ tầng/repository rate limit, chứng chỉ. | Retry/backoff phù hợp, mirror tin cậy có checksum, không bật HTTP thiếu xác minh. |
| Build xanh chỉ trên runner có cache | Repo không khai báo đủ input, dependency động/SDK thiếu. | Kiểm tra runner sạch và package inventory; fix nguồn đầu vào. |
| `--offline` fail khi runner mới | Offline cache chưa có dependency. | Cho phép tải từ nguồn đã pin hoặc chuẩn bị cache/bundle có kiểm chứng. |

### 10.2. Chuỗi debug có thứ tự

Nếu CI báo lỗi, đi theo thứ tự:

```mermaid
flowchart TD
  E["CI error"] --> C{"Same commit and task?"}
  C -->|No| C1["Fix checkout/variant/task first"]
  C -->|Yes| J{"JDK matches AGP requirement?"}
  J -->|No| J1["Fix runtime JDK"]
  J -->|Yes| W{"Wrapper version/JAR/SHA valid?"}
  W -->|No| W1["Verify + regenerate safely"]
  W -->|Yes| S{"SDK Platform/Build Tools installed?"}
  S -->|No| S1["Provision exact packages"]
  S -->|Yes| D{"Plugins/dependencies consistent?"}
  D -->|No| D1["Catalog/locks/repositories"]
  D -->|Yes| T["Inspect Gradle task, code and tests"]
```

Đừng thay JDK, Gradle, AGP, SDK và Kotlin **cùng một commit khẩn cấp** khi chưa biết lỗi nào. Mỗi trục có bằng chứng tương thích khác nhau; thay hàng loạt làm khó truy nguyên và dễ tạo rủi ro bảo mật.

### 10.3. Case debug ngắn có thể tái dựng

Giả sử CI log:

```text
$ java -version
openjdk version "11.0.23"

$ ./gradlew --version
Gradle 8.9
JVM: 11.0.23

> Failed to apply plugin 'com.android.application'.
> Android Gradle plugin requires Java 17 to run.
```

**Kết luận đủ mạnh:** Có bằng chứng trực tiếp **Gradle runtime JDK = 11** trong khi AGP yêu cầu **17**. Không cần ngay lập tức nâng SDK hoặc sửa Room DAO. Sửa CI `setup-java` 17, xác minh `./gradlew --version` nói 17 rồi mới chạy build. Đây là **case giả định**, không phải log của dự án thật.

Nếu sau đó lỗi mới xuất hiện `Failed to find Build Tools revision 34.0.0`, hãy coi đó là **một lỗi thiếu SDK khác**, không phải bằng chứng sửa JDK sai.

## 11. An toàn chuỗi cung ứng và quyền hạn của pipeline

Một pipeline tái tạo được nhưng dùng dependency không xác minh, action không review hoặc đặt khóa phát hành ở PR runner vẫn không an toàn.

### 11.1. Chuỗi tin cậy

```text
Repository commit (reviewed source + scripts)
   ↓
GitHub Actions runner/image (controlled identity)
   ↓
Action versions (tag or pinned commit SHA)
   ↓
JDK distribution (vendor/feature/patch, hash if needed)
   ↓
Wrapper JAR checksum (official Gradle)
   ↓
Gradle ZIP distributionSha256Sum (official Gradle)
   ↓
AGP/Kotlin/Compose/Room dependencies (versions + verify)
   ↓
Android SDK/Build Tools/NDK (package revisions/image)
   ↓
Artifact + provenance + protected release signing
```

Nếu một mắt xích là `latest` hoặc một cache không xác định, cấp độ tái lập/bảo đảm giảm tương ứng. Không có hệ thống nào an toàn tuyệt đối, nhưng **thấy rõ nguồn và trạng thái chốt** giúp phát hiện lệch môi trường sớm.

### 11.2. Cảnh giác với mã chạy lúc Gradle sync

Gradle build scripts, plugins, `settings.gradle.kts` và `buildSrc` **có thể thực thi mã** khi build/sync. Đối với checkout không tin cậy:

- Review source, script và plugin resolution trước khi chạy Wrapper.
- Xác minh JAR/ZIP và tránh đưa secrets vào môi trường untrusted PR.
- Dùng sandbox/runner không giữ credential nhạy cảm để chạy mã chưa được phê duyệt.
- Không tự động cho PR từ fork dùng production Play signing/SDK service-account secrets.
- Không biến `./gradlew build` thành công thành bằng chứng code an toàn.

### 11.3. Pin action theo commit SHA khi cần bảo đảm cao

Ví dụ **dạng cú pháp**:

```yaml
# Minh họa cú pháp pin action vào full commit SHA:
# Không phải một commit SHA thật để copy:
- uses: actions/checkout@<full-40-hex-reviewed-commit-sha>
```

Khi áp vào GitHub Actions, thay placeholder bằng **40 ký tự hex thật** của một release được review. Trong tài liệu mẫu `@v7`/`@v6` dễ đọc và phù hợp hướng dẫn, nhưng major tag có thể được cập nhật theo thời gian. Cần chính sách Dependabot/Renovate hoặc upgrade PR cập nhật action SHAs có kiểm thử, không khóa chết phiên bản lỗi bảo mật vĩnh viễn.

### 11.4. Không commit/báo cáo lộ secret

```text
KHÔNG commit:
  local.properties chứa sdk.dir của cá nhân
  release-signing.jks / passwords
  Google Play service account JSON key
  token backend, API credentials
  private repository credentials

KHÔNG đưa vào log CI:
  signing key/password
  --info/--debug output chứa secret
  bearer token trong command arguments
  nội dung ghi chú cá nhân từ test fixture
```

Nên sử dụng CI protected environment/secret store với quyền tối thiểu; masking log **không thay việc không in secret**. Nếu artifact/debug logs có dữ liệu nhạy cảm, hạn chế quyền đọc và thời gian lưu.

## 12. Bài thực hành: tái dựng NotePocket trên một runner mới

**Bối cảnh học tập:** Một đội phát triển NotePocket viết app Android bằng **Kotlin + Jetpack Compose**, lưu note offline với Room và đồng bộ bằng WorkManager. Pull request sửa danh sách ghi chú đã được review về logic, nhưng CI không build được. Nhiệm vụ của bạn là **chẩn đoán theo dữ kiện** và viết một kế hoạch chốt toolchain, không chỉnh lung tung nhiều bản cùng lúc.

Các log, mã commit và tình huống trong bài là **dữ kiện giả định**, riêng hai checksum Gradle 8.9 là giá trị chính thức đã nêu ở mục 3.

### 12.1. Bộ cấu hình tham chiếu

| Trường | Giá trị |
| --- | --- |
| Git commit của bài | `C1 = abc1234` (mã rút gọn, giả định). |
| Build module | `:app` |
| Android Gradle Plugin | `8.7.3` |
| Gradle Wrapper | `8.9`, bản `gradle-8.9-bin.zip` |
| Wrapper distribution SHA-256 | `d725d707bfabd4dfdc958c624003b3c80accc03f7037b5122c4b1d0ef15cecab` |
| Wrapper JAR SHA-256 | `498495120a03b9a6ab5d155f5de3c8f0d986a449153702fb80fc80e134484f17` |
| JDK chạy Gradle | Temurin **17** (feature version). |
| Android compileSdk | **35** |
| Android targetSdk/minSdk | **35 / 26** |
| SDK Platform | `platforms;android-35` |
| SDK Build Tools | `build-tools;34.0.0` |
| SDK CLI | Command-line Tools **22.0**, build **15859902** |
| CI OS label | `ubuntu-24.04` |
| Tasks chuẩn | `:app:lintDebug :app:testDebugUnitTest :app:assembleDebug` |

Giả định cả ba trường JDK/Gradle/SDK của bộ này **tương thích theo tài liệu đã được kiểm tra**. Không tự tăng `compileSdk` hay AGP khi giải câu chính.

### 12.2. Timeline chính: bốn lượt điều tra

**T0 — Máy A chạy được**

```text
Git commit: C1
$ java -version
openjdk version "17.0.x"
$ ./gradlew --version
Gradle 8.9
JVM: 17.0.x
$ sdkmanager --list_installed
platforms;android-35
build-tools;34.0.0
platform-tools

$ ./gradlew :app:assembleDebug
BUILD SUCCESSFUL
```

**T1 — CI job thất bại lần đầu**

```text
Git commit: C1 (same source)
$ java -version
openjdk version "11.0.23"

$ ./gradlew --version
Gradle 8.9
JVM: 11.0.23

> Android Gradle plugin requires Java 17 to run.
> You are currently using Java 11.
BUILD FAILED
```

**T2 — Đã đổi JDK, xuất hiện lỗi thứ hai**

```text
Git commit: C1
$ java -version
openjdk version "17.0.x"
$ ./gradlew --version
Gradle 8.9
JVM: 17.0.x
$ sdkmanager --list_installed
platforms;android-35
platform-tools

> Failed to find Build Tools revision 34.0.0
BUILD FAILED
```

**T3 — Cài đúng SDK package và chạy lại**

```text
Git commit: C1
JDK/Gradle: 17 / 8.9
SDK packages:
  platforms;android-35
  build-tools;34.0.0
  platform-tools

$ ./gradlew :app:lintDebug :app:testDebugUnitTest :app:assembleDebug
BUILD SUCCESSFUL
JUnit: PASS
Lint: PASS
Debug APK: app/build/outputs/apk/debug/app-debug.apk
```

**T4 — Một shell script khác gọi Gradle global**

```text
Git commit: C1
$ gradle --version
Gradle 9.4
$ ./gradlew --version
Gradle 8.9

Script được merge nhầm:
  gradle :app:assembleDebug
```

T4 **chỉ là một shell script độc lập chạy sau T3**; không có log đủ để kết luận lệnh Gradle global có thể build/không build trên môi trường ấy.

### 12.3. Các ca độc lập (không cộng dồn với timeline chính)

| Ca | Đầu vào/quan sát | Điều cần xét |
| --- | --- | --- |
| **S1 — Gradle quá cũ** | `AGP 8.7.3 + Gradle 8.6 + JDK 17 + compileSdk 35` | Có đáp ứng AGP minimum Gradle không? |
| **S2 — SDK mới hơn** | `AGP 8.7.3 + Gradle 8.9 + JDK 17 + compileSdk 37` | Cài `platforms;android-37` có đủ chứng minh hỗ trợ không? |
| **S3 — ZIP mismatch** | `distributionUrl=gradle-8.9-bin.zip`, `distributionSha256Sum` lại là hash `gradle-8.9-all.zip` | Wrapper nên làm gì? |
| **S4 — JAR mismatch** | ZIP đúng hash; `gradle-wrapper.jar` không khớp checksum official | Có thể chạy vì ZIP đúng không? |
| **S5 — Runner sạch không cache** | `./gradlew --offline :app:assembleDebug`, dependencies chưa tải | Có chứng minh commit bị lỗi không? |
| **S6 — Artifact khác hash** | Hai runner cùng C1, toolchain cơ bản giống nhau nhưng debug APK được ký bằng keystore khác | Có buộc kết luận logic app khác không? |
| **S7 — Dependency trôi** | Trong build script có `room-runtime:2.+` | Có thể cùng commit dùng bản Room khác không? |
| **S8 — Cache setup xung đột** | Workflow dùng `setup-java cache: gradle`, `setup-gradle` và thêm `actions/cache ~/.gradle` | Rủi ro gì? |
| **S9 — API SDK không đủ** | `compileSdk 35` nhưng chỉ cài `platforms;android-34` | Lỗi thuộc JDK, Gradle hay SDK? |
| **S10 — Test thiết bị** | Unit tests PASS, gọi `connectedDebugAndroidTest` nhưng runner không có emulator | Có thể coi đây là lỗi JDK không? |
| **S11 — Command-line tools** | Workflow dùng `sdkmanager` nhưng chưa provision Android CLI và `sdkmanager: command not found` | Bước setup nào thiếu? |
| **S12 — Signing secrets** | PR từ fork muốn gọi `bundleRelease` với production keystore | Có nên cấp khóa phát hành vào job này không? |

### 12.4. Câu hỏi thực hành

1. **T0:** Có thể nói máy A đã dùng Gradle nào? Dựa vào lệnh nào đáng tin hơn: `gradle --version` hay `./gradlew --version`?
2. **T1:** Nguyên nhân **được log chứng minh** là gì? Có cần sửa Kotlin target hay đổi SDK không?
3. **T1 → T2:** Sau khi thiết lập JDK 17, dấu hiệu nào chứng minh lỗi cũ đã được giải quyết, dù build vẫn fail?
4. **T2:** Thiếu package SDK cụ thể nào? Viết lệnh cài đúng package.
5. Vì sao `compileSdk=35` nhưng SDK Build Tools có thể là `34.0.0` trong bộ tham chiếu?
6. **T3:** Liệt kê ba task đã PASS và artifact được tạo. Trong số này có task nào tự chạy Compose UI instrumentation tests trên emulator không?
7. **T4:** Vì sao `gradle :app:assembleDebug` không đúng ý định “chốt Gradle 8.9”? Viết lệnh đúng.
8. Viết tên **bốn file Wrapper** phải được Git theo dõi và mục đích của từng file.
9. Phân biệt checksum chính thức **ZIP** và checksum **Wrapper JAR** của Gradle 8.9 trong đề.
10. **S3:** Chọn `-all.zip` checksum cho `-bin.zip` có an toàn không? Phải khắc phục thế nào?
11. **S4:** Nếu ZIP hash đúng nhưng Wrapper JAR sai, có thể tắt wrapper validation để merge không? Vì sao?
12. **S1:** Gradle 8.6 có đủ với AGP 8.7.3 không? Phải đối chiếu tài liệu nào?
13. **S2:** AGP 8.7 hỗ trợ compileSdk 37 chỉ vì SDK Platform 37 đã cài được không? Hướng nâng đúng?
14. **S5:** Giải thích vì sao build sạch với `--offline` thiếu cache bị fail không có nghĩa source code sai. Để thử tái tạo từ máy sạch, cần điều kiện gì?
15. **S6:** Hai debug APK khác hash khi ký bằng keystore khác có chứng minh Kotlin code khác không? Nếu yêu cầu bit-for-bit cần kiểm tra thêm những đầu vào nào?
16. **S7:** `2.+` ở dependency Room có ảnh hưởng khả năng tái dựng không? So sánh Version Catalog, Dependency Locking và Dependency Verification.
17. **S8:** Vì sao không nên bật ba cơ chế Gradle User Home cache cùng lúc? Nên chọn ai chịu trách nhiệm trong workflow mẫu?
18. **S9:** Runner chỉ có `platforms;android-34` trong khi `compileSdk=35`. Phân loại lỗi và cách xác minh sau cài.
19. **S10:** Tại sao `connectedDebugAndroidTest` cần emulator/device và không tương đương `testDebugUnitTest`?
20. **S11:** Khi `sdkmanager` không có trên PATH, cần setup cái gì trước? Vì sao cài JDK 17 chưa đủ?
21. **S12:** Có nên cung cấp Play signing secrets cho PR từ fork để “test build” không? Job nào phù hợp hơn?
22. Trong mẫu GitHub Actions, những gì **đã khóa chính xác** và những gì **chưa chốt đến từng byte** (ít nhất bốn ví dụ)?
23. Đề xuất **trình tự nâng** lên một bộ AGP/Gradle/JDK/SDK mới mà không phá CI, theo các nhóm thay đổi có thể review.
24. Nêu ít nhất **mười điểm** phải có trong bằng chứng một build CI có thể tái tạo: commit, JDK, Gradle, SDK, plugin, task, checksum, artifact và điều kiện runner.

## 13. Tự đối chiếu bài thực hành

**1.** T0 dùng **Gradle 8.9** vì `./gradlew --version` báo 8.9. `gradle --version` chỉ kiểm tra Gradle cài global trên PATH; một repo có Wrapper phải dùng **`./gradlew`** để xác nhận bộ build đã chốt.

**2.** Log T1 chứng minh Gradle daemon chạy **JDK 11** trong khi AGP yêu cầu **JDK 17**. Bước sửa ưu tiên là setup JDK 17 cho process Gradle; chưa có bằng chứng phải đổi Kotlin target, SDK, Room hoặc Compose code.

**3.** T2 có `java -version=17` và `./gradlew --version=Gradle 8.9/JVM 17`, đồng thời lỗi “requires Java 17” **không còn xuất hiện**. Build vẫn fail vì thiếu SDK Build Tools là một lỗi **khác**, không chứng minh việc sửa JDK thất bại.

**4.** Thiếu **`build-tools;34.0.0`**. Với SDK CLI đã provision/licensed:

```bash
sdkmanager --install "build-tools;34.0.0"
sdkmanager --list_installed
```

Kiểm tra thư mục `$ANDROID_HOME/build-tools/34.0.0` (hoặc SDK root thực), sau đó chạy lại cùng task.

**5.** `compileSdk=35` quyết định Android API stubs/platform. `Build Tools 34.0.0` là phiên bản công cụ đóng gói/build; AGP 8.7 ghi nhận min/default là 34.0.0 và tối đa API 35. Hai số không cần bằng nhau.

**6.** T3 chạy **`:app:lintDebug`**, **`:app:testDebugUnitTest`** và **`:app:assembleDebug`**, tạo `app/build/outputs/apk/debug/app-debug.apk` trong ví dụ. Không có `connectedDebugAndroidTest` nên **chưa** chạy Compose instrumentation test trên emulator/thiết bị.

**7.** Lệnh `gradle :app:assembleDebug` dùng **Gradle global 9.4** của T4, bỏ qua ý định Wrapper 8.9. Lệnh đúng:

```bash
./gradlew :app:assembleDebug
```

T4 không đủ log để kết luận Gradle 9.4 build thành công/thất bại; chỉ đủ chứng minh script **không dùng bộ Gradle đã chốt**.

**8.** Bốn file: `gradlew` (POSIX launcher), `gradlew.bat` (Windows launcher), `gradle/wrapper/gradle-wrapper.jar` (bootstrap), `gradle/wrapper/gradle-wrapper.properties` (Gradle ZIP URL/version/checksum). Commit cả bốn, giữ executable bit của `gradlew`.

**9.** ZIP SHA-256 của `gradle-8.9-bin.zip` là **`d725d707bfabd4dfdc958c624003b3c80accc03f7037b5122c4b1d0ef15cecab`**. JAR SHA-256 trong bài là **`498495120a03b9a6ab5d155f5de3c8f0d986a449153702fb80fc80e134484f17`**. Chúng bảo vệ **hai artifact khác nhau**, không hoán đổi được.

**10.** S3 **không an toàn**: SHA của `-all.zip` không phù hợp `-bin.zip`. Wrapper phải fail khi verify ZIP; sửa `distributionSha256Sum` theo checksum `-bin.zip` chính thức **hoặc** đổi cả URL và checksum sang `-all.zip` sau review, không tắt xác minh.

**11.** S4 **không nên merge**. Wrapper JAR được thực thi trước khi ZIP Gradle tải/xác minh, nên ZIP checksum đúng không bảo vệ được JAR bị thay. Kiểm tra JAR hash với bản official; nếu không giải thích được, tái tạo từ nguồn tin cậy, không disable validation.

**12.** S1 **không đủ**: AGP 8.7 yêu cầu Gradle tối thiểu **8.9**, do đó Gradle 8.6 sai bộ. Tra [AGP 8.7 release notes](https://developer.android.com/build/releases/agp-8-7-0-release-notes) và bảng AGP/Gradle, cập nhật Wrapper có checksum.

**13.** S2 **không thể suy** AGP 8.7 hỗ trợ compileSdk 37 chỉ vì `platforms;android-37` cài được; release notes AGP 8.7 cho max API 35. Chọn một AGP/Gradle/JDK/SDK phù hợp theo bảng **API level tối thiểu**, nâng trên branch và test migration trước khi merge.

**14.** S5 fail offline trên runner sạch vì dependency caches chưa có. Để kiểm thử rebuild từ đầu, cần JDK/SDK/Wrapper đã chốt, repository/mirror có thể truy cập hoặc dependency bundle có kiểm chứng, chấp thuận licenses và đủ tài nguyên. Chạy build bình thường có mạng từ nguồn đã xác minh, không bắt đầu bằng `--offline` khi thiếu cache.

**15.** S6 không chứng minh Kotlin code khác: debug signing keys khác tạo APK hash khác. Nếu cần byte-identical, phải kiểm soát source, JDK patch, compiler/AGP/SDK/NDK, dependency artifacts, timestamps/ZIP metadata, generated IDs, signing identity và OS/image, rồi so DEX/resources/natives và output hash.

**16.** S7 `2.+` có thể resolve Room patch/minor khác theo thời điểm. **Catalog** cố định versions khai báo trực tiếp; **Dependency Locking** ghi lại phiên bản resolved/transitive; **Dependency Verification** kiểm bytes/signatures artifacts. Các cơ chế bổ sung nhau, không thay thế nhau.

**17.** S8 nhiều cache writers cùng `~/.gradle` có thể xung đột/restore sai khiến CI khó debug. Chọn **`gradle/actions/setup-gradle`** làm cơ chế Gradle User Home cache trong workflow mẫu, không thêm `cache: gradle` của `setup-java` hoặc `actions/cache` cho cùng dữ liệu mà không có kiến trúc cache rõ ràng.

**18.** S9 là lỗi **Android SDK Platform thiếu API 35**. Cài `sdkmanager --install "platforms;android-35"`; xác minh `android.jar` và `sdkmanager --list_installed`, rồi build lại cùng JDK/Wrapper. Không sửa `compileSdk` xuống 34 chỉ để CI xanh nếu app cần API 35.

**19.** `testDebugUnitTest` chạy JVM unit tests trong môi trường build, còn `connectedDebugAndroidTest` cài app/test APK lên **emulator hoặc thiết bị** để thực thi instrumentation như Compose UI tests, Room/device API tests. Thiếu emulator là lỗi **hạ tầng instrumented test**, không phải tự động lỗi Java.

**20.** S11 thiếu **Android SDK Command-line Tools** hoặc PATH tới `sdkmanager`. Setup `android-actions/setup-android` hay provision Android CLI phiên bản đã chốt trước, rồi mới cài SDK Platform/Build Tools. JDK cung cấp runtime Gradle, không tự cài Android SDK packages.

**21.** S12 **không** cấp production signing keystore/Play credential cho PR từ fork. PR dùng debug assemble/lint/unit tests với quyền hạn tối thiểu; `bundleRelease` và Play upload thuộc protected job/environment có approval, secrets và provenance riêng.

**22.** Trong workflow, những gì có version **rõ** gồm: `distributionUrl=gradle-8.9-bin.zip`, SHA ZIP và JAR official, `AGP 8.7.3`, `compileSdk 35`, `build-tools 34.0.0`, `cmdline-tools build 15859902`, OS label `ubuntu-24.04`, JDK **major 17** và action **major tags**. Chưa đến từng byte: JDK 17 patch chưa khóa, `platform-tools` package revision chưa cố định, Ubuntu runner image patch thay đổi, actions tags có thể update, dynamic/transitive deps nếu không lock/verify, debug keystore có thể khác.

**23.** Trình tự nâng hợp lý: (a) lập ma trận phiên bản mới cần hỗ trợ và lý do; (b) PR chốt **Wrapper URL/ZIP SHA/JAR** cùng AGP tương thích; (c) kiểm tra JDK Gradle runtime và Kotlin/Compose compiler plugin; (d) nâng SDK Platform/Build Tools/NDK đúng mức, update CI provisioning; (e) update dependency catalogs/locks/verification; (f) build sạch + lint/unit/instrumented + benchmark đại diện; (g) review artifact hash/provenance và release gate. Có thể chia PR theo phạm vi, nhưng mỗi commit ứng dụng phải giữ một **bộ phiên bản nội bộ tương thích**, không để CI chạy một cấu hình nửa nâng nửa cũ.

**24.** Một bộ chứng cứ tối thiểu gồm: **(1)** commit SHA và nhánh/PR; **(2)** runner OS/architecture/image revision; **(3)** JDK vendor/version/JVM Gradle; **(4)** `./gradlew --version`; **(5)** Gradle ZIP URL + SHA; **(6)** Wrapper JAR hash và xác minh; **(7)** AGP/Kotlin/Compose plugin versions; **(8)** `compileSdk` và list SDK Platform/Build Tools/NDK revisions; **(9)** repository/dependency locks và verification state; **(10)** tasks/flags đã chạy; **(11)** lint/JUnit/instrumentation results; **(12)** artifact path/SHA/signing identity tương ứng; **(13)** số lần lặp/cache mode và nguồn input; **(14)** lỗi/caveats/approval trail. Khi artifact hash khác, ghi rõ **vì sao**, không đổi tên “tái tạo thành công” thành “bit-for-bit” nếu chưa có chứng cứ.

## 14. Checklist trước khi merge cấu hình CI Android

Một pull request “chốt toolchain” nên có các điểm sau:

- **Repo sạch:** chỉ file cần thiết đã đổi; không commit `local.properties`, `~/.gradle`, SDK binary, keystore hoặc secret.
- **Wrapper đầy đủ:** `gradlew`, `gradlew.bat`, `gradle-wrapper.jar`, `gradle-wrapper.properties` đều được theo dõi; `gradlew` có executable bit.
- **Wrapper version:** `distributionUrl` là URL phiên bản **cố định** qua HTTPS, không `latest`/nightly mặc định.
- **ZIP checksum:** `distributionSha256Sum` là SHA-256 của đúng ZIP, lấy từ nguồn Gradle chính thức; không dùng hash JAR thay ZIP.
- **Wrapper JAR:** checksum xác minh độc lập và CI bật Wrapper validation; không chạy Wrapper lạ trên máy có secret.
- **JDK:** `java -version` và `./gradlew --version` cho Gradle runtime đúng JDK; IDE/CI không có đường dẫn override sai.
- **Compiler toolchains:** Kotlin `jvmToolchain` và Java `source/targetCompatibility` nhất quán với plugin, không nhầm với JDK của Gradle daemon.
- **AGP:** plugin version chốt và đã được tra bảng tương thích với Gradle/SDK; không dùng AGP quá cũ cho API quá mới.
- **SDK Platform:** có `platforms;android-N` khớp `compileSdk`; không tự giả định `targetSdk` là package khác.
- **Build Tools:** có revision đã chọn; AGP min/default đã được kiểm tra; NDK/CMake nếu module native có dùng.
- **Command-line Tools:** CLI cụ thể, SDK root đúng, licenses theo chính sách; package inventory xuất hiện trong log.
- **Dependencies:** không dùng `2.+`/`latest.release` khi cần tái lập; catalog, lock files và verification metadata được review.
- **Cache:** có thể xóa/không có cache vẫn build được với nguồn dependency đã pin; không có các cache writers chồng lấn vô cớ.
- **CI tasks:** lint, unit test, assemble chạy bằng **`./gradlew`**; instrumentation dùng emulator/thiết bị nếu có job.
- **Artifacts:** path/hash và kết quả tests được lưu với retention phù hợp; debug APK không bị nhầm với bản release Play.
- **Secrets:** PR không được access production keystore, Play API credentials; job release có protected environment và approval.
- **Rebuild evidence:** lưu commit, toolchain fingerprint, SDK inventory, task flags, artifact hash và giới hạn so sánh.
- **Review:** mọi nâng version qua PR riêng hoặc nhóm commit có thể review, không tự động chạy bản mới nhất không qua test.
- **Rollback:** có thể checkout commit trước với Wrapper/toolchain đã biết, không dựa vào SDK cache một người dùng duy nhất.
- **Tính đúng đắn app:** Room migrations, ViewModel/Flow, Compose UI và WorkManager offline-first vẫn hoạt động sau thay đổi build.
- **Phát hành:** qua Google Play cần đáp ứng Play policy, target SDK, signing, AAB và kiểm thử thiết bị, không chỉ build xanh.

### Ghi nhớ

**Một bản Android CI tái tạo được bắt đầu từ ba việc: chốt JDK chạy Gradle, chốt Android SDK cần thiết và chạy Gradle bằng Wrapper nằm trong Git.** Hãy dùng bản AGP/Kotlin/Compose phù hợp, lưu `distributionSha256Sum` cho ZIP, xác minh `gradle-wrapper.jar`, khai báo đúng SDK Platform/Build Tools và ghi lại toolchain fingerprint trong CI.

**`./gradlew` là hợp đồng build; `gradle` global không phải.** Version Catalog, dependency locking, verification và image pinning nâng mức tái lập nhưng **không biến mọi APK thành bit-for-bit identical**. Nếu hai job tạo hash khác, tìm nguyên nhân trong signing/packaging/compiler/inputs trước khi kết luận. Khi build fail, hãy sửa đúng trục có bằng chứng — JDK, Wrapper, SDK hay dependency — rồi chạy lại cùng commit.

Đối với NotePocket, một pipeline đáng tin không chỉ tạo APK mà còn bảo vệ **tính đúng đắn** của giao diện Compose, lưu trữ Room, tác vụ WorkManager và đường phát hành Play.

## 15. Nguồn tài liệu chính thức và điểm cần kiểm tra khi nâng phiên bản

Các đường dẫn sau phục vụ **đối chiếu nội dung** khi người học thay bộ AGP/JDK/SDK hoặc cấu hình CI. Một số API/action major tags thay đổi theo thời gian; xem phiên bản release đang sử dụng trước khi áp vào dự án thật.

- [Android Developers — Java versions in Android builds](https://developer.android.com/build/jdks): JDK chạy Gradle, Gradle JDK setting, JVM toolchain và Java/Android APIs.
- [Android Developers — About the Android Gradle plugin](https://developer.android.com/build/releases/about-agp): bảng AGP ↔ Gradle, Android Studio và API level.
- [Android Developers — Android Gradle Plugin 8.7 release notes](https://developer.android.com/build/releases/agp-8-7-0-release-notes): Gradle tối thiểu 8.9, JDK 17, Build Tools 34.0.0 và API 35.
- [Android Developers — Android SDK sdkmanager/Android CLI](https://developer.android.com/tools/sdkmanager): các package IDs, install/list, CLI và licenses.
- [Android Developers — Android command-line tools](https://developer.android.com/studio#command-line-tools-only): tải và kiểm tra Command-line Tools versions.
- [Gradle — Gradle Wrapper](https://docs.gradle.org/current/userguide/gradle_wrapper.html): bốn file Wrapper, phiên bản, distribution SHA-256, cập nhật Wrapper.
- [Gradle — Release checksums](https://gradle.org/release-checksums/): SHA-256 của `-bin.zip`, `-all.zip` và Wrapper JAR theo version.
- [Gradle — Securing the build tool](https://docs.gradle.org/current/userguide/securing_build_tool.html): verification của Wrapper, nguồn đáng tin và review.
- [Gradle — Dependency Locking](https://docs.gradle.org/current/userguide/dependency_locking.html): ghi lại phiên bản dependencies đã resolve.
- [Gradle — Verifying Dependencies](https://docs.gradle.org/current/userguide/dependency_verification.html): checksum/signatures của artifacts.
- [Gradle — GitHub Actions](https://docs.gradle.org/current/userguide/github-actions.html): `gradle/actions/setup-gradle`, Wrapper validation, cache và build metadata.
- [GitHub — actions/setup-java](https://github.com/actions/setup-java): chọn Temurin/JDK version, `JAVA_HOME`, dependency cache.
- [GitHub — android-actions/setup-android](https://github.com/android-actions/setup-android): setup CLI theo build number, SDK packages và license behavior.
- [GitHub — gradle/actions/setup-gradle](https://github.com/gradle/actions/blob/main/docs/setup-gradle.md): Wrapper JAR validation, Gradle User Home cache và các tùy chọn bảo vệ.
- [GitHub — actions/upload-artifact](https://github.com/actions/upload-artifact): lưu build artifact, retention và digest.
- [Android Developers — Build and run apps](https://developer.android.com/studio/build/building-cmdline): build tasks APK/AAB bằng command-line.
- [Android Developers — Testing Android apps](https://developer.android.com/training/testing): unit/instrumented tests, chiến lược kiểm thử.
- [Android Developers — Room](https://developer.android.com/training/data-storage/room): integration tests/migration/schema để đảm bảo đúng dữ liệu khi build toolchain đổi.
- [Android Developers — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager): worker constraints/retry và test hoạt động ngoại tuyến.
- [Android Developers — Play release overview](https://developer.android.com/studio/publish): phát hành Android App Bundle, signing và kiểm tra Google Play.
