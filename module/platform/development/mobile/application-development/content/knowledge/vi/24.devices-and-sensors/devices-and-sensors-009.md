# Xử lý thiết bị không hỗ trợ hoặc phần cứng đang bị ứng dụng khác sử dụng

> **Chương:** Thiết bị và cảm biến  
> **Học phần:** MOBILE_APPLICATION_DEVELOPMENT — thiết kế, kiểm thử và phát hành ứng dụng di động trên Android/iOS; làm việc với SDK gốc, vòng đời ứng dụng, quyền truy cập, lưu trữ ngoại tuyến, tác vụ nền và đánh giá giải pháp đa nền tảng khi phù hợp.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **thiếu phần cứng/capability**, **chưa có quyền**, **thiết lập hệ thống đang tắt**, **phần cứng đang bận**, **bị gián đoạn**, **hạn chế do chính sách** và **lỗi thiết bị**.
2. Kiểm tra khả năng hỗ trợ ở **thời điểm phù hợp**, nhưng hiểu rằng danh sách thiết bị lúc kiểm tra không bảo đảm truy cập được khi bắt đầu sử dụng.
3. Thiết kế trạng thái UI và lỗi domain để người dùng nhận hướng xử lý cụ thể, không hiển thị thông báo chung kiểu “Không thể dùng thiết bị”.
4. Dùng Android PackageManager, SensorManager, CameraX/Camera2, AudioRecord, Bluetooth/NFC APIs đúng vai trò; xử lý camera đang bị ứng dụng khác sử dụng.
5. Dùng iOS AVFoundation/AVCaptureSession interruptions, AVAudioSession, Core Motion, Core Bluetooth và Core NFC để phân biệt unsupported và temporarily unavailable.
6. Xử lý **chiếm dụng microphone** phù hợp nền tảng: Android có trường hợp nhiều ứng dụng cùng thu nhưng một ứng dụng nhận **im lặng**, không phải lúc nào cũng ném “microphone busy”.
7. Thiết kế **retry có giới hạn, huỷ đúng lifecycle, release resource và fallback** mà không giành giật phần cứng hoặc làm hao pin.
8. Bảo toàn bản nháp local khi camera/microphone/sensor không sẵn sàng, phân biệt lỗi phần cứng với kết quả đồng bộ mạng và quyền backend.
9. Viết test với fake capability/provider, kiểm thử trên thiết bị thật, mô phỏng app tranh chấp camera/audio, các tình huống background/foreground và kiểm thử trợ năng.
10. Giải bài thực hành có timeline Android/iOS và trạng thái cụ thể, chỉ rõ khi nào chờ, retry, đổi thiết bị, dùng fallback hoặc dừng.

## 1. Tình huống thực tế: nhân viên bảo trì không mở được camera

Trong ứng dụng tạo phiếu kiểm tra, người dùng có các lựa chọn:

- **Chụp ảnh hiện trường** qua camera tích hợp.
- **Ghi âm ghi chú** bằng microphone.
- **Đọc gia tốc** từ cảm biến chuyển động để hỗ trợ thao tác có tính năng này.
- **Quét thiết bị BLE hoặc thẻ NFC** nếu máy hỗ trợ.
- **Nhập văn bản, chọn ảnh có sẵn hoặc nhập mã thiết bị** khi không thể dùng cảm biến.

Ba điện thoại có thể gặp những lỗi giống nhau trên bề mặt — nút “Chụp ảnh” không mở được — nhưng nguyên nhân khác hẳn:

~~~text
Máy A: không có camera phù hợp.
Máy B: có camera, nhưng app khác đang dùng.
Máy C: có camera, chưa được OS cấp quyền.
~~~

Nếu hiển thị cùng lời hướng dẫn “Vào Cài đặt để cấp camera”, cả máy A và B đều nhận **hướng dẫn sai**.

Một luồng chính xác hơn:

~~~mermaid
flowchart TD
    A["Người dùng chọn Chụp ảnh"] --> B{"Có capability camera phù hợp?"}
    B -->|"Không"| C["Không hỗ trợ: chọn ảnh có sẵn"]
    B -->|"Có"| D{"Quyền OS có đủ?"}
    D -->|"Không"| E["Giải thích và xin quyền khi phù hợp"]
    D -->|"Có"| F["Thử mở camera theo lifecycle"]
    F --> G{"Kết quả thực tế"}
    G -->|"Mở được"| H["Preview và chụp"]
    G -->|"Đang bận"| I["Thông báo bận, chờ/thử lại, chọn ảnh"]
    G -->|"Chính sách/disabled"| J["Hướng dẫn đúng hạn chế, fallback"]
    G -->|"Lỗi khác"| K["Đóng resource, phân loại, recovery"]
~~~

**Nguyên tắc:** kiểm tra hỗ trợ và quyền trước khi mở **giúp UX**, nhưng **lần mở phần cứng thực tế và các callback sau đó mới quyết định nó đang dùng được hay không**.

## 2. Bảy nhóm vấn đề phải tách biệt

| Nhóm | Bằng chứng có thể quan sát | Ví dụ | Phản ứng đúng |
|---|---|---|---|
| **UNSUPPORTED** | Không có API/feature/device đáp ứng nhu cầu | Máy không có NFC, không có accelerometer | Ẩn hoặc vô hiệu có giải thích, cung cấp lựa chọn khác |
| **PERMISSION_REQUIRED/DENIED** | OS chưa cho app truy cập | Camera chưa được cấp | Xin đúng lúc; khi denied, fallback/Settings đúng ngữ cảnh |
| **SYSTEM_DISABLED** | Chức năng máy đang tắt | Bluetooth powered off; Location Services off | Hướng dẫn bật nếu người dùng chọn, không tự ép |
| **BUSY/IN_USE** | Phần cứng/tài nguyên bị client khác chiếm hoặc đạt giới hạn | Camera đang được app gọi video dùng | Chờ/tạm dừng, thử lại có giới hạn, không “cướp” bằng vòng lặp |
| **INTERRUPTED** | Hệ thống tạm dừng một phiên đang hoạt động | Cuộc gọi, background, system pressure | Đóng băng thao tác, xử lý đoạn dữ liệu dở dang, resume theo policy |
| **RESTRICTED/BY_POLICY** | OS/MDM/Screen Time hạn chế | Camera disabled bởi policy, iOS restricted | Không hứa xin lại quyền sẽ khắc phục; fallback/liên hệ quản trị |
| **FAILED/UNKNOWN** | Lỗi driver, dịch vụ hoặc cấu hình chưa rõ | Camera device error, sensor ngừng gửi dữ liệu | Cleanup, diagnostics an toàn, retry giới hạn, phương án thay thế |

### Một ứng dụng có thể gặp nhiều nguyên nhân cùng lúc

Máy có BLE nhưng Bluetooth đang tắt **và** quyền scan chưa được cấp. Không chọn tùy tiện một nguyên nhân bằng cách suy từ `isEnabled` đơn lẻ. Tầng ứng dụng phải tuân thủ thứ tự kiểm tra thích hợp, API/permission requirements theo OS và phản hồi đáng tin cậy từ framework.

### “Bị app khác sử dụng” cũng chưa chắc là điều OS có thể xác minh chính xác

Một số framework chỉ báo **unavailable**, **configuration error**, **silenced** hoặc **interruption** mà không cho biết tên app đang giữ tài nguyên. Không tự nêu tên một ứng dụng khác hoặc khẳng định chắc chắn có app tranh chấp khi không có bằng chứng.

## 3. Capability, permission và availability là ba trục khác nhau

Tại thời điểm T0:

- **Capability:** thiết bị có loại phần cứng/API được hỗ trợ không?
- **Authorization:** OS/thiết bị/quản trị có cho app dùng không?
- **Availability:** hiện tại hệ điều hành có cấp/tiếp tục cấp resource cho thao tác không?

Ví dụ:

| Capability | Permission | Availability | Hành động |
|---|---|---|---|
| Không có | Không liên quan | Không có | Không request quyền; fallback |
| Có | Chưa cấp | Chưa được phép mở | Xin khi có ngữ cảnh; fallback nếu denied |
| Có | Đã cấp | Đang bận | Thông báo bận; không xin quyền lặp |
| Có | Đã cấp | Mở được | Sử dụng; tiếp tục quan sát callback/interruption |
| Có | Đã cấp | Hệ thống đang tắt | Hướng dẫn bật dịch vụ nếu cần |
| Có | Restricted | Không cho dùng | Fallback và hướng dẫn theo policy |

Không lưu kết quả hỗ trợ/permission vào local database như một chân lý vĩnh viễn. Thiết bị ngoại vi có thể bị tháo, cấu hình quyền có thể đổi, OS có thể thu hồi quyền, camera có thể bị chiếm khi app chuyển foreground.

## 4. Ngữ nghĩa “không hỗ trợ” cần xác định theo chức năng

Một thiết bị có camera không đồng nghĩa hỗ trợ mọi tính năng của ứng dụng:

- Có **camera sau** nhưng không có camera trước.
- Có một camera nhưng không hỗ trợ độ phân giải/format/FPS/flash mà app yêu cầu.
- Có Bluetooth controller nhưng không có BLE theo loại API cần thiết.
- Có NFC controller nhưng không hỗ trợ đúng loại tag, chế độ reader hoặc entitlement.
- Có cảm biến chuyển động nhưng không có cảm biến **con quay hồi chuyển** riêng.
- Có microphone nhưng thiết bị bị route sang Bluetooth headset khác hoặc không đáp ứng channel/rate.
- Có location provider nhưng dịch vụ vị trí đang tắt hoặc không có tín hiệu đủ độ chính xác.

### Phân tầng kiểm tra

1. **Có phần cứng/feature cấp hệ thống** (PackageManager, discovery APIs).
2. **Có đúng thiết bị/endpoint cần** (camera trước/sau, microphone input, loại cảm biến).
3. **Có hỗ trợ cấu hình cần** (surface combination, sample rate, precision).
4. **Hiện có thể acquire hay không**.
5. **Vận hành liên tục có ổn định hay không**.

Đừng ghi “Máy không có camera” chỉ vì `bindToLifecycle` lỗi cấu hình Preview + ImageCapture. Khi đó bằng chứng mới nói **không mở được cấu hình đang yêu cầu**, không nói toàn bộ hardware absent.

## 5. Vòng đời một tài nguyên phần cứng

Tài nguyên cảm biến/camera/audio phải có owner rõ:

~~~text
UNINITIALIZED
  → CAPABILITY_CHECK
  → NEED_PERMISSION / READY_TO_OPEN / UNSUPPORTED
  → OPENING
  → ACTIVE
  → INTERRUPTED / BUSY / ERROR
  → STOPPING / RELEASING
  → IDLE / READY_TO_RETRY
~~~

Một mô hình domain có thể tách **Reason** khỏi **Presentation**:

~~~kotlin
sealed interface DeviceProblem {
    data object Unsupported : DeviceProblem
    data object PermissionRequired : DeviceProblem
    data object SystemDisabled : DeviceProblem
    data object InUse : DeviceProblem
    data object Interrupted : DeviceProblem
    data object PolicyRestricted : DeviceProblem
    data class Failed(val diagnosticCode: String) : DeviceProblem
}

sealed interface DeviceUiState {
    data object Checking : DeviceUiState
    data object Ready : DeviceUiState
    data object Opening : DeviceUiState
    data object Active : DeviceUiState
    data class Unavailable(
        val problem: DeviceProblem,
        val canRetry: Boolean
    ) : DeviceUiState
}
~~~

Đây là **model Kotlin ứng dụng minh họa**, không phải enum của Android SDK. `diagnosticCode` dành cho log đã lọc dữ liệu nhạy cảm; không in exception hoặc thông tin tài khoản thật vào UI.

### Khi ACTIVE có thể chuyển sang lỗi

Một camera đã mở vẫn có thể ngừng hoạt động khi:

- Người dùng chuyển app/background.
- App gọi video hoặc hệ thống ưu tiên client khác.
- Camera device bị disconnect.
- System pressure/thermal limitation.
- User rút thiết bị USB camera (nếu thiết bị hỗ trợ).
- Quyền/cấu hình thiết bị thay đổi.
- Camera service crash/reset.

Vì vậy kiểm tra availability lúc màn hình mở là **không đủ**; phải quan sát lifecycle và callback của session đang dùng.

## 6. Chiến lược fallback: đừng biến thiếu camera thành chặn cả phiếu

| Tác vụ cần làm | Thiết bị không có/bận | Fallback hợp lý |
|---|---|---|
| Chụp ảnh hiện trường | Camera unavailable | Chọn ảnh qua system picker, ghi chú tình trạng |
| Ghi âm nội dung phiếu | Microphone không sẵn sàng | Nhập văn bản, thêm checklist |
| Ghi chuyển động | Không có accelerometer/gyro | Nhập kết quả đo thủ công nếu nghiệp vụ cho phép |
| Quét mã NFC | Không có NFC/bị tắt | Nhập mã/tag ID thủ công hoặc dùng QR |
| Tìm thiết bị BLE | BLE không được hỗ trợ/đang tắt | Nhập serial/QR, kết nối sau |
| Gắn vị trí | Không có signal/services off | Chọn vị trí trên bản đồ/nhập địa chỉ |
| Đo độ sáng | Không có light sensor | Chọn điều kiện ánh sáng thủ công |
| Dùng sinh trắc học | Không có biometric hoặc không enrolled | Device credential/đăng nhập theo policy |

**Fallback không được giả làm dữ liệu đo tự động.** Nếu người dùng nhập thủ công giá trị thay cho cảm biến, ghi metadata nguồn là “do người dùng nhập” khi audit cần phân biệt.

Nếu một chức năng an toàn bắt buộc phải có bằng chứng cảm biến, có thể **chặn riêng tác vụ đó** theo policy và giải thích thiết bị tương thích cần dùng; không tự tạo giá trị sensor giả để cho qua validation.

## 7. Retry đúng thời điểm, có điều kiện dừng

