# Phân biệt vị trí gần đúng, chính xác và nhu cầu nghiệp vụ

## 1. Vì sao “biết vị trí” chưa đủ cho một tính năng di động?

Một ứng dụng di động có thể dùng vị trí để gợi ý khu vực giao hàng, tự điền thành phố, hiển thị điểm lấy hàng trên bản đồ, điều hướng tài xế hoặc hỗ trợ xác nhận người giao hàng đã đến một địa điểm. Nhưng các mục tiêu đó **không đòi cùng mức độ chi tiết**, và hệ điều hành cho phép người dùng giới hạn việc chia sẻ vị trí.

Ví dụ xuyên suốt: ứng dụng giao nhận giả định **Delivery** có tài khoản nhân viên **A** thuộc tổ chức `org-1`, được phép xử lý đơn **73**. Nhân viên có thể chọn **“Dùng vị trí hiện tại”** hoặc nhập địa chỉ thủ công. Một điểm giao giả định nằm ở tâm vùng bán kính **300 m**. Sản phẩm muốn hỗ trợ nhận biết “có vẻ đã tới vùng giao”, nhưng **không được dùng một dấu chấm GPS đơn lẻ làm bằng chứng hoàn tất giao hàng**. Nhân viên **B** thuộc tài khoản khác, chỉ được phép xem đơn **91**.

Ba đường hành động có tính chất khác nhau:

- **Gợi ý khu vực:** chỉ cần khoảng quận/thành phố để lọc danh sách điểm giao; vị trí gần đúng thường đủ.
- **Dẫn đường tới điểm giao:** cần tọa độ đích do người dùng chọn/server cung cấp; vị trí **thiết bị hiện tại** có độ chính xác vừa đủ cho điều hướng tùy bối cảnh, và vẫn có thể thao tác thủ công.
- **Hỗ trợ xác nhận ở gần điểm giao:** nếu thật sự cần, phải xét **bán kính sai số, độ mới, mức quyền** và vị trí có thể giả lập; trường hợp không đủ chắc chắn cần bước thay thế, không tự gán “Đã giao”.

Bài này là **“Phân biệt vị trí gần đúng, chính xác và nhu cầu nghiệp vụ”** thuộc chương **“Vị trí và bản đồ”**, module **MOBILE_APPLICATION_DEVELOPMENT**. Nội dung gắn với thiết kế, kiểm thử và phát hành ứng dụng Android/iOS bằng SDK gốc, quyền truy cập, vòng đời, lưu trữ ngoại tuyến, tác vụ nền và khả năng dùng giải pháp đa nền tảng.

Các tài khoản, vùng giao, ngưỡng chất lượng và điểm tọa độ trong ví dụ là **dữ liệu học tập giả định**, không phải vị trí thực của người dùng, tiêu chuẩn an toàn hay chính sách đã ban hành. Không có yêu cầu phải thu thập vị trí người đọc bài.

### 1.1. Kết quả học tập

Sau bài, người học có thể:

1. Phân biệt **approximate/coarse permission**, **precise/fine permission** và **accuracy radius của một location fix**.
2. Thiết kế ma trận “nhu cầu nghiệp vụ → độ chính xác cần thiết → thời gian cần → quyền tối thiểu → phương án thay thế”.
3. Xử lý Android 12+ khi user chỉ cấp approximate dù app yêu cầu fine, đồng thời tách foreground và background location.
4. Xử lý iOS Core Location **When In Use/Always** độc lập với **Reduced/Full Accuracy**, biết khi nào mới xin temporary full accuracy.
5. Dùng `getCurrentLocation`/Core Location request một lần cho tác vụ theo yêu cầu thay vì bật tracking liên tục vô cớ.
6. Đánh giá **tọa độ, bán kính sai số, độ mới, quyền và ngữ cảnh**; tránh suy luận tọa độ chính xác là sự thật tuyệt đối.
7. Xử lý khoảng cách/vùng giao nhận theo ba trạng thái **có cơ sở ở trong / không rõ / có cơ sở ở ngoài**, cùng xác minh nghiệp vụ độc lập.
8. Giữ riêng tư, tránh gửi location trail không cần, scope dữ liệu A/B và kiểm thử điều kiện mất mạng, GPS yếu, permission đổi.

## 2. Ba khái niệm thường bị gộp làm một

| Thuật ngữ | Thực chất | Không thể suy ra |
| --- | --- | --- |
| **Vị trí gần đúng (approximate/coarse)** | OS giới hạn chi tiết vị trí được cung cấp cho ứng dụng | Mọi fix luôn có accuracy đúng một con số cố định |
| **Vị trí chính xác (precise/fine)** | OS cho phép app yêu cầu nguồn vị trí chi tiết hơn | GPS sẽ đúng từng mét trong nhà/tòa cao tầng |
| **Độ chính xác của fix (accuracy/uncertainty)** | Ước lượng sai số của **một lần đo cụ thể**, thường theo mét | Điểm thật chắc chắn nằm trong vòng tròn sai số |
| **Độ mới (freshness/age)** | Thời gian trôi kể từ lúc fix được đo | Fix mới là fix chất lượng tốt |
| **Tần suất (sampling/update rate)** | Số lần app muốn/nhận cập nhật | Mọi callback đến đúng khoảng mong muốn |
| **Bối cảnh thiết bị** | Trong nhà, đô thị, mạng yếu, power saving | Cấp permission mới sẽ tự sửa được mọi lỗi |
| **Quyền nghiệp vụ** | Account/server có cho thực hiện tác vụ không | OS cấp tọa độ nghĩa là account được giao mọi đơn |

Một fix có `latitude/longitude` với nhiều chữ số thập phân **không có nghĩa “chính xác”**: SDK luôn biểu diễn số thực tương đối chi tiết, kể cả khi OS đã làm mờ/ước lượng vùng. Ngược lại, user cấp precise permission nhưng điện thoại đang trong tầng hầm có thể nhận fix sai số hàng trăm mét.

### 2.1. Hai trục đánh giá độc lập

~~~mermaid
flowchart LR
    U["User/location authorization"] --> P["Coarse / Fine hoặc Reduced / Full"]
    P --> OS["OS location provider"]
    ENV["GPS, Wi-Fi, cell, indoor, multipath"] --> OS
    OS --> FIX["Location fix: lat/lon + accuracy + timestamp"]
    FIX --> QA["Kiểm tra fresh / credible / useful"]
    QA --> BIZ["Nhu cầu nghiệp vụ + vùng/rule"]
    AUTH["Server account/tenant authorization"] --> BIZ
    BIZ --> UI["Gợi ý / Cần xác minh / Manual fallback"]
~~~

**Quyền (permission) là giới hạn tối đa do người dùng/OS cho phép**, còn **độ tốt của một fix** phụ thuộc nguồn đo và môi trường. Hệ thống phải xử lý **cả hai**.

## 3. Nhu cầu nghiệp vụ quyết định dữ liệu tối thiểu

| Tính năng giả định | Mức vị trí thường đủ | Cần thời điểm nào? | Không có quyền thì sao? |
| --- | --- | --- | --- |
| Chọn tỉnh/thành phố/khu vực giao | Không cần GPS; cho chọn tay hoặc coarse | Khi user mở bộ lọc | Nhập thủ công |
| Tìm các kho hàng trong cùng quận | Coarse hoặc địa điểm người dùng chọn | Khi bấm “Kho gần đây” | Chọn quận, tìm theo tên |
| Xem bản đồ một điểm giao | Chỉ cần tọa độ **đích** có sẵn | Mở chi tiết đơn | Vẫn xem bản đồ được |
| Tạo đường dẫn chỉ đường | Có thể ủy quyền app bản đồ khác; vị trí nguồn theo app đó | Khi bấm “Dẫn đường” | User chọn điểm xuất phát |
| Hiện chấm xanh “vị trí tôi” | Coarse có thể đủ để định hướng khu vực | Khi bật “Vị trí tôi” | Không hiện chấm xanh, map vẫn dùng |
| Dẫn đường từng ngã rẽ trong app | Thường cần vị trí cập nhật tương đối chi tiết | Khi user chủ động điều hướng | Hướng dẫn tĩnh/mở app bản đồ |
| Gợi ý đến gần khu giao bán kính lớn | Coarse có thể đủ nếu sai số nhỏ so với vùng | Khi kiểm tra sự kiện | Thao tác thủ công |
| Cảnh báo rẽ vào cổng trong bán kính 30 m | Thường cần fine + fix chất lượng, vẫn có uncertainty | Tại thời điểm cần | Không tự kích hoạt, xem bản đồ/nhập tay |
| Xác nhận biên bản giao hàng | **GPS không phải bằng chứng duy nhất** | Khi user xác nhận | Mã OTP/chứng từ/đối chiếu server |
| Theo dõi đường đi nền liên tục | Nhu cầu đặc biệt cần đánh giá riêng | Khi ca làm được cho phép | Không được tự xin background chỉ để hiển thị nút |
| Hiển thị thời tiết khu vực | Approximate hoặc chọn địa danh | Khi user yêu cầu | Nhập tên địa điểm |

**Đừng thiết kế từ permission rồi tìm lý do để dùng.** Hãy thiết kế luồng nghiệp vụ, từ đó xác định dữ liệu **tối thiểu**. Một bản đồ điểm giao có thể hoạt động hoàn toàn từ địa chỉ của đơn hàng mà **không cần xin vị trí hiện tại** của thiết bị.

### 3.1. Điểm giao là dữ liệu khác vị trí thiết bị

- `destinationCoordinate` là thông tin của địa điểm giao, do người dùng/server xác nhận theo contract.
- `deviceLocation` là ước lượng vị trí thiết bị lúc đo, có permission và sai số riêng.
- `userSelectedPin` là vị trí được user kéo thả/chọn; không phải GPS fix và không được gắn accuracy giả.
- `serverAuthorizedDestination` là vị trí gắn với đơn mà backend cho phép tài khoản xem; không được dùng coordinate gần đó để suy ra quyền với một đơn khác.

Một app có thể hiển thị tuyến đường từ **địa chỉ nhập tay** mà không thu thập `deviceLocation`. Nếu cần GPS để bắt đầu điều hướng, hỏi đúng lúc và cho biết cách xử lý khi user chỉ cho approximate.

## 4. Accuracy radius của một mẫu không phải độ chính xác tuyệt đối

Android `Location.getAccuracy()` trả **bán kính ước lượng độ không chắc chắn ngang**, đơn vị **mét**, khi `hasAccuracy()` true. Tài liệu Android mô tả bán kính ở **mức tin cậy khoảng 68%**. iOS `CLLocation.horizontalAccuracy` cũng trả bán kính không chắc chắn ngang tính bằng mét; giá trị âm báo tọa độ không hợp lệ. Không tự áp cùng phần trăm 68% cho mọi provider/iOS fix nếu API không cam kết điều đó.

Giả sử một fix hiển thị:
- Tọa độ trung tâm: `P`.
- Bán kính sai số báo cáo: **40 m**.
- Đo **5 giây trước**.
- Thiết bị đang đứng gần lối vào khu giao.

Có thể vẽ một **vòng tròn bán kính 40 m quanh P** để diễn giải mức độ không chắc chắn. Nhưng **không** nói “thiết bị chắc chắn ở trong vòng tròn” hoặc “đúng tuyệt đối 40 m”; tín hiệu đô thị nhiều phản xạ, GNSS bị che, sensor/provider sai lệch hệ thống và spoofed/mock location có thể phá giả định thống kê.

### 4.1. Phân biệt bốn loại độ tin cậy

| Loại | Ví dụ | Câu hỏi |
| --- | --- | --- |
| Horizontal accuracy | `±40 m` ước lượng | Khoảng ngang có đủ cho tính năng? |
| Vertical accuracy | Độ cao ±? mét khi có | Có cần tầng/sàn, hay chỉ kiểm tra vùng 2D? |
| Age | `5 s` hoặc `15 phút` | Fix còn phù hợp với tốc độ di chuyển hiện tại không? |
| Authenticity/trust | Provider/mocking/context | Có bằng chứng nào hỗ trợ, có thể giả mạo không? |

**Không dùng altitude như một điều kiện GPS mặc định** để quyết định “đã lên tầng 5” nếu không có giải pháp trong nhà đáng tin. Horizontal accuracy không nói gì về sai số theo phương đứng.

### 4.2. Độ mới và độ chính xác không bù trừ đơn giản

- Fix **mới 1 giây** nhưng accuracy **1.500 m** vẫn không phù hợp để kết luận “đã tới trong 30 m”.
- Fix **accuracy 8 m** nhưng đo **25 phút trước** không mô tả “vị trí hiện tại” khi tài xế có thể đã di chuyển.
- Hai fix đều accuracy 15 m nhưng một fix có timestamp không hợp lệ hoặc thuộc account/phiên khác cần bị loại.
- Đường map **zoom sâu** không làm một fix coarse trở thành precise; chỉ phóng to đồ họa.

## 5. Vị trí gần đúng/chi tiết không tương đương một ngưỡng mét cố định

