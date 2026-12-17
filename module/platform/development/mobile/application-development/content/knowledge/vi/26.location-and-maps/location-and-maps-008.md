# Xử lý vị trí cũ, mất tín hiệu và dịch vụ vị trí bị tắt

## Bối cảnh và mục tiêu học tập

Ứng dụng **Kiểm Kê Nhanh** có phiên bản Android và iOS. Khi nhân viên giao hàng tới kho, họ chọn **“Gắn vị trí vào biên bản”** để xác định khu vực giao nhận; bản đồ cũng gợi ý các kho gần đó. Một nhân viên đang ở tầng hầm mất tín hiệu GNSS, một người có quyền vị trí nhưng tắt Location Services, một máy trả lại tọa độ **lấy từ mười phút trước**, còn người khác chỉ cấp **vị trí gần đúng**. Nếu màn hình cứ hiển thị chấm xanh “Đang ở đây” như thể đó là tọa độ hiện thời, hệ thống có thể gửi bằng chứng sai hoặc điều hướng người dùng tới điểm không đúng.

Bài thuộc chương **Vị trí và bản đồ**, của module **MOBILE_APPLICATION_DEVELOPMENT** (thiết kế, kiểm thử và phát hành ứng dụng Android/iOS; SDK gốc, vòng đời, quyền truy cập, lưu trữ ngoại tuyến, tác vụ nền và lựa chọn giải pháp đa nền tảng). Chủ đề trực tiếp là **xử lý vị trí cũ, mất tín hiệu và dịch vụ vị trí bị tắt**. Ví dụ dùng bản đồ và xác minh giao nhận nhằm làm rõ dữ liệu vị trí, không phải hướng dẫn xây hệ thống theo dõi nhân viên liên tục.

Sau khi học, bạn có thể:

1. Phân biệt **OS permission**, **Location Services đang bật**, **khả năng provider có tín hiệu**, **vị trí cache**, **vị trí mới**, **độ chính xác**, **phạm vi precise/approximate** và **quyền tài khoản**.
2. Đánh giá một location fix bằng **thời điểm đo, tuổi dữ liệu, ước lượng sai số, nguồn/tính toàn vẹn, nhu cầu nghiệp vụ** thay vì chỉ kiểm tra có latitude/longitude.
3. Xử lý tình huống **không có fix mới, timeout, tín hiệu chập chờn, GNSS bị che, Location Services tắt, permission bị thu hồi và dữ liệu đến muộn**.
4. Dùng **Android `FusedLocationProviderClient`, `LocationAvailability`, `LocationManager`, `SettingsClient`** và dấu thời gian **`elapsedRealtimeNanos`** một cách có ý thức về lifecycle.
5. Dùng **iOS Core Location** với `CLLocationManager`, `locationServicesEnabled()`, `CLLocation.timestamp`, `horizontalAccuracy`, authorization/accuracy, delegate và scene lifecycle.
6. Thiết kế **UI bản đồ** hiển thị “vị trí lần cuối” trung thực, không nhầm với chấm vị trí hiện tại; có phương án nhập địa điểm hoặc chọn kho khi policy cho phép.
7. Đặt ngưỡng freshness/accuracy theo tính năng, phát hiện clock skew, xử lý offline, idempotency và dữ liệu nhạy cảm.
8. Kiểm thử các ca vị trí cũ, clock change, permission granted nhưng provider off, timeout, approximate, vị trí giả, app background và account switch.

## 1. Một tọa độ không đủ để trả lời “người dùng đang ở đâu?”

Khi Android/iOS trả về một đối tượng location, người học thường thấy `latitude` và `longitude`. Nhưng để đánh giá tính hữu ích, app cần biết **dữ liệu được đo khi nào**, **sai số ước lượng bao nhiêu**, **dịch vụ còn hoạt động không**, **vị trí có được cấp với phạm vi nào** và **nhiệm vụ hiện tại yêu cầu gì**.

### 1.1. Sáu câu hỏi độc lập

| Câu hỏi | Ví dụ | Nguồn xác minh |
|---|---|---|
| **Ứng dụng được truy cập vị trí không?** | Foreground coarse/fine; iOS When In Use/Always | OS authorization API |
| **Location Services đang bật không?** | Công tắc vị trí toàn thiết bị đã tắt | Android LocationManager/SettingsClient; iOS CLLocationManager |
| **Provider có thể tạo fix không?** | Đi vào tầng hầm, GNSS yếu, Wi-Fi định vị không có | Location API result, availability, timeout/error |
| **Fix có đủ mới không?** | Bản đo cách đây 8 phút dù mới được callback trả về | Timestamp/elapsed realtime của phép đo |
| **Fix có đủ chính xác không?** | Sai số 200 m nhưng cần kiểm tra cổng kho 50 m | Horizontal accuracy và policy nghiệp vụ |
| **Dữ liệu có được sử dụng vào mục đích này không?** | User chấp nhận gắn vị trí vào phiếu; tài khoản được phép gửi phiếu | UX consent/policy, backend authorization |

**“Permission granted” không có nghĩa “đã có tọa độ hiện tại”.** **“Có tọa độ” cũng không có nghĩa “đủ độ chính xác để xác minh vị trí”**. Và một location fix được đo đúng vẫn không tự trao quyền xem/sửa phiếu của tài khoản khác.

### 1.2. Phân biệt các nguồn và thời điểm

| Tình huống | App biết điều gì? | UI nên nói |
|---|---|---|
| Current fix có timestamp mới, accuracy phù hợp | Có phép đo đủ điều kiện cho tính năng hiện tại | “Vị trí vừa cập nhật” |
| Callback mới trả về **cached location cũ** | Đã nhận một đối tượng, nhưng **phép đo không mới** | “Vị trí lần cuối: 8 phút trước” |
| Vị trí mới nhưng horizontal accuracy kém | Có đo mới, độ không chắc chắn lớn | “Đang xác định vị trí chính xác hơn…” |
| Không có fix, dịch vụ vẫn bật | Chưa nhận kết quả hữu ích trong thời gian chờ | “Chưa tìm được vị trí; thử nơi thoáng hơn” |
| Location Services tắt | Thiết bị không cung cấp vị trí theo dịch vụ tương ứng | “Dịch vụ vị trí đang tắt” |
| App permission bị từ chối | Không được phép đọc vị trí | “Ứng dụng chưa có quyền vị trí” |
| Permission chỉ approximate/reduced | Được truy cập phạm vi gần đúng | “Đang dùng vị trí gần đúng” |
| Offline nhưng có fix GNSS | Tọa độ có thể vẫn có; lookup mạng có thể không | “Đã xác định tọa độ; chưa xác minh với máy chủ” |

**Mạng mất không nhất thiết làm GNSS ngừng hoạt động**. Ngược lại, vẫn có Wi-Fi/Internet không chứng minh đang có location fix. Assisted positioning, network provider, địa hình và nền tảng ảnh hưởng thời gian có kết quả.

### 1.3. “Không có tín hiệu” là mô tả UX, không phải một mã lỗi chung

Điện thoại có thể dùng **GNSS, Wi-Fi, mạng di động, cảm biến quán tính và các nguồn hợp nhất**, tùy OS và phần cứng. Trong tầng hầm, GNSS yếu nhưng Wi-Fi positioning đôi khi vẫn cho một location có sai số lớn. Nếu `getCurrentLocation()` trả `null`, nguyên nhân có thể là timeout, quyền, provider không có fix hoặc hạn chế hoạt động; **không đủ bằng chứng để kết luận chip GPS đã hỏng**.

Không nên tạo UI “Vui lòng bật GPS” trong mọi ca vì iOS và Android hiện đại thường cho app làm việc với **dịch vụ vị trí hợp nhất**, không chỉ một công tắc GPS độc lập.

## 2. Vị trí cũ (stale location) và độ chính xác là hai trục riêng

Một vị trí đã đo **rất chính xác** tại 08:00 không tự đủ mới cho nút “Xác nhận đã đến cổng kho” lúc 08:12. Một vị trí đo **vừa xong** nhưng có độ chính xác 800 m cũng không đủ cho kiểm tra bán kính 50 m.

### 2.1. Trục tuổi dữ liệu

Định nghĩa:

```text
locationAge = evaluationTime - measurementTime

freshnessPolicy:
    age <= maxAcceptedAge -> ứng viên đủ mới
    age > maxAcceptedAge  -> stale, không dùng cho yêu cầu hiện tại
    age < 0 đáng kể      -> timestamp bất thường, cần từ chối/điều tra
```

`measurementTime` là **thời điểm đo** của location, **không phải** thời điểm callback được gửi tới ViewModel. Một API có thể trả nhanh dữ liệu cache vì đang có một fix gần đây, nhưng app cần tự áp dụng ngưỡng phù hợp tính năng. Giá trị `maxAcceptedAge` do nghiệp vụ quyết định, **không phải một hằng số chung do OS bảo đảm**.

### 2.2. Trục độ chính xác ngang

`horizontalAccuracy` (iOS) và `Location.getAccuracy()` (Android) thể hiện ước lượng **độ không chắc chắn ngang** được hệ thống cung cấp, thường tính bằng mét. Đây **không phải** chứng nhận vị trí thực nằm chắc chắn trong vòng tròn đó, cũng không tự xác thực anti-spoof.

```text
accuracyPolicy:
    accuracy hợp lệ và <= maxAcceptedAccuracyMeters
        -> ứng viên đủ điều kiện về độ chính xác
    accuracy không có/âm/NaN/không hợp lệ
        -> không thể đánh giá tin cậy
    accuracy > maxAcceptedAccuracyMeters
        -> quá kém cho tính năng yêu cầu
```

Không nên dùng `accuracy=0` làm mặc định “chính xác tuyệt đối”. Một object bị map mất field không được biến thành `0 m` rồi qua bộ lọc. Với iOS, giá trị **horizontalAccuracy âm** biểu thị tọa độ không hợp lệ theo Core Location; trên Android cần kiểm tra `hasAccuracy()` và giá trị hữu hạn.

### 2.3. Ngưỡng phụ thuộc tác vụ: ví dụ minh họa

| Tính năng | Freshness ví dụ | Accuracy ví dụ | Có thể dùng cache stale? |
|---|---:|---:|---|
| Hiển thị kho gần đây trên bản đồ | 5 phút | 500 m | Có, **dán nhãn rõ là vị trí lần cuối** |
| Gợi ý kho gần nhất | 2 phút | 200 m | Có thể để gợi ý, không khẳng định đang ở đó |
| Kiểm tra vùng nhận hàng 100 m | 30 giây | 25 m | **Không** dùng stale để xác minh |
| Điền nháp địa chỉ giao nhận | 10 phút | 1 km | Chỉ gợi ý, người dùng xác nhận thủ công |
| Chứng minh có mặt tại địa điểm | Yêu cầu chặt hơn theo threat model | Theo chính sách | **Một location fix đơn lẻ không đủ bằng chứng chống giả** |

Các con số trên **chỉ dùng cho bài học**, không phải mặc định khuyến nghị của Android/iOS hay tiêu chuẩn bảo đảm cho logistics. Trong hệ thống thật, đặt threshold theo vùng, sai số thiết bị, rủi ro, privacy, khả năng fallback và thử nghiệm thực địa.

### 2.4. Hàm đánh giá chất lượng có ít nhất hai điều kiện

```text
canUseForTask(fix, policy):
    if permission/scope không đáp ứng: NeedsPermissionOrScope
    if service off: ServiceDisabled
    if no fix: NoFix
    if timestamp invalid: InvalidTime
    if age > maxAge: Stale
    if accuracy invalid: UnknownAccuracy
    if accuracy > maxAccuracy: TooInaccurate
    else: EligibleCandidate
```

**EligibleCandidate không phải “đã xác minh giao nhận”.** Backend/logic nghiệp vụ còn phải xem account authorization, vị trí kho mục tiêu, điều kiện chống giả, sự đồng ý, cập nhật dữ liệu và có thể yêu cầu nhân viên xác nhận.

## 3. Thời gian đúng: Android monotonic clock và iOS location timestamp

### 3.1. Vì sao đồng hồ tường (wall clock) có thể làm sai freshness?

Người dùng hoặc mạng có thể làm thay đổi ngày giờ thiết bị trong lúc app chạy. Nếu tính:

```text
lastFixAt = Date.now() - 4 minutes
user chỉnh giờ máy lùi 15 minutes
now - lastFixAt = -11 minutes
```

Một phép trừ wall-time có thể trả tuổi âm. **Không nên `max(0, age)` rồi coi đó là fresh** nếu giá trị âm bất thường; phải có chính sách clock skew/invalid timestamp. Thời gian server nhận dữ liệu cũng **khác thời điểm đo**.

### 3.2. Android: ưu tiên `elapsedRealtimeNanos` cho fix cùng boot

Android `Location.elapsedRealtimeNanos` mô tả thời gian monotonic tương ứng với phép đo theo đồng hồ kể từ khởi động thiết bị. So sánh với `SystemClock.elapsedRealtimeNanos()` trên **cùng thiết bị, cùng lần boot** giúp tránh thay đổi giờ hệ thống.

```text
nowElapsedRealtimeNanos = 965.000.000.000
fix.elapsedRealtimeNanos = 955.000.000.000

ageNanos = 10.000.000.000
ageMillis = 10.000 ms = 10 s
```

Đây là dữ kiện minh họa. **Không lưu `elapsedRealtimeNanos` rồi dùng trừ với đồng hồ của máy chủ hoặc sau reboot**: gốc đồng hồ monotonic bị đặt lại khi boot. Nếu cần lưu vị trí và hiển thị lịch sử sau restart, lưu **thời điểm đo UTC và metadata cần thiết**, thêm logic chống lệch giờ/nguồn tin cậy; khi không thể xác minh freshness, hãy dán nhãn **“vị trí đã lưu”**, không nhận là current.

### 3.3. iOS: `CLLocation.timestamp` và giới hạn wall clock

Core Location cung cấp `CLLocation.timestamp` (một `Date` biểu thị thời điểm location được xác định) và `horizontalAccuracy`. App có thể tính tuổi bằng `Date().timeIntervalSince(location.timestamp)`, **nhưng phải xử lý giá trị âm/không hợp lý**, độ trễ callback và thay đổi đồng hồ thiết bị. Không mặc định Core Location cung cấp một `elapsedRealtimeNanos` giống Android để gắn fix cũ vào monotonic time.

Đối với các thao tác đòi kiểm tra thời gian thực nghiêm ngặt, hãy hạn chế tuổi dữ liệu, yêu cầu fix mới có ngữ cảnh, kiểm tra freshness trong cùng phiên và sử dụng **server-side verification/protocol phù hợp** nếu cần chống giả. Không dựa vào `Date` từ client làm bằng chứng an ninh.

### 3.4. Kết hợp age, accuracy và quyền

```mermaid
flowchart TD
    USER["Người dùng chọn Lấy vị trí"] --> PERM{"Permission + scope đủ?"}
    PERM -->|"Không"| ALT["Giải thích, fallback / Settings"]
    PERM -->|"Có"| SERVICE{"Location Services bật?"}
    SERVICE -->|"Không"| OFF["Thông báo dịch vụ tắt"]
    SERVICE -->|"Có"| REQUEST["Lấy fix trong giới hạn thời gian"]
    REQUEST --> GOT{"Có location?"}
    GOT -->|"Không"| NOFIX["Chưa có fix / timeout"]
    GOT -->|"Có"| AGE{"Timestamp hợp lệ và đủ mới?"}
    AGE -->|"Không"| STALE["Vị trí lần cuối / yêu cầu mới"]
    AGE -->|"Có"| ACC{"Sai số ngang chấp nhận?"}
    ACC -->|"Không"| POOR["Độ chính xác còn thấp"]
    ACC -->|"Có"| BIZ["Xác minh chính sách nghiệp vụ"]
    BIZ --> RESULT["User xác nhận / lưu nguồn + timestamp"]
```

