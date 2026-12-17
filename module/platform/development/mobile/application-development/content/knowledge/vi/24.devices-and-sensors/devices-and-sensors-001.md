# Kiểm tra khả năng phần cứng và API trước khi sử dụng

## 1. Vì sao ứng dụng không được giả định mọi thiết bị đều có cùng phần cứng?

Một kỹ thuật viên mở ứng dụng **FieldNotes** để chụp ảnh thiết bị, ghi nhận vị trí và dùng cảm biến chuyển động kiểm tra độ nghiêng. Trên điện thoại chính, cả ba chức năng đều hoạt động. Nhưng trên một tablet khác, thiết bị có camera trước mà không có camera sau; trên emulator, cảm biến có thể là dữ liệu mô phỏng; trên một điện thoại bị quản trị doanh nghiệp hạn chế quyền, camera tồn tại nhưng không thể mở; và khi người dùng tắt Location Services, API vị trí vẫn có trong SDK nhưng không thể cung cấp tọa độ theo yêu cầu.

Nếu ứng dụng chỉ gọi API rồi hy vọng thành công, hệ quả có thể là **crash, màn hình treo, vòng lặp xin quyền, hiển thị sai số đo, hao pin hoặc mất tác vụ**. Ngược lại, nếu ứng dụng tuyên bố “thiết bị không hỗ trợ camera” chỉ vì người dùng từ chối quyền, nó cũng đưa ra kết luận sai và không có đường khắc phục phù hợp.

Bài thuộc chương **Thiết bị và cảm biến** của học phần **MOBILE_APPLICATION_DEVELOPMENT**. Theo phạm vi học phần, người học thiết kế, kiểm thử và phát hành ứng dụng di động trên Android và iOS, làm việc với SDK gốc, vòng đời ứng dụng, quyền truy cập, lưu trữ ngoại tuyến và tác vụ nền, đồng thời đánh giá giải pháp đa nền tảng. Bài này tập trung vào một năng lực nền tảng: **kiểm tra khả năng phần cứng và API trước khi sử dụng, sau đó phản ứng đúng khi điều kiện thay đổi**.

### Kết quả học tập

Sau bài này, người học có thể:

1. Phân biệt **phần cứng hiện hữu, API/OS hỗ trợ, quyền truy cập, dịch vụ đang bật và tính sẵn sàng khi thao tác**.
2. Thiết kế luồng kiểm tra từ build-time, runtime đến thời điểm gọi API; không xem một Boolean duy nhất là bằng chứng tuyệt đối.
3. Kiểm tra **camera, accelerometer/gyroscope, vị trí, Bluetooth LE, NFC và haptic** theo khả năng thực sự của Android/iOS.
4. Dùng **PackageManager, SensorManager, CameraX/CameraManager, SDK version, Activity Result API** phù hợp trên Android.
5. Dùng **Swift availability, Core Motion, AVFoundation, Core Location, Core Bluetooth, Core NFC và Core Haptics** phù hợp trên iOS.
6. Phân biệt **không hỗ trợ**, **chưa được cấp quyền**, **dịch vụ đang tắt**, **thiết bị đang bận** và **lỗi tạm thời**.
7. Thiết kế **fallback** giữ được tác vụ sản phẩm khi thiết bị thiếu tính năng và tránh yêu cầu quyền không cần thiết.
8. Quản lý đăng ký/hủy callback cảm biến đúng lifecycle, pin và quyền riêng tư.
9. Kiểm thử bằng fake capability probe, emulator/simulator và thiết bị vật lý theo ma trận điều kiện.

**Phạm vi ví dụ:** FieldNotes, cấu hình thiết bị, thời điểm và các mã trong bài đều là **giả định để học tập**, không đại diện cho một thiết bị thật. Các đoạn code là mẫu native cần import/dependency/target tương ứng; tính khả dụng cuối cùng phải được kiểm chứng trên cấu hình SDK, hệ điều hành và thiết bị mà ứng dụng hỗ trợ.

## 2. Năm lớp điều kiện để một tính năng hoạt động

| Lớp | Câu hỏi đúng | Ví dụ camera |
|---|---|---|
| **1. Build/API** | App được build với SDK và API có sẵn trên phiên bản OS đang chạy không? | CameraX/AVFoundation được hỗ trợ trong cấu hình app. |
| **2. Phần cứng/capability** | Thiết bị có phần cứng hoặc một implementation tương đương cần thiết không? | Có camera phù hợp, không chỉ tên API. |
| **3. Quyền/chính sách** | Ứng dụng đã được cấp quyền và không bị restriction/MDM chặn không? | CAMERA permission/AVCapture authorization. |
| **4. Trạng thái hiện thời** | Dịch vụ có bật, phần cứng còn kết nối và tài nguyên chưa bận không? | Camera không bị ứng dụng khác chiếm, privacy toggle cho phép. |
| **5. Thử thao tác** | Khởi tạo/cấu hình và lấy kết quả thực tế có thành công không? | Camera session bind, nhận frame hoặc chụp thành công. |

**Không có một lệnh kiểm tra duy nhất thay thế được cả năm lớp.** Ví dụ, Android có thể trả **hasSystemFeature(camera)=true** nhưng camera đang bị chính sách hạn chế. iOS có thể có lớp **AVCaptureDevice** trong SDK, nhưng một thiết bị cụ thể không có camera thuộc vị trí/loại mà ứng dụng cần. Và một quyền đã được cấp vào phút trước có thể bị thu hồi khi người dùng vào Settings.

### 2.1. “Supported” không đồng nghĩa “Available now”

Hai câu cần được dùng khác nhau:

- **Supported:** thiết bị/nền tảng có khả năng đáp ứng chức năng theo cấu hình (ví dụ có cảm biến gia tốc).
- **Available now:** ở thời điểm hiện tại, ứng dụng có đủ điều kiện để thực hiện thao tác, sau khi xét quyền, cài đặt, kết nối và trạng thái tài nguyên.

Một cảm biến có thể **Supported** nhưng **tạm không gửi dữ liệu** khi màn hình khóa, app ở nền hoặc driver gặp lỗi. Một thiết bị Bluetooth có thể hỗ trợ BLE nhưng **Bluetooth đang tắt**. Vì vậy trạng thái capability nên có lý do và có thể được đánh giá lại.

### 2.2. Không nhầm thiếu quyền với thiếu phần cứng

Người dùng từ chối vị trí không có nghĩa điện thoại không có GPS. Bản thân GPS cũng không bảo đảm sẽ có vị trí dưới mái nhà. Thông báo đúng là **“Cần cấp quyền vị trí để đính kèm tọa độ”**, **“Dịch vụ vị trí đang tắt”** hoặc **“Chưa lấy được vị trí”**, tùy trường hợp; không gộp tất cả thành “Thiết bị không hỗ trợ”.

## 3. Luồng quyết định trước khi dùng camera hoặc cảm biến

~~~mermaid
flowchart TD
    NEED["Người dùng chọn tính năng"] --> API{"OS/API được hỗ trợ?"}
    API -- "Không" --> NOAPI["Ẩn/giảm cấp tính năng theo policy"]
    API -- "Có" --> HW{"Phần cứng/capability phù hợp?"}
    HW -- "Không" --> FALLBACK["Fallback: nhập tay/chọn tệp/bỏ metadata"]
    HW -- "Có" --> PERM{"Quyền và chính sách cho phép?"}
    PERM -- "Chưa hỏi" --> ASK["Giải thích và xin quyền khi cần"]
    PERM -- "Từ chối/hạn chế" --> SETTINGS["Hướng dẫn/cách làm thay thế"]
    PERM -- "Có" --> READY{"Dịch vụ/thiết bị đang sẵn sàng?"}
    ASK --> PERM
    READY -- "Không" --> RETRY["Giải pháp thay thế hoặc thử lại"]
    READY -- "Có" --> ACT["Thực hiện thao tác thật"]
    ACT --> RESULT{"Khởi tạo/đọc thành công?"}
    RESULT -- "Có" --> USE["Xác minh dữ liệu và sử dụng"]
    RESULT -- "Không" --> ERROR["Phân loại lỗi, cleanup, retry/fallback"]
~~~

**Quy tắc thứ tự:** đừng xin quyền nhạy cảm khi người dùng chưa cần tính năng. Có thể kiểm API/hardware không cần quyền từ trước, nhưng một số phép kiểm sâu cũng chịu permission/restriction hoặc thay đổi theo OS. Khi người dùng thực hiện hành động, kiểm lại điều kiện phù hợp rồi thực thi, không chỉ tin kết quả từ màn hình khởi động.

## 4. Kịch bản xuyên suốt: nhật ký kiểm tra thiết bị

Trong FieldNotes, màn **“Biên bản kiểm tra”** có các chức năng giả định:

| Nhu cầu người dùng | Phần cứng/API có thể liên quan | Fallback tối thiểu | Kết quả phải ghi rõ |
|---|---|---|---|
| Chụp ảnh hư hỏng | Camera, bộ lưu trữ ảnh | Chọn ảnh bằng Photo Picker hoặc đính kèm tệp được phép | Ảnh đến từ camera hay nguồn đã chọn. |
| Ghi vị trí hiện trường | GNSS/network location, Location API | Nhập địa chỉ/đánh dấu chưa có vị trí | Có tọa độ hay chỉ mô tả nhập tay. |
| Đo góc nghiêng | Accelerometer/gyroscope hoặc cảm biến phù hợp | Nhập kết quả từ thiết bị đo ngoài có xác minh | Nguồn, thời gian, đơn vị, độ tin cậy. |
| Quét thẻ tài sản NFC | Phần cứng NFC và API phù hợp | Nhập mã hoặc quét QR nếu được phép | Mã nhập tay hay đọc từ tag. |
| Kết nối đầu đo BLE | BLE radio, quyền, thiết bị ngoài | Nhập thủ công/đợi kết nối | Có thiết bị đã xác thực, measurement timestamp. |
| Rung xác nhận thao tác | Vibrator/Core Haptics | Âm báo hoặc trạng thái trực quan/trợ năng | Không coi rung là điều kiện ghi dữ liệu thành công. |

Một tính năng **không thiết yếu** như rung không được làm thất bại lệnh Lưu. Tính năng quan trọng cho an toàn như một phép đo phải có chính sách nghiệp vụ khi thiếu sensor: **không được tự đặt giá trị 0 hoặc giả đo thành công**.

### 4.1. Ưu tiên theo mức thiết yếu

- **Bắt buộc để hoàn thành nghiệp vụ:** kiểm năng lực trước luồng và giải thích rõ nếu không thể tiếp tục; đưa đường chuyển thiết bị/quy trình được phê duyệt.
- **Có fallback hợp lệ:** tiếp tục tác vụ với nguồn dữ liệu thay thế, ghi rõ provenance.
- **Chỉ nâng trải nghiệm:** bỏ qua nhẹ nhàng khi không hỗ trợ, không xin quyền hoặc chặn người dùng.

**Fallback không có nghĩa bịa ra dữ liệu.** Nếu thiếu cảm biến đo góc, kết quả đúng có thể là **Không đo được**, không phải **0°**.

## 5. Các lớp dữ liệu không nên trộn khi thiết kế capability gate

| Thành phần | Nguồn sự thật | Ví dụ |
|---|---|---|
| **Nền tảng build/deployment** | Build configuration, version được triển khai | minSdk Android, iOS deployment target. |
| **Capability tương đối ổn định** | PackageManager/CameraManager/SensorManager hoặc iOS framework | Có accelerometer hay camera sau. |
| **Permission state** | Permission service của OS | Granted, NotDetermined, Denied, Restricted. |
| **Service/connection state** | LocationManager, Bluetooth manager, lifecycle callbacks | Location Services tắt; BLE đang poweredOff. |
| **Operation outcome** | Kết quả API thực sự | Camera session mở thành công; lấy được sample. |
| **UI state** | ViewModel/presentation | Đang kiểm tra, Cần cấp quyền, Có thể thử lại. |

Một database có thể lưu **thiết bị/đầu đo đã chọn**, nhưng không nên lưu vĩnh viễn Boolean **“cameraUsable=true”** rồi tin qua lần thay đổi cài đặt, permission hoặc OS update. Đặc biệt với thiết bị ngoại vi, capability là trạng thái động.

## 6. Mô hình kết quả kiểm tra rõ lý do thay vì Boolean

**Boolean isAvailable** quá ít thông tin cho UX và analytics. Thiết kế có thể dùng các trạng thái:

~~~text
CapabilityStatus:
  Unsupported(reason)
  RequiresPermission(permissionKind)
  RestrictedByPolicy(reason)
  ServiceDisabled(service)
  TemporarilyUnavailable(reason, canRetry)
  Ready(capabilityDetails)
  Checking
  Failed(errorCode)
~~~

**Unsupported** thường tương đối lâu dài với cấu hình hiện tại; **RequiresPermission** có thể chuyển thành Ready sau khi người dùng đồng ý; **ServiceDisabled** có thể chuyển sau khi mở Settings; **TemporarilyUnavailable** có thể được giải quyết khi thiết bị kết nối lại hoặc camera được giải phóng.

### 6.1. Capability là điều kiện cho hành động, không phải bằng chứng kết quả

Sau khi báo **Ready**, thao tác thật vẫn có thể thất bại do I/O, timeout, OS preemption, mất nguồn camera, file storage full hoặc quyền vừa bị thu hồi. UI không nói **“Đã chụp ảnh”** chỉ vì có camera; phải đợi kết quả chụp được xác thực và lưu theo policy.

### 6.2. Giữ dữ liệu có nguồn gốc

Nếu cho phép nhập tay khi thiếu cảm biến, lưu metadata như **source=MANUAL**, **unit**, **capturedAt** và **reviewStatus** theo domain. Không nhập chung dữ liệu thủ công và dữ liệu cảm biến dưới một nhãn “Từ thiết bị” khiến người dùng hiểu nhầm độ tin cậy.

## 7. Android: khai báo feature tùy chọn trước khi kiểm runtime

Trên Android, cấu hình **AndroidManifest.xml** không chỉ xin quyền mà còn ảnh hưởng cách một số cửa hàng ứng dụng lọc thiết bị. Nếu camera là **phụ trợ** vì FieldNotes cho phép chọn ảnh thay thế, không nên vô tình biến camera thành điều kiện cài đặt bắt buộc.

~~~xml
<manifest xmlns:android="http://schemas.android.com/apk/res/android">
    <!-- Chỉ cần CAMERA nếu app trực tiếp truy cập camera. -->
    <uses-permission android:name="android.permission.CAMERA" />

    <!-- Các feature không bắt buộc với luồng fallback của bài. -->
    <uses-feature
        android:name="android.hardware.camera.any"
        android:required="false" />
    <uses-feature
        android:name="android.hardware.sensor.accelerometer"
        android:required="false" />
    <uses-feature
        android:name="android.hardware.sensor.gyroscope"
        android:required="false" />
    <uses-feature
        android:name="android.hardware.location.gps"
        android:required="false" />
    <uses-feature
        android:name="android.hardware.bluetooth_le"
        android:required="false" />
    <uses-feature
        android:name="android.hardware.nfc"
        android:required="false" />

    <application
        android:label="FieldNotes">
        <!-- Activity và thành phần khác được khai báo theo project. -->
    </application>
</manifest>
~~~

**Đây là minh họa khai báo feature, không phải manifest hoàn chỉnh của một ứng dụng sử dụng vị trí/BLE/NFC.** Nếu triển khai chúng, phải khai báo thêm permission, component và các cờ tương ứng với phiên bản SDK và tính năng. Đoạn trên chỉ yêu cầu CAMERA vì ví dụ sử dụng camera trực tiếp; nếu chỉ dùng **Android Photo Picker** để chọn ảnh, nhiều trường hợp không cần xin CAMERA. Không đặt **uses-feature required=true** nếu ứng dụng có fallback hợp lệ.

### 7.1. Permission có thể kéo theo suy luận feature ở cửa hàng

Một số quyền trong manifest có thể khiến Google Play suy luận yêu cầu phần cứng liên quan nếu ứng dụng không khai báo rõ ràng feature tùy chọn. Vì vậy cần **kiểm merged manifest và danh sách feature filtering trước phát hành**, không chỉ nhìn một file XML nguồn. Trong dự án có nhiều module/thư viện, các khai báo hợp nhất có thể làm kết quả khác dự tính.

