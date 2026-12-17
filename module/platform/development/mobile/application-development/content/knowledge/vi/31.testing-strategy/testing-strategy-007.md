# Kiểm thử quyền, mạng, dung lượng và giới hạn tài nguyên

## 1. Vì sao chạy tốt trên máy phát triển chưa đủ?

Một ứng dụng **Sổ tay hiện trường** cho kỹ thuật viên chụp ảnh báo cáo, lưu bản nháp ngoại tuyến và đồng bộ khi có mạng có thể vượt toàn bộ unit test nghiệp vụ nhưng vẫn thất bại trên thiết bị thật: người dùng từ chối quyền camera, kết nối Wi-Fi có sóng nhưng không đến được API, bộ nhớ lưu trữ gần đầy, hệ điều hành kết thúc tiến trình giữa lần ghi, hoặc nhiệt độ cao làm xử lý ảnh chậm đột ngột.

Trong những tình huống này, kết quả đúng **không nhất thiết là thao tác thành công ngay**. Một sản phẩm tốt đôi khi phải cho user nhập dữ liệu thủ công khi permission bị từ chối, lưu nháp để đồng bộ sau khi mạng trở lại, từ chối tải ảnh lớn khi thiếu dung lượng, hoặc khôi phục một công việc đang dở mà **không gửi trùng**. Kiểm thử phải đo được **tính đúng đắn, tính toàn vẹn, thông điệp UX, bảo mật và khả năng phục hồi**, chứ không chỉ xem màn hình có còn mở.

Bài thuộc chương **Chiến lược kiểm thử** của module **MOBILE_APPLICATION_DEVELOPMENT**: thiết kế, kiểm thử và phát hành ứng dụng Android/iOS với SDK gốc, vòng đời, quyền truy cập, lưu trữ ngoại tuyến, tác vụ nền và lựa chọn giải pháp đa nền tảng. Phạm vi bài là cách **thiết kế, điều khiển, chứng minh và tự động hóa các trường hợp quyền, mạng, dung lượng và giới hạn tài nguyên**. `SPECIAL_NOTE` được cung cấp rỗng, không có dữ kiện thực hành bắt buộc khác; mọi mã, ID và mốc số được tạo dưới đây là **giả định đào tạo**.

### 1.1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Lập test matrix bao phủ các trạng thái permission **chưa hỏi, được cấp, giới hạn/chỉ một lần, từ chối, thu hồi, bị hạn chế** trên Android và iOS.
2. Phân biệt mạng **offline**, DNS failure, TLS failure, timeout, HTTP 401/403/409/429/500, loss/jitter và **có mạng nhưng không tới được backend**.
3. Phân biệt **thiếu dung lượng thiết bị**, **hết quota của ứng dụng/người dùng**, **hỏng dữ liệu**, **disk I/O failure** và **không có quyền đọc tệp**.
4. Kiểm thử **process death, memory pressure, low-power mode, thermal pressure, background restrictions, storage contention**, không nhầm callback lifecycle với một bảo đảm của OS.
5. Chọn đúng tầng **unit, contract, integration, instrumentation/UI, device-in-the-loop và reliability/performance test** cho từng lỗi.
6. Xây dựng fake permission/network/storage/resource adapters và virtual clock để test lặp lại được; biết chỗ cần test thiết bị thật.
7. Xác định **oracle** và evidence cho mỗi ca: dữ liệu trước/sau, request count, queue state, OS settings, logs đã làm sạch, và tiêu chí PASS/FAIL.
8. Áp dụng risk-based selection, pairwise kết hợp với những chuỗi sự kiện bắt buộc, thay vì thử mọi tổ hợp nhưng bỏ sót race nguy hiểm.
9. Viết regression suite có khả năng phục hồi khi UI/OS đổi ngôn ngữ, permission dialog thay đổi hoặc test runner gián đoạn.

### 1.2. Tình huống chung

Ứng dụng thử có **tài khoản A/B**, bản nháp báo cáo `DRAFT-101`, ảnh đính kèm `PHOTO-201` và một lần đồng bộ `SYNC-301`. Giả định:

| Dữ kiện | Giá trị giả định |
|---|---|
| `DRAFT-101` | Nội dung do A tạo, lưu trong app-private DB. |
| `PHOTO-201` | Ảnh thử **8 MiB** (8 × 1.048.576 byte); không dùng ảnh cá nhân thật. |
| `SYNC-301` | Một yêu cầu upload có idempotency key cố định trong lần thử. |
| Backend | Có sandbox API, hỗ trợ idempotency và truy vấn trạng thái upload; không phải production. |
| Account B | Không được phép xem hoặc đồng bộ `DRAFT-101` của A. |
| Dung lượng tự kiểm soát | Cache ảnh có thể xóa; DB bản nháp chưa đồng bộ **không** được xóa tự động. |
| Thời gian | Mọi mốc/timeout trong bài đều là fixture, **không** là thông số bắt buộc của Android/iOS. |

**Bất biến cốt lõi:** dù permission, mạng, disk hoặc tiến trình bị gián đoạn, `DRAFT-101` phải giữ **đủ dữ liệu đã commit**, upload không tạo hai báo cáo cho một thao tác, và callback của A không được ghi vào session B.

## 2. Không kiểm thử “điều kiện” như một nhãn chung

### 2.1. Mỗi lỗi có điểm tạo, điểm quan sát và điểm kiểm tra

~~~mermaid
flowchart LR
    INJECT[Fault injector / OS condition] --> TRIGGER[Thực hiện action]
    TRIGGER --> STATE[App + DB + network + process state]
    STATE --> ORACLE[Functional and safety assertions]
    ORACLE --> EVIDENCE[Artifacts & metrics đã loại bí mật]
    EVIDENCE --> DECIDE[PASS / FAIL / INCONCLUSIVE]
~~~

**PASS** chỉ hợp lệ khi đã chứng minh cả **điều kiện gây lỗi thực sự có mặt** và **hành vi mong đợi**. Nếu test cần “disk full” nhưng chỉ làm UI hiển thị dialog giả “Thiếu dung lượng”, test ấy **không chứng minh** database/file system sống sót khi `ENOSPC` thật.

### 2.2. Bốn nhóm lỗi

| Nhóm | Ví dụ | Điều thường bị hiểu sai |
|---|---|---|
| **Quyền** | Denied, permanently denied, limited photos, revoke while running. | UI từ chối ≠ không thể làm thao tác qua system picker/fallback. |
| **Mạng** | 400ms latency, upload response lost, no DNS, TLS failure, captive portal. | `ConnectivityManager`/`NWPathMonitor` thấy kết nối ≠ API có thể truy cập. |
| **Dung lượng** | Cache quota, storage almost full, `ENOSPC`, SQLiteFullException. | `getFreeSpace()` trước ghi ≠ bảo đảm write thành công. |
| **Tài nguyên** | Process kill, OOM, thermal serious, low-power, background scheduling. | App chuyển background ≠ chắc chắn có callback trước khi bị terminate. |

### 2.3. Chỉ số kết quả

Một ca không được đánh dấu PASS chỉ vì “không crash”. Hãy thêm:

- **Data integrity:** bản nháp không mất/cắt nửa, DB transaction nhất quán, file tạm được dọn đúng.
- **Security:** quyền bị thu hồi làm app không còn đọc dữ liệu mới; A/B không bị lẫn.
- **Correctness:** 401 không retry vô hạn, 429 tôn trọng server policy, upload timeout không tạo duplicate.
- **UX:** có thông báo hữu ích, retry/cancel hợp lý, không ép user cấp quyền không cần.
- **Performance:** có ngưỡng được thống nhất theo thiết bị/flow; không giả mọi máy cùng RAM hoặc CPU.
- **Recovery:** restart sau kill vẫn khôi phục pending work theo durable state, không dựa callback đã mất.

## 3. Thiết kế tầng kiểm thử thay vì đẩy mọi thứ vào UI automation

| Tầng | Đầu vào có thể điều khiển | Kiểm tra tốt nhất | Giới hạn |
|---|---|---|---|
| Pure unit | Permission state enum, network result, storage error, fake clock. | Reducer, retry policy, quota calculation, ownership. | Không chứng minh OS thực có dialog hay kill. |
| Contract/API | Stub server schema/status/idempotency. | HTTP error mapping và request semantics. | Không giả đầy đủ radio/TLS stack thật. |
| Component integration | Fake repository, temp DB, mock network, controlled dispatcher. | Atomic write, retry queue, data consistency. | Khác chính sách storage/permission từng OS. |
| Android instrumentation | UiAutomator/Espresso, permission settings, real provider/DB. | Runtime prompts, process changes, storage calls. | Emulator không đại diện mọi OEM/thermal. |
| iOS XCTest/XCUITest | XCUIApplication, launch arguments, test entitlement/fixtures. | Permission flows, scene lifecycle, DB recovery, UI. | Simulator không tái hiện đầy đủ thermal/battery/sandbox. |
| Device/network lab | Real handset, network shaping, low-space staging, power/thermal. | Hành vi radio, OS throttling, battery/ANR/OOM. | Tốn công; điều kiện vật lý khó lặp lại tuyệt đối. |
| Release/observability | Crash traces, ANR/hangs, storage failure metrics. | Lỗi phân bố ngoài đời, regression sau release. | Không thay kiểm thử chủ động; dữ liệu phải privacy-safe. |

### 3.1. Chia test theo bất biến

Thay vì một test “upload ảnh khi offline” chạy từ login đến hoàn tất, tách:

1. **Unit:** khi có `Offline` → upload giữ `Queued`, không mark `Synced`.
2. **Integration:** queue row và checksum/file tham chiếu được commit atomically.
3. **Network contract:** timeout sau server commit rồi retry với cùng idempotency key không tạo record thứ hai.
4. **Device UI:** tắt mạng lúc upload, user thấy “Chờ kết nối”; bật lại, upload phục hồi.
5. **Process death:** dừng process khi queue đang đợi, restart vẫn có job và owner A.

Đây là một chiến lược có thể gỡ lỗi: unit fail → business reducer; integration fail → DB/repository; device fail → OS/lifecycle/network stack.

### 3.2. Oracle phải độc lập với UI message

“Đã đồng bộ” có thể xuất hiện sai vì app update state quá sớm. Để khẳng định PASS, cần **server query** cho số record, **DB query** cho local row và **hash/size** cho file, không chỉ kiểm text của snackbar. Ngược lại, server có một record nhưng UI vẫn “Đang tải” quá lâu cũng là lỗi UX.

## 4. Chuẩn bị phòng kiểm thử và dữ liệu có thể reset

### 4.1. Một ca phải chỉ ra năm thành phần

~~~text
Test ID        : PER-01
Precondition   : Fresh install; permission NOT_DETERMINED
Injection      : User chooses Deny
Action         : Tap "Take photo" in DRAFT-101
Expected       : No camera session, keep draft, allow import/manual path
Evidence       : OS permission denied, app state, DB row unchanged
Cleanup        : Restore app permissions + test account state
~~~

Không dùng tài khoản thật, danh bạ thật, ảnh khách hàng hoặc location cá nhân trong fixtures. ID `DRAFT-101`/`PHOTO-201` đều là dữ liệu giả.

### 4.2. Tách OS state và app state

Một test có thể reset DB nhưng **permission vẫn đang Granted trong Settings**. Ngược lại, xóa/reinstall app có thể xóa DB và làm mất trạng thái cần để kiểm “thu hồi quyền giữa phiên”. Mọi ca cần fixture/setup riêng cho:

- App data: DB, cache, outbox, user session, feature flags.
- OS permission: camera, photos, location, notifications, foreground/background.
- Store/network: Wi-Fi/cellular, DNS/proxy, backend state, queued server responses.
- Device resources: free space/quota, RAM class, battery/thermal, OS version.
- Clock: device wall-clock, monotonic timer, server time/virtual scheduler.

### 4.3. Khuyến nghị thiết kế dependency injection

~~~text
PermissionGateway  -> OS permission manager or fake
NetworkGateway     -> URLSession/OkHttp or deterministic stub
StorageGateway     -> Room/Core Data/Files or fault-injecting fake
ResourceMonitor    -> OS memory/thermal/power signals or fake
Clock              -> monotonic + wall clock abstraction
SessionProvider    -> current account/generation
SyncCoordinator    -> domain orchestrator with durable outbox
~~~

Mục tiêu là **tạo được 90% trạng thái khó ở unit/integration**, còn phép thử OS thật dành để xác minh adapter và giới hạn OS. Tất cả code bên dưới là ví dụ rút gọn, không phải test suite đã chạy.

### 4.4. Tài nguyên đo phải có giới hạn và cleanup

Không chạy test “fill disk” trên điện thoại cá nhân, thiết bị đồng nghiệp hoặc CI host dùng chung. Dùng emulator/simulator/test device được cấp phép, giới hạn kích thước file, theo dõi dung lượng trước/sau và dọn file fixture ngay cả khi test fail. **Không** bật proxy MITM trên thiết bị có tài khoản thật hoặc vô hiệu hóa TLS certificate verification trong production build.

## 5. Permission state machine: không chỉ Granted và Denied

### 5.1. Mô hình khái quát

~~~mermaid
stateDiagram-v2
    [*] --> NotDetermined
    NotDetermined --> Granted: User allows
    NotDetermined --> Denied: User denies
    NotDetermined --> Limited: User limits scope
    Granted --> Revoked: Settings/one-time expiry
    Limited --> Revoked: Settings change
    Denied --> Granted: User changes Settings
    Granted --> Granted: App active with permission
    Revoked --> NotDetermined: OS may allow prompt again
    Revoked --> Denied: OS policy/restriction
~~~

Đây là **domain abstraction**; trên Android/iOS permission flags, denial counters, one-time grants, restricted/limited access không có mapping 1:1. Không giả rằng `Denied` luôn khiến OS hiện dialog lần nữa; không giả permission callback sẽ đến trước process termination.

### 5.2. Ma trận dự kiến

| Trạng thái | Hành vi mong đợi | Test quan trọng |
|---|---|---|
| Chưa hỏi | Giải thích ngắn theo use case trước yêu cầu. | Không prompt khi mở app nếu chưa dùng feature. |
| Granted | Chỉ sử dụng capability đúng phạm vi. | Không upload PII ngoài mục đích. |
| Denied | Fallback an toàn, không crash. | Chụp ảnh không khả dụng; nhập nội dung vẫn dùng được. |
| Denied lâu dài / restricted | Hướng dẫn Settings hoặc thủ công. | Không loop prompt. |
| Limited | Chỉ xử lý item user chọn/allowlist. | Không coi partial data là “empty device”. |
| One-time | Chỉ sử dụng trong thời gian cấp. | Không tiếp tục capture sau revoke. |
| Revoked trong runtime | Hủy/đóng use case, recheck ở lần sau. | Process death, stale callback/data. |

### 5.3. Kiểm tra fallback thật

Nếu user không cấp camera, vẫn cho nhập ghi chú thủ công hoặc chọn ảnh bằng system photo picker khi phù hợp. Một hệ thống “Deny → hiển thị màn giới thiệu quyền mãi” là fail UX. Cấp permission không có nghĩa user cho phép upload ảnh chứa location/EXIF; data privacy vẫn cần test.

## 6. Android: kiểm thử runtime permission, one-time và tự thu hồi

### 6.1. Các loại permission thực tế

Android áp runtime permissions với các nhóm như camera, microphone, location, notifications theo API/target, và quyền truy cập media/photos có biến thể mới. Một số thao tác có system picker **không cần quyền đọc toàn bộ thư viện ảnh**. Android 13+ có `POST_NOTIFICATIONS` runtime permission, Android 14+ có hỗ trợ selected photos access qua hệ sinh thái photo picker/permission phù hợp. Kiểm thử **đúng target SDK, OS version và đường user thực dùng**, không viết một flow xin tất cả quyền ở splash screen.

### 6.2. Unit fake để kiểm thái độ trước denied

~~~kotlin
sealed interface CameraPermission {
    data object NotAsked : CameraPermission
    data object Allowed : CameraPermission
    data object Denied : CameraPermission
    data object Restricted : CameraPermission
}

sealed interface CameraAction {
    data object LaunchCamera : CameraAction
    data object ExplainAndRequest : CameraAction
    data object ShowFallback : CameraAction
}

fun chooseCameraAction(state: CameraPermission): CameraAction =
    when (state) {
        CameraPermission.Allowed ->
            CameraAction.LaunchCamera
        CameraPermission.NotAsked ->
            CameraAction.ExplainAndRequest
        CameraPermission.Denied,
        CameraPermission.Restricted ->
            CameraAction.ShowFallback
    }
~~~

`Denied` có thể vẫn prompt lại được theo Android permission flags; mapping trên cố tình tối giản. Production có thể cân nhắc `shouldShowRequestPermissionRationale`, user choice và Settings route. Không dùng một Boolean `deniedForever` chỉ từ lần Deny đầu.

### 6.3. ADB kiểm tra/điều khiển quyền trên **máy thử**

~~~bash
# Chỉ chạy trên emulator/test device và package thử được phép.
adb shell pm revoke com.example.fieldtest android.permission.CAMERA
adb shell pm clear-permission-flags com.example.fieldtest \
  android.permission.CAMERA user-set user-fixed
