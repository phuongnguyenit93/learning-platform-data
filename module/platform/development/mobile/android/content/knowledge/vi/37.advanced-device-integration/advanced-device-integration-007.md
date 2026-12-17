# Đánh giá tác động tới pin và quyền riêng tư trước khi thêm tích hợp

Một ứng dụng ghi chú Android có thể trở nên hữu ích hơn khi nhận dữ liệu từ **Bluetooth Low Energy (BLE)**, cảm biến chuyển động, camera, vị trí, thiết bị đeo hoặc dịch vụ đồng bộ. Nhưng thêm một API không chỉ là thêm một dependency. Một tính năng “quét thiết bị ở gần để tự gắn phụ kiện với ghi chú” có thể làm radio hoạt động liên tục, tăng số lần đánh thức CPU và cho phép suy ra sự hiện diện/vị trí của người dùng. Một tính năng “tự gắn địa điểm khi tạo ghi chú” có thể không cần theo dõi GPS ở nền nếu một lần lấy vị trí lúc người học nhấn nút đã đủ.

Vì vậy, trước khi viết mã tích hợp mới, đội phát triển phải trả lời đồng thời hai câu hỏi:

1. **Giá trị người học nhận được có xứng đáng với chi phí năng lượng, độ phức tạp và độ tin cậy không?**
2. **Ứng dụng có thể đạt cùng mục đích với ít dữ liệu cá nhân, ít quyền và ít hoạt động nền hơn không?**

Bài **“Đánh giá tác động tới pin và quyền riêng tư trước khi thêm tích hợp”** thuộc chương **Tích hợp mở rộng**, trong dịch vụ **ANDROID_APPLICATION_DEVELOPMENT**. Ví dụ kết hợp **Kotlin, Jetpack Compose, ViewModel/StateFlow, Room, WorkManager**, kiểm thử trên thiết bị, đo hiệu năng và các yêu cầu riêng tư cần cân nhắc trước khi phát hành qua Google Play.

**Quy tắc trung tâm:** thiết kế theo **giá trị → phương án thay thế → dữ liệu tối thiểu → vòng đời/điều kiện thực thi → đo đạc → quyết định**. “API có sẵn” không phải lý do đủ để bật một tác vụ cảm biến hoặc quét thiết bị thường trực.

## 1. Mục tiêu học tập

Sau bài, bạn có thể:

1. Xác định lợi ích người dùng, **tần suất thực sự cần dùng** và tiêu chí thành công của một tích hợp thiết bị.
2. Phân biệt năng lượng tiêu thụ bởi **CPU, mạng, radio, cảm biến, định vị, màn hình, wakelock** và xử lý nền.
3. So sánh hành vi **on-demand**, **theo sự kiện**, **batch**, **polling định kỳ** và **continuous tracking**.
4. Xác định **dữ liệu có thể thu thập** và **dữ liệu có thể suy ra** từ BLE, vị trí, cảm biến, thiết bị đeo.
5. Thiết lập quyền tối thiểu cho API thực dùng, không yêu cầu quyền rộng “để phòng sau này”.
6. Phân biệt runtime permission Android với **sự chấp thuận/kiểm soát tính năng** ở cấp sản phẩm và quyền truy cập dữ liệu backend.
7. Giải thích rủi ro BLE scan, định vị foreground/background và xử lý cảm biến khi Activity vào nền.
8. Sử dụng Kotlin/Compose để kích hoạt tính năng theo thao tác của người dùng và dừng đúng lifecycle.
9. Dùng WorkManager cho **công việc hoãn được** và hiểu vì sao nó không thích hợp với tracking thời gian thực.
10. Tạo kế hoạch đo có baseline, biến kiểm soát, tiêu chí dừng và kết quả trên thiết bị thật.
11. Thu thập telemetry **về năng lượng, lỗi và hoạt động** mà không phải upload raw location/BLE identifiers.
12. Xử lý permission bị từ chối/thu hồi, thiết bị không hỗ trợ, Bluetooth/GPS bị tắt và process death.
13. Xác định retention, backup, dữ liệu khi logout, đồng bộ Room và quyền xóa của người học.
14. Soạn **phiếu đánh giá tích hợp** và ra quyết định go / pilot / redesign / no-go có căn cứ.
15. Viết kiểm thử, bài thực hành và checklist trước khi phát hành.

## 2. Tình huống xuyên suốt và giả định

Ứng dụng học tập `StudyNotes` cho người dùng tạo ghi chú offline, lưu bằng Room và đồng bộ thay đổi khi có mạng qua WorkManager. Đội sản phẩm đề xuất hai tích hợp mới:

- **Tích hợp A — “Kết nối phụ kiện học tập”:** người học muốn chọn một thiết bị BLE ở gần và gắn nó với ghi chú hiện tại. Đề xuất ban đầu là quét **liên tục** kể cả khi app ở nền để “phát hiện ngay”.
- **Tích hợp B — “Gắn địa điểm cho ghi chú”:** người học muốn thêm một địa điểm khi tạo note. Đề xuất ban đầu là cập nhật vị trí GPS **mỗi 10 giây** trong ngày để tự điền.

Các thiết bị thử nghiệm, thời lượng đo và chi phí pin ở các mục sau **chỉ là dữ kiện giả định cho bài thực hành**, không phải số đo phổ quát của Android.

### 2.1. Phân biệt chức năng với cách triển khai

Nhu cầu của A là **“chọn phụ kiện tại thời điểm liên kết”**, không đồng nghĩa cần chạy BLE scan 24 giờ. Nhu cầu B là **“gắn vị trí khi tạo note”**, không đồng nghĩa cần location tracking toàn ngày.

| Mục đích người học | Thiết kế tốn kém ban đầu | Phương án cần đánh giá trước |
|---|---|---|
| Liên kết phụ kiện BLE với ghi chú | Scan liên tục ở foreground/background | Scan **khi mở màn Kết nối**, có timeout; chọn bằng QR/NFC nếu thiết bị hỗ trợ |
| Gắn địa điểm một lần | GPS update mỗi 10 giây cả ngày | Bấm “Thêm vị trí” → lấy một vị trí gần đây/hiện tại |
| Đồng bộ ghi chú offline | HTTP ping mỗi 5 giây | Room làm nguồn sự thật cục bộ; WorkManager với constraint mạng |
| Đổi ảnh bìa ghi chú | Tự duyệt toàn bộ ảnh trong máy | Android Photo Picker để người dùng chọn một ảnh |
| Nhắc học theo lịch | Poll server liên tục | Thông báo/local scheduling phù hợp use case, tránh exact alarm khi không cần |

### 2.2. Không coi các ca so sánh là số liệu hiện trường

Trong bài, các con số minh họa phải được gắn nhãn **giả định** và được kiểm chứng bằng đo thực tế trước khi triển khai. Không lấy mAh quan sát trên một máy rồi tuyên bố tính năng luôn tiêu thụ đúng số đó trên mọi thiết bị/hệ điều hành.

### 2.3. Nhóm quyết định

Một đánh giá nghiêm túc thường cần:

- Chủ sở hữu sản phẩm xác định giá trị và mức độ cấp thiết.
- Kỹ sư Android xác định API, quyền, lifecycle và hạn chế nền.
- Người phụ trách quyền riêng tư/bảo mật xác định dữ liệu và retention.
- QA định nghĩa ma trận thiết bị và bài đo.
- Backend xác định dữ liệu gửi/giữ, authorization, idempotency và xóa dữ liệu.

Không nhất thiết mọi công ty có vai trò riêng, nhưng các câu hỏi phải có người chịu trách nhiệm.

## 3. Cổng quyết định trước khi viết code

Thay vì lập tức chọn SDK, đi qua các câu hỏi theo thứ tự:

| Câu hỏi | Ví dụ bằng chứng cần có | Nếu chưa rõ |
|---|---|---|
| Ai cần tính năng, để đạt kết quả gì? | User story có thao tác và kết quả cụ thể | Chưa nên tích hợp |
| Có thể thực hiện bằng thao tác thủ công/OS picker không? | Prototype nút “Chọn thiết bị” hoặc “Thêm vị trí” | So sánh phương án ít xâm nhập |
| Cần cập nhật **bao lâu một lần**? | Chỉ khi mở màn, mỗi giờ, theo sự kiện? | Không mặc định polling liên tục |
| Dữ liệu tối thiểu là gì? | Device alias nội bộ thay vì BLE MAC; địa danh thay vì tọa độ liên tục | Giảm dữ liệu |
| Có cần chạy nền không? | Người học có thật sự nhận giá trị khi app đóng? | Ưu tiên foreground/on-demand |
| Khi user không cấp quyền thì sao? | Fallback, nút bỏ qua, UX không chặn editor | Thiết kế fallback trước |
| Mức pin chấp nhận được? | Ngân sách đo theo phiên và thiết bị đại diện | Chưa thông qua |
| Dữ liệu ở đâu, lưu bao lâu, ai xem? | Data-flow, Room, server, logs, backup | Chưa thông qua |
| Có thể hủy và xóa dữ liệu không? | Nút dừng, dọn cache, account-scoped deletion | Chưa thông qua |
| Có cách đo và rollback không? | Feature flag, thí nghiệm, chỉ số pin/privacy | Chưa rollout rộng |

### 3.1. Định nghĩa “tiết kiệm pin” theo hành vi

Ví dụ “mở màn liên kết BLE và quét tối đa 12 giây” dễ đặt giới hạn và test hơn “quét ít thôi”. “Lấy vị trí một lần khi người dùng bấm” rõ hơn “cập nhật không quá nhiều”.

### 3.2. Không cộng điểm lợi ích bằng cảm giác

Một tích hợp có thể gây ấn tượng trong demo nhưng chỉ 2% người dùng cần. Nếu chi phí áp cho 100% người dùng vì service chạy nền, **tính năng tùy chọn** có thể tạo gánh nặng rất lớn. Phải đo **tỷ lệ sử dụng và lợi ích có thể quan sát**, không chỉ thời gian hoàn thành POC.

### 3.3. Quyết định có thể là “không thêm API”

Nếu một đường nhập tay hoặc QR code giải quyết mục tiêu mà không cần location, Bluetooth scan hay quyền đặc biệt, đó là một kết quả kỹ thuật hợp lệ. “No-go” với một phương án không đồng nghĩa bác bỏ nhu cầu người học.

## 4. Pin bị tiêu thụ ở đâu?

Pin không có một “chi phí của permission CAMERA/BLE/location” cố định. **Permission là điều kiện truy cập**, còn năng lượng đến từ hoạt động thực tế: radio, cảm biến, CPU, GPU, wakeups, màn hình, mạng và chu kỳ hệ thống.

### 4.1. Mô hình tác nhân tiêu thụ năng lượng

| Thành phần | Thao tác có thể làm tăng năng lượng | Hướng tối ưu |
|---|---|---|
| **CPU** | Parse dữ liệu cảm biến dày, mã hóa, wakeups thường xuyên | Batch, xử lý tăng dần, giới hạn tần suất |
| **Bluetooth radio** | Scan nhiều, liên tục, không lọc | Scan có mục tiêu, timeout, filter, dừng đúng lifecycle |
| **GNSS/location** | Yêu cầu chính xác cao liên tục, nền kéo dài | One-shot/balanced/passive, độ chính xác theo nhu cầu |
| **Wi-Fi/cellular** | Request nhỏ nhưng thường xuyên, radio wakes | Batch upload, dùng WorkManager, tránh polling |
| **Sensors** | Accelerometer/gyroscope sample nhanh, giữ listener nền | Sampling rate thấp hơn, batching và unregister |
| **Camera/GPU** | Preview liên tục, xử lý ảnh mỗi frame | Bind đúng lifecycle, ngừng preview khi không xem |
| **Màn hình** | Hiển thị liên tục, giữ sáng | Tránh keep-screen-on nếu không cần |
| **Wakelock** | Giữ CPU thức khi lẽ ra ngủ | Dùng scheduler phù hợp, tránh manual wakelock kéo dài |
| **Storage** | Ghi hàng nghìn mẫu nhỏ riêng lẻ | Batch writes, giới hạn log/buffer |

Không suy “BLE luôn tiết kiệm pin” từ chữ *Low Energy*. BLE thường tiêu thụ ít năng lượng trong **use case được thiết kế phù hợp**, nhưng scan liên tục, wakeups và xử lý callback vẫn có chi phí.

### 4.2. Polling và wakeups thường quan trọng hơn bytes

Một app gửi vài trăm bytes mỗi 5 giây có thể gây nhiều lần đánh thức radio/CPU. Gửi cùng lượng dữ liệu gộp thành một batch ít lần hơn có thể hiệu quả hơn — phụ thuộc loại mạng, độ trễ, tính liên tục của kết nối và hành vi hệ thống.

