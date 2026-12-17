# Mô hình hóa quét, kết nối và mất kết nối Bluetooth

Một ứng dụng sổ tay Android cho phép người dùng **tìm một thiết bị Bluetooth Low Energy (BLE)** gần đó, kết nối để lấy một đoạn dữ liệu nhỏ, lưu đoạn dữ liệu thành ghi chú trong **Room**, rồi kết thúc kết nối. Người dùng có thể nhấn **Quét**, chọn thiết bị, nhìn thấy **Đang kết nối**, **Đang tìm dịch vụ**, **Đã sẵn sàng**, hoặc **Mất kết nối**. Trong lúc đó Bluetooth có thể bị tắt, quyền có thể bị thu hồi, thiết bị rời vùng phủ sóng, tiến trình app bị kết thúc hoặc callback cũ có thể đến muộn sau khi người dùng đã chọn thiết bị khác.

Không thể mô tả luồng này chính xác bằng một boolean `isConnected`. **Quét** và **kết nối** là hai vòng đời khác nhau, GATT kết nối được chưa có nghĩa dữ liệu ứng dụng đã đọc được, còn “mất kết nối” khác với “người dùng chủ động ngắt”.

Bài thuộc chương **Tích hợp mở rộng** của lộ trình **ANDROID_APPLICATION_DEVELOPMENT**: phát triển ứng dụng Android với Kotlin và Jetpack Compose, tổ chức trạng thái bằng ViewModel và Flow, lưu bền vững trong Room, đồng bộ ngoại tuyến và thực hiện tác vụ nền bằng WorkManager, kiểm thử trên thiết bị, đo hiệu năng và phát hành Google Play. Bài tập trung vào **mô hình hóa vòng đời Bluetooth**, không cố xây giao thức trao đổi mọi loại thiết bị.

> **Phạm vi ví dụ:** Điện thoại Android là **BLE central/GATT client**; phụ kiện quảng bá một service UUID do ứng dụng hỗ trợ. Người dùng chủ động quét và kết nối **một thiết bị tại một thời điểm**. Thiết bị có thể xuất một payload giả định `"Bản ghi thiết bị #17"`, app lưu vào Room khi nhận dữ liệu hợp lệ. Bluetooth Classic chỉ được so sánh để tránh dùng nhầm API. Tất cả tên, UUID, ID, thời gian và dữ liệu tình huống là **giả định học tập**; không phải kết quả đã chạy trên thiết bị thật.

## 1. Kết quả học tập

Sau bài học, bạn có thể:

1. Phân biệt Bluetooth Classic, BLE, advertising, scanning, GATT client/server, service và characteristic.
2. Giải thích vì sao tìm thấy thiết bị **không đồng nghĩa** đã kết nối hay đã xác thực thiết bị.
3. Xây state machine riêng cho **khả năng sử dụng Bluetooth**, **quét** và **kết nối GATT**.
4. Định nghĩa event, transition, side effect và quy tắc nhận callback bất đồng bộ.
5. Chọn các trạng thái `Idle`, `Scanning`, `Connecting`, `DiscoveringServices`, `Ready`, `Disconnecting`, `Disconnected`, `Failed` một cách nhất quán.
6. Phân biệt lỗi quét, hết thời gian quét, kết nối thất bại, disconnect tự nguyện và mất liên kết ngoài ý muốn.
7. Mô hình hóa Bluetooth tắt, permission denied/revoked và thiết bị không hỗ trợ BLE.
8. Khai báo/quản lý quyền Android 12+ `BLUETOOTH_SCAN`, `BLUETOOTH_CONNECT` và quyền vị trí theo phiên bản.
9. Chỉ sử dụng `neverForLocation` khi thật sự không suy ra vị trí và hiểu giới hạn beacon filtering.
10. Triển khai adapter quét qua `BluetoothLeScanner` với `ScanCallback`, bộ lọc và thời gian quét hữu hạn.
11. Nhận callback `BluetoothGattCallback`, phân biệt GATT connected với services discovered.
12. Giải phóng `BluetoothGatt` bằng `disconnect()`/`close()` khi phù hợp và chặn resource leak.
13. Dùng connection attempt ID/generation để loại bỏ callback muộn từ một kết nối cũ.
14. Thiết kế retry có điều kiện, giới hạn số lần và backoff; không quét/kết nối vô tận.
15. Phân biệt yêu cầu người dùng **kết nối trực tiếp** và `autoConnect` theo API/hợp đồng.
16. Quản lý danh sách thiết bị tìm thấy, RSSI và địa chỉ thay đổi mà không xem MAC là danh tính bền vững tuyệt đối.
17. Dùng `StateFlow`/ViewModel và Jetpack Compose để hiển thị trạng thái nhất quán.
18. Giải thích khi nào `CompanionDeviceManager`, foreground service `connectedDevice` hoặc WorkManager phù hợp.
19. Đưa dữ liệu nhận được vào Room theo phiên/account; giữ đường BLE riêng với đồng bộ cloud.
20. Viết test reducer thuần Kotlin, fake scanner/GATT, ma trận timeout/disconnect/reconnect.
21. Xác định ranh giới bảo mật và quyền riêng tư với địa chỉ thiết bị, payload và pairing/bonding.
22. Lập kịch bản nghiệm thu trên thiết bị thật, phân biệt giả lập với bằng chứng Bluetooth thực.

## 2. Tình huống: lấy một dòng thông tin từ phụ kiện

Người dùng muốn lưu dữ liệu từ một phụ kiện vào ghi chú, ví dụ thiết bị có service BLE do sản phẩm định nghĩa. Dữ liệu mô phỏng:

| Trường | Giá trị giả định | Ý nghĩa |
| --- | --- | --- |
| Account app | `user-a` | Chủ sở hữu ghi chú trong Room. |
| Service UUID | `12345678-1234-5678-1234-56789abcdef0` | UUID ví dụ, **không phải chuẩn chung của thiết bị thật**. |
| Characteristic UUID | `12345678-1234-5678-1234-56789abcdef1` | Điểm nhận payload ví dụ. |
| Payload | `Bản ghi thiết bị #17` | Nội dung UTF-8 nhỏ đã được thiết bị phát theo hợp đồng. |
| Scan window | **10 giây** | Khoảng quét hữu hạn dùng trong bài, không phải SLA platform. |
| Connect timeout | **15 giây** | Timeout nghiệp vụ; thay đổi khi đo thiết bị thật. |
| Max retry | **3 lần** | Giới hạn minh họa nếu người dùng đồng ý reconnect. |
| Nơi lưu | Room `notes`, `pendingSync=true` | Ghi cục bộ trước; sync server sau bằng WorkManager. |
| Số kết nối chủ động | **1** | Giữ mô hình trạng thái đơn giản. |

Đường đi thành công:

```text
Chưa bắt đầu
 → Người dùng chấp thuận Nearby devices
 → Bluetooth đang bật
 → Quét BLE trong tối đa 10 giây
 → Tìm thấy phụ kiện quảng bá UUID mong đợi
 → Người dùng chọn thiết bị
 → Dừng quét
 → Bắt đầu kết nối GATT
 → Callback xác nhận connected
 → Khám phá GATT services/characteristics
 → Kiểm tra service và characteristic mong đợi
 → Ready
 → Nhận payload hợp lệ
 → Room commit ghi chú với owner user-a
 → WorkManager đồng bộ khi điều kiện thích hợp
 → Người dùng ngắt, GATT đóng
```

Đường đi có lỗi có thể kết thúc sớm ở **permission**, **Bluetooth radio**, **scan**, **GATT connect**, **service discovery**, **read**, **disconnect**. Không gộp tất cả thành “Bluetooth không hoạt động”.

## 3. Bluetooth Classic khác Bluetooth LE

| Khía cạnh | Classic (BR/EDR) | Bluetooth Low Energy (BLE) |
| --- | --- | --- |
| Thiết bị ví dụ | Một số loa, tai nghe, thiết bị truyền dữ liệu qua RFCOMM. | Cảm biến, phụ kiện tiết kiệm năng lượng, beacon, thiết bị truyền dữ liệu nhỏ. |
| Cơ chế tìm thiết bị | `BluetoothAdapter.startDiscovery()`, discovery receivers. | `BluetoothLeScanner.startScan()`, advertising/ScanCallback. |
| Kết nối ví dụ | `BluetoothSocket`/RFCOMM theo profile và đặc tính thiết bị. | `BluetoothDevice.connectGatt()` đến GATT server của peripheral. |
| Đọc/ghi | Stream hoặc APIs theo profile. | GATT services, characteristics, descriptors. |
| Pairing/bonding | Có thể yêu cầu theo profile. | Có thể yêu cầu tùy characteristic/security; **không phải mọi kết nối BLE đều cần bond**. |
| Mô hình | Discovery → socket/profile → stream → disconnect. | Scan → GATT connect → discover services → GATT operations → disconnect/close. |

**Bài dùng BLE.** Không lấy `BluetoothAdapter.startDiscovery` rồi xử lý kết quả như `ScanResult`; đó là hai API khác nhau. Không thấy kết quả trong BLE scan **chưa chứng minh** thiết bị Classic vắng mặt: có thể nó không quảng bá BLE.

### 3.1. Central và peripheral

Trong ví dụ, **điện thoại** quét và chủ động kết nối (central), **phụ kiện** phát advertising và có GATT server (peripheral). Android cũng có API làm advertiser/peripheral, nhưng đó là một vai trò khác; app chỉ quét và connect không cần `BLUETOOTH_ADVERTISE`.

### 3.2. GATT services và characteristics

Một peripheral GATT có thể chứa nhiều service (nhận diện bằng UUID), mỗi service có characteristics để read/write/notify. **Kết nối BLE chỉ tạo đường truyền**; app chỉ có thể xử lý nghiệp vụ khi đã khám phá được service/characteristic và quyền truy cập phù hợp.

Ví dụ: service của phụ kiện có characteristic `DATA` để đọc payload. Nếu GATT connection thành công nhưng service UUID không xuất hiện, state của app nên là **không tương thích dịch vụ**, không phải `Ready`.

## 4. Kiến trúc ứng dụng: dữ liệu, trạng thái và tác dụng phụ

```mermaid
flowchart TD
    UI["Jetpack Compose UI"] -->|"User actions"| VM["BluetoothViewModel"]
    VM -->|"Commands"| CO["BleCoordinator / state machine"]
    CO -->|"Effects"| GW["BleGateway"]
    GW --> SCAN["BluetoothLeScanner"]
    GW --> GATT["BluetoothGatt"]
    SCAN -->|"ScanCallback events"| CO
    GATT -->|"GattCallback events"| CO
    CO -->|"StateFlow"| VM
    VM -->|"StateFlow"| UI
    CO -->|"Validated payload"| REPO["NotesRepository"]
    REPO --> DB[("Room local notes")]
    DB --> WK["WorkManager: sync cloud later"]
```

Phân trách nhiệm:

- **UI/Compose:** hiển thị danh sách thiết bị, trạng thái, lỗi và nút được phép; không gọi trực tiếp `connectGatt` trong composable.
- **ViewModel:** gửi ý định người dùng, thu `StateFlow`, quản lý permission launcher/event UI.
- **State machine/reducer:** quyết định event nào hợp lệ ở state hiện tại và cần effect gì; có thể unit test mà không cần Bluetooth radio.
- **Gateway:** chuyển effects thành lời gọi Android Bluetooth APIs, chuyển callback thành events.
- **Repository/Room:** lưu ghi chú **sau khi nhận payload hợp lệ**; không lưu trực tiếp từ `ScanCallback`.
- **WorkManager:** đồng bộ ghi chú đã lưu với server theo auth/offline policy, **không được coi là bộ giữ kết nối BLE liên tục mặc định**.

### 4.1. Vì sao không giữ BluetoothGatt trong Composable?

Compose có thể recompose nhiều lần khi state thay đổi. Nếu `connectGatt` nằm trực tiếp trong body composable, app có thể mở nhiều kết nối hoặc không đóng đúng GATT cũ. Connection owner nên là một đối tượng với vòng đời rõ, còn composable chỉ quan sát state.

### 4.2. Tại sao không gọi Room từ mọi callback?

`BluetoothGattCallback` có thể xảy ra trên thread khác UI và có callback đến muộn. Hãy định tuyến event vào coordinator, kiểm tra **đúng phiên kết nối + quyền + payload**, sau đó gọi repository theo suspend/transaction thích hợp. Không block callback bằng network hoặc Room I/O dài.

## 5. Một boolean không đủ để mô hình hóa BLE

Anti-pattern:

```kotlin
var isConnected: Boolean = false
var isScanning: Boolean = false
```

Hai biến này không thể biểu diễn đầy đủ:

- Scanner vừa bắt đầu nhưng chưa có dữ liệu.
- Đã tìm thấy peer nhưng chưa kết nối.
- Đang kết nối GATT.
- GATT connected nhưng service chưa khám phá xong.
- Đã kết nối nhưng không tương thích service.
- User chủ động yêu cầu disconnect nhưng callback chưa đến.
- Radio tắt khiến kết nối mất.
- BLE permission bị thu hồi lúc đang quét.
- Callback connected của attempt cũ tới sau attempt mới.
- Dữ liệu đã lưu Room nhưng link Bluetooth đã mất.

Cần **state machine + event** chứ không chỉ vài flag tự sửa ở callback rải rác.

## 6. Ba chiều trạng thái độc lập

### 6.1. Khả năng dùng Bluetooth

```kotlin
sealed interface BleAvailability {
    data object Unsupported : BleAvailability
    data object PermissionNeeded : BleAvailability
    data object RadioOff : BleAvailability
    data object Ready : BleAvailability
}
```

`Ready` chỉ có nghĩa **radio + permission phù hợp đã sẵn sàng để bắt đầu thao tác**. Nó chưa nói phụ kiện nào đã kết nối.

### 6.2. Trạng thái quét

```kotlin
sealed interface ScanPhase {
    data object Idle : ScanPhase
    data class Scanning(
        val runId: Long
    ) : ScanPhase
    data object Finished : ScanPhase
    data class Failed(
        val reason: ScanFailure
    ) : ScanPhase
}

enum class ScanFailure {
    PERMISSION,
    RADIO_OFF,
    START_FAILED,
    PLATFORM_ERROR,
    TIMED_OUT
}
```

`Finished` là **đã kết thúc quét theo yêu cầu/hết khoảng thời gian**, không đồng nghĩa “đã tìm thấy thiết bị”. Danh sách kết quả thuộc state riêng.

### 6.3. Trạng thái đường GATT

```kotlin
sealed interface LinkPhase {
    data object Idle : LinkPhase

    data class Connecting(
        val peerKey: String,
        val attempt: Long
    ) : LinkPhase

    data class DiscoveringServices(
        val peerKey: String,
        val attempt: Long
    ) : LinkPhase

    data class Ready(
        val peerKey: String,
        val attempt: Long
    ) : LinkPhase

    data class Disconnecting(
        val peerKey: String,
        val attempt: Long
    ) : LinkPhase

    data class Disconnected(
        val peerKey: String?,
        val reason: DisconnectReason
    ) : LinkPhase

    data class Failed(
        val peerKey: String?,
        val reason: LinkFailure
    ) : LinkPhase
}

enum class DisconnectReason {
    USER_REQUEST,
    REMOTE_ENDED,
    OUT_OF_RANGE_OR_LINK_LOST,
    RADIO_OFF,
    PERMISSION_REVOKED,
    APP_SHUTDOWN
}

enum class LinkFailure {
    PERMISSION,
    RADIO_OFF,
    CONNECTION_TIMEOUT,
    CONNECTION_ERROR,
    DISCOVERY_ERROR,
    UNSUPPORTED_SERVICE,
    PROTOCOL_ERROR
}
```

Chỉ nên hiện “**Sẵn sàng đọc thiết bị**” khi `LinkPhase.Ready`, nghĩa là GATT connected, service discovery hoàn tất, service/characteristic cần thiết tồn tại và quyền thao tác đã được thẩm định.

### 6.4. Trạng thái tổng hợp cho màn hình

```kotlin
data class DiscoveredPeer(
    val key: String,
    val label: String,
    val rssi: Int,
    val lastSeenMillis: Long
)

data class BleScreenState(
    val availability: BleAvailability =
        BleAvailability.PermissionNeeded,
    val scan: ScanPhase = ScanPhase.Idle,
    val link: LinkPhase = LinkPhase.Idle,
    val peers: List<DiscoveredPeer> = emptyList(),
    val nextScanRunId: Long = 1,
    val nextConnectAttempt: Long = 1
)
```

