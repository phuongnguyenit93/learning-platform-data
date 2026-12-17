# Thiết kế geofencing hoặc tính năng vị trí nền theo điều kiện nền tảng

Một kỹ thuật viên dùng ứng dụng **FieldNotes** để kiểm tra thiết bị ở các công trường. Khi họ đến gần điểm kiểm tra A, ứng dụng muốn nhắc: “Bạn có muốn mở phiếu kiểm tra công trường này không?”. Khi họ rời công trường, ứng dụng có thể nhắc hoàn thiện biên bản còn dang dở. Nghe có vẻ chỉ cần đọc GPS liên tục rồi so sánh khoảng cách, nhưng trên Android và iOS, cách đó có thể **tốn pin, xin quyền rộng không cần thiết và vẫn không hoạt động ổn định khi hệ thống giới hạn ứng dụng nền**.

Bài này tập trung trả lời câu hỏi: **khi nào dùng geofencing, khi nào thật sự cần cập nhật vị trí nền, và phải thiết kế thế nào để tôn trọng quyền người dùng cũng như các giới hạn của hệ điều hành?** Trên Android, **GeofencingClient** của Google Play services cho phép đăng ký các vùng địa lý với hệ thống để nhận thông báo chuyển trạng thái qua **PendingIntent**, nhưng có yêu cầu riêng về quyền vị trí, số vùng và khả năng dịch vụ. Trên iOS, **Core Location region/condition monitoring** cho phép theo dõi việc vào/ra vùng với khả năng hệ thống đánh thức ứng dụng trong những điều kiện cho phép; các API như **CLMonitor** và **CLLocationManager** có mô hình vòng đời khác Android.

Đây là bài trong chương **Vị trí và bản đồ** của module **MOBILE_APPLICATION_DEVELOPMENT** — thiết kế, kiểm thử và phát hành ứng dụng di động Android/iOS bằng SDK native, hiểu vòng đời, quyền truy cập, lưu trữ offline, công việc nền và đánh giá giải pháp đa nền tảng. Ví dụ xuyên suốt là **FieldNotes**, một ứng dụng giả định có các địa điểm công tác đã được người dùng chọn, ghi chú offline và hàng đợi đồng bộ sau khi có mạng. Không sử dụng vị trí thực của người học; mọi tọa độ và ID nếu xuất hiện đều là **dữ kiện học tập**.

> **Giới hạn cần nhớ:** geofence là một cơ chế **best-effort, không phải hàng rào vật lý hay đồng hồ thời gian thực**. Không bảo đảm callback đúng thời điểm qua ranh giới, có thể trễ hoặc không được gửi khi quyền/dịch vụ/hardware/OS không cho phép. Kể cả khi một SDK trả “đăng ký thành công”, điều đó **không chứng minh người dùng đã đến điểm đó** và cũng không bảo đảm thông báo đã hiện. Quy định Android target SDK, Google Play, App Store, Core Location và dịch vụ nền thay đổi theo phiên bản; phải kiểm lại tài liệu chính thức và build đích.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. So sánh **geofencing**, truy vấn vị trí một lần, foreground location và **continuous background tracking** theo giá trị sản phẩm, quyền, pin và độ tin cậy.
2. Thiết kế vùng **circular geofence** bằng tọa độ, bán kính, transition, dwell, expiration, notification responsiveness và quy tắc chống nhiễu.
3. Phân biệt **ACCESS_COARSE_LOCATION, ACCESS_FINE_LOCATION, ACCESS_BACKGROUND_LOCATION** và quyền truy cập vị trí khi ứng dụng đang hiển thị trên Android.
4. Thiết kế request quyền Android **theo giai đoạn**; hiểu tại sao Android 11+ không cấp “Allow all the time” trong dialog foreground thông thường.
5. Dùng **Google Play services GeofencingClient**, **GeofencingRequest**, **PendingIntent**, **BroadcastReceiver** và các transition ENTER/EXIT/DWELL.
6. Xử lý **geofence limits, background latency, Wi-Fi/location settings, reboot, app update, force-stop, permission revoke** và errors.
7. Phân biệt **iOS When In Use/Always**, reduced accuracy, **CLMonitor** và region monitoring truyền thống với **CLLocationManager**.
8. Giải thích điều kiện iOS có thể **relaunch** ứng dụng khi vùng thay đổi, giới hạn 20 conditions, monitor identifier và khôi phục observation sau process death.
9. Phân biệt **CLServiceSession, CLBackgroundActivitySession** và background location mode với region monitoring, không giả định một entitlement tự giải quyết mọi hạn chế.
10. Dùng **semantic location event**, local DB/outbox và idempotency để không phát thông báo trùng hoặc ghi nhận một lần ghé thăm giả.
11. Thiết kế UX có thể **từ chối quyền nền, tắt nhắc vị trí, xóa dữ liệu** và vẫn nhập ghi chú thủ công.
12. Lập ma trận kiểm thử Android/iOS với denied/reduced accuracy, pin, delay, thiết bị thật và kiểm tra chính sách kho ứng dụng.

## 2. Chọn giải pháp đúng trước khi xin quyền

Bắt đầu từ **kết quả người dùng cần**, không bắt đầu bằng “lấy GPS 5 giây/lần”. Với FieldNotes có bốn bài toán khác nhau:

| Nhu cầu | Thiết kế ưu tiên | Có cần vị trí nền? |
|---|---|---|
| User mở phiếu, nhấn “Gắn vị trí hiện tại” | Foreground/one-shot location, nhập thủ công nếu denied | **Không** |
| Khi mở ứng dụng, hiển thị công trường gần đây | Lấy vị trí **khi đang dùng app**, cache hợp lý | Thường **không** |
| Nhắc user khi vào một số công trường đã theo dõi, dù chưa mở app | **OS geofencing/region monitoring** với user opt-in | **Có thể**, nếu giá trị cốt lõi đủ rõ và quyền/OS cho phép |
| Ghi lại lộ trình di chuyển liên tục cho một chuyến công tác đang diễn ra | Tracking session có bắt đầu/kết thúc rõ, tối ưu sampling | **Có**, nhưng chính sách foreground service/background mode, pin và quyền khắt khe hơn |

**Đường ít quyền hơn** đôi khi là: user chọn một công trường trong danh sách, quét mã QR ở cổng hoặc nhấn **“Tôi đã đến nơi”**. Khi đó app không cần chạy geofence cả ngày. Nếu khách hàng chấp nhận check-in thủ công, đừng xin Always/background location chỉ để tiết kiệm một cú chạm.

### 2.1. Cây quyết định

~~~text
Tính năng chỉ cần nơi người dùng đang đứng khi họ chủ động mở màn hình?
  -> Foreground/one-shot location hoặc nhập tay.

Cần nhắc khi vào/ra một số vùng mà không cần liên tục vẽ hành trình?
  -> Geofencing/region monitoring với opt-in, eligibility và fallback.

Cần turn-by-turn navigation/chia sẻ lộ trình trực tiếp?
  -> Xem continuous updates, session ownership và background policies.

User từ chối vị trí nền?
  -> Không giám sát ngầm.
  -> Có thủ công/foreground-only reminder nếu hữu ích.

Dữ liệu sự kiện cần độ chắc chắn để chấm công, xử phạt hoặc thanh toán?
  -> Không coi geofence callback đơn lẻ là bằng chứng xác thực;
     thêm xác nhận user hoặc nguồn nghiệp vụ phù hợp.
~~~

### 2.2. Geofencing khác GPS tracking

**Geofencing:** app đăng ký vùng và loại chuyển trạng thái quan tâm; hệ điều hành/dịch vụ vị trí quản lý việc phát hiện. App không cần giữ một vòng lặp GPS liên tục chỉ để hỏi “đã vào vùng chưa?”.

**Tracking:** app nhận chuỗi điểm vị trí theo thời gian để hiển thị đường đi/đo quãng đường. Tần suất, độ chính xác, power mode, điều kiện background và retention quan trọng hơn. Tracking thường thu thập **nhiều dữ liệu nhạy cảm hơn** một sự kiện ENTER/EXIT.

**Geofence event:** một quan sát về trạng thái tương đối của thiết bị với vùng; không chứng minh **đúng người**, **đúng thời gian vật lý tuyệt đối** hoặc **người dùng đã kiểm tra thiết bị**. Hệ thống có thể trì hoãn nhận biết theo điều kiện radio, địa hình, Battery Saver hoặc quyền.

### 2.3. Một ứng dụng có thể hỗ trợ nhiều chế độ nhưng không xin hết quyền cùng lúc

~~~text
Feature A: "Gắn vị trí" trong phiếu
  -> foreground-only location.

Feature B: "Nhắc khi tới công trường"
  -> chỉ user bật mới xét background geofence.

Feature C: "Theo dõi chuyến công tác"
  -> một session khác với nút Bắt đầu/Kết thúc,
     hiển thị chỉ báo rõ, quyền và background policy riêng.
~~~

Một người dùng chỉ dùng A không nên gặp màn hình **“Cho phép vị trí mọi lúc”**. Quyền nền phải gắn với **feature có giá trị rõ, đang bật**, không nằm trong một batch permission ở splash screen.

## 3. Hiểu hình học, độ chính xác và độ trễ trước khi vẽ vòng tròn

### 3.1. Circular geofence có bốn thông số cốt lõi

Một vùng được mô tả bằng:

- **Center:** latitude từ −90 đến 90 độ, longitude từ −180 đến 180 độ.
- **Radius:** số mét tính từ tâm; nên đủ rộng so với nhiễu vị trí và đặc tính nguồn định vị.
- **Transitions:** ENTER, EXIT hoặc DWELL; trên Apple thường biểu đạt trạng thái **satisfied/unsatisfied**.
- **Lifetime:** cho tới khi gỡ, hết expiration (Android) hoặc thay cấu hình/thiết bị; phải đối chiếu hành vi persistence với từng API.

Với người dùng đang đứng gần ranh giới, sai số vị trí có thể khiến hệ thống phân loại lúc trong/lúc ngoài. Vì vậy không nên dựng geofence bán kính **5 m** quanh một cửa kho và hứa nhắc chính xác ngay khi chân bước qua.

### 3.2. Bán kính có ý nghĩa vận hành

| Radius minh họa | Ưu | Rủi ro | Trường hợp |
|---|---|---|---|
| 10 m | Rất hẹp | Nhiễu lớn, có thể không kích hoạt đáng tin | Hiếm khi phù hợp geofence OS |
| 100–200 m | Cân bằng hơn cho vùng công trường | Có thể nhắc trước khi tới chính cổng | Nhắc tiếp cận một khu vực |
| 500 m | Ít phụ thuộc điểm GPS chính xác | Cảnh báo sớm, dễ chạm nhiều site | Khu vực rộng |
| Nhiều km | Phát hiện khu vực lớn | Ít đặc thù, trùng vùng | Nhắc theo đô thị/khu vực |

Android hướng dẫn **cân nhắc bán kính tối thiểu khoảng 100 m** để bù sai số vị trí Wi‑Fi; đây là lời khuyên cho nhiều bài toán, **không phải ngưỡng API bắt buộc trên mọi máy**. Chọn radius theo UX, địa hình, khoảng cách các công trường và kết quả test. Trên iOS cũng phải xem **maximumRegionMonitoringDistance**/khả năng phần cứng của đường API sử dụng và độ tin cậy thực nghiệm.

### 3.3. Sai số và hiện tượng “ping-pong”

~~~text
Khu vực có một ranh giới geofence.

Vị trí thật gần rìa:
  Điểm đo A: trong vùng.
  Điểm đo B: ngoài vùng (sai số).
  Điểm đo C: trong vùng.

Nếu app gửi ngay notification cho mọi ENTER/EXIT:
  "Đã tới" -> "Đã rời" -> "Đã tới" trong thời gian ngắn.
~~~

Không dùng khoảng cách tính tay từ một GPS fix làm căn cứ duy nhất để xác nhận transition. Ưu tiên **OS event** và thêm chính sách **dwell, minimum separation, dedupe/cooldown có nghĩa**, nhưng đừng xóa một EXIT thật chỉ vì nó đến trong thời gian cooldown cứng.

### 3.4. DWELL khác ENTER

- **ENTER:** hệ thống quan sát thiết bị ở trong vùng sau thay đổi/initial trigger theo chính sách.
- **DWELL:** thiết bị được quan sát ở trong vùng đủ thời lượng cấu hình, giảm spam khi chỉ đi ngang.
- **EXIT:** hệ thống quan sát thiết bị rời vùng; không nhất thiết diễn ra ngay khi user qua đường viền.
- **UNKNOWN:** chưa đủ dữ kiện để kết luận trạng thái; đặc biệt khi mới đăng ký/khởi động lại hoặc location service thiếu sẵn sàng.

Ví dụ user muốn được nhắc chỉ khi **đã ở gần công trường một lúc**, DWELL có thể phù hợp hơn ENTER. Với Android, **setLoiteringDelay(300_000)** yêu cầu dwell khoảng 5 phút; đây là **độ trễ dùng để phát hiện dwell** theo best-effort, không bảo đảm callback tại đúng 300 giây đồng hồ.

### 3.5. Radius không phải privacy setting

Một geofence radius 300 m **không đảm bảo dữ liệu riêng tư an toàn** nếu app vẫn ghi **tọa độ chính xác mỗi 5 giây** vào analytics. Geofence có thể được thiết kế để chỉ lưu **site ID + transition + timestamp ước lượng** thay vì raw GPS trail, giảm dữ liệu nhạy cảm cần quản lý.

## 4. So sánh Android và iOS ở mức chức năng

| Khía cạnh | Android | iOS |
|---|---|---|
| API geofencing | Google Play services **GeofencingClient** | Core Location **CLMonitor** (đường hiện đại) hoặc **CLLocationManager** region monitoring |
| Đăng ký vùng | Geofence.Builder + GeofencingRequest | Circular geographic condition/region với identifier |
| Nhận transition | PendingIntent → BroadcastReceiver | AsyncSequence events hoặc CLLocationManager delegate |
| Permission chính | FINE; background location nếu áp dụng cho API/target | When In Use/Always theo nhu cầu; Always cho relaunch nền đáng tin cậy theo chính sách |
| Có thể giao event khi app không foreground? | Có dưới điều kiện OS/dịch vụ/permission | Có dưới điều kiện OS/Core Location/authorization |
| Số lượng | Tối đa **100 geofences/app/user trên thiết bị** theo Geofencing API | Tối đa **20 monitored conditions/app** theo Core Location |
| Độ trễ | Có thể là phút khi app nền; tùy OS/Battery Saver/Play services | Không bảo đảm tức thời, tùy hardware/authorization/system |
| Khôi phục | Re-register sau reboot/app reset/update hoặc service reset khi cần | Recreate monitor và subscription trên launch; reboot-unlock/authorization ảnh hưởng |
| Force-stop / force-quit | Không hứa vẫn được giao event hoặc tự relaunch | Không hứa vượt user force-quit hoặc OS không cho background |
| Background tracking liên tục | FusedLocationProvider + FGS/các giới hạn background | CLLocationUpdate/liveUpdates + CLServiceSession/BackgroundActivitySession/background modes tùy tình huống |
| User-facing notification | OS notification permission/channels theo phiên bản | UNUserNotificationCenter authorization/settings |
| Cơ chế thay thế | Foreground location hoặc check-in thủ công | When In Use/MapKit hoặc check-in thủ công |

