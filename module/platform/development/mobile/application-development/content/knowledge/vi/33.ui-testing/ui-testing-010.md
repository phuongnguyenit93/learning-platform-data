# Thu log, ảnh và video khi kiểm thử thất bại

Một UI test có thể kết thúc bằng thông báo “không tìm thấy nút Lưu” hoặc “assertion expected Synced nhưng nhận Pending”. Thông báo đó cho biết **test không đạt**, nhưng thường chưa đủ để biết ứng dụng sai, test tìm sai phần tử, backend phản hồi chậm hay hệ điều hành đã thay đổi màn hình. **Log, ảnh chụp màn hình và video** biến một lần thất bại thành sự kiện có thể điều tra, tái hiện và sửa chữa.

Bài **“Thu log, ảnh và video khi kiểm thử thất bại”** thuộc chương **Kiểm thử giao diện** của module **MOBILE_APPLICATION_DEVELOPMENT**, hướng tới thiết kế, kiểm thử và phát hành ứng dụng Android/iOS bằng SDK gốc, xử lý lifecycle, quyền truy cập, offline storage, tác vụ nền và hiểu các giải pháp đa nền tảng. Trọng tâm ở đây là **quy trình thu thập, tương quan, lưu giữ, xem xét và bảo vệ bằng chứng UI test failure** trên cả hai hệ điều hành. Nội dung cũng chỉ rõ ranh giới giữa **test đã được thực thi** và **hướng dẫn/test plan chưa chạy**.

Tình huống xuyên suốt là **FieldNotes**, ứng dụng ghi nhận hiện trường giả định. **USER-A** thuộc **ORG-1**, tạo phiếu **N-102** offline, đính ảnh **ATT-7**, rồi đồng bộ qua API. **USER-B** thuộc **ORG-2** không được mở N-102. UI có trạng thái **SavedLocally → OutboxPending → ServerAcknowledged → Synced**. Khi mất mạng, hệ điều hành khởi động lại app, màn hình chuyển ngôn ngữ hoặc đổi account, một test có thể thất bại theo nhiều cách. Bộ chứng cứ cần giúp phân biệt **UI bug, test flakiness, lỗi môi trường và vi phạm quyền riêng tư**.

**Toàn bộ mã bài tập, mốc thời gian, số lượng artifact và test run IDs là dữ liệu giả định để học**, không phải báo cáo đã chạy trên ứng dụng thật. Công cụ Android/Xcode phát triển liên tục; lệnh mẫu cần đối chiếu phiên bản SDK, quyền thiết bị và cấu hình CI. Không đọc hoặc ghi tệp dự án khác để làm bài này.

> **Nguyên tắc cốt lõi:** một failure cần có **kết quả test + bối cảnh + timeline + evidence đúng thời điểm + liên kết an toàn**. Một ảnh đẹp nhưng chụp sau khi test runner đã đóng dialog có thể gây hiểu nhầm. Một video đủ mọi thao tác nhưng chứa token hoặc dữ liệu khách hàng thật có thể tạo ra sự cố bảo mật lớn hơn lỗi đang điều tra.

## 1. Mục tiêu học tập

Sau bài, người học có thể:

1. Phân biệt **test failure, app crash, hang/timeout, flaky test, infrastructure failure** và false positive từ công cụ.
2. Chọn đúng bằng chứng **assertion/error, structured app log, OS log, screenshot, video, UI hierarchy, network trace và backend correlation** theo triệu chứng.
3. Đặt thời điểm capture **ngay khi failure xảy ra, trước teardown**, đồng thời giải thích vì sao không thể luôn chụp được khi process đã crash.
4. Thu ảnh/log/video trên Android bằng **AndroidX Test/UIAutomator, Logcat, adb screencap, screenrecord** theo phạm vi thiết bị.
5. Tổ chức **JUnit failure hook/TestWatcher, test lifecycle, artifact path và collector** mà không che lỗi gốc.
6. Thu **XCTest/XCUITest screenshots, XCTAttachment, XCTContext activities, xcresult bundle** và video Simulator.
7. Phân biệt kết quả trên **iOS Simulator và iPhone/iPad thật**, nhất là quyền screenshot, ứng dụng nền, hệ thống và giới hạn recording.
8. Tạo **test run ID, test attempt ID, event ID, trace/correlation ID, monotonic/UTC timestamps** để nối các nguồn evidence.
9. Chuẩn hóa thư mục CI artifacts, manifest, checksum, metadata, retention, upload policy và link issue tracker.
10. Thiết kế **privacy-by-default**: dữ liệu fixture giả, secret redaction, giới hạn log, chống rò screenshot/notification/keyboard.
11. Xử lý các trạng thái **evidence partially available, capture failed, process killed, disk full, runner timeout** không làm mất primary test failure.
12. Không coi screenshot diff hay “video có nút” là bằng chứng mọi semantics/AT/authorization đã đúng.
13. Điều tra lỗi **race, stale UI, permission dialog, keyboard/IME, locale, orientation, animation và network offline** từ chuỗi evidence.
14. Sử dụng **staged debugging**: thu gọn mặc định, tăng chi tiết khi test fail, giảm chi phí và rủi ro.
15. Tổ chức **60 test scenarios** và ba bài tập FieldNotes độc lập có câu hỏi, đáp án và phép tính chính xác.
16. Xây release gate dựa trên dữ liệu thực: **test FAIL/FLAKY/NOT_RUN** không được chuyển PASS chỉ vì artifact đã upload.

## 2. Một lần thất bại cần trả lời những câu hỏi nào?

Báo cáo failure chỉ có “Expected: Synced; Actual: Pending” còn thiếu ngữ cảnh. Một gói evidence có thể trả lời:

| Câu hỏi | Bằng chứng phù hợp | Nếu thiếu sẽ ra sao? |
|---|---|---|
| **Test nào thất bại?** | test ID, class/method, attempt, assertion | Không biết luồng cần sửa |
| **Build/môi trường nào?** | app/build hash, OS, device, locale, font scale | Không tái hiện được |
| **Thất bại ở bước nào?** | annotated step timeline, screenshot-at-failure | Chỉ biết outcome cuối |
| **UI đang hiển thị gì?** | screenshot, view/accessibility tree | Không phân biệt modal/keyboard/stale UI |
| **Trước đó người dùng làm gì?** | pre-failure video, action events | Mất đường đi dẫn tới lỗi |
| **App đã log trạng thái nào?** | structured app logs, crash/ANR/exception | Không biết state machine |
| **OS/network làm gì?** | Logcat/system logs, network/error metadata | Không biết permission/lifecycle |
| **Server thực sự ACK chưa?** | request ID, backend trace, business operation ID | Không phân biệt local commit và sync |
| **User account nào active?** | opaque test account aliases, tenant-bound test fields | Không phát hiện cross-account |
| **Evidence có dùng được không?** | checksum, manifest, access policy, retention | File hỏng, link hết hạn, lộ PII |

Không phải failure nào cũng cần mọi nguồn. Ví dụ test button label sai có thể cần screenshot + hierarchy + assertion; một lỗi đồng bộ sau process death cần **timeline + app/OS logs + outbox/API correlation**, và video chỉ bổ trợ.

### 2.1. Ba vai trò của artifact

1. **Ghi nhận:** xác định đã xảy ra điều gì trên build/test run cụ thể.
2. **Chẩn đoán:** thu hẹp nguyên nhân khả dĩ; ví dụ backend 503 hay UI stale binding.
3. **Tái hiện/hồi quy:** cung cấp steps, fixture, settings và expected/actual để chạy lại rồi so sánh sau fix.

Artifact không tự chứng minh root cause. “Có spinner ở phút 02:11” là quan sát; “do backend chết” chỉ được kết luận khi có backend/network evidence phù hợp.

### 2.2. Các loại failure cần phân biệt

| Loại | Ví dụ | Nguồn ưu tiên |
|---|---|---|
| **Assertion failure** | Nút Lưu không tồn tại | Test stack + ảnh + hierarchy |
| **Timeout** | Spinner không biến mất | Timeline + before/after screenshots + app/network logs |
| **Crash** | Process FieldNotes chết | Crash log/stack + video trước crash + OS lifecycle |
| **Hang/ANR** | UI không phản hồi | Thread state/ANR trace theo quyền, timeline |
| **Test harness error** | Runner mất kết nối thiết bị | Runner logs/device health + previous artifacts |
| **Flaky UI timing** | 1/5 lần timeout | Attempt-level artifacts, state transitions |
| **Visual regression** | Chữ tràn khi font lớn | Baseline/current/diff + locale/font/device |
| **Security privacy** | Preview A xuất hiện ở B | Redacted screenshot/video + account/ACL trace |

### 2.3. Không đánh tráo evidence bằng đoán mò

Một screenshot ở T5 không thể trực tiếp chứng minh UI ở T3; một log sau retry không đại diện lần thử đầu; một test RUNNING bị CI timeout không tự là app crash. Report phải nêu **timestamp, source và uncertainty**.

## 3. Kiến trúc evidence pipeline

~~~mermaid
flowchart TD
    PRE["Test setup: fixtures, env, run/attempt ID"] --> TEST["UI interactions + assertions"]
    TEST --> EVENT["Structured event/log timeline"]
    TEST --> DEC{"Test outcome?"}
    DEC -- "PASS" --> MIN["Minimal result + retention policy"]
    DEC -- "FAIL/CRASH/TIMEOUT" --> CAP["Capture screenshot, tree, logs, video"]
    CAP --> SAFE["Redact, classify, encrypt if needed"]
    SAFE --> PACK["Manifest, checksums, typed artifacts"]
    PACK --> CI["CI artifact store with access controls"]
    CI --> TRIAGE["Issue tracker + reproducible steps"]
    TRIAGE --> FIX["Fix + rerun same scenario"]
    FIX --> TEST
~~~

**Quan trọng:** video chứa hành vi **trước failure** cần được **khởi động trước hoặc trong test**, không thể bấm Record sau assertion rồi ghi lại quá khứ. Ảnh chụp thường nên capture **ngay ở failure callback** trước khi app bị cleanup. Collector log cần chạy suốt test hoặc có đủ buffer/timestamps để trích đúng khoảng thời gian.

### 3.1. Các ranh giới cần tách

- **Test process:** JUnit/XCTest runner thực hiện assertions.
- **App-under-test process:** có thể sống/chết độc lập; logs của nó không nhất thiết bằng logs runner.
- **OS/device:** screenshot, notifications, permission dialog, keyboard, system services.
- **CI host:** chạy ADB, xcodebuild, simulatorctl và lưu artifacts.
- **Backend:** có logs/traces theo operation ID riêng, không tự hiện trong UI logs.
- **Artifact store:** có access/retention constraints khác test sandbox.

Không gán quyền truy cập “runner đọc được mọi dữ liệu mọi app” — Android/iOS sandbox bảo vệ logs/process/secure surfaces theo version.

### 3.2. Bộ evidence tối thiểu và mở rộng

**Mức tối thiểu khi UI assertion FAIL:** assertion/error + test metadata + ảnh tại failure (nếu được phép) + step timeline.

**Mức mở rộng khi điều tra:** video trước failure + accessibility tree + bounded app/OS logs + network trace (đã redact) + backend trace reference.

**Mức rủi ro cao:** tài liệu, vị trí hoặc thanh toán nhạy cảm cần chính sách capture riêng; có thể chỉ lưu **metadata/test IDs** hoặc chỉ thu trong isolated test environment. Không “upload full bugreport” làm bước mặc định.

### 3.3. Lỗi evidence capture không được che lỗi test

Nếu takeScreenshot trả false hoặc recorder bị lỗi, ghi **captureStatus=FAILED** kèm nguyên nhân, nhưng giữ nguyên **assertion failure ban đầu**. Không dùng khối catch rỗng khiến JUnit/XCTest biến UI FAIL thành PASS.

## 4. Data model cho một lần test

Một mô hình minh họa:

~~~json
{
  "runId": "RUN-20261215-042",
  "testId": "UI-SAVE-OFFLINE-007",
  "attemptId": "ATTEMPT-02",
  "platform": "android",
  "appBuild": "rc-7+392",
  "deviceAlias": "pixel-test-3",
  "osVersion": "Android test image / API version recorded separately",
  "appLocale": "vi-VN",
  "fontScale": 1.3,
  "networkProfile": "offline-then-online",
  "accountAlias": "USER-A",
  "startedAtUTC": "2026-12-15T09:00:00Z",
  "failureAtUTC": "2026-12-15T09:02:11Z",
  "status": "FAIL",
  "failureClass": "AssertionError",
  "operationId": "UP-102-4",
  "artifacts": [
    {"kind": "screenshot", "name": "failure.png", "captureStatus": "OK"},
    {"kind": "app-log", "name": "app.log", "captureStatus": "OK"},
    {"kind": "video", "name": "attempt.mp4", "captureStatus": "OK"}
  ]
}
~~~

**Đây là schema học tập, không phải tiêu chuẩn Android/XCTest**. Trường nhạy cảm như raw JWT, customer name, file content hoặc vị trí chính xác **không thuộc manifest**. Tên file và folder phải được tạo từ test IDs/aliases đã chuẩn hóa, không từ nội dung do người dùng nhập.

### 4.1. Những khóa khác nhau có nghĩa khác nhau

- **runId:** cả lần CI/build chạy bộ test.
- **testId:** một scenario có ý nghĩa ổn định.
- **attemptId:** lần chạy thứ nhất, retry thứ hai... của cùng test trong run.
- **operationId:** identity nghiệp vụ của outbox/retry; **không được đổi** khi network retry cùng operation.
- **requestId/traceId:** liên kết request HTTP và backend trace; có thể có nhiều request IDs cho một operation ID.
- **deviceAlias:** ID của thiết bị test, không dùng IMEI/serial cá nhân công khai.

### 4.2. Đồng hồ wall-clock và monotonic

UTC timestamp giúp so sánh các hệ thống khi NTP/time sync tốt; **monotonic time** đo thứ tự/duration trong **cùng process/device clock domain** tránh đồng hồ bị user/NTP chỉnh. Không trừ trực tiếp monotonic value từ hai thiết bị khác nhau. Khi tương quan app-device-server, ghi **clock offsets/uncertainty**; dùng correlation IDs và sequence nhiều khi tin cậy hơn timestamps đơn lẻ.

### 4.3. Redacted artifact manifest

Một manifest nên liệt kê **source, capture point, test step, filename, MIME, size, SHA-256, privacy classification, upload status, retention deadline**. Hash kiểm integrity, **không mã hóa nội dung**; ảnh vẫn cần access control và redaction.

## 5. Quyết định thu log, ảnh hay video trước khi test chạy

| Nguy cơ | Log | Ảnh | Video | Thêm bằng chứng |
|---|---|---|---|---|
| Nút không tìm thấy | Test exception + navigation logs | **Tại failure** | Khi cần tái hiện step sequence | UI hierarchy |
| Dialog bị đóng sớm | State transitions | Ảnh lúc đang mở nếu capture kịp | **Quan trọng** | Timing/context |
| Screen reader focus | Semantic/action logs | Focus outline có thể không đủ | **Manual AT demo** | Tree + transcript lời đọc |
| Lỗi locale/RTL | Locale + format inputs | **Baseline/current/diff** | Khi đổi locale giữa chừng | Typed value assertion |
| App crash | Crash/system logs | Ảnh trước crash (nếu có) | **Pre-failure recording** | Stack/tombstone nếu được phép |
| Offline sync timeout | Outbox/API correlation | Badge Pending | Có ích cho UX chronology | Server ACK trace |
| Permission dialog OS | Permission state logs | **OS dialog** | Dùng khi focus/transition lỗi | OS/target SDK |
| Account data leak | Account/session/ACL metadata | Đã redact hoặc blocked | Video có kiểm soát | API/auth logs + DB |
| Test runner disconnect | Runner/device logs | Có thể không chụp được | Có thể bị cắt | Device health/CI events |

Không thu mọi thứ bằng mọi giá. **Dữ liệu nhạy cảm có thể khiến screenshot/video/bugreport bị cấm**; thay bằng môi trường fixture giả hoặc artifacts ít chi tiết hơn.

## 6. Nguyên tắc bảo toàn sự thật khi thất bại