**Hai số tăng đơn điệu** (`runId`, `attempt`) giúp bỏ qua callback đến muộn. Chúng là ID thao tác cục bộ trong phiên điều phối, **không** phải UUID thiết bị hoặc ID tài khoản. Nếu coordinator được tái tạo, cần cách phân vùng mới/không nhận callback cũ từ instance đã đóng; không dựa vào số 1 toàn cục khi nhiều coordinator cùng hoạt động.

## 7. Bảng chuyển trạng thái

### 7.1. Quét

| State hiện tại | Event | State tiếp theo | Effect |
| --- | --- | --- | --- |
| Idle/Finished/Failed, availability Ready | `StartScan` | Scanning(runId mới) | Bắt đầu `BluetoothLeScanner.startScan`, đặt scan timeout. |
| Scanning | `ScanResult` cùng runId | Scanning | Thêm/cập nhật peer sau deduplicate. |
| Scanning | `ScanTimeout` cùng runId | Finished | `stopScan`, hủy timeout. |
| Scanning | `StopScan` | Finished | `stopScan`, hủy timeout. |
| Scanning | `ScanFailed` | Failed(PLATFORM_ERROR) | Stop/cleanup scanner nếu còn hoạt động. |
| Bất kỳ | Permission bị thu hồi | Failed(PERMISSION) hoặc Idle theo policy | Stop scan, không cố quét lại âm thầm. |
| Bất kỳ | Radio tắt | Failed(RADIO_OFF) | Stop scan và đóng liên kết. |
| Không có hỗ trợ BLE | StartScan | Không đổi/Unsupported | Giải thích thiết bị không hỗ trợ. |

### 7.2. Kết nối GATT

| State hiện tại | Event | State tiếp theo | Effect |
| --- | --- | --- | --- |
| Idle/Disconnected/Failed | `Connect(peer)`, điều kiện hợp lệ | Connecting(attempt mới) | Stop scan; gọi `connectGatt`; đặt timeout. |
| Connecting cùng attempt | `GattConnected`, status=success | DiscoveringServices | Gọi `discoverServices`, đặt timeout discovery. |
| DiscoveringServices cùng attempt | `ServicesDiscovered` thành công, hợp service | Ready | Cho phép GATT read/subscribe được khai báo. |
| Connecting/Discovering | `GattFailed` hoặc timeout | Failed | Đóng GATT, hủy timeout; báo lý do. |
| Ready | `UserDisconnect` | Disconnecting | Gọi `BluetoothGatt.disconnect()`. |
| Disconnecting | `GattDisconnected` hoặc timeout cleanup | Disconnected(USER_REQUEST) | `close()`, hủy tài nguyên. |
| Ready/Connecting/Discovering | `GattDisconnected` tự phát | Disconnected(REMOTE_ENDED/LINK_LOST) | Close và thông báo; không retry vô hạn. |
| Bất kỳ có link | Radio off/permission revoked | Disconnected/Failed có lý do | Chặn thao tác mới, giải phóng an toàn. |
| Attempt mới đang dùng | Callback từ attempt cũ | Không đổi | Close object cũ; bỏ event stale. |

**Quy tắc:** `BluetoothProfile.STATE_CONNECTED` chưa phải `Ready`. GATT connect là bước vận chuyển; `discoverServices()` còn bất đồng bộ.

## 8. Sơ đồ state machine

```mermaid
stateDiagram-v2
    [*] --> Idle
    Idle --> Scanning: User StartScan / permission, radio OK
    Scanning --> ScanFinished: Stop / timeout
    Scanning --> ScanFailed: onScanFailed
    Scanning --> Connecting: Chọn peer, stopScan, connectGatt
    ScanFinished --> Connecting: Chọn peer từ kết quả còn hợp lệ
    Connecting --> Discovering: GATT_CONNECTED + GATT_SUCCESS
    Connecting --> Failed: status lỗi / timeout
    Discovering --> Ready: Services hợp lệ
    Discovering --> Failed: discovery fail / missing UUID
    Ready --> Disconnecting: User Disconnect
    Disconnecting --> Disconnected: GATT_DISCONNECTED / cleanup timeout
    Ready --> Disconnected: Mất liên kết ngoài ý muốn
    Disconnected --> Connecting: User reconnect
    Failed --> Scanning: Quét lại sau khi sửa điều kiện
```

**Sơ đồ đơn giản hóa** đường đi UI. Trạng thái availability/permission hoạt động song song và có quyền vô hiệu hóa scanning/link ở bất kỳ thời điểm nào; code thật cần xử lý hai chiều đó như bảng ở mục 7.

### 8.1. Không tự kết nối trong `onScanResult` nếu chưa có lý do

User cần thấy danh sách và chọn thiết bị, trừ khi chức năng có cơ chế ghép nối rõ với một thiết bị đã được ủy quyền. Advertising có thể bị giả mạo, trùng tên và thay địa chỉ; chỉ đọc tên “Sensor” rồi kết nối tự động là chưa đủ bảo đảm đúng thiết bị.

### 8.2. Không tạo vòng lặp scan → connect không có điểm dừng

Nếu không thấy thiết bị, quét kết thúc bằng `Finished` sau 10 giây. Người dùng có thể bấm thử lại. Khi link mất, hiện trạng thái mất liên kết và đề xuất retry có giới hạn, không bật high-power scan liên tục ở background.

## 9. Android permissions theo phiên bản

Bluetooth permission phụ thuộc **OS version, target SDK và hành động cụ thể**.

### 9.1. Khai báo manifest ví dụ cho BLE central

```xml
<manifest xmlns:android="http://schemas.android.com/apk/res/android">

    <uses-feature
        android:name="android.hardware.bluetooth_le"
        android:required="false" />

    <!-- Legacy permissions cho API 30 trở xuống. -->
    <uses-permission
        android:name="android.permission.BLUETOOTH"
        android:maxSdkVersion="30" />

    <uses-permission
        android:name="android.permission.BLUETOOTH_ADMIN"
        android:maxSdkVersion="30" />

    <!-- Quyền runtime Nearby devices trên Android 12+. -->
    <uses-permission
        android:name="android.permission.BLUETOOTH_SCAN"
        android:usesPermissionFlags="neverForLocation" />

    <uses-permission
        android:name="android.permission.BLUETOOTH_CONNECT" />

    <!-- Với scan trên Android 11 trở xuống. -->
    <uses-permission
        android:name="android.permission.ACCESS_FINE_LOCATION"
        android:maxSdkVersion="30" />

</manifest>
```

**Điều kiện rất quan trọng:** `neverForLocation` chỉ dùng nếu ứng dụng **có thể khẳng định mạnh rằng không sử dụng kết quả Bluetooth scan để suy ra vị trí vật lý**. Một số BLE beacon có thể **bị lọc** khi khai báo cờ này. Nếu sản phẩm dùng scan để suy ra vị trí, không áp dụng cấu hình trên nguyên xi; cần khai báo location permission đúng trường hợp.

`android:required="false"` cho phép app vẫn cài trên thiết bị không hỗ trợ BLE, rồi hiển thị state `Unsupported`; nếu BLE là tính năng cốt lõi không thể thiếu, product có thể chọn `required="true"`.

### 9.2. Bảng kiểm tra

| OS/target | Quét BLE | Kết nối BLE |
| --- | --- | --- |
| Android 6–11 (API 23–30) | Legacy Bluetooth permissions; runtime location theo OS/target, thường `ACCESS_FINE_LOCATION` với Android 10/11. | `BLUETOOTH` và yêu cầu API legacy phù hợp. |
| Android 12+ (API 31+), target 31+ | `BLUETOOTH_SCAN` runtime/Nearby devices; Location thêm nếu mục đích scan liên quan vị trí. | `BLUETOOTH_CONNECT` runtime/Nearby devices. |
| Thiết bị dùng CompanionDeviceManager (API 26+) | CDM có thể quét thay app cho association ban đầu, theo điều kiện quyền và location services của CDM. | Vẫn cần xử lý kết nối và quyền Bluetooth thực tế; association **không tự kết nối GATT**. |

Trên Android 10/11, nếu app **thực sự quét trong background**, có thể cần thêm `ACCESS_BACKGROUND_LOCATION` và tuân thủ chính sách background location. Bài **chỉ quét khi màn hình thao tác đang hoạt động**, không tự xin background location không cần thiết.

### 9.3. Request quyền khi người dùng bấm Quét

```kotlin
import android.Manifest
import android.os.Build

fun bleRuntimePermissionsForScan(): Array<String> =
    if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.S) {
        arrayOf(
            Manifest.permission.BLUETOOTH_SCAN,
            Manifest.permission.BLUETOOTH_CONNECT
        )
    } else {
        arrayOf(
            Manifest.permission.ACCESS_FINE_LOCATION
        )
    }
```

Trong ví dụ ta muốn quét **và** sau đó connect nên yêu cầu cả hai quyền trên API 31+. Một app chỉ quét nhưng không kết nối có thể không cần CONNECT cho tất cả thao tác; đọc tên thiết bị và một số properties có thể bị giới hạn bởi permission. Hãy yêu cầu quyền đúng lúc chức năng cần, không xin mọi quyền chỉ vì app có feature Bluetooth.

### 9.4. Compose permission launcher

```kotlin
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.runtime.Composable

@Composable
fun RequestBlePermissionButton(
    onGranted: () -> Unit,
    onDenied: () -> Unit
) {
    val launcher = rememberLauncherForActivityResult(
        ActivityResultContracts.RequestMultiplePermissions()
    ) { grants ->
        val requested =
            bleRuntimePermissionsForScan()

        if (requested.all { grants[it] == true }) {
            onGranted()
        } else {
            onDenied()
        }
    }

    androidx.compose.material3.Button(
        onClick = {
            launcher.launch(
                bleRuntimePermissionsForScan()
            )
        }
    ) {
        androidx.compose.material3.Text(
            "Cho phép tìm thiết bị"
        )
    }
}
```

**Giới hạn:** Mẫu này chỉ minh họa launcher. Trong app thật, cần **kiểm tra quyền đã được cấp trước khi mở dialog**, giải thích rationale và điều hướng Settings khi người dùng từ chối lâu dài theo UX. Không tự gọi launcher trong body composition. Đừng cho rằng callback granted hôm nay nghĩa permission không thể bị thu hồi ngày mai.

### 9.5. Bluetooth tắt không giống thiếu permission

- **PermissionNeeded:** User chưa cho phép Nearby devices/location tương ứng.
- **RadioOff:** Đã được quyền nhưng Bluetooth adapter bị tắt.
- **Unsupported:** Thiết bị không có BLE feature/adapter.
- **Ready:** Đủ điều kiện để bắt đầu request scan/connect.

Không tự ý bật Bluetooth bằng API cũ bị hạn chế cho target mới. Dùng luồng hỏi người dùng bật Bluetooth phù hợp (ví dụ `BluetoothAdapter.ACTION_REQUEST_ENABLE` với Activity Result API theo hỗ trợ nền tảng) và quan sát kết quả. User có thể từ chối; state vẫn RadioOff.

## 10. Quy trình scan BLE đúng phạm vi

`BluetoothLeScanner.startScan` phát kết quả bất đồng bộ qua `ScanCallback`. Không cần kết nối để nhận advertising. Tuy nhiên:

- Phải có quyền và Bluetooth đang bật.
- Scan có thể trả 0 thiết bị nếu phụ kiện không quảng bá.
- `rssi` đo tín hiệu tương đối, **không** phải khoảng cách mét đáng tin.
- Scan phải giới hạn thời gian để bảo vệ pin.
- Dedupe danh sách, không append một hàng mới cho mỗi advertising packet.
- Dừng scan khi user chọn connect hoặc khi màn hình scan không còn cần.
- `onScanFailed(errorCode)` cần hiện lỗi quét thay vì đợi spinner vô hạn.

### 10.1. Bộ lọc service UUID

Nếu phụ kiện phát service UUID trong advertising, dùng `ScanFilter` giúp giảm kết quả không liên quan.

```kotlin
import android.bluetooth.le.ScanFilter
import android.os.ParcelUuid
import java.util.UUID

val DemoServiceUuid: UUID =
    UUID.fromString(
        "12345678-1234-5678-1234-56789abcdef0"
    )

fun demoScanFilter(): ScanFilter =
    ScanFilter.Builder()
        .setServiceUuid(
            ParcelUuid(DemoServiceUuid)
        )
        .build()
```

**Giới hạn:** Một số thiết bị **không đưa service UUID vào advertising**, hoặc beacon bị lọc do `neverForLocation`. Khi filter không ra kết quả, đó chưa phải bằng chứng thiết bị không có service; cần đọc hợp đồng advertising của phụ kiện và thử phương án scan phù hợp chính sách/quyền.

### 10.2. Settings tiết kiệm pin

```kotlin
import android.bluetooth.le.ScanSettings

fun demoScanSettings(): ScanSettings =
    ScanSettings.Builder()
        .setScanMode(
            ScanSettings.SCAN_MODE_LOW_LATENCY
        )
        .build()
```

`LOW_LATENCY` chỉ phù hợp **cửa sổ quét ngắn khi người dùng đang trực tiếp tương tác**; không dùng vô hạn. Trong nhiều bối cảnh nền/không cần tìm nhanh, chọn scan mode tiết kiệm hơn theo hợp đồng app và giới hạn OS.

## 11. Adapter chuyển callback thành event

`ScanCallback` và `BluetoothGattCallback` là API callback-oriented. Để kiểm thử state machine, tách phần Android SDK khỏi phần quyết định.

```kotlin
interface BleEventSink {
    fun offer(event: BleEvent)
}

interface BleGateway {
    suspend fun startScan(runId: Long)
    suspend fun stopScan(runId: Long)
    suspend fun connect(peerKey: String, attempt: Long)
    suspend fun discoverServices(attempt: Long)
    suspend fun requestDisconnect(attempt: Long)
    suspend fun close(attempt: Long)
}
```

`BleEvent` sẽ được khai báo ở mục tiếp. Đây là **hợp đồng kiến trúc**, không phải SDK Android. Gateway chịu trách nhiệm:

1. Giữ map `peerKey → BluetoothDevice` của **phiên quét hiện tại**.
2. Lưu `ScanCallback` tương ứng `runId` để stop đúng callback.
3. Lưu `BluetoothGatt` hiện hành tương ứng `attempt`.
4. Kiểm tra permission và radio **ngay trước** gọi API thật.
5. Đưa event đã gắn generation về một hàng đợi/coroutine coordinator.
6. Cleanup scanner/GATT khi hết session hoặc permission bị thu hồi.

### 11.1. Vì sao `peerKey` không phải MAC cố định?

BLE có thể dùng **địa chỉ riêng tư thay đổi (Resolvable/Non-resolvable Private Address)**. Một chuỗi MAC từ quảng bá không nhất thiết là danh tính bền vững qua ngày/thiết bị. Trong bài dùng `peerKey` là ID **tạm thời trong phiên quét**, gắn một `BluetoothDevice` phù hợp. Nếu sản phẩm cần “thiết bị tin cậy lâu dài”, phải thiết kế association/identity được xác thực theo giao thức hoặc qua CDM/bonding, không chỉ lưu một MAC thu được từ scan.

### 11.2. Không đưa đối tượng platform vào ViewModel

`BluetoothDevice` và `BluetoothGatt` nên nằm ở gateway, không trong `SavedStateHandle` hoặc route navigation. UI chỉ cần `peerKey`, nhãn không nhạy cảm, RSSI và trạng thái. Sau process death phải khám phá/kết nối lại có kiểm soát, không serialize GATT.

## 12. Mô hình event bất đồng bộ

```kotlin
sealed interface BleEvent {
    data object StartScan : BleEvent
    data object StopScan : BleEvent

    data class ScanStarted(
        val runId: Long
    ) : BleEvent

    data class PeerSeen(
        val runId: Long,
        val peer: DiscoveredPeer
    ) : BleEvent

    data class ScanExpired(
        val runId: Long
    ) : BleEvent

    data class ScanError(
        val runId: Long,
        val reason: ScanFailure
    ) : BleEvent

    data class Connect(
        val peerKey: String
    ) : BleEvent

    data class GattConnected(
        val attempt: Long
    ) : BleEvent

    data class ServicesDiscovered(
        val attempt: Long,
        val expectedServiceAvailable: Boolean
    ) : BleEvent

    data class GattDisconnected(
        val attempt: Long,
        val intentional: Boolean
    ) : BleEvent

    data class GattError(
        val attempt: Long,
        val reason: LinkFailure
    ) : BleEvent

    data class ConnectExpired(
        val attempt: Long
    ) : BleEvent

    data object Disconnect : BleEvent
    data object BluetoothTurnedOff : BleEvent
    data object PermissionRevoked : BleEvent
}
```