### 4.3. Foreground khác background

Khi người học đang nhìn màn kết nối trong 10–15 giây, một scan ngắn có thể chấp nhận được. Cùng scan nếu kéo dài hàng giờ trong nền làm tăng rủi ro pin, riêng tư và bị Android hạn chế. **Chuyển hoạt động sang background không tự làm nó “rẻ” hơn**; nhiều API còn có hạn chế nền nghiêm ngặt.

### 4.4. “Có network constraint” không bảo đảm tiết kiệm pin

`WorkManager` với `NetworkType.CONNECTED` không tự hợp nhất mọi network transfer hay loại mọi wakeup. Cần thiết kế job hợp lý, batching và giới hạn retry. `BatteryNotLow` tránh chạy khi pin thấp nhưng không thay thế phân tích tác động năng lượng khi job thực sự chạy.

## 5. Quyền riêng tư: điều cần đánh giá không chỉ là permission

Hai tích hợp dùng cùng quyền Android có thể có rủi ro rất khác nhau:

- BLE scan để tìm một phụ kiện trong 10 giây và **không lưu identifier**.
- BLE scan nhiều giờ, ghi danh sách địa chỉ/định danh thiết bị và thời điểm xuất hiện để suy vị trí/quan hệ.
- Lấy vị trí một lần để người học tự xác nhận gắn vào note.
- Lưu lịch sử tọa độ mỗi 10 giây, upload lên backend và giữ vô hạn.

**Permission grant không tự xác định mục đích sử dụng dữ liệu**. Một người dùng đồng ý cấp location cho thao tác tại chỗ không mặc nhiên đồng ý để app ghi lịch sử di chuyển liên tục.

### 5.1. Data-flow phải đi từ nguồn tới nơi xóa

~~~mermaid
flowchart TD
  Device["BLE/location/sensor API"] --> Capture["Thu nhận trong phạm vi phiên"]
  Capture --> Limit["Lọc, giới hạn, bỏ dữ liệu không cần"]
  Limit --> Local["Room/app-private: chỉ dữ liệu cần giữ"]
  Local --> Sync["WorkManager: chỉ upload khi được phép"]
  Sync --> Server["Backend: auth, retention, delete"]
  Local --> UI["Compose: trạng thái và nút xóa/dừng"]
  Local --> Cleanup["Retention/Logout/Delete"]
  Server --> Cleanup
~~~

Ở mỗi cạnh cần hỏi: **dữ liệu đi đâu, ai có quyền, bao lâu sẽ bị xóa và nếu mạng lỗi thì sao?**

### 5.2. Các loại dữ liệu dễ bị đánh giá thấp

| Dữ liệu | Có thể suy ra điều gì? | Cách hạn chế |
|---|---|---|
| BLE identifiers + timestamps | Thiết bị thường đi cùng, thói quen di chuyển | Không log raw IDs, chỉ giữ ID đã chọn |
| Vị trí + thời gian | Nhà, nơi làm việc, lịch di chuyển | One-shot, giảm độ chính xác, xóa theo lựa chọn |
| Accelerometer/gyroscope theo thời gian | Hoạt động, hành vi sử dụng | Tính kết quả trên máy, bỏ raw samples |
| Camera/microphone | Nội dung môi trường và người xung quanh | User-triggered, preview rõ, xóa raw nếu không cần |
| Thiết bị sức khỏe/wearable | Hoạt động và thông tin sức khỏe nhạy cảm | Chỉ dùng khi có mục đích rõ, giới hạn quyền/phạm vi dữ liệu |
| Địa chỉ MAC/IP hoặc tên thiết bị | Có thể nhận dạng/phân biệt thiết bị | Dùng alias/ID nội bộ, hạn chế log |

Tính nhạy cảm còn phụ thuộc ngữ cảnh. Một tọa độ chỉ “để gắn note” có thể tiết lộ địa điểm cá nhân khi sync; tên thiết bị Bluetooth đôi khi chứa tên người dùng.

### 5.3. Sáu câu hỏi privacy tối thiểu

1. **Mục đích:** người học biết app đang thu thập điều gì và để làm gì?
2. **Tối thiểu:** có thể chỉ giữ kết quả/định danh thay vì raw streams không?
3. **Phạm vi:** chỉ khi người học nhấn, chỉ foreground, hay thật sự cần background?
4. **Lưu trữ:** bao lâu ở RAM, Room, logs, backup, server?
5. **Chia sẻ:** SDK bên thứ ba, analytics, crash reporting có nhận dữ liệu không?
6. **Kiểm soát:** user có thể tắt, xem, xóa, hủy đồng bộ và rút lại cho những lần sau không?

### 5.4. Quyền truy cập hệ thống khác quyền nghiệp vụ

Android có thể cấp `BLUETOOTH_SCAN` cho app package, nhưng backend account B **không vì thế** được xem thiết bị liên kết với ghi chú của account A. Room, ViewModel, Worker và API server vẫn phải dùng khóa owner/session đúng.

## 6. Quyền tối thiểu cho tích hợp BLE

Trên Android 12 (API 31)+, những hoạt động Bluetooth nhất định sử dụng nhóm quyền **Nearby devices** như `BLUETOOTH_SCAN`, `BLUETOOTH_CONNECT`, `BLUETOOTH_ADVERTISE` tùy thao tác. Với Android cũ hơn, yêu cầu và mối quan hệ với location khác; cần thiết kế theo **API level, target SDK và use case**.

Ví dụ phần Manifest cho app quét thiết bị BLE ở Android hiện đại:

~~~xml
<!-- Android 12+ nếu ứng dụng thực sự scan BLE -->
<uses-permission
    android:name="android.permission.BLUETOOTH_SCAN" />

<!-- Chỉ nếu ứng dụng cần kết nối/đọc thông tin tương ứng -->
<uses-permission
    android:name="android.permission.BLUETOOTH_CONNECT" />

<uses-feature
    android:name="android.hardware.bluetooth_le"
    android:required="false" />
~~~

Đây **không phải** Manifest đầy đủ cho mọi API level. Với Android dưới 12, dự án có thể cần các khai báo Bluetooth cũ, `ACCESS_FINE_LOCATION` hoặc quy tắc tương ứng; có thể giới hạn bằng `maxSdkVersion` nếu phù hợp. Cần kiểm tra hướng dẫn Bluetooth permission chính thức và chính sách target SDK của dự án.

### 6.1. `neverForLocation` không phải “mẹo bỏ qua privacy”

Android cho một số use case quét Bluetooth khai báo `android:usesPermissionFlags="neverForLocation"` khi ứng dụng **thật sự không bao giờ suy ra vị trí** từ kết quả scan, và có thể khiến một số beacon bị lọc.

Nếu tính năng dùng BLE beacons để suy ra vị trí hoặc sự hiện diện tại địa điểm cụ thể, **không** tuyên bố neverForLocation chỉ để tránh việc phân tích quyền. Hãy xét dữ liệu và mục đích thực tế.

### 6.2. Lưu cả thiết bị không chọn là tăng phạm vi dữ liệu

Màn “Chọn thiết bị” có thể tạm hiển thị danh sách kết quả scan. Sau khi người học chọn một thiết bị, có thể chỉ giữ **liên kết đã chọn** theo mục đích; không cần tự động lưu mọi device address, RSSI và thời điểm xuất hiện của các thiết bị xung quanh vào Room/server.

### 6.3. Khi user từ chối Bluetooth permission

Cho phép tiếp tục dùng ghi chú. Có thể nhập mã phụ kiện thủ công, quét QR nếu mô hình phụ kiện hỗ trợ, hoặc giải thích vì sao cần quyền khi người học chủ động chọn “Kết nối”. Không xin lại permission mỗi lần Composition vẽ.

## 7. BLE scan: “vừa đủ” thay vì liên tục

Một thiết kế ít tốn năng lượng hơn thường gồm:

1. Người học mở màn **Liên kết phụ kiện**.
2. Kiểm tra Bluetooth adapter và permission cần thiết.
3. Bắt đầu scan **có filter khi thực sự phù hợp**.
4. Giới hạn thời gian quét; có nút **Dừng**.
5. Tắt scan khi tìm thấy thiết bị đã chọn, user thoát màn, permission bị thu hồi hoặc timeout.
6. Không duy trì scan trong nền nếu chức năng không chứng minh được nhu cầu.

### 7.1. Các yếu tố ảnh hưởng chi phí scan

| Quyết định | Ảnh hưởng tiềm tàng |
|---|---|
| `SCAN_MODE_LOW_LATENCY` | Phát hiện nhanh hơn nhưng thường tốn năng lượng hơn |
| `SCAN_MODE_LOW_POWER` | Có thể giảm hoạt động nhưng phát hiện chậm hơn |
| Scan không filter | Có thể nhiều callbacks/kết quả không cần |
| Scan có filter theo service UUID | Hạn chế kết quả cần xử lý, không bảo đảm mọi radio cost biến mất |
| Quét 10–15 giây khi người học yêu cầu | Có điểm bắt đầu/kết thúc rõ |
| Quét vô thời hạn | Khó kiểm soát pin, privacy và giới hạn hệ thống |
| Thay đổi scan mode liên tục | Có thể thêm wakeups và hành vi khó dự đoán |

Hành vi BLE phụ thuộc thiết bị, chipset, phiên bản Android, mật độ thiết bị ở gần và thiết lập scan; không khẳng định một scan mode luôn tiêu thụ chính xác bao nhiêu mAh.

### 7.2. Scan không phải quyền chạy nền liên tục

Android có giới hạn về Bluetooth scan/background execution, và các phiên bản mới có các cơ chế khác nhau cho phát hiện khi app không foreground. Nếu thật sự cần theo dõi phụ kiện ở nền, phải đánh giá riêng những API/mô hình được hỗ trợ, khả năng phát hiện, quyền, foreground-service policy và tác động pin. Không chỉ giữ một coroutine/Service sống mãi.

### 7.3. Mỗi kết quả scan có thể là dữ liệu riêng tư

Một BLE callback có thể có địa chỉ thiết bị, service data, RSSI và thông tin khác. Không log raw scan result lên analytics và không upload tất cả beacons “để phân tích sau”. Có thể tính số lượng kết quả đã tìm được hoặc thời gian tìm thiết bị (dữ liệu tổng hợp) để đo UX mà không cần định danh mọi thiết bị lân cận.

## 8. Vị trí: một lần, định kỳ hay liên tục?

Đối với “gắn vị trí cho note”, câu hỏi đầu tiên là **độ chính xác cần thiết**. Nếu người học chỉ cần tên quận/thành phố, không nên mặc định xin vị trí chính xác cao.

### 8.1. Các cách lấy vị trí

| Cách | Khi phù hợp | Pin/riêng tư cần cân nhắc |
|---|---|---|
| Người dùng nhập tên địa điểm | Không cần tọa độ thiết bị | Không cần quyền location |
| Chọn vị trí trên bản đồ | User tự chọn | Không cần liên tục lấy thiết bị location |
| Một lần lấy vị trí khi nhấn | Geotag note | Tránh tracking nền |
| Dùng last-known/cached location có độ mới phù hợp | Không yêu cầu vị trí tức thời tuyệt đối | Phải kiểm tuổi và độ chính xác |
| Fused location balanced priority | Ước lượng vị trí không đòi GNSS tối đa | Vẫn cần quyền/đánh giá dữ liệu |
| Continuous high-accuracy updates | Navigation/tracking thực sự cần real-time | Pin cao hơn, quyền và chính sách nền nghiêm ngặt |
| Geofencing theo sự kiện | Phản ứng khi vào/ra khu vực | Không đảm bảo tức thời, vẫn có quyền/chính sách nền |

Với thiết bị dùng **Google Play services**, Fused Location Provider hỗ trợ các lựa chọn như `getCurrentLocation()` và `requestLocationUpdates()`. Một số thiết bị không có Play services; kiến trúc nên có capability/fallback phù hợp thị trường, không giả định SDK này sẵn trên mọi điện thoại Android.

### 8.2. Độ chính xác là yêu cầu sản phẩm, không là mặc định

Nếu chỉ gắn khu vực lớn, **approximate/coarse** có thể đủ. Trên Android 12+, người dùng có thể cấp vị trí gần đúng dù app yêu cầu chính xác; thiết kế phải hoạt động trong trường hợp đó nếu use case cho phép. Nếu không đủ độ chính xác, hiển thị giải thích và cho nhập/chọn vị trí thủ công thay vì tự động xin lại quyền nhiều lần.

### 8.3. Background location là một quyết định riêng

