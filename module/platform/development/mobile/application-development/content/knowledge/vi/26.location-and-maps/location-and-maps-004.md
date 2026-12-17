# Cân bằng độ chính xác, độ trễ và mức sử dụng pin

> **Chương:** Vị trí và bản đồ  
> **Học phần:** MOBILE_APPLICATION_DEVELOPMENT — thiết kế, kiểm thử và phát hành ứng dụng di động Android/iOS; làm việc với SDK gốc, vòng đời ứng dụng, quyền truy cập, lưu trữ ngoại tuyến và tác vụ nền, đồng thời đánh giá khi nào chọn giải pháp đa nền tảng.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích ba mục tiêu **độ chính xác vị trí (accuracy)**, **độ trễ nhận vị trí (latency)** và **chi phí năng lượng (battery)** có thể đánh đổi lẫn nhau; không hứa một chế độ tốt nhất cho mọi tình huống.
2. Phân biệt **horizontalAccuracy**, **timestamp/age**, **freshness**, **availability** và **permission precision** (precise/approximate hoặc full/reduced), không suy tọa độ cũ là tọa độ hiện tại.
3. Chọn **vị trí gần nhất**, **một lần lấy mới**, **cập nhật liên tục**, **batching**, **significant-change/geofencing** hoặc **nhập vị trí thủ công** theo yêu cầu nghiệp vụ.
4. Dùng Android **FusedLocationProviderClient**, `CurrentLocationRequest`, `LocationRequest.Builder`, location callback/cancellation và vòng đời app có kiểm soát.
5. Dùng iOS **Core Location**, `CLLocationManager.requestLocation()`, `startUpdatingLocation()`, `desiredAccuracy`, `distanceFilter`, `pausesLocationUpdatesAutomatically` và delegates theo phạm vi foreground.
6. Thiết kế **deadline, ngưỡng tuổi, ngưỡng sai số, fallback và lựa chọn của người dùng**, không giữ GPS high accuracy hoạt động vô hạn.
7. Hiểu **quyền vị trí chính xác** khác **độ chính xác đo được**: ngay cả khi đã có fine permission, tín hiệu trong nhà vẫn có thể kém.
8. Biết các hạn chế của background location, một lần cấp quyền, approximate/reduced accuracy, rate limits và background policy trên từng nền tảng.
9. Thiết kế đo lường time-to-first-usable-fix, tỉ lệ đạt quality target, thời gian mở location stream, năng lượng và privacy phù hợp.
10. Hoàn thành bài tập đa thiết bị với số liệu timestamp, sai số, deadline và chi phí năng lượng giả định; đề xuất policy có kiểm chứng.

## 1. Bối cảnh: gắn vị trí cho phiếu bảo trì

Nhân viên hiện trường mở phiếu **#42** để ghi điểm kiểm tra bộ lọc. Màn hình có nút **“Gắn vị trí hiện tại”** và lựa chọn **“Nhập địa chỉ/chọn ghim trên bản đồ”**.

Có ít nhất ba cách sản phẩm có thể thiết kế nút:

- **Nhanh:** dùng vị trí gần đây, nếu còn đủ mới và đáp ứng mức sai số cho phép; người dùng hoàn tất sớm.
- **Chính xác hơn:** bật yêu cầu mới ở priority cao, chờ fix tốt hơn đến deadline; có thể tốn pin hơn và không chắc đạt.
- **Ít pin:** chấp nhận vị trí gần đúng, cập nhật thưa hoặc nhận từ nguồn hiện hữu; thích hợp với hiển thị khu vực, không nhất thiết phù hợp kiểm chứng điểm khảo sát.

Người dùng khác mở bản đồ chỉ để xem các điểm bảo trì đã biết. Đối với bản đồ này, **không cần xin GPS** nếu không có tác vụ xác định vị trí hiện tại.

**Bài toán không phải “nên luôn dùng GPS chính xác cao hay không?”** mà là:

> Tại thời điểm có hành động cụ thể, độ chính xác tối thiểu nào đủ cho quyết định nghiệp vụ, cần nhận trong bao lâu, và app có thể dừng thu thập ngay khi đạt không?

## 2. Ba trục đánh đổi không thể tối ưu độc lập

| Trục | Điều người dùng/sản phẩm quan tâm | Dấu hiệu cần đo |
|---|---|---|
| **Accuracy** | Vị trí có phù hợp công việc không? | horizontalAccuracy (m), phạm vi coarse/reduced, môi trường |
| **Latency** | Bao lâu có kết quả dùng được? | time-to-first-fix, time-to-first-usable-fix, deadline exceeded |
| **Battery** | Tác vụ sử dụng thiết bị bao lâu và ở mức nào? | thời gian location request active, update rate, GNSS/radio usage, năng lượng đo được |

Tăng priority lên độ chính xác cao có thể kích hoạt nhiều nguồn tín hiệu và kéo dài thời gian hoạt động. Nhưng **không bảo đảm** fix chính xác hơn trong tầng hầm. Tăng deadline lên vô hạn có thể tăng cơ hội nhận vị trí tốt, nhưng làm người dùng chờ quá lâu và hao năng lượng.

Ngược lại, lấy cached location có thể gần như tức thì và tiết kiệm năng lượng, nhưng có thể **cũ**: tọa độ tốt từ 20 phút trước không chứng minh nhân viên đang ở đó.

### Một bộ mục tiêu mẫu

| Tác vụ | Accuracy thực sự cần | Latency chấp nhận | Policy năng lượng |
|---|---|---|---|
| Hiển thị công việc trong quận | Gần đúng/vùng | Ngắn | Không cần stream liên tục |
| Điền vị trí phiếu tại hiện trường | Tùy nghiệp vụ, có thể 50–150 m | Vài giây đến deadline định trước | Một lần; dừng sau khi chọn |
| Dẫn đường đang hoạt động | Cập nhật theo chuyển động và hướng | Liên tục khi user điều hướng | Theo dõi khi session đang chạy |
| Đánh dấu sự kiện có chứng cứ địa lý | Có tiêu chí sai số/timestamp rõ | Có thể chờ có giới hạn | Một lượt chính xác hơn, fallback hoặc yêu cầu xác minh |
| Xem vị trí nhà kho trên bản đồ | Tọa độ máy chủ đã biết | Không phải thời gian GPS | Không khởi động location provider |

Các giá trị bên trên **chỉ minh họa quyết định sản phẩm**, không phải tiêu chuẩn Android/Apple hay độ chính xác được bảo đảm.

## 3. “Accuracy” không phải khoảng cách chắc chắn tới tọa độ thật

Android `Location.accuracy`/`hasAccuracy()` và iOS `CLLocation.horizontalAccuracy` báo **ước lượng độ không chắc chắn theo phương ngang**. Giá trị 80 m không có nghĩa máy chắc chắn cách vị trí thực tối đa 80 m.

Với nhiều API, accuracy được diễn giải theo phạm vi tin cậy thống kê của hệ thống (thường khoảng một độ lệch chuẩn), **không phải bán kính bảo đảm 100%**. Cần đối chiếu contract hệ điều hành và cảm biến thực tế trước khi dùng như bằng chứng pháp lý.

Ví dụ:

~~~text
Fix P: lat/lon = một tọa độ hợp lệ
horizontalAccuracy = 120 m
sampleAge = 3 s

→ Có thể dùng để đặt một vòng tròn vị trí gần đúng trên bản đồ.
→ Không thể kết luận chắc người dùng đứng trong bán kính 120 m.
→ Không đủ làm chứng cứ “ở chính xác cửa công trình” nếu policy yêu cầu 15 m.
~~~

### Precision permission khác location quality

- Android **ACCESS_FINE_LOCATION** cho phép app dùng cấp vị trí chính xác hơn theo OS, nhưng không bảo đảm mỗi fix có sai số nhỏ.
- Android **ACCESS_COARSE_LOCATION** có thể bị làm mờ và giới hạn tần suất, kể cả khi phần cứng đủ tốt.
- iOS có **full accuracy** và **reduced accuracy**; reduced không cung cấp vị trí chính xác cho use case đòi nhiều chi tiết.
- Kể cả khi có full/fine, vẫn cần kiểm tra `horizontalAccuracy`, tuổi fix và điều kiện môi trường.

**Sai:** “Đã có fine permission nên dùng mọi tọa độ như dữ liệu chính xác cao.”

**Đúng:** “OS cho phép thử lấy vị trí chi tiết hơn; kết quả thực tế phải qua quality gate.”

## 4. Độ trễ nào cần đo?

Phân biệt ba mốc:

1. **Time-to-first-response:** có callback đầu tiên, có thể là vị trí cached/cũ.
2. **Time-to-first-fresh-fix:** có vị trí mới theo định nghĩa freshness của sản phẩm.
3. **Time-to-first-usable-fix:** có vị trí đạt **đồng thời** ngưỡng age, accuracy, permission scope và policy nghiệp vụ.

Ví dụ T0 user bấm “Gắn vị trí”; sau 0,2 s callback cung cấp fix 12 phút trước, sau 3 s có fix mới với accuracy 180 m, sau 8 s có fix mới với accuracy 65 m.

Nếu phiếu chấp nhận age ≤30 s, accuracy ≤100 m, **time-to-first-usable-fix là 8 s**, không phải 0,2 s hay 3 s.

Nếu deadline 5 s, app **không** được lặng lẽ chờ tới giây thứ 8 rồi tự gắn tọa độ như thể đã tuân deadline. Cần fallback, cho gia hạn theo hành động người dùng hoặc dùng vị trí gần đúng có gắn nhãn.

## 5. Những yếu tố làm tiêu hao pin

Một request location có thể tiêu thụ năng lượng từ:

- GNSS/GPS receiver và xử lý vệ tinh.
- Wi-Fi/cellular scanning, radio và network assisted positioning.
- Chuyển động/cảm biến phụ trợ mà hệ thống kết hợp.
- CPU và wakeups để xử lý callbacks liên tục.
- Screen/map rendering, vẽ polyline và animation trên UI.
- Network upload mỗi sample hoặc reverse geocoding lặp lại.
- Foreground service/background activity duy trì location liên tục.
- Retry khi hệ thống không thể xác định fix.

**Một request high accuracy có thể tốn pin đáng kể, nhưng chi phí cụ thể phụ thuộc thiết bị, chipset, nhiệt, môi trường, OS và các app đang dùng location.** Không suy cố định “GPS tiêu thụ X mAh/phút” cho mọi máy.

### Các tay gạt chủ yếu

- **Priority/desiredAccuracy:** không xin chi tiết hơn nhu cầu.
- **Thời gian:** stop ngay khi đạt yêu cầu hoặc user bỏ tác vụ.
- **Frequency:** giảm tốc độ cập nhật khi không cần.
- **Distance filter:** bỏ callbacks khi di chuyển chưa đủ xa.
- **Batching/deferred delivery:** giảm wakeups khi không cần cập nhật tức thời.
- **Reuse:** dùng last-known nếu đủ mới và đủ tốt.
- **Scope:** foreground-only thay vì cập nhật nền vô cớ.
- **Feature policy:** chỉ theo dõi khi đang điều hướng, không khi user chỉ xem bản đồ.

## 6. Fix “gần đây” phải được đánh giá bằng đồng hồ phù hợp

Một `Location` thường có **timestamp thời gian thực** và trên Android có **elapsed realtime** dùng để đánh giá tuổi một cách bền vững trước thay đổi đồng hồ hệ thống. Với iOS, `CLLocation.timestamp` là `Date`; cần xử lý clock anomalies/future timestamps và đảm bảo logic timeout riêng không phụ thuộc clock wall nếu có monotonic timer.

### Hai tiêu chí riêng

**Freshness:** mẫu được đo bao lâu trước yêu cầu hiện tại? `age = now - sampleTime`.

**Accuracy:** estimated radius bao nhiêu mét? Chỉ chấp nhận khi accuracy hợp lệ và đáp ứng ngưỡng.

Một fix **mới nhưng kém chính xác** và một fix **cũ nhưng có sai số nhỏ** đều có thể bị loại — vì những lý do khác nhau.

### Tiêu chí chấp nhận gợi ý

~~~text
ACCEPT nếu đồng thời:
  - Quyền/authorization phù hợp và request owner còn đúng.
  - Tọa độ có giá trị hữu hạn, lat/lon trong phạm vi hợp lệ.
  - Age ≥ 0 và Age ≤ maxAgeSeconds.
  - horizontalAccuracy ≥ 0 và ≤ maxAccuracyMeters.
  - Không thuộc nguồn bị policy loại; không phải mock nếu nghiệp vụ cấm.
  - Tính năng đang active và user còn muốn dùng tọa độ.

REJECT nếu:
  - Vị trí quá cũ hoặc sai số quá lớn.
  - Permission chỉ là approximate nhưng yêu cầu buộc precise.
  - Request đã bị hủy/logout/đổi phiếu.
  - Hệ thống báo error hoặc dữ liệu không có.
~~~

Điểm “không phải mock” phải theo **policy thực tế** và API version; các app kiểm thử có thể hợp lệ dùng vị trí mô phỏng. Không dùng heuristics đơn lẻ để khẳng định gian lận vị trí.

## 7. Có thể xử lý bằng cache, lấy một lần hoặc stream

| Nhu cầu | API/chiến lược phù hợp | Ưu điểm | Rủi ro |
|---|---|---|---|
| Chỉ kiểm tra vị trí gần đây | Android `lastLocation`, iOS location đã nhận và được quản lý đúng | Thấp latency/chi phí mới | Dữ liệu stale hoặc null |
| Lấy một vị trí hiện tại | Android `getCurrentLocation`, iOS `requestLocation()` | Hợp tác với OS và kết thúc sau lượt | Có thể timeout, trả kém chính xác hoặc không có fix |
| Theo dõi vị trí khi app đang điều hướng | Android requestLocationUpdates, iOS startUpdatingLocation/modern live updates | Có chuỗi mẫu theo chuyển động | Năng lượng tăng nếu không stop |
| Batching các điểm không cần tức thì | Android `maxUpdateDelayMillis`, iOS cơ chế deferral phù hợp | Giảm wakeups/batch delivery | Callback trễ; ordering/cursor cần xử lý |
| Theo dõi thay đổi thưa, phạm vi rộng | Significant change/geofencing theo platform | Thấp hơn continuous high-accuracy trong một số use case | Không phù hợp đường đi chính xác từng giây |
| Người dùng chọn ghim/địa chỉ | Không cần location provider | Bảo vệ riêng tư, ít pin | Không phải tọa độ đo tại máy |

