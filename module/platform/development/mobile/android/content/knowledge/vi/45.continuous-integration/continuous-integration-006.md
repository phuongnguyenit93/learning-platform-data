# Lưu báo cáo, ảnh lỗi và tệp ứng dụng làm bằng chứng của lần chạy

Một pipeline Android có thể báo **“Tests failed”** rồi biến mất sau khi runner bị xóa. Kỹ sư chỉ nhìn thấy một dòng lỗi trong giao diện CI, không biết assertion nào thất bại, màn hình Jetpack Compose khi ấy hiển thị gì, APK nào đã được kiểm thử và liệu lỗi có xuất hiện khi chạy lại đúng phiên bản đó hay không. Ngược lại, có những pipeline lưu rất nhiều file nhưng **không giữ được mối liên hệ giữa mã nguồn, test report, screenshot và ứng dụng đã build**; việc điều tra vì thế vẫn phụ thuộc phỏng đoán.

Bài thuộc chương **Tích hợp liên tục**, áp dụng cho dịch vụ **ANDROID_APPLICATION_DEVELOPMENT**: xây dựng Android bằng Kotlin và Jetpack Compose, tổ chức trạng thái bằng ViewModel/Flow, lưu bằng Room, xử lý đồng bộ offline qua WorkManager, kiểm thử trên thiết bị/emulator rồi chuẩn bị phát hành Google Play. Ta sẽ thiết kế **gói bằng chứng của một lần chạy CI** có nguồn gốc kiểm chứng được, gồm báo cáo test, ảnh lỗi được chụp bằng dữ liệu giả và tệp ứng dụng đúng biến thể; đưa chúng khỏi máy/emulator lên kho artifacts **kể cả khi test thất bại**, nhưng không biến hành động upload thành một lần “test thành công”.

Trọng tâm không phải chọn một dịch vụ CI cụ thể: **GitHub Actions** được dùng làm ví dụ triển khai, còn cách đặt tên, kiểm tra checksum, liên kết run và bảo vệ dữ liệu áp dụng tương tự với GitLab CI, Jenkins, Buildkite hoặc nền tảng khác. Tên task Gradle, đường dẫn output và phiên bản action phải **đối chiếu với dự án thật**; code trong bài là mẫu học tập, chưa được chạy trên một repository Android cụ thể.

## 1. Mục tiêu học tập và tình huống thực hành

Sau bài này, người học có thể:

1. Phân biệt **test result**, **test report**, **screenshot failure**, **APK**, **androidTest APK**, **AAB**, **mapping file** và **run metadata**.
2. Xác định vị trí outputs của Gradle/Android Gradle Plugin (AGP) mà không gộp nhầm báo cáo JVM unit test với báo cáo instrumentation trên emulator.
3. Chụp ảnh lỗi từ một Compose test bằng **fixture giả**, lưu ở vùng app-private, sau đó **chuyển file từ emulator về host runner** trước khi emulator bị dọn.
4. Thiết kế workflow chạy build, unit test và connected Android test, kèm upload artifacts **ngay cả khi step trước fail**.
5. Duy trì ngữ nghĩa CI: **upload thành công không làm một test thất bại trở thành PASS**.
6. Gắn artifact với **commit SHA, run ID, run attempt, variant, test type, Android API, toolchain và checksum SHA-256**.
7. Phát hiện artifacts **thiếu, rỗng, stale, sai version, sai APK/ABI hoặc bị lấy từ run khác**.
8. Giới hạn quyền truy cập, thời gian lưu, dung lượng và dữ liệu cá nhân có thể lọt vào báo cáo, ảnh lỗi, logcat hoặc APK.
9. Phân biệt APK debug **có thể cài trực tiếp** với Android App Bundle (AAB), không xem AAB như một file APK.
10. Dùng gói bằng chứng để tái hiện lỗi UI, Room migration, WorkManager offline sync và crash mà vẫn nêu rõ giới hạn của kết quả CI.

### 1.1. Tình huống xuyên suốt: sổ tay offline-first

Ứng dụng mẫu dùng package/application ID **`com.example.notes`**, module Gradle **`:app`**, với một màn chỉnh sửa ghi chú. Trên Android emulator API **35** (giá trị giả định của bài), một bài instrumented test thất bại khi bấm **Lưu** sau khi chuyển chế độ mạng. Fixture dùng dữ liệu **hoàn toàn giả**, có:

| Dữ kiện | Giá trị của ca thực hành |
| --- | --- |
| Account test | `acct-A` |
| Note test | `note-42` |
| Title/Body | “Ghi chú kiểm thử” / “Họp nhóm lúc 09:00” |
| Local revision ban đầu | **7** |
| Acknowledged revision ban đầu | **6** |
| Pending operation | `op-007`, trạng thái `PENDING` |
| Mạng của ca | Offline → online, backend test có thể trả HTTP 503 |
| UI mong đợi | Sau Room commit: “Đã lưu trên thiết bị”; trước ACK: “Chờ đồng bộ” |

Mục tiêu của CI **không** phải upload database chứa ghi chú hoặc request body. Bằng chứng đúng cần cho biết test nào fail, assertion mong đợi/thực tế, screenshot **với dữ liệu giả**, phiên bản APK đã chạy, và tiến trình chạy có tạo ra các file đó hay không.

### 1.2. Một run CI khác một lần test trên thiết bị

Trong bài, **CI run** là một lần kích hoạt workflow, có thể gồm nhiều **jobs** và nhiều **attempts** khi người dùng bấm Re-run. Một job unit test có thể chạy trên host JVM; một job instrumented test cần emulator. Không phải mọi file trong cùng run đều là từ cùng một job:

```text
CI run R=8123456789, attempt=2, commit=abc123...
│
├── Job build-and-unit-test (Linux host)
│   ├── app-debug.apk
│   ├── app-debug-androidTest.apk (nếu assembleDebugAndroidTest)
│   ├── testDebugUnitTest JUnit XML
│   └── testDebugUnitTest HTML report
│
└── Job connected-ui-test (Android emulator API 35)
    ├── connectedDebugAndroidTest JUnit XML
    ├── connectedDebugAndroidTest HTML report
    ├── image failure từ Compose test (nếu capture thành công)
    └── thông tin emulator/điều kiện test
```

**Quy ước:** R, attempt, commit và tên package đều là ví dụ. Khi triển khai, phải dùng **các giá trị do hệ thống CI cung cấp**, không điền ngẫu nhiên một commit SHA rồi coi đó là build provenance. Một bài test được chạy lại **khác attempt** dù commit có thể không đổi; chúng ta cần phân biệt hai lần chạy.

## 2. Những loại bằng chứng cần giữ và câu hỏi chúng trả lời

Không phải file nào có chữ “report” cũng mang cùng thông tin. Chọn artifact theo **điều cần tái hiện**.

| Artifact | Nguồn thường gặp | Giá trị điều tra | Hạn chế/rủi ro |
| --- | --- | --- | --- |
| **JUnit XML (unit)** | `testDebugUnitTest` | Test case/class, duration, failure/error/skip. | Failure message/system-out có thể chứa dữ liệu nhạy cảm. |
| **HTML unit-test report** | Gradle test reports | Đọc nhanh failures và stack traces. | Có thể nhúng nội dung assertion hoặc output. |
| **JUnit XML (instrumented)** | `connectedDebugAndroidTest` | Kết quả test thật trên emulator, device info tùy runner. | Đường dẫn/format phụ thuộc AGP, device, plugin. |
| **HTML Android-test report** | AGP connected test report | Điều hướng test suite và failures. | Không tự chứa screenshot nếu test không đưa vào. |
| **Ảnh lúc failure** | Compose test tự chụp | UI tại thời điểm assertion thất bại, layout/semantics. | Có thể hiện ghi chú/ảnh, token hoặc notification. |
| **Debug APK** | `assembleDebug` | Binary ứng dụng để cài và thử lại. | Debug flags/endpoint, chưa phải release đã ký để phát hành. |
| **AndroidTest APK** | `assembleDebugAndroidTest` | Binary test dùng với APK ứng dụng để chạy instrumented test. | Phải tương thích đúng app/build/test runner. |
| **AAB** | `bundleRelease` hoặc variant tương ứng | Gói phân phối qua Google Play, tạo APK sets theo thiết bị. | **Không** cài bằng `adb install some.aab`. |
| **ProGuard/R8 mapping** | Release minify output (nếu bật) | Giải mã stack trace của đúng binary. | Tiết lộ chi tiết implementation; quản trị quyền/retention riêng. |
| **Run manifest/provenance** | Pipeline tạo | Gắn build với commit/run/attempt/variant/checksum. | Manifest không tự bảo đảm toàn bộ chuỗi tin cậy nếu có thể bị sửa. |
| **Log đã lọc** | Test-only diagnostics | Sự kiện kỹ thuật trước/sau failure. | Không đưa raw logcat/HTTP body vào mặc định. |

### 2.1. Artifact khác với test assertion

Ví dụ test Kotlin:

```kotlin
assertEquals(
    "Chờ đồng bộ",
    actualSyncStatus
)
```

Nếu assertion fail, **JUnit XML** ghi test thất bại và message. Ảnh có thể bổ sung tình trạng UI, nhưng không thay được **test verdict**. Tệp `app-debug.apk` giúp chạy lại nhưng cũng không nói test đã PASS. Kho lưu artifact **không phải nơi quyết định kết quả**; CI job phải giữ nguyên mã thoát và trạng thái thất bại của test.

### 2.2. Có file không đồng nghĩa nó thuộc đúng run

Một file tên `app-debug.apk` có thể là:

- APK build ở commit trước bị cache nhầm.
- APK build ở job khác nhưng cùng tên.
- APK của flavor khác (staging/production).
- Debug APK đã được chỉnh sau khi test chạy.
- APK từ attempt 1, còn XML từ attempt 2.

Để kết nối, ghi **SHA-256**, variant, commit SHA, run ID và attempt của **từng job**. Không chỉ đặt tên file “latest.apk”. Nếu bằng chứng bị chắp vá giữa các lần chạy, kết luận tái hiện là **INCONCLUSIVE**.

### 2.3. Báo cáo không tự động chụp màn hình

Chạy `connectedDebugAndroidTest` **thường tạo báo cáo kết quả**, nhưng **không nên mặc định** Android Gradle Plugin sẽ cung cấp một PNG của mọi test thất bại. Test hoặc test runner cần **chủ động chụp và ghi ảnh** ở nơi có thể lấy được, sau đó script CI kéo ảnh về máy host. Nếu chỉ gọi `captureToImage()` mà không ghi Bitmap ra file, ảnh sẽ không tồn tại để upload.

## 3. Mô hình liên kết bằng chứng của từng run

Một tên artifact dễ đọc có thể mang:

```text
notes-build-unit-8123456789-a2
notes-android-ui-api35-8123456789-a2
notes-release-aab-8123456789-a2
```

`8123456789` là run ID, `a2` là run attempt 2. **Tuyệt đối không** đưa password, email, note ID thật hoặc tên ghi chú vào tên artifact hay screenshot.

### 3.1. Hai cấp provenance

**Cấp run/job:** commit, branch/ref, workflow name, run ID/attempt, runner OS, Java/Gradle/AGP, Android API/emulator image, biến thể build.

**Cấp từng file:** đường dẫn tương đối, loại artifact, byte size, SHA-256, nguồn tạo (Gradle task/test case) và tình trạng file có mặt/thiếu.

Nhờ vậy khi một UI test hỏng, ta có thể hỏi: ảnh lỗi thuộc **run attempt nào**, APK trong job đó có **checksum gì**, JUnit XML có **đúng test failure** hay không, và có thể tải xuống cùng bộ để tái hiện.

### 3.2. Test status cần tách khỏi artifact-upload status

| Trạng thái test | Trạng thái upload | Kết luận pipeline |
| --- | --- | --- |
| PASS | PASS | Có evidence và test đạt. |
| FAIL | PASS | **Test vẫn FAIL**, evidence có thể xem lại. |
| PASS | FAIL | Kết quả test có thể đạt, nhưng **thiếu evidence bắt buộc**; tùy policy job phải FAIL. |
| FAIL | FAIL | Test FAIL và điều tra khó hơn; không che mất lỗi. |
| NOT RUN | PASS một số file build | **Không đánh PASS cho test chưa chạy**; build APK không chứng minh chạy test. |
| CANCELLED | Có một phần files | Ghi cancelled/partial; không ghép file còn thiếu thành run PASS. |

**Phân biệt trách nhiệm:** reporter có thể ghi “Có 12/13 test pass”, artifact uploader chỉ báo “Upload finished”, còn **CI gate** phải dùng test result/exit code. Đừng đặt một `continue-on-error: true` bừa bãi cho bước test rồi dùng thành công upload để kết thúc workflow xanh.

### 3.3. Thời hạn lưu là một phần của bằng chứng

Các test chạy nhiều lần mỗi ngày có thể tạo hàng GB APK, ảnh và reports. Chính sách nên tách:

- **PR/branch thông thường:** ví dụ giữ 7 ngày để reviewer triage, tùy chính sách tổ chức.
- **Main/nightly:** có thể giữ lâu hơn nếu cần theo dõi regression.
- **Release build:** AAB/mapping/provenance cần lưu theo quy trình phát hành và yêu cầu điều tra crash dài hạn, với quyền truy cập hạn chế.

