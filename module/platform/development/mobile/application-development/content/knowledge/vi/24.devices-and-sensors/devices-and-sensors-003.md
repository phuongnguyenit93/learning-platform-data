# Quản lý orientation, chuyển động và dữ liệu cảm biến nhiễu

## 1. Bài toán: điện thoại xoay, rung và thay đổi hướng có ý nghĩa gì?

Trong ứng dụng di động, **orientation** có thể chỉ ba thứ rất khác nhau: màn hình đang **dọc/ngang**, thiết bị đang **nghiêng/xoay trong không gian**, hoặc thiết bị đang **hướng về một phương trên Trái Đất**. Một ứng dụng xử lý cả ba như cùng một giá trị sẽ sớm gặp lỗi: giao diện đổi layout vì cảm biến dao động, mũi tên chỉ hướng nhảy liên tục, hoặc sự kiện “lắc điện thoại” được kích hoạt dù máy chỉ rung nhẹ trên giá đỡ.

Ví dụ xuyên suốt là ứng dụng giao nhận giả định **Delivery**. Nhân viên **A** gắn điện thoại lên giá đỡ để xem đơn **73**, xoay điện thoại khi kiểm tra chứng từ, rồi chụp ảnh xác nhận. Ứng dụng cần:

- Thích ứng giao diện khi **không gian cửa sổ** chuyển từ hẹp sang rộng; không ép landscape chỉ vì tay người dùng nghiêng thiết bị.
- Nếu có tính năng **căn điện thoại trước khi chụp**, xác định độ nghiêng so với tư thế tham chiếu đã hiệu chuẩn; hiển thị hướng dẫn ổn định, không giật vì nhiễu.
- Nếu có cử chỉ **lắc để mở báo lỗi** (chỉ là tùy chọn, không thay nút), tránh nhận nhầm rung xe hoặc một xung nhiễu thành lệnh.
- Khi A rời màn, ứng dụng vào nền hoặc nhân viên **B** đăng nhập, dừng/đổi phạm vi xử lý cảm biến phù hợp; không để callback của A cập nhật dữ liệu đơn **91** của B.
- Nếu cảm biến thiếu, dữ liệu không hợp lệ hoặc việc đọc bị hệ điều hành hạn chế, vẫn có đường thao tác thủ công và trạng thái lỗi dễ hiểu.

Đây là bài **“Quản lý orientation, chuyển động và dữ liệu cảm biến nhiễu”** thuộc chương **“Thiết bị và cảm biến”**, module **MOBILE_APPLICATION_DEVELOPMENT**: thiết kế, kiểm thử và phát hành ứng dụng Android/iOS bằng SDK gốc, quản lý vòng đời, quyền thiết bị, lưu trữ ngoại tuyến và tác vụ nền, đồng thời đánh giá lựa chọn đa nền tảng.

**Dữ kiện A/B, đơn 73/91 và các ngưỡng đo trong bài chỉ là giả định để học tập.** Chúng không phải đặc tả an toàn hay số đo đã được hiệu chuẩn cho mọi phần cứng.

### Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **screen/interface orientation**, **device attitude**, **heading**, chuyển động tịnh tiến và thay đổi hướng do xoay.
2. Hiểu đơn vị, hệ trục, timestamp, tần số lấy mẫu và độ tin cậy của accelerometer, gyroscope, magnetometer và sensor-fusion outputs.
3. Chọn **Android SensorManager/rotation vector** hoặc **iOS Core Motion** đúng tác vụ; không dùng cảm biến vật lý để điều khiển layout khi window size mới là điều kiện cần.
4. Thiết kế pipeline nhận mẫu, kiểm tra hợp lệ, xử lý mất mẫu và lọc nhiễu bằng low-pass/high-pass, median/hysteresis hoặc sensor fusion.
5. Giảm false positive, gyro drift và lỗi góc ±180°, phân biệt sai lệch do từ trường với lỗi giao diện.
6. Quản lý lifecycle, pin, privacy, permission theo API thực sự sử dụng, account scope và accessibility.
7. Viết test có fake sensor/timestamp và kiểm tra trên thiết bị thực với các tư thế/chuyển động có thể tái lập.

## 2. Thuật ngữ: đừng gọi mọi thứ là “xoay màn hình”

| Thuật ngữ | Ý nghĩa | Nguồn dữ liệu phù hợp | Ví dụ |
| --- | --- | --- | --- |
| **Screen/interface orientation** | Giao diện/cửa sổ đang bố trí dọc hay ngang theo OS | Window metrics, configuration, scene interface orientation | Một màn danh sách dùng 1 cột/2 cột |
| **Display rotation** | Phép xoay giữa các hướng của màn hình vật lý | Display/WindowManager hoặc scene | Các giá trị 0°, 90°, 180°, 270° theo API |
| **Device attitude** | Tư thế 3D của thiết bị so với hệ quy chiếu | Rotation vector, quaternion, Core Motion attitude | Điện thoại nghiêng so với giá đỡ |
| **Heading/azimuth** | Phương hướng ngang so với bắc từ/bắc thực tùy reference | Magnetometer + fusion, Core Location heading | Mũi tên la bàn |
| **Angular velocity** | Tốc độ quay quanh trục | Gyroscope | Quay nhanh quanh trục z |
| **Acceleration** | Gia tốc đo trong hệ trục thiết bị; có/không có gravity tùy API | Accelerometer / linear acceleration / userAcceleration | Thiết bị bị giật khi xe đi qua ổ gà |
| **Gravity vector** | Vector trọng lực ước lượng theo trục thiết bị | Gravity sensor, fused motion | Xác định trục thẳng đứng |
| **Motion gesture** | Sự kiện suy luận từ một chuỗi mẫu | Logic lọc/threshold/classifier | Lắc để mở màn báo lỗi |

**Screen orientation không nhất thiết đổi khi device attitude đổi.** Người dùng có thể khóa xoay màn hình, ứng dụng ở multiwindow, máy tính bảng trên giá đỡ, thiết bị gập hoặc iPad Stage Manager với cửa sổ thay đổi kích thước độc lập với hướng máy.

**Rotation không đồng nhất với heading.** Rotation vector dựa trên gravity/gyro có thể cho roll/pitch ổn định nhưng yaw vẫn có thể trôi theo thời gian. Heading so với bắc từ cần thêm tham chiếu từ trường; “bắc thực” còn liên quan địa từ/định vị tùy API.

### 2.1. Chốt một câu hỏi nghiệp vụ trước khi đọc sensor

- “Màn danh sách có đủ rộng cho hai cột không?” → **Window size**, không phải accelerometer.
- “Điện thoại đang nghiêng hơn 15° so với tư thế người dùng vừa hiệu chuẩn?” → **Attitude/gravity** trong hệ quy chiếu được định nghĩa.
- “Có rung/giật đủ mạnh để nhận cử chỉ?” → **Linear acceleration + bộ lọc + hysteresis**.
- “Mũi tên chỉ Bắc thực ở đâu?” → **Heading API và điều kiện hiệu chuẩn/permission**.
- “Đơn hàng đã được xác nhận chưa?” → **Backend/DB**, không liên quan sensor.

## 3. Các cảm biến và đại lượng Android/iOS dễ nhầm

| Đại lượng | Android | iOS | Đơn vị cần kiểm tra | Hạn chế |
| --- | --- | --- | --- | --- |
| Gia tốc thô (bao gồm thành phần gravity) | `TYPE_ACCELEROMETER` | `CMAccelerometerData.acceleration` | Android **m/s²**; iOS **g** | Nhiễu, rung, bias, có gravity |
| Gia tốc tịnh tiến ước lượng | `TYPE_LINEAR_ACCELERATION` | `CMDeviceMotion.userAcceleration` | Android **m/s²**; iOS **g** | Phụ thuộc fusion, có sai số khi quay nhanh |
| Trọng lực ước lượng | `TYPE_GRAVITY` | `CMDeviceMotion.gravity` | Android **m/s²**; iOS **g** | Trễ, phụ thuộc bộ lọc và tư thế |
| Tốc độ góc | `TYPE_GYROSCOPE` | `CMGyroData.rotationRate` / deviceMotion rotationRate | **rad/s** | Bias/drift, nhiễu, tốc độ/chi phí năng lượng |
| Từ trường | `TYPE_MAGNETIC_FIELD` | `CMMagnetometerData.magneticField` | **µT** trên cả hai | Dễ sai gần sắt, nam châm, xe, ốp |
| Tư thế phối hợp sensor | `TYPE_ROTATION_VECTOR` / `TYPE_GAME_ROTATION_VECTOR` | `CMDeviceMotion.attitude` | Quaternion/rotation matrix/Euler | Reference frame, heading và drift khác nhau |
| Heading cho la bàn | Sensor fusion hoặc API thích hợp | `CLLocationManager` heading | Độ, accuracy theo API | Từ trường/định vị và quyền phù hợp |
| Hướng layout của cửa sổ | `Configuration`/Window metrics | `UIWindowScene.interfaceOrientation` + size | Enum/size | Không phải cảm biến gia tốc |

Giá trị chuẩn trọng lực tham khảo gần mặt đất thường lấy \(g_0 \approx 9{,}80665\ \text{m/s}^2\), nhưng gia tốc thực tế và kết quả fusion không luôn bằng đúng hằng số đó.

**Trên iOS, `1 g` khi đứng yên có độ lớn khoảng 9,80665 m/s², không phải 1 m/s².** Không được so ngưỡng trực tiếp từ `userAcceleration` của Core Motion với ngưỡng Android `TYPE_LINEAR_ACCELERATION` mà quên đổi đơn vị.

### 3.1. Sensor thật, sensor ảo và sensor không sẵn có

Android phân biệt các sensor phần cứng và **sensor tổng hợp/ảo** do hệ thống cung cấp. Một thiết bị có thể không có gyroscope, không có magnetic field sensor hoặc không có rotation vector như kỳ vọng. iOS cung cấp `CMMotionManager.isDeviceMotionAvailable`, `isAccelerometerAvailable`…; không giả định mọi iPad/iPhone hoặc simulator có luồng giống phần cứng thật.

Không có sensor không đồng nghĩa ứng dụng bị hỏng: tắt tính năng phụ thuộc sensor, giữ nút thao tác thủ công, thông báo rõ. Nếu tác vụ cần một mức accuracy không đạt được trên thiết bị, **không tạo số liệu giả để vượt kiểm thử**.

## 4. Hệ trục tọa độ: dữ liệu 3D không tự cùng chiều với màn hình

Một mẫu sensor có thể là vector:

\[
\mathbf a_d = (a_x,a_y,a_z), \qquad
\|\mathbf a_d\|=\sqrt{a_x^2+a_y^2+a_z^2}.
\]

Ký hiệu `d` cho biết **device coordinate frame**. Việc đọc `a_x>0` có ý nghĩa gì phụ thuộc tài liệu API và tư thế thiết bị; không mặc định “x luôn là phía Đông” hay “y luôn hướng lên màn hình đã xoay”.

### 4.1. Android sensor coordinate system

Theo hệ trục cảm biến Android đối với thiết bị đặt ở tư thế tự nhiên, màn hình hướng lên và thiết bị không xoay:

- **X** hướng sang phải của thiết bị.
- **Y** hướng về phía trên của thiết bị.
- **Z** hướng ra ngoài mặt màn hình.

**Trục sensor không tự hoán đổi khi UI xoay.** Nếu màn hình chuyển từ portrait sang landscape, các giá trị `SensorEvent.values` vẫn theo **device coordinate frame**. Muốn hiển thị một mũi tên theo “mép trên màn hình”, cần chuyển đổi/remap từ hệ trục thiết bị sang hệ trục phù hợp display.

### 4.2. iOS Core Motion reference frame

`CMDeviceMotion` trả các vector liên quan gravity/user acceleration và attitude theo **reference frame được chọn**. Các frame như `.xArbitraryZVertical` có trục Z theo phương thẳng đứng và trục X tùy mốc ban đầu: không có cam kết trục X chỉ Bắc. Những reference frame dùng **magnetic north** hoặc **true north** có ràng buộc khả dụng, hiệu chuẩn và/hoặc dịch vụ hệ thống. Phải kiểm tra `CMMotionManager.availableAttitudeReferenceFrames()` và ý nghĩa frame trong API.

Không lấy trực tiếp một góc Euler từ Core Motion và coi có cùng dấu, cùng trục và cùng reference với góc từ Android `SensorManager.getOrientation`. **Định nghĩa một canonical frame ở tầng domain**, tài liệu hóa thứ tự và dấu quay, rồi viết adapter riêng.

### 4.3. Góc trong toán học, UI và các thư viện

| Giá trị | Đơn vị thường gặp | Ghi chú |
| --- | --- | --- |
| Gyroscope angular velocity | rad/s | Không phải deg/s |
| Android `getOrientation()` | **radian** | Azimuth/pitch/roll theo convention Android |
| Core Motion attitude roll/pitch/yaw | **radian** | Theo reference frame/convention của Core Motion |
| UI text “nghiêng 15°” | **độ** | Đổi từ radian: `rad × 180 / π` |
| Heading Core Location | **độ** | Có accuracy và magnetic/true khác nhau |
| Display rotation | Enum tương ứng 0/90/180/270 | Không phải yaw đo từ gyroscope |

Một lỗi thường gặp là so `pitchRadians > 15` khi yêu cầu 15 độ; thực tế 15 radian lớn hơn nhiều vòng quay.

## 5. Công thức cơ bản: gravity, linear acceleration và rotation

Có thể hình dung mẫu accelerometer ở mức khái niệm:

\[
\mathbf a_{\text{measured}} \approx
\mathbf g_{\text{device}} +
\mathbf a_{\text{linear,device}} +
\mathbf b + \boldsymbol{\eta},
\]

trong đó `b` là bias và `η` là nhiễu. Đây là **mô hình trực giác**, không phải convention dấu chính xác của mọi sensor/OS. Đặc biệt, định nghĩa “specific force” trong cảm biến vật lý có dấu phụ thuộc quy ước; hãy dùng tài liệu của SDK để áp dụng đúng dấu/trục.