**Last-known không phải current-location API**: có thể trả null hoặc mẫu rất cũ, ngay cả khi permission được cấp.

## 8. Ngưỡng phải thuộc chính sách sản phẩm, không lấy bừa từ SDK

Thay vì “mọi vị trí phải dưới 10 mét”, định nghĩa theo hành động:

~~~text
UseCase: Gắn vị trí phiếu #42
maxAge = 30 s
targetHorizontalAccuracy = 100 m
softDeadline = 5 s
hardDeadline = 10 s
acceptApproximate = true nếu người dùng xác nhận
fallback = nhập địa chỉ hoặc chọn ghim
requestLifetime = từ lúc user bấm đến lúc chọn/hủy
~~~

Đây là **cấu hình minh họa** dùng xuyên suốt một số ví dụ, không phải giới hạn bắt buộc. Không đồng nhất ngưỡng target với kết quả OS phải đạt: nền tảng chỉ cố gắng theo hints, môi trường có thể không đáp ứng.

Nếu nghiệp vụ an toàn yêu cầu định vị chính xác, **không tự giả lập** tọa độ chính xác từ approximate; phải hiển thị “chưa xác minh đủ độ chính xác”, cho kiểm tra lại hoặc chuyển sang phương pháp được chứng nhận.

## 9. Quyết định chất lượng cần nhiều thông tin hơn lat/lon

Một domain model gợi ý:

~~~kotlin
data class LocationCandidate(
    val latitude: Double,
    val longitude: Double,
    val ageMillis: Long,
    val horizontalAccuracyMeters: Float?,
    val permissionScope: PermissionScope,
    val source: LocationSource
)

enum class PermissionScope {
    FINE, COARSE, NONE
}

enum class LocationSource {
    LAST_KNOWN, CURRENT_FIX, CONTINUOUS, MANUAL
}
~~~

**Model trên là cấu trúc ứng dụng**, không phải API mặc định của Android/iOS. Nếu user nhập địa chỉ thủ công, **không** gán một `horizontalAccuracyMeters` giả như dữ liệu từ cảm biến. Có thể lưu source MANUAL và thông báo cần xác minh nếu nghiệp vụ đòi chứng cứ vị trí thiết bị.

### Phân loại kết quả

| Quality | Điều kiện | UI |
|---|---|---|
| **Usable** | Đủ mới, đủ chính xác cho tác vụ | “Vị trí đã sẵn sàng — xác nhận gắn phiếu” |
| **Approximate usable** | Mức gần đúng được phép, có sai số lớn hơn target nhưng user chấp nhận | “Vị trí gần đúng — bạn có thể điều chỉnh” |
| **Stale** | Tuổi mẫu vượt ngưỡng | “Vị trí trước đó đã cũ — thử lấy lại” |
| **Low confidence** | Sai số vượt ngưỡng, cần chi tiết hơn | “Chưa đủ độ chính xác” |
| **Unavailable** | Chưa có fix/OS tắt services | “Chưa lấy được vị trí — nhập thủ công” |
| **Denied/Restricted** | Quyền không có hoặc bị quản lý | “Bạn vẫn có thể nhập địa chỉ” |
| **Cancelled** | User rời màn hình/đổi tác vụ | Không tiếp tục theo dõi hoặc tự gắn vị trí |

## 10. Ba chiến lược thực tế

### Strategy A — Fast and sufficient

Dùng khi hiển thị vùng gần đúng hoặc tạo phiếu không cần tọa độ chính xác. Kiểm tra cache theo tuổi/sai số; nếu đủ thì cho user xác nhận ngay. Nếu cache không có/không đủ, một request balanced/current với deadline. Sau khi đạt: **stop**.

### Strategy B — Accuracy on demand

Dùng khi user chủ động chọn **“Lấy vị trí chi tiết”** hoặc nghiệp vụ cần độ chính xác cao. Chỉ xin fine/full accuracy nếu thật sự cần. Chờ đến deadline với feedback và nút hủy. Nếu không đạt, cung cấp lựa chọn retry do user yêu cầu hoặc phương pháp xác minh khác; không silently degrade nhưng gắn nhãn “đã chính xác”.

### Strategy C — Tracking while in use

Dùng cho dẫn đường trong phiên đang hoạt động. Lấy updates theo tốc độ/độ dịch chuyển, giảm rate khi dừng hoặc chuyển trạng thái không cần theo dõi. Stop khi user kết thúc, background không được thiết kế hoặc quyền bị thu hồi. Dữ liệu vị trí cập nhật **không mặc định gửi server mọi giây**.

## 11. Sơ đồ lựa chọn policy

~~~mermaid
flowchart TD
    A["Người dùng yêu cầu tác vụ"] --> B{"Có thật sự cần vị trí thiết bị?"}
    B -->|"Không"| C["Dùng dữ liệu bản đồ/địa chỉ có sẵn"]
    B -->|"Có"| D{"Quyền và location services phù hợp?"}
    D -->|"Không"| E["Xin đúng ngữ cảnh hoặc nhập thủ công"]
    D -->|"Có"| F{"Có fix gần đây đủ age+accuracy?"}
    F -->|"Có"| G["Đề xuất vị trí và cho xác nhận"]
    F -->|"Không"| H{"Cần liên tục hay một lần?"}
    H -->|"Một lần"| I["Balanced current location + deadline"]
    H -->|"Liên tục"| J["Updates có distance/time/lifecycle gate"]
    I --> K{"Đã đạt chất lượng trước deadline?"}
    K -->|"Có"| G
    K -->|"Không"| L["Thử high accuracy nếu policy cho phép"]
    L --> M{"Đủ trước hard deadline?"}
    M -->|"Có"| G
    M -->|"Không"| N["Nêu sai số và fallback/chọn thử lại"]
    J --> O["Dừng khi user kết thúc, app không còn cần"]
    G --> P["Stop/cancel các requests không cần"]
~~~

Ở một số sản phẩm, chọn balanced rồi mới nâng high accuracy có thể tối ưu tốt; ở sản phẩm khác một lượt current high accuracy ngay từ đầu phù hợp hơn. **Đo dữ liệu thực tế và tuân quyền OS**, không áp sơ đồ này như luật bắt buộc.

## 12. Android: Fused Location Provider dùng khi nào?

Trên nhiều thiết bị Android có Google Play services, **FusedLocationProviderClient (FLP)** kết hợp các nguồn do hệ thống lựa chọn. App khai báo **mức ưu tiên và yêu cầu chất lượng**, **không ép thiết bị phải chỉ dùng GPS**.

Ba API quan trọng:

| API | Ý nghĩa | Khi dùng |
|---|---|---|
| `getLastLocation()` hoặc `getLastLocation(LastLocationRequest)` | Đọc cached location hiện có; có thể null/cũ | Hiển thị nhanh nếu quality gate chấp nhận |
| `getCurrentLocation(CurrentLocationRequest, CancellationToken)` | Cố tìm **một** vị trí hiện tại, có thể tận dụng cache đủ mới | Gắn vị trí phiếu một lần |
| `requestLocationUpdates(LocationRequest, LocationCallback, Looper)` | Yêu cầu dòng cập nhật cho tới khi remove | Điều hướng/tracking trong một session có giới hạn |

Đối với một nút “Dùng vị trí của tôi”, `getCurrentLocation` thường phù hợp hơn việc mở stream high accuracy không có điểm dừng.

### Dependencies và môi trường

Ví dụ dùng Google Play services `play-services-location` phiên bản tương thích với Gradle/Android SDK của dự án. Không phải mọi thiết bị Android/AOSP đều có Google Play services; ứng dụng triển khai cho thiết bị không có Play services cần đánh giá `android.location.LocationManager`/provider khác và xử lý khả năng không có dịch vụ. **Không đánh đồng Android SDK với khả năng luôn sử dụng được FLP trên mọi thiết bị.**

## 13. Android Manifest và quyền vị trí chính xác/gần đúng

Nếu tính năng chỉ cần vị trí gần đúng:

~~~xml
<uses-permission
    android:name="android.permission.ACCESS_COARSE_LOCATION" />
~~~

Nếu nghiệp vụ **thật sự cần thử lấy precise**:

~~~xml
<uses-permission
    android:name="android.permission.ACCESS_COARSE_LOCATION" />
<uses-permission
    android:name="android.permission.ACCESS_FINE_LOCATION" />
~~~

Trên Android 12+ (API 31+), user có thể chọn **Approximate** dù ứng dụng yêu cầu Fine. Khi yêu cầu Fine trên Android 12+, phải yêu cầu cả `ACCESS_FINE_LOCATION` và `ACCESS_COARSE_LOCATION` theo đúng flow phiên bản, không chỉ Fine đơn lẻ.

**Yêu cầu quyền đúng thời điểm:** khi user bấm Gắn vị trí; không xin tại splash screen chỉ để hiện một bản đồ các điểm cố định.

### Đừng đồng nhất permission với provider availability

- `ACCESS_COARSE_LOCATION` hoặc `ACCESS_FINE_LOCATION` granted **không** bật Location Services hộ người dùng.
- Có quyền Fine **không** bảo đảm accuracy ≤10 m.
- Có vị trí trên bản đồ **không** có nghĩa app cần background location.
- Quyền có thể bị one-time grant/auto-reset/thu hồi trong Settings.
- Khi Android permission đổi từ precise sang approximate, một số phiên bản có thể **restart app process**; state cần lưu/khôi phục đúng.
- Không tự xin background location cho một lần điền tọa độ.

## 14. Android: đọc khả năng cấp quyền theo mức dùng được

~~~kotlin
import android.Manifest
import android.content.Context
import android.content.pm.PackageManager
import androidx.core.content.ContextCompat

enum class GrantedLocationScope {
    FINE, COARSE, NONE
}

fun grantedLocationScope(
    context: Context
): GrantedLocationScope {
    val hasFine = ContextCompat.checkSelfPermission(
        context,
        Manifest.permission.ACCESS_FINE_LOCATION
    ) == PackageManager.PERMISSION_GRANTED

    val hasCoarse = ContextCompat.checkSelfPermission(
        context,
        Manifest.permission.ACCESS_COARSE_LOCATION
    ) == PackageManager.PERMISSION_GRANTED

    return when {
        hasFine -> GrantedLocationScope.FINE
        hasCoarse -> GrantedLocationScope.COARSE
        else -> GrantedLocationScope.NONE
    }
}
~~~

**Đây là snapshot tại thời điểm kiểm tra.** Giữa `checkSelfPermission` và API location, permission có thể đổi; xử lý `SecurityException`, null và cancellation. Đừng lưu `GrantedLocationScope.FINE` vào DB như một sự thật bất biến.

### Coarse không phải “không có vị trí”

Nếu người dùng chỉ cấp approximate, app vẫn có thể hiển thị vùng gần đúng hoặc cho chọn ghim điều chỉnh. Khi cần điểm cửa công trình chính xác, giải thích giới hạn; user có thể chọn nhập/định vị thủ công thay vì bị ép nâng quyền.

## 15. Android: age và accuracy gate trước khi dùng vị trí

`Location` có `elapsedRealtimeNanos`, `hasAccuracy()` và `accuracy` (mét). Dùng monotonic elapsed time để tính tuổi mẫu trong cùng phiên thiết bị thay vì dựa vào đồng hồ hệ thống dễ bị điều chỉnh.

~~~kotlin
import android.location.Location
import android.os.SystemClock
import kotlin.math.max

data class LocationQualityTarget(
    val maxAgeMillis: Long,
    val maxHorizontalErrorMeters: Float
)

fun isUsableLocation(
    fix: Location,
    target: LocationQualityTarget
): Boolean {
    if (!fix.hasAccuracy()) return false
    if (fix.accuracy < 0f ||
        !fix.accuracy.isFinite() ||
        fix.accuracy > target.maxHorizontalErrorMeters
    ) return false

    if (!fix.latitude.isFinite() ||
        !fix.longitude.isFinite() ||
        fix.latitude !in -90.0..90.0 ||
        fix.longitude !in -180.0..180.0
    ) return false

    val ageNanos = SystemClock.elapsedRealtimeNanos() -
        fix.elapsedRealtimeNanos

    if (ageNanos < 0L) return false
    val ageMillis = ageNanos / 1_000_000L

    return ageMillis <= target.maxAgeMillis
}
~~~

**Ví dụ:** target age ≤30_000 ms, accuracy ≤100 m. Một fix 5 s cũ và accuracy 60 m đạt; fix 15 s nhưng 300 m không đạt. Cần kiểm tra **permission scope, source, session identity và policy** ở tầng caller; hàm này chỉ đánh giá quality của mẫu, không tự cấp quyền hoặc chứng minh vị trí do người thật tạo.

### Vì sao không chỉ dùng `Location.time`?

`time` dựa trên đồng hồ hệ thống, có thể đổi vì người dùng chỉnh giờ/đồng bộ mạng; `elapsedRealtimeNanos` hữu ích khi so tuổi theo thời gian trôi qua trên cùng máy. Với dữ liệu đã serialize từ server hay sau reboot, cần một contract timestamp khác; **không so elapsed realtime giữa hai lần boot hoặc hai thiết bị**.

## 16. Android `getCurrentLocation`: một lần, deadline và hủy

Ví dụ: sản phẩm muốn một tọa độ cấp **balanced**, chấp nhận cached fix tối đa 5 s và request mới trong tối đa 10 s theo API. UI có thêm deadline riêng để không giữ spinner vĩnh viễn.

~~~kotlin
import android.annotation.SuppressLint
import android.location.Location
import com.google.android.gms.location.CurrentLocationRequest
import com.google.android.gms.location.FusedLocationProviderClient
import com.google.android.gms.location.Granularity
import com.google.android.gms.location.Priority
import com.google.android.gms.tasks.CancellationTokenSource