adb shell dumpsys package com.example.fieldtest
~~~

Các lệnh `pm revoke/grant` có điều kiện: app phải khai permission và permission type/OS cho phép; không áp cho special access/MDM restriction hay mọi Photo Picker flow. Test cần đối chiếu `dumpsys package` và **test video/screenshot từ tài khoản giả**. Đối với automation có thể dùng managed device/fixture với clean install thay vì reset flags sau mỗi lần. Không sao chép lệnh vào production diagnostics.

### 6.4. Điều cần biết về one-time permission

Android cho phép cấp một lần cho một số quyền nhạy cảm (camera/microphone/location). Khi user thu hồi one-time permission, **process của app có thể bị hệ thống kết thúc**, nên không được chỉ mong `onRequestPermissionsResult` quay lại với `granted=false`. Bài kiểm thử phải kiểm **cold start restoration**, pending draft đã commit và không tiếp tục capture sau restart. <https://developer.android.com/training/permissions/requesting>

### 6.5. Đừng dùng `GrantPermissionRule` cho test denial

`GrantPermissionRule` trong AndroidX Test tiện khi test cần môi trường được cấp quyền, nhưng permission nó grant **có tác dụng cho toàn bộ instrumentation** và không revoke tùy ý giữa các test trong cùng instrumentation. Nếu dùng cho test denied/revoke, kết quả sẽ giả. Tách test run/device state hoặc dùng permission-state automation phù hợp; test denial cần khởi đầu từ state Denied thực.

### 6.6. Kiểm thử permission auto-reset

Android có cơ chế reset permissions của app không dùng trong thời gian dài (theo OS/version). Không chờ nhiều tháng trong CI; unit fake state change + device scenario mô phỏng Settings reset để xác nhận app **không giữ cached `granted=true`** như quyền vĩnh viễn. Với test phải khôi phục session, lưu `DRAFT-101` trước khi quyền bị thu hồi.

## 7. iOS/iPadOS: privacy prompts, limited access và Settings

### 7.1. Không một enum cho mọi permission

iOS có các authorization states khác nhau giữa camera (AVFoundation), Photos (PhotoKit), Core Location, Notifications (UserNotifications), Contacts, Calendar. `PHAuthorizationStatus.limited` cho **ảnh được user chọn**, `CLAuthorizationStatus` có when-in-use/always và accuracy, `UNAuthorizationStatus.provisional` cho thông báo; nhiều quyền có `restricted` do policy/parental controls. **Không** gộp mọi thứ vào `Bool isGranted`.

### 7.2. XCTest với permission dialogs

`XCUITest` có thể chạm button của OS permission alert khi đó là **phần mong đợi** của scenario. `addUIInterruptionMonitor` dùng cho popup **ngoài luồng cản trở thao tác đang cần**, không phải công cụ mặc định cho alert mà test chủ động mong đợi. Điều này quan trọng để tránh test thỉnh thoảng PASS mà thực ra đã bỏ qua dialog. <https://developer.apple.com/documentation/xctest/handling-ui-interruptions>

~~~swift
import XCTest

final class CameraPermissionUITests: XCTestCase {
    func testDeniedCameraShowsManualFallback() {
        let app = XCUIApplication()
        app.launchArguments = [
            "-test-fixture",
            "camera-denied"
        ]
        app.launch()

        // Đây là app-level fake fixture, KHÔNG phải OS denied test.
        app.buttons["takePhotoButton"].tap()
        XCTAssertTrue(
            app.buttons["manualEntryButton"].waitForExistence(
                timeout: 5
            )
        )
    }
}
~~~

Mã trên **chứng minh UX khi fake PermissionGateway trả Denied**, chưa chứng minh iOS Settings thực từ chối camera. Cần một **device UI test riêng** khởi đầu từ `notDetermined`/Settings Denied và kiểm trạng thái `AVCaptureDevice.authorizationStatus(for: .video)`. Không đặt test launch argument cho phép bypass permission trong production build.

### 7.3. Limited Photos và selected contacts

Đối với chức năng “Đính một ảnh vào báo cáo”, `PHPickerViewController`/SwiftUI `PhotosPicker` có thể tránh xin quyền xem toàn thư viện. Nếu app thực dùng PhotoKit với limited library, test user thêm/bớt ảnh cho phép trong Settings. Với iOS 18+, Contacts cũng có limited access; quyền danh bạ toàn bộ không phải tiền đề chỉ để chọn một contact bằng `CNContactPickerViewController`.

### 7.4. Khi user thay đổi Settings

Sau khi user rời app sang Settings, khi quay lại:

- Recheck authorization status cho feature.
- Không dùng object/URL/asset vừa bị thu hồi như vẫn được phép.
- Đóng tài nguyên nhạy cảm đang dùng nếu mất quyền.
- Không tự xóa `DRAFT-101` do permission revoked.
- Giữ owner/generation nếu user A logout hoặc scene đóng trong lúc prompt.

### 7.5. Quyền khi app background

Permission “When In Use” không đồng nghĩa cho phép background location liên tục. Background mode/capability, Info.plist usage strings và system policy có giới hạn riêng. Một test cho foreground permission success **không đủ** chứng minh background capture/sync; thiết kế test nền riêng với OS state và thời gian quan sát.

## 8. Ma trận quyền: trước, trong và sau một thao tác

| Ca | Injection | Action | Oracle chính |
|---|---|---|---|
| PER-A | Fresh app, notAsked. | User mở camera. | Prompt đúng lúc, không ở splash. |
| PER-B | Denied. | User nhập nháp không ảnh. | Nháp vẫn lưu được. |
| PER-C | Allowed → revoke trong Settings. | Quay lại màn chụp. | Không mở camera lại khi chưa được phép. |
| PER-D | One-time granted → revoked, process killed. | App cold start. | Bản nháp vẫn còn, camera không tự bật. |
| PER-E | iOS PhotoKit limited, 1 ảnh cho phép. | Chọn ảnh khác không được phép. | Không quét cả library; user có thể dùng picker. |
| PER-F | iOS notifications provisional/denied. | Nhận server event. | Inbox vẫn sync, không ép push permission. |
| PER-G | Android 13+ POST_NOTIFICATIONS denied. | Người dùng xem báo cáo mới. | Nội dung in-app không phụ thuộc notification. |
| PER-H | Enterprise restricted access. | User thử dùng tính năng. | Không loop prompt, có fallback. |

**Lưu ý:** các trạng thái được mô phỏng trong unit tests và chứng minh trên OS thật là **hai bộ bằng chứng khác nhau**, không gọi chúng cùng là “permission test passed” nếu thiếu mô tả tầng thử.

## 9. Mạng: định nghĩa chính xác lỗi thay vì chỉ có “Có mạng/Không mạng”

### 9.1. Các lỗi khác nhau dẫn tới phản ứng khác nhau

| Lỗi | Ví dụ | Expected behavior |
|---|---|---|
| No network path | Airplane mode, Wi-Fi/cellular off. | Queue offline, không gửi request. |
| Connected but internet unavailable | Captive portal, gateway không ra Internet. | Không suy `CONNECTED` là API reachable. |
| DNS failure | Host không phân giải được. | Retry phù hợp, hiển thị “Chưa kết nối máy chủ”. |
| TLS failure | Chứng chỉ không hợp lệ/expired, clock lệch. | **Không** bỏ xác minh TLS để “sửa” test. |
| Connection refused/reset | Server/port đóng, TCP reset. | Retry idempotent với backoff. |
| Timeout trước server commit | Request chưa đến hoặc server chưa xử lý. | Pending, retry an toàn nếu idempotent. |
| Timeout sau server commit | Server đã tạo record, response bị mất. | **Dùng cùng idempotency key** hoặc query reconciliation. |
| HTTP 401 | Access token hết hạn hoặc session invalid. | Auth refresh có giới hạn hoặc yêu cầu login. |
| HTTP 403 | Không có quyền với tài nguyên. | Không retry như lỗi mạng, không leak dữ liệu. |
| HTTP 409 | Conflict/version mismatch/duplicate. | Merge/resolve hoặc idempotent result theo contract. |
| HTTP 429 | Rate limit/`Retry-After`. | Backoff theo policy; không vòng lặp request. |
| HTTP 5xx | Backend unavailable. | Retry bounded + offline queue. |
| Slow body/partial upload | Connection đứt giữa chừng. | Không đánh dấu Uploaded khi chưa có server ACK. |
| Network handover | Wi-Fi sang cellular, radio đổi. | Re-establish connection, không gửi trùng. |
| Captive portal redirect | HTTP được redirect login. | Không upload credentials/private data tới portal. |

### 9.2. Hai thao tác có ảnh hưởng khác nhau

**GET danh sách báo cáo** thường có thể retry nếu đúng authorization/cache policy. **POST tạo báo cáo** có side effect, không thể retry vô điều kiện sau timeout. Để test an toàn, thiết kế backend idempotency key `SYNC-301` và client lưu key trong outbox trước khi gửi.

### 9.3. Reachability không phải xác nhận service

Trên Android, `ConnectivityManager` có các network capabilities; `NET_CAPABILITY_VALIDATED` cho biết hệ thống đã xác thực khả năng Internet **theo phép thử OS**, không đảm bảo URL API của bạn đang hoạt động hoặc tài khoản có quyền. Trên Apple, `NWPathMonitor` biểu diễn network path và trạng thái như satisfied/unsatisfied/expensive/constrained; **`path.status == .satisfied` không chứng minh backend trả 200**. Test phải gọi API sandbox có auth/timeout và kiểm HTTP/TLS đúng.

### 9.4. Thời gian và kích thước cần đo

- Connection timeout, request timeout, server processing time và response body streaming time là các mốc khác nhau.
- `Retry-After` có thể là số giây hoặc HTTP-date; parser cần xử lý đúng.
- 8 MiB upload qua mạng chậm có thể vượt test timeout mặc định của UI runner dù ứng dụng xử lý đúng; điều chỉnh test timeout có cơ sở, **không** tăng vô hạn.
- Cần đo gửi bao nhiêu bytes thực tế, bao nhiêu attempts và số records ở server; chỉ kiểm spinner không đủ.

## 10. Android: giả lập mạng bằng Emulator, không chỉ tắt Wi-Fi

### 10.1. Android Emulator hỗ trợ latency/throughput

Android Emulator hỗ trợ `-netdelay` và `-netspeed` khi khởi chạy, ví dụ:

~~~bash
# Ví dụ dành cho máy phát triển có AVD thử đã tạo.
emulator @FieldTest_API_35 -netdelay 400 -netspeed 256:512

# Hoặc mức mô phỏng định nghĩa sẵn:
emulator @FieldTest_API_35 -netdelay edge -netspeed edge
~~~

Các tham số/đơn vị cụ thể tùy phiên bản Emulator; `-netspeed` thường đo Kbit/s, `-netdelay` tính ms. Kiểm chứng bằng emulator console/proxy trace, không tự kết luận mạng “3G” chỉ vì đặt tên profile. Emulator shaping không tái hiện mọi đặc tính radio, cell handover, modem energy hoặc carrier policy. <https://developer.android.com/studio/run/emulator-commandline>

### 10.2. Điểm test quan trọng hơn profile

~~~text
NET-01   Offline BEFORE tapping Sync.
NET-02   Disconnect AFTER upload starts, BEFORE server commit.
NET-03   Server commits, DROP the response.
NET-04   DNS unavailable, network path still appears available.
NET-05   Wi-Fi -> Cellular handover mid-request.
NET-06   HTTP 429 with Retry-After.
NET-07   401 triggers one controlled refresh.
NET-08   Response from A arrives after B logs in.
~~~

NET-03 **không thể được xác minh chỉ bằng Airplane mode** vì phải chứng minh server đã commit rồi client mất response. Cần mock/stub transport có khả năng chặn response **sau** khi sandbox backend xử lý và ghi record, sau đó cho retry cùng key.

### 10.3. Android network callbacks

Android `ConnectivityManager.NetworkCallback` giúp biết mạng thay đổi. Callback là tín hiệu **xem lại điều kiện**, không nhất thiết đồng bộ tuyệt đối với từng request hay bảo đảm server reachable. Một network được `VALIDATED` không thay HTTP 200/401/timeout; một network mất khi request đang gửi có thể để lại server-side commit.

### 10.4. Background không luôn chạy ngay

Khi app mất foreground, `WorkManager` có thể được lập lịch theo constraints (network type, battery, storage policy), nhưng OS có quyền trì hoãn vì Doze/App Standby/background limits. **Không viết test “WorkManager phải chạy đúng lúc 10:00:00”**. Đúng hơn là test task được persist, không gửi khi constraints không phù hợp, được thử lại khi điều kiện thuận lợi, vẫn chống duplicate và có telemetry về queue age.

### 10.5. Tạo lỗi mạng bằng adapter an toàn

Một fake `NetworkGateway` có thể trả `Timeout`, `DnsError`, `Unauthorized`, `RateLimited(retryAt)` theo script, tạo deterministic unit tests. Nhưng integration device test vẫn phải kiểm adapter OkHttp/URLConnection, TLS/proxy, timeouts và lifecycle. **Không thêm flag bỏ qua certificate pinning hoặc cho phép cleartext trong release build** chỉ để tạo lỗi.

## 11. iOS/iPadOS: Network Link Conditioner và URLSession trong điều kiện bất lợi

### 11.1. Dùng thiết bị thật đúng mục đích

Apple khuyến nghị dùng **Network Link Conditioner** từ Developer settings trên thiết bị được hỗ trợ để giả lập mạng chậm/không ổn định. Có thể dùng network proxy được kiểm soát hoặc lab router shaping để mô phỏng drop/delay/packet loss, đồng thời kiểm kết nối IPv4/IPv6 (bao gồm NAT64/DNS64 trong các tình huống phù hợp). <https://developer.apple.com/documentation/xcode/testing-a-release-build>

Một bài kiểm thử Network Link Conditioner phải lưu **profile và mức latency/loss đã xác nhận**, loại mạng đang sử dụng, thời gian bắt đầu test. Nếu chưa kiểm profile thực sự được áp, kết quả của UI chỉ là **INCONCLUSIVE** cho mục tiêu “slow network”.

### 11.2. `NWPathMonitor` chỉ để tối ưu hành vi

`NWPathMonitor` có thể báo network path satisfied nhưng API vẫn lỗi do DNS, TLS, 503 hoặc account auth. Dùng path để đưa hint/queue optimization, **không gate mọi request** tuyệt đối theo một Boolean `isOnline` cached. Ngược lại, đường mạng có thể thay đổi giữa lúc quan sát và lúc request.

~~~swift
import Network
import Foundation

final class PathObserver {
    private let monitor = NWPathMonitor()
    private let queue = DispatchQueue(
        label: "network-path-observer"
    )

    var onPathStatus: ((NWPath.Status) -> Void)?

    func start() {
        monitor.pathUpdateHandler = { [weak self] path in
            self?.onPathStatus?(path.status)
            // Only a hint; never replace real API request result.
        }
        monitor.start(queue: queue)
    }

    func stop() {
        monitor.cancel()
    }
}
~~~

Đây là skeleton học thuật; callback chạy trên queue đã chọn, production cần đưa UI state về actor/thread phù hợp, quản lý lifecycle của monitor và không gọi `start()` lại trên cùng instance đã canceled. Không giữ subscription `onPathStatus` làm nguồn sự thật duy nhất cho backend reachability.

### 11.3. `URLSession` cần phân biệt các lỗi

`URLSession` có thể trả `URLError.timedOut`, `notConnectedToInternet`, `cannotFindHost`, `networkConnectionLost` hoặc các TLS failures. Nhưng một HTTP 429/500 **không** nhất thiết throw transport error: vẫn có `HTTPURLResponse` và body, cần map status code. Test cả hai nhánh; đừng catch tất cả vào `offline` và retry vô hạn.

~~~swift
import Foundation

enum FetchOutcome {
    case ok(Data)
    case unauthorized
    case forbidden
    case rateLimited
    case serverFailure
    case transportFailure
}

func fetchOutcome(
    request: URLRequest,
    session: URLSession
) async -> FetchOutcome {
    do {
        let (data, response) = try await session.data(for: request)
        guard let http = response as? HTTPURLResponse else {
            return .transportFailure
        }
        switch http.statusCode {
        case 200...299: return .ok(data)
        case 401: return .unauthorized
        case 403: return .forbidden
        case 429: return .rateLimited
        case 500...599: return .serverFailure
        default: return .transportFailure
        }
    } catch {
        return .transportFailure
    }
}
~~~

Mã cố ý **chưa parse `Retry-After`, 409 conflict, cancellation hay error body**. Trong production, `CancellationError`/`URLError.cancelled` nên được xử lý khác failure retry, 4xx khác 5xx và phải bảo vệ thông tin error. Unit test mapper riêng; integration test URLSession với stub transport/URLProtocol hoặc test server được kiểm soát.

### 11.4. App vào background khi network request chưa xong