Không có quy tắc “approximate luôn là 3 km, precise luôn là 5 m” dùng chung Android/iOS. Cả cơ chế làm mờ, nguồn định vị, độ trễ, môi trường, phiên bản OS lẫn chính sách provider ảnh hưởng kết quả.

| Trạng thái | Android | iOS | Điều không nên làm |
| --- | --- | --- | --- |
| Chỉ approximate | `ACCESS_COARSE_LOCATION`; Android 12+ user chọn Approximate khi app yêu cầu Fine | `CLAccuracyAuthorization.reducedAccuracy` | Lấy nhiều fix/zoom map nhằm tái dựng vị trí chính xác bị giới hạn |
| OS cho dùng precise | `ACCESS_FINE_LOCATION` được cấp | `.fullAccuracy` | Khẳng định accuracy thực tế luôn tốt |
| Người dùng đổi coarse từ precise | Permission state thay đổi, Android 12+ có thể **khởi động lại process** | Accuracy authorization có thể đổi theo Settings/OS | Giữ biến `hasFine=true` trong RAM mãi mãi |
| App chỉ yêu cầu coarse | Xin coarse khi bài toán đủ với khu vực | Có thể đặt reduced default theo Info.plist khi phù hợp | Xin fine trước rồi mới giải thích |
| Cần chính xác tạm thời | Hỏi nâng từ approximate lên precise qua quy trình đúng lúc | `requestTemporaryFullAccuracyAuthorization` với purpose key | Hỏi lại liên tục khi user từ chối |

**Hành động cần dựa vào fix thực nhận** và policy. Không dùng một Boolean `precisePermissionGranted` làm quyết định “ở trong geofence”; cũng không tự động từ chối mọi coarse fix nếu chỉ cần một vùng rộng.

## 6. Xây “hợp đồng nhu cầu vị trí” cho từng hành động

Trước khi gọi Location API, định nghĩa yêu cầu tối thiểu cho tác vụ.

~~~text
LocationNeed {
  purpose: "gợi ý khu vực" | "xem vị trí tôi" |
           "hỗ trợ xác nhận đã gần điểm giao"
  requiresCurrentDeviceLocation: true/false
  minAuthorization: none | approximate | precise
  maxFixAge: duration
  maxHorizontalUncertainty: meters | not-applicable
  evaluationGeometry: none | circle | polygon
  foregroundOnly: true/false
  allowManualAlternative: true/false
  retention: none | single-result | explicit-session
  serverAuthorizationRequired: true/false
}
~~~

Các trường là **mô hình thiết kế**, không phải một class có sẵn của Android/iOS. Nếu action chỉ xem map của điểm giao, `requiresCurrentDeviceLocation=false`, tránh xin quyền.

Ví dụ policy **giả định**:

| Action | Permission ưu tiên | Fix age tối đa | Accuracy mong muốn | Fallback |
| --- | --- | --- | --- | --- |
| Gợi ý kho trong khu vực | Coarse/Reduced | 10 phút, nếu có | Có thể chấp nhận vài km | Chọn quận |
| Đặt tâm “Vị trí tôi” trên map | Coarse trước | 2 phút | Tuỳ mức zoom/UX | Nhập địa chỉ |
| Kiểm tra hỗ trợ vùng giao bán kính 300 m | Fine/Full nếu user đồng ý và cần | **15 giây** | **≤100 m** theo policy | OTP/ảnh chứng từ/nhập tay |
| Vị trí điểm giao từ server | **Không cần GPS** | Theo version đơn hàng | Chất lượng dữ liệu server | User chỉnh pin được phép |
| Dẫn đường liên tục | Theo chức năng/navigation | Cần cập nhật trong ca | Tùy chuyển động/tốc độ | Mở app bản đồ ngoài |

Các ngưỡng **15 giây, 100 m, 300 m** chỉ là ví dụ minh họa để test. Chúng **không thể chứng minh pháp lý** người dùng đã tới địa chỉ.

### 6.1. Thiết kế rào chắn nâng cấp quyền

Một nút “Xác nhận gần điểm giao” có thể cần precise trong một số trường hợp, nhưng luồng hợp lý là:

1. User bấm tính năng cần vị trí.
2. App giải thích vì sao vị trí **gần đúng có thể không đủ** cho vùng nhỏ.
3. Nếu có quyền precise, thử lấy fix và đánh giá uncertainty.
4. Nếu chỉ có approximate, **không tự xem là lỗi**: đưa tùy chọn nâng chính xác hoặc đi theo luồng thủ công.
5. Khi user từ chối nâng, không lặp popup; vẫn cho hoàn thành theo quy trình xác thực thay thế.
6. Sau phiên kiểm tra, không giữ GPS polling hay history không cần.

## 7. Android: quyền vị trí là thời gian truy cập và mức chi tiết

Trên Android, ít nhất cần phân biệt hai nhóm:

1. **Mức chi tiết foreground:** `ACCESS_COARSE_LOCATION` cho approximate; `ACCESS_FINE_LOCATION` cho fine khi thực sự được cấp.
2. **Thời gian truy cập:** foreground/while-in-use, one-time hoặc background access theo chính sách Android và `ACCESS_BACKGROUND_LOCATION` khi use case hợp lệ.

Một app có thể được cấp location khi foreground nhưng **không có quyền đọc liên tục khi background**. Trái lại, background location có thể chỉ ở **mức coarse** nếu user chỉ cho coarse ở foreground.

### 7.1. Android 12+ cho phép user ép về approximate

Trên Android 12 (API 31)+, user có thể chọn **Approximate** dù ứng dụng yêu cầu fine. Tài liệu Android hướng dẫn khi cần xin fine thì **yêu cầu `ACCESS_FINE_LOCATION` và `ACCESS_COARSE_LOCATION` cùng lượt**, không chỉ xin fine đơn lẻ. Kết quả có thể là:

- Coarse = granted, Fine = not granted → ứng dụng chỉ có approximate.
- Coarse = granted, Fine = granted → có quyền mức fine (độ tốt fix vẫn cần kiểm tra).
- Cả hai denied → không có quyền; dùng fallback.
- One-time permission chỉ kéo dài theo chính sách OS; không ghi `granted` bất biến vào DB.
- User đổi Precise → Approximate trong Settings có thể làm **process app bị restart**; phải reload permission/repository trên cold start.

**Khuyến nghị:** nếu chỉ gợi ý khu vực, hãy xin **coarse** ngay từ đầu. Không gọi fine vì “biết đâu sau này cần”.

### 7.2. Android manifest theo chức năng thật

~~~xml
<manifest xmlns:android="http://schemas.android.com/apk/res/android">
    <!-- Cần khi tính năng dùng vị trí gần đúng. -->
    <uses-permission
        android:name="android.permission.ACCESS_COARSE_LOCATION" />

    <!-- Chỉ thêm nếu thực sự có tính năng đòi hỏi Fine. -->
    <uses-permission
        android:name="android.permission.ACCESS_FINE_LOCATION" />

    <application>
        <!-- Activities / services do project khai báo -->
    </application>
</manifest>
~~~

Đây là **đoạn cấu hình minh họa**. Nếu app không cần fine, bỏ hẳn `ACCESS_FINE_LOCATION`. Nếu cần background, cần thiết kế/permission/service khác và điều kiện Play policy; không tự thêm `ACCESS_BACKGROUND_LOCATION` chỉ vì ứng dụng giao hàng có màn bản đồ.

### 7.3. Request coarse trước khi cần, fine chỉ đúng lúc

Khi user bấm “Kho gần đây”, app chỉ xin coarse. Khi user mở “Xác minh vị trí trong vùng 300 m” và thực sự cần độ chi tiết hơn, mới đề xuất fine và nêu lý do cụ thể. Nếu user từ chối, chuyển sang bước chứng từ/OTP/manual thay vì khóa toàn app.

## 8. Kotlin: xin quyền Android và phân loại kết quả **thực nhận**

~~~kotlin
import android.Manifest
import android.content.pm.PackageManager
import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.result.contract.ActivityResultContracts
import androidx.core.content.ContextCompat

class LocationPermissionActivity : ComponentActivity() {

    private val requestCoarse = registerForActivityResult(
        ActivityResultContracts.RequestPermission()
    ) {
        reportCurrentPermission()
    }

    private val requestPrecise = registerForActivityResult(
        ActivityResultContracts.RequestMultiplePermissions()
    ) {
        // Không suy ra Fine được cấp chỉ vì dialog đã đóng.
        reportCurrentPermission()
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        reportCurrentPermission()
    }

    fun findNearbyWarehouses() {
        if (!hasCoarseOrFine()) {
            requestCoarse.launch(
                Manifest.permission.ACCESS_COARSE_LOCATION
            )
        } else {
            onPermissionAvailableForArea()
        }
    }

    fun verifyNearDeliveryZone() {
        if (!hasFine()) {
            // Chỉ gọi sau user intent + rationale phù hợp.
            requestPrecise.launch(
                arrayOf(
                    Manifest.permission.ACCESS_FINE_LOCATION,
                    Manifest.permission.ACCESS_COARSE_LOCATION
                )
            )
        } else {
            onPermissionAvailableForZone()
        }
    }

    private fun hasFine(): Boolean =
        ContextCompat.checkSelfPermission(
            this, Manifest.permission.ACCESS_FINE_LOCATION
        ) == PackageManager.PERMISSION_GRANTED

    private fun hasCoarseOrFine(): Boolean =
        hasFine() ||
            ContextCompat.checkSelfPermission(
                this, Manifest.permission.ACCESS_COARSE_LOCATION
            ) == PackageManager.PERMISSION_GRANTED

    private fun reportCurrentPermission() {
        when {
            hasFine() -> onPermissionAvailableForZone()
            hasCoarseOrFine() -> onPermissionAvailableForArea()
            else -> showManualAlternative()
        }
    }

    private fun onPermissionAvailableForArea() {
        // Chỉ chạy nếu đúng action/UX đang chờ;
        // demo này chưa giữ pendingAction.
    }

    private fun onPermissionAvailableForZone() {
        // Lấy fix một lần rồi check age/accuracy/geometry.
    }

    private fun showManualAlternative() {
        // Cho chọn khu vực/pin hoặc xác thực bằng cách khác.
    }
}
~~~

**Giới hạn ví dụ:** flow thực phải lưu `pendingAction` theo lifecycle, phân biệt “xin Coarse cho kho” với “xin Fine cho đơn 73”, tránh callback của lần xin quyền trước tự kích hoạt tác vụ sau. `reportCurrentPermission()` hiện minh họa phân loại quyền; **không nên tự khởi chạy location request** nếu user không còn ở màn đó. Phải có rationale/Settings UX cho denial theo quy tắc Android, kiểm tra permission mỗi lần cần và không nhắc xin liên tục. Khi user downgrade Precise → Approximate, app process có thể restart nên action cần được khôi phục từ state bền vững/explicit user intent.

### 8.1. Điểm quan trọng về fine-only request

Trên Android 12+, không chỉ gọi `RequestPermission(ACCESS_FINE_LOCATION)` một mình khi nâng quyền precise; theo hướng dẫn chính thức, xin **cả Fine và Coarse trong cùng request**. Trên Android phiên bản cũ hơn, hành vi dialog/permission có thể khác nên kiểm thử trên support matrix. Nếu chỉ cần coarse, xin coarse đơn lẻ là phù hợp.

## 9. Android: đọc một location fix bằng Fused Location Provider

`FusedLocationProviderClient` (Google Play services) hỗ trợ yêu cầu vị trí **một lần** hoặc cập nhật liên tục, tổng hợp nguồn GPS/Wi-Fi/cell tùy thiết bị. Đây là API của **Google Play services**, không đồng nhất với Android framework `LocationManager` có sẵn trên mọi Android; thiết bị không có Google Play services cần cân nhắc framework/provider/fallback phù hợp.

### 9.1. `getLastLocation` khác `getCurrentLocation`

| API | Nghĩa | Không nên giả định |
| --- | --- | --- |
| `getLastLocation()` | Lấy fix **đã cache**, có thể rất cũ hoặc null | “Last” nghĩa là “đang ở đây” |
| `getCurrentLocation(...)` | Tìm fix đủ mới theo request, có thể trả cached nếu còn phù hợp hoặc tìm mới | Luôn trả fix, luôn ở mức fine hoặc luôn nhanh |
| `requestLocationUpdates(...)` | Streaming cập nhật trong một khoảng sử dụng | OS sẽ cho chạy 24/7 trong background |
| `getLocationAvailability()` | Ước lượng khả năng lấy vị trí | Bảo đảm fix tiếp theo thành công |

Với một nút “Lấy vị trí tôi” hoặc “Kiểm tra khu giao”, ưu tiên **one-shot** thay vì để listener cập nhật liên tục cả ca.

### 9.2. Kotlin: Fused Location request với granularity theo quyền

~~~kotlin
import android.Manifest
import android.content.Context
import android.content.pm.PackageManager
import android.location.Location
import androidx.core.content.ContextCompat
import com.google.android.gms.location.CurrentLocationRequest
import com.google.android.gms.location.FusedLocationProviderClient
import com.google.android.gms.location.Granularity
import com.google.android.gms.location.Priority
import com.google.android.gms.tasks.CancellationTokenSource