class OneShotFixOwner(
    private val fused: FusedLocationProviderClient,
    private val hasPermission: () -> Boolean
) {
    private var cancelSource: CancellationTokenSource? = null
    private var generation = 0L

    @SuppressLint("MissingPermission")
    fun request(
        onResult: (Location?) -> Unit,
        onError: (Throwable) -> Unit
    ) {
        cancel()
        if (!hasPermission()) {
            onError(SecurityException("Location permission missing"))
            return
        }

        val requestId = ++generation
        val source = CancellationTokenSource()
        cancelSource = source

        val request = CurrentLocationRequest.Builder()
            .setPriority(Priority.PRIORITY_BALANCED_POWER_ACCURACY)
            .setGranularity(Granularity.GRANULARITY_PERMISSION_LEVEL)
            .setMaxUpdateAgeMillis(5_000L)
            .setDurationMillis(10_000L)
            .build()

        try {
            fused.getCurrentLocation(request, source.token)
                .addOnSuccessListener { fix ->
                    if (requestId == generation &&
                        cancelSource === source
                    ) {
                        cancelSource = null
                        onResult(fix) // Có thể null!
                    }
                }
                .addOnFailureListener { error ->
                    if (requestId == generation &&
                        cancelSource === source
                    ) {
                        cancelSource = null
                        onError(error)
                    }
                }
        } catch (error: SecurityException) {
            if (requestId == generation) {
                cancelSource = null
                onError(error)
            }
        }
    }

    fun cancel() {
        generation++
        cancelSource?.cancel()
        cancelSource = null
    }
}
~~~

### Điều code thể hiện

- Một request hiện hành, gọi `cancel()` trước lần mới.
- Có **CancellationTokenSource** và `generation` chống callback cũ.
- Chọn balanced ưu tiên pin thay vì mở HIGH_ACCURACY vô điều kiện.
- Chỉ chấp nhận max age 5 s từ cache ở cấp API (policy UI có thể xét ngưỡng khác).
- `null` phải xử lý như **chưa lấy được vị trí**, không phải lat/lon bằng 0.
- Request có giới hạn thời gian; bên ngoài vẫn cần UI deadline và fallback.

### Điều code chưa làm

- Chưa tích hợp Activity Result xin permission hoặc bật Location Services.
- Chưa áp `isUsableLocation` vào kết quả, và chưa có lựa chọn “Sử dụng vị trí gần đúng”.
- Chưa gắn accountId/phiếu/visible screen để chặn request từ phiên cũ; caller phải làm.
- Chưa chuyển callback vào lifecycle owner/dispatcher theo kiến trúc thật; nếu callback sửa Compose UI, cần đảm bảo main-safe.
- Chưa có retry UI, telemetry và xử lý khi Play services unavailable.

**Không dùng `@SuppressLint("MissingPermission")` để vượt kiểm tra quyền.** Annotation chỉ tránh cảnh báo lint trong ví dụ đã có guard; permission runtime vẫn bắt buộc và có thể bị thu hồi sau guard.

## 17. Android: tránh nhầm “request interval” với “thời gian chờ fix đầu”

Trong `LocationRequest.Builder`, `setIntervalMillis` mô tả **chu kỳ cập nhật mong muốn** khi theo dõi, **không phải** deadline đảm bảo callback đầu tiên.

Nếu chỉ cần tọa độ **một lần**, `getCurrentLocation(CurrentLocationRequest, CancellationToken)` là lựa chọn hợp lý hơn mở stream chỉ để chờ một lần rồi stop.

### Mẫu streaming foreground có giới hạn

~~~kotlin
import android.os.Looper
import com.google.android.gms.location.Granularity
import com.google.android.gms.location.LocationCallback
import com.google.android.gms.location.LocationRequest
import com.google.android.gms.location.LocationResult
import com.google.android.gms.location.Priority

val request = LocationRequest.Builder(
    Priority.PRIORITY_BALANCED_POWER_ACCURACY,
    10_000L
)
    .setMinUpdateIntervalMillis(5_000L)
    .setMinUpdateDistanceMeters(25f)
    .setMaxUpdateDelayMillis(60_000L)
    .setGranularity(Granularity.GRANULARITY_PERMISSION_LEVEL)
    .setDurationMillis(120_000L)
    .build()

val callback = object : LocationCallback() {
    override fun onLocationResult(result: LocationResult) {
        result.locations.forEach { fix ->
            // Check age/accuracy/ordering/session owner.
            // Publish UI state; không upload mọi fix vô điều kiện.
        }
    }
}

// Chỉ gọi khi permission đã được kiểm tra và user
// thực sự đang cần updates:
// fused.requestLocationUpdates(
//     request, callback, Looper.getMainLooper()
// )

// Khi user kết thúc hoặc lifecycle không còn:
// fused.removeLocationUpdates(callback)
~~~

**Cấu hình 10 s/5 s/25 m/60 s/120 s chỉ minh họa**. `maxUpdateDelayMillis` có thể tạo batching (nếu đủ lớn so với interval), nên callback có thể đến trễ; không thích hợp khi người dùng cần vị trí để điều hướng từng giây. Batching cho phép tiết kiệm wakeups nhưng không bảo đảm mọi thiết bị sẽ batch.

### Không để request vô hạn mặc định

Mặc dù `LocationRequest` có default duration rất dài, feature cần thời hạn/lifecycle riêng. `setDurationMillis` là **lưới an toàn**, không thay việc gọi `removeLocationUpdates` ngay khi user rời tính năng.

## 18. Android các mức ưu tiên location

| Priority | Định hướng | Khi phù hợp | Lưu ý |
|---|---|---|---|
| `PRIORITY_HIGH_ACCURACY` | Cố lấy chính xác tốt nhất có thể | Tác vụ cần điểm chi tiết, foreground, thời gian giới hạn | Có thể tiêu pin hơn; không bảo đảm ≤X m |
| `PRIORITY_BALANCED_POWER_ACCURACY` | Cân bằng độ chính xác và năng lượng | Gắn vị trí gần đúng/hiện trường không cần chứng cứ cm | Tùy môi trường, accuracy có thể lớn |
| `PRIORITY_LOW_POWER` | Giảm điện năng hơn | Thông tin vùng/ít khẩn cấp | Có thể ít chính xác và chậm hơn |
| `PRIORITY_PASSIVE` | Nhận opportunistic fixes từ các yêu cầu khác | Dùng cập nhật tình cờ, không đòi fix độc lập | **Không bảo đảm** có callback nếu không app nào tạo fix |

**Không hiểu `PRIORITY_HIGH_ACCURACY` là lệnh bật GPS duy nhất.** FLP quyết định nguồn và kết hợp tín hiệu; không chọn trực tiếp chip GNSS trong request này.

### `waitForAccurateLocation`

`LocationRequest.Builder.setWaitForAccurateLocation(true)` áp dụng với high accuracy theo contract: có thể **trì hoãn fix đầu có sai số lớn** trong một khoảng ngắn để chờ mẫu tốt hơn. Đây là đánh đổi accuracy–latency; **không phải** cam kết nhận fix tốt. Nếu UX cần hiện kết quả gần đúng nhanh rồi nâng dần, hãy thiết kế UI và policy theo đặc tính này.

## 19. Batching, minimum distance và chi phí wakeups

Trong hệ thống thu cập nhật khi user di chuyển:

~~~text
interval = 10 s
maxUpdateDelay = 60 s
minDistance = 25 m

→ OS có thể tính fix thường xuyên theo nhu cầu các app,
  nhưng đẩy callback cho app theo batch.
→ App được đánh thức ít lần hơn trong trường hợp hỗ trợ.
→ Vị trí trên UI có thể trễ tới mức không phù hợp dẫn đường.
→ Batch cần sắp xếp/kiểm tra timestamp trước khi xử lý.
~~~

Điều này tốt cho lịch sử di chuyển **không cần realtime** hơn là con trỏ navigation live.

**Rủi ro ordering:** các batch có thể xuất hiện thứ tự khác nhau khi so giữa batches. Không đơn giản append từng callback vào lịch sử rồi giả sử mọi thời điểm tăng dần; kiểm tra `elapsedRealtimeNanos`/timestamp, sequence nếu lưu, bỏ duplicates và giới hạn dữ liệu theo retention.

### `minUpdateDistanceMeters` không phải ngưỡng tuyệt đối tính từ vị trí thực

Đây là điều kiện/hint giữa các updates do hệ thống ước lượng; noise và độ chính xác fix có thể khiến điểm nhảy. Không sử dụng riêng distance filter để chứng minh user đã di chuyển ít nhất 25 m thật ngoài thực địa.

## 20. Android lifecycle, pin và quyền background

Một màn hình chỉ gắn vị trí khi người dùng bấm nút:

- Khi user bấm Hủy/Rời màn hình: hủy current request hoặc `removeLocationUpdates`.
- Khi Activity/Composable rời foreground và tính năng không dùng background: stop callbacks.
- Khi callback tới muộn: so generation/account/phiếu; không gắn tọa độ vào màn hình khác.
- Khi quyền bị thu hồi: dừng cập nhật và fallback.
- Khi Location Services tắt: giải thích khác với permission denied.
- Khi Battery Saver bật: kết quả có thể chậm/thưa; đừng liên tục khởi động high accuracy để “chữa”.
- Khi foreground service không cần: **không** tự tạo service location chỉ để lấy một điểm.

### Nếu cần background thực sự

Tracking ca làm việc hoặc navigation nền cần xem xét riêng:

- Android 10+ có quyền background location trong các use case nhất định; Android 11+ có quy tắc yêu cầu theo các bước.
- Android foreground service có location type, permission/notification/background-start restrictions theo OS/target SDK; phải đối chiếu phiên bản.
- Background location có thể bị throttled mạnh và tăng năng lượng; không hứa callback mỗi 2 giây khi app nền.
- Người dùng phải biết rõ chức năng và có nút tắt/stop; dữ liệu server cũng cần retention/authorization.
- Nếu ứng dụng chỉ xem bản đồ hoặc gắn tọa độ một lần, background permission thường **không hợp lý**.

## 21. Android: tốc độ mẫu và tốc độ vẽ bản đồ khác nhau

Một lỗi phổ biến là render map/camera mỗi lần có location update, dù UI đang chạy animation khác hoặc update đến theo batch.

### Tách ba vòng

1. **Sampling**: FLP phát điểm theo policy location.
2. **Domain acceptance**: kiểm tra quality, timestamp, user intent và quyền.
3. **Rendering**: Map UI chọn điểm đủ mới để vẽ, có thể làm mượt vị trí/heading **nhưng không được giả dữ liệu đo**.

Nếu sampling 1 Hz, không có nghĩa phải gọi backend reverse geocoding mỗi giây hoặc vẽ lại toàn bộ map tiles. Lưu/đánh dấu điểm đã chọn đúng provenance; smoothing chỉ ảnh hưởng hiển thị nếu không được dùng làm evidence.

### Map camera

Khi người dùng kéo bản đồ để chọn địa chỉ khác, **đừng tự recenter mỗi callback vị trí**. Chỉ follow current location khi user đã bật chế độ Follow; thoát Follow khi họ tương tác thủ công, cho nút **“Về vị trí của tôi”** để bật lại.

## 22. Android: lỗi thường gặp và phản ứng

| Tín hiệu | Không nên suy | Nên làm |
|---|---|---|
| `getLastLocation()==null` | Máy không có GPS | Có thể chưa có cached fix; thử current hoặc manual |
| Cached location 20 phút cũ | Vị trí hiện tại | Đánh dấu stale, không tự gắn |
| Current request trả `null` | Permission denied chắc chắn | Deadline/availability/provider; kiểm tra riêng |
| `SecurityException` | Network error | Recheck quyền, fallback |
| Có Coarse, không Fine | Không thể dùng vị trí | Cho vùng gần đúng nếu policy chấp nhận |
| `Location.accuracy=200 m` | Chắc đứng sai 200 m | Đây là ước lượng uncertainty, so policy |
| GPS không fix trong nhà | Phần cứng hỏng | Môi trường, thời gian, vị trí thủ công |
| `PRIORITY_PASSIVE` không gọi callback | OS bị hỏng | Không có yêu cầu khác tạo fix |
| `setIntervalMillis(1_000)` | Callback chắc mỗi 1 s | Chỉ hint, background/power policy có thể chậm |
| Request high accuracy đến deadline không đạt | Cứ chờ mãi | Dừng, báo chưa đủ chất lượng và fallback |

## 23. Khi nào nên dùng API Android `LocationManager`?

Đối với app trên thiết bị **không có Google Play services**, có thể dùng Android framework `LocationManager` với provider và listeners phù hợp. Tuy nhiên:

- Danh sách provider/hardware không đồng nghĩa có fix.
- GPS_PROVIDER có thể không hoạt động trong nhà hoặc bị user tắt location.
- NETWORK_PROVIDER có yêu cầu và độ chính xác khác.
- Timeout/cancellation/lifecycle vẫn phải xây.
- Chọn provider không có nghĩa app luôn được kết quả với độ chính xác yêu cầu.
- Quy tắc permission/foreground/background Android vẫn áp dụng.

**Không viết fallback tự chuyển từ FLP sang framework rồi để cả hai cùng chạy liên tục**; phải có một owner/cấu hình nguồn rõ để tránh tiêu pin kép và update trùng.

## 24. iOS: Core Location quản lý accuracy và nguồn năng lượng

Trên iOS, **Core Location** hợp nhất nhiều nguồn vị trí theo quyền, phần cứng và điều kiện hệ thống. `CLLocationManager` cho phép app chỉ định `desiredAccuracy`, `distanceFilter`, loại hoạt động và vòng đời.

Các lựa chọn:

| iOS API | Mục tiêu | Điểm cần biết |
|---|---|---|
| `CLLocationManager.requestLocation()` | Một fix hiện tại | Manager tự dừng sau result/error theo contract; có thể chờ vài giây |
| `CLLocationManager.startUpdatingLocation()` | Chuỗi updates | **Phải gọi stop** khi không cần; quản lý accuracy/distance |
| `CLLocationUpdate.liveUpdates(...)` | Dòng updates Swift Concurrency trên OS hỗ trợ | Quản lý Task/session authorization/availability đúng deployment target |
| `startMonitoringSignificantLocationChanges()` | Thay đổi vị trí lớn | Không phù hợp dẫn đường mỗi giây; xem policy background |
| Region monitoring / `CLMonitor` | Vào/ra khu vực | Không thay cho lấy tọa độ liên tục và không đảm bảo sự kiện đúng từng giây |
| Vị trí đã lưu với timestamp | Reuse nếu đủ mới | Có thể stale; app phải áp quality gate |

**Không suy cần tạo `CLLocationManager` mới để có fix mới**. Giữ manager bởi owner có lifecycle rõ, đăng ký delegate thích hợp, gọi stop/cancel đúng lúc.

## 25. iOS Info.plist và full/reduced accuracy

Nếu app chỉ xin vị trí khi đang sử dụng:

~~~xml
<key>NSLocationWhenInUseUsageDescription</key>
<string>Dùng vị trí khi bạn chọn Gắn vị trí cho phiếu hiện trường. Bạn vẫn có thể nhập địa chỉ thủ công.</string>
~~~

Nếu sản phẩm phù hợp chỉ cần reduced accuracy từ đầu, Apple có **`NSLocationDefaultAccuracyReduced`** đặt true để thể hiện lựa chọn ít chính xác hơn theo chính sách nền tảng.

### Trạng thái quyền

- `.notDetermined`: chưa quyết định quyền tương ứng.
- `.authorizedWhenInUse` hoặc `.authorizedAlways`: phạm vi authorization có thể cho phép tác vụ foreground.
- `.denied`: user đã từ chối/tắt cho app.
- `.restricted`: bị hạn chế bởi policy/Screen Time/MDM.
- `.accuracyAuthorization == .reducedAccuracy`: dữ liệu bị giới hạn ở cấp gần đúng.
- `.accuracyAuthorization == .fullAccuracy`: có thể yêu cầu accuracy chi tiết hơn, **nhưng không bảo đảm fix đạt**.

Nếu reduced accuracy, tăng `desiredAccuracy` lên `kCLLocationAccuracyBest` **không tự nâng độ chính xác**. Apple cho biết yêu cầu khác reduced trong trường hợp này không làm dữ liệu trả về chính xác hơn.

### Temporary full accuracy

Khi thực sự cần dùng chính xác cao **cho một hành động cụ thể**, có thể dùng:

- Usage dictionary `NSLocationTemporaryUsageDescriptionDictionary` với purpose key.
- `requestTemporaryFullAccuracyAuthorization(withPurposeKey:)` theo OS/SDK hỗ trợ.
- Giải thích lợi ích, phạm vi và fallback khi user không đồng ý.

Không tự xin temporary precise khi user chỉ xem các điểm trên bản đồ hoặc khi dữ liệu gần đúng đã đủ.

## 26. iOS: một fix bằng `requestLocation()`

Apple khuyến nghị `requestLocation()` khi app muốn **một** vị trí hiện tại mà không cần giữ standard service hoạt động lâu. API có thể cung cấp fix **kém chính xác hơn desiredAccuracy** nếu đạt mức mong muốn mất quá lâu.

### Class minh họa cho iOS 17+

~~~swift
import CoreLocation
import Foundation

final class OneShotLocationOwner:
    NSObject, CLLocationManagerDelegate {

    private let manager = CLLocationManager()
    private var currentRequest: UUID?
    private var completion: ((CLLocation?) -> Void)?

    override init() {
        super.init()
        manager.delegate = self
        manager.desiredAccuracy =
            kCLLocationAccuracyHundredMeters
        manager.distanceFilter = 50
    }

    func userTappedUseLocation(
        completion: @escaping (CLLocation?) -> Void
    ) {
        cancel()
        self.completion = completion
        currentRequest = UUID()

        switch manager.authorizationStatus {
        case .authorizedWhenInUse, .authorizedAlways:
            manager.requestLocation()

        case .notDetermined:
            manager.requestWhenInUseAuthorization()

        case .denied, .restricted:
            finish(nil)

        @unknown default:
            finish(nil)
        }
    }

    func locationManagerDidChangeAuthorization(
        _ manager: CLLocationManager
    ) {
        guard currentRequest != nil else { return }

        switch manager.authorizationStatus {
        case .authorizedWhenInUse, .authorizedAlways:
            manager.requestLocation()

        case .denied, .restricted:
            finish(nil)

        case .notDetermined:
            break

        @unknown default:
            finish(nil)
        }
    }

    func locationManager(
        _ manager: CLLocationManager,
        didUpdateLocations locations: [CLLocation]
    ) {
        guard currentRequest != nil else { return }
        finish(locations.last)
    }

    func locationManager(
        _ manager: CLLocationManager,
        didFailWithError error: Error
    ) {
        guard currentRequest != nil else { return }
        finish(nil)
    }

    func cancel() {
        currentRequest = nil
        completion = nil
        manager.stopUpdatingLocation()
    }

    private func finish(_ location: CLLocation?) {
        guard currentRequest != nil else { return }
        let callback = completion
        currentRequest = nil
        completion = nil
        callback?(location)
    }
}
~~~

**Giới hạn và trách nhiệm tích hợp:**

- Chạy/sở hữu `CLLocationManager` và delegate trên run loop/executor phù hợp (thông thường main) theo Core Location; cập nhật SwiftUI state trên MainActor.
- `requestLocation` có thể callback fail, null tương đương không có usable fix; không dùng lat/lon mặc định 0.
- `finish` chưa áp quality gate, chưa có soft/hard UX deadline và account/phiếu generation; caller phải kiểm tra.
- `cancel()` chỉ hủy tác vụ hiện tại theo contract; một callback cũ đến sau một lần `cancel()` rồi **request khác bắt đầu** có thể cần **request identity gắn vào callback và serial ownership**, vì Core Location delegate không đính sẵn request ID.
- Khi user rời màn hình, không tiếp tục gắn vị trí dù delegate cập nhật permission sau đó.
- Ví dụ hướng tới Core Location delegate API truyền thống, **không phải** mã đã build/test dưới mọi chế độ Swift 6 actor isolation.

Đối với hệ thống nhiều yêu cầu liên tiếp, tránh start request mới trước khi cancel/cleanup phiên cũ hoặc dùng **một serialized location owner**; late callbacks của location manager cần guard bằng màn hình/intent generation.

## 27. iOS kiểm tra `CLLocation` có sử dụng được hay không

iOS `CLLocation` có:

- `timestamp`: thời điểm tạo vị trí.
- `horizontalAccuracy`: bán kính uncertainty ngang bằng mét, **âm** nếu invalid.
- `coordinate.latitude`/`longitude`: WGS84 coordinate.
- `verticalAccuracy`: độ chính xác độ cao; chỉ cần khi nghiệp vụ yêu cầu.
- `speed`, `course`: hữu ích khi di chuyển nhưng có thể invalid/noisy.

### Hàm chấp nhận mẫu minh họa

~~~swift
import CoreLocation
import Foundation

struct LocationGoal {
    let maxAgeSeconds: TimeInterval
    let maxHorizontalAccuracyMeters: CLLocationAccuracy
}

func locationIsUsable(
    _ location: CLLocation,
    goal: LocationGoal,
    now: Date = Date()
) -> Bool {
    let age = now.timeIntervalSince(location.timestamp)
    guard age >= 0 && age <= goal.maxAgeSeconds else {
        return false
    }

    let accuracy = location.horizontalAccuracy
    guard accuracy.isFinite,
          accuracy >= 0,
          accuracy <= goal.maxHorizontalAccuracyMeters
    else {
        return false
    }

    let latitude = location.coordinate.latitude
    let longitude = location.coordinate.longitude

    return latitude.isFinite &&
        longitude.isFinite &&
        (-90.0...90.0).contains(latitude) &&
        (-180.0...180.0).contains(longitude)
}
~~~

Mục tiêu ví dụ: age ≤30 s, horizontalAccuracy ≤100 m. Với iOS **reduced accuracy**, mục tiêu quá nghiêm có thể không đạt; UI không nên yêu cầu lại vô hạn.

**Giới hạn:** `now` và `timestamp` là wall-clock dates, nên hệ thống cần xử lý clock changes/future samples (ví dụ reject age âm hoặc dùng session monotonic deadline riêng). Nếu lưu dữ liệu qua thiết bị/server, đừng so thời gian đo giữa hai máy như đồng hồ tuyệt đối đồng bộ.

### Location may be less accurate than desiredAccuracy

`manager.desiredAccuracy = kCLLocationAccuracyHundredMeters` chỉ là **yêu cầu chất lượng**, không phải điều kiện OS chắc trả accuracy ≤100 m. App phải kiểm tra từng `CLLocation` và có fallback.

## 28. iOS updates liên tục và `distanceFilter`

Với một màn hình **theo dõi di chuyển thật sự**, dùng standard location updates:

~~~swift
import CoreLocation

final class ForegroundTrackingOwner:
    NSObject, CLLocationManagerDelegate {

    private let manager = CLLocationManager()
    var onLocation: ((CLLocation) -> Void)?

    override init() {
        super.init()
        manager.delegate = self
        manager.desiredAccuracy =
            kCLLocationAccuracyHundredMeters
        manager.distanceFilter = 50
        manager.activityType = .other
        manager.pausesLocationUpdatesAutomatically = true
        manager.allowsBackgroundLocationUpdates = false
    }

    func startWithPermissionAlreadyChecked() {
        manager.startUpdatingLocation()
    }

    func stop() {
        manager.stopUpdatingLocation()
    }

    func locationManager(
        _ manager: CLLocationManager,
        didUpdateLocations locations: [CLLocation]
    ) {
        locations.forEach { fix in
            onLocation?(fix)
        }
    }

    func locationManager(
        _ manager: CLLocationManager,
        didFailWithError error: Error
    ) {
        // Publish problem state; do not spin startUpdatingLocation.
    }
}
~~~

**Điều kiện:** caller đã xử lý foreground When In Use permission và status, quản lý owner trên phù hợp run loop/thread, dừng khi user rời tính năng, và xử lý location quality/ordering. Đây là skeleton, không phải mã production có recovery đầy đủ.

### Vì sao `distanceFilter = 50` có thể tiết kiệm pin?

Khi chỉ cần cập nhật sau khoảng di chuyển ngang nhất định, iOS có thêm khoảng trống để giảm số updates/hardware activity. Nhưng:

- Không đảm bảo callback đúng mỗi 50 m đo thực tế.
- Noise/địa hình và confidence khiến vị trí có thể nhảy.
- Không phù hợp nếu cần theo dõi từng bước rẽ khi người dùng chỉ di chuyển rất ngắn.
- Cần đo bằng thiết bị thật; mức giảm năng lượng phụ thuộc use case.

### `pausesLocationUpdatesAutomatically`

Nếu bật, Core Location có thể **tạm dừng cập nhật** khi nhận thấy di chuyển không đáng kể theo activity type và chính sách OS, tiết kiệm pin. App cần xử lý trạng thái pause và có thể yêu cầu cập nhật lại khi tính năng thực sự cần. **Đừng diễn giải việc pause là user đã rời khu vực hoặc thiết bị hỏng.**

## 29. iOS: khi dùng các độ chính xác khác nhau

| `desiredAccuracy` hướng đến | Use case gợi ý | Tác động |
|---|---|---|
| `kCLLocationAccuracyBest` hoặc navigation-level theo hỗ trợ | Dẫn đường/chứng cứ cần chi tiết, chỉ khi user muốn | Có thể dùng nhiều tài nguyên hơn |
| `kCLLocationAccuracyNearestTenMeters` | Tính năng cần chi tiết vừa/khá | Không hứa đạt 10 m |
| `kCLLocationAccuracyHundredMeters` | Đánh dấu điểm hiện trường không yêu cầu cực chính xác | Cân bằng chất lượng và năng lượng |
| `kCLLocationAccuracyKilometer`/`ThreeKilometers` | Hiển thị vùng/tổng quan | Ít yêu cầu chi tiết hơn |
| `kCLLocationAccuracyReduced` | Tôn trọng reduced precision | Kết quả vùng gần đúng theo OS |

**“Best” không có nghĩa tọa độ chắc đúng**, cũng không phải điều kiện bảo mật bắt buộc. Với yêu cầu gần đúng, chọn thấp hơn và dừng sớm khi có fix chấp nhận được.

### Core Location có thể kết hợp nhiều subsystem

Nền tảng có thể dùng cellular, Wi-Fi, GNSS và những nguồn khác; app không nên khẳng định một coordinate **đến từ GPS vệ tinh** chỉ vì đã dùng Core Location. Với bản đồ trong nhà, GPS yếu nhưng vị trí approximate theo network vẫn có thể hữu ích.

## 30. iOS APIs cập nhật mới hơn và deployment target

Apple hiện có các luồng Swift Concurrency như `CLLocationUpdate.liveUpdates(...)`, `CLServiceSession` và `CLMonitor` trên các OS/SDK tương ứng. Những API này có thể mang sự kiện về vị trí lẫn trạng thái stationary/authorization để quản lý năng lượng.

**Không trộn code sử dụng API mới với project iOS cũ rồi khẳng định chạy được**. Kiểm tra `@available`, deployment target, capability và authorization contract trên phiên bản dự án.

### Khi nào dùng luồng mới?

- App đã áp dụng Swift Concurrency và deployment target hỗ trợ.
- Cần quản lý Task cancellation/updates theo session rõ.
- Cần tiêu thụ state diagnostics/`isStationary` từ Core Location.
- Đã hiểu cách session cấp quyền và phản hồi khi foreground/background.

Khi người dùng không cần cập nhật liên tục, **ngay cả API stream hiện đại cũng nên được dừng/hủy**. Dùng `liveUpdates` không tự biến một tracking session vô hạn thành tiết kiệm pin.

### Significant-change và geofencing

Một app chỉ cần biết người dùng tới một vùng lớn có thể xem xét significant-change/region monitoring. Đây là sự kiện hệ thống **thưa và không bảo đảm chính xác từng giây/từng mét**. Không dùng để thay thế một fix mới có độ chính xác 10 m khi user bấm Gắn vị trí cửa công trình.

## 31. iOS background location và năng lượng

Nếu app chỉ đánh dấu một điểm khi mở phiếu, lựa chọn đúng thường là **When In Use + một request rồi stop**, không yêu cầu Always.

Khi background location là nhu cầu sản phẩm thực sự:

- Phải khai báo đúng Background Modes/capability, giải thích mục đích và nhận authorization phù hợp.
- Core Location/OS có thể queue updates khi app suspended; thời điểm callback không phải real-time guarantee.
- Các API session hiện đại (`CLBackgroundActivitySession`, `CLServiceSession`) có yêu cầu vòng đời/availability; không dùng như công tắc bypass quyền của người dùng.
- Dừng tracking khi người dùng kết thúc hoặc chức năng không còn cần.
- Hạn chế retention, upload frequency và data scopes theo policy.
- Xử lý app bị kill/relaunch/background restrictions; không dựa vào việc một timer app luôn chạy.

### Bật `allowsBackgroundLocationUpdates` không tự tạo quyền

