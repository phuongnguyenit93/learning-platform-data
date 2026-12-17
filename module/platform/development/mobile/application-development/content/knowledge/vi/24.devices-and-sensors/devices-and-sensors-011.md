# Kiểm thử bằng phần cứng thực và mô phỏng sự kiện khi có thể

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt **kiểm thử logic bằng dữ liệu giả**, **kiểm thử tích hợp trên emulator/simulator** và **kiểm thử phần cứng thật**; xác định loại bằng chứng mà mỗi tầng có thể cung cấp.
- Lập **ma trận thiết bị và tính năng** cho Android/iOS, bao gồm cảm biến thiếu, tần suất cập nhật khác nhau, phiên bản hệ điều hành, quyền, kết nối, pin và giới hạn tác vụ nền.
- Thiết kế ranh giới **SensorSource/LocationSource/CameraSource/BluetoothSource** để có thể bơm chuỗi sự kiện xác định, đồng hồ giả và lỗi có chủ đích vào mã xử lý.
- Sử dụng đúng phạm vi các công cụ **Android Emulator Extended Controls/console**, **Xcode Simulator, GPX, simulated location và UI test location**, không suy ra thiết bị ảo mô phỏng đủ mọi hiện tượng vật lý.
- Kiểm thử **accelerometer/gyroscope, GPS, camera/QR, Bluetooth LE, NFC và xác thực sinh trắc học** bằng sự kết hợp thích hợp giữa nguồn giả, hệ điều hành mô phỏng và máy thật.
- Viết ca thử cho **thời gian, đơn vị, trục tọa độ, nhiễu, độ trễ, dữ liệu mất, sự kiện trùng, out-of-order, quyền bị thu hồi, lifecycle, nhiệt và năng lượng**.
- Tạo bằng chứng nghiệm thu gồm **Given–When–Expect, trace có timestamp, thiết bị/build/OS, sai số chấp nhận, người chạy test và mức độ tin cậy**.

## 1. Vì sao kiểm thử giao diện chưa đủ khi ứng dụng dùng cảm biến?

Trong phạm vi dịch vụ **MOBILE_APPLICATION_DEVELOPMENT**, ứng dụng di động được thiết kế và kiểm thử trên Android/iOS bằng SDK nền tảng, có quyền truy cập, vòng đời và tác vụ nền khác nhau. Một màn hình có thể đẹp và API trả kết quả đúng trên simulator nhưng vẫn thất bại khi đặt điện thoại vào túi, di chuyển qua vùng mất GPS, quét QR trong bóng tối hoặc dùng Bluetooth cạnh nhiều thiết bị.

Xét dự án minh họa **Field Inspection**: kỹ thuật viên bảo dưỡng máy móc cần:

1. Quét mã QR của thiết bị bằng camera để mở phiếu.
2. Lấy vị trí **nếu người dùng chọn** để gắn tọa độ tương đối cho phiếu.
3. Ghi một mẫu chuyển động bằng accelerometer/gyroscope khi kiểm tra thao tác lắc thiết bị.
4. Tìm cảm biến BLE ngoại vi **nếu thiết bị hỗ trợ và được cấp quyền**.
5. Lưu bản ghi đo vào kho ngoại tuyến, rồi đồng bộ khi có kết nối.

Ví dụ dữ liệu test **giả định, không lấy từ người dùng thật**:

~~~text
inspectionId = TEST-EQ-204
qrText       = EQ-204
sampleTime   = 2026-12-15T09:00:00Z
location     = (lat=10.000000, lon=106.000000), mock
accelerometer= (x=0.0, y=0.0, z=9.81) m/s^2
gyro         = (x=0.0, y=0.0, z=0.0) rad/s
blePeripheral= TEST-SENSOR-01 (synthetic identifier)
~~~

**Lưu ý:** tọa độ trên chỉ là điểm kiểm thử tùy ý, không đại diện địa điểm người dùng. Những số đo mô phỏng là **đầu vào cho test**, không được ghi là một lần đo hiệu chuẩn của phần cứng thật.

### 1.1. Một test “màu xanh” có thể che ba kiểu sai

| Kiểu sai | Ví dụ | Vì sao simulator/logic test dễ bỏ sót? |
| --- | --- | --- |
| **Sai logic** | Tính gia tốc bằng đơn vị g nhưng code xem là m/s² | Nếu fixture và code cùng giả định sai, test có thể vẫn PASS |
| **Sai tích hợp nền tảng** | Đăng ký sensor listener hai lần sau resume, hoặc thiếu runtime permission BLE | Fake source không chạy framework thật |
| **Sai vật lý/thiết bị** | Camera không bắt nét dưới ánh đèn chớp, BLE mất tín hiệu sau tường kim loại | Thiết bị ảo không tái tạo môi trường điện từ/quang học |

Không loại bỏ kiểm thử mô phỏng; **đặt đúng tuyên bố chứng minh** cho từng tầng.

### 1.2. Lời hứa của bài

> Những gì mô phỏng được hãy làm lặp lại, có kiểm soát và nhanh; những gì phụ thuộc cảm biến, radio, quang học, OS scheduler hoặc điều kiện vật lý thực hãy kiểm chứng trên thiết bị thật.

Để làm được điều đó, trước khi code cần xác định **mô hình dữ liệu và nguồn sự kiện**, sau đó thiết kế test pyramid và ma trận thiết bị.

## 2. Ba tầng kiểm thử không thay thế nhau

~~~mermaid
flowchart TB
    U["Unit/contract test<br/>Fake source + virtual clock"] --> S["Emulator/Simulator<br/>OS integration + virtual events"]
    S --> P["Physical devices<br/>Real sensors, RF, optics, power"]
    P --> F["Field validation<br/>Real environment + acceptance"]
    U -.-> E["Mỗi tầng có assertion và bằng chứng riêng"]
    S -.-> E
    P -.-> E
    F -.-> E
~~~

| Tầng | Thế mạnh | Không tự bảo đảm |
| --- | --- | --- |
| **Pure unit test** | Thuật toán, đơn vị, lọc nhiễu, state machine, thời gian giả, fault injection | Tích hợp thật với SensorManager/Core Motion |
| **Fake adapter integration** | Repository/UI nhận đúng stream, xử lý lifecycle/permissions đã mô hình hóa | OS prompt, radio, camera thực |
| **Android Emulator / iOS Simulator** | Khởi chạy app, một số sensor/location/biometric prompts, navigation, OS integration | Mọi sensor, độ chính xác thật, BLE/NFC radio, tiêu thụ pin/nhiệt |
| **Thiết bị thật trong phòng thử** | Camera optics, pin, radio, quyền, sensor availability, latency | Mọi môi trường ngoài hiện trường |
| **Thử hiện trường** | Vật cản, ánh sáng, chuyển động, mạng yếu, rung động, người dùng thật theo chính sách | Test lặp lại tuyệt đối, tách nguyên nhân lỗi dễ dàng |

**Bằng chứng nên ghép cặp:** test giả chứng minh state machine không phát hai lần cho một mẫu; test trên máy thật xác minh nguồn cảm biến thật không tạo lỗi ngoài những giới hạn đã chấp nhận.

### 2.1. Quy trình đi từ rẻ đến đắt

1. Viết **business invariants** và mẫu dữ liệu chuẩn.
2. Dùng fake input test cả happy path và lỗi.
3. Chạy emulator/simulator kiểm tra platform APIs/permissions và UI.
4. Chạy máy thật cho các tính năng phải phụ thuộc vật lý.
5. Lặp ở các model/OS quan trọng, môi trường khó và chế độ nền.
6. Ghi điều **đã xác minh** khác với điều **chưa có điều kiện kiểm thử**.

### 2.2. Điều không nên làm

- Không gọi một test trên simulator là “BLE integration trên thiết bị thật”.
- Không coi 100% pass unit tests là bằng chứng GPS chính xác ngoài trời.
- Không chỉ thử thiết bị flagship mới nhất rồi khẳng định mọi máy cấu hình thấp đều đủ cảm biến.
- Không dùng môi trường giả để “chứng minh” độ tiêu hao pin thực tế.
- Không viết test mong Android/iOS cung cấp callback đúng mỗi 20 ms như đồng hồ cứng.

## 3. Phân loại khả năng và mức bắt buộc phần cứng

### 3.1. Ma trận khả năng thiết bị

| Tính năng | Fake logic | Emulator/Simulator | Máy thật | Mục đích của máy thật |
| --- | --- | --- | --- | --- |
| Accelerometer/gyroscope | Rất phù hợp | Android AVD có virtual sensors; iOS tùy capability | **Bắt buộc** cho độ rung/tần suất/đơn vị | Noise, calibration, dropout, axes |
| GPS/location | Fake route/time rất hiệu quả | Android location routes/geo; iOS simulated location/GPX | **Bắt buộc** nếu đánh giá accuracy thực | Urban canyon, indoor, cold fix, battery |
| Camera/QR | Dùng ảnh fixture, QR test images | Một số camera/video source hỗ trợ | **Bắt buộc** trước release | Focus, exposure, glare, rotation, autofocus |
| Bluetooth LE | Fake scan/connect/disconnect | Khả năng phụ thuộc emulator/simulator/version; không giả định radio thật | **Bắt buộc** để kiểm chứng thiết bị ngoại vi | RSSI, pairing, GATT timing, interference |
| NFC | Fake tag parsing | Không mặc định có trường NFC thật | **Bắt buộc** cho tag vật lý và hardware integration | RF coupling, tag type, user gesture |
| Biometrics | Fake authentication outcome | Có thể mô phỏng enrolled/success/failure ở công cụ hỗ trợ | **Nên có và thường cần** khi chốt UX thực | Hardware enrollment, lockout, sensor behavior |
| Audio/mic | Fixture WAV/PCM | Có thể dùng host input/tín hiệu giả tùy cấu hình | **Bắt buộc** với chất lượng thu thực | Gain, noise, echo, sample drift |
| Battery/thermal | Fake low-battery state | Có thể mô phỏng một số trạng thái pin | **Bắt buộc** nếu có chỉ tiêu pin/nhiệt | Joule/current, throttling, background |

**“Bắt buộc” trong bảng là yêu cầu nghiệm thu khi tính năng thực sự được đưa vào sản phẩm**, không nói mọi ứng dụng phải có đủ tất cả cảm biến.

### 3.2. Capability detection thay vì giả định

Một thiết bị Android có thể không có gyroscope, không có NFC, BLE không được bật, camera bị chính sách doanh nghiệp vô hiệu hóa hoặc sensor list trả kết quả khác nhau. Trên iOS, một số Core Motion/API features chỉ có trên phần cứng nhất định.

Kiến trúc cần phân biệt:

~~~text
FeatureSupported?
  YES        -> kiểm tra quyền/trạng thái trước khi sử dụng
  NO         -> fallback / ẩn chức năng / hướng dẫn thiết bị hỗ trợ
  UNKNOWN    -> kiểm tra API thật, không mặc định YES
~~~

**Sensor missing ≠ permission denied ≠ Bluetooth off ≠ sensor error**. Bốn trạng thái này dẫn tới UX và cách phục hồi khác nhau.

### 3.3. Điều kiện môi trường cũng là một input

Ví dụ camera:

~~~text
hardware: main rear camera, autofocus supported
environment: indoor, 100 lux, glossy QR
distance: ~25 cm
motion: tay người dùng rung nhẹ
OS: version đã ghi
app: release candidate hash
~~~

Không có điều kiện môi trường, câu “QR đọc trong 1 giây” không đủ tái lập. **Không cần đòi mọi test chính xác 100 lux**, nhưng các thông số ảnh hưởng outcome phải được ghi ở mức có ích.

## 4. Thiết kế kịch bản có Given–When–Expect

### 4.1. Kịch bản một ca đo chuyển động

~~~text
Given:
  TEST-EQ-204 đang ở màn đo chuyển động.
  Người dùng đã mở phép đo.
  Nguồn giả tạo sample mỗi 20 ms, timestamp tăng.
  Gia tốc ổn định (0, 0, 9.81) m/s² trong 1 s.

When:
  Cấp lần lượt 50 samples (t=0,20,...,980 ms).

Expect:
  State chuyển Idle -> Measuring -> Completed.
  Không có lỗi NaN/overflow.
  Số mẫu hợp lệ = 50 nếu contract cho phép tất cả.
  Mọi sample có unit/timestamp/source đúng.
  UI có kết quả ổn định theo thuật toán được định nghĩa.
~~~

**Chú ý:** có thể dùng 50 mẫu để test thuật toán, nhưng không được đòi thiết bị thật luôn cấp đúng 50 callbacks trong một giây; Android/iOS scheduling, power policy và phần cứng có thể làm số mẫu khác.

### 4.2. Thêm điều kiện khó

~~~text
Given:
  Đo đang chạy với monotonic timestamp.
When:
  Gửi timestamp lặp, một mẫu bị thiếu,
  một mẫu cũ đến muộn và một mẫu cực trị.
Expect:
  Đúng chính sách drop/aggregate,
  không tính hai lần,
  không làm âm thời lượng,
  hiển thị cảnh báo dữ liệu thiếu khi cần.
~~~

Một test khó quan trọng hơn năm test “có dữ liệu thì màn hình hiện dữ liệu”.

### 4.3. Định nghĩa sai số chấp nhận trước test

Không viết assertion:

~~~text
expectedAccuracy = exactly 0.0
~~~

khi dùng GPS thật. Nên tách:

- **Unit test**: thuật toán cho input cố định ra kết quả cố định hoặc sai số floating-point đã chọn.
- **Device test**: so độ lệch theo một **ngưỡng chấp nhận có cơ sở**, ví dụ ngưỡng sản phẩm do QA xác lập sau thử nghiệm thực.
- **Environment test**: nêu điều kiện indoor/outdoor/đường đi, vùng phủ, ảnh hưởng môi trường.

**Không tự đưa ngưỡng GPS 5 m hay BLE -60 dBm thành chuẩn toàn ngành**: chúng phụ thuộc thiết bị, môi trường và mục đích ứng dụng.

## 5. Chuẩn hóa sự kiện: giá trị, đơn vị, trục và thời gian

### 5.1. Envelope cho sự kiện cảm biến

~~~text
SensorSample
  sourceId:       "accelerometer-primary"
  type:           "linear_acceleration_or_raw_acceleration"
  timestampNs:    monotonic timestamp from source
  receivedAtNs:   monotonic arrival time (if available)
  values:         [x, y, z]
  unit:           "m/s^2"
  coordinateFrame:"device"
  accuracy:       sensor-specific / nullable
  isSynthetic:    true/false
~~~

**Không lạm dụng một trường accuracy chung cho tất cả sensor**: GPS có horizontal accuracy (m), một số Android sensors có accuracy status, BLE RSSI không phải độ chính xác tọa độ, camera QR confidence khác nữa.

### 5.2. Đơn vị tiêu biểu cần kiểm tra

| Dữ liệu | Đơn vị phổ biến | Lỗi dễ gặp |
| --- | --- | --- |
| Android accelerometer | m/s² | Nhầm với g |
| iOS `CMAcceleration` | g | Chuyển sang m/s² sai hoặc quên chuyển |
| Android gyroscope | rad/s | Nhầm với độ/s |
| iOS rotation rate Core Motion | rad/s | So với fixture độ/s |
| Latitude/longitude | Decimal degrees | Đảo lat/lon |
| Altitude | Meter (tùy source/reference) | Dùng làm độ cao tương đối nhưng không xác nhận datum |
| Location horizontal accuracy | Meter | Nhầm accuracy với GPS error thực |
| BLE RSSI | dBm | Dùng thẳng làm khoảng cách tuyệt đối |
| Timestamp | Monotonic time hoặc wall clock | Trừ hai loại clock khác nhau |

### 5.3. Gia tốc trọng trường và linear acceleration

Khi thiết bị nằm yên, **raw accelerometer** thường đo thành phần trọng lực có độ lớn gần `9.81 m/s²` (Android convention) hoặc khoảng `1 g` trong iOS `CMAcceleration`. `User acceleration` sau sensor fusion loại ảnh hưởng trọng lực theo hệ trục/thuật toán tương ứng.