Khi cần ước lượng chuyển động tịnh tiến, một phép lọc đơn giản:

\[
\widehat{\mathbf a}_{\text{linear}} =
\mathbf a_{\text{measured}} - \widehat{\mathbf g}_{\text{device}}.
\]

**Không lấy \(\|\mathbf a_{\text{measured}}\|-9{,}81\) thay cho vector gia tốc tịnh tiến.** Phép trừ độ lớn có thể bỏ sót gia tốc ngang, và một cú xoay nhanh khi máy đang rung có thể tạo sai khác lớn. Ưu tiên `TYPE_LINEAR_ACCELERATION`/`userAcceleration` khi có chất lượng đủ, hoặc fusion/low-pass được kiểm thử.

### 5.1. Quaternion và rotation matrix

Một tư thế quay 3D có thể biểu diễn bằng quaternion đơn vị \(q=(w,x,y,z)\) hoặc ma trận quay \(R\). Ưu điểm của quaternion: có thể kết hợp/interpolate rotation ổn định hơn khi đi qua một số góc Euler đặc biệt; \(q\) và \(-q\) đại diện cùng một orientation.

Góc lệch giữa tư thế tham chiếu `q_ref` và tư thế hiện tại `q` có thể lấy bằng:

\[
\theta =
2\arccos\left(\operatorname{clamp}(
|\langle q_{\mathrm{ref}},q\rangle|,\ 0,\ 1)\right).
\]

Công thức giả định **hai quaternion đã được chuẩn hóa, cùng hệ quy chiếu và thứ tự thành phần nhất quán**. Lấy trị tuyệt đối của dot product vì `q` và `-q` chỉ cùng một rotation. Kết quả góc lệch nằm trong khoảng \(0 \ldots \pi\) rad.

**Nếu chỉ muốn độ nghiêng so với trọng lực**, có thể so góc giữa hai vector gravity đã normalize; khi đó xoay quanh trục thẳng đứng (yaw) không làm thay đổi tilt. Nếu dùng full quaternion distance, yaw thay đổi cũng ảnh hưởng `θ`. Chọn phép đo đúng mục tiêu, đừng dùng full attitude distance rồi gọi nó là “nghiêng” nếu cần bỏ qua yaw.

## 6. Layout orientation: ưu tiên kích thước cửa sổ, không ưu tiên sensor

Yêu cầu “khi giao diện rộng thì hiện hai cột” là bài toán **adaptive UI**. Ứng dụng không nên tự đọc accelerometer rồi chuyển thành landscape, vì:

- Người dùng có thể khóa auto-rotate.
- Điện thoại đặt nghiêng 20° nhưng cửa sổ vẫn portrait.
- Multiwindow và thiết bị gập có thể thay đổi diện tích hiển thị không cần xoay thiết bị.
- Screen reader/font lớn và split-screen làm kích thước hiệu dụng khác nhau.
- App có thể nằm trong một cửa sổ nhỏ trên màn hình vật lý landscape.

### 6.1. Android: Configuration, WindowMetrics và Compose

Một màn Jetpack Compose có thể thay layout theo **available width** của container; với cấu trúc toàn app có thể dùng Window Size Classes và WindowManager theo dependency/version tương ứng.

~~~kotlin
import androidx.compose.foundation.layout.BoxWithConstraints
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.unit.dp

@Composable
fun DeliveryOrdersPane() {
    BoxWithConstraints {
        val showTwoPanes = maxWidth >= 600.dp

        if (showTwoPanes) {
            // Phác thảo: danh sách trái + chi tiết phải.
            Text("Bố cục hai vùng")
        } else {
            // Phác thảo: danh sách và chi tiết theo navigation.
            Text("Bố cục một vùng")
        }
    }
}
~~~

`600.dp` là **ngưỡng minh họa cho component này**, không phải quy tắc chính thức duy nhất cho mọi layout. Với màn có keyboard/insets/fold posture, cần tính **không gian thực** và semantics của app, không áp dụng độ rộng vật lý màn hình cứng.

### 6.2. iOS SwiftUI: container/scene là nguồn layout

~~~swift
import SwiftUI

struct OrdersAdaptiveView: View {
    var body: some View {
        GeometryReader { proxy in
            let wide = proxy.size.width >= 620

            Group {
                if wide {
                    Text("Danh sách và chi tiết")
                } else {
                    Text("Danh sách một vùng")
                }
            }
            .frame(
                maxWidth: .infinity,
                maxHeight: .infinity
            )
        }
    }
}
~~~

`620 point` cũng là ngưỡng ứng dụng giả định; khi thiết kế thật, ưu tiên size classes, container-relative APIs và adaptive navigation theo phiên bản iOS. **`UIDevice.current.orientation` không phải nguồn điều kiện layout đáng tin cậy** cho multiwindow hoặc khi orientation chưa rõ (`faceUp`, `unknown`).

### 6.3. Rotation lock và user choice

Trừ khi ứng dụng có nhu cầu đặc biệt như game/camera, tránh ép orientation gây xung đột với nhu cầu accessibility. Nếu phải khóa hướng cho một màn, giải thích dựa trên nghiệp vụ, cập nhật manifest/Info.plist/orientation masks phù hợp và test trạng thái quay trở lại. Đừng dùng cảm biến để “vượt” khóa xoay của OS.

## 7. Android: lấy device attitude bằng rotation vector

Android `SensorManager` cung cấp `TYPE_ROTATION_VECTOR` khi thiết bị hỗ trợ fusion phù hợp. Nó diễn tả **tư thế** để xây ma trận quay; không nên dùng `TYPE_ORIENTATION` (cảm biến định hướng legacy đã bị deprecated) làm lựa chọn mới.

### 7.1. Kotlin lifecycle-aware listener

~~~kotlin
import android.content.Context
import android.hardware.Sensor
import android.hardware.SensorEvent
import android.hardware.SensorEventListener
import android.hardware.SensorManager
import android.os.Build
import android.os.Bundle
import android.view.Surface
import androidx.activity.ComponentActivity

class AttitudeActivity : ComponentActivity(), SensorEventListener {
    private lateinit var sensors: SensorManager
    private var rotationVector: Sensor? = null

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        sensors = getSystemService(Context.SENSOR_SERVICE)
            as SensorManager
        rotationVector = sensors.getDefaultSensor(
            Sensor.TYPE_ROTATION_VECTOR
        )
    }

    override fun onResume() {
        super.onResume()
        rotationVector?.let { sensor ->
            val registered = sensors.registerListener(
                this,
                sensor,
                SensorManager.SENSOR_DELAY_UI
            )
            if (!registered) {
                // Hiển thị fallback: thiết bị không cung cấp stream.
            }
        } ?: run {
            // Không có rotation vector -> fallback/manual mode.
        }
    }

    override fun onPause() {
        sensors.unregisterListener(this)
        super.onPause()
    }

    override fun onAccuracyChanged(
        sensor: Sensor?,
        accuracy: Int
    ) {
        // Ghi nhận accuracy khi loại sensor/OS hỗ trợ,
        // không giả mọi sensor có calibration field.
    }

    override fun onSensorChanged(event: SensorEvent) {
        if (event.sensor.type != Sensor.TYPE_ROTATION_VECTOR) return

        val rawMatrix = FloatArray(9)
        SensorManager.getRotationMatrixFromVector(
            rawMatrix, event.values
        )

        val rotation = if (
            Build.VERSION.SDK_INT >= Build.VERSION_CODES.R
        ) {
            display?.rotation ?: Surface.ROTATION_0
        } else {
            @Suppress("DEPRECATION")
            val legacyRotation = windowManager.defaultDisplay.rotation
            legacyRotation
        }

        val (xAxis, yAxis) = when (rotation) {
            Surface.ROTATION_90 ->
                SensorManager.AXIS_Y to
                    SensorManager.AXIS_MINUS_X
            Surface.ROTATION_180 ->
                SensorManager.AXIS_MINUS_X to
                    SensorManager.AXIS_MINUS_Y
            Surface.ROTATION_270 ->
                SensorManager.AXIS_MINUS_Y to
                    SensorManager.AXIS_X
            else ->
                SensorManager.AXIS_X to
                    SensorManager.AXIS_Y
        }

        val mappedMatrix = FloatArray(9)
        if (!SensorManager.remapCoordinateSystem(
                rawMatrix, xAxis, yAxis, mappedMatrix
            )
        ) return

        val orientationRad = FloatArray(3)
        SensorManager.getOrientation(
            mappedMatrix, orientationRad
        )

        val azimuthRad = orientationRad[0]
        val pitchRad = orientationRad[1]
        val rollRad = orientationRad[2]

        // UI/business layer cần quy ước rõ, lọc và guard
        // account/lifecycle; đừng gán 3 góc làm layout.
        onAttitude(azimuthRad, pitchRad, rollRad)
    }

    private fun onAttitude(
        azimuth: Float,
        pitch: Float,
        roll: Float
    ) {
        // Demo hook: cần chuyển dữ liệu vào state owner.
    }
}
~~~

**Phạm vi ví dụ:** Activity hiển thị attitude khi foreground. Không tự chạy liên tục ở background; với app thực, dùng repository/flow hoặc callback channel có kiểm soát, tránh tính ma trận/cấp phát nhiều mảng trên main thread ở sample rate cao. Nếu chuyển event sang coroutine, **copy các giá trị cần dùng** vì `SensorEvent.values` có thể được tái sử dụng sau callback.

### 7.2. Đọc góc và hiểu reference frame

- `getRotationMatrixFromVector` chuyển rotation vector thành ma trận.
- `remapCoordinateSystem` điều chỉnh trục theo hướng hiển thị nếu mục tiêu là render theo screen axes.
- `getOrientation` trả **azimuth/pitch/roll theo radian** và convention Android.
- Chúng **không tự loại bỏ nhiễu** hay tạo heading tuyệt đối đáng tin cậy cạnh vật liệu từ tính.
- `TYPE_GAME_ROTATION_VECTOR` thường không cần magnetic north, hữu ích cho game/tư thế tương đối nhưng **yaw có thể trôi**; không dùng làm la bàn chỉ bắc.
- `TYPE_ROTATION_VECTOR` có thể dùng magnetometer và reference theo Earth; không cam kết ổn định trong mọi môi trường.

Nếu mục tiêu là góc nghiêng **so với tư thế đã hiệu chuẩn** và không quan tâm hướng Bắc, hãy cân nhắc quaternion/gravity relative thay vì hiển thị azimuth tuyệt đối.

### 7.3. Remap chỉ khi sản phẩm cần

Nếu dùng dữ liệu để điều khiển mô hình 3D gắn với **thiết bị**, có thể cần giữ **device frame**. Nếu điều khiển indicator gắn với **mép trên màn hình**, mới remap theo display orientation. Không remap hai lần: một lần ở sensor adapter và một lần ở UI. Test thiết bị có hướng tự nhiên landscape (một số tablet) để không suy luận “ROTATION_0 luôn portrait”.

## 8. iOS: Core Motion deviceMotion và reference frame rõ ràng

`CMMotionManager` hỗ trợ accelerometer, gyro, magnetometer và `deviceMotion` tổng hợp khi có phần cứng. `CMDeviceMotion` cung cấp attitude quaternion/rotation matrix, gravity, userAcceleration và rotationRate từ sensor fusion.

### 8.1. Swift: start/stop theo vòng đời màn

~~~swift
import CoreMotion
import Foundation

struct MotionReading {
    let elapsedSeconds: TimeInterval
    let linearAccelerationMS2: Double
    let gravityG: CMAcceleration
    let rotationRateRadS: CMRotationRate
    let attitude: CMQuaternion
}

final class MotionStream {
    private let motion = CMMotionManager()
    private let metersPerSecondSquaredPerG = 9.80665

    var onReading: ((MotionReading) -> Void)?
    var onUnavailable: (() -> Void)?

    func start() {
        guard motion.isDeviceMotionAvailable else {
            onUnavailable?()
            return
        }

        let frames = CMMotionManager.availableAttitudeReferenceFrames()
        guard frames.contains(.xArbitraryZVertical) else {
            onUnavailable?()
            return
        }

        motion.deviceMotionUpdateInterval = 1.0 / 30.0

        motion.startDeviceMotionUpdates(
            using: .xArbitraryZVertical,
            to: OperationQueue.main
        ) { [weak self] data, error in
            guard let self, error == nil,
                  let data else { return }

            let a = data.userAcceleration
            let magnitudeG = sqrt(
                a.x * a.x + a.y * a.y + a.z * a.z
            )

            let reading = MotionReading(
                elapsedSeconds: data.timestamp,
                linearAccelerationMS2:
                    magnitudeG * self.metersPerSecondSquaredPerG,
                gravityG: data.gravity,
                rotationRateRadS: data.rotationRate,
                attitude: data.attitude.quaternion
            )
            self.onReading?(reading)
        }
    }

    func stop() {
        motion.stopDeviceMotionUpdates()
    }
}
~~~

**Giới hạn ví dụ:** `deviceMotionUpdateInterval` là **tốc độ mong muốn**, không phải cam kết chính xác 30 mẫu/s. Callback trên `OperationQueue.main` thuận tiện cho demo nhưng phép lọc tốn CPU nên chạy trên queue phù hợp và dispatch state UI về main actor. `data.timestamp` là thời gian tương đối theo thời gian khởi động của thiết bị theo semantics Core Motion, **không phải Unix timestamp**. Code chỉ lấy magnitude; nếu cần nhận biết hướng vector phải giữ đủ `x,y,z` trong canonical frame.

### 8.2. Vì sao chọn .xArbitraryZVertical?

Frame này dựa vào hướng trọng lực và trục X ban đầu **không cam kết bắc từ hay bắc thực**. Nó phù hợp cho nhận biết tư thế **tương đối** khi không yêu cầu la bàn. Nếu muốn heading, cần kiểm tra các reference frames có thể dùng, hiệu chuẩn và các điều kiện quyền/định vị tương ứng. Đừng tự nói một yaw từ frame arbitrary là “hướng Bắc”.

### 8.3. Chọn pull hay push?

