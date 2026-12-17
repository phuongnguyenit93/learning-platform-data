# Lựa chọn cập nhật một lần hoặc theo dõi liên tục

## 1. Bài toán: ghim điểm hiện trường khác với theo dõi một hành trình

Trong ứng dụng giả định **FieldRoute**, kỹ thuật viên có hai thao tác:

- **“Gắn vị trí cho biên bản”**: khi nhấn nút, ứng dụng lấy một vị trí đủ mới, gắn tọa độ vào bản nháp rồi không cần tiếp tục dùng GPS.
- **“Bắt đầu ghi lại hành trình”**: trong lúc người dùng thực sự thực hiện một chuyến khảo sát, ứng dụng nhận nhiều vị trí theo thời gian để vẽ đường đi, tính thống kê và phát hiện mất tín hiệu; khi bấm Dừng, việc lấy vị trí phải kết thúc.

Cả hai đều là tính năng vị trí nhưng **không nên dùng cùng một chế độ cập nhật**. Nếu mở stream GPS liên tục chỉ để gắn một điểm, ứng dụng tiêu thụ pin và giữ quyền truy cập vị trí lâu hơn mức cần thiết. Nếu chỉ lấy một tọa độ lúc bắt đầu hành trình, ứng dụng không thể mô tả đường di chuyển hoặc phát hiện hành trình đã đổi.

Bài thuộc chương **Vị trí và bản đồ** trong học phần **MOBILE_APPLICATION_DEVELOPMENT**: thiết kế, kiểm thử và phát hành ứng dụng Android/iOS bằng SDK gốc, quản lý vòng đời, quyền truy cập, dữ liệu ngoại tuyến, tác vụ nền và cân nhắc lựa chọn đa nền tảng. Trọng tâm ở đây là **quyết định khi nào lấy vị trí một lần, khi nào cần theo dõi liên tục, và cách triển khai/cắt luồng đúng điều kiện**. Không cần gọi bản đồ trực tuyến hay truy vấn một địa điểm thật để hoàn thành bài.

### Kết quả học tập

Sau bài, người học có thể:

1. Chọn **one-shot, last-known, continuous hoặc event-driven** dựa trên mục tiêu nghiệp vụ, độ mới và độ trễ chấp nhận được.
2. Hiểu **getLastLocation/getCurrentLocation/requestLocationUpdates** trên Android và **requestLocation/startUpdatingLocation** trên iOS.
3. Định nghĩa hợp đồng vị trí gồm **timestamp, horizontalAccuracy, age, source, authorization, session identity và quality state**.
4. Phân biệt **quyền foreground/background, approximate/precise, dịch vụ vị trí bật/tắt và việc có fix hợp lệ**.
5. Chọn **priority, update interval, min distance, batching, desiredAccuracy, distanceFilter** theo nhu cầu thay vì luôn yêu cầu GPS chính xác nhất.
6. Hủy hoặc dừng đúng lúc, xử lý lifecycle, permission thay đổi, callback cũ và các tác vụ nền.
7. Xây test deterministic cho vị trí cũ, vị trí sai số lớn, timeout, cập nhật chậm, out-of-order và dừng giữa chừng.
8. Thiết kế fallback có thể dùng được khi chỉ có vị trí gần đúng hoặc người dùng không cấp quyền.

**Quy ước:** mọi tọa độ, số liệu pin, tốc độ, thời gian, ngưỡng chất lượng và tình huống trong ví dụ đều là dữ liệu giả định để học tập, **không phải phép đo thực tế**. Không suy ra vị trí của người dùng hay bất kỳ tài sản thật nào. Ngưỡng trong bài dùng để minh họa cách thiết kế và kiểm thử, phải được hiệu chỉnh theo sản phẩm/thiết bị trước khi phát hành.

## 2. Quyết định đúng từ câu hỏi nghiệp vụ, không từ API tiện tay nhất

| Câu hỏi | Một lần | Theo dõi liên tục |
|---|---|---|
| **Người dùng muốn gì?** | Gắn một điểm, tìm vị trí để mở bản đồ hoặc nhận kết quả địa phương gần lúc bấm nút. | Ghi tuyến đi, cập nhật dấu chấm trên bản đồ, hướng dẫn di chuyển trong một phiên. |
| **Bao nhiêu điểm cần thiết?** | Một fix được xác minh đủ điều kiện. | Chuỗi điểm theo thời gian trong khoảng phiên tracking. |
| **Tần suất?** | Chỉ khi người dùng yêu cầu hoặc một sự kiện cần snapshot. | Cho đến khi có stop condition rõ ràng. |
| **Pin & riêng tư?** | Thường ít tốn hơn nếu dừng ngay sau fix. | Có thể tốn nhiều hơn; đòi hỏi lựa chọn interval/distance/accuracy và lifecycle. |
| **Kết thúc thành công?** | Lấy được một fix đủ mới/đủ chính xác, hoặc báo không lấy được trong thời hạn. | Chỉ hoàn tất khi người dùng/hệ thống kết thúc phiên; một callback không tự kết thúc stream. |
| **Lỗi thường thấy?** | Last-known quá cũ, timeout, null hoặc sai số vượt ngưỡng. | Không dừng callback, mất fix lâu, nhận điểm trễ/batched, tiêu pin và có gap khi vào nền. |

**Không đồng nhất “một lần” với “lấy cached last-known mà không kiểm gì”.** Một tác vụ có thể cần **vị trí một lần nhưng đủ mới**, vì thế one-shot có thể phải chủ động chờ fix mới. Ngược lại, một màn bản đồ chỉ hiển thị điểm tham khảo có thể dùng cache kèm nhãn độ mới nếu sản phẩm cho phép.

### 2.1. Ví dụ lựa chọn nhanh

| Use case | Chế độ gợi ý | Lý do |
|---|---|---|
| Gắn vị trí biên bản khi nhấn Lưu | **One-shot** | Chỉ cần một điểm; dừng sau khi lấy. |
| Hiển thị vị trí gần nhất khi mở màn hình bản đồ | **Last-known rồi one-shot nếu quá cũ** | Hiển thị nhanh nhưng không nói cached point là hiện tại. |
| Vẽ đường khảo sát khi user bấm Bắt đầu | **Continuous trong phiên** | Cần nhiều mẫu và sự thay đổi theo thời gian. |
| Cập nhật vị trí nhân viên liên tục 24/7 | **Không mặc định cho phép** | Cần phân tích quyền riêng tư, mục đích, background policy, lợi ích và thay thế. |
| Gợi ý cửa hàng trong phạm vi một quận | **One-shot approximate** | Thường không cần high accuracy liên tục. |
| Hướng dẫn rẽ trong chuyến di chuyển | **Continuous với mức chính xác theo UX** | Cần cập nhật khi vị trí thay đổi. |
| Nhắc khi đi vào khu vực | **Geofencing/region monitoring nếu phù hợp** | Không cần stream tốc độ cao liên tục chỉ để biết vào/ra vùng. |
| Ghi nhận người dùng đã đến điểm kiểm tra | **One-shot + validation**, có thể kết hợp sự kiện vùng | Một sự kiện có điều kiện, không tự chứng minh bằng một fix sai số lớn. |

## 3. Bốn chiến lược vị trí không nên đánh đồng

### 3.1. Last-known: hỏi cache, không kích hoạt phép đo mới

**Last-known** có thể trả rất nhanh, tiêu thụ ít năng lượng liên quan đến truy vấn, nhưng **có thể null hoặc quá cũ**. Nó hợp làm điểm khởi đầu hay gợi ý bản đồ, không tự chứng minh người dùng đang ở tọa độ đó ngay lúc bấm Lưu.

### 3.2. One-shot/current location: yêu cầu một fix rồi kết thúc

Trên Android có **FusedLocationProviderClient.getCurrentLocation(...)** và API tương đương của hệ thống; trên iOS có **CLLocationManager.requestLocation()**. Đây là lựa chọn phù hợp khi cần **một kết quả**. API có thể dùng cache trong giới hạn cho phép hoặc phát động xác định vị trí; có thể trả null/lỗi/timeout/độ chính xác thấp, tùy API và hoàn cảnh.

### 3.3. Continuous: đăng ký một phiên cập nhật

Trên Android dùng **requestLocationUpdates(...)**; trên iOS dùng **startUpdatingLocation()**. **Không có lời hứa chính xác “một điểm mỗi 5 giây”**: hệ điều hành có thể điều phối nhanh/chậm, giảm độ chính xác, batching hoặc tạm ngừng. Cần **stop/removeLocationUpdates** đúng chủ sở hữu và xử lý nhiều điểm.

### 3.4. Event-driven, geofence và significant-change

Với bài toán chỉ cần biết **đi vào/ra vùng**, công nghệ geofencing có thể tiết kiệm hơn một stream liên tục. Trên iOS có các cơ chế significant-change/visit/region monitoring với ràng buộc riêng. Chúng **không tương đương tracking đường đi từng điểm** và không đảm bảo cập nhật theo thời gian cố định.

## 4. Cây quyết định từ nhu cầu đến cơ chế cập nhật

~~~mermaid
flowchart TD
    GOAL["Tính năng cần gì ở vị trí?"] --> MANY{"Cần nhiều điểm theo thời gian?"}
    MANY -- "Không" --> ONE{"Cache gần đây có đủ điều kiện?"}
    ONE -- "Có" --> SNAP["Dùng cached fix, ghi age và accuracy"]
    ONE -- "Không" --> CURRENT["One-shot current location có timeout/cancel"]
    MANY -- "Có" --> EVENT{"Chỉ cần vào/ra vùng?"}
    EVENT -- "Có" --> GEO["Xem xét geofence/region monitoring"]
    EVENT -- "Không" --> STREAM["Continuous theo phiên có chủ sở hữu"]
    STREAM --> BG{"Cần chạy khi app không còn foreground?"}
    BG -- "Không" --> STOP["Stop khi rời màn hoặc kết thúc phiên"]
    BG -- "Có" --> POLICY["Kiểm chính sách OS, quyền và use case background"]
    SNAP --> VALID["Xác minh age/accuracy/permission trước sử dụng"]
    CURRENT --> VALID
    POLICY --> VALID
    VALID --> OUT["Data valid, fallback hoặc lỗi có giải thích"]
~~~

### 4.1. Mỗi luồng phải có điểm kết thúc

- **One-shot:** một fix đạt điều kiện, người dùng hủy, timeout, quyền mất hoặc lỗi nghiêm trọng.
- **Continuous:** user bấm Dừng, session hết hạn, không còn tác vụ cần theo dõi, lifecycle policy yêu cầu stop, permission thu hồi hoặc thiết bị/OS không cho phép tiếp tục.
- **Geofence:** hủy khi không còn sự kiện nghiệp vụ liên quan, tài khoản đổi hoặc user tắt tính năng.

**Đừng đợi Activity/Scene bị hệ điều hành hủy mới ngừng lấy vị trí.** Điều kiện dừng thuộc về phiên nghiệp vụ và privacy policy, không chỉ garbage collector.

## 5. Mô hình dữ liệu vị trí: tọa độ phải đi kèm chất lượng

Một cặp latitude/longitude không đủ để đánh giá một phép đọc:

~~~text
LocationFix:
  latitude, longitude
  measuredAtUtc
  elapsedRealtimeNanos? (Android)
  horizontalAccuracyMeters?
  verticalAccuracyMeters?
  altitudeMeters?
  speedMetersPerSecond?
  provider / source?
  isMockOrSimulated? (nếu SDK cung cấp và policy cần)
  acquiredForRequestID

LocationRequestContext:
  purpose = MAP_PREVIEW | REPORT_PIN | ROUTE_TRACKING
  ownerProfileID, sessionGeneration
  startedAt
  maxAgeMillis
  targetHorizontalAccuracyMeters
  timeoutMillis
  mode
~~~

### 5.1. measuredAt khác receivedAt

Một fix có thể được **đo lúc 09:00** nhưng callback đến app lúc **09:03** do batching hoặc trì hoãn. Nếu app ghi “Vị trí lúc 09:03” chỉ vì callback đến lúc đó, audit thời gian sẽ sai. Hãy giữ **timestamp đo của OS** và metadata lần nhận, kiểm tuổi dữ liệu khi định dùng vào nghiệp vụ.

### 5.2. Horizontal accuracy là ước lượng, không phải bán kính chắc chắn tuyệt đối

Các API cung cấp độ chính xác ước lượng theo semantics và mức tin cậy của nền tảng, **không bảo đảm** vị trí thật luôn nằm trong bán kính đó. Ví dụ horizontalAccuracy=40m không chứng minh tọa độ đúng tuyệt đối trong 40m. Với tính năng có hệ quả an toàn, cần nhiều kiểm soát hơn một fix GNSS.

### 5.3. Đừng đồng nhất 0 với không có dữ liệu

Latitude=0 hoặc longitude=0 là giá trị tọa độ hợp lệ trong hệ quy chiếu Trái đất. Nếu API trả null/không có fix, lưu trạng thái **NoFix/Unavailable**; **không gán (0,0)** làm vị trí mặc định và rồi vẽ một marker trên bản đồ.

### 5.4. Bảo vệ khóa người dùng và request

Nếu user A bắt đầu lấy vị trí và đăng xuất, callback A không được lưu tọa độ dưới biên bản của user B. Cần **ownerProfileID, sessionGeneration, requestID/routeID** và guard tại điểm publish/commit, nhất là với tracking nền và restoration.

## 6. Tiêu chí chọn một fix cho thao tác một lần

Đối với FieldRoute, giả định **chỉ phục vụ bài tập**:

- Gắn điểm biên bản: **age ≤ 15 giây**, **horizontalAccuracy ≤ 50 m**, chờ tối đa **12 giây**; nếu không đạt thì yêu cầu người dùng thử lại hoặc chọn điểm thủ công có đánh dấu nguồn.
- Xem sơ đồ khu vực: **age ≤ 120 giây**, **horizontalAccuracy ≤ 500 m** có thể chấp nhận; không đưa ra tuyên bố địa chỉ chính xác.
- Ghi hành trình: từng fix nên có **age ≤ 10 giây** khi nhận để hiển thị live; điểm cũ có thể được ghi với timestamp gốc nhưng không coi là vị trí hiện tại.

**Các ngưỡng chỉ là giả định thiết kế để test**, không phải chuẩn ngành hay cam kết của Android/iOS. Thay đổi theo domain, địa hình, loại thiết bị và kỳ vọng người dùng.

| Fix giả định | Age khi sử dụng | Accuracy | Dùng cho ghim biên bản? | Vì sao |
|---|---:|---:|---|---|
| F-A | 4 s | 18 m | **Có thể chấp nhận** | Thỏa cả tuổi và độ chính xác. |
| F-B | 45 s | 12 m | **Không** | Vị trí cũ dù rất chính xác lúc đo. |
| F-C | 3 s | 180 m | **Không** | Quá bất định cho yêu cầu ghim. |
| F-D | null | null | **Không** | Chưa có fix, không được gán 0. |
| F-E | 11 s | 48 m | **Có thể chấp nhận** | Đạt ngưỡng minh họa; vẫn xét permission và policy. |

### 6.1. Chỉ xin độ chính xác cần thiết

Nếu một tính năng chỉ cần biết đang ở khu vực nào, việc cố yêu cầu high accuracy/precise và refresh liên tục là quá mức. Đặt **quality contract theo tác vụ**, không cố buộc mọi màn hình cùng dùng GPS chính xác nhất.

### 6.2. Fix chưa đạt không tự chuyển thành thất bại vĩnh viễn

Trong khoảng thời gian chờ còn cho phép, one-shot có thể vẫn lấy fix mới; nếu không có, báo **Timeout/AccuracyNotMet**, cho retry có giới hạn hoặc fallback. **Không giữ stream vĩnh viễn** chỉ để săn độ chính xác tốt hơn mà người dùng không biết.

## 7. Android: quyền vị trí trước khi chọn cơ chế lấy

Trên Android, lựa chọn one-shot hay continuous **không làm mất yêu cầu permission**. Một thao tác chỉ lấy vị trí foreground thường cần **ACCESS_COARSE_LOCATION** hoặc **ACCESS_FINE_LOCATION** tùy độ chính xác; theo dõi khi app thực sự không còn foreground có quy tắc riêng. Android 12+ cho phép người dùng chọn **Approximate** ngay cả khi ứng dụng khai báo fine.