**Không kiểm thử “thiết bị đứng yên ⇒ x=y=z=0”** cho raw accelerometer. Điều đó chỉ phù hợp hơn với dạng acceleration đã loại thành phần trọng lực (vẫn có noise).

### 5.4. Sensor coordinate frame không phải world frame

Di chuyển/đổi hướng điện thoại làm các giá trị x/y/z thay đổi theo **trục thiết bị**. Nếu thuật toán cần đo theo trục đứng/hướng Bắc hoặc gắn với bản đồ, phải có **rotation matrix/attitude/reference frame** tương ứng và test:

- Portrait, landscape, upside down.
- Thiết bị đặt phẳng/nghiêng.
- Đổi reference orientation.
- Hướng từ trường nhiễu gần kim loại.

Không dùng trực tiếp acceleration.x trong device frame làm “hướng Đông” của bản đồ.

### 5.5. Dùng monotonic time cho khoảng thời gian

~~~text
sample.timestampNs:  monotonic
wallClockUtc:        dùng để hiển thị/audit/đồng bộ
elapsedMs:           (t2Ns - t1Ns) / 1_000_000
~~~

Wall clock có thể nhảy do chỉnh giờ/NTP/timezone. Đối với đo độ trễ giữa hai events trong một process/session, dùng monotonic timestamps khi khả dụng. Nếu cần ghép trace qua nhiều thiết bị/process, phải ghi **clock source và mapping/uncertainty**, không cộng/trừ đơn giản thời gian khác hệ quy chiếu.

## 6. Tách nguồn sự kiện khỏi thuật toán và UI

Thiết kế này làm các kịch bản mô phỏng **thật sự test code production**, không phải một bản sao logic viết riêng cho test.

~~~mermaid
flowchart TD
    A["Android SensorManager / Location / BLE"] --> AD["Android platform adapter"]
    I["iOS Core Motion / Core Location / Core Bluetooth"] --> ID["iOS platform adapter"]
    FAKE["FakeSource + scripted trace"] --> PORT["Source contract"]
    AD --> PORT
    ID --> PORT
    PORT --> REDUCE["Validation + reducer + filtering"]
    REDUCE --> STATE["Domain state / snapshot"]
    STATE --> UI["Compose / SwiftUI"]
    STATE --> DB["Room / SwiftData / local store"]
~~~

### 6.1. Hợp đồng nguồn sự kiện

**Adapter làm ba việc:** đăng ký/huỷ callback nền tảng, chuyển đổi dữ liệu sang envelope chuẩn, báo unavailable/permission/error. **Reducer** quyết định business behavior: thống kê mẫu, phân loại chất lượng, state transitions.

Lợi ích:

- Fake test không cần thiết bị thật.
- Đổi API sensor/SDK không viết lại thuật toán.
- Dữ liệu lỗi dễ tái hiện từ trace đã được làm sạch.
- UI không phải trực tiếp sở hữu `SensorManager`, `CMMotionManager` hay `CBCentralManager`.

### 6.2. Không coi fake source là một mô phỏng vật lý

Fake có thể gửi:

~~~text
t=100ms: ACCEL (0,0,9.81)
t=120ms: ACCEL (0.2,0.1,9.70)
t=140ms: SENSOR_UNAVAILABLE
~~~

Nó **không tái tạo** rung động vật lý, cảm biến được hiệu chuẩn khác nhau, sự can thiệp RF hay phân bố noise thật. Những điều đó thuộc lớp device/field testing.

### 6.3. Định nghĩa từng điều kiện lỗi như dữ liệu

Ví dụ event types:

~~~text
Sample
Unavailable
PermissionDenied
PermissionRevoked
TemporarilyDisconnected
StaleSample
BackgroundPaused
Resumed
StreamCompleted
InternalError
~~~

**Không bắt buộc mọi SensorSource phải có mọi event**; nhưng khi sản phẩm cần phân biệt, dữ liệu lỗi có kiểu rõ tốt hơn chỉ `null` cho tất cả tình huống.

## 7. Android: SensorManager thật và SensorSource có thể giả lập

### 7.1. Hợp đồng dữ liệu và lỗi

Trong mã Kotlin, tạo một contract riêng:

~~~kotlin
data class AccelSample(
    val timestampNs: Long,
    val xMs2: Float,
    val yMs2: Float,
    val zMs2: Float,
    val synthetic: Boolean
)

sealed interface AccelReading {
    data class Sample(val value: AccelSample) : AccelReading
    data object Unavailable : AccelReading
}

interface AccelSource {
    fun readings(): kotlinx.coroutines.flow.Flow<AccelReading>
}
~~~

Ở đây ví dụ chỉ có raw acceleration. Nếu business cần độ chính xác, calibration, status hoặc error code, hãy **bổ sung vào contract** thay vì gắn status giả cho mọi mẫu. `timestampNs` là nguồn monotonic theo contract, còn `synthetic` giúp không đưa dữ liệu test vào báo cáo đo thực.

### 7.2. Adapter Android dùng callbackFlow

~~~kotlin
import android.content.Context
import android.hardware.Sensor
import android.hardware.SensorEvent
import android.hardware.SensorEventListener
import android.hardware.SensorManager
import kotlinx.coroutines.channels.awaitClose
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.callbackFlow

class AndroidAccelSource(context: Context) : AccelSource {
    private val manager = context.applicationContext
        .getSystemService(Context.SENSOR_SERVICE) as SensorManager

    override fun readings(): Flow<AccelReading> = callbackFlow {
        val sensor = manager.getDefaultSensor(
            Sensor.TYPE_ACCELEROMETER
        )

        if (sensor == null) {
            trySend(AccelReading.Unavailable)
            close()
            return@callbackFlow
        }

        val listener = object : SensorEventListener {
            override fun onSensorChanged(event: SensorEvent) {
                if (event.sensor.type != Sensor.TYPE_ACCELEROMETER) {
                    return
                }
                if (event.values.size < 3) return

                // Copy ngay: framework có thể tái sử dụng event.values.
                val reading = AccelSample(
                    timestampNs = event.timestamp,
                    xMs2 = event.values[0],
                    yMs2 = event.values[1],
                    zMs2 = event.values[2],
                    synthetic = false
                )
                trySend(AccelReading.Sample(reading))
            }

            override fun onAccuracyChanged(
                sensor: Sensor?,
                accuracy: Int
            ) {
                // Nếu ứng dụng cần accuracy status, chuyển
                // thành event riêng trong AccelReading.
            }
        }

        val registered = manager.registerListener(
            listener,
            sensor,
            SensorManager.SENSOR_DELAY_GAME
        )
        if (!registered) {
            trySend(AccelReading.Unavailable)
            close()
            return@callbackFlow
        }

        awaitClose {
            manager.unregisterListener(listener)
        }
    }
}
~~~

Điểm quan trọng:

1. Kiểm tra `getDefaultSensor(...) == null` để tránh crash trên máy không có sensor.
2. `registerListener` có thể thất bại; không tự báo đang đo nếu không đăng ký được.
3. Dùng giá trị `event.timestamp` và **copy từng trục**, không giữ reference tới mảng callback của hệ thống.
4. `awaitClose` unregister listener khi Flow collection bị cancel, tránh đọc sensor không cần thiết.
5. `SENSOR_DELAY_GAME` là **mức tốc độ yêu cầu**, không phải bảo đảm khoảng thời gian hoặc Hz cố định.
6. `trySend` có thể thất bại nếu downstream chậm/đã đóng; production cần chính sách buffer/drop/metrics rõ, không nghĩ mọi sample đều đã được xử lý.

**Kết nối lifecycle:** nếu màn hình chỉ đo khi đang hiển thị, collect Flow bên trong scope `repeatOnLifecycle(Lifecycle.State.STARTED)`; khi STOPPED, collection bị cancel và adapter unregister. Không đặt một collection vô hạn chỉ trong `LaunchedEffect(Unit)` nếu nghiệp vụ phải ngừng khi màn hình nền.

### 7.3. Ví dụ thu thập theo lifecycle

~~~kotlin
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.LifecycleOwner
import androidx.lifecycle.lifecycleScope
import androidx.lifecycle.repeatOnLifecycle
import kotlinx.coroutines.launch

fun LifecycleOwner.collectWhileVisible(
    source: AccelSource,
    onReading: (AccelReading) -> Unit
) {
    lifecycleScope.launch {
        repeatOnLifecycle(Lifecycle.State.STARTED) {
            source.readings().collect { reading ->
                onReading(reading)
            }
        }
    }
}
~~~

Đây là helper minh họa cho một owner được tạo **một lần theo lifecycle**, không phải lời khuyên gọi nó mỗi lần Composable recompose. Nếu gọi nhiều lần, sẽ tạo nhiều collectors/listeners và tốn pin. Trong ứng dụng Compose, ViewModel hoặc lifecycle-aware collector cần có **owner và start/stop policy rõ ràng**.

### 7.4. Kiểm tra sampling rate thực, không chỉ requested rate

Ví dụ muốn khoảng 20 ms/sensor event:

~~~text
Requested:       50 Hz (~20 ms/sample)
Observed dt (ms):18.4, 21.1, 19.9, 33.2, 7.3, ...
~~~

Giá trị thực phụ thuộc sensor model, batching, OS scheduler, tải máy và policy. Trên Android 12+ có những hạn chế tốc độ cho một số motion/position sensors theo target/API và quyền sampling; **không tự suy cần quyền high-rate** khi app chỉ đo 25–50 Hz. Khi thực sự cần tốc độ cao, kiểm tra chính sách `HIGH_SAMPLING_RATE_SENSORS` và API hiện hành.

### 7.5. Trục và hướng màn hình

Sensor event báo giá trị theo **device coordinate frame**, không nhất thiết đổi trục theo activity orientation. Nếu UI xoay portrait → landscape mà thuật toán cần hướng thế giới, phải thực hiện phép biến đổi trục rõ ràng và test. Không chữa lỗi bằng cách hoán đổi x/y theo “cảm giác” trên một điện thoại.

## 8. Android: FakeAccelSource và test thuật toán không phụ thuộc máy thật

### 8.1. Fake source phát trace xác định

~~~kotlin
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.flow

class ScriptedAccelSource(
    private val events: List<AccelReading>
) : AccelSource {
    override fun readings(): Flow<AccelReading> = flow {
        for (event in events) emit(event)
    }
}

fun stationaryTrace50Hz(): List<AccelReading> =
    (0 until 50).map { index ->
        AccelReading.Sample(
            AccelSample(
                timestampNs = index * 20_000_000L,
                xMs2 = 0f,
                yMs2 = 0f,
                zMs2 = 9.81f,
                synthetic = true
            )
        )
    }
~~~

Trace này **không tự tạo độ trễ thời gian thực**: 50 events có thể phát rất nhanh. Đó là ưu điểm cho unit test; nếu thuật toán cần timer/debounce, bơm **fake clock hoặc scheduler riêng**, không dùng `Thread.sleep`.

### 8.2. Thuật toán đơn giản: phát hiện mẫu bất thường

Giả sử nghiệp vụ yêu cầu tính độ lớn acceleration:

\[
|a| = \sqrt{x^2 + y^2 + z^2}
\]

Với raw accelerometer ở trạng thái đứng yên, \(|a|\) có thể gần \(9.81 \text{ m/s}^2\), không gần 0. Một phép kiểm tra test-only cho độ lệch so với độ lớn trọng lực:

\[
d = \big||a| - 9.80665\big|
\]

**Công thức này không phải thuật toán chuẩn đo độ rung công nghiệp**: gia tốc tổng có thể thay đổi do chuyển động và hướng, còn rung động cần lấy mẫu, lọc và phân tích phù hợp. Nó chỉ minh họa xử lý một stream có đơn vị rõ.

~~~kotlin
import kotlin.math.abs
import kotlin.math.sqrt

fun deviationFromGravityMs2(s: AccelSample): Double {
    val x = s.xMs2.toDouble()
    val y = s.yMs2.toDouble()
    val z = s.zMs2.toDouble()
    val magnitude = sqrt(x * x + y * y + z * z)
    return abs(magnitude - 9.80665)
}
~~~

Khi dùng test thật, cần đánh giá NaN/Infinity, sensor saturation và outliers. Đo gia tốc rung **không thể suy ra trực tiếp mức hỏng máy** chỉ từ số d này.

### 8.3. Test trace đứng yên

~~~kotlin
import kotlinx.coroutines.flow.filterIsInstance
import kotlinx.coroutines.flow.map
import kotlinx.coroutines.flow.toList
import kotlinx.coroutines.runBlocking
import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertTrue

class ScriptedAccelSourceTest {
    @Test
    fun stationaryTraceContains50ValidSamples() = runBlocking {
        val source = ScriptedAccelSource(stationaryTrace50Hz())
        val samples = source.readings()
            .filterIsInstance<AccelReading.Sample>()
            .map { it.value }
            .toList()

        assertEquals(50, samples.size)
        assertTrue(samples.all { it.synthetic })
        assertTrue(samples.zipWithNext().all { (a, b) ->
            b.timestampNs > a.timestampNs
        })
        assertTrue(samples.all {
            deviationFromGravityMs2(it) < 0.01
        })
    }
}
~~~

Đây là test **thuật toán và test double**, không chạy SensorManager. Thêm test thứ hai có `Unavailable` và sample không hợp lệ để chứng minh reducer/UI không bị kẹt khi thiếu sensor.

### 8.4. Test timestamp trùng hoặc out-of-order

~~~text
Events:
  100,000,000 ns -> sample A
  120,000,000 ns -> sample B
  120,000,000 ns -> sample B duplicate
  110,000,000 ns -> sample C đến muộn
  140,000,000 ns -> sample D

Desired policy (example):
  count valid unique/in-order samples = 3
  drop/mark duplicate = 1
  drop/mark late = 1
  never produce negative dt
~~~

**Một test không thể tự chọn policy thay product**. Nếu ứng dụng cần buffering và reorder trong một cửa sổ 100 ms, có thể giữ C và sắp lại; khi đó kết quả khác. Điểm cần kiểm chứng là **policy được định nghĩa rõ và kết quả lặp lại được**.

### 8.5. Bơm lỗi đăng ký và lifecycle

Các fake events nên có:

- `Unavailable` lúc bắt đầu.
- Một chuỗi Sample rồi stream đóng bất thường.
- Pause/resume và “khởi tạo listener mới”.
- Event đến muộn sau khi user đóng màn hình.
- Nhiều collector không mong muốn.

Với phần framework, dùng Android integration/instrumented test và thiết bị ảo/thật để kiểm tra **register/unregister thật**. Pure fake test không biết Android SensorManager có được khởi tạo hai lần hay không.

## 9. iOS: Core Motion thật và hợp đồng nguồn sự kiện Swift

### 9.1. Core Motion có những nguồn dữ liệu khác nhau

- `CMMotionManager` cung cấp **raw accelerometer**, gyro, magnetometer và device motion khi thiết bị hỗ trợ.
- `CMAccelerometerData.acceleration` là **theo đơn vị g**, không phải m/s².
- `CMDeviceMotion.userAcceleration` là dữ liệu đã xử lý liên quan đến gia tốc người dùng gây ra; cần biết frame/reference và giới hạn sensor fusion.
- Tần suất thực **phụ thuộc phần cứng và hệ thống**, không được giả định đạt chính xác giá trị `accelerometerUpdateInterval`.
- Phải gọi các stop methods khi không còn sử dụng; không tạo nhiều `CMMotionManager` vô tội vạ trong các SwiftUI Views.

### 9.2. Hợp đồng Swift thuần và fake source

~~~swift
import Foundation

struct AccelerationSample: Sendable {
    let timestampSeconds: TimeInterval
    let xMs2: Double
    let yMs2: Double
    let zMs2: Double
    let isSynthetic: Bool
}

enum AccelerationUpdate: Sendable {
    case sample(AccelerationSample)
    case unavailable
    case failed(String)
}

protocol AccelerationProviding {
    func start(onUpdate: @escaping (AccelerationUpdate) -> Void)
    func stop()
}