Con số **7 ngày chỉ là ví dụ chính sách**, không phải giá trị luôn được mọi kho artifacts cho phép. Kiểm tra quota và mức retention của nền tảng/đơn vị. Tắt lưu vô thời hạn không phải cách duy nhất giữ bằng chứng; có thể phân biệt artifacts thường và bản release cần lưu trữ chính thức.

## 4. Đường dẫn báo cáo và tệp ứng dụng của một dự án Android

Giả sử module tên `app`, build variant `debug`, các đường dẫn phổ biến sau được tạo **sau khi đúng task đã chạy**. Đường dẫn có thể khác theo **Android Gradle Plugin, Gradle version, device name, flavor, test runner hoặc cấu hình reports**; hãy kiểm tra outputs thực của dự án thay vì copy một path rồi coi luôn tồn tại.

| Task / nguồn | Đường dẫn thường gặp trên host runner |
| --- | --- |
| `:app:testDebugUnitTest` | `app/build/test-results/testDebugUnitTest/*.xml` |
| HTML local unit test | `app/build/reports/tests/testDebugUnitTest/` |
| `:app:assembleDebug` | `app/build/outputs/apk/debug/app-debug.apk` |
| APK metadata | `app/build/outputs/apk/debug/output-metadata.json` |
| `:app:assembleDebugAndroidTest` | `app/build/outputs/apk/androidTest/debug/app-debug-androidTest.apk` (tên thực cần kiểm tra) |
| `:app:connectedDebugAndroidTest` | `app/build/outputs/androidTest-results/connected/` |
| HTML connected test | `app/build/reports/androidTests/connected/` |
| `:app:bundleRelease` (nếu cấu hình release) | `app/build/outputs/bundle/release/app-release.aab` |
| R8 mapping (nếu có minify) | `app/build/outputs/mapping/release/mapping.txt` |
| Screenshot test tự sinh | **Không có path chuẩn duy nhất**: phụ thuộc code test và script copy về host. |

### 4.1. Vì sao test output có thể không tồn tại?

Một XML report không xuất hiện **không tự chứng minh suite PASS hay FAIL**. Có thể:

- Task chưa chạy vì build/compilation lỗi trước đó.
- Test task bị skip hoặc không có test nào được discover.
- Emulator chưa khởi động/không có thiết bị, instrumented test chưa bắt đầu.
- Runner chết do timeout/OOM trước khi Gradle flush report.
- Plugin/variant/đường dẫn đầu ra khác với path script đang quét.
- File nằm trên **emulator**, nhưng CI upload chỉ nhìn vào filesystem **host**.

**Policy tốt:** nếu một suite bắt buộc đã được yêu cầu chạy mà không tạo báo cáo, trạng thái của suite là **NOT RUN / INFRA FAILURE / EVIDENCE MISSING** tùy bằng chứng, **không tự coi 0 tests = PASS**.

### 4.2. Gradle/AGP cấu hình mẫu

```kotlin
// app/build.gradle.kts — trích đoạn, cần chỉnh theo project thực.
android {
    defaultConfig {
        // Runner test cần có dependency androidx.test:runner tương ứng.
        testInstrumentationRunner =
            "androidx.test.runner.AndroidJUnitRunner"
    }

    testOptions {
        unitTests {
            isIncludeAndroidResources = true
        }
    }
}
```

`isIncludeAndroidResources` chỉ cần cho các local tests dùng Android resources qua test framework thích hợp; không bắt buộc cho mọi JUnit test. Trước khi tạo workflow, dự án phải tự build được test tasks và có dependencies Compose UI test/AndroidX Test/Room cần thiết.

### 4.3. Những file không nên upload mặc định

Không đưa toàn bộ `app/build/` vào artifact vì nó có thể chứa caches, intermediates, compiler arguments, keystore debug tự tạo, log từ plugins hoặc dữ liệu test không được review. Cũng không tự upload toàn bộ thư mục Android SDK/Gradle cache.

Chỉ chọn **đường dẫn cụ thể được allowlist**: JUnit XML/HTML, APK/AAB phù hợp, manifest/checksum, ảnh test **có dữ liệu giả**. Khi thêm đường dẫn mới, review cả **nội dung có thể chứa thông tin nhạy cảm** và **dung lượng/retention**.

## 5. Chụp ảnh lỗi Compose: tạo ra tệp thật, không chỉ Bitmap

Một ảnh hữu ích cho thất bại UI cần được chụp **gần thời điểm assertion fail**, có tên tệp rõ và được lưu vào nơi script CI có thể tìm. Nhưng test **không nên chụp và chia sẻ nội dung ghi chú của người dùng thật**. Trong CI sử dụng database/identity **giả**, screenshot chỉ phục vụ test; không tự kích hoạt ảnh trên ứng dụng production.

### 5.1. Chuẩn bị Compose test có fixture giả

Giả sử `MainActivity` trong biến thể test khởi động vào route chỉnh sửa `note-42`, với các testTag:

| testTag | Phần tử | Giá trị dùng trong bài |
| --- | --- | --- |
| `note-save-button` | Nút lưu | “Lưu” |
| `note-body-input` | Ô nhập | Chỉ nội dung giả |
| `note-save-status` | Thông báo lưu local | “Đã lưu trên thiết bị” sau Room commit |
| `note-sync-status` | Trạng thái đồng bộ | “Chờ đồng bộ” trước server ACK |

Fixture có thể được tạo qua dependency injection dành riêng cho instrumented test hoặc bước test setup được kiểm soát. **Không** dùng một bản backup ghi chú cá nhân để tạo fixture cho CI. Mọi assertion cũng nên nhắc lại expected bằng dữ liệu giả hoặc mã trạng thái thay vì chèn body thật vào thông báo failure.

### 5.2. Ví dụ test chụp ảnh khi assertion lỗi

```kotlin
// src/androidTest/java/com/example/notes/OfflineSaveUiTest.kt
package com.example.notes

import android.content.Context
import android.graphics.Bitmap
import androidx.compose.ui.test.assertTextContains
import androidx.compose.ui.test.junit4.createAndroidComposeRule
import androidx.compose.ui.test.onNodeWithTag
import androidx.compose.ui.test.onRoot
import androidx.compose.ui.test.captureToImage
import androidx.compose.ui.test.performClick
import androidx.compose.ui.graphics.asAndroidBitmap
import androidx.test.core.app.ApplicationProvider
import java.io.File
import org.junit.Before
import org.junit.Rule
import org.junit.Test

class OfflineSaveUiTest {
    @get:Rule
    val composeRule =
        createAndroidComposeRule<MainActivity>()

    private fun imageFile(): File {
        val context =
            ApplicationProvider.getApplicationContext<Context>()
        val directory = File(
            context.filesDir, "test-evidence"
        ).apply { mkdirs() }
        return File(directory, "editor_sync_failure.png")
    }

    @Before
    fun removeOldScreenshot() {
        // Tránh nhặt nhầm ảnh từ test run trước.
        imageFile().delete()
    }

    private fun captureFailureScreenshot() {
        val bitmap = composeRule.onRoot()
            .captureToImage()
            .asAndroidBitmap()
        val destination = imageFile()
        destination.outputStream().use { output ->
            check(bitmap.compress(
                Bitmap.CompressFormat.PNG,
                100,
                output
            ))
        }
    }

    @Test
    fun savingOfflineShowsLocalSavedState() {
        try {
            // Test fixture đã tạo account/note giả, mạng ở trạng thái
            // offline do test fake/fixture kiểm soát.
            composeRule.onNodeWithTag("note-save-button")
                .performClick()
            composeRule.onNodeWithTag("note-save-status")
                .assertTextContains("Đã lưu trên thiết bị")
            composeRule.onNodeWithTag("note-sync-status")
                .assertTextContains("Chờ đồng bộ")
        } catch (failure: Throwable) {
            // Screenshot là bằng chứng phụ; thất bại khi chụp
            // KHÔNG được che exception gốc.
            runCatching { captureFailureScreenshot() }
            throw failure
        }
    }
}
```

**Đây là ví dụ cần tích hợp vào dự án thật:** cần khai báo `MainActivity`, Compose dependencies, test runner, testTags, fixture fake và cơ chế điều khiển mạng phù hợp. Kiểm tra API `captureToImage()/asAndroidBitmap()` đúng phiên bản Compose UI test đang khóa. Không dùng screenshot assertion như phương án kiểm tra logic Room commit: test vẫn cần query dữ liệu/transaction riêng khi đó là mục tiêu.

**Lỗi khó phát hiện:** nếu `MainActivity` không mở đúng route hoặc test fail trước khi Compose root xuất hiện, `captureToImage()` cũng có thể fail; code đã giữ **exception gốc**. Vì vậy không bao giờ coi “không có screenshot” là “test đã pass”. Báo cáo JUnit vẫn là bằng chứng test thất bại; ảnh chỉ là phần bổ sung có điều kiện.

### 5.3. Tệp ảnh đang ở đâu?

Trong ví dụ:

```text
Trên emulator, bên trong dữ liệu của target app:
  /data/user/0/com.example.notes/files/
      test-evidence/editor_sync_failure.png

Trên host CI (CHƯA tự có):
  app/build/ci-evidence/screenshots/
      editor_sync_failure.png
```

Chụp `Bitmap` và ghi vào `context.filesDir` **chỉ tạo file ở emulator**. Step `actions/upload-artifact` chạy ở host runner, nên **không** tìm thấy đường dẫn bên trong app sandbox. Cần một bước chuyển file **trước khi emulator kết thúc**. Đây là nơi nhiều workflow nghĩ mình “đã lưu ảnh” nhưng khi tải artifact lại không có gì.

### 5.4. Không chụp toàn màn hình production một cách vô điều kiện

Compose root screenshot có thể chứa title/body, ảnh đính kèm, thông tin tài khoản, notification hoặc các thành phần được render. Trong CI, chỉ cho phép ảnh với **data fixture giả**; khi user thật báo lỗi, thay thế bằng một quy trình chẩn đoán có quyền kiểm soát riêng và review trước khi chia sẻ. Không dùng `Logcat` hoặc database dump để “bù screenshot thiếu” mà chưa xét rủi ro dữ liệu.

### 5.5. Một ảnh không nói được toàn bộ nguyên nhân

Ảnh cho thấy nút “Chờ đồng bộ” nhưng không chứng minh backend đã ACK. Hãy kết hợp:

- JUnit XML: test/assertion nào fail, thời điểm.
- Room test assertions: `localRevision`/`acknowledgedRevision` đã commit đúng không.
- WorkManager test assertions: task enqueued/retried/finished theo kịch bản nào.
- Screenshot: UI hiển thị gì ở thời điểm bắt lỗi.
- APK/checksum: binary nào đã tạo ra hiện tượng.

Điều cần tránh là nhìn một ảnh UI rồi suy ngay “Compose lỗi”; có thể chính Room/outbox/backend chưa đổi trạng thái.

## 6. Chuyển ảnh từ emulator về host mà không làm mất kết quả test

Trong ví dụ, APK **debuggable** cho phép dùng `run-as com.example.notes` từ ADB để đọc file app-private. Trên thiết bị production không debuggable, cách này không được bảo đảm; mục tiêu ở đây là **emulator CI của debug/test variant**.

### 6.1. Script host cho một ảnh có tên cố định

```bash
# Linux runner, chạy khi emulator vẫn đang hoạt động.
mkdir -p app/build/ci-evidence/screenshots

temp="app/build/ci-evidence/screenshots/editor_sync_failure.part"
final="app/build/ci-evidence/screenshots/editor_sync_failure.png"

if adb exec-out run-as com.example.notes \
    cat files/test-evidence/editor_sync_failure.png > "$temp"
then
    if [ -s "$temp" ]; then
        mv "$temp" "$final"
        echo "Captured test screenshot from emulator."
    else
        rm -f "$temp"
        echo "Screenshot was empty."
    fi
else
    rm -f "$temp"
    echo "No screenshot captured for this run."
fi
```

`adb exec-out` lấy stdout binary; dùng `run-as` để truy cập vùng app-private của APK debug, thay vì chmod file nhạy cảm hoặc copy cả thư mục ghi chú sang shared storage. Lệnh này yêu cầu **app đã cài trên emulator**, package name đúng, `run-as` được Android cho phép và test ghi file đúng path. Các điều kiện này có thể khác trên thiết bị OEM hoặc bản release: khi không thoả, dùng test runner/Android test storage API phù hợp thay vì tắt sandbox để đi đường tắt.

Nếu dùng đường lưu khác (ví dụ AndroidX TestStorage, test orchestrator có output dir riêng, scoped external app files), **đổi cả nơi test ghi ảnh lẫn cách host lấy ảnh**. Không chỉ sửa `upload-artifact.path`: upload trên host không thể tự đọc dữ liệu của emulator.

### 6.2. Bảo toàn exit code khi test thất bại

Đây là phần then chốt khi script làm nhiều việc trong cùng step:

```bash
mkdir -p app/build/ci-evidence/screenshots

# Tạm cho script tiếp tục để thu evidence sau khi Gradle test fail.
set +e
./gradlew :app:connectedDebugAndroidTest
test_exit=$?

temp="app/build/ci-evidence/screenshots/editor_sync_failure.part"
final="app/build/ci-evidence/screenshots/editor_sync_failure.png"

if adb exec-out run-as com.example.notes \
    cat files/test-evidence/editor_sync_failure.png > "$temp"
then
    if [ -s "$temp" ]; then
        mv "$temp" "$final"
    else
        rm -f "$temp"
    fi
else
    rm -f "$temp"
fi

# Không để kết quả adb/mv "nuốt" mất lỗi instrumented test.
exit "$test_exit"
```