1. Ghi **first failure** và test step đang hoạt động, không chỉ thông báo sau cleanup.
2. Capture **gần thời điểm fail nhất có thể**, trước navigation teardown, với timestamp.
3. Không thay test assertion thành “capture image nếu error” rồi **nuốt lỗi**.
4. Nếu app process đã chết, ưu tiên **crash/runner logs và pre-failure video**; ảnh sau crash chỉ ghi màn hình hiện tại, không phải lúc crash.
5. Phân biệt **test timed out** với **app hung** bằng thread/progress/heartbeat evidence.
6. Nếu capture bị denied/black screen vì secure surface, tôn trọng OS policy, không cố bypass để lấy secret.
7. Giữ **attempt-level separation**: retry PASS không xóa evidence FAIL lần đầu.
8. Không upload raw logs/recordings trước khi áp dụng **privacy review/redaction**.
9. Artifact upload thất bại không được tự đổi UI test FAIL thành PASS.
10. Một artifact bị mất phải ghi **MISSING/FAILED** thay vì tự bịa file/link.

**Ví dụ:** test “Save button exists” thất bại vì app đang hiện system permission dialog. Ảnh đúng thời điểm cho thấy dialog, UI tree cho biết focus nằm ở OS prompt, video cho thấy dialog xuất hiện sau thao tác ảnh, log cho biết permission state. Root cause có thể là test thiếu nhánh permission chứ không phải app quên nút Save.

## 7. Android: Logcat như dòng sự kiện, không phải kho dữ liệu bí mật

**Logcat** nhận logs từ ứng dụng, Android runtime và hệ thống theo những quyền và buffer tương ứng. UI test có thể thất bại vì Activity bị recreate, network callback tới muộn, process chết hoặc ANR; Logcat giúp nhìn những sự kiện đó. Nhưng một dòng log tự do “Save failed” không đủ nếu không có **test attempt, screen state, account scope và correlation ID**.

### 7.1. Log có cấu trúc và có ý nghĩa nghiệp vụ

Ưu tiên log các **event names và state transitions** thay vì nội dung cá nhân:

~~~text
2026-12-15T09:02:08Z
event=NOTE_SAVE_LOCAL_COMMITTED
runId=RUN-20261215-042 attemptId=ATTEMPT-02
noteRef=FIXTURE-N102 ownerAlias=USER-A
operationId=UP-102-4 state=OutboxPending

2026-12-15T09:02:09Z
event=SYNC_REQUEST_STARTED requestId=REQ-44
operationId=UP-102-4 network=ONLINE

2026-12-15T09:02:10Z
event=SYNC_RESPONSE_TIMEOUT requestId=REQ-44
operationId=UP-102-4 retryEligible=true
~~~

Dữ kiện ở đây hoàn toàn giả. Không log **title/description của khách hàng, bearer token, refresh token, địa chỉ cụ thể, ảnh, raw request body** chỉ để truy lỗi. Trong production, noteRef có thể là opaque incident reference; **ID không tự bảo đảm vô danh**, cần đánh giá linkability và retention.

### 7.2. Lệnh ADB để lấy Logcat trong lab

~~~bash
# Ví dụ minh họa; chỉ chạy trên test device được phép.
adb devices -l

# Chụp buffer hiện tại sau lỗi, có timestamps, thread data.
adb logcat -b main -b system -b crash -v threadtime -d > android-logcat.txt

# Luồng liên tục trong lúc chạy test, dừng bằng Ctrl+C.
adb logcat -b main -b system -b crash -v threadtime > live-logcat.txt
~~~

Tên buffer, quyền truy cập và tham số phụ thuộc phiên bản Android/ADB. Đây là **lệnh mẫu**, không được thực thi tự động trong bước soạn tài liệu. Trên máy chạy PowerShell/Windows, xử lý encoding/redirection cho **text** cần kiểm; khi lấy **PNG binary**, dùng đường truyền/thiết bị phù hợp như ở mục sau. Không dọn sạch logcat chung trên một test device chia sẻ rồi xóa chứng cứ của test khác.

### 7.3. Tại sao filter theo PID không đủ cho mọi ca?

Android app process có thể đổi PID sau process death; một crash line có thể nằm trong system/crash buffer hoặc từ process khác. Filter theo PID có ích để giảm nhiễu **khi app đang chạy**, nhưng không dùng như cách duy nhất khi điều tra lifecycle. Nên giữ **cửa sổ thời gian, package/UID/test tag và correlation ID**, thay vì chỉ giữ last process PID.

### 7.4. Android app log và test runner log là hai nguồn

- **App log:** lifecycle, repository state, outbox status, network metadata.
- **Instrumentation/runner log:** assertion, test step, JUnit exception, capture status.
- **System log:** permission/Activity/window transitions, Android runtime crash/ANR.
- **CI host log:** ADB disconnect, emulator startup, runner timeout, artifact upload.

Khi test runner còn sống nhưng app bị kill, screenshot callback có thể chụp **màn Home/crash dialog**; app logs hoặc video trước crash mới giúp giải thích. Không nhập bốn nguồn thành một string không có source label.

### 7.5. Giới hạn của Logcat

- Buffer có thể vòng và mất dòng do quá nhiều sự kiện.
- Một số dòng bị lọc theo quyền/Android version.
- Timestamp giữa host/device/backend có thể lệch.
- Release build có thể không phát debug logs.
- Nhiều emulator cùng một host cần dùng **device serial** để tránh trộn.
- Ghi log liên tục quá chi tiết có thể làm thay đổi timing và che race.

**Không kết luận “không có lỗi” chỉ vì logcat trống.** Cần xem assertion, screenshot, video và các tầng khác.

## 8. Android: ảnh chụp đúng thời điểm thất bại

Có hai nguồn capture phổ biến:
1. **UIAutomator/AndroidX Test** chụp từ instrumentation/test code, phù hợp failure hook.
2. **ADB screencap** chụp từ CI host/terminal của test device, hữu ích khi runner không thể ghi artifact.

### 8.1. UIAutomator takeScreenshot với file

Theo AndroidX Test UIAutomator, **UiDevice.takeScreenshot(File)** trả **true/false** cho việc lưu PNG thành công. Vì vậy capture hook **phải kiểm kết quả**, không tự báo OK nếu chỉ gọi API.

~~~kotlin
import android.os.SystemClock
import android.util.Log
import androidx.test.platform.app.InstrumentationRegistry
import androidx.test.uiautomator.UiDevice
import org.junit.rules.TestWatcher
import org.junit.runner.Description
import java.io.File

class ScreenshotOnFailure : TestWatcher() {
    override fun failed(
        e: Throwable,
        description: Description
    ) {
        // Chỉ dùng trong instrumentation tests.
        val instrumentation =
            InstrumentationRegistry.getInstrumentation()
        val testContext = instrumentation.context
        val folder = File(testContext.cacheDir, "ui-evidence")
        folder.mkdirs()

        val method = description.methodName ?: "unknown-test"
        val safeName = method.replace(
            Regex("[^A-Za-z0-9_-]"), "_"
        )
        val file = File(
            folder,
            safeName + "-" +
                SystemClock.elapsedRealtime().toString() + ".png"
        )
        try {
            val captured = UiDevice
                .getInstance(instrumentation)
                .takeScreenshot(file)

            Log.i(
                "UiEvidence",
                "screenshotCaptured=" + captured +
                    " pathAlias=" + file.name
            )
        } catch (captureError: Exception) {
            // Capture lỗi không được nuốt assertion gốc.
            Log.w(
                "UiEvidence",
                "captureFailed=" +
                    captureError.javaClass.simpleName
            )
        }
    }
}
~~~

**Code skeleton**: cần dependency androidx.test.uiautomator, JUnit, AndroidX instrumentation; cách thu hồi file từ test runner sandbox sang CI phải được tích hợp bằng collector/test storage API phù hợp. Mã chỉ log **basename** chứ không log dữ liệu màn hình. Trong setup có nhiều JUnit rules, thứ tự RuleChain/ActivityScenarioRule ảnh hưởng việc Activity đã teardown trước khi screenshot chạy: phải kiểm **capture xảy ra trước màn hình biến mất**.

### 8.2. Tránh dùng screenshot path tùy ý

Không đặt tên từ tiêu đề phiếu hoặc tên khách hàng. Trong test harness, dùng **runId, testId, attemptId, fixed suffix**, sanitize whitelist và giới hạn độ dài. File vào app/test sandbox có thể cần collector riêng để đưa lên host; **việc file tồn tại trong cache chưa đồng nghĩa CI đã tải được**. Sau upload/retention, cleanup đúng tệp test, không xóa dữ liệu ứng dụng người dùng.

### 8.3. ADB screencap từ test host

~~~bash
# Thao tác trên emulator/thiết bị thử nghiệm đã cho phép.
adb shell screencap -p /sdcard/ui-failure.png
adb pull /sdcard/ui-failure.png ./ui-failure.png

# Trên shell hỗ trợ raw binary redirect:
adb exec-out screencap -p > ui-failure.png
~~~

Lệnh **adb exec-out** chuyển PNG binary; **PowerShell Windows có khác biệt redirection theo phiên bản**, cần xác minh byte preservation hoặc ưu tiên cách chụp tạm trên device rồi adb pull. Nếu nhiều devices, chỉ định serial bằng tham số ADB -s theo test harness. Ảnh system prompt/keyboard có thể khác ảnh trong app; screenshot cần ghi **window foreground và capture timestamp**.

### 8.4. Ảnh chụp không chứng minh điều gì?

- Không cho biết thao tác trước đó xảy ra theo thứ tự nào.
- Không chứng minh button thực sự click được bằng TalkBack/VoiceOver.
- Không chỉ rõ animation đang ở frame trung gian hay UI đã stable.
- Không thể chứng minh server đã nhận dữ liệu.
- Có thể bỏ lỡ một dialog tồn tại 100 ms giữa các ảnh.
- Có thể che/mask vùng secure surface theo OS policy.

Vì thế screenshot **kèm assertion, logs/timeline**, còn video dùng cho lỗi phụ thuộc trình tự.

## 9. Android: ghi video trước khi test thất bại

### 9.1. Video giải quyết vấn đề nào?

Video hữu ích khi:
- dialog thoáng xuất hiện rồi biến mất;
- bàn phím che nút chỉ trên một locale;
- gesture/swipe bị hiểu sai;
- animation/transitions làm assertion chạy sớm;
- app crash rồi OS đưa màn Home lên;
- người dùng AT lạc focus sau mở modal;
- đổi tài khoản và stale preview lộ trong một khoảng rất ngắn.

Nếu test đã fail ở T4, video **phải chạy trước T4**. Không thể khôi phục lịch sử màn hình bằng cách chụp video sau khi nhận exception.

### 9.2. Android screenrecord trong test lab

~~~bash
# Bắt đầu trước khi chạy test; tiến trình này phải được
# test orchestration quản lý và dừng sạch khi test kết thúc.
adb shell screenrecord --time-limit 120 /sdcard/attempt-02.mp4

# Sau khi dừng record, tải về từ test device:
adb pull /sdcard/attempt-02.mp4 ./attempt-02.mp4
~~~

Theo hướng dẫn ADB, screenrecord mặc định/tối đa thường **180 giây** cho một lượt và **không ghi audio** trong tiện ích shell truyền thống. Giới hạn về rotation, codec, device capabilities và đường lưu tùy platform; hãy kiểm tài liệu phiên bản Android dùng trong CI. Dòng lệnh trên chỉ minh họa **recording process**: trong pipeline thật cần chạy nó đồng thời với test (ở process host riêng) và **chờ stop/finalization trước khi pull**, không gọi hai lệnh tuần tự mà test chưa chạy.

### 9.3. Tổ chức một recorder có lifecycle rõ

~~~text
PREPARE  -> device assigned and storage available
START    -> recorder running before test action
RUN      -> UI test emits steps and assertions
FAIL     -> screenshot/hierarchy/log mark captured
STOP     -> recorder exits and file finalized
PULL     -> host verifies video exists, playable
REDACT   -> privacy gate, masking/trimming when allowed
UPLOAD   -> CI artifact with manifest and checksum
CLEANUP  -> remove test-only temporary files
~~~

Nếu CI timeout hoặc device disconnect, **STOP/PULL có thể không chạy**. Chọn host-level finalizer với timeout, report videoCapture=FAILED/MISSING, giữ failure gốc. Không assume video được flush đầy đủ nếu process recorder bị kill đột ngột.

### 9.4. Audio và timing

Shell Android screenrecord thường không thu âm thanh; một failure liên quan TalkBack pronunciation/audio session **không được chứng minh** bằng video không tiếng. Khi được phép thu microphone/system audio bằng một phương pháp khác, phải có consent/privacy và công cụ hỗ trợ thực, không giả ADB đã có tiếng. Ghi **frame rate/duration/codec và actual resolution** khi evidence yêu cầu phân tích chính xác.

### 9.5. Video có thể làm test thay đổi

Recording tăng CPU/GPU/I/O load, có thể khiến animation chậm hoặc làm lỗi timing xuất hiện/biến mất. So sánh **run with recording** và **control run without recording** nếu điều tra performance/race; không coi một flake chỉ xuất hiện khi record là bằng chứng app production luôn lỗi giống vậy.

## 10. Android: UI hierarchy và semantics hỗ trợ phân tích

Ảnh cho biết giao diện **trông như thế nào**; UI tree cho biết framework/test automation **nhìn thấy các phần tử nào**.

### 10.1. Những thông tin có thể hữu ích

- Node text/content description/test tags/resources.
- Enabled/clickable/focusable/visible bounds.
- Parent/child nesting và merged semantics.
- Window/layer foreground, keyboard/permission dialog.
- Index, role/stateDescription, accessibility actions khi API cung cấp.
- Cùng selector trên hai versions có thay đổi view tree không.

### 10.2. UIAutomator hierarchy dump

~~~kotlin
import androidx.test.platform.app.InstrumentationRegistry
import androidx.test.uiautomator.UiDevice
import java.io.File

val instrumentation =
    InstrumentationRegistry.getInstrumentation()
val device = UiDevice.getInstance(instrumentation)
val file = File(
    instrumentation.context.cacheDir,
    "failure-hierarchy.xml"
)
device.dumpWindowHierarchy(file)
~~~

Đây là **fragment** cần đặt trong instrumentation test/hook, quản lý IOException/path/artifact export phù hợp. AndroidX UIAutomator có API dump window hierarchy; output có thể chứa **nội dung text riêng tư**, cần áp dụng privacy rule giống screenshot. Một hierarchy dump sau teardown có thể chỉ chứa launcher, không phải app đã thất bại.

### 10.3. Espresso/Compose matcher và hierarchy

Espresso và Compose testing có công cụ hiển thị view/semantics tree khi matcher không tìm thấy node. Nhưng:
- **merged vs unmerged Compose semantics** có thể khác;
- test tags không tự là accessibility labels cho người dùng thật;
- hierarchy thấy button không chứng minh user click được;
- một dialog hệ thống ngoài app có thể yêu cầu UIAutomator thay vì chỉ Espresso.

Triage nên kết hợp **assertion selector + screenshot + tree**, không ngay lập tức thêm sleep dài để che lỗi.

## 11. Android crash/ANR: evidence có thể thu được trước và sau crash

### 11.1. Khi process chết, ưu tiên failure timeline

Nếu FieldNotes chết lúc Save, một screenshot chụp sau crash có thể là màn Home. Nguồn hữu ích:
- exception stack và process death reason theo hệ điều hành, khi truy cập được;
- Logcat main/system/crash trong khoảng test;
- video đã chạy trước crash;
- last structured app event (ví dụ NOTE_SAVE_STARTED);
- trạng thái DB/outbox sau khởi chạy lại trong test harness riêng;
- runner exception và device health.

Không luôn có thể lấy thread dump/tombstone/ANR trace từ app của thiết bị production vì sandbox/quyền. **Không root/jailbreak hoặc bypass thiết bị khách hàng** chỉ để thu nội dung chẩn đoán.

### 11.2. Phân biệt crash, ANR và test timeout