final class FakeAccelerationProvider: AccelerationProviding {
    private let scripted: [AccelerationUpdate]

    init(scripted: [AccelerationUpdate]) {
        self.scripted = scripted
    }

    func start(
        onUpdate: @escaping (AccelerationUpdate) -> Void
    ) {
        for event in scripted {
            onUpdate(event)
        }
    }

    func stop() {}
}
~~~

Fake này phục vụ unit test đồng bộ. Với Swift strict concurrency, khi chuyển callbacks giữa threads/actors, cần thiết kế `Sendable`/isolation và serialized delivery phù hợp; ví dụ không tự hứa callbacks luôn chạy trên main thread.

### 9.3. Adapter Core Motion minh họa

~~~swift
import Foundation
import CoreMotion

final class CoreMotionAccelerationProvider:
    AccelerationProviding {

    private let motion = CMMotionManager()
    private let gravityMs2 = 9.80665

    func start(
        onUpdate: @escaping (AccelerationUpdate) -> Void
    ) {
        guard motion.isAccelerometerAvailable else {
            onUpdate(.unavailable)
            return
        }
        motion.accelerometerUpdateInterval = 1.0 / 25.0
        motion.startAccelerometerUpdates(
            to: OperationQueue.main
        ) { [weak self] data, error in
            guard let self else { return }
            if let error {
                onUpdate(.failed(
                    String(describing: type(of: error))
                ))
                return
            }
            guard let data else { return }
            onUpdate(.sample(AccelerationSample(
                timestampSeconds: data.timestamp,
                xMs2: data.acceleration.x * self.gravityMs2,
                yMs2: data.acceleration.y * self.gravityMs2,
                zMs2: data.acceleration.z * self.gravityMs2,
                isSynthetic: false
            )))
        }
    }

    func stop() {
        motion.stopAccelerometerUpdates()
    }
}
~~~

Đây là adapter minh họa cho **một nguồn acceleration tại một thời điểm**. Trong app thật:

- Có một owner/quản lý lifecycle rõ; không tạo adapter mới trong mọi lần SwiftUI `body` được đánh giá.
- Cần xử lý `start` bị gọi khi đã active, `stop` trước khi start, error classification và callback sau khi dừng.
- Nếu code sử dụng strict concurrency trên Swift mới, điều chỉnh isolation/`@MainActor`/callback bridging cho compiler và model executor hiện hành; tránh truyền object không Sendable qua actor.
- Không đưa raw dữ liệu người dùng vào `String(describing: error)` nếu log ra ngoài.

### 9.4. Kiểm tra đơn vị khác nhau trên hai nền tảng

Giả sử thiết bị đứng yên và raw acceleration theo trục z:

~~~text
Android raw z ≈ 9.81 m/s²
iOS raw z     ≈ 1.0 g
Canonical z   ≈ 9.80665 m/s² (sau chuyển đổi)
~~~

Một unit test chung nên xác minh adapter chuyển đổi đúng, **không so sánh trực tiếp hai raw values**.

### 9.5. Test trên iPhone thật bắt buộc nếu kết luận về motion

Ứng dụng iOS Simulator không tái tạo đáng tin cậy mọi sensor và đặc tính vật lý. Để nghiệm thu:

1. Ghi model iPhone, iOS, bản build, mức pin.
2. Kiểm tra `isAccelerometerAvailable`/API liên quan.
3. Đo ở trạng thái nằm yên với ít nhất hai hướng cầm.
4. Tạo chuyển động có kiểm soát, **không dùng lực gây nguy hiểm cho thiết bị**.
5. Ghi phân bố dt, noise, gia tốc cực trị, số callback bị bỏ.
6. Đưa app background/foreground rồi kiểm tra subscription theo policy.

Nếu không có iPhone thật, báo **NOT VERIFIED ON HARDWARE** thay vì “đã test iOS motion”.

## 10. Android Emulator: mô phỏng vị trí, motion và một số sự kiện phần cứng

Android Emulator cung cấp **Extended Controls** và **emulator console** để thay đổi một số đầu vào mà không cần thiết bị thật. Những công cụ này rất phù hợp cho test thuật toán, luồng quyền và UI trên nhiều phiên bản Android.

### 10.1. Các bảng Extended Controls cần biết

| Nhóm | Ví dụ có thể mô phỏng theo AVD/phiên bản | Test phù hợp |
| --- | --- | --- |
| **Location** | Điểm cố định, routes; nhập GPX/KML nếu tính năng được hỗ trợ | Marker, hành trình, geofence logic |
| **Virtual sensors** | Accelerometer và additional sensors do AVD hỗ trợ | Đổi hướng/trục, event stream, UI phản ứng |
| **Camera** | Nguồn camera mô phỏng/scene hoặc host camera theo cấu hình | UI camera, QR fixture trong điều kiện mô phỏng |
| **Battery** | Trạng thái sạc, mức pin hoặc thông tin battery mô phỏng | Chế độ ứng dụng khi pin thấp |
| **Fingerprint** | Sinh sự kiện xác thực trong emulator có hỗ trợ | Success/failure path của integration |
| **Cellular/network** | Một số trạng thái và mức chất lượng kết nối | Offline fallback, reconnect, timeout handling |

**Các chức năng trên không có mặt giống nhau ở mọi Android Emulator/AVD/API level.** Cần ghi rõ Android Emulator version, AVD/system image, device profile và khả năng được bật. Không dùng nút Virtual Sensors như bằng chứng phần cứng có gyroscope thật.

### 10.2. Mô phỏng vị trí bằng Extended Controls

Quy trình:

1. Khởi động AVD phù hợp và chạy app.
2. Mở **Extended Controls → Location**.
3. Chọn **Single points** để đặt một tọa độ hoặc **Routes** để mô phỏng hành trình; một số phiên bản hỗ trợ nhập GPX/KML.
4. Chạy test app đọc location, ghi location permission state và timestamp.
5. Đổi điểm/route, kiểm tra marker và hành vi khi không có fix/permission.

Ví dụ dữ liệu test:

~~~text
Point A: latitude=10.000000, longitude=106.000000
Point B: latitude=10.001000, longitude=106.002000
Expected app behavior:
  - Nhận vị trí đúng trật tự sau injection khi framework cung cấp
  - Không đảo lat/lon
  - Route vẽ lại khi có location update hợp lệ
  - Không coi location là thật trong dữ liệu test công khai
~~~

Điểm A và B là tọa độ tổng hợp dùng để kiểm tra định dạng, không phải một hành trình đã đo trên đường. Khoảng cách trong app nên được tính bằng thuật toán geodesic, không lấy độ chênh kinh độ nhân hằng số duy nhất cho mọi vĩ độ.

### 10.3. Mô phỏng qua emulator console

Console của Android Emulator **khác `adb shell`**. Một phiên làm việc có thể:

~~~text
Host terminal:
  telnet localhost 5554

Emulator console:
  auth <your-local-emulator-console-token>
  sensor status
  sensor get acceleration
  sensor set acceleration 0.0:0.0:9.81
  geo fix 106.000000 10.000000
  quit
~~~

**Chi tiết rất dễ sai:** lệnh console `geo fix` dùng thứ tự **longitude latitude**; nhiều API định vị khác dùng **latitude longitude**. Ví dụ trên cố ý đưa `106.000000` trước `10.000000`. Console port `5554` chỉ là ví dụ; dùng port của AVD đang chạy. Console cần xác thực bằng token cục bộ; **không đưa token đó vào log hoặc tài liệu chia sẻ**.

Lệnh `sensor set` thay đổi giá trị **virtual sensor** (khi AVD hỗ trợ); nó không trực tiếp thao tác một cảm biến vật lý nào trên máy tính host. Kiểm tra `sensor status`/`sensor get` trước khi gửi lệnh để biết loại sensor khả dụng.

### 10.4. Không nhầm console với ADB

| Công cụ | Vai trò |
| --- | --- |
| `adb devices` | Liệt kê thiết bị/emulator đang kết nối |
| `adb shell am force-stop package` | Kết thúc app process theo semantics force-stop |
| Android Emulator console `geo fix` | Đưa tọa độ GPS mô phỏng |
| Android Emulator console `sensor set` | Điều chỉnh một virtual sensor |
| Extended Controls | Giao diện điều chỉnh location, sensors, battery... |
| Android instrumentation/UI tests | Khởi chạy app/test logic tương tác với framework |

Không đưa `sensor set` trực tiếp vào `adb shell` rồi kỳ vọng nó hoạt động như console command. Nếu cần tự động hóa, hãy dùng phương thức emulator console/test API được hỗ trợ, tránh hardcode cổng/credentials của mọi developer machine.

### 10.5. Các ca kiểm thử rất hợp với Android Emulator

- Location được cập nhật ở route đơn giản.
- Location permission Denied/Granted và fallback sang nhập địa chỉ.
- Thay đổi virtual orientation khi UI đang hiển thị giá trị sensor.
- Activity recreation và process lifecycle UI.
- Có/không có nguồn camera mô phỏng, QR fixture qua ảnh test.
- Mất kết nối và queue ngoại tuyến sau reconnect.
- Xác thực sinh trắc học thành công/thất bại trong nhánh emulator hỗ trợ.

### 10.6. Các kết luận không được rút ra từ emulator

- “GPS luôn chính xác dưới 3 mét ngoài trời.”
- “Bluetooth LE connection luôn ổn định sau 10 phút cạnh máy rung.”
- “Camera quét QR trong ánh sáng 30 lux.”
- “Pin tiêu hao đúng 2% mỗi giờ.”
- “Một sensor vật lý có timestamp jitter bằng không.”

Các mệnh đề đó cần điều kiện đo thực tế và thiết bị phù hợp.

## 11. Xcode Simulator: vị trí giả, GPX và UI tests

Apple hỗ trợ **simulated location** để làm test Core Location/MapKit lặp lại được. Simulator không sao chép đầy đủ hiệu năng và đặc tính phần cứng của iPhone/iPad; kiểm chứng tính năng hardware quan trọng phải chạy trên máy thật.

### 11.1. Đặt vị trí giả trong Xcode

Với một app đang chạy dưới Xcode:

1. Chọn simulator phù hợp và chạy app.
2. Sử dụng **Debug → Simulate Location** hoặc cấu hình **Test Plan → Configuration → Simulated Location** theo phiên bản Xcode.
3. Chọn vị trí cố định hoặc một file GPX.
4. Dùng test data không mang vị trí thật của người dùng.
5. Quan sát quyền location, quá trình fetch, map camera và state khi location cập nhật.

**Lưu ý quan trọng từ Apple:** simulated location cấu hình cho **test bundle** không tự động áp dụng cho app ở một process khác trong **UI automation test**. Với UI test, dùng phương thức mô phỏng ở cấp `XCUIDevice`/UI automation thay vì giả định test plan của unit test sẽ đổi location cho app đang được UI test điều khiển.

### 11.2. GPX route mẫu để kiểm thử

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<gpx version="1.1" creator="FieldInspection-QA"
     xmlns="http://www.topografix.com/GPX/1/1">
  <trk>
    <name>QA synthetic route</name>
    <trkseg>
      <trkpt lat="10.000000" lon="106.000000">
        <ele>10.0</ele>
      </trkpt>
      <trkpt lat="10.001000" lon="106.001000">
        <ele>10.0</ele>
      </trkpt>
      <trkpt lat="10.002000" lon="106.002000">
        <ele>10.0</ele>
      </trkpt>
    </trkseg>
  </trk>
</gpx>
~~~

Ví dụ minh họa file format GPX, không nhất thiết mô tả **timing** như bạn muốn. Khi test tốc độ, thời gian hoặc độ cao, cần khai báo đúng GPX waypoint timestamps/route settings và xác minh cách phiên bản Xcode hiện hành replay. **Không tự suy tốc độ thật** chỉ từ ba điểm không có thời gian.

### 11.3. Unit test location bằng CLLocationCoordinate2D

Đối với thuật toán tính distance/bounds, không cần gọi Core Location thật:

~~~swift
import CoreLocation

let a = CLLocationCoordinate2D(
    latitude: 10.000000,
    longitude: 106.000000
)
let b = CLLocationCoordinate2D(
    latitude: 10.001000,
    longitude: 106.002000
)

let distance = CLLocation(
    latitude: a.latitude,
    longitude: a.longitude
).distance(from: CLLocation(
    latitude: b.latitude,
    longitude: b.longitude
))
~~~

Đây là phép tính trên **giá trị giả**, phù hợp kiểm tra logic/units. Nó **không chứng minh GPS của thiết bị đo được hai điểm với sai số nào**.

### 11.4. UI automation có thể đặt proxy location

Theo API UI automation được Apple mô tả:

~~~swift
import XCTest
import CoreLocation

final class LocationUITests: XCTestCase {
    func testMapAtSyntheticPoint() {
        XCUIDevice.shared.location = XCUILocation(
            location: CLLocation(
                latitude: 10.000000,
                longitude: 106.000000
            )
        )

        let app = XCUIApplication()
        app.launch()
        // Assert map marker, permission UX hoặc
        // một accessible label theo app test contract.
    }
}
~~~

Trong dự án thực, xác minh deployment/Xcode UI testing API được hỗ trợ và reset proxy location giữa tests. Nếu muốn test permission prompt, phải cô lập app permission state giữa test runs; đừng kỳ vọng hệ thống luôn hiện prompt lần hai khi user đã quyết định.

### 11.5. iOS Simulator không thay thế motion/BLE/NFC thật

Ngay cả khi một simulator cho phép nhập vị trí hoặc xoay thiết bị ảo, **đừng suy ra** nó có accelerometer noise, BLE RF, NFC field, camera focus và battery consumption của máy thật. Một số APIs có thể báo unavailable, cung cấp giá trị giả hoặc khác theo version.

Các tình huống này cần:

- Pure fake test cho logic/state transitions.
- Simulator test cho UI/navigation/permission flows nếu API hỗ trợ.
- **iPhone/iPad thực** cho hardware integration/quality.

### 11.6. Không dùng vị trí giả để tuyên bố người dùng đã ở đó

Khi app có audit trail/phiếu hiện trường, các bản ghi tạo bởi simulation phải được gắn **test account/test environment**. Không để dữ liệu GPX test bị đồng bộ vào hệ thống sản xuất như **GPS evidence** của một chuyến công tác.

## 12. Location: thử vị trí giả trước, đo sai số thật sau

### 12.1. Bốn chiều cần đo

1. **Permission**: chưa hỏi, Allow, Deny, Approximate/Reduced Accuracy, Revoke.
2. **Availability**: GPS chưa có fix, location service tắt, indoor, mất mạng.
3. **Freshness**: vị trí cũ trong cache, callback chậm, timestamp sai.
4. **Accuracy và latency**: horizontal accuracy được báo, độ lệch so với reference, time to first fix theo điều kiện.

**GPS accuracy metadata không phải sự thật tuyệt đối.** Cần so với reference đáng tin và ghi điều kiện để đánh giá đúng.

### 12.2. Không coi lastKnownLocation là “vị trí hiện tại”

Ví dụ:

~~~text
Now:              09:00:00
Cached location:   08:25:00
Age:              35 minutes
App needs:        location within last 60 seconds
~~~

Nếu app dùng một cached fix cũ 35 phút để gắn “vị trí hiện tại”, dữ liệu phiếu sai dù latitude/longitude hợp lệ. Test cần assert **age threshold/fallback** theo policy, và hiển thị **“Không có vị trí đủ mới”** nếu cần.

### 12.3. Kiểm thử quyền giảm độ chính xác

Trên các OS hỗ trợ approximate/reduced-accuracy location, app phải không giả định mọi Allow đều là precise. Test:

- Allow approximate → chức năng nào vẫn chạy?
- Precise denied → có fallback chấp nhận được không?
- Revoke khi app đang đọc → subscription/UX đổi thế nào?
- App resume sau Settings → có kiểm tra permission mới?

**Không tự bật background location để bù cho người dùng chỉ cấp approximate**.

### 12.4. Kiểm thử tốc độ chuyển động có kiểm soát

Một GPX route có thể giúp thử:

~~~text
Location A t=0 s
Location B t=10 s
Location C t=20 s
~~~