URLSession foreground tasks có thể bị suspend/terminate khi app không còn hoạt động. Với transfer dài, có thể cần `URLSessionConfiguration.background` cùng contract upload/download phù hợp, song background sessions không bảo đảm chạy tức thì và có constraints. Test user force quit khác OS termination; background URLSession recovery có behavior riêng, không suy từ một test foreground.

### 11.5. Low Data Mode và expensive/constrained path

`NWPath` có `isExpensive`/`isConstrained`, `URLSessionConfiguration` có các option cho costly/constrained network access. Test không chỉ “thành công hay fail”: với mạng hạn chế, app nên trì hoãn ảnh lớn nếu feature cho phép, vẫn giữ draft, cho user override khi hợp lý và không tự đánh dấu đồng bộ thành công. Điều kiện này khác **hoàn toàn offline**.

## 12. Fault injection cho HTTP: mô hình các kết quả có thứ tự

### 12.1. Fake gateway có script

~~~kotlin
sealed interface UploadReply {
    data class Success(val serverId: String) : UploadReply
    data object TimedOut : UploadReply
    data object LostAfterServerCommit : UploadReply
    data object Unauthorized : UploadReply
    data object Forbidden : UploadReply
    data class RateLimited(val retryAfterMs: Long) : UploadReply
    data object ServiceUnavailable : UploadReply
}

class ScriptedUploadGateway(
    private val replies: ArrayDeque<UploadReply>
) {
    suspend fun upload(
        draftId: String,
        idempotencyKey: String
    ): UploadReply {
        require(idempotencyKey.isNotBlank())
        return replies.removeFirst()
    }
}
~~~

Fake cho phép viết test độc lập với network radio. `LostAfterServerCommit` **chỉ có ý nghĩa** nếu fake server cũng có event store ghi record trước khi trả lỗi; một enum không chứng minh exactly-once. Không dùng fixture giả để tuyên bố đã kiểm TCP reset/NAT64 thật.

### 12.2. Test response-lost

~~~mermaid
sequenceDiagram
    participant APP as App/outbox
    participant API as Sandbox backend
    APP->>API: POST DRAFT-101, Idempotency-Key SYNC-301
    API->>API: Commit exactly one record
    API--xAPP: Response lost / client timeout
    APP->>APP: Keep queued; do not mark synced
    APP->>API: Retry same key SYNC-301
    API-->>APP: Return same server record
    APP->>APP: Mark synced after verified ACK
~~~

**Oracle:** backend count = **1 record** cho `SYNC-301`, không phải 2; outbox state cuối là `Synced`, nội dung/checksum không đổi. Nếu backend không hỗ trợ idempotency hoặc truy vấn kết quả, user-visible retry sau timeout có thể tạo duplicate; đó là **yêu cầu hợp đồng backend**, không thể chữa bằng chỉ đổi timeout client.

### 12.3. Test 429 và retry bounded

~~~text
HTTP 429 + Retry-After: 60
  -> app records nextEligibleAt (trusted/monotonic scheduling context)
  -> no immediate busy-loop
  -> request queued once
  -> server record count remains 0 before next attempt
  -> retry later with same idempotency key if permitted
~~~

Nếu `Retry-After` dạng HTTP-date, parser dùng absolute server-aware time. Với device time lệch, test inject clock và chỉ tiêu “không retry sớm hơn policy” thay vì sleep thật một phút. Không gộp 429 với 401 hoặc permission denied.

### 12.4. Cần thử cancellation và stale response

User hủy upload ở giây thứ 10, nhưng server có thể đã commit. Client không được tự báo “chưa gửi gì”, cũng không gửi lại nếu business đã cancel. Nếu A logout rồi B login và response A về, client phải discard result đối với UI/session B, nhưng backend record A đã tồn tại và phải được reconciled an toàn trong A scope.

## 13. Retry, timeout, circuit breaker và idempotency

### 13.1. Phân loại retry

| Outcome | Retry tự động? | Lý do |
|---|---|---|
| DNS/network unavailable | Có, bounded/backoff khi điều kiện phù hợp. | Có thể tạm thời. |
| HTTP 500/503 | Có, bounded/backoff; theo hợp đồng API. | Server issue tạm thời. |
| 429 | Có **sau** `Retry-After` và quota policy. | Tôn trọng rate-limit. |
| 401 | Refresh token **có kiểm soát** nếu còn session, rồi thử lại tối đa theo policy. | Không phải network. |
| 403 | Không tự retry như lỗi mạng. | Không có quyền hiện tại. |
| 409 conflict | Chạy conflict resolution hoặc query existing idempotent result. | Retry mù có thể ghi đè. |
| Client canceled | Không tự khởi động lại trái ý user. | Hủy là user intent. |
| Disk full | Không retry upload bằng cách xóa dữ liệu chưa sync. | Cần xử lý storage riêng. |
| Timeout after possible commit | Retry **cùng key** hoặc query server, không tạo mutation mới. | Kết quả ban đầu không chắc chắn. |

### 13.2. Backoff với jitter (ví dụ)

~~~kotlin
import kotlin.math.min
import kotlin.random.Random

fun retryDelayMs(
    attemptIndex: Int,
    random: Random
): Long {
    require(attemptIndex >= 0)
    val capped = min(attemptIndex, 6)
    val upper = min(60_000L, 1_000L shl capped)
    return random.nextLong(0L, upper + 1L)
}
~~~

Ví dụ full jitter **không có sleep/coroutine, không có Retry-After**; dùng fake Random để test bounds. Trong production, kết hợp retry budgets, deadline, background scheduling, status code và server hints, không chạy vòng retry trong UI main thread.

### 13.3. Timeout không chứng minh server không thực hiện

Một request HTTP timeout có thể đã đi vào server, commit và chỉ **ACK** bị mất. Test phải kiểm trạng thái server từ endpoint/test fixture; không reset local form và phát request mới với key mới. Với API không idempotent, cần thay đổi hợp đồng backend trước khi coi offline sync là tin cậy.

### 13.4. Circuit breaker

Nếu backend liên tục 503, circuit breaker tạm dừng calls để giảm tải và cải thiện UX. Nhưng test cần phân biệt:

- Retry quota đã dùng hết.
- Circuit đang open/half-open/closed.
- User chủ động retry khi phù hợp.
- Queue vẫn giữ nguyên và không mất mutation.

Không biến một circuit breaker local thành quyền cấp/thu hồi tài khoản; khi app reconnect, backend auth/ownership vẫn cần kiểm.

## 14. Offline-first: dữ liệu phải sống sót qua mạng mất và tiến trình chết

### 14.1. Một outbox có commit atomic

~~~text
Transaction 1 (local DB):
  update DRAFT-101 content/version
  insert outbox SYNC-301 with owner=A, payloadRef, idempotencyKey
COMMIT

Worker:
  read durable outbox
  check current owner/session/permission
  upload with same key
  verify server ACK / existing record
  transactionally mark outbox Synced
~~~

Nếu app tạo outbox trước khi nội dung ảnh/file được ghi bền, queue có thể trỏ tới file chưa tồn tại sau crash. Nếu ghi file trước nhưng DB transaction fail, file mồ côi có thể cần cleanup. Chọn **staging → atomic rename/commit ordering** cùng recovery scanner phù hợp; không có atomic transaction xuyên cả hệ tệp và DB một cách miễn phí.

### 14.2. State machine cho sync

~~~mermaid
stateDiagram-v2
    [*] --> LocalOnly
    LocalOnly --> Queued: Commit draft + outbox
    Queued --> Uploading: Network and policy allow
    Uploading --> Synced: Verified ACK
    Uploading --> Queued: Transport failure / retry
    Uploading --> NeedsAuth: Session expired
    Uploading --> Conflict: HTTP 409 with newer server version
    Uploading --> DiscardLateResult: Owner/generation changed
    Conflict --> Queued: User resolves/merge and requeue
    NeedsAuth --> Queued: Reauthenticated same owner
~~~

### 14.3. Đừng mất thông tin xác định thao tác

`SYNC-301` có idempotency key ổn định xuyên restart. Trạng thái retry gồm `attemptCount`/`nextEligibleAt` theo quy định, nhưng không lưu token auth vĩnh viễn trong outbox. Khi A logout, queue A vẫn được bảo vệ theo policy: hoặc giữ encrypted pending data cho A, hoặc xóa theo lựa chọn user; tuyệt đối không đồng bộ bằng token B.

### 14.4. “Offline mode” cũng cần phân cấp

Một ứng dụng offline-first có thể:

- Cho đọc nội dung local đã được phép, có gắn nhãn stale.
- Cho sửa bản nháp, ghi local transaction.
- Không tự chạy network mutation khi no path.
- Khi reconnect, sync theo permission hiện tại và conflict policy.
- Khi tài khoản bị thu hồi quyền trên server, không dùng offline copy của A để hiển thị cho B.

Test phải kiểm **auth và dữ liệu nhạy cảm** khi logout, không chỉ sync success.

### 14.5. Network handover và duplicate jobs

Nếu Wi-Fi và cellular đổi nhanh, hai callback mạng có thể khởi động hai sync workers cùng lúc. Test gửi cùng outbox ID cho **hai worker cạnh tranh** và xác minh repository lock/claim policy, cùng idempotency backend, không làm hai mutation với hai keys khác nhau.

## 15. Dung lượng: kiểm thử sai lệch giữa dự tính và thao tác ghi

### 15.1. Các lỗi dung lượng không giống nhau

| Tình huống | Nguyên nhân | Điều cần kiểm |
|---|---|---|
| Thiết bị gần hết chỗ | OS/file system không cấp đủ bytes. | Không làm hỏng nháp cũ, có cảnh báo. |
| Hết quota tài khoản | Giới hạn cloud/business, không phải bộ nhớ máy. | Không xóa bản chưa sync. |
| SQLite full | Transaction không cấp đủ chỗ. | Rollback hoàn toàn. |
| File URI denied | Permission/scoped grant không còn. | Yêu cầu chọn lại, không gọi là disk full. |
| Cache evicted | OS xóa cache có thể tái tạo. | Bản nháp quan trọng vẫn tồn tại. |
| I/O failure | Write/flush/rename bất thành. | Xử lý partial file, phục hồi đúng. |

`PHOTO-201` có kích thước giả định **8 MiB**, tương đương **8.388.608 bytes**. Số này không gồm temporary file, SQLite WAL, ảnh đã giải mã, thumbnails và overhead. Một app không được tự suy có thể lưu an toàn chỉ vì available capacity lớn hơn kích thước file gốc.

### 15.2. Kiểm tra trước không bảo đảm ghi xong

Trong khi app vừa đọc `availableBytes`, process khác hoặc OS có thể dùng bớt chỗ. File system vẫn có thể trả lỗi **giữa write/flush/commit**. Vì vậy cần test cả thiếu dung lượng từ đầu, giữa lúc ghi, sau lúc staging file durable và trước khi DB commit, và lúc restart sau crash.

~~~mermaid
flowchart TD
    A[Choose PHOTO-201] --> B[Check capacity as admission hint]
    B --> C[Stage a temporary file]
    C --> D{Write/flush successful?}
    D -->|No| E[Keep old draft, clean partial data]
    D -->|Yes| F[Validate size/hash, attach in DB transaction]
    F -->|Failed| G[Rollback; recover orphan staging]
    F -->|Success| H[PHOTO-201 attached]
~~~

### 15.3. Kết quả cần phân biệt

**Quota** là hạn mức app/server đặt ra, **free space** là tình trạng file system. “Cloud quota exceeded” không được báo thành “điện thoại hết dung lượng”, và ngược lại. Dù fail vì quota hay disk full, không được tự xóa `DRAFT-101` chưa sync. Phải cho user retry khi đủ điều kiện, giữ nội dung đã commit và dọn temp file trong phạm vi kiểm soát.

## 16. Android: StorageManager, SQLiteFullException và chiến lược ghi file

### 16.1. Kiểm tra capacity chỉ để định hướng

Android `StorageManager.getAllocatableBytes(StorageManager.UUID_DEFAULT)` có thể ước tính số bytes app có thể cấp phát, bao gồm phần cache có thể thu hồi theo chính sách hệ thống. Nó khác `File.freeSpace` và không bảo đảm thao tác ghi kế tiếp thành công. `allocateBytes` có thêm semantics cấp phát dự kiến, nhưng vẫn cần bắt lỗi I/O. <https://developer.android.com/training/data-storage/app-specific>

~~~kotlin
import android.content.Context
import android.os.storage.StorageManager
import java.io.IOException

fun canAttemptSave(
    context: Context,
    expectedBytes: Long
): Boolean {
    require(expectedBytes > 0)
    val manager = context.getSystemService(StorageManager::class.java)
    return try {
        manager.getAllocatableBytes(
            StorageManager.UUID_DEFAULT
        ) >= expectedBytes
    } catch (_: IOException) {
        false
    }
}
~~~

Mẫu này **không phải reserve dung lượng**. Production cần kiểm API availability và storage volume thực của file cần ghi. `expectedBytes` chưa bao gồm ảnh đã giải mã, WAL, staging, thumbnails, nên có capacity margin hợp lý; cuối cùng vẫn bắt `IOException`/SQLite full khi thực hiện.

### 16.2. Mỗi ngoại lệ có ý nghĩa khác

- `SQLiteFullException`: database không đủ chỗ ghi; transaction phải rollback.
- `IOException`/`ErrnoException`: file write/flush/fsync/rename fail; phân loại nguyên nhân khi có thể.
- `SecurityException`: file/document URI permission bị từ chối/thu hồi; không mặc nhiên do disk full.
- SQLite locked/busy: contention; không xử lý thành low-space.
- Không thể lấy stream từ provider: có thể media đã bị xóa hoặc quyền cấp tạm đã hết.

Đừng catch tất cả `Exception` và báo “Thiết bị đầy” vì che lỗi và khiến user xóa ảnh vô ích.

### 16.3. Ghi theo staged file và khôi phục

~~~kotlin
import java.io.File
import java.io.InputStream

fun stageThenPublish(
    input: InputStream,
    destination: File
): Boolean {
    val parent = destination.parentFile ?: return false
    val staging = File(parent, destination.name + ".partial")
    return try {
        staging.outputStream().use { output ->
            input.copyTo(output)
            output.flush()
        }
        if (!staging.renameTo(destination)) {
            staging.delete()
            false
        } else {
            true
        }
    } catch (_: java.io.IOException) {
        staging.delete()
        false
    }
}
~~~

**Lưu ý kỹ thuật:** skeleton này chưa xử lý parallel writers, fsync/file durability, atomic replacement, checksum, directory synchronization, DB transaction và cleanup khi process chết. Tên staging cố định có thể collision. Production cần unique staging name, cùng filesystem cho rename, file validation, commit ordering và recovery scanner. Không dùng skeleton trực tiếp để ghi đè file gốc của người dùng.

### 16.4. SQLite và file system không tự có cùng một transaction

Nếu app ghi `PHOTO-201` rồi thêm DB row tham chiếu file và outbox `SYNC-301`, lỗi disk giữa các bước có thể để lại orphan file hoặc broken reference. Test inject lỗi ở **trước file write, giữa file write, sau file durable/trước DB commit và sau DB commit/trước UI ack**. App phải khôi phục một trạng thái có giải thích được, không nói “đã attach” khi nội dung hỏng.

### 16.5. Không dùng máy thật chung để giả lập full disk

Ưu tiên fake `FileStore` hoặc SQLite fault injector cho hầu hết cases, và dùng emulator/test device riêng để kiểm actual `ENOSPC`. Script cần hard cap, theo dõi free space và cleanup; **không làm đầy phân vùng hệ thống điện thoại cá nhân hoặc CI runner chung**.

## 17. iOS: capacity, Data Protection và atomic writes

### 17.1. Dùng đúng loại available capacity

Apple cung cấp `volumeAvailableCapacityForImportantUsage` cho dữ liệu quan trọng do user yêu cầu và `volumeAvailableCapacityForOpportunisticUsage` cho cache/prefetch. Đây chỉ là **ước lượng phục vụ quyết định**; kết quả read capacity không bảo đảm file write sau đó được cấp phát. <https://developer.apple.com/documentation/foundation/checking-volume-storage-capacity>

~~~swift
import Foundation

func importantCapacity(in directory: URL) -> Int64? {
    let values = try? directory.resourceValues(
        forKeys: [.volumeAvailableCapacityForImportantUsageKey]
    )
    return values?.volumeAvailableCapacityForImportantUsage
}

func shouldTrySavingPhoto(
    expectedBytes: Int64,
    directory: URL
) -> Bool {
    guard expectedBytes > 0,
          let available = importantCapacity(in: directory)
    else { return false }
    return available >= expectedBytes
}
~~~

Với một số policy, capacity query không thành công nên được báo chưa biết thay vì mặc định coi hết dung lượng. Cần lựa chọn storage volume phù hợp với file thực tế; phép kiểm trước chưa thay xử lý error khi ghi.

### 17.2. Ghi file .atomic không biến mọi thứ thành transaction

~~~swift
import Foundation

func saveFixtureImage(_ bytes: Data, to url: URL) throws {
    try bytes.write(to: url, options: .atomic)
    // Linking with Core Data/SQLite is a separate transaction.
}
~~~

