# Tích hợp Bluetooth theo loại thiết bị và nhu cầu kết nối

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **Bluetooth Low Energy (BLE)**, **Bluetooth Classic (BR/EDR)**, thiết bị **dual-mode**, các profile chuẩn như **HID/audio**, và mô hình **beacon/advertising**, thay vì giả định mọi thiết bị Bluetooth đều mở một kết nối dạng cổng nối tiếp.
2. Chọn phương án kết nối theo **loại thiết bị, profile/protocol mà firmware hỗ trợ, lượng dữ liệu, độ trễ, mức tiêu thụ pin, nhu cầu chạy nền và phạm vi Android/iOS**.
3. Thiết kế luồng BLE: **quét quảng bá → chọn đúng thiết bị → kết nối → khám phá GATT services/characteristics → đọc/ghi/subscribe → xử lý mất kết nối**, hiểu ý nghĩa của service UUID, characteristic properties, notifications và MTU.
4. Triển khai khung Android với `BluetoothLeScanner`, `BluetoothGatt`, permission theo phiên bản Android, và hiểu khi nào dùng `BluetoothSocket`/`RFCOMM`, profile hệ thống hoặc Companion Device Manager.
5. Triển khai khung iOS với **Core Bluetooth** (`CBCentralManager`, `CBPeripheral`, `CBPeripheralManager`), biết giới hạn truy cập Bluetooth Classic tùy profile/thiết bị và vai trò External Accessory/MFi khi áp dụng.
6. Tách **quyền Bluetooth**, **trạng thái bật/tắt radio**, **pairing/bonding**, **xác thực thiết bị**, **kết nối ứng dụng**, **quyền thực thi nền** và **đồng ý sử dụng dữ liệu** thành các điều kiện khác nhau.
7. Tạo state machine và giao thức dữ liệu có version, sequence/idempotency, checksum, timeout, retry/reconnect, cùng cơ chế lưu offline tránh đọc trùng dữ liệu cảm biến.
8. Kiểm thử các tình huống thực tế: nhiều thiết bị cùng quảng bá, mất sóng, đổi địa chỉ riêng tư, firmware đổi GATT schema, người dùng thu hồi quyền, ngắt kết nối giữa gói dữ liệu, app chuyển nền và khác biệt Android/iOS.

Trong module **MOBILE_APPLICATION_DEVELOPMENT**, việc tích hợp thiết bị ngoại vi phải phù hợp thiết kế ứng dụng, SDK gốc, vòng đời Android/iOS, quyền riêng tư, lưu trữ ngoại tuyến và tác vụ nền. Bài thuộc chương **Thiết bị và cảm biến** và tập trung vào một quyết định thường làm sai ngay từ đầu: **chọn công nghệ Bluetooth theo thiết bị và nhu cầu**, không chọn chỉ vì tên quảng cáo “hỗ trợ Bluetooth”.

**Ý chính:** *Bluetooth là một họ giao thức và profile, không phải một API chung có thể dùng tùy ý trên mọi điện thoại.* Muốn tích hợp đúng, phải biết **firmware thiết bị cung cấp gì**, **OS cho ứng dụng truy cập phần nào**, và **dữ liệu nghiệp vụ cần bảo đảm điều gì**.

## 1. Tình huống mở đầu: bốn thiết bị cùng ghi “Bluetooth”

Nhóm phát triển ứng dụng kiểm kê trên điện thoại cần:

- **Cân điện tử cầm tay** gửi khối lượng mỗi khi ổn định số đo.
- **Máy quét mã vạch** nhập mã sản phẩm vào form.
- **Máy in tem/hóa đơn** in phiếu kiểm kê trong kho.
- **Tai nghe** phát thông báo hướng dẫn rảnh tay.

Tất cả có thể mang logo Bluetooth nhưng khả năng tích hợp **không giống nhau**.

| Thiết bị mẫu | Cấu hình thường gặp | Cách tích hợp đáng đánh giá | Lưu ý |
| --- | --- | --- | --- |
| Cân dùng pin | **BLE** có GATT service/characteristic do nhà sản xuất quy định. | Android BLE GATT, iOS Core Bluetooth. | Phải có UUID, định dạng payload, tần suất và cơ chế xác thực. |
| Máy quét mã vạch | **Bluetooth HID keyboard** hoặc BLE GATT/protocol riêng tùy model. | Nếu HID, xử lý như input từ bàn phím; nếu GATT, dùng SDK Bluetooth. | Đừng tự quét GATT khi thiết bị đang hoạt động như bàn phím hệ thống. |
| Máy in tem | Classic **SPP/RFCOMM**, BLE, Wi-Fi hoặc SDK riêng tùy model. | Android có thể dùng RFCOMM nếu thiết bị/OS hỗ trợ; iOS cần BLE/SDK/profile/External Accessory được hỗ trợ. | Không giả định một máy in SPP bất kỳ dùng trực tiếp được từ iOS app. |
| Tai nghe | Audio profiles như A2DP/HFP, có thể hỗ trợ LE Audio theo thiết bị/OS. | Thường dùng **API audio hệ điều hành** để phát/ghi âm và chọn route. | Không tự kết nối GATT để truyền nhạc/điều khiển cuộc gọi. |

**Hợp đồng thiết bị là điểm xuất phát**: hãng có thể bán hai mẫu “Bluetooth printer” nhưng một mẫu có SPP Classic, mẫu còn lại có BLE GATT. Cần kiểm model, revision firmware, manual protocol, SDK và chứng nhận/tương thích OS. Nếu hãng chỉ cung cấp **một ứng dụng điều khiển riêng** mà không có tài liệu API, không nên mặc định app của bạn truy cập được dữ liệu thô.

### 1.1. Hai câu hỏi trước khi viết code

1. **Thiết bị đang quảng bá/hỗ trợ profile nào?** BLE GATT, Classic RFCOMM/SPP, HID, audio hay dịch vụ chuyên dụng khác?
2. **Ứng dụng có thực sự cần tự quản Bluetooth connection không?** Máy quét ở chế độ HID và tai nghe có thể được OS quản lý; app chỉ cần nhận text hoặc sử dụng audio APIs.

Đặt đúng hai câu này có thể giúp tránh xây một BLE scanner hoàn chỉnh cho một thiết bị **không có GATT service mà app truy cập được**.

## 2. Phân loại Bluetooth theo cấu trúc kết nối

### 2.1. Bluetooth Low Energy (BLE)

BLE hướng tới các thiết bị có thể trao đổi lượng dữ liệu tương đối nhỏ, hoạt động theo **advertising/scanning**, và thường dùng **GATT trên ATT** sau khi kết nối. BLE phù hợp nhiều cảm biến, máy đo, thiết bị đeo, phụ kiện pin nhỏ. BLE **không đồng nghĩa chỉ dùng vài byte**, nhưng việc chia gói, throughput, latency và pin phải được đo theo phiên bản Bluetooth/chipset/connection parameters.

**Ví dụ:** cân BLE công bố service `0xFFF0` và characteristic `0xFFF1` chứa khối lượng; UUID loại `FFFx` ở đây chỉ là **ví dụ giả định**, không phải chuẩn chung cho mọi cân. Nếu hãng có profile tiêu chuẩn thích hợp, ưu tiên tài liệu chuẩn; nếu là vendor-specific, cần bảng UUID và payload từ hãng.

### 2.2. Bluetooth Classic (BR/EDR)

Bluetooth Classic được sử dụng bởi nhiều audio devices, thiết bị đầu vào và phụ kiện cũ. Trên Android, các thiết bị có **Serial Port Profile (SPP)** thường trao đổi bytes thông qua RFCOMM và `BluetoothSocket`. **Classic không tự động đồng nghĩa SPP**: tai nghe audio/hands-free và keyboard HID sử dụng những profile khác, không mở socket SPP tùy ý.

iOS có **giới hạn truy cập trực tiếp tới nhiều Classic profiles cho ứng dụng bên thứ ba**. Với phụ kiện Bluetooth Classic theo giao thức tùy biến, phải kiểm **External Accessory framework/MFi và protocol được thiết bị hỗ trợ**, hoặc SDK chính thức của nhà sản xuất. Không chuyển code Android `createRfcommSocketToServiceRecord` sang Swift rồi nghĩ sẽ có API tương đương công khai.

### 2.3. Dual-mode và BLE không phải hai đầu mút của cùng socket

Một phụ kiện dual-mode có thể hỗ trợ cả Classic và BLE, nhưng hai transport có thể dùng **hai profile/dịch vụ khác nhau**. Ví dụ máy in nhận lệnh in qua SPP Classic nhưng chỉ quảng bá trạng thái pin qua BLE; app có thể thấy thiết bị trong kết quả quét BLE **nhưng không in qua GATT**.

Phải xác định **lệnh nghiệp vụ** của bạn đi qua transport nào: `PRINT`, `READ_WEIGHT`, `PAIR`, `SETTINGS`, `FIRMWARE_UPDATE`. Một device name hoặc MAC address không chứng minh mọi command đều được hỗ trợ.

### 2.4. Advertising/beacon không nhất thiết là kết nối

BLE peripherals có thể phát advertisement chứa các trường được phép như service UUID, manufacturer data hoặc service data. App có thể thu thông tin từ kết quả quét **mà không cần GATT connection** nếu payload advertisement đã đáp ứng nghiệp vụ.

Nhưng advertisement có thể bị giới hạn kích thước, chịu random address, mất gói, tần suất khác nhau và các hạn chế quét nền. Không dùng RSSI của một quảng bá làm bằng chứng khoảng cách chính xác tuyệt đối. Đặc biệt, beacon/location tracking là trường hợp nhạy cảm về quyền riêng tư và permission: Android `neverForLocation` không phải một “mẹo” để khai báo sai mục đích scan.

### 2.5. Audio và HID: để hệ thống làm đúng phần của nó

- **Tai nghe:** dùng `AudioManager`/audio routing APIs trên Android hoặc `AVAudioSession` trên iOS, chọn category/mode/route phù hợp thay vì ghi raw byte vào GATT.
- **Bàn phím và máy quét HID:** hệ điều hành nhận keyboard input; app nhận text/key events theo control có focus. Cần tính đến ký tự kết thúc, locale/keyboard layout, IME, input validation và ngăn thiết bị phát dữ liệu vào field nhạy cảm ngoài ý muốn.
- **BLE HID:** dù sử dụng BLE transport, dữ liệu có thể do OS HID stack xử lý; Core Bluetooth không nhất thiết được cấp quyền đọc raw keyboard reports như một GATT accessory tùy ý.

**Một ứng dụng tốt có thể không phải tự quản kết nối Bluetooth** nếu profile hệ thống đã đáp ứng nghiệp vụ.

## 3. Chọn theo yêu cầu nghiệp vụ và khả năng thiết bị

### 3.1. Bảng đặc tả tối thiểu cần hỏi nhà sản xuất

| Nhóm | Câu hỏi phải có lời đáp | Rủi ro nếu thiếu |
| --- | --- | --- |
| Model/firmware | Chính xác model, hardware revision, firmware versions? | Hai thiết bị tên giống nhau nhưng protocol khác. |
| Transport/profile | BLE GATT? SPP Classic? HID? Audio? Wi-Fi? | Lựa chọn SDK sai, iOS không có API truy cập. |
| BLE GATT | Service/characteristic/descriptor UUID, properties, authentication? | Connect được nhưng không đọc/ghi được. |
| Payload | Frame format, endianness, unit, scale, checksum/CRC, sample IDs? | Khối lượng 12.50 kg bị hiểu thành 1250 kg. |
| Update style | Poll `read`, subscribe `notify/indicate`, write command? | Thiết kế loop query tốn pin hoặc bỏ sót samples. |
| Latency/throughput | Bao nhiêu mẫu/giây, mức trễ tối đa, kích thước gói? | BLE link không đủ hoặc protocol thiếu flow control. |
| Pairing/security | Bonding cần không? LE Secure Connections? app-level authentication? | Kết nối nhầm cân/hàng giả mạo. |
| Identifier | Có serial number/certificate/stable device ID không? | MAC/UUID thay đổi, ghép nhầm thiết bị sau reset. |
| Background | Cần tiếp tục đọc khi điện thoại khóa không? | SDK/OS không bảo đảm nhu cầu sản phẩm. |
| Cập nhật | Firmware có đổi schema? Có lệnh OTA và rollback? | Nâng firmware làm app ngừng đọc dữ liệu. |
| Hỗ trợ | Có SDK Android/iOS, emulator/simulator, sample device? | Không đủ cơ sở cam kết phát hành đa nền tảng. |

Tài liệu của nhà sản xuất đáng tin hơn nhãn tiếp thị **“BLE 5.x”**. Version Bluetooth radio không cho biết app được quyền dùng lệnh in, gửi dữ liệu ghi chú hay update firmware.

### 3.2. Ma trận chọn kỹ thuật

| Nhu cầu | Ứng viên | Điều kiện quyết định |
| --- | --- | --- |
| Đọc nhiệt độ/khối lượng ít dữ liệu, có GATT | BLE central + GATT read/notify. | Device publish documented service, Android/iOS có thể truy cập. |
| Nhận mã vạch dưới dạng text | HID keyboard mode. | OS pairing/input hoạt động, app chỉ cần dữ liệu giống bàn phím. |
| Luồng dữ liệu serial từ máy in cũ | Android Classic RFCOMM/SPP. | Thiết bị hỗ trợ SPP; nếu iOS cũng bắt buộc, xem lại model/transport. |
| In trên cả Android và iOS | BLE printer SDK hoặc Wi-Fi/vendor SDK được chứng minh. | Nhà sản xuất công bố iOS API/firmware commands. |
| Phát giọng nói/hướng dẫn | OS audio stack. | Thiết bị được pair và audio route khả dụng. |
| Phát hiện thiết bị gần đó không cần connect | BLE advertisements. | Chấp nhận packet loss, scan permissions và privacy. |
| Theo dõi cảm biến trong nhiều giờ khi app nền | BLE + background policy theo OS, hoặc thiết bị tự ghi log để sync sau. | OS không hứa scan/connection liên tục; cần offline device buffer. |
| Điều khiển phụ kiện cần an toàn cao | BLE/SDK có device identity và mutual authentication. | Pairing radio đơn thuần chưa đủ làm business authorization. |

**Không ép BLE làm mọi việc.** Khi mục tiêu là in tem số lượng lớn, Wi-Fi/LAN hoặc USB có thể phù hợp hơn. Khi cả Android và iOS bắt buộc hỗ trợ một máy in chỉ có Classic SPP không có iOS API, nên **đổi thiết bị/transport hoặc thiết kế gateway**, không hứa code Swift sẽ vượt hạn chế OS.

### 3.3. Kỹ thuật phù hợp còn phụ thuộc cách sử dụng

Một thiết bị chỉ cần đọc một lần khi người dùng đang nhìn màn hình có thể dùng kết nối ngắn, scan giới hạn. Một cảm biến theo dõi liên tục khi nhân viên đóng app phải được thiết kế khác: pin, background OS, lưu buffer tại thiết bị, reconnect và dữ liệu bị thiếu. **Phạm vi thời gian** quan trọng không kém loại Bluetooth.

## 4. BLE roles: central, peripheral, GATT client và GATT server

### 4.1. Vai trò không phải hai tên của cùng một thứ

| Khái niệm | Vai trò |
| --- | --- |
| BLE **advertiser/peripheral** | Thường phát advertisement để thiết bị khác khám phá, có thể nhận kết nối. |
| BLE **scanner/central** | Tìm thiết bị, khởi tạo connection và quản liên kết. |
| **GATT server** | Công bố services/characteristics, xử lý read/write và phát notify/indicate. |
| **GATT client** | Khám phá services, đọc/ghi characteristics, đăng ký thông báo. |

Điện thoại đọc cân BLE phổ biến sẽ là **central + GATT client**, cân là **peripheral + GATT server**. Tuy nhiên định nghĩa GATT client/server và link roles là những khái niệm khác nhau; với những trường hợp nâng cao thiết bị có thể đảm nhận vai trò khác theo thiết kế.

### 4.2. Luồng chuẩn BLE cho một cảm biến

```mermaid
sequenceDiagram
    participant U as Nhân viên
    participant A as Android / iOS App (central)
    participant S as Cân BLE (peripheral)
    U->>A: Chọn "Kết nối cân"
    A->>A: Kiểm Bluetooth state + permission + use case
    A->>S: Scan advertisements, lọc Service UUID
    S-->>A: Advertisement + RSSI/metadata
    U->>A: Chọn đúng cân đã được nhận diện
    A->>S: Connect
    S-->>A: Connected
    A->>S: Discover GATT services/characteristics
    S-->>A: Measurement service + characteristic
    A->>S: Subscribe to Notify hoặc Read
    S-->>A: Measurement packet / notification
    A->>A: Parse, verify, persist sample
    A->>S: Disconnect when finished
```

