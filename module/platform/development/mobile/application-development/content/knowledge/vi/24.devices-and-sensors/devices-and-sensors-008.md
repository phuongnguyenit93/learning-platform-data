# Quản lý tài nguyên phần cứng theo vòng đời màn hình

## 1. Vì sao tài nguyên phần cứng cần một vòng đời riêng?

Một kỹ thuật viên mở ứng dụng **Sổ tay kiểm tra thiết bị**, chuyển sang màn **Quét thiết bị**, dùng Bluetooth Low Energy (BLE) để tìm một cảm biến, mở camera để chụp số sê-ri, ghi một đoạn âm thanh và đính kèm vị trí. Sau đó người dùng chuyển sang màn danh sách, khóa điện thoại hoặc mở một ứng dụng khác. Nếu ứng dụng vẫn quét BLE, đọc cảm biến với tần suất cao, giữ camera mở hoặc tiếp tục ghi âm ngoài ý định người dùng, sản phẩm có thể:

- Tiêu hao pin, CPU, băng thông và bộ nhớ không cần thiết.
- Chiếm một tài nguyên ít khả năng chia sẻ như camera/microphone, khiến ứng dụng khác không dùng được.
- Giữ callback/stream vào màn hình đã biến mất, gây crash, dữ liệu sai hoặc rò rỉ bộ nhớ.
- Xử lý kết quả đến muộn của phiên cũ trên một màn hình hoặc tài khoản mới.
- Tiếp tục thu dữ liệu nhạy cảm khi người dùng tưởng đã dừng.
- Vi phạm giới hạn foreground/background hoặc chính sách quyền của Android/iOS.

Vì vậy, vấn đề không chỉ là “gọi `stop()` trong `onPause()`”. Ta cần xác định:

> **Ai sở hữu tài nguyên, điều kiện nào cho phép nó hoạt động, thời điểm nào phải ngừng, và ai có trách nhiệm cleanup kể cả khi request bất đồng bộ thất bại hoặc đến muộn?**

Bài thuộc chương **Thiết bị và cảm biến** của module **MOBILE_APPLICATION_DEVELOPMENT** — thiết kế, kiểm thử và phát hành ứng dụng Android/iOS với SDK gốc, vòng đời ứng dụng, quyền truy cập, lưu trữ ngoại tuyến và tác vụ nền, đồng thời đánh giá giải pháp đa nền tảng khi phù hợp. Trọng tâm là **thiết kế ranh giới sử dụng tài nguyên**, từ màn hình tới OS/framework và từ Android tới iOS, thay vì chỉ học từng API đọc cảm biến.

### 1.1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt vòng đời **Composition/UI**, **Navigation destination**, **Activity/Fragment/Scene**, **tiến trình** và **phiên phần cứng**.
2. Chọn **resource owner/scope** hợp lý cho camera, microphone, location updates, motion sensors, BLE scan/connection và NFC.
3. Thiết kế mô hình trạng thái `Idle → Acquiring → Active → Stopping → Released` cùng error/cancel/retry, đảm bảo `start`/`stop`/`close` an toàn khi gọi lặp.
4. Đặt điểm **thu nhận, tạm dừng, tiếp tục, giải phóng** theo lifecycle và ý định người dùng, không suy diễn từ một callback duy nhất.
5. Trên Android, kết hợp `LifecycleOwner`, CameraX, `SensorManager`, location APIs và lifecycle-aware coroutine/Flow; phân biệt `onStop` với `onDestroyView`.
6. Trên iOS, quản lý `AVCaptureSession`, `AVAudioSession`, `CMMotionManager`, `CLLocationManager`, CoreBluetooth với `scenePhase`, view/controller lifecycle và concurrency.
7. Chống callback đến muộn, double-start, double-release và resource leak khi điều hướng nhanh, xoay màn, đổi tài khoản hoặc OS thu hồi quyền.
8. Kiểm thử vòng đời và đo hiệu quả năng lượng/tài nguyên mà không ghi dữ liệu camera, âm thanh hay vị trí nhạy cảm vào log.

### 1.2. Tình huống minh họa

Ứng dụng có tài khoản thử `U-17`, hai màn chính và bốn tác vụ:

| Mã | Màn/tác vụ | Tài nguyên | Ý định người dùng |
|---|---|---|---|
| **SCAN** | Màn tìm thiết bị | BLE scan và callback discovery | Quét **chỉ khi màn quét đang hoạt động** và user bấm Bắt đầu quét. |
| **CAM** | Màn chụp chứng cứ | Camera preview/capture | Xem preview khi đang chụp; đóng camera khi rời màn. |
| **AUDIO** | Ghi chú âm thanh | Microphone/audio session/recorder | Chỉ ghi khi user nhấn Ghi âm, có nút Dừng rõ. |
| **LOC** | Gắn vị trí báo cáo | Location request/update | Chỉ cần **một vị trí phù hợp** sau khi user bấm Lấy vị trí. |

Ta còn dùng **MOTION** (gia tốc kế/gyroscope) để minh họa cách thu dữ liệu cảm biến theo thời gian. Các mã trên chỉ là nhãn bài học, không phải tên permission hay service của OS. Không có `SPECIAL_NOTE` hoặc `PRACTICE_CONTEXT` bổ sung trong đầu vào. Tên tài khoản và thiết bị đều là giả định, không phải dữ liệu thử nghiệm thật.

## 2. Một màn hình có nhiều vòng đời chồng lấn

Ứng dụng có thể hiển thị nhiều UI, nhưng phần cứng là tài nguyên vật lý và OS có quyền thu hồi/giới hạn nó.

| Vòng đời/phạm vi | Android | iOS/iPadOS | Điều quyết định đối với tài nguyên |
|---|---|---|---|
| **UI composition/view** | `@Composable` nằm trong composition; View của Fragment. | SwiftUI view identity/`body` hoặc `UIViewController.view`. | Render UI **không đồng nghĩa** tự động sở hữu camera/mic. |
| **Destination/screen** | `NavBackStackEntry`, `LifecycleOwner` của đích điều hướng. | Route/NavigationStack, màn UIKit. | Cho biết người dùng còn ở tính năng nào. |
| **Window/scene** | Activity/window, multiwindow lifecycle. | `UIScene`/`scenePhase`, nhiều cửa sổ iPad. | Một scene có thể active trong khi scene khác inactive. |
| **App/process** | Application/process lifecycle, OS có thể kill. | Process/app state, OS suspend/terminate. | Không bảo đảm callback cleanup chạy khi process chết. |
| **Hardware operation** | CameraX use case, `SensorEventListener`, GATT, recorder, location updates. | `AVCaptureSession`, CMMotion updates, CBCentralManager, CLLocationManager. | Phải có owner, điều kiện chạy, stop và release độc lập. |
| **Business operation** | Chụp ảnh thành công, lưu file, đồng bộ. | Tương tự. | Có thể kéo dài **sau khi phần cứng đã release** nếu đang lưu/upload file. |

**Vòng đời giao diện không thay thế vòng đời nghiệp vụ.** Ví dụ user chụp ảnh xong, camera có thể được đóng ngay, còn tác vụ nén/lưu ảnh vẫn tiếp tục theo repository/worker hợp lệ. Ngược lại, việc màn vẫn render không có nghĩa user vẫn đang yêu cầu microphone thu âm.

### 2.1. Android: Activity lifecycle khác Fragment view lifecycle

- `Activity.onStart()/onStop()` phản ánh trạng thái hiển thị tương đối của Activity; `onResume()/onPause()` gần với khả năng tương tác, nhưng cần xét multiwindow và phiên bản OS.
- Fragment có **Fragment lifecycle** và **view lifecycle** riêng. Khi `onDestroyView()`, view binding/camera preview gắn view phải được dọn dù Fragment instance có thể tồn tại.
- Navigation Compose cấp lifecycle cho **NavBackStackEntry**; một destination có thể ở back stack nhưng không phải nội dung đang tương tác. Nếu resource thuộc destination, dùng owner của destination thay vì owner Activity rộng hơn.
- `ViewModel` giữ business/UI state qua nhiều configuration changes, **không nên giữ reference tới Activity/View/PreviewView lâu dài**. Nếu resource session thực sự cần sống qua config change, phải có chiến lược rebinding owner/output hợp lệ.

### 2.2. iOS: SwiftUI view xuất hiện không đồng nghĩa scene active

- `View.body` có thể được đánh giá lại nhiều lần; không start `AVCaptureSession` trực tiếp trong `body`.
- `.onAppear`/`.onDisappear` là tín hiệu về sự hiện diện view, **không tự chứng minh ứng dụng đang foreground/được phép thu dữ liệu**.
- `@Environment(\.scenePhase)` cung cấp `.active`/`.inactive`/`.background` theo scene; scene bị inactive vì system interruption dù view có thể còn.
- UIKit cung cấp `viewWillAppear`/`viewDidDisappear` cùng scene lifecycle; nên kết hợp khi chọn owner.
- iPadOS có nhiều window scenes: cửa sổ A đang quét có thể không còn active trong khi B vẫn hoạt động. Không dùng một Boolean global `isScreenVisible` cho mọi scene.

### 2.3. Process death không có lời hứa gọi cleanup cuối cùng

Android/iOS đều có thể terminate process mà không thực thi mọi callback mong đợi của màn hình. Không dựa vào `onDestroy()`/`deinit` như cơ chế duy nhất đảm bảo business completion, lưu file hay đóng session trên server. OS sẽ thu hồi các handle/tài nguyên của process theo cơ chế nền tảng, nhưng **app vẫn phải xử lý interrupted operations và trạng thái dữ liệu chưa commit khi khởi động lại**.

## 3. Chọn scope theo thời gian thật sự cần dùng

Một sai lầm phổ biến là “đưa mọi thứ vào singleton để tránh tạo lại” hoặc “đưa mọi thứ vào ViewModel để sống qua rotation”. Cần dựa trên **mục tiêu sử dụng**:

| Tài nguyên | Scope mặc định nên cân nhắc | Khi màn mất active/ý định chấm dứt | Lưu ý |
|---|---|---|---|
| **Camera preview** | Destination đang chụp + lifecycle owner. | Unbind/stop session, giải phóng surface. | CameraX có lifecycle binding; camera gần như độc quyền theo thiết bị/cấu hình. |
| **Chụp ảnh một lần** | User capture command có owner. | Hủy request nếu phù hợp, reconcile file nếu capture đã hoàn thành. | “Stop preview” khác “ảnh đã lưu”. |
| **Microphone ghi âm** | Explicit recording session. | Stop/release khi user dừng, policy yêu cầu hoặc quyền bị thu hồi. | Nếu sản phẩm cho background recording, phải có thiết kế riêng. |
| **Gia tốc kế/gyro** | Màn đo live hoặc feature session. | `unregisterListener` / `stop...Updates` khi không cần. | Sampling nhanh làm tốn pin/CPU, callbacks vẫn tiếp tục nếu quên stop. |
| **Lấy vị trí một lần** | Một command khi user chọn. | Trả kết quả/timeout → remove updates hoặc kết thúc request. | Không dùng continuous tracking chỉ để lấy một tọa độ. |
| **Location tracking liên tục** | Explicit trip/mission session, đôi khi foreground service/background mode. | Stop theo ý định hoặc policy, không chỉ theo UI. | Cần quyền, OS policy và disclosure riêng. |
| **BLE scan** | Màn discovery hoặc scan session có hạn mức. | Stop scan khi kết thúc/ra khỏi scope. | Scan liên tục có thể bị hạn chế và tốn pin. |
| **BLE GATT connection** | Một device-use session có owner xác định. | Disconnect/close khi không cần, tránh reconnect tự động vô hạn. | Có thể có lý do duy trì kết nối qua nhiều màn. |
| **NFC đọc thẻ** | Foreground interaction/reader session. | Disable reader session khi màn không còn tương tác. | Android và iOS NFC khác API, entitlement/UX. |

**Scope nhỏ nhất đáp ứng nhu cầu** giúp giảm rò rỉ, nhưng không nên cắt scope một cách máy móc. Ví dụ một cuộc gọi thoại hợp pháp có thể tiếp tục khi user chuyển màn; khi đó owner là **call service/session**, không phải Composable “Màn gọi”. Phải giải thích rõ hành vi kéo dài và đáp ứng background policy.

### 3.1. Bốn câu hỏi ownership

1. **Ai có quyền khởi động?** Một user event, scheduled job được phép, hay app lifecycle?
2. **Ai có quyền dừng?** User, navigation owner, auth/session coordinator hay OS?
3. **Ai quan sát kết quả?** Màn hiện tại, repository hay một business workflow sống lâu hơn màn?
4. **Ai sở hữu cleanup?** Có đúng **một** coordinator/adapter chịu trách nhiệm đóng resource hay nhiều Composable cùng gọi `release()`?

Nếu câu trả lời là “bất kỳ màn nào cũng có thể start/stop cùng một singleton”, nguy cơ race rất cao. Cần một cơ chế quản lý **resource lease/owner token** hoặc chuyển owner theo quy tắc rõ.

### 3.2. Chỉ một nguồn quyền quyết định “được chạy”

Có thể mô hình hóa:

\[
\text{canRun} =
\text{userIntentActive}
\land \text{ownerActive}
\land \text{permissionSufficient}
\land \text{hardwareAvailable}
\land \text{businessSessionValid}.
\]

Đây là **điều kiện tư duy**: từng loại tài nguyên có thể cần nhiều điều kiện hơn (thermal state, foreground service policy, privacy indicators), và một số chức năng không cần permission runtime. Nếu một điều kiện bắt buộc không còn đúng, coordinator phải **dừng hoặc chuyển trạng thái có kiểm soát**, không chỉ ẩn nút UI.

## 4. Máy trạng thái cho phiên tài nguyên

Một mô hình đủ rõ giúp tránh chạy hai phiên camera hoặc BLE cùng lúc chỉ vì user double-tap:

~~~mermaid
stateDiagram-v2
    [*] --> Idle
    Idle --> Checking: User yêu cầu bắt đầu
    Checking --> Acquiring: Owner/quyền/thiết bị hợp lệ
    Checking --> Unavailable: Không đủ điều kiện
    Acquiring --> Active: Hardware session sẵn sàng
    Acquiring --> Stopping: User rời màn hoặc hủy
    Acquiring --> Failed: Không thể acquire
    Active --> Stopping: User dừng / owner không active
    Active --> Interrupted: Quyền bị thu hồi / OS interruption
    Active --> Completed: Tác vụ một lần thành công
    Interrupted --> Stopping: Cleanup
    Failed --> Stopping: Cleanup phần đã acquire
    Unavailable --> Idle: User chọn fallback
    Completed --> Stopping: Kết thúc capture session
    Stopping --> Released: stop/unregister/close hoàn tất
    Released --> Idle: Sẵn sàng intent mới
~~~

Điều quan trọng: **`Acquiring` cũng phải hủy được**. Một camera `startRunning`/BLE connection/location request là bất đồng bộ; user có thể rời màn trước khi nó trả kết quả. Nếu callback đến sau khi owner bị hủy, không được chuyển `Active` và tái mở thiết bị.

### 4.1. Start và stop phải có tính lặp an toàn

| Lời gọi | Tình huống | Hành vi mong muốn |
|---|---|---|
| `start()` khi Idle. | Điều kiện đủ. | Bắt đầu acquire đúng một phiên. |
| `start()` khi Acquiring/Active. | Double tap/recomposition. | Không mở phiên thứ hai; trả trạng thái hiện tại hoặc từ chối có ngữ nghĩa. |
| `stop()` khi Acquiring. | User Back rất nhanh. | Ghi yêu cầu hủy, cleanup ngay cả khi acquire hoàn tất muộn. |
| `stop()` khi Active. | Điều hướng rời màn. | Ngừng phát dữ liệu, release handle/surface/callback. |
| `stop()` khi Idle/Released. | Lifecycle callbacks chồng nhau. | No-op an toàn; không crash. |
| `start()` từ callback của phiên cũ. | Owner đã thay đổi. | Bị chặn bằng generation/token validation. |

**Idempotent cleanup** ở đây là một thiết kế để tránh double-close gây lỗi, nhưng không có nghĩa mọi API native cho phép tùy tiện gọi `close()` vô hạn. Adapter phải theo dõi handle nào tồn tại và trạng thái đã release, gọi native API đúng một lần mỗi phiên.

### 4.2. Dừng phát dữ liệu không đồng nghĩa hoàn tất nghiệp vụ

Ví dụ camera trả ảnh tạm, rồi người dùng rời màn trong khi repository đang lưu:

~~~text
CAM session stopped
    ≠ file đã được ghi bền vững
    ≠ ảnh đã được upload
    ≠ báo cáo đã được server xác nhận
~~~

Nếu sản phẩm cho phép lưu ảnh sau khi màn đóng, **repository/worker hợp lệ** phải sở hữu bước lưu và phản hồi theo account, không giữ camera session chỉ để chờ upload. Nếu user hủy trước khi capture bắt đầu, không nên để callback muộn tự tạo ảnh mới.

## 5. Kiến trúc tổng quát: FeatureCoordinator và phần cứng adapter

~~~mermaid
flowchart TB
    UI[Android Compose / iOS SwiftUI-UIKit] --> INTENT[User intent, navigation và lifecycle signals]
    INTENT --> COORD[FeatureCoordinator - owner + generation]
    COORD --> PERM[Permission policy/gateway]
    COORD --> ADAPTER[Hardware adapter theo nền tảng]
    ADAPTER --> CAM[Camera / Audio]
    ADAPTER --> SENSOR[Motion / Location]
    ADAPTER --> RADIO[BLE / NFC]
    ADAPTER --> COORD
    COORD --> STATE[StateFlow / Observation UI state]
    STATE --> UI
    COORD --> REPO[Repository: xử lý/lưu kết quả]
    REPO --> DB[(Database + files + outbox)]
    REPO --> API[Backend đã xác thực]
~~~

**UI không gọi trực tiếp `startScanning()` trong hàm render.** UI gửi event từ người dùng/lifecycle tới coordinator. Coordinator giữ **resource session identity**, kiểm tra quyền/owner và gọi native adapter. Adapter thực hiện `start/stop/unregister/close` đúng SDK. Repository lưu những kết quả cần tồn tại sau khi session phần cứng đã kết thúc.

