# Kiểm tra tính năng mở rộng khi phần cứng hoặc dịch vụ không sẵn có

**Chương:** Tích hợp mở rộng  
**Học phần:** `ANDROID_APPLICATION_DEVELOPMENT` — xây dựng ứng dụng Android bằng Kotlin và Jetpack Compose; tổ chức UI với ViewModel và luồng dữ liệu; lưu ghi chú bằng Room; đồng bộ khi mất mạng và xử lý tác vụ nền với WorkManager; kiểm thử thiết bị, đo hiệu năng, phát hành Google Play.  
**Bài học:** Kiểm tra khả năng dùng phần cứng, dịch vụ hệ thống và dịch vụ bên ngoài trước khi kích hoạt tính năng bổ sung; xử lý khi không sẵn có mà **không làm hỏng chức năng cốt lõi**.

> **Nguyên tắc:** Một tính năng tùy chọn không nên khiến cả ứng dụng ngừng hoạt động chỉ vì một thiết bị không có NFC, Bluetooth tắt, không có camera sau, chưa đăng ký sinh trắc học, Google Play services thiếu hoặc mạng mất. Hãy **kiểm tra đúng điều kiện**, hiển thị **nguyên nhân có thể hành động**, cho **phương án thay thế**, đồng thời **kiểm tra lại ngay trước lúc dùng API** vì tình trạng có thể thay đổi.

Trong bài, ứng dụng giả định **“Sổ tay học Android”** cho phép người dùng đọc, tạo, sửa và lưu ghi chú bằng chữ offline trong Room, sau đó dùng WorkManager đồng bộ outbox khi có mạng. Các tính năng **mở rộng, tùy chọn** gồm quét NFC gắn nhãn tài liệu, kết nối thiết bị BLE để nhập chỉ số, chụp/quét bằng camera, mở khóa nội dung nhạy cảm bằng sinh trắc học hoặc khóa màn hình, và gắn vị trí cho ghi chú qua dịch vụ vị trí. Không có yêu cầu đặc biệt bổ sung; các tên `A`, `N01`, `T01`, `S01` và số liệu thực hành là **tình huống minh họa**, không phải dữ liệu của dự án thật.

## 1. Mục tiêu học tập

Sau bài, bạn có thể:

1. Phân biệt **thiếu phần cứng**, **thiết bị tắt**, **thiếu quyền**, **dịch vụ không cài đặt/bị tắt/cần cập nhật**, **không có mạng**, **người dùng chưa cấu hình** và **lỗi tạm thời**.
2. Hiểu `<uses-feature android:required="false">`, tác động của khai báo quyền/tính năng tới **Google Play filtering**, và khi nào không được giả định mọi thiết bị có phần cứng.
3. Sử dụng `PackageManager.hasSystemFeature()` và API truy vấn **năng lực thực tế** như `SensorManager.getDefaultSensor()`, `BluetoothManager.adapter`, `NfcAdapter.getDefaultAdapter()`.
4. Biết rằng `hasSystemFeature()==true` **không** đảm bảo phần cứng đang bật, chưa bận, đủ quyền, có kết nối hay API chắc chắn thành công.
5. Kiểm tra quyền runtime bằng `ContextCompat.checkSelfPermission` ở đúng thời điểm; không coi grant đã lưu trong DataStore là sự thật.
6. Dùng `GoogleApiAvailability` kiểm tra Google Play services, và phân biệt kiểm tra **dịch vụ nền tảng** với **API cụ thể**.
7. Phân biệt `Google Play Store`, **Google Play services**, `Android framework` và **dịch vụ backend của chính ứng dụng**.
8. Dùng `BiometricManager.canAuthenticate(allowedAuthenticators)` để tách không có phần cứng, phần cứng tạm không sẵn có và chưa enroll.
9. Thiết kế **capability model** rõ trạng thái và hướng xử lý thay vì một cờ `isSupported` duy nhất.
10. Tổ chức `CapabilityProbe` ở tầng device integration, `ViewModel` ở tầng UI state và Composable chỉ hiển thị/cung cấp user actions.
11. Cho người dùng biết khi nào cần **Bật Bluetooth/NFC**, cấp quyền, cấu hình khóa thiết bị, cập nhật dịch vụ, thử lại hoặc dùng đường thay thế.
12. Chọn **Photo Picker** hoặc nhập liệu bằng tay khi camera trực tiếp không sẵn có; cho nhập mã thay vì NFC và nhập chỉ số tay thay BLE.
13. Xử lý race **check-then-use**, lỗi bất đồng bộ, timeout, mất kết nối, người dùng rời màn hình và cancellation.
14. Giữ ghi chú và bản nháp offline trong Room khi tính năng phụ lỗi; không tạo operation đồng bộ giả đã thành công.
15. Lập ma trận thiết bị/emulator để thử **không có phần cứng**, adapter tắt, permission denied, Play services thiếu và backend offline.
16. Viết unit test thuần Kotlin cho decision mapping và instrumentation test cho API/manifest, trình bày các giới hạn của từng bài test.
17. Tránh rò token/nội dung ghi chú vào log, intents, WorkManager Data, thông báo lỗi và các báo cáo SDK.
18. Rà soát `targetSdk`/`minSdk`, quyền, visibility Google Play và accessibility trước khi phát hành.

**Điều kiện tiên quyết:** Kotlin, `Context`, `PackageManager`, AndroidManifest, `ViewModel`/`StateFlow`/Compose và nguyên tắc xin quyền khi chạy. Các đoạn mã dưới đây được ghi rõ khi là **component dùng được trong một dự án** hoặc **snippet minh họa cần adapter/dependency**; bài không giả định dự án đã có một dịch vụ BLE hoặc server thực.

## 2. Vì sao ứng dụng phải kiểm tra tính năng ở nhiều tầng?

### 2.1. Một thiết bị Android không giống thiết bị khác

Ứng dụng Android có thể được cài trên điện thoại, tablet, thiết bị gập, ChromeOS, emulator hoặc thiết bị dùng Android không cài Google Play services. Các khác biệt có thể gồm:
- Có camera trước nhưng **không có camera sau**; không có đèn flash.
- Có Bluetooth classic nhưng **không hỗ trợ BLE**, hoặc radio đang tắt.
- Không có bộ điều khiển NFC.
- Không có cảm biến gia tốc/con quay cần cho một tính năng.
- Có cảm biến vân tay nhưng người dùng chưa enroll, hoặc sensor tạm bị lỗi/busy.
- Có hệ điều hành Android nhưng **không cài Google Play services**.
- Có Play services nhưng một API cụ thể chưa khả dụng, cần cập nhật, bị tắt hoặc kết nối thất bại.
- Có provider vị trí nhưng location global toggle đang tắt; đã cấp quyền nhưng chưa có bản fix.
- Có mạng về mặt transport nhưng backend API đang lỗi hoặc chưa được xác thực.

**Không suy từ một điều kiện duy nhất:** “Thiết bị có Bluetooth” không suy ra “BLE scan đã được cấp phép và có thể nhận tag”. “Có Google Play services” không chứng minh server của app đang hoạt động. “Có internet” không chứng minh token hợp lệ.

### 2.2. Đầu ra đúng: chức năng lõi tiếp tục hoạt động

Ví dụ với note `N01`:

```text
                     ┌── NFC available ──> Quét tag và gắn ID
Người dùng mở N01 ───┼── BLE available ──> Kết nối cảm biến tùy chọn
                     ├── Camera ready ───> Quét mã trên nhãn
                     ├── Biometric ready ─> Mở khóa nội dung riêng tư
                     └── Location ready ──> Gắn tọa độ (nếu người dùng muốn)

Bất kỳ nhánh tùy chọn nào không sẵn có
       |
       v
Hiển thị đúng nguyên nhân + lựa chọn thay thế
       |
       v
Người dùng VẪN xem/sửa/lưu N01 bằng chữ trong Room
       |
       v
WorkManager vẫn có thể sync note text khi mạng trở lại
```

Như vậy **graceful degradation** là yêu cầu thiết kế sản phẩm, không chỉ là `try/catch`.

## 3. Sáu tầng kiểm tra trước khi mở tính năng

Một cách thực dụng:

| Tầng | Câu hỏi | API/nguồn ví dụ | Kết quả khi không đạt |
| --- | --- | --- | --- |
| **1. Platform/API** | OS có API và contract phù hợp không? | `Build.VERSION.SDK_INT`, thư viện compatibility | Không hỗ trợ trên phiên bản này |
| **2. Hardware** | Thiết bị có năng lực cần thiết không? | `PackageManager.hasSystemFeature`, adapters/sensors | Không có phần cứng; cho nhập tay |
| **3. Permission** | Đã được cấp quyền thực tế chưa? | `checkSelfPermission`, AppOps/Settings theo API | Xin đúng lúc user mở tính năng |
| **4. Device state** | Radio/sensor/service đang bật và sẵn dùng không? | `BluetoothAdapter.isEnabled`, `NfcAdapter.isEnabled`, `LocationManager` | Hướng dẫn bật hoặc thử lại |
| **5. Dependency/service** | Play services, provider, API/SDK version có sẵn không? | `GoogleApiAvailability`, `checkApiAvailability` | Fallback hoặc user-controlled repair |
| **6. Business/network** | Người dùng có quyền và server có nhận request không? | Session, backend auth, HTTP result, offline state | Lưu local/queue, sign-in/retry |

**Thứ tự là định hướng chứ không phải một thủ tục cứng.** Ví dụ:
- `BluetoothAdapter.isEnabled` trên Android 12+ có thể yêu cầu `BLUETOOTH_CONNECT`; phải kiểm tra quyền trước khi gọi nếu API áp dụng.
- Chỉ cần biết **NFC không tồn tại** thì không có lý do xin quyền hoặc mở Settings.
- Với feature dùng Google API, có thể đánh giá Play services **trước khi** xin quyền vị trí để khỏi xin quyền mà tính năng không thể chạy.
- Backend quyền truy cập note là ranh giới bảo mật riêng, không được thay bằng thiết bị “ready”.

### 3.1. Khả dụng không phải Boolean đơn giản

Mẫu dễ gây lỗi:

```kotlin
val canUseFeature = packageManager.hasSystemFeature(
    PackageManager.FEATURE_BLUETOOTH_LE
)
if (canUseFeature) startScan() // Có thể SecurityException/Bluetooth tắt.
```

Mẫu tốt hơn có một **trạng thái có ý nghĩa**:

```text
Ready                 -> cho thao tác
MissingHardware       -> không thể sửa bằng Settings
PermissionRequired    -> user có thể cấp khi mở tính năng
Disabled              -> user có thể bật radio/location
ServiceUnavailable    -> có thể cài/cập nhật/sửa lỗi hoặc fallback
NotConfigured         -> enroll biometric / đăng nhập
TemporarilyUnavailable-> thử lại khi phù hợp
UnsupportedVersion    -> tính năng thay thế
OperationFailed       -> xử lý lỗi runtime, không biến thành "missing hardware"
```

Trạng thái có thể chuyển đổi khi người dùng quay lại từ Settings, bật/tắt Bluetooth, permission bị thu hồi hoặc Play services cập nhật. Không “cache vĩnh viễn” mọi kết quả lúc startup.

## 4. Manifest: phần cứng tùy chọn và khả năng cài đặt

### 4.1. `uses-feature` ảnh hưởng phân phối ứng dụng

Với feature không phải điều kiện bắt buộc để **xem và sửa ghi chú**, khai báo rõ:

```xml
<manifest xmlns:android="http://schemas.android.com/apk/res/android">

    <!-- Chỉ là tính năng cộng thêm, không chặn cài đặt. -->
    <uses-feature
        android:name="android.hardware.nfc"
        android:required="false" />

    <uses-feature
        android:name="android.hardware.bluetooth_le"
        android:required="false" />

    <uses-feature
        android:name="android.hardware.camera.any"
        android:required="false" />

    <uses-feature
        android:name="android.hardware.camera.autofocus"
        android:required="false" />

    <!-- Chỉ khai báo các permission phục vụ tính năng THẬT có trong app. -->
    <uses-permission android:name="android.permission.NFC" />
    <uses-permission android:name="android.permission.CAMERA" />

    <application>
        <!-- Android components thật của dự án. -->
    </application>
</manifest>
```

**Đây là manifest minh họa** của một app có cả NFC, BLE, camera, **không phải** gợi ý thêm mọi permission ngay. Trong project, ghép khai báo vào đúng Manifest hiện hữu; không tạo thẻ `<application>` thứ hai.

Tác động quan trọng:
- Với `android:required="true"` hoặc mặc định khi khai báo `uses-feature` mà không ghi `required`, Google Play có thể **lọc những thiết bị không có feature**.
- Một số `uses-permission` có thể khiến Google Play **suy ra** yêu cầu phần cứng. Khai báo `uses-feature required=false` cụ thể giúp tránh lọc không mong muốn khi feature thật sự là tùy chọn.
- Ngược lại, nếu app **không hoạt động được** nếu thiếu phần cứng, không khai `required=false` chỉ để tối đa lượt cài đặt rồi crash ở runtime.
- Xem xét cả các feature được khai báo gián tiếp bởi dependency hoặc manifest merger; **kiểm tra merged manifest** ở build release.

### 4.2. Tên feature có ngữ nghĩa hẹp

| Feature | Ngữ nghĩa | Chưa thể khẳng định |
| --- | --- | --- |
| `FEATURE_CAMERA_ANY` | Có ít nhất một camera | Có camera sau, autofocus, đủ permission |
| `FEATURE_CAMERA` | Camera sau theo định nghĩa feature của Android | Camera đang rảnh hoặc mở được |
| `FEATURE_CAMERA_FRONT` | Có camera trước | App đang được quyền capture |
| `FEATURE_CAMERA_FLASH` | Có flash phần cứng | Flash gắn đúng camera/lúc này hoạt động |
| `FEATURE_BLUETOOTH_LE` | Hỗ trợ Bluetooth LE feature | Bluetooth adapter đang bật/được grant Nearby devices |
| `FEATURE_NFC` | Thiết bị có NFC feature | NFC radio đang bật/tag đang ở gần |
| `FEATURE_SENSOR_GYROSCOPE` | Có feature con quay | Có sensor yêu cầu ở sampling rate cụ thể |
| Biometric feature flags | Có loại phần cứng theo hệ thống | Người dùng enroll, sensor sẵn sàng, authenticator phù hợp |

**Đừng bỏ qua API truy vấn chi tiết.** CameraX `hasCamera(...)`/Camera2 camera characteristics, `getDefaultSensor`, `BluetoothAdapter`, `NfcAdapter` và `BiometricManager.canAuthenticate` cho câu trả lời cụ thể hơn một feature flag.

### 4.3. Quyền cũng phải có phạm vi phù hợp

Với chức năng BLE scan/connect trên Android 12+ (API 31, target phù hợp), cần phân biệt `BLUETOOTH_SCAN`, `BLUETOOTH_CONNECT`, đôi khi `BLUETOOTH_ADVERTISE`; quyền cũ `BLUETOOTH`/`BLUETOOTH_ADMIN` dùng các giới hạn OS cũ. Khi sử dụng scan result để suy ra vị trí thực tế, phải xem xét `ACCESS_FINE_LOCATION` theo yêu cầu; `neverForLocation` chỉ khai nếu có thể khẳng định không suy ra vị trí, và một số beacon có thể bị lọc.

Đối với camera trực tiếp của app, `CAMERA` là dangerous runtime permission. Nhưng nếu chỉ **chọn ảnh có sẵn**, `Photo Picker` thường tránh quyền đọc cả thư viện; nếu dùng **camera app hệ thống**, có contract riêng và thường không cần app tự chiếm camera.

Đối với NFC, `NFC` thường là permission manifest (normal), không phải dialog runtime giống `CAMERA`.

## 5. Nguồn sự thật cho trạng thái capability

### 5.1. Không lấy lịch sử đã chạy thành khả năng hiện tại

Sai:

```kotlin
dataStore.updateData { it.copy(nfcAvailable = true) }
// Lần sau luôn hiển thị "Quét NFC" mà không check thiết bị.
```

Một kết quả `Ready` tại thời điểm T0 có thể sai ở T1 khi radio tắt, quyền bị thu hồi, sensor bị bận, đăng xuất tài khoản hoặc dịch vụ Play cập nhật. Có thể cache metadata ổn định nhằm tối ưu, nhưng phải **recheck ngay trước thao tác nguy hiểm** và phản ứng với lỗi thực tế.