Định vị khi app không visible có ràng buộc permission, execution limits và Google Play policies nghiêm ngặt hơn. Nhu cầu “tự điền địa điểm khi tạo ghi chú” thường **không** cần `ACCESS_BACKGROUND_LOCATION`. Đừng xin chỉ vì “để theo dõi cho ổn định”.

### 8.4. Không lưu mọi tọa độ trung gian

Nếu chỉ cần địa điểm note, có thể lưu **một** địa điểm đã được user xác nhận. Không upload chuỗi `(latitude, longitude, timestamp)` mỗi vài giây. Nếu phải ghi vị trí, cân nhắc làm tròn/phân giải theo UX và giới hạn retention; giảm chính xác không tự làm dữ liệu vô hại, nhưng có thể giảm tác động.

## 9. Cảm biến và camera: lifecycle quyết định lớn

Cảm biến chuyển động thường có tốc độ gửi event cao. Camera preview có thể giữ ISP/GPU/CPU hoạt động. Hai nhóm API đều cần dừng đúng lúc.

### 9.1. SensorManager

Khi dùng `SensorManager.registerListener()`, chọn sampling rate phù hợp; có thể dùng batching khi API và cảm biến hỗ trợ để giảm wakeups. Phải gọi `unregisterListener()` khi không còn cần, ví dụ ở `onPause/onStop` hoặc vòng đời thích hợp với use case.

Không giả định `SENSOR_DELAY_NORMAL` luôn là tần suất Hz cố định trên mọi thiết bị. Nếu yêu cầu sample rate rất cao, còn có quy tắc quyền/giới hạn tùy API level; không mặc định thiết bị nào cũng hỗ trợ.

### 9.2. CameraX

Khi màn chụp ảnh bị đóng, việc unbind camera use cases/bind theo LifecycleOwner là thiết yếu. Đừng tiếp tục analyze mỗi frame khi user đã rời màn, hoặc giữ PreviewView/CameraProvider ở một singleton không có chính sách đóng. Có thể giảm độ phân giải/tốc độ phân tích theo nhu cầu, bỏ frame khi analyzer bận, xử lý trên executor phù hợp.

### 9.3. Độ chính xác và chi phí xử lý

Một thuật toán nhận diện chuyển động 100 lần/giây trong nền thường không cần thiết nếu người học chỉ muốn “tự cuộn ghi chú khi lắc máy” khi màn đang mở. Đặt đúng activation window làm giảm cả pin **và** số dữ liệu hành vi bị thu thập.

## 10. Mạng, đồng bộ offline và WorkManager

Phạm vi của mô-đun Android này dùng **Room làm nguồn sự thật cục bộ** và **WorkManager cho tác vụ nền cần bền vững**. Đây là phương án tốt để tránh polling thủ công bằng Service/coroutine sống vô thời hạn, nhưng không phải cách chạy realtime mọi tích hợp.

### 10.1. Những việc WorkManager phù hợp

- Upload tài liệu/ảnh đã được người dùng lưu vào app-private storage.
- Đồng bộ outbox ghi chú khi có mạng.
- Dọn cache/metadata theo điều kiện phù hợp.
- Thực hiện công việc có thể **trì hoãn**, với retry/backoff và idempotency.

### 10.2. Những việc WorkManager không nên bị ép làm

- Quét BLE “mỗi 2 giây” khi ứng dụng ở nền.
- Lấy vị trí GPS “đúng từng 10 giây” liên tục.
- Giữ camera/microphone mở khi người dùng đã rời tính năng.
- Bảo đảm job chạy đúng một thời điểm tuyệt đối khi hệ thống đang hạn chế.
- Tự mở permission dialog khi Worker không có giao diện foreground.

Periodic WorkManager có **khoảng lặp tối thiểu** theo API (thông thường 15 phút) và **không có thời điểm thực thi chính xác**. Nếu use case cần timing chặt hoặc hoạt động realtime, cần đánh giá API chuyên biệt và các giới hạn Android, không đổi tên polling thành WorkManager là xong.

### 10.3. Constraints và backoff

`NetworkType.CONNECTED`, `requiresBatteryNotLow` và các điều kiện khác giúp scheduler chọn khi chạy phù hợp, nhưng **không miễn chi phí năng lượng** của lần chạy. Tùy việc, có thể dùng `UNMETERED` để tránh dữ liệu di động, nhưng cần cân bằng thời gian chờ và nhu cầu người học. Các ràng buộc có thể làm công việc bị trì hoãn lâu — UI phải thể hiện trạng thái `Pending` thay vì “Đang tải lên ngay”.

### 10.4. Cần phân biệt retry network và trạng thái đợi quyền

Worker đồng bộ ảnh đã chụp **không cần CAMERA permission** để upload file đã lưu; nó cần quyền đọc file thuộc ứng dụng và credential backend đúng account. Khi authorization bị thu hồi, việc retry vô hạn bằng WorkManager không khôi phục quyền. Outbox có thể chuyển `WAITING_AUTH`, còn lỗi network tạm thời mới phù hợp với backoff retry.

## 11. Kiến trúc gợi ý: tính năng tự chọn, kiểm quyền ở ranh giới API

Một tích hợp có thể được tách thành các phần:

~~~mermaid
flowchart TD
  Gesture["Compose: người dùng bật / yêu cầu"] --> VM["ViewModel: FeatureUiState"]
  VM --> Policy["FeaturePolicy: opt-in + account + lifecycle"]
  Policy --> Permission["Android permission / capability gateway"]
  Permission --> Gateway["BLE/Location/Sensor adapter"]
  Gateway --> Filter["Lọc dữ liệu, thời gian, tần suất"]
  Filter --> Repo["Repository: account scope + retention"]
  Repo --> Room["Room: dữ liệu tối thiểu"]
  Room --> WM["WorkManager: sync có điều kiện"]
  Room --> UI["StateFlow -> Compose"]
  VM --> Stop["Dừng/hủy khi người học yêu cầu"]
  Stop --> Gateway
~~~

Đừng để tầng ViewModel trực tiếp giữ `BluetoothLeScanner`, `Activity`, `LocationCallback` hoặc `SensorEventListener` không có quy trình dọn dẹp. Có thể dùng một gateway gắn lifecycle/scope để quản lý API; ViewModel chỉ giữ **trạng thái nghiệp vụ và thời hạn hoạt động**, không giữ quyền đã cấp như sự thật vĩnh viễn.

### 11.1. Những gì nên giữ lâu dài?

| Dữ liệu | Nơi phù hợp | Không nên làm |
|---|---|---|
| “Người học đã bật liên kết BLE” | DataStore/Room **theo user/account** | Coi opt-in là Android permission |
| “Có thể scan ở thời điểm hiện tại” | Tính lại từ system permission, adapter, lifecycle | Lưu `permissionGranted=true` vĩnh viễn |
| Thiết bị **người học đã chọn** | Room, ID app có kiểm soát | Lưu mọi thiết bị nhìn thấy |
| Kết quả scan đang hiện | StateFlow, bộ nhớ ngắn hạn | Upload cả danh sách đến analytics |
| Ghi chú và attachment | Room/app-private, theo account | Giữ dữ liệu chéo A/B |
| Công việc sync | WorkManager/outbox trong Room | Giữ coroutine nền bất tận |
| Thời lượng scan tổng hợp | Telemetry tối thiểu, theo lô | Log raw MAC/GPS khi không cần |

### 11.2. Bắt đầu với feature flag an toàn

Trong pilot, tính năng có thể bật **mặc định tắt**, có công tắc trên màn, giải thích ngắn, nút dừng và kill switch cho lỗi pin. Remote config chỉ nên điều khiển khả năng cung cấp tính năng; **không được tự bật thu thập dữ liệu nhạy cảm trái lựa chọn của người học**.

### 11.3. Không nhầm privacy opt-in với system grant

Người học có thể cấp `BLUETOOTH_SCAN` cho app, nhưng họ vẫn chưa bật “Tự dò phụ kiện”. Ngược lại, toggle sản phẩm đang bật nhưng permission đã bị thu hồi thì app phải dừng/đề nghị cấp lại theo thao tác chủ động. Điều kiện cho phép hoạt động là giao của nhiều điều kiện, không phải một Boolean.

## 12. Kotlin: mô hình capability và trạng thái tích hợp

Thay vì dùng nhiều cờ chồng chéo `isGranted`, `isActive`, `isConnected`, hãy có các trạng thái rõ ý nghĩa:

~~~kotlin
sealed interface NearbyUiState {
    data object Disabled : NearbyUiState
    data object NotSupported : NearbyUiState
    data object PermissionRequired : NearbyUiState
    data object BluetoothOff : NearbyUiState

    data class Scanning(
        val startedAtElapsedMs: Long,
        val devicesFound: Int
    ) : NearbyUiState

    data class Results(
        val devices: List<NearbyDevice>
    ) : NearbyUiState

    data class Failed(
        val reason: String
    ) : NearbyUiState
}

data class NearbyDevice(
    val displayLabel: String,
    val appScopedId: String
)
~~~

Đây là mô hình giao diện. `appScopedId` là mã do tầng adapter/repository kiểm soát, không mặc định copy địa chỉ BLE thô vào UI/analytics. Nếu app cần kết nối chính xác thiết bị đã chọn, tầng kết nối quản lý mapping và quyền riêng tư tương ứng.

### 12.1. Kiểm tra capability thay vì xin quyền vô ích

Một máy không có BLE không thể hoạt động chỉ vì user cấp permission. Kiểm tra `PackageManager.FEATURE_BLUETOOTH_LE`/Bluetooth adapter theo API thích hợp trước khi mời cấp quyền; nếu không có, hiển thị `NotSupported` và phương án khác.

### 12.2. Permission cũng là state động

Khi app được foreground trở lại, user có thể đã thu hồi scan permission hoặc tắt Bluetooth trong Settings. Cần refresh capability từ Android; không lấy `PermissionRequired` hoặc `BluetoothOff` từ snapshot Room như nguồn sự thật bất biến.

### 12.3. Thiết kế gateway để kiểm thử

~~~kotlin
interface NearbyDeviceGateway {
    /** Bắt đầu có hiệu lực trong phạm vi collect. */
    fun scanForSelectedService(): Flow<NearbyDevice>
}

interface NearbyCapability {
    fun isBleSupported(): Boolean
    fun isBluetoothEnabled(): Boolean
    fun hasScanPermission(): Boolean
}
~~~

Những interface trên do ứng dụng tự thiết kế. Test ViewModel bằng fake gateway phát 0/2/10 thiết bị và giả lập bị thu hồi quyền, không cần phát BLE thật cho mọi unit test.

## 13. Kotlin: scan có timeout và dọn tài nguyên

Một adapter Android 12+ dùng BLE scan callback có thể bọc thành `Flow` để **tự stop khi collector bị hủy**. Ví dụ dưới đây tập trung vào giới hạn thời gian và vòng đời:

~~~kotlin
@SuppressLint("MissingPermission")
fun bleScanFlow(
    scanner: BluetoothLeScanner,
    serviceUuid: UUID
): Flow<ScanResult> = callbackFlow {
    val filters = listOf(
        ScanFilter.Builder()
            .setServiceUuid(ParcelUuid(serviceUuid))
            .build()
    )
    val settings = ScanSettings.Builder()
        .setScanMode(ScanSettings.SCAN_MODE_LOW_POWER)
        .build()

    val callback = object : ScanCallback() {
        override fun onScanResult(
            callbackType: Int,
            result: ScanResult
        ) {
            trySend(result)
        }

        override fun onBatchScanResults(
            results: MutableList<ScanResult>
        ) {
            results.forEach { trySend(it) }
        }

        override fun onScanFailed(errorCode: Int) {
            close(IllegalStateException(
                "BLE scan failed: $errorCode"
            ))
        }
    }

    try {
        scanner.startScan(filters, settings, callback)
    } catch (denied: SecurityException) {
        close(denied)
        return@callbackFlow
    } catch (error: RuntimeException) {
        close(error)
        return@callbackFlow
    }

    awaitClose {
        try {
            scanner.stopScan(callback)
        } catch (_: SecurityException) {
            // Quyền có thể bị thu hồi khi đang scan.
        } catch (_: RuntimeException) {
            // Có thể log mã lỗi tổng hợp, không raw device IDs.
        }
    }
}
~~~

Code cần imports Android Bluetooth LE, `android.os.ParcelUuid`, `java.util.UUID`, `kotlinx.coroutines.channels.awaitClose` và Flow. `@SuppressLint("MissingPermission")` **chỉ hợp lý khi caller đã kiểm `BLUETOOTH_SCAN` đúng API level**, đồng thời gateway vẫn xử lý `SecurityException` vì grant có thể bị thu hồi giữa check và use. Không dùng suppression để bỏ qua thiết kế quyền.

### 13.1. Timebox ở tầng dùng