`CMMotionManager` có mô hình đọc trực tiếp dữ liệu mới nhất hoặc nhận cập nhật trên queue. Với UI đang foreground, update handler là lựa chọn thường thấy. Nếu app dùng nhiều tính năng cần motion, nên có **một owner/stream policy** để không start nhiều manager hoặc chạy sensor khi chẳng ai quan sát. Khi dừng màn, hủy/stop có kiểm soát; callback đã xếp hàng vẫn cần session/epoch guard nếu chứa dữ liệu của workflow A.

## 9. Tần số lấy mẫu, timestamp và chi phí năng lượng

Sensor stream không phải máy phát số liệu đúng chu kỳ tuyệt đối. Khi yêu cầu `50 Hz`, khoảng lý tưởng giữa hai mẫu là:

\[
\Delta t_\mathrm{ideal}=\frac{1}{50}
=0{,}02\ \text{s}=20\ \text{ms}.
\]

Trong 30 giây, số mẫu lý tưởng khoảng \(50\times30=1500\), nhưng **không được assert luôn bằng đúng 1500**: scheduling, batching, vendor sampling, thermal throttling, background policy và sensor availability đều ảnh hưởng.

| Thông số | Android | iOS | Cần làm gì |
| --- | --- | --- | --- |
| Sample timestamp | `SensorEvent.timestamp` (nanosecond theo monotonic time base) | `CMLogItem.timestamp` (giây tương đối) | Dùng để tính `dt`, không lấy UI callback arrival time |
| Requested delay | `registerListener` delay hoặc sampling period µs | `deviceMotionUpdateInterval` giây | Xem như yêu cầu/giới hạn, không cam kết exact Hz |
| Batch/latency | Sensor batching tùy hardware/API | Queue/OS scheduling | Không coi mỗi callback đến ngay khi sensor đo |
| UI frame rate | Chịu refresh của display | SwiftUI/UIKit rendering | Throttle render, không vẽ lại theo mọi sample |
| Sensor reporting rate | Phụ thuộc vendor, OS, privacy constraints | Tùy Core Motion/device | Test thực, không hardcode kỳ vọng 50Hz |
| Background | Sensor callback có thể bị hạn chế/ngắt | Motion updates theo policy/lifecycle | Không thiết kế “stream luôn chạy” vô điều kiện |

### 9.1. dt cần tính từ timestamp đo

~~~text
Android:
  dtSeconds = (event.timestamp - previousTimestampNs) / 1e9

iOS:
  dtSeconds = currentMotion.timestamp - previousMotion.timestamp

Nếu dt <= 0: reject/reset theo policy.
Nếu dt quá dài: xem là sample gap, reset filter/
  calibration hoặc chuyển WaitingForStableInput.
~~~

Không lấy `System.currentTimeMillis()` hoặc `Date()` mỗi khi callback chạy để tích phân gyro; callback có thể bị trễ/batched. **Timestamps monotonic của hai nền tảng không có cùng gốc**, và không nên đem so tuyệt đối giữa thiết bị hoặc process khác nhau mà không có cơ chế đồng bộ thời gian.

### 9.2. Bài toán Nyquist và aliasing

Nếu chuyển động có thành phần tần số \(f_\max\), về lý thuyết muốn thu phổ đến tần số đó cần \(f_s>2f_\max\), kèm **anti-aliasing** thực tế để tránh thành phần cao tần bị biến thành tín hiệu thấp giả. Nếu rung xe nhiều ở 30 Hz nhưng app chỉ đọc 25 Hz, các dao động nhanh có thể trông như chuyển động chậm. Lọc số **sau khi aliasing xảy ra** không thể phục hồi đầy đủ tín hiệu gốc.

Dùng sensor fusion hoặc low-pass có băng thông phù hợp với cử chỉ thật, giới hạn rate để tiết kiệm pin, thử trên thiết bị. Không nâng sample rate tối đa chỉ để “chính xác hơn” nếu dữ liệu xử lý và UX không cần.

### 9.3. Android high sampling rate

Với Android đời mới, một số motion/position sensors có **giới hạn sampling rate** theo OS/privacy, và khi app thực sự cần tốc độ cao vượt ngưỡng cần kiểm tra điều kiện permission/target API như `HIGH_SAMPLING_RATE_SENSORS`. Không suy rằng mọi app cần hoặc sẽ nhận trên 200 Hz. Đọc sensor properties/SDK và benchmark thiết bị; nếu chỉ cần UI tilt indicator 20–30 Hz có thể đủ sau lọc, không nên xin tốc độ cao.

## 10. Nhiễu và sai số: đo được số không có nghĩa số đúng

Một chuỗi sensor có thể bị ảnh hưởng bởi:

- **Random noise:** mẫu dao động quanh giá trị thật, ngay cả khi thiết bị bất động.
- **Bias/offset:** giá trị lệch có hệ thống, đặc biệt gyro bias gây tích lũy drift.
- **Quantization/resolution:** cảm biến chỉ phân biệt được bước nhỏ hữu hạn.
- **Sampling jitter/missing samples:** khoảng mẫu không đều hoặc trống khi process bị pause.
- **Vibration/impulse:** xe chạy, haptic motor, chạm tay tạo đỉnh ngắn.
- **Magnetic interference:** nam châm, loa, khung sắt, kim loại khiến heading sai.
- **Temperature/calibration drift:** bias thay đổi theo nhiệt độ/thời gian.
- **Reference-frame mismatch:** dữ liệu đúng nhưng được diễn giải sai trục/hướng.
- **Numeric issues:** `NaN`/Infinity, timestamp không tăng, quaternion chưa chuẩn hóa.
- **Context change:** người dùng gắn điện thoại lên giá khác hoặc xoay màn trong khi đang hiệu chuẩn.

Một app đáng tin cần ghi nhận **quality state** thay vì chỉ một Float. Ví dụ `Unavailable`, `Calibrating`, `Stable`, `MotionDetected`, `Unreliable`, `Suspended`. **Lỗi sensor accuracy không nên bị chuyển thành “góc = 0”** rồi làm UI tưởng máy đã cân bằng.

### 10.1. Chất lượng có nhiều chiều

| Tiêu chí | Kiểm tra ví dụ |
| --- | --- |
| Availability | Có `Sensor.TYPE_ROTATION_VECTOR`/`isDeviceMotionAvailable` không? |
| Freshness | Mẫu cuối cách hiện tại bao lâu? |
| Timing | `dt` dương, không có khoảng đứt dài? |
| Plausibility | Mọi thành phần finite; magnitude nằm vùng khả thi theo tác vụ? |
| Calibration | Magnetometer/gyro đã đủ điều kiện tham chiếu? |
| Consistency | Quaternion norm ≈1; dữ liệu không nhảy quá giới hạn vật lý kỳ vọng? |
| Context | Thiết bị vẫn trên giá đỡ, cùng account/màn/session? |
| Permission/OS | Luồng còn được OS cho phép trong trạng thái lifecycle hiện tại? |

Không có “một ngưỡng chuyển động chuẩn” áp dụng mọi thiết bị, tư thế, điều kiện đường xá và người dùng.

## 11. Bộ lọc cơ bản: low-pass, high-pass, median và deadband

### 11.1. Low-pass theo dt thật

Một bộ lọc mượt cho vector gravity ước lượng:

\[
\widehat{\mathbf g}_k =
(1-\alpha_k)\widehat{\mathbf g}_{k-1}
+\alpha_k\,\mathbf a_k,
\qquad
\alpha_k=1-\exp(-\Delta t_k/\tau),
\]

trong đó `τ > 0` là **time constant**; `Δt` tính bằng giây từ sensor timestamp. Dùng công thức phụ thuộc dt giúp hành vi tương đối nhất quán khi tốc độ mẫu thay đổi.

- `τ` **lớn**: mượt hơn, phản ứng chậm hơn, dễ “trễ theo tay”.
- `τ` **nhỏ**: phản ứng nhanh, giữ nhiều nhiễu hơn.
- Một gián đoạn rất dài nên được xử lý **reset/reinitialize** theo policy; không mù quáng nối mẫu trước khi app background với mẫu sau vài giờ.
- Không lọc riêng từng góc Euler tuyến tính qua biên ±180° rồi gọi là đúng. Góc vòng tròn cần circular filtering hoặc quaternion.

### 11.2. High-pass và linear acceleration

Sau khi ước lượng gravity thấp tần, tính:

\[
\widehat{\mathbf a}_{\mathrm{linear},k}
=\mathbf a_k-\widehat{\mathbf g}_k.
\]

Kết quả còn sai số do chuyển động nhanh, góc xoay, bias và điều kiện giả định gravity thay đổi chậm. Khi hệ thống có sensor-fused linear acceleration đáng tin, ưu tiên nó và test so với hướng triển khai thay vì tự viết fusion phức tạp không kiểm chứng.

### 11.3. Median và spike

**Median filter** trên cửa sổ nhỏ (ví dụ 3 hoặc 5 mẫu) có thể giảm một số xung nhiễu đơn lẻ, nhưng không lý tưởng cho mọi tín hiệu/vecto 3D và có độ trễ. Với angle trên vòng tròn hoặc quaternion, không nên median riêng mỗi thành phần rồi coi là rotation hợp lệ. Đối với sự kiện chuyển động nhanh thực sự, median có thể xóa mất cử chỉ mong muốn — cần thử với dữ liệu có nhãn.

### 11.4. Deadband và hysteresis

Nếu chỉ cần UI cân bằng, có thể không cập nhật label khi thay đổi nhỏ hơn `0,5°`; nhưng deadband phải dựa vào **giá trị đã lọc** và loại cảm biến. Với gesture, dùng **hai ngưỡng** để tránh dao động quanh ngưỡng:

~~~text
Motion starts: magnitude(linearAcceleration) >= 1.5 m/s²
Motion ends:   magnitude(linearAcceleration) <= 0.8 m/s²
Confirmation:  remain above/below threshold đủ thời gian
Cooldown:      giới hạn sự kiện lặp liên tục
~~~

Các ngưỡng **1,5/0,8 m/s²** là ví dụ giả định của Delivery, không phải hằng số khoa học dùng cho mọi loại cử chỉ. Một cú lắc có thể gồm nhiều xung đổi hướng; chỉ phát sự kiện “lắc” khi magnitude vượt ngưỡng **chưa đủ** để phân biệt rung xe, bước chân hay cố ý thao tác. Nếu cần an toàn/độ tin cậy cao, phải dùng gesture classifier được huấn luyện/đánh giá với dữ liệu thực và đường thao tác thay thế.

## 12. Kotlin: bộ lọc gravity theo timestamp chống khoảng đứt

Bộ lọc sau dùng accelerometer **m/s²**, `timestampNs` monotonic trong **một stream**, reset khi timestamp không tăng hoặc gap quá 2 giây. Khi reset, mẫu đầu chỉ dùng để **khởi tạo**; không nhận là motion event.

~~~kotlin
import kotlin.math.exp
import kotlin.math.sqrt

data class Vec3(
    val x: Double,
    val y: Double,
    val z: Double
) {
    operator fun minus(other: Vec3) = Vec3(
        x - other.x, y - other.y, z - other.z
    )
    fun magnitude() = sqrt(x * x + y * y + z * z)
    fun isFinite() =
        x.isFinite() && y.isFinite() && z.isFinite()
}

data class MotionEstimate(
    val gravity: Vec3,
    val linearAcceleration: Vec3,
    val reliableForGesture: Boolean
)

class GravityEstimator(
    private val tauSeconds: Double = 0.35,
    private val gapResetNs: Long = 2_000_000_000L
) {
    init {
        require(tauSeconds > 0.0 && tauSeconds.isFinite())
        require(gapResetNs > 0L)
    }

    private var lastTimestampNs: Long? = null
    private var gravity: Vec3? = null

    fun reset() {
        lastTimestampNs = null
        gravity = null
    }

    fun update(
        measured: Vec3,
        timestampNs: Long
    ): MotionEstimate? {
        if (!measured.isFinite()) return null

        val previous = lastTimestampNs
        val oldGravity = gravity

        if (previous == null ||
            oldGravity == null ||
            timestampNs <= previous ||
            timestampNs - previous > gapResetNs
        ) {
            lastTimestampNs = timestampNs
            gravity = measured
            return MotionEstimate(
                gravity = measured,
                linearAcceleration = Vec3(0.0, 0.0, 0.0),
                reliableForGesture = false
            )
        }

        val dt = (timestampNs - previous).toDouble() / 1e9
        val alpha = 1.0 - exp(-dt / tauSeconds)
        val nextGravity = Vec3(
            oldGravity.x + alpha *
                (measured.x - oldGravity.x),
            oldGravity.y + alpha *
                (measured.y - oldGravity.y),
            oldGravity.z + alpha *
                (measured.z - oldGravity.z)
        )

        lastTimestampNs = timestampNs
        gravity = nextGravity
        return MotionEstimate(
            gravity = nextGravity,
            linearAcceleration = measured - nextGravity,
            reliableForGesture = true
        )
    }
}
~~~

### 12.1. Đọc giới hạn của ví dụ

- Không có **magnetometer/gyro fusion**: đây chỉ là low-pass gravity ước lượng từ accelerometer.
- Khi thiết bị thay đổi hướng quá nhanh, gravity thực trong device frame cũng thay đổi nhanh; bộ lọc có thể hiểu nhầm một phần thành linear acceleration.
- Mẫu `NaN`/Infinity bị bỏ; production cần counter/quality state và policy reset nếu nhiều mẫu liên tiếp lỗi.
- Nếu callback từ nhiều thread, bảo vệ state hoặc confinement về một queue; instance không thread-safe mặc định.
- Nếu `timestampNs` đổi time base khi app restart/reboot, cần tạo estimator mới; **không persist lastTimestampNs** thành timestamp so sánh xuyên process.
- Nếu stream có gap 1,99 giây không được reset, alpha gần 1 có thể gây giá trị bất thường; cần điều chỉnh gap threshold theo use case, hoặc phân biệt `gapWarning`/`gapReset`.

