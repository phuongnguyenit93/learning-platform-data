# Chạy kiểm thử instrumented trên thiết bị hoặc máy ảo của pipeline

**Chương:** Tích hợp liên tục  
**Học phần:** `ANDROID_APPLICATION_DEVELOPMENT` — Xây dựng ứng dụng Android bằng Kotlin và Jetpack Compose. Tổ chức màn hình với ViewModel và luồng dữ liệu, lưu trữ bằng Room, đồng bộ khi mất mạng và xử lý tác vụ nền với WorkManager. Kiểm thử trên thiết bị, đo hiệu năng và phát hành qua Google Play.  
**Mục tiêu trọng tâm:** Biến kiểm thử instrumented từ việc “chỉ chạy được trên máy của lập trình viên” thành một **bước CI có thiết bị Android thực hoặc máy ảo được quản lý**, phát hiện lỗi bằng exit code, lưu báo cáo và bảo vệ dữ liệu kiểm thử.

> **Nguyên tắc:** `src/androidTest` cần một Android runtime thực sự (emulator hoặc điện thoại), được cài **app APK + test APK** và chạy bằng instrumentation runner. `testDebugUnitTest` trên JVM **không** thay thế `connectedDebugAndroidTest`. Pipeline chỉ được báo xanh khi các test bắt buộc đã **được phát hiện, chạy thành công, không bị bỏ qua vì thiếu thiết bị**, và kết quả/bằng chứng được giữ lại.

Ví dụ xuyên suốt là ứng dụng **Sổ tay học Android** dùng Kotlin, Jetpack Compose, ViewModel + `StateFlow`, Room để lưu ghi chú offline, WorkManager để đồng bộ khi có mạng. Bài có thể áp dụng với GitHub Actions, GitLab CI, Jenkins, Buildkite hoặc runner nội bộ nếu thay đúng cú pháp và hạ tầng; cấu hình workflow đầy đủ bên dưới dùng **GitHub Actions + Android Emulator** để cụ thể hóa luồng. Mọi package name, device profile, account và dữ liệu note đều là **giả định phục vụ học tập**; không có yêu cầu `SPECIAL_NOTE` bổ sung.

## 1. Kết quả học tập

Sau bài, bạn có thể:

1. Phân biệt **local JVM unit tests** (`src/test`) với **Android instrumented tests** (`src/androidTest`).
2. Giải thích quan hệ giữa app APK, test APK, `AndroidJUnitRunner`, Android device, ADB và Android Gradle Plugin (AGP).
3. Lựa chọn **Android Emulator trên runner**, **Gradle build-managed virtual devices**, **thiết bị vật lý gắn runner** hoặc **Firebase Test Lab** theo ràng buộc hạ tầng.
4. Thiết lập `testInstrumentationRunner`, dependencies AndroidX Test/Compose UI Test/Room/WorkManager test đúng source set.
5. Chạy `./gradlew :app:connectedDebugAndroidTest` khi có thiết bị `adb devices` sẵn.
6. Hiểu cách Gradle Managed Devices tạo, khởi động, kiểm thử và thu report bằng task `<deviceName>DebugAndroidTest`.
7. Kiểm tra điều kiện **ADB boot hoàn tất**, `sys.boot_completed`, test user/package và thiết bị không offline.
8. Hiểu hardware acceleration/KVM và tại sao một cloud runner không hỗ trợ nested virtualization có thể khiến emulator chậm hoặc không boot.
9. Viết GitHub Actions job checkout → JDK/Gradle → KVM → emulator → connectedAndroidTest → upload reports.
10. Phân biệt `ANDROID_HOME`/Android SDK installation, Java toolchain, AGP, Gradle Wrapper, emulator system image và ABI.
11. Dùng Gradle task/exit code để làm **quality gate**, không che test fail bằng `|| true`.
12. Biết reports JUnit XML, HTML, logcat, screenshot/artifact và vai trò khi CI fail.
13. Cô lập test dữ liệu giữa các lượt chạy, không tái sử dụng account/token/dữ liệu production.
14. Viết instrumented test cho Room query, Compose màn hình danh sách, auth gate và WorkManager với fake dependencies.
15. Hiểu vì sao `runTest`/coroutine virtual clock **không** tự quản boot emulator, SQLite I/O thật, Compose frame clock hoặc WorkManager scheduler.
16. Thiết kế chiến lược permissions, network, animation, locale, font scale và orientation ổn định.
17. Chạy test trên nhiều API levels/form factors bằng CI matrix hoặc Gradle managed devices group.
18. Cân nhắc Android Test Orchestrator để **cô lập process/test**, với chi phí thời gian và các giới hạn của clear data.
19. Chia sharding hợp lý và nhận biết test phụ thuộc thứ tự/đụng nhau.
20. Phân loại lỗi **code**, **test flaky**, **emulator boot**, **ADB/offline**, **SDK/config**, **hạ tầng CI**, **thiết bị phần cứng**.
21. Đảm bảo pipeline không báo “PASS” khi test bị skip/không có tests, emulator không tồn tại hoặc báo cáo không được sinh.
22. Kiểm soát thời gian, chi phí runner, caching và quy tắc retry mà **không biến test fail thật thành màu xanh**.
23. Bảo vệ secrets, artifacts, permission trên PR không tin cậy và tránh tải mã không kiểm soát trên self-hosted runner.
24. Đọc và điều tra failure evidence để quyết định sửa code, sửa test hay sửa hạ tầng.
25. Đánh giá khi nào nên chuyển từ emulator CI sang device farm/thiết bị thật cho BLE, NFC, camera, biometric và latency đặc thù.
26. Lập kế hoạch kiểm thử theo PR, nightly và trước phát hành, liên kết quality gate với phát hành Google Play.

**Điều kiện tiên quyết:** Biết cách chạy Gradle Wrapper, Android build variants, Kotlin/JUnit4, Android emulator/ADB, Compose và Room. Không cần có quyền truy cập pipeline thật để hiểu các bước; mọi hướng dẫn “chạy” đều cần áp vào một repo/hệ thống được phép trước khi thực thi.

## 2. Phân biệt các tầng kiểm thử và quyết định dùng thiết bị

### 2.1. JVM unit test khác gì instrumented test?

| Thuộc tính | JVM local unit test | Android instrumented test |
| --- | --- | --- |
| Thư mục | `app/src/test` | `app/src/androidTest` |
| Runtime | JVM của máy build | Android runtime trên emulator/điện thoại |
| Gradle task điển hình | `:app:testDebugUnitTest` | `:app:connectedDebugAndroidTest` |
| Runner | JUnit trên JVM | `AndroidJUnitRunner` trong Android |
| Android Framework thật | Không, thường stub/mocks | Có, theo OS của device |
| Room in-memory thực | Có giới hạn nếu thiếu Android runtime | Có, trên SQLite Android/test DB |
| Compose UI semantics + Activity | Không chạy UI runtime Android như device | Có, qua `ComposeTestRule` |
| WorkManager integration | Chủ yếu fake/unit logic | Có thể dùng `work-testing` + framework/device |
| Giá chạy CI | Thường thấp, rất nhanh | Cao hơn vì emulator boot/install/ADB |
| Điều phải lưu | Unit JUnit XML | AndroidTest XML, HTML, device evidence |

Test `runTest` với fake repository có thể kiểm logic debounce offline; nó **không** chứng minh giao diện đã compose hay `Room` SQLite thật query đúng.

### 2.2. Thư mục ví dụ

```text
notebook-android/
  gradlew
  gradlew.bat
  gradle/wrapper/gradle-wrapper.properties
  settings.gradle.kts
  app/
    build.gradle.kts
    src/
      main/java/com/example/notebook/...
      test/java/com/example/notebook/...
        NoteFilterReducerTest.kt
        DraftDebounceTest.kt
      androidTest/java/com/example/notebook/...
        RoomNotesDaoTest.kt
        NotebookComposeTest.kt
        WorkManagerSchedulingTest.kt
        DeepLinkUiTest.kt
```

Đây là sơ đồ dự án minh họa, **không** phải khai báo rằng repo đã có các tệp này. Bài học chỉ sửa Markdown được giao; không tạo build scripts hay test files trong project thật.

### 2.3. Một test tốt là câu trả lời cho một rủi ro

Ứng dụng Sổ tay học có những rủi ro cần device:
- **Room:** A/N01 không bị lẫn với B/N01 khi truy vấn note chưa đọc.
- **Compose:** user chọn `Chưa đọc` thấy đúng N01, N03; Back từ detail không reset filter.
- **Permissions:** ảnh/tệp đính kèm có luồng từ chối quyền an toàn (trên API liên quan).
- **WorkManager:** job chỉ chạy khi constraint đáp ứng và không làm mất operation pending.
- **Navigation/App Links:** intent từ OS được nhận đúng Activity/task policy.
- **Release:** app có thể được cài và chạy trong Android OS version hỗ trợ.

Không cần đưa tất cả vào một test E2E dài. Test nhỏ đủ cô lập nguyên nhân, vài test E2E bao trùm user journey.

## 3. Bốn lựa chọn chạy instrumented tests trong CI

| Lựa chọn | Cách hoạt động | Phù hợp khi | Giới hạn |
| --- | --- | --- | --- |
| **ADB connected emulator** | CI khởi động AVD rồi chạy `connectedDebugAndroidTest` | GitHub Actions/Linux có KVM, tối ưu workflow tự quản | Cần SDK/system image, boot, hardware acceleration |
| **Gradle build-managed device** | AGP quản máy ảo theo DSL và task | Muốn local/CI nhất quán, declarative device config | Runner phải đủ CPU/RAM/ảo hóa; AGP version phải hỗ trợ |
| **Thiết bị thật tại self-hosted runner** | ADB qua USB/device lab | Hardware camera/BLE/NFC, OEM quirks, low-end | Bảo trì, pin, USB, locks, dữ liệu thật cần cách ly |
| **Firebase Test Lab/device farm** | Upload app APK+test APK, chọn thiết bị ma trận | Multi-device, device cloud, ít quản lý AVD | Quota/cost, upload/download artifacts, hạn chế network/hardware |

### 3.1. Lựa chọn cho PR và nightly

Gợi ý (là **chiến lược đề xuất**, không phải cấu hình bắt buộc):
- **PR:** JVM tests + một instrumented smoke suite trên emulator API tiêu biểu.
- **Merge vào main:** suite lớn hơn, ít nhất một profile thiết bị ổn định.
- **Nightly:** ma trận nhiều API/form factors và failure capture đầy đủ.
- **Release candidate:** thêm device farm/thiết bị thật cho camera/BLE/OEM/permission flows và phép đo hiệu năng nếu cần.

Cách này giữ feedback PR nhanh mà không hy sinh coverage môi trường thật.

### 3.2. Những tính năng không thể xác nhận đầy đủ trên emulator

- Bluetooth LE scanning / NFC thực, pairing với peripheral thật;
- camera sensor chất lượng đặc thù, biometrics enrollment/hardware;
- lỗi sản xuất của một OEM, media codecs/hardware acceleration riêng;
- latency, pin, nhiệt/flash I/O theo model thật;
- GPS/network handoff hoặc push notification delivery production;
- Play Integrity/Play services behaviors trong môi trường chứng nhận.

Có thể **fake capability** để test UI degrade gracefully, nhưng không gọi fake test là integration test phần cứng thành công.

## 4. Thiết lập Gradle cho Android instrumented tests

### 4.1. Dùng đúng testInstrumentationRunner

Ví dụ `app/build.gradle.kts` (trích đoạn):

```kotlin
plugins {
    id("com.android.application")
    // Các plugin Kotlin/Compose/KSP cần theo cấu hình dự án.
}

android {
    namespace = "com.example.notebook"
    compileSdk = 35 // Ví dụ; phải căn theo AGP/SDK thực tế.

    defaultConfig {
        applicationId = "com.example.notebook"
        minSdk = 23
        targetSdk = 35

        testInstrumentationRunner =
            "androidx.test.runner.AndroidJUnitRunner"
    }

    testOptions {
        animationsDisabled = true
    }
}

dependencies {
    androidTestImplementation(
        "androidx.test.ext:junit:<androidx-junit-version>"
    )
    androidTestImplementation(
        "androidx.test:runner:<androidx-test-version>"
    )
    androidTestImplementation(
        "androidx.test:core:<androidx-core-version>"
    )
    androidTestImplementation(
        "androidx.test.espresso:espresso-core:<espresso-version>"
    )
    androidTestImplementation(
        "androidx.compose.ui:ui-test-junit4:<compose-version>"
    )
    androidTestImplementation(
        "androidx.room:room-testing:<room-version>"
    )
    androidTestImplementation(
        "androidx.work:work-testing:<work-version>"
    )

    // Khi dùng createAndroidComposeRule và debug Compose UI:
    debugImplementation(
        "androidx.compose.ui:ui-test-manifest:<compose-version>"
    )
}
```