Sơ đồ có các **nhánh lỗi riêng biệt**. Đọc được tọa độ từ database hoặc `lastLocation` không được bỏ qua nút `AGE` và `ACC` chỉ vì đối tượng `Location` khác `null`.

## 4. Mất tín hiệu: có thể vẫn có quyền và dịch vụ đang bật

### 4.1. Tín hiệu yếu khác Location Services off

Nếu app có quyền location và Location Services bật nhưng đang ở tầng hầm, API có thể:

- Trả **vị trí cache** được đo trước đó.
- Trả fix mới với `accuracy` rất lớn.
- Trả `null` sau timeout.
- Gửi các fixes không đều, nhảy vị trí do multipath hoặc chuyển nguồn.
- Tiếp tục chờ GNSS mà chưa có fix hữu ích.

Điều đúng cần nói là **“Chưa xác định được vị trí đủ chính xác”** hoặc **“Chưa có vị trí mới”**, không quy lỗi thành người dùng chưa cấp quyền hay đã tắt dịch vụ.

### 4.2. Không đợi vô hạn

Một yêu cầu location nên có:

1. **Thời hạn chờ** phù hợp workflow (ví dụ 10–15 giây cho nút cập nhật nhanh, chỉ là giả định).
2. **Cơ chế hủy** khi user rời màn/đổi tài khoản.
3. **Kết quả có kiểu**: Fresh, Stale, TooInaccurate, NoFix, PermissionDenied, ServiceOff, Timeout, Cancelled.
4. **Lối tiếp tục** nếu nghiệp vụ cho phép: chọn kho từ danh sách, nhập địa chỉ, dùng vị trí lần cuối **có nhãn**, hoặc thử lại sau.
5. Không để một spinner chờ liên tục gây hao pin hoặc chặn cả ứng dụng.

### 4.3. Location Availability là tín hiệu gợi ý, không phải kết quả cuối

Trên Android, `LocationAvailability.isLocationAvailable` (từ Fused Location Provider) có thể cho biết **khả năng hệ thống có thể cung cấp location**, nhưng không bảo đảm chắc chắn lấy được fix, và giá trị false không tự chứng minh Location Services đã bị tắt. **Không coi availability là authorization** hoặc dùng một boolean này để xác minh đã đến địa điểm.

Trên iOS, `didFailWithError` có thể trả `CLError.locationUnknown` khi hiện thời chưa xác định được vị trí; việc còn/không còn tín hiệu phải dựa trên diễn biến request, authorization, dịch vụ, timeout và chính sách phiên, không chỉ một thông điệp lỗi tổng quát.

### 4.4. Không tự “làm mượt” một vị trí cũ thành vị trí hiện tại

Một map marker có thể được animate để dễ nhìn, nhưng animation **không thay tọa độ thực**. Không dự đoán rằng người dùng tiếp tục đi theo hướng cũ sau khi mất GNSS rồi ghi một `currentLocation` tự suy ra làm bằng chứng. Nếu dùng dead reckoning/map matching cho dẫn đường, phải ghi nguồn **ước tính** và độ không chắc chắn, không nhập nhằng với measured fix.

### 4.5. Vị trí nhảy khi tín hiệu trở lại

Khi provider có fix mới sau 3 phút không tín hiệu, tọa độ có thể nhảy mạnh. Trước khi cập nhật:

- Xác minh timestamp không stale/future, accuracy đủ cho màn.
- Không vứt bỏ **một fix mới hợp lệ chỉ vì khác điểm trước**; người dùng có thể thật sự đã di chuyển.
- Không lập tức “snap” chấm xanh 500 m và khẳng định lộ trình đã đi nếu các điểm trung gian không tồn tại.
- Với track, biểu diễn **khoảng mất dữ liệu** thay vì nối đoạn thẳng giả như đã quan sát.
- Kiểm tra tốc độ bất thường/kết quả mock khi cần, nhưng heuristic không phải anti-spoof security.

## 5. Android: đọc quyền, tình trạng Location Services và phạm vi

### 5.1. Phân tách ba điều kiện

| Điều kiện | Android API thường dùng | Trả lời |
|---|---|---|
| OS permission | `ContextCompat.checkSelfPermission` | App được phép dùng coarse/fine hay không? |
| Location Services cấp thiết bị | `LocationManager.isLocationEnabled` trên phiên bản hỗ trợ | Dịch vụ vị trí chung đang được bật? |
| Các thiết lập đáp ứng yêu cầu hiện tại | Play services `SettingsClient.checkLocationSettings` | Cấu hình thiết bị có đáp ứng location request này không? |

**`isLocationEnabled == true` không bảo đảm có fix mới**, còn kết quả `checkLocationSettings` thành công không bảo đảm accuracy thực tế đạt ngưỡng. Tương tự, một quyền `ACCESS_FINE_LOCATION` được cấp **không đồng nghĩa GPS chắc chắn sai số 5 m**.

### 5.2. Manifest và quyền runtime

```xml
<manifest xmlns:android="http://schemas.android.com/apk/res/android">
    <uses-permission
        android:name="android.permission.ACCESS_COARSE_LOCATION" />
    <uses-permission
        android:name="android.permission.ACCESS_FINE_LOCATION" />

    <application>
        <!-- Activity cấu hình theo dự án thực. -->
    </application>
</manifest>
```

Trên Android hỗ trợ lựa chọn **Approximate/Precise**, app có thể được cấp **coarse** nhưng **không fine**. Khi xin fine trên các phiên bản Android liên quan, cần thực hiện quy trình runtime permissions/manifest phù hợp, có thể request coarse và fine cùng nhau theo quy định hệ thống. **Không ép xin fine** nếu “hiển thị kho gần nhất” chỉ cần coarse.

### 5.3. Kotlin: kiểm tra phạm vi location

```kotlin
import android.Manifest
import android.content.Context
import android.content.pm.PackageManager
import androidx.core.content.ContextCompat

enum class AndroidLocationPermission {
    NONE, APPROXIMATE, PRECISE_ALLOWED
}

fun currentLocationPermission(
    context: Context
): AndroidLocationPermission {
    val fine = ContextCompat.checkSelfPermission(
        context,
        Manifest.permission.ACCESS_FINE_LOCATION
    ) == PackageManager.PERMISSION_GRANTED

    val coarse = ContextCompat.checkSelfPermission(
        context,
        Manifest.permission.ACCESS_COARSE_LOCATION
    ) == PackageManager.PERMISSION_GRANTED

    return when {
        fine -> AndroidLocationPermission.PRECISE_ALLOWED
        coarse -> AndroidLocationPermission.APPROXIMATE
        else -> AndroidLocationPermission.NONE
    }
}
```

Tên `PRECISE_ALLOWED` biểu thị **permission scope fine**, không khẳng định fix hiện tại có độ chính xác tốt. Nếu `NONE`, chỉ xin quyền khi người dùng **chủ động chọn tính năng**; không lặp dialog mỗi lần màn hình recompose/Activity resume. Nếu user từ chối, có fallback hoặc giải thích giới hạn nghiệp vụ.

### 5.4. Kotlin: Location Services on/off khác permission

```kotlin
import android.content.Context
import android.location.LocationManager
import android.os.Build

fun areSystemLocationServicesEnabled(context: Context): Boolean {
    val manager = context.getSystemService(
        Context.LOCATION_SERVICE
    ) as LocationManager

    return if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.P) {
        manager.isLocationEnabled
    } else {
        manager.isProviderEnabled(LocationManager.GPS_PROVIDER) ||
            manager.isProviderEnabled(LocationManager.NETWORK_PROVIDER)
    }
}
```

Với Android cũ, cách kiểm tra provider là **ước lượng trạng thái dịch vụ khả dụng**, không thay được `SettingsClient` hoặc kết quả request. Không mặc định có Play services trên mọi Android, và không gắn `serviceDisabled` chỉ vì `LocationAvailability=false`.

### 5.5. Khi dịch vụ bị tắt: không xin app permission vô hạn

```text
OS permission = GRANTED
LocationManager.isLocationEnabled = false

UI:
    "Dịch vụ vị trí trên thiết bị đang tắt."
    "Bạn có thể bật lại để lấy vị trí mới."
    [Xem cài đặt vị trí] [Chọn địa điểm thủ công]
```

**Không tự bật Location Services** bằng API ẩn hoặc thao tác thay người dùng. Trên Android, có thể dùng public Settings intent hoặc **SettingsClient resolution** khi phù hợp; việc user vào Settings rồi quay lại không có nghĩa họ đã bật dịch vụ. Re-query mới quyết định trạng thái UI.

### 5.6. Android SettingsClient: kiểm tra yêu cầu vị trí cụ thể

Với dự án dùng Google Play services location, `SettingsClient` cho phép xác minh các thiết lập hiện có hỗ trợ location request hay không, và đôi khi cung cấp **resolution do OS/Play services điều khiển** khi thiếu cài đặt cần thiết.

```kotlin
import android.content.Context
import com.google.android.gms.location.LocationRequest
import com.google.android.gms.location.LocationServices
import com.google.android.gms.location.LocationSettingsRequest
import com.google.android.gms.location.Priority
import com.google.android.gms.common.api.ResolvableApiException

fun checkSettingsForUserRequestedLocation(
    context: Context,
    onReady: () -> Unit,
    onResolutionNeeded: (ResolvableApiException) -> Unit,
    onUnavailable: (Exception) -> Unit
) {
    val request = LocationRequest.Builder(
        Priority.PRIORITY_HIGH_ACCURACY,
        10_000L
    ).build()
    val settings = LocationSettingsRequest.Builder()
        .addLocationRequest(request)
        .build()

    LocationServices.getSettingsClient(context)
        .checkLocationSettings(settings)
        .addOnSuccessListener { onReady() }
        .addOnFailureListener { error ->
            if (error is ResolvableApiException) {
                onResolutionNeeded(error)
            } else {
                onUnavailable(error)
            }
        }
}
```

**Quy trình dùng đúng:** màn hình đăng ký `ActivityResultContracts.StartIntentSenderForResult` trước lifecycle STARTED, chỉ mở resolution từ **user action**, truyền `error.resolution` qua `IntentSenderRequest` phù hợp, rồi re-query settings/permission khi quay lại. Result code `RESULT_OK` **không tự bảo đảm** location fix có accuracy tốt; user có thể không bật, OS/provider có thể vẫn thất bại.

**Phụ thuộc phiên bản:** Các lớp `LocationRequest.Builder`, `Priority`, `LocationSettingsRequest` ở ví dụ thuộc Google Play services Location đời mới; cần khóa version tương thích trong project. Với thiết bị không có Play services hoặc đang dùng native `LocationManager`, implement adapter khác; không yêu cầu người dùng cài Play services như một “quyền location” của OS.

## 6. Android: `lastLocation` không phải `currentLocation`

### 6.1. Một kết quả `lastLocation` có thể rất cũ

`FusedLocationProviderClient.getLastLocation()` thường trả kết quả cache nhanh khi có; nó có thể trả `null` hoặc một fix được đo lâu trước đó. API này hữu ích để **định vị bản đồ ban đầu có nhãn “lần cuối”**, nhưng **không phù hợp để mặc định xác nhận giao hàng hiện tại**.

```kotlin
import android.annotation.SuppressLint
import android.content.Context
import android.location.Location
import com.google.android.gms.location.LocationServices

@SuppressLint("MissingPermission")
fun getCachedLocationIfAlreadyPermitted(
    context: Context,
    onResult: (Location?) -> Unit,
    onFailure: (Exception) -> Unit
) {
    // Caller phải re-check quyền trước khi gọi hàm.
    LocationServices.getFusedLocationProviderClient(context)
        .lastLocation
        .addOnSuccessListener(onResult)
        .addOnFailureListener(onFailure)
}
```

Annotation `@SuppressLint` **không cấp quyền**. Nếu quyền đã thu hồi giữa check và call, API có thể fail; cần bắt `SecurityException` và refresh OS state ở tầng adapter. **Không lưu cache location như “quyền của lần trước”**; permission thay đổi độc lập với cache.

### 6.2. Muốn có vị trí mới, yêu cầu phù hợp và kiểm tra lại kết quả

Google Play services có `getCurrentLocation` và `CurrentLocationRequest`. Có thể đặt thời lượng chờ và tuổi tối đa của fix được chấp nhận, nhưng app vẫn phải **đánh giá timestamp/accuracy sau khi trả về**.

```kotlin
import android.annotation.SuppressLint
import android.content.Context
import android.location.Location
import com.google.android.gms.location.CurrentLocationRequest
import com.google.android.gms.location.LocationServices
import com.google.android.gms.location.Priority
import com.google.android.gms.tasks.CancellationTokenSource

@SuppressLint("MissingPermission")
fun requestOneLocationWhenPermitted(
    context: Context,
    onFix: (Location?) -> Unit,
    onFailure: (Exception) -> Unit
): CancellationTokenSource {
    // Caller đã kiểm tra permission, Settings, foreground
    // và người dùng thật sự yêu cầu lấy vị trí.
    val request = CurrentLocationRequest.Builder()
        .setPriority(Priority.PRIORITY_HIGH_ACCURACY)
        .setMaxUpdateAgeMillis(0L)   // Không chủ động cho phép cache.
        .setDurationMillis(10_000L) // Giới hạn thời gian đợi.
        .build()

    val cancellation = CancellationTokenSource()
    LocationServices.getFusedLocationProviderClient(context)
        .getCurrentLocation(request, cancellation.token)
        .addOnSuccessListener(onFix)
        .addOnFailureListener(onFailure)
    return cancellation
}
```

- `setMaxUpdateAgeMillis(0L)` biểu thị **không chấp nhận location cache có tuổi dương trong yêu cầu**, không chứng minh GNSS luôn trả điểm mới hoặc tốt; provider có thể trả `null`.
- `setDurationMillis(10_000L)` là giới hạn yêu cầu ở ví dụ, không bảo đảm callback sẽ đúng chính xác 10,0 giây ở mọi điều kiện.
- `CancellationTokenSource.cancel()` nên được gọi khi user hủy/đổi màn, nhưng **callback đã xếp lịch vẫn có thể đến**; cần check screen/session generation.
- Vẫn có thể xảy ra race quyền bị thu hồi giữa kiểm tra và request.
- Nếu chỉ cần gợi ý kho, có thể dùng `PRIORITY_BALANCED_POWER_ACCURACY` để giảm tiêu thụ; không dùng high accuracy trên mọi màn một cách mặc định.

### 6.3. Đánh giá tuổi bằng Android elapsed realtime