**Quy tắc:** Mỗi callback GATT/scan phải mang đúng `attempt`/`runId` đã tạo adapter đó. Không phát event “Connected” chung chung không biết thuộc request nào; nếu A đang kết nối, user chọn B, callback muộn của A **không được** chuyển màn hình của B thành Ready.

## 13. Tách side effect khỏi reducer

Pure reducer nhận state + event rồi trả **state mới** và danh sách hiệu ứng cần thực hiện. Không gọi Bluetooth APIs trong reducer.

```kotlin
sealed interface BleEffect {
    data class StartScan(
        val runId: Long
    ) : BleEffect

    data class StopScan(
        val runId: Long
    ) : BleEffect

    data class Connect(
        val peerKey: String,
        val attempt: Long
    ) : BleEffect

    data class DiscoverServices(
        val attempt: Long
    ) : BleEffect

    data class Disconnect(
        val attempt: Long
    ) : BleEffect

    data class CloseGatt(
        val attempt: Long
    ) : BleEffect
}

data class BleTransition(
    val next: BleScreenState,
    val effects: List<BleEffect> = emptyList()
)
```

Tại runtime, coordinator chạy tuần tự `reduce(state, event)` trong một actor/loop. Sau khi cập nhật `StateFlow`, nó gửi effects tới gateway và quản lý timeout. Nếu effect lỗi, gateway phát `ScanError/GattError` đúng generation.

### 13.1. Không sửa UI state từ nhiều callback thread

`BluetoothGattCallback` có thể được gọi ngoài main thread. Nếu nhiều callback tự sửa `MutableStateFlow`, trạng thái có thể đảo ngược ngoài ý muốn. Dùng một event queue để serialize các quyết định; collector Compose chỉ đọc state đã nhất quán.

## 14. Reducer Kotlin: mô hình chuyển trạng thái cốt lõi

Hàm sau là **mô hình thuần Kotlin của luồng một kết nối**. Nó cố ý không chứa toàn bộ Android GATT API; các trạng thái khác nhau được phân biệt và những sự kiện cũ bị bỏ qua. Biến `availability` phải được cập nhật từ permission/radio watcher bên ngoài.

```kotlin
fun reduceBle(
    state: BleScreenState,
    event: BleEvent
): BleTransition {
    val scan = state.scan
    val link = state.link

    return when (event) {
        BleEvent.StartScan -> {
            if (state.availability != BleAvailability.Ready ||
                scan is ScanPhase.Scanning ||
                link is LinkPhase.Connecting ||
                link is LinkPhase.DiscoveringServices ||
                link is LinkPhase.Ready ||
                link is LinkPhase.Disconnecting
            ) {
                BleTransition(state)
            } else {
                val id = state.nextScanRunId
                BleTransition(
                    next = state.copy(
                        scan = ScanPhase.Scanning(id),
                        peers = emptyList(),
                        nextScanRunId = id + 1
                    ),
                    effects = listOf(
                        BleEffect.StartScan(id)
                    )
                )
            }
        }

        BleEvent.StopScan -> {
            if (scan is ScanPhase.Scanning) {
                BleTransition(
                    next = state.copy(
                        scan = ScanPhase.Finished
                    ),
                    effects = listOf(
                        BleEffect.StopScan(scan.runId)
                    )
                )
            } else BleTransition(state)
        }

        is BleEvent.ScanStarted ->
            // Gateway chỉ xác nhận; state đã Scanning.
            BleTransition(state)

        is BleEvent.PeerSeen -> {
            if (scan !is ScanPhase.Scanning ||
                scan.runId != event.runId
            ) {
                BleTransition(state)
            } else {
                val peers = (
                    state.peers.filterNot {
                        it.key == event.peer.key
                    } + event.peer
                ).sortedWith(
                    compareByDescending<DiscoveredPeer> {
                        it.rssi
                    }.thenBy { it.key }
                )
                BleTransition(
                    state.copy(peers = peers.take(25))
                )
            }
        }

        is BleEvent.ScanExpired -> {
            if (scan !is ScanPhase.Scanning ||
                scan.runId != event.runId
            ) BleTransition(state)
            else BleTransition(
                state.copy(scan = ScanPhase.Finished),
                listOf(BleEffect.StopScan(event.runId))
            )
        }

        is BleEvent.ScanError -> {
            if (scan !is ScanPhase.Scanning ||
                scan.runId != event.runId
            ) BleTransition(state)
            else BleTransition(
                next = state.copy(
                    scan = ScanPhase.Failed(event.reason)
                ),
                effects = listOf(
                    BleEffect.StopScan(event.runId)
                )
            )
        }

        is BleEvent.Connect -> {
            val canConnect =
                state.availability == BleAvailability.Ready &&
                state.peers.any { it.key == event.peerKey } &&
                link !is LinkPhase.Connecting &&
                link !is LinkPhase.DiscoveringServices &&
                link !is LinkPhase.Ready &&
                link !is LinkPhase.Disconnecting

            if (!canConnect) BleTransition(state)
            else {
                val attempt = state.nextConnectAttempt
                val stop = if (scan is ScanPhase.Scanning) {
                    listOf(BleEffect.StopScan(scan.runId))
                } else emptyList()

                BleTransition(
                    next = state.copy(
                        scan = ScanPhase.Finished,
                        link = LinkPhase.Connecting(
                            event.peerKey,
                            attempt
                        ),
                        nextConnectAttempt = attempt + 1
                    ),
                    effects = stop + BleEffect.Connect(
                        event.peerKey,
                        attempt
                    )
                )
            }
        }

        is BleEvent.GattConnected -> {
            if (link !is LinkPhase.Connecting ||
                link.attempt != event.attempt
            ) BleTransition(state)
            else BleTransition(
                next = state.copy(
                    link = LinkPhase.DiscoveringServices(
                        link.peerKey, link.attempt
                    )
                ),
                effects = listOf(
                    BleEffect.DiscoverServices(event.attempt)
                )
            )
        }

        is BleEvent.ServicesDiscovered -> {
            if (link !is LinkPhase.DiscoveringServices ||
                link.attempt != event.attempt
            ) BleTransition(state)
            else if (event.expectedServiceAvailable) {
                BleTransition(
                    state.copy(
                        link = LinkPhase.Ready(
                            link.peerKey, link.attempt
                        )
                    )
                )
            } else {
                BleTransition(
                    state.copy(
                        link = LinkPhase.Failed(
                            link.peerKey,
                            LinkFailure.UNSUPPORTED_SERVICE
                        )
                    ),
                    listOf(
                        BleEffect.CloseGatt(event.attempt)
                    )
                )
            }
        }

        is BleEvent.GattError -> {
            val activeAttempt = when (link) {
                is LinkPhase.Connecting -> link.attempt
                is LinkPhase.DiscoveringServices -> link.attempt
                is LinkPhase.Ready -> link.attempt
                is LinkPhase.Disconnecting -> link.attempt
                else -> null
            }
            if (activeAttempt != event.attempt) {
                BleTransition(state)
            } else {
                val peerKey = when (link) {
                    is LinkPhase.Connecting -> link.peerKey
                    is LinkPhase.DiscoveringServices -> link.peerKey
                    is LinkPhase.Ready -> link.peerKey
                    is LinkPhase.Disconnecting -> link.peerKey
                    else -> null
                }
                BleTransition(
                    state.copy(
                        link = LinkPhase.Failed(
                            peerKey, event.reason
                        )
                    ),
                    listOf(
                        BleEffect.CloseGatt(event.attempt)
                    )
                )
            }
        }

        is BleEvent.ConnectExpired -> {
            val active = when (link) {
                is LinkPhase.Connecting -> link.attempt
                is LinkPhase.DiscoveringServices -> link.attempt
                else -> null
            }
            if (active != event.attempt) BleTransition(state)
            else BleTransition(
                state.copy(
                    link = LinkPhase.Failed(
                        (if (link is LinkPhase.Connecting)
                            link.peerKey
                         else (link as LinkPhase.DiscoveringServices)
                            .peerKey),
                        LinkFailure.CONNECTION_TIMEOUT
                    )
                ),
                listOf(
                    BleEffect.CloseGatt(event.attempt)
                )
            )
        }

        BleEvent.Disconnect -> {
            if (link !is LinkPhase.Ready) {
                BleTransition(state)
            } else BleTransition(
                state.copy(
                    link = LinkPhase.Disconnecting(
                        link.peerKey, link.attempt
                    )
                ),
                listOf(
                    BleEffect.Disconnect(link.attempt)
                )
            )
        }

        is BleEvent.GattDisconnected -> {
            val active = when (link) {
                is LinkPhase.Connecting -> link.attempt
                is LinkPhase.DiscoveringServices -> link.attempt
                is LinkPhase.Ready -> link.attempt
                is LinkPhase.Disconnecting -> link.attempt
                else -> null
            }
            if (active != event.attempt) BleTransition(state)
            else {
                val key = when (link) {
                    is LinkPhase.Connecting -> link.peerKey
                    is LinkPhase.DiscoveringServices -> link.peerKey
                    is LinkPhase.Ready -> link.peerKey
                    is LinkPhase.Disconnecting -> link.peerKey
                    else -> null
                }
                val intentional = link is LinkPhase.Disconnecting
                BleTransition(
                    state.copy(
                        link = LinkPhase.Disconnected(
                            key,
                            if (intentional)
                                DisconnectReason.USER_REQUEST
                            else
                                DisconnectReason.OUT_OF_RANGE_OR_LINK_LOST
                        )
                    ),
                    listOf(
                        BleEffect.CloseGatt(event.attempt)
                    )
                )
            }
        }

        BleEvent.BluetoothTurnedOff,
        BleEvent.PermissionRevoked -> {
            val stopped = if (scan is ScanPhase.Scanning) {
                listOf(BleEffect.StopScan(scan.runId))
            } else emptyList()
            val active = when (link) {
                is LinkPhase.Connecting -> link.attempt
                is LinkPhase.DiscoveringServices -> link.attempt
                is LinkPhase.Ready -> link.attempt
                is LinkPhase.Disconnecting -> link.attempt
                else -> null
            }
            BleTransition(
                next = state.copy(
                    availability =
                        if (event == BleEvent.BluetoothTurnedOff)
                            BleAvailability.RadioOff
                        else
                            BleAvailability.PermissionNeeded,
                    scan = ScanPhase.Idle,
                    link = LinkPhase.Disconnected(
                        null,
                        if (event == BleEvent.BluetoothTurnedOff)
                            DisconnectReason.RADIO_OFF
                        else
                            DisconnectReason.PERMISSION_REVOKED
                    ),
                    peers = emptyList()
                ),
                effects = stopped +
                    listOfNotNull(
                        active?.let { BleEffect.CloseGatt(it) }
                    )
            )
        }
    }
}
```

### 14.1. Điều reducer đã làm được

- Không scan khi permission/radio chưa sẵn sàng.
- Chỉ connect tới peer trong danh sách phiên quét.
- Stop scan khi connect, không vừa high-power scan vừa connect kéo dài.
- Chỉ chuyển `Ready` khi services discovery xác nhận đúng service.
- Bỏ callback scan/GATT có `runId`/`attempt` không khớp.
- Phân biệt user disconnect với GATT tự mất liên kết bằng state `Disconnecting`.
- Đóng GATT theo effect khi thất bại/disconnected.
- Khi radio/permission mất, hủy trạng thái tương tác và yêu cầu cleanup.

### 14.2. Những điểm cần hoàn thiện ở production

Reducer đang dùng `ConnectExpired` cho cả timeout kết nối và khám phá dịch vụ để đơn giản hóa. App thật có thể tách `GattConnectTimeout` và `ServiceDiscoveryTimeout` để telemetry/chính sách retry chính xác. Cần thêm:

- `CloseGatt` phải được thiết kế **idempotent**, không close nhầm GATT attempt mới.
- Khi user ngắt **trong Connecting/Discovering**, nên hỗ trợ abort/cancel explicit; mẫu hiện chỉ nhận `Disconnect` khi Ready.
- `ScanStarted` có thể cần xác nhận thực tế của gateway, nếu `startScan` lỗi đồng bộ thì gateway phải phát ScanError.
- Khi `ServicesDiscovered` báo false, có thể nhận callback disconnected sau close; event cũ không được phá state mới.
- `GattDisconnected.intentional` là dữ kiện backend có thể bổ sung, nhưng reducer ưu tiên **state Disconnecting** thay vì tin hoàn toàn một boolean từ callback.
- Không suy ra `OUT_OF_RANGE` chỉ từ DISCONNECTED; đây là nhóm `OUT_OF_RANGE_OR_LINK_LOST` vì nguyên nhân thực có thể RF interference, peripheral shutdown, lỗi stack hoặc timeout.
- Nếu cho phép connect từ `Failed` khi GATT cleanup chưa xong, phải đảm bảo gateway đã đóng đối tượng trước khi nhận request mới.
- Nếu dùng hỗ trợ nhiều thiết bị song song, thiết kế actor/GATT theo mỗi peer riêng thay vì tái sử dụng reducer một-link này.

**Mẫu là mô hình sư phạm**, chưa phải BLE production engine. Không được bỏ qua `BluetoothGatt` callback threading, quyền và scheduling khi triển khai thực tế.


## 15. Adapter quét: `BluetoothLeScanner` và `ScanCallback`

Khi scanner hoạt động, callback thường trả về cùng một thiết bị nhiều lần do mỗi gói advertising mới. Gateway phải **dedupe trong một phiên quét**, đưa dữ liệu tối thiểu lên UI và giữ `BluetoothDevice` nội bộ cho thao tác kết nối.

### 15.1. Kiểm tra quyền tại thời điểm gọi Android API

```kotlin
import android.Manifest
import android.content.Context
import android.content.pm.PackageManager
import android.os.Build
import androidx.core.content.ContextCompat

fun hasBleScanPermission(context: Context): Boolean {
    val permission =
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.S) {
            Manifest.permission.BLUETOOTH_SCAN
        } else {
            Manifest.permission.ACCESS_FINE_LOCATION
        }
    return ContextCompat.checkSelfPermission(
        context, permission
    ) == PackageManager.PERMISSION_GRANTED
}

fun hasBleConnectPermission(context: Context): Boolean {
    if (Build.VERSION.SDK_INT <
        Build.VERSION_CODES.S
    ) {
        // Legacy BLUETOOTH là manifest normal permission.
        return true
    }
    return ContextCompat.checkSelfPermission(
        context,
        Manifest.permission.BLUETOOTH_CONNECT
    ) == PackageManager.PERMISSION_GRANTED
}
```

`hasBleConnectPermission()` trên API thấp giả định manifest đã khai báo quyền legacy; nếu app thiếu permission trong manifest, helper trả true **không chứng minh** API có thể sử dụng. Cả hai helper đều chưa kiểm tra radio on, location services ở những OS/thiết bị yêu cầu, app-ops hoặc thay đổi quyền giữa lúc gọi. Gateway phải kiểm tra và bắt `SecurityException` ở ranh giới platform.

### 15.2. Phần Android ScanCallback tối thiểu