Nếu test trả exit code **1**, script vẫn trả **1** dù ảnh được copy thành công. Bước upload artifact ở job cần dùng điều kiện chạy sau thất bại; CI gate sẽ giữ FAIL. Nếu `adb exec-out` không lấy được ảnh, screenshot **thiếu** và phải được báo rõ; đừng tạo một PNG rỗng rồi gọi là evidence hợp lệ.

### 6.3. Lấy nhiều ảnh trong một suite

Ví dụ một suite có `editor_failure.png`, `offline_retry_failure.png` và `migration_failure.png`. Tốt hơn là tạo **một allowlist tên tệp từ test code** hoặc test runner, và script kéo lần lượt, không sử dụng lệnh để trích xuất **toàn bộ app-private files**. Tên ảnh nên chứa **test case ID không nhạy cảm**, không chứa note title hoặc account ID thật. Tránh ghi đè lẫn nhau khi nhiều emulator/job chạy song song: mỗi job có folder riêng hoặc artifact name gắn run/attempt/device.

Nếu dùng nhiều Android emulators cùng lúc, xác định **đúng ADB serial** bằng `adb -s "$SERIAL" ...` và liên kết ảnh với thiết bị tương ứng. Không dùng một lệnh `adb pull` mặc định khi có nhiều thiết bị rồi vô tình lấy ảnh của emulator khác.

### 6.4. Kết quả khi thiết bị chết trước bước copy

Khi emulator crash/hang hoặc runner dọn thiết bị trước khi copy:

- JUnit XML/HTML **có thể** đã tồn tại trên host, nhưng không bảo đảm nếu crash quá sớm.
- PNG trong emulator có thể không còn lấy được.
- CI job phải báo lỗi instrumentation/infra phù hợp, không đánh PASS.
- Cần giữ log khởi động emulator/stack trace đã được review phù hợp; không dùng raw system dump của thiết bị có dữ liệu cá nhân.
- Ở lần tái hiện tiếp theo có thể điều chỉnh test storage/capture trước khi dọn emulator.

Một pipeline tốt **báo thiếu evidence một cách trung thực** chứ không thay nó bằng ảnh từ run cũ.

## 7. GitHub Actions mẫu: build, chạy test và lưu bằng chứng dù thất bại

Ví dụ sau có **hai jobs độc lập**: một job build APK và chạy JVM unit tests; một job khác build lại APK/test APK rồi chạy instrumented tests trên emulator. Tách như vậy giúp có kết quả Android UI test ngay cả khi **unit test thất bại**, thay vì để `needs: build_unit` khiến toàn bộ emulator job bị skip.

**Đây là workflow mẫu cần điều chỉnh** cho AGP, Java, Gradle wrapper, emulator API, package name, test fixtures và chính sách action versions của dự án. Các version action dạng `@v4/@v2` là **ví dụ**, hãy kiểm tra release hiện hành và **pin commit SHA của actions** theo chuẩn bảo mật CI của tổ chức khi triển khai thật; không tự khẳng định tag là bất biến.

### 7.1. Workflow YAML có upload sau lỗi

```yaml
# .github/workflows/android-ci-evidence.yml
name: Android CI evidence

on:
  push:
  pull_request:

# Workflow chỉ đọc repository; không cấp quyền ghi không cần thiết.
permissions:
  contents: read

jobs:
  build_unit:
    name: Build and local unit tests
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4

      - uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: "17"

      - uses: gradle/actions/setup-gradle@v4

      - name: Assemble the app and androidTest APKs
        run: |
          ./gradlew :app:assembleDebug :app:assembleDebugAndroidTest

      - name: Verify required app APK exists
        run: test -s app/build/outputs/apk/debug/app-debug.apk

      - name: Run JVM unit tests
        run: ./gradlew :app:testDebugUnitTest

      - name: Create build evidence manifest and checksums
        if: always()
        shell: bash
        run: |
          mkdir -p app/build/ci-evidence
          printf 'commit=%s\nrun=%s\nattempt=%s\njob=%s\n' \
            "$GITHUB_SHA" "$GITHUB_RUN_ID" "$GITHUB_RUN_ATTEMPT" \
            "$GITHUB_JOB" \
            > app/build/ci-evidence/provenance.txt
          if [ -s app/build/outputs/apk/debug/app-debug.apk ]; then
            (
              cd app/build/outputs/apk/debug
              sha256sum app-debug.apk > app-debug.apk.sha256
            )
          fi
          if [ -s app/build/outputs/apk/androidTest/debug/app-debug-androidTest.apk ]; then
            (
              cd app/build/outputs/apk/androidTest/debug
              sha256sum app-debug-androidTest.apk > app-debug-androidTest.apk.sha256
            )
          fi

      - name: Upload JVM test reports
        if: always()
        uses: actions/upload-artifact@v4
        with:
          name: unit-reports-${{ github.run_id }}-a${{ github.run_attempt }}
          path: |
            app/build/test-results/testDebugUnitTest/
            app/build/reports/tests/testDebugUnitTest/
          if-no-files-found: warn
          retention-days: 7

      - name: Upload debug app and test binaries
        if: always()
        uses: actions/upload-artifact@v4
        with:
          name: debug-binaries-${{ github.run_id }}-a${{ github.run_attempt }}
          path: |
            app/build/outputs/apk/debug/app-debug.apk
            app/build/outputs/apk/debug/app-debug.apk.sha256
            app/build/outputs/apk/debug/output-metadata.json
            app/build/outputs/apk/androidTest/debug/*.apk
            app/build/outputs/apk/androidTest/debug/*.apk.sha256
            app/build/ci-evidence/provenance.txt
          if-no-files-found: warn
          retention-days: 7

  android_ui:
    name: Connected Compose UI tests (API 35)
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4

      - uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: "17"

      - uses: gradle/actions/setup-gradle@v4

      - name: Assemble for emulator tests
        run: |
          ./gradlew :app:assembleDebug :app:assembleDebugAndroidTest

      - name: Run emulator tests and copy screenshots
        uses: reactivecircus/android-emulator-runner@v2
        with:
          api-level: 35
          target: google_apis
          arch: x86_64
          profile: pixel_5
          disable-animations: true
          script: |
            mkdir -p app/build/ci-evidence/screenshots
            set +e
            ./gradlew :app:connectedDebugAndroidTest
            test_exit=$?

            temp=app/build/ci-evidence/screenshots/editor_sync_failure.part
            final=app/build/ci-evidence/screenshots/editor_sync_failure.png
            if adb exec-out run-as com.example.notes \
              cat files/test-evidence/editor_sync_failure.png > "$temp"
            then
              if [ -s "$temp" ]; then
                mv "$temp" "$final"
              else
                rm -f "$temp"
              fi
            else
              rm -f "$temp"
            fi
            exit "$test_exit"

      - name: Create emulator run manifest and APK checksum
        if: always()
        shell: bash
        run: |
          mkdir -p app/build/ci-evidence
          printf 'commit=%s\nrun=%s\nattempt=%s\njob=%s\napi=35\n' \
            "$GITHUB_SHA" "$GITHUB_RUN_ID" "$GITHUB_RUN_ATTEMPT" \
            "$GITHUB_JOB" \
            > app/build/ci-evidence/provenance.txt
          if [ -s app/build/outputs/apk/debug/app-debug.apk ]; then
            (
              cd app/build/outputs/apk/debug
              sha256sum app-debug.apk > app-debug.apk.sha256
            )
          fi
          if [ -s app/build/outputs/apk/androidTest/debug/app-debug-androidTest.apk ]; then
            (
              cd app/build/outputs/apk/androidTest/debug
              sha256sum app-debug-androidTest.apk > app-debug-androidTest.apk.sha256
            )
          fi

      - name: Upload connected test reports
        if: always()
        uses: actions/upload-artifact@v4
        with:
          name: ui-reports-api35-${{ github.run_id }}-a${{ github.run_attempt }}
          path: |
            app/build/outputs/androidTest-results/connected/
            app/build/reports/androidTests/connected/
            app/build/ci-evidence/provenance.txt
          if-no-files-found: warn
          retention-days: 7

      - name: Upload failure screenshots when present
        if: always()
        uses: actions/upload-artifact@v4
        with:
          name: ui-screenshots-api35-${{ github.run_id }}-a${{ github.run_attempt }}
          path: app/build/ci-evidence/screenshots/*.png
          if-no-files-found: ignore
          retention-days: 7

      - name: Upload APKs from the job that ran UI tests
        if: always()
        uses: actions/upload-artifact@v4
        with:
          name: ui-tested-apks-api35-${{ github.run_id }}-a${{ github.run_attempt }}
          path: |
            app/build/outputs/apk/debug/app-debug.apk
            app/build/outputs/apk/debug/app-debug.apk.sha256
            app/build/outputs/apk/androidTest/debug/*.apk
            app/build/outputs/apk/androidTest/debug/*.apk.sha256
            app/build/ci-evidence/provenance.txt
          if-no-files-found: warn
          retention-days: 7
```

### 7.2. Vì sao hai jobs đều build APK?

`build_unit` và `android_ui` chạy trên **máy runner khác nhau**, không dùng chung filesystem. Mỗi job có Gradle tasks và output riêng. APK trong job build/unit **có thể** khác bit với APK ở emulator job vì cấu hình, thời điểm build, nondeterminism hoặc thay đổi môi trường. Khi tái hiện lỗi UI, ưu tiên **APK được lưu từ chính job đã chạy UI test** và đối chiếu checksum.

Nếu muốn dùng **chính xác một binary cho cả nhiều jobs**, thiết kế một build job tạo APK/test APK và phát artifact immutable, các jobs test **download và cài đặt đúng checksum ấy**. Điều này cần kiểm soát cách Gradle connected test chọn APK và version/cấu hình test package; không chỉ download một APK rồi vẫn chạy Gradle task tự build lại mà tuyên bố đã test binary được chia sẻ.

### 7.3. Vì sao dùng hai bước upload XML và ảnh?

Các XML/HTML reports có thể có dù không có screenshot. Screenshot **chỉ có khi code test chụp và copy được**. Đặt riêng:

- **Report artifact:** `if-no-files-found: warn` vì nếu test chưa chạy, phải thấy dấu hiệu missing report trong log; CI run đã FAIL ở build/runner step tương ứng. Trong pipeline có yêu cầu coverage bắt buộc, có thể bổ sung step kiểm tra sự hiện diện của XML.
- **Screenshot artifact:** `if-no-files-found: ignore` vì nếu tất cả test PASS, không nhất thiết có PNG. Nếu test FAIL nhưng không có PNG, báo **ảnh thiếu**, không đánh rằng test PASS.
- **APK artifact:** vẫn upload khi unit/UI test fail nếu build thành công, giúp tái hiện binary.

Nếu một artifact bắt buộc theo chính sách mà không có file, dùng **gate riêng** để đánh dấu failure/infra failure, thay vì để đường dẫn rỗng bị nuốt âm thầm.

### 7.4. Các trường hợp workflow cần tùy biến

1. **Product flavors:** task/đường dẫn thành `assembleStagingDebug`, `testStagingDebugUnitTest`, `connectedStagingDebugAndroidTest`... Đừng để glob upload nhầm APK production cùng folder.
2. **Nhiều thiết bị:** dùng matrix API level/device, gắn `api-<level>` và loại thiết bị vào tên, tránh overwrite artifact.
3. **KSP/KAPT hoặc phiên bản Java khác:** dùng toolchain đúng theo Gradle/AGP của dự án, không giả định mọi project chạy được Java 17.
4. **Android Test Orchestrator:** mỗi test có thể chạy trong process riêng và cần chính sách gom screenshots/fixtures phù hợp.
5. **Signing/release:** không cấp keystore production cho untrusted pull requests; phát hành dùng job protected riêng.
6. **CI không có acceleration hoặc emulator runner gặp lỗi:** báo infra failure, không tự skip connected tests rồi đánh workflow xanh.

### 7.5. Không coi action version trong ví dụ là tiêu chuẩn cố định

Action names/versions, API image và đường dẫn AGP có thể thay đổi. Workflow production cần xác nhận:

- Action ở version được tổ chức phê duyệt, tối thiểu permissions.
- Tác giả/nguồn action tin cậy; pin commit SHA khi khả thi.
- Android SDK image được cài và được Gradle sử dụng đúng.
- Gradle wrapper đáng tin và dependencies có version/lock phù hợp.
- Không chạy workflow từ untrusted PR code với quyền truy cập secret signing/Play Publishing.

Với tác vụ thực tế, test workflow trên một repository mẫu/nhánh an toàn trước khi bật upload trên toàn bộ pull requests.

## 8. Giữ trạng thái FAIL mà vẫn thu được báo cáo

Đây là lỗi workflow có hậu quả lớn nhất: upload được XML/PNG nhưng commit được đánh dấu **PASS dù Android tests đã fail**.

### 8.1. Mẫu sai: nuốt lỗi test

```bash
# SAI: bỏ qua mã lỗi nên shell step có thể exit 0.
./gradlew :app:connectedDebugAndroidTest || true

# SAI: exit code cuối có thể là của lệnh copy/echo,
# không còn là exit code gốc của Gradle.
./gradlew :app:connectedDebugAndroidTest
echo "Tests finished"
```

Trong đoạn thứ hai, nếu shell không có `set -e` hoặc hành vi fail-fast tương đương, lệnh `echo` có thể là status cuối. Trong GitHub Actions, mặc định shell runner có xử lý lỗi tùy shell; nhưng **đừng dựa vào sự may mắn của shell config** khi tự dùng `set +e` hay lệnh phức tạp.

