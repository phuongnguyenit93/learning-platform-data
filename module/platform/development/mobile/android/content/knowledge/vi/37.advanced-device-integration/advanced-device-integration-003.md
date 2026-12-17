# Xử lý quyền Nearby theo phiên bản và loại thao tác

Một ứng dụng Android viết bằng **Kotlin và Jetpack Compose** có thể cần tìm thiết bị Bluetooth Low Energy (BLE) ở gần, kết nối với một thiết bị đã ghép đôi, phát quảng bá BLE, tìm máy khác qua **Wi‑Fi Direct**, tạo **Wi‑Fi Aware** session, hoặc gửi ghi chú qua một socket trên mạng LAN. Những thao tác ấy cùng liên quan đến “thiết bị gần đây” (*Nearby devices*), nhưng **không dùng một quyền duy nhất** và không có cùng điều kiện thực thi trên mọi Android.

Trên Android 11, quét BLE thường cần **quyền vị trí**. Trên Android 12, ứng dụng target API 31+ sử dụng **`BLUETOOTH_SCAN`**, **`BLUETOOTH_CONNECT`**, **`BLUETOOTH_ADVERTISE`** đúng theo hành động. Trên Android 13, các API quản lý thiết bị Wi‑Fi gần đây có thêm **`NEARBY_WIFI_DEVICES`**; nhưng `WifiManager.startScan()` và `getScanResults()` vẫn có thể cần `ACCESS_FINE_LOCATION`. Từ Android 17, ứng dụng target 37+ truy cập mạng nội bộ qua socket/mDNS có quy tắc **`ACCESS_LOCAL_NETWORK`** riêng. Vì vậy, một màn hình “Đã cho phép Nearby” vẫn chưa chứng minh **mọi API** đều dùng được.

Bài **“Xử lý quyền Nearby theo phiên bản và loại thao tác”** thuộc chương **Tích hợp mở rộng** của chương trình **ANDROID_APPLICATION_DEVELOPMENT**. Ta xây một ví dụ trao đổi ghi chú gần nhau, có **Compose, ViewModel, Room, WorkManager**, quyền Android theo API/target, phương án ít quyền hơn như **CompanionDeviceManager**, xử lý từ chối/thu hồi, an toàn dữ liệu, kiểm thử và bài tập.

> **Bất biến:** Luôn xác định **thao tác cần thực hiện** trước khi chọn permission. `SCAN` không thay `CONNECT`, `NEARBY_WIFI_DEVICES` không thay quyền đọc kết quả quét access point, quyền Nearby không tự cấp quyền đến **LAN sockets** ở target Android 17, và việc user cấp permission không chứng minh radio đang bật, thiết bị hỗ trợ tính năng hay peer đã được xác thực.

## 1. Kết quả học tập

Sau bài này, bạn có thể:

1. Phân biệt **Bluetooth Classic**, **BLE**, **Wi‑Fi Direct/P2P**, **Wi‑Fi Aware**, **local-only hotspot**, **LAN/NSD** và **UWB/Ranging**.
2. Giải thích sự khác nhau giữa `Build.VERSION.SDK_INT`, `targetSdk`, `compileSdk` và phần cứng của máy.
3. Xây bảng **thao tác → API Android → quyền Manifest → quyền runtime → điều kiện bổ sung**.
4. Chọn `BLUETOOTH_SCAN` cho scan, `BLUETOOTH_CONNECT` cho giao tiếp, `BLUETOOTH_ADVERTISE` cho advertising trên Android 12+ khi app target phù hợp.
5. Dùng `BLUETOOTH`/`BLUETOOTH_ADMIN` và `ACCESS_FINE_LOCATION` đúng phạm vi trên các phiên bản cũ.
6. Hiểu `android:usesPermissionFlags="neverForLocation"` là **cam kết sử dụng dữ liệu**, không phải mẹo né mọi quyền vị trí; một số BLE beacons có thể bị lọc.
7. Xin `NEARBY_WIFI_DEVICES` cho Wi‑Fi Direct/Aware/local hotspot trên Android 13+ target 33+, nhưng không quên ngoại lệ của Wi‑Fi scan results.
8. Phân biệt `NEARBY_WIFI_DEVICES` với `ACCESS_LOCAL_NETWORK` từ Android 17 target 37+ khi dùng socket/mDNS trên LAN.
9. Biết khi nào cần `UWB_RANGING` (Jetpack UWB), `RANGING` (Android 16+ Ranging module) và trường hợp Android 17 DL‑TDoA yêu cầu location.
10. Dùng Activity Result API/Compose xin đúng tập quyền ngay lúc người dùng bấm nút; không phát prompt khi recomposition.
11. Kiểm tra **permission, Bluetooth/Wi‑Fi state, hardware support, account/session và lifecycle** sát trước mỗi API call.
12. Xử lý permission denied/thu hồi, Bluetooth tắt, Location Services tắt, scan timeout và peer không hiện mà không báo sai.
13. Sử dụng `CompanionDeviceManager` cho việc chọn thiết bị đồng hành mà không bắt app tự quét toàn bộ.
14. Hạn chế scan, stop/release callback/GATT và tránh quét vô hạn trong background.
15. Thiết kế bảo mật **peer discovery ≠ authenticated peer**, bảo vệ dữ liệu ghi chú cá nhân trước khi truyền.
16. Tách quá trình **phát hiện/kết nối gần** khỏi **Room outbox + WorkManager** đồng bộ server.
17. Viết unit tests cho bảng chính sách và instrumentation tests cho API/target × hành động × grant.
18. Xử lý các tình huống với dữ kiện cụ thể về scan, connect, Wi‑Fi Direct, LAN, UWB và quyền bị thu hồi.

## 2. Tình huống xuyên suốt: chuyển ghi chú gần nhau

Ứng dụng **Notes Offline** vốn lưu note vào Room rồi đồng bộ lên cloud bằng WorkManager. Nhóm muốn thêm chức năng **“Gửi ghi chú tới thiết bị ở gần”**:

| Mã | Tính năng | Cách dự kiến |
| --- | --- | --- |
| N1 | Tìm máy nhận trong phạm vi gần | BLE scan service UUID |
| N2 | Bắt tay và xác minh người nhận | BLE GATT hoặc kênh kết nối đã chọn |
| N3 | Máy nhận tự giới thiệu để bên kia tìm thấy | BLE advertise, chỉ khi role receiver |
| N4 | Truyền một gói note lớn không cần Internet | Wi‑Fi Direct hoặc Wi‑Fi Aware data path |
| N5 | Tìm một dịch vụ ghi chú đang chạy trên cùng LAN | mDNS/NSD + socket nếu app có use case này |
| N6 | Đồng bộ những mutation của note với máy chủ sau đó | **Room outbox + WorkManager**, độc lập với radio discovery |
| N7 | Tùy chọn “đưa máy lại gần để xác nhận” | UWB/Ranging trên thiết bị có hỗ trợ |

Giả định:

- User A trên điện thoại **P1**, user B trên điện thoại **P2**; hai người đang chủ động chọn gửi/nhận ghi chú.
- Note của A có `noteId=N01`; B cũng có thể có một note `N01` độc lập. Không được đồng nhất hai note chỉ vì trùng ID.
- **Không sử dụng BLE/Wi‑Fi/UWB để suy ra vị trí địa lý** trong luồng chia sẻ chuẩn của bài.
- Nếu có tính năng riêng “Xác định vị trí bằng sóng” thì đó là **chính sách dữ liệu khác**, không được tự dùng `neverForLocation`.
- App không tự tìm/sao chép toàn bộ ghi chú của thiết bị bên cạnh; user phải chọn **note cụ thể** và **người nhận cụ thể**.
- Các tính năng không được hỗ trợ trên máy phải có fallback, không chặn việc lưu text vào Room.

### 2.1. Tách nghiệp vụ khỏi radio

```text
Compose: A chọn "Gửi N01" tới P2
    ↓
Permission gate theo LOẠI thao tác
    ↓
Discover peer (BLE / Wi‑Fi)
    ↓
Xác minh danh tính/khóa phiên của P2
    ↓
User xác nhận note N01 & người nhận B
    ↓
Transfer qua kết nối đã bảo vệ
    ↓
B xác nhận nhận/ghi local note
    ↓
A ghi trạng thái transfer vào Room
    ↓
WorkManager cloud sync riêng, nếu cần
```

**BLE discovery không phải giao thức ủy quyền.** Địa chỉ MAC, tên quảng bá hoặc RSSI không chứng minh máy nhận thuộc người dùng B; có thể bị giả mạo hoặc thay đổi vì privacy.

## 3. “Nearby devices” là nhóm quyền, không phải một API duy nhất

| Tên | Là gì? | Điều dễ nhầm |
| --- | --- | --- |
| **Nearby devices permission group** | Nhóm runtime permissions cho một số kết nối thiết bị gần | Không phải một tên quyền `android.permission.NEARBY_DEVICES` dùng chung |
| `BLUETOOTH_SCAN` | Quét/phát hiện thiết bị Bluetooth trên Android 12+ theo target | Không tự cấp `BLUETOOTH_CONNECT` |
| `BLUETOOTH_CONNECT` | Giao tiếp/kết nối hoặc truy cập một số thông tin Bluetooth | Không tự cấp `BLUETOOTH_ADVERTISE` |
| `BLUETOOTH_ADVERTISE` | Phát BLE advertising hoặc làm thiết bị discoverable theo trường hợp | Không tự thay quyền scan |
| `NEARBY_WIFI_DEVICES` | Quản lý một số kết nối thiết bị Wi‑Fi gần trên Android 13+ | Không đủ cho mọi API quét Wi‑Fi/location |
| `ACCESS_LOCAL_NETWORK` | Truy cập mạng LAN rộng trên Android 17 target 37+ | Không thay Bluetooth/GATT permission |
| `UWB_RANGING` | Runtime permission cho UWB API tương ứng | Không đồng nghĩa quyền framework `RANGING` |
| `RANGING` | Quyền cho Android 16+ unified Ranging module | Có ngoại lệ Android 17 DL‑TDoA dùng location |

Khi Android hiển thị một hộp thoại **Nearby devices**, tên nhóm trên UI có thể bao gồm nhiều quyền. Nhưng **adapter vẫn phải kiểm tra quyền cụ thể** trước hành động cụ thể. User có thể thu hồi quyền từ Settings, và thay đổi trạng thái radio nằm ngoài mô hình permission.

### 3.1. Không xin “mọi quyền Nearby” từ lúc mở app

Nếu user chỉ đang viết note text, không có lý do xin Bluetooth scan/advertise, Wi‑Fi nearby hoặc LAN permission. Chỉ xin khi user chủ động bấm **Tìm thiết bị**, **Kết nối**, **Bật nhận**, hoặc **Truyền qua LAN**, và chỉ xin những quyền **được yêu cầu bởi bước đó**.

### 3.2. Một hành động có thể cần nhiều lớp

Ví dụ **gửi note qua Wi‑Fi Direct** có thể gồm:

1. **Tìm peer:** quyền discovery theo API/target.
2. **Yêu cầu kết nối:** quyền Wi‑Fi P2P và điều kiện hardware.
3. **Mở socket khi đã có nhóm P2P:** `INTERNET` và, ở Android 17 target 37+ nếu traffic thuộc local network protections, quyền LAN/ngoại lệ phù hợp.
4. **Truyền nội dung bảo mật:** xác minh peer ở tầng ứng dụng và mã hóa/ủy quyền độc lập với permissions.
5. **Lưu trạng thái:** Room transaction và retry phù hợp, không dùng permission grant làm ACK.

## 4. Android version và targetSdk là hai biến

| Mức | Câu hỏi |
| --- | --- |
| `minSdk` | Máy Android thấp nhất mà app hỗ trợ? |
| `compileSdk` | Có thể biên dịch API constants, types, callbacks nào? |
| `targetSdk` | Những behavior changes tương ứng áp dụng cho app? |
| `Build.VERSION.SDK_INT` | Máy đang chạy API nào? |
| Device feature | Máy thật có BLE advertiser, Wi‑Fi P2P, Wi‑Fi Aware, UWB hay không? |
| User/system state | Bluetooth/Wi‑Fi/Location Services có bật? Permission hiện tại còn không? |

**Không** đọc `targetSdk=35` rồi kết luận máy phải chạy Android 15. Một bản APK target 35 có thể chạy trên API 29 nếu minSdk cho phép; nó cần cách xử lý quyền legacy phù hợp. Ngược lại, một app target cũ trên máy Android mới có thể chịu compatibility behavior khác với app target mới.

## 5. Ma trận thời kỳ cho từng nền tảng

| Device API / mục tiêu | Bluetooth scan/connect/advertise | Wi‑Fi nearby | LAN/socket local | Ranging |
| --- | --- | --- | --- | --- |
| Android 6–11 (API 23–30) | `BLUETOOTH`/`BLUETOOTH_ADMIN`; scan thường cần runtime location, thực tế ưu tiên `FINE` trên API 29–30 | Wi‑Fi Direct/Aware/hotspot dùng location và quyền Wi‑Fi API tương ứng | `INTERNET` cho sockets thông thường | Không giả định có UWB |
| Android 12–12L (API 31–32), app target 31+ | `SCAN/CONNECT/ADVERTISE` theo hành động; `neverForLocation` chỉ khi đúng | Nhiều Wi‑Fi nearby APIs vẫn cần `ACCESS_FINE_LOCATION` | `INTERNET`; chưa có runtime LAN permission model mới | UWB trên phần cứng được hỗ trợ |
| Android 13–15 (API 33–35), app target 33+ | Như Android 12 | `NEARBY_WIFI_DEVICES` cho Wi‑Fi Direct/Aware/hotspot; **Wi‑Fi AP scan results vẫn có trường hợp cần FINE** | `INTERNET` với điều kiện network thông thường | Theo thư viện/API tương ứng |
| Android 16 (API 36) | Như trên, phải xét quota/lifecycle | Như trên | Có thử nghiệm Local Network Protections bằng compat flag; không là yêu cầu chung giống target 37 | Framework `RANGING` trên device hỗ trợ |
| Android 17 (API 37), app target 37+ | Vẫn kiểm tra quyền Bluetooth theo hành động | `NEARBY_WIFI_DEVICES` còn đúng cho Wi‑Fi API yêu cầu | `ACCESS_LOCAL_NETWORK` runtime cho broad local traffic; có system-mediated picker alternatives | `RANGING`, và một số phép đo như UWB DL‑TDoA có prerequisite location khác |