Ở các bước **scan → connect → discover → subscribe**, mỗi bước đều có thể thất bại độc lập. “Đã thấy tên cân” không có nghĩa đã kết nối; “đã kết nối” không có nghĩa service/characteristic đúng phiên bản hay dữ liệu hợp lệ.

### 4.3. GATT service và characteristic

Một thiết kế GATT giả định:

```text
Measurement Service UUID: 12345678-1234-5678-1234-56789ABC0001
  Characteristic "Measured Weight"
      UUID: 12345678-1234-5678-1234-56789ABC0002
      Properties: Read, Notify
  Characteristic "Control"
      UUID: 12345678-1234-5678-1234-56789ABC0003
      Properties: Write
  Characteristic "Device Metadata"
      UUID: 12345678-1234-5678-1234-56789ABC0004
      Properties: Read
```

Các UUID này là **giả định trong bài**, không phải UUID chuẩn Bluetooth SIG hay UUID của một sản phẩm thật. Bản production cần dùng UUID/định dạng đúng tài liệu của thiết bị được mua.

### 4.4. Notify, indicate, read và write khác nhau

- **Read:** client yêu cầu đọc giá trị; phù hợp mẫu trạng thái nhỏ/on demand.
- **Notify:** server gửi giá trị mới khi client đã subscribe; có sự bảo đảm truyền ở tầng link phù hợp nhưng **không có application-level ACK cho từng notification GATT**.
- **Indicate:** có xác nhận ở tầng ATT trước khi gửi indication tiếp theo theo quy tắc protocol; **không tự chứng minh ứng dụng đã persist vào DB**.
- **Write with response:** client nhận kết quả GATT write, nhưng chưa chứng minh command nghiệp vụ đã được device thực hiện xong nếu protocol không định nghĩa receipt riêng.
- **Write without response:** thích hợp khi protocol cho phép throughput và tự xử lý flow control; **không chờ ACK GATT như write with response**.

Nếu kết quả cân có giá trị quyết định tiền/kiểm kê, phải có **measurement/sample ID, checksum hoặc signature/protocol-level validation theo yêu cầu**, không coi notification tự động là một giao dịch bền vững.

## 5. Discovery, pairing, bonding, association và device identity

### 5.1. Năm trạng thái hay bị nhầm

| Thuật ngữ | Diễn giải | Không chứng minh |
| --- | --- | --- |
| **Discovered** | App thấy advertisement hoặc thiết bị qua discovery. | Đã pair/bond hoặc được phép đọc dữ liệu. |
| **Connected** | Có link BLE/Classic ở mức transport. | GATT service có đúng schema, user có quyền thiết bị. |
| **Paired/Bonded** | OS và thiết bị thực hiện cơ chế ghép cặp/lưu khóa phù hợp. | Firmware hiện tại trusted, dữ liệu đúng tenant, mọi characteristic được bảo vệ. |
| **Associated** | App/OS ghi nhận phụ kiện liên quan đến người dùng/app (ví dụ Android Companion Device Manager). | Có data connection hoặc tự cấp mọi Bluetooth permission. |
| **Authorized by application** | Device identity/owner được xác thực và map tới tài khoản/đơn vị. | OS sẽ giữ kết nối vô hạn khi app nền. |

BLE không phải lúc nào cũng cần bonding: một số thiết bị cho phép đọc dữ liệu công khai, thiết bị khác yêu cầu encryption/authentication khi truy cập protected characteristic. Chính sách phải do **threat model và firmware contract** quyết định, không bật pair tất cả thiết bị cho dễ.

### 5.2. Chọn thiết bị bằng ID ổn định, không chỉ tên hiển thị

Tên như `"Smart Scale"` có thể trùng ở nhiều cân. **RSSI** có thể dao động theo tay cầm, tường, hướng antenna; không dùng RSSI là bằng chứng duy nhất cân đang được chọn đúng.

BLE devices có thể dùng **random/private addresses**; địa chỉ MAC trên Android có thể thay đổi theo privacy mode, và iOS Core Bluetooth công bố `CBPeripheral.identifier` chứ không cung cấp một raw MAC ổn định tùy ý cho app. Cần mô hình:

```text
DeviceCandidate:
  advertisedName?         // Gợi ý UI, không là identity
  advertisedServiceIds[]   // Lọc thiết bị phù hợp
  observedSignalRSSI       // Chỉ hỗ trợ sắp xếp gần/xa tương đối
  platformHandle           // Android BluetoothDevice / iOS CBPeripheral
  manufacturerData?        // Chỉ parse theo protocol + privacy policy

TrustedDeviceBinding:
  appDeviceId               // ID ổn định do nghiệp vụ quản
  deviceSerialOrCertificate // Nếu protocol xác thực được
  userApprovedAlias
  tenantId
  validatedFirmwareProtocolVersion
```

Đừng lấy **một device name hoặc MAC không được xác minh** làm khóa chính duy nhất cho dữ liệu kiểm kê. Sau khi device được user chọn, dùng **challenge/serial/certificate hoặc bước vật lý** theo khả năng thiết bị để buộc đúng với tài khoản và kho.

### 5.3. Android Companion Device Manager có vai trò riêng

`CompanionDeviceManager` có thể hỗ trợ user chọn/associate thiết bị qua UI hệ thống theo những điều kiện OS, giảm nhu cầu app tự quản một số bước discovery trong bài toán phụ kiện. Nhưng:

- Association không phải GATT/RFCOMM connection.
- Association không tự vượt runtime Bluetooth permissions hay mọi hạn chế nền.
- Cần kiểm device filter, version OS, quyền và lifecycle của association theo API thật.
- Trên iOS không có một API `CompanionDeviceManager` tương đương để copy 1:1.

Nên dùng khi workflow “thiết bị đồng hành đã được người dùng chọn” phù hợp; không thay hết cho giao thức dữ liệu giữa app và firmware.

## 6. Android: permissions Bluetooth theo phiên bản hệ điều hành

### 6.1. Nearby devices từ Android 12

Từ Android **12 (API 31)**, các quyền Bluetooth hiện đại gồm:

- `BLUETOOTH_SCAN`: khám phá/quét thiết bị Bluetooth theo các API liên quan.
- `BLUETOOTH_CONNECT`: kết nối/trao đổi với thiết bị và nhiều API quản trạng thái Bluetooth đã kết nối.
- `BLUETOOTH_ADVERTISE`: quảng bá khi app đóng vai trò advertiser/peripheral phù hợp.

Các quyền này là **runtime permissions** thuộc nhóm Nearby devices trên phiên bản OS áp dụng. Không chỉ thêm manifest rồi gọi `startScan()` không cần hỏi. Một ứng dụng chỉ đọc cân BLE dạng central thường **không cần BLUETOOTH_ADVERTISE**; yêu cầu thêm quyền mà không có tính năng chỉ làm UX phức tạp.

### 6.2. Trước Android 12: vị trí và quét BLE

Trên Android 6–11, nhiều luồng BLE scan cần permission vị trí runtime thích hợp, thường là `ACCESS_FINE_LOCATION` ở các mục tiêu OS/target SDK hiện đại của giai đoạn đó, cùng các Bluetooth permissions cũ trong manifest. Đặc biệt, trên Android 10–11, scan/location khi app ở nền còn chịu giới hạn vị trí nền trong những trường hợp được hệ thống quy định.

**Không suy ra:** có `BLUETOOTH_CONNECT` là được scan, có `ACCESS_FINE_LOCATION` là radio đã bật, hoặc có quyền scan là được scan không giới hạn khi app nền. Hãy phân biệt **permission**, **radio state**, **scheduling/background limits** và **thiết bị đã phát quảng bá hay chưa**.

### 6.3. AndroidManifest.xml cho ứng dụng BLE central có hỗ trợ Android cũ

Ví dụ có định hướng **không suy ra vị trí vật lý từ Bluetooth** (chỉ tìm thiết bị cân để kết nối). Kiểm target SDK, nhu cầu thực tế và chính sách cửa hàng trước khi áp dụng:

```xml
<manifest xmlns:android="http://schemas.android.com/apk/res/android">
    <uses-feature
        android:name="android.hardware.bluetooth_le"
        android:required="false" />

    <!-- Android 11 trở về trước: Bluetooth permissions cũ -->
    <uses-permission
        android:name="android.permission.BLUETOOTH"
        android:maxSdkVersion="30" />
    <uses-permission
        android:name="android.permission.BLUETOOTH_ADMIN"
        android:maxSdkVersion="30" />

    <!-- Dành cho BLE scanning trên phiên bản cũ khi cần. -->
    <uses-permission
        android:name="android.permission.ACCESS_FINE_LOCATION"
        android:maxSdkVersion="30" />

    <!-- Android 12+: chỉ khai neverForLocation khi THẬT SỰ đúng. -->
    <uses-permission
        android:name="android.permission.BLUETOOTH_SCAN"
        android:usesPermissionFlags="neverForLocation" />
    <uses-permission
        android:name="android.permission.BLUETOOTH_CONNECT" />

    <application>
        <!-- Activities/services khai báo riêng theo ứng dụng. -->
    </application>
</manifest>
```

**Giải thích `neverForLocation`:** đây là **khẳng định của nhà phát triển** rằng kết quả scan không được dùng để suy ra vị trí vật lý. Android có thể **lọc một số beacon quảng bá** khi gắn cờ này. Nếu ứng dụng sử dụng BLE để suy ra vị trí, gần thiết bị ở một điểm cố định, indoor positioning hoặc tính năng location-related, **không khai sai `neverForLocation` để né permission**. Khi chức năng cần vị trí trên Android 12+, mô hình permission phải thêm location permissions thích hợp thay vì copy manifest ví dụ này.

### 6.4. Permission predicate tối thiểu cho demo

```kotlin
import android.Manifest
import android.content.Context
import android.content.pm.PackageManager
import android.os.Build
import androidx.core.content.ContextCompat

fun hasBleCentralPermissions(context: Context): Boolean {
    fun granted(permission: String) =
        ContextCompat.checkSelfPermission(
            context, permission
        ) == PackageManager.PERMISSION_GRANTED

    return if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.S) {
        granted(Manifest.permission.BLUETOOTH_SCAN) &&
        granted(Manifest.permission.BLUETOOTH_CONNECT)
    } else {
        // Mẫu cho Android 6-11 khi app dùng BLE scan.
        granted(Manifest.permission.ACCESS_FINE_LOCATION)
    }
}
```

**Không có nghĩa code này đủ cho mọi app.** Nó là predicate **conservative** cho scan+connect. Một app chỉ kết nối thiết bị đã biết có thể không cần scan tại thời điểm đó; một app beacon location sẽ cần quyền khác; Android cũ hơn API 23 có cách runtime permission khác. Trước khi gọi `BluetoothAdapter.isEnabled`/`startScan`/`connectGatt`, kiểm API và runtime permission liên quan, đồng thời xử lý `SecurityException` nếu quyền bị thu hồi giữa các bước.

### 6.5. Yêu cầu permission đúng thời điểm

Với app kiểm kê, thời điểm hợp lý là khi nhân viên bấm **“Kết nối cân”**, không phải ngay lúc đăng nhập. Quy trình:

1. Kiểm thiết bị có hỗ trợ Bluetooth/BLE không.
2. Giải thích vì sao app cần tìm cân ở gần.
3. Xin runtime permissions theo OS; hỗ trợ từ chối và dẫn đến cách nhập số cân thủ công.
4. Nếu Bluetooth đang tắt, mời người dùng bật qua UI hệ thống phù hợp; **không giả định app được bật radio im lặng**.
5. Chỉ bắt đầu scan khi có quyền/radio hợp lệ và màn hình/phiên tương tác thực sự yêu cầu.
6. Khi user rời chức năng, dừng scan và giải phóng connection theo chính sách.

### 6.6. Background không tự được mở bởi Bluetooth permission

Trên Android hiện đại có những ràng buộc khi scan/connect và khi khởi động foreground service từ background. Với một phiên kết nối thiết bị người dùng chủ động bật, cần đánh giá **`connectedDevice` foreground-service type**, các quyền/prerequisites thích hợp và ngoại lệ start FGS theo OS/target. Nhưng **có BLUETOOTH_CONNECT không tự cho phép app chạy vô hạn hoặc khởi động service lúc nào cũng được**.

Nếu nhiệm vụ là thu một số đo khi nhân viên đang ở màn hình kiểm kê, giữ phạm vi **foreground UI** có thể đơn giản và an toàn hơn việc tạo một service nền. Nếu cần nhận dữ liệu khi app bị suspend, nên cân nhắc **thiết bị tự lưu samples và đồng bộ sau** trước khi hứa realtime 24/7.

## 7. Android: quét BLE có filter và giới hạn thời gian

### 7.1. Không quét mọi thiết bị liên tục

`BluetoothLeScanner` nhận `ScanFilter`, `ScanSettings` và `ScanCallback`. Một màn hình chọn cân nên:

- Lọc theo **service UUID** mà firmware thật sự quảng bá; nếu thiết bị không chứa service trong advertisement, dùng loại filter/flow được hãng hỗ trợ thay vì kết luận máy hỏng.
- Chỉ scan trong **cửa sổ ngắn khi user yêu cầu**; dừng khi đã chọn hoặc màn hình đóng.
- Không dựa vào display name trùng nhau để tự kết nối; hiển thị alias/model/serial nếu đã xác minh.
- Giới hạn danh sách theo identity/candidate key hợp lệ để không thêm cùng peripheral hàng chục lần.
- Xử lý lỗi `onScanFailed` và trạng thái Bluetooth bị tắt.

### 7.2. Kotlin: skeleton quét một service cụ thể

```kotlin
import android.annotation.SuppressLint
import android.bluetooth.BluetoothManager
import android.bluetooth.le.BluetoothLeScanner
import android.bluetooth.le.ScanCallback
import android.bluetooth.le.ScanFilter
import android.bluetooth.le.ScanResult
import android.bluetooth.le.ScanSettings
import android.content.Context
import android.os.ParcelUuid
import java.util.UUID

class ScaleBleScanner(
    private val context: Context,
    private val onFound: (ScanResult) -> Unit,
    private val onFailure: (Int) -> Unit
) {
    private val manager =
        context.getSystemService(Context.BLUETOOTH_SERVICE)
            as BluetoothManager

    private var scanner: BluetoothLeScanner? = null
    private var callback: ScanCallback? = null

    // Caller phải kiểm hasBleCentralPermissions() và radio state
    // trước lời gọi; annotation không phải cách xin quyền.
    @SuppressLint("MissingPermission")
    fun start(serviceUUID: UUID) {
        check(hasBleCentralPermissions(context))
        check(manager.adapter?.isEnabled == true) {
            "Bluetooth is disabled or unsupported"
        }
        stop()
        val availableScanner = manager.adapter.bluetoothLeScanner
            ?: error("BLE scanner unavailable")

        val filter = ScanFilter.Builder()
            .setServiceUuid(ParcelUuid(serviceUUID))
            .build()
        val settings = ScanSettings.Builder()
            .setScanMode(ScanSettings.SCAN_MODE_LOW_LATENCY)
            .build()

        val scanCallback = object : ScanCallback() {
            override fun onScanResult(
                callbackType: Int,
                result: ScanResult
            ) {
                onFound(result)
            }

            override fun onScanFailed(errorCode: Int) {
                onFailure(errorCode)
            }
        }

        callback = scanCallback
        scanner = availableScanner
        availableScanner.startScan(
            listOf(filter), settings, scanCallback
        )
    }

    @SuppressLint("MissingPermission")
    fun stop() {
        val active = callback
        callback = null
        if (active != null) {
            scanner?.stopScan(active)
        }
        scanner = null
    }
}
```

Ví dụ **không tự đặt timeout**: caller/owner phải dừng scan sau một khoảng hợp lý, khi lifecycle rời màn hình hoặc khi đã chọn thiết bị, đồng thời xử lý permission revoke. `SCAN_MODE_LOW_LATENCY` có thể tăng tiêu thụ pin; dùng **trong thời gian khám phá chủ động**, không giữ mãi trong worker nền. Nếu callback được dùng để cập nhật UI, hãy chuyển dữ liệu vào ViewModel/state theo thread-safety/lifecycle chuẩn thay vì giữ Activity reference trong scanner lâu sống.

### 7.3. Phải phân biệt candidate và thiết bị được xác thực

Một `ScanResult` có thể chứa RSSI, record advertisement, `BluetoothDevice` và tên (tùy quyền/firmware). Nó chỉ là **dữ liệu khám phá**. Sau khi user chọn:

```text
Candidate found by scanner
  -> user sees alias and verified model if known
  -> connect
  -> discover expected service/characteristic
  -> read device identity/version
  -> authenticate or challenge if protocol supports
  -> bind appDeviceId to business site/account
  -> show "Đã kết nối đúng cân"
```