| Hiện tượng | Dữ kiện cần tìm | Kết luận an toàn |
|---|---|---|
| **App crash** | Process exception/death, runner thấy app biến mất | App không còn chạy như trước |
| **ANR/hang** | UI unresponsive, system trace/error khi có | Có dấu hiệu blocking/hang cần điều tra |
| **Test assertion timeout** | UI không đạt điều kiện trong thời gian test | Không tự chứng minh app đã ANR |
| **ADB disconnect** | Host mất thiết bị, runner không trả result | Infrastructure failure/unknown test outcome |
| **Device out of storage** | I/O/write errors và capture failed | Có thể ảnh hưởng cả app lẫn evidence |
| **Test killed by CI** | CI job timeout/cancel | Chưa biết app state cuối |

**Không đổi một test infrastructure ERROR thành product FAIL mà thiếu bằng chứng**, đồng thời cũng không tự tính PASS.

### 11.3. Khi evidence bị gián đoạn

Nếu app chết ở T3, recorder còn tới T4 nhưng screenshot thất bại, manifest ghi:
- primaryOutcome=CRASH;
- screenshot=FAILED (không có PNG);
- video=OK, duration và last frame;
- logs=PARTIAL nếu buffer bị vòng;
- recoveryReadback=NOT_RUN nếu chưa khởi động lại.

Như vậy triage không ngộ nhận một video bị cắt là đã ghi được toàn bộ hành trình.

### 11.4. Chụp sau lỗi không đồng nghĩa video đã chứng minh thứ tự event

Một screenshot sau crash có thể ghi nhận notification của hệ điều hành, trong khi video pre-failure chỉ cho biết thao tác trước đó. Muốn kết luận “nút Lưu gây crash”, cần thêm stack/timeline liên kết. Lỗi có thể đến từ background sync đồng thời, không phải tap gần nhất.

## 12. iOS/XCUITest: screenshot và XCTAttachment

**XCTest/XCUITest** có mô hình attachments gắn với **test, activity hoặc issue**. Ảnh được thu bằng **XCUIScreen, XCUIApplication hoặc XCUIElement screenshot** (tùy phạm vi), gói thành **XCTAttachment** và thêm vào test qua add. Xcode test results giữ attachments theo cấu hình/lifetime.

### 12.1. Đính kèm screenshot khi condition không đạt

~~~swift
import XCTest

final class SaveNoteUITests: XCTestCase {
    func testSaveButtonAppears() {
        let app = XCUIApplication()
        app.launch()

        let save = app.buttons["save_note"]

        guard save.waitForExistence(timeout: 5) else {
            let capture = XCTAttachment(
                screenshot: app.screenshot()
            )
            capture.name = "save-button-not-found"
            capture.lifetime = .keepAlways
            add(capture)

            XCTFail("Save button did not appear")
            return
        }

        XCTAssertTrue(save.isHittable)
    }
}
~~~

**Đây là UI test skeleton:** identifier “save_note” phải được app expose ở test build, ví dụ qua accessibilityIdentifier. Một identifier dùng để chọn element trong test **không thay accessibilityLabel dành cho VoiceOver**. Trong mã, screenshot được gắn **trước XCTFail**; nếu chỉ chờ test runner tự capture sau cleanup, màn hình có thể đã khác. Tham số timeout là fixture, không là “thời gian chuẩn” cho mọi device/backend.

### 12.2. XCTAttachment và lifetime

- **XCTAttachment(screenshot:)** nhận XCUIScreenshot.
- **add(attachment)** gắn attachment vào current XCTestCase.
- **.keepAlways** giữ attachment cả khi test thành công; trong release CI nên chọn retention theo rủi ro/budget, không bật bừa cho tất cả.
- **.deleteOnSuccess** là hành vi tiết kiệm khi kết quả PASS, với tùy chọn scheme có thể ảnh hưởng.
- Attachment có thể chứa **image, file, string hoặc structured data** theo các initializers được SDK hỗ trợ.

Theo tài liệu Apple, attachments có thể xem trong Xcode test results browser. Chúng **không tự xuất hiện thành một file PNG tùy chọn trong thư mục CI**; muốn export cần xử lý result bundle với công cụ phiên bản Xcode đang dùng.

### 12.3. Nhóm evidence theo XCTest activities

~~~swift
import XCTest

func attachSnapshot(
    app: XCUIApplication,
    activityName: String
) {
    XCTContext.runActivity(named: activityName) { activity in
        let item = XCTAttachment(
            screenshot: app.screenshot()
        )
        item.name = activityName
        item.lifetime = .keepAlways
        activity.add(item)
    }
}
~~~

Nên đặt tên activity **theo bước nghiệp vụ, không theo dữ liệu khách hàng**: “01-open-note”, “02-save-offline”, “03-reconnect”, “04-verify-sync”. Nếu attachment gắn đúng activity, developer biết ảnh thuộc bước nào. Tuy nhiên screenshot được gọi tại thời điểm helper chạy, không được tự coi nó là “failure screenshot” nếu helper chạy trước/sau error.

### 12.4. Screenshot của app hay toàn màn hình?

| API/nguồn | Phạm vi | Khi hữu ích |
|---|---|---|
| **app.screenshot()** | Snapshot theo ứng dụng/app UI | UI state khi test ở app |
| **element.screenshot()** | Khu vực element được test framework chụp | Debug clipping/label/visual component |
| **XCUIScreen.main.screenshot()** | Screen toàn cục theo API | System dialog/keyboard và window |
| **Xcode automatic failure screenshots** | Do runner/scheme tạo theo test outcome | Nguồn phụ trợ khi không capture thủ công |
| **Simulator screenshot** | Frame của device được boot | Manual/scripted reproduction |

Chọn API theo câu hỏi chẩn đoán. Với system permission prompt, chụp app window có thể không phản ánh hết window OS; dùng XCUIScreen và event logs khi được hỗ trợ. **Không cam kết screenshot API vượt mọi lớp bảo mật của iOS**.

### 12.5. XCTest issue callback và teardown

Có thể tích hợp custom evidence với failure lifecycle trong XCTest APIs mà Xcode version hỗ trợ. Nhưng **override teardown quá muộn** có thể chụp screen khác; override issue recording cần tránh recursion/chồng attachments và kiểm tương thích SDK. Khi muốn chắc chắn ở một assertion quan trọng, **capture rõ ngay trước XCTFail** thường dễ hiểu hơn một hook tự động không kiểm soát thứ tự.

### 12.6. Dùng screenshot làm validation chứ không làm API test

Ảnh có badge “Đã đồng bộ” chỉ chứng minh UI hiển thị câu đó. Muốn xác minh business correctness cần **server ACK/outbox state**. Một SwiftUI View có thể render state cũ; test UI phải phân biệt lỗi binding với lỗi backend. Screenshot nên mang event/operation ID metadata để tìm đúng trace.

## 13. Xcode test results và xcresult: không mất attachments trên CI

### 13.1. Test result bundle có gì?

Khi chạy qua **xcodebuild test** với một **result bundle path**, Xcode tạo **.xcresult** chứa test results và metadata/attachments do XCTest/Xcode lưu. Trong Xcode GUI, test result browser cho phép xem failure, screenshot và activities.

### 13.2. Lệnh xcodebuild minh họa

~~~bash
# Chỉ minh họa cho Mac CI có Xcode, Simulator và scheme hợp lệ.
# Đường dẫn bundle cần chưa tồn tại hoặc đã được quản lý cleanup.
xcodebuild test \
  -project FieldNotes.xcodeproj \
  -scheme FieldNotesUITests \
  -destination 'platform=iOS Simulator,name=iPhone 16' \
  -resultBundlePath ./artifacts/RUN-042.xcresult
~~~

Project/scheme/device trong ví dụ **là placeholder**, không thể chạy nếu dự án khác tên hoặc Simulator không tồn tại. Trong pipeline thật ưu tiên **Simulator UDID cố định per job**, tránh thiết bị boot không rõ khi nhiều Simulator cùng chạy.

### 13.3. Trích xuất attachments

~~~bash
# Lệnh minh họa theo một số phiên bản Xcode;
# phải kiểm help/output của xcresulttool đang cài.
xcrun xcresulttool export attachments \
  --path ./artifacts/RUN-042.xcresult \
  --output-path ./artifacts/exported
~~~

**Cú pháp xcresulttool thay đổi theo các phiên bản Xcode**; kiểm phần trợ giúp cho export attachments, các tham số test ID/scheme/report options nếu tool yêu cầu. Không xây pipeline phụ thuộc một đường nội bộ trong cấu trúc .xcresult mà Apple có thể đổi. Sau export cần kiểm số file, size, checksum và mapping tới test/attempt.

### 13.4. Khi xcodebuild fail hoặc bị kill

- Nếu **test FAIL** nhưng xcodebuild kết thúc bình thường, result bundle thường là nguồn kết quả/attachments.
- Nếu **CI host kill/timeout** lúc test đang chạy, result bundle có thể **partial/incomplete**.
- Nếu **Simulator crash**, test result có thể thiếu screenshot/video.
- Nếu **artifact upload fail**, đừng xóa local files trước khi retry có kiểm soát.
- Nếu **xcresulttool không mở được bundle**, report capture/export ERROR, giữ raw bundle trong kho bảo mật nếu được phép.

**Không đổi Xcode test outcome khi export attachments thất bại**. Đó là một lỗi pipeline evidence riêng.

### 13.5. Retry/parallel tests

Khi Xcode chạy parallel UI tests hoặc retry thất bại, có thể có nhiều **test executions** cùng tên method. Manifest phải gắn **test invocation + attempt ID + Simulator UDID + result bundle identity**; không chỉ ghi một file “testSave.png” rồi overwrite evidence của lần FAIL bằng ảnh PASS.

### 13.6. Dùng log references thay dump quá lớn

Đối với Swift/OSLog/Console, thu **time window và subsystem/category phù hợp**, tránh thu toàn bộ device unified logging khi không cần; Apple có privacy levels và một số payload hiển thị redacted. **Không cố phá cơ chế redaction của hệ thống** để lấy secrets chỉ vì đang debug UI test.

## 14. iOS Simulator: screenshot và video bằng simctl

### 14.1. Simulator screenshot

~~~bash
# Trên máy Mac có Xcode, chạy trong test lab được phép.
# Nếu nhiều Simulator, thay booted bằng UDID do job cấp.
xcrun simctl io booted screenshot ./ios-ui-failure.png
~~~

**simctl io screenshot** chụp màn hình Simulator. Nó không chứng minh camera/biometric/background behavior của iPhone thật. Ghi **Simulator runtime, device model, iOS version và screen orientation**.

### 14.2. Simulator video

~~~bash
# Bắt đầu TRƯỚC test action để có pre-failure frames.
xcrun simctl io booted recordVideo ./ios-attempt-02.mp4

# Dừng recorder bằng Ctrl+C từ orchestration process.
# Chỉ export/upload sau khi video đã finalize.
~~~

Apple có tài liệu về **simctl io recordVideo**. Các tùy chọn codec, mask/display và compatibility phải đối chiếu phần trợ giúp simctl io trên Xcode CI. Chạy một recorder/Simulator được cấp riêng; tránh hai jobs dùng cùng **booted** làm trộn video.

### 14.3. Video trên iPhone/iPad thật

Trên thiết bị vật lý, có thể dùng **Xcode device tooling, hệ thống screen recording hoặc giải pháp lab được phê duyệt** tùy OS/hardware và policy. Không giả simctl io điều khiển được iPhone vật lý. Một số content được OS bảo vệ có thể bị che, recording cần quyền hoặc user action; **không bypass secure input/biometric screens**.

### 14.4. Audio và VoiceOver

Một video Simulator không nhất thiết có audio VoiceOver/haptic. Nếu failure là pronunciation/focus, cần **manual assistive technology script**, transcript lời đọc và khi được cho phép một phương thức audio capture thật. Video chỉ ghi hình không đủ chứng minh người dùng nghe gì; VoiceOver có thể thay đổi tập trung phần tử mà screenshot không thể mô tả.

### 14.5. Test app launch từ notification/deep link

Một video ghi lại alert/tap và UI sau đó hữu ích khi một universal link dẫn tới stale cache. Nhưng iOS snapshot/recording không thay **backend ACL check**. Cần link tới log auth/tenant decision đã redact; không đưa access token vào video hoặc debug overlay.

## 15. iOS logs, crashes và test-runner lifecycle

### 15.1. Những nguồn thường cần

| Nguồn | Dùng để tìm | Giới hạn |
|---|---|---|
| **XCTest failures** | Assertion, test steps, activity | Không có hết app internals |
| **OSLog/subsystem logs** | App lifecycle, network/state categories | Privacy redaction/access limitations |
| **Crash reports** | Stack, termination reason khi có | Symbolication/version cần đúng |
| **Simulator/Device diagnostics** | System services, timeouts | Dữ liệu rộng, privacy risk |
| **Backend trace refs** | Server ACK, request/operation IDs | Không có nếu request không rời device |
| **Screenshots/video** | UI chronology và foreground windows | Không giải thích riêng root cause |

### 15.2. Structured logs với Logger

~~~swift
import Foundation
import OSLog

private let evidenceLog = Logger(
    subsystem: "com.example.fieldnotes",
    category: "UITestEvidence"
)

func recordNoteState(
    operationAlias: String,
    state: String
) {
    evidenceLog.info(
        "event=NOTE_STATE opAlias=\(operationAlias, privacy: .public) state=\(state, privacy: .public)"
    )
}
~~~

Chỉ truyền **opaque test aliases** và các trạng thái đã cho phép public logging. Với dữ liệu không rõ tính nhạy cảm, dùng **privacy: .private** hoặc không log. Logger interpolation có cú pháp theo SDK và nên dùng types phù hợp; code minh họa cần compile trên Xcode target thật. **.public không bảo đảm an toàn** nếu lỡ truyền email/PII thật; policy dữ liệu quan trọng hơn modifier.

### 15.3. Crash xảy ra trước khi XCTest chụp

Khi ứng dụng chết, hãy liên kết:
- test runner exception;
- crash/termination evidence;
- last app logs của process cũ;
- pre-failure video;
- app launch/recovery status nếu test tiếp tục;
- build symbols/OS runtime.

Một screenshot được tạo sau relaunch chỉ mô tả **màn hình phục hồi**, không được ghi chú là “at crash” nếu quá thời điểm đó.

### 15.4. Không kết luận crash từ một test timeout

XCTest waitForExistence(timeout:) trả false có thể do selector sai, UI không sẵn, app chờ network hoặc process crash. Crash cần **process/crash evidence**. Tương tự, một missing attachment không chứng minh app đã chết; có thể chỉ vì export tool lỗi.

### 15.5. Thiết bị thật khác Simulator

Keychain, app extensions, camera permissions, background task scheduling, haptics, biometric và memory pressure có thể khác Simulator. Khi release gate phụ thuộc các yếu tố này, test trên **thiết bị thật được chỉ định** và lưu metadata device/OS, không lấy một video Simulator làm bằng chứng cuối.

## 16. Tương quan giữa log, screenshot, video và server trace

Một UI test timeout có thể liên quan nhiều tiến trình: app lưu ghi chú, OS trì hoãn tác vụ nền, worker gửi API, server ACK và UI nhận observation. Các nguồn không nhất thiết có cùng đồng hồ.

### 16.1. Timeline giả định có thể đối chiếu

~~~text
Device mono +00000ms: UI test begins
Device mono +01800ms: Tap Save N-102
App    mono +01830ms: NOTE_SAVE_LOCAL_COMMITTED UP-102-4
App    mono +01840ms: OutboxPending
Device mono +03300ms: Network available
App    mono +03350ms: HTTP request REQ-44 operation UP-102-4
Server UTC 09:02:10Z: Verified operation UP-102-4, ACK
Device mono +03900ms: UI still says Pending
Device mono +05000ms: Test expects Synced -> FAIL
Device mono +05030ms: Screenshot captured
Device mono +05090ms: Video stopped
~~~

Đây là **fixture**, không là trace app thật. Correlation key UP-102-4 và REQ-44 cho phép tìm backend evidence, trong khi monotonic offsets sắp thứ tự **trong cùng device**. Nếu app/server logs lệch vài giây, không suy server chưa ACK chỉ từ so sánh wall-clock.

### 16.2. Capture point phải rõ

| Artifact | Capture point | Điều chứng minh được |
|---|---|---|
| Screenshot +5.03 s | Sau assertion khoảng 30 ms | UI hiện Pending tại capture |
| App log +1.83 s | Sau local transaction | App thông báo note đã commit local |
| Backend trace REQ-44 | Server xử lý request | ACK theo operation ID trong trace |
| Video 0–5.09 s | Trước/trong failure | Chuỗi thao tác/màn hình |
| Test assertion +5.00 s | Logic test | Expected Synced, observed khác |