### 5.2. Tách ba cấp thông tin

1. **Static-ish device capability:** thường ổn định trên một thiết bị: tồn tại NFC adapter, camera sau, gyro. Có thể query khi cần để hiển thị.
2. **Volatile device/service state:** Bluetooth enabled, NFC enabled, permission grant, Play services update, location service toggle, biometric enrollment. Refresh trên `ON_RESUME`, trước thao tác, và khi có sự kiện system phù hợp.
3. **Operation result:** thật sự tìm được tag, kết nối BLE, mở camera, xác thực thành công, lấy vị trí trong timeout, API backend ACK. Trạng thái này chỉ biết **sau khi chạy**.

Không gộp “`READY`” với “`OPERATION_SUCCEEDED`” hoặc hiển thị “Đã đồng bộ” chỉ vì adapter có mặt.

## 6. DFD: tính năng bổ sung không phụ thuộc vào chức năng cốt lõi

```text
[Người dùng]
     |
     +--> Compose Note screen ------------------+
     |        |                                  |
     |        +--> ViewModel -> Repository -> Room notes/drafts/outbox
     |        |                                  |
     |        +--> Capability UI                 +--> WorkManager
     |                     |                            |
     |                     v                            v
     |            DeviceCapabilityProbe              HTTPS/API
     |               /   |   \                       (khi có mạng)
     |              /    |    \
     |        NFC Adapter BLE   Camera/Sensor
     |             \       |
     |              \      +---- Runtime permissions / device settings
     |               |
     |           BiometricManager (AndroidX)
     |               |
     |          Google Play services
     |             / Location API (nếu app dùng)
     |
     +--> Nhập mã thủ công / Chọn ảnh / Nhập vị trí bằng chữ
                        |
                        v
                 Repository/Room
```

**Nguyên tắc kiến trúc:** UI/Repository lưu ghi chú **không phụ thuộc trực tiếp** vào việc tạo được `NfcAdapter` hay `BluetoothAdapter`. Những adapter tùy chọn được đặt trong tầng `device integration`, trả kết quả có cấu trúc để ViewModel chọn UX.

## 7. Phân loại chính xác “không sẵn có”

| Mã | Tình huống | Ví dụ | Hướng xử lý |
| --- | --- | --- | --- |
| C01 | Không có hardware | `NfcAdapter.getDefaultAdapter()==null` | Ẩn hoặc giải thích tính năng, cho nhập tag ID |
| C02 | Hardware có nhưng disabled | `nfcAdapter.isEnabled==false` | Nút mở NFC Settings (user chọn) |
| C03 | Thiếu permission | Chưa `BLUETOOTH_SCAN` trên Android 12+ | Hỏi khi user mở BLE feature |
| C04 | Hệ thống tắt toàn cục | Location services OFF dù location permission granted | Hướng dẫn bật vị trí hoặc nhập tay |
| C05 | Chưa cấu hình | Chưa enroll biometric/device credential | Cho unlock bằng account/session flow hợp lệ |
| C06 | Phần cứng tạm bận/lỗi | Sensor/camera in use, `HW_UNAVAILABLE` | Retry có giới hạn hoặc fallback |
| C07 | API level không hỗ trợ | API chỉ xuất hiện sau `minSdk` đang chạy | Compatibility/fallback, không crash `NoSuchMethodError` |
| C08 | Không có Play services | AOSP device, `SERVICE_MISSING` | Không chặn core; thay provider hoặc nhập tay |
| C09 | Play services cũ/bị tắt | `SERVICE_VERSION_UPDATE_REQUIRED`/`SERVICE_DISABLED` | User-controlled repair, sau đó recheck |
| C10 | API cụ thể lỗi | Play services có nhưng fused location unavailable | Fallback; kiểm tra API và lỗi `Task` |
| C11 | Mạng không sẵn | airplane mode/offline | Room ghi local, WorkManager đợi mạng |
| C12 | Backend không sẵn | HTTP 503/timeout, 401 session | Retry/backoff hoặc đăng nhập lại; không báo “thiếu NFC” |
| C13 | Không tìm thấy thiết bị/tag | BLE scan không có result, NFC không có tag | Timeout và nhập tay, không khẳng định thiếu hardware |
| C14 | Người dùng từ chối | Deny permission/huỷ enable dialog | Tính năng tùy chọn không hoạt động, core vẫn usable |

### 7.1. Không lấy PermissionDenied làm MissingHardware

Thực tế:
- `checkSelfPermission(CAMERA)==DENIED` không nói máy không có camera.
- `getDefaultSensor()==null` có thể do sensor không tồn tại **hoặc** permission/khả năng truy cập theo API yêu cầu.
- `BluetoothAdapter` non-null không nói Bluetooth ON.
- `BiometricManager.BIOMETRIC_ERROR_NONE_ENROLLED` khác hoàn toàn `BIOMETRIC_ERROR_NO_HARDWARE`.
- `GoogleApiAvailability.SUCCESS` không xác nhận user đã đăng nhập vào backend của app.

### 7.2. Ghi lại lớp nguyên nhân cho debug

Một model tốt giúp quan sát số liệu một cách bảo vệ riêng tư:
- `feature=nfc, reason=adapter_disabled`;
- `feature=ble, reason=permission_required`;
- `feature=location, reason=play_service_missing`;
- `feature=biometric, reason=not_enrolled`.

**Không log raw NFC tag UID, tên thiết bị BLE, địa chỉ MAC, tọa độ, note body, access token** chỉ để ghi lý do không dùng được tính năng.

## 8. Thiết kế Capability model dùng chung

### 8.1. Hợp đồng: trạng thái và hướng phục hồi

Một trạng thái `false` không cho UI biết nên hỏi quyền, mở Settings hay báo “không hỗ trợ”. Tạo `Capability.kt`:

```kotlin
package com.example.notes.device

enum class OptionalFeature {
    NFC_TAG,
    BLE_SENSOR,
    CAMERA_SCAN,
    BIOMETRIC_UNLOCK,
    LOCATION_TAG
}

enum class UnavailableReason {
    UNSUPPORTED_ANDROID_VERSION,
    MISSING_HARDWARE,
    MISSING_PERMISSION,
    DISABLED_BY_USER,
    SERVICE_MISSING,
    SERVICE_OUTDATED,
    SERVICE_DISABLED,
    SERVICE_UPDATING,
    NOT_ENROLLED,
    TEMPORARILY_UNAVAILABLE,
    OFFLINE,
    ACCOUNT_REQUIRED,
    UNKNOWN_FAILURE
}

enum class RecoveryAction {
    NONE,
    ASK_PERMISSION,
    OPEN_SETTINGS,
    REPAIR_SERVICE,
    ENROLL_OR_LOGIN,
    RETRY,
    USE_MANUAL_ALTERNATIVE
}

sealed interface Capability {
    data object Ready : Capability

    data class Unavailable(
        val reason: UnavailableReason,
        val recovery: RecoveryAction
    ) : Capability
}
```

**Ngữ nghĩa:**
- `Ready`: những **tiền điều kiện đã kiểm tra** đang thỏa; **không** hứa thao tác thành công.
- `Unavailable`: cho biết lý do hiện tại và **gợi ý hướng UX**, không tự mở Settings/đòi permission.
- `MISSING_HARDWARE`: thường không thể khắc phục bằng thao tác phần mềm; nên có đường nhập thủ công.
- `MISSING_PERMISSION`: user **có thể** cấp khi mở chức năng (không request ở startup).
- `DISABLED_BY_USER`: có phần cứng nhưng tính năng OS đang tắt; xin phép mở trang/bảng điều khiển tương ứng.
- `SERVICE_MISSING/OUTDATED/DISABLED`: app có thể gợi ý xử lý nhưng không chắc người dùng có Play Store hoặc quyền sửa hệ thống.
- `TEMPORARILY_UNAVAILABLE`: thử lại hữu hạn, không spin loop.
- `NOT_ENROLLED`: đề xuất cấu hình khóa nếu app policy cho phép; **không** đánh đồng thiếu hardware.
- `UNKNOWN_FAILURE`: không đoán nguyên nhân thành lỗi “thiếu quyền” nếu exception không đủ thông tin.

### 8.2. Xác định UI policy bằng một hàm thuần

```kotlin
package com.example.notes.device

data class FeaturePresentation(
    val title: String,
    val actionLabel: String?,
    val canAttempt: Boolean
)

fun presentCapability(
    feature: OptionalFeature,
    capability: Capability
): FeaturePresentation {
    val name = when (feature) {
        OptionalFeature.NFC_TAG -> "Đọc thẻ NFC"
        OptionalFeature.BLE_SENSOR -> "Kết nối cảm biến"
        OptionalFeature.CAMERA_SCAN -> "Quét mã bằng camera"
        OptionalFeature.BIOMETRIC_UNLOCK -> "Mở khóa nhanh"
        OptionalFeature.LOCATION_TAG -> "Gắn vị trí"
    }

    if (capability is Capability.Ready) {
        return FeaturePresentation(
            title = "$name đã sẵn sàng",
            actionLabel = "Bắt đầu",
            canAttempt = true
        )
    }

    val unavailable = capability as Capability.Unavailable
    val action = when (unavailable.recovery) {
        RecoveryAction.NONE -> null
        RecoveryAction.ASK_PERMISSION -> "Cấp quyền"
        RecoveryAction.OPEN_SETTINGS -> "Mở cài đặt"
        RecoveryAction.REPAIR_SERVICE -> "Kiểm tra dịch vụ"
        RecoveryAction.ENROLL_OR_LOGIN -> "Thiết lập xác thực"
        RecoveryAction.RETRY -> "Thử lại"
        RecoveryAction.USE_MANUAL_ALTERNATIVE -> "Nhập thủ công"
    }

    return FeaturePresentation(
        title = "$name chưa dùng được: " +
            unavailable.reason.name,
        actionLabel = action,
        canAttempt = false
    )
}
```

Đây là **mapping logic cho unit test**, chưa phải nội dung UX bản phát hành: không nên hiển thị các mã enum tiếng Anh cho người dùng. Trong app thật, dùng `stringResource`/localization và lời giải thích cụ thể như “Thiết bị không có NFC, bạn có thể nhập mã trên nhãn”.

### 8.3. Tách CapabilityProbe khỏi UI

```kotlin
package com.example.notes.device

interface DeviceCapabilityProbe {
    fun nfcTag(): Capability
    fun bleScan(): Capability
    fun cameraScan(): Capability
    fun biometricUnlock(): Capability
    fun locationTag(): Capability
}
```

Mỗi hàm:
1. Kiểm tra điều kiện sẵn có **tại thời điểm gọi**.
2. Không tự bật radio, xin permission hoặc yêu cầu cài Play services.
3. Không truy cập note trong Room/không đồng bộ HTTP.
4. Trả kết quả để UI/feature coordinator quyết định bước tiếp.
5. Có thể bị gọi lại khi người dùng quay từ Settings hoặc nhấn Retry.

**Khả năng được hỗ trợ** và **khả năng thực hiện** có thể khác: `DeviceCapabilityProbe.cameraScan()==Ready` vẫn phải xử lý camera đang bị ứng dụng khác chiếm khi thực sự bind CameraX.

## 9. NFC: không có adapter khác với radio đang tắt

### 9.1. Hai kiểm tra khác nhau

Android NFC API:
- `PackageManager.FEATURE_NFC` giúp biết hệ thống khai báo tính năng NFC.
- `NfcAdapter.getDefaultAdapter(context)` có thể trả **null** nếu không có adapter.
- `adapter.isEnabled` cho biết NFC đang bật ở mức khả năng radio hiện tại.
- **Có NFC + enabled** chưa hứa người dùng đã đưa thẻ vào gần máy, tag được hỗ trợ hoặc Activity đang foreground.

### 9.2. Code kiểm tra có null-safe

```kotlin
package com.example.notes.device

import android.content.Context
import android.content.pm.PackageManager
import android.nfc.NfcAdapter

fun checkNfc(context: Context): Capability {
    val pm = context.packageManager

    if (!pm.hasSystemFeature(PackageManager.FEATURE_NFC)) {
        return Capability.Unavailable(
            UnavailableReason.MISSING_HARDWARE,
            RecoveryAction.USE_MANUAL_ALTERNATIVE
        )
    }

    val adapter = NfcAdapter.getDefaultAdapter(context)
        ?: return Capability.Unavailable(
            UnavailableReason.MISSING_HARDWARE,
            RecoveryAction.USE_MANUAL_ALTERNATIVE
        )

    return if (adapter.isEnabled) {
        Capability.Ready
    } else {
        Capability.Unavailable(
            UnavailableReason.DISABLED_BY_USER,
            RecoveryAction.OPEN_SETTINGS
        )
    }
}
```

**Điều kiện:** Khi app thật sự dùng NFC, cần khai báo `<uses-permission android:name="android.permission.NFC"/>` trong Manifest. Đây là quyền thường, không có runtime dialog `RequestPermission` như microphone. Cần xem `NfcAdapter.enableReaderMode` hoặc foreground dispatch theo feature và vòng đời Activity.

### 9.3. Gợi ý Settings theo lựa chọn người dùng

```kotlin
package com.example.notes.device

import android.content.ActivityNotFoundException
import android.content.Context
import android.content.Intent
import android.provider.Settings

fun openNfcSettingsIfAvailable(context: Context): Boolean {
    val intent = Intent(Settings.ACTION_NFC_SETTINGS)

    return try {
        // Không assume mọi thiết bị/OEM có Activity xử lý action.
        context.startActivity(
            intent.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
        )
        true
    } catch (_: ActivityNotFoundException) {
        false
    } catch (_: SecurityException) {
        false
    }
}
```

Không gọi hàm này tự động khi note screen xuất hiện. User nên bấm nút “Bật NFC trong cài đặt”; nếu không có Settings action, cho phép nhập mã tag bằng tay. Sau khi user quay lại app, **recheck adapter.isEnabled**, không coi “đã mở Settings” là “đã bật NFC”.

### 9.4. Lifecycle NFC reader

Nếu Activity dùng `enableReaderMode`:
- Chỉ enable khi UI đang ở chế độ “Quét NFC” và Activity foreground/resumed.
- Disable reader mode trong đường cleanup thích hợp (`onPause`/`onStop` theo contract).
- Không giữ reference Activity trong ViewModel hoặc singleton reader callback.
- Khi NFC tắt giữa phiên, hiển thị trạng thái mới; không spin scan liên tục.
- Tránh dùng tag UID thô như bằng chứng danh tính đáng tin: một số tag có thể bị giả mạo/cloning và UID có thể là dữ liệu nhạy cảm trong telemetry.

**Điểm dừng UX:** Một người có tablet không có NFC không nên bị yêu cầu “vào Settings bật NFC” vì không có phần cứng. Hiển thị “Thiết bị không có NFC” và nút **Nhập mã từ nhãn**.

## 10. Bluetooth Low Energy: adapter, quyền và thiết bị ngoại vi

### 10.1. Chuỗi kiểm tra BLE khác NFC

Trường hợp người dùng nhấn “Kết nối cảm biến BLE”:
1. Hệ thống khai báo `FEATURE_BLUETOOTH_LE`?
2. `BluetoothManager.adapter` có phải null?
3. Quyền Nearby devices tương ứng API/target đã được grant?
4. Bluetooth radio đang bật?
5. BLE scanner có sẵn lúc này?
6. Scan có tìm được thiết bị **phù hợp** trong khoảng chờ không?
7. Kết nối GATT và service/characteristic có đúng protocol không?
8. Có nhận được measurement đã validate, thuộc đúng account/note không?

Chỉ các bước 1–5 là **capability preflight**. Bước 6–8 là **kết quả thao tác**, có thể thất bại dù preflight Ready.

### 10.2. Tránh BluetoothAdapter.getDefaultAdapter() đã deprecated

Tài liệu Android khuyến nghị lấy adapter qua `BluetoothManager` thay cho `BluetoothAdapter.getDefaultAdapter()` (deprecated từ Android 12/API 31):

```kotlin
val bluetoothManager =
    context.getSystemService(android.bluetooth.BluetoothManager::class.java)

val adapter = bluetoothManager?.adapter
// null có thể nghĩa là thiết bị không hỗ trợ Bluetooth.
```