Điều quan trọng nhất: **hai API phát các sự kiện “thiết bị đi vào/ra vùng” chứ không chứng minh người dùng đã thực hiện công việc**. Không dùng một callback làm bản ghi kiểm toán bắt buộc phải chính xác hoặc hệ thống báo động an toàn duy nhất.

## 5. Đặt yêu cầu nghiệp vụ FieldNotes trước khi đăng ký vùng

### 5.1. Đề bài sản phẩm giả định

Tính năng tùy chọn: **Nhắc kiểm tra hiện trường**. User chủ động chọn **một hoặc vài công trường có lịch** và bật **“Nhắc khi tôi đến gần”** trong cài đặt. Khi đang bật, app cần gửi một notification gợi ý mở danh sách phiếu cần làm **nếu điều kiện OS cho phép**.

Bản đầu tiên **không yêu cầu**:
- lưu đường đi liên tục hoặc vẽ location trail;
- gửi tọa độ raw của user mỗi 30 giây;
- chứng minh nhân viên có mặt đúng cổng để chấm công;
- tự động đánh dấu công việc hoàn tất;
- phát âm/haptic trực tiếp khi app nền;
- tự tạo phiếu hoặc upload media chỉ vì geofence ENTER.

### 5.2. Trạng thái một vùng do app quản lý

~~~text
SiteFollowConfig:
  siteId (ID giả danh/ổn định)
  centerLat, centerLon, radiusMeters
  isEnabledByUser
  selectedTransitions: ENTER, DWELL
  dwellDelayMinutes: 5
  lastConfigRevision
  lastRegisteredAt
  permissionState
  systemRegistrationState

SiteObservation:
  siteId
  observedTransition
  observedAt (time source/precision được định nghĩa)
  receivedAt
  sourcePlatform
  eventIdentity / dedupe key
  handlingState
~~~

**SiteFollowConfig** là ý định của người dùng và dữ liệu cần đồng bộ hoặc tái đăng ký. **SiteObservation** là sự kiện từ OS cần xác thực/correlate/dedupe, không phải quyền để thay đổi thông tin công việc của người khác. Tránh lưu route lịch sử/điểm GPS nếu tính năng không cần.

### 5.3. Sơ đồ luồng

~~~mermaid
flowchart TD
    U["User bật Nhắc khi tôi tới công trường"] --> G{"Feature có giá trị nền thật?"}
    G -- "Không" --> F["Foreground / check-in thủ công"]
    G -- "Có" --> R["Giải thích rõ và xin quyền tối thiểu"]
    R --> P{"Permission, OS services, hardware phù hợp?"}
    P -- "Không" --> F
    P -- "Có" --> A["OS geofence registration"]
    A --> E["OS transition best-effort"]
    E --> V["Validate site/permission/session + dedupe"]
    V --> L["Local DB: event & notification intent"]
    L --> N{"Notifications được bật?"}
    N -- "Có" --> D["OS notification để user chọn mở app"]
    N -- "Không" --> Q["In-app reminder khi mở app"]
    D --> Q
    Q --> W["User xác nhận/check-in thủ công"]
~~~

Không cho hệ thống tự mở Activity/SwiftUI screen ngay từ background geofence event. **User chủ động chạm thông báo** mới dẫn đến giao diện, nếu OS cho phép. Nếu không giao được event hoặc notification bị tắt, sản phẩm vẫn cung cấp **danh sách địa điểm và kiểm tra thủ công**.

## 6. Android: khai báo quyền đúng chức năng geofencing

Geofencing API của **Google Play services** hiện mô tả yêu cầu **ACCESS_FINE_LOCATION**, cùng **ACCESS_BACKGROUND_LOCATION** đối với đường dùng nền/Android 10+ theo target áp dụng. Đừng tự suy chỉ có ACCESS_COARSE_LOCATION là đủ để đăng ký geofence của dịch vụ này. Trên Android hiện đại, người dùng có thể chỉ cấp **approximate location**; khi đó app phải **không giả định quyền precise**.

### 6.1. Manifest mẫu có điều kiện

~~~xml
<?xml version="1.0" encoding="utf-8"?>
<manifest xmlns:android="http://schemas.android.com/apk/res/android">

    <!-- Có tính năng đọc vị trí gần đúng trong foreground. -->
    <uses-permission
        android:name="android.permission.ACCESS_COARSE_LOCATION" />

    <!-- Chỉ nếu geofencing/precise location có lý do thực. -->
    <uses-permission
        android:name="android.permission.ACCESS_FINE_LOCATION" />

    <!-- Chỉ khi feature geofencing nền được bật, Android 10+. -->
    <uses-permission
        android:name="android.permission.ACCESS_BACKGROUND_LOCATION" />

    <application>
        <receiver
            android:name=".location.GeofenceReceiver"
            android:exported="false" />
    </application>
</manifest>
~~~

**Đây là trích đoạn để học**, không phải AndroidManifest hoàn chỉnh hay cấu hình nên copy vào mọi app. Nếu FieldNotes không bật tính năng nền hoặc không có use case phù hợp, phải bỏ **ACCESS_BACKGROUND_LOCATION** và đường geofence, thay vì khai báo quyền dự phòng.

**Đừng nhầm:**
- ACCESS_FINE_LOCATION là quyền foreground precise khi user đã cấp.
- ACCESS_BACKGROUND_LOCATION cho phép truy cập nền theo điều kiện API/OS, **không tự nâng approximate thành precise**.
- Android foreground service location có permission/FGS type và điều kiện riêng nếu dùng liên tục.
- Google Play policy có thể không duyệt background location ngay cả khi code đăng ký được.

### 6.2. Merged manifest mới là hiện trạng build

SDK bản đồ, SDK analytics và thư viện legacy có thể **merge permission** vào bản release. Kiểm **Merged Manifest** và APK/AAB thật của đúng flavor/variant. Không kết luận app “không theo dõi vị trí nền” chỉ vì manifest của app module không chứa một dòng; dependency có thể yêu cầu quyền, và hoạt động SDK được quy về app.

### 6.3. Android rationale khác iOS Info.plist

Android system prompt dùng tên nhóm quyền và thiết kế của OS; ứng dụng nên có **educational UI/rationale** trước bước xin quyền nền khi phù hợp, chỉ khi user chủ động bật tính năng. Không mô phỏng system dialog. Copy minh họa:

> “Khi bạn bật ‘Nhắc khi đến công trường’, FieldNotes dùng vị trí ngay cả khi ứng dụng chưa mở để nhận biết lúc thiết bị vào khu vực bạn đã chọn. Bạn có thể tắt nhắc hoặc quyền vị trí bất kỳ lúc nào. Việc ghi chú thủ công vẫn sử dụng được.”

Nếu thực tế app gửi tọa độ hoặc event lên backend, copy/privacy policy phải mô tả đúng. Không hứa “chỉ nằm trên máy” nếu network analytics/backend vẫn thu thập.

## 7. Android: request vị trí theo giai đoạn

**Không xin foreground và background permission cùng một lần.** Android 11/API 30 trở lên không cấp quyền khi request foreground/background chung; user không nhận quyền mong muốn. Luồng sản phẩm tốt:

1. User mở **Nhắc khi đến công trường**, đọc mô tả và chủ động bật.
2. Giải thích, xin foreground location trước (COARSE/FINE theo nhu cầu).
3. Kiểm đã được cấp **precise hay approximate**; nếu GeofencingClient cần FINE mà không có, dùng fallback và nêu lý do.
4. Khi user thật sự cần reminder chạy nền, hiển thị **disclosure cụ thể**.
5. Trên Android 11+, user cấp **Allow all the time** trong Settings; không có lựa chọn đó trong foreground dialog thông thường.
6. Kiểm lại precise foreground và background sau khi app trở lại.
7. Chỉ đăng ký vùng khi permissions, dịch vụ và hardware đáp ứng.
8. Nếu denied, giữ tính năng **“Tôi đã đến”/chọn site thủ công**.

### 7.1. Matrix quyền theo phiên bản

| Thiết bị/target | Cách đánh giá | Điều không được làm |
|---|---|---|
| Android 9/API 28 trở xuống | Permission background riêng chưa tồn tại; vẫn cần foreground location đúng | Không dùng logic “không có permission nền nên muốn làm gì cũng được” |
| Android 10/API 29 | Background permission và flow Allow all the time theo OS | Không xin sớm khi user chưa bật feature |
| Android 11/API 30 trở lên | Foreground trước, hướng dẫn Settings sau theo flow | Không xin cả foreground/background một dialog |
| Android 12/API 31 trở lên | User có thể chỉ cấp **approximate** khi app xin FINE | Không tự xem background permission đồng nghĩa precise |
| Android 14/API 34 trở lên | Nếu tracking qua **FGS location**, xem type/while-in-use/start restrictions | Không mở location FGS trái điều kiện |
| Android 17/API 37+ khi target | Location button policy áp dụng cho những app chỉ có nhu cầu session-based location thuộc phạm vi | Không xin quyền nền chỉ để né one-shot foreground |

Đây là **khung kiểm tra**, không thay tài liệu targetSdk/OS/Play Console hiện hành. Đặc biệt chính sách cho feature chỉ cần vị trí một lần **khác** geofencing nền thật sự.

### 7.2. Runtime permission guard

~~~kotlin
import android.Manifest
import android.content.Context
import android.content.pm.PackageManager
import android.os.Build
import androidx.core.content.ContextCompat

data class GeofencePermissionState(
    val preciseForeground: Boolean,
    val backgroundGrantedIfRequired: Boolean,
)

fun geofencePermissionState(context: Context): GeofencePermissionState {
    fun granted(permission: String): Boolean =
        ContextCompat.checkSelfPermission(
            context,
            permission
        ) == PackageManager.PERMISSION_GRANTED

    val fine = granted(Manifest.permission.ACCESS_FINE_LOCATION)
    val background = if (Build.VERSION.SDK_INT >= 29) {
        granted(Manifest.permission.ACCESS_BACKGROUND_LOCATION)
    } else {
        true
    }

    return GeofencePermissionState(
        preciseForeground = fine,
        backgroundGrantedIfRequired = background,
    )
}
~~~

Hàm chỉ kiểm permission theo OS; **không xin quyền, không kiểm Location Settings đã bật, không xác thực Play services đã sẵn sàng** và không thay rationale. Nếu chỉ approximate, **fine=false**, cần xử lý geofencing fallback thay vì giả đăng ký thành công.

### 7.3. Mẫu disclosure có từ chối

~~~text
[Bật nhắc khi đến công trường?]

Khi tính năng bật, FieldNotes theo dõi việc thiết bị
đi vào vùng công trường đã chọn, kể cả lúc ứng dụng
không hiển thị.

Mục đích: nhắc mở phiếu kiểm tra phù hợp.
Bạn có thể tắt nhắc hoặc xóa công trường theo dõi.

[Tiếp tục cấp quyền]   [Không phải lúc này]
~~~

Nếu cần dẫn tới Settings, dùng API/phương thức theo OS và user action. Android có **getBackgroundPermissionOptionLabel()** để lấy nhãn quyền nền đã bản địa hóa trên phiên bản phù hợp; không hardcode tên/nút Settings theo một OEM.

### 7.4. Denied là lựa chọn hợp lệ

Nếu user từ chối:
- feature thành **Off/RequiresPermission**, không đăng ký ngầm;
- vẫn được nhập ghi chú, chọn site bằng tay, check-in hoặc mở map;
- không nhắc lại dialog ở mọi lần app start;
- không xóa phiếu/logout hay chặn toàn bộ app;
- cho user tự bật khi họ thấy tính năng có ích.

## 8. Android: đăng ký geofence bằng GeofencingClient

Android geofencing dùng **Google Play services Location API**. App cấu hình vùng, loại sự kiện, độ trễ và PendingIntent; hệ thống theo dõi chuyển trạng thái thay vì app tự hỏi GPS mỗi vài giây.

### 8.1. Xây một geofence có ID ổn định

~~~kotlin
import com.google.android.gms.location.Geofence

data class SiteFence(
    val id: String,
    val latitude: Double,
    val longitude: Double,
    val radiusMeters: Float,
)

fun buildSiteGeofence(site: SiteFence): Geofence =
    Geofence.Builder()
        .setRequestId(site.id)
        .setCircularRegion(
            site.latitude,
            site.longitude,
            site.radiusMeters
        )
        .setTransitionTypes(
            Geofence.GEOFENCE_TRANSITION_ENTER or
                Geofence.GEOFENCE_TRANSITION_DWELL or
                Geofence.GEOFENCE_TRANSITION_EXIT
        )
        .setLoiteringDelay(5 * 60 * 1_000)
        .setNotificationResponsiveness(2 * 60 * 1_000)
        .setExpirationDuration(Geofence.NEVER_EXPIRE)
        .build()
~~~

**5 phút dwell** và **2 phút responsiveness** là dữ kiện minh họa, không phải SLA. Geofence.NEVER_EXPIRE chỉ nói geofence không tự hết hạn theo duration, **không hứa đăng ký tồn tại qua mọi app reset/reboot**.

### 8.2. Initial trigger và thông báo bất ngờ

~~~kotlin
import com.google.android.gms.location.Geofence
import com.google.android.gms.location.GeofencingRequest

fun createRequest(fences: List<Geofence>): GeofencingRequest =
    GeofencingRequest.Builder()
        .setInitialTrigger(
            GeofencingRequest.INITIAL_TRIGGER_DWELL
        )
        .addGeofences(fences)
        .build()
~~~

INITIAL_TRIGGER_ENTER có thể phát nếu thiết bị **đã trong vùng lúc đăng ký**, không nhất thiết vừa vượt ranh giới. INITIAL_TRIGGER_DWELL cùng dwell delay giúp giảm nhắc khi đi ngang. Nếu business cần ENTER ngay, phải dự phòng initial event và dedupe.

### 8.3. PendingIntent cần mutable trên Android 12+

Google Play services GeofencingClient yêu cầu **mutable PendingIntent** trên Android 12/API 31+ vì dịch vụ cần đặt dữ liệu transition vào Intent. Đây là ngoại lệ có lý do so với khuyến nghị bảo mật thường ưu tiên immutable.

~~~kotlin
import android.app.PendingIntent
import android.content.Context
import android.content.Intent
import android.os.Build

fun geofencePendingIntent(context: Context): PendingIntent {
    val intent = Intent(
        context,
        GeofenceReceiver::class.java
    )

    val flags = PendingIntent.FLAG_UPDATE_CURRENT or
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.S) {
            PendingIntent.FLAG_MUTABLE
        } else {
            0
        }

    return PendingIntent.getBroadcast(
        context,
        /* requestCode */ 101,
        intent,
        flags
    )
}
~~~

Intent ở đây **explicit**, receiver trong manifest **not exported**. Không tạo mutable PendingIntent implicit mà app khác có thể thao túng. Nếu nhiều account hoặc feature, quản lý identity/requestCode và điều kiện PendingIntent equality rõ; extras không thay đổi tất cả các đặc tính identity mà nhiều người thường tưởng.

### 8.4. Đăng ký và xử lý kết quả

~~~kotlin
import android.content.Context
import com.google.android.gms.location.LocationServices
import com.google.android.gms.location.Geofence