class OneShotLocationReader(
    private val context: Context,
    private val fused: FusedLocationProviderClient
) {
    fun requestOne(
        onFix: (Location?) -> Unit,
        onError: (Throwable) -> Unit
    ): CancellationTokenSource? {
        val coarse = ContextCompat.checkSelfPermission(
            context, Manifest.permission.ACCESS_COARSE_LOCATION
        ) == PackageManager.PERMISSION_GRANTED

        val fine = ContextCompat.checkSelfPermission(
            context, Manifest.permission.ACCESS_FINE_LOCATION
        ) == PackageManager.PERMISSION_GRANTED

        if (!coarse && !fine) {
            onError(SecurityException("Chưa có quyền vị trí"))
            return null
        }

        val source = CancellationTokenSource()
        val request = CurrentLocationRequest.Builder()
            .setPriority(Priority.PRIORITY_BALANCED_POWER_ACCURACY)
            .setGranularity(Granularity.GRANULARITY_PERMISSION_LEVEL)
            .setMaxUpdateAgeMillis(5_000L)
            .setDurationMillis(12_000L)
            .build()

        try {
            fused.getCurrentLocation(request, source.token)
                .addOnSuccessListener { location ->
                    onFix(location) // Có thể null; còn phải QA fix.
                }
                .addOnFailureListener { error ->
                    onError(error)
                }
        } catch (e: SecurityException) {
            onError(e)
            return null
        }
        return source
    }
}
~~~

**Ý nghĩa tham số trong ví dụ:**
- `GRANULARITY_PERMISSION_LEVEL` tôn trọng mức chi tiết mà người dùng cấp, **không ép trả fine**.
- `PRIORITY_BALANCED_POWER_ACCURACY` ưu tiên cân bằng năng lượng; không đồng nghĩa mỗi fix sẽ đạt 100 m.
- `maxUpdateAgeMillis=5_000` cho phép tận dụng fix cache đủ mới theo request; không làm tuổi fix được nhận tự động bằng 0.
- `durationMillis=12_000` là ngân sách chờ mong muốn theo provider, không bảo đảm luôn nhận fix.
- `CancellationTokenSource` nên hủy khi user rời màn/request hết giá trị.
- Đây là ví dụ cho **một request foreground theo user intent**. Chưa có `LocationServices.getFusedLocationProviderClient(context)` wiring, coroutine wrapper, callback executor, lifecycle cancellation hay measurement logger.

Khi app chỉ có coarse, request permission-level granularity vẫn có thể cung cấp vị trí gần đúng. Nếu use case thật cần fix chi tiết và người dùng đã cấp Fine, có thể điều chỉnh priority tương ứng **trong giới hạn năng lượng/latency**, nhưng trước tiên kiểm tra chất lượng thực nhận.

## 10. Android location fix: timestamp, accuracy và độ mới

Đối với `android.location.Location`, cần đọc **từng fix**:

- `latitude` hợp lệ [-90,90], `longitude` hợp lệ [-180,180].
- `hasAccuracy()` true rồi mới dùng `accuracy` (bán kính m).
- `elapsedRealtimeNanos` hỗ trợ tính **age bằng đồng hồ monotonic** của thiết bị.
- `time` là wall-clock time của fix, **không nên là nguồn chính để tính age** khi user sửa ngày giờ.
- `provider`/`isMock` (khi cần và theo API) chỉ là một số dấu hiệu nguồn/kiểm thử, không xác minh chống gian lận toàn diện.
- Không được dùng vị trí **null**, fix thiếu accuracy hoặc timestamp bất thường để tự gắn vào bản ghi Confirmed.

### 10.1. Kotlin: chuyển một fix thành mẫu đã đánh giá về độ mới

~~~kotlin
import android.location.Location
import android.os.SystemClock

data class CandidateFix(
    val latitude: Double,
    val longitude: Double,
    val horizontalAccuracyMeters: Double,
    val ageMillis: Long
)

fun normalizeAndroidLocation(
    location: Location,
    nowElapsedNanos: Long = SystemClock.elapsedRealtimeNanos()
): CandidateFix? {
    if (!location.hasAccuracy()) return null

    val lat = location.latitude
    val lon = location.longitude
    val radius = location.accuracy.toDouble()
    if (!lat.isFinite() || lat !in -90.0..90.0 ||
        !lon.isFinite() || lon !in -180.0..180.0 ||
        !radius.isFinite() || radius < 0.0
    ) return null

    val eventNs = location.elapsedRealtimeNanos
    if (eventNs <= 0L ||
        nowElapsedNanos < eventNs
    ) return null

    val ageMillis = (nowElapsedNanos - eventNs) / 1_000_000L

    return CandidateFix(
        latitude = lat,
        longitude = lon,
        horizontalAccuracyMeters = radius,
        ageMillis = ageMillis
    )
}
~~~

**Giới hạn:** đây là adapter cho fix lấy từ provider đang được tin dùng **trong một device/time base**. Không persist `elapsedRealtimeNanos` rồi so với monotonic clock sau reboot; timestamp của hai thiết bị cũng không thể đem so trực tiếp. Production cần check source/account/query generation, privacy policy và cách phát hiện mock data theo threat model, thay vì chỉ kiểm tra finite. `ageMillis` không chứng minh người dùng đứng yên; app cần xác định ngưỡng tuổi theo nghiệp vụ.

### 10.2. Vì sao không lấy Location từ cache rồi đặt độ mới = 0?

Một fix có accuracy 20 m lúc A đứng ở kho, 20 phút sau A đã rời kho 5 km. Nếu app gọi `getLastLocation` và tự gán “Vị trí hiện tại”, nó có thể gợi ý sai hoặc báo gần điểm giao. **Accuracy đo tại thời điểm cũ không bảo đảm accuracy vị trí hiện tại** sau khi đã di chuyển.

## 11. Android: foreground, background và giới hạn nguồn cập nhật

Các chế độ permission và background không đồng nghĩa:

| Trạng thái | Khả năng thường gặp | Điều cần chú ý |
| --- | --- | --- |
| Chỉ có foreground coarse | Vị trí gần đúng khi app đang được sử dụng | Không tự tăng lên fine |
| Foreground fine được cấp | Có thể yêu cầu vị trí chi tiết hơn | Fix vẫn có sai số |
| Background location được cấp phù hợp | OS có thể cho app dùng location khi background theo chính sách | Không cam kết callback liên tục/đúng giờ |
| User chỉ cấp coarse, app có background | Background cũng chỉ có approximate | Không lách user choice |
| Có foreground service hợp lệ | Một số trường hợp được tính như foreground usage theo OS/permission | Service type/notification/launch restrictions theo API |
| Doze/battery restrictions | Cập nhật có thể trễ hoặc hạn chế | Không dùng như timer/geofence tuyệt đối |
| App force-stop | Package ở trạng thái stopped theo OS | Không hứa job location tự chạy tới khi app được khởi động lại |

Từ Android 11 (API 30)+, luồng xin `ACCESS_BACKGROUND_LOCATION` phải tách khỏi foreground location; hệ thống không cấp background cùng request foreground. Chính sách Android/Google Play còn giới hạn use case background: **không xin quyền luôn chạy chỉ để hiển thị bản đồ khi app đang mở**.

### 11.1. Background coarse không biến thành fine

Nếu người dùng chọn approximate cho location foreground, việc được cấp background location **không nâng cấp độ chi tiết**. Với việc kiểm tra vùng giao bán kính 300 m, background geofence có thể gây false positives/false negatives hoặc không kích hoạt đúng lúc, tùy accuracy, nguồn, pin và điều kiện OS. Vì vậy không dùng trigger như “bằng chứng đã giao”, mà như **gợi ý cần user xác nhận**.

### 11.2. LocationSettings, GPS và provider availability

Permission được cấp **không bảo đảm Location Services đang bật** hoặc thiết bị có GPS fix. Với Google Play services, có thể dùng SettingsClient/LocationSettingsRequest để đánh giá cài đặt cần thiết và đề xuất resolution theo UX. Nếu người dùng không muốn bật GPS, app phải có manual alternative phù hợp. Không tự đưa user vào vòng lặp prompt Settings liên tục.

## 12. iOS: quyền thời gian và quyền độ chính xác là hai trục riêng

Với Core Location, không trộn:

1. **Authorization thời gian:** `CLAuthorizationStatus` như `.notDetermined`, `.authorizedWhenInUse`, `.authorizedAlways`, `.denied`, `.restricted`.
2. **Authorization độ chi tiết:** `CLAccuracyAuthorization` là `.fullAccuracy` hoặc `.reducedAccuracy` (iOS 14+).
3. **Mong muốn của app:** `CLLocationManager.desiredAccuracy` là lựa chọn về nguồn/độ chính xác/chi phí; **không phải permission**.

Nếu `manager.accuracyAuthorization == .reducedAccuracy`, đặt `desiredAccuracy = kCLLocationAccuracyBest` **không nâng được độ chi tiết**; OS vẫn chỉ cấp reduced theo policy. Cần một hành động người dùng rõ ràng để cân nhắc xin temporary full accuracy.

### 12.1. Info.plist được cấu hình theo đúng nhu cầu

~~~xml
<dict>
    <key>NSLocationWhenInUseUsageDescription</key>
    <string>Cho phép dùng vị trí khi bạn chọn tìm điểm giao gần đây.</string>

    <!-- Chỉ cần nếu ứng dụng thực sự xin full accuracy tạm. -->
    <key>NSLocationTemporaryUsageDescriptionDictionary</key>
    <dict>
        <key>VerifyDeliveryZone</key>
        <string>Dùng vị trí chi tiết tạm thời để hỗ trợ kiểm tra vùng giao.</string>
    </dict>
</dict>
~~~

Đây là **đoạn minh họa các key bên trong Info.plist**, không phải toàn bộ tệp plist của app. `NSLocationWhenInUseUsageDescription` phục vụ yêu cầu When In Use. Nếu thật sự cần Always/background location, cần bổ sung cấu hình, purpose strings và background modes **theo các quy tắc riêng**, không copy các key minh họa rồi tự hứa chạy nền.

### 12.2. Reduced accuracy là lựa chọn hợp lệ

Với tính năng lọc kho theo quận, reduced accuracy là bình thường; app nên chỉ dùng chất lượng cần thiết. Nếu user từ chối full accuracy cho xác minh vùng giao, không ép lặp prompt. UX phải cho phép chọn pin/địa chỉ và chứng từ thay thế.

## 13. Swift: yêu cầu vị trí một lần với Core Location

Ví dụ sau sử dụng `CLLocationManager.requestLocation()` cho một thao tác có chủ đích, chỉ sau khi When In Use được cấp. Code kiểm tra `authorizationStatus`, `accuracyAuthorization`, timestamp và `horizontalAccuracy`. Việc cập nhật UI/actor và hủy sau khi rời màn là trách nhiệm integration.

~~~swift
import CoreLocation
import Foundation

struct LocationFix: Equatable {
    let latitude: Double
    let longitude: Double
    let horizontalAccuracyMeters: Double
    let ageSeconds: TimeInterval
    let reducedPermission: Bool
}

final class OneShotLocationManager: NSObject,
    CLLocationManagerDelegate {

    private let manager = CLLocationManager()
    var onResult: ((LocationFix?) -> Void)?
    var onError: ((String) -> Void)?

    override init() {
        super.init()
        manager.delegate = self
        manager.desiredAccuracy = kCLLocationAccuracyHundredMeters
    }

    func requestForUserAction() {
        guard CLLocationManager.locationServicesEnabled() else {
            onError?("Dịch vụ vị trí đang tắt")
            return
        }

        switch manager.authorizationStatus {
        case .authorizedWhenInUse, .authorizedAlways:
            manager.requestLocation()

        case .notDetermined:
            manager.requestWhenInUseAuthorization()

        case .denied, .restricted:
            onError?("Chưa được phép sử dụng vị trí")

        @unknown default:
            onError?("Trạng thái quyền vị trí chưa hỗ trợ")
        }
    }

    func locationManagerDidChangeAuthorization(
        _ manager: CLLocationManager
    ) {
        switch manager.authorizationStatus {
        case .authorizedWhenInUse, .authorizedAlways:
            manager.requestLocation()
        case .denied, .restricted:
            onError?("Không có quyền vị trí")
        default:
            break
        }
    }

    func locationManager(
        _ manager: CLLocationManager,
        didUpdateLocations locations: [CLLocation]
    ) {
        guard let location = locations.last else {
            onResult?(nil)
            return
        }

        let lat = location.coordinate.latitude
        let lon = location.coordinate.longitude
        let accuracy = location.horizontalAccuracy
        let age = Date().timeIntervalSince(location.timestamp)

        guard CLLocationCoordinate2DIsValid(location.coordinate),
              lat.isFinite, lon.isFinite,
              accuracy.isFinite, accuracy >= 0,
              age.isFinite, age >= 0 else {
            onResult?(nil)
            return
        }

        onResult?(
            LocationFix(
                latitude: lat,
                longitude: lon,
                horizontalAccuracyMeters: accuracy,
                ageSeconds: age,
                reducedPermission:
                    manager.accuracyAuthorization == .reducedAccuracy
            )
        )
    }

    func locationManager(
        _ manager: CLLocationManager,
        didFailWithError error: Error
    ) {
        onError?("Không lấy được vị trí hiện tại")
    }
}
~~~