```kotlin
import android.annotation.SuppressLint
import android.bluetooth.BluetoothAdapter
import android.bluetooth.BluetoothDevice
import android.bluetooth.le.ScanCallback
import android.bluetooth.le.ScanResult
import android.bluetooth.le.BluetoothLeScanner
import android.content.Context

class AndroidScanPort(
    private val context: Context,
    private val adapter: BluetoothAdapter,
    private val sink: BleEventSink
) {
    private var currentRunId: Long? = null
    private var currentCallback: ScanCallback? = null
    private val devicesByKey =
        mutableMapOf<String, BluetoothDevice>()

    fun resolveDevice(peerKey: String): BluetoothDevice? =
        devicesByKey[peerKey]

    @SuppressLint("MissingPermission")
    fun start(runId: Long) {
        if (!hasBleScanPermission(context)) {
            sink.offer(
                BleEvent.ScanError(
                    runId, ScanFailure.PERMISSION
                )
            )
            return
        }
        if (!adapter.isEnabled) {
            sink.offer(
                BleEvent.ScanError(
                    runId, ScanFailure.RADIO_OFF
                )
            )
            return
        }

        // Một active run duy nhất; coordinator đã stop run cũ.
        val scanner = adapter.bluetoothLeScanner
        if (scanner == null) {
            sink.offer(
                BleEvent.ScanError(
                    runId, ScanFailure.START_FAILED
                )
            )
            return
        }

        currentRunId = runId
        devicesByKey.clear()

        val callback = object : ScanCallback() {
            override fun onScanResult(
                callbackType: Int,
                result: ScanResult
            ) {
                if (currentRunId != runId) return
                try {
                    val device = result.device

                    // Chỉ dùng address nội bộ cho phiên này.
                    // Không log/persist địa chỉ như định danh bất biến.
                    val key = device.address

                    devicesByKey[key] = device
                    sink.offer(
                        BleEvent.PeerSeen(
                            runId = runId,
                            peer = DiscoveredPeer(
                                key = key,
                                label = "Thiết bị BLE",
                                rssi = result.rssi,
                                lastSeenMillis =
                                    android.os.SystemClock
                                        .elapsedRealtime()
                            )
                        )
                    )
                } catch (denied: SecurityException) {
                    sink.offer(
                        BleEvent.ScanError(
                            runId,
                            ScanFailure.PERMISSION
                        )
                    )
                }
            }

            override fun onScanFailed(errorCode: Int) {
                if (currentRunId == runId) {
                    sink.offer(
                        BleEvent.ScanError(
                            runId,
                            ScanFailure.PLATFORM_ERROR
                        )
                    )
                    // Đưa errorCode vào telemetry an toàn
                    // nếu cần, không log identifier riêng tư.
                }
            }
        }

        currentCallback = callback

        try {
            scanner.startScan(
                listOf(demoScanFilter()),
                demoScanSettings(),
                callback
            )
            sink.offer(BleEvent.ScanStarted(runId))
        } catch (denied: SecurityException) {
            sink.offer(
                BleEvent.ScanError(
                    runId, ScanFailure.PERMISSION
                )
            )
        } catch (error: RuntimeException) {
            sink.offer(
                BleEvent.ScanError(
                    runId, ScanFailure.START_FAILED
                )
            )
        }
    }

    @SuppressLint("MissingPermission")
    fun stop(runId: Long) {
        if (currentRunId != runId) return
        val callback = currentCallback
        currentRunId = null
        currentCallback = null

        if (callback != null) {
            try {
                adapter.bluetoothLeScanner
                    ?.stopScan(callback)
            } catch (ignored: SecurityException) {
                // Permission có thể vừa bị thu hồi.
            } catch (ignored: RuntimeException) {
                // Adapter có thể đã tắt; vẫn giải phóng state.
            }
        }
        // Giữ devicesByKey tới khi user chọn kết nối,
        // sau đó xóa khi session kết thúc.
    }
}
```

**Giới hạn của adapter mẫu:** Đây là bản đơn giản cho **một scan run trong cùng một phiên**, còn quản lý thread/concurrency của `devicesByKey` phải được đóng gói qua actor/dispatcher hoặc bảo vệ bằng lock. `result.device.address` có thể là địa chỉ BLE riêng tư đổi theo thời gian; trong sản phẩm nên map sang opaque UI key ngắn, không đưa trực tiếp vào log/analytics hoặc xem là identity bền vững. Một số trường đọc từ `BluetoothDevice` yêu cầu `BLUETOOTH_CONNECT`, nên permission check trước khi sử dụng tên/đặc tính device.

Khi user chọn connect, gateway phải giải quyết `peerKey` thành `BluetoothDevice` trong phiên quét phù hợp, không lấy một chuỗi từ UI rồi tùy ý gọi `getRemoteDevice` với địa chỉ do người dùng nhập.

### 15.3. Dừng quét là bắt buộc

Một scan window **10 giây** trong bài phải có timer ngoài callback:

```kotlin
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch

fun scheduleScanTimeout(
    scope: kotlinx.coroutines.CoroutineScope,
    sink: BleEventSink,
    runId: Long
) {
    scope.launch {
        delay(10_000L)
        sink.offer(BleEvent.ScanExpired(runId))
    }
}
```

Nếu user đã dừng scan hoặc bắt đầu scan run khác, reducer bỏ event có `runId` cũ. Timer job cũng có thể được cancel để tiết kiệm tài nguyên; **không được xem timer 10 giây là đảm bảo radio tắt đúng đến từng mili-giây**.

### 15.4. Không có kết quả không đồng nghĩa lỗi

`Scanning` hết 10 giây, `peers=[]` → `Finished`, UI nói “Không tìm thấy thiết bị phù hợp; thử bật quảng bá hoặc quét lại”. Không tự đổi thành `Failed` nếu không có `onScanFailed` hoặc error thật. Một peripheral có thể không phát service UUID quảng bá, hết pin, ngoài vùng phủ, bị beacon filter hoặc đang không advertising.

## 16. Kết nối GATT là bất đồng bộ

Sau khi user chọn một `peerKey`, coordinator dừng scanner và gọi `BluetoothDevice.connectGatt`. Lời gọi **trả về một handle BluetoothGatt (hoặc lỗi)** chứ **không đồng nghĩa kết nối hoàn tất**.

### 16.1. Callback cơ bản

```kotlin
import android.bluetooth.BluetoothGatt
import android.bluetooth.BluetoothGattCallback
import android.bluetooth.BluetoothProfile

fun gattCallbackFor(
    attempt: Long,
    sink: BleEventSink
): BluetoothGattCallback =
    object : BluetoothGattCallback() {

        override fun onConnectionStateChange(
            gatt: BluetoothGatt,
            status: Int,
            newState: Int
        ) {
            when {
                newState == BluetoothProfile.STATE_CONNECTED &&
                    status == BluetoothGatt.GATT_SUCCESS -> {
                    sink.offer(
                        BleEvent.GattConnected(attempt)
                    )
                }

                newState ==
                    BluetoothProfile.STATE_DISCONNECTED -> {
                    sink.offer(
                        BleEvent.GattDisconnected(
                            attempt = attempt,
                            intentional = false
                        )
                    )
                }

                else -> {
                    sink.offer(
                        BleEvent.GattError(
                            attempt,
                            LinkFailure.CONNECTION_ERROR
                        )
                    )
                }
            }
        }

        override fun onServicesDiscovered(
            gatt: BluetoothGatt,
            status: Int
        ) {
            if (status != BluetoothGatt.GATT_SUCCESS) {
                sink.offer(
                    BleEvent.GattError(
                        attempt, LinkFailure.DISCOVERY_ERROR
                    )
                )
                return
            }

            val hasExpected =
                gatt.getService(DemoServiceUuid)
                    ?.getCharacteristic(
                        DemoCharacteristicUuid
                    ) != null

            sink.offer(
                BleEvent.ServicesDiscovered(
                    attempt = attempt,
                    expectedServiceAvailable = hasExpected
                )
            )
        }
    }

val DemoCharacteristicUuid: java.util.UUID =
    java.util.UUID.fromString(
        "12345678-1234-5678-1234-56789abcdef1"
    )
```

**Chú ý:** Tên `DemoCharacteristicUuid` được khai báo sau helper theo Kotlin vẫn hợp lệ trong cùng scope file. Code trên chỉ minh họa hai callbacks quan trọng; chưa cài đặt đọc bytes, subscribe notification, pairing, retries hoặc connection lifecycle hoàn chỉnh.

### 16.2. `status` khác `newState`

Trong `onConnectionStateChange(gatt, status, newState)`:

- `status` cho biết kết quả/diagnostic của hoạt động connection state change.
- `newState` thường là `BluetoothProfile.STATE_CONNECTED` hoặc `STATE_DISCONNECTED`.
- Không được phát `GattConnected` chỉ vì `newState=CONNECTED` nếu `status` là lỗi.
- Không được tự gọi `discoverServices` khi `status != GATT_SUCCESS`.

Một số điện thoại trả lỗi GATT cụ thể hoặc stack-specific. Bài dùng nhóm `CONNECTION_ERROR` thay vì buộc học viên ghi nhớ magic numbers không ổn định.

### 16.3. Bắt đầu connection

```kotlin
import android.annotation.SuppressLint
import android.bluetooth.BluetoothDevice
import android.bluetooth.BluetoothGatt
import android.content.Context

@SuppressLint("MissingPermission")
fun openGattExample(
    context: Context,
    device: BluetoothDevice,
    attempt: Long,
    sink: BleEventSink
): BluetoothGatt? {
    if (!hasBleConnectPermission(context)) {
        sink.offer(
            BleEvent.GattError(
                attempt,
                LinkFailure.PERMISSION
            )
        )
        return null
    }

    return try {
        // Đường gọi phổ biến trên API 18–36.
        device.connectGatt(
            context.applicationContext,
            false, // Kết nối trực tiếp theo yêu cầu user.
            gattCallbackFor(attempt, sink),
            BluetoothDevice.TRANSPORT_LE
        )
    } catch (denied: SecurityException) {
        sink.offer(
            BleEvent.GattError(
                attempt, LinkFailure.PERMISSION
            )
        )
        null
    } catch (error: RuntimeException) {
        sink.offer(
            BleEvent.GattError(
                attempt, LinkFailure.CONNECTION_ERROR
            )
        )
        null
    }
}
```

**Cập nhật nền tảng quan trọng (2026):** Các overload `BluetoothDevice.connectGatt(context, autoConnect, callback, ...)` đã được **đánh dấu deprecated ở API 37**; tài liệu mới hướng dẫn dùng `connectGatt(BluetoothGattConnectionSettings, Executor, BluetoothGattCallback)` khi chạy trên API 37+ và SDK compile tương ứng. Ví dụ sử dụng overload truyền thống để minh họa đường GATT cho OS trước đó; **không xem đây là cách tối ưu hiện hành cho mọi Android tương lai**. Trong adapter production, triển khai nhánh API 37+ với `BluetoothGattConnectionSettings`/`Executor` theo docs, đồng thời giữ fallback tương thích các máy cũ.

### 16.4. Kết quả null và callback đến muộn

Khi `connectGatt` trả null, gateway phát `GattError(CONNECTION_ERROR)` nếu chưa có event lỗi khác, không để UI nằm ở `Connecting` vô hạn. Nếu callback đến sau `close()` hoặc từ attempt cũ, event có `attempt` khác current sẽ bị reducer bỏ qua.

### 16.5. `autoConnect=false` hay `true`?

- `false`: kết nối trực tiếp khi người dùng vừa chọn một thiết bị và mong một attempt có giới hạn thời gian.
- `true`: nền tảng có thể chờ và kết nối khi peripheral khả dụng theo chính sách; **không** tương đương “một attempt kết nối tức thời trong 15 giây”.
- `autoConnect=true` không thay thế permission/association, không bảo đảm giữ kết nối mãi sau process death.
- Với một app sổ tay quét → chọn peer → connect, bài dùng `false` để mô hình đơn giản và có timeout rõ.

## 17. GATT connected chưa phải sẵn sàng nhận dữ liệu

Đường đi:

```mermaid
flowchart TD
    A["User chọn peer"] --> B["connectGatt()"]
    B --> C{"onConnectionStateChange"}
    C -- GATT_SUCCESS + CONNECTED --> D["discoverServices()"]
    C -- lỗi / DISCONNECTED --> X["Failed/Disconnected + close"]
    D --> E{"onServicesDiscovered"}
    E -- Status error --> X
    E -- Không có UUID yêu cầu --> Y["UnsupportedService + close"]
    E -- Có service + characteristic --> R["Ready"]
    R --> READ["Read/Subscribe theo properties + quyền"]
    READ --> P{"Payload hợp lệ?"}
    P -- Có --> DB["Room commit ghi chú"]
    P -- Không --> BAD["Protocol error / hiển thị rõ"]
```

### 17.1. Gọi `discoverServices` đúng thời điểm

```kotlin
import android.annotation.SuppressLint
import android.bluetooth.BluetoothGatt
import android.content.Context

@SuppressLint("MissingPermission")
fun requestServiceDiscovery(
    context: Context,
    gatt: BluetoothGatt,
    attempt: Long,
    sink: BleEventSink
) {
    if (!hasBleConnectPermission(context)) {
        sink.offer(
            BleEvent.GattError(
                attempt, LinkFailure.PERMISSION
            )
        )
        return
    }

    try {
        val started = gatt.discoverServices()
        if (!started) {
            sink.offer(
                BleEvent.GattError(
                    attempt,
                    LinkFailure.DISCOVERY_ERROR
                )
            )
        }
    } catch (denied: SecurityException) {
        sink.offer(
            BleEvent.GattError(
                attempt, LinkFailure.PERMISSION
            )
        )
    }
}
```

`discoverServices()` trả boolean cho biết yêu cầu được khởi động, **không có nghĩa services đã có**. Phải chờ `onServicesDiscovered()` và xác minh `status`, UUID. Nếu callback không đến, timeout cũng cần đóng attempt.

### 17.2. Không dựa vào tên hoặc RSSI để xác minh loại thiết bị

- Một tên quảng bá có thể trùng hoặc bị giả mạo.
- Service UUID trong advertising chỉ hỗ trợ **lọc ứng viên**, không phải chứng thực.
- GATT service UUID được khám phá là điều kiện **tương thích chức năng**, không chứng minh đúng phụ kiện đáng tin cậy.
- Nếu dữ liệu nhạy cảm hoặc có lệnh điều khiển, cần pairing/bonding và/hoặc **xác thực ở giao thức ứng dụng** theo mô hình đe dọa.
- Địa chỉ BLE có thể thay đổi do cơ chế privacy; dùng CDM/association hoặc định danh an toàn mà device protocol cung cấp nếu cần nhận diện lâu dài.

### 17.3. GATT operations không phải các lệnh song song vô hạn

Read/write/descriptor operations thông thường phải được điều phối theo **trình tự**, chờ callback trước khi phát request tiếp theo theo API/hợp đồng thiết bị. Đừng gọi `readCharacteristic`, `writeCharacteristic` và `writeDescriptor` đồng thời từ ba coroutine rồi hy vọng mỗi thao tác hoàn tất. Với notification subscribe, phải thiết lập đúng Client Characteristic Configuration Descriptor (CCCD) theo yêu cầu, không chỉ gọi `setCharacteristicNotification` và tự coi server đã bật notify.

### 17.4. Không ép pairing nếu không cần

BLE có thể kết nối và đọc characteristic công khai mà không bonding. Chỉ yêu cầu liên kết bảo mật khi characteristic/protocol cần, và để Android xử lý luồng xác nhận người dùng phù hợp. **Không** xem “đã bond” là đủ để tin toàn bộ nội dung từ một peripheral có thể bị thay thế hoặc giả mạo.

## 18. Giải phóng kết nối: `disconnect` khác `close`

Một BluetoothGatt giữ resource hệ thống/connection. Khi không cần thiết, ứng dụng phải giải phóng.

- `disconnect()`: yêu cầu ngắt liên kết; callback `STATE_DISCONNECTED` có thể đến sau.
- `close()`: giải phóng client GATT resource, không tiếp tục dùng đối tượng này.
- Khi user yêu cầu Disconnect ở Ready: chuyển `Disconnecting`, gọi `disconnect()`, sau callback hoặc timeout cleanup gọi `close()`.
- Khi kết nối lỗi hoặc bị hủy: đóng GATT attempt đúng ID. Không giữ object cũ chỉ để hiển thị “mất kết nối”.
- Nếu app cần reconnect, tạo/điều phối request mới với attempt mới thay vì sử dụng object đã `close`.

### 18.1. Adapter quản lý đúng handle

```kotlin
import android.annotation.SuppressLint
import android.bluetooth.BluetoothGatt
import android.content.Context

class GattHandleStore(
    private val context: Context
) {
    private val openGatt =
        mutableMapOf<Long, BluetoothGatt>()

    fun save(attempt: Long, gatt: BluetoothGatt) {
        openGatt[attempt] = gatt
    }

    fun find(attempt: Long): BluetoothGatt? =
        openGatt[attempt]

    @SuppressLint("MissingPermission")
    fun disconnect(attempt: Long) {
        val gatt = openGatt[attempt] ?: return
        if (!hasBleConnectPermission(context)) {
            close(attempt)
            return
        }

        try {
            gatt.disconnect()
        } catch (denied: SecurityException) {
            close(attempt)
        } catch (error: RuntimeException) {
            close(attempt)
        }
    }

    @SuppressLint("MissingPermission")
    fun close(attempt: Long) {
        val gatt = openGatt.remove(attempt) ?: return

        try {
            gatt.close()
        } catch (ignored: RuntimeException) {
            // Handle đã được loại khỏi store.
        }
    }
}
```