### 5.1. Vì sao không để ViewModel giữ Camera/Activity mãi?

ViewModel phù hợp để giữ **UI state, command flow, ID và ý định** qua configuration changes. Nhưng một resource gắn vào `PreviewView`/`UIView` hoặc `Activity`/`Scene` cụ thể có thể bị leak nếu ViewModel giữ reference đó sau recreation.

Hai pattern thường phù hợp:

1. **Screen owns resource session:** camera preview sống khi destination active; ViewModel giữ trạng thái nhưng adapter bind/rebind vào `LifecycleOwner`/surface của màn hiện tại.
2. **Longer-lived session owns resource:** ví dụ đo telemetry trong một phiên công việc user chủ động bật; một service/coordinator được thiết kế riêng giữ session, còn màn hình chỉ quan sát. Background use phải được OS cho phép.

Không có pattern nào cho phép **âm thầm ghi âm** chỉ vì ViewModel vẫn sống.

### 5.2. Tín hiệu kích hoạt nên được kết hợp, không thay thế nhau

Một screen có thể có `isVisible=true` nhưng `permissionGranted=false`. Một permission đã được cấp nhưng user đã bấm Dừng. Một BLE callback đã tới nhưng session generation đã thay đổi. Coordinator nên có một hàm diễn giải **tập điều kiện hiện hành**, với mỗi thay đổi dẫn tới transition hợp lệ:

~~~text
Input:
  userWantsScan = true
  destinationActive = true
  appOrSceneAllowsScan = true
  bluetoothPermissionReady = true
  bluetoothPoweredOn = true
  currentAccountValid = true

Decision:
  CAN_START_SCAN

Nếu destinationActive chuyển false:
  STOP_SCAN / RELEASE CALLBACKS

Nếu account đổi:
  STOP_SCAN và loại callback cũ bằng session token
~~~

Đây là **decision contract**, chưa phải code nền tảng. Phần cứng vẫn có thể từ chối acquire sau khi checks đều true; phải xử lý lỗi đó riêng.

## 6. Quyền truy cập, availability và lifecycle là ba cổng khác nhau

Một permission đã được cấp không đồng nghĩa phần cứng sẵn sàng; một màn đang active không tự động có quyền thu dữ liệu.

| Cổng kiểm tra | Ví dụ Android | Ví dụ iOS | Cần làm khi không đạt |
|---|---|---|---|
| **Permission** | `CAMERA`, `RECORD_AUDIO`, `ACCESS_FINE_LOCATION`, `BLUETOOTH_SCAN`. | Camera/microphone authorization, Core Location, Bluetooth authorization. | Request đúng lúc nếu được phép, hoặc fallback/Settings. |
| **Capability** | `PackageManager.hasSystemFeature`, `SensorManager.getDefaultSensor`, Bluetooth state. | `AVCaptureDevice.default(...)`, Core Motion `is...Available`, `CBManagerState.poweredOn`. | Báo không có/không sẵn sàng, đừng lặp prompt. |
| **Owner/lifecycle** | Destination `STARTED/RESUMED` hoặc explicit service session. | View visible + scene `active` hoặc explicit allowed session. | Stop/unregister khi owner không còn phù hợp. |
| **User intent** | User nhấn Bắt đầu scan/Ghi âm/Lấy vị trí. | Tương tự. | Không tự start sau resume nếu ý định đã hết hiệu lực. |
| **OS restrictions** | Background sensor/camera/mic/FGS restrictions, thermal, power saving. | App suspension, background modes, privacy controls, power management. | Suspend hoặc dùng cơ chế nền được OS chấp thuận. |
| **Data owner** | Report ID, account/session generation. | Scene/account/workflow identity. | Callback cũ không ghi nhầm dữ liệu. |

### 6.1. Không xin mọi quyền khi khởi động ứng dụng

Một app chỉ muốn quét BLE không cần camera/microphone. Khi user chọn chụp ảnh, lúc đó mới xét camera permission. Khi user chọn đo rung động, accelerometer có thể không có runtime permission trong use case phổ biến, nhưng không có nghĩa app được phép thu dữ liệu vô hạn.

Nguyên tắc **least privilege** vẫn áp dụng sau khi user đã cấp quyền: chỉ đọc đúng loại dữ liệu, trong thời gian cần thiết, ở tần suất thấp nhất đáp ứng yêu cầu; ngừng ngay khi điều kiện sử dụng không còn.

### 6.2. “Permission granted” khác “resource acquired”

~~~text
OS camera permission = GRANTED
Camera device = AVAILABLE
Screen owner = STARTED
User intent = CAPTURE
    → Thử acquire camera.
    → CameraX vẫn có thể trả lỗi do thiết bị bận.
    → Chỉ khi bind thành công mới báo Preview Ready.
    → Chỉ khi capture + save hoàn tất mới báo Ảnh đã lưu.
~~~

Tương tự, khi Bluetooth permission được cấp nhưng adapter `STATE_OFF`, app không thể scan. Khi location permission được cấp, API vẫn có thể trả null/timeout hoặc fix quá cũ.

### 6.3. Thu hồi quyền giữa phiên

Android có thể reset/revoke các quyền theo cơ chế OS, iOS user có thể đổi trong Settings; các API còn có callback interruption/error. Khi điều kiện thay đổi:

1. Chặn phiên mới ngay.
2. Hủy hoặc dừng phiên hiện tại qua adapter; nếu bị OS terminate process thì khôi phục business state từ persistence khi app mở lại.
3. Loại callback cũ bằng operation/session token.
4. Báo đúng nguyên nhân: thiếu quyền, sensor bị tắt, OS interruption hay lỗi lưu dữ liệu.

**Không lưu `permissionGranted=true` trong database và tin mãi**. Kiểm tra OS tại thời điểm thao tác và khi app trở lại foreground.

## 7. Android: CameraX gắn phiên preview vào LifecycleOwner

CameraX hỗ trợ `Preview`, `ImageCapture`, `ImageAnalysis` và những use cases khác, với `ProcessCameraProvider.bindToLifecycle(...)`. Đây là lựa chọn thường phù hợp cho giao diện camera riêng vì framework hỗ trợ điều phối trạng thái camera theo owner.

### 7.1. Cấu trúc khởi tạo camera

~~~kotlin
import androidx.camera.core.CameraSelector
import androidx.camera.core.ImageCapture
import androidx.camera.core.Preview
import androidx.camera.lifecycle.ProcessCameraProvider
import androidx.lifecycle.LifecycleOwner

// Pseudocode cấu hình bên trong CameraResourceAdapter,
// sau khi đã có CAMERA permission, PreviewView và provider.
fun bindPreview(
    provider: ProcessCameraProvider,
    owner: LifecycleOwner,
    previewView: androidx.camera.view.PreviewView
): Pair<Preview, ImageCapture> {
    val preview = Preview.Builder().build().also {
        it.setSurfaceProvider(previewView.surfaceProvider)
    }
    val capture = ImageCapture.Builder().build()

    provider.bindToLifecycle(
        owner,
        CameraSelector.DEFAULT_BACK_CAMERA,
        preview,
        capture
    )
    return preview to capture
}
~~~

**Điểm kiểm soát** nằm ở `owner`. Nếu màn camera là một Compose navigation destination, owner cần tương ứng destination nếu muốn camera không tiếp tục khi destination không còn active. Với Fragment truyền `viewLifecycleOwner` cho những thành phần gắn vòng đời **view** khi API owner phù hợp, và cleanup binding/surface ở `onDestroyView`.

### 7.2. Camera provider được lấy bất đồng bộ

Thông thường `ProcessCameraProvider.getInstance(context)` trả một future. User có thể bấm Back trước khi future hoàn tất:

~~~text
t0  User mở CameraScreen, request provider #17.
t1  User Back, destination rời scope, generation chuyển 18.
t2  Future #17 hoàn tất.
t3  Adapter thấy owner #17 không còn active.
    → Không bindToLifecycle cho màn đã rời.
    → Không mở preview mới.
~~~

Khi dùng listener/future hoặc `await()` thông qua thư viện coroutine tương thích, **kiểm tra generation/owner sau điểm suspend** trước khi bind, và xử lý exception ở main thread theo yêu cầu CameraX. Không coi `CameraProviderFuture` hoàn tất là tín hiệu cần mở camera bất kể màn nào đang hiển thị.

### 7.3. Không nhầm CameraX lifecycle auto-management với không cần cleanup

`bindToLifecycle` giúp CameraX mở/đóng camera theo lifecycle của owner, nhưng adapter vẫn phải:

- Giữ identity của `Preview`/`ImageCapture` thuộc phiên hiện hành.
- `unbind(preview, imageCapture)` nếu kết thúc phiên độc lập với lifecycle hoặc chuyển use cases.
- Không gọi `unbindAll()` bừa bãi nếu cùng `ProcessCameraProvider` còn use cases hợp lệ của một owner khác.
- Giải phóng analyzer, executor hoặc resources do ứng dụng tự tạo.
- Không giữ `PreviewView`/Activity context trong singleton hoặc ViewModel dài hạn.
- Kiểm tra permission/hardware error khi resume và trước capture.

**Sự kiện onStop** có thể đến khi app không còn hiển thị nhưng destination chưa bị pop; việc camera đóng rồi mở lại khi người dùng quay lại thường là hành vi đúng. Nếu product muốn **tiếp tục ghi video ngoài màn hình**, cần design một session khác, không đơn giản gắn CameraX vào Application owner.

### 7.4. ImageAnalysis cũng là một dạng resource cần release

Khi xử lý khung hình:

~~~kotlin
imageAnalysis.setAnalyzer(executor) { imageProxy ->
    try {
        // Xử lý metadata/frame cho phiên còn hợp lệ.
        // Không thao tác UI trực tiếp từ analyzer thread.
    } finally {
        imageProxy.close()
    }
}
~~~

**Phải đóng `ImageProxy`** khi xử lý xong để pipeline nhận khung hình tiếp. Một analyzer không đóng image có thể khiến camera stall, tăng độ trễ hoặc block. Đồng thời đặt `backpressureStrategy` và executor/sampling hợp lý; đừng xử lý mọi frame bằng ML pipeline nặng nếu chỉ cần một ảnh mỗi giây.

### 7.5. Camera permission và camera availability độc lập

Nếu `CAMERA` đã cấp nhưng `hasCamera(CameraSelector...)` false hoặc camera bận, đừng báo “Bạn đã từ chối quyền”. Dùng state `DeviceUnavailable` và phương án chụp ngoài app/chọn ảnh có sẵn nếu phù hợp.

## 8. Android: cảm biến chuyển động qua SensorManager và Flow

`SensorManager` cho phép đăng ký `SensorEventListener` nhận gia tốc, gyroscope, light, pressure và nhiều sensor khác. **Đăng ký mà quên hủy là lỗi điển hình**: callback tiếp tục tới một màn không còn hiển thị, cảm biến hoạt động tốn pin và lambda có thể giữ reference đến View cũ.

### 8.1. Đăng ký và hủy cùng một listener

~~~kotlin
import android.hardware.Sensor
import android.hardware.SensorEvent
import android.hardware.SensorEventListener
import android.hardware.SensorManager

data class AccelerationSample(
    val x: Float,
    val y: Float,
    val z: Float,
    val sensorTimeNanos: Long
)

// Gọi ở một resource adapter có owner xác định.
fun registerAcceleration(
    manager: SensorManager,
    onSample: (AccelerationSample) -> Unit
): SensorEventListener? {
    val accelerometer =
        manager.getDefaultSensor(Sensor.TYPE_ACCELEROMETER)
            ?: return null

    val listener = object : SensorEventListener {
        override fun onSensorChanged(event: SensorEvent) {
            // Copy giá trị ngay; SensorEvent có thể được tái sử dụng.
            if (event.values.size >= 3) {
                onSample(
                    AccelerationSample(
                        event.values[0],
                        event.values[1],
                        event.values[2],
                        event.timestamp
                    )
                )
            }
        }

        override fun onAccuracyChanged(
            sensor: Sensor?,
            accuracy: Int
        ) = Unit
    }
    val registered = manager.registerListener(
        listener,
        accelerometer,
        SensorManager.SENSOR_DELAY_UI
    )
    return if (registered) listener else null
}

fun unregisterAcceleration(
    manager: SensorManager,
    listener: SensorEventListener?
) {
    if (listener != null) manager.unregisterListener(listener)
}
~~~

Ví dụ minh họa API, không phải lớp sở hữu đầy đủ. **Bắt buộc giữ đúng instance `listener`** được đăng ký để hủy. Dùng `SensorManager.SENSOR_DELAY_UI` chỉ là mức tốc độ gợi ý; sampling thực tế không được bảo đảm chính xác. Với feature cần dữ liệu đo có chất lượng, phải xét loại sensor, calibrated/uncalibrated, timestamp và bộ lọc.

### 8.2. Biến callback thành Flow có cleanup khi bị cancel

~~~kotlin
import kotlinx.coroutines.channels.awaitClose
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.callbackFlow
import kotlinx.coroutines.flow.conflate

fun accelerationFlow(
    manager: SensorManager
): Flow<AccelerationSample> = callbackFlow {
    val listener = registerAcceleration(manager) { sample ->
        trySend(sample)
    }

    if (listener == null) {
        close(IllegalStateException("No accelerometer"))
        return@callbackFlow
    }

    awaitClose {
        // Thực thi khi collector bị cancel/Flow kết thúc.
        unregisterAcceleration(manager, listener)
    }
}.conflate()
~~~

`callbackFlow`/`awaitClose` là công cụ phù hợp để gắn **registration vào subscription**. Khi collector bị hủy, listener được unregister. `conflate()` tránh UI phải render mọi mẫu nếu cảm biến phát nhanh hơn frame rate, nhưng **có thể bỏ mẫu trung gian**: không phù hợp nếu bài đo khoa học yêu cầu ghi mọi mẫu vào tệp có timestamp.

### 8.3. Thu Flow theo lifecycle của đúng destination

~~~kotlin
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.rememberUpdatedState
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.compose.LocalLifecycleOwner
import androidx.lifecycle.repeatOnLifecycle
import kotlinx.coroutines.flow.collect

@Composable
fun LiveAccelerationCollector(
    manager: SensorManager,
    enabled: Boolean,
    onSample: (AccelerationSample) -> Unit
) {
    val owner = LocalLifecycleOwner.current
    val latestOnSample = rememberUpdatedState(onSample)

    LaunchedEffect(owner, manager, enabled) {
        if (enabled) {
            owner.lifecycle.repeatOnLifecycle(
                Lifecycle.State.STARTED
            ) {
                accelerationFlow(manager).collect { sample ->
                    latestOnSample.value(sample)
                }
            }
        }
    }
}
~~~

Khi `enabled` đổi false, effect cũ bị hủy → `awaitClose` unregister. Khi lifecycle xuống dưới `STARTED`, `repeatOnLifecycle` cancel collector và khi trở lại `STARTED` sẽ đăng ký lại. **LocalLifecycleOwner phải là owner của destination bạn thực sự muốn đo**, không vô tình là Activity bao trùm màn khác.

`repeatOnLifecycle` có thể thực hiện nhiều lần theo transitions; vì thế adapter cần handle đăng ký/hủy lặp an toàn. Nếu một component khác cũng muốn accelerometer, cần quyết định chia sẻ stream với một owner cao hơn hay có hai subscriptions; không mặc nhiên tránh bằng static singleton.

### 8.4. Không phải tất cả cảm biến đều có quyền hay availability giống nhau

- `getDefaultSensor(...)` có thể trả null; không phải thiết bị nào có gyroscope, barometer hoặc heart-rate sensor.
- Một số sensor hoặc dữ liệu fitness/health cần permission bổ sung hoặc API riêng; không suy rằng mọi loại `Sensor.TYPE_*` đều tự do đọc.
- Android đặt giới hạn sampling/rate và bảo vệ cảm biến ở OS/target khác nhau; không lấy `SENSOR_DELAY_FASTEST` làm yêu cầu mặc định.
- `SensorEvent.timestamp` là thời gian theo clock cảm biến/elapsed realtime tương ứng, **không phải epoch UTC**. Nếu cần gắn với thời gian thực để lưu báo cáo, cần đồng bộ time domain có kiểm chứng.
- Nếu xử lý theo nền, phải xem loại sensor và cơ chế background hợp lệ; đăng ký ở màn UI không phải đường hỗ trợ sensor streaming khi app bị suspend.

## 9. Android: lấy vị trí một lần thay vì giữ continuous updates

Trường hợp LOC chỉ cần **một fix** để gắn vào báo cáo. Không nên cứ gọi `requestLocationUpdates` với tần suất cao rồi quên `removeLocationUpdates` khi user rời màn.

### 9.1. Chọn API theo bài toán

| Yêu cầu | Hướng triển khai |
|---|---|
| Một vị trí tương đối mới. | `FusedLocationProviderClient.getCurrentLocation(...)` nếu dùng Google Play services, hoặc API nền tảng tương ứng. |
| Vị trí cuối cùng chỉ để gợi ý. | `lastLocation`/getLastLocation, **kiểm tra độ cũ và độ chính xác**, có thể null. |
| Theo dõi trong khi màn đo active. | `requestLocationUpdates` + `LocationCallback`, có `removeLocationUpdates` khi dừng. |
| Theo dõi nền trong một hành trình được user bật. | Session/service/background policy riêng, có quyền và OS restrictions hợp lệ. |

### 9.2. Một current-location request có thể bị hủy

Pseudocode với Google Play services:

~~~kotlin
// API-level sketch, không phải một hàm hoàn chỉnh:
val cancelSource = CancellationTokenSource()

val task = fusedLocationProvider.getCurrentLocation(
    Priority.PRIORITY_BALANCED_POWER_ACCURACY,
    cancelSource.token
)

task.addOnSuccessListener { location ->
    // location có thể null.
    // Chỉ nhận kết quả nếu operation ID + owner còn hợp lệ.
    // Kiểm tra age/accuracy trước khi gắn report.
}
task.addOnFailureListener { error ->
    // Phân loại permission/provider/timeout và fallback.
}