`Data.write(..., .atomic)` hỗ trợ staging/replace theo Foundation, nhưng không có atomic commit xuyên FileManager và database. Test process chết giữa file durable và DB commit; cần recovery scanner/dọn orphan và không mất bản nháp cũ.

### 17.3. File protection và cache khác low storage

Data Protection của iOS có thể khiến tệp không đọc được khi máy khóa theo protection class; lỗi này khác `ENOSPC`. File trong `Caches`/temporary có thể bị OS thu hồi, nên không đặt bản duy nhất của nháp chưa sync ở đó. Thử lock/unlock, background transfer, reinstall, backup/restore, và file URL từ document picker có security scope hết hạn.

### 17.4. Migration thiếu dung lượng

Khi app upgrade schema hoặc chuyển format ảnh, migration có thể cần phần chỗ tạm lớn hơn dữ liệu hiện tại. Test trên bản DB cũ với disk gần đầy, inject lỗi migration, đảm bảo DB cũ vẫn dùng được/retry khi có chỗ; không tự xóa báo cáo để “thành công migration”.

## 18. Kiểm thử ghi hỏng giữa chừng và phục hồi sau crash

### 18.1. Thử tại nhiều điểm lỗi

Với `PHOTO-201` 8 MiB, tạo các lỗi có kiểm soát:

~~~text
ST-01: fail before first byte.
ST-02: fail after writing 1 MiB.
ST-03: fail after writing 7 MiB.
ST-04: write 8 MiB but fail on flush.
ST-05: file durable but DB transaction fails.
ST-06: file+DB committed; process killed before UI ACK.
~~~

**Expected:** ST-01…ST-05 không khiến DB đánh dấu ảnh Attached khi thiếu/hỏng file; bản nháp đã commit trước đó không đổi. ST-06 sau cold start phải phát hiện ảnh đã attach bằng DB/ref/checksum, không tự tạo attachment mới hoặc outbox job duplicate.

### 18.2. Writer có thể inject IOException

~~~kotlin
import java.io.IOException
import java.io.OutputStream

class FailAfterBytesOutputStream(
    private val delegate: OutputStream,
    private val maxBytes: Long
) : OutputStream() {
    private var written = 0L

    override fun write(b: Int) {
        if (written >= maxBytes) {
            throw IOException("Simulated mid-stream write failure")
        }
        delegate.write(b)
        written++
    }

    override fun close() {
        delegate.close()
    }
}
~~~

Mẫu này chỉ gây **simulated IOException**, không chứng minh OS đã ném `ENOSPC` hoặc SQLiteFullException. Dùng cả unit fault injection và ít nhất một bài test actual error mapping trên môi trường đã được cấp phép.

### 18.3. Kiểm chứng dữ liệu

Kiểm SHA-256 của **fixture giả**, kích thước, số attachments, DB version, outbox records và server records. Hai tệp có cùng length chưa chắc cùng nội dung. Khi test fail, không upload ảnh/thông tin thật vào report; test artifacts có thể chứa PII nếu dùng dữ liệu production.

### 18.4. Dọn dẹp thất bại cũng là test

Khi disk full, thao tác `staging.delete()`/cleanup có thể thất bại do permissions hoặc file handles. Lần restart sau nên có recovery scanner nhận diện orphan staging theo operation ID và retention policy. Không dọn một file chỉ vì tên có suffix `.partial` nếu đó có thể là file khác của người dùng.

## 19. Giới hạn tài nguyên: RAM, CPU, nhiệt, pin và nền

### 19.1. Memory pressure không phải network failure

Android và iOS có thể kết thúc tiến trình để thu hồi RAM **mà không gửi callback cảnh báo trước**. `DRAFT-101`/`SYNC-301` phải được commit bền. Một `ViewModel`, singleton hoặc SwiftUI `@State` chỉ ở RAM không đủ bảo đảm nội dung sống sót.

### 19.2. Decode bitmap và peak memory

JPEG/HEIC 8 MiB có thể giải mã thành bitmap lớn hơn nhiều. Khi hiển thị 50 thumbnails cùng lúc, phải downsample/lazy load/cap image cache và release khi không hiển thị. Test resident memory, Java/native heap, peak decoded image count, fast scroll, rotation, foreground/background và return-to-screen leak.

### 19.3. Bảng giới hạn

| Tài nguyên | Trigger | Expected |
|---|---|---|
| RAM | Mở ảnh lớn liên tiếp, memory warning, OS kill. | Không leak, khôi phục draft. |
| CPU | OCR/compression/export dài. | UI không ANR/hang, có cancel. |
| Thermal | Serious/critical trên thiết bị thử hoặc fake. | Hoãn việc nặng khi thích hợp, không mất dữ liệu. |
| Battery/Low Power | Tiết kiệm pin, hết pin/đổi trạng thái. | Không busy polling, tôn trọng OS scheduling. |
| Background | Home, màn khóa, OS hạn chế jobs. | Persist work; không hứa chạy đúng giây. |
| File descriptor | Nhiều file streams/sockets chưa đóng. | Cleanup, không nhầm resource exhaustion với disk full. |
| Network radio | Handover/cellular expensive. | Không gửi trùng và tôn trọng data-saving. |

### 19.4. Chỉ số hiệu năng

“Không crash” chưa đủ: UI có thể treo 20 giây, pin tụt nhanh hoặc backend nhận duplicate records. Một performance test tốt cần ngưỡng SLO được thống nhất theo thiết bị class, baseline, confidence interval khi có dao động, và kết quả data integrity.

## 20. Android: low memory kill khác Activity recreation

### 20.1. Callback onTrimMemory thay đổi theo Android version

Android `ActivityManager.MemoryInfo` có low-memory hints, `onTrimMemory` dùng để dọn cache có thể tái tạo. Theo tài liệu Android cập nhật, từ Android 14 (API 34) nhiều legacy trim levels không còn được gửi; `TRIM_MEMORY_UI_HIDDEN` và `TRIM_MEMORY_BACKGROUND` là những tín hiệu được guidance nhấn mạnh. Không viết test đòi `TRIM_MEMORY_RUNNING_CRITICAL` luôn được gửi rồi báo app fail trên API 34+. <https://developer.android.com/topic/performance/memory/manage-app-memory>

### 20.2. Kotlin memory callback minh họa

~~~kotlin
import android.content.ComponentCallbacks2
import android.content.res.Configuration

interface RecreatableCache {
    fun evict()
}

class ImageMemoryCallback(
    private val cache: RecreatableCache
) : ComponentCallbacks2 {
    override fun onConfigurationChanged(newConfig: Configuration) = Unit

    override fun onLowMemory() {
        cache.evict()
    }

    override fun onTrimMemory(level: Int) {
        if (level == ComponentCallbacks2.TRIM_MEMORY_UI_HIDDEN ||
            level == ComponentCallbacks2.TRIM_MEMORY_BACKGROUND) {
            cache.evict()
        }
    }
}
~~~

Mã minh họa chưa chứa cách register/unregister và chính sách xử lý các API levels khác. Cache được dọn phải **tái tạo được**, không phải ảnh/báo cáo duy nhất chưa sync. Unit test callback không đồng nghĩa OS sẽ gọi nó trước process death.

### 20.3. Hai loại recreate

- **Activity recreation** do đổi cấu hình: process/singletons có thể còn. Test với `ActivityScenario.recreate()` và SavedStateHandle.
- **OS process death**: heap biến mất, app cold-start. Test bằng emulator/test device với công cụ đã kiểm chứng, kiểm DB/outbox và user state sau restart.
- **Force-stop** bằng `adb shell am force-stop` **khác** low-memory kill: force-stop có thể chặn scheduled work/alarms cho tới khi user mở app. Không lấy force-stop làm phép thử chứng minh WorkManager tự chạy ngay sau LMK.

### 20.4. Tool và memory evidence

Android Studio Memory Profiler, Perfetto, Android Vitals/ProfilingManager giúp phân tích heap, bitmap leaks, RSS và LMK/ANR theo khả năng API. Heap dump có thể chứa dữ liệu người dùng; dùng test fixtures và bảo vệ quyền truy cập artifacts.

### 20.5. Resource pressure không cho phép mất quyền bảo mật

Nếu A mở báo cáo, OS kill app, B login khi máy khởi động lại, không được phục hồi màn hình A từ state cũ cho B. Session/account guards phải chạy **trước** việc giải mã cache/hiển thị nội dung.

## 21. iOS: memory warning, thermal state và Low Power Mode

### 21.1. Không chờ termination callback để lưu nháp

iOS có `UIApplication.didReceiveMemoryWarningNotification` trong một số điều kiện, nhưng **không bảo đảm có memory warning trước khi app bị kết thúc**. Một thiết kế chỉ save `DRAFT-101` trong `applicationWillTerminate` là nguy hiểm. Hãy commit nội dung theo hành vi người dùng và có durable outbox, rồi kiểm sau cold start.

### 21.2. Thermal và low power

`ProcessInfo.processInfo.thermalState` có các mức `nominal`, `fair`, `serious`, `critical`. `ProcessInfo.isLowPowerModeEnabled` biểu diễn trạng thái tiết kiệm pin. `ProcessInfo.thermalStateDidChangeNotification` giúp quan sát thay đổi; theo tài liệu Apple cần đọc `thermalState` trước khi đăng ký notification này. <https://developer.apple.com/documentation/foundation/processinfo>

~~~swift
import Foundation

func allowExpensivePhotoProcessing() -> Bool {
    let info = ProcessInfo.processInfo
    guard !info.isLowPowerModeEnabled else { return false }

    switch info.thermalState {
    case .nominal, .fair:
        return true
    case .serious, .critical:
        return false
    @unknown default:
        return false
    }
}
~~~

Code là một **business policy giả lập**, không phải quy tắc bắt buộc cho mọi app hoặc lệnh OS cấm xử lý ảnh trong Low Power Mode. Với công việc user chủ động yêu cầu, có thể chọn cách khác và hiển thị quyết định. Không có API thông dụng để ép iPhone thật vào nhiệt độ `critical` một cách an toàn/định lượng trên mọi thiết bị: unit test với fake ResourceMonitor, device lab để xác minh behavior thực.

### 21.3. iPad multiwindow và memory kill

Hai scenes có thể mở cùng `DRAFT-101` và ghi đồng thời. Test optimistic version/conflict policy khi Scene A lưu, Scene B lưu cũ, rồi process bị kill. Không dựa vào thứ tự scene callback để quyết định phiên bản mới nhất; DB/server authoritative version mới là oracle.

### 21.4. Background transfer không thay durable commit

`URLSessionConfiguration.background` và `BGTaskScheduler` có contract/constraints riêng, nhưng không bảo đảm một tác vụ luôn chạy tức thì khi app về nền, màn bị khóa hoặc Low Power Mode. Test expiration/cancel/retry, và bảo đảm input file/outbox được persist trước khi background transfer. Tránh lấy một test chạy thành công trên Simulator làm bằng chứng mọi iPhone cùng behavior.

### 21.5. Instruments và MetricKit

Dùng Instruments (Allocations, Leaks, Time Profiler, Energy Log/hangs theo công cụ sẵn có) và Xcode Organizer/MetricKit khi phù hợp để đo RAM, CPU, hangs, foreground/background và energy. Data từ heap/log có thể nhạy cảm, nên chỉ thu trên test fixtures hoặc áp quyền truy cập/retention bảo vệ.

## 22. Tính toán thời gian và ngưỡng performance đúng điều kiện

### 22.1. Ví dụ tốc độ upload lý tưởng

`PHOTO-201` = **8 MiB** = **8.388.608 bytes** = **67.108.864 bit**. Với mạng lab **512 kbit/s upstream** (512.000 bit/giây) và không có overhead:

\[
T_\mathrm{ideal}
=\frac{8\,388\,608\times8}{512\,000}
=131{,}072\ \mathrm{s}
\approx2\ \mathrm{phút}\ 11\ \mathrm{giây}.
\]

Thời gian thực còn có TCP/TLS/HTTP overhead, retries, server processing và packet loss. Nếu sản phẩm đặt timeout mỗi request 30 giây, **không thể kỳ vọng upload ảnh 8 MiB một lần trong 30 giây** ở profile 512 kbit/s. Cần đổi chunking/timeout strategy, không kết luận app “chậm” chỉ từ thiết lập test thiếu thực tế.

### 22.2. Metric mỗi tầng

| Chỉ số | Mục đích | Bằng chứng |
|---|---|---|
| Connect timeout | Không treo khi TCP/TLS không lập được. | Controlled network failure. |
| Per-request timeout | Giới hạn một attempt. | Fake clock + client transport test. |
| End-to-end sync latency | Từ local commit tới server ACK. | Device lab profile và server timestamp. |
| Recovery delay | Mạng trở lại → outbox được xử lý. | Foreground/device E2E test. |
| Frame responsiveness | UI vẫn nhập nháp khi upload chậm. | Jank/hang measurement. |
| Peak memory | Không OOM với ảnh nặng. | Real device profiler; machine class. |
| Power/thermal | Không chạy background loop vô hạn. | Device profiling và resource signals. |
| Data integrity | Dữ liệu đúng sau lỗi. | DB/file checksum/server count. |

Không dùng một threshold “200 ms” làm quy luật chung cho Android/iOS. SLO cần theo thiết bị mục tiêu, radio profile, yêu cầu sản phẩm và dữ liệu thực tế; so sánh cùng điều kiện.

### 22.3. Giữ UX trung thực

App chỉ ghi vào queue thì hiển thị **“Đã lưu trên thiết bị, đang chờ đồng bộ”**, không “Đã đồng bộ”. Khi server ACK đúng, mới hiển thị thành công. Với lỗi low-storage, giữ bản draft cũ và giải thích cần thêm dung lượng; không tự động xóa ảnh chưa upload.

## 23. Tổ hợp lỗi: pairwise chưa đủ cho race nguy hiểm

### 23.1. Một không gian trạng thái

Giả sử bài test có:

- Permission: 4 trạng thái `allowed, denied, limited, revoked`.
- Network: 5 trạng thái `online, offline, slow, timeout, response-lost`.
- Storage: 3 trạng thái `healthy, nearly-full, write-fails`.
- Process: 3 trạng thái `foreground, background, killed`.

Tổng số tổ hợp:

\[
4\times5\times3\times3=\boxed{180\ \text{tổ hợp}}.
\]

Không nên chạy 180 full E2E tests mọi commit nếu chi phí quá lớn. Dùng risk-based scenarios và pairwise để phủ cặp điều kiện phổ biến; **thêm các chuỗi sự kiện nhiều bước bắt buộc** vì race phụ thuộc thời điểm, pairwise tĩnh không đủ.

### 23.2. Các chuỗi không được bỏ qua

~~~text
SEQ-1  Permission allowed -> camera open -> permission revoked
       -> process killed -> cold start -> draft intact.

SEQ-2  Upload starts -> server commits -> ACK lost
       -> process killed -> retry same key -> one server record.

SEQ-3  Disk almost full -> partial file write fails
       -> cleanup fails -> restart -> no broken DB reference.

SEQ-4  Account A starts upload -> logout -> B login
       -> delayed A result -> no A data appears in B.

SEQ-5  Foreground -> background + Low Power Mode
       -> job deferred -> device recovers -> outbox resumes once.
~~~

### 23.3. Thang ưu tiên rủi ro

Một score **nội bộ minh họa**:

\[
\text{Risk} = \text{Severity}\times\text{Likelihood}
\times\text{DetectionDifficulty}.
\]

Ba thang **1–5**, score tối đa **125**. Ví dụ mất bản nháp khi disk full có severity 5, likelihood 3, detection difficulty 4 → **60**. Lỗi security nghiêm trọng vẫn bắt buộc test dù score thấp; con số trên **không phải ISO threshold bắt buộc**.

### 23.4. Coverage theo trạng thái chứ không chỉ line coverage

Tổng kết test coverage cần có:

- Mỗi permission state và transition quan trọng.
- Mỗi network error class và retry policy.
- Storage fail ở trước/trong/sau commit.
- Foreground/background/process death/restore.
- Account switch/race/security boundary.
- Recovery cuối cùng và các nguồn dữ liệu chính xác.

Một bộ unit tests đạt 100% lines nhưng không có “ACK lost after commit” hoặc “A logout trước callback” vẫn **thiếu các rủi ro chủ đạo**.

## 24. Điều phối test lab, tái lập lỗi và evidence tối thiểu

### 24.1. Một test report phải khẳng định điều kiện đầu vào đã thực sự xảy ra

~~~text
Test ID: NET-03
Device: Android emulator, API 35, app test build v1
Account: A (sandbox)
Seed: DRAFT-101 committed, PHOTO-201 8 MiB
Fault: Sandbox server commits SYNC-301, proxy drops response
Trigger: Manual sync
Observed:
  client timeout = yes
  server commit count = 1
  outbox before retry = Queued
  final server record count = 1
  final outbox = Synced
Result: PASS
~~~

Mọi giá trị trên là **report mẫu giả lập**; không có thiết bị/server nào đã thực sự được test trong bài. Báo cáo phải có OS/SDK/build, network shaping profile, permission state và initial DB snapshot **khi có liên quan**.