### 10.3. Hàm kiểm tra BLE scan cho Android 12+

```kotlin
package com.example.notes.device

import android.Manifest
import android.bluetooth.BluetoothManager
import android.content.Context
import android.content.pm.PackageManager
import android.os.Build
import androidx.core.content.ContextCompat

fun checkBleScan(context: Context): Capability {
    val pm = context.packageManager

    if (!pm.hasSystemFeature(PackageManager.FEATURE_BLUETOOTH_LE)) {
        return Capability.Unavailable(
            UnavailableReason.MISSING_HARDWARE,
            RecoveryAction.USE_MANUAL_ALTERNATIVE
        )
    }

    val bluetoothManager =
        context.getSystemService(BluetoothManager::class.java)

    val adapter = bluetoothManager?.adapter
        ?: return Capability.Unavailable(
            UnavailableReason.MISSING_HARDWARE,
            RecoveryAction.USE_MANUAL_ALTERNATIVE
        )

    // Trên Android 12+ (đối với app target áp dụng), đọc
    // một số trạng thái Bluetooth cần BLUETOOTH_CONNECT.
    if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.S) {
        val hasConnect = ContextCompat.checkSelfPermission(
            context,
            Manifest.permission.BLUETOOTH_CONNECT
        ) == PackageManager.PERMISSION_GRANTED

        val hasScan = ContextCompat.checkSelfPermission(
            context,
            Manifest.permission.BLUETOOTH_SCAN
        ) == PackageManager.PERMISSION_GRANTED

        if (!hasConnect || !hasScan) {
            return Capability.Unavailable(
                UnavailableReason.MISSING_PERMISSION,
                RecoveryAction.ASK_PERMISSION
            )
        }
    }

    // Ở OS cũ, các permission legacy/location cần được
    // kiểm tra riêng theo target và scan scenario.
    return try {
        if (!adapter.isEnabled) {
            Capability.Unavailable(
                UnavailableReason.DISABLED_BY_USER,
                RecoveryAction.OPEN_SETTINGS
            )
        } else if (adapter.bluetoothLeScanner == null) {
            Capability.Unavailable(
                UnavailableReason.TEMPORARILY_UNAVAILABLE,
                RecoveryAction.RETRY
            )
        } else {
            Capability.Ready
        }
    } catch (_: SecurityException) {
        Capability.Unavailable(
            UnavailableReason.MISSING_PERMISSION,
            RecoveryAction.ASK_PERMISSION
        )
    }
}
```

**Giới hạn và chú thích kỹ thuật:**
- Đoạn code dành cho demo `BLE scan + connect`, do đó chủ động kiểm tra `BLUETOOTH_SCAN` và `BLUETOOTH_CONNECT` trên Android 12+. Nếu tính năng chỉ scan nhưng không kết nối, phân tích lại những API cần CONNECT, không yêu cầu quá rộng.
- Trên Android 11 trở xuống, permission `BLUETOOTH`/`BLUETOOTH_ADMIN` và các yêu cầu location khi scan BLE cần xử lý phù hợp với target/OS. **Không** coi nhánh `else` của ví dụ là đầy đủ toàn bộ logic permission legacy; thêm preflight riêng trước khi gọi scan.
- Không dùng `adapter.isEnabled` trên API 31+ **trước** khi xử lý permission vì có thể gặp `SecurityException`.
- `bluetoothLeScanner` có thể trả null vì trạng thái tạm thời; đó không nhất thiết là **thiếu chip**.
- Có `BLE scanner` vẫn có thể không có thiết bị nào ở gần; sau timeout, hiển thị “Không tìm thấy cảm biến” thay vì “Máy không hỗ trợ BLE”.
- Không tự bật Bluetooth bằng code/hidden API; yêu cầu user xác nhận qua UI phù hợp.

### 10.4. Permission Manifest theo API level

Minh họa cho app target Android 12+ và hỗ trợ cả Android thấp hơn:

```xml
<!-- Quyền Bluetooth cũ có giới hạn phiên bản. -->
<uses-permission
    android:name="android.permission.BLUETOOTH"
    android:maxSdkVersion="30" />
<uses-permission
    android:name="android.permission.BLUETOOTH_ADMIN"
    android:maxSdkVersion="30" />

<!-- Nearby devices cho target và OS tương ứng. -->
<uses-permission
    android:name="android.permission.BLUETOOTH_SCAN" />
<uses-permission
    android:name="android.permission.BLUETOOTH_CONNECT" />

<!-- Chỉ thêm ACCESS_FINE_LOCATION theo yêu cầu use case/OS.
     Nếu scan KHÔNG bao giờ suy ra vị trí, có thể xem xét
     neverForLocation với điều kiện và đánh đổi filtering. -->

<uses-feature
    android:name="android.hardware.bluetooth_le"
    android:required="false" />
```

**Không copy cả Manifest vào ứng dụng không dùng BLE.** Khi user nhấn Connect, xin quyền runtime cần thiết bằng `ActivityResultContracts.RequestMultiplePermissions`, có rationale và nút bỏ qua. Đừng request từ Worker/background hoặc khi mở note screen. Nếu user không cấp, giữ tính năng “Nhập chỉ số thủ công”.

### 10.5. Mẫu luồng scan với timeout và cleanup

```text
User nhấn "Đọc cảm biến"
      |
      v
BLE feature + adapter + permission + enabled checks
      |
      +-- Not supported -> Nhập chỉ số thủ công
      +-- Bluetooth off -> Bật radio trong Settings/UI (tùy chọn)
      +-- Denied -> giải thích và trở lại note
      |
      v
Đăng ký ScanCallback và bắt đầu scan trong scope hợp lệ
      |
      +-- Result tìm được -> validate device/service ID
      +-- Hết timeout -> "Không tìm thấy", nút Thử lại
      +-- User rời màn -> stopScan(callback), cancel connection
      +-- Permission revoked -> catch SecurityException và cleanup
      |
      v
GATT connect (cũng cần permission/adapter state)
      |
      v
Nhận measurement -> xác thực format/owner -> lưu Room
```

**Không dùng vòng scan vô hạn:** BLE scan liên tục tốn pin, có thể bị throttle/hạn chế khi app nền và gây leak callback. Chỉ scan khi người dùng mở tính năng, timeout rõ và stop scan theo lifecycle. Nếu một phép đo ảnh hưởng nghiệp vụ quan trọng, không tin dữ liệu chỉ vì nó đến từ thiết bị BLE được tìm thấy; xác minh protocol, pairing/binding và tính hợp lệ của dữ liệu.

## 11. Cảm biến hệ thống: phải hỏi sensor thực sự tồn tại

### 11.1. hasSystemFeature không thay getDefaultSensor

Một tính năng “ghi độ nghiêng khi ghi chú nghiên cứu” cần cảm biến con quay:

```kotlin
package com.example.notes.device

import android.content.Context
import android.hardware.Sensor
import android.hardware.SensorManager

fun checkGyroscope(context: Context): Capability {
    val sensors =
        context.getSystemService(SensorManager::class.java)

    val gyro = sensors?.getDefaultSensor(
        Sensor.TYPE_GYROSCOPE
    )

    return if (gyro == null) {
        Capability.Unavailable(
            UnavailableReason.MISSING_HARDWARE,
            RecoveryAction.USE_MANUAL_ALTERNATIVE
        )
    } else {
        Capability.Ready
    }
}
```

`getDefaultSensor()` trả null nếu không có sensor phù hợp **hoặc** không thể truy cập theo yêu cầu quyền/capability của API. Không phải sensor nào cũng có runtime permission nhưng **một số sensor đặc biệt** có, nên kiểm tra contract từng API.

### 11.2. Cùng loại sensor, năng lực cũng có thể khác

Khi có gyro:
- `Sensor.getMaximumRange()`, `getResolution()`, `getMinDelay()` là thông tin khả năng, không đảm bảo giá trị đo chất lượng trong mọi điều kiện.
- Không mặc định có sensor wake-up variant.
- Một số thiết bị trả sensor tổng hợp thay vì raw hardware; cần xem `SensorManager.getSensorList` nếu cần loại cụ thể.
- `registerListener` có thể thất bại hoặc không nhận event vì lifecycle/device policy.
- Khi không dùng, **unregisterListener** để giảm pin và tránh giữ Activity/Service reference.

Nếu người dùng chỉ muốn ghi một chỉ số, cung cấp **nhập tay**; không báo lỗi khi máy không có con quay.

## 12. Camera/QR: camera nào, quyền nào, fallback nào?

### 12.1. “Thiết bị có camera” là chưa đủ

Một máy ChromeOS/tablet có thể chỉ có camera trước. Nếu tính năng dùng camera sau để quét QR:
- `FEATURE_CAMERA_ANY` true chưa có nghĩa có back lens;
- `FEATURE_CAMERA`/`FEATURE_CAMERA_FRONT` là chỉ báo mức manifest;
- CameraX `ProcessCameraProvider.hasCamera(CameraSelector.DEFAULT_BACK_CAMERA)` cho biết lens selector có sẵn theo provider;
- camera có thể đang bị app khác dùng hoặc bị user tắt camera privacy toggle;
- `CAMERA` dangerous permission cần cấp nếu app tự mở camera;
- có thể phải xử lý camera bị ngắt khi Activity pause/rotation.

### 12.2. Preflight camera tối thiểu

```kotlin
package com.example.notes.device

import android.Manifest
import android.content.Context
import android.content.pm.PackageManager
import androidx.core.content.ContextCompat

fun checkAnyCamera(context: Context): Capability {
    val hasCamera = context.packageManager.hasSystemFeature(
        PackageManager.FEATURE_CAMERA_ANY
    )

    if (!hasCamera) {
        return Capability.Unavailable(
            UnavailableReason.MISSING_HARDWARE,
            RecoveryAction.USE_MANUAL_ALTERNATIVE
        )
    }

    val hasPermission = ContextCompat.checkSelfPermission(
        context,
        Manifest.permission.CAMERA
    ) == PackageManager.PERMISSION_GRANTED

    return if (hasPermission) {
        Capability.Ready
    } else {
        Capability.Unavailable(
            UnavailableReason.MISSING_PERMISSION,
            RecoveryAction.ASK_PERMISSION
        )
    }
}
```

**Điều kiện:** Hàm dành cho camera trực tiếp trong app. Nếu chỉ muốn **chọn ảnh** hoặc giao việc chụp cho camera app hệ thống, không dùng hàm để ép xin `CAMERA`. Đối với camera sau, cần thêm kiểm tra `CameraX.hasCamera(DEFAULT_BACK_CAMERA)` hoặc Camera2 characteristics, không dựa vào `FEATURE_CAMERA_ANY`.

### 12.3. Khi camera không có hoặc bị chiếm

Đối với QR của ghi chú:
- **Không có camera:** cho nhập mã QR/tài liệu bằng chữ; hoặc tải ảnh có chứa mã qua Photo Picker rồi giải mã **nếu image-processing library thực sự hỗ trợ**.
- **Permission Denied:** giải thích khi user mở quét; không xin liên tiếp từ startup.
- **Camera busy/privacy disabled:** thông báo tạm không dùng; cho Retry hoặc Photo Picker.
- **Không có camera sau:** xem khả năng dùng camera trước nếu UX hợp lý, hoặc fallback ảnh/mã thủ công.
- **API camera không thể bind:** xử lý exception từ CameraX và dọn use cases; đừng xóa note/không làm hỏng editor.
- **Không có mã trong khung hình:** đó là kết quả scan, **không** phải hardware missing.

### 12.4. Photo Picker là phương án có ít quyền

```kotlin
package com.example.notes.device

import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.PickVisualMediaRequest
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.material3.Button
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable

@Composable
fun ScanFromSavedPhotoButton(
    onImageSelected: (android.net.Uri) -> Unit
) {
    val picker = rememberLauncherForActivityResult(
        ActivityResultContracts.PickVisualMedia()
    ) { uri ->
        if (uri != null) onImageSelected(uri)
    }

    Button(
        onClick = {
            picker.launch(
                PickVisualMediaRequest(
                    ActivityResultContracts.PickVisualMedia.ImageOnly
                )
            )
        }
    ) {
        Text("Chọn ảnh chứa mã")
    }
}
```

Trong app thực, URI là quyền đọc nội dung người dùng chọn, **không** là toàn quyền thư viện. Kiểm tra stream/URI grant và copy vào app-private storage nếu cần xử lý lâu; giải mã QR qua thư viện phù hợp hoặc cung cấp nhập mã tay.

## 13. Sinh trắc học: không có sensor, chưa enroll và tạm thời unavailable

### 13.1. Không dùng riêng feature flag để quyết định

Với tính năng “Mở khóa nhanh ghi chú riêng tư”, một sensor fingerprint có thể có mặt nhưng người dùng:
- chưa đăng ký vân tay;
- chỉ đăng ký yếu hơn mức app yêu cầu;
- khóa màn hình không đặt PIN/Pattern/Password;
- sensor tạm không khả dụng;
- bị giới hạn bởi security update/chính sách OS.

`androidx.biometric.BiometricManager.canAuthenticate(...)` có các trạng thái riêng để phản ánh.

### 13.2. Code AndroidX Biometric

```kotlin
package com.example.notes.device

import android.content.Context
import androidx.biometric.BiometricManager
import androidx.biometric.BiometricManager.Authenticators

fun checkBiometricUnlock(context: Context): Capability {
    val authenticators =
        Authenticators.BIOMETRIC_STRONG or
            Authenticators.DEVICE_CREDENTIAL

    val manager = BiometricManager.from(context)

    return when (manager.canAuthenticate(authenticators)) {
        BiometricManager.BIOMETRIC_SUCCESS ->
            Capability.Ready

        BiometricManager.BIOMETRIC_ERROR_NONE_ENROLLED ->
            Capability.Unavailable(
                UnavailableReason.NOT_ENROLLED,
                RecoveryAction.ENROLL_OR_LOGIN
            )

        BiometricManager.BIOMETRIC_ERROR_NO_HARDWARE ->
            Capability.Unavailable(
                UnavailableReason.MISSING_HARDWARE,
                RecoveryAction.ENROLL_OR_LOGIN
            )

        BiometricManager.BIOMETRIC_ERROR_HW_UNAVAILABLE,
        BiometricManager.BIOMETRIC_ERROR_SECURITY_UPDATE_REQUIRED ->
            Capability.Unavailable(
                UnavailableReason.TEMPORARILY_UNAVAILABLE,
                RecoveryAction.RETRY
            )

        BiometricManager.BIOMETRIC_ERROR_UNSUPPORTED ->
            Capability.Unavailable(
                UnavailableReason.UNSUPPORTED_ANDROID_VERSION,
                RecoveryAction.ENROLL_OR_LOGIN
            )

        else ->
            Capability.Unavailable(
                UnavailableReason.UNKNOWN_FAILURE,
                RecoveryAction.ENROLL_OR_LOGIN
            )
    }
}
```

**Đọc chính xác ý nghĩa:**
- Code cho phép **`BIOMETRIC_STRONG | DEVICE_CREDENTIAL`**, nên `Ready` có thể chỉ là **đã có PIN/Pattern/Password** mà không có sensor biometric. Không ghi nhãn “Máy có vân tay” chỉ từ `Ready`.
- `NO_HARDWARE` với bộ authenticators đã chọn không đơn giản có nghĩa “không có cảm biến vân tay”; nó có thể phản ánh thiếu cơ chế xác thực tương thích theo trạng thái thiết bị.
- `NONE_ENROLLED` cần onboarding/Settings theo lựa chọn người dùng; **không** tự bật enrollment screen khi app startup.
- `HW_UNAVAILABLE` có thể tạm thời; không đề xuất “cài lại app” như phản ứng đầu tiên.
- `BIOMETRIC_ERROR_SECURITY_UPDATE_REQUIRED` có thể yêu cầu cập nhật bảo mật; không chỉ retry vô hạn, nên UI cung cấp hướng khắc phục phù hợp nếu tình trạng kéo dài.
- Các status khác như `BIOMETRIC_STATUS_UNKNOWN` hoặc `BIOMETRIC_ERROR_NOT_ENABLED_FOR_APPS` (tùy version) nên được nhóm xử lý theo trạng thái hiện có mà không suy đoán nguyên nhân. Kiểm tra phiên bản `androidx.biometric` thực tế trước khi branch theo constant mới.