Trong unit test, xử lý timestamp cụ thể để tính speed/ETA. Trên emulator/simulator, replay rate có thể khác cài đặt/phiên bản; đo các timestamps thực sự tới app. Trên máy thật, kiểm tra thêm multipath, tunnel, signal loss và accuracy.

### 12.5. Vị trí là dữ liệu nhạy cảm theo hoàn cảnh

- Không ghi raw location trace người dùng thật vào test fixture chia sẻ công khai.
- Không tự gửi GPS chính xác cho crash/analytics SDK.
- Có policy retention, quyền truy cập và xóa dữ liệu.
- Khi cần demo, dùng synthetic coordinates hoặc vùng test được phép.
- Không giữ GPS tracking nền khi chức năng chỉ cần một phép đo foreground.

## 13. Motion: kiểm thử nhiễu, tần suất, orientation và sensor fusion

### 13.1. Trace có ích hơn một mẫu đơn

Một mẫu `(0, 0, 9.81)` chứng minh code đọc được giá trị, nhưng không chứng minh thuật toán thời gian. Cần ít nhất:

~~~text
Tĩnh:          độ lệch nhỏ, noise tự nhiên
Chuyển động:   có thay đổi trục/biên độ
Gián đoạn:     dropouts / batch delivery
Xoay máy:      device frame thay đổi
Nhiễu từ:      nếu dùng magnetic heading
Saturate:      mẫu cực trị/bất thường
Background:    callbacks dừng/tiếp tục theo policy
~~~

### 13.2. Quy trình test bằng máy thật

1. Gắn máy cố định an toàn, ghi orientation và model.
2. Đọc ít nhất một khoảng mẫu đủ đại diện; không sử dụng một số đo duy nhất.
3. Tính thống kê `dt`, min/max/percentiles và missing rates.
4. Xoay máy 90° hoặc thay đổi hướng có kiểm soát.
5. Thử chuyển động nhẹ có thể lặp lại, không thả rơi thiết bị.
6. Chạy khi pin thấp/thermal state khác nếu product có yêu cầu.
7. Lặp trên ít nhất một mẫu máy khác có sensor/vendor khác.

### 13.3. Độ lệch và rung thực không hoàn toàn lặp lại

Hai lần lắc tay không tạo dữ liệu giống hệt từng sample. Đặt assertion theo **thống kê và ngưỡng có cơ sở**, không yêu cầu mảng giá trị giống nhau tuyệt đối. Nếu cần hiệu chuẩn, dùng thiết bị đo/reference phù hợp và ghi calibration procedure.

### 13.4. Tần suất lấy mẫu không là tần suất thuật toán UI

Ví dụ sensor 100 Hz nhưng UI chỉ cần cập nhật 10 Hz:

~~~text
Sensor stream:  ~100 events/s
Reducer:        nhận, validate, aggregate
UI:             hiển thị snapshot 10 lần/s
Storage:        batch/flush theo policy
~~~

Tránh recompose/redraw toàn UI cho mọi sample khi không cần. Đồng thời đừng drop samples trước thuật toán nếu nghiệp vụ cần waveform thật; tách **signal-processing rate** và **presentation rate**.

### 13.5. Kiểm thử lọc số liệu

Nếu dùng low-pass filter:

\[
y_t=\alpha x_t+(1-\alpha)y_{t-1}
\]

Hãy test:

- Input hằng → output tiến tới input.
- Step change → output không nhảy sai.
- NaN/Infinity → policy xử lý rõ.
- Mẫu thiếu/timestamp không đều → dùng đúng thời gian thực thay vì giả tất cả `dt` bằng nhau.
- Reset/stop/resume → filter state có được giữ hay reset có chủ đích?

Hệ số \(\alpha\) nên được chọn theo nhu cầu và sampling interval, không copy một số từ demo rồi coi đó là bộ lọc đã hiệu chuẩn.

## 14. Camera và QR: test ảnh fixture trước, test quang học thật sau

### 14.1. Tách pipeline xử lý QR

~~~mermaid
flowchart LR
    CAM["Camera hardware/CameraX/AVFoundation"] --> FRAME["Frame + orientation + timestamp"]
    FIX["Test image fixture"] --> PARSER["QR decoder adapter"]
    FRAME --> PARSER
    PARSER --> VALID["Validate payload + deduplicate"]
    VALID --> UI["UI: found / invalid / retry"]
    VALID --> DB["Save chosen equipment ID"]
~~~

Trong test thuần thuật toán, đưa ảnh cố định hoặc chuỗi QR decode result vào decoder/validator. Trên emulator/simulator, kiểm tra vòng đời camera, permission, UI overlay khi nguồn camera mô phỏng hỗ trợ. Trên máy thật, kiểm tra **tự lấy nét, exposure, motion blur, phản chiếu, camera orientation và độ phân giải**.

### 14.2. Bộ ảnh fixture nên đa dạng

| Fixture | Kỳ vọng |
| --- | --- |
| QR rõ, tương phản tốt, nền trắng | Decode đúng một ID |
| QR bị xoay 90° | Xử lý orientation hoặc báo không đọc được có lý do |
| QR ở góc khung hình | Detection không giả định luôn ở trung tâm |
| Ảnh quá tối | Không crash/không ra ID giả; hướng dẫn tăng sáng |
| QR một phần ngoài khung | Không phát kết quả sai |
| Hai QR cùng xuất hiện | Có chính sách chọn/hiển thị cho người dùng |
| QR có Unicode/ký tự đặc biệt | Decoder/parser kiểm tra định dạng và length |
| QR chứa URL không tin cậy | Không tự mở URL hoặc chạy code từ nội dung |
| Frame liên tiếp đọc cùng một QR | Chỉ tạo một business event nếu scan session yêu cầu |
| QR hợp lệ nhưng ID không tồn tại | Cho nhập/sửa và báo rõ, không tạo thiết bị giả |

**Bảo mật:** QR là dữ liệu đầu vào **không đáng tin cậy**. Không dùng kết quả scan làm đường dẫn tệp, SQL string hay command mà không validate; một QR không tự là chứng minh quyền truy cập thiết bị.

### 14.3. Máy thật cần ma trận môi trường

Ví dụ ít nhất hai model máy, thử:

- Ánh sáng tốt, yếu, chói; ngược sáng.
- Mã in trên giấy cong, kim loại phản chiếu hoặc màn hình điện tử.
- Kích thước mã/distance khác nhau.
- Camera sau/camera trước nếu app hỗ trợ.
- Portrait/landscape và thay đổi orientation giữa lúc scan.
- App background rồi quay lại khi camera session đang mở.
- User từ chối camera; Settings thu hồi permission giữa hai lần sử dụng.
- Camera đang bị app khác chiếm hoặc bị enterprise policy chặn.

Chỉ công bố chỉ tiêu “thời gian scan trung vị/p95” sau khi định nghĩa **tập ảnh, ánh sáng, khoảng cách, số mẫu và loại thiết bị**.

### 14.4. Không coi emulator camera là camera thật

Một khung hình giả có thể có nét sắc hoàn hảo và không bị rung. **PASS trên emulator chứng minh pipeline với source giả**, không chứng minh autofocus, thermal throttling hay ống kính thật. Nếu dùng QR trong giao dịch quan trọng, phải có kiểm tra chất lượng trên hardware.

### 14.5. Tránh giữ camera khi không dùng

Trên Android (CameraX) và iOS (AVFoundation), đóng/ngắt camera session theo lifecycle khi không còn cần; khi user mở màn QR lần hai, phải kiểm tra camera có được khởi tạo lại. **Hai preview cùng giữ camera** có thể gây lỗi hoặc tăng pin, trong khi UI vẫn tưởng scanner hoạt động.

## 15. Bluetooth Low Energy: giả kết nối để test logic, dùng thiết bị thật để test radio

### 15.1. Những gì BLE cần test

~~~text
Adapter availability:
  absent / powered off / ready / unauthorized

Discovery:
  peripheral found / no device / duplicate discovery / timeout

Connection:
  connecting / connected / disconnected / reconnecting / failed

GATT:
  services discovered / characteristic unavailable
  read / write / notify / MTU handling / stale callback

Environment:
  distance / interference / obstacle / device sleep / battery
~~~

**Không lấy RSSI làm phép đo khoảng cách chính xác** nếu không có mô hình/hiệu chuẩn phù hợp. RSSI phụ thuộc orientation, vật cản, công suất phát, radio và môi trường; `-65 dBm` không tự đồng nghĩa “cách 2 m”.

### 15.2. Mã hóa các sự kiện BLE dưới dạng contract

~~~kotlin
sealed interface BleObservation {
    data object NotSupported : BleObservation
    data object PoweredOff : BleObservation
    data object PermissionDenied : BleObservation
    data object Scanning : BleObservation
    data class Found(
        val peripheralId: String,
        val rssiDbm: Int
    ) : BleObservation
    data class Connected(
        val peripheralId: String
    ) : BleObservation
    data class Disconnected(
        val peripheralId: String,
        val recoverable: Boolean
    ) : BleObservation
    data class GattError(
        val category: String
    ) : BleObservation
}
~~~

Mẫu này không biểu diễn mọi loại GATT error/permission; đủ để minh họa **logic UI/retry không phụ thuộc điện thoại và peripheral thật**.

### 15.3. Trace fake BLE cần có

~~~text
t=0 ms:     Scanning
t=300 ms:   Found(TEST-SENSOR-01, RSSI=-72 dBm)
t=450 ms:   Found(TEST-SENSOR-01, RSSI=-68 dBm)
t=700 ms:   Connected(TEST-SENSOR-01)
t=1500 ms:  Disconnected(TEST-SENSOR-01, recoverable=true)
t=2200 ms:  Connected(TEST-SENSOR-01)
~~~

Assertions:

- Hai lần Found cùng ID không tạo **hai thiết bị trong danh sách**.
- User chọn thiết bị TEST-SENSOR-01, UI không nhảy sang một ID khác do RSSI thay đổi.
- Disconnect có đường reconnect/stop theo policy.
- Callback từ kết nối cũ không ghi đè phiên mới.
- Nếu peripheral gửi dữ liệu, thực hiện **protocol validation/checksum/sequence** theo thiết kế thiết bị.

### 15.4. Android và iOS có permission/state machine riêng

- Android 12+ giới thiệu bộ quyền **Nearby devices/Bluetooth** như `BLUETOOTH_SCAN` và `BLUETOOTH_CONNECT` trong nhiều trường hợp; requirements phụ thuộc target API, mục đích và các quyền/location liên quan. Không copy một bộ quyền chung cho mọi Android version.
- iOS dùng **Core Bluetooth**, Bluetooth authorization state và các quyền/purpose strings tương ứng. Không giả định user đã bật Bluetooth hoặc peripheral có thể scan ngay sau khi tạo `CBCentralManager`.
- Cả hai cần quan tâm **background restrictions** và lifecycle, đặc biệt khi app không còn foreground.

### 15.5. Máy thật và peripheral thật là bắt buộc cho kết luận BLE

Ma trận tối thiểu:

1. Bluetooth bật/tắt trước và trong quá trình scan.
2. Permission chưa hỏi/deny/revoke.
3. Peripheral tắt giữa kết nối; bật lại.
4. Hai peripherals cùng phát, một có tín hiệu yếu.
5. Nhiều advertisements trùng theo thời gian.
6. Thử ở khoảng cách/vật cản khác nhau có kiểm soát.
7. Device sleep, screen lock, app background.
8. Firmware peripheral khác version khi product hỗ trợ.
9. GATT read/notify lúc connection mất.
10. Test thermal/battery sau một phiên scan đủ dài.

Không thể thay bài test này chỉ bằng một simulator chạy ổn hoặc một mock `Connected`.

### 15.6. Vì sao không cố mô phỏng RF tuyệt đối?

BLE có hiện tượng **frequency hopping, interference, multipath, advertising interval, connection interval, packet loss** và power management. Fake trace cho phép kiểm tra thuật toán chịu mất/đến muộn sự kiện, nhưng không tái hiện phân bố thực nếu chưa đo và tạo model. **Kết luận radio reliability cần dữ liệu phần cứng thật**.

## 16. NFC, UWB và thiết bị ngoại vi khác

### 16.1. NFC cần kiểm thử tag thật nếu tính năng dùng tag

Android có nhiều NFC technologies/tag types; iOS Core NFC hỗ trợ một số loại session/tags theo model và capability/entitlement. Không tự khẳng định mọi Android/iPhone đều đọc/ghi mọi tag.

Nên test:

- Thiết bị có/không có phần cứng NFC.
- NFC bật/tắt nếu OS cho phép.
- Tag hợp lệ/sai định dạng.
- Tag ngoài vùng RF hoặc di chuyển quá nhanh.
- Cùng tag được quét nhiều lần.
- Tag read-only, thiếu quyền ghi hoặc format không hỗ trợ.
- Phiên đọc NFC bị user hủy hoặc OS kết thúc.
- Chuyển background trong lúc đang đọc.

**Fake NFC reader** rất tốt để test parser và UI. Nhưng tương tác anten, RF coupling, tag quality phải dùng máy/tag thật.

### 16.2. UWB/nearby ranging không phải tính năng phổ thông

Nếu app dùng UWB hoặc nearby ranging:

- Kiểm tra device capability, entitlement/quyền và framework phiên bản cụ thể.
- Có test cho trường hợp đối tác không hỗ trợ.
- Phân biệt distance/angle estimate với vị trí tuyệt đối.
- Test vật cản, orientation, human body blocking và vùng không có tín hiệu.
- Không thay test định vị vật lý bằng một giá trị khoảng cách giả rồi tuyên bố accuracy đạt chuẩn.

### 16.3. Cảm biến ngoại vi qua USB hoặc thiết bị công nghiệp

Nếu sản phẩm có scanner USB, cảm biến rung qua adapter, serial hoặc thiết bị giao tiếp riêng:

- Ghi model/firmware/protocol version.
- Kiểm tra thiết bị rút nóng, cắm lại, nguồn không đủ, data CRC invalid.
- Thử reconnect khi Activity/scene thay đổi.
- Bảo vệ dữ liệu ngoại tuyến nếu peripheral ngắt giữa bản ghi.
- Đảm bảo permission/driver hỗ trợ trong bản OS thật.

Các test qua fake port kiểm chứng parser/state transitions, nhưng **không chứng minh mức điện áp, driver timing hay hotplug phần cứng**.

## 17. Sinh trắc học: test success/failure path mà không lưu dữ liệu sinh trắc

Các ứng dụng dùng **Android BiometricPrompt** hoặc **iOS LocalAuthentication/LAContext** có thể được hỗ trợ mô phỏng một số kết quả xác thực trong emulator/simulator. Tuy nhiên, **biometric enrollment, lockout, sensor hardware và user interaction thật** còn phụ thuộc thiết bị.

### 17.1. Các trạng thái cần test

~~~text
NotAvailable
NotEnrolled
Allowed
CancelledByUser
FailedAttempt
LockedOut
FallbackToDeviceCredential
Success
AuthenticationError
~~~

Không gom mọi lỗi thành `false`; khi user chủ động Cancel khác với sensor unavailable và hệ thống lockout.

### 17.2. Fake authentication service

~~~swift
enum AuthTestOutcome {
    case success
    case userCancelled
    case notAvailable
    case lockedOut
}

protocol LocalAuthenticationPort {
    func authenticate() async -> AuthTestOutcome
}

struct FakeAuthenticationPort: LocalAuthenticationPort {
    let outcome: AuthTestOutcome

    func authenticate() async -> AuthTestOutcome {
        outcome
    }
}
~~~

Fake giúp unit test UI hiển thị đúng. Trong bản production, adapter thật phải gọi **OS API**, xử lý errors và không tự lưu/so sánh ảnh vân tay hoặc khuôn mặt. **Không bao giờ dùng biến cờ fake để bypass bảo mật trong release build**.

### 17.3. Kiểm thử trên máy thật

- Máy không hỗ trợ biometric.
- Chưa enroll, vừa enroll hoặc đã xóa đăng ký.
- Xác thực thành công/thất bại/hủy.
- Thiết bị khóa, app background, prompt bị interruption.
- Fallback sang passcode/device credential theo UX được phép.
- Nhiều lần thất bại dẫn tới lockout theo chính sách OS.