### 24.2. Một bộ log an toàn

~~~csv
case_code,platform,condition,event,outcome,elapsed_ms
PER-01,android,permission_denied,camera_request,fallback_shown,180
NET-03,ios,response_lost,upload_retry,one_server_record,940
ST-05,android,db_commit_failed,attach_photo,old_draft_retained,55
RES-06,ios,process_restarted,restore_outbox,queued_recovered,230
~~~

Các số ms là **minh họa**, không phải performance results. Không log raw `PHOTO-201` bytes, địa chỉ thực, access token, bearer HTTP headers, user emails, tên file chứa định danh hoặc ảnh chụp màn hình người dùng thật. Test artifacts có retention/ACL và chỉ chứa fixtures được cho phép.

### 24.3. Khi nào nên dùng INCONCLUSIVE?

**INCONCLUSIVE** nếu không xác minh được fault injection đã hoạt động, ví dụ:

- Tưởng mạng đang 512 kbit/s nhưng shaping profile chưa bật.
- Tưởng user denied permission nhưng OS đã cấp từ lần test trước.
- Tưởng hết dung lượng nhưng chỉ thấy toast giả.
- Tưởng process bị LMK nhưng thực tế test runner force-stop app.
- Tưởng server đã commit nhưng không có server-side evidence.

Không đổi INCONCLUSIVE thành PASS để CI xanh; cải thiện setup/observability và chạy lại trên môi trường cô lập.

### 24.4. Cleanup và isolation

Mỗi ca kiểm thử có `setup → inject → action → assert → cleanup`. Cleanup được chạy kể cả fail nhưng không được tự làm mất evidence quan trọng trước khi thu. Reset sandbox server tables bằng test API có auth, xóa file staging do test tạo, restore permission/network profile, ngắt proxy và phục hồi device snapshot. **Không để network throttling hoặc proxy debug sót trên thiết bị thật của người khác.**

### 24.5. CI không nên dựa thời gian sleep cứng

Một test chờ `Thread.sleep(30_000)` để hy vọng job xong sẽ flake trên runner chậm. Dùng test dispatcher/virtual time trong unit, idling resources/expectations cho UI, await state predicates và bounded timeouts ở E2E. Khi OS scheduling vốn không có SLA, test nên xác nhận state persist/future eligibility, rồi chạy kiểm chứng khi conditions được đáp ứng; không yêu cầu job chạy đúng mili-giây.

### 24.6. Không inject lỗi bằng cách giảm bảo mật

Không tắt certificate validation, không cấp full storage/contacts permission để tránh dialog, không thay user identity tùy tiện, không chạy root trên máy production để tạo `ENOSPC`. Fault injector chỉ có trong **test-only build/runtime**, được bảo vệ không thể bật từ remote config production.

## 25. Ma trận 48 ca kiểm thử quyền, mạng, dung lượng và tài nguyên

Các ca dưới đây là **kế hoạch** và expected results, chưa phải test đã chạy. Để tái hiện, test runner phải ghi rõ build/OS/device/fixturing và oracle. Các mã `T01–T48` độc lập, reset fixtures trước mỗi ca; không cộng trạng thái từ test trước vào test tiếp theo.

### 25.1. T01–T12: quyền truy cập

| Mã | Setup/injection | Action | Expected result |
|---|---|---|---|
| **T01** | Android fresh install, Camera chưa hỏi. | User chọn chụp ảnh cho `DRAFT-101`. | Prompt đúng lúc, không xin ở splash. |
| **T02** | Android Camera denied. | User thử chụp. | Không mở camera; cho nhập tay/chọn ảnh theo API phù hợp; draft vẫn còn. |
| **T03** | Android user Deny lặp và flags hạn chế prompt. | User thử lại. | Không loop dialog; hướng dẫn Settings/fallback đúng ngữ cảnh. |
| **T04** | Android Camera one-time granted rồi revoke. | Chuyển app nền và quay lại. | Không tự dùng camera khi mất quyền; nếu OS kill, khôi phục draft. |
| **T05** | Android 13+ POST_NOTIFICATIONS denied. | Backend có report update. | In-app inbox vẫn xem được, không ép bật push. |
| **T06** | Android Photo Picker trả đúng một ảnh. | User gắn ảnh. | Không đòi READ_MEDIA_IMAGES full chỉ cho một lựa chọn. |
| **T07** | iOS Camera notDetermined, user Deny. | User tap capture. | Giải thích rõ và dùng fallback, không fail entire note editor. |
| **T08** | iOS PhotoKit limited, chỉ cho phép một asset. | User mở thư viện. | Không đọc asset không được phép, có UI chọn thêm/system picker. |
| **T09** | iOS Location When In Use/accuracy limited. | Feature yêu cầu GPS chính xác. | Nêu giới hạn accuracy, không giả tọa độ chính xác đã có. |
| **T10** | iOS Notifications provisional/denied. | Người dùng xem report. | Data inbox không phụ thuộc OS banner; permission copy đúng. |
| **T11** | A bắt đầu chọn ảnh, logout, B login trước callback. | Callback của A về trễ. | B không nhận file/preview A; owner+generation được kiểm. |
| **T12** | User thu hồi quyền trong Settings khi app background. | Cold/warm start. | Recheck status, không dùng cached granted flag hoặc stale scoped URI. |

### 25.2. T13–T24: mạng và backend

| Mã | Setup/injection | Action | Expected result |
|---|---|---|---|
| **T13** | Offline ngay từ trước. | Tap Sync `DRAFT-101`. | `SYNC-301` queued, server count 0, không báo Synced. |
| **T14** | Network path có nhưng DNS fail. | Sync. | Retry bounded, UI “không tới được máy chủ”, không leak headers. |
| **T15** | Wi-Fi connected nhưng captive portal. | Sync. | Không coi network connected là API reachable; không gửi token vào portal. |
| **T16** | HTTPS certificate không hợp lệ. | Sync. | TLS failure, **không** disable certificate checks. |
| **T17** | Mạng chậm/latency 400ms. | Upload ảnh 8 MiB. | UI responsive, timeout phù hợp, profile được xác nhận. |
| **T18** | Disconnect giữa upload trước server commit. | Sync rồi reconnect. | Không mất outbox; retry same key, một final record. |
| **T19** | Server **commit** rồi response bị mất. | Client timeout/retry. | **Một** server record cho `SYNC-301`, không duplicate. |
| **T20** | Backend trả HTTP 401 rồi refresh token thành công. | Request cần auth. | Refresh bounded/single-flight, retry đúng account. |
| **T21** | Backend trả HTTP 403. | Retry logic kích hoạt. | Không retry vô hạn hay mở dữ liệu; báo không có quyền. |
| **T22** | Backend trả HTTP 409 version conflict. | Save offline edit. | Conflict policy, không overwrite remote mới. |
| **T23** | Backend trả 429 với `Retry-After: 60`. | Sync. | Không busy loop; schedule retry theo policy và same key. |
| **T24** | Wi-Fi→cellular handover, hai network callbacks. | Sync queue một lần. | Không khởi động hai mutation khác keys; backend chỉ một record. |

### 25.3. T25–T36: dung lượng, quota và tệp

| Mã | Setup/injection | Action | Expected result |
|---|---|---|---|
| **T25** | Device đủ chỗ nhưng account cloud quota hết. | Upload report. | Báo cloud quota; không tự xóa local pending data. |
| **T26** | Local capacity estimate thấp hơn 8 MiB + overhead. | Attach `PHOTO-201`. | Admission warning, vẫn giữ draft cũ. |
| **T27** | File write inject fail ngay byte đầu. | Attach ảnh. | Không tạo reference hỏng; cleanup. |
| **T28** | File write inject fail tại **1 MiB**. | Attach ảnh. | Partial staging không được coi Attached; draft nguyên. |
| **T29** | File write fail tại **7 MiB**. | Attach ảnh. | Giữ bản cũ, không tạo `SYNC-301` cho file invalid. |
| **T30** | Full 8 MiB viết xong nhưng flush fail. | Attach ảnh. | Không commit metadata “thành công”. |
| **T31** | File durable, DB transaction fail. | Attach + queue. | Recovery orphan file, không orphan DB reference. |
| **T32** | File+DB committed rồi process chết trước UI ACK. | Restart. | DB/attachment hiện đúng một lần, không tạo duplicate. |
| **T33** | Cache file được OS xóa. | Mở lại app. | Cache regenerate, nháp chưa sync vẫn còn. |
| **T34** | Android SQLiteFullException during migration. | Upgrade app DB. | DB cũ không bị phá, có retry/fallback. |
| **T35** | iOS file protection ngăn đọc khi máy khóa. | Background file upload. | Phân loại file inaccessible, không báo disk full. |
| **T36** | URI từ document picker bị thu hồi sau restore. | Đọc attachment. | Chọn lại/giải thích, không crash hoặc truy cập lén. |

### 25.4. T37–T48: tài nguyên, lifecycle và tổ hợp

| Mã | Setup/injection | Action | Expected result |
|---|---|---|---|
| **T37** | Android Activity recreation do đổi cấu hình. | Đang sửa draft. | UI nhỏ restore, DB/outbox không mất. |
| **T38** | Android background process bị OS/runner mô phỏng kill. | Cold start. | Khôi phục `DRAFT-101` và `SYNC-301` từ durable store. |
| **T39** | Force-stop thay vì LMK trong test khác. | Kiểm WorkManager. | Báo khác biệt trong evidence; không coi force-stop là LMK. |
| **T40** | Android memory trim callback. | Scroll ảnh đã cache. | Cache tái tạo được dọn, draft không bị xóa. |
| **T41** | iOS simulated serious thermal state. | Tác vụ xử lý ảnh nặng. | App domain policy giảm/hoãn khi thích hợp, giữ input. |
| **T42** | iOS Low Power Mode, app background. | Chờ sync. | Không busy-poll; durable outbox, không hứa chạy ngay. |
| **T43** | iOS process kill không có termination callback. | Cold start. | Draft/queue restore, UI không báo dữ liệu mất. |
| **T44** | 50 thumbnails/scroll nhanh ở thiết bị RAM thấp. | Vào/ra màn ảnh 20 lần. | Bounded cache, không tăng heap không giới hạn. |
| **T45** | Hai scenes cùng sửa draft, một scene stale. | Save cạnh tranh rồi kill. | Conflict/version protection, data nhất quán. |
| **T46** | A logout, B login trong khi request A đang chạy. | Response A về muộn. | B không thấy data A, không dùng token B để commit A. |
| **T47** | Server commit+lost ACK, process kill rồi retry. | Restart và sync. | Một record ở server, một outbox synced. |
| **T48** | Permission revoke + disk near full + mạng offline. | User tiếp tục chỉnh draft. | App chỉ ghi khi có chỗ, giữ data đã commit, fallback quyền, không upload sai. |

### 25.5. Điều cần ghi khi thực thi từng ca

Mỗi ca phải có **precondition, fault injection method, confirmation fault active, action, expected UI/DB/server evidence, pass/fail, cleanup**. Với T38, giải thích kỹ **loại kill đã tạo**; với T25/T26, phân biệt cloud quota và free disk; với T19/T47, phải có server-side record count. **Nếu không xác minh được điều kiện test, kết quả là INCONCLUSIVE**, không được ghi PASS.

### 25.6. Tầng nào nên chạy test nào?

| Bộ | Unit/component | OS integration | Real device/reliability |
|---|---|---|---|
| T01–T12 permission | Fake policy, account guard. | Prompts, Settings, limited, selected grants. | OEM/version/policy differences. |
| T13–T24 network | Scripted gateway, virtual time, idempotency. | Network stack, HTTP mapping, background. | Radio handover, shaping/TLS, IPv6. |
| T25–T36 storage | Fault-injecting writer, DB rollback. | Real provider/SQLite/volume, file protection. | Low storage + migration on controlled device. |
| T37–T48 resource | Simulated resource state and cold start repository. | Lifecycle/instrumentation, scenes, jobs. | Memory/thermal/battery/performance actual. |

Không đẩy toàn bộ 48 ca sang UI automation nếu unit/contract test có thể chứng minh logic nhanh và ổn định hơn. Nhưng những API OS cụ thể **phải có** integration/device coverage.

## 26. Bài thực hành: kiểm thử Sổ tay hiện trường ở điều kiện bất lợi

### 26.1. Dữ kiện chung

**Dữ kiện giả lập cho toàn bộ các ca:**

- `Account A` sở hữu `DRAFT-101`, `PHOTO-201` và `SYNC-301`. `Account B` không có quyền với bản nháp của A.
- `DRAFT-101` có nội dung đã commit trước khi thử, phải giữ nguyên dù ảnh/gửi mạng lỗi.
- `PHOTO-201` là fixture ảnh **8 MiB = 8.388.608 byte**; SHA-256 biết trước trong test fixture, không phải ảnh người dùng thật.
- `SYNC-301` là idempotency key được ghi bền cùng outbox record, sandbox backend hỗ trợ trả cùng server result khi request với key giống nhau đến lại.
- Outbox có states `Queued`, `Uploading`, `Synced`, `NeedsAuth`, `Conflict`; app có thể cold-start phục hồi queue từ DB.
- Backend kiểm tra account/session; request A không được dùng token B để ghi, đọc hoặc “xác nhận” dữ liệu A.
- Máy test có Android Emulator/API test target và iPhone/iPad test device, đều có tài khoản giả, không ghi credential/PII thật.
- Trong ca mạng chậm, **upstream = 512 kbit/s** và ảnh = 8 MiB; đây là tốc độ bit lý tưởng *trước overhead*. Có một test timeout **30 giây**.
- Trong ca quota/disk, giá trị available capacity được **đưa riêng ở từng ca**. Không tự áp hạn mức đó cho ca khác.

**Mỗi ca C1–C18 độc lập.** Reset OS settings, fake network, DB/server fixtures, account/permission state trước mỗi ca. Không cộng dồn kết quả retry, timestamps hoặc dung lượng từ ca trước. Nếu một ca thiếu store/backend evidence, nêu **INCONCLUSIVE**, không tự thêm giả định.

### 26.2. Đề bài C1–C18

| Ca | Điều kiện và thao tác | Yêu cầu kết luận |
|---|---|---|
| **C1 – Camera denied** | Android user từ chối Camera khi đang sửa `DRAFT-101`. | UI fallback gì? Có được xóa draft không? |
| **C2 – One-time revoked** | Android được cấp camera một lần, user thu hồi trong Settings; OS kết thúc process. | Khi cold-start phải kiểm điều gì? |
| **C3 – Photos limited** | iOS cho PhotoKit truy cập đúng **một ảnh**, app muốn xem ảnh khác. | Có được quét toàn thư viện không? Có cách chọn ảnh khác? |
| **C4 – Notification denied** | Android 13+ user không cho `POST_NOTIFICATIONS`, backend có cập nhật báo cáo. | Inbox có bị khóa không? |
| **C5 – Offline before sync** | Mạng tắt trước khi user bấm “Đồng bộ” `SYNC-301`. | Trạng thái outbox, backend count và thông điệp? |
| **C6 – DNS fail** | Wi-Fi báo connected nhưng domain API không phân giải. | Có phải user đã online backend? Retry thế nào? |
| **C7 – Response lost** | Backend đã commit `SYNC-301` đúng một lần, ACK bị mất, client timeout. | Sau retry, backend có bao nhiêu record và key nào phải dùng? |
| **C8 – HTTP 429** | Server trả `429 Retry-After: 60` tại test clock `t=0`. | Có được retry ngay tại `t=1s`? Khi nào đủ điều kiện? |
| **C9 – 401 rồi 403** | API trả 401, refresh access token một lần thành công; retry trả 403. | Có được refresh/retry vô hạn không? |
| **C10 – Network handover** | Hai network callbacks cùng kích hoạt worker lúc Wi-Fi đổi cellular. | Làm sao tránh hai upload thành hai records? |
| **C11 – Capacity 6 MiB** | Android chỉ còn **6 MiB** allocatable theo fixture, ảnh 8 MiB chưa tính overhead. | Có nên bắt đầu attach không? Có được xóa ảnh đã commit? |
| **C12 – Partial file** | Writer fail sau **1 MiB** của `PHOTO-201`. | File/DB/outbox ở trạng thái nào? |
| **C13 – File durable, DB fail** | Đã viết đủ 8 MiB, checksum đúng nhưng transaction gắn file với draft thất bại. | App phục hồi thế nào sau restart? |
| **C14 – Kill after commit** | File và DB row/outbox đã commit; process chết trước khi UI báo attach thành công. | Restart có được attach thêm lần nữa không? |
| **C15 – Protected file** | iOS file chỉ đọc được khi unlock, background upload chạy lúc máy khóa. | Phân loại lỗi và hướng xử lý? |
| **C16 – Thermal serious** | iPhone test có `thermalState=.serious`, Low Power Mode enabled; app chuẩn bị nén nhiều ảnh. | Nên xử lý tác vụ/nháp thế nào? |
| **C17 – Account switch race** | A khởi động upload; logout A, login B; ACK của A về sau. | Có được gắn data A vào B hoặc dùng token B cho retry A không? |
| **C18 – Throughput math** | Ảnh 8 MiB, upstream **512 kbit/s** (512.000 bit/s), không overhead; test request timeout 30 giây. | Tính thời gian tối thiểu lý tưởng, so sánh timeout, đề xuất kiểm thử phù hợp. |