### 8.2. Mẫu đúng: lưu exit code và khôi phục nó

```bash
set +e
./gradlew :app:connectedDebugAndroidTest
gradle_status=$?

# Bước thu ảnh có thể fail mà không che kết quả gốc.
if [ -s app/build/ci-evidence/screenshots/editor_sync_failure.png ]; then
    echo "Screenshot captured."
fi

exit "$gradle_status"
```

Trên workflow mẫu, step emulator-runner có script như vậy. Khi test fail, step bị đánh dấu thất bại nhưng **các bước `if: always()` vẫn có cơ hội chạy để upload reports**. **Không** phải mọi loại lỗi runner bị kill/cancel/hết thời gian đều bảo đảm after-steps chạy; các trường hợp đó phải được ghi **partial/missing evidence**.

### 8.3. Điều kiện upload trong CI

| Điều kiện | Nên chạy upload? | Kỳ vọng |
| --- | --- | --- |
| Test PASS | Có | Reports/APK/manifest, screenshot chỉ khi chủ động có. |
| Assertion FAIL | **Có** | XML/HTML và screenshot nếu chụp được. |
| Test crash | **Có nếu runner còn hoạt động** | XML có thể thiếu/partial, giữ dấu lỗi. |
| Build/compile FAIL | Có thể upload evidence đã có | APK có thể chưa tồn tại; không tự tạo artifact giả. |
| Step bị skip | Ghi NOT RUN | Không suy test PASS từ artifacts khác. |
| Job bị cancel/OOM/hạ máy | Không bảo đảm after-steps | Ghi tình trạng thiếu evidence và xem logs nền tảng CI. |

### 8.4. Phân biệt `always()` với “lúc nào cũng thành công”

Trong GitHub Actions, `if: always()` cho phép một step được xét chạy ngay cả khi step trước fail. **Nó không sửa exit code của test**, không bảo đảm runner còn sống và không chứng minh file tồn tại. Trong một số kịch bản cancellation/hung runner, có thể cần điều kiện `!cancelled()` hoặc quy trình cleanup riêng theo policy; phải test tình huống thật thay vì khẳng định artifacts luôn được tạo.

**Đặc biệt:** nếu `upload-artifact` trả thành công nhưng không có XML vì `if-no-files-found: ignore`, “upload success” chỉ nói step hành động không lỗi, không nói suite đã chạy. Một CI gate tốt đối chiếu test task status, test count và required files.

### 8.5. Chặn trường hợp “không có test nào chạy” nhưng workflow xanh

Một ví dụ gate sau test task:

```bash
# Ví dụ trên host Linux, chỉ áp dụng khi task này bắt buộc
# và XML path đúng với AGP/Gradle của dự án.
dir="app/build/test-results/testDebugUnitTest"
if ! find "$dir" -type f -name '*.xml' -print -quit |
     grep -q .
then
    echo "Missing mandatory JUnit XML reports."
    exit 1
fi
```

Kiểm tra file có mặt **vẫn chưa đủ** để biết suite chạy ít nhất một test: XML có thể chứa tests="0". Với suite bắt buộc, parse JUnit XML bằng một parser phù hợp hoặc test runner metadata để kiểm tra `tests > 0` và số `failures/errors/skipped`. **Không** dựa vào tên file hoặc grep một chuỗi ngẫu nhiên trong XML làm bộ xác minh đầy đủ.

### 8.6. Kết quả báo cáo phải nhất quán với cổng merge/release

Khi workflow được đặt là required check cho pull request, một lỗi test phải giữ cổng merge đỏ dù artifact upload hoàn tất. Với phát hành Google Play, **release gate** phải yêu cầu test/build/signing/quality checks đạt theo policy, không lấy “có AAB trong artifacts” làm bằng chứng đã được kiểm thử đúng hoặc sẵn sàng publish.

## 9. Manifest và SHA-256: chứng minh file nào gắn với lần chạy nào

Tên `app-debug.apk` không duy nhất và timestamp của file có thể thay đổi sau khi zip/unzip. Một file cần **dấu vân tay nội dung (SHA-256)** cùng run metadata để người tải về kiểm tra rằng file họ có **trùng byte-for-byte** với file đã lưu của job hay không.

### 9.1. Checksum APK và test APK

```bash
# Chạy trên runner sau khi Gradle tạo các APK, trước upload.
cd app/build/outputs/apk/debug
sha256sum app-debug.apk > app-debug.apk.sha256

# Sau khi tải về, đặt .sha256 cạnh file cùng tên rồi kiểm tra:
sha256sum -c app-debug.apk.sha256
```

Một dòng checksum có dạng **64 ký tự hex + tên file**. Nếu file bị thay đổi dù một byte, phép kiểm tra không đạt. Trong workflow ở mục 7, script tạo checksum cho cả **app-debug.apk** và **app-debug-androidTest.apk** khi từng tệp có mặt; file test APK và checksum riêng được upload cùng job. Không giả định checksum của APK từ job `build_unit` bằng checksum APK ở job `android_ui` nếu chưa so chúng.

**Giới hạn SHA-256:** kiểm tra tính toàn vẹn **so với checksum tham chiếu**. Nếu một kẻ có quyền sửa cả APK **và** file `.sha256`, checksum không phải bằng chứng nguồn gốc đáng tin. Để xác thực supply chain cần quyền CI, artifact signing/attestation hoặc cơ chế provenance được tổ chức thiết lập; chỉ viết `sha256sum` không tương đương ký số.

### 9.2. Run manifest: tối thiểu những trường nào?

Ví dụ **không chứa bí mật**:

```json
{
  "schemaVersion": 1,
  "applicationId": "com.example.notes",
  "variant": "debug",
  "commitSha": "abc123def456...",
  "ciRunId": "8123456789",
  "runAttempt": 2,
  "job": "android_ui",
  "androidApi": 35,
  "testTask": ":app:connectedDebugAndroidTest",
  "testOutcome": "FAILED",
  "artifacts": [
    {
      "kind": "APK",
      "path": "app-debug.apk",
      "sha256": "<64 ký tự hex lấy từ file thật>",
      "bytes": 12345678
    },
    {
      "kind": "SCREENSHOT",
      "path": "editor_sync_failure.png",
      "sha256": "<64 ký tự hex lấy từ file thật>",
      "bytes": 32456
    }
  ]
}
```

**Đây là JSON minh họa, chưa phải manifest được workflow mẫu tự sinh hoàn chỉnh.** Workflow mục 7 tạo `provenance.txt` và checksum APK; muốn có JSON trên phải viết bước sinh metadata có validate file thực. Đặc biệt **không hard-code `testOutcome=FAILED`**; lấy từ kết quả step/Gradle/JUnit mà pipeline quan sát được. Nếu test chưa chạy, dùng trạng thái **NOT_RUN**; nếu báo cáo thiếu, ghi **EVIDENCE_MISSING** thay vì tự ước lượng số tests.

### 9.3. Ví dụ sinh metadata tối thiểu từ CI environment

```bash
# Linux runner của GitHub Actions, chỉ từ biến môi trường CI
# đã được hệ thống cung cấp, không đọc note/user data.
mkdir -p app/build/ci-evidence

printf 'commit=%s\nrun=%s\nattempt=%s\njob=%s\n' \
  "$GITHUB_SHA" \
  "$GITHUB_RUN_ID" \
  "$GITHUB_RUN_ATTEMPT" \
  "$GITHUB_JOB" \
  > app/build/ci-evidence/provenance.txt

apk="app/build/outputs/apk/debug/app-debug.apk"
if [ -s "$apk" ]; then
  sha256sum "$apk" > app/build/ci-evidence/apk.sha256
  wc -c < "$apk" > app/build/ci-evidence/apk.bytes
else
  echo "APK_MISSING" > app/build/ci-evidence/build-evidence-state.txt
fi
```

Các file `apk.sha256`/`apk.bytes` ở ví dụ này là **tùy chọn tăng cường**, không phải file workflow mục 7 đã tự tạo. Đường dẫn ghi trong `apk.sha256` là đường dẫn tại runner; sau khi download có thể cần chạy kiểm tra từ đúng folder hoặc điều chỉnh path một cách có kiểm chứng. **Không** dùng `eval`/script thực thi tên file không tin cậy chỉ để “khôi phục checksum”.

### 9.4. Test report và screenshot cũng cần provenance

Nếu chỉ checksum APK, người dùng vẫn có thể nhầm XML từ attempt 1 với PNG attempt 2. Khi bằng chứng đủ quan trọng, lưu **checksum riêng từng file** và manifest file list, ví dụ:

```text
commit=abc123... ; run=8123456789 ; attempt=2 ; job=android_ui
tests=connectedDebugAndroidTest
apkSHA256=<hash của APK>
junitXmlSHA256=<hash của XML>
screenPNG_SHA256=<hash của PNG nếu có>
```

Với multiple test XML files, tạo danh sách có tên tương đối và checksum cho từng file. **Không dùng “tìm một file *.xml bất kỳ” rồi gắn mọi screenshot vào nó**. Nếu một screenshot từ test thất bại có ID `OfflineSaveUiTest`, tên file/metadata của nó cần chỉ rõ suite/test case tương ứng, không gắn vào test khác chỉ vì cùng job.

### 9.5. SHA, versionCode và signing là ba vấn đề khác nhau

- **Git SHA:** mã nguồn checkout từ commit nào.
- **APK SHA-256:** bytes của tệp ứng dụng nào.
- **`versionCode/versionName`:** metadata app dùng cho phát hành/nâng cấp.
- **Chữ ký APK/AAB:** chứng nhận gói được ký bởi khóa nào trong hệ sinh thái Android.

Hai APK có cùng versionCode **không nhất thiết** có cùng SHA. Cùng commit cũng **không đủ** để nói hai APK giống hệt nếu toolchain, dependency resolution, time/build config khác. Đừng dùng versionName `1.2.3` thay cho artifact checksum khi debug một lỗi chỉ xuất hiện ở một binary.

## 10. Tải xuống, xác minh và tái hiện từ đúng bộ artifact

Sau một run thất bại, người điều tra nên có thể tải được **báo cáo + ảnh + APK của đúng run**, xem test failure và dựng lại điều kiện đủ gần. Trước khi cài binary, phải xác minh rằng artifact đến từ nguồn CI tin cậy, không chỉ tin một file ZIP được gửi qua chat.

### 10.1. Quy trình bằng giao diện

Trên trang run của nền tảng CI:

1. Mở **đúng commit và workflow run**, kiểm tra **attempt** đã chọn.
2. Xem trạng thái job `build_unit` và `android_ui`; xác định suite nào PASS/FAIL/NOT RUN.
3. Tải `ui-reports-api35-R-aN`, mở JUnit XML/HTML để biết test case cụ thể.
4. Nếu có, tải `ui-screenshots-api35-R-aN` và đối chiếu tên ảnh với test failure.
5. Tải `ui-tested-apks-api35-R-aN` từ **chính job android_ui**, không lấy ngẫu nhiên APK “latest”.
6. So commit SHA/run/attempt trong provenance và kiểm tra SHA-256.
7. Cài APK trên **thiết bị test**, tạo fixture giả, chạy lại đúng scenario và ghi rõ nếu kết quả khác.

Việc mở ảnh **chỉ** cho biết trạng thái UI tại lần chụp. Nếu không có APK nhưng có XML, vẫn có thể phân tích assertion nhưng **chưa đủ evidence binary** để bảo đảm tái hiện đúng build.

### 10.2. Ví dụ tải artifact bằng GitHub CLI

```bash
# Ví dụ dùng gh đã đăng nhập và có quyền đọc repo/run.
# Thay ORG/REPO, RUN_ID, ATTEMPT theo thực tế.
gh run download RUN_ID \
  --repo ORG/REPO \
  --name ui-tested-apks-api35-RUN_ID-aATTEMPT \
  --dir evidence/ui-apks

gh run download RUN_ID \
  --repo ORG/REPO \
  --name ui-reports-api35-RUN_ID-aATTEMPT \
  --dir evidence/ui-reports
```

Nếu workflow run có nhiều attempts, hãy kiểm tra CLI/nền tảng có lọc được artifact theo **attempt mong muốn** hay không; tên artifact chứa attempt giúp giảm nhầm nhưng không thay việc xác minh nguồn. Các artifact có thể đã hết retention hoặc người xem thiếu quyền, khi đó không tự đi tìm một APK ngẫu nhiên trên internet để thay thế.

### 10.3. Xác minh và cài đặt APK debug trên emulator thử

```bash
# Với cấu trúc paths chung của workflow mẫu (common root
# thường là app/build). Kiểm tra layout sau khi download thực tế.
cd evidence/ui-apks/outputs/apk/debug
sha256sum -c app-debug.apk.sha256

# Chỉ trên emulator/thiết bị test của bạn và package đúng.
adb devices
adb install -r app-debug.apk
```

Nếu đường dẫn khi giải nén artifact giữ thêm thư mục con, **di chuyển vào đúng folder** chứa APK và checksum rồi mới chạy. Nếu SHA-256 không khớp, **dừng tái hiện bằng file đó**; kiểm tra bạn tải đúng attempt và đường dẫn, không sửa file `.sha256` cho khớp APK chỉ để có kết quả PASS.