Không đặt `trusted=true` chỉ vì user chọn một tên từ scan. Với dữ liệu kiểm kê có giá trị kinh tế, sai thiết bị dẫn đến sai phiếu ngay cả khi BLE transport hoạt động hoàn hảo.

## 8. Android: BluetoothGatt và luồng đọc số đo

### 8.1. Kết nối khác với khám phá dịch vụ

Sau khi nhận `BluetoothDevice` phù hợp, app có thể gọi `connectGatt(...)` (khi có permission phù hợp). Phải chờ callback `onConnectionStateChange` báo link thành công mới tiếp tục `discoverServices()`. Sau khi `onServicesDiscovered` thành công, kiểm **service UUID, characteristic UUID và properties**; nếu thiếu, chuyển trạng thái **UNSUPPORTED_PROTOCOL**, không thử đọc một UUID đoán mò.

### 8.2. Chu trình ứng dụng theo state machine

```mermaid
stateDiagram-v2
    [*] --> Idle
    Idle --> Scanning: User bắt đầu tìm
    Scanning --> Connecting: User chọn candidate
    Scanning --> Idle: Timeout hoặc user hủy
    Connecting --> Discovering: Link established
    Connecting --> Backoff: Error/timeout
    Discovering --> Subscribing: Expected service verified
    Discovering --> Unsupported: Missing UUID/schema
    Subscribing --> Ready: CCCD configured/acknowledged
    Subscribing --> Backoff: Setup error
    Ready --> Ready: Measurement received/validated
    Ready --> Backoff: Link lost
    Ready --> Idle: User disconnect
    Backoff --> Connecting: Bounded retry if allowed
    Backoff --> Idle: User stops/permission gone
    Unsupported --> Idle: Show compatible device advice
```

**Không đánh dấu READY chỉ vì `connectGatt` trả về một `BluetoothGatt` object.** Object đó là handle cho quá trình kết nối, không phải bằng chứng service/notify đã sẵn sàng.

### 8.3. GATT callback mẫu, tương thích biến thể Android API

Ví dụ bên dưới giả định firmware có measurement service/characteristic **giống UUID minh họa ở mục 4** và characteristic hỗ trợ `NOTIFY`. Các callback xử lý dữ liệu có thể được gọi trên thread không phải main, vì vậy callback `onPacket` phải được caller đưa vào một owner đồng bộ phù hợp.

```kotlin
import android.annotation.SuppressLint
import android.bluetooth.BluetoothGatt
import android.bluetooth.BluetoothGattCallback
import android.bluetooth.BluetoothGattCharacteristic
import android.bluetooth.BluetoothGattDescriptor
import android.bluetooth.BluetoothProfile
import android.os.Build
import java.util.UUID

private val SCALE_SERVICE = UUID.fromString(
    "12345678-1234-5678-1234-56789ABC0001"
)
private val SCALE_WEIGHT = UUID.fromString(
    "12345678-1234-5678-1234-56789ABC0002"
)
private val CCCD = UUID.fromString(
    "00002902-0000-1000-8000-00805f9b34fb"
)

class ScaleGattCallback(
    private val onPacket: (ByteArray) -> Unit,
    private val onError: (String) -> Unit,
    private val onReady: () -> Unit
) : BluetoothGattCallback() {

    @SuppressLint("MissingPermission")
    override fun onConnectionStateChange(
        gatt: BluetoothGatt,
        status: Int,
        newState: Int
    ) {
        if (status == BluetoothGatt.GATT_SUCCESS &&
            newState == BluetoothProfile.STATE_CONNECTED
        ) {
            gatt.discoverServices()
        } else {
            onError("GATT disconnected or failed: $status")
            gatt.close()
        }
    }

    @SuppressLint("MissingPermission")
    override fun onServicesDiscovered(
        gatt: BluetoothGatt,
        status: Int
    ) {
        val characteristic =
            gatt.getService(SCALE_SERVICE)
                ?.getCharacteristic(SCALE_WEIGHT)
        if (status != BluetoothGatt.GATT_SUCCESS ||
            characteristic == null ||
            (characteristic.properties and
              BluetoothGattCharacteristic.PROPERTY_NOTIFY) == 0
        ) {
            onError("Measurement service/notify not supported")
            gatt.disconnect()
            return
        }

        if (!gatt.setCharacteristicNotification(
                characteristic, true
            )
        ) {
            onError("Local notification registration failed")
            gatt.disconnect()
            return
        }

        val descriptor = characteristic.getDescriptor(CCCD)
        if (descriptor == null) {
            onError("CCCD missing")
            gatt.disconnect()
            return
        }

        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU) {
            val code = gatt.writeDescriptor(
                descriptor,
                BluetoothGattDescriptor.ENABLE_NOTIFICATION_VALUE
            )
            if (code != android.bluetooth.BluetoothStatusCodes.SUCCESS) {
                onError("CCCD write not queued: $code")
                gatt.disconnect()
            }
        } else {
            @Suppress("DEPRECATION")
            descriptor.value =
                BluetoothGattDescriptor.ENABLE_NOTIFICATION_VALUE
            @Suppress("DEPRECATION")
            val started = gatt.writeDescriptor(descriptor)
            if (!started) {
                onError("CCCD write not started")
                gatt.disconnect()
            }
        }
    }

    override fun onDescriptorWrite(
        gatt: BluetoothGatt,
        descriptor: BluetoothGattDescriptor,
        status: Int
    ) {
        if (descriptor.uuid == CCCD &&
            status == BluetoothGatt.GATT_SUCCESS
        ) {
            onReady()
        } else {
            onError("CCCD setup failed: $status")
        }
    }

    override fun onCharacteristicChanged(
        gatt: BluetoothGatt,
        characteristic: BluetoothGattCharacteristic,
        value: ByteArray
    ) {
        if (characteristic.uuid == SCALE_WEIGHT) {
            onPacket(value.copyOf())
        }
    }

    @Deprecated("Legacy callback on Android before API 33")
    override fun onCharacteristicChanged(
        gatt: BluetoothGatt,
        characteristic: BluetoothGattCharacteristic
    ) {
        if (Build.VERSION.SDK_INT < Build.VERSION_CODES.TIRAMISU &&
            characteristic.uuid == SCALE_WEIGHT
        ) {
            @Suppress("DEPRECATION")
            val snapshot = characteristic.value?.clone() ?: return
            onPacket(snapshot)
        }
    }
}
```

Đây là **skeleton cho callback setup + receive**, không phải một `BluetoothGatt` manager sản xuất hoàn chỉnh. App còn phải giữ reference và **owner duy nhất của GATT connection**, xử lý close idempotently, race giữa disconnect/CCCD write, timeout, permission revoked và parser theo firmware thật.

Chú ý:

- `setCharacteristicNotification(true)` chỉ cấu hình phía Android client; với GATT service phổ biến còn phải **ghi CCCD 0x2902** phía thiết bị.
- Hoàn tất CCCD là **một thao tác bất đồng bộ**: chỉ đánh dấu READY khi nhận kết quả `onDescriptorWrite` phù hợp; ví dụ vẫn cần kiểm đó đúng descriptor đang được claim và phiên connection hiện hành.
- Android 13+ giới thiệu overload callback `onCharacteristicChanged(gatt, characteristic, value)` để giảm rủi ro dùng giá trị mutable cũ; trên Android cũ dùng callback legacy có kiểm version.
- Không thực hiện nhiều GATT operations “song song” rồi đoán kết quả: cần **serialize command queue** ở data layer và ghép từng response với operation tương ứng.
- `@SuppressLint("MissingPermission")` trong ví dụ **không cấp quyền**. Caller phải kiểm quyền `BLUETOOTH_CONNECT` trước khi thao tác, và bắt/đối phó `SecurityException` khi OS thu hồi quyền.
- Khi `onPacket` nhận bytes, **không parse bằng cảm giác theo format**. Chuyển tới một parser có protocol version, unit, length/CRC và test riêng.

### 8.4. Khi cần indicate hoặc read thay notify

Nếu characteristic chỉ có `PROPERTY_INDICATE`, cần thiết lập `ENABLE_INDICATION_VALUE` trong CCCD. Nếu chỉ có `PROPERTY_READ`, dùng `readCharacteristic` và nhận `onCharacteristicRead` theo API version tương ứng. Không ghi CCCD cho một characteristic không có notify/indicate chỉ vì ví dụ đang dùng notify.

## 9. Android: Bluetooth Classic RFCOMM/SPP khi thiết bị thật sự hỗ trợ

### 9.1. Không dùng BluetoothGatt cho cổng nối tiếp Classic

Một số máy in cũ hoặc thiết bị công nghiệp nói chuyện bằng **SPP** (serial byte stream trên RFCOMM). Nếu thiết bị và Android hỗ trợ profile này, tích hợp có thể dùng `BluetoothDevice.createRfcommSocketToServiceRecord(uuid)` rồi `BluetoothSocket.connect()`.

Nhưng **đừng dùng SPP chỉ vì “thiết bị Bluetooth là Classic”**. Tai nghe, keyboard, gamepad có thể dùng profiles khác mà app nhận qua APIs hệ thống. UUID dịch vụ SPP phải được kiểm với device service record/protocol của hãng.

### 9.2. Kotlin: kết nối serial trên dispatcher I/O

```kotlin
import android.annotation.SuppressLint
import android.bluetooth.BluetoothDevice
import android.bluetooth.BluetoothSocket
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import java.io.IOException
import java.util.UUID

@SuppressLint("MissingPermission")
suspend fun openSerialSocket(
    device: BluetoothDevice,
    serviceUUID: UUID
): BluetoothSocket = withContext(Dispatchers.IO) {
    // Caller đã kiểm CONNECT permission (Android 12+) và thiết bị.
    val socket = device.createRfcommSocketToServiceRecord(serviceUUID)
    try {
        socket.connect()   // Blocking call: tuyệt đối không gọi ở main.
        socket
    } catch (cause: IOException) {
        try {
            socket.close()
        } catch (_: IOException) {
            // Ghi diagnostic an toàn nếu cần.
        }
        throw cause
    }
}
```

`BluetoothSocket.connect()` là lời gọi blocking; đưa vào `Dispatchers.IO` không có nghĩa coroutine cancellation chắc chắn ngắt được một kết nối đang treo. Connection owner cần có **deadline và cơ chế `socket.close()` từ lifecycle/cancellation theo thiết kế**; tránh leak socket khi người dùng rời màn hình. Nếu đang thực hiện Classic device discovery, cân nhắc dừng discovery trước khi connect để giảm ảnh hưởng; phải kiểm permission phù hợp trước khi gọi API discovery.

### 9.3. Gửi bytes qua output stream

```kotlin
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext

suspend fun sendPrinterCommand(
    socket: BluetoothSocket,
    payload: ByteArray
) = withContext(Dispatchers.IO) {
    socket.outputStream.write(payload)
    socket.outputStream.flush()
}
```

Đây là **vận chuyển bytes**; `flush()` không chứng minh máy in đã in giấy. Một máy in thực có thể yêu cầu ESC/POS, CPCL, ZPL hoặc protocol nhà sản xuất, status/readback, encoding và flow control. Nếu lệnh **IN TEM** quan trọng, cần cơ chế đánh dấu operation đã gửi/in, in lại có kiểm soát và tránh in trùng khi mất ACK.

### 9.4. BluetoothSocket khác kết nối HID/audio

- Không mở socket RFCOMM tới tai nghe để phát WAV; dùng OS audio APIs.
- Nếu máy quét là HID keyboard, app thường nhận dữ liệu qua focused field; không cần custom `InputStream`.
- Nếu máy in công bố BLE GATT thay vì SPP, dùng BLE characteristic write theo hãng; không ép qua `BluetoothSocket`.

Điểm quyết định vẫn là **profile và contract firmware**, không phải icon Bluetooth xuất hiện trên máy.

## 10. iOS: Core Bluetooth cho BLE central và GATT client

### 10.1. Core Bluetooth là API cho BLE, không phải mọi profile Classic

Trên iOS, `CoreBluetooth` cung cấp các đối tượng quan trọng:

| API | Vai trò trong ứng dụng sổ tay/kiểm kê |
| --- | --- |
| `CBCentralManager` | Theo dõi trạng thái Bluetooth, scan, kết nối BLE peripheral. |
| `CBPeripheral` | Handle cho BLE peripheral đã tìm thấy/được khôi phục; discover/read/write/subscribe GATT. |
| `CBService` | Một GATT service phía peripheral. |
| `CBCharacteristic` | Một giá trị có properties read/write/notify/indicate. |
| `CBPeripheralManager` | Khi iPhone/iPad đóng vai trò GATT server/BLE peripheral theo API/hạn chế cho phép. |
| `CBCentralManagerDelegate` / `CBPeripheralDelegate` | Bất đồng bộ callback trạng thái, discovery, dữ liệu và disconnect. |

`CBCentralManager` không “trả về địa chỉ MAC vật lý ổn định”: app quản `CBPeripheral.identifier` trong bối cảnh OS và phải nhận diện thiết bị nghiệp vụ bằng protocol/identity phù hợp, đặc biệt sau reset thiết bị, đổi máy, reinstall hoặc firmware thay đổi.

### 10.2. Usage description

Ứng dụng sử dụng Core Bluetooth cần khai báo **mục đích sử dụng Bluetooth** theo yêu cầu phiên bản iOS, ví dụ trong Info.plist cho iOS hiện đại:

```xml
<key>NSBluetoothAlwaysUsageDescription</key>
<string>Ứng dụng kết nối cân Bluetooth được bạn chọn để ghi số đo vào phiếu kiểm kê.</string>
```

Tên key có chữ `Always` **không có nghĩa app tự động được quét/nhận dữ liệu liên tục khi background**. Mô tả phải trung thực, được localize và phản ánh chức năng thật. Nếu ứng dụng hỗ trợ iOS rất cũ, kiểm thêm usage description keys tương ứng phiên bản đó; không lấy một đoạn Info.plist làm cấu hình đủ cho mọi deployment target.

### 10.3. Swift: central manager theo lifecycle của đối tượng

Ví dụ sau tập trung vào một cân BLE với UUID **giả định trong mục 4**. Nó minh họa scan theo service, connect, discover GATT, subscribe và nhận packet:

```swift
import Foundation
import CoreBluetooth

final class ScaleCentral: NSObject,
    CBCentralManagerDelegate, CBPeripheralDelegate {

    private let serviceID = CBUUID(
        string: "12345678-1234-5678-1234-56789ABC0001"
    )
    private let measurementID = CBUUID(
        string: "12345678-1234-5678-1234-56789ABC0002"
    )

    private var central: CBCentralManager!
    private var activePeripheral: CBPeripheral?
    private var wantsScan = false

    var onState: (String) -> Void = { _ in }
    var onPacket: (Data) -> Void = { _ in }

    override init() {
        super.init()
        // queue:nil: callbacks được gửi qua main queue.
        central = CBCentralManager(delegate: self, queue: nil)
    }

    func startUserSelectedScan() {
        wantsScan = true
        if central.state == .poweredOn {
            scanNow()
        } else {
            onState("Bluetooth chưa sẵn sàng")
        }
    }

    private func scanNow() {
        // Lọc service ID có mặt trong advertisement nếu firmware hỗ trợ.
        central.scanForPeripherals(
            withServices: [serviceID],
            options: nil
        )
        onState("Đang tìm cân")
    }

    func centralManagerDidUpdateState(_ central: CBCentralManager) {
        switch central.state {
        case .poweredOn:
            if wantsScan { scanNow() }
        case .poweredOff:
            onState("Bluetooth đã tắt")
        case .unauthorized:
            onState("Ứng dụng chưa được cấp quyền Bluetooth")
        case .unsupported:
            onState("Thiết bị không hỗ trợ Bluetooth phù hợp")
        default:
            onState("Bluetooth đang chưa sẵn sàng")
        }
    }

    func centralManager(
        _ central: CBCentralManager,
        didDiscover peripheral: CBPeripheral,
        advertisementData: [String: Any],
        rssi RSSI: NSNumber
    ) {
        // Demo chọn candidate đầu tiên, KHÔNG dùng cho kho có nhiều cân.
        central.stopScan()
        wantsScan = false
        activePeripheral = peripheral
        peripheral.delegate = self
        central.connect(peripheral, options: nil)
        onState("Đang kết nối")
    }

    func centralManager(
        _ central: CBCentralManager,
        didConnect peripheral: CBPeripheral
    ) {
        peripheral.discoverServices([serviceID])
    }

    func centralManager(
        _ central: CBCentralManager,
        didFailToConnect peripheral: CBPeripheral,
        error: Error?
    ) {
        onState("Không kết nối được")
        activePeripheral = nil
    }

    func centralManager(
        _ central: CBCentralManager,
        didDisconnectPeripheral peripheral: CBPeripheral,
        error: Error?
    ) {
        onState("Đã ngắt kết nối")
        if activePeripheral === peripheral {
            activePeripheral = nil
        }
    }

    func peripheral(
        _ peripheral: CBPeripheral,
        didDiscoverServices error: Error?
    ) {
        guard error == nil,
              let service = peripheral.services?
                .first(where: { $0.uuid == serviceID }) else {
            onState("Thiếu service đo khối lượng")
            return
        }
        peripheral.discoverCharacteristics(
            [measurementID],
            for: service
        )
    }

    func peripheral(
        _ peripheral: CBPeripheral,
        didDiscoverCharacteristicsFor service: CBService,
        error: Error?
    ) {
        guard error == nil,
              let characteristic = service.characteristics?
                .first(where: { $0.uuid == measurementID }),
              characteristic.properties.contains(.notify) else {
            onState("Thiết bị không hỗ trợ Notify")
            return
        }
        peripheral.setNotifyValue(true, for: characteristic)
    }

    func peripheral(
        _ peripheral: CBPeripheral,
        didUpdateNotificationStateFor characteristic: CBCharacteristic,
        error: Error?
    ) {
        if error == nil && characteristic.isNotifying {
            onState("Sẵn sàng nhận số đo")
        } else {
            onState("Không đăng ký nhận số đo được")
        }
    }

    func peripheral(
        _ peripheral: CBPeripheral,
        didUpdateValueFor characteristic: CBCharacteristic,
        error: Error?
    ) {
        guard error == nil,
              characteristic.uuid == measurementID,
              let data = characteristic.value else {
            return
        }
        onPacket(data)
    }

    func stop() {
        wantsScan = false
        central.stopScan()
        if let peripheral = activePeripheral {
            central.cancelPeripheralConnection(peripheral)
        }
        activePeripheral = nil
    }
}
```