// Khi user Back / hủy yêu cầu:
cancelSource.cancel()
~~~

`CancellationTokenSource`/`Priority` là API của Play services `com.google.android.gms.tasks`/`com.google.android.gms.location` theo dependencies dự án. Việc cancel token là yêu cầu dừng client operation, **callback có thể vẫn tới trong race**; phải kiểm tra token/generation. Nếu dùng continuous updates, giữ đúng `LocationCallback` để gọi `removeLocationUpdates(callback)` và kiểm tra completion/error khi thích hợp.

### 9.3. Permission/accuracy/availability không được bỏ qua

`ACCESS_COARSE_LOCATION` đủ cho nhiều use case khu vực; `ACCESS_FINE_LOCATION` chỉ khi cần thật, Android 12+ user có thể cấp approximate. Có quyền fine không đảm bảo fix chính xác tức thì. Kiểm tra `location.accuracy`, `elapsedRealtimeNanos`/age và provider availability; cho phép nhập địa điểm tay khi không lấy được vị trí.

**Không đồng nhất lifecycle cleanup với xóa dữ liệu:** một tọa độ đã được user xác nhận và lưu draft vẫn được giữ trong repository theo retention policy sau khi listener đã dừng. Stop location updates chỉ ngăn **thu mới**.

## 10. Android: microphone và MediaRecorder phải có owner rõ

### 10.1. Vòng đời recorder

`MediaRecorder`/`AudioRecord` sử dụng microphone, có cấu hình audio input, output, codec và file. Nên khởi động chỉ sau khi user nhấn Record và `RECORD_AUDIO` được cấp, không tự bắt đầu từ `onResume`.

~~~text
User nhấn Record
  → Validate account/report/intent
  → Check RECORD_AUDIO + active screen policy
  → Configure recorder/output file
  → prepare + start
  → Recording UI + visible Stop
User Stop / owner bị hủy / OS interruption
  → stop nếu recorder đã thật sự start
  → release trong finally
  → validate file thực sự có dữ liệu
  → persist file + metadata theo account nếu hợp lệ
  → không báo success trước commit
~~~

### 10.2. Resource wrapper với cleanup phân biệt stop/release

~~~kotlin
class RecorderHolder {
    private var recorder: MediaRecorder? = null
    private var started: Boolean = false

    // Được gọi bởi adapter sau khi quyền/owner đã kiểm tra.
    fun attachPrepared(prepared: MediaRecorder) {
        check(recorder == null)
        recorder = prepared
        started = true // Chỉ đặt true sau khi start() thành công.
    }

    fun close() {
        val current = recorder ?: return
        recorder = null
        try {
            if (started) {
                try {
                    current.stop()
                } catch (error: RuntimeException) {
                    // Stop khi recorder thiếu mẫu/gián đoạn có thể lỗi.
                    // Không công bố file đã ghi thành công.
                }
            }
        } finally {
            started = false
            current.release()
        }
    }
}
~~~

Đây là **illustrative wrapper**, không phải implementation đầy đủ `MediaRecorder`, đã bỏ phần API-level constructor, configure, `prepare()/start()`, các state errors, quản lý file tạm và concurrency lock. Khi thực thi thật, cần đảm bảo **chỉ một luồng/coordinator** sửa các field, `attachPrepared` chỉ nhận recorder đã start, và xử lý cleanup ngay nếu start thất bại. Không lấy `stop()` thành công làm bằng chứng âm thanh đã được lưu, phải kiểm tra output/transaction.

### 10.3. Quyền khi dùng và background restriction

Microphone là dữ liệu nhạy cảm, Android có **while-in-use permissions**, privacy indicators, foreground-service types và hạn chế start FGS từ background tùy OS/target. Không mở microphone trong worker hậu trường chỉ vì user từng cấp quyền. Nếu sản phẩm thực sự có background voice recording hợp pháp, tách nó thành một **recording service/session có giao diện chỉ báo rõ** và tuân thủ chính sách/các điều kiện được OS cho phép.

### 10.4. Một UI không nên “giữ recorder sống để nhớ đang ghi”

Nếu user rời màn mà sản phẩm không hỗ trợ ghi nền, việc stop/release là bắt buộc theo thiết kế. Nếu sản phẩm **cho ghi âm tiếp qua màn khác**, record owner phải cao hơn màn và UI cần báo đang ghi, có nút dừng ở vị trí tiếp cận được; ViewModel đơn lẻ không bảo đảm Android cho phép background recording.

## 11. Android: BLE scan và GATT connection có hai vòng đời khác nhau

Người dùng vào màn **Tìm cảm biến**, nhấn “Bắt đầu quét”, chọn một thiết bị BLE và bắt đầu đọc giá trị. Ở đây có ít nhất **hai tài nguyên**: một phiên **scan** (tìm thiết bị) và một **GATT connection** (giao tiếp với thiết bị đã chọn). Không nên giữ scan liên tục chỉ vì kết nối vẫn đang mở.

### 11.1. Điều kiện trước khi quét

| Điều kiện | Cách kiểm tra |
|---|---|
| Thiết bị có Bluetooth LE. | `PackageManager.FEATURE_BLUETOOTH_LE` và adapter/scanner availability. |
| Bluetooth đang bật. | `BluetoothAdapter.isEnabled`/Bluetooth state API phù hợp. |
| Runtime permission đủ. | Android 12+/API 31+: `BLUETOOTH_SCAN` cho scan và `BLUETOOTH_CONNECT` cho connect/query khi cần. |
| Các bản cũ. | Tùy Android/target, discovery có liên quan `ACCESS_FINE_LOCATION`/`ACCESS_COARSE_LOCATION` và quyền Bluetooth Manifest legacy. |
| Mục đích scan. | User đang ở màn discovery hoặc session có lý do rõ, không quét vô hạn. |
| Scope location. | `neverForLocation` chỉ khai báo nếu app **thực sự không suy ra vị trí từ scan**; flag này có thể ảnh hưởng kết quả beacon. |

BLE permissions và behavior thay đổi theo **OS version + target SDK**; không lấy `BLUETOOTH_SCAN` làm quyền duy nhất cho mọi bản Android. Nếu app đọc vị trí từ beacon, phải đánh giá thêm scope/location policy và disclosure.

### 11.2. Scan phải giữ đúng BluetoothLeScanner và ScanCallback

~~~kotlin
import android.bluetooth.le.BluetoothLeScanner
import android.bluetooth.le.ScanCallback
import android.bluetooth.le.ScanResult
import android.bluetooth.le.ScanSettings

class BleScanLease(
    private val scanner: BluetoothLeScanner,
    private val onResult: (ScanResult) -> Unit
) {
    private var active = false
    private val callback = object : ScanCallback() {
        override fun onScanResult(
            callbackType: Int,
            result: ScanResult
        ) {
            if (active) onResult(result)
        }

        override fun onScanFailed(errorCode: Int) {
            active = false
            // Phát error vào coordinator, không chỉ log.
        }
    }

    fun start() {
        if (active) return
        // Caller phải xác nhận permission, adapter ON và owner.
        active = true
        try {
            scanner.startScan(null, ScanSettings.Builder().build(), callback)
        } catch (error: RuntimeException) {
            active = false
            throw error
        }
    }

    fun stop() {
        if (!active) return
        active = false
        // Caller phải xử lý SecurityException/revoked permission.
        scanner.stopScan(callback)
    }
}
~~~

**Đây là sketch**, không phải production BLE manager. Cần bắt `SecurityException` và xử lý permission revoked; `onScanFailed` không đồng nghĩa scanner chắc đã đóng trong mọi đường và nên phối hợp cleanup chuẩn; `active` phải được truy cập **trên một thread/serialized dispatcher** hoặc bảo vệ đồng bộ. Nếu `startScan` thất bại trước khi registration hoặc callback đến sau stop, vẫn cần guard generation ở coordinator. Không nên ghi raw địa chỉ/identifier của thiết bị vào analytics.

### 11.3. Scan lifecycle hợp lý

~~~text
Open DeviceDiscoveryScreen
  User chọn Start Scan
    → permission/adapter check
    → SCANNING (giới hạn thời gian theo UX/policy)
    → results được hiển thị nếu generation còn hợp lệ

User chọn Device A
  → stopScan(callback) ngay
  → tạo GATT connection được owner mới quản lý

User Back / destination không active
  → stop scan nếu còn
  → disconnect/close GATT chỉ nếu connection cũng thuộc screen
~~~

Không mặc định kết nối GATT phải dừng khi màn scan đóng: nếu người dùng chuyển sang màn **Đo tín hiệu** và vẫn cần thiết bị, kết nối nên được chuyển tới **device session owner**. Nhưng scan **nên dừng** vì không còn nhu cầu discovery.

### 11.4. GATT có disconnect và close khác nhau

Khi dùng `BluetoothGatt`, `disconnect()` yêu cầu ngắt kết nối; `close()` giải phóng client resources. Cần quản lý callbacks sau disconnect, permission, reconnect policy và state khi radio tắt.

- Không gọi `connectGatt` nhiều lần khi người dùng double tap.
- Không tự reconnect vô hạn khi destination đã bị pop hoặc account đổi.
- Nếu ứng dụng có kết nối dài hạn, dùng resource owner rõ (service/coordinator), không giữ `BluetoothGatt` trong một Composable không ổn định.
- BLE device address/identity có thể thay đổi hoặc không duy nhất theo privacy policy; giữ domain device ID/session mapping theo thiết kế, không dựa hoàn toàn vào kết quả scan tức thời.
- Đo GATT services/characteristics cần đảm bảo authorization/permission và xử lý device-initiated disconnection.

### 11.5. BLE scanning và pin

Quét liên tục tốn pin, radio và có thể bị OS throttle. Dùng scan filters nếu có tiêu chí, giới hạn thời gian, tránh thiết lập aggressive scan mode nếu không cần. Đối với tính năng discovery chỉ khi user mở màn, có thể dừng khi đủ thiết bị hoặc user chọn; không chạy “scan mỗi giây” chỉ để giữ danh sách mới.

## 12. Android: NFC và phiên đọc phụ thuộc foreground

NFC là ví dụ điển hình của một tài nguyên **chỉ có ích khi user chủ động đưa thẻ vào thiết bị ở màn phù hợp**. Các APIs như `NfcAdapter.enableReaderMode(activity, callback, flags, extras)` gắn chặt với foreground Activity và capability NFC.

### 12.1. Vòng đời reader mode

~~~kotlin
// Pseudocode trong Activity/adapter có owner:
fun startNfcReading(
    activity: Activity,
    adapter: NfcAdapter,
    reader: NfcAdapter.ReaderCallback
) {
    // Chỉ khi Activity foreground và user đang ở màn đọc thẻ.
    adapter.enableReaderMode(
        activity,
        reader,
        NfcAdapter.FLAG_READER_NFC_A or
            NfcAdapter.FLAG_READER_SKIP_NDEF_CHECK,
        null
    )
}

fun stopNfcReading(
    activity: Activity,
    adapter: NfcAdapter
) {
    adapter.disableReaderMode(activity)
}
~~~

`NfcAdapter.FLAG_READER_SKIP_NDEF_CHECK` chỉ hợp lý khi app tự xử lý giao thức/tag tương ứng; **không copy flags này cho mọi app NFC**. Cần kiểm tra `FEATURE_NFC`, NFC adapter enabled và `android.permission.NFC` trong Manifest (normal permission, không phải permission runtime như camera). ReaderCallback có thể đến trên thread khác và sau khi user thay màn; kiểm tra generation/owner trước khi dùng data.

### 12.2. NFC không giống BLE background scan

Đừng tạo một singleton “SensorService” và cho NFC reader mode chạy liên tục trong khi Activity nền. Reader mode có ràng buộc foreground Activity; khi màn bị stop hoặc user rời tác vụ đọc, disable, không suy rằng `Application` còn sống nghĩa là thẻ vẫn phải được đọc.

### 12.3. Thẻ được quét xong chưa phải dữ liệu đã xác thực

Đọc UID/tag data không tự chứng minh thẻ thuộc tài khoản hoặc báo cáo được ủy quyền. Nếu kết quả dùng để xác nhận kiểm tra, backend/cryptographic verification theo nghiệp vụ vẫn cần thiết. Tránh ghi raw tag IDs vào log người dùng không cho phép.

## 13. Android: chọn LifecycleOwner trong Compose và Fragment

### 13.1. Destination lifecycle quan trọng hơn Activity lifecycle

Nếu `MainActivity` vẫn hiện nhưng user chuyển từ CameraScreen sang NotesList, Activity có thể vẫn `RESUMED`. Nếu camera đăng ký với Activity owner và không có điều kiện destination, camera có thể còn hoạt động trên màn danh sách.

Trong một Navigation Compose destination:

~~~kotlin
import androidx.compose.runtime.Composable
import androidx.compose.runtime.DisposableEffect
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.LifecycleEventObserver
import androidx.lifecycle.compose.LocalLifecycleOwner

@Composable
fun SensorLeaseEffect(
    enabled: Boolean,
    lease: SensorLease
) {
    val owner = LocalLifecycleOwner.current

    DisposableEffect(owner, enabled, lease) {
        val observer = LifecycleEventObserver { _, event ->
            when (event) {
                Lifecycle.Event.ON_START -> {
                    if (enabled) lease.startIfNeeded()
                }
                Lifecycle.Event.ON_STOP -> {
                    lease.stopIfNeeded()
                }
                else -> Unit
            }
        }
        owner.lifecycle.addObserver(observer)

        onDispose {
            owner.lifecycle.removeObserver(observer)
            lease.stopIfNeeded()
        }
    }
}
~~~

`SensorLease` là interface/lớp dự án tự định nghĩa với `startIfNeeded()/stopIfNeeded()` idempotent và thread-safe/serialized. `LifecycleRegistry` sẽ đưa observer tới trạng thái tương ứng khi được thêm vào owner, nhưng **không cần tự gọi `start` thêm một lần không guard**. Khi `enabled` đổi, effect cũ dọn tài nguyên trước rồi effect mới đăng ký. Khi destination bị pop, `onDispose` là lớp cleanup bổ sung.

Nếu resource có một stream dữ liệu Flow, `repeatOnLifecycle(STARTED)` + `callbackFlow/awaitClose` ở mục 8 là lựa chọn khác hợp lý. **Không đồng thời dùng hai cơ chế đăng ký cho cùng sensor mà không có coordinator**, vì sẽ gây double-registration.

### 13.2. onStart hay onResume?

| Resource/UX | Chọn `STARTED` khi | Chọn `RESUMED` khi |
|---|---|---|
| Preview camera | Cần còn preview khi Activity visible trong multiwindow theo API policy. | Chỉ muốn camera khi màn đang thật sự được tương tác. |
| Gia tốc kế trang dashboard | Dữ liệu live hữu ích khi màn visible. | Muốn tiết kiệm pin khi không focus. |
| BLE discovery | Có lý do giữ khi visible và user đã bắt đầu. | Muốn dừng khi dialog/app khác chiếm focus; lưu ý permission sheet interruption. |
| NFC reader mode | Foreground Activity là yêu cầu của API; thường chọn trạng thái đáp ứng được reader. | Phù hợp khi chỉ muốn đọc ở màn active/focused. |

Không có một lựa chọn duy nhất cho mọi feature. Đặc biệt **multiwindow** có thể khiến Activity visible nhưng không `RESUMED` ở một số OS/điều kiện, và sau Android 10 multi-resume có semantics thay đổi. Xác định mục tiêu sản phẩm và khả năng API, sau đó test trên thiết bị.

### 13.3. Fragment view lifecycle

~~~kotlin
class MotionFragment : Fragment(R.layout.fragment_motion) {
    override fun onViewCreated(
        view: View,
        savedInstanceState: Bundle?
    ) {
        viewLifecycleOwner.lifecycleScope.launch {
            viewLifecycleOwner.repeatOnLifecycle(
                Lifecycle.State.STARTED
            ) {
                motionRepository.samples.collect { sample ->
                    // Chỉ cập nhật binding/view của view lifecycle này.
                }
            }
        }
    }
}
~~~

Nếu `motionRepository.samples` thật sự đăng ký phần cứng trong `callbackFlow` thì cancel collector làm unregister khi view STOP/DESTROY. Nếu repository là một **hot SharedFlow** từ singleton sensor đang chạy, việc cancel collector **không tự dừng phần cứng**: owner của upstream cần cơ chế reference counting/stop riêng. Đây là điểm dễ bị nhầm khi nhìn vào `repeatOnLifecycle`.

### 13.4. ViewModel chỉ được clear khi owner hết đời

`onCleared()` của ViewModel có thể dùng để hủy một use case thuộc ViewModel nhưng không đủ để dừng camera/sensor **khi màn tạm background**, vì ViewModel vẫn sống. Dùng lifecycle `ON_STOP`/Flow collection cancellation cho tài nguyên màn, và `onCleared` như cleanup bổ sung cho owner dài hơn. **Không giữ tài nguyên chạy trong suốt thời gian back stack entry còn tồn tại** nếu user đã chuyển màn.

## 14. Android: trạng thái giao diện và cancellation khi chuyển màn nhanh

### 14.1. Trường hợp gây rò tài nguyên

~~~text
t0  CameraScreen mở, provider request generation=11.
t1  User nhấn Back.
t2  CameraScreen bị dispose; resource owner generation=12.
t3  User mở BLE screen và bắt đầu scan generation=20.
t4  Camera provider generation=11 hoàn tất.
t5  Code lỗi không kiểm tra owner → camera mở lại phía sau BLE screen.
~~~

Giải pháp:

1. Mỗi acquire command mang **session/generation token**.
2. Khi user Back/logout/stop, tăng generation và cancel deferred work nếu hỗ trợ.
3. Sau **mọi `await` hoặc callback** trước khi bind/emit dữ liệu cần kiểm tra token còn current.
4. Nếu resource đã acquire nhưng token hết hạn, release ngay bằng adapter trong `finally` hoặc callback cleanup.
5. Khi hai phiên cùng muốn camera/microphone, coordinator cần chiến lược **độc quyền/đặt hàng/deny**, không trông chờ hardware tự xử lý thân thiện.