### 7.2. Feature bắt buộc khi nào?

Nếu chức năng cốt lõi của sản phẩm không thể thực hiện khi không có một loại phần cứng và không có fallback an toàn, đặt required có thể hợp lý. Tuy nhiên **bắt buộc lúc phân phối không thay kiểm runtime**, vì phần cứng có thể hỏng, bị vô hiệu hoặc không phù hợp về cấu hình.

## 8. Android: PackageManager cho thông tin feature thiết bị

**PackageManager.hasSystemFeature** kiểm tra hệ thống công bố hỗ trợ một tính năng. Nó phù hợp cho bước **khám phá capability**, nhưng không cấp quyền truy cập hoặc xác nhận một operation cụ thể đã chạy thành công.

~~~kotlin
import android.content.Context
import android.content.pm.PackageManager

data class AndroidHardwareFlags(
    val anyCamera: Boolean,
    val accelerometer: Boolean,
    val gyroscope: Boolean,
    val bluetoothLE: Boolean,
    val nfc: Boolean
)

fun readHardwareFlags(context: Context): AndroidHardwareFlags {
    val pm = context.packageManager
    return AndroidHardwareFlags(
        anyCamera = pm.hasSystemFeature(
            PackageManager.FEATURE_CAMERA_ANY
        ),
        accelerometer = pm.hasSystemFeature(
            PackageManager.FEATURE_SENSOR_ACCELEROMETER
        ),
        gyroscope = pm.hasSystemFeature(
            PackageManager.FEATURE_SENSOR_GYROSCOPE
        ),
        bluetoothLE = pm.hasSystemFeature(
            PackageManager.FEATURE_BLUETOOTH_LE
        ),
        nfc = pm.hasSystemFeature(
            PackageManager.FEATURE_NFC
        )
    )
}
~~~

### 8.1. Đọc đúng điều đã được công bố

- **FEATURE_CAMERA_ANY:** có một loại camera phù hợp với định nghĩa feature, **không** bảo đảm có camera **sau** hay autofocus.
- **FEATURE_SENSOR_ACCELEROMETER:** thiết bị công bố accelerometer, **không** bảo đảm sample tiếp theo có chất lượng đạt chuẩn phép đo nghiệp vụ.
- **FEATURE_BLUETOOTH_LE:** hệ thống công bố hỗ trợ BLE, **không** đồng nghĩa radio bật hoặc thiết bị ngoại vi đang kết nối.
- **FEATURE_NFC:** có hỗ trợ NFC, **không** đồng nghĩa reader session hoạt động hoặc thẻ đã được đọc.

### 8.2. Khi nào phải hỏi API sâu hơn?

Nếu tác vụ yêu cầu **camera sau**, cần kiểm camera/lens có thật thay vì chỉ FEATURE_CAMERA_ANY. Nếu cần **gyroscope**, có thể dùng SensorManager.getDefaultSensor để kiểm thực thể sensor. Nếu cần **BLE peripheral** có service UUID phù hợp, còn phải **scan/connect/discover services** sau khi có permission và radio sẵn sàng.

### 8.3. Có thể lưu cờ này lâu dài không?

Những cờ phần cứng tích hợp tương đối ổn định trong một phiên chạy, nhưng có những nguồn bên ngoài có thể kết nối/rút và chính sách OS có thể đổi. Không dùng một cache Boolean từ lúc app cài đặt để khẳng định mọi lần sử dụng về sau thành công. **Kiểm đúng mức cần thiết tại thời điểm người dùng thao tác.**

## 9. Android: OS version không thay phần cứng thực tế

Một class hoặc phương thức có thể chỉ được hỗ trợ từ một mức **API level** cụ thể. Trên Android, **Build.VERSION.SDK_INT** cho biết mức API runtime; **compileSdk** là API được dùng khi biên dịch, còn **minSdk** là sàn OS cài đặt được app.

~~~kotlin
import android.os.Build
import android.os.VibrationEffect
import android.os.Vibrator

fun playSimpleVibration(vibrator: Vibrator) {
    if (!vibrator.hasVibrator()) return

    if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
        vibrator.vibrate(
            VibrationEffect.createOneShot(
                70L,
                VibrationEffect.DEFAULT_AMPLITUDE
            )
        )
    } else {
        @Suppress("DEPRECATION")
        vibrator.vibrate(70L)
    }
}
~~~

**Điều kiện của snippet:** app đã lấy đúng Vibrator theo API/platform phù hợp và khai báo **android.permission.VIBRATE** nếu sử dụng API cần quyền đó. Với Android mới, có thể sử dụng **VibratorManager** để lấy vibrator thích hợp; đối với thiết bị nhiều vibrator cần chọn API/behavior theo mục tiêu. **hasVibrator=true và lời gọi vibrate không bảo đảm người dùng sẽ cảm nhận rung**, vì cài đặt, chế độ tiết kiệm pin, driver và điều kiện vật lý có thể ảnh hưởng.

### 9.1. Annotation không phải runtime guard

**@RequiresApi** hoặc code lint có thể giúp ngăn gọi API sai ở compile time, nhưng khi một nhánh được thực thi trên OS cũ, vẫn cần điều kiện runtime hoặc một implementation tương thích. Một wrapper bên ngoài không tự khiến API mới xuất hiện trên Android cũ.

### 9.2. Mainline/SDK extensions

Một số API được phát hành qua **SDK extensions** hoặc thành phần nền tảng cập nhật độc lập với API level. Nếu tài liệu của API yêu cầu extension version, chỉ kiểm SDK_INT có thể chưa đủ; dùng cơ chế **SdkExtensions.getExtensionVersion** khi cần và đúng minimum API. Không giả định mọi API đều được quyết định chỉ bởi số phiên bản Android.

### 9.3. Kiểm version, rồi vẫn kiểm dữ liệu trả về

Ngay cả trên API mới, một hàm có thể trả **null, empty list, unavailable/error**. API support là điều kiện cần cho việc gọi phương thức, không phải bảo đảm tài nguyên mong muốn tồn tại hoặc hoạt động.

## 10. Android: SensorManager kiểm cảm biến có thể sử dụng

Với accelerometer/gyroscope, **SensorManager** cho phép tra danh sách hoặc cảm biến mặc định. Không nên tạo giá trị giả khi getDefaultSensor trả null.

~~~kotlin
import android.content.Context
import android.hardware.Sensor
import android.hardware.SensorManager

data class MotionSensors(
    val accelerometer: Sensor?,
    val gyroscope: Sensor?
)

fun findMotionSensors(context: Context): MotionSensors {
    val manager = context.getSystemService(
        Context.SENSOR_SERVICE
    ) as SensorManager

    return MotionSensors(
        accelerometer = manager.getDefaultSensor(
            Sensor.TYPE_ACCELEROMETER
        ),
        gyroscope = manager.getDefaultSensor(
            Sensor.TYPE_GYROSCOPE
        )
    )
}
~~~

**getDefaultSensor null** cho biết không có cảm biến mặc định thích hợp theo API trong môi trường hiện tại. **Có Sensor instance** chỉ chứng minh có thể thử đăng ký; cần kiểm callback/event thật và trạng thái lifecycle. Danh sách getSensorList(type) có thể hữu ích nếu muốn chọn một cảm biến khác thay default.

### 10.1. Đơn vị và đặc tính không được đoán

| Android sensor | Dữ liệu điển hình | Điều cần lưu ý |
|---|---|---|
| **TYPE_ACCELEROMETER** | Gia tốc trục X/Y/Z, m/s² (thường gồm trọng lực) | Không coi một mẫu là góc nghiêng chính xác không qua xử lý. |
| **TYPE_GYROSCOPE** | Tốc độ góc rad/s | Tích phân theo thời gian có drift; cần hiệu chỉnh khi cần. |
| **TYPE_GRAVITY** | Vector trọng lực m/s² | Có thể là sensor ảo/phụ thuộc khả năng nền tảng. |
| **TYPE_LINEAR_ACCELERATION** | Gia tốc loại bỏ thành phần trọng lực, m/s² | Có thể không có hoặc chất lượng khác tùy thiết bị. |
| **TYPE_ROTATION_VECTOR** | Biểu diễn hướng/rotation | Phải đọc contract sensor và khung tham chiếu. |
| **TYPE_MAGNETIC_FIELD** | Từ trường, µT | Dễ nhiễu bởi vật kim loại/điện xung quanh. |

**Lựa chọn loại sensor phải theo yêu cầu đo**, không theo việc cảm biến nào tình cờ có sẵn. Nếu phép đo an toàn cần độ chính xác được hiệu chuẩn, smartphone sensor mặc định có thể **không đủ tiêu chuẩn nghiệp vụ** dù hoạt động bình thường.

### 10.2. Sampling capability

Một Sensor có các thuộc tính như **resolution, maximumRange, minDelay**; chúng hỗ trợ lựa chọn tốc độ cập nhật và giới hạn, **không bảo đảm độ chính xác được chứng nhận**. Tốc độ callback thực còn chịu OS/power policy, batching, user settings và hạn chế sensor sampling của từng Android release. Không coi SENSOR_DELAY_FASTEST là tần số cố định.

## 11. Android: kiểm permission ở đúng thời điểm, không chỉ ở manifest

**Khai báo permission** và **được người dùng cấp runtime permission** là hai bước khác nhau đối với dangerous permissions. Ví dụ, camera trực tiếp có thể cần **CAMERA**; dịch vụ vị trí cần quyền thích hợp; BLE scanning/connecting có thay đổi permission theo API level và mục đích.

~~~kotlin
import android.Manifest
import android.content.Context
import android.content.pm.PackageManager
import androidx.core.content.ContextCompat

fun canUseCameraPermission(context: Context): Boolean {
    return ContextCompat.checkSelfPermission(
        context,
        Manifest.permission.CAMERA
    ) == PackageManager.PERMISSION_GRANTED
}
~~~

**Đây chỉ là kiểm permission**, chưa xác nhận camera tồn tại, camera không bị chiếm dụng hoặc privacy restriction không chặn thao tác. Ngoài ra, nếu app chỉ mở **Photo Picker** để lấy ảnh có sẵn, không mặc định cần CAMERA; chọn cách truy cập đúng intent/API sẽ giảm số quyền yêu cầu.

### 11.1. Activity Result API cho yêu cầu quyền

~~~kotlin
import android.Manifest
import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.result.contract.ActivityResultContracts

class CaptureActivity : ComponentActivity() {
    private val requestCamera = registerForActivityResult(
        ActivityResultContracts.RequestPermission()
    ) { granted ->
        if (granted) {
            // Kiểm lại thiết bị/CameraX và thử mở camera an toàn.
            startCameraAfterChecks()
        } else {
            showAttachPhotoFallback()
        }
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        // Người dùng chủ động chọn Chụp ảnh mới gọi yêu cầu quyền.
    }

    private fun onTakePhotoSelected() {
        // Trước bước này nên kiểm capability phần cứng.
        if (canUseCameraPermission(this)) {
            startCameraAfterChecks()
        } else {
            requestCamera.launch(Manifest.permission.CAMERA)
        }
    }

    private fun startCameraAfterChecks() {
        // Để CameraX owner thực hiện bind và báo lỗi thật.
    }

    private fun showAttachPhotoFallback() {
        // Cho chọn ảnh có sẵn hoặc tiếp tục không có ảnh.
    }
}
~~~

**Lưu ý:** đoạn code minh họa luồng xin quyền, không có layout/nút cụ thể và không tự mở camera. Trong production cần giải thích rationale theo trường hợp, xử lý người dùng từ chối vĩnh viễn, quay từ Settings và kiểm permission lại ở onResume hoặc trước thao tác. Không lặp lại permission dialog liên tục nếu người dùng đã thể hiện lựa chọn.

### 11.2. Ma trận permission thường gặp

| Tính năng | Android | iOS |
|---|---|---|
| Chụp ảnh bằng camera app | CAMERA runtime khi API cần; kiểm camera và session | NSCameraUsageDescription; AVFoundation authorization. |
| Thu âm | RECORD_AUDIO runtime, mic privacy restrictions | NSMicrophoneUsageDescription; microphone authorization. |
| Vị trí | ACCESS_COARSE_LOCATION / ACCESS_FINE_LOCATION theo yêu cầu; có chính sách background riêng | NSLocationWhenInUseUsageDescription và authorization Core Location, background theo nhu cầu. |
| BLE scan/connect | BLUETOOTH_SCAN/CONNECT trên Android 12+ tùy operation, policy phiên bản cũ khác | CoreBluetooth authorization và Info.plist usage description phù hợp. |
| NFC | Feature/API, NFC permission/reader mode theo Android | Core NFC capability, entitlement và reader session phù hợp. |
| Accelerometer thường | Không mặc định cần dangerous camera/location permission để đọc accelerometer | Core Motion availability; một số motion/fitness API có privacy usage/authorization riêng. |

**Bảng chỉ là điểm khởi đầu**, không thay tài liệu permission theo từng API, target SDK và trường hợp sử dụng. Đặc biệt vị trí nền, Bluetooth scan/background, health sensors và audio/video capture có điều kiện khác. Không xin quyền vị trí chỉ vì ứng dụng dùng gia tốc kế.

## 12. Android camera: chọn đúng camera, không chỉ “có camera”

Một app cần chụp tem ở mặt sau máy thường muốn **camera sau**. **FEATURE_CAMERA_ANY** có thể đúng dù thiết bị chỉ có camera trước; cần kiểm CameraX hoặc Camera2 để biết selector phù hợp.

~~~kotlin
import androidx.camera.core.CameraInfoUnavailableException
import androidx.camera.core.CameraSelector
import androidx.camera.lifecycle.ProcessCameraProvider

fun hasBackCamera(
    provider: ProcessCameraProvider
): Boolean {
    return try {
        provider.hasCamera(CameraSelector.DEFAULT_BACK_CAMERA)
    } catch (error: CameraInfoUnavailableException) {
        false
    }
}
~~~

**Điều kiện:** ứng dụng đã lấy được **ProcessCameraProvider** theo API CameraX và dependency phù hợp; camera chưa chắc đang mở hay có quyền. Trong thiết kế thật, nếu hasBackCamera trả false nhưng front camera có thể chụp hợp lệ, đưa ra lựa chọn front camera; nếu không có camera, dùng Photo Picker hoặc báo không hỗ trợ.

### 12.1. Bind camera mới là kiểm chứng cuối

Sau kiểm quyền và selector, CameraX cần bind camera với **LifecycleOwner** và use cases phù hợp. Quá trình này vẫn có thể thất bại vì tài nguyên bị chiếm, thiết bị bị hạn chế, lỗi driver hoặc lifecycle đang dừng. Bắt lỗi, giải phóng resource/unbind đúng vòng đời và chuyển sang fallback thay vì crash.

### 12.2. Camera sau không đồng nghĩa đủ khả năng chụp tối

Nếu nghiệp vụ yêu cầu flash/torch hoặc autofocus, phải kiểm tính năng tương ứng của camera được chọn và **không mặc định bật flash sẽ hoạt động**. Hãy thiết kế UI cho trường hợp thiếu torch: thông báo thiếu sáng hoặc hướng dẫn chụp trong điều kiện phù hợp. Nếu muốn độ phân giải tối thiểu, kiểm các output format/size được hỗ trợ theo camera API, không suy đoán từ model điện thoại.

### 12.3. Privacy toggle và lỗi tạm thời

Quyền CAMERA đã cấp không có nghĩa camera luôn mở được: hệ điều hành có thể có privacy switch hoặc thiết bị đang chịu MDM restriction. Phân loại lỗi từ CameraX/Camera2 theo tài liệu API và kết quả thực tế; không tự chuyển mọi lỗi thành “Người dùng từ chối quyền”.

## 13. Android: vòng đời đọc cảm biến và kiểm callback thật

Một cảm biến không nên được đăng ký suốt thời gian app chạy khi màn hình không dùng dữ liệu. **SensorManager.registerListener** trả về Boolean cho biết việc đăng ký thành công theo API; sau đó vẫn phải xử lý sự kiện, chất lượng và khả năng listener bị gián đoạn. Trong một màn hình Android thông thường, đăng ký ở **onResume** và hủy ở **onPause** là lựa chọn có lý do khi chỉ cần đo trong lúc UI tương tác.