~~~kotlin
suspend fun scanForUpTo12Seconds(
    gateway: NearbyDeviceGateway,
    onFound: (NearbyDevice) -> Unit
) {
    withTimeoutOrNull(12_000L) {
        gateway.scanForSelectedService()
            .collect { device ->
                onFound(device)
            }
    }
}
~~~

Khi hết timeout, collect bị hủy và `awaitClose` gọi `stopScan`, **nếu adapter được triển khai như ví dụ**. Nếu user đóng màn trước, cũng phải hủy scope của collector; không giữ một scan Job trong singleton mà không có owner.

### 13.2. Timeout không phải phép đo pin

Thời gian scan 12 giây là **giới hạn hành vi theo giả định bài**, không phải tuyên bố nó tốn “x mAh”. Để so chi phí scan 12 giây với scan 2 phút cần đo trên thiết bị đích, giữ các biến khác tương đối đồng nhất.

### 13.3. Không phát mọi ScanResult vào Room

`ScanResult` có metadata và định danh có thể nhạy cảm. Chỉ map thành danh sách tối thiểu cho UI; dedupe theo định danh nội bộ và xóa danh sách khi màn đóng. Chỉ lưu mapping của phụ kiện **người học chủ động chọn** nếu nghiệp vụ cần.

### 13.4. Nếu scanner không sẵn hoặc Bluetooth tắt

`BluetoothAdapter.bluetoothLeScanner` có thể trả null khi Bluetooth không bật/thiết bị không hỗ trợ. Không dùng `!!`. Gateway phải báo `BluetoothOff`/`NotSupported` và cho user thao tác trong giao diện Android phù hợp. Permission và trạng thái adapter là hai điều kiện riêng.

## 14. ViewModel: một scan do người học kích hoạt

Một ViewModel có thể quản lý thời gian scan, kết quả và cancellation:

~~~kotlin
class NearbyViewModel(
    private val gateway: NearbyDeviceGateway,
    private val capability: NearbyCapability
) : ViewModel() {
    private val _state =
        MutableStateFlow<NearbyUiState>(
            NearbyUiState.Disabled
        )

    val state: StateFlow<NearbyUiState> =
        _state.asStateFlow()

    private var scanJob: Job? = null

    fun onScanClicked() {
        scanJob?.cancel()

        if (!capability.isBleSupported()) {
            _state.value = NearbyUiState.NotSupported
            return
        }

        if (!capability.hasScanPermission()) {
            _state.value = NearbyUiState.PermissionRequired
            return
        }

        if (!capability.isBluetoothEnabled()) {
            _state.value = NearbyUiState.BluetoothOff
            return
        }

        scanJob = viewModelScope.launch {
            val found = linkedMapOf<String, NearbyDevice>()
            _state.value = NearbyUiState.Scanning(
                startedAtElapsedMs = SystemClock.elapsedRealtime(),
                devicesFound = 0
            )

            try {
                withTimeoutOrNull(12_000L) {
                    gateway.scanForSelectedService()
                        .collect { device ->
                            found[device.appScopedId] = device
                            _state.value = NearbyUiState.Scanning(
                                startedAtElapsedMs =
                                    SystemClock.elapsedRealtime(),
                                devicesFound = found.size
                            )
                        }
                }
                _state.value = NearbyUiState.Results(
                    found.values.toList()
                )
            } catch (cancelled: CancellationException) {
                throw cancelled
            } catch (_: SecurityException) {
                _state.value = NearbyUiState.PermissionRequired
            } catch (_: Exception) {
                _state.value = NearbyUiState.Failed(
                    "Không quét được phụ kiện"
                )
            }
        }
    }

    fun stopScanning() {
        scanJob?.cancel()
        scanJob = null
        _state.value = NearbyUiState.Disabled
    }

    override fun onCleared() {
        stopScanning()
    }
}
~~~

Đây là ví dụ cấp ứng dụng, cần imports `ViewModel`, `viewModelScope`, `SystemClock`, Flow/coroutines. `catch (_: Exception)` ở đây phục vụ UI fallback sau khi rethrow cancellation; production nên phân loại scanner unavailable, permission revoked và internal failure, không nuốt mọi lỗi logic vào “không quét được”.

### 14.1. Chú ý race sau khi stop

Một lần `onScanClicked` khác có thể bắt đầu scan mới ngay khi coroutine cũ đang hoàn tất. Nếu kết quả cũ cập nhật UI muộn, có thể ghi đè Results mới. Một thiết kế production nên dùng **generation/requestId** hoặc `flatMapLatest`/structured concurrency để chỉ commit state của lượt scan hiện hành. `scanJob?.cancel()` là bước đầu, không thay thế guard chống kết quả đến sai thứ tự.

### 14.2. `onCleared` không đủ cho việc dừng ở background

Một ViewModel có thể còn sống khi Activity vào nền, nên scan vẫn chạy nếu chỉ dừng ở `onCleared`. Với tính năng **chỉ hoạt động khi màn kết nối hiển thị**, cần gọi `stopScanning()` khi màn/lifecycle không còn visible.

## 15. Compose: opt-in rõ, dừng khi màn không còn visible

Ví dụ Composable quan sát state và dừng quét khi màn đi vào `ON_STOP`:

~~~kotlin
@Composable
fun NearbyDeviceRoute(
    viewModel: NearbyViewModel
) {
    val lifecycleOwner = LocalLifecycleOwner.current
    val state by viewModel.state.collectAsStateWithLifecycle()

    DisposableEffect(lifecycleOwner, viewModel) {
        val observer = LifecycleEventObserver { _, event ->
            if (event == Lifecycle.Event.ON_STOP) {
                viewModel.stopScanning()
            }
        }

        lifecycleOwner.lifecycle.addObserver(observer)
        onDispose {
            lifecycleOwner.lifecycle.removeObserver(observer)
            viewModel.stopScanning()
        }
    }

    Column {
        Text(
            "Chỉ tìm phụ kiện khi bạn nhấn Quét. " +
                "Việc quét sẽ dừng khi đóng màn."
        )

        when (val s = state) {
            NearbyUiState.Disabled ->
                Text("Chưa quét")
            NearbyUiState.NotSupported ->
                Text("Thiết bị không hỗ trợ BLE")
            NearbyUiState.PermissionRequired ->
                Text("Cần quyền quét thiết bị gần đây")
            NearbyUiState.BluetoothOff ->
                Text("Bluetooth đang tắt")
            is NearbyUiState.Scanning ->
                Text("Đang tìm: ${s.devicesFound} thiết bị")
            is NearbyUiState.Results ->
                Text("Đã tìm: ${s.devices.size} thiết bị")
            is NearbyUiState.Failed ->
                Text(s.reason)
        }

        Button(onClick = viewModel::onScanClicked) {
            Text("Quét phụ kiện")
        }

        Button(onClick = viewModel::stopScanning) {
            Text("Dừng quét")
        }
    }
}
~~~

Cần imports Compose Material3, `LocalLifecycleOwner`, lifecycle-compose và ViewModel; `Text("...${...}")` là Kotlin string interpolation ở mã nguồn. Trong ứng dụng thật, khi `PermissionRequired` người học cần một action yêu cầu permission bằng Activity Result API từ UI, không chỉ hiển thị text. Đặt giới hạn thời gian trong ViewModel và dừng theo lifecycle là **hai lớp bảo vệ**.

### 15.1. Không tự bật BLE khi màn được compose

`onScanClicked()` chỉ gọi từ button. Nếu permission bị từ chối, có thể cho nhập mã phụ kiện/QR. Không gọi `launcher.launch(BLUETOOTH_SCAN)` từ body Composable; user nên hiểu vì sao ứng dụng cần quyền.

### 15.2. Cẩn trọng với nhiều màn cùng dùng ViewModel

Nếu ViewModel được share trong navigation graph rộng, một màn bị Dispose có thể dừng scan do màn khác vừa bắt đầu. Cần xác định **owner of operation** và scope nhất quán. Ví dụ phù hợp khi NearbyDeviceRoute là owner duy nhất của lượt scan.

### 15.3. Nếu thực sự cần scan ở nền

Đó là **một thiết kế khác**: mô tả lý do cần nền, quyền và loại foreground service/API được Android cho phép, notification/UX, độ trễ, giới hạn pin và thử nghiệm. Không sửa đoạn trên bằng cách xóa `stopScanning()` trong lifecycle rồi mặc định tính năng sẽ chạy ổn ở background.

## 16. Location một lần: đừng đổi yêu cầu geotag thành tracking

Đối với mục tiêu “Thêm vị trí cho note khi nhấn nút”, kiến trúc có thể dùng `FusedLocationProviderClient.getCurrentLocation()` nếu ứng dụng dùng Google Play services:

~~~kotlin
suspend fun requestOneLocation(
    client: FusedLocationProviderClient,
    cancellationSource: CancellationTokenSource
): Location? {
    val request = CurrentLocationRequest.Builder()
        .setPriority(
            Priority.PRIORITY_BALANCED_POWER_ACCURACY
        )
        .setMaxUpdateAgeMillis(2L * 60_000L)
        .build()

    // Minh họa dùng kotlinx-coroutines-play-services.
    return client.getCurrentLocation(
        request,
        cancellationSource.token
    ).await()
}
~~~

Ví dụ cần imports Google Play services location/tasks, `kotlinx.coroutines.tasks.await`, `android.location.Location` và quyền Android phù hợp được **kiểm tra trước khi gọi**. Dự án cần cancel `CancellationTokenSource` khi coroutine/hành động không còn hợp lệ (hoặc dùng cơ chế hủy liên kết phù hợp). `getCurrentLocation` có thể trả null; `maxUpdateAgeMillis` cho phép vị trí cached tới 2 phút theo **chính sách ví dụ**, không bảo đảm độ chính xác. Thời gian và priority phải được sản phẩm quyết định theo nhu cầu.

### 16.1. Lựa chọn vị trí gần đúng

Nếu user chỉ cho approximate, `Location.accuracy` và độ chính xác thực có thể không đạt yêu cầu gắn vị trí cụ thể. Hãy cho người học thấy vị trí đề xuất và **xác nhận hoặc sửa tay**. Không xin Precise chỉ để “cho đúng” nếu người học chỉ muốn tên khu vực.

### 16.2. Không tự đồng bộ lịch sử di chuyển

Sau khi user chọn địa điểm note, lưu **một** location/label đã xác nhận theo account/note. Không gửi các bản `Location` trung gian lên backend để “debug”. Nếu server không cần raw coordinate, có thể chỉ đồng bộ nhãn địa điểm người học chọn.

### 16.3. Location update theo sự kiện cũng cần đo

Geofencing hoặc passive updates có thể tiết kiệm hơn continuous high accuracy trong một số bài toán, nhưng không có bảo đảm “miễn phí pin” và phụ thuộc thiết bị/Play services/background limits. Nếu user story không cần phát hiện khi app đóng, đừng thêm geofence chỉ vì API có sẵn.

## 17. Kotlin: WorkManager đồng bộ có điều kiện, không giữ radio liên tục

Khi phụ kiện đã được người học chọn hoặc location đã được xác nhận và ghi vào Room, một Worker có thể **đồng bộ thay đổi nghiệp vụ**:

~~~kotlin
fun enqueueSyncWhenAppropriate(
    workManager: WorkManager,
    accountKey: String
) {
    val constraints = Constraints.Builder()
        .setRequiredNetworkType(NetworkType.CONNECTED)
        .setRequiresBatteryNotLow(true)
        .build()

    val request =
        OneTimeWorkRequestBuilder<SyncStudyNotesWorker>()
            .setConstraints(constraints)
            .setBackoffCriteria(
                BackoffPolicy.EXPONENTIAL,
                10,
                TimeUnit.MINUTES
            )
            .setInputData(
                workDataOf("account_key" to accountKey)
            )
            .build()

    workManager.enqueueUniqueWork(
        "notes-sync:$accountKey",
        ExistingWorkPolicy.KEEP,
        request
    )
}
~~~

Đây là ví dụ cơ bản: `SyncStudyNotesWorker` do ứng dụng tạo; `accountKey` nên là khóa app-scoped không mang bí mật và được xử lý cẩn thận vì WorkManager name/Data có thể xuất hiện trong chẩn đoán. `KEEP` có nghĩa request mới có thể không được thêm nếu một work cùng tên đang chờ/chạy; thiết kế repository/outbox phải bảo đảm work hiện tại nhìn thấy các thay đổi mới, hoặc có cơ chế enqueue tiếp phù hợp. **Không** coi đoạn code trên là một scheduler đảm bảo mọi cập nhật sẽ được upload ngay.

### 17.1. Đừng upload từ ScanCallback