**Giới hạn quan trọng của ví dụ:**

- Nó **chọn thiết bị đầu tiên** để gói gọn Core Bluetooth callback flow; trong ứng dụng thực phải hiển thị **danh sách candidates để user chọn**, kiểm identity/firmware rồi mới connect.
- Không có timeout, retry, state reducer, multi-device manager hay xác thực. Chúng được thiết kế ở các mục tiếp theo.
- `CBCentralManager(delegate:queue:nil)` dùng main queue trong ví dụ; parser nặng, lưu file và đồng bộ không nên chiếm main thread. Nếu dùng Swift strict concurrency, kiểm actor isolation và delegate conformance của SDK hiện hành trước khi copy vào production.
- Không đọc value nếu characteristic chỉ hỗ trợ `.notify` mà chưa nhận notification state thành công; cũng không tự dùng `.read` nếu firmware không công bố `.read`.
- Khi permission bị từ chối, không gọi `scanForPeripherals` như một cách né quyền; UI cần có hướng dẫn và fallback nhập số thủ công.
- Một callback `didDisconnectPeripheral` có thể đến sau khi người dùng đã chọn cân khác. Chỉ áp dụng kết quả cho **connection owner/version hiện hành**, không xóa state của connection mới vì callback cũ.

### 10.4. Chú ý về môi trường test

Core Bluetooth cần thiết bị và môi trường radio thật để kiểm các trạng thái kết nối và GATT. Simulator có thể không phản ánh đầy đủ hành vi phần cứng/peripheral thực tế; unit tests nên dùng **mock protocol/adapter**, còn integration/end-to-end cần cân BLE thật với firmware version được ghi nhận.

## 11. iOS: Bluetooth Classic, External Accessory, HID và audio

### 11.1. Không có API Swift công khai tương đương mọi Android RFCOMM socket

Một vấn đề mua thiết bị phổ biến:

```text
Máy in mẫu P-01:
  Marketing: "Bluetooth Printer"
  Firmware: Bluetooth Classic SPP
  Android SDK: BluetoothSocket / RFCOMM
  iOS API do hãng công bố: KHÔNG

=> Android có thể làm được với protocol phù hợp.
=> iOS app KHÔNG được mặc định mở SPP raw giống Android.
=> Phải đổi model, dùng SDK iOS được hỗ trợ, BLE/Wi-Fi,
   hoặc giải pháp phần cứng/gateway được kiểm chứng.
```

Trên iOS, **External Accessory framework** và chương trình phụ kiện tương thích **MFi** liên quan đến một số thiết bị/protocol Classic chuyên dụng theo thiết kế của nhà sản xuất. Ứng dụng phải xác định protocol string được thiết bị công bố, hỗ trợ/chứng nhận tương ứng và entitlements/configuration nếu có yêu cầu. **Không** tự khai một protocol string trong Info.plist rồi cho rằng một máy in SPP thông thường sẽ xuất hiện để app mở connection.

### 11.2. Những thiết bị mà OS quản sẵn

| Nhóm | Android app | iOS app | Điểm chung |
| --- | --- | --- | --- |
| Tai nghe Bluetooth | AudioManager/audio capture/output APIs theo route và permission. | AVAudioSession/audio route APIs. | Bluetooth audio profile do OS quản, không phải custom GATT byte stream. |
| Máy quét HID keyboard | Text/keyboard input trong Activity/Compose TextField. | TextField/UITextField/SwiftUI input. | Cần focus, ký tự kết thúc, validation và ngăn accidental input. |
| Game controller chuẩn | Input/game controller APIs nếu OS hỗ trợ. | Game Controller framework nếu phù hợp. | Không coi controller là cân GATT tùy ý. |
| Máy in có SDK vendor | Android SDK/Classic/BLE theo hãng. | iOS SDK/ExternalAccessory/BLE/Wi-Fi được hỗ trợ. | Có test thật trên chính model, firmware và OS. |

**Chọn API theo profile** giúp tránh các thao tác Bluetooth không cần thiết và phù hợp cách người dùng đã pair thiết bị trong Settings.

### 11.3. Nếu iPhone cần làm BLE peripheral?

`CBPeripheralManager` có thể cho ứng dụng công bố services/characteristics và quảng bá BLE theo các quy tắc của iOS. Đây là trường hợp app điện thoại **phát một dữ liệu dịch vụ** cho thiết bị khác, không phải kiểu cân thông thường.

Trước khi chọn:

- Xác định điện thoại làm **central hay peripheral**.
- Kiểm giới hạn advertise payload và khả năng scan/advertising trong background.
- Định nghĩa service UUID/characteristic security.
- Đừng hứa iPhone luôn quảng bá tên thiết bị/UUID ở background giống foreground.
- Thiết kế consumer chấp nhận discovery delay và radio off.

Không dùng `CBPeripheralManager` để giải quyết một máy in Classic SPP không có giao thức iOS được hỗ trợ.

## 12. GATT data protocol: frame, endianness, MTU và lỗi giữa gói

### 12.1. “Nhận được ByteArray/Data” mới là bắt đầu

BLE GATT cung cấp payload bytes, nhưng ứng dụng kiểm kê cần biết **đơn vị, số đo, tính hợp lệ và ID phiên**. Ví dụ thiết bị cân phát thông điệp giả định:

```text
Frame layout (minh họa, KHÔNG phải Bluetooth SIG profile):
  protocolVersion : UInt8
  messageType     : UInt8      1 = measurement, 2 = status
  sequence        : UInt16 LE
  payloadLength   : UInt8
  payload         : N bytes
  checksum        : UInt16 LE (CRC-16 do firmware định nghĩa)

Measurement payload:
  weightMilligrams: Int32 LE
  stableFlag      : UInt8      0 = đang dao động, 1 = ổn định
  deviceTimestamp : UInt32 LE (nếu thiết bị hỗ trợ)
```

**Lưu ý:** chỉ có thể tính CRC-16 khi biết **polynomial, initial value, reflection, vùng byte được tính và final XOR** từ firmware; không tự dùng một hàm CRC tùy ý rồi coi thiết bị sai. Dữ liệu ở đây thiết kế cho bài, không đại diện protocol hãng.

### 12.2. Kotlin: parser bảo vệ chiều dài, version và đơn vị

Ví dụ bên dưới **chỉ parse phần header + weight/stability** của frame giả định ở trên, và coi phần checksum là dữ liệu cần được **validator riêng** xác minh trước khi gọi parser. Vì vậy **không được đưa raw radio bytes chưa verify CRC thẳng vào business DB**.

```kotlin
import java.nio.ByteBuffer
import java.nio.ByteOrder

data class WeightMeasurement(
    val sequence: Int,
    val milligrams: Int,
    val stable: Boolean
)

fun parseVerifiedMeasurementFrame(
    frame: ByteArray,
    crcVerified: Boolean
): WeightMeasurement? {
    // Header: 1 ver + 1 type + 2 seq + 1 len = 5 bytes
    // Payload in this example: Int32 weight + UInt8 stable = 5 bytes.
    // Checksum: 2 bytes.
    if (!crcVerified || frame.size != 12) return null

    val buffer = ByteBuffer.wrap(frame)
        .order(ByteOrder.LITTLE_ENDIAN)
    val version = buffer.get().toInt() and 0xFF
    val type = buffer.get().toInt() and 0xFF
    val sequence = buffer.short.toInt() and 0xFFFF
    val payloadLength = buffer.get().toInt() and 0xFF

    if (version != 1 || type != 1 || payloadLength != 5) {
        return null
    }
    val weightMg = buffer.int
    val stableFlag = buffer.get().toInt() and 0xFF
    if (stableFlag !in 0..1 || weightMg < 0) return null
    // Phần 2-byte CRC ở cuối đã được xác minh ở validator.

    return WeightMeasurement(
        sequence = sequence,
        milligrams = weightMg,
        stable = stableFlag == 1
    )
}
```

Ví dụ tách checksum validator vì bài không giả định thuật toán CRC cụ thể. Trong sản phẩm thật, cần **verify checksum trước parser, kiểm payload length, endianness, overflow, range và firmware version**, rồi mới diễn giải thành số cân; sample sequence cần kết hợp **device session/epoch**, không dùng riêng một số 16-bit làm ID toàn cục vì nó sẽ quay vòng.

Nếu firmware có `deviceTimestamp`, parser phải điều chỉnh layout và checksum theo spec — **không** gửi frame 16-byte vào parser đang cố định 12 byte rồi âm thầm bỏ trường. Trường thời gian của thiết bị có thể lệch đồng hồ; lưu cả thời gian nhận tại điện thoại và độ chính xác nguồn.

### 12.3. MTU không phải kích thước message nghiệp vụ

BLE ATT trao đổi dữ liệu theo giới hạn MTU và khả năng của stack/thiết bị; với **notification thông thường**, một giá trị đơn giản thường bị giới hạn bởi **ATT_MTU trừ header ATT (thường 3 byte)**, nhưng chi tiết thay đổi theo loại operation/long attribute/EATT và các hỗ trợ của chipset.

Không giả định:

- MTU luôn bằng 23 hay luôn tăng thành 517.
- App có quyền quyết định chính xác MTU từ cả hai phía.
- Một thông điệp nghiệp vụ dài 1.000 byte luôn được delivered như một notification.
- Khi đã gọi Android `requestMtu(...)`, thiết bị chắc chắn chấp nhận kích thước bạn yêu cầu.

Ở iOS, khi viết GATT, có thể kiểm `CBPeripheral.maximumWriteValueLength(for:)` theo loại `.withResponse`/`.withoutResponse`, và tuân các callback flow control. Trên Android, kiểm kết quả thương lượng MTU và capacity thực tế của API. **Phân mảnh ở tầng ứng dụng nếu protocol cần**, không hardcode một packet size chung cho mọi thiết bị.

### 12.4. Khi thông điệp dài hơn một gói

Một protocol có thể dùng:

```text
Chunk:
  sessionId
  messageId
  totalChunks
  chunkIndex
  payloadBytes
  checksum

Collector:
  verify session, message ID and expected chunk count
  buffer chunks under byte/time limits
  reject duplicates with conflicting content
  assemble only when all chunks valid
  expire incomplete messages with explicit recovery
```

Đặt giới hạn **message size, số chunks, timeout và số phiên đang mở** để tránh cảm biến lỗi hoặc thiết bị không tin cậy làm app giữ RAM vô hạn. Nếu giao thức chỉ cần số cân nhỏ, đừng xây hệ thống phân mảnh phức tạp khi **một notification có đủ thông tin**.

### 12.5. Một command GATT thành công chưa chắc nghiệp vụ hoàn thành

Ví dụ app gửi lệnh `CALIBRATE`. Callback write-with-response có thể chỉ báo **đã ghi bytes vào characteristic**, không chứng minh cân đã hoàn tất hiệu chuẩn. Protocol cần trả **application command result** với `commandId`, trạng thái và kiểm tra an toàn; với thao tác không thể làm lại tùy ý, đừng tự retry sau timeout mà không biết kết quả.

Tương tự, gửi lệnh **IN TEM** vào printer không đồng nghĩa tem đã được in và nhân viên nhận được. Với nghiệp vụ có side effects, cân nhắc operation IDs, query status và UX xác nhận.

## 13. Pairing, mã hóa, xác thực và quyền truy cập thiết bị

### 13.1. Bảo mật link khác xác thực thiết bị ở tầng ứng dụng

Bluetooth có những cơ chế security ở mức link/pairing/bonding. Nhưng tình huống thực:

> Nhân viên đứng giữa ba cân giống nhau trong kho, app thấy tên `"Warehouse Scale"` và kết nối thành công.

Link hoạt động không chứng minh đúng **cân thuộc kho đã được giao**. Kể cả khi OS báo bonded, ứng dụng vẫn cần kiểm:

- Cân có phải model/firmware nằm trong danh sách được hỗ trợ?
- Device ID có gắn với kho/tenant đúng không?
- Device có được quản trị viên cấp phép không?
- Có cơ chế chống giả mạo identity/advertisement không?
- Có giới hạn lệnh nhạy cảm như hiệu chuẩn, xóa lịch sử, cập nhật firmware không?

### 13.2. Pairing modes không có cùng mức chống MITM

Tùy đời Bluetooth và khả năng I/O của thiết bị, pairing có thể dùng những phương pháp như nhập passkey, numeric comparison hoặc **Just Works**. Không phải phương thức nào cũng có bảo đảm **chống man-in-the-middle (MITM)** giống nhau. BLE Secure Connections và encryption giúp theo phạm vi của chuẩn/chế độ đang sử dụng, nhưng **không biến một cảm biến không có khả năng xác thực danh tính thành nguồn dữ liệu tin cậy tuyệt đối**.

Với số đo dùng trong giao dịch có giá trị, cân nhắc:

1. Chọn phụ kiện có **hardware identity/serial/certificate** được nhà sản xuất công bố và xác minh được.
2. Thực hiện **challenge–response với nonce** ở tầng ứng dụng nếu thiết bị hỗ trợ để tránh giả mạo một chuỗi serial trong advertisement.
3. Kiểm protocol version, quyền lệnh, firmware và tình trạng thiết bị.
4. Ghi audit **device ID đã xác thực + người thao tác + thời gian + trạng thái số đo**.
5. Không gửi các secret/authenticator của thiết bị trong log hoặc analytics.

**Không tự thiết kế thuật toán mã hóa mới.** Nếu thiết bị yêu cầu app-level encryption/signatures, dùng protocol có thiết kế/đánh giá bảo mật phù hợp và thư viện cryptography được hỗ trợ.

### 13.3. Vì sao PIN cố định hoặc tên thiết bị không đủ?

Một tên như `"SCALE-01"` có thể bị thiết bị khác quảng bá. Một PIN cố định in trên thùng có thể dùng chung nhiều thiết bị hoặc bị lộ. Một MAC address có thể bị randomize hoặc giả mạo. Bởi vậy, khi kết nối một thiết bị **lần đầu** có thể cần sự xác nhận vật lý:

- Nhân viên đọc **mã trên nhãn/QR** để buộc candidate tới đúng thiết bị.
- Thiết bị hiển thị mã xác nhận hoặc nhấp nháy theo lệnh thử.
- Hệ thống quản lý thiết bị cấp chứng thư/claim token một lần, có ràng buộc tài khoản.
- Sau đó app lưu **binding được xác minh**, không lưu chỉ display name.

Việc chọn phương án phụ thuộc mức độ rủi ro của sản phẩm. Với nhiệt kế phòng thông thường, chỉ cần user xác nhận tên/serial có thể đủ; với cân dùng để quyết toán hàng hóa, cần bảo đảm mạnh hơn.

### 13.4. Không tự bypass ghép cặp OS

Khi một characteristic yêu cầu encryption/authentication, OS có thể đưa ra cơ chế pairing và API trả lỗi nếu chưa đủ security. Không cố truy cập bằng một characteristic khác không được bảo vệ để bỏ qua policy. Nếu user hủy pairing, chuyển state `AUTH_REQUIRED`, có hướng dẫn rõ ràng và phương án quay về nhập số thủ công.

Trên Android, `BluetoothDevice.createBond()` và callbacks bond state có vai trò nhất định tùy thiết bị/profile/API, nhưng **bonding không đồng nghĩa GATT đã connected/authorized**. Trên iOS, Core Bluetooth không cung cấp một API pairing GUI tùy ý tương đương mọi thủ thuật Android: việc truy cập protected characteristics được xử lý theo cơ chế hệ thống và hành vi phụ kiện.