Cờ này, nếu dùng, phải đi cùng background mode, entitlement/authorization, OS policy và một use case hợp lệ. **Không bật true cho mọi `CLLocationManager` “để khỏi mất điểm”**; hành vi sai có thể tiêu pin và làm tăng bề mặt rủi ro riêng tư.

## 32. iOS: lỗi và UX gợi ý

| Core Location tình huống | Cách hiểu | Hành động |
|---|---|---|
| `.notDetermined` và user vừa bấm lấy vị trí | Chưa có quyết định OS | Giải thích rồi When In Use |
| `.denied` | Không được quyền | Nhập địa chỉ/chọn ghim; Settings khi user muốn |
| `.restricted` | Hạn chế do policy | Không xin liên tục; fallback |
| `.reducedAccuracy` | Chỉ gần đúng theo OS | Dùng mức gần đúng hoặc hướng xác minh khác |
| `horizontalAccuracy < 0` | Không có accuracy hợp lệ | Không dùng như fix chất lượng đạt |
| `CLError.locationUnknown` | Chưa xác định được fix | Chờ/thử lại hữu hạn hoặc nhập tay |
| `locationServicesEnabled() == false` | Dịch vụ định vị tắt ở cấp máy | Hướng dẫn bật nếu user chọn |
| Standard updates tự pause | OS thấy không cần cập nhật liên tục | Chờ/restart theo intent; không coi là lỗi |
| Tọa độ quá cũ | Dữ liệu không đủ mới | Không tự gắn; lấy lại |
| Background bị throttled/suspended | Giới hạn OS và năng lượng | Không hứa thời gian real-time |

**Đừng đồng nhất một lỗi `locationUnknown` với “không có GPS trên máy”**. Mạng, nhà cao tầng, service policy và thời tiết/tầm nhìn vệ tinh đều có thể làm chất lượng thay đổi.

## 33. So sánh lựa chọn Android và iOS

| Ý nghĩa | Android | iOS |
|---|---|---|
| Cache location | `getLastLocation`, custom cache quality gate | Fix gần nhất do owner/repository quản lý |
| Một fix | `getCurrentLocation(CurrentLocationRequest, token)` | `CLLocationManager.requestLocation()` |
| Cập nhật liên tục | `requestLocationUpdates(LocationRequest, ...)` | `startUpdatingLocation` / `liveUpdates` |
| Chọn accuracy | Priority + granularity + permissions | desiredAccuracy + accuracyAuthorization |
| Khoảng cách tối thiểu | `setMinUpdateDistanceMeters` | `distanceFilter` |
| Batching/giảm callbacks | `setMaxUpdateDelayMillis` | Deferral/automatic pauses/modern updates tùy API |
| Stop/cancel | `CancellationToken` / `removeLocationUpdates` | `stopUpdatingLocation` / cancel Task |
| Cấp độ chính xác permission | Fine/Coarse, Android 12+ approximate choice | Full/Reduced accuracy |
| Theo dõi nền | Background permission/FGS restrictions | Background Modes/authorization/session restrictions |
| Vấn đề chung | Cached data có thể stale, fixes có sai số, OS kiểm soát timing | Tương tự; không có cam kết thời gian/độ chính xác |

**Không chuyển đổi các enum như HIGH_ACCURACY ↔ kCLLocationAccuracyBest thành cam kết chất lượng bằng nhau.** Nền tảng dùng heuristics và phần cứng khác; tầng nghiệp vụ nên so **điều kiện chấp nhận fix thực tế**, không so tên priority.

## 34. Giao diện người dùng: nhanh nhưng không đánh tráo dữ liệu

Một luồng cân bằng UX:

~~~text
Người dùng bấm "Gắn vị trí hiện tại"
  → "Đang kiểm tra vị trí gần đây..."
  → Nếu đã có vị trí đủ age/accuracy:
       "Đã tìm được vị trí — sai số ước tính khoảng 70 m"
       [Dùng vị trí này] [Chọn trên bản đồ]
  → Nếu chưa đủ:
       "Đang xác định vị trí..."
       [Hủy] [Nhập địa chỉ]
  → Nếu đến soft deadline 5s:
       "Vị trí hiện chưa đủ chính xác"
       [Tiếp tục thử] [Dùng gần đúng nếu chấp nhận] [Nhập tay]
  → Đến hard deadline 10s:
       Dừng request không cần, hiển thị phương án thay thế
~~~

**Soft/hard deadlines ở đây là giả định UX**, không phải OS guarantees. Đối với current request 10 s, hệ điều hành có thể trả null trước/sau tùy API; UI vẫn cần chính sách dừng rõ.

### Không đe dọa hoặc gây áp lực

- Không tự bật GPS bằng cách ép người dùng cấp Always/Precise nếu tác vụ cho phép nhập tay.
- Không nói “Bạn không thể tiếp tục” khi chỉ thiếu dữ liệu vị trí tùy chọn.
- Nếu data phải được xác minh theo policy, chặn **riêng tác vụ đó**, nêu tiêu chí và cách thực hiện với thiết bị/phương pháp phù hợp.
- Một fix kém chính xác có thể được dùng như **vị trí ước lượng** nếu người dùng đã biết sai số.

## 35. Adaptive location policy: tăng chi phí khi có giá trị

Một policy **thích ứng** nên có các chế độ, không chạy high accuracy vô điều kiện:

| Chế độ | Chất lượng thực sự cần | Cách yêu cầu | Điều kiện dừng |
|---|---|---|---|
| Xem danh sách/bản đồ tài sản | Không cần vị trí thiết bị | Không mở location provider | Không có việc để stop |
| Gắn vị trí phiếu gần đúng | Tuổi ≤30s, radius ≤100–150m theo business policy | Cached/current balanced one-shot | Đã đủ/chọn manual/deadline |
| Gắn vị trí chi tiết | Tuổi ≤15s, radius ≤30m nếu đạt | High accuracy theo hành động và quyền phù hợp | Chấp nhận được hoặc hết deadline |
| Điều hướng foreground | Updates khi user di chuyển | Location updates/distanceFilter | User kết thúc/foreground-only mất |
| Lịch sử không real-time | Vị trí thưa/batch | Batching/passive/significant changes | Tắt tính năng/retention |
| Tracking nền được chấp thuận | Chính sách cụ thể và consent/OS permissions | Android FGS/background hoặc iOS background sessions | User stop hoặc policy kết thúc |

**Không nâng priority nếu user chỉ cho approximate/reduced** rồi bảo tọa độ trở nên chính xác. Cấp quyền và chất lượng thực nhận phải được xét độc lập.

### Quy tắc escalation/de-escalation

1. Bắt đầu bằng mức ít tốn pin nhất **có khả năng** đạt mục tiêu trong deadline.
2. Nếu mức đó không đạt, chỉ nâng khi chức năng thật sự cần chi tiết và phạm vi quyền cho phép.
3. Khi có fix đủ tốt, **dừng sớm**, không giữ GPS bật để chờ “tốt hơn nữa”.
4. Khi user đứng yên, giảm sampling/để OS pause nếu ứng dụng không cần updates.
5. Khi user chọn một ghim thủ công, hủy cập nhật hiện tại để không overwrite.
6. Khi rời màn hình/đổi tài khoản/phiếu, invalidate generation và release.
7. Với một hoạt động cần an toàn cao, không silently downgrade accuracy mà vẫn dán nhãn “đã xác minh”.

## 36. Bài toán chi phí năng lượng mô phỏng

Để thực hành so trade-off, dùng một mô hình **EnergyProxy giả định**, hoàn toàn không phải dữ liệu đo điện thoại:

~~~text
EnergyProxy = Σ(activeSeconds[mode] × unitCost[mode])
            + callbacks × 0,5

Giả định:
  cached-read = 0 đơn vị provider
  balanced = 1 đơn vị / giây
  high-accuracy = 4 đơn vị / giây
  callback wakeup = 0,5 đơn vị / lần
~~~

Các con số **không phải mAh, không phải thông số Android/Apple và không suy ra được pin thật**. Chúng chỉ là mô hình số để người học tập tính tổng cost.

| Phương án | Giây provider active | Callbacks | EnergyProxy |
|---|---|---:|---:|
| P1: cache đã đủ yêu cầu | 0 | 1 | 0,5 |
| P2: balanced 6s | 6 | 2 | 6 × 1 + 2 × 0,5 = **7** |
| P3: high 6s | 6 | 2 | 6 × 4 + 2 × 0,5 = **25** |

Ở đây P3 đắt hơn P2, nhưng **không có dữ liệu nào chứng minh P3 tạo fix tốt hơn**. Muốn so hợp lệ cần kèm accuracy target và latency thực đo. Một policy bị chi phối khi phương án khác đạt chất lượng tương đương, nhanh không kém và dùng năng lượng thấp hơn.

### Chọn cách đo thực tế

Đo nhiều lượt trên thiết bị thật; ghi độ mới, sai số, time-to-first-usable-fix và năng lượng. Không dùng một mô hình unit giả định để báo “tiết kiệm 70% pin” cho sản phẩm.

## 37. Late callback và đối tượng đang sở hữu request

~~~text
T0: User A chọn "Gắn vị trí" cho phiếu #42.
T1: OS đang cố lấy một fix.
T2: A kéo bản đồ, chọn ghim thủ công, bấm Xác nhận.
T3: Fix OS của T1 mới trả về.
~~~

**Sai:** callback T3 ghi đè tọa độ manual đã được xác nhận ở T2.

**Đúng:** T2 hủy request và nâng `screenGeneration`. T3 bị bỏ qua, không được đổi vị trí đã gắn.

Một record intent gợi ý:

~~~text
LocationIntent:
  requestId = "loc-42-7"
  accountId = "worker-A"
  ticketId = "42"
  screenGeneration = 7
  deadline = monotonicNow + 10s
  status = ACTIVE / CANCELLED / CONFIRMED
~~~

Trước khi dùng callback:
- Kiểm tra requestId/generation/account/ticket và user intent.
- Kiểm tra permission scope, tọa độ, quality và deadline.
- Nếu user đã chọn manual, không ghi dữ liệu tự động.
- Nếu foreground-only feature đã chuyển background, stop updates.
- Nếu callback đến sau logout, không dùng quyền phiên mới để ghi dữ liệu của phiên cũ.

**Cancel và generation guard khác nhau:** cancellation báo framework nên ngừng, guard chặn side effect nếu callback vẫn tới. Spinner dừng **không** đủ nếu provider subscription còn chạy; phải gọi `removeLocationUpdates`, `stopUpdatingLocation` hoặc hủy Task phù hợp.

## 38. Location vs map UI vs geocode

Ứng dụng bản đồ có nhiều nguồn vị trí:

| Loại điểm | Nguồn | Không chứng minh |
|---|---|---|
| Điểm công trình từ backend | Master data đã đăng ký | Nhân viên đang đứng đó |
| Thiết bị hiện tại | FLP/Core Location + timestamp/accuracy | Tọa độ chính xác tuyệt đối |
| Ghim người dùng tự chọn | UI map selection | GPS đã đo tại ghim |
| Địa chỉ được geocode | Dịch vụ chuyển địa chỉ → tọa độ | Địa chỉ thật luôn khớp một cửa cụ thể |
| Route do routing engine dựng | Dữ liệu đường/phép tính | Người dùng đã đi theo tuyến |
| Trace từ nhiều fixes | Cảm biến vị trí theo thời gian | Mọi đoạn di chuyển đều đo chính xác |

**Không phóng zoom đến độ chi tiết cửa nhà** khi estimated accuracy radius vẫn là 500 m; điều đó dễ khiến người dùng hiểu sai. Có thể vẽ vùng sai số, trạng thái Approximate và lựa chọn chỉnh ghim.

### Chế độ Follow

Khi người dùng tự kéo bản đồ, dừng auto-recenter. Chỉ follow thiết bị nếu họ bật chế độ **Theo vị trí của tôi**. Đừng gọi provider liên tục chỉ để pan tới một địa chỉ đã biết từ backend.

Map rendering, tải tiles, animation, 3D và reverse-geocoding cũng tiêu pin/network **ngoài** chi phí lấy vị trí. Không reverse-geocode mỗi sample 1 Hz nếu tác vụ chỉ cần hiển thị địa chỉ cuối cùng sau khi người dùng xác nhận.

## 39. Noise, speed và distance filter

Hai fix có thể cách nhau 40 m dù người dùng đứng yên nếu uncertainty lần lượt là 70 m và 85 m.

~~~text
Fix A: horizontalAccuracy 70 m
Fix B: horizontalAccuracy 85 m
Khoảng cách tọa độ A–B: 40 m

→ 40 m có thể chỉ do noise.
→ Không đủ khẳng định người dùng thực sự đi 40 m.
→ Không cộng 40 m vào “quãng đường đã đi” nếu cần audit.
~~~

Smoothing, map matching hoặc Kalman filtering có thể làm hiển thị mượt hơn nhưng **không làm các sample gốc trở thành chứng cứ chính xác tuyệt đối**. Phải giữ rõ provenance giữa raw fix và estimated position khi cần.

- Speed/course có thể invalid hoặc kém tin cậy khi đứng yên.
- La bàn/heading còn phụ thuộc từ trường và cách cầm điện thoại.
- Distance filter là hint dựa trên vị trí ước lượng, không bảo đảm user đã di chuyển đúng khoảng đó.
- Không xin các sensor khác chỉ vì app đã có location permission.
- Nếu người dùng dùng ghim manual, không gán heading/speed giả.

## 40. Metrics để đo latency, quality và pin

| Metric | Định nghĩa |
|---|---|
| TTFF | Thời gian từ request đến callback vị trí đầu tiên |
| TTUF | Thời gian tới fix đạt đồng thời age + accuracy + permission policy |
| Deadline miss rate | Tỷ lệ không đạt fix trước deadline |
| Accuracy P50/P95 | Phân phối horizontalAccuracy theo môi trường/thiết bị |
| Age P50/P95 | Độ cũ của fix khi được đề xuất |
| Provider active duration | Thời lượng subscription/request tồn tại |
| Callback count/batch count | Số wakeups app phải xử lý |
| Energy | Năng lượng đo trên thiết bị, theo task/phiên |
| Manual fallback rate | Tỷ lệ hoàn thành bằng ghim/địa chỉ |
| Error breakdown | Location disabled, denied, restricted, timeout, no fix |
| Task completion | Người dùng có hoàn thành phiếu mà không bị chặn vô lý? |

### Quy trình A/B test