```kotlin
import android.location.Location
import android.os.SystemClock

sealed interface FixQuality {
    data class Acceptable(
        val ageMillis: Long,
        val accuracyMeters: Float
    ) : FixQuality
    data class Stale(val ageMillis: Long) : FixQuality
    data class TooInaccurate(
        val accuracyMeters: Float
    ) : FixQuality
    data object TimestampInvalid : FixQuality
    data object AccuracyUnknown : FixQuality
}

data class FixPolicy(
    val maxAgeMillis: Long,
    val maxHorizontalAccuracyMeters: Float
)

fun assessAndroidFix(
    fix: Location,
    policy: FixPolicy,
    nowElapsedNanos: Long = SystemClock.elapsedRealtimeNanos()
): FixQuality {
    require(policy.maxAgeMillis >= 0L)
    require(policy.maxHorizontalAccuracyMeters > 0f)

    val fixNanos = fix.elapsedRealtimeNanos
    if (fixNanos < 0L || fixNanos > nowElapsedNanos) {
        return FixQuality.TimestampInvalid
    }

    val ageMillis = (nowElapsedNanos - fixNanos) / 1_000_000L
    if (ageMillis > policy.maxAgeMillis) {
        return FixQuality.Stale(ageMillis)
    }

    if (!fix.hasAccuracy() || !fix.accuracy.isFinite() ||
        fix.accuracy < 0f
    ) {
        return FixQuality.AccuracyUnknown
    }

    return if (fix.accuracy > policy.maxHorizontalAccuracyMeters) {
        FixQuality.TooInaccurate(fix.accuracy)
    } else {
        FixQuality.Acceptable(ageMillis, fix.accuracy)
    }
}
```

Hàm dành cho **fix Android được nhận trong một lần boot**. Nếu dữ liệu được deserialize từ DB sau reboot, không đem `elapsedRealtimeNanos` cũ so với clock monotonic mới. Trong tình huống đó, render là **vị trí lưu lịch sử** và chỉ coi current khi có fix mới đủ điều kiện. Một vị trí vừa được nhận cũng có thể có `accuracy` kém; hàm kiểm hai trục độc lập.

### 6.4. Ví dụ sử dụng có policy theo nghiệp vụ

```kotlin
val verificationPolicy = FixPolicy(
    maxAgeMillis = 30_000L,
    maxHorizontalAccuracyMeters = 25f
)

// Trong callback, khi fix != null:
// when (val quality = assessAndroidFix(fix, verificationPolicy)) {
//     is FixQuality.Acceptable -> đề nghị user xác nhận vị trí
//     is FixQuality.Stale -> hiện "Vị trí lần cuối"
//     is FixQuality.TooInaccurate -> tiếp tục chờ hoặc fallback
//     FixQuality.AccuracyUnknown -> không xác minh
//     FixQuality.TimestampInvalid -> bỏ qua và chẩn đoán
// }
```

**Lưu ý:** một điểm có `accuracy <= 25 m` và `age <= 30 s` vẫn chưa tự chứng minh nhân viên đang đứng ở cổng kho. Đó chỉ là **ứng viên đo phù hợp** để thực hiện bước nghiệp vụ tiếp theo; thiết bị có thể bị giả vị trí, đo bị lệch và người dùng có thể không đồng ý gắn vị trí vào biên bản.

### 6.5. Continuous updates khi có tính năng thật sự cần

Đối với một màn bản đồ đang hiển thị vị trí di chuyển, có thể dùng `requestLocationUpdates()` với `LocationRequest`, `LocationCallback`, `LocationResult`. **Không dùng continuous updates để giải quyết mọi lần bấm “Lấy vị trí”**:

```kotlin
import android.os.Looper
import com.google.android.gms.location.LocationCallback
import com.google.android.gms.location.LocationRequest
import com.google.android.gms.location.LocationResult
import com.google.android.gms.location.Priority

val request = LocationRequest.Builder(
    Priority.PRIORITY_BALANCED_POWER_ACCURACY,
    5_000L
).setMinUpdateIntervalMillis(2_000L).build()

val callback = object : LocationCallback() {
    override fun onLocationResult(result: LocationResult) {
        result.locations.forEach { fix ->
            // Re-check timestamp + accuracy; không tin callback order.
        }
    }
}

// Caller kiểm tra permission/lifecycle trước khi đăng ký:
// fused.requestLocationUpdates(request, callback, Looper.getMainLooper())
// Caller stop khi rời màn:
// fused.removeLocationUpdates(callback)
```

Ví dụ chỉ minh họa cấu hình và callback; `fused` phải thuộc owner hợp lệ, observer phải remove đúng đối tượng, và mỗi fix được đánh giá theo timestamp/accuracy. Callback có thể mang nhiều fixes và không phải tất cả đều mới hoặc đáp ứng policy nghiệp vụ. Với hoạt động nền, quy tắc Android background location/foreground service riêng vẫn áp dụng.

### 6.6. Khi nào dùng LocationAvailability?

```text
LocationAvailability = false:
    provider được dự đoán khó tạo fix ở hiện tại

Nhưng:
    permission có thể vẫn granted
    Location Services có thể vẫn bật
    lastLocation có thể vẫn chứa cache
    một fix mới có thể đến sau đó
```

Đây là **tín hiệu telemetry/UX**, không thay thế chính kết quả `getCurrentLocation()` hoặc `LocationManager.isLocationEnabled`. Nếu API trả `null`, hiển thị “Chưa có vị trí mới” và cho user thử lại; không suy định rằng **toàn bộ vệ tinh GPS đã ngừng hoạt động**.

## 7. Android: trở lại từ Settings, hủy request và lifecycle

### 7.1. Mở trang cài đặt vị trí theo user action

```kotlin
import android.app.Activity
import android.content.ActivityNotFoundException
import android.content.Intent
import android.provider.Settings

fun openSystemLocationSettings(activity: Activity): Boolean =
    try {
        activity.startActivity(
            Intent(Settings.ACTION_LOCATION_SOURCE_SETTINGS)
        )
        true
    } catch (error: ActivityNotFoundException) {
        false
    } catch (error: SecurityException) {
        false
    }
```

`true` chỉ có nghĩa hệ thống **đã nhận intent mở Settings**, không chứng minh user đã bật dịch vụ. Một số giao diện OEM/phiên bản OS có thể thay màn cài đặt, chặn intent hoặc cung cấp luồng khác; không tự kích hoạt GPS bằng hidden APIs.

### 7.2. ActivityResult cho permission và Settings phải khác nhau

```text
User bấm "Lấy vị trí"
    |
    +-- OS permission NONE?
    |      -> Giải thích và xin quyền runtime phù hợp
    |
    +-- Location Services OFF?
    |      -> Giải thích và user tự mở Settings
    |
    +-- Đã đủ permission/services?
           -> Request current location với timeout

User quay từ Settings:
    -> onResume / lifecycle callback
    -> re-query permission và service
    -> update UI, KHÔNG tự mở permission prompt
```

Nếu user trước đó **đang chủ động chờ hoàn thành thao tác lấy vị trí**, sản phẩm có thể hiển thị **“Đã bật dịch vụ; bấm Thử lại”**, hoặc tiếp tục theo một intent còn hợp lệ được kiểm soát. Nhưng không tự thực hiện một nghiệp vụ nhạy cảm nếu user đã rời màn, đổi account hoặc không còn muốn lưu tọa độ.

### 7.3. Kết quả đến muộn phải có request owner

```text
08:01:00  Account A bấm "Gắn vị trí"
08:01:02  Request location vẫn chờ provider
08:01:03  User rời màn và login account B
08:01:05  Callback A trả fix
```

Kết quả A không được tự cập nhật phiếu B. Thực hiện bằng:

- `requestID`/generation độc nhất cho mỗi user intent.
- `accountScope`, `formLocalID`/screen owner gắn với request ban đầu.
- Khi user rời màn/đổi account, hủy token và **invalidate generation**.
- Callback chỉ đưa fix vào use case nếu owner/current generation vẫn trùng.
- Dữ liệu phải được **đánh giá lại freshness/accuracy tại thời điểm dùng**, không chỉ khi location callback đầu tiên đến.

Với Jetpack Compose, chỉ dùng `LaunchedEffect`/lifecycle thích hợp để **refresh state**, không đặt `requestLocation` trong một `Composable` body có thể recompose nhiều lần. Với Activity recreation, ViewModel có thể giữ ý định UI ngắn hạn nhưng **permission/Location Services lấy lại từ OS**, không phục hồi một biến `granted=true` để bỏ qua kiểm tra.

### 7.4. Đừng đánh đổi pin để lấy một điểm không cần thiết

- Khi chỉ cần **gợi ý kho gần nhất**, cân nhắc balanced accuracy/coarse và refresh khi user thật sự xem màn.
- Khi user nhấn **Xác minh giao nhận**, có thể dùng một one-shot high-accuracy request với deadline, **không mở GPS liên tục cho mọi người**.
- Nếu quá thời gian mà accuracy vẫn kém, cho retry có ngữ cảnh hoặc manual verification; không ép đợi vô hạn.
- Dừng `requestLocationUpdates` khi không còn owner, tôn trọng while-in-use/background restrictions.
- Đừng dùng background location permission để “chữa” dữ liệu stale trong một chức năng vốn chỉ cần foreground.

## 8. iOS: Core Location permission, dịch vụ và scope chính xác

Core Location quản lý **`CLLocationManager`**, một số **authorization statuses**, **accuracy authorization** và location fixes. Trên iOS, **dịch vụ vị trí toàn hệ thống** có thể tắt trong khi quyền của ứng dụng trước đó được cấp.

### 8.1. Ba trục kiểm tra riêng

| Trục | Core Location API | Ý nghĩa |
|---|---|---|
| Global service | `CLLocationManager.locationServicesEnabled()` | Dịch vụ vị trí cấp thiết bị đang được bật? |
| App authorization | `manager.authorizationStatus` | `.notDetermined`, `.denied`, `.restricted`, `.authorizedWhenInUse`, `.authorizedAlways` |
| Accuracy authorization | `manager.accuracyAuthorization` | `.reducedAccuracy` hoặc `.fullAccuracy` |

**Không gộp `.authorizedWhenInUse` với `.fullAccuracy`**. Một app có thể được cấp When In Use nhưng chỉ nhận reduced accuracy. Ngay cả full accuracy cũng không đảm bảo điểm GPS đo được luôn tốt.

### 8.2. Info.plist và thời điểm xin quyền

```xml
<key>NSLocationWhenInUseUsageDescription</key>
<string>Gắn vị trí giao nhận vào biên bản khi bạn xác nhận.</string>
```

Đây là **usage description minh họa**. Nếu sản phẩm thật sự cần background/Always hoặc temporary full accuracy, iOS có requirements và purpose keys riêng; không khai báo thêm chỉ để tránh lời giải thích. **Thiếu usage description cần thiết có thể làm request không được thực hiện đúng hoặc ứng dụng bị hệ thống kết thúc**, tùy API.

### 8.3. Phân biệt denied với global Location Services disabled

```text
App authorization = authorizedWhenInUse
accuracyAuthorization = reducedAccuracy
locationServicesEnabled = false

UI:
    "Dịch vụ vị trí trên thiết bị đang tắt."
    [Xem hướng dẫn bật dịch vụ] [Chọn kho thủ công]
```

Mở `UIApplication.openSettingsURLString` là **mở trang Settings của ứng dụng**, không bảo đảm đưa tới công tắc Location Services toàn thiết bị hoặc tự kích hoạt nó. Nếu người dùng chỉ cấp quyền cho app nhưng global service vẫn off, re-check service trước khi thử lấy fix.

### 8.4. Swift: hàm đánh giá freshness và accuracy của CLLocation

```swift
import Foundation
import CoreLocation

enum IOSFixQuality {
    case acceptable(ageSeconds: TimeInterval, accuracyMeters: Double)
    case stale(ageSeconds: TimeInterval)
    case tooInaccurate(accuracyMeters: Double)
    case invalidTimestamp
    case invalidCoordinateOrAccuracy
}

func assessIOSFix(
    _ location: CLLocation,
    now: Date = Date(),
    maxAgeSeconds: TimeInterval,
    maxAccuracyMeters: Double
) -> IOSFixQuality {
    precondition(maxAgeSeconds >= 0)
    precondition(maxAccuracyMeters > 0)

    guard CLLocationCoordinate2DIsValid(location.coordinate)
    else { return .invalidCoordinateOrAccuracy }

    let age = now.timeIntervalSince(location.timestamp)
    // Dữ liệu tương lai rõ rệt hoặc thời gian không hữu hạn
    // không được coi là vị trí vừa cập nhật.
    guard age.isFinite, age >= -2 else {
        return .invalidTimestamp
    }
    if age > maxAgeSeconds {
        return .stale(ageSeconds: age)
    }

    let accuracy = location.horizontalAccuracy
    guard accuracy.isFinite, accuracy >= 0 else {
        return .invalidCoordinateOrAccuracy
    }
    if accuracy > maxAccuracyMeters {
        return .tooInaccurate(accuracyMeters: accuracy)
    }
    return .acceptable(
        ageSeconds: max(0, age),
        accuracyMeters: accuracy
    )
}
```

**Vì sao cho phép sai lệch `-2 s`?** Chỉ là **dung sai ví dụ** khi hai thời điểm được so trên đồng hồ wall-time trong một phiên; khác biệt tương lai rõ rệt vẫn bị từ chối. Nếu nghiệp vụ không chấp nhận bất kỳ timestamp tương lai nào, dùng ngưỡng `0` và xử lý clock skew theo chính sách. Không coi `age=max(0,negative)` là an toàn nếu clock đã bị chỉnh lệch hàng phút.

### 8.5. Swift: quản lý one-shot location request theo owner

Ví dụ khung Core Location dưới đây tập trung vào **nhận kết quả có kiểm tra chất lượng**. Tầng UI có trách nhiệm chỉ gọi `requestAfterUserAction()` khi app đã có quyền phù hợp và location services bật, thay vì liên tục xin trong `onAppear`.

```swift
import Foundation
import CoreLocation

enum OneShotLocationOutcome {
    case acceptable(CLLocation)
    case stale
    case tooInaccurate
    case noFix
    case permissionMissing
    case serviceOff
    case failed(Error)
}

final class DeliveryLocationRequester:
    NSObject, CLLocationManagerDelegate {

    private let manager = CLLocationManager()
    private var requestID: UUID?
    var onOutcome: ((UUID, OneShotLocationOutcome) -> Void)?

    override init() {
        super.init()
        manager.delegate = self
        manager.desiredAccuracy = kCLLocationAccuracyBest
    }

    func requestAfterUserAction() -> UUID {
        let id = UUID()
        requestID = id

        guard CLLocationManager.locationServicesEnabled()
        else {
            onOutcome?(id, .serviceOff)
            return id
        }

        switch manager.authorizationStatus {
        case .authorizedWhenInUse, .authorizedAlways:
            manager.requestLocation()
        case .notDetermined, .denied, .restricted:
            onOutcome?(id, .permissionMissing)
        @unknown default:
            onOutcome?(id, .permissionMissing)
        }
        return id
    }

    func cancel() {
        requestID = nil
        manager.stopUpdatingLocation()
    }

    func locationManager(
        _ manager: CLLocationManager,
        didUpdateLocations locations: [CLLocation]
    ) {
        guard let id = requestID else { return }
        // Không mặc định phần tử cuối đã thỏa freshness.
        guard let fix = locations.last else {
            onOutcome?(id, .noFix)
            requestID = nil
            return
        }
        let quality = assessIOSFix(
            fix,
            maxAgeSeconds: 30,
            maxAccuracyMeters: 25
        )
        switch quality {
        case .acceptable:
            onOutcome?(id, .acceptable(fix))
        case .stale:
            onOutcome?(id, .stale)
        case .tooInaccurate, .invalidCoordinateOrAccuracy:
            onOutcome?(id, .tooInaccurate)
        case .invalidTimestamp:
            onOutcome?(id, .stale)
        }
        requestID = nil
    }

    func locationManager(
        _ manager: CLLocationManager,
        didFailWithError error: Error
    ) {
        guard let id = requestID else { return }
        requestID = nil
        onOutcome?(id, .failed(error))
    }
}
```