~~~xml
<manifest xmlns:android="http://schemas.android.com/apk/res/android">
    <uses-permission
        android:name="android.permission.ACCESS_COARSE_LOCATION" />
    <uses-permission
        android:name="android.permission.ACCESS_FINE_LOCATION" />

    <!-- Chỉ khai báo nếu có use case background location
         hợp lệ, đáp ứng chính sách và xin quyền riêng. -->
    <!--
    <uses-permission
        android:name="android.permission.ACCESS_BACKGROUND_LOCATION" />
    -->

    <application>
        <!-- Khai báo Activity/Service theo kiến trúc dự án. -->
    </application>
</manifest>
~~~

**Không thêm ACCESS_BACKGROUND_LOCATION chỉ vì code có requestLocationUpdates.** Nếu UI được phép hoạt động foreground và stop khi rời màn, xét foreground permissions trước. Một ứng dụng có thể cho người dùng chọn **vị trí gần đúng**, và mọi tính năng không thật sự cần tọa độ chính xác nên có fallback phù hợp.

### 7.1. Kiểm permission runtime trước khi gọi vị trí

~~~kotlin
import android.Manifest
import android.content.Context
import android.content.pm.PackageManager
import androidx.core.content.ContextCompat

data class LocationGrant(
    val coarse: Boolean,
    val fine: Boolean
)

fun readLocationGrant(context: Context): LocationGrant {
    fun has(permission: String): Boolean =
        ContextCompat.checkSelfPermission(
            context, permission
        ) == PackageManager.PERMISSION_GRANTED

    return LocationGrant(
        coarse = has(Manifest.permission.ACCESS_COARSE_LOCATION),
        fine = has(Manifest.permission.ACCESS_FINE_LOCATION)
    )
}
~~~

**Đây là kiểm trạng thái quyền ở thời điểm gọi**, chưa chứng minh Location Services đang bật hoặc có fix. Permission có thể đổi trong lúc app hoạt động; bắt **SecurityException** ở ranh giới API, kiểm lại sau khi user trở về từ Settings.

### 7.2. Xin cả coarse và fine khi tính năng cần precise, nhưng chấp nhận approximate

~~~kotlin
import android.Manifest
import androidx.activity.ComponentActivity
import androidx.activity.result.contract.ActivityResultContracts

class LocationPermissionActivity : ComponentActivity() {
    private val askForegroundLocation =
        registerForActivityResult(
            ActivityResultContracts.RequestMultiplePermissions()
        ) { result ->
            val fine = result[Manifest.permission.ACCESS_FINE_LOCATION] == true
            val coarse = result[Manifest.permission.ACCESS_COARSE_LOCATION] == true
            if (fine) {
                continueWithPreciseCapability()
            } else if (coarse) {
                offerApproximateOrManualFallback()
            } else {
                showPermissionDeniedState()
            }
        }

    private fun onUserRequestsLocation() {
        // Giải thích mục đích trước, chỉ xin khi tính năng được chọn.
        askForegroundLocation.launch(
            arrayOf(
                Manifest.permission.ACCESS_COARSE_LOCATION,
                Manifest.permission.ACCESS_FINE_LOCATION
            )
        )
    }

    private fun continueWithPreciseCapability() {}
    private fun offerApproximateOrManualFallback() {}
    private fun showPermissionDeniedState() {}
}
~~~

Trong sản phẩm thật phải kiểm xem quyền đã được cấp trước khi launch, xử lý việc user từ chối/không hỏi lại và thông điệp rõ ràng. Nếu tính năng chỉ cần approximate, **không xin fine thừa**. Android không bảo đảm fine grant thì mọi fix đều có sai số dưới ngưỡng nghiệp vụ.

### 7.3. Kiểm dịch vụ vị trí đang bật

~~~kotlin
import android.content.Context
import android.location.LocationManager
import androidx.core.location.LocationManagerCompat

fun isLocationServiceEnabled(context: Context): Boolean {
    val manager = context.getSystemService(
        Context.LOCATION_SERVICE
    ) as LocationManager
    return LocationManagerCompat.isLocationEnabled(manager)
}
~~~

**Dịch vụ tắt** khác **thiết bị không có GNSS/GPS**, cũng khác **người dùng không cấp quyền**. UX nên chỉ ra nguyên nhân tương ứng. Không bật dịch vụ của user bằng thao tác ngầm trái lựa chọn; có thể hướng dẫn Settings hoặc dùng Settings Client khi triển khai Google Play services phù hợp.

## 8. Android: chọn đường đọc location theo môi trường thiết bị

| API/nguồn | Ưu điểm | Cảnh báo |
|---|---|---|
| **FusedLocationProviderClient.getLastLocation()** | Đọc cache nhanh | Có thể null, rất cũ hoặc sai độ chính xác mong muốn. |
| **FusedLocationProviderClient.getCurrentLocation()** | Phù hợp lấy một fix mới với cấu hình duration/max-age | Cần Google Play services phù hợp, permission và xử lý null/cancel. |
| **FusedLocationProviderClient.requestLocationUpdates()** | Chuỗi cập nhật trong phiên | Phải remove callback, kiểm pin, batch và lifecycle. |
| **LocationManager.getCurrentLocation()** | API location gốc của Android trên phiên bản hỗ trợ | Cần API guard, provider phù hợp và executor/cancellation. |
| **LocationManager.requestLocationUpdates()** | Không phụ thuộc Google Play services | Tự chọn provider/chu kỳ/callback, xử lý OS restrictions. |

**Không giả định Google Play services có mặt trên mọi Android.** Ví dụ dưới đây dùng **Play services Location** vì có FusedLocationProviderClient; nếu sản phẩm phát hành trên thiết bị không có Play services, thiết kế adapter khác bằng **Android LocationManager** và test thực tế trên nhóm máy đó.

### 8.1. Sử dụng last-known chỉ khi contract cho phép

Nếu preview bản đồ chấp nhận age ≤120 giây và accuracy ≤500m, có thể thử cached location trước rồi yêu cầu one-shot nếu không đạt. Nhưng logic phải kiểm **timestamp/accuracy**, không chỉ kiểm **location != null**.

### 8.2. getCurrentLocation không phải GPS trực tiếp

Fused provider có thể phối hợp dữ liệu GNSS, Wi-Fi, cell và các nguồn khác tùy môi trường. Một lời gọi **PRIORITY_HIGH_ACCURACY** là yêu cầu mức chất lượng, không điều khiển chính xác chip nào sẽ bật hoặc cam kết fix sẽ đạt 10m.

## 9. Android: lấy một vị trí với CurrentLocationRequest

Đối với thao tác ghim biên bản, ưu tiên **getCurrentLocation** thay vì đăng ký continuous rồi tự dừng sau fix đầu tiên. **CurrentLocationRequest** cho cấu hình quality, granularity, max age của cache có thể chấp nhận và duration. Trong ví dụ, **15 giây** là max age và **12 giây** là giới hạn chờ minh họa.

~~~kotlin
import android.annotation.SuppressLint
import android.content.Context
import android.location.Location
import com.google.android.gms.location.CurrentLocationRequest
import com.google.android.gms.location.FusedLocationProviderClient
import com.google.android.gms.location.Granularity
import com.google.android.gms.location.Priority
import com.google.android.gms.tasks.CancellationTokenSource

sealed interface SingleFixOutcome {
    data class Received(val location: Location) : SingleFixOutcome
    data object NoFixWithinLimit : SingleFixOutcome
    data class Failed(val reason: String) : SingleFixOutcome
}

class AndroidOneShotReader(
    private val appContext: Context,
    private val client: FusedLocationProviderClient
) {
    @SuppressLint("MissingPermission") // Chỉ gọi sau runtime gate.
    fun request(
        onOutcome: (SingleFixOutcome) -> Unit
    ): CancellationTokenSource {
        check(readLocationGrant(appContext).let { it.coarse || it.fine }) {
            "Location permission missing: call permission flow first"
        }
        val source = CancellationTokenSource()
        val request = CurrentLocationRequest.Builder()
            .setPriority(Priority.PRIORITY_BALANCED_POWER_ACCURACY)
            .setGranularity(Granularity.GRANULARITY_PERMISSION_LEVEL)
            .setMaxUpdateAgeMillis(15_000L)
            .setDurationMillis(12_000L)
            .build()

        try {
            client.getCurrentLocation(request, source.token)
                .addOnSuccessListener { location ->
                    onOutcome(
                        if (location != null) {
                            SingleFixOutcome.Received(location)
                        } else {
                            SingleFixOutcome.NoFixWithinLimit
                        }
                    )
                }
                .addOnFailureListener { error ->
                    onOutcome(
                        SingleFixOutcome.Failed(
                            error.javaClass.simpleName
                        )
                    )
                }
        } catch (error: SecurityException) {
            onOutcome(SingleFixOutcome.Failed("PERMISSION_CHANGED"))
        }
        return source
    }
}
~~~

**Điều kiện của snippet:** dependency Google Play services Location đã được cài, app đã check provider và permission, callback được gắn **requestID/session** ở presentation. Token trả về cho phép caller gọi **source.cancel()** khi user rời màn hoặc hủy. **SuccessListener có thể nhận null**, không được gọi null là vị trí (0,0) hay cho rằng đã lấy fix thành công.

### 9.1. Một request lấy current có thể dùng cache được chấp nhận

**setMaxUpdateAgeMillis(15_000)** cho phép một location gần đây đáp ứng ngưỡng cache của request. Nếu nghiệp vụ thực sự cần fix mới phát sinh sau khi user bấm nút, xem xét **max age = 0** và chính sách timeout; kể cả vậy, kiểm age/accuracy của giá trị cuối trước khi commit.

### 9.2. Duration không phải bảo đảm kết quả

Khi hết giới hạn chờ, Fused provider có thể trả **null**. Thiết bị trong nhà, tiết kiệm pin, network yếu hoặc quyền approximate có thể không đạt ngưỡng desired accuracy. Hiển thị **“Chưa lấy được vị trí phù hợp”**, có retry/fallback, không tự gia hạn stream vô hạn.

### 9.3. Hủy ở tầng UI

Một request còn chờ phải được hủy khi màn đã đóng/phiên đã đổi. Hủy token không chứng minh callback cũ không thể chạy; tầng nhận outcome phải **kiểm requestID, màn hình và sessionGeneration** trước khi cập nhật UI hay DB. Sau khi fix thành công, one-shot không cần một continuous listener bị bỏ quên.

## 10. Android: nhận vị trí liên tục bằng LocationRequest

Khi user chọn **Bắt đầu hành trình**, request theo dõi có thể cân bằng pin bằng **interval, fastest interval, distance filter, max batching delay, granularity**. Ví dụ giả định: mong muốn khoảng **10 giây**, giới hạn callback nhanh nhất khoảng **5 giây** theo API, di chuyển ít nhất **20m** giữa các lần cập nhật và cho phép batching đến **20 giây** nếu UX chịu được.

~~~kotlin
import android.annotation.SuppressLint
import android.content.Context
import android.os.Looper
import com.google.android.gms.location.FusedLocationProviderClient
import com.google.android.gms.location.Granularity
import com.google.android.gms.location.LocationCallback
import com.google.android.gms.location.LocationRequest
import com.google.android.gms.location.LocationResult
import com.google.android.gms.location.Priority

class AndroidTrackReader(
    private val appContext: Context,
    private val client: FusedLocationProviderClient
) {
    private var callback: LocationCallback? = null

    @SuppressLint("MissingPermission") // Caller đảm bảo quyền.
    fun start(onLocations: (List<android.location.Location>) -> Unit) {
        if (callback != null) return
        require(readLocationGrant(appContext).let { it.coarse || it.fine }) {
            "Foreground location permission required"
        }
        val request = LocationRequest.Builder(
            Priority.PRIORITY_BALANCED_POWER_ACCURACY,
            10_000L
        )
            .setMinUpdateIntervalMillis(5_000L)
            .setMinUpdateDistanceMeters(20f)
            .setMaxUpdateDelayMillis(20_000L)
            .setGranularity(Granularity.GRANULARITY_PERMISSION_LEVEL)
            .build()

        val receiver = object : LocationCallback() {
            override fun onLocationResult(result: LocationResult) {
                onLocations(result.locations)
            }
        }
        callback = receiver
        try {
            client.requestLocationUpdates(
                request, receiver, Looper.getMainLooper()
            ).addOnFailureListener {
                if (callback === receiver) {
                    callback = null
                    client.removeLocationUpdates(receiver)
                }
            }
        } catch (error: SecurityException) {
            callback = null
            client.removeLocationUpdates(receiver)
        }
    }

    fun stop() {
        val old = callback ?: return
        callback = null
        client.removeLocationUpdates(old)
    }
}
~~~

**Đây là code trình bày cấu hình và cleanup**, chưa có state/error callback đầy đủ: khi đăng ký thất bại, tầng sản phẩm cần phát trạng thái Failed, không chỉ xóa callback. Trong production, callback có thể được gọi sau stop; owner phải kiểm **session generation/trackingSessionID** trước khi ghi điểm. Đăng ký nên theo event user và một owner duy nhất; không tự gọi start trên mỗi lần Compose recomposition.

### 10.1. Interval là mục tiêu, không phải đồng hồ cứng

**setIntervalMillis(10_000)** không cam kết cứ 10 giây nhận một fix. Với quyền coarse, hệ thống có thể giảm tần suất/độ chính xác; chế độ tiết kiệm pin, giới hạn nền và khả năng provider còn ảnh hưởng. Nếu cần đảm bảo an toàn đúng từng giây, location OS thông thường **không đủ làm cơ chế thời gian thực cứng**.

### 10.2. Min distance là filter, không phải phép chứng minh đã đứng yên

**setMinUpdateDistanceMeters(20f)** giảm những cập nhật nhỏ; người dùng không nhận callback có thể vì **đứng yên, chưa có fix, app bị throttle hoặc quyền/dịch vụ thay đổi**. Không kết luận “không di chuyển” chỉ từ việc thiếu event.

### 10.3. Batching có thể làm điểm tới không đúng thứ tự callback

Khi bật max update delay, hệ thống có thể giao một batch gồm nhiều location. **Dùng timestamp đo để sắp/ghi tuyến**, lọc duplicate và kiểm sample có thuộc phiên hiện hành hay không. Không dùng thứ tự nhận callback như thứ tự thời gian hành trình khi có batching hoặc nhiều nguồn.

### 10.4. removeLocationUpdates là bắt buộc

Khi user Dừng, app chuyển account, route owner bị hủy hoặc lifecycle policy yêu cầu stop, gọi **removeLocationUpdates(callback)**. Điều này cần được test bằng spy/fake; đừng đợi OS tự dừng hoặc cho rằng GC của ViewModel sẽ xóa listener.

## 11. Android không có Play services: LocationManager là phương án gốc

Nếu sản phẩm phục vụ thiết bị không có Google Play services, thiết kế **PlatformLocationSource** dùng Android framework. **LocationManager** có API single-shot mới trên Android 11/API 30 trở lên, cùng các cơ chế location listener và provider khác cho phiên bản cũ.

~~~kotlin
import android.Manifest
import android.content.Context
import android.content.pm.PackageManager
import android.location.LocationManager
import android.os.Build
import android.os.CancellationSignal
import androidx.core.content.ContextCompat

fun requestOneFixFromFramework(
    context: Context,
    onResult: (android.location.Location?) -> Unit
): CancellationSignal? {
    if (Build.VERSION.SDK_INT < Build.VERSION_CODES.R) {
        // Dùng adapter tương thích được test cho API cũ.
        return null
    }
    val grant = readLocationGrant(context)
    if (!grant.coarse && !grant.fine) return null

    val manager = context.getSystemService(
        Context.LOCATION_SERVICE
    ) as LocationManager
    val provider = when {
        manager.isProviderEnabled(LocationManager.NETWORK_PROVIDER) ->
            LocationManager.NETWORK_PROVIDER
        manager.isProviderEnabled(LocationManager.GPS_PROVIDER) ->
            LocationManager.GPS_PROVIDER
        else -> return null
    }
    val cancellation = CancellationSignal()
    try {
        manager.getCurrentLocation(
            provider,
            cancellation,
            ContextCompat.getMainExecutor(context)
        ) { location -> onResult(location) }
    } catch (error: SecurityException) {
        return null
    }
    return cancellation
}
~~~

