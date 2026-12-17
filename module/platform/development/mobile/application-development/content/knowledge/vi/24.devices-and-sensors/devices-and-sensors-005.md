# Kết nối, ngắt kết nối và khôi phục phiên với thiết bị ngoại vi

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **phát hiện thiết bị (discovery)**, **kết nối vật lý**, **ghép đôi/bonding**, **xác thực thiết bị**, **khám phá dịch vụ**, **đăng ký nhận dữ liệu** và **phiên nghiệp vụ sẵn sàng**.
2. Thiết kế state machine kết nối có điều kiện chuyển trạng thái, timeout, lý do ngắt và cơ chế khôi phục sau lỗi.
3. Đánh giá khi nào dùng **Bluetooth Low Energy (BLE/GATT)**, Bluetooth Classic, USB hoặc Wi‑Fi/local network cho một thiết bị ngoại vi.
4. Xây dựng vòng đời **scan → connect → discover → subscribe → handshake → ready → disconnect/reconnect** trên Android bằng SDK Bluetooth.
5. Hiểu **Bluetooth permissions** theo Android/target SDK, giải phóng `BluetoothGatt`, xử lý callback bất đồng bộ, MTU và tác vụ nền.
6. Sử dụng **CoreBluetooth** trên iOS, xử lý trạng thái `CBCentralManager`, `CBPeripheral`, delegate callbacks, bảo vệ kết nối và state preservation/restoration khi phù hợp.
7. Không nhầm thiết bị **đã từng gặp** với thiết bị **đã được xác minh**; hiểu địa chỉ BLE ngẫu nhiên, identifier platform và xác thực ở tầng ứng dụng.
8. Dùng **generation token, operation ID và command queue** ngăn callback cũ, lệnh trùng và lỗi ghi dữ liệu vào sai phiên.
9. Thiết kế reconnect theo **backoff/jitter**, giới hạn thời gian và nhu cầu thực tế, không scan vô hạn hoặc hao pin.
10. Phối hợp kết nối với **foreground/background, app restart, khóa máy, mất quyền, đổi tài khoản và đồng bộ ngoại tuyến**.
11. Viết logic mẫu Kotlin/Swift cùng bảng lỗi, sơ đồ luồng, phương án bảo mật, 54 ca kiểm thử và checklist phát hành.
12. Định nghĩa rõ **khả năng khôi phục phiên** theo thiết bị và OS: ứng dụng có thể tiếp tục ý định đã lưu, nhưng **không thể hứa radio link luôn được duy trì**.

**Phạm vi:** Bài thuộc chương **Thiết bị và cảm biến** của mô-đun **MOBILE_APPLICATION_DEVELOPMENT**. Mô-đun tập trung vào thiết kế, kiểm thử, phát hành ứng dụng Android/iOS, làm việc với SDK gốc, vòng đời, quyền truy cập, lưu trữ ngoại tuyến và tác vụ nền; đồng thời đánh giá giải pháp đa nền tảng khi thích hợp. Không có ghi chú đặc biệt bổ sung.

**Ứng dụng xuyên suốt — FieldReports:** Một nhân viên dùng máy đo nhiệt độ/độ ẩm BLE giả định tên **Meter M7** để đưa số đo vào biên bản hiện trường **R-104**. Thiết bị có một service GATT của nhà sản xuất, một characteristic nhận số đo bằng notification, một characteristic điều khiển và một characteristic phản hồi ACK. Người dùng có thể mất sóng, tắt Bluetooth, đi ra khỏi vùng phủ, khóa màn hình, đổi tài khoản hoặc thay máy đo giữa chừng. UUID service/characteristic và cấu trúc frame trong bài là **ví dụ**, phải thay bằng specification của thiết bị thật.

**Nguyên tắc cốt lõi:** `CONNECTED` ở tầng radio **không đồng nghĩa** `READY` ở tầng ứng dụng; `READY` **không đồng nghĩa** dữ liệu đã được server xác nhận. Mỗi tầng phải có trạng thái và bằng chứng riêng.

## 1. Tình huống: màn hình báo “Đã kết nối” nhưng không có số đo

Người dùng chọn Meter M7, điện thoại báo kết nối BLE thành công, nhưng:

- Characteristic số đo chưa được discover.
- Client chưa đăng ký notification/indication qua descriptor CCCD.
- Thiết bị vừa reboot, calibration/configuration khác trước.
- Callback của máy đo cũ đến sau khi người dùng chuyển sang máy khác.
- Thiết bị đòi handshake/xác thực ở application protocol trước khi gửi dữ liệu.
- App đã restore bản ghi “connected” từ local DB, trong khi radio thực tế chưa kết nối.

Nếu UI chỉ dựa vào `BluetoothGattCallback.onConnectionStateChange(CONNECTED)` hoặc `centralManager(_:didConnect:)` để hiện “Đã sẵn sàng đo”, người dùng có thể tưởng số đo được ghi an toàn trong khi chưa hề có dữ liệu hợp lệ.

**Kết quả mong muốn:** UI phân biệt “Đang kết nối”, “Đang chuẩn bị”, “Sẵn sàng đo”, “Mất kết nối”, “Đang thử kết nối lại”, “Cần chọn/xác minh thiết bị” và “Đã lưu số đo trên điện thoại”. Đừng dùng một biến Boolean `isConnected` cho mọi nghĩa đó.

## 2. Phân biệt các lớp phiên

| Khái niệm | Bằng chứng điển hình | Không chứng minh |
| --- | --- | --- |
| **Discovered** | Tìm thấy advertisement/scan result | Thiết bị đúng người dùng cần |
| **OS association** | Companion association hoặc platform record | BLE GATT đang kết nối |
| **Paired/bonded** | OS có pairing/bond material | GATT đang online hoặc đúng tenant |
| **Transport connected** | GATT/stream socket connection callback | Services/handshake đã sẵn sàng |
| **Services discovered** | Tìm thấy service/characteristics cần dùng | Notifications đã bật hoặc đã xác thực app |
| **Subscribed** | Hoàn thành CCCD/configuration theo protocol | Dữ liệu hợp lệ đã đến |
| **App-authenticated** | Challenge/response hoặc cơ chế trust đã xác minh | Permission server cho ghi báo cáo |
| **Application READY** | Tất cả điều kiện protocol thỏa | Số đo đã được commit local/server |
| **Local saved** | Transaction local chứa sample/report thành công | Server đã nhận |
| **Remote synced** | Backend xác nhận đúng account/report | Radio link vẫn kết nối |

**Ba phiên độc lập:**

1. **Device transport session:** đường truyền Bluetooth/USB/Wi‑Fi và trạng thái protocol.
2. **User/account session:** người dùng, tenant, quyền đọc/ghi báo cáo.
3. **Sync session:** dữ liệu đã lưu local, operation trong outbox và kết quả backend.

Không để sự thay đổi của một phiên âm thầm thay danh tính hoặc trạng thái của phiên còn lại.

## 3. Chọn công nghệ kết nối theo thiết bị và nghiệp vụ

| Công nghệ | Phù hợp khi | Rủi ro/lưu ý |
| --- | --- | --- |
| **BLE GATT** | Sensor tiêu thụ năng lượng thấp, dữ liệu nhỏ, characteristic/notification | Hạn chế tốc độ, MTU, radio interference, kết nối nền chịu OS policy |
| **Bluetooth Classic / RFCOMM** | Thiết bị dùng serial profile hoặc streaming liên tục theo profile | Hỗ trợ/profile khác giữa Android/iOS; không mặc định iOS mở generic RFCOMM |
| **USB host/accessory Android** | Thiết bị có cáp, cần độ ổn định/băng thông | USB permission, detach, nguồn điện, giao thức USB |
| **iOS ExternalAccessory** | Thiết bị/phụ kiện theo giao thức được iOS hỗ trợ và điều kiện MFi/protocol tương ứng | Không coi là API đọc tùy ý mọi thiết bị USB serial |
| **Wi‑Fi/local network** | Sensor gateway, thiết bị có IP, dữ liệu lớn | Discovery, local-network permission iOS, TLS và network changes |
| **Network/cloud gateway** | Device kết nối backend, app chỉ xem dữ liệu qua server | Không phải kết nối trực tiếp; phụ thuộc backend AuthN/AuthZ |

**Câu hỏi chọn giao thức:** Thiết bị cung cấp giao thức nào? Cần đọc một mẫu/giây hay stream lớn? Có cần chạy khi khóa màn hình? Có hỗ trợ encryption/firmware protocol? Thiết bị được dùng trên Android và iOS thật hay chỉ một nền tảng?

**Không chọn BLE chỉ vì “mọi điện thoại có Bluetooth”.** Hardware, OS restrictions, firmware, background behavior và profile support quyết định khả năng thực tế.

## 4. Mô hình giao tiếp BLE cần hiểu đúng

Trong ví dụ FieldReports:

- **Peripheral:** Meter M7 phát BLE advertisements và cung cấp GATT service.
- **Central:** Ứng dụng Android/iOS quét, phát hiện và kết nối.
- **GATT service:** nhóm chức năng của sensor.
- **Characteristic:** thuộc tính có quyền read/write/notify/indicate theo đặc tả thiết bị.
- **Descriptor:** cấu hình liên quan characteristic, ví dụ **Client Characteristic Configuration Descriptor — CCCD**.
- **Notification/indication:** dữ liệu thiết bị gửi cho client theo cơ chế GATT, không đồng nghĩa business ACK.
- **Pairing/bonding:** thiết lập/bảo lưu bảo vệ liên kết theo BLE, khác app-level authentication.
- **MTU:** giới hạn kích thước protocol data unit; không phải kích thước business message vô hạn.

~~~mermaid
flowchart LR
    APP["FieldReports Central"] --> SCAN["Scan advertisement"]
    SCAN --> GATT["GATT connection"]
    GATT --> SRV["Service discovery"]
    SRV --> CHAR["Characteristics: data / control / ack"]
    CHAR --> CCCD["Configure notification/indication"]
    CCCD --> AUTH["App handshake + device identity"]
    AUTH --> READY["Measurement session READY"]
    READY --> STORE["Validate sample → local DB"]
    STORE --> SYNC["Outbox → server AuthZ"]
~~~

**Không dựa vào tên quảng cáo “Meter M7” làm chứng cứ danh tính.** Thiết bị giả có thể phát cùng tên, và nhiều máy cùng model có thể trùng tên.

## 5. State machine kết nối đề xuất

~~~mermaid
stateDiagram-v2
    [*] --> IDLE
    IDLE --> CHECKING: User chọn thiết bị
    CHECKING --> BLOCKED: Radio/permission/capability thiếu
    CHECKING --> SCANNING: Preconditions OK
    SCANNING --> CONNECTING: Match candidate
    SCANNING --> NOT_FOUND: Scan timeout
    CONNECTING --> DISCOVERING: Transport connected
    CONNECTING --> BACKOFF: Connect fail / timeout
    DISCOVERING --> SUBSCRIBING: Required GATT service found
    DISCOVERING --> INCOMPATIBLE: Service/firmware mismatch
    SUBSCRIBING --> HANDSHAKING: CCCD/config complete
    SUBSCRIBING --> BACKOFF: GATT error
    HANDSHAKING --> READY: Identity + protocol verified
    HANDSHAKING --> UNTRUSTED: Auth/identity failed
    READY --> DEGRADED: Notifications stale / partial failure
    READY --> BACKOFF: Unexpected disconnect
    DEGRADED --> BACKOFF: Probe fails
    BACKOFF --> CHECKING: Retry budget + conditions OK
    READY --> DISCONNECTING: User chủ động ngắt
    DISCONNECTING --> IDLE: Cleanup complete
    BLOCKED --> CHECKING: User chủ động khôi phục điều kiện
    UNTRUSTED --> IDLE: Không tự retry vô hạn
    INCOMPATIBLE --> IDLE: Chọn/cập nhật thiết bị
~~~

`BACKOFF` là trạng thái **đang chờ có chủ đích**, không phải vòng `while(true)` quét liên tục. Với một số thiết bị, sau service discovery có thể cần MTU/configuration trước CCCD; thứ tự phải theo firmware protocol thực.

### 5.1. Những trạng thái cần hiển thị