**Giới hạn:** Map này cần actor/lock bảo vệ nếu callback và effect chạy trên nhiều thread; chỉ dùng `mutableMapOf` trực tiếp khi mọi truy cập đã được serialize. `close(attempt)` có tính **idempotent** với một attempt: lần sau không có GATT nào để đóng. Đừng gán tất cả BLE connection vào một biến global rồi đóng nhầm phiên mới khi callback cũ đến.

### 18.2. Timeout ngắt kết nối

Giả sử user bấm Disconnect nhưng không nhận `onConnectionStateChange(DISCONNECTED)` đúng hạn. Không để màn hình treo ở `Disconnecting` vô hạn. Có thể đặt timeout cleanup khoảng **5 giây** trong bài (giả định), rồi `close` và chuyển sang `Disconnected(USER_REQUEST)` với thông báo “Đã dừng phiên điều khiển tại ứng dụng; thiết bị có thể mất thêm thời gian để nhận trạng thái”. Trong mã reducer hiện tại chưa có event `DisconnectExpired`; đó là bước mở rộng cần thực hiện nếu áp dụng timeout này.

### 18.3. Phân biệt mất kết nối và kết thúc phiên dự kiến

| Sự kiện | Cách hiểu phù hợp |
| --- | --- |
| User bấm Disconnect; callback DISCONNECTED đến. | `Disconnected(USER_REQUEST)`. |
| Peripheral tắt giữa Ready. | `Disconnected(REMOTE_ENDED/LINK_LOST)`, không tự khẳng định ngoài vùng phủ. |
| Radio Bluetooth bị tắt. | `RadioOff + Disconnected(RADIO_OFF)`. |
| Permission thu hồi. | `PermissionNeeded + Disconnected(PERMISSION_REVOKED)`. |
| GATT error khi Connecting. | `Failed(CONNECTION_ERROR)`, có thể đề xuất thử lại. |
| App chủ động kết thúc session do navigation. | `Disconnected(APP_SHUTDOWN)` hoặc Idle theo UX. |
| Callback của attempt cũ sau reconnect. | Bỏ qua; không làm link mới chuyển trạng thái. |

**Không hiển thị “Thiết bị bị lỗi” mọi khi disconnected.** Một lần user bấm ngắt thành công là kết quả dự kiến.

## 19. Coordinator: serialize event và thực thi effects

Dưới đây là khung vòng lặp gửi event qua `Channel` để bảo đảm **một reducer xử lý tuần tự**. Nó chưa phải toàn bộ class production, nhưng thể hiện chỗ đặt timeout/adapter.

```kotlin
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.channels.Channel
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.launch

class BleCoordinator(
    private val scope: CoroutineScope,
    private val gateway: BleGateway,
    initial: BleScreenState
) : BleEventSink {

    private val events =
        Channel<BleEvent>(Channel.UNLIMITED)

    private val mutableState = MutableStateFlow(initial)
    val state: StateFlow<BleScreenState> = mutableState

    init {
        scope.launch {
            for (event in events) {
                val transition =
                    reduceBle(mutableState.value, event)

                mutableState.value = transition.next

                for (effect in transition.effects) {
                    try {
                        perform(effect)
                    } catch (error: SecurityException) {
                        reportPermissionFailure(effect)
                    } catch (error: Exception) {
                        reportPlatformFailure(effect)
                    }
                }
            }
        }
    }

    override fun offer(event: BleEvent) {
        // Không block BLE callback thread.
        events.trySend(event)
    }

    private suspend fun perform(effect: BleEffect) {
        when (effect) {
            is BleEffect.StartScan -> {
                gateway.startScan(effect.runId)
                scheduleScanTimeout(
                    scope, this, effect.runId
                )
            }
            is BleEffect.StopScan ->
                gateway.stopScan(effect.runId)

            is BleEffect.Connect -> {
                gateway.connect(
                    effect.peerKey, effect.attempt
                )
                scope.launch {
                    kotlinx.coroutines.delay(15_000L)
                    offer(
                        BleEvent.ConnectExpired(
                            effect.attempt
                        )
                    )
                }
            }

            is BleEffect.DiscoverServices ->
                gateway.discoverServices(effect.attempt)

            is BleEffect.Disconnect ->
                gateway.requestDisconnect(effect.attempt)

            is BleEffect.CloseGatt ->
                gateway.close(effect.attempt)
        }
    }

    private fun reportPermissionFailure(effect: BleEffect) {
        when (effect) {
            is BleEffect.StartScan ->
                offer(
                    BleEvent.ScanError(
                        effect.runId,
                        ScanFailure.PERMISSION
                    )
                )

            is BleEffect.Connect ->
                offer(
                    BleEvent.GattError(
                        effect.attempt,
                        LinkFailure.PERMISSION
                    )
                )

            else -> offer(BleEvent.PermissionRevoked)
        }
    }

    private fun reportPlatformFailure(effect: BleEffect) {
        when (effect) {
            is BleEffect.StartScan ->
                offer(
                    BleEvent.ScanError(
                        effect.runId,
                        ScanFailure.START_FAILED
                    )
                )

            is BleEffect.Connect ->
                offer(
                    BleEvent.GattError(
                        effect.attempt,
                        LinkFailure.CONNECTION_ERROR
                    )
                )

            is BleEffect.DiscoverServices ->
                offer(
                    BleEvent.GattError(
                        effect.attempt,
                        LinkFailure.DISCOVERY_ERROR
                    )
                )

            else -> {
                // Với Stop/Close phải có đường cleanup
                // idempotent và telemetry riêng.
            }
        }
    }
}
```

### 19.1. Vì sao Channel không giải quyết hết mọi race?

`Channel` chỉ tuần tự hóa **xử lý event ở coordinator**, không tự bảo đảm:

- Một `BluetoothGatt` không được dùng song song ở gateway.
- Kết nối cũ đã được close trước khi kết nối mới bắt đầu.
- Android không phát thêm callback sau khi adapter bị vô hiệu.
- Permission không bị thu hồi giữa check và API call.
- Một device address không đổi qua nhiều phiên scan.

Gateway phải gắn attempt/runId và quản lý resource thread-safe. `Channel.UNLIMITED` có thể tăng memory khi scan callback quá dày; trong production nên coalesce `PeerSeen`, đặt giới hạn candidate và chọn buffer/backpressure phù hợp.

### 19.2. Hủy scope và cleanup

Nếu screen `ViewModel` bị clear, scope trong đó sẽ bị cancel. Nếu BLE session chỉ tồn tại khi màn hình mở, cần **explicit shutdown**: stop scan, disconnect/close GATT trước khi giải phóng owner; không dựa vào một coroutine đã bị cancel mới chạy cleanup. Nếu cần kết nối sống ngoài màn hình, phải chuyển ownership sang service/session manager với lifecycle rõ thay vì giữ ViewModel “vĩnh viễn”.

### 19.3. Không tự chạy request từ `collectAsState`

`collectAsStateWithLifecycle` dùng **đọc state**. Không đặt `coordinator.offer(BleEvent.StartScan)` trực tiếp trong body composable vì mỗi recomposition có thể tạo nhiều lệnh. Lệnh phát từ event user hoặc một `LaunchedEffect` có key/semantics rõ.

## 20. Jetpack Compose hiển thị đúng trạng thái

UI chỉ dùng dữ liệu `BleScreenState`. Ví dụ screen tối giản với một vài button:

```kotlin
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material3.Button
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable

@Composable
fun BleConnectionScreen(
    state: BleScreenState,
    onScan: () -> Unit,
    onStop: () -> Unit,
    onConnect: (String) -> Unit,
    onDisconnect: () -> Unit
) {
    val canScan =
        state.availability == BleAvailability.Ready &&
        state.scan !is ScanPhase.Scanning &&
        state.link !is LinkPhase.Connecting &&
        state.link !is LinkPhase.DiscoveringServices &&
        state.link !is LinkPhase.Ready &&
        state.link !is LinkPhase.Disconnecting

    Column {
        Text(availabilityLabel(state.availability))
        Text(scanLabel(state.scan))
        Text(linkLabel(state.link))

        Row {
            Button(
                enabled = canScan,
                onClick = onScan
            ) {
                Text("Quét 10 giây")
            }
            Button(
                enabled = state.scan is ScanPhase.Scanning,
                onClick = onStop
            ) {
                Text("Dừng quét")
            }
        }

        LazyColumn {
            items(
                items = state.peers,
                key = { it.key }
            ) { peer ->
                Button(
                    enabled = state.availability ==
                        BleAvailability.Ready &&
                        state.link !is LinkPhase.Ready,
                    onClick = {
                        onConnect(peer.key)
                    }
                ) {
                    Text(
                        peer.label +
                            " • RSSI " +
                            peer.rssi +
                            " dBm"
                    )
                }
            }
        }

        if (state.link is LinkPhase.Ready) {
            Button(onClick = onDisconnect) {
                Text("Ngắt kết nối")
            }
        }
    }
}

fun availabilityLabel(value: BleAvailability): String =
    when (value) {
        BleAvailability.Ready -> "Bluetooth sẵn sàng"
        BleAvailability.RadioOff -> "Bluetooth đang tắt"
        BleAvailability.PermissionNeeded ->
            "Cần cho phép Thiết bị ở gần"
        BleAvailability.Unsupported ->
            "Thiết bị không hỗ trợ BLE"
    }

fun scanLabel(value: ScanPhase): String =
    when (value) {
        ScanPhase.Idle -> "Chưa quét"
        is ScanPhase.Scanning -> "Đang quét thiết bị"
        ScanPhase.Finished -> "Đã kết thúc quét"
        is ScanPhase.Failed -> "Quét không thành công"
    }

fun linkLabel(value: LinkPhase): String =
    when (value) {
        LinkPhase.Idle -> "Chưa có kết nối"
        is LinkPhase.Connecting -> "Đang kết nối"
        is LinkPhase.DiscoveringServices ->
            "Đang tìm dịch vụ GATT"
        is LinkPhase.Ready -> "Sẵn sàng đọc dữ liệu"
        is LinkPhase.Disconnecting ->
            "Đang ngắt kết nối"
        is LinkPhase.Disconnected ->
            "Không còn kết nối: " + value.reason.name
        is LinkPhase.Failed ->
            "Không thể kết nối: " + value.reason.name
    }
```

**Đây là UI demo**: ứng dụng sản phẩm cần string resources/localization, trạng thái permission request, empty list, loading spinner, accessibility, phân vùng thiết bị, màu sắc Material phù hợp và tránh hiện enum name kỹ thuật cho người dùng cuối. `LazyColumn` có thể chiếm không gian không giới hạn nếu thiếu constraints trong layout thực; điều chỉnh `Modifier`/height theo màn hình.

### 20.1. ViewModel nối StateFlow vào Compose

```kotlin
import androidx.lifecycle.ViewModel
import kotlinx.coroutines.flow.StateFlow

class BluetoothViewModel(
    private val coordinator: BleCoordinator
) : ViewModel() {
    val state: StateFlow<BleScreenState> =
        coordinator.state

    fun scan() = coordinator.offer(BleEvent.StartScan)
    fun stop() = coordinator.offer(BleEvent.StopScan)

    fun connect(peerKey: String) =
        coordinator.offer(BleEvent.Connect(peerKey))

    fun disconnect() =
        coordinator.offer(BleEvent.Disconnect)
}
```

Route Compose:

```kotlin
import androidx.compose.runtime.Composable
import androidx.lifecycle.compose.collectAsStateWithLifecycle

@Composable
fun BluetoothRoute(viewModel: BluetoothViewModel) {
    val state = viewModel.state
        .collectAsStateWithLifecycle()

    BleConnectionScreen(
        state = state.value,
        onScan = viewModel::scan,
        onStop = viewModel::stop,
        onConnect = viewModel::connect,
        onDisconnect = viewModel::disconnect
    )
}
```

**Không tự tạo BleCoordinator mỗi recomposition.** Dùng DI và owner lifecycle rõ. Ngoài ra, ViewModel không nên giữ `Context` Activity đã bị hủy; Android BLE gateway cần `applicationContext` hoặc service owner đúng.

### 20.2. Empty scan và retry UI

Khi `ScanPhase.Finished` và `peers.isEmpty()`:

> “Không tìm thấy thiết bị. Hãy chắc chắn phụ kiện đang bật và cho phép kết nối, rồi chọn Quét lại.”

Không ghi “Thiết bị đã hỏng”. Với `LinkPhase.Disconnected` do link lost:

> “Đã mất kết nối. Kiểm tra phụ kiện hoặc khoảng cách, rồi thử kết nối lại.”

Không có bằng chứng chắc chắn chỉ nhờ một callback rằng người dùng đang ở khoảng cách bao nhiêu mét.

### 20.3. Kết nối không phải kết quả dữ liệu

Một dòng “Đã kết nối” có thể xuất hiện ngay sau callback GATT, nhưng chưa có service. UI nên chia thành “Kết nối Bluetooth thành công; đang kiểm tra dịch vụ” rồi “Sẵn sàng đọc dữ liệu”. Không bật nút “Lấy dữ liệu” trước `Ready`.

## 21. Mô hình timeout và retry có giới hạn

Trong bài:

- Quét mỗi lượt tối đa **10 giây**.
- Kết nối/khám phá dịch vụ tối đa **15 giây**.
- Disconnect cleanup ví dụ **5 giây** nếu callback không về.
- Retry tự động **tối đa 3 lần** *chỉ khi người dùng đồng ý và điều kiện còn hợp lệ*.

Tất cả là **giá trị giả định để có điểm kiểm thử**, không phải thời gian Android bảo đảm. Phải đo trên phụ kiện và thiết bị thật.

### 21.1. Phân biệt lỗi có thể thử lại

| Lỗi | Tự retry ngay? | Cách xử lý |
| --- | --- | --- |
| Chưa có BLUETOOTH_SCAN | **Không** | Xin quyền với UI/rationale. |
| BLUETOOTH_CONNECT bị thu hồi | **Không** | Dừng/đóng session, xin lại sau user action. |
| Bluetooth radio tắt | **Không** | Yêu cầu người dùng bật radio, không spam API. |
| Peripheral không thấy trong 10 giây | Không mặc định | Hiện Empty/Finished và nút Quét lại. |
| GATT connection timeout tạm thời | Có thể giới hạn | Nghỉ/backoff, kiểm tra radio/quyền trước thử lại. |
| Service UUID không tồn tại | Thường **không** | Báo không tương thích; retry không sửa protocol. |
| Auth/bond thất bại | Cần tương tác người dùng | Không tự nhập mã PIN/thử vô hạn. |
| Link mất sau Ready | Có thể hỏi user | Giữ data Room; reconnect có chủ đích. |
| App đang background, không có owner phù hợp | Không tự loop | Chuyển sang giải pháp CDM/FGS nếu use case yêu cầu. |

### 21.2. Backoff ví dụ

```kotlin
fun retryDelayMillis(attemptIndex: Int): Long {
    require(attemptIndex in 1..3)
    return when (attemptIndex) {
        1 -> 1_000L
        2 -> 2_000L
        else -> 4_000L
    }
}
```

Không dùng retry count trong `WorkManager.runAttemptCount` làm nguồn quyết định cho một **BLE UI session đang kết nối**; đó là hai scheduler khác nhau. Khi người dùng hủy, đổi account, tắt Bluetooth hoặc mất permission, hủy lịch retry tương ứng; không reconnect ngầm.

### 21.3. Chống retry vào attempt cũ

Mỗi lần retry tạo attempt ID mới. Timer và callback từ attempt trước mang ID cũ bị bỏ; gateway close object đúng ID. Nếu kết nối B đang chạy nhưng callback A tới, không được cập nhật màn hình B thành Ready.

### 21.4. Không tự xem Bluetooth mất là mất dữ liệu

Nếu payload đã được lưu Room `pendingSync=true` thì dữ liệu vẫn còn khi BLE disconnect. Network (Internet) có thể mất riêng với Bluetooth. WorkManager cloud sync chờ mạng không liên quan đến việc giữ GATT mở.