Thiết bị bận có thể tự hết bận. Nhưng retry liên tục làm hao pin, tranh chấp với app khác và gây nhấp nháy preview.

### Quy tắc

- **Unsupported:** không retry theo timer; feature không tự xuất hiện trên thiết bị cố định (trừ thiết bị ngoại vi/hot plug).
- **Denied/restricted:** không loop xin quyền; chờ user action/Settings.
- **System disabled:** chờ người dùng bật hoặc OS state change.
- **Busy/transient interruption:** retry **có giới hạn**, ưu tiên khi foreground và user còn muốn dùng.
- **Fatal error:** dừng và đưa hướng xử lý thích hợp, không spin vô hạn.
- **Background:** release hoặc tạm ngưng theo OS contract; không cố acquire camera liên tục.
- **User rời màn hình/đổi tài khoản:** cancel retry và **không tự mở lại**.

Ví dụ một policy **giả định**:

~~~text
Sau lỗi BUSY:
  - Hiện nút Thử lại ngay khi người dùng cần.
  - Có thể tự thử tối đa 2 lần: sau 1 giây và 3 giây,
    chỉ nếu màn hình còn foreground và user intent còn hợp lệ.
  - Dừng khi người dùng chọn Ảnh có sẵn hoặc rời màn hình.
  - Nếu vẫn bận, giữ fallback, không tiếp tục vô hạn.
~~~

Mốc **1/3 giây** và **2 lần** chỉ là bài tập thiết kế, không phải khuyến cáo chính thức của Android/Apple. Trong sản phẩm phải xét trải nghiệm người dùng, concurrency của framework, pin và trace đo được.

## 8. Idempotency và chống mở phần cứng hai lần

Người dùng có thể nhấn **Chụp ảnh** nhiều lần khi app chưa mở xong. Hai coroutine cùng gọi bind/start có thể tranh chấp **với chính ứng dụng**.

~~~text
T0 user bấm Chụp ảnh
T1 app bắt đầu OPENING(camera)
T2 user bấm Chụp ảnh lần hai
T3 app tạo thêm OPENING(camera) độc lập
T4 phiên đầu và phiên sau đua nhau bind/unbind
~~~

Giải pháp: một **owner/session coordinator** theo feature screen, trạng thái OPENING/ACTIVE khóa duplicate intent, dùng mutex/actor/serial executor khi cần. Tác vụ Open phải kèm **generation ID** để callback cũ không ghi đè phiên mới.

### Tách operation ID

- `screenGeneration`: màn hình/phiếu hiện hành.
- `openRequestId`: lần yêu cầu acquire resource.
- `accountId`: chủ sở hữu phiếu/dữ liệu.
- `resourceId`: camera trước/sau hoặc external device đang chọn.

Khi camera callback trả thành công, vẫn phải so sánh generation và user intent trước khi bắt đầu lưu ảnh. Nếu không còn phù hợp, **release ngay**.

## 9. Bảo vệ nội dung nhập khi resource lỗi

Thiết bị bận không được làm mất dữ liệu khác:

~~~text
Phiếu #42:
  noteText = "Kiểm tra bộ lọc"
  selectedPhotoUri = một ảnh đã chọn trước đó
  cameraState = BUSY
  voiceNoteState = IDLE
  localDraftRevision = 5
  savedDraftRevision = 4
~~~

UI phải giữ note và ảnh có quyền truy cập hợp lệ; không xóa form chỉ vì camera không mở được. Nếu người dùng bấm Lưu, repository vẫn cần transaction local đúng, phân biệt **đã lưu local** với **đã đồng bộ server**.

Nếu ảnh/audio chưa được ghi thành file hoàn chỉnh, không đính kèm một tệp hỏng chỉ để form “lưu thành công”. Cần chính sách temp file, finalize/cleanup và retry an toàn khi capture bị gián đoạn.
## 10. Android: kiểm tra feature trước khi mở API

Trên Android có thể kiểm tra một số đặc tính qua `PackageManager.hasSystemFeature()`:

~~~kotlin
import android.content.Context
import android.content.pm.PackageManager

data class DeviceFeatures(
    val anyCamera: Boolean,
    val microphone: Boolean,
    val bluetoothLe: Boolean,
    val nfc: Boolean
)

fun detectFeatures(context: Context): DeviceFeatures {
    val pm = context.packageManager
    return DeviceFeatures(
        anyCamera = pm.hasSystemFeature(
            PackageManager.FEATURE_CAMERA_ANY
        ),
        microphone = pm.hasSystemFeature(
            PackageManager.FEATURE_MICROPHONE
        ),
        bluetoothLe = pm.hasSystemFeature(
            PackageManager.FEATURE_BLUETOOTH_LE
        ),
        nfc = pm.hasSystemFeature(
            PackageManager.FEATURE_NFC
        )
    )
}
~~~

### Giới hạn của kiểm tra feature

- Feature camera có thể tồn tại nhưng camera sau không hiện diện.
- Microphone có thể được khai báo nhưng route đầu vào hiện tại không dùng được.
- BLE hardware có thể tồn tại nhưng Bluetooth đã bị tắt.
- NFC có thể được hỗ trợ nhưng adapter hiện disabled.
- Thiết bị ngoại vi có thể cắm/rút ở thời điểm khác nhau.
- Một API có thể cần feature và permissions/capabilities cụ thể hơn.

**`hasSystemFeature()` không kiểm tra app khác đang sử dụng camera.** Sau preflight, vẫn cần thử mở resource và xử lý lỗi.

### Manifest uses-feature và Play filtering

~~~xml
<uses-feature
    android:name="android.hardware.camera"
    android:required="false" />

<uses-feature
    android:name="android.hardware.microphone"
    android:required="false" />
~~~

Nếu tính năng ảnh/ghi âm là tùy chọn và app có fallback, thường nên đánh giá `required="false"` để không lọc thiết bị không có phần cứng khỏi kênh phân phối ngoài ý muốn. Nhưng các uses-feature/uses-permission còn phụ thuộc **manifest merge**, thiết bị mục tiêu và chính sách app store.

**Không khai báo `required="false"` nếu sản phẩm thực sự không thể vận hành an toàn khi thiếu hardware bắt buộc**; quyết định này thuộc yêu cầu nghiệp vụ và kiểm thử phát hành.

## 11. Android CameraX: CameraInfo không bảo đảm mở thành công

CameraX đơn giản hóa nhiều công việc camera, nhưng vẫn phải xử lý runtime state, permission và lifecycle.

### Phân biệt ba tình huống

1. **Không có camera sau**: `CameraSelector.DEFAULT_BACK_CAMERA` không chọn được camera phù hợp; dùng camera trước nếu nghiệp vụ cho phép hoặc ảnh có sẵn.
2. **Camera đã được cấp quyền nhưng đang bận**: một camera client khác có thể đang sử dụng resource; CameraX có thể chuyển **PENDING_OPEN** hoặc cung cấp error.
3. **Camera mở được nhưng gặp lỗi sau đó**: CameraState và capture callbacks có thể báo lỗi stream/device/hardware.

**Không kết luận camera không hỗ trợ** chỉ vì `bindToLifecycle()` ném exception; đôi khi use-case combination/selector không hợp lệ, owner đã destroyed hoặc session/resource đang bận.

### CameraState và StateError

Trong CameraX, `CameraInfo.cameraState` cho phép quan sát các trạng thái như OPENING, OPEN, PENDING_OPEN và error nếu có.

~~~kotlin
import androidx.camera.core.Camera
import androidx.camera.core.CameraState
import androidx.lifecycle.LifecycleOwner

fun observeCameraAvailability(
    camera: Camera,
    owner: LifecycleOwner,
    onProblem: (DeviceProblem?) -> Unit
) {
    camera.cameraInfo.cameraState.observe(owner) { state ->
        val problem = when (state.error?.code) {
            CameraState.ERROR_CAMERA_IN_USE,
            CameraState.ERROR_MAX_CAMERAS_IN_USE ->
                DeviceProblem.InUse

            CameraState.ERROR_CAMERA_DISABLED ->
                DeviceProblem.PolicyRestricted

            CameraState.ERROR_OTHER_RECOVERABLE_ERROR ->
                DeviceProblem.Interrupted

            CameraState.ERROR_CAMERA_FATAL_ERROR ->
                DeviceProblem.Failed("CAMERA_FATAL")

            null -> null

            else -> DeviceProblem.Failed("CAMERA_STATE_OTHER")
        }

        onProblem(problem)
    }
}
~~~

**Điều kiện:** dùng CameraX phiên bản có các `CameraState` constants tương ứng, đã tạo Camera qua `ProcessCameraProvider.bindToLifecycle`, có lifecycle owner đúng và permission camera nếu dùng capture API. `DeviceProblem` là model ứng dụng của phần 5, không phải CameraX API.

**Quan trọng:** khi error null, hàm minh họa trả `null` cho **vấn đề error**, không tự có nghĩa `CameraState.Type.OPEN` hay preview đã sẵn sàng. Sản phẩm thực cần dựa thêm vào `state.type`, trạng thái Surface/ImageCapture và các callback I/O.

### CameraX có thể tự phục hồi

Một số CameraX errors là recoverable và framework tự thử reopen/chuyển PENDING_OPEN. Không để coordinator riêng gọi unbind/rebind liên tục chỉ vì vừa thấy một error recoverable. Chọn quy tắc dựa trên CameraX state, thời gian chờ, intent user và test thiết bị thực.

## 12. Android Camera2: busy, disconnected và giới hạn thiết bị mở

Khi cần quyền kiểm soát thấp hơn, Camera2 cung cấp `CameraManager` và `CameraDevice.StateCallback`.

Một số tín hiệu:

| Camera2 signal | Diễn giải an toàn |
|---|---|
| `onOpened(camera)` | Đã mở một camera device, chưa bảo đảm stream/capture thành công |
| `onDisconnected(camera)` | Camera không còn usable; phải `close()` và cập nhật state |
| `onError(..., ERROR_CAMERA_IN_USE)` | Camera không mở được do đang được sử dụng |
| `onError(..., ERROR_MAX_CAMERAS_IN_USE)` | Giới hạn số camera được mở đã đạt |
| `onError(..., ERROR_CAMERA_DISABLED)` | Bị chính sách thiết bị vô hiệu |
| `onError(..., ERROR_CAMERA_DEVICE)` | Lỗi camera device, cần cleanup/phân loại |
| `onError(..., ERROR_CAMERA_SERVICE)` | Lỗi camera service nghiêm trọng |
| `CameraAccessException.CAMERA_IN_USE` | Mở/truy cập camera bị từ chối do trạng thái sử dụng theo API |
| `CameraAccessException.MAX_CAMERAS_IN_USE` | Không thể mở thêm camera với tài nguyên hiện tại |

Các callback/mã cụ thể phụ thuộc đường API và nơi exception xảy ra. **Không giả định mỗi trường hợp tranh chấp đều trả đúng cùng một code** hoặc luôn xác định được ứng dụng nào đang sử dụng.

### Camera2 AvailabilityCallback

~~~kotlin
import android.hardware.camera2.CameraManager
import android.os.Handler

class CameraAvailabilityWatcher(
    private val onChanged: (String, Boolean) -> Unit
) : CameraManager.AvailabilityCallback() {

    override fun onCameraAvailable(cameraId: String) {
        onChanged(cameraId, true)
    }

    override fun onCameraUnavailable(cameraId: String) {
        onChanged(cameraId, false)
    }
}
~~~

Đăng ký bằng `CameraManager.registerAvailabilityCallback(...)`, hủy đăng ký khi observer không còn cần. Callback có thể báo “unavailable” khi camera client khác đã mở, nhưng **đây không phải một khóa độc quyền mà app có thể giữ**.

Trong Android, camera client có priority; một client ưu tiên cao hơn có thể giành quyền mở camera khiến client khác bị ngắt. Danh sách camera ID hoặc availability **không bảo đảm** lần `openCamera()` kế tiếp sẽ thành công (time-of-check/time-of-use race).

### Mẫu quản lý StateCallback

~~~kotlin
val callback = object : CameraDevice.StateCallback() {
    override fun onOpened(camera: CameraDevice) {
        // Giữ ownership theo screenGeneration còn hiệu lực.
        // Nếu user rời màn hình, close ngay.
    }

    override fun onDisconnected(camera: CameraDevice) {
        camera.close()
        // Phát trạng thái temporarily unavailable.
    }

    override fun onError(
        camera: CameraDevice,
        error: Int
    ) {
        camera.close()

        val reason = when (error) {
            CameraDevice.StateCallback.ERROR_CAMERA_IN_USE,
            CameraDevice.StateCallback.ERROR_MAX_CAMERAS_IN_USE ->
                DeviceProblem.InUse

            CameraDevice.StateCallback.ERROR_CAMERA_DISABLED ->
                DeviceProblem.PolicyRestricted

            else -> DeviceProblem.Failed("CAMERA_DEVICE")
        }

        // Gửi reason về owner có lifecycle.
    }
}
~~~

**Điều kiện:** cần imports CameraDevice, xử lý quyền CAMERA, `CameraManager.openCamera` với handler/executor đúng API level, và **một owner** quản lý mở/đóng. Đoạn code là skeleton callback, không phải camera app chạy độc lập.

### Không retry trên main thread

`openCamera()` bất đồng bộ, nhưng việc tạo/đóng session, xử lý ảnh và reconfigure vẫn có chi phí. Tránh `Thread.sleep()` trên UI thread hoặc vòng retry dày trong callback. Dùng cơ chế scheduling/hủy được gắn lifecycle, chỉ gọi lại khi có lý do.

## 13. Camera capture thất bại khác camera open thất bại

Ngay cả khi CameraX đã mở được camera:

- ImageCapture có thể trả `ImageCaptureException`.
- Output URI/file có thể không ghi được do dung lượng.
- Camera preview surface có thể bị destroy khi màn hình thay đổi.
- Image analyzer có thể xử lý frame chậm, hàng đợi frame bị đầy.
- Flash/zoom/focus không hỗ trợ trong chế độ hiện tại.
- MediaStore/file provider có thể trả lỗi hoặc permission grant mất hiệu lực.