### 13.5. Bảo vệ lệnh ghi hơn lệnh đọc

Thiết bị có thể có các characteristic:

```text
MEASUREMENT: Read / Notify
DEVICE_INFO: Read
TARE: Write
CALIBRATION: Write
FACTORY_RESET: Write
FIRMWARE_UPDATE: Write
```

Không expose `FACTORY_RESET` hay `CALIBRATION` qua một nút debug không có xác thực/role. Có thể yêu cầu xác nhận người dùng, kiểm role, lệnh signed/authorization token theo firmware, audit và chặn retry vô hạn. **Một lệnh điều khiển thiết bị có side effect không an toàn** để gửi lại mù quáng sau timeout.

## 14. Vòng đời app và kết nối Bluetooth khi chạy nền

### 14.1. Một BLE connection đang sống không bảo đảm app được thực thi mãi

Đừng gộp các khái niệm:

1. Radio Bluetooth đang bật.
2. Device đã connect ở tầng link.
3. App còn được hệ điều hành lên lịch chạy và nhận callback.
4. Process của app còn tồn tại.
5. User vẫn đang trong phiên nghiệp vụ cho phép thu dữ liệu.
6. Backend vẫn cho phép đồng bộ số đo thuộc đúng tài khoản.

Hệ điều hành có thể trì hoãn scan/callback, dừng service hoặc kill process; device cũng có thể hết pin/đi ra khỏi phạm vi. App phải coi kết nối là **tài nguyên dễ mất**, không là “socket luôn sống”.

### 14.2. Android: giới hạn nền và connected-device foreground service

Nếu user bật một phiên kết nối phụ kiện có công việc **rõ ràng và tiếp diễn** khi không mở UI, Android có **foreground service type `connectedDevice`** theo điều kiện OS/target. Với target SDK hiện đại, cấu hình có thể cần:

```xml
<uses-permission
    android:name="android.permission.FOREGROUND_SERVICE" />
<uses-permission
    android:name="android.permission.FOREGROUND_SERVICE_CONNECTED_DEVICE" />

<application>
    <service
        android:name=".ActiveDeviceSessionService"
        android:exported="false"
        android:foregroundServiceType="connectedDevice" />
</application>
```

**Đây chỉ là phần khai báo service**; không có nghĩa mọi ứng dụng nên bật FGS. Cần kiểm **runtime Bluetooth permissions/loại prerequisite cho connectedDevice**, cách khởi động FGS khi app đang foreground, notification/notification channel, các **hạn chế khởi động FGS từ background**, policy Google Play và OS/target thực tế. Những permission trong manifest không tự làm app được phép khởi động FGS ở bất cứ trạng thái nào.

Với kết nối dài, cân nhắc **Companion Device Manager** và các API dành cho phụ kiện đi kèm khi ứng dụng thật sự phù hợp, thay vì quét toàn dải BLE liên tục. Association/companion presence có lifecycle riêng và không thay ràng buộc GATT, quyền user hay identity verification.

### 14.3. Android WorkManager không phải stream BLE realtime

`WorkManager` phù hợp với công việc bền có thể trì hoãn như **upload những mẫu cân đã lưu vào DB**, không phải cơ chế đảm bảo thiết bị tiếp tục phát và app nhận BLE notification mỗi 100 ms khi màn hình khóa.

Một kiến trúc có thể là:

```text
User opens weighing screen (foreground):
  scan -> select -> connect -> collect measurements
  persist verified measurements + offline outbox

User closes screen:
  stop scan/disconnect unless active device session is explicit

Later:
  WorkManager uploads stored measurements
  worker does NOT start arbitrary hidden BLE scan
```

Nếu nghiệp vụ bắt buộc nhận dữ liệu suốt ca khi người dùng không mở app, cần một thiết kế **explicit active session, foreground service policy, pin và fallback buffer trên thiết bị**, không gọi WorkManager liên tục để giả realtime.

### 14.4. iOS: Background Modes bluetooth-central và restoration

Core Bluetooth có các cơ chế dành cho ứng dụng cần làm việc với BLE khi không hoạt động ở foreground, gồm **Background Modes** phù hợp. Với central app có lý do chính đáng, có thể khai báo:

```xml
<key>UIBackgroundModes</key>
<array>
    <string>bluetooth-central</string>
</array>
```

Với app làm peripheral, `bluetooth-peripheral` có ý nghĩa riêng; **đừng khai cả hai nếu chỉ đóng một vai trò**. Các chế độ này có thể cho một số sự kiện Core Bluetooth được xử lý khi app background, nhưng **scan interval, duplicate discovery, quảng bá và khả năng khởi động lại tiến trình chịu giới hạn OS**. Không xem background mode là bảo đảm kết nối/gửi event liên tục.

Core Bluetooth hỗ trợ **state preservation/restoration** trong những trường hợp OS quyết định. Khi dùng, app có thể cấu hình restoration identifier lúc tạo `CBCentralManager`, rồi triển khai callback phục hồi state thích hợp, ví dụ `centralManager(_:willRestoreState:)`. Điều kiện:

- Manager được tạo với **restoration identifier ổn định đúng scope**.
- App giữ owner/logic xử lý các peripherals và subscriptions được phục hồi.
- UI không cần tự dựng lại cùng một connection từ một UUID đoán mò.
- Đọc lại permission và account/business session trước khi **dùng** dữ liệu/khởi động công việc mới.
- Thử trên máy thật với đúng lifecycle: OS termination, user force quit, Bluetooth off/on, device disconnect; **không hứa mọi tình huống đều restore**.

**Quan trọng:** không thể dựa vào một callback cuối cùng để ghi bản nháp: dữ liệu đo đã được chấp nhận phải persist **khi nhận/validate hoặc tại hành động xác nhận**, không chờ app đi background.

### 14.5. Quét nền khác quét khi người dùng chủ động tìm

Một màn hình **“Tìm cân”** nên scan giới hạn trong foreground để nhận kết quả nhanh và tiết kiệm pin. Một chức năng **“Nhắc khi đến gần cân được chỉ định”** có thể yêu cầu cơ chế background discovery riêng, với:

- Kết quả scan ít hơn/đến muộn.
- Filter theo service/thiết bị đúng và restrictions OS.
- Không suy ra khoảng cách chính xác từ RSSI.
- Chính sách riêng tư nếu dùng thiết bị đã biết để suy ra vị trí/vùng làm việc.

Nếu muốn phát hiện chính xác “đang gần máy nào” trong kho, một camera QR/check-in chủ động có thể **đáng tin hơn quét BLE nền** tùy bài toán.

## 15. Tối ưu pin, tần suất scan và tài nguyên radio

### 15.1. Pin là một yêu cầu sản phẩm

BLE thường tiết kiệm năng lượng hơn nhiều cách trao đổi Classic cho cảm biến nhỏ, nhưng **không có nghĩa mọi cách dùng BLE đều ít hao pin**. Quét BLE `LOW_LATENCY` liên tục, nhiều connection cùng lúc, đọc characteristic hàng chục lần mỗi giây và lưu/đẩy mọi mẫu lên server có thể tiêu tốn pin đáng kể.

Định nghĩa:

- **Scan window:** chỉ mở khi người dùng chọn thiết bị; đặt timeout/stop.
- **Sampling/notification policy:** subscribe khi cần, dừng khi view/tác vụ kết thúc.
- **Data quality:** chỉ lưu số đo ổn định khi nghiệp vụ cần stable readings.
- **Batching:** nếu cho phép, lưu nhiều mẫu rồi upload theo batch thay vì một HTTP request/mẫu.
- **Connection ownership:** đóng GATT/socket đúng lifecycle, không giữ nhiều handles rơi rớt.
- **Device-side buffering:** phụ kiện có bộ nhớ giúp tránh yêu cầu app chạy suốt nền.

### 15.2. Không tự điều khiển mọi connection parameter

Connection interval, supervision timeout, PHY và MTU phụ thuộc BLE stack và peripheral/central capabilities. Android có các API/hint như `requestConnectionPriority`, nhưng là **yêu cầu/hint**, không bảo đảm hệ thống áp đúng giá trị. iOS/Core Bluetooth quản nhiều parameter và không cung cấp quyền tùy chỉnh mọi thông số radio. Đội firmware và đội mobile phải thử **cùng một bộ thiết bị thật**.

### 15.3. RSSI không phải thước đo khoảng cách chính xác

RSSI chịu ảnh hưởng của:

- Hướng giữ điện thoại/cân và môi trường kim loại trong kho.
- Vách ngăn, người đứng, vật cản, phản xạ sóng.
- Công suất quảng bá của phụ kiện, chipset và antenna.
- Điều kiện Bluetooth radio và công việc của OS.

Có thể dùng RSSI **gợi ý sắp xếp candidate tương đối**, nhưng không dùng một ngưỡng kiểu `-60 dBm` để tuyên bố “nhân viên chắc chắn đứng trong vòng 2 mét” nếu chưa có hệ thống hiệu chuẩn/giải pháp định vị phù hợp.

### 15.4. Vòng đời có ranh giới rõ

| Hoạt động | Khi bắt đầu | Khi kết thúc |
| --- | --- | --- |
| Quét tìm thiết bị | User mở dialog chọn cân. | Đã chọn, timeout, permission revoked, rời dialog. |
| Kết nối để đọc cân | User xác nhận candidate/binding. | User xong phiếu, thiết bị mất, app policy ngắt. |
| Phiên thu dữ liệu có chủ đích | User bấm Bắt đầu ca. | User dừng, hết ca, quyền/OS không còn hợp lệ. |
| Upload dữ liệu đã lưu | Outbox có pending operations và OS cho phép. | Server ACK hoặc chuyển retry/needs-action. |
| Firmware update | User/administrator chủ động xác nhận điều kiện. | Verify version/rollback/recovery, không tự reset vô kiểm soát. |

Quy tắc cuối là **đừng gắn một connection vô hạn vào một màn hình chỉ dùng một lần**. Ngược lại, nếu người dùng cần theo dõi nhiều giờ, connection phải được owner quản lý tường minh, có thông báo và cơ chế phục hồi.

## 16. Mất kết nối, số đo trùng và lưu ngoại tuyến

### 16.1. BLE notification không phải một lần lưu nghiệp vụ

Một cân có thể gửi:

```text
Seq 101: 12.50 kg, stable=true
Seq 101: 12.50 kg, stable=true   (replay after reconnect)
Seq 102: 12.50 kg, stable=true   (new measurement, same value)
Seq 103: 12.60 kg, stable=false
Seq 104: 12.55 kg, stable=true
```

Không dùng **giá trị khối lượng giống nhau** để dedup: hai lần cân khác nhau có thể cùng 12.50 kg. Nếu firmware cung cấp sequence, kết hợp **device identity + device session/epoch + sequence** và kiểm wraparound/reset. Nếu firmware không cung cấp sequence đáng tin, app cần chính sách **user-confirmed measurement event ID** hoặc snapshot được gắn vào phiên cân; không thể hứa dedup tuyệt đối trên một stream chỉ gồm bytes khối lượng.

### 16.2. Chốt số đo vào phiếu

Trong app kiểm kê, có thể chia:

1. **Telemetry tạm:** tất cả mẫu để hiển thị giá trị đang dao động, giữ trong memory/short buffer có giới hạn.
2. **Candidate stable value:** mẫu ổn định và còn mới theo policy, có device identity/accuracy/status.
3. **User-confirmed measurement:** khi nhân viên bấm “Ghi số đo” hoặc thiết bị phát confirmed event theo protocol, tạo **business measurement ID**.
4. **Persisted record:** lưu measurement + phiếu + outbox atomically theo local DB policy.
5. **Server-acknowledged record:** chỉ sau backend ACK và idempotency/validation mới hiển thị đã đồng bộ.

**Không tự coi notification cuối cùng là một phiếu đã gửi server.** Điều này ngăn mất dữ liệu khi app đóng và ngăn tạo nhiều giao dịch chỉ vì cân gửi cùng số nhiều lần.

### 16.3. Bản ghi có provenance

Một measurement được chấp nhận có thể gồm:

```json
{
  "measurementId": "MEAS-001",
  "appDeviceId": "SCALE-77",
  "sessionId": "SHIFT-24",
  "firmwareProtocolVersion": 1,
  "deviceSequence": 104,
  "quantityMilligrams": 12550000,
  "unit": "mg",
  "stable": true,
  "capturedAtUtc": "2026-01-01T08:00:00Z",
  "phoneReceivedAtUtc": "2026-01-01T08:00:01Z",
  "tenantId": "WAREHOUSE-A",
  "syncState": "PENDING"
}
```

Tất cả ID, timestamp và số đo là **minh họa**. `quantityMilligrams` được dùng nhất quán với ví dụ parse: 12.55 kg bằng **12,550,000 mg**. Không lẫn mg, g và kg. Nếu số đo thật có dấu hoặc phạm vi quá Int32, cần thiết kế `Int64/Decimal` và validation theo đặc tả/độ phân giải thiết bị.

### 16.4. Outbox cho số đo đã được xác nhận

```mermaid
flowchart TD
    BLE["BLE packets/Classic bytes/HID input"] --> P["Protocol parser + integrity checks"]
    P --> C["Candidate measurement + device identity"]
    C --> U{"User confirms / device protocol confirms?"}
    U -->|Không| UI["Update UI only; bounded buffer"]
    U -->|Có| TX["Local transaction: measurement + receipt + outbox"]
    TX --> SAVED["UI: Đã lưu trên thiết bị"]
    TX --> WORK["Background sync from database"]
    WORK --> API["Backend: auth + idempotency + validation"]
    API --> ACK["Persist ACK or conflict in DB"]
```

**Upload worker không cần mở lại Bluetooth** để gửi một measurement đã được persist. Nếu mất mạng trong kho, outbox vẫn giữ measurementId/operationId và retry sau; nếu mất Bluetooth, app vẫn có thể xem phiếu đã lưu nhưng không tự bịa thêm số đo.

### 16.5. Thiết bị có buffer khi app ngắt kết nối

Một thiết kế tốt cho theo dõi nền không chắc chắn là thiết bị tự ghi lịch sử:

```text
Device:
  store sequence 200..250 while phone disconnected

Phone reconnects:
  read last acknowledged sequence for this device/session
  request/retrieve missed records via documented device API
  verify per-record sequence, CRC and timestamps
  insert missing records with local uniqueness constraints
  then upload with durable outbox and server idempotency
```

Tính năng này **chỉ khả thi nếu firmware hỗ trợ lịch sử/sync protocol**. Nếu thiết bị chỉ phát notify và **không giữ dữ liệu**, những mẫu xảy ra khi app không kết nối có thể mất; cần thông báo khoảng thiếu trong UI, không hứa khôi phục dữ liệu mà thiết bị chưa từng lưu.

### 16.6. Quy trình reconnect bảo thủ

1. Khi link mất, đánh dấu **DISCONNECTED/RETRY_WAIT**; giữ measurement đã persist.
2. Nếu OS/permission/account không hợp lệ, dừng retry và chờ người dùng hoặc điều kiện phục hồi.
3. Nếu user còn trong phiên có chủ đích, có thể retry **thiết bị đã bind/xác thực** với backoff+jitter và giới hạn số lần, không scan/connect thiết bị lạ chỉ vì cùng tên.
4. Sau reconnect, khám phá/verify GATT version và subscribe lại; **không giả định notifications cũ còn đăng ký**.
5. Nếu có device history, đối soát sequence đã nhận; nếu không, ghi nhận gap.
6. Nếu user bấm Dừng, ngừng mọi reconnect attempt và close handles.

Không giữ hàng chục cuộc reconnect đồng thời do nhiều scenes cùng phát hiện mất link; một **connection/session owner** nên quản một physical device, còn views chỉ quan sát state.

## 17. Kiến trúc ứng dụng: tách transport, protocol và nghiệp vụ

### 17.1. Không để ViewModel biết mọi Bluetooth API

Một phản mẫu:

```text
InventoryViewModel:
  checks BLUETOOTH_CONNECT
  starts BLE scan
  connects GATT
  parses little-endian bytes
  stores Room records
  uploads to backend
  knows printer ESC/POS commands
```

Kiến trúc này khó thay model thiết bị, không thể test parser không cần radio và rất dễ gây rò GATT connection khi màn hình bị dựng lại. Nên tách:

```mermaid
flowchart TB
    UI["Android Compose / iOS SwiftUI or UIKit"] --> UC["Inventory Use Cases"]
    UC --> DEV["Device Session Coordinator"]
    DEV --> BLE["BLE Central Adapter<br/>Android / CoreBluetooth"]
    DEV --> RFC["Classic RFCOMM Adapter<br/>Android supported models"]
    DEV --> HID["HID Input Adapter / OS text events"]
    DEV --> PROTO["Vendor Protocol Parser + Validator"]
    PROTO --> DOMAIN["Measurement Domain Model"]
    DOMAIN --> DB["Repository / Local Database"]
    DB --> OUTBOX["Durable Outbox"]
    OUTBOX --> API["WorkManager / BGTask / REST API"]
    DEV --> POLICY["Permissions + Business Consent + Session"]
```