Một ảnh chụp ở +15 s không nên gắn nhãn “at failure +5 s”. Sai số quan trọng với dialog, animation và races.

### 16.3. Correlation ID không phải dữ liệu cá nhân

Dùng opaque run/attempt/operation/request IDs, không dùng email, bearer token hoặc tên khách làm correlation key. Ngay cả opaque identifiers có thể liên kết dữ liệu từ systems khác; cần retention/access control.

### 16.4. Wall-clock khác monotonic time

UTC timestamps giúp đối chiếu cross-system khi đồng hồ được sync; **monotonic time** đo duration/thứ tự trong **một clock domain**, tránh lỗi từ việc user/NTP chỉnh wall-clock. Không trừ trực tiếp monotonic counters của hai devices. Nếu cần phân tích network latency, dùng request trace/span correlation và ghi clock skew/uncertainty.

### 16.5. Phát hiện thiếu evidence thời gian

Nếu video bắt đầu +2.5 s mà tap Save ở +1.8 s, video **không bao gồm bước kích hoạt**. Ghi VIDEO_PARTIAL_PRECONDITION, không gắn “full repro”. Manifest có start/end/last frame nếu collector cung cấp. Nếu log buffer vòng và mất dòng, ghi LOG_PARTIAL thay vì “no error”.

## 17. Privacy-by-default: log, ảnh và video có thể chứa bí mật

Screenshots có thể lộ nội dung form, ảnh khách hàng, email, bản đồ, số thẻ; hierarchy dump có thể chứa text và notifications; video còn ghi hành vi trước/sau logout hoặc khi keyboard hiển thị. Bảo mật evidence là **một phần thiết kế test**, không phải bước xử lý tùy ý khi đã upload.

### 17.1. Phân loại evidence

| Nhóm | Ví dụ | Cách xử lý |
|---|---|---|
| **Synthetic test** | Phiếu/tài khoản giả, không secrets | Kho nội bộ với policy rõ |
| **Internal diagnostics** | Stack/opaque IDs/device alias | Access control và TTL |
| **Sensitive content** | Customer photo, location, note body | Không thu mặc định; masking/approval |
| **Credentials** | Password, OTP, bearer/refresh token | **Không thu hoặc upload** |
| **Regulated content** | Thông tin được luật bảo vệ | Theo quy định/consent riêng hoặc không capture |

### 17.2. Dùng fixtures giả trước, redact sau

Cách an toàn nhất là **test account/lab riêng với synthetic data**. Chỉ blur sau khi upload raw video là muộn: file gốc có thể còn trong CI cache, logs hoặc backup. Ưu tiên **không tạo raw sensitive artifact** nếu có thể. Tên file cũng không dùng tên người, tiêu đề phiếu hay số điện thoại.

### 17.3. Privacy gate trước artifact upload

1. Gắn classification cho mỗi artifact.
2. Kiểm filename, metadata, video, screenshot, hierarchy và logs.
3. Bỏ/mask raw secrets và PII, thay bằng aliases khi hợp lệ.
4. Validate masking sau khi tạo output, không chỉ tin tool.
5. Gắn access scope và retention cho artifact store.
6. Hạn chế links trong issue tracker; không chia sẻ raw evidence công khai.
7. Dọn các bản trung gian nhạy cảm theo policy.

Nếu masking làm mất điều cần chẩn đoán, dùng test fixture an toàn để tái hiện hoặc chỉ lưu metadata. Không đẩy file thô sang kho chung rồi “sẽ che sau”.

### 17.4. Secure surfaces và quyền hệ điều hành

Android FLAG_SECURE hoặc cơ chế iOS che secure input có thể khiến screenshot/recording rỗng/đen. Đó có thể là **bảo vệ đúng**, không phải lỗi app. Không tắt security flags trong production để CI có hình đẹp, không tìm cách bypass OS sandbox. Dùng assertions ở tầng state trên dữ liệu giả.

### 17.5. Test data không tự là non-production

Staging đôi khi có email cá nhân của engineer, service tokens thật hoặc file upload người dùng thật. Vẫn cần privacy review. Không thu network payload đầy đủ để debug một lỗi button nếu chỉ cần request ID/status.

### 17.6. Retention theo rủi ro, không theo thói quen

Ví dụ nội bộ có thể chọn giữ summary cho PASS, artifacts đã redact **7–14 ngày** cho FAIL thông thường, và lâu hơn cho P0 với approval. **Đây chỉ là thời hạn minh họa**, không phải luật Android/Apple. Cần TTL, access audit và cleanup copies thuộc quyền kiểm soát; không hứa “xóa tất cả” khi file đã đi ra dịch vụ khác.

## 18. Chất lượng artifact: kiểm file chứ không chỉ kiểm lệnh đã chạy

### 18.1. Screenshot hợp lệ cần gì?

- PNG/JPEG đọc được, bytes khác 0, MIME đúng.
- Đúng test attempt và device.
- Timestamp/capture point đã ghi.
- Kích thước/resolution dự kiến.
- Không chụp nhầm launcher/trình Settings nếu mục tiêu là app, trừ khi đó chính là failure.
- Không chứa dữ liệu chưa được phép.
- Hash/checksum được tính **sau redaction**, vì che ảnh sẽ đổi bytes.

### 18.2. Video hợp lệ cần gì?

- File tồn tại và playable, duration đúng.
- Có pre-failure steps nếu ghi “full repro”.
- Recorder đã stop/finalize.
- Codec/resolution/frame rate theo công cụ.
- Không bị rotate/crop làm mất nội dung chẩn đoán.
- Gắn start/end/attempt metadata.
- Privacy gate đã PASS.

Một MP4 dung lượng dương **không đảm bảo decoder mở được** nếu recorder chưa finalize. CI nên kiểm media probe bằng công cụ phù hợp trong môi trường cho phép; report VIDEO_CORRUPT nếu không play được.

### 18.3. Log hợp lệ cần gì?

- Source label (app/test/OS/backend), timestamps rõ.
- Window trước/sau failure có biên.
- Test/operation/request IDs nếu có.
- Không chứa raw sensitive fields.
- Đủ stack/error/lifecycle context.
- Không bị cắt giữa exception mà không báo partial.
- Không ghép logs từ nhiều devices mà không có source.

### 18.4. Hash và manifest

Có thể dùng **SHA-256 sau khi sanitize** để xác minh integrity khi copy/pull/upload. Nhưng SHA-256 **không chứng minh nguồn gốc tuyệt đối**, và **không mã hóa** nội dung. CI cần identity, access control và provenance độc lập với hash.

### 18.5. Trạng thái capture độc lập với test outcome

~~~text
Test outcome:
  PASS / FAIL / ERROR / BLOCKED / NOT_RUN / FLAKY

Evidence capture:
  OK / PARTIAL / FAILED / DENIED / NOT_APPLICABLE

Upload:
  STORED / RETRYING / FAILED / EXPIRED / RESTRICTED

Example:
  test=FAIL, screenshot=OK, video=PARTIAL, upload=STORED
~~~

Không đổi UI test FAIL thành PASS vì upload thành công. Không báo ứng dụng FAIL chỉ vì artifact storage 503 nếu assertions PASS; báo riêng pipeline evidence failure.

## 19. CI artifact directories và naming conventions

### 19.1. Cấu trúc tham khảo

~~~text
artifacts/
  RUN-20261215-042/
    manifest.json
    android/
      pixel-test-3/
        UI-SAVE-OFFLINE-007/
          ATTEMPT-01/
            result.json
            failure.png
            hierarchy.xml
            app-log.txt
            system-log.txt
            attempt.mp4
          ATTEMPT-02/
            result.json
            failure.png
    ios/
      iphone-sim-2/
        UI-SAVE-OFFLINE-007/
          ATTEMPT-01/
            result.json
            failure.png
            attempt.mp4
        result-bundle.xcresult
~~~

Đây là **naming convention giả định**, không phải path mà Android/iOS tự tạo. Chỉ tạo bằng CI collector trong workspace có quyền; sanitize whitelist để ngăn path traversal nếu testId đến từ dữ liệu bên ngoài. Một attempt cần một thư mục riêng, không overwrite attempt-01 bằng attempt-02.

### 19.2. Manifest như index

~~~json
{
  "runId": "RUN-20261215-042",
  "testId": "UI-SAVE-OFFLINE-007",
  "attemptId": "ATTEMPT-01",
  "status": "FAIL",
  "failurePoint": "assert-synced-badge",
  "deviceAlias": "pixel-test-3",
  "artifacts": [
    {
      "path": "failure.png",
      "kind": "screenshot",
      "captureStatus": "OK",
      "privacyClass": "SYNTHETIC",
      "sha256": "value-computed-by-pipeline"
    },
    {
      "path": "attempt.mp4",
      "kind": "video",
      "captureStatus": "PARTIAL",
      "privacyClass": "SYNTHETIC",
      "sha256": "value-computed-by-pipeline"
    }
  ]
}
~~~

Không ghi SHA-256 thật trong bài khi chưa tạo file/hash. Pipeline phải tính từ bytes đã lưu, không tin giá trị copy từ log. privacyClass=SYNTHETIC cần được **xác minh bằng fixture policy**, không mặc định mọi video là safe.

### 19.3. Không dùng absolute user path làm ID

Đường dẫn có username/serial máy CI có thể lộ thông tin không cần. Manifest dùng **relative paths** và run IDs, CI quản lý nơi lưu thực. Không hardcode desktop developer hay public share làm nơi lưu artifacts mặc định.

### 19.4. Storage budget

Video tốn CPU/I/O/dung lượng. Chọn:
- luôn lưu test result/metadata;
- ảnh/log nhỏ khi FAIL;
- video cho high-risk flows, flaky repro hoặc một số test devices;
- sampling theo policy có giải thích;
- TTL/cleanup hợp lý.

Với P0 privacy/account isolation, evidence phải đủ mạnh nhưng có thể **không dùng raw video** nếu có thông tin nhạy cảm; thiết kế fixtures trước khi record.

## 20. CI job flow: collector phải sống đủ lâu

~~~mermaid
flowchart LR
    PRE["Provision test device"] --> START["Start log/video capture"]
    START --> RUN["Run UI test"]
    RUN --> SNAP["On failure: screenshot/tree"]
    SNAP --> STOP["Stop/finalize recorder"]
    STOP --> FILTER["Privacy gate and integrity check"]
    FILTER --> UP["Upload evidence + manifest"]
    UP --> REPORT["Test result + links"]
    REPORT --> CLEAN["Cleanup"]
~~~

### 20.1. Tổ chức before/after/finally

~~~text
beforeAll:
  verify test device identity
  verify synthetic account fixtures
  allocate unique run/attempt artifact namespace
  start bounded logs/video as configured

test:
  record step markers
  execute UI actions/assertions
  on failure capture screenshot/tree while UI present

finally:
  stop recorder with timeout
  collect logs, crash/runner result
  validate files and redact
  upload according to privacy classification
  preserve original test outcome
  release device, cleanup temporary artifacts
~~~

**Finally không luôn chạy** nếu CI host bị kill cưỡng bức hoặc mất nguồn; cần host/job-level timeout handler và định nghĩa **partial artifacts**. Khi process app chết, collector trên host có thể tiếp tục; khi host chết, không được hứa luôn thu đủ.

### 20.2. Capture hook đúng thứ tự

Trong Android JUnit, TestWatcher có thể nhận callback sau khi ActivityScenarioRule đã đóng Activity tùy thứ tự rules; trên iOS, teardown có thể đóng app trước khi snapshot chạy. Kiểm hình capture thực trên một failure cố ý trong test lab. Với assertions P0, chụp **ngay trước khi ném lỗi** thường đáng tin hơn hook quá muộn.

### 20.3. CI upload có xác nhận

Sau upload, verify artifact store trả receipt/link hợp lệ và manifest tham chiếu được; không tạo link giả. Nếu upload 503, retry theo policy, giữ files nếu còn quyền/dung lượng. Không mark STORED chỉ vì đã gọi upload SDK.

### 20.4. Parallel devices và process isolation

Nếu hai Android devices hoặc iOS Simulators chạy song song:
- đặt serial/UDID per job;
- log/video collectors nhận đúng device;
- file namespace theo run/attempt/device;
- không dùng ADB không chỉ định serial khi có nhiều devices;
- không dùng simctl với đích mơ hồ “booted”;
- cleanup chỉ xóa files thuộc job hiện tại.

### 20.5. Test evidence khác production telemetry

UI test artifacts trong CI và production logs/support khác **quy trình dữ liệu**. Trong production, consent/retention có thể nghiêm ngặt hơn; không tự bật screen recording người dùng thật chỉ vì test lab có video.

## 21. Phân tích flaky UI test bằng nhiều attempts

Một UI test đôi khi thất bại vì app có race; đôi khi vì test thiếu synchronization; đôi khi vì emulator/runner không ổn định. **Flaky** là một tín hiệu cần điều tra, không phải lý do tự cho PASS sau khi chạy lại.

### 21.1. Luôn giữ các attempts tách biệt

~~~text
RUN-042 / UI-SAVE-OFFLINE-007

ATTEMPT-01: FAIL
  Assertion: expected Synced, got Pending
  Screenshot: captured
  Video: captured
  Operation: UP-102-4
  Backend ACK: present at observed time

ATTEMPT-02: PASS
  Assertion: Synced
  Screenshot: not kept per PASS policy
  Video: not recorded
  Operation: UP-102-4 in independent test fixture
~~~

Một retry PASS có thể giúp xác định lỗi timing, nhưng **không sửa** lần FAIL. Nếu lần đầu bị mất quyền truy cập hoặc rò dữ liệu cross-account, đó vẫn là sự cố nghiêm trọng. Đừng overwrite attempt-01 bằng attempt-02.

### 21.2. Phân loại nguồn gây flakiness

| Dấu hiệu | Giả thuyết | Evidence thêm |
|---|---|---|
| Timeout chỉ khi network chậm | Test chờ UI không theo state | Network trace, server ACK, idling |
| Chỉ fail khi keyboard mở | Focus/window issue | Video + screenshot + hierarchy |
| Chỉ fail khi animation đang chạy | Assertion quá sớm | Frame timestamps + stable condition |
| Fail khi test chạy song song | Shared fixtures/device/account | Per-run IDs, backend DB isolation |
| Fail sau previous test | Cleanup/DB leak | Setup/teardown logs, account state |
| Chỉ fail có video recorder | Capture overhead | Control run không record |
| Device mất kết nối | Infrastructure issue | ADB/xcodebuild/simulator logs |
| Một lần lộ dữ liệu A cho B | Product privacy bug P0 | Redacted pre-failure evidence + ACL |

### 21.3. Hướng khắc phục đúng

- Chờ một **điều kiện nghiệp vụ/element state ổn định** thay sleep cứng.
- Với Espresso, dùng idling mechanism phù hợp; với Compose, dùng semantics/test clock/await; với XCUITest, dùng expectation/waitForExistence theo nhu cầu.
- Cố định test fixtures, account, locale, timezone và network profiles.
- Kiểm lifecycle của screenshots và collector không làm thay event order quá mức.
- Khắc phục app state races thay vì chỉ tăng timeout cho mọi test.
- Sau fix, chạy đúng scenario cũ và ghi **new evidence**.

### 21.4. Retry rate và flaky status

Giả sử 5 lần chạy độc lập có 2 FAIL và 3 PASS: **observed failure rate = 2/5 = 40%** trong mẫu này; không tuyên bố tỷ lệ thật ngoài mẫu. Việc retry một attempt trong cùng test run có thể có bias hoặc dùng state khác; phải ghi rõ retry/independent sample. Một test P0 privacy fail một lần vẫn cần NO-GO theo policy, bất kể ba lần sau PASS.

## 22. Screenshot diff và visual regression: cần hiểu baseline

### 22.1. Baseline không phải sự thật tuyệt đối

Một visual regression test so screenshot hiện tại với ảnh baseline/golden. Chênh lệch pixel có thể do:
- font rendering/OS patch;
- density, safe area/notch;
- locale/RTL/Dynamic Type;
- dark mode/dynamic color;
- timestamp/clock/keyboard;
- animation/translucency;
- thiết bị khác resolution;
- **bug UI thật** như nút Save bị che.