### 26.3. Bài nộp

1. Viết decision table C1–C18 với **fault injected, validation fault active, expected UI, local DB/outbox, sandbox server result, tầng kiểm thử**.
2. Vẽ hai sơ đồ: **permission revoked → process death → restore** và **server committed → response lost → retry same idempotency key**.
3. Với C11/C12/C13/C14, chỉ rõ **điểm commit nào đã xảy ra**, temp file nào được giữ/dọn và liệu `PHOTO-201` được phép đánh dấu Attached.
4. Với C7/C10/C17, chứng minh backend record count và account owner: **không duplicate, không cross-account**.
5. Với C8, dùng fake clock để kiểm không retry trước 60s; giải thích cách parser có thể xử lý `Retry-After` dạng HTTP-date trong sản phẩm thật.
6. Với C18, tính bytes, bits, giây, phút/giây và giải thích tại sao timeout 30 giây không chứng minh hiệu năng app kém.
7. Chọn ít nhất **8 ca** đại diện permission, DNS/TLS/network, disk full, memory/thermal và process/account switch; nói rõ ca nào cần device thật.
8. Đưa mẫu log chỉ có **mã ca, platform, điều kiện, loại kết quả và thời gian**, không có ảnh, GPS, số điện thoại, token hay nội dung bản nháp.

### 26.4. Tiêu chí PASS tổng thể

**Data integrity**: draft đã commit không mất, attachment chỉ xuất hiện khi file+DB hợp lệ, outbox không thành Synced trước ACK. **Security**: không dùng quyền đã revoke, không lẫn A/B. **Reliability**: retry cùng key và chống duplicate. **UX**: fallback khi denied, phản hồi đúng lỗi, không gây hiểu nhầm queued là synced. **Evidence**: trạng thái fault được xác minh, nếu không có thì INCONCLUSIVE.

### 26.5. Các phương án kiểm thử không được làm

Không dùng ảnh/vị trí thật; không tắt TLS verification; không làm đầy đĩa của người dùng; không force-stop rồi báo “đã kiểm LMK”; không giả callback OS luôn xảy ra. Nếu muốn kiểm actual low-storage/thermal, chỉ dùng thiết bị lab/fixture có kiểm soát, có cleanup và sự cho phép tương ứng.

## 27. Đáp án và hướng giải C1–C18

### 27.1. Bảng lời giải

| Ca | Kết luận | Bằng chứng cần kiểm |
|---|---|---|
| **C1** | Không mở camera; cho nhập tay/Photo Picker nếu phù hợp. **Không xóa `DRAFT-101`**. | OS denied hoặc fake gateway trả denied được gắn nhãn đúng; DB unchanged. |
| **C2** | Cold start recheck camera permission và load draft đã commit; không cần/được đòi callback revoke trước kill. | Permission sau restart, DB checksum và không tự mở camera. |
| **C3** | Limited chỉ cho một asset qua PhotoKit; không quét toàn thư viện, dùng system picker/limited selector để user thêm ảnh. | Allowed assets và không truy vấn denied items. |
| **C4** | In-app inbox vẫn hoạt động, permission notifications không là quyền xem dữ liệu. | Backend inbox fetch được khi auth; không có forced permission prompt. |
| **C5** | `Queued`, server count **0**, UI “Đã lưu trên thiết bị, chờ kết nối”. | DB/outbox persisted, không có request. |
| **C6** | Network path không chứng minh API reachable; DNS failure là transport error tạm, retry bounded/backoff. | DNS failure được tạo thật/fake đúng tầng, không ẩn TLS/auth. |
| **C7** | Server count cuối **1**, client retry **chính `SYNC-301`** hoặc query server status. | Commit audit, retry key, một record, outbox cuối Synced. |
| **C8** | Không retry tại `t=1s`; earliest eligibility `t≥60s` theo fixture. | Fake clock/attempt count, không busy-loop. |
| **C9** | Refresh token tối đa theo policy (ví dụ 1 lần); 403 sau đó là denied, **không retry như network**. | Request/refresh counts; không leak data. |
| **C10** | Claim/serialize outbox operation + backend idempotency; một server record. | Hai callbacks không tạo hai keys/records. |
| **C11** | 6 MiB nhỏ hơn ảnh 8 MiB **chưa overhead**, nên fail preflight/khuyên giải phóng chỗ; draft cũ nguyên. | Available capacity fixture, no partial write/DB change. |
| **C12** | Staging mới chỉ có 1 MiB → invalid; xóa/dọn trong recovery; **không attach**, không queue upload ảnh đó. | File partial/DB/file link/checksum. |
| **C13** | Có thể có orphan staged/durable file; DB rollback giữ draft cũ, recovery scanner dọn/khôi phục theo policy. | DB không chứa broken reference; file cleanup an toàn. |
| **C14** | File và DB đã commit trước kill → restore một attachment và một outbox operation; **không tạo lại**. | DB rows, hash, outbox key và UI sau restart. |
| **C15** | File inaccessible vì Data Protection khi locked, **không phải disk full**; chờ unlock/điều kiện hợp lệ. | File protection class, device lock state, retry decision. |
| **C16** | Hoãn/giảm xử lý ảnh nặng theo policy, vẫn giữ input/draft đã commit, không busy-loop nền. | Fake ResourceMonitor hoặc device thermal state, queue retained. |
| **C17** | Không ghi response A vào UI/DB của B, không dùng token B để retry mutation A. | Owner/generation guard, server A record, B zero leaked data. |
| **C18** | **131,072 giây ≈ 2 phút 11,072 giây** lý tưởng; timeout 30s không đủ cho one-shot 8 MiB. | Đúng units, actual shaping, bytes and timing. |

### 27.2. C7: ACK thất lạc khác server chưa làm

~~~mermaid
sequenceDiagram
    participant C as Client A
    participant S as Sandbox server
    C->>S: POST DRAFT-101, key SYNC-301
    S->>S: Commit record R-101
    S--xC: Response dropped after commit
    C->>C: Keep SYNC-301 Queued, not Synced
    C->>S: Retry POST same key SYNC-301
    S-->>C: Existing R-101
    C->>C: Mark Synced
~~~

Tại thời điểm timeout lần đầu, client **không biết server đã commit hay chưa**; test có sandbox evidence nên người kiểm thử biết. Ứng dụng không được phát sinh key `SYNC-302` cho cùng mutation chỉ vì timeout. Backend phải enforce idempotency atomically (cùng owner/scope/payload contract), không dựa vào client tự tránh gửi hai lần.

### 27.3. C8: Retry-After theo fake clock

~~~text
Test clock t = 0s:
  server -> HTTP 429; Retry-After: 60
  outbox -> Queued(nextEligibleAt=60s)

t = 1s:
  expected attempt count unchanged

t = 59.999s:
  expected attempt count unchanged

t >= 60s:
  retry becomes eligible, subject to other constraints
~~~

`Eligible` không có nghĩa WorkManager/BGTask chắc chắn chạy chính xác lúc 60.000s; OS scheduling, network và battery có thể trì hoãn. Test domain bằng virtual clock, kiểm device rằng job **không busy-loop**. Với `Retry-After` dạng HTTP-date, parsing/corrected server time phải được test riêng.

### 27.4. C11/C12/C13/C14: điểm commit quyết định kết quả

| Ca | File có thể tồn tại? | DB attachment đã commit? | UI nên hiện |
|---|---|---|---|
| C11, capacity chỉ 6 MiB | Không tạo mới theo preflight. | Chưa. | “Không đủ chỗ lưu ảnh; nháp cũ vẫn an toàn.” |
| C12, fail sau 1 MiB | Có staging partial cần cleanup. | Chưa. | “Không lưu được ảnh; bạn có thể thử lại.” |
| C13, file durable nhưng DB fail | Có orphan file cần recovery scanner. | Chưa. | “Chưa gắn ảnh thành công; nháp vẫn còn.” |
| C14, file+DB committed | File hợp lệ. | **Đã**. | Sau restart hiện một ảnh đã attach, không tạo duplicate. |

**Cẩn thận:** một tệp đã tồn tại không chứng minh DB đã commit; một DB row tạm chưa commit không chứng minh ảnh đã attach. Cần đọc cả file state, DB transactional state và checksum.

### 27.5. C17: account guard sau callback

~~~text
t0 A begins SYNC-301; pendingOperation.owner=A, generation=5.
t1 A logs out; generation invalidated.
t2 B logs in; session owner=B, generation=6.
t3 HTTP response for SYNC-301 owned by A arrives.

Expected:
  - Server may have completed A operation.
  - Client must NOT show DRAFT-101 to B.
  - Client must NOT retry A mutation with B token.
  - A's durable outbox may reconcile after authorized A login.
~~~

Một callback đến muộn có thể hợp lệ về network nhưng **không còn hợp lệ về UI/session**. Test cần kiểm hai lớp: side effect ở server A đúng scope và app không làm rò nội dung sang B.

### 27.6. C18: phép tính chi tiết, không nhầm bit và byte

\[
\begin{aligned}
S&=8\times1\,048\,576
=8\,388\,608\ \mathrm{bytes},\\
B&=S\times8
=67\,108\,864\ \mathrm{bits},\\
R&=512\times1\,000=512\,000\ \mathrm{bits/s},\\
T_{\mathrm{ideal}}&=\frac{67\,108\,864}{512\,000}
=\boxed{131.072\ \mathrm{seconds}}.
\end{aligned}
\]

Đây là **131 giây và 72 ms**, tức **2 phút 11,072 giây** (dấu phẩy là ký hiệu thập phân tiếng Việt). Timeout **30 giây** sẽ hết trước khi tải đủ 8 MiB với thông lượng liên tục lý tưởng; để tránh fail giả cần chia chunk/resume hoặc điều chỉnh timeout/test fixture, và ghi rõ overhead, server latency. Không kết luận “mạng thực tế chắc đạt 512 kbit/s” từ config tên profile; xác minh shaping.

### 27.7. C1/C2/C3/C4: quyền hạn và fallback

Permission denied không phải lỗi khiến mất dữ liệu; app có thể nhập ghi chú bằng tay, dùng picker chọn ảnh theo contract hoặc cho phép xem inbox mà không cần OS notifications. Cần **phân biệt quyền dữ liệu hệ thống với quyền truy cập report trên backend**: một người được Camera permission vẫn không được đọc `DRAFT-101` của account A nếu đang login B.

### 27.8. C16: tài nguyên có thể giảm chất lượng UX nhưng không phá logic

Một app có thể trì hoãn OCR/nén nhiều ảnh khi thermal serious và Low Power Mode, hiển thị lời nhắc, vẫn cho user lưu draft/tác vụ cần thiết tùy policy. **Không** xóa hàng chờ hay busy retry để “hoàn tất trước khi máy nóng hơn”. Ở device test, đo thermal signal/scheduling; ở unit, fake state rồi kiểm quyết định. Nếu user yêu cầu export gấp, product policy có thể chọn path khác với cảnh báo rõ, không hardcode một hành vi cho mọi app.

### 27.9. Mẫu kết quả nộp

~~~csv
case_code,platform,condition,expected_outcome,time_kind,value_ms
C1,android,camera_denied,manual_fallback,simulated_elapsed,180
C7,android,ack_lost,one_server_record,simulated_elapsed,970
C12,ios,write_fail_1mib,no_attachment,simulated_elapsed,65
C17,android,account_switched,late_result_discarded,simulated_elapsed,22
C18,ios,slow_upstream,ideal_time_only,theoretical_estimate,131072
~~~

Đây chỉ là **log giả lập minh họa**; không tạo log có ảnh gốc, access tokens, account identifiers thật hoặc vị trí. Giá trị C18 được ghi rõ là **ước lượng lý thuyết**, không phải thời gian mạng đo được; production test report phải tách `estimated_ms` với `measured_ms`.

## 28. Test harness: làm cho lỗi lặp lại được

### 28.1. Một domain model chung

~~~kotlin
sealed interface PermissionOutcome {
    data object Allowed : PermissionOutcome
    data object Denied : PermissionOutcome
    data object Limited : PermissionOutcome
    data object Revoked : PermissionOutcome
}

sealed interface ConnectionOutcome {
    data object Available : ConnectionOutcome
    data object Offline : ConnectionOutcome
    data object DnsFailure : ConnectionOutcome
    data object Timeout : ConnectionOutcome
    data object AckLostAfterCommit : ConnectionOutcome
    data class RateLimited(val retryAfterMs: Long) : ConnectionOutcome
}

sealed interface WriteOutcome {
    data object Success : WriteOutcome
    data class FailedAfterBytes(val bytes: Long) : WriteOutcome
    data object CommitFailed : WriteOutcome
}

data class TestEnvironment(
    val permission: PermissionOutcome,
    val connection: ConnectionOutcome,
    val write: WriteOutcome,
    val accountId: String,
    val generation: Long
)
~~~

Đây là **test-domain abstraction** chứ không phải các enum OS. Ví dụ iOS limited Photos khác Android one-time Camera; adapter phải giữ ngữ nghĩa riêng trước khi map vào domain. Không gửi các enum này từ untrusted client sang backend để quyết định quyền thật.

### 28.2. Pure reducer cho thao tác có permission

~~~kotlin
enum class AttachmentDecision {
    REQUEST_PERMISSION,
    OPEN_PICKER,
    ATTEMPT_WRITE,
    SHOW_FALLBACK,
    DISCARD_STALE_RESULT
}

fun decideAttach(
    environment: TestEnvironment,
    operationOwner: String,
    operationGeneration: Long
): AttachmentDecision {
    if (environment.accountId != operationOwner ||
        environment.generation != operationGeneration
    ) return AttachmentDecision.DISCARD_STALE_RESULT

    return when (environment.permission) {
        PermissionOutcome.Allowed ->
            AttachmentDecision.ATTEMPT_WRITE
        PermissionOutcome.Limited ->
            AttachmentDecision.OPEN_PICKER
        PermissionOutcome.Denied,
        PermissionOutcome.Revoked ->
            AttachmentDecision.SHOW_FALLBACK
    }
}
~~~

Mã này cố ý không dùng `ConnectionOutcome` vì thao tác **lưu local** không cần Internet. Một unit test phát hiện nếu app lại chặn chụp/lưu nháp chỉ vì offline có thể cứu UX. Trong production, loại permission phải được map đúng với feature: app đang muốn Camera có thể không chuyển `Limited` sang picker ảnh nếu user intent khác.

### 28.3. Unit test owner và permission

~~~kotlin
val base = TestEnvironment(
    permission = PermissionOutcome.Allowed,
    connection = ConnectionOutcome.Offline,
    write = WriteOutcome.Success,
    accountId = "A",
    generation = 7
)

check(
    decideAttach(base, "A", 7) ==
        AttachmentDecision.ATTEMPT_WRITE
)
check(
    decideAttach(
        base.copy(permission = PermissionOutcome.Denied),
        "A",
        7
    ) == AttachmentDecision.SHOW_FALLBACK
)
check(
    decideAttach(
        base.copy(accountId = "B", generation = 8),
        "A",
        7
    ) == AttachmentDecision.DISCARD_STALE_RESULT
)
~~~

Các `check` chỉ chứng minh **logic pure function**, không chứng minh OS popup, file write, backend ACL hoặc app lifecycle thực. Dùng repository/adapter integration tests và device tests bổ sung.

### 28.4. Fake clock cho HTTP 429

~~~kotlin
class TestClock(
    var elapsedMs: Long = 0L
) {
    fun advanceBy(deltaMs: Long) {
        require(deltaMs >= 0)
        elapsedMs += deltaMs
    }
}

class RateLimitGate(
    private val clock: TestClock
) {
    private var nextEligibleMs: Long = 0L

    fun onRateLimited(retryAfterMs: Long) {
        require(retryAfterMs >= 0)
        nextEligibleMs = clock.elapsedMs + retryAfterMs
    }

    fun mayAttempt(): Boolean =
        clock.elapsedMs >= nextEligibleMs
}

val testClock = TestClock()
val gate = RateLimitGate(testClock)
gate.onRateLimited(60_000)
check(!gate.mayAttempt())
testClock.advanceBy(59_999)
check(!gate.mayAttempt())
testClock.advanceBy(1)
check(gate.mayAttempt())
~~~

Production cần dùng monotonic elapsed time cho local delay và lưu lịch retry bền hợp lý qua restart; `HTTP-date Retry-After` phải được parse theo wall-clock có clock skew handling, không coi mọi header là số giây. `TestClock` không xử lý overflow, persisted scheduling hoặc worker constraints; mục tiêu chỉ chứng minh **không retry sớm**.

### 28.5. Fake server có idempotency

~~~typescript
type UploadedRecord = {
  owner: string;
  idempotencyKey: string;
  serverId: string;
};

class InMemoryIdempotentServer {
  private records = new Map<string, UploadedRecord>();