**Chỉ là minh họa adapter**, không phải chiến lược chọn provider tối ưu: NETWORK_PROVIDER và GPS_PROVIDER có điều kiện quyền/độ chính xác khác nhau; cần kiểm riêng theo API, model và policy. Các hàm getCurrentLocation có thể trả null; caller phải phân biệt **API unsupported/provider disabled/permission denied/no fix** thay vì gộp mọi null vào một thông báo.

### 11.1. API cũ cần compatibility, không gọi API mới không guard

Với Android dưới API 30, có thể dùng **LocationManagerCompat** và API được AndroidX hỗ trợ theo phiên bản, hoặc listener giới hạn thời gian có cleanup. Không chỉ dùng @RequiresApi annotation để làm một phương thức mới xuất hiện trên OS cũ.

### 11.2. Tách interface để test và lựa chọn provider

~~~text
interface LocationSource:
    requestSingleFix(quality, timeout, requestID) -> cancellable result
    startTracking(config, sessionID) -> stream + stop handle

Implementation:
    GooglePlayFusedSource
    AndroidFrameworkSource
    AppleCoreLocationSource
    FakeLocationSource
~~~

Tránh để tầng UI phân nhánh **“có Google Play services?”** ở nhiều màn. Một adapter tập trung có thể công bố giới hạn/khả năng thực, còn decision policy vẫn quyết định one-shot hay continuous.

## 12. Android: đo tuổi fix bằng đồng hồ đơn điệu

**Location.time** là mốc giờ theo wall-clock; thời gian hệ thống có thể đổi khi người dùng chỉnh giờ hoặc mạng đồng bộ thời gian. Trên Android, **elapsedRealtimeNanos** hữu ích để đo **độ tuổi fix trong cùng chu kỳ boot**, vì dùng đồng hồ đơn điệu.

~~~kotlin
import android.location.Location
import android.os.SystemClock
import java.util.concurrent.TimeUnit

data class FixValidation(
    val acceptable: Boolean,
    val reason: String,
    val ageMillis: Long?
)

fun checkOneShotFix(
    location: Location?,
    maxAgeMillis: Long,
    maxAccuracyMeters: Float
): FixValidation {
    if (location == null) {
        return FixValidation(false, "NO_FIX", null)
    }
    if (!location.hasAccuracy() ||
        !location.accuracy.isFinite() ||
        location.accuracy < 0f
    ) {
        return FixValidation(false, "ACCURACY_UNKNOWN", null)
    }
    val nowNanos = SystemClock.elapsedRealtimeNanos()
    val measuredNanos = location.elapsedRealtimeNanos
    val ageNanos = nowNanos - measuredNanos
    if (ageNanos < 0L) {
        return FixValidation(false, "INVALID_MONOTONIC_AGE", null)
    }
    val ageMillis = TimeUnit.NANOSECONDS.toMillis(ageNanos)
    if (ageMillis > maxAgeMillis) {
        return FixValidation(false, "STALE_FIX", ageMillis)
    }
    if (location.accuracy > maxAccuracyMeters) {
        return FixValidation(false, "INSUFFICIENT_ACCURACY", ageMillis)
    }
    return FixValidation(true, "ACCEPTED", ageMillis)
}
~~~

**Dữ liệu từ provider phải được kiểm tính hợp lệ theo SDK và nguồn.** Snippet tập trung vào thời gian/accuracy; với sản phẩm còn cần validate **tọa độ trong phạm vi, sample thuộc phiên, mock policy nếu có, nguồn dữ liệu và thời gian so với deadline**. Một age âm không được tự đổi thành 0. Đối với iOS, kiểm timestamp bằng Date với giới hạn cho phép; không giả có một elapsedRealtimeNanos tương đương trực tiếp trên CLLocation.

### 12.1. Kiểm location khác null nhưng không có fix hợp lệ

Một location có latitude/longitude hợp lệ nhưng accuracy quá lớn hoặc timestamp cũ vẫn **không được gắn vào biên bản** nếu không đạt contract. Với preview bản đồ độ chính xác rộng có thể đủ; caller phải truyền đúng ngưỡng của **mục đích**, không dùng một hằng số toàn ứng dụng.

### 12.2. Mốc nhận không thay mốc đo

Trong tracking, có thể nhận batch bốn location cùng lúc, nhưng mỗi điểm có measuredAt riêng. Để tính tuyến theo thời gian, dùng **measuredAt**, không dùng thời gian callback cho cả bốn. Khi xác định “điểm live hiện tại”, kiểm age tại lúc hiển thị.

## 13. Android: lifecycle owner của theo dõi liên tục

Một stream định vị không được sống vô chủ. Cần **TrackingSession** có start/stop rõ, lưu session ID, trạng thái và lý do stop; ViewModel/Service tạo hoặc điều khiển owner phù hợp use case.

~~~mermaid
stateDiagram-v2
    [*] --> Idle
    Idle --> Checking: User taps Start
    Checking --> NeedPermission: Missing grant
    Checking --> NeedsService: Location disabled
    Checking --> Tracking: Permission/service OK, request registered
    NeedPermission --> Checking: User grants
    NeedsService --> Checking: Settings return
    Tracking --> Paused: User pauses or policy requires
    Paused --> Tracking: User resumes and checks again
    Tracking --> Stopped: User taps Stop
    Tracking --> Stopped: Permission revoked/session invalid
    Tracking --> Error: Provider/register failure
    Error --> Checking: Explicit retry
    Stopped --> [*]
~~~

### 13.1. Compose và Fragment

Đối với stream chỉ phục vụ màn hình, **Fragment viewLifecycleOwner + repeatOnLifecycle** hoặc Compose lifecycle-aware collector giúp tránh cập nhật View đã bị hủy. Khi View mất hiệu lực, gọi stop/cleanup từ owner thích hợp. Không gọi **startTracking** trong body Composable: mỗi recomposition có thể tạo đăng ký mới, trừ khi domain coordinator chặn một cách có chủ ý.

### 13.2. ViewModelScope không bảo đảm hệ thống tiếp tục ghi tuyến ở nền

ViewModel có thể tồn tại qua rotation nhưng **không sống qua process death**. Nếu user chỉ ghi tuyến khi nhìn màn, dừng khi rời màn là phương án đơn giản. Nếu thật sự cần tiếp tục khi app ở nền, cần một thiết kế background tracking có notification/quyền OS, persistence và recovery; không nhầm một coroutine sống trong ViewModel với một foreground service được hệ thống cho phép.

### 13.3. Lưu route offline

Đối với hành trình đã được user cho phép ghi, lưu sample theo **trackingSessionID, sequence/time, lat/lon, accuracy, provider/source, receivedAt** trong local database. Kiểm duplicate và điểm đến muộn trước khi nối đường. Chỉ sync server khi có mục đích và permission/chính sách phù hợp; không upload raw location liên tục nếu nghiệp vụ chỉ cần một tổng độ dài.

## 14. Android background: không suy ra “có continuous” là “được theo dõi nền”

Android có chính sách riêng cho location trong background, thay đổi theo phiên bản OS/target SDK; từ Android 10 có **ACCESS_BACKGROUND_LOCATION** khi cần truy cập vị trí ngoài phạm vi foreground được phép. Trên Android mới, các quy tắc foreground service và service type location cũng rất quan trọng.

| Tình huống | Giải pháp cần xem xét |
|---|---|
| Màn bản đồ đang mở, user quan sát dấu chấm | Foreground location, stop khi màn không cần. |
| User chủ động ghi tuyến và muốn tiếp tục khi khóa màn | Xem chính sách foreground service location, quyền và notification phù hợp; không hứa vô hạn. |
| Theo dõi thụ động mọi lúc không có nhiệm vụ rõ | Tránh làm mặc định; cân nhắc geofence/sự kiện ít dữ liệu hơn. |
| Chạy job định kỳ lấy vị trí bằng WorkManager | WorkManager **không tự cấp** quyền background location hay cho phép polling chính xác từng phút. |
| Người dùng chỉ cấp approximate | Tính năng nền cũng phải tôn trọng phạm vi approximate; không tự “nâng” lên precise. |

### 14.1. Foreground service không phải đường vòng quyền riêng tư

Không biến service thành một cách lách lựa chọn của user. Việc khởi tạo location foreground service từ background có hạn chế phiên bản; có thể cần loại service đúng trong manifest, notification và điều kiện được OS phép chạy. Thiết kế chỉ dùng khi **tính năng cốt lõi, người dùng hiểu đang tracking, có nút dừng và chính sách store phù hợp**.

### 14.2. Nếu user dừng giữa hành trình

Stop không chỉ tắt marker chuyển động; cần **removeLocationUpdates, hủy tác vụ hậu xử lý, commit điểm hợp lệ đã nhận, ngăn callback cũ ghi tiếp** và cập nhật trạng thái phiên. Một điểm đã queue trước khi stop có thể đến muộn: kiểm **trackingSessionID và active flag** trước DB write.

### 14.3. Khi app bị kill

Đừng tự hứa liên tục không gián đoạn nếu OS có thể terminate process, người dùng tắt quyền hoặc thiết bị không có fix. Route có thể có **gaps**, cần ghi nhận và hiển thị rõ; không tự nối một đoạn thẳng như bằng chứng người dùng đã đi đúng đường đó.

## 15. iOS Core Location: chọn API theo số lần cập nhật

**CLLocationManager** cung cấp các API khác nhau cho một lần và liên tục:

| API | Dùng khi | Lifecycle |
|---|---|---|
| **requestLocation()** | Cần một location fix mới theo desiredAccuracy | Hệ thống tự kết thúc yêu cầu sau một kết quả hoặc lỗi; caller có thể cancel bằng stopUpdatingLocation. |
| **startUpdatingLocation()** | Cần chuỗi vị trí trong một phiên UI/tracking | **Phải gọi stopUpdatingLocation()** khi không còn cần. |
| **startMonitoringSignificantLocationChanges()** | Cần sự kiện thay đổi vị trí đáng kể, với semantics riêng | Dừng bằng stopMonitoringSignificantLocationChanges; không thay tuyến chi tiết. |
| **Region/visit monitoring** | Cần sự kiện vào/ra khu vực hoặc thăm địa điểm | Theo giới hạn thiết bị, quyền OS và cấu hình app. |

Không gọi **startUpdatingLocation()** chỉ để lấy fix đầu rồi hy vọng delegate sẽ tự ngừng. Apple khuyến nghị dùng **requestLocation()** khi không cần để location services tiếp tục chạy; request sẽ thông báo delegate và tự dừng phần cập nhật liên quan sau khi hoàn tất.

### 15.1. desiredAccuracy không phải quyền precise

**manager.desiredAccuracy** mô tả độ chính xác mục tiêu theo Core Location. Trên iOS hỗ trợ **Reduced Accuracy**, nếu user đã chọn approximate, đặt **kCLLocationAccuracyBest** cũng không giúp app nhận precise location ngoài phạm vi đã cấp.

### 15.2. distanceFilter không phải timer

**distanceFilter=20** cho biết quan tâm thay đổi khoảng 20m, **không phải đòi callback 20 giây/lần**. Core Location không hứa một số event cố định; tốc độ thực còn phụ thuộc di chuyển, nguồn vị trí, quyền và chính sách nền.

## 16. iOS: Info.plist và permission đúng theo mục tiêu

Với ứng dụng chỉ lấy vị trí trong lúc dùng, khai báo **NSLocationWhenInUseUsageDescription** và xin quyền **requestWhenInUseAuthorization()** tại thời điểm người dùng cần tính năng. Nếu dự án muốn tracking khi không còn foreground, đánh giá thêm chính sách Always, background mode, lý do và các quyền/entitlement tương ứng.

~~~xml
<key>NSLocationWhenInUseUsageDescription</key>
<string>Cho phép gắn vị trí vào biên bản hoặc xem hành trình khi bạn chọn.</string>
~~~

**Ví dụ chỉ là đoạn Info.plist**. Khi tính năng không cần exact location, cho phép người dùng giữ reduced accuracy; khi nghiệp vụ không thể tiếp tục với reduced, giải thích rồi xem xét **requestTemporaryFullAccuracyAuthorization(withPurposeKey:)** và cấu hình **NSLocationTemporaryUsageDescriptionDictionary** theo phiên bản iOS áp dụng. Không xin Always chỉ vì có startUpdatingLocation.

### 16.1. Bốn nhóm authorization cần phân biệt

- **notDetermined:** chưa quyết định; có thể gọi requestWhenInUseAuthorization đúng ngữ cảnh.
- **authorizedWhenInUse:** được dùng khi app ở trạng thái in use theo OS và chính sách tính năng; không mặc định truy cập nền tùy ý.
- **authorizedAlways:** rộng hơn nhưng vẫn chịu giới hạn background/precision và quyền riêng tư.
- **denied/restricted:** không được truy cập; hướng dẫn Settings hoặc fallback phù hợp, không lặp system prompt vô nghĩa.

### 16.2. Authorization và Location Services là hai điều kiện

~~~swift
import CoreLocation
import Foundation

enum IOSLocationPreflight {
    case servicesDisabled
    case permissionNotDetermined
    case permissionDeniedOrRestricted
    case readyToAttempt(isFullAccuracy: Bool)
}

func inspectLocation(
    manager: CLLocationManager
) -> IOSLocationPreflight {
    guard CLLocationManager.locationServicesEnabled() else {
        return .servicesDisabled
    }
    switch manager.authorizationStatus {
    case .notDetermined:
        return .permissionNotDetermined
    case .denied, .restricted:
        return .permissionDeniedOrRestricted
    case .authorizedWhenInUse, .authorizedAlways:
        return .readyToAttempt(
            isFullAccuracy: manager.accuracyAuthorization == .fullAccuracy
        )
    @unknown default:
        return .permissionDeniedOrRestricted
    }
}
~~~

**Điều kiện:** ví dụ dùng các API accuracyAuthorization cho deployment target iOS tương thích (iOS 14+). Trên hệ cũ cần availability guard/adapter khác. Tránh gọi kiểm dịch vụ đồng bộ liên tục trong SwiftUI body vì nó không phải một phép đọc thuần không tốn chi phí; đánh giá qua coordinator khi người dùng cần tính năng hoặc authorization thay đổi.

### 16.3. Permission đổi trong lúc yêu cầu đang chạy

Khi user vào Settings hoặc chính sách hạn chế thay đổi, **locationManagerDidChangeAuthorization** giúp tái đánh giá. Mọi request đang chờ phải nhận một trạng thái hợp lý; không coi error do mất quyền là NoFix hay tự tạo tọa độ (0,0).

## 17. iOS: một operation một lần với requestLocation()

Ví dụ sau là **đối tượng one-shot dùng một lần cho mỗi request**, để late delegate event của request cũ không vô tình cập nhật operation mới. Owner bên ngoài giữ reference đến object khi đang active và giải phóng sau khi có completion/cancel.

~~~swift
import CoreLocation
import Foundation

@MainActor
final class IOSOneShotOperation: NSObject, CLLocationManagerDelegate {
    private let manager = CLLocationManager()
    private var active = false
    private var used = false
    private var onFinish: ((Result<CLLocation, Error>) -> Void)?

    func start(
        accuracy: CLLocationAccuracy,
        completion: @escaping (Result<CLLocation, Error>) -> Void
    ) {
        precondition(!used, "Create one operation per request")
        used = true
        onFinish = completion
        manager.delegate = self
        manager.desiredAccuracy = accuracy
        active = true

        // Caller đã xử lý WhenInUse permission ở preflight.
        manager.requestLocation()
    }

    func cancel() {
        guard active else { return }
        active = false
        manager.stopUpdatingLocation()
        manager.delegate = nil
        onFinish = nil
    }

    func locationManager(
        _ manager: CLLocationManager,
        didUpdateLocations locations: [CLLocation]
    ) {
        guard active else { return }
        guard let newest = locations.last else { return }
        complete(.success(newest))
    }

    func locationManager(
        _ manager: CLLocationManager,
        didFailWithError error: Error
    ) {
        guard active else { return }
        complete(.failure(error))
    }

    private func complete(_ result: Result<CLLocation, Error>) {
        guard active else { return }
        active = false
        manager.delegate = nil
        let callback = onFinish
        onFinish = nil
        callback?(result)
    }
}
~~~