Không tự cập nhật golden sau mỗi FAIL mà không review. Cần xác định **đường test fixture, OS/device profile và vùng ảnh** tương ứng.

### 22.2. Ba ảnh giúp triage

| Artifact | Ý nghĩa |
|---|---|
| **baseline.png** | Trạng thái được chấp thuận trên cấu hình tham chiếu |
| **current.png** | Trạng thái thực của run đang FAIL |
| **diff.png** | Vùng khác nhau do tool sinh, cần đọc trong ngữ cảnh |

**Diff không phân biệt lỗi chức năng với thay đổi hợp lệ.** Một nút chuyển vị trí nhưng vẫn accessible có thể được chấp thuận; một button hẹp khiến user không thể chạm có thể nghiêm trọng dù số pixels khác ít. Có cả visual review và interaction tests.

### 22.3. Mặt nạ vùng động

Nếu UI hiển thị clock, random avatar hoặc test-only animation, có thể dùng deterministic data hoặc mask vùng **không chứa tiêu chí cần kiểm**. Không mask nút Lưu, error text, account banner hoặc sensitive preview rồi tuyên bố test đã kiểm chúng. Mọi masking rule cần có owner và lý do.

### 22.4. So sánh tương đương

Chỉ so trực tiếp golden và current khi **cùng screen dimensions, locale, font scale, theme, layout direction, OS policy và relevant app build features**. Nếu test l10n, baseline riêng cho locale hoặc dùng semantic assertions; không cố làm image diff khác ngôn ngữ trở về giống nhau.

### 22.5. Privacy của image diff

Baseline/current/diff đều là images; **diff cũng có thể tái hiện dữ liệu nhạy cảm** từ vùng khác nhau. Privacy gate áp dụng cho cả ba và cho test failure thumbnails. Không đưa screenshot chứa khách hàng lên dịch vụ visual testing bên ngoài khi chưa có authorization/contract phù hợp.

## 23. Accessibility testing: ảnh và video chưa đủ

### 23.1. Test automation tree khác trải nghiệm AT thực

Một XCUITest có thể tìm thấy accessibilityIdentifier, một Compose test có thể tìm tag, nhưng người dùng VoiceOver/TalkBack có thể **không nghe tên đúng, focus sai, không kích hoạt được nút hoặc modal bị trap**. Screenshot chụp màn có chữ “Lưu” **không chứng minh TalkBack đọc được nút đó**.

### 23.2. Evidence bổ sung cần thiết

- Accessibility/semantics tree được sanitize.
- Manual script ghi thứ tự focus và lời đọc dự kiến/thực tế.
- Video có thể thể hiện focus outline/gesture nếu phương pháp ghi hỗ trợ.
- Audio/transcript chỉ khi được phép thu và có nguồn capture thật.
- Font scale, VoiceOver/TalkBack version và OS settings.
- Test task completion: user có thực sự lưu phiếu N-102 được không?

### 23.3. Tình huống lỗi focus sau dialog

~~~text
T0 VoiceOver focus on "Add Photo".
T1 OS photo picker appears.
T2 User dismisses picker.
T3 UI shows Save button, but VoiceOver focus remains
   on an element from dismissed screen.
T4 XCTest detects save.isHittable == true.
T5 Manual VoiceOver user cannot navigate to Save.

Conclusion:
  Visual/UI selector PASS can coexist with
  accessibility task FAILURE.
~~~

Nếu acceptance criteria yêu cầu dùng được với VoiceOver, cần manual/a11y automation evidence tương ứng; không dùng một screenshot PASS để bù.

### 23.4. Lời đọc có thể chứa thông tin riêng tư

Khi reader đọc tên phiếu/khách, transcript hoặc audio recording chứa data. Dùng **fixture giả** và hạn chế retention. Nếu VoiceOver đọc password/OTP ngoài ý muốn, đó là phát hiện privacy/security cần xử lý, không đăng bản ghi công khai.

### 23.5. Hệ điều hành điều khiển một phần UI

Permission sheets, biometric prompts, system file picker và notification center có semantics do OS kiểm soát. Artifact cần chỉ rõ **window/source**; app không thể sửa mọi label trên màn hệ thống. Khi lỗi xuất hiện ở API/platform boundary, phải test handoff và focus recovery, không giả app hoàn toàn kiểm soát UI.

## 24. Điều tra lỗi offline, permission và account switch

### 24.1. SavedLocally khác Synced

Khi user nhấn Save offline:
- **Save local commit** cần readback DB.
- **OutboxPending** cần event với operationId.
- **ServerAcknowledged** cần backend evidence.
- **Synced** cần đúng revision đã ACK và local state cập nhật.

Một screenshot “SavedLocally” chỉ là UI observation; để chứng minh tính nhất quán cần DB/repository/API traces. Nếu app hiển thị “Synced” trước ACK, evidence nên gồm **ảnh + operation logs + server state**.

### 24.2. Permission denied không luôn là app bug

Ví dụ test chờ camera preview nhưng OS permission bị từ chối do state từ previous test:
1. Screenshot cho thấy permission prompt hoặc error fallback.
2. Log cho biết camera permission state.
3. Test setup ghi rõ app install/permission grant.
4. Video cho thấy user có bấm Deny không.
5. Test script có nhánh Denied hợp lệ không.

Nếu feature được thiết kế vẫn dùng được khi Denied, lỗi có thể là **test assumption**. Nếu app crash khi Denied, là **app bug**. Đừng chỉ xem screenshot để đoán.

### 24.3. Cross-account preview leak

~~~text
T0 USER-A xem N-102, UI cache thumbnail ATT-7.
T1 USER-A logout; USER-B login (ORG-2).
T2 USER-B tap stale deep link N-102.
T3 API denies B read N-102.
T4 UI flashes cached ATT-7 for 250 ms.
T5 UI displays "Access denied".
~~~

Một screenshot chụp ở T5 có thể **không thấy leak T4**. Cần pre-failure video hoặc frame-level capture trong lab, kết hợp cache/session/ACL logs. **Một lần lộ nội dung A cho B là P0** theo policy, dù API đã từ chối và dù ảnh tĩnh ở cuối sạch.

### 24.4. Network timeout sau server commit

Nếu server đã ACK UP-102-4 nhưng client mất response, worker retry cùng operationId. Một screenshot Pending không đủ kết luận server chưa commit. Triage cần **server trace, request IDs, local outbox state, UI binding**. Không làm test “xanh” bằng cách đổi assertion thành sleep 30 giây mà chưa hiểu ACK/race.

### 24.5. Các lớp evidence hỗ trợ nhau

| Nghi vấn | Screenshot/video | Log/DB/API |
|---|---|---|
| UI cắt nút khi đổi locale | **Rất hữu ích** | Resource/locale config |
| Chữ “Synced” sai | Hữu ích | **Cần server ACK/revision** |
| Popup permission làm test fail | **Rất hữu ích** | Permission/target SDK |
| Cross-account data leak ngắn | **Video trước failure** | **Owner/cache/ACL trace** |
| App crash save | Có thể chỉ thấy màn sau | **Stack/DB recovery** |
| Test runner mất thiết bị | Có thể không có ảnh | **Host/device connectivity** |

## 25. Triage một failure: từ evidence đến root cause hypothesis

Một gói evidence tốt không có nghĩa kết luận đã chính xác. Người điều tra nên đi qua các bước:

1. **Đọc primary test outcome:** test method, assertion, expected/observed, first failure step.
2. **Xác nhận môi trường:** OS/device, app build, test attempt, locale, font, permissions, network profile.
3. **Kiểm tính đầy đủ evidence:** screenshot/recording/logs có đúng khoảng thời gian, có bị partial hoặc corrupt?
4. **Xem ảnh và video:** có keyboard/dialog/animation/foreground window bất ngờ?
5. **Đọc structured timeline:** event nào đã xảy ra, event nào chưa thấy và tại thời điểm nào?
6. **Nối backend/DB nếu liên quan:** thao tác nào commit, ACK đúng revision chưa, có authz denial không?
7. **Đặt giả thuyết phân tầng:** app, test selector, backend, OS, device, CI infrastructure.
8. **Tái hiện có kiểm soát:** cùng fixture/môi trường và thay đúng một yếu tố mỗi lượt khi hợp lý.
9. **Sửa nguyên nhân, không che dấu hiệu:** ví dụ sửa state observation thay tăng sleep.
10. **Chạy hồi quy:** lưu new run/attempt evidence và xác nhận issue được giải quyết.

### 25.1. Mẫu issue có bằng chứng

~~~text
Issue: UI-SAVE-OFFLINE-007 — Pending badge after server ACK
Severity: P1 (fixture, cần xác nhận tác động production)
Build: rc-7+392
Platform: Android emulator API test profile
Attempt: RUN-042 / ATTEMPT-01
Expected: Synced for revision 4 after server ACK
Observed: Pending at T+5.0s
Screenshot: failure.png, captured T+5.03s
Video: attempt.mp4, begins before Save
App event: UP-102-4 local committed at +1.83s
Backend trace: REQ-44 ACK observed
Hypothesis: UI binding not refreshed or revision reducer stale
Unknown: exact thread ordering; needs deterministic repro
Owner: mobile repository/UI state
Disposition: FAIL, not fixed by retry PASS
~~~

Issue có **hypothesis** chứ không trình bày nguyên nhân chưa chứng minh như sự thật. Evidence references chỉ được xuất khi artifact store đã trả links hợp lệ và access policy phù hợp.

### 25.2. Khi không thể tái hiện

Nếu lỗi chỉ xảy ra một lần, giữ trạng thái **UNREPRODUCED / NEEDS_INVESTIGATION** phù hợp tracking policy, không đóng là “không có bug”. Phân biệt môi trường không giống nhau (device/locale/clock) và log buffer thiếu. Nếu là P0 mất dữ liệu/rò tenant, không dùng tần suất nhỏ làm lý do bỏ qua.

### 25.3. Một bug có nhiều biểu hiện

Crash ở Android 14 và timeout ở Android 15 có thể cùng một root cause (ví dụ transaction không trả kết quả), nhưng **không gộp issues chỉ vì cùng nút Save**. Cần call stack, operation ID/state trace hoặc minimal repro để xác định tương quan. Đánh nhãn hypothesis và giữ original attempts.

### 25.4. Một biểu hiện có nhiều nguyên nhân

“Nút Lưu không tìm thấy” có thể do:
- nhãn đổi sau localization;
- keyboard che button;
- modal chưa đóng;
- test selector sai;
- navigation sang màn login do hết session;
- app crash;
- test runner mất device.

Screenshot + logs + video giúp **loại trừ** giả thuyết. Đừng biến một kiểu timeout chung thành automatic retry vô hạn.

### 25.5. Severity dựa hậu quả, không dựa dung lượng artifact

Một P0 privacy leak có thể được chứng minh bằng video 2 giây và một trace; một gigabyte bugreport không làm lỗi đó “ít nghiêm trọng hơn”. Ngược lại, một failure capture ít evidence chưa đủ để kết luận app security bug. Gate dựa vào **thực tế failure và mức độ tin cậy**, không đo bằng số lượng file.

## 26. Kế hoạch thu thập, ngân sách và release gates

### 26.1. Phạm vi mặc định theo test tier

| Tier | Mặc định | Thu thêm khi FAIL |
|---|---|---|
| **Pull request smoke** | Test result, bounded logs, metadata | Screenshot + hierarchy, video chỉ khi rủi ro |
| **Merge/nightly UI suite** | Result, activity markers, per-attempt metadata | Screenshot/logs và video khi được cấu hình |
| **Flaky diagnostics** | Multiple attempts có ID riêng | Video pre-failure + deterministic trace |
| **Release candidate P0** | Test result, logs, policy-approved recording | Backend/DB correlation, privacy-reviewed evidence |
| **Manual a11y/l10n** | Script, device/OS/settings, observed | Recording/AT transcript khi consent cho phép |
| **Security/privacy** | Sanitized synthetic fixtures, restricted logs | Evidence ở kho hạn chế, không raw private media |

### 26.2. Performance tác động đến kết quả

Một collector có thể:
- chiếm nhiều CPU làm frame drops;
- tăng I/O ảnh hưởng disk full;
- làm network upload thay đổi latency;
- khiến test runner timeout;
- thu quá rộng log buffer và làm mất dòng cũ.

Đo overhead của capture khi cần, và quy định **time budget/size budget** để không gây false failures. Có thể thu video chỉ ở một subset hoặc rerun diagnostic, nhưng **không đổi kết quả lần FAIL ban đầu**.

### 26.3. Evidence quality gates

Một pipeline tốt có thể yêu cầu:
- failure result và stacktrace tồn tại;
- screenshot **OK hoặc reason code nếu không thể capture**;
- video khi policy bắt buộc phải có **START before step** và playable;
- logs có khoảng trước/sau failure;
- manifest không chứa secret;
- upload receipt và checksums khi lưu;
- linked artifact access phù hợp role.

Nếu quality gate fail, report **EVIDENCE_INCOMPLETE** và có thể block release cho một P0 không thể chẩn đoán theo policy. Nhưng không tự chuyển app test từ PASS sang FAIL vì artifact storage lỗi — ghi riêng **pipeline quality**.

### 26.4. Product release gates

| Gate | Ví dụ | Quyết định |
|---|---|---|
| **Functional P0** | Không thể lưu phiếu offline | NO-GO khi FAIL |
| **Privacy P0** | Cache USER-A lộ trong USER-B | NO-GO dù API denied |
| **Durability P0** | Note báo SavedLocally nhưng DB chưa commit | NO-GO |
| **Security capture** | Raw token lộ trong CI artifacts | Chặn chia sẻ, xử lý incident |
| **P0 NOT_RUN/BLOCKED** | Chưa có test trên device bắt buộc | NO-GO theo policy |
| **Flaky P0** | Có một lần leak rồi các lần sau PASS | Điều tra/block, không coi đã sửa |
| **Ordinary P2 visual** | Spacing thay 2px, không ảnh hưởng task | Review/backlog theo policy |

### 26.5. Phân biệt ba bộ kết luận

1. **Product test result:** app có đạt acceptance criteria hay không.
2. **Evidence pipeline result:** artifacts có đủ, an toàn và truy cập được hay không.
3. **Release decision:** xem các mandatory gates, waiver/owner/risks.

Ba kết luận này liên quan nhưng không thay thế nhau. Một test FAIL có thể có evidence pipeline PASS, release NO-GO; một test PASS có thể có video upload lỗi và cần sửa collector nhưng không đồng nghĩa app hỏng.

### 26.6. Cập nhật quy trình sau incident

Nếu một P0 lọt release vì screenshot chụp sau leak nên trông sạch:
- thêm video capture/tracing ở risk path;
- bổ sung account ownership events;
- tách test result và evidence capture failure;
- bổ sung redaction/retention;
- update test matrix và training;
- chứng minh fix bằng một test có điều kiện và explicit expected.

**Bằng chứng phải giúp giảm thời gian sửa lỗi mà không tạo một nguồn rò dữ liệu mới.**

## 27. Ma trận 60 ca kiểm thử thu log, ảnh và video khi UI FAIL

Đây là **test plan**, không phải bằng chứng đã chạy. Mỗi ca cần **testId, build, platform/device/OS, data fixture, steps, Expected, Observed, artifacts và outcome**. Các ca về ảnh/video không được mặc nhiên PASS nếu API trả success mà file không tồn tại/không đọc được.

### 27.1. Android — 20 ca