1. Cùng tác vụ, quality target và phiên bản app.
2. Phân tách thiết bị, indoor/outdoor, Wi-Fi/cellular, pin/nhiệt, quyền Coarse/Fine hoặc Reduced/Full.
3. Có lượt cold start và warm cache; không trộn như cùng điều kiện.
4. Đo kết quả nhiều lần, P50/P95, không chọn một lần may mắn.
5. Giữ baseline không bật location để ước lượng chi phí tăng.
6. Không upload lat/lon thật vào analytics nếu không cần; chỉ ghi metric quality/latency đã được phép và giảm khả năng nhận diện.
7. Không kết luận tiết kiệm pin từ emulator/simulator khi chưa có đo thực.

**Android:** Perfetto, Android Studio Profiler, Battery Historian/công cụ năng lượng phù hợp build và devices. **iOS:** Xcode Instruments Energy, Location và diagnostics theo phiên bản Xcode/OS. Tên/instrument có thể đổi theo bộ công cụ; ghi rõ thiết bị và phép đo.

## 41. Bảo mật và vòng đời dữ liệu vị trí

Permission OS **không phải** giấy phép upload mọi tọa độ:

- Xác định hành động cần dữ liệu, không track toàn bộ ca làm việc nếu chỉ cần một điểm.
- Nói rõ dữ liệu được dùng local hay gửi server, thời gian lưu và ai có quyền xem.
- Chỉ gửi tọa độ khi người dùng xác nhận nếu đó là contract nghiệp vụ.
- Chặn cross-account: dữ liệu/phiếu của A không hiện trong phiên B sau logout.
- Local draft offline chưa đồng nghĩa server đã xác nhận; backend vẫn kiểm tra quyền và có thể trả 403/409.
- Nếu user không cấp Precise, không ép buộc khi phương án nhập tay vẫn hợp lệ.
- Không log lat/lon/địa chỉ chi tiết, ảnh chứa GPS EXIF, token hoặc timestamp định danh khi không cần.
- Nếu chỉ cần vùng/quận, không giữ mọi sample chi tiết vô hạn.
- Giữ `source=DEVICE_FIX/MANUAL/GEOCODED`, `capturedAt`, `accuracy` nếu đo từ OS và `syncStatus` theo policy.
- Dữ liệu đã chọn thủ công không được tự gắn nhãn “GPS verified”.

### Logout và callback cũ

Một request owner A có thể trả result sau khi B đăng nhập. Request cần account generation và server authorization riêng; không cho callback A ghi vào bản nháp hoặc queue của B, kể cả lúc OS permission vẫn granted ở cấp app.

## 42. Các lỗi dễ hiểu nhầm

| Hiện tượng | Cách hiểu sai | Cách xử lý |
|---|---|---|
| Cached fix 30 phút cũ | “Vị trí hiện tại” | Kiểm tra age và lấy lại |
| Fix age 2s, accuracy 500m | “Mới là đủ” | Cần xét accuracy |
| Android Fine granted | “Đảm bảo trong 10m” | Check quality thực nhận |
| iOS Reduced Accuracy | “Tăng desiredAccuracy là xong” | Không; tôn trọng quyền |
| High accuracy không fix trong tầng hầm | “App bị hỏng” | Deadline/fallback, môi trường |
| Android passive không callback | “FLP không hoạt động” | Không có app khác tạo fix |
| iOS auto-pause | “Location mất quyền” | Xem activity/lifecycle |
| Android batch trả điểm cũ | “User vừa quay lại vị trí đó” | Kiểm tra timestamp/order |
| Người dùng kéo map | Camera tự recenter mỗi update | Tắt Follow khi user tương tác |
| Mạng mất nhưng GPS có fix | Chặn mọi location | Offline local nếu OS cho phép |
| Server upload 403 | Xin lại OS Fine | Backend authorization riêng |
| Thiết bị không có Play Services | Máy không có GPS | Xem framework provider |
| Callback A về sau login B | Gắn tọa độ cho B | Generation/account guard |

## 43. Ma trận kiểm thử cân bằng accuracy, latency và pin

Các ca sau là **kế hoạch kiểm thử**, không phải kết quả đã chạy. Mỗi ca cần ghi **PASS / FAIL / BLOCKED / NOT RUN**, OS version, fixture, thời điểm request và expected/actual.

| ID | Điều kiện / hành động | Kết quả mong đợi |
|---|---|---|
| LM-01 | Mở map tài sản mà không cần user location | Không xin quyền, không khởi động provider |
| LM-02 | User chỉ nhập địa chỉ | Không bắt xin GPS |
| LM-03 | Cached fix 2 s, accuracy 60 m, target 100 m/30 s | Quality gate chấp nhận theo policy |
| LM-04 | Cached fix 45 s, accuracy 50 m | Loại vì stale, không tự gắn |
| LM-05 | Current fix 1 s, accuracy 250 m | Loại vì accuracy vượt target |
| LM-06 | Fix accuracy field missing/invalid | Không coi là sai số 0 |
| LM-07 | Lat/lon NaN/ngoài phạm vi | Không dùng hoặc lưu |
| LM-08 | Sample timestamp trong tương lai | Chặn/diagnose clock anomaly |
| LM-09 | Android elapsedRealtimeNanos hợp lệ | Tính age với monotonic time |
| LM-10 | Android elapsedRealtime khác boot/device | Không so trực tiếp giữa thiết bị/reboot |
| LM-11 | iOS timestamp Date quá cũ | Không hiển thị current position |
| LM-12 | TTFF nhanh nhưng quality không đạt | TTUF vẫn chưa đạt |
| LM-13 | Soft deadline 5 s chưa đủ quality | UX nêu chất lượng và lựa chọn |
| LM-14 | Hard deadline 10 s | Hủy/stop resource, fallback |
| LM-15 | User chọn thử lại sau deadline | Request mới theo intent rõ, không giữ old timer |
| LM-16 | Android chỉ khai báo Coarse | Không đòi fine nếu use case không cần |
| LM-17 | Android 12+ request Fine không kèm Coarse | Test phát hiện flow không đúng |
| LM-18 | Android user chọn Approximate | App dùng coarse/fallback, không xem là fine |
| LM-19 | Android precise → approximate trong Settings | Process/permission state khôi phục an toàn |
| LM-20 | Android one-time permission hết hiệu lực | Recheck, không dùng biến granted vĩnh viễn |
| LM-21 | FLP không có trên thiết bị AOSP | Xử lý thiếu Play services, provider fallback phù hợp |
| LM-22 | Android `getLastLocation()==null` | Không xem là hardware absent |
| LM-23 | `getLastLocation` trả fix 30 phút cũ | Quality gate loại, có one-shot/manual |
| LM-24 | FLP `getCurrentLocation` trả null | Timeout/unavailable, không dùng tọa độ (0,0) |
| LM-25 | FLP current bị hủy trước callback | Callback cũ không gắn location |
| LM-26 | FLP success sau logout | Account/generation guard loại |
| LM-27 | Android `SecurityException` lúc request | Recheck quyền, fallback |
| LM-28 | Android Location Services tắt | Nêu system-disabled, không nhầm permission |
| LM-29 | FLP priority balanced được chọn | Không tự bật high accuracy nếu quality đủ |
| LM-30 | High accuracy vẫn trả fix kém ở tầng hầm | Deadline/fallback, không hứa ≤10 m |
| LM-31 | PASSIVE không có callbacks | Không xem là OS failure |
| LM-32 | setIntervalMillis 10 s nhưng callback trễ | Không coi interval là SLA |
| LM-33 | setMinUpdateIntervalMillis được cấu hình | Bảo vệ callback rate khi các app khác update nhanh |
| LM-34 | setMinUpdateDistanceMeters 25 m | Không dùng làm chứng cứ di chuyển đúng 25 m |
| LM-35 | maxUpdateDelayMillis lớn và batches | Ứng dụng chấp nhận latency, xử lý ordering |
| LM-36 | Batch tới khác thứ tự thời gian giữa batches | Sắp/merge theo timestamp, không lùi progress sai |
| LM-37 | LocationRequest hết duration | Không giữ subscription vô hạn |
| LM-38 | RemoveLocationUpdates khi rời màn hình | Không còn provider activity không cần |
| LM-39 | Hai màn tạo stream cùng feature | Shared owner tránh duplicate requests |
| LM-40 | Android user kéo bản đồ khi Follow bật | Dừng auto-recenter sau thao tác |
| LM-41 | Android app foreground-only bị background | Dừng/huỷ location phù hợp |
| LM-42 | Android background throttling | Không hứa sample từng giây |
| LM-43 | Android battery saver bật | Hiển thị chất lượng thực, không retry dày |
| LM-44 | iOS thiếu NSLocationWhenInUseUsageDescription | Bắt lỗi cấu hình trước release |
| LM-45 | iOS status notDetermined | Xin đúng ngữ cảnh, không lúc splash |
| LM-46 | iOS denied | Manual fallback, Settings theo user action |
| LM-47 | iOS restricted do policy | Không hứa Settings chắc sửa được |
| LM-48 | iOS Reduced Accuracy | Không tự nâng thành full bằng desiredAccuracy |
| LM-49 | iOS Full Accuracy nhưng accuracy 400 m | Quality gate vẫn loại |
| LM-50 | iOS Allow Once hết hiệu lực | Kiểm tra quyền lại lần sau |
| LM-51 | iOS requestLocation lần một | Một fix hoặc error, không giữ tracking |
| LM-52 | iOS requestLocation trả kém desiredAccuracy | Không tự gọi là chính xác yêu cầu |
| LM-53 | iOS CLLocation horizontalAccuracy âm | Loại sample |
| LM-54 | iOS location timestamp trong tương lai | Loại/diagnose, không dùng |
| LM-55 | iOS requestLocation bị cancel | Delegate cũ không ghi đè dữ liệu |
| LM-56 | iOS startUpdatingLocation liên tục | Stop đúng lúc user rời feature |
| LM-57 | iOS distanceFilter 50 m | Chấp nhận update rate thưa, không guarantee chính xác 50 m |
| LM-58 | iOS automatic pauses khi đứng yên | Không gán là mất permission |
| LM-59 | iOS activityType khác use case | QA phát hiện cấu hình sai |
| LM-60 | iOS locationServicesEnabled false | Hướng dẫn bật hoặc nhập thủ công |
| LM-61 | iOS temporary full accuracy | Purpose key hợp lệ, chỉ khi thật sự cần |
| LM-62 | iOS background tracking bị suspended | Không suy callback sẽ tới real-time |
| LM-63 | iOS Task liveUpdates bị hủy | Không tiếp tục xử lý vị trí sau hủy |
| LM-64 | Geofence event đến trễ | Không dùng làm định vị chính xác từng giây |
| LM-65 | Hai fixes noisy người đứng yên | Không cộng sai thành quãng đường thật |
| LM-66 | Cached fix ở vị trí xa thực tế | Age/quality/source verification tránh gắn sai |
| LM-67 | User chọn ghim manual khi OS request pending | Không ghi đè manual bằng callback về trễ |
| LM-68 | User chuyển account A → B | Không gắn location A cho B |
| LM-69 | Worker offline nhưng OS vẫn cung cấp fix | Lưu local nếu policy cho phép, không báo synced |
| LM-70 | Backend 403 upload vị trí | Không đòi OS Fine lại; authorization riêng |
| LM-71 | Map tile loading lâu nhưng location đã có | Phân loại map network khác GPS latency |
| LM-72 | Reverse geocoding mất mạng | Giữ fix local hoặc manual; không gọi sensor failed |
| LM-73 | Phóng quá sâu với accuracy 500 m | Hiện vòng sai số/label gần đúng |
| LM-74 | Map camera tự recenter dù user kéo | Tôn trọng Follow mode |
| LM-75 | Trong nhà không GNSS fix | Deadline/manual, không yêu cầu Always |
| LM-76 | Telemetry gửi lat/lon/raw locations | Phát hiện privacy leak, giảm dữ liệu |
| LM-77 | Android/iOS emulator giả lập chuyển động | Test logic, không suy battery mAh thật |
| LM-78 | Chạy battery tests bằng thiết bị thật | Có baseline, P50/P95 và môi trường đo |
| LM-79 | VoiceOver/TalkBack với location quality | Đọc “gần đúng/chưa đủ” và fallback |
| LM-80 | Dynamic Type/font scale lớn | Nút Hủy/Thử lại/Nhập tay còn thao tác được |

### Phân chia tầng test

- **Unit:** quality gate, tuổi mẫu, permission scope, deadline, energy proxy, generation, policy transitions.
- **Integration:** fake FLP/Core Location delegate, OS permissions, provider disabled, late callback và local draft transaction.
- **Device:** indoor/outdoor, battery saver, one-time permission, reduced accuracy, GPS signal/route mạng, hệ điều hành và firmware.
- **Map UX:** follow mode, vùng sai số, ghim thủ công, tile/network errors và accessibility.
- **Security:** cross-account isolation, auth 403, retention và tránh log tọa độ thật.

Mỗi trường hợp được thiết kế mà chưa chạy phải ghi **NOT RUN**. Với so sánh năng lượng, ghi rõ **mAh/J đo được bằng công cụ nào**; không xem EnergyProxy mô phỏng là benchmark.

## 44. Bài thực hành tổng hợp: chọn fix đủ dùng trước deadline

### 44.1. Bối cảnh và các giả định duy nhất

Nhân viên **worker-A** gắn vị trí cho phiếu bảo trì **#42** bằng hai máy:

- **Android A:** Android 14, API 34, Google Play services FLP có sẵn, user đã cấp **Fine** và Coarse theo OS. App khởi đầu có thể thử balanced rồi nâng high accuracy khi cần.
- **iPhone I:** iOS 17, user đã cấp **When In Use nhưng Reduced Accuracy**. App không được tự coi reduced là full.
- Cả hai có database/phiếu nháp riêng; không tự hợp nhất tọa độ hai thiết bị thành một bản server.
- Backend đang có phiếu #42 **revision 5**; chưa có location mới được server xác nhận.
- **Quality target để gắn tự động:** sample age ≤30 giây **và** estimated horizontal accuracy ≤100 mét. Nếu không đạt, user có thể chọn vị trí **gần đúng có nhãn** hoặc chọn **ghim thủ công**.
- **Soft deadline:** 5 giây tính từ lần bấm nút. **Hard deadline:** 10 giây. Cả hai deadline là chính sách học tập giả định, không phải OS guarantee.
- User chỉ chủ động xác nhận vị trí cho phiếu sau khi UI hiển thị nguồn/độ chính xác.
- EnergyProxy của bài: balanced = 1 đơn vị/giây active; high = 4 đơn vị/giây; mỗi callback = 0,5 đơn vị. Đọc cached location không làm provider active và **không tính callback** cho proxy lần này.
- Không có request ngoài timeline, không có dữ kiện tọa độ cụ thể để làm phép đo khoảng cách giữa hai điểm.
- Thời gian đều thuộc **15/12/2026, UTC+7**; timestamp và callback được cho chính xác đến giây theo fixture.