**Giới hạn của ví dụ:**

- `requestLocation()` là one-shot theo Core Location; OS có thể báo error hoặc trả fix không đạt yêu cầu. Không nên tự bật cập nhật liên tục vô hạn chỉ vì fix đầu không đủ chính xác.
- Tầng controller **cần timeout/cancellation riêng**, phân biệt user cancel với locationUnknown, và kiểm tra requestID/account/screen generation khi callback đến; đoạn mã thể hiện mốc chính chứ chưa hoàn thiện timeout.
- `locationServicesEnabled()` có thể là một kiểm tra đồng bộ tốn thời gian trên một số phiên bản iOS: trong giao diện thực, cân nhắc đánh giá ở queue thích hợp và **đưa kết quả về main trước khi thay UI**, quản lý generation để tránh race.
- `locationManagerDidChangeAuthorization` là nơi quan sát authorization change; kết hợp scene active để refresh global service/accuracy, **không tự gọi request permission hoặc requestLocation mỗi lần**.
- Callback `onOutcome` phải được phát vào queue/actor do UI owner quy định; không giả luôn ở main nếu khởi tạo manager trên queue khác.
- Nếu user chỉ cho `.reducedAccuracy`, request `kCLLocationAccuracyBest` **không được phép suy sẽ có chính xác cao**. Giải thích nâng cấp độ chính xác theo API/purpose khi hợp lệ hoặc cho fallback.

### 8.6. SwiftUI scenePhase: refresh mà không tự request

```swift
import SwiftUI
import CoreLocation

struct LocationPermissionStatusView: View {
    @Environment(\.scenePhase) private var scenePhase
    @State private var statusText = "Chưa kiểm tra dịch vụ vị trí."

    var body: some View {
        VStack {
            Text(statusText)
            Button("Kiểm tra lại") {
                refreshStatus()
            }
            Button("Lấy vị trí") {
                // Dẫn tới user-initiated permission/location use case.
            }
        }
        .onAppear {
            refreshStatus()
        }
        .onChange(of: scenePhase) { _, phase in
            if phase == .active {
                refreshStatus() // KHÔNG tự xin quyền.
            }
        }
    }

    private func refreshStatus() {
        // Ví dụ chỉ hiện status; trong app thật đọc async
        // và bảo đảm state change trên MainActor.
        let enabled = CLLocationManager.locationServicesEnabled()
        statusText = enabled
            ? "Dịch vụ vị trí đang bật; cần kiểm tra quyền và fix."
            : "Dịch vụ vị trí trên thiết bị đang tắt."
    }
}
```

Ví dụ dùng overload `.onChange(of:initial:_:)` của **iOS 17+**. Với deployment target cũ, dùng overload tương thích. Một UI hoàn chỉnh cũng hiển thị authorization/accuracy của **manager đang được sở hữu**; trạng thái `enabled` ở đây chỉ trả lời một câu hỏi, không đủ để xác nhận quyền hoặc fix.

### 8.7. iOS errors: phân biệt `locationUnknown`, `denied` và Settings off

Khi nhận `CLError`:

- `.locationUnknown`: hệ thống hiện chưa xác định được vị trí, có thể thử lại theo thời hạn và UI. **Không tự suy app permission bị từ chối**.
- `.denied`: cần kiểm tra app authorization/global service và báo nguyên nhân đúng; không nài permission dialog vô hạn.
- Các lỗi khác có thể do network/context/OS/hardware; hãy map thành **typed capability error** thay vì hiển thị nguyên stack trace.
- User hủy màn/location attempt không đồng nghĩa OS báo `.denied`; tạo `CancelledByUser` riêng cho UI.

Với `startUpdatingLocation()`, nếu cần liên tục, luôn gọi `stopUpdatingLocation()` khi không còn nhu cầu hợp lệ; nếu chỉ cần một vị trí tại bước giao nhận, `requestLocation()` thường phù hợp hơn.

## 9. Máy trạng thái kết hợp: service, permission, fix và user intent

Một `hasLocation: Boolean` làm mất thông tin quan trọng. Tầng domain nên có **quality result** độc lập với **provider availability** và **source of truth** của backend.

```mermaid
stateDiagram-v2
    [*] --> Idle
    Idle --> Checking: User taps location
    Checking --> PermissionMissing: OS access denied
    Checking --> ServiceDisabled: Global service off
    Checking --> RequestingFix: Permission + service ready
    RequestingFix --> NoFix: Timeout / no result
    RequestingFix --> Stale: Cached fix too old
    RequestingFix --> TooInaccurate: New fix, large error
    RequestingFix --> Candidate: Fresh + acceptable accuracy
    NoFix --> RequestingFix: User retries
    Stale --> RequestingFix: User requests fresh
    TooInaccurate --> RequestingFix: User retries
    Candidate --> Confirming: Business checks pass
    Confirming --> SavedLocally: User confirms and DB commit
    SavedLocally --> PendingSync: Outbox queued
    PendingSync --> Synced: Server ACK
    ServiceDisabled --> Checking: Return from Settings, re-check
    PermissionMissing --> Checking: User changes permission, re-check
```

Đây là sơ đồ **luồng ứng dụng**, không phải trạng thái mà SDK tự phát tất cả. Đặc biệt `Candidate` không có nghĩa đã xác thực chống giả. Nếu nghiệp vụ không thể chấp nhận đo yếu, user vẫn có thể lưu form không gắn vị trí theo policy hoặc yêu cầu xác minh thủ công; **không tạo tọa độ chính xác giả**.

### 9.1. Tách domain result cho UI và telemetry

```text
LocationAttemptResult
    PermissionMissing
    ScopeInsufficient
    ServiceDisabled
    WaitingForFix
    TimeoutNoFix
    StaleFix(age)
    AccuracyInsufficient(meters)
    InvalidTimestamp
    Cancelled
    FreshCandidate(location, age, accuracy)
```

Các kết quả không tự chứa raw location trong **analytics logs**. UI có thể giữ đối tượng location trong bộ nhớ theo session, nhưng khi lưu/gửi phải áp dụng consent, account scope, retention và purpose limitation.

### 9.2. Hai mục đích khác nhau cần hai policy khác nhau

- **Map exploration:** Một vị trí lần cuối có thể hữu ích để mở bản đồ ở vùng người dùng từng đứng. App được phép hiển thị marker **“Lần cuối 12 phút trước”** và accuracy circle nếu policy cho phép.
- **Proof of presence:** Vị trí cũ **không được dùng** để xác nhận “đang có mặt”. Kể cả một fix mới, khá chính xác cũng không phải chứng cứ mật mã. Hãy kiểm tra policy và anti-spoof/protocol phù hợp.

Đừng dùng lại `LocationPolicy(maxAge=10min)` dành cho UI map vào `GeofenceArrivalUseCase` vốn cần tuổi dữ liệu ngắn.

## 10. Thiết kế bản đồ không đánh đồng tâm camera với tọa độ hiện tại

Trong một bản đồ, có ít nhất ba khái niệm dễ bị nhầm:

1. **Vị trí người dùng được đo**: đối tượng location có latitude/longitude, timestamp, accuracy.
2. **Tâm vùng bản đồ đang hiển thị**: camera/viewport do user di chuyển để xem các địa điểm khác.
3. **Điểm nghiệp vụ được chọn**: địa chỉ giao hàng, kho, chốt kiểm tra hoặc marker nhân viên đặt thủ công.

**Tâm bản đồ không tự là vị trí thiết bị.** Khi user kéo bản đồ qua một thành phố khác, đừng gửi `map.camera.center` vào trường `deviceLocation`. Nếu user dùng nút **“Chọn điểm trên bản đồ”**, đó phải được lưu với nguồn `USER_SELECTED`, không trá hình thành `GPS_VERIFIED`.

### 10.1. Quy tắc hiển thị marker theo chất lượng

| Chất lượng dữ liệu | Cách hiển thị | Điều phải tránh |
|---|---|---|
| Fresh + accuracy đạt policy UI | Marker vị trí đang cập nhật + accuracy circle khi hữu ích | Tuyên bố 100% chính xác |
| Fresh nhưng accuracy kém | Vòng sai số lớn/nhãn “Vị trí gần đúng” | Chấm nhỏ “đúng vị trí” không có giải thích |
| Stale | Marker khác kiểu và nhãn **“Vị trí lần cuối — 8 phút trước”** | Dùng kiểu marker live/chuyển theo animation |
| No fix | Bản đồ vẫn hiển thị, chưa có marker current; có thể hiện cache với nhãn | Đặt marker tại tâm bản đồ và bảo “bạn đang ở đây” |
| Permission denied | Hiện bản đồ/kho công khai theo quyền app, fallback chọn kho | Dùng cache nhạy cảm không còn được phép khai thác |
| Services off | Thông báo rõ và nút hướng dẫn Settings | Xin permission runtime liên tục |
| User chọn điểm thủ công | Pin “Địa điểm do bạn chọn” | Gửi tới backend như fix GPS hiện tại |

**Không phải mọi SDK Map cho ứng dụng toàn quyền tùy chỉnh chấm vị trí mặc định.** Nếu cần dán nhãn stale và đổi kiểu marker, có thể phải **tắt lớp “my location” do SDK tự điều khiển** và dùng một marker do app quản lý, sau khi kiểm tra permission và chính sách nền tảng. Đừng can thiệp vào UI hệ thống để che chỉ báo riêng tư.

### 10.2. Mẫu UI khi có cached fix

```text
┌────────────────────────────────────────────────────┐
│ Bản đồ các kho                                    │
│                                                    │
│ [Điểm kho A]                 [Điểm kho B]           │
│                     ◌                              │
│              Vị trí lần cuối                      │
│              08:01 — 8 phút trước                 │
│              Sai số ước lượng: khoảng 35 m         │
│                                                    │
│ Không đủ để xác minh đã tới địa điểm.             │
│                                                    │
│ [Cập nhật vị trí]    [Chọn kho thủ công]           │
└────────────────────────────────────────────────────┘
```

**“Sai số ước lượng 35 m”** mô tả estimate của OS, không cam kết người dùng nằm chắc chắn trong vòng 35 m. Khi tín hiệu trở lại, nếu fix mới đạt điều kiện, UI mới chuyển sang “Vừa cập nhật”.

### 10.3. Mẫu UI khi Location Services bị tắt

```text
┌────────────────────────────────────────────────────┐
│ Không lấy được vị trí mới                         │
│                                                    │
│ Dịch vụ vị trí của thiết bị hiện đang tắt.         │
│ Bạn có thể bật lại hoặc chọn kho bằng tay.         │
│                                                    │
│ [Xem cài đặt vị trí]    [Chọn kho từ danh sách]    │
│                                                    │
│ Vị trí cũ (nếu còn được hiển thị) không được       │
│ dùng để xác minh giao nhận hiện tại.              │
└────────────────────────────────────────────────────┘
```

Không dùng chính xác cùng thông báo cho **permission denied**, **location services off** và **provider no fix**. Người dùng bật đúng công tắc vẫn có thể chưa nhận được location ngay.

### 10.4. Mất tín hiệu không cần xóa cả bản đồ

Ứng dụng vẫn có thể hiển thị:

- **Kho, đường và pin** đã tải hoặc dữ liệu tile cache theo license/SDK.
- **Địa điểm được người dùng chọn bằng tay**.
- **Vị trí lần cuối** nếu retention và privacy policy cho phép, dán nhãn thời gian rõ.
- Các thao tác không cần current location, như xem phiếu hoặc tìm kho theo tên.

Nhưng **map tiles được cache để xem offline** không chứng minh location fix hiện tại đã có; GNSS có thể hoạt động khi Internet mất và ngược lại.

### 10.5. Tự động đưa camera về vị trí: cần tôn trọng user intent

Khi user đang kéo bản đồ để xem một kho khác, một callback location mới không nên **giật camera về chấm xanh** bất ngờ. Hãy tách:

```text
Location stream:
    cập nhật marker/accuracy/time theo policy

Map camera:
    chỉ follow khi user chọn "Theo vị trí"
    user kéo bản đồ -> tắt follow mode
```

Khi location mất, follow mode có thể chuyển **Paused/LastKnown** và đề nghị **“Cập nhật lại”**, không âm thầm di chuyển camera theo tọa độ nội suy không được đánh dấu.

### 10.6. Hỗ trợ accessibility

- Marker stale cần nhãn **“Vị trí lần cuối, đo lúc 08:01, không phải vị trí hiện tại”**, không chỉ màu xám.
- VoiceOver/TalkBack có thể đọc thời điểm theo locale; tránh thông báo mỗi giây vì age label thay đổi.
- Nút **Cập nhật vị trí** và **Chọn kho thủ công** phải đạt kích thước chạm và font scaling phù hợp.
- Không chỉ dùng accuracy circle; người dùng khó phân biệt màu vẫn cần số/diễn giải bằng chữ.
- Nếu bản đồ không thể tải do mạng, các lựa chọn nhập địa chỉ/tên kho không được bị giấu.
- Không tự đọc tọa độ nhạy cảm lên loa nếu user đang ở chế độ privacy hoặc màn khóa có ràng buộc.

## 11. Accuracy và geofence: kết quả gần ranh giới phải là “chưa chắc chắn”

Với chức năng xác minh giao nhận trong vòng bán kính **R = 100 m** từ cổng kho, hãy xem:

- `d`: khoảng cách tính từ tọa độ fix đến tâm cổng kho.
- `a`: ước lượng sai số ngang mà OS trả, đơn vị mét.
- `R`: bán kính vùng do nghiệp vụ định nghĩa.

### 11.1. Tư duy “vòng sai số” minh họa

```text
Nếu d + a <= R:
    Vòng sai số ƯỚC LƯỢNG nằm trong bán kính.
    Có thể là ứng viên "ở trong" theo tiêu chí đo.

Nếu d - a > R:
    Vòng sai số ƯỚC LƯỢNG nằm ngoài vùng.
    Có thể là ứng viên "ở ngoài" theo tiêu chí đo.

Ngược lại:
    Hai vùng cắt nhau -> CHƯA CHẮC CHẮN.
```

**Cảnh báo quan trọng:** Vì `a` là estimate thống kê/hệ thống, **không phải biên sai số cứng**, các nhánh “ở trong/ở ngoài” ở đây chỉ là **phân loại hình học theo estimate**, **không chứng minh vật lý**. Với giao dịch nhạy cảm, cần chính sách độ tin cậy, anti-spoofing và xác minh bổ sung. Đừng phát biểu “chắc chắn ở trong” chỉ từ `d+a <= R`.

### 11.2. Ba phép tính

| Fix | d (m) | a (m) | R (m) | Phân loại theo vòng ước lượng |
|---|---:|---:|---:|---|
| P1 | 40 | 20 | 100 | `40+20=60 <=100`: nằm trong theo mô hình |
| P2 | 82 | 25 | 100 | `82+25=107>100` và `82-25=57<=100`: chưa chắc |
| P3 | 140 | 25 | 100 | `140-25=115>100`: nằm ngoài theo mô hình |

Nếu P1 được đo **15 phút trước**, nó vẫn là **stale** cho một chính sách yêu cầu `age <=30 s`. Không lấy phép tính hình học để bỏ qua kiểm tra tuổi fix.

### 11.3. Tính khoảng cách đúng đơn vị

Android có `Location.distanceBetween` hoặc `distanceTo`; iOS có `CLLocation.distance(from:)`. Các API trả khoảng cách theo **mét**. Không tính trực tiếp:

```text
distanceMeters = sqrt((lat1-lat2)^2 + (lon1-lon2)^2)
```

vì `latitude`/`longitude` là **độ**, không phải mét, và thang đo longitude phụ thuộc vĩ độ. Với những tình huống địa lý/sai số lớn, cần xét hệ tọa độ, geodesic và đặc tính độ chính xác của provider.

### 11.4. Geofence event cũng có thể đến muộn

API geofencing (Android/iOS) có thể báo **enter/exit** chậm do năng lượng, vùng, quyền/background constraints và hệ thống. Đừng suy sự kiện “entered” vừa callback nghĩa người dùng **vừa đi qua ranh giới đúng giây đó**. Phải ghi và diễn giải timestamp/source, kiểm tra phạm vi quyền và không xem geofence một mình là bằng chứng chống giả.

Nếu ứng dụng cần xác minh vị trí trong **một thời điểm giao dịch**, hãy dùng một flow có user intent, policy freshness/accuracy, server/business checks và hướng xử lý khi chưa đủ điều kiện, thay vì tin một notification geofence đến muộn.

### 11.5. Accuracy không chữa được giả mạo tọa độ

Thiết bị có thể phát ra mock/simulated location trong những hoàn cảnh nhất định, và attacker có thể can thiệp sâu hơn một ứng dụng thông thường. Android cung cấp thông tin mock theo phiên bản API; iOS cũng có các thông tin nguồn bổ sung trên phiên bản hỗ trợ. **Một cờ mock=false không chứng minh vị trí không bị giả**, và `horizontalAccuracy` nhỏ không chứng minh sự hiện diện. Với yêu cầu quan trọng, cần threat model thực tế và xác minh nhiều lớp.

## 12. Offline-first: không “làm mới” tọa độ chỉ vì upload sau

### 12.1. Một lần đo có ít nhất ba thời điểm

```text
observedAt: location được OS xác định
acceptedAt: user xác nhận gắn vào phiếu
uploadedAt: backend nhận media/location từ outbox
```

Khi không có mạng, `uploadedAt` có thể đến sau `observedAt` hàng giờ. **Không thay `observedAt` thành giờ upload** để trông như vị trí hiện tại. Phân biệt cả **serverReceivedAt** và **serverVerifiedAt**, nếu backend thực hiện kiểm tra riêng.

### 12.2. Model lưu vị trí theo nguồn

```text
LocationEvidence:
    evidenceID
    formLocalID
    accountScope
    source:
        FUSED_LOCATION | CORE_LOCATION | USER_SELECTED
    latitude? longitude?
    horizontalAccuracyMeters?
    observedAtUtc?          (timestamp của phép đo nếu đo bằng OS)
    acceptedAtUtc           (user xác nhận)
    permissionAccuracyScope: APPROXIMATE | PRECISE | UNKNOWN
    ageAtAcceptanceMillis?
    validationPolicyVersion
    verificationState: DRAFT | LOCAL_CANDIDATE |
                       NEEDS_SERVER | CONFIRMED | REJECTED
    userConfirmed: boolean

OutboxOperation:
    operationID
    accountScope
    formLocalID
    action = SUBMIT_FORM
    stablePayloadVersion
    retryState
```

**Vị trí người dùng chọn thủ công** có thể không có `observedAtUtc` của sensor và không nên dùng `horizontalAccuracy=0` để giả như đó là fix chính xác. Một camera map pin cũng không tự là tọa độ do Core Location đo. Dữ liệu đã được user chấp nhận phải có provenance.

### 12.3. Lưu local atomically ở mức nghiệp vụ

```mermaid
sequenceDiagram
    actor U as Nhân viên
    participant LOC as Location adapter
    participant VM as Form use case
    participant DB as Local DB
    participant SYNC as Outbox worker
    participant API as Backend
    U->>LOC: Bấm lấy vị trí
    LOC-->>VM: Fix + timestamp + accuracy
    VM->>VM: Kiểm age/scope/accuracy/policy
    VM-->>U: Đề nghị xác nhận vị trí
    U->>VM: Xác nhận gắn vào phiếu
    VM->>DB: Transaction form + evidence + outbox
    DB-->>U: Đã lưu trên thiết bị, chờ đồng bộ
    SYNC->>DB: Read operation cho đúng account
    SYNC->>API: Submit stable payload + operationID
    API-->>SYNC: ACK / conflict / forbidden / retryable
    SYNC->>DB: Update sync status
```

**Một vị trí stale không được tự trở thành fresh** chỉ vì phiếu đã lưu thành công. Local commit chỉ chứng minh người dùng đã lưu một snapshot và metadata, không xác thực location đang đúng lúc server nhận.

### 12.4. Ví dụ độ trễ mạng và thời điểm đo

```text
09:00:02  OS đo tọa độ, accuracy=18 m
09:00:08  User xác nhận, form+outbox commit
09:15:00  Mạng trở lại, worker upload
```

Server nhận lúc 09:15 **không được mặc định coi tọa độ là “vị trí 09:15”**. Nếu policy đòi fix trong 30 giây **tại thời điểm người dùng xác nhận**, tuổi ở 09:00:08 là **6 giây**, có thể đạt freshness; nếu nghiệp vụ đòi **vị trí thời gian thực ở thời điểm server xử lý**, offline upload 15 phút sau **không đáp ứng**. Hai chính sách này phải được thống nhất trước khi triển khai, tránh lập trình tự diễn giải.

### 12.5. Khi đồng hồ máy bị chỉnh trong lúc offline

Android có thể dùng monotonic age cho các fixes **trong cùng boot/session**; iOS dựa vào `CLLocation.timestamp` và các kiểm tra phù hợp. Sau khi lưu/outbox qua restart:

- `observedAtUtc` có thể chịu ảnh hưởng clock skew.
- Dữ liệu không trở thành “hiện tại” vì vừa được đọc từ DB.
- Backend không tự tin timestamp client là bằng chứng chống gian lận.
- Với nghiệp vụ nhạy cảm, có thể yêu cầu server-issued challenge, verified time hoặc giải pháp nghiệp vụ khác; nếu offline không thể đáp ứng, phải đánh dấu **“chờ xác minh”**, không tuyên bố đã xác nhận.

### 12.6. Khi không có mạng, vẫn cần một UX hữu ích

Nếu GPS/location service còn hoạt động và fix có chất lượng đủ cho **gợi ý kho**, app có thể dùng bản đồ/cache local. Nếu provider không có fix:

- Cho nhập tên kho/chọn từ danh sách được cache hợp lệ.
- Cho dùng **last-known** chỉ để tham khảo với nhãn rõ.
- Cho lập nháp nếu nghiệp vụ không bắt buộc location hiện thời.
- Nếu yêu cầu chứng minh có mặt là bắt buộc, **không tạo bằng chứng GPS giả**; chuyển sang **NeedsVerification/ManualReview**.

Đừng đồng nhất `Offline` với `GPSDisabled`, `PermissionDenied` hay `NoFix`.

## 13. Quyền riêng tư và tính toàn vẹn của dữ liệu vị trí

Vị trí, đặc biệt vị trí chính xác và lịch sử di chuyển, có thể là thông tin nhạy cảm. Được OS cấp quyền không đồng nghĩa ứng dụng được **theo dõi liên tục, lưu mọi fix hay chia sẻ với bất kỳ account nào**.

### 13.1. Tối thiểu hóa theo mục đích

| Tính năng | Dữ liệu tối thiểu thường cần | Tránh |
|---|---|---|
| Tìm kho gần nhất | Có thể chỉ cần approximate/coarse, một lần đo có tuổi giới hạn | Bắt precise và chạy location stream mãi |
| Gắn vị trí biên bản | Fix ở thời điểm user xác nhận, age/accuracy/source khi cần | Lưu toàn bộ history của nhân viên |
| Địa chỉ giao hàng | Địa điểm được user chọn hoặc mã kho | Gửi GPS tự động khi user chỉ nhập địa chỉ |
| Điều hướng đến kho | Cập nhật vị trí trong phiên điều hướng được user bắt đầu | Tiếp tục theo dõi nền sau khi thoát |
| Báo cáo lỗi location | Nhóm lỗi, OS version, thời gian chờ thống kê | Log tọa độ chính xác, raw user ID |

Nếu chỉ cần khu vực rộng để xếp hàng, giảm precision bằng cách **chỉ xin approximate** hoặc xử lý/lưu dữ liệu ít chi tiết hơn. Nhưng làm tròn tọa độ không tự biến dữ liệu thành vô danh; nếu kết hợp thời gian/tài khoản, người dùng vẫn có thể bị nhận dạng. Chính sách retention/consent và bảo mật vẫn áp dụng.

### 13.2. Thu hồi permission không đồng nghĩa xóa bản ghi cũ

Hai câu hỏi độc lập:

1. **OS permission hiện tại**: app có được lấy fix mới từ hệ điều hành không?
2. **Retention/deletion của dữ liệu đã thu thập**: bản vị trí cũ có được giữ, hiển thị và gửi không?

App phải ngừng thu thập mới khi quyền không còn, còn dữ liệu cũ được xử lý theo purpose, retention và yêu cầu xóa/hạn chế tương ứng. **Không dùng việc thu hồi permission làm lý do giữ dữ liệu cũ mãi**, cũng không tự xóa mọi phiếu đã commit làm mất dữ liệu nghiệp vụ mà chưa xét chính sách.

Nếu user yêu cầu xóa lịch sử vị trí, workflow có thể phải xử lý database, cache, outbox, server, backup và audit retention. Xóa chấm xanh trên bản đồ **không tự xóa dữ liệu khỏi backend**.

### 13.3. Cô lập giữa các tài khoản

Ứng dụng có thể được OS cấp location permission trên thiết bị, nhưng **quyền này thường là quyền của app**, không tự tách theo account backend. Vì vậy:

- Local last-known marker và history A không tự hiển thị cho tài khoản B.
- Outbox A không được gửi bằng token B.
- Callback location A đến khi B đã login không được đính vào form B.
- Cache của B không được kết hợp với dữ liệu tọa độ A chỉ vì cùng thiết bị.
- Backend vẫn kiểm tra tenant/account/resource và policy location do nghiệp vụ yêu cầu.

Một form được lưu khi người dùng không có mạng phải giữ **accountScope** cả ở tệp/DB metadata và operation gửi sau.

### 13.4. Không log raw location vô cớ

Telemetry gợi ý:

```text
locationAttempt:
    platform = Android
    state = TOO_INACCURATE
    age_bucket = "0-30s"
    accuracy_bucket = "100-500m"
    permission_scope = approximate
    duration_bucket = "5-10s"
```

Tránh log `latitude`, `longitude`, timestamp chi tiết gắn account, địa chỉ nhà, raw token, permission prompt text và đường dẫn dữ liệu người dùng nếu không cần. Mức chính xác bucket và retention analytics cũng phải xét privacy policy; dùng bucket không tự bảo đảm dữ liệu không thể nhận dạng.

### 13.5. Định vị nền không phải bản vá cho mất tín hiệu

Ứng dụng ghi biên bản tại địa điểm có thể chỉ cần When In Use/foreground. Không xin quyền Always/background với lập luận “để location cập nhật liên tục nên không stale” khi không có chức năng thật.

- **Android:** background location, foreground service, while-in-use permissions, notification và battery restrictions phụ thuộc API level/target SDK.
- **iOS:** Always authorization, location background mode và các chính sách OS có giới hạn riêng; không giả rằng `startUpdatingLocation()` sẽ chạy mãi sau khi scene biến mất.
- **WorkManager/BGTaskScheduler:** phù hợp cho một số tác vụ đồng bộ/hậu xử lý, **không** làm nguồn cấp quyền lấy GPS trong background.

Nếu sản phẩm bắt buộc theo dõi nền, xác định mục đích, sự đồng ý, thời gian hoạt động, khả năng stop, chính sách cửa hàng ứng dụng và test thực tế trước. Không thiết kế background tracking ngoài ý định người dùng.

## 14. Race condition: fix đến muộn, đồng hồ đổi và trạng thái OS đổi

### 14.1. Những cuộc đua có thể gặp

| Race | Rủi ro | Biện pháp |
|---|---|---|
| User hủy request nhưng callback đã xếp lịch | Điểm bị gắn ngoài ý muốn | Token cancel + generation/owner check |
| User đổi account trong lúc lấy vị trí | Tọa độ A được dùng cho form B | AccountScope + formLocalID validation |
| Permission bị thu hồi sau khi check | SecurityException/callback lỗi | Bắt lỗi và re-query OS |
| Location Services tắt trong lúc provider chờ | Request không có fix, timeout | Refresh service, UI off/no-fix đúng nguyên nhân |
| Cached fix callback đến sau fix mới | Marker “nhảy lùi thời gian” | So sánh timestamp, không ghi đè fresh bằng stale |
| User kéo bản đồ khi fix mới đến | Camera giật về vị trí | Tách follow mode khỏi marker |
| Wall clock đổi giờ | Age âm hoặc quá lớn | Android monotonic, iOS skew guard |
| Device reboot khi DB giữ elapsedRealtime | Sai tuổi vì gốc đồng hồ mới | Chỉ dùng monotonic same boot; history theo UTC có policy |
| Server ACK đến sau user sửa địa điểm | Phiên bản mới bị kết quả cũ ghi đè | Revision/operation identity và conflict handling |
| Mạng bị mất trong lúc chọn vị trí | Server chưa xác minh | SavedLocally/PendingSync riêng với Confirmed |

### 14.2. Không để cache cũ ghi đè fix mới

```text
T0: map mở, trả lastLocation từ 10 phút trước
T1: one-shot trả fix mới, age=3 s, accuracy=20 m
T2: callback đọc cache cũ bị trễ, trả tới UI

Sai:
    UI ghi đè marker mới bằng cached fix cũ

Đúng:
    Mỗi vị trí có observedAt/monotonic timestamp
    UI accept theo policy + thứ tự thời điểm đo
    Cached fix cũ chỉ ở lớp history/LastKnown
```

Thứ tự **nhận callback không bằng thứ tự đo**. Với liên tục updates, cần xem timestamp của từng fix trong `LocationResult.locations` hoặc Core Location `didUpdateLocations`, không giả phần tử đến sau luôn mới hơn theo mọi nguồn.

### 14.3. Không cho kết quả của màn khác tự lưu vào biên bản

```text
Feature request:
    requestID = R-23
    accountScope = A
    formLocalID = F-9
    screenOwner = DeliveryCheckScreen

Callback:
    requestID = R-23
    location = ...

Before saving:
    currentRequestID == R-23?
    currentAccountScope == A?
    currentFormLocalID == F-9?
    screen still accepts user intent?
    location age/accuracy still valid?
    user actually confirms storing it?
```

Chỉ khi các điều kiện còn hợp lệ mới đưa location vào đề nghị xác nhận. Không gọi `saveLocation()` trực tiếp từ callback hệ thống nếu user chưa đồng ý hoặc app không còn ở workflow tương ứng.

### 14.4. Clock skew: vì sao cần phân biệt ba mốc thời gian

Nếu một nhân viên tắt tự đồng bộ giờ rồi điều chỉnh clock, `receivedAt` của callback tính theo đồng hồ app có thể không tương thích với server time. Đừng tự `Date.now() - location.timestamp` sau reboot rồi tuyên bố đủ freshness cho giao dịch trọng yếu.

Với giao dịch quan trọng:

1. Dùng monotonic age trong **cùng phiên/cùng boot** nếu API cho phép.
2. Lưu UTC observedAt để lịch sử có thể hiển thị với chú thích phù hợp.
3. Phân biệt server time và client time; ghi uncertainty khi chưa xác thực được.
4. Không biến vị trí lịch sử thành “đang có mặt”.
5. Nếu cần bảo đảm thời điểm thật, bổ sung protocol xác minh hoặc **manual review**, không chỉ tin local timestamps.

## 15. Anti-patterns khi xử lý vị trí

| Sai lầm | Hậu quả | Thay thế |
|---|---|---|
| Dùng `lastLocation != null` là “vị trí hiện tại” | Chấp nhận fix rất cũ | Kiểm age bằng timestamp |
| Chỉ kiểm tuổi, bỏ accuracy | Chấp nhận fix mới sai số hàng km | Policy freshness **và** accuracy |
| Chỉ kiểm accuracy, bỏ tuổi | Điểm GPS cũ trông như đang có mặt | Age limit theo tác vụ |
| Dùng thời điểm callback làm thời điểm đo | Cache cũ hóa “vừa cập nhật” | Dùng timestamp của location |
| Dùng `Date.now()` và bỏ qua clock skew | Tuổi âm/future được coi fresh | Monotonic same boot + skew checks |
| Mang `elapsedRealtimeNanos` qua reboot | Kết quả tuổi vô nghĩa | Đánh dấu history, yêu cầu fix mới |
| `permissionGranted=true` được cache vĩnh viễn | Bỏ qua user thu hồi quyền | Re-query permission trước use |
| Permission granted là service enabled | Request fail khi hệ thống tắt location | Kiểm LocationManager/Core Location service |
| Service enabled là provider có fix | Spinner chờ vô hạn | Bounded request + NoFix |
| `LocationAvailability=false` nghĩa global service off | Chẩn đoán sai | Xem Settings + request result |
| Approximate/coarse được coi là denied | Đánh mất trải nghiệm ít quyền | Xử lý scope-limited |
| Fine/full permission nghĩa sai số bằng 0 | Xác minh geofence giả | Kiểm horizontalAccuracy thực |
| Accuracy circle là biên chắc chắn | Đánh giá sai tính an toàn | Mô tả là ước lượng |
| Một fix GPS là bằng chứng chống gian lận | Dễ bị spoof/replay | Threat model + checks bổ sung |
| Mất GNSS là mất Internet | Chặn cả bản đồ và form | Xử lý provider và network riêng |
| Không có mạng là không thể có location | Bỏ qua GNSS on-device | Thử phù hợp, dùng offline cache |
| Mỗi lần recompose lại request location | Hao pin, request trùng | Owner + user action + lifecycle |
| Mở runtime prompt khi onResume | Quấy rầy user sau Settings | Foreground chỉ re-query |
| Đổi Settings xong tự cho rằng đã bật | Chuyển UI sai | Kiểm lại OS state |
| Dùng cached fix cho Proof of Presence | Chứng cứ cũ | Yêu cầu fix fresh, policy rõ |
| Cập nhật marker bằng fix đến sau dù đo cũ hơn | Vị trí nhảy lùi | So measurement timestamp |
| Dùng map camera center làm device location | Gửi sai địa điểm | Tách viewport/user-selected/device-fix |
| Auto-pan bản đồ khi user đang kéo | UX khó dùng | Theo vị trí chỉ khi follow mode |
| Tự nối đường qua đoạn mất tín hiệu | Tạo lộ trình chưa quan sát | Hiển thị data gap |
| Retry không có timeout/cancel | Spinner vô hạn, hao pin | Deadline + typed outcome |
| Dùng foreground service cho mọi lần bấm vị trí | Quyền quá rộng, UX khó kiểm soát | One-shot foreground |
| Lưu raw tọa độ vào analytics | Rò dữ liệu nhạy cảm | Redact/minimize/retention |
| Cache location A hiển thị dưới tài khoản B | Rò quyền riêng tư | Account-scoped cache/DB |
| Upload trễ biến observedAt thành uploadedAt | Biến stale thành fresh | Lưu timestamps tách biệt |
| Retry tạo operation mới mỗi lần | Dữ liệu vị trí trùng | Stable idempotency key |
| Clear cache xóa luôn phiếu vị trí offline | Mất dữ liệu nghiệp vụ | Tách accepted records khỏi cache |

## 16. Hướng dẫn xử lý lỗi theo nhóm

### 16.1. Bảng chẩn đoán nhanh

| Quan sát | Diễn giải có thể đúng | Không nên làm |
|---|---|---|
| Android location permission denied | App chưa được OS cho quyền | Mở system location switch như giải pháp duy nhất |
| Android LocationManager service false | Dịch vụ location tắt | Xin fine permission vô hạn |
| Android `lastLocation` trả timestamp cũ | Cache stale | Báo vừa xác định vị trí |
| Android `getCurrentLocation` trả `null` | Không có fix đáp ứng deadline/điều kiện | Khẳng định phần cứng hỏng |
| Android `LocationAvailability=false` | Khả năng có fix thấp/không sẵn | Kết luận user đã từ chối quyền |
| iOS `.denied` hoặc `.restricted` | Quyền bị từ chối/giới hạn | Tự hiển thị prompt liên tục |
| iOS `locationServicesEnabled=false` | Global services off | Coi permission bị user từ chối |
| iOS `CLError.locationUnknown` | Chưa xác định được vị trí lúc này | Coi là lỗi login/backend |
| iOS `.reducedAccuracy` | Vị trí gần đúng được phép | Coi là không có bất kỳ quyền |
| Fix `horizontalAccuracy` lớn | Sai số estimate cao | Xác minh cổng kho bán kính nhỏ |
| Fix timestamp tương lai rõ rệt | Clock skew/dữ liệu lỗi | Clamp về 0 rồi coi fresh |
| Geofence event đến muộn | OS có thể trì hoãn callback | Ghi thời điểm callback là thời điểm đi qua |
| Android/iOS server 403 | Tài khoản không được quyền nghiệp vụ | Xin quyền GPS để vượt |
| Outbox HTTP timeout | Chưa có ACK, dữ liệu local vẫn có | Xóa form hoặc báo location không được đo |

### 16.2. Dòng xử lý đề xuất cho UI

```text
1. Người dùng đang thực hiện tính năng gì?
2. Permission/scope OS có đáp ứng mục đích không?
3. Global location service có bật không?
4. Yêu cầu location còn trong deadline/lifecycle không?
5. Fix có timestamp hợp lệ và age đạt policy không?
6. Horizontal accuracy có đủ cho tác vụ không?
7. User chọn chấp nhận tọa độ nào?
8. Account/backend có quyền thao tác không?
9. Local form + outbox đã commit chưa?
10. Server đã ACK hoặc còn PendingSync?
```

Việc xử lý từng tầng giúp ứng dụng nói đúng: **“Chưa có vị trí mới”**, **“Vị trí gần đúng”**, **“Dịch vụ vị trí đang tắt”**, **“Chưa lưu phiếu”** và **“Đã lưu trên máy nhưng chưa đồng bộ”** là các trạng thái khác nhau.

## 17. Ma trận kiểm thử vị trí cũ, mất tín hiệu và dịch vụ tắt

Kết hợp **unit tests cho quality policy**, **integration tests cho permission/services/repository** và **device tests** tại địa điểm thật. Emulator/simulator có thể giả lập tọa độ để test state machine, nhưng không phản ánh hết GNSS indoor, radio, power management và khả năng spoof.

### 17.1. Quyền, phạm vi và dịch vụ toàn thiết bị

| Mã | Tình huống | Kết quả phải chứng minh |
|---|---|---|
| LOC-01 | Mở danh sách phiếu lần đầu | Không tự xin location permission |
| LOC-02 | Android chưa có coarse/fine, user bấm Lấy vị trí | Giải thích rồi xin đúng quyền runtime |
| LOC-03 | Android user từ chối quyền | Không request provider; có fallback nếu hợp lệ |
| LOC-04 | Android chỉ cấp coarse/approximate | Không gộp với denied; UX “vị trí gần đúng” |
| LOC-05 | Android cấp fine nhưng accuracy 500 m | Không coi permission precise là fix chính xác |
| LOC-06 | Android Location Services off, app permission granted | Hiển thị ServiceDisabled, không xin quyền lại vô hạn |
| LOC-07 | Android Settings được mở nhưng user không bật dịch vụ | Trở lại vẫn ServiceDisabled |
| LOC-08 | Android bật dịch vụ rồi quay lại màn | Re-query; không tự lưu vị trí hay gửi form |
| LOC-09 | Android user thu hồi permission trong Settings | Re-query và ngừng yêu cầu mới |
| LOC-10 | iOS When In Use + reduced accuracy | Phân biệt authorization và accuracy scope |
| LOC-11 | iOS global Location Services off, app từng authorized | Báo service off, không dán nhãn denied |
| LOC-12 | iOS authorization restricted bởi policy | Không nài request lặp, có hướng dẫn phù hợp |

### 17.2. Freshness, timestamp và accuracy

| Mã | Tình huống | Kết quả phải chứng minh |
|---|---|---|
| LOC-13 | Fix được đo 10 s trước, ngưỡng 30 s | Fresh candidate nếu accuracy hợp lệ |
| LOC-14 | Fix được đo 400 s trước, ngưỡng 120 s | Stale dù callback vừa đến |
| LOC-15 | Fix mới 4 s nhưng accuracy 120 m, ngưỡng 50 m | TooInaccurate |
| LOC-16 | Fix 20 s/20 m, ngưỡng 30 s/25 m | Qua hai phép lọc cơ bản |
| LOC-17 | Fix 31 s/2 m, ngưỡng 30 s/25 m | Stale, không xác minh |
| LOC-18 | Fix 2 s/300 m, ngưỡng 30 s/25 m | TooInaccurate |
| LOC-19 | iOS `horizontalAccuracy=-1` | InvalidAccuracy, không biến thành 0 |
| LOC-20 | Android `hasAccuracy=false` | AccuracyUnknown |
| LOC-21 | Fix timestamp tương lai hơn ngưỡng dung sai | InvalidTimestamp, không clamp như fresh |
| LOC-22 | Người dùng chỉnh giờ hệ thống lùi 15 phút | Android monotonic vẫn đánh giá same-boot đúng |
| LOC-23 | Device reboot rồi đọc elapsedRealtime từ DB cũ | Không trừ với clock monotonic phiên mới |
| LOC-24 | Fix có timestamp mới nhưng source nghi ngờ mock | Không coi flags/accuracy là chứng nhận chống giả |

### 17.3. Android provider, Settings và lifecycle

| Mã | Tình huống | Kết quả phải chứng minh |
|---|---|---|
| LOC-25 | `lastLocation` trả null | UI NoFix/NoCachedFix, không crash |
| LOC-26 | `lastLocation` trả fix 8 phút trước | Hiển thị LastKnown, không current |
| LOC-27 | `getCurrentLocation` trả null sau deadline | TimeoutNoFix, có Retry/fallback |
| LOC-28 | Current request trả fix không đủ accuracy | Không tự lưu như GPS verified |
| LOC-29 | `LocationAvailability=false`, services vẫn bật | Không hiển thị “dịch vụ bị tắt” sai |
| LOC-30 | `SettingsClient` trả ResolvableApiException | Chỉ user action mới mở resolution |
| LOC-31 | User hủy resolution hoặc không đổi Settings | Re-query vẫn phản ánh trạng thái OS |
| LOC-32 | Activity rotation/recreation | Không tự tạo nhiều location requests |
| LOC-33 | Compose recompose 10 lần | Không phát 10 OS permission prompts/requests |
| LOC-34 | User rời màn trước khi callback | Token cancel + generation tránh lưu kết quả |
| LOC-35 | Cached callback đến sau fresh callback | Fix cũ không ghi đè fix mới |
| LOC-36 | App không có Google Play services | Native/platform fallback, không treo màn |

### 17.4. iOS Core Location

| Mã | Tình huống | Kết quả phải chứng minh |
|---|---|---|
| LOC-37 | `CLLocation.timestamp` 6 phút trước | Không nhận là current |
| LOC-38 | `horizontalAccuracy` âm | InvalidCoordinateOrAccuracy |
| LOC-39 | `locationServicesEnabled=false` | Báo global service off riêng |
| LOC-40 | `CLError.locationUnknown` trong tầng hầm | Chưa có fix, không gắn nhãn denied |
| LOC-41 | `requestLocation()` trả fix cached | Kiểm timestamp/accuracy trước dùng |
| LOC-42 | iOS When In Use + reduced accuracy | Chấp nhận giới hạn cho UI map, không vượt yêu cầu exact |
| LOC-43 | iOS user không nâng temporary precise | Fallback hợp lệ, không prompt liên tục |
| LOC-44 | Scene active sau Settings | Refresh service/permission, không auto-request |
| LOC-45 | User hủy one-shot rồi callback tới | RequestID invalidation ngăn ghi vào form |
| LOC-46 | iPhone offline nhưng GPS/provider vẫn có fix | Không gộp NetworkOffline với NoFix |
| LOC-47 | iOS wall clock bị chỉnh dẫn tới age âm lớn | InvalidTimestamp/skew policy |
| LOC-48 | iOS permission granted nhưng dịch vụ tắt | Không dùng cache để khẳng định hiện diện |

### 17.5. UI bản đồ, geofence và hướng dẫn người dùng

| Mã | Tình huống | Kết quả phải chứng minh |
|---|---|---|
| LOC-49 | Marker có fix stale 8 phút | Nhãn “Vị trí lần cuối” và thời gian |
| LOC-50 | Fix mới với accuracy 800 m | Vòng sai số/nhãn gần đúng, không chấm chuẩn xác giả |
| LOC-51 | User kéo bản đồ khi callback location đến | Không auto-pan khi follow mode đã tắt |
| LOC-52 | User chọn điểm trên map | Source=USER_SELECTED, không GPS_VERIFIED |
| LOC-53 | Map tile cache vẫn hiện nhưng location off | Không nhầm tile availability với GPS |
| LOC-54 | Mạng mất nhưng vẫn có current fix | Xử lý offline/lookup riêng |
| LOC-55 | GNSS mất 3 phút rồi có fix mới | Hiển thị data gap, không tạo lộ trình giả |
| LOC-56 | Geofence d=82 m, a=25 m, R=100 m | Kết quả uncertain |
| LOC-57 | Geofence d=40 m, a=20 m, R=100 m | “Trong theo estimate”, không chứng minh vật lý |
| LOC-58 | Geofence d=140 m, a=25 m, R=100 m | “Ngoài theo estimate”, không tuyên bố tuyệt đối |
| LOC-59 | Fix gần geofence nhưng stale | Không dùng để xác minh |
| LOC-60 | Người dùng bật font rất lớn/VoiceOver/TalkBack | Fallback/nhãn timestamp có thể đọc |

### 17.6. Offline, bảo mật và tài khoản

| Mã | Tình huống | Kết quả phải chứng minh |
|---|---|---|
| LOC-61 | User xác nhận fix rồi DB+outbox commit | SavedLocally/PendingSync |
| LOC-62 | DB commit thất bại | Không báo đã lưu location |
| LOC-63 | Upload sau 15 phút | Không thay observedAt thành uploadedAt |
| LOC-64 | Upload HTTP timeout sau local commit | Giữ operationID, chưa Synced |
| LOC-65 | Server 403 cho account khác | Không retry bằng token khác để vượt |
| LOC-66 | Server 409/412 do revision | NeedsConflictResolution, không ghi đè |
| LOC-67 | User logout A/login B khi callback A chờ | Callback A không đính vào form B |
| LOC-68 | B mở bản đồ nhưng cache last location của A | Không lộ marker/history riêng tư A |
| LOC-69 | Permission bị thu hồi sau khi lưu form | Dừng thu fix mới, retention form cũ theo policy |
| LOC-70 | User yêu cầu xóa history | Workflow local/outbox/server/cache theo phạm vi |
| LOC-71 | Log timeout location | Không log raw GPS/địa chỉ cá nhân vô cớ |
| LOC-72 | App background muốn định vị liên tục | Chỉ khi có scope/policy/background mode hợp lệ |