| State | UI gợi ý | Có được ghi “đã có dữ liệu mới”? |
| --- | --- | --- |
| IDLE | Chưa chọn/kết nối thiết bị | Không |
| SCANNING | Đang tìm thiết bị | Không |
| CONNECTING | Đang kết nối | Không |
| DISCOVERING/SUBSCRIBING | Đang chuẩn bị thiết bị | Không |
| HANDSHAKING | Đang xác minh phiên đo | Không |
| READY | Sẵn sàng nhận số đo | Chỉ khi sample hợp lệ đã đến |
| DEGRADED | Tạm gián đoạn, dữ liệu có thể cũ | Không gắn dữ liệu cũ là mới |
| BACKOFF | Mất kết nối, sẽ thử lại | Không |
| BLOCKED/UNTRUSTED | Cần người dùng thao tác hoặc thiết bị không tin cậy | Không |
| DISCONNECTING | Đang ngắt kết nối | Không |

## 6. Transport connection khác application session

Kể cả khi OS báo connected:

1. Discovery có thể thất bại.
2. Firmware có thể thiếu service UUID được app hỗ trợ.
3. Characteristic có thể chỉ đọc, không hỗ trợ notify.
4. CCCD có thể chưa ghi thành công.
5. Sensor có thể đã đổi khóa/phiên hoặc reboot.
6. Dữ liệu có thể sai CRC/signature hoặc schema.
7. Người dùng có thể đã chuyển sang tài khoản khác.
8. Kết quả scan/connect có thể thuộc **attempt cũ**.

**Định nghĩa `READY` nên là predicate rõ ràng**, ví dụ:

~~~text
Ready =
    transportConnected
    AND requiredServicesDiscovered
    AND inputNotificationsConfigured
    AND firmwareCompatible
    AND deviceIdentityVerified
    AND protocolHandshakeFinished
    AND activeUserSessionAllowsLocalMeasurement
~~~

Nếu một thành phần thất bại, **không** đặt `READY=true` chỉ vì radio link tốt.

## 7. Bản ghi phiên được lưu khác kết nối thực tế

Khi app restart, có thể đọc:

~~~text
RememberedPeripheral:
    logicalDeviceId       = "meter-m7-site-17"
    vendor/model          = "Meter M7"
    expectedServiceUuid   = "service-uuid-from-vendor"
    verifiedIdentityRef   = opaque / key reference
    firmwareProtocol      = 2
    associationPolicy     = account A / tenant X
    autoReconnectEnabled  = true
    lastSuccessfulTime    = timestamp
    lastConfirmedConfig   = version
~~~

Đây là **thông tin hỗ trợ khôi phục**, không phải chứng cứ thiết bị đang kết nối.

Không persist:

~~~text
connected = true
sessionReady = true
~~~

rồi render “Đang đo” ngay sau cold start. Trạng thái connected/ready là **observation thời điểm hiện tại**; phải xây dựng lại từ callback, discovery, handshake và mẫu dữ liệu mới.

### 7.1. Không lưu bí mật trong preferences thông thường

Nếu protocol có khóa hoặc credential của peripheral, bảo vệ qua **Android Keystore, iOS Keychain** và mô hình encryption thích hợp. Một serial number không phải secret, nhưng vẫn có thể là dữ liệu nhạy cảm nếu liên kết với vị trí/tài khoản.

## 8. Discovery và nhận diện: tên hoặc MAC không đủ

Tìm thiết bị theo:

- GATT service UUID (khi firmware advertising có cung cấp).
- Manufacturer data hoặc service data có version/format.
- Thiết bị được người dùng chọn từ danh sách đã lọc.
- Record ghép/association được OS quản lý khi hợp lý.
- Challenge/response để xác minh đúng thiết bị sau connect.

**Không coi các tín hiệu sau là bằng chứng bảo mật độc lập:**

- Bluetooth friendly name.
- RSSI mạnh nhất.
- MAC/Bluetooth address nhìn thấy trong scan.
- Local Android `BluetoothDevice` instance.
- Apple `CBPeripheral.identifier` UUID.
- Serial do peripheral tự khai mà không có integrity/authentication.

BLE có thể dùng **random/private addresses** và privacy features khiến địa chỉ thay đổi. UUID mà CoreBluetooth trả về dùng để tham chiếu peripheral trong phạm vi iOS/platform, **không thay app-level identity/authentication** và không dùng như stable cross-device account identifier.

### 8.1. Thiết bị có thể reboot hoặc đổi firmware

Sau firmware update hoặc factory reset, service layout, protocol version, encryption keys hoặc advertisement có thể đổi. Phải phát hiện `INCOMPATIBLE`/`NEEDS_REPAIRING` thay vì lặp reconnect vô hạn.

## 9. Android permissions cho BLE

Với Android 12 (API 31) trở lên và target/contract tương ứng, nhiều thao tác BLE yêu cầu:

- `BLUETOOTH_SCAN` để quét.
- `BLUETOOTH_CONNECT` để kết nối/giao tiếp với thiết bị.
- `BLUETOOTH_ADVERTISE` nếu ứng dụng **tự phát quảng cáo BLE**, không phải mọi central app cần.

Các quyền trên thuộc nhóm **Nearby devices** với runtime flow phù hợp trên Android 12+. Ở phiên bản cũ, quyền Bluetooth và location-related scanning có yêu cầu khác nhau.

Ví dụ manifest **cho ứng dụng central không dùng scan để suy vị trí**, chỉ là skeleton:

~~~xml
<manifest xmlns:android="http://schemas.android.com/apk/res/android">
    <uses-feature
        android:name="android.hardware.bluetooth_le"
        android:required="false" />

    <uses-permission
        android:name="android.permission.BLUETOOTH"
        android:maxSdkVersion="30" />
    <uses-permission
        android:name="android.permission.BLUETOOTH_ADMIN"
        android:maxSdkVersion="30" />
    <uses-permission
        android:name="android.permission.ACCESS_FINE_LOCATION"
        android:maxSdkVersion="30" />

    <uses-permission
        android:name="android.permission.BLUETOOTH_SCAN"
        android:usesPermissionFlags="neverForLocation" />
    <uses-permission
        android:name="android.permission.BLUETOOTH_CONNECT" />
</manifest>
~~~

**Cảnh báo quan trọng về `neverForLocation`:** Chỉ sử dụng khi có thể khẳng định **không suy ra vị trí vật lý từ kết quả Bluetooth scan**; lựa chọn này có thể khiến một số BLE beacons bị lọc khỏi kết quả. Nếu tính năng có dùng scan để suy vị trí hoặc beacon proximity, phải thiết kế khai báo/quyền/location đúng chính sách và OS, không sao chép cờ trên.

**Chú ý:** Mẫu này giả định min/target SDK và chức năng cụ thể. Android Bluetooth permission model theo OS/target, location-service setting, foreground/background và thiết bị; phải kiểm tra behavior trên ma trận phiên bản triển khai. App chỉ dùng USB hoặc Wi-Fi thì không nên copy Bluetooth permissions.

## 10. Android Kotlin: xin quyền đúng lúc

Ví dụ Fragment/Activity đăng ký launcher rồi chỉ yêu cầu khi người dùng bấm “Tìm máy đo”:

~~~kotlin
import android.Manifest
import android.os.Build
import android.content.pm.PackageManager
import androidx.activity.result.contract.ActivityResultContracts
import androidx.core.content.ContextCompat

private val bluetoothPermissionLauncher =
    registerForActivityResult(
        ActivityResultContracts.RequestMultiplePermissions()
    ) { result ->
        val granted = result.values.all { it }
        if (granted) {
            beginDiscoveryAfterCheckingBluetoothState()
        } else {
            showBluetoothPermissionExplanation()
        }
    }

fun onFindMeterClicked() {
    if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.S) {
        val required = arrayOf(
            Manifest.permission.BLUETOOTH_SCAN,
            Manifest.permission.BLUETOOTH_CONNECT
        )
        val missing = required.filter {
            ContextCompat.checkSelfPermission(
                requireContext(), it
            ) != PackageManager.PERMISSION_GRANTED
        }
        if (missing.isNotEmpty()) {
            bluetoothPermissionLauncher.launch(
                missing.toTypedArray()
            )
        } else {
            beginDiscoveryAfterCheckingBluetoothState()
        }
    } else {
        // Với phiên bản cũ, kiểm tra quyền scan/location
        // và trạng thái radio theo OS/target tương ứng.
        beginLegacyDiscoveryWithPermissionChecks()
    }
}
~~~

**Mã ở trên là mảnh code trong Fragment**, cần định nghĩa các helper được gọi; không phải nguyên class chạy độc lập. Với phiên bản cũ, nếu việc quét yêu cầu runtime location, phải xin đúng quyền theo phiên bản trước khi scan. Với Android 12+ hãy kiểm tra permission đúng **thao tác cụ thể**; app có thể chỉ cần `CONNECT` để giao tiếp với thiết bị đã biết, không nhất thiết scan.

### 10.1. Quyền được cấp không có nghĩa Bluetooth đã bật

Sau khi cấp permission:

- Adapter có thể **OFF**.
- Thiết bị không hỗ trợ BLE.
- Người dùng/device policy có thể tắt radio.
- API scan/connect có thể lỗi vì giới hạn tài nguyên.
- Dịch vụ vị trí hoặc điều kiện platform có thể ảnh hưởng discovery theo OS.

Không cố bật radio âm thầm trái quy định. Hướng dẫn thao tác hệ thống theo API/permission phù hợp và có đường hủy.

## 11. Android: quét có lọc và có thời hạn

Khi scan, chọn:

- **Service UUID** hoặc filter đúng firmware nếu có.
- Scan mode phù hợp foreground/background.
- Giới hạn thời gian theo UX, ví dụ một cửa sổ 8–15 giây do sản phẩm xác định (không phải bảo đảm radio).
- Không start scan lặp nhiều lần mà không stop.
- Hiển thị trạng thái nếu adapter OFF/permission denied.
- Dừng scan khi đã chọn thiết bị hoặc màn hình không còn nhu cầu.
- Không chọn thiết bị chỉ vì tên giống hoặc RSSI cao nhất.

~~~kotlin
import android.bluetooth.le.ScanFilter
import android.bluetooth.le.ScanSettings
import android.os.ParcelUuid
import java.util.UUID

fun makeMeterFilters(serviceUuid: UUID): List<ScanFilter> =
    listOf(
        ScanFilter.Builder()
            .setServiceUuid(ParcelUuid(serviceUuid))
            .build()
    )

fun makeScanSettings(): ScanSettings =
    ScanSettings.Builder()
        .setScanMode(ScanSettings.SCAN_MODE_LOW_LATENCY)
        .build()
~~~

**Chú ý:** Low-latency scan gây hao pin nếu duy trì lâu, nên dùng cho cửa sổ người dùng đang chọn thiết bị. Code chưa gọi `BluetoothLeScanner.startScan`/`stopScan`; các lời gọi đó cần quyền đúng và callback lifecycle. Scan không tìm thấy có thể do firmware không quảng cáo UUID trong gói, advertising interval, privacy filtering hoặc thiết bị đang bận.

## 12. Android: kết nối BLE là bất đồng bộ

Trên Android, `BluetoothDevice.connectGatt(...)` trả về một đối tượng `BluetoothGatt`, nhưng quá trình kết nối **chưa hoàn tất** tại thời điểm hàm trả về. Kết quả tới qua `BluetoothGattCallback.onConnectionStateChange`.

Luồng đúng:

~~~mermaid
sequenceDiagram
    participant UI as Screen
    participant M as Connection manager
    participant G as BluetoothGatt
    participant D as Meter M7
    UI->>M: connect(meter, attemptId)
    M->>G: connectGatt(autoConnect=false)
    G-->>M: BluetoothGatt handle
    G->>D: Establish link (async)
    D-->>G: Link event
    G-->>M: onConnectionStateChange(CONNECTED)
    M->>G: discoverServices()
    G-->>M: onServicesDiscovered()
    M->>G: CCCD subscribe
    G-->>M: onDescriptorWrite()
    M->>D: App handshake / read configuration
    D-->>M: Verified response
    M-->>UI: READY
~~~

**Các hành vi không nên làm:**

- Gọi `discoverServices()` ngay sau `connectGatt` trước khi có kết nối.
- Báo READY trong `onConnectionStateChange(CONNECTED)`.
- Bỏ qua status code và callback lỗi.
- Tạo nhiều `BluetoothGatt` cho cùng attempt rồi chỉ đóng một.
- Giữ GATT handle sống bằng Activity đã bị destroy.
- Bỏ qua callback của attempt đã bị thay thế bằng thiết bị mới.

### 12.1. `autoConnect` không phải nút “khôi phục chắc chắn”