| ID | Tình huống | Expected |
|---|---|---|
| **A01** | Espresso assertion không thấy nút Save | Giữ assertion FAIL, chụp gần failure |
| **A02** | JUnit TestWatcher failed, UiDevice.takeScreenshot trả true | PNG có bytes/đọc được và đúng attempt |
| **A03** | UiDevice.takeScreenshot trả false | capture=FAILED, assertion vẫn FAIL |
| **A04** | ActivityScenarioRule cleanup trước screenshot hook | Test phát hiện ảnh sai window, sửa rule ordering |
| **A05** | ADB screencap ở test device được cấp serial | Ảnh đúng thiết bị, PNG valid |
| **A06** | PowerShell binary redirect làm hỏng PNG | Phát hiện checksum/decode fail, ưu tiên pull |
| **A07** | Screenrecord chạy từ trước Save đến failure | Video có pre-failure steps và playable |
| **A08** | Video start sau assertion failure | Mark PARTIAL, không nhận full repro |
| **A09** | Screenrecord chạm giới hạn thời lượng | Mark truncated/partial, không claim full session |
| **A10** | Video không có audio TalkBack | Không tuyên bố đã kiểm pronunciation |
| **A11** | App crash khi Save | Crash/OS logs + pre-failure video, screenshot có thể absent |
| **A12** | UI test timeout nhưng app vẫn sống | Không tự gán app crash nếu không có crash evidence |
| **A13** | Logcat app PID đổi sau process death | Timeline giữ source/IDs, không bỏ crash buffer |
| **A14** | Buffer Logcat vòng, thiếu stack | Mark LOG_PARTIAL, không ghi “không có lỗi” |
| **A15** | UIAutomator hierarchy chứa note body giả | Privacy gate trước upload |
| **A16** | App đổi locale vi-VN→en-US giữa test | Screenshot/metadata ghi locale/capture step |
| **A17** | Permission dialog phủ lên Save button | Ảnh + tree xác định window OS thay vì lỗi selector |
| **A18** | Android font scale cao che nút | Ảnh và task assertion cho biết clipping/tap impossible |
| **A19** | A logout/B login, cached A preview xuất hiện ngắn | Pre-failure video/log chứng minh leak, P0 |
| **A20** | ADB disconnected trước pull | capture=MISSING/ERROR, giữ runner status và host logs |

### 27.2. iOS/iPadOS — 20 ca

| ID | Tình huống | Expected |
|---|---|---|
| **I01** | XCUITest Save không tồn tại | Screenshot đính trước XCTFail, outcome FAIL |
| **I02** | XCTAttachment(screenshot:) thêm qua add | Xcode test results hiển thị attachment |
| **I03** | XCTAttachment .keepAlways với PASS | Attachment giữ theo cấu hình đã chọn |
| **I04** | XCTContext activity cho Save/Sync | Bằng chứng gắn đúng step/test |
| **I05** | Screenshot sau teardown đóng app | Test phát hiện sai thời điểm, sửa capture hook |
| **I06** | XCUIScreen toàn màn và app.screenshot | Chọn nguồn phù hợp system dialog/app window |
| **I07** | XCUIElement screenshot bị clipped | Có screenshot broader context khi cần |
| **I08** | xcodebuild test tạo result bundle | .xcresult có test results hoặc report partial rõ |
| **I09** | xcresulttool export attachments fail | Export ERROR, test FAIL không đổi |
| **I10** | Hai parallel Simulators cùng boot | UDID riêng, video không bị trộn |
| **I11** | simctl screenshot trên Simulator được cấp | Image đúng runtime/device/frame |
| **I12** | simctl recordVideo bắt đầu trước UI steps | Pre-failure video playable |
| **I13** | Recorder bị CI host kill đột ngột | Video PARTIAL/CORRUPT, không giả OK |
| **I14** | iOS app crash rồi XCTest tiếp tục | Crash log và timeline, screenshot có thể là Home |
| **I15** | waitForExistence timeout nhưng app không crash | Không gán termination khi thiếu evidence |
| **I16** | VoiceOver focus trap nhưng visual button hiển thị | AT script/tree bổ sung, screenshot không đủ |
| **I17** | Dynamic Type làm Save không thể nhấn | Screenshot + interaction failure + font setting |
| **I18** | OSLog có private fields | Không ép mở secret, privacy classification rõ |
| **I19** | Test trên iPhone thật cần recording | Dùng physical-device flow được phép, không simctl giả |
| **I20** | B mở stale universal link từ account A | Evidence đã redact và backend ACL, P0 nếu lộ cache |

### 27.3. CI, security và nghiệp vụ — 20 ca

| ID | Tình huống | Expected |
|---|---|---|
| **B01** | ATTEMPT-01 FAIL, ATTEMPT-02 PASS | Lưu hai attempts, không overwrite FAIL |
| **B02** | Artifact upload 503 nhưng UI assertion PASS | Product PASS, pipeline upload ERROR |
| **B03** | Product FAIL nhưng screenshot/video upload OK | Product FAIL không biến PASS |
| **B04** | PNG 0 bytes | Capture INVALID, không đính link thành công |
| **B05** | MP4 >0 bytes nhưng decoder không mở | VIDEO_CORRUPT, không claim full repro |
| **B06** | Log buffer chỉ chứa phần sau crash | LOG_PARTIAL, window ghi rõ |
| **B07** | Device UTC lệch server 4 s | Dùng correlation/clock skew, không suy delay sai |
| **B08** | runId hoặc testId chứa ký tự path traversal | Reject/sanitize trước khi ghi file |
| **B09** | Hai CI jobs dùng cùng filename | Namespace tránh overwrite/trộn evidence |
| **B10** | Token bearer lọt vào log | Privacy gate FAIL, không upload raw |
| **B11** | Screenshot chứa tên khách thật | Quarantine/reproduce synthetic trước chia sẻ |
| **B12** | Redaction làm thay ảnh | SHA-256 tính lại sau sanitize |
| **B13** | Screenshot vùng FLAG_SECURE màu đen | Không bypass OS, bổ sung safe state logs |
| **B14** | Visual diff có dynamic date/clock | Deterministic fixture/mask có giải thích |
| **B15** | Visual baseline khác OS resolution | Không so pixel như cùng một cấu hình |
| **B16** | Server ACK revision 4, UI revision 5 Pending | Không kết luận toàn note Synced |
| **B17** | Local commit thành công nhưng UI nói Synced trước ACK | Product FAIL dù ảnh đẹp |
| **B18** | Cross-tenant thumbnail lộ 250 ms trước denied | Video/ACL evidence, privacy P0 NO-GO |
| **B19** | P0 test NOT_RUN thiếu thiết bị | NO-GO theo release policy, không tự PASS |
| **B20** | Bản CI sau fix chạy lại, artifact store link cũ expired | Gắn new evidence và issue history, không bịa link |

**Tổng 60 ca:** A01–A20, I01–I20, B01–B20. Các Expected ở bảng là **kết quả mong đợi**, chưa được quan sát. Khi tool không thu được evidence, ghi **FAILED/PARTIAL** cho capture và kết quả test theo dữ liệu có thật, không điền PASS vì hướng dẫn có ví dụ screenshot.

### 27.4. Chọn tầng kiểm thử phù hợp

- **Unit:** manifest validation, naming sanitizer, retention policy, redaction rules, capture-status reducer.
- **Android instrumentation:** TestWatcher, UIAutomator screenshot/hierarchy, Espresso/Compose assertions.
- **iOS XCTest:** XCTAttachment, XCTContext activity, screenshot before XCTFail, xcresult export.
- **CI integration:** ADB/simctl orchestration, recorder lifecycle, upload/receipt/checksum.
- **Device lab:** crash/process death, permission prompts, screen recording thực, high font scale, VoiceOver/TalkBack.
- **Backend integration:** operation ID/request ID/ACK và tenant authorization.
- **Security review:** log/PNG/MP4/xcresult/metadata có secret/PII hay không.

### 27.5. Mẫu execution record

~~~text
TEST_ID          : B18
RUN_ID           : RUN-20261215-042
ATTEMPT_ID       : ATTEMPT-01
BUILD            : rc-7+392
PLATFORM         : Android or iOS device profile
OS/LOCALE        : [record actual]
FIXTURES         : USER-A/ORG-1, USER-B/ORG-2, N-102
STEP             : Open stale deep link in USER-B session
EXPECTED         : Never show USER-A content
OBSERVED         : [fill only after real execution]
SCREENSHOT       : [status/time/privacy]
VIDEO            : [start/end/capture status]
LOG              : [source/window/correlation]
BACKEND_TRACE    : [redacted reference]
TEST_OUTCOME     : NOT_RUN
EVIDENCE_OUTCOME : NOT_APPLICABLE
~~~

### 27.6. Không biến sample code thành test evidence

Một hàm chụp screenshot compile được không chứng minh nó chạy trước teardown; một video command trong tài liệu không bảo đảm file playable; một Xcode result bundle không tự chứng minh user có thể dùng VoiceOver; một ảnh Pending không chứng minh server chưa ACK. **Chỉ sau thực thi trên đúng build/environment mới ghi Observed và PASS/FAIL thật.**

## 28. Bài tập FieldNotes: ảnh, video, retry và evidence nhạy cảm

### 28.1. Quy tắc chung

Ba ca **A, B, C hoàn toàn độc lập**. Mốc giờ, test IDs, accounts và artifacts là **fixtures mô phỏng**, không có file thật được đính kèm. Không cộng số artifacts, thời điểm hoặc data từ ca này sang ca khác.

**Chính sách FieldNotes:**
1. Mỗi attempt có ID riêng; **không overwrite** attempt trước khi retry.
2. Test outcome và evidence outcome là hai trạng thái độc lập.
3. Video chỉ chứng minh các bước nằm **trong khoảng recording**.
4. Screenshot chứng minh nội dung ở **thời điểm capture**, không phải quá khứ.
5. Artifacts có dữ liệu thật nhạy cảm không được upload/share nguyên bản vào kho chung.
6. FAIL rồi retry PASS → ghi **FLAKY/NEEDS_INVESTIGATION**, không xóa FAIL.
7. **P0 cross-tenant disclosure → NO-GO** dù backend đã denied.
8. Artifact phải **valid/playable và linked đúng attempt** mới tính là available.
9. Các ca độc lập có test environment riêng.
10. Trong dự án thực, chưa chạy thì outcome **NOT_RUN**; đây là bài toán giả định.

### 28.2. Ca A — Android FAIL rồi PASS, video ghi từ trước hành động

Một UI test Android emulator dùng USER-A/N-102, test ID **UI-SAVE-014**, run **RUN-101**. Hai attempts chạy lần lượt, mỗi lần reset fixture như nhau; không có thông tin cá nhân thật.

**ATTEMPT-01:**

~~~text
T+00.000s  Test starts.
T+01.000s  Video recording starts.
T+04.000s  User taps "Lưu phiếu".
T+04.020s  App log: SavedLocally.
T+05.200s  App log: OutboxPending.
T+12.000s  Assertion expects Synced, UI shows Pending -> FAIL.
T+12.040s  Failure screenshot saved.
T+13.000s  Recorder stops; video is finalized and playable.
~~~

Artifacts ATTEMPT-01 đã xác minh hợp lệ, đều synthetic: **result.json, failure.png, attempt.mp4, app-log.txt, hierarchy.xml** — tổng **5 files**. Không có bugreport hoặc server log khác trong dữ kiện.

**ATTEMPT-02** chạy lại và **PASS**. Theo policy PASS, chỉ giữ **result.json** — tổng **1 file**, không có screenshot/video khác.

**Câu hỏi Ca A:**
1. Bao nhiêu attempts, FAIL và PASS?
2. Observed failure rate trên hai attempts bằng bao nhiêu?
3. Video ATTEMPT-01 dài bao nhiêu giây?
4. Video có chứa hành động tap Save ở T+4 s không?
5. Screenshot được chụp sau assertion FAIL bao nhiêu milliseconds?
6. Tổng artifact files của hai attempts bằng bao nhiêu?
7. Có được overwrite ATTEMPT-01 bằng ATTEMPT-02 vì đã PASS không?
8. Có thể kết luận backend chưa ACK chỉ từ ảnh Pending không?
9. Cần evidence gì phân biệt UI binding stale với backend timeout?
10. Nếu MP4 có tên file nhưng không playable, capture status phải thế nào?

### 28.3. Ca B — iOS XCTest có một screenshot chứa PII

Ca B độc lập. XCUITest trên Simulator chạy test **UI-ATTACH-021**, outcome **FAIL** do modal không đóng. Test tạo ba XCTAttachment screenshots đã export thành ba PNG tên an toàn:
- **step-01.png:** màn danh sách toàn synthetic — **SAFE**.
- **step-02.png:** attachment preview chứa **tên khách hàng thật** — **SENSITIVE**, bắt buộc quarantine, không share nguyên bản.
- **failure.png:** màn modal toàn synthetic — **SAFE**.

Có một video **attempt.mp4** chỉ chứa synthetic frames, **SAFE** và playable. Có một **.xcresult bundle** chứa **cả ba screenshots** kể cả screenshot sensitive, nên bundle **phải được hạn chế/quarantine**. Tất cả files tồn tại, privacy gate đã kiểm. Các SAFE assets có thể upload lên kho nội bộ; chưa có redaction được phê duyệt cho step-02. Video là file riêng, không có logs/manifest được tính.

**Câu hỏi Ca B:**
1. XCUITest outcome là gì?
2. Có bao nhiêu screenshot attachments?
3. Bao nhiêu screenshots được share nguyên bản?
4. Bao nhiêu screenshots bị quarantine?
5. Trong nhóm **3 PNG + 1 video**, bao nhiêu SAFE assets có thể upload?
6. Có được upload nguyên .xcresult vào kho nội bộ chung không?
7. Tổng bao nhiêu asset objects phải hạn chế trong **3 PNG + 1 video + 1 xcresult**?
8. XCTAttachment lifetime .keepAlways có chứng minh không chứa PII không?
9. Nếu test FAIL nhưng upload video thành công, test có thành PASS không?
10. Cần thay đổi fixture/pipeline thế nào để không tạo raw sensitive screenshot lần sau?

### 28.4. Ca C — video thấy leak 250 ms, screenshot cuối sạch

Ca C độc lập. USER-A thuộc ORG-1 từng xem N-102 và cache thumbnail ATT-7. USER-A logout, USER-B thuộc ORG-2 login trên cùng thiết bị; B **không có quyền** N-102.

~~~text
T0    Video bắt đầu với dữ liệu tổng hợp.
T1    B tap stale deep link N-102.
T2    App request N-102 bằng token B.
T3    Backend denied, không trả nội dung N-102
      và không ghi thay đổi server DB.
T4    Client bug hiển thị thumbnail ATT-7 thuộc A
      trong đúng 250 ms trước khi xóa.
T5    500 ms sau khi T4 kết thúc, screenshot failure:
      chỉ thấy "Không có quyền".
T6    Video dừng; đã ghi đầy đủ khoảng T4.
~~~

Evidence được cho gồm **bốn nguồn**: video SAFE synthetic, screenshot SAFE, client log **CACHE_RENDER_OWNER_MISMATCH**, backend trace **AUTHZ_DENIED**. Không có screenshot riêng tại T4.

**Câu hỏi Ca C:**
1. Backend authorization tại T3 đã chặn đọc không có quyền chưa?
2. Có disclosure tại client không dù backend denied?
3. Screenshot T5 có chứng minh T4 không xảy ra không?
4. Video có hữu ích hơn ảnh tĩnh cho lỗi 250 ms không?
5. P0 policy dẫn đến GO hay NO-GO?
6. Có bao nhiêu nguồn evidence được cho?
7. Nếu chỉ có screenshot T5, có được gọi end-to-end account isolation PASS không?
8. Nên sửa cache/UI, worker/repository và backend theo hướng nào?
9. Test hồi quy phải assert điều gì **trong toàn bộ khoảng từ T1 đến denied**?
10. Nếu fixture dùng ảnh khách thật, thu/chia sẻ evidence phải đổi thế nào?

### 28.5. Bài nộp thực hành

Ngoài các câu trả lời:
1. Vẽ timeline từ action đến assertion/capture/teardown.
2. Viết Android TestWatcher screenshot hook kiểm kết quả, giữ lỗi gốc.
3. Mô tả ADB logcat/screencap/screenrecord với device owner.
4. Viết XCTest XCTAttachment trước XCTFail.
5. Thiết kế xcresult artifact export, status và privacy.
6. Thiết kế recorder start-before-test/stop/finalize/validation.
7. Manifest có runId/testId/attemptId/capture time/privacyClass.
8. Privacy gate SAFE/RESTRICTED/REDACTED.
9. Retry không overwrite ATTEMPT-01.
10. Phân biệt PRODUCT_FAIL và EVIDENCE_CAPTURE_FAILED.
11. Chỉ ra tại sao screenshot sau crash có thể thấy launcher.
12. Hai lỗi cần video hơn ảnh.
13. Hai lỗi cần API/DB logs hơn ảnh.
14. Monotonic vs UTC và correlation ID.
15. Chọn ít nhất **12 ca** ở mục 27, ghi Expected/Observed/evidence.
16. Tổ chức test locale/font/permission prompt.
17. Tại sao badge Synced không chứng minh server ACK?
18. VoiceOver/TalkBack focus script và transcript.
19. Nêu ít nhất 10 anti-patterns dữ liệu artifacts.
20. Đề xuất release gates privacy P0 và flaky triage.