Trong callback BLE, lưu tạm kết quả đã lọc ở memory; khi user chọn phụ kiện, commit bản ghi đúng account/note vào Room. Worker upload **thay đổi được user chọn** theo API contract và idempotency key, không upload toàn bộ danh sách thiết bị lân cận.

### 17.2. Đừng dùng WorkManager để khởi chạy permission dialog

Worker chạy khi không có UI foreground. Nó không thể tự tương tác xin `BLUETOOTH_SCAN` hoặc location runtime permission theo cách màn Compose làm. Nếu quyền thiếu hoặc user tắt feature, worker báo trạng thái phù hợp (chờ người dùng, không gửi dữ liệu) thay vì tạo vòng retry vô hạn.

### 17.3. BatteryNotLow có ưu và nhược

Hoãn sync khi pin thấp có thể hữu ích với tác vụ không gấp, nhưng đồng bộ nháp quan trọng cũng có thể bị chờ lâu. Cần quyết định **độ khẩn cấp**: một nút người học bấm “Đồng bộ ngay” có thể dùng luồng khác/constraint khác phù hợp chính sách, không áp một bộ constraints cứng cho mọi nghiệp vụ.

## 18. Phác thảo kế hoạch đo pin có đối chứng

Không đo “trước/sau” trong điều kiện tùy ý rồi lấy chênh lệch phần trăm pin làm kết luận. Thử nghiệm phải mô tả **baseline**, **biến được giữ ổn định**, **bài thao tác**, **phép đo** và **độ không chắc chắn**.

### 18.1. Ba biến thể cần so sánh

| Biến thể | Hành vi | Câu hỏi |
|---|---|---|
| **Baseline** | Ứng dụng ghi chú không dùng BLE/location | Mức năng lượng nền của cùng kịch bản |
| **A — On-demand** | Scan BLE 12 giây khi user chọn; location một lần | Chi phí của phương án đề xuất tiết kiệm |
| **B — Continuous** | Scan BLE/định vị liên tục theo đề xuất ban đầu | Chi phí và rủi ro của phương án thường trực |

Không trộn A và B trong một run; đặt lại trạng thái thiết bị, lượng dữ liệu, account và network khi có thể. Đối với location, nên làm thêm các run riêng cho **one-shot** và **continuous** để biết nguồn chi phí nào góp phần vào kết quả.

### 18.2. Các yếu tố cần ghi trong biên bản

- Mẫu máy, SoC/chip Bluetooth, Android version, target SDK.
- Tình trạng pin, nhiệt độ máy, chế độ tiết kiệm pin, trạng thái sạc.
- Độ sáng màn hình, thời gian màn bật, network type và chất lượng sóng.
- Mật độ BLE devices quanh vùng test và độ mạnh tín hiệu.
- Mức độ chính xác location, vị trí trong nhà/ngoài trời, khả năng bắt GNSS.
- Các app đang chạy nền và trạng thái hệ thống.
- Thời gian test, số lượt scan, số callback, bytes upload.
- Permission, opt-in, lifecycle và chế độ foreground/background.
- Số lần lặp, phương pháp so sánh, sự dao động.

Độ sáng màn hình và nhiệt độ có thể làm nhiễu lớn; vì vậy chỉ nhìn “pin giảm 2% sau 30 phút” không đủ kết luận tính năng BLE là nguyên nhân.

### 18.3. Công cụ đo/quan sát

| Công cụ | Dùng để | Giới hạn cần hiểu |
|---|---|---|
| **Android Studio Power Profiler** trên thiết bị hỗ trợ | Quan sát tiêu thụ năng lượng và thành phần theo công cụ | Phụ thuộc phần cứng/hệ điều hành, không máy nào cũng cung cấp rail data |
| **Perfetto/System Trace** | Thấy CPU scheduling, wakelocks/timeline tương ứng khi trace cấu hình phù hợp | Trace không mặc định cho chính xác mAh của một feature |
| **`adb shell dumpsys batterystats`** | Thống kê pin/wakelocks/network theo hệ thống và UID | Attribution/đơn vị/độ chi tiết khác theo thiết bị, không phải wattmeter |
| **Android vitals / Play Console** | Quan sát chỉ số pin/wakelock và ảnh hưởng trên người dùng thực | Dữ liệu tổng hợp, có độ trễ, chịu ngưỡng/định nghĩa hệ thống |
| **BatteryManager** | Trạng thái pin/charge/current khi phần cứng hỗ trợ | Không phải phép đo trực tiếp chính xác chi phí riêng BLE |
| **Bộ đo điện ngoài** trong phòng lab | Đo dòng/điện áp tổng theo thiết lập phù hợp | Cần thiết bị, hiệu chỉnh và kiểm soát màn/radio |

Đừng khẳng định BatteryManager có thể trả “số mAh của lần scan BLE”. Nó cung cấp những chỉ số phần cứng hỗ trợ và cần hiểu cách lấy mẫu, giá trị unsupported, mức pin tổng thiết bị.

### 18.4. Lặp và đảo thứ tự

Có thể chạy chuỗi A/B/B/A hoặc randomize/counterbalance, dành thời gian để nhiệt độ và trạng thái radio tương đối ổn định. Chạy nhiều lượt hơn nếu kết quả biến thiên lớn; không vẽ một thống kê có vẻ chính xác khi chỉ có một mẫu.

### 18.5. Kết quả nên bao gồm UX

Một phương án tiết kiệm pin nhưng phải chờ 45 giây để tìm phụ kiện có thể không đạt nhu cầu. Đo thêm **thời gian tìm đúng thiết bị**, **tỷ lệ tìm được**, **lỗi khi Bluetooth tắt**, **tỷ lệ user dùng fallback**, **thời gian thao tác thành công** và **số request permission bị từ chối** — ở mức tổng hợp, tránh thu thập nhận dạng thiết bị không cần thiết.

## 19. Đặt ngân sách pin và tiêu chí quyết định

Dưới đây là **dữ liệu giả định để luyện tính toán**, không phải benchmark Android thực tế:

| Phiên đo 30 phút, cùng cấu hình giả định | Pin giảm (điểm % dung lượng hiển thị) |
|---|---:|
| Baseline: chỉ đọc ghi chú | 0,8 |
| Tích hợp A: quét khi mở màn, giới hạn 12 giây | 1,0 |
| Tích hợp B: scan liên tục trong phiên | 2,0 |

Chênh lệch thô so với baseline:

- A: `1,0 - 0,8 = 0,2` **điểm phần trăm pin trong 30 phút**.
- B: `2,0 - 0,8 = 1,2` **điểm phần trăm pin trong 30 phút**.
- B cao hơn A: `2,0 - 1,0 = 1,0` **điểm phần trăm pin trong 30 phút**.

Không gọi 0,2% là “0,2 mAh”; phần trăm pin hiển thị, điểm phần trăm và điện lượng là đơn vị khác nhau. Cũng không cộng/chuyển tuyến tính thành “mỗi ngày tốn 24×” nếu chưa đo hành vi nền, hệ thống và số lần dùng thực.

### 19.1. Tiêu chí pilot giả định

Đội sản phẩm có thể đặt một ngưỡng **giả định riêng cho StudyNotes**, ví dụ:

- Người học **chỉ bật quét khi chủ động chọn thiết bị**.
- Scan dừng sau tối đa 12 giây hoặc khi rời màn.
- Tỷ lệ liên kết phụ kiện thành công đạt mục tiêu sản phẩm đã định nghĩa.
- Chênh lệch pin với baseline nằm trong ngân sách định trước **trên các thiết bị đại diện**, có khoảng dao động được báo cáo.
- Không có quét nền ngoài opt-in/cơ chế được phê duyệt.
- Không lưu/upload identifiers của thiết bị không được người học chọn.
- Có nút tắt và phương án fallback hoạt động khi từ chối permission.

Các ngưỡng thực tế phải được Prime/đội sản phẩm xác định theo yêu cầu, không lấy những ngưỡng ví dụ trên làm chuẩn Google Play hay Android.

### 19.2. Không dùng điểm trung bình che vấn đề đuôi dài

Nếu phần lớn thiết bị chạy ổn nhưng một số máy pin giảm mạnh hoặc nóng khi quét trong mật độ BLE cao, rollout vẫn rủi ro. Báo cáo nên có kết quả theo nhóm thiết bị/API và phần trăm trường hợp bất thường, không chỉ một giá trị trung bình.

### 19.3. Dùng feature flag để rollback

Khi phát hiện tình trạng scan không dừng hoặc permission/privacy issue, cần có khả năng tắt tính năng ở bản phát hành mà không làm mất note. Remote kill switch phải **giảm** hành vi thu thập; không được bật lại thu thập dữ liệu khi user đã opt out.

## 20. Đánh giá tác động quyền riêng tư trước khi thử nghiệm

Một **Privacy Impact Assessment (PIA)** ở mức tính năng không nhất thiết phải là tài liệu pháp lý dài. Với tích hợp mới, tối thiểu cần mô tả các luồng dữ liệu và rủi ro có thể kiểm chứng.

Ví dụ đánh giá hai đề xuất của `StudyNotes`:

| Câu hỏi | BLE liên kết phụ kiện | Geotag ghi chú |
|---|---|---|
| Giá trị người dùng | Chọn phụ kiện ở gần | Gắn nơi tạo ghi chú |
| Dữ liệu thô có thể thấy | BLE address/advertisement/RSSI/timestamp | Latitude/longitude, accuracy, timestamp |
| Dữ liệu **cần giữ** | Chỉ phụ kiện đã chọn và loại kết nối | Một địa điểm được user xác nhận |
| Thu thập lúc nào? | Khi mở màn liên kết và bấm Quét | Khi bấm Thêm vị trí |
| Có thể suy ra gì? | Sự hiện diện, thiết bị thường đi cùng | Nhà, nơi làm việc, lịch di chuyển |
| Có cần đưa lên server? | Chỉ mapping nếu muốn đồng bộ giữa thiết bị, có consent | Chỉ geotag note nếu tính năng sync được bật |
| Có phương án ít xâm nhập? | QR/NFC/manual code | Nhập tên địa điểm/chọn map pin |
| Xóa thế nào? | Bỏ liên kết, dọn mapping/cache/backup theo policy | Xóa địa điểm khỏi note và server theo policy |
| Rủi ro khi logout A/login B | Lộ phụ kiện A sang B | Lộ vị trí của note A sang B |
| Quyết định sơ bộ | Pilot on-demand scan | Ưu tiên one-shot/user-confirmed |

### 20.1. Lập sơ đồ đe dọa đơn giản

**Nguồn rủi ro không chỉ là kẻ tấn công:** có thể là bug UI, SDK analytics nhận metadata ngoài dự kiến, logcat, backup, truy vấn Room thiếu account filter hoặc một Worker chạy sau khi user đã logout.

Với mỗi loại dữ liệu, liệt kê:

1. **Tài sản:** raw GPS, BLE identifiers, liên kết note–device.
2. **Đối tượng có thể tiếp cận:** app UI, app khác, SDK, nhân viên vận hành, backend.
3. **Điểm vào:** permission callback, scan callback, BLE advertisement, push, API response.
4. **Sai hỏng:** thu thập ngoài opt-in, lưu quá lâu, trộn account, gửi plaintext/log, không xóa.
5. **Kiểm soát:** owner checks, data minimization, encryption theo threat model, retention, audit, revoke.
6. **Bằng chứng kiểm thử:** unit/instrumented/backend deletion tests, telemetry không chứa raw IDs.

### 20.2. “Không lưu raw” không đồng nghĩa “không có dữ liệu cá nhân”

Nếu ứng dụng băm một BLE MAC rồi gửi hash ổn định lên server, hash đó vẫn có thể là **định danh có khả năng liên kết** theo thời gian. Băm không tự đảm bảo ẩn danh. Tốt hơn là **không thu thập identifier ngoài nhu cầu**, dùng mã ngẫu nhiên app-scoped khi cần và giới hạn thời gian lưu.

### 20.3. Dữ liệu suy ra cũng cần minh bạch

Một ứng dụng chỉ lưu “phụ kiện X xuất hiện gần lúc 8 giờ mỗi sáng” có thể gián tiếp tiết lộ thói quen hiện diện. Khi đánh giá quyền riêng tư, cần xét **inference** từ chuỗi sự kiện, không chỉ xem chuỗi byte có chứa chữ “location” không.

### 20.4. Định nghĩa mục đích sử dụng mới cần quyết định lại

Grant BLE/location để gắn note không phải giấy phép dùng cùng dữ liệu để quảng cáo, chấm điểm hoạt động người học hoặc chia sẻ với bên thứ ba. Nếu sản phẩm đổi mục đích, cần đánh giá lại disclosure, legal basis/consent phù hợp và điều khiển quyền.