**Các giới hạn phải hiểu:**

- `CLLocationManager.locationServicesEnabled()` và quyền app là **hai điều kiện khác nhau**.
- `manager.requestLocation()` có thể thất bại, trả fix cũ/không phù hợp, hoặc callback hơn một location; kiểm tra age/accuracy theo từng fix.
- `Date()` là wall clock; age iOS ở đây chỉ là **ước lượng**, cần chính sách xử lý đồng hồ thay đổi; Android có monotonic clock cho fix age trên cùng thiết bị.
- Khi user chỉ cấp Reduced, `desiredAccuracy` không ép Full.
- Hàm `locationManagerDidChangeAuthorization` có thể được gọi do Settings thay đổi ngay khi không có action chờ; production cần **pending request/scene generation guard**, không tự động đọc vị trí mỗi lần quyền thay đổi.
- Class cần được giữ sống cho tới khi callback hoàn tất và hủy/stop theo lifecycle; callback phải đưa về actor/thread thích hợp để cập nhật SwiftUI.
- Không dùng controller này để theo dõi nền lâu dài: đó là feature/permission khác.

## 14. iOS: chỉ xin Full Accuracy tạm thời cho một lý do cụ thể

Khi người dùng đã cấp When In Use nhưng chỉ cho Reduced Accuracy, Core Location hỗ trợ `requestTemporaryFullAccuracyAuthorization(withPurposeKey:)`. Chỉ nên gọi khi action thực sự cần độ chi tiết hơn, ví dụ user đang chủ động kiểm tra khu giao có bán kính nhỏ và có manual fallback.

~~~swift
import CoreLocation

func askForPreciseDeliveryCheck(
    manager: CLLocationManager
) {
    guard manager.authorizationStatus == .authorizedWhenInUse ||
          manager.authorizationStatus == .authorizedAlways
    else {
        return // Xin When In Use đúng luồng trước.
    }

    guard manager.accuracyAuthorization == .reducedAccuracy
    else {
        return // Đã có Full, không cần prompt.
    }

    // "VerifyDeliveryZone" phải trùng key trong
    // NSLocationTemporaryUsageDescriptionDictionary.
    manager.requestTemporaryFullAccuracyAuthorization(
        withPurposeKey: "VerifyDeliveryZone"
    ) { error in
        // Xử lý kết quả/denial/error, sau đó kiểm tra lại
        // manager.accuracyAuthorization trên delegate/thread
        // phù hợp trước khi dùng location cho business.
        // Không mặc định error == nil nghĩa user đã chọn Full.
    }
}
~~~

**Không** hiện prompt này khi user chỉ mở bộ lọc danh sách kho. Khi thiếu key trong `Info.plist` hoặc app ở background, lời gọi có thể thất bại theo quy tắc API; xử lý như **không nâng quyền**, không lặp cố gắng. Temporary Full **không nâng thời gian truy cập thành Always**, không làm một fix kém chất lượng trở thành chính xác và không có nghĩa app được giữ vị trí vô hạn.

### 14.1. Full/reduced accuracy và region monitoring

Tài liệu Apple nêu rằng khi app đang ở mức `.reducedAccuracy`, việc đặt `desiredAccuracy` cao hơn không giúp có vị trí full; **region monitoring và beacon ranging không hoạt động như ở mức Full**. Thiết kế geofence iOS phải có **fallback/trạng thái không khả dụng** khi user chọn Reduced, không kết luận “không có sự kiện” là “người giao chưa tới”.

## 15. Khoảng cách trên bản đồ: đừng trừ latitude/longitude như mét

Tọa độ vĩ độ/kinh độ là **góc**, không phải khoảng cách phẳng theo mét. Một độ kinh độ tại xích đạo khác về chiều dài so với một độ ở vĩ độ cao. Nếu cần kiểm tra khoảng cách giữa điểm giao và location fix, dùng công thức địa lý phù hợp hoặc thư viện SDK đã được kiểm thử.

Với khoảng cách nhỏ/vừa, **haversine** trên quả cầu là một mô hình gần đúng hữu ích:

\[
\begin{aligned}
\Delta \phi &= \phi_2-\phi_1,\qquad
\Delta\lambda = \lambda_2-\lambda_1,\\
a&=\sin^2(\Delta\phi/2)+
\cos\phi_1\cos\phi_2\sin^2(\Delta\lambda/2),\\
d&=2R\operatorname{atan2}(\sqrt a,\sqrt{1-a}),
\end{aligned}
\]

trong đó các góc dùng **radian**, `R ≈ 6.371.000 m` là bán kính Trái Đất gần đúng. Đây là khoảng cách **đường chim bay**, không phải khoảng cách đi đường, thời gian tới, đường quanh tòa nhà hoặc vị trí bên trong một tầng.

### 15.1. Kotlin: hàm khoảng cách thuần để test

~~~kotlin
import kotlin.math.asin
import kotlin.math.cos
import kotlin.math.min
import kotlin.math.max
import kotlin.math.pow
import kotlin.math.sin
import kotlin.math.sqrt

fun greatCircleDistanceMeters(
    lat1: Double, lon1: Double,
    lat2: Double, lon2: Double
): Double? {
    val values = listOf(lat1, lon1, lat2, lon2)
    if (values.any { !it.isFinite() } ||
        lat1 !in -90.0..90.0 ||
        lat2 !in -90.0..90.0 ||
        lon1 !in -180.0..180.0 ||
        lon2 !in -180.0..180.0
    ) return null

    val p1 = Math.toRadians(lat1)
    val p2 = Math.toRadians(lat2)
    val dLat = p2 - p1
    val dLon = Math.toRadians(lon2 - lon1)

    val a = sin(dLat / 2).pow(2.0) +
        cos(p1) * cos(p2) * sin(dLon / 2).pow(2.0)
    val safeA = min(1.0, max(0.0, a))

    return 2.0 * 6_371_000.0 *
        asin(sqrt(safeA))
}
~~~

Hàm thuần này thích hợp **đơn vị và kiểm thử chính sách**; khi production có yêu cầu chính xác cao trên ellipsoid/địa hình, dùng SDK geodesic phù hợp và xác minh đặc tả. `asin(sqrt(a))` tương đương haversine trong miền hợp lệ; clamp chống lỗi làm tròn khi hai điểm gần đối cực.

### 15.2. Bản đồ đẹp không sửa được tín hiệu location

Đường đi thực tế có thể **dài hơn** `greatCircleDistanceMeters` rất nhiều vì đường vòng, sông, cầu, rào chắn, giao thông và hạ tầng. Một vùng giao bán kính 300 m tính theo đường chim bay không nói tài xế có thể tiếp cận lối vào trong 300 m đường đi. Nếu nghiệp vụ yêu cầu thời gian/tuyến đường, phải dùng **routing** và dữ liệu đường đúng loại, không lấy GPS accuracy circle làm ETA.

## 16. Đưa bán kính sai số vào quyết định vùng giao, không chỉ so khoảng cách

Giả sử vùng giao có tâm `C`, bán kính `R = 300 m`. Vị trí thiết bị được biểu diễn bằng:
- Điểm ước lượng `P`.
- Khoảng cách từ P đến C là `d` mét.
- Bán kính sai số ngang ước lượng là `a` mét.
- Độ mới của fix là `t` giây.

Một quy tắc hình học **để tạo gợi ý** (không phải chứng nhận vị trí thật) là:

\[
\begin{cases}
d+a \le R &\Rightarrow\text{“có cơ sở cho là ở trong”},\\
d-a > R   &\Rightarrow\text{“có cơ sở cho là ở ngoài”},\\
\text{còn lại} &\Rightarrow\text{“không rõ ở phía nào biên”}.
\end{cases}
\]

**Giới hạn của suy luận:** vòng tròn `a` là một **ước lượng thống kê**; chưa chắc chứa vị trí thật, và lỗi không luôn phân bố tròn/đều. Vì vậy các kết quả `WithinCandidate`/`OutsideCandidate` chỉ là **phân loại hỗ trợ UX**, không phải kết luận tuyệt đối hay bằng chứng pháp lý rằng người giao hàng có/không ở khu vực.

### 16.1. Tính tay ba ví dụ

| Fix | d tới tâm | a sai số | Khoảng cách có thể xét theo mô hình [max(0,d−a), d+a] | Kết quả hỗ trợ |
| --- | ---: | ---: | ---: | --- |
| **F1** | 240 m | 30 m | **[210,270] m** | Cả vùng ước lượng nằm trong R=300 → `WithinCandidate` |
| **F2** | 280 m | 40 m | **[240,320] m** | Vòng sai số cắt biên → `BoundaryUncertain` |
| **F3** | 370 m | 40 m | **[330,410] m** | Vùng ước lượng nằm ngoài → `OutsideCandidate` |
| **F4** | 80 m | 1.200 m | **[0,1280] m** | Fix quá thô cho tác vụ vùng 300 m; không thể kết luận |
| **F5** | 240 m | 20 m | **[220,260] m**, nhưng đo 35 phút trước | **Stale**, không dùng làm vị trí hiện tại |

`F5` minh họa vì sao phải **kiểm tra freshness trước khi tính geometry**. Với policy trong bài, fix có age quá 15 giây sẽ bị từ chối để xác minh vùng, ngay cả khi accuracy nhìn có vẻ rất tốt.

### 16.2. Số “68%” không biến vòng sai số thành vùng chắc chắn

Với Android, `Location.getAccuracy()` dùng ước lượng độ tin cậy **68% cho bán kính ngang** theo API. Không được tuyên bố “100% trong vùng” chỉ vì `d+a < R`, cũng không được tự nâng bán kính từ 68% thành xác suất cao khác bằng hệ số tùy tiện mà không có mô hình thống kê và kiểm chứng. Trong đường nghiệp vụ nhạy cảm, cần **bằng chứng khác** như người dùng nhập thông tin, mã bàn giao, chữ ký, ảnh xác minh và server authorization.

## 17. Kotlin: chính sách chất lượng và phân loại vùng có thể unit test

Trước khi đánh giá bán kính, policy phải kiểm tra **giá trị hợp lệ, độ mới và chất lượng tối thiểu**. Ví dụ sau giả sử độ dài đường chim bay `distanceMeters` đã được tính từ hàm mục 15 và source fix được kiểm tra đúng account.

~~~kotlin
enum class ZoneSignal {
    INVALID_FIX,
    STALE_FIX,
    TOO_IMPRECISE,
    WITHIN_CANDIDATE,
    OUTSIDE_CANDIDATE,
    BOUNDARY_UNCERTAIN
}

data class ZoneObservation(
    val distanceMeters: Double,
    val horizontalAccuracyMeters: Double,
    val ageSeconds: Double
)

data class DeliveryZonePolicy(
    val radiusMeters: Double = 300.0,
    val maxAccuracyMeters: Double = 100.0,
    val maxAgeSeconds: Double = 15.0
)

fun assessDeliveryZone(
    fix: ZoneObservation,
    policy: DeliveryZonePolicy = DeliveryZonePolicy()
): ZoneSignal {
    val d = fix.distanceMeters
    val a = fix.horizontalAccuracyMeters
    val age = fix.ageSeconds

    if (!d.isFinite() || d < 0.0 ||
        !a.isFinite() || a < 0.0 ||
        !age.isFinite() || age < 0.0 ||
        !policy.radiusMeters.isFinite() ||
        policy.radiusMeters <= 0.0 ||
        !policy.maxAccuracyMeters.isFinite() ||
        policy.maxAccuracyMeters <= 0.0 ||
        !policy.maxAgeSeconds.isFinite() ||
        policy.maxAgeSeconds <= 0.0
    ) {
        return ZoneSignal.INVALID_FIX
    }

    if (age > policy.maxAgeSeconds) {
        return ZoneSignal.STALE_FIX
    }
    if (a > policy.maxAccuracyMeters) {
        return ZoneSignal.TOO_IMPRECISE
    }

    return when {
        d + a <= policy.radiusMeters ->
            ZoneSignal.WITHIN_CANDIDATE

        d - a > policy.radiusMeters ->
            ZoneSignal.OUTSIDE_CANDIDATE

        else -> ZoneSignal.BOUNDARY_UNCERTAIN
    }
}
~~~

**Đọc đúng tên state:** `WITHIN_CANDIDATE` không đồng nghĩa xác thực người giao hàng đã tới. `OUTSIDE_CANDIDATE` cũng chưa phải bằng chứng có thể xử phạt người dùng; GPS sai lệch, đường hầm, tòa nhà cao tầng hoặc spoofing làm giả định measurement không đủ chắc chắn. `BOUNDARY_UNCERTAIN` là **một kết quả hợp lệ**, không phải bug phải ép về true/false.