**Cảnh báo dữ liệu:** `adb install -r` ghi đè phiên bản app có cùng application ID trên thiết bị, có thể ảnh hưởng dữ liệu test đang có. Chỉ thực hiện trên emulator hoặc thiết bị **chuyên dùng cho kiểm thử**, không cài APK CI không được kiểm chứng lên thiết bị người dùng đang dùng với dữ liệu ghi chú thật.

### 10.4. Chạy lại instrumented test từ cặp APK/test APK

Nếu artifact cũng chứa test APK **tương thích đúng build** và runner của nó:

```bash
# Trong môi trường test, sau khi cd vào outputs/apk/debug
# như mục trên; không dùng thiết bị production.
sha256sum -c app-debug.apk.sha256
(cd ../androidTest/debug && sha256sum -c app-debug-androidTest.apk.sha256)
adb install -r app-debug.apk
adb install -r ../androidTest/debug/app-debug-androidTest.apk

# Tên test package/runner chỉ là cấu hình mặc định minh họa.
adb shell am instrument -w \
  com.example.notes.test/androidx.test.runner.AndroidJUnitRunner
```

Tên package test có thể khác khi `testApplicationId` hoặc runner tùy chỉnh; kiểm tra manifest/build metadata thật. Test cần **fixture setup, fake backend/network, Android API và dữ liệu xác định**, không thể chỉ cài APK rồi mặc nhiên tái hiện tất cả trạng thái WorkManager/Room đã xảy ra trong CI.

### 10.5. AAB không phải APK cài trực tiếp

Với release pipeline:

```text
app-release.aab      → Android App Bundle cho Play/bundletool
app-debug.apk        → APK build debug có thể adb install (theo điều kiện)
app-debug-androidTest.apk → APK chứa test runner
mapping.txt          → Mapping của đúng release minified, không phải app
```

Không chạy `adb install app-release.aab`. Muốn cài local từ AAB cần dùng **bundletool** để tạo APK set/splits tương thích thiết bị rồi cài đúng bộ, hoặc dùng kênh phân phối thử nghiệm phù hợp. AAB cần chữ ký/quy trình phát hành riêng; **lưu AAB trong artifact không chứng minh nó đã được phát hành lên Google Play**.

### 10.6. Tái hiện thất bại cần ghi khoảng cách môi trường

Một báo cáo tái hiện:

| Thành phần | Run CI | Lần thử lại |
| --- | --- | --- |
| Commit/attempt | Cụ thể theo manifest | Phải đối chiếu đúng hoặc nói khác |
| APK SHA-256 | Trong manifest | Phải khớp nếu dùng đúng APK |
| API level | 35 | 35 hoặc nêu sai khác |
| Emulator/device | Pixel 5 giả lập trong ví dụ | Thiết bị/API/ABI tương đương hoặc ghi rõ |
| Account/note | Test fixture `acct-A/note-42` | Reset fixture cùng điều kiện |
| Network/backend | Fake offline → 503 → ACK | Fake kịch bản tương đương |
| Kết quả | Assertion FAIL và ảnh nếu có | PASS/FAIL với ghi chú chênh lệch |

Nếu không thể tái hiện vì thiếu test APK hoặc fake backend, ghi **INCONCLUSIVE** cho mục tiêu tái hiện binary-level; vẫn có thể phân tích JUnit failure có sẵn.

## 11. Bảo mật, quyền truy cập và lưu trữ artifacts

Artifacts là dữ liệu có thể được **tải xuống, giữ lại, chia sẻ và sao chép**. Nếu một screenshot hiện nội dung riêng tư, việc xóa artifact khỏi CI sau vài ngày **không thể thu hồi** tất cả bản sao đã tải xuống. Vì vậy, an toàn phải bắt đầu từ **loại dữ liệu được tạo**, không đợi đến bước upload.

### 11.1. Phân loại những thứ không nên upload mặc định

| Nội dung | Có thể xuất hiện ở đâu? | Quyết định |
| --- | --- | --- |
| Nội dung ghi chú thật | Screenshot, JUnit assertion, HTML report, Compose semantics dump | **Không** đưa vào CI artifact; dùng fixture giả. |
| Email/account ID thật | Logcat, testTag, file name, endpoint URL | Không đưa vào artifact name/report mặc định. |
| Token/cookie/API secret | HTTP interceptor, stack trace, environment dump | **Cấm** xuất; thay bằng status/error code. |
| Raw database `notes.db` | Android test storage/backup/debug support | Không upload mặc định; chứa cả dữ liệu offline chưa sync. |
| Ảnh/file đính kèm | Screenshot, file picker, output snapshots | Chỉ dùng tài nguyên kiểm thử giả hoặc bị thay thế. |
| Keystore production/private signing key | Build agents, secret store | **Không upload dưới bất kỳ hình thức support artifact nào.** |
| `mapping.txt` release | Output R8 | Lưu có giới hạn quyền; có ích cho crash nhưng tiết lộ nội bộ. |
| AAB/APK release signed | Release artifacts | Chỉ trong pipeline protected, không đưa lên PR từ fork bằng secrets. |
| Raw logcat/bugreport/heap dump | Runner, emulator, system | Không mặc định; cần quy trình chẩn đoán riêng và dữ liệu giả. |
| JUnit XML/HTML đã kiểm soát fixture | Host test outputs | Có thể lưu khi review rằng assertion/log không lộ dữ liệu. |
| PNG fail với dữ liệu giả | Emulator/test output | Có thể lưu ngắn hạn, đúng job/run/test case. |

**Bảo mật không đồng nghĩa “ẩn tên file”.** Một artifact có tên `ui-screenshots-safe` vẫn nguy hiểm nếu PNG hiển thị nội dung note thật. Ngược lại, một XML có tên rõ ràng nhưng chỉ chứa fixture giả và message kỹ thuật đã được duyệt có thể phù hợp cho một lần debug.

### 11.2. Pull request từ fork/untrusted code

Code trong một PR chưa tin cậy có thể sửa Gradle scripts, tests, workflow-compatible files và tạo một artifact chứa dữ liệu mà job được phép đọc. Hãy:

1. **Không cấp Play Console credentials, release keystore hoặc token production** cho jobs chạy mã PR chưa được phê duyệt.
2. Áp dụng `permissions: contents: read` hoặc quyền tối thiểu phù hợp.
3. Dùng runners/job môi trường cô lập, không mount credential hoặc thư mục host nhạy cảm vào emulator.
4. Không tải/chạy script lạ từ URL động do PR quyết định bằng shell có secrets.
5. Pin action dependencies theo SHA và quản lý supply chain phù hợp.
6. Không xuất `env`, Gradle properties có secret, `~/.gradle/gradle.properties` hay file signing config vào artifacts.
7. Nếu cần ký release, dùng **workflow protected riêng**, chỉ từ ref/tag đã được kiểm tra và approved environment.

Đừng dùng `pull_request_target` để chạy trực tiếp code PR với secrets nếu chưa xây mô hình cách ly thích hợp. Một build debug để test PR **không** cần production signing credentials.

### 11.3. Quyền xem artifacts và địa chỉ chia sẻ

Kho artifacts của CI thường kế thừa cơ chế quyền repository/workflow, nhưng **không suy rằng tất cả người có thể mở CI đều được phép xem nội dung riêng tư**. Trước khi upload:

- Chỉ lưu file với dữ liệu thử giả.
- Xác định ai có quyền tải từ CI và ai được truy cập qua link/ticket.
- Không đăng public URL có token tải vào issue/chat không kiểm soát.
- Không tự động forward artifacts sang kênh hỗ trợ bên ngoài có quyền rộng hơn.
- Với release AAB/mapping, dùng storage/permissions theo chính sách phát hành.
- Khi hết TTL, dọn artifacts và metadata theo policy, hiểu rằng bên tải đã lưu bản sao có thể còn.

**Nguyên tắc:** chỉ file đã **được phép chia sẻ ở cùng phạm vi** mới nên đi qua bước `upload-artifact`. Upload lên CI không “vô hình” chỉ vì path nằm trong một job.

### 11.4. Retention, quota và tính hữu ích

Giữ quá ít sẽ mất bằng chứng trước khi kỹ sư có thể điều tra; giữ quá nhiều làm tăng rủi ro và chi phí. Phân loại:

| Nhóm | Chính sách minh họa | Lý do |
| --- | --- | --- |
| PR unit/connected reports | 7 ngày | Reviewer thường xử lý sớm; có thể rerun nếu cần. |
| Screenshot failure với fixture giả | 7 ngày | Chỉ phục vụ triage, không phải asset sản phẩm. |
| APK debug từ PR | 7 ngày hoặc ngắn hơn | Có thể chứa debug configs; không phải release asset. |
| Benchmark regression baseline | Theo chu kỳ so sánh hiệu năng | Cần truy nguyên thay đổi nhiều lần chạy. |
| Release AAB/mapping/provenance | Theo release retention riêng, quyền hạn chế | Crash deobfuscation và truy nguyên phân phối. |

Các con số là **đề xuất minh họa**, phải kiểm tra quota/max retention của nền tảng và chính sách tổ chức. Khi vượt quota, có thể giảm ảnh/debug APK ở run PASS, giữ test reports gọn và ưu tiên artifacts của thất bại nghiêm trọng; nhưng nếu một suite bắt buộc cần evidence ở mọi run, không xóa phần đó mà không cập nhật quy trình.

### 11.5. Mapping file không dành cho mọi PR

Nếu bật R8 minification cho release, `mapping.txt` phải **khớp đúng** binary phát hành để giải mã stack trace. Không dùng mapping của commit khác hoặc bản release khác dù cùng versionName. Việc lưu mapping cần:

- Build ID/versionCode và checksum liên hệ.
- Quyền truy cập hạn chế, dài hạn theo nhu cầu crash triage.
- Không đi kèm keystore/private key.
- Không upload bằng bước `path: app/build/**` trong mọi PR.

Lưu ý: **Debug APK thường không có cùng code shrink/obfuscation với release**, nên không thể dùng một screenshot debug test để chứng minh mọi hành vi release đã được test giống hệt.

### 11.6. Dung lượng file và tính toàn vẹn nội dung

Trước khi upload, CI có thể kiểm tra:

- JUnit XML/HTML không rỗng khi suite thực sự chạy.
- APK có dung lượng dương; checksum được tính từ file thật.
- Screenshot là PNG mở được, không phải file `.part` rỗng do copy lỗi.
- Không có raw database/cache/keystore trong đường dẫn allowlist.
- Tổng artifacts trong budget; nếu vượt phải có lỗi cảnh báo hoặc failure policy rõ.

Nếu cần đính kèm nội dung để phân tích sâu, **tạo báo cáo kỹ thuật đã được lọc** thay vì nén cả workspace. Chỉ bật trích xuất system traces sâu trên test device riêng bằng dữ liệu giả.

## 12. Chứng cứ đủ để phân nhánh lỗi Compose, Room và WorkManager

Sổ tay offline-first có nhiều nơi có thể sai. Bản thân ảnh và test report chưa xác định được **root cause**; ta cần thiết kế test assertions và event timeline cho những trường hợp quan trọng.

### 12.1. Chuỗi sự kiện tối thiểu của một lượt Save offline

```text
USER_TAPS_SAVE
      │
      ▼
VIEWMODEL_SAVE_REQUESTED(revisionBefore=7)
      │
      ▼
ROOM_TRANSACTION_COMMITTED(
    note localRevision=8,
    outbox operation O1=PENDING
)
      │
      ▼
UI_SHOWS_LOCAL_SAVED
      │
      ▼
WORK_ENQUEUED(network constraint)
      │
      ├── OFFLINE → vẫn pending, không nói "đã sync"
      │
      └── ONLINE → Worker bắt đầu
                    ├── HTTP 503 → retry theo policy
                    └── BACKEND_ACK(revision=8)
                               │
                               ▼
                           ROOM_ACK_COMMITTED(8)
                               │
                               ▼
                           UI_SHOWS_SYNCED
```

Với dữ liệu thật, **không ghi title/body/HTTP payload** trong báo cáo. Một bộ sự kiện với mã cố định, revision và operation slot test có thể đủ để phân biệt:

- Lỗi **UI:** Room localRev 8/ackRev 8, UI vẫn hiển thị pending dù không còn operation liên quan.
- Lỗi **repository/Room ACK:** server đã ACK 8 nhưng Room vẫn 8/7.
- Lỗi **worker/network:** Room outbox pending, WorkInfo chạy retry/constraint chưa thỏa.
- Lỗi **test setup:** fake backend chưa trả ACK do cấu hình sai, không phải lỗi UI.

Khi có lỗi, JUnit XML phải ghi **assertion trên trạng thái có ý nghĩa**; ảnh có thể giúp đối chiếu UI, còn binary checksum giúp tái chạy. Nếu test chỉ có `assertTrue(true)` rồi chụp ảnh, artifact đầy đủ nhưng **bằng chứng chất lượng thấp**.

### 12.2. Mẫu kết quả JUnit XML đơn giản

```xml
<testsuite name="OfflineSaveUiTest" tests="2"
           failures="1" errors="0" skipped="0">
  <testcase classname="OfflineSaveUiTest"
            name="savingOfflineShowsLocalSavedState">
    <failure type="AssertionError"
             message="Expected local-save state not shown"/>
  </testcase>
  <testcase classname="OfflineSaveUiTest"
            name="pendingOperationRemainsWhenOffline"/>
</testsuite>
```