Không hiển thị **“Camera đang bị ứng dụng khác sử dụng”** khi nguyên nhân là **không ghi được file ảnh**.

### Phân lớp lỗi

~~~text
Acquire camera OK
  → Preview OK
  → User bấm Capture
  → Camera output OK
  → Local file write FAILED (storage full)
~~~

Trong trường hợp này:
- Thông báo: **“Không lưu được ảnh trên thiết bị. Kiểm tra dung lượng và thử lại.”** nếu engine đã xác nhận lỗi dung lượng.
- Giữ phiếu/ghi chú và các ảnh trước đó.
- Không yêu cầu người dùng cấp lại CAMERA.
- Dọn tệp tạm chưa hoàn chỉnh theo policy.
- Không báo ảnh đã đính kèm/sync khi chưa commit file/metadata.

## 14. Android microphone: app khác thu âm không luôn đồng nghĩa “microphone busy”

Trên Android, việc chia sẻ audio input có chính sách **priority, use case và quyền riêng tư**. Từ Android 10, hai app có thể cùng mở luồng thu nhưng một app chỉ nhận **silence** vì hệ thống ưu tiên client khác.

Vì vậy có thể xảy ra:

~~~text
AudioRecord đã INITIALIZED.
AudioRecord.startRecording() không ném lỗi.
App đọc sample liên tục nhưng hệ thống silenced capture.
Người dùng tưởng ghi âm thành công nhưng file không có tiếng.
~~~

**Không kết luận thiếu phần cứng từ một buffer toàn số 0.** Người dùng cũng có thể cố ý im lặng hoặc ở môi trường yên tĩnh. Phải dùng state/callback OS và quality indicators thích hợp, không đoán nguyên nhân chỉ từ mức âm lượng.

### Các tín hiệu nên theo dõi

- Có microphone feature/input route phù hợp.
- `RECORD_AUDIO` hiện được cấp.
- `AudioRecord.state == STATE_INITIALIZED` sau khi tạo.
- `recordingState` khi start/stop.
- `AudioRecordingConfiguration.isClientSilenced` khi nền tảng hỗ trợ.
- Audio device route thay đổi (microphone built-in, headset, Bluetooth).
- Capture callback nhận configuration changes.
- Privacy/foreground background restrictions và lỗi I/O.

### Snippet kiểm tra thiết bị

~~~kotlin
import android.content.Context
import android.content.pm.PackageManager
import android.media.AudioManager

fun hasAudioInputCapability(context: Context): Boolean {
    val hasMicFeature = context.packageManager.hasSystemFeature(
        PackageManager.FEATURE_MICROPHONE
    )
    val audio = context.getSystemService(
        Context.AUDIO_SERVICE
    ) as AudioManager

    val inputs = audio.getDevices(
        AudioManager.GET_DEVICES_INPUTS
    )
    return hasMicFeature || inputs.isNotEmpty()
}
~~~

Đây chỉ là **heuristic để hiển thị capability**, không phải bảo đảm mọi input route dùng được cho format/audio source của recorder. Trên thiết bị có mic qua USB/Bluetooth, cần xem sự thay đổi dynamic inputs.

### AudioRecordingCallback

Với những phiên bản Android hỗ trợ, `AudioRecord` hoặc `MediaRecorder` có thể đăng ký callback để biết thay đổi recording configuration, gồm việc capture bị silenced.

~~~kotlin
import android.media.AudioManager
import android.media.AudioRecordingConfiguration

val callback = object : AudioManager.AudioRecordingCallback() {
    override fun onRecordingConfigChanged(
        configs: List<AudioRecordingConfiguration>
    ) {
        val silenced = configs.any { config ->
            config.isClientSilenced
        }
        // Phát thông tin cho recorder owner.
        // Không phân tích audio hoặc sửa UI trực tiếp trên thread lạ.
    }
}

// registerAudioRecordingCallback(executor, callback)
// trên AudioRecord/MediaRecorder tương ứng theo API level.
// unregister khi session kết thúc.
~~~

**Điều kiện:** cấu hình AudioRecord/MediaRecorder, quyền RECORD_AUDIO, đúng API level và executor; `configs` cần được hiểu theo contract của callback đã đăng ký, không giả sử mọi record trong một callback thuộc duy nhất app nếu đang dùng callback toàn cục. Đây là ví dụ phần observer, chưa tạo recorder.

### Nếu đang bị silenced

- Không tiếp tục báo “Đang ghi âm thanh bình thường” mà không cảnh báo.
- Có thể dừng, pause hoặc đánh dấu đoạn clip không hợp lệ theo nghiệp vụ.
- Cho người dùng thử lại sau khi cuộc gọi/ứng dụng khác kết thúc hoặc nhập ghi chú.
- Không cố lấy capture bằng API không được cấp quyền.
- Không tự ghi audio nền khi user đã dừng.

## 15. Android sensors: không có accelerometer khác chưa có sự kiện

`SensorManager` cho phép lấy danh sách cảm biến. Một thiết bị không có loại cảm biến cần thiết có thể trả **null**:

~~~kotlin
import android.content.Context
import android.hardware.Sensor
import android.hardware.SensorManager

fun findAccelerometer(context: Context): Sensor? {
    val manager = context.getSystemService(
        Context.SENSOR_SERVICE
    ) as SensorManager

    return manager.getDefaultSensor(
        Sensor.TYPE_ACCELEROMETER
    )
}
~~~

Nếu null, app không được gắn listener vào Sensor bất kỳ và hứa đó là accelerometer.

### Có cảm biến nhưng không có event?

- Listener chưa được đăng ký thành công.
- Lifecycle đã dừng/huỷ đăng ký.
- Sensor rate/batch/latency hoặc tiết kiệm năng lượng ảnh hưởng callbacks.
- Sensor manager hoặc vendor driver có lỗi.
- Phần cứng thay đổi/hot plug ở một số lớp thiết bị.
- App sử dụng sai loại sensor hoặc kỳ vọng tần suất không được bảo đảm.

### Register/unregister theo lifecycle

~~~kotlin
class MotionObserver(
    private val manager: SensorManager,
    private val listener: SensorEventListener
) {
    private var active = false

    fun start(): Boolean {
        val sensor = manager.getDefaultSensor(
            Sensor.TYPE_ACCELEROMETER
        ) ?: return false

        active = manager.registerListener(
            listener,
            sensor,
            SensorManager.SENSOR_DELAY_NORMAL
        )
        return active
    }

    fun stop() {
        if (active) manager.unregisterListener(listener)
        active = false
    }
}
~~~

**Điều kiện:** import SensorEventListener và các classes trong android.hardware. Ví dụ chưa xử lý lifecycle callback cụ thể; call `stop()` ở thời điểm thích hợp, tránh đăng ký trùng. Trả false có thể do đăng ký không thành công, **không nhất thiết là phần cứng không tồn tại** nếu lần `getDefaultSensor` trước đó trả non-null.

### Đừng dựng giá trị giả

Nếu sensor chưa phát dữ liệu, hiện **“Chưa có dữ liệu từ cảm biến”**, không tự điền 0.0 m/s² và xem là một phép đo hợp lệ. Dùng timestamp/tính tươi mới của sample, đồng thời chú ý hệ quy chiếu và unit.

## 16. Android Bluetooth LE: có phần cứng nhưng radio tắt

Một ứng dụng kết nối máy đo BLE phải phân biệt:

1. Thiết bị **không hỗ trợ BLE** (FEATURE_BLUETOOTH_LE không có).
2. BLE được hỗ trợ nhưng **Bluetooth đang tắt**.
3. Bluetooth đang bật nhưng app **chưa có BLUETOOTH_SCAN/CONNECT** theo API/target.
4. Scan đã khởi chạy nhưng **không có thiết bị gần đó** hoặc thiết bị không quảng bá.
5. Scan bị giới hạn/throttled hoặc lỗi theo callback.
6. Thiết bị được tìm thấy nhưng connection bị từ chối/ngắt.

### Câu hỏi trước khi khởi chạy scan

- App cần chức năng BLE hay có đường nhập mã/QR?
- OS và thiết bị hỗ trợ BLE phù hợp không?
- Người dùng đã chủ động bấm Tìm thiết bị chưa?
- Các runtime permission cho scan/connect đã đủ theo version chưa?
- Bluetooth adapter hiện được bật chưa?
- Scan callback có báo lỗi không?
- Người dùng có thật sự ở vùng phủ sóng của thiết bị không?

Trên Android 12+ có các quyền **BLUETOOTH_SCAN/CONNECT** theo target/usage; trên các phiên bản cũ quy tắc scan và location liên quan khác. Kiểm tra API trước khi gọi các thuộc tính adapter có thể đòi permission; không đọc trạng thái bằng cách cố vượt permission check.

### Đừng đồng nhất “không thấy beacon” với “máy không có BLE”

Scan rỗng có thể do quảng bá bị tắt, RSSI yếu, pin beacon hết hoặc restriction/background scanning; không khẳng định thiết bị không hỗ trợ chỉ vì scan 5 giây chưa thấy máy đo.

## 17. Android NFC: adapter không tồn tại và adapter tắt khác nhau

~~~kotlin
import android.content.Context
import android.nfc.NfcAdapter

data class NfcCapability(
    val supported: Boolean,
    val enabled: Boolean
)

fun checkNfc(context: Context): NfcCapability {
    val adapter = NfcAdapter.getDefaultAdapter(context)
        ?: return NfcCapability(
            supported = false,
            enabled = false
        )

    return NfcCapability(
        supported = true,
        enabled = adapter.isEnabled
    )
}
~~~

**Điều kiện:** Manifest NFC permission/feature được cấu hình theo thiết kế, phần cứng reader mode được hỗ trợ và app foreground khi cần. `adapter == null` là dấu hiệu không có NFC adapter tương thích. `isEnabled == false` nghĩa NFC đang tắt, không phải thiết bị không có chip.

Một thiết bị hỗ trợ NFC vẫn có thể:
- Không đọc được loại tag đang quét.
- Đọc không xong vì tag rời vùng trường.
- Có session reader đã bị dừng khi Activity pause.
- Bị policy/device configuration hạn chế.

Fallback khi phù hợp: nhập mã thiết bị thủ công hoặc quét QR bằng camera (nếu camera khả dụng).

## 18. Android vị trí: location không phải một “GPS lock” duy nhất

Đối với tính năng **gắn vị trí phiếu**, cần phân biệt:

- Hardware/location services được hỗ trợ.
- OS location services đang bật hay tắt.
- Permission coarse/fine hiện có phù hợp.
- Provider khả dụng theo môi trường hiện tại.
- Độ chính xác và độ mới của vị trí đủ nghiệp vụ.
- Request time-out, app background hoặc user rời màn hình.

Một điện thoại không có tín hiệu GPS trong nhà **không đồng nghĩa mọi dịch vụ vị trí đều không hỗ trợ**; location provider có thể kết hợp Wi-Fi/cellular và những nguồn khác, tùy thiết bị/chính sách.

### Fallback có ngữ cảnh

Nếu cần địa điểm kiểm tra, cho phép **nhập địa chỉ** hoặc **chọn ghim trên bản đồ**. Không chuyển từ “GPS chưa cố định” sang “Bạn phải cấp Always Location” khi nhiệm vụ chỉ yêu cầu một tọa độ foreground.

## 19. Android: phân loại lỗi và cách hiển thị

| Tín hiệu | Domain state | UI nên nói | Hành động |
|---|---|---|---|
| `hasSystemFeature(FEATURE_CAMERA_ANY)==false` | UNSUPPORTED | Thiết bị không có camera được hỗ trợ. | Chọn ảnh |
| CameraX ERROR_CAMERA_IN_USE | IN_USE | Camera đang không sẵn sàng vì được sử dụng. | Thử lại/Chọn ảnh |
| CameraX ERROR_MAX_CAMERAS_IN_USE | IN_USE | Không thể mở thêm camera lúc này. | Chờ và thử lại |
| CameraX ERROR_CAMERA_DISABLED | POLICY_RESTRICTED | Camera bị hạn chế bởi thiết lập thiết bị. | Fallback, quản trị viên nếu cần |
| CameraX ERROR_OTHER_RECOVERABLE_ERROR | INTERRUPTED | Camera gặp lỗi tạm thời. | Chờ CameraX phục hồi, thử lại giới hạn |
| Camera2 onDisconnected | INTERRUPTED | Kết nối camera đã bị ngắt. | Đóng camera, mở lại khi hợp lệ |
| MediaRecorder/AudioRecord silenced callback | AUDIO_SILENCED | Hệ thống đang ưu tiên nguồn thu khác. | Dừng/Thử lại/Nhập văn bản |
| SensorManager.getDefaultSensor()==null | UNSUPPORTED hoặc không accessible theo API | Không tìm thấy cảm biến phù hợp. | Nhập dữ liệu khác |
| Bluetooth adapter powered off | SYSTEM_DISABLED | Bluetooth đang tắt. | Bật Bluetooth nếu muốn |
| BLE scan không thấy device | NO_RESULT | Chưa tìm thấy thiết bị gần đây. | Kiểm tra máy đo và thử lại |
| NFC adapter null | UNSUPPORTED | Thiết bị không có NFC phù hợp. | Nhập mã |
| NFC adapter disabled | SYSTEM_DISABLED | NFC đang tắt. | Bật NFC |
| Location provider unavailable | TEMP_UNAVAILABLE | Chưa thể lấy vị trí hiện tại. | Nhập địa chỉ |
| Permission denied | PERMISSION_REQUIRED | Ứng dụng chưa được phép dùng tính năng này. | Xin đúng lúc/Settings/fallback |

**Không map lỗi permission vào BUSY** hay map BUSY thành UNSUPPORTED. Nếu API không báo rõ nguyên nhân, hiển thị **“Chưa thể sử dụng camera lúc này”** thay vì tự khẳng định app khác đang chiếm.
## 20. iOS: kiểm tra hỗ trợ camera và quyền trước khi tạo phiên