### 17.1. Unit test Kotlin: từng nhánh chính sách

~~~kotlin
import org.junit.Assert.assertEquals
import org.junit.Test

class DeliveryZonePolicyTest {
    private val policy = DeliveryZonePolicy(
        radiusMeters = 300.0,
        maxAccuracyMeters = 100.0,
        maxAgeSeconds = 15.0
    )

    @Test fun withinCircleEstimate() {
        assertEquals(
            ZoneSignal.WITHIN_CANDIDATE,
            assessDeliveryZone(
                ZoneObservation(240.0, 30.0, 5.0), policy
            )
        )
    }

    @Test fun uncertaintyCrossesBoundary() {
        assertEquals(
            ZoneSignal.BOUNDARY_UNCERTAIN,
            assessDeliveryZone(
                ZoneObservation(280.0, 40.0, 5.0), policy
            )
        )
    }

    @Test fun outsideCircleEstimate() {
        assertEquals(
            ZoneSignal.OUTSIDE_CANDIDATE,
            assessDeliveryZone(
                ZoneObservation(370.0, 40.0, 5.0), policy
            )
        )
    }

    @Test fun coarseLocationIsNotArrivalProof() {
        assertEquals(
            ZoneSignal.TOO_IMPRECISE,
            assessDeliveryZone(
                ZoneObservation(80.0, 1200.0, 5.0), policy
            )
        )
    }

    @Test fun staleFixIsNotCurrentLocation() {
        assertEquals(
            ZoneSignal.STALE_FIX,
            assessDeliveryZone(
                ZoneObservation(240.0, 20.0, 35 * 60.0),
                policy
            )
        )
    }

    @Test fun equalBoundaryIsNotGuaranteedOutside() {
        assertEquals(
            ZoneSignal.BOUNDARY_UNCERTAIN,
            assessDeliveryZone(
                ZoneObservation(340.0, 40.0, 5.0), policy
            )
        )
    }

    @Test fun invalidAccuracyDoesNotBecomeZero() {
        assertEquals(
            ZoneSignal.INVALID_FIX,
            assessDeliveryZone(
                ZoneObservation(10.0, Double.NaN, 2.0),
                policy
            )
        )
    }
}
~~~

**Giới hạn:** test này chứng minh **logic hình học và điều kiện policy**, không chứng minh Android/iOS đo đúng vị trí, user có mặt thật, hay backend cho phép xác nhận đơn. Integration cần dùng fix thật/fake provider, kiểm tra permission và kết quả server riêng.

### 17.2. Muốn vào trong phải có hai lớp độc lập

~~~text
OS location:
  permission → fix → quality → zone hint

Business:
  authenticated account → order authorization
  → proof / OTP / server constraints
  → server-confirmed delivery

Zone hint có thể hỗ trợ UI,
không được tự chuyển outbox thành Confirmed.
~~~

## 18. Swift: dùng cùng quy tắc nghiệp vụ nhưng không che mất API Core Location

Tương tự Kotlin, hàm thuần Swift đánh giá khoảng cách, sai số và độ mới; `CLLocation` adapter đã chuyển sang đơn vị **mét/giây**. Tách model thuần giúp test không cần cấp quyền vị trí hoặc dùng GPS simulator.

~~~swift
import Foundation

struct ZoneFix {
    let distanceMeters: Double
    let horizontalAccuracyMeters: Double
    let ageSeconds: Double
}

enum ZoneSignal: Equatable {
    case invalidFix
    case staleFix
    case tooImprecise
    case withinCandidate
    case outsideCandidate
    case boundaryUncertain
}

struct ZonePolicy {
    let radiusMeters: Double = 300
    let maxAccuracyMeters: Double = 100
    let maxAgeSeconds: Double = 15

    func assess(_ fix: ZoneFix) -> ZoneSignal {
        let d = fix.distanceMeters
        let a = fix.horizontalAccuracyMeters
        let age = fix.ageSeconds

        guard d.isFinite, d >= 0,
              a.isFinite, a >= 0,
              age.isFinite, age >= 0,
              radiusMeters.isFinite, radiusMeters > 0,
              maxAccuracyMeters.isFinite, maxAccuracyMeters > 0,
              maxAgeSeconds.isFinite, maxAgeSeconds > 0
        else { return .invalidFix }

        if age > maxAgeSeconds { return .staleFix }
        if a > maxAccuracyMeters { return .tooImprecise }

        if d + a <= radiusMeters {
            return .withinCandidate
        }
        if d - a > radiusMeters {
            return .outsideCandidate
        }
        return .boundaryUncertain
    }
}
~~~

~~~swift
import XCTest

final class ZonePolicyTests: XCTestCase {
    private let policy = ZonePolicy()

    func testWithinCandidate() {
        XCTAssertEqual(
            policy.assess(
                ZoneFix(
                    distanceMeters: 240,
                    horizontalAccuracyMeters: 30,
                    ageSeconds: 5
                )
            ),
            .withinCandidate
        )
    }

    func testBoundaryUncertain() {
        XCTAssertEqual(
            policy.assess(
                ZoneFix(
                    distanceMeters: 280,
                    horizontalAccuracyMeters: 40,
                    ageSeconds: 5
                )
            ),
            .boundaryUncertain
        )
    }

    func testOutsideCandidate() {
        XCTAssertEqual(
            policy.assess(
                ZoneFix(
                    distanceMeters: 370,
                    horizontalAccuracyMeters: 40,
                    ageSeconds: 5
                )
            ),
            .outsideCandidate
        )
    }

    func testCoarseAccuracyFailsQualityGate() {
        XCTAssertEqual(
            policy.assess(
                ZoneFix(
                    distanceMeters: 80,
                    horizontalAccuracyMeters: 1_200,
                    ageSeconds: 5
                )
            ),
            .tooImprecise
        )
    }

    func testOldHighAccuracyFixIsStillStale() {
        XCTAssertEqual(
            policy.assess(
                ZoneFix(
                    distanceMeters: 240,
                    horizontalAccuracyMeters: 20,
                    ageSeconds: 2_100
                )
            ),
            .staleFix
        )
    }

    func testNegativeHorizontalAccuracyIsInvalid() {
        XCTAssertEqual(
            policy.assess(
                ZoneFix(
                    distanceMeters: 50,
                    horizontalAccuracyMeters: -1,
                    ageSeconds: 3
                )
            ),
            .invalidFix
        )
    }
}
~~~

Hai nền tảng có thể chia sẻ **ý nghĩa ZoneSignal**, nhưng adapter Android đo age bằng monotonic timestamp và adapter iOS đọc `CLLocation.timestamp` theo wall-clock. Không tự giả chúng có cùng clock source; test race, clock change, approximate/full permissions ở tầng OS riêng.

## 19. Không giới hạn vùng nào cũng là hình tròn

Bán kính 300 m giúp dễ học, nhưng vùng giao thực tế có thể là **polygon** (khu công nghiệp, ga, tòa nhà, sân bay), một tuyến đường hoặc nhiều vùng rời rạc. Khi đó:

- `distanceToCenter <= R` không mô tả đúng hình học.
- Dùng phép **point-in-polygon** để đánh giá tâm ước lượng, nhưng phải xét vòng sai số **cắt biên polygon**.
- Với polygon lõm hoặc có lỗ, một vài đỉnh gần nhau không chứng minh mọi vùng của uncertainty circle nằm trong.
- Có thể dùng khoảng cách nhỏ nhất từ P tới **biên đa giác** và bài toán containment/overlap theo thư viện hình học đã kiểm thử; đừng tự viết công thức trừ latitude/longitude cho vùng rộng.
- Tọa độ polygon phải dùng hệ quy chiếu/coordinate reference phù hợp, xử lý kinh tuyến 180°, gần cực và sai số phép chiếu.
- Dữ liệu vùng có version; app offline dùng polygon revision cũ cần được gắn **stale/recheck** trước quyết định có hậu quả nghiệp vụ.

**Quan trọng:** một geofence SDK event không đồng nghĩa việc đã kiểm tra mọi yêu cầu trên. Geofence phụ thuộc độ tốt fix, điều kiện OS/permission/battery, vùng, thời gian dwell và accuracy. Một event đến muộn hoặc không đến **không chứng minh** thiết bị đã/không đứng trong vùng tại một thời điểm cụ thể.

### 19.1. Geofence là gợi ý, không phải cơ chế cấp quyền

Nếu một app tự mở khóa xem tài liệu mật vì GPS báo “ở trong khu vực công ty”, việc giả location có thể vượt qua bảo vệ. Geofence **không** thay authentication, server authorization, device attestation (nếu dùng) và cơ chế xác thực phù hợp threat model.

## 20. UX bản đồ: biểu diễn được độ không chắc chắn

Một bản đồ chỉ vẽ chấm xanh rất nhỏ có thể khiến user nghĩ GPS chính xác hơn thực tế. Với location fix hợp lệ và permission cho phép, UI có thể:

1. Hiển thị tâm P.
2. Vẽ vòng **uncertainty radius** nếu map SDK hỗ trợ và policy cho phép.
3. Ghi “Vị trí gần đúng” hoặc “Độ chính xác ước tính khoảng X m” theo mức dữ liệu OS trả.
4. Ghi độ mới: “Cập nhật 8 giây trước”, “Vị trí cũ 25 phút” hoặc “Không thể xác định vị trí hiện tại”.
5. Không zoom vào đúng cửa nhà dựa trên fix coarse.
6. Cho user **kéo ghim** tới địa chỉ giao hoặc **nhập thủ công**; ghim do user chọn không được gắn nhãn “GPS xác minh”.
7. Khi fix không đáp ứng policy, hiển thị **“Cần xác minh thêm”** thay vì tự động từ chối người giao hàng.
8. Khi đang refresh, giữ giao diện có nội dung cũ kèm nhãn stale, không giả current.
9. Với TalkBack/VoiceOver, mô tả ý nghĩa trạng thái và nút thay thế; không đọc lat/lon từng phần theo mỗi update.
10. Khi Reduce Motion bật, không cần “chấm GPS nảy” hoặc animation rung; dùng indicator tĩnh.

### 20.1. Ba thông báo có nghĩa khác nhau

~~~text
Trạng thái A: Chỉ có vị trí gần đúng
“Đã xác định khu vực của bạn.
 Để kiểm tra vùng giao nhỏ, bạn có thể cho phép
 vị trí chi tiết lần này hoặc nhập thông tin thủ công.”
[Tiếp tục thủ công] [Dùng vị trí chi tiết]

Trạng thái B: Có fix nhưng sai số cao
“GPS hiện chưa đủ rõ để kiểm tra vùng giao.
 Bạn vẫn có thể dùng mã bàn giao hoặc chứng từ.”
[Kiểm tra lại] [Dùng mã bàn giao]

Trạng thái C: Fix rõ và mới
“Thiết bị có vẻ đang ở gần điểm giao.
 Vui lòng hoàn tất xác nhận theo quy trình.”
[Xác nhận với người nhận] [Xem địa chỉ]
~~~

**Không đặt nhãn “Đã giao hàng” chỉ vì map hiển thị trạng thái C**; việc hoàn tất nghiệp vụ thuộc repository/backend.

### 20.2. Người dùng có thể xem bản đồ mà không cấp GPS

Một ứng dụng bản đồ vẫn có thể vẽ tile/địa điểm/tuyến đường từ dữ liệu server hoặc từ cache khi offline. Việc **xem một địa chỉ** không đòi app thu vị trí hiện tại. Tách nút “Hiển thị vị trí tôi” khỏi “Xem địa chỉ giao” giúp giảm quyền phải xin và tăng khả năng sử dụng.

## 21. Điều hướng, đường chim bay và ETA không phải một đại lượng

Trong Delivery, có ít nhất bốn khoảng cách:

| Đại lượng | Ý nghĩa | Nguồn nên dùng |
| --- | --- | --- |
| `d_geo` | Khoảng cách địa lý P tới điểm giao (đường chim bay) | Geodesic/Haversine |
| `r_uncertainty` | Bán kính uncertainty của fix | Android/iOS location metadata |
| `d_route` | Chiều dài đường đi theo mạng lưới giao thông | Routing service/data |
| `ETA` | Thời gian đến dự kiến | Routing/traffic/speed model và freshness |

**Không dùng** `d_geo / currentSpeed` làm ETA đáng tin trong đô thị nếu chưa có mô hình đường đi và điều kiện giao thông. Nếu app mở một ứng dụng bản đồ ngoài để dẫn đường, người dùng có thể cấp vị trí **cho app bản đồ đó**, không có nghĩa Delivery phải xin cùng quyền. Có thể truyền **tọa độ đích** qua deep link/intent theo API và cảnh báo nếu app ngoài không có.

### 21.1. GPS không bảo đảm nhận biết lối vào

Vùng bán kính 30 m quanh tòa nhà nhiều tầng có thể bao gồm hàng chục cửa, mặt đường và tầng cao khác nhau. Một fix có accuracy 10 m không tự xác định khách ở cửa số mấy. Nếu nghiệp vụ là “đã tới đúng cửa”, dùng thêm hướng dẫn địa chỉ, mã căn hộ, chọn entrance pin hoặc xác minh với người nhận.