### 12.2. Vì sao không đơn giản alpha = 0,9 mãi mãi?

Với alpha cố định theo mỗi sample, khi thiết bị thay sampling rate từ 50 Hz xuống 10 Hz, tốc độ đáp ứng theo **thời gian thực** đổi đáng kể. Công thức theo `dt` và `τ` giúp kiểm soát độ trễ theo thời gian. Cũng cần giới hạn `τ` và giải thích mốc chuyển động nào quan trọng: low-pass 0,35 giây không phù hợp cho cử chỉ cần phản hồi trong 20 ms.

## 13. Gyroscope drift và complementary filter

Gyroscope đo tốc độ góc, có thể tích phân thành góc ngắn hạn:

\[
\widehat{\theta}_{g,k}
=\widehat{\theta}_{k-1}+\omega_k\Delta t_k.
\]

Nhưng nếu gyro có bias `0,5°/s`, sau 60 giây tích lũy **khoảng 30° sai lệch** trong mô hình tích phân đơn giản, nếu không được hiệu chỉnh. Accelerometer/gravity ổn định hơn để tham chiếu pitch/roll dài hạn khi ít gia tốc tịnh tiến, nhưng nhiễu khi di chuyển.

**Complementary filter** một chiều có thể hợp nhất:

\[
\widehat{\theta}_k =
\beta\left(\widehat{\theta}_{k-1}
+\omega_k\Delta t_k\right)
+(1-\beta)\theta_{\mathrm{gravity},k}.
\]

`β` gần 1 giữ đáp ứng gyro nhanh; phần gravity correction nhỏ giảm drift lâu dài. **Công thức một góc này chỉ minh họa**: thực tế phải xử lý trục, góc vòng tròn, orientation 3D/quaternion, calibration và trường hợp acceleration không phản ánh gravity.

### 13.1. Yaw khác pitch/roll

Gravity **không xác định yaw tuyệt đối** quanh phương thẳng đứng. Khi thiếu magnetometer hoặc reference khác, không thể chỉ dùng accelerometer sửa drift yaw. `TYPE_GAME_ROTATION_VECTOR` hoặc `.xArbitraryZVertical` cho phép tư thế tương đối mà không khẳng định hướng bắc; nếu cần bắc từ/bắc thực, thêm nguồn tham chiếu hợp lệ và cảnh báo khi accuracy kém.

### 13.2. Khi nào không nên tự viết fusion?

- Yêu cầu là UI chỉ “nghiêng quá 15° so với tư thế ban đầu”.
- Sensor fusion của hệ điều hành đã cung cấp `rotation vector`/`deviceMotion` đủ chất lượng.
- Đội chưa có test rig và dữ liệu đa thiết bị để hiệu chỉnh bias.
- Vấn đề chính là UX/trục/timeout chứ không phải thuật toán lọc.

**Ưu tiên output tổng hợp đáng tin của OS rồi kiểm tra chất lượng và làm mượt UI**, thay vì xây IMU fusion tùy ý và coi nó là chính xác hơn sensor fusion hệ thống.

## 14. La bàn và từ trường: heading có thể sai ngay cả khi code đúng

Một điện thoại cạnh nam châm, khung xe máy, hộp loa, ốp từ tính hoặc nguồn điện có thể ghi magnetometer sai. Mẫu raw vẫn finite và timestamp vẫn tăng, nhưng heading bị lệch.

### 14.1. Các nguồn bắc và mức độ tin cậy

- **Magnetic north:** hướng bắc từ theo từ trường địa phương; có sai lệch do vật liệu xung quanh và thiên sai từ `declination` theo vị trí.
- **True north:** hướng bắc địa lý; chuyển đổi từ bắc từ cần thông tin mô hình/vị trí/thời gian hoặc hệ thống cung cấp.
- **Arbitrary reference:** mốc hướng do hệ thống đặt khi bắt đầu, không cam kết chỉ bắc.
- **Screen-relative arrow:** biểu diễn vector đã remap theo display, có thể đúng về giao diện nhưng vẫn sai về từ trường.

**Không cộng một hằng số “góc bắc thực” cố định cho mọi quốc gia/thiết bị.** Nếu thiết kế la bàn dùng Core Location heading, hãy kiểm tra `headingAccuracy`, `trueHeading`/`magneticHeading`, quyền và điều kiện khả dụng theo API. Nếu heading không đáng tin, hiển thị cảnh báo/khuyến nghị hiệu chuẩn theo OS; không vẽ mũi tên như thể kết quả chính xác đến 1°.

### 14.2. Circular mean và biên ±180°

Trung bình số học của góc `179°` và `-179°` bằng **0°**, trong khi hai hướng thật gần **180°**. Với các góc cùng hệ quy chiếu và độ tin cậy tương tự, dùng trung bình vòng tròn:

\[
\overline{\theta}=
\operatorname{atan2}
\left(\frac1n\sum_{i=1}^n\sin\theta_i,\
      \frac1n\sum_{i=1}^n\cos\theta_i\right).
\]

**Góc trong `sin/cos` phải dùng radian.** Nếu tổng sin/cos gần 0, các hướng phân tán mạnh khiến hướng trung bình không xác định rõ; trả `Unreliable` chứ không mặc định 0°. Với quaternion attitude, tránh trung bình Euler độc lập; dùng phép nội suy/quaternion-based filter thích hợp.

### 14.3. Accuracy là dữ liệu nghiệp vụ của la bàn

Magnetometer accuracy có thể đổi khi thiết bị ở gần nguồn nhiễu. Android `onAccuracyChanged` có thể báo độ chính xác một số sensor, iOS heading có `headingAccuracy`. Nhưng **không phải mọi sensor callback đều có một accuracy đáng tin hoặc cùng thang đo**; cần kiểm tra API, và logic app phải xử lý unavailable/negative accuracy/error state. Đừng lưu một “giá trị heading cuối” mãi mãi rồi hiển thị như mới.

## 15. Từ giá trị liên tục đến sự kiện: hysteresis, dwell time và cooldown

Một cử chỉ phải dựa vào **một chuỗi mẫu đạt điều kiện**, không chỉ một phép so sánh `value > threshold`. Nếu ngưỡng là 1,5 m/s² và tín hiệu dao động `1,49 → 1,51 → 1,48 → 1,52`, logic một ngưỡng có thể kích hoạt nhiều lần dù thiết bị gần như không thay đổi.

### 15.1. State machine có thời gian giữ ngưỡng

~~~mermaid
stateDiagram-v2
    [*] --> Resting
    Resting --> Candidate: linear acceleration >= enter
    Candidate --> Resting: drops below enter too early
    Candidate --> Active: above enter for dwell time
    Active --> Releasing: acceleration <= exit
    Releasing --> Active: rises above exit too early
    Releasing --> Resting: below exit for release time
    Resting --> Candidate: cooldown elapsed and new rise
    Active --> Invalid: no sample / bad timestamp
    Invalid --> Resting: reset/calibrate
~~~

Ví dụ dùng **độ lớn của gia tốc tịnh tiến**, không phải accelerometer thô có gravity:

| Tham số | Giá trị minh họa | Ý nghĩa |
| --- | ---: | --- |
| `enterThreshold` | **1,5 m/s²** | Bắt đầu xem là ứng viên chuyển động |
| `exitThreshold` | **0,8 m/s²** | Cần giảm về mức này để thoát trạng thái |
| `enterDwell` | **200 ms** | Phải giữ trên ngưỡng đủ 200 ms mới phát event |
| `releaseDwell` | **250 ms** | Phải giữ dưới ngưỡng đủ 250 ms |
| `cooldown` | **1.000 ms** | Không phát event thứ hai quá sớm |
| `sampleGapReset` | **1.000 ms** | Reset trạng thái đang chờ khi stream mất liên tục |

Các con số chỉ để **viết test deterministic**, không phải ngưỡng phát hiện lắc chuẩn cho mọi người dùng và thiết bị.

### 15.2. Kotlin: motion gate chỉ nhận dữ liệu đã chuẩn hóa

~~~kotlin
class MotionGate(
    private val enter: Double = 1.5,
    private val exit: Double = 0.8,
    private val enterDwellNs: Long = 200_000_000L,
    private val releaseDwellNs: Long = 250_000_000L,
    private val cooldownNs: Long = 1_000_000_000L,
    private val gapResetNs: Long = 1_000_000_000L
) {
    init {
        require(enter > exit && exit >= 0.0)
        require(enterDwellNs > 0L && releaseDwellNs > 0L)
        require(cooldownNs >= 0L && gapResetNs > 0L)
    }

    private var active = false
    private var aboveSince: Long? = null
    private var belowSince: Long? = null
    private var lastSample: Long? = null
    private var lastTriggered: Long? = null

    fun reset() {
        active = false
        aboveSince = null
        belowSince = null
        lastSample = null
        lastTriggered = null
    }

    // Trả true chỉ tại thời điểm phát event.
    fun accept(
        linearMagnitudeMS2: Double,
        timestampNs: Long
    ): Boolean {
        if (!linearMagnitudeMS2.isFinite() ||
            linearMagnitudeMS2 < 0.0
        ) {
            reset()
            return false
        }

        val previous = lastSample
        if (previous != null &&
            (timestampNs <= previous ||
                timestampNs - previous > gapResetNs)
        ) {
            reset()
        }
        lastSample = timestampNs

        if (!active) {
            if (linearMagnitudeMS2 < enter) {
                aboveSince = null
                return false
            }
            if (aboveSince == null) aboveSince = timestampNs

            val reachedDwell =
                timestampNs - aboveSince!! >= enterDwellNs
            val outOfCooldown =
                lastTriggered == null ||
                    timestampNs - lastTriggered!! >= cooldownNs

            if (reachedDwell && outOfCooldown) {
                active = true
                lastTriggered = timestampNs
                belowSince = null
                return true
            }
            return false
        }

        if (linearMagnitudeMS2 <= exit) {
            if (belowSince == null) belowSince = timestampNs
            if (timestampNs - belowSince!! >= releaseDwellNs) {
                active = false
                aboveSince = null
                belowSince = null
            }
        } else {
            belowSince = null
        }
        return false
    }
}
~~~

**Hạn chế:** đây là bộ phát hiện “chuyển động duy trì” chứ không phải thuật toán phân biệt một **cử chỉ lắc có chủ đích** với đi bộ/rung xe. Đầu vào phải là magnitude **linear acceleration m/s²**, đã kiểm soát timestamp và chất lượng. Trên Android có thể dùng `TYPE_LINEAR_ACCELERATION` khi khả dụng hoặc đầu ra `GravityEstimator`; trên iOS chuyển magnitude `userAcceleration` từ g sang m/s². Nếu đầu vào không đáng tin, **không chạy gate** và chuyển sang `Unreliable`. Không dùng gate để thay nút thao tác hay ra quyết định an toàn.

### 15.3. Sai số của mẫu gần ngưỡng

Một mẫu xung `3,0 m/s²` trong 20 ms **không tạo event** nếu yêu cầu 200 ms duy trì. Ngược lại, rung xe 1,7 m/s² liên tục 300 ms **có thể tạo event**, dù người dùng không có ý định lắc. Muốn nhận diện cử chỉ phức tạp phải bổ sung **mẫu hướng, dạng sóng, khoảng dừng, điều kiện foreground và test trên các tình huống đối chứng**, không chỉ tăng giảm một threshold.

## 16. Lọc/đánh giá orientation tương đối thay vì chỉ nhìn yaw/pitch/roll

Tính năng “đặt điện thoại đúng tư thế để chụp” thường nên hiệu chuẩn **tư thế tham chiếu tại thời điểm user nhấn Căn chỉnh**. Mỗi lần đọc attitude, tính khoảng lệch đến tư thế tham chiếu trong **cùng một frame**, và chỉ báo “Đã ổn định” nếu lệch dưới ngưỡng qua một khoảng thời gian.

### 16.1. Quaternion distance dạng hàm thuần Kotlin

~~~kotlin
import kotlin.math.abs
import kotlin.math.acos
import kotlin.math.sqrt

data class Quaternion(
    val w: Double,
    val x: Double,
    val y: Double,
    val z: Double
) {
    fun normalizedOrNull(): Quaternion? {
        val length = sqrt(w * w + x * x + y * y + z * z)
        if (!length.isFinite() || length <= 1e-12) return null
        return Quaternion(
            w / length, x / length, y / length, z / length
        )
    }
}

fun angularDistanceRadians(
    first: Quaternion,
    second: Quaternion
): Double? {
    val a = first.normalizedOrNull() ?: return null
    val b = second.normalizedOrNull() ?: return null
    val dot = a.w * b.w + a.x * b.x +
        a.y * b.y + a.z * b.z
    return 2.0 * acos(abs(dot).coerceIn(0.0, 1.0))
}
~~~

Ví dụ dùng data model theo thứ tự **`w,x,y,z`** trong ứng dụng; khi nhận Android rotation vector hoặc iOS `CMQuaternion`, adapter phải ánh xạ đúng thứ tự (trong `CMQuaternion` các field được truy cập bằng tên), normalize và chọn cùng reference frame. Tránh nối trực tiếp quaternion Android vào model iOS bằng `floatArray[index]` mà không đọc convention.

### 16.2. Độ nghiêng so với gravity

Nếu mục tiêu chỉ là **nghiêng** so với một tư thế ban đầu mà không quan tâm xoay quanh trục thẳng đứng, có thể so vector gravity đã normalize bằng dot product:

\[
\theta_g=\arccos\left(
\operatorname{clamp}(
\widehat{\mathbf g}_\mathrm{ref}\cdot
\widehat{\mathbf g}_\mathrm{now}, -1,1)\right).
\]

Khi ngắn hạn máy quay quanh chính trục gravity (yaw), `θ_g` gần 0 dù quaternion distance khác 0. Nếu sản phẩm yêu cầu camera không bị xoay khung theo một hướng cụ thể, **gravity-only không đủ** để kiểm soát yaw hoặc orientation trong mặt phẳng.

### 16.3. Hold time giúp UI không nhấp nháy

Quy tắc giả định:

- Calibration: user giữ điện thoại đúng tư thế và nhấn **“Đặt làm tham chiếu”**.
- “Đã cân bằng” chỉ khi góc lệch ≤ **10° liên tục 500 ms** và sensor quality tốt.
- Nếu lệch ≥ **15°**, chuyển về “Cần căn chỉnh”; khoảng 10°–15° giữ trạng thái trước để có hysteresis.
- Nếu mất mẫu quá 1 giây hoặc xoay reference frame, reset trạng thái, không giữ “Đã cân bằng” vô hạn.
- Cho phép user **chụp thủ công**; trạng thái sensor chỉ hỗ trợ căn chỉnh, không khóa quyền sử dụng camera nếu sensor thiếu.

**Phép đo này là đặc tả UX minh họa**, không bảo đảm ảnh chứng từ “đúng kỹ thuật” trên mọi camera hoặc thiết bị gắn giá.

## 17. iOS: chuẩn hóa đơn vị và timestamp trong adapter Core Motion

Thay vì truyền thẳng `CMDeviceMotion` tới View, adapter có thể chuyển thành model độc lập nền tảng, chỉ chứa đại lượng sản phẩm cần:

~~~swift
import CoreMotion
import Foundation

struct LinearMotionSample: Equatable {
    let timestampSeconds: TimeInterval
    let linearMagnitudeMS2: Double
    let gravityMagnitudeMS2: Double
}

func normalizedMotionSample(
    _ input: CMDeviceMotion
) -> LinearMotionSample? {
    let g0 = 9.80665
    let a = input.userAcceleration
    let g = input.gravity

    let linear = sqrt(a.x*a.x + a.y*a.y + a.z*a.z) * g0
    let gravity = sqrt(g.x*g.x + g.y*g.y + g.z*g.z) * g0
    let time = input.timestamp

    guard linear.isFinite,
          gravity.isFinite,
          time.isFinite else { return nil }

    return LinearMotionSample(
        timestampSeconds: time,
        linearMagnitudeMS2: linear,
        gravityMagnitudeMS2: gravity
    )
}
~~~

**Tại sao cần cả linear và gravity?** `linearMagnitudeMS2` có thể dùng cho motion gate; `gravityMagnitudeMS2` và độ tin cậy tương ứng giúp phát hiện bất thường/kiểm tra thiết bị ở trạng thái đứng yên, không phải một phép xác minh calibration tuyệt đối. Trong những chuyển động nhanh, gravity estimate có thể không ổn định. Đừng dùng `gravityMagnitudeMS2` rồi cộng lần nữa vào `userAcceleration`: giá trị Core Motion đã phân tách theo semantics SDK.

### 17.1. Lifecycle của dữ liệu không nằm trong SwiftUI View

Một `ObservableObject` hay `@Observable` có thể lắng nghe adapter, nhưng **đường đọc cảm biến và trạng thái tài khoản** nên do một owner quản lý. Với một View dùng sensor khi foreground, khởi tạo khi View/màn active và `stop()` khi rời màn. Callback cũ sau khi stop vẫn phải bị guard bằng **generation/session** ở state owner. Nếu app mở nhiều scene, phải có policy mỗi scene dùng cùng sensor stream ra sao; tránh mỗi scene tự bật một manager với sample rate cao.

### 17.2. Không persist monotonic timestamp thành UTC

`CMLogItem.timestamp` là thời gian tương đối; không hiển thị nó như ngày giờ `Date(timeIntervalSince1970: sample.timestamp)`. Nếu cần telemetry “đã hiệu chuẩn lúc …” trong DB, ghi **wall-clock event time** riêng, với awareness đồng hồ có thể đổi và không dùng thay `dt` tích phân.

## 18. Android: chuyển SensorManager callback thành stream có cleanup

Nếu UI dùng Compose, có thể xây một **Flow** chứa các mẫu đã copy khỏi `SensorEvent`. `callbackFlow` giúp ràng buộc đăng ký/unregister với thời gian collector còn tồn tại.

~~~kotlin
import android.hardware.Sensor
import android.hardware.SensorEvent
import android.hardware.SensorEventListener
import android.hardware.SensorManager
import kotlinx.coroutines.channels.Channel
import kotlinx.coroutines.channels.awaitClose
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.buffer
import kotlinx.coroutines.flow.callbackFlow

data class AccelerationFrame(
    val timestampNs: Long,
    val axMS2: Float,
    val ayMS2: Float,
    val azMS2: Float
)

fun accelerometerFlow(
    manager: SensorManager
): Flow<AccelerationFrame> = callbackFlow {
    val sensor = manager.getDefaultSensor(
        Sensor.TYPE_ACCELEROMETER
    )
    if (sensor == null) {
        close(IllegalStateException("Không có accelerometer"))
        return@callbackFlow
    }

    val listener = object : SensorEventListener {
        override fun onSensorChanged(event: SensorEvent) {
            if (event.sensor.type != Sensor.TYPE_ACCELEROMETER) {
                return
            }
            val v = event.values
            // Copy ba số *trong callback*, không giữ event.values.
            trySend(
                AccelerationFrame(
                    timestampNs = event.timestamp,
                    axMS2 = v[0],
                    ayMS2 = v[1],
                    azMS2 = v[2]
                )
            )
        }

        override fun onAccuracyChanged(
            sensor: Sensor?,
            accuracy: Int
        ) = Unit
    }

    val ok = manager.registerListener(
        listener,
        sensor,
        SensorManager.SENSOR_DELAY_UI
    )
    if (!ok) {
        close(IllegalStateException("Không đăng ký được sensor"))
        return@callbackFlow
    }

    awaitClose {
        manager.unregisterListener(listener)
    }
}.buffer(Channel.CONFLATED)
~~~

### 18.1. Vì sao `Channel.CONFLATED` vừa hữu ích vừa nguy hiểm?

Với **UI indicator** chỉ cần mẫu mới nhất, conflation giảm lag khi consumer chậm. Nhưng nó **bỏ mẫu ở giữa**: nếu thuật toán yêu cầu đếm đủ số lần bước, nhận dạng xung ngắn hoặc tích phân chính xác từng chu kỳ, conflation có thể làm sai kết quả. Hãy:

- Xử lý lọc và motion event trên một pipeline có throughput phù hợp **trước** khi giảm tần suất cập nhật UI.
- Phân biệt dòng **sensor processing** (cần dữ liệu đầy đủ/quality) và dòng **view rendering** (có thể sample/conflate).
- Không gửi từng frame vào DB/analytics theo mặc định; đó là dữ liệu tương đối nhạy, tốn pin và dung lượng.
- Khi consumer không theo kịp producer, cần metric dropped frames/quality state hoặc giảm sensor sampling rate, không tự coi mất mẫu là “thiết bị đứng yên”.

### 18.2. Kết hợp Flow với lifecycle

Activity/Fragment có thể thu qua `repeatOnLifecycle(Lifecycle.State.STARTED)` với coroutine scope phù hợp: khi lifecycle xuống dưới STARTED, collector dừng và `awaitClose` unregister sensor. Nếu tính năng chỉ cần khi màn thật sự có tương tác, RESUMED có thể phù hợp hơn. Với nhiều collector, nên thiết kế shared stream/ref-count để không đăng ký trùng sensor hoặc tăng tốc độ đọc ngoài ý muốn.

**Không start sensor trong mỗi Compose recomposition**. Gọi từ repository/presenter đã được quản lý bởi DI/lifecycle; UI chỉ quan sát một flow/state rõ nguồn.

## 19. Lifecycle: dừng đúng lúc để tiết kiệm pin và tránh callback sai màn

Sensor có thể tạo hàng chục/hàng trăm callback mỗi giây. Một màn không còn hiển thị nhưng vẫn tính quaternions, vẽ animation hoặc ghi log tất cả mẫu sẽ gây hao pin/nóng máy và rủi ro privacy.

| Tình huống | Android | iOS | Chính sách gợi ý |
| --- | --- | --- | --- |
| Màn cảm biến foreground | `registerListener` hoặc Flow khi active | `startDeviceMotionUpdates` khi active | Đọc sample rate vừa đủ |
| Mở dialog che màn | Tùy UX, có thể giảm/dừng | Tùy scene/màn | Không cần vẽ liên tục phía sau |
| Navigate sang màn khác | Unregister/cancel collector | `stopDeviceMotionUpdates` | Không callback vào UI cũ |
| App vào nền | Sensor delivery có giới hạn theo OS | Raw Core Motion thường gắn foreground/use case | Dừng nếu không có nhu cầu được OS hỗ trợ |
| Process death | RAM listener mất | CMMotionManager/Task mất | Không giả sensor stream tự restore |
| Cold start | Kiểm tra lại sensor availability/config | Tạo manager/queue mới | Hiệu chuẩn lại nếu context đổi |
| Multiwindow/multiscene | Window lifecycle và display riêng | Scene phase riêng | Owner và policy rõ |
| Device thermal/battery saver | Rate/latency có thể thay | OS scheduler có thể điều tiết | Thích ứng, không đòi nhịp chính xác |

### 19.1. “Background sampling” phải có use case và API được phép

Android có hạn chế với continuous sensors khi app background, đặc biệt trên các đời OS hiện đại. iOS cũng không cho raw accelerometer/gyroscope streaming vô điều kiện khi app bị đình chỉ. Nếu nghiệp vụ thật cần theo dõi hoạt động nền, hãy đánh giá **motion/activity APIs chuyên biệt**, location/foreground service/background modes và permission/entitlement tương ứng, thay vì giữ Activity/manager sống giả.

Không có một “quyền background sensor” chung có thể bật cho mọi app. Trong nhiều tình huống, giải pháp đúng là **không cần đọc liên tục khi nền**; sau khi user trở lại, thực hiện calibration/quality check và tiếp tục.

### 19.2. App restart cần reset những gì?

- State filter chứa `lastSensorTimestamp` từ process trước.
- Sensor fusion/gesture candidate đang đợi đủ 200 ms.
- Screen-orientation/display rotation mapping nếu màn/cửa sổ đổi.
- Quaternion reference nếu “căn chỉnh” chỉ có ý nghĩa trong phiên hiện tại.
- Quality flags và cooldown, trừ khi sản phẩm có yêu cầu persist state đã kiểm chứng.
- Account/tenant context để callback mới không gắn vào workflow cũ.

**Không ghi raw sensor frames vào SavedStateHandle/SceneStorage** chỉ để khôi phục một animation UI. Nếu cần lưu kết quả nghiệp vụ (ví dụ một đo đạc có sự đồng ý), chỉ persist dữ liệu đã kiểm tra và metadata/chính sách cần thiết, không coi data thô vô hạn là dữ liệu ứng dụng mặc định.

## 20. Permission, privacy và nguồn dữ liệu chuyển động

### 20.1. Không nhầm cảm biến cơ bản với Motion & Fitness permission

- **Android:** đọc accelerometer/gyroscope cơ bản qua `SensorManager` thường **không yêu cầu runtime permission kiểu Camera/Location**. Một số API như nhận diện hoạt động/đếm bước trên Android phiên bản phù hợp có thể cần `ACTIVITY_RECOGNITION`; lấy dữ liệu sensor tần số rất cao có điều kiện `HIGH_SAMPLING_RATE_SENSORS` theo platform/target API. Không xin `BODY_SENSORS` chỉ vì đọc góc nghiêng thông thường.
- **iOS:** `Core Motion` có nhiều API với chính sách privacy khác nhau. Các tính năng Motion & Fitness/pedometer/activity có thể cần `NSMotionUsageDescription` và quyền theo API/OS; không giả định mọi `CMDeviceMotion` stream đều hiện cùng một permission prompt. Nếu dùng Core Location heading hoặc location-dependent reference, kiểm tra authorization/usage description riêng.
- **Cả hai:** app có thể mất sensor updates do OS, thiếu phần cứng hoặc bị giới hạn. Dữ liệu nhận được không cho phép suy luận quyền ghi vào dữ liệu tài khoản khác.

**Tránh cả hai cực đoan:** “mọi sensor đều cần Camera permission” là sai, nhưng “sensor không có dialog nên muốn ghi/thu thập gì cũng được” cũng sai. Sensor data có thể tiết lộ hoạt động và thói quen dùng thiết bị; cần minimization và privacy disclosure phù hợp.

### 20.2. Chọn sample rate tối thiểu

Đối với chỉ báo nghiêng khi chụp, 20–30 Hz đã lọc có thể đủ. Nếu có tính năng theo dõi workout chuyên biệt, yêu cầu kỹ thuật khác; không lấy benchmark 200 Hz của IMU rồi áp vào màn UI. Đo pin/CPU và sự khác biệt OEM, tránh polling khi không active.

### 20.3. Retention và telemetry

Không mặc định lưu tất cả `x,y,z` theo từng 20 ms: chỉ 50 Hz × 60 giây đã là **3.000 mẫu**, và mỗi mẫu có thể tạo nhiều trường/log/metadata. Khi cần điều tra chất lượng, ưu tiên metric tổng hợp/ẩn danh phù hợp như tỷ lệ gap, số lần calibration fail và độ trễ UI. Nếu cần raw traces cho test, dùng **fixture giả hoặc có sự đồng ý, giới hạn thời gian lưu và loại PII**.

Sensor data không phải cơ sở xác định account hoặc xác thực user. Nếu A/B cùng dùng thiết bị, stream do app quan sát cần scope tới đúng workflow và không gửi dữ liệu nền của A khi B active mà không có policy rõ ràng.

## 21. UI và accessibility: motion là hỗ trợ, không phải đường duy nhất

Một điều khiển “lắc điện thoại để mở báo lỗi” có thể khó dùng cho người hạn chế vận động, người gắn điện thoại cố định hoặc thiết bị không có sensor tương ứng. Các nguyên tắc thiết kế:

1. Luôn có **nút thao tác tương đương**: “Báo sự cố”, “Chụp chứng từ”.
2. Cho phép **tắt cử chỉ** hoặc đặt ngưỡng/tùy chọn phù hợp nếu sản phẩm cho phép.
3. Nếu OS bật **Reduce Motion**, tránh animation kéo dài/đồ thị rung liên tục; dùng text/icon ổn định.
4. Dùng **hysteresis/debounce** để UI không đổi nhãn nhiều lần mỗi giây.
5. TalkBack/VoiceOver phải thông báo có kiểm soát: không đọc “13°,14°,13°,14°” 50 lần/giây.
6. Màu chỉ là hỗ trợ; có nhãn “Chưa đủ ổn định”, “Đã căn chỉnh”, “Không có cảm biến”, “Đang hiệu chuẩn”.
7. Khi screen rotation lock được bật, layout không cố chống lại lựa chọn user.
8. Nếu dữ liệu sensor sai hoặc stale, **ẩn chỉ báo độ chính xác** và cung cấp manual mode, không ngụy tạo “0°”.
9. Kiểm thử với Dynamic Type, màn hình nhỏ, landscape, tablet/foldable và đa cửa sổ.
10. Không ép tính năng cảm biến thành điều kiện duy nhất để hoàn thành một công việc thiết yếu, trừ khi có yêu cầu nghiệp vụ kiểm chứng được.

### 21.1. Giao diện thể hiện chất lượng, không chỉ giá trị

~~~text
Căn chỉnh máy
  Góc lệch so với tư thế mẫu: 12°
  Trạng thái: Đang ổn định (cần giữ thêm 0,3 s)
  [Chụp ảnh thủ công]

Sensor unavailable:
  Thiết bị không hỗ trợ đo tư thế.
  Bạn vẫn có thể chụp bằng nút bên dưới.
  [Chụp ảnh]

Sensor stale:
  Không nhận được dữ liệu chuyển động mới.
  Hãy đặt lại điện thoại và thử căn chỉnh.
  [Thử lại] [Chụp thủ công]
~~~

Một UX tốt sẽ không chặn nút nếu chỉ có lỗi telemetry/sensor không ảnh hưởng quyền chụp ảnh. Nếu sản phẩm thật có yêu cầu an toàn bắt buộc, phải có quy trình xử lý được đánh giá riêng, không dùng ngưỡng minh họa của bài.

## 22. Tách lớp hệ thống: sensor adapter, processing, policy và UI

~~~mermaid
flowchart LR
    HW["IMU + OS sensors"] --> AD["Android SensorManager / iOS Core Motion"]
    AD --> NORM["Unit & coordinate normalization"]
    NORM --> QUAL["Timestamp + quality + gap checks"]
    QUAL --> FUSION["OS fusion / low pass / complementary"]
    FUSION --> DEC["Tilt / gesture policy + hysteresis"]
    DEC --> STATE["ViewModel / Observable UI state"]
    STATE --> UI["Compose / SwiftUI"]
    SESSION["Lifecycle + account/tenant scope"] --> AD
    SESSION --> DEC
    MANUAL["Manual action"] --> UI
~~~

### 22.1. Hợp đồng chuẩn hóa của domain

~~~text
OrientationSample {
  timestampMonotonic: seconds    // Trong một stream/time base
  referenceFrameId: string       // Tương ứng API/reference
  orientationQuaternion: w,x,y,z // Normalize; cùng convention
  gravityMS2: x,y,z?             // Nếu có, cùng device frame
  linearAccelerationMS2: x,y,z?  // Nếu có
  angularVelocityRadS: x,y,z?    // Nếu có
  quality: Stable | Calibrating | Unreliable | Unavailable
  source: AndroidRotationVector | IOSDeviceMotion | ...
  samplingSessionId: opaque
}
~~~

Hợp đồng trên là **model logic**, không khẳng định mọi platform đều trả tất cả field. Chỉ populate field có thật, gắn reference frame, không tự zero-fill để che thiếu sensor. Không đưa API object `SensorEvent` hoặc `CMDeviceMotion` sống lâu vào shared business state.

### 22.2. Nếu dùng Kotlin Multiplatform, Flutter hoặc React Native

Có thể chia sẻ:
- Hàm filter theo timestamp, quaternion distance, circular mean.
- State machine motion gate, cooldown, calibration policy.
- Unit conversion, quality flags và test vectors.

Phải kiểm thử native adapters riêng:
- Android sensor axes/display rotation và `SensorEvent.timestamp` nanosecond.
- iOS Core Motion frame/unit g và `CMLogItem.timestamp` giây.
- Lifecycle, background restrictions, permission/Info.plist/manifest và sensor availability.
- Plugin phát event trên UI thread hay background, xử lý subscription khi component bị dispose.
- Sampling request thật và dropped frames trên hardware.

**Một plugin đa nền tảng không làm hai bộ cảm biến có cùng trục, tần số hay sai số.** Đừng chỉ test trên simulator rồi khẳng định dữ liệu orientation chính xác cho toàn bộ thiết bị phát hành.

## 23. Thiết kế fault injection: những sai số cần chủ động tạo ra

Một bài test có thể dùng **fake sensor source** cung cấp danh sách mẫu `(timestamp, x, y, z)` với thời gian ảo, thay vì cần cầm điện thoại lắc đúng nhịp mỗi lần CI chạy. Tối thiểu tạo:

| Dạng dữ liệu | Input giả | Kỳ vọng |
| --- | --- | --- |
| Stationary | `(0, 0, 9,81)` m/s² dao động ±0,02 | Linear acceleration nhỏ, không gesture |
| Một spike | `(2,0,0)` linear trong 20 ms | Không event nếu dwell 200 ms |
| Sustained motion | >1,5 m/s² ít nhất 200 ms | Một candidate/event theo policy |
| Hysteresis | Dao động 1,45–1,55 | Không phát nhiều event nếu chưa thỏa dwell |
| Long gap | `dt=2,5 s` | Reset filter, không dùng state cũ |
| Duplicate timestamp | `dt=0` | Reject/reset, không chia cho 0 |
| Out-of-order timestamp | `dt<0` | Reset/reject theo policy |
| NaN/Infinity | Vector có component không finite | Không render “0°” giả |
| Gyro bias | +0,5°/s trong 60 s | Thấy drift tích phân gần 30° |
| Angle wrap | 179°, -179° | Circular mean gần ±180°, không gần 0° |
| Quaternion sign flip | `q` và `-q` | Khoảng lệch ≈0 |
| Sudden reference change | User đổi giá đỡ/khung quy chiếu | Cần hiệu chuẩn lại |
| Magnet interference | Heading lệch mạnh, accuracy kém | Unreliable, không hiện hướng chắc chắn |
| Lifecycle stop | Màn đóng khi callback queued | Không cập nhật UI cũ |
| Account switch | A → B giữa stream | B không nhận state nghiệp vụ A |

### 23.1. Không cần log raw traces thật để thử mọi lỗi

Dùng fixture tổng hợp và fake source cho các bất biến toán học. Với sai số phần cứng, cần bổ sung **đo trên thiết bị thật**: quay 90° theo giá, lắc có kiểm soát, đặt gần kim loại rồi tránh xa, xoay màn với rotation lock, kiểm tra tần số thực. Khi thu traces thật, chỉ dùng dữ liệu được phép và có giới hạn retention.

### 23.2. Test timing bằng virtual clock

Nếu motion gate yêu cầu 200 ms dwell, test cung cấp timestamp:
- `t=0`: magnitude 1,7 → candidate, chưa event.
- `t=100 ms`: magnitude 1,8 → chưa event.
- `t=199 ms`: magnitude 1,6 → chưa event.
- `t=200 ms`: magnitude 1,7 → event lần đầu.
- `t=300 ms` và `t=550 ms`: magnitude 0,7 → release thành Resting.
- `t=800 ms`: magnitude 1,7 → candidate thứ hai.
- `t=1.000 ms`: dù đủ dwell, chưa đủ cooldown từ lần đầu ở 200 ms.
- `t=1.200 ms`: nếu vẫn >1,5, đủ cooldown 1.000 ms → event tiếp.

Các con số này khớp với ví dụ `MotionGate` mục 15. Không cần `Thread.sleep(1000)` hoặc `Task.sleep` ngoài đời thật để kiểm tra state machine thuần.

## 24. JUnit: kiểm thử GravityEstimator với timestamp và nhiễu

Các bài test sau không cần emulator, quyền cảm biến hoặc Android SDK objects ngoài code thuần `Vec3`/`GravityEstimator`.

~~~kotlin
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

class GravityEstimatorTest {
    @Test
    fun stillDeviceProducesNearZeroLinearAcceleration() {
        val filter = GravityEstimator(tauSeconds = 0.35)
        val gravity = Vec3(0.0, 0.0, 9.80665)

        val first = filter.update(gravity, 0L)
        assertNotNull(first)
        assertFalse(first!!.reliableForGesture)

        val next = filter.update(gravity, 20_000_000L)
        assertNotNull(next)
        assertTrue(next!!.reliableForGesture)
        assertEquals(
            0.0,
            next.linearAcceleration.magnitude(),
            1e-9
        )
    }

    @Test
    fun longGapResetsReliableFlag() {
        val filter = GravityEstimator()
        filter.update(Vec3(0.0, 0.0, 9.81), 0L)
        filter.update(Vec3(0.0, 0.0, 9.81), 20_000_000L)

        val afterGap = filter.update(
            Vec3(0.0, 0.0, 9.81),
            2_600_000_000L
        )
        assertFalse(afterGap!!.reliableForGesture)
    }

    @Test
    fun invalidAndOutOfOrderSamplesDoNotBecomeMotion() {
        val filter = GravityEstimator()
        assertNull(
            filter.update(
                Vec3(Double.NaN, 0.0, 0.0), 0L
            )
        )
        val first = filter.update(
            Vec3(0.0, 0.0, 9.81), 10L
        )
        assertFalse(first!!.reliableForGesture)
        val old = filter.update(
            Vec3(0.0, 0.0, 9.81), 9L
        )
        assertFalse(old!!.reliableForGesture)
    }
}
~~~

**Đây là unit test filter**, không chứng minh output Android gyroscope/gravity đúng trên phần cứng. Nó kiểm tra cách code phản ứng với timestamp và input được mô tả. Trong production, một mẫu NaN liên tiếp nhiều lần cần policy quality/reset bổ sung.

## 25. JUnit: kiểm thử motion gate, quaternion và wrap angle

### 25.1. MotionGate chỉ phát event khi đủ dwell/cooldown

~~~kotlin
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class MotionGateTest {
    private val ms = 1_000_000L

    @Test
    fun requiresDwellAndCooldownWithHysteresis() {
        val gate = MotionGate()

        assertFalse(gate.accept(1.7, 0 * ms))
        assertFalse(gate.accept(1.8, 100 * ms))
        assertFalse(gate.accept(1.6, 199 * ms))
        assertTrue(gate.accept(1.7, 200 * ms))

        assertFalse(gate.accept(2.0, 250 * ms))
        assertFalse(gate.accept(0.7, 300 * ms))
        assertFalse(gate.accept(0.7, 550 * ms))

        assertFalse(gate.accept(1.7, 800 * ms))
        assertFalse(gate.accept(1.7, 1000 * ms))
        assertTrue(gate.accept(1.7, 1200 * ms))
    }

    @Test
    fun oneShortSpikeDoesNotTrigger() {
        val gate = MotionGate()
        assertFalse(gate.accept(3.0, 0L))
        assertFalse(gate.accept(0.2, 20 * ms))
        assertFalse(gate.accept(0.2, 500 * ms))
    }
}
~~~

### 25.2. Quaternion `q` và `-q` phải cùng orientation

~~~kotlin
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test

class AttitudeMathTest {
    @Test
    fun oppositeQuaternionSignIsSameRotation() {
        val q = Quaternion(0.5, 0.5, 0.5, 0.5)
        val minusQ = Quaternion(-0.5, -0.5, -0.5, -0.5)
        assertEquals(
            0.0,
            angularDistanceRadians(q, minusQ)!!,
            1e-9
        )
    }

    @Test
    fun invalidQuaternionIsNotZeroDegreeTilt() {
        assertNull(
            angularDistanceRadians(
                Quaternion(0.0, 0.0, 0.0, 0.0),
                Quaternion(1.0, 0.0, 0.0, 0.0)
            )
        )
    }
}
~~~

### 25.3. Ví dụ góc 179° và -179°

Tạo một hàm `circularMean` bằng `atan2(sumSin, sumCos)` theo mục 14; test:

- Input 179° và -179° → trị tuyệt đối của góc trung bình gần **180°**, không gần 0°.
- Input 90° và -90° → tổng vector gần 0; kết quả nên được đánh dấu **không xác định**, không tự chọn 0°.
- Input không finite → trả Unreliable.
- Góc đầu vào từ API radian, UI degree; test ngược chiều conversion và wrap boundaries.

Không chỉ chạy test happy path. Những lỗi góc qua ±180° thường chỉ xuất hiện ở vài tư thế, rất dễ bị bỏ sót khi thử màn hình portrait thông thường.

## 26. XCTest: kiểm thử dữ liệu Core Motion giả và logic chuẩn hóa

Để tránh CI phụ thuộc `CMMotionManager`/simulator, lớp xử lý chính nên nhận model domain thuần. Mã Swift sau minh họa conversion và tính biên ±180° ở mức toán học:

~~~swift
import Foundation

struct MotionVector: Equatable {
    let x: Double
    let y: Double
    let z: Double

    var magnitude: Double {
        sqrt(x*x + y*y + z*z)
    }
}

func linearMagnitudeMetersPerSecondSquared(
    userAccelerationG: MotionVector
) -> Double? {
    let value = userAccelerationG.magnitude * 9.80665
    return value.isFinite ? value : nil
}

func circularMeanRadians(_ radians: [Double]) -> Double? {
    guard !radians.isEmpty &&
          radians.allSatisfy(\.isFinite) else { return nil }

    let sx = radians.reduce(0.0) { $0 + sin($1) }
    let cx = radians.reduce(0.0) { $0 + cos($1) }
    let strength = hypot(sx, cx) / Double(radians.count)

    guard strength > 1e-8 else { return nil }
    return atan2(sx, cx)
}
~~~

~~~swift
import XCTest