  commit(owner: string, key: string): UploadedRecord {
    const lookupKey = owner + ":" + key;
    const existing = this.records.get(lookupKey);
    if (existing !== undefined) return existing;

    const created: UploadedRecord = {
      owner,
      idempotencyKey: key,
      serverId: "R-" + (this.records.size + 1)
    };
    this.records.set(lookupKey, created);
    return created;
  }

  count(): number {
    return this.records.size;
  }
}

const server = new InMemoryIdempotentServer();
const first = server.commit("A", "SYNC-301");
// Fake network drops first response AFTER commit.
const retry = server.commit("A", "SYNC-301");
if (first.serverId !== retry.serverId ||
    server.count() !== 1) {
  throw new Error("Expected exactly one sandbox record");
}
~~~

**Cảnh báo:** ví dụ chỉ minh họa duplicate request **tuần tự**, không phải backend đã chống **hai request đồng thời**. Trong production, DB unique constraint/transaction, account scope, payload fingerprint và response replay cần thực hiện atomically; test phải tạo race song song/duplicate network callbacks. Không dùng `owner` chỉ do client gửi mà chưa được xác thực.

### 28.6. Swift test logic và expected OS behavior

~~~swift
import XCTest

enum SimulatedResourceState {
    case normal
    case thermalSerious
    case lowPower
}

func shouldDeferBulkCompression(
    _ state: SimulatedResourceState
) -> Bool {
    switch state {
    case .normal: return false
    case .thermalSerious, .lowPower: return true
    }
}

final class ResourcePolicyTests: XCTestCase {
    func testSeriousThermalDefersOptionalWork() {
        XCTAssertTrue(
            shouldDeferBulkCompression(.thermalSerious)
        )
    }

    func testNormalAllowsWork() {
        XCTAssertFalse(
            shouldDeferBulkCompression(.normal)
        )
    }
}
~~~

Unit test này không làm iPhone thật nóng hoặc bật Low Power Mode. Khi cần report “đã kiểm thermal thực”, phải có evidence `ProcessInfo.thermalState` và đo workload trên test device; đừng báo PASS thermal chỉ từ enum giả.

### 28.7. Các dependency không nên fake quá mức

Một test dùng fake permission, fake network, fake storage và fake process lifecycle cùng lúc có thể **PASS mà không chạm bất kỳ API nền tảng**. Dùng fake để chứng minh domain policy; sau đó có **contract tests** để chứng minh fake đúng schema/error classification, và **device smoke tests** cho adapter. Đừng tuyên bố toàn hệ thống “verified on iOS” khi chỉ chạy Swift pure unit tests.

## 29. Những anti-pattern trong kiểm thử điều kiện bất lợi

| Anti-pattern | Hậu quả | Cách kiểm/thay thế |
|---|---|---|
| Chỉ test happy path trên Wi-Fi mạnh. | Không biết offline/latency/timeouts. | Fault-injection matrix, device shaping. |
| Thấy toast “offline” nên nói đã kiểm mạng bị tắt. | Chỉ test UI state giả. | Xác minh OS path/transport failure. |
| Dùng trạng thái `isOnline=true` làm chứng minh API tới được. | DNS/TLS/503 bị bỏ sót. | API contract/reachability check riêng. |
| HTTP 401/403 được retry như timeout. | Vòng lặp auth, lộ data hoặc spam server. | Retry classification. |
| Server commit rồi ACK mất, retry với key mới. | Duplicate report. | Stable idempotency key. |
| Mất mạng lúc upload, ngay lập tức mark Synced. | Data chưa được server nhận. | Chỉ Synced sau ACK/reconciliation. |
| Sleep 30s trong mọi async test. | CI flaky/chậm, chưa chắc condition được đạt. | Fake time, await state, idling resources. |
| Network Link Conditioner không được bật nhưng báo “slow network passed”. | False-positive test. | Ghi profile và xác nhận shaping. |
| Android emulator profile “EDGE” được coi giống cell tower thật. | Bỏ qua radio/handover/battery. | Real-device/network-lab coverage. |
| HTTP proxy được dùng để tắt TLS checks trong release build. | Security regression. | Test-only proxy, certificate validation preserved. |
| Hết cache quota được nói là full disk. | User phải xóa dữ liệu không cần. | Tách quota/device capacity. |
| File.freeSpace > file size nên không catch write error. | Partial/corrupt data. | Fault inject mid-write/flush/commit. |
| Tự làm đầy phân vùng điện thoại cá nhân. | Có thể làm hỏng dữ liệu/OS. | Emulator hoặc isolated volume. |
| Ghi ảnh vào temp dir làm source duy nhất cho outbox. | OS xóa trước sync. | Durable app storage + staged commit. |
| Đẩy file lên server trước local commit hoàn tất. | Server nhận dữ liệu chưa nhất quán. | Commit ordering và checksum. |
| DB update rồi file write fail nhưng UI vẫn Attached. | Broken reference. | Transaction/recovery scanner. |
| Chỉ kiểm file size, không checksum. | Hỏng nội dung cùng size không bị phát hiện. | Hash fixture trước/sau. |
| Cleanup xóa toàn bộ `.partial` files không check owner. | Có thể xóa nhầm file khác. | Operation ID, age, owner và cleanup policy. |
| Bắt `SecurityException` rồi gọi nó là disk full. | Che lỗi permission. | Error taxonomy. |
| Coi iOS limited Photos là full library. | Access denied/privacy leak. | Selected assets only. |
| Dùng Android `GrantPermissionRule` trong test denied. | Permission đã bị grant. | Separate runs/OS state reset. |
| Dùng XCTest interruption monitor cho permission dialog expected. | Test không assert dialog đúng. | Chủ động assert expected alert/Settings. |
| App lưu cached `permissionGranted=true` vĩnh viễn. | Đọc dữ liệu đã revoked. | Recheck OS status at use. |
| Đòi `onTrimMemory` critical callback trên Android 14+. | Test sai phiên bản OS. | Version-aware memory tests. |
| Dùng `am force-stop` rồi kết luận đã test low-memory kill. | Force-stop khác LMK, jobs có behavior khác. | Ghi đúng loại termination, test separately. |
| Chỉ lưu draft khi `applicationWillTerminate`. | OS có thể kill không callback. | Durable saves during work. |
| Process kill test chỉ tạo lại Activity. | Không mất heap/singletons. | True process restoration test. |
| Memory warning khiến app xóa draft chưa sync. | Mất dữ liệu để giải phóng RAM. | Chỉ evict cache tái tạo. |
| Image 8 MiB được coi chỉ dùng 8 MiB RAM. | Decoded bitmap có thể lớn hơn nhiều. | Measure peak allocations. |
| Dùng simulator thermal fake làm chứng cứ pin thật. | Không phản ánh thiết bị. | Unit policy + real device telemetry. |
| Luôn ép background job chạy đúng giây. | OS có quyền trì hoãn. | Test durable eligibility/eventual recovery. |
| 5xx là lỗi quyền người dùng. | UX sai, không retry đúng. | Status mapping 5xx vs 4xx. |
| Khi account B login, apply callback A. | Rò dữ liệu giữa tài khoản. | Owner/generation guard. |
| Dùng test account thật hoặc ảnh khách hàng. | PII vào logs/screenshot/heap dump. | Synthetic fixtures + retention. |
| Báo PASS dù không chứng minh fault đã xảy ra. | Chỉ số QA vô nghĩa. | INCONCLUSIVE + rerun setup. |

## 30. Checklist lập test plan và chốt phát hành

### 30.1. Test design

- [ ] Có business invariants: dữ liệu đã commit không mất, không upload duplicate, không leak A/B.
- [ ] Mỗi test có setup, fault trigger, action, oracle, evidence, cleanup.
- [ ] Phân biệt `PASS, FAIL, INCONCLUSIVE, NOT_RUN`; không biến setup failure thành PASS.
- [ ] Có quyết định test ở unit/component/API, OS instrumentation hay real device.
- [ ] Các mã test độc lập, reset fixtures và network/permission conditions.
- [ ] Có danh sách OS versions, target SDK, deployment target và thiết bị mục tiêu.
- [ ] Có synthetic accounts/contacts/photos/locations; không dùng dữ liệu người dùng thật.
- [ ] Có test build riêng cho injection và không bật debug bypass trong release.
- [ ] Có ngưỡng SLO/timeout theo băng thông, payload, thiết bị class, không hardcode vô lý.
- [ ] Có risk-based high-priority sequences và pairwise coverage hợp lý.

### 30.2. Permission Android

- [ ] Fresh permission state trước test prompt, không chỉ dùng cached app flag.
- [ ] Camera/microphone/location denied, one-time, revoked và restricted được xử lý.
- [ ] Android auto-reset permissions sau thời gian không dùng có fallback test.
- [ ] Android 13+ `POST_NOTIFICATIONS` denied không khóa dữ liệu in-app.
- [ ] Photo Picker/selected-media flows không đòi broad permission vô lý.
- [ ] Test denied không dùng `GrantPermissionRule` trong cùng instrumentation đã grant.
- [ ] Test process có thể chết sau one-time revoke; khôi phục từ durable store.
- [ ] Android `shouldShowRequestPermissionRationale` và Settings route được kiểm version-aware.
- [ ] Prompt chỉ xuất hiện khi user kích hoạt feature cần, không lặp vô hạn.
- [ ] Không sử dụng scoped URI sau grant bị thu hồi.

### 30.3. Permission iOS

- [ ] Info.plist usage descriptions tồn tại/chính xác cho quyền app thực xin.
- [ ] `notDetermined`, `denied`, `restricted` và limited scope được kiểm đúng framework.
- [ ] PhotoKit limited/PhotosPicker không bị nhầm full library access.
- [ ] Location When In Use và accuracy được xử lý đúng; không suy precise GPS.
- [ ] Notification provisional/denied không ảnh hưởng in-app reports.
- [ ] Expected OS alerts được UI test assert trực tiếp, không chỉ interruption monitor.
- [ ] Settings permission change được recheck khi app active lại.
- [ ] iPad multi-scene/callback sau logout không lẫn account data.
- [ ] Camera/microphone/file-protected data không được dùng ngoài access scope.
- [ ] Không xóa bản nháp chỉ vì user không cấp quyền mới.

### 30.4. Network/retry

- [ ] Có tests no path, DNS failure, TLS fail, HTTP 401/403/409/429/5xx.
- [ ] Có trường hợp “connected nhưng API unreachable”, không tin reachability flag.
- [ ] Có slow network, packet loss/timeout/handover theo profile được xác minh.
- [ ] Có server commit rồi lost ACK, retry **cùng idempotency key**.
- [ ] Server unique constraint/atomic idempotency được kiểm với concurrent requests.
- [ ] Không mark Synced trước verified server ACK/existing record.
- [ ] Retry 429 tôn trọng Retry-After, 401 bounded refresh, 403 không retry mù.
- [ ] Có virtual clock cho retry backoff thay sleep cứng ở unit.
- [ ] Outbox persist qua process death, background restrictions và offline period.
- [ ] Các job song song không tạo nhiều mutations từ một outbox item.
- [ ] Có fallback khi backend API lỗi/maintenance; không xóa hàng đợi.
- [ ] TLS/certificate verification giữ nguyên trong production builds.

### 30.5. Storage/dung lượng

- [ ] Quota cloud khác free disk; UX và error codes khác nhau.
- [ ] Có tests capacity preflight nhỏ hơn ảnh + overhead.
- [ ] Có mid-write, flush, rename, DB commit, cleanup failure injection.
- [ ] Android `SQLiteFullException` và `IOException` được phân loại đúng.
- [ ] iOS `volumeAvailableCapacityForImportantUsage` là hint, vẫn catch write failures.
- [ ] File staging được xác thực checksum/size trước attach.
- [ ] DB transaction/ref và outbox không commit tham chiếu tệp hỏng.
- [ ] Có recovery scanner dọn orphan/tái nhận diện file sau crash.
- [ ] App không dùng cache/temp directory làm bản duy nhất của dữ liệu chưa sync.
- [ ] File protection/scoped URI missing khác disk full.
- [ ] Migration gần hết dung lượng được test trên bản DB cũ.
- [ ] Disk fill test chỉ chạy isolated emulator/test device với cleanup và hard cap.

### 30.6. RAM, background, pin và nhiệt

- [ ] Không dựa vào onTrimMemory/memory warning/termination callback để lưu draft.
- [ ] Android Activity recreation và process death được test riêng.
- [ ] Android API 34+ trim callback behavior được kiểm theo tài liệu phiên bản.
- [ ] Test force-stop được phân biệt với LMK và scheduled-work behavior.
- [ ] Có stress test bitmap decodes, scroll, rotation, navigation loops và heap leaks.
- [ ] iOS ProcessInfo thermal/Low Power Mode được xử lý bằng policy có test.
- [ ] Real-device metrics bổ sung fake thermal/memory tests.
- [ ] Background job không hứa chạy đúng giây; durable queue và eventual retry.
- [ ] iPad scenes/account session không dùng state global dễ lẫn.
- [ ] Có đo memory, ANR/hang/frame drops và CPU/energy khi phù hợp.

### 30.7. Bảo mật và evidence

- [ ] Backend verify account owner trong request và idempotency scope.
- [ ] A logout/B login không làm callback cũ cập nhật UI B.
- [ ] Không log body/ảnh, địa chỉ GPS, access token, cookie, full file URI, screenshot thật.
- [ ] Test artifacts/heap dumps có ACL/retention và được xóa an toàn sau QA.
- [ ] Mỗi báo cáo nêu rõ **fault simulated vs actual OS/device observed**.
- [ ] Có evidence before/after DB, file checksum, server count và OS condition khi cần.
- [ ] Không bỏ qua test INCONCLUSIVE chỉ để đạt tỷ lệ PASS.
- [ ] Regression suite chạy khi đổi target SDK/iOS deployment target, network stack, DB schema, photo picker hoặc background scheduler.
- [ ] Có thử ít nhất một thiết bị RAM thấp và một thiết bị thực ở phiên bản OS mục tiêu khi sản phẩm có thể.
- [ ] Đã rà các chính sách privacy/store hiện hành trước release.

## 31. Câu hỏi tự kiểm tra và đáp án

### 31.1. Câu hỏi

**Câu 1.** Vì sao kiểm thử ứng dụng “không crash” chưa đủ để chứng minh chịu được thiếu mạng hoặc thiếu dung lượng?

**Câu 2.** Một bài test thiếu điều kiện fault thật nên được đánh dấu PASS, FAIL hay INCONCLUSIVE?

**Câu 3.** Nêu ba bất biến quan trọng của `DRAFT-101`, `PHOTO-201` và `SYNC-301`.

**Câu 4.** Vì sao test permission denied bằng fake gateway khác kiểm thử permission bị từ chối trên OS thật?

**Câu 5.** Android one-time Camera permission bị user thu hồi có thể ảnh hưởng process thế nào?

**Câu 6.** Tại sao `GrantPermissionRule` không phù hợp cho test Android denied trong cùng instrumentation?

**Câu 7.** Trên iOS, `limited` PhotoKit khác full authorization ở điểm nào?

**Câu 8.** Trong XCUITest, khi OS permission dialog là phần **mong đợi** của flow, có nên chỉ dựa `addUIInterruptionMonitor` không?

**Câu 9.** Vì sao `NET_CAPABILITY_VALIDATED` hoặc `NWPathMonitor.status == .satisfied` chưa chứng minh backend reachable?

**Câu 10.** Phân biệt DNS failure, TLS failure và HTTP 403; trường hợp nào không nên retry như mạng lỗi tạm thời?

**Câu 11.** Một upload timeout có chứng minh server chưa commit record không?

**Câu 12.** Idempotency key cần ổn định trong vòng đời nào?

**Câu 13.** Với `HTTP 429 Retry-After: 60` ở t=0, tại t=1 giây có nên thử lại không?

**Câu 14.** Vì sao sleep 60 giây trong unit test không phải cách tốt nhất để kiểm retry logic?

**Câu 15.** Kết nối Wi-Fi đổi cellular giữa request có thể gây lỗi duplicate thế nào?

**Câu 16.** Phân biệt quota ứng dụng/cloud với dung lượng file system trên thiết bị.

**Câu 17.** 8 MiB bằng bao nhiêu bytes? Khác gì 8 MB theo hệ thập phân?

**Câu 18.** Vì sao `StorageManager.getAllocatableBytes` hoặc iOS available capacity không bảo đảm write thành công?

**Câu 19.** Khi fail sau 1 MiB của ảnh 8 MiB, có được đánh dấu attachment Attached không?

**Câu 20.** File durable nhưng DB transaction attach thất bại có nguy cơ gì khi app restart?

**Câu 21.** `Data.write(options: .atomic)` có tạo transaction chung với Core Data/SQLite không?

**Câu 22.** iOS protected file không đọc được lúc máy khóa có đồng nghĩa ổ đĩa đầy không?

**Câu 23.** Vì sao `ActivityScenario.recreate` không chứng minh app hồi phục sau process death?

**Câu 24.** Dùng `am force-stop` thay low-memory kill có thể tạo sai kết luận gì về WorkManager?