## 22. Offline-first: vị trí được đo khi nào và ai sở hữu?

Ở chế độ ngoại tuyến, app vẫn có thể lấy location từ OS (tùy thiết bị, GPS, cài đặt và policy); nhưng backend và map tiles/routing có thể không truy cập được. Một thiết kế bền vững nên **không đánh đồng đo vị trí với đồng bộ vị trí**.

~~~mermaid
sequenceDiagram
    participant U as User A
    participant OS as Android/iOS Location
    participant APP as Location use case
    participant DB as Local DB / Outbox
    participant API as Backend

    U->>APP: Bấm “Kiểm tra khu vực” đơn 73
    APP->>OS: One-shot location, đúng mức quyền
    OS-->>APP: fix + accuracy + timestamp
    APP->>APP: Quality + zone hint / manual alternative
    U->>APP: Xác nhận bằng mã/ảnh tùy policy
    APP->>DB: Lưu intent + owner A + context tối thiểu
    DB-->>U: Đã lưu trên thiết bị
    Note over APP,API: Có thể đang offline hoặc process restart
    APP->>API: Gửi chứng từ/intent bằng credential A
    API-->>APP: Receipt khi server authorize & commit
    APP->>DB: Persist Confirmed receipt
    DB-->>U: Đã gửi
~~~

### 22.1. Không mặc định lưu đường đi

Một lần user bấm “Dùng vị trí hiện tại” không cho phép app mặc định ghi **location trail mỗi 2 giây** suốt ngày. Nếu nghiệp vụ cần lưu dữ kiện vị trí:
- Ghi đúng **purpose** và thời điểm user thao tác.
- Lưu **mức chi tiết cần thiết** hoặc chỉ lưu kết quả đã tổng hợp, theo privacy/business policy.
- Tách `deviceLocation` khỏi `destinationCoordinate` do server cấp.
- Gắn account/tenant/order và kỳ hạn retention; không lưu chung file/cache mọi user.
- Nếu chỉ cần gợi ý vùng, có thể lưu **mã vùng** thay vì lat/lon chính xác.
- Khi user logout/xóa dữ liệu theo chính sách, xử lý cached location và outbox đúng scope.

### 22.2. Dữ liệu cũ vẫn dùng được cho mục đích cũ, không trở thành current

Nếu app offline vẫn hiển thị tọa độ điểm giao đã tải từ server, đó là **cache đích** với version/freshness của đơn hàng. Nếu app hiển thị chấm vị trí thiết bị từ `getLastLocation` 20 phút trước, nhãn phải cho biết đây là **last known**, không phải current. Không áp quy tắc TTL của đơn hàng lên TTL của location fix.

### 22.3. Process death, update sai thứ tự và account switch

- Location request cho đơn 73 của A được khởi động lúc A active.
- A rời màn hoặc B login trước callback.
- Callback về muộn với fix chi tiết.
- Repository/UI cần **session generation + immutable owner** để không gắn fix của A vào đơn 91 hoặc gửi bằng token B.
- Nếu đã có fix mới hơn, fix cũ không được ghi đè chỉ vì callback kết thúc sau.
- Khi process restart do Android downgrade precise → approximate, đọc lại permission; không dùng biến `fineGranted` cache trong RAM.
- Nếu SDK request đã bị cancel, không được suy ra OS đã xóa mọi cached location; chỉ được khẳng định app không còn sử dụng callback đó theo policy.

## 23. Quyền và riêng tư: tránh “xin hơn để phòng khi cần”

Vị trí là dữ liệu nhạy cảm vì có thể tiết lộ nơi ở, nơi làm việc, lịch trình và hành vi. **Least privilege** phải được xét ở cả permission, thời điểm, tần suất, payload, log và retention.

| Lựa chọn thiết kế | Cách ít xâm lấn hơn |
| --- | --- |
| Chọn khu vực mặc định | Cho chọn thành phố/quận, hoặc xin coarse đúng lúc |
| Lấy vị trí để hiển thị địa chỉ đích | Dùng tọa độ đích đã được phép từ đơn |
| Cần location cho bản đồ | Chỉ bật nút “Vị trí tôi” khi user muốn |
| Cần exact location cho tác vụ một lần | Temporary precise/one-shot nếu user chọn |
| Muốn lưu vị trí A trong analytics | Ghi metric tổng hợp/phù hợp; không log raw lat/lon |
| Theo dõi nhân viên liên tục | Chứng minh nhu cầu, lựa chọn tắt, disclosure và quyền background theo OS; đánh giá pháp lý tổ chức |
| Hiển thị location cho account B | Không dùng cache thuộc account A |
| Chia sẻ vị trí với ứng dụng ngoài | User intent rõ, chia sẻ đúng nội dung, không token |
| Vị trí chính xác của khách hàng | Chỉ tiết lộ cho role/đơn được backend authorize |
| Privacy disclosure | Nói đúng cách đo, thời gian dùng, lưu, đồng bộ và xóa |

**Không coi “làm tròn kinh độ/vĩ độ” là bảo vệ riêng tư đầy đủ**. Các tập điểm và thời điểm vẫn có thể được liên kết lại để suy ra nhà riêng/thói quen. Nếu cần công bố dữ liệu tổng hợp, dùng phương pháp bảo vệ riêng tư phù hợp, quản lý truy cập và retention.

### 23.1. Ví dụ privacy copy đúng sự thật

> “Delivery chỉ dùng vị trí thiết bị khi bạn chọn tìm điểm gần đây hoặc kiểm tra khu giao. Bạn có thể cho phép vị trí gần đúng và dùng cách nhập địa chỉ thủ công. Nếu chọn kiểm tra vùng nhỏ, ứng dụng có thể đề nghị vị trí chi tiết cho lần thao tác đó. Thông tin lưu/gửi phục vụ đơn hàng sẽ tuân theo chính sách lưu trữ đã công bố.”

Câu mẫu phải được **điều chỉnh theo hệ thống thật**. Nếu app còn theo dõi nền hoặc lưu lịch sử vị trí, không được giữ thông báo ngắn này như thể không hề theo dõi.

### 23.2. Không log dữ liệu nhạy trong debug

- Không ghi raw lat/lon liên tục vào logcat, OSLog, analytics hoặc ảnh screenshot CI.
- Không log token, request authorization, địa chỉ khách hoặc ID đơn thật.
- Dùng test fixtures với tọa độ giả, opaque operation/account IDs.
- Nếu phải chẩn đoán GPS lỗi, có thể đo `accuracy bucket, age bucket, provider category, permission state` thay vì lưu tọa độ thật.
- Không gửi tọa độ thiết bị A cùng bản ghi của B khi active account thay đổi.

## 24. Chống lạm dụng: location không là bằng chứng chống gian lận

Người dùng/thiết bị có thể cố ý hoặc vô tình tạo vị trí sai:

- Developer mock locations/test providers.
- Emulator/simulator location simulation.
- Root/jailbreak/hook location APIs.
- GPS multipath, vùng đô thị/tầng hầm.
- Spoofing tín hiệu GNSS, mất network correction.
- Tọa độ/timestamp bị gửi lại từ phiên cũ.
- Client gửi payload do chính client tự sửa.
- OS/coarse obfuscation theo lựa chọn privacy của người dùng.

Android có `Location.isMock()` trên API phù hợp, và các API tương thích; iOS có metadata cho biết location được mô phỏng bởi software ở các phiên bản liên quan. **Các tín hiệu này giúp kiểm thử/phân loại rủi ro, không phải bằng chứng toàn diện rằng vị trí “thật” hoặc “giả”**. Không đặt rule “isMock=false → đáng tin tuyệt đối”.

### 24.1. Phân quyền server là lớp tách biệt

Một báo cáo “tôi đang ở gần đơn 73” gửi từ app phải được server kiểm tra:
1. Access token thực sự thuộc A, tenant `org-1`.
2. A có quyền xem/cập nhật đơn 73 theo trạng thái hiện tại.
3. Dữ liệu location có cấu trúc hợp lệ, không vượt phạm vi mục đích/retention.
4. Nếu có kiểm tra geofence, nó chỉ là **một tín hiệu** trong quy trình chống gian lận.
5. Không dùng vị trí để suy ra quyền của B với đơn 73.
6. Thành công server phải có receipt/ACK và idempotency của thao tác, không dựa vào UI “WithinCandidate”.

**Không cố kiểm tra chống spoofing bằng cách thu thập thêm mọi sensor/mạng không cần thiết**. Biện pháp phù hợp phải theo threat model, luật/chính sách liên quan và quyền riêng tư đã công bố.

## 25. Năng lượng và thời gian: một lần đo khác tracking cả phiên

Đọc vị trí chính xác liên tục có thể tiêu hao pin, nhất là khi phải dùng GPS trong môi trường thu tín hiệu kém. Một sản phẩm cần phân biệt:

| Mục tiêu | Chiến lược |
| --- | --- |
| Hiển thị khu vực khi mở màn | Coarse + cached fix đủ mới, một lần |
| Xem vị trí tôi trên bản đồ | One-shot hoặc updates chỉ trong thời gian màn active |
| Điều hướng liên tục do user bắt đầu | Updates theo nhu cầu navigation, ngừng khi kết thúc |
| Xác minh gần vùng nhỏ | Full/Fine nếu thực sự cần, request ngắn và fallback |
| Theo dõi giao hàng nền | Feature riêng với permission, background APIs, disclosure và giới hạn OS |
| Chỉ xem địa chỉ đích | Không yêu cầu device location |

### 25.1. Không cố lấy lại precise bằng cách tăng tần suất khi user chọn approximate

Việc liên tục lấy coarse fixes, hợp nhất nhiều điểm hoặc kết hợp nguồn riêng để **tái dựng vị trí chính xác** trái với mục tiêu lựa chọn quyền của user. Cần tôn trọng mức OS cấp; nếu nghiệp vụ thật cần exact, **giải thích và hỏi nâng quyền**, hoặc cung cấp đường thủ công.

### 25.2. Thông số độ trễ và pin cần đo

- Thời gian từ user bấm tới fix đầu tiên.
- Tỷ lệ `null/failure` của one-shot trong nhà/ngoài trời.
- Median/P95 location age và uncertainty.
- Năng lượng/CPU khi cập nhật liên tục vs one-shot.
- Tỷ lệ user chấp nhận approximate/denied (không dùng để ép người dùng).
- Số lần location prompt gây gián đoạn UX.
- Tỷ lệ manual fallback thành công.
- Số cập nhật bị OS hạn chế ở background.

Không dùng một máy/emulator làm bằng chứng mọi thiết bị đều nhận GPS chính xác sau 2 giây.

## 26. Kiến trúc: policy dùng chung, SDK native kiểm soát quyền

~~~mermaid
flowchart TD
    UI["User intent: Area / My Location / Delivery Check"] --> NEED["Purpose & privacy policy"]
    NEED --> PERM{"No location / Coarse / Fine needed?"}
    PERM -->|No GPS| MANUAL["Manual address / server destination"]
    PERM -->|Need GPS| ADAPTER["Android/iOS location adapter"]
    ADAPTER --> CHECK["Check authorization + timestamps + accuracy"]
    CHECK --> GEO["Distance & uncertainty decision"]
    GEO --> STATE["ViewModel/UI: candidate/uncertain/manual"]
    MANUAL --> STATE
    STATE --> BIZ["Authorized delivery action"]
    BIZ --> OUT["Local DB/outbox by account"]
    OUT --> SERVER["Backend permission + business ACK"]
~~~

### 26.1. Tầng adapter và domain có hợp đồng rõ ràng

~~~text
LocationRequestPurpose:
  NearbyArea              -> approximate often sufficient
  ShowMyLocation           -> approximate-first
  AssistDeliveryZoneCheck  -> precise only if necessary

NormalizedFix:
  latitude / longitude
  horizontalAccuracyMeters
  ageSeconds (from native adapter)
  permissionPrecision: approximate | precise | unknown
  sourceQuality: valid | invalid | stale | unavailable
  requestGeneration: opaque
  accountKey: opaque?  // only if associated with a business action

Domain:
  chooseRequiredPrecision(purpose)
  validateFix(fix, policy)
  distanceMeters(center, fix)
  assessUncertainty(distance, accuracy, radius)
  chooseManualFallback(reason)
~~~

**Không lưu permission Boolean trong database như sự thật vĩnh viễn.** OS permission có thể bị user đổi/auto-reset, iOS accuracy có thể chuyển reduced, và Android downgrade precise có thể restart app. Tầng adapter đọc lại trạng thái khi user cần tính năng; domain chỉ nhận sample đã chuẩn hóa có chất lượng/timestamp.

### 26.2. Với Flutter, React Native hoặc Kotlin Multiplatform

Có thể chia sẻ policy `ZoneSignal`, tính khoảng cách và bài test; nhưng **không thể bỏ qua native permission semantics**:
- Android 12+ approximate selection, Fine+Coarse chung request khi nâng.
- Android foreground/background khác nhau, Google Play services không luôn có.
- iOS `accuracyAuthorization` và `requestTemporaryFullAccuracyAuthorization` với purpose key.
- Timestamps/accuracy metadata khác đơn vị/time base, background limits khác.
- Chuyển app nền, account switch, cancellation và location updates phải được test trên thiết bị thực.