**Tính chất chính:** một lần start, delegate chỉ nhận fix/lỗi cho operation đó và không tái sử dụng object sau cancel. **requestLocation() đã có semantics tự dừng** khi hoàn tất; phần cancel chủ động gọi **stopUpdatingLocation()** để hủy yêu cầu còn chờ theo Core Location. Nếu app cần deadline riêng ngoài timeout OS, sử dụng chủ sở hữu có timer/Task cancellation với request identity và cleanup. Snippet chưa yêu cầu quyền, chưa validate sample hoặc lưu biên bản: caller phải làm các bước đó.

### 17.1. Vì sao callback không nên tự coi đã thành công?

Ngay cả khi didUpdateLocations được gọi, **horizontalAccuracy** có thể lớn hơn ngưỡng của ghim biên bản hoặc timestamp đã cũ. Tầng **validateFix** đánh giá trước khi phát Ready. Nếu không đạt, có thể báo **AccuracyNotMet** hoặc đề xuất retry; không biến requestLocation thành tracking vô hạn để săn một điểm đẹp hơn.

### 17.2. Core Location có thể trả một fix kém chính xác hơn yêu cầu

Theo tài liệu Apple, nếu chờ desired accuracy quá lâu, Core Location có thể trả location kém chính xác hơn thay vì luôn báo lỗi. Vì vậy **kiểm accuracy sau callback** là bắt buộc với các tác vụ có ngưỡng chất lượng; desiredAccuracy chỉ là mục tiêu cho framework.

## 18. iOS: theo dõi liên tục với startUpdatingLocation()

Đây là object riêng cho phiên tracking, có **start/stop** và onLocations. **Không dùng cùng đối tượng IOSOneShotOperation đang chờ** để chuyển sang streaming mà thiếu state machine; Core Location có semantics khi gọi startUpdatingLocation trong lúc one-shot đang chờ.

~~~swift
import CoreLocation
import Foundation

@MainActor
final class IOSTrackOperation: NSObject, CLLocationManagerDelegate {
    private let manager = CLLocationManager()
    private(set) var tracking = false
    var onLocations: (([CLLocation]) -> Void)?
    var onError: ((Error) -> Void)?

    override init() {
        super.init()
        manager.delegate = self
    }

    func start() {
        guard !tracking else { return }
        // Permission và service đã được kiểm trước khi gọi.
        manager.desiredAccuracy = kCLLocationAccuracyHundredMeters
        manager.distanceFilter = 20
        manager.activityType = .other
        manager.pausesLocationUpdatesAutomatically = true
        manager.allowsBackgroundLocationUpdates = false
        tracking = true
        manager.startUpdatingLocation()
    }

    func stop() {
        guard tracking else { return }
        tracking = false
        manager.stopUpdatingLocation()
    }

    func locationManager(
        _ manager: CLLocationManager,
        didUpdateLocations locations: [CLLocation]
    ) {
        guard tracking else { return }
        onLocations?(locations)
    }

    func locationManager(
        _ manager: CLLocationManager,
        didFailWithError error: Error
    ) {
        guard tracking else { return }
        onError?(error)
    }
}
~~~

**Cấu hình là gợi ý học tập**, không phải ngưỡng tối ưu cho mọi hành trình. **desiredAccuracy=kCLLocationAccuracyHundredMeters** có thể quá rộng cho hướng dẫn rẽ chi tiết, nhưng phù hợp hơn một số tác vụ giám sát thô tiết kiệm pin. Nếu sản phẩm cần precise, điều chỉnh theo user authorization, cân nhắc việc tăng pin và thời gian fix. Một error tạm thời như không xác định vị trí có thể xuất hiện trong phiên; policy phải quyết định retry, pause hay stop.

### 18.1. Đừng cho rằng callback luôn là một phần tử

Delegate **didUpdateLocations** nhận mảng **[CLLocation]**, có thể chứa nhiều điểm. Phân loại chất lượng, sắp/thử theo timestamp khi cần và kiểm sample trùng; không chỉ lấy locations.first rồi vứt phần còn lại nếu mục tiêu là vẽ tuyến.

### 18.2. Stop phải gắn với user intent

Khi user bấm Dừng, call **stopUpdatingLocation**, kết thúc phiên tracking, persist điểm hợp lệ và khóa không nhận late callbacks. Nếu user bật lại, nên có **trackingSessionID mới** để không lẫn điểm cuối phiên trước với phiên sau. Có thể tạo IOSTrackOperation mới hoặc giữ object với generation/route guard nghiêm ngặt.

### 18.3. Không đặt start trong SwiftUI body

Một View có thể được tính body nhiều lần do state thay đổi. Tạo/điều khiển operation từ **ObservableObject/ViewModel** theo action và scene lifecycle; **onAppear không tự chứng minh user đã bật tracking**. Nếu user đã bấm Start, lưu trạng thái intent phù hợp trước navigation để không mở/đóng stream bất ngờ.

## 19. iOS: kiểm tuổi, accuracy và tọa độ CLLocation

Trên iOS, **CLLocation.timestamp** là Date ghi thời điểm đo, **horizontalAccuracy** là mét theo contract Core Location; **accuracy âm** là tín hiệu vị trí không có độ chính xác hợp lệ. Dữ liệu có thể đến muộn hoặc có độ chính xác không đáp ứng tác vụ.

~~~swift
import CoreLocation
import Foundation

enum IOSFixVerdict: Equatable {
    case accepted(ageSeconds: TimeInterval)
    case noFix
    case invalidCoordinate
    case invalidAccuracy
    case invalidTimestamp
    case tooOld
    case tooImprecise
}

func validateIOSFix(
    _ location: CLLocation?,
    now: Date,
    maxAgeSeconds: TimeInterval,
    maxAccuracyMeters: CLLocationAccuracy
) -> IOSFixVerdict {
    guard let fix = location else { return .noFix }
    guard CLLocationCoordinate2DIsValid(fix.coordinate) else {
        return .invalidCoordinate
    }
    guard fix.horizontalAccuracy.isFinite,
          fix.horizontalAccuracy >= 0 else {
        return .invalidAccuracy
    }
    let age = now.timeIntervalSince(fix.timestamp)
    // Cho sai lệch đồng hồ tương lai tối đa 1s trong ví dụ.
    guard age >= -1 else { return .invalidTimestamp }
    guard age <= maxAgeSeconds else { return .tooOld }
    guard fix.horizontalAccuracy <= maxAccuracyMeters else {
        return .tooImprecise
    }
    return .accepted(ageSeconds: max(0, age))
}
~~~

Ví dụ gọi **validateIOSFix(location, now: Date(), maxAgeSeconds: 15, maxAccuracyMeters: 50)** dùng cùng ngưỡng giả định như thao tác ghim biên bản. Một fix **11 giây, 48m** được chấp nhận bởi hàm này; **45 giây, 12m** bị từ chối do cũ. Nếu hệ thống đặt reduced accuracy, một fix có thể có sai số rất rộng dù app đặt desiredAccuracy tốt hơn.

### 19.1. Timestamp tương lai cần policy riêng

Một chút sai lệch thời gian có thể do phép đo/đồng hồ; nhưng fix có timestamp tương lai xa không nên được tự gắn “vừa đo” hay sửa bằng Date() rồi dùng. Ngưỡng **-1 giây** ở ví dụ chỉ là guard minh họa, không phải mặc định chuẩn cho mọi provider.

### 19.2. Không lọc nhầm tọa độ xấp xỉ thành denied

Một vị trí ước lượng rộng dưới Reduced Accuracy là dữ liệu **có quyền nhưng chưa đủ chất lượng** cho ghim biên bản; khác với **permission denied** hoặc **location service off**. UI có thể cho phép người dùng đặt điểm thủ công nếu hợp nghiệp vụ.

## 20. iOS background: mode/location authorization cần thiết kế riêng

**startUpdatingLocation** khi app foreground không tự bảo đảm nhận callback liên tục khi iOS suspend hay terminate app. Nếu sản phẩm thực sự có background route tracking, cần xem xét **Background Modes: Location updates**, mô tả quyền, hệ thống hiển thị chỉ báo vị trí, **allowsBackgroundLocationUpdates** và lựa chọn WhenInUse/Always theo tình huống OS.

| Tình huống | Cách tiếp cận |
|---|---|
| Ghim vị trí một lần khi bấm nút | **requestLocation** khi app đang được dùng; không cần background mode. |
| Di chuyển dấu chấm trên màn bản đồ | **startUpdatingLocation** trong phiên UI; stop khi kết thúc. |
| Ghi hành trình khi người dùng khóa màn | Chỉ triển khai khi use case rõ và thỏa cấu hình/quyền background iOS; quản lý chỉ báo và nút Stop. |
| Chỉ cần biết người dùng đến vùng | Đánh giá region/significant-change/visit monitoring trước khi yêu cầu stream liên tục. |
| App bị hệ thống chấm dứt | Không giả có chuỗi vị trí liên tục nếu OS dừng delivery; lưu gap và khôi phục theo contract. |

### 20.1. Không bật allowsBackgroundLocationUpdates tùy tiện

Giá trị **false** trong ví dụ mục 18 có chủ ý: tracking chỉ khi UI phục vụ tác vụ. Nếu đổi thành true trong một ứng dụng sản xuất, cần cấu hình capability/Info.plist, kiểm quyền OS, xét chính sách App Store và giải thích minh bạch cho user. Nó không tự cho phép app truy cập vị trí khi người dùng từ chối.

### 20.2. Tự động pause có ý nghĩa tiết kiệm pin

**pausesLocationUpdatesAutomatically** và **activityType** cho phép Core Location tối ưu phần cứng khi hợp lý. Tuy nhiên, pause có thể tạo khoảng trống đối với route; app phải nghe thông báo trạng thái và phản ánh gap, không kéo một đường thẳng rồi coi người dùng đã đi qua mọi tọa độ trung gian.

### 20.3. Temporary full accuracy không phải quyền vĩnh viễn

Nếu user đang dùng reduced accuracy nhưng tại một bước cần precise, iOS có API yêu cầu độ chính xác đầy đủ tạm thời với **purpose key** phù hợp. Không lặp request vô hạn hay giả yêu cầu thành công chỉ vì callback không báo lỗi; phải đọc lại **accuracyAuthorization** và kiểm accuracy của fix.

## 21. So sánh cách map business intent sang API native

| Ý định | Android có Play services | iOS Core Location |
|---|---|---|
| Hiển thị một cached pin sơ bộ | getLastLocation + validate age/accuracy | Last known đã giữ trong app hoặc nguồn được phép; validate timestamp/accuracy, không mặc định có cache API giống Android. |
| Gắn một tọa độ mới vào biên bản | **getCurrentLocation(CurrentLocationRequest)** | **requestLocation()** |
| Ghi nhiều điểm khi user bật tracking | **requestLocationUpdates(LocationRequest)** | **startUpdatingLocation()** |
| Kết thúc tracking | **removeLocationUpdates(callback)** | **stopUpdatingLocation()** |
| Hủy one-shot đang chờ | **CancellationTokenSource.cancel()** | **stopUpdatingLocation()** trên manager của request |
| Chỉ cần trigger vùng | Geofencing API nếu phù hợp | Region/CLMonitor/significant-change tùy phiên bản |
| Đọc một độ chính xác cao hơn | Priority, granularity, permission và validate fix | desiredAccuracy, accuracyAuthorization và validate fix |
| Theo dõi nền | Quyền/background/foreground service policy | Background location modes/authorization/OS lifecycle |

**API mapping là quyết định kỹ thuật, không thay thế contract nghiệp vụ.** Một ứng dụng đa nền tảng có thể chia sẻ mô hình **OneShot/Tracking** và validation logic, nhưng adapter/permission/lifecycle phải trung thực với hệ điều hành.

## 22. Thiết kế trạng thái màn hình không nhập nhằng

Tránh trạng thái như **location = null** dùng cho mọi trường hợp. Nó không cho biết user đang chờ, bị từ chối quyền hay đã timeout.

~~~text
LocationUiState:
  Idle
  NeedsPermission(requiredPrecision)
  ServiceDisabled
  OneShotLoading(requestID, startedAt, deadline)
  OneShotReady(requestID, fix, age, accuracy)
  OneShotFailed(requestID, reason, canRetry)
  Tracking(sessionID, acceptedPoints, latestFix, lastFixAge)
  TrackingPaused(sessionID, reason)
  TrackingStopped(sessionID, savedPointCount, endedAt)
  Unsupported(reason)
~~~

### 22.1. Chỉ commit khi outcome của request còn hiện hành

Một request R1 để ghim vào biên bản A đang chờ; user chuyển sang biên bản B và bắt đầu R2. Kết quả R1 đến muộn không được gắn tọa độ A vào B. Tầng state/repository kiểm **owner, formID, requestID, session generation** tại lúc commit, không chỉ lúc bắt đầu API.

### 22.2. Một callback tracking cũ không mở lại phiên đã Stop

Khi user stop phiên T1 rồi start T2, callback của T1 có thể đã queue. Không chỉ so màn đang là Tracking; phải so **trackingSessionID**. Nếu T1 đã stop, callback T1 bị loại hoặc chỉ phục vụ cleanup/audit theo policy, không đưa vào tuyến T2.

### 22.3. Phân biệt “tracking đang hoạt động” với “đang có fix”

Một phiên đã start nhưng chưa nhận sample vẫn có thể là **Tracking(warmingUp)**. Nếu quá lâu không có fix, chuyển sang **signalLost/stale**; không nói người dùng đứng yên chỉ vì thiếu callback. UI cần trình bày trạng thái giúp người dùng hiểu thay vì vẽ marker cố định im lặng.

## 23. Chuyển chế độ: từ một điểm tham khảo sang theo dõi có chủ đích

Trong FieldRoute có thể có hai nút:

1. **“Ghim vị trí”**: bắt đầu one-shot, stop sau khi nhận fix đáp ứng ngưỡng hoặc hết deadline.
2. **“Bắt đầu hành trình”**: tạo trackingSessionID mới, xin quyền phù hợp và đăng ký continuous đến khi người dùng Dừng.

Nếu người dùng bấm Bắt đầu hành trình khi one-shot còn pending, coordinator có thể **cancel one-shot rồi bắt đầu tracking**, hoặc chờ one-shot kết thúc, nhưng phải **định nghĩa policy rõ**. Trên Core Location, gọi startUpdatingLocation có thể hủy yêu cầu requestLocation còn chờ trên cùng manager; trên Android cũng cần tránh hai requester tranh tài nguyên/vô tình tăng pin.

### 23.1. State transition hợp lệ

~~~mermaid
stateDiagram-v2
    [*] --> Idle
    Idle --> OneShotPending: Tap Pin
    OneShotPending --> OneShotReady: Valid fix
    OneShotPending --> Idle: Cancel or deadline
    OneShotPending --> Tracking: Cancel pin, tap Start
    Idle --> Tracking: Tap Start
    OneShotReady --> Tracking: Explicit Start
    Tracking --> TrackingPaused: Pause
    TrackingPaused --> Tracking: Resume + recheck
    Tracking --> TrackingStopped: Stop
    TrackingStopped --> Idle: New screen/session
~~~

### 23.2. Không đổi chế độ theo một callback đơn lẻ

One-shot trả một fix chất lượng kém không có nghĩa tự động chuyển sang continuous; user có thể không muốn một luồng định vị kéo dài. Tương tự, tracking không được tự tắt sau fix đầu vì nó chưa đạt mục đích ghi hành trình.

### 23.3. Nếu có hai màn cùng cần vị trí

Thay vì mỗi màn tạo một stream high accuracy, có thể dùng **location broker** phân phối dữ liệu theo subscriber, với quality policy và quyền riêng tư. Broker phải giảm/stop mức cập nhật khi không còn subscriber và phân biệt account/request identity; không để một màn preview nhỏ kéo dài quyền tracking của màn khác.

## 24. Ngân sách pin: điều chỉnh tần suất, khoảng cách và độ chính xác

**Continuous không bắt buộc luôn high accuracy.** Một thiết kế pin tốt chọn cấu hình dựa trên nhu cầu người dùng, loại chuyển động và thông tin thực tế về cảm biến, rồi có thể giảm mức tiêu thụ khi điều kiện cho phép.