fun registerSiteFences(
    context: Context,
    fences: List<Geofence>,
    onRegistered: () -> Unit,
    onFailed: (Throwable) -> Unit,
) {
    // Precondition: permissions và OS services phù hợp.
    if (fences.isEmpty()) return

    val client = LocationServices.getGeofencingClient(context)
    val request = createRequest(fences)
    val pending = geofencePendingIntent(context)

    try {
        client.addGeofences(request, pending)
            .addOnSuccessListener { onRegistered() }
            .addOnFailureListener { error -> onFailed(error) }
    } catch (security: SecurityException) {
        onFailed(security)
    }
}
~~~

**Đăng ký thành công ≠ đã tới công trường.** Tầng repository ghi trạng thái đăng ký/revision, không đặt hasArrived=true. Nếu quyền/dịch vụ thay đổi ngay trước lúc addGeofences, nhận lỗi và fallback; không retry không giới hạn.

### 8.5. Gỡ geofence khi tắt tính năng

~~~kotlin
fun unregisterSiteFences(
    context: Context,
    ids: List<String>,
) {
    if (ids.isEmpty()) return

    LocationServices.getGeofencingClient(context)
        .removeGeofences(ids)
        .addOnSuccessListener {
            // Update local registration status.
        }
        .addOnFailureListener {
            // Record/reconcile failure safely.
        }
}
~~~

Có thể gỡ nhóm theo **cùng PendingIntent**. Khi user tắt feature hoặc xóa site, phải thực sự **ngừng đăng ký** (hoặc ghi reconcile task khi OS service chưa sẵn sàng), không chỉ ẩn một icon trong UI.

## 9. Android: BroadcastReceiver nhận transition ngắn gọn

Khi Google Play services phát một transition, app nhận **Intent** qua PendingIntent; có thể nhận ngay cả khi không có Activity hiện. **BroadcastReceiver không phải job dài**: không tải ảnh, gửi HTTP, tính toán route hoặc mở UI ngay trong onReceive. Hãy **parse/validate → enqueue → xử lý ở repository/worker**.

### 9.1. Chuyển Intent thành một work request nhỏ

~~~kotlin
import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import androidx.work.OneTimeWorkRequestBuilder
import androidx.work.WorkManager
import androidx.work.workDataOf
import com.google.android.gms.location.Geofence
import com.google.android.gms.location.GeofencingEvent

class GeofenceReceiver : BroadcastReceiver() {
    override fun onReceive(
        context: Context,
        intent: Intent,
    ) {
        val event = GeofencingEvent.fromIntent(intent) ?: return

        if (event.hasError()) {
            // Ghi mã lỗi không nhạy cảm, reconcile khi thích hợp.
            return
        }

        val transition = event.geofenceTransition
        if (transition != Geofence.GEOFENCE_TRANSITION_ENTER &&
            transition != Geofence.GEOFENCE_TRANSITION_EXIT &&
            transition != Geofence.GEOFENCE_TRANSITION_DWELL) {
            return
        }

        val ids = event.triggeringGeofences
            ?.map { it.requestId }
            .orEmpty()
            .distinct()
        if (ids.isEmpty()) return

        val data = workDataOf(
            "siteIds" to ids.toTypedArray(),
            "transition" to transition,
            "receivedAtMs" to System.currentTimeMillis(),
        )

        val work = OneTimeWorkRequestBuilder<
            GeofenceTransitionWorker
        >().setInputData(data).build()

        WorkManager.getInstance(context).enqueue(work)
    }
}
~~~

**WorkManager input Data có giới hạn dung lượng.** Chỉ đưa site IDs và metadata tối thiểu, không đặt raw GPS trail, token hoặc thông tin cá nhân trong Intent/WorkData. Trường **receivedAtMs** là **lúc receiver chạy**, không phải thời điểm thật user bước qua ranh giới.

### 9.2. Skeleton worker để thấy điều gì chưa hoàn thiện

~~~kotlin
import android.content.Context
import androidx.work.CoroutineWorker
import androidx.work.WorkerParameters

class GeofenceTransitionWorker(
    context: Context,
    params: WorkerParameters,
) : CoroutineWorker(context, params) {
    override suspend fun doWork(): Result {
        val ids = inputData.getStringArray("siteIds")
            ?.toList()
            .orEmpty()
        val transition = inputData.getInt("transition", -1)

        if (ids.isEmpty()) return Result.success()

        // PRODUCTION TODO:
        // - Inject repository theo account đang hợp lệ.
        // - Validate feature enabled, siteId, config revision.
        // - Kiểm permission và event freshness.
        // - Dedupe rồi ghi observation trong DB transaction.
        // - Chỉ khi phù hợp mới enqueue OS notification.
        // - Xử lý retry/error của DB/work an toàn.
        // Trong bản minh họa chưa xử lý domain event.
        @Suppress("UNUSED_VARIABLE")
        val observedTransition = transition

        return Result.success()
    }
}
~~~

Đây là **khung minh họa**, chưa có repository và cố ý **không tự tạo notification/check-in**. Production **không return Success trước khi hoàn thành phần ghi event cần thiết**, nếu không sẽ làm mất nghiệp vụ. User có thể tắt nhắc hoặc đổi account **trong thời gian job chờ**, nên worker phải kiểm lại dữ liệu đang có.

### 9.3. Dedupe theo ngữ nghĩa, không chỉ thời gian

Hai bản sao cùng transition có thể được giao sát nhau; nhưng cũng có thể có **ENTER → EXIT → ENTER thật** trong một khoảng ngắn. Không dùng policy “bỏ hết ENTER trong 10 phút” làm luật chung. Nên:
- ưu tiên **siteId + config revision + last observed state** khi phân loại transition;
- tách dedupe **OS observation** và **notification presentation**;
- có policy cooldown cho nhắc UX nhưng không xóa dữ kiện business có ý nghĩa;
- coi event delivery là **at-least-once/best-effort theo điều kiện**, không giả định exactly-once;
- yêu cầu user xác nhận thủ công nếu cần bằng chứng hiện diện đáng tin.

### 9.4. Không mở Activity từ background event

Một geofence callback không phải cú chạm của user. Không tự startActivity từ receiver. Chỉ tạo **notification hệ thống** nếu user bật nhắc và permission/OS cho phép; khi user chạm notification mới mở site. Android 13+ có **POST_NOTIFICATIONS** runtime theo điều kiện. Nếu denied, ghi in-app reminder, không cố bypass bằng rung/âm thanh.

## 10. Android: giới hạn dịch vụ và điều kiện thiết bị

### 10.1. Quota và lỗi điển hình

| Hạng mục | Cách xử lý |
|---|---|
| **100 geofences/app/device user** | Ưu tiên vùng có lịch; gỡ vùng cũ |
| **5 PendingIntents** | Reuse một PendingIntent ổn định cho nhóm vùng |
| **GEOFENCE_NOT_AVAILABLE** | Location hoặc Location Accuracy off, dịch vụ chưa sẵn |
| **GEOFENCE_INSUFFICIENT_LOCATION_PERMISSION** | Kiểm quyền, không retry mù |
| **GEOFENCE_TOO_MANY_GEOFENCES** | Giảm số vùng active |
| **GEOFENCE_TOO_MANY_PENDING_INTENTS** | Sửa thiết kế PendingIntent |
| **GEOFENCE_REQUEST_TOO_FREQUENT** | Không liên tục add/remove, dùng backoff |
| **Play services absent/outdated** | Hỗ trợ fallback cho thiết bị không có dịch vụ |
| **Battery Saver/Doze/OEM limits** | Dự phòng event trễ/missing |
| **Reboot, app update, force-stop** | Reconcile khi OS cho phép, không bảo đảm auto delivery |

### 10.2. Không đặt SLA trên notificationResponsiveness

~~~text
Config giả định:
  notificationResponsiveness = 120_000 ms (2 phút)
  loitering delay = 300_000 ms (5 phút)

Không được suy:
  User qua ranh giới lúc 08:00:00
  => callback bắt buộc 08:02:00.
  => dwell bắt buộc 08:05:00.
~~~

Trên Android 8+, khi app nền, geofence callback có thể trễ theo **phút** tùy radio, OS, Battery Saver và thiết bị. **Responsiveness là best-effort**. Nếu tính năng có yêu cầu chính xác từng giây hoặc là cảnh báo an toàn, geofence OS không đủ làm kênh duy nhất.

### 10.3. Khó khăn thực địa

Trong tòa nhà, GPS có thể không dùng được; địa điểm được suy từ Wi-Fi/cellular và bị nhiễu. Các site rất gần nhau có thể nhận lẫn, nhiều vùng chồng nhau có thể cùng kích hoạt. Chọn radius lớn/dwell có thể giảm false alarm, nhưng **không có bán kính chuẩn cho mọi công trường**. Kiểm bằng thiết bị thật ở môi trường phù hợp.

### 10.4. Retry theo loại lỗi

- **Permission thiếu/tính năng user đã tắt:** không đăng ký tiếp.
- **Location off:** giải thích cách bật nếu user muốn, chờ trạng thái đổi.
- **Play services tạm lỗi:** backoff/reconcile có điều kiện.
- **Quota exceeded:** giảm active sites, không retry với cùng danh sách.
- **Request too frequent:** giảm thao tác add/remove, không lập polling loop.
- **Force-stop:** không hứa được gọi, chỉ reconcile khi user mở lại hợp lệ.
- **Hết lịch site:** gỡ vùng thay vì giữ theo dõi vô hạn.

### 10.5. Android Wear không mặc định tối ưu

Google lưu ý Geofencing APIs có thể không phải lựa chọn tiết kiệm pin trên Wear. Nếu sản phẩm có đồng hồ, cần battery/permissions test riêng và cân nhắc user check-in/tín hiệu từ điện thoại thay vì copy triển khai phone nguyên vẹn.

## 11. Android: khôi phục đăng ký, versioning và account scope

GeofencingClient không phải database của ứng dụng. **Ý định user muốn theo dõi site nào** cần nằm trong local repository; trạng thái đăng ký hệ thống là **tài nguyên phụ thuộc OS** có thể bị mất hoặc không còn phù hợp.

### 11.1. Reconcile vào những thời điểm hợp lý

- App **được cập nhật** hoặc dịch vụ Google Play services thay đổi trạng thái.
- Device **reboot**, khi OS cho phép app nhận signal và người dùng từng bật tính năng.
- Permission/location settings thay đổi hoặc user tắt rồi bật nhắc.
- Config site/radius/dwell/ca làm việc thay đổi.
- Account logout/switch; geofences của account trước phải được gỡ hoặc vô hiệu.
- App mở lại sau khi user **force-stop**; không giả định OS đã giao events trong lúc bị stop.
- Lỗi registration trước đó chưa được khắc phục.

Sau khi process chết, một số đăng ký geofence vẫn do Google Play services giữ; **không đồng nghĩa mọi loại reset giữ nguyên**, và app không có lý do re-add mỗi frame. Tầng repository nên có **desiredState, revision, lastAttempt, registrationResult** để reconcile một cách có kiểm soát.

### 11.2. Boot receiver chỉ là điểm kích hoạt reconciliation

~~~xml
<uses-permission
    android:name="android.permission.RECEIVE_BOOT_COMPLETED" />

<application>
    <receiver
        android:name=".location.GeofenceReconcileReceiver"
        android:enabled="true"
        android:exported="false">
        <intent-filter>
            <action
                android:name="android.intent.action.BOOT_COMPLETED" />
        </intent-filter>
    </receiver>
</application>
~~~

Mẫu này **không bảo đảm** mọi OEM sẽ giao broadcast, không cấp FINE/BACKGROUND và không cho quyền chạy job trái background restrictions. Receiver chỉ enqueue **reconciliation work nhỏ** khi được phép; worker kiểm lại user opt-in, account, permission, location/Play services, revision và quota trước addGeofences. Nếu feature off, không re-register.

### 11.3. Quy trình reconcile an toàn

~~~text
Desired sites từ DB:
  SITE-A revision 2 -> enabled
  SITE-B revision 1 -> enabled
  SITE-C revision 5 -> disabled

Reconcile:
  1. Check user session + opt-in còn hiệu lực.
  2. Check quyền foreground precise + background khi áp dụng.
  3. Check Location Settings và Play services.
  4. Select active sites theo quota và lịch.
  5. Remove obsolete known request IDs.
  6. Add/replace stable request IDs mới.
  7. Store registration result hoặc error.
  8. Backoff nếu lỗi tạm, không lặp add mỗi Activity resume.
~~~

GeofencingClient có thể thay thế geofence cùng requestId. Nếu site có cùng ID ở **hai account**, cần namespace/định danh riêng hoặc một mapping chắc chắn để tránh thay nhầm cấu hình. Đừng truyền dữ liệu nhạy cảm trong requestId; lưu ánh xạ ID giả danh → site metadata trong DB.

### 11.4. Tắt feature phải có hiệu lực thực

Khi user chọn **Tắt nhắc vị trí**, app gỡ geofences, dừng lịch reconcile, hủy thông báo chưa gửi nếu product policy yêu cầu, xóa/giữ dữ liệu theo privacy policy; nếu OS service đang unavailable, ghi pending removal và chặn **mọi late callback** từ site không còn enabled.

## 12. Android: geofence khác continuous foreground service tracking

Một phiên chia sẻ đường đi/navigation liên tục có thể cần **FusedLocationProvider updates**, ưu tiên update intervals/accuracy theo UX và service owner thật. Geofencing để nhắc một số địa điểm **không cần một GPS polling service luôn chạy**.

### 12.1. Khi nào location FGS hợp lý?

| Nhu cầu | Hướng thiết kế |
|---|---|
| Nhắc vào vùng khi app không mở | GeofencingClient + PendingIntent |
| Gắn tọa độ khi user mở phiếu | Foreground one-shot; không cần FGS |
| Navigation/chia sẻ lộ trình một phiên user bật | Location FGS/background APIs nếu đáp ứng policy |
| Upload phiếu đã lưu theo site | WorkManager/outbox; **không cần giữ location hardware** |
| Dự đoán user vào vùng trước 1 giây | Không hứa bằng geofence; xem lại yêu cầu sản phẩm |

Location FGS trên Android cần **foreground service type location**, quyền tương ứng và notification/permission. Trên Android 14/API 34+ có quy tắc **while-in-use foreground service creation**: khởi tạo location FGS khi app đã background có thể bị từ chối, trừ trường hợp đáp ứng điều kiện và quyền cần thiết. Background permission không phải giấy phép chạy foreground service tùy tiện.

### 12.2. Manifest FGS mẫu có điều kiện

~~~xml
<uses-permission
    android:name="android.permission.FOREGROUND_SERVICE" />
<uses-permission
    android:name="android.permission.FOREGROUND_SERVICE_LOCATION" />

<application>
    <service
        android:name=".tracking.ActiveTripService"
        android:exported="false"
        android:foregroundServiceType="location" />
</application>
~~~

Đây chỉ là **một phần manifest** của feature navigation/tracking có lý do thật, **không phải** thứ tự động thêm vào mọi app dùng geofence. Cần thêm location permissions, runtime prerequisites, loại FGS, targetSdk và background start policy theo tài liệu Android; không tự bật location FGS để né geofence latency.

### 12.3. Sự khác nhau về năng lượng và dữ liệu