Android GATT có tham số `autoConnect` với behavior kết nối khác nhau theo stack/OS. Không coi `autoConnect=true` là bảo đảm radio sẽ reconnect ngay hoặc đúng trong mọi điều kiện nền. Đối với flow người dùng bấm kết nối, `autoConnect=false` thường giúp định nghĩa attempt rõ hơn; chiến lược nền cần đánh giá tài liệu và thiết bị thật.

## 13. Android Kotlin: lược đồ callback GATT tối giản

Ví dụ dùng callback chỉ đẩy events vào coordinator; **không chứa toàn bộ implementation queue, permissions hay cleanup**:

~~~kotlin
import android.bluetooth.BluetoothGatt
import android.bluetooth.BluetoothGattCallback
import android.bluetooth.BluetoothGattCharacteristic
import android.bluetooth.BluetoothProfile
import android.os.Build

sealed interface GattEvent {
    data class LinkChanged(
        val gatt: BluetoothGatt,
        val status: Int,
        val newState: Int
    ) : GattEvent

    data class ServicesReady(
        val gatt: BluetoothGatt,
        val status: Int
    ) : GattEvent

    data class IncomingBytes(
        val gatt: BluetoothGatt,
        val characteristicUuid: String,
        val bytes: ByteArray
    ) : GattEvent
}

class MeterGattCallback(
    private val emit: (GattEvent) -> Unit
) : BluetoothGattCallback() {

    override fun onConnectionStateChange(
        gatt: BluetoothGatt,
        status: Int,
        newState: Int
    ) {
        emit(GattEvent.LinkChanged(gatt, status, newState))
    }

    override fun onServicesDiscovered(
        gatt: BluetoothGatt,
        status: Int
    ) {
        emit(GattEvent.ServicesReady(gatt, status))
    }

    // Android 13+ (API 33): callback cung cấp byte snapshot.
    override fun onCharacteristicChanged(
        gatt: BluetoothGatt,
        characteristic: BluetoothGattCharacteristic,
        value: ByteArray
    ) {
        if (Build.VERSION.SDK_INT >= 33) {
            emit(
                GattEvent.IncomingBytes(
                    gatt,
                    characteristic.uuid.toString(),
                    value.copyOf()
                )
            )
        }
    }

    // Fallback cho API cũ; characteristic.value là mutable.
    @Suppress("DEPRECATION")
    override fun onCharacteristicChanged(
        gatt: BluetoothGatt,
        characteristic: BluetoothGattCharacteristic
    ) {
        if (Build.VERSION.SDK_INT < 33) {
            emit(
                GattEvent.IncomingBytes(
                    gatt,
                    characteristic.uuid.toString(),
                    characteristic.value?.copyOf()
                        ?: ByteArray(0)
                )
            )
        }
    }
}
~~~

**Các điểm production phải bổ sung:**

- Coordinator nhận event ở context/dispatcher phù hợp, không block Bluetooth callback thread.
- Lọc `gatt` theo connection handle/attempt generation hiện hành.
- `status == BluetoothGatt.GATT_SUCCESS` phải được kiểm tra trước khi tiếp tục.
- Khi state là `BluetoothProfile.STATE_CONNECTED`, mới bắt đầu discovery theo điều kiện.
- Khi disconnect, phải xử lý cleanup, close GATT đúng lúc và quyết định reconnect.
- Khi đẩy notification bytes vào queue, có **bounded buffer/backpressure**; ví dụ `emit` không được khiến mất dữ liệu quan trọng mà không biết.
- `onDescriptorWrite`, `onCharacteristicWrite`, `onCharacteristicRead`, `onMtuChanged` và timeouts còn phải được xử lý.
- Không gọi phương thức Bluetooth yêu cầu quyền nếu `BLUETOOTH_CONNECT` vừa bị thu hồi.

### 13.1. Vì sao callback API mới an toàn hơn?

Ở Android API 33, một số method cũ đọc giá trị từ `BluetoothGattCharacteristic.value` bị deprecated vì giá trị mutable có thể thay đổi ngoài lời gọi. Callback mới `onCharacteristicChanged(gatt, characteristic, value)` đưa snapshot byte. Khi viết, ưu tiên API `BluetoothGatt.writeCharacteristic(characteristic, value, writeType)` trên API 33+ nếu tương thích. Tài liệu platform nêu rõ lý do memory safety.

## 14. Service discovery, subscription và CCCD

Sau `onServicesDiscovered` thành công:

1. Tìm đúng service UUID.
2. Tìm **data characteristic** và **control characteristic**.
3. Kiểm tra properties: READ/WRITE/WRITE_NO_RESPONSE/NOTIFY/INDICATE theo contract.
4. Nếu cần nhận notification, gọi `BluetoothGatt.setCharacteristicNotification(characteristic,true)` để bật phía client.
5. **Ghi CCCD** (`0x2902`) với giá trị notification/indication tương ứng để yêu cầu phía peripheral.
6. **Chờ callback ghi descriptor thành công**, không mặc định bật ngay.
7. Sau đó thực hiện handshake/read configuration theo protocol.
8. Chỉ đặt READY khi điều kiện theo firmware đã hoàn tất.

~~~kotlin
import android.bluetooth.BluetoothGatt
import android.bluetooth.BluetoothGattCharacteristic
import android.bluetooth.BluetoothGattDescriptor
import android.bluetooth.BluetoothStatusCodes
import android.os.Build

@Suppress("DEPRECATION")
fun enableMeasurements(
    gatt: BluetoothGatt,
    measurement: BluetoothGattCharacteristic
): Boolean {
    if (!gatt.setCharacteristicNotification(measurement, true)) {
        return false
    }

    val cccd = measurement.getDescriptor(
        java.util.UUID.fromString(
            "00002902-0000-1000-8000-00805f9b34fb"
        )
    ) ?: return false

    val value =
        BluetoothGattDescriptor.ENABLE_NOTIFICATION_VALUE

    return if (Build.VERSION.SDK_INT >= 33) {
        gatt.writeDescriptor(cccd, value) ==
            BluetoothStatusCodes.SUCCESS
    } else {
        cccd.value = value
        gatt.writeDescriptor(cccd)
    }
}
~~~

Đây chỉ là code **khởi tạo thao tác ghi**, chưa xác nhận subscription. Lời gọi thành công nghĩa là thao tác **được nhận để thực hiện**, không chứng minh descriptor ghi thành công. Phải chờ `onDescriptorWrite` và status trước khi tiếp tục. Cũng cần xử lý trường hợp characteristic chỉ hỗ trợ **indication**, không phải notification.

### 14.1. Notification không phải business ACK

Thông báo chứa số đo đến không chứng minh mọi command cấu hình trước đó đã được thiết bị lưu. Nếu command đổi calibration có side effect quan trọng, cần **response/ACK ở protocol ứng dụng**, readback và idempotency riêng.

## 15. GATT operation queue và quy tắc một thao tác tại một thời điểm

GATT request/response có chuỗi callback bất đồng bộ. Một client nên quản lý **operation queue có trạng thái** thay vì đồng thời:

~~~text
readCharacteristic A
writeCharacteristic B
writeDescriptor CCCD
requestMtu
~~~

mà không kiểm soát thứ tự và callback.

Thiết kế queue:

~~~text
QueuedGattOp:
    sessionGeneration
    opId
    opKind
    targetUuid
    immutablePayload
    deadline
    expectedCallback

State:
    QUEUED → IN_FLIGHT → CONFIRMED / FAILED / TIMED_OUT
~~~

- Chỉ bắt đầu thao tác tiếp theo khi thao tác trước hoàn tất theo callback hoặc timeout đã xử lý.
- Với firmware có write-without-response, cần **flow control** theo mức buffer/throughput cho phép và protocol ACK, không giả định callback sẽ có như write-with-response.
- Khi disconnect, fail/park các operations phụ thuộc kết nối; không giữ chúng treo vĩnh viễn.
- Khi generation đổi, callback cũ không được xác nhận command mới chỉ vì cùng UUID.
- Timeout của command **không nhất thiết chứng minh thiết bị chưa nhận command**.
- Không retry lệnh có side effect không idempotent mà chưa đối chiếu.

**Ví dụ nguy hiểm:** “Bật relay công suất” nhận timeout sau khi lệnh đã chạy. Retry mù có thể thực hiện hành động lần hai. Thiết bị cần `commandId`, deduplication hoặc trạng thái readback an toàn.

## 16. MTU, phân mảnh và dữ liệu đo

Một notification BLE không mặc định chở một JSON tùy ý dài hàng KB. Trước khi thiết kế frame, cần biết:

- ATT MTU đã thương lượng, do OS và peripheral quyết định.
- Với ATT MTU 23 byte truyền thống, payload characteristic value trong một số thao tác phổ biến thường **tối đa 20 byte** (MTU − 3 byte overhead).
- Android và iOS có behavior MTU/maximumWriteValueLength khác nhau, không tự giả định cùng số byte.
- Android 14 GATT stack có behavior thương lượng MTU riêng, ví dụ request đầu của GATT client có thể liên quan MTU 517 theo tài liệu; **không hứa peripheral hỗ trợ payload 514 byte**.
- Có thể cần chia frame theo protocol thiết bị với sequence, length, checksum/MAC, timeout và reassembly.
- Mẫu có timestamp/sequence để phát hiện **duplicate, gap, stale data**.
- MTU lớn không khắc phục radio interference hoặc mất kết nối.

~~~text
MeasurementFrame (giao thức giả định):
    protocolVersion     1 byte
    measurementSeq      4 bytes
    deviceSessionId     4 bytes
    timestampCounter    4 bytes
    temperatureMilliC   4 bytes
    humidityPermille    4 bytes
    integrityTag        variable
~~~

**Đây là sơ đồ giao thức học tập, không phải chuẩn BLE.** CRC giúp phát hiện lỗi ngẫu nhiên nhưng **không thay authentication/MAC** khi threat model có giả mạo/tampering.

### 16.1. Không dùng thời gian điện thoại để suy độ mới duy nhất

Nếu thiết bị có thể buffer và gửi lại sau reconnect, `receivedAt=now` không có nghĩa sample được đo lúc `now`. Nên lưu thời gian đo từ sensor (được xác minh theo độ tin cậy), sequence/counter và `receivedAt` riêng.

## 17. Ngắt kết nối: người dùng chủ động hay lỗi ngoài ý muốn?

Hai trường hợp phải dẫn tới hành vi khác:

### 17.1. Người dùng bấm “Ngắt kết nối”

1. Đặt `desiredConnected=false` và tăng generation.
2. Dừng scan/auto-reconnect được quản lý bởi app.
3. Hủy/đóng các operations chưa gửi theo policy.
4. Đánh dấu các operations đã gửi nhưng outcome chưa biết cần reconciliation nếu có side effect.
5. Ngắt Bluetooth link, chờ hoặc xử lý callback phù hợp.
6. Giải phóng `BluetoothGatt.close()` hoặc cancel CoreBluetooth connection.
7. Xóa tài nguyên UI/callback owner cũ.
8. Không coi callback disconnect tiếp theo là lý do tự reconnect.

### 17.2. Radio link mất bất ngờ

1. Ghi lý do an toàn và cập nhật `DISCONNECTED`.
2. Dừng hiển thị số đo như dữ liệu mới; giữ giá trị cuối có timestamp rõ nếu được phép.
3. Giải phóng resources/queue đang treo.
4. Đánh giá adapter state, quyền, background policy và retry budget.
5. Nếu user vẫn muốn kết nối và device identity đã được xác minh trước đó, lên lịch reconnect có giới hạn.
6. Sau link reconnect, **discover/subscribe/handshake lại** theo protocol; không bật READY chỉ từ callback connected.

**“Disconnect event” không nói liệu đây là chủ động hay bất ngờ.** Cần lưu `desiredConnected` và reason từ coordinator.

## 18. Android: `disconnect()` và `close()` khác nhau

- `BluetoothGatt.disconnect()`: yêu cầu ngắt link hoặc hủy một attempt đang kết nối.
- `BluetoothGatt.close()`: giải phóng client GATT resources; không nên giữ handle đã đóng rồi gọi thao tác như còn hợp lệ.
- `BluetoothLeScanner.stopScan(...)`: dừng scan riêng, không tự ngắt một GATT link đã có.
- `BluetoothAdapter` OFF: kết nối có thể mất, cần phát hiện state thay đổi.
- `BluetoothGattCallback` có thể gọi về với status/error, đôi khi các callback cuối đến trễ; phải lọc generation.

Trong production, quản lý **một owner rõ ràng** chịu trách nhiệm đóng GATT handle và tránh close hai lần/race giữa callback với user cancel. Mỗi connection attempt nên có `attemptId`, trạng thái và cleanup path.