| Tình huống | Định hướng cấu hình | Trade-off |
|---|---|---|
| Ghim một điểm | One-shot, timeout, yêu cầu độ mới/accuracy cụ thể | Có thể phải chờ vài giây; không tiêu pin liên tục sau hoàn tất. |
| Dấu chấm bản đồ tham khảo | Balanced/approximate, không cần fast updates | Chậm hơn và ít chính xác hơn nhưng thường đủ cho overview. |
| Theo dõi người đi bộ trên màn | Interval vừa phải + min distance, giới hạn phiên | Đường đi có thể thiếu các đoạn quay nhỏ; pin giảm. |
| Điều hướng rẽ theo thời gian thực | High accuracy khi thật sự cần, review nếu GPS yếu | Tiêu pin cao; vẫn không bảo đảm fix đúng từng giây. |
| Đang đứng im trong phiên tracking | Giảm sampling hoặc dùng policy pause | Có thể bỏ lỡ chuyển động ban đầu; cần tái kích hoạt đúng. |
| Theo dõi dài khi khóa màn | Chỉ khi được cấp quyền/có background use case hợp lệ; cân nhắc batching và ghi offline | Độ trễ, gaps, notification và riêng tư. |
| Chỉ biết ra/vào vùng | Geofence hoặc sự kiện thay đổi lớn | Độ trễ/giới hạn vùng, không dùng để dựng tuyến chi tiết. |

### 24.1. Không tự đặt tần suất dựa trên cảm tính

Ví dụ **10 giây/20m** không phải lời khuyên tuyệt đối. Đội sản phẩm nên đo **thời gian tới first fix, số callback theo giờ, hao pin, nhiệt, accuracy phân phối, tỷ lệ gap và mức sử dụng mạng** trên thiết bị phù hợp. Giảm update rate không được đánh đổi sai yêu cầu an toàn hoặc chất lượng đường đi.

### 24.2. Không có callback không phải bằng chứng không di chuyển

Trong môi trường phố cao tầng hoặc tầng hầm, tín hiệu có thể rất yếu. Một khoảng không nhận fix không chứng minh người dùng đứng yên; UI nên hiển thị **Mất tín hiệu**, giữ timestamp điểm cuối và phân biệt route gap. Nếu domain quan trọng, cân nhắc dữ liệu khác theo chính sách, không ngầm nội suy quãng đường như dữ liệu đã quan sát.

### 24.3. Dữ liệu vị trí batched phải được định thời đúng

Batching giảm số lần wake nhưng làm trễ cập nhật. Nếu user cần bản đồ live, không cấu hình batching quá dài; nếu chỉ vẽ lại tuyến sau hành trình, có thể chấp nhận giao batch. Khi xử lý batch, sort theo measuredAt và kiểm điểm trùng/out-of-order, không tin thời gian callback.

## 25. Kiểm soát độ mới và sai số khi hiển thị bản đồ

Một bản đồ có thể có **marker vị trí người dùng** và **polyline tuyến đã đo**. Đây là hai mục tiêu dữ liệu khác nhau:

- **Marker live:** dùng fix gần hiện tại, báo thời gian đo nếu đã stale.
- **Polyline lịch sử:** giữ fix đã đo ở thời gian gốc, kể cả nhận muộn, nhưng lọc duplicate/noise theo policy.
- **Điểm biên bản:** yêu cầu fix thỏa hợp đồng snapshot tại thời điểm user gắn; không tự đổi khi stream về sau phát vị trí khác.

### 25.1. Không auto-center bản đồ theo mọi callback

Khi user đang rê/zoom bản đồ, tự pan trở lại vị trí GPS ở mỗi callback khiến người dùng mất điều khiển. Có thể đặt chế độ **Follow my location** bật/tắt: chỉ recenter khi user chủ động chọn Follow. Một lần lấy vị trí để **đưa camera tới điểm của user** thường không cần stream kéo dài.

### 25.2. Accuracy circle và nội dung trợ năng

Với vị trí khoảng 200m, vẽ marker mà không biểu diễn sai số có thể khiến người dùng tưởng đang đứng ở một điểm chính xác. UI có thể biểu diễn vùng bất định và văn bản **“Vị trí gần đúng, cập nhật cách đây 30 giây”**. Không chỉ dùng màu để phân biệt fix đáng tin hay không; TalkBack/VoiceOver cần mô tả.

### 25.3. Hành trình có thể nhảy vì nhiễu

Hai điểm có sai số 150m cách nhau trên bản đồ 100m **không chứng minh** người dùng đã di chuyển 100m. Khi tính quãng đường, cần lọc theo accuracy, tốc độ hợp lý, timestamp, khoảng gap và tham số domain. Không lấy tổng khoảng cách mọi cặp vị trí thô khi GPS đứng yên và nhiễu mạnh.

## 26. Tách chọn chế độ khỏi code platform

Khi làm việc với Android/iOS, một lớp **LocationDecisionPolicy** thuần có thể trả quyết định nghiệp vụ; adapter native quyết định API cụ thể:

~~~text
LocationIntent:
    REPORT_PIN
    MAP_OVERVIEW
    LIVE_ROUTE
    REGION_ARRIVAL

Inputs:
    purpose
    needManySamples
    onlyBoundaryEvents
    needsBackground
    cachedFixAge / accuracy
    allowedAge / accuracy
    permissionPrecision
    locationServiceEnabled

LocationPlan:
    UseCachedFix
    RequestOneFix
    SubscribeDuringSession
    MonitorRegionEvents
    NeedsPermissionOrSettings
    NeedsBackgroundReview
    FallbackOrError
~~~

### 26.1. Quy tắc mức domain

1. Kiểm **permission/services** để biết có thể thực hiện không.
2. Nếu chỉ cần vùng/sự kiện, cân nhắc **region monitoring** thay stream.
3. Nếu phải có nhiều điểm theo thời gian, chọn **SubscribeDuringSession** có stop condition và background review khi cần.
4. Nếu chỉ một điểm, kiểm cached fix hợp lệ; nếu không thì **RequestOneFix**.
5. Sau khi operation trả location, **validate thực tế** và chỉ commit khi request/session còn hợp lệ.

Một lớp thuần giúp unit test nhanh, giảm logic rải rác trong Fragment/Composable/SwiftUI. Tuy nhiên, không cố gom **quyền Android** và **authorization iOS** vào một Boolean mà mất thông tin approximate/background.

## 27. Kotlin: xây bộ chọn chế độ vị trí thuần

~~~kotlin
enum class LocationIntent {
    REPORT_PIN, MAP_OVERVIEW, LIVE_ROUTE, REGION_ARRIVAL
}

data class CachedCandidate(
    val ageMs: Long,
    val horizontalAccuracyM: Double
)

data class LocationChoiceInput(
    val intent: LocationIntent,
    val serviceEnabled: Boolean,
    val hasForegroundPermission: Boolean,
    val needsBackground: Boolean = false,
    val cached: CachedCandidate? = null,
    val maxCachedAgeMs: Long = 120_000L,
    val maxAccuracyM: Double = 500.0
)

enum class LocationChoice {
    NEEDS_PERMISSION,
    SERVICE_DISABLED,
    USE_CACHED,
    ONE_SHOT,
    CONTINUOUS,
    CONSIDER_REGION_MONITORING,
    NEEDS_BACKGROUND_REVIEW
}

fun chooseLocationMode(input: LocationChoiceInput): LocationChoice {
    if (!input.hasForegroundPermission) {
        return LocationChoice.NEEDS_PERMISSION
    }
    if (!input.serviceEnabled) {
        return LocationChoice.SERVICE_DISABLED
    }
    if (input.needsBackground) {
        return LocationChoice.NEEDS_BACKGROUND_REVIEW
    }
    if (input.intent == LocationIntent.REGION_ARRIVAL) {
        return LocationChoice.CONSIDER_REGION_MONITORING
    }
    if (input.intent == LocationIntent.LIVE_ROUTE) {
        return LocationChoice.CONTINUOUS
    }
    val candidate = input.cached
    val cachedOk = candidate != null &&
        candidate.ageMs >= 0L &&
        candidate.ageMs <= input.maxCachedAgeMs &&
        candidate.horizontalAccuracyM.isFinite() &&
        candidate.horizontalAccuracyM >= 0.0 &&
        candidate.horizontalAccuracyM <= input.maxAccuracyM

    // Với REPORT_PIN, bài quy định cần một phép đọc gắn với thao tác.
    // Không dùng cache cho biên bản nếu business policy cấm.
    if (input.intent == LocationIntent.REPORT_PIN) {
        return LocationChoice.ONE_SHOT
    }
    return if (cachedOk) {
        LocationChoice.USE_CACHED
    } else {
        LocationChoice.ONE_SHOT
    }
}
~~~

### 27.1. Vì sao policy ghim luôn ONE_SHOT dù cache đủ mới?

Ví dụ buộc **REPORT_PIN** thực hiện one-shot vì thao tác có ý nghĩa “lấy vị trí khi nhấn Ghim”. Một sản phẩm khác có thể cho **cached fix tuổi ≤15 giây** nếu định nghĩa rõ thời điểm gắn và người dùng hiểu; khi đó đổi policy và test. **Đừng coi policy của một app là quy tắc bắt buộc của Android/iOS.**

### 27.2. NeedsBackgroundReview không tự xin quyền

Nếu user yêu cầu tracking nền, policy trả một **bước đánh giá/authorization** chứ không tự gọi background API. Tầng platform kiểm chính sách OS, use case và permission thực; chỉ sau khi đạt mới tạo phiên continuous hợp lệ.

## 28. Kotlin/JUnit: kiểm quyết định không cần bật GPS

~~~kotlin
import org.junit.Assert.assertEquals
import org.junit.Test

class LocationDecisionTest {
    @Test
    fun reportPinUsesOneShot() {
        val choice = chooseLocationMode(
            LocationChoiceInput(
                intent = LocationIntent.REPORT_PIN,
                serviceEnabled = true,
                hasForegroundPermission = true,
                cached = CachedCandidate(4_000L, 18.0)
            )
        )
        assertEquals(LocationChoice.ONE_SHOT, choice)
    }

    @Test
    fun mapOverviewCanUseFreshCache() {
        val choice = chooseLocationMode(
            LocationChoiceInput(
                intent = LocationIntent.MAP_OVERVIEW,
                serviceEnabled = true,
                hasForegroundPermission = true,
                cached = CachedCandidate(4_000L, 18.0)
            )
        )
        assertEquals(LocationChoice.USE_CACHED, choice)
    }

    @Test
    fun staleCacheRequiresOneShotForOverview() {
        val choice = chooseLocationMode(
            LocationChoiceInput(
                intent = LocationIntent.MAP_OVERVIEW,
                serviceEnabled = true,
                hasForegroundPermission = true,
                cached = CachedCandidate(200_000L, 10.0)
            )
        )
        assertEquals(LocationChoice.ONE_SHOT, choice)
    }

    @Test
    fun explicitRouteUsesContinuousUpdates() {
        val choice = chooseLocationMode(
            LocationChoiceInput(
                intent = LocationIntent.LIVE_ROUTE,
                serviceEnabled = true,
                hasForegroundPermission = true
            )
        )
        assertEquals(LocationChoice.CONTINUOUS, choice)
    }

    @Test
    fun disabledServicesMustNotStartTracking() {
        val choice = chooseLocationMode(
            LocationChoiceInput(
                intent = LocationIntent.LIVE_ROUTE,
                serviceEnabled = false,
                hasForegroundPermission = true
            )
        )
        assertEquals(LocationChoice.SERVICE_DISABLED, choice)
    }

    @Test
    fun backgroundNeedsSeparateReview() {
        val choice = chooseLocationMode(
            LocationChoiceInput(
                intent = LocationIntent.LIVE_ROUTE,
                serviceEnabled = true,
                hasForegroundPermission = true,
                needsBackground = true
            )
        )
        assertEquals(LocationChoice.NEEDS_BACKGROUND_REVIEW, choice)
    }
}
~~~

### 28.1. Unit test này chưa kiểm GPS thực tế

Bộ test chứng minh **business policy**, không chứng minh Google Play services có mặt, permission thực đã granted, hoặc requestLocationUpdates sẽ nhận sample. Cần integration/device tests cho adapter và hành vi OS. Với one-shot, kiểm thêm timeout/null/accuracy ở validator; với continuous, dùng fake stream/spy để chứng minh stop/removeLocationUpdates.

### 28.2. Negative control

Nếu cố tình sửa **REPORT_PIN** thành **CONTINUOUS**, test reportPinUsesOneShot phải trượt. Nếu sửa mapOverview đọc cache dù age quá giới hạn, test staleCacheRequiresOneShotForOverview phải trượt. Đây là cách kiểm assertions thật sự bắt sai lựa chọn, không chỉ assert hàm trả một enum bất kỳ.

## 29. Swift: mô hình chính sách chọn chế độ tương đương Android

Một module Swift thuần có thể phản ánh **ý định, độ mới cache, quyền và foreground/background** mà không dùng CLLocationManager trong unit test. Như vậy logic sản phẩm đồng nhất giữa Android và iOS, trong khi adapter platform vẫn khác nhau.

~~~swift
import Foundation

enum LocationPurpose {
    case reportPin, mapOverview, liveRoute, regionArrival
}

enum LocationPlan: Equatable {
    case needsPermission
    case serviceDisabled
    case useCached
    case requestOneFix
    case subscribe
    case considerRegionMonitoring
    case reviewBackgroundRequirements
}

struct LocationPolicyInput {
    let purpose: LocationPurpose
    let hasForegroundPermission: Bool
    let serviceEnabled: Bool
    let needsBackground: Bool
    let cachedAgeSeconds: Double?
    let cachedAccuracyMeters: Double?
    let maxAgeSeconds: Double
    let maxAccuracyMeters: Double
}

func planLocation(_ value: LocationPolicyInput) -> LocationPlan {
    guard value.hasForegroundPermission else {
        return .needsPermission
    }
    guard value.serviceEnabled else {
        return .serviceDisabled
    }
    if value.needsBackground {
        return .reviewBackgroundRequirements
    }

    switch value.purpose {
    case .liveRoute:
        return .subscribe
    case .regionArrival:
        return .considerRegionMonitoring
    case .reportPin:
        return .requestOneFix
    case .mapOverview:
        guard let age = value.cachedAgeSeconds,
              let accuracy = value.cachedAccuracyMeters,
              age.isFinite, accuracy.isFinite,
              age >= 0, age <= value.maxAgeSeconds,
              accuracy >= 0,
              accuracy <= value.maxAccuracyMeters else {
            return .requestOneFix
        }
        return .useCached
    }
}
~~~

### 29.1. Chính sách là contract; adapter xử lý permission thật

Giá trị **hasForegroundPermission** trong ví dụ đã được một adapter platform xác minh. Trên iOS còn có **notDetermined/denied/restricted/whenInUse/always** và **full/reduced accuracy**; trong production, policy cần trạng thái giàu ngữ nghĩa hơn Boolean nếu muốn hiển thị thông điệp chính xác. Đây là ví dụ tách quyết định **số lần lấy** khỏi việc gọi OS.

### 29.2. Đường cached chỉ dành cho mapOverview trong mẫu

Map preview được phép dùng cache đủ mới, còn report pin yêu cầu request một lần. Nếu product thay đổi yêu cầu, cập nhật cả **contract và tests** cho hai nền tảng, không sửa một bên rồi để màn Android và iOS hiển thị vị trí với độ mới khác nhau.

## 30. Swift/XCTest: kiểm chức năng thay vì mock CLLocationManager toàn bộ

~~~swift
import XCTest

final class LocationPlanTests: XCTestCase {
    private func sample(
        _ purpose: LocationPurpose,
        age: Double? = nil,
        accuracy: Double? = nil,
        background: Bool = false,
        allowed: Bool = true,
        enabled: Bool = true
    ) -> LocationPolicyInput {
        LocationPolicyInput(
            purpose: purpose,
            hasForegroundPermission: allowed,
            serviceEnabled: enabled,
            needsBackground: background,
            cachedAgeSeconds: age,
            cachedAccuracyMeters: accuracy,
            maxAgeSeconds: 120,
            maxAccuracyMeters: 500
        )
    }

    func testPinRequestsOneFixEvenWithCache() {
        XCTAssertEqual(
            planLocation(sample(.reportPin, age: 4, accuracy: 18)),
            .requestOneFix
        )
    }

    func testOverviewReusesFreshCache() {
        XCTAssertEqual(
            planLocation(sample(.mapOverview, age: 4, accuracy: 18)),
            .useCached
        )
    }

    func testStaleCacheRequiresNewFix() {
        XCTAssertEqual(
            planLocation(sample(.mapOverview, age: 180, accuracy: 10)),
            .requestOneFix
        )
    }