BiometricPrompt/LAContext báo success là kết quả của **cơ chế OS**, không phải quyền truy cập server tự động; nếu app cần session với backend, phải kết hợp đúng authentication/authorization contract.

## 18. Audio và các nguồn hình ảnh/đo khác

### 18.1. Microphone/audio

Một file WAV fixture có thể test:

- Sample-rate conversion và channel mixing.
- Mức âm lượng threshold, silence detection.
- Encoding/decoding và file persistence.
- Event pipeline khi mic permission denied.

Nhưng thiết bị thật mới chứng minh **mức noise của micro, echo, clipping, AGC, latency, routing qua Bluetooth headset**. Test với thiết bị/audio reference được kiểm soát và không ghi âm người thật nếu chưa có cơ sở/đồng ý phù hợp.

### 18.2. Camera video ngoài QR

Khi quay video hoặc xử lý ảnh:

- Test rotation metadata, cropping và aspect ratio bằng fixture.
- Test camera switching, autofocus, low light và memory áp lực trên máy thật.
- Test permission revoked/một app khác chiếm camera.
- Test thermal/power khi chạy session dài.

Không suy ra camera quality từ hình synthetic sắc nét trong simulator.

### 18.3. Health/fitness sensors

Nếu app dùng dữ liệu sức khỏe, bước chân, nhịp tim hoặc sensors trên wearable, cần xét **permissions/entitlements/health data policies** riêng và khả năng sensor được thiết bị hỗ trợ. Fake events rất hữu ích cho thuật toán, nhưng **không biến ứng dụng thành thiết bị đo lâm sàng**; những kết luận về sức khỏe/độ chính xác đòi validation theo mục đích sử dụng và yêu cầu pháp lý tương ứng.

## 19. Permissions và trạng thái hệ điều hành: không chỉ kiểm tra một lần

### 19.1. Một quyền có thể thay đổi trong lúc app đang chạy

Tình huống:

~~~text
t=0: User cho phép vị trí khi dùng app.
t=1: App nhận một số GPS fixes.
t=2: User rời app, vào Settings và tắt quyền vị trí.
t=3: User mở lại app.
t=4: App tiếp tục tính năng bản đồ.
~~~

**Kỳ vọng đúng:** app kiểm tra authorization state mới ở thời điểm sử dụng/resume, không giữ một Boolean `hasLocationPermission=true` từ trước rồi cố gọi API như vẫn được cấp.

### 19.2. Các nhánh permission cần thử

| Nhánh | Given | Expect |
| --- | --- | --- |
| Never asked | Chưa xin quyền | Chỉ prompt khi có mục đích rõ |
| Granted | User đồng ý | Feature hoạt động trong phạm vi đã cấp |
| Denied | User từ chối | UI fallback, không retry prompt liên tục |
| Revoked | User tắt ở Settings | Phát hiện lại, dừng tác vụ liên quan |
| Limited/approximate | OS cho phạm vi hẹp | Không giả định full access |
| Temporarily unavailable | Sensor/service tạm lỗi | Retry/notification theo loại lỗi, không crash |
| Enterprise restriction | Policy quản lý máy chặn sensor | Hiển thị không khả dụng, không tự bypass |

### 19.3. Permission không thay bản ghi quyền riêng tư

User cấp camera để quét QR không đồng nghĩa app có quyền gửi camera frames cho SDK analytics. User cấp vị trí để hiển thị map không tự cấp quyền tracking ngoài mục đích đó. Các dữ liệu giả trong test phải được **gắn nhãn synthetic** và tránh đưa dữ liệu location thực vào logs không cần thiết.

### 19.4. Test ngay cả khi app không có mạng

Quyền sensor thường độc lập với network, nhưng SDK có thể khởi tạo qua network. Cần phân biệt:

~~~text
Camera works offline?
QR parsed offline?
GPS fix available offline?
BLE can discover nearby devices offline?
Saving offline measurement persists?
Remote upload waits until network?
~~~

Không dùng kết nối mạng thành điều kiện để app được phép lưu một bản ghi đo cục bộ khi nghiệp vụ thực sự hỗ trợ offline-first.

## 20. Vòng đời: listener phải có owner, phép đo phải có trạng thái

### 20.1. Mô hình measurement session

~~~mermaid
stateDiagram-v2
    [*] --> Idle
    Idle --> Preparing: user starts
    Preparing --> Measuring: source available and ready
    Preparing --> Unavailable: missing/denied/failed
    Measuring --> Paused: background or explicit pause
    Paused --> Measuring: resume with permission
    Measuring --> Completing: user stops or duration reached
    Completing --> Saved: local commit succeeded
    Completing --> SaveFailed: database/storage error
    Measuring --> Interrupted: sensor/radio lost
    Interrupted --> Paused: preserve partial sample policy
    Interrupted --> Unavailable: cannot continue
    Saved --> [*]
    SaveFailed --> [*]
    Unavailable --> [*]
~~~

Một phiên đo cần **session ID** để tránh callback đến muộn bị ghép vào phiên mới. Không dùng Activity/SwiftUI View instance làm ID duy nhất nếu muốn tiếp tục/lưu dữ liệu sau process death.

### 20.2. Process death trong phép đo

Nếu cần giữ dữ liệu:

~~~text
Measuring session:
  sessionId = TEST-SESSION-09
  lastCommittedChunk = #12
  currentRAMBuffer = chunk #13 chưa commit
  process killed
~~~

Sau khởi động lại:

- Chunks đã commit trong Room/SwiftData hoặc file bền vững có thể được đọc lại.
- Chunk #13 chưa commit **không được hứa sẽ còn**.
- UI nên hiển thị **“Phép đo bị gián đoạn, đã lưu một phần”** nếu contract cho phép.
- Nếu nghiệp vụ bắt buộc phép đo nguyên vẹn, không tự coi bản partial là Completed.
- Có thể tạo session mới hoặc resume theo policy thiết kế, không nối hai streams không kiểm chứng thời gian một cách mù quáng.

### 20.3. Android: lifecycle và background restrictions

**Đo foreground:** nếu chỉ dùng sensor khi màn hình active, dùng lifecycle-aware registration và unregister ở thời điểm không cần, ví dụ logic tương đương `onResume/onPause` hoặc `repeatOnLifecycle(STARTED)`.

**Đo background:** không mặc định một listener đăng ký ở Activity sẽ tiếp tục khi process bị dừng. Nếu nghiệp vụ thật sự đòi hoạt động nền, cần đánh giá **foreground service restrictions, service type/notification, permissions, power management và chính sách OS hiện hành**. WorkManager dành cho nhiều loại công việc trì hoãn có bảo đảm theo policy, **không là một vòng sensor sampling real-time liên tục**.

### 20.4. iOS: scene phase và suspended app

SwiftUI `scenePhase` có thể hỗ trợ start/stop theo app active/inactive/background. Nhưng iOS có thể suspend/terminate process; không giả định một `Task.sleep` hay `CMMotionManager` callback sẽ chạy mãi khi app nền. Dùng background APIs chỉ khi **use case được OS cho phép** và kiểm thử theo device/OS mục tiêu.

### 20.5. Callback sau stop hoặc phiên mới

~~~text
Session A starts
Sensor callback X được enqueue
Session A stops
Session B starts
Callback X arrives late
~~~

Nếu code gắn X vào B sẽ làm sai dữ liệu. Bảo vệ bằng:

~~~text
onCallback(event, capturedSessionId):
    if capturedSessionId != activeSessionId:
        discard and count as late
    else:
        validate timestamp / append
~~~

Với BLE, dùng thêm **connection attempt/generation** để callback disconnect của lần kết nối cũ không làm hỏng lần mới. Với camera, close preview/session và bỏ frame callback của scan session đã kết thúc.

### 20.6. State restoration không giống phép đo hoàn tất

Nếu sau process death app khôi phục một route **Measuring**, điều đó không có nghĩa sensor còn chạy hoặc toàn bộ samples đã được lưu. Khi mở lại phải **đọc persistent session state**, kiểm tra hardware/permission hiện tại và quyết định resume/new session. **Không dùng state restoration làm bằng chứng commit**.

## 21. Fault injection: kiểm thử lỗi không chờ nó tình cờ xảy ra

### 21.1. Các loại fault đáng mô phỏng

| Fault | Fake input | Kết quả cần kiểm chứng |
| --- | --- | --- |
| Sensor unavailable | Unavailable trước sample đầu | UI có fallback; không tạo session Saved rỗng |
| Permission revoked | PermissionDenied giữa phiên | Dừng đọc, không crash |
| Dropout | Bỏ một số sample | Thuật toán báo quality/gap theo chính sách |
| Duplicate | Lặp timestamp/event ID | Không đếm hai lần |
| Out-of-order | Event t=90 đến sau t=100 | Không tạo elapsed âm |
| Stale GPS | Fix age=35 phút | Không gắn là “current” nếu vượt ngưỡng |
| BLE disconnect | Disconnected khi GATT đang read | Cancel/reconnect/mark invalid an toàn |
| Camera busy | Camera open fail | UI báo đúng, có thể thử lại |
| Disk full | Repository commit ném lỗi | UI không báo Saved |
| Process death | Kill khi chunk chưa commit | Khi reopen chỉ thấy durable chunks |
| Clock change | Wall clock nhảy | Duration dùng monotonic clock |
| Slow consumer | Sensor events nhanh hơn reducer | Buffer/drop policy minh bạch |

### 21.2. Format kịch bản script có version

~~~json
{
  "schemaVersion": 1,
  "scenarioId": "accel-dropout-001",
  "source": "synthetic",
  "unit": "m/s2",
  "events": [
    {"tMs": 0,   "kind": "sample", "v": [0.0, 0.0, 9.81]},
    {"tMs": 20,  "kind": "sample", "v": [0.1, 0.0, 9.78]},
    {"tMs": 40,  "kind": "unavailable"},
    {"tMs": 100, "kind": "sample", "v": [0.0, 0.1, 9.80]},
    {"tMs": 120, "kind": "end"}
  ]
}
~~~

Đây là **test-only JSON**. Không có field nào chứa dữ liệu sensor thật của người dùng. Thông tin `schemaVersion` cho phép thay format sau này mà không vô tình đọc sai fixtures cũ.

### 21.3. Định nghĩa time semantics

`tMs` trong script trên là **thời gian tương đối của kịch bản**, không phải Unix epoch. Fake clock cần có policy:

- Advance time tới thời điểm event.
- Emit event theo thứ tự script hoặc cố ý đảo thứ tự để test.
- Không ngủ thời gian thật trừ khi test integration cần.
- Tách **event timestamp** khỏi **delivery timestamp** để mô phỏng latency.

Ví dụ sensor sample có timestamp=100ms nhưng callback tới reducer lúc=170ms. Thuật toán tính tích phân cần dùng time của sample theo contract, còn telemetry latency cần so receivedAt - event timestamp sau khi cùng clock source.

### 21.4. Không để fake path lọt vào release

- Fake sensors không được kích hoạt bằng query parameter public trong app production khi có hệ quả nghiệp vụ.
- Debug menu/test hooks phải được **compile-time/secure build configuration** tách khỏi release hoặc bảo vệ đúng.
- Đánh dấu `synthetic=true` cho dữ liệu thử, không gửi vào hệ thống đánh giá hiện trường như phép đo thật.
- Nếu QA cần test trên production-like environment, sử dụng tenant/account test được cấp quyền và bộ dữ liệu không nhạy cảm.

## 22. Thiết kế phòng thử và ma trận thiết bị thật

### 22.1. Không có “một chiếc điện thoại đại diện cho tất cả”

Chọn thiết bị theo **đặc điểm**, không chỉ nhãn hiệu:

| Nhóm | Ví dụ đặc điểm | Những gì cần soi |
| --- | --- | --- |
| Android phổ thông | RAM thấp, camera trung bình, sensor thiếu | Null capability, performance, background |
| Android cao cấp | Sensor phong phú, tần suất cao | Sampling, sensor fusion, camera mode |
| Android bản OS cũ còn hỗ trợ | Target/permission behavior khác | Compatibility/permission flows |
| iPhone đời mục tiêu thấp | Khả năng/hiệu năng giới hạn | Core Motion, camera, memory |
| iPhone/iPad mới hơn | Nhiều camera, multi-scene, OS mới | Orientation, concurrency, session |
| Peripheral BLE/NFC | Nhiều firmware/tag types | GATT/tag compatibility |

**Không bịa danh sách model cụ thể** nếu dự án chưa có danh sách OS/device hỗ trợ. Ma trận ở đây là hướng chọn thiết bị; trước release, phải ghi chính xác model, OS, firmware, build.

### 22.2. Một test setup card

~~~text
Test ID:           HW-MOTION-07
App build:         2.3.0-rc1 (test data)
Platform:          Android physical device
Device model:      <recorded by QA>
OS version:        <recorded by QA>
Sensor name/vendor:<from SensorManager>
Session ID:        TEST-SESSION-09
Orientation:       portrait, flat surface
Environment:       stable desk, no deliberate vibration
Target frequency:  requested 50 Hz
Actual frequency:  measured from timestamps
Power condition:   battery >30%, unplugged
Pass criteria:     defined by test owner, not guessed
Artifacts:         redacted summary + anonymized trace
~~~

### 22.3. Reference fixture và hiệu chuẩn

Nếu ứng dụng cần **định lượng vật lý**, có thể cần:

- Mốc vị trí tham chiếu có độ chính xác biết trước.
- Đồng hồ/timestamp reference.
- Thiết bị rung hoặc chuyển động có thông số kiểm soát.
- Bản QR chuẩn có kích thước/độ phản chiếu biết trước.
- BLE radio/peripheral fixture và firmware ghi rõ.
- Thiết bị đo công suất/power profiler phù hợp.

Không ghi “đã hiệu chuẩn” chỉ vì thiết bị được đặt trên bàn hoặc fake sensor trả dữ liệu đẹp.

### 22.4. Reproducibility và privacy

Lưu **fixture, test steps và summary**, nhưng không mặc định giữ toàn bộ raw GPS/ảnh/giọng nói người thật. Nếu cần trace, cần consent/authorization, hạn chế người truy cập, retention policy và redaction. Dữ liệu synthetic có giá trị hơn dữ liệu cá nhân thật cho unit/regression tests.

## 23. Hiệu năng, pin và nhiệt: chỉ số phải đo trên máy thật

### 23.1. Những chi phí không nhìn thấy từ fake source

Một fake Flow phát 1000 events trong vài ms không kích hoạt:

- Cảm biến vật lý lấy mẫu liên tục.
- Radio BLE advertising/scanning và connection.
- Camera image sensor, ISP, autofocus.
- Cơ chế power/thermal throttling của SoC.
- Chi phí OS wakeups, wake locks hoặc callback delivery thực.

Vì vậy chỉ số **pin/nhiệt/sampling reliability** trên máy thật là một phần nghiệm thu riêng.

### 23.2. Các chỉ số đo có ích

| Chỉ số | Cách định nghĩa |
| --- | --- |
| `firstSampleLatency` | Từ user start tới sample hợp lệ đầu tiên |
| `sampleRateObserved` | Số mẫu hợp lệ / khoảng thời gian đo thực |
| `dtP50/dtP95` | Phân bố khoảng cách timestamps |
| `dropoutCount` | Số gaps vượt policy |
| `UIFrameJank` | Jank khi rendering live chart/camera |
| `CPU/Memory` | Mức sử dụng khi đo vs baseline |
| `Battery drain` | Theo phương pháp đo/độ dài test đã chuẩn hóa |
| `Thermal state` | Trạng thái nhiệt và throttling nếu OS expose |
| `BLEReconnectLatency` | Time từ disconnect đến connected ổn định |
| `QRScanTimeP50/P95` | Time to valid decode trên tập điều kiện đã định |

**Không trộn CPU% giữa các OS/model rồi so một cách cơ học**; công cụ, hardware và scheduling khác nhau.

### 23.3. Test baseline và test treatment