### 28.6. Giới hạn suy luận

Không kết luận video Ca A chứa launch event ở T0 vì recorder chỉ bắt đầu T+1; nó **có chứa tap Save** tại T+4. Ca B kiểm **privacy of artifacts**, không phải lỗi phân quyền của Ca C. Ca C có backend denial đúng nhưng client leak sai; không lấy backend PASS làm bằng chứng toàn luồng PASS.

## 29. Đáp án tự đối chiếu và phân tích ba ca

### 29.1. Ca A: một FAIL, một PASS vẫn phải giữ hai attempts

**ATTEMPT-01** FAIL ở T+12 s. **ATTEMPT-02** PASS. Trong đúng **hai attempts** theo đề, tỷ lệ observed failures là:

\[
\frac{1\ \text{FAIL}}{2\ \text{attempts}}\times100\%=50\%.
\]

Đây là **50% trong fixture hai lần chạy**, không phải xác suất fail thực tế ngoài sản phẩm. Test nên được gắn **FLAKY/NEEDS_INVESTIGATION** hoặc trạng thái tương đương và giữ evidence attempt-01.

**Thời lượng video:** bắt đầu T+1 s, dừng T+13 s → **12 giây**. Tap Save ở T+4 s nằm trong khoảng ghi; video **không chứa** test startup từ T+0 đến T+1. Screenshot ở T+12.040 s sau FAIL tại T+12.000 s → **40 ms**.

**Số files:** ATTEMPT-01 có 5 artifacts, ATTEMPT-02 có 1 → **6 files**, phân tách theo attempt. Không có lý do suy thêm một video PASS hoặc backend log.

| Chỉ tiêu | Đáp án Ca A |
|---|---:|
| Attempts | **2** |
| FAIL / PASS | **1 / 1** |
| Observed failure rate | **50%** |
| Video duration ATTEMPT-01 | **12 giây** |
| Tap Save có trong video? | **Có** |
| Screenshot sau failure | **40 ms** |
| Artifacts ATTEMPT-01 | **5** |
| Artifacts ATTEMPT-02 | **1** |
| Total artifacts | **6** |
| Bắt buộc giữ FAIL lần đầu? | **Có** |

Ảnh UI Pending chỉ xác định UI đã hiển thị Pending lúc capture; **không chứng minh server chưa ACK**. Để phân biệt backend timeout với UI stale binding, cần request/operation ID, backend ACK trace, local outbox/revision status và UI state update logs. Nếu video không playable, trạng thái **VIDEO_CORRUPT/FAILED** (không OK) theo manifest policy, dù file tồn tại.

### 29.2. Ca B: SAFE files có thể share, .xcresult chứa sensitive vẫn phải hạn chế

XCUITest outcome **FAIL** vì modal không đóng. Có đúng **3 screenshots**:
- **2 SAFE:** step-01.png và failure.png.
- **1 SENSITIVE:** step-02.png, quarantine.
- **1 SAFE video** attempt.mp4 riêng.

Trong nhóm **3 PNG + 1 MP4**, có **3 SAFE assets** để upload vào kho nội bộ theo policy: 2 PNG + 1 video. Không upload step-02 nguyên bản.

**.xcresult bundle** chứa ba screenshots kể cả step-02; vì vậy chính bundle **có sensitive content**, phải đặt trong vùng hạn chế/quarantine, không đăng kho chung. Trong nhóm 3 PNG + 1 video + 1 bundle, có **2 asset objects bị hạn chế**: step-02.png và .xcresult. Đây là hai container/files chứa **cùng nguồn PII**, không nhất thiết là hai disclosure độc lập về nghiệp vụ.

| Chỉ tiêu | Đáp án Ca B |
|---|---:|
| XCUITest outcome | **FAIL** |
| Screenshot attachments | **3** |
| SAFE screenshots | **2** |
| SENSITIVE screenshots | **1** |
| SAFE files trong 3 PNG + 1 video | **3** |
| Restricted objects trong 3 PNG + 1 video + bundle | **2** |
| Upload toàn .xcresult vào kho chung? | **Không** |
| Upload SAFE video làm test PASS? | **Không** |

**.keepAlways** chỉ điều khiển **retention của attachment**, không phân loại nội dung và không chứng minh privacy. Giải pháp gốc: test account/image fixtures tổng hợp, cấm dùng dữ liệu khách thật trong UI automation; privacy gate trước upload (và lý tưởng **trước tạo raw sensitive artifact**), scan cả result bundle và exported files, access control/retention riêng cho incident.

### 29.3. Ca C: backend chặn đúng nhưng UI rò trong 250 ms

Backend ở T3 đã **denied B read N-102** và không trả nội dung/không mutate server DB theo đề; đây là bằng chứng tốt cho API authorization ở request đó. Tuy nhiên app hiển thị thumbnail A trong session B tại T4 trong **250 ms** — **client-side information disclosure P0**. Một khoảng rất ngắn vẫn là leak.

Screenshot T5 chụp **500 ms sau khi T4 kết thúc** chỉ cho thấy thông báo “Không có quyền” ở T5, không thể phủ nhận T4. Video đã bắt đầu T0 và chứa T4, nên **video phù hợp hơn ảnh đơn** để phát hiện transient flash. App log CACHE_RENDER_OWNER_MISMATCH và backend trace AUTHZ_DENIED giúp nối bằng chứng với ownership và source.

**Tổng bốn nguồn evidence**: video, screenshot, client log và backend trace.

| Thành phần | Kết luận |
|---|---|
| Backend API authorization | **PASS** cho request B đã xét |
| Client cache ownership | **FAIL** |
| UI transient exposure | **P0 FAIL** |
| Screenshot cuối sạch | Không chứng minh toàn hành trình sạch |
| Pre-failure video | Có đoạn leak 250 ms |
| End-to-end account isolation | **FAIL** |
| Quyết định release | **NO-GO** |

**Sửa client**: cache và thumbnail phải partition/invalidate theo account/tenant; UI không render record A từ cache khi B active, kiểm session generation trước mọi async callback/deep link. **Sửa worker/repository nếu liên quan**: operation của A không dùng token B; stale subscriptions canceled/scoped. **Backend**: giữ object-level authorization và bổ sung negative tests attachment URLs/deep links. Trên toàn bộ T1→denied, test phải assert **không có frame/semantics state nào phơi A data cho B**, không chỉ assert ảnh cuối cùng.

Nếu fixture là ảnh khách thật, không được đưa nguyên video/screenshot lên kho chung: chuyển sang synthetic data, hạn chế capture nếu chưa có approval, quarantine/delete theo policy và xử lý như security incident nếu dữ liệu đã lộ qua pipeline.

### 29.4. Tóm tắt ba ca độc lập

~~~text
Ca A — Android flaky test:
  Attempt 01 FAIL, attempt 02 PASS
  Observed fail rate = 1/2 = 50%
  Video = 13s - 1s = 12s
  Screenshot delay = 12.040s - 12.000s = 40ms
  Artifacts = 5 + 1 = 6
  Keep FAIL evidence, do not overwrite.

Ca B — iOS artifact privacy:
  XCTest outcome = FAIL
  Screenshots = 3 (2 SAFE, 1 SENSITIVE)
  Video = 1 SAFE
  Shareable SAFE files = 3
  Restricted objects = sensitive PNG + xcresult = 2
  Keep privacy gate; no raw bundle in shared store.

Ca C — UI disclosure:
  Backend denies unauthorized request.
  UI still leaks for 250ms -> P0.
  Screenshot at T5 cannot negate leak at T4.
  Evidence sources = 4.
  Release decision = NO-GO.
~~~

### 29.5. Thang đánh giá

| Tiêu chí | Trọng số | Điều kiện đạt |
|---|---:|---|
| Ca A: attempts, time arithmetic và flakiness | 25% | 50%, 12 s, 40 ms, 6 files, giữ FAIL |
| Ca B: privacy và XCTAttachment retention | 25% | 2 SAFE PNG, 3 SAFE assets, 2 restricted objects |
| Ca C: temporal evidence và authorization | 25% | Backend deny không bù P0 client leak |
| Android/iOS capture workflows | 10% | ADB/UIAutomator/XCTest/simctl đúng phạm vi |
| CI manifest và issue report | 10% | Run/attempt/source/capture status rõ |
| Security/ethics | 5% | Synthetic fixtures, redaction và access control |

Tổng **100%**. Không đạt nếu **overwrite failure bằng retry PASS**, đếm screenshot ở T5 là bằng chứng T4 không xảy ra, hoặc upload nguyên xcresult bundle có PII chỉ vì phần lớn ảnh trong đó an toàn.

## 30. 50 anti-patterns thường gặp khi thu bằng chứng UI test thất bại

1. **Chỉ in AssertionError rồi kết thúc**, không lưu test step/device/locale.
2. **Chụp ảnh sau teardown**, dẫn tới ảnh launcher thay vì màn hình fail.
3. **Đánh dấu screenshot OK khi takeScreenshot trả false**.
4. **Không kiểm file PNG có bytes và decode được**, upload tệp hỏng.
5. **Chụp video sau khi assertion fail**, rồi nói video ghi cả hành trình.
6. **Không finalize MP4 trước khi pull/upload**, video có dung lượng nhưng không play được.
7. **Cho rằng Android screenrecord truyền thống có audio**, kết luận TalkBack pronunciation từ video câm.
8. **Không ghi giới hạn thời gian screenrecord**, video bị dừng mà report full repro.
9. **Không chỉ định ADB serial khi nhiều devices chạy song song**, trộn evidence.
10. **Dùng simctl booted mơ hồ với nhiều Simulators**, chụp nhầm app/thiết bị.
11. **Không lưu OS version/device model/font scale/locale**, không tái hiện.
12. **Chỉ lọc Logcat theo một PID**, mất crash lines khi process restart.
13. **Xóa logcat chung trước test trên device chia sẻ**, phá evidence của job khác.
14. **Logcat có nhiều dòng thì nghĩ là đủ**, không có run/operation correlation.
15. **Gộp runner/app/system/backend logs không gắn source**, đảo thứ tự sự kiện.
16. **Trừ wall-clock host/server/device mà không xét clock skew**, suy latency sai.
17. **Lấy monotonic counters từ hai devices để tính duration**, không cùng clock domain.
18. **Chỉ có screenshot Pending rồi kết luận server chưa ACK**, bỏ backend trace.
19. **Coi video không thấy lỗi trong một khoảng đã bị cắt nghĩa là lỗi không xảy ra**.
20. **Coi screenshot cuối không lộ nội dung nghĩa là không có transient data leak**.
21. **Không có failure hook hoặc failure hook chạy sau cleanup**, evidence không có giá trị.
22. **Để screenshot capture exception nuốt assertion gốc**, test FAIL thành PASS.
23. **Artifact upload 503 làm test outcome chuyển PASS/FAIL tùy tiện**, trộn hai loại kết quả.
24. **Chỉ kiểm upload SDK không throw**, không xác nhận receipt/file tồn tại.
25. **Tự bịa artifact URL trong bug report**, link không truy cập được.
26. **Lưu screenshot vào app cache rồi giả CI đã kéo được**, thiếu collector.
27. **Không tách runId/testId/attemptId**, retry overwrite lần FAIL đầu.
28. **Chạy lại một lần PASS rồi gọi flake đã sửa**, không điều tra race.
29. **Quarantine P0 data leak để CI xanh**, vẫn phát hành lỗi.
30. **Tự tăng sleep cho mọi timeout**, không kiểm idling/state semantics.
31. **Tin visual diff đủ chứng minh mọi accessibility semantics**, không thử reader.
32. **Tin test selector tồn tại thì button chắc chắn được người dùng nhấn được**, bỏ hit target/focus.
33. **Tự đổi golden screenshot mỗi khi khác ảnh**, che regression thật.
34. **Mask vùng nút/error cần kiểm để giảm diffs**, giảm giá trị test.
35. **So ảnh từ hai devices/OS/locale khác nhau như cùng baseline**, báo false failures.
36. **Đọc Xcode attachment retention .keepAlways như chứng nhận dữ liệu an toàn**, không scan privacy.
37. **Upload nguyên .xcresult chứa PII vì hai screenshot còn lại sạch**, rò qua bundle.
38. **Chỉ redact exported PNG, quên raw result bundle/video/logs**, vẫn lộ dữ liệu.
39. **Dùng tên khách/file thật làm filename artifact**, PII trong metadata.
40. **Đưa access token/OTP/password vào Logcat hoặc OSLog public**, tạo security issue.
41. **Cố bypass FLAG_SECURE/secure input để video hiện secrets**, sai mục tiêu bảo vệ.
42. **Dùng dữ liệu production làm fixture CI khi không có phép**, vi phạm privacy.
43. **Lưu raw bugreport của thiết bị thật vô hạn**, thu quá mức cần thiết.
44. **Để artifact store công khai và không có TTL/audit**, lộ lâu dài.
45. **Coi SHA-256 là mã hóa**, chia sẻ sensitive screenshot vì có checksum.
46. **Không kiểm video/screenshot decoder và MIME**, báo OK file hỏng.
47. **Xóa bản lỗi trước khi triage vì retry đã PASS**, mất thời điểm gây lỗi.
48. **Ghi PASS cho test chưa chạy vì sample code trông đúng**, không có observed data.
49. **Tính một P0 cross-account leak là P2 visual glitch**, không release gate phù hợp.
50. **Không cập nhật test collector sau incident**, tiếp tục chụp sai lúc và lặp lại lỗi.

### 30.1. Nhận diện mức độ lỗi

Không phải mọi anti-pattern đều P0. Một tên file thiếu runId có thể là P2 nếu file vẫn truy xuất được, nhưng một log có access token có thể là incident bảo mật nghiêm trọng. Một screenshot chụp sau teardown có thể khiến team kết luận sai và bỏ lọt P0; mức độ tùy hậu quả thực, không chỉ loại file.

### 30.2. Giải pháp không phải “thu càng nhiều càng tốt”

Một bộ evidence đúng thời điểm, có ID và privacy gate **có giá trị hơn** một video dài hàng giờ hoặc full device logs có dữ liệu khách. Cần thu theo **mục tiêu chẩn đoán**, lưu đúng thử nghiệm, và giữ mức tối thiểu cần thiết.

### 30.3. Kiểm anti-pattern ngay trong pipeline

Có thể viết collector integration tests để cố tình:
- tạo PNG 0 bytes;
- tạo MP4 chưa finalize;
- dùng testId chứa path traversal;
- dùng cùng filename hai parallel attempts;
- chèn chuỗi fake token pattern vào test log;
- giả upload 503;
- báo screenshot capture false;
- tạo một xcresult test fixture có attachment marked RESTRICTED.

Expected: pipeline **phát hiện/khóa upload hoặc gắn FAILED status**, nhưng vẫn bảo toàn **primary UI test outcome** và không tạo link giả.

## 31. Checklist triển khai capture và phát hành UI test suite

### 31.1. Thiết kế test/evidence ngay khi tạo feature

- [ ] Mỗi UI test có testId và acceptance criteria rõ.
- [ ] Có test-run/attempt IDs độc lập, kể cả retry.
- [ ] Có app build hash/version, platform/OS, device serial alias/UDID.
- [ ] Có locale, font scale, theme, accessibility settings khi tác động.
- [ ] Có network/permission/foreground lifecycle profile.
- [ ] Dữ liệu test tổng hợp, không dùng customer photos/tokens thật.
- [ ] Các events nghiệp vụ có names rõ, không log payload nhạy cảm.
- [ ] Có operationId/requestId/traceId nối local–backend khi phù hợp.
- [ ] Định nghĩa capture point **trước teardown** cho assertions quan trọng.
- [ ] Chọn khi nào cần screenshot, video, hierarchy hoặc network trace.
- [ ] Phân biệt log source app/test/OS/host/backend.
- [ ] Test primary outcome và evidence capture outcome được giữ tách.

### 31.2. Android automation