### 44.2. Timeline liên tục T0–T15

| Mốc | Giờ | Diễn biến |
|---|---|---|
| T0 | 09:00:00 | Android A bấm **Gắn vị trí**. FLP cache có fix lúc **08:59:15**, accuracy **50 m**; Android vẫn có quyền Fine. |
| T1 | 09:00:00 | Cache không đạt policy nên app bật **balanced stream**, chỉ để phục vụ request này. |
| T2 | 09:00:02 | Balanced callback với fix đo lúc **09:00:01**, accuracy **160 m**; chưa đạt target. Balanced stream vẫn active. |
| T3 | 09:00:05 | Soft deadline tới. Chưa có fix đạt quality. Android A vẫn muốn gắn vị trí, app **dừng balanced**, chuyển sang **high-accuracy request** cho tới hard deadline. |
| T4 | 09:00:08 | High-accuracy callback với fix đo lúc **09:00:07**, accuracy **65 m**. Cùng lúc Android mất mạng, nhưng OS vẫn có fix này theo fixture. Request được dừng ngay. |
| T5 | 09:00:09 | User A xác nhận dùng fix 65 m; app **commit local draft** với operation **op-a1**. Chưa có server acknowledgment. |
| T6 | 09:00:30 | User mở bản đồ các điểm công trình lấy từ local/server cache, không bật Follow; app **không** yêu cầu vị trí thiết bị. |
| T7 | 09:02:00 | Trên iPhone I, A bấm **Gắn vị trí**; local last fix đo lúc **09:01:50**, accuracy **750 m**. Permission chỉ Reduced. |
| T8 | 09:02:02 | `requestLocation()` trả fix đo lúc **09:02:01**, accuracy **500 m**; vẫn không đạt quality target tự động. One-shot request kết thúc. |
| T9 | 09:02:03 | A chủ động bấm **Lấy lại vị trí** trên iPhone. Một request mới bắt đầu. |
| T10 | 09:02:04 | A kéo bản đồ, chọn **ghim thủ công** rồi xác nhận; app hủy pending location request và ghi `source=MANUAL` vào form. |
| T11 | 09:02:06 | Delegate trả một fix trễ của request cũ, accuracy **550 m**. Request đã bị hủy, screen generation không còn khớp. |
| T12 | 09:03:00 | Android A có mạng lại; worker-A logout và **worker-B login**. Operation op-a1 và tọa độ nháp A phải cô lập, không gửi bằng token B. |
| T13 | 09:04:00 | iPhone I offline; A **commit local draft** của phiếu #42 với ghim thủ công, operation **op-i1**. |
| T14 | 09:05:00 | iPhone I reconnect và cố đồng bộ op-i1; backend trả **403** vì quyền sửa phiếu #42 của A đã bị thu hồi. Không có mutation được xác nhận. |
| T15 | 09:06:00 | Android B chỉ xem bản đồ tài sản; không có lệnh gắn vị trí mới. Backend #42 vẫn giữ revision 5. |

**Các điều kiện kết thúc:** Android A có đúng một fix đủ target được user xác nhận; iPhone I có đúng một vị trí **manual** được user xác nhận. Không có server ack cho op-a1 hoặc op-i1. Không có location stream nào cần tiếp tục sau T4 hoặc T10.

### 44.3. Câu hỏi thực hành

1. T0, cached fix Android có age bao nhiêu giây? Vì sao accuracy 50 m vẫn chưa đủ?
2. T2, fix balanced có age tại callback bao nhiêu? Nó thất bại tiêu chí nào?
3. T3, soft deadline 5 s có nghĩa app bắt buộc đã nhận được tọa độ ≤100 m không?
4. T4, fix high accuracy có age bao nhiêu? Nó có đạt chất lượng tự động không?
5. T4, mất mạng đồng thời có bắt buộc làm GPS/FLP không trả fix được không?
6. T5, app được nói **“Đã lưu trên thiết bị”** hay **“Đã đồng bộ”**?
7. T6, khi user chỉ xem map tài sản với Follow tắt, có lý do bật location stream không?
8. T7, iPhone cached fix age là bao nhiêu? Nó thất bại tuổi hay accuracy?
9. T8, iPhone requestLocation trả fix mới, tại sao không đạt target?
10. T8, Reduced Accuracy khác `horizontalAccuracy=500 m` như thế nào?
11. T9–T11, callback trễ phải được xử lý thế nào sau khi A xác nhận ghim manual?
12. T12, có thể dùng token worker-B để gửi op-a1 hoặc cho B xem tọa độ của A không?
13. T14, backend 403 chứng minh gì và không chứng minh gì về OS location permission?
14. T15, server revision có tự tăng vì local drafts đã commit không?
15. Tính **EnergyProxy Android** từ T1 tới T4: balanced active 5 s, high active 3 s, **2 callback**. Kết quả bao nhiêu?
16. Nếu ngay T0 cached fix Android chỉ 10 s cũ, accuracy 50 m, user vẫn chọn dùng, về lý thuyết có cần kích hoạt provider để đạt quality target không?
17. Thiết kế tối thiểu 12 test từ ma trận, gồm stale cache, accuracy kém, Android 12+ approximate, Reduced iOS, callback late, manual, offline, account switch, 403 và energy.
18. Phân biệt **source=MANUAL**, **source=CURRENT_FIX** và một địa chỉ geocoded trong báo cáo kiểm tra.

### 44.4. Bài cần nộp

Người học lập bảng theo T0–T15 với: active request/mode, age, horizontalAccuracy, quality decision, user intent, nguồn vị trí được xác nhận, thời điểm stop/cancel, trạng thái local draft và backend sync. Tính EnergyProxy đúng giả định, ghi rõ đơn vị là **đơn vị mô phỏng**, không phải mAh.

Mọi test chưa chạy phải ghi **NOT RUN**. Không cộng 2 local drafts thành một tọa độ server và không suy callback late đã tự gắn vị trí.

## 45. Đáp án tự đối chiếu bài thực hành

<details>
<summary>Mở đáp án sau khi đã tự giải và lập bảng trạng thái T0–T15</summary>

**1. T0 — Android cached fix:** 09:00:00 trừ 08:59:15 = **45 giây**. Accuracy 50 m đủ target 100 m nhưng age 45 s **vượt ngưỡng 30 s**, nên fix **STALE**. Không được âm thầm gắn như vị trí hiện tại.

**2. T2 — balanced fix:** đo lúc 09:00:01, callback 09:00:02 nên age = **1 giây**. Freshness đạt, nhưng accuracy **160 m >100 m**; chưa qua quality gate. App có thể hiển thị gần đúng có nhãn, nhưng không gắn “đủ target” tự động.

**3. T3 — soft deadline:** không phải cam kết OS phải đạt target. Đây là thời điểm UX/policy xét có cần tiếp tục, đổi mức yêu cầu hoặc fallback. Dữ kiện bài nói worker-A vẫn muốn thử và có Fine permission, nên app dừng balanced, chuyển high accuracy **có giới hạn** tới hard deadline.

**4. T4 — high fix:** đo lúc 09:00:07, callback 09:00:08 nên age = **1 giây**; accuracy **65 m ≤100 m**. Fix đạt age và accuracy. User được hiển thị ước lượng sai số rồi xác nhận ở T5; không gọi accuracy 65 m là bảo đảm vị trí thật nằm trong 65 m.

**5. T4 — mất mạng:** không tự chứng minh OS không thể cung cấp vị trí. GNSS và một số nguồn hệ thống có thể cho fix khi không có internet; hiệu quả thực tùy môi trường/thiết bị. Bài **đã cung cấp callback high accuracy** nên chấp nhận như fixture. Không suy lần nào offline cũng có fix.

**6. T5 — commit:** Android local draft được commit với **op-a1**, không có server ack; UI đúng là **“Đã lưu trên thiết bị — chờ đồng bộ”**. Không nói “Đã đồng bộ”.

**7. T6 — bản đồ overview:** không cần kích hoạt provider vì user chỉ xem dữ liệu tài sản đã có và Follow tắt. Đây là ví dụ một chính sách **0 giây location active** thay vì tiếp tục high accuracy.

**8. T7 — cache iPhone:** 09:02:00 trừ 09:01:50 = **10 giây**, đạt freshness ≤30 s. Nhưng accuracy **750 m >100 m** nên không đạt quality target. Việc permission Reduced là lý do OS không cần cung cấp precise result, không tự kết luận sensor hỏng.

**9. T8 — iOS new fix:** 09:02:02 trừ 09:02:01 = **1 giây**, đạt freshness. Accuracy **500 m >100 m**, nên không đạt target; **requestLocation đã hoàn tất** theo fixture, không có stream phải chạy mãi.

**10. Reduced vs accuracy:** **Reduced Accuracy** là **quyền OS** giới hạn độ chính xác app được phép nhận; **500 m** là estimated uncertainty của **fix cụ thể**. Tăng desiredAccuracy không tự vượt được Reduced. User có thể chọn manual hoặc cân nhắc temporary full với lời giải thích và quyền hợp lệ nếu nghiệp vụ thật sự đòi; bài chọn manual.

**11. T9–T11:** A khởi động request mới lúc 09:02:03, sau đó chọn và xác nhận ghim thủ công lúc 09:02:04. App **hủy request và tăng generation**. Callback trễ 09:02:06 phải bị bỏ qua, **không ghi đè source=MANUAL**, không khởi động stream khác. Sai số 550 m cũng chưa đủ target nhưng lý do chính cần loại là **stale intent**.

**12. T12 — account switch:** `op-a1` và local coordinate của worker-A phải giữ/xóa/cách ly theo policy, **không** upload bằng token của worker-B và không hiển thị trong nháp B. OS location permission trên máy vẫn là quyền cấp cho app, không chuyển quyền nghiệp vụ A sang B.

**13. T14 — server 403:** đây là **backend authorization rejection** đối với việc sửa phiếu theo fixture; nó **không** chứng minh người dùng đã tắt Core Location, không chứng minh iPhone location service hỏng, cũng không phải timeout để retry vô hạn. Giữ nháp an toàn, báo không có quyền đồng bộ và điều phối xử lý theo policy.

**14. T15 — server revision:** vẫn là **5**; không có mutation nào được backend chấp nhận. Android có local op-a1 pending của A, iPhone có op-i1 bị 403/chưa được ack. Hai bản nháp không tự hợp nhất.

**15. Android EnergyProxy:** balanced active từ 09:00:00 tới 09:00:05 = **5 s × 1 = 5**; high từ 09:00:05 tới 09:00:08 = **3 s × 4 = 12**; hai callback tốn **2 × 0,5 = 1**. Tổng **5 + 12 + 1 = 18 đơn vị mô phỏng**. Không đổi 18 thành mAh hoặc phần trăm pin.

**16. Cached fix giả định khác:** nếu T0 có age 10 s, accuracy 50 m, user chấp nhận và business policy không bắt buộc fix mới, **không cần bật provider** để đạt đúng ngưỡng quality. Vẫn cần kiểm tra authorization, identity, timestamp hợp lệ và user confirmation.

**17. Kiểm thử:** ví dụ chọn LM-04, LM-05, LM-08, LM-17, LM-18, LM-48, LM-55, LM-67, LM-68, LM-69, LM-70, LM-77, LM-78 và LM-79. Đây mới là **test design** nên trạng thái phải **NOT RUN** nếu chưa chạy.

**18. Provenance:** 
- `DEVICE_FIX/CURRENT_FIX`: vị trí OS trả với timestamp và estimated accuracy; còn phải đánh giá age/permission.
- `MANUAL`: tọa độ do người dùng chọn ghim; không có một estimated horizontalAccuracy **đo bởi OS** cho điểm này.
- `GEOCODED`: tọa độ được suy ra từ địa chỉ; độ tin cậy phụ thuộc dữ liệu geocoding, không phải bằng chứng người dùng đang đứng tại đó.

### Bảng trạng thái rút gọn

| Mốc | Android A | iPhone I | Server #42 |
|---|---|---|---|
| T0 | Cache 45s/50m → STALE | Chưa request | rev5 |
| T1 | Balanced active | — | rev5 |
| T2 | Fresh 1s/160m → thiếu accuracy | — | rev5 |
| T3 | Balanced stop, High start | — | rev5 |
| T4 | High fresh 1s/65m → đạt; stop, offline | — | rev5 |
| T5 | User xác nhận device fix; op-a1 local pending | — | rev5 |
| T6 | Map overview, không location stream | — | rev5 |
| T7 | Không đổi | Cached 10s/750m → thiếu accuracy | rev5 |
| T8 | Không đổi | One-shot 1s/500m → thiếu accuracy, kết thúc | rev5 |
| T9 | Không đổi | User bắt đầu request mới | rev5 |
| T10 | Không đổi | User xác nhận manual, hủy request | rev5 |
| T11 | Không đổi | Callback cũ bỏ qua; giữ MANUAL | rev5 |
| T12 | A logout, B login, op-a1/coordinate A cô lập | A vẫn đăng nhập | rev5 |
| T13 | B không xem nháp A | A offline, op-i1 local pending, MANUAL | rev5 |
| T14 | Không đổi | 403, op-i1 không được ack | rev5 |
| T15 | B xem map overview, không location stream | Nháp A vẫn không được sync | rev5 |

**Sai lầm cần tránh:** không cộng chi phí năng lượng Android với pin iPhone vì mô hình chưa có dữ liệu iPhone; không cộng vị trí tự động từ Android với ghim thủ công iPhone thành “tọa độ server” mới; không tự tăng revision 5.

</details>

## 46. Những lỗi triển khai thường gặp