Một thiết kế đo pin:

~~~text
Baseline:
  App mở idle, cùng độ sáng/mạng/pin, 30 phút.

Treatment:
  App bật phép đo motion 25 Hz, cùng điều kiện, 30 phút.

Outcome:
  Battery/power difference có uncertainty,
  kèm model/OS và trạng thái nhiệt.
~~~

**30 phút chỉ là ví dụ protocol**, không đủ bảo đảm một phép đo tin cậy trong mọi hoàn cảnh. Dùng power profiler/thiết bị đo và nhiều lần chạy khi cần. Phần trăm pin trên UI có độ phân giải thô, không thay được đo năng lượng chính xác.

### 23.4. Stop nghĩa là không còn tiêu thụ sensor không cần

Sau khi người dùng rời màn đo:

- Không còn listener subscription không cần.
- Không còn vòng poll/Timer/Task.sleep tiếp tục không mục đích.
- Camera session và BLE scan được dừng đúng policy.
- Chart UI không tiếp tục render stream.
- Data buffers được commit hoặc giải phóng an toàn.

Test bằng profiler và log lifecycle; chỉ nhìn màn hình đã đóng **không chứng minh sensor đã dừng**.

### 23.5. Nhiệt có thể đổi kết quả

Một lần scan camera/BLE dài có thể làm máy nóng, giảm hiệu năng hoặc thay chính sách tần suất. Test:

- Cold start vs warm device.
- Dòng sự kiện kéo dài thay vì chỉ 10 giây.
- Background/foreground transitions.
- Battery saver/low-power mode nếu OS/thiết bị hỗ trợ.
- Các môi trường dùng thực (trong giới hạn an toàn).

Không đưa thiết bị vào điều kiện nhiệt nguy hiểm để đạt mục tiêu test.

## 24. Tự động hóa test và thiết kế bằng chứng CI

### 24.1. Tầng nào nên chạy ở đâu?

| Tầng | Môi trường | Tần suất | Điều kiện PASS |
| --- | --- | --- | --- |
| Pure logic/signal-processing | CI runner thông thường | Mỗi PR | Fixture/fake clock deterministic |
| Platform adapter integration | Android instrumentation, iOS unit tests | Mỗi PR hoặc nightly | Adapter/status/permission contracts |
| Emulator/Simulator UI | Device emulator/Simulator runners | CI/nightly | Luồng OS/UI với virtual events |
| Camera/BLE/NFC hardware | Device lab/thiết bị thật | Nightly, release candidate, khi nâng SDK | Test với phần cứng theo ma trận |
| Long-running power/thermal | Device lab có kiểm soát | Theo milestone/release | Đạt budget có phương pháp đo |
| Field UAT | Môi trường sử dụng được cho phép | Trước release lớn | UX/reliability trong điều kiện thật |

Không cần chạy mọi hardware test sau mỗi commit, nhưng cần **gating và cadence** đủ bảo vệ những tính năng có rủi ro vật lý.

### 24.2. Fake clock và test scheduler

Ví dụ một abstraction nhỏ:

~~~kotlin
interface TestableClock {
    fun nowNs(): Long
}

class ManualClock(initialNs: Long = 0) : TestableClock {
    private var current = initialNs

    override fun nowNs(): Long = current

    fun advanceNs(delta: Long) {
        require(delta >= 0)
        current += delta
    }
}
~~~

Manual clock giúp kiểm thử duration/gap/timeout mà không phải chờ thời gian thực. Nếu code đang gọi `delay` hoặc timer của coroutine/Swift concurrency, cần fake/test scheduler tương ứng; **fake clock không tự làm `delay(1000)` chạy nhanh**.

### 24.3. Test data có ID và version

~~~text
fixture ID: ACCEL-V1-OUT_OF_ORDER-003
fixture schema: 1
OS/hardware required: NONE
source: synthetic
expected policy: drop duplicate/late
created by: QA team
reviewed: product/sensor algorithm owner
~~~

Khi algorithm thay đổi, không sửa expected value chỉ để test xanh mà không giải thích thay đổi trong business contract. Test fixture nên có nguồn và mục đích.

### 24.4. Không để một test bị skip âm thầm rồi coi là PASS

Ví dụ device lab thiếu Bluetooth peripheral:

~~~text
TEST HW-BLE-04
Status: NOT_RUN
Reason: Peripheral fixture unavailable
Owner: Mobile QA
Release gate: BLOCKED until test or approved exception
~~~

**NOT_RUN** khác **PASS**. Nếu không thể chạy test hardware mà feature có yêu cầu bắt buộc, cần báo lỗ hổng bằng chứng cho owner, không thay bằng fake test rồi đánh dấu tương đương.

### 24.5. Flaky test cần điều tra nguyên nhân

Một test BLE chỉ pass 7/10 lần có thể là:

- Môi trường RF/ngoại vi chưa ổn định.
- Race trong app.
- Permission prompt state không reset giữa test.
- Timeout không phù hợp.
- Test fixture tranh chấp thiết bị.

Không tăng `Thread.sleep` một cách mù quáng. Ghi traces, xác định nguyên nhân, thêm deterministic controls khi có thể và đo lại trên máy thật. **Quarantine một test** phải có hạn xử lý và không tự xóa release risk.

### 24.6. Công cụ đo không nên đổi hành vi sản phẩm

Debug logging có thể ảnh hưởng frame timing, CPU, battery và sensor callbacks. Với chỉ tiêu performance:

- Đo trên release-like build phù hợp.
- Không log mọi raw sample ở mức nặng làm nghẽn I/O.
- Tách phép đo có instrumentation và phép đo thực tế.
- Nếu cần internal trace, dùng buffer có giới hạn và xóa dữ liệu nhạy cảm.

### 24.7. Bằng chứng cuối mỗi ca

~~~text
Case ID:
Build SHA/version:
Platform/OS:
Hardware model/peripheral firmware:
Fixture/script or environmental condition:
Permissions at start:
Action performed:
Actual sensor events & timings (redacted):
Expected policy:
Measured result:
Pass / Fail / Blocked / NotRun:
Investigation link & owner:
~~~

Chỉ một ảnh chụp màn hình xanh của UI không chứng minh permission, nguồn sensor, timestamp và dữ liệu được lưu đúng.

## 25. Ma trận 80 ca kiểm thử hồi quy

**Cách đọc:** các mã sau là những ca mẫu cần tinh chỉnh theo contract ứng dụng, không phải một bộ tiêu chuẩn chung áp cho tất cả Android/iOS. Những test dùng hardware thật cần được đánh dấu rõ và có thiết bị phù hợp.

### 25.1. Nguồn cảm biến và đơn vị

| Mã | Tình huống | Điều kiện PASS |
| --- | --- | --- |
| DS-01 | Android không có accelerometer | UI báo unavailable, không crash |
| DS-02 | iOS không có Core Motion source cần dùng | Có fallback, không tự tạo sample giả dưới nhãn thật |
| DS-03 | Android raw acceleration đứng yên | Test fixture gần 9.81 m/s², không ép bằng 0 |
| DS-04 | iOS raw g chuyển sang canonical m/s² | Đúng hệ số và đơn vị |
| DS-05 | Gyroscope rad/s | Không nhầm độ/s |
| DS-06 | Đổi portrait/landscape | Không giả định device frame là world frame |
| DS-07 | Mẫu chứa NaN/Infinity từ adapter/fixture | Rejected/handled theo policy, không làm UI vô nghĩa |
| DS-08 | Mẫu timestamp trùng | Không đếm hai lần nếu policy không cho |
| DS-09 | Mẫu đến muộn/out-of-order | Không tính elapsed âm |
| DS-10 | Mẫu thiếu trong trace | Phát hiện gap/quality theo quy tắc |
| DS-11 | Data burst nhanh hơn consumer | Có buffer/drop metrics hoặc backpressure hợp lệ |
| DS-12 | Sensor accuracy/status thay đổi | UI/processing phản ứng đúng loại sensor |

### 25.2. Android Emulator/thiết bị

| Mã | Tình huống | Điều kiện PASS |
| --- | --- | --- |
| DS-13 | Android virtual sensors đổi giá trị | UI/adapter cập nhật đúng qua AVD hỗ trợ |
| DS-14 | Android console `sensor status` | Test xác nhận sensor emulated có sẵn |
| DS-15 | Android console `sensor set` | Trục và đơn vị được kiểm |
| DS-16 | Android console `geo fix 106 10` | App hiểu longitude trước latitude ở console |
| DS-17 | Android Extended Controls route | App cập nhật route và xử lý timestamps đúng |
| DS-18 | AVD không hỗ trợ virtual sensor | Test báo NotSupported/NotRun, không PASS giả |
| DS-19 | Android activity recreated | Không tạo duplicate sensor listener |
| DS-20 | Android process bị kết thúc | Dữ liệu đã commit còn, RAM chưa commit không bị báo Saved |
| DS-21 | Android high-rate sampling request | Tuân giới hạn OS/permissions, không hứa Hz tuyệt đối |
| DS-22 | Android listener unsubscribe | Không tiếp tục đọc sensor không cần |
| DS-23 | Android khác target/API levels | Permission/behavior đúng trên các bản hỗ trợ |
| DS-24 | Android release variant vs debug | Không dựa duy nhất vào behavior debug |

### 25.3. iOS Simulator/thiết bị

| Mã | Tình huống | Điều kiện PASS |
| --- | --- | --- |
| DS-25 | iOS simulated fixed location | Map hiển thị tọa độ test hợp lệ |
| DS-26 | iOS GPX journey | Route/timestamp/heading được xử lý theo dữ liệu thực nhận |
| DS-27 | iOS UI automation location | Dùng XCUIDevice proxy location phù hợp |
| DS-28 | iOS test bundle location khác UI process | Test không suy test plan luôn đổi app UI location |
| DS-29 | iOS Core Motion mock trong unit test | Logic deterministically pass |
| DS-30 | iOS Core Motion thật trên iPhone | Có timestamp/đơn vị hợp lệ và hardware evidence |
| DS-31 | iOS SwiftUI view recreated | Không khởi tạo nhiều CMMotionManagers vô ý |
| DS-32 | iOS scene background/active | Source stop/resume theo policy |
| DS-33 | iOS process terminated | Phiên đo chưa hoàn tất không bị báo Completed |
| DS-34 | iOS device unsupported capability | Không giả định mọi iPhone/iPad có feature |

### 25.4. Location và quyền

| Mã | Tình huống | Điều kiện PASS |
| --- | --- | --- |
| DS-35 | Android/iOS location chưa cấp quyền | Không truy cập trái phép, prompt đúng ngữ cảnh |
| DS-36 | User deny location | Fallback nhập khu vực thủ công |
| DS-37 | User revoke khi app background | Kiểm tra lại khi resume, dừng truy cập |
| DS-38 | Approximate/reduced accuracy | Không ép precise hoặc báo dữ liệu chính xác giả |
| DS-39 | Cached GPS fix 35 phút tuổi | Reject/label stale theo freshness policy |
| DS-40 | GPS mất fix trong 60 giây | UI no-fix/retry có giới hạn |
| DS-41 | Chuyển route qua đường hầm | Xử lý gap mà không nhảy sai business outcome |
| DS-42 | Accuracy metadata thay đổi | Không coi giá trị báo là absolute ground truth |
| DS-43 | Lat/lon bị đảo | Validation/fixtures phát hiện |
| DS-44 | Timezone/wall clock thay đổi | Duration không âm, monotonic clock |
| DS-45 | Location fake truyền vào sản xuất | Synthetic/test data không được gắn làm evidence thực |
| DS-46 | GPS không cần khi xem map tĩnh | Không xin quyền vô ích |

### 25.5. Camera, QR và media

| Mã | Tình huống | Điều kiện PASS |
| --- | --- | --- |
| DS-47 | QR fixture rõ nét | Decode đúng một ID |
| DS-48 | QR fixture xoay 90° | Xử lý orientation rõ |
| DS-49 | QR bị chói/tối | Không trả ID giả, có hướng dẫn retry |
| DS-50 | Nhiều QR cùng frame | Quy tắc chọn hoặc yêu cầu xác nhận rõ |
| DS-51 | QR lặp ở nhiều frames | Không tạo phiếu trùng ngoài business policy |
| DS-52 | QR nội dung dạng URL độc hại | Không tự thực thi/mở URL tùy ý |
| DS-53 | Camera permission denied | Có fallback nhập mã |
| DS-54 | Camera bị ứng dụng khác chiếm | UI báo lỗi có thể phục hồi |
| DS-55 | Camera trên thiết bị thật ánh sáng yếu | Đạt threshold đã định nghĩa bằng phép đo |
| DS-56 | Rời màn QR khi camera active | Camera session dừng đúng |

### 25.6. BLE, NFC và authentication

| Mã | Tình huống | Điều kiện PASS |
| --- | --- | --- |
| DS-57 | BLE device unavailable/off | UI state tương ứng, không infinite scan |
| DS-58 | BLE permission denied/revoked | Không scan/connect trái quyền |
| DS-59 | BLE Found trùng peripheral ID | List không có duplicate sai |
| DS-60 | BLE RSSI thay đổi | Không dùng RSSI làm khoảng cách tuyệt đối |
| DS-61 | BLE disconnect giữa GATT read | Dừng attempt/reconnect an toàn |
| DS-62 | BLE callback cũ đến muộn | Không ghi đè session/connection mới |
| DS-63 | BLE peripheral firmware khác | Protocol validation tương thích theo ma trận |
| DS-64 | BLE máy thật có vật cản | Quality/timeout measured, không chỉ mock |
| DS-65 | NFC device/tag unsupported | Fallback đúng, không crash |
| DS-66 | NFC tag đọc trùng hai lần | Không tạo action lặp sai nghĩa |
| DS-67 | NFC tag ra khỏi vùng quét | UI biết interruption và retry |
| DS-68 | Biometrics not enrolled/cancelled/locked | Các trạng thái khác nhau, fallback đúng |

### 25.7. Lifecycle, lưu trữ, hiệu năng và riêng tư

| Mã | Tình huống | Điều kiện PASS |
| --- | --- | --- |
| DS-69 | Chuyển app background giữa phép đo | Stop/checkpoint theo policy |
| DS-70 | Resume sau background | Đọc lại permission và availability |
| DS-71 | Callback của session cũ đến sau stop | Không gắn vào session mới |
| DS-72 | App kill trước local commit | Không báo Saved, dữ liệu cũ còn |
| DS-73 | App kill sau local commit | Bản ghi đo committed đọc lại được |
| DS-74 | Device disk full | SaveFailed, không mất raw buffer đang sống |
| DS-75 | Low battery/power saver | Feature degradation theo policy, không crash |
| DS-76 | Nhiệt cao khi camera/sensor lâu | Throttle/recovery đo và ghi rõ |
| DS-77 | Profiler chạy cùng raw logging dày đặc | Đánh giá overhead, không dùng số đo mù |
| DS-78 | Sensor stopped sau rời màn | Không còn listener/scan/camera không cần |
| DS-79 | Real user GPS trong debug trace | Được redaction/không xuất public artifact |
| DS-80 | Hardware case không có thiết bị chạy | NOT_RUN/BLOCKED, không đánh dấu PASS |

### 25.8. Không phải mọi test đều có cùng độ tin cậy

Một test `DS-47` trên QR fixture là **PASS của decoder**, không thay `DS-55` trên camera thật. Một test `DS-39` trên fake GPS là **PASS của freshness policy**, không thay `DS-40` khi máy thật mất GPS fix. Báo cáo nghiệm thu cần giữ **tầng test và mức bằng chứng**.

## 26. Những sai lầm thường gặp

**“Emulator báo accelerometer = 9.81 nên sensor trên mọi điện thoại đã được hiệu chuẩn.”** Sai. Giá trị ảo không phải kết quả calibration phần cứng.

**“Android Emulator có camera preview nghĩa là scanner hoạt động tốt trong bóng tối.”** Sai. Scene mô phỏng không có optics/noise/focus giống máy thật.

**“GPX chạy trong iOS Simulator chứng minh GPS ngoài trời chính xác.”** Sai. GPX xác minh xử lý location updates giả, không đo radio GPS thật.