Nguồn Android Developers về [Bluetooth permissions](https://developer.android.com/develop/connectivity/bluetooth/bt-permissions), [Wi‑Fi permissions](https://developer.android.com/develop/connectivity/wifi/wifi-permissions), [Local Network Permission](https://developer.android.com/privacy-and-security/local-network-permission), [Ranging](https://developer.android.com/develop/connectivity/ranging).

**Giới hạn của bảng:** Đây là guide cho các app hiện đại có target tương ứng. App **target cũ chạy trên OS mới** có compatibility rules và permission migration riêng. Không chỉ if `SDK_INT>=31` rồi giả định app đã target 31; phải kiểm tra cả target và điều kiện từng API, đồng thời nâng target theo yêu cầu phát hành.

## 6. Bảng thao tác → quyền: phần cốt lõi của bài

| Thao tác | Android API / lớp | Quyền runtime khi target hiện đại | Các điều kiện khác |
| --- | --- | --- | --- |
| Quét BLE | `BluetoothLeScanner.startScan` | Android 12+: `BLUETOOTH_SCAN`; Android cũ: `ACCESS_FINE_LOCATION` trong điều kiện tương ứng | Bluetooth bật, BLE hỗ trợ; location services trên một số OS/chế độ |
| Đọc thông tin/thiết bị đã ghép đôi, kết nối GATT | `BluetoothAdapter.bondedDevices`, `BluetoothDevice.connectGatt` | Android 12+: `BLUETOOTH_CONNECT` | Radio, device tồn tại, peer thật sự cho phép |
| BLE advertise/thiết bị discoverable | `BluetoothLeAdvertiser.startAdvertising`, discoverability API | Android 12+: `BLUETOOTH_ADVERTISE` | Có BLE advertiser, trạng thái Bluetooth, role chính xác |
| Classic Bluetooth discovery | `BluetoothAdapter.startDiscovery` | Android 12+: `BLUETOOTH_SCAN`, có thể cần `CONNECT` với metadata/connection | Loại API, target, radio |
| Wi‑Fi Direct tìm/kết nối peer | `WifiP2pManager.discoverPeers/connect` | Android 13 target 33+: `NEARBY_WIFI_DEVICES`; bản cũ: `ACCESS_FINE_LOCATION` | `CHANGE_WIFI_STATE`, `ACCESS_WIFI_STATE`, network state, Wi‑Fi/hardware |
| Wi‑Fi Aware publish/subscribe | `WifiAwareManager` | Android 13 target 33+: `NEARBY_WIFI_DEVICES`; cũ: location | Aware support, Wi‑Fi/Location state, availability |
| Local-only hotspot | `WifiManager.startLocalOnlyHotspot` | Android 13 target 33+: `NEARBY_WIFI_DEVICES`; cũ: location | Hardware/SoftAP, reservation lifecycle |
| Quét AP/đọc danh sách SSID | `WifiManager.startScan/getScanResults` | `ACCESS_FINE_LOCATION` **vẫn có thể bắt buộc** trên Android 13+ | Wi‑Fi scan throttling và location services; quyền Wi‑Fi state |
| Tra cứu mDNS/NSD hoặc socket LAN | `NsdManager`, TCP/UDP/mDNS | Android 17 target 37+: `ACCESS_LOCAL_NETWORK` hoặc system picker/exception | `INTERNET`, connectivity, socket/data path, peer trust |
| Jetpack UWB ranging | Jetpack Core UWB | `UWB_RANGING` theo device/feature | UWB hardware, secure OOB, availability |
| Android 16+ Ranging module | `RangingManager` | `RANGING` theo module; một số Android 17 DL‑TDoA cần location | Hardware, role, secure OOB, background restrictions |

**Cẩn trọng:** Các API thường có **manifest permissions khác** ngoài quyền runtime được nêu. Ví dụ Wi‑Fi Direct cần `INTERNET`, `ACCESS_WIFI_STATE`, `CHANGE_WIFI_STATE` và có thể `ACCESS_NETWORK_STATE`. BLE GATT cần giao tiếp đúng lifecycle. Ngoài permission, Android có thể trả kết quả lỗi vì trạng thái phần cứng hay quota.

## 7. BLE trên Android 11 trở xuống

### 7.1. Các quyền legacy

Đối với app hỗ trợ API cũ:

- `BLUETOOTH` cho giao tiếp Bluetooth Classic/BLE.
- `BLUETOOTH_ADMIN` khi cần discovery/điều khiển các thiết lập Bluetooth legacy.
- `ACCESS_FINE_LOCATION` cho Bluetooth scan trên những bản cần location; đặc biệt từ Android 10, nhiều luồng scan yêu cầu FINE thay vì chỉ COARSE.
- Với scan theo background trên Android cũ, có các tình huống đòi `ACCESS_BACKGROUND_LOCATION` theo API/target và nguồn vị trí; **không** xin background location chỉ để WorkManager upload note đã lưu.

Tài liệu Android khuyên khai báo `BLUETOOTH`/`BLUETOOTH_ADMIN` **`android:maxSdkVersion="30"`** khi app đã chuyển sang quyền mới cho Android 12+. Điều này làm rõ phạm vi quyền legacy, nhưng chỉ đúng khi chức năng mới đã có các khai báo tương ứng.

### 7.2. Vì sao Bluetooth scan liên quan đến vị trí?

Từ tín hiệu beacon/RSSI và thông tin AP, ứng dụng có thể suy vị trí vật lý. Trên Android cũ, mô hình permission gắn nhiều thao tác discovery với location. App không được tự coi **“tôi không hiển thị map”** là lý do đủ để bỏ permission mà platform yêu cầu.

### 7.3. Không tự bật Bluetooth hay Location Services bằng trick

Permission được cấp không bảo đảm **Bluetooth đang bật**. Một số API discovery còn cần Location Services ở trạng thái phù hợp với OS; nếu user tắt, app nên hướng dẫn họ bật nếu tự nguyện thay vì coi đó là denied runtime permission hoặc truy cập bí mật bằng cách khác.

## 8. Android 12+: Bluetooth tách thành ba quyền

```text
SCAN        -> tìm peer / đọc quảng bá
CONNECT     -> kết nối/giao tiếp/đọc thông tin nhất định
ADVERTISE   -> phát quảng bá/để peer tìm thấy

Tình huống ví dụ:
  A đang tìm B:      SCAN
  A kết nối B:       CONNECT
  B tự phát beacon:  ADVERTISE
  A vừa quét vừa kết nối: SCAN + CONNECT
```

Cả ba permission thuộc nhóm **Nearby devices** và được khai báo trong Manifest, rồi xin runtime trên những Android/target phù hợp. Android có thể hiển thị một dialog cho nhóm; tuy nhiên, **kiểm tra lại từng quyền cần thiết**, không lưu một Boolean `nearbyAllowedForever`.

### 8.1. Permission không đồng nghĩa role

Một thiết bị chỉ đóng vai *receiver advertising* không nhất thiết cần quét tất cả thiết bị xung quanh. Ngược lại, *sender scanner* không cần `BLUETOOTH_ADVERTISE` nếu không quảng bá. Xin **chính xác những quyền user đang dùng**.

### 8.2. `neverForLocation` phải là lời cam kết thật

Nếu không dùng Bluetooth scan results để suy vị trí vật lý trên Android 12+, app có thể khai:

```xml
<uses-permission
    android:name="android.permission.BLUETOOTH_SCAN"
    android:usesPermissionFlags="neverForLocation" />
```

Hệ quả:

- App khẳng định **không khai thác kết quả quét để suy vị trí**.
- Có thể bỏ nhu cầu FINE location **vì BLE scan** trên Android 12+ nếu không có tính năng location khác.
- **Một số BLE beacon bị lọc** khỏi kết quả scan, theo tài liệu. Nếu app dùng beacon loại này, phải thử trên thiết bị thật.
- Cờ này không miễn quyền `BLUETOOTH_SCAN` runtime.
- Không dùng `neverForLocation` nếu thực tế dùng RSSI/beacon triangulation để suy vị trí người dùng.
- Cờ Bluetooth không xóa yêu cầu location cho **Wi‑Fi AP scan** hoặc feature khác trong cùng ứng dụng.

Nguồn: [Bluetooth permission — strongly assert never for location](https://developer.android.com/develop/connectivity/bluetooth/bt-permissions).

## 9. Android 13+: `NEARBY_WIFI_DEVICES` cho quản lý thiết bị Wi‑Fi

Android 13 (API 33) bổ sung `NEARBY_WIFI_DEVICES` cho app **target 33+** dùng một số API quản lý kết nối lân cận qua Wi‑Fi.

Những ví dụ nằm trong phạm vi:

- Wi‑Fi Direct: `discoverPeers()` và `connect()`.
- Wi‑Fi Aware: publish/subscribe/discovery, data paths theo API.
- Local-only hotspot: `startLocalOnlyHotspot()`.
- Kết nối/định cấu hình một số thiết bị hoặc SSID gần.
- Một số use case ranging/proximity dựa Wi‑Fi theo API.

### 9.1. `neverForLocation` của Wi‑Fi

Nếu app **không sử dụng Wi‑Fi API để suy vị trí vật lý**, có thể khai:

```xml
<uses-permission
    android:name="android.permission.NEARBY_WIFI_DEVICES"
    android:usesPermissionFlags="neverForLocation" />
```

Đây là **cam kết theo cách app sử dụng dữ liệu**, không là cách tắt mọi yêu cầu location. Nếu app lấy thông tin Wi‑Fi để suy ra vị trí, không khai cờ này.

### 9.2. Ngoại lệ lớn: Wi‑Fi AP scan vẫn có thể cần FINE

Một lỗi nghiêm trọng:

```kotlin
// SAI nếu suy rằng NEARBY_WIFI_DEVICES là đủ
// cho tất cả API WifiManager:
wifiManager.startScan()
val aps = wifiManager.scanResults
```

Tài liệu [Wi‑Fi permissions](https://developer.android.com/develop/connectivity/wifi/wifi-permissions) nêu `WifiManager.startScan()` và `getScanResults()` là ví dụ **vẫn đòi ACCESS_FINE_LOCATION** ngay cả khi app target Android 13+. Bên cạnh đó còn có điều kiện về location services và scan throttling.

**Quy tắc:** Hãy chọn permission theo **method chính xác**, không theo tên package `android.net.wifi.*`.

### 9.3. Không bỏ backward compatibility

Trên Android 12L trở xuống, `NEARBY_WIFI_DEVICES` chưa tồn tại như quyền runtime cho những Wi‑Fi APIs này. Nếu hỗ trợ máy cũ, giữ `ACCESS_FINE_LOCATION` theo điều kiện thích hợp, thường dùng `android:maxSdkVersion="32"` nếu **chắc chắn** không có tính năng nào trên Android 13+ vẫn cần FINE.

Nếu ứng dụng còn gọi `getScanResults()` trên API 33+, **không** đặt `maxSdkVersion=32` cho FINE và tưởng một `NEARBY_WIFI_DEVICES` sẽ thay nó.

## 10. Android 17: Local Network Permission cho LAN traffic

**Đây là một lớp khác với Wi‑Fi Direct discovery.** Khi app dùng raw sockets, mDNS/SSDP, `NsdManager` hoặc thư viện HTTP để kết nối tới IP LAN, Android 17 (API 37) áp Local Network Protections cho app target 37+.

| App/OS | Quy tắc tổng quan |
| --- | --- |
| App target 36 trở xuống | Theo tài liệu migration, local network access vẫn có cơ chế tương thích implicit grant cùng `INTERNET`; **không request `ACCESS_LOCAL_NETWORK` như một runtime permission mới** |
| Android 16 opt-in testing | Có compat flag `RESTRICT_LOCAL_NETWORK` để thử restriction; thử nghiệm dùng `NEARBY_WIFI_DEVICES` theo hướng dẫn riêng |
| Android 17 target 37+ | `ACCESS_LOCAL_NETWORK` là runtime permission cho **broad local network access** qua TCP/UDP/NSD, trừ những flow/ngoại lệ system-mediated phù hợp |

Một kết nối đến cloud public trên Internet không vì thế tự chuyển thành “đòi LAN permission”. Ranh giới ở **địa chỉ local/network scope**, kể cả IP từ local service discovery. Android 17 tài liệu mô tả cả outgoing/incoming TCP, UDP unicast/multicast/broadcast và `.local` resolutions.

### 10.1. Khi nào không cần quyền rộng?

Android 17 cung cấp các **privacy-preserving system pickers** cho một số use case, chẳng hạn **`NsdManager` system-run service picker** hoặc Output Switcher cho media casting phù hợp, để người dùng chọn đúng thiết bị mà không cần app quét toàn bộ LAN. Tùy API, các địa chỉ được **picker/OS ủy quyền** có thể được sử dụng trong phạm vi có hạn.

**Không suy** “đã có quyền `NEARBY_WIFI_DEVICES` cho Wi‑Fi Direct nên mọi socket LAN được phép khi target 37”. App phải kiểm tra luồng cụ thể, permission/exemption và đích truyền.

### 10.2. Manifest/runtime ở target 37+

```xml
<!-- Chỉ khai báo khi target Android 17+ và
     use case thực sự cần broad local network access. -->
<uses-permission
    android:name="android.permission.ACCESS_LOCAL_NETWORK" />
```

Đây là runtime permission, nằm trong nhóm Nearby devices. Nếu trước đó user đã cấp quyền phù hợp khác cùng nhóm, hệ thống có thể đã cấp trước và không cần hiện dialog mới; vẫn **check `ACCESS_LOCAL_NETWORK`** trước khi mở socket. Nếu user từ chối/thu hồi, xử lý lỗi socket và chuyển về UI thay vì retry liên tục.

Nguồn: [Android Local Network Permission](https://developer.android.com/privacy-and-security/local-network-permission).

## 11. UWB và Android 16+ Ranging: không trộn hai permission APIs

UWB (*Ultra-Wideband*) dùng để đo khoảng cách/hướng tới thiết bị tương thích, **không phải** phương thức thông thường để upload hàng MB ghi chú. Nó có thể giúp xác nhận P2 nằm rất gần P1 trước bước gửi qua BLE/Wi‑Fi, nhưng cần phần cứng tương ứng và trao đổi bảo mật ngoài băng (*out-of-band*, OOB).

| Nhánh | API | Permission | Điều cần nhớ |
| --- | --- | --- | --- |
| Android 12+ hỗ trợ UWB Jetpack | Jetpack Core UWB | `UWB_RANGING` | Kiểm tra `FEATURE_UWB`, peer/ranging availability, trao đổi tham số qua BLE/OOB |
| Android 16+ Ranging module | `RangingManager` | `RANGING` trong Nearby devices group | Có thể dùng UWB, Bluetooth channel sounding/RSSI, Wi‑Fi NAN RTT tùy thiết bị |
| Android 17+ UWB DL‑TDoA | Ranging module cho DL‑TDoA | `ACCESS_FINE_LOCATION` thay vì `RANGING` theo tài liệu; background còn có thể cần `ACCESS_BACKGROUND_LOCATION` | Không được áp quy tắc chung RANGING cho ngoại lệ này |

**Không tự cấp:** Permission `RANGING` không tạo UWB hardware; BLE discovery không tự thiết lập secure UWB session; dữ liệu ranging có hạn chế khi app background. Android 16 module không bảo đảm mọi máy có thể hỗ trợ tất cả technology modes.

Nguồn: [UWB communication](https://developer.android.com/develop/connectivity/uwb) và [Range between devices](https://developer.android.com/develop/connectivity/ranging).

## 12. CompanionDeviceManager: phương án quét ít quyền hơn

Android 8.0+ (API 26+) có **`CompanionDeviceManager` (CDM)** để hệ thống quét Bluetooth/Wi‑Fi giúp app và cho user chọn thiết bị đồng hành.

Lợi ích:

- App có thể thực hiện **initial companion-device association** mà không trực tiếp xin `ACCESS_FINE_LOCATION` cho scan đó.
- UI hệ thống cho user chọn thiết bị, phù hợp setup một thiết bị gắn bó lâu dài.
- Giảm yêu cầu app tự quét toàn bộ các thiết bị quanh người dùng.

Nhưng:

- CDM **không tự thực hiện kết nối GATT/sockets** cho app.
- CDM **không cấp quyền tự đọc mọi dữ liệu peer** sau association.
- Tài liệu vẫn yêu cầu **Location Services đang bật** trong luồng CDM scan tùy điều kiện.
- CDM không phải phương án để **continuous scanning**.
- Nếu user hủy association hoặc uninstall, các quyền/lifecycle liên quan cần được xử lý đúng.

Với Notes Offline, nếu người nhận là **một thiết bị đồng hành đã cấu hình**, CDM có thể phù hợp hơn việc app quét BLE mỗi lần. Nếu chức năng chỉ “gửi tạm tới máy bất kỳ” thì cần đánh giá xem mô hình association bền có đúng UX hay không.

Nguồn: [Companion device pairing](https://developer.android.com/develop/connectivity/bluetooth/companion-device-pairing).

## 13. Bốn trạng thái không được gộp thành “Nearby granted”

```mermaid
flowchart TD
    A[User chọn hành động Nearby] --> B{Thiết bị có capability?}
    B -- Không --> C[Không hỗ trợ: chọn cách khác]
    B -- Có --> D{Permission cho hành động + API/target đầy đủ?}
    D -- Không --> E[Giải thích + xin đúng quyền từ UI]
    E --> F{User grant?}
    F -- Không --> G[Fallback, không crash]
    F -- Có --> H
    D -- Có --> H{Radio và service prerequisites sẵn sàng?}
    H -- Không --> I[Hướng dẫn bật radio/sửa state nếu user đồng ý]
    H -- Có --> J[Thử Android API trong lifecycle hợp lệ]
    J --> K{Peer/API thành công?}
    K -- Không --> L[Timeout/error/peer không thấy, không suy permission denied]
    K -- Có --> M[Xác minh peer ở tầng app]
    M --> N{Được xác thực và user chọn đúng người nhận?}
    N -- Không --> G
    N -- Có --> O[Truyền dữ liệu + ACK nghiệp vụ]
```

Một `SecurityException` có thể xảy ra **sau** khi check permission vì user thu hồi, lifecycle đổi hoặc API có prerequisite khác. Adapter phải xử lý. Một `SCAN_FAILED_APPLICATION_REGISTRATION_FAILED` hay timeout không nhất thiết là lỗi permission. Một peer được tìm thấy không có nghĩa đã được xác minh an toàn để nhận note.

## 14. Manifest mẫu cho app chia sẻ note BLE + Wi‑Fi Direct

Ví dụ bên dưới giả định:

- App **không dùng BLE scan/Wi‑Fi Direct để suy vị trí địa lý**.
- Có BLE scan/connect/advertise.
- Có Wi‑Fi Direct discovery/connection và socket truyền note.
- Hỗ trợ máy Android cũ, nên `ACCESS_FINE_LOCATION` được khai tới API 32 cho **các tác vụ discovery legacy**.
- Trên Android 13+, app **không** dùng `WifiManager.startScan/getScanResults` hoặc chức năng khác cần FINE.
- Với Android 17 target 37+, tính năng mở socket đến địa chỉ local **broad LAN** có khai báo `ACCESS_LOCAL_NETWORK` nếu cần; request sẽ được gate runtime.
- Các permission chỉ được khai khi app thực sự có tính năng nêu ra. Có thể tách flavor/feature modules trong production để giảm scope.

```xml
<manifest xmlns:android="http://schemas.android.com/apk/res/android">

    <uses-feature
        android:name="android.hardware.bluetooth_le"
        android:required="false" />
    <uses-feature
        android:name="android.hardware.wifi.direct"
        android:required="false" />

    <!-- Bluetooth legacy: chỉ trên Android <= 11. -->
    <uses-permission
        android:name="android.permission.BLUETOOTH"
        android:maxSdkVersion="30" />
    <uses-permission
        android:name="android.permission.BLUETOOTH_ADMIN"
        android:maxSdkVersion="30" />

    <!-- Bluetooth Android 12+: không suy vị trí từ scan. -->
    <uses-permission
        android:name="android.permission.BLUETOOTH_SCAN"
        android:usesPermissionFlags="neverForLocation" />
    <uses-permission
        android:name="android.permission.BLUETOOTH_CONNECT" />
    <uses-permission
        android:name="android.permission.BLUETOOTH_ADVERTISE" />

    <!-- Legacy BLE/Wi-Fi Direct discovery tới API 32.
         BỎ maxSdkVersion nếu API Wi-Fi khác còn cần FINE. -->
    <uses-permission
        android:name="android.permission.ACCESS_FINE_LOCATION"
        android:maxSdkVersion="32" />

    <!-- Wi-Fi Direct trên Android 13+ (target 33+). -->
    <uses-permission
        android:name="android.permission.NEARBY_WIFI_DEVICES"
        android:usesPermissionFlags="neverForLocation" />
    <uses-permission
        android:name="android.permission.ACCESS_WIFI_STATE" />
    <uses-permission
        android:name="android.permission.CHANGE_WIFI_STATE" />
    <uses-permission
        android:name="android.permission.ACCESS_NETWORK_STATE" />
    <uses-permission
        android:name="android.permission.INTERNET" />

</manifest>
```

Với **variant/app target API 37+** và thực sự cần truy cập LAN rộng, bổ sung riêng khai báo sau. **Không** tự chép vào Manifest cho app target SDK 36 trở xuống: hướng dẫn migration Android 17 yêu cầu không khai/request quyền mới trong trường hợp đó.

```xml
<uses-permission
    android:name="android.permission.ACCESS_LOCAL_NETWORK" />
```

**Lưu ý:** Mẫu hiển thị các khả năng tùy chọn để người học thấy mapping, **không phải một bộ quyền copy nguyên cho mọi app**. Nếu chỉ có scan BLE mà không advertise, bỏ `ADVERTISE`. Nếu chỉ dùng Wi‑Fi Direct nhưng không có BLE, bỏ toàn bộ Bluetooth permissions. Nếu ứng dụng **có** chức năng định vị, sửa `neverForLocation` và khai location phù hợp; **đừng khai sai cam kết**. Nếu còn Wi‑Fi AP scan trên API 33+, cần giữ `ACCESS_FINE_LOCATION` thay vì max 32. Với `ACCESS_LOCAL_NETWORK`, chỉ request runtime khi target API 37+ theo tài liệu migration.

### 14.1. Manifest permission không tự cấp quyền runtime

`BLUETOOTH_SCAN/CONNECT/ADVERTISE`, `NEARBY_WIFI_DEVICES`, `ACCESS_LOCAL_NETWORK` (khi áp dụng), location và ranging đều có quy tắc runtime/permission tương ứng. `INTERNET` là normal permission; không dùng `RequestPermission` cho nó.

### 14.2. Cảnh giác Manifest merger

Nếu một SDK bên thứ ba thêm `ACCESS_FINE_LOCATION` không có `maxSdkVersion` hoặc thêm Bluetooth permissions không cần thiết, app có thể xin nhiều quyền hơn dự kiến. Khi phát hành, kiểm tra **merged manifest** của đúng variant và danh sách permission trong AAB. Việc dùng thư viện Nearby khác có thể có thêm yêu cầu riêng; đừng chỉ đọc Manifest file đầu vào rồi kết luận đủ/đúng.


## 15. Tách bảng chính sách permission thành hàm Kotlin có thể kiểm thử

Không nên rải nhiều đoạn `if (SDK_INT >= 31)` trong Activity, Worker, Service và Repository. Hãy có **một policy layer** nhận **operation**, **device API**, **targetSdk** và đặc điểm nghiệp vụ cần quyền. Các method Android thật vẫn phải có kiểm tra riêng ở adapter.

### 15.1. Enum thao tác

```kotlin
enum class NearbyOperation {
    BLE_SCAN,
    BLE_CONNECT,
    BLE_ADVERTISE,
    WIFI_DIRECT_DISCOVERY,
    WIFI_AWARE_SESSION,
    WIFI_LOCAL_HOTSPOT,
    WIFI_ACCESS_POINT_SCAN,
    LAN_SOCKET,
    UWB_JETPACK_RANGING,
    UNIFIED_RANGING,
    UWB_DOWNLINK_TDOA
}

data class NearbyPermissionPlan(
    val operation: NearbyOperation,
    val runtimePermissions: Set<String>,
    val supportedByOs: Boolean,
    val notes: String
)
```

`runtimePermissions` không liệt kê tất cả Manifest **normal permissions** như `INTERNET`, `ACCESS_WIFI_STATE` hoặc `CHANGE_WIFI_STATE`. Nó là **danh sách sẽ xin qua Activity Result** khi chưa được cấp.

### 15.2. Chính sách cho app hiện đại

```kotlin
private const val PERMISSION_SCAN =
    "android.permission.BLUETOOTH_SCAN"
private const val PERMISSION_CONNECT =
    "android.permission.BLUETOOTH_CONNECT"
private const val PERMISSION_ADVERTISE =
    "android.permission.BLUETOOTH_ADVERTISE"
private const val PERMISSION_WIFI_NEARBY =
    "android.permission.NEARBY_WIFI_DEVICES"
private const val PERMISSION_FINE =
    "android.permission.ACCESS_FINE_LOCATION"
private const val PERMISSION_LOCAL_NETWORK =
    "android.permission.ACCESS_LOCAL_NETWORK"
private const val PERMISSION_UWB =
    "android.permission.UWB_RANGING"
private const val PERMISSION_RANGING =
    "android.permission.RANGING"

fun planNearbyPermission(
    operation: NearbyOperation,
    deviceApi: Int,
    targetSdk: Int
): NearbyPermissionPlan {
    require(deviceApi >= 23) {
        "Ví dụ tập trung runtime permission API 23+"
    }

    val modernBluetooth =
        deviceApi >= 31 && targetSdk >= 31
    val modernWifi =
        deviceApi >= 33 && targetSdk >= 33

    val required = when (operation) {
        NearbyOperation.BLE_SCAN ->
            if (modernBluetooth) {
                setOf(PERMISSION_SCAN)
            } else {
                setOf(PERMISSION_FINE)
            }

        NearbyOperation.BLE_CONNECT ->
            if (modernBluetooth) {
                setOf(PERMISSION_CONNECT)
            } else {
                emptySet()
            }

        NearbyOperation.BLE_ADVERTISE ->
            if (modernBluetooth) {
                setOf(PERMISSION_ADVERTISE)
            } else {
                emptySet()
            }

        NearbyOperation.WIFI_DIRECT_DISCOVERY,
        NearbyOperation.WIFI_AWARE_SESSION,
        NearbyOperation.WIFI_LOCAL_HOTSPOT ->
            if (modernWifi) {
                setOf(PERMISSION_WIFI_NEARBY)
            } else {
                setOf(PERMISSION_FINE)
            }

        NearbyOperation.WIFI_ACCESS_POINT_SCAN ->
            // Ngoại lệ Wi-Fi scan vẫn cần location.
            setOf(PERMISSION_FINE)

        NearbyOperation.LAN_SOCKET ->
            if (deviceApi >= 37 && targetSdk >= 37) {
                setOf(PERMISSION_LOCAL_NETWORK)
            } else {
                emptySet()
            }

        NearbyOperation.UWB_JETPACK_RANGING ->
            if (deviceApi >= 31) {
                setOf(PERMISSION_UWB)
            } else {
                emptySet()
            }

        NearbyOperation.UNIFIED_RANGING ->
            if (deviceApi >= 36) {
                setOf(PERMISSION_RANGING)
            } else {
                emptySet()
            }

        NearbyOperation.UWB_DOWNLINK_TDOA ->
            if (deviceApi >= 37) {
                setOf(PERMISSION_FINE)
            } else {
                emptySet()
            }
    }

    val available = when (operation) {
        NearbyOperation.WIFI_AWARE_SESSION ->
            deviceApi >= 26
        NearbyOperation.WIFI_LOCAL_HOTSPOT ->
            deviceApi >= 26
        NearbyOperation.UWB_JETPACK_RANGING ->
            deviceApi >= 31
        NearbyOperation.UNIFIED_RANGING ->
            deviceApi >= 36
        NearbyOperation.UWB_DOWNLINK_TDOA ->
            deviceApi >= 37
        else -> true
    }

    return NearbyPermissionPlan(
        operation = operation,
        runtimePermissions = required,
        supportedByOs = available,
        notes = "Cần tiếp tục kiểm tra hardware, " +
            "trạng thái radio, manifest và API cụ thể"
    )
}
```

**Giới hạn quan trọng:** Policy trên minh họa cấu trúc chính cho app có **target hiện đại**, nhưng không thay tài liệu từng method. `BLE_SCAN` khi target cũ có compatibility behavior riêng; `ACCESS_FINE_LOCATION` trên API cũ không được xin nếu Manifest đã cắt maxSdk tương ứng. `UWB_DOWNLINK_TDOA` nếu chạy background còn có thể yêu cầu `ACCESS_BACKGROUND_LOCATION`; không dùng hàm trên cho background ranging mà không bổ sung context. `LAN_SOCKET` có thể được phép thông qua system-mediated picker mà không yêu cầu rộng, điều này không được biểu đạt bởi `enum`. Một app sử dụng Wi‑Fi API khác để suy location cần bổ sung quyền/điều kiện đó vào policy.

### 15.3. Không coi `supportedByOs` là feature detection

`supportedByOs=true` chỉ nghĩa OS **có nhánh API phù hợp**, không nghĩa mọi máy có hardware BLE advertiser, Wi‑Fi Direct, Wi‑Fi Aware hoặc UWB. Trước thao tác, kiểm tra `PackageManager.hasSystemFeature(...)` và các API capabilities phù hợp.

## 16. Kiểm tra runtime permission theo danh sách, không suy từ một dialog

### 16.1. Hàm đọc grant hiện tại

```kotlin
import android.content.Context
import android.content.pm.PackageManager
import androidx.core.content.ContextCompat

fun missingNearbyPermissions(
    context: Context,
    required: Set<String>
): List<String> = required.filter { permission ->
    ContextCompat.checkSelfPermission(
        context,
        permission
    ) != PackageManager.PERMISSION_GRANTED
}
```

Hàm này được dùng **trước khi quyết định mở dialog** và **ngay trước thao tác thiết bị**. Nó không xác minh Bluetooth bật, Location Services bật, device hỗ trợ feature, peer đồng ý, hay runtime grant còn hiệu lực **sau** bước check.

### 16.2. Quyền “đã grant” từ callback vẫn phải kiểm tra lại

Với `RequestMultiplePermissions`, callback có map `permission → Boolean`. Không suy “một giá trị true” nghĩa **cả nhóm** đã sẵn sàng. Kiểm tra lại tập quyền của operation:

```kotlin
fun nearbyIsReadyNow(
    context: Context,
    plan: NearbyPermissionPlan
): Boolean =
    plan.supportedByOs &&
        missingNearbyPermissions(
            context,
            plan.runtimePermissions
        ).isEmpty()
```

**Không** lưu kết quả `nearbyIsReadyNow` vào DataStore rồi dùng làm quyết định vào ngày hôm sau; user có thể revoke quyền từ Settings.

## 17. Compose: xin quyền đúng hành động, đúng phiên bản

Mục tiêu là user bấm **“Tìm BLE”** thì app chỉ hỏi quyền cần cho scan; user bấm **“Kết nối”** mới xét CONNECT; user bấm **“Tìm qua Wi‑Fi Direct”** mới xét Wi‑Fi permission.

### 17.1. Một panel dùng Activity Result API

```kotlin
import androidx.activity.ComponentActivity
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.layout.Column
import androidx.compose.material3.Button
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.core.app.ActivityCompat
import android.os.Build

@Composable
fun NearbyPermissionPanel(
    activity: ComponentActivity,
    operation: NearbyOperation,
    onPermissionReady: () -> Unit,
    onDeclined: () -> Unit
) {
    val plan = remember(operation) {
        planNearbyPermission(
            operation,
            deviceApi = Build.VERSION.SDK_INT,
            targetSdk =
                activity.applicationInfo.targetSdkVersion
        )
    }

    var showExplanation by remember(operation) {
        mutableStateOf(false)
    }
    var deniedInThisPanel by remember(operation) {
        mutableStateOf(false)
    }

    val launcher =
        rememberLauncherForActivityResult(
            ActivityResultContracts.RequestMultiplePermissions()
        ) { _ ->
            if (nearbyIsReadyNow(activity, plan)) {
                deniedInThisPanel = false
                onPermissionReady()
            } else {
                deniedInThisPanel = true
            }
        }

    fun askForNeededPermissions() {
        val missing = missingNearbyPermissions(
            activity,
            plan.runtimePermissions
        )

        if (missing.isEmpty()) {
            onPermissionReady()
        } else {
            launcher.launch(missing.toTypedArray())
        }
    }

    Column {
        Text(
            "Chỉ dùng quyền Nearby cho thao tác " +
                operation.name
        )

        Button(
            enabled = plan.supportedByOs,
            onClick = {
                val missing = missingNearbyPermissions(
                    activity,
                    plan.runtimePermissions
                )

                if (missing.isEmpty()) {
                    onPermissionReady()
                } else if (
                    missing.any { permission ->
                        ActivityCompat
                            .shouldShowRequestPermissionRationale(
                                activity,
                                permission
                            )
                    }
                ) {
                    showExplanation = true
                } else {
                    askForNeededPermissions()
                }
            }
        ) {
            Text("Tiếp tục thao tác")
        }

        if (!plan.supportedByOs) {
            Text("Phiên bản Android chưa hỗ trợ.")
        }

        if (showExplanation) {
            Text(
                "Ứng dụng chỉ dùng quyền để tìm " +
                    "hoặc kết nối thiết bị bạn chọn. " +
                    "Bạn có thể bỏ qua."
            )
            Button(onClick = {
                showExplanation = false
                askForNeededPermissions()
            }) {
                Text("Thử cấp quyền")
            }
            TextButton(onClick = {
                showExplanation = false
                onDeclined()
            }) {
                Text("Bỏ qua")
            }
        }

        if (deniedInThisPanel) {
            Text(
                "Chưa có quyền cần thiết. " +
                    "Bạn vẫn có thể lưu ghi chú " +
                    "hoặc thử lại khi muốn."
            )
            TextButton(onClick = onDeclined) {
                Text("Tiếp tục không kết nối")
            }
        }
    }
}
```

**Giới hạn và yêu cầu tích hợp:**

- `onPermissionReady` chỉ báo đã đủ **runtime permissions trong kế hoạch**, **chưa** chứng minh radio/hardware/session sẵn sàng. Adapter phải kiểm tra lại khi gọi API.
- `shouldShowRequestPermissionRationale()==false` không phải bằng chứng chắc chắn “permanent denial”; false cũng có thể xảy ra trước lần request đầu.
- Không gọi `launcher.launch` trực tiếp trong thân Composable/recomposition.
- Panel mẫu không tự mở Settings sau denial. Trong app thật có thể thêm **nút Settings tự nguyện**, rồi kiểm tra lại ở `ON_RESUME`.
- Trong ví dụ `remember(operation)` ổn với một Activity/target cố định; nếu app có môi trường thử nghiệm thay đổi policy runtime, hãy đưa `deviceApi/targetSdk` vào key để tránh snapshot cũ.
- `ActivityResultContracts.RequestMultiplePermissions` cần lifecycle owner hợp lệ; không dùng nó từ Worker/background receiver.
- Nếu plan `runtimePermissions` rỗng trên Android cũ, đó **không** phải dấu hiệu mọi hardware prerequisite đã đạt.

### 17.2. Không xin permission ngay khi user mở màn

```kotlin
// PHẢN VÍ DỤ:
@Composable
fun BadNearbyScreen(
    launcher: ManagedActivityResultLauncher<
        Array<String>,
        Map<String, Boolean>
    >
) {
    // Thân composable có thể chạy lại nhiều lần.
    launcher.launch(arrayOf(PERMISSION_SCAN))
}
```

Ngoài chuyện recomposition, nó khiến app yêu cầu scan khi user chỉ mở màn “Ghi chú”, không có lý do. Chỉ khởi động permission flow từ một **hành động có nghĩa**.

## 18. Phân biệt permission denied, radio off và device không hỗ trợ

Một UI “Không tìm thấy thiết bị nào” không đủ rõ nếu user đã Deny scan, Bluetooth tắt hoặc máy không có BLE.

```kotlin
sealed interface NearbyUiState {
    data object Idle : NearbyUiState

    data class NeedsPermission(
        val operation: NearbyOperation,
        val missingPermissions: List<String>
    ) : NearbyUiState

    data object BluetoothOff : NearbyUiState
    data object WifiUnavailable : NearbyUiState

    data class Unsupported(
        val reason: String
    ) : NearbyUiState

    data class Scanning(
        val startedAtMillis: Long
    ) : NearbyUiState

    data class Peers(
        val entries: List<PeerCandidate>
    ) : NearbyUiState

    data object NoPeerFound : NearbyUiState

    data class Failed(
        val reason: String
    ) : NearbyUiState
}

data class PeerCandidate(
    val ephemeralId: String,
    val displayName: String?,
    val signalStrength: Int?
)
```

`PeerCandidate` là **ứng viên chưa xác thực**. Không lưu địa chỉ MAC rõ ràng vào log hoặc Room như định danh duy nhất của người dùng; Android có cơ chế randomization và đối tượng có thể giả quảng bá.

### 18.1. Decision table về tình trạng thiết bị

| Permission | Hardware | Radio/Location state | Kết quả hợp lý |
| --- | --- | --- | --- |
| Denied | Có | Bật | Cho giải thích/xin đúng quyền hoặc bỏ qua |
| Granted | **Không có BLE** | Bất kỳ | “Thiết bị không hỗ trợ BLE”, không xin lại |
| Granted | Có BLE | Bluetooth OFF | Đề nghị user bật Bluetooth, không báo Denied |
| Granted | Có | BLE scan timeout không có peer | “Không tìm thấy thiết bị”, có thể quét lại |
| Granted | Có | Location Services OFF trên chế độ yêu cầu | Hướng dẫn bật service phù hợp, không vòng lặp xin permission |
| Granted | Có | Peer trả lỗi auth/timeout | Báo kết nối/xác minh thất bại, không cố grant lại |
| Granted | Có | App chuyển foreground→background | Dừng session scan nếu không có use case/lifecycle hợp lệ |

### 18.2. Device feature detection

```kotlin
import android.content.Context
import android.content.pm.PackageManager

fun hasBle(context: Context): Boolean =
    context.packageManager.hasSystemFeature(
        PackageManager.FEATURE_BLUETOOTH_LE
    )

fun hasWifiDirect(context: Context): Boolean =
    context.packageManager.hasSystemFeature(
        PackageManager.FEATURE_WIFI_DIRECT
    )

fun hasWifiAware(context: Context): Boolean =
    context.packageManager.hasSystemFeature(
        PackageManager.FEATURE_WIFI_AWARE
    )

fun hasUwb(context: Context): Boolean =
    context.packageManager.hasSystemFeature(
        "android.hardware.uwb"
    )
```

**Lưu ý version:** `FEATURE_WIFI_AWARE` và các hằng số feature cụ thể đòi compile SDK có hỗ trợ; nếu codebase hỗ trợ minSdk cũ, kiểm tra API điều kiện hoặc dùng tên feature string của Android có tài liệu. `hasSystemFeature` cho biết khả năng được công bố, không bảo đảm radio **đang sẵn sàng** hoặc feature không bị hạn chế bởi phần cứng/chính sách thiết bị.

## 19. BLE scan đúng vòng đời và quyền

### 19.1. Lấy BluetoothLeScanner khi đã có quyền và hardware

Ví dụ dùng giao diện có kiểm tra quyền từ Compose trước, còn adapter kiểm tra lại sát thao tác. Service UUID trong ví dụ là placeholder cho giao thức riêng của app và phải thay bằng UUID thực tế của thiết bị/protocol.

```kotlin
import android.Manifest
import android.annotation.SuppressLint
import android.bluetooth.BluetoothManager
import android.bluetooth.le.BluetoothLeScanner
import android.bluetooth.le.ScanCallback
import android.bluetooth.le.ScanFilter
import android.bluetooth.le.ScanResult
import android.bluetooth.le.ScanSettings
import android.content.Context
import android.content.pm.PackageManager
import android.os.Build
import android.os.ParcelUuid
import androidx.core.content.ContextCompat
import java.util.UUID

sealed interface BleScanStart {
    data object Started : BleScanStart
    data object PermissionMissing : BleScanStart
    data object UnsupportedOrOff : BleScanStart
}

class NearbyBleScanner(
    private val context: Context,
    private val onPeer: (ScanResult) -> Unit,
    private val onFailed: (Int) -> Unit
) {
    private var activeScanner: BluetoothLeScanner? =
        null

    private val callback = object : ScanCallback() {
        override fun onScanResult(
            callbackType: Int,
            result: ScanResult
        ) {
            onPeer(result)
        }

        override fun onScanFailed(errorCode: Int) {
            onFailed(errorCode)
        }
    }

    private fun hasPermission(): Boolean {
        val permission = if (Build.VERSION.SDK_INT >= 31) {
            Manifest.permission.BLUETOOTH_SCAN
        } else {
            Manifest.permission.ACCESS_FINE_LOCATION
        }

        return ContextCompat.checkSelfPermission(
            context, permission
        ) == PackageManager.PERMISSION_GRANTED
    }

    @SuppressLint("MissingPermission")
    fun start(): BleScanStart {
        if (!hasPermission()) {
            return BleScanStart.PermissionMissing
        }
        if (!hasBle(context)) {
            return BleScanStart.UnsupportedOrOff
        }

        return try {
            val manager = context.getSystemService(
                BluetoothManager::class.java
            ) ?: return BleScanStart.UnsupportedOrOff

            // Có thể null nếu Bluetooth OFF/chưa sẵn sàng.
            val scanner = manager.adapter
                ?.bluetoothLeScanner
                ?: return BleScanStart.UnsupportedOrOff

            val service = ParcelUuid(
                UUID.fromString(
                    "12345678-1234-5678-1234-56789abcdef0"
                )
            )
            val filter = ScanFilter.Builder()
                .setServiceUuid(service)
                .build()

            val settings = ScanSettings.Builder()
                .setScanMode(
                    ScanSettings.SCAN_MODE_LOW_LATENCY
                )
                .build()

            scanner.startScan(
                listOf(filter),
                settings,
                callback
            )
            activeScanner = scanner
            BleScanStart.Started
        } catch (denied: SecurityException) {
            BleScanStart.PermissionMissing
        }
    }

    @SuppressLint("MissingPermission")
    fun stop() {
        val scanner = activeScanner ?: return
        activeScanner = null
        try {
            scanner.stopScan(callback)
        } catch (denied: SecurityException) {
            // Permission đã bị thu hồi khi dừng.
            // Không biến lỗi thành vòng retry.
        }
    }
}
```

**Điều kiện của skeleton:** Tập trung vào app **target 31+ trên Android 12+**, và legacy flow trên OS cũ. Với app target cũ chạy OS mới, adapter cần compatibility policy đã test riêng; **`BluetoothAdapter.getBluetoothLeScanner` và đọc radio state có thể còn các permission/điều kiện riêng**. Xử lý `ScanCallback.onScanFailed` và stop khi không cần; đừng coi `startScan` không ném lỗi là chắc chắn tìm thấy peer.

### 19.2. Stop sau thời gian giới hạn và lifecycle

Một màn Compose có thể dùng scope theo lifecycle để start scan khi user bấm, và dùng `DisposableEffect` để stop khi màn rời composition. Ví dụ điều phối:

```kotlin
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Job
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch

class BoundedScanCoordinator(
    private val scanner: NearbyBleScanner,
    private val scope: CoroutineScope
) {
    private var stopJob: Job? = null

    fun startForEightSeconds(): BleScanStart {
        stopJob?.cancel()
        scanner.stop()

        val result = scanner.start()
        if (result is BleScanStart.Started) {
            stopJob = scope.launch {
                delay(8_000L)
                scanner.stop()
            }
        }
        return result
    }

    fun dispose() {
        stopJob?.cancel()
        stopJob = null
        scanner.stop()
    }
}
```

Đây là **scan foreground có thời hạn**, không bảo đảm kết quả được trả trước mốc 8 giây. Nếu `onScanFailed` xảy ra trước đó, phải dừng/đổi UI và không hiển thị “vẫn đang quét” mãi. Khi Activity bị dừng, xử lý theo lifecycle owner; nếu người dùng muốn background discovery dài, cân nhắc CDM presence API hoặc cơ chế phù hợp thay vì `SCAN_MODE_LOW_LATENCY` vô hạn.

### 19.3. Không in MAC, BLE payload hoặc tên thiết bị ra analytics tùy tiện

Thông tin scan có thể mang identifier/metadata nhạy cảm. Chỉ giữ tối thiểu cần cho phiên kết nối, xóa khi kết thúc và tránh log trực tiếp `ScanResult` đầy đủ. Nếu cần metrics, lưu mã lỗi/loại thiết bị tổng quát, không kết hợp RSSI + identifier để suy lịch sử di chuyển người dùng.

## 20. BLE CONNECT và GATT cần kiểm tra riêng

Người học thường thực hiện scan thành công rồi gọi `device.connectGatt(...)` bằng permission scan. Trên Android 12+ khi target phù hợp, **đó là hai hành động và hai quyền**.

### 20.1. Gate trước kết nối

```kotlin
import android.Manifest
import android.content.Context
import android.content.pm.PackageManager
import android.os.Build
import androidx.core.content.ContextCompat

fun canAttemptBleConnect(
    context: Context
): Boolean {
    if (Build.VERSION.SDK_INT < 31) {
        // Legacy BLUETOOTH được khai trong Manifest.
        return true
    }

    return ContextCompat.checkSelfPermission(
        context,
        Manifest.permission.BLUETOOTH_CONNECT
    ) == PackageManager.PERMISSION_GRANTED
}
```

`true` chỉ có nghĩa đã qua **permission gate cơ bản**. Có thể vẫn thiếu Bluetooth state, peer không ở gần, connection limit, device chưa ghép đôi hoặc callback trả lỗi.

### 20.2. GATT lifecycle

```kotlin
import android.annotation.SuppressLint
import android.bluetooth.BluetoothDevice
import android.bluetooth.BluetoothGatt
import android.bluetooth.BluetoothGattCallback
import android.content.Context

@SuppressLint("MissingPermission")
fun openGattIfAllowed(
    context: Context,
    device: BluetoothDevice,
    callback: BluetoothGattCallback
): BluetoothGatt? {
    check(canAttemptBleConnect(context)) {
        "Thiếu BLUETOOTH_CONNECT"
    }

    return try {
        device.connectGatt(
            context,
            false, // autoConnect=false cho lần connect trực tiếp.
            callback
        )
    } catch (denied: SecurityException) {
        null
    }
}
```

**Không** dùng function này để “thử rồi lặp” khi permission bị từ chối; UI phải quản lý `NeedsPermission`. Với GATT thật:

- Đợi `onConnectionStateChange` trả `GATT_SUCCESS` và trạng thái connected.
- Thực hiện service discovery và kiểm tra UUID/characteristics/MTU/payload framing tương thích.
- Không gửi secret note trước khi handshake application-layer xác minh peer.
- Theo dõi timeout, disconnect và thứ tự yêu cầu characteristic.
- Gọi `BluetoothGatt.close()` khi session kết thúc, tránh rò kết nối.
- Không suy một địa chỉ Bluetooth random là định danh người dùng B ổn định.
- Khi quyền bị thu hồi giữa kết nối, xử lý lỗi và release resources, không ghi “truyền thành công” nếu chưa có ACK ứng dụng.

## 21. BLE ADVERTISE: vai trò phát quảng bá và khả năng phần cứng

Ứng dụng muốn cho P2 hiển thị như máy nhận:

1. Kiểm tra máy có BLE và **có khả năng advertising**.
2. Xin `BLUETOOTH_ADVERTISE` trên Android 12+ khi app target phù hợp.
3. Nếu cần thực hiện scan hoặc kết nối song song, xin thêm permission cho chính hành động ấy.
4. Chỉ advertise khi user thực sự bật **“Cho phép máy khác tìm thấy”**, với thời gian giới hạn và nút dừng.
5. Không phát nội dung ghi chú, token, email hoặc userId thật trong quảng bá BLE.
6. Dừng advertising khi user đóng phiên nhận/thu hồi consent.

### 21.1. Gate trước advertise

```kotlin
fun requiredForReceivingViaBle(
    deviceApi: Int,
    targetSdk: Int,
    alsoScans: Boolean,
    alsoConnects: Boolean
): Set<String> {
    if (deviceApi < 31 || targetSdk < 31) {
        return emptySet() // Legacy manifest + context.
    }

    return buildSet {
        add("android.permission.BLUETOOTH_ADVERTISE")
        if (alsoScans) {
            add("android.permission.BLUETOOTH_SCAN")
        }
        if (alsoConnects) {
            add("android.permission.BLUETOOTH_CONNECT")
        }
    }
}
```

**Không suy** “BLE receiver” luôn cần cả ba: nếu P2 chỉ quảng bá, một phiên khác sẽ gọi CONNECT sau khi user chọn thiết bị, có thể xin theo từng bước. Đồng thời, `BluetoothAdapter.isMultipleAdvertisementSupported` hoặc khả năng advertiser cần được kiểm tra theo API/thiết bị trước khi báo có thể nhận.

## 22. Wi‑Fi Direct: khám phá và kết nối peer

Wi‑Fi Direct (P2P) cho phép các thiết bị tương thích tạo kết nối ngang hàng. **Không phải** cứ có Wi‑Fi bật và `NEARBY_WIFI_DEVICES` là mọi device dùng được Wi‑Fi Direct.

### 22.1. API khám phá peer

```kotlin
import android.content.Context
import android.net.wifi.p2p.WifiP2pManager
import android.os.Looper

sealed interface WifiPeerDiscovery {
    data object Requested : WifiPeerDiscovery
    data object MissingPermission : WifiPeerDiscovery
    data object Unavailable : WifiPeerDiscovery
}

fun requestWifiPeers(
    context: Context,
    onStarted: () -> Unit,
    onError: (Int) -> Unit
): WifiPeerDiscovery {
    val plan = planNearbyPermission(
        NearbyOperation.WIFI_DIRECT_DISCOVERY,
        deviceApi = android.os.Build.VERSION.SDK_INT,
        targetSdk =
            context.applicationInfo.targetSdkVersion
    )

    if (missingNearbyPermissions(
            context,
            plan.runtimePermissions
        ).isNotEmpty()
    ) {
        return WifiPeerDiscovery.MissingPermission
    }

    if (!hasWifiDirect(context)) {
        return WifiPeerDiscovery.Unavailable
    }

    return try {
        val manager = context.getSystemService(
            Context.WIFI_P2P_SERVICE
        ) as? WifiP2pManager
            ?: return WifiPeerDiscovery.Unavailable

        val channel = manager.initialize(
            context,
            Looper.getMainLooper(),
            null
        ) ?: return WifiPeerDiscovery.Unavailable

        manager.discoverPeers(
            channel,
            object : WifiP2pManager.ActionListener {
                override fun onSuccess() {
                    onStarted()
                }

                override fun onFailure(reason: Int) {
                    onError(reason)
                }
            }
        )

        WifiPeerDiscovery.Requested
    } catch (denied: SecurityException) {
        WifiPeerDiscovery.MissingPermission
    }
}
```

**Giới hạn của ví dụ:** Cần khai báo normal permissions `ACCESS_WIFI_STATE`/`CHANGE_WIFI_STATE`/`INTERNET`/`ACCESS_NETWORK_STATE` đúng với API. `onSuccess` chỉ nghĩa yêu cầu discovery được chấp nhận, **không** nghĩa đã tìm thấy peer hoặc kết nối. Dữ liệu peer đến qua những callback/broadcast và `WifiP2pManager.requestPeers` theo lifecycle; với Android mới, yêu cầu export/register receiver đúng cách. Phải quản lý channel/disconnect và stop discovery khi không còn dùng.

### 22.2. Không tự mở kết nối nhầm người nhận

Discovery list có thể chứa nhiều thiết bị cùng tên. User cần chọn đúng peer; app nên có **mã xác nhận/QR hoặc fingerprint** và handshake ứng dụng. Không gửi N01 chỉ vì tên peer là “Điện thoại B”.

### 22.3. Kiểm tra quyền socket sau discovery

Khi P1 và P2 có kết nối Wi‑Fi Direct, việc mở TCP socket để gửi bytes là một bước khác. Với app target 37 trên Android 17, phải đánh giá **local-network access permission/exemption** phù hợp cho socket tới địa chỉ local. Đừng giả định Wi‑Fi discovery permission tự cấp toàn bộ network access.

## 23. Wi‑Fi Aware và local-only hotspot: radio availability là riêng

### 23.1. Wi‑Fi Aware

Wi‑Fi Aware (NAN, Android 8.0+) hỗ trợ publish/subscribe dịch vụ giữa các máy gần nhau. App cần kiểm tra:

- `PackageManager.FEATURE_WIFI_AWARE` hoặc feature string tương đương.
- `WifiAwareManager.isAvailable` ở **thời điểm dùng**.
- Permission `NEARBY_WIFI_DEVICES` trên Android 13 target 33+; location và các normal permissions ở các bản cũ/tính năng liên quan.
- Số session/data path khả dụng; phần cứng có thể hạn chế khi P2P/SoftAP đang dùng.
- Quản lý `WifiAwareSession`/discovery session và đóng khi xong.

**Không** coi “đã thấy máy” qua Wi‑Fi Aware là “đã kết nối data path”; đó là các bước riêng và cần timeout/recovery.

### 23.2. Local-only hotspot

`WifiManager.startLocalOnlyHotspot` có thể tạo một mạng Wi‑Fi cục bộ để thiết bị khác kết nối, **không phải Internet hotspot**. Những điểm cần nhớ:

- Android 13 target 33+ cần `NEARBY_WIFI_DEVICES` theo tài liệu.
- Các target cũ cần location theo điều kiện tương ứng.
- `LocalOnlyHotspotReservation` phải được đóng khi không còn dùng.
- Nhiều app có thể có yêu cầu hotspot đồng thời và chia sẻ hotspot theo cơ chế hệ thống.
- Thành công callback `onStarted` không có nghĩa user B đã kết nối hoặc dữ liệu note đã chuyển.
- Không hiển thị SSID/passphrase nhạy cảm trên analytics, logs, crash reports.

Nguồn: [Wi‑Fi Aware](https://developer.android.com/develop/connectivity/wifi/wifi-aware), [Local-only hotspot](https://developer.android.com/develop/connectivity/wifi/localonlyhotspot).

## 24. Android 17 LAN: NSD/mDNS, sockets và đường ít quyền

Ứng dụng muốn mở service `_notes._tcp` trên LAN và tự tìm P2 bằng mDNS.

### 24.1. Mô hình lựa chọn

```mermaid
flowchart TD
    A[App muốn kết nối qua mạng LAN] --> B{Device API >=37 và target >=37?}
    B -- Không --> C[Compatibility policy INTERNET và API cụ thể]
    B -- Có --> D{Có picker hệ thống hỗ trợ case này?}
    D -- Có --> E[User chọn một service/peer]
    E --> F[Chỉ kết nối trong scope mà OS cấp]
    D -- Không --> G{Có quyền ACCESS_LOCAL_NETWORK hiện tại?}
    G -- Không --> H[Giải thích và request từ UI]
    H --> I{User cấp?}
    I -- Không --> J[Không scan LAN; fallback/đường khác]
    I -- Có --> K
    G -- Có --> K[Discovery + socket đúng scope]
    C --> L[Không suy peer đã được xác thực]
    F --> L
    K --> L
    L --> M[Xác minh peer ứng dụng rồi mới gửi note]
```

### 24.2. Vì sao không dùng `NEARBY_WIFI_DEVICES` thay cho `ACCESS_LOCAL_NETWORK`?

Hai permission có **mục đích API** khác nhau. `NEARBY_WIFI_DEVICES` phục vụ các Wi‑Fi API kết nối thiết bị gần; `ACCESS_LOCAL_NETWORK` quản lý phạm vi **traffic tới/qua LAN** khi target Android 17+. Nếu app dùng cả Wi‑Fi Direct discovery **và** socket địa chỉ local, có thể cần hai lần kiểm tra theo thao tác/đường kết nối.

Tài liệu Android 17 còn nêu **system-mediated NsdManager service picker** như cách giảm yêu cầu broad LAN permission; app chỉ có quyền đối với những địa chỉ/thiết bị mà cơ chế đó cho phép theo contract. Đừng tự assume mọi `NsdManager` API đã được miễn trừ.

### 24.3. Không request permission 37+ trên target 36-

Theo migration guide, app target SDK 36 trở xuống **không** cần khai báo/request `ACCESS_LOCAL_NETWORK` như runtime permission mới: có cơ chế implicit grant với `INTERNET`. Việc dùng nó trên API 36 để thử LNP bằng compat flag không giống production behavior API37 target37. Mỗi test phải ghi **device API và targetSdk**.

## 25. UWB và Ranging: khi tính năng cần đo khoảng cách thật

Một “bắt tay gần” có thể dùng UWB để đo khoảng cách trước khi cho gửi note bí mật, nhưng không thể coi số đo RSSI là xác thực danh tính.

### 25.1. Trình tự tối thiểu

1. Thiết bị có hardware/API UWB hoặc một ranging technology được Ranging module hỗ trợ.
2. User chọn chức năng cần độ gần.
3. Kiểm tra `UWB_RANGING` hoặc `RANGING`/location ngoại lệ đúng module/OS.
4. Khởi tạo **secure OOB channel** để trao đổi parameters/khóa phiên.
5. Bắt đầu ranging khi session/role/availability hợp lệ.
6. Kiểm tra độ tin cậy/giới hạn measurement, không tự coi kết quả là chống mọi relay attack.
7. Kết thúc session và dọn tài nguyên.

### 25.2. Sensor fusion không tự miễn CAMERA

Nếu Jetpack UWB sử dụng sensor fusion/ARCore để bổ sung orientation, tài liệu nêu cần thêm `CAMERA` permission và thiết lập ARCore phù hợp. Không nghĩ “đã xin UWB_RANGING nên có thể bật camera ngầm”.

### 25.3. Background ranging không mặc nhiên hợp lệ

Android 16 Ranging module có giới hạn về loại radio được phép chạy nền, availability và số session concurrent; Android 17 DL‑TDoA có yêu cầu location. Không chạy ranging liên tục với WorkManager chỉ để cập nhật khoảng cách khi user đang đóng app, nếu không có nghiệp vụ/consent/điều kiện nền tảng phù hợp.

## 26. Foreground service connectedDevice không thay thế Nearby permissions

Nếu sản phẩm thật sự cần **kết nối dài với thiết bị ngoài** (ví dụ hỗ trợ đồng hồ thông minh), Android 14 target 34+ có FGS type `connectedDevice` và `FOREGROUND_SERVICE_CONNECTED_DEVICE`.

```xml
<uses-permission
    android:name="android.permission.FOREGROUND_SERVICE" />
<uses-permission
    android:name="android.permission.FOREGROUND_SERVICE_CONNECTED_DEVICE" />

<service
    android:name=".ActivePeerTransferService"
    android:exported="false"
    android:foregroundServiceType="connectedDevice" />
```

Thao tác này **còn cần runtime prerequisite hợp lệ**, chẳng hạn một trong các Bluetooth permissions được cấp hoặc những điều kiện network/USB cụ thể theo tài liệu. Ngoài ra:

- FGS **không tự cấp** `BLUETOOTH_SCAN` hoặc `NEARBY_WIFI_DEVICES`.
- Có FGS không làm app được phép khởi chạy foreground service từ background tùy ý trên Android 12+.
- FGS không thay việc kiểm tra socket/LAN permission ở target 37+ khi giao tiếp qua LAN.
- Không giữ FGS hoạt động mãi chỉ để chờ user bấm nút gửi note.
- Với companion device thực sự, xem **Companion Device Manager/presence API** thay cho FGS thường trực.

Nguồn: [Foreground service types — connectedDevice](https://developer.android.com/develop/background-work/services/fgs/service-types).

## 27. Peer discovery khác authenticated peer và business authorization

Bốn lớp nên giữ độc lập:

| Lớp | Câu hỏi | Ví dụ |
| --- | --- | --- |
| Permission | Ứng dụng có được API cho phép gọi scan/connect? | `BLUETOOTH_CONNECT` granted |
| Discovery | Có thấy thiết bị trong vùng radio? | BLE `ScanResult` |
| Secure channel | Có một kênh được mã hóa/xác thực? | GATT security + app handshake hoặc TLS |
| Business authorization | User A có được gửi note N01 cho user B không? | User xác nhận recipient/fingerprint, ACL hợp lệ |

**Không dùng “ghép đôi” hoặc “BLE MAC trùng cache” để tự cấp business authorization.** Một peer có thể giả tên thiết bị hoặc quảng bá UUID giống nhau; radio range không chứng minh quyền nhận note.

### 27.1. Những dữ liệu tuyệt đối không đặt trong quảng bá công khai

- Nội dung note, tiêu đề nhạy cảm, access/refresh token.
- Email, ID tài khoản thật hoặc device ID ổn định có thể định danh người dùng.
- Secret dùng lại giữa các phiên.
- Mã PIN dài hạn ở dạng plaintext.

Đối với discovery, chỉ quảng bá **app-specific service UUID** và nonce/identifier ngắn hạn nếu protocol cần. Sau khi user chọn peer, xác thực kênh và giao dịch rõ ràng.

### 27.2. Nếu user A chuyển sang B khi đang kết nối

Một callback discovery/transfer cũ của A có thể đến muộn sau khi foreground session chuyển B. Gắn `accountId` và `sessionGeneration` tại thời điểm bắt đầu phiên; không lấy “active token B hiện tại” để tiếp tục gửi payload A. Khi kết thúc transfer, ACK phải được ghi đúng account/note/transferId ban đầu và chỉ sau khi peer đã xác minh.


## 28. Truyền trực tiếp khác đồng bộ server: chọn vòng đời đúng

Chia sẻ N01 tới P2 qua radio **không** hoàn toàn giống một request HTTPS gửi lên cloud. Một phiên trực tiếp phụ thuộc:

- P2 có ở gần, đang cho phép nhận, radio hoạt động?
- P1 có permission scan/connect/advertise/Wi‑Fi/sockets ngay lúc gọi?
- User còn muốn chia sẻ hay đã thoát, hủy, chuyển tài khoản?
- Kênh peer có được xác thực và người nhận có ACK ứng dụng?
- Dữ liệu có thể được gửi tiếp bằng session mới hay không?

Trong khi đó, **WorkManager** phù hợp để gửi những mutation trong Room tới **server** khi network constraints được đáp ứng và server/auth độc lập với radio session.

### 28.1. Hai luồng nghiệp vụ

```mermaid
flowchart LR
    U[Compose user chọn N01] --> VM[ViewModel]
    VM --> LOCAL[Room: snapshot note + share intent]
    LOCAL --> PERM[Nearby permission gate]
    PERM --> BLE[BLE discovery + handshake]
    BLE --> RADIO[Wi-Fi Direct / Aware hoặc BLE data path]
    RADIO --> PEER[Peer B nhận & ACK]
    PEER --> ACK[Room: Share COMPLETE]

    LOCAL --> CLOUD[Room cloud outbox]
    CLOUD --> WM[WorkManager]
    WM --> SERVER[Server API + ACK]
    SERVER --> CLOUD

    R[Permission/radio thất bại] --> WAIT[Room: NEEDS_USER_ACTION]
    PERM --> R
    RADIO --> R
    WAIT --> VM
```

Việc cloud sync có thể vẫn thành công ngay cả khi user từ chối Nearby. Việc Nearby transfer có thể thành công khi cả hai điện thoại **không có Internet**; không tự coi `NetworkType.CONNECTED` là đảm bảo Wi‑Fi Direct group có thể kết nối.

### 28.2. Không dùng WorkManager để tự mở prompt

Một `CoroutineWorker` chạy trong nền không nên:

- Bật dialog `BLUETOOTH_SCAN` hoặc `NEARBY_WIFI_DEVICES`.
- Tự bật Bluetooth/Wi‑Fi trái ý người dùng.
- Bắt đầu scan BLE vô hạn để tìm một người nhận vốn không còn đó.
- Tự sử dụng token của tài khoản B để gửi note A đang chờ.
- Trả `Result.retry()` liên tục khi user đã từ chối quyền.

Nếu permission/radio cần user can thiệp, ghi trạng thái `NEEDS_USER_ACTION`/`NEEDS_PERMISSION` vào Room rồi đợi user mở app. Nếu phiên truyền dài được user chủ động bắt đầu, đánh giá **ForegroundService connectedDevice** hoặc cơ chế companion phù hợp với policy/OS; vẫn cần queue/checkpoint và giới hạn lifetime.

## 29. Room: lưu trạng thái phiên chia sẻ gần

Một phiên share cần tồn tại trong Room nếu sản phẩm muốn hiển thị trạng thái khi user quay lại hoặc process recreation. Không nên lưu **địa chỉ MAC và scan results thô** vô thời hạn.

### 29.1. Entity cho bản ghi giao dịch

```kotlin
import androidx.room.Entity
import androidx.room.Index

@Entity(
    tableName = "nearby_shares",
    primaryKeys = ["accountId", "transferId"],
    indices = [
        Index(value = ["accountId", "status"])
    ]
)
data class NearbyShareEntity(
    val accountId: String,
    val transferId: String,
    val noteId: String,
    val sessionGeneration: Long,
    val peerFingerprint: String?,
    val contentHash: String,
    val status: String,
    val bytesConfirmed: Long,
    val createdAtMillis: Long,
    val updatedAtMillis: Long,
    val lastErrorCode: String? = null
)
```

Các giá trị `status` gợi ý:

| State | Ý nghĩa |
| --- | --- |
| `DRAFT` | User vừa chọn note/receiver, chưa scan |
| `NEEDS_PERMISSION` | Thiếu quyền theo hành động đang chờ |
| `NEEDS_RADIO` | Quyền có nhưng Bluetooth/Wi‑Fi chưa sẵn |
| `DISCOVERING` | Đang tìm peer |
| `VERIFYING_PEER` | Đang xác minh người nhận/kênh bảo mật |
| `TRANSFERRING` | Đang gửi bytes theo protocol |
| `AWAITING_ACK` | Đã gửi đủ nhưng chưa có ACK ứng dụng |
| `NEEDS_USER_ACTION` | Cần user chọn lại peer/cấp quyền/khởi động lại |
| `FAILED_RETRYABLE` | Có khả năng thử lại an toàn sau điều kiện tạm |
| `COMPLETE` | Đã xác minh ACK hợp lệ và commit Room |
| `CANCELLED` | User đã hủy phiên theo protocol |

**Không** coi `BluetoothGattCallback.STATE_CONNECTED` là `COMPLETE`. Kết nối chỉ là một bước. Cũng không coi `bytesConfirmed == payload.size` là chắc peer đã lưu ghi chú; cần ACK ứng dụng được xác thực.

### 29.2. DAO có khóa theo account/transfer

```kotlin
import androidx.room.Dao
import androidx.room.Insert
import androidx.room.Query
import kotlinx.coroutines.flow.Flow

@Dao
interface NearbyShareDao {

    @Insert
    suspend fun insert(row: NearbyShareEntity)

    @Query(
        "SELECT * FROM nearby_shares " +
        "WHERE accountId=:accountId " +
        "AND transferId=:transferId LIMIT 1"
    )
    suspend fun find(
        accountId: String,
        transferId: String
    ): NearbyShareEntity?

    @Query(
        "SELECT * FROM nearby_shares " +
        "WHERE accountId=:accountId " +
        "ORDER BY createdAtMillis DESC"
    )
    fun observeForAccount(
        accountId: String
    ): Flow<List<NearbyShareEntity>>

    @Query(
        """
        UPDATE nearby_shares
        SET status=:next,
            updatedAtMillis=:nowMillis,
            lastErrorCode=:safeError
        WHERE accountId=:accountId
          AND transferId=:transferId
          AND sessionGeneration=:generation
          AND status=:expected
        """
    )
    suspend fun changeStateIfCurrent(
        accountId: String,
        transferId: String,
        generation: Long,
        expected: String,
        next: String,
        nowMillis: Long,
        safeError: String? = null
    ): Int
}
```

`changeStateIfCurrent() == 0` có thể nghĩa callback cũ, state đã đổi, hoặc transfer không còn; không tự **tạo lại row** để “khôi phục” kết quả peer. Trạng thái chuyển phải tuân giao thức: không ghi `COMPLETE` từ `DISCOVERING` nếu chưa có ACK.

### 29.3. Database và transaction

```kotlin
import androidx.room.Database
import androidx.room.RoomDatabase

@Database(
    entities = [NearbyShareEntity::class],
    version = 1,
    exportSchema = true
)
abstract class NearbyStateDatabase : RoomDatabase() {
    abstract fun nearbyShares(): NearbyShareDao
}
```

**Đây là DB mẫu độc lập cho bài học**, không khuyến nghị tạo một database riêng cho mỗi feature trong app thật. Ứng dụng Notes Offline hiện có thể tích hợp `NearbyShareEntity` vào Room database sẵn có và migration phù hợp. Đừng tăng version rồi dùng destructive migration làm mất outbox hoặc dữ liệu offline của user.

### 29.4. Snapshot và bảo mật

`contentHash` giúp xác định nội dung đang chia sẻ nhưng **hash không tự là xác thực người nhận**. Nếu note nhạy cảm, hash của nội dung dễ đoán vẫn có thể làm lộ thông tin khi bị log/chia sẻ. Cần chính sách retention cho transfer metadata và tránh lưu payload note thô trong analytics.

## 30. Xử lý callback đến muộn và chuyển tài khoản

Giả sử:

```text
t0  Active account A, generation=7.
t1  A chọn gửi N01, transferId=T-101.
t2  BLE scan tìm peer P2.
t3  User chuyển sang B, generation=8.
t4  BLE callback cũ báo P2 đã kết nối.
```

Nếu callback ở t4 đọc `currentAccountId=B` rồi chuyển note hoặc cập nhật transfer, app có nguy cơ rò dữ liệu A sang phiên B.

### 30.1. Guard bằng owner và generation

```kotlin
data class NearbySessionOrigin(
    val accountId: String,
    val generation: Long,
    val transferId: String,
    val noteId: String
)

data class ForegroundSession(
    val accountId: String?,
    val generation: Long
)

fun sessionStillOwnsTransfer(
    origin: NearbySessionOrigin,
    current: ForegroundSession
): Boolean =
    origin.accountId == current.accountId &&
        origin.generation == current.generation
```

Nếu `sessionStillOwnsTransfer` trả false, nên ngừng/dọn phiên radio cũ hoặc theo chính sách multi-account rõ ràng; **không** tự đổi `origin.accountId` sang B. Ghi status của T-101 vào `(A,T-101)` nếu policy cho phép, không áp vào B.

### 30.2. Session guard không tự khóa cả HTTP/radio

Một lần `if (sessionStillOwnsTransfer(...))` trước `connectGatt` không có tính atomic với sự kiện user chuyển account sau đó. Với yêu cầu nghiêm, cần điều phối bắt đầu transfer và đổi session qua một gate/actor hoặc policy có state bền vững. Đặc biệt, **không giữ Mutex của session xuyên radio transfer dài** rồi làm UI không thể chuyển account. Luôn có cơ chế cancel/ACK muộn và test race.

### 30.3. Đổi tài khoản sau khi bytes đã gửi

Nếu peer đã nhận dữ liệu của A trước khi user chuyển sang B, app không thể thu hồi nội dung từ thiết bị P2 bằng cách hủy callback. Cần UX minh bạch về thời điểm gửi, xác nhận người nhận trước khi transfer, và protocol ACK để phân biệt **đã gửi**, **peer đã nhận**, **đã lưu**.

## 31. WorkManager: đồng bộ server không phụ thuộc Nearby permission

Khi A sửa N01, repository ghi note và mutation vào **Room transaction**, rồi yêu cầu WorkManager gửi lên server khi có Internet:

```kotlin
import androidx.work.Constraints
import androidx.work.ExistingWorkPolicy
import androidx.work.NetworkType
import androidx.work.OneTimeWorkRequestBuilder
import androidx.work.WorkManager
import androidx.work.workDataOf

fun enqueueCloudSyncForAccount(
    workManager: WorkManager,
    accountId: String
) {
    val work =
        OneTimeWorkRequestBuilder<NoteCloudSyncWorker>()
            .setInputData(
                workDataOf("accountId" to accountId)
            )
            .setConstraints(
                Constraints.Builder()
                    .setRequiredNetworkType(
                        NetworkType.CONNECTED
                    )
                    .build()
            )
            .build()

    workManager.enqueueUniqueWork(
        "note-cloud-sync-" + accountId,
        ExistingWorkPolicy.KEEP,
        work
    )
}
```

`NoteCloudSyncWorker` là Worker của dự án cần được triển khai/DI phù hợp; đây chỉ là cách schedule. Trong `doWork`, Worker phải đọc mutation còn chờ từ Room, dùng token **đúng accountId**, thực thi idempotency/ACK và checkpoint. **Không** dựa vào `BLUETOOTH_SCAN`, `NEARBY_WIFI_DEVICES` hoặc thiết bị P2 ở gần để upload cloud note đã lưu.

### 31.1. Wi‑Fi Direct “connected” không đồng nghĩa có Internet

Một P2P group hoặc local-only hotspot có thể tạo **mạng cục bộ không có Internet**. `NetworkType.CONNECTED` và network binding cần được kiểm tra theo đích cần đến (LAN peer hay cloud). Không định tuyến nhầm HTTP cloud qua Wi‑Fi P2P local-only rồi coi đó là lỗi permission.

### 31.2. Nếu muốn truyền file local trong foreground

Khi user đã chọn peer và xác nhận gửi file lớn, có thể tiếp tục với một session foreground được quản lý theo lifecycle. Nếu user đóng màn mà product muốn transfer còn tiếp tục, cần cơ chế như FGS đúng type/permission và có checkpoint; không coi WorkManager là giải pháp tự động khởi chạy scanner dài vô hạn.

### 31.3. Không suy WorkManager SUCCEEDED = peer đã nhận

Một cloud WorkRequest có thể `SUCCEEDED` nhưng peer transfer `AWAITING_ACK`. Trạng thái màn **“Đã gửi tới P2”** phải đọc từ `NearbyShareEntity` sau ACK ứng dụng, không lấy `WorkInfo.State` của cloud sync.

## 32. Xử lý thu hồi quyền giữa scan/connection

User có thể vào **Settings → Nearby devices** rồi Deny trong khi app đang quét hoặc đang có BLE GATT. Hoặc radio bị tắt.

### 32.1. State machine xử lý

```mermaid
flowchart TD
    A[Đang scan/connect/transfer] --> B{Permission hoặc radio thay đổi}
    B -- Không --> C[Tiếp tục trong lifecycle đúng]
    B -- Có --> D[Dừng session / release resource best effort]
    D --> E{Payload/ACK đã commit?}
    E -- Có --> F[Room update COMPLETE nếu ACK hợp lệ]
    E -- Chưa rõ --> G[Room NEEDS_USER_ACTION/UNKNOWN_OUTCOME]
    G --> H[User mở lại app, grant/restart khi muốn]
    H --> I[Recheck permission + radio + peer]
    I --> J[Đối soát handshake/transfer ID; không gửi lặp mù]
```

Một API có thể ném `SecurityException` **giữa thao tác** dù check trước đó đúng. Không bắt lỗi này và trả `COMPLETE`. Một `IOException` từ socket LAN khi Android 17 chặn network cũng không tự chứng minh server/peer đã nhận hay chưa; cần protocol ACK.

### 32.2. Không biến lỗi quyền thành retry vô hạn

| Lỗi | Phản ứng |
| --- | --- |
| `SecurityException` khi BLE scan/connect | Recheck permission, chuyển `NEEDS_PERMISSION`/`NEEDS_USER_ACTION` |
| Radio Bluetooth OFF | Yêu cầu user bật nếu muốn; không xin lại quyền vô nghĩa |
| `WifiP2pManager` trả `ERROR`/`BUSY` | Retry có giới hạn sau điều kiện phù hợp, không gán là Deny |
| Wi‑Fi Aware unavailable | Hiển thị không khả dụng, có fallback |
| LAN socket bị chặn bởi LNP | Kiểm tra API37 target37, `ACCESS_LOCAL_NETWORK`/picker; không lặp socket vô hạn |
| Peer disconnect trước ACK | Giữ `AWAITING_ACK`/uncertain, đối soát transferId |
| User đổi A → B | Cancel/gate session A, không tự gửi bằng quyền/credential B |
| Device thiếu BLE advertiser | Hiển thị unsupported; có thể đảo role/đổi giao thức |
| Beacon bị lọc do `neverForLocation` | Kiểm tra loại beacon và cam kết privacy; không tự sửa cờ để né |
| Peer từ chối nhận note | Lưu `CANCELLED/REJECTED` đúng transfer, không coi permission lỗi |

### 32.3. Không coi Nearby permission là authorization

Kể cả khi user cấp `BLUETOOTH_CONNECT`, app **không được phép gửi mọi note** tới mọi peer. Permission chỉ cho phép thao tác radio, không thay user consent hoặc app-level ACL. Đưa tất cả nội dung vào packet quảng bá ngay sau grant là lỗi privacy.

## 33. ViewModel + Compose: phản hồi từng failure rõ ràng

ViewModel có thể giữ `NearbyUiState` từ phần 18, nhưng không giữ grant như Boolean vĩnh viễn.

```kotlin
import androidx.lifecycle.ViewModel
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow

class NearbyShareViewModel : ViewModel() {
    private val mutableState =
        MutableStateFlow<NearbyUiState>(
            NearbyUiState.Idle
        )

    val state: StateFlow<NearbyUiState> =
        mutableState

    fun onMissingPermissions(
        operation: NearbyOperation,
        missing: List<String>
    ) {
        mutableState.value =
            NearbyUiState.NeedsPermission(
                operation,
                missing
            )
    }

    fun onUnsupported(reason: String) {
        mutableState.value =
            NearbyUiState.Unsupported(reason)
    }

    fun onRadioOff() {
        mutableState.value = NearbyUiState.BluetoothOff
    }

    fun onScanEmpty() {
        mutableState.value = NearbyUiState.NoPeerFound
    }

    fun onPeerCandidates(
        peers: List<PeerCandidate>
    ) {
        mutableState.value = NearbyUiState.Peers(peers)
    }
}
```

### 33.1. Khi user quay lại từ Settings

UI cần **kiểm tra lại** permissions/hardware ở `ON_RESUME` hoặc lần user bấm action tiếp theo. Không suy từ việc Settings đã đóng rằng user đã cấp Nearby. Nếu hệ thống kill process khi revoke permission, UI khôi phục state từ Room và kiểm tra quyền mới; không tiếp tục scan/transfer từ một Boolean in-memory cũ.

### 33.2. Không để giao diện A hiển thị dữ liệu B

State danh sách peers có thể chỉ là ephemeral, nhưng trạng thái transfer đã gắn `accountId` và `sessionGeneration`. Khi app chuyển tài khoản, Compose nên chỉ render `NearbyShareEntity` đúng account foreground, có guard nếu `StateFlow` còn replay dữ liệu A trước khi nguồn B phát.

### 33.3. Rationale là giải thích, không phải ép buộc

Ví dụ thông điệp:

> “Để tìm máy nhận trong vài giây, ứng dụng cần quyền tìm thiết bị Bluetooth ở gần. Bạn có thể từ chối và tiếp tục lưu ghi chú trên máy.”

Đừng yêu cầu cả quyền location, LAN và UWB cùng lúc khi user chỉ chọn BLE scan. Không tự mở Settings sau Deny; nếu có nút Settings, hãy để user tự chọn và giải thích sẽ quay lại kiểm tra lại quyền.

## 34. Bảo mật và riêng tư trong truyền note gần

### 34.1. Threat model

| Rủi ro | Ví dụ | Kiểm soát |
| --- | --- | --- |
| Peer giả mạo | Máy lạ quảng bá tên “P2 của B” | Handshake/tin cậy peer, mã xác minh |
| Tái phát gói tin | Kẻ tấn công replay lệnh nhận N01 | Nonce, transferId/idempotency |
| Lộ dữ liệu quảng bá | Tên note/email nằm trong BLE advertising | Chỉ công bố UUID/token ngắn hạn |
| Kết nối nhầm account | A gửi sau khi UI đã chuyển B | Gắn account/session origin, gate |
| Nội dung bị nghe lén | Gửi plaintext qua local socket | Kênh mã hóa và xác thực end-to-end phù hợp |
| MAC/RSSI tracking | Lưu scan history có thể suy hành vi | Tối thiểu hóa/retention, không dùng định danh lâu dài |
| Phản hồi giả | Peer chưa lưu nhưng trả ACK giả | Xác minh peer/protocol và ACK gắn content hash |
| Permission overreach | Xin scan+location khi chỉ kết nối device đã ghép | Xin theo hành động |
| LNP blocked | Android17 target37 bị từ chối LAN | System picker hoặc xin đúng runtime permission |
| BLE beacon filter | `neverForLocation` làm mất quảng bá cần thiết | Kiểm chứng protocol/thiết bị, không cam kết sai |

### 34.2. Chia sẻ note không phải đồng bộ account

Khi A gửi N01 cho B, B **không** nên ghi note trực tiếp với khóa `(A,N01)` vào store B như thể user B sở hữu cùng bản ghi. Backend/app cần một định nghĩa nhận share, tạo bản sao/import hoặc object chia sẻ theo quyền, với owner/audit hợp lệ. Điều này tách khỏi việc sync outbox A tới server qua WorkManager.

### 34.3. Quyền được cấp không có nghĩa người dùng đồng ý gửi ngay

User có thể cấp permission scan hôm qua nhưng hôm nay chưa chọn share; không được tự tìm peer và truyền note trong nền chỉ vì OS chưa revoke grant. Cần một **lựa chọn cụ thể về nội dung và người nhận**.

## 35. Chẩn đoán: lỗi permission khác lỗi radio/network

| Triệu chứng | Kiểm tra trước |
| --- | --- |
| `SecurityException` ở `BluetoothLeScanner.startScan` | `BLUETOOTH_SCAN` hoặc location legacy đúng API/target, Manifest, trạng thái app |
| `SecurityException` ở `connectGatt` | `BLUETOOTH_CONNECT`, service state, target |
| Scan chạy nhưng danh sách rỗng | Hardware/radio, service UUID filter, beacon filtering do `neverForLocation`, Location Services, peer advertising |
| `onScanFailed(errorCode)` | Scan registration, quota/system state, mã lỗi cụ thể; không tự kết luận Deny |
| `WifiP2pManager.discoverPeers` fail | `NEARBY_WIFI_DEVICES` hoặc legacy FINE, Wi‑Fi state/capability, API callback reason |
| Wi‑Fi Aware `isAvailable=false` | Hardware, Wi‑Fi/Location Services, resource sharing |
| Wi‑Fi AP scan thiếu kết quả | `ACCESS_FINE_LOCATION`, throttling, Location Services, Wi‑Fi state |
| LAN socket trả lỗi trên Android17 target37 | `ACCESS_LOCAL_NETWORK` hoặc system picker exception, local address, socket policy |
| UWB session không bắt đầu | `UWB_RANGING`/`RANGING`, hardware, OOB params, peer role, availability |
| Dò thấy peer nhưng không kết nối | `CONNECT`, GATT status, distance, peer accept |
| Truyền bytes rồi không có ACK | Peer disconnect/protocol error; giữ uncertain |
| WorkManager cloud sync hoàn tất nhưng Nearby share pending | Hai trạng thái khác nhau, không phải permission bug |
| User quay lại Settings rồi app vẫn hiện “đã cấp” | Quên recheck `onResume`/session restoration |

**Telemetry an toàn:** Ghi `deviceApi`, `targetSdk`, operation enum, permission group thiếu, radio state tổng quát và mã lỗi. Không ghi raw scan payload, MAC, tên/SSID nhạy cảm, tọa độ, token hoặc nội dung note.


## 36. Unit test cho permission planner: thao tác quyết định quyền

Chúng ta nên kiểm tra **bảng mapping theo API/target/operation** bằng JVM unit test, trước khi chạy UI trên emulator. Hàm `planNearbyPermission` ở phần 15 không cần `Context` nên dễ kiểm thử.

### 36.1. Test BLE scan, connect, advertise

```kotlin
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class NearbyPermissionPlanTest {

    @Test
    fun api30BleScanRequiresLegacyFineLocation() {
        val plan = planNearbyPermission(
            NearbyOperation.BLE_SCAN,
            deviceApi = 30,
            targetSdk = 30
        )
        assertEquals(
            setOf("android.permission.ACCESS_FINE_LOCATION"),
            plan.runtimePermissions
        )
    }

    @Test
    fun api31BleScanRequiresScanNotConnect() {
        val plan = planNearbyPermission(
            NearbyOperation.BLE_SCAN,
            deviceApi = 31,
            targetSdk = 31
        )
        assertEquals(
            setOf("android.permission.BLUETOOTH_SCAN"),
            plan.runtimePermissions
        )
    }

    @Test
    fun api31GattConnectRequiresConnectNotScan() {
        val plan = planNearbyPermission(
            NearbyOperation.BLE_CONNECT,
            deviceApi = 31,
            targetSdk = 31
        )
        assertEquals(
            setOf("android.permission.BLUETOOTH_CONNECT"),
            plan.runtimePermissions
        )
    }

    @Test
    fun api31AdvertiserRequiresAdvertise() {
        val plan = planNearbyPermission(
            NearbyOperation.BLE_ADVERTISE,
            deviceApi = 31,
            targetSdk = 31
        )
        assertEquals(
            setOf("android.permission.BLUETOOTH_ADVERTISE"),
            plan.runtimePermissions
        )
    }
}
```

Không phải vì Android dùng một group dialog mà ba unit test được phép gộp thành `setOf("android.permission.NEARBY_DEVICES")`. **Không có một runtime permission thay thế mọi method trong nhóm.**

Các phương thức thử nghiệm ở `36.2` và `36.3` bên dưới phải được đặt **bên trong cùng `class NearbyPermissionPlanTest`** (hoặc một JUnit test class khác), không để thành các hàm top-level ngoài test class khi dùng JUnit 4. Các khối mã được tách ra chỉ để dễ đọc.

### 36.2. Test Wi‑Fi Direct và ngoại lệ AP scan

```kotlin
@Test
fun api32WifiDirectStillUsesLocation() {
    val plan = planNearbyPermission(
        NearbyOperation.WIFI_DIRECT_DISCOVERY,
        deviceApi = 32,
        targetSdk = 32
    )
    assertTrue(
        "android.permission.ACCESS_FINE_LOCATION"
            in plan.runtimePermissions
    )
}

@Test
fun api33WifiDirectUsesNearbyWifi() {
    val plan = planNearbyPermission(
        NearbyOperation.WIFI_DIRECT_DISCOVERY,
        deviceApi = 33,
        targetSdk = 33
    )
    assertEquals(
        setOf("android.permission.NEARBY_WIFI_DEVICES"),
        plan.runtimePermissions
    )
}

@Test
fun wifiApScanStillNeedsFineLocationAtApi34() {
    val plan = planNearbyPermission(
        NearbyOperation.WIFI_ACCESS_POINT_SCAN,
        deviceApi = 34,
        targetSdk = 34
    )
    assertEquals(
        setOf("android.permission.ACCESS_FINE_LOCATION"),
        plan.runtimePermissions
    )
}
```

Các test trên nhắc lại: **`NEARBY_WIFI_DEVICES` không tự thay `ACCESS_FINE_LOCATION` cho `WifiManager.startScan/getScanResults`**.

### 36.3. Test LAN Android 17 và Ranging

```kotlin
@Test
fun localNetworkNewPermissionIsTarget37Gated() {
    val oldTarget = planNearbyPermission(
        NearbyOperation.LAN_SOCKET,
        deviceApi = 37,
        targetSdk = 36
    )

    val newTarget = planNearbyPermission(
        NearbyOperation.LAN_SOCKET,
        deviceApi = 37,
        targetSdk = 37
    )

    assertTrue(oldTarget.runtimePermissions.isEmpty())
    assertEquals(
        setOf("android.permission.ACCESS_LOCAL_NETWORK"),
        newTarget.runtimePermissions
    )
}

@Test
fun android16UnifiedRangingRequiresRanging() {
    val plan = planNearbyPermission(
        NearbyOperation.UNIFIED_RANGING,
        deviceApi = 36,
        targetSdk = 36
    )
    assertTrue(plan.supportedByOs)
    assertEquals(
        setOf("android.permission.RANGING"),
        plan.runtimePermissions
    )
}

@Test
fun android17DownlinkTdoaRequiresFineLocation() {
    val plan = planNearbyPermission(
        NearbyOperation.UWB_DOWNLINK_TDOA,
        deviceApi = 37,
        targetSdk = 37
    )
    assertTrue(plan.supportedByOs)
    assertEquals(
        setOf("android.permission.ACCESS_FINE_LOCATION"),
        plan.runtimePermissions
    )
}

@Test
fun android30DoesNotOfferUnifiedRanging() {
    val plan = planNearbyPermission(
        NearbyOperation.UNIFIED_RANGING,
        deviceApi = 30,
        targetSdk = 30
    )
    assertFalse(plan.supportedByOs)
}
```

### 36.4. Hàm policy là một lớp, không phải “bài kiểm tra đã xong”

JVM tests chỉ chứng minh logic branching mà **chúng ta đã mô hình hóa**. Chúng không kiểm tra merged Manifest, permission migration, radio/hardware, Bluetooth scan filters, API availability, Foreground Service restrictions hoặc runtime dialog của OEM. Những phần đó cần Android instrumentation và test trên thiết bị.

## 37. Kiểm thử Android thực: permission, hardware, lifecycle

### 37.1. Fixture phải gồm API, target, radio và tác vụ

Một test case có thể được mô tả:

```text
Case: BLE_SCAN_31_DENIED
Device API: 31
targetSdk: 31
BLE hardware: supported
Bluetooth: ON
BLE_SCAN: DENIED
BLE_CONNECT: DENIED
Operation: user taps "Tìm BLE"

Expected:
  - App chỉ yêu cầu SCAN tại bước discovery
  - Không gọi startScan trước grant
  - Nếu user Deny, Room note text vẫn nguyên
  - Không tự mở Settings hoặc request lặp vô hạn
```

Đừng ghi `"Android 12 test pass"` khi không biết target SDK và trạng thái runtime. Một lỗi chỉ xuất hiện ở **API 33 target 33** nhưng không ở API 33 target 32 có thể là behavior change, không phải hardware.

### 37.2. Test granted rồi revoke trong lúc scan

```text
t0: UI được grant BLUETOOTH_SCAN.
t1: start BLE scan trong 8 giây.
t2: User mở Settings, thu hồi Nearby devices.
t3: Activity quay lại hoặc process bị hệ thống kill.
t4: User nhấn tìm lần nữa.

Expected:
  - Không tin Boolean grant được giữ ở ViewModel.
  - Recheck theo permission cho BLE_SCAN.
  - Dừng scan/release best effort.
  - Có đường re-request nếu user muốn.
  - Không làm mất ghi chú trong Room.
```

Một app có thể không nhận callback revoke trong process cũ nếu hệ thống kill process. Test phải có nhánh **cold restart và khôi phục từ Room**.

### 37.3. Test SCAN granted nhưng CONNECT denied

1. Máy API 31 target 31.
2. User chỉ hoàn tất bước scan.
3. Có `ScanResult` về P2.
4. App bấm “Kết nối” khi `BLUETOOTH_CONNECT` vẫn chưa granted.
5. Kỳ vọng: app **xin/check CONNECT trước `connectGatt`**; không crash và không tự gửi note.
6. Sau user chấp nhận, thử lại kết nối; vẫn cần peer verification.

Do Nearby permissions được hệ thống nhóm, trong thực tế group grant có thể khiến `CONNECT` đã được cấp sẵn. Test nên **query trạng thái thật** và thiết lập fixture phù hợp; không giả định hệ thống luôn cung cấp khả năng tách quyền này trong Settings.

### 37.4. Test `neverForLocation` và beacon filtering

- Cài app có `BLUETOOTH_SCAN` với `neverForLocation` đúng lời cam kết.
- Dùng một peripheral thực hoặc test fixture quảng bá service UUID của app.
- So sánh kết quả scan trên các máy/API khác nhau.
- Nếu beacon không xuất hiện, kiểm tra filter, hardware, radio và quy tắc một số beacon bị hệ thống lọc; **không lập tức kết luận user đã Deny**.
- Nếu sản phẩm thật cần beacon để suy vị trí vật lý, phải **đổi thiết kế permission/data-use** chứ không lén xóa flag mà không đánh giá lại privacy/UX.

### 37.5. Test Wi‑Fi Direct/Aware

Test hai thiết bị thật khi có thể. Emulator không bảo đảm mô phỏng đầy đủ Wi‑Fi P2P/Aware như phần cứng.

- Device có `FEATURE_WIFI_DIRECT`/`FEATURE_WIFI_AWARE`?
- Wi‑Fi radio, Location Services và API availability có sẵn?
- Quyền đúng theo API/target đã cấp?
- `discoverPeers()` callback success có được phân biệt với “đã thấy peer”?
- P2 có tham gia nhóm/accept thật?
- Socket LAN có thông tuyến theo interface mạng và target?
- Disconnect/timeout có release group/channel/session không?
- N1 ghi chú vẫn được lưu nếu Wi‑Fi path thất bại?

## 38. ADB: kiểm tra permission theo đúng phiên bản

Các lệnh dưới đây là **hướng dẫn cho emulator/thiết bị test**; không phải lệnh đã được thực thi trên repository. Thay `com.example.notes` bằng package ID của variant đang kiểm thử.

### 38.1. Xem OS và trạng thái package

```bash
adb shell getprop ro.build.version.release
adb shell getprop ro.build.version.sdk
adb shell dumpsys package com.example.notes
```

Trong `dumpsys package`, tìm `targetSdk`, `requested permissions`, `runtime permissions` và permission flags. Merged manifest của đúng build variant cần được kiểm tra riêng trong Android Studio/Gradle khi chạy dự án thật.

### 38.2. Android 12+: grant/revoke Bluetooth scan/connect

```bash
# Chỉ có tác dụng khi app có khai báo đúng permission
# và phiên bản thiết bị hỗ trợ.
adb shell pm revoke com.example.notes android.permission.BLUETOOTH_SCAN
adb shell pm grant com.example.notes android.permission.BLUETOOTH_SCAN

adb shell pm revoke com.example.notes android.permission.BLUETOOTH_CONNECT
adb shell pm grant com.example.notes android.permission.BLUETOOTH_CONNECT

adb shell pm revoke com.example.notes android.permission.BLUETOOTH_ADVERTISE
```

Nếu shell báo permission không tồn tại/không được request, đừng coi đó là test pass: kiểm tra `SDK_INT`, target, Manifest và build cài đặt. Lệnh `pm grant/revoke` không mô phỏng hoàn toàn một lượt người dùng bấm deny trong system dialog, đặc biệt với **permission group**.

### 38.3. Android 13+: NEARBY_WIFI_DEVICES

```bash
adb shell pm revoke com.example.notes android.permission.NEARBY_WIFI_DEVICES
adb shell pm grant com.example.notes android.permission.NEARBY_WIFI_DEVICES
```

Đối với test Wi‑Fi AP scan, còn cần thử `ACCESS_FINE_LOCATION` và Location Services; đừng chỉ grant `NEARBY_WIFI_DEVICES` rồi đoán `scanResults` phải thành công.

### 38.4. Android 17 target 37+: ACCESS_LOCAL_NETWORK

```bash
adb shell pm revoke com.example.notes android.permission.ACCESS_LOCAL_NETWORK
adb shell pm grant com.example.notes android.permission.ACCESS_LOCAL_NETWORK
```

Chỉ dùng trên OS có permission tương ứng và app target/Manifest phù hợp. Kiểm tra cả mDNS discovery, TCP connect, UDP data và trạng thái khi user Deny/revoke qua Settings. Nếu dùng system-mediated NSD picker, test quyền truy cập **đúng các địa chỉ user đã chọn**, không áp rộng.

### 38.5. Android 16 opt-in Local Network Protections

Tài liệu Android mô tả compat test trên Android 16:

```bash
adb shell am compat enable RESTRICT_LOCAL_NETWORK com.example.notes

# Một số cấu hình cần reboot trước khi thử.
adb reboot

# Khi hoàn tất, trả lại compat config test.
adb shell am compat disable RESTRICT_LOCAL_NETWORK com.example.notes
```

Hướng dẫn Android 16 giai đoạn thử nghiệm dùng `NEARBY_WIFI_DEVICES` để cho phép traffic bị chặn; **Android 17 target 37+ đã chuyển sang `ACCESS_LOCAL_NETWORK`**. Không dùng kết quả compat test Android 16 để khẳng định behavior Android 17 giống hệt. Tạo fixture và khôi phục test device về trạng thái chuẩn sau khi kiểm thử.

### 38.6. Xóa flags khi cần test request từ đầu

```bash
adb shell pm revoke com.example.notes android.permission.BLUETOOTH_SCAN
adb shell pm clear-permission-flags com.example.notes android.permission.BLUETOOTH_SCAN user-set
adb shell pm clear-permission-flags com.example.notes android.permission.BLUETOOTH_SCAN user-fixed
```

Chỉ chạy trên thiết bị test, không phải trên máy khách hàng. Hệ thống có thể grant/cấm theo cả nhóm permission; cần kiểm tra runtime result thực và UX bằng UI Automator hoặc thử thủ công.

## 39. Ma trận nghiệm thu theo API × target × hành động

| Mã | Device / target | Thao tác | Kỳ vọng |
| --- | --- | --- | --- |
| NV01 | API 30 / target 30 | BLE scan | Legacy `BLUETOOTH`/location, không dùng `BLUETOOTH_SCAN` runtime mới |
| NV02 | API 30 / target 30 | BLE GATT | Legacy permission + peer auth, không tự xin CONNECT trên OS cũ |
| NV03 | API 31 / target 31 | BLE scan | Xin/check `BLUETOOTH_SCAN` |
| NV04 | API 31 / target 31 | GATT connect | Xin/check `BLUETOOTH_CONNECT` |
| NV05 | API 31 / target 31 | BLE advertise | Xin/check `BLUETOOTH_ADVERTISE` |
| NV06 | API 31 / target 31 | Scan với neverForLocation | Không đòi FINE chỉ do BLE; beacon filter được test |
| NV07 | API 31 / target 31 | BLE dùng để suy location | Không gắn neverForLocation; xin location phù hợp |
| NV08 | API 31 / target 30 | BLE legacy compatibility | Test riêng behavior khi OS mới nhưng target cũ |
| NV09 | API 32 / target 32 | Wi‑Fi Direct discovery | Location + Wi‑Fi API permissions phù hợp |
| NV10 | API 33 / target 33 | Wi‑Fi Direct discovery | `NEARBY_WIFI_DEVICES` được check |
| NV11 | API 33 / target 33 | Local-only hotspot | `NEARBY_WIFI_DEVICES` + reservation lifecycle |
| NV12 | API 33 / target 33 | Wi‑Fi Aware | Permission + feature + availability |
| NV13 | API 33 / target 33 | `WifiManager.startScan` | `ACCESS_FINE_LOCATION` vẫn được kiểm tra |
| NV14 | API 33 / target 32 | Wi‑Fi legacy compatibility | Test riêng old target trên OS mới |
| NV15 | API 34 / target 34 | FGS connectedDevice | Type/permission + đúng runtime prerequisite, khởi chạy hợp lệ |
| NV16 | API 35 / target 35 | BLE scan sau user revoke | Recheck, không crash, không tự sync peer |
| NV17 | API 35 / target 35 | Wi‑Fi Direct radio OFF | Không coi là Deny |
| NV18 | API 36 / target 36 | Unified Ranging | `RANGING` + capability/role/OOB |
| NV19 | API 36 / target 36 | Local network opt-in | Compat flag + kế hoạch test/restore, không suy production 37 |
| NV20 | API 37 / target 36 | LAN socket | Compatibility model theo target cũ; không request quyền mới tùy tiện |
| NV21 | API 37 / target 37 | TCP/UDP LAN rộng | `ACCESS_LOCAL_NETWORK` hoặc exception/picker đúng scope |
| NV22 | API 37 / target 37 | NSD system picker | Chỉ truy cập peer/host OS cho phép |
| NV23 | API 37 / target 37 | Wi‑Fi Direct + LAN | Phân biệt discovery permission và local traffic |
| NV24 | API 37 / target 37 | Ranging UWB DL‑TDoA | `ACCESS_FINE_LOCATION` ngoại lệ; background thêm điều kiện |
| NV25 | API 37 / target 37 | User từ chối Nearby | UX fallback, note text vẫn lưu trong Room |
| NV26 | API 31+ | SCAN đã grant, CONNECT thiếu | Không tự connect, check/request đúng action |
| NV27 | API 31+ | Bluetooth OFF nhưng permission granted | Không “xin lại” permission để bật radio |
| NV28 | API 33+ | Wi‑Fi Aware feature missing | Unsupported, không crash |
| NV29 | API 26+ | Companion Device Manager | Có picker system, không suy nó tự tạo GATT |
| NV30 | API 31+ | Permission revoked giữa GATT | Release best effort, không báo transfer COMPLETE khi chưa ACK |
| NV31 | API 33+ | Peer giả quảng bá cùng tên | Không gửi note trước user + authenticated channel |
| NV32 | Mọi API hỗ trợ | A đổi sang B giữa transfer | Callback cũ không ghi transfer của A dưới B |
| NV33 | Mọi API hỗ trợ | Cloud sync khi Nearby denied | WorkManager vẫn có thể sync từ Room |
| NV34 | Mọi API hỗ trợ | WorkManager peer transfer không có người nhận | Không quét radio vô hạn hoặc bật prompt |
| NV35 | Mọi API hỗ trợ | Process death trước ACK peer | Giữ trạng thái/đối soát, không claim COMPLETE |
| NV36 | Nhiều thiết bị | Font lớn/TalkBack/Dark mode | Lý do xin quyền, trạng thái scan, nút Bỏ qua dễ hiểu |

**Tiêu chí PASS:** Không chỉ “hộp thoại Nearby xuất hiện”. Phải xác minh **đúng permission cho method**, radio capability, kết quả callback, được phép xử lý dữ liệu note, state bền trong Room và không rò account/peer sau khi chuyển phiên.


## 40. Bài thực hành: chọn quyền cho từng thao tác Nearby

### 40.1. Dữ kiện chung

Ứng dụng Notes Offline có:

- Tài khoản **A** trên thiết bị **P1**, ghi chú **N01** có tiêu đề “Kotlin và Compose”, đang được lưu bền trong Room.
- Tài khoản **B** trên thiết bị **P2**, có thể đồng ý hoặc từ chối nhận N01.
- Khi A chọn **“Gửi N01”**, app tạo **transferId=T-101** thuộc A và phải xác minh người nhận trước khi gửi payload.
- Cloud sync của A sử dụng **Room outbox + WorkManager** riêng; không cần quét BLE hoặc đọc LAN khi upload lên server HTTPS bình thường.
- Các thử nghiệm Android đều có `minSdk` đủ cho API nêu trong ca; `device API` là OS thực tế, `targetSdk` là app đang cài.
- **Mỗi ca A–K là độc lập**, bắt đầu lại từ dữ kiện N01 ban đầu. Không được cộng dồn permission grants, lỗi hay kết quả của ca trước vào ca sau.
- Không có tính năng suy vị trí vật lý trừ khi ca nói rõ; nếu ca dùng `neverForLocation` thì cam kết “không suy location” là đúng cho ca đó.
- Sự kiện “đã tìm thấy thiết bị” không là bằng chứng người nhận B đã được xác thực; “đã kết nối” không là bằng chứng đã nhận/đã lưu N01.

### 40.2. Ca A — BLE scan trên Android 11

```text
Device: P1 API 30 (Android 11)
targetSdk: 30
Hardware: BLE supported
Bluetooth: ON
ACCESS_FINE_LOCATION: DENIED
Legacy BLUETOOTH + BLUETOOTH_ADMIN: declared
Action: User nhấn "Tìm thiết bị nhận" (BLE scan)
Không dùng CompanionDeviceManager.
```

**Hỏi:**

1. Permission runtime nào phải được giải quyết trước khi tự scan?
2. Vì sao không gọi `RequestPermission(BLUETOOTH_SCAN)` trên API 30?
3. Nếu user Deny, app có được hủy note N01 trong Room không?

### 40.3. Ca B — SCAN và CONNECT khác nhau trên Android 12

```text
Device: P1 API 31
targetSdk: 31
Hardware: BLE supported
App đăng ký SCAN + CONNECT trong Manifest.
User bấm Tìm và đã có kết quả ScanResult P2.
Tại thời điểm bấm "Kết nối P2", app chưa
xác minh grant BLUETOOTH_CONNECT hiện tại.
```

**Hỏi:**

4. Scan thành công có đủ để gọi `connectGatt` không?
5. Operation tiếp theo cần kiểm tra permission nào?
6. Sau GATT connected, có được tự gửi N01 trước khi xác minh B không?

### 40.4. Ca C — neverForLocation và BLE beacon

```text
Device: P1 API 31
targetSdk: 31
BLUETOOTH_SCAN: GRANTED
Manifest: neverForLocation=true cho BLE scan
App không suy vị trí.
P2 có quảng bá beacon, nhưng một số kết quả scan
không hiển thị như thiết bị test cũ.
```

**Hỏi:**

7. Có được kết luận đây là do permission Deny không?
8. Vì sao `neverForLocation` có thể liên quan?
9. Nếu tính năng sản phẩm thực sự muốn dùng BLE beacon để định vị, cần thay đổi gì?

### 40.5. Ca D — Wi‑Fi Direct trên Android 13

```text
Device: P1 API 33
targetSdk: 33
Wi-Fi Direct hardware: supported
NEARBY_WIFI_DEVICES: GRANTED
App không suy vị trí qua Wi-Fi.
Action: discoverPeers() rồi connect P2.
App đã khai báo normal Wi-Fi permissions cần thiết.
```

**Hỏi:**

10. Có cần request FINE riêng chỉ vì Wi‑Fi Direct discovery trong use case này không?
11. Callback `discoverPeers.onSuccess` đã đủ để gửi N01 chưa?
12. Khi đã có P2P group, việc truyền note cần thêm những lớp nào ngoài Nearby permission?

### 40.6. Ca E — Android 14 Wi‑Fi AP scan

```text
Device: API 34
targetSdk: 34
NEARBY_WIFI_DEVICES: GRANTED
ACCESS_FINE_LOCATION: DENIED
App muốn gọi WifiManager.getScanResults() để tìm AP.
```

**Hỏi:**

13. Vì sao `NEARBY_WIFI_DEVICES` không đủ ở đây?
14. Nếu chỉ cần tìm P2 qua Wi‑Fi Direct thay vì đọc danh sách AP, có cách giảm scope permission không?
15. Nếu vẫn cần Wi‑Fi AP scan, điều gì khác ngoài FINE còn phải kiểm tra?

### 40.7. Ca F — Android 17 local network socket

```text
Device: P1 API 37
targetSdk: 37
INTERNET: declared
Ứng dụng có tính năng tìm "_notes._tcp" bằng mDNS
và mở TCP socket tới 192.168.1.20.
App chưa có broad ACCESS_LOCAL_NETWORK grant.
Có system-mediated NsdManager picker phù hợp.
```

**Hỏi:**

16. Có thể chỉ dựa vào `INTERNET` để tự khám phá toàn LAN rồi mở socket không?
17. Hai phương án hợp lệ để tiến hành là gì?
18. Vì sao `NEARBY_WIFI_DEVICES` và `ACCESS_LOCAL_NETWORK` không được coi là cùng một permission?

### 40.8. Ca G — Android 16 Ranging và Jetpack UWB

```text
Device: API 36
targetSdk: 36
Thiết bị hỗ trợ UWB.
Tính năng 1: Jetpack Core UWB ranging.
Tính năng 2: Android 16 RangingManager unified module.
Peer đã đồng ý thực hiện đo khoảng cách,
nhưng app chưa tạo secure OOB session.
```

**Hỏi:**

19. Tính năng 1 và 2 kiểm tra runtime permission nào theo API sử dụng?
20. Có thể bắt đầu ranging chỉ vì permission đã GRANTED không?
21. Đo khoảng cách thành công có đủ để xác nhận B có quyền nhận ghi chú không?

### 40.9. Ca H — CompanionDeviceManager thay self-scan

```text
Device: API 30
targetSdk: 30
App muốn ghép một thiết bị đồng hành cố định.
User đồng ý dùng system picker của CompanionDeviceManager.
Location Services của máy đang OFF.
App chưa xin ACCESS_FINE_LOCATION.
```

**Hỏi:**

22. CDM pairing có tránh việc app phải trực tiếp xin FINE cho bước scan đó không?
23. Vì sao Location Services OFF vẫn có thể làm CDM không hoạt động?
24. Sau association, có được tự kết luận mọi kết nối Bluetooth và business permission đã có sẵn không?

### 40.10. Ca I — user thu hồi quyền giữa transfer

```text
Device: API 34
targetSdk: 34
A đã chọn B và xác minh peer.
Transfer T-101 đang TRANSFERRING qua BLE/GATT.
User thu hồi Nearby devices trong Settings.
App nhận SecurityException hoặc bị hệ thống dừng.
Chưa có ACK ứng dụng từ B.
```

**Hỏi:**

25. Có được ghi `COMPLETE` vì đã gửi gần hết bytes không?
26. Cần giữ trạng thái nào trong Room và làm gì khi app mở lại?
27. Nếu user grant lại, có thể tạo transferId mới rồi gửi lặp ngay không?

### 40.11. Ca J — A đổi sang B ở foreground

```text
Device: API 33
targetSdk: 33
A đang gửi N01, transferId T-101,
sessionGeneration=7.
User chuyển foreground sang B, generation=8.
Callback BLE A báo P2 connected sau đó.
B có note riêng N01 nhưng không yêu cầu chia sẻ.
```

**Hỏi:**

28. Có được lấy `currentAccountId=B` để gửi payload của transfer A?
29. Room update phải nhắm khóa nào nếu cần lưu kết quả T-101?
30. Vì sao permission group Nearby granted không làm transfer này được business authorization?

### 40.12. Ca K — Nearby denied nhưng cloud sync vẫn chạy

```text
Device: API 35
targetSdk: 35
User Deny BLUETOOTH_SCAN và NEARBY_WIFI_DEVICES.
N01 đã lưu Room và có cloud mutation m-101 PENDING.
Internet HTTPS có thể dùng, token A hợp lệ.
WorkManager network constraint thỏa.
```

**Hỏi:**

31. Có được gửi m-101 lên cloud theo WorkManager không?
32. Worker có cần request Nearby permission để gửi HTTPS tới server không?
33. UI nên hiển thị những trạng thái nào cho tính năng chia sẻ gần và cloud sync?

### 40.13. Câu hỏi tổng hợp

34. Viết một quy tắc chọn permission bằng **cặp (device API, targetSdk) + operation**, tránh dùng một Boolean `nearbyGranted`.
35. Liệt kê ít nhất **tám test độc lập** mà nhóm phát triển nên có trong CI/instrumentation/trên thiết bị thật.
36. Phân biệt **permission denied**, **Bluetooth OFF**, **peer không ở gần**, **peer chưa xác thực** và **socket LAN blocked**. Vì sao một cơ chế retry giống hệt cho cả năm là sai?
37. Trong trường hợp API 37 target 37 dùng `UWB Downlink‑TDoA`, quyền RANGING chung có đủ không? Nếu background có cần đánh giá điều kiện gì thêm?
38. Khi app target 37+, có được dùng kết quả thử nghiệm `RESTRICT_LOCAL_NETWORK` trên Android 16 làm chứng cứ Android 17 dùng cùng quyền `NEARBY_WIFI_DEVICES` không?

## 41. Đáp án bài thực hành và lập luận

<details>
<summary>Xem đáp án cho 11 ca độc lập</summary>

**1.** Với BLE self-scan API 30/target 30, cần giải quyết runtime `ACCESS_FINE_LOCATION` theo mô hình legacy, cùng Manifest `BLUETOOTH`/`BLUETOOTH_ADMIN` và trạng thái radio/Location Services khi áp dụng.

**2.** `BLUETOOTH_SCAN` chỉ có từ Android 12 và nhánh target tương ứng. Không xin permission runtime đó như cách thay location trên Android 11.

**3.** Không. N01 text trong Room độc lập với quyền Nearby; app phải có fallback và user có thể tiếp tục lưu note bình thường.

**4.** Không. Scan và connect là hai operation; kết quả scan thành công không thay thế check quyền CONNECT ngay trước GATT.

**5.** `BLUETOOTH_CONNECT` theo Android 12+ target 31+ (ngoài trạng thái radio, hardware, peer). Do hệ thống có thể cấp quyền theo nhóm, phải đọc grant thật chứ không mặc định nó đang thiếu hoặc đã có.

**6.** Không. Kết nối GATT chưa là business authorization; cần xác minh peer/kênh và user đã chọn đúng người nhận B trước khi gửi nội dung.

**7.** Không. `BLUETOOTH_SCAN=GRANTED` nhưng không thấy kết quả có thể do filter, quảng bá, khoảng cách, radio, hardware hoặc system filtering.

**8.** Tài liệu Android cho biết `neverForLocation` trên `BLUETOOTH_SCAN` có thể làm **một số BLE beacons bị lọc** khỏi kết quả. Cần test giao thức với loại quảng bá của thiết bị thật.

**9.** Nếu dùng dữ liệu scan để suy vị trí vật lý, không được khẳng định `neverForLocation`. Phải xét permission location, disclosure/privacy, tính năng, và logic của từng API trên target tương ứng.

**10.** Trong ví dụ Wi‑Fi Direct Android 13 target 33, không suy location, permission runtime chính là `NEARBY_WIFI_DEVICES`, không bắt buộc FINE chỉ vì `discoverPeers/connect`; các normal Wi‑Fi permissions và điều kiện thiết bị vẫn cần.

**11.** Không. `onSuccess` chỉ báo yêu cầu discovery được chấp nhận. Cần tìm P2, user chọn, kết nối, xác minh peer và gửi có ACK.

**12.** Cần socket/network permissions theo đường truyền, secure transport, account ownership, user consent và ACK ứng dụng. Khi app target Android 17, đánh giá Local Network Protections cho traffic local.

**13.** Vì `WifiManager.getScanResults/startScan` là những ví dụ Wi‑Fi APIs **vẫn cần `ACCESS_FINE_LOCATION`** ngay cả trên Android 13+ target mới.

**14.** Nếu mục tiêu thực sự chỉ tìm peer P2, dùng Wi‑Fi Direct discovery với `NEARBY_WIFI_DEVICES` theo API33/target33 thay vì đọc mọi AP; đó là lựa chọn ít quyền và đúng mục tiêu hơn.

**15.** Còn Location Services, Wi‑Fi state, scan throttling/quota, hardware, những normal permissions khác và độ sẵn sàng API. Granted không có nghĩa có scan results ngay.

**16.** Không. Android 17 target 37+ áp broad local network access permission cho traffic LAN/mDNS/TCP/UDP, trừ picker/exemption cụ thể.

**17.** (a) User chọn service qua system-mediated `NsdManager` picker và chỉ sử dụng scope được cho phép; hoặc (b) request `ACCESS_LOCAL_NETWORK` ở runtime để có broad access đúng use case và xử lý deny/revoke.

**18.** `NEARBY_WIFI_DEVICES` chủ yếu điều khiển Wi‑Fi APIs quản lý thiết bị gần; `ACCESS_LOCAL_NETWORK` từ target API37+ bảo vệ **traffic mạng LAN** (sockets/NSD). Không gộp theo tên “Nearby” trên UI.

**19.** Jetpack Core UWB tương ứng `UWB_RANGING`; Android 16 unified `RangingManager` tương ứng `RANGING`. Phải xét phiên bản/contract của API đang dùng.

**20.** Không. Còn cần UWB/capability, availability, peer role, secure out-of-band session parameters, hạn chế concurrent/background và quyền truy cập hiện tại.

**21.** Không. Khoảng cách không chứng minh danh tính/ACL của B, nhất là khi có spoofing/relay threat. Vẫn phải xác minh kênh/peer và lựa chọn nội dung/recipient của user.

**22.** Có. Với Android 8+ CDM scan cho initial pairing giúp app tránh tự xin `ACCESS_FINE_LOCATION` ở bước scan hệ thống đó.

**23.** CDM pairing vẫn có điều kiện Location Services enabled theo tài liệu; tránh xin location permission trực tiếp **không** có nghĩa app có thể bỏ mọi điều kiện hệ thống.

**24.** Không. Association không tự tạo GATT connection, không tự cấp mọi Bluetooth runtime permissions về sau và không xác minh business authorization.

**25.** Không. Không có application ACK nên không được commit `COMPLETE`. Việc gửi gần hết bytes cũng không chứng minh peer đã lưu note.

**26.** Dừng/release best effort, ghi `NEEDS_USER_ACTION` hoặc trạng thái chưa biết cho transfer T-101, không xóa note. Khi mở lại, recheck permission/radio/peer và đối soát theo transfer protocol.

**27.** Không mặc định. Nếu bytes đã đến peer, gửi lại với ID mới có thể tạo bản sao/side effect lặp. Cần idempotency/reconciliation hoặc xác nhận rõ với user trước khi tạo giao dịch mới.

**28.** Không. Transfer T-101 thuộc account A/generation7; callback cũ không được đọc token/payload và quyền nghiệp vụ của foreground account B để hoàn thành A.

**29.** Phải nhắm đúng `(accountId=A, transferId=T-101)` và so khớp generation/state theo `changeStateIfCurrent`; không cập nhật B:N01 hoặc row của B.

**30.** Nearby grant chỉ cho app dùng radio/network APIs. Quyền gửi note cụ thể thuộc protocol/user consent/ACL, độc lập với permission group.

**31.** Có, nếu cloud API/auth/WorkManager conditions hợp lệ. Nearby denial không ngăn đồng bộ dữ liệu đã lưu qua HTTPS bình thường.

**32.** Không. Worker cloud dùng Room outbox + `INTERNET`/credential đúng account; không cần BLE/Wi‑Fi Nearby chỉ để gửi note lên server public.

**33.** Nearby share: “Chưa có quyền/Tính năng chia sẻ gần chưa sẵn sàng”. Cloud sync: “Đã lưu trên thiết bị” → “Đang đồng bộ/Đã ACK” theo Room; không gộp hai state.

**34.** Chọn `operation` trước, đọc `SDK_INT` và `targetSdk`, tra planner để lấy những runtime permissions cụ thể, kiểm tra feature/Manifest/radio, rồi gọi API có xử lý exception. Không dùng một Boolean Nearby granted để bật mọi feature.

**35.** Ví dụ: BLE legacy API30; BLE SCAN API31; CONNECT sau SCAN; advertise API31; neverForLocation beacon; Wi‑Fi Direct API32 vs33; AP scan API34; LAN API37 target36 vs37; RANGING/UWB; CDM; revoke giữa transfer; account switch; WorkManager cloud khi Nearby denied; FGS connectedDevice; Aware hardware missing.

**36.** Denied là thiếu quyền (cần user consent); Bluetooth OFF là radio state (cần user bật); peer vắng mặt là discovery/availability (quét lại giới hạn); peer chưa xác thực là security protocol (không gửi); LAN blocked là network/target permission (picker/ACCESS_LOCAL_NETWORK). Retry giống nhau có thể spam prompt, tốn pin hoặc rò note.

**37.** Không. Android 17 UWB DL‑TDoA theo tài liệu cần `ACCESS_FINE_LOCATION` **thay vì** `RANGING`; background còn có thể cần `ACCESS_BACKGROUND_LOCATION`, cộng với hardware/lifecycle/consent.

**38.** Không. Android 16 opt-in thử LNP dùng `NEARBY_WIFI_DEVICES` trong giai đoạn thử nghiệm; Android 17 target37+ có `ACCESS_LOCAL_NETWORK`. Phải test riêng đúng API/target và quyền hiện hành.

</details>

## 42. Lỗi triển khai thường gặp

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| Dùng một permission string “NEARBY_DEVICES” cho mọi API | Không có quyền tương ứng và `SecurityException` | Chọn SCAN/CONNECT/ADVERTISE/WIFI/LAN/RANGING theo method |
| Mở màn ghi chú là xin toàn bộ Nearby | Xin quá quyền, user thiếu ngữ cảnh | Request ở thao tác cụ thể |
| `BLUETOOTH_SCAN` thay `BLUETOOTH_CONNECT` | Crash hoặc thất bại khi kết nối GATT | Check CONNECT riêng |
| Chỉ khai `BLUETOOTH` legacy với target 31+ | Thiếu quyền Bluetooth hiện đại | Khai đúng quyền Android12+ |
| Quên `maxSdkVersion=30` của quyền legacy trong app hiện đại | Quyền thừa/sai tương thích | Rà merged Manifest và permission migration |
| Thêm `neverForLocation` để né vị trí nhưng vẫn suy location | Cam kết sai quyền riêng tư | Khai location và công bố đúng dữ liệu dùng |
| Không test beacon khi neverForLocation | Scan filter bỏ một số beacon | Test peripheral thực/đổi protocol phù hợp |
| `NEARBY_WIFI_DEVICES` thay `ACCESS_FINE_LOCATION` của `getScanResults` | SecurityException/kết quả rỗng | Kiểm tra method ngoại lệ |
| Không giữ FINE cho API ≤32 | Wi‑Fi Direct/Aware legacy fail | Manifest backward compatibility |
| App target37 chỉ có INTERNET để quét LAN | Local traffic bị block | ACCESS_LOCAL_NETWORK/picker |
| App target36 xin ACCESS_LOCAL_NETWORK như target37 | Sai migration model | Gate theo cả device và target |
| Dùng permission từ Android16 opt-in làm quy tắc Android17 | Sai chuyển tiếp | Test Android17 enforcement riêng |
| UWB_RANGING và RANGING là một permission | Gọi nhầm API/quyền | Chọn theo module/version |
| Ranging không có hardware/OOB | Không bắt đầu được phiên | Check capability và secure handshake |
| User Deny rồi Worker retry scan mỗi phút | Spam nền, hao pin | Persist NeedsUserAction, đợi user |
| Bluetooth OFF nhưng báo “Permission denied” | UX sai | Phân biệt radio state |
| Scan success rồi tự gửi note | Peer chưa được xác thực | User chọn người nhận + secure handshake |
| Lưu raw MAC/RSSI lâu dài để định danh người nhận | Privacy/tracking; MAC có thể thay đổi | Session-limited ID/fingerprint đã xác thực |
| Không stop ScanCallback khi màn đóng | Tốn pin và rò tài nguyên | Timeout/lifecycle cleanup |
| Không close BluetoothGatt | Rò connection/resource | Close/dispose đúng lifecycle |
| WorkManager dùng để bật permission dialog | Không có foreground UX hợp lệ | Activity Result từ UI |
| WorkManager cloud SUCCEEDED = peer ACK | Báo sai trạng thái | Room peer transfer và cloud outbox tách biệt |
| Callback A đến muộn, cập nhật UI B | Sai/rò dữ liệu account | AccountId + generation + conditional update |
| Mới nhận một phần bytes mà đánh dấu COMPLETE | Có thể mất dữ liệu/note hỏng | Application ACK/idempotency |
| Truyền plaintext qua local socket và coi Bluetooth paired là đủ | Rò dữ liệu | Authenticated channel và user consent |
| Test chỉ trên Android 13 | Bỏ sót Android 12/17 và legacy | Matrix device × target × operation |
| Chỉ chạy emulator để xác minh UWB/Wi‑Fi Aware | Không có hardware thật | Test trên thiết bị hỗ trợ |
| Log địa chỉ MAC, note và token khi lỗi | Rò dữ liệu nhạy cảm | Log mã lỗi/metric đã tối thiểu hóa |

## 43. Checklist trước khi phát hành

- [ ] Mỗi tính năng Nearby đã được diễn giải thành **thao tác API cụ thể**.
- [ ] Đã xác định minSdk/compileSdk/targetSdk và device API trong matrix.
- [ ] Không xin các quyền Nearby khi chỉ lưu ghi chú text.
- [ ] Manifest legacy Bluetooth chỉ áp dụng đúng API cũ nếu đã migrate.
- [ ] BLE scan dùng `BLUETOOTH_SCAN` cho Android12+ target31+.
- [ ] BLE connection/GATT kiểm tra `BLUETOOTH_CONNECT` riêng.
- [ ] BLE advertise kiểm tra `BLUETOOTH_ADVERTISE` và advertiser hardware.
- [ ] `neverForLocation` chỉ khai khi đúng cam kết dữ liệu.
- [ ] Đã test beacon filtering trên các peripheral thật khi dùng flag này.
- [ ] App không dùng Bluetooth/Wi‑Fi metadata để suy location trái consent.
- [ ] Wi‑Fi Direct/Aware/hotspot có `NEARBY_WIFI_DEVICES` đúng API/target.
- [ ] App giữ backward-compatible FINE trên API cũ theo use case.
- [ ] Những API như `WifiManager.startScan/getScanResults` vẫn được kiểm tra location.
- [ ] Đã kiểm tra Wi‑Fi Direct/Aware capability và availability, không chỉ permission.
- [ ] Đã tách Wi‑Fi local discovery và LAN TCP/UDP traffic.
- [ ] Android17 target37+ có chiến lược `ACCESS_LOCAL_NETWORK` hoặc system picker.
- [ ] Không request runtime LAN permission mới trên target36- trái migration guidance.
- [ ] Android16 LNP opt-in test không bị nhầm với enforcement Android17.
- [ ] Nếu có UWB, dùng `UWB_RANGING` đúng API/Jetpack flow.
- [ ] Nếu có Android16+ Ranging, dùng `RANGING` và kiểm tra role/hardware.
- [ ] Android17 UWB DL‑TDoA đã được xét location/background ngoại lệ.
- [ ] Khi dùng sensor fusion UWB, kiểm tra camera/ARCore prerequisite.
- [ ] Khi phù hợp, ưu tiên CDM association để giảm app-wide scanning.
- [ ] Biết CDM không thay `connectGatt`/business authorization.
- [ ] UI Compose chỉ request quyền sau hành động user.
- [ ] Không request trong recomposition hoặc từ WorkManager.
- [ ] Quyền được check sát API call, không lưu Boolean granted vĩnh viễn.
- [ ] Có rationale, nút bỏ qua và đường Settings tự nguyện nếu cần.
- [ ] Sau Settings/revoke/process restart, app recheck quyền.
- [ ] Permission denied, radio OFF, feature missing, scan empty có state riêng.
- [ ] Scan/advertise có timeout và stop theo lifecycle.
- [ ] GATT và Wi‑Fi sessions được release đúng cách.
- [ ] Foreground service connectedDevice (nếu có) khai đúng type/permission.
- [ ] FGS không bị dùng để né restrictions/quota hoặc scan vô hạn.
- [ ] Radio discovery và secure peer handshake được tách biệt.
- [ ] Người gửi chọn note và xác minh recipient trước khi truyền.
- [ ] Payload được mã hóa/xác thực theo threat model, không leak trong quảng bá.
- [ ] TransferId và peer ACK dùng để đối soát retry an toàn.
- [ ] AccountId và sessionGeneration được gắn với transfer.
- [ ] Callback của account A không sửa dữ liệu/transfer thuộc B.
- [ ] Room lưu trạng thái transfer bền và có retention phù hợp.
- [ ] WorkManager cloud sync độc lập Nearby permissions nếu chỉ gửi HTTPS lên server.
- [ ] Thiếu permission/peer không dẫn đến retry vô hạn.
- [ ] WorkInfo SUCCEEDED không được dùng thay application ACK.
- [ ] Unit test planner theo device API × targetSdk đã pass.
- [ ] Instrumentation test Deny/Grant/Revoke/Settings đã pass.
- [ ] Scan và GATT được test với peripheral thật khi khả thi.
- [ ] Wi‑Fi Direct/Aware/LAN tests có ít nhất hai thiết bị thật khi cần.
- [ ] Test Android17 LAN + Android16 opt-in khác nhau theo tài liệu.
- [ ] Ranging/UWB test chỉ chạy trên thiết bị thực sự hỗ trợ.
- [ ] Test process death/timeout sau bytes sent nhưng trước peer ACK.
- [ ] Test chuyển tài khoản A→B trong lúc transfer/scan.
- [ ] UX được thử với font lớn, TalkBack, dark mode và nhiều ngôn ngữ.
- [ ] Đã rà Google Play policy về quyền, foreground service và quyền riêng tư.
- [ ] Không log scan payload, MAC, token hoặc nội dung note nhạy cảm.

## 44. Tài liệu tham khảo chính thức

- [Android Developers — Bluetooth permissions](https://developer.android.com/develop/connectivity/bluetooth/bt-permissions): quyền legacy, SCAN/CONNECT/ADVERTISE, neverForLocation.
- [Android Developers — Find BLE devices](https://developer.android.com/develop/connectivity/bluetooth/ble/find-ble-devices): BLE scan, callbacks, filters và quản lý thời gian quét.
- [Android Developers — Find Bluetooth devices](https://developer.android.com/develop/connectivity/bluetooth/find-bluetooth-devices): Bluetooth Classic discovery và paired devices.
- [Android Developers — Bluetooth GATT](https://developer.android.com/develop/connectivity/bluetooth/ble/connect-gatt-server): kết nối, GATT lifecycle.
- [Android Developers — Companion device pairing](https://developer.android.com/develop/connectivity/bluetooth/companion-device-pairing): system-mediated scan/association, Location Services.
- [Android Developers — Wi‑Fi Nearby permissions](https://developer.android.com/develop/connectivity/wifi/wifi-permissions): NEARBY_WIFI_DEVICES, legacy FINE, các API còn cần location.
- [Android Developers — Android 13 behavior changes](https://developer.android.com/about/versions/13/behavior-changes-13): Nearby Wi‑Fi Devices permission.
- [Android Developers — Wi‑Fi Direct](https://developer.android.com/develop/connectivity/wifi/wifi-direct): discovery, connection, socket data.
- [Android Developers — Wi‑Fi P2P overview](https://developer.android.com/develop/connectivity/wifi/wifip2p): Wi‑Fi Direct capabilities và permissions.
- [Android Developers — Wi‑Fi Aware](https://developer.android.com/develop/connectivity/wifi/wifi-aware): publish/subscribe, availability, resources.
- [Android Developers — Local-only hotspot](https://developer.android.com/develop/connectivity/wifi/localonlyhotspot): reservation, runtime permissions.
- [Android Developers — Local Network Permission](https://developer.android.com/privacy-and-security/local-network-permission): Android 16 opt-in, Android 17 enforcement, system picker, LAN traffic.
- [Android Developers — Ultra-wideband](https://developer.android.com/develop/connectivity/uwb): UWB_RANGING, hardware/OOB, background restrictions.
- [Android Developers — Range between devices](https://developer.android.com/develop/connectivity/ranging): Android 16 Ranging module, RANGING và DL‑TDoA ngoại lệ.
- [Android Developers — Foreground service types](https://developer.android.com/develop/background-work/services/fgs/service-types): connectedDevice requirements.
- [Android Developers — Restrictions on starting FGS from background](https://developer.android.com/develop/background-work/services/fgs/restrictions-bg-start): Android 12+ FGS start restrictions.
- [Android Developers — Request runtime permissions](https://developer.android.com/training/permissions/requesting): rationale, denied/revoke, permission lifecycle.
- [Android Developers — Activity Result API](https://developer.android.com/training/basics/intents/result): lifecycle và request contracts.
- [Android Developers — Android permissions overview](https://developer.android.com/guide/topics/permissions/overview): permission groups và giảm quyền.
- [Android Developers — Room](https://developer.android.com/training/data-storage/room): state bền vững, DAO/transaction.
- [Android Developers — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager): cloud synchronization và retry có điều kiện.
- [Android Developers — ViewModel](https://developer.android.com/topic/libraries/architecture/viewmodel): state theo vòng đời.
- [Android Developers — State in Compose](https://developer.android.com/develop/ui/compose/state): UI phản ánh trạng thái.
- [Kotlin — Coroutines cancellation](https://kotlinlang.org/docs/cancellation-and-timeouts.html): dừng scan/transfer và cleanup.

**Ghi nhớ:** Đừng thiết kế tính năng “Nearby” như một quyền tổng quát. **Trước hết chọn hành động** (BLE scan/connect/advertise, Wi‑Fi Direct/Aware/hotspot, Wi‑Fi AP scan, LAN socket, UWB/Ranging), **sau đó chọn quyền đúng theo device API và targetSdk**, kiểm tra hardware/radio/Location Services/foreground, rồi xử lý denied/revoke/timeout như những kết quả bình thường. Android 12 phân tách Bluetooth SCAN–CONNECT–ADVERTISE; Android 13 có NEARBY_WIFI_DEVICES nhưng không loại bỏ FINE cho mọi Wi‑Fi API; Android 17 target 37+ bảo vệ traffic LAN bằng ACCESS_LOCAL_NETWORK. **Permission cho radio không xác thực người nhận hay xác nhận ghi chú đã được chuyển**: cần user consent, secure handshake, Room transfer state và ACK ứng dụng. WorkManager đồng bộ cloud từ Room vẫn là luồng riêng và không đòi Nearby permission khi chỉ gửi HTTPS lên server.