## 21. Opt-in, kiểm soát và lưu giữ dữ liệu

Để người học kiểm soát, tính năng nên có:

- **Lời giải thích ngay cạnh thao tác:** ví dụ “Chỉ quét phụ kiện khi bạn mở màn này và nhấn Quét”.
- **Nút bắt đầu/dừng** rõ ràng.
- **Thời lượng giới hạn** trên màn (ví dụ 12 giây) và không tự scan lại sau khi app mở lại nếu không có ý định mới.
- **Thông báo quyền tối thiểu** trước runtime permission.
- **Trạng thái khi denied:** vẫn dùng editor, có manual input/QR khi khả thi.
- **Tùy chọn gỡ liên kết/xóa vị trí** và quản lý dữ liệu đã sync.
- **Giải thích lưu giữ:** local/server, có backup hay không, ai có quyền.
- **Cách rút lại:** tắt tính năng phải dừng các hoạt động thu thập mới; các dữ liệu đã lưu xử lý theo retention/deletion policy đã công bố.

### 21.1. Tách ba trạng thái

| Trạng thái | Ví dụ | Nguồn |
|---|---|---|
| **User opt-in** | “Cho phép tìm phụ kiện khi tôi nhấn Quét” | DataStore/Room + UI |
| **Android permission** | `BLUETOOTH_SCAN` đang được cấp | Hệ điều hành, kiểm trước API |
| **Active operation** | Scan đang chạy và có timeout | Gateway + lifecycle |

Nếu opt-in vẫn bật nhưng permission bị user thu hồi, app phải dừng hoạt động và hiển thị action hợp lý. Nếu permission vẫn Granted nhưng user tắt feature, **không được tiếp tục quét** chỉ vì hệ điều hành không cấm.

### 21.2. Xóa không chỉ là ẩn khỏi Compose

Khi user xóa geotag khỏi ghi chú, phải xem:

- Room row/attachment có còn dữ liệu raw không?
- Outbox có một command cũ chuẩn bị upload lại vị trí không?
- Cache/background retry có thể phục hồi dữ liệu bị xóa không?
- Backend có xóa/xử lý tombstone theo idempotency và quyền không?
- Backup/analytics/crash reports có vô tình chứa tọa độ không?
- Lịch lưu giữ và quyền xóa có cần thông báo rõ không?

Không tuyên bố “đã xóa hoàn toàn ở mọi nơi” khi mới xóa text trên UI. Việc xóa trên backend và backup phải theo contract và chính sách retention công bố.

### 21.3. Quyền Android không thay thế xác thực tài khoản

Ngay cả khi app được quyền BLE, account B không có quyền đọc metadata phụ kiện A. Room DAO, StateFlow, Worker và API server phải scope theo `accountId`/session epoch. Sau logout, không để callback scan cũ điền vào ghi chú tài khoản mới.

### 21.4. Thực hành tiết kiệm bộ nhớ cũng hỗ trợ riêng tư

Xóa danh sách scan sau khi màn đóng giúp giảm dữ liệu nhạy cảm không cần giữ **và** giảm memory footprint. Chỉ lưu một bản tổng hợp số thiết bị phát hiện cũng giảm khối lượng I/O/network để thu thập metrics.

## 22. Telemetry vừa đủ để đánh giá, không tạo giám sát mới

Đo lường tính năng không nên phá mục tiêu giảm thu thập dữ liệu.

Một mẫu event nội bộ **không mang raw BLE/GPS identifiers**:

~~~kotlin
data class FeatureMeasure(
    val feature: String,
    val mode: String,
    val durationMs: Long,
    val success: Boolean,
    val errorCode: String?,
    val outputCount: Int
)
~~~

Ví dụ một lượt scan:

~~~kotlin
val metric = FeatureMeasure(
    feature = "nearby_device_picker",
    mode = "on_demand",
    durationMs = elapsedMs,
    success = linkedDeviceFound,
    errorCode = failureCategory,
    outputCount = visibleDeviceCount
)
~~~

**Đừng** thêm `device.address`, `location.latitude/longitude` hoặc nội dung ghi chú vào telemetry chỉ để giải thích lỗi. Ngay cả `outputCount` và `durationMs` có thể tiết lộ hành vi trong một số ngữ cảnh, nên đánh giá retention/aggregation và disclosure tương ứng.

### 22.1. Các chỉ số gợi ý

| Loại | Metric | Lưu ý |
|---|---|---|
| **UX** | Tỷ lệ người học mở màn và chọn được phụ kiện | Không cần BLE MAC |
| **Latency** | Thời gian từ bấm Quét tới thiết bị được chọn | Loại bỏ outlier bằng phương pháp công bố |
| **Reliability** | Scan failed, location unavailable, permission denied theo nhóm API | Không ghi tên thiết bị/tọa độ |
| **Energy proxy** | Thời lượng scan, số lần scan, bytes sync, số wakeups khi đo test | Proxy ≠ mAh trực tiếp |
| **Privacy** | Số permission cần xin, số toggles bật/tắt, dữ liệu còn sau logout | Cần thiết kế thống kê không xâm nhập |
| **Performance** | App CPU time, jank khi nhiều callbacks, memory use | Đo dưới tải đại diện |
| **Battery** | Chênh lệch tiêu thụ điện theo công cụ/thiết bị được hỗ trợ | Phải có baseline, mô tả nhiễu |

### 22.2. Không tự tạo một SDK thu thập dữ liệu riêng để đo mọi thứ

Nếu thêm SDK analytics bên thứ ba, nó có thể tăng network/wakeups và mở rộng luồng dữ liệu cá nhân. Đánh giá SDK đó như **một tích hợp mới**: dữ liệu gửi đi, quyền, retention, mục đích và đóng góp năng lượng. Ưu tiên công cụ local và thống kê tổng hợp trong giai đoạn thử nghiệm kỹ thuật khi đủ.

### 22.3. Không coi tổng scan duration là mức tiêu thụ pin

Hai lần scan 12 giây có thể khác chi phí nếu mật độ thiết bị, radio state, chipset và công việc nền khác nhau. Duration giúp giải thích, **không** thay phép đo năng lượng.

## 23. Mẫu phiếu quyết định tích hợp

Một bảng cho phép đội so sánh phương án thay vì bàn luận cảm tính:

| Tiêu chí | Trọng số ví dụ | Phương án quét on-demand | Quét liên tục |
|---|---:|---:|---:|
| Giá trị khi người học dùng tính năng | 25% | 4/5 | 5/5 |
| Dễ thực hiện/độ tin cậy | 20% | 4/5 | 3/5 |
| Pin: điểm **cao là tiết kiệm hơn** | 20% | 4/5 | 1/5 |
| Quyền riêng tư: điểm **cao là ít xâm nhập hơn** | 25% | 4/5 | 1/5 |
| Bảo trì/hạn chế Android nền | 10% | 4/5 | 1/5 |

**Chỉ số minh họa** tính theo tổng trọng số:

\[
S = 0.25V + 0.20R + 0.20E + 0.25P + 0.10M
\]

Với điểm ví dụ:

- On-demand: `0,25×4 + 0,20×4 + 0,20×4 + 0,25×4 + 0,10×4 = 4,0/5`.
- Continuous: `0,25×5 + 0,20×3 + 0,20×1 + 0,25×1 + 0,10×1 = 2,4/5`.

Điểm số và trọng số chỉ là **phương tiện thảo luận giả định**. Không dùng nó để hợp thức hóa việc vi phạm một nguyên tắc bảo mật. Nếu một phương án không có cơ sở quyền, không hỗ trợ từ chối hoặc trái chính sách/giới hạn hệ điều hành, nó phải bị **chặn bởi cổng bắt buộc**, dù điểm giá trị cao.

### 23.1. Những cổng bắt buộc trước khi tính điểm

1. Có user story thật và lý do cần tích hợp.
2. Permission và dữ liệu phù hợp mục đích, có UX minh bạch.
3. Không có hành vi thu thập nền trái lựa chọn của người dùng.
4. Có cơ chế dừng, hủy và dọn dữ liệu.
5. Có account isolation, quyền backend và chính sách retention.
6. Có kế hoạch đo và kiểm thử trên thiết bị.
7. Có fallback nếu API không hỗ trợ/quyền bị từ chối.

### 23.2. Go / Pilot / Redesign / No-go

- **Go:** mục đích rõ, phương án ít xâm nhập, test trên thiết bị đạt ngưỡng đã đặt, chính sách dữ liệu và rollback sẵn sàng.
- **Pilot:** còn chưa chắc về pin/latency trên một số thiết bị; rollout nhỏ, opt-in, telemetry tối thiểu.
- **Redesign:** tính năng cần thiết nhưng đang polling quá dày hoặc thu thập thừa; sửa trước khi tiếp tục.
- **No-go:** giá trị thấp hoặc không chứng minh được việc truy cập vị trí/thiết bị nền là cần thiết, không đạt cổng bảo mật/quyền riêng tư.

### 23.3. Không thay năng lực điều tra bằng một chỉ số

Nếu phương án on-demand có điểm cao nhưng trên thiết bị dùng phổ biến nhất scan thường xuyên không phát hiện phụ kiện, phải quay lại thiết kế: tăng timeout có giới hạn, sửa filter, cung cấp QR/manual hoặc thay công nghệ; không chỉ dựa vào tổng điểm.

## 24. Các tình huống lỗi cần tính trước khi rollout

### 24.1. Permission bị từ chối hoặc thu hồi

Nếu BLE/location permission bị từ chối, UI không được tiếp tục thao tác và không được gọi API bằng grant cũ được lưu trong DataStore. Cung cấp fallback. Khi permission bị thu hồi trong lúc scan, gateway phải dừng/đóng tài nguyên và cập nhật trạng thái; Android có thể kết thúc process trong một số trường hợp, vì vậy cold start cũng phải recheck.

### 24.2. Bluetooth bị tắt hoặc phần cứng không hỗ trợ

Có permission không đồng nghĩa adapter đang bật. Kiểm trạng thái hardware/capabilities và đưa thông điệp dễ hiểu. Không yêu cầu người dùng cấp thêm quyền không liên quan để “sửa” một thiết bị không có BLE.

### 24.3. Mạng yếu, ứng dụng offline

Scan phụ kiện local có thể tiếp tục nếu không cần backend; đồng bộ lựa chọn để sau qua Room/outbox. Không block UI chờ upload, không gửi lại liên tục khi mất mạng. WorkManager chạy khi đủ điều kiện, nhưng không có ETA tuyệt đối.

### 24.4. App vào background hoặc người học tắt màn

Với design on-demand chỉ dành cho màn visible, scan phải dừng. Nếu app bị dừng đột ngột không kịp callback, Android giải phóng tài nguyên ở mức process; khi user mở lại không được tự resume scan trừ khi có chính sách và thao tác mới rõ ràng.

### 24.5. Người học logout hoặc đổi tài khoản

Nếu account A đã quét/chọn phụ kiện trong khi account B đăng nhập, callback hoặc Worker cũ phải check owner/session epoch trước khi ghi metadata. Không gắn device đã chọn của A vào note B có cùng noteId.

### 24.6. Kết quả vị trí đến muộn

Một request `getCurrentLocation` có thể hoàn tất sau khi người học đã rời ghi chú. Dùng cancellation/generation và check note owner; không tự ghi location vào ghi chú đang hiển thị khác. Một location có timestamp cũ cũng cần kiểm tuổi/accuracy trước khi đề xuất.

### 24.7. Dữ liệu bị xóa nhưng outbox vẫn còn

Một lệnh sync cũ có thể chứa geotag đã được user xóa. Repository cần thiết kế tombstone/revision và xử lý ACK theo đúng command, để không resurrect dữ liệu. Không upload “để cho kịp” trước khi áp quyết định xóa mới nhất của user.

### 24.8. Thiết bị khác biệt mạnh

BLE scanners, GNSS, sensor batching và power measurement có thể khác theo phần cứng/hãng. Cần log lỗi **được phân loại** và test trên nhóm thiết bị đại diện. Không giới thiệu một feature “tiết kiệm pin trên mọi Android” chỉ vì nó chạy tốt trên một emulator.

## 25. Unit tests cho cổng bảo vệ và vòng đời

Tách quyết định có được bắt đầu quét khỏi Android framework để test nhanh:

~~~kotlin
data class ScanEligibility(
    val userOptedIn: Boolean,
    val screenVisible: Boolean,
    val permissionGranted: Boolean,
    val bleSupported: Boolean,
    val bluetoothEnabled: Boolean,
    val ownerMatches: Boolean
)

fun mayStartNearbyScan(s: ScanEligibility): Boolean =
    s.userOptedIn &&
        s.screenVisible &&
        s.permissionGranted &&
        s.bleSupported &&
        s.bluetoothEnabled &&
        s.ownerMatches