**“iOS Test Plan simulated location chắc chắn thay vị trí của app UI automation process.”** Không phải mặc định; Apple phân biệt test bundle và UI process, cần dùng UI automation location method tương ứng.

**“Bộ fake BLE Found/Connected chứng minh giao tiếp với peripheral thật.”** Sai. Nó chỉ chứng minh handling của những state/event giả.

**“Không có BLE/NFC trên simulator thì feature không cần test.”** Sai. Nếu sản phẩm dùng feature, phải test máy thật hoặc báo lỗ hổng coverage.

**“Nếu sensor API trả non-null thì mọi device đều cho dữ liệu chất lượng tương đương.”** Sai. Quality, vendor, OS rate limit và background behavior khác nhau.

**“Máy không có sensor và user từ chối permission là một lỗi giống nhau.”** Sai. Hai tình huống có UX/fallback khác.

**“Raw accelerometer đứng yên phải trả (0,0,0).”** Sai. Raw sensor còn gia tốc trọng trường.

**“iOS CMAcceleration=1 thì Android phải trả 1.”** Sai. Đơn vị Core Motion raw là g, Android raw là m/s².

**“Sensor events luôn đều đúng 20 ms khi yêu cầu 50 Hz.”** Sai. Sampling/callback delivery có jitter, batching và giới hạn OS.

**“Có thể tính latency bằng cách lấy timestamp monotonic trừ Unix timestamp.”** Sai. Hai hệ clock không có cùng gốc.

**“Đảo latitude/longitude một chút không ảnh hưởng bản đồ.”** Sai. Có thể đổi địa điểm hoàn toàn hoặc tạo tọa độ ngoài phạm vi.

**“getLastKnownLocation luôn là vị trí hiện tại.”** Sai. Cached fix có thể rất cũ, cần kiểm freshness.

**“GPS accuracy=5m nghĩa là sai số thực chắc dưới 5m.”** Không thể tự kết luận cho mọi môi trường; metadata accuracy có ngữ nghĩa/độ tin cậy theo provider/OS.

**“BLE RSSI=-70 dBm nghĩa là thiết bị cách đúng 3 m.”** Sai. RSSI không là khoảng cách tuyệt đối.

**“User từ chối camera thì đóng toàn bộ ứng dụng.”** Không cần nếu có fallback nhập mã.

**“Quét cùng một QR 30 frames tức là 30 ý định tạo phiếu.”** Sai. Cần debounce/session dedup và business semantics.

**“QR chứa URL là phải mở ngay.”** Sai. Nội dung QR không đáng tin cậy.

**“Đọc được tag NFC giả là đủ chứng minh mọi tag thật sẽ đọc được.”** Sai. Tag types/antenna/OS support cần test.

**“Biometric mock success là bằng chứng OS đã xác thực người dùng.”** Sai. Test fake không tạo OS trust.

**“Một flag debug mở khóa bằng fake biometric có thể để trong production.”** Nguy hiểm. Test hooks phải tách khỏi đường bảo mật release.

**“Đăng ký sensor listener ở onCreate là đủ; không cần unregister.”** Sai. Có thể tiếp tục đọc khi UI không cần, tốn pin hoặc tạo nhiều subscriptions.

**“Khi user rời màn hình thì callback cũ chắc chắn không còn tới.”** Không được mặc định; cần session identity/generation guard.

**“WorkManager là vòng lấy mẫu sensor real-time chạy vô hạn.”** Sai. WorkManager không bảo đảm execution clock thời gian thực.

**“Swift Task.sleep sẽ tiếp tục đo sensor khi app suspended.”** Sai. iOS lifecycle và background rules không cho suy luận này.

**“Force-stop app rồi mở lại cũng giống mọi dạng OS process kill.”** Không hoàn toàn; force-stop ảnh hưởng một số scheduling/trigger.

**“Raw buffer đang đo trong RAM đương nhiên sống qua process death.”** Sai. Chỉ phần đã persistent commit có bảo đảm tương ứng.

**“Một lần lắc tay giống lần khác từng sample.”** Sai. Dùng thống kê/ngưỡng và điều kiện đo có kiểm soát.

**“UI chỉ cần cập nhật 10 Hz nên có thể bỏ 90% samples trước thuật toán rung.”** Không được mặc định. Tùy thuật toán có cần waveform đầy đủ hay không.

**“Đo pin bằng % hiển thị trong 30 giây đủ kết luận energy cost.”** Sai. Độ phân giải thô, sai số và overhead rất lớn.

**“Log toàn bộ sensor events không ảnh hưởng performance.”** Sai. Logging có thể tăng I/O, CPU, memory và làm thay đổi timing.

**“Một test bỏ qua vì không có peripheral có thể đánh dấu PASS cho release.”** Sai. Nó là NOT_RUN/BLOCKED hoặc có ngoại lệ được duyệt.

**“Unit test và hardware test phải cho chính xác một kết quả float.”** Sai. Test toán có threshold nhỏ, đo vật lý có noise và uncertainty.

**“Có thể dùng GPS thật của tester rồi commit vào public test fixtures.”** Không phù hợp quyền riêng tư; dùng synthetic/redacted traces.

**“Sự kiện mô phỏng nhập vào release là tương đương phép đo người dùng thật.”** Sai. Dữ liệu synthetic cần được đánh dấu và cách ly.

**“Đã kiểm thử trên một flagship nghĩa là mọi điện thoại đều hỗ trợ sensor.”** Sai. Phải có capability detection và device matrix.

**“Một test pass khi app không crash là đủ.”** Sai. Cần assert timestamp, ID, permission state, output, storage và resource cleanup.

## 27. Quy trình triển khai kiểm thử cảm biến trong dự án

### 27.1. Quy trình 17 bước

1. **Liệt kê các tính năng dựa trên phần cứng** trong sản phẩm; bỏ những tính năng không thật sự dùng.
2. **Định nghĩa business outcome**, ví dụ QR tạo đúng một phiếu, GPS không quá cũ, phép đo lưu đúng mẫu.
3. **Lập capability matrix** cho Android/iOS, OS versions, model/firmware và fallback.
4. **Chuẩn hóa dữ liệu**: đơn vị, device/world frame, timestamp clock, accuracy/status.
5. **Thiết kế SensorSource/DevicePort** để tách framework callback khỏi domain logic.
6. **Tạo fake fixtures có version** cho happy path, thiếu sensor, noise, duplicate, late events.
7. **Viết unit tests deterministic** với fake clock, giảm dùng sleep thật.
8. **Tạo adapters nền tảng**: SensorManager/Core Motion, Location, Camera, BLE, NFC theo nhu cầu.
9. **Đăng ký/hủy nguồn theo lifecycle** và kiểm soát session identity.
10. **Thử Android Emulator** với virtual sensors/location/permissions tương ứng.
11. **Thử Xcode Simulator** với simulated location/GPX và UI automation khi phù hợp.
12. **Lập hardware test bench** cho cảm biến, camera, radio và peripheral thật.
13. **Thử điều kiện lỗi và OS lifecycle**: deny/revoke, background, process death, reconnect.
14. **Đo hiệu năng, pin, nhiệt và độ trễ** trên bản build/thiết bị mục tiêu.
15. **Xác minh local storage/offline queue** nếu dữ liệu đo cần sống qua process death hoặc chờ đồng bộ.
16. **Ghi bằng chứng** build/device/fixture/actuals/status, không đổi NOT_RUN thành PASS.
17. **Duy trì regression gates** khi nâng SDK, OS, target level, firmware hoặc thay thuật toán.

### 27.2. Checklist trước khi code

- [ ] Biết tính năng nào cần sensor thật và dữ liệu nào có thể fake.
- [ ] Định nghĩa unit/coordinate frame/timestamp cho mọi event.
- [ ] Thiết kế capability detection và fallback cho missing/denied/off.
- [ ] Có user permission UX đúng thời điểm.
- [ ] Định nghĩa sampling rate là yêu cầu, không cam kết tuyệt đối.
- [ ] Có state machine Idle/Measuring/Interrupted/Saved.
- [ ] Biết dữ liệu nào phải commit để sống qua process death.

### 27.3. Checklist test logic và mô phỏng

- [ ] Fake source phát được success, unavailable, disconnected và errors.
- [ ] Fake time/scheduler giúp test không phụ thuộc sleep.
- [ ] Fixtures có version/source synthetic/expected policy.
- [ ] Có test trùng, thiếu, đảo thứ tự và timestamp invalid.
- [ ] Có test chuyển đơn vị iOS g → m/s².
- [ ] Có test OS permission denial và state fallback.
- [ ] Android Emulator sensor/geo commands dùng đúng console.
- [ ] iOS UI location test dùng đúng UI automation mechanism.
- [ ] Không coi simulator PASS là phần cứng đã kiểm chứng.

### 27.4. Checklist thiết bị thật và vận hành

- [ ] Có model/OS/build/firmware trong mỗi báo cáo.
- [ ] Camera test với ánh sáng, khoảng cách, orientation khác nhau.
- [ ] BLE/NFC test với peripheral/tag vật lý và điều kiện lỗi.
- [ ] Motion test có độ dài, orientation, thống kê noise/dt.
- [ ] Location test có reference/conditions và policy stale data.
- [ ] Đã thử background/resume/permission revoke/process death.
- [ ] Listener/camera/BLE scan dừng khi không cần.
- [ ] Có đánh giá pin/nhiệt trên hardware, không chỉ emulator.
- [ ] Dữ liệu test không tiết lộ vị trí/ảnh người thật.
- [ ] Ca không có thiết bị chạy được báo NOT_RUN/BLOCKED rõ.

### 27.5. Khi nào xem là nghiệm thu đủ?

**Một tính năng đã được nghiệm thu** khi kết hợp:

~~~text
Logic:
  Fake tests chứng minh state machine, validation, filtering.

Platform:
  Emulator/Simulator hoặc instrumented tests
  chứng minh APIs, quyền, navigation, lifecycle được tích hợp.

Hardware:
  Máy thật và peripheral thực đạt quality/budget đã định.

Recovery:
  Các lỗi/mất quyền/process death được xử lý đúng.

Evidence:
  Có build/device/test conditions/results và owner.
~~~

Nếu thiếu một lớp bắt buộc, kết luận nên là **“chưa xác minh lớp đó”**, không hứa độ tin cậy mà nhóm chưa có bằng chứng.

## 28. Bài tập thực hành

Các bài tập dùng dữ kiện **giả định, độc lập**. Các ngưỡng do đề nêu chỉ áp cho bài tương ứng, không được coi là tiêu chuẩn toàn ngành hay độ chính xác được nhà sản xuất cam kết.

### Bài tập 1 — Chọn tầng kiểm thử

Ứng dụng cần:

~~~text
A. Kiểm tra chuyển g -> m/s².
B. Kiểm tra Android hiển thị permission rationale khi xin CAMERA.
C. Đo QR scan time trong ánh sáng yếu trên máy thật.
D. Kiểm tra BLE device disconnect sau vật cản kim loại.
E. Kiểm tra reducer bỏ duplicate timestamps.
F. Kiểm tra iOS UI route sau khi nhận location giả.
~~~

Hãy chọn **unit/fake**, **emulator/simulator integration**, **physical device** hoặc kết hợp, và chỉ ra điều kết quả mỗi tầng **không chứng minh**.

### Bài tập 2 — Đổi đơn vị iOS Core Motion

Một mẫu raw iOS:

~~~text
acceleration = (x=0.0, y=0.0, z=1.2) g
conversion  = 9.80665 m/s² per g
~~~

Tính giá trị z canonical m/s² và nêu vì sao không dùng giá trị 1.2 trực tiếp so với Android raw accelerometer m/s². Nếu một sample Android đứng yên có z gần 9.81, có thể kết luận thiết bị đang gia tốc tuyến tính mạnh không?

### Bài tập 3 — Đếm mẫu và thời gian lấy mẫu

Một trace fake có 50 samples:

~~~text
t0 = 0 ms
dt = 20 ms
t_i = i*20 ms, i=0..49
~~~

1. Timestamp của mẫu cuối là bao nhiêu?
2. 50 samples trải từ timestamp đầu đến timestamp cuối là bao nhiêu ms?
3. Nếu chọn cửa sổ đo từ t=0 đến t=1000 ms, yêu cầu 50 Hz, có thể kết luận thiết bị thật luôn phát đúng 50 callbacks không? Vì sao?

### Bài tập 4 — Duplicate và out-of-order

Một session có events:

~~~text
A: 100 ms
B: 120 ms
B':120 ms (duplicate)
C: 110 ms (late)
D: 140 ms
~~~

Policy: chỉ nhận timestamps **strictly increasing** theo thứ tự đến, những mẫu trùng hoặc cũ bị drop.

Hãy tính số mẫu được nhận, số duplicate, số late và khoảng dt giữa hai mẫu được nhận cuối.

### Bài tập 5 — Android sensor adapter

Đoạn code:

~~~kotlin
sensorManager.registerListener(listener, sensor, delay)
// ...
// Không có unregisterListener.
~~~

Hãy nêu hai rủi ro khi Activity bị recreate/foreground-background nhiều lần, và viết vị trí phù hợp để unregister nếu nguồn chỉ được dùng khi UI visible. Fake unit test có chứng minh register/unregister thật hoạt động không?

### Bài tập 6 — Android emulator console

Muốn đặt test point:

~~~text
latitude  = 10.000000
longitude = 106.000000
acceleration = (0.0, 0.0, 9.81) m/s²
~~~

Hãy viết lệnh `geo fix` và `sensor set` đúng theo Android Emulator console. Các lệnh này có nằm trong `adb shell` không? Tại sao cần xác thực console port/token?

### Bài tập 7 — iOS UI automation simulated location

Nhóm dùng Xcode Test Plan Simulated Location cho unit test, nhưng UI test điều khiển app chạy trong process khác và map không đổi.

Hãy giải thích nguyên nhân và mô tả API/test setup có thể dùng để đưa tọa độ giả vào **UI automation device**. Có cần test location thật trên iPhone không nếu ứng dụng cần độ chính xác định vị ngoài trời?

### Bài tập 8 — Location staleness

~~~text
Now:         09:00:00
Cached fix:  08:25:00
Policy:      chỉ nhận location age <= 60 seconds
~~~

1. Fix cũ bao nhiêu phút?
2. Chấp nhận hay từ chối?
3. UI phải làm gì nếu location permissions vẫn có nhưng chưa có fix mới?
4. Phải làm sao nếu user chỉ cấp Approximate/Reduced Accuracy?

### Bài tập 9 — Coordinate frame

Máy được xoay từ portrait sang landscape trong khi thuật toán cần **hướng Đông theo thế giới**.

Hãy nêu vì sao không thể dùng trục x thiết bị cố định làm hướng Đông, chọn dữ liệu orientation/attitude/reference frame cần thiết và thiết kế hai test một trên fake source, một trên máy thật.

### Bài tập 10 — Camera/QR nhiều frames

Camera trả cùng mã `EQ-204` ở 25 frames liên tiếp. Business contract: **một lần user bấm Quét chỉ mở một phiếu**.

1. Số business navigation actions đúng là bao nhiêu?
2. Làm thế nào loại duplicate mà vẫn cho user quét lại sau khi bắt đầu một scan session mới?
3. Nêu ít nhất bốn trường hợp phải test trên camera thật.
4. QR chứa URL không tin cậy phải được xử lý ra sao?

### Bài tập 11 — BLE event sequence

~~~text
t=0:     Scanning
t=300:   Found(X, -72 dBm)
t=450:   Found(X, -68 dBm)
t=700:   Connected(X)
t=1500:  Disconnected(X, recoverable)
t=2200:  Connected(X)
~~~

Hãy mô tả UI state sau mỗi mốc, số entry thiết bị cần hiện trong list, và cách ngăn callback của lần kết nối cũ làm hỏng lần mới. `-68 dBm` có là bằng chứng X cách đúng 1 mét không?

### Bài tập 12 — Khi thiếu phần cứng

Ứng dụng dùng gyroscope để đo hướng, nhưng một máy Android phổ thông trả `getDefaultSensor(TYPE_GYROSCOPE) == null`.