**Không copy nguyên để build:** Đây là **trích đoạn minh họa**, không có đầy đủ build config/plugin versions/Compose setup; chuỗi `<...-version>` là placeholder cần thay từ version catalog thật. Với AGP 9+/Kotlin plugin và Compose compiler/Room 3, cấu hình chi tiết có thể khác; tham chiếu đúng phiên bản đang dùng. `minSdk=23` phù hợp phạm vi Room mới trong ví dụ, nhưng không ép mọi dự án đổi minSdk.

### 4.2. Các test dependencies có nhiệm vụ riêng

- `androidx.test.ext:junit`: JUnit4 Android runner integration.
- `androidx.test:runner`: instrumentation test runner.
- `androidx.test:core`: `ApplicationProvider` và helper APIs.
- `espresso-core`: tương tác/synchronization với Android Views.
- `ui-test-junit4`: Compose UI test rule/semantics.
- `room-testing`: hỗ trợ test Room/migration.
- `work-testing`: `WorkManagerTestInitHelper`/`TestDriver`.
- `ui-test-manifest`: bổ sung manifest phục vụ một số UI test setups ở debug.

Không bắt buộc cài tất cả nếu suite chưa dùng. Dùng version catalog và dependency alignment, không đổi ngẫu nhiên version của Kotlin/AGP để giải quyết test CI fail do thiếu emulator.

### 4.3. App APK và test APK là hai artifact khác nhau

Một instrumentation run cần:
1. **App APK** theo build variant, ví dụ `app-debug.apk`.
2. **Test APK** theo androidTest variant, ví dụ `app-debug-androidTest.apk`.
3. **Device** chạy đúng Android/ABI, ADB có trạng thái `device`.
4. Runner class khớp manifest của test APK, ví dụ `androidx.test.runner.AndroidJUnitRunner`.

`assembleDebug` chỉ tạo app APK; nó **không** chạy tests. `assembleDebugAndroidTest` có thể build test APK; `connectedDebugAndroidTest` build/install/chạy rồi tạo reports cho thiết bị đã kết nối.

### 4.4. Run đúng variant/task

| Mục tiêu | Lệnh |
| --- | --- |
| JVM tests debug | `./gradlew :app:testDebugUnitTest` |
| Build app debug | `./gradlew :app:assembleDebug` |
| Build Android test APK | `./gradlew :app:assembleDebugAndroidTest` |
| Chạy instrumented debug trên device có ADB | `./gradlew :app:connectedDebugAndroidTest` |
| Chạy mọi connected device tests phù hợp project | `./gradlew connectedCheck` |
| Run Gradle managed device cụ thể | `./gradlew :app:pixel2api35DebugAndroidTest` (nếu DSL tạo thiết bị tên `pixel2api35`) |

Task chính xác phụ thuộc `buildTypes`, flavors, product dimensions, app/library module, AGP và device definitions. Kiểm `./gradlew :app:tasks --all` trong **project được phép** khi cần tìm task, không suy từ tên bài.

### 4.5. Trước khi chạy: test runner và ABI

- Verify applicationId/testApplicationId/runner tương thích.
- API của device ≥ `minSdk` và các test annotations `@SdkSuppress`.
- Emulator system image ABI phù hợp host/virtualization; x86_64 thường thực tế với Linux KVM, nhưng device farm có ARM thật.
- Nếu test yêu cầu Google Play services, dùng system image hỗ trợ Google APIs/Play, không dùng image AOSP trần và kỳ vọng GMS tồn tại.
- Không dùng release signing key hay production OAuth secrets chỉ để chạy Compose/Room tests.

## 5. Viết instrumented test có thể chạy trên emulator

### 5.1. Test tối thiểu xác nhận Android runtime

```kotlin
package com.example.notebook

import android.content.Context
import androidx.test.core.app.ApplicationProvider
import androidx.test.ext.junit.runners.AndroidJUnit4
import org.junit.Assert.assertEquals
import org.junit.Test
import org.junit.runner.RunWith

@RunWith(AndroidJUnit4::class)
class PackageSmokeTest {

    @Test
    fun runsInsideAndroidAndUsesTestAppContext() {
        val context =
            ApplicationProvider.getApplicationContext<Context>()

        assertEquals(
            "com.example.notebook",
            context.packageName
        )
    }
}
```

**Giải thích:** Test này chứng minh test được chạy trong Android runtime và đọc được target app context. `com.example.notebook` phải thay đúng `applicationId` build variant; với flavor `.debug` hoặc `applicationIdSuffix`, expected package khác. Test **không** chứng minh Room/Compose đã chạy.

### 5.2. Một test thất bại có chủ ý để thử pipeline

Trong **nhánh thử nghiệm riêng** (không merge):
```kotlin
@Test
fun failsIntentionallyToValidateCiGate() {
    org.junit.Assert.assertEquals("expected", "actual")
}
```

Khi chạy, `connectedDebugAndroidTest` phải trả **non-zero** và workflow phải **đỏ**, kèm report. Sau khi xác nhận gate đúng, xóa test giả lỗi. Nếu pipeline vẫn xanh, kiểm `continue-on-error`, `|| true`, số tests thực sự discovered và upload report không thay thế gate.

### 5.3. AndroidJUnit4 và source set

`@RunWith(AndroidJUnit4::class)` gắn một class JUnit4 để chạy instrumentation. `androidTestImplementation` khác `testImplementation`: một thư viện chỉ khai ở `src/test` có thể không sẵn ở test APK. Một suite dùng JUnit5 cần cấu hình bridge/plugin phù hợp; đừng mặc định `AndroidJUnitRunner` hỗ trợ JUnit5 tests nguyên trạng.

### 5.4. Đừng dùng test thiết bị để chứng minh mọi coroutine logic

Với debounce 500ms trong ViewModel, dùng JVM `runTest` + shared TestCoroutineScheduler thường nhanh/deterministic hơn. Dùng instrumented test cho nơi cần Android thật: Room transactions, permissions, Lifecycle, Compose rendering, intents và Worker wiring. Test trùng hết pure logic ở emulator sẽ làm PR chậm và gây flakiness mà ít tăng coverage.

## 6. Chạy AndroidTest thủ công bằng Gradle và ADB

### 6.1. Một trình tự lệnh hợp lệ

Trong thư mục project (Linux/macOS):

```bash
# Kiểm JVM/toolchain và wrapper:
java -version
./gradlew --version

# Cần ít nhất một emulator/device hiện thành trạng thái device:
adb devices -l

# Unit tests nhanh:
./gradlew :app:testDebugUnitTest

# Instrumented tests trên thiết bị đã kết nối:
./gradlew :app:connectedDebugAndroidTest
```

Trên Windows dùng `gradlew.bat` hoặc `.\gradlew.bat` trong PowerShell. Khi có **nhiều thiết bị đang kết nối**, AGP có thể chạy trên nhiều target hoặc chọn theo config; để tái hiện lỗi, dùng đúng serial/thiết bị và log kết quả theo `api/model`. Không ngầm cho rằng CI luôn có đúng một emulator.

### 6.2. Kiểm ADB device trước khi Gradle chạy

```bash
adb devices -l
adb shell getprop ro.build.version.sdk
adb shell getprop sys.boot_completed
adb shell getprop ro.product.model
```

Kết quả mong đợi:
- Serial nằm trong danh sách.
- Trạng thái là `device`, không phải `offline` hay `unauthorized`.
- `sys.boot_completed` là `1` sau khi Android đã boot; việc test có thể còn cần user unlock/launcher/package installer ổn định.
- API ≥ minSdk của app.
- Device model/API được ghi vào test report.

**`adb wait-for-device` chưa đủ** để chứng minh toàn bộ Android framework đã sẵn sàng. Nó đợi ADB transport; system services/package manager có thể vẫn đang khởi tạo.

### 6.3. ADB am instrument cho debug triage

Ví dụ sau khi đã cài app APK và test APK:

```bash
adb shell am instrument -w \
  -e class com.example.notebook.PackageSmokeTest \
  com.example.notebook.test/androidx.test.runner.AndroidJUnitRunner
```

**Chú ý:** `com.example.notebook.test` là **test APK applicationId giả định**, không phải luôn `applicationId + ".test"` nếu project đã override `testApplicationId`. `-e class` có thể chọn class/method cụ thể. Dùng `adb shell pm list instrumentation` để biết tên runner/package thực được cài. Với CI đa OS, `\` nối dòng là shell POSIX; ở PowerShell dùng lệnh một dòng hoặc syntax phù hợp.

### 6.4. Không thay Gradle connectedAndroidTest bằng adb tuỳ tiện

`am instrument` có ích khi debug trực tiếp, nhưng Gradle task chịu trách nhiệm build/install/test variant/reporting. Nếu tự chạy ADB trong pipeline, phải tự đảm bảo app APK, test APK, runner, exit code parsing và artifact extraction; không được coi chỉ vì stdout có chữ `OK` là mọi test bắt buộc đã chạy.

## 7. Một pipeline thành công gồm những bước nào?

```text
Commit / Pull Request
      |
      v
Checkout source + Gradle Wrapper integrity
      |
      v
Setup JDK/Android SDK + dependency caching
      |
      +--> JVM unit tests (fast)
      |
      v
Provision Android emulator/physical device
      |
      v
ADB ready + boot completed + API/ABI check
      |
      v
Build app APK + androidTest APK (Gradle)
      |
      v
Install + AndroidJUnitRunner executes tests
      |
      +--> Compose UI tests
      +--> Room integration tests
      +--> WorkManager test harness
      |
      v
JUnit XML/HTML + failure screenshots/logcat
      |
      v
Quality gate: zero required failures + nonzero tests
      |
      v
Merge / staging / release eligibility
```

**Bốn kết quả phải khác nhau:**
- `PASS`: test suite đã chạy và assert pass.
- `FAIL_TEST`: assertion/test code fail.
- `FAIL_INFRA`: emulator/SDK/ADB/boot/crash instrumentation khiến suite chưa được chạy đáng tin.
- `NOT_RUN`: PR policy bỏ qua job, hoặc hạ tầng chưa có thiết bị, không được báo tương đương PASS.

### 7.1. Không “báo xanh” khi không có tests

Tình huống nguy hiểm:
- Sai `src/androidTest` path hoặc runner khiến Gradle không phát hiện test.
- Test tất cả bị @Ignore/filters loại.
- Workflow gắn `continue-on-error: true` cho run tests.
- Script dùng `./gradlew connectedDebugAndroidTest || true`.
- Script bỏ qua job emulator vì điều kiện `if` không đúng nhưng PR status vẫn xanh.

Pipeline phải đặt **required checks**, kiểm number of executed tests và lưu runner log để phát hiện **no tests**. Kết quả không chạy cần nhãn rõ `NOT_RUN`/`INFRA_ERROR`.

## 8. Phương án A: GitHub Actions khởi động Android Emulator

### 8.1. Điều kiện hạ tầng trước workflow

Để chạy emulator trong Linux CI:
- Runner có **Android SDK** hoặc bước action tự cài platform/emulator/system image;
- JDK tương thích Gradle/AGP của dự án;
- CPU và RAM đủ cho emulator + Gradle daemon;
- phần cứng ảo hóa/KVM được hỗ trợ và quyền truy cập thiết bị `/dev/kvm`;
- mạng cho dependency resolution/SDK downloads, trừ khi dùng mirror/cache nội bộ;
- disk trống cho Gradle caches, system image, AVD data và test output;
- Gradle wrapper/third-party actions từ nguồn đã được tổ chức cho phép.

**Không giả mọi GitHub-hosted runner đều hỗ trợ cùng kiểu ảo hóa.** Các runner/plan/hypervisor khác nhau có thể có hoặc không có KVM; trên môi trường không có KVM, chọn runner hỗ trợ nested virtualization, self-hosted Linux hoặc device farm. Không mở rộng quyền `/dev/kvm` tùy tiện trên máy sản xuất chia sẻ.

### 8.2. Workflow mẫu có emulator (GitHub Actions)

Ví dụ nội dung dự kiến cho `.github/workflows/android-instrumented.yml` của **một dự án Android được quyền chỉnh sửa**. Bài học chỉ trình bày đoạn YAML, **không** tự ghi file workflow vào workspace:

```yaml
name: Android instrumented tests

on:
  pull_request:
  push:
    branches: [main]

permissions:
  contents: read

concurrency:
  group: android-instrumented
  cancel-in-progress: false