Trên iOS, nếu một máy in chỉ hỗ trợ Classic SPP mà không có API được hỗ trợ, adapter RFCOMM **không có implementation iOS** — không nên tạo một stub giả báo `connected=true`. Contract nên thể hiện `UnsupportedTransportOnThisPlatform`, và product/device procurement cần giải quyết.

### 17.2. Các lớp có trách nhiệm cụ thể

| Lớp | Chịu trách nhiệm | Không nên làm |
| --- | --- | --- |
| UI/Screen | Cho user chọn thiết bị, hiển thị trạng thái, xác nhận số đo/in tem. | Tự giữ socket toàn cục, parser bytes, retry server. |
| Permission/Capability Gateway | Kiểm OS grants, Bluetooth state, model support. | Mặc định đã có quyền chỉ vì manifest có khai báo. |
| Device Session Coordinator | Scan/selection/connect/reconnect/close và connection ownership. | Quyết định nghiệp vụ phiếu đã server ACK. |
| Transport Adapter | BLE GATT, Classic RFCOMM hoặc OS input/profile API. | Gán ý nghĩa cân kg khi chỉ nhận ByteArray. |
| Protocol Parser | Frame, endian, CRC, unit, firmware version, sequence. | Truy cập database và UI trực tiếp. |
| Domain Use Case | Chốt số đo, kiểm quyền kho, xử lý duplicate business event. | Giả định gói radio luôn là một transaction. |
| Repository/Outbox | Ghi bền, unique IDs, offline, migration, ACK. | Quét BLE từ background upload worker. |
| Sync Backend | Auth, validation, revision, idempotency. | Tin một device name/MAC chưa xác minh là proof of identity. |

### 17.3. Kotlin: domain API không lộ BluetoothGatt

```kotlin
data class DeviceIdentity(
    val appDeviceId: String,
    val protocolVersion: Int
)

sealed interface DeviceSessionState {
    object Idle : DeviceSessionState
    object Scanning : DeviceSessionState
    data class Connecting(val candidateLabel: String) :
        DeviceSessionState
    data class Ready(val identity: DeviceIdentity) :
        DeviceSessionState
    data class Unavailable(val reason: String) :
        DeviceSessionState
}

data class VerifiedSensorSample(
    val appDeviceId: String,
    val sessionId: String,
    val sequence: Long,
    val milligrams: Long,
    val stable: Boolean
)

interface WeightDeviceSession {
    val state: kotlinx.coroutines.flow.StateFlow<DeviceSessionState>
    val samples: kotlinx.coroutines.flow.Flow<VerifiedSensorSample>

    suspend fun beginDiscovery()
    suspend fun selectCandidate(candidateId: String)
    suspend fun disconnect()
}
```

`VerifiedSensorSample` chỉ được phát sau khi transport adapter **xác thực device binding và parser kiểm đúng version/integrity**. Giao diện này cho phép tạo fake `WeightDeviceSession` trong unit tests, không cần quét Bluetooth thật. Trong production cần bổ sung typed error/cancel/timeout/attempt identity; ở đây cố ý trình bày ranh giới.

### 17.4. Swift: dùng protocol và snapshot Sendable theo ranh giới concurrency

```swift
import Foundation

struct SensorSample: Sendable, Equatable {
    let deviceID: String
    let sessionID: String
    let sequence: UInt64
    let weightMilligrams: Int64
    let stable: Bool
}

enum DeviceConnectionState: Sendable, Equatable {
    case idle
    case scanning
    case connecting
    case ready(deviceID: String)
    case unavailable(reason: String)
}

protocol WeightSensorRepository: Sendable {
    func saveConfirmedSample(
        _ sample: SensorSample,
        measurementID: UUID
    ) async throws
}

protocol SensorPacketDecoder: Sendable {
    func decode(_ bytes: Data) throws -> SensorSample
}
```

`CoreBluetooth` delegate và `CBPeripheral` objects không nhất thiết là `Sendable` phù hợp để chuyển tùy ý giữa Swift actors. Thiết kế adapter giữ những objects đó **trong owner/queue cố định**, chuyển **Data snapshot/ID/immutable domain structs** qua biên. Không lạm dụng `@unchecked Sendable` chỉ để silencing compiler.

### 17.5. Flutter/React Native có giải quyết khác biệt Bluetooth không?

Flutter hay React Native có thể dùng plugin hoặc native bridge để truy cập Bluetooth. Tuy nhiên:

- **OS permissions, foreground services, CoreBluetooth restoration và iOS Classic constraints không biến mất** khi chọn cross-platform.
- Plugin có thể chỉ hỗ trợ BLE central mà không hỗ trợ Classic SPP, HID APIs hoặc một vendor-specific SDK.
- Cần xác minh **version plugin/SDK, background behavior, callback lifecycle, firmware compatibility** trên Android và iOS.
- Với protocol nhạy cảm hoặc cập nhật firmware, có thể cần native module riêng cho Android/iOS dù UI dùng chung.

**Chọn công nghệ đa nền tảng sau khi kiểm capability matrix của thiết bị**, không chọn trước rồi hứa kết nối mọi phụ kiện.

### 17.6. Ranh giới một connection/một owner

Để tránh hai màn hình cùng điều khiển một cân:

```text
DeviceSessionCoordinator:
  owner: one session per verified appDeviceId
  input: connect/cancel/read/subscribe commands
  serialized GATT/RFCOMM operations
  output: state + verified samples + errors

Scene A / Activity A:
  observes session, may request Connect or Confirm Sample

Scene B / Activity B:
  observes same device data, but doesn't steal ownership

Repository:
  persists domain measurements and account scope independently
```

Nếu sản phẩm cho phép nhiều điện thoại cùng kết nối một phụ kiện, cần kiểm **thiết bị có hỗ trợ nhiều central/client không**; nhiều BLE peripherals chỉ cho một kết nối đồng thời hoặc không bảo đảm coherent state khi có hai clients. App không nên tự retry giành quyền kết nối làm gián đoạn người khác.

## 18. Quyền riêng tư, bảo mật, nhật ký và UX chọn thiết bị

### 18.1. Danh sách quét có thể là dữ liệu nhạy cảm

Nearby Bluetooth devices, manufacturer data, stable IDs, signal strength và lịch sử kết nối có thể cho phép suy ra **địa điểm làm việc, thiết bị có mặt hoặc hoạt động của người dùng**. Vì vậy:

- Xin permission đúng mục đích và thời điểm.
- Không scan nền bí mật chỉ để làm phân tích hành vi.
- Không upload toàn bộ danh sách thiết bị lân cận lên server nếu app chỉ cần chọn một cân.
- Nếu có indoor location/beacon analytics, đánh giá permission/consent tương ứng thay vì khai sai `neverForLocation`.
- Hạn chế log device identifiers/advertisement bytes, đặc biệt với thiết bị y tế/cá nhân.

### 18.2. Trải nghiệm không yêu cầu mọi người hiểu GATT

Người dùng kiểm kê nên thấy:

```text
Kết nối cân
  ├─ "Tìm thiết bị"  [bắt đầu scan theo quyền]
  ├─ Cân Kho A — Đã xác minh — Pin 72% (nếu dữ liệu có thật)
  ├─ Cân Kho B — Chưa liên kết — Yêu cầu xác nhận
  └─ "Nhập số cân thủ công"

Trạng thái phiên:
  Đang tìm → Đang kết nối → Đang kiểm tra thiết bị
  → Sẵn sàng → Nhận số đo → Đã lưu trên thiết bị
```

Không hiện “Đã kết nối” ngay khi scan thấy advertisement. Không tự trộn cân gần đó vào phiếu nếu chưa có xác nhận thiết bị hoặc giao thức chứng minh identity. Nếu cảm biến bị ngắt, hiển thị dữ liệu cuối cùng kèm **“Đã nhận lúc…”**, không tiếp tục giả là realtime.

### 18.3. Permission bị từ chối phải có đường đi

| Trạng thái | Hành vi nên có |
| --- | --- |
| Bluetooth không hỗ trợ | Giải thích thiết bị hiện tại không phù hợp, cho nhập tay/thiết bị khác. |
| OS Bluetooth off | Mời user bật từ Settings/dialog hợp lệ, không tự bật im lặng. |
| BLUETOOTH_SCAN bị từ chối | Không scan; hiển thị lý do và cách cấp quyền nếu user chọn. |
| BLUETOOTH_CONNECT bị từ chối | Không connect/đọc; giữ dữ liệu đã lưu và có fallback. |
| iOS Core Bluetooth unauthorized | Giải thích nhu cầu, hướng dẫn Settings khi phù hợp, không spam. |
| Service UUID không khớp | Hiển thị model/firmware không hỗ trợ thay vì retry vô hạn. |
| Device đã bị ghép với điện thoại khác | Hiển thị trạng thái chưa khả dụng; quy trình pairing hợp pháp. |
| Connection timeout | Retry có giới hạn, không chuyển sang một cân khác chỉ vì cùng tên. |
| Dữ liệu parse sai/CRC lỗi | Không ghi giá trị lỗi vào phiếu; yêu cầu đo lại hoặc điều tra firmware. |
| User hủy | Stop scan/connect, close resources, giữ sample đã persist. |

### 18.4. Không khai thác Bluetooth của người khác không có sự cho phép

App chỉ kết nối các phụ kiện người dùng hoặc doanh nghiệp có quyền sử dụng. Không dùng scan/radio để đọc trái phép dữ liệu cá nhân của thiết bị lân cận, thử PIN hàng loạt hoặc khai thác GATT services không được công bố cho tính năng. Dù một characteristic có thể đọc được về mặt kỹ thuật, vẫn phải tôn trọng **mục đích thu thập, quyền sở hữu và chính sách bảo mật**.

### 18.5. Logs giúp chẩn đoán nhưng không tạo tracking

| Nên log có kiểm soát | Không nên log |
| --- | --- |
| Protocol version, kind lỗi, phase của state machine. | Raw audio, mã quét chứa dữ liệu cá nhân hoặc bytes không cần thiết. |
| Attempt ID, retry count, duration, GATT status code. | Token, QR bí mật, PIN ghép cặp, chứng thư/khóa riêng. |
| Service UUID đã được app hỗ trợ, firmware model/version. | Danh sách tất cả MAC/nearby devices khi không phục vụ debug cụ thể. |
| Sample ID hash/correlation ID theo privacy policy. | Vị trí chính xác suy ra từ beacon hoặc lịch sử di chuyển cá nhân không cần thiết. |

Nếu cần lấy packet mẫu để điều tra firmware, dùng **test device/test data**, giới hạn thời gian log và quyền truy cập. Không bật vô thời hạn raw HCI/GATT logs trên thiết bị của người dùng trong bản Release.

### 18.6. Thiết bị nhạy cảm hơn có yêu cầu khác

Bluetooth tích hợp **thiết bị y tế**, khóa cửa hoặc thiết bị điều khiển an toàn có thể chịu tiêu chuẩn, chứng nhận và threat model đặc thù. Không dùng parser minh họa cho cân để suy ra mức đảm bảo đo lường/clinical accuracy hoặc an toàn điều khiển. Những sản phẩm đó cần review an toàn, security và regulatory chuyên biệt ngoài phạm vi bài.

## 19. Kiểm thử Bluetooth theo thiết bị, phiên bản OS và lỗi kết nối

### 19.1. Ba tầng kiểm thử phải tách

| Tầng | Mục tiêu | Có cần thiết bị Bluetooth thật? |
| --- | --- | --- |
| **Domain/protocol unit test** | Parse frame, CRC, endian, unit conversion, duplicate sequence, operation ID, retry policy. | Không; dùng fixtures/fake bytes. |
| **Adapter/integration test** | Scan filters, callbacks, GATT service discovery/CCCD, RFCOMM socket, app lifecycle. | Nên có mock gateway và test trên hardware để kiểm thực thi. |
| **Device E2E** | Radio interference, pair/bond, permission, firmware, Android/iOS background, battery, multi-device. | **Có**; cần model và firmware thật. |

**Simulator/emulator không đủ** để chứng minh mọi kết nối BLE/Classic hoạt động giống điện thoại và phụ kiện sản xuất. Cần một bảng các firmware/OS đã thử và chỉ công bố hỗ trợ cho tập được chứng minh.

### 19.2. Test parser bằng dữ liệu không phụ thuộc Bluetooth

Ví dụ Kotlin cho parser ở mục 12. Ở đây `crcVerified=true` là **giả lập kết quả checksum validator**, không đại diện cho phép kiểm CRC thật:

```kotlin
import java.nio.ByteBuffer
import java.nio.ByteOrder
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test

class WeightParserTest {
    private fun frame(
        sequence: Int,
        milligrams: Int,
        stable: Boolean
    ): ByteArray {
        val buffer = ByteBuffer.allocate(12)
            .order(ByteOrder.LITTLE_ENDIAN)
        buffer.put(1)                        // Protocol version.
        buffer.put(1)                        // Measurement type.
        buffer.putShort(sequence.toShort())
        buffer.put(5)                        // Payload length.
        buffer.putInt(milligrams)
        buffer.put(if (stable) 1.toByte() else 0.toByte())
        buffer.putShort(0)                   // Dummy CRC test bytes.
        return buffer.array()
    }

    @Test
    fun parsesLittleEndianVerifiedSample() {
        val sample = parseVerifiedMeasurementFrame(
            frame(104, 12_550_000, true),
            crcVerified = true
        )
        assertEquals(104, sample?.sequence)
        assertEquals(12_550_000, sample?.milligrams)
        assertEquals(true, sample?.stable)
    }

    @Test
    fun refusesTruncatedOrUnverifiedPayload() {
        assertNull(
            parseVerifiedMeasurementFrame(
                ByteArray(4), crcVerified = true
            )
        )
        assertNull(
            parseVerifiedMeasurementFrame(
                frame(1, 1000, true), crcVerified = false
            )
        )
    }
}
```

Đây là test **đúng các giả định parser**: bytes CRC giả chỉ hợp lệ bởi fake validator. Production phải có test checksum thật với **known-good/known-bad vectors từ firmware**, test endian, values ở ranh giới, malformed length, protocol version tương lai và firmware lỗi. Nếu số đo có sign/decimal, cần test độ chính xác và unit conversion bằng ví dụ thực.

### 19.3. Ma trận kiểm thử nền tảng và thiết bị