### 14.2. Vì sao chỉ `Job.cancel()` chưa đủ?

Một API callback hoặc system future có thể tiếp tục trả sau khi coroutine bị cancel; một native capture đã được OS giao có thể không dừng tức khắc. **Cancellation là yêu cầu**, còn tính đúng đắn phải được bảo vệ bằng **owner/generation validation và cleanup**.

~~~kotlin
class ResourceGeneration {
    private var current: Long = 0L

    // Chỉ gọi từ dispatcher/actor được tuần tự hóa.
    fun begin(): Long {
        current += 1
        return current
    }

    fun invalidate() {
        current += 1
    }

    fun isCurrent(id: Long): Boolean = id == current
}
~~~

Sketch này **không thread-safe nếu nhiều thread truy cập**. Trong production, bảo vệ bằng main-thread confinement, `Mutex`, actor hoặc cơ chế nguyên tử phù hợp. Đừng kiểm tra token một lần **trước** suspend rồi coi vẫn hợp lệ sau khi resume.

### 14.3. Live UI không được xử lý mọi mẫu phần cứng

Camera 30 FPS, accelerometer hàng chục/hàng trăm Hz và BLE scan có thể tạo rất nhiều callbacks. UI Compose không nhất thiết recompose theo từng callback. Có thể dùng `conflate`, `sample`, `distinctUntilChanged`, batching hoặc tính toán trong background dispatcher tùy nghiệp vụ. Nhưng với dữ liệu cần phân tích định lượng, **sample/conflate có thể làm mất dữ liệu**, nên tách recording pipeline và UI preview pipeline.

### 14.4. Không log payload phần cứng để debug lifecycle

Để chứng minh cleanup, log trong test có thể dùng:

~~~text
session=CAM-11 event=acquire_requested
session=CAM-11 event=owner_invalidated
session=CAM-11 event=late_callback_ignored
session=CAM-11 event=released
~~~

Đây là mẫu dữ liệu giả lập; trong production tránh session IDs có thể liên kết người dùng với nội dung nhạy cảm, dùng correlation ID ngẫu nhiên hoặc thống kê tổng hợp theo retention policy. Không cần raw frame/audio/GPS/beacon address để phát hiện double-release.

## 15. iOS/iPadOS: camera với AVCaptureSession và scene lifecycle

`AVCaptureSession` điều phối input/output của camera, microphone và media capture. Nó không phải một object có thể khởi tạo tùy tiện mỗi lần SwiftUI `body` chạy; cấu hình, start/stop và delegate callbacks cần một **session owner ổn định**.

### 15.1. Cấp quyền rồi mới cấu hình phiên

Luồng camera đúng:

~~~text
User chọn chụp ảnh
  → xác minh NSCameraUsageDescription + camera authorization
  → requestAccess khi notDetermined nếu cần
  → kiểm tra destination/scene và operation ID vẫn còn hợp lệ
  → kiểm tra thiết bị camera còn available
  → cấu hình AVCaptureSession input/output
  → startRunning trên serial session queue, không block UI
  → hiển thị preview / capture
  → stopRunning + release tham chiếu khi owner không còn hợp lệ
~~~

Trên iOS, permission prompt có thể khiến scene tạm chuyển `inactive`. Vì vậy, nếu user vừa nhấn mở camera, đừng vội kết luận user “đã hủy capture” chỉ vì có một transition ngắn sang inactive; **hành động chuẩn** là không giữ camera chạy khi scene không được phép, sau khi prompt xong đối chiếu lại **quyền, owner và intent** trước khi start. Nếu user chuyển sang màn khác trong lúc prompt đang mở, không start camera khi callback trở về.

### 15.2. Serial queue cho AVCaptureSession

~~~swift
import AVFoundation
import Foundation

final class CameraSessionLease {
    private let session = AVCaptureSession()
    private let sessionQueue = DispatchQueue(
        label: "org.example.notebook.camera.session"
    )
    private var runningRequested = false

    // Gọi bởi coordinator sau khi permission và owner đã hợp lệ.
    func setWanted(_ wanted: Bool) {
        sessionQueue.async { [weak self] in
            guard let self else { return }
            self.runningRequested = wanted
            if wanted && !self.session.isRunning {
                // Session đã được cấu hình hợp lệ trong sessionQueue.
                self.session.startRunning()
            } else if !wanted && self.session.isRunning {
                self.session.stopRunning()
            }
        }
    }

    func stop() {
        setWanted(false)
    }
}
~~~

Đây là **skeleton**: `AVCaptureSession` chưa có input/output, permission, interruption handling, error reporting, PreviewLayer, queue shutdown hay generation token. Nó minh họa một nguyên tắc quan trọng: `startRunning()` có thể **block**, nên không gọi trực tiếp trên main thread/SwiftUI `body`. Production cần cấu hình `beginConfiguration()/commitConfiguration()` và `startRunning()/stopRunning()` trên một serial queue phù hợp, theo dõi `AVCaptureSessionRuntimeError`/interruption notifications và tránh cấu hình đồng thời với start.

`weak self` tránh giữ resource owner vô hạn bởi queue block, nhưng **không thay cleanup**. Với các callback bất đồng bộ sau await, cần kiểm tra generation và đóng resource cũ nếu phiên đã bị hủy.

### 15.3. SwiftUI scenePhase và view visibility

~~~swift
import SwiftUI

@MainActor
final class CameraScreenCoordinator: ObservableObject {
    private var viewVisible = false
    private var sceneActive = false
    private let camera = CameraSessionLease()

    func setViewVisible(_ visible: Bool) {
        viewVisible = visible
        reconcile()
    }

    func setSceneActive(_ active: Bool) {
        sceneActive = active
        reconcile()
    }

    private func reconcile() {
        // Trong mã thật: thêm permission, user intent,
        // hardware availability và generation validation.
        camera.setWanted(viewVisible && sceneActive)
    }
}

struct CameraScreen: View {
    @Environment(\.scenePhase) private var scenePhase
    @StateObject private var coordinator = CameraScreenCoordinator()

    var body: some View {
        Text("Camera preview thuộc màn hiện tại")
            .onAppear {
                coordinator.setViewVisible(true)
                coordinator.setSceneActive(scenePhase == .active)
            }
            .onDisappear {
                coordinator.setViewVisible(false)
            }
            .onChange(of: scenePhase) { _, newPhase in
                coordinator.setSceneActive(newPhase == .active)
            }
    }
}
~~~

Code dùng biến thể `onChange(of:)` hai tham số trên **iOS 17+**; với deployment target thấp hơn, chọn overload/cú pháp tương thích. Ví dụ **chưa đủ để chạy camera thật**, vì chưa có AVCaptureInput/Output hoặc UI preview và đã lược permission/user intent. Không nên cấu hình `CameraScreenCoordinator` tự start camera chỉ nhờ `onAppear` trong production; **thêm explicit intent và permission** vào `reconcile()`. Mẫu chỉ nhấn mạnh kết hợp **visibility + scene active**, không bắt `body` phải sở hữu session.

### 15.4. UIKit và scene owner

Với UIKit, `viewWillAppear/viewDidAppear` và `viewWillDisappear/viewDidDisappear` là tín hiệu hiển thị màn. `UIScene`/`scenePhase` là tín hiệu app/window. Nếu camera thực sự thuộc một `UIViewController`, dừng khi view không còn hoạt động và clean preview layer/output trong controller/adapter. Đừng chỉ nghe `UIApplication.didEnterBackgroundNotification` trên toàn process rồi nghĩ mọi cửa sổ iPad có cùng trạng thái.

### 15.5. Interruption không phải user đã hoàn thành

`AVCaptureSessionWasInterrupted`, runtime errors, camera device unavailable và permission revoked cần xử lý như **session interrupted**, không báo “đã chụp thành công”. Khi interruption kết thúc và user vẫn ở màn cùng intent hợp lệ, có thể thử resume theo policy; không tự resume nếu user đã rời màn hoặc đăng xuất.

## 16. iOS: Core Motion và việc dừng updates đúng thời điểm

Core Motion cung cấp `CMMotionManager` cho accelerometer/gyroscope/device motion và các API motion/fitness khác theo capability/policy. Đọc cảm biến liên tục phải có chủ sở hữu và stop rõ ràng.

### 16.1. Mẫu đo accelerometer

~~~swift
import CoreMotion
import Foundation

struct MotionSample {
    let x: Double
    let y: Double
    let z: Double
    let timestamp: TimeInterval
}

final class MotionLease {
    private let manager = CMMotionManager()
    private let deliveryQueue: OperationQueue = {
        let queue = OperationQueue()
        queue.maxConcurrentOperationCount = 1
        return queue
    }()

    func start(onSample: @escaping (MotionSample) -> Void) -> Bool {
        guard manager.isAccelerometerAvailable else { return false }
        guard !manager.isAccelerometerActive else { return true }

        manager.accelerometerUpdateInterval = 1.0 / 20.0
        manager.startAccelerometerUpdates(to: deliveryQueue) {
            data, error in
            guard error == nil, let data else { return }

            onSample(
                MotionSample(
                    x: data.acceleration.x,
                    y: data.acceleration.y,
                    z: data.acceleration.z,
                    timestamp: data.timestamp
                )
            )
        }
        return true
    }

    func stop() {
        manager.stopAccelerometerUpdates()
    }
}
~~~

Mẫu này chỉ minh họa start/stop, chưa khóa concurrency hoặc xử lý stale delivery. Handler trên `OperationQueue` có thể đến sau `stopAccelerometerUpdates()` do event đã xếp hàng; **kiểm tra session generation và chuyển UI updates về MainActor/main thread**. Với gyroscope/device motion, dùng `isGyroAvailable`/`isDeviceMotionAvailable` và `startGyroUpdates`/`startDeviceMotionUpdates` tương ứng. Không giả định tất cả thiết bị có mọi sensor.

### 16.2. Timestamp và tần suất

`CMAccelerometerData.timestamp` là một thời gian tương đối theo hệ thống, **không phải Unix epoch**. Không lưu trực tiếp như thời gian hiện tại của báo cáo mà không chuyển đổi/time-base rõ. `accelerometerUpdateInterval = 1/20` là **mong muốn khoảng 20 Hz**, không cam kết đúng 20 samples/giây. Nếu muốn lưu toàn bộ dữ liệu đo, không dùng throttling UI làm nguồn dữ liệu duy nhất.

### 16.3. Scope theo scene

Nếu màn đo rung động không còn hiển thị hoặc scene chuyển background, với use case live UI nên `stopAccelerometerUpdates()`. Không trông chờ `deinit`; một ViewModel/coordinator có thể vẫn được retain trong navigation state. Với ứng dụng đo chuyên dụng được cho phép thu nền, cần xét tài liệu Core Motion/background modes/OS policy cho loại dữ liệu tương ứng, **không tự giả định mọi `start...Updates` được chạy nền**.

### 16.4. Không phải mọi Motion API đều không cần permission

Gia tốc kế thông dụng và một số thiết bị motion khác không có cùng permission model với camera/microphone, nhưng các APIs về **Motion & Fitness**, như step counting/activity recognition, có thể cần `NSMotionUsageDescription` và authorization/settings theo thiết bị/OS. Kiểm tra **đúng API** trước khi tuyên bố “cảm biến không cần quyền”. Không tự chuyển `CMMotionManager` sang `CMPedometer` mà bỏ privacy review.

## 17. iOS: Core Location và CLLocationManager theo owner

### 17.1. Một fix và tracking liên tục khác nhau

Đối với LOC trong sổ tay hiện trường, user chỉ muốn gắn vị trí một lần. `CLLocationManager.requestLocation()` là lựa chọn phù hợp hơn gọi `startUpdatingLocation()` liên tục. Nếu dùng continuous tracking vì một business feature riêng, phải gọi `stopUpdatingLocation()` khi phiên kết thúc.

~~~swift
import CoreLocation
import Foundation

final class OneShotLocationOwner: NSObject,
    CLLocationManagerDelegate {

    private let manager = CLLocationManager()
    private var activeRequestId: UUID?
    var onFix: ((CLLocation) -> Void)?
    var onFailure: ((Error) -> Void)?

    override init() {
        super.init()
        manager.delegate = self
    }

    func requestOneFix() {
        guard manager.authorizationStatus == .authorizedWhenInUse
                || manager.authorizationStatus == .authorizedAlways
        else {
            return // Coordinator phân loại thiếu quyền ở UI.
        }
        activeRequestId = UUID()
        manager.requestLocation()
    }

    func cancel() {
        activeRequestId = nil
        manager.stopUpdatingLocation()
    }

    func locationManager(
        _ manager: CLLocationManager,
        didUpdateLocations locations: [CLLocation]
    ) {
        guard activeRequestId != nil,
              let fix = locations.last else { return }
        activeRequestId = nil
        onFix?(fix)
    }

    func locationManager(
        _ manager: CLLocationManager,
        didFailWithError error: Error
    ) {
        guard activeRequestId != nil else { return }
        activeRequestId = nil
        onFailure?(error)
    }
}
~~~

**Giới hạn của ví dụ:** một lần `requestLocation()` không cung cấp cancellation token có semantics giống mọi network task; `stopUpdatingLocation()` chủ yếu áp dụng continuous updates, không có lời hứa hủy được một one-shot system request đã dispatch. `activeRequestId` được dùng để **bỏ callback muộn** sau `cancel()`. Trong production phải thực thi owner state trên serial executor/MainActor, giữ manager/delegate sống đủ lâu và thực hiện timeout/hardware availability. Khi muốn có nhiều requests nối tiếp, dùng ID/generation để tránh callback của lượt trước bị hiểu nhầm như lượt mới; bản mẫu chỉ minh họa một request tại một thời điểm.

### 17.2. Permission scope và location quality

`authorizedWhenInUse` khác `authorizedAlways`, và cả hai còn có `accuracyAuthorization` full/reduced trên iOS hỗ trợ. Một fix có thể:

- Không đến vì user tắt Location Services hoặc GPS không xác định được.
- Có `horizontalAccuracy` âm (không hợp lệ) hoặc lớn hơn ngưỡng nghiệp vụ.
- Có timestamp cũ, không còn phù hợp hiện trường.
- Có reduced accuracy theo lựa chọn người dùng.

Trong ứng dụng sổ tay chỉ cần tên khu vực, hãy chấp nhận reduced accuracy hoặc cho nhập tay. **Không yêu cầu Always/background chỉ vì `requestLocation()` có thể chậm**.

### 17.3. Không giữ manager cập nhật vị trí nền khi màn đóng

Nếu business feature thực sự cần tiếp tục route tracking, owner là **hành trình đang chạy**, cần Background Modes, `Always` hoặc điều kiện When In Use/background location phù hợp, UX/disclosure rõ và xử lý OS suspension. Không copy `startUpdatingLocation()` từ màn chọn vị trí rồi giữ mãi. Đặc biệt, user logout/đổi account phải dừng tracking theo policy ngay cả khi scene vẫn active.

### 17.4. Tách kết quả vị trí khỏi trạng thái màn

Khi đã lấy một fix và user nhấn **Dùng vị trí này**, repository lưu location trong draft theo account. Sau đó manager có thể được release. Người dùng mở lại báo cáo offline nên thấy **vị trí đã lưu**, không phải buộc bật GPS mới đọc được nội dung cũ.

## 18. iOS: microphone và AVAudioSession là tài nguyên chia sẻ

Microphone capture trên iOS dùng AVFoundation/AVFAudio theo feature. `AVAudioSession.sharedInstance()` là **audio session cấp ứng dụng**, không phải một object riêng tùy ý cho mỗi màn. Một màn ghi âm, video capture và playback có thể xung đột cách cấu hình category/mode.

### 18.1. Một phiên ghi âm đúng owner

~~~text
User chọn Record
  → check NSMicrophoneUsageDescription/record authorization
  → check scene/intent hiện hành
  → coordinator cấu hình AVAudioSession category/mode
  → tạo AVAudioRecorder hoặc capture pipeline
  → start, xác nhận recorder thực sự Recording
  → hiển thị thời gian/nút dừng/indicator rõ
  → user Stop hoặc app interruption
  → stop recording, release file handle
  → kiểm tra file và persist trong private storage
  → quản lý trạng thái audio session cho các feature khác
~~~

Không gọi `AVAudioSession.setActive(false)` vô điều kiện trong bất kỳ màn nào nếu một chức năng playback/call khác vẫn có owner hợp lệ. Nên có một **audio-session policy/coordinator** biết hoạt động nào đang giữ audio focus/session.

### 18.2. Audio interruption

Cuộc gọi, Siri, thiết bị Bluetooth audio đổi đường truyền và việc app rời foreground có thể gián đoạn recording. Nghe `AVAudioSession.interruptionNotification`/route-change notifications phù hợp để:

- Ghi state `Interrupted`/`Paused` theo business policy.
- Không tiếp tục ghi âm vô hình sau khi interruption hết nếu user đã rời màn.
- Stop/release recorder đúng API và cleanup partial files.
- Chỉ thông báo “Đã lưu âm thanh” sau khi output hợp lệ và metadata commit.

Một permission grant microphone **không chứng minh** AVAudioSession được activate hoặc recorder đang ghi.

### 18.3. Ghi nền là một tính năng khác, không phải mặc định

Background audio mode có thể hỗ trợ những chức năng âm thanh được phép, nhưng không phải lời hứa “đã cấp microphone thì luôn ghi được”. Với ghi chú 30 giây ở màn đang tương tác, mặc định dừng khi owner không còn hợp lệ. Nếu có background recording thực sự, cần entitlement/background modes, privacy disclosure, UI báo đang ghi và kiểm thử app suspension/interruption theo quy định hiện hành.

### 18.4. Audio session và tài nguyên được chia sẻ giữa scenes

Trên iPad, có thể có hai scenes, mỗi scene muốn ghi âm. Vì `AVAudioSession` ở mức ứng dụng, **không được cho mỗi scene tự thay category và stop âm thanh của scene khác**. Một coordinator cấp app nên quyết định khi nào cho phép capture, ưu tiên theo user intent và thông báo khi tài nguyên đang bận.

## 19. iOS: CoreBluetooth và quyền sở hữu scan/connection