| Thiết kế | Dữ liệu được lấy | Ảnh hưởng thường gặp |
|---|---|---|
| Geofencing OS | Transition/region events | Thường tiết kiệm hơn location polling, nhưng trễ/độ tin cậy phụ thuộc OS |
| Foreground one-shot | Một/số ít location fixes khi user hỏi | Quyền hạn chế, không chạy ngày đêm |
| Continuous tracking | Nhiều điểm theo thời gian | Pin, upload, privacy/retention phức tạp hơn |
| Periodic WorkManager polling | Vị trí theo lịch OS best-effort | Có thể bị trì hoãn, không thay geofence đúng nghĩa |
| Check-in thủ công | Site user chọn và xác nhận | Không theo dõi người dùng |

**Không dùng WorkManager định kỳ để gọi GPS nhiều lần khi nền chỉ vì muốn nhắc geofence.** Worker có thể bị OS hoãn, vẫn làm tăng truy cập dữ liệu và không bảo đảm sự kiện ranh giới.

### 12.4. Stop là một lệnh nghiệp vụ thật

Nếu user Stop theo dõi chuyến công tác, app phải ngừng location updates, dừng FGS khi không còn nhiệm vụ, xử lý outbox theo chính sách và không tiếp tục thu vị trí vì một worker chưa được cancel. Chỉ đổi icon từ “Đang theo dõi” sang “Đã tắt” trong UI là **privacy bug**.

## 13. Android: chiến lược test năng lượng và độ tin cậy

### 13.1. Kịch bản device test cần ghi đủ điều kiện

~~~text
Test:
  appBuild, targetSdk, Android version, Play-services version
  location services on/off, Location Accuracy on/off
  foreground precise/background permission
  Wi-Fi/Bluetooth/cellular availability
  Battery Saver, Doze, OEM background restrictions
  screen on/off, app visible/background/force-stop
  radius/dwell/responsiveness/active fence count
  observed arrival window, receiver timestamp
  expected/observed + evidence
~~~

Test bằng **mock GPS trong emulator** giúp kiểm application logic và mapping ID, nhưng không chứng minh reliability trong **nhà xưởng, hầm xe hoặc địa hình có tín hiệu kém**. Cần hardware/field test và đo tỉ lệ false-positive/missed-event trong môi trường đại diện.

### 13.2. Ưu tiên site theo lịch, không “càng nhiều càng tốt”

Nếu database có 300 sites nhưng API giới hạn 100, chọn các site người dùng **đang theo dõi và có lịch gần nhất**, giữ một khoảng quota cho biến động, gỡ site hết lịch và reconcile thay đổi. Nếu nhiều geofence chồng lên nhau, có thể nhận nhiều transitions trong một callback: UI nên gom thông điệp hợp lý, không spam mỗi site một notification.

### 13.3. Dữ liệu telemetry phải tối thiểu

Có thể đo:
- mã lỗi/loại transition;
- số geofences đăng ký, lần thử và registration status;
- nhóm latency nhận event, Battery Saver state;
- số notifications bị suppress vì cooldown/permission;
- ID giả danh, không raw GPS và không tài khoản thật.

Không log toàn bộ lịch sử GPS hoặc tên công trường nhạy cảm chỉ để kiểm một lỗi đăng ký. Telemetry bản thân nó cũng phải được kiểm privacy policy và store disclosures.

### 13.4. Tiêu chí nghiệm thu thực tế

Geofence chỉ có thể được xem là **phù hợp sản phẩm** khi test chứng minh một phần lớn user trong điều kiện mục tiêu nhận được **nhắc hữu ích trong khoảng chấp nhận được**, chứ không dựa một vài lần demo thành công. Nếu false alarms/missed alerts vượt mức UX chấp nhận, giảm phụ thuộc geofence, chuyển sang check-in/QR hoặc thiết kế lời nhắc theo lịch/foreground.

## 14. iOS: When In Use, Always và độ chính xác là hai vấn đề riêng

iOS Core Location có hai hướng authorization lớn:
- **When In Use:** ưu tiên khi app cần vị trí trong lúc user sử dụng hoặc session hợp lệ có hoạt động foreground/background cụ thể.
- **Always:** xem xét nếu user **chủ động bật tính năng tự động phản ứng với vị trí khi app không hiển thị**, cần OS có thể launch app theo region event, và đáp ứng chính sách.

**Always không đồng nghĩa precise.** Phạm vi thời gian **When In Use/Always** và độ chính xác **reduced/full** là hai chiều riêng. Không xin Always cho feature “Gắn vị trí một lần”; không suy Always làm thiết bị luôn đưa vị trí chính xác.

### 14.1. Info.plist purpose strings

| Khóa/cấu hình | Khi nào cần đánh giá |
|---|---|
| **NSLocationWhenInUseUsageDescription** | Xin vị trí khi app đang sử dụng |
| **NSLocationAlwaysAndWhenInUseUsageDescription** | Xin Always theo Core Location và deployment target |
| **NSLocationTemporaryUsageDescriptionDictionary** | Chỉ nếu dùng temporary full accuracy request và purpose key hợp lệ |
| **UIBackgroundModes = location** | Feature background location updates phù hợp, không bật mặc định cho mọi app |
| **NSLocationRequireExplicitServiceSession** | Khi dùng mô hình explicit service session trên SDK hỗ trợ |

Các bản iOS cũ/SDK mới có thể có khác biệt về type và trình tự xin quyền. Kiểm **Info.plist thực trong IPA của đúng target** thay vì chỉ xem source project. Không thêm tất cả keys để dự phòng.

### 14.2. Mẫu purpose strings theo tính năng

~~~text
When In Use:
  "Cho phép FieldNotes gắn vị trí hiện tại vào phiếu
   khi bạn chọn Gắn vị trí."

Always:
  "Khi bạn bật Nhắc khi đến công trường, FieldNotes
   dùng vị trí để nhận biết thiết bị vào hoặc rời
   công trường đã chọn, kể cả khi ứng dụng không mở.
   Bạn có thể tắt nhắc bất kỳ lúc nào."
~~~

Chỉ dùng lời hứa đúng implementation. Nếu app không theo dõi EXIT thì bỏ “rời”; nếu upload sự kiện vị trí lên server, UI/privacy policy phải phản ánh điều đó.

### 14.3. User chỉ cho When In Use

Với quyền này, FieldNotes vẫn có thể:
- lấy vị trí khi user mở phiếu;
- hiển thị site trên bản đồ;
- chọn công trường thủ công;
- thực thi những location sessions hợp lệ trong phạm vi foreground/được phép.

Nhưng **không hứa nhận thông báo khi app đã kết thúc bất kể thời gian**. Feature nhắc nền cần authorization và giới hạn OS riêng; khi user không cấp Always, hiển thị **ForegroundOnly** hoặc **ManualFallback**, không âm thầm tăng tần suất định vị.

### 14.4. Reduced accuracy

Người dùng có thể tắt **Precise Location**, khiến estimate không đủ phân biệt hai site gần nhau. Nếu một tác vụ thực sự cần full accuracy, Apple có API **temporary full accuracy authorization** theo purpose dictionary và điều kiện user; nhưng không tự lặp request để ép. Nếu người dùng tiếp tục chọn reduced, phải có cách nhập site/chọn bằng tay hoặc giảm kỳ vọng độ chính xác. Một geofence nhỏ không phù hợp khi uncertainty lớn hơn radius.

### 14.5. Always không cho phép theo dõi vô hạn

OS vẫn có thể hạn chế background, trì hoãn event, tắt dịch vụ, hoặc không launch app vì force-quit/thiết bị chưa unlock. “Đã cấp Always” là **điều kiện cần trong một số use case**, không bảo đảm giao event mọi lúc.

## 15. iOS: CLMonitor và region/condition monitoring hiện đại

**CLMonitor** là API Core Location với mô hình **actor + AsyncSequence** được giới thiệu cùng iOS 17, dùng để theo dõi **geographic conditions** hoặc beacon conditions bằng identifier. Đây không phải vòng lặp GPS liên tục.

### 15.1. Bản đồ khái niệm

| Thành phần | Chức năng |
|---|---|
| **Monitor name** | ID ổn định; chỉ một instance cùng tên tại một thời điểm |
| **Condition identifier** | ID site dùng khi add/remove và nhận events |
| **Circular geographic condition** | Center và radius bằng mét |
| **Event.state** | **satisfied/unsatisfied/unknown** |
| **AsyncSequence events** | Task quan sát sự kiện khi process đang chạy |
| **Record/lastEvent** | Thông tin quan sát mới nhất Core Location giữ |
| **20 conditions/app** | Quota OS để tất cả app đều có khả năng giám sát |
| **System relaunch** | Có thể launch app khi condition đổi nếu OS/authorization cho phép |
| **After reboot** | Theo dõi/launch bị giới hạn cho tới khi user unlock |

Không tạo một CLMonitor mới trong mỗi SwiftUI .task hoặc mỗi lần scene xuất hiện. Một **app-level location coordinator** giữ monitor và Task theo dõi; SwiftUI chỉ render repository state.

### 15.2. CLMonitor skeleton theo SDK hỗ trợ

~~~swift
import CoreLocation
import Foundation

@available(iOS 17.0, *)
final class SiteConditionObserver {
    private var eventsTask: Task<Void, Never>?

    func begin() {
        guard eventsTask == nil else { return }

        eventsTask = Task {
            // Một monitor name ổn định cho ứng dụng.
            let monitor = await CLMonitor("fieldnotes-sites")
            let center = CLLocationCoordinate2D(
                latitude: 10.1234,
                longitude: 106.1234
            )

            // Type name phải đối chiếu Xcode SDK cụ thể.
            let condition = CLMonitor.CircularGeographicCondition(
                center: center,
                radius: 200
            )

            await monitor.add(
                condition,
                identifier: "SITE-A"
            )

            do {
                for try await event in monitor.events {
                    if Task.isCancelled { break }

                    // Chuyển event.identifier/event.state
                    // thành semantic observation trong repository.
                    // Validate account, enabled state, dedupe.
                    _ = event
                }
            } catch {
                // Phân loại và báo lỗi có kiểm soát.
            }
        }
    }

    func stopObservation() {
        eventsTask?.cancel()
        eventsTask = nil
    }
}
~~~

**Mã minh họa kiến trúc**, chưa là production-ready Swift. Tên type của circular condition, actor isolation, availability và Sendable có thể khác theo Xcode SDK. Trước khi tích hợp, áp API compiler đang dùng, quản lý **authorization/session**, lifecycle của Task và lỗi. **Cancel Task quan sát không tương đương gỡ một condition khỏi OS**; khi user tắt feature, phải remove theo identifier bằng API monitor tương ứng và cleanup cả session.

### 15.3. Phải có Task chờ events

Core Location lưu các records/last events và cung cấp trạng thái qua AsyncSequence. Nếu app chạy mà **không có observation Task**, các events có thể chưa được xử lý/cập nhật record cho tới khi app nhận lại. Nếu OS relaunch app vì region change, app phải **recreate monitor cùng name** và tiếp tục chờ events theo điều kiện authorization.

### 15.4. Một monitor name, một owner

Nhiều màn hình/scene có thể cần xem cùng site. Một monitor ở app scope có thể được nhiều View quan sát **thông qua repository**, không cần mỗi View mở một CLMonitor cùng name. Khi scene A đóng nhưng scene B vẫn dùng feature, không hủy shared monitor vô điều kiện.

### 15.5. Quota 20 và site prioritization

Nếu FieldNotes có 40 công trường, chỉ chọn tối đa **20 conditions** đang cần theo dõi:
1. do user chủ động bật;
2. có lịch gần nhất;
3. phù hợp site/account hiện tại;
4. chưa hết hạn;
5. đã giải quyết overlap/priority.

Không liên tục re-add 20 sites theo từng frame khi map pan. Không tự chọn 20 sites lịch sử ít giá trị chỉ để lấp quota.

### 15.6. Relaunch không phải guarantee

Apple mô tả iOS **cố gắng launch app** nếu monitored condition đổi và app không chạy, dưới điều kiện authorization/OS. Sau reboot phải chờ user **mở khóa thiết bị**. Force-quit, restricted settings hoặc hệ thống không sẵn sàng có thể chặn. Không dùng CLMonitor làm bằng chứng duy nhất cho **chấm công, an toàn tính mạng hoặc việc phải nhắc đúng giây**.

## 16. iOS: CLLocationManager region monitoring truyền thống

Trên deployment target cũ hoặc dự án đang dùng delegate APIs, **CLLocationManager** quản lý **CLCircularRegion** và các callback như didEnterRegion/didExitRegion. Đường này có mô hình owner khác CLMonitor; khi nâng cấp không đăng ký **hai đường cùng một vùng** để rồi nhận hai notifications.

### 16.1. Khung đăng ký circular region

~~~swift
import CoreLocation
import Foundation

final class LegacyRegionManager: NSObject, CLLocationManagerDelegate {
    private let manager = CLLocationManager()

    override init() {
        super.init()
        manager.delegate = self
    }

    func monitorSite(
        center: CLLocationCoordinate2D,
        radiusMeters: CLLocationDistance,
        siteID: String
    ) {
        guard CLLocationManager.isMonitoringAvailable(
            for: CLCircularRegion.self
        ) else {
            return
        }

        let maxRadius = manager.maximumRegionMonitoringDistance
        guard maxRadius > 0, radiusMeters > 0 else {
            return
        }

        let region = CLCircularRegion(
            center: center,
            radius: min(radiusMeters, maxRadius),
            identifier: siteID
        )

        region.notifyOnEntry = true
        region.notifyOnExit = true
        manager.startMonitoring(for: region)
    }

    func locationManager(
        _ manager: CLLocationManager,
        didEnterRegion region: CLRegion
    ) {
        // Xác minh active site/account, dedupe và ghi local event.
    }

    func locationManager(
        _ manager: CLLocationManager,
        didExitRegion region: CLRegion
    ) {
        // Không auto hoàn thành phiếu.
    }

    func locationManager(
        _ manager: CLLocationManager,
        monitoringDidFailFor region: CLRegion?,
        withError error: Error
    ) {
        // Phân loại lỗi, hiển thị fallback trong UI.
    }
}
~~~

Đoạn code chưa triển khai authorization, current region state, notification hoặc repository; chỉ minh họa **vòng đời region manager và cách kiểm device capability**. Trong production, owner giữ manager/delegate lâu đủ, đăng ký/hủy regions theo user opt-in và authorization, không tạo manager cục bộ rồi để bị release.

### 16.2. Start monitoring không tự phát ENTER

Nếu user đã đứng trong vùng lúc app đăng ký, OS có thể chưa phát ENTER vì đó không phải transition mới. Với legacy API, có thể gọi **requestState(for:)** để yêu cầu đánh giá trạng thái một region; kết quả qua delegate, không đảm bảo đồng bộ hoặc đúng giây.

### 16.3. Khôi phục khi app được OS launch

Nếu OS relaunch app để giao region events khi không có UI đang mở, app phải:
1. khởi tạo app-level location owner đúng thời điểm;
2. khôi phục thông tin site và account đã bật nhắc;
3. giữ CLLocationManager/delegate hoặc CLMonitor Task theo API lựa chọn;
4. kiểm authorization/service state;
5. xử lý event và lưu local data tối thiểu;
6. không tự mở SwiftUI screen; chỉ notification nếu người dùng cho phép.

### 16.4. Không xử lý hai nguồn event như hai biến cố độc lập

Một lần nâng cấp từ legacy CLLocationManager sang CLMonitor cần **migration policy**: gỡ/clear đường cũ khi chắc chắn, lưu stable IDs và quản lý notification dedupe. Nếu cùng site nhận cả callback delegate và CLMonitor event, hai tín hiệu đó **không chứng minh hai lần user đến**.