Trên iOS, AVFoundation giúp phân biệt các kiểm tra **khác nhau**:

1. Thiết bị có capture device/position/format phù hợp không?
2. Người dùng/OS có cho app dùng camera không?
3. Session có cấu hình và mở được không?
4. Session đã mở có bị interruption, system pressure hoặc runtime error không?
5. Ảnh được chụp có lưu thành công không?

### Camera sau có hiện diện?

~~~swift
import AVFoundation

func hasBackCamera() -> Bool {
    AVCaptureDevice.default(
        .builtInWideAngleCamera,
        for: .video,
        position: .back
    ) != nil
}
~~~

`false` chỉ có nghĩa không tìm thấy đúng **device type + position** này, không chứng minh thiết bị không có camera nào khác. Nếu use case cho phép, hãy xem camera trước hoặc discovery session phù hợp.

### Quyền hiện tại

~~~swift
enum VideoAuthorization {
    case authorized, notDetermined, denied, restricted, unknown
}

func cameraPermissionSnapshot() -> VideoAuthorization {
    switch AVCaptureDevice.authorizationStatus(for: .video) {
    case .authorized: return .authorized
    case .notDetermined: return .notDetermined
    case .denied: return .denied
    case .restricted: return .restricted
    @unknown default: return .unknown
    }
}
~~~

**Điều kiện:** Info.plist phải có `NSCameraUsageDescription` khi app capture trực tiếp; nếu `.notDetermined`, requestAccess chỉ sau hành động có ngữ cảnh. `.authorized` không bảo đảm camera không bận; `.restricted` có thể do quản lý thiết bị, không phải người dùng bấm Từ chối.

## 21. AVCaptureSession interruption và camera đang bị client khác dùng

AVFoundation phát các notifications:

- `AVCaptureSession.wasInterruptedNotification`.
- `AVCaptureSession.interruptionEndedNotification`.
- `AVCaptureSession.runtimeErrorNotification`.

Trong notification bị ngắt, có thể đọc `AVCaptureSessionInterruptionReasonKey` để phân loại.

| Interruption reason | Ý nghĩa đúng |
|---|---|
| `.videoDeviceInUseByAnotherClient` | Video capture tạm không khả dụng do client khác |
| `.audioDeviceInUseByAnotherClient` | Audio capture tạm bị client/sự kiện khác chiếm |
| `.videoDeviceNotAvailableInBackground` | Camera không khả dụng trong nền |
| `.videoDeviceNotAvailableWithMultipleForegroundApps` | Một số chế độ nhiều foreground apps gây hạn chế camera |
| `.videoDeviceNotAvailableDueToSystemPressure` | Thiết bị chịu áp lực tài nguyên/nhiệt |
| Lý do mới/không rõ | Fallback chung, không suy ra app nào đang sử dụng |

**Không phải mọi interruption đều do app khác.** Camera bị cấm trong background và nhiệt cao không được xử lý bằng lời hướng dẫn đóng ứng dụng gọi video.

### Swift observer

~~~swift
import AVFoundation
import Foundation

final class CaptureIssueObserver {
    private let session: AVCaptureSession
    private var tokens: [NSObjectProtocol] = []

    var report: ((String) -> Void)?

    init(session: AVCaptureSession) {
        self.session = session

        tokens.append(NotificationCenter.default.addObserver(
            forName: AVCaptureSession.wasInterruptedNotification,
            object: session,
            queue: .main
        ) { [weak self] notification in
            let raw = (
                notification.userInfo?[
                    AVCaptureSessionInterruptionReasonKey
                ] as? NSNumber
            )?.intValue

            let text: String
            if let raw,
               let reason =
                   AVCaptureSession.InterruptionReason(
                       rawValue: raw
                   ) {
                switch reason {
                case .videoDeviceInUseByAnotherClient:
                    text = "Camera đang tạm bận."
                case .audioDeviceInUseByAnotherClient:
                    text = "Thiết bị thu âm tạm bị gián đoạn."
                case .videoDeviceNotAvailableInBackground:
                    text = "Camera dừng vì app ở nền."
                case .videoDeviceNotAvailableWithMultipleForegroundApps:
                    text = "Camera không sẵn trong chế độ màn hình này."
                case .videoDeviceNotAvailableDueToSystemPressure:
                    text = "Thiết bị đang chịu áp lực tài nguyên."
                @unknown default:
                    text = "Camera đang tạm bị gián đoạn."
                }
            } else {
                text = "Camera đang tạm bị gián đoạn."
            }
            self?.report?(text)
        })

        tokens.append(NotificationCenter.default.addObserver(
            forName: AVCaptureSession.interruptionEndedNotification,
            object: session,
            queue: .main
        ) { [weak self] _ in
            self?.report?("Có thể kiểm tra camera lại.")
        })
    }

    deinit {
        tokens.forEach(NotificationCenter.default.removeObserver)
    }
}
~~~

**Điều kiện:** skeleton chỉ quan sát một capture session đã được tạo; chưa tạo capture inputs/outputs hoặc quyền camera. Project cần kiểm tra phiên bản SDK và bổ sung xử lý `runtimeErrorNotification`. Nội dung callback chỉ là tín hiệu cho session owner; không `startRunning()` trực tiếp trong notification và không tự chụp ảnh.

### Đóng/mở capture đúng executor

`AVCaptureSession.startRunning()` là thao tác blocking; sử dụng serial session queue hoặc cơ chế async phù hợp thay vì gọi trên main thread. Camera session có owner và thế hệ request rõ, tránh nhiều màn hình cùng start/stop một session mà không điều phối.

## 22. Khi camera trên iOS tạm bận, phục hồi thế nào?

~~~text
User chọn Chụp ảnh
  → Camera tồn tại
  → Quyền authorized
  → Session OPENING
  → wasInterrupted: videoDeviceInUseByAnotherClient
  → UI: Camera tạm chưa sẵn, có thể thử lại
       [Thử lại] [Chọn ảnh] [Tiếp tục nhập phiếu]
  → interruptionEnded: chuyển READY_TO_RETRY
  → Chỉ mở lại khi vẫn có user intent và foreground
~~~

Phân biệt:

- **Background:** tạm dừng/release theo OS contract, không mở capture nền.
- **System pressure:** giảm tải, thử lại sau nếu còn nhu cầu.
- **Dùng bởi client khác:** chờ/cho retry có giới hạn, không ép đóng app khác.
- **Permission denied/restricted:** fallback và Settings theo ngữ cảnh, không retry mở camera.
- **Không có camera phù hợp:** không retry timer; lựa chọn PhotosPicker.
- **Runtime error:** cleanup, lưu diagnostic code đã lọc và đánh giá khôi phục.

`interruptionEnded` **không có nghĩa phải tự bấm chụp ảnh**. Người dùng có thể đã chuyển sang ảnh có sẵn hoặc rời màn hình.

## 23. iOS microphone: audio session interruptions

Trên iOS, microphone và recorder phụ thuộc quyền thu âm, input route, cấu hình AVAudioSession, session state và interruptions như cuộc gọi.

~~~text
T0 User bắt đầu ghi âm hợp lệ.
T1 App đang ghi sample.
T2 Cuộc gọi đến: audio session bị ngắt.
T3 App đánh dấu clip chưa hoàn tất, dừng/pausing theo policy.
T4 Cuộc gọi kết thúc, OS đưa tín hiệu có thể phục hồi.
T5 App kiểm tra lại intent, permission, route và screen owner.
~~~

### Khác biệt phiên bản API

- Với **iOS 26 và cũ hơn**, dùng `AVAudioSession.interruptionNotification` và `AVAudioSession.InterruptionType` với `.began`/`.ended` theo API tương ứng.
- Theo tài liệu Apple hiện hành, **iOS 27+** có thêm lifecycle notifications `didBecomeInactiveNotification`, `didBecomeActiveNotification` và `resumptionRecommendationNotification`; trong code mới Apple khuyên dùng các tín hiệu này. Kiểm tra deployment target và availability khi hỗ trợ nhiều iOS versions.

Mẫu cho iOS 17–26:

~~~swift
import AVFAudio

func handleAudioInterruption(_ notification: Notification) {
    guard let info = notification.userInfo,
          let number =
              info[AVAudioSessionInterruptionTypeKey] as? NSNumber,
          let kind = AVAudioSession.InterruptionType(
              rawValue: number.uintValue
          ) else { return }

    switch kind {
    case .began:
        // Tạm dừng recording, ghi trạng thái interrupted.
        break
    case .ended:
        // Kiểm tra intent/permission/input route.
        // Không ghi âm lại nếu user đã rời màn hình.
        break
    @unknown default:
        break
    }
}
~~~

Đăng ký observer với `AVAudioSession.interruptionNotification`, rồi remove khi owner không còn; đoạn code chỉ diễn giải thông báo, **không triển khai recorder**.

**Lưu ý riêng tư:** tự khôi phục playback theo recommendation và tự bắt đầu ghi âm **không phải cùng một quyết định**. Một chức năng ghi âm có thể yêu cầu user chủ động xác nhận khi quay lại.

## 24. Core Motion: thiếu accelerometer/gyro là kết quả hợp lệ

~~~swift
import CoreMotion

struct MotionFeatures {
    let accelerometer: Bool
    let gyro: Bool
    let deviceMotion: Bool
}

func motionFeatures() -> MotionFeatures {
    let manager = CMMotionManager()
    return MotionFeatures(
        accelerometer: manager.isAccelerometerAvailable,
        gyro: manager.isGyroAvailable,
        deviceMotion: manager.isDeviceMotionAvailable
    )
}
~~~

Không xem accelerometer thay thế gyro vì chúng đo thông số khác. `isAccelerometerAvailable=true` chỉ nói khả năng tồn tại, **không bảo đảm sample đến** nếu app chưa đăng ký listener, đã bị dừng hoặc không còn foreground.

### Lấy sample và stop theo lifecycle

~~~swift
import CoreMotion

final class MotionSampler {
    private let manager = CMMotionManager()

    func start() -> Bool {
        guard manager.isAccelerometerAvailable else {
            return false
        }

        manager.accelerometerUpdateInterval = 0.1
        manager.startAccelerometerUpdates(
            to: OperationQueue.main
        ) { sample, error in
            guard error == nil, let sample else { return }
            let x = sample.acceleration.x
            let stamp = sample.timestamp
            // Gửi sample có unit/timestamp đến state owner.
            _ = (x, stamp)
        }
        return true
    }

    func stop() {
        manager.stopAccelerometerUpdates()
    }
}
~~~

**0,1 giây là cấu hình yêu cầu**, không bảo đảm mỗi callback đúng thời gian đó. Với tính toán tốn CPU, dùng operation queue riêng phù hợp và publish UI trên MainActor.

## 25. Core Bluetooth: không có BLE khác radio powered off

`CBCentralManager` báo qua `centralManagerDidUpdateState`:

| State | Ý nghĩa |
|---|---|
| `.unknown` | Chưa biết, chờ update |
| `.resetting` | Service đang reset, chưa kết luận thiếu BLE |
| `.unsupported` | Nền tảng không hỗ trợ BLE cần dùng |
| `.unauthorized` | Không có quyền tương ứng |
| `.poweredOff` | Radio Bluetooth đang tắt |
| `.poweredOn` | Có thể bắt đầu scan theo user intent, chưa bảo đảm tìm thấy peripheral |

~~~swift
import CoreBluetooth

final class BleFeatureOwner: NSObject, CBCentralManagerDelegate {
    private var central: CBCentralManager!

    override init() {
        super.init()
        central = CBCentralManager(
            delegate: self,
            queue: nil
        )
    }

    func centralManagerDidUpdateState(
        _ central: CBCentralManager
    ) {
        switch central.state {
        case .poweredOn:
            // Scan nếu user còn muốn tìm peripheral.
            break
        case .poweredOff:
            // Hướng dẫn bật Bluetooth, cho nhập serial.
            break
        case .unsupported:
            // Không hỗ trợ BLE use case này.
            break
        case .unauthorized:
            // Hướng dẫn quyền nếu phù hợp.
            break
        case .resetting, .unknown:
            // Chờ, không gán unsupported.
            break
        @unknown default:
            break
        }
    }
}
~~~

**Điều kiện:** Info.plist Bluetooth usage description/entitlements theo use case, owner/lifecycle scanner, và xử lý duplicate/reconnect. BLE `.poweredOn` không bảo đảm peripheral mục tiêu có mặt: nó có thể tắt, hết pin, ở ngoài tầm hoặc chưa quảng bá.

## 26. Core NFC: có reader support không đồng nghĩa đọc tag thành công

Một kiểm tra khả năng cho NDEF:

~~~swift
import CoreNFC

func supportsNdefReading() -> Bool {
    NFCNDEFReaderSession.readingAvailable
}
~~~

Đây là khả năng **NDEF reading**, không chứng minh tất cả loại NFC tag/protocol đều được hỗ trợ. Nếu session được mở nhưng tag rời khỏi vùng quét, user hủy, app background hoặc session invalidate, phải map error đúng trường hợp thay vì luôn gọi “NFC đang bị app khác sử dụng”.

App cần entitlement, Info.plist usage description và reader session configuration phù hợp với chức năng; nếu không thể quét, cung cấp **nhập mã thủ công hoặc QR** khi nghiệp vụ cho phép.

## 27. Core Location: thiếu tọa độ chưa đủ kết luận thiết bị không hỗ trợ

Core Location có thể dựa vào nhiều nguồn (GNSS/GPS, Wi-Fi và cellular theo thiết bị). Một lần `requestLocation()` không nhận được dữ liệu có thể do:

- Permission khi sử dụng app chưa được cấp.
- Location Services đang tắt.
- Vị trí chỉ có approximate/reduced accuracy.
- Tín hiệu kém trong nhà.
- Timeout hoặc lỗi provider.
- User rời màn hình hoặc request không còn hợp lệ.