CoreBluetooth dùng `CBCentralManager` khi ứng dụng tìm và giao tiếp với peripheral. `CBCentralManagerDelegate` phản hồi trạng thái radio, discovery và connection; các callbacks có thể đến sau khi màn rời đi, vì vậy `stopScan()` và generation guard đều quan trọng.

### 19.1. Không bắt đầu scan trước khi central powered on

~~~swift
import CoreBluetooth
import Foundation

final class BluetoothDiscoveryOwner: NSObject,
    CBCentralManagerDelegate {

    private var central: CBCentralManager!
    private var wantsScan = false
    private var currentGeneration: UInt64 = 0
    var onDiscovered: ((CBPeripheral) -> Void)?

    override init() {
        super.init()
        central = CBCentralManager(
            delegate: self,
            queue: .main
        )
    }

    func start() {
        wantsScan = true
        currentGeneration += 1
        reconcile()
    }

    func stop() {
        wantsScan = false
        currentGeneration += 1
        central.stopScan()
    }

    func centralManagerDidUpdateState(
        _ central: CBCentralManager
    ) {
        reconcile()
    }

    private func reconcile() {
        guard wantsScan,
              central.state == .poweredOn else {
            central.stopScan()
            return
        }
        if !central.isScanning {
            central.scanForPeripherals(
                withServices: nil,
                options: nil
            )
        }
    }

    func centralManager(
        _ central: CBCentralManager,
        didDiscover peripheral: CBPeripheral,
        advertisementData: [String: Any],
        rssi RSSI: NSNumber
    ) {
        guard wantsScan, central.state == .poweredOn else {
            return
        }
        onDiscovered?(peripheral)
    }
}
~~~

Mẫu hoạt động trên **main queue** để state không bị sửa từ nhiều thread; production nên thêm explicit **owner active**, permission/authorization, scan filters, scan timeout, callback correlation, weak delegate behavior, throttling và release policy. `currentGeneration` mới chỉ được tăng để minh họa; **phải thực sự gắn generation với mỗi async action** trong implementation nếu muốn ngăn callback cũ khác scan. Callback didDiscover không tự mang generation, nên nếu stop rồi start nhanh, cần quyết định cách phân biệt lô results trước/sau theo session và không hứa OS gắn token sẵn.

### 19.2. iOS Bluetooth permission và background modes

Sử dụng CoreBluetooth thường cần `NSBluetoothAlwaysUsageDescription` trong Info.plist trên các phiên bản iOS hiện đại. Trạng thái authorization và `CBCentralManager.state` là **hai điều kiện khác nhau**: quyền được cấp nhưng Bluetooth tắt vẫn không scan được. Background scanning/central role đòi các cấu hình `UIBackgroundModes`/capabilities và behavior đặc thù của iOS; ngay cả khi bật, scan có thể bị throttled và OS **không hứa callback ngay lập tức**.

Một app chỉ tìm cảm biến khi user mở màn không cần background Bluetooth mặc định. Nếu sản phẩm cần tiếp tục đo trong một **phiên monitoring** rõ ràng, ownership chuyển sang device session/coordinator được phép chạy nền; màn chỉ là UI quan sát.

### 19.3. Connection lifecycle

`central.connect(peripheral, options:)` và delegate `didConnect`/`didFailToConnect`/`didDisconnectPeripheral` là state transitions bất đồng bộ. Khi không cần nữa, `cancelPeripheralConnection(peripheral)` theo policy; cleanup delegate/data subscriptions và scene owner. Không giữ `CBPeripheral` trong một view state rồi để UI recreation tạo thêm central manager không cần thiết.

### 19.4. State restoration của CoreBluetooth không có nghĩa session bất tử

iOS có cơ chế CoreBluetooth state preservation/restoration cho use cases/cấu hình hỗ trợ. Nó không bảo đảm mọi callback/connection được phục hồi sau **mọi kiểu termination**; nếu sản phẩm dùng, phải lập trình restore identifier/delegate và xác nhận user/session vẫn hợp lệ. Không bật restoration identifier chỉ để “có vẻ chạy background” mà thiếu test.

## 20. iOS: NFC reader session gắn với thao tác foreground

Core NFC ví dụ `NFCNDEFReaderSession`/`NFCTagReaderSession` phục vụ tác vụ đọc NFC trong điều kiện thiết bị hỗ trợ. API yêu cầu **entitlement/capability** và `NFCReaderUsageDescription` trong Info.plist; quyền, phiên đọc và các giao thức tag hỗ trợ có giới hạn theo OS/thiết bị.

### 20.1. Reader session có begin và invalidate

~~~swift
import CoreNFC

final class NfcScanCoordinator: NSObject,
    NFCNDEFReaderSessionDelegate {

    private var session: NFCNDEFReaderSession?

    func begin() {
        guard NFCNDEFReaderSession.readingAvailable,
              session == nil else { return }

        let next = NFCNDEFReaderSession(
            delegate: self,
            queue: nil,
            invalidateAfterFirstRead: true
        )
        session = next
        next.begin()
    }

    func stop() {
        session?.invalidate()
        session = nil
    }

    func readerSession(
        _ session: NFCNDEFReaderSession,
        didDetectNDEFs messages: [NFCNDEFMessage]
    ) {
        // Chỉ nhận dữ liệu cho phiên/owner còn hợp lệ,
        // xử lý payload đúng định dạng, không log raw tag data.
    }

    func readerSession(
        _ session: NFCNDEFReaderSession,
        didInvalidateWithError error: Error
    ) {
        if self.session === session {
            self.session = nil
        }
        // Phân loại cancel, timeout, không hỗ trợ hoặc lỗi thật.
    }
}
~~~

`NFCNDEFReaderSession` dùng cho **NDEF**, không cho mọi giao thức NFC. Các session có thể tự hết hạn hoặc bị hệ thống invalidated. Delegate callback có thể thực hiện trên queue do API cung cấp, nên **đồng bộ hóa state/dispatch về MainActor nếu UI cần cập nhật**. Với người dùng rời màn, gọi `invalidate()` theo policy và bỏ callback đến muộn. Không giữ reader hoạt động ở background chỉ vì người dùng từng bấm “Đọc thẻ”.

## 21. Xử lý concurrency, cancellation và tài nguyên đến muộn

### 21.1. Hai race cần kiểm thử riêng

**Race A — Acquire xong sau khi owner chết:**

~~~text
t0  User mở camera.
t1  Async permission/provider/device acquisition bắt đầu.
t2  User Back, owner invalidated.
t3  Async acquisition trả camera/session.
t4  Adapter phải close/unbind, KHÔNG phát Active.
~~~

**Race B — Kết quả phiên trước vào phiên sau:**

~~~text
t0  User bắt đầu BLE scan session S1.
t1  User Stop S1 và lập tức Start session S2.
t2  Một callback cũ của S1 tới muộn.
t3  Không được gán callback S1 cho kết quả S2 nếu
    adapter có thể phân biệt/đã invalidated stream.
~~~

Đối với các SDK callback **không mang token phiên**, khó chứng minh một event cụ thể thuộc S1 hay S2. Khi cần bảo đảm không trộn, có thể **đợi cleanup S1 hoàn tất trước khi start S2**, dùng adapter/queue riêng và hợp đồng generation ở tầng kết quả. Chỉ tăng một biến generation chung rồi kiểm tra bên callback **chưa đủ** nếu callback của S1 không được gắn snapshot generation tại lúc đăng ký.

### 21.2. Bảo đảm cleanup dưới dạng lease

Một thiết kế tổng quát:

~~~text
ResourceLease:
  leaseId
  ownerId (destination/scene/workflow)
  accountId nếu kết quả gắn business record
  state
  releaseRequested

acquire(owner):
  assert owner permitted
  acquire hardware
  if owner stale:
    release acquired handle immediately
  else:
    publish Active

release(leaseId):
  mark invalid first
  cancel subscription/task if supported
  stop native source
  unregister callbacks
  close resources when appropriate
  publish Released
~~~

**Invalidate trước khi release** giúp callback đang trên đường về không còn quyền đổi state. Nếu native `stop()`/`close()` trả lỗi, coordinator vẫn cần cập nhật trạng thái và xử lý cleanup residual; đừng để UI mắc ở `Stopping` mãi.

### 21.3. Structured concurrency và scope

| Công việc | Scope phù hợp | Lý do |
|---|---|---|
| Quan sát accelerometer phục vụ một màn Compose. | `repeatOnLifecycle` của destination. | Khi stop, Flow collector cancel → unregister. |
| Lấy một tọa độ lúc user bấm. | User-intent job thuộc destination. | Hủy/lọc callback khi màn/intent hết hiệu lực. |
| Camera provider acquire. | Async task thuộc screen coordinator + generation. | Tránh bind muộn sau Back. |
| Upload ảnh đã lưu bền vững. | Repository/outbox/worker riêng theo account. | Không cần giữ camera hoặc UI screen. |
| iOS live motion update. | MotionLease thuộc view/scene. | Stop khi scene không active. |
| iOS Bluetooth connection cho workflow nhiều màn. | Device session owner ở phạm vi workflow. | Màn chuyển mà kết nối vẫn có mục đích. |

### 21.4. Cancellation không rollback kết quả nghiệp vụ

Hủy camera capture có thể xảy ra khi framework đã chụp nhưng chưa trả callback; hủy location request có thể không chặn một callback đã queued. Nếu một file đã được viết, phải quản lý file orphan/metadata và quyết định **giữ hay xóa** theo user intent. Nếu server upload đã thực hiện, dừng UI task không đồng nghĩa server rollback. Phân tách **resource session cancellation** khỏi **durable business transaction cancellation**.

### 21.5. Thứ tự cleanup

Một thứ tự thường hữu ích, cần điều chỉnh theo SDK:

1. Đánh dấu operation không còn current.
2. Ngừng phát callback mới hoặc unsubscribes.
3. Hủy task/flow requests nếu hỗ trợ.
4. Stop/unbind hardware.
5. Release callbacks, surface, executor, recorder/file handles.
6. Persist/cleanup kết quả tạm theo policy.
7. Phát trạng thái `Released`/`Interrupted` cho UI owner còn tồn tại.

Nếu dừng resource trước khi invalidating callback và callback tới giữa chừng, UI có thể nhận một sample cuối; vì vậy **generation guard cần thiết ở cả acquire và result delivery**.

## 22. Ranh giới foreground/background và chính sách hệ điều hành

### 22.1. Cần hỏi: tính năng tiếp tục khi nào?

| Mục tiêu sản phẩm | Scope đúng | Khả năng nền |
|---|---|---|
| Xem preview camera khi đang mở CameraScreen. | Screen active. | Dừng khi rời màn/owner không còn hợp lệ. |
| Ghi chú audio 30 giây trong màn Record. | User recording session, mặc định foreground. | Dừng/cleanup theo policy khi app không còn được phép. |
| Đo gia tốc realtime trên dashboard. | Live dashboard. | Dừng sampling khi màn không active, trừ explicit session được hỗ trợ. |
| Lấy một vị trí cho báo cáo. | One-shot request. | Không cần tracking nền. |
| BLE scan tìm sensor rồi chọn. | Discovery screen. | Scan dừng sau chọn/Back, không nền. |
| Theo dõi hành trình/sức khỏe đã được user bật. | Mission/workout session. | Có thể cần service/background mode/permission riêng, không suy từ màn UI. |
| Upload ảnh sau khi chụp. | Durable outbox. | WorkManager/background URLSession theo OS, **không cần camera tiếp tục chạy**. |

### 22.2. Android background limitations

Android có các ràng buộc riêng cho camera/microphone location while-in-use permissions, foreground service types, starting FGS from background, background location, BLE scan và sensor sampling. Các hạn chế thay đổi theo **OS version, targetSdkVersion, loại foreground service và ngoại lệ được cấp**. Không có một thủ thuật chung “khai báo `FOREGROUND_SERVICE` là xong”.

Nếu app thật sự cần tác vụ dài hạn:

1. Có user intent và reason minh bạch, không chỉ vì tiện lập trình.
2. Xác định resource owner độc lập với màn hình.
3. Khai báo permission/manifest/service type đúng loại.
4. Bắt đầu trong điều kiện OS cho phép, với notification/UX phù hợp.
5. Dừng khi hoàn tất/logout/quyền thay đổi; xử lý process death đúng.
6. Test trên target OS/SDK thật, battery saver và device manufacturer restrictions.

### 22.3. iOS background/suspension

iOS có Background Modes và các cơ chế riêng cho audio, location, BLE, background URLSession và một số tác vụ khác. **Scene chuyển background không đồng nghĩa app tiếp tục được chạy tùy ý**. OS có thể suspend process, trì hoãn callback và hạn chế scan/updates. Một feature cần tiếp tục qua màn khác nhưng vẫn foreground **không tự động** đủ điều kiện chạy background sau khi người dùng khóa máy.

Đối với camera preview hoặc NFC reader, mặc định dừng khi UI không còn phù hợp. Với audio/location workout/monitoring được phép, cần session owner, entitlement/background configuration, privacy disclosure và test đúng OS; không tự gắn cùng một `.backgroundTask` vào mọi sensor mà mong tiếp tục.

### 22.4. Vòng đời của tác vụ nền không nên phụ thuộc một Composable/SwiftUI View

Nếu việc **upload ảnh đã được ghi bền vững** phải tiếp tục sau khi user rời CameraScreen, repository/outbox/background transfer sở hữu payload. Screen chỉ quan sát trạng thái. Điều đó **không yêu cầu giữ camera/mic mở** và không được gắn một callback camera sau khi screen dispose để tiếp tục thu data.

### 22.5. Phân biệt OS bị dừng và resource leak

OS có thể tắt/cắt API do policy, quyền hoặc hạn chế nền ngay cả khi app gọi đúng lifecycle. Khi đo:

- **Resource leak**: app vẫn giữ listener/capture session dù owner không còn hợp lệ.
- **Expected suspension**: app đã thiết kế session nền nhưng OS trì hoãn hoặc tạm dừng trong giới hạn.
- **User deny/revoke**: OS không cho truy cập, không phải lỗi memory leak.
- **Hardware unavailable**: camera/bt/sensor không có hoặc bị chiếm.

Đừng viết retry loop vô hạn để “chữa” một OS restriction; phân loại nguyên nhân và có UX phản hồi.

## 23. Nhiều màn hình, nhiều cửa sổ và cạnh tranh phần cứng

### 23.1. Một màn không đồng nghĩa một process

Trên Android, navigation có thể giữ nhiều destinations trong back stack; trên iPadOS nhiều scenes có thể cùng hiển thị. Một tài nguyên như accelerometer có thể cho nhiều listeners, nhưng camera/microphone/audio session hoặc một BLE device connection có thể cần coordination chặt.

| Tình huống | Quyết định ownership |
|---|---|
| CameraScreen A bị che bởi NotesList. | Không giữ camera vì Activity còn visible; owner theo destination. |
| Hai panes cùng muốn accelerometer preview. | Có thể chia sẻ một stream với reference count, hoặc mỗi pane đăng ký nếu chấp nhận chi phí. |
| iPad window A muốn camera, window B đã mở camera. | Có resource arbiter: ưu tiên/từ chối/đổi owner rõ, không silently stop B. |
| BLE scan chuyển thành màn đọc GATT. | Dừng scan; chuyển connection owner sang device workflow nếu cần. |
| Một app đang ghi audio, màn B phát âm thanh. | Audio session policy cấp app, không cho mỗi màn tùy ý đổi category/interrupt. |
| User đổi account khi sensor đang gắn dữ liệu báo cáo. | Invalidate operations thuộc account cũ và cleanup, không gắn data sang account mới. |

### 23.2. Lease/ref-count nếu thật sự có nhiều observers

Nếu nhiều màn muốn nghe **một stream accelerometer**, coordinator có thể dùng reference counting:

~~~text
subscribe(owner A) → count=1 → register native listener
subscribe(owner B) → count=2 → không register listener thứ hai
unsubscribe(A)   → count=1 → tiếp tục cho B
unsubscribe(B)   → count=0 → unregister native listener
~~~

Phải có **unique owner tokens** để double-unsubscribe không làm count âm, owner stale không giữ lease mãi và process death/scene teardown được xử lý. Không dùng ref-count bừa cho camera khi hai màn cần cấu hình không tương thích hoặc dữ liệu nhạy cảm; cần **arbitration** và user-visible behavior.

### 23.3. Đồng thời sở hữu và trả tài nguyên

Với phần cứng ít chia sẻ:

~~~mermaid
flowchart TD
    A[Screen A requests Camera] --> ARBITER[Camera owner arbiter]
    B[Screen B requests Camera] --> ARBITER
    ARBITER --> FREE{Có lease hợp lệ?}
    FREE -->|Không| GRANT[Grant lease cho owner còn active]
    FREE -->|Có| POLICY{Policy chuyển quyền?}
    POLICY -->|Không| BUSY[Báo Camera đang bận]
    POLICY -->|Có, có consent/ưu tiên hợp lệ| HANDOFF[Stop A, wait release, rồi cấp B]
    HANDOFF --> GRANT
    GRANT --> R[Session native CameraX / AVCaptureSession]
    R --> RELEASE[Owner stop, release resource]
~~~

Không cấp phiên B **trước khi A thực sự release** nếu native API có khả năng tranh chấp. `stopRequested` và `released` không phải cùng trạng thái. Khi handoff, callback A về trễ không được thay UI B.

### 23.4. Rotation và view recreation

Android CameraX có thể gắn một owner qua configuration changes và view mới có `PreviewView` mới. Cần rebind preview surface/owner đúng API và giải phóng tham chiếu view cũ. iOS tương tự với `AVCaptureVideoPreviewLayer`/scene. Đừng chuyển `PreviewView` hoặc `AVCaptureVideoPreviewLayer` của màn cũ sang ViewModel singleton mà không hiểu lifecycle surface.

### 23.5. User rời màn đúng lúc permission dialog đang mở

Permission prompt có thể tạm thay focus/lifecycle. Nếu chỉ dựa vào `onPause()` để xóa **mọi intent** mà không phân biệt OS dialog vs user Back, UX có thể bị hỏng; nhưng nếu giữ intent vô hạn, callback permission sẽ mở phần cứng ở màn khác.