    func testLiveRouteNeedsSubscription() {
        XCTAssertEqual(
            planLocation(sample(.liveRoute)),
            .subscribe
        )
    }

    func testBackgroundIsNotAutomaticallyGranted() {
        XCTAssertEqual(
            planLocation(sample(.liveRoute, background: true)),
            .reviewBackgroundRequirements
        )
    }

    func testMissingPermissionDoesNotStartRoute() {
        XCTAssertEqual(
            planLocation(sample(.liveRoute, allowed: false)),
            .needsPermission
        )
    }
}
~~~

Nếu dùng target Swift 6 Strict Concurrency, hãy kiểm actor isolation cho XCTest và đoạn code chạm Core Location ở lớp adapter; các hàm pure phía trên không cần mở location manager hoặc gọi hệ điều hành. Code ở bài là mẫu học thuật, chưa được build trên Xcode trong bước viết.

## 31. Fake provider có cổng phát sự kiện kiểm thử lifecycle

Đối với tracking, **test chỉ xem active=false sau stop chưa đủ**: một callback đã queue vẫn có thể chạy. Dùng fake lưu callback, ghi nhận stop và **chủ động phát vị trí muộn** để chứng minh presentation guard.

~~~text
ManualLocationProvider:
    startTracking(sessionID, callback) -> StopHandle
        lưu callback theo sessionID
    stopTracking(sessionID)
        đánh dấu stopRequested=true
        CỐ Ý không xóa callback để test stale delivery
    emit(sessionID, fix)
        gọi callback của sessionID dù đã stop

LocationPresenter:
    activeTrackingSessionID
    start(sessionID):
        activeTrackingSessionID = sessionID
        provider.startTracking(sessionID, onFix)
    stop(sessionID):
        provider.stopTracking(sessionID)
        if activeTrackingSessionID == sessionID:
            activeTrackingSessionID = null
    onFix(sessionID, fix):
        if activeTrackingSessionID != sessionID: discard
        else if fix invalid/stale: report quality state
        else persist and publish to current route
~~~

### 31.1. Trình tự xác định, không dùng sleep

~~~text
T0   Start route T-1, fake giữ callback
T1   Emit sample F-1 hợp lệ, assert route có 1 điểm
T2   User Stop T-1, assert stopRequested(T-1) = true
T3   Fake cố ý emit F-2 cho T-1 sau stop
T4   Assert route vẫn chỉ có F-1
T5   Start T-2, fake giữ callback mới
T6   Fake emit T-1 lần nữa, assert T-2 không đổi
T7   Fake emit T-2, assert T-2 nhận đúng điểm
~~~

**T-1, T-2, F-1, F-2 là mã giả để kiểm thử**, không phải mã thiết bị thật. Nếu fake tự loại F-2 ngay khi stop, test chưa chứng minh guard ở ViewModel/repository. Với one-shot, dựng tương tự: request R1 bị hủy trước khi callback tới, callback R1 không được gắn vào biên bản mới.

### 31.2. Kiểm cả error sau stop

Một **LocationUnavailable** từ phiên T-1 sau khi T-2 đã bắt đầu không được hiển thị như lỗi của T-2. Guard phải áp cho **content, error, loading, notification và DB write**, không chỉ lat/lon.

### 31.3. Một request ID không thay dữ liệu đo

Kết quả location không tự biết nó được lấy cho màn nào. Lớp adapter hoặc closure mang **requestID/sessionID** tạo khi gọi API; guard tại presenter phải so với phiên hiện hành. Không gán sessionID dựa trên một biến mutable currentSession trong callback đã bắt đầu ở phiên cũ.

## 32. Kiểm thử dữ liệu cập nhật nhiều lần: tuổi, sai số và thứ tự

Giả định một phiên tracking **T-100** đang hoạt động, fake phát:

| Fix | Timestamp đo tương đối | Thời điểm callback | Accuracy | Chấp nhận như live? |
|---|---|---|---:|---|
| **M1** | T+00:02 | T+00:03 | 12m | Có nếu hợp tất cả policy. |
| **M2** | T+00:10 | T+00:11 | 25m | Có trong ngưỡng tracking giả định. |
| **M3** | T+00:06 | T+00:12 | 20m | **Không thay live marker M2** vì measuredAt cũ hơn; có thể cân nhắc thêm đúng vị trí vào lịch sử. |
| **M4** | T+00:13 | T+00:25 | 15m | Không coi là live khi tuổi 12s vượt ngưỡng live 10s. |
| **M5** | T+00:24 | T+00:25 | 600m | Không dùng làm vị trí chính xác khi ngưỡng cho phép nhỏ hơn. |

Các ngưỡng trong bảng chỉ để kiểm thử **age 10s** cho live và **accuracy theo yêu cầu của màn tracking**, không có nghĩa M1/M2 tự động là vị trí thật trên một bản đồ thực. M3 có thể được thêm vào lịch sử nếu dữ liệu đúng nguồn và timestamp, nhưng một sample đến muộn không được làm marker live quay ngược thời gian.

### 32.1. Không giả tốc độ dựa vào thời gian nhận

Nếu M1 được đo lúc T+2 và M2 lúc T+10, thời gian giữa hai phép đo là **8 giây**, không phải nhất thiết bằng khoảng giữa hai callback; khi batching có thể tất cả callback đến cùng lúc. Dùng **measuredAt** cho kiểm tốc độ/quãng đường.

### 32.2. Kết quả route có thể thiếu đoạn

Không nhận fix giữa T+13 và T+24 không có nghĩa user đi theo đường thẳng nối M2 tới M5. Hiển thị gap/missing segment theo policy nếu cần audit hoặc hướng dẫn, đặc biệt với ứng dụng theo dõi hiện trường.

## 33. Ma trận 52 tình huống kiểm thử lựa chọn và vòng đời

Mỗi case là **fixture độc lập hoặc có thứ tự riêng được nêu rõ**. Test source, platform version và permission phù hợp trước khi kết luận một tính năng hoạt động trên thiết bị thật.

| Mã | Tình huống | Điều cần assert |
|---|---|---|
| **L01 — Ghim biên bản** | User nhấn Ghim | Chọn one-shot, không mở stream lâu dài. |
| **L02 — Preview cache** | Màn map có cache 4s/18m, ngưỡng 120s/500m | Có thể dùng cached fix với timestamp đúng. |
| **L03 — Stale cache** | Cache 200s/10m, preview max 120s | Yêu cầu one-shot, không giả “live”. |
| **L04 — Imprecise cache** | Cache 4s/600m, max 500m | Không chọn cache, thử one-shot nếu được phép. |
| **L05 — Cached null** | Không có fix từ provider | NoFix/Loading, không (0,0). |
| **L06 — One-shot success** | Fix 4s/18m trong ngưỡng ghim | Chấp nhận một điểm rồi kết thúc request. |
| **L07 — One-shot stale result** | Fix 45s/12m khi max age=15s | Không commit ghim, reason STALE_FIX. |
| **L08 — One-shot imprecise** | Fix 3s/180m khi max=50m | Không commit ghim, reason INSUFFICIENT_ACCURACY. |
| **L09 — One-shot deadline** | Không có fix trong thời hạn giả định | NoFix/timeout + retry/fallback; không mở stream vô hạn. |
| **L10 — One-shot cancel** | User đóng màn khi đang chờ | Cancel token/stopUpdatingLocation và không cập nhật UI cũ. |
| **L11 — Android coarse only** | User chỉ cấp approximate | Không tự phát vị trí precise; fallback phù hợp. |
| **L12 — Android fine** | Fine được cấp | Vẫn validate fix, không mặc định đạt 50m. |
| **L13 — Android permission revoked** | Thu hồi quyền khi app đang dùng | Bắt SecurityException/lỗi và stop đúng. |
| **L14 — Android Location disabled** | Permission có nhưng dịch vụ tắt | ServiceDisabled, không nói GPS bị thiếu. |
| **L15 — Android Play services absent** | Không có Fused provider khả dụng | Adapter framework/fallback, không crash. |
| **L16 — Android API version** | OS cũ không có LocationManager.getCurrentLocation | Chạy adapter có API guard. |
| **L17 — Android current returns null** | getCurrentLocation thành công Task nhưng location null | NoFix, không Ready(0,0). |
| **L18 — Android duration max** | Fused không có fix trước deadline | Kết thúc một lần, hiển thị reason, không polling mãi. |
| **L19 — Android one-shot age policy** | MaxUpdateAge cho phép cached fix 15s | Vẫn kiểm age/accuracy cuối trước commit. |
| **L20 — Android continuous** | User bấm Bắt đầu hành trình | Gọi requestLocationUpdates đúng một phiên. |
| **L21 — Android duplicate start** | Bấm Start hai lần gần nhau | Không tạo hai listener độc lập cho cùng phiên. |
| **L22 — Android stop** | User bấm Dừng | Gọi removeLocationUpdates chính callback đó. |
| **L23 — Android late callback** | Fake emit sau Stop | Không thêm điểm vào tuyến đã đóng. |
| **L24 — Android batch** | Nhiều điểm tới trong một callback | Xử lý toàn bộ và theo measuredAt. |
| **L25 — Android out of order** | Fix cũ tới sau fix mới | Marker live không quay ngược thời gian. |
| **L26 — Android min distance** | Không có update khi thiết bị dừng/chậm | Không suy diễn đó là bằng chứng không di chuyển. |
| **L27 — Android background** | Màn rời foreground | Stop hoặc chuyển owner hợp lệ theo OS policy. |
| **L28 — Android ForegroundService** | Chưa đủ điều kiện mở service từ background | Không lách quyền/OS policy. |
| **L29 — iOS no permission** | Core Location notDetermined | Xin WhenInUse đúng lúc người dùng thao tác. |
| **L30 — iOS denied/restricted** | User/chính sách không cho truy cập | Không requestLocation/startUpdating, có fallback. |
| **L31 — iOS service disabled** | Location Services tắt | ServiceDisabled, không gọi kết quả là 0. |
| **L32 — iOS reduced accuracy** | User chỉ cấp approximate | Không dùng desiredAccuracyBest để lách quyền. |
| **L33 — iOS requestLocation** | User Ghim | Nhận fix/error một lần và kết thúc, không stream. |
| **L34 — iOS one-shot cancel** | Request còn chờ rồi user thoát | stopUpdatingLocation, bỏ callback muộn. |
| **L35 — iOS low accuracy fix** | requestLocation trả fix >50m | Validator từ chối ghim theo policy. |
| **L36 — iOS continuous** | User Bắt đầu hành trình | startUpdatingLocation, không phải requestLocation. |
| **L37 — iOS stop** | User Dừng | stopUpdatingLocation và reset session owner. |
| **L38 — iOS locations array** | didUpdateLocations trả nhiều fix | Không bỏ bừa các điểm của batch. |
| **L39 — iOS temporary full accuracy** | User reduced, tác vụ precise | Yêu cầu có lý do/chính sách; vẫn kiểm quyền và fix. |
| **L40 — iOS app inactive** | Scene vào background không có use case nền | Stop theo policy, không giữ stream trái mục đích. |
| **L41 — iOS background route** | User muốn ghi tuyến khi khóa máy | Xác minh background mode/authorization và gap/indicator. |
| **L42 — Mode switch** | One-shot pending, user Start route | Hủy/đóng R1 trước khi stream T1 có quyền ghi. |
| **L43 — Route restart** | Stop T1 rồi Start T2 | Callback T1 không ghi vào tuyến T2. |
| **L44 — Cross-account** | A đang request, login B | A callback không lưu vào biên bản B. |
| **L45 — Map follow mode** | User pan bản đồ trong lúc tracking | Không tự recenter khi đã tắt Follow. |
| **L46 — Unreliable GPS** | Accuracy 600m, ngưỡng 50m | Không giả là điểm chính xác của biên bản. |
| **L47 — Route gap** | Không fix nhiều phút | Không tự khẳng định user đi thẳng giữa hai điểm. |
| **L48 — Location timestamp** | Fix được đo trước khi callback được giao | Lưu measuredAt, không thay bằng receivedAt. |
| **L49 — Accessibility** | VoiceOver/TalkBack đọc trạng thái | Mô tả vị trí gần đúng, thời gian, nút Dừng. |
| **L50 — Privacy** | Telemetry về permission/timeout | Không log tọa độ chi tiết/đường đi cá nhân mặc định. |
| **L51 — Emulator test** | Fake GPS/simulator location | Chứng minh UI, không suy ra độ chính xác phần cứng thật. |
| **L52 — Platform parity** | Cùng intent pin/route và policy | Android/iOS chọn chế độ tương đương, stop đúng API riêng. |

### 33.1. Tập test tối thiểu theo mục tiêu bài

Ưu tiên **L01–L10, L11, L13–L14, L17, L20–L25, L29–L37, L42–L44 và L52**. Các ca kiểm permission, background, route gap và privacy cần theo yêu cầu sản phẩm; không thể bỏ chỉ vì unit test trên fake đã xanh.

### 33.2. Kiểm cả “API được gọi” và “API không được gọi”

Với one-shot, assert **không có requestLocationUpdates/startUpdatingLocation** ngoài nhu cầu. Với route, assert **không chỉ có một call getCurrentLocation/requestLocation**, đồng thời xác minh **removeLocationUpdates/stopUpdatingLocation** sau Stop. Test chỉ thấy marker đầu tiên mà không kiểm đường cleanup chưa đủ.

### 33.3. Test tại nhiều lớp

| Tầng | Điều có thể chứng minh | Điều không tự chứng minh |
|---|---|---|
| **Pure domain** | Policy OneShot/Continuous, age/accuracy thresholds | GPS device và permission OS hoạt động. |
| **Platform adapter fake** | Register/cancel, callback muộn, error routing | GNSS trong nhà cho fix đủ accuracy. |
| **Android instrumentation** | Activity Results, API guard, lifecycle owner | iOS behavior hoặc mọi model Android. |
| **XCTest/native** | CLLocationManager delegate, authorized/reduced state và UI | Android Fused semantics. |
| **Map UI test** | Marker/polyline, Follow mode, error/fallback semantics | Dữ liệu route thật có độ chính xác vật lý đạt chuẩn. |
| **Device test** | First fix latency, battery drain, GPS gap, background limit | Mọi tổ hợp thời tiết/môi trường của người dùng. |

## 34. Gherkin: nghiệm thu lựa chọn one-shot và continuous