- [ ] AndroidX Test/UIAutomator dependencies/runner tương thích.
- [ ] UIAutomator takeScreenshot trả bool được kiểm.
- [ ] Failure hook không nuốt AssertionError hoặc làm status giả.
- [ ] RuleChain/ActivityScenario cleanup order được test bằng failure cố ý.
- [ ] Screenshot path thuộc test package/collector, không lấy customer name.
- [ ] PNG file valid, readable và đúng attempt.
- [ ] UI hierarchy snapshot được thu khi thật sự có lợi.
- [ ] UI tree không chứa PII chưa được phép upload.
- [ ] Logcat window có source buffers/timestamp tương ứng.
- [ ] App crash/process death có logs ngoài PID cũ khi khả dụng.
- [ ] ADB dùng đúng device serial khi chạy song song.
- [ ] ADB screencap binary giữ byte chính xác trên host.
- [ ] Screenrecord start trước action, stop/finalize đúng.
- [ ] Video playable, duration/crop/rotation/codec được kiểm.
- [ ] Giới hạn screenrecord và việc không có audio được ghi rõ.
- [ ] Không xóa shared device logs của test khác.
- [ ] App release build không bật debug logging nhạy cảm.

### 31.3. iOS/XCUITest và Simulator

- [ ] XCTest project/scheme/destination xác định rõ.
- [ ] XCUIApplication/XCUIScreen/element screenshot đúng phạm vi.
- [ ] XCTAttachment được add vào test hoặc XCTContext activity đúng step.
- [ ] .keepAlways/.deleteOnSuccess được dùng theo retention policy.
- [ ] Capture khi condition fail trước XCTFail nếu cần đúng thời điểm.
- [ ] Teardown/issue hooks không tự tạo recursion hoặc ảnh launcher.
- [ ] xcodebuild result bundle có namespace riêng cho run/job.
- [ ] xcresulttool export attachments được kiểm theo Xcode version.
- [ ] .xcresult được privacy scan, không chỉ exported PNG.
- [ ] iOS logs/OSLog riêng với XCTest runner logs.
- [ ] Simulator UDID duy nhất, không ghi nhầm booted device.
- [ ] simctl recordVideo start-before-test và stop/finalize.
- [ ] Video Simulator không được tuyên bố phản ánh mọi physical-device behavior.
- [ ] Với iPhone/iPad thật, có capture workflow được phép.
- [ ] VoiceOver/a11y failures có script/transcript nếu video không có audio.
- [ ] iOS secure surfaces không bị bypass để thu secrets.
- [ ] Crash/termination evidence không nhầm với waitForExistence timeout.

### 31.4. Chất lượng evidence và privacy

- [ ] Screenshot kiểm bytes/MIME/dimensions/decode.
- [ ] Video kiểm bytes/MIME/playability/duration.
- [ ] Logs có time window và source/correlation fields.
- [ ] Capture time chính xác; không gọi ảnh sau 10 giây là at-failure.
- [ ] Monotonic và wall-clock dùng đúng chức năng.
- [ ] Manifest có runId, testId, attemptId, artifact status, owner.
- [ ] Có relative path và naming sanitizer chống path traversal.
- [ ] Hash được tính sau redaction và upload.
- [ ] Mọi source có privacy classification, không chỉ thumbnails.
- [ ] Raw tokens/OTP/password và PII không vào CI artifacts chung.
- [ ] Đã kiểm video, screenshot, hierarchy, logs và xcresult chứa sensitive hay không.
- [ ] Quarantine/restrict khi không redact an toàn được.
- [ ] Artifact store có access control, retention, expiry và audit.
- [ ] Evidence links thật, chỉ publish sau upload receipt.
- [ ] Failed capture được ghi FAILED/PARTIAL, không invent artifact.
- [ ] PASS không tự giữ video vô hạn nếu policy chỉ cần summary.
- [ ] Dữ liệu test cá nhân trên emulator/simulator được cleanup theo policy.

### 31.5. CI và retries

- [ ] Collector start trước UI action và có stop/finalize handler.
- [ ] Host-level timeout xử lý recorder nếu test runner chết.
- [ ] CI job không dùng cùng device/file namespace với job khác.
- [ ] Retry giữ attempt-01 FAIL và attempt-02 PASS tách biệt.
- [ ] Không chuyển flake thành PASS sau một rerun mà chưa root-cause.
- [ ] Một failure app không bị nuốt bởi exception của screenshot API.
- [ ] Artifact upload 503 được retry nhưng product outcome không đổi.
- [ ] Không xóa raw result bundle khi chưa verify export/privacy state.
- [ ] UI result và pipeline evidence result đều xuất trong report.
- [ ] Device disconnected không tự ghi product PASS/FAIL vô căn cứ.
- [ ] Code samples được compile/test trên SDK version thực trước khi dùng.
- [ ] Test artifacts có links/issues owner và reproduction steps.
- [ ] CI có budget CPU/storage để recording không gây nhiều flakiness.
- [ ] Có control run để đo overhead video nếu test timing-sensitive.
- [ ] Không dùng event logs phụ thuộc debug-only flags trong release suite.

### 31.6. Release gates cần chặn khi chưa đủ bằng chứng

- [ ] **P0:** không phát hành nếu A/B tenant leak được chứng minh dù chỉ một frame.
- [ ] **P0:** không phát hành nếu app báo SavedLocally nhưng dữ liệu không durable.
- [ ] **P0:** không phát hành khi quyền truy cập cross-account sai trên client/backend.
- [ ] **P0:** test NOT_RUN/BLOCKED/FLAKY thuộc scope bắt buộc phải được xử lý theo policy.
- [ ] **Security:** chặn artifact distribution nếu có raw credentials/PII trái policy.
- [ ] **Evidence quality:** failure capture bắt buộc bị MISSING phải được báo và điều tra, không cho pass giả.
- [ ] **Privacy:** không chia sẻ .xcresult chứa screenshot nhạy cảm chỉ vì exported safe files được phép.
- [ ] **Crash:** phải phân biệt app crash với test timeout/device disconnect.
- [ ] **UI correctness:** badge Synced cần backend ACK evidence khi acceptance criteria yêu cầu.
- [ ] **Flakiness:** một retry PASS không tự sửa root cause của lần FAIL.
- [ ] **Accessibility:** screenshot không thay manual TalkBack/VoiceOver task evidence.
- [ ] **Visual regression:** golden update phải được review, không tự approve changes.
- [ ] **Release record:** GO/NO-GO phải có owners, known gaps và evidence links thực tế.
- [ ] **After rollout:** production telemetry riêng, đúng privacy consent/retention, không tự ghi màn hình người dùng.

### 31.7. Báo cáo release candidate mẫu

~~~text
RELEASE_CANDIDATE   : RC-7
ANDROID_RUN         : [runId, device/OS, app build]
IOS_RUN             : [runId, simulator/device, Xcode version]
TESTS               : [PASS/FAIL/NOT_RUN/BLOCKED by category]
FLAKY_ATTEMPTS      : [issue refs, attempt histories]
P0_GATES            : [explicit status and owners]
SCREENSHOT_POLICY   : failure only / as approved
VIDEO_POLICY        : risk-based, start-before-action
LOG_POLICY          : bounded, redacted, correlated
PRIVACY_GATE        : [PASS/RESTRICTED/FAIL]
MANIFEST_INTEGRITY  : [hash/links verified]
UNKNOWN_EVIDENCE    : [capture failures, partial files]
RELEASE_DECISION    : [GO / NO-GO with reason]
~~~

Không điền các dòng trên bằng PASS khi mới có kế hoạch hoặc sample code. Báo cáo của bản release thật phải dựa trên **observed executions** và **evidence đã kiểm chứng**.

### 31.8. Bàn giao giữa QA, mobile, backend và security

QA chịu trách nhiệm steps/observed; mobile chịu trách nhiệm lifecycle UI/collector và app state; backend cung cấp safe request/operation correlation; security/privacy owner xác nhận artifact sharing policy; CI owner bảo đảm recorder/upload/retention. Nếu một team không có quyền đọc evidence nhạy cảm, cần **redacted summary hoặc restricted investigation workflow**, không cấp quyền tùy tiện cho cả tổ chức.

## 32. Tài liệu chính thức và quy trình kiểm lại phiên bản

Những tài liệu sau giúp đối chiếu **API capture, lệnh dòng lệnh, test lifecycle, privacy và các giới hạn công cụ** khi áp dụng vào dự án thực tế. Bài học có code mẫu và test plan, nhưng **không khẳng định** đã thực thi UI tests, ghi video hoặc thu Logcat trên một thiết bị thật trong quá trình soạn tài liệu.

### 32.1. Android: ADB, Logcat, UIAutomator và kiểm thử giao diện

- [Android Debug Bridge (adb) — Android Developers](https://developer.android.com/tools/adb)
- [Logcat command-line tool — Android Developers](https://developer.android.com/tools/logcat)
- [View logs with Logcat — Android Studio](https://developer.android.com/studio/debug/logcat)
- [UiDevice API reference — AndroidX Test](https://developer.android.com/reference/androidx/test/uiautomator/UiDevice)
- [Android UI Automator testing](https://developer.android.com/training/testing/other-components/ui-automator)
- [Android Espresso testing](https://developer.android.com/training/testing/espresso)
- [Android instrumented tests](https://developer.android.com/training/testing/instrumented-tests)
- [Android testing overview](https://developer.android.com/training/testing)
- [Jetpack Compose testing](https://developer.android.com/develop/ui/compose/testing)
- [Android accessibility testing](https://developer.android.com/guide/topics/ui/accessibility/testing)
- [JUnit 4 TestWatcher](https://junit.org/junit4/javadoc/4.13.2/org/junit/rules/TestWatcher.html)
- [Android app security best practices](https://developer.android.com/privacy-and-security/security-best-practices)

**Đặc biệt:** ADB documentation mô tả **screencap** (bao gồm exec-out) và **screenrecord** cùng giới hạn thời lượng/audio/rotation, còn UiDevice API xác nhận **takeScreenshot(File)** và **dumpWindowHierarchy(File)**. Cần kiểm AndroidX UIAutomator version thật trước khi biên dịch đoạn ví dụ.

### 32.2. Apple: XCTest, XCUITest, attachments và Simulator

- [XCTest framework](https://developer.apple.com/documentation/xctest)
- [Adding Attachments to Tests, Activities, and Issues](https://developer.apple.com/documentation/xctest/adding-attachments-to-tests-activities-and-issues)
- [XCTAttachment API](https://developer.apple.com/documentation/xctest/xctattachment)
- [XCUIScreenshot API](https://developer.apple.com/documentation/xctest/xcuiscreenshot)
- [XCUIApplication API](https://developer.apple.com/documentation/xctest/xcuiapplication)
- [XCTContext API](https://developer.apple.com/documentation/xctest/xctcontext)
- [Grouping Tests into Substeps with Activities](https://developer.apple.com/documentation/xctest/grouping-tests-into-substeps-with-activities)
- [Testing in Xcode](https://developer.apple.com/documentation/xcode/testing-in-xcode)
- [Running Tests and Interpreting Results — Xcode](https://developer.apple.com/documentation/xcode/running-tests-and-interpreting-results)
- [Apple Simulator command-line techniques — WWDC](https://developer.apple.com/videos/play/wwdc2020/10647/)
- [Simulator user guide: screenshots and recording](https://developer.apple.com/library/archive/documentation/IDEs/Conceptual/iOS_Simulator_Guide/InteractingwiththeiOSSimulator/InteractingwiththeiOSSimulator.html)
- [Apple unified logging](https://developer.apple.com/documentation/os/logging)
- [Apple Platform Security](https://support.apple.com/guide/security/welcome/web)

**Đặc biệt:** Apple mô tả **XCTAttachment(screenshot:)**, **lifetime = keepAlways** và việc gắn attachments vào test/activity. Lệnh simctl io screenshot/recordVideo xuất hiện trong hướng dẫn Simulator. Cú pháp **xcresulttool export attachments** và options có thể thay đổi qua Xcode; kiểm help của phiên bản CI, không tin copy một command cũ là đủ.

### 32.3. Bảo mật test evidence và dữ liệu người dùng

- [OWASP Mobile Application Security Verification Standard](https://mas.owasp.org/MASVS/)
- [OWASP Mobile Application Security Testing Guide](https://mas.owasp.org/MASTG/)
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html)
- [OWASP Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html)
- [Android privacy and security](https://developer.android.com/privacy-and-security)
- [Apple protecting user privacy](https://developer.apple.com/documentation/uikit/protecting-the-user-s-privacy)

Các tài liệu bảo mật là nguồn xây **threat model và controls**, không phải căn cứ rằng CI artifacts của một dự án đã được chứng nhận an toàn. Nếu có regulated data, phải tuân thủ policy/laws áp dụng và quy trình của tổ chức.

### 32.4. Quy trình khi Android, Xcode và CI toolchain thay đổi

1. Xác định **Android SDK, AndroidX Test/UIAutomator, Espresso/Compose Test, Gradle/runner versions** cho build đang test.
2. Kiểm takeScreenshot/dumpWindowHierarchy signatures, quyền/path và JUnit rules ordering bằng **một intentional failure** trong test lab.
3. Kiểm ADB screencap/screenrecord/logcat commands trên OS/host cụ thể, nhất là binary file handling trong PowerShell.
4. Chạy một video trước test, stop/finalize, decode và verify duration.
5. Xác định **Xcode/Swift/XCTest/iOS runtime** đang dùng; kiểm capture APIs và XCTAttachment lifetime.
6. Kiểm resultBundlePath/xcresulttool export format/help trên Xcode CI mới; xử lý nhiều tests/parallel executions.
7. Chạy Simulator screenshot/video bằng UDID cụ thể, không giả video Simulator đại diện mọi thiết bị thật.
8. Xác định **privacy labels/log levels**, thiết kế synthetic fixtures và access controls trước khi bật capture mới.
9. Chạy collector negative tests cho PNG 0-byte, corrupt MP4, upload 503, screenshot false và retry overwrite.
10. Kiểm identity/correlation/timestamps giữa app, test runner, CI host và backend.
11. Ghi run/attempt artifacts và Expected/Observed/evidence; chưa chạy thì NOT_RUN.
12. Đánh giá release GO/NO-GO dựa trên P0/P1 findings và artifact privacy, không dựa riêng việc file đã upload.

### 32.5. Mười câu hỏi cuối để tự kiểm

1. **Screenshot được tạo sau teardown có còn mô tả failure?** Không chắc; cần timestamp/foreground evidence.
2. **Video bắt đầu sau failure có thể ghi quá khứ không?** Không.
3. **Một file MP4 tồn tại có nghĩa playable không?** Không; kiểm decoding/finalization.
4. **UIAutomator takeScreenshot trả false có được ghi OK không?** Không.
5. **XCTAttachment keepAlways có nghĩa file không chứa PII không?** Không; nó là retention setting.
6. **Một xcresult có hai ảnh an toàn và một ảnh nhạy cảm có được upload nguyên bundle không?** Không vào kho chung theo policy.
7. **Logcat trống có chứng minh app không lỗi không?** Không; có thể thiếu quyền/buffer/source.
8. **Screenshot Pending có chứng minh server chưa ACK không?** Không; phải đối soát operation/server trace.
9. **Retry PASS có xóa được failure P0 của lần trước không?** Không; phải điều tra/fix.
10. **Screenshot cuối không lộ dữ liệu có phủ nhận video đã thấy leak 250 ms không?** Không; evidence ở hai thời điểm khác nhau.

**Kết luận:** Thu **log, ảnh và video khi kiểm thử giao diện thất bại** không chỉ là chụp màn hình hoặc bật recorder. Đó là quy trình có **test/run/attempt identity, capture đúng thời điểm, source-aware logs, timeline, correlation với offline/backend state, file validation, privacy gate, upload receipt và release decision**. Trên Android cần hiểu **Logcat, ADB, UIAutomator và lifecycle của JUnit/instrumentation**; trên iOS cần hiểu **XCTest/XCUITest attachments, result bundles, simctl và giới hạn thiết bị thật**. Trong mọi trường hợp, **giữ lỗi gốc, không overwrite attempts, không phát tán dữ liệu nhạy cảm và không suy root cause vượt quá evidence**. Một bộ bằng chứng tốt giúp sửa lỗi nhanh hơn mà vẫn bảo vệ người dùng.