XML trên là **ví dụ giản lược**, không phải output chính xác do một Gradle/Android test runner vừa tạo. Output thực có thể có `time`, namespaces, escaped XML, stack traces và system-out. Vì vậy phải **dùng parser** và kiểm tra nội dung XML thật thay vì giả định mọi runner dùng một cấu trúc byte-for-byte giống bảng mẫu.

### 12.3. Ca Room migration

Nếu nâng version Room và instrumented migration test thất bại, một bộ evidence:

- JUnit XML: `MigrationTestHelper.runMigrationsAndValidate` hoặc assertion data preservation thất bại.
- Schema version cũ/mới, **mã bước migration** và tên bài test.
- APK/test APK đúng commit/attempt.
- Data fixture **giả** được dùng để tái hiện, ví dụ 3 note và 3 attachment với timestamp 0.
- **Không** upload `notes.db` thật hoặc xuất SQL bind arguments có nội dung note.

Nếu migration fail do đầy disk, emulator/storage info có thể hữu ích, nhưng vẫn cần đối chiếu tính bền của database cũ trong test chuyên dụng. Không kết luận “dữ liệu đã mất” chỉ từ ảnh app treo ở màn loading.

### 12.4. Ca WorkManager retry

Một test nên xác minh:

1. Room đã commit note và outbox trong cùng transaction.
2. Khi offline, worker không tự tạo duplicate operation để “thử lại”.
3. Khi HTTP timeout/503, retry theo policy; timeout **không chứng minh** backend chưa nhận request.
4. Khi ACK revision 8, Room lưu ACK đúng account/note.
5. Khi process restart, app tái tạo UI từ Room và đối soát pending outbox hợp lệ.

Bằng chứng lưu trong report nên là **operation slot**, revision và trạng thái test, không phải bearer token, HTTP body hoặc tên ghi chú của người dùng.

### 12.5. Ca process death khác Activity recreation

Test `ActivityScenario.recreate()` chỉ kiểm tra Activity recreation trong **cùng process**, không chứng minh OS process death. Với system kill thật cần driver hai pha, ghi PID trước/sau và đọc Room trong process mới. CI nếu không chạy được một phép thử process death đúng nghĩa phải ghi **NOT_RUN/INCONCLUSIVE** cho ca đó, không dùng screenshot sau xoay để gắn nhãn “System kill PASS”.

### 12.6. Ảnh màn hình giúp chứng minh điều gì?

| Screenshot | Có thể chứng minh | Chưa thể kết luận |
| --- | --- | --- |
| Editor có “Đã lưu trên thiết bị” | UI render trạng thái đã lưu ở thời điểm ảnh. | Room transaction thật đã commit nếu không có DAO assertion. |
| Sync pill là “Chờ đồng bộ” | Giao diện lúc chụp là pending. | Server đã ACK hay chưa. |
| Màn bị cắt nút Save khi xoay | Layout của viewport đó bị lỗi. | Query Room chậm hay WorkManager lỗi. |
| Dialog permission | UI hiển thị yêu cầu quyền. | Người dùng thật đã cấp quyền vĩnh viễn. |
| Màn crash/blank | UI không hiển thị như mong muốn lúc chụp. | Root cause nếu không có stack/trace kỹ thuật. |

Ảnh càng hữu ích khi đi kèm **test ID, device API, orientation/window size và assertion tương ứng**. Với màn có nội dung thật, không mặc định chia sẻ ảnh ngay cả khi nó rất “đẹp” cho debugging.

## 13. Kiểm thử chính quy trình lưu bằng chứng trong CI

Workflow thu artifacts cũng là code có thể lỗi. Nếu chỉ chạy trong ngày mọi tests PASS, bạn chưa chứng minh đường upload sau một lần assertion FAIL thực sự hoạt động. Nên thiết kế **smoke tests của pipeline** trên nhánh thử an toàn và ghi rõ expected của từng loại thất bại.

### 13.1. Ma trận 26 ca kiểm tra pipeline

| ID | Tình huống | Expected của CI | Bằng chứng cần đối chiếu |
| --- | --- | --- | --- |
| E01 | Build debug thành công, unit PASS | Job build/unit PASS, APK và XML có mặt. | APK byte size, unit report tests>0. |
| E02 | Unit assertion FAIL | Job **FAIL**, vẫn upload XML/HTML. | JUnit failure đúng test ID, mã lỗi Gradle không bị nuốt. |
| E03 | Build compilation FAIL trước unit test | Job FAIL, APK/XML có thể thiếu. | Compilation error, không kết luận unit PASS. |
| E04 | Gradle test task bị SKIPPED | Job có thể chạy tiếp nhưng gate test phải phát hiện NOT RUN. | Task status, report tests count/absence. |
| E05 | Unit test tạo report tests=0 | Không đánh PASS cho suite bắt buộc. | XML tests count=0, explicit gate. |
| E06 | Connected UI test PASS | UI job PASS, Android XML/HTML có mặt. | Test count>0, emulator API, run metadata. |
| E07 | UI assertion FAIL và screenshot chụp được | UI job FAIL, vẫn upload XML và PNG. | Test failure + PNG cùng case/run. |
| E08 | UI assertion FAIL nhưng screenshot capture lỗi | UI job FAIL; ảnh thiếu, XML còn nếu đã flush. | Evidence gap, không tạo PNG rỗng. |
| E09 | UI PASS, không có screenshot | UI job PASS; screenshot artifact có thể không được tạo. | Điều kiện `if-no-files-found: ignore`. |
| E10 | Emulator không boot được | UI job INFRA FAIL, connected report có thể thiếu. | Runner error, không gọi UI tests PASS. |
| E11 | Emulator chết trước khi ADB copy ảnh | UI job FAIL/partial, ảnh có thể mất. | Log runner, report host còn/thiếu. |
| E12 | `adb exec-out` không có quyền `run-as` | Screenshot extraction fail an toàn, test status giữ nguyên. | Không tắt sandbox/không upload file sai. |
| E13 | PNG được copy nhưng có dung lượng 0 | Không xem là ảnh hợp lệ. | Check `-s`, loại file `.part`. |
| E14 | Screenshot còn sót từ run trước | Test setup phải loại bỏ file cũ. | `@Before` xóa file cụ thể, run/attempt metadata. |
| E15 | Nhiều emulators song song | Không ghi đè/nhặt ảnh từ thiết bị khác. | Serial/device ID và artifact naming tách biệt. |
| E16 | Có APK nhưng không có test APK | Build/metadata partial, không tuyên bố có thể rerun instrumented test nguyên dạng. | Danh sách APK và runner manifest. |
| E17 | APK SHA không khớp file tải xuống | Dừng sử dụng binary đó để tái hiện. | `sha256sum -c` FAIL. |
| E18 | Cùng commit nhưng attempt 1/2 | Artifacts không bị trộn. | Run attempt, tên artifact, checksum. |
| E19 | UI APK từ job khác với APK thật đã test | Phải ghi rõ hoặc thay thiết kế để dùng binary đúng. | APK SHA theo từng job. |
| E20 | PR từ fork chưa tin cậy | Không có signing/Play secrets, permission tối thiểu. | Workflow permissions, secret exposure audit. |
| E21 | JUnit assertion message chứa title giả | Review/test privacy, không đưa dữ liệu thật vào artifact. | Scan fixture marker và output file. |
| E22 | Screenshot test render text riêng tư ngoài ý định | Chặn upload cho artifact đó, sửa fixture/capture. | Review PNG thực, không chỉ tên file. |
| E23 | Artifacts hết retention | Tải xuống không còn khả dụng, báo đúng. | Run metadata và policy retention. |
| E24 | Release AAB upload từ protected job | AAB có provenance/version/signing policy đúng. | Release gate, SHA, protected environment. |
| E25 | mapping.txt của release nhầm build | Không dùng mapping sai để deobfuscate. | Version/build ID và mapping checksum. |
| E26 | Workflow upload thành công sau test FAIL | Required check **vẫn đỏ**. | Job conclusion, failure count, artifact links. |

**Cách thực hiện E02/E07 an toàn:** trên nhánh thử, tạo một **assertion cố ý thất bại trên dữ liệu giả**, chạy CI và xác minh report/ảnh xuất hiện, sau đó hoàn tác assertion trong code sản phẩm. Không cố tình fail trên dữ liệu người dùng thật hoặc thay đổi nhánh release đã bảo vệ.

### 13.2. Những con số nào phải có trong báo cáo chạy?

Một summary của run nên chứa:

| Trường | Ví dụ | Cách hiểu |
| --- | --- | --- |
| `runId / attempt` | `8123456789 / 2` | Định danh đúng lần chạy. |
| `commitSha` | `abc123...` | Nguồn checkout. |
| `unitTests` | `120 run / 0 fail / 2 skipped` | Chỉ từ XML/runner thực. |
| `androidTests` | `18 run / 1 fail / 0 skipped` | Cần Android report, không suy từ APK. |
| `screenshots` | `1 PNG / 0 invalid` | Đã copy thành công và kiểm tra file. |
| `debugApk` | `18 MB / SHA...` | Artifact APK từ đúng job. |
| `androidTestApk` | `5 MB / SHA...` | Test binary phù hợp. |
| `jobConclusion` | `FAILURE` | Vẫn fail nếu assertion lỗi. |
| `evidenceStatus` | `COMPLETE/PARTIAL/MISSING` | Mức độ đủ file, **không phải kết quả test**. |

Các số trong bảng là **ví dụ**. Không điền số 120 hoặc 18 vào run summary nếu chưa parse reports thực. Có thể chia evidenceStatus thành `UNIT_REPORT_PRESENT`, `ANDROID_REPORT_PRESENT`, `SCREENSHOT_AVAILABLE`, `APK_VERIFIED` để dễ phân biệt lỗi thiếu file.

### 13.3. Lập trình gate để tránh report bị mất

Phân loại các trường hợp:

```text
Gradle test trả 0
    │
    ├── Có XML và tests>0 → Test pass hợp lệ (nếu failures=0).
    ├── Có XML nhưng tests=0 → Cần xem discovery/gate.
    └── Không có XML → Cần xem test task có chạy không.

Gradle test trả !=0
    │
    ├── Có XML failures>0 → Test failure; upload report.
    ├── Có XML errors>0 → Crash/error; upload report.
    └── Không XML → Compile/infra/timeout? Giữ logs và
                    ghi thiếu evidence, không báo PASS.
```

Với multi-module hoặc nhiều variant, XML ở nhiều folder; để có số test toàn pipeline phải **cộng đúng suite và loại trừ chạy lặp**. Đừng đọc JUnit XML từ một job khác đã chạy trước rồi gắn vào run mới. Có thể dùng plugin report aggregator nhưng vẫn phải kiểm tra nguồn từng test result.

### 13.4. Xác nhận screenshot thuộc đúng test

Một screenshot có tên `editor_sync_failure.png` chưa đủ nếu nhiều test cùng dùng tên đó. Nên thêm **test-case code** hoặc một metadata file **không chứa PII** bên cạnh:

```text
testCase: OfflineSaveUiTest.savingOfflineShowsLocalSavedState
androidApi: 35
process: test-runner
runId: <CI run ID>
attempt: <CI run attempt>
captureReason: ASSERTION_FAILURE
imageSha256: <computed after copy>
```

Nếu test runner đang dùng orchestrator mỗi case một process, metadata cần được tạo trong cùng case hoặc controller giữ liên hệ; không tự dựa vào một singleton giữ “current test” qua nhiều process. Screenshot capture không phải nguồn chân lý cho kết quả test; JUnit vẫn là nơi có assertion.

### 13.5. CI test runtime và giới hạn dung lượng

Ví dụ mỗi run (dùng số giả định):

| Artifact | Kích thước ví dụ |
| --- | ---: |
| debug APK | 18 MB |
| androidTest APK | 5 MB |
| unit XML/HTML | 3 MB |
| Android XML/HTML | 4 MB |
| PNG khi có failure | 2 MB |

Nếu có **25 runs/ngày**, giữ **7 ngày**, và **20%** runs có một ảnh thất bại, dung lượng trung bình trước nén:

\[
(18+5+3+4+0.20\times2)\times25\times7
=30.4\times175
=5{,}320\ \text{MB}.
\]

Đây là **5,32 GB theo đơn vị thập phân**, không phải con số sử dụng thực của GitHub Artifacts; ZIP compression, nhiều jobs, checksums, số screenshots và retention thực có thể làm kết quả khác. Bài tập cuối sẽ yêu cầu tính lại nếu mức failed runs tăng. Nên đo usage thật và chọn TTL/quota thay vì đặt con số không có cơ sở.

### 13.6. Chú ý đường dẫn khi dùng multi-module/flavor

Nếu repo có `:feature:editor`, `:data:database`, `:app` hoặc flavors, nhiệm vụ JVM unit test có thể thuộc nhiều modules, mỗi module có `build/test-results/...` và `build/reports/tests/...` riêng. Một glob kiểu `**/build/test-results/**/*.xml` dễ thu nhiều nhưng cũng có thể kéo artifacts từ module/test không thuộc scope hoặc lưu cache cũ. Tốt hơn:

1. Xác định **danh sách task bắt buộc** cho từng job.
2. Tạo manifest mapping `task → output directory` rõ.
3. Dọn test outputs stale ở đầu job theo cách phù hợp với Gradle build caching.
4. Kiểm tra JUnit XML được tạo trong **lần chạy hiện tại**.
5. Upload **allowlist** đúng module/variant; nếu dùng pattern rộng cần review file list trước upload.

Không dùng path đoán từ tên flavor rồi tuyên bố artifacts không tồn tại nếu AGP đang tạo ở folder khác; hãy kiểm tra task outputs trên dự án thật.