~~~gherkin
Feature: Lựa chọn một lần hoặc theo dõi liên tục theo nhu cầu

  Scenario: Ghim một điểm không mở theo dõi liên tục
    Given người dùng có quyền vị trí foreground và dịch vụ đã bật
    When họ nhấn Ghim vị trí vào biên bản
    Then ứng dụng yêu cầu một location fix
    And không mở stream cập nhật vô hạn
    And sau fix hợp lệ hoặc timeout, request kết thúc

  Scenario: Cache quá cũ không được dùng làm vị trí hiện tại
    Given cache có độ tuổi 200 giây
    And màn bản đồ chỉ chấp nhận cache tối đa 120 giây
    When người dùng chọn Xem vị trí
    Then ứng dụng yêu cầu one-shot nếu đủ quyền
    And không gọi cached fix đó là vị trí đang ở

  Scenario: Một fix chính xác nhưng cũ vẫn bị từ chối
    Given vị trí có accuracy 12 mét nhưng age 45 giây
    And biên bản yêu cầu age không quá 15 giây
    When một kết quả location được nhận
    Then ứng dụng không lưu fix đó vào biên bản
    And giải thích vị trí đã cũ hoặc cho thử lại

  Scenario: Một fix mới nhưng thiếu chính xác không đạt
    Given fix mới 3 giây có horizontalAccuracy 180 mét
    And biên bản yêu cầu accuracy không quá 50 mét
    When one-shot trả kết quả
    Then biên bản không đánh dấu đã có vị trí hợp lệ
    And có phương án nhập điểm thủ công nếu nghiệp vụ cho phép

  Scenario: User bắt đầu hành trình
    Given quyền foreground và Location Services phù hợp
    When user nhấn Bắt đầu hành trình
    Then ứng dụng đăng ký theo dõi liên tục
    And tạo trackingSessionID mới
    And mỗi fix được kiểm timestamp và accuracy trước khi lưu

  Scenario: User dừng hành trình
    Given phiên T1 đang theo dõi vị trí
    When user nhấn Dừng
    Then ứng dụng hủy subscription native đúng owner
    And đóng phiên T1 để callback cũ không ghi thêm

  Scenario: Callback đến sau khi dừng vẫn không được ghi
    Given phiên T1 đã được Stop
    When fake provider cố ý phát một fix cũ của T1
    Then số điểm đã chốt của T1 không tăng
    And không có màn khác được cập nhật từ T1

  Scenario: Start phiên mới không tái nhận callback phiên trước
    Given T1 đã dừng và T2 đang chạy
    When callback muộn thuộc T1 đến
    Then T2 không nhận điểm T1
    And chỉ fix gắn với T2 mới có quyền cập nhật T2

  Scenario: Android chỉ có quyền approximate
    Given user chỉ cấp ACCESS_COARSE_LOCATION
    When app cần ghim vị trí chính xác của biên bản
    Then app không giả có precise fix
    And có cách yêu cầu nâng quyền hoặc chọn fallback có giải thích

  Scenario: Android bị tắt Location Services
    Given permission foreground đã được cấp
    And dịch vụ vị trí toàn hệ thống đã tắt
    When app yêu cầu một fix mới
    Then app thông báo dịch vụ bị tắt
    And không tự đặt tọa độ 0,0

  Scenario: iOS requestLocation trả location thiếu độ chính xác
    Given app có quyền WhenInUse
    When requestLocation trả một fix accuracy vượt ngưỡng
    Then presenter không coi đó là một vị trí biên bản được xác nhận
    And one-shot không âm thầm biến thành continuous vô hạn

  Scenario: Batch location được nhận muộn
    Given tracking nhận nhiều mẫu có timestamp khác nhau
    When callback trả batch không theo thứ tự thời gian hiển thị
    Then route được xử lý theo measuredAt phù hợp
    And marker live không quay lại fix cũ hơn một cách sai lệch

  Scenario: Di chuyển bản đồ không mất điều khiển
    Given user đã tắt Follow my location
    When continuous provider phát fix mới
    Then app có thể cập nhật route theo policy
    But không tự di chuyển camera khỏi khu vực user đang xem

  Scenario: App không được quyền background
    Given người dùng muốn tracking khi khóa màn
    And policy của OS hoặc quyền chưa cho phép background location
    When user bật chế độ nền
    Then ứng dụng chưa khởi chạy background tracking trái quyền
    And giải thích giới hạn hoặc chỉ theo dõi lúc dùng app

  Scenario: Chỉ cần biết vào vùng
    Given tính năng chỉ cần sự kiện vào/ra một vùng
    When đội phát triển chọn chiến lược lấy vị trí
    Then đánh giá geofence hoặc region monitoring phù hợp
    And không tự bắt buộc stream GPS tốc độ cao

  Scenario: Quyền bị rút trong lúc tracking
    Given route đang nhận vị trí hợp lệ
    When user rút quyền vị trí ở Settings
    Then app dừng hoặc chuyển state theo chính sách
    And không tiếp tục lưu raw location khi không còn quyền
~~~

### 34.1. Mỗi Gherkin step phải điều khiển được sự kiện

Với **user Stop rồi callback cũ tới**, test dùng **fake giữ callback và release sau khi stop**; không dựa vào delay ngẫu nhiên. Khi kiểm permission thật, instrumentation/device test phải dùng môi trường được phép và API hỗ trợ; unit fake không chứng minh quyền đã được OS cấp.

### 34.2. Không kiểm “đã Start” chỉ bằng nhãn trên nút

Một nút có thể đổi thành **Dừng** nhưng việc đăng ký location đã thất bại. Test integration phải xác minh **request active hoặc failure state**, callback/tracking session và cleanup đúng, không chỉ kiểm Text trên UI.

## 35. Bài thực hành: FieldRoute chọn vị trí một lần hay theo dõi liên tục

### 35.1. Dữ liệu và giả định dùng chung

Ứng dụng **FieldRoute** trên Android/iOS có bốn chức năng:

1. **Ghim biên bản:** người dùng bấm **Ghim vị trí**, cần một fix tuổi không quá **15 giây**, horizontalAccuracy không quá **50m**, deadline chờ **12 giây**; không tự dùng một cached fix cho biên bản trong chính sách mẫu.
2. **Xem vị trí trên bản đồ:** chấp nhận cached fix tuổi không quá **120 giây**, horizontalAccuracy không quá **500m**, nếu không đạt thì xin một fix mới.
3. **Ghi hành trình:** người dùng bấm **Bắt đầu**, app theo dõi cho đến khi **Dừng**; UI coi fix live nếu tuổi không quá **10 giây** và đáp ứng quality policy riêng.
4. **Thông báo tới khu vực:** chỉ cần sự kiện đến/ra một vùng, không cần đường đi chi tiết.

**Quyền trong bài:** các ca mặc định có quyền vị trí foreground và Location Services đang bật, trừ khi từng ca nêu điều kiện khác. Các ngưỡng nêu trên là **giả định của bài tập**, không phải khuyến nghị chuẩn xác cho mọi dự án. **P1–P9 độc lập** trừ khi một ca nói rõ các sự kiện diễn ra nối tiếp trong chính ca đó; không mang cache, quyền hay tuyến đã thay đổi từ một ca sang ca khác.

### 35.2. P1 — Chọn chế độ theo intent

Với bốn chức năng ở 35.1, hãy điền:

| Tính năng | Có cần nhiều location liên tục? | Chế độ đề xuất | Điểm dừng |
|---|---|---|---|
| Ghim vị trí biên bản | ? | ? | ? |
| Xem vị trí trên bản đồ | ? | ? | ? |
| Ghi hành trình trong phiên | ? | ? | ? |
| Báo tới khu vực | ? | ? | ? |

Giải thích vì sao **không dùng continuous cho mọi màn** và vì sao **không thể dùng một fix đầu để suy ra toàn bộ tuyến**. Nêu khi nào phải đánh giá permission/background riêng.

### 35.3. P2 — Xét năm fix đối với biên bản và preview

Tất cả fix giả định cùng khu vực, các tuổi được tính tại lúc quyết định:

| Fix | Age | Horizontal accuracy |
|---|---:|---:|
| F-A | 4 giây | 18m |
| F-B | 45 giây | 12m |
| F-C | 3 giây | 180m |
| F-D | Không có fix | Không có |
| F-E | 11 giây | 48m |

Nhiệm vụ:

1. Đối với **Ghim biên bản**, fix nào đáp ứng cả tuổi ≤15s và accuracy ≤50m?
2. Đối với **Preview bản đồ**, fix nào đạt ngưỡng cached age ≤120s và accuracy ≤500m?
3. Vì sao F-B không dùng được cho Ghim dù sai số chỉ 12m?
4. Vì sao không được thay F-D bằng (0,0)?
5. Một fix có age=-10 giây do timestamp tương lai bất thường nên được xử lý thế nào?

**Lưu ý:** kết quả cho preview và ghim có thể khác nhau vì contract khác nhau; không gộp hai bộ ngưỡng.

### 35.4. P3 — One-shot trên Android

**Ca độc lập:** thiết bị Android có Play services. User bấm Ghim; app đã có foreground location permission nhưng chỉ được cấp **approximate**. Adapter tạo một **CurrentLocationRequest** với duration **12s**, max cached age **15s**. Xét hai lượt thử độc lập:

- **Lượt A:** getCurrentLocation trả **null** sau khi không lấy được fix.
- **Lượt B:** getCurrentLocation trả F-C (age 3s, accuracy 180m).

Nhiệm vụ:

1. Có nên chuyển tự động sang requestLocationUpdates vô hạn trong lượt A không?
2. Lượt A sẽ phát trạng thái nào?
3. Lượt B có được gắn tọa độ vào biên bản không?
4. Muốn precise hơn thì cần điều kiện gì ngoài priority cao?
5. Khi người dùng rời màn trước khi API trả, cần hủy gì và guard điều gì?

### 35.5. P4 — Tracking và điểm đến muộn

**Ca độc lập:** user bấm Bắt đầu phiên **T-100**. Giả định ngưỡng live age **10s**, các callback được fake điều khiển:

| Điểm | Được đo lúc | Callback lúc | Accuracy |
|---|---|---|---:|
| M1 | T+2s | T+3s | 12m |
| M2 | T+10s | T+11s | 25m |
| M3 | T+6s | T+12s | 20m |
| M4 | T+13s | T+25s | 15m |
| M5 | T+24s | T+25s | 600m |

Nhiệm vụ:

1. Từ M1 tới M2 là bao nhiêu **giây đo**?
2. M3 có được làm marker live quay về vị trí cũ sau M2 không?
3. M4 có thỏa max live age=10s tại T+25s không?
4. M5 có phù hợp một UI đòi accuracy ≤50m không?
5. Vì sao một batch được giao cùng lúc không được gán chung timestamp callback cho mọi điểm?

### 35.6. P5 — Dừng phiên rồi nhận callback cũ

**Ca nối tiếp trong riêng P5**:

~~~text
T0: Start T-1
T1: T-1 nhận F-1 hợp lệ, lưu 1 điểm
T2: User Stop T-1
T3: Fake vẫn phát F-2 của T-1
T4: Start T-2
T5: Fake tiếp tục phát F-3 của T-1
T6: Fake phát F-4 của T-2
~~~

Nhiệm vụ:

1. Cần gọi API stop native nào trên Android/iOS?
2. Kết quả sau T3: T-1 có được thêm F-2 không?
3. Kết quả sau T5: T-2 có được thêm F-3 không?
4. Vì sao chỉ gọi cancel/stop chưa đủ chứng minh an toàn?
5. Dùng fake Gate để assert từng sự kiện mà không cần sleep.

### 35.7. P6 — Hai nền tảng và quyền bị hạn chế

Ba ca nhỏ **độc lập**:

- **P6-A (Android):** user chỉ cấp **ACCESS_COARSE_LOCATION**, Location Services bật, cần ghim chính xác tối đa 50m.
- **P6-B (iOS):** user có **authorizedWhenInUse** nhưng **reducedAccuracy**, đang mở màn biên bản.
- **P6-C (Android/iOS):** quyền đã cấp nhưng **dịch vụ vị trí toàn hệ thống tắt**.

Nhiệm vụ:

1. Có thể kết luận P6-A/B không thể lấy *bất kỳ* location nào không?
2. Có thể mặc định tăng priority/desiredAccuracy để vượt lựa chọn approximate không?
3. Cần phát state và UI nào cho P6-C?
4. Khi user quay lại từ Settings, cần kiểm lại gì?
5. Nếu không đủ chính xác cho biên bản, fallback gì có thể được chấp nhận mà không bịa tọa độ?

### 35.8. P7 — Xử lý background và geofence

Nhóm sản phẩm đề xuất hai tính năng:

- **N1:** nhắc user khi tới gần một khu vực, không cần vẽ tuyến.
- **N2:** ghi tuyến khảo sát khi user bấm Start và muốn lưu tiếp trong lúc màn hình khóa, sau đó bấm Stop.

Nhiệm vụ:

1. N1 có nhất thiết cần một stream GPS mỗi 5 giây không?
2. Với N2, cần đánh giá những quyền, cấu hình OS và thông báo nào riêng trên Android/iOS?
3. Nếu quyền background không được cấp, app nên làm gì?
4. Nếu iOS/Android bị suspend khiến tuyến có gap, UI được phép khẳng định người dùng đã đi đúng đường thẳng nối hai fix không?
5. Khi user chọn Dừng sau khi màn trở lại, cần cleanup gì?

### 35.9. P8 — Vị trí trên bản đồ và quyền điều khiển camera

**Ca độc lập:** user mở màn bản đồ, có cached fix F-A và đã cho phép foreground location. Sau đó user **kéo bản đồ sang khu vực khác** và tắt chế độ **Follow my location**. Nếu một stream đang được sử dụng vì một lý do hợp lệ, provider phát thêm hai fix mới.

Nhiệm vụ:

1. Với F-A tuổi 4s/18m và ngưỡng preview 120s/500m, có thể dùng cache không?
2. Khi Follow tắt, callback có được tự pan camera về marker không?
3. Marker có nên hiển thị độ chính xác hoặc nhãn “cập nhật 4 giây trước” không?
4. Khi user chỉ cần xem một điểm tham khảo, có cần giữ stream cả buổi không?
5. Một route có GPS gap được vẽ như thế nào để không tạo bằng chứng di chuyển sai?

### 35.10. P9 — Thiết kế kế hoạch kiểm thử phát hành

Chọn ít nhất **12 ca** từ ma trận L01–L52, bắt buộc có **L01, L03, L07, L08, L10, L20, L22, L23, L32, L37, L43 và L52**. Với mỗi ca, phân loại:

- **Pure unit:** kiểm chọn mode/quality ngưỡng.
- **Fake integration:** kiểm callback/cancel/stop, identity và DB commit.
- **Platform/device:** permission OS, provider availability, background behavior, pin/accuracy thực.

Ghi ngưỡng đo **first fix latency, timeout rate, mẫu theo phút, battery use trong một phiên giả lập, gap duration và tỷ lệ điểm bị từ chối**. Không thu thập tọa độ người dùng thật cho bộ test tự động.

### 35.11. Đáp án tự đối chiếu theo P1–P9

| Ca | Đáp án đúng |
|---|---|
| **P1** | Ghim → **One-shot**; Preview → **Cache hợp lệ hoặc one-shot**; Hành trình → **Continuous đến Stop**; Tới vùng → **Geofence/region monitoring nếu phù hợp**. Cần review background riêng cho tracking khi app không còn foreground. |
| **P2** | Ghim đạt: **F-A, F-E**. Preview cache đạt: **F-A, F-B, F-C, F-E**. F-D là NoFix, không gán (0,0). Age âm đáng ngờ cần kiểm timestamp; không tự coi mới. |
| **P3** | Lượt A null → NoFixWithinLimit/Timeout, không tự mở continuous vô hạn. Lượt B F-C → **AccuracyNotMet** vì 180m >50m. Fine/precise cần quyền phù hợp, vẫn phải validate fix. Rời màn cancel token và guard request/session. |
| **P4** | M1→M2 theo measuredAt **8 giây**. M3 đo trước M2 nên không thay live marker. M4 age **12 giây** nên quá giới hạn 10s; M5 accuracy **600m** không đạt 50m. Giữ timestamp đo, không thay bằng callback time. |
| **P5** | Android **removeLocationUpdates**, iOS **stopUpdatingLocation**; F-2 không thêm vào T-1, F-3 không vào T-2, F-4 có thể vào T-2 nếu hợp lệ. Có guard **trackingSessionID** dù fake cố ý callback sau stop. |
| **P6** | Approximate/reduced **không phải hoàn toàn thiếu location**, nhưng không đủ bảo đảm 50m. Không nâng precise chỉ bằng priority/desiredAccuracy. Dịch vụ tắt → ServiceDisabled; sau Settings recheck quyền/dịch vụ và fix. Fallback nhập điểm có nguồn MANUAL nếu domain cho phép. |
| **P7** | N1 nên xét geofence/region monitoring; N2 chỉ triển khai nền khi có use case, quyền, service/background mode/notification đúng OS và user biết cách Stop. Nếu không đủ, chỉ tracking foreground hoặc giới hạn tính năng. Gap không tự là đoạn đường đã quan sát. |
| **P8** | F-A hợp cache preview; Follow tắt → không recenter dù có callback. Hiển thị age/accuracy cho user; không giữ stream nếu không cần. Route gap phải được phân biệt. |
| **P9** | Có ít nhất 12 case, expected API selection, stop, permission, quality và lifecycle rõ; kết hợp unit + fake + device, dữ liệu test không phải tọa độ thật của người dùng. |

### 35.12. Sản phẩm học viên cần nộp

1. Bảng lựa chọn **one-shot/cache/continuous/geofence** cho bốn use case FieldRoute.
2. State machine có **permission/service/one-shot/track/stop/error** và stop conditions.
3. Một lớp policy **thuần Kotlin hoặc Swift** kèm tối thiểu sáu unit tests.
4. Một adapter Android dùng getCurrentLocation và requestLocationUpdates, có hủy/remove rõ.
5. Một adapter iOS dùng requestLocation và start/stopUpdatingLocation, có delegate handler.
6. Validator độ tuổi và độ chính xác, chạy qua F-A đến F-E.
7. Fake test phát late callback sau Stop và sau Restart với sessionID riêng.
8. Mẫu UI có **last updated/accuracy/Follow toggle**, không coi (0,0) là no fix.
9. Báo cáo khác biệt permission/background/accuracy Android-iOS và kế hoạch đo pin.