Plugin báo `permission=granted` chưa đủ; cần biết **granted cấp độ nào, vào thời điểm nào và fix có sai số bao nhiêu**.

## 27. Chiến lược kiểm thử: từ hàm thuần tới thiết bị thật

| Tầng test | Nội dung có thể chứng minh | Không tự chứng minh |
| --- | --- | --- |
| Unit Kotlin/Swift | Policy cần coarse/fine, ngưỡng age/accuracy, geometry d±a | GPS/provider/permission thật |
| Fake location adapter | Invalid fix, callback trễ, account A/B, denial | Android/iOS prompt/lifecycle |
| Android instrumentation | Fine/Coarse/Denied, Fused/LocationManager, Settings change | Tất cả độ lệch GPS ngoài trời |
| iOS XCTest/XCUITest | Reduced/Full, When In Use, purpose key, delegate | Background delivery mọi điều kiện |
| Backend integration | Auth A/B, payload validation, idempotency | Thiết bị đang ở tọa độ thật |
| Real device | Tòa cao tầng, indoor, GPS off, battery saver, network transitions | Bảo đảm độ chính xác tuyệt đối |
| Privacy/accessibility | Consent, manual fallback, log redaction, semantics | Luật/retention policy đã được duyệt pháp lý |

### 27.1. Fake test cần điều khiển *khi nào* fix đến

~~~text
Scenario: A kiểm tra vùng giao đơn 73

1. User A bắt đầu request R1, giữ callback ở barrier.
2. A chuyển sang tài khoản B, màn B hiển thị đơn 91.
3. Fake trả fix mới, accuracy 20 m cho R1.
4. Assert UI B không hiện fix hoặc trạng thái đơn 73.
5. Assert repository không lưu location A dưới key B.
6. Nếu A logout, policy phải chờ reauth hoặc bỏ context
   theo retention, không dùng token B khi sync.
~~~

Các test nên dùng **fake clock**, fake provider và cancel token theo request; không phụ thuộc `sleep(500)` để đoán GPS đã trả về. OS provider có thể trả cache ngay hoặc callback chậm rất lâu; ngữ nghĩa test phải chặn đúng điểm.

### 27.2. Những lỗi cần chủ động tiêm

- Android coarse granted/fine denied dù request cả hai.
- Android fine → coarse trong Settings; process được OS restart.
- iOS When In Use granted nhưng `accuracyAuthorization == .reducedAccuracy`.
- iOS temporary full prompt bị từ chối/thiếu purpose key.
- Location fix `null`, timeout hoặc GPS tắt.
- Accuracy missing/negative/NaN theo fixture.
- Age quá lớn hoặc timestamp thuộc time base không hợp lệ.
- Fix precision tốt nhưng khoảng cách ở ngay biên.
- Callback từ request cũ trả sau request mới.
- Account A → B khi request đang chạy.
- Offline, bản đồ không tải tile dù GPS còn hoạt động.
- Mock location hoặc tín hiệu từ trường/đô thị làm lệch.
- Background location không có permission/hạn chế OS.
- User từ chối và chọn manual alternative.
- Device không có Google Play services, cần framework fallback.

## 28. Ma trận 40 ca kiểm thử vị trí gần đúng/chính xác

Tất cả ca là **độc lập**, trừ khi mô tả rõ bước tiếp nối. Bộ fixture giả định Delivery có A/`org-1` được xử lý đơn 73, B được đơn 91; vùng giao **R=300 m**, chính sách `maxAge=15 s`, `maxAccuracy=100 m`. Không dùng kết quả như chứng nhận user có mặt thật.

| ID | Điều kiện / hành động | Kỳ vọng |
| --- | --- | --- |
| LM-01 | Xem bản đồ tọa độ đích đơn 73 | Không tự xin GPS của thiết bị |
| LM-02 | Chọn thành phố từ danh sách | Không cần location permission |
| LM-03 | Gợi ý kho khu vực, user chỉ cấp coarse | App hoạt động ở mức approximate |
| LM-04 | Android 12+ user chọn Approximate khi request Fine+Coarse | Fine=false, Coarse=true, fallback đúng |
| LM-05 | Android xin Fine đơn lẻ trên API 31+ | Test phát hiện/sửa bằng request Fine+Coarse |
| LM-06 | Android user chuyển Precise → Approximate trong Settings | Cold start/reload permission, không stale fine |
| LM-07 | Android chỉ có coarse nhưng code yêu cầu fine granularity | Tôn trọng permission, không giả trả precise |
| LM-08 | Android getLastLocation trả fix 25 phút cũ | Không gọi “vị trí hiện tại” |
| LM-09 | Android getCurrentLocation trả null | Hiển thị lỗi/fallback, không tạo tọa độ (0,0) |
| LM-10 | Android location không có hasAccuracy | Invalid fix, không coi radius=0 |
| LM-11 | Android elapsedRealtimeNanos sai thứ tự | Invalid, không tính age âm |
| LM-12 | Android không có Google Play services | LocationManager/fallback phù hợp, không crash |
| LM-13 | Android foreground coarse nhưng không có background | Không tự tracking nền |
| LM-14 | Android background được cấp nhưng foreground coarse | Background cũng approximate |
| LM-15 | Android 11+ xin foreground + background đồng thời | Test ngăn luồng sai, yêu cầu incremental |
| LM-16 | Android Location Services tắt | Thông báo bật theo user intent hoặc manual |
| LM-17 | iOS `.authorizedWhenInUse` + `.reducedAccuracy` | Chỉ dùng reduced, không coi là Full |
| LM-18 | iOS reduced nhưng `desiredAccuracy=Best` | Không suy ra full accuracy |
| LM-19 | iOS temporary full prompt với purpose key hợp lệ | Kiểm tra lại accuracyAuthorization sau callback |
| LM-20 | iOS purpose key thiếu/temporary prompt bị từ chối | Không spam prompt, manual fallback |
| LM-21 | iOS location horizontalAccuracy=-1 | Invalid fix, không dùng |
| LM-22 | iOS `.denied`/`.restricted` | Không requestLocation trái phép, đưa alternative |
| LM-23 | iOS reduced và app muốn region monitoring | Không hứa geofence events như Full |
| LM-24 | Location sai số 1.200 m khi R=300 | TooImprecise dù tâm gần |
| LM-25 | F1 d=240 m, a=30 m, age=5 s | WithinCandidate, **không** server-confirmed |
| LM-26 | F2 d=280 m, a=40 m, age=5 s | BoundaryUncertain |
| LM-27 | F3 d=370 m, a=40 m, age=5 s | OutsideCandidate |
| LM-28 | Fix d=240 m, a=20 m nhưng age=2.100 s | StaleFix trước geometry |
| LM-29 | Fix d=340 m, a=40 m và R=300 | d−a=300 → boundary uncertain |
| LM-30 | Toạ độ latitude/longitude invalid/NaN | Reject trước tính khoảng cách |
| LM-31 | Bản đồ zoom vào một coarse fix | Không tự báo accuracy tăng theo zoom |
| LM-32 | Navigation route khác d_geo | ETA tính từ routing, không dùng d_geo như đường đi |
| LM-33 | Geofence trigger đến muộn/offline | Chỉ gợi ý; không tự hoàn tất đơn |
| LM-34 | GPS/Location Services bị tắt khi app foreground | Manual/address alternative |
| LM-35 | A → B trước callback R1 của A | UI B không nhận dữ liệu của A |
| LM-36 | B cố xác nhận đơn 73 từ location của A | Backend từ chối 403, không xin Fine để sửa |
| LM-37 | User chỉ muốn tìm kho, từ chối precise upgrade | Coarse/manual tiếp tục, không ép |
| LM-38 | App offline, GPS có fix, map tiles unavailable | Fix và tile/route error tách trạng thái |
| LM-39 | Mock location/hardware sai lệch | Signal rủi ro, không khẳng định tuyệt đối |
| LM-40 | VoiceOver/TalkBack, Reduce Motion, font lớn | Accuracy/age/fallback đọc được, không dựa vào chấm xanh |

### 28.1. Những bằng chứng cần ghi cho mỗi test

- OS version/API/target SDK và loại thiết bị/emulator/simulator.
- Nguồn request: screen/action/purpose và account owner.
- Quyền **thời gian** (foreground/background) và **độ chi tiết** (coarse/fine hoặc reduced/full).
- Fix `latitude/longitude` **giả hoặc đã ẩn danh**, `accuracyMeters`, age/timestamp, provider category.
- Geometry `R,d,a` và kết quả `ZoneSignal`; không chỉ screenshot marker xanh.
- UI state và manual fallback; không ép user mở Settings.
- Server authentication, đơn/tenant authorization và receipt khi có nghiệp vụ.
- Không lưu raw location trail và token trong test artifacts.
- Kết quả PASS/FAIL/BLOCKED/NOT_APPLICABLE cùng lý do, không coi simulator PASS là đủ cho GNSS thực.

## 29. Bài thực hành: chọn mức vị trí theo từng bước giao đơn 73

### 29.1. Dữ kiện của bài — giả định

Ứng dụng **Delivery** có:
- **A** thuộc `org-1` được phép xử lý đơn **73**; **B** chỉ xử lý đơn **91**.
- Vùng hỗ trợ nhận biết gần điểm giao có tâm `C`, bán kính **R = 300 m** theo khoảng cách địa lý trên mặt đất.
- Một request được user chủ động bật khi giao đơn 73. **Không tracking location cả ngày** chỉ để hiển thị đơn.
- Policy demo: **fix không quá 15 giây**, **horizontal accuracy không lớn hơn 100 m**. Fix bị loại bởi các điều kiện này trước khi tính geometry.
- Quy tắc ba trạng thái nếu fix hợp lệ: `d + a ≤ 300` → WithinCandidate; `d − a > 300` → OutsideCandidate; còn lại → BoundaryUncertain.
- Đây là **gợi ý UI**, không phải xác nhận giao hàng. Chỉ receipt **`BB-73`** do backend authorize/commit mới làm biên bản thành `Confirmed`.
- User có thể nhập địa chỉ/điểm đến và cung cấp **mã bàn giao hoặc ảnh chứng từ** theo policy thay cho precise GPS.
- Android 12+ user có thể chọn Approximate dù app xin Fine; iOS user có thể cho When In Use nhưng Reduced Accuracy.
- Các dữ kiện vị trí sau là **fix giả dùng cho tính toán**, không xác nhận tọa độ thực của ai.

### 29.2. Các nhánh độc lập — không cộng dồn

| Nhánh | Dữ kiện | Bài toán |
| --- | --- | --- |
| **P1 — Gợi ý khu vực** | User chỉ muốn kho trong thành phố | Có cần xin Fine/Full không? |
| **P2 — F1** | d=240 m, a=30 m, age=5 s | Gợi ý trong/ngoài/không rõ? |
| **P3 — F2** | d=280 m, a=40 m, age=5 s | Nếu vòng sai số cắt biên thì sao? |
| **P4 — F3** | d=370 m, a=40 m, age=5 s | Nên hiển thị kết quả nào? |
| **P5 — Thô** | d=80 m, a=1.200 m, age=5 s | Có thể chứng minh đã đến vùng không? |
| **P6 — Cũ** | d=240 m, a=20 m, age=2.100 s | Có thể dùng location hiện tại không? |
| **P7 — Android** | Fine bị từ chối, Coarse được cấp | Phân loại permission và fallback? |
| **P8 — iOS** | When In Use granted, Reduced Accuracy | `desiredAccuracy=Best` có ích không? |
| **P9 — Android Settings** | User đổi Precise → Approximate, process restart | Khôi phục trạng thái thế nào? |
| **P10 — iOS Temporary** | User đang kiểm tra vùng 300 m, chọn không cấp Full tạm | Làm gì tiếp? |
| **P11 — Account switch** | A request R1, B active trước callback | Ngăn rò dữ liệu bằng cách nào? |
| **P12 — Offline** | GPS có fix, API bản đồ/routing mất mạng | Những thành phần nào còn dùng được? |
| **P13 — Geofence** | OS trigger sau khi tài xế đã rời vùng | Có tự chuyển đơn sang Confirmed không? |
| **P14 — Server denial** | B gửi location của mình để xác nhận đơn 73, backend 403 | Quyền hệ thống hay nghiệp vụ đang thiếu? |

### 29.3. Nhiệm vụ người học