## 14. Những lỗi thường gặp và cách xử lý

| Sai lầm | Vì sao sai | Cách khắc phục |
| --- | --- | --- |
| Chỉ đăng một dòng “Gradle failed” trong PR. | Không có test ID, stack, artifact, version. | Upload JUnit XML/HTML và build metadata. |
| Chỉ upload screenshot, không có JUnit report. | Không biết assertion nào fail, ảnh không có test verdict. | Luôn ưu tiên report; ảnh là bổ sung. |
| Gọi `captureToImage()` mà không ghi file. | Bitmap chỉ tồn tại trong bộ nhớ test. | `Bitmap.compress()` vào file cụ thể và copy lên host. |
| Đặt `upload-artifact.path` trỏ thẳng `/data/user/0/...`. | Runner host không đọc được sandbox emulator. | ADB/test storage copy ảnh ra host trước upload. |
| Chụp sau khi emulator bị tắt. | Ảnh trong bộ nhớ thiết bị không còn lấy được. | Capture/copy trong script khi emulator đang sống. |
| Không xử lý lỗi chụp ảnh trong catch của test. | Lỗi screenshot che mất assertion gốc. | Best-effort capture, rethrow failure ban đầu. |
| Không xóa ảnh ở test setup. | Có thể upload screenshot của lượt trước. | Xóa file cũ có tên xác định ở đầu ca, link run/attempt. |
| Một screenshot file name chung cho mọi test. | Các ca ghi đè nhau và khó liên kết. | Đặt tên theo test case ID/thiết bị, không chứa PII. |
| `adb exec-out` thất bại vẫn giữ file `.part`. | File rỗng/truncated bị nhầm là PNG hợp lệ. | Check command status và `-s`, xóa temp khi fail. |
| Test thất bại nhưng thêm `|| true`. | Job có thể xanh, phá gate chất lượng. | Giữ exit code gốc; upload `if: always()`. |
| Sử dụng `continue-on-error: true` vô điều kiện ở test. | Failure bị báo nhẹ, người xem tưởng PASS. | Chỉ dùng khi policy rõ và có gate riêng; ưu tiên fail thật. |
| Nghĩ `if: always()` bảo đảm mọi file có mặt. | Runner/cancel/oom vẫn có thể chặn upload. | Ghi partial/missing, có chiến lược fallback phù hợp. |
| Đặt `if-no-files-found: ignore` cho mọi artifact. | Không còn phân biệt report bắt buộc bị thiếu. | Report warn/error/gate tùy policy, screenshot optional. |
| Kiểm tra XML tồn tại rồi kết luận test đã chạy. | XML có thể tests=0 hoặc stale. | Parse test count/failure và verify nguồn run/task. |
| Gộp XML unit và instrumented mà không ghi loại. | Không biết lỗi thuộc JVM hay thiết bị thật. | Tách artifacts theo job/test suite/API. |
| Dùng XML của job trước từ workspace cache. | Nhầm kết quả của lần chạy mới. | Verify generated outputs theo run, tránh stale artifacts. |
| Upload `app/build/**` để “lưu đủ”. | Kéo intermediates/cache/secrets/DB giả hoặc thật. | Allowlist đường dẫn cần thiết. |
| Upload APK từ job khác rồi gọi là APK đã test. | Hai build có thể khác bytes. | Giữ APK từ chính UI job hoặc dùng shared immutable build. |
| Dùng tên `latest.apk` mà không có run metadata. | Không biết commit/attempt/version. | Artifact name + provenance + SHA-256. |
| Có SHA nhưng không kiểm tra sau download. | Không phát hiện file sai/corrupt. | `sha256sum -c` trước khi cài. |
| Tin checksum nếu file checksum cũng không tin cậy. | Kẻ sửa cả hai vẫn qua kiểm tra. | Quyền CI + provenance/signing/attestation theo threat model. |
| Trộn attempt 1 và attempt 2. | Ảnh/XML/APK không cùng một lần chạy. | Name artifacts theo run_id+run_attempt. |
| Dùng versionName để chứng minh binary giống. | Cùng versionName có nhiều APK khác bytes. | So APK SHA/variant/signing metadata. |
| Đưa tên ghi chú thật vào screenshot/test name. | Tài liệu CI có thể lộ dữ liệu riêng. | Fixture giả và test case ID không nhạy cảm. |
| JUnit assertion message chứa token/API URL. | XML/HTML lưu secrets rất lâu. | Không log dữ liệu thô; dùng status/enum và fake test data. |
| Upload raw logcat, heap dump hoặc `notes.db` theo mặc định. | Có thể chứa nội dung ghi chú và dữ liệu thiết bị. | Chỉ chọn reports đã review; traces sâu có quy trình riêng. |
| Cho fork PR dùng release keystore hoặc Play token. | Untrusted code có thể lấy secrets. | Tách protected release job và least privilege. |
| Dùng `pull_request_target` để chạy thẳng code PR với secrets. | Rủi ro supply-chain/exfiltration nghiêm trọng. | Thiết kế workflow tách trusted/untrusted rõ ràng. |
| Chọn Java/AGP/emulator API theo ví dụ mà không kiểm tra. | Build không chạy được, artifacts thiếu. | Khóa toolchain/SDK đúng dự án. |
| Giả định every test failure đều tạo screenshot. | Test fail trước Compose root hoặc capture lỗi. | XML là bằng chứng gốc; screenshot optional và gap rõ. |
| Báo “UI process death PASS” vì `recreate()` chạy. | Activity recreation không phải system process kill. | Test hai pha/PID riêng khi cần. |
| Chụp ảnh trên thiết bị thật có note riêng tư. | Có nguy cơ dữ liệu bị chia sẻ sang CI. | Dùng emulator/test fixtures hoàn toàn giả. |
| Cài APK CI lên điện thoại có dữ liệu thật. | `adb install -r` có thể thay app đang dùng. | Chỉ emulator/thiết bị test và đúng signing/ID. |
| Gọi `adb install` với `.aab`. | AAB là bundle, không phải installable APK. | Dùng bundletool/Play test track. |
| Lưu `mapping.txt` không kèm version/build. | Crash deobfuscation sai. | Gắn đúng release artifact/checksum, quyền hạn chế. |
| Upload file release đã ký vào mọi PR. | Phân phối ngoài ý muốn, tăng rủi ro. | Protected release pipeline, approval và quyền xem riêng. |
| Giữ mọi artifact vô hạn. | Tốn storage và mở rộng thời gian phơi nhiễm. | TTL/quota theo loại artifact, đặc biệt PR vs release. |
| Xóa artifact cục bộ rồi nói mọi bản sao đã biến mất. | Người khác có thể đã tải xuống. | Chính sách truy cập/lưu trữ/xóa ở các bên nhận riêng. |
| Xem upload thành công là test PASS. | Phá ranh giới giữa evidence và verdict. | CI gate dựa vào test exit/status và assertions. |

### 14.1. Chẩn đoán khi thiếu artifact

```text
Download không thấy JUnit XML
      │
      ├── Gradle test task có chạy không?
      │      ├── Không → compile/skip/infra error.
      │      └── Có → report path/version/flush/test count?
      │
      └── Bước upload có chạy không?
             ├── Không → if condition/cancel/runner death?
             └── Có → path trên host đúng không?

Download không thấy PNG
      │
      ├── Test có fail ở thời điểm có Compose root không?
      ├── Test đã ghi Bitmap thành file chưa?
      ├── ADB run-as đúng package/debuggable chưa?
      ├── Copy trước khi emulator dừng chưa?
      └── File host có PNG hợp lệ và nằm đúng upload path?

Download thấy APK nhưng SHA không khớp
      │
      ├── Sai artifact/run/attempt/job?
      ├── Giải nén sai path/checksum reference?
      └── File thay đổi sau khi checksum được tạo?
             → Dừng dùng file, xác minh nguồn đáng tin.
```

### 14.2. Phân loại nguyên nhân theo lớp để tránh đổ lỗi nhầm

| Tín hiệu | Lớp nên kiểm tra trước |
| --- | --- |
| XML test fail có expected/actual | Logic ứng dụng hoặc test fixture/assertion. |
| Gradle compile fail, không APK | Toolchain/source/build configuration. |
| Emulator boot fail, không connected report | Hạ tầng/SDK/emulator runner. |
| Android XML có errors/crash | Runtime/lifecycle/dependencies hoặc thiết bị test. |
| APK có, UI test NOT RUN | Test orchestration/discovery/scheduling. |
| Screenshot rỗng, XML vẫn có | Capture/copy đường evidence, chưa phải lỗi app. |
| UI screenshot khác ACK Room fake | Domain state/Flow/Compose, cần thêm assertions. |
| SHA mismatch | Provenance/đường dẫn/artifact integrity. |
| Artifact thiếu sau retention | Kho lưu trữ/chính sách TTL, không suy test không chạy. |

Đừng “sửa” lỗi CI bằng cách đổi test fail thành skip nếu yêu cầu chất lượng vẫn có hiệu lực. Một pipeline minh bạch **có thể thất bại và vẫn cung cấp đủ thông tin** để người tiếp theo xử lý.

### 14.3. Các trường hợp cần nâng cấp quy trình bằng chứng

Khi một lỗi không thể chẩn đoán bằng XML/HTML/PNG/APK:

1. Xác định rõ thiếu gì: network timeline, Room revision, file URI permission hay frame timing.
2. Tái hiện bằng fixture giả trong test environment trước.
3. Bổ sung **event code đã định kiểu** hoặc trace có phạm vi nhỏ, không bật full HTTP BODY logging.
4. Kiểm soát artifact path/quyền/TTL và review trước upload.
5. Gắn evidence mới với commit/run/attempt/test ID.
6. Chạy smoke test cố ý gây lỗi để kiểm tra artifact mới thực sự được tạo.
7. Rà soát ngược: loại evidence không còn dùng để giảm dung lượng/rủi ro.

Mục tiêu không phải tạo một ZIP “mọi thứ trong hệ thống”, mà là một tập file **đủ để giải đáp câu hỏi chẩn đoán**, có thể kiểm tra tính toàn vẹn và không làm lộ dữ liệu người dùng.

## 15. Bài thực hành: quyết định bộ artifact nào thực sự chứng minh lần CI đã chạy

**Đề bài.** Nhóm của bạn xây dựng ứng dụng ghi chú Android `com.example.notes` bằng Kotlin, Compose, ViewModel/Flow, Room và WorkManager. Dự án dùng module `:app`, chạy unit tests trên Linux runner và connected UI tests trên emulator API 35. Mỗi run xuất artifacts sau khi task liên quan chạy; **không có tác vụ tự upload toàn bộ database, logcat hoặc screenshot của người dùng thật**.

### 15.1. Bộ dữ kiện giả dùng chung

| Dữ kiện | Giá trị của đề |
| --- | --- |
| CI | GitHub Actions minh họa |
| Run ID | `8123456789` |
| Attempt đang phân tích | **2** |
| Git SHA | `abc123def456...` (giả) |
| Build variant | `debug` |
| Android emulator | API **35**, test fixture giả |
| Tên test fail | `OfflineSaveUiTest.savingOfflineShowsLocalSavedState` |
| Test JVM ở run cơ sở | **120** tests, **0** fail, **2** skipped |
| Connected UI ở run cơ sở | **18** tests, **1** fail |
| Debug APK | **18 MB** (giả) |
| AndroidTest APK | **5 MB** (giả) |
| Unit reports | **3 MB** (giả) |
| Connected reports | **4 MB** (giả) |
| Screenshot failure khi chụp thành công | **2 MB** (giả) |
| Retention thông thường | **7 ngày** (ví dụ của bài) |

Các ca **A–H độc lập**: mỗi ca bắt đầu lại dữ kiện chung trừ khi ghi rõ một thay đổi trong chính ca đó. Không tự cộng dồn screenshot bị thiếu của ca C với APK bị sai của ca B rồi tính chung một kết quả, vì mỗi ca cần có nguyên nhân và expected riêng.

### 15.2. Ca A — UI test thất bại nhưng upload thành công

Trong job `android_ui`, `connectedDebugAndroidTest` trả **exit code 1** do assertion fail. Runner vẫn còn chạy đủ lâu để kéo `editor_sync_failure.png` về host. Hai bước `upload-artifact` cho XML/HTML và PNG đều thành công; APK debug cũng đã tạo.

**Câu hỏi:**

1. Kết luận đúng của job là **SUCCESS** hay **FAILURE**?
2. Những artifacts nào phải giữ để kỹ sư có thể đọc assertion và xem UI?
3. Script Bash phải làm gì trước bước `adb exec-out` để không nuốt lỗi Gradle?
4. Trong GitHub Actions, vì sao upload step cần `if: always()`?
5. Việc ảnh và XML đều có mặt có tự chứng minh backend đã ACK revision 8 không?

### 15.3. Ca B — APK của job build không trùng APK đã dùng để chạy test

Độc lập với A: job `build_unit` lưu một `app-debug.apk` có checksum **H1**. Job `android_ui` build và chạy UI tests với APK có checksum **H2**. Cả hai cùng commit/variant nhưng **H1 ≠ H2**.

**Câu hỏi:**

1. Có được lấy APK H1 để tuyên bố “đây chính xác là binary UI test đã chạy” không?
2. Khi tái hiện lỗi UI, phải dùng artifact của job nào?
3. Việc versionCode giống nhau giải quyết được chênh lệch H1/H2 không?
4. Nếu muốn một APK dùng chung cho nhiều test jobs, cần thay đổi kiến trúc pipeline ra sao?
5. SHA-256 chứng minh điều gì, và nó **không** chứng minh điều gì?