### 13.3. Không nhầm canAuthenticate với đã xác thực

`canAuthenticate(...)==SUCCESS` chỉ báo **có thể bắt đầu một phiên xác thực**. Nó **không** mở khóa dữ liệu. Để thật sự xác thực cần `BiometricPrompt.authenticate(...)` với callback:
- `onAuthenticationSucceeded`;
- `onAuthenticationFailed` — một lần biometric không khớp, có thể cho thử lại;
- `onAuthenticationError` — lỗi hoặc user hủy, không cấp quyền mở khóa.

Nếu bảo vệ cryptographic key, phải chọn authenticator/class và `CryptoObject`/KeyStore policies nhất quán; chỉ dùng status UI để “đặt true đã xác thực” là không an toàn.

### 13.4. Fallback không hạ thấp bảo mật vô ý

Nếu biometric không sẵn:
- Cho user xác thực qua **device credential** khi sản phẩm đã chấp nhận nó.
- Hoặc dùng **đăng nhập server/reauthentication** nếu tài nguyên bảo vệ bằng session.
- Không mở note nhạy cảm không cần xác thực chỉ vì sensor hỏng.
- Không dùng một PIN do app lưu plain trong DataStore thay cho xác thực.
- Cân bằng giữa availability và yêu cầu sản phẩm; ghi rõ lựa chọn và kiểm thử negative path.

### 13.5. Quyền và thiết lập

Nếu dùng BiometricPrompt, khai báo `android.permission.USE_BIOMETRIC` trong Manifest theo contract. Khi user cần enroll, có thể đề nghị mở màn hình cài đặt phù hợp qua `Settings.ACTION_BIOMETRIC_ENROLL` trên OS hỗ trợ và `EXTRA_BIOMETRIC_AUTHENTICATORS_ALLOWED` tương ứng; **chỉ làm theo hành động của user**, kiểm tra Intent có được xử lý, sau khi quay lại gọi `canAuthenticate` lần nữa.

Không bật `BiometricPrompt` tự động mỗi lần một Composable recompose.

## 14. Google Play services: có Android nhưng không nhất thiết có Google APIs

### 14.1. Phân biệt ba thứ

| Thành phần | Vai trò | Có trên mọi máy Android không? |
| --- | --- | --- |
| **Android framework** | `Context`, `LocationManager`, `NfcAdapter`, Room qua AndroidX | Các API còn phụ thuộc OS/hardware/permissions |
| **Google Play services (GMS)** | Các Google client APIs như Fused Location, Nearby, Maps dependencies tùy thư viện | **Không**; thiết bị AOSP/thiết bị không dùng GMS có thể thiếu |
| **Google Play Store** | Cửa hàng phân phối/cập nhật app và một số dịch vụ | **Không**; có/không Store không thay trực tiếp check một Google API |
| **Backend của ứng dụng** | API riêng phục vụ đăng nhập/sync ghi chú | Không được đảm bảo bởi trạng thái Play services |

**Lỗi tư duy:** “App chạy trên Android 15 nên chắc chắn có FusedLocationProviderClient” hoặc “Máy có Play Store thì API của bên thứ ba luôn online”. Cả hai không phải một hợp đồng kỹ thuật.

### 14.2. Kiểm tra Google Play services trước khi dùng API phụ thuộc

Nếu ứng dụng thực sự dùng Google APIs, thêm dependency phù hợp `com.google.android.gms:play-services-base` và client API tương ứng. Bản code:

```kotlin
package com.example.notes.device

import android.content.Context
import com.google.android.gms.common.ConnectionResult
import com.google.android.gms.common.GoogleApiAvailability

fun checkGooglePlayServices(context: Context): Capability {
    val status = GoogleApiAvailability
        .getInstance()
        .isGooglePlayServicesAvailable(context)

    return when (status) {
        ConnectionResult.SUCCESS ->
            Capability.Ready

        ConnectionResult.SERVICE_MISSING,
        ConnectionResult.SERVICE_INVALID ->
            Capability.Unavailable(
                UnavailableReason.SERVICE_MISSING,
                RecoveryAction.USE_MANUAL_ALTERNATIVE
            )

        ConnectionResult.SERVICE_VERSION_UPDATE_REQUIRED ->
            Capability.Unavailable(
                UnavailableReason.SERVICE_OUTDATED,
                RecoveryAction.REPAIR_SERVICE
            )

        ConnectionResult.SERVICE_DISABLED ->
            Capability.Unavailable(
                UnavailableReason.SERVICE_DISABLED,
                RecoveryAction.REPAIR_SERVICE
            )

        ConnectionResult.SERVICE_UPDATING ->
            Capability.Unavailable(
                UnavailableReason.SERVICE_UPDATING,
                RecoveryAction.RETRY
            )

        else ->
            Capability.Unavailable(
                UnavailableReason.UNKNOWN_FAILURE,
                RecoveryAction.USE_MANUAL_ALTERNATIVE
            )
    }
}
```

**Phạm vi:** `isGooglePlayServicesAvailable` kiểm tra tình trạng cài đặt/kích hoạt/phiên bản Play services theo yêu cầu client. `SUCCESS` không tự chứng minh:
- Google Maps/Fused Location/Nearby API cụ thể đã cho kết quả;
- location permission đã grant;
- location settings đã bật;
- Google account đã login;
- có mạng/Internet thực sự;
- backend note đang online.

Nếu app **không phụ thuộc GMS**, không thêm thư viện này chỉ để “kiểm tra xem có Google”. Có thể dùng framework APIs và fallback bình thường.

### 14.3. Dịch vụ có thể sửa được theo người dùng, nhưng không ép buộc

`GoogleApiAvailability.getInstance().isUserResolvableError(code)` giúp biết hệ thống hỗ trợ một luồng sửa lỗi cụ thể, chẳng hạn cần cập nhật/bật Google Play services. Có các API để hiện dialog/`makeGooglePlayServicesAvailable` trong **Activity** theo lifecycle và hành động người dùng.

Mẫu logic UI:

```text
User nhấn "Gắn vị trí"
  -> Kiểm tra permission + location settings + GMS API
     |
     +-- SUCCESS         -> thử lấy location
     +-- SERVICE_UPDATING-> "Dịch vụ đang cập nhật", Thử lại sau
     +-- RESOLVABLE      -> "Có thể cần cập nhật/bật dịch vụ"
     |                       [Tự xử lý] [Nhập địa điểm]
     +-- NOT RESOLVABLE  -> [Nhập địa điểm] (không chặn note)
```

**Không** gọi Play services repair UI lúc `Application.onCreate` nếu user chưa dùng tính năng phụ thuộc, và không coi mở repair dialog là đã sửa được. Sau khi user trở lại app, **kiểm tra lại service status** và API khả dụng.

### 14.4. Kiểm tra API cụ thể và xử lý Task bất đồng bộ

Tài liệu Google APIs khuyến nghị `checkApiAvailability(...)` khi bạn cần disable feature nếu một Google API không khả dụng. Một client có thể có mặt nhưng backend/API phụ thuộc vẫn báo lỗi.

Ví dụ Fused Location là **snippet tích hợp** (cần `play-services-location` và `play-services-base`):

```kotlin
package com.example.notes.device

import android.content.Context
import com.google.android.gms.common.GoogleApiAvailability
import com.google.android.gms.location.LocationServices

fun probeFusedLocationApi(
    context: Context,
    onAvailable: () -> Unit,
    onUnavailable: (Throwable) -> Unit
) {
    val client =
        LocationServices.getFusedLocationProviderClient(context)

    GoogleApiAvailability.getInstance()
        .checkApiAvailability(client)
        .addOnSuccessListener { onAvailable() }
        .addOnFailureListener { error -> onUnavailable(error) }
}
```

**Giới hạn:** `onAvailable` chỉ cho biết bước kiểm tra API qua Task thành công. Nó **không** lấy vị trí, không yêu cầu runtime permission và không chứng minh thiết bị đã bật Location. Người dùng có thể rời màn hình trước khi listener trả về; callback phải kiểm tra session/screen còn hợp lệ. Trong code production, gắn listener với scope/lifecycle phù hợp, xử lý cancellation/timeout và lỗi khác theo contract. Nếu Play services thiếu, có thể không nên khởi tạo client ngay khi app bắt đầu; chỉ khởi tạo khi feature được user mở và dependency phù hợp.

### 14.5. Một service khác có thể hoàn toàn không liên quan GMS

- NFC API thuộc Android framework.
- BluetoothAdapter/BluetoothManager thuộc Android framework.
- `SensorManager` thuộc Android framework.
- Camera2 thuộc framework; CameraX thuộc AndroidX.
- `BiometricManager` thuộc AndroidX wrapper/framework.
- `LocationManager` là framework API; `FusedLocationProviderClient` là Google Play services API.

**Sai:** Ẩn toàn bộ các tính năng Android khi Play services thiếu chỉ vì app dùng `GoogleApiAvailability` như một cổng chung. Chỉ đặt check này ở đường code **thực sự cần** GMS.

## 15. Gắn vị trí: permission, location toggle, provider và API service

### 15.1. Điều kiện vị trí không chỉ là GPS

Một tính năng gắn **vị trí gần đúng** cho ghi chú cần:
- user chủ động nhấn “Gắn vị trí”;
- có quyền foreground `ACCESS_COARSE_LOCATION` (hoặc mức cao hơn nếu nghiệp vụ thật sự cần);
- hệ thống location service bật;
- provider/API khả dụng;
- có bản vị trí đủ mới/đủ chính xác cho mục đích;
- không cập nhật note sau khi user đã đổi account.

Thiếu một trong các điều kiện có thể cho kết quả unavailable, nhưng **không nên gộp tất cả thành “Thiết bị không có GPS”**.

### 15.2. Preflight với Android LocationManager (không cần GMS)

```kotlin
package com.example.notes.device

import android.Manifest
import android.content.Context
import android.content.pm.PackageManager
import android.location.LocationManager
import android.os.Build
import androidx.core.content.ContextCompat

fun checkFrameworkLocation(
    context: Context
): Capability {
    val hasCoarse = ContextCompat.checkSelfPermission(
        context,
        Manifest.permission.ACCESS_COARSE_LOCATION
    ) == PackageManager.PERMISSION_GRANTED

    val hasFine = ContextCompat.checkSelfPermission(
        context,
        Manifest.permission.ACCESS_FINE_LOCATION
    ) == PackageManager.PERMISSION_GRANTED

    if (!hasCoarse && !hasFine) {
        return Capability.Unavailable(
            UnavailableReason.MISSING_PERMISSION,
            RecoveryAction.ASK_PERMISSION
        )
    }

    val manager =
        context.getSystemService(LocationManager::class.java)
            ?: return Capability.Unavailable(
                UnavailableReason.TEMPORARILY_UNAVAILABLE,
                RecoveryAction.USE_MANUAL_ALTERNATIVE
            )

    val enabled = try {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.P) {
            manager.isLocationEnabled
        } else {
            manager.isProviderEnabled(
                LocationManager.GPS_PROVIDER
            ) || manager.isProviderEnabled(
                LocationManager.NETWORK_PROVIDER
            )
        }
    } catch (_: SecurityException) {
        false
    }

    return if (enabled) {
        Capability.Ready
    } else {
        Capability.Unavailable(
            UnavailableReason.DISABLED_BY_USER,
            RecoveryAction.OPEN_SETTINGS
        )
    }
}
```

**Giải thích:**
- `LocationManager.isLocationEnabled` có từ Android 9 (API 28), nên nhánh dưới có kiểm tra provider cho OS cũ.
- `ACCESS_COARSE_LOCATION` đủ khi chỉ lấy khu vực gần đúng; không ép người dùng cấp precise nếu không cần.
- Provider được bật **không** bảo đảm có vị trí ngay; xử lý timeout, độ cũ và accuracy của location result.
- Nếu location service đang bị user tắt, chỉ gợi ý mở Settings khi user muốn; luôn cho **nhập địa điểm bằng chữ**.
- Nếu dùng Fused Location, thêm check của GMS ở mục 14 **và** kiểm tra permission/toggle; không bỏ một tầng vì đã có service.

### 15.3. Fused Location có thể thay bằng phương án Android framework

Một thiết kế có thể chọn:
- **Ưu tiên Fused Location** khi Play services và API sẵn có, user cho phép, location bật.
- Khi GMS không sẵn, dùng **Android `LocationManager`** nếu feature/product yêu cầu và permission đã được cấp.
- Khi mọi provider không khả dụng hoặc user Denied, cho nhập tên địa điểm/khu vực bằng tay.
- Cả hai provider chỉ cung cấp location; Repository vẫn phải lưu đúng note/account và không dùng vị trí nếu user đã hủy thao tác.

Không tự kích hoạt framework location ở background để “bù” cho GMS thiếu nếu user chỉ muốn gắn vị trí một lần ở màn soạn ghi chú.

### 15.4. Khi gọi Settings

Với location:
- Có thể dùng `Settings.ACTION_LOCATION_SOURCE_SETTINGS` để người dùng tự bật hệ thống location.
- Nếu dùng Google Play services Location Settings API, có thể có resolution `ResolvableApiException` khi user cho phép điều chỉnh.
- Không tự đổi setting mà không có tương tác, không biến nút “Gắn vị trí” thành vòng nhắc bật GPS vô hạn.
- Sau Settings, recheck permission + toggle + provider.

### 15.5. Không nhầm trạng thái mạng với vị trí

Đôi khi network provider cần kết nối hoặc vị trí cache; có `NetworkCapabilities.NET_CAPABILITY_INTERNET` không có nghĩa có fix location. Ngược lại, GPS có thể hoạt động mà không có Internet liên tục. Xác định chất lượng vị trí bằng **kết quả provider** và thời điểm/accuracy, không bằng icon Wi-Fi.

## 16. Backend và offline: dịch vụ bên ngoài có thể thiếu dù device Ready

### 16.1. Có kết nối không có nghĩa API sẵn

Một tính năng mở rộng có thể cần server giải mã QR, tải profile cảm biến hay sync attachment:
- Network transport có thể có nhưng captive portal hoặc DNS lỗi.
- API có thể trả `401` vì session hết hạn.
- `403` là lỗi quyền; không retry vô hạn như network.
- `404` có thể là tài nguyên không tồn tại.
- `429` yêu cầu backoff theo chính sách.
- `5xx` có thể retry/backoff tùy idempotency.
- Timeout không chứng minh server đã **không** commit.

**Sai:** Hiển thị “Không có camera” khi request API OCR trả 503. Lỗi API nằm ở một boundary khác; giữ kết quả capture trong queue/cục bộ nếu có thể.

### 16.2. Network capability chỉ là tín hiệu

`ConnectivityManager.activeNetwork`/`getNetworkCapabilities` có thể giúp UI hiển thị “có mạng”, `NET_CAPABILITY_VALIDATED` giúp phân biệt truy cập Internet đã được hệ thống kiểm tra, nhưng không đảm bảo **backend cụ thể** hoạt động. Để retry công việc, dùng WorkManager `NetworkType.CONNECTED` cùng HTTP error handling; không tự mở Service polling 1 giây một lần.

### 16.3. Bền vững khi offline

Giả sử user quét NFC được mã `T01` và muốn gắn vào note `A/N01`:
1. Kết quả scan được xác thực format/ownership.
2. Repository ghi note metadata + outbox operation trong **cùng Room transaction**.
3. Nếu mạng offline, UI vẫn báo “Đã lưu trên thiết bị, đang chờ đồng bộ”, không báo “Đã lên máy chủ”.
4. WorkManager xử lý khi có mạng và auth đúng.
5. Nếu backend trả lỗi tạm, outbox vẫn pending và retry có backoff.
6. Nếu user đăng xuất A, không gửi operation của A bằng credential B.

Nếu NFC chưa sẵn hoặc user nhấn Hủy quét, **không tạo operation “đã quét T01” giả**; note text và draft đang mở vẫn nguyên vẹn.

### 16.4. Ranh giới dữ liệu cá nhân

Dữ liệu như NFC tag UID, MAC/BLE identifier, vị trí và dữ liệu sensor có thể nhạy cảm theo ngữ cảnh. Khi ghi vào Room/server:
- chỉ lưu khi người dùng thực sự muốn gắn vào note;
- không log payload/raw identifier trong lỗi capability;
- nếu cần gửi server, nêu mục đích và thời hạn lưu;
- không đặt raw token vào WorkManager input/progress Data;
- cập nhật Data safety disclosure khi app/SDK thu thập/chia sẻ dữ liệu theo chính sách.