## 17. iOS: CLServiceSession, CLBackgroundActivitySession và background mode

Apple có các API session location hiện đại (trên SDK/iOS hỗ trợ) như **CLServiceSession**, **CLBackgroundActivitySession** và luồng **CLLocationUpdate.liveUpdates**. Chúng giúp khai báo/duy trì nhu cầu **cập nhật vị trí**, nhưng không phải cách bỏ mọi giới hạn background. **Region monitoring** và **continuous updates** là hai use case khác nhau.

### 17.1. Phân biệt ba hoạt động

| Hoạt động | Mục tiêu | Thiết kế |
|---|---|---|
| **CLMonitor/region monitoring** | Biết khi condition vùng thay đổi | Đăng ký condition, OS có thể launch app để xử lý event |
| **CLLocationUpdate/liveUpdates** | Nhận chuỗi điểm theo thời gian | Session owner rõ, độ chính xác/diagnostics/background policy |
| **CLBackgroundActivitySession** | Hỗ trợ một phiên cập nhật vị trí đang hoạt động khi chuyển nền theo API hỗ trợ | Phải khởi tạo từ ngữ cảnh hợp lệ, rõ với user, dọn khi Stop |

**Không bật UIBackgroundModes=location chỉ vì muốn có một notification “đến công trường”.** Với location updates chạy nền thật, cần background mode/capability và service session policy theo hướng dẫn Apple; với region monitoring có mechanism OS riêng để launch khi sự kiện đến, nhưng vẫn cần authorization đúng.

### 17.2. Service session không thay authorization

Tài liệu Core Location hiện đại mô tả **CLServiceSession** yêu cầu When In Use hoặc Always, và có trường hợp Core Location thiết lập implicit When In Use service session khi dùng CLMonitor/CLLocationUpdate/CLBackgroundActivitySession, trừ cấu hình explicit session. Nhưng **điều đó không tự cấp Always** hay được phép đọc vị trí mọi lúc. Muốn background relaunch theo location events cần kiểm cấp quyền thực và conditions phù hợp.

Nếu app tự yêu cầu Always, phải:
- giải thích lợi ích rõ và khác foreground;
- yêu cầu trong ngữ cảnh user chủ động bật tính năng;
- xử lý hệ điều hành có thể cấp provisional/limited form theo flow;
- kiểm status sau khi user phản hồi và có thể thay ở Settings;
- cung cấp fallback không nền khi không được cấp.

### 17.3. Tạo session khi còn foreground, khôi phục theo OS

Apple hướng dẫn rằng với background location updates, **service/activity sessions cần được tạo khi app đang foreground** theo trường hợp áp dụng, và nếu app được OS relaunch ở background, phải khôi phục session thích hợp kịp lúc để tiếp tục nhận events. Không tự mở tracking session mới ở background chỉ vì app startup. Đồng thời **session object trong RAM không sống qua process death**, cần restore intention từ local state.

### 17.4. Khi nào Always thực sự có ý nghĩa?

FieldNotes chỉ có **“Gắn tọa độ”** → When In Use phù hợp.

FieldNotes có **“Nhắc khi thiết bị vào vùng đã chọn khi không mở app”** → có thể cần Always và quyền được giải thích, nhưng user không bắt buộc bật. OS có thể launch theo monitored region conditions khi đủ điều kiện.

FieldNotes có **“Theo dõi lộ trình công tác”** → một **foreground-started tracking session** với background location policies, battery/indicator, controls Start/Stop và privacy data handling; không áp geofence callbacks để giả route trail.

### 17.5. Không giữ monitoring vì một View còn trong back stack

SwiftUI .task thường gắn với **View identity** và có thể bị cancel khi View biến mất. Region monitoring ở cấp **app/session** không nên phụ thuộc việc màn hình cài đặt vẫn hiển thị. Khi user đã bật reminder (và OS cho phép), app-level owner đảm nhiệm monitor; khi user tắt reminder, owner **remove conditions** và stop observation. Không cho một .task(id:) của từng site tự giữ quyền nền.

## 18. iOS: notifications, route đến giao diện và quyền từ chối

Geofence event không tự hiện notification. App phải có cơ chế **UNUserNotificationCenter**/notification authorization và nội dung phù hợp; người dùng có thể tắt thông báo hoặc Focus. Đừng dùng background location như cách vượt quyền notification.

### 18.1. Chuỗi giao event đúng UX

~~~text
Core Location condition changed:
  -> Core Location giao event khi OS cho phép.
  -> App-level coordinator validate site/permission/account.
  -> Local DB lưu semantic observation nếu hợp lệ.
  -> Check user bật reminders và permission notification.
  -> Nếu được phép: schedule local notification ngắn.
  -> User chạm notification: mở app/site ID phù hợp.
  -> Không tự check-in hoặc ghi thời gian chấm công.
~~~

Nếu notification bị denied, vẫn có thể hiển thị “Có lời nhắc theo khu vực” khi user chủ động mở app, theo policy/retention; **không dùng Alert/âm thanh trực tiếp từ background** để lách Focus.

### 18.2. Nội dung thông báo không tiết lộ quá mức

Không đưa tên khách hàng, địa chỉ công trường bí mật, tài khoản cá nhân hoặc tọa độ raw lên màn hình khóa nếu có thể gây lộ. Một thông báo trung tính:

> “Bạn có phiếu kiểm tra gần khu vực đã theo dõi. Chạm để xem trong FieldNotes.”

Trong app, sau khi user mở khóa và authorization nghiệp vụ được kiểm tra, mới hiển thị site/phiếu cụ thể. Dedupe để không gửi notification liên tiếp khi device bị nhiễu vị trí.

### 18.3. Revoke authorization giữa vòng đời

Nếu user tắt Location Services, Precise Location hoặc Always trong Settings:
- cập nhật khả năng của feature;
- ngừng phát/persist observations không còn thuộc quyền hợp lệ;
- không âm thầm chuyển sang tracking thường trực;
- giải thích hành vi hiện tại bằng text/semantics;
- cung cấp lựa chọn thủ công hoặc user chủ động cấp lại khi muốn.

**Một condition đã đăng ký không chứng minh user còn đồng ý theo dõi**; ý định user trong app và authorization OS phải được kiểm lại.

## 19. Các trường hợp iOS không nên hứa quá

### 19.1. Máy vừa khởi động lại

Apple nêu monitoring chỉ có thể hoạt động sau khi user **mở khóa thiết bị sau reboot**. Nếu người dùng mang máy qua site trước khi unlock, không có cơ sở hứa event được giao tức thì. Khi app được mở lại, hãy reconcile/hiển thị status unknown, không tự phát “bạn đã đến” từ một snapshot cũ.

### 19.2. User force-quit hoặc Location Services off

Force-quit có thể ngăn hệ thống tự relaunch app vì location conditions tùy OS và hoàn cảnh. Location Services disabled hoặc device không hỗ trợ cũng làm monitoring ngưng. Feature phải mô tả là **nhắc hỗ trợ, không phải hệ thống cảnh báo được bảo đảm**.

### 19.3. Device có 20 conditions limit

Không “xoay 20 conditions mỗi 30 giây” để theo dõi 200 site; việc đó làm phức tạp registration, tăng work và vẫn không giúp bạn phát hiện thời điểm vào vùng đã bị gỡ. Ưu tiên site theo lịch/hành vi user, hoặc chọn một UX khác.

### 19.4. Không có precise location

Trong không gian kín, reduced accuracy và location confidence thấp có thể khiến CLMonitor không xác định vào/ra vùng đúng mong đợi. Nếu tính năng quá nhạy với vị trí chính xác từng mét, geofence OS không phải lựa chọn bảo đảm; cân nhắc mã QR/NFC/thiết bị xác nhận với quyền riêng và user action phù hợp.

### 19.5. Không phân biệt iOS/iPadOS/visionOS/macOS

Core Location geofencing/relaunch behavior khác giữa nền tảng Apple. Apple lưu ý monitor API không hoạt động giống nhau trên macOS và không có region monitoring tương đương trong một số môi trường visionOS. Một app hỗ trợ iPad/visionOS không được giả định **cùng hardware, background relaunch và quyền** như iPhone.

### 19.6. Data privacy khi app offscreen

Dù app không render map, một location event vẫn liên quan người dùng và có thể chứa thông tin nhạy cảm về công việc/tần suất đến nơi. Giữ **site ID giả danh**, xoá lịch sử không cần, không ghi nguyên chuỗi GPS trail nếu feature chỉ nhắc. Khi logout/account switch, gỡ observation/conditions không thuộc quyền và không cho app mở notification của account cũ.

## 20. Chia sẻ ngữ nghĩa nghiệp vụ, giữ adapter OS riêng

Android và iOS có thể cùng đáp ứng một yêu cầu **nhắc khi đến công trường**, nhưng không có lời gọi API nào tương đương hoàn toàn. Với hai ứng dụng native hoặc một framework đa nền tảng, hãy chia sẻ **contract trạng thái và quy tắc nghiệp vụ**; Android/iOS tự chịu trách nhiệm authorization, registration và callback.

### 20.1. Kiến trúc ports & adapters

~~~mermaid
flowchart TD
    UI["User bật/tắt Site reminders"] --> REPO["DesiredSiteRepository"]
    REPO --> POLICY["Permission & quota policy"]
    POLICY --> PORT["GeofencePlatformPort"]
    PORT --> ANDROID["GeofencingClient + PendingIntent"]
    PORT --> IOS["CLMonitor / CLLocationManager"]
    ANDROID --> EVENT["Native transition adapter"]
    IOS --> EVENT
    EVENT --> CHECK["Validate account + site + opt-in"]
    CHECK --> DEDUPE["State/dedupe coordinator"]
    DEDUPE --> DB["Local observations / reminder intents"]
    DB --> NOTIF["OS notification khi được phép"]
    DB --> SYNC["Optional sync theo product policy"]
    DB --> UI
~~~

**Owner** của monitor ở cấp ứng dụng/session, không phụ thuộc một Compose/SwiftUI View. Repository giữ danh sách site người dùng muốn theo dõi, kể cả khi OS đã xóa registration. Notification chỉ là **biểu hiện** của một observation hợp lệ, không phải nguồn sự thật về việc user đã làm việc.

### 20.2. Domain contract độc lập Android/iOS

~~~kotlin
data class FollowedSite(
    val siteId: String,
    val centerLat: Double,
    val centerLon: Double,
    val radiusMeters: Double,
    val configRevision: Long,
    val enabled: Boolean,
)

enum class ZoneState {
    UNKNOWN, INSIDE, OUTSIDE
}

enum class ZoneTransition {
    ENTER, EXIT, DWELL
}

data class ZoneObservation(
    val siteId: String,
    val transition: ZoneTransition,
    val receivedAtMillis: Long,
    val configRevision: Long,
    val accountScope: String,
)

interface GeofencePlatformPort {
    suspend fun reconcile(
        sites: List<FollowedSite>
    ): RegistrationOutcome

    suspend fun stopAll(): RegistrationOutcome
}

sealed interface RegistrationOutcome {
    data object Registered : RegistrationOutcome
    data class Unavailable(val reason: String) :
        RegistrationOutcome
}
~~~

Đây là **mô hình thiết kế**, chưa phải implementation hai nền tảng. Trường **receivedAtMillis** chỉ cho biết thời điểm app nhận, không phải timestamp chính xác user vượt ranh giới. Domain không giả định iOS có event DWELL native giống Android: nếu product cần dwell ở iOS, cần policy bổ sung từ state/timing với giới hạn OS phù hợp.

### 20.3. Observation không phải check-in

~~~text
DeviceNearSiteObserved
  -> Có thể nhắc user xem phiếu công trường.

UserOpenedSite
  -> User chủ động mở thông tin.

UserConfirmedArrival
  -> User xác nhận đã đến theo flow sản phẩm.

InspectionSavedLocally
  -> Phiếu đã được commit trên thiết bị.

InspectionSynced
  -> Server ACK đã được ghi local.
~~~

Không tự động chuyển **DeviceNearSiteObserved → InspectionSavedLocally**. Một thiết bị có thể ở gần công trường nhưng người dùng không ở đó; một callback có thể trễ, hoặc GPS sai. Nếu ứng dụng cần bằng chứng chấm công/thanh toán, geofence không là nguồn xác nhận duy nhất.

### 20.4. Không re-register theo mỗi lần render

Khi Compose recompose, iPad mở hai cửa sổ hoặc SwiftUI View bị thay identity, app không nên add geofences lần nữa vì đang hiển thị cùng trạng thái. App-level coordinator có owner duy nhất. Khi user đổi account, gỡ registration cũ hoặc vô hiệu callback chờ, không để tài khoản mới xem tên site của tài khoản trước.

## 21. Race conditions, event identity và xử lý trùng

### 21.1. Callback đến sau khi user tắt

~~~text
T0 User bật nhắc SITE-A revision 1.
T1 OS quan sát ENTER, callback được queue.
T2 User chọn Tắt nhắc SITE-A.
T3 App yêu cầu gỡ registration.
T4 Callback ENTER cũ đến worker.
T5 Worker đọc repository và thấy enabled=false.
T6 Worker bỏ qua notification, không bật lại site.
~~~

App phải kiểm **opt-in và authorization ngay lúc xử lý**, không chỉ khi đăng ký. Không có guarantee mọi event đã queue biến mất tức thì khi user tắt feature.

### 21.2. Session/account switch khi event đang pending

~~~text
Account A:
  SITE-A user enabled revision 3.

Logout A, login B.
  Old Android PendingIntent hoặc iOS event được xử lý muộn.

Worker/coordinator:
  Xác nhận account/session/config revision hiện tại.
  Không đọc site A bằng quyền của B.
  Không hiển thị notification của A trong session B.
  Không ghi check-in hoặc upload event cho B.
~~~

Permission thiết bị còn granted **không đồng nghĩa** user B được quyền xem dữ liệu của A. Dùng request IDs giả danh, không chứa raw email hay tọa độ cần giữ bí mật.

### 21.3. Exactly-once là trách nhiệm ứng dụng, không phải OS guarantee

Android event thường có transition và danh sách triggering IDs; iOS cung cấp condition event/state. Không có một **event ID nghiệp vụ duy nhất được OS bảo đảm** cho mọi trường hợp. Vì thế:
- local event ID sinh lúc nhận chỉ giúp lưu một record, **không tự giải quyết callback lặp**;
- dùng last known state, site revision và ngữ cảnh để nhận ra transition hợp lệ;
- giới hạn notification theo site/user choice để không spam;
- với tác vụ có tác dụng lâu dài, dùng operationID và idempotency riêng;
- không giả định mọi ENTER luôn có EXIT hoặc event được giao đúng thứ tự.

### 21.4. Dedupe notification khác dedupe observation

Một chuỗi **ENTER → EXIT → ENTER** trong thời gian ngắn có thể là nhiễu GPS, cũng có thể người dùng thật đi lại. Có thể suppress notification trong một cooldown UX, nhưng không tự xóa dữ liệu có ý nghĩa nếu nghiệp vụ yêu cầu giữ state. **Không dùng cooldown cố định để kết luận user không ra khỏi vùng**.

### 21.5. Event trễ khi lịch đã hết hạn

~~~text
Geofence callback:
  siteId, transition, receivedAt

Validate:
  Site còn theo dõi?
  Account còn đúng?
  Shift/site schedule còn hiệu lực?
  Có phiếu cần thực hiện?
  User đã check-in xong?
  Permission/notifications còn phù hợp?
  Event có quá cũ để nhắc không?