| Sai lầm | Hậu quả | Cách sửa |
|---|---|---|
| Chọn HIGH_ACCURACY cho mọi màn hình | Tốn năng lượng, xin vượt nhu cầu | Policy theo tác vụ |
| Có Fine permission là chắc được 10 m | Khẳng định sai chất lượng | Quality gate từng fix |
| Cached location không kiểm age | Gắn vị trí cũ như hiện tại | MaxAge và monotonic time khi phù hợp |
| Fix mới nên không cần check accuracy | Điểm 500 m bị gắn như chính xác | Kiểm cả age + horizontalAccuracy |
| Coi accuracy là bán kính chắc chắn 100% | Audit/UX gây hiểu lầm | Nêu sai số ước tính, không bảo đảm |
| Bỏ qua Approximate/Reduced | Request không đạt vô hạn | Manual fallback và scope-aware policy |
| Cứ bật FINE khi user đã chọn coarse | Vi phạm lựa chọn user | Chỉ nâng quyền khi cần và tự nguyện |
| Lấy một fix bằng stream vô hạn | Hao pin, leak location | One-shot/cancel khi done |
| setIntervalMillis(1s) rồi kỳ vọng SLA 1s | Sai về OS scheduling | Interval là hint, đo TTUF |
| Batching dùng cho realtime navigation | Callback đến quá trễ | Tách policy navigation |
| Không kiểm timestamp của batch | Track sai thứ tự | Validate sort/dedupe |
| Coi PASSIVE không có callback là lỗi | Retry tốn năng lượng vô nghĩa | Passive là opportunistic |
| iOS desiredAccuracy Best dưới Reduced | Không hiệu quả, user thấy bị ép | Tôn trọng Reduced |
| Không gọi stopUpdatingLocation | OS resource tiếp tục hoạt động | Stop trong lifecycle |
| Hủy UI spinner nhưng quên cancel OS | Vẫn tiêu pin | Hủy đúng provider/subscription |
| Request cũ trả sau khi chọn ghim manual | Ghi đè lựa chọn người dùng | Generation guard |
| Callback A đến sau login B | Lộ vị trí giữa tài khoản | Account/tenant isolation |
| Lỗi server 403 bị xem là permission OS | Hướng người dùng sai | Authorization backend riêng |
| Location Services off bị coi như user denied | UX sai | Tách system disabled |
| Trong nhà GPS yếu bị báo máy không có GPS | Chẩn đoán sai | Deadline/accuracy/fallback |
| Không phân biệt geocoded với GPS | Tạo chứng cứ giả | Metadata provenance |
| Follow recenter khi user kéo map | Khó chọn địa chỉ | Follow toggle |
| Reverse geocode mọi sample | Hao pin/network, rate limit | Throttle và chỉ geocode khi cần |
| Lưu toàn bộ trace khi chỉ cần một điểm | Tăng rủi ro riêng tư | Data minimization |
| Dùng simulator đo mAh thực | Kết luận không có cơ sở | Đo device thật |
| Lấy một callback thành P95 performance | Không đại diện cho biến thiên | Nhiều lượt, P50/P95 |

## 47. Checklist thiết kế và phát hành

### Nghiệp vụ và UX

- [ ] Mọi use case có mục tiêu accuracy/age/deadline riêng, không dùng một cấu hình high accuracy toàn app.
- [ ] Có lựa chọn manual/approximate nếu nghiệp vụ cho phép.
- [ ] Không xin location khi chỉ xem bản đồ điểm cố định.
- [ ] Một kết quả location chỉ được gắn khi user intent/owner còn hợp lệ.
- [ ] UI phân biệt vị trí gần đúng, vị trí cũ, không có fix và thiếu quyền.
- [ ] Soft/hard deadlines và hành động Hủy/Thử lại được mô tả rõ.
- [ ] Có chính sách cho tín hiệu kém trong nhà và nhiều thiết bị khác nhau.
- [ ] Không tự theo dõi khi app vào nền nếu tính năng foreground-only.
- [ ] Follow mode không giành quyền kéo bản đồ của user.
- [ ] TalkBack/VoiceOver, font scale/Dynamic Type lớn có đủ controls và mô tả accuracy.

### Android

- [ ] Manifest Fine/Coarse đúng và chỉ xin quyền khi user cần.
- [ ] Android 12+ cho user chọn Approximate và flow Fine + Coarse đúng.
- [ ] Có xử lý Play services không khả dụng nếu hỗ trợ AOSP.
- [ ] getLastLocation null/stale không bị coi là vị trí hiện tại.
- [ ] CurrentLocationRequest dùng max age, duration và cancellation hợp lý.
- [ ] Kiểm `Location.accuracy`, elapsedRealtimeNanos, tọa độ hữu hạn.
- [ ] Khi cần continuous updates, chọn priority, interval, min update interval, min distance phù hợp.
- [ ] Batching có ordering/latency handling; không dùng cho realtime ngoài yêu cầu.
- [ ] Stop/cancel updates khi screen/user intent/lifecycle kết thúc.
- [ ] Không mở nhiều location streams cho cùng feature mà không điều phối.
- [ ] Battery Saver/background restrictions/FGS policy được kiểm thử theo target SDK.

### iOS

- [ ] NSLocationWhenInUseUsageDescription đúng chức năng, không xin Always vô cớ.
- [ ] `accuracyAuthorization` Full/Reduced được kiểm tra khi cần.
- [ ] requestLocation được dùng cho one-shot, delegate có success/failure.
- [ ] `horizontalAccuracy` âm/invalid và timestamp stale được loại.
- [ ] `desiredAccuracy` và `distanceFilter` không yêu cầu chi tiết/tần suất vượt nhu cầu.
- [ ] Standard updates stop đúng, automatic pause được xử lý.
- [ ] Swift Concurrency liveUpdates/CLServiceSession chỉ dùng khi deployment target hỗ trợ.
- [ ] Temporary full accuracy chỉ theo purpose cụ thể và người dùng có lựa chọn.
- [ ] Background Modes/CLBackgroundActivitySession tuân authorization/OS policy.
- [ ] Callback cũ không ghi đè ghim manual hoặc màn hình/account mới.

### Dữ liệu, bảo mật và đo lường

- [ ] Fix có source, timestamp, accuracy và permission scope phù hợp policy.
- [ ] Manual/geocoded không giả làm GPS-verified.
- [ ] Local draft vs server-ack tách biệt.
- [ ] Backend authorization được kiểm tra khi sync/upload location.
- [ ] Account/tenant isolation áp dụng cho cache và outbox.
- [ ] Lat/lon nhạy cảm không đi vào analytics/crash logs không cần thiết.
- [ ] Có retention và xóa vị trí/hành trình theo chính sách riêng tư.
- [ ] TTFF khác TTUF, ghi rõ quality target và deadline.
- [ ] Battery measurement có device, môi trường, số lượt và baseline.
- [ ] EnergyProxy mô phỏng không được báo thành mAh hoặc % pin.

### Test trước phát hành

- [ ] Kiểm thử stale cache và fix mới nhưng accuracy kém.
- [ ] Kiểm thử Android Fine/Coarse/Approximate và iOS Reduced/Full.
- [ ] Kiểm thử request timeout, null, permission denied, provider disabled.
- [ ] Kiểm thử cancellation, late callback, account switch và manual override.
- [ ] Kiểm thử background/foreground và tự động pause updates.
- [ ] Kiểm thử batch order/dedup và không cộng noise thành khoảng cách giả.
- [ ] Kiểm thử offline local save, sync 403 và không lộ dữ liệu vị trí.
- [ ] Kiểm thử map follow/drag/accuracy circle và accessibility.
- [ ] Có đo pin trên thiết bị thật; emulator chỉ dùng cho logic.
- [ ] Ca chưa chạy ghi **NOT RUN**.

## 48. Tài liệu chính thức và tham khảo

**Lưu ý:** API và quyền vị trí thay đổi theo Android version/target SDK, Google Play services, iOS deployment target, các chính sách phát hành và nhà sản xuất thiết bị. Mẫu Kotlin/Swift trong bài là **tài liệu đào tạo, chưa được build/test trên project thật**.

### Android — FLP và tiết kiệm pin

- [Google Play services — FusedLocationProviderClient](https://developers.google.com/android/reference/com/google/android/gms/location/FusedLocationProviderClient): getLastLocation, getCurrentLocation, requestLocationUpdates và hủy.
- [Google Play services — CurrentLocationRequest.Builder](https://developers.google.com/android/reference/com/google/android/gms/location/CurrentLocationRequest.Builder): priority, granularity, max update age và duration.
- [Google Play services — LocationRequest.Builder](https://developers.google.com/android/reference/com/google/android/gms/location/LocationRequest.Builder): interval, min interval, distance, batching, priority và duration.
- [Google Play services — LocationRequest](https://developers.google.com/android/reference/com/google/android/gms/location/LocationRequest): hints, coarse location, batching và ordering.
- [Android Developers — Request runtime location permissions](https://developer.android.com/develop/sensors-and-location/location/permissions/runtime): Fine/Coarse, Android 12+ Approximate, flow xin đúng ngữ cảnh.
- [Android Developers — Request location permissions](https://developer.android.com/develop/sensors-and-location/location/permissions): foreground/background và accuracy scope.
- [Android Developers — Optimize location for battery](https://developer.android.com/develop/sensors-and-location/location/battery/optimize): timeout, batching và energy.
- [Android Developers — Real-world location scenarios](https://developer.android.com/develop/sensors-and-location/location/battery/scenarios): passive/balanced/high và nhu cầu liên tục.
- [Android — Location](https://developer.android.com/reference/android/location/Location): timestamp, elapsedRealtimeNanos, accuracy và coordinate.
- [Android — LocationManager](https://developer.android.com/reference/android/location/LocationManager): framework location providers khi không dùng FLP.

### iOS — Core Location và energy

- [Apple Developer — Getting the current location](https://developer.apple.com/documentation/corelocation/getting-the-current-location-of-a-device): one-shot, update strategies, accuracy và tiết kiệm pin.
- [Apple Developer — CLLocationManager](https://developer.apple.com/documentation/corelocation/cllocationmanager): desiredAccuracy, distanceFilter, requestLocation/start/stop.
- [Apple Developer — requestLocation()](https://developer.apple.com/documentation/corelocation/cllocationmanager/requestlocation%28%29): một fix và phương thức delegate.
- [Apple Developer — accuracyAuthorization](https://developer.apple.com/documentation/corelocation/cllocationmanager/accuracyauthorization): full và reduced accuracy.
- [Apple Developer — pausesLocationUpdatesAutomatically](https://developer.apple.com/documentation/corelocation/cllocationmanager/pauseslocationupdatesautomatically): cho phép hệ thống giảm hoạt động khi không cần.
- [Apple Developer — Accessing device location efficiently](https://developer.apple.com/documentation/xcode/accessing-the-device-s-location-efficiently): thời gian active, reduced accuracy và energy.
- [Apple Developer — CLLocationUpdate](https://developer.apple.com/documentation/corelocation/cllocationupdate): liveUpdates và trạng thái stationary trên OS hỗ trợ.
- [Apple Developer — Handling location updates in background](https://developer.apple.com/documentation/corelocation/handling-location-updates-in-the-background): background mode/session và constraints.
- [Apple Developer — Core Location](https://developer.apple.com/documentation/corelocation): overview và location services.

### Bảo mật, privacy và quy tắc kiểm thử

- [OWASP MASVS](https://mas.owasp.org/MASVS/): dữ liệu nhạy cảm, lưu trữ, quyền truy cập, riêng tư trên mobile.
- [OWASP MASTG](https://mas.owasp.org/MASTG/): hướng kiểm thử security/privacy Android và iOS.
- [Android Developers — Privacy and location](https://developer.android.com/privacy-and-security/about): nguyên tắc thu thập dữ liệu và quyền.
- [Apple Developer — User Privacy and Data Use](https://developer.apple.com/app-store/user-privacy-and-data-use/): các yêu cầu riêng tư và khai báo.

## 49. Kết luận

**Không có một “độ chính xác tốt nhất” cho mọi ứng dụng: vị trí phải đủ mới, đủ tin cậy, đến đúng lúc và không giữ phần cứng hoạt động lâu hơn nhu cầu.** Một fix rất chính xác nhưng cũ không đáp ứng gắn vị trí hiện tại; một fix mới nhưng sai số lớn không đáp ứng chứng cứ địa lý cần chi tiết; một request high accuracy hoạt động vô hạn không trở nên tốt hơn chỉ vì có nhiều callbacks.

Những nguyên tắc quan trọng:

1. **Đặt quality target theo nghiệp vụ** — age, horizontalAccuracy, permission scope và deadline có ý nghĩa cụ thể.
2. **Ưu tiên yêu cầu một lần** khi chỉ cần một tọa độ; không mở stream liên tục cho màn hình nhập phiếu.
3. **Sử dụng cached fix có điều kiện** để tiết kiệm thời gian/pin; luôn kiểm tra tuổi và sai số.
4. **Thích ứng có giới hạn**: balanced trước hoặc high on demand theo việc cần làm, dừng khi đủ hoặc hết deadline.
5. **Tôn trọng quyền người dùng**: Approximate/Reduced khác Full/Fine, và Fine không bảo đảm fix tốt.
6. **Release theo lifecycle**: stop/cancel, chặn callback trễ sau manual selection, account switch hoặc rời màn hình.
7. **Giữ provenance**: GPS/device fix, ghim thủ công và tọa độ geocoded phải được phân biệt.
8. **Đo trên thiết bị thật**: TTUF, P95 accuracy/latency, active duration và battery, không suy số mAh từ mô hình giả định.
9. **Bảo vệ dữ liệu vị trí**: không thu lịch sử thừa, không lộ lat/lon giữa các tài khoản hoặc log, không bỏ qua backend authorization.

Trên Android, **FusedLocationProviderClient + CurrentLocationRequest/LocationRequest** cho phép kiểm soát priority, độ mới, tần suất, batching và hủy. Trên iOS, **CLLocationManager + Core Location** cung cấp one-shot, desiredAccuracy, distanceFilter, automatic pauses và các luồng async/background theo OS hỗ trợ. Khi app kết hợp chất lượng đo được, thời gian chờ thực tế, quyền truy cập và quản lý năng lượng, người dùng sẽ **gắn được vị trí đủ dùng mà không phải chờ vô hạn, không bị ép cung cấp dữ liệu quá mức và không phải trả giá bằng pin cho những cập nhật không cần thiết**.
| Time-to-first-callback nhanh | Đã đáp ứng quality target | Phải tính TTUF |
| Mở stream 1Hz cho phiếu 1 điểm | “Nhanh và chính xác hơn” | One-shot, stop sớm |