## 17. Chuẩn hóa một gateway thực thi capability

### 17.1. Tầng Android adapter

Không cho Composable gọi 7 hệ thống API mỗi lần recompose. Đưa adapter vào một class chỉ phụ thuộc Application context:

```kotlin
package com.example.notes.device

import android.content.Context

class AndroidDeviceCapabilityProbe(
    context: Context,
    private val googleLocationRequired: Boolean = false
) : DeviceCapabilityProbe {

    // Tránh giữ tham chiếu Activity trong object sống lâu.
    private val appContext = context.applicationContext

    override fun nfcTag(): Capability =
        checkNfc(appContext)

    override fun bleScan(): Capability =
        checkBleScan(appContext)

    override fun cameraScan(): Capability =
        checkAnyCamera(appContext)

    override fun biometricUnlock(): Capability =
        checkBiometricUnlock(appContext)

    override fun locationTag(): Capability {
        val framework = checkFrameworkLocation(appContext)

        if (framework !is Capability.Ready) {
            return framework
        }

        return if (googleLocationRequired) {
            checkGooglePlayServices(appContext)
        } else {
            framework
        }
    }
}
```

**Quan trọng:** `checkGooglePlayServices` chỉ compile nếu module thực sự khai dependency Play services. Với app không dùng GMS, **đừng copy class này nguyên trạng** rồi phải kéo dependency không cần; thay bằng một `GoogleServiceGateway` có implementation phụ thuộc GMS ở module riêng, hoặc bỏ nhánh `googleLocationRequired` và chỉ dùng framework location.

Code trên chỉ check Play services nền tảng khi `googleLocationRequired=true`; để dùng Google API thực sự còn cần **`checkApiAvailability`/API call** ở mục 14.4 và error handling.

### 17.2. Adapter có thể test bằng fake

```kotlin
package com.example.notes.device

class FakeDeviceCapabilityProbe(
    private val capabilities: Map<OptionalFeature, Capability>
) : DeviceCapabilityProbe {

    private fun get(feature: OptionalFeature): Capability =
        capabilities[feature] ?: Capability.Unavailable(
            UnavailableReason.UNKNOWN_FAILURE,
            RecoveryAction.USE_MANUAL_ALTERNATIVE
        )

    override fun nfcTag(): Capability =
        get(OptionalFeature.NFC_TAG)

    override fun bleScan(): Capability =
        get(OptionalFeature.BLE_SENSOR)

    override fun cameraScan(): Capability =
        get(OptionalFeature.CAMERA_SCAN)

    override fun biometricUnlock(): Capability =
        get(OptionalFeature.BIOMETRIC_UNLOCK)

    override fun locationTag(): Capability =
        get(OptionalFeature.LOCATION_TAG)
}
```

Không cần máy có NFC để test UX “Không có NFC”; fake cung cấp `MISSING_HARDWARE`. Nhưng fake không chứng minh Android API thật trả null trên một thiết bị; phải bổ sung instrumentation.

### 17.3. Không để state quá khứ làm quyết định cuối

Nếu ViewModel hiển thị NFC Ready lúc 10:00 nhưng user tắt NFC lúc 10:01, khi họ nhấn Quét NFC:
- Gọi lại `probe.nfcTag()`.
- Nếu Disabled, hiển thị “Bật NFC” thay vì crash.
- Nếu Ready, mới thử `enableReaderMode`.
- Vẫn catch `SecurityException`/`IllegalStateException` hoặc result error theo API.
- Nếu thao tác thất bại, cập nhật UI và cleanup reader/callback.

Khi gọi từ nhiều thread, quản lý concurrency, session context và lifecycle; đừng truy cập Android hardware từ `ViewModel` chỉ vì nó có quyền truy cập `ApplicationContext`. Adapter và coordinator làm việc đó.

## 18. ViewModel và Compose: trạng thái có thể hành động

### 18.1. UI state không giữ trực tiếp Android adapters

```kotlin
package com.example.notes.device

data class CapabilitiesUiState(
    val features: Map<OptionalFeature, Capability> =
        emptyMap()
)

class CapabilitiesViewModel(
    private val probe: DeviceCapabilityProbe
) : androidx.lifecycle.ViewModel() {

    private val mutable = kotlinx.coroutines.flow.MutableStateFlow(
        CapabilitiesUiState()
    )
    val state: kotlinx.coroutines.flow.StateFlow<CapabilitiesUiState> =
        mutable

    fun refresh() {
        mutable.value = CapabilitiesUiState(
            features = mapOf(
                OptionalFeature.NFC_TAG to probe.nfcTag(),
                OptionalFeature.BLE_SENSOR to probe.bleScan(),
                OptionalFeature.CAMERA_SCAN to probe.cameraScan(),
                OptionalFeature.BIOMETRIC_UNLOCK to probe.biometricUnlock(),
                OptionalFeature.LOCATION_TAG to probe.locationTag()
            )
        )
    }

    /**
     * Recheck ngay trước khi host UI gọi feature API.
     * Một lần Ready ở đây vẫn chưa đảm bảo API thao tác thành công.
     */
    fun current(feature: OptionalFeature): Capability =
        when (feature) {
            OptionalFeature.NFC_TAG -> probe.nfcTag()
            OptionalFeature.BLE_SENSOR -> probe.bleScan()
            OptionalFeature.CAMERA_SCAN -> probe.cameraScan()
            OptionalFeature.BIOMETRIC_UNLOCK ->
                probe.biometricUnlock()
            OptionalFeature.LOCATION_TAG -> probe.locationTag()
        }
}
```

**Các phép probe này phải nhanh và không chặn main thread.** Ví dụ ở trên chủ yếu đọc trạng thái local. Nếu một feature cần kiểm tra dịch vụ qua network/Task hoặc truy vấn thiết bị tốn thời gian, dùng coroutine adapter/asynchronous repository với StateFlow `Checking`/`Ready`/`Unavailable` và cancellation; không gọi network blocking trong `refresh()`.

### 18.2. Compose hiển thị không ép người dùng bật quyền

```kotlin
package com.example.notes.device

import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.Button
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.compose.LifecycleEventEffect
import androidx.lifecycle.compose.collectAsStateWithLifecycle

@Composable
fun OptionalDeviceFeaturesScreen(
    viewModel: CapabilitiesViewModel,
    onBeginFeature: (OptionalFeature) -> Unit,
    onResolveUnavailable: (
        OptionalFeature,
        Capability.Unavailable
    ) -> Unit
) {
    val ui by viewModel.state.collectAsStateWithLifecycle()

    // Refresh thông tin khi người dùng quay từ Settings.
    // KHÔNG tự gọi ActivityResult permission dialog.
    LifecycleEventEffect(Lifecycle.Event.ON_RESUME) {
        viewModel.refresh()
    }

    Column {
        Text(
            text = "Các tính năng mở rộng (tùy chọn)",
            modifier = Modifier.padding(12.dp)
        )

        for (feature in OptionalFeature.entries) {
            val state = ui.features[feature]
                ?: Capability.Unavailable(
                    UnavailableReason.TEMPORARILY_UNAVAILABLE,
                    RecoveryAction.RETRY
                )

            val presentation = presentCapability(
                feature, state
            )

            Text(
                presentation.title,
                modifier = Modifier.padding(8.dp)
            )

            Button(
                onClick = {
                    // Recheck khi user vừa nhấn vào tính năng.
                    when (val latest = viewModel.current(feature)) {
                        Capability.Ready -> onBeginFeature(feature)
                        is Capability.Unavailable ->
                            onResolveUnavailable(feature, latest)
                    }
                }
            ) {
                Text(presentation.actionLabel ?: "Xem hướng dẫn")
            }
        }
    }
}
```

**Phạm vi:** Composable trên render các lựa chọn/callback nhưng **chưa có Activity/Navigation host**. Host phải triển khai `onBeginFeature` (mở NFC/camera/BLE theo lifecycle) và `onResolveUnavailable` (rationale, mở Settings, nhập tay, retry...). Không tự gọi `startActivity`/request permission trong Composable body. `OptionalFeature.entries` cần Kotlin enum hỗ trợ thuộc tính này (Kotlin 1.9+); nếu project dùng phiên bản cũ, dùng `values()`.

### 18.3. Bảng hành vi UI mẫu

| Feature | Capability | Hiển thị thân thiện | Hành động người dùng |
| --- | --- | --- | --- |
| NFC | MissingHardware | “Máy không hỗ trợ NFC.” | “Nhập mã nhãn” |
| NFC | Disabled | “NFC đang tắt.” | “Mở cài đặt NFC” |
| BLE | MissingPermission | “Để kết nối cảm biến cần quyền Thiết bị ở gần.” | “Cấp quyền” |
| BLE | Disabled | “Bluetooth đang tắt.” | “Bật Bluetooth” |
| Camera | MissingHardware | “Thiết bị không có camera phù hợp.” | “Chọn ảnh có mã / Nhập mã” |
| Biometric | NoneEnrolled | “Chưa thiết lập phương thức mở khóa phù hợp.” | “Thiết lập / Đăng nhập lại” |
| Play location | ServiceMissing | “Không thể dùng dịch vụ vị trí của Google trên thiết bị này.” | “Nhập địa điểm / Provider khác” |
| Play location | ServiceUpdating | “Dịch vụ đang được cập nhật.” | “Thử lại sau” |
| Location | Disabled | “Vị trí trên thiết bị đang tắt.” | “Mở cài đặt / Nhập chữ” |
| Backend | Offline | “Đã lưu trên thiết bị, chờ đồng bộ.” | “Xem ghi chú” |

### 18.4. Tại sao một nút luôn clickable đôi khi tốt hơn disabled?

Với `MissingHardware` hoặc `MissingPermission`, nếu chỉ `enabled=false`, người dùng có thể không hiểu lý do. Một nút **Xem hướng dẫn** hoặc **Nhập thủ công** có ý nghĩa hơn. Chỉ dùng disable khi thực sự không có hành động nào hợp lý, và luôn có text hỗ trợ accessibility/TalkBack.

### 18.5. Không tạo request từ mỗi lần recompose

Sai:

```kotlin
@Composable
fun WrongScreen(viewModel: CapabilitiesViewModel) {
    viewModel.refresh() // SAI: side effect trong composition.
    // Không được launch permission/Settings tại đây.
}
```

Đúng:
- Kiểm tra nhanh bằng lifecycle callback/recheck onClick.
- Với bất đồng bộ có `Checking`, dùng `LaunchedEffect` được gắn vào scope/screen khi cần **load status**, **không** mở system permission prompt khi người dùng chưa chọn.
- Cleanup reader/sensor/connection ở owner lifecycle.
- Tránh callback cũ làm UI account B nhận dữ liệu account A sau khi navigation/session đổi.

## 19. Phục hồi lỗi thực thi: preflight Ready vẫn có thể thất bại

### 19.1. TOCTOU: time of check, time of use

```text
T0: checkBleScan() -> Ready
T1: User tắt Bluetooth trong Quick Settings
T2: App gọi startScan()
T3: Scanner null hoặc API ném SecurityException / failure
T4: App cleanup, hiển thị trạng thái mới, cho Retry/Manual
```

Đây là lỗi **time-of-check-to-time-of-use**, không thể sửa hoàn toàn chỉ bằng cách check thêm 2 lần. Khi thao tác:
- recheck ngay trước gọi API;
- bắt các lỗi có contract như `SecurityException`, missing adapter, callback failure;
- đặt timeout có giới hạn;
- unregister/close callback/resource trong `finally`/lifecycle cleanup;
- phân biệt user cancellation với hardware failure;
- refresh status nếu user quay lại từ Settings.

### 19.2. Dùng kết quả có kiểu thay vì nuốt exception

```kotlin
package com.example.notes.device

sealed interface ImportResult {
    data class Imported(
        val noteId: String,
        val importedCount: Int
    ) : ImportResult

    data class Unavailable(
        val capability: Capability.Unavailable
    ) : ImportResult

    data object Cancelled : ImportResult

    data class Failed(
        val retryable: Boolean,
        val diagnosticCode: String
    ) : ImportResult
}
```

Mapping:
- **Unavailable** là điều kiện năng lực/permission, thường biết trước khi làm.
- **Cancelled** là người dùng hoặc coroutine hủy thao tác, không coi như lỗi cần spam.
- **Failed(retryable=true)** là lỗi tạm sau khi thao tác, ví dụ timeout BLE.
- **Imported** chỉ trả khi dữ liệu đã được **lưu Room thành công** theo owner đúng, không phải khi adapter trả Ready.

### 19.3. Coordinator giữ ownership của tài nguyên

Ví dụ pseudocode cho một phiên BLE:

```kotlin
suspend fun importOneMeasurement(
    accountId: String,
    noteId: String
): ImportResult {
    val capability = capabilityProbe.bleScan()

    if (capability is Capability.Unavailable) {
        return ImportResult.Unavailable(capability)
    }

    return try {
        // Interface mẫu; implementation thật phải có BLE callbackFlow
        // awaitClose(stopScan), timeout, permission và GATT cleanup.
        val measurement = bleReader.readOneWithTimeout()

        // Repository kiểm tra owner/session/revision ở commit boundary.
        notesRepository.attachMeasurement(
            accountId = accountId,
            noteId = noteId,
            measurement = measurement
        )

        ImportResult.Imported(
            noteId = noteId,
            importedCount = 1
        )
    } catch (c: kotlinx.coroutines.CancellationException) {
        throw c
    } catch (_: SecurityException) {
        ImportResult.Unavailable(
            Capability.Unavailable(
                UnavailableReason.MISSING_PERMISSION,
                RecoveryAction.ASK_PERMISSION
            )
        )
    } catch (_: java.io.IOException) {
        ImportResult.Failed(
            retryable = true,
            diagnosticCode = "BLE_IO_ERROR"
        )
    }
}
```

**Pseudocode:** `capabilityProbe`, `bleReader` và `notesRepository` là dependencies phải cung cấp trong project. Không xem đoạn này là một BLE implementation hoàn chỉnh. Nếu `readOneWithTimeout` có thể ném timeout coroutine `TimeoutCancellationException`, xử lý theo policy của phiên đọc chứ đừng nuốt mọi `CancellationException` một cách mù quáng. Cần bảo đảm callback flow đóng scanner/GATT khi cancel; bản thân `try/catch` không tự dừng hardware nếu implementation không release.

### 19.4. Hạn chế retry và backoff

Không dùng:

```kotlin
while (true) {
    tryStartBluetoothScan() // Không có timeout/backoff.
}
```

Thay vào đó:
- với scan do người dùng mở: timeout 10–30 giây **nếu phù hợp yêu cầu sản phẩm**, sau đó cho Retry bằng nút;
- với backend/offline sync: WorkManager constraints và backoff;
- với `SERVICE_UPDATING`: không hỏi cập nhật lặp liên tục; cho user quay lại và thử lại;
- với `MISSING_HARDWARE`: retry không giúp có chip mới trên cùng thiết bị;
- với `NOT_ENROLLED`: chỉ kiểm tra lại sau khi user đã thiết lập bảo mật.

Thời gian 10–30 giây là ví dụ thiết kế bài học, không phải giới hạn bắt buộc của Bluetooth/Android; test và điều chỉnh theo use case.

### 19.5. Không ném lỗi phần cứng lên tầng ghi chú cốt lõi

Nếu lỗi camera khiến `Room.saveDraft` bị rollback dù người dùng vẫn muốn lưu chữ, kiến trúc đã ghép chặt sai:
- Lưu text/draft độc lập.
- Chỉ tạo attachment khi capture/import thành công.
- Đồng bộ attachment trong outbox riêng hoặc operation rõ trạng thái.
- Nếu user hủy chọn ảnh, không tạo attachment rỗng.
- Nếu user thiếu GMS, đừng vô hiệu `WorkManager` sync text qua HTTPS nếu backend không phụ thuộc GMS.

### 19.6. Bảo vệ account/session khi callback muộn