Giải pháp là **pending intent có identity + owner**: sau grant, chỉ tiếp tục nếu destination/scene vẫn phù hợp và user intent chưa bị hủy. OS permission trở thành state cập nhật, **không ép feature start nếu owner đã cũ**.

## 24. Năng lượng, hiệu năng và riêng tư liên quan trực tiếp lifecycle

### 24.1. Thiết kế sampling theo câu hỏi sản phẩm

| Tài nguyên | Lựa chọn giảm chi phí |
|---|---|
| Accelerometer/gyro | Chọn sampling interval đủ dùng; conflate UI preview khi được phép mất mẫu; unregister khi inactive. |
| Camera preview/analysis | Chỉ bind use cases cần thiết; không phân tích mọi frame bằng model nặng khi không cần; đóng ImageProxy. |
| Microphone | Ghi đúng khoảng user chọn; stop/release audio session; giảm ghi file trung gian không cần. |
| Location | Dùng one-shot khi cần 1 fix; coarse/balanced accuracy nếu đủ; stop continuous updates. |
| BLE | Scan filters, scan timeout, dừng khi kết nối; không aggressive scan liên tục. |
| NFC | Reader mode/session chỉ trong tương tác foreground; invalidate sau kết quả/hủy. |

### 24.2. UI frame rate khác sensor sample rate

Giả sử cảm biến phát 100 samples/giây nhưng UI chỉ render khoảng vài chục FPS. Dùng một `StateFlow`/`@Published` update mỗi sample có thể tạo recomposition/SwiftUI invalidation quá nhiều. Một pipeline tốt có thể:

~~~text
Native sensor stream (100 Hz, nếu OS cung cấp)
    ├── Recording pipeline: lưu đủ mẫu với timestamp nếu nghiệp vụ yêu cầu
    └── Preview pipeline: sample/conflate cho UI ở rate hợp lý
~~~

Đừng áp `sample(200ms)` lên **nguồn ghi dữ liệu đo chính** nếu yêu cầu lưu mọi mẫu. Cũng đừng trộn timestamps sensor với wall clock không có phép chuyển đổi.

### 24.3. Đo để tìm rò rỉ

Cần quan sát trước và sau khi rời màn:

- Có bao nhiêu `SensorEventListener`/CMMotion subscriptions còn active?
- Camera session/preview use cases còn bind và indicator camera còn sáng không?
- BLE scan có ngừng, radio power usage thay đổi theo kịch bản không?
- Location updates còn gọi callback ngoài phiên không?
- Audio recorder và indicator microphone đã dừng chưa?
- Có bao nhiêu callback từ generation cũ bị bỏ qua?
- Battery/CPU/network usage có giảm sau khi chuyển màn không?

Một test chỉ assert `screenGone=true` chưa chứng minh adapter đã gọi `unregisterListener/stopScan/stopRunning`.

### 24.4. Quyền riêng tư: dữ liệu thu thập là tài sản có vòng đời riêng

Sau khi tắt camera/microphone/location, dữ liệu **đã lưu** vẫn tồn tại theo repository/retention policy. Vì thế:

- Xóa tệp tạm lỗi, xử lý file orphan và dọn cache theo policy.
- Không log raw audio, camera frame, tọa độ chính xác, BLE address hay NFC tag ID.
- Chỉ lưu dữ liệu sensor gắn với báo cáo khi user đã chọn hoặc product policy cho phép.
- Backend kiểm tra account/report authorization; OS permission không cấp quyền truy cập tài khoản.
- Khi logout, dừng các resource operations thuộc user cũ và không để late callbacks ghi vào account mới.

### 24.5. Những giới hạn không nên che

Camera có thể bị thiết bị khác chiếm, sensor có thể không có trên thiết bị, OS có thể throttle BLE scan, iOS có thể suspend app. Hiển thị **Unavailable/Interrupted/BackgroundRestricted** đúng nguyên nhân, có nút thử lại phù hợp, thay vì thông báo chung “Không có quyền” hoặc tự chạy loop liên tục.

## 25. Kiểm thử vòng đời phần cứng theo tầng trách nhiệm

### 25.1. Không thể chỉ kiểm thử bằng UI

Một màn hình có thể biến mất đúng lúc nhưng sensor listener vẫn đăng ký. Ngược lại, OS có thể tự dừng camera do nền tảng mà app vẫn giữ một reference lỗi thời. Cần kiểm thử:

| Tầng | Thay thế/quan sát gì? | Chứng minh điều gì? |
|---|---|---|
| **State machine unit test** | Fake hardware adapter, deterministic lifecycle signals. | Start/stop idempotent, release on owner invalidation, stale result ignored. |
| **Repository test** | Fake file/DB/owner, local transactions. | File đã lưu không bị xóa vì camera stop; file tạm bị dọn đúng policy. |
| **Android integration** | LifecycleRegistry/Compose destination, fake SensorManager nếu thích hợp, CameraX test harness. | `repeatOnLifecycle`/`DisposableEffect` hủy upstream đúng lúc. |
| **Android device** | CameraX, SensorManager, BLE, Location, microphone, NFC phần cứng thật. | Resource thực sự đóng; permission/device availability/restrictions đúng. |
| **iOS unit/host tests** | Mock AVCapture/Motion/Location/BLE ports, scene signals. | Coordinator không start sau disappear, serial transitions đúng. |
| **iOS device/XCTest** | Capture session, CoreMotion, CoreBluetooth/CoreLocation, scene lifecycle. | Stop/cleanup và interruption handling theo OS thực. |
| **Performance/energy** | Profiler, battery/CPU metrics theo cùng kịch bản. | Không còn sampling/scanning sau khi UI inactive. |

Fake chứng minh logic ownership, nhưng **không chứng minh phần cứng/OS đã thực sự thả resource**. Ngược lại, camera indicator tắt trong một device test không chứng minh hết callback race; cần cả hai lớp.

### 25.2. Ma trận 26 ca kiểm thử

| Mã | Điều kiện/thiết bị | Hành vi bắt buộc |
|---|---|---|
| **T01** | Android Compose mở CameraScreen, chưa có permission. | Không bind camera trước grant; nếu denied có fallback. |
| **T02** | Android CameraScreen đang preview, user Back. | Unbind/stop theo owner; không giữ `PreviewView`/Activity cũ. |
| **T03** | Android camera provider future trả sau Back. | Token cũ bị loại, không mở camera ở màn mới. |
| **T04** | Android xoay máy khi CameraScreen active. | Preview rebinding đúng owner/surface; không leak view cũ. |
| **T05** | Android mở motion dashboard, sau đó chuyển NotesList. | `SensorEventListener` được unregister, callback UI cũ không còn cập nhật. |
| **T06** | Android tắt/bật dashboard nhiều lần. | Số register/unregister cân đối theo phiên, không double-registration. |
| **T07** | Android thiếu accelerometer. | UI báo Unavailable, không crash hoặc loop retry. |
| **T08** | Android gọi current location rồi Back trước khi fix có. | Cancel/invalidates intent; không tự gắn vị trí vào report khác. |
| **T09** | Android permission location chỉ coarse. | Lấy fix/địa điểm theo policy, không tự yêu cầu background/fine. |
| **T10** | Android RECORD_AUDIO granted, user dừng recorder. | Stop/release + kiểm tra file/DB, không báo lưu khi stop lỗi. |
| **T11** | Android mic bị revoke/interrupted giữa phiên. | Cleanup và trạng thái Interrupted, không tiếp tục thu. |
| **T12** | Android BLE scan user Back. | `stopScan` đúng callback, không còn discovery UI từ phiên cũ. |
| **T13** | Android BLE scan rồi chọn device. | Stop scan, GATT owner chuyển/giữ theo workflow đúng thiết kế. |
| **T14** | Android Bluetooth tắt hoặc permission revoked. | Stop/release, không reconnect vô hạn. |
| **T15** | Android NFC reader bật rồi rời màn. | `disableReaderMode`, tag callback cũ bị bỏ. |
| **T16** | iOS CameraScreen `scenePhase` active → background. | `AVCaptureSession.stopRunning` được schedule đúng queue; không thu lén. |
| **T17** | iOS camera permission trả muộn sau khi view disappear. | Không start session, không đẩy màn camera lên lại. |
| **T18** | iOS CMMotionManager updates rồi view disappear. | `stopAccelerometerUpdates` và bỏ callback queued. |
| **T19** | iOS motion sensor unavailable. | Unavailable, không giả dữ liệu hoặc crash. |
| **T20** | iOS CLLocationManager request rồi user hủy. | Không ghi fix đến muộn vào report khi owner đã hủy. |
| **T21** | iOS AVAudioSession interruption và recorder active. | Stop/pause theo policy, không báo ghi thành công nếu file lỗi. |
| **T22** | iOS CoreBluetooth scan khi `poweredOff`, sau đó `poweredOn`. | Không scan trước availability; start chỉ nếu user intent/owner còn đúng. |
| **T23** | iOS NFC user cancel/timeout. | Reader session invalidated, không tái mở tự động. |
| **T24** | Hai scenes/destinations tranh camera. | Arbiter chỉ grant phiên phù hợp, không silently cướp owner. |
| **T25** | U-17 logout, U-28 login khi callback cũ đến. | Không gắn data vào U-28, resource operation U-17 bị invalidated. |
| **T26** | OS/process kill không chạy callback cleanup cuối. | Khởi động lại không cho UI giả đang capture; đọc persisted draft/outbox, không dựa vào handle RAM. |

### 25.3. Kiểm thử race bằng fake có barrier

Pseudocode:

~~~text
fakeCamera.acquire() returns a controllable pending promise
owner = CameraScreen(session=CAM-11)
coordinator.start(owner)
assert fakeCamera.acquireCallCount == 1

coordinator.onOwnerStop(owner)   // Invalidate CAM-11
fakeCamera.completeAcquire(cameraHandleForCAM11)

assert cameraHandleForCAM11.closeCallCount == 1
assert coordinator.state != ActiveForCAM11
assert noCameraOpenedForCurrentOtherScreen
~~~

Không dùng `Thread.sleep(1000)` để cố tạo race. Test điều khiển **chính xác thứ tự sự kiện** qua fake scheduler/promise/barrier giúp kết quả lặp lại được. Test thêm hai lần `stop()` liên tiếp phải không double-close native handle.

### 25.4. Test Flow cleanup trên Android

Với `callbackFlow` bọc `SensorManager`:

~~~text
create a fake SensorManager/adapter counting registrations
collector starts at Lifecycle STARTED
assert registerCount == 1

move lifecycle to STOPPED
assert unregisterCount == 1

move lifecycle to STARTED again
assert registerCount == 2

remove destination / cancel job
assert unregisterCount == 2
~~~

Đây là **kỳ vọng của test fixture**, không phải kết quả máy thật. Nếu upstream Flow được chia sẻ với `shareIn` ở scope rộng, số register/unregister có thể khác; test phải khớp với owner policy và reference counting của kiến trúc thực.

### 25.5. iOS session queue và main-thread tests

Fake `AVCaptureSession` port có thể ghi lại `configure/start/stop` và queue/actor identity. Kiểm thử:

- `startRunning` không được gọi trực tiếp từ SwiftUI main rendering path.
- `stop` đến khi `start` đang pending vẫn làm phiên kết thúc hoặc release sau acquire.
- `scenePhase .inactive`/`background` chặn start mới theo policy.
- `scenePhase .active` **không tự start** nếu user đã hủy intent.
- Callback Core Motion/CoreBluetooth đến sau stop không được render vào scene khác.
- Với nhiều scenes, chỉ một owner hợp lệ sử dụng camera/audio theo policy arbiter.

### 25.6. Quan sát thực tế mà không log dữ liệu nhạy cảm

Một test report có thể ghi:

~~~text
case_code,resource,platform,event_type,result_type
T02,camera,android,owner_stop,released
T05,accelerometer,android,collector_cancel,unregistered
T12,ble_scan,android,navigate_away,stopped
T16,camera,ios,scene_background,stopped
T25,microphone,ios,account_switch,stale_ignored
~~~

Các dòng là **mẫu dữ liệu kỳ vọng**, chưa phải log đo. Chỉ cần loại resource, event và result; không ghi ảnh, mẫu gia tốc thô, GPS, BLE address, tag ID hoặc nội dung ghi âm vào log. Nếu thêm timing/identifier, tuân theo retention và privacy policy.

## 26. Bài thực hành: chọn owner cho phiên phần cứng trong sổ tay

### 26.1. Dữ kiện cố định của bài tập

Một ứng dụng thử nghiệm có hai tài khoản `U-17` và `U-28`. `U-17` đang làm báo cáo `REPORT-101`. Ứng dụng có các màn:

| Màn | Mục đích | Tài nguyên |
|---|---|---|
| **DeviceDiscovery** | Quét tìm cảm biến và chọn một thiết bị. | BLE scan; khi chọn thì có thể tạo GATT connection cho workflow. |
| **MotionDashboard** | Hiện rung động đang đo. | Accelerometer, giả định UI preview mong muốn **20 Hz**. |
| **CameraEvidence** | Chụp một ảnh minh chứng. | Camera preview và ImageCapture/AVCaptureSession. |
| **AudioNote** | Ghi âm ghi chú tối đa **30 giây**. | Microphone/recorder/audio session. |
| **ReportDetail** | Đọc nội dung đã lưu, bấm **Lấy vị trí**. | Một one-shot location request khi user bấm. |

Các giả định:

- Không có yêu cầu chạy camera, micro, BLE scan hoặc accelerometer **trong nền**.
- Chỉ `REPORT-101` của `U-17` được phép nhận dữ liệu trong các ca bài tập.
- Nếu capture thành công, app lưu file/metadata bằng **local repository**; upload là nghiệp vụ khác, không yêu cầu giữ resource phần cứng.
- Android dùng Navigation Compose, CameraX, SensorManager, BLE và location APIs phù hợp; iOS dùng SwiftUI/AVCaptureSession/Core Motion/CoreBluetooth/Core Location.
- Tần suất **20 Hz** là mục tiêu UI minh họa, không bảo đảm OS gửi đúng 20 mẫu/giây.
- Các ca phía dưới **độc lập**: mỗi ca có trạng thái ban đầu riêng, không cộng dồn tài nguyên từ ca trước.

### 26.2. Tám ca cần phân tích

| Ca | Bối cảnh | Điều cần làm rõ |
|---|---|---|
| **C1 — Sensor rời màn** | U-17 mở MotionDashboard rồi chuyển NotesList. | Listener được hủy vào lifecycle nào? Có còn gọi UI cũ không? |
| **C2 — Camera acquire muộn** | Màn CameraEvidence bắt đầu lấy provider, user Back trước khi provider trả. | Có được bind camera sau Back không? Cleanup thế nào? |
| **C3 — BLE scan → GATT** | User scan 15 giây, chọn sensor rồi sang màn đọc dữ liệu. | Scan có tiếp tục? Connection thuộc màn nào? |
| **C4 — Ghi âm gián đoạn** | User đang record, app background/scene inactive trước mốc 30 giây. | Recorder/session xử lý thế nào? File chưa commit ra sao? |
| **C5 — Vị trí một lần** | User nhấn Lấy vị trí, quay về danh sách trước khi có fix. | Callback về trễ có được gắn REPORT-101 không? |
| **C6 — Đổi tài khoản** | U-17 bắt đầu capture, logout; U-28 login trước callback. | Resource và dữ liệu gắn owner nào? |
| **C7 — Hai cửa sổ** | Trên thiết bị hỗ trợ, scene A đang dùng camera; scene B muốn camera. | Ai quyết định và làm sao tránh cướp tài nguyên? |
| **C8 — Process bị OS kill** | Local file đã commit, nhưng ViewModel/session phần cứng trong RAM mất. | Khởi động lại còn dữ liệu gì? Có tự mở camera/micro không? |

### 26.3. Các yêu cầu cần nộp

1. Vẽ **sơ đồ owner map** cho từng tài nguyên: screen scope, workflow scope, app/scene scope hoặc repository.
2. Với C1, xác định chọn `STARTED` hay `RESUMED` theo lý do sản phẩm; đặt `register/unregister` và đo số lần.
3. Với C2, vẽ timeline có generation token; chỉ ra bước phải release camera nếu acquire trả về muộn.
4. Với C3, phân biệt BLE scan và GATT connection, xác định nơi ownership được chuyển khi user chọn device.
5. Với C4, nêu state `Recording/Interrupted/Stopping/Released`, cách tránh nói “đã lưu” khi file lỗi.
6. Với C5, phân biệt one-shot location request và continuous location updates; cách bỏ callback stale.
7. Với C6, giải thích OS permission đã cấp không đồng nghĩa U-28 có quyền với REPORT-101.
8. Với C7, thiết kế policy cho camera arbiter khi hai scenes tranh cùng resource.
9. Với C8, phân biệt dữ liệu ở Room/private files và những thứ không sống qua process death.
10. Tạo **ma trận tối thiểu sáu test** gồm delayed acquire, double-stop, lifecycle stop, account switch, hardware unavailable và background.
11. Chọn **3 phép đo** chứng minh việc ngừng tài nguyên khi rời màn, không ghi raw sensor data.
12. Nêu một phương án nếu người dùng cần dùng thiết bị BLE **trên nhiều màn** mà không tiếp tục scan.

### 26.4. Sản phẩm đầu ra

Bài làm hợp lệ gồm sơ đồ ownership, state machine, bảng C1–C8 với **expected behavior**, test matrix và lý giải vì sao resource release **khác** data persistence. Không cần thiết bị hoặc server thật để nộp phần phân tích; nếu triển khai, ghi rõ OS/SDK/device và **kết quả đo thực tế**, không mặc định PASS từ thiết kế.

## 27. Hướng giải đối chiếu bài thực hành

### 27.1. Ownership map mẫu