Output:
  Optional reminder intent.
  Không tự hoàn thành công việc.
~~~

Nếu một event đến sau giờ làm, không gửi thông báo “Bắt đầu kiểm tra” khi lịch đã hết. Nếu một lần vào vùng được hệ thống giao muộn, **không ghi ngày giờ vật lý giả** của lúc bước qua ranh giới.

### 21.6. Không có callback không chứng minh user vắng mặt

Location Services off, Force-stop, Battery Saver, thiết bị hết pin hoặc radio yếu có thể làm app không nhận ENTER. Không có event **không chứng minh** user chưa tới. Tương tự, nhận ENTER **không chứng minh** họ đã kiểm tra công trường.

## 22. Offline-first: geofence event không thay kết quả nghiệp vụ

Geofencing có thể xảy ra khi thiết bị offline. FieldNotes vẫn phải cho user mở danh sách phiếu đã lưu, ghi chú và check-in thủ công. **Không bắt upload vị trí lên server rồi mới cho user điền form**.

### 22.1. Luồng offline

~~~text
OS transition SITE-A (nếu sự kiện được giao)
    -> Validate site/account/opt-in
    -> Local semantic observation
    -> Optional OS notification nếu user cho phép
    -> User chủ động mở phiếu
    -> Local edit/commit
    -> Outbox pending
    -> Network restored
    -> Upload theo cùng operationID
    -> Server ACK
    -> DB syncStatus=synced
~~~

Một geofence event chỉ là **lời nhắc**; SavedLocally chỉ khi transaction DB hoàn tất, còn Synced chỉ khi ACK server được ghi local. Không coi việc WorkManager enqueue hoặc OS đăng ký geofence là thao tác nghiệp vụ đã hoàn thành.

### 22.2. Trạng thái UI phải nói thật

| Trạng thái | Nội dung UI | Hành động |
|---|---|---|
| **Disabled** | “Nhắc khi đến công trường: Tắt” | User có thể bật khi muốn |
| **PermissionMissing** | “Chưa cấp quyền cần để nhắc nền” | Hướng dẫn, có bỏ qua |
| **Registering** | “Đang thiết lập vùng nhắc” | Chờ result |
| **Monitoring** | “Đang theo dõi vùng đã chọn” | Không hứa sự kiện đúng giây |
| **Unavailable** | “Nhắc theo vị trí tạm không khả dụng” | Check-in tay |
| **ReminderPending** | “Có phiếu gần khu vực đã chọn” | User chọn mở |
| **UserCheckedIn** | “Đã xác nhận đến nơi” | Dựa user action |
| **SavedLocally** | “Đã lưu trên thiết bị” | Có thể đang chờ sync |
| **Synced** | “Đã đồng bộ” | Dựa server ACK |

### 22.3. Không phải mọi event cần upload

Nếu tính năng chỉ **nhắc tại thiết bị**, local event có thể được xử lý/xóa theo retention mà **không gửi lên server**. Nếu sản phẩm còn có user check-in, backend có thể chỉ nhận **user-confirmed operation** theo account/role. Không lưu toàn bộ trajectory chỉ vì API location đã có.

### 22.4. WorkManager/BGTaskScheduler không cấp quyền location

Chúng giúp quản lý công việc nền hợp lệ, không biến một permission denied thành granted, không bảo đảm GPS poll mỗi giây. Outbox sync phải hoạt động độc lập với geofence observation. Khi user tắt nhắc, app không khởi động tracking nền để “bù” cho sự kiện có thể mất.

## 23. Privacy và chính sách kho ứng dụng

### 23.1. Site ID + timestamp vẫn có thể tiết lộ vị trí

Dù app không lưu tọa độ GPS thô, các trường như **SITE-A lúc 08:30 mỗi ngày** vẫn có thể tiết lộ nơi làm việc, lịch di chuyển và hành vi. Cần inventory:
- dữ liệu nào lưu cục bộ hoặc gửi backend;
- purpose, account linkage và recipients;
- retention, deletion và người được xem;
- quyền bật/tắt/thu hồi user;
- dữ liệu các SDK analytics/crash/location tự thu thập;
- privacy policy và khai báo store theo định nghĩa từng nền tảng.

### 23.2. Google Play background location policy

Play hạn chế **background location** cho ứng dụng thật sự cần vì **core feature** và đáp ứng policy/disclosure/permission declaration theo trường hợp. Manifest có ACCESS_BACKGROUND_LOCATION **không tự bảo đảm được duyệt**. Khi phát hành, đọc chính sách Google Play đang áp dụng và đối chiếu video demo, UI, data use, tính năng đang phân phối.

### 23.3. Apple purpose strings và store disclosures

NSLocationWhenInUseUsageDescription và NSLocationAlwaysAndWhenInUseUsageDescription giải thích purpose khi OS hỏi, nhưng **không thay App Privacy Details, PrivacyInfo.xcprivacy hoặc privacy policy**. Nếu app/SDK thu thập location hoặc ID liên quan, khai theo định nghĩa Apple và đường dữ liệu thật. Một geofence chỉ xử lý local khác với upload từng điểm theo hành trình.

### 23.4. Permission khác product opt-in

Người dùng có thể còn quyền Always ở Settings nhưng **đã tắt “Nhắc khi đến công trường” trong FieldNotes**. App phải gỡ/disable monitoring theo ý định đó, không dùng sự tồn tại của quyền để tiếp tục. Nếu OS không cho gỡ ngay, queue removal và bỏ mọi callback muộn cho site disabled. Consent cho mục đích xử lý dữ liệu theo luật/chính sách (khi áp dụng) cũng không phải một OS permission.

### 23.5. Thiết kế privacy tối thiểu

- Chỉ giữ các site được user chọn, không tự theo dõi địa điểm xung quanh.
- Không thu GPS trail liên tục cho tính năng reminder.
- Nếu cần lưu center coordinate, dùng access control phù hợp và hạn chế telemetry.
- Notification trên màn hình khóa dùng nội dung trung tính, không tiết lộ tên khách hàng.
- Logout/account switch gỡ geofences và xóa/đổi scope cache theo policy.
- Site bị xóa phải được gỡ registration, dữ liệu lịch sử xử lý theo retention/deletion.
- SDK bên thứ ba phải audit network calls và background location dependencies.

**Tiết kiệm pin và tôn trọng quyền riêng tư thường đồng hướng**: giảm site active, dùng dwell khi phù hợp và không poll GPS liên tục.

## 24. Kiểm thử: tách logic, OS và thực địa

### 24.1. Tầng bằng chứng

| Tầng | Chứng minh được | Không tự chứng minh |
|---|---|---|
| Unit/fake event | Dedupe, account, late callback, opt-in, UI state | OS thật phát event khi user tới |
| Android instrumentation | Runtime permissions, receiver, WorkManager path | Mọi OEM/Doze/radio |
| iOS integration/XCTest | Core Location owner, authorization, callback state | Mọi địa hình và device |
| Artifact inspection | Android merged manifest, iOS target Info.plist/background capabilities | Privacy disclosure và UI đều đúng |
| Field/hardware | Latency/missed alerts trong điều kiện test | Guaranteed delivery ở mọi nơi |
| Backend/outbox | Retry/idempotency và account isolation | Event location có chính xác tuyệt đối |
| Accessibility/localization | Prompt và trạng thái dễ hiểu | Geo provider đã xác định vị trí đúng |

### 24.2. Kiểm quyền theo từng chiều

1. **Foreground denied:** không gọi API protected; có check-in thủ công.
2. **Precise denied, approximate granted:** Android GeofencingClient không được giả có FINE; iOS reduced accuracy không được xem là full.
3. **Background/Always denied:** vẫn mở phiếu/hiện map, không giám sát nền.
4. **Notifications denied:** có in-app reminder hoặc status, không bật UI ngoài ý user.
5. **Location Services off:** hiển thị unavailable, không crash-loop/retry spam.
6. **Permission revoked trong lúc đang theo dõi:** stop/cleanup và chặn callback muộn.

### 24.3. Đo độ trễ đúng loại timestamp

~~~text
T_cross_observed:
  thời gian người thử nghiệm ước lượng đã qua ranh giới.

T_receive:
  lúc app nhận geofence event.

T_process:
  lúc repository xử lý xong.

T_notify:
  lúc notification được đăng, nếu có.

Các latency:
  delivery = T_receive - T_cross_observed
  processing = T_process - T_receive
  notification = T_notify - T_process
~~~

**T_cross_observed** cũng có sai số; ghi cách quan sát bằng người/thiết bị tham chiếu. Không coi GPS log từ một điện thoại khác là ground truth tuyệt đối.

### 24.4. Simulator không thay thực địa

Mock location/emulator giúp kiểm permission screens, registration paths và domain logic; **không đủ kiểm pin, radio, reboot unlock, OEM restrictions hoặc hardware route**. Thiết bị thật cần có OS/target version, Battery Saver, Wi-Fi/Bluetooth/cellular, app background, permission và Location Accuracy states được ghi lại.

### 24.5. Định nghĩa tiêu chí thành công trước khi thử

Không tuyên bố “geofencing đáng tin 99,9%” từ vài lần mock. Chọn tiêu chí phù hợp giá trị sản phẩm: **false reminder rate**, missed reminders, latency theo phân vị, tần suất user phải check-in tay, pin, tỷ lệ opt-out và sự dễ hiểu của trạng thái UI. Nếu các chỉ số không phù hợp, **đổi sản phẩm/UX**, không chỉ tăng GPS sampling.

## 25. Ma trận kiểm thử Android, iOS và business logic

Các bảng dưới đây là **test plan**, không phải những ca đã chạy. Một test PASS cần ghi build/OS/device, permission state, steps, expected, observed và bằng chứng. **Một fake callback không chứng minh hệ điều hành sẽ gửi geofence event đúng giờ**, cũng như một field test nhận thông báo không chứng minh không còn privacy leak.

### 25.1. Android — 20 tình huống

| ID | Tình huống | Expected |
|---|---|---|
| **A01** | User chưa bật site reminder | Không xin location nền khi splash |
| **A02** | User chỉ dùng gắn vị trí foreground | Không bị bắt buộc cấp Always/background |
| **A03** | User bật reminder, chỉ cấp COARSE/approximate | Không đăng ký thành công giả cho GeofencingClient cần FINE |
| **A04** | User có FINE nhưng background chưa được cấp | Giải thích cấp theo giai đoạn, không lén đăng ký |
| **A05** | Android 11+ xin foreground và background cùng request | Test phát hiện flow sai, sửa thành từng giai đoạn |
| **A06** | Android 11+ Settings trả về vẫn denied | Không loop dialog; fallback thủ công |
| **A07** | Location Services off | Unavailable, không crash |
| **A08** | Đăng ký 1 site thành công | Chỉ ghi Registered, không tự check-in |
| **A09** | Initial trigger khi user đã đứng trong vùng | Không spam notification, dedupe initial event |
| **A10** | User đi ngang, dwell chưa đủ | Không gán đã ở site 5 phút |
| **A11** | ENTER callback trễ sau khi user tắt | Worker bỏ qua, không tự re-enable |
| **A12** | Receiver nhận nhiều triggering IDs | Xử lý từng site hợp lệ, không giả chỉ một |
| **A13** | Duplicate PendingIntent event | Không gửi nhiều reminder cho cùng semantic transition |
| **A14** | App có 101 geofences được yêu cầu | Có quota selection, không gọi API vượt giới hạn mù |
| **A15** | Tạo nhiều PendingIntents vượt limit | Reuse PendingIntent identity, kiểm error |
| **A16** | Android 12+ PendingIntent yêu cầu mutable | Có explicit receiver và FLAG_MUTABLE đúng |
| **A17** | Google Play services unavailable | Hiển thị fallback, không GPS poll vô hạn |
| **A18** | Reboot hoặc app update | Reconcile theo opt-in/permissions khi OS cho phép |
| **A19** | Force-stop ứng dụng | Không hứa nhận callback; reconcile sau mở lại |
| **A20** | Android 14+ location FGS start trái while-in-use | Bắt lỗi/điều kiện OS, không dùng FGS lách geofence |

### 25.2. iOS — 20 tình huống

| ID | Tình huống | Expected |
|---|---|---|
| **I01** | User chỉ cần location trong màn hình | Chỉ When In Use, không ép Always |
| **I02** | User bật reminder nền nhưng chọn When In Use | Giải thích giới hạn, không hứa relaunch |
| **I03** | Always granted nhưng reduced accuracy | Không giả 100 m region đáng tin |
| **I04** | Permission denied/restricted | Fallback thủ công, không OS prompt loop |
| **I05** | Location Services off | Feature unavailable, không crash |
| **I06** | Tạo CLMonitor lần đầu | Một monitor name ổn định, điều kiện được add |
| **I07** | Hai SwiftUI Views tạo cùng monitor name | Owner ngăn tạo hai instances |
| **I08** | CLMonitor events Task bị cancel | Không nhầm cancel observation với remove condition |
| **I09** | Recreate CLMonitor sau OS relaunch hợp lệ | Cùng name/IDs, tiếp tục nhận events |
| **I10** | iOS reboot trước unlock | Không hứa event được giao lúc chưa unlock |
| **I11** | Đăng ký 21 conditions | Ưu tiên tối đa 20, không tự thêm vùng thứ 21 |
| **I12** | Chuyển từ CLMonitor sang legacy delegate | Không double notification |
| **I13** | Legacy startMonitoring khi user đã trong vùng | Không tự suy ENTER vừa xảy ra |
| **I14** | Device không hỗ trợ region monitoring | Capability check, UI fallback |
| **I15** | Radius vượt maximumRegionMonitoringDistance | Validate/clamp có chủ đích, không tạo region lỗi |
| **I16** | User force-quits app | Không đảm bảo auto relaunch, có hướng dẫn thực tế |
| **I17** | User tắt một site nhưng late event đến | Chặn notification từ site disabled |
| **I18** | App đa cửa sổ iPad | Một scene đóng không hủy shared location owner khi vẫn cần |
| **I19** | Notification permission denied/Focus | In-app status, không ép notification |
| **I20** | CLServiceSession/background activity khôi phục | Theo authorization và session lifecycle hợp lệ |

### 25.3. Nghiệp vụ, bảo mật và đa nền tảng — 20 tình huống