jobs:
  instrumented:
    name: Android API 35 emulator
    runs-on: ubuntu-latest
    timeout-minutes: 50

    steps:
      - name: Checkout
        uses: actions/checkout@v6

      - name: Set up JDK
        uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: "17"

      - name: Set up Gradle and cache
        uses: gradle/actions/setup-gradle@v5

      - name: Enable KVM on a supported Linux runner
        run: |
          echo 'KERNEL=="kvm", GROUP="kvm", MODE="0666", OPTIONS+="static_node=kvm"' \
            | sudo tee /etc/udev/rules.d/99-kvm4all.rules
          sudo udevadm control --reload-rules
          sudo udevadm trigger --name-match=kvm
          test -e /dev/kvm

      - name: Unit tests
        run: ./gradlew :app:testDebugUnitTest --stacktrace

      - name: Emulator and instrumented tests
        uses: reactivecircus/android-emulator-runner@v2
        with:
          api-level: 35
          target: google_apis
          arch: x86_64
          profile: pixel_6
          disable-animations: true
          script: |
            adb devices -l
            adb shell getprop ro.build.version.sdk
            adb shell getprop sys.boot_completed
            ./gradlew :app:connectedDebugAndroidTest --stacktrace

      - name: Publish AndroidTest results
        if: always()
        uses: actions/upload-artifact@v4
        with:
          name: android-instrumented-results
          if-no-files-found: warn
          retention-days: 7
          path: |
            app/build/reports/androidTests/connected/**
            app/build/outputs/androidTest-results/connected/**
```

**Cách dùng đúng:** Đây là một workflow **tham khảo**, không phải thứ đã chạy trong repo. Xác minh runner image, AGP/JDK compatibility, version của các GitHub actions tại thời điểm áp dụng, tên module/variant, system-image API và model profile có sẵn. Trong môi trường production, **pin actions theo commit SHA được phê duyệt** thay vì chỉ dùng tag major để giảm rủi ro supply chain; cú pháp `@v6`, `@v5`, `@v2` ở đây nhằm dễ đọc. Khi targetSdk/AGP thay đổi, phải rà soát lại API/JDK và action inputs.

### 8.3. Giải thích từng bước

1. **Checkout:** đưa đúng source revision của PR/main vào workspace build.
2. **JDK:** chọn JDK mà Gradle/AGP thực tế yêu cầu; `17` trong ví dụ phù hợp nhiều AGP 8.x, **không** là bảo đảm cho mọi AGP mới.
3. **Gradle setup:** cache dependencies và Gradle environment, tránh build lại mọi lần; **không cache user database/token test**.
4. **KVM:** chỉ bật trên Linux runner có capability; `test -e /dev/kvm` fail sớm nếu không hỗ trợ.
5. **Unit tests:** phát hiện pure Kotlin logic fail nhanh.
6. **Emulator runner:** cài SDK image nếu cần, tạo AVD, boot/wait, chạy script khi thiết bị sẵn.
7. **Connected task:** build/install app + test APK và chạy `AndroidJUnitRunner`.
8. **Upload artifacts:** `if: always()` cho phép giữ báo cáo dù test fail; **không che exit code** của task trước.

### 8.4. Vì sao job cần timeout?

Nếu emulator treo boot, ADB không phản hồi hoặc test deadlock, job có thể giữ runner lâu, tốn tiền và làm PR queue chậm. Đặt timeout ở job; khi có job phức tạp, đặt thêm timeout cho bước emulator/Gradle và harness tests theo policy. Không đặt timeout quá ngắn khiến CI fail do tải SDK lần đầu; tìm baseline thực tế trước khi chốt.

### 8.5. Lưu ý về concurrency group

Mẫu dùng một `concurrency.group` cố định và `cancel-in-progress: false` để diễn đạt serialization đơn giản; **đây không phải tối ưu cho repo nhiều PR**. Nếu nhiều PR phải chạy song song, dùng group theo workflow/ref theo cú pháp expressions của GitHub Actions và điều chỉnh quota. Không đồng thời ghi lên cùng self-hosted AVD userdata/USB device. Với self-hosted shared device, serialize bằng lock/runner scheduling phù hợp thay vì dựa hoàn toàn vào tên group.

### 8.6. Khi emulator boot không xong

Kiểm tra theo thứ tự:
- `/dev/kvm` có tồn tại/có quyền không? Runner có hỗ trợ nested virtualization?
- SDK system image `API 35 google_apis x86_64` có tải được không?
- Còn disk/RAM không?
- ADB server có xung đột port/serial không?
- `sys.boot_completed` đã là `1` chưa?
- Màn hình unlock/system services đã sẵn chưa?
- Lỗi xảy ra trước test APK install hay trong test runner?

**Phân loại `INFRA_FAIL` nếu thiết bị không boot**, không gọi đó là regression của Room/Compose. Tùy trường hợp có thể retry emulator provisioning, nhưng **không** dùng retry để che assertion fail ổn định.

### 8.7. Đường dẫn artifacts của Gradle

Thường gặp:
```text
app/build/reports/androidTests/connected/
app/build/outputs/androidTest-results/connected/
app/build/reports/tests/testDebugUnitTest/
app/build/test-results/testDebugUnitTest/
```

AGP version và managed/connected mode có thể thay tên thư mục hoặc định dạng. Sau khi áp dụng workflow thật, **kiểm output paths thực** và mở artifacts để xác nhận có JUnit XML/HTML. `if-no-files-found: warn` trong ví dụ hữu ích khi lần đầu khảo sát path; **quality gate production** nên có bước xác minh không rỗng report/test count, không để “0 test, không có reports” thành PASS.

## 9. Phương án B: Gradle build-managed virtual devices

### 9.1. Khi nào nên chọn?

Khi đội phát triển muốn **cùng định nghĩa thiết bị trong Gradle** cho local và CI, AGP quản lý download/provision emulator, AVD và reports thông qua task. Tránh duy trì lệnh `emulator -avd` thủ công trong mọi pipeline.

Android Developers gọi đây là **build-managed devices** (tên cũ: Gradle Managed Devices). Với `localDevices`, cấu hình thường hỗ trợ system images API **27+** theo hướng dẫn của Android; nếu project phải kiểm API 23–26, dùng connected devices/device farm hoặc lựa chọn thích hợp khác. Không giả mọi profile hay emulator image tương thích mọi API.

### 9.2. Kotlin DSL cho local managed device

```kotlin
// app/build.gradle.kts — fragment
android {
    testOptions {
        managedDevices {
            localDevices {
                create("pixel2api35") {
                    device = "Pixel 2"
                    apiLevel = 35
                    systemImageSource = "aosp"
                }
            }
        }
    }
}
```

**Chú thích:** Đoạn trên giả định module dùng AGP phiên bản có DSL `managedDevices.localDevices`; profile `Pixel 2` cần có trong emulator definitions của SDK. Không đặt hai khối `android { ... }` chồng nhau nếu project đang có khối cấu hình riêng; tích hợp vào khối đó.

### 9.3. Lệnh chạy

```bash
# Linux/macOS. Task name do device 'pixel2api35' tạo.
./gradlew :app:pixel2api35DebugAndroidTest

# Nếu chỉ muốn thấy task nào đã được AGP tạo:
./gradlew :app:tasks --all
```

Ở Windows dùng `.\gradlew.bat :app:pixel2api35DebugAndroidTest`. Nếu có product flavor `demo`, task name có thể gồm `DemoDebug`; kiểm task list.

### 9.4. CI không hỗ trợ GPU hardware rendering

Theo hướng dẫn Android, ở server không có hardware rendering hỗ trợ, build-managed device có thể cần option:

```bash
./gradlew :app:pixel2api35DebugAndroidTest \
  -Pandroid.testoptions.manageddevices.emulator.gpu=swiftshader_indirect
```

Đây là cú pháp POSIX multiline. PowerShell cần quote property flag khi có vấn đề parsing. **GPU emulation và VM acceleration là hai vấn đề khác nhau**: `swiftshader_indirect` xử lý graphics backend, không tự bổ sung KVM khi host thiếu virtualization.

### 9.5. Nhóm thiết bị để test nhiều API/form factors

```kotlin
android {
    testOptions {
        managedDevices {
            localDevices {
                create("phoneApi30") {
                    device = "Pixel 2"
                    apiLevel = 30
                    systemImageSource = "aosp"
                }
                create("phoneApi35") {
                    device = "Pixel 2"
                    apiLevel = 35
                    systemImageSource = "aosp"
                }
            }
            groups {
                create("phoneMatrix") {
                    targetDevices.add(
                        devices["phoneApi30"]
                    )
                    targetDevices.add(
                        devices["phoneApi35"]
                    )
                }
            }
        }
    }
}
```

Task nhóm dạng `phoneMatrixGroupDebugAndroidTest` (tên phụ thuộc AGP/variant). **Đừng tăng matrix quá nhanh**: hai AVD chạy song song có thể cần nhiều GB RAM và CPU; trên runner nhỏ, parallelism quá cao gây timeout/infra fail.

### 9.6. Sharding cho build-managed devices

Trong `gradle.properties` của **project thực** có thể cấu hình:

```properties
android.experimental.androidTest.numManagedDeviceShards=2
```

Android docs mô tả mỗi managed device profile có thể được tạo thêm các shards song song. Với 2 device profiles × 2 shards = **4 AVD instances**. Không biến “sharding = giảm thời gian 2 lần” thành giả định: boot, install và contention có overhead, phân phối tests không đều và memory có thể thành nút thắt.

**Thận trọng** khi viết bài test có state chung: nếu tests dùng server fake shared account `A`/cùng database remote, shards có thể gây va chạm. Mỗi shard phải được cấp fixture/test session/namespace riêng.

### 9.7. ATD (Automated Test Devices)

Android docs có hỗ trợ một số images `aosp-atd`/`google-atd` tối ưu CPU/RAM khi chạy instrumented tests. Chúng có thể loại bỏ thành phần không phục vụ test, tắt rendering và chạy nhanh hơn, nhưng **screenshot/UI tests phụ thuộc hardware rendering** không phải luôn phù hợp. Khả năng image/API cụ thể thay đổi; kiểm catalog SDK/AGP hiện tại, không cho rằng ATD trên mọi API.

### 9.8. So hai cách không bị lẫn

| Yếu tố | GitHub emulator-runner + connected task | Gradle managed device |
| --- | --- | --- |
| AVD config nằm ở | Workflow action inputs | `build.gradle.kts` |
| Task chạy | `connectedDebugAndroidTest` | `pixel2api35DebugAndroidTest` |
| Đợi boot | Action/script | AGP managed device infrastructure |
| Local và CI cùng cấu hình | Phải đồng bộ thủ công | Cấu hình declarative trong repo |
| CI GPU flag | Emulator action options | AGP managed device property |
| Nhóm/shards | CI matrix/action strategy | Managed device groups + shards |
| Báo cáo | Connected AndroidTest reports | Managed AndroidTest reports |
| Yêu cầu runner | SDK/virtualization | SDK/virtualization tương tự |

**Không cần bật cả hai ngay**. Chọn một cách làm con đường chính cho PR, cách còn lại nếu thực sự cần cross-check hoặc migration.

## 10. Phương án C: thiết bị Android thật gắn runner

### 10.1. Vì sao cần máy thật?

Dùng khi suite cần:
- BLE/NFC/peripheral thực hoặc USB accessory;
- camera/codec/sensor/biometric OEM behavior;
- hiệu năng khởi chạy/jank/flash I/O của thiết bị thấp cấp;
- App Links/permissions/notification quirks trên hãng cụ thể;
- verify release candidate trên nhiều model.

### 10.2. Quy trình chuẩn trên self-hosted runner

```text
CI job nhận exclusive device lease
   |
   v
USB/ADB serial đã được allowlist
   |
   v
Kiểm tra device authorized + battery/temperature
   |
   v
Reset test profile/data bằng chính sách an toàn
   |
   v
Cài debug app APK + test APK
   |
   v
Chạy instrumented suite
   |
   v
Thu JUnit XML + log/screenshot sanitized
   |
   v
Xóa test app/test data được phép
   |
   v
Release device lease
```

**Không chạy `adb shell pm clear` hay `adb uninstall` trên thiết bị người dùng cá nhân nếu chưa được cho phép.** Device farm nội bộ nên dùng thiết bị chuyên dụng và app/test package có dữ liệu giả, không cài app production của một người dùng thật.

### 10.3. ADB serial và nhiều devices

Khi nhiều device kết nối:
```bash
adb devices -l
adb -s DEVICE_SERIAL shell getprop ro.build.version.sdk
```

`DEVICE_SERIAL` là placeholder. Với Gradle connected test execution, việc chọn device mục tiêu cần thiết lập runner/device provider tương ứng; đừng cho rằng việc set `ADB_SERIAL` tự động áp vào mọi plugin. Nếu không chắc, để một device được expose tới một job hoặc dùng provider/selector được AGP hỗ trợ.

### 10.4. Quyền và giới hạn hệ thống

- ADB USB authorizations phải thuộc runner/device test chuyên dụng.
- Không mở ADB qua TCP/IP public không có auth.
- Tránh workflow trên PR từ fork chạy lệnh chưa tin cậy trên self-hosted runner có production credentials.
- Tách network sandbox của device test và secrets nếu có.
- Dùng device lock/exclusive allocation để tránh hai jobs cài/uninstall lẫn nhau.
- Nhận diện test đòi permission prompt: một prompt trên device A nhưng không trên B có thể gây flakiness.

## 11. Phương án D: Firebase Test Lab

### 11.1. Khi nào nên dùng?

Khi muốn chạy Android instrumentation trên thiết bị/cloud mà không tự bảo trì emulator/hardware. Firebase Test Lab hỗ trợ **instrumentation tests** và loại kiểm tra khác như Robo; bài này tập trung loại **instrumentation**, cần app APK và test APK được build tương thích.

### 11.2. Các bước có kiểm soát

1. Tạo hoặc dùng cloud project **có quyền** và cấu hình billing/quota của tổ chức.
2. Cấu hình service account/workload identity federation cho CI; tránh commit JSON private key.
3. Build `:app:assembleDebug` và `:app:assembleDebugAndroidTest`.
4. Liệt kê device models/versions được Test Lab hỗ trợ thời điểm chạy.
5. Chọn device model/OS/locale/orientation theo ma trận.
6. Upload app APK + test APK, chạy instrumentation suite.
7. Đọc exit code, test matrix results, logs/screenshots và artifacts.
8. Fail quality gate nếu test fail/infra fail, hoặc đánh `NOT_RUN` nếu policy chỉ chạy trên nightly.
9. Quản quota, thời gian và chi phí cloud theo tổ chức.

### 11.3. Lệnh gcloud minh họa

```bash
# Chỉ trên môi trường đã xác thực và có PROJECT_ID hợp lệ:
gcloud config set project PROJECT_ID

# Xem device/OS hiện có; không hardcode model lỗi thời:
gcloud firebase test android models list
gcloud firebase test android versions list

# Lệnh dưới đây là template, thay paths và device IDs:
gcloud firebase test android run \
  --type instrumentation \
  --app app/build/outputs/apk/debug/app-debug.apk \
  --test app/build/outputs/apk/androidTest/debug/app-debug-androidTest.apk \
  --device model=TEST_MODEL_ID,version=TEST_OS_VERSION,locale=en,orientation=portrait
```

`TEST_MODEL_ID` và `TEST_OS_VERSION` là **placeholders phải chọn từ catalog**; lệnh chưa chạy nguyên trạng nếu chưa thay. Dùng `--device` thay vì các flags legacy lựa chọn thiết bị riêng lẻ. Đường dẫn APK phải xác minh theo variants/flavors/AGP của dự án.

### 11.4. Firebase Test Lab exit codes có ý nghĩa

Tài liệu Test Lab phân biệt:
- `0`: test executions pass.
- `10`: có test case không pass.
- `15`: Test Lab không xác định được kết quả vì lỗi không mong đợi.
- `18`: cấu hình device/test dimension không hỗ trợ.
- `20`: test infrastructure error.
- Các mã khác có thể do CLI/general failure, cancel hoặc lỗi flags.

Không biến **infra error** thành “test pass” vì app không bị phát hiện bug. Cũng không đếm `--num-flaky-test-attempts` là bằng chứng code đã ổn nếu lần đầu fail; báo cả original failure rate và policy retry.

### 11.5. Bảo mật dữ liệu khi upload APK/test artifacts

Test Lab là external service: trước khi upload cần bảo đảm APK/test APK không nhúng production token, note nội bộ hoặc private endpoints ngoài policy. Dùng fake account, dữ liệu synthetic, project test và network rules. Artifact screenshots/logcat có thể chứa nội dung UI; giới hạn quyền truy cập và retention theo quy định tổ chức.

## 12. Chuẩn bị AVD và ADB readiness đúng cách

### 12.1. Ba trạng thái dễ bị nhầm

| Trạng thái | Tín hiệu | Có đủ để chạy UI test chưa? |
| --- | --- | --- |
| Emulator process started | Process emulator còn sống | Chưa |
| ADB attached | `adb devices` hiển thị `device` | Chưa chắc |
| Android framework boot finished | `sys.boot_completed=1`, package manager hoạt động | Gần đủ; còn unlock/setup/animations/permission |

Một script khởi emulator thủ công phải đợi đủ readiness và có timeout. Trong workflow dùng `android-emulator-runner`, action đã có boot/wait logic; **không tạo script chờ vô hạn song song không cần thiết**.

### 12.2. Kiểm tra boot trong shell cho manual emulator

```bash
adb wait-for-device
adb shell getprop sys.boot_completed
adb shell pm list packages | head -n 5
```

Đây là **lệnh quan sát**, chưa phải polling có timeout. Nếu `getprop` trả rỗng/0, chưa ready; dùng action có readiness mechanism hoặc loop với deadline hợp lý. Không chạy `connectedAndroidTest` khi `adb devices` báo `offline`.

### 12.3. Tắt animations khi cần UI test xác định

Một số Espresso/Compose UI tests ổn định hơn khi Window/Transition/Animator duration scale về 0 trên **test device**. `android.testOptions.animationsDisabled = true` và emulator action `disable-animations: true` giúp làm điều đó theo hỗ trợ của tool.

**Không áp cài đặt này vào thiết bị production cá nhân**. Nếu test chính là animation timing/reduced motion, cần bật/điều khiển animation theo test contract thay vì tắt hết.

### 12.4. Thiết bị có thể bị nhiễm state từ lần chạy trước

Hậu quả:
- App đã đăng nhập test account A nên Login case skip.
- Room DB còn N01/N02 từ run trước, assertion count sai.
- WorkManager pending jobs chạy muộn vào run kế tiếp.
- Permission đã granted/denied, dialog không hiện.
- Onboarding flags/user preferences tồn tại.
- Emulator snapshot chứa clipboard/timezone/network khác test định nghĩa.

Cần chính sách isolation ở **test fixture + app package data + WorkManager/Room cleanup**; không dựa duy nhất vào “CI runner là máy mới” nếu bạn cache AVD snapshot.

## 13. Android Test Orchestrator và tính độc lập giữa tests

### 13.1. Test Orchestrator giải quyết vấn đề gì?

Android Test Orchestrator chạy từng instrumented test trong **Instrumentation invocation riêng**, giảm việc test A rò state process/lifecycle sang test B. Khi cấu hình `clearPackageData=true`, runner có thể gọi `pm clear` cho target package giữa test methods, giảm state leak persistent. Nó có **chi phí thời gian** do process setup/teardown nhiều lần.

**Quan trọng:** Orchestrator không tự tạo fake auth/Room fixture lại nếu test viết sai setup. Nếu test B phụ thuộc database được test A seed, B sẽ fail — đây là dependency sai cần sửa, không phải lỗi của Orchestrator.

### 13.2. Ví dụ cấu hình Gradle Kotlin DSL

```kotlin
android {
    defaultConfig {
        testInstrumentationRunner =
            "androidx.test.runner.AndroidJUnitRunner"

        testInstrumentationRunnerArguments[
            "clearPackageData"
        ] = "true"
    }

    testOptions {
        execution = "ANDROIDX_TEST_ORCHESTRATOR"
    }
}

dependencies {
    androidTestUtil(
        "androidx.test:orchestrator:<orchestrator-version>"
    )
}
```

Version placeholders phải thay bằng versions tương thích. `androidTestUtil` cần cấu hình đúng plugin; Android Test Orchestrator chạy khi Gradle/test environment hỗ trợ. Với Firebase Test Lab, dùng `--use-orchestrator` theo tài liệu Test Lab và kiểm compatibility; không giả local Gradle flag tự động được cloud service áp dụng giống hệt.

### 13.3. Test setup phải độc lập

Mỗi test nên tự:
- Tạo Room in-memory DB hoặc reset test DB.
- Seed synthetic notes A/N01/N02/N03 và B/N01.
- Đăng ký fake session/DI modules cho test đó.
- Cấu hình WorkerFactory/test scheduler nếu dùng WorkManager.
- Mở Activity với intent/route cụ thể.
- Đóng database, cancel coroutines và restore permission/config trong `@After`/finally.

### 13.4. Không coi clearPackageData là tất cả

Nó không nhất thiết xóa state trên test backend, cloud emulator user settings, Android system permissions của app khác hoặc tệp ngoài target package. Với test multi-app flows (browser/App Links), cần test thiết bị cụ thể. Nếu bạn dùng Test Lab shard, mỗi device/shard nên có namespace backend khác để không va chạm.

## 14. Một fixture cố định cho các test trên thiết bị

### 14.1. Dữ liệu của ứng dụng Sổ tay học Android

Các ca sau dùng **dữ liệu giả định và độc lập**, không phải thông tin từ backend/thiết bị thật:

| Tài khoản | Ghi chú | Tiêu đề | Đã đọc? | Kỳ vọng trong `A/unread` |
| --- | --- | --- | --- | --- |
| A | N01 | Kotlin căn bản | Không | Có |
| A | N02 | Room DAO | Có | Không |
| A | N03 | Jetpack Compose | Không | Có |
| B | N01 | Ghi chú riêng của B | Không | Không |

Mục đích của `B/N01` là phát hiện lỗi ứng dụng chỉ lọc `noteId` mà quên `accountId`. Bốn rows này được **seed lại riêng cho từng test**, không giả test sau sẽ dùng dữ liệu còn lại của test trước. Với tài khoản A, `unread` phải trả **N01 rồi N03**, không có N02 và không lấy nội dung từ B/N01.

### 14.2. Mỗi test phải sở hữu tài nguyên của nó

- Room database in-memory hoặc DB test riêng, đóng trong `finally`.
- Fake session scope gắn account cụ thể.
- Fake network responses (không dùng token/hệ thống production).
- WorkManager test instance/WorkerFactory có lifecycle và cleanup.
- Coroutine scope/Flow collectors bị cancel khi test kết thúc.
- Không dùng mutable singleton global giữa test methods/shards.
- Nếu test cần nhiều process/Activity, mô tả explicit trạng thái ban đầu trước khi assert.

**Không dùng `pm clear` như cách duy nhất để bảo đảm isolation**, vì backend fake/state ngoài package, system permission, browser và emulator snapshot có thể tồn tại.

## 15. Instrumented Room test: SQLite và DAO thực

### 15.1. Entity và DAO dành riêng cho fixture

```kotlin
package com.example.notebook.testing

import androidx.room.Dao
import androidx.room.Database
import androidx.room.Entity
import androidx.room.Insert
import androidx.room.OnConflictStrategy
import androidx.room.Query
import androidx.room.RoomDatabase
import kotlinx.coroutines.flow.Flow

@Entity(
    tableName = "test_notes",
    primaryKeys = ["accountId", "noteId"]
)
data class TestNote(
    val accountId: String,
    val noteId: String,
    val title: String,
    val isRead: Boolean
)

@Dao
interface TestNotesDao {
    @Insert(onConflict = OnConflictStrategy.REPLACE)
    suspend fun upsert(note: TestNote)

    @Query(
        """
        SELECT * FROM test_notes
        WHERE accountId = :accountId
          AND isRead = 0
        ORDER BY noteId ASC
        """
    )
    fun observeUnread(
        accountId: String
    ): Flow<List<TestNote>>
}

@Database(
    entities = [TestNote::class],
    version = 1,
    exportSchema = false
)
abstract class TestNotesDatabase : RoomDatabase() {
    abstract fun notes(): TestNotesDao
}
```

**Lưu ý:** Đây là DAO **minh họa**. Nếu mục tiêu thật là kiểm SQL production, instrumentation test phải dùng production DAO/Entity/schema; test DAO mới trong `androidTest` không tự chứng minh query của app đã đúng.

Vì `TestNotesDatabase` được khai báo trong source set `androidTest`, nếu project dùng KSP để sinh Room implementation thì test variant cũng phải có annotation processor tương ứng, ví dụ `kspAndroidTest("androidx.room:room-compiler:<room-version>")` trong Gradle (hoặc `kaptAndroidTest` khi project dùng KAPT). Nếu không, có thể gặp lỗi Room không tìm được implementation dù `main` compile thành công. Dùng cùng Room version và đúng KSP/AGP plugin của project; placeholder version cần thay trước khi build.

### 15.2. Test bằng AndroidJUnit4

```kotlin
package com.example.notebook.testing

import android.content.Context
import androidx.room.Room
import androidx.test.core.app.ApplicationProvider
import androidx.test.ext.junit.runners.AndroidJUnit4
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertEquals
import org.junit.Test
import org.junit.runner.RunWith

@RunWith(AndroidJUnit4::class)
class RoomNotesDaoTest {

    @Test
    fun unreadQueryDoesNotMixAccounts() = runTest {
        val context =
            ApplicationProvider.getApplicationContext<Context>()

        val db = Room.inMemoryDatabaseBuilder(
            context,
            TestNotesDatabase::class.java
        ).build()

        try {
            val dao = db.notes()
            dao.upsert(TestNote("A", "N01", "Kotlin căn bản", false))
            dao.upsert(TestNote("A", "N02", "Room DAO", true))
            dao.upsert(TestNote("A", "N03", "Jetpack Compose", false))
            dao.upsert(TestNote("B", "N01", "Ghi chú riêng của B", false))

            val result = dao.observeUnread("A").first()

            assertEquals(
                listOf("N01", "N03"),
                result.map { it.noteId }
            )
            assertEquals(
                listOf("Kotlin căn bản", "Jetpack Compose"),
                result.map { it.title }
            )
            assertEquals(
                listOf("A"),
                result.map { it.accountId }.distinct()
            )
        } finally {
            db.close()
        }
    }
}
```

### 15.3. Test này chứng minh điều gì?

- Room compiler tạo SQL, mapping và Flow theo schema fixture.
- SQLite thật trên Android trả đúng `WHERE accountId=:accountId AND isRead=0`.
- Dữ liệu B/N01 không lọt vào A.
- Test chạy được trong runtime Android trên máy ảo/thiết bị.

**Không chứng minh:** File DB sống qua process death, migration dữ liệu thật đúng, UI Compose hiển thị chính xác, backend authorization, Worker đồng bộ thành công.

`runTest` cho phép gọi suspend DAO, nhưng **không** biến mọi SQLite executor/I/O thành virtual time. Không dùng `testScheduler.advanceUntilIdle` để giả khẳng định DB transaction đã commit; dùng suspend API/Flow emissions của Room thực.

### 15.4. Khi muốn test migration thật

Dùng Room `MigrationTestHelper` với exported schemas và fixture version cũ. Kiểm note/account/outbox/tombstone integrity sau migrate. Không dùng `fallbackToDestructiveMigration` để “sửa” CI fail bằng cách xóa note của người dùng. Suite migration có thể được chạy nightly nếu tốn nhiều thời gian nhưng phải là required check trước release.

## 16. Instrumented Compose UI test: kiểm qua semantics

### 16.1. Composable đơn giản có tag ổn định

```kotlin
package com.example.notebook.testing

import androidx.compose.foundation.layout.Column
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.testTag

@Composable
fun UnreadNotePreview(notes: List<TestNote>) {
    val visible = notes
        .filter { it.accountId == "A" && !it.isRead }
        .sortedBy { it.noteId }

    Column(Modifier.testTag("unread_notes_screen")) {
        Text(
            "Bộ lọc: Chưa đọc",
            modifier = Modifier.testTag("filter_label")
        )

        visible.forEach { note ->
            Text(
                note.title,
                modifier = Modifier.testTag(
                    "note_" + note.noteId
                )
            )
        }
    }
}
```

Trong app production, lọc theo account nên ở Repository/Room thay vì tải note B vào UI rồi filter trong Composable. Đây là screen fixture nhỏ để kiểm **Compose semantics**, không phải mẫu kiến trúc data layer production.

### 16.2. ComposeTestRule chạy trên emulator

```kotlin
package com.example.notebook.testing

import androidx.compose.ui.test.assertDoesNotExist
import androidx.compose.ui.test.assertIsDisplayed
import androidx.compose.ui.test.assertTextEquals
import androidx.compose.ui.test.junit4.createComposeRule
import androidx.compose.ui.test.onNodeWithTag
import org.junit.Rule
import org.junit.Test

class NotebookComposeTest {

    @get:Rule
    val rule = createComposeRule()

    @Test
    fun unreadPreviewHasCorrectItems() {
        val fixture = listOf(
            TestNote("A", "N01", "Kotlin căn bản", false),
            TestNote("A", "N02", "Room DAO", true),
            TestNote("A", "N03", "Jetpack Compose", false),
            TestNote("B", "N01", "Ghi chú riêng của B", false)
        )

        rule.setContent {
            UnreadNotePreview(fixture)
        }

        rule.onNodeWithTag("unread_notes_screen")
            .assertIsDisplayed()
        rule.onNodeWithTag("filter_label")
            .assertTextEquals("Bộ lọc: Chưa đọc")
        rule.onNodeWithTag("note_N01").assertIsDisplayed()
        rule.onNodeWithTag("note_N03").assertIsDisplayed()
        rule.onNodeWithTag("note_N02").assertDoesNotExist()
    }
}
```

**Giới hạn rõ:** Bài test chỉ kiểm Composable với input giả, **không** tự xác minh Room production, auth, App Link hay Back trong Navigation. Để test Back từ Detail rồi vẫn giữ `filter=unread`, thêm một test Navigation Compose khác bằng `TestNavHostController` hoặc thiết bị + Back thật theo contract.

### 16.3. Compose mainClock không thay test coroutine clock

- `ComposeTestRule.mainClock` điều khiển frame/recomposition/animation.
- `TestCoroutineScheduler` điều khiển coroutine chạy trên `TestDispatcher`.
- Room SQLite I/O và WorkManager scheduling có cơ chế riêng.

Không mặc định `mainClock.advanceTimeBy(500)` chạy `delay(500)` của Repository trên `Dispatchers.IO` thật. Sử dụng `waitForIdle`, `waitUntil` với điều kiện hoặc inject fake sources/idling resources phù hợp. **Tránh `Thread.sleep` để che thiếu synchronization**.

### 16.4. LazyColumn cần cách assert khác Column

Ví dụ dùng `Column` vì chỉ có 4 rows. Trong `LazyColumn`, những item ngoài viewport có thể chưa được compose; `assertDoesNotExist("note_N100")` không đủ chứng minh N100 bị filter. Cần test DAO result, scroll semantics hoặc Paging test riêng. Với UI Automator `By.res`, testTag Compose không tự thành resource ID nếu chưa bật `testTagsAsResourceId` ở đúng subtree.

## 17. WorkManager: kiểm scheduling khác kiểm logic Worker

### 17.1. Đúng cấp test cho WorkManager

| Cấp độ | Công cụ | Cần assert |
| --- | --- | --- |
| Retry/Repository logic | `runTest` + fake API | 503→retry→ACK đúng operation |
| Worker `doWork` | `work-testing`/test worker builder | Worker result + Room outbox |
| WorkRequest/constraints | `WorkManagerTestInitHelper`/`TestDriver` | Job đủ điều kiện và state đạt expected |
| OS scheduling thật | Device integration | JobScheduler/Doze/reboot/constraints theo OS |

Không coi `TestDriver.setAllConstraintsMet` là bằng chứng hệ thống đã gửi HTTP và server ACK. Đó chỉ là thao tác mô phỏng constraints để WorkManager test harness cho phép job chạy.

### 17.2. Worker học tập

```kotlin
package com.example.notebook.testing

import android.content.Context
import androidx.work.CoroutineWorker
import androidx.work.WorkerParameters

class NoOpSyncWorker(
    appContext: Context,
    params: WorkerParameters
) : CoroutineWorker(appContext, params) {

    override suspend fun doWork(): Result {
        // Worker giả không gửi HTTP, không ghi Room.
        // Test thật phải inject repository phù hợp.
        return Result.success()
    }
}
```

### 17.3. Khung WorkManager instrumentation test

```kotlin
package com.example.notebook.testing

import android.content.Context
import androidx.test.core.app.ApplicationProvider
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.work.Configuration
import androidx.work.Constraints
import androidx.work.NetworkType
import androidx.work.OneTimeWorkRequestBuilder
import androidx.work.WorkManager
import androidx.work.testing.WorkManagerTestInitHelper
import org.junit.Assert.assertNotNull
import org.junit.Test
import org.junit.runner.RunWith

@RunWith(AndroidJUnit4::class)
class WorkManagerSchedulingTest {

    @Test
    fun canMarkNetworkConstraintAsSatisfied() {
        val context =
            ApplicationProvider.getApplicationContext<Context>()

        // Điều kiện: WorkManager chưa tự khởi tạo trước
        // bởi AndroidX Startup/Hilt Test Application.
        WorkManagerTestInitHelper.initializeTestWorkManager(
            context,
            Configuration.Builder().build()
        )

        val request =
            OneTimeWorkRequestBuilder<NoOpSyncWorker>()
                .setConstraints(
                    Constraints.Builder()
                        .setRequiredNetworkType(
                            NetworkType.CONNECTED
                        )
                        .build()
                )
                .build()

        val manager = WorkManager.getInstance(context)
        manager.enqueue(request).result.get()

        val driver =
            WorkManagerTestInitHelper.getTestDriver(context)
        assertNotNull(driver)
        checkNotNull(driver).setAllConstraintsMet(request.id)

        // Còn phải đợi WorkInfo state=SUCCEEDED
        // (bằng Flow/future với timeout phù hợp)
        // nếu test contract yêu cầu worker đã chạy.
    }
}
```

**Đây là skeleton test** chưa assert completion: trong project thực cần chờ `WorkInfo` đạt trạng thái expected, thiết lập WorkerFactory khi dùng DI/Hilt, xử lý startup initializer không init hai lần và reset test state. Không lấy `enqueue().result.get()` làm bằng chứng Worker đã thực thi; nó chỉ xác nhận enqueue operation hoàn tất.

### 17.4. Test outbox offline-first đúng trọng tâm

Luồng thử nghiệm riêng:
1. Room transaction commit ghi chú A/N01 và `R1=PENDING`.
2. WorkRequest cần network.
3. Fake HTTP trả `503` → WorkManager retry, R1 **vẫn pending**.
4. Fake HTTP trả ACK của **cùng R1** → Room mark `ACKED`.
5. User chuyển A→B: Worker không được gửi R1 bằng token B.
6. Hủy Worker/process không được làm mất R1 trong Room.

Test ở tầng WorkManager/Room thật trên device, tránh gọi external production server. Nếu cần khẳng định behavior dưới Doze/battery restrictions, chạy suite OS riêng vì TestDriver không tái hiện tất cả.

## 18. App Links, quyền thiết bị và phụ thuộc môi trường

### 18.1. Link handler so với verified App Link

Gửi `ACTION_VIEW` bằng ADB với `-p com.example.notebook` chỉ kiểm router/Activity handler; nó **không** chứng minh domain được verified theo `assetlinks.json`. Muốn kiểm verified:
- dùng domain HTTPS thật đội dự án sở hữu;
- package/fingerprint đúng debug/test build;
- kiểm `adb shell pm get-app-links PACKAGE` trên Android phù hợp;
- click từ browser/app ngoài mà không ép package;
- ghi Android API/version, resolver settings, targetSdk.

Một pipeline emulator smoke có thể dùng package-targeted link để test auth/back/filter; domain-verification E2E nên tách thành job được kiểm soát.

### 18.2. Permissions và phần cứng

Các phiên bản Android khác nhau có quyền notification, media, BLE Nearby Devices, location/camera và notification dialogs khác nhau. Test cần mô tả OS/API, runtime permission state, app targetSdk. Emulator thiếu peripheral thật không thể xác minh NFC/BLE sensor hardware. Với fake capabilities, chỉ ghi **PASS graceful fallback**, không báo đã tích hợp thành công phần cứng.

### 18.3. Offline/fake service không đồng nghĩa Internet thật

Nếu cần kiểm note vẫn hiện khi mất mạng, có thể inject fake connectivity/HTTP 503 và assert Room là nguồn dữ liệu. Thử nghiệm connectivity handoff/Doze/Google Play services cần device/test environment riêng. Đừng ping server công cộng trong mọi PR vì DNS/rate limit/outage bên ngoài gây flaky; không đưa production credentials vào workflow chỉ để test Login.

## 19. Kết quả, artifacts và quality gate

### 19.1. Ghi kết quả khác nhau thay vì một chữ “Fail”

| Trạng thái | Ý nghĩa | Hành động |
| --- | --- | --- |
| `PASS` | Tests được phát hiện, chạy và pass | Giữ report; đủ điều kiện qua gate |
| `FAIL_TEST` | Assertion/test method fail | Sửa code/fixture/test tùy nguyên nhân |
| `FAIL_INFRA` | Emulator boot/ADB/SDK/provider lỗi | Sửa runner/AVD/network trước |
| `NOT_RUN` | Job/test bị skip hoặc chưa chạy | Không coi là coverage đã có |
| `FLAKY` | Pass/fail thất thường cùng đầu vào | Quarantine có thời hạn, xác định owner/root cause |
| `FAIL_REPORT` | Có test run nhưng thiếu evidence bắt buộc | Sửa artifact paths/parsing |

### 19.2. Các artifact cần lưu

```text
test-evidence/
  junit-xml/
  html-report/
  device-metadata/
  test-summary.json
  sanitized-logcat/
  screenshots-on-failure/
  runner-output/
```

Đây là **cấu trúc logic**; AGP thực tế tạo reports ở `app/build/reports/androidTests/...` và `app/build/outputs/androidTest-results/...` tùy version/mode. Không giả artifacts đã được tạo nếu workflow chưa chạy. Android Emulator logcat có thể chứa nội dung app/PII; cần scrub và lưu theo retention/access policy.

### 19.3. Upload bằng if: always không che test fail

```yaml
- name: Upload reports
  if: always()
  uses: actions/upload-artifact@v4
  with:
    name: android-test-reports
    if-no-files-found: warn
    retention-days: 7
    path: |
      app/build/reports/androidTests/**
      app/build/outputs/androidTest-results/**
```

`if: always()` nghĩa là **upload vẫn chạy nếu bước Gradle fail**, không tự làm job xanh. `if-no-files-found: warn` hữu ích khi khám phá đường dẫn lần đầu, nhưng **quality gate phải fail nếu số test chạy bằng 0 hoặc report bắt buộc thiếu**; production có thể dùng bước validation artifacts hoặc `if-no-files-found: error` theo policy.

### 19.4. Ví dụ báo cáo fail có thể xử lý

```text
Run: PR 123 / commit abc123      (ví dụ)
Job: Android API 35
Build: app debug
Device: Pixel emulator / API 35 / x86_64
Instrumented tests discovered: 12
Executed: 12
Passed: 11
Failed: 1
Skipped: 0
Result: FAIL_TEST

Failed:
 RoomNotesDaoTest.unreadQueryDoesNotMixAccounts

Expected: N01, N03
Actual:   N01, N02, N03

Root-cause candidate:
 DAO query thiếu isRead = 0

Evidence:
 JUnit XML, sanitized log, fixture seed, device metadata
```

**Đây là mẫu**, không phải report thực của CI. Nếu emulator không khởi động, `executed=0` và `FAIL_INFRA`, **không** ghi một assertion giả đã thất bại.

### 19.5. Không đưa screenshot/DB chứa dữ liệu thật ra public artifacts

Artifacts có thể hiển thị note body, token trên màn login, đường dẫn private hoặc thông báo push. Dùng synthetic fixtures, redaction, quyền truy cập và retention phù hợp. Không upload `/data/data`, DB production copy hay file keystore chỉ để debug một UI test.

## 20. Flaky tests, retry và chia shard

### 20.1. Flaky không phải lý do cho phép pipeline xanh

Một test cùng dữ liệu, cùng bản build, cùng thiết bị mà lúc pass lúc fail có thể do:
- thiếu synchronization giữa Compose, Room Flow và background coroutine;
- hoạt động phụ thuộc `Thread.sleep`, scheduling, animations hoặc IME;
- test chạy trước để lại session, Room rows, permission hay WorkManager jobs;
- backend thật bị timeout/DNS, token hết hạn hoặc server rate limit;
- thay đổi emulator snapshot/locale/device time;
- hardware virtualization, CPU throttling hoặc disk contention.

**Đừng sửa bằng cách tăng `Thread.sleep` từ 2 lên 10 giây**. Tìm điểm hoàn thành thật bằng `ComposeTestRule.waitForIdle/waitUntil`, `UiDevice.wait(Until...)`, `Flow.first { ... }` hoặc WorkInfo state; dùng `runTest` cho pure coroutine logic được inject TestDispatcher.

### 20.2. Tách lỗi test, ứng dụng và hạ tầng

| Triệu chứng | Phân loại sơ bộ | Hướng xử lý |
| --- | --- | --- |
| Assertion `expected=N01,N03`, actual có N02 | `FAIL_TEST`, có thể bug SQL | Kiểm DAO `isRead=0` |
| `adb devices` luôn offline | `FAIL_INFRA` | Kiểm boot/KVM/ADB |
| SDK system image download 404 | `FAIL_INFRA` | Pin/cập nhật tool và mirror hợp lệ |
| `No tests found` | `NOT_RUN/FAIL_REPORT` | Test discovery/filters/source set |
| Compose không tìm node sau click | Có thể test race hoặc bug UI | Semantics + state + idling |
| Backend staging 503 | External dependency | Fake endpoint cho PR; E2E riêng |
| WorkManager double initialization | Test setup lỗi | Tách Startup/Hilt config |
| Tests chỉ fail khi chạy song song | Shared state/collision | Cô lập fixtures/shards |

Ghi **nguyên nhân có bằng chứng**; nếu chưa biết, dùng `UNCLASSIFIED` thay vì đoán rồi bỏ qua.

### 20.3. Retry theo policy có kiểm chứng

Có thể retry **provisioning emulator** khi lỗi hạ tầng thoáng qua. Nếu assertion fail:
1. Giữ original failure report.
2. Chạy lại có kiểm soát để xác định tỷ lệ fail.
3. Mở issue/assign owner cho test flaky.
4. Quarantine có thời hạn nếu thật sự cần, ghi số test bị loại và release policy.
5. Không tự chuyển thành PASS vì “retry thứ ba xanh”.

**Cấm các shortcut làm mất signal:** `./gradlew connectedDebugAndroidTest || true` và `continue-on-error: true` trên required test job.

### 20.4. Sharding làm tăng số máy ảo

| Device profiles | Shards/profile | AVD instances cần |
| ---: | ---: | ---: |
| 1 | 1 | 1 |
| 1 | 2 | 2 |
| 2 | 2 | 4 |
| 3 | 3 | 9 |

Ví dụ `2 profiles × 2 shards = 4` AVD, **không phải hai**. Điều này tăng CPU/RAM/disk và có thể làm boot timeout, nhất là ở shared runner. Lập policy isolation: mỗi shard có Room DB/test backend namespace riêng, không dùng cùng remote test account writable.

### 20.5. Chia test cân bằng theo duration

Hai shards mỗi shard 10 classes không nhất thiết nhanh hơn nếu một shard có UI test 4 phút còn shard kia toàn test Room 50ms. Theo dõi historical durations, phân phối nếu tooling cho phép, sau đó đo **wall time của job** chứ không chỉ tổng test durations. Với device farm, mỗi shard cũng có thể phát sinh phí.

## 21. An ninh của CI runner, credentials và artifacts

### 21.1. Pull request không đáng tin không được chạy với quyền production

Nếu PR từ fork có thể thực thi mã Gradle/test của chính nó, **không cấp**:
- release signing keystore;
- Google Play publishing API credentials;
- production backend OAuth/API token;
- VPN nội bộ có access tới dữ liệu người dùng;
- service account quyền ghi rộng;
- quyền điều khiển thiết bị USB/ADB không được cô lập.

Ưu tiên hosted ephemeral runners, token có quyền tối thiểu, secret manager/workload identity cho jobs tin cậy. Không dùng `pull_request_target` để checkout/run code không tin cậy với elevated secrets nếu chưa có thiết kế security chặt chẽ.

### 21.2. Cần debug signing, không cần release key

Để chạy Room/Compose instrumentation tests, **debug build được ký bởi debug key** thường đủ. App Links verified có thể đòi matching fingerprint cho build test và domain thử nghiệm; phải dùng test domain/assetlinks riêng, không phát tán release private key.

### 21.3. Supply chain

- Gradle Wrapper và distribution phải qua quy trình checksum/approved repository.
- Dùng version catalog và dependency verification phù hợp.
- External GitHub Actions nên **pin full commit SHA** được review ở pipeline production; `@v2`/`@v4` trong bài chỉ minh họa action major tag.
- Giới hạn GitHub token permissions (`contents: read` cho checkout/test thông thường).
- Không cache thư mục chứa secret keys, debug logs nhạy cảm hoặc production Room DB.

### 21.4. Screenshots/logcat là dữ liệu có thể nhạy cảm

Một logcat/screenshot có thể chứa note body, URI nhạy cảm, token, private file path và notification. Test dùng synthetic fixtures; artifact có retention/access policy; scrub trước khi upload. Không upload `/data/data`, user backup hoặc toàn bộ private storage của thiết bị.

### 21.5. Thiết bị self-hosted cần exclusive lease

Hai jobs đồng thời `adb install`/`pm clear` trên cùng serial có thể làm test nhau fail hoặc xóa dữ liệu. Device farm phải có lock/lease, reset state được phép và quyền ADB đúng phạm vi. Không chạy cleanup nguy hiểm trên thiết bị cá nhân của nhân viên.

## 22. Tối ưu thời gian và phạm vi quality gate

### 22.1. Gợi ý tần suất

| Job | Tần suất đề xuất | Vai trò |
| --- | --- | --- |
| Compile/lint | Mỗi PR | Lỗi build và static checks |
| `testDebugUnitTest` | Mỗi PR | Kotlin/Flow/ViewModel logic |
| Android emulator smoke | Mỗi PR quan trọng | Compose/Room/Navigation |
| Multi-API emulator matrix | Nightly và main | API-level regressions |
| Thiết bị thật / Test Lab | Release candidate/nightly | OEM/hardware/permissions |
| Migration integration | Khi đổi Room schema và trước release | Không mất note/outbox |
| Macrobenchmark | Performance changes/nightly | Startup/jank trên thiết bị phù hợp |

Đây là **policy gợi ý**, không phải chuẩn áp cho mọi tổ chức. Với một PR sửa database migration, không nên chờ nightly để phát hiện mất dữ liệu: đẩy relevant test thành required trước merge.

### 22.2. Công thức wall time (ví dụ minh họa)

```text
Setup checkout/JDK/SDK     = 2 phút
Build app + test APK       = 4 phút
Emulator boot              = 3 phút
Instrumentation execution = 6 phút
Artifact upload            = 1 phút
-------------------------------
Tổng tuần tự              = 16 phút
```

Đây không phải thời gian đo từ pipeline thật. Nếu jobs chạy song song, **pipeline wall time không bằng tổng durations**, mà phụ thuộc critical path và queue time. Cache có thể giảm setup, sharding giảm test time nhưng tăng số emulator và contention. Đo thực tế trước khi đặt ngưỡng.

### 22.3. Branch protection và release gate

- Required instrumentation status check phải thực sự chặn merge khi fail.
- Job không được skip/`continue-on-error` rồi vẫn được xem đã kiểm.
- Có số test discovered/executed, không chỉ một dòng “BUILD SUCCESSFUL”.
- Nếu job matrix nightly không chạy trên PR, ghi chính sách rõ; release candidate phải có evidence trước publish Google Play.
- APK build/sign thành công **không thay thế** instrumented test pass.

## 23. Ma trận kiểm thử CI trên Android

| ID | Môi trường/tình huống | Thao tác | Expected |
| --- | --- | --- | --- |
| CI01 | Ubuntu có KVM | Boot AVD API 35 | ADB device + boot completed |
| CI02 | Ubuntu không KVM | Provision emulator | FAIL_INFRA, không PASS |
| CI03 | Emulator API 35 | Run Gradle connected task | JUnit results + exit code |
| CI04 | Emulator API 35 | Room A/unread | N01,N03; không N02/B/N01 |
| CI05 | Emulator API 35 | Compose semantics | Label/filter/rows đúng |
| CI06 | Emulator API 35 | Navigation Back | Filter unread giữ nguyên |
| CI07 | Emulator API 35 | WorkManager constraints | Driver + await WorkInfo |
| CI08 | Emulator API 35 | Fake HTTP 503→ACK | Outbox đúng R1 state |
| CI09 | No tests discovered | Gradle task | NOT_RUN/FAIL_REPORT |
| CI10 | Intentional test assertion failure | Build CI | Gate đỏ, XML còn |
| CI11 | Emulator die mid-test | Gradle task | FAIL_INFRA với logs |
| CI12 | Gradle fail | Upload artifacts | Upload nếu có, job vẫn đỏ |
| CI13 | Managed device API 30 | Device task | AGP provision/run |
| CI14 | Managed device API 35 | Device task | AGP provision/run |
| CI15 | Managed devices 2×2 shards | Parallel run | 4 AVD requests |
| CI16 | Real USB device | ADB authorized | Đúng device serial |
| CI17 | Emulator không có NFC thật | NFC integration | Không ghi hardware PASS |
| CI18 | Test Lab | Instrumentation APKs | Matrix report/exit code |
| CI19 | Unsupported Test Lab dimensions | Run test | Dimension/infra fail |
| CI20 | Orchestrator | `clearPackageData` | Tests độc lập |
| CI21 | Permissions API 33+ | Deny notification | UI fallback an toàn |
| CI22 | App offline | Fake no network | Room notes vẫn hiển thị |
| CI23 | Account switch A→B | Late callback | Không lộ A trong B |
| CI24 | Locale vi/en | Compose selectors | Không dùng text fragile |
| CI25 | Device rotations | Recreate Activity | State được restore |
| CI26 | PR từ fork | Workflow permissions | Không access prod secrets |
| CI27 | Self-hosted shared device | Concurrent jobs | Exclusive lease |
| CI28 | Emulator snapshot cached | Re-run test | State được reset |
| CI29 | Artifact missing | Required suite | Fail báo cáo |
| CI30 | Logs/screenshots | Upload | Không có PII/token |
| CI31 | Test retry | Flaky detection | Giữ original fail |
| CI32 | Android API matrix | Nightly | Report riêng từng device |
| CI33 | Room DB migration | Upgrade | Notes/outbox preserved |
| CI34 | Device thermal overloaded | Performance suite | Không quy cho app mà không kiểm |
| CI35 | WorkManager process interrupted | Offline outbox | R1 không mất |
| CI36 | Release candidate | All required checks | Không publish nếu gate fail |

**Ma trận trên chưa được thực thi.** Cần cột `PASS/FAIL/NOT_RUN`, SHA, Android API/model, CI run ID, test count, log và thời điểm. Các môi trường có/không KVM là **hai trường hợp độc lập**, không phải hai trạng thái đồng thời của một job.

### 23.1. Mẫu báo cáo tối thiểu

```text
CI run: <run-id>
Commit: <git-sha>
Job: instrumented-api35
Build: debug
Device: emulator / API 35 / x86_64
Discovered tests: <count>
Executed tests: <count>
Passed/failed/skipped: <counts>
Gradle exit code: <number>
Result: PASS | FAIL_TEST | FAIL_INFRA | NOT_RUN
JUnit XML/HTML: <artifact-location>
Failure screenshot/log: <sanitized-evidence>
Owner/next action: <team-or-issue>
```

Không báo thành công khi `executed=0` hoặc không biết test APK đã được cài chưa. Một lần boot thành công chỉ chứng minh hạ tầng đã sẵn, chưa chứng minh test app chạy đúng.

## 24. Bài thực hành: dựng CI instrumented cho Sổ tay học Android

### 24.1. Đề bài và dữ liệu đầu vào

Bạn cần thiết kế một pipeline cho ứng dụng `com.example.notebook` có `minSdk=23`, màn Compose hiển thị danh sách ghi chú từ Room, ViewModel + StateFlow và WorkManager đồng bộ outbox. Pipeline PR chạy **một emulator Android API 35**; nightly có thể bổ sung API 30 và thiết bị thật nếu tổ chức có hạ tầng.

**Dữ liệu note dùng chung trong các test tự thiết lập:**

| Account | Note ID | Title | isRead |
| --- | --- | --- | --- |
| A | N01 | Kotlin căn bản | false |
| A | N02 | Room DAO | true |
| A | N03 | Jetpack Compose | false |
| B | N01 | Ghi chú riêng của B | false |

Truy vấn theo account A, unread phải trả `["N01", "N03"]` theo `noteId ASC`.

**Giả định CI riêng của bài:**
- GitHub-hosted Ubuntu runner **có KVM** và đủ CPU/RAM cho một AVD.
- Android SDK/AGP/JDK dependencies đã được cấu hình tương thích với dự án.
- Gradle Wrapper `./gradlew` tồn tại, executable và build module là `:app`.
- Test instrumentation runner là `AndroidJUnitRunner`.
- Emulator profile là Pixel 6, API 35, x86_64, Google APIs image.
- Test APK dùng fake session/test Room DB; không cần production secrets.
- Job max duration minh họa là **50 phút**; không được khẳng định đây là timing thực.
- Expected smoke suite **có 4 required test methods** do bạn chọn (Room/Compose/Navigation/Worker) và có thể thêm `PackageSmokeTest`.
- Artifacts cần có JUnit XML/HTML và metadata device, upload cả khi assertion fail.

**Không giả sử repo đã có workflow hoàn chỉnh**. Đây là bài tập thiết kế; khi làm trên dự án thật cần thay phiên bản action/Gradle/SDK và tạo test fixtures đúng kiến trúc app.

### 24.2. Phần A — phân loại test và chọn device

1. Giải thích lý do `testDebugUnitTest` không thay `connectedDebugAndroidTest`.
2. Chọn ba tính năng cần emulator: Room query thực, Compose UI semantics, Back/Activity behavior.
3. Chọn một logic phù hợp JVM unit test thay emulator: debounce draft 500 ms dùng `runTest`.
4. Nêu hai tính năng cần thiết bị thật để kết luận hardware integration: BLE/NFC chẳng hạn.
5. Nêu điều kiện KVM/RAM/SDK và trạng thái `adb devices` cần thiết.
6. Giải thích vì sao `adb wait-for-device` chưa đủ thay `sys.boot_completed`.
7. Phân loại 4 trạng thái `PASS`, `FAIL_TEST`, `FAIL_INFRA` và `NOT_RUN`.

### 24.3. Phần B — Gradle build/test setup

8. Khai đúng `testInstrumentationRunner` trong `app/build.gradle.kts`.
9. Thêm `androidTestImplementation` cho JUnit4, runner, Compose UI Test, Room testing, WorkManager testing phù hợp.
10. Giải thích tại sao Room TestDatabase khai trong `androidTest` còn cần KSP/KAPT processor cho test variant nếu dùng annotation processing.
11. Dùng `:app:testDebugUnitTest` cho Kotlin logic.
12. Dùng `:app:assembleDebug` và `:app:assembleDebugAndroidTest` khi cần build APK trước.
13. Dùng `:app:connectedDebugAndroidTest` khi emulator đã sẵn.
14. Mô tả cách xác định app/test APK applicationId và instrumentation runner từ package manager.
15. Nêu report paths và cách xác minh test count thực.

### 24.4. Phần C — thiết kế GitHub Actions

16. Tạo job cho PR: checkout, JDK, Gradle setup, KVM, unit tests, emulator runner.
17. Dùng API 35 và `target: google_apis`; ghi đúng command của module.
18. Chạy kiểm `adb devices -l`/`getprop sys.boot_completed` trước Gradle task.
19. Upload HTML/XML bằng `if: always()`, không che Gradle exit code.
20. Đặt timeout và branch protection cho required status check.
21. Nêu các action cần pin SHA ở CI production và lý do.
22. Giải thích vì sao không commit backend OAuth/release signing credentials.
23. Nêu cách chọn `Gradle managed device` thay action nếu muốn DSL declarative.
24. Với 2 managed device profiles, mỗi profile 2 shards, tính số AVD phải provision.

### 24.5. Phần D — các test phải có assertion cụ thể

25. Viết `RoomNotesDaoTest` với 4 bản ghi fixture; assert A unread là N01/N03, không lẫn B.
26. Viết `NotebookComposeTest` assert `filter_label` và hai item bằng semantics.
27. Thiết kế test Navigation Back từ Detail(N01) về Notes(unread) và Home tiếp; làm rõ khác test pure Composable.
28. Viết `WorkManagerSchedulingTest` theo test driver, **đợi `WorkInfo` hoàn tất** chứ không chỉ enqueue.
29. Test outbox R1=PENDING khi HTTP giả 503, rồi ACK của R1; không dùng server production.
30. Cấu hình initial state fake session signed out và seed lại dữ liệu cho từng test.
31. Viết một test fail có chủ ý ở nhánh riêng để xác nhận CI gate đỏ.
32. Sau khi quan sát gate đỏ, bỏ intentional failure và rerun required suite.

### 24.6. Phần E — quyết định từ kết quả giả lập

Đọc **ba ca độc lập**, không cộng các số lại làm một pipeline:

| Case | Environment | Executed | Passed | Failed | Result/nhận xét |
| --- | --- | ---: | ---: | ---: | --- |
| **R1** | API 35 emulator boot thành công | 12 | 12 | 0 | Tests pass, reports tồn tại |
| **R2** | API 35 emulator boot thành công | 12 | 11 | 1 | Room assertion trả N02 sai filter |
| **R3** | API 35 emulator ADB offline | 0 | 0 | 0 | Không cài/chạy được test APK |

**Câu hỏi:**
33. R1 có thể xem là `PASS` nếu đúng expected suite và không skip không? Vì sao?
34. R2 cần phân loại lỗi nào, và ai nên kiểm SQL?
35. R3 có phải “0 failures nên pass” không?
36. Trong R3, cần giữ evidence nào để sửa boot/KVM/ADB?
37. Nếu R2 upload artifacts thành công nhờ `if: always()`, job có được xanh không?
38. Nếu PR từ fork xin release keystore để chạy UI tests, nên cấp quyền không?
39. Nếu test R2 chạy lại và pass lần thứ hai, có đủ bằng chứng gọi R2 PASS không?
40. Khi nào nên thử Firebase Test Lab/device farm thay self-hosted emulator?

### 24.7. Phần F — report và bảo mật

41. Điền Git SHA, OS/API, emulator profile, ABI, Gradle/AGP, runner, số test, results.
42. Ghi rõ screenshot/logcat đã sanitized, artifact retention.
43. Ghi `PASS/FAIL/NOT_RUN` cho từng test; không tự nhận đã chạy khi chỉ mới viết code.
44. Đề xuất quality gate cho PR/main/release candidate.
45. Nêu cách phát hiện `no tests discovered` và vì sao `BUILD SUCCESSFUL` có thể chưa chứng minh app behavior.
46. Giải thích tại sao failed infrastructure khác failed assertion.
47. Chọn một flaky UI test rồi đề xuất synchronization thay `Thread.sleep`.
48. Đề xuất giới hạn resource nếu muốn matrix API 30/API 35 và hai shards mỗi API.

### 24.8. Mẫu bảng bằng chứng

| Test / Job | Expected | Actual |
| --- | --- | --- |
| `testDebugUnitTest` | Pure Kotlin tests run | PASS/FAIL/NOT_RUN |
| Emulator boot/API | `device`, API35, boot=1 | PASS/FAIL/NOT_RUN |
| App/test APK installed | Đúng debug variant/runner | PASS/FAIL/NOT_RUN |
| PackageSmokeTest | Test discovered/runs on Android | PASS/FAIL/NOT_RUN |
| RoomNotesDaoTest | N01,N03 của A | PASS/FAIL/NOT_RUN |
| NotebookComposeTest | Label + đúng rows | PASS/FAIL/NOT_RUN |
| Navigation test | Back giữ filter | PASS/FAIL/NOT_RUN |
| WorkManager test | Driver→WorkInfo expected | PASS/FAIL/NOT_RUN |
| Required suite count | ≥ số test theo hợp đồng PR | PASS/FAIL/NOT_RUN |
| XML/HTML artifacts | Có và mở đọc được | PASS/FAIL/NOT_RUN |
| Broken-test gate | Job đỏ khi assertion sai | PASS/FAIL/NOT_RUN |
| Privacy/security | No prod secrets/PII upload | PASS/FAIL/NOT_RUN |

**Các ô `Actual` phải do người thực hành điền sau khi chạy trên môi trường được phép.** Cấu hình bằng văn bản chưa tạo ra bằng chứng PASS.

### 24.9. Rubric chấm bài

| Tiêu chí | Trọng số | Dấu hiệu đạt |
| --- | ---: | --- |
| Phân tầng test đúng | 15% | JVM vs Android instrumentation |
| Runner/Gradle/device setup | 20% | Có emulator/ADB/AndroidJUnitRunner rõ |
| Pipeline GitHub Actions | 15% | Quality gate và upload on failure |
| Room/Compose/WorkManager tests | 20% | Assertions và fixture độc lập |
| Reliability/shards | 10% | Boot readiness, no sleep, isolation |
| Test result/evidence | 10% | R1/R2/R3 phân loại đúng |
| Security | 10% | No prod secrets/PII, least privilege |
| **Tổng** | **100%** | Thiết kế có thể tái tạo và kiểm chứng |

## 25. Đáp án tự đối chiếu

### 25.1. Phân loại các ca độc lập

- **R1:** Có thể là `PASS` khi expected suite thực sự được discover/run, không skip bắt buộc, Gradle exit code zero và XML/HTML ghi đủ. Đừng chỉ tin “12 passed” nếu yêu cầu 15 tests.
- **R2:** `FAIL_TEST` vì 1 assertion fail; test Room A/unread trả sai. Kiểm SQL `WHERE accountId=:accountId AND isRead=0`, fixtures và code mapping, không restart emulator như cách “chữa” lỗi.
- **R3:** `FAIL_INFRA` vì ADB offline, `executed=0`; không có test failures không có nghĩa code pass. Thu emulator logs/ADB status/boot properties/KVM capability và runner metadata.

Ba ca này thuộc **ba run khác nhau**, không cộng 12+12+0 để tuyên bố một pipeline có 24 tests.

### 25.2. Công thức shards

```text
Device profiles = 2
Shards/profile = 2

Requested virtual instances
  = 2 × 2
  = 4

Không phải 2.
Phải kiểm đủ CPU/RAM/disk/virtualization để boot 4 AVD.
```

### 25.3. Lý do upload artifacts không chuyển fail thành pass

`if: always()` khiến bước upload **có thể chạy khi Gradle fail**. Trạng thái fail của Gradle vẫn phải làm required job đỏ. Khi dùng `continue-on-error` trên Gradle hoặc `|| true`, script có thể báo success giả và làm che lỗi; đó là anti-pattern.

### 25.4. Điều kiện để chạy WorkManager test đáng tin

Nếu chỉ gọi `TestDriver.setAllConstraintsMet(request.id)` rồi assert “Worker đã ACK”, test thiếu một chặng. Phải đợi `WorkInfo` đạt expected terminal state và, với outbox thật, kiểm Room `R1=PENDING/ACKED` sau fake server responses. TestDriver không mô phỏng Doze/JobScheduler của toàn bộ OS.

### 25.5. Khi nào dùng device farm?

Nếu suite cần kiểm OEM/BLE/NFC/camera/biometric thật, Android API/model matrix rộng hoặc runner hiện tại không có KVM, cân nhắc thiết bị thật/Firebase Test Lab. Trước khi đưa lên cloud, xác định billing/quota, test data không chứa PII, credentials theo policy và cách tải/test reports.

### 25.6. Những câu trả lời không đạt

- “`:app:testDebugUnitTest` xanh nên Compose UI chắc chắn xanh.”
- “Emulator boot xanh nên app đã được kiểm thử.”
- “ADB offline, 0 lỗi assertion, vậy PASS.”
- “Retry lần thứ ba pass, xóa log hai lần fail đầu.”
- “WorkManager enqueue thành công tức server đã ACK.”
- “Ảnh screenshot fail có thể upload công khai vì là test.”
- “Hai shards chỉ tốn một AVD nếu là cùng device profile.”
- “Không cần xem số tests run vì Gradle trả exit 0.”
- “Chạy App Link bằng `-p` chứng minh domain verified.”
- “Chỉ cần tăng sleep lên 10 giây để CI ổn định.”

### 25.7. Checklist hoàn thành

```text
[ ] AndroidJUnitRunner đúng.
[ ] JUnit/Compose/Room test deps đúng source set.
[ ] JVM tests chạy độc lập.
[ ] CI có emulator/managed device/device farm hợp lệ.
[ ] ADB device và boot completed.
[ ] App + test APK đúng variant/package.
[ ] Required AndroidTest methods được discover.
[ ] Tests có synthetic fixtures và cleanup.
[ ] Test fail -> job fail, không che exit code.
[ ] JUnit XML/HTML/evidence còn khi fail.
[ ] Test count không bằng 0.
[ ] No prod secrets/PII/keystore trong artifacts.
[ ] PR/main/release policy có required checks.
[ ] Kết quả có SHA/API/device/variant, PASS/FAIL/NOT_RUN.
```

## 26. Câu hỏi tự kiểm tra

**1. Vì sao `src/test` không thay `src/androidTest`?**  
`src/test` chạy trên JVM local, còn `src/androidTest` thực thi trong Android runtime với app/test APK và instrumentation runner.

**2. Task Gradle điển hình chạy unit tests debug?**  
`:app:testDebugUnitTest`.

**3. Task điển hình chạy instrumented debug với ADB device đã sẵn?**  
`:app:connectedDebugAndroidTest`.

**4. `assembleDebug` có tự chạy instrumented tests không?**  
Không. Nó build app APK, không thay AndroidJUnitRunner execution.

**5. Vì sao cần hai APK?**  
App APK chứa ứng dụng, test APK chứa instrumented tests/runner integration cho target app.

**6. Runner phổ biến cho JUnit4 instrumented tests?**  
`androidx.test.runner.AndroidJUnitRunner`.

**7. `AndroidJUnit4` có phải lệnh boot emulator không?**  
Không, đó là JUnit4 runner integration cho test trên Android; emulator phải được provision riêng.

**8. `adb devices` có trạng thái offline thì có thể bắt đầu connectedAndroidTest không?**  
Không nên; xử lý ADB/device readiness trước.

**9. `adb wait-for-device` có đảm bảo toàn Android boot xong không?**  
Không. Cần kiểm `sys.boot_completed` và framework/launcher/package manager readiness theo scenario.

**10. KVM quan trọng gì trong emulator CI Linux?**  
Hỗ trợ VM acceleration nếu host runner/hypervisor cho phép; thiếu nó có thể làm emulator không chạy được hoặc rất chậm.

**11. GPU `swiftshader_indirect` có thay KVM không?**  
Không. Graphics backend và CPU virtualization là hai vấn đề khác nhau.

**12. Những lựa chọn chính ngoài emulator-runner là gì?**  
Gradle build-managed devices, thiết bị thật gắn self-hosted runner và Firebase Test Lab/device farm.

**13. Gradle managed device cấu hình ở đâu?**  
Trong Android Gradle DSL `testOptions.managedDevices.localDevices` của module.

**14. Task cho managed device `pixel2api35` thường có dạng nào?**  
`:app:pixel2api35DebugAndroidTest` nếu AGP/variant tạo đúng task đó.

**15. Gradle managed devices có miễn phí mọi tài nguyên runner không?**  
Không. Vẫn dùng CPU/RAM/disk/virtualization và SDK images.

**16. Hai profiles, mỗi profile hai shards cần bao nhiêu AVD instances?**  
Bốn.

**17. ATD có thích hợp để khẳng định mọi screenshot test pass không?**  
Không mặc định; rendering/hardware capabilities của ATD có giới hạn và phụ thuộc image.

**18. WorkManagerTestInitHelper kiểm Doze/JobScheduler production hoàn toàn không?**  
Không. Nó cung cấp test harness, constraints driver và worker execution trong phạm vi hỗ trợ.

**19. `setAllConstraintsMet` có nghĩa server đã ACK không?**  
Không. Phải đợi Worker result và kiểm Room outbox/backend fake.

**20. Khi WorkManager init hai lần, kiểm điều gì?**  
AndroidX Startup/test Application/Hilt WorkerFactory và singleton/test fixture lifecycle.

**21. Trong fixture A/unread, những note nào phải xuất hiện?**  
N01 và N03.

**22. Vì sao B/N01 được đưa vào fixture?**  
Để bắt lỗi query dùng noteId mà quên accountId.

**23. Test Room in-memory có chứng minh migration v1→v2 không?**  
Không. Cần MigrationTestHelper và fixture có dữ liệu cũ.

**24. Compose `createComposeRule` kiểm gì?**  
Compose UI semantics/rendering/interactions trong Android test runtime, không tự kiểm Room/backend.

**25. Vì sao `LazyColumn` cần cẩn thận với `assertDoesNotExist`?**  
Item ngoài viewport có thể chưa được compose, không đồng nghĩa bị filter.

**26. Dùng `Thread.sleep(3000)` chờ UI có ổn định không?**  
Không. Dùng condition-based waits/Compose rule/idling resources.

**27. `ComposeTestRule.mainClock` có phải TestCoroutineScheduler không?**  
Không mặc định; nó quản Compose frames, không tự tua mọi coroutine delay.

**28. Có nên dùng production API để login trong mọi PR UI test không?**  
Không nếu mục tiêu không đòi end-to-end; fake test account/auth giúp ổn định và bảo vệ secrets.

**29. Vì sao package-targeted ADB App Link không chứng minh verified domain?**  
Vì `-p` ép resolver chọn package, bypass website association selection.

**30. Những thành phần nào cần có trong CI artifact?**  
JUnit XML/HTML, device/variant metadata, logs/screenshots đã scrub và test summary/exit code.

**31. Vì sao `if: always()` quan trọng?**  
Để upload report ngay cả khi Gradle test step fail.

**32. `if: always()` có làm job test đỏ thành xanh không?**  
Không, nếu không che exit code của Gradle.

**33. Vì sao `|| true` sau Gradle là anti-pattern?**  
Nó có thể chuyển non-zero exit code của test fail thành success giả.

**34. Emulator boot fail, 0 tests executed, trạng thái nào?**  
`FAIL_INFRA`, không phải PASS.

**35. Một test assertion fail, còn runner/device bình thường, trạng thái nào?**  
`FAIL_TEST`.

**36. Không có test được phát hiện, trạng thái nào?**  
`NOT_RUN` hoặc `FAIL_REPORT` theo policy, không coi PASS.

**37. Test retry lần thứ ba pass có xóa bằng chứng hai lần fail đầu không?**  
Không. Phải giữ log/failure rate và chẩn đoán flaky.

**38. Android Test Orchestrator giúp gì?**  
Cô lập Instrumentation invocation giữa tests, có thể clear app data; tốn thời gian và không tự thay fixture setup.

**39. Test Orchestrator có xóa state trên remote backend không?**  
Không. Cần namespace/reset backend riêng.

**40. Có nên chạy fork PR với Play publishing key trên self-hosted runner không?**  
Không; áp dụng least privilege và cách ly untrusted code.

**41. Firebase Test Lab cần gì cho instrumentation run?**  
App APK, test APK, project/quota/credentials phù hợp, device model/OS dimensions và công cụ đọc results.

**42. Firebase Test Lab exit code 10 báo gì?**  
Một hoặc nhiều test cases không pass, khác các lỗi infrastructure/dimension.

**43. Vì sao API 35 image `google_apis` khác `aosp`?**  
Google APIs/Play services availability có thể ảnh hưởng test; phải chọn image theo dependencies.

**44. Có nên dùng emulator để khẳng định NFC/BLE peripheral thật?**  
Không; hardware integration cần thiết bị có phần cứng/phụ kiện thật.

**45. Điều kiện tối thiểu trước khi kết luận pipeline PASS?**  
Required tests được discover, thực sự chạy và pass; exit code/status đúng, report hiện hữu, device identity/config rõ và không có skipped/infra errors bị che.

## 27. Tài liệu tham khảo và công cụ chính thức

### Android Developers — instrumented tests, runner và CLI

- [Build instrumented tests](https://developer.android.com/training/testing/instrumented-tests) — `src/androidTest`, `AndroidJUnit4`, dependencies và Android runtime.
- [AndroidJUnitRunner](https://developer.android.com/training/testing/instrumented-tests/androidx-test-libraries/runner) — runner/Orchestrator và instrumentation config.
- [Test from the command line](https://developer.android.com/studio/test/command-line) — Gradle connected tests, `adb shell am instrument` và test filtering.
- [Build-managed devices](https://developer.android.com/studio/test/managed-devices) — `localDevices`, device groups, ATD, sharding và CI GPU option.
- [Android Emulator acceleration](https://developer.android.com/studio/run/emulator-acceleration) — GPU acceleration khác VM acceleration, KVM/host virtualization.
- [Android Debug Bridge](https://developer.android.com/tools/adb) — `adb devices`, `getprop`, instrumentation và device management.
- [Run tests in Android Studio](https://developer.android.com/studio/test/test-in-android-studio) — debug/test run configurations và Android testing tools.

### Compose, Room, WorkManager và điều hướng

- [Test your Compose UI](https://developer.android.com/develop/ui/compose/testing) — ComposeTestRule, semantics, synchronization và UI assertions.
- [Compose testing interoperability](https://developer.android.com/develop/ui/compose/testing/interoperability) — testTagsAsResourceId/UiAutomator.
- [Test Navigation Compose](https://developer.android.com/guide/navigation/testing/compose) — TestNavHostController, ComposeNavigator và callbacks.
- [Testing Room database](https://developer.android.com/training/data-storage/room/testing-db) — Room in-memory/instrumented tests.
- [Test Room migrations](https://developer.android.com/training/data-storage/room/migrating-db-versions) — migration validation và cách bảo vệ dữ liệu.
- [WorkManager integration testing](https://developer.android.com/develop/background-work/background-tasks/testing/persistent/integration-testing) — WorkManagerTestInitHelper, TestDriver và test constraints.
- [Testing Kotlin coroutines on Android](https://developer.android.com/kotlin/coroutines/test) — runTest/TestDispatcher cho logic, khác device lifecycle.
- [Offline-first data layer](https://developer.android.com/topic/architecture/data-layer/offline-first) — Room local source of truth và sync WorkManager.

### CI providers và device farm

- [GitHub Actions workflow syntax](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax) — jobs, steps, workflow conditions và permissions.
- [GitHub Actions security hardening](https://docs.github.com/en/actions/security-for-github-actions/security-guides/security-hardening-for-github-actions) — least privilege, pin actions và secrets.
- [Android Emulator Runner](https://github.com/ReactiveCircus/android-emulator-runner) — community action tạo/boot AVD và chạy test script, yêu cầu Linux KVM.
- [Gradle Actions — setup-gradle](https://github.com/gradle/actions/tree/main/setup-gradle) — Gradle cache/toolchain setup.
- [Firebase Test Lab: Instrumentation tests](https://firebase.google.com/docs/test-lab/android/instrumentation-test) — app/test APK và Android device environments.
- [Firebase Test Lab: gcloud CLI](https://firebase.google.com/docs/test-lab/android/command-line) — `gcloud firebase test android run`, device matrix, artifacts và exit codes.
- [Android Studio Test Lab overview](https://firebase.google.com/docs/test-lab/android/get-started) — cách bắt đầu chạy Android tests trên cloud.

**Điều cần ghi nhớ:** **Instrumented test chỉ có giá trị khi pipeline thực sự có Android device và chạy được AndroidJUnitRunner với app APK + test APK.** Dùng `connectedDebugAndroidTest` trên ADB device, hoặc Gradle build-managed device task khi AGP quản lý máy ảo. Với CI, bảo đảm emulator có KVM/SDK/image phù hợp, `adb device` và `boot_completed` trước khi chạy tests; giữ đúng exit code, test count, JUnit XML/HTML và evidence **kể cả khi job đỏ**. Room, Compose và WorkManager cần fixture/test harness riêng, không coi fake UI state, `enqueue` hay `setAllConstraintsMet` là kiểm thử end-to-end. Cuối cùng, **phân biệt PASS, FAIL_TEST, FAIL_INFRA và NOT_RUN**; chống flaky bằng synchronization và isolation thay vì sleep/retry mù, bảo vệ secrets/PII trên runner, và chỉ cho phép merge/phát hành khi các required checks thực sự đạt.