| Tài nguyên | Owner được đề xuất | Khi nào phải ngừng | Dữ liệu còn tồn tại sau ngừng |
|---|---|---|---|
| Camera preview | CameraEvidence destination + platform adapter. | Back/stop/scene không cho phép; sau capture nếu không cần preview. | Ảnh đã lưu trong private files/DB. |
| Microphone | AudioNote recording session với explicit intent. | User stop, owner hết hợp lệ, interruption theo policy. | Audio file đã commit; file lỗi phải xử lý riêng. |
| Accelerometer live | MotionDashboard lifecycle subscription. | Destination dưới STARTED/RESUMED theo quyết định, hoặc user tắt. | Chỉ mẫu đã được lưu chủ đích, không phải màn preview tự động. |
| BLE scan | DeviceDiscovery screen. | User chọn device, timeout, Back, permission/adapter mất. | Device list snapshot tùy UI/cache policy. |
| BLE GATT | Device workflow session khi dùng qua nhiều màn. | Workflow kết thúc/owner logout/connection lỗi. | Measurements đã persist; không cần giữ scan. |
| One-shot location | Một command thuộc ReportDetail/REPORT-101. | Thành công, timeout, cancel/owner invalidated. | Vị trí đã được user xác nhận và persist. |
| Camera/audio tranh chấp | App-level/session arbiter khi nhiều scenes. | Khi lease được release hoặc policy chuyển owner. | Không đồng nhất media với resource handle. |

### 27.2. Kết quả đúng cho C1–C8

| Ca | Kết quả kỳ vọng |
|---|---|
| **C1** | Sensor listener ngừng khi destination dưới trạng thái chọn; `callbackFlow.awaitClose`/`DisposableEffect.onDispose` hủy đúng một lần theo lease. |
| **C2** | Invalidate generation trước; provider tương ứng trả muộn thì không bind hoặc release ngay, không tái mở CameraScreen. |
| **C3** | **Dừng BLE scan khi chọn device**. Nếu measurement cần tiếp qua màn khác, transfer GATT ownership sang workflow; không kéo scan theo. |
| **C4** | Recording ngừng hoặc chuyển theo explicit background policy (bài giả định **không hỗ trợ ghi nền**); stop/release an toàn, chỉ báo local saved nếu output valid + commit. |
| **C5** | Callback location cũ bị bỏ nếu owner/operation đã hết hiệu lực, không ghi tọa độ vào báo cáo khác. |
| **C6** | Invalidate U-17 operations, ngừng capture theo policy; permission OS không được dùng để gắn file U-17 vào U-28. |
| **C7** | Camera arbiter quyết định **Busy** hoặc handoff sau A release thực sự, có user-visible feedback và không cướp âm thầm. |
| **C8** | Resource handles và ViewModel RAM mất; ảnh/âm thanh đã commit còn trong storage theo policy. App không tự ghi âm/chụp ảnh khi cold start; đọc persisted drafts/outbox. |

### 27.3. Sơ đồ giải tham khảo

~~~mermaid
flowchart TD
    USER[User chọn CAM / SCAN / MOTION / AUDIO / LOC] --> OWNER[FeatureCoordinator tạo lease + owner token]
    OWNER --> CONDITIONS{Intent + owner + permission + hardware hợp lệ?}
    CONDITIONS -->|Không| FALLBACK[Unavailable/Denied + fallback]
    CONDITIONS -->|Có| ACQUIRE[Adapter acquire/start]
    ACQUIRE --> CURRENT{Token còn current?}
    CURRENT -->|Không| RELEASE[Stop/unregister/close native resource]
    CURRENT -->|Có| ACTIVE[Active: nhận sample/capture]
    ACTIVE --> ENDED{User stop / navigation / OS interruption?}
    ENDED -->|Có| INVALIDATE[Invalidate token trước]
    INVALIDATE --> RELEASE
    ENDED -->|Chưa| RESULT{Có kết quả cần lưu?}
    RESULT -->|Không| ACTIVE
    RESULT -->|Có| PERSIST[Repository ghi file/metadata theo account]
    PERSIST -->|Commit OK| SAVED[LocalSaved; đồng bộ là bước khác]
    PERSIST -->|Fail| ERROR[LocalSaveFailed; không báo success]
    SAVED --> RELEASE
    ERROR --> RELEASE
~~~

Lưu ý sơ đồ biểu diễn **tác vụ kết thúc sau kết quả được persist**; trong một implementation thực, có thể **release camera sớm rồi mới hoàn tất persist** vì repository giữ dữ liệu trung gian của riêng nó. Bắt buộc nhất là **không giữ resource chỉ để chờ upload** và không báo local saved nếu file/metadata chưa commit.

### 27.4. Phép đo xác nhận cleanup

Ba chỉ số phù hợp:

1. **Registration balance:** số `registerListener/startUpdates` và `unregisterListener/stopUpdates` tương ứng theo lease, không có active lease sau screen STOP/DESTROY.
2. **Active duration:** thời gian camera/microphone/BLE scan hoạt động so với thời gian user-intent/owner hợp lệ; không có hoạt động kéo dài bất thường sau Back.
3. **Stale callback handling:** số callback bị bỏ vì generation/owner cũ, không có callback đổi UI hoặc persist sang account mới.

Đo trong test/staging bằng event type/timing; không cần giữ raw media, tọa độ, BLE address hoặc sensor samples của người dùng để kiểm tra lifecycle.

### 27.5. Điểm đánh giá đề xuất

| Hạng mục | Trọng số minh họa |
|---|---:|
| Phân biệt đúng screen/workflow/app scope | 25% |
| Thiết kế start/stop/release và idempotency | 25% |
| Callback race/account ownership | 20% |
| Phân biệt hardware session với data persistence | 15% |
| Test matrix/telemetry không nhạy cảm | 15% |

Các trọng số là **gợi ý đánh giá**, không phải số đo chất lượng kỹ thuật thực tế. Bài làm có đầy đủ lời hứa cleanup nhưng không chứng minh được bằng test vẫn phải xem là **chưa kiểm chứng trên thiết bị**.

## 28. Những sai lầm thường gặp và hướng sửa

| Sai lầm | Hậu quả | Hướng sửa |
|---|---|---|
| Start camera/sensor trực tiếp trong Compose function. | Recomposition có thể lặp start/side effect. | Đặt acquire ở coordinator/LaunchedEffect/DisposableEffect có owner rõ; không ở thân render. |
| Chỉ release phần cứng trong `Activity.onDestroy()`. | `onDestroy` có thể không chạy trong process death; màn đã ngừng lâu trước đó. | Stop ở lifecycle phù hợp, release ở owner disposal, OS kill có recovery data. |
| Scope camera theo Activity khi chỉ thuộc một destination. | Camera còn chạy trên màn khác trong cùng Activity. | Dùng destination/NavBackStackEntry lifecycle + user intent. |
| Cho rằng ViewModel `onCleared` chạy mỗi lần màn bị che. | Listener có thể còn hoạt động vì ViewModel ở back stack. | Stop khi owner xuống dưới trạng thái đã chọn; `onCleared` chỉ cleanup bổ sung. |
| Giữ Activity/PreviewView trong singleton/ViewModel. | Leaks sau configuration change. | Adapter rebind vào owner/view/surface mới; không retain view cũ. |
| CameraX bind thành công nên không cần đóng analyzer image. | Preview/analysis bị stall vì `ImageProxy` chưa `close()`. | Đóng trong `finally` sau mỗi frame. |
| Không kiểm tra token sau camera provider `await`. | Camera bật lại sau Back. | Validate generation và release handle nếu owner stale. |
| Gọi `unbindAll` để dừng một màn. | Vô tình dừng use cases của owner khác. | Unbind đúng use cases/lease theo policy. |
| Dùng `SensorManager.SENSOR_DELAY_FASTEST` cho mọi UI. | Tốn pin, nhiều callback, không cần thiết. | Chọn sampling rate theo UX; tách UI preview và raw recording. |
| Quên `unregisterListener` khi Fragment view bị hủy. | Callback vào view null, leak và tốn pin. | `viewLifecycleOwner.repeatOnLifecycle` hoặc adapter cleanup trong `onDestroyView`. |
| Dùng `repeatOnLifecycle` với hot singleton Flow nhưng nghĩ đã stop phần cứng. | UI collector ngừng, sensor upstream vẫn chạy. | Ràng buộc upstream subscription vào native registration hoặc ref-count owner. |
| Lưu raw `SensorEvent`/`CMAccelerometerData` object dùng sau. | Dữ liệu có thể bị reuse/mismatch concurrency. | Copy sample fields/timestamps ngay, lưu kiểu immutable. |
| Coi timestamp cảm biến là Unix epoch. | Sai mốc thời gian khi lưu báo cáo. | Xác định clock domain, quy đổi có kiểm chứng. |
| Dùng continuous location updates chỉ để lấy một fix. | Tiếp tục đọc GPS và tốn pin sau khi đã có vị trí. | One-shot API hoặc remove updates ngay sau result/cancel. |
| Có permission nên luôn có GPS fix. | Gắn tọa độ null/cũ/sai accuracy. | Kiểm tra provider, freshness và accuracy, fallback nhập tay. |
| Dùng `stopUpdatingLocation` rồi coi request/callback không thể đến muộn. | Late callback sửa report không còn active. | Operation ID + owner guard, cả khi API cancel. |
| BLE scan không stop khi user chọn thiết bị. | Radio chạy vô ích sau khi đã kết nối. | Scan lifecycle riêng với GATT lifecycle. |
| Reconnect GATT vô hạn từ callback sau khi user Back. | Tốn pin, device connection không rõ owner. | Session generation và explicit reconnect policy. |
| Gọi `stopScan` với callback khác callback đã đăng ký. | Scanner có thể không dừng đúng phiên. | Giữ exact callback/lease và serialized cleanup. |
| Nghĩ Android BLE permission giống nhau trên mọi OS. | Permission/security exceptions hoặc xin quá mức. | Xét API 31+, pre-31, target SDK và location inference. |
| Quét NFC ở background bằng reader mode của Activity. | Vi phạm phạm vi API hoặc không có hiệu lực. | Reader session chỉ ở foreground task phù hợp. |
| Camera/microphone user denied nhưng app thử start rồi catch. | UX xấu, có thể crash hoặc trái kỳ vọng riêng tư. | Check permission, request đúng lúc, fallback. |
| Ghi âm được `RECORD_AUDIO` nên tự start sau `onResume`. | Thu âm ngoài ý định người dùng. | User intent + owner active + permission, có chỉ báo và nút Stop. |
| Coi `MediaRecorder.stop()` thành công nghĩa local file/DB đã commit. | Báo “Đã lưu” khi file hỏng/thiếu. | Validate file, commit metadata, rồi mới báo success. |
| SwiftUI `body` tạo mới `AVCaptureSession`. | Nhiều session và UI frame stutter/crash. | Stable coordinator, serial session queue. |
| Gọi `AVCaptureSession.startRunning()` trên main thread. | Block UI/đơ khi mở camera. | Serial session queue; synchronize configuration/start/stop. |
| Chỉ xét `onAppear` mà bỏ `scenePhase`. | Camera/sensor có thể tiếp tục khi scene background/inactive. | Kết hợp scene owner + view visibility + user intent. |
| Gọi `stopRunning()` hoặc stop audio session vô điều kiện từ cửa sổ bất kỳ. | Cửa sổ khác đang có lease bị gián đoạn. | App-level arbiter/lease ownership. |
| Motion callback trên background queue cập nhật SwiftUI trực tiếp. | Data race/UI state không đúng actor. | Marshal tới MainActor và bỏ stale callbacks. |
| CoreBluetooth `poweredOn` được coi là permission granted. | Quét bị từ chối do authorization/policy. | Kiểm tra authorization và state riêng. |
| Chỉ gọi `CBCentralManager.stopScan()` mà giữ mọi callback đến muộn. | Màn mới hiển thị results cũ. | Generation/scan instance cleanup và state validation. |
| Dùng `deinit` là nơi duy nhất dừng camera/motion/BLE. | Object còn được retain hoặc OS kill không gọi. | Explicit stop theo owner, deinit chỉ safety net. |
| `Job.cancel()/Task.cancel()` được coi là camera/SDK đã giải phóng. | Native callback/resource vẫn chạy. | Adapter cleanup + generation guard + completion tracking. |
| Hủy phần cứng đồng nghĩa xóa mọi bản nháp. | Mất dữ liệu user đã tạo. | Tách resource release với DB/file retention. |
| Cố chạy hardware qua worker/background mode dù không có mục đích. | OS restrictions, privacy/power issues. | Owner theo use case; background chỉ khi user-intended và OS hỗ trợ. |
| Đo thành công bằng “không crash”. | Listener/scan vẫn chạy ẩn. | Assert native stop/unregister và energy metrics. |
| Log audio/GPS/beacon IDs để debug leak. | Rò dữ liệu nhạy cảm. | Log event/status/timing tổng hợp theo policy. |

## 29. Checklist thiết kế và code review

### 29.1. Owner và state machine

- [ ] Mỗi resource có **một owner rõ**: destination, scene, device workflow hoặc explicit service/session.
- [ ] Có user intent/permission/hardware availability/owner validity checks trước acquire.
- [ ] State machine tách `Checking/Acquiring/Active/Stopping/Released/Failed/Interrupted`.
- [ ] Start lặp không tạo session trùng, stop lặp không double-close.
- [ ] Acquire pending bị hủy được; callback muộn bị loại bằng lease/generation.
- [ ] Release native handle hoàn tất hoặc có error/recovery policy, không chỉ hủy coroutine.
- [ ] Có arbitration khi hai screens/scenes cần resource gần như độc quyền.
- [ ] Không giữ Activity/View/Scene reference trong singleton sai scope.
- [ ] Không đồng nhất resource session state với local save/server sync state.

### 29.2. Android Compose/Fragment

- [ ] Resource sử dụng `LifecycleOwner` đúng destination/Fragment view chứ không vô tình lấy Activity owner.
- [ ] `repeatOnLifecycle`/`DisposableEffect` cleanup được chứng minh qua test.
- [ ] CameraX bind đúng owner/use cases; unbind đúng lease và đóng `ImageProxy`.
- [ ] Không đặt network/hardware side effects trong thân Composable/recomposition.
- [ ] `SensorEventListener` đúng instance được unregister khi không active.
- [ ] `callbackFlow.awaitClose` có cleanup và không drop raw recording samples vô tình.
- [ ] `SensorManager.getDefaultSensor` trả null được xử lý, sampling có budget.
- [ ] Location one-shot/cancel/update removal đúng yêu cầu nghiệp vụ và permission.
- [ ] MediaRecorder/AudioRecord stop/release an toàn; start chỉ sau user intent và grant.
- [ ] BLE scan dừng đúng callback; GATT connection có owner/close riêng.
- [ ] Android 12+ BLE permissions và legacy compatibility được xử lý theo OS/target.
- [ ] NFC reader mode chỉ active ở Activity/session phù hợp.
- [ ] Background service/while-in-use restrictions được kiểm tra theo target SDK nếu có feature nền.
- [ ] Process recreation không khiến camera/mic tự start mà không có user intent hợp lệ.

### 29.3. iOS/iPadOS SwiftUI/UIKit

- [ ] `AVCaptureSession` được cấu hình/start/stop trên serial session queue, không block main.
- [ ] Camera permission, device availability và session interruption được xử lý riêng.
- [ ] `scenePhase`/view visibility được phối hợp, không chỉ `onAppear`.
- [ ] `CMMotionManager` start/stop updates đúng owner; sample timestamp không nhầm wall clock.
- [ ] `CLLocationManager` one-shot/continuous đúng loại, delegate callback stale bị bỏ.
- [ ] AVAudioSession/recorder có audio focus/session policy và xử lý interruption.
- [ ] CoreBluetooth central manager state/authorization khác nhau, scan/connection lifecycle riêng.
- [ ] NFC session begin/invalidate theo user action, entitlement/availability đúng.
- [ ] Multiple scenes không cùng sửa một shared camera/audio session tùy tiện.
- [ ] Background modes chỉ khai báo khi use case thực sự được OS hỗ trợ.
- [ ] SwiftUI state updates từ callback background được chuyển về đúng actor/main thread.
- [ ] Không chỉ dựa `deinit` để giải phóng sensor/capture session.

### 29.4. Data, privacy, performance

- [ ] File ảnh/audio/measurements chỉ được persist khi owner/account/session đúng.
- [ ] Local save success dựa vào transaction/file validation; upload success dựa server ACK.
- [ ] Dừng hardware không xóa nhầm dữ liệu đã commit.
- [ ] Camera/audio/location/motion/BLE logs không chứa raw data hoặc thiết bị nhận dạng.
- [ ] UI preview rate tách khỏi raw measurements nếu nghiệp vụ cần lưu đủ mẫu.
- [ ] Có budget pin/CPU/network, ngừng sensor khi không sử dụng.
- [ ] Khi quyền thu hồi/device unavailable/OS throttling có error/fallback rõ.
- [ ] Account switch khiến operation cũ invalidated và không commit vào owner mới.
- [ ] Có cleanup khi storage đầy, capture hỏng, ảnh file orphan hoặc session interrupted.

### 29.5. Test và phát hành

- [ ] Unit tests kiểm tra delayed acquire, double start/stop, stale callback và owner handoff.
- [ ] Lifecycle tests kiểm tra REGISTER/UNREGISTER và START/STOP của native resources.
- [ ] Android test rotation, Back, multiwindow, permission revoke, background/foreground.
- [ ] iOS test scenePhase, view disappear, audio interruption, CoreBluetooth state, location cancel.
- [ ] Test trên thiết bị có và **không có** sensor/hardware cần thiết.
- [ ] Kiểm tra battery/CPU/radio activity sau khi rời màn, không chỉ screenshot UI.
- [ ] Kiểm tra API/SDK permissions, foreground-service/background modes theo OS/target cụ thể.
- [ ] Bài kiểm thử tài nguyên không ghi dữ liệu nhạy cảm hoặc upload dữ liệu giả lên production.
- [ ] Có test process termination/restart khôi phục persisted data mà không tự bật sensor.

## 30. Câu hỏi tự kiểm tra và đáp án gợi ý

### 30.1. Câu hỏi

**Câu 1.** Vì sao một Composable bị recomposition không đồng nghĩa camera hoặc SensorManager cần được start lại?