**Thiếu GPS chuyên dụng không đồng nghĩa không có khả năng định vị**. Với phiếu bảo trì, nhập địa chỉ hoặc chọn vị trí trên bản đồ là fallback hữu ích.

## 28. iOS: bảng xử lý theo nguyên nhân

| Tín hiệu | Domain reason | Hướng xử lý |
|---|---|---|
| CaptureDevice default nil cho một loại/position | Unsupported selected configuration | Thử camera khác/phần ảnh có sẵn |
| `videoDeviceInUseByAnotherClient` | InUse | Chờ/thử lại/PhotosPicker |
| `videoDeviceNotAvailableInBackground` | Interrupted | Tạm dừng, foreground và user intent |
| `videoDeviceNotAvailableDueToSystemPressure` | Interrupted/pressure | Giảm tải, chờ, fallback |
| Audio interruption began/inactive | Interrupted | Dừng/pause recorder, bảo toàn dữ liệu hợp lệ |
| `isAccelerometerAvailable=false` | Unsupported sensor | Thao tác thay thế |
| CBCentralManager unsupported | Unsupported BLE | Nhập serial/QR |
| CBCentralManager poweredOff | SystemDisabled | Mời user bật nếu muốn |
| NFC readingAvailable false | Unsupported NDEF use case | Nhập mã/QR |
| CoreLocation services disabled | SystemDisabled | Nhập địa chỉ |
| AVAuthorizationStatus restricted | PolicyRestricted | Fallback/thiết bị quản lý |

Không coi permission denied là BUSY hay coi lỗi do nhiều foreground apps là hỏng phần cứng. Khi framework không cho biết chính xác nguyên nhân, chọn thông báo trung tính.
## 29. Tầng điều phối chung: một owner cho một phiên phần cứng

App không nên để mọi View/Fragment tự mở camera hoặc microphone. Một **resource coordinator** ở tầng feature có thể quản lý:

- Loại resource và cấu hình (camera trước/sau, mic route, BLE scanner).
- Screen/account generation và user intent.
- Trạng thái acquire, active, interrupted, releasing.
- Mã lỗi domain, số lượt retry và thời điểm retry tiếp theo.
- Hành động stop/close/cleanup có thể lặp an toàn.
- Luồng StateFlow/Observable state cho UI.

~~~mermaid
sequenceDiagram
    participant UI as UI/Screen
    participant VM as ViewModel/State Owner
    participant CO as ResourceCoordinator
    participant OS as Android/iOS Hardware API
    UI->>VM: Chọn Chụp ảnh
    VM->>CO: open(requestId, screenGeneration)
    CO->>OS: Check permission và acquire
    alt Mở thành công và request còn hợp lệ
        OS-->>CO: OPEN/ACTIVE
        CO-->>VM: ACTIVE
        VM-->>UI: Hiện preview
    else Busy/Interrupted
        OS-->>CO: InUse/Interruption
        CO-->>VM: Unavailable(reason)
        VM-->>UI: Thử lại/Chọn ảnh khác
    else Callback đến sau khi user rời màn hình
        OS-->>CO: OPENED (late)
        CO->>OS: close/release
        CO-->>VM: Bỏ qua kết quả cũ
    end
~~~

**Không gọi API acquire hai lần song song cho cùng camera session.** Dùng mutex/serial queue/actor hoặc lifecycle gate nếu logic được gọi từ nhiều nguồn.

### Chọn ranh giới owner

- Android: ViewModel có thể giữ trạng thái nghiệp vụ, nhưng **Camera/Preview use case phải bind lifecycle owner** phù hợp; đừng để ViewModel giữ Activity/View reference đã destroy.
- iOS: SwiftUI View hiện state; AVFoundation session owner và session queue sở hữu `AVCaptureSession`; View teardown/cancel cần invalidate request.
- Background worker không được tự mở camera hoặc microphone chỉ vì outbox đang pending; capture là tương tác foreground và có quyền riêng.
- Các callback OS có thể về trên thread khác; chỉ publish UI trên Main thread/actor.

## 30. Android: hàm quyết định retry có thể unit-test

Một policy thuần giúp không gộp unsupported/denied và busy vào chung một timer.

~~~kotlin
enum class ProblemKind {
    UNSUPPORTED,
    PERMISSION,
    SYSTEM_DISABLED,
    IN_USE,
    INTERRUPTED,
    RESTRICTED,
    FATAL
}

data class RetryContext(
    val problem: ProblemKind,
    val attempt: Int,
    val maxAttempts: Int,
    val screenVisible: Boolean,
    val userStillWantsCapture: Boolean,
    val sameAccountAndScreen: Boolean
)

fun shouldAutoRetry(context: RetryContext): Boolean {
    val transient =
        context.problem == ProblemKind.IN_USE ||
        context.problem == ProblemKind.INTERRUPTED

    return transient &&
        context.screenVisible &&
        context.userStillWantsCapture &&
        context.sameAccountAndScreen &&
        context.attempt < context.maxAttempts
}
~~~

Nếu `shouldAutoRetry` trả true, coordinator vẫn cần kiểm tra lại permission/capability **ngay trước lần acquire thực tế**, đếm attempt và huỷ timer khi screen/intent thay đổi. Đây chỉ là predicate, không phải scheduler.

### Test logic mẫu

~~~kotlin
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class RetryPolicyTest {
    @Test
    fun busyWhileVisibleCanRetryWithinBudget() {
        assertTrue(
            shouldAutoRetry(
                RetryContext(
                    problem = ProblemKind.IN_USE,
                    attempt = 0,
                    maxAttempts = 2,
                    screenVisible = true,
                    userStillWantsCapture = true,
                    sameAccountAndScreen = true
                )
            )
        )
    }

    @Test
    fun unsupportedNeverRetriesOnTimer() {
        assertFalse(
            shouldAutoRetry(
                RetryContext(
                    problem = ProblemKind.UNSUPPORTED,
                    attempt = 0,
                    maxAttempts = 2,
                    screenVisible = true,
                    userStillWantsCapture = true,
                    sameAccountAndScreen = true
                )
            )
        )
    }

    @Test
    fun oldScreenDoesNotRetry() {
        assertFalse(
            shouldAutoRetry(
                RetryContext(
                    problem = ProblemKind.INTERRUPTED,
                    attempt = 1,
                    maxAttempts = 2,
                    screenVisible = true,
                    userStillWantsCapture = true,
                    sameAccountAndScreen = false
                )
            )
        )
    }
}
~~~

**Điều kiện:** JUnit/Android Kotlin test setup, các classes/hàm trên ở cùng module/package. Các test chỉ xác minh policy, **không chứng minh** CameraX/iOS AVFoundation thực sự nhả resource hoặc hardware mở lại.

### Retry tự động có cần không?

Không nhất thiết. Với camera đang bận và UI có nút **“Thử lại”**, đôi khi chỉ retry theo hành động rõ ràng là đủ, dễ giải thích và giảm tranh chấp. Chọn policy theo UX và nền tảng, không tự lặp để tăng số lần camera mở.

## 31. SwiftUI owner: generation guard tránh callback mở lại sau khi rời màn hình

SwiftUI View có thể được dựng lại khi điều hướng; trạng thái camera phải có owner bền vững theo tính năng, không để callback từ màn hình cũ sửa một phiên mới.

~~~swift
import Foundation
import Combine

@MainActor
final class CapturePresentationOwner: ObservableObject {
    enum State: Equatable {
        case idle
        case opening
        case active
        case interrupted(String)
        case unsupported
    }

    @Published private(set) var state: State = .idle

    private var generation = 0
    private var userWantsCapture = false

    func userRequestedCamera() -> Int {
        generation += 1
        userWantsCapture = true
        state = .opening
        return generation
    }

    func onCameraOpened(for request: Int) -> Bool {
        guard request == generation,
              userWantsCapture else {
            return false
        }
        state = .active
        return true
    }

    func onCameraInterrupted(
        for request: Int,
        explanation: String
    ) {
        guard request == generation else { return }
        state = .interrupted(explanation)
    }

    func leaveScreen() {
        generation += 1
        userWantsCapture = false
        state = .idle
    }
}
~~~

**Điều kiện:** ví dụ chỉ điều phối presentation state và guard, không sở hữu AVCaptureSession hoặc xử lý permission. Khi callback `onCameraOpened` trả false, resource owner **phải close/release camera vừa mở**. Nếu dùng account/session, generation cần thay đổi khi logout/account switch, không chỉ leaveScreen.

### Vì sao không dùng một Boolean “cameraIsOpen”?

Boolean không cho biết:
- Phiên camera đang thuộc màn hình nào.
- Có đang mở dở không.
- Lỗi do unsupported hay busy.
- Result thuộc request cũ hay mới.
- Đã có một worker/screen khác tự mở resource chưa.

Một state machine và request identity giúp tránh retry/cleanup nhầm session.

## 32. Làm sạch tài nguyên khi lỗi hoặc app đổi lifecycle

| Resource | Khi user rời tính năng | Rủi ro nếu quên cleanup |
|---|---|---|
| CameraX | Unbind use cases thuộc owner, release preview/analyzer | Camera app khác khó mở, leak surface |
| Camera2 | Close CameraCaptureSession/CameraDevice, readers/surfaces | Tự giữ camera khiến app khác bị busy |
| AudioRecord | stop/release; hủy callback | Mic bị giữ, file âm thanh lỗi |
| MediaRecorder | stop/reset/release theo state API | Giữ codec/mic, tệp dở dang |
| SensorManager listener | unregisterListener | Tốn pin, tiếp tục lấy data không cần |
| BLE scanner/GATT | stopScan/close kết nối theo lifecycle | Scan chạy nền, tiêu pin |
| NFC reader mode | disableReaderMode khi Activity dừng | Reader mode/UX không đúng lifecycle |
| AVCaptureSession | stopRunning và hủy observers theo ownership | Camera tiếp tục giữ tài nguyên |
| AVAudioSession/recorder | stop/close/deactivate khi phù hợp | Audio route/interruption khó phục hồi |
| CMMotionManager | stop updates | Cảm biến tiếp tục phát dữ liệu |
| CBCentralManager scan | stopScan, ngắt khi policy yêu cầu | Pin và permission burden |
| CoreNFC session | invalidate/dừng theo contract | Session UI vẫn treo |

**Cleanup idempotent:** `stop()` gọi lần hai không nên làm crash hoặc xóa file hợp lệ. Phân biệt **file đã hoàn tất và commit** với file tạm của phiên capture vừa lỗi.

### Không close resource của owner khác

Nếu hai màn hình share một camera coordinator, lệnh “unbindAll” hoặc `close()` không kiểm tra ownership có thể dừng session mà tính năng khác đang dùng. Một resource manager nên biết phiên nào mình sở hữu; app khác quản lý capture resource độc lập qua OS.

## 33. Xử lý nhiệt, pin và đa cửa sổ

Phần cứng có thể bị giới hạn không phải vì thiếu camera hay permission:

- Thiết bị nóng khiến camera FPS/resolution hoặc session bị gián đoạn.
- Một số camera stream combinations vượt sức xử lý ISP.
- App đang split-screen/multi-window/Picture in Picture, không thể giữ capture theo policy/OS.
- Battery saver, low-power mode hoặc hạn chế background ảnh hưởng hoạt động cảm biến/radio.
- Một tác vụ scan BLE liên tục gây tiêu pin và bị nền tảng giới hạn.
- Mở camera + encode video + ML realtime có thể làm cả preview lẫn UI giật.

### Chính sách giảm tải

1. Khi có pressure, dừng tính năng không thiết yếu.
2. Giảm FPS/độ phân giải hoặc camera use cases khi framework cho phép và điều đó đúng nghiệp vụ.
3. Dời xử lý ML/ảnh nặng khỏi main/UI thread.
4. Đóng device/session khi không sử dụng.
5. Không tăng retry liên tục khi máy quá nhiệt.
6. Hiển thị trạng thái đang chờ và phương án chọn ảnh/nhập thủ công.
7. Test trên thiết bị thật trong các mức pin/nhiệt khác nhau, không chỉ simulator.

**Không tự hứa thermal condition sẽ hết trong một số giây cố định.** Chỉ báo retry khi framework/trạng thái thực tế và user intent phù hợp.

## 34. Quyền riêng tư và bảo mật khi fallback

Một phương án thay thế chỉ tốt nếu giữ được quyền riêng tư:

- Chọn ảnh có sẵn: ưu tiên Android Photo Picker/iOS PhotosPicker, **không xin quyền đọc cả thư viện** chỉ vì camera đang bận.
- Nhập mã thiết bị: validate mã/owner; không dùng mã thủ công để bỏ qua backend authorization.
- Nhập vị trí: phân biệt địa chỉ user nhập với GPS đo được; không gắn nhãn “vị trí xác thực” nếu không có kiểm chứng.
- Ghi chú text: không đính kèm một audio file rỗng/hỏng rồi gọi hoàn tất.
- Local draft: dữ liệu của account A không lộ sang account B sau logout.
- Upload sau reconnect: cần server authorization và quyền hiện hành; permission camera/mic OS không thay quyền sửa phiếu trên backend.
- Telemetry: chỉ log domain reason/API error code/screen generation đã ẩn danh nếu cần, không log voice, GPS, ảnh hoặc số serial thật.
- Nếu phần cứng đang bị hệ thống/ứng dụng khác ưu tiên, **không dùng API không được phép để giành quyền hoặc thu âm client khác**.

### Dữ liệu nhạy cảm và rollback

Một lần lỗi capture không tự rollback local database transaction đã commit trước đó. Khi ghi ảnh/audio ra file và metadata DB, cần quy trình temp/finalize/cleanup có thể chạy lại. Không tự xóa cả phiếu đã lưu vì một frame camera không thành công.

### Thông báo phù hợp

> **Camera chưa sẵn sàng.** Bạn có thể thử lại sau hoặc chọn ảnh đã lưu. Ghi chú đang nhập vẫn được giữ.

> **Máy này không có cảm biến chuyển động cần thiết.** Bạn có thể nhập kết quả đo thủ công nếu quy trình cho phép.