### 17.7. Độ bền, hiệu năng và chống suy diễn quá mức

| Mã | Tình huống | Kết quả phải chứng minh |
|---|---|---|
| LOC-73 | 100 lần mở bản đồ không nhấn cập nhật | Không tạo 100 high-accuracy requests |
| LOC-74 | Khu vực không có tín hiệu trong 30 giây | Có timeout + khả năng nhập tay, không spinner vô hạn |
| LOC-75 | Continuous updates khi màn không còn active | Observer/callback được remove |
| LOC-76 | Fix đến với thứ tự callback khác thứ tự measurement | UI giữ fix mới hơn theo policy |
| LOC-77 | User thử lại 3 lần trong 2 giây | Không tạo duplicate uncontrolled requests |
| LOC-78 | User bật global Location Services nhưng GPS vẫn yếu | NoFix/TooInaccurate thay vì báo service off |
| LOC-79 | Mock location flag=false nhưng nguồn bị can thiệp | Không tuyên bố đã chống giả |
| LOC-80 | App hỗ trợ Android+iOS theo API targets khác nhau | Feature tests/phép lọc và privacy logic tương thích |

### 17.8. Kotlin unit tests cho freshness và accuracy

```kotlin
import android.location.Location
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class AndroidLocationQualityTests {
    private val policy = FixPolicy(
        maxAgeMillis = 30_000L,
        maxHorizontalAccuracyMeters = 25f
    )

    @Test
    fun staleEvenWhenAccuracyIsExcellent() {
        val now = 100_000_000_000L
        val fix = Location("test").apply {
            elapsedRealtimeNanos = now - 40_000_000_000L
            accuracy = 2f
        }
        assertTrue(
            assessAndroidFix(fix, policy, now)
                is FixQuality.Stale
        )
    }

    @Test
    fun freshButInaccurateIsNotAccepted() {
        val now = 100_000_000_000L
        val fix = Location("test").apply {
            elapsedRealtimeNanos = now - 5_000_000_000L
            accuracy = 100f
        }
        assertTrue(
            assessAndroidFix(fix, policy, now)
                is FixQuality.TooInaccurate
        )
    }

    @Test
    fun freshAndAccurateIsCandidate() {
        val now = 100_000_000_000L
        val fix = Location("test").apply {
            elapsedRealtimeNanos = now - 8_000_000_000L
            accuracy = 18f
        }
        val quality = assessAndroidFix(fix, policy, now)
        assertTrue(quality is FixQuality.Acceptable)
        if (quality is FixQuality.Acceptable) {
            assertEquals(8_000L, quality.ageMillis)
        }
    }
}
```

Đây là **Android SDK location tests**, nên chọn test runner phù hợp khi chạy với framework/platform classes. Nếu muốn chạy pure JVM unit tests không dùng Android runtime, tách `evaluateFix(age,accuracy,policy)` thành một hàm thuần và test bằng số. Không suy một unit test đã kiểm tra được GNSS thật, Location Services hay Settings UI.

### 17.9. Swift XCTest cho freshness

```swift
import XCTest
import CoreLocation

final class IOSLocationQualityTests: XCTestCase {
    func testStaleWithGoodAccuracy() {
        let now = Date(timeIntervalSince1970: 2_000_000_000)
        let fix = CLLocation(
            coordinate: CLLocationCoordinate2D(
                latitude: 10.8, longitude: 106.6
            ),
            altitude: 0,
            horizontalAccuracy: 10,
            verticalAccuracy: 10,
            timestamp: now.addingTimeInterval(-400)
        )
        let result = assessIOSFix(
            fix, now: now,
            maxAgeSeconds: 120,
            maxAccuracyMeters: 50
        )
        guard case .stale(let seconds) = result else {
            return XCTFail("Expected stale")
        }
        XCTAssertEqual(seconds, 400, accuracy: 0.001)
    }

    func testFreshButInaccurate() {
        let now = Date(timeIntervalSince1970: 2_000_000_000)
        let fix = CLLocation(
            coordinate: CLLocationCoordinate2D(
                latitude: 10.8, longitude: 106.6
            ),
            altitude: 0,
            horizontalAccuracy: 120,
            verticalAccuracy: 10,
            timestamp: now.addingTimeInterval(-5)
        )
        let result = assessIOSFix(
            fix, now: now,
            maxAgeSeconds: 30,
            maxAccuracyMeters: 25
        )
        guard case .tooInaccurate(let accuracy) = result else {
            return XCTFail("Expected inaccurate")
        }
        XCTAssertEqual(accuracy, 120, accuracy: 0.001)
    }
}
```

Đây là ví dụ dùng `CLLocation` **dựng sẵn** để kiểm tra bộ lọc, không khẳng định Core Location ngoài trời sẽ đo đúng độ chính xác như dữ kiện. Test OS service off, permission prompts, iOS approximate/reduced, GNSS indoor và background cần integration/UI/device tests.

### 17.10. Integration test Settings/timeout và account switch

```text
Arrange:
    app permission granted
    system Location Services off
    active form belongs to account A

Act:
    user bấm Lấy vị trí
    UI báo ServiceDisabled
    user mở Settings
    user quay lại nhưng vẫn chưa bật

Assert:
    không gọi getCurrentLocation
    không tự xin lại permission
    không tạo evidence/form row mới
    UI vẫn đưa fallback hoặc retry có ngữ cảnh

Then:
    user bật services và bấm Thử lại
    adapter trả fresh fix nhưng request đã thuộc A,
    account đang B

Assert:
    kết quả A bị bỏ qua cho form B
    không có account cross-over trong DB/outbox
```

Khi tự động hóa, không giả mọi test framework có thể click vào cùng một trang Settings trên mọi thiết bị/OEM. Với logic có thể mock, dùng fake adapter và virtual clock; với state OS thật, thử bằng máy/emulator và ghi chính xác OS/config.

## 18. Bài thực hành: vị trí cũ và mất tín hiệu ở điểm giao nhận

### 18.1. Bối cảnh và chính sách chung

Ứng dụng **Kiểm Kê Nhanh** ghi biên bản khi nhân viên giao hàng tới kho. Đội phát triển đặt ra **chính sách minh họa** sau:

| Tính năng | Tuổi fix tối đa | Sai số ngang tối đa | Hành vi khi không đạt |
|---|---:|---:|---|
| **Tìm kho gần nhất** | 120 giây | 200 m | Hiển thị gợi ý gần đúng/last-known có nhãn |
| **Xác minh giao nhận** | 30 giây | 25 m | Không tự xác minh; thử lại hoặc manual review |
| **Xem bản đồ tham khảo** | 600 giây | 500 m | Có thể dùng last-known, luôn hiển thị thời điểm đo |

Chính sách **được đặt cho bài tập**, không phải giá trị chuẩn của Android/iOS. App:

1. Chỉ lấy location sau khi người dùng chọn tính năng, kiểm tra OS authorization/scope và global service.
2. Không suy từ một fix/accuracy thấp rằng có thể chống giả vị trí.
3. Cho chọn **kho từ danh sách** nếu nghiệp vụ cho phép; nguồn dữ liệu là **USER_SELECTED**, không phải GPS.
4. Không xóa phiếu local đã commit chỉ vì Location Services tắt.
5. Khi user xác nhận gắn fix, cần lưu `observedAtUtc`, `acceptedAtUtc`, accuracy, source, accountScope và outbox operation ID ổn định.
6. Một lần upload thành công không được sửa thời điểm đo đã ghi trong evidence.

**Quan trọng:** Các nhánh dưới đây **độc lập**, không mang trạng thái/cached fix/permission/account hoặc ACK từ nhánh trước sang nhánh sau. Thời điểm đều nằm trong một ngày giả định, trừ khi có ghi rõ clock change.

### 18.2. Nhánh A — Cùng có tọa độ, khác tuổi và accuracy

**A1.** Lúc **08:06:40**, `getLastLocation` trả fix đo lúc **08:00:00**, sai số **18 m**. Nhân viên đang bấm **“Tìm kho gần nhất”**, policy tuổi **120 giây**, accuracy tối đa **200 m**.

**A2.** Một lượt kiểm thử khác độc lập: lúc **08:10:15**, Core Location trả fix đo lúc **08:09:35**, sai số **120 m**. Nhân viên bấm **“Xác minh giao nhận”**, policy tuổi **30 giây**, accuracy tối đa **25 m**.

**A3.** Một lượt độc lập khác: fix đo **12 giây** trước, sai số **18 m**; người dùng bấm **“Xác minh giao nhận”**.

Câu hỏi:

1. A1: tuổi fix bao nhiêu giây? Nó có đủ mới không? Sai số có đạt điều kiện accuracy không?
2. A1: UI có thể dùng fix này cho bản đồ tham khảo không? Phải ghi nhãn gì?
3. A2: tuổi fix là bao nhiêu giây? Có đạt cả hai policy của xác minh giao nhận không?
4. A3: qua hai tiêu chí freshness/accuracy chưa? Điều đó có tự chứng minh người dùng đang ở đúng địa điểm không?
5. Trong cả ba, vì sao **thời điểm callback đến** không phải thời điểm đo?

### 18.3. Nhánh B — Dịch vụ vị trí tắt, sau đó bật nhưng chưa có fix

Nhân viên dùng Android, app đã có quyền `ACCESS_COARSE_LOCATION`. Lúc **09:00**, global Location Services đang **OFF**; `lastLocation` còn một tọa độ từ **20 phút trước**. User bấm “Lấy vị trí” rồi mở Settings theo nút trong app.

Đến **09:01**, user quay lại mà không bật dịch vụ. Trong thử nghiệm độc lập thứ hai, user bật dịch vụ nhưng vẫn đứng ở tầng hầm, one-shot `getCurrentLocation` chờ **10 giây** rồi trả `null`.

Câu hỏi:

1. Trong tình huống 09:00, có phải cần xin lại `ACCESS_FINE_LOCATION` để bật dịch vụ không?
2. Dữ liệu 20 phút trước có thể được gọi là `current location` không?
3. Lúc 09:01 user quay lại không đổi gì, app kiểm tra điều gì trước tiên?
4. Dịch vụ đã bật nhưng getCurrentLocation trả `null` phải mang trạng thái gì?
5. Những hành động fallback nào không biến vị trí cũ thành GPS mới?

### 18.4. Nhánh C — Bán kính geofence và sai số ước lượng

Kho có vùng bán kính **R = 100 m**. Các fixes dưới đây đều mới trong **10 giây** và có permission/scope phù hợp theo giả định của nhánh này:

| Điểm | Khoảng cách từ fix tới tâm (d) | Sai số OS ước lượng (a) |
|---|---:|---:|
| C1 | 40 m | 20 m |
| C2 | 82 m | 25 m |
| C3 | 140 m | 25 m |

Câu hỏi:

1. Tính `d+a` và `d-a` cho C1, C2, C3.
2. Phân loại “trong theo vòng ước lượng”, “ngoài theo vòng ước lượng” hay **chưa chắc chắn**.
3. Kết quả C1 có đủ để cấp quyền vào kho, xác nhận chạm cửa hoặc chống giả tọa độ không?
4. Nếu C1 được đo **15 phút trước**, kết luận freshness cho yêu cầu 30 giây thế nào?
5. Nếu OS cho `horizontalAccuracy=25 m`, có thể tuyên bố đây là biên sai số vật lý chắc chắn không?

### 18.5. Nhánh D — Đồng hồ monotonic, thay giờ máy và kết quả đến muộn

Trên Android trong **cùng một lần boot**:

```text
SystemClock.elapsedRealtimeNanos() = 965.000.000.000
fix.elapsedRealtimeNanos         = 955.000.000.000

User vừa chỉnh đồng hồ tường của máy lùi 15 phút.
Policy tuổi tối đa = 30.000 ms.
Fix có accuracy = 18 m; policy accuracy tối đa = 25 m.
```

Sau đó user bấm Lấy vị trí tại form của tài khoản A, nhưng **đăng xuất A và đăng nhập B trước khi callback trả**. Một phiên khác xảy ra **sau khi thiết bị reboot**, còn DB giữ elapsedRealtimeNanos cũ từ lần khởi động trước.

Câu hỏi:

1. Tuổi fix tính bằng monotonic là bao nhiêu nano giây, mili giây và giây?
2. Việc chỉnh clock lùi 15 phút có làm tuổi monotonic này đổi không?
3. Fix có qua freshness/accuracy policy không? Có tự cấp quyền gửi phiếu B không?
4. Callback của A đến lúc B active có được gắn fix vào form B không?
5. Có thể dùng elapsedRealtimeNanos cũ sau reboot để khẳng định một fix còn fresh không?

### 18.6. Nhánh E — Offline, commit local và server nhận muộn

Trong một ca giao nhận độc lập:

```text
09:00:02  OS đo location fix, horizontal accuracy=18 m
09:00:08  User xác nhận; form + evidence + outbox commit
09:15:00  Internet trở lại, server nhận operation

Policy tại thời điểm USER XÁC NHẬN:
    max age = 30 s
    max accuracy = 25 m

Policy tại thời điểm SERVER NHẬN:
    nếu nghiệp vụ yêu cầu location realtime tại server
    thì location quá 30 s sẽ không đáp ứng
```

Câu hỏi:

1. Tuổi location tại lúc user xác nhận là bao nhiêu giây? Có đạt hai ngưỡng không?
2. Độ trễ từ thời điểm đo đến lúc server nhận là bao nhiêu phút và giây?
3. Trước khi mạng trở lại, UI nên hiển thị trạng thái nào?
4. Khi server nhận, có được thay `observedAtUtc` thành 09:15:00 không?
5. Nếu server trả `503` hoặc ACK bị mất, retry phải dùng ID nào và trạng thái nào?
6. Nếu nghiệp vụ yêu cầu tọa độ *thời gian thực tại server*, form có được tự chuyển thành Confirmed không?

### 18.7. Nhánh F — iOS Reduced Accuracy, mất tín hiệu và bản đồ

iPhone đang dùng `authorizedWhenInUse` với `accuracyAuthorization = .reducedAccuracy`. Location Services **ON**. User mở bản đồ và kéo camera tới một kho khác, trong khi app đang hiển thị **last-known fix 9 phút trước**. Một one-shot `requestLocation()` sau đó trả lỗi `CLError.locationUnknown`.

Câu hỏi:

1. `.reducedAccuracy` có phải permission denied không?
2. `locationUnknown` có chứng minh global service off không?
3. Khi user đã kéo bản đồ, callback location có được tự giật camera về điểm cũ không?
4. Marker last-known cần hiển thị nhãn và thông tin gì?
5. Nếu người dùng cần xác minh bán kính 100 m, nên xử lý Reduced Accuracy thế nào?
6. Có được yêu cầu Always location chỉ để làm map marker bớt stale không?

### 18.8. Sản phẩm cần nộp

Thiết kế ngắn của nhóm nên gồm:

1. Một **permission/service/fix-quality state machine** và các message rõ theo từng loại lỗi.
2. Hai quality functions (Android monotonic và iOS timestamp) có `maxAge`/`maxAccuracy` theo use case.
3. Android `lastLocation` vs one-shot `getCurrentLocation` và cách mở Settings **theo user action**.
4. iOS Core Location `requestLocation()`, delegate/error handling và `scenePhase` re-query.
5. Mẫu màn bản đồ có **vị trí hiện tại, vị trí lần cuối, vòng accuracy và marker USER_SELECTED**.
6. Tách background/offline location khỏi map tile cache và dữ liệu account.
7. Data contract **observedAt/acceptedAt/uploadedAt**, source, accuracy, local form/outbox.
8. Phân loại hình học geofence **kèm cảnh báo accuracy không là biên sai số cứng**.
9. **Ba unit tests, ba integration tests và tám device/UI tests** bao phủ Settings off, stale cache, no fix, Reduced Accuracy, clock skew, upload muộn, app lifecycle và account switch.

## 19. Gợi ý tự đối chiếu bài thực hành

### 19.1. Nhánh A — Tuổi khác độ chính xác

**A1:**

```text
now = 08:06:40
measuredAt = 08:00:00
age = 6 phút 40 giây = 400 giây
accuracy = 18 m

Tìm kho gần nhất:
    maxAge = 120 giây
    maxAccuracy = 200 m

400 > 120 -> STALE
18 <= 200 -> độ chính xác đạt, nhưng KHÔNG đủ mới.
```

A1 không đạt policy tìm kho gần nhất. Nếu dùng **bản đồ tham khảo** với policy 600 giây/500 m thì có thể dùng, nhưng phải ghi **“Vị trí lần cuối — 6 phút 40 giây trước”**, không phải vị trí hiện tại.

**A2:**

```text
now = 08:10:15
measuredAt = 08:09:35
age = 40 giây
accuracy = 120 m

Xác minh giao nhận:
    maxAge = 30 giây
    maxAccuracy = 25 m

40 > 30 -> STALE
120 > 25 -> TOO_INACCURATE
```

Hai điều kiện đều không đạt. Nếu reducer ưu tiên báo stale trước, UI có thể hiện **“Vị trí quá cũ”** và khi lấy fix mới vẫn phải kiểm tra accuracy; không sửa một lỗi rồi bỏ quên lỗi kia.

**A3:** age **12 giây**, accuracy **18 m** đều đạt ngưỡng 30 s/25 m → **FreshCandidate**. Nhưng đó vẫn là **đầu vào kỹ thuật**, chưa phải bằng chứng chống giả hoặc đã được backend xác minh vị trí giao nhận.

### 19.2. Nhánh B — OFF vs NoFix

- Lúc 09:00: OS permission coarse **có thể vẫn hợp lệ**, nhưng Location Services **OFF** → **ServiceDisabled**, không xin fine chỉ để bật công tắc.
- Fix 20 phút trước là **last-known**, không phải current cho quy trình yêu cầu mới. Có thể chỉ hiển thị trên bản đồ lịch sử nếu policy cho phép.
- User quay về Settings mà không đổi: app **re-query OS**, vẫn ServiceDisabled; không tự mở prompt hay xác nhận.
- User bật services nhưng đứng tầng hầm, one-shot 10 giây trả `null`: **TimeoutNoFix/NoFix**, **không** phải ServiceDisabled hay Denied.
- Fallback: **Thử lại**, **ra khu vực thoáng**, **chọn kho từ danh sách**, hoặc **nhờ manual review** nếu nghiệp vụ cho phép. Không tự tạo vị trí GNSS giả từ cache.

### 19.3. Nhánh C — Geofence và độ không chắc chắn

```text
R = 100 m

C1: d=40, a=20
    d+a=60 <=100
    d-a=20
    -> trong theo vòng sai số ước lượng

C2: d=82, a=25
    d+a=107 >100
    d-a=57 <=100
    -> CHƯA CHẮC CHẮN

C3: d=140, a=25
    d+a=165 >100
    d-a=115 >100
    -> ngoài theo vòng sai số ước lượng
```

Không trường hợp nào tự **chứng minh an ninh/vị trí vật lý**. OS horizontal accuracy là estimate, có thể bị sai lệch hoặc spoof. Nếu C1 đo từ **15 phút trước**, nó **không đáp ứng freshness 30 giây**, dù hình học trông rất phù hợp.

### 19.4. Nhánh D — Monotonic clock và account owner

```text
nowElapsed = 965.000.000.000 ns
fixElapsed = 955.000.000.000 ns
age = 10.000.000.000 ns
    = 10.000 ms
    = 10 giây

Policy: maxAge=30.000 ms, maxAccuracy=25 m
Fix: age=10.000 ms, accuracy=18 m
-> đạt hai điều kiện chất lượng cơ bản.
```

Chỉnh đồng hồ tường lùi 15 phút **không làm thay đổi** `SystemClock.elapsedRealtimeNanos()` so với `Location.elapsedRealtimeNanos` cùng boot. Nhưng khi **reboot**, gốc monotonic mới khiến dữ liệu cũ không thể dùng để tuyên bố fresh. Gắn nhãn history, yêu cầu fix mới nếu cần current.

Về account, **callback A đến khi B đã active phải bị bỏ qua cho phiếu B**; user intent, request ID, account scope và form owner không khớp. Ngay cả fix còn fresh cũng không tự trao quyền gửi phiếu của tài khoản khác.

### 19.5. Nhánh E — Thời gian đo không bằng thời gian upload

```text
observedAt = 09:00:02
acceptedAt = 09:00:08
uploadedAt = 09:15:00

Age at acceptance = 6 giây
Accuracy = 18 m
Policy at acceptance = age<=30 s, accuracy<=25 m
-> qua quality policy khi user chấp nhận.

Elapsed from observation to server receipt:
    09:15:00 - 09:00:02
    = 14 phút 58 giây
    = 898 giây
```

Trước upload, UI ghi **“Đã lưu trên thiết bị — Chờ đồng bộ”** nếu DB+outbox commit đã thành công. `observedAt` vẫn là **09:00:02**, **không** thay thành 09:15:00. Nếu server trả 503/ACK mất, retry **cùng operationID/payload** theo idempotency contract; chưa được báo Synced khi chưa xác nhận kết quả.

Nếu backend yêu cầu **tọa độ thời gian thực tại lúc server nhận**, evidence đo 898 giây trước **không đáp ứng giới hạn 30 giây**. Server cần áp dụng policy đã thống nhất và trả NeedsVerification/Rejected/ManualReview phù hợp, thay vì app tự tạo timestamp mới.

### 19.6. Nhánh F — iOS Reduced Accuracy và bản đồ

- `.reducedAccuracy` là **được cấp vị trí gần đúng**, không phải `.denied`.
- `CLError.locationUnknown` nghĩa hệ thống hiện chưa có fix có thể cung cấp; **không đủ** để suy global Location Services đang off.
- Nếu user đã kéo bản đồ, không tự giật camera trở về một marker last-known.
- Với last-known 9 phút (540 giây), policy bản đồ tham khảo tối đa 600 giây có thể cho hiển thị **“Vị trí lần cuối — 9 phút trước”** kèm estimate accuracy và nguồn; nhưng **không dùng cho geofence 30 giây**.
- Nếu giao nhận yêu cầu precise/độ chính xác cao, giải thích sự khác biệt, cân nhắc request nâng độ chính xác theo Core Location policy khi được phép hoặc chuyển manual review; không nài user bật Always để có chấm xanh đẹp.
- Scene active chỉ **refresh** trạng thái quyền/dịch vụ; một lần request mới chỉ đến sau user intent còn hợp lệ.

### 19.7. Bộ kiểm thử mẫu người học nên nộp

**Unit tests:**

1. Một fix 400 giây/18 m với ngưỡng 120 s/200 m → Stale.
2. Một fix 5 giây/120 m với ngưỡng 30 s/25 m → TooInaccurate.
3. Geofence C2 `d=82,a=25,R=100` → Uncertain, đồng thời không lẫn với anti-spoof proof.

**Integration tests:**

1. Android permission granted + Location Services off → hiển thị ServiceDisabled, re-query khi từ Settings về nhưng không request tự động.
2. Callback location A đến sau logout/login B → không gắn vào form B và không gửi qua outbox B.
3. DB+outbox commit rồi upload timeout/ACK lost → vẫn SavedLocally/PendingSync, giữ observedAt và stable operationID.

**Device/UI tests:**

1. Android Location Services OFF trong Settings rồi quay lại không thay.
2. Android bật Location Services nhưng đứng trong tầng hầm → NoFix/timeout hoặc accuracy yếu, không Denied.
3. Android lastLocation từ vài phút trước → marker LastKnown đúng timestamp.
4. Android Approximate thay vì Precise → UI và các quality policies xử lý giới hạn.
5. Android xoay màn/đổi account khi request đang chờ → không trùng request, không rò A/B.
6. iOS When In Use + Reduced Accuracy, scene quay từ Settings → không auto request, re-check dịch vụ.
7. iOS locationUnknown, clock skew và cached CLLocation → timestamp/accuracy filter đúng.
8. Bản đồ trong offline/font lớn/TalkBack/VoiceOver → vẫn có chọn kho thủ công, stale marker được đọc rõ.

## 20. Checklist triển khai và phát hành

1. **Phân loại mục tiêu:** map exploration, nearby search, form attachment hay proof of presence?
2. **Không dùng một freshness policy cho mọi tính năng.**
3. **Tách permission, global services, provider capability và quality fix.**
4. **Android coarse/fine**, iOS When In Use/Always và reduced/full accuracy được đánh giá độc lập.
5. **Chỉ request OS permission sau user action**, không từ mỗi lần recompose/scene active.
6. **Settings mở khi user chọn**, quay lại thì re-query; không tự kết luận đã bật.
7. **Không đồng nhất `LocationAvailability=false` với dịch vụ bị tắt.**
8. **`lastLocation` là cache**, chỉ dùng với nhãn và policy phù hợp.
9. **`getCurrentLocation`/`requestLocation` cũng có thể null, lỗi hoặc stale**; luôn lọc output.
10. **Dùng measurement timestamp**, không dùng callback arrival time.
11. **Android monotonic age chỉ khi cùng boot**, có handling sau reboot.
12. **iOS timestamp có clock skew guard**, không xem `Date` client là security proof.
13. **Accuracy estimate phải hợp lệ** (không âm/NaN/unknown) và phù hợp policy.
14. **Không mô tả accuracy là bảo đảm vị trí vật lý**.
15. **Geofence cần phân biệt vùng không chắc chắn**, đặc biệt gần ranh giới.
16. **Vị trí mock/spoof cần threat model**, không tin một flag đơn lẻ.
17. **Mất mạng và mất tín hiệu định vị là hai trạng thái khác nhau.**
18. **Có deadline, cancel và retry policy**, không spinner vô hạn.
19. **Lifecycle owner rõ** cho Android location callbacks và Core Location manager.
20. **Late callback bị kiểm tra requestID/screen/account** trước khi render hoặc save.
21. **Không cho cache cũ ghi đè location mới**.
22. **Map camera độc lập với user/device location**, không tự auto-pan khi user kéo.
23. **Stale marker có thời điểm đo và nhãn rõ**, accessibility không chỉ dựa màu.
24. **Manual pin mang source=USER_SELECTED**, không được giả GPS.
25. **Offline local commit khác server verification**, thông điệp SavedLocally/PendingSync rõ.
26. **Preserve observedAt**, không ghi lại giờ upload thành giờ đo.
27. **Retry dùng stable operationID**, account-scoped outbox và backend authorization.
28. **Không lưu tọa độ chính xác quá mức cần thiết**, áp dụng retention, consent và xóa dữ liệu.
29. **Không log raw location** vào crash/analytics ngoài policy.
30. **Không xin background location nếu foreground đủ dùng**.
31. **Kiểm thử GNSS indoor/thực địa** và ma trận Android/iOS/device.
32. **Kiểm thử clock change, process death, Settings off và account switch**.
33. **Kiểm thử thiếu Play services** nếu tập thiết bị mục tiêu có khả năng đó.
34. **Kiểm thử font lớn, VoiceOver/TalkBack, màn đa cửa sổ và offline map**.
35. **Đối chiếu phiên bản SDK và quy định hiện hành** trước phát hành.

### 20.1. Tài liệu nền tảng để đối chiếu khi triển khai

| Chủ đề | Tài liệu/API chính thức cần tra |
|---|---|
| Android vị trí hợp nhất | Android Developers/Google Play services — `FusedLocationProviderClient`, `CurrentLocationRequest`, `LocationAvailability` |
| Android thời gian fix | Android SDK — `Location.getElapsedRealtimeNanos()`, `SystemClock.elapsedRealtimeNanos()` |
| Android settings | Android SDK — `LocationManager.isLocationEnabled`, `Settings.ACTION_LOCATION_SOURCE_SETTINGS`; Google Play services — `SettingsClient` |
| Android permissions | Android Developers — `ACCESS_COARSE_LOCATION`, `ACCESS_FINE_LOCATION`, approximate/precise, background location |
| iOS Core Location | Apple Developer — `CLLocationManager`, `CLLocation`, `CLLocationManagerDelegate` |
| iOS quality, errors | Apple Developer — `horizontalAccuracy`, `accuracyAuthorization`, `CLLocation.timestamp`, `CLError` |
| iOS scene và Settings | Apple Developer — SwiftUI `scenePhase`, `UIApplication.openSettingsURLString` |
| Bản đồ và geofence | Android Maps/location/geofencing và Apple MapKit/Core Location documentation |
| Quyền riêng tư | Google Play/Apple App Review Guidelines, các biểu mẫu công bố dữ liệu và policy áp dụng |

Tên API ở đây là **đầu mối đối chiếu**, không khẳng định mọi bản Android, mọi thiết bị iOS hoặc mọi phiên bản thư viện hỗ trợ cùng constructor/signature/behavior. Trong ứng dụng thật, phải xác định min/target SDK, Google Play services dependency, iOS deployment target, trạng thái signing/capabilities và policies tại thời điểm phát hành.

## 21. Tổng kết

**Vị trí cũ, mất tín hiệu và dịch vụ vị trí bị tắt là ba vấn đề khác nhau.** Một cache có tọa độ nhưng timestamp từ nhiều phút trước không thể trở thành vị trí hiện tại chỉ vì callback mới trả về. Một location rất mới vẫn có thể quá kém chính xác; Location Services bật chưa chắc provider có fix, và quyền OS được cấp chưa tự cho phép ứng dụng dùng mọi dữ liệu vị trí cho mọi mục đích.

Trên Android, kiểm tra permission cùng `LocationManager`/`SettingsClient`, dùng `lastLocation` với policy cache, yêu cầu fix mới có timeout khi cần và tính freshness bằng `elapsedRealtimeNanos` trong cùng boot. Trên iOS, tách `locationServicesEnabled`, authorization/accuracy scope, `CLLocation.timestamp`, `horizontalAccuracy` và Core Location delegate. Với cả hai, cần xử lý callback đến muộn, quyền thay đổi, clock skew, process death và giới hạn nền.

**Điểm cần nhớ:** **Một tọa độ không phải một vị trí hiện tại cho tới khi tuổi, độ chính xác, nguồn và ngữ cảnh sử dụng được kiểm tra; và ngay cả một fix đạt các phép lọc đó cũng không tự là bằng chứng chống giả.** Hãy hiển thị dữ liệu cũ với nhãn trung thực, cho đường tiếp tục công việc khi mất tín hiệu, bảo vệ dữ liệu ngoại tuyến và không đánh đồng thời điểm đo với thời điểm đồng bộ.