| ID | Tình huống | Kết quả mong đợi | Tầng |
| --- | --- | --- | --- |
| BT-01 | Thiết bị Android/iOS không hỗ trợ BLE. | App báo không hỗ trợ, không crash, fallback. | Capability/device. |
| BT-02 | Bluetooth radio tắt khi user mở màn hình cân. | UI mời bật hợp lệ, không tự scan liên tục. | OS/device. |
| BT-03 | Android 12+ chưa cấp BLUETOOTH_SCAN. | Không scan; có runtime permission/fallback. | Permission. |
| BT-04 | Android 12+ chỉ cấp SCAN, không CONNECT. | Tìm candidate nhưng không tự connect trái quyền. | Permission. |
| BT-05 | Android 6–11 thiếu quyền vị trí cho scan khi cần. | Luồng giải thích/xin quyền theo OS, không silently fail. | Permission. |
| BT-06 | Android neverForLocation được khai đúng. | Scan đúng use case; kiểm beacon filtering và không suy location. | Privacy. |
| BT-07 | Device không quảng bá service UUID trong advertisement. | App theo spec hãng/alternative filter, không kết luận sai. | Scan/device. |
| BT-08 | Hai cân trùng tên trong cùng kho. | User chọn đúng device; xác thực identity trước dùng. | Security/UI. |
| BT-09 | RSSI dao động lớn khi gần kim loại. | Không khẳng định khoảng cách chính xác. | Device/performance. |
| BT-10 | Quét liên tục 5 phút không có user action. | Scan timeout/stop theo policy, không hao pin vô hạn. | Lifecycle. |
| BT-11 | User đóng dialog trong lúc scan callback đang tới. | Dừng scan, không cập nhật màn hình bị hủy. | Lifecycle/race. |
| BT-12 | GATT connect thất bại hoặc peripheral mất sóng. | Handle closed/retry bounded, không báo READY giả. | GATT/device. |
| BT-13 | GATT connected nhưng service UUID không khớp. | UnsupportedProtocol, không parse bytes. | Protocol. |
| BT-14 | Có service nhưng characteristic properties không phù hợp. | Không subscribe/read/write sai property. | GATT. |
| BT-15 | Ghi CCCD thất bại/timeout. | Không đánh dấu READY, cleanup/recovery. | GATT. |
| BT-16 | BLE notify thành công rồi GATT disconnect. | State chuyển đúng, data đã lưu không mất. | Lifecycle. |
| BT-17 | Android API 33+ characteristic callback nhận value riêng. | Parser nhận đúng bytes, không dùng mutable stale value. | Compatibility. |
| BT-18 | Payload CRC lỗi, thiếu length hoặc sai endian. | Reject, không ghi số đo sai vào phiếu. | Parser/unit. |
| BT-19 | MTU thấp hơn dự kiến, message nhiều chunks. | Phân mảnh/assembly có giới hạn, không crash. | Protocol. |
| BT-20 | Hai notification cùng sequence sau reconnect. | Dedup theo device/session/sequence, không tạo duplicate record. | Domain. |
| BT-21 | Hai lần cân khác nhau có cùng số kg. | Không dedup chỉ vì value giống nhau. | Domain. |
| BT-22 | Sequence 16-bit wrap/reset sau reboot cân. | Nhận diện epoch/session, không bỏ nhầm mẫu mới. | Domain. |
| BT-23 | Cân gửi unstable sample khi user bấm xác nhận. | Không ghi stable giả, UX yêu cầu đo lại. | Domain/UI. |
| BT-24 | Android Classic printer thực sự có RFCOMM/SPP. | Connect/write qua I/O, xử lý timeout/socket close. | Classic/device. |
| BT-25 | Bluetooth Classic headset không có SPP. | App dùng OS audio route, không thử mở RFCOMM giả. | Profile. |
| BT-26 | Barcode scanner dùng HID keyboard mode. | Text nhập vào field đúng, xác thực format/terminator. | HID/UI. |
| BT-27 | iOS gặp máy in chỉ hỗ trợ Classic SPP, không SDK iOS. | Ghi rõ unsupported, không hứa dùng CoreBluetooth. | Compatibility. |
| BT-28 | iOS Core Bluetooth unauthorized. | Không scan; có hướng dẫn user Settings/fallback. | iOS/privacy. |
| BT-29 | iOS poweredOff rồi poweredOn khi app đang tìm thiết bị. | State cập nhật, chỉ resume nếu user còn yêu cầu. | iOS/lifecycle. |
| BT-30 | iOS peripheral disconnect callback đến sau khi user đã chọn cân khác. | Callback cũ không xóa session mới. | Race. |
| BT-31 | iOS Background Modes không được khai cho use case nền. | Không hứa cập nhật khi suspend; test cấu hình. | iOS/release. |
| BT-32 | iOS Core Bluetooth restoration được cấp hoặc không. | Khôi phục có guard hoặc fallback an toàn, không mất DB. | iOS/device. |
| BT-33 | Android connectedDevice FGS bị OS từ chối start. | Xử lý lỗi, không lách restrictions, UI trung thực. | Android/background. |
| BT-34 | WorkManager upload đã persist khi Bluetooth off. | Upload không cần kết nối lại cân/SCAN permission. | Offline/sync. |
| BT-35 | Cân tự lưu 50 mẫu trong lúc app disconnect. | Reconcile history theo spec, dedup và ghi nhận gaps. | Firmware/integration. |
| BT-36 | Cân **không** hỗ trợ history khi app nền. | App báo thiếu dữ liệu, không giả khôi phục được. | Product/UX. |
| BT-37 | User logout tài khoản A, login B, callback BLE tới muộn. | Không ghi sample A sang phiếu B. | Security. |
| BT-38 | Backend ACK mất sau commit measurement. | Retry cùng operation ID, không gửi trùng giao dịch. | Backend/offline. |
| BT-39 | Firmware cập nhật làm đổi service/protocol version. | Detect unsupported/migrate adapter có test, không parse sai. | Upgrade. |
| BT-40 | Hai scenes/activities cùng muốn kết nối một cân. | Một session owner, không tranh chấp/disconnect chéo. | Architecture. |
| BT-41 | Cân có protected characteristic, app chưa pair. | Xử lý pairing/auth state, không bỏ qua security. | Security. |
| BT-42 | Hệ thống thu hồi permission giữa GATT callback và write. | Không crash, stop/cleanup và UX rõ. | Permission/lifecycle. |
| BT-43 | Pin thấp/scan low latency kéo dài. | Đo pin, giới hạn scan/notification, không tiết hao vô lý. | Device/performance. |
| BT-44 | Release build với device/firmware được công bố. | Tính năng hỗ trợ trên cả Android/iOS như ma trận cam kết. | Release E2E. |

### 19.4. Checklist thiết bị để phục vụ test lab

Mỗi dòng test trên hardware nên ghi:

```text
Device model + serial alias (redacted if necessary)
Hardware revision, firmware version, supported profile
Android model/API level/target SDK or iOS model/version
BLE service/characteristic UUIDs or Classic service UUID
Pairing/bonding status and connection ownership
Test environment: distance/interference/battery/network
Expected vs observed scan/connect/notify/parse/reconnect
Power usage, operation latency, missing samples/retry outcome
```

Không chỉ ghi “Android test PASS” — một máy Android ở API 30 với một firmware có thể qua, nhưng Android 14/firmware mới lại từ chối permission hoặc thay characteristic schema. **Khả năng được hỗ trợ là bộ ba OS × model × firmware**, cùng cấu hình SDK/target và use case.

### 19.5. Các phép đo thực tế

| Chỉ số | Cách đánh giá | Vì sao quan trọng |
| --- | --- | --- |
| Time to discover | Từ user bấm Tìm đến thấy candidate đúng. | UX và khả năng phát hiện phụ kiện. |
| Time to ready | Từ user chọn đến GATT subscribe/serial ready. | Không báo connected quá sớm. |
| First valid sample latency | Từ READY đến số đo hợp lệ đầu tiên. | Tránh trạng thái đợi vô hạn. |
| Packet validity rate | Tỷ lệ frame parse/CRC/protocol đạt. | Tìm firmware mismatch/radio corruption. |
| Missing/duplicate sample rate | So với sequence/history thực của thiết bị. | Độ tin cậy dữ liệu offline. |
| Reconnect success/P95 | Sau mất sóng, có trở lại đúng cân không? | Hữu ích trong kho nhiều thiết bị. |
| Battery impact | So với màn hình không quét hoặc thiết bị nhàn rỗi. | Không tiêu pin quá mức trong ca. |
| User recovery rate | Sau deny/pair fail, user có quay về nhập tay được không? | Tính khả dụng và privacy. |
| Cross-platform compatibility | Android/iOS cùng mẫu firmware/hardware. | Chứng minh kế hoạch phát hành đa nền tảng. |

Chỉ số P95 cần được đo trên đủ mẫu và điều kiện đại diện, không lấy **một lần kết nối thành công trên bàn làm việc** làm cam kết SLA. Các test cần kiểm cả correctness: latency thấp nhưng ghi nhầm cân là kết quả **không đạt**.

## 20. Tình huống tích hợp: kiểm kê bằng cân BLE, máy quét HID và máy in

### 20.1. Dữ kiện dự án giả định

Một doanh nghiệp muốn triển khai ứng dụng kiểm kê trên **Android 10–15 và iOS 16+**. Người dùng làm việc ở nhiều kho, điện thoại có thể mất mạng nhưng phải lưu phiếu, cân từng kiện và in tem.

**Bộ phụ kiện được đề xuất trong bài:**

| Model giả định | Khả năng được nhà cung cấp mô tả | Điều kiện/giới hạn |
| --- | --- | --- |
| **SCALE-BLE-A** | BLE peripheral, measurement GATT, notify, device serial có thể xác minh, lưu lịch sử 50 measurement events. | App cần UUID/CRC/schema/sequence và SDK hoặc tài liệu protocol. |
| **SCAN-HID-B** | Máy quét mã vạch dưới dạng bàn phím Bluetooth HID. | App nhận text qua focused field; không cần custom BLE GATT. |
| **PRINTER-SPP-C** | Máy in tem Classic SPP, Android SDK, **không có** iOS API/compatibility được hãng xác nhận. | Không thể cam kết iOS tích hợp trực tiếp bằng Core Bluetooth. |
| **PRINTER-BLE-D** | Máy in tem BLE có SDK Android/iOS và document command/status. | Cần PoC firmware/version/throughput và duplicate print behavior. |

**Nghiệp vụ:** mỗi kiện có `packageId` riêng, cân gửi số đo ổn định; nhân viên xác nhận rồi lưu `measurementId` cùng phiếu local. Đã xác nhận trên thiết bị **khác** với đã đồng bộ server. Mỗi hành động `PRINT_LABEL` cần có operation identity/status để tránh in tem trùng khi mất ACK.

**Ba kiện trong một phiếu thử nghiệm:**

| Kiện | Sequence trong phiên cân | Giá trị | Quy đổi sang mg |
| --- | --- | --- | --- |
| PKG-501 | 101 | 12,55 kg | 12.550.000 mg |
| PKG-502 | 102 | 9,20 kg | 9.200.000 mg |
| PKG-503 | 103 | 12,55 kg | 12.550.000 mg |
| **Tổng** | — | **34,30 kg** | **34.300.000 mg** |

Hai kiện có cùng khối lượng **12,55 kg** nhưng là **hai measurement events hợp lệ**, không thể dedup bằng giá trị cân. Nếu thiết bị phát lại sequence 102 sau reconnect **trong cùng session đã xác định**, app không được ghi lại kiện PKG-502 lần thứ hai.

### 20.2. Bước một: chọn thiết bị không dựa trên tên Bluetooth

Vì app **bắt buộc hỗ trợ iOS**, `PRINTER-SPP-C` là rủi ro lớn: Android có thể mở RFCOMM, nhưng nhà cung cấp chưa chứng minh iOS API cho profile đó. Chọn phương án PoC:

1. SCALE-BLE-A: dùng **BLE GATT central** trên cả Android/iOS.
2. SCAN-HID-B: dùng **OS keyboard input**, không viết BLE scanner riêng.
3. PRINTER-BLE-D: thử **SDK BLE của hãng** trên cả hai OS; chỉ chọn sau khi in tem và đọc status thành công trong điều kiện thực.

**Phương án thay thế:** nếu PRINTER-BLE-D không ổn định, cân nhắc máy in Wi-Fi có SDK hai nền tảng hoặc gateway trong kho. Đây là quyết định kiến trúc/thiết bị, không phải vấn đề cần “thêm quyền Bluetooth” vào iOS để sửa.

### 20.3. Bước hai: mô hình kết nối và ownership

```mermaid
flowchart TD
    UI["Màn hình Phiếu kiểm kê"] --> UC["Confirm package measurement"]
    UI --> CHOOSE["Chọn cân qua scan + xác minh serial"]
    CHOOSE --> SESSION["BLE Session Coordinator (one owner)"]
    SESSION --> BLEA["Android BluetoothGatt adapter"]
    SESSION --> BLEI["iOS Core Bluetooth adapter"]
    SESSION --> VALIDATE["Frame parser / CRC / sequence / stableFlag"]
    VALIDATE --> UC
    HID["HID scanner -> text input"] --> UC
    UC --> TX["Local DB: Package + Measurement + Outbox"]
    TX --> SYNC["Sync worker + REST backend"]
    UC --> PRINT["Label command + print status"]
    PRINT --> SDK["BLE printer vendor SDK on Android/iOS"]
```

**Không** tạo một GATT connection mới trong mỗi render của Compose/SwiftUI. Session coordinator giữ connection theo lifecycle phiên làm việc; các màn hình chỉ nhận state/samples. Repository lưu các measurement đã được xác nhận, không giữ dữ liệu cuối cùng duy nhất trong một ViewModel dễ mất khi app bị kill.

### 20.4. Bước ba: quy trình cân ba kiện

```text
T0. Nhân viên đăng nhập tài khoản WAREHOUSE-A.
T1. Mở phiếu INV-301, bấm "Kết nối cân".
T2. App xin Bluetooth permission theo OS; scan SCALE-BLE-A.
T3. Nhân viên chọn cân, xác minh identity/firmware.
T4. BLE connect -> discover -> subscribe -> READY.

T5. Quét mã PKG-501 (HID), nhận measurement seq=101 (stable).
    User xác nhận: lưu MEAS-501 = 12,55 kg + outbox.

T6. Quét PKG-502, nhận seq=102, xác nhận:
    MEAS-502 = 9,20 kg + outbox.

T7. Bluetooth mất trong 30 giây, cân vẫn lưu lịch sử.
T8. Reconnect, firmware phát lại seq=102:
    không tạo MEAS-502 lần hai.
T9. Cân phát seq=103 cho PKG-503 (12,55 kg):
    User xác nhận, lưu MEAS-503 mới.

T10. UI tổng là 34,30 kg, "Đã lưu trên thiết bị".
T11. Khi có mạng, worker upload ba measurement operations
     với IDs cũ, không cần kết nối Bluetooth.
T12. Khi backend ACK, phiếu hiển thị "Đã đồng bộ".
```

**Chú ý:** timeline chỉ khả thi vì giả định SCALE-BLE-A có device history/sequence; không phải mọi cân BLE đều lưu các samples đã bỏ lỡ. Nếu mẫu cân chỉ gửi notification không có buffer, app không thể tự tái tạo seq=102 sau ngắt kết nối.

### 20.5. Bước bốn: in tem cần một hợp đồng riêng

Giả sử app cần in một tem cho PKG-503. Có hai lệnh độc lập:

```text
MEAS-503:
  confirm weight 12,55 kg and persist in inventory receipt.

PRINT-503:
  request printer to print label for PKG-503 with revision V1.
```

Thiết bị in có thể nhận bytes rồi mất kết nối **trước khi app nhận status**. Nếu app gửi lại mù quáng, có thể in hai tem. Vì vậy, với máy in hỗ trợ **print job ID/status lookup**, giữ job ID ổn định và đối soát trước khi retry. Nếu máy in không có tính năng này, UX nên hiển thị **“Chưa xác minh đã in; kiểm tra tem trước khi in lại”** thay vì giả định callback socket write thất bại = chưa in.

Không tự dùng idempotency của REST server để suy ra **máy in vật lý** đã thực hiện chính xác một lần; đây là một hệ thống side effect khác, cần protocol/đối soát tương ứng.

### 20.6. Ma trận chấp nhận giải pháp

| ID | Kịch bản | Bằng chứng đạt |
| --- | --- | --- |
| DEV-01 | Android và iOS cùng kết nối SCALE-BLE-A. | Service/characteristic và số cân đúng trên hai OS. |
| DEV-02 | Có ba cân cùng tên trong kho. | User chọn đúng cân, identity được verify trước lưu. |
| DEV-03 | Không có permission scan/connect. | App có UX giải thích/fallback, không crash. |
| DEV-04 | Pairing/bonding bị từ chối. | State rõ, không truy cập trái quyền/không tạo mẫu giả. |
| DEV-05 | Cân mất kết nối giữa seq=102 và seq=103. | Reconnect, đối soát history theo contract, không ghi trùng. |
| DEV-06 | PKG-501 và PKG-503 có cùng kg. | Hai measurement IDs hợp lệ, tổng 34,30 kg. |
| DEV-07 | GATT checksum/endianness sai. | Parser reject, không ghi sai cân vào DB. |
| DEV-08 | Android/iOS chuyển background lúc chưa ghi bản nháp. | Không hứa tự lưu UI buffer; dữ liệu đã commit vẫn còn. |
| DEV-09 | WorkManager/BGTask upload khi Bluetooth off. | Đồng bộ đúng local outbox, không scan lại cân. |
| DEV-10 | iOS thử PRINTER-SPP-C. | Nêu unsupported theo device contract; không giả sử Core Bluetooth mở SPP. |
| DEV-11 | PRINTER-BLE-D in job và mất ACK. | Đối soát job hoặc yêu cầu kiểm tem trước khi retry. |
| DEV-12 | Firmware scale đổi protocol version. | Fail safe hoặc dùng parser mới có test, không nhận số sai. |
| DEV-13 | Logout tenant A khi sample đang tới. | Không gắn dữ liệu A vào phiếu tenant B. |
| DEV-14 | Bluetooth off/on và OS không restore state. | UI phục hồi có kiểm quyền, không xóa records đã lưu. |
| DEV-15 | Kết thúc ca, đóng màn hình. | Scan/connection dừng, không tự thu dữ liệu mới. |

### 20.7. Nếu yêu cầu thay đổi

**Biến thể A — chỉ Android:** có thể đánh giá PRINTER-SPP-C qua RFCOMM nếu profile/SDK hãng được xác minh; vẫn cần xử lý background, pairing và print retries. Không có nghĩa nó tối ưu hơn Wi-Fi/BLE.

**Biến thể B — chỉ cần barcode:** nếu scanner hỗ trợ HID hoạt động tốt, không cần module BLE GATT; chọn input handling, debounce, validation và focus/keyboard accessibility.