> **Bluetooth đang tắt.** Bật Bluetooth khi muốn tìm máy đo, hoặc nhập mã thiết bị.

Đây là những thông điệp có nguyên nhân, lựa chọn và không đưa ra khẳng định vượt bằng chứng.
## 35. Ma trận kiểm thử capability, tranh chấp và phục hồi

Những trường hợp dưới đây là **test plan**, không phải kết quả đã thực thi. Hãy dùng fake provider để điều khiển thứ tự sự kiện, đồng thời xác nhận trên thiết bị thật khi kiểm thử resource contention.

| ID | Điều kiện test | Kết quả mong đợi |
|---|---|---|
| DS-01 | Android không có FEATURE_CAMERA_ANY | Camera unsupported, có lựa chọn ảnh sẵn |
| DS-02 | Có camera sau, không có camera trước | Không gọi mọi camera là unsupported |
| DS-03 | Android CAMERA permission chưa cấp | Xin đúng lúc; không tự gán camera busy |
| DS-04 | Android camera policy disabled | Thông báo hạn chế, không retry vô hạn |
| DS-05 | CameraX ERROR_CAMERA_IN_USE | UI bận, retry/fallback, không prompt lại permission |
| DS-06 | CameraX ERROR_MAX_CAMERAS_IN_USE | Không mở thêm camera, dừng khi hết budget |
| DS-07 | CameraX PENDING_OPEN tạm thời | Chờ/quan sát framework, không rebind liên tục |
| DS-08 | CameraX recoverable error rồi mở thành công | Trạng thái về ACTIVE hợp lệ |
| DS-09 | CameraX fatal error | Cleanup, mã lỗi khác với busy |
| DS-10 | Camera2 onDisconnected sau OPEN | Đóng device/session, giữ bản nháp |
| DS-11 | Camera2 error CAMERA_IN_USE lúc open | Không khẳng định thiết bị thiếu camera |
| DS-12 | Camera2 AvailabilityCallback báo unavailable | Không coi đó là khóa truy cập chắc chắn |
| DS-13 | AvailabilityCallback available nhưng open thất bại | Xử lý TOCTOU race, không crash |
| DS-14 | User bấm Chụp hai lần khi OPENING | Chỉ một owner/session open hoặc xử lý idempotent |
| DS-15 | Callback OPENED tới sau khi leaveScreen | Release camera, không tự chụp |
| DS-16 | Callback camera A tới sau account switch B | Không lưu ảnh sang phiếu/account B |
| DS-17 | Android Activity recreation khi camera active | Không rò surface/device owner cũ |
| DS-18 | Android app vào background | Release/suspend đúng lifecycle |
| DS-19 | Camera preview vẫn chạy nhưng file write bị FULL | Lỗi storage, không hiển thị camera busy |
| DS-20 | ImageCapture không trả ảnh hợp lệ | Không tự thêm file/URI giả vào form |
| DS-21 | Chọn ảnh qua Android Photo Picker | Không cần quyền toàn thư viện cho selected item |
| DS-22 | Photo picker Cancel | Không thay các ảnh đã lưu hợp lệ |
| DS-23 | Android thiếu microphone feature | Ghi âm không hỗ trợ, có nhập text |
| DS-24 | AudioRecord chưa STATE_INITIALIZED | Không báo đang ghi |
| DS-25 | AudioRecord start nhưng capture isClientSilenced | Cảnh báo/dừng hoặc đánh dấu clip không hợp lệ |
| DS-26 | Người dùng im lặng nhưng OS không silenced | Không kết luận app khác chiếm mic chỉ từ zero samples |
| DS-27 | Cuộc gọi kết thúc và audio route đổi | Kiểm tra route/intent trước khi tiếp tục |
| DS-28 | RECORD_AUDIO bị thu hồi giữa session | Stop/cleanup, không lưu file hỏng |
| DS-29 | Android không có accelerometer | Sensor null, có phương án nhập thủ công |
| DS-30 | Sensor có nhưng registerListener false | Phân loại unavailable, không tự gọi hardware absent |
| DS-31 | Sensor không có sample ngay | UI “đang chờ” thay vì sample 0 giả |
| DS-32 | Sensor stop khi rời màn hình | Không tiếp tục tốn pin/đọc dữ liệu |
| DS-33 | Android không có FEATURE_BLUETOOTH_LE | Chặn scan BLE, cho nhập serial |
| DS-34 | BLE có nhưng adapter tắt | SystemDisabled, không báo unsupported |
| DS-35 | BLE scan chưa tìm thấy peripheral | Empty result, không kết luận radio hỏng |
| DS-36 | BLE scan lỗi/permission thiếu | Map theo API/SDK thay vì chung busy |
| DS-37 | Android không có NFC adapter | Unsupported, nhập mã/QR |
| DS-38 | NFC adapter có nhưng disabled | Hướng dẫn bật NFC khi user cần |
| DS-39 | NFC reader mode bị pause | Tắt reader mode, không giữ session |
| DS-40 | Location provider timeout trong nhà | Cho nhập địa chỉ, không yêu cầu Always |
| DS-41 | iOS thiếu back-camera type đang yêu cầu | Thử camera khác, chọn PhotosPicker |
| DS-42 | iOS camera authorization denied | Không gọi startRunning, fallback |
| DS-43 | iOS videoDeviceInUseByAnotherClient | Phát trạng thái bận đúng, không nêu tên app |
| DS-44 | iOS audioDeviceInUseByAnotherClient | Phân loại audio interruption đúng |
| DS-45 | iOS videoDeviceNotAvailableInBackground | Không tự acquire khi background |
| DS-46 | iOS multiple foreground apps hạn chế camera | Hướng dẫn về chế độ màn hình, không báo thiếu camera |
| DS-47 | iOS system pressure interruption | Giảm tải/dừng, retry có điều kiện |
| DS-48 | iOS interruptionEnded sau user rời màn hình | Không tự mở capture |
| DS-49 | iOS runtimeErrorNotification | Cleanup, diagnostics, không mất draft |
| DS-50 | AVAudioSession interruption khi ghi âm | Pause/dừng, chỉ resume khi intent hợp lệ |
| DS-51 | iOS 17 audio interruption handling | Dùng notifications tương thích target |
| DS-52 | iOS 27+ audio lifecycle mới | Chỉ dùng API mới khi available, không crash máy cũ |
| DS-53 | CMMotionManager accelerometer unavailable | Không tạo mẫu giả, có fallback |
| DS-54 | CMMotionManager có nhưng no callback | Giới hạn chờ, stop khi rời feature |
| DS-55 | CBCentralManager unsupported | Không hỗ trợ BLE, nhập serial |
| DS-56 | CBCentralManager poweredOff | Hướng dẫn bật, không nhầm permission |
| DS-57 | CBCentralManager unauthorized | Quyền bị từ chối, không spam prompt |
| DS-58 | CBCentralManager resetting | Trạng thái tạm, không kết luận thiếu BLE |
| DS-59 | BLE .poweredOn, không tìm được thiết bị | Retry hữu hạn, kiểm tra peripheral |
| DS-60 | NFC readingAvailable false | Chức năng NDEF không sẵn, nhập mã |
| DS-61 | NFC session user cancel | Không tiếp tục reader/giữ session |
| DS-62 | Location Services off | SystemDisabled, nhập địa chỉ |
| DS-63 | Location authorized nhưng không có fix | No result, không báo thiếu quyền |
| DS-64 | App foreground sau khi OS permission đổi | Recheck trước khi sử dụng |
| DS-65 | Retry budget đã hết | Không lặp camera open, giữ fallback |
| DS-66 | User chọn ảnh khi camera đang retry | Hủy retry và release camera |
| DS-67 | User logout khi resource đang opening | Đóng late resource, không gắn dữ liệu sai account |
| DS-68 | Process death trong lúc camera opening | Không còn state giả ACTIVE khi mở lại |
| DS-69 | File ảnh/audio chưa finalize khi error | Cleanup, không báo đã đính kèm |
| DS-70 | Offline local commit xong, camera lỗi | Đã lưu local vẫn đúng; chưa báo synced |
| DS-71 | Server từ chối upload với 403 | Không gọi đó là lỗi phần cứng |
| DS-72 | TalkBack/VoiceOver với trạng thái bận | Đọc nguyên nhân và nút fallback |
| DS-73 | Font scale/Dynamic Type lớn | Nút Thử lại/Chọn ảnh không bị cắt |
| DS-74 | Thermal pressure hoặc pin yếu | Tạm dừng/giảm tải, không retry gấp |
| DS-75 | App không có phần cứng tùy chọn trên store | Vẫn cài/chạy được nếu required=false và policy cho phép |
| DS-76 | Feature camera bắt buộc theo an toàn | Không tạo bằng chứng giả, giới hạn riêng tính năng |
| DS-77 | Log camera/audio/scan failure | Không chứa ảnh, GPS, audio, serial thật hoặc token |
| DS-78 | Session release gọi hai lần | Không crash; không close session của owner khác |
| DS-79 | Một app khác giành camera trong lúc preview | App nhận interruption/disconnect và phục hồi đúng |
| DS-80 | Simulator/emulator không có thiết bị ngoại vi | Test không suy kết quả hardware thực, dùng thiết bị thật |

**Kết quả chưa chạy phải ghi NOT RUN**, không điền PASS từ việc đã viết code. Với những race khó tái tạo, cần fake scheduler/barriers và ít nhất một vòng kiểm thử trên thiết bị thực có OS/firmware phù hợp.

## 36. Bài thực hành: hai thiết bị, nhiều lý do “không sẵn sàng”

### 36.1. Bối cảnh và giả định duy nhất

Nhân viên **worker-A** có quyền tạo bản nháp cho phiếu bảo trì **#42**. Backend hiện có phiếu #42, **revision 5**, ghi chú “Cần kiểm tra bộ lọc”; không có ảnh hay âm thanh mới nào được server xác nhận.

Worker-A dùng:

- **Android A:** thiết bị thử nghiệm **Android 14 (API 34)**, có camera và microphone, **không có NFC**, không có accelerometer. OS camera/microphone permission đã được cấp lúc khởi đầu.
- **iPhone I:** thiết bị thử nghiệm chạy **iOS 17**, có camera, microphone, BLE và PhotosPicker; camera permission đã được cấp.
- Hai máy có database/cache nháp riêng; **không tự hợp nhất** thành một server revision khi chưa được backend xác nhận.
- Người dùng có thể **chọn ảnh bằng picker, nhập ghi chú/serial thủ công** khi hardware không sẵn sàng.
- Các kết quả lỗi framework được **giả lập như bằng chứng chắc chắn trong đề**, không suy từ các callback vắng mặt.
- Backend chỉ cập nhật revision khi chấp nhận mutation. Quyền backend khác OS permission.
- File temp ghi âm bị interrupted/silenced sẽ bị hủy theo policy; chỉ file đã hoàn tất và được user xác nhận mới được đính kèm.
- Các thời điểm đều thuộc **15/12/2026, giờ Việt Nam UTC+7**.

### 36.2. Một timeline liên tục

| Mốc | Giờ | Sự kiện |
|---|---|---|
| T0 | 08:00 | A và I mở phiếu #42 rev5; không yêu cầu cảm biến tự động khi chỉ xem phiếu |
| T1 | 08:05 | Android A bấm **Chụp ảnh**; CameraX báo `ERROR_CAMERA_IN_USE` vì camera client khác đang ưu tiên. Không có ảnh từ camera |
| T2 | 08:07 | A chọn ảnh có sẵn bằng Android Photo Picker, nhận **IMG-A1**, lưu bản sao hợp lệ vào local draft |
| T3 | 08:09 | A bấm **Đọc gia tốc**, `SensorManager.getDefaultSensor(TYPE_ACCELEROMETER)` trả **null**; A nhập mô tả “Đo thủ công”, không có sensor sample |
| T4 | 08:12 | A bấm **Quét NFC**, `NfcAdapter.getDefaultAdapter` trả **null**; A nhập mã thiết bị **MX-17** bằng bàn phím |
| T5 | 08:15 | A thử **Ghi âm**; AudioRecord khởi tạo nhưng OS callback cho biết `isClientSilenced=true` do audio client ưu tiên hơn. A dừng ghi, không lưu audio |
| T6 | 08:20 | Android A mất mạng, bấm **Lưu bản nháp**. DB transaction commit ghi chú “Đo thủ công”, ảnh IMG-A1, serial MX-17 và pending operation **op-a1**. Chưa có server ack |
| T7 | 08:22 | Trên iPhone I, A chọn **Chụp ảnh**; `AVCaptureSession.wasInterruptedNotification` có reason **videoDeviceInUseByAnotherClient**. Không có ảnh từ camera |
| T8 | 08:24 | I chọn ảnh bằng PhotosPicker, nhận **IMG-I1** để đính kèm nháp |
| T9 | 08:26 | I bấm **Quét BLE**, `CBCentralManager.state = .poweredOff`. A nhập mã **BLE-77** thủ công, không có scan thành công |
| T10 | 08:30 | I vào background khi vẫn còn một request camera cũ chờ; đến lúc quay lại, reason interruptionEnded được gửi, nhưng A đã rời màn hình camera |
| T11 | 08:35 | I mất mạng và **Lưu bản nháp**: IMG-I1, serial BLE-77, ghi chú “Đã kiểm tra ảnh”; DB commit pending operation **op-i1** |
| T12 | 09:00 | Android A có mạng lại, **worker-A logout**, **worker-B login**. Operation op-a1 và file IMG-A1 thuộc A, không được gửi bằng phiên B |
| T13 | 09:10 | iPhone I reconnect, cố sync op-i1 nhưng backend trả **403** vì quyền sửa #42 của A đã bị thu hồi. Không có ack mutation |
| T14 | 09:20 | Người dùng tiếp tục xem phiên B trên Android và ghi chú văn bản bình thường; app không tự khởi động camera/mic |

### 36.3. Bài toán