final class SensorMathTests: XCTestCase {
    func testOneGConvertsToMetersPerSecondSquared() {
        let magnitude =
            linearMagnitudeMetersPerSecondSquared(
                userAccelerationG: MotionVector(
                    x: 0, y: 0, z: 1
                )
            )
        XCTAssertNotNil(magnitude)
        XCTAssertEqual(magnitude!, 9.80665, accuracy: 1e-5)
    }

    func testCircularMeanNearPlusMinus180Degrees() {
        let a = 179.0 * .pi / 180
        let b = -179.0 * .pi / 180
        let mean = circularMeanRadians([a, b])
        XCTAssertNotNil(mean)
        XCTAssertEqual(
            abs(mean!), Double.pi, accuracy: 1e-7
        )
    }

    func testOppositeHeadingsHaveNoStableMean() {
        let mean = circularMeanRadians([
            Double.pi / 2, -Double.pi / 2
        ])
        XCTAssertNil(mean)
    }

    func testInvalidValueDoesNotProduceMotion() {
        XCTAssertNil(
            linearMagnitudeMetersPerSecondSquared(
                userAccelerationG: MotionVector(
                    x: .nan, y: 0, z: 0
                )
            )
        )
    }
}
~~~

**Không hiểu sai `testOneG...`:** test xác minh **đổi đơn vị**, không nói `CMDeviceMotion.userAcceleration` thường bằng 1 g khi thiết bị đứng yên. Trái lại, userAcceleration khi đứng yên lý tưởng gần 0 g; `1 g` ở đây là **fixture toán học**. Khi xử lý gravity thật, `gravity` có độ lớn xấp xỉ 1 g và dấu/trục tùy tư thế.

### 26.1. Test Swift actor/lifecycle

- Tạo fake motion source có `start/stop`, track active subscriber count.
- Khi screen/scene inactive, `stop` được gọi; callback queued sau stop **không đổi UI**.
- User A switch B khi callback A bị chặn ở barrier; guard owner+epoch bỏ update của A trên B.
- Fake timestamp duplicate/gap; bộ lọc reset tương tự Android.
- Native Core Motion adapter chỉ test trên phần cứng có deviceMotion available; simulator không thay thế đầy đủ.
- Nếu dùng `CMMotionManager` callback queue riêng, test actor isolation/MainActor khi cập nhật SwiftUI state.

## 27. Thử trên thiết bị thật: test rig, sai số và giới hạn bằng chứng

Unit tests kiểm tra code; phần cứng thực cần một **test protocol** tái lập được. Một bộ tối thiểu:

1. **Stationary test:** đặt điện thoại yên trên mặt bàn trong 30 giây; ghi mẫu đếm, rate trung bình, phương sai gia tốc, số lần false event.
2. **Rotation test:** xoay 90° bằng giá/kẹp có mốc đo; kiểm tra screen orientation và device attitude độc lập.
3. **Screen lock test:** khóa auto-rotate rồi xoay vật lý; xác minh layout không tự đổi theo sensor và tilt indicator vẫn dùng device frame đúng.
4. **Mount change:** tháo khỏi giá, gắn lại; yêu cầu hiệu chuẩn lại khi reference không còn phù hợp.
5. **Controlled pulse:** tạo một xung ngắn và một chuyển động duy trì; gate phản hồi theo `enterDwell` và cooldown.
6. **Noise/vibration:** đặt gần thiết bị rung an toàn/đi lại trên xe mô phỏng; đo false positives. Không thử thao tác làm mất an toàn khi đang lái xe.
7. **Magnetic interference:** đặt điện thoại cạnh vật có từ tính trong điều kiện test an toàn, sau đó di chuyển ra xa; heading quality phải thể hiện sai lệch.
8. **Sampling load:** thử 10/30/50 Hz theo khả năng SDK; đo CPU, battery, dropped samples và UI frames.
9. **Availability:** một máy không có sensor mong muốn/simulator; app phải có fallback.
10. **Background/restore:** rời màn, đưa app về nền, cold launch/process death; đo listener còn chạy không và state calibration phục hồi ra sao.
11. **Multi-account:** A → B khi callback pending; không rò trạng thái workflow A.
12. **Accessibility:** TalkBack/VoiceOver, Reduce Motion, font lớn, orientation lock và manual controls.

### 27.1. Các số liệu nên ghi lại

| Metric | Nguồn | Mục đích |
| --- | --- | --- |
| Requested Hz | Cấu hình register/updateInterval | So với actual |
| Actual sample rate | Count/timestamp monotonic | Phát hiện vendor/OS throttling |
| `dt p50/p95/max` | Sample timestamps | Nhận biết jitter và gap |
| Missing/invalid sample count | Filter quality gate | Không nhầm khoảng trống là stationary |
| Calibration reset count | State machine | Xác định UX khó dùng |
| Motion false-positive rate | Controlled negative scenarios | Đánh giá ngưỡng |
| Detection latency | Trigger timestamp - event start | Đánh giá dwell/delay |
| CPU/battery delta | Profiling thực | Chọn sample rate hợp lý |
| UI render rate | Compose/SwiftUI profiling | Tránh mỗi sample một render |
| Account leakage count | UI/repository test | Mục tiêu 0 |
| Heading deviation under interference | Test rig | Cảnh báo khi quality yếu |

Đối với battery, không kết luận một thuật toán “tiết kiệm 50% pin” chỉ từ 2 phút trên một emulator. Cần đo có baseline, thiết bị/OS và điều kiện màn hình/tải tương đương.

## 28. Ma trận 40 tình huống kiểm thử orientation và cảm biến nhiễu

Các ca độc lập, trừ khi nêu rõ chuỗi bước. Fixture Delivery có A được phép thao tác đơn 73, B chỉ đơn 91; ngưỡng motion 1,5/0,8 m/s², dwell 200/250 ms, cooldown 1.000 ms và sample gap reset theo code. **Không dùng giá trị giả định làm chuẩn an toàn công nghiệp.**

| ID | Điều kiện/thao tác | Kỳ vọng |
| --- | --- | --- |
| DS-01 | Máy portrait, window hẹp | Layout một vùng theo chiều rộng thực |
| DS-02 | Window rộng 650 dp dù thiết bị chưa xoay | Layout hai vùng nếu component policy cho phép |
| DS-03 | Khóa auto-rotate rồi nghiêng máy | Layout không tự ép landscape, motion vẫn đúng frame |
| DS-04 | Tablet natural orientation landscape | Display ROTATION_0 không bị coi mặc định portrait |
| DS-05 | Android Activity recreate do configuration | Stream un/register đúng, không trùng listener |
| DS-06 | iOS multiwindow/Stage Manager đổi kích thước | Layout dựa container, không UIDeviceOrientation |
| DS-07 | Sensor TYPE_ROTATION_VECTOR không có | Fallback/manual UI, không crash |
| DS-08 | iOS `isDeviceMotionAvailable=false` | Không start, hiển thị unavailable/manual |
| DS-09 | Android accelerometer stationary z≈9,81 m/s² | Linear estimate gần 0 sau khởi tạo |
| DS-10 | iOS gravity magnitude gần 1 g | Conversion ≈9,80665 m/s² |
| DS-11 | iOS userAcceleration = 1 g trong fixture | Magnitude conversion ≈9,80665 m/s² |
| DS-12 | Android `getOrientation` radian hiển thị degree | 0,261799 rad ≈15° |
| DS-13 | Quaternion q và -q | Khoảng lệch 0° |
| DS-14 | Quaternion zero/NaN | Unreliable, không coi góc 0° |
| DS-15 | Angular distance gồm yaw nhưng nghiệp vụ chỉ cần tilt | Chọn gravity distance hoặc rule tương ứng |
| DS-16 | 50 Hz trong 30 s lý tưởng | ~1.500 mẫu, không assert exact count |
| DS-17 | 50 Hz thực bị jitter | Filter dùng dt từ timestamp, không callback time |
| DS-18 | Duplicate timestamp | Reset/reject, không chia dt=0 |
| DS-19 | Timestamp đến sai thứ tự | Không tích phân âm tùy tiện |
| DS-20 | Gap 2,5 s | GravityEstimator reset quality, gesture không tự trigger |
| DS-21 | Mẫu NaN/Infinity | Bỏ mẫu/quality degraded, không render “0°” |
| DS-22 | Spike >1,5 m/s² chỉ 20 ms | Không motion event do dwell 200 ms |
| DS-23 | Motion >1,5 m/s² liên tục 200 ms | Một event nếu cooldown cho phép |
| DS-24 | Magnitude quanh 1,49/1,51 | Không event chớp theo từng mẫu |
| DS-25 | Sau event giảm ≤0,8 đủ 250 ms | Trở về Resting |
| DS-26 | Re-enter trước cooldown 1.000 ms | Không có event thứ hai sớm |
| DS-27 | Mẫu gyroscope bias +0,5°/s trong 60 s | Pure integration drift ≈30° |
| DS-28 | Acceleration khi xoay nhanh | Low-pass gravity có thể sai; quality/fusion được kiểm tra |
| DS-29 | Heading gần 179° và -179° | Circular mean gần ±180°, không gần 0° |
| DS-30 | Heading +90° và -90° | Circular resultant không xác định |
| DS-31 | Magnetometer gần nguồn từ mạnh | Heading low accuracy/unreliable |
| DS-32 | Arbitrary Z vertical reference | Không gọi yaw là bắc thực |
| DS-33 | Android sensor sample rate bị OS giới hạn | Không crash, actual Hz khác requested được ghi |
| DS-34 | User rời màn giữa stream | Unregister/stop, không giữ callback UI cũ |
| DS-35 | App OS process death rồi cold start | Recreate manager/reset calibration, không dùng timestamp cũ |
| DS-36 | A → B khi callback A bị trì hoãn | UI B không nhận state nghiệp vụ A |
| DS-37 | Thiết bị nóng/battery saver giảm Hz | Không coi thiếu sample là đứng yên |
| DS-38 | Motion gesture bị tắt/Reduce Motion | Nút manual vẫn hoạt động, không ép animation |
| DS-39 | TalkBack/VoiceOver với cảm biến 50 Hz | Không đọc giá trị 50 lần/giây |
| DS-40 | User không cấp quyền Motion & Fitness cho API cần nó | Graceful degradation theo API, không xin permission vô lý |

**Bằng chứng nên ghi:** OS/API/thiết bị và model, actual sensor type/reference frame, requested/actual sampling Hz, timestamp sequence, unit conversion, filter state, lifecycle start/stop, account/tenant, UI labels và false-positive count. Không thu raw motion traces ngoài phạm vi privacy/test fixture.

## 29. Bài thực hành: căn chỉnh camera và nhận cử chỉ trong Delivery

### 29.1. Dữ kiện bài tập — giả định

Ứng dụng **Delivery** chạy Android (Kotlin/Compose/SensorManager) và iOS (SwiftUI/Core Motion). Nhân viên **A** được phép làm việc với đơn **73**; **B** với đơn **91**. Tính năng “Căn chỉnh trước khi chụp” là **chỉ báo hỗ trợ**, không phải khóa an toàn: dù sensor unavailable, nhân viên vẫn có **nút Chụp thủ công**.

Các giả định kỹ thuật:

- **Layout:** Khi không gian content rộng ≥ **600 dp trên Android** hoặc ≥ **620 point trên iOS** theo component demo, hiển thị hai vùng; thấp hơn hiển thị một vùng. Các ngưỡng không phải quy chuẩn toàn OS.
- **Tần số yêu cầu:** thử `50 Hz` khi tính chuyển động, nhưng OS có thể cung cấp tốc độ khác. Khoảng mẫu lý tưởng **20 ms**, trong **30 giây ~1.500 mẫu**.
- **Android accelerometer:** đơn vị m/s², khi máy đứng yên và trục z hướng ra màn gần **9,81 m/s²** trong mô hình fixture; linear acceleration tính sau khi loại gravity.
- **iOS Core Motion:** `gravity` và `userAcceleration` theo **g**; khi cần so ngưỡng Android, nhân **9,80665** để ra m/s².
- **GravityEstimator:** `τ=0,35 s`, gap reset > **2 giây**, timestamp non-increasing cũng reset.
- **Motion gate:** enter **1,5 m/s²**, exit **0,8 m/s²**, enter dwell **200 ms**, release dwell **250 ms**, cooldown **1.000 ms**. Sử dụng **magnitude linear acceleration**.
- **Calibration:** A nhấn “Đặt tư thế mẫu”. Màn coi ổn định nếu góc lệch ≤ **10° liên tục 500 ms**; trở lại cần căn chỉnh khi lệch ≥ **15°**. Đây là **UX rule giả định**, không phải chứng nhận chất lượng ảnh.
- **Gyro bias test:** cộng sai số giả định **+0,5°/s** trong **60 giây** vào tích phân không correction.
- **Heading wrap test:** so góc **179° và -179°** theo một frame nhất quán.
- **Privacy:** không lưu raw sensor frames theo mặc định; callback của A không xuất hiện ở màn B.
- **Manual fallback:** có nút chụp riêng, không bắt buộc lắc hoặc căn chỉnh mới được tiếp tục.

### 29.2. Các nhánh độc lập

- **Nhánh P1 — Giao diện:** người dùng khóa auto-rotate rồi nghiêng thiết bị; cửa sổ vẫn hẹp. Layout và attitude phải được xử lý độc lập.
- **Nhánh P2 — Thiếu sensor:** không có rotation vector/deviceMotion; hiển thị “Không hỗ trợ căn chỉnh tự động”.
- **Nhánh P3 — Data gap:** sensor nhận mẫu t0=0, t1=20 ms, t2=40 ms; sau đó gap tới t3=2,6 s. Bộ lọc phải reset quality.
- **Nhánh P4 — Noise:** spike 3,0 m/s² kéo dài 20 ms giữa các mẫu rất nhỏ; không phát event.
- **Nhánh P5 — Sustained motion:** magnitude 1,7 tại 0 ms; 1,8 tại 100 ms; 1,6 tại 199 ms; 1,7 tại 200 ms. Cần một event đúng mốc dwell.
- **Nhánh P6 — Hysteresis/cooldown:** sau event ở 200 ms, magnitude 0,7 ở 300/550 ms; high ở 800/1000/1200 ms. Không phát ở 1000 ms; có thể phát ở 1200 ms nếu vẫn high.
- **Nhánh P7 — Gyro bias:** tích phân 60 giây không correction có drift bao nhiêu?
- **Nhánh P8 — Angle wrap:** trung bình 179° và -179° nên cho kết quả gần đâu?
- **Nhánh P9 — Background/account:** A đang nhận stream, app rời màn hoặc B active; callback tới muộn không được cập nhật UI B.
- **Nhánh P10 — Từ trường:** giá gắn điện thoại có nam châm, compass accuracy giảm; UI không được báo hướng Bắc đáng tin.
- **Nhánh P11 — Accessibility:** user bật Reduce Motion và chỉ dùng nút thủ công; chức năng chính vẫn chạy.