### 15.4. Ca C — Assert fail trước khi có Compose root

Độc lập với A/B: Activity bị crash trước khi Composable tạo root; JUnit report có `errors=1`. Hàm `captureFailureScreenshot()` không lấy được ảnh, nên folder screenshots trên host trống.

**Câu hỏi:**

1. Có được đánh dấu UI test PASS vì không có ảnh không?
2. XML còn giá trị điều tra không?
3. `if-no-files-found: ignore` cho **screenshot optional** có hợp lý không?
4. Nếu cần ảnh cho lỗi này, phải thay đổi bước test nào hoặc tạo bằng chứng khác ra sao?
5. Nếu cả XML cũng không có, những nguyên nhân hạ tầng nào cần kiểm tra?

### 15.5. Ca D — Trộn artifacts giữa hai attempts

Độc lập với A–C: commit không thay đổi, nhưng người dùng bấm Re-run. Attempt 1 có screenshot fail với UI “Chờ đồng bộ”; attempt 2 có report PASS, không có screenshot. Một người vô tình tải ảnh attempt 1 và XML attempt 2 rồi tạo ticket “test PASS nhưng UI vẫn lỗi”.

**Câu hỏi:**

1. Vì sao kết luận đó không có giá trị?
2. Những trường metadata phải so trước khi đưa hai artifacts vào cùng report?
3. Tên artifact nên chứa yếu tố nào để tránh trộn?
4. Nếu tên file `app-debug.apk` ở hai attempts giống nhau, có thể dùng gì để kiểm tra?
5. Khi không xác định được ảnh thuộc attempt nào, đánh PASS, FAIL hay INCONCLUSIVE cho việc đối chiếu đó?

### 15.6. Ca E — Step báo “success” nhưng không chạy test nào

Độc lập với A–D: `:app:testDebugUnitTest` bị cấu hình sai và không discover test. Pipeline vẫn tạo `app-debug.apk`, step upload binary thành công; một XML còn sót từ cấu hình sai có `tests="0"`.

**Câu hỏi:**

1. Có thể lấy thành công build/upload để kết luận 120 unit tests đạt không?
2. Kiểm tra file XML tồn tại có đủ không?
3. Những số liệu/điều kiện nào bắt buộc để xác minh suite đã chạy?
4. Phân biệt **test FAIL**, **NOT RUN** và **evidence missing** trong ca này.
5. Một gate nên xử lý `tests=0` thế nào nếu policy yêu cầu ít nhất một test?

### 15.7. Ca F — Tính chi phí retention và chọn chính sách

Độc lập với A–E: mỗi run có **18 MB debug APK**, **5 MB test APK**, **3 MB unit report**, **4 MB Android report**. Chỉ **20%** runs có một screenshot 2 MB. Có trung bình **25 runs/ngày**, giữ **7 ngày**, chưa tính nén/overhead và không có artifacts khác.

**Câu hỏi:**

1. Kích thước trung bình mỗi run là bao nhiêu MB?
2. Số runs trong cửa sổ retention 7 ngày là bao nhiêu?
3. Tổng dung lượng ước tính trước nén là bao nhiêu MB và GB thập phân?
4. Nếu tỷ lệ runs có ảnh tăng lên **60%**, tổng sẽ đổi thành bao nhiêu MB?
5. Nêu hai cách giảm chi phí mà **không mất bằng chứng cần thiết khi test FAIL**.
6. Vì sao không nên dùng kết quả tính này như hóa đơn/storage usage chính xác của CI provider?

### 15.8. Ca G — Pull request từ fork muốn dùng signing credentials

Độc lập với A–F: một PR từ fork bổ sung bước `bundleRelease` cần production keystore và Play publishing token, rồi đề xuất upload cả `keystore.jks` “để sau này đối chiếu chữ ký”.

**Câu hỏi:**

1. Có được cấp production secrets cho untrusted PR workflow để build AAB không?
2. `keystore.jks` có phải evidence hợp lệ để upload không?
3. Nên tách workflow debug tests và release như thế nào?
4. Có thể dùng loại file nào để xác minh binary/checksum/signing metadata mà **không lộ private key**?
5. Nêu chính sách quyền và retention cho `mapping.txt` của release.

### 15.9. Ca H — Tải xuống đúng AAB nhưng cố chạy adb install

Độc lập với A–G: pipeline release protected tạo `app-release.aab` và `mapping.txt`. Một kỹ sư tải AAB, kiểm tra checksum thành công rồi chạy `adb install app-release.aab`; lệnh không cài được.

**Câu hỏi:**

1. Tại sao AAB không được cài bằng `adb install` trực tiếp?
2. Cách tái hiện release từ AAB trên emulator/test device nên dùng công cụ hay kênh nào?
3. Việc có AAB và mapping chứng minh app đã được upload/publish lên Google Play chưa?
4. Tại sao mapping phải khớp đúng build phát hành?
5. Ngoài APK/AAB, những bằng chứng gì còn cần nếu muốn khẳng định release đã qua CI gate và có thể truy nguyên?

### 15.10. Đáp án tự đối chiếu

| Ca | Kết luận mong đợi |
| --- | --- |
| A — Status | **FAILURE**; Gradle exit=1 phải được giữ dù upload thành công. |
| A — Evidence | Connected JUnit XML/HTML, screenshot giả nếu có, APK/test APK từ đúng job, SHA/provenance. |
| A — Script | Lưu `test_exit=$?` ngay sau Gradle; copy ảnh rồi `exit "$test_exit"`. |
| A — Upload | `if: always()` giúp bước upload được xét chạy sau test FAIL; không bảo đảm runner sống. |
| A — ACK | Ảnh và XML chưa chứng minh backend ACK; cần domain/Room/backend assertions. |
| B — APK | **H1 không tương đương H2**; dùng APK checksum H2 từ `android_ui` cho binary-level reproduction. |
| B — Shared binary | Build job tạo artifact bất biến, test jobs tải/cài đúng bytes, xác minh checksum thay vì rebuild âm thầm. |
| B — SHA | So toàn vẹn byte với tham chiếu; không tự chứng minh build an toàn nếu checksum cũng bị sửa. |
| C — No screenshot | UI test vẫn **FAIL**; XML errors=1 hữu ích, ảnh là optional/evidence gap. |
| C — Nguyên nhân | Có thể fail trước Compose root, capture không chạy được; xem crash report, runner logs an toàn. |
| C — XML cũng thiếu | Kiểm tra build/runner/emulator boot, report path/timeout/cancellation/flush. |
| D — Attempts | Không trộn attempt 1 với attempt 2; cả report ID/attempt/job/test API và checksum cần nhất quán. |
| D — Không xác định | Đối chiếu **INCONCLUSIVE**, không tạo kết luận “PASS nhưng lỗi UI” từ file khác lần. |
| E — 0 tests | Build/upload không phải test PASS; `tests=0` không đáp ứng policy test bắt buộc. |
| E — Gate | Kiểm tra Gradle task ran, XML parse được, tests count>0, failures/errors/skips phù hợp. |
| E — Phân loại | Test chưa chạy = NOT RUN; file thiếu = EVIDENCE MISSING; assertions fail = TEST FAIL. |
| F — Trung bình | `18+5+3+4+0,20×2=30,4 MB/run`. |
| F — Số runs | `25×7=175`. |
| F — Tổng | `175×30,4=5.320 MB ≈ 5,32 GB` thập phân. |
| F — 60% có ảnh | `18+5+3+4+0,60×2=31,2 MB/run`; tổng **5.460 MB ≈ 5,46 GB**. |
| F — Giảm chi phí | Rút retention PR, chỉ lưu PNG khi fail, tránh upload caches, phân tầng release; vẫn giữ XML/binary theo policy. |
| F — Sai số | Compression, overhead, số jobs/emulators và kích thước file thực khác giả định. |
| G — PR security | Không đưa keystore/Play token vào untrusted PR; protected release job riêng. |
| G — Keystore | Không upload private key; lưu APK/AAB/checksum/signature certificate info phù hợp. |
| G — Mapping | Lưu theo đúng release ID, quyền hạn chế, TTL/retention chính thức. |
| H — AAB | AAB là App Bundle, không cài trực tiếp bằng `adb install`. |
| H — Reproduce | Dùng bundletool tạo/install APK set hoặc qua test track phù hợp. |
| H — Publish | AAB/mapping trong artifacts **không** chứng minh đã phát hành Google Play. |
| H — Traceability | Mapping phải khớp binary; cần test results, gates, artifact SHA, release/signing/version metadata và chứng cứ phát hành riêng. |

### 15.11. Checklist vận hành CI artifacts cho Android

1. **Định nghĩa mỗi loại bằng chứng** và câu hỏi nó trả lời: XML, HTML, ảnh, APK/test APK, AAB, mapping.
2. **Ghi run/attempt/commit/job/variant/API**, không chỉ tên file `latest.apk`.
3. **Giữ kết quả test gốc:** failure phải làm CI gate FAIL dù upload PASS.
4. **Upload sau thất bại:** step `if: always()` phù hợp, biết giới hạn cancellation/runner crash.
5. **Không coi XML thiếu là PASS:** phân biệt compile/infra/not run và parse tests count.
6. **Test fixture giả:** không dùng ghi chú cá nhân/ảnh riêng trong CI.
7. **Chụp ảnh có chủ đích:** Compose `captureToImage` → Bitmap PNG file trong test sandbox.
8. **Copy emulator → host:** ADB/test storage phù hợp khi emulator còn sống; không bỏ quên file trong `filesDir`.
9. **Xử lý ảnh optional:** không giữ file rỗng, không upload ảnh stale, không che exception gốc.
10. **Lưu APK đã test thật:** artifact từ đúng job hoặc shared binary bất biến; checksum trước/sau download.
11. **Phân biệt APK/AAB:** `adb install` chỉ áp dụng cho installable APK; AAB cần bundletool/Play.
12. **Giữ Android test APK** nếu quy trình tái chạy cần đúng test runner.
13. **Review reports:** XML/HTML/stack/semantics có thể chứa data hoặc secrets; dùng allowlist và fake data.
14. **Tối thiểu permissions:** untrusted PR không có release keys hay publishing tokens.
15. **Không upload caches/database/keystore:** paths cụ thể thay vì `app/build/**`.
16. **Bảo vệ mapping release:** đúng binary, quyền xem và retention riêng.
17. **Đặt TTL/quota:** PR artifacts ngắn hạn, release records theo chính sách.
18. **Test pipeline fail path:** tạo assertion fail giả và chứng minh artifacts còn, required check vẫn đỏ.
19. **Ghi evidence gap:** missing PNG/XML/APK rõ ràng, không ghép file từ lần chạy khác.
20. **Tái hiện theo bằng chứng:** so SHA, install trên thiết bị test, dựng fixture và ghi chênh lệch API/device/network.

### 15.12. Tài liệu để đối chiếu với phiên bản công cụ đang sử dụng

- [GitHub Actions — Store and share data with workflow artifacts](https://docs.github.com/en/actions/using-workflows/storing-workflow-data-as-artifacts): upload/download, phạm vi, retention và các giới hạn.
- [GitHub Actions — Workflow syntax](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax): jobs, permissions, điều kiện step, run metadata.
- [GitHub Actions — Security hardening](https://docs.github.com/en/actions/security-for-github-actions/security-guides/security-hardening-for-github-actions): least privilege, secrets và untrusted PR.
- [Android Developers — Test apps on Android](https://developer.android.com/training/testing): các tầng Android testing và instrumentation.
- [Android Developers — Test Compose UI](https://developer.android.com/develop/ui/compose/testing): Compose test semantics và screenshot capture.
- [Android Developers — Android Gradle Plugin](https://developer.android.com/build): tasks, variants, APK/AAB, report outputs.
- [Android Developers — Android App Bundle](https://developer.android.com/guide/app-bundle): AAB và phân phối gói cho thiết bị.
- [Android Developers — Test with Android Gradle Managed Devices](https://developer.android.com/studio/test/gradle-managed-devices): môi trường instrumented tests có thể tái lập.
- [Gradle — Testing in Java & JVM projects](https://docs.gradle.org/current/userguide/java_testing.html): JUnit XML/HTML, task test và reports.
- [Android Developers — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager): kiểm thử tác vụ nền và trạng thái.

**Kết luận:** **lưu báo cáo, ảnh lỗi và tệp ứng dụng làm bằng chứng của lần chạy** là một yêu cầu về **tính tái hiện, tính toàn vẹn và an toàn**, không chỉ là thêm một bước ZIP/upload. Báo cáo JUnit cho biết test nào PASS/FAIL, ảnh Compose cho thấy trạng thái UI với fixture giả, APK/test APK cho phép kiểm tra binary đã chạy, còn commit/run/attempt/checksum nối chúng thành một bộ có thể kiểm chứng. Workflow phải **tiếp tục lưu evidence sau assertion fail nhưng giữ CI gate đỏ**, không gửi dữ liệu ghi chú/secrets, không trộn file giữa jobs/attempts, và phải ghi rõ khi emulator crash hoặc artifact bị thiếu. Khi có đủ những điều kiện này, một lần CI lỗi trở thành một thí nghiệm có thể đọc lại và tái hiện — thay vì chỉ là một dòng “Tests failed” đã biến mất cùng runner.