~~~kotlin
import android.content.Context
import android.hardware.Sensor
import android.hardware.SensorEvent
import android.hardware.SensorEventListener
import android.hardware.SensorManager

class AccelerometerReader(context: Context) : SensorEventListener {
    private val manager = context.getSystemService(
        Context.SENSOR_SERVICE
    ) as SensorManager
    private val sensor: Sensor? = manager.getDefaultSensor(
        Sensor.TYPE_ACCELEROMETER
    )
    private var sampleSink: ((FloatArray) -> Unit)? = null
    private var registered = false

    fun start(onSample: (FloatArray) -> Unit): Boolean {
        if (registered) stop()
        val available = sensor ?: return false
        sampleSink = onSample
        registered = manager.registerListener(
            this,
            available,
            SensorManager.SENSOR_DELAY_UI
        )
        if (!registered) sampleSink = null
        return registered
    }

    override fun onSensorChanged(event: SensorEvent) {
        if (event.sensor.type != Sensor.TYPE_ACCELEROMETER) return
        // SensorEvent/values có thể được framework tái sử dụng.
        val copied = event.values.copyOf()
        sampleSink?.invoke(copied)
    }

    override fun onAccuracyChanged(sensor: Sensor, accuracy: Int) {
        // Đánh giá accuracy theo loại sensor và nghiệp vụ.
    }

    fun stop() {
        if (registered) manager.unregisterListener(this)
        registered = false
        sampleSink = null
    }
}
~~~

**Lưu ý code:** giữ instance reader theo lifecycle owner phù hợp, gọi **start** khi màn hình active và **stop** khi không còn cần dữ liệu. Callback trong ví dụ không thực hiện tính toán nặng; nếu cần lọc/tổng hợp, chuyển **bản sao sample** sang worker/dispatcher phù hợp thay vì block callback sensor. Hãy tách lỗi **không đăng ký được** và trường hợp **đăng ký thành công nhưng chưa nhận sample** (có thể do chính sách OS hoặc sensor tạm ngừng).

### 13.1. Vì sao phải copy values?

Không giữ tham chiếu trực tiếp **event.values** để xử lý bất đồng bộ: buffer/event có thể được tái sử dụng. Lấy bản sao tại thời điểm callback, kèm **sensor timestamp** theo contract và metadata nguồn; không dựa vào một FloatArray sống lâu do SDK quản lý.

### 13.2. Sai số và cảm biến không đạt chất lượng

Có sample không có nghĩa phép đo đạt chuẩn. Một phép tính góc từ vector trọng lực cần nhận biết khi thiết bị tăng tốc, rung mạnh, bị lệch hiệu chuẩn hoặc chuyển tư thế. Nếu cần dữ liệu được chứng nhận, có thể phải dùng thiết bị đo ngoài có quy trình hiệu chuẩn. UI phải biểu diễn **đang đo, thiếu sample, sample không tin cậy, đã đo hợp lệ** thay vì mặc định hiển thị 0°.

### 13.3. Đăng ký/hủy theo màn hình và pin

**SENSOR_DELAY_UI** là một gợi ý tốc độ cập nhật, không phải yêu cầu thời gian thực cứng. Không dùng SENSOR_DELAY_FASTEST nếu nghiệp vụ chỉ cập nhật số đo trên màn mỗi vài trăm mili-giây. Khi Activity đi vào nền, hủy listener nếu không còn lý do được phép sử dụng cảm biến; việc tiếp tục thu nền còn có giới hạn OS và privacy policy riêng.

## 14. Android: vị trí cần kiểm quyền, dịch vụ và kết quả fix

**Có chip GPS** chỉ liên quan đến một đường lấy vị trí; Android có thể lấy vị trí nhờ network/fused provider nếu điều kiện và dịch vụ hỗ trợ. Ngược lại, ứng dụng không nên giả định tất cả Android device đều có **Google Play services** hoặc vị trí GPS khả dụng.

~~~kotlin
import android.Manifest
import android.content.Context
import android.content.pm.PackageManager
import android.location.LocationManager
import androidx.core.content.ContextCompat
import androidx.core.location.LocationManagerCompat

data class LocationPreflight(
    val coarseGranted: Boolean,
    val fineGranted: Boolean,
    val servicesEnabled: Boolean
)

fun inspectLocation(context: Context): LocationPreflight {
    val manager = context.getSystemService(
        Context.LOCATION_SERVICE
    ) as LocationManager
    val coarse = ContextCompat.checkSelfPermission(
        context, Manifest.permission.ACCESS_COARSE_LOCATION
    ) == PackageManager.PERMISSION_GRANTED
    val fine = ContextCompat.checkSelfPermission(
        context, Manifest.permission.ACCESS_FINE_LOCATION
    ) == PackageManager.PERMISSION_GRANTED
    return LocationPreflight(
        coarseGranted = coarse,
        fineGranted = fine,
        servicesEnabled = LocationManagerCompat.isLocationEnabled(manager)
    )
}
~~~

**Giới hạn:** helper chỉ kiểm điều kiện sơ bộ; nó không lấy tọa độ, không chứng minh có GPS fix, cũng không chứng minh tọa độ chính xác. Android mới cho phép người dùng chọn **approximate location** dù app muốn precise, và background location có yêu cầu riêng. Nếu FieldNotes chỉ cần **khu vực công trình**, vị trí approximate có thể đủ và bảo vệ riêng tư tốt hơn. Nếu nghiệp vụ bắt buộc tọa độ chính xác, phải xử lý trường hợp người dùng không cho precise mà không gây vòng lặp xin quyền.

### 14.1. Xử lý request kết quả không có vị trí

Sau khi kiểm quyền/dịch vụ, gọi location API phù hợp, xử lý **timeout, null, accuracy, age, provider**, và quyền bị thay đổi giữa chừng. Một tọa độ cache từ hôm qua có thể không phù hợp để ghi hiện trường hôm nay. Chỉ ghi **source + capturedAt + accuracy** khi API cung cấp và đúng ý nghĩa; nếu user nhập tay, lưu provenance khác.

### 14.2. Không dùng quyền background nếu chỉ gắn tọa độ lúc bấm nút

Nếu người dùng chủ động bấm **“Thêm vị trí hiện tại”** trên màn hình foreground, không mặc định cần request **ACCESS_BACKGROUND_LOCATION**. Quyền nền nhạy cảm và bị OS/store kiểm soát; chỉ xin khi có use case được phép, thông báo rõ ràng và đã thử giải pháp foreground.

## 15. Android: Bluetooth LE và NFC là capability động

**BLE** có thể được công bố qua PackageManager, nhưng radio có thể tắt, scan bị giới hạn, thiết bị ngoại vi chưa ở gần hoặc permission chưa đủ. **NFC** có thể tồn tại nhưng bị tắt hoặc thiết bị không hỗ trợ một loại tag/reader mode cụ thể.

### 15.1. Bảng kiểm BLE

| Cửa kiểm tra | Câu hỏi |
|---|---|
| Feature | **FEATURE_BLUETOOTH_LE** có được công bố không? |
| API/OS | Các phương thức scan/connect có được hỗ trợ trên API level hiện tại không? |
| Permission | Trên Android 12+ có quyền như **BLUETOOTH_SCAN/CONNECT** tương ứng thao tác; Android cũ có quy tắc khác không? |
| Trạng thái radio | Bluetooth adapter có được bật và sẵn sàng không? |
| Ngoại vi | Thiết bị đo có được tìm thấy, kết nối và cung cấp service/characteristic mong muốn không? |
| Kết quả | Giá trị đo có đủ độ tin cậy, đơn vị, timestamp, device identity không? |

**Cẩn trọng:** việc đọc trạng thái Bluetooth adapter có thể đòi **BLUETOOTH_CONNECT** trên Android 12+ với target tương ứng. Không viết một hàm kiểm “Bluetooth bật chưa?” nhưng gọi API bị SecurityException trước khi kiểm permission. BLE scan còn có ràng buộc privacy và tương tác location tùy Android version/mục đích; đối chiếu tài liệu chính thức cho target cụ thể.

### 15.2. Kiểm NFC theo chức năng thực

~~~kotlin
import android.content.Context
import android.content.pm.PackageManager
import android.nfc.NfcAdapter

data class NfcPreflight(
    val hardwareDeclared: Boolean,
    val adapterPresent: Boolean,
    val enabledNow: Boolean
)

fun inspectNfc(context: Context): NfcPreflight {
    val pm = context.packageManager
    val adapter = NfcAdapter.getDefaultAdapter(context)
    return NfcPreflight(
        hardwareDeclared = pm.hasSystemFeature(
            PackageManager.FEATURE_NFC
        ),
        adapterPresent = adapter != null,
        enabledNow = adapter?.isEnabled == true
    )
}
~~~

**Điều kiện:** app dùng NFC cần manifest permission/feature và luồng đọc tag phù hợp; helper trên không chứng minh ứng dụng được phép/đã đọc tag. Nếu NfcAdapter null, đưa fallback nhập mã; nếu NFC tắt, hướng dẫn bật ở Settings nhưng không tự động thay đổi tùy ý.

### 15.3. Thiết bị ngoại vi bị rút giữa phiên

Một cảm biến USB hoặc BLE có thể rời khỏi phạm vi sau khi capability check thành công. Do đó cần cập nhật trạng thái theo **disconnect/attach/permission callback** và hủy read đang chờ. UI không được báo **“Đã đo thành công”** khi chỉ mới kết nối, mà phải có payload đã kiểm chứng.

## 16. Android: kiểm privacy restriction và lỗi thực thi

Từ Android mới, người dùng hoặc chính sách thiết bị có thể chặn camera/microphone dù app có runtime permission. Một camera có thể bị app khác chiếm; một API location có thể trả lỗi khi dịch vụ/tín hiệu không sẵn.

**Quy tắc thực thi an toàn:**

1. Khi người dùng thực hiện tác vụ, kiểm lại những điều kiện có thể thay đổi.
2. Bắt **SecurityException** hoặc lỗi framework tương ứng ở ranh giới API; không giả mọi lỗi là thiếu permission.
3. Phân loại: permission denied, restricted/policy, service disabled, busy/timeout, unsupported, hardware disconnected, unknown.
4. Giải phóng camera/audio/sensor listener/file handle khi thất bại.
5. Chỉ đánh dấu tác vụ thành công khi đã có **kết quả thật** và được lưu nếu nghiệp vụ yêu cầu.
6. Tránh retry vô hạn khi nguyên nhân là không có phần cứng hoặc người dùng đã từ chối quyền.

### 16.1. Phân biệt lỗi tạm và lỗi vĩnh viễn

**Camera bị chiếm** có thể thử lại sau khi tài nguyên được giải phóng; **thiết bị không có camera sau** khó giải quyết bằng retry; **permission bị từ chối** cần UX/chính sách khác; **thiết bị đo trả dữ liệu không hợp lệ** cần cảnh báo chất lượng chứ không báo “không hỗ trợ”.

### 16.2. Đừng dùng catch tổng quát để tạo dữ liệu giả

Mẫu sai: khi sensor throws exception, gán **angle=0°** và tiếp tục lưu như đã đo. Mẫu đúng: giữ **measurement=null**, trạng thái **Failed** với lý do an toàn, hiển thị phương án đo bằng công cụ khác nếu sản phẩm cho phép.

## 17. Android: tổng hợp capability gate cho màn hình

Một ViewModel nên nhận một **CapabilityProbe** có thể fake trong test, thay vì tự gọi API platform khắp các Composable. Ví dụ:

~~~kotlin
sealed interface CameraAccess {
    data object NoCamera : CameraAccess
    data object PermissionNeeded : CameraAccess
    data object ReadyForAttempt : CameraAccess
}

interface CameraCapabilityProbe {
    fun hasAnyCamera(): Boolean
    fun hasCameraPermission(): Boolean
}

fun evaluateCameraAccess(
    probe: CameraCapabilityProbe
): CameraAccess {
    if (!probe.hasAnyCamera()) return CameraAccess.NoCamera
    if (!probe.hasCameraPermission()) {
        return CameraAccess.PermissionNeeded
    }
    return CameraAccess.ReadyForAttempt
}
~~~

**ReadyForAttempt cố ý không đặt tên là Capturing hoặc Success.** Sau khi gate đạt, controller mới thử mở camera và xử lý kết quả. Nếu tác vụ đòi camera sau, thay **hasAnyCamera** bằng probe kiểm lens sau thật. Nếu thiết bị đang bị MDM/restriction, gate cần một trạng thái riêng hoặc kiểm lỗi khi thao tác.

### 17.1. Kiểm tập trung nhưng không cache quá lâu

Capability service giúp code có một chính sách UX nhất quán, test đơn giản hơn và giảm logic rải rác. Nhưng nó phải có cơ chế **re-evaluate** khi user trở lại từ Settings, Bluetooth bật/tắt, thiết bị kết nối/rời đi hoặc lifecycle thay đổi. Không cần liên tục quét mọi cảm biến trong background chỉ để giữ một màn Settings đẹp.

## 18. iOS: kiểm API availability tách khỏi hardware availability

Trên iOS, một framework **có thể import được** trong project nhưng API cụ thể chỉ khả dụng trên một mức OS hoặc loại thiết bị nhất định. Swift cung cấp **#available** để rẽ nhánh runtime theo phiên bản:

~~~swift
import Foundation
import CoreHaptics

func canAttemptAdvancedHaptics() -> Bool {
    if #available(iOS 13.0, *) {
        return CHHapticEngine.capabilitiesForHardware()
            .supportsHaptics
    } else {
        return false
    }
}
~~~

**Điều kiện:** project phải liên kết framework và target build thích hợp. Nếu API được hỗ trợ ở runtime nhưng **supportsHaptics=false**, không được gọi một trải nghiệm rung nâng cao như thể phần cứng đã có. Ngay cả khi true, tạo/chạy CHHapticEngine vẫn có thể lỗi hoặc bị gián đoạn; kiểm kết quả thật và đặt fallback trực quan.

### 18.1. Ba bước khác nhau trong Swift

| Bước | Ví dụ | Điều chứng minh |
|---|---|---|
| **Build/link** | import CoreMotion, AVFoundation hoặc CoreHaptics | Compiler nhìn thấy framework/module tương ứng. |
| **Runtime API availability** | #available(iOS 13, *) | Mức OS cho phép chạy nhánh có API đó. |
| **Hardware/operational capability** | supportsHaptics, isAccelerometerAvailable, AVCaptureDevice.default | Thiết bị công bố khả năng cụ thể; thao tác vẫn có thể thất bại. |

**#if canImport(Module)** chỉ quyết định ở **thời điểm biên dịch theo platform/target**, không thay việc kiểm phần cứng trên máy người dùng. **#available** chỉ xét khả dụng của symbol theo OS, không khẳng định camera, NFC hay Bluetooth đang bật.

### 18.2. Deployment target không đồng nghĩa tất cả model đều giống nhau

Hai iPhone cùng phiên bản iOS có thể khác camera, sensor, haptics, NFC và yêu cầu bảo mật. iPad và simulator lại có cấu hình khác. Do đó không dùng **UIDevice.model** hoặc bảng hardcode theo tên model thay cho capability API nếu SDK đã cung cấp cách kiểm đúng.

## 19. iOS: Core Motion kiểm cảm biến trước khi start updates

**CMMotionManager** có các thuộc tính như **isAccelerometerAvailable, isGyroAvailable, isDeviceMotionAvailable**. **CMAltimeter.isRelativeAltitudeAvailable()** cho biết API tương ứng có điều kiện phần cứng phù hợp. Nếu ứng dụng cần tính góc từ sensor, phải chọn loại dữ liệu và hiểu rõ hệ quy chiếu.

~~~swift
import CoreMotion
import Foundation

struct IOSMotionCapabilities {
    let accelerometer: Bool
    let gyroscope: Bool
    let deviceMotion: Bool
    let relativeAltitude: Bool
}

func readIOSMotionCapabilities() -> IOSMotionCapabilities {
    let manager = CMMotionManager()
    return IOSMotionCapabilities(
        accelerometer: manager.isAccelerometerAvailable,
        gyroscope: manager.isGyroAvailable,
        deviceMotion: manager.isDeviceMotionAvailable,
        relativeAltitude: CMAltimeter.isRelativeAltitudeAvailable()
    )
}
~~~

### 19.1. Đọc accelerometer có lifecycle