**Biến thể C — cảm biến cần ghi cả ca khi điện thoại khóa:** đánh giá **thiết bị có buffer/history** và API/background policy trên hai OS; nếu không thể đảm bảo sampling liên tục, chỉnh yêu cầu sản phẩm thay vì hứa Bluetooth chạy nền không giới hạn.

**Kết luận tình huống:** lựa chọn tốt nhất không phải “Bluetooth thế hệ mới nhất”, mà là **đúng transport/profile cho mỗi thiết bị, có SDK ở cả Android và iOS, xác thực được identity và kiểm soát mất kết nối/lưu offline**.

## 21. Bài tập thực hành và gợi ý tự đối chiếu

### 21.1. Đề bài

Thiết kế một tính năng quản lý **thiết bị đo môi trường và in biên bản** trên Android/iOS với các dữ kiện **giả định**:

- Android minimum API 26, target SDK của bản phát hành đang dùng; iOS minimum 16.
- Ứng dụng dùng **BLE temperature sensor** có service/characteristic do hãng cung cấp, notify mỗi **2 giây** khi connected.
- Sensor hỗ trợ protocol version 1, sequence `UInt16`, temperature in **milli-degrees Celsius**, checksum và buffer **100 mẫu cuối**.
- Một sensor có thể được tìm thấy cùng lúc với 10 sensor khác cùng tên; manufacturer cung cấp serial và challenge–response để xác thực.
- Nhân viên chọn một sensor gắn vào kho, theo dõi trong một ca **45 phút** khi app đang foreground; muốn hỗ trợ một chế độ nền tùy chọn nhưng không được hứa sampling liên tục bất kể OS.
- Ứng dụng có thể offline **4 giờ**; phải lưu mẫu đã xác nhận và đồng bộ bằng outbox, không tự scan Bluetooth chỉ để retry REST.
- Máy in tem phiên bản 1 chỉ có Classic SPP; phiên bản 2 có BLE SDK hỗ trợ Android/iOS. Dự án phải chọn thiết bị vì phát hành đồng thời hai nền tảng.
- Khi user logout/đổi tài khoản, dữ liệu sensor của tenant cũ không được gắn vào tenant mới.

### 21.2. Nhiệm vụ

1. Phân loại sensor, máy in và máy quét HID theo **transport/profile**; nêu APIs Android/iOS phù hợp.
2. Lập bảng ra quyết định theo tiêu chí **bandwidth, latency, pin, background, iOS accessibility, pairing/security, firmware và SDK**.
3. Viết Android Manifest/runtime permission flow hỗ trợ API 26 và Android 12+, giải thích khi nào `neverForLocation` được/không được dùng.
4. Viết skeleton BLE central trên Android với scan filter, timeout và callback state; nêu việc phải dừng scan ở những lifecycle events nào.
5. Viết skeleton Core Bluetooth trên iOS với `CBCentralManager`, `CBPeripheralDelegate`, scan→connect→discover→notify và fallback nếu unauthorized.
6. Định nghĩa GATT contract: service/characteristic UUID, value unit, length, endian, CRC, sequence/epoch và protocol version.
7. Viết parser pure unit-tested cho nhiệt độ, bao gồm negative values nếu firmware cho phép, endianness và checksum.
8. Thiết kế app-level binding để phân biệt 10 sensor cùng tên, sử dụng serial/challenge mà không dựa duy nhất vào RSSI/MAC.
9. Thiết kế state machine gồm idle/scanning/connecting/discovering/subscribing/ready/retry/unsupported, có giới hạn thời gian.
10. Giải thích sự khác nhau giữa **BLE connection/pairing**, application authorization và điều kiện foreground/background execution.
11. Đưa ra phương án reconnect/lấy lịch sử 100 mẫu; chỉ rõ cách phát hiện khoảng thiếu và chặn duplicate khi sequence quay vòng.
12. Tạo schema local `Measurement` và `OutboxOperation` với IDs, source identity, unit, timestamp, tenant và revision; làm rõ transaction/ACK.
13. Đánh giá máy in Classic SPP trên iOS và đề xuất một lựa chọn khả thi; xây phương án chống **in tem trùng khi status unknown**.
14. Lập tối thiểu **18 test cases** gồm permission revoked, Bluetooth off, 2 thiết bị trùng tên, CRC lỗi, firmware đổi, iOS state restoration, Android FGS restrictions, account switch và mất mạng.
15. Viết **ADR một trang**: chọn thiết bị/transport cho cả hai hệ điều hành, giả định, rủi ro, benchmark cần đạt, điều kiện phải thử lại nếu đổi firmware hoặc API target.

### 21.3. Gợi ý tự đối chiếu

- Sensor **BLE GATT**: Android `BluetoothLeScanner/BluetoothGatt`, iOS `CoreBluetooth`. Máy in **Classic SPP-only** không được xem là hỗ trợ iOS app tùy biến nếu không có contract/SDK hợp lệ; cân nhắc BLE/Wi-Fi/SDK khác.
- “Hai sensor cùng tên” phải tách bằng **device identity** đã xác minh, không dựa vào MAC/CBPeripheral.identifier hoặc RSSI làm bằng chứng duy nhất.
- Quét BLE trên Android 12+ có permission `BLUETOOTH_SCAN`, kết nối dùng `BLUETOOTH_CONNECT`; phiên bản cũ cần quyền tương ứng theo OS. `neverForLocation` chỉ dùng khi khẳng định không suy ra vị trí và chấp nhận giới hạn beacon filtering.
- iOS có `NSBluetoothAlwaysUsageDescription`; Background Modes cho Core Bluetooth là capability theo use case, không bảo đảm scan/notify liên tục khi app bị suspend hoặc force quit.
- GATT notify chỉ báo có bytes mới; **parser + CRC + unit + device/session/sequence** quyết định số đo có đáng tin và đã lưu hay chưa.
- Nếu sensor buffer 100 mẫu, app có thể reconcile sau reconnect **nếu protocol cho đọc lại**; nếu app offline dài hơn dung lượng buffer, có thể có khoảng dữ liệu không thể phục hồi.
- `UInt16` sequence có thể quay vòng; không dedup bằng sequence đơn lẻ xuyên mọi reboot/ca.
- Bluetooth link security không thay application-level identity/role; mọi sample phải gắn tenant và quyền truy cập phù hợp.
- `WorkManager` và `BGTaskScheduler` dùng cho upload **samples đã lưu**, không phải phương pháp buộc radio thu realtime suốt nền.
- Đội QA phải giữ phiên bản firmware trong test reports, thử cả thiết bị thật và process/device lifecycle.

### 21.4. Câu hỏi tự kiểm tra

1. Vì sao một tai nghe Bluetooth không được coi là một GATT sensor để truyền audio?
2. Một chiếc máy in quảng cáo “Bluetooth 5.0” có chắc chắn cho iOS app gửi lệnh in qua Core Bluetooth không?
3. Khác nhau giữa discovered, connected, bonded và application-authenticated là gì?
4. Khi `setCharacteristicNotification(true)` trả thành công trên Android, đã đủ để nhận mọi notification chưa?
5. Nếu peripheral ngừng quảng bá service UUID trong advertisement, scan filter theo service có thể cho kết quả gì?
6. Tại sao không dùng `CBPeripheral.identifier` như số serial toàn cầu của cảm biến?
7. Khi GATT write-with-response thành công, có chắc lệnh hiệu chuẩn đã hoàn tất không?
8. Vì sao một kết nối BLE không đồng nghĩa app được phép chạy nền vô hạn trên iOS/Android?
9. Khi hai kiện có cùng khối lượng, có thể dedup bằng giá trị kg không?
10. Nếu thiết bị không hỗ trợ lịch sử và phone mất sóng, có được hứa không mất một mẫu nào không?

## 22. Checklist phát hành và nguồn tra cứu

### 22.1. Checklist chọn thiết bị và protocol

- [ ] Đã ghi đúng model, hardware revision, firmware version và transport/profile.
- [ ] Đã chứng minh mỗi lệnh nghiệp vụ đi qua BLE GATT, RFCOMM, HID, audio API hay SDK nào.
- [ ] Không gộp Bluetooth Classic, BLE, HID và audio thành “generic Bluetooth socket”.
- [ ] Android/iOS support đã được xác minh cho từng model, không dựa trên nhãn tiếp thị.
- [ ] Với iOS Classic accessory, đã kiểm External Accessory/MFi/vendor SDK/available protocols; không giả RFCOMM API như Android.
- [ ] GATT UUID, characteristic properties, CCCD, framing, unit, CRC và protocol version có tài liệu rõ.
- [ ] Cần bao nhiêu mẫu/giây, latency, pin, độ bền kết nối và nhu cầu background đã được lượng hóa.
- [ ] Có kế hoạch cho firmware không tương thích, device history và thiết bị bị thay thế.

### 22.2. Checklist Android

- [ ] Quyền `BLUETOOTH_SCAN`/`BLUETOOTH_CONNECT`/`BLUETOOTH_ADVERTISE` chỉ được yêu cầu theo chức năng, API 31+ khi áp dụng.
- [ ] Đã cấu hình các quyền BLE scan trên Android cũ phù hợp OS/target, đặc biệt location permissions khi cần.
- [ ] `neverForLocation` chỉ được dùng khi thực sự không suy luận vị trí vật lý; có kiểm thử beacons bị lọc.
- [ ] Xin permission đúng thời điểm, có fallback nếu denied, radio off hoặc unsupported.
- [ ] `BluetoothLeScanner` dùng filter và timeout; không giữ low-latency scan liên tục.
- [ ] `BluetoothGatt` nhận kết quả connect/discover/CCCD theo callback; không báo READY sớm.
- [ ] Android 13+ read/notify callback APIs và older API alternatives được kiểm với compile/target SDK.
- [ ] GATT operations được serialize theo một connection owner, xử lý abort/timeout/disconnect/close.
- [ ] Nếu dùng Classic SPP, `BluetoothSocket.connect()` chạy ngoài main, có close/cancellation policy.
- [ ] Nếu dùng FGS `connectedDevice`, đã kiểm service type/prerequisites/background-start restrictions và policy trên target SDK.
- [ ] WorkManager chỉ làm durable background sync, không bị dùng làm BLE realtime scanner tùy ý.

### 22.3. Checklist iOS

- [ ] Có `NSBluetoothAlwaysUsageDescription` đúng mục đích và localize.
- [ ] `CBCentralManager.state` được xử lý theo poweredOn/off/unauthorized/unsupported.
- [ ] Quét Core Bluetooth có service filters phù hợp, stop scan sau khi chọn/timeout.
- [ ] Giữ `CBPeripheral` với lifetime phù hợp; callback cũ không ghi đè connection mới.
- [ ] Kiểm service/characteristic properties trước read/write/setNotifyValue.
- [ ] `didUpdateNotificationStateFor` và `didUpdateValueFor` được xử lý với error path.
- [ ] Không giả `CBPeripheral.identifier` là serial number/MAC toàn cầu; có app-level device binding.
- [ ] Chỉ bật `bluetooth-central/peripheral` background modes khi có yêu cầu hợp lệ và code tương ứng.
- [ ] Nếu dùng Core Bluetooth restoration, có restoration identifiers và logic phục hồi, không hứa luôn relaunch.
- [ ] iOS Classic audio/HID/ExternalAccessory được tích hợp qua API/profile tương ứng, không copy RFCOMM logic Android.

### 22.4. Checklist dữ liệu, bảo mật và quyền riêng tư

- [ ] Device discovery không tự cho rằng đã trusted/bonded/authorized.
- [ ] Thiết bị được chọn qua user action và identity/firmware verification phù hợp rủi ro.
- [ ] Pairing/encryption bảo vệ link theo mức phù hợp; app-level commands nhạy cảm có authorization/audit.
- [ ] Không lấy RSSI làm bằng chứng khoảng cách chính xác hoặc ID thiết bị duy nhất.
- [ ] Không upload danh sách Bluetooth devices quanh người dùng khi không cần.
- [ ] Parser từ chối frame sai version/length/CRC/units và không ghi raw bytes chưa xác minh vào phiếu.
- [ ] Có chính sách MTU/chunking/flow control/buffer limits nếu message dài.
- [ ] Measurement được chốt theo event/operation ID, không dedup bằng số đo giống nhau.
- [ ] Sequence/epoch/reboot handling đã được kiểm, có báo dữ liệu thiếu nếu device không có history.
- [ ] Đã lưu local DB + outbox trước khi báo “Đã lưu trên thiết bị”; ACK server tách biệt.
- [ ] Background worker upload dữ liệu đã lưu không cần scan/đọc lại Bluetooth.
- [ ] Logout/đổi tài khoản ngăn rò mẫu và ngăn callback cũ gắn vào tenant mới.
- [ ] Logs không chứa raw secrets, pairing keys, dữ liệu cá nhân hoặc lịch sử nearby devices ngoài phạm vi.
- [ ] Kết thúc ca/thoát tính năng sẽ stop scan/close connection, không thu mẫu ngoài user intent.
- [ ] Có fallback thủ công khi thiết bị không khả dụng, nếu nghiệp vụ chấp nhận.

### 22.5. Checklist QA/phát hành

- [ ] Có parser unit tests với fixtures tốt/xấu từ firmware và CRC reference vectors.
- [ ] Có mock transport/permission adapter và state machine tests không cần radio.
- [ ] Có test thiết bị thật cho scan, pairing, GATT, RFCOMM, HID, audio theo model được hỗ trợ.
- [ ] Đã thử 2 thiết bị cùng tên, 1 thiết bị bị ngắt kết nối, Bluetooth off/on và permission revoked.
- [ ] Đã thử iOS background/restoration và Android FGS constraints trên OS/target mục tiêu.
- [ ] Đã thử process death, offline outbox, server ACK mất, unit conversion và duplicate sample.
- [ ] Đã đo pin, scan duration, time-to-ready, packet loss, reconnect và tính đúng của phiếu.
- [ ] Có danh sách **OS × model × firmware × protocol version** đã đạt QA.
- [ ] Bản Release và chính sách Play/App Store được đối chiếu với permission/capabilities thực tế.
- [ ] UI có TalkBack/VoiceOver, thông báo connect/pair/unavailable và nút ngắt kết nối rõ ràng.

### 22.6. Tài liệu chính thức để kiểm tra theo SDK/firmware hiện hành

Những trang sau là **điểm bắt đầu tra cứu**, không thay bản đặc tả protocol của nhà sản xuất. Android/iOS SDK, target restrictions và vendor firmware có thể thay đổi; trước khi ship phải kiểm docs/version cụ thể và thử trên thiết bị mục tiêu:

- [Android Developers — Bluetooth overview](https://developer.android.com/develop/connectivity/bluetooth)
- [Android Developers — Bluetooth permissions](https://developer.android.com/develop/connectivity/bluetooth/permissions)
- [Android Developers — Find BLE devices](https://developer.android.com/develop/connectivity/bluetooth/ble/find-ble-devices)
- [Android Developers — Connect to a GATT server](https://developer.android.com/develop/connectivity/bluetooth/ble/connect-gatt-server)
- [Android Developers — Transfer BLE data](https://developer.android.com/develop/connectivity/bluetooth/ble/transfer-ble-data)
- [Android Developers — Companion device pairing](https://developer.android.com/develop/connectivity/bluetooth/companion-device-pairing)
- [Android Developers — Foreground service types](https://developer.android.com/develop/background-work/services/fgs/service-types)
- [Apple Developer — Core Bluetooth](https://developer.apple.com/documentation/corebluetooth)
- [Apple Developer — CBCentralManager](https://developer.apple.com/documentation/corebluetooth/cbcentralmanager)
- [Apple Developer — CBPeripheral](https://developer.apple.com/documentation/corebluetooth/cbperipheral)
- [Apple Developer — External Accessory](https://developer.apple.com/documentation/externalaccessory)
- [Apple Developer — AVAudioSession](https://developer.apple.com/documentation/avfaudio/avaudiosession)
- [Bluetooth SIG — Specifications](https://www.bluetooth.com/specifications/specs/)

**Ghi nhớ:** “Thiết bị hỗ trợ Bluetooth” **chưa phải một yêu cầu kỹ thuật đủ để lập trình**. Cần chỉ rõ **BLE GATT, Classic RFCOMM/SPP, HID, audio hoặc profile/vendor SDK khác**, xác nhận Android/iOS thực sự có API tương ứng và thiết bị công bố đúng protocol. Với cảm biến, thiết kế đầy đủ từ scan/filter/connect/subscribe đến **xác thực device identity, parse data, checksum, sequence, timeout và reconnect**. Với dữ liệu quan trọng, **lưu offline và đồng bộ bằng outbox** thay vì giữ số đo trong RAM hoặc quét lại Bluetooth khi worker upload. Khả năng nền, quyền người dùng và độ tin cậy radio đều có giới hạn; **kiểm thử trên chính model và firmware sẽ phát hành** mới là bằng chứng ứng dụng tích hợp thành công.