1. Tại T1, vì sao `ERROR_CAMERA_IN_USE` **không** chứng minh Android thiếu camera?
2. Tại T2, Android Photo Picker có cần cấp quyền đọc cả thư viện không? Vì sao IMG-A1 chỉ thuộc local draft?
3. Tại T3, với `getDefaultSensor()==null`, app được gắn giá trị gia tốc 0 m/s² và nói là đã đo không?
4. Tại T4, null NFC adapter khác NFC disabled như thế nào? Vì sao nhập MX-17 thủ công có thể hợp lệ?
5. Tại T5, vì sao AudioRecord đã initialized không bảo đảm file chứa tiếng? Nên xử lý temp audio thế nào?
6. Tại T6, người dùng được nghe thông báo **Đã lưu trên thiết bị**, **Đã đồng bộ**, hay **Chưa lưu**?
7. Tại T7, lý do interruption nào có thể chứng minh iOS camera đang bị capture client khác dùng? Có được suy ra tên client đó không?
8. Tại T8, iPhone có được xem toàn bộ Photo Library chỉ vì chọn IMG-I1 qua PhotosPicker không?
9. Tại T9, `.poweredOff` khác `.unsupported` ở CoreBluetooth như thế nào?
10. Tại T10, vì sao `interruptionEnded` không được tự mở camera/chụp ảnh?
11. Tại T11, local draft iPhone có bao nhiêu ảnh, bao nhiêu audio và serial là gì?
12. Tại T12, operation và ảnh của A phải được quản lý thế nào khi B login?
13. Tại T13, 403 là lỗi OS hardware/permission hay backend authorization? Có nên retry liên tục?
14. Tại T14, vì sao B vẫn được nhập ghi chú dù camera/mic từng lỗi với A?
15. Sau T14, backend phiếu #42 còn revision bao nhiêu, nếu không có một sync nào được server chấp nhận?
16. Vẽ state machine tối thiểu với UNSUPPORTED, IN_USE, ACTIVE, INTERRUPTED, RETRY_READY và IDLE.
17. Thiết kế ít nhất **10 ca test** bao gồm camera busy, null sensor, NFC unsupported, audio silenced, iOS interruption, BLE off, late callback, offline local save, account switch và backend 403.
18. Nếu người dùng nhấn Thử lại liên tiếp 20 lần, coordinator phải làm gì để tránh giữ camera/resource vô hạn?

### 36.4. Yêu cầu nộp

Người học trình bày bảng trạng thái theo **T0–T14** gồm:

- Resource/capability thực sự quan sát được.
- Vấn đề domain và mức độ chắc chắn của nguyên nhân.
- Hành động UI, fallback và trạng thái tài nguyên sau cleanup.
- Nội dung từng local draft Android/iOS và operation đang pending.
- Số ảnh/audio hoàn chỉnh trong từng bản nháp.
- Quyền backend so với OS permission.
- Tất cả test chưa thực thi được ghi **NOT RUN**.

**Không cộng số ảnh hai máy thành một bản nháp hoặc tự tăng server revision.** Đề không hề có một lần sync được backend xác nhận.
## 37. Tự đối chiếu bài thực hành

<details>
<summary>Mở đáp án sau khi tự phân loại lỗi và tính trạng thái T0–T14</summary>

**1. T1:** Android đã có camera theo dữ kiện. `ERROR_CAMERA_IN_USE` là tín hiệu CameraX về việc camera không mở được do đang được client khác dùng, **khác** `FEATURE_CAMERA_ANY=false`. App thông báo **Camera tạm bận**, cho Thử lại/Chọn ảnh, không tự xin CAMERA permission lần nữa.

**2. T2:** Android Photo Picker cho phép user chọn đúng item **IMG-A1** theo URI grant, không yêu cầu app đọc cả thư viện chỉ vì cần một ảnh. Ảnh được copy vào local draft theo policy; chưa có backend acknowledgment.

**3. T3:** Không. `getDefaultSensor(TYPE_ACCELEROMETER)==null` nghĩa không tìm được sensor phù hợp qua API, không phải phép đo gia tốc bằng 0. Chỉ giữ ghi chú **“Đo thủ công”** với provenance thủ công, không tạo sample.

**4. T4:** `NfcAdapter.getDefaultAdapter()==null` nghĩa không có adapter NFC phù hợp trong môi trường đó; nếu adapter tồn tại nhưng `.isEnabled=false`, NFC có nhưng đang tắt. **MX-17** là dữ liệu user nhập, có thể được chấp nhận khi business policy cho phép và phải validate; không coi nó là ID đã xác thực bằng NFC.

**5. T5:** Android có quy tắc chia sẻ audio input: recorder khởi tạo vẫn có thể bị **silenced** bởi audio client ưu tiên hơn. Khi callback báo `isClientSilenced=true`, app dừng/đánh dấu invalid đoạn ghi và hủy temp audio theo fixture. **Không có audio hợp lệ** được đính kèm.

**6. T6:** Local transaction thành công: app báo **Đã lưu trên thiết bị — chờ đồng bộ**. Android đang offline; không có ack server, nên không báo Đã đồng bộ.

**7. T7:** `AVCaptureSession.InterruptionReason.videoDeviceInUseByAnotherClient` mô tả video device tạm bị capture client khác sử dụng. Không cung cấp danh tính client, vì vậy app không được đoán tên một ứng dụng cụ thể.

**8. T8:** Không. iOS PhotosPicker trao quyền với item **IMG-I1** do user chọn, không tự cho app truy cập toàn bộ Photo Library qua PhotoKit.

**9. T9:** `.poweredOff` nói CoreBluetooth radio đang tắt, còn `.unsupported` nói nền tảng không hỗ trợ BLE use case này. I không được gán là thiếu BLE; user chọn nhập mã **BLE-77** theo fallback.

**10. T10:** `interruptionEnded` chỉ báo gián đoạn có thể kết thúc. Request camera cũ không còn owner/intent vì A đã rời màn hình. App không tự open session, không tự chụp ảnh, phải release stale resource hoặc bỏ callback và chờ hành động mới.

**11. T11:** Local draft iPhone có **1 ảnh IMG-I1**, **0 audio**, serial thủ công **BLE-77** và ghi chú **“Đã kiểm tra ảnh”**. Operation **op-i1** pending; chưa có server ack.

**12. T12:** Android operation **op-a1** và ảnh **IMG-A1** thuộc owner **worker-A**. App phải cách ly hoặc xử lý theo retention/logout policy; không gửi op-a1 bằng token của worker-B, không hiển thị ảnh/ghi chú nháp A trong phiên B.

**13. T13:** **HTTP 403 là server authorization rejection theo fixture**, không có nghĩa camera/iOS OS permission bị từ chối. Không retry liên tục như timeout; giữ nháp local an toàn và đưa operation vào REJECTED/WAITING_AUTH theo domain policy, không tự đánh dấu SYNCED.

**14. T14:** Ghi chú text không cần camera hay microphone. Những lỗi phần cứng của A hoặc camera trong phiên I không làm hệ điều hành cấm B nhập văn bản. B vẫn cần đúng quyền **nghiệp vụ** nếu gửi dữ liệu server; trường hợp chỉ nhập text trên UI không đòi mở sensor.

**15. Server:** Phiếu #42 vẫn **revision 5**, vì không có một lần sync được backend chấp nhận. Trạng thái local saved của hai thiết bị không tự thay đổi server revision.

**16. Máy trạng thái gợi ý:**

~~~mermaid
stateDiagram-v2
    [*] --> IDLE
    IDLE --> UNSUPPORTED: Capability không có
    IDLE --> OPENING: User intent + capability + quyền
    OPENING --> ACTIVE: Acquire thành công
    OPENING --> IN_USE: Resource busy
    OPENING --> INTERRUPTED: Transient error
    ACTIVE --> INTERRUPTED: OS interruption
    ACTIVE --> IDLE: User dừng/release
    IN_USE --> RETRY_READY: Resource có thể được mở lại
    INTERRUPTED --> RETRY_READY: Chờ hết gián đoạn
    RETRY_READY --> OPENING: Intent còn hợp lệ + retry budget
    RETRY_READY --> IDLE: User từ bỏ hoặc rời màn hình
    UNSUPPORTED --> IDLE: Chọn fallback
~~~

Cần các nhánh PERMISSION_REQUIRED/SYSTEM_DISABLED/POLICY_RESTRICTED trong triển khai đầy đủ; sơ đồ này là bản tối thiểu theo yêu cầu bài tập.

**17. Test:** Có thể chọn DS-05, DS-21, DS-25, DS-29, DS-37, DS-43, DS-48, DS-56, DS-67, DS-70, DS-71 và DS-72. Các trường hợp mới chỉ thiết kế phải ghi **NOT RUN**.

**18. Retry liên tục:** Coordinator không cho mở đồng thời, chỉ giữ một request owner; throttle/debounce hoặc giới hạn lượt thử; ngừng khi không foreground, account/screen đổi hoặc budget hết; có nút fallback. Không dùng `while(true)` chờ camera.

### Bảng kết quả rút gọn

| Mốc | Android A | iPhone I | Backend #42 |
|---|---|---|---|
| T0 | Chỉ đọc phiếu rev5 | Chỉ đọc phiếu rev5 | rev5 |
| T1 | Camera busy; 0 ảnh mới | Không đổi | rev5 |
| T2 | 1 ảnh IMG-A1 local | Không đổi | rev5 |
| T3 | Không có accelerometer; ghi thủ công | Không đổi | rev5 |
| T4 | Không có NFC; nhập MX-17 | Không đổi | rev5 |
| T5 | Audio silenced; 0 audio hợp lệ | Không đổi | rev5 |
| T6 | IMG-A1 + MX-17 + text, op-a1 pending | Không đổi | rev5 |
| T7 | Không đổi | Camera interrupted bởi client khác | rev5 |
| T8 | Không đổi | 1 ảnh IMG-I1 local | rev5 |
| T9 | Không đổi | BLE off, nhập BLE-77 | rev5 |
| T10 | Không đổi | Rời màn hình; callback cũ không mở camera | rev5 |
| T11 | Không đổi | IMG-I1 + BLE-77 + text, op-i1 pending | rev5 |
| T12 | A logout, B login; dữ liệu A cách ly | Không đổi | rev5 |
| T13 | Không đổi | 403, op-i1 chưa được ack | rev5 |
| T14 | B nhập text không cần sensor | Không đổi | rev5 |

**Chú ý:** A ở tên thiết bị Android A là **thiết bị**, còn worker-A/B là **tài khoản**. Không cộng IMG-A1 và IMG-I1 thành một nháp chung. Không tự tính revision 6/7 khi backend chưa có commit.

</details>

## 38. Lỗi triển khai phổ biến

| Sai lầm | Tác hại | Cách sửa |
|---|---|---|
| Có camera feature thì chắc mở được | Bỏ sót tranh chấp và runtime error | Thử acquire và theo dõi callbacks |
| Camera bận thì báo thiếu quyền | Đưa user sang Settings vô ích | Map ERROR_CAMERA_IN_USE đúng |
| Camera permission granted = luôn sẵn | Bỏ qua resource ownership | Kiểm tra trước use và trong session |
| Một CameraX recoverable error thì rebind liên tục | Gây tranh chấp/camera flicker | Quan sát CameraState, retry giới hạn |
| Camera2 availability = lock chắc chắn | Race với priority client | Xử lý openCamera fail/disconnect |
| Gọi Camera2 close trùng trên owner khác | Dừng phiên hợp lệ | Có session owner/token rõ |
| Gọi startRunning AVFoundation trên main | UI có thể đơ | Serial session queue/actor phù hợp |
| iOS background interruption = app khác chiếm | Lý do sai | Đọc interruption reason |
| iOS system pressure = vĩnh viễn thiếu camera | Sai chẩn đoán | Tạm dừng/giảm tải/khôi phục |
| InterruptionEnded tự chụp ảnh | Tác vụ ngoài ý định | Kiểm tra screen generation, đợi user |
| AudioRecord initialized = có tiếng | Có thể client silenced | Recording callback và state thực |
| Mẫu âm thanh bằng 0 = app khác đang ghi | Suy diễn sai | Dựa OS capture state, không đoán từ volume |
| Không release AudioRecord/CameraDevice | App tự làm thiết bị bận | Close trong lifecycle, idempotent cleanup |
| SensorManager trả null thì nhập 0 | Tạo bằng chứng đo giả | UNSUPPORTED, provenance thủ công |
| Sensor register true thì hứa có sample ngay | Event có thể đến muộn | Wait/timeout và timestamp rõ |
| BLE poweredOff = unsupported | Chẩn đoán sai | Tách radio/service state |
| BLE scan trống = radio hỏng | Bỏ qua pin/RSSI/advertising | Cho retry, kiểm tra peripheral |
| NFC adapter null = NFC tắt | Hướng dẫn bất khả thi | Unsupported + fallback |
| NFC tag không đọc = app khác chiếm NFC | Có thể tag/user/session issue | Dựa CoreNFC error thực |
| Location không có fix = thiếu GPS | Không chắc; có nhiều provider | Fallback nhập địa chỉ |
| Xin Always location để sửa timeout | Yêu cầu quá quyền | Chỉ foreground khi cần |
| Retry busy vô hạn khi app nền | Hao pin, OS restrictions | Lifecycle gate + max attempts |
| Timer retry cũ tự mở sau logout | Cross-account resource/data leak | Generation/owner guard |
| Ghi file audio/temp ảnh lỗi như file thật | Upload file hỏng | Finalize/cleanup và local transaction |
| Lỗi storage full bị báo camera busy | Người dùng không biết cách khắc phục | Tách capture vs file I/O |
| Thiếu hardware bắt buộc mà tạo giá trị giả | Sai nghiệp vụ và audit | Chặn riêng chức năng, nêu yêu cầu |
| Bắt user đóng app khác bắt buộc | Không tôn trọng quyền người dùng | Cung cấp lựa chọn thử lại/fallback |
| Thông báo tên app đang chiếm khi OS không cho | Khẳng định vô căn cứ | Dùng “camera đang bận” trung tính |
| Chỉ test emulator để kết luận hardware | Thiếu hành vi chipset/OS thực | Test trên device thật |
| OS permission giúp bỏ qua backend 403 | Vượt quyền tài khoản | Backend authorization riêng |
| Log âm thanh, serial/GPS thật | Vi phạm riêng tư | Chỉ log mã lỗi/scope ẩn danh |