~~~swift
import CoreMotion
import Foundation

struct AccelerationMps2 {
    let x: Double
    let y: Double
    let z: Double
}

final class IOSAccelerometerReader {
    private let motion = CMMotionManager()

    func start(
        onSample: @escaping (AccelerationMps2) -> Void,
        onError: @escaping (Error) -> Void
    ) -> Bool {
        guard motion.isAccelerometerAvailable else { return false }
        motion.accelerometerUpdateInterval = 0.2
        motion.startAccelerometerUpdates(to: .main) { data, error in
            if let error {
                onError(error)
                return
            }
            guard let data else { return }
            // Core Motion CMAcceleration dùng đơn vị g.
            let gToMps2 = 9.80665
            let a = data.acceleration
            onSample(
                AccelerationMps2(
                    x: a.x * gToMps2,
                    y: a.y * gToMps2,
                    z: a.z * gToMps2
                )
            )
        }
        return true // Đã yêu cầu start; chưa chứng minh có sample.
    }

    func stop() {
        motion.stopAccelerometerUpdates()
    }
}
~~~

**Đây là một điểm dễ sai khi chia sẻ thuật toán Android/iOS:** **Android TYPE_ACCELEROMETER dùng m/s²**, còn **Core Motion CMAcceleration thường diễn đạt theo đơn vị g**. Không ghép các giá trị của hai nền tảng vào một mô hình số đo mà chưa chuẩn hóa đơn vị, thời gian và khung trục. Hệ số quy đổi **1 g = 9,80665 m/s²** trong ví dụ chỉ là hằng số chuẩn dùng để quy đổi đơn vị; nó không biến cảm biến điện thoại thành thiết bị đo được hiệu chuẩn.

### 19.2. Vì sao return true chưa đủ?

startAccelerometerUpdates là một lời yêu cầu bắt đầu nhận sự kiện. Nếu app bị OS tạm ngừng, callback báo lỗi hoặc không có sensor sample, không được nói đã đo thành công. Trên iOS, stop updates khi màn hình không cần; nếu dùng background motion phải xét entitlement/capability/policy riêng theo API được sử dụng.

### 19.3. DeviceMotion khác RawGyro

**deviceMotion** là dữ liệu được Core Motion tổng hợp theo các sensor và thuật toán tương ứng; không có nghĩa một máy có isGyroAvailable=true thì mọi dạng processed motion đều sẵn. Kiểm **isDeviceMotionAvailable** riêng nếu logic phụ thuộc attitude hoặc gravity. Với phép đo nghiêng thực địa, cần nêu rõ loại sensor, điều kiện đứng yên, hiệu chuẩn và giới hạn độ chính xác.

## 20. iOS camera: AVCaptureDevice và trạng thái authorization

**AVFoundation** cho phép chọn camera theo **device type, media type và vị trí**. Một lời gọi tìm camera sau có thể trả nil, đặc biệt với thiết bị không có lens phù hợp hoặc môi trường simulator.

~~~swift
import AVFoundation
import Foundation

enum IOSCameraPreflight {
    case noBackCamera
    case notDetermined
    case denied
    case restricted
    case readyForAttempt
}

func inspectBackCamera() -> IOSCameraPreflight {
    let device = AVCaptureDevice.default(
        .builtInWideAngleCamera,
        for: .video,
        position: .back
    )
    guard device != nil else {
        return .noBackCamera
    }

    switch AVCaptureDevice.authorizationStatus(for: .video) {
    case .authorized:
        return .readyForAttempt
    case .notDetermined:
        return .notDetermined
    case .denied:
        return .denied
    case .restricted:
        return .restricted
    @unknown default:
        return .restricted
    }
}
~~~

**readyForAttempt không có nghĩa camera session đã chạy.** Khi người dùng yêu cầu chụp, app có thể gọi **AVCaptureDevice.requestAccess(for: .video, completionHandler:)** ở trường hợp notDetermined, cập nhật UI về đúng actor/queue sau callback, rồi thử thiết lập **AVCaptureSession/AVCaptureDeviceInput** và xử lý lỗi thực. Camera session không nên được cấu hình blocking trên Main UI.

### 20.1. Không có camera sau nhưng có camera trước

Nếu ứng dụng vẫn có thể chụp ảnh minh họa bằng camera trước, hãy kiểm **position .front** và cho người dùng lựa chọn. Nếu nghiệp vụ đòi chụp tem sau máy và front camera không phù hợp, fallback tốt hơn có thể là chọn ảnh đã có hoặc sử dụng thiết bị khác, không ép thành công giả.

### 20.2. Permission denied và restricted khác nhau

**Denied** thường liên quan quyết định từ chối của người dùng, có thể hướng dẫn Settings nếu phù hợp. **Restricted** có thể bắt nguồn từ chính sách parental/device management và người dùng không thể tự giải quyết bằng cách nhấn lại permission dialog. UX nên phân biệt, không đưa ra nút **“Xin quyền lại”** mà OS sẽ không hiển thị.

### 20.3. Camera đã có quyền vẫn có thể bị gián đoạn

AVCaptureSession có thể xảy ra runtime error hoặc interruption do cuộc gọi, tài nguyên bị chiếm hoặc app chuyển background. Thực thi cleanup/retry theo notification/callback phù hợp và **không giữ một màn preview đóng băng rồi tiếp tục nhận kết quả như bình thường**.

## 21. iOS: khai báo lý do sử dụng quyền trong Info.plist

Đối với những API nhạy cảm, iOS yêu cầu khóa **usage description** đúng. Thiếu khóa cần thiết có thể dẫn tới ứng dụng bị chấm dứt khi gọi API; không nên dùng kiểm runtime như một cách thay thế khai báo.

| Mục đích | Khóa/cấu hình cần cân nhắc | Lưu ý |
|---|---|---|
| Camera chụp ảnh | **NSCameraUsageDescription** | Giải thích rõ vì sao FieldNotes cần chụp. |
| Microphone ghi âm | **NSMicrophoneUsageDescription** | Không thêm nếu app không thu tiếng. |
| Vị trí khi mở ứng dụng | **NSLocationWhenInUseUsageDescription** | Chỉ xin khi chức năng thật sự cần. |
| Vị trí nền | Các khóa/bối cảnh/Background Modes theo API và policy | Có yêu cầu chặt hơn, không dùng mặc định. |
| BLE | **NSBluetoothAlwaysUsageDescription** và background mode khi thực sự cần | Core Bluetooth authorization/State cần được xử lý. |
| Motion/Fitness | **NSMotionUsageDescription** cho các API motion/fitness yêu cầu | Không kết luận mọi cập nhật accelerometer đều mở cùng dialog. |
| NFC tag reading | **NFCReaderUsageDescription** cùng entitlement phù hợp | Phụ thuộc API/loại tag/thiết bị. |

**Ví dụ mô tả quyền tốt:** “Cho phép dùng camera để chụp ảnh thiết bị và đính kèm biên bản kiểm tra.” Tránh chuỗi mơ hồ như **“App cần camera để hoạt động”** nếu chức năng không thật sự bắt buộc. Sau khi chọn permission, kiểm phản hồi của OS và cập nhật UI; không giả chỉ vì khóa Info.plist tồn tại thì quyền đã được cấp.

### 21.1. Build capability/entitlement khác Info.plist

Với một số dịch vụ như **Core NFC**, bạn còn cần entitlement/capability trong signing và cấu hình đúng để tạo session. **Usage description** giải thích quyền riêng tư; **entitlement** cho OS biết quyền năng được cấp cho app; **hardware availability** quyết định thiết bị có thể hỗ trợ. Ba điều khác nhau.

### 21.2. Không copy Info.plist từ app mẫu không liên quan

Khai báo hàng loạt camera, microphone, location always, motion, Bluetooth khi app không sử dụng có thể gây hiểu lầm trong kiểm toán riêng tư và phát hành. Thiết kế permission inventory dựa trên API thực tế, xét cả thư viện phụ thuộc.

## 22. iOS: vị trí có nhiều trạng thái, không phải Boolean GPS

**Core Location** có thể dùng nhiều nguồn vị trí; ứng dụng cần biết người dùng cho phép truy cập và dịch vụ có bật. Điều đó vẫn không bảo đảm có **CLLocation** mới và đủ độ chính xác.

~~~swift
import CoreLocation
import Foundation

enum IOSLocationGate {
    case servicesDisabled
    case notDetermined
    case deniedOrRestricted
    case authorizedForAttempt
}

func inspectIOSLocation(
    manager: CLLocationManager
) -> IOSLocationGate {
    guard CLLocationManager.locationServicesEnabled() else {
        return .servicesDisabled
    }

    switch manager.authorizationStatus {
    case .notDetermined:
        return .notDetermined
    case .denied, .restricted:
        return .deniedOrRestricted
    case .authorizedWhenInUse, .authorizedAlways:
        return .authorizedForAttempt
    @unknown default:
        return .deniedOrRestricted
    }
}
~~~

**Giả định:** code sử dụng API manager.authorizationStatus trên các phiên bản iOS hỗ trợ; với deployment target cũ hơn cần cách kiểm authorization được SDK cho phép. Chỉ sau khi user bấm **“Thêm vị trí”** mới cần cân nhắc **requestWhenInUseAuthorization** cho notDetermined. Khi callback **locationManagerDidChangeAuthorization** tới, đánh giá lại state. Nếu cần độ chính xác cao, kiểm **accuracyAuthorization** trên iOS hỗ trợ và xử lý Reduced Accuracy; không kết luận **authorized** đồng nghĩa **precise**.

### 22.1. Một CLLocation phải được xác minh

Khi lấy được tọa độ, kiểm **timestamp**, **horizontalAccuracy** (giá trị âm thường biểu thị độ chính xác không hợp lệ theo contract), tuổi dữ liệu và nghiệp vụ. Dữ liệu vị trí cache có thể quá cũ cho biên bản mới. Không ghi “tọa độ hiện tại” nếu chỉ nhận vị trí gần nhất của ngày hôm trước.

### 22.2. Người dùng từ chối không có nghĩa phải xóa biên bản

Nếu vị trí chỉ là trường bổ sung, FieldNotes có thể cho nhập địa chỉ hoặc đánh dấu **Không có vị trí**, rồi lưu phần còn lại của báo cáo. Nếu vị trí là yêu cầu an toàn không thể thiếu, phải nêu rõ lý do và quy trình thay thế được phê duyệt, không tự tạo tọa độ 0,0.

## 23. iOS: Core Bluetooth, Core NFC và Core Haptics

Ba nhóm API này minh họa rõ sự khác biệt giữa **API có trong SDK**, **phần cứng hỗ trợ** và **trạng thái đang hoạt động**.

### 23.1. Core Bluetooth chỉ xác nhận radio qua state cập nhật

Khi tạo **CBCentralManager**, giá trị state ban đầu có thể là **unknown**. Ứng dụng phải theo dõi delegate **centralManagerDidUpdateState** và chỉ bắt đầu scan khi có điều kiện phù hợp.

~~~swift
import CoreBluetooth
import Foundation

final class BLEStatusObserver: NSObject, CBCentralManagerDelegate {
    private var central: CBCentralManager?
    var onStatus: ((String) -> Void)?

    func start() {
        central = CBCentralManager(delegate: self, queue: .main)
    }

    func centralManagerDidUpdateState(_ central: CBCentralManager) {
        switch central.state {
        case .poweredOn:
            onStatus?("READY_TO_SCAN")
        case .poweredOff:
            onStatus?("BLUETOOTH_OFF")
        case .unauthorized:
            onStatus?("PERMISSION_NEEDED_OR_DENIED")
        case .unsupported:
            onStatus?("UNSUPPORTED")
        case .resetting, .unknown:
            onStatus?("CHECKING")
        @unknown default:
            onStatus?("UNAVAILABLE")
        }
    }

    func stop() {
        central?.stopScan()
        central = nil
    }
}
~~~

**READY_TO_SCAN chưa có nghĩa đã tìm thấy đầu đo BLE.** Sau đó còn phải scan theo policy, tìm đúng thiết bị/service, connect, discover characteristic, xử lý disconnect và xác minh dữ liệu đo. Với app cần background BLE, các điều kiện/background modes riêng phải được nghiên cứu; không mặc định delegate sẽ nhận sự kiện vô hạn ở nền.

### 23.2. Core NFC trước khi tạo reader session

~~~swift
import CoreNFC
import Foundation

func canAttemptNDEFReading() -> Bool {
    if #available(iOS 11.0, *) {
        return NFCNDEFReaderSession.readingAvailable
    }
    return false
}
~~~

**readingAvailable** phục vụ khả năng tạo **NDEF reader session**, không chứng minh mọi loại NFC tag/protocol đều hỗ trợ, đã có entitlement phù hợp, hoặc tag sẽ đọc thành công. Khi không có NFC hoặc user hủy reader sheet, cần fallback nhập mã tài sản.

### 23.3. Haptics không nên là dependency của thao tác chính

~~~swift
import CoreHaptics

func hapticsAvailable() -> Bool {
    if #available(iOS 13.0, *) {
        return CHHapticEngine.capabilitiesForHardware()
            .supportsHaptics
    }
    return false
}
~~~

Khi **false**, vẫn xác nhận tác vụ Lưu bằng văn bản/biểu tượng/trợ năng. Khi true, thiết lập CHHapticEngine và phát pattern vẫn có thể lỗi hoặc bị OS gián đoạn; đừng chặn transaction lưu biên bản chỉ vì rung không xảy ra.

## 24. So sánh kiểm tra phần cứng và API trên Android/iOS

| Nhu cầu | Android | iOS | Điều vẫn cần kiểm |
|---|---|---|---|
| Camera có thật | PackageManager + CameraX/Camera2 selector | AVCaptureDevice.default/discovery session | Permission, camera bận, capture result. |
| Gia tốc kế | SensorManager.getDefaultSensor(TYPE_ACCELEROMETER) | CMMotionManager.isAccelerometerAvailable | Registration, sample, đơn vị, chất lượng. |
| Gyroscope | SensorManager TYPE_GYROSCOPE | CMMotionManager.isGyroAvailable | Tần số, calibration/drift. |
| Dữ liệu chuyển động tổng hợp | Sensor type phù hợp/rotation vector | isDeviceMotionAvailable | Frame/reference và độ tin cậy. |
| Địa điểm | LocationManager/Fused provider theo môi trường | CLLocationManager | Permission, dịch vụ, accuracy/age. |
| BLE | FEATURE_BLUETOOTH_LE, adapter/Scanner | CBCentralManager.state | Authorization, radio, device/service. |
| NFC | FEATURE_NFC, NfcAdapter, reader mode | NFCNDEFReaderSession.readingAvailable | Entitlement/API/protocol/tag/cancel. |
| Rung/haptic | Vibrator.hasVibrator và API level | Core Haptics supportsHaptics | Engine/system settings, accessibility. |
| OS/API | Build.VERSION.SDK_INT, SDK extensions | #available, deployment target | Vẫn cần hardware và runtime guards. |

**Không nên tạo một lớp đa nền tảng chỉ có property isCameraAvailable** nếu mục tiêu người dùng cần biết có camera sau, quyền đã cấp hay chưa, camera đang bị restriction hay không. Trừu tượng hóa tốt là **ngữ nghĩa cấp chức năng và lý do thất bại**, không xóa mất khác biệt của OS.

## 25. Thiết kế một capability service dùng được cho UI và kiểm thử

Một kiến trúc phù hợp gồm:

~~~mermaid
flowchart TD
    USER["Người dùng chọn thao tác"] --> VM["ViewModel / Presentation owner"]
    VM --> PROBE["Capability evaluator"]
    PROBE --> PLATFORM["Android/iOS platform probes"]
    PROBE --> PERMISSION["Permission & policy checker"]
    PROBE --> SERVICE["Service/connection status"]
    PLATFORM --> RESULT["CapabilityStatus + reason"]
    PERMISSION --> RESULT
    SERVICE --> RESULT
    RESULT --> VM
    VM --> DECIDE{"Ready for attempt?"}
    DECIDE -- "Chưa" --> UX["Explain / Settings / fallback"]
    DECIDE -- "Có" --> OP["Native operation controller"]
    OP --> OUTCOME["Success / Failure + cleanup"]
    OUTCOME --> VM
    VM --> UI["UI / accessibility"]