### 18.1. Không giữ GATT trong Activity quay màn hình

Activity/Fragment bị recreate khi xoay màn hình. Nếu mỗi lần recreate tự tạo BluetoothGatt và scan, app dễ mở nhiều kết nối. Đặt connection coordinator ở tầng repository/service với lifecycle **theo nhu cầu nghiệp vụ**, UI chỉ observe state. Khi không còn nhu cầu, giải phóng đúng policy.

## 19. Reconnect: backoff, jitter và điểm dừng

Một chiến lược minh họa:

~~~text
Retry attempts sau unexpected disconnect:
    1 → khoảng 1 giây + jitter
    2 → khoảng 2 giây + jitter
    3 → khoảng 4 giây + jitter
    4 → khoảng 8 giây + jitter
    5 → khoảng 16 giây + jitter
    tiếp theo → chuyển "Cần thao tác" hoặc chờ điều kiện mới
~~~

Đây **không phải lịch chuẩn của Bluetooth**. Tùy thiết bị, connection priority, background policy và môi trường, có thể cần khoảng khác.

**Chỉ retry khi:**

- `desiredConnected=true`;
- Người dùng/tenant vẫn có quyền thao tác theo app policy;
- Bluetooth powered on, permissions hiện hành hợp lệ;
- Chưa bị user cancel;
- Retry budget/OS constraints cho phép;
- Device identity đã được xác nhận theo quy trình phù hợp.

**Không auto-reconnect vô hạn** sau người dùng bấm ngắt hoặc sau `UNTRUSTED`, `INCOMPATIBLE`, quyền bị từ chối hay OS chặn.

### 19.1. Jitter để tránh reconnect đồng loạt

Nếu 50 điện thoại cùng mất gateway lúc 09:00, lịch retry cứng 1,2,4,8 giây có thể đồng thời tranh tài nguyên. Jitter random giảm đồng bộ các attempt.

### 19.2. Chỉ tái phát hiện thiết bị khi cần

Nếu platform có handle/reference tới peripheral đã biết, có thể thử connect/retrieve theo API thay vì quét toàn bộ mỗi lần. Nhưng nếu device reset/đổi địa chỉ/không còn reference, discovery có thể cần trở lại. Trước khi auto-trust, vẫn phải xác minh identity.

## 20. Android: tác vụ nền và giới hạn OS

Không thể hứa một vòng scan BLE chạy mãi trong background chỉ vì app còn một `CoroutineScope`.

- **WorkManager** phù hợp công việc bền vững có thể trì hoãn, như đồng bộ mẫu đã lưu hoặc kiểm tra có nên thử reconnect; **không là cơ chế duy trì socket/radio thời gian thực vô hạn**.
- **Foreground service** có thể cần cho một kết nối hoạt động liên tục phục vụ nhu cầu hợp lệ, với loại service/permission/notification và giới hạn khởi chạy nền tương ứng trên Android hiện đại.
- **Companion Device Manager (CDM)** có thể giúp thiết lập association và hỗ trợ một số use cases companion/background, nhưng **không tự kết nối GATT hoặc quét liên tục thay app**.
- PendingIntent BLE scan và companion presence APIs là những cơ chế Android hỗ trợ trong các trường hợp nhất định, phải chọn theo OS/version/product.
- Android 12+ và các bản sau có giới hạn khởi chạy foreground service từ background, Android 14+ yêu cầu khai báo foreground service type phù hợp trong các trường hợp áp dụng.
- Mọi tác vụ BLE vẫn chịu Bluetooth state, permission và battery constraints.

**Lựa chọn theo mục đích:** Với FieldReports, nếu user đang **đo một công trình trong foreground**, giữ phiên khi màn hình đo mở và kết thúc khi user dừng có thể hợp lý hơn background scanning 24/7. Nếu nghiệp vụ đòi liên tục, phải thiết kế một background model đã được platform hỗ trợ và công bố đầy đủ.

## 21. Companion Device Manager: association không phải phiên đo

Trên Android, `CompanionDeviceManager` cung cấp cơ chế **association** cho companion devices ở các phiên bản hỗ trợ. Có thể giúp discovery/onboarding trong một số trường hợp mà không cần yêu cầu location permission giống custom scan; điều kiện như Location Services vẫn có thể liên quan theo platform.

**Phân biệt:**

- Association cho biết app đã được liên kết với một candidate/device theo cơ chế OS.
- Bluetooth bond là trạng thái ghép đôi/bảo mật liên kết.
- `BluetoothGatt` link là kết nối transport tại một thời điểm.
- App handshake xác minh device identity và protocol.
- Backend permission xác minh user được ghi report.

**Không tự coi CDM association là đã authenticated với firmware.** Mỗi tầng có ý nghĩa và mức tin cậy riêng.