### 35.13. Rubric đánh giá

| Tiêu chí | Dấu hiệu đạt |
|---|---|
| **Chọn chế độ đúng** | Snapshot không mở tracking vô hạn; route có stream và nút Dừng. |
| **Quality data** | Age và accuracy được kiểm, không dùng fix null/0 giả. |
| **Native APIs** | Dùng đúng getCurrentLocation/requestLocationUpdates và requestLocation/startUpdatingLocation. |
| **Cancellation** | Stop native + session guard, fake callback muộn không lọt. |
| **Permission** | Tôn trọng approximate, reduced, denied và Settings return. |
| **Lifecycle** | Không rò listener, gap/background được mô tả trung thực. |
| **Map UX** | Follow mode có điều khiển, không recenter trái ý user. |
| **QA** | Unit/fake/device tách biệt, ngưỡng thử có nguồn giả định rõ. |

## 36. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách sửa |
|---|---|---|
| Dùng continuous chỉ để chụp một vị trí | Pin tăng, stream tiếp tục sau màn đã kết thúc | One-shot với deadline và cancel. |
| Dùng last-known làm vị trí hiện tại mà không kiểm tuổi | Ghim vào điểm cũ của người dùng | Kiểm age/accuracy, request một fix mới nếu cần. |
| Có cached fix khác null là coi thành công | Dữ liệu có thể stale/accuracy rộng | Validator theo business contract. |
| Null location trở thành (0,0) | Lưu một tọa độ thật nhưng sai mục đích | NoFix trạng thái riêng, không tạo tọa độ giả. |
| Ưu tiên chính xác cao cho mọi tính năng | Hao pin, xin quyền nhiều hơn mức cần | Chọn quality theo nhu cầu, approximate khi đủ. |
| Chỉ kiểm ACCESS_FINE_LOCATION trong manifest | Chưa được user cấp hoặc dịch vụ tắt | Check runtime permission và service state. |
| Có coarse thì giả precise đã được cấp | UI cam kết độ chính xác không có | Phân biệt coarse/fine/reduced và validation. |
| Gọi location API khi quyền vừa bị rút | SecurityException/lỗi runtime | Recheck, catch error, cleanup. |
| Coi thiếu GPS chip là không có location | Bỏ qua provider hợp lệ khác | Kiểm provider và use case, không đoán phần cứng. |
| Giả mọi Android có Google Play services | Crash/unavailable trên một nhóm thiết bị | LocationManager/compat adapter và device tests. |
| Không guard Android API level | Gọi getCurrentLocation framework trên OS cũ | Availability guard và fallback có kiểm. |
| Chờ one-shot vô hạn cho một phép đo đủ chính xác | UX treo và pin cao | Deadline, ngưỡng quality, báo retry/fallback. |
| Dùng requestLocationUpdates để lấy một điểm rồi quên remove | Cập nhật kéo dài sau khi đã xong | Dùng getCurrentLocation hoặc stop đúng. |
| Cho rằng interval=10s bảo đảm nhận điểm mỗi 10s | Logic thời gian sai khi OS throttle | Thiết kế gaps và timeout theo observed events. |
| Cho rằng distanceFilter không có update là đứng yên | Bỏ sót mất tín hiệu/permission đổi | Phân biệt NoMotion vs NoFix/SignalLost. |
| Coi callback order là thứ tự di chuyển | Đường đi và live marker đảo thời gian | Dùng measuredAt, kiểm out-of-order/batched. |
| Tính quãng đường từ GPS noise mà không lọc | Tổng quãng đường tăng giả | Accuracy/time/speed constraints và quality policy. |
| Gắn timestamp callback cho cả batch | Các điểm lịch sử trở thành cùng thời gian | Giữ timestamp từng fix. |
| Lấy wall-clock trừ Location.time khi giờ thiết bị đổi | Tuổi cache sai | Dùng elapsedRealtimeNanos Android khi phù hợp. |
| Chỉ so accuracy, bỏ qua age | Ghim điểm chính xác nhưng quá cũ | Kiểm đồng thời tuổi và độ chính xác. |
| Chỉ so age, bỏ qua accuracy | Ghim điểm mới nhưng sai số lớn | Validator cả hai. |
| Gọi iOS startUpdatingLocation cho một request | Quên stop, thu vị trí lâu hơn cần | requestLocation() cho one-shot. |
| Giả requestLocation() luôn trả fix chính xác như desiredAccuracy | Dữ liệu vẫn có thể kém chất lượng | Check horizontalAccuracy/timestamp. |
| iOS reducedAccuracy nhưng gọi desiredAccuracyBest rồi tin là precise | Không tôn trọng lựa chọn user | Kiểm accuracyAuthorization, xin thêm quyền khi hợp lệ. |
| Chỉ có WhenInUse nhưng coi được chạy nền vô hạn | Thiếu authorization/capability | Thiết kế background riêng. |
| Bật allowsBackgroundLocationUpdates không có use case | Sai privacy/policy, hao pin | Chỉ cấu hình khi hợp lệ và có chỉ báo/nút dừng. |
| Giữ manager/listener trong SwiftUI body | Tạo nhiều đăng ký qua recomputation | Operation owner/ViewModel tách UI. |
| Android Compose gọi start trong body | Callback/listener nhân lên theo recomposition | Một TrackingCoordinator/lifecycle owner. |
| Chỉ lưu một biến isTracking | Callback phiên trước ghi vào phiên mới | trackingSessionID, requestID và guard. |
| Cancel task nhưng không guard late callback | State bị hồi sinh sau Stop | Check identity tại publish/DB commit. |
| Nhận error của phiên cũ vào phiên mới | Snackbar sai và spinner không chính xác | Error/status keyed theo session/request. |
| User Stop mà chỉ ẩn nút | Native stream vẫn chạy, tiếp tục thu data | Gọi removeLocationUpdates/stopUpdatingLocation. |
| Cho rằng ViewModelScope sẽ sống qua process death | Mất route/không có recovery | Persist có chủ đích, background policy đúng. |
| Tự nối điểm qua gap nhiều phút | Hiểu nhầm người dùng đã đi đoạn đó | Hiển thị gap hoặc đường nội suy được phân biệt rõ. |
| Bản đồ recenter ở mọi callback | User không pan/zoom được | Follow toggle hoặc chế độ camera độc lập. |
| Đổi tài khoản nhưng callback location cũ vẫn ghi | Trộn tọa độ giữa người dùng | Guard owner/session trước commit. |
| Tự bật high accuracy 24/7 | Chi phí pin và rủi ro riêng tư | On-demand + explicit session + stop. |
| Coi WorkManager là quyền background GPS | Lỗi OS/policy, không hoạt động như dự đoán | Background authorization và scheduling riêng. |
| Chỉ test trên emulator | Không biết độ trễ/accuracy/pin trên máy thật | Device tests theo môi trường và model mục tiêu. |
| Log raw lat/lon mọi lần cập nhật | Lộ lịch di chuyển riêng tư | Giảm dữ liệu telemetry, retention và kiểm quyền. |

## 37. Checklist hoàn thiện trước khi phát hành

### 37.1. Quyết định chế độ

- [ ] Mỗi feature có **purpose** rõ: pin, preview, route hay region event.
- [ ] One-shot có **max age, desired accuracy, deadline, cancel** và fallback.
- [ ] Continuous chỉ chạy khi có **explicit owner/session** và nút Dừng.
- [ ] Có lựa chọn event-driven/geofence khi không cần đường đi chi tiết.
- [ ] Không dùng high accuracy/frequency mặc định cho tác vụ approximate.
- [ ] Last-known chỉ được dùng khi đã kiểm tuổi, độ chính xác và mô tả đúng trên UI.

### 37.2. Android

- [ ] Manifest yêu cầu **COARSE/FINE** theo nhu cầu, không tự thêm BACKGROUND.
- [ ] Trước thao tác kiểm runtime permission, dịch vụ và tình trạng provider.
- [ ] Android 12+ approximate/fine grant được xử lý riêng; không giả có precise.
- [ ] Có đường LocationManager nếu thiết bị mục tiêu không có Play services.
- [ ] getCurrentLocation có **CurrentLocationRequest, CancellationTokenSource**, xử lý null/error.
- [ ] requestLocationUpdates có **LocationRequest** cân bằng pin và removeLocationUpdates.
- [ ] Location.age dùng nguồn thời gian phù hợp, không chỉ wall clock.
- [ ] Foreground service/background location tuân thủ quyền, loại service/notification và hạn chế khởi chạy của OS theo phiên bản.
- [ ] Route không bị ghi thêm bởi callback của session đã dừng.

### 37.3. iOS

- [ ] Có **NSLocationWhenInUseUsageDescription** đúng mục đích, permission đúng ngữ cảnh.
- [ ] Nếu cần background, cấu hình đúng capability/Info.plist và giải thích cho user.
- [ ] requestLocation() dùng cho one-shot; stopUpdatingLocation() hủy pending khi cần.
- [ ] startUpdatingLocation()/stopUpdatingLocation() gắn vào phiên tracking rõ.
- [ ] Delegate xử lý cả didUpdateLocations và didFailWithError.
- [ ] desiredAccuracy/distanceFilter là hints, không coi là lời hứa về quality/cadence.
- [ ] Reduced accuracy được tôn trọng; temporary full accuracy chỉ khi hợp use case.
- [ ] App inactive/suspend/terminate dẫn đến stop/gap đúng policy, không giả tracking bền vững.

### 37.4. Dữ liệu, map, quyền riêng tư và QA

- [ ] Không dùng (0,0) cho null/no fix; mọi sample có timestamp/accuracy.
- [ ] Route sử dụng measuredAt, lọc duplicate/out-of-order/bad accuracy.
- [ ] Map Follow mode độc lập với việc có stream; user pan không bị giành camera.
- [ ] Location data gắn **accountID, formID hoặc trackingSessionID** và commit guard.
- [ ] App không đẩy raw location lên server nếu không cần/có căn cứ và disclosure.
- [ ] Stop/permissions revoked ngừng acquisition và cleanup.
- [ ] Unit tests cover mode decision và validator F-A…F-E.
- [ ] Fake tests cover late callbacks, stop/restart, errors và out-of-order.
- [ ] Device tests cover GPS indoor/outdoor, approximate/precise, pin, background và process death.
- [ ] TalkBack/VoiceOver có nhãn tuổi/độ chính xác/nút Dừng.
- [ ] Có số liệu battery, first-fix latency, timeout và gaps theo thiết bị mục tiêu.

## 38. Tài liệu chính thức để đối chiếu khi triển khai

### 38.1. Android và Google Play services

- [Android Developers — Get the last known location](https://developer.android.com/develop/sensors-and-location/location/retrieve-current): so sánh last-known và getCurrentLocation, nguy cơ cache cũ.
- [Android Developers — Request location updates](https://developer.android.com/develop/sensors-and-location/location/request-updates): đăng ký và removeLocationUpdates theo vòng đời.
- [Android Developers — Request location permissions](https://developer.android.com/develop/sensors-and-location/location/permissions): foreground permission, approximate/precise.
- [Android Developers — Request background location](https://developer.android.com/develop/sensors-and-location/location/permissions/background): quy tắc background permission theo Android version.
- [Android Developers — Location best practices](https://developer.android.com/develop/sensors-and-location/location): API location và tiết kiệm pin.
- [Google Play services — CurrentLocationRequest](https://developers.google.com/android/reference/com/google/android/gms/location/CurrentLocationRequest): one-shot, max age, duration.
- [Google Play services — CurrentLocationRequest.Builder](https://developers.google.com/android/reference/com/google/android/gms/location/CurrentLocationRequest.Builder): cấu hình request một lần.
- [Google Play services — LocationRequest.Builder](https://developers.google.com/android/reference/com/google/android/gms/location/LocationRequest.Builder): interval, distance, batching và priority.
- [Google Play services — FusedLocationProviderClient](https://developers.google.com/android/reference/com/google/android/gms/location/FusedLocationProviderClient): getCurrentLocation/requestLocationUpdates/remove.
- [Android — LocationManager](https://developer.android.com/reference/android/location/LocationManager): API vị trí framework khi không dùng Play services.
- [Android — Foreground service types](https://developer.android.com/develop/background-work/services/fgs/service-types): quy định foreground service location theo OS.

### 38.2. Apple iOS

- [Apple — Getting the current location of a device](https://developer.apple.com/documentation/corelocation/getting-the-current-location-of-a-device): vị trí hiện tại, pin và cấu hình.
- [Apple — CLLocationManager](https://developer.apple.com/documentation/corelocation/cllocationmanager): API vị trí, authorization, accuracy/distanceFilter.
- [Apple — CLLocationManager.requestLocation()](https://developer.apple.com/documentation/corelocation/cllocationmanager/requestlocation%28%29): one-shot tự dừng và delegate/error.
- [Apple — CLLocationManager.startUpdatingLocation()](https://developer.apple.com/documentation/corelocation/cllocationmanager/startupdatinglocation%28%29): stream vị trí thường xuyên.
- [Apple — CLLocationManager.stopUpdatingLocation()](https://developer.apple.com/documentation/corelocation/cllocationmanager/stopupdatinglocation%28%29): dừng service khi không còn cần.
- [Apple — CLLocationManager.accuracyAuthorization](https://developer.apple.com/documentation/corelocation/cllocationmanager/accuracyauthorization): full/reduced accuracy.
- [Apple — RequestWhenInUseAuthorization](https://developer.apple.com/documentation/corelocation/cllocationmanager/requestwheninuseauthorization%28%29): xin quyền foreground.
- [Apple — Core Location](https://developer.apple.com/documentation/corelocation): region, significant change và background considerations.
- [Apple — CLLocation](https://developer.apple.com/documentation/corelocation/cllocation): timestamp, horizontalAccuracy và dữ liệu fix.

### 38.3. Bảo mật và thiết kế ứng dụng

- [OWASP Mobile Application Security Verification Standard](https://mas.owasp.org/MASVS/): quyền, dữ liệu nhạy cảm, privacy và local storage.
- [Android Developers — Offline-first data layer](https://developer.android.com/topic/architecture/data-layer/offline-first): xử lý dữ liệu cục bộ và đồng bộ khi thiết bị offline.
- [Android Developers — UI layer state](https://developer.android.com/topic/architecture/ui-layer): ViewModel/state và event-driven architecture.

**Cảnh báo về phiên bản:** ví dụ có API của Google Play services, AndroidX, Android framework và iOS Core Location với những điều kiện tối thiểu khác nhau. Khi áp dụng vào sản phẩm phải đối chiếu **minSdk/targetSdk, Play services Location version, iOS deployment target, background service/permission policy và khả năng phần cứng thực**. Các code snippets được trình bày ở STEP 4, chưa chạy build hoặc Content QA chuyên môn; STEP 6 có trách nhiệm kiểm chứng chuyên sâu.

## 39. Kết luận

**Lựa chọn cập nhật một lần hay theo dõi liên tục phải xuất phát từ số điểm người dùng thực sự cần và thời gian phải giữ quyền truy cập vị trí.** Với thao tác **Ghim vị trí biên bản**, chọn one-shot có deadline, độ mới và độ chính xác rõ, kết thúc sau một fix hợp lệ hoặc lỗi/fallback. Với một **hành trình được người dùng chủ động bật**, tạo phiên continuous có chủ sở hữu, interval/distance/accuracy tiết kiệm pin, xử lý điểm đến muộn và dừng native cập nhật khi phiên kết thúc. Với các sự kiện chỉ quan tâm đến **vào/ra vùng**, đánh giá geofence/region monitoring thay cho GPS stream liên tục.

**Android** có getCurrentLocation và requestLocationUpdates trên Fused Location Provider, cùng LocationManager trên thiết bị không có Play services. **iOS** có requestLocation và start/stopUpdatingLocation của Core Location. Cả hai đều phải tôn trọng **quyền foreground/background, approximate/precise, Location Services, lifecycle, timeout, tuổi fix và độ chính xác thực**. Một request đã được phép chưa chứng minh có fix; một callback đã tới chưa chứng minh fix hợp lệ; và việc user đã bấm Dừng phải có hiệu lực kể cả khi callback cũ đến muộn. Thiết kế đúng giúp bản đồ phản ánh thông tin đáng tin, hành trình không bị làm giả bởi dữ liệu thiếu và ứng dụng tránh thu thập vị trí nhiều hơn điều người dùng mong muốn.