1. Viết bảng **tính năng → permission thời gian/độ chi tiết → mức accuracy cần → fallback** cho gợi ý kho, xem đích, “vị trí tôi”, vùng 300 m và dẫn đường.
2. Giải thích vì sao `latitude=10.123456` không tự chứng minh accuracy dưới 1 m.
3. Vẽ hai trục Android coarse/fine và foreground/background, nêu vì sao user chọn approximate vẫn là kết quả hợp lệ.
4. Viết Android `ActivityResultContracts.RequestPermission` cho coarse và `RequestMultiplePermissions` để nâng fine đúng lúc, test grant combinations.
5. Dùng `FusedLocationProviderClient.getCurrentLocation` one-shot; kiểm tra `null`, `hasAccuracy` và `elapsedRealtimeNanos`. Nêu khi nào cần framework `LocationManager` fallback.
6. Viết iOS `CLLocationManager` When In Use, đọc `accuracyAuthorization`, biết cách gọi `requestTemporaryFullAccuracyAuthorization` với purpose key đúng.
7. Giải thích vì sao `desiredAccuracy=kCLLocationAccuracyBest` không vượt được Reduced permission.
8. Viết hàm thuần `assessDeliveryZone` cho R=300 m, quality gate 100 m/15 s và ba trạng thái hình học.
9. Tính `[max(0,d−a), d+a]` và kết quả cho **F1, F2, F3**. Không ghi “chắc chắn đã giao”.
10. Với P5/P6, nêu **điều kiện nào loại fix trước** phép so khoảng cách.
11. Giải thích tại sao `getLastLocation` 25 phút tuổi không được gọi là current, và độ tin cậy của vòng accuracy là gì.
12. Với P9, xác định state nào cần reload sau process restart thay vì giữ Boolean `hasFine`.
13. Với P11, viết test fake callback/barrier và kiểm tra **UI epoch + repository owner**.
14. Với P12, phân biệt cache điểm đích, GPS hiện tại và map tiles/routing offline.
15. Với P13/P14, đề xuất bước xác minh doanh nghiệp thay vì ép user nâng Fine.
16. Chọn **ít nhất 20 ca LM-01…LM-40** để lập test plan gồm unit/integration/device/privacy/backend, nêu evidence cụ thể.

### 29.4. Hướng tự đối chiếu kết quả

| Nhánh | Kết quả đúng theo chính sách giả định |
| --- | --- |
| P1 | Coarse/Reduced hoặc nhập khu vực tay; **không bắt buộc Fine** |
| P2/F1 | 240+30=**270 ≤300** → WithinCandidate |
| P3/F2 | 280−40=240; 280+40=320 → **BoundaryUncertain** |
| P4/F3 | 370−40=**330 >300** → OutsideCandidate |
| P5 | a=1.200>100 → **TooImprecise**, không xét geometry |
| P6 | age=2.100>15 → **StaleFix**, không xét geometry |
| P7 | Coarse được cấp, Fine không → **Approximate** và fallback |
| P8 | Reduced Accuracy vẫn Reduced dù desiredAccuracy=Best |
| P9 | Recheck permission trong process mới, phục hồi màn có guard |
| P10 | Không prompt lặp; mã bàn giao/ảnh/manual route |
| P11 | Không update UI B bằng fix A, không sync A với token B |
| P12 | GPS/điểm đích cache có thể dùng; map tiles/routes online có thể fail |
| P13 | Trigger chỉ hỗ trợ, **không** tự xác nhận đơn |
| P14 | Backend 403 là lỗi **authorization của B với đơn 73**, không sửa bằng Fine |

**Tiêu chí đạt:** người học chọn được permission nhỏ nhất phù hợp tính năng, đọc location fix cùng age/accuracy, làm rõ vùng không chắc chắn, không coi GPS là xác thực nghiệp vụ và có đường thủ công cho người dùng chọn approximate/denied. Kết quả “marker nằm bên trong vòng tròn” **chưa đủ** để đánh dấu đơn 73 đã hoàn thành.

## 30. Những sai lầm, checklist và tài liệu tham khảo

### 30.1. Các sai lầm thường gặp

| Sai lầm | Vì sao sai | Cách sửa |
| --- | --- | --- |
| Xin Fine ngay khi mở app | Xin quá mức cho chức năng chưa dùng | Chỉ xin theo user intent, coarse-first |
| Coarse nghĩa lúc nào cũng sai số đúng 3 km | OS/provider/môi trường thay đổi | Kiểm tra từng fix |
| Fine granted nghĩa accuracy=1 m | Permission không là chất lượng đo | Accuracy + age + context |
| Tọa độ nhiều chữ số thập phân nghĩa chính xác | Cách biểu diễn không là đo lường | Đọc uncertainty radius |
| `getLastLocation` = current | Cache có thể nhiều phút/giờ | Kiểm tra age hoặc getCurrentLocation |
| Android 12+ chỉ xin Fine một mình | Một số bản OS bỏ qua request | Xin Fine+Coarse cùng lượt |
| Android foreground permission = background | Access duration khác nhau | Background chỉ nếu thực sự cần |
| Android đã có background = luôn Fine | Foreground coarse vẫn giới hạn background | Tôn trọng approximate |
| iOS desiredAccuracy tự nâng Reduced | Chỉ OS/user cấp Full mới đổi được | Temp full đúng lúc và fallback |
| iOS When In Use = Always | Khác phạm vi thời gian | Yêu cầu đúng authorization |
| iOS horizontalAccuracy âm = 0 m | Âm là invalid | Reject fix |
| Dùng Location.time để đo age monotonic Android | Wall clock có thể đổi | `elapsedRealtimeNanos` |
| Ghi GPS fix vào DB không kèm timestamp/owner | Dễ dùng sai phiên/account | Immutable context + freshness |
| Luôn chấp nhận d<R | Bỏ qua uncertainty circle | Xét d±a, quality gate |
| d+a<R suy ra chắc chắn người ở vùng | Vòng sai số không là hard bound | Chỉ WithinCandidate + xác thực khác |
| Không có geofence event = chưa tới nơi | OS/background/coarse có thể trễ | Manual confirmation |
| Geofence được coi là server authorization | GPS có thể giả và không biết quyền đơn | Backend check principal/order |
| Zoom map làm accuracy tốt hơn | Chỉ đổi hiển thị | Vẽ accuracy circle/label |
| Đường chim bay làm ETA | Không tính đường/traffic | Routing service phù hợp |
| Xin location để xem điểm giao đã có từ server | Không cần device location | Dùng tọa độ đích |
| Lưu location trail không giới hạn | Xâm phạm riêng tư, rủi ro rò rỉ | Retention + minimization |
| Đổi user A→B nhưng callback dùng currentAccount | Trộn dữ liệu | Owner+generation guards |
| GPS offline nghĩa app không thể lấy vị trí | OS fix và map network là hai hệ | Trạng thái độc lập |
| Một mock flag false = không giả vị trí | Có nhiều hình thức spoof | Threat model + tín hiệu khác |
| Không có Play services thì app crash | FLP là Google Play services API | Framework LocationManager/fallback |
| User từ chối precise là lỗi không thể dùng app | Không tôn trọng lựa chọn user | Manual/OTP/photo alternative |
| Bị 403 thì xin Fine | Sai tầng lỗi | Server authorization/account |
| Trộn fix 68% Android với cam kết 100% | Hiểu sai thống kê | Mô tả đúng uncertainty |

### 30.2. Checklist kỹ thuật trước release

- [ ] Mỗi tính năng ghi rõ mục đích cần vị trí, mức chi tiết, thời điểm và retention.
- [ ] “Xem bản đồ/địa chỉ đích” không tự xin vị trí hiện tại nếu không cần.
- [ ] Coarse/Reduced đủ cho gợi ý khu vực; Fine/Full chỉ khi có yêu cầu thật sự.
- [ ] Android 12+ xin Fine+Coarse cùng request khi cần Fine; xử lý grant coarse-only.
- [ ] Android foreground và background được tách luồng, chính sách OS và Play được tôn trọng.
- [ ] iOS When In Use/Always và Reduced/Full được kiểm tra độc lập.
- [ ] iOS temporary Full purpose key có mô tả đúng Info.plist, chỉ hỏi trong hành động phù hợp.
- [ ] `desiredAccuracy`/priority không được coi là quyền chính xác hoặc chất lượng bảo đảm.
- [ ] One-shot location request được ưu tiên cho hành động một lần; callback/cancellation lifecycle hợp lệ.
- [ ] Fix `null`, accuracy invalid/unknown, stale timestamp, fake provider và GPS off có fallback.
- [ ] Android đo age theo monotonic clock cùng time base; iOS kiểm tra wall-clock timestamp có giới hạn.
- [ ] Radius ngang là ước lượng, không coi vòng tròn là bằng chứng chắc chắn hay altitude quality.
- [ ] Khoảng cách tính theo geodesic đúng đơn vị và boundary uncertainty được xử lý.
- [ ] Vùng polygon/geofence có logic/versions riêng; không dùng event làm bằng chứng hoàn tất.
- [ ] Tọa độ thiết bị, tọa độ đích và ghim user chọn được gắn nhãn khác nhau.
- [ ] UI hiển thị accuracy/age đúng nghĩa, có manual alternative, TalkBack/VoiceOver và Reduce Motion.
- [ ] Cập nhật vị trí không chạy vô hạn trong nền khi không cần; kiểm thử pin/lifecycle thực.
- [ ] Dữ liệu location scope account/tenant/order, callback cũ không cập nhật account khác.
- [ ] Backend xác minh authorization và receipt, không tin GPS fix do client gửi là định danh.
- [ ] Không log raw location trail/PII/credential, có retention và privacy disclosure đúng hành vi.
- [ ] Test đã bao phủ approximate/precise/denied, Settings downgrade, reduced/full, stale fix, boundary uncertainty.
- [ ] Có unit test, Android instrumentation, iOS XCTest/XCUITest, backend integration và real-device matrix.
- [ ] Plugin đa nền tảng nếu có vẫn kiểm tra chính xác native permissions và timestamp semantics.
- [ ] Không coi QA trên simulator hay một GPS fix là bằng chứng mọi môi trường hoạt động.

### 30.3. Tài liệu chính thức để đối chiếu theo phiên bản SDK

- Android — [Request location access at runtime](https://developer.android.com/develop/sensors-and-location/location/permissions/runtime): coarse/fine, approximate/precise, yêu cầu đồng thời khi cần Fine và Android 12+.
- Android — [Request background location](https://developer.android.com/develop/sensors-and-location/location/permissions/background): foreground/background incremental, coarse background và user Settings.
- Android — [Location accuracy](https://developer.android.com/reference/android/location/Location): `hasAccuracy/getAccuracy`, radius theo mét, mức tin cậy ngang.
- Android — [Get the last known location](https://developer.android.com/develop/sensors-and-location/location/retrieve-current): location updates, last known/current và quản lý chất lượng.
- Google Play services — [FusedLocationProviderClient](https://developers.google.com/android/reference/com/google/android/gms/location/FusedLocationProviderClient): `getCurrentLocation`, `getLastLocation` và request update.
- Google Play services — [Granularity](https://developers.google.com/android/reference/com/google/android/gms/location/Granularity): coarse/fine/permission-level granularity.
- Android — [LocationManager](https://developer.android.com/reference/android/location/LocationManager): framework location khi không dùng Google Play services.
- Apple — [Core Location](https://developer.apple.com/documentation/corelocation): quyền, độ chính xác và location updates.
- Apple — [CLLocationManager](https://developer.apple.com/documentation/corelocation/cllocationmanager): `requestLocation`, `desiredAccuracy`, delegate và authorization.
- Apple — [Accuracy authorization](https://developer.apple.com/documentation/corelocation/cllocationmanager/accuracyauthorization): `fullAccuracy/reducedAccuracy` và giới hạn region monitoring.
- Apple — [Temporary full accuracy authorization](https://developer.apple.com/documentation/corelocation/cllocationmanager/requesttemporaryfullaccuracyauthorization%28withpurposekey%3A%29): xin quyền chi tiết tạm theo nhu cầu.
- Apple — [NSLocationTemporaryUsageDescriptionDictionary](https://developer.apple.com/documentation/bundleresources/information-property-list/nslocationtemporaryusagedescriptiondictionary): lý do yêu cầu Full Accuracy trong `Info.plist`.
- Apple — [CLLocation.horizontalAccuracy](https://developer.apple.com/documentation/corelocation/cllocation/horizontalaccuracy): bán kính sai số ngang, giá trị âm là invalid.
- Apple — [Request When In Use authorization](https://developer.apple.com/documentation/corelocation/cllocationmanager/requestwheninuseauthorization%28%29): quyền vị trí khi dùng app.

**Kết luận:** **vị trí gần đúng** là một lựa chọn cấp quyền hợp lệ và thường đủ cho gợi ý khu vực; **vị trí chính xác** chỉ nên xin khi tính năng thật sự cần. Dù quyền nào được cấp, một fix vẫn phải được đánh giá theo **độ mới, bán kính không chắc chắn, nguồn và ngữ cảnh**. Với vùng giao nhỏ, không ép tọa độ thành câu trả lời có/không tuyệt đối: sử dụng phân loại thận trọng, giải thích cho người dùng và có bằng chứng nghiệp vụ độc lập. Thiết kế như vậy giúp ứng dụng Android/iOS hữu ích, tiết kiệm pin, hỗ trợ offline và tôn trọng quyền riêng tư mà không đánh đồng “biết tọa độ” với “biết chắc sự thật”.