## 39. Checklist trước khi phát hành

### Thiết kế capability và UX

- [ ] Từng tính năng biết loại phần cứng/API/cấu hình cần, không dùng một Boolean “deviceSupported” toàn cục.
- [ ] Phân biệt unsupported, denied, disabled, in-use, interrupted, restricted, unknown.
- [ ] Không báo tên ứng dụng khác đang chiếm resource nếu API không cung cấp bằng chứng.
- [ ] Có lựa chọn ảnh sẵn có, ghi chú text, nhập serial/vị trí hoặc thiết bị tương thích theo nghiệp vụ.
- [ ] Fallback không tạo dữ liệu đo giả và ghi provenance khi audit cần.
- [ ] Không chặn toàn bộ app vì thiếu tính năng sensor tùy chọn.
- [ ] System permission prompt chỉ xuất hiện khi user chọn tác vụ cần quyền.
- [ ] Không có retry loop vô hạn hoặc bắt user đóng app khác.
- [ ] UI luôn phân biệt local saved với server synced.
- [ ] TalkBack/VoiceOver và font scale/Dynamic Type lớn dùng được các hành động fallback.

### Android

- [ ] Manifest uses-feature required phù hợp nhu cầu/Play filtering.
- [ ] Camera feature/selector/format được kiểm tra đúng mức chi tiết.
- [ ] CameraX CameraState/StateError và Camera2 StateCallback được xử lý theo lifecycle.
- [ ] CameraManager AvailabilityCallback không được coi là bảo đảm open.
- [ ] Camera resources/use cases và preview surfaces được release theo ownership.
- [ ] Microphone feature, RECORD_AUDIO, AudioRecord state và recording silencing được kiểm thử.
- [ ] SensorManager getDefaultSensor có null handling; unregister listener đúng lúc.
- [ ] BLE hardware, radio, permission, scan result và connection lỗi được phân loại khác nhau.
- [ ] NFC adapter null và disabled có UI khác nhau.
- [ ] Location provider unavailable khác thiếu permission và không cố xin Always.
- [ ] Android activity/fragment recreation và app background không gây reopen trùng.

### iOS

- [ ] AVFoundation camera discovery và authorization kiểm tra riêng.
- [ ] Info.plist usage descriptions đúng mục đích khi capture trực tiếp.
- [ ] wasInterrupted/interruptionEnded/runtimeError notifications được xử lý và remove observer.
- [ ] Video interruption due to other client/background/multitasking/pressure có thông điệp khác nhau.
- [ ] startRunning/stopRunning nằm ở session owner/queue thích hợp, không block main.
- [ ] AVAudioSession interruptions và route changes được xử lý đúng deployment target.
- [ ] Với iOS 27+ có xem xét lifecycle notifications mới; với iOS cũ dùng API tương thích.
- [ ] CMMotionManager accelerometer/gyro capability và stop updates đúng.
- [ ] CBCentralManager unsupported/unauthorized/poweredOff/resetting được phân biệt.
- [ ] NFC readingAvailable/session errors và permission/entitlements được test.
- [ ] Location Services disabled, permission denied và location fix timeout tách rõ.

### Concurrency, dữ liệu và bảo mật

- [ ] Mỗi capture/scan session có owner, request ID, screen/account generation.
- [ ] Callback cũ tới sau logout/đổi màn hình không có side effect.
- [ ] Dừng retry khi không foreground/user intent đã hủy.
- [ ] Cleanup và close có thể gọi lại an toàn.
- [ ] Không close resource thuộc feature owner khác.
- [ ] Ảnh/audio temp được finalize/cleanup khi lỗi; không thêm file hỏng vào bản nháp.
- [ ] Media picker chỉ dùng grant hẹp cần thiết.
- [ ] Local draft và queue phân tách theo account/tenant.
- [ ] Không upload dữ liệu bằng account không được server cho phép.
- [ ] Log/analytics không chứa dữ liệu nhạy cảm/camera frames/audio/GPS không cần thiết.
- [ ] Thermal, battery saver và hoạt động nền được kiểm thử.

### Kiểm thử và phát hành

- [ ] Có fake provider để gây lỗi IN_USE/INTERRUPTED/UNSUPPORTED có kiểm soát.
- [ ] Có test device thật với cuộc gọi/camera app song song/sensor thiếu theo khả năng.
- [ ] Có test OS permission denied/revoked/MDM restricted.
- [ ] Có test retry budgets, double tap, callback late và release races.
- [ ] Có test Activity/Scene background và process death.
- [ ] Có test camera/mic file I/O lỗi độc lập với hardware lỗi.
- [ ] Có test iOS system pressure/multitasking khi có môi trường phù hợp.
- [ ] Có test offline draft, account switch, server 403 và không lẫn server state.
- [ ] Có test accessibility, màn hình nhỏ, font lớn và phương án nhập thủ công.
- [ ] Test chưa chạy ghi NOT RUN; không tuyên bố đạt chỉ từ pseudocode/mẫu tài liệu.
## 40. Tài liệu chính thức để đối chiếu

Các phiên bản Android/iOS, target SDK, camera library và thiết bị có thể thay đổi hành vi cụ thể. Trước khi triển khai, cần tra phiên bản API mà dự án đang sử dụng. Các đoạn code trong bài là **mẫu giảng dạy chưa được build/test trong project được giao**.

### Android — camera và lifecycle

- [Android Developers — CameraX CameraState](https://developer.android.com/reference/androidx/camera/core/CameraState): `ERROR_CAMERA_IN_USE`, `ERROR_MAX_CAMERAS_IN_USE`, `ERROR_CAMERA_DISABLED`, các trạng thái opening/pending/error.
- [Android Developers — CameraManager](https://developer.android.com/reference/android/hardware/camera2/CameraManager): `getCameraIdList()`, `openCamera()` và availability callbacks; kết quả kiểm tra không bảo đảm lần mở kế tiếp thành công.
- [Android Developers — CameraDevice.StateCallback](https://developer.android.com/reference/android/hardware/camera2/CameraDevice.StateCallback): onOpened, onDisconnected, onError và các camera error codes.
- [Android Developers — CameraX architecture](https://developer.android.com/media/camera/camerax/architecture): liên kết use cases/camera với lifecycle và camera provider.
- [Android Developers — CameraX ImageCapture](https://developer.android.com/media/camera/camerax/take-photo): capture và xử lý lỗi output.

### Android — audio, cảm biến, Bluetooth, NFC, vị trí

- [Android Developers — Sharing audio input](https://developer.android.com/media/platform/sharing-audio-input): microphone concurrency, priority, silenced capture và AudioRecordingCallback.
- [Android Developers — AudioRecord](https://developer.android.com/reference/android/media/AudioRecord): khởi tạo, start/stop, recording state và release.
- [Android Developers — AudioManager.AudioRecordingCallback](https://developer.android.com/reference/android/media/AudioManager.AudioRecordingCallback): theo dõi thay đổi cấu hình thu âm.
- [Android Developers — SensorManager](https://developer.android.com/reference/android/hardware/SensorManager): getDefaultSensor, register/unregister listener và sensor availability.
- [Android Developers — Sensors overview](https://developer.android.com/develop/sensors-and-location/sensors/sensors_overview): đặc tính cảm biến, sample rates và vòng đời.
- [Android Developers — PackageManager](https://developer.android.com/reference/android/content/pm/PackageManager): feature discovery, ví dụ camera/BLE/NFC.
- [Android Developers — Bluetooth permissions](https://developer.android.com/develop/connectivity/bluetooth/bt-permissions): BLUETOOTH_SCAN/CONNECT và khác biệt API level.
- [Android Developers — Bluetooth Low Energy overview](https://developer.android.com/develop/connectivity/bluetooth/ble/ble-overview): quét BLE và quản lý thiết bị.
- [Android Developers — NfcAdapter](https://developer.android.com/reference/android/nfc/NfcAdapter): getDefaultAdapter, reader mode và enabled status.
- [Android Developers — Location permissions](https://developer.android.com/develop/sensors-and-location/location/permissions): quyền vị trí khi dùng app, approximate/fine và background.

### iOS — AVFoundation, âm thanh và cảm biến

- [Apple Developer — AVCaptureSession interruption reasons](https://developer.apple.com/documentation/avfoundation/avcapturesession/interruptionreason): in-use, background, multiwindow và system pressure.
- [Apple Developer — AVCaptureSession.wasInterruptedNotification](https://developer.apple.com/documentation/avfoundation/avcapturesession/wasinterruptednotification): session interruption notifications.
- [Apple Developer — AVCaptureSession](https://developer.apple.com/documentation/avfoundation/avcapturesession): capture session, cấu hình và lifecycle.
- [Apple Developer — AVCaptureDevice](https://developer.apple.com/documentation/avfoundation/avcapturedevice): discovery/authorization của capture devices.
- [Apple Developer — Handling audio interruptions](https://developer.apple.com/documentation/avfaudio/handling-audio-interruptions): notifications và hướng chuyển API theo phiên bản iOS.
- [Apple Developer — AVAudioSession](https://developer.apple.com/documentation/avfaudio/avaudiosession): audio session, routes và interruptions.
- [Apple Developer — CMMotionManager](https://developer.apple.com/documentation/coremotion/cmmotionmanager): accelerometer/gyro availability và data updates.
- [Apple Developer — CBCentralManager](https://developer.apple.com/documentation/corebluetooth/cbcentralmanager): BLE manager state, scanning và kết nối.
- [Apple Developer — Core NFC](https://developer.apple.com/documentation/corenfc): reader availability, session errors, supported tags.
- [Apple Developer — Core Location](https://developer.apple.com/documentation/corelocation): location permissions, services và positioning.
- [Apple Developer — PhotosPicker](https://developer.apple.com/documentation/photosui/photospicker): selected-media fallback không yêu cầu đọc cả thư viện.

### Bảo mật, riêng tư và thử nghiệm

- [OWASP MASVS](https://mas.owasp.org/MASVS/): tiêu chuẩn bảo vệ dữ liệu, API và sensor-related privacy cho ứng dụng mobile.
- [Android Developers — Request app permissions](https://developer.android.com/training/permissions/requesting): permission handling/fallback.
- [Apple Developer — User privacy and data use](https://developer.apple.com/app-store/user-privacy-and-data-use/): dữ liệu và tuyên bố riêng tư.

### Khi đối chiếu API cần kiểm tra gì?

1. Android `minSdk`/`targetSdk`, version CameraX/Camera2/AndroidX.
2. iOS deployment target, Swift/Xcode SDK và availability của interruption APIs.
3. Firmware/OS vendor và những thiết bị có nhiều camera/microphone.
4. App có sử dụng các thư viện camera/BLE/ML bên thứ ba không.
5. Permission/entitlements/uses-feature/Info.plist và store policies.
6. Dữ liệu sản phẩm cần sensor thật hay được dùng fallback thủ công.
7. Kiểm thử riêng **unsupported**, **busy**, **disabled**, **restricted**, **interruptions** và **I/O failure**.

## 41. Kết luận

**Có phần cứng không đồng nghĩa đang sử dụng được; không mở được phần cứng không đồng nghĩa thiết bị không hỗ trợ.** Một ứng dụng mobile đáng tin cậy phải nói rõ mức bằng chứng nó có:

1. **Kiểm tra capability đúng loại.** Camera có thể thiếu position/format yêu cầu, cảm biến có thể không tồn tại và NFC/BLE có thể không được hỗ trợ trên từng máy.
2. **Phân loại lỗi trước khi hướng dẫn.** Permission denied, radio tắt, resource đang bận, app background, device policy và lỗi storage cần hành động khắc phục khác nhau.
3. **Quan sát trạng thái liên tục.** CameraX/Camera2 và AVCaptureSession có callbacks/interruptions sau khi mở; một check khi vào màn hình là chưa đủ.
4. **Không suy microphone “rảnh” chỉ vì recorder đã mở.** Android có trường hợp capture bị silenced; iOS có audio-session interruptions và input route thay đổi.
5. **Sở hữu và release phần cứng đúng lifecycle.** Ngăn double-open, callback muộn và rò resource; không chặn UI hay tự thu âm/chụp ảnh khi user không còn yêu cầu.
6. **Retry có giới hạn.** Busy/interrupted có thể phục hồi, còn unsupported/restricted không thể sửa bằng vòng lặp tự động.
7. **Giữ phương án hoàn thành công việc.** Chọn ảnh, nhập text/serial/địa chỉ thủ công khi nghiệp vụ cho phép; không tạo dữ liệu cảm biến giả.
8. **Bảo vệ bản nháp và tài khoản.** Local commit khác server acknowledgment; lỗi phần cứng không được xóa dữ liệu người dùng hoặc làm lộ nháp khi account đổi.
9. **Kiểm thử trên nhiều thiết bị thật.** Emulator/simulator không đại diện cho camera priority, audio route, nhiệt, BLE/NFC và firmware đa dạng.

Trên Android, **PackageManager, SensorManager, CameraX/Camera2, AudioRecord, Bluetooth và NFC APIs** cung cấp khả năng khám phá phần cứng và phản hồi lỗi. Trên iOS, **AVFoundation, AVAudioSession, Core Motion, Core Bluetooth và Core NFC** cung cấp các cơ chế tương ứng với quy tắc interruption, authorization và lifecycle riêng. Chất lượng của tính năng không nằm ở việc thiết bị luôn mở được, mà ở chỗ ứng dụng **phân biệt đúng nguyên nhân, bảo toàn dữ liệu, trả lại tài nguyên kịp thời và cho người dùng con đường tiếp tục công việc an toàn**.