## 22. Bluetooth scan, privacy và nguồn tin cậy

Một peripheral có thể phát advertising bao gồm tên, manufacturer data, service UUID, RSSI và địa chỉ. Những trường này **có thể tiết lộ thông tin thiết bị/vị trí** nếu log, phân tích hoặc đồng bộ không phù hợp.

### 22.1. Nguyên tắc thu thập tối thiểu

- Chỉ lọc UUID/thiết bị phù hợp mục đích.
- Không liên tục quét hàng xóm/không gian xung quanh khi người dùng không yêu cầu.
- Không gửi scan result, MAC address hoặc RSSI lên server nếu app sổ tay không cần.
- Không giả định tên thiết bị là định danh đã xác thực.
- Không dùng RSSI như phép đo khoảng cách chính xác.
- Không sử dụng `neverForLocation` nếu thực tế app dùng scan để xác định vị trí vật lý.
- Không lưu mã định danh BLE vào Room notes chỉ để làm analytics.
- Nếu lưu pairing/association cho truy cập lâu dài, cần màn hình giải thích, unpair/disassociate và tuân thủ chính sách xóa khi logout.

### 22.2. Pairing, bonding, association khác GATT Ready

| Khái niệm | Ý nghĩa | Không đồng nghĩa |
| --- | --- | --- |
| Scan | Nghe quảng bá và tìm ứng viên. | Đã kết nối. |
| Connect GATT | Có handle/đường GATT tới peripheral. | Đã khám phá service hoặc xác thực. |
| Service discovery | Biết các service/characteristics có trên peripheral. | Đã có quyền read/write an toàn. |
| Pairing/bonding | Thiết lập hoặc lưu quan hệ bảo mật Bluetooth theo yêu cầu. | Mọi payload là dữ liệu đáng tin tuyệt đối. |
| CompanionDeviceManager association | Người dùng ủy quyền liên kết app với thiết bị qua system UI. | Tự kết nối GATT hoặc tự duy trì scan mãi. |
| App-level authentication | Xác minh danh tính/protocol theo logic ứng dụng. | Thay thế permission hệ điều hành. |

Với dữ liệu nhạy cảm hoặc thiết bị có khả năng điều khiển, hãy dùng bảo mật BLE và application protocol tương ứng với mức rủi ro. Chỉ thấy UUID đúng không đủ chống quảng bá giả mạo.

## 23. Khi nào chọn CompanionDeviceManager?

`CompanionDeviceManager` (CDM) hỗ trợ **association** với phụ kiện và có UI để user chọn thiết bị. Android 8/API 26+ có cơ chế CDM quét thay app cho quá trình ghép nối ban đầu theo điều kiện nền tảng, có thể tránh yêu cầu app xin location permission trực tiếp cho thao tác association đó.

**CDM không tự tạo kết nối GATT.** Sau association, ứng dụng vẫn phải quản lý permission/kết nối/trạng thái phù hợp. Ngoài ra, CDM có chính sách location services, thiết bị hỗ trợ và API khác nhau giữa Android versions.

### 23.1. Khi CDM đáng cân nhắc

- App gắn với một phụ kiện cụ thể có vòng đời dài, ví dụ một bút ghi chép.
- Người dùng muốn chọn và tin cậy đúng thiết bị qua UI hệ thống.
- Cần hỗ trợ quan sát sự hiện diện của thiết bị trong phạm vi được phép.
- Ứng dụng cần thiết kế background behavior đặc biệt với `CompanionDeviceService`.

### 23.2. Khi BLE scan trực tiếp phù hợp

- User chủ động bấm Quét để tìm phụ kiện quảng bá service.
- App chỉ cần kết nối trong một phiên màn hình ngắn.
- Không muốn quản lý association lâu dài.
- Có permission đúng và muốn điều khiển bộ lọc/hiển thị kết quả tùy biến.

Không dùng CDM như đường vòng để quét tất cả thiết bị mãi mãi hoặc bỏ qua quyền truy cập dữ liệu. Nếu user xóa liên kết hoặc logout, cần policy dọn association tương ứng.

## 24. Hoạt động Bluetooth khi ứng dụng ở background

Bài tập mặc định **quét và kết nối khi người dùng đang tương tác với màn hình**. Nếu app phải giữ kết nối sau khi người dùng chuyển ứng dụng hoặc chờ peripheral gửi dữ liệu, đó là use case khác.

Theo tài liệu Android:

- Kết nối BLE có thể được dùng ở background, nhưng **nếu process bị kill thì connection bị đóng**.
- Duy trì kết nối lâu có thể cần `CompanionDeviceService` và device presence APIs, hoặc **foreground service loại `connectedDevice`** khi đúng điều kiện và đáp ứng yêu cầu Android.
- Android 12+ hạn chế bắt đầu foreground service từ background; Android 14+ yêu cầu khai báo foreground service types/quyền phù hợp.
- `WorkManager` phù hợp **một công việc hữu hạn có thể được lập lịch lại**; không phải cách giữ BLE notification stream luôn chạy vô hạn.
- Nếu cần quét tìm thiết bị để đánh thức app, API scan dùng `PendingIntent` và cơ chế CDM có hợp đồng riêng; **không dùng callback scanner trong Activity đã chết rồi hy vọng host vẫn còn gọi**.
- **Không** lập periodic BLE scan mỗi vài phút để thay thế presence API, vì tốn pin và có thể bị scheduler giới hạn.

### 24.1. Phân biệt tác vụ nền

| Nhu cầu | Giải pháp thường phù hợp |
| --- | --- |
| Quét trong màn hình “Chọn thiết bị” 10 giây | `BluetoothLeScanner` + callback, stop đúng thời điểm. |
| Kết nối đọc một payload và lưu Room | GATT session có owner rõ; đóng khi xong. |
| Đồng bộ note Room lên server | WorkManager có network constraints/auth/idempotency. |
| Kết nối BLE lâu khi user chuyển app | CompanionDeviceService hoặc FGS `connectedDevice` theo platform policy. |
| Phát hiện peripheral được liên kết xuất hiện | Companion device presence APIs hoặc scan PendingIntent theo hợp đồng. |
| Thử BLE scan vô hạn bằng periodic WorkManager | **Không khuyến nghị** chỉ để biết thiết bị gần hay không. |

### 24.2. Permission không tự duy trì connection

Dù người dùng đã cho Nearby devices, Android vẫn có giới hạn về process, background execution, foreground services và pin. **BLUETOOTH_CONNECT là quyền**, không phải lời hứa OS sẽ giữ GATT connection mãi.

## 25. Liên hệ Room và WorkManager: lưu ghi chú sau khi BLE đọc thành công

Giả sử peripheral gửi `Bản ghi thiết bị #17`. Sau khi ở `Ready` và một operation read/notify hoàn tất:

1. Kiểm tra callback thuộc **attempt GATT hiện hành**, không stale.
2. Kiểm tra characteristic UUID/operation status/properties theo protocol.
3. Giới hạn payload (ví dụ tối đa 512 byte cho bài) và giải mã UTF-8 có xử lý lỗi.
4. Xác minh tài khoản app đang được phép lưu ghi chú.
5. Chặn replay/dữ liệu trùng theo event ID do protocol xác định nếu cần.
6. Lưu Room transaction; `pendingSync=true`.
7. Chỉ báo “Đã lưu trên thiết bị” khi Room commit thành công.
8. Enqueue WorkManager sync sau theo chính sách; Internet không cần có ngay.
9. Kết nối có thể được disconnect mà **ghi chú vẫn tồn tại**.

### 25.1. Entity note ví dụ

```kotlin
import androidx.room.Entity

@Entity(
    tableName = "notes",
    primaryKeys = ["accountId", "id"]
)
data class NoteEntity(
    val accountId: String,
    val id: String,
    val title: String,
    val body: String,
    val createdAtMillis: Long,
    val pendingSync: Boolean,
    val origin: String
)
```

`origin="bluetooth"` là metadata nội bộ về nguồn nhập, không nên tự lưu địa chỉ thiết bị. Nếu cần provenance nghiêm ngặt hơn, dùng schema riêng với ID không nhạy cảm và quyền truy cập rõ.

### 25.2. DAO lưu local

```kotlin
import androidx.room.Dao
import androidx.room.Upsert

@Dao
interface NoteDao {
    @Upsert
    suspend fun upsert(note: NoteEntity)
}
```

### 25.3. Use case lưu payload từ BLE

```kotlin
data class BlePayload(
    val attempt: Long,
    val value: ByteArray
)

class SaveBlePayloadAsNote(
    private val dao: NoteDao,
    private val accountAccess: suspend () -> String?
) {
    suspend fun save(
        payload: BlePayload,
        activeAttempt: Long,
        nowMillis: Long,
        noteId: String
    ): Boolean {
        if (payload.attempt != activeAttempt) {
            return false
        }
        if (payload.value.size > 512) {
            return false
        }

        val owner = accountAccess() ?: return false

        val text = payload.value.toString(Charsets.UTF_8)
            .trim()
        if (text.isBlank()) return false

        dao.upsert(
            NoteEntity(
                accountId = owner,
                id = noteId,
                title = "Ghi chú từ thiết bị",
                body = text,
                createdAtMillis = nowMillis,
                pendingSync = true,
                origin = "bluetooth"
            )
        )
        return true
    }
}
```

**Giới hạn:** Đây là skeleton cho pipeline lưu local: `accountAccess` ở đây chỉ trả account hiện hành; app production phải xác minh session/generation, quyền lưu, note ID/idempotency và tính nhất quán nếu user logout ngay trước Room write. Cần decoder UTF-8 nghiêm ngặt nếu protocol yêu cầu từ chối byte không hợp lệ (một decoder đơn giản có thể thay ký tự hỏng). Trong thiết bị thật, giới hạn gói/MTU và phân mảnh payload phải dựa trên protocol, **không suy ra một GATT callback luôn chứa một bản ghi hoàn chỉnh**.

### 25.4. BLE và Internet là hai đường độc lập

| Trường hợp | BLE | Internet | Kết quả local |
| --- | --- | --- | --- |
| GATT Ready, offline Internet | Có | Không | Vẫn lưu Room, `pendingSync=true`. |
| Mất GATT sau Room commit | Không | Có hoặc không | Note vẫn còn; WorkManager có thể sync về sau. |
| Không tìm thấy peripheral, Internet có | Không | Có | Không có payload BLE mới; không tạo note giả. |
| App logout giữa callback | Có thể có callback cũ | Bất kỳ | Bỏ hoặc kiểm soát callback theo session; không ghi vào account B. |
| WorkManager server ACK | Không cần BLE | Có | Update trạng thái sync trong Room đúng revision/account. |

Không gán `Result.success()` của WorkManager cho sự kiện GATT connected. Đó là hai mô hình tác vụ và kết quả khác nhau.


## 26. Unit test state machine bằng reducer thuần Kotlin

Lợi ích lớn nhất của `reduceBle` là có thể kiểm thử transition **không cần thiết bị BLE thật**. Khi nhận một event, test xác minh đồng thời:

- State kế tiếp đúng.
- Effect đúng hoặc không có effect.
- Event cũ/không hợp lệ không làm thay đổi state.
- Không được chuyển Ready khi chưa qua service discovery.
- Radio/permission làm đóng session thay vì giữ trạng thái giả.
- User disconnect được phân biệt với link lost.

### 26.1. Bắt đầu và kết thúc scan

```kotlin
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class BleReducerTest {

    private val ready = BleScreenState(
        availability = BleAvailability.Ready
    )

    @Test
    fun scanHasRunIdAndStopEffect() {
        val started = reduceBle(
            ready, BleEvent.StartScan
        )

        assertEquals(
            ScanPhase.Scanning(1L),
            started.next.scan
        )
        assertEquals(
            listOf(BleEffect.StartScan(1L)),
            started.effects
        )

        val stopped = reduceBle(
            started.next, BleEvent.StopScan
        )
        assertEquals(
            ScanPhase.Finished,
            stopped.next.scan
        )
        assertEquals(
            listOf(BleEffect.StopScan(1L)),
            stopped.effects
        )
    }

    @Test
    fun permissionMissingBlocksStart() {
        val state = ready.copy(
            availability = BleAvailability.PermissionNeeded
        )

        val transition =
            reduceBle(state, BleEvent.StartScan)

        assertEquals(state, transition.next)
        assertTrue(transition.effects.isEmpty())
    }

    @Test
    fun oldScanResultAfterStopIsIgnored() {
        val started = reduceBle(
            ready, BleEvent.StartScan
        )
        val stopped = reduceBle(
            started.next, BleEvent.StopScan
        )

        val late = reduceBle(
            stopped.next,
            BleEvent.PeerSeen(
                runId = 1L,
                peer = DiscoveredPeer(
                    key = "p1",
                    label = "Peripheral A",
                    rssi = -60,
                    lastSeenMillis = 1L
                )
            )
        )

        assertEquals(
            stopped.next, late.next
        )
        assertTrue(late.next.peers.isEmpty())
    }
}
```

### 26.2. Connected và discovery là hai state khác nhau

```kotlin
@Test
fun readyRequiresGattAndServiceDiscovery() {
    val started = reduceBle(
        ready, BleEvent.StartScan
    ).next

    val found = reduceBle(
        started,
        BleEvent.PeerSeen(
            runId = 1L,
            peer = DiscoveredPeer(
                key = "peer-a",
                label = "Peripheral A",
                rssi = -55,
                lastSeenMillis = 123L
            )
        )
    ).next

    val connecting = reduceBle(
        found,
        BleEvent.Connect("peer-a")
    )
    assertEquals(
        LinkPhase.Connecting("peer-a", 1L),
        connecting.next.link
    )
    assertTrue(
        connecting.effects.contains(
            BleEffect.StopScan(1L)
        )
    )

    val connected = reduceBle(
        connecting.next,
        BleEvent.GattConnected(1L)
    )
    assertEquals(
        LinkPhase.DiscoveringServices("peer-a", 1L),
        connected.next.link
    )
    assertEquals(
        listOf(BleEffect.DiscoverServices(1L)),
        connected.effects
    )

    val discovered = reduceBle(
        connected.next,
        BleEvent.ServicesDiscovered(
            attempt = 1L,
            expectedServiceAvailable = true
        )
    )

    assertEquals(
        LinkPhase.Ready("peer-a", 1L),
        discovered.next.link
    )
}
```

Đoạn này là **phương thức test thêm trong class `BleReducerTest`** ở trên, có thể dùng cùng `ready` và imports. Không tự đặt nó ở top-level ngoài class rồi mong JUnit nhận diện.

### 26.3. Callback muộn bị loại

```kotlin
@Test
fun staleGattConnectedCannotReviveFailedAttempt() {
    val base = ready.copy(
        peers = listOf(
            DiscoveredPeer(
                "peer-a", "Peripheral A", -55, 10L
            )
        ),
        link = LinkPhase.Connecting(
            peerKey = "peer-a",
            attempt = 2L
        ),
        nextConnectAttempt = 3L
    )

    val late = reduceBle(
        base,
        BleEvent.GattConnected(attempt = 1L)
    )

    assertEquals(
        base, late.next
    )
    assertTrue(late.effects.isEmpty())
}

@Test
fun remoteDisconnectIsNotUserDisconnect() {
    val active = ready.copy(
        link = LinkPhase.Ready(
            peerKey = "peer-a",
            attempt = 3L
        )
    )

    val transition = reduceBle(
        active,
        BleEvent.GattDisconnected(
            attempt = 3L,
            intentional = false
        )
    )

    assertEquals(
        LinkPhase.Disconnected(
            "peer-a",
            DisconnectReason.OUT_OF_RANGE_OR_LINK_LOST
        ),
        transition.next.link
    )
    assertEquals(
        listOf(BleEffect.CloseGatt(3L)),
        transition.effects
    )
}
```

**Chú ý:** Các test trên cố tình không gọi Android BLE thật, nên chỉ chứng minh **reducer có logic đúng đối với event đã cấp**. Không chứng minh scanner/GATT adapter sẽ phát event chính xác trên mọi điện thoại.

### 26.4. Lỗi quét và radio tắt

Bổ sung test:

```kotlin
@Test
fun turningBluetoothOffStopsActiveScan() {
    val scanning = ready.copy(
        scan = ScanPhase.Scanning(8L),
        nextScanRunId = 9L
    )

    val transition = reduceBle(
        scanning,
        BleEvent.BluetoothTurnedOff
    )

    assertEquals(
        BleAvailability.RadioOff,
        transition.next.availability
    )
    assertEquals(
        ScanPhase.Idle,
        transition.next.scan
    )
    assertTrue(
        transition.effects.contains(
            BleEffect.StopScan(8L)
        )
    )
}
```

Tương tự kiểm tra `PermissionRevoked`, `ScanError`, timeout cũ, `ServicesDiscovered(expectedServiceAvailable=false)` và `GattError` với attempt không khớp. Unit test nên dùng dữ liệu cố định thay vì thời gian/mạng thật để tái lập được.

## 27. Fake gateway để kiểm tra orchestration

Pure reducer đúng chưa đủ: cần chứng minh coordinator phát effects và nhận callback qua gateway.

### 27.1. Fake lưu lịch gọi

```kotlin
class FakeBleGateway : BleGateway {
    val calls = mutableListOf<String>()

    override suspend fun startScan(runId: Long) {
        calls += "start:" + runId
    }

    override suspend fun stopScan(runId: Long) {
        calls += "stop:" + runId
    }

    override suspend fun connect(
        peerKey: String,
        attempt: Long
    ) {
        calls += "connect:" + peerKey + ":" + attempt
    }

    override suspend fun discoverServices(attempt: Long) {
        calls += "discover:" + attempt
    }

    override suspend fun requestDisconnect(attempt: Long) {
        calls += "disconnect:" + attempt
    }

    override suspend fun close(attempt: Long) {
        calls += "close:" + attempt
    }
}
```

Trong coroutine test có `TestScope`/test dispatcher phù hợp:

1. Phát `StartScan`.
2. Cho event queue xử lý; kiểm tra gateway gọi `start:1`.
3. Phát `PeerSeen(1,"peer-a")`.
4. Phát `Connect("peer-a")`; kiểm tra thứ tự `stop:1` trước `connect:peer-a:1`.
5. Phát `GattConnected(1)`; kiểm tra `discover:1`.
6. Phát `ServicesDiscovered(1,true)`; state = Ready.
7. Phát `Disconnect`; kiểm tra `disconnect:1`.
8. Phát `GattDisconnected(1, true)`; kiểm tra `close:1`.
9. Phát callback muộn cho attempt 1; trạng thái không thay đổi.

**Không dùng `Thread.sleep(500)` để đợi actor trong unit test**: dùng coroutine test scheduler/`runCurrent` hoặc đồng bộ event queue có kiểm soát. `BleCoordinator` như bài mẫu cần inject scheduler/timeouts cho test không phải chờ 10–15 giây.

### 27.2. Những lỗi fake có thể mô phỏng

| Fake action | Event/lỗi cần phát | Hậu điều kiện |
| --- | --- | --- |
| `startScan` ném `SecurityException` | `ScanError(PERMISSION)` | Không spinner vô hạn. |
| `startScan` báo `onScanFailed` | `ScanError(PLATFORM_ERROR)` | UI cho phép thử lại có ý thức. |
| `connectGatt` trả null | `GattError(CONNECTION_ERROR)` | Link Failed và cleanup. |
| `discoverServices` trả false | `GattError(DISCOVERY_ERROR)` | Không Ready. |
| GATT connected attempt cũ | Event stale | Bỏ qua. |
| User disconnect trước khi ACK | GATT_DISCONNECTED | State đúng, close đúng attempt. |
| Permission bị thu hồi | `PermissionRevoked` | Stop scan/close link; không tự mở lại. |
| Radio off | `BluetoothTurnedOff` | RadioOff, stop/close. |
| No peers sau timeout | `ScanExpired` | Finished, danh sách rỗng; không “device broken”. |
| Reconnect attempt mới | `Connect` sau failed | ID tăng; callback cũ không làm sai. |

### 27.3. Test overflow/duplicate scan

Cho fake phát 100 advertising packets cùng peer key, state chỉ có **một dòng** cho peer đó, RSSI/lastSeen được cập nhật. Nếu phát hơn 25 peer khác nhau, reducer mẫu giới hạn `peers.take(25)`. Đây là **một chính sách UI**, không phải Android scanner chỉ tìm được 25 thiết bị.

## 28. Kiểm thử tích hợp trên Android Emulator và thiết bị

Emulator **không thay thế hoàn toàn** điện thoại + peripheral BLE thật, vì Bluetooth radio, scan, hardware, địa chỉ random hóa và GATT stack phụ thuộc cấu hình emulator. Một số emulator mới hỗ trợ các luồng Bluetooth nhất định, nhưng phải kiểm tra hỗ trợ cụ thể trước khi dùng nó làm bằng chứng E2E.

### 28.1. Ma trận môi trường

| Môi trường | Dùng kiểm tra | Hạn chế |
| --- | --- | --- |
| JVM + fake reducer/gateway | Transition và ordering. | Không có BLE OS API thật. |
| Android instrumented test | Permission helper, repository, lifecycle, UI. | Cần thiết bị/emulator hỗ trợ API liên quan. |
| Emulator có Bluetooth mô phỏng/hardware phù hợp | Một số đường scan/GATT. | Không mặc định tương đương RF thật. |
| Điện thoại A + peripheral BLE thật | Scan, RSSI, connect/discover, disconnect, khoảng cách. | Kết quả phụ thuộc firmware/điện thoại/điều kiện RF. |
| Hai peripheral cùng service UUID | Lọc, lựa chọn device, đổi thiết bị/race. | Cần hai thiết bị test hoặc peripheral simulator hợp lệ. |
| Android API 30, 31, 34, 36/37 nếu có | Permission, target, background khác nhau. | Không suy luận mọi OS từ một máy. |

### 28.2. Dụng cụ quan sát

- Logcat chỉ ghi **state transition, mã lỗi, runId/attempt đã làm mờ**.
- Android Studio Profiler để đo CPU/RAM/energy phù hợp.
- Bluetooth HCI snoop log **chỉ bật trong môi trường QA được phép** khi cần phân tích packet, vì có thể chứa dữ liệu nhạy cảm.
- Fake peripheral/firmware test với service/characteristic đúng hợp đồng và payload giả.
- Test script có điểm dừng/timeout rõ, không quét liên tục để “mong bắt được”.

### 28.3. Không dùng MAC thật trong báo cáo công khai

Nếu lỗi chỉ xuất hiện với một thiết bị, log nên dùng **testDevice-A** hoặc hashed/opaque ID có chính sách bảo vệ. Một địa chỉ BLE, tên thiết bị và vị trí quét có thể nhạy cảm tùy bối cảnh.

## 29. Ma trận 36 tình huống quét–kết nối–mất kết nối

Các ca dưới đây **độc lập**, trừ khi mô tả một chuỗi trong chính ca đó. Sử dụng giả định scan window 10 giây, connect timeout 15 giây, một link chủ động.

| Mã | Điều kiện | Hành động | Kết quả mong đợi |
| --- | --- | --- | --- |
| **BLE-01** | Không có BLE hardware. | Mở màn hình. | Availability Unsupported; không startScan. |
| **BLE-02** | Chưa cho Nearby devices. | Bấm Quét. | PermissionNeeded, yêu cầu quyền; không gọi scanner. |
| **BLE-03** | User từ chối quyền. | Thử quét. | Không crash/loop; giải thích quyền. |
| **BLE-04** | Scan đang chạy. | Permission bị thu hồi. | Stop scan, trạng thái quyền, không lộ data cũ. |
| **BLE-05** | Bluetooth adapter đang tắt. | Bấm Quét. | RadioOff; yêu cầu user bật. |
| **BLE-06** | Scan đang chạy. | Bluetooth tắt. | Stop scan, đóng link nếu có. |
| **BLE-07** | Ready, peripheral quảng bá UUID đúng. | Quét. | Scanning → PeerSeen. |
| **BLE-08** | Peripheral không quảng bá. | Quét 10 giây. | Finished, 0 peer; không tự coi stack lỗi. |
| **BLE-09** | Peripheral không đưa service UUID vào adv. | ScanFilter theo UUID. | Có thể không thấy; chẩn đoán filter. |
| **BLE-10** | `neverForLocation` và beacon bị lọc. | Scan. | Giải thích giới hạn, không tự tăng quyền. |
| **BLE-11** | Peer gửi 50 adv packets. | ScanCallback nhận. | UI có một dòng, cập nhật RSSI. |
| **BLE-12** | Hai peer trùng tên. | Scan/choose. | Phân biệt bằng key phiên, không chỉ label. |
| **BLE-13** | User bấm Stop ở giây 3. | StopScan. | Scan Finished, callback muộn bị bỏ. |
| **BLE-14** | Scan run 1 đã dừng, run 2 bắt đầu. | PeerSeen run 1 đến muộn. | Không thêm vào danh sách run 2. |
| **BLE-15** | Có peer A. | User chọn A. | StopScan trước effect Connect(A). |
| **BLE-16** | connectGatt trả handle. | Chưa có callback. | Vẫn Connecting, không hiện Ready. |
| **BLE-17** | `STATE_CONNECTED+GATT_SUCCESS`. | Callback GATT. | DiscoveringServices, gọi discoverServices. |
| **BLE-18** | GATT_CONNECTED nhưng status lỗi. | Callback. | Failed, không discover/Ready. |
| **BLE-19** | Connected, discoverServices trả false. | Bắt đầu discovery. | Failed DISCOVERY_ERROR. |
| **BLE-20** | Services callback success, thiếu UUID. | Khám phá. | Failed UNSUPPORTED_SERVICE, close. |
| **BLE-21** | Services success, đúng service/char. | Khám phá. | Ready, cho phép read theo protocol. |
| **BLE-22** | Connecting quá 15 giây. | ConnectExpired. | Failed TIMEOUT, close GATT. |
| **BLE-23** | Link Ready A. | User Disconnect. | Disconnecting → Disconnected(USER_REQUEST), close. |
| **BLE-24** | Link Ready A, peripheral mất điện. | GATT disconnected. | Disconnected(LINK_LOST), không báo user bấm ngắt. |
| **BLE-25** | Link Ready A, radio tắt. | System state change. | RadioOff, link đóng. |
| **BLE-26** | Attempt 1 thất bại, attempt 2 đang Connecting. | Callback Connected(1). | Bỏ event stale; attempt 2 không Ready. |
| **BLE-27** | Attempt 2 Ready, old disconnect(1). | Callback cũ. | Không đóng/đổi trạng thái attempt 2. |
| **BLE-28** | User rời màn hình BLE. | End session. | Scanner/GATT cleanup theo owner lifecycle. |
| **BLE-29** | App process bị kill. | Mở lại app. | Không giữ object GATT RAM; UI hiển thị trạng thái thực. |
| **BLE-30** | Link Ready, Internet offline. | Nhận payload hợp lệ. | Room commit `pendingSync=true`, không chờ server. |
| **BLE-31** | Room đã commit, BLE mất. | Kiểm tra note. | Note vẫn tồn tại, WorkManager sync riêng. |
| **BLE-32** | A logout, B login, callback cũ A tới. | GATT payload. | Không ghi vào note của B. |
| **BLE-33** | Payload hỏng/quá giới hạn. | Receive. | Không ghi, báo protocol validation. |
| **BLE-34** | Connect lỗi tạm thời. | Retry 3 lần theo policy. | Có backoff, dừng sau limit/user cancel. |
| **BLE-35** | User chọn peripheral không tương thích. | GATT discovery. | Không ép Ready hoặc tự đọc characteristic khác. |
| **BLE-36** | App background cần connection lâu. | Đánh giá thiết kế. | Chọn CDM/FGS theo policy; không loop scan vô tận. |

### 29.1. Phân nhóm test

- **Reducer unit test:** BLE-02/04–06/08/11/13–15/16–18/20–27/34.
- **Fake gateway integration:** BLE-07/09/10/15–23/26–27/33.
- **Android permission/lifecycle:** BLE-01–06/28–29/36.
- **BLE thật (điện thoại + phụ kiện):** BLE-07–10/15–25/30–31/35.
- **Room/WorkManager test:** BLE-30–33.
- **Privacy/security test:** BLE-03/04/12/27/32/33.

Các nhóm **không loại trừ lẫn nhau**. Một test reducer PASS không thể chứng minh scan thực sự nhìn thấy peripheral.

## 30. Bài thực hành: mô hình hai lần thử kết nối độc lập

### 30.1. Dữ liệu fixture

| Yếu tố | Giá trị |
| --- | --- |
| Account app | `user-a`. |
| Peripheral A | `peer-a`, label `Bút ghi A`, RSSI giả định `-55 dBm`. |
| Peripheral B | `peer-b`, label `Bút ghi B`, RSSI giả định `-69 dBm`. |
| Service UUID | `12345678-1234-5678-1234-56789abcdef0`. |
| Characteristic UUID | `12345678-1234-5678-1234-56789abcdef1`. |
| Scan run ban đầu | **1**. |
| Scan timeout | **10 giây**. |
| Kết nối attempt đầu | **1**. |
| Kết nối attempt tiếp | **2**. |
| Connect timeout | **15 giây**. |
| Payload hợp lệ | `Bản ghi thiết bị #17`. |
| Ghi chú tạo | `note-ble-17`, owner `user-a`, `pendingSync=true`. |

Các giá trị thời gian là ngưỡng **do bài đặt ra**, không phải Android guarantee. RSSI chỉ dùng để quan sát/sắp xếp, không suy ra khoảng cách chính xác.

### 30.2. Kịch bản A — Quét và kết nối thành công

1. Cho quyền Nearby devices hoặc quyền legacy/location đúng OS.
2. Đảm bảo BLE radio bật.
3. User bấm Quét, state `Scanning(runId=1)`.
4. Fake phát hai `PeerSeen` cho A/B, không duplicate.
5. User chọn A; scanner dừng, `Connecting(peer-a, attempt=1)`.
6. Callback `GattConnected(1)` với GATT_SUCCESS.
7. State `DiscoveringServices(peer-a,1)`, gọi `discoverServices`.
8. Callback `ServicesDiscovered(1,true)`; state `Ready(peer-a,1)`.
9. Nhận và validate payload giả; lưu note `note-ble-17` vào Room.
10. User bấm Disconnect; state `Disconnecting`; callback disconnected; `close(1)`.
11. Sau ngắt, note trong Room vẫn tồn tại và `pendingSync=true`.
12. Không gọi API cloud nếu đang offline chỉ để báo “Đã lưu”.

**PASS:** state đúng thứ tự, scanner/GATT resources được giải phóng, note chỉ được tạo sau payload hợp lệ và Room commit.

### 30.3. Kịch bản B — Callback cũ và mất kết nối

1. Scan tìm A/B; user chọn A attempt 1.
2. Không có callback connect đúng hạn; phát `ConnectExpired(1)`.
3. Link thành `Failed(CONNECTION_TIMEOUT)`; close GATT 1.
4. User chọn B; tạo attempt 2.
5. **Sau đó callback `GattConnected(1)` tới muộn**.
6. Reducer không thay đổi link attempt 2, không gọi discover cho A.
7. Nhận `GattConnected(2)` và discovery thành công; state Ready(B,2).
8. Callback `GattDisconnected(1)` tới muộn → không làm mất B.
9. Peripheral B tắt, callback `GattDisconnected(2)` → Disconnected(LINK_LOST), close GATT 2.
10. Không retry tự động vô hạn; hiển thị thử lại rõ.

**PASS:** callback từ attempt 1 không làm sai state attempt 2; resource cleanup đóng đúng đối tượng.

### 30.4. Kịch bản C — Quyền hoặc radio thay đổi

1. Start scan run 1.
2. Giả lập Bluetooth adapter off hoặc permission revoked.
3. Coordinator chuyển availability phù hợp.
4. Scanner stop và các thao tác mới bị chặn.
5. UI thông báo đúng nguyên nhân; không giả lập “cần tới gần thiết bị” khi thực tế quyền bị từ chối.
6. User cấp quyền/bật Bluetooth lại qua UI.
7. **Chỉ** sau khi availability được refresh thành Ready và user yêu cầu quét, tạo scan run mới.
8. Event cũ từ run 1 không thêm peer vào run mới.

**PASS:** không crash, không tiếp tục truy cập API khi thiếu permission, không tự xin quyền vô hạn.

### 30.5. Kịch bản D — BLE offline không liên quan Internet