~~~

### 25.1. Hợp đồng gợi ý

~~~text
CapabilityEvaluator.inspect(operation, context) -> CapabilityStatus
PermissionCoordinator.requestIfAppropriate(permission, reason)
DeviceOperation.perform(request) -> OperationOutcome

OperationOutcome:
    Completed(data, provenance)
    CancelledByUser
    PermissionChanged
    TemporarilyFailed(reason)
    Unsupported(reason)
    InvalidMeasurement(reason)
~~~

**inspect không tự xin permission** và **perform không được mặc định thành công chỉ vì inspect trả Ready**. Điều này làm test dễ chia hai phần: unit test policy của evaluator và integration/device test operation thực.

### 25.2. Phân biệt thuộc tính ít đổi và trạng thái động

Có thể cache ngắn hạn việc thiết bị công bố có gia tốc kế tích hợp; nên **đánh giá lại** quyền camera khi quay từ Settings, trạng thái BLE khi radio thay đổi và danh sách ngoại vi khi attach/detach. Mỗi probe cần mô tả lifecycle:

| Dữ liệu | Khi nào đánh giá lại? |
|---|---|
| Min OS API/version | Khi start/khởi tạo code path. |
| Camera lens có thể chọn | Khi vào chụp và sau lỗi camera/session. |
| Permission | Trước thao tác, sau callback yêu cầu quyền, khi trở lại app từ Settings. |
| BLE/NFC state | Theo callback manager và trước scan/reader session. |
| External sensor | Khi kết nối/rút, disconnect/reconnect và trước phép đo. |
| Motion sampling | Khi vào/ra màn đo, khi đăng ký thất bại, khi thiếu sample. |
| Location service | Khi người dùng chọn lấy vị trí và theo authorization/provider changes. |

### 25.3. Không làm UI phụ thuộc vào việc scan toàn thiết bị

Chỉ tính năng đang dùng mới nên kích hoạt phần cứng tốn pin. Ví dụ, trang danh sách biên bản không cần mở camera hoặc scan BLE liên tục để vẽ icon “Có thiết bị”. Capability check nhẹ có thể dùng cho hiển thị trạng thái, còn **operation thực** thuộc controller và sự kiện người dùng.

## 26. Permission UX: xin vừa đủ, đúng lúc, có đường quay lại

Một luồng quyền tốt là:

1. Người dùng chọn **“Chụp ảnh”**, **“Lấy vị trí”** hoặc **“Kết nối đầu đo”**.
2. App kiểm phần cứng/API trước; nếu không hỗ trợ, giải thích và đưa fallback.
3. Nếu OS chưa từng hỏi quyền, app giải thích **lợi ích và phạm vi** trong ngữ cảnh thao tác.
4. Yêu cầu quyền theo API platform, không tự tạo giao diện giống system prompt gây hiểu nhầm.
5. Khi được cấp, **kiểm lại điều kiện** và bắt đầu operation.
6. Khi bị từ chối, không ép lặp permission prompt; đưa **Settings** hoặc giải pháp không cần quyền nếu phù hợp.
7. Nếu user quay lại từ Settings, **đọc trạng thái mới**, không tự cho rằng họ đã bật.

### 26.1. Không xin tất cả quyền lúc khởi chạy

FieldNotes không cần truy cập camera, location, Bluetooth và NFC ngay khi mở danh sách. Yêu cầu dồn dập làm người dùng khó hiểu, tăng tỷ lệ từ chối và tạo một trải nghiệm đáng ngờ về quyền riêng tư. **Just-in-time permission** giúp liên hệ yêu cầu với công việc cụ thể.

### 26.2. Không đẩy người dùng tới Settings nếu không cần

Nếu ảnh là tùy chọn và người dùng không muốn cấp CAMERA, cho phép **chọn ảnh từ Photo Picker** hoặc tiếp tục không ảnh khi nghiệp vụ cho phép. Một link Settings không nên là đường duy nhất để thoát màn.

### 26.3. Fallback cần dùng được với trợ năng

Không biểu thị trạng thái sensor chỉ bằng icon xanh/đỏ hoặc rung. Cần văn bản **“Không có NFC, nhập mã thủ công”**, nút có accessible label, focus order hợp lý và thông báo lỗi được TalkBack/VoiceOver nhận biết. Khi cần lý do chi tiết, có thể dùng help text ngắn thay vì popup kỹ thuật khó hiểu.

## 27. Đăng ký cảm biến đúng vòng đời và giảm tiêu thụ pin

Ứng dụng di động có các trạng thái **active, inactive, background, bị hệ điều hành hủy**. Việc đọc sensor/camera/audio liên tục có chi phí pin, CPU, dữ liệu và riêng tư. Vòng đời UI khác vòng đời một công việc nền được phép hoạt động.

~~~mermaid
stateDiagram-v2
    [*] --> Idle
    Idle --> Checking: User opens sensor feature
    Checking --> Unsupported: No hardware/API
    Checking --> NeedsPermission: Permission not granted
    Checking --> Ready: All preflight gates pass
    NeedsPermission --> Checking: Permission callback/Settings return
    Ready --> Active: Start and receive samples
    Active --> Paused: Screen inactive / user pauses
    Paused --> Checking: Foreground resume and recheck
    Active --> Error: Disconnect, OS or sensor error
    Error --> Checking: Retry after policy
    Active --> Idle: Stop/leave screen and cleanup
    Unsupported --> Idle: Choose fallback
~~~

### 27.1. Android lifecycle

Đăng ký listener trong thời gian màn đo thực sự cần, thường **onResume/onPause** hoặc vòng đời tương đương đã được chủ sở hữu kiểm soát. Khi Fragment onDestroyView, đừng giữ callback cập nhật view cũ. Nếu dùng Compose, dùng effect/dispose đúng lifecycle, không đăng ký listener trực tiếp trong body của Composable.

### 27.2. iOS lifecycle

Trong SwiftUI/UIKit, lưu một **motion manager hoặc capture session** theo ViewModel/controller phù hợp, dừng khi scene/màn hình không còn nhu cầu; tránh tạo manager liên tục trong SwiftUI body. Với một **Task** đọc dữ liệu, cancellation cần được lan truyền nhưng vẫn phải xử lý callback đến muộn và giải phóng resource.

### 27.3. Công việc nền không tự được phép chạy

Nếu yêu cầu vẫn cần theo dõi vị trí/cảm biến khi nền, cần kiểm **business need, OS background permission/mode, giới hạn lập lịch và privacy disclosure**. WorkManager/BGTaskScheduler không tự mở quyền truy cập sensor hoặc cho phép stream vô hạn; nhiều loại sensor bị hạn chế ở nền. Nếu không có quyền thực, dừng thu thập và cho người dùng biết dữ liệu có thể thiếu.

## 28. Kết quả đo phải có chất lượng, đơn vị và thời điểm

Một cảm biến có mặt và đã gửi event chưa đủ để tạo báo cáo đáng tin. Đề xuất mô hình dữ liệu đo:

~~~text
Measurement:
    value: Double?
    unit: String
    source: BUILT_IN_SENSOR | EXTERNAL_SENSOR | MANUAL
    recordedAt: Instant
    deviceID: String?
    accuracyStatus: VALID | ESTIMATED | UNRELIABLE | UNKNOWN
    calibrationRef: String?
    acquisitionStatus: SUCCESS | UNAVAILABLE | FAILED
~~~

**Đây là schema minh họa**, không phải chuẩn y tế/công nghiệp. Các giá trị null/UNAVAILABLE phải rõ ràng; không lưu 0 để đại diện sensor không có. Với BLE, kiểm measurement timestamp có đến từ thiết bị đo hay thời điểm app nhận; không gán timestamp hiện tại rồi gọi là thời gian đo gốc nếu giao thức không bảo đảm.

### 28.1. Khung trục và đổi hướng màn hình

Đọc **x/y/z** từ accelerometer nhưng UI xoay từ portrait sang landscape có thể khiến trực giác người dùng về “nghiêng sang trái” thay đổi. Dữ liệu sensor có hệ trục của thiết bị và cách hiển thị có frame/rotation transform riêng. Test xoay máy, màn hình và orientation trước khi tuyên bố kết quả đo đúng.

### 28.2. Thiết bị bất động và rung động

Nếu ước lượng góc nghiêng từ gravity vector, dữ liệu trong lúc máy bị lắc/tăng tốc có thể sai. Cần quy tắc phát hiện trạng thái ổn định, lọc nhiễu hoặc xác minh bằng sensor fusion/thiết bị ngoài theo mức độ rủi ro. Dữ liệu mẫu không được biến thành quyết định an toàn khi chưa có tiêu chuẩn hiệu chuẩn và thử nghiệm.

### 28.3. Giới hạn số chữ số và đơn vị

Không hiển thị **1,23456789°** như độ chính xác thực chỉ vì Double có nhiều chữ số. Chọn số chữ số có nghĩa theo độ tin cậy và domain, hiển thị đơn vị cùng locale, giữ raw data/metadata theo retention policy. Khi chia sẻ code Android/iOS phải chuẩn hóa **g ↔ m/s²**, rad/s, µT, độ và giây/mili-giây rõ ràng.

## 29. Phân loại lỗi và thiết kế retry có giới hạn

Kiểm capability trước khi sử dụng giúp giảm lỗi, nhưng không thể loại bỏ mọi thất bại. Cần có **taxonomy** cho cả bước kiểm lẫn bước vận hành:

| Mã tình huống | Ý nghĩa | Hướng xử lý |
|---|---|---|
| **UNSUPPORTED_OS** | API mới không chạy trên OS hiện tại | Dùng API tương thích, ẩn tính năng hoặc fallback. |
| **MISSING_HARDWARE** | Không có loại phần cứng cần thiết | Fallback nhập tay/chọn ảnh/thiết bị khác; không retry vô hạn. |
| **PERMISSION_NOT_DETERMINED** | Chưa xin quyền cần thiết | Chỉ xin khi user thực hiện tác vụ và có giải thích. |
| **PERMISSION_DENIED** | User từ chối quyền | Cho đường Settings nếu phù hợp, hoặc cách làm thay thế. |
| **RESTRICTED_BY_POLICY** | MDM/parental/device policy hạn chế | Giải thích bị giới hạn, không hứa nút Retry sẽ khắc phục. |
| **SERVICE_DISABLED** | Location/Bluetooth/NFC chưa bật | Hướng dẫn bật, re-evaluate sau khi quay lại. |
| **DEVICE_BUSY** | Camera/ngoại vi đang bị chiếm | Release/đợi thử lại có giới hạn. |
| **DEVICE_DISCONNECTED** | BLE/USB ngoại vi bị rút | Giữ dữ liệu đã đo hợp lệ, hướng dẫn reconnect. |
| **NO_SAMPLE_OR_TIMEOUT** | Đăng ký thành công nhưng chưa có dữ liệu | Timeout có kiểm soát và trạng thái chưa đo. |
| **INVALID_MEASUREMENT** | Đọc được sample nhưng không đạt validation | Không dùng vào quyết định nghiệp vụ; retry/calibration. |
| **STORAGE_FAILURE** | Có ảnh nhưng không lưu được file | Không báo đã đính kèm, giữ input theo policy. |
| **UNKNOWN_PLATFORM_ERROR** | Lỗi mới/chưa được ánh xạ | Cleanup, log an toàn, fallback/thông báo có thể hành động. |

### 29.1. Retry chỉ hợp lý với một tập lỗi

Camera tạm bận, BLE bị ngắt hoặc sample bị timeout có thể cho **Thử lại** khi điều kiện thay đổi. Nhưng thiếu NFC trên máy không được giải quyết bằng cách gọi lại cùng API 20 lần. Việc liên tục yêu cầu runtime permission sau khi user từ chối có thể gây trải nghiệm kém và xâm phạm lựa chọn riêng tư.

### 29.2. Thành công thao tác không đồng nghĩa đã lưu biên bản

Nếu camera tạo được ảnh nhưng ghi file thất bại, trạng thái đúng là **Chụp được nhưng chưa lưu bền vững**. Nếu vị trí có tọa độ nhưng chưa ghi vào bản nháp vì storage full, UI không được nói “Đã lưu vị trí”. Phân biệt **operation outcome**, **local persistence** và **server sync acknowledgment**.

### 29.3. Lỗi cần che dữ liệu nhạy cảm trong log

Không dump ảnh, tọa độ chính xác, scan BLE identifiers, credential hoặc toàn bộ metadata vào log mặc định. Có thể log mã capability, OS/API version, loại phần cứng và trạng thái chuyển tiếp đã giảm nhạy cảm theo privacy policy. Ngay cả device ID, BLE MAC hoặc tọa độ có thể là dữ liệu nhận diện; chỉ thu khi có căn cứ.

## 30. Kiểm thử theo ba lớp: logic, integration và thiết bị thật

Một **capability gate** cần được kiểm bằng test giả trạng thái, nhưng một fake **READY** không chứng minh sensor hardware thật hoạt động. Phân tầng:

| Tầng | Công cụ gợi ý | Điều cần chứng minh |
|---|---|---|
| **Unit/domain** | Kotlin/JUnit, Swift/XCTest, fake probe | Thứ tự gate, reason code, fallback, không xin quyền thừa. |
| **Android integration** | Android instrumented tests, Room/test Activity | Permission callback, lifecycle, API guard, lỗi framework. |
| **iOS integration** | XCTest và platform-specific mocks | AVFoundation/Core Motion authorization paths, actor/lifecycle. |
| **Emulator/simulator** | Android Emulator, iOS Simulator | UI, API branch, luồng từ chối quyền, state restoration; giả lập khi hỗ trợ. |
| **Thiết bị vật lý** | Nhiều model/API, camera/IMU/GNSS/BLE/NFC thực | Khả năng hardware, sample, độ trễ, nhiệt/pin, detach và ngoại cảnh. |
| **External-device test** | Đầu đo BLE, NFC tag, thiết bị USB thật | Kết nối, disconnect, identity, data accuracy và recovery. |
| **Manual UX/accessibility** | TalkBack, VoiceOver, permission Settings | Thông báo lý do, fallback, không chặn tác vụ không cần thiết. |

**Không dùng emulator/simulator làm bằng chứng đủ về độ chính xác sensor.** Một môi trường có thể thiếu hoặc giả lập accelerometer/location/camera một cách khác thiết bị thật; quyền hệ thống cũng có một số đường kiểm thử đặc thù. Cần ghi rõ kết quả test nào là **mô phỏng**, test nào lấy dữ liệu vật lý.

### 30.1. Device capability matrix không phải danh sách model marketing

Mục tiêu là bao phủ **tổ hợp điều kiện**, ví dụ:

- API cũ nhưng feature cơ bản vẫn có.
- API mới nhưng không có camera sau.
- Camera có, permission denied/restricted.
- BLE có nhưng radio tắt hoặc ngoại vi không kết nối.
- Location permission granted nhưng dịch vụ tắt hoặc chưa có fix.
- Có accelerometer nhưng không có gyroscope/device motion.
- Tính năng rung không được hỗ trợ hoặc bị OS hạn chế.
- Dữ liệu sensor nhận được nhưng không đủ quality threshold.

Chỉ test trên một máy flagship sẽ bỏ sót rất nhiều nhánh.

## 31. Kotlin/JUnit: test capability gate mà không cần camera thật

Một **fake probe** tách chính sách chọn hành động khỏi OS/hardware. Khi unit test, ta có thể tạo mọi trạng thái mà không cần mua hàng chục điện thoại.

~~~kotlin
enum class PermissionDecision {
    NOT_DETERMINED, GRANTED, DENIED, RESTRICTED
}

enum class PhotoRoute {
    USE_BACK_CAMERA,
    ASK_CAMERA_PERMISSION,
    USE_PHOTO_PICKER,
    EXPLAIN_RESTRICTION
}

interface PhotoCapabilitySource {
    fun hasBackCamera(): Boolean
    fun cameraPermission(): PermissionDecision
}

fun selectPhotoRoute(source: PhotoCapabilitySource): PhotoRoute {
    if (!source.hasBackCamera()) {
        return PhotoRoute.USE_PHOTO_PICKER
    }
    return when (source.cameraPermission()) {
        PermissionDecision.NOT_DETERMINED ->
            PhotoRoute.ASK_CAMERA_PERMISSION
        PermissionDecision.GRANTED ->
            PhotoRoute.USE_BACK_CAMERA
        PermissionDecision.DENIED ->
            PhotoRoute.USE_PHOTO_PICKER
        PermissionDecision.RESTRICTED ->
            PhotoRoute.EXPLAIN_RESTRICTION
    }
}