Giả sử user `A` đang scan BLE để gắn dữ liệu vào `A/N01`, rồi đổi sang `B` trước khi nhận callback:
1. Callback không được cập nhật UI B bằng dữ liệu A.
2. Repository xác minh account/note owner trước khi commit.
3. Nếu chưa commit thì hủy/bỏ kết quả scan theo user intent.
4. Nếu đã commit hợp lệ vào A trước khi đổi account, không xóa A một cách âm thầm.
5. Backend vẫn xác thực access token/ownership khi đồng bộ.

`Capability.Ready` của Bluetooth là **trạng thái toàn thiết bị**, không phải bằng chứng user đang được phép ghi vào bất kỳ ghi chú nào.

## 20. Unit test: mô phỏng thiết bị thiếu phần cứng mà không cần thiết bị thật

### 20.1. Kiểm tra mapping trạng thái sang hành động

Tạo `src/test/java/com/example/notes/device/CapabilityPresentationTest.kt`:

```kotlin
package com.example.notes.device

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

class CapabilityPresentationTest {

    @Test
    fun missingNfcSuggestsManualInput() {
        val result = presentCapability(
            OptionalFeature.NFC_TAG,
            Capability.Unavailable(
                UnavailableReason.MISSING_HARDWARE,
                RecoveryAction.USE_MANUAL_ALTERNATIVE
            )
        )

        assertFalse(result.canAttempt)
        assertEquals("Nhập thủ công", result.actionLabel)
    }

    @Test
    fun disabledBluetoothSuggestsSettings() {
        val result = presentCapability(
            OptionalFeature.BLE_SENSOR,
            Capability.Unavailable(
                UnavailableReason.DISABLED_BY_USER,
                RecoveryAction.OPEN_SETTINGS
            )
        )

        assertFalse(result.canAttempt)
        assertEquals("Mở cài đặt", result.actionLabel)
    }

    @Test
    fun missingPermissionSuggestsPermissionAction() {
        val result = presentCapability(
            OptionalFeature.CAMERA_SCAN,
            Capability.Unavailable(
                UnavailableReason.MISSING_PERMISSION,
                RecoveryAction.ASK_PERMISSION
            )
        )

        assertEquals("Cấp quyền", result.actionLabel)
    }

    @Test
    fun readySupportsAttempt() {
        val result = presentCapability(
            OptionalFeature.NFC_TAG,
            Capability.Ready
        )

        assertTrue(result.canAttempt)
        assertEquals("Bắt đầu", result.actionLabel)
    }

    @Test
    fun noActionIsAllowedForInformationalState() {
        val result = presentCapability(
            OptionalFeature.LOCATION_TAG,
            Capability.Unavailable(
                UnavailableReason.UNKNOWN_FAILURE,
                RecoveryAction.NONE
            )
        )

        assertNull(result.actionLabel)
        assertFalse(result.canAttempt)
    }
}
```

**Test đã xác minh:** `UnavailableReason` và `RecoveryAction` được map như dự kiến; không đánh đồng missing NFC với disabled BLE. Test **không** chứng minh Android thiết bị thật thực sự có/không có các feature.

### 20.2. Test FakeDeviceCapabilityProbe cho ViewModel

```kotlin
package com.example.notes.device

import org.junit.Assert.assertEquals
import org.junit.Test

class CapabilitiesViewModelTest {

    @Test
    fun oneMissingFeatureDoesNotDisableOtherFeatures() {
        val fake = FakeDeviceCapabilityProbe(
            mapOf(
                OptionalFeature.NFC_TAG to Capability.Unavailable(
                    UnavailableReason.MISSING_HARDWARE,
                    RecoveryAction.USE_MANUAL_ALTERNATIVE
                ),
                OptionalFeature.BLE_SENSOR to Capability.Ready,
                OptionalFeature.CAMERA_SCAN to Capability.Ready,
                OptionalFeature.BIOMETRIC_UNLOCK to Capability.Ready,
                OptionalFeature.LOCATION_TAG to Capability.Ready
            )
        )

        val viewModel = CapabilitiesViewModel(fake)
        viewModel.refresh()

        val map = viewModel.state.value.features

        assertEquals(
            UnavailableReason.MISSING_HARDWARE,
            (map[OptionalFeature.NFC_TAG]
                as Capability.Unavailable).reason
        )
        assertEquals(
            Capability.Ready,
            map[OptionalFeature.BLE_SENSOR]
        )
        assertEquals(
            Capability.Ready,
            map[OptionalFeature.CAMERA_SCAN]
        )
    }
}
```

Vì `CapabilitiesViewModel` ở ví dụ chỉ cập nhật `MutableStateFlow` đồng bộ (không launch `viewModelScope`), test này có thể chạy như một JVM unit test với dependency lifecycle/ViewModel/Flow thông thường. Nếu đổi `refresh` thành suspend hoặc dùng dispatcher, cần `kotlinx-coroutines-test` và inject test dispatcher.

### 20.3. Test cập nhật trạng thái sau Settings

Fake mutable:

```kotlin
package com.example.notes.device

class MutableFakeNfcProbe(
    var currentNfc: Capability
) : DeviceCapabilityProbe {

    override fun nfcTag(): Capability = currentNfc

    override fun bleScan(): Capability = Capability.Ready
    override fun cameraScan(): Capability = Capability.Ready
    override fun biometricUnlock(): Capability = Capability.Ready
    override fun locationTag(): Capability = Capability.Ready
}
```

Test:

```kotlin
package com.example.notes.device

import org.junit.Assert.assertEquals
import org.junit.Test

class CapabilityRefreshTest {

    @Test
    fun refreshReadsLatestState() {
        val fake = MutableFakeNfcProbe(
            Capability.Unavailable(
                UnavailableReason.DISABLED_BY_USER,
                RecoveryAction.OPEN_SETTINGS
            )
        )

        val vm = CapabilitiesViewModel(fake)
        vm.refresh()

        assertEquals(
            UnavailableReason.DISABLED_BY_USER,
            (vm.state.value.features[OptionalFeature.NFC_TAG]
                as Capability.Unavailable).reason
        )

        // Mô phỏng user bật NFC trong Settings.
        fake.currentNfc = Capability.Ready
        vm.refresh()

        assertEquals(
            Capability.Ready,
            vm.state.value.features[OptionalFeature.NFC_TAG]
        )
    }
}
```

**Không suy sai:** Test trên chứng minh ViewModel thực sự **đọc lại probe** khi gọi `refresh()`; nó **không** chứng minh Activity đã nhận `ON_RESUME` hoặc máy thật bật NFC. Điều đó thuộc instrumentation.

### 20.4. Một property đáng kiểm thử: core usable bất kể optional feature

Với mọi tổ hợp `Ready`/`Unavailable` của năm feature:
- Nút “Lưu ghi chú bằng chữ” vẫn hoạt động.
- Room vẫn lưu note/draft theo account.
- Outbox text vẫn có thể được schedule qua WorkManager khi mạng có lại.
- Không phát lỗi “MissingHardware” nếu backend chỉ bị timeout.

Có thể tạo một `NotesCoreRepository` fake và test `saveTextNote("A","N01",...)` độc lập với `DeviceCapabilityProbe`: phụ thuộc trực tiếp giữa chúng thường là một **dấu hiệu coupling không cần thiết**.

## 21. Instrumentation: kiểm tra trạng thái Android thật

### 21.1. Những ca phải chạy trên thiết bị/emulator

Không phải mọi tình huống “không có phần cứng” đều dễ giả trên một emulator. Một emulator có thể khai camera ảo, nhưng không có chip NFC thật; Play services image và AOSP image có phần mềm hệ thống khác nhau. Cần phối hợp:
- **Pure unit tests** dùng FakeProbe để bao phủ các trạng thái khó dựng.
- **Instrumentation** để xác thực `PackageManager`, permission và lifecycle trên OS thật.
- **Device lab** có phần cứng tương ứng cho scan BLE/NFC, camera và biometric.
- **Network stub/MockWebServer** để kiểm tra backend offline/503 mà không phụ thuộc server production.

### 21.2. Ví dụ instrumentation đọc feature flags

Tạo `src/androidTest/java/com/example/notes/device/HardwareProbeTest.kt`:

```kotlin
package com.example.notes.device

import android.content.Context
import android.content.pm.PackageManager
import androidx.test.core.app.ApplicationProvider
import androidx.test.ext.junit.runners.AndroidJUnit4
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNotNull
import org.junit.Test
import org.junit.runner.RunWith

@RunWith(AndroidJUnit4::class)
class HardwareProbeTest {

    @Test
    fun nfcProbeReturnsAValidCapability() {
        val context =
            ApplicationProvider.getApplicationContext<Context>()

        val result = checkNfc(context)

        // Kết quả phụ thuộc thiết bị; test không giả mọi máy có NFC.
        assertNotNull(result)
    }

    @Test
    fun noNfcFeatureMustNotBeReady() {
        val context =
            ApplicationProvider.getApplicationContext<Context>()
        val hasNfc = context.packageManager.hasSystemFeature(
            PackageManager.FEATURE_NFC
        )

        if (!hasNfc) {
            val result = checkNfc(context)
            assertEquals(
                UnavailableReason.MISSING_HARDWARE,
                (result as Capability.Unavailable).reason
            )
        }
    }
}
```

**Giới hạn:** Test `assertNotNull(result)` chủ yếu kiểm tra adapter **không crash** trong môi trường hiện tại; không đủ để xác nhận radio/read tag chạy được. Vì `checkNfc` phải có `android.permission.NFC` trong Manifest của test app nếu dùng NFC, test trên một build khai báo khác có thể không phản ánh đường production. Một test thực tế cần kiểm tra cả báo cáo thiết bị (`hasNfc`) và lý do status, cộng test reader mode thực với tag khi thiết bị hỗ trợ.

### 21.3. Không gán kết quả thiết bị cho hệ điều hành nói chung

Nếu emulator AOSP API 35 trả `SERVICE_MISSING`:
- kết luận hợp lệ: **trên image này, Google Play services không có/không khả dụng**;
- kết luận **không hợp lệ**: “Mọi Android 15 đều thiếu Google Play services”.

Nếu tablet không có NFC:
- kiểm tra missing hardware và fallback;
- không dùng kết quả đó để khẳng định mọi tablet đều không có NFC.

### 21.4. Ma trận test có kiểm soát

| Test ID | Điều kiện ban đầu | Thao tác | Kết quả mong đợi |
| --- | --- | --- | --- |
| CAP01 | Thiết bị không NFC | Mở Đọc thẻ | `MISSING_HARDWARE`; có Nhập mã |
| CAP02 | Có NFC, radio tắt | Mở Đọc thẻ | `DISABLED_BY_USER`; Settings tùy chọn |
| CAP03 | Có NFC, radio bật | Nhấn Quét | Reader mode bắt đầu nếu Activity cho phép |
| CAP04 | Không có tag gần máy | Đợi scan timeout | “Chưa có thẻ”, không “Thiếu NFC” |
| CAP05 | Không có BLE | Mở Kết nối cảm biến | Nhập chỉ số thủ công |
| CAP06 | Có BLE, Bluetooth off | Mở Kết nối | Có hướng dẫn bật, không crash |
| CAP07 | Android 12+, thiếu BLUETOOTH_SCAN | User nhấn tìm | Xin Nearby devices đúng lúc |
| CAP08 | User Deny Nearby devices | Quay về note | Không scan, core vẫn usable |
| CAP09 | BLE scan, không có thiết bị | Hết timeout | Không retry vô hạn, nút Thử lại |
| CAP10 | BLE đang scan, user tắt Bluetooth | Callback/error | Stop scan, cập nhật capability |
| CAP11 | Camera missing | Mở QR scan | Photo Picker/nhập mã thay thế |
| CAP12 | Camera có nhưng permission denied | User nhấn Quét | Xin CAMERA theo ngữ cảnh |
| CAP13 | Chỉ có camera trước | Chọn back camera | Fallback/đổi camera phù hợp |
| CAP14 | Camera đang bị app khác dùng | Thử bind | Xử lý lỗi temporary, release |
| CAP15 | Gyroscope không tồn tại | Mở đo độ nghiêng | Nhập số tay/không chặn note |
| CAP16 | Biometric không enroll | Mở khóa nhanh | Settings/reauth, không unlock sai |
| CAP17 | Sensor biometric tạm lỗi | Mở khóa | Retry hoặc credential fallback |
| CAP18 | Thiết bị chỉ có device credential | Mở khóa với flags hỗ trợ | Không báo “vân tay đã sẵn” sai |
| CAP19 | Android AOSP không GMS | Gắn vị trí qua Google API | Fallback LocationManager/nhập tay |
| CAP20 | GMS cần cập nhật | Mở Google API feature | User-controlled repair, không spam |
| CAP21 | GMS SUCCESS, location off | Gắn vị trí | Không gọi vị trí thành công giả |
| CAP22 | GMS SUCCESS, permission denied | Gắn vị trí | Xin foreground location đúng lúc |
| CAP23 | Có location provider, fix timeout | Chờ kết quả | Fallback/Retry, không “thiếu GPS” |
| CAP24 | Backend offline/503 | Lưu note | Room local OK, outbox pending |
| CAP25 | Network kết nối nhưng backend 401 | Sync | Cần auth/reauth, không retry bừa |
| CAP26 | User quay từ Settings | Nhìn capability card | Trạng thái mới được refresh |
| CAP27 | Tắt Bluetooth giữa check và scan | Call API | Không crash, cleanup, giải thích |
| CAP28 | Chuyển account giữa async callback | Kết quả đến muộn | Không lưu dữ liệu sang account mới |
| CAP29 | Rotate screen khi NFC/Camera đang active | Recreation | Release/rebind đúng lifecycle |
| CAP30 | Tắt mọi optional feature | Sửa/lưu N01 | Core note vẫn hoạt động |
| CAP31 | Manifest `required=true` vô tình | Kiểm tra Play/device filtering | Phát hiện và sửa nếu feature optional |
| CAP32 | Chỉ thiếu GMS | Đọc NFC/Cam/Room notes | Các feature không phụ thuộc GMS vẫn dùng được |

**Mỗi ca phải ghi môi trường**: model/emulator, OS API, targetSdk, permissions, trạng thái radio/service, kiểu tài khoản, `PASS/FAIL/NOT_RUN`. Không tuyên bố “đã test trên Android 16” chỉ vì có mã `Build.VERSION.SDK_INT`.

### 21.5. Kiểm thử UI Accessibility

- Khi tính năng không hỗ trợ, cần có thông báo **bằng chữ**, không chỉ làm nút xám.
- Các tùy chọn “Nhập mã”, “Chọn ảnh”, “Thử lại”, “Mở cài đặt” dùng label rõ.
- TalkBack nêu được lý do feature không sẵn có.
- Font scale lớn không làm biến mất nút fallback.
- Khi có loading async, trạng thái “Đang kiểm tra” phải không gây spam.
- Không buộc user lặp việc bật radio/quyền khi đã lựa chọn bỏ qua.
- Cân nhắc layout tablet/ChromeOS không có camera hoặc cảm biến nhưng có bàn phím/chuột.

## 22. Bảo mật, quyền riêng tư và hiệu năng

### 22.1. Không xin quyền cho hardware không tồn tại

Nếu `NfcAdapter.getDefaultAdapter()==null`, hướng dẫn “Cấp quyền NFC” là sai: không có chip để kích hoạt. Với camera optional, không xin `CAMERA` khi chỉ cần chọn ảnh có sẵn. Với GMS thiếu, không bắt user cài dịch vụ chỉ để xem note offline.

### 22.2. Phân biệt vấn đề quyền và tính năng tạm lỗi

- Permission Denied → hướng dẫn khi user mở feature, có Cancel/đường thay thế.
- Device Disabled → user-controlled Settings/toggle.
- Hardware Missing → không yêu cầu permission/settings vô ích; có fallback.
- Service Missing/Invalid → không tự cài ứng dụng hệ thống; thông báo hạn chế rõ.
- Security-sensitive failure → không tự hạ thấp xác thực hoặc tắt TLS chỉ để “chạy được”.

**Không làm gì ở bản release** như bỏ certificate verification, yêu cầu `MANAGE_EXTERNAL_STORAGE` cho chọn một ảnh hoặc bật camera/mic nền để “chẩn đoán availability”.

### 22.3. Resource ownership