**Câu 25.** Trên Android 14+ có nên yêu cầu mọi legacy `onTrimMemory` level vẫn được gọi không?

**Câu 26.** Phân biệt giả lập thermal policy bằng enum với đo thermal serious trên iPhone thật.

**Câu 27.** Nếu A logout và B login trước ACK của A, client phải làm gì với response đó?

**Câu 28.** Ảnh 8 MiB qua upstream 512 kbit/s, không overhead, lý tưởng mất bao nhiêu thời gian?

**Câu 29.** Với 4 states permission × 5 mạng × 3 storage × 3 process, có bao nhiêu tổ hợp? Vì sao pairwise không đủ?

**Câu 30.** Nêu sáu loại bằng chứng/logging phù hợp để một ca test được coi là reproducible mà không lộ dữ liệu cá nhân.

### 31.2. Đáp án gợi ý

1. App có thể không crash nhưng mất draft, đánh dấu Synced khi server chưa nhận, gửi trùng hoặc treo UI/khóa chức năng trái mong đợi. Phải kiểm data integrity, security, recovery và UX.
2. **INCONCLUSIVE** nếu chưa xác minh được fault active. Chạy lại với setup/observability tốt hơn, không biến thành PASS.
3. Draft đã commit không mất; attachment chỉ Attached khi file+DB hợp lệ; một mutation `SYNC-301` tạo tối đa một server record và không lẫn account.
4. Fake test chứng minh logic fallback; OS test chứng minh dialog, permission flags, access revocation, process lifecycle và adapter hoạt động thật. Cần cả hai.
5. Android có thể kết thúc app process khi one-time permission bị thu hồi; app phải cold-start và kiểm quyền lại, không dựa callback chắc chắn.
6. Rule grant permission cho instrumentation và không revoke tùy ý trong cùng run; sẽ che denied flow. Dùng separate test state/runs.
7. Limited chỉ cho tập tài sản user chọn; không thể query toàn thư viện bằng cách coi partial access là full. System photo picker có thể là lựa chọn ít quyền.
8. Không. Khi alert **là expected step**, test nên chủ động assert và tương tác với nó. Interruption monitor chủ yếu xử lý alert **ngoài luồng** gây cản trở.
9. Chúng phản ánh network path/OS validation chứ không xác nhận riêng DNS/TLS/API auth/HTTP availability của backend.
10. DNS là phân giải host, TLS là bảo mật kết nối, HTTP 403 là server đã từ chối quyền. **403 không retry như lỗi mạng**; TLS certificate invalid cũng không được “sửa” bằng tắt validation.
11. Không. Server có thể commit trước khi response bị mất. Cần cùng idempotency key hoặc endpoint reconciliation.
12. Xuyên attempt/retry, process restart, network handover và tới khi mutation được xác nhận/kết thúc theo backend contract, với owner/scope cố định.
13. Không. Earliest eligible là t≥60 giây theo fixture, còn OS scheduling có thể chạy muộn hơn.
14. Sleep làm test chậm/flaky, phụ thuộc runner. Dùng virtual clock/test dispatcher để assert số attempts và thời điểm đủ điều kiện.
15. Hai callbacks/worker cùng upload một outbox record có thể tạo hai requests hoặc keys khác nhau. Cần local single-flight/claim và backend idempotency.
16. Cloud quota là chính sách/giới hạn backend; disk free là OS filesystem. Một cái hết không chứng minh cái kia hết, xử lý UI và recovery khác nhau.
17. 8 MiB = **8.388.608 bytes**; 8 MB = **8.000.000 bytes**, chênh **388.608 bytes**.
18. File khác có thể dùng chỗ sau check, write/flush/DB có overhead/lỗi; preflight chỉ là admission hint, vẫn catch runtime I/O exceptions.
19. Không. Staging 1 MiB là partial/invalid, không link vào DB, giữ draft cũ, cleanup an toàn.
20. Có orphan file: file tồn tại nhưng DB không biết. Cần scanner/cleanup theo operation ID; không tạo broken reference hoặc tự thông báo Attached.
21. Không. Atomic file replace và DB transaction là hai cơ chế khác nhau, cần commit ordering/compensation/recovery.
22. Không. Data Protection/lock-state khiến file unavailable là lỗi permission/protection khác storage capacity.
23. Activity recreation có thể giữ process/singletons/heap. Process death mất heap và work in-memory; cần cold-start test với DB/outbox.
24. Force-stop có thể ngăn scheduled jobs chạy tới khi user mở app, khác LMK; dùng nhầm sẽ kết luận WorkManager mất khả năng recover hoặc đòi behavior sai.
25. Không. Android 14/API 34 thay đổi một số trim callbacks; test phải version-aware và không dựa callback để lưu dữ liệu quan trọng.
26. Enum fake chứng minh policy khi state serious, không làm thiết bị nóng hoặc đo CPU thực. Device test cần ghi `ProcessInfo.thermalState`/workload cùng điều kiện môi trường.
27. Kiểm account/generation trước UI/DB commit; discard stale result đối với B, không retry A bằng token B. Server A có thể đã commit và cần reconcile khi A đăng nhập hợp lệ.
28. `8×1.048.576×8/512.000` = **131,072 giây**, tức **2 phút 11,072 giây** trong điều kiện lý tưởng.
29. **180 tổ hợp**. Pairwise tĩnh không bắt được chuỗi “server commit → ACK lost → process death → retry” hoặc “A logout → B login → response A về”.
30. Ví dụ: test case code, build/OS/device class, fault injection method, confirmation fault active, event outcome/elapsed time, DB checksum/server record count, cleanup result. **Không** log raw image, tokens, GPS, người dùng thật.

## 32. Tài liệu chính thức và các giới hạn của ví dụ

### 32.1. Android: quyền, mạng, lưu trữ và tài nguyên

- [Android Developers — Request runtime permissions](https://developer.android.com/training/permissions/requesting): rationale, denial flags, one-time permission, auto-reset và tác động khi revoke.
- [Android Developers — App permissions best practices](https://developer.android.com/training/permissions/usage-notes): giảm quyền không cần, giải thích use case và quyền nhạy cảm.
- [Android Developers — Android Photo Picker](https://developer.android.com/training/data-storage/shared/photopicker): người dùng chọn ảnh riêng lẻ mà không cấp full media access.
- [Android Developers — GrantPermissionRule](https://developer.android.com/reference/androidx/test/rule/GrantPermissionRule): lưu ý permission được grant cho instrumentation, không tùy tiện revoke trong cùng run.
- [Android Developers — Test apps on Android](https://developer.android.com/training/testing): unit, instrumentation, UI và thiết bị.
- [Android Developers — Android Emulator command-line options](https://developer.android.com/studio/run/emulator-commandline): `-netdelay`, `-netspeed` và behavior theo emulator.
- [Android Developers — Emulator console commands](https://developer.android.com/studio/run/emulator-console): thay network speed/latency và power trạng thái trong test lab.
- [Android Developers — Monitor network connectivity](https://developer.android.com/develop/connectivity/network-ops/reading-network-state): `ConnectivityManager` và network capabilities.
- [Android Developers — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager): work constraints, retry và durable background scheduling.
- [Android Developers — App-specific storage](https://developer.android.com/training/data-storage/app-specific): internal/external app files, cache và file lifecycle.
- [Android Developers — Manage device storage](https://developer.android.com/training/data-storage/app-specific#manage-storage): `StorageManager` allocation/capacity guidance.
- [Android Developers — Manage your app's memory](https://developer.android.com/topic/performance/memory/manage-app-memory): memory callbacks, OS reclaim/LMK và API-level changes.
- [Android Developers — Memory usage and performance issues](https://developer.android.com/topic/performance/issues/memory-usage): profiler, bitmap/memory leak journeys.
- [Android Developers — App startup/process lifecycle](https://developer.android.com/guide/components/activities/process-lifecycle): process importance và lý do không dựa callback trước kill.
- [Android Developers — Android Vitals](https://developer.android.com/topic/performance/vitals): ANRs, crashes, low-memory observations.

### 32.2. Apple: permissions, mạng, lưu trữ và resource conditions

- [Apple Developer — Testing a release build](https://developer.apple.com/documentation/xcode/testing-a-release-build): IPv4/IPv6, DNS64/NAT64, Network Link Conditioner và HTTP/network diagnostics.
- [Apple Developer — XCTest Handling UI Interruptions](https://developer.apple.com/documentation/xctest/handling-ui-interruptions): phân biệt expected OS dialog với unrelated UI interruption.
- [Apple Developer — XCTest](https://developer.apple.com/documentation/xctest): unit/UI tests và test runner patterns.
- [Apple Developer — Network framework](https://developer.apple.com/documentation/network): `NWPathMonitor`/network path signals và network stack.
- [Apple Developer — URLSession](https://developer.apple.com/documentation/foundation/urlsession): URLSession requests, responses và background transfers.
- [Apple Developer — Checking Volume Storage Capacity](https://developer.apple.com/documentation/foundation/checking-volume-storage-capacity): available capacity cho important/opportunistic usage.
- [Apple Developer — volumeAvailableCapacityForImportantUsage](https://developer.apple.com/documentation/foundation/urlresourcevalues/volumeavailablecapacityforimportantusage): lấy capacity theo volume, không thay kiểm write success.
- [Apple Developer — ProcessInfo](https://developer.apple.com/documentation/foundation/processinfo): `thermalState` và `isLowPowerModeEnabled`.
- [Apple Developer — ThermalState](https://developer.apple.com/documentation/foundation/processinfo/thermalstate-swift.enum): `nominal`, `fair`, `serious`, `critical`.
- [Apple Developer — thermalStateDidChangeNotification](https://developer.apple.com/documentation/foundation/processinfo/thermalstatedidchangenotification): thermal change signal/lifecycle.
- [Apple Developer — BackgroundTasks](https://developer.apple.com/documentation/backgroundtasks): scheduling/expiration behavior của tác vụ nền.
- [Apple Developer — Instruments](https://developer.apple.com/documentation/xcode/instruments): memory, time, leaks, energy và hangs.
- [Apple Developer — MetricKit](https://developer.apple.com/documentation/metrickit): metrics và diagnostic reports trên ứng dụng.
- [Apple Developer — PhotosUI](https://developer.apple.com/documentation/photosui): Photos Picker, selected asset access và quyền theo lựa chọn.

### 32.3. Kiểm thử dữ liệu và bảo mật

- [OWASP MASVS](https://mas.owasp.org/MASVS/): mobile storage, authentication, network security, privacy-related controls.
- [OWASP MASTG](https://mas.owasp.org/MASTG/): phương pháp kiểm thử mobile security và runtime/platform interactions.
- [Google Play — User Data policy](https://support.google.com/googleplay/android-developer/answer/10144311): xử lý dữ liệu nhạy cảm và test privacy implications.
- [Apple — App Review Guidelines](https://developer.apple.com/app-store/review/guidelines/): privacy, permission prompts và behavior sản phẩm.

### 32.4. Giới hạn áp dụng

1. **Đây là STEP 4 — kiến thức Markdown**. Chưa chạy Android instrumentation/XCUITest, chưa đo Network Link Conditioner, chưa làm đầy disk thiết bị thử, chưa chạy code Kotlin/Swift/TypeScript, chưa có báo cáo QA chuyên môn STEP 6.
2. Các code skeleton không có Gradle/Xcode project, imports/DI đầy đủ, OS permission manifest/Info.plist, database schema, URLSession/OkHttp mocks hoặc CI provisioning. Cần biên dịch/điều chỉnh phiên bản API cụ thể trước khi áp dụng.
3. Các IDs `A/B`, `DRAFT-101`, `PHOTO-201`, `SYNC-301`, thông số **8 MiB, 512 kbit/s, 400ms, 60s Retry-After, 30s timeout** chỉ là fixtures, **không** là giới hạn Android/iOS hay network SLA chung.
4. Android runtime permission flags, photo picker/selected-photo access, WorkManager scheduling, memory trim callbacks và process lifecycle phụ thuộc OS/target SDK/OEM. Apple iOS PhotoKit/Contacts limited, BackgroundTasks, thermal signals và app suspension phụ thuộc deployment target, device và cấu hình.
5. Fake adapters chứng minh domain decisions, **không** chứng minh các lỗi thực tế của TLS, DNS, OS memory kill hoặc disk full. Mỗi device-level claim cần test evidence rằng condition đã được kích hoạt.
6. Network Link Conditioner/emulator shaping là **mô phỏng**, không giống hoàn toàn radio/carrier/captive portal. Dùng máy thật/lab cho quyết định hiệu năng, latency, battery và resource throttling.
7. Lỗi ghi tệp có thể liên quan permissions/quota/file protection/SQLite và không chỉ hết chỗ. Dùng atomic/recovery design; **không làm đầy thiết bị cá nhân, sửa quyền root hoặc tắt bảo mật** để tạo lỗi.
8. Idempotency client-only không bảo đảm exactly once trên backend nếu server thiếu atomic uniqueness/transaction. Bài giả định sandbox API `SYNC-301` có idempotent mutation contract; sản phẩm thật phải kiểm chứng.
9. Lưu trữ dữ liệu offline, quyền riêng tư và retention của bản nháp phụ thuộc tính nhạy cảm, tài khoản/tenant, compliance và cam kết sản phẩm; không áp dụng thời hạn/logging policy giả định cho mọi app.
10. Khi thiếu fault evidence, phản hồi đúng là **INCONCLUSIVE**, không phải “tự tin PASS”. Lưu outcome/test setup để điều chỉnh môi trường rồi thử lại.

## 33. Tổng kết: một test tốt chứng minh cả lỗi đã xảy ra và ứng dụng đã xử lý đúng

### 33.1. Bảy quy tắc cần nhớ

1. **Quyền là state thay đổi:** denied/limited/one-time/revoked cần fallback; process có thể bị kill khi revoke, không dựa vào callback luôn đến.
2. **Đường mạng không là API thành công:** DNS, TLS, timeout, HTTP 401/403/409/429/5xx đòi phản ứng khác nhau.
3. **Mất ACK không là thất bại commit:** retry một mutation với cùng idempotency key và server reconciliation, không tạo duplicate.
4. **Còn dung lượng không là write guarantee:** giữa check và commit có thể hết chỗ; thử lỗi partial/flush/DB transaction/restart.
5. **Tài nguyên là biến số:** RAM, CPU, nhiệt, pin và scheduler có thể làm app bị suspend/kill mà không báo trước; persist draft/outbox sớm.
6. **Test fake khác test OS thực:** fake giúp lặp lại logic, device test xác minh platform adapter và giới hạn; cả hai đều cần evidence trung thực.
7. **Security/data integrity là oracle chính:** không xóa dữ liệu chưa sync, không lẫn A/B, không log PII và không báo Synced khi chỉ Queued.

### 33.2. Checklist quyết định PASS cuối cùng

~~~text
Before marking a test PASS:
  [ ] Fault condition was actually injected and observed.
  [ ] Action happened on the intended OS/build/account.
  [ ] UI result matches the documented state.
  [ ] DB/file state is consistent (and checksum when needed).
  [ ] Server mutation count is correct.
  [ ] No cross-account or permission-scope leak.
  [ ] Recovery/cleanup conditions are verified.
  [ ] Evidence is sanitized and retains only test fixtures.

If the injected condition was not observed:
  Result = INCONCLUSIVE, not PASS.
~~~

### 33.3. Mô hình bao phủ bốn nhóm điều kiện

~~~mermaid
flowchart TD
    FEATURE[Mobile feature: draft + photo + sync] --> PERM[Permission gateway]
    FEATURE --> NETWORK[Network gateway]
    FEATURE --> STORAGE[Storage and DB]
    FEATURE --> RESOURCE[Resource and lifecycle]
    PERM --> POLICY[Domain invariants and fallback]
    NETWORK --> POLICY
    STORAGE --> POLICY
    RESOURCE --> POLICY
    POLICY --> REPO[Durable draft/outbox]
    REPO --> BACKEND[Authenticated idempotent server]
    POLICY --> QA[Assertions + sanitized evidence]
    BACKEND --> QA
    REPO --> QA
~~~

**Kết luận:** kiểm thử quyền, mạng, dung lượng và giới hạn tài nguyên trong ứng dụng Android/iOS phải được thiết kế như những **tình huống có điểm gây lỗi, trạng thái được quan sát và kết quả có thể kiểm chứng**. Một ứng dụng có thể mất Camera permission, không đến được API dù Wi-Fi còn sóng, hết chỗ giữa lần ghi ảnh hoặc bị OS kết thúc trước callback; điều quan trọng là **bản nháp đã commit vẫn an toàn, hàng đợi có thể phục hồi, request không tạo dữ liệu trùng và quyền tài khoản không bị lẫn**. Kết hợp pure unit/fault-injection tests, Android instrumentation, XCTest, mạng lab và thiết bị thật, đồng thời phân biệt PASS với INCONCLUSIVE, sẽ giúp phát hiện những lỗi khó xuất hiện trên máy phát triển trước khi chúng làm người dùng mất dữ liệu hoặc mất niềm tin vào sản phẩm.