data class FakePhotoCapability(
    val rearCamera: Boolean,
    val permission: PermissionDecision
) : PhotoCapabilitySource {
    override fun hasBackCamera() = rearCamera
    override fun cameraPermission() = permission
}
~~~

**Giới hạn:** PhotoRoute.USE_BACK_CAMERA có nghĩa **“có thể thử mở”**, chưa chứng minh capture success. Một hàm dịch permission thật từ Android/iOS phải phân biệt khi nào OS chưa được hỏi và khi nào người dùng đã từ chối; chỉ gọi checkSelfPermission rồi suy ra NOT_DETERMINED là sai vì cùng trạng thái chưa được cấp có thể mang nhiều nguyên nhân.

### 31.1. Test từng nhánh bằng dữ liệu giả

~~~kotlin
import org.junit.Assert.assertEquals
import org.junit.Test

class PhotoCapabilityPolicyTest {
    @Test
    fun noRearCameraUsesPicker() {
        assertEquals(
            PhotoRoute.USE_PHOTO_PICKER,
            selectPhotoRoute(
                FakePhotoCapability(
                    rearCamera = false,
                    permission = PermissionDecision.GRANTED
                )
            )
        )
    }

    @Test
    fun unknownPermissionRequestsOnlyAfterAction() {
        assertEquals(
            PhotoRoute.ASK_CAMERA_PERMISSION,
            selectPhotoRoute(
                FakePhotoCapability(
                    rearCamera = true,
                    permission = PermissionDecision.NOT_DETERMINED
                )
            )
        )
    }

    @Test
    fun deniedPermissionStillHasFallback() {
        assertEquals(
            PhotoRoute.USE_PHOTO_PICKER,
            selectPhotoRoute(
                FakePhotoCapability(
                    rearCamera = true,
                    permission = PermissionDecision.DENIED
                )
            )
        )
    }

    @Test
    fun supportedAndGrantedOnlyAllowsAttempt() {
        assertEquals(
            PhotoRoute.USE_BACK_CAMERA,
            selectPhotoRoute(
                FakePhotoCapability(
                    rearCamera = true,
                    permission = PermissionDecision.GRANTED
                )
            )
        )
    }
}
~~~

### 31.2. Test không được dừng ở một hàm route

Trong integration test, fake camera có thể:

1. Báo hasBackCamera=true, permission granted.
2. Thử mở rồi trả **DeviceBusy**.
3. Assert màn hiện fallback/Retry thay vì crash.
4. Thử lại khi điều kiện thay đổi.
5. Nếu capture thành công nhưng lưu file thất bại, assert không báo **Ảnh đã lưu**.

Như vậy test đã kiểm **gate trước sử dụng** và **failure sau gate**.

### 31.3. Không giả định platform permission enum giống hệt

**RESTRICTED** là trạng thái biểu diễn ở policy chung; Android và iOS không phơi bày cùng một enum hoặc cùng lý do. Adapter platform phải mapping có chứng cứ, không gán **DENIED** thành **RESTRICTED** vì application thiếu thông tin. Nếu không phân biệt được, biểu diễn **UNKNOWN** hoặc trạng thái hạn chế tương ứng thay vì bịa nguồn gốc.

## 32. Swift/XCTest: fake gate và kiểm chính sách không cần thiết bị

Swift có thể tách capability inspection khỏi framework thực để unit test logic UX.

~~~swift
import Foundation

enum CameraPermissionState {
    case notDetermined
    case authorized
    case denied
    case restricted
}

enum CaptureAction: Equatable {
    case openBackCamera
    case requestCameraPermission
    case chooseExistingPhoto
    case explainRestriction
}

protocol CameraCapabilityChecking {
    func hasBackCamera() -> Bool
    func permission() -> CameraPermissionState
}

func chooseCaptureAction(
    source: any CameraCapabilityChecking
) -> CaptureAction {
    guard source.hasBackCamera() else {
        return .chooseExistingPhoto
    }
    switch source.permission() {
    case .authorized:
        return .openBackCamera
    case .notDetermined:
        return .requestCameraPermission
    case .denied:
        return .chooseExistingPhoto
    case .restricted:
        return .explainRestriction
    }
}

struct FakeCameraSource: CameraCapabilityChecking {
    let hasRear: Bool
    let access: CameraPermissionState

    func hasBackCamera() -> Bool { hasRear }
    func permission() -> CameraPermissionState { access }
}
~~~

~~~swift
import XCTest

final class CameraGateTests: XCTestCase {
    func testNoRearCameraUsesPicker() {
        let fake = FakeCameraSource(
            hasRear: false, access: .authorized
        )
        XCTAssertEqual(
            chooseCaptureAction(source: fake),
            .chooseExistingPhoto
        )
    }

    func testDeniedDoesNotAttemptCamera() {
        let fake = FakeCameraSource(
            hasRear: true, access: .denied
        )
        XCTAssertEqual(
            chooseCaptureAction(source: fake),
            .chooseExistingPhoto
        )
    }

    func testGrantedOnlyAuthorizesAttempt() {
        let fake = FakeCameraSource(
            hasRear: true, access: .authorized
        )
        XCTAssertEqual(
            chooseCaptureAction(source: fake),
            .openBackCamera
        )
    }
}
~~~

### 32.1. Kết nối adapter iOS thật

Một implementation của CameraCapabilityChecking có thể dùng **AVCaptureDevice.default** và **AVCaptureDevice.authorizationStatus**. Không thực hiện việc mở camera trong hàm getter; capture controller riêng nhận quyết định **openBackCamera**, khởi tạo session và gửi kết quả/err về presentation. Điều này cho phép test phần permission policy bằng fake và test camera thực trên thiết bị.

### 32.2. Kiểm thay đổi trạng thái trong một phiên

Unit test một trạng thái tĩnh không kiểm được **denied → Settings → authorized** hoặc **BLE poweredOn → poweredOff**. Cần fake observable probe phát transition theo trình tự và assert UI re-evaluate, dừng listener/operation cũ, không dùng lại Boolean Ready đã cache.

## 33. Ma trận 48 tình huống kiểm thử khả năng phần cứng/API

Các ca dưới đây bắt đầu với fixture độc lập hoặc trạng thái được reset rõ giữa các ca. Với thiết bị vật lý, ghi **OS/API version, model thử nghiệm, permission state và nguồn dữ liệu**. Không tuyên bố một kịch bản thực đã được chạy chỉ vì có mã test trong tài liệu.

| Mã | Điều kiện/thao tác | Kết quả mong đợi |
|---|---|---|
| **C01 — OS cũ** | Gọi tính năng có API chỉ từ OS mới | Code rẽ nhánh an toàn, không crash vì symbol thiếu. |
| **C02 — SDK extension** | API yêu cầu extension nhưng thiếu version | Không thực thi nhánh không được hỗ trợ. |
| **C03 — Camera không có** | Device không có camera | Không xin CAMERA vô ích; đưa fallback phù hợp. |
| **C04 — Chỉ camera trước** | FEATURE_CAMERA_ANY=true nhưng không có camera sau | Không khẳng định có rear lens; chọn front/fallback theo nghiệp vụ. |
| **C05 — Camera permission chưa hỏi** | App có rear lens, permission notDetermined | Xin quyền đúng lúc user bấm Chụp. |
| **C06 — Camera permission denied** | Rear lens có nhưng user từ chối | Không mở camera; chọn ảnh hoặc Settings tùy policy. |
| **C07 — Camera restricted** | MDM/OS hạn chế camera | Báo bị hạn chế, không lặp prompt vô nghĩa. |
| **C08 — Camera permission revoked** | User đổi quyền tại Settings khi app ở nền | Khi resume, kiểm lại, không tin cache Ready cũ. |
| **C09 — Camera busy** | Lens có, quyền có, camera bị app khác giữ | Bắt lỗi và cleanup; retry/fallback có giới hạn. |
| **C10 — Camera hardware error** | Session bind/capture thất bại | Không báo đã chụp/lưu ảnh. |
| **C11 — Storage full** | Capture xong nhưng file không lưu được | Báo chưa lưu bền vững; dữ liệu khác không bị hỏng. |
| **C12 — Picker fallback** | Không có camera hoặc denied | Có thể chọn ảnh bằng picker khi nghiệp vụ cho phép. |
| **C13 — No accelerometer** | SensorManager/CMMotionManager báo không có | Trạng thái Unsupported, không hiển thị 0 m/s² giả. |
| **C14 — No gyroscope** | Có accelerometer nhưng thiếu gyro | Không bật tính năng phụ thuộc gyro nếu chưa có fallback. |
| **C15 — No device motion** | Có vài raw sensor nhưng deviceMotion unavailable | Không gọi processed motion API như thể sẵn có. |
| **C16 — Sensor register failure** | Listener không đăng ký được | Hiển thị TemporarilyUnavailable, cleanup. |
| **C17 — Sensor no samples** | Đăng ký thành công nhưng không có event đúng hạn | Timeout/NoSample, không coi đã đo. |
| **C18 — Sensor noise** | Sample dao động mạnh, chất lượng thấp | Validation không gắn nhãn phép đo hợp lệ. |
| **C19 — Sensor unit** | Đọc Android m/s² và iOS g | Quy đổi trước khi dùng cùng thuật toán. |
| **C20 — Orientation** | Xoay thiết bị/màn hình trong lúc đo | Chuyển hệ trục đúng hoặc yêu cầu đo lại. |
| **C21 — Sensor background** | Màn đo vào background | Dừng listener theo policy, giảm pin/không lấy trái quyền. |
| **C22 — Sensor resume** | Quay foreground sau thời gian dài | Kiểm lại điều kiện và không dùng sample quá cũ. |
| **C23 — Location permission none** | Không cấp coarse/fine/WhenInUse | Không gọi location API bị cấm; fallback nhập tay. |
| **C24 — Approximate location** | User chỉ cho vị trí gần đúng | UI mô tả đúng accuracy, không gắn nhãn precise. |
| **C25 — Location service off** | Permission đã cấp nhưng dịch vụ tắt | Báo ServiceDisabled, không gọi là MissingHardware. |
| **C26 — Location timeout** | Service bật nhưng chưa có fix | Báo chưa có tọa độ, không tự gán 0,0. |
| **C27 — Stale location** | Tọa độ cache quá cũ | Kiểm timestamp/accuracy; không nói “vị trí hiện tại”. |
| **C28 — GPS absent** | Không có GNSS nhưng provider khác khả dụng | Theo policy vị trí, không kết luận mọi location đều bất khả dụng. |
| **C29 — BLE absent** | FEATURE_BLUETOOTH_LE=false/unsupported | Không scan; fallback nhập dữ liệu ngoài. |
| **C30 — BLE off** | Radio được hỗ trợ nhưng tắt | Hiển thị BluetoothOff, recheck khi user bật. |
| **C31 — BLE permission missing** | Android 12+ thiếu quyền thao tác scan/connect | Không gọi API có thể SecurityException; yêu cầu phù hợp. |
| **C32 — BLE disconnected** | Đầu đo ngắt giữa phiên | Không lưu measurement thành công nếu chưa có payload hợp lệ. |
| **C33 — BLE wrong device** | Tìm thấy thiết bị nhưng service/identity không đúng | Không nhận sample của thiết bị không xác thực. |
| **C34 — NFC absent** | Không có chip/NDEF reader | Nhập mã tài sản thủ công. |
| **C35 — NFC disabled** | Có NFC nhưng toggle off | Cho đường bật và retry theo chính sách. |
| **C36 — NFC unsupported tag** | Reader được mở nhưng tag không phù hợp | Lỗi loại tag, không gọi thiếu phần cứng. |
| **C37 — iOS NFC entitlement** | App chưa có capability/signing phù hợp | Kiểm lỗi cấu hình, không sửa bằng permission dialog giả. |
| **C38 — Haptic absent** | supportsHaptics/hasVibrator=false | Vẫn lưu biên bản, dùng nhãn/visual feedback. |
| **C39 — Haptic runtime fail** | Engine bị gián đoạn sau support check | Không làm thất bại command nghiệp vụ. |
| **C40 — Settings return** | User bật camera/location/BLE trong Settings | Re-evaluate; UI cập nhật reason chính xác. |
| **C41 — Permission changes mid-flight** | Quyền bị thu hồi sau preflight | Operation bắt lỗi, cleanup, UI state không stale. |
| **C42 — External detach** | USB/BLE rời đi giữa read | Hủy/read failure rõ, không leak listener. |
| **C43 — Emulator mismatch** | Emulator trả sensor giả hoặc thiếu hardware | Test không kết luận độ chính xác phần cứng thật. |
| **C44 — iOS Simulator** | Simulator không có camera/NFC như thiết bị thật | Test fallback/UI; chạy device test cho chức năng vật lý. |
| **C45 — Accessibility** | VoiceOver/TalkBack, không camera/haptic | Người dùng hiểu reason và thao tác thay thế qua semantics. |
| **C46 — Background restrictions** | App vào nền khi đang đọc | Tuân thủ OS policy; không tiếp tục thu ngoài ý muốn. |
| **C47 — Privacy/telemetry** | Sensor hoặc location báo lỗi | Không ghi tọa độ/ID thiết bị nhạy cảm vào log mặc định. |
| **C48 — Cross-platform quality** | Hai nền tảng nhận dữ liệu cùng phép đo giả | Giá trị, đơn vị, provenance và validation được chuẩn hóa. |

### 33.1. Nhóm test tối thiểu cho mục tiêu bài

Nếu chỉ có thời gian triển khai một vòng test ban đầu, ưu tiên **C01, C03–C10, C13, C16–C17, C19, C23–C27, C29–C32, C34–C36, C38, C40–C41**. Đây là những nhánh ảnh hưởng trực tiếp tới **được gọi API hay không, có quyền không, điều kiện có đổi không và fallback có dùng được không**.

### 33.2. Đo lường thực tế cần có

Khi test trên thiết bị vật lý, ghi **thời gian nhận sample đầu tiên, tỷ lệ timeout, điện năng theo thời lượng đo, tần số mẫu quan sát thực, lỗi mở camera, mất kết nối BLE và tuổi/accuracy của location**. Các con số này phụ thuộc thiết bị và môi trường; không nên sao chép một ngưỡng cứng không có căn cứ vào mọi sản phẩm.

### 33.3. Test không phải bằng chứng cấp quyền

Fake trả PermissionGranted chỉ kiểm policy sau khi granted; nó không chứng minh iOS Info.plist hợp lệ, Android manifest đúng hay MDM không chặn chức năng. Điều đó cần kiểm trên build đã ký đúng và thiết bị/OS thực.

## 34. Kịch bản Gherkin nghiệm thu