**Câu 2.** Một ViewModel còn trong back stack nhưng CameraScreen đã bị thay bằng NotesList. Camera có nên tiếp tục chạy không nếu product chỉ cho chụp ở CameraScreen?

**Câu 3.** Phân biệt vòng đời Activity, Fragment view, NavBackStackEntry và process khi chọn owner của tài nguyên.

**Câu 4.** Vì sao `onDestroy()` của Activity hay `deinit` trên iOS không đủ để bảo đảm giải phóng tài nguyên ngay khi user rời màn?

**Câu 5.** Trong state machine tài nguyên, tại sao `Acquiring` phải có đường tới `Stopping`?

**Câu 6.** Thế nào là **idempotent start/stop**? Vì sao cần lưu exact handle/listener để release?

**Câu 7.** `CAMERA` permission đã granted, ViewModel vẫn sống và Activity RESUMED. Có đủ điều kiện để mở camera trên mọi destination không?

**Câu 8.** CameraX `bindToLifecycle` giải quyết được gì và còn việc cleanup nào app phải tự thực hiện?

**Câu 9.** Tại sao một CameraX `ImageProxy` cần được đóng trong analyzer?

**Câu 10.** `SensorManager.registerListener` trả true. Khi nào gọi `unregisterListener`, và tại sao phải dùng đúng listener instance?

**Câu 11.** `callbackFlow.awaitClose` giúp giải quyết vấn đề gì khi collecting stream gia tốc kế theo `repeatOnLifecycle`?

**Câu 12.** Nếu repository trả một hot `SharedFlow` từ singleton sensor luôn chạy, việc cancel collector UI có chắc dừng sensor không?

**Câu 13.** Tại sao không lấy `SensorEvent.timestamp` hoặc `CMAccelerometerData.timestamp` làm Unix timestamp để lưu báo cáo?

**Câu 14.** Nếu màn báo cáo chỉ cần một vị trí, nên dùng continuous location updates không? Khi permission có đủ, liệu luôn có fix hợp lệ không?

**Câu 15.** Camera/microphone session đã dừng có đồng nghĩa ảnh/audio của user đã được lưu bền vững không?

**Câu 16.** Phân biệt BLE scan và GATT connection khi user chọn một sensor rồi chuyển sang màn đo.

**Câu 17.** Trên Android 12+, những quyền nào có thể liên quan đến BLE scan và connection? Vì sao không copy một bộ quyền cho mọi Android version?

**Câu 18.** NFC reader mode trên Android nên gắn với điều kiện foreground nào? iOS NFC reader session dừng ra sao?

**Câu 19.** Vì sao không gọi `AVCaptureSession.startRunning()` từ SwiftUI `body` hoặc main thread?

**Câu 20.** `SwiftUI.onAppear` có đủ để khẳng định iOS scene đang active không?

**Câu 21.** Một Core Motion accelerometer update callback đến sau `stopAccelerometerUpdates()`. Có cần guard thêm không?

**Câu 22.** `CLLocationManager.requestLocation()` có hoạt động như một stream update vô hạn không? Nếu request bị cancel nhưng callback vẫn về, nên làm gì?

**Câu 23.** Tại sao `AVAudioSession.sharedInstance()` cần coordination nếu hai màn cùng dùng audio?

**Câu 24.** Nếu một iPad window đang dùng camera và window thứ hai yêu cầu camera, owner nào quyết định handoff?

**Câu 25.** Người dùng U-17 bắt đầu ghi âm, logout; U-28 login trước callback permission/capture. OS đã grant microphone cho app có cho phép lưu file vào U-28 không?

**Câu 26.** Khi OS kết thúc process trước khi `onDestroy`/`deinit` chạy, những dữ liệu nào có thể tồn tại và những object nào không?

**Câu 27.** Vì sao background mode/foreground service không được xem như một “cách giữ cảm biến chạy” cho mọi chức năng?

**Câu 28.** UI cần cập nhật biểu đồ gia tốc kế nhưng phần xử lý đo yêu cầu giữ **mọi mẫu**. Có nên `conflate()` toàn bộ nguồn đo không?

**Câu 29.** Nêu ba chỉ số có thể đo để xác minh phần cứng đã dừng sau Back mà không lưu dữ liệu nhạy cảm.

**Câu 30.** Một fake unit test PASS cho stop/unregister đã đủ tuyên bố phần cứng được release trên thiết bị thật chưa?

### 30.2. Đáp án gợi ý

1. Recomposition chỉ chạy lại hàm render khi state đổi; nếu tài nguyên được sở hữu bởi coordinator/destination và có stable identity, **không cần start lại**.
2. Không, nếu camera chỉ thuộc CameraScreen. ViewModel tồn tại trong back stack **không phải** bằng chứng màn đang active. Stop theo destination/intent owner.
3. Activity là host có thể bao nhiều màn; Fragment view có vòng đời ngắn hơn Fragment instance; NavBackStackEntry là owner một destination; process có thể bị OS terminate không chạy đủ callback. Chọn **scope hẹp nhất phù hợp**.
4. User rời màn trước khi Activity/process bị hủy; object có thể vẫn được retain; OS kill không bảo đảm gọi final cleanup. Stop khi owner không còn hợp lệ và có recovery cho data.
5. Acquire bất đồng bộ có thể chưa xong khi user Back; phải đánh dấu cancel/stale và release handle trả về muộn.
6. Start lặp không tạo hai phiên; stop lặp không double-close. Phải nhớ **đúng listener/callback/use case/handle** native đã đăng ký.
7. Không. Còn user intent, destination ownership, permission hiện hành, hardware availability và OS restrictions; Activity resumed không thay destination active.
8. CameraX phối hợp camera với lifecycle owner, nhưng app vẫn quản lý permission, preview surface, ImageProxy, analyzer/executor và explicit unbind khi kết thúc session.
9. Nếu không đóng `ImageProxy`, pipeline có thể hết buffer/block frames; dùng `finally { imageProxy.close() }`.
10. Khi owner xuống dưới mức đã chọn, user tắt feature hoặc view bị hủy. `unregisterListener` cần listener chính xác đã đăng ký.
11. `callbackFlow` đăng ký khi subscribe; `awaitClose` bảo đảm hủy listener khi Flow bị cancel, ví dụ lifecycle STOP.
12. Không. Chỉ hủy một collector downstream; cần policy cho upstream singleton, ref-count hoặc ownership stop đúng nơi.
13. Đó là timestamp theo clock/epoch tương đối của sensor/OS, không phải Unix wall-clock. Cần hiểu time base và phép chuyển đổi nếu lưu thời gian thực.
14. Dùng one-shot current location khi đủ; continuous updates cần remove. Permission granted không bảo đảm fix có sẵn, mới hoặc đủ accuracy.
15. Không. Hardware stop, output file validation, DB commit và server ACK là các bước riêng.
16. Scan tìm candidates và nên dừng sau chọn; GATT là kết nối đọc/ghi được sở hữu bởi device session nếu workflow cần dùng qua màn.
17. `BLUETOOTH_SCAN` cho scan và `BLUETOOTH_CONNECT` cho connect/query khi phù hợp, cùng Manifest/legacy/location rules theo OS/target/feature. Không có một bộ quyền đúng cho mọi version.
18. Android `enableReaderMode` gắn foreground Activity/feature, `disableReaderMode` khi dừng. iOS `NFCNDEFReaderSession` bắt đầu bằng `begin()`, kết thúc bằng `invalidate()` hoặc hệ thống invalidation.
19. `startRunning` có thể block, config/start/stop cần serialize; `body` re-evaluate nhiều lần và không phải nơi đặt hardware side effects.
20. Không. View có thể còn trong hierarchy khi scene inactive/background; cần kết hợp `scenePhase` và ý định/owner.
21. Có. Callback đã queued vẫn có thể tới; kiểm tra generation/owner và marshal UI update về MainActor.
22. `requestLocation` là one-shot request; callback muộn sau cancel có thể bị bỏ bằng operation/owner token, không ghi vào report không còn current.
23. `AVAudioSession` là session cấp ứng dụng, category/focus/interruptions có thể tác động những màn khác. Cần audio resource coordinator.
24. App-level resource arbiter/session coordinator xác định policy Busy/handoff, đợi owner cũ release thật và thông báo user; không để hai màn tự cướp.
25. Không. OS microphone permission cấp cho app, **không cấp quyền backend hay report ownership**. Session generation/account/report phải được kiểm tra trước start và persist.
26. Native handle/ViewModel/SwiftUI in-memory objects không tồn tại. Dữ liệu đã persist trong DB/file/outbox có thể còn theo storage policy; cần khôi phục từ đó và không auto-start capture.
27. OS giới hạn loại tác vụ nền, quyền, service type, scene/app state, pin/privacy và thời gian. Chỉ dùng khi có user-intended background workflow hợp lệ.
28. Không nếu yêu cầu lưu mọi sample. Tách raw recording pipeline khỏi UI preview pipeline có thể conflate/sample.
29. Register/unregister balance, active duration sau Back và số late callbacks bị bỏ; không cần raw frame/audio/GPS/BLE ID.
30. Chưa. Unit test chứng minh logic state machine; cần integration/device tests chứng minh adapter và OS resource thực sự được release.

## 31. Tài liệu tham khảo, phạm vi API và kết luận

### 31.1. Android: lifecycle, CameraX và cảm biến

- [Android Developers — Lifecycle](https://developer.android.com/topic/libraries/architecture/lifecycle) — `LifecycleOwner`/`LifecycleObserver`, trạng thái `STARTED/RESUMED` và cách phối hợp lifecycle.
- [Android Developers — Use Kotlin coroutines with lifecycle-aware components](https://developer.android.com/topic/libraries/architecture/coroutines) — `repeatOnLifecycle`/`lifecycleScope` và cancellation.
- [Android Developers — Navigation with Compose](https://developer.android.com/develop/ui/compose/navigation) — back stack và destination lifecycle ownership.
- [Android Developers — Side-effects in Compose](https://developer.android.com/develop/ui/compose/side-effects) — `LaunchedEffect`, `DisposableEffect` và cleanup khi composition rời đi.
- [Android Developers — CameraX overview](https://developer.android.com/media/camera/camerax) — CameraX architecture/use cases và camera lifecycle.
- [Android Developers — CameraX configuration](https://developer.android.com/media/camera/camerax/configuration) — bind/unbind use cases, preview/analysis options.
- [Android Developers — SensorManager API reference](https://developer.android.com/reference/android/hardware/SensorManager) — register/unregister listener, sensor delay.
- [Android Developers — Sensors overview](https://developer.android.com/develop/sensors-and-location/sensors/sensors_overview) — sensor availability, sampling và hạn chế.
- [Android Developers — Save UI state](https://developer.android.com/topic/libraries/architecture/saving-states) — vì sao ViewModel/Bundle không thay persistent data.

### 31.2. Android: location, microphone, BLE và NFC

- [Android Developers — Location permissions](https://developer.android.com/develop/sensors-and-location/location/permissions) — coarse/fine/background theo OS version.
- [Google Play services — FusedLocationProviderClient](https://developers.google.com/android/reference/com/google/android/gms/location/FusedLocationProviderClient) — current location, updates và cancellation APIs.
- [Android Developers — MediaRecorder](https://developer.android.com/media/platform/mediarecorder) — ghi âm và vòng đời recorder.
- [Android Developers — Find BLE devices](https://developer.android.com/develop/connectivity/bluetooth/ble/find-ble-devices) — BLE scan, callback và stop scan.
- [Android Developers — Bluetooth permissions](https://developer.android.com/develop/connectivity/bluetooth/bt-permissions) — Android 12+ nearby devices permissions, legacy behavior.
- [Android Developers — Connect to a GATT server](https://developer.android.com/develop/connectivity/bluetooth/ble/connect-gatt-server) — BluetoothGatt connection lifecycle.
- [Android Developers — NFC basics](https://developer.android.com/develop/connectivity/nfc/nfc) — NFC capabilities, foreground dispatch/reader behavior.
- [Android Developers — Foreground service restrictions](https://developer.android.com/develop/background-work/services/fgs/restrictions-bg-start) — giới hạn khởi chạy foreground services từ background.

### 31.3. Apple: camera, audio, motion, location, Bluetooth, NFC

- [Apple Developer — AVCaptureSession](https://developer.apple.com/documentation/avfoundation/avcapturesession) — session graph, start/stop, interruptions.
- [Apple Developer — AVCaptureDevice](https://developer.apple.com/documentation/avfoundation/avcapturedevice) — camera/microphone availability và authorization.
- [Apple Developer — AVAudioSession](https://developer.apple.com/documentation/avfaudio/avaudiosession) — application audio session, category và interruptions.
- [Apple Developer — CMMotionManager](https://developer.apple.com/documentation/coremotion/cmmotionmanager) — accelerometer, gyroscope, device motion update ownership.
- [Apple Developer — CLLocationManager](https://developer.apple.com/documentation/corelocation/cllocationmanager) — location requests, updates, delegate và permission.
- [Apple Developer — CBCentralManager](https://developer.apple.com/documentation/corebluetooth/cbcentralmanager) — BLE scan, central state và connections.
- [Apple Developer — Core Bluetooth overview](https://developer.apple.com/documentation/corebluetooth) — quyền, background behavior, state preservation/restoration.
- [Apple Developer — NFCNDEFReaderSession](https://developer.apple.com/documentation/corenfc/nfcndefreadersession) — reader session begin/invalidate, delegate.
- [Apple Developer — scenePhase](https://developer.apple.com/documentation/swiftui/environmentvalues/scenephase) — SwiftUI scene lifecycle.
- [Apple Developer — Managing your app's life cycle](https://developer.apple.com/documentation/uikit/managing-your-app-s-life-cycle) — app/scene lifecycle theo UIKit.

### 31.4. Coroutine/Flow và nguyên tắc cancellation

- [Kotlin — callbackFlow](https://kotlinlang.org/api/kotlinx.coroutines/kotlinx-coroutines-core/kotlinx.coroutines.flow/callback-flow.html) — bridge callback APIs và `awaitClose`.
- [Kotlin — Cancellation and timeouts](https://kotlinlang.org/docs/cancellation-and-timeouts.html) — cancellation/cooperative cleanup.
- [Kotlin — Flow](https://kotlinlang.org/docs/flow.html) — Flow collection, backpressure và operator semantics.

### 31.5. Giới hạn của các ví dụ

Các code blocks trong bài là **minh họa có chủ đích**, chưa phải một project build hoàn chỉnh. Chúng có thể thiếu import, phiên bản AndroidX/CameraX/Play services, DI modules, coroutine adapters, Info.plist usage strings, entitlements, UI preview, permission request screens, lifecycle orchestration, thread confinement, error handling đầy đủ và persistence. Những phần này phải được triển khai và kiểm thử theo **OS version, target SDK, deployment target và thiết bị thật** của dự án.

Đặc biệt:

- Không có một lifecycle event “chuẩn cho mọi tài nguyên”. Quyết định `STARTED`/`RESUMED`, `onAppear`/`scenePhase` và owner scope phụ thuộc use case, quyền, framework và UX.
- Chỉ gọi native `stop` không luôn đồng nghĩa không còn **callback queued**; guard generation/owner vẫn cần.
- `Job.cancel`/`Task.cancel` không tự thực hiện mọi native `unregister/close`; adapters cần cleanup rõ.
- Điều kiện background permissions, foreground services, CoreBluetooth/Core Location restoration và availability có thể thay đổi theo phiên bản; tham chiếu tài liệu chính thức mới nhất trước khi phát hành.
- Account `U-17`/`U-28`, `REPORT-101`, tên các screens, 20 Hz và 30 giây đều là **giả định học tập**, không phải đo đạc thực hoặc yêu cầu chung của SDK.
- Nội dung chỉ hoàn thành **STEP 4 — soạn bài kiến thức**; Content QA chuyên sâu ở STEP 6, chạy mã và kiểm thử trên thiết bị là các công việc khác.

### 31.6. Sáu nguyên tắc cần nhớ

1. **Quyền truy cập không phải vòng đời:** OS granted chỉ cho phép *thử acquire*, không tự làm hardware active hoặc feature thành công.
2. **Owner nhỏ nhất hợp lệ:** screen-bound camera/sensor/scan cần dừng khi destination/scene không còn phù hợp; task dài hơn màn phải có explicit workflow/service owner.
3. **Acquire cũng phải hủy được:** khi callback trả muộn, validate generation và giải phóng handle thay vì mở lại tài nguyên của màn cũ.
4. **Dừng phải hoàn chỉnh:** unregister listener, stop scan/capture/updates, unbind use cases, đóng stream/recorder và kiểm tra trạng thái Released.
5. **Phần cứng và dữ liệu tách nhau:** stop microphone/camera không xóa file đã commit; file saved không phải server ACK.
6. **Đo và kiểm thử:** test ownership, race, background, permission revoke và account switching; không chỉ kiểm tra UI biến mất hay app không crash.

**Kết luận:** quản lý tài nguyên phần cứng theo vòng đời màn hình không phải bài tập ghép một lệnh `start` với một lệnh `stop`. Cần thiết kế rõ **resource owner, user intent, permission, hardware availability và business session**, rồi dùng state machine/lease để quyết định khi nào acquire, release và bỏ callback đã lỗi thời. Trên Android, `LifecycleOwner` của destination, CameraX `bindToLifecycle`, `SensorManager` kết hợp `callbackFlow/awaitClose`, location requests, MediaRecorder, BLE và NFC đều cần cleanup phù hợp. Trên iOS, `AVCaptureSession` trên serial queue, `scenePhase`, Core Motion, Core Location, AVAudioSession, CoreBluetooth và Core NFC có các vòng đời, callbacks và giới hạn khác nhau nhưng cùng nguyên tắc **không sử dụng tài nguyên sau khi owner không còn hợp lệ**. Khi tách việc **dừng thu dữ liệu** khỏi việc **giữ bản nháp đã lưu và đồng bộ**, đồng thời kiểm thử race, đa cửa sổ, thiếu thiết bị và quyền bị thu hồi, ứng dụng di động sẽ dùng phần cứng hiệu quả, tiết kiệm pin và bảo vệ quyền riêng tư mà vẫn hoàn thành đúng công việc người dùng.