~~~

Hàm này **chỉ quyết định logic UI/gateway trước scan**. Ở ranh giới API vẫn phải kiểm permission thật và bắt `SecurityException`/lỗi thiết bị, vì trạng thái có thể đổi sau khi hàm trả true.

### 25.1. Test không tự chạy chỉ vì permission được cấp

~~~kotlin
@Test
fun grantedPermissionDoesNotOverrideOptOut() {
    val eligible = ScanEligibility(
        userOptedIn = false,
        screenVisible = true,
        permissionGranted = true,
        bleSupported = true,
        bluetoothEnabled = true,
        ownerMatches = true
    )

    assertFalse(mayStartNearbyScan(eligible))
}
~~~

### 25.2. Test quét phải dừng khi màn đóng

~~~text
Given:
  User opt-in, screen visible, permission Granted.
  NearbyGateway fake báo startScan được gọi một lần.
When:
  Screen nhận ON_STOP hoặc ViewModel.stopScanning().
Then:
  Collector bị hủy.
  Fake gateway nhận stop/close.
  Không tiếp tục cập nhật danh sách thiết bị.
  Không phát sinh một request scan mới khi Activity recreate.
~~~

Test này quan trọng hơn việc chỉ xem ViewModel chuyển `Disabled`: phải bảo đảm **tài nguyên thật được dừng**.

### 25.3. Test quyền bị thu hồi sau check

~~~text
Given:
  ScanEligibility=true.
When:
  AndroidBLEGateway.startScan ném SecurityException.
Then:
  UI hiển thị PermissionRequired.
  Không crash, không retry scan mù.
  Các ghi chú Room vẫn còn.
~~~

### 25.4. Test callback A đến khi B đã login

~~~text
Given:
  Account A đang scan phụ kiện cho A/N42, epoch=10.
When:
  User logout A, login B, epoch=12.
  Kết quả scan/getCurrentLocation của A tới muộn.
Then:
  Không ghi vào B/N42.
  Không làm sống lại session A.
  Không gửi metadata A với token B.
~~~

### 25.5. Test nhãn địa điểm không đòi GPS

~~~text
Given:
  User từ chối location permission.
When:
  User chọn "Nhập địa điểm thủ công".
Then:
  Có thể lưu nhãn địa điểm vào note đúng account.
  Không gọi LocationProvider.
  Không mở permission dialog một cách bất ngờ.
~~~

### 25.6. Test WorkManager

Dùng WorkManager Testing/fake repository để xác minh:

- Worker chỉ upload **mappings đã user xác nhận**, không phải mọi BLE ScanResult.
- Data không chứa raw device addresses, tọa độ nhạy cảm hoặc access token.
- Mất mạng được retry/backoff, không polling bằng tay.
- Thiếu authorization chuyển trạng thái nghiệp vụ `WAITING_AUTH`, không retry vô hạn.
- Nếu `ExistingWorkPolicy.KEEP` bỏ enqueue lần hai, work hiện tại vẫn thấy outbox mới hoặc có cơ chế đặt work tiếp.

## 26. Ma trận kiểm thử trên thiết bị

| Ca | Điều kiện | Kết quả mong đợi |
|---|---|---|
| 1 | Chưa bật feature, scan permission đã cấp | Không tự quét |
| 2 | User bật/mở màn nhưng permission chưa cấp | Giải thích, yêu cầu trong ngữ cảnh |
| 3 | Permission Denied | Editor vẫn dùng, fallback hoạt động |
| 4 | User nhấn Quét | Một lượt scan có timeout |
| 5 | Quét hết 12 giây | `stopScan` được gọi |
| 6 | User nhấn Dừng trước timeout | Stop ngay, không tiếp tục collect |
| 7 | User rời màn | Stop scan qua lifecycle |
| 8 | Activity rotate khi scan | Không spawn thêm scan không kiểm soát |
| 9 | Process death giữa scan | Reopen không tự resume trái opt-in |
| 10 | Bluetooth tắt | UI báo BluetoothOff, không crash |
| 11 | Máy không có BLE | NotSupported + fallback |
| 12 | Scanner trả lỗi/throttling | UI lỗi hữu ích, không loop scan |
| 13 | Quét ở nơi nhiều beacon | Giới hạn UI update/CPU, không lưu hết raw results |
| 14 | Thiết bị dùng scan mode khác | So sánh latency/pin theo thiết bị |
| 15 | User chỉ chọn một phụ kiện | Chỉ lưu mapping đã chọn |
| 16 | User logout A, B login | Không hiển thị phụ kiện A trong B |
| 17 | Worker A được đánh thức khi B active | Không dùng token B gửi dữ liệu A |
| 18 | User từ chối location | Có lựa chọn nhập/chọn vị trí |
| 19 | Approximate location | App không đòi Precise nếu không cần |
| 20 | GNSS yếu/cached location cũ | Hiển thị tuổi/độ chính xác hoặc hỏi lại |
| 21 | getCurrentLocation trả null | Không crash, cho nhập tay |
| 22 | User rời note khi location pending | Không ghi kết quả vào note khác |
| 23 | User xóa geotag | Dữ liệu không được resurrect từ outbox cũ |
| 24 | Room offline, mạng tắt | Thay đổi local vẫn lưu; sync chờ |
| 25 | NetworkType.CONNECTED nhưng API timeout | Retry có backoff/idempotency |
| 26 | Pin đang thấp | Work tuân thủ BatteryNotLow nếu configured |
| 27 | Channel/notification bị tắt | Không ép user bật để sync nền thông thường |
| 28 | Service bị hạn chế background | Không dựa vào long-running scan trái chính sách |
| 29 | Location background không được cấp | Không âm thầm theo dõi nền |
| 30 | Permission Android bị thu hồi trong Settings | Recheck, stop hoặc recover sau restart |
| 31 | Camera preview mở rồi đóng | Camera use cases release đúng lifecycle |
| 32 | Sensor listener đăng ký rồi app pause | Unregister đúng owner |
| 33 | Không có Play services | Fallback/capability error rõ cho FusedLocationProvider |
| 34 | Screen brightness khác baseline | Ghi là biến nhiễu, không so trực tiếp |
| 35 | Đo pin trên các máy khác nhau | Không quy mọi chênh lệch cho BLE |
| 36 | CPU/thermal throttling | Ghi dữ liệu và đánh giá độ tin cậy |
| 37 | Người học tắt feature trong lúc scan | Dừng, không đợi timeout |
| 38 | User xóa account và dữ liệu | Retention/delete theo policy |
| 39 | Backend 403 từ chối một mapping | Không logout toàn app nếu chỉ lỗi resource |
| 40 | SDK analytics bật ngoài dự kiến | Không gửi raw BLE/location; kiểm network |
| 41 | Feature flag rollout off | Không khởi động gateway |
| 42 | Thiết bị mất mạng giữa upload | Không mất bản nháp và không duplicate command |
| 43 | Quá nhiều permission prompts | Không xin lại do recomposition |
| 44 | Tính năng có kết quả nhưng app kill trước Room commit | Không báo synced sai; recover đúng |
| 45 | Người học chọn QR thay BLE | Không xin BLE permission |
| 46 | Pin saver/Doze bật | Hoạt động nền tuân theo scheduler/limits |
| 47 | Dữ liệu từ thiết bị có tên chứa thông tin riêng tư | Không log raw display name |
| 48 | Kết quả máy cũ không hỗ trợ sensor batching | Hoạt động với fallback hoặc không bật |
| 49 | App phục hồi sau reboot | Không tự mở location/BLE scan vô hạn |
| 50 | Quyền đã cấp nhưng người học opt out | Không thu thập dữ liệu |

### 26.1. Đánh giá pin không thể chỉ dùng emulator

Emulator hữu ích để test logic UI/permission/lifecycle nhưng không phản ánh radio, GNSS, pin và chipset thực tế. Đánh giá tác động năng lượng phải có **thiết bị vật lý** ở nhóm thị trường mục tiêu.

### 26.2. Tách hai loại kiểm thử

- **Functional correctness:** đúng thiết bị/note, đúng quyền, không trộn account, dừng đúng lifecycle.
- **Non-functional:** energy, nhiệt, latency, ổn định, network bytes, retention, dữ liệu gửi ra bên ngoài.

Một test mà scan tìm thấy thiết bị **không chứng minh** tính năng tiết kiệm pin. Một test pin thấp **không chứng minh** thông tin cá nhân được bảo vệ.

### 26.3. Không đo pin trong khi sạc để kết luận mức tiêu hao

Khi đang sạc, nhiệt độ/charging behavior và mức công suất cấp vào có thể làm nhiễu phép đo. Tùy công cụ, phòng lab có thể cần cáp đo hoặc phương pháp đo rail chuyên biệt; nếu dùng chỉ số sụt pin của máy, ghi rõ tình trạng sạc và phương pháp.

## 27. Bài thực hành: quyết định thêm BLE và geotag cho StudyNotes

**Bối cảnh:** `StudyNotes` là ứng dụng Kotlin/Jetpack Compose, ghi chú lưu Room và đồng bộ qua WorkManager. Đội sản phẩm định thêm hai tích hợp:

- **A — BLE:** “Người học chọn phụ kiện ở gần để liên kết với ghi chú.”
- **B — Vị trí:** “Người học chọn địa điểm khi tạo ghi chú.”

Nhóm đề xuất quét BLE **liên tục** và lấy vị trí **mỗi 10 giây** cả ngày. Vai trò của bạn là đề xuất phương án, thiết kế giới hạn, lập kế hoạch đo và quyết định pilot.

### Dữ liệu giả định để giải bài

| Dữ kiện | Giá trị |
|---|---|
| Android UI | Jetpack Compose, một Activity chính |
| Tài khoản | A và B, ghi chú có khóa `(accountId,noteId)` |
| Kho local | Room, file riêng của app |
| Đồng bộ | WorkManager khi có mạng và quyền backend |
| Phương án BLE thay thế | Quét tối đa **12 giây** khi user nhấn |
| Phương án vị trí thay thế | Lấy **một** location khi user nhấn hoặc nhập tay |
| Phiên đo mô phỏng | **30 phút** cùng điều kiện giả định |
| Baseline giảm pin | **0,8 điểm %** |
| On-demand BLE giảm pin | **1,0 điểm %** |
| Continuous BLE giảm pin | **2,0 điểm %** |
| Runtime permission | Tùy API level và thao tác BLE/location |
| Privacy policy | Chỉ đồng bộ dữ liệu người học chọn; không raw scan history |

Các giá trị pin **chỉ dùng tính toán luyện tập**, chưa đủ để quyết định sản phẩm thực tế. Ca BLE và ca location phải được đánh giá/đo **riêng**, không cộng tác động khi chưa có kết quả thí nghiệm kết hợp.

### Phần A — Đánh giá nhu cầu

1. Viết user story cho A mà không mặc định cần background scanning.
2. Viết user story cho B mà không mặc định cần continuous GPS.
3. Đề xuất ít nhất hai giải pháp ít xâm nhập hơn cho mỗi đề xuất.
4. Xác định trường hợp thực sự phải dùng BLE scan/location thay vì QR/nhập tay.
5. Nêu lý do WorkManager không đáp ứng “quét đúng mỗi 2 giây ở nền”.

### Phần B — Quyền và riêng tư

1. Liệt kê Android permissions cần thiết theo API level và hoạt động **thực tế**.
2. Giải thích khi nào `neverForLocation` phù hợp và khi nào không được dùng.
3. Vẽ data-flow từ callback đến Room, WorkManager, backend và deletion.
4. Quyết định dữ liệu nào **không nên lưu** sau màn scan.
5. Đề xuất retention và thao tác xóa phụ kiện/geotag.
6. Giải thích vì sao B không được đọc BLE mapping của A dù Android permission được cấp cho app.
7. Viết UX khi user từ chối permission.

### Phần C — Pin và lifecycle

1. Thiết kế scan có timeout 12 giây và nút Dừng.
2. Đảm bảo `stopScan()` khi user rời màn hoặc Activity không visible.
3. Chọn location one-shot/balanced/nhập tay tùy mức chính xác.
4. Định nghĩa WorkManager chỉ upload **dữ liệu đã chọn** và retry có backoff.
5. Nêu cách đo pin với baseline, các biến kiểm soát và lặp.
6. Tính chênh lệch phần trăm pin giữa ba phiên giả định.
7. Giải thích vì sao chênh lệch đó chưa đủ kết luận tính năng luôn tốn một mức mAh cố định.

### Phần D — Kiểm thử