~~~gherkin
Feature: Kiểm khả năng phần cứng và API trước khi dùng trong FieldNotes

  Scenario: Thiết bị không có camera
    Given thiết bị không công bố camera phù hợp
    When người dùng chọn Chụp ảnh
    Then ứng dụng không cố khởi tạo camera không có
    And không xin quyền CAMERA vô ích
    And có lựa chọn ảnh sẵn có nếu nghiệp vụ cho phép

  Scenario: Có camera nhưng chưa được cấp quyền
    Given thiết bị có camera sau và OS hỗ trợ capture API
    And quyền camera chưa được hỏi
    When người dùng chủ động chọn Chụp ảnh
    Then ứng dụng giải thích mục đích và xin quyền theo OS
    And chỉ thử mở camera khi được cấp quyền

  Scenario: Người dùng từ chối quyền camera
    Given thiết bị có camera sau
    And người dùng từ chối quyền camera
    When người dùng quay lại màn Biên bản
    Then không xuất hiện vòng lặp permission dialog
    And người dùng có đường chọn ảnh hoặc tiếp tục phù hợp

  Scenario: Đã có quyền nhưng camera bị chiếm
    Given camera sau tồn tại và quyền đã được cấp
    When CameraX hoặc AVFoundation không mở được session do camera bận
    Then ứng dụng xử lý lỗi mà không crash
    And cleanup tài nguyên đã tạo
    And không báo đã chụp ảnh

  Scenario: Thiếu gyroscope nhưng còn accelerometer
    Given thiết bị có accelerometer
    And không có gyroscope hoặc device motion phù hợp
    When người dùng mở phép đo cần gyroscope
    Then ứng dụng không giả cảm biến còn thiếu
    And giải thích giới hạn hoặc dùng quy trình thay thế được phép

  Scenario: Sensor đã đăng ký nhưng không có sample
    Given SensorManager hoặc Core Motion xác nhận sensor khả dụng
    When ứng dụng bắt đầu đọc nhưng không nhận sample trong giới hạn nghiệp vụ
    Then trạng thái là chưa đo thành công hoặc timeout
    And không lưu giá trị đo bằng 0 để che việc thiếu dữ liệu

  Scenario: Chuẩn hóa đơn vị Android và iOS
    Given Android đọc gia tốc theo m/s²
    And iOS đọc CMAcceleration theo đơn vị g
    When hai giá trị được đưa vào thuật toán chung
    Then ứng dụng quy đổi về cùng đơn vị
    And metadata nguồn và sai số được giữ theo policy

  Scenario: Có quyền vị trí nhưng dịch vụ bị tắt
    Given quyền location đã được cấp
    And Location Services đang bị tắt
    When người dùng chọn Thêm vị trí
    Then ứng dụng báo dịch vụ đang tắt
    And không gán thiếu hardware hoặc tọa độ giả 0,0

  Scenario: Vị trí chỉ chính xác gần đúng
    Given hệ điều hành chỉ cấp approximate location
    When FieldNotes nhận một tọa độ
    Then màn hình không mô tả đó là vị trí chính xác tuyệt đối
    And áp yêu cầu accuracy của nghiệp vụ trước khi lưu

  Scenario: BLE có nhưng radio đang tắt
    Given điện thoại có hỗ trợ Bluetooth LE
    And Bluetooth đang ở trạng thái powered off
    When người dùng chọn Kết nối đầu đo
    Then ứng dụng không bắt đầu scan trái trạng thái hoặc quyền
    And thông báo cách bật radio và thử lại

  Scenario: Đầu đo BLE rời đi trong lúc đo
    Given ứng dụng đã kết nối đầu đo hợp lệ
    When kết nối bị ngắt trước khi có sample hợp lệ
    Then ứng dụng ghi nhận DeviceDisconnected
    And không gán measurement chưa nhận là thành công

  Scenario: NFC không khả dụng
    Given thiết bị không có reader NFC phù hợp
    When người dùng chọn Đọc thẻ tài sản
    Then có thể nhập mã bằng tay theo nghiệp vụ
    And dữ liệu được đánh dấu nguồn nhập tay

  Scenario: Haptic không được hỗ trợ
    Given thiết bị không hỗ trợ rung nâng cao
    When người dùng lưu biên bản thành công
    Then ứng dụng vẫn hiển thị xác nhận bằng văn bản
    And lệnh Lưu không thất bại chỉ vì thiếu rung

  Scenario: Quyền thay đổi trong Settings
    Given lần kiểm tra trước cho biết camera permission đã bị từ chối
    When người dùng cấp quyền ở Settings và trở lại app
    Then ứng dụng kiểm tra lại quyền thay vì dùng cờ cached
    And vẫn kiểm lại khả năng camera trước khi mở session

  Scenario: Permission bị thu hồi giữa thao tác
    Given preflight vừa trả ReadyForAttempt
    When hệ điều hành thu hồi quyền ngay trước khi API chạy
    Then ứng dụng bắt lỗi/callback an toàn và cleanup
    And không hiển thị trạng thái thao tác thành công giả

  Scenario: Dữ liệu sensor không đạt chất lượng
    Given sensor gửi sample có nhiễu vượt ngưỡng nghiệp vụ
    When ứng dụng tính kết quả nghiêng
    Then kết quả không được đánh dấu measurement hợp lệ
    And người dùng có hướng dẫn giữ thiết bị ổn định hoặc đo lại

  Scenario: App dừng thu cảm biến khi không còn cần
    Given người dùng đang xem màn đo
    When người dùng rời màn hoặc app vào background theo policy
    Then sensor listener được hủy phù hợp vòng đời
    And app không tiếp tục thu thập khi không được phép
~~~

### 34.1. Chuyển Gherkin thành test thật

Step **“thiết bị không có camera”** có thể dùng fake capability source ở unit test hoặc một thiết bị thử nghiệm phù hợp. Step **“CameraX không mở được do busy”** cần fake operation controller hoặc môi trường tích hợp được điều khiển; không phụ thuộc việc mở thêm một app camera thủ công trong test tự động để tạo race khó ổn định.

### 34.2. Cần assert cả nguồn dữ liệu

Với kết quả đo, kiểm thêm **source, timestamp, unit, accuracyStatus và acquisitionStatus**. Một màn hình chỉ hiển thị “Không có NFC” đúng nhưng lại lưu mã nhập tay như NFC scan vẫn là lỗi hợp đồng dữ liệu.

## 35. Bài thực hành: kiểm phần cứng trước khi lập biên bản FieldNotes

### 35.1. Bối cảnh, dữ liệu và quy ước

Trong bài thực hành này, FieldNotes cần thực hiện **chụp ảnh hiện trường, gắn vị trí, đo độ nghiêng, đọc thẻ NFC và kết nối đầu đo BLE**. Ứng dụng có fallback phù hợp: chọn ảnh đã có, nhập địa chỉ, nhập kết quả đo từ thiết bị ngoài đã xác minh và nhập mã tài sản bằng tay. Nhãn **Đã lưu** chỉ xuất hiện khi dữ liệu liên quan được ghi bền vững; nhãn **Đã đo** chỉ xuất hiện sau sample đạt validation.

Bốn cấu hình dưới đây là **thiết bị giả định cho bài tập**, không phải mô tả model thương mại hoặc khả năng cố định của một iPhone/Android thực:

| Capability tại thời điểm T0 | **D-A** | **D-B** | **I-C** | **I-D** |
|---|---|---|---|---|
| Hệ nền tảng | Android API 35 | Android API 28 | iOS 17 | iOS 17 Simulator giả định |
| Camera sau | Có | Không | Có | Không |
| Camera trước | Có | Có | Có | Không |
| Quyền camera | Chưa hỏi | Đã cấp | Đã từ chối | Chưa hỏi |
| Accelerometer | Có | Có | Có | Không có dữ liệu sensor thật |
| Gyroscope | Có | Không | Có | Không |
| BLE hardware | Có | Không | Có | Không |
| BLE trạng thái hiện tại | **Tắt** | Không áp dụng | **poweredOn** | Không áp dụng |
| NFC reader | Không | Có, đang bật | Có khả năng đọc NDEF | Không |
| Vị trí permission | **Coarse only** | Chưa cấp | WhenInUse, reduced accuracy | Mô phỏng |
| Location Services | **Tắt** | Bật | Bật | Vị trí mô phỏng có thể cấu hình |
| Advanced haptics | Có theo giả định | Không | Không | Không |

**Quy tắc của bài:**

- **D-A** là máy Android chính. Khi chụp ảnh, **chỉ xin quyền sau khi người dùng nhấn Chụp**. Những trạng thái bên ngoài T0 được nêu riêng cho từng ca.
- Một camera có quyền nhưng bị chiếm dụng vẫn có thể không mở được.
- **NFC có/đang bật** chưa có nghĩa một thẻ đã được đọc.
- Quyền vị trí gần đúng không đáp ứng mặc định một yêu cầu phải xác định vị trí chính xác.
- **I-D là simulator**, không dùng để chứng minh khả năng sensor vật lý; các giá trị vị trí mô phỏng là môi trường test.
- **Các ca P1–P8 độc lập**, trừ khi một ca nói rõ sự kiện diễn ra tiếp nối trong chính ca đó. Không mang trạng thái permission đã đổi từ ca P1 sang ca P2.

### 35.2. Bài P1 — Chọn đường chụp ảnh tại T0

Đối với **D-A, D-B, I-C và I-D**, hãy ghi:

1. Thiết bị có camera sau đủ để **thử** chụp tem không?
2. Có cần xin permission vào lúc người dùng nhấn Chụp không?
3. Khi không thể chụp bằng camera sau, fallback nào hợp lệ?
4. Trạng thái nào phải hiển thị nếu ảnh được chụp nhưng ghi file thất bại?
5. Vì sao không thể kết luận một ảnh đã được lưu chỉ từ **hasCamera=true**?

**Gợi ý:** đánh giá camera sau trước, rồi permission, trạng thái OS và operation. D-B có camera trước không có nghĩa đáp ứng chắc chắn nghiệp vụ chụp tem bằng camera sau.

### 35.3. Bài P2 — Quyền được cấp nhưng camera vẫn bận

Đây là một ca **độc lập** cho **D-A**. Tại T0 người dùng chọn Chụp, app xin và được cấp CAMERA. Sau đó CameraX **hasCamera(DEFAULT_BACK_CAMERA)=true**, nhưng lần bind session đầu tiên trả lỗi **camera in use**. Người dùng chọn Thử lại sau khi ứng dụng khác đóng camera.

Nhiệm vụ:

1. Xác định có được hiển thị **“Đã chụp ảnh”** sau khi permission granted hay hasCamera=true không.
2. Đề xuất trạng thái ở lần bind lỗi và nút người dùng có thể chọn.
3. Phân biệt lỗi camera bận với lỗi không có phần cứng.
4. Sau retry bind thành công, camera chụp được ảnh nhưng file chưa được lưu, UI nên nói gì?

### 35.4. Bài P3 — Thiếu gyroscope trong phép đo nghiêng

FieldNotes yêu cầu một **phép đo nghiêng có điều kiện ổn định và quy tắc hiệu chuẩn**. Người dùng mở phép đo trên D-B (có accelerometer, không có gyro) và I-C (có cả hai).

Nhiệm vụ:

1. D-B có được phép gọi thẳng một thuật toán **bắt buộc dùng gyroscope** không?
2. Nếu domain cho phép ước tính góc nghiêng từ gravity vector khi máy đứng yên, cần kiểm những gì trước khi chấp nhận?
3. Trên I-C, có cả accelerometer và gyro có đủ chứng minh số đo đạt chuẩn công nghiệp không?
4. Viết trạng thái **acquisitionStatus** cho ca không có mẫu hợp lệ.
5. Nêu cách ghi **source** khi kỹ thuật viên nhập kết quả từ dụng cụ đo ngoài.

### 35.5. Bài P4 — Chuẩn hóa đơn vị cảm biến giữa Android/iOS

Đây là **ca tính toán độc lập**, giả định ở cùng tư thế và cùng điều kiện vật lý, sample đã được framework trả hợp lệ:

| Nền tảng | Giá trị gia tốc trục z | Đơn vị API |
|---|---|---|
| Android | **9,80665** | m/s² |
| iOS Core Motion | **1,0** | g |
| iOS Core Motion (sample khác) | **0,5** | g |

Nhiệm vụ:

1. Quy đổi **1,0 g** và **0,5 g** sang m/s² với hằng số **9,80665**.
2. Mẫu Android 9,80665 m/s² và mẫu iOS 1,0 g có cùng trị số sau khi chuẩn hóa không?
3. Vì sao các mẫu số bằng nhau **không tự chứng minh** hai thiết bị có cùng độ chính xác?
4. Nếu dữ liệu có nhiễu và máy đang tăng tốc, có nên dùng một mẫu để công bố góc nghiêng chính xác không?

### 35.6. Bài P5 — Vị trí của D-A và I-C

Tại T0:

- **D-A** chỉ có coarse permission; **Location Services tắt**.
- **I-C** được phép WhenInUse nhưng chọn **reduced accuracy** và Location Services bật.

Nhiệm vụ:

1. D-A nên báo **MissingGPS**, **PermissionDenied** hay **ServiceDisabled** ở thời điểm này?
2. Sau khi dịch vụ D-A bật, có được tự công bố tọa độ hiện tại là chính xác không?
3. I-C có thể lấy vị trí theo quyền hiện có, nhưng phải diễn giải tính chính xác ra sao?
4. Nếu người dùng không muốn cung cấp tọa độ, nhập địa chỉ tay phải có metadata nguồn gì?

### 35.7. Bài P6 — BLE và NFC

Tại T0:

- **D-A** có BLE nhưng Bluetooth đang tắt, không có NFC.
- **D-B** không có BLE nhưng có NFC và NFC đang bật.
- **I-C** BLE poweredOn và NDEF readingAvailable=true.

Nhiệm vụ:

1. D-A có được scan BLE ngay không, và NFC có fallback gì?
2. D-B có nên retry BLE liên tục để đợi radio không tồn tại xuất hiện không?
3. D-B/NFC và I-C/NFC có được ghi “Đã đọc mã tài sản” trước khi session thực sự nhận thẻ hợp lệ không?
4. I-C BLE poweredOn có chứng minh đầu đo đã kết nối không?
5. Nếu BLE ngắt trước khi trả measurement, acquisitionStatus nào phù hợp?

### 35.8. Bài P7 — Android lifecycle và quyền thay đổi

**Ca độc lập:** D-A đã được cấp camera permission và đang xem preview. Người dùng chuyển ứng dụng sang nền, vào Settings và thu hồi camera permission, sau đó mở lại FieldNotes.

Nhiệm vụ:

1. Trong lúc app vào nền, camera/sensor controller nên làm gì theo lifecycle?
2. Khi quay lại, có được dùng cờ **cameraReady=true** của T0 không?
3. Nếu camera capture đang chờ và OS trả SecurityException/runtime interruption, UI xử lý thế nào?
4. Một test Android instrumentation cần kiểm những mốc nào ngoài việc bấm Back?

### 35.9. Bài P8 — Thiết kế test và phát hành

Nhóm cần phát hành FieldNotes cho tablet/phone Android và iPhone/iPad. Hãy:

1. Chọn tối thiểu **12 ca C01–C48**, bắt buộc có thiếu camera, quyền denied, camera busy, location service off, sensor no sample và thay quyền giữa chừng.
2. Ghi rõ ca nào được chạy bằng **unit fake**, ca nào cần **emulator/simulator**, ca nào cần **thiết bị vật lý**.
3. Kiểm Android manifest **uses-feature required=false** đúng với fallback và merged manifest của build phát hành.
4. Kiểm iOS Info.plist usage strings/entitlement đúng mục đích.
5. Thiết kế accessibility label cho trạng thái không có cảm biến và các nút thử lại/nhập tay.
6. Đưa ra ba chỉ số sản phẩm để đo tác động của fallback, nhưng không log dữ liệu người dùng nhạy cảm.

### 35.10. Đáp án tự đối chiếu P1–P8

| Ca | Hướng giải đúng |
|---|---|
| **P1** | **D-A:** có rear, permission NotDetermined → xin khi user bấm Chụp rồi thử bind. **D-B:** không rear → front camera nếu được policy cho phép, nếu không chọn ảnh. **I-C:** rear có, permission Denied → không gọi capture, fallback ảnh/Settings. **I-D:** không rear → fallback; simulator không chứng minh camera vật lý. Capture chưa lưu file không được báo đã đính kèm. |
| **P2** | Granted và hasCamera=true chỉ cho thử; bind lỗi là **TemporarilyUnavailable/DeviceBusy**, cleanup rồi Retry/fallback. Bind thành công vẫn phải chờ capture và commit file mới báo ảnh đã lưu. |
| **P3** | D-B không chạy thuật toán bắt buộc gyro. Nếu dùng accelerometer thay thế phải đánh giá đứng yên, calibration, nhiễu, domain threshold; I-C có đủ phần cứng chưa đồng nghĩa chứng nhận độ chính xác. Chưa có mẫu hợp lệ là **UNAVAILABLE/FAILED**, không gán 0. Dữ liệu đo ngoài có **source=EXTERNAL_SENSOR**. |
| **P4** | **1,0 g = 9,80665 m/s²**; **0,5 g = 4,903325 m/s²**. Mẫu Android và iOS đầu tiên tương đương về trị số sau quy đổi, không đủ kết luận precision/calibration tương đương. |
| **P5** | D-A đúng là **ServiceDisabled** dù có coarse permission; bật service chưa chứng minh đã có fix chính xác. I-C có quyền vị trí nhưng đang **reduced accuracy**, phải ghi age/accuracy. Nhập tay cần source=MANUAL. |
| **P6** | D-A phải cho bật BLE trước scan, NFC fallback nhập mã. D-B không có BLE → Unsupported, không retry vô ích. NFC chỉ thành công khi nhận đúng tag/payload; I-C poweredOn không chứng minh đầu đo BLE đã kết nối. Disconnect trước sample hợp lệ → FAILED/UNAVAILABLE theo policy. |
| **P7** | Dừng/unbind tài nguyên khi background phù hợp; khi resume kiểm lại permission và capability, xử lý lỗi OS an toàn, không giữ preview giả. Test kiểm trạng thái UI, permission, listener cleanup và tính đúng của kết quả. |
| **P8** | Có tối thiểu 12 expected outcomes, tách unit policy với test API/device thực; không dùng simulator để kết luận chất lượng cảm biến; manifest/Info.plist đúng; có UX thay thế/trợ năng và telemetry giảm nhạy cảm. |