| ID | Tình huống | Expected |
|---|---|---|
| **B01** | User tới SITE-A và nhận ENTER | Chỉ nhắc, không auto hoàn thành phiếu |
| **B02** | User bấm “Tôi đã đến” thủ công | Check-in rõ user action, độc lập geofence |
| **B03** | Không nhận callback do mất sóng | Không kết luận người dùng vắng mặt |
| **B04** | Có ENTER khi thiết bị không thuộc người đang làm | Không coi là bằng chứng người đó hiện diện |
| **B05** | ENTER → EXIT → ENTER trong thời gian ngắn | Dedupe notification nhưng không xóa transition thật vô cớ |
| **B06** | Hai vùng gần nhau cùng trigger | Không spam 2 notification không cần thiết |
| **B07** | Callback đến sau giờ làm | Revalidate lịch, không nhắc công việc đã hết |
| **B08** | User tắt reminders khi event chờ xử lý | No notification, feature remains off |
| **B09** | Logout A, login B, callback A đến muộn | Không lộ site/phiếu A |
| **B10** | Người dùng tắt Notifications nhưng giữ reminders | Tôn trọng OS, có in-app path |
| **B11** | User xoá site rồi mở lại app | Registration bị gỡ/reconcile, không theo dõi lại |
| **B12** | Offline khi OS giao event | Ghi local event nếu hợp lệ, không bắt upload |
| **B13** | User lưu phiếu offline | SavedLocally dựa DB transaction, không dựa ENTER |
| **B14** | Upload retry cùng operationID | Không tạo server event/phiếu trùng |
| **B15** | Server ACK chưa có | Không hiển thị Synced |
| **B16** | App/SDK gửi raw GPS vào analytics | Privacy review phát hiện và block release |
| **B17** | Geofence đã đăng ký, user tắt feature | OS registration gỡ hoặc pending removal + late guard |
| **B18** | Tracking session background bị Stop | Dừng updates/FGS/background session đúng |
| **B19** | Flutter/KMP bridge trả Registered | Không xem là đã đến site hoặc sẽ nhận callback |
| **B20** | Screen reader/large text | Rationale, status và check-in alternative dễ thao tác |

**Tổng cộng 60 kịch bản**: Android 20, iOS 20, business/cross-platform 20. Với phát hành thực, cần bổ sung test cho phiên bản OS, thiết bị/OEM, khu vực, đối tượng người dùng và permission policy riêng.

### 25.4. Mẫu bằng chứng

~~~text
TEST_ID           : GEO-A11
APP_BUILD         : [điền]
OS_DEVICE         : [Android API, model, build]
PLAY_SERVICES     : [version]
SITE_FIXTURE      : SITE-A, radius 200 m, revision 2
USER_OPT_IN       : true -> false trước khi callback xử lý
PERMISSION        : [precise/background settings]
EVENT             : ENTER SITE-A callback trễ
EXPECTED_WORKER   : validate enabled=false, bỏ reminder
EXPECTED_UI       : feature Off, check-in tay còn dùng được
EXPECTED_NOTIFICATION : Không gửi thông báo mới
OBSERVED          : [chỉ ghi sau khi thực thi]
EVIDENCE          : redacted trace, DB snapshot, notification log
STATUS            : NOT_RUN
~~~

Không ghi raw tọa độ hoặc địa chỉ khách hàng vào log test khi không cần. Với field test, có thể dùng **địa điểm giả lập được phê duyệt hoặc địa điểm thử nghiệm công khai**, nhưng cần phân biệt dữ liệu mock với ground truth thực.

### 25.5. Test fake receiver và domain riêng biệt

~~~text
Arrange:
  SITE-A enabled=true, revision=1
  SITE-B enabled=false, revision=4
  user currently logged into account X

Act:
  OnGeofenceEvent(SITE-A, ENTER)
  OnGeofenceEvent(SITE-A, ENTER)  // duplicate
  OnGeofenceEvent(SITE-B, ENTER)

Assert:
  SITE-A produces at most one notification intent
    theo policy cho semantic transition này;
  SITE-B produces none;
  no check-in has been committed;
  no raw GPS trail has been uploaded;
  app still supports manual check-in.
~~~

Fake test chứng minh app **không spam và không lộ dữ liệu** khi callbacks được gửi như giả định; cần test integration và hiện trường để xác minh callbacks thật có đến hay không. Đừng trộn evidence logic với evidence radio/hardware.

## 26. Bài tập thực hành: FieldNotes nhắc tại công trường

### 26.1. Dữ kiện chung của bài tập

FieldNotes đang phát triển tính năng **“Nhắc khi đến công trường”**. Các site IDs trong bài là dữ liệu giả, không liên quan vị trí của học viên. Công trường trong bài có **tọa độ giả lập** và chỉ dùng để học thuật, không coi là địa chỉ thực.

**Quy tắc sản phẩm được cho sẵn:**
- Người dùng phải **chủ động bật** reminder cho site.
- Android dùng **GeofencingClient**, iOS dùng **CLMonitor** theo điều kiện phần cứng/quyền.
- Mặc định ưu tiên **DWELL 5 phút** cho một lời nhắc thay vì ENTER ngay lúc đi ngang.
- App có thể gửi OS notification khi user bật và OS cho phép; nếu không, chỉ cập nhật trạng thái in-app khi user mở.
- Geofence event **không tự hoàn thành phiếu** và không tự check-in.
- Một lần user xác nhận check-in có operation ID ổn định và có thể lưu offline.
- **Các ca A, B, C độc lập**, không cộng dồn trạng thái giữa các ca.

### 26.2. Ca A — vào, đi ngang, trở lại và tắt nhắc

SITE-A có radius **200 m**, dwell delay **5 phút** và responsiveness **2 phút** trên Android. Những thời điểm sau là **thời gian đo theo kịch bản**, không phải cam kết OS:

~~~text
08:00  Thiết bị đi vào SITE-A.
08:03  Thiết bị rời SITE-A.

08:10  Thiết bị vào lại SITE-A.
08:15  Đã ở trong vùng liên tục 5 phút.
08:16  User tắt Nhắc khi đến SITE-A.
08:18  Thiết bị vẫn còn trong vùng.
08:20  Một DWELL event được OS giao muộn tới worker.
~~~

Giả sử **không có các biến cố khác**, không có cảnh báo nội dung nguy hiểm và local DB đã commit hành động tắt nhắc ở **08:16**. User chưa bấm check-in, chưa điền phiếu.

**Câu hỏi Ca A:**
1. Đợt 08:00–08:03 có đủ 5 phút dwell không?
2. Từ 08:10, thời điểm **sớm nhất theo số học** có thể đạt điều kiện dwell 5 phút là lúc nào?
3. Có được khẳng định callback phải giao đúng lúc 08:15 hoặc 08:17 vì responsiveness 2 phút không?
4. Tại 08:20, worker có nên gửi notification “Bạn đã đến công trường” không?
5. Có được tự tạo check-in/phiếu SavedLocally lúc 08:20 không?
6. Những state nào nên lưu trong local DB để chặn callback đến muộn?

### 26.3. Ca B — chỉ có foreground permission

Đây là ca **độc lập**. User của FieldNotes chỉ dùng “Gắn vị trí” và muốn thử site reminders nhưng **không cho phép quyền nền**.

- Android 12+ user cấp **COARSE/approximate**, từ chối precise và background.
- iOS user cấp **When In Use/reduced accuracy**, từ chối Always.
- Notification permission cũng không được user bật.
- Người dùng vẫn muốn nhập phiếu bằng tay tại SITE-B.

**Câu hỏi Ca B:**
1. Android có được coi đã đủ quyền để đăng ký geofence Google Play services không?
2. iOS có được hứa relaunch app từ background cho lời nhắc site không?
3. UI nên nói gì, có nên tự đưa user sang Settings lặp lại không?
4. Có thể check-in thủ công và lưu phiếu offline không?
5. User tắt nhắc, app có được tiếp tục theo dõi do OS permission còn tồn tại không?

### 26.4. Ca C — vượt quota Android/iOS

Ca này **độc lập** với A và B. Tài khoản giả định có **125 công trường mà user đã chọn theo dõi**:

| Nhóm | Số site | Độ ưu tiên |
|---|---:|---|
| Có lịch hôm nay | 12 | Cao nhất |
| Có lịch ngày mai | 8 | Cao |
| Lịch xa hơn | 105 | Thấp |
| **Tổng** | **125** | |

Hệ thống dùng quy tắc **ưu tiên hôm nay → ngày mai → các site xa hơn theo thứ tự đã xác định**. Không có hạn chế nghiệp vụ khác trong dữ kiện.

**Câu hỏi Ca C:**
1. Android có thể đăng ký tất cả 125 vùng vào GeofencingClient không? Nếu theo quota 100, có bao nhiêu site được đăng ký và bao nhiêu site hoãn?
2. iOS CLMonitor tối đa 20 conditions; 20 vị trí ưu tiên sẽ gồm những nhóm nào?
3. Có nên tạo thêm PendingIntent/monitor names để lách quota?
4. Nếu 2 site thuộc nhóm hôm nay gần nhau và cùng trigger, UX nên tránh điều gì?
5. Nếu user thay đổi lịch, app cần reconcile geofence như thế nào?

### 26.5. Yêu cầu thiết kế chi tiết

1. Vẽ data flow user opt-in → permissions → registration → OS event → validation → notification/manual check-in.
2. Viết purpose/rationale cho **foreground location** và **background geofence**, tránh quảng cáo sai.
3. Trình bày Android permissions theo version API 29/30/31+ và cơ chế Settings.
4. Viết Kotlin site geofence (radius, dwell, responsiveness, request ID) và PendingIntent thích hợp.
5. Mô tả Android receiver → WorkManager → repository, không làm network dài trong receiver.
6. Nêu ít nhất **5 lỗi đăng ký** cần xử lý, gồm permission/Location Services/quota.
7. Trình bày iOS CLMonitor name, conditionID, AsyncSequence và recovery khi relaunch.
8. Nêu cách dùng CLLocationManager legacy khi deployment target cần.
9. Phân biệt Always với Precise và vì sao reduced accuracy ảnh hưởng vùng hẹp.
10. Tính kết quả thời gian Ca A, không coi hints của OS là deadline bắt buộc.
11. Đề xuất late-event guard khi user tắt reminder trước callback.
12. Trả lời quota Ca C bằng con số chính xác.
13. Thiết kế manual check-in và offline outbox khi không có quyền nền.
14. Nêu privacy controls khi user xóa site/logout/đổi tài khoản.
15. Chọn **12 test cases** từ mục 25, có Expected/Observed và evidence.
16. Phân biệt emulator/simulator và field test phần cứng.
17. Đề xuất metrics về missed reminders/false alarms/power.
18. Khi chọn KMP/Flutter, phân định code shared và native adapters.
19. Viết release gates cho quyền nền, tự động check-in sai và mất dữ liệu.
20. Giải thích vì sao “geofence Registered” không đồng nghĩa “user Arrived”.

### 26.6. Quy tắc chấm

Không cộng dồn các ca. Trong A, **thời điểm user tắt feature ở 08:16 là dữ kiện chắc chắn**, worker 08:20 phải tôn trọng. Trong B, quyền nền bị từ chối là lựa chọn của user; không tự bịa có thêm quyền vì “app cần”. Trong C, quota 100/20 là **giới hạn hiện hành của những API được bài tập chọn**, không áp một giới hạn iOS lên Android hoặc ngược lại.

## 27. Đáp án gợi ý và tự đối chiếu

### 27.1. Đáp án Ca A: DWELL không phải đồng hồ hẹn chính xác

**Lượt đầu:** 08:00 → 08:03 = **3 phút**, chưa đủ 5 phút dwell. Đừng gửi lời nhắc “đã ở trong công trường 5 phút” chỉ vì có ENTER.

**Lượt hai:** 08:10 + 5 phút = **08:15** là **mốc sớm nhất theo số học** thoả điều kiện dwell đã cho, **không phải giờ callback được bảo đảm**. Responsiveness 2 phút là best-effort hint, không cam kết giao đúng **08:17** hay một thời điểm cứng khác.

**Tắt nhắc ở 08:16:** User đã commit tính năng Off, nên sự kiện DWELL giao lúc **08:20** phải bị **chặn trước notification**. Dù OS đã queue một event từ trước, app không được mở lại monitoring hoặc tự check-in vì event đến muộn. Lưu **site ID, config revision, enabled=false, last updated time**, và worker kiểm lại đúng session/permission/feature state. Nếu event dùng config revision cũ thì bỏ qua.

**Không tự hoàn thành công việc:** không có user check-in, không có local note transaction và không có server ACK. Vì vậy không có cơ sở báo **SavedLocally** hay **Synced** cho phiếu.

### 27.2. Đáp án Ca B: vẫn dùng app khi không có quyền nền

**Android:** GeofencingClient trong bài cần **ACCESS_FINE_LOCATION** và quyền nền theo API/target áp dụng. User chỉ có COARSE và không có background, nên **không được coi đủ quyền** để đăng ký feature. App chỉ có thể dùng những foreground approximate operations phù hợp hoặc nhập tay.

**iOS:** With When In Use và reduced accuracy, **không hứa nhận geofence relaunch từ background sau khi app không chạy**. Có thể lấy location lúc user thao tác trong phạm vi được cấp, hoặc chỉ cho chọn site trên bản đồ.

**UX:** “Nhắc theo vị trí chưa bật vì bạn chỉ cho phép vị trí khi dùng ứng dụng. Bạn vẫn có thể chọn công trường và lưu phiếu thủ công.” Không đòi quyền bằng popup lặp hoặc ép mở Settings. Khi user thật sự muốn đổi quyết định, cung cấp hướng dẫn rõ. Notification denied cũng không ngăn app lưu/đồng bộ.

**Check-in:** User bấm **“Tôi đã đến SITE-B”** rồi repository commit local operation vào DB/outbox; không cần geofence và không được khai user location precise khi họ không cho quyền. Nếu app cần xác nhận danh tính/site theo business, đó là một đường kiểm khác ngoài OS geofence.

### 27.3. Đáp án Ca C: 125 site và quota

**Android:** giới hạn **100** trong bài. Theo ưu tiên, chọn **12 hôm nay + 8 ngày mai + 80 lịch xa = 100**; **25 site lịch xa** chưa được đăng ký. Không tăng quota bằng cách tạo thêm PendingIntent; làm vậy còn có limit PendingIntent riêng.

**iOS:** tối đa **20 conditions**. Theo ưu tiên, chọn **12 hôm nay + 8 ngày mai = 20**; **105 site lịch xa** chưa đăng ký. Không tạo nhiều CLMonitor names để “né” giới hạn 20 conditions/app.

Nếu hai site gần nhau cùng trigger, **không gửi nhiều notification trùng** khiến user khó hiểu; gom reminder hợp lý hoặc mời chọn site trong app. Khi lịch thay đổi, reconcile desired set: gỡ site hết ưu tiên, thêm site mới, lưu result, không re-register liên tục mỗi frame.

### 27.4. Bảng đáp án tóm tắt

| Ca | Dữ kiện quan trọng | Kết luận |
|---|---|---|
| A lượt 1 | 08:00–08:03 | **3 phút**, không đạt dwell 5 phút |
| A lượt 2 | 08:10 → 08:15 | 08:15 là **mốc điều kiện**, không phải callback SLA |
| A late callback | User Off 08:16, event 08:20 | **0 notification mới**, 0 auto check-in |
| B Android | COARSE, no FINE/no background | Không đủ quyền geofencing đã chọn |
| B iOS | When In Use/reduced/no Always | Không hứa background relaunch, dùng foreground/manual |
| C Android | 125 sites, quota 100 | **100 active, 25 deferred** |
| C iOS | 125 sites, quota 20 | **20 active, 105 deferred** |

### 27.5. Đáp án kiến trúc: nguyên tắc quan trọng

~~~text
User enabled reminder:
  -> DesiredState in DB.
  -> Request OS permissions incrementally.
  -> Register native region/geofence if eligible.

OS reports transition:
  -> Application adapter parses event.
  -> Repository checks current account/site/config revision.
  -> Dedupe semantic observation.
  -> Notification only if still enabled and allowed.
  -> User opens site/checks in manually.

User saves inspection:
  -> DB commit then SavedLocally.
  -> Outbox sync then server ACK -> Synced.
~~~