Nếu tạo:
- NFC reader mode: tắt theo Activity lifecycle.
- BLE `ScanCallback`: gọi `stopScan`, đóng GATT và hủy listeners khi kết thúc.
- CameraX use case: `unbind` theo LifecycleOwner/camera scope.
- SensorManager listener: `unregisterListener`.
- Location request: remove updates hoặc cancel Task/suspend scope phù hợp.
- BiometricPrompt: hủy/điều phối callback theo vòng đời, không giữ Activity cũ.
- Google Task callback: bỏ kết quả khi screen/account đã thay đổi.

**Khi process bị hệ thống kill, không hứa `finally` hoặc `onDestroy` luôn chạy.** Các kết quả có giá trị phải được commit trong Room trước; WorkManager đảm trách retry công việc bền vững. Trạng thái reader/scan trong RAM không tự khôi phục khi app mở lại trừ khi user chủ động mở tính năng.

### 22.4. Observability có kiểm soát

Ví dụ telemetry an toàn hơn:

```text
event: optional_feature_unavailable
feature: nfc_tag
reason: missing_hardware
android_api: 35
app_feature_version: 2

Không gửi:
- NFC UID/serial thực
- địa chỉ BLE/MAC hoặc tên thiết bị cá nhân
- tọa độ chính xác
- ảnh/thông tin sinh trắc học
- note title/body
- bearer token
```

Thậm chí device model và metadata có thể liên kết được với người dùng khi kết hợp nguồn khác; giảm thu thập tới mức cần thiết, tuân thủ quyền riêng tư và chính sách crash/analytics.

### 22.5. Không polling vô hạn

Đừng đặt:
```kotlin
while (true) {
    viewModel.refresh() // Mỗi 100ms, dù user đang đọc note.
    delay(100)
}
```

Tốt hơn:
- refresh khi screen mới mở và `ON_RESUME`;
- recheck khi user bấm một feature;
- đăng ký những system callbacks/broadcast **có contract** phù hợp và unregister;
- với Task không biết thời điểm hoàn tất, đặt timeout/cancellation hợp lý;
- với backend network, dùng WorkManager constraints/backoff chứ không giữ Service CPU liên tục.

## 23. Những lỗi điển hình và cách chẩn đoán

| Lỗi/triệu chứng | Nguyên nhân thường gặp | Sửa |
| --- | --- | --- |
| App không xuất hiện trên Play cho tablet | `uses-feature` bị required hoặc permission ngầm suy feature | Khai optional rõ, xem merged manifest/Play filtering |
| Quét NFC crash trên máy không có NFC | `getDefaultAdapter(context)!!` | Null-safe, fallback nhập mã |
| Không có NFC nhưng UI yêu cầu bật NFC | Trộn MissingHardware với Disabled | Tách status, không mở Settings vô nghĩa |
| NFC đã bật nhưng không đọc tag | Tag/format không khớp, Activity reader mode chưa active | Kiểm tra scan operation và lifecycle, không gán hardware missing |
| BLE scan `SecurityException` trên Android 12+ | Thiếu `BLUETOOTH_SCAN`/`CONNECT` theo API | Request đúng permission khi user mở feature |
| BLE được báo supported nhưng không có result | Thiết bị ngoại vi xa/hết pin/timeout | Hiển thị “không tìm thấy”, Retry hữu hạn |
| Adapter non-null nhưng Bluetooth off | Chỉ kiểm tra `FEATURE_BLUETOOTH_LE` | Kiểm tra `adapter.isEnabled` sau permission |
| BLE scanner null | Radio off/tạm chưa khả dụng | Disabled vs Temporary, không kết luận thiếu chip |
| Camera scanner crash trên ChromeOS | Giả định luôn có camera sau | Check lens/camera selector, Photo Picker/nhập mã |
| Camera permission granted nhưng bind fail | Camera busy/privacy toggle/OS restrictions | Catch error, unbind và fallback |
| `getDefaultSensor` trả null | Sensor vắng hoặc không truy cập được | Không dereference; status/fallback |
| Biometric không enroll nhưng UI nói thiếu cảm biến | Map nhầm `NONE_ENROLLED` thành `NO_HARDWARE` | Hướng dẫn enroll hoặc reauth |
| `canAuthenticate` Ready được coi là unlock | Lẫn readiness với authentication | Gọi `BiometricPrompt.authenticate` và kiểm callback |
| GMS missing khiến toàn app trắng | Đặt Google API làm dependency của Home/Repository | Chỉ gate feature GMS, core offline vẫn hoạt động |
| GMS SUCCESS nhưng Location không có | Location toggle/permission/API fix lỗi | Kiểm tra các tầng riêng và result |
| Service disabled không tự sửa được | App tự ép cài Play services | User-controlled repair hoặc fallback |
| Có Internet nhưng API 503 | Nhầm Network status với backend health | Room outbox + retry/backoff |
| User từ Settings trở lại, status không đổi | Cache trạng thái ở startup | Refresh `ON_RESUME` và onClick |
| UI tự mở permission prompt khi recomposition | Launch side effect trong Composable body | Launch từ event user, lifecycle chỉ refresh |
| Account B nhận kết quả BLE của A | Callback cũ không kiểm session | Owner/generation check trước commit |
| Note biến mất khi camera fail | Lưu note phụ thuộc capture transaction sai | Giữ core text trong Room độc lập |
| Pin tụt khi mở note | Scan/BLE/gyro polling luôn chạy | Start theo user intent, timeout và release |
| WorkManager mang raw MAC/token trong `Data` | Không tách payload nhạy cảm | Work Data chỉ opaque queue selector |
| Test AOSP GMS missing nhưng app fail | Không test đường không có Google | Fake service status + AOSP emulator |
| Hardware fake test PASS nhưng thiết bị thật crash | Không có instrumentation, thiếu permission/race | Device matrix, recheck/catch/finally |

### 23.1. Trình tự debug ngắn gọn

1. **Xác định feature thật sự là tùy chọn hay bắt buộc.**
2. Kiểm tra OS/targetSdk/compileSdk của build thực.
3. Đọc **merged Manifest**, `uses-feature required` và permission khai báo.
4. Xác minh **hardware API** (NFC adapter, BLE manager, camera selector, sensor).
5. Xác minh **permission hiện tại**, không dùng cached boolean.
6. Xác minh **radio/provider/toggle** và vòng đời Activity.
7. Xác minh **GMS/Google API availability** nếu code thật sự cần.
8. Xác minh network/account/backend riêng biệt.
9. Tái hiện bằng trạng thái denial/disabled/missing và event user cụ thể.
10. Kiểm tra cleanup/callback cũ/session owner.
11. Đối chiếu fallback và data persistence Room.
12. Ghi kết quả theo từng environment, không suy rộng từ một thiết bị.

### 23.2. Phân biệt lỗi tạm thời và lỗi vĩnh viễn

| Tình huống | Có thể cải thiện khi thử lại? | UX hợp lý |
| --- | --- | --- |
| Không có NFC chip | Thường không trên cùng thiết bị | Nhập mã |
| Bluetooth đang tắt | Có, khi user bật | Mở cài đặt theo lựa chọn |
| Permission bị từ chối | Có, khi user cấp | Rationale, Settings nếu cần |
| Biometric chưa enroll | Có, sau thiết lập | Setup/reauth |
| Camera busy | Có, khi hardware được giải phóng | Retry, Photo Picker |
| Play services updating | Có, sau cập nhật | Thử lại sau |
| Play services missing trên thiết bị không GMS | Không nhất thiết có cách cài hợp lệ | Framework alternative/nhập tay |
| Mất Internet | Có, khi kết nối trở lại | Room offline + WorkManager |
| Backend 403 | Không xử lý bằng retry network | Kiểm tra quyền tài khoản |
| API level không hỗ trợ | Thường không, trừ cập nhật OS | API thay thế/disable feature |

**Khi lý do không thể khắc phục bởi user**, đừng đặt nút “Thử lại” làm giải pháp duy nhất; cần giải thích giới hạn và fallback có ý nghĩa.

## 24. Bài thực hành: làm cho tính năng mở rộng thất bại an toàn

### 24.1. Đề bài và dữ kiện

Bạn là developer của **Sổ tay học Android** (Kotlin + Compose + ViewModel/StateFlow + Room + WorkManager). Tính năng cốt lõi cho phép người dùng **đọc/sửa/lưu note text khi không có mạng**. Những chức năng dưới đây đều là **tùy chọn**.

**Dữ kiện chung của bài (do bài học giả định):**

| Mã | Giá trị giả định |
| --- | --- |
| Người dùng đang hoạt động | Account `A` |
| Ghi chú | `N01` |
| Nội dung đã lưu | `"Học Kotlin"` |
| Bản nháp chưa hoàn tất | `"Học Kotlin, Compose và Room"` |
| Outbox operation | `R1` cập nhật A/N01, `state=PENDING` |
| Trạng thái mạng lúc đầu | Offline |
| UI | Compose screen của A/N01 |
| Mục tiêu | Bổ sung NFC/BLE/camera/biometric/location không phá chức năng note text |
| Backend | Chỉ đồng bộ qua HTTPS; chưa có API xác thực phần cứng |
| Ngôn ngữ | Tiếng Việt |
| Điểm kiểm tra | 100 điểm theo rubric bên dưới |

**Không phải một thiết bị duy nhất có mọi trạng thái lỗi cùng lúc.** Các nhánh dưới là **ca độc lập**, trừ khi bài nêu rõ nối tiếp trong cùng một timeline. Không cộng dồn một lần user cấp permission ở ca 1 sang ca 2.

### 24.2. Năm cấu hình thiết bị giả định

| Thiết bị/ca | Dữ kiện được cung cấp | Kết quả cần thiết kế |
| --- | --- | --- |
| **D1 — Tablet không NFC** | `FEATURE_NFC=false`, `NfcAdapter=null`, note core OK | Không crash/không mở NFC Settings; nhập mã tag |
| **D2 — Máy BLE đang tắt** | `FEATURE_BLUETOOTH_LE=true`, adapter non-null, đã có quyền cần thiết, `isEnabled=false` | Gợi ý user bật Bluetooth hoặc nhập chỉ số |
| **D3 — Camera không sẵn ngay lúc dùng** | Camera feature có, CAMERA permission granted, camera đang bị app khác chiếm | Catch failure, release, cho chọn ảnh/nhập mã |
| **D4 — Máy không Google Play services** | Android framework hoạt động, `SERVICE_MISSING`, Room OK | Fused API unavailable, LocationManager/nhập tay |
| **D5 — Biometric chưa cấu hình** | `canAuthenticate(...)=BIOMETRIC_ERROR_NONE_ENROLLED` | Enrollment theo user choice hoặc reauth, **không unlock trực tiếp** |

**Bổ sung tách riêng:** Mạng `OFFLINE` trong ví dụ A/N01 ảnh hưởng đồng bộ outbox R1, **không** làm D1–D5 tự biến thành mất phần cứng.

### 24.3. Phần A — capability inventory

1. Xác định **năm OptionalFeature** và phân loại mỗi chức năng là core/optional.
2. Viết cho mỗi chức năng: hardware/service/API, permission nếu có, UI entry point, dữ liệu thu thập và fallback.
3. Trong Manifest, đánh dấu `android:required="false"` cho những hardware có thể thiếu nhưng ứng dụng vẫn chạy.
4. Giải thích vì sao **không** đặt `android.hardware.nfc required=true` chỉ để app biết có nút NFC.
5. Kiểm tra những permission có thể làm Play suy ra hardware requirement và cách khai báo `uses-feature` rõ.
6. Giải thích vì sao `hasSystemFeature(FEATURE_CAMERA_ANY)` chưa đảm bảo QR camera sau hoạt động.

### 24.4. Phần B — viết các probe

7. Tạo `Capability` và `UnavailableReason` rõ ý nghĩa.
8. Viết `checkNfc(context)` có null-safe và `isEnabled`.
9. Viết `checkBleScan(context)` kiểm tra BLE hardware, adapter, quyền Android 12+ và radio.
10. Viết `checkAnyCamera(context)` cho camera trực tiếp, tách Photo Picker.
11. Viết `checkBiometricUnlock(context)` xử lý `SUCCESS`, `NO_HARDWARE`, `HW_UNAVAILABLE`, `NONE_ENROLLED`.
12. Viết `checkGooglePlayServices(context)` xử lý `SUCCESS`, `MISSING`, `UPDATE_REQUIRED`, `DISABLED`.
13. Nếu dùng location qua GMS, giải thích vì sao vẫn phải check location permission/toggle và API cụ thể.
14. Nếu không có GMS, nêu một fallback không cần Google Play services.
15. Không đưa access token/account note vào kết quả probe.

### 24.5. Phần C — UI và error handling

16. Thiết kế Composable hiển thị lý do “Không có NFC” khác “NFC đang tắt”.
17. D1 có nút `Nhập mã từ nhãn`; không gợi mở Settings vô ích.
18. D2 có nút user-controlled enable Bluetooth; nếu người dùng bỏ qua, vẫn nhập số đo tay.
19. D3 catch lỗi camera busy rồi mở được Photo Picker hoặc nhập mã; không xóa draft A/N01.
20. D4 giữ note UI và WorkManager sync text, dù GMS không có.
21. D5 cho cấu hình bảo mật hoặc đăng nhập lại; không cho xem note riêng tư chỉ vì sensor chưa enroll.
22. Recheck trạng thái trên `ON_RESUME` và ngay trước `onBeginFeature`.
23. Trong callback async, bảo vệ account A/N01 khỏi kết quả của màn hình đã đóng.
24. Thử bật/tắt Bluetooth **giữa lúc check và startScan**, xử lý failure mà không crash.
25. Nếu người dùng hủy feature, không tạo attachment/measurement/outbox operation mới vô căn cứ.

### 24.6. Phần D — Room và WorkManager vẫn hoạt động

Tại thời điểm T0, Room đã có:

```text
Account: A
Note: N01
savedBody: "Học Kotlin"
draftBody: "Học Kotlin, Compose và Room"
Outbox: R1 / account=A / note=N01 / state=PENDING
Network: OFFLINE
```

26. Khi D1–D5 unavailable, **không** xóa nội dung note hoặc draft.
27. User chọn “Lưu ghi chú bằng chữ” → transaction cập nhật note và outbox theo contract; không phụ thuộc NFC/Play.
28. WorkManager chờ network constraints rồi sync R1 với token đúng account.
29. Mất ACK có thể dẫn đến retry; giải thích cách stable operation ID/idempotency ngăn tác động trùng.
30. Khi user logout A/login B trong lúc feature callback về muộn, không ghi vào note B và không dùng token B cho operation A.

### 24.7. Phần E — bộ test và bằng chứng

31. JUnit `CapabilityPresentationTest`: missing NFC -> manual; disabled BLE -> Settings; missing permission -> request.
32. JUnit `CapabilityRefreshTest`: giả NFC Disabled rồi Ready, ViewModel refresh đúng.
33. Compose UI test: `ON_RESUME` refresh status nhưng **không** tự bật Settings/permission prompt.
34. Instrumentation D1: thiết bị không NFC, no crash, có fallback.
35. Instrumentation D2: Bluetooth disabled, không tự bật nếu user chưa đồng ý.
36. Instrumentation D3: camera busy, dọn use case/callback.
37. Device/API test D4: AOSP/no GMS, note text và các framework APIs không bị chặn.
38. Security test D5: không unlock khi biometric unavailable.
39. Offline test: Room/outbox vẫn bền qua app process death.
40. UX test: TalkBack có thể đọc lý do unavailable và lựa chọn thay thế.

Ghi kết quả:

| Test | Expected | Actual |
| --- | --- | --- |
| D1 no NFC | MissingHardware + manual | PASS/FAIL/NOT_RUN |
| D2 BLE disabled | Disabled + Settings/manual | PASS/FAIL/NOT_RUN |
| D3 camera busy | Failed/Retry, no data loss | PASS/FAIL/NOT_RUN |
| D4 no GMS | Fallback, Room works | PASS/FAIL/NOT_RUN |
| D5 no biometric enrollment | No unlock, reauth path | PASS/FAIL/NOT_RUN |
| Missing permissions | Không launch hardware API trái quyền | PASS/FAIL/NOT_RUN |
| ON_RESUME refresh | Phản ánh status mới | PASS/FAIL/NOT_RUN |
| Core text note | Lưu được dù 5 optional features unavailable | PASS/FAIL/NOT_RUN |
| Process death | Draft/outbox theo persistence policy | PASS/FAIL/NOT_RUN |
| Account switch | Không lộ/ghi nhầm data giữa account | PASS/FAIL/NOT_RUN |