### 35.11. Bàn giao thực hành

Người học cần nộp:

- **Capability matrix** cho bốn thiết bị D-A, D-B, I-C, I-D, nêu rõ mỗi thuộc tính ở T0.
- Một **decision tree** hoặc state machine từ Unsupported → Permission → Service → Operation → Result.
- Android **CapabilityProbe**/Kotlin unit test và một test camera/sensor thật hoặc có lý do chưa thực hiện.
- iOS **CameraCapabilityChecking**/XCTest và checklist test Core Motion/AVFoundation trên thiết bị.
- Bảng giải P1–P7 có giá trị/đơn vị đúng, không cộng dồn các ca độc lập.
- Tối thiểu 12 case test có expected UI/data result và chiến lược fallback.
- Checklist privacy, permissions, lifecycle, battery, API support và store filtering.

### 35.12. Rubric chấm tự đánh giá

| Tiêu chí | Dấu hiệu đạt |
|---|---|
| **Phân biệt điều kiện** | Không gộp hardware, API, permission, service và operation success. |
| **Kiểm runtime** | Gọi API đúng OS/version, không crash khi thiếu phần cứng hoặc null. |
| **Quyền riêng tư** | Chỉ xin quyền cần thiết đúng lúc, xử lý từ chối và restriction. |
| **Native API** | Dùng đúng PackageManager/SensorManager/CameraX và Swift availability/Core Motion/AVFoundation. |
| **Data quality** | Đúng g↔m/s², không giả số đo, có provenance và accuracy. |
| **Lịch vòng đời** | Đăng ký/hủy sensor, camera/BLE đúng khi inactive/background. |
| **Fallback** | Vẫn thực hiện được tác vụ cho phép trên máy thiếu phần cứng. |
| **Kiểm thử** | Fake state transition và kiểm tra trên thiết bị thật khi cần. |

## 36. Sai lầm thường gặp khi kiểm khả năng thiết bị

| Sai lầm | Hậu quả | Cách khắc phục |
|---|---|---|
| Chỉ kiểm Android SDK_INT hoặc iOS #available | API tồn tại nhưng thiếu phần cứng | Kiểm cả hardware capability và runtime operation. |
| Dùng compileSdk/deployment target làm bằng chứng device support | Gọi chức năng không có trên máy cụ thể | Kiểm runtime theo tài liệu API. |
| Kiểm FEATURE_CAMERA_ANY rồi mặc định có camera sau | Tablet chỉ có camera trước vẫn được đưa vào luồng rear | CameraX/AVCaptureDevice selector theo lens cần dùng. |
| Có permission nghĩa là camera chắc chắn mở được | Camera busy/privacy restriction gây lỗi | Bắt operation error, cleanup và fallback. |
| Xem Denied là MissingHardware | UX sai, không có đường sửa đúng | Trạng thái permission và phần cứng tách biệt. |
| Lặp permission request ở mỗi lần mở màn | Gây phiền và không tôn trọng lựa chọn | Xin quyền just-in-time, rationale và Settings/fallback. |
| Xin tất cả permission lúc khởi chạy | Tăng nghi ngại quyền riêng tư | Chỉ xin quyền theo tác vụ người dùng đang làm. |
| Xin quyền camera chỉ để chọn ảnh có sẵn | Quyền không cần thiết | Dùng Photo Picker/system API đúng use case. |
| Quên Android uses-feature required=false | Store lọc thiết bị có thể dùng fallback | Rà manifest và merged manifest. |
| Bật required=true chỉ vì một màn có camera | Tablet thiếu camera không cài app dù vẫn nhập tay được | Xác định core feature/fallback trước khi đặt required. |
| Giả iOS Info.plist key = authorization | API vẫn có thể từ chối/terminate khi thiếu cấu hình | Khai báo đúng và kiểm permission runtime. |
| Gọi API iOS mới trên OS cũ không guard | Runtime failure hoặc incompatibility | #available theo API và deployment target. |
| Gọi API Android mới không kiểm version | NoSuchMethod/verify/runtime crash | SDK_INT/extension guard và fallback. |
| Không kiểm sensor null | NullPointerException hoặc đọc sensor khác | getDefaultSensor/isAvailable trước khi register. |
| Đăng ký sensor listener trong Compose body | Recomposition tạo nhiều listener, rò tài nguyên | Lifecycle/effect owner và unregister. |
| start updates được xem là đã nhận sample | UI báo “Đã đo” dù chưa có data | Chờ event hợp lệ, timeout/quality validation. |
| Giữ tham chiếu trực tiếp event.values | Buffer có thể bị tái sử dụng, số đo thay bất ngờ | Copy sample trước khi xử lý async. |
| Dùng SENSOR_DELAY_FASTEST không có lý do | Hao pin, có thể bị OS rate limiting | Chọn sampling theo UX/domain và đo thực tế. |
| Dùng Android m/s² như iOS g | Kết quả sai khác khoảng 9,80665 lần | Chuẩn hóa đơn vị và kiểm regression. |
| Xoay màn mà không tính hệ trục sensor | Hiển thị nghiêng sai hướng | Kiểm coordinate frame và orientation. |
| Không xét rung động/hiệu chuẩn | Công bố số đo có vẻ chính xác nhưng thực tế sai | Quality threshold và calibration policy. |
| Lấy vị trí cache rồi gọi “hiện tại” | Ghi sai địa điểm biên bản | Kiểm age, horizontalAccuracy, provider. |
| Coi không có GPS = không có location API | Bỏ khả năng location qua nguồn khác | Định nghĩa nhu cầu accuracy/provider theo domain. |
| Có fine permission = luôn precise location | Approximate/reduced accuracy làm sai kết quả | Kiểm accuracy authorization và kết quả thực. |
| Dùng tọa độ 0,0 cho missing location | Tạo vị trí giả có vẻ hợp lệ | Dùng null/Unavailable và nguồn nhập tay rõ. |
| Có BLE chip thì scan ngay | Radio off/permission fail/OS restrictions | Kiểm state và permission trước scan. |
| Có BLE poweredOn = đã kết nối cảm biến | Lưu measurement không có nguồn | Connect/discover/sample validation. |
| NFC readingAvailable = đọc được mọi tag | Sai protocol/entitlement/format | Kiểm loại session, entitlement và kết quả tag. |
| Rung không chạy làm transaction Lưu thất bại | Phụ thuộc không thiết yếu gây mất chức năng | Haptic chỉ là progressive enhancement. |
| Cache capability mãi từ app startup | Quyền, radio, ngoại vi thay đổi | Re-evaluate theo lifecycle/state callbacks. |
| Retry vô hạn khi thiếu phần cứng | Tốn pin, spinner vô tận | Unsupported → fallback, retry chỉ lỗi tạm. |
| Android emulator hỗ trợ sensor giả nên suy ra độ chính xác thật | Báo cáo sai năng lực thiết bị vật lý | Test hardware trên nhiều máy thật. |
| Chỉ unit test chính sách fake | Không phát hiện thiếu manifest/entitlement và lỗi driver | Integration/device tests có mục tiêu. |
| Không test file storage sau khi capture | Chụp xong nhưng ảnh mất | Kiểm persist, cleanup và storage failure. |
| Log raw BLE ID/tọa độ/body ảnh | Rủi ro riêng tư/tuân thủ | Log reason code giảm nhạy cảm. |
| Không có fallback trợ năng | User không thể xử lý thiếu cảm biến | Text/semantics, phím và thao tác thay thế. |

## 37. Checklist trước khi phát hành

### 37.1. Cấu hình platform

- **Android minSdk/compileSdk/targetSdk** được ghi rõ; các API mới có runtime guards.
- Android Manifest **uses-feature** phân biệt rõ required/optional; kiểm merged manifest của build phát hành.
- Android runtime permissions được xin theo nhu cầu, các quy tắc location/BLE/background đúng target.
- iOS deployment target và **#available** phù hợp với API đang dùng.
- Các khóa **NSCameraUsageDescription, NSLocationWhenInUseUsageDescription, NSBluetoothAlwaysUsageDescription, NSMotionUsageDescription, NFCReaderUsageDescription** chỉ được thêm khi thực sự cần và đúng API.
- Entitlement/capability iOS liên quan (như NFC) và code signing đã kiểm chứng trong bản build cài thật.

### 37.2. Khả năng thiết bị và vận hành

- Tác vụ yêu cầu **camera sau** kiểm camera sau, không chỉ camera bất kỳ.
- SensorManager/Core Motion dùng đúng loại sensor và xử lý null/Unavailable.
- Có nhánh không có gyro/deviceMotion/NFC/BLE/haptic.
- Permission denied/restricted được phân biệt khi API có thông tin.
- Location service, BLE state và external device attachment được đánh giá lại khi thay đổi.
- Operation controller xử lý busy/timeout/disconnect, không tin preflight là success.
- Sample có unit, timestamp, quality/provenance và validation theo nghiệp vụ.

### 37.3. Lifecycle, UX và privacy

- Camera/motion/BLE được mở và giải phóng theo owner/lifecycle; không rò callback sau khi view bị hủy.
- Không stream sensor liên tục trong background nếu không có use case/quyền tương ứng.
- Permission prompt xuất hiện đúng lúc, có đường từ chối và fallback.
- UI không nói **Đã đo/Đã lưu** trước khi có kết quả đủ điều kiện và commit storage.
- Cảm biến thiếu không tự trở thành 0 hoặc chuỗi “null” hiển thị như dữ liệu đo.
- TalkBack/VoiceOver có thể nhận trạng thái và chọn fallback.
- Không đưa ảnh, tọa độ, BLE identifiers hoặc token vào log không cần thiết.

### 37.4. Kiểm thử và theo dõi

- Có **fake probe** cover các gate Unsupported/Permission/Service/Ready/TemporaryFailure.
- Có test revoke permission, settings return, sensor no sample, camera busy và file save failure.
- Có test camera front-only, missing sensor và BLE/NFC absent.
- Có test đơn vị Android/iOS, orientation và sensor quality.
- Có **thiết bị vật lý** cho ít nhất những tính năng mà simulator không mô phỏng đủ.
- Kết quả thiết bị ghi rõ OS version, hardware, permission và dữ liệu thực/mô phỏng.
- Monitoring phân biệt **capability unsupported** với **permission denied** và **operation failed**; tránh thu thập dữ liệu nhạy cảm.

## 38. Tài liệu chính thức để tra cứu khi triển khai

### 38.1. Android

- [Android Developers — PackageManager](https://developer.android.com/reference/android/content/pm/PackageManager): hasSystemFeature và feature constants.
- [Android Developers — Uses-feature](https://developer.android.com/guide/topics/manifest/uses-feature-element): điều kiện phần cứng, required flag và lọc thiết bị.
- [Android Developers — Sensor overview](https://developer.android.com/develop/sensors-and-location/sensors/sensors_overview): loại sensor, đăng ký callback, vòng đời.
- [Android Developers — SensorManager](https://developer.android.com/reference/android/hardware/SensorManager): getDefaultSensor, registerListener và sensor APIs.
- [Android Developers — Request app permissions](https://developer.android.com/training/permissions/requesting): permission request và xử lý kết quả.
- [Android Developers — CameraX](https://developer.android.com/media/camera/camerax): camera provider, use case và lifecycle.
- [Android Developers — Camera2](https://developer.android.com/reference/android/hardware/camera2/CameraManager): thông tin camera và characteristics.
- [Android Developers — Location permissions](https://developer.android.com/develop/sensors-and-location/location/permissions): coarse/fine và các phạm vi vị trí.
- [Android Developers — Bluetooth permissions](https://developer.android.com/develop/connectivity/bluetooth/bt-permissions): phiên bản OS và scan/connect.
- [Android Developers — NFC overview](https://developer.android.com/develop/connectivity/nfc): reader/tag và cấu hình NFC.
- [Android Developers — Photo Picker](https://developer.android.com/training/data-storage/shared/photopicker): chọn ảnh với quyền tối thiểu khi phù hợp.
- [Android Developers — SDK extensions](https://developer.android.com/guide/sdk-extensions): availability với SDK extensions.

### 38.2. Apple iOS

- [Apple — Core Motion](https://developer.apple.com/documentation/coremotion): CMMotionManager và cảm biến chuyển động.
- [Apple — CMMotionManager](https://developer.apple.com/documentation/coremotion/cmmotionmanager): accelerometer/gyroscope/deviceMotion availability.
- [Apple — AVFoundation](https://developer.apple.com/documentation/avfoundation): camera, video và capture session.
- [Apple — AVCaptureDevice](https://developer.apple.com/documentation/avfoundation/avcapturedevice): camera discovery và authorization.
- [Apple — Core Location](https://developer.apple.com/documentation/corelocation): quyền dịch vụ vị trí và độ chính xác.
- [Apple — CLLocationManager](https://developer.apple.com/documentation/corelocation/cllocationmanager): authorization/service và location updates.
- [Apple — Core Bluetooth](https://developer.apple.com/documentation/corebluetooth): central manager và trạng thái BLE.
- [Apple — Core NFC](https://developer.apple.com/documentation/corenfc): NFC reader availability, entitlement và tag.
- [Apple — Core Haptics](https://developer.apple.com/documentation/corehaptics): khả năng haptic và engine.
- [Apple — Requesting authorization to capture and save media](https://developer.apple.com/documentation/avfoundation/requesting-authorization-to-capture-and-save-media): camera/microphone access.
- [Apple — Information Property List](https://developer.apple.com/documentation/bundleresources/information-property-list): usage descriptions và cấu hình app.

### 38.3. Bảo mật và chất lượng

- [OWASP MASVS](https://mas.owasp.org/MASVS/): yêu cầu bảo mật cho ứng dụng di động.
- [OWASP MASTG](https://mas.owasp.org/MASTG/): hướng kiểm thử quyền, lưu trữ, tương tác OS và dữ liệu nhạy cảm.

**Lưu ý phiên bản:** các ví dụ Android/iOS sử dụng API phổ biến nhưng SDK, permission rules, Store policy, hardware catalog và background execution behavior có thể thay đổi. Trước phát hành, kiểm tra **tài liệu tương ứng với minSdk/targetSdk, iOS deployment target, phiên bản CameraX/Core Motion và các thiết bị mục tiêu thực tế**. Bài không khẳng định đã chạy code trên thiết bị hoặc đã kiểm thử phần cứng của một model cụ thể.

## 39. Kết luận

**Kiểm tra phần cứng và API trước khi sử dụng là một chuỗi quyết định, không phải một câu lệnh trả Boolean.** Với FieldNotes, ứng dụng cần biết **OS hỗ trợ API nào, thiết bị có phần cứng phù hợp không, người dùng/chính sách đã cấp quyền chưa, dịch vụ có đang bật không và thao tác thực sự có thành công không**. Android có PackageManager, SensorManager, CameraX, hệ thống permission và các service trạng thái; iOS có #available, Core Motion, AVFoundation, Core Location, Core Bluetooth, Core NFC và Core Haptics. Mọi kết quả phải có lý do rõ để UI chọn đường **thử lại, xin quyền, mở Settings, dùng fallback hoặc dừng an toàn**. Khi còn bảo vệ đúng đơn vị, độ tin cậy, thời điểm, quyền riêng tư và vòng đời cảm biến, ứng dụng có thể phục vụ nhiều loại thiết bị mà không crash, không đòi quyền thừa và không biến dữ liệu chưa đo thành báo cáo có vẻ hợp lệ.