1. User A đã xác thực hợp lệ.
2. Tắt Wi‑Fi và dữ liệu di động nhưng để Bluetooth bật.
3. Kết nối peripheral qua BLE.
4. Nhận payload `Bản ghi thiết bị #17`.
5. Lưu note `note-ble-17` vào Room, `pendingSync=true`.
6. Disconnect và mở lại danh sách note.
7. Note vẫn còn dù không có Internet.
8. WorkManager sync chờ mạng; khi có ACK hợp lệ mới đổi pending.
9. Nếu B đăng nhập trước khi sync, không upload note A bằng token B.

**PASS:** không mất dữ liệu khi mất BLE hoặc Internet; quyền theo account và flow sync tách bạch.

### 30.6. Phiếu báo cáo

| Tiêu chí | Kết quả mong đợi | Quan sát thực | PASS/FAIL/NOT RUN |
| --- | --- | --- | --- |
| Runtime permission | Đúng OS/target | [Điền] | [Điền] |
| Scan window 10s | Hết hạn/dừng đúng run | [Điền] | [Điền] |
| Dedupe peer A/B | Mỗi peer một dòng | [Điền] | [Điền] |
| Scan → Connect | Stop scan trước connect | [Điền] | [Điền] |
| Connected → Discovering | Không Ready sớm | [Điền] | [Điền] |
| Services matched | Mới Ready | [Điền] | [Điền] |
| Timeout attempt 1 | Failed và close | [Điền] | [Điền] |
| Stale connected(1) | Không làm sai attempt 2 | [Điền] | [Điền] |
| User disconnect | USER_REQUEST + close | [Điền] | [Điền] |
| Peripheral lost | LINK_LOST + close | [Điền] | [Điền] |
| Radio/permission revoked | Stop/close, UI rõ | [Điền] | [Điền] |
| Room payload note | note-ble-17 saved | [Điền] | [Điền] |
| Internet offline | Vẫn lưu local | [Điền] | [Điền] |
| User A→B | Không ghi/sync chéo | [Điền] | [Điền] |
| Resource cleanup | Không giữ GATT cũ | [Điền] | [Điền] |
| BLE thật trên thiết bị | Quan sát scan/connect/disconnect | [Điền] | [Điền] |

Không tự điền PASS cho test chưa chạy. Nếu emulator không hỗ trợ BLE, ghi **NOT RUN (HARDWARE_UNAVAILABLE)** thay vì dựng số đo giả.

## 31. Những lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
| --- | --- | --- |
| Android 12+ quét báo SecurityException. | Thiếu `BLUETOOTH_SCAN` hoặc user chưa cấp. | Manifest + runtime permission. |
| Connect báo SecurityException. | Thiếu `BLUETOOTH_CONNECT` hoặc vừa revoke. | Recheck trước call; catch. |
| Scan Android 10/11 không có kết quả. | Location permission/service hoặc filter. | Fine location policy và system settings. |
| `neverForLocation` làm mất beacon. | Một số beacon bị lọc. | Kiểm tra mục đích location, không dùng bypass mù. |
| Quét không thấy thiết bị Classic. | Dùng BLE scan cho BR/EDR. | Chọn đúng API/profile. |
| Quét liên tục làm hao pin. | Không có timeout/stop. | Dừng sau cửa sổ hữu hạn. |
| List hiện hàng trăm dòng cùng thiết bị. | Không dedupe advertising. | Dedupe theo key của phiên scan. |
| Địa chỉ đổi khiến mất thiết bị đã lưu. | BLE privacy address rotation. | Association/protocol identity, không tin MAC bất biến. |
| Click Connect nhưng UI báo Ready ngay. | Đồng nhất return của connectGatt với callback success. | Đợi GATT_CONNECTED + service discovery. |
| GATT connected nhưng read fail. | Chưa có service/characteristic hoặc permission/properties. | Đợi discovery và validate. |
| ServicesDiscovered status lỗi vẫn Ready. | Không xét status. | Nhánh Failed(DISCOVERY_ERROR). |
| GATT status lỗi vẫn Connected. | Chỉ xem newState. | Kiểm tra cả status. |
| Không thấy callback connect mà spinner vĩnh viễn. | Thiếu timeout. | ConnectExpired theo attempt. |
| Callback A tới sau khi đã chọn B. | Không có attempt ID. | Thêm generation và guard. |
| Ngắt kết nối xong vẫn bị rò handle. | Không gọi close. | Idempotent close theo attempt. |
| User bấm Disconnect nhưng UI báo mất sóng. | Không ghi state Disconnecting. | Phân biệt USER_REQUEST. |
| Out-of-range bị báo “Bluetooth tắt”. | Gán mọi disconnect thành RadioOff. | Kiểm tra system adapter state riêng. |
| Service UUID đúng nhưng nhận thiết bị giả. | Nhầm UUID với xác thực. | Pairing/app-level auth theo threat model. |
| BLE payload lưu vào tài khoản B sau logout A. | Callback cũ thiếu session guard. | Generation + owner check trước Room commit. |
| Internet mất, note BLE không lưu. | Lưu sau khi API server trả success. | Room-first, sync WorkManager sau. |
| UI bị đơ khi scan. | Block main thread/đợi callback sync. | Callback→Flow, tránh I/O dài ở main. |
| Quét khi app background bị giới hạn. | Không có owner/FGS/CDM hợp lệ. | Chọn đúng background architecture. |
| Retry kết nối liên tục. | Không có limit/backoff/cancel. | 3 lần mẫu, ngắt khi user hủy. |
| Hai GATT command xung đột. | Gửi read/write đồng thời. | Serialize GATT operations. |
| onCharacteristicChanged không báo data. | Chỉ setCharacteristicNotification, quên CCCD. | Thực hiện subscribe theo protocol. |
| HCI log lộ địa chỉ/payload. | Logging quá mức. | Bảo vệ log, dùng fixture. |
| Unit test PASS nhưng BLE thật lỗi. | Fake chưa cover OEM/RF/GATT. | E2E thiết bị thật + matrix. |

### 31.1. Thứ tự chẩn đoán

1. Thiết bị có BLE support không?
2. OS/target SDK là bao nhiêu?
3. Runtime permissions đã granted ở **thời điểm gọi** chưa?
4. Radio đang ON hay OFF?
5. Peripheral có advertising đúng không?
6. `neverForLocation`/filter có lọc nhầm không?
7. Scanner đã start và stop với đúng callback/runId chưa?
8. Có lỗi `onScanFailed` hay chỉ không thấy thiết bị?
9. UI có dedupe và giữ đúng peerKey không?
10. Gateway resolve peerKey tới device đúng phiên chưa?
11. `connectGatt` có trả handle hay lỗi ngay?
12. Callback `status` và `newState` là gì?
13. Đã gọi `discoverServices` và chờ callback chưa?
14. Có service/characteristic UUID đúng không?
15. Có đang chờ pairing/bonding/permission đặc biệt không?
16. Attempt cũ có thể đang gọi callback muộn không?
17. Timeout và retry có bị hủy khi user rời màn hình không?
18. GATT đã được close khi kết thúc chưa?
19. Payload đã validate và Room commit chưa?
20. Internet/WorkManager có bị nhầm là điều kiện để lưu BLE không?
21. Sau logout, callback cũ có bị từ chối theo account không?
22. Kết luận được chứng minh bởi fake test hay thiết bị thật?

## 32. Tự kiểm tra kiến thức

1. BLE scan và GATT connect khác nhau ở đâu?
2. Tìm thấy một quảng bá có nghĩa thiết bị đã được xác thực không?
3. Bluetooth Classic dùng `BluetoothLeScanner` hay API discovery khác?
4. Vì sao không dùng một `isConnected` cho tất cả trạng thái?
5. Availability Ready có đồng nghĩa GATT Ready không?
6. Scanning kết thúc không tìm thấy peer có phải lỗi không?
7. `runId` và `attempt` dùng để làm gì?
8. Vì sao phải dừng scan khi bắt đầu connect?
9. Vì sao không quét LOW_LATENCY vô hạn?
10. `RSSI=-55 dBm` có chứng minh thiết bị ở khoảng cách X mét không?
11. BLE privacy address rotation ảnh hưởng lưu MAC thế nào?
12. `BLUETOOTH_SCAN` và `BLUETOOTH_CONNECT` khác nhau ở đâu?
13. Android 10/11 foreground scan thường cần quyền nào?
14. `neverForLocation` được dùng khi nào?
15. Vì sao không cần `BLUETOOTH_ADVERTISE` cho BLE central chỉ quét/connect?
16. connectGatt trả BluetoothGatt có nghĩa kết nối xong không?
17. `onConnectionStateChange` có hai thông tin status/newState để làm gì?
18. `discoverServices()` trả true có nghĩa đã có service UUID không?
19. Khi nào app có thể chuyển `Ready`?
20. Nếu service UUID không tồn tại, nên làm gì?
21. Khi mất liên kết, có thể khẳng định do ngoài vùng phủ không?
22. `disconnect()` và `close()` khác nhau thế nào?
23. Vì sao phải close đúng attempt?
24. Khi nào retry có thể hợp lý và vì sao phải giới hạn?
25. `autoConnect=true` có giống một lần connect trực tiếp 15 giây không?
26. Vì sao callback phải được serialize qua coordinator?
27. `StateFlow` thuộc UI hay BluetoothGatt object?
28. Khi ViewModel bị clear, resource cleanup phải do ai sở hữu?
29. `CompanionDeviceManager` có tự kết nối GATT không?
30. Duy trì kết nối background lâu cần cân nhắc gì?
31. WorkManager có phù hợp giữ BLE scan liên tục không?
32. GATT notifications có cần subscribe theo protocol không?
33. Bonding có tự làm peripheral đáng tin tuyệt đối không?
34. Room còn ghi chú khi BLE disconnect không?
35. Internet offline có ngăn app lưu payload BLE local không?
36. Nếu user B login, callback cũ A có thể tự lưu vào note B không?
37. Test reducer có chứng minh radio/stack thật hoạt động không?
38. Test trên emulator có thay thế mọi thiết bị BLE thật không?
39. Khi permission revoked trong scan, app nên làm gì?
40. Một bản báo cáo nào là trung thực nếu ca BLE E2E chưa chạy?

### 32.1. Đáp án ngắn

1. Scan nghe advertising; connect tạo GATT link.
2. Không, quảng bá có thể giả/trùng.
3. Discovery/profile APIs khác.
4. Không biểu diễn quét, discovery, lỗi và disconnect.
5. Không, chỉ radio/permission sẵn sàng.
6. Không; Finished + danh sách rỗng là hợp lệ.
7. Nhận diện phiên thao tác, bỏ callback muộn.
8. Tiết kiệm pin, giảm cạnh tranh và quản lý một phiên rõ.
9. Hao pin, scheduler và platform giới hạn.
10. Không; RSSI không là thước đo mét đáng tin.
11. Không xem MAC scan là ID bất biến lâu dài.
12. Một quyền quét, một quyền giao tiếp/kết nối.
13. ACCESS_FINE_LOCATION cùng quyền legacy theo OS/target.
14. Chỉ khi chắc chắn không suy ra vị trí; có thể lọc beacon.
15. Không ở vai trò advertiser/peripheral.
16. Không, chờ callback.
17. Status operation và trạng thái link.
18. Không, mới khởi động yêu cầu.
19. Sau callback success và service/characteristic hợp lệ.
20. Failed(UNSUPPORTED_SERVICE), close/giải thích.
21. Không, có thể nhiễu RF/power/stack.
22. Ngắt liên kết vs giải phóng GATT client.
23. Callback cũ không được close attempt mới.
24. Lỗi tạm thời, backoff/limit và quyền user.
25. Không, autoconnect có chiến lược chờ riêng.
26. Tránh race/out-of-order state.
27. StateFlow phơi state nhỏ cho UI; GATT ở gateway.
28. Connection/session owner phải cleanup rõ, kể cả khi scope bị cancel.
29. Không, chỉ association/discovery hỗ trợ.
30. CDM/FGS `connectedDevice`, giới hạn background, pin.
31. Không khuyến nghị loop scan vô hạn.
32. Có, theo CCCD/properties.
33. Không; cần security/protocol phù hợp.
34. Có nếu đã Room commit.
35. Không, local-first.
36. Không được; phải guard session/attempt/account.
37. Không, chỉ logic thuần.
38. Không, cần test trên điện thoại/peripheral thật.
39. Dừng scan, đóng session và xin lại quyền qua UI.
40. Ghi **NOT RUN**, lý do và fixture cần thiết.

## 33. Ghi nhớ

- **Quét, GATT connect, service discovery và đọc dữ liệu là các bước khác nhau**. `BluetoothProfile.STATE_CONNECTED` chưa đủ để UI báo Ready.
- **Dùng state machine rõ ràng** thay vì một boolean. Phân biệt availability, scan phase và link phase.
- **Gắn `runId`/`attempt` cho callback**; bỏ sự kiện đến muộn và chỉ close GATT đúng phiên.
- **Permissions và radio thay đổi được khi app đang chạy**; kiểm tra trước mỗi platform call và xử lý từ chối an toàn.
- **Android 12+ dùng Nearby devices permissions** theo hành động; legacy location scan và `neverForLocation` phải phù hợp mục đích.
- **Quét phải hữu hạn và tiết kiệm pin**; filter service UUID không chứng minh peripheral không có nếu không thấy.
- **Kết nối có thể lỗi/timeout**; retry có giới hạn, không tự quét hoặc reconnect vô tận.
- **User disconnect khác link lost**; luôn quản lý `disconnect()`/`close()` và timeout cleanup.
- **`BluetoothGatt` thuộc gateway/session owner**, không được serialize vào ViewModel/Room hoặc tạo lại trong Composable mỗi lần recompose.
- **CompanionDeviceManager hỗ trợ association, không tự connect GATT**. Kết nối nền lâu phải theo background rules và owner rõ.
- **BLE có thể hoạt động khi Internet offline**; payload hợp lệ được lưu Room trước, WorkManager đồng bộ cloud riêng.
- **Không tin quảng bá/UUID/MAC như cơ chế xác thực tuyệt đối**; bảo vệ dữ liệu, quyền riêng tư và account.
- **Unit test reducer chỉ chứng minh logic**, E2E trên thiết bị/peripheral mới kiểm tra RF/GATT stack thực.
- **Chưa chạy test phải báo NOT RUN**, không bịa kết quả hoặc tuyên bố hệ thống đã hoạt động.

### Tài liệu tham khảo chính thức

- [Android Developers — Bluetooth overview](https://developer.android.com/develop/connectivity/bluetooth).
- [Android Developers — Bluetooth permissions](https://developer.android.com/develop/connectivity/bluetooth/bt-permissions).
- [Android Developers — Find BLE devices](https://developer.android.com/develop/connectivity/bluetooth/ble/find-ble-devices).
- [Android Developers — Connect to a GATT server](https://developer.android.com/develop/connectivity/bluetooth/ble/connect-gatt-server).
- [Android Developers — Transfer BLE data](https://developer.android.com/develop/connectivity/bluetooth/ble/transfer-ble-data).
- [Android Developers — BLE in the background](https://developer.android.com/develop/connectivity/bluetooth/ble/background).
- [Android Developers — Companion device pairing](https://developer.android.com/develop/connectivity/bluetooth/companion-device-pairing).
- [Android Developers — BluetoothDevice API (API 37 connectGatt changes)](https://developer.android.com/reference/android/bluetooth/BluetoothDevice).
- [Android Developers — BluetoothGattCallback API](https://developer.android.com/reference/android/bluetooth/BluetoothGattCallback).
- [Android Developers — BluetoothLeScanner API](https://developer.android.com/reference/android/bluetooth/le/BluetoothLeScanner).
- [Android Developers — ScanCallback API](https://developer.android.com/reference/android/bluetooth/le/ScanCallback).
- [Android Developers — Foreground service types](https://developer.android.com/develop/background-work/services/fgs/service-types).
- [Android Developers — App architecture state holders](https://developer.android.com/topic/architecture/ui-layer/stateholders).
- [Android Developers — Kotlin Flow in Android](https://developer.android.com/kotlin/flow).
- [Android Developers — Room database](https://developer.android.com/training/data-storage/room).
- [Android Developers — Offline-first data layer](https://developer.android.com/topic/architecture/data-layer/offline-first).
- [Android Developers — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager).
- [Android Developers — Test Android apps](https://developer.android.com/training/testing).