1. Unit test feature opt-out chặn scan dù Android permission Granted.
2. Unit test timeout/user Stop hủy collector và gọi stop ở gateway.
3. Test permission revoked và Bluetooth adapter off.
4. Test account A scan callback đến muộn sau khi B login.
5. Device test BLE scan trong khu vực ít/nhiều beacon.
6. Test vị trí null/approximate/cached và lựa chọn nhập tay.
7. Kiểm traffic backend không chứa raw scan history/tọa độ không cần.
8. Test feature flag tắt có thể rollback không mất dữ liệu Room.
9. Test logout/xóa note không resurrect geotag do Worker cũ.

### Hướng tự đối chiếu

| Hạng mục | Phương án đáp ứng tốt hơn trong bài |
|---|---|
| BLE picker | Quét khi user nhấn, timeout và dừng khi rời màn |
| Geotag một note | Lấy một location hoặc nhập/chọn thủ công |
| Room | Chỉ giữ ID phụ kiện đã chọn/geotag được xác nhận theo owner |
| WorkManager | Sync dữ liệu đã lưu, không quét radio liên tục |
| Quyền | Xin tối thiểu, phục vụ đúng mục đích, không suy quyền backend |
| Pin giả định | On-demand +0,2 điểm %, continuous +1,2 điểm % so baseline |
| Riêng tư | Không giữ/upload raw BLE scan history hoặc lịch sử GPS |
| Quyết định sơ bộ | **Pilot** on-demand; **redesign** continuous trước khi cân nhắc |

**Tiêu chí đạt:** không kết luận từ một test duy nhất; nêu được các dữ liệu nhạy cảm/có thể suy ra, giới hạn sử dụng phần cứng rõ, phương pháp đo có baseline và chính sách fallback/deletion. Người học phải chỉ ra vì sao “quét liên tục để trải nghiệm mượt” không đủ làm bằng chứng cho việc sử dụng radio và dữ liệu nền.

## 28. Những sai lầm thường gặp

### 28.1. “BLE là Low Energy nên chạy liên tục không đáng kể”

**Sai.** Low Energy là đặc tính công nghệ trong những điều kiện sử dụng nhất định, không bảo đảm không có pin cost. Scan mode, thời lượng, mật độ beacon, CPU callbacks và nền đều ảnh hưởng.

### 28.2. “Có permission Android là người học đã đồng ý mọi mục đích”

**Sai.** Permission cho khả năng truy cập API; UX, opt-in, mục đích và retention dữ liệu vẫn phải rõ và tuân thủ chính sách/pháp luật áp dụng.

### 28.3. “Dữ liệu chỉ lưu ở Room nên không có rủi ro privacy”

**Sai.** Room có thể bị đọc bởi logic sai account, đưa vào backup, logs, analytics hoặc sync sau đó. Local storage giảm một số rủi ro truyền tải nhưng không thay data minimization và owner checks.

### 28.4. “WorkManager có thể quét GPS mỗi 10 giây”

**Sai.** WorkManager dành cho việc có thể trì hoãn và có scheduling constraints; không bảo đảm chu kỳ rất ngắn hoặc real-time tracking.

### 28.5. “BatteryNotLow nghĩa là không tốn pin”

**Sai.** Constraint chỉ thay điều kiện chạy; năng lượng vẫn tiêu thụ khi work thực thi. Đồng thời một sync quan trọng có thể chờ lâu khi pin thấp.

### 28.6. “Đo pin giảm 1% sau 10 phút là đủ”

**Sai.** Pin hiển thị thường có độ phân giải thô và chịu nhiễu nhiệt độ, màn hình, sóng và app khác. Cần baseline, nhiều lượt, công cụ đo phù hợp và mô tả độ không chắc chắn.

### 28.7. “Không lưu GPS nhưng lưu BLE IDs là vô hại”

**Sai.** BLE identifiers/timestamps có thể cho phép suy presence/location hoặc liên kết thiết bị. Đánh giá cả dữ liệu suy ra, không chỉ tên trường.

### 28.8. “Dừng trong onCleared là đủ”

**Sai trong nhiều trường hợp.** ViewModel có thể sống khi màn vào nền. Tính năng chỉ cần khi visible phải có cơ chế dừng ở lifecycle màn/Activity, ngoài timeout và onCleared.

### 28.9. “Cấp quyền rồi không cần check lại”

**Sai.** User/OS có thể thu hồi quyền, Bluetooth tắt, phần cứng không sẵn sàng. Kiểm tại boundary API và xử lý race/exception/process recreation.

### 28.10. “Thêm analytics SDK giúp đo pin mà không có chi phí”

**Sai.** SDK có network/wakeups và luồng dữ liệu riêng tư của chính nó; cần đánh giá nó như bất kỳ tích hợp mới nào.

### 28.11. “Tắt feature chỉ cần ẩn nút”

**Sai.** Phải dừng scan/location listeners/services, không schedule thêm, xử lý WorkRequests đang chờ và dữ liệu retention theo policy. Ẩn UI không tự dừng radio.

### 28.12. “Bản ghi A có cùng noteId với B nên mở nhầm cũng không sao”

**Sai và có thể gây rò rỉ.** DAO/repository/Worker phải dùng cặp `(accountId,noteId)` và session epoch; Android permission dùng chung cho package không cấp quyền nghiệp vụ chéo account.

## 29. Checklist trước khi quyết định phát hành

- [ ] Giá trị người dùng và tần suất cần tích hợp được viết rõ.
- [ ] Đã đánh giá phương án nhập tay, QR/NFC, picker hoặc on-demand.
- [ ] Chỉ xin Android permissions cần cho APIs thực dùng.
- [ ] Có UX opt-in, lý do dùng dữ liệu và nút Dừng/Tắt.
- [ ] Thu thập chỉ trong khoảng thời gian người dùng cần, trừ khi background use case thật sự được phê duyệt.
- [ ] BLE scan có filter/timeout/stop và chính sách khi màn vào nền.
- [ ] Không giả định SCAN_MODE_LOW_POWER miễn phí pin.
- [ ] Không khai neverForLocation khi thực tế suy ra vị trí.
- [ ] Location sử dụng độ chính xác tối thiểu và xác nhận của người học.
- [ ] Không xin background location chỉ để gắn nơi tạo ghi chú.
- [ ] Sensor listeners/CameraX giải phóng tài nguyên đúng lifecycle.
- [ ] Không lưu mọi kết quả BLE/raw GPS samples nếu không cần.
- [ ] Có dữ liệu tối thiểu ở Room, owner-scoped và retention được xác định.
- [ ] Không đưa raw location/device identifiers vào logs/analytics khi không cần.
- [ ] Khi logout/chuyển account, callback và Worker cũ không ghi sang account mới.
- [ ] Tắt feature dừng hoạt động thực, không chỉ ẩn UI.
- [ ] Có quy trình xóa dữ liệu local/server/outbox theo policy.
- [ ] Permission bị Denied/revoked hoặc hardware không hỗ trợ có fallback.
- [ ] Không coi Android permission là quyền truy cập backend.
- [ ] WorkManager chỉ dùng cho nhiệm vụ phù hợp, có constraint/backoff/idempotency.
- [ ] Không dùng WorkManager để tự xin runtime permission ở nền.
- [ ] Có kế hoạch baseline, nhiều lượt đo và kiểm soát biến nhiễu.
- [ ] Đã đo trên thiết bị thật thuộc nhóm sử dụng mục tiêu.
- [ ] Hiểu phần trăm pin, mAh, CPU time và scan duration không phải cùng một đơn vị.
- [ ] Có metric UX và reliability ngoài năng lượng.
- [ ] Có Privacy Impact Assessment và data-flow.
- [ ] Có mô tả mục đích dữ liệu, thời gian lưu, cách tắt/xóa.
- [ ] Đã kiểm thử offline, process death, revoke, background và account switch.
- [ ] Có tiêu chí pilot/go/no-go và feature kill switch giảm thu thập.
- [ ] Data safety form, privacy policy và các khai báo/permission policy Google Play được đối chiếu với phiên bản yêu cầu hiện hành trước phát hành.

## 30. Tài liệu tham khảo

- [Android Developers — Optimize for battery life](https://developer.android.com/topic/performance/power): mô hình tiêu thụ pin và tối ưu năng lượng Android.
- [Android Developers — Power Profiler](https://developer.android.com/studio/profile/power-profiler): theo dõi năng lượng khi công cụ/thiết bị hỗ trợ.
- [Android Developers — System tracing](https://developer.android.com/topic/performance/tracing): quan sát timeline và vấn đề hiệu năng.
- [Android Developers — Perfetto](https://perfetto.dev/docs/): system tracing và phân tích trace.
- [Android Developers — Batterystats and Battery Historian](https://developer.android.com/topic/performance/power/setup-battery-historian): thống kê pin, công cụ và giới hạn đo theo phiên bản.
- [Android Developers — Android vitals](https://developer.android.com/topic/performance/vitals): chỉ số chất lượng/ảnh hưởng năng lượng trên người dùng.
- [Android Developers — Bluetooth permissions](https://developer.android.com/develop/connectivity/bluetooth/bt-permissions): Nearby Devices, BLUETOOTH_SCAN/CONNECT và quy tắc API level.
- [Android Developers — BLE scanning](https://developer.android.com/develop/connectivity/bluetooth/ble/find-ble-devices): `BluetoothLeScanner`, filter, scan modes và lifecycle.
- [Android Developers — Location permissions](https://developer.android.com/develop/sensors-and-location/location/permissions): coarse/fine/background location và quyền người dùng.
- [Android Developers — Request location updates](https://developer.android.com/develop/sensors-and-location/location/request-updates): cập nhật vị trí theo nhu cầu và quản lý callback.
- [Google Play services — FusedLocationProviderClient](https://developers.google.com/android/reference/com/google/android/gms/location/FusedLocationProviderClient): location APIs trên thiết bị có Play services.
- [Android Developers — Sensor overview](https://developer.android.com/develop/sensors-and-location/sensors/sensors_overview): SensorManager, sampling và listener lifecycle.
- [Android Developers — CameraX](https://developer.android.com/media/camera/camerax): camera lifecycle/use cases.
- [Android Developers — Request permissions](https://developer.android.com/training/permissions/requesting): runtime permissions và rationale.
- [Android Developers — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager): công việc có thể hoãn, constraints/retry.
- [Android Developers — WorkManager periodic work](https://developer.android.com/develop/background-work/background-tasks/persistent/getting-started/define-work#schedule_periodic_work): chu kỳ tối thiểu và giới hạn timing.
- [Android Developers — Restrictions on starting foreground services](https://developer.android.com/develop/background-work/services/fgs/restrictions-bg-start): ràng buộc hoạt động nền.
- [Android Developers — App architecture](https://developer.android.com/topic/architecture): ranh giới UI/data layer, ViewModel.
- [Android Developers — Offline-first data layer](https://developer.android.com/topic/architecture/data-layer/offline-first): local-first, đồng bộ và xử lý lỗi.
- [Android Developers — Room](https://developer.android.com/training/data-storage/room): lưu dữ liệu cục bộ và quan sát theo owner.
- [Android Developers — DataStore](https://developer.android.com/topic/libraries/architecture/datastore): lưu cài đặt/toggle nhỏ.
- [Android Developers — Photo Picker](https://developer.android.com/training/data-storage/shared/photopicker): chọn ảnh có quyền tối thiểu.
- [Google Play — User Data policy](https://support.google.com/googleplay/android-developer/answer/10144311): dữ liệu người dùng, transparency/consent.
- [Google Play — Data safety section](https://support.google.com/googleplay/android-developer/answer/10787469): công bố thu thập/chia sẻ dữ liệu.
- [OWASP Mobile Application Security](https://mas.owasp.org/): bảo vệ dữ liệu và quyền truy cập trên di động.

**Ghi nhớ:** trước khi thêm BLE, định vị, cảm biến hay thiết bị đeo vào Android app, hãy kiểm tra **tính cần thiết và các lựa chọn ít xâm nhập**, không chỉ khả năng gọi được API. Một scan 12 giây theo thao tác người học và một lần lấy vị trí có xác nhận thường đáng đánh giá trước mọi đề xuất thu thập liên tục, nhưng quyết định cuối phải dựa trên **đo thực tế trên thiết bị và mức độ chính xác/độ trễ người học cần**. Giữ quyền Android, opt-in sản phẩm và authorization tài khoản là những lớp khác nhau; dùng Room/WorkManager theo owner, dừng listeners/radio đúng lifecycle, giới hạn dữ liệu/log/retention và có cơ chế xóa, fallback, rollback. Một tích hợp tốt là tích hợp **đem lại giá trị có thể chứng minh mà không đòi hỏi người học trả bằng pin và quyền riêng tư ngoài nhu cầu thực sự**.