Nguồn đối chiếu: [Android Developers — Companion device pairing](https://developer.android.com/develop/connectivity/bluetooth/companion-device-pairing).

## 22. iOS: CoreBluetooth central state và flow

Ứng dụng iOS đóng vai trò **central** khi đọc sensor BLE. Các đối tượng quan trọng:

- `CBCentralManager`: quản lý Bluetooth central, scan và connect.
- `CBPeripheral`: peripheral được phát hiện/khôi phục từ OS.
- `CBCentralManagerDelegate`: trạng thái manager, phát hiện, connect, disconnect, restore.
- `CBPeripheralDelegate`: discovery service/characteristic, read/write, notification state và value updates.
- `CBUUID`: service/characteristic identifier từ giao thức thiết bị.

`CBCentralManager.state` có thể là `.unknown`, `.resetting`, `.unsupported`, `.unauthorized`, `.poweredOff`, `.poweredOn`.

Chỉ scan/connect khi trạng thái và quyền thích hợp; `.poweredOn` **không chứng minh** peripheral đã được xác thực hoặc READY.

### 22.1. Privacy key và background mode

Khi dùng CoreBluetooth theo khả năng cần purpose string, cấu hình `NSBluetoothAlwaysUsageDescription` phù hợp iOS target.

~~~xml
<key>NSBluetoothAlwaysUsageDescription</key>
<string>Kết nối với thiết bị đo bạn chọn để đưa số đo vào biên bản.</string>
~~~

Nếu thực sự cần hoạt động BLE nền trên iOS, xem xét `UIBackgroundModes` với `bluetooth-central` theo quy định Apple. **Có background mode không có nghĩa được chạy nền vô hạn.** Tính năng không cần background nên không khai báo nó chỉ “phòng khi cần”.

## 23. Swift: central manager và kết nối tối giản

Ví dụ CoreBluetooth dùng một manager owner lâu hơn màn hình, trên main queue; UUID là giả định.

~~~swift
import CoreBluetooth
import Foundation

final class MeterCentral: NSObject,
                          CBCentralManagerDelegate,
                          CBPeripheralDelegate {

    private var central: CBCentralManager!
    private var selected: CBPeripheral?

    private let meterService =
        CBUUID(string: "F0001000-0451-4000-B000-000000000001")
    private let measurementCharacteristic =
        CBUUID(string: "F0001001-0451-4000-B000-000000000001")

    private(set) var desiredConnected = false
    private(set) var connectionGeneration: UInt64 = 0

    override init() {
        super.init()
        central = CBCentralManager(
            delegate: self,
            queue: .main,
            options: nil
        )
    }

    func startUserRequestedConnection() {
        desiredConnected = true
        connectionGeneration &+= 1
        if central.state == .poweredOn {
            central.scanForPeripherals(
                withServices: [meterService],
                options: nil
            )
        }
    }

    func centralManagerDidUpdateState(
        _ central: CBCentralManager
    ) {
        if central.state == .poweredOn && desiredConnected {
            central.scanForPeripherals(
                withServices: [meterService],
                options: nil
            )
        } else if central.state != .poweredOn {
            // State holder: BLOCKED / PAUSED.
            // Không đánh dấu READY.
        }
    }

    func centralManager(
        _ central: CBCentralManager,
        didDiscover peripheral: CBPeripheral,
        advertisementData: [String: Any],
        rssi RSSI: NSNumber
    ) {
        // Production phải xác minh candidate theo policy.
        guard desiredConnected else { return }
        guard selected == nil else { return }
        selected = peripheral
        peripheral.delegate = self
        central.stopScan()
        central.connect(peripheral, options: nil)
    }

    func centralManager(
        _ central: CBCentralManager,
        didConnect peripheral: CBPeripheral
    ) {
        guard desiredConnected,
              selected === peripheral else { return }
        peripheral.discoverServices([meterService])
    }

    func centralManager(
        _ central: CBCentralManager,
        didFailToConnect peripheral: CBPeripheral,
        error: Error?
    ) {
        // Đánh dấu lỗi và quyết định retry theo generation.
    }

    func centralManager(
        _ central: CBCentralManager,
        didDisconnectPeripheral peripheral: CBPeripheral,
        error: Error?
    ) {
        // Cleanup: phân biệt user disconnect và lỗi bất ngờ.
    }

    func peripheral(
        _ peripheral: CBPeripheral,
        didDiscoverServices error: Error?
    ) {
        guard error == nil,
              selected === peripheral else { return }
        guard let service = peripheral.services?
            .first(where: { $0.uuid == meterService })
        else { return }

        peripheral.discoverCharacteristics(
            [measurementCharacteristic],
            for: service
        )
    }

    func peripheral(
        _ peripheral: CBPeripheral,
        didDiscoverCharacteristicsFor service: CBService,
        error: Error?
    ) {
        guard error == nil,
              selected === peripheral else { return }
        guard let measurement = service.characteristics?
            .first(where: {
                $0.uuid == measurementCharacteristic
            })
        else { return }

        peripheral.setNotifyValue(true, for: measurement)
        // Chờ didUpdateNotificationStateFor trước handshake.
    }

    func peripheral(
        _ peripheral: CBPeripheral,
        didUpdateNotificationStateFor characteristic:
            CBCharacteristic,
        error: Error?
    ) {
        guard error == nil,
              characteristic.isNotifying else {
            return
        }
        // Tiếp tục protocol handshake; CHƯA READY.
    }

    func peripheral(
        _ peripheral: CBPeripheral,
        didUpdateValueFor characteristic:
            CBCharacteristic,
        error: Error?
    ) {
        guard error == nil,
              selected === peripheral,
              let bytes = characteristic.value else {
            return
        }
        // Validate frame/device/session/sequence,
        // sau đó commit sample đúng report/account.
        _ = bytes
    }

    func disconnectByUser() {
        desiredConnected = false
        connectionGeneration &+= 1
        central.stopScan()
        if let peripheral = selected {
            central.cancelPeripheralConnection(peripheral)
        }
        selected = nil
    }
}
~~~

**Ví dụ chỉ minh họa callbacks và thứ tự**, chưa có timeout/backoff, trust verification, app handshake, sample decoding, persistence hay state restoration. Chọn candidate đầu tiên **chỉ chấp nhận được cho minh họa**; production phải cho user xác nhận thiết bị và xác minh identity sau connect. Delegate callback có thể đến sau khi `selected` thay đổi; production cần generation/operation mapping mạnh hơn việc so sánh object.

### 23.1. Giữ `CBPeripheral` và delegate hợp lệ

App phải giữ strong reference với peripheral/coordinator đang dùng. Đừng tạo `CBCentralManager` trong một view tạm, để ARC giải phóng ngay sau khi user rời màn hình, rồi kỳ vọng OS tự khôi phục logical session.

## 24. iOS: state preservation và restoration là tính năng có điều kiện

CoreBluetooth có **state preservation and restoration** cho các hoạt động Bluetooth central/peripheral được hỗ trợ nếu app cấu hình đúng.

Để opt in cho central manager, dùng `CBCentralManagerOptionRestoreIdentifierKey` với một **identifier ổn định giữa những lần chạy app**:

~~~swift
let restorationID = "org.example.fieldreports.meter.central.v1"

let manager = CBCentralManager(
    delegate: delegate,
    queue: .main,
    options: [
        CBCentralManagerOptionRestoreIdentifierKey:
            restorationID
    ]
)
~~~

Nếu app có nhiều central managers, mỗi manager phải có restoration identifier riêng. Với app dựa trên scenes (`UISceneDelegate`), không nên phụ thuộc `launchOptions` để lấy restoration ID; hãy lưu và dùng lại ID theo tài liệu Apple.

**Không nhầm restoration ID của manager với identity của Meter M7.** ID đó chỉ giúp OS biết cần khôi phục manager nào.

### 24.1. `centralManager(_:willRestoreState:)`

~~~swift
import CoreBluetooth

func centralManager(
    _ central: CBCentralManager,
    willRestoreState dict: [String: Any]
) {
    let peripherals =
        dict[CBCentralManagerRestoredStatePeripheralsKey]
        as? [CBPeripheral] ?? []

    for peripheral in peripherals {
        peripheral.delegate = self
        // Đối chiếu device record, scope và protocol.
        // Khôi phục state holder; không tự đánh dấu READY.
    }

    let services =
        dict[CBCentralManagerRestoredStateScanServicesKey]
        as? [CBUUID] ?? []

    // Services chỉ là thông tin scan được restore,
    // không phải xác nhận device đang sẵn sàng.
    _ = services
}
~~~

**Phương thức trên là phần delegate của một class triển khai `CBCentralManagerDelegate`**, không phải hàm top-level hoàn chỉnh. Apple có thể khôi phục peripherals, scans và state tùy các hoạt động đã được bảo lưu.

**Không được hứa restoration luôn xảy ra**: ứng dụng có thể bị người dùng force quit, Bluetooth bị tắt, phiên không đủ điều kiện, OS không còn giữ trạng thái hoặc không có operation cần phục hồi.

### 24.2. Trật tự callback khi restore

Apple có thể gọi `willRestoreState` cho manager được khôi phục, rồi tiếp tục các callback khác. Implementation phải:

1. Gắn lại delegate cho peripheral.
2. Khôi phục mapping peripheral ↔ logical device/operation từ local state.
3. Chờ/kiểm tra `CBCentralManager.state == .poweredOn`.
4. Kiểm tra connection/services/notifications còn phù hợp; thực hiện discovery/subscribe/handshake lại nếu cần.
5. Không gọi READY chỉ vì dictionary chứa peripheral.
6. Kiểm tra account/tenant và `desiredConnected` theo policy hiện tại.

Nguồn: [Apple — CBCentralManagerOptionRestoreIdentifierKey](https://developer.apple.com/documentation/corebluetooth/cbcentralmanageroptionrestoreidentifierkey), [Apple — Central Manager State Restoration Options](https://developer.apple.com/documentation/corebluetooth/central-manager-state-restoration-options).

## 25. iOS: scan nền và reconnect bị giới hạn

`bluetooth-central` background mode có thể cho phép một số BLE events được xử lý khi ứng dụng bị tạm ngưng hoặc hệ thống khởi chạy lại vì hoạt động Bluetooth đã đăng ký. Tuy nhiên:

- Scan ở nền có thể bị giảm tần suất, coalesced results hoặc chịu chính sách khác foreground.
- Không có bảo đảm discovery latency luôn bằng foreground.
- OS có thể tạm ngừng app; không được dùng `Timer`/busy loop để giữ kết nối.
- Các lệnh truyền dữ liệu phải chịu CoreBluetooth task policy và hạn chế thực tế.
- Nếu user force quit, không tự hứa system restore/relaunch như khi OS suspend.
- Khi trở lại foreground, revalidate manager state, device reference, subscriptions và business session.

**BGTaskScheduler** không phải công cụ thay CoreBluetooth để duy trì radio link không gián đoạn; nó dành cho công việc nền do hệ thống điều phối. Dữ liệu đã lưu local có thể được sync server bằng BGTask/URLSession theo mục đích, tách khỏi BLE session.

## 26. Android và iOS: khác biệt phục hồi kết nối

| Vấn đề | Android | iOS |
| --- | --- | --- |
| BLE central API | `BluetoothLeScanner`, `BluetoothGatt` | `CBCentralManager`, `CBPeripheral` |
| Discovery permission | `BLUETOOTH_SCAN` trên Android 12+ khi áp dụng; legacy khác | CoreBluetooth authorization và usage description |
| Connect permission | `BLUETOOTH_CONNECT` trên Android 12+ khi áp dụng | CoreBluetooth authorization/state |
| Link state | `onConnectionStateChange` | `didConnect`, `didFailToConnect`, `didDisconnectPeripheral` |
| Service discovery | `discoverServices` + `onServicesDiscovered` | `discoverServices` + `didDiscoverServices` |
| Notifications | `setCharacteristicNotification` + CCCD write | `setNotifyValue` + callback trạng thái |
| Persisted peripheral reference | Android BluetoothDevice/association; address có thể đổi | `CBPeripheral.identifier` / retrieve APIs; không là security identity |
| Restore khi OS giữ hoạt động | Thiết kế lifecycle/service/companion mechanisms theo OS | CoreBluetooth state restoration nếu opt in và đủ điều kiện |
| Background | FGS types, Companion Device APIs, WorkManager cho công việc phù hợp | `bluetooth-central` background mode và state restoration có điều kiện |
| App force quit/reboot | Không tự khôi phục link trong mọi hoàn cảnh | Không tự hứa restore link trong mọi hoàn cảnh |
| Business session restore | App tự lưu intent, account, protocol state và reconcile | App tự lưu intent, account, protocol state và reconcile |

**Không viết abstraction đa nền tảng chỉ với `connect()` và `isConnected`**, rồi giấu tất cả trạng thái OS khác nhau. Cần giữ các lỗi, quyền, restoration events và protocol readiness.

## 27. USB: attach/detach và permission khác Bluetooth

Trên Android USB host, thiết bị có thể được nhận diện qua `UsbManager`, nhưng quyền truy cập thiết bị USB theo API cần được xử lý đúng; không tự suy từ `INTERNET` hay Bluetooth permissions.

Một luồng khái niệm:

~~~text
User chọn thiết bị USB
→ Kiểm tra host support và USB device descriptor
→ Xin USB device permission khi cần qua UsbManager
→ Mở UsbDeviceConnection và interface/endpoints
→ Protocol handshake
→ READY
→ Nhận detach/transfer error
→ Close connection, fail/park pending operations
→ Khi attach lại, re-enumerate + re-authenticate
~~~

**USB detach** có thể xảy ra bất cứ lúc nào (rút cáp, thiếu điện, hub reset). `UsbManager.hasPermission` kiểm tra quyền thiết bị tại thời điểm dùng; quyền không phải application authentication. Không lưu `UsbDevice.deviceId` ngắn hạn như identity bảo mật bền vững.

### 27.1. iOS ExternalAccessory không là USB Host API phổ thông

iOS `ExternalAccessory` dùng cho những accessories/protocols được hỗ trợ và có ràng buộc riêng. Không giả định mọi cổng USB serial được `EAAccessoryManager` cung cấp cho app bất kỳ. Với thiết bị chỉ có giao thức serial đặc thù, xác minh MFi/protocol support, firmware và khả năng sử dụng trên iPhone/iPad trước khi chọn kiến trúc.

## 28. Thiết bị Wi‑Fi/local network: reconnect và discovery

Với một meter gateway Wi-Fi, state machine vẫn có:

1. Discover endpoint (mDNS/Bonjour, QR hoặc server provisioning).
2. Kết nối transport TLS/TCP/HTTP/WebSocket tùy giao thức.
3. Xác minh endpoint/device certificate hoặc application identity.
4. Handshake và version negotiation.
5. Heartbeat/timeout/reconnect.
6. Resume application operation theo sequence/ack.
7. Xử lý Wi-Fi ↔ cellular chuyển mạng và local-network access.

**iOS:** Khi app truy cập local network trong phạm vi quy định, cần `NSLocalNetworkUsageDescription`, và nếu browse Bonjour services có thể cần `NSBonjourServices` cấu hình đúng. Đây là cổng privacy riêng, **không phải ATT**.

**Android:** Với Wi-Fi scanning/nearby Wi-Fi APIs, các quyền như `NEARBY_WIFI_DEVICES` trên phiên bản mới và location rules có thể áp dụng theo thao tác; network socket thông thường khác việc scan thiết bị. Không copy `BLUETOOTH_SCAN` cho Wi-Fi.

### 28.1. IP address không phải device identity

Thiết bị có thể nhận IP mới từ DHCP sau reboot. Ngược lại, IP cũ có thể được cấp cho thiết bị khác. Dùng endpoint authentication và stable logical device identity theo protocol, không tin IP hoặc hostname đơn lẻ.

## 29. Bảo mật thiết bị ngoại vi: pairing chưa đủ

BLE pairing/bonding có thể cung cấp encryption/authentication cho link khi thiết bị và phương thức ghép hỗ trợ. Nhưng không có nghĩa:

- Người dùng đã chọn đúng máy đo thuộc công trình.
- Thiết bị firmware là bản tin cậy.
- Sensor không bị giả mạo hoặc dữ liệu không bị replay.
- Tài khoản hiện tại được phép sử dụng máy đo.
- Backend có quyền nhận dữ liệu vào report.

### 29.1. Quy trình onboarding đáng tin cậy

Một thiết kế tùy threat model:

1. Người dùng quét QR từ thân máy/hồ sơ thiết bị chứa một onboarding reference hợp lệ.
2. App kết nối tới candidate có service/protocol phù hợp.
3. Thiết bị chứng minh danh tính bằng challenge-response/cryptographic credential được provisioning an toàn.
4. App kiểm tra model/firmware/protocol version và quyền gán thiết bị vào tenant.
5. Lưu **verified device identity reference**, không lưu private key vào plaintext preferences.
6. Khi reconnect, thực hiện lại xác minh phù hợp thay vì chỉ so sánh friendly name.

**Không tự thiết kế mật mã từ serial và timestamp.** Dùng giao thức do vendor hoặc security architecture đã được review, khóa được bảo vệ trong Keystore/Keychain khi cần.

### 29.2. Các mối đe dọa cụ thể

| Rủi ro | Biện pháp |
| --- | --- |
| Thiết bị giả phát cùng tên | Xác minh identity/challenge, không chỉ advertisement |
| Replay measurement | Sequence/counter, nonce, protocol integrity/authentication |
| Firmware downgraded | Version policy, signed update/attestation nếu được hỗ trợ |
| Đọc characteristic trái quyền | GATT permissions + link encryption + app protocol controls |
| Mất điện giữa command | Idempotency/ACK/readback, không retry mù |
| Người lạ dùng app đo sai máy | Onboarding/ownership/tenant checks |
| Logs chứa device secret | Không log key, raw handshake bytes hoặc PII |
| Backend nhận dữ liệu giả | Validate principal/device association/sample schema |

**Lưu ý:** GATT security settings phụ thuộc peripheral firmware, pairing method, GATT characteristic permissions và OS. Không khẳng định mọi BLE link tự mã hóa/xác thực mạnh chỉ vì dùng Bluetooth.

## 30. Khôi phục command: không gửi lại mù sau timeout

Giả sử người dùng bấm “Bắt đầu chu kỳ đo có kiểm soát”, app gửi command `C-17` và bị ngắt trước ACK.

Có ba khả năng:

1. Device **chưa nhận** command.
2. Device đã nhận và đang thực hiện.
3. Device đã hoàn thành nhưng ACK thất lạc.

**Không thể suy khả năng nào chỉ từ timeout.**

Một protocol có thể định nghĩa:

~~~text
Command:
    commandId = C-17
    deviceSessionId = S-4
    kind = START_MEASUREMENT
    payloadVersion = 2
    payload = ...

Device:
    lưu kết quả cho commandId theo TTL
    lặp cùng ID → trả lại cùng kết quả
    chỉ thực thi side effect một lần

Client reconnect:
    handshake, xác minh device identity
    query commandStatus(C-17)
    nếu đã hoàn thành → reconcile
    nếu chưa có kết quả và contract cho phép → retry C-17
~~~

Nếu firmware **không hỗ trợ idempotency/status**, client phải chọn một chính sách an toàn: có thể hiển thị “Không rõ lệnh đã thực hiện hay chưa” và yêu cầu người dùng kiểm tra trạng thái thiết bị, thay vì retry lệnh nguy hiểm.

### 30.1. Sample stream và command stream khác nhau

**Sample stream:** có thể chấp nhận duplicate notification nếu có `sampleId`/sequence và dedup local.

**Command stream:** cần hiểu side effects, ACK, ordering, retry semantics. Không coi mọi write characteristic là “gửi gói tin không cần phản hồi”.

## 31. Đồng bộ ngoại tuyến và account isolation

Đối với FieldReports:

~~~text
DeviceSession:
    logicalDeviceId = Meter M7 verified identity
    connectionGeneration = 19
    desiredConnected = true

ReportSession:
    accountId = An
    tenantId = X
    reportId = R-104

LocalSample:
    sampleId
    deviceId / deviceSessionId
    measurementSeq
    measuredAt
    receivedAt
    value + unit
    qualityFlags
    accountId / tenantId / reportId
    localSaveState

SyncOperation:
    operationId
    owner account/tenant
    reportId
    sampleIds
    status
    stable idempotency key
~~~

**Quy tắc:**

- Link BLE có thể reconnect **mà không phải chờ server**, nhưng dữ liệu gắn report chỉ được lưu theo **đúng account/tenant session hiện hành**.
- Logout An phải hủy quyền render/commit vào report An từ callback cũ nếu policy yêu cầu; tăng `sessionGeneration`.
- Người dùng Bình đăng nhập không được tự nhận dữ liệu của An chỉ vì sensor vẫn phát notification.
- Khi local commit mẫu đo, lưu `sampleId`, owner và provenance; `SYNCED` chỉ khi backend xác nhận.
- Worker offline sync phải dùng credential đúng chủ sở hữu, không lấy token hiện tại B để gửi outbox A.
- Một `403` backend không có nghĩa BLE không kết nối; đó là **lỗi phân quyền nghiệp vụ**.

### 31.1. App chuyển report khi sensor vẫn nối

Nếu user đổi từ R-104 sang R-105, phải chọn rõ:

1. Dừng ghi mẫu vào R-104;
2. Có cần hỏi user xác nhận bắt đầu gắn sample cho R-105 không?
3. Tăng `measurementBindingGeneration`;
4. Chỉ xử lý notification mới hợp lệ thuộc binding mới;
5. Không sửa owner của samples đã commit cho report cũ.

## 32. Generation token chống callback cũ

Ví dụ:

~~~text
T0: Connect Meter A, generation = 10
T1: User chọn Meter B, generation = 11
T2: Meter A ngắt nhưng onCharacteristicChanged cũ còn chờ
T3: Callback A đến sau khi B READY
~~~

Nếu app chỉ kiểm tra “có thiết bị đang connected” thì callback A có thể bị ghi như số đo B.

### 32.1. Guard bắt buộc

~~~kotlin
data class MeasurementContext(
    val connectionGeneration: Long,
    val logicalDeviceId: String,
    val accountId: String,
    val tenantId: String,
    val reportId: String,
    val bindingGeneration: Long
)

fun canCommitIncomingSample(
    event: MeasurementContext,
    current: MeasurementContext
): Boolean =
    event.connectionGeneration == current.connectionGeneration &&
    event.logicalDeviceId == current.logicalDeviceId &&
    event.accountId == current.accountId &&
    event.tenantId == current.tenantId &&
    event.reportId == current.reportId &&
    event.bindingGeneration == current.bindingGeneration
~~~

Đây là pure function để minh họa. Production phải lấy context từ **attempt/binding gắn callback ngay khi đăng ký**, không dựng `event` từ `currentSession` tại thời điểm callback về — nếu làm vậy sẽ mất tác dụng chống stale events.

### 32.2. Tại sao chỉ cancel Task không đủ?

Một request GATT/USB/network đã gửi có thể tạo side effect ở peripheral. Hủy coroutine hoặc Swift Task dừng code client nhưng **không đảo trạng thái thiết bị**. Cần protocol ACK/status query và generation checks.

## 33. Kiến trúc đề xuất: connection coordinator không bị chi phối bởi một View

~~~mermaid
flowchart TD
    UI["Compose/Views/SwiftUI"] --> VM["ViewModel / state holder"]
    VM --> USE["Connect/Disconnect use cases"]
    USE --> COORD["PeripheralSessionCoordinator"]
    COORD --> ADAPTER["Platform adapter"]
    ADAPTER --> RADIO["Android BluetoothGatt / iOS CoreBluetooth / USB / Wi-Fi"]
    RADIO --> EVENTS["Typed connection/protocol events"]
    EVENTS --> COORD
    COORD --> PROJ["StateFlow / observable state"]
    PROJ --> VM
    COORD --> SAVE["Validated samples + local transaction"]
    SAVE --> OUT["Offline outbox"]
    OUT --> API["Backend AuthN/AuthZ + idempotency"]
~~~

**Ranh giới trách nhiệm:**

- **UI**: ra lệnh kết nối/ngắt, phản ánh trạng thái, không giữ raw GATT object.
- **Coordinator**: desired state, generation, retry, timeout, device identity, protocol readiness.
- **Platform adapter**: Bluetooth/USB/Wi-Fi API, permission and lifecycle, callbacks.
- **Protocol codec**: decode frame, validate version/length/integrity, sequence.
- **Repository**: local commit và source of truth của samples.
- **Sync engine**: gửi mẫu lên backend bằng đúng account, độc lập radio connection.

### 33.1. Dùng Kotlin Multiplatform hoặc Flutter khi nào?

Có thể chia sẻ:

- Domain state machine;
- Backoff policy;
- Frame codec nếu dữ liệu/protocol giống nhau;
- Operation ID, sample validation, repository interfaces;
- Test vectors và quyết định retry.

Nhưng **Android BluetoothGatt và iOS CoreBluetooth** vẫn khác nhau về permissions, lifecycle, restoration, delegates và background policy. Một wrapper cross-platform không xóa những khác biệt đó. Với thiết bị ngoại vi quan trọng, vẫn cần **native integration tests** trên từng OS.

## 34. Kotlin: reducer trạng thái và retry có điều kiện

Ví dụ logic thuần không gắn Bluetooth stack:

~~~kotlin
enum class LinkPhase {
    IDLE, SCANNING, CONNECTING, DISCOVERING,
    SUBSCRIBING, HANDSHAKING, READY,
    BACKOFF, BLOCKED, DISCONNECTING
}

data class LinkSnapshot(
    val phase: LinkPhase,
    val generation: Long,
    val desiredConnected: Boolean,
    val retryAttempt: Int,
    val deviceId: String?
)

sealed interface LinkAction {
    data object UserDisconnect : LinkAction
    data class ConnectRequested(val deviceId: String) : LinkAction
    data class LinkLost(val generation: Long) : LinkAction
    data class HandshakeVerified(val generation: Long) : LinkAction
}

fun reduceLink(
    state: LinkSnapshot,
    action: LinkAction
): LinkSnapshot = when (action) {
    is LinkAction.ConnectRequested -> state.copy(
        phase = LinkPhase.CONNECTING,
        generation = state.generation + 1,
        desiredConnected = true,
        retryAttempt = 0,
        deviceId = action.deviceId
    )
    LinkAction.UserDisconnect -> state.copy(
        phase = LinkPhase.DISCONNECTING,
        generation = state.generation + 1,
        desiredConnected = false,
        retryAttempt = 0
    )
    is LinkAction.LinkLost ->
        if (action.generation == state.generation &&
            state.desiredConnected
        ) state.copy(
            phase = LinkPhase.BACKOFF,
            retryAttempt = state.retryAttempt + 1
        ) else state
    is LinkAction.HandshakeVerified ->
        if (action.generation == state.generation &&
            state.desiredConnected
        ) state.copy(phase = LinkPhase.READY)
        else state
}
~~~

**Đây là mô hình khái niệm.** Một state machine production cần guard thêm: `HandshakeVerified` chỉ hợp lệ sau `HANDSHAKING`, `LinkLost` khi đang connected/ready, giới hạn retry và trạng thái error, không để sự kiện bất kỳ chuyển thẳng từ IDLE lên READY. Ví dụ chủ yếu minh họa **generation matching và user intent**.

### 34.1. Backoff có giới hạn

~~~kotlin
import kotlin.math.min
import kotlin.random.Random

fun nextReconnectDelayMs(attempt: Int): Long? {
    if (attempt !in 1..5) return null
    val base = min(
        30_000L,
        1_000L * (1L shl (attempt - 1))
    )
    val jitter = Random.nextLong(0L, 501L)
    return base + jitter
}
~~~

Sau khi tính delay, scheduler có thể trì hoãn lâu hơn do background policy. `delay()` trong một foreground coroutine **không phải cam kết** job sống khi OS kill process.

## 35. Swift: coordinator state và generation

Một ý tưởng Swift concurrency:

~~~swift
import Foundation

enum ConnectionPhase: String, Sendable {
    case idle
    case scanning
    case connecting
    case discovering
    case subscribing
    case handshaking
    case ready
    case backoff
    case blocked
    case disconnecting
}

struct DeviceContext: Sendable, Equatable {
    let deviceID: String
    let accountID: String
    let tenantID: String
    let reportID: String
    let generation: UInt64
}

actor SessionGate {
    private var current: DeviceContext?

    func begin(
        deviceID: String,
        accountID: String,
        tenantID: String,
        reportID: String
    ) -> DeviceContext {
        let next = (current?.generation ?? 0) &+ 1
        let context = DeviceContext(
            deviceID: deviceID,
            accountID: accountID,
            tenantID: tenantID,
            reportID: reportID,
            generation: next
        )
        current = context
        return context
    }

    func invalidate() {
        current = nil
    }

    func allows(_ event: DeviceContext) -> Bool {
        current == event
    }
}
~~~

**Lưu ý tinh tế:** Ví dụ `generation` tăng từ current hoặc 0. Nếu `invalidate()` đặt current=nil, lần `begin()` tiếp theo lại dùng generation=1, có thể **trùng generation cũ**. Production cần **bộ đếm độc lập không reset** hoặc session UUID mới mỗi lần, cả khi logout/destroy view. Đây là bài tập phân tích race; không copy nguyên skeleton này vào production mà thiếu sửa đổi.

Một phiên bản đơn giản hơn của gate production:

~~~swift
actor RobustSessionGate {
    private var counter: UInt64 = 0
    private var active: DeviceContext?

    func open(
        deviceID: String,
        accountID: String,
        tenantID: String,
        reportID: String
    ) -> DeviceContext {
        counter &+= 1
        let value = DeviceContext(
            deviceID: deviceID,
            accountID: accountID,
            tenantID: tenantID,
            reportID: reportID,
            generation: counter
        )
        active = value
        return value
    }

    func close() {
        counter &+= 1
        active = nil
    }

    func matches(_ context: DeviceContext) -> Bool {
        active == context
    }
}
~~~

`RobustSessionGate` giải quyết trường hợp generation reset **trong một process**. Nếu cần phân biệt những events xuyên process/app reinstall, dùng session identifier ngẫu nhiên có lifecycle rõ hoặc persisted generation, và không coi nó là security identity.

## 36. Xử lý lỗi theo tầng: không báo chung “Bluetooth không hoạt động”

| Mã lỗi domain | Tầng | Hành động khuyến nghị |
| --- | --- | --- |
| `RADIO_OFF` | OS | Hướng dẫn bật Bluetooth, không retry liên tục |
| `BLUETOOTH_UNSUPPORTED` | Hardware | Cho nhập số đo thủ công hoặc thiết bị khác |
| `PERMISSION_DENIED` | OS | Giải thích và đường thay thế; không prompt loop |
| `SCAN_TIMEOUT` | Discovery | Thử lại theo tương tác và filter |
| `DEVICE_NOT_FOUND` | Discovery | Kiểm tra pin/vùng phủ/advertising |
| `CONNECT_TIMEOUT` | Transport | Cleanup handle, backoff có giới hạn |
| `GATT_STATUS_FAILURE` | Android stack | Giữ status code an toàn, không coi là auth error |
| `SERVICES_INCOMPATIBLE` | Protocol | Dừng auto-retry vô nghĩa; xác minh firmware |
| `CCCD_WRITE_FAILED` | Protocol/GATT | Không đánh dấu subscribed |
| `HANDSHAKE_FAILED` | Security/protocol | Không ghi mẫu, không tự trust |
| `DEVICE_UNTRUSTED` | Security | Dừng dùng, yêu cầu pairing/provisioning an toàn |
| `FRAME_INVALID` | Data | Bỏ mẫu, log error code không log raw secret |
| `SAMPLE_STALE` | Data | Không hiển thị là số đo mới |
| `COMMAND_OUTCOME_UNKNOWN` | Protocol | Query/readback, không retry side effect mù |
| `DEVICE_DISCONNECTED` | Transport | Đánh giá reconnect policy |
| `USER_CANCELLED` | Intent | Không auto-reconnect |
| `APP_BACKGROUNDED` | Lifecycle | Theo contract OS, không giả định lỗi |
| `KEY_UNAVAILABLE` | Storage/security | Hoãn/đợi unlock, không xóa draft |
| `ACCOUNT_MISMATCH` | App session | Không commit vào account khác |
| `SERVER_FORBIDDEN` | Backend AuthZ | Không dùng lại token khác để vượt quyền |
| `SYNC_UNKNOWN` | Network | Idempotency/reconciliation |

**Log tối thiểu:** `caseCode`, `phase`, `elapsedMs`, `attemptIndex`, `gattStatusCode` nếu an toàn, `OS/API version`, `result`. Không ghi private key, raw UUID định danh cố định khi không cần, serial nhạy cảm, báo cáo, token hay location.

## 37. Case study: Meter M7 đo ngoại tuyến rồi mất kết nối

### 37.1. Dữ kiện

- Nhân viên **An** đăng nhập **account A / tenant X**, đang lập báo cáo **R-104**.
- Một **Meter M7** đã được xác minh danh tính và gắn với công trình tương ứng.
- Máy đo gửi **một mẫu nhiệt độ/độ ẩm mỗi giây**, mỗi mẫu có sequence tăng theo phiên firmware.
- Điện thoại có thể chuyển foreground/background; mạng server có thể offline.
- Người dùng có thể chuyển sang **account B / tenant Y** trên cùng điện thoại.
- App có protocol command `START_MEASUREMENT` với operation ID và status query (giả định firmware hỗ trợ).
- Không có `PRACTICE_CONTEXT` riêng; các dữ kiện này là ví dụ học tập, không phải quy chuẩn cho mọi máy đo.

### 37.2. Luồng bình thường

~~~mermaid
sequenceDiagram
    actor U as An
    participant UI as FieldReports
    participant BLE as Peripheral coordinator
    participant M as Meter M7
    participant DB as Local DB
    participant API as Backend
    U->>UI: Chọn M7, mở R-104
    UI->>BLE: connect(M7, A/X/R-104)
    BLE->>M: BLE connect
    M-->>BLE: Connected
    BLE->>M: Discover + subscribe
    M-->>BLE: CCCD OK
    BLE->>M: Handshake + device proof
    M-->>BLE: Verified
    BLE-->>UI: READY
    M-->>BLE: Sample seq 41
    BLE->>DB: Save sample 41 in A/X/R-104
    DB-->>UI: Đã lưu số đo trên thiết bị
    Note over API: Mạng server có thể offline
    DB->>API: Sync operation A/X khi có mạng
    API-->>DB: Canonical ACK sau AuthZ
    DB-->>UI: Đã đồng bộ
~~~

### 37.3. Luồng lỗi 1: ngắt kết nối khi command đang gửi

1. App gửi `START_MEASUREMENT` command C-17.
2. Máy đo có thể thực thi C-17.
3. Radio link mất trước khi ACK.
4. App chuyển `COMMAND_OUTCOME_UNKNOWN`.
5. Reconnect và xác minh đúng M7.
6. Query `status(C-17)`, chỉ retry cùng ID khi firmware contract cho phép.
7. Không tự tạo C-18 rồi gửi lại gây thực thi hai lần.

### 37.4. Luồng lỗi 2: người dùng đổi Meter A sang Meter B

~~~text
T0: Meter A connectionGeneration=17, binding A/X/R-104
T1: An chọn Meter B, generation=18
T2: Callback sample seq 92 của Meter A đến muộn
T3: Meter B handshaking
T4: App phải từ chối callback generation=17
T5: Chỉ nhận sample Meter B sau xác minh identity + READY
~~~

### 37.5. Luồng lỗi 3: account đổi khi kết nối vẫn tồn tại

1. An logout; phiên account A/X không còn active.
2. Bluetooth vẫn có thể đang connected vật lý.
3. App tăng `accountSessionGeneration`, dừng binding samples vào R-104 hoặc disconnect theo policy.
4. Bình login B/Y.
5. Callback M7 không được ghi thành sample B/Y chỉ vì UI hiện nay thuộc B.
6. Nếu cần đo cho Bình, phải có **lựa chọn report mới và xác minh permission/ownership**.
7. Outbox samples cũ A/X không được gửi bằng token B/Y.

### 37.6. Luồng lỗi 4: app bị OS dừng

- Android: nếu không có lifecycle/background mechanism thích hợp, radio link có thể mất; lúc app trở lại, đọc desired device record và **thực hiện lại prerequisites**.
- iOS: CoreBluetooth restoration có thể phục hồi một phần peripheral state nếu app opt in và đủ điều kiện; vẫn phải kiểm tra manager state, delegate, services, subscription, handshake.
- Không restore `READY=true` từ SQLite/UserDefaults.
- Samples đã commit local vẫn tồn tại và có thể sync server độc lập với radio connection.

### 37.7. Tiêu chí nghiệm thu

1. READY chỉ xuất hiện sau required discovery, subscription và handshake.
2. Disconnect chủ động không kích hoạt tự reconnect.
3. Unexpected disconnect có retry budget và trạng thái trung thực.
4. Callback của máy đo cũ bị từ chối bằng generation/device identity.
5. Sample duplicate được dedup theo device/session/sequence.
6. Mẫu không hợp lệ không commit vào report.
7. Unknown command result được reconcile, không retry mù.
8. Android/iOS không scan vô hạn khi app bị khóa.
9. Logout/account switch không lộ hoặc gán sai samples.
10. Server chỉ đánh dấu synced sau backend AuthZ và ACK.

## 38. Ma trận 54 ca kiểm thử

| Mã | Tình huống | Kết quả mong đợi |
| --- | --- | --- |
| **PER01** | Thiết bị hỗ trợ BLE, user chọn tìm | Scan bắt đầu đúng quyền/lifecycle |
| **PER02** | Thiết bị không hỗ trợ BLE | Không crash; hiển thị phương án khác |
| **PER03** | Bluetooth OFF | `RADIO_OFF`, không busy retry |
| **PER04** | Android 12+ thiếu `BLUETOOTH_SCAN` | Không scan; request theo user action |
| **PER05** | Android thiếu `BLUETOOTH_CONNECT` | Không gọi GATT trái quyền |
| **PER06** | Android legacy scan cần location | Xin/kiểm tra quyền theo OS/target |
| **PER07** | Dùng `neverForLocation` với beacon filter | Review ảnh hưởng mất advertisement |
| **PER08** | Scan hai thiết bị trùng tên | Không auto-trust thiết bị sai |
| **PER09** | Scan timeout | Dừng scan, UI cho chủ động thử lại |
| **PER10** | Scan callback đến sau user cancel | Không tự kết nối |
| **PER11** | `connectGatt` trả handle nhưng chưa callback | Không đặt connected/ready ngay |
| **PER12** | onConnectionStateChange fail | Cleanup/retry có điều kiện |
| **PER13** | GATT connected nhưng discovery fail | Không READY |
| **PER14** | Thiếu service/characteristic bắt buộc | `SERVICES_INCOMPATIBLE` |
| **PER15** | CCCD write fail | Không coi subscribed |
| **PER16** | CCCD chỉ hỗ trợ indication | Chọn đúng value theo property |
| **PER17** | Handshake với giả thiết bị tên giống | `UNTRUSTED`, không lưu sample |
| **PER18** | Firmware protocol version mới | Negotiation/migration hoặc incompatible |
| **PER19** | Android callback cũ của characteristic | Snapshot bytes, không dùng mutable value sai |
| **PER20** | API 33+ writeCharacteristic mới | Bytes + status code + callback được xử lý |
| **PER21** | MTU nhỏ hơn kích thước frame | Framing/fragmentation đúng protocol |
| **PER22** | Notification fragment mất | Không commit frame hỏng |
| **PER23** | Duplicate measurement sequence | Không lưu trùng sample |
| **PER24** | Sample timestamp cũ | Không hiển thị “đang đo mới” |
| **PER25** | Android user bấm disconnect | Không auto-reconnect |
| **PER26** | Mất sóng bất ngờ | Backoff/jitter và cleanup đúng |
| **PER27** | 5 attempts reconnect thất bại | Dừng/hiển thị cần thao tác |
| **PER28** | Bluetooth tắt giữa backoff | Hoãn đến khi điều kiện được khôi phục |
| **PER29** | Đổi Meter A → B khi callback A đang chờ | Bỏ dữ liệu generation cũ |
| **PER30** | Kết nối lại nhưng chưa subscribe | Không READY |
| **PER31** | GATT handle đã close | Không tiếp tục gửi operations lên handle cũ |
| **PER32** | Android Activity xoay màn hình | Không tạo hai GATT sessions |
| **PER33** | Android foreground service bị OS giới hạn | Không hứa kết nối luôn online |
| **PER34** | Android CDM association có sẵn | Không coi là radio link hay device authentication |
| **PER35** | iOS central `.poweredOff` | Không scan; trạng thái blocked |
| **PER36** | iOS central `.unauthorized` | Không connect trái permission |
| **PER37** | iOS `didConnect` trước service discovery | Không READY |
| **PER38** | iOS `didUpdateNotificationStateFor` lỗi | Không READY |
| **PER39** | iOS `willRestoreState` có peripheral | Gắn delegate, revalidate session |
| **PER40** | iOS không có restored peripherals | Fallback discovery theo điều kiện |
| **PER41** | iOS app force quit | Không giả định restoration tự xảy ra |
| **PER42** | iOS background scan chậm | UX không hứa tìm tức thời |
| **PER43** | USB device detach giữa read | Close handle, không commit frame dở |
| **PER44** | USB attach lại nhận deviceId khác | Re-enumerate, revalidate identity |
| **PER45** | Wi-Fi gateway đổi IP | Re-discover và xác minh endpoint |
| **PER46** | iOS local-network permission bị từ chối | Giữ core feature và báo đúng |
| **PER47** | BLE pairing/bond có nhưng app handshake sai | Từ chối data, không auto-trust |
| **PER48** | Command đã thực thi nhưng ACK mất | Status query/dedup, không double-execute |
| **PER49** | Process death giữa command | Unknown outcome được khôi phục |
| **PER50** | Account A logout, B login khi M7 vẫn connected | Không ghi sample A vào B |
| **PER51** | Worker sync sample A trong phiên B | Không dùng token B cho A |
| **PER52** | Backend 403 dù BLE READY | Không báo server synced; xử lý AuthZ |
| **PER53** | TalkBack/VoiceOver khi disconnect | Trạng thái/giải pháp rõ, không spam |
| **PER54** | Analytics/crash report chứa secret/device data | Không log secret/PII/raw frame nhạy cảm |

### 38.1. Test harness

**Unit tests:** pure state reducer, generation guards, retry budget, decoder/CRC/MAC validation, dedup và command result classification.

**Integration tests:** fake GATT/CoreBluetooth adapter phát callback theo thứ tự chủ động; local DB transaction; outbox; protocol codec.

**Device tests:** ít nhất hai peripheral cùng model, một peripheral khác firmware, Android nhiều OS/target, iPhone/iPad được hỗ trợ, radio OFF/ON, đi ra khỏi vùng phủ, lock/unlock, app suspend/relaunch.

**Adversarial tests:** giả advertisement tên giống, malicious characteristic data, replay sequence, wrong tenant report, stale callback và firmware mismatch.

**Fault injection:** mất kết nối sau write trước ACK, onDescriptorWrite lỗi, process kill sau local commit, peripheral reboot, duplicate notifications.

**Không chỉ chạy trên giả lập:** BLE radio, background scheduling, pairing và firmware variations cần test trên thiết bị thật khi release phụ thuộc các hành vi đó.

## 39. Bài tập thực hành

### 39.1. Đề bài

Bạn phụ trách FieldReports trên Android và iOS. Một máy đo BLE giả định **Meter M7** có:

- Một service GATT dành cho phép đo.
- Một characteristic đo gửi notification.
- Một characteristic nhận command và một characteristic trả ACK/status.
- Firmware có protocol version, sample sequence và device identity handshake.
- Người dùng có thể đo offline, gắn samples vào report R-104 thuộc account A/tenant X.
- Có thể chuyển từ Meter A sang B, logout A/login B và app bị OS dừng.
- Server cần kiểm tra quyền khi sync samples.

Thiết kế cũ:

~~~text
onDiscovered:
    selectDeviceWithHighestRssi()
    isConnected = true

onConnectGattReturned:
    ui.show("Sẵn sàng đo")
    startReadingAllCharacteristics()

onNotification:
    reportDatabase.insert(
        currentSession.reportId,
        rawBytes
    )

onDisconnect:
    while(true):
        reconnectImmediately()

onTimeout:
    sendNewCommandIdAgain()

onAppStart:
    if prefs.lastConnected:
        ui.show("Đang kết nối")
        markSessionReady()

onLogout:
    keepGlobalGattCallbacks()
    syncAllWithCurrentToken()
~~~

### 39.2. Nhiệm vụ

1. Liệt kê **ít nhất 15 lỗi** trong thiết kế cũ.
2. Vẽ state machine từ IDLE/SCANNING đến READY và DISCONNECTED/BACKOFF.
3. Phân biệt discovered, paired/bonded, connected, subscribed và app-authenticated.
4. Thiết kế identity verification không chỉ dựa trên tên/MAC/RSSI.
5. Tạo Android manifest tối thiểu cho BLE central với các permission theo OS/target.
6. Viết Activity Result permission flow khi user chọn “Tìm thiết bị”.
7. Viết Kotlin GATT callback adapter đẩy state/events vào coordinator.
8. Giải thích vì sao `connectGatt` và `discoverServices` là asynchronous.
9. Mô tả CCCD subscription và callback xác nhận.
10. Lập quy tắc GATT operation queue, xử lý MTU/fragmentation.
11. Phân biệt user disconnect với unexpected disconnect và retry budget.
12. Viết CoreBluetooth central flow với delegate và `CBPeripheral`.
13. Giải thích cách CoreBluetooth state preservation/restoration được opt in, giới hạn force quit và background.
14. So sánh BLE với Android USB và iOS ExternalAccessory/Wi-Fi gateway.
15. Thiết kế command C-17 có idempotency/status query sau timeout.
16. Tạo generation guard ngăn Meter A callback vào phiên B.
17. Phối hợp account A/X, report R-104, local sample transaction và backend AuthZ.
18. Chọn ít nhất **25 ca** từ PER01–PER54 để tạo test plan, có radio/power/permission/lifecycle/security.
19. Đề xuất telemetry an toàn và release gate.
20. Trình bày phương án fallback khi thiếu Bluetooth/permission hoặc sensor không khả dụng.

### 39.3. Mẫu báo cáo

~~~text
A. Sơ đồ state machine và protocol sequence

B. Bảng phân biệt:
   - Physical link
   - Pairing/bonding
   - Service/notification readiness
   - Application identity
   - User/tenant authorization

C. Bảng test:
   - caseId, platform, test setup
   - event sequence / injected failure
   - expected state
   - actual state / verdict

D. Quyết định phát hành:
   - Permission/privacy checks
   - Background policy
   - Firmware interoperability
   - Security review
   - Rollback/recovery behavior
~~~

### 39.4. Gợi ý tự đối chiếu

<details>
<summary>Mở sau khi tự hoàn thành</summary>

**BLE:** `CONNECTED` không đủ; cần discovery, CCCD subscribe, handshake và kiểm tra phiên. Notification không tự là ACK cho command.

**Android:** `BLUETOOTH_SCAN/CONNECT` theo OS/target, `connectGatt` bất đồng bộ; close handle khi xong; tránh deprecated mutable-value APIs khi API mới có. WorkManager không duy trì GATT link vô hạn.

**iOS:** `CBCentralManager` phải `.poweredOn`; giữ `CBPeripheral` và delegate; opt in state restoration với stable manager UID, xử lý `willRestoreState`, không hứa force quit được auto restore.

**Protocol:** Device identity khác Bluetooth name/UUID; command idempotency/status query cần để xử lý timeout có side effects.

**Session:** Sample gắn đúng device-generation-account-tenant-report; callback cũ không ghi vào phiên mới.

**Testing:** Chạy đủ radio OFF/ON, mất kết nối, callback đảo thứ tự, app restart, device reboot, account switch, background và two-device spoof tests.

</details>

## 40. Checklist triển khai và phát hành

- [ ] Đã chọn công nghệ phù hợp (BLE, Classic, USB, Wi-Fi).
- [ ] Có firmware protocol specification và version negotiation.
- [ ] Định nghĩa rõ `discovered`, `connected`, `subscribed`, `ready` và `synced`.
- [ ] READY chỉ khi service/CCCD/handshake và policy thỏa.
- [ ] Không tin BLE name, RSSI, MAC hoặc platform peripheral ID như security identity.
- [ ] Có onboarding/identity verification theo threat model.
- [ ] Android permission model được kiểm tra theo OS/target SDK.
- [ ] `neverForLocation` chỉ dùng khi cam kết đúng và biết ảnh hưởng scan.
- [ ] Không scan liên tục ngoài user intent/background policy.
- [ ] Không giả định `connectGatt` hoàn thành connection tức thời.
- [ ] Mỗi GATT handle có owner và cleanup/close path.
- [ ] Có timeouts cho scan, connect, discovery, CCCD, handshake.
- [ ] Descriptor CCCD được ghi và callback xác nhận.
- [ ] GATT operations có queue, serialization và timeout.
- [ ] API 33+ Android characteristic write dùng byte-snapshot API khi thích hợp.
- [ ] Có kiểm soát MTU, packet size, fragmentation/reassembly.
- [ ] Sample có sequence/timestamp/quality; duplicate được phát hiện.
- [ ] Không tự retry command có side effect khi outcome chưa rõ.
- [ ] User disconnect không kích hoạt auto-reconnect.
- [ ] Reconnect có backoff, jitter, retry budget và điểm dừng.
- [ ] Radio OFF/permission denied/device untrusted không bị retry vô hạn.
- [ ] Không giữ Bluetooth connection owner chỉ trong Activity/SwiftUI View.
- [ ] Android background strategy theo foreground service/companion rules khi cần.
- [ ] WorkManager chỉ dùng cho công việc thích hợp, không hứa giữ link liên tục.
- [ ] iOS có Bluetooth purpose string và background modes chỉ khi cần.
- [ ] CoreBluetooth callbacks được xử lý trên queue/lifecycle phù hợp.
- [ ] iOS restoration identifier ổn định và `willRestoreState` được xử lý nếu opt in.
- [ ] Không giả định iOS user force quit vẫn tự restore.
- [ ] Không restore `READY=true` từ local preferences sau cold start.
- [ ] USB permission/detach hoặc Wi-Fi local-network policy được tính nếu có.
- [ ] Device/account/report generation guards chống callback cũ.
- [ ] Logout/account switch không tạo cross-tenant sample contamination.
- [ ] Local sample transaction tồn tại qua process death.
- [ ] Backend AuthN/AuthZ độc lập với việc thiết bị BLE connected.
- [ ] Outbox giữ operation ID và stable idempotency key theo API contract.
- [ ] Logs không chứa key, raw private data, report payload hoặc token.
- [ ] UI có nhãn rõ cho chuẩn bị, ready, disconnect và reconnect.
- [ ] TalkBack/VoiceOver, text scaling và fallback được kiểm tra.
- [ ] Có test hai máy cùng tên và thiết bị firmware khác.
- [ ] Có test lost ACK sau command và reconnect reconciliation.
- [ ] Có test airplane mode/radio OFF/ON, permission revoke.
- [ ] Có test Android process death và iOS state restoration đúng điều kiện.
- [ ] Có test Bluetooth scan/background policy trên thiết bị thật.
- [ ] Có test user disconnect, retry exhaustion và account switch.
- [ ] Release gate chặn false READY, stale sample và silent data loss.

## Tài liệu tham khảo

Các tài liệu dưới đây dùng để đối chiếu **API, giới hạn nền và privacy**. Kiểm tra OS/SDK/firmware thực tế khi triển khai. UUID, giao thức và thời gian retry trong bài chỉ là ví dụ.

1. [Android Developers — Bluetooth overview](https://developer.android.com/develop/connectivity/bluetooth).
2. [Android Developers — BLE overview](https://developer.android.com/develop/connectivity/bluetooth/ble/ble-overview).
3. [Android Developers — Find BLE devices](https://developer.android.com/develop/connectivity/bluetooth/ble/find-ble-devices).
4. [Android Developers — Connect to GATT server](https://developer.android.com/develop/connectivity/bluetooth/ble/connect-gatt-server).
5. [Android Developers — Transfer BLE data](https://developer.android.com/develop/connectivity/bluetooth/ble/transfer-ble-data).
6. [Android Developers — Bluetooth permissions](https://developer.android.com/develop/connectivity/bluetooth/bt-permissions).
7. [Android Developers — BluetoothGatt API](https://developer.android.com/reference/android/bluetooth/BluetoothGatt).
8. [Android Developers — BluetoothGattCallback](https://developer.android.com/reference/android/bluetooth/BluetoothGattCallback).
9. [Android Developers — BluetoothLeScanner](https://developer.android.com/reference/android/bluetooth/le/BluetoothLeScanner).
10. [Android Developers — Companion device pairing](https://developer.android.com/develop/connectivity/bluetooth/companion-device-pairing).
11. [Android Developers — Companion Device Manager](https://developer.android.com/reference/android/companion/CompanionDeviceManager).
12. [Android Developers — Foreground services](https://developer.android.com/develop/background-work/services/fgs).
13. [Android Developers — Foreground service types](https://developer.android.com/develop/background-work/services/fgs/service-types).
14. [Android Developers — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager).
15. [Android Developers — USB host](https://developer.android.com/develop/connectivity/usb/host).
16. [Android Developers — Nearby Wi-Fi devices permission](https://developer.android.com/develop/connectivity/wifi/wifi-permissions).
17. [Apple Developer — Core Bluetooth](https://developer.apple.com/documentation/corebluetooth).
18. [Apple Developer — CBCentralManager](https://developer.apple.com/documentation/corebluetooth/cbcentralmanager).
19. [Apple Developer — CBCentralManagerDelegate](https://developer.apple.com/documentation/corebluetooth/cbcentralmanagerdelegate).
20. [Apple Developer — CBPeripheral](https://developer.apple.com/documentation/corebluetooth/cbperipheral).
21. [Apple Developer — CBPeripheralDelegate](https://developer.apple.com/documentation/corebluetooth/cbperipheraldelegate).
22. [Apple Developer — Core Bluetooth Background Processing](https://developer.apple.com/library/archive/documentation/NetworkingInternetWeb/Conceptual/CoreBluetooth_concepts/CoreBluetoothBackgroundProcessing/CoreBluetoothBackgroundProcessing.html).
23. [Apple Developer — CBCentralManagerOptionRestoreIdentifierKey](https://developer.apple.com/documentation/corebluetooth/cbcentralmanageroptionrestoreidentifierkey).
24. [Apple Developer — Central Manager State Restoration Options](https://developer.apple.com/documentation/corebluetooth/central-manager-state-restoration-options).
25. [Apple Developer — centralManager(_:willRestoreState:)](https://developer.apple.com/documentation/corebluetooth/cbcentralmanagerdelegate/centralmanager(_:willrestorestate:)).
26. [Apple Developer — ExternalAccessory](https://developer.apple.com/documentation/externalaccessory).
27. [Apple Developer — Local network privacy](https://developer.apple.com/documentation/technotes/tn3179-understanding-local-network-privacy).
28. [Apple Developer — Info.plist NSBluetoothAlwaysUsageDescription](https://developer.apple.com/documentation/bundleresources/information-property-list/nsbluetoothalwaysusagedescription).
29. [Apple Developer — BackgroundTasks](https://developer.apple.com/documentation/backgroundtasks).
30. [Bluetooth SIG — Assigned Numbers](https://www.bluetooth.com/specifications/assigned-numbers/).
31. [Bluetooth SIG — Core Specification](https://www.bluetooth.com/specifications/specs/core-specification/).
32. [OWASP MASVS — Platform Interaction](https://mas.owasp.org/MASVS/07-MASVS-PLATFORM/).
33. [OWASP MASVS — Cryptography](https://mas.owasp.org/MASVS/06-MASVS-CRYPTO/).
34. [Android Developers — Android Keystore](https://developer.android.com/privacy-and-security/keystore).
35. [Apple Developer — Keychain Services](https://developer.apple.com/documentation/security/keychain-services).

**Ghi nhớ:** **Mất kết nối là một sự kiện bình thường của thiết bị di động, không phải ngoại lệ hiếm gặp.** Một hệ thống tốt phải biết **thiết bị nào**, **phiên nào**, **đã sẵn sàng tới đâu**, **lệnh nào có thể đã thực thi**, và **mẫu đo thuộc tài khoản/báo cáo nào**. Android BluetoothGatt và iOS CoreBluetooth cung cấp callbacks và cơ chế nền có điều kiện; ứng dụng chịu trách nhiệm state machine, giới hạn retry, xác minh danh tính, bảo vệ dữ liệu và khôi phục đúng ngữ cảnh. Chỉ khi tách rõ **transport link, application protocol, local persistence và backend authorization**, app mới reconnect mà không phát sinh lệnh trùng, dữ liệu sai hoặc trạng thái “đã kết nối” giả.