Không để **OS callback** tự đánh dấu một tác vụ hoàn thành, không dùng API geofence để lách background restrictions, và không cho user nhận thông báo nhạy cảm của tài khoản cũ sau logout.

### 27.6. Thang đánh giá

| Tiêu chí | Trọng số | Điểm khi |
|---|---:|---|
| Phân biệt geofence/tracking/foreground | 20% | Chọn ít quyền đúng use case |
| Android/iOS API và quyền | 20% | Nêu đúng limit, authorization, lifecycle |
| Event handling/race/dedupe | 20% | Late event không vượt opt-out |
| Bài toán và phép tính | 15% | 3 phút, mốc 08:15, 100/20 và hoãn đúng |
| Privacy/offline/accessibility | 15% | Check-in tay, không lộ location/account |
| Test/field evidence | 10% | Có expected/observed, không tuyên bố chạy khi chưa chạy |

Tổng **100%**. Một bài đạt khi có thể giải thích **vì sao không nhắc** trong các trường hợp nhất định; không chỉ chứng minh geofence registration chạy được.

## 28. Những anti-pattern thường gặp

1. **Dùng geofence để xác minh chắc chắn nhân viên đã có mặt**, không có xác nhận người dùng hoặc nguồn phù hợp.
2. **Dùng vòng lặp GPS mỗi 5 giây** chỉ để biết đã vào một địa điểm hay chưa.
3. **Xin background location ngay khi mở app**, dù user chỉ ghi chú thủ công.
4. **Xin foreground và background cùng request** trên Android 11+.
5. **Coi ACCESS_COARSE_LOCATION là đủ** cho mọi đường Google Play services GeofencingClient.
6. **Coi background permission tự nâng approximate thành precise**.
7. **Dùng quyền nền để bù cho việc user từ chối precise**, không tôn trọng lựa chọn.
8. **Đăng ký geofence trước khi user opt-in** rồi mới hỏi permission.
9. **Giữ ACCESS_BACKGROUND_LOCATION trong manifest mọi build**, kể cả không còn feature.
10. **Không xem merged manifest**, bỏ qua quyền do SDK thêm.
11. **Chọn radius 5 m cho mọi công trường** và hứa callback đúng ranh giới.
12. **Coi notificationResponsiveness là thời hạn cứng** theo phút hoặc giây.
13. **Tưởng DWELL delay 5 phút nghĩa callback bắt buộc tại phút thứ 5**.
14. **Không kiểm initial trigger**, khiến người dùng đang ở trong vùng nhận nhắc bất ngờ.
15. **Rung/thông báo liên tục khi GPS ở rìa geofence**.
16. **Xóa mọi ENTER trong cooldown** mà không xem nó có thể là transition mới thật.
17. **Tạo một PendingIntent cho mỗi vùng Android** đến khi vượt quota.
18. **Dùng PendingIntent immutable với GeofencingClient Android 12+** trái API requirement.
19. **Dùng mutable PendingIntent implicit/public không có kiểm soát**.
20. **Làm network dài trong BroadcastReceiver** hoặc tự start Activity từ background event.
21. **Coi WorkManager.enqueue là job đã xử lý xong** rồi đánh dấu user Arrived.
22. **Không validate account/site opt-in trong worker**, cho callback muộn phát thông báo sai.
23. **Lỗi permission/quota vẫn retry addGeofences liên tục**.
24. **Không xử lý Google Play services absent/off**, khiến app crash khi device không hỗ trợ.
25. **Không reconcile registration sau reboot/app update/permission change**.
26. **Hứa geofence luôn hoạt động ngay cả khi user force-stop app**.
27. **Tạo CLMonitor trong mỗi SwiftUI .task/onAppear**, gây owner conflict.
28. **Không có Task chờ CLMonitor AsyncSequence**, rồi mong records tự cập nhật ngay.
29. **Dùng CLMonitor và CLLocationManager cho cùng vùng** rồi xử lý duplicate hai lần.
30. **Cố dùng hơn 20 monitored conditions trên iOS** bằng cách tạo nhiều monitor names.
31. **Coi When In Use tương đương Always** trong mọi hoàn cảnh app offscreen.
32. **Coi Always đồng nghĩa Precise Location** và không test reduced accuracy.
33. **Bật UIBackgroundModes location chỉ để giữ app sống** thay cho use case hợp lệ.
34. **Mở FGS location từ background trái while-in-use restrictions** trên Android mới.
35. **Dùng Task.detached/GlobalScope để theo dõi vị trí “sống qua process death”**.
36. **Không có fallback check-in thủ công**, khiến app không dùng được khi user denied.
37. **Dùng event ENTER tự lưu phiếu thành công** mà chưa có transaction nghiệp vụ.
38. **Coi có Geofence Registered là đã tới site** hoặc notification đã hiện.
39. **Log raw GPS, lịch sử địa điểm và email user** vào analytics chỉ để đếm callbacks.
40. **Cho notification của account A hiện ở account B** sau logout.
41. **Không gỡ geofence khi user tắt nhắc**, chỉ ẩn icon trong UI.
42. **Xem unit test giả location là bằng chứng pin/reliability thực địa**.
43. **Ghi mọi missed event thành lỗi lập trình**, bỏ qua radio/OS/policy constraints.
44. **Báo tính năng “chắc chắn nhắc đúng giây”** cho một API best-effort.
45. **Quên privacy policy/store declaration** khi SDK nền thu thập địa điểm ngoài UI.

## 29. Checklist thiết kế và phát hành

### 29.1. Quyết định tính năng và quyền tối thiểu

- [ ] User goal có rõ “nhắc vào vùng” hay “cần tracking liên tục” không?
- [ ] Đã thử chọn site bằng tay/QR hoặc foreground one-shot trước khi xin nền chưa?
- [ ] Có nút **Bật/Tắt nhắc theo vị trí** tách khỏi permission OS.
- [ ] Purpose/rationale nói đúng lúc nào có thể nhận location events.
- [ ] Có fallback khi denied/Location Services off/reduced accuracy.
- [ ] Không hứa callback tức thời hoặc đúng từng giây.
- [ ] Radius/dwell/transitions được chọn theo độ chính xác và bối cảnh thật.
- [ ] Không dùng geofence làm bằng chứng duy nhất cho an toàn hoặc chấm công.

### 29.2. Android

- [ ] GeofencingClient dependency và Play services availability được kiểm.
- [ ] ACCESS_FINE_LOCATION chỉ xin khi feature thật cần và user chủ động bật.
- [ ] ACCESS_BACKGROUND_LOCATION theo API/target và policy, không khai dự phòng.
- [ ] Foreground permission và background permission được xin theo giai đoạn.
- [ ] Approximate-only state có fallback, không giả precise.
- [ ] Location Settings/Google Location Accuracy được kiểm.
- [ ] PendingIntent explicit và mutable theo yêu cầu Android 12+ GeofencingClient.
- [ ] Receiver không exported nếu không cần, và không tự mở Activity.
- [ ] Receiver parse error, transition, nhiều triggering IDs đúng.
- [ ] WorkManager payload có ID/context tối thiểu; worker validate hiện trạng.
- [ ] Giới hạn 100 geofences/5 PendingIntents được xử lý.
- [ ] Registration failures có backoff/error policy, không vòng lặp GPS poll.
- [ ] Reconcile sau reboot/update/permission/settings/account change khi được phép.
- [ ] Không tự mở location FGS khi background trái OS, không dùng cho geofence đơn giản.
- [ ] Merged release manifest và Play background location declarations đã review.

### 29.3. iOS

- [ ] Info.plist When In Use/Always descriptions đúng API và target.
- [ ] User chỉ dùng foreground không bị ép Always.
- [ ] Reduced/Full Accuracy được xử lý, có fallback thủ công.
- [ ] Monitor owner là app/session scope, không phụ thuộc SwiftUI View.
- [ ] CLMonitor name và condition IDs ổn định, đúng một instance mỗi name.
- [ ] Có Task consume events; cancellation/restart được quản lý.
- [ ] Cancel Task không bị nhầm với remove conditions của OS.
- [ ] Nếu dùng CLLocationManager legacy, delegate giữ đúng vòng đời.
- [ ] Không dùng song song hai API khiến một transition tạo hai reminders.
- [ ] Giới hạn 20 conditions/app và maximum radius được xử lý.
- [ ] Recreate monitor/session trên OS relaunch khi authorization cho phép.
- [ ] Test sau reboot-unlock và force-quit với expected phù hợp.
- [ ] Background location mode/CLServiceSession/CLBackgroundActivitySession chỉ dùng khi đúng use case.
- [ ] Notification authorization/Focus và privacy details được review.

### 29.4. Dữ liệu offline, bảo mật và accessibility

- [ ] Semantic event không tự đánh dấu Check-in hoặc phiếu hoàn thành.
- [ ] SavedLocally chỉ sau local transaction; Synced chỉ sau server ACK.
- [ ] User tắt nhắc thì late callback không làm phát notification nữa.
- [ ] Logout/account change ngăn dữ liệu site tài khoản cũ lộ cho user mới.
- [ ] Site bị xóa được gỡ registration và xử lý cache theo retention.
- [ ] Chỉ lưu event/site metadata tối thiểu, không tự thu trajectory.
- [ ] SDK/network analytics không gửi raw GPS nếu không có mục đích hợp lệ.
- [ ] Notification lock screen không phơi bày tên/địa điểm riêng tư.
- [ ] TalkBack/VoiceOver đọc được trạng thái On/Off/Unavailable.
- [ ] Check-in thủ công và chọn site vẫn dùng được khi không có quyền nền.

### 29.5. Bằng chứng kiểm thử và release gates

- [ ] Test report gắn build/targetSdk/iOS version/device/service versions.
- [ ] Có permission tests: denied, approximate/reduced, revoked, Settings return.
- [ ] Có integration tests: receiver/CLMonitor/legacy callbacks, event ID và dedupe.
- [ ] Có test multi-account, site revision, disabled feature + late callbacks.
- [ ] Có reboot, force-stop/quit, app update và OS background restrictions.
- [ ] Có quota tests 100 Android và 20 iOS.
- [ ] Có hardware field tests với Wi-Fi/radio yếu, Battery Saver và sai số vùng.
- [ ] Có measures latency, false alerts, missed reminders và pin.
- [ ] Test giả lập không bị gán nhầm là hardware validation.
- [ ] Không đánh dấu PASS nếu thiếu Expected/Observed/evidence thực.
- [ ] **Chặn release** nếu app âm thầm truy cập vị trí nền khi user chưa opt-in.
- [ ] **Chặn release** nếu permission bị từ chối mà app vẫn bắt đầu API bị cấm.
- [ ] **Chặn release** nếu late callback sau user Off vẫn gửi thông báo/tiếp tục theo dõi.
- [ ] **Chặn release** nếu geofence tự chấm công hoặc tự hoàn thành phiếu sai.
- [ ] **Chặn release** nếu dữ liệu site/account A lộ sang B.
- [ ] **Chặn release** nếu app hứa độ chính xác và thời điểm không được OS bảo đảm.
- [ ] **Chặn release** nếu Play/App Store disclosures không khớp hành vi SDK/data.

## 30. Nguồn tham khảo chính thức và cách cập nhật kiến thức

Các nguồn sau được dùng để đối chiếu **API/permission/OS policy**, không phải bằng chứng bản build của FieldNotes đã tuân thủ. Trước khi phát hành, kiểm bản Android targetSdk/Play services, iOS deployment target và Xcode SDK đang dùng. Đặc biệt cần kiểm những thay đổi liên quan background policies và loại permission.

**Android / Google**

- [Create and monitor geofences — Android Developers](https://developer.android.com/develop/sensors-and-location/location/geofencing)
- [GeofencingClient API — Google Play services](https://developers.google.com/android/reference/com/google/android/gms/location/GeofencingClient)
- [Geofence.Builder — Google Play services](https://developers.google.com/android/reference/com/google/android/gms/location/Geofence.Builder)
- [GeofencingRequest API](https://developers.google.com/android/reference/com/google/android/gms/location/GeofencingRequest)
- [GeofenceStatusCodes](https://developers.google.com/android/reference/com/google/android/gms/location/GeofenceStatusCodes)
- [Request location permissions — Android Developers](https://developer.android.com/develop/sensors-and-location/location/permissions)
- [Request background location — Android Developers](https://developer.android.com/develop/sensors-and-location/location/permissions/background)
- [Request runtime location — Android Developers](https://developer.android.com/develop/sensors-and-location/location/permissions/runtime)
- [Access location in the background](https://developer.android.com/develop/sensors-and-location/location/background)
- [Foreground service location type](https://developer.android.com/about/versions/14/changes/fgs-types-required)
- [Background start restrictions for FGS](https://developer.android.com/develop/background-work/services/fgs/restrictions-bg-start)
- [Google Play background location policy](https://support.google.com/googleplay/android-developer/answer/9799150)

**Apple**

- [Core Location overview — Apple Developer](https://developer.apple.com/documentation/corelocation)
- [Monitoring proximity to geographic regions](https://developer.apple.com/documentation/corelocation/monitoring-the-user-s-proximity-to-geographic-regions)
- [CLMonitor API](https://developer.apple.com/documentation/corelocation/clmonitor-2r51v)
- [CLMonitor CircularGeographicCondition](https://developer.apple.com/documentation/corelocation/clmonitor-2r51v/circulargeographiccondition)
- [WWDC: Meet Core Location Monitor](https://developer.apple.com/videos/play/wwdc2023/10147/)
- [Choosing the location services authorization](https://developer.apple.com/documentation/bundleresources/choosing-the-location-services-authorization-to-request)
- [Requesting authorization to use location services](https://developer.apple.com/documentation/corelocation/requesting-authorization-to-use-location-services)
- [Handling location updates in the background](https://developer.apple.com/documentation/corelocation/handling-location-updates-in-the-background)
- [CLLocationManager](https://developer.apple.com/documentation/corelocation/cllocationmanager)
- [App Privacy Details](https://developer.apple.com/app-store/app-privacy-details/)

### 30.1. Tự kiểm lại API khi nâng phiên bản

1. So version Android/targetSdk/Google Play services của bản release với tài liệu mới.
2. Kiểm Android geofence permissions, quota, PendingIntent mutability và background latency.
3. So deployment target iOS và Xcode SDK với CLMonitor/CLLocationManager/CLServiceSession.
4. Xem yêu cầu Info.plist, Always/When In Use/reduced accuracy và background modes.
5. Kiểm Google Play/App Store privacy forms với data flow của app và SDK.
6. Test lại denied, background, force-stop, reboot-unlock, offline và account change.
7. Lưu release evidence: code version, permission screen, artifact manifest, OS version, test run.

**Kết luận:** **Geofencing và vị trí nền** không đơn giản là cắm tọa độ vào một API. Trước hết phải xác định *có thực sự cần phản ứng khi app không hiển thị không*; nếu không, hãy dùng foreground location hoặc check-in thủ công. Khi có lý do rõ, Android GeofencingClient và iOS Core Location cung cấp các cơ chế monitoring tiết kiệm hơn polling GPS, nhưng **quyền nền, quota, độ chính xác, OS background limits và sự kiện best-effort** quyết định kết quả thực. Một thiết kế đáng tin phải **tôn trọng opt-in/opt-out, không gửi reminder từ callback cũ, không tự đánh dấu công việc đã hoàn thành, lưu offline đúng và không lộ vị trí/tài khoản**. Đó là tiêu chí quan trọng hơn số geofences đã đăng ký thành công.