**Không điền PASS khi chưa chạy**. Nếu chưa có máy BLE/NFC thật, ghi `NOT_RUN` và đề xuất device lab; vẫn có thể test `FakeDeviceCapabilityProbe` trên JVM.

### 24.8. Rubric tự chấm

| Tiêu chí | Trọng số | Yêu cầu đạt |
| --- | ---: | --- |
| Tách core/optional và Manifest filtering | 15% | `required=false` khi phù hợp |
| Khảo sát capability chính xác | 20% | Đủ hardware/permission/state/service, không Boolean duy nhất |
| Kotlin/Android integration | 20% | NFC, BLE, camera, biometric, GMS, location có null/error guards |
| Compose/ViewModel UX | 15% | Hiển thị nguyên nhân, user action, refresh đúng |
| Fallback và persistence | 15% | Note Room/WorkManager không bị phụ thuộc ngoại vi |
| Unit/device tests | 10% | Cover 5 ca D1–D5 và check/use race |
| Accessibility/privacy | 5% | Nhãn rõ, không log dữ liệu riêng tư |
| **Tổng** | **100%** | Bài tự chứa, có chứng cứ khả kiểm |

### 24.9. Tự đối chiếu D1–D5

**D1 — Không NFC:** `checkNfc` trả `Unavailable(MISSING_HARDWARE, USE_MANUAL_ALTERNATIVE)`. Gợi ý bật NFC trong Settings là **sai**, vì không có adapter.

**D2 — BLE đang tắt:** `checkBleScan` trả `Unavailable(DISABLED_BY_USER, OPEN_SETTINGS)` sau khi đã xác minh quyền cần thiết. Có Bluetooth chip nhưng radio OFF không phải missing hardware.

**D3 — Camera busy:** Preflight có thể trả `Ready`, nhưng **operation** thất bại khi bind. Phải catch callback/error, release CameraX, hiển thị Retry/Photo Picker; không đánh dấu “Không có camera” và không xóa draft.

**D4 — GMS missing:** `checkGooglePlayServices` trả `Unavailable(SERVICE_MISSING, USE_MANUAL_ALTERNATIVE)`. NFC/Camera/Room còn chạy vì không phụ thuộc Play; location có thể dùng Android `LocationManager` khi có permission/settings phù hợp.

**D5 — Biometric none enrolled:** `checkBiometricUnlock` trả `Unavailable(NOT_ENROLLED, ENROLL_OR_LOGIN)`. Đây không phải `MISSING_HARDWARE`; chỉ mở note sau một luồng xác thực hợp lệ được người dùng chọn và sản phẩm hỗ trợ.

**Network offline:** Không biến toàn bộ app thành unavailable. Lưu A/N01 local và để `R1` pending trong Room; WorkManager retry khi constraints cho phép. Không tuyên bố backend đã ACK chỉ vì lưu local thành công.

### 24.10. Sản phẩm đầu ra thực hành

Một bài nộp hoàn chỉnh nên gồm:
- **1 bảng capability inventory** (feature → hardware/service/permission → fallback).
- **1 Manifest trích đoạn** cho phần cứng tùy chọn.
- **1 interface + fake probe** có thể unit test.
- **1 adapter Android thật** cho ít nhất NFC/BLE/GMS.
- **1 màn Compose** thể hiện trạng thái và hành động user.
- **1 cơ chế xử lý check/use race**, timeout và cleanup.
- **1 test matrix** với PASS/FAIL/NOT_RUN, không tự suy từ dữ kiện sang “test đã chạy”.
- **1 giải thích** vì sao Room outbox và WorkManager không phụ thuộc vào các tính năng phụ.
- **1 phương án bảo vệ account/session** khi callback bất đồng bộ trả muộn.

## 25. Câu hỏi tự kiểm tra

**1. Vì sao không nên giả định mọi thiết bị Android có cùng hardware?**  
Vì điện thoại, tablet, ChromeOS, emulator và thiết bị OEM khác nhau về NFC/BLE/camera/sensor, dịch vụ OS và Google APIs.

**2. `hasSystemFeature()==true` có chứng minh API luôn thành công không?**  
Không. Nó chỉ báo feature có mặt, không bảo đảm permission, trạng thái bật hay phần cứng đang rảnh.

**3. `android:required="false"` có tác dụng gì?**  
Khai feature là tùy chọn để tránh lọc thiết bị không có hardware nếu app vẫn hoạt động được.

**4. Có cần kiểm tra merged Manifest không?**  
Có. Dependency và quyền có thể kéo theo feature declarations/Google Play filtering ngoài dự kiến.

**5. Nếu NfcAdapter null, nên làm gì?**  
Báo thiếu NFC và cho nhập mã tay; không mở NFC Settings như thể thiết bị có chip.

**6. Nếu NFC adapter non-null nhưng `isEnabled=false`?**  
Báo NFC đang tắt, đề xuất user mở Settings theo lựa chọn và recheck khi quay lại.

**7. Với BLE, cần bao nhiêu tầng check?**  
Ít nhất feature/adapter, quyền, radio state, scanner, rồi kết quả scan/kết nối; không gộp tất cả thành một Boolean.

**8. Android 12+ dùng quyền gì cho BLE scan/connect?**  
Theo API/target, `BLUETOOTH_SCAN` và `BLUETOOTH_CONNECT`; use case/OS cũ có yêu cầu khác.

**9. Vì sao `BluetoothAdapter.getDefaultAdapter()` không nên là mặc định mới?**  
API này đã deprecated từ Android 12; ưu tiên `BluetoothManager.adapter`.

**10. BLE scan không tìm thấy thiết bị có nghĩa máy không hỗ trợ BLE không?**  
Không. Có thể thiết bị ngoại vi xa, tắt, hết pin, bị lọc, permission hoặc timeout.

**11. SensorManager.getDefaultSensor trả null nghĩa gì?**  
Không có sensor phù hợp hoặc không truy cập được theo contract; cần fallback và có thể kiểm tra permission.

**12. Một tablet có camera trước có chắc quét mã bằng back camera được không?**  
Không. Kiểm tra lens/selector thực tế, cho camera trước/Photo Picker/nhập mã khi phù hợp.

**13. Camera permission được grant có bảo đảm bind CameraX thành công không?**  
Không. Camera có thể busy, bị tắt global hoặc có lỗi lifecycle.

**14. Không có Google Play Store có chắc không có Google Play services không?**  
Không nên suy luận chỉ bằng Store; kiểm tra API availability thật trên thiết bị.

**15. Play services có trên mọi máy Android không?**  
Không. AOSP và nhiều thiết bị không có GMS.

**16. `GoogleApiAvailability.SUCCESS` chứng minh gì?**  
Play services cài/enable/version đủ cho client check; chưa chứng minh API cụ thể, permission, network hay backend OK.

**17. Cách check một Google API cụ thể?**  
Dùng API check phù hợp như `GoogleApiAvailability.checkApiAvailability(client)` rồi xử lý Task/error.

**18. Nếu GMS missing, có nên chặn toàn bộ Room notes?**  
Không nếu core notes không phụ thuộc GMS. Cho framework/provider alternative hoặc nhập tay.

**19. LocationManager và FusedLocationProviderClient khác gì?**  
`LocationManager` là framework API; fused client của Google phụ thuộc Google Play services.

**20. Có Location permission nhưng Location toggle OFF thì sao?**  
Hướng dẫn bật nếu user muốn hoặc cho nhập địa điểm; không coi grant đồng nghĩa có fix.

**21. `BiometricManager.canAuthenticate` có xác thực người dùng không?**  
Không; chỉ kiểm readiness. Cần `BiometricPrompt.authenticate` và success callback thật.

**22. `BIOMETRIC_ERROR_NONE_ENROLLED` có giống `NO_HARDWARE` không?**  
Không. Chưa enroll là trạng thái cấu hình, còn thiếu hardware/cơ chế tương thích là một điều khác.

**23. `BIOMETRIC_STRONG | DEVICE_CREDENTIAL` Ready có nghĩa có sensor vân tay không?**  
Không. Có thể chỉ có device credential phù hợp.

**24. Khi biometric không sẵn, có được bỏ qua kiểm tra để mở note nhạy cảm không?**  
Không. Dùng fallback xác thực được phép như device credential/reauth.

**25. Capability Ready có đồng nghĩa scan đã tìm được tag?**  
Không. Kết quả thao tác chỉ biết sau callback thành công và dữ liệu hợp lệ.

**26. TOCTOU là gì trong BLE?**  
Trạng thái đổi giữa lúc check Ready và lúc dùng API, ví dụ user tắt Bluetooth trước `startScan`.

**27. Vì sao phải catch SecurityException dù đã check permission?**  
Permission/policy có thể đổi hoặc API khác yêu cầu quyền bổ sung giữa check và use.

**28. Có nên retry vô hạn khi thiếu NFC chip không?**  
Không. Thiếu hardware không cải thiện bằng lặp request.

**29. Thời điểm nên refresh capability?**  
Khi user mở feature, khi quay từ Settings/ON_RESUME và từ các sự kiện trạng thái có contract; không polling 100ms.

**30. Vì sao không request permission trong Compose body?**  
Recomposition có thể lặp lại; chỉ request từ hành động user với lifecycle hợp lệ.

**31. Tại sao không để ViewModel giữ trực tiếp Activity/NfcAdapter callback?**  
Dễ leak lifecycle, khó fake test và trộn UI với Android device resources.

**32. Đối với camera không có, fallback nào phù hợp?**  
Photo Picker chọn ảnh chứa mã hoặc nhập mã thủ công, tùy sản phẩm.

**33. Backend offline có nghĩa NFC hardware missing không?**  
Không. Đó là lỗi dịch vụ/network, cần Room offline/outbox retry.

**34. Có validated network có chắc API backend đang sống không?**  
Không. Backend vẫn có thể 401/403/503/timeout.

**35. Khi user cancel scan, có tạo outbox operation không?**  
Không nếu chưa có dữ liệu hợp lệ user muốn lưu.

**36. Nếu scan BLE trả về sau khi user chuyển A sang B, xử lý sao?**  
Bỏ kết quả stale hoặc xác minh owner/session trước commit; không ghi vào B sai.

**37. WorkManager có cần Play services cho việc sync HTTP mặc định không?**  
Không phải lúc nào; AndroidX WorkManager dùng platform scheduling phù hợp, không nên gate sync text chỉ vì GMS thiếu.

**38. Vì sao không log tag UID, MAC, tọa độ trong capability diagnostics?**  
Vì có thể là dữ liệu nhạy cảm/định danh; metadata lý do đã đủ phục vụ nhiều ca.

**39. Unit test fake probe có chứng minh máy thật thiếu GMS không?**  
Không. Nó chỉ kiểm logic; instrumentation/device test mới xác thực tình trạng thật.

**40. Mục tiêu cuối cùng của graceful degradation là gì?**  
Cho người dùng hoàn thành việc chính và hiểu tùy chọn khôi phục, dù thiết bị hoặc dịch vụ phụ không sẵn có, không làm mất dữ liệu.

## 26. Tài liệu tham khảo chính thức

### Android Developers — phần cứng, manifest và quyền

- [`<uses-feature>` trong Manifest](https://developer.android.com/guide/topics/manifest/uses-feature-element) — `android:required`, permission-implied features và lọc thiết bị trên Google Play.
- [Khai báo quyền trong Manifest](https://developer.android.com/training/permissions/declaring) — khai báo tính năng tùy chọn và `hasSystemFeature`.
- [PackageManager API](https://developer.android.com/reference/android/content/pm/PackageManager) — `hasSystemFeature` và các `FEATURE_*`.
- [Request runtime permissions](https://developer.android.com/training/permissions/requesting) — xin đúng ngữ cảnh, rationale, Denied và quyền thay đổi.
- [NfcAdapter API](https://developer.android.com/reference/android/nfc/NfcAdapter) — `getDefaultAdapter` null, `isEnabled` và NFC Settings.
- [Bluetooth permissions](https://developer.android.com/develop/connectivity/bluetooth/bt-permissions) — Android 12+ Nearby Devices, permission legacy, location scan constraints.
- [BluetoothAdapter API](https://developer.android.com/reference/android/bluetooth/BluetoothAdapter) — adapter, `isEnabled` và API deprecated.
- [Find BLE devices](https://developer.android.com/develop/connectivity/bluetooth/ble/find-ble-devices) — scan callback, timeouts và stopScan.
- [Sensors overview](https://developer.android.com/develop/sensors-and-location/sensors/sensors_overview) — kiểm tra sensor availability và capabilities.
- [SensorManager API](https://developer.android.com/reference/android/hardware/SensorManager) — `getDefaultSensor` và sensor listeners.
- [CameraX configuration](https://developer.android.com/media/camera/camerax/configuration) — lựa chọn camera và kiểm tra lens capabilities.
- [Android Photo Picker](https://developer.android.com/training/data-storage/shared/photo-picker) — chọn ảnh bằng giao diện hệ thống, tránh quyền đọc toàn bộ gallery.
- [Location permissions](https://developer.android.com/develop/sensors-and-location/location/permissions) — coarse/fine và foreground/background.
- [LocationManager API](https://developer.android.com/reference/android/location/LocationManager) — `isLocationEnabled`, provider và location callbacks.

### Google Play services và sinh trắc học

- [Kiểm tra Play services availability](https://developers.google.com/android/guides/setup) — kiểm tra thiết bị có dịch vụ phù hợp hay không.
- [Google API Client — checkApiAvailability](https://developers.google.com/android/guides/api-client) — kiểm tra API cụ thể trước khi enable feature.
- [GoogleApiAvailability API](https://developers.google.com/android/reference/com/google/android/gms/common/GoogleApiAvailability) — `isGooglePlayServicesAvailable`, error resolution, trạng thái cài đặt/cập nhật.
- [BiometricManager AndroidX](https://developer.android.com/reference/androidx/biometric/BiometricManager) — `canAuthenticate` và phân biệt lỗi hardware/enrollment.
- [Biometric authentication](https://developer.android.com/identity/sign-in/biometric-auth) — `BiometricPrompt`, device credential và authentication flow.

### Kiến trúc, kiểm thử và vận hành

- [UI layer architecture](https://developer.android.com/topic/architecture/ui-layer) — ViewModel/StateFlow và event xử lý UI.
- [Lifecycle in Compose](https://developer.android.com/topic/libraries/architecture/lifecycle) — lifecycle-aware state, `ON_RESUME` và resource cleanup.
- [Offline-first data layer](https://developer.android.com/topic/architecture/data-layer/offline-first) — Room là nguồn dữ liệu cục bộ, queued writes và fallback offline.
- [WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager) — tác vụ bền vững, constraints và retry.
- [Android instrumentation tests](https://developer.android.com/training/testing/instrumented-tests) — test trên thiết bị/emulator.
- [Google Play Data safety form](https://support.google.com/googleplay/android-developer/answer/10787469) — khai báo xử lý dữ liệu và SDK theo hành vi thực.
- [Android privacy/security best practices](https://developer.android.com/privacy-and-security/security-best-practices) — quyền tối thiểu và data protection.

**Điều cần ghi nhớ:** **Khả dụng là một trạng thái nhiều tầng, có thể thay đổi, không phải một Boolean cố định.** Hãy kiểm tra **phiên bản API → phần cứng → quyền → trạng thái thiết bị → dịch vụ phụ thuộc → kết quả thao tác**, rồi trả một `Capability` đủ rõ để UI chọn “Bật”, “Cấp quyền”, “Cài đặt/Cập nhật”, “Thử lại” hoặc **“Nhập thủ công”**. `hasSystemFeature`, `GoogleApiAvailability.SUCCESS` hay `BiometricManager.canAuthenticate()==SUCCESS` **không tự chứng minh thao tác đã thành công**. Với ứng dụng ghi chú Android, NFC/BLE/camera/biometric/location là các tùy chọn; khi chúng không dùng được, **người dùng vẫn phải đọc/sửa/lưu Room notes và đồng bộ outbox qua WorkManager khi điều kiện cho phép**, không crash, không rò dữ liệu và không bị ép sử dụng dịch vụ không có trên thiết bị.