Đề xuất:

- Cách báo feature availability.
- Fallback có/không thể dùng.
- Cách làm để phép đo bị thiếu không bị ghi như data hợp lệ.
- Ca unit test và physical test khác nhau thế nào?

### Bài tập 13 — Dừng phép đo khi app background

App chỉ cho phép phép đo foreground. User nhấn Start, sau đó bấm Home.

Hãy chỉ ra:

- Android lifecycle collection/listener cần dừng khi nào.
- iOS Core Motion cần stop lúc nào theo policy.
- Có được tự hứa WorkManager/Task.sleep sẽ tiếp tục lấy mẫu liên tục không?
- App nên lưu trạng thái partial session thế nào để mở lại không báo Completed giả?

### Bài tập 14 — Process death giữa hai chunks

~~~text
Committed chunk #12
RAM chunk #13 chưa commit
Process killed
~~~

Khi mở lại, chunk nào được phép chắc chắn có trong local store? UI cần ghi gì với phiên đo? Có thể tự cộng chunk #13 vào số sample đo được dựa trên một biến raw state được khôi phục không?

### Bài tập 15 — Camera permission bị thu hồi

User cho phép camera, quét một lần; sau đó vào Settings tắt camera permission và mở lại app.

Viết Given–When–Expect để kiểm tra:

- Kiểm tra lại OS permission.
- Không mở camera trái quyền.
- Fallback nhập mã thủ công.
- Không để preview cũ giả rằng camera đang hoạt động.

### Bài tập 16 — Nguồn fake và clock giả

Cho test cần 5 events cách nhau đúng 100ms, kèm một timeout ở 600ms.

Hãy thiết kế `ManualClock`/scripted source sao cho test chạy nhanh, không cần ngủ 600ms thật. Vì sao chỉ mock `nowNs()` mà code production vẫn gọi `delay(600)` chưa đủ?

### Bài tập 17 — Chọn threshold cho phép đo thực

Một nhóm tuyên bố:

~~~text
"GPS accuracy đạt 5m vì emulator route nằm đúng đường."
~~~

Hãy đánh giá sai ở đâu, đề xuất protocol kiểm tra GPS trên máy thật với reference location/điều kiện indoor–outdoor, mẫu test, phương pháp đo lỗi và cách trình bày uncertainty.

### Bài tập 18 — Battery và thermal

Nhóm muốn so tiêu thụ pin khi scan BLE 30 phút:

~~~text
Run A: app idle, brightness 30%, battery 90%.
Run B: BLE scan active, brightness 100%, battery 45%.
~~~

Có thể dùng chênh lệch làm kết luận riêng về BLE không? Sửa thiết kế baseline/treatment và nêu ít nhất ba yếu tố gây nhiễu.

### Bài tập 19 — Chấm trạng thái một test không chạy

Release candidate có một NFC feature, nhưng device lab không có điện thoại NFC và tag tương ứng. Unit test parser PASS, simulator UI PASS.

Hãy chọn **PASS/FAIL/NOT_RUN/BLOCKED** cho ca NFC hardware integration; giải thích vì sao không nên đổi thành PASS. Nêu hai cách xử lý trước phát hành.

### Bài tập 20 — Thiết kế kế hoạch kiểm thử trọn vẹn

Với Field Inspection trên Android+iOS, hãy đề xuất ít nhất **12 test cases Given–When–Expect** chia thành:

- Motion/units/timestamps.
- Location/permission/freshness.
- Camera/QR.
- BLE/NFC hoặc peripheral feature thực có.
- Lifecycle/process death.
- Pin/nhiệt và dữ liệu synthetic.

Với mỗi ca, ghi rõ:

1. Tier: fake, emulator/simulator, device hoặc field.
2. Model/OS/build/fixture cần ghi.
3. Assertion có giá trị quan sát được.
4. Điều chưa thể kết luận sau test đó.

Không lấy “không crash” làm tiêu chí duy nhất, và không yêu cầu đo một loại phần cứng mà dự án không có.

<details>
<summary>Gợi ý tự đối chiếu 20 bài tập</summary>

**Bài 1:** A/E phù hợp pure unit/fake; B cần Android emulator/instrumentation và nên thử máy thật ở các bản Android liên quan; C/D **cần phần cứng thật**; F có thể dùng iOS Simulator/UI automation. Fake test chỉ chứng minh logic theo input giả; device test chứng minh hành vi theo phạm vi thiết bị/điều kiện đã thử, không tự bao phủ mọi model.

**Bài 2:** \(z = 1.2 \times 9.80665 = 11.76798\;\mathrm{m/s^2}\). Giá trị iOS raw là g; Android raw thường là m/s². Raw acceleration gần 9.81 khi đứng yên chứa trọng lực, không chứng minh có gia tốc tuyến tính mạnh.

**Bài 3:** Mẫu cuối có `49×20=980 ms`; span từ mẫu đầu tới cuối `980ms`. Một cửa sổ từ 0 tới 1000 ms với yêu cầu 50Hz là mô hình lý tưởng; hardware callback delivery chịu jitter/batching/rate caps và có thể không đạt đúng 50 events.

**Bài 4:** Chấp nhận A(100), B(120), D(140) = **3 mẫu**, bỏ 1 duplicate (B') và 1 late (C=110). `dt` cuối giữa B và D bằng **20ms**. Nếu policy có reorder buffer thì phải viết expected khác.

**Bài 5:** Quên unregister dẫn đến pin bị tiêu hao khi không cần và có thể có nhiều listeners sau recreate/resume; còn gây callbacks vào màn hình đã đóng. Nếu chỉ đo khi UI visible, register/collect trong lifecycle STARTED hoặc resume; unregister khi STOPPED/pause/cancel. Unit fake không chứng minh framework đã unregister; cần integration/device test.

**Bài 6:** Console: `sensor set acceleration 0.0:0.0:9.81` và `geo fix 106.000000 10.000000`. `geo fix` là longitude trước latitude. Kết nối emulator console qua cổng local đang chạy (ví dụ 5554) và auth token; đây không phải `adb shell`. Console authorization bảo vệ interface điều khiển emulator khỏi truy cập không phù hợp.

**Bài 7:** Test Plan simulated location có thể chỉ áp dụng test bundle, còn UI automation điều khiển app process riêng. Dùng `XCUIDevice.shared.location = XCUILocation(location: CLLocation(...))` trong UI test theo API được hỗ trợ. Nếu app cần accuracy ngoài trời, vẫn phải test iPhone thật với reference/điều kiện đo.

**Bài 8:** Fix đã **35 phút** tuổi, vượt `60s` nên bị từ chối/gắn stale theo policy. UI hiển thị chờ fix mới hoặc nhập thủ công. Approximate/Reduced Accuracy phải được chấp nhận hoặc giải thích giới hạn nếu nghiệp vụ thật sự cần precise; không ép quyền ngầm.

**Bài 9:** Trục x theo thiết bị sẽ xoay cùng máy; muốn hướng Đông phải biến đổi từ device frame sang world/reference frame bằng attitude/rotation matrix phù hợp. Fake test cấp attitude và acceleration giả, xác minh chuyển đổi ở hai orientations; device test đo hai tư thế/heading với nguồn thật và ghi uncertainty.

**Bài 10:** Một scan session chỉ tạo **1 navigation/business event**. Có thể đánh dấu session `Completed` ngay sau QR hợp lệ đầu tiên, reject frames tiếp theo, rồi reset khi user bấm quét mới. Test trên máy thật: ánh sáng yếu, chói, mã ở góc, mã bị che, orientation, rung tay. URL từ QR phải được validate/cho user quyết định, không tự mở hoặc chạy mã.

**Bài 11:** UI: Scanning; Found X một entry với RSSI cập nhật; Connected X; Reconnecting/Disconnected; Connected X trở lại. Có thể dùng `connectionAttemptId`/generation để bỏ callback cũ. `-68dBm` không xác định được khoảng cách chính xác.

**Bài 12:** Gyroscope absent là `NotSupported`; không báo đang đo. Nếu thuật toán có fallback dựa vào motion/accelerometer/compass khác, phải đánh giá độ chính xác và đổi nhãn chức năng; không giả kết quả gyroscope. Fake test trạng thái unavailable; physical test xác minh capability và UX trên model thật.

**Bài 13:** Android collect sensor theo lifecycle và unregister khi STOPPED/pause; iOS stop CMMotionManager theo scene/use case. Không hứa WorkManager/Task.sleep làm liên tục real-time. Commit phần data đã hoàn thành và mark session Paused/Interrupted, không Completed nếu thiếu mẫu.

**Bài 14:** Chỉ chunks đã commit qua `#12` có thể xác minh bền vững; `#13` trong RAM chưa commit không được bảo đảm. Mở lại đọc store, đánh dấu Interrupted/Partial và cho retry/new session theo business policy. Không suy số mẫu dựa vào raw state restoration.

**Bài 15:** Given camera đã được Allow và dùng xong; When user revoke từ Settings và resume; Expect kiểm tra OS state mới, không khởi tạo camera trái quyền, UI fallback nhập mã, preview/session cũ đã được đóng và hiển thị đúng unavailable/denied.

**Bài 16:** Fake clock có thể phát events tại 0,100,200,300,400 ms và advance tới 600ms để kích hoạt timeout qua injected scheduler; không ngủ thật. Chỉ fake `nowNs` không điều khiển `delay`/timer thật, nên cần virtual-time test scheduler hoặc abstraction điều phối timeout.

**Bài 17:** Emulator route chỉ là test logic, không chứng minh GPS accuracy. Cần máy thật, vị trí reference có uncertainty đã biết, điều kiện indoor/outdoor/urban canyon và nhiều lần đo; tính actual deviations (ví dụ phân bố median/p95), ghi accuracy metadata và môi trường. Ngưỡng phải do product yêu cầu, không tự lấy 5m từ simulator.

**Bài 18:** Không thể quy chênh pin riêng cho BLE vì brightness và initial battery khác; còn có nhiệt, network, background load, OS. So baseline/treatment trên cùng model/OS, độ sáng, trạng thái pin/charging, network, duration và nhiệt; lặp nhiều lần, dùng power profiler hoặc thiết bị đo khi cần. Ghi uncertainty.

**Bài 19:** NFC hardware integration là **NOT_RUN**, và release có thể **BLOCKED** vì chưa có bằng chứng nếu NFC là tính năng bắt buộc. Có thể bổ sung thiết bị/tag thật, dùng device lab bên ngoài được phê duyệt, hoặc trì hoãn/disable feature với quyết định product chính thức. Không đổi mock PASS thành hardware PASS.

**Bài 20:** Một kế hoạch đủ phải có cases logic/units/timestamp, permission/revoke/location stale, QR camera fixtures + low-light hardware, BLE/NFC mock + physical peripheral, process death với persisted measurement chunks, và power/thermal baseline. Ghi mỗi case theo Given–When–Expect, tier, build/OS/device/fixture và điều **chưa chứng minh**. PASS phải kiểm tra data/state/quality, không chỉ absence of crash.

</details>

## 29. Tài liệu chính thức và cách đối chiếu phiên bản

Những nguồn sau giúp xác minh khả năng của công cụ và API theo **phiên bản Android Studio/Emulator, Xcode, Android/iOS, thiết bị và target SDK cụ thể**. Các thao tác trình giả lập hoặc API có thể khác theo phiên bản; khi thực hiện dự án hãy kiểm tra tài liệu tại thời điểm sử dụng.

### 29.1. Android

1. **Sensors Overview:** https://developer.android.com/develop/sensors-and-location/sensors/sensors_overview
2. **Motion sensors:** https://developer.android.com/develop/sensors-and-location/sensors/sensors_motion
3. **Android Emulator console commands (geo, sensor, fingerprint):** https://developer.android.com/studio/run/emulator-console
4. **Android Emulator Extended Controls:** https://developer.android.com/studio/run/emulator-extended-controls
5. **Android permissions overview:** https://developer.android.com/guide/topics/permissions/overview
6. **Bluetooth permissions:** https://developer.android.com/develop/connectivity/bluetooth/bt-permissions
7. **Test your app:** https://developer.android.com/training/testing
8. **Foreground services:** https://developer.android.com/develop/background-work/services/fgs

### 29.2. iOS và Xcode

1. **Running your app on simulated or physical devices:** https://developer.apple.com/documentation/xcode/running-your-app-on-simulated-or-physical-devices
2. **Simulating location in tests:** https://developer.apple.com/documentation/xcode/simulating-location-in-tests
3. **Core Motion — CMMotionManager:** https://developer.apple.com/documentation/coremotion/cmmotionmanager
4. **Core Motion — Getting raw accelerometer events:** https://developer.apple.com/documentation/coremotion/getting-raw-accelerometer-events
5. **Core Location:** https://developer.apple.com/documentation/corelocation
6. **Core Bluetooth:** https://developer.apple.com/documentation/corebluetooth
7. **Core NFC:** https://developer.apple.com/documentation/corenfc
8. **LocalAuthentication:** https://developer.apple.com/documentation/localauthentication
9. **XCTest UI automation:** https://developer.apple.com/documentation/xctest

### 29.3. Câu hỏi nên mang vào buổi review

- **Coverage:** Những sensor nào dùng trong app và cái nào bắt buộc máy thật?
- **Units:** Android/iOS trả cùng đơn vị chưa; trục device/world được ghi rõ chưa?
- **Time:** Sample timestamps có cùng clock/epoch không, xử lý gap/duplicate thế nào?
- **Permission:** Nếu deny/revoke/approximate, app có fallback và dừng sensor đúng không?
- **Hardware:** Model/OS/firmware/battery/lighting/RF condition đã được ghi chưa?
- **Lifecycle:** Listener, camera và BLE scan có stop khi không cần? Process death có làm mất data chưa commit nhưng UI vẫn nói Saved không?
- **Evidence:** Test nào chỉ là simulated PASS, test nào là physical PASS, test nào NOT_RUN?
- **Privacy:** Có dùng synthetic fixtures thay cho ảnh/GPS/giọng nói người thật trong test công khai không?

## Tổng kết

**Kiểm thử bằng phần cứng thực và mô phỏng sự kiện khi có thể** là cách phối hợp hai thế mạnh, không phải chọn một bỏ một. **Fake sensor sources, clock giả, trace có version và emulator/simulator** giúp kiểm tra logic, trạng thái, quyền và những tình huống lỗi lặp lại được; **máy Android/iPhone thật và thiết bị ngoại vi thật** mới cung cấp bằng chứng về camera quang học, GPS trong môi trường vật lý, BLE/NFC radio, sampling jitter, pin, nhiệt và những giới hạn thực của OS.

Khi xây ứng dụng dùng **SensorManager/Core Motion, Core Location, camera, Bluetooth hoặc NFC**, cần định nghĩa **đơn vị, hệ tọa độ, timestamp, độ chính xác, capability và session identity** trước khi test. Một yêu cầu 50 Hz không bảo đảm 50 callbacks, một QR có thể được decode nhiều frames nhưng chỉ tạo một business action, một location cache cũ không phải vị trí hiện tại, và callback từ session trước không được ghi vào phép đo mới. **Lifecycle, permission denial/revocation, background restrictions và process death** phải được kiểm thử cùng cơ chế lưu trữ offline để UI không hứa “Đã lưu” khi dữ liệu vẫn chỉ nằm trong RAM.

Kết quả có giá trị nhất là một **bộ bằng chứng có phạm vi rõ ràng**: unit test chứng minh thuật toán với dữ liệu giả; simulator/emulator chứng minh những tích hợp nền tảng được hỗ trợ; hardware test chứng minh chất lượng trên model và môi trường đã ghi; field validation xác nhận trải nghiệm thực tế. Khi một tầng chưa chạy được, hãy ghi **NOT_RUN hoặc BLOCKED**, không biến giả lập thành kết luận phần cứng. **Kiểm thử đủ sâu nghĩa là biết điều gì đã chứng minh, điều gì còn giả định và làm thế nào tái hiện lỗi mà không ảnh hưởng dữ liệu riêng tư của người dùng.**