**Không cộng dồn các nhánh thành một timeline duy nhất** nếu đề không yêu cầu. Những kết quả như 1.500 mẫu hay 30° drift là **kỳ vọng lý tưởng trong mô hình**, không phải điều hệ điều hành cam kết trên hardware thật.

### 29.3. Nhiệm vụ người học

1. Lập bảng phân biệt `screen orientation`, `device attitude`, `heading` và `linearAcceleration`, kèm đơn vị/reference frame.
2. Vẽ pipeline sensor adapter → normalized sample → quality checks → filter/fusion → policy → UI, xác định nơi start/stop.
3. Giải thích vì sao màn hình khóa xoay không làm trục Android `SensorEvent.values` tự hoán đổi.
4. Viết Android Activity/Flow lấy rotation vector, remap khi cần render theo screen axes và unregister theo lifecycle.
5. Viết iOS Core Motion adapter kiểm tra `isDeviceMotionAvailable`, chọn `.xArbitraryZVertical` và đổi g→m/s² khi dùng motion gate.
6. Xây `GravityEstimator` theo timestamp, test stationary/gap/invalid sample; giải thích vì sao alpha phụ thuộc dt.
7. Viết `MotionGate` theo enter/exit/dwell/cooldown, test P4/P5/P6 bằng timestamp giả, không dùng sleep.
8. Tính khoảng lệch quaternion `q` và `-q`, kiểm thử khác nhau giữa full attitude distance và gravity-only tilt.
9. Tính lý thuyết `1/50` giây, số mẫu trong 30 giây và giải thích tại sao actual count không nhất thiết khớp.
10. Giải thích bias gyro và khi nào dùng rotation vector/deviceMotion thay vì tích phân thủ công.
11. Xử lý circular mean ở 179°/-179°; không dùng trung bình cộng hai góc.
12. Thiết kế UI “Đang hiệu chuẩn/Đã ổn định/Cần căn chỉnh/Không có sensor” với manual control và accessibility.
13. Vẽ account A/B callback guard, không cho state của đơn 73 hiện ở màn đơn 91.
14. Cho mỗi nhánh P1–P11, đề xuất **một test deterministic** hoặc **device test** phù hợp và bằng chứng cần ghi.
15. Chọn **ít nhất 20 ca DS-01…DS-40** để lập test plan chia unit/adapter/UI/device/privacy; ghi expected và evidence.

### 29.4. Hướng tự đối chiếu số liệu

| Yêu cầu | Kết quả theo giả định |
| --- | --- |
| Hz yêu cầu | 50 Hz → khoảng mẫu lý tưởng **20 ms** |
| 30 giây | Khoảng **1.500 mẫu lý tưởng**, actual có thể khác |
| P3 gap | Từ 40 ms tới 2,6 s = **2,56 s** > 2 s → reset |
| P4 spike | 20 ms < 200 ms → **không event** |
| P5 motion | 0 → 200 ms đạt dwell → **một event tại 200 ms** |
| P6 release | 300 → 550 ms = **250 ms** dưới exit → Resting |
| P6 re-enter | 800 → 1000 ms đủ dwell nhưng chỉ 800 ms từ event trước → chưa event |
| P6 cooldown | Đến 1200 ms = **1000 ms** từ event đầu → có thể event |
| P7 gyro drift | +0,5°/s × 60 s = **30°** khi tích phân không correction |
| P8 angle wrap | Trung bình vòng tròn gần **±180°**, không gần 0° |
| Android stationary fixture | Gia tốc z≈9,81 m/s²; linear acceleration gần 0 |
| iOS g conversion | 1 g = **9,80665 m/s²** |
| A → B | Cũ của A bị UI epoch guard chặn, data không gắn B |
| UI orientation lock | Layout theo window/scene, không ép theo raw sensor |
| Magnet nhiễu | Heading Unreliable, có hướng dẫn hiệu chuẩn/manual |
| Sensor unavailable | Manual action vẫn sử dụng được |

**Tiêu chí đạt:** người học không trộn screen/device/earth frames, biết kiểm tra chất lượng và xử lý mất mẫu, dùng ngưỡng có hysteresis/time và không diễn giải cảm biến nhiễu thành lệnh chắc chắn. UI vẫn thao tác được khi không có sensor, không đọc dữ liệu theo account sai và không tuyên bố mọi thiết bị nhận chính xác 50 Hz.

## 30. Sai lầm phổ biến, checklist và tài liệu tham khảo

### 30.1. Sai lầm thường gặp

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| Dùng accelerometer để quyết định layout portrait/landscape | UI đổi sai khi rotation lock/multiwindow | Dựa window/container size |
| Cho `ROTATION_0` luôn là portrait | Sai với một số tablet | Xác định natural display orientation |
| Coi trục sensor tự đổi khi UI xoay | Mũi tên/nghiêng sai dấu | Remap một lần đúng frame |
| Lấy yaw arbitrary làm Bắc thực | Compass sai bản chất | Reference frame/heading API phù hợp |
| Dùng `TYPE_ORIENTATION` legacy | Giới hạn/deprecated API | Rotation vector/OS fusion |
| So radian với threshold độ | Sai hàng chục lần | Chuẩn hóa đơn vị |
| So iOS g với Android m/s² trực tiếp | Motion gate sai ngưỡng | Nhân 9,80665 |
| Dùng raw accelerometer magnitude làm linear motion | Gravity gây false positive | Gravity subtraction/fused linear acceleration |
| Trừ `|a|-g` thay vì vector gravity | Bỏ sót gia tốc ngang | Ước lượng vector và trừ đúng |
| Không kiểm tra sensor availability | Crash/null data | Fallback/manual |
| Không lọc timestamp duplicate/gap | NaN, tích phân sai | Monotonic dt/quality reset |
| Alpha cố định dù sampling rate đổi | Độ trễ filter không đều | Alpha phụ thuộc dt, tau rõ |
| Low-pass quá mạnh cho gesture nhanh | Bỏ lỡ chuyển động | Tách pipeline UI/gesture, đo latency |
| Một ngưỡng không hysteresis/dwell | Trigger liên tục quanh 1,5 | Hai ngưỡng + dwell + cooldown |
| Gyro tích phân vô hạn | Drift lớn | OS fusion/correction/calibration |
| Trung bình góc 179/-179 thành 0 | Jump hướng UI | Circular mean/quaternion |
| Trung bình quaternion component tùy tiện | Quaternion sai chuẩn | Normalize, xử lý dấu/SLERP phù hợp |
| Tin heading cạnh nam châm | Sai chỉ Bắc | Accuracy/quality state/calibration |
| Persist monotonic timestamp như Unix time | Thời gian sai sau reboot | Wall clock riêng; dt monotonic trong stream |
| Giữ sensor chạy sau navigate/background | Hao pin, rò dữ liệu/callback cũ | Start/stop theo lifecycle |
| `Channel.CONFLATED` trước detector xung ngắn | Mất event cần đo | Xử lý sensor trước, throttle UI sau |
| Cập nhật UI A sau khi B active | Sai account/tiết lộ workflow | Session + epoch guard |
| Không có nút thay thế cử chỉ lắc | Thiếu accessibility | Manual action |
| 50 Hz yêu cầu nghĩa luôn 50 Hz thực | Test flaky, sai latency | Đo actual sample rate |
| Simulator có sensor fake là đủ QA | Bỏ qua bias/noise/OEM | Device matrix |
| Ghi raw motion frames vô hạn | Pin/privacy/storage | Data minimization và retention |
| Tự thêm mọi sensor permission | Prompt thừa/vi phạm principle of least privilege | Permission đúng API và version |

### 30.2. Checklist trước khi phát hành

- [ ] Đã định nghĩa rõ screen orientation, device attitude, heading và motion trong từng màn.
- [ ] UI thích ứng theo window size/scene/container; không dùng cảm biến để lách rotation lock.
- [ ] Mọi vector/góc có đơn vị, coordinate frame, reference frame và convention dấu/thứ tự.
- [ ] Android adapter kiểm tra sensor có sẵn, register/unregister theo lifecycle, remap đúng khi cần.
- [ ] iOS adapter kiểm tra availability/reference frame, start/stop `CMMotionManager` đúng thời điểm.
- [ ] Sensor event được copy/chuẩn hóa trước khi callback object hết hiệu lực; không giữ object mutable lâu.
- [ ] Timestamp dùng monotonic semantics từ SDK; xử lý duplicate, out-of-order và long gaps.
- [ ] Android m/s² và iOS g được đổi trước khi dùng chung threshold.
- [ ] Có filter/quality state, nhận biết noise/spikes/bias/drift/magnet interference.
- [ ] Có hysteresis/dwell/cooldown cho gesture, không chỉ một ngưỡng tức thời.
- [ ] Với angle wrap/quaternion, không trung bình Euler thông thường qua ±180°.
- [ ] Sensor fusion chọn API hệ thống phù hợp; không tuyên bố yaw arbitrary là hướng Bắc thực.
- [ ] Sampling rate được đo thực tế và tối ưu pin/CPU, không mặc định yêu cầu tối đa.
- [ ] Không giữ raw sensor stream bất hợp pháp hoặc liên tục khi app nền; tôn trọng OS limits.
- [ ] Permission/Info.plist/manifest khai báo đúng **API đang sử dụng**, không xin rộng vô cớ.
- [ ] Có manual fallback khi cảm biến thiếu/lỗi, Reduced Motion, TalkBack/VoiceOver.
- [ ] Account/lifecycle epoch guard ngăn callback của A cập nhật workflow B.
- [ ] Không persist raw motion telemetry mặc định; test traces có privacy/retention.
- [ ] Unit test filter/gate/quaternion/time conversion; adapter integration test; real-device orientation/noise tests.
- [ ] Đã kiểm thử rotation lock, tablet/foldable/multiscene và process death/cold start riêng.
- [ ] Với SDK đa nền tảng, xác minh native sensor axes, units, permissions, background và accuracy.
- [ ] Test report nêu requested/actual Hz, device model, error cases và giới hạn bằng chứng.

### 30.3. Tài liệu nền tảng chính thức

- Android — [Sensors overview](https://developer.android.com/develop/sensors-and-location/sensors/sensors_overview): `SensorManager`, sensor availability, registration, sampling và lifecycle.
- Android — [Motion sensors](https://developer.android.com/develop/sensors-and-location/sensors/sensors_motion): accelerometer, gyroscope, linear acceleration, gravity, rotation vector và khác biệt các sensor fusion.
- Android — [Position sensors](https://developer.android.com/develop/sensors-and-location/sensors/sensors_position): orientation/geomagnetic/rotation matrices, hệ trục và remapping.
- Android — [SensorManager reference](https://developer.android.com/reference/android/hardware/SensorManager): `getRotationMatrixFromVector`, `remapCoordinateSystem`, `getOrientation` và unit.
- Android — [Multi-window support](https://developer.android.com/develop/ui/views/layout/support-multi-window-mode): cửa sổ/layout không phụ thuộc tuyệt đối vào tư thế máy.
- Android — [Device compatibility / high sampling rate sensors](https://developer.android.com/develop/sensors-and-location/sensors/sensors_overview#sensors-rate-limiting): giới hạn sampling và chính sách quyền theo OS.
- Apple — [Core Motion](https://developer.apple.com/documentation/coremotion): `CMMotionManager`, `CMDeviceMotion`, attitude, gravity, user acceleration và sensor reference frames.
- Apple — [CMMotionManager](https://developer.apple.com/documentation/coremotion/cmmotionmanager): availability, update intervals, start/stop, device motion reference frames.
- Apple — [CMDeviceMotion](https://developer.apple.com/documentation/coremotion/cmdevicemotion): quaternion, gravity, userAcceleration, rotationRate và đơn vị.
- Apple — [UIWindowScene.interfaceOrientation](https://developer.apple.com/documentation/uikit/uiwindowscene/interfaceorientation): interface orientation trong iOS multi-scene.
- Apple — [Core Location heading](https://developer.apple.com/documentation/corelocation/clheading): heading accuracy, magnetic/true heading và giới hạn khi định hướng theo Bắc.
- Apple — [Motion and Fitness privacy](https://developer.apple.com/documentation/coremotion/cmmotionactivitymanager): permission liên quan activity recognition tùy API.
- Apple — [SwiftUI accessibility](https://developer.apple.com/documentation/swiftui/accessibility): giao diện không phụ thuộc duy nhất vào chuyển động/animation.

**Kết luận:** xử lý orientation và motion đáng tin không phải “đọc vài con số rồi xoay UI”. Ứng dụng phải tách rõ **hướng cửa sổ, tư thế 3D và phương hướng địa lý**, thống nhất hệ trục/đơn vị, dùng timestamp đo thật, nhận biết noise/gyro drift/magnetic interference, lọc và chuyển thành event có hysteresis/quality state. Trên Android/iOS, quản lý lifecycle, sampling, privacy và pin quan trọng không kém phép toán. Khi các giả định được kiểm thử bằng cả dữ liệu tổng hợp và thiết bị thực, cảm biến hỗ trợ trải nghiệm di động tốt hơn mà không làm giao diện giật, phát hành động giả hoặc loại người dùng không thể thao tác bằng cử chỉ.

