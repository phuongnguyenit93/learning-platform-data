# Tách nguồn dữ liệu thiết bị bằng interface để có thể dùng nguồn giả

> **Chương:** Tích hợp mở rộng  
> **Bối cảnh:** Trong ứng dụng Android bằng **Kotlin và Jetpack Compose**, dữ liệu có thể đến từ cảm biến, Bluetooth, vị trí, camera, NFC hoặc API hệ thống khác. ViewModel quản lý màn hình và luồng dữ liệu; Room giữ dữ liệu đã commit, WorkManager xử lý đồng bộ khi mất mạng. Bài học tập trung vào một quyết định kiến trúc: **đặt API thiết bị sau interface của ứng dụng**, để màn hình và nghiệp vụ hoạt động được với **nguồn thật lẫn nguồn giả có thể điều khiển trong kiểm thử**.

## 1. Mục tiêu học tập

Sau khi hoàn thành bài, bạn có thể:

1. Giải thích tại sao ViewModel không nên trực tiếp phụ thuộc vào **SensorManager, BluetoothManager, CameraX, LocationManager** hoặc Activity callback khi phần lớn logic chỉ cần dữ liệu nghiệp vụ.
2. Thiết kế một **interface hẹp, dễ dùng thử** để đọc dữ liệu thiết bị, biểu diễn **mẫu đo, không hỗ trợ, lỗi và hủy quan sát**.
3. Dùng **Flow và callbackFlow** để biến API callback của Android thành luồng có vòng đời rõ ràng; sử dụng **awaitClose** để hủy đăng ký listener.
4. Viết implementation **Android thật** cho cảm biến gia tốc và một **fake** có dữ liệu xác định, không đòi hỏi điện thoại hoặc emulator.
5. Tiêm dependency vào **Repository hoặc ViewModel**, dùng **StateFlow** và **collectAsStateWithLifecycle** trong Compose.
6. Kiểm thử **thành công, thiết bị thiếu cảm biến, lỗi khởi tạo, nhiều lần subscribe, cancellation và sự kiện về muộn** mà không phụ thuộc phép đo vật lý ngẫu nhiên.
7. Phân biệt **fake, stub, mock, simulator và thử nghiệm trên thiết bị thật**, biết từng loại kiểm thử chứng minh điều gì.
8. Mở rộng cùng nguyên tắc cho **Bluetooth, vị trí, camera, NFC và thiết bị ngoại vi**, nhưng vẫn tôn trọng quyền truy cập, privacy, lifecycle, khả năng phần cứng và giới hạn chạy nền.
9. Kết hợp dữ liệu thiết bị với **Room và WorkManager** mà không để fake giả lập sai sự kiện đã commit hoặc gây gửi dữ liệu thiếu quyền.

**Sản phẩm thực hành:** Một màn hình **“Gia tốc thiết bị”** đọc x/y/z (m/s²) từ **accelerometer**, hiển thị độ lớn vector gia tốc và chất lượng đo. Bằng cách thay implementation của một interface, cùng ViewModel/Compose có thể chạy với **SensorManager thật** hoặc **kịch bản dữ liệu giả có thể tái lập**, kể cả máy không có cảm biến.

**Giới hạn ví dụ:** Accelerometer đo **gia tốc bao gồm cả ảnh hưởng trọng lực**, không trực tiếp đo quãng đường, số bước chân hay tốc độ. Những dữ liệu chuyên biệt đó cần cảm biến/thuật toán, quyền truy cập và mô hình sai số riêng. Bài này không dùng mẫu accelerometer để suy đoán đặc điểm sức khỏe của người dùng.

## 2. Tình huống: một tính năng phải chạy trên máy có và không có cảm biến

Ứng dụng sổ tay học tập có màn hình thử nghiệm cảm biến để người học quan sát cách thiết bị thay đổi khi nghiêng hoặc rung. Cần hỗ trợ:

- Điện thoại D1 có accelerometer: cập nhật các mẫu đo theo thời gian.
- Emulator D2 hoặc thiết bị giá rẻ không có accelerometer: hiển thị **“Thiết bị không hỗ trợ”**, không crash.
- Khi người dùng rời màn hình: không tiếp tục giữ listener nếu không cần thiết.
- Khi đang kiểm thử: cho ViewModel nhận các mẫu cố định **(0, 0, 9,81)**, **(3, 4, 0)** và trạng thái **Unavailable** mà không cần lắc điện thoại.
- Nếu người dùng chủ động lưu một mẫu đo vào ghi chú: chỉ báo **“Đã lưu trên thiết bị”** sau Room commit, không tự gửi API vì có sự kiện cảm biến.

### 2.1. Hai kiến trúc khác nhau

**Thiết kế gắn chặt nền tảng:**

~~~text
Compose
  └── MotionViewModel
        ├── Context / SensorManager
        ├── SensorEventListener
        ├── registerListener / unregisterListener
        ├── tạo state UI
        └── thao tác Room, API khi có callback
~~~

ViewModel vừa là nơi xử lý state, vừa quản lý tài nguyên hệ điều hành. Test JVM phải mô phỏng Android framework hoặc phụ thuộc emulator; việc rời màn hình dễ để quên listener; thay nguồn thật bằng kịch bản giả khó hơn.

**Thiết kế có ranh giới rõ ràng:**

~~~text
Android SensorManager ──┐
                        │
                   AndroidMotionSource
                        │
                        ├──── implements MotionDataSource
                        │
FakeMotionSource ────────┘
                        │
                        ▼
              Repository (nếu cần)
                        │
                        ▼
                 MotionViewModel
                        │
                   StateFlow
                        │
                        ▼
                Jetpack Compose
~~~

ViewModel chỉ biết **MotionDataSource** và model thuộc ứng dụng; mã dùng SensorManager nằm ở adapter riêng. Trong unit test, thay adapter bằng fake; trên thiết bị, composition root cấp adapter Android.

### 2.2. Interface không nhằm che giấu mọi thứ

Không cần bọc mọi hàm SDK trong một interface có hàng trăm phương thức. Mục tiêu là **tạo ranh giới cho năng lực mà ứng dụng thực sự sử dụng**:

~~~kotlin
// Đủ nếu màn hình chỉ cần luồng mẫu gia tốc.
interface MotionDataSource {
    fun observeMotion(): Flow<MotionEvent>
}
~~~

Interface trên cố ý không có `getSensorManager()`, `registerListener(SensorEventListener)` hay `Context`. Nếu nó expose toàn bộ kiểu Android, fake vẫn phải mô phỏng chi tiết framework, giảm lợi ích kiểm thử.

## 3. Chọn ranh giới interface: thiết bị, adapter, nghiệp vụ và UI

### 3.1. Phụ thuộc một chiều

~~~text
Presentation:
  Compose → ViewModel

Domain/application:
  MotionDataSource interface + MotionEvent model
                    ▲
                    │ implements
Android infrastructure:
  SensorManager adapter

Test infrastructure:
  ScriptedMotionSource / ControllableFakeMotionSource
                    │ implements cùng interface
~~~

Trong một dự án multi-module, interface/model có thể ở module **domain/core** không phụ thuộc Android; implementation thật ở module **device/Android**. Với dự án nhỏ, có thể cùng một module nhưng tách package rõ.

### 3.2. Contract cần mô tả gì?

| Câu hỏi | Quyết định của ví dụ |
| --- | --- |
| Dữ liệu chính là gì? | Mẫu gia tốc ba trục x/y/z theo **m/s²**. |
| Timestamp dùng loại nào? | **sensor elapsed-time nanoseconds**, đơn điệu trong ngữ cảnh boot, không phải ngày giờ UTC. |
| Dữ liệu được stream hay lấy một lần? | **Flow** vì cảm biến phát nhiều mẫu liên tục. |
| Không có cảm biến? | Event **Unavailable**, không phải mẫu toàn số 0. |
| Đăng ký listener thất bại? | Event **Failure** với mã lỗi ứng dụng, không trả dữ liệu giả. |
| Ai bắt đầu và dừng? | Collector bắt đầu quan sát; khi Flow bị cancel, adapter **unregister** listener. |
| Có replay sample cũ không? | Interface không hứa replay; ViewModel quyết định state và caching. |
| Quyền truy cập? | Accelerometer thông thường **không yêu cầu runtime permission riêng**; nguồn khác phải có quyền/capability contract. |
| Dùng trong background? | Không mặc định; sampling chịu giới hạn theo Android version và lifecycle. |

**Một contract tốt mô tả hành vi đủ để test**, không chỉ đặt tên lại một API. Đặc biệt, phải viết rõ liệu một Flow là **cold** (mỗi collector tạo đăng ký riêng) hay **hot** (chia sẻ nguồn).

### 3.3. Model không import Android

~~~kotlin
package com.example.notebook.motion

import kotlinx.coroutines.flow.Flow

enum class MotionAccuracy {
    HIGH,
    MEDIUM,
    LOW,
    UNRELIABLE,
    UNKNOWN
}

data class MotionSample(
    val xMs2: Float,
    val yMs2: Float,
    val zMs2: Float,
    val sensorTimeNanos: Long,
    val accuracy: MotionAccuracy
)

enum class DeviceFailureReason {
    REGISTRATION_REJECTED,
    ACCESS_DENIED,
    TEMPORARILY_UNAVAILABLE,
    UNKNOWN
}

sealed interface MotionEvent {
    data class Reading(val sample: MotionSample) : MotionEvent
    data object Unavailable : MotionEvent
    data class Failure(
        val reason: DeviceFailureReason
    ) : MotionEvent
}

interface MotionDataSource {
    /**
     * Quan sát mẫu đo khi collector còn hoạt động.
     * Cancellation phải ngừng đăng ký listener trên Android adapter.
     * Không bảo đảm mọi mẫu tốc độ cao đều tới consumer.
     */
    fun observeMotion(): Flow<MotionEvent>
}
~~~

**Lợi ích của model độc lập Android:** test dùng được `MotionSample` bằng Kotlin/JUnit, không phải tạo `SensorEvent` (constructor và dữ liệu của framework không được thiết kế để tạo thủ công trong unit test).

**Đừng đặt Activity, Context, BluetoothGatt, Location hoặc CameraImage vào MotionSample**. Những object này có lifecycle/handle tài nguyên đặc thù; nếu chuyển qua UI state, bạn dễ giữ tài nguyên lâu hơn cần thiết và khiến fake khó dùng.

## 4. Quy ước quan trọng của nguồn dữ liệu

### 4.1. Flow cold so với Flow hot

Một implementation dùng **callbackFlow** thường là **cold**: mỗi lần `collect` sẽ chạy block đăng ký listener riêng.

~~~text
Collector A ─── collect ──► registerListener A
Collector B ─── collect ──► registerListener B

Nếu cả hai đồng thời:
  Có thể có hai registration, hai luồng dữ liệu và chi phí dư.
~~~

Nếu cần chia sẻ, đặt một tầng **Repository hoặc ViewModel** dùng `shareIn/stateIn` với scope và `SharingStarted` phù hợp, để nhiều consumer quan sát cùng một upstream. Không tự tạo `GlobalScope` hoặc singleton giữ listener mãi.

### 4.2. Mẫu đo có thể bị bỏ qua có chủ đích

Cảm biến có thể phát nhiều lần mỗi giây; màn hình Compose không cần xử lý **mọi** sample. `buffer(Channel.CONFLATED)` cho phép consumer nhận giá trị mới nhất khi update nhanh hơn tốc độ render. Điều này phù hợp **quan sát UI**, nhưng **không phù hợp** nếu nghiệp vụ cần ghi **đầy đủ từng mẫu** để phân tích khoa học. Khi cần đủ dữ liệu, phải thiết kế buffer, batching, giới hạn bộ nhớ, backpressure và lưu trữ riêng.

### 4.3. Tốc độ cảm biến không phải SLA cố định

`SensorManager.SENSOR_DELAY_UI` là gợi ý về độ trễ/cường độ lấy mẫu, **không** phải cam kết nhận chính xác 60 mẫu/giây. Android có thể giới hạn tần số lấy mẫu, đặc biệt trong background, trạng thái màn hình tắt hoặc khi thiếu quyền/thiết bị hỗ trợ.

### 4.4. Sensor timestamp không phải đồng hồ để hiển thị lịch sử

`SensorEvent.timestamp` thường dùng time base đơn điệu **nanosecond kể từ một mốc hệ thống/boot**, phù hợp tính khoảng thời gian giữa các sự kiện trong cùng ngữ cảnh; **không** chuyển trực tiếp thành `Date(timestamp)` hoặc coi là UTC milliseconds.

Nếu muốn lưu ngày/giờ người dùng thấy, hãy lấy **wall clock tại thời điểm nhận** từ một nguồn thời gian được inject riêng và lưu cùng sensor timestamp nếu cần; khi reboot, hai time base không còn liên hệ cũ. Dùng clock giả trong test để kết quả có thể tái lập.

## 5. Adapter thật: SensorManager thành Flow

Android cung cấp `SensorManager` và `SensorEventListener` để nhận gia tốc. Đây là API dạng callback, trong khi tầng ứng dụng muốn `Flow<MotionEvent>`. Dùng **callbackFlow** để cầu nối hai mô hình và **awaitClose** để hủy listener khi không còn collector.

### 5.1. Quy trình adapter

~~~text
ViewModel bắt đầu collect
           │
           ▼
AndroidMotionDataSource.observeMotion()
           │
           ├── Không có accelerometer
           │      └── emit Unavailable rồi kết thúc Flow
           │
           └── Có cảm biến
                  │
                  ▼
            registerListener
                  │
                  ▼
            onSensorChanged
                  │
                  ▼
            MotionEvent.Reading
                  │
                  ▼
            trySend vào callbackFlow
                  │
                  ▼
            collect bị cancel
                  │
                  ▼
            awaitClose:
              unregisterListener + dừng HandlerThread
~~~

### 5.2. Mã Kotlin cho adapter Android

~~~kotlin
package com.example.notebook.motion

import android.content.Context
import android.hardware.Sensor
import android.hardware.SensorEvent
import android.hardware.SensorEventListener
import android.hardware.SensorManager
import android.os.Handler
import android.os.HandlerThread
import dagger.hilt.android.qualifiers.ApplicationContext
import javax.inject.Inject
import kotlinx.coroutines.channels.Channel
import kotlinx.coroutines.channels.awaitClose
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.buffer
import kotlinx.coroutines.flow.callbackFlow

class AndroidMotionDataSource @Inject constructor(
    @ApplicationContext context: Context
) : MotionDataSource {

    private val manager: SensorManager =
        context.getSystemService(Context.SENSOR_SERVICE) as SensorManager

    override fun observeMotion(): Flow<MotionEvent> = callbackFlow {
        val sensor = manager.getDefaultSensor(
            Sensor.TYPE_ACCELEROMETER
        )

        if (sensor == null) {
            trySend(MotionEvent.Unavailable)
            close()
            return@callbackFlow
        }

        // Đặt callback vào thread riêng để xử lý không chặn UI.
        val thread = HandlerThread("motion-sensor-events")
        thread.start()

        val listener = object : SensorEventListener {
            override fun onSensorChanged(event: SensorEvent) {
                if (event.sensor.type != Sensor.TYPE_ACCELEROMETER) {
                    return
                }
                if (event.values.size < 3) return

                // Đọc/copy giá trị ngay trong callback:
                // framework có thể tái sử dụng SensorEvent và values.
                val sample = MotionSample(
                    xMs2 = event.values[0],
                    yMs2 = event.values[1],
                    zMs2 = event.values[2],
                    sensorTimeNanos = event.timestamp,
                    accuracy = accuracyOf(event.accuracy)
                )
                trySend(MotionEvent.Reading(sample))
            }

            override fun onAccuracyChanged(
                sensor: Sensor?,
                accuracy: Int
            ) {
                // Giá trị độ chính xác mới nhất thường đi kèm event.
                // Nếu UI cần thông báo thay đổi accuracy riêng,
                // mở rộng contract MotionEvent rõ ràng.
            }
        }

        var registrationError: DeviceFailureReason? = null
        val registered = try {
            manager.registerListener(
                listener,
                sensor,
                SensorManager.SENSOR_DELAY_UI,
                Handler(thread.looper)
            )
        } catch (denied: SecurityException) {
            registrationError = DeviceFailureReason.ACCESS_DENIED
            false
        } catch (error: RuntimeException) {
            registrationError = DeviceFailureReason.UNKNOWN
            false
        }

        if (!registered) {
            trySend(
                MotionEvent.Failure(
                    registrationError
                        ?: DeviceFailureReason.REGISTRATION_REJECTED
                )
            )
            thread.quitSafely()
            close()
            return@callbackFlow
        }

        awaitClose {
            manager.unregisterListener(listener)
            thread.quitSafely()
        }
    }.buffer(Channel.CONFLATED)

    private fun accuracyOf(value: Int): MotionAccuracy =
        when (value) {
            SensorManager.SENSOR_STATUS_ACCURACY_HIGH ->
                MotionAccuracy.HIGH
            SensorManager.SENSOR_STATUS_ACCURACY_MEDIUM ->
                MotionAccuracy.MEDIUM
            SensorManager.SENSOR_STATUS_ACCURACY_LOW ->
                MotionAccuracy.LOW
            SensorManager.SENSOR_STATUS_UNRELIABLE ->
                MotionAccuracy.UNRELIABLE
            else ->
                MotionAccuracy.UNKNOWN
        }
}
~~~

**Phụ thuộc của mẫu:** Đây là lớp Android dùng **Hilt** để inject Application Context. Nếu không dùng Hilt, bỏ annotation `@Inject`/`@ApplicationContext` và tạo adapter ở composition root với `context.applicationContext`. Tránh giữ Activity Context trong singleton nguồn thiết bị.

**Vì sao dùng HandlerThread?** Listener được đăng ký với một `Handler` đặt trên Looper riêng. Callback không phải thực hiện xử lý nặng trên main thread. Trong callback chỉ tạo một mẫu dữ liệu ngắn và `trySend`; tính toán phức tạp, ghi Room hoặc gọi network nằm ở tầng khác.

**Vì sao copy values ngay?** `SensorEvent` và mảng giá trị đến từ framework có thể được tái sử dụng. Nếu lưu nguyên object để dùng bất đồng bộ sau đó, dữ liệu có thể thay đổi ngoài ý muốn. Tạo `MotionSample` immutable chứa các `Float` đã chụp lại tránh lỗi này.

### 5.3. Tại sao awaitClose là bắt buộc?

Một implementation lỗi:

~~~kotlin
// PSEUDOCODE SAI: đăng ký listener nhưng không hủy đăng ký.
callbackFlow {
    manager.registerListener(listener, sensor, delay)
    // Thiếu awaitClose, không unregister listener.
}
~~~

Khi user đóng màn hình, callback vẫn có thể giữ tham chiếu, làm rò listener/HandlerThread, tốn pin hoặc tiếp tục gửi dữ liệu vào collector đã hủy. **awaitClose** bảo đảm khối cleanup được gọi khi channel đóng hoặc Flow bị cancel trong điều kiện callbackFlow hoạt động bình thường. Khi process bị hệ thống kill bất ngờ, không giả định bất kỳ `finally` nào chắc chắn được chạy; Android sẽ dọn tài nguyên process theo cách khác.

### 5.4. Đăng ký thất bại không phải mẫu gia tốc bằng 0

Nếu không có cảm biến hoặc `registerListener` từ chối, adapter phát **Unavailable/Failure**, không phát `Reading(0f, 0f, 0f)`. Giá trị gia tốc bằng 0 có thể là một mẫu đo hợp lệ trong một số ngữ cảnh; dùng nó làm tín hiệu lỗi sẽ khiến biểu đồ và thuật toán hiểu nhầm.

**Lưu ý khi mở rộng:** Một số loại cảm biến cần quyền hoặc hành vi khác. Ví dụ step counter/step detector thường liên quan `ACTIVITY_RECOGNITION` trên Android 10+, không được suy ra mọi SensorManager API đều không cần runtime permission như accelerometer thông thường.

### 5.5. Thiết bị không hỗ trợ, tháo cảm biến động và lỗi runtime

Mẫu trên xử lý **không có default accelerometer ở thời điểm đăng ký**. Nếu nguồn là thiết bị USB/BLE, camera hoặc cảm biến động có thể biến mất giữa chừng, implementation thật nên phát thêm `Disconnected` hoặc `Failure` theo contract rồi cleanup. Không giữ Flow phát dữ liệu giả cũ để UI tưởng thiết bị vẫn kết nối.

Mã minh họa cố tình không tự retry vô hạn việc đăng ký: quyết định retry, backoff và cho phép người dùng thử lại nằm ở Repository/ViewModel theo tính chất thiết bị. Với sensor đọc liên tục và người dùng rời màn hình, **dừng listener** thường quan trọng hơn cố khởi động lại trong background.

## 6. Fake implementation không cần Android

Muốn kiểm tra thuật toán/UI trên CI không có gia tốc kế, tạo một implementation khác của **cùng MotionDataSource**. Fake không cần import `android.hardware.*`, không cần Context và không cần emulator.

### 6.1. Fake có kịch bản cố định

~~~kotlin
package com.example.notebook.motion

import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.flow

class ScriptedMotionDataSource(
    private val script: List<MotionEvent>
) : MotionDataSource {

    override fun observeMotion(): Flow<MotionEvent> = flow {
        for (event in script) {
            emit(event)
        }
    }
}
~~~

Một kịch bản test:

~~~kotlin
val fake = ScriptedMotionDataSource(
    listOf(
        MotionEvent.Reading(
            MotionSample(
                xMs2 = 0f,
                yMs2 = 0f,
                zMs2 = 9.81f,
                sensorTimeNanos = 1_000_000L,
                accuracy = MotionAccuracy.HIGH
            )
        ),
        MotionEvent.Reading(
            MotionSample(
                xMs2 = 3f,
                yMs2 = 4f,
                zMs2 = 0f,
                sensorTimeNanos = 2_000_000L,
                accuracy = MotionAccuracy.MEDIUM
            )
        )
    )
)
~~~

**Điểm mạnh:** Mỗi lần collector subscribe, fake phát **đúng hai Reading theo thứ tự đã khai báo**. Không có độ trễ ngẫu nhiên, Bluetooth chưa pair hoặc yêu cầu người thử lắc máy theo một góc gần đúng.

**Điểm giới hạn:** Flow được emit rồi kết thúc; fake này không tự mô phỏng nguồn mở liên tục, tín hiệu mất kết nối giữa chừng hay thời gian thực. Các hành vi đó cần một fake điều khiển được.

### 6.2. Fake điều khiển bằng test

~~~kotlin
package com.example.notebook.motion

import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.MutableSharedFlow

class ControllableFakeMotionDataSource : MotionDataSource {

    private val events = MutableSharedFlow<MotionEvent>(
        extraBufferCapacity = 16
    )

    override fun observeMotion(): Flow<MotionEvent> = events

    suspend fun emit(event: MotionEvent) {
        events.emit(event)
    }
}
~~~

Test có thể gửi một Reading, sau đó phát **Unavailable** hoặc **Failure** để kiểm tra chuyển trạng thái UI. Vì `MutableSharedFlow` mặc định có **replay = 0**, dữ liệu gửi trước khi có collector có thể không được nhận. Để test đúng, **bắt đầu collect trước khi gọi fake.emit**; nếu cần replay sample cuối, hãy khai báo hợp đồng và dùng `replay=1` hoặc `StateFlow` phù hợp.

### 6.3. Fake không được nói dối về thứ cần kiểm tra

| Mục tiêu | Fake phù hợp | Kiểm thử bổ sung bắt buộc |
| --- | --- | --- |
| ViewModel hiển thị x/y/z chính xác | Scripted fake. | Không cần cảm biến thật để test format cơ bản. |
| UI xử lý Unavailable/Failure | Fake phát trạng thái tương ứng. | Kiểm tra UI trên thiết bị thiếu cảm biến nếu có. |
| Cancellation làm ngừng upstream | Fake có đếm số collector, kiểm tra cancel. | Instrumented test xác minh SensorManager unregister. |
| Quyền Bluetooth/vị trí | Fake phát PermissionDenied. | Test runtime permission/thiết bị thật. |
| GATT disconnect và reconnect | Fake theo kịch bản kết nối/lỗi. | Thiết bị ngoại vi và thiết bị Android thật. |
| Accuracy, thời điểm và tốc độ cảm biến thực | Fake chỉ cho số liệu dự kiến. | Đo trên nhiều thiết bị và Android version. |

**Fake không chứng minh adapter Android hoạt động.** Nó chứng minh phần **sử dụng dữ liệu thiết bị** hoạt động khi nhận các event đã định nghĩa. Cần cả unit test và thử tích hợp thật để bảo đảm hệ thống toàn diện.

## 7. ViewModel chỉ phụ thuộc interface, không phụ thuộc SensorManager

Tầng ViewModel biến event cảm biến thành trạng thái đủ đơn giản cho UI:

~~~text
MotionDataSource.observeMotion()
           │
           ▼
map: Reading → Live / Unavailable → Unsupported
           │
           ▼
stateIn(viewModelScope, WhileSubscribed)
           │
           ▼
StateFlow<MotionUiState>
           │
           ▼
Compose collectAsStateWithLifecycle()
~~~

### 7.1. Trạng thái UI có phân biệt lỗi rõ ràng

~~~kotlin
package com.example.notebook.motion

sealed interface MotionUiState {
    data object Waiting : MotionUiState
    data class Live(
        val sample: MotionSample,
        val magnitudeMs2: Float
    ) : MotionUiState

    data object Unsupported : MotionUiState
    data class Error(val reason: DeviceFailureReason) : MotionUiState
}
~~~

**Không dùng bộ ba (0, 0, 0) làm trạng thái lỗi**. UI có thể hiển thị một giá trị rất gần 0 trong môi trường khác mà không được hiểu nhầm rằng cảm biến không tồn tại.

### 7.2. Tính độ lớn gia tốc trong lớp không phụ thuộc Android

Độ lớn vector gia tốc:

\[
|a| = \sqrt{a_x^2 + a_y^2 + a_z^2}
\]

Đơn vị theo mẫu là **m/s²**. Phép toán này **không** tự cho biết số bước đi hay quãng đường. Để tránh tràn số khi bình phương Float có giá trị bất thường, tính trung gian qua Double:

~~~kotlin
package com.example.notebook.motion

import kotlin.math.sqrt

fun motionMagnitudeMs2(sample: MotionSample): Float {
    val x = sample.xMs2.toDouble()
    val y = sample.yMs2.toDouble()
    val z = sample.zMs2.toDouble()
    return sqrt(x * x + y * y + z * z).toFloat()
}
~~~

Với mẫu **(3, 4, 0)**, độ lớn là **5 m/s²**; đây là phép tính có thể unit test mà không cần SensorManager.

### 7.3. ViewModel và StateFlow

~~~kotlin
package com.example.notebook.motion

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import dagger.hilt.android.lifecycle.HiltViewModel
import javax.inject.Inject
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.flow.SharingStarted
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.catch
import kotlinx.coroutines.flow.map
import kotlinx.coroutines.flow.stateIn

@HiltViewModel
class MotionViewModel @Inject constructor(
    private val motionSource: MotionDataSource
) : ViewModel() {

    val state: StateFlow<MotionUiState> =
        motionSource.observeMotion()
            .map { event: MotionEvent ->
                when (event) {
                    is MotionEvent.Reading ->
                        MotionUiState.Live(
                            sample = event.sample,
                            magnitudeMs2 =
                                motionMagnitudeMs2(event.sample)
                        )
                    MotionEvent.Unavailable ->
                        MotionUiState.Unsupported
                    is MotionEvent.Failure ->
                        MotionUiState.Error(event.reason)
                }
            }
            .catch { error ->
                if (error is CancellationException) {
                    throw error
                }
                emit(
                    MotionUiState.Error(
                        DeviceFailureReason.UNKNOWN
                    )
                )
            }
            .stateIn(
                scope = viewModelScope,
                started = SharingStarted.WhileSubscribed(
                    stopTimeoutMillis = 0L
                ),
                initialValue = MotionUiState.Waiting
            )
}
~~~

**Điểm quan trọng của WhileSubscribed(0):** Upstream chỉ được collect khi StateFlow có subscriber. Khi màn hình ngừng quan sát vì lifecycle thấp hơn mức cho phép, collection dừng, **callbackFlow bị cancel** và `awaitClose` unregister listener. Khi màn hình được hiển thị lại, có subscriber mới và adapter đăng ký lại.

**Đánh đổi:** Dùng stop timeout bằng 0 giúp dừng ngay, nhưng chuyển màn hình hoặc xoay thiết bị có thể gây unregister/register liên tiếp. Nếu sản phẩm cần tránh đổi quá nhanh, dùng timeout ngắn có chủ đích, ví dụ vài giây, và ghi rõ rằng listener có thể còn hoạt động trong khoảng đó; đừng mô tả là “hủy ngay” nếu dùng grace period.

**Không tự gọi collect trong `init` thêm lần nữa** nếu đã dùng `stateIn`. Làm như vậy có thể tạo thêm một collector, đăng ký listener thứ hai và giữ nó sau khi UI ngừng quan sát.

### 7.4. Compose chỉ hiển thị trạng thái

~~~kotlin
package com.example.notebook.motion

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import java.util.Locale

@Composable
fun MotionScreen(viewModel: MotionViewModel) {
    val ui by viewModel.state.collectAsStateWithLifecycle()

    Column(
        modifier = Modifier.padding(16.dp),
        verticalArrangement = Arrangement.spacedBy(10.dp)
    ) {
        Text("Gia tốc thiết bị")
        when (val current = ui) {
            MotionUiState.Waiting ->
                Text("Đang chờ mẫu đo đầu tiên...")

            MotionUiState.Unsupported ->
                Text("Thiết bị không hỗ trợ accelerometer.")

            is MotionUiState.Error ->
                Text("Không đọc được cảm biến. Hãy kiểm tra thiết bị.")

            is MotionUiState.Live -> {
                val sample = current.sample
                Text(
                    "x = " + String.format(
                        Locale.getDefault(), "%.2f", sample.xMs2
                    ) + " m/s²"
                )
                Text(
                    "y = " + String.format(
                        Locale.getDefault(), "%.2f", sample.yMs2
                    ) + " m/s²"
                )
                Text(
                    "z = " + String.format(
                        Locale.getDefault(), "%.2f", sample.zMs2
                    ) + " m/s²"
                )
                Text(
                    "|a| = " + String.format(
                        Locale.getDefault(),
                        "%.2f",
                        current.magnitudeMs2
                    ) + " m/s²"
                )
                Text("Độ chính xác: " + sample.accuracy.name)
            }
        }
    }
}
~~~

**Không gọi SensorManager từ Composable**, không đăng ký listener trong thân hàm composable và không dùng `LaunchedEffect(Unit)` để tạo một scope vô hạn tách khỏi lifecycle mà không cleanup. Compose chỉ cần render StateFlow; thiết bị được quản lý ở adapter.

**Về localization:** Tên enum trong ví dụ giúp quan sát test; sản phẩm thực tế nên ánh xạ **độ chính xác/loại lỗi** sang `stringResource` hoặc resource được dịch, thay vì hiển thị tên enum tiếng Anh hoặc thông báo lỗi nội bộ.

## 8. Dependency injection: chuyển nguồn thật sang nguồn giả

Có hai lựa chọn phổ biến: **tiêm thủ công ở composition root** hoặc **dùng Hilt/Dagger**. Điều quan trọng là **ViewModel chỉ nhận interface**, không tự tạo implementation cụ thể.

### 8.1. Hilt binding cho ứng dụng thật

~~~kotlin
package com.example.notebook.motion

import dagger.Binds
import dagger.Module
import dagger.hilt.InstallIn
import dagger.hilt.components.SingletonComponent

@Module
@InstallIn(SingletonComponent::class)
abstract class MotionBindings {
    @Binds
    abstract fun bindMotionDataSource(
        implementation: AndroidMotionDataSource
    ): MotionDataSource
}
~~~

Khi ứng dụng có cấu hình Hilt đúng, Hilt tạo `AndroidMotionDataSource` qua constructor `@Inject` và truyền vào `MotionViewModel`. Các phần cần chuẩn bị:

- Application dùng Hilt và Activity/Fragment phù hợp có annotation đúng.
- Gradle dependencies/plugin/compiler Hilt tương thích phiên bản Kotlin/Android.
- Khi dùng navigation Compose, tạo ViewModel qua cơ chế Hilt tương thích phiên bản thư viện.
- Nếu source hoặc repository có scope singleton, xác định rõ **scope của đối tượng** và **scope của sensor registration** là hai việc khác nhau. Singleton adapter không nên tự đăng ký listener ngay trong constructor.

**Không cần một Hilt Module cho mọi interface nhỏ** nếu dự án đã có composition root thủ công rõ ràng. Nhưng ở dự án nhiều tính năng thiết bị, DI giúp thay fake cho integration test và gom cách cấp dependency về một chỗ.

### 8.2. Tiêm thủ công trong bài test

Constructor của ViewModel vẫn có thể nhận fake:

~~~kotlin
val source: MotionDataSource = ScriptedMotionDataSource(
    listOf(MotionEvent.Unavailable)
)

val viewModel = MotionViewModel(source)
~~~

**Lưu ý:** Việc tạo ViewModel trực tiếp trong JVM test cần cấu hình **Main dispatcher** nếu ViewModel dùng `viewModelScope`. Mục kiểm thử ở phần sau sẽ dùng `kotlinx-coroutines-test` để điều khiển dispatcher.

### 8.3. Bảng so sánh đường đi khi chạy thật và khi test

| Thành phần | Thiết bị thật | Test JVM không có Android |
| --- | --- | --- |
| Dữ liệu đầu vào | SensorManager callbacks. | List sự kiện hoặc MutableSharedFlow. |
| Interface | MotionDataSource. | **Cùng MotionDataSource**. |
| Chuyển đổi nghiệp vụ | motionMagnitudeMs2/Repository. | **Cùng code production**. |
| ViewModel | MotionViewModel. | **Cùng MotionViewModel**. |
| Trạng thái | MotionUiState. | **Cùng MotionUiState**. |
| UI Compose | collectAsStateWithLifecycle. | Logic mapping có thể test JVM; UI render test trên Android. |

**Không tạo một ViewModel giả khác hẳn ViewModel production** chỉ để test cho qua. Giá trị lớn nhất của ranh giới interface là dùng lại chính code mapping và state production với đầu vào được kiểm soát.

### 8.4. Tránh service locator ngầm trong ViewModel

Đây là kiểu code khó kiểm thử:

~~~kotlin
// Ví dụ không nên dùng trong ViewModel.
class BadMotionViewModel(
    private val context: android.content.Context
) : ViewModel() {
    private val manager = context.getSystemService(
        android.content.Context.SENSOR_SERVICE
    ) as android.hardware.SensorManager
}
~~~

ViewModel giờ biết Context và framework, dễ phụ thuộc thiết bị thật, khó tái sử dụng và dễ quản lý listener sai vòng đời. **Sửa:** nhận `MotionDataSource`; để adapter giữ Application Context và cleanup.

## 9. Unit test: thay nguồn thật bằng fake, không cần cảm biến

Phần lớn hành vi cần kiểm tra—mapping giá trị, trạng thái Unavailable, cách xử lý lỗi và đóng subscription—không cần thiết bị vật lý. Các test dưới đây chạy trên JVM với **JUnit** và **kotlinx-coroutines-test**, không gọi `android.hardware.SensorManager`.

### 9.1. Test công thức chuyển dữ liệu

~~~kotlin
package com.example.notebook.motion

import org.junit.Assert.assertEquals
import org.junit.Test

class MotionMathTest {
    @Test
    fun magnitudeOfThreeFourZeroIsFive() {
        val sample = MotionSample(
            xMs2 = 3f,
            yMs2 = 4f,
            zMs2 = 0f,
            sensorTimeNanos = 2_000_000L,
            accuracy = MotionAccuracy.MEDIUM
        )

        assertEquals(
            5f,
            motionMagnitudeMs2(sample),
            0.0001f
        )
    }
}
~~~

**Lợi ích:** Test nhanh và quyết định. Nó không cần người thử xoay máy cho trùng mẫu (3, 4, 0), vì mục tiêu ở đây chỉ là xác minh thuật toán.

### 9.2. Test ScriptedMotionDataSource

~~~kotlin
package com.example.notebook.motion

import kotlinx.coroutines.flow.toList
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertEquals
import org.junit.Test

class ScriptedMotionDataSourceTest {
    @Test
    fun emitsReadingsThenUnavailableInDeclaredOrder() = runTest {
        val first = MotionEvent.Reading(
            MotionSample(
                0f, 0f, 9.81f,
                1_000L, MotionAccuracy.HIGH
            )
        )
        val second = MotionEvent.Reading(
            MotionSample(
                3f, 4f, 0f,
                2_000L, MotionAccuracy.LOW
            )
        )
        val script = listOf(
            first, second, MotionEvent.Unavailable
        )
        val source = ScriptedMotionDataSource(script)

        val actual = source.observeMotion().toList()

        assertEquals(script, actual)
    }
}
~~~

**Kiểm thử này xác minh contract fake**, không xác minh SensorManager thực. Sự kiện kết thúc Unavailable trong script là một kịch bản được **chủ động** đưa vào test; accelerometer framework có thể không phát chính xác chuỗi đó ngoài đời.

### 9.3. Test ViewModel bằng dispatcher kiểm soát được

ViewModel dùng `viewModelScope` dựa trên Main dispatcher. Trong JVM test, đặt Main bằng test dispatcher và **luôn reset sau test**:

~~~kotlin
package com.example.notebook.motion

import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.cancel
import kotlinx.coroutines.flow.collect
import kotlinx.coroutines.launch
import kotlinx.coroutines.test.UnconfinedTestDispatcher
import kotlinx.coroutines.test.resetMain
import kotlinx.coroutines.test.runCurrent
import kotlinx.coroutines.test.runTest
import kotlinx.coroutines.test.setMain
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

@OptIn(ExperimentalCoroutinesApi::class)
class MotionViewModelTest {
    @Test
    fun usesFakeAndExposesLatestSample() = runTest {
        Dispatchers.setMain(UnconfinedTestDispatcher(testScheduler))

        try {
            val fake = ControllableFakeMotionDataSource()
            val vm = MotionViewModel(fake)
            val states = mutableListOf<MotionUiState>()

            // Bắt đầu quan sát trước khi fake phát event.
            val collector = backgroundScope.launch(
                UnconfinedTestDispatcher(testScheduler)
            ) {
                vm.state.collect { states += it }
            }

            fake.emit(
                MotionEvent.Reading(
                    MotionSample(
                        3f, 4f, 0f,
                        123_000L,
                        MotionAccuracy.HIGH
                    )
                )
            )
            runCurrent()

            val latest = vm.state.value
            assertTrue(latest is MotionUiState.Live)
            assertEquals(
                5f,
                (latest as MotionUiState.Live).magnitudeMs2,
                0.0001f
            )

            fake.emit(MotionEvent.Unavailable)
            runCurrent()
            assertEquals(
                MotionUiState.Unsupported,
                vm.state.value
            )

            collector.cancel()
        } finally {
            Dispatchers.resetMain()
        }
    }
}
~~~

**Lưu ý dependency:** Test cần `kotlinx-coroutines-test` với phiên bản tương thích coroutines chính của dự án và JUnit 4 hoặc cơ chế test tương ứng. Mẫu import `kotlinx.coroutines.cancel` không bắt buộc nếu chỉ gọi `collector.cancel()`; có thể bỏ import thừa khi IDE sắp xếp.

**Vì sao dùng backgroundScope và UnconfinedTestDispatcher?** Để collector được bật trước khi fake phát event và được hủy theo test, không khiến `runTest` chờ vô hạn một Flow không kết thúc. Với một số phiên bản coroutines-test, có thể thay bằng StandardTestDispatcher kết hợp `runCurrent()`/turbine; điều quan trọng là kiểm soát scheduler.

### 9.4. Test lifecycle: active collector về 0 sau hủy

Có thể viết fake đếm số lượng subscription còn hoạt động:

~~~kotlin
package com.example.notebook.motion

import java.util.concurrent.atomic.AtomicInteger
import kotlinx.coroutines.awaitCancellation
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.flow

class CountingMotionDataSource : MotionDataSource {
    val activeCollectors = AtomicInteger(0)

    override fun observeMotion(): Flow<MotionEvent> = flow {
        activeCollectors.incrementAndGet()
        try {
            emit(MotionEvent.Unavailable)
            awaitCancellation()
        } finally {
            activeCollectors.decrementAndGet()
        }
    }
}
~~~

Unit test:

~~~kotlin
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.cancelAndJoin
import kotlinx.coroutines.launch
import kotlinx.coroutines.test.UnconfinedTestDispatcher
import kotlinx.coroutines.test.resetMain
import kotlinx.coroutines.test.runCurrent
import kotlinx.coroutines.test.runTest
import kotlinx.coroutines.test.setMain
import org.junit.Assert.assertEquals
import org.junit.Test

@OptIn(ExperimentalCoroutinesApi::class)
class MotionSubscriptionTest {
    @Test
    fun stoppingUiCollectionStopsUpstream() = runTest {
        Dispatchers.setMain(UnconfinedTestDispatcher(testScheduler))
        try {
            val source = CountingMotionDataSource()
            val vm = MotionViewModel(source)
            val job = backgroundScope.launch(
                UnconfinedTestDispatcher(testScheduler)
            ) {
                vm.state.collect { /* chỉ giữ subscription */ }
            }
            runCurrent()
            assertEquals(1, source.activeCollectors.get())

            job.cancelAndJoin()
            runCurrent()
            assertEquals(0, source.activeCollectors.get())
        } finally {
            Dispatchers.resetMain()
        }
    }
}
~~~

**Test này chứng minh cách ViewModel/Flow đóng upstream** khi không còn subscriber, chứ không chứng minh Android SensorManager đã gọi `unregisterListener` đúng. Phải bổ sung integration/instrumented test cho adapter thật.

### 9.5. Test cả kịch bản nguồn ném exception

Một adapter có thể ném exception khi phần cứng tạm lỗi. Fake:

~~~kotlin
class ThrowingMotionDataSource : MotionDataSource {
    override fun observeMotion(): Flow<MotionEvent> =
        kotlinx.coroutines.flow.flow {
            throw IllegalStateException("fake sensor failure")
        }
}
~~~

Kết quả kỳ vọng là ViewModel chuyển sang `MotionUiState.Error(UNKNOWN)` thay vì crash UI. Đừng swallow `CancellationException`; khi collector bị hủy, Flow cần thực sự kết thúc. Test cũng nên phát `Failure(ACCESS_DENIED)` và xác minh thông điệp UI phù hợp nhưng không bịa quyền cho accelerometer.

## 10. Quản lý lifecycle: bật quan sát khi cần, dừng khi không dùng

### 10.1. Rủi ro khi quên unregister

~~~text
Vào màn hình MotionScreen
        └── register SensorEventListener #1
Rời màn hình
        └── quên unregister #1
Vào lại màn hình
        └── register SensorEventListener #2
Rời màn hình
        └── quên unregister #2
...
~~~

Hậu quả có thể là tốn pin, callback trùng, xử lý thừa, giữ tham chiếu hoặc tài nguyên theo process lâu hơn dự kiến. Đặc biệt với camera/BLE/GPS, chi phí lớn hơn cảm biến gia tốc.

### 10.2. Scope theo UI và lifecycle-aware collection

Sử dụng:

~~~text
Composable collectAsStateWithLifecycle()
      │  Lifecycle ở STARTED trở lên
      ▼
StateFlow có subscriber
      │
      ▼
WhileSubscribed bắt đầu collect upstream
      │
      ▼
callbackFlow đăng ký listener

Lifecycle xuống STOPPED:
      │
      ▼
Collector Compose dừng
      │
      ▼
WhileSubscribed(0) dừng upstream
      │
      ▼
awaitClose unregister listener
~~~

Nếu dùng Fragment XML, thay Compose collection bằng `viewLifecycleOwner.lifecycleScope` với `repeatOnLifecycle(STARTED)` hoặc chính sách tương đương. **Không** collect dữ liệu cảm biến cần dừng cùng View bằng `fragment.lifecycleScope` nếu Fragment còn trong back stack nhưng View đã bị hủy.

### 10.3. Khi màn hình tạm mất focus

Giữa `STARTED` và `RESUMED`, một màn hình có thể còn hiển thị một phần nhưng không được tương tác trực tiếp. **collectAsStateWithLifecycle** mặc định thường collect từ STARTED; nếu yêu cầu chỉ đọc cảm biến lúc màn hình RESUMED, cấu hình lifecycle min active state tương ứng và xác minh callback khi app đa cửa sổ.

**Không đọc cảm biến liên tục chỉ vì ViewModel còn sống**. ViewModel có thể tồn tại qua rotation hoặc ở back stack; vòng đời subscription là thứ quyết định việc framework listener còn hoạt động.

### 10.4. Khi cần đọc trong background

Một số use case cảm biến/thiết bị có mục đích background thật, nhưng không được đạt điều đó bằng cách giữ một `GlobalScope` hoặc singleton collector suốt đời app.

Cần xác định:

- Người dùng có chủ động bắt đầu một phiên đo dài hay không?
- Android version và quyền cho loại dữ liệu có cho phép thu thập nền không?
- Có cần foreground service phù hợp, notification, thời hạn và khả năng user dừng không?
- Nếu dữ liệu có thể hoãn, có thể lưu snapshot vào Room và dùng WorkManager cho việc **đồng bộ** thay vì đọc sensor liên tục không?
- Khi process bị hệ thống kill, yêu cầu có cần resume không? Nếu có, trạng thái phiên đo/checkpoint cần nằm trong kho bền vững.

**WorkManager phù hợp xử lý dữ liệu đã lưu hoặc công việc trì hoãn**, không tự biến cảm biến thành nguồn continuous sampling đáng tin cậy sau process death. Tương tự, service không tự tạo một worker thread; phải quản lý cancellation và tài nguyên.

### 10.5. Không rò rỉ Context hay callback vào ViewModel

Adapter dùng **Application Context**, không giữ reference tới Activity/Compose view trong listener. Callback chỉ gửi domain event, không gọi trực tiếp `TextView.setText`, không điều hướng màn hình từ callback cảm biến. ViewModel nhận event và phát UI state theo luồng riêng.

Nếu user đổi tài khoản hoặc đóng tính năng, hủy subscription và loại các event cũ từ nguồn trước; không cho một callback BLE/location của A cập nhật UI của B chỉ vì cùng màn hình được tái sử dụng.

## 11. Mở rộng ranh giới interface sang Bluetooth, vị trí, camera và NFC

Gia tốc chỉ là một ví dụ. Cách tách nguồn dữ liệu có thể áp dụng cho nhiều API thiết bị, nhưng **contract của mỗi năng lực cần khác nhau**. Đừng tạo một interface khổng lồ `DeviceEverythingManager` với mọi hàm camera, GPS, NFC, Bluetooth trong cùng một lớp.

### 11.1. Thiết kế theo năng lực, không theo tên framework

| Năng lực cần trong ứng dụng | Interface đề xuất | Implementation Android có thể dùng | Fake cần mô phỏng |
| --- | --- | --- | --- |
| Đọc gia tốc đang hiển thị | MotionDataSource | SensorManager. | Reading, Unavailable, Failure. |
| Tìm thiết bị BLE gần đó | NearbyDeviceScanner | BluetoothLeScanner. | Scan started, Found, BluetoothOff, PermissionRequired, Failure. |
| Đọc vị trí hiện tại | CurrentLocationSource | Fused Location Provider hoặc LocationManager. | Có tọa độ, timeout, permission denied, không có vị trí. |
| Quan sát vị trí liên tục | LocationUpdatesSource | Location callback/Flow adapter. | Chuỗi tọa độ theo thời gian, mất tín hiệu và cancel. |
| Chụp một ảnh theo yêu cầu | PhotoCaptureSource | CameraX ImageCapture hoặc camera API được chọn. | Thành công với URI test, user cancel, camera error. |
| Quét thẻ NFC khi Activity đang foreground | NfcTagReader | NfcAdapter/reader mode. | Tag detected, no NFC, user rời màn hình. |
| Đọc dữ liệu từ USB/thiết bị ngoại vi | PeripheralDataSource | USB Host/Bluetooth/socket SDK tương ứng. | Kết nối, mất kết nối, lỗi protocol và dữ liệu được đóng khung. |

**Mọi interface cùng dùng một nguyên tắc:** Trả về **kiểu dữ liệu có nghĩa với ứng dụng**, thay vì expose những callback/object khó quản lý của framework.

### 11.2. Ví dụ interface BLE không import BluetoothGatt

~~~kotlin
package com.example.notebook.nearby

import kotlinx.coroutines.flow.Flow

data class NearbyDevice(
    val stableDisplayId: String,
    val displayName: String?,
    val signalRssiDbm: Int
)

sealed interface NearbyScanEvent {
    data object Starting : NearbyScanEvent
    data class Found(val device: NearbyDevice) : NearbyScanEvent
    data object BluetoothDisabled : NearbyScanEvent
    data object PermissionRequired : NearbyScanEvent
    data class Failed(val code: String) : NearbyScanEvent
}

interface NearbyDeviceScanner {
    fun scan(): Flow<NearbyScanEvent>
}
~~~

Fake:

~~~kotlin
class FakeNearbyDeviceScanner : NearbyDeviceScanner {
    override fun scan(): Flow<NearbyScanEvent> =
        kotlinx.coroutines.flow.flowOf(
            NearbyScanEvent.Starting,
            NearbyScanEvent.Found(
                NearbyDevice(
                    stableDisplayId = "demo-device-1",
                    displayName = "Thiết bị minh họa",
                    signalRssiDbm = -55
                )
            ),
            NearbyScanEvent.BluetoothDisabled
        )
}
~~~

**Về định danh BLE:** `stableDisplayId` là một ID ứng dụng đã quyết định dùng trong giao diện hoặc repository; không được mặc định địa chỉ MAC/BLE address là ổn định hoặc được phép đọc trên mọi Android version. Thiết bị có thể dùng địa chỉ ngẫu nhiên/thay đổi để bảo vệ riêng tư. Nếu cần nhận diện dài hạn, phải thiết kế pairing hoặc identity của thiết bị theo giao thức được hỗ trợ.

**Về scan:** BLE scanning không chỉ là stream vô hạn. Android có quyền runtime, throttle, scan duration, callback onScanFailed, trạng thái Bluetooth tắt, yêu cầu dừng quét và giới hạn background. Fake thể hiện logic UI; kiểm thử adapter thật vẫn phải diễn ra trên thiết bị phù hợp.

### 11.3. Quyền truy cập thay đổi theo loại dữ liệu

Không thể suy từ accelerometer rằng mọi nguồn thiết bị đều mở được ngay.

| Nguồn | Điều cần kiểm tra |
| --- | --- |
| Accelerometer | Hardware available, sampling rate, lifecycle, hạn chế background; thông thường không cần runtime permission riêng. |
| Step counter / detector | Quyền activity recognition theo API/target, thiết bị có sensor hay không. |
| Bluetooth LE scanning | Bluetooth enabled, `BLUETOOTH_SCAN`/quyền liên quan trên Android 12+ và quyền/điều kiện location trên các bản cũ theo use case. |
| Vị trí | Quyền coarse/fine, approximate/precise, foreground/background, settings và provider; không coi một permission granted là bảo đảm có fix. |
| Camera | Quyền và camera availability, lifecycle CameraX, user cancellation, output URI và xử lý file theo API. |
| NFC | NFC hardware/enabled, foreground Activity/reader mode, tag technology, sự kiện tag bị rời khỏi vùng quét. |
| USB | Thiết bị/permission từ UsbManager, trạng thái detach, giao thức và giới hạn nguồn điện. |

**Quyền hệ thống là quyết định bảo mật của người dùng**, không phải dữ liệu mà fake có thể “giả lập để bypass”. Trong unit test bạn có thể phát `PermissionRequired`; trên Android thật vẫn phải gọi permission flow và xử lý lựa chọn từ chối.

### 11.4. Không đưa Activity Result launcher vào interface domain

Một interface đọc vị trí không nên nhận `ActivityResultLauncher` hoặc `Composable`:

~~~text
Compose/Activity
    └── kiểm tra/đề nghị quyền bằng API Android phù hợp
              │
              ▼
          Permission granted?
              ├── Không → UI giải thích/fallback
              └── Có → gọi LocationDataSource
                            │
                            ▼
                        Location reading
~~~

Một số adapter vẫn cần kiểm tra `SecurityException` ngay lúc sử dụng vì quyền có thể bị thu hồi sau lần check; **kiểm tra trước không thay thế việc bắt lỗi lúc thao tác**. Nhưng việc hiển thị dialog runtime permission vẫn thuộc Activity/UI coordinator có lifecycle thích hợp.

### 11.5. Camera/NFC có lifecycle khác cảm biến

Với CameraX, không nên chuyển toàn bộ `ImageProxy` vào StateFlow UI: object này yêu cầu `close()`, việc không đóng có thể chặn pipeline camera. Nếu cần xử lý frame, thực hiện ở analyzer và trả ra **kết quả domain bất biến**, có ownership và cleanup rõ.

Với NFC reader mode, đăng ký thường phụ thuộc Activity foreground. Nếu user rời Activity, phải disable reader mode tương ứng; WorkManager không thể tự “quét NFC nền” giống một tiến trình đồng bộ. Fake nên mô phỏng sự kiện tag đọc thành công, không phát tag giả khi giao diện không còn được phép quét.

### 11.6. Một interface không cần giống 1:1 với Android API

Interface tốt có thể có các phương thức:

~~~kotlin
interface CurrentLocationSource {
    suspend fun getCurrentLocation(): LocationResult
}
~~~

Không cần expose `requestLocationUpdates()`, `removeUpdates()`, `Looper`, `LocationCallback` nếu nghiệp vụ chỉ cần **một lần lấy vị trí**. Ngược lại, nếu ứng dụng thật sự cần **stream vị trí**, Flow cùng cancellation là contract phù hợp hơn.

**Tách theo use case giúp fake nhỏ và sát yêu cầu**. Đừng tạo một interface generic `getDeviceData(): Any?` rồi ép kiểu ở ViewModel; như vậy mất khả năng kiểm tra type và lỗi tại thời điểm biên dịch.

## 12. Nhận biết khả năng thiết bị và quyền trước khi thu thập

Sự hiện diện của một API trong SDK **không bảo đảm** mọi điện thoại có phần cứng hoặc dịch vụ hỗ trợ.

### 12.1. Ba trường hợp cần báo khác nhau

~~~text
Ứng dụng muốn đọc dữ liệu thiết bị
             │
             ▼
Thiết bị có năng lực tương ứng không?
   ├── Không → Unavailable / Unsupported
   └── Có
        │
        ▼
Người dùng đã cấp quyền cần thiết chưa?
   ├── Chưa → PermissionRequired
   └── Có
        │
        ▼
Nguồn có sẵn sàng và kết nối không?
   ├── Không → TemporarilyUnavailable / Disconnected
   └── Có → Reading / Result
~~~

**Thiếu quyền ≠ không có phần cứng.** Nếu người dùng từ chối location permission, không báo “Điện thoại không có GPS”; nếu Bluetooth đang tắt, không báo “Không tìm thấy thiết bị nào” như thể scan đã chạy thành công.

### 12.2. Thiết kế một kiểu kết quả giàu nghĩa

Với nguồn vị trí một lần:

~~~kotlin
data class GeoPoint(
    val latitude: Double,
    val longitude: Double,
    val accuracyMeters: Float
)

sealed interface LocationResult {
    data class Found(val point: GeoPoint) : LocationResult
    data object PermissionRequired : LocationResult
    data object LocationDisabled : LocationResult
    data object NoFix : LocationResult
    data class Failed(val reason: String) : LocationResult
}

interface CurrentLocationSource {
    suspend fun getCurrentLocation(): LocationResult
}
~~~

Một fake có thể trả:

~~~kotlin
class FakeLocationSource(
    private val result: LocationResult
) : CurrentLocationSource {
    override suspend fun getCurrentLocation(): LocationResult = result
}
~~~

**Lưu ý:** Các giá trị latitude/longitude là **dữ liệu vị trí cá nhân có thể nhạy cảm**. Đoạn code định nghĩa model, không có chức năng truy cập vị trí người dùng. Nếu ứng dụng thực sự thu thập vị trí, cần giải thích mục đích, xin quyền đúng lúc, giới hạn retention, bảo vệ dữ liệu local/server và tôn trọng trạng thái approximate/precise. Đừng tự gửi tọa độ lên server khi người dùng chỉ yêu cầu xem vị trí trên màn hình.

### 12.3. Đừng biến exception framework thành một chuỗi UI duy nhất

Đây là cách làm mơ hồ:

~~~kotlin
// Pseudocode: không nên làm với mọi lỗi phần cứng.
catch (error: Exception) {
    emit(DeviceError("Không có thiết bị"))
}
~~~

Một lỗi permission, timeout, thiết bị ngắt kết nối và dữ liệu malformed cần hành động khác nhau. Adapter nên ánh xạ sang **mã lỗi/domain state có thể xử lý**, ViewModel mới chuyển thành thông điệp thích hợp. Khi xuất log, không đưa tọa độ, định danh thiết bị, token ghép nối hoặc payload nhạy cảm nếu không cần thiết.

## 13. Lưu dữ liệu cảm biến vào Room theo hành động rõ ràng

Ứng dụng sổ tay có thể cho phép người dùng bấm **“Lưu mẫu đo này”** để ghi lại một thí nghiệm. **Không nên tự động lưu mọi sample** chỉ vì adapter phát Flow: điều đó có thể tạo hàng nghìn dòng database, tăng pin/dung lượng và thu thập dữ liệu vượt mục đích người dùng.

### 13.1. Tách quyết định lưu khỏi nguồn sensor

~~~text
AndroidMotionSource / FakeMotionSource
              │
              ▼
       MotionViewModel
              │
        Người dùng xem
              │
              ▼
    Người dùng nhấn "Lưu mẫu"
              │
              ▼
       SnapshotRepository
              │
              ▼
     Room transaction commit
              │
              ▼
    ViewModel báo "Đã lưu local"
              │
              ▼
    WorkManager sync về sau nếu sản phẩm có tính năng đó
~~~

**Nguồn thiết bị không được tự quyết định gửi API hoặc lưu dữ liệu cá nhân**. Adapter cung cấp mẫu đo; Repository thực hiện chính sách lưu/đồng bộ, ViewModel nhận sự kiện người dùng và cập nhật UI.

### 13.2. Định nghĩa thời gian có thể giả lập

`sensorTimeNanos` dùng cho thời gian đo tương đối, không phải thời điểm lịch. Nếu lưu ngày/giờ người dùng nhấn Lưu, inject clock:

~~~kotlin
package com.example.notebook.motion.storage

fun interface WallClock {
    fun nowEpochMillis(): Long
}

class SystemWallClock : WallClock {
    override fun nowEpochMillis(): Long =
        System.currentTimeMillis()
}

class FakeWallClock(
    private val fixedMillis: Long
) : WallClock {
    override fun nowEpochMillis(): Long = fixedMillis
}
~~~

FakeClock giúp test kết quả `savedAtEpochMillis` không phụ thuộc giờ máy chạy test hoặc timezone. Không dùng thời gian thành nonce/ID bảo mật nếu giao thức yêu cầu unique/khó đoán; đây chỉ là timestamp hiển thị.

### 13.3. Room Entity và DAO

~~~kotlin
package com.example.notebook.motion.storage

import androidx.room.Dao
import androidx.room.Entity
import androidx.room.Index
import androidx.room.Insert
import androidx.room.PrimaryKey
import androidx.room.Query
import kotlinx.coroutines.flow.Flow

@Entity(
    tableName = "motion_snapshots",
    indices = [Index(value = ["accountId", "savedAtEpochMillis"])]
)
data class MotionSnapshotEntity(
    @PrimaryKey val snapshotId: String,
    val accountId: String,
    val xMs2: Float,
    val yMs2: Float,
    val zMs2: Float,
    val sensorTimeNanos: Long,
    val savedAtEpochMillis: Long
)

@Entity(
    tableName = "motion_outbox",
    indices = [Index(value = ["accountId", "operationId"])]
)
data class MotionOutboxEntity(
    @PrimaryKey val operationId: String,
    val accountId: String,
    val snapshotId: String,
    val state: String = "PENDING"
)

@Dao
interface MotionSnapshotDao {
    @Insert
    suspend fun insert(snapshot: MotionSnapshotEntity)

    @Query(
        "SELECT * FROM motion_snapshots " +
            "WHERE accountId = :accountId " +
            "ORDER BY savedAtEpochMillis DESC"
    )
    fun observeForAccount(
        accountId: String
    ): Flow<List<MotionSnapshotEntity>>
}

@Dao
interface MotionOutboxDao {
    @Insert
    suspend fun insert(operation: MotionOutboxEntity)

    @Query(
        "SELECT COUNT(*) FROM motion_outbox " +
            "WHERE accountId = :accountId AND state = 'PENDING'"
    )
    suspend fun countPending(accountId: String): Int
}
~~~

**Dữ liệu minh họa đơn giản:** Đây là các Entity/DAO tối thiểu. Để dùng Room, còn cần lớp `@Database`, Room compiler/KSP tương thích, migration, schema/version, transaction và cấu hình dependency injection. Với dữ liệu nhạy cảm hơn accelerometer, phải đánh giá mã hóa, retention và backup; không mặc định một database là nơi thích hợp cho mọi nguồn thiết bị.

### 13.4. Repository commit trước khi enqueue WorkManager

~~~kotlin
package com.example.notebook.motion.storage

import androidx.room.RoomDatabase
import androidx.room.withTransaction
import com.example.notebook.motion.MotionSample
import java.util.UUID
import kotlinx.coroutines.CancellationException

interface SnapshotSyncScheduler {
    /** Yêu cầu đồng bộ, không hứa chạy ngay. */
    fun requestSync(accountId: String)
}

data class SnapshotSaveReceipt(
    val snapshotId: String,
    val localSaved: Boolean,
    val syncScheduled: Boolean
)

class MotionSnapshotRepository(
    private val database: RoomDatabase,
    private val snapshots: MotionSnapshotDao,
    private val outbox: MotionOutboxDao,
    private val scheduler: SnapshotSyncScheduler,
    private val clock: WallClock
) {
    suspend fun saveChosenSample(
        accountId: String,
        sample: MotionSample
    ): SnapshotSaveReceipt {
        require(accountId.isNotBlank())

        val snapshotId = UUID.randomUUID().toString()
        val operationId = UUID.randomUUID().toString()
        val nowMillis = clock.nowEpochMillis()

        database.withTransaction {
            snapshots.insert(
                MotionSnapshotEntity(
                    snapshotId = snapshotId,
                    accountId = accountId,
                    xMs2 = sample.xMs2,
                    yMs2 = sample.yMs2,
                    zMs2 = sample.zMs2,
                    sensorTimeNanos = sample.sensorTimeNanos,
                    savedAtEpochMillis = nowMillis
                )
            )
            outbox.insert(
                MotionOutboxEntity(
                    operationId = operationId,
                    accountId = accountId,
                    snapshotId = snapshotId
                )
            )
        }

        // Room đã commit. Scheduler là một bước khác,
        // không tạo transaction nguyên tử với database Room.
        val scheduled = try {
            scheduler.requestSync(accountId)
            true
        } catch (cancel: CancellationException) {
            throw cancel
        } catch (error: RuntimeException) {
            false
        }

        return SnapshotSaveReceipt(
            snapshotId = snapshotId,
            localSaved = true,
            syncScheduled = scheduled
        )
    }

    suspend fun reconcilePending(accountId: String) {
        if (outbox.countPending(accountId) > 0) {
            scheduler.requestSync(accountId)
        }
    }
}
~~~

**Bất biến dữ liệu:** Snapshot và operation của outbox được ghi trong **cùng Room transaction**; scheduler chỉ được gọi **sau commit**. Nếu app chết giữa commit và enqueue, một luồng `reconcilePending` khi ứng dụng/Worker hoạt động lại có thể tìm operation PENDING rồi enqueue lại. Đây là lý do WorkManager không thay thế database nghiệp vụ.

**Không nói “đã đồng bộ” chỉ vì `syncScheduled=true`**. Lịch WorkManager có thể bị trì hoãn vì mất mạng, quota hoặc trạng thái hệ thống; chỉ sau khi backend ACK đúng operation mới có thể đánh dấu đồng bộ thành công.

### 13.5. Fake hỗ trợ test repository mà không cần sensor

Trong test, dùng:

~~~kotlin
val fakeClock = FakeWallClock(
    fixedMillis = 1_700_000_000_000L
)
val sample = MotionSample(
    3f, 4f, 0f, 123_456L, MotionAccuracy.HIGH
)
~~~

Fake cho **nguồn mẫu** và fake cho **clock** là hai dependency khác nhau. Với DAO Room in-memory và fake scheduler ghi lại số lần `requestSync`, test có thể xác minh:

- Repository lưu đúng giá trị x/y/z, sensor timestamp và wall time đã inject.
- Snapshot và outbox thuộc cùng accountId.
- Nếu outbox insert lỗi, Room transaction rollback cả snapshot.
- Nếu scheduler lỗi sau commit, dữ liệu vẫn còn trong Room và receipt nói `localSaved=true`, `syncScheduled=false`.
- Lần reconcile tiếp theo enqueue lại nhưng **không tạo snapshot mới** hoặc operationId mới.

**Không cần bật accelerometer thật để test một Room transaction.** Đó chính là giá trị của tách nguồn dữ liệu.

## 14. WorkManager sử dụng dữ liệu đã lưu, không tự giữ callback cảm biến

Một Worker đồng bộ thường chỉ cần đọc các snapshot/outbox đã commit:

~~~text
MotionSource → User chọn Lưu → Room
                                   │
                                   ▼
                         WorkManager với constraints
                                   │
                                   ▼
                         Worker đọc outbox theo account
                                   │
                                   ▼
                         API backend (HTTPS)
                                   │
                                   ▼
                         ACK / retry / conflict handling
~~~

**Worker không cần inject SensorManager** nếu nhiệm vụ của nó chỉ là gửi snapshot đã lưu. Điều này giúp giảm nhu cầu xin quyền/truy cập cảm biến khi chạy background và giữ luồng dữ liệu có thể kiểm thử bằng fake API.

### 14.1. Contract cho Worker

~~~kotlin
package com.example.notebook.motion.sync

sealed interface SyncAttempt {
    data object Done : SyncAttempt
    data object RetryLater : SyncAttempt
    data object NeedsAttention : SyncAttempt
}

interface MotionOutboxSync {
    suspend fun flushPending(accountId: String): SyncAttempt
}
~~~

Một CoroutineWorker được cấp `MotionOutboxSync` qua DI có thể gọi `flushPending(accountId)` rồi trả `Result.success()`, `Result.retry()` hoặc `Result.failure()` theo contract. Không truyền raw access token hoặc payload sensor lớn qua WorkManager inputData; chỉ truyền ID phi bí mật để Worker lấy dữ liệu/credential đúng account lúc chạy.

### 14.2. Fake không được làm mất tính đúng của retry

Một lỗi test điển hình:

~~~text
Fake API luôn trả Success
       │
       ▼
Test "Đồng bộ thành công" PASS
       │
       ▼
Production server timeout sau khi đã commit
       │
       ▼
Worker tạo operation mới và gửi lại → dữ liệu bị nhân đôi
~~~

Khi thiết kế fake API, cần hỗ trợ **timeout, 401/403, 409 conflict, ACK bị mất, rate limit** và chính sách retry. Giữ **operationId và payload snapshot bất biến**; server/API contract nên có idempotency/đối soát để retry không tạo side effect trùng.

### 14.3. Ranh giới giữa nguồn thiết bị và nguồn dữ liệu Room

Ứng dụng có thể có hai interface khác nhau:

~~~kotlin
interface MotionDataSource {
    fun observeMotion(): Flow<MotionEvent>
}

interface SavedMotionRepository {
    fun observeSaved(accountId: String): Flow<List<MotionSample>>
    suspend fun saveSample(
        accountId: String,
        sample: MotionSample
    )
}
~~~

**Đây là hai hợp đồng ở hai lớp khác nhau**, không nhất thiết để cùng package: MotionDataSource đọc **nguồn sống từ thiết bị**; SavedMotionRepository đọc/ghi **lịch sử đã lưu**. Trong bài chính, repository đã được minh họa bằng `MotionSnapshotRepository` có kiểu Entity và kết quả chi tiết hơn. Interface phía trên chỉ giải thích sự phân biệt trách nhiệm, không phải một bản thay thế đầy đủ cho repository ở mục 13.

**Không để fake SensorManager tự ghi hàng trăm dòng Room** chỉ để kiểm tra UI hiển thị một mẫu. Việc lưu dữ liệu phải được kiểm thử riêng qua boundary repository.

## 15. Ma trận kiểm thử: test fake trước, thiết bị thật sau

Không phải mọi lỗi cần emulator hoặc điện thoại thật. Một chiến lược hiệu quả chia thành ba tầng:

1. **Unit tests JVM:** model, thuật toán, ViewModel, fake Flow, quyền/trạng thái domain.
2. **Android instrumented tests:** adapter framework, permission flow, lifecycle, Room thật (có thể in-memory), ViewModel/Compose rendering với Android runtime.
3. **Kiểm thử phần cứng thực:** tần số, accuracy, Bluetooth/GPS/camera/NFC thực tế, vendor behavior, pin và background restrictions.

### 15.1. Các ca cơ bản

| Ca | Setup | Kết quả cần quan sát | Nơi test phù hợp |
| --- | --- | --- | --- |
| 01 | Scripted fake phát (3,4,0). | ViewModel tính độ lớn 5 m/s². | JVM unit test. |
| 02 | Fake phát Unavailable. | UI biểu diễn không hỗ trợ, không hiển thị một mẫu 0 giả. | JVM/ViewModel, Compose test. |
| 03 | Fake phát Failure(ACCESS_DENIED). | UI hiển thị lỗi đúng loại, không suy ra phần cứng hỏng. | JVM/Compose test. |
| 04 | Fake phát event rồi throw exception. | ViewModel chuyển Error; app không crash. | JVM test. |
| 05 | Fake có thời gian sensor 1.000.000 ns. | Không hiển thị như ngày giờ epoch. | JVM test. |
| 06 | Hai Reading cùng x/y/z nhưng timestamp khác. | State cập nhật theo event, không dựa vào random. | JVM test. |
| 07 | Bắt đầu rồi hủy collector. | Counting fake activeCollectors trở về 0. | JVM coroutine test. |
| 08 | Thu subscriber Compose khi lifecycle STOPPED. | Upstream bị dừng theo WhileSubscribed policy. | Android lifecycle test. |
| 09 | ViewModel có hai collector UI cùng lúc. | Không tạo hai registration nếu đã stateIn/share đúng. | JVM/instrumented. |
| 10 | Fragment/Composable bị hủy. | Adapter thật gọi unregister listener. | Instrumented/adapter spy. |
| 11 | Thiết bị không có accelerometer. | Adapter phát Unavailable, không crash. | Emulator/thiết bị phù hợp. |
| 12 | SensorManager.registerListener trả false. | Adapter phát đúng một failure và cleanup thread. | Adapter fake gateway/instrumented. |
| 13 | App thay đổi orientation nhanh. | Không để tràn số listener/HandlerThread. | Instrumented/stress. |
| 14 | Hệ thống gửi sensor event sau khi cancel. | Event muộn không cập nhật UI đã đóng. | Adapter test. |
| 15 | Sensor phát nhanh hơn Compose render. | Buffer conflated giới hạn backlog, UI cập nhật giá trị mới. | JVM stress/thiết bị. |
| 16 | Dùng fake với script 100 mẫu. | Có thể tái lập kết quả mỗi lần chạy. | JVM test. |
| 17 | Fake SharedFlow phát trước khi collect. | Test hiểu event có thể bị bỏ vì replay=0. | JVM test. |
| 18 | Mở UI Android với accelerometer thật. | x/y/z thay đổi hợp lý, accuracy được map. | Thiết bị thật. |
| 19 | Đặt điện thoại nằm yên. | Gia tốc đo có thể gần 9,81 m/s² do trọng lực, không hiểu nhầm là tốc độ. | Thiết bị thật. |
| 20 | Chạy khi màn hình tắt/background. | Không hứa sensor tiếp tục phát nếu policy/hệ thống không cho phép. | Thiết bị thật. |

### 15.2. Các ca mở rộng cho nguồn khác

| Ca | Setup | Kết quả | Nơi test |
| --- | --- | --- | --- |
| 21 | BLE fake phát Starting/Found/BluetoothDisabled. | UI chuyển trạng thái đúng thứ tự. | JVM test. |
| 22 | BLE scan thật nhưng chưa có quyền. | Runtime permission flow đúng, không gọi scan trái phép. | Android device/API phù hợp. |
| 23 | BLE đang scan thì thiết bị mất kết nối. | Flow phát lỗi/mất kết nối và dọn resource. | Thiết bị BLE thật. |
| 24 | Location fake trả PermissionRequired. | UI xin quyền đúng thời điểm, không báo “Không có GPS”. | JVM + UI test. |
| 25 | Location permission được cấp nhưng không có fix. | UI hiển thị NoFix/timeout. | Emulator/device. |
| 26 | Camera analyzer nhận frame. | Frame được đóng đúng, không giữ ImageProxy trong ViewModel. | Instrumented/device. |
| 27 | NFC không có hardware. | UI fallback, không đợi tag vô hạn. | Device capability test. |
| 28 | NFC đọc tag rồi user rời Activity. | Reader mode tắt, callback không cập nhật màn hình đã hủy. | Android device có NFC. |
| 29 | USB bị rút giữa chừng. | Adapter báo Disconnected; không tái sử dụng handle lỗi. | Thiết bị USB thật. |
| 30 | Vendor trả dữ liệu bất thường/NaN. | Repository/UI validate, không crash hoặc ghi giá trị vô nghĩa. | Fake + thiết bị. |

### 15.3. Kiểm thử Room và đồng bộ

| Ca | Setup | Kết quả cần xác minh |
| --- | --- | --- |
| 31 | User chưa bấm Lưu, sensor liên tục phát. | Không có snapshot/outbox được ghi ngoài ý định. |
| 32 | User bấm Lưu cho sample giả. | Room lưu snapshot đúng account và mẫu đo. |
| 33 | Transaction snapshot thành công bước đầu, outbox insert lỗi. | Cả snapshot và outbox rollback. |
| 34 | Room commit xong nhưng scheduler ném lỗi. | Receipt localSaved=true; outbox PENDING vẫn còn. |
| 35 | Process chết sau commit trước enqueue. | Reconcile phát hiện outbox và yêu cầu work mới. |
| 36 | Worker chạy khi app đã đổi A → B. | Worker A không dùng credential B. |
| 37 | Server ACK bị mất, Worker retry. | Giữ operationId/payload, tránh side effect trùng. |
| 38 | Device source trả dữ liệu cảm biến NaN/Infinity. | Validate đầu vào và không đưa trị vô nghĩa lên server/biểu đồ. |
| 39 | User xóa lịch sử đã lưu. | Xóa đúng account/snapshot và xử lý outbox chưa gửi theo policy. |
| 40 | Notification permission bị từ chối. | Không ảnh hưởng việc lưu Room; thông báo không phải nguồn sự thật. |

**Không lấy kết quả unit test với fake làm bằng chứng phần cứng thật đạt tiêu chuẩn.** Cần đo riêng latency, tính ổn định và mức tiêu thụ pin trên các nhóm thiết bị Android/SDK mục tiêu.

### 15.4. Đo rò listener và lượng công việc lặp

Đối với adapter thực, có thể dùng wrapper hoặc debug counter quanh `registerListener`/`unregisterListener`:

~~~text
Mở màn hình lần 1: registerCount=1, unregisterCount=0
Rời màn hình:      registerCount=1, unregisterCount=1
Mở màn hình lần 2: registerCount=2, unregisterCount=1
Rời màn hình:      registerCount=2, unregisterCount=2
~~~

Nếu `registerCount - unregisterCount` tăng mãi sau các lượt mở/đóng, cần kiểm tra Flow bị collect nhiều lần, thiếu awaitClose hoặc scope không dừng. **Đếm registration chỉ là tín hiệu chẩn đoán**, không thay memory profiler, battery profiler hoặc test cancellation trên thiết bị.

**Đừng log dữ liệu vị trí/BLE raw ID của người dùng để điều tra rò tài nguyên.** Log số lần đăng ký, tên adapter và mã lỗi đã redacted thường đủ.

## 16. Các lựa chọn thiết kế và đánh đổi

### 16.1. Interface trả Flow hay suspend?

| Nhu cầu | Dạng API phù hợp | Ví dụ |
| --- | --- | --- |
| Lấy dữ liệu một lần, có thể timeout | `suspend fun getOnce(): Result` | Lấy vị trí hiện tại. |
| Quan sát liên tục khi UI đang hiển thị | `fun observe(): Flow<Event>` | Accelerometer, BLE scan, location updates. |
| Thực hiện command có side effect | `suspend fun execute(command): Outcome` | Chụp ảnh, kết nối tới thiết bị đã chọn. |
| Trạng thái kết nối có thể thay đổi | `StateFlow<ConnectionState>` hoặc Flow sự kiện tùy contract | BLE connection state. |
| Stream frames có ownership/dung lượng lớn | Streaming API chuyên dụng hoặc kết quả domain gọn | CameraX ImageAnalysis. |

**Không bọc mọi API một lần thành Flow** chỉ vì ứng dụng sử dụng Kotlin Flow. Nếu use case là chụp một ảnh sau một cú nhấn, `suspend fun capturePhoto` với kết quả rõ ràng có thể dễ sử dụng và test hơn một Flow không rõ khi nào kết thúc.

### 16.2. Source trả dữ liệu thô hay dữ liệu đã xử lý?

Ví dụ accelerometer:

- **Nguồn framework** đọc x/y/z và timestamp, map sang MotionSample domain.
- **Pure function** tính magnitude, lọc bất thường nếu có.
- **ViewModel** quyết định dạng UI.
- **Repository** lưu/đồng bộ khi người dùng yêu cầu.

Không nên đẩy nghiệp vụ “một gia tốc lớn có nghĩa người dùng đang chạy” vào adapter thiết bị, vì thuật toán đó có thể sai, cần test riêng và không thuộc trách nhiệm của SensorManager.

### 16.3. Fake đơn giản hay mô phỏng thời gian phức tạp?

**Scripted fake** lý tưởng cho mapping và sự kiện theo thứ tự. **Controllable fake** phù hợp kiểm thử interaction giữa collector và callback. Khi test timeout, retry hoặc debounce, dùng **coroutines-test virtual time** và một clock/scheduler có thể điều khiển được.

Không dùng `Thread.sleep(2000)` trong unit test để “đợi sensor phát” rồi chấp nhận test chập chờn. Fake có thể phát event theo đúng thời điểm logic ngay trong test.

### 16.4. Chia sẻ nguồn hay mỗi màn hình đăng ký riêng?

Khi nhiều màn hình cần một nguồn BLE có chi phí cao, có thể dùng application-scoped repository với `shareIn`, tuy nhiên cần thiết kế:

- Scope ai sở hữu (application, phiên kết nối, màn hình)?
- Khi subscriber cuối ngừng, adapter có cần hủy scan không?
- Có replay dữ liệu cũ hay không, và trong bao lâu?
- Nếu user đổi account hoặc mất quyền, ai phải ngắt kết nối?
- Nếu process bị kill, nguồn có cần được khôi phục không, và khôi phục được phép dưới điều kiện gì?

**Không mặc định mọi device source nên là singleton hot Flow.** Sensor UI đơn giản có thể dùng cold Flow với `stateIn(WhileSubscribed)`; BLE connection duy trì cho một phiên truyền dữ liệu có thể cần owner khác và có quy tắc dừng rõ.

### 16.5. Fake phải tuân thủ cùng contract cancellation

Một fake phát dữ liệu mà không thể hủy hoặc bỏ qua quyền/điều kiện có thể làm test xanh giả. Nếu production Flow ngừng khi collector cancel, fake cũng nên không tiếp tục phát vào một collector đã hủy. Nếu contract có `Unavailable`, fake phải hỗ trợ trạng thái này thay vì luôn phát Reading thành công.

Fake **không nên tự tạo dữ liệu “đẹp” làm che lỗi**; dùng các giá trị góc cạnh như x/y/z âm, timestamp bằng nhau, nguồn thiếu sensor, cường độ rất lớn, NaN hoặc lỗi không có thông điệp người dùng. Tùy yêu cầu, kiểm tra và loại các giá trị không hữu hạn trước khi vẽ hoặc lưu:

~~~kotlin
fun isFiniteMotion(sample: MotionSample): Boolean =
    sample.xMs2.isFinite() &&
        sample.yMs2.isFinite() &&
        sample.zMs2.isFinite()
~~~

Nếu adapter nhận dữ liệu không hợp lệ, có thể phát Failure hoặc loại mẫu theo chính sách có log chẩn đoán an toàn; **đừng truyền NaN vào biểu đồ rồi ghi nó vào Room như một kết quả đáng tin cậy**.

## 17. Những lỗi triển khai thường gặp

### Lỗi 1 — ViewModel tự lấy SensorManager từ Activity Context

**Hậu quả:** Logic UI phụ thuộc Android runtime, khó test JVM và có nguy cơ giữ reference Activity. **Sửa:** truyền `MotionDataSource` vào ViewModel; adapter dùng Application Context và quản lý listener.

### Lỗi 2 — Đặt SensorEvent vào StateFlow

`SensorEvent` là kiểu framework có dữ liệu callback có thể tái sử dụng. **Sửa:** chụp các giá trị cần thiết thành `MotionSample` bất biến rồi emit, không giữ object nguồn.

### Lỗi 3 — Quên unregister listener trong callbackFlow

**Hậu quả:** Màn hình đóng nhưng sensor tiếp tục callback, tốn pin và có thể leak. **Sửa:** `awaitClose { manager.unregisterListener(listener) }` cùng cleanup HandlerThread/tài nguyên liên quan.

### Lỗi 4 — Collect Flow hai lần để “lưu log và cập nhật UI”

Với cold callbackFlow, hai collector có thể gây hai registration. **Sửa:** dùng `stateIn/shareIn` theo scope hoặc tách dữ liệu chính/logging trong một pipeline có ownership, không collect ngầm lặp.

### Lỗi 5 — Dùng GlobalScope để không mất dữ liệu cảm biến

`GlobalScope` không bảo đảm hoạt động qua process death và không có owner rõ. **Sửa:** dùng scope theo màn hình hoặc session; nếu cần thu thập dài thực sự, thiết kế service và chính sách Android riêng.

### Lỗi 6 — Giả rằng mọi thiết bị có accelerometer

`getDefaultSensor` có thể trả null. **Sửa:** trả `MotionEvent.Unavailable`, hiển thị fallback; test emulator/thiết bị thiếu sensor.

### Lỗi 7 — Trả mẫu toàn số 0 khi không có sensor

**Hậu quả:** UI/thuật toán hiểu nhầm một kết quả đo là lỗi phần cứng. **Sửa:** dùng sealed event riêng cho Unavailable/Failure.

### Lỗi 8 — Dùng thời gian SensorEvent như epoch UTC

`event.timestamp` không phải wall-clock milliseconds. **Sửa:** giữ `sensorTimeNanos` riêng, inject WallClock nếu cần lưu ngày/giờ hiển thị.

### Lỗi 9 — Nghĩ rằng SENSOR_DELAY_UI cố định tần số đo

Sampling thực tế tùy thiết bị, Android version và trạng thái nguồn. **Sửa:** thiết kế với tốc độ có thể thay đổi, đo thử và ghi đơn vị/giới hạn rõ.

### Lỗi 10 — Dùng Channel.CONFLATED cho trường hợp phải ghi đủ mọi mẫu

Conflation bỏ một số mẫu khi consumer chậm. **Sửa:** dùng conflate cho UI; thiết kế batch/buffer/khả năng backpressure riêng cho ghi dữ liệu chính xác, không âm thầm mất mẫu.

### Lỗi 11 — Fake luôn trả thành công

**Hậu quả:** Unit test xanh nhưng app crash khi sensor không tồn tại hoặc permission bị thu hồi. **Sửa:** fake phát Unavailable, Failure, dữ liệu sai, disconnect và cancellation.

### Lỗi 12 — Fake phụ thuộc SensorEvent thật

Khó tạo `SensorEvent` trên JVM; fake vẫn cần Android runtime. **Sửa:** contract domain dùng `MotionSample` và `MotionEvent`, không import Android trong interface/model.

### Lỗi 13 — MutableSharedFlow fake phát trước khi test subscribe

`replay=0` khiến event không có collector có thể bị mất. **Sửa:** bắt đầu subscription trước khi fake.emit, hoặc chọn Replay/StateFlow có contract rõ.

### Lỗi 14 — Test bằng Thread.sleep và dữ liệu cảm biến ngẫu nhiên

Chậm, chập chờn, khó tái lập trên CI. **Sửa:** fake script, `runTest` và virtual scheduler; chỉ dành phần đo vật lý cho instrumented/device test.

### Lỗi 15 — Unit test fake được coi là bằng chứng runtime permission đúng

Fake chỉ mô phỏng PermissionRequired. **Sửa:** kiểm thử Activity Result, denial, app settings, quyền bị thu hồi và API version trên Android thật.

### Lỗi 16 — Không phân biệt Bluetooth tắt với không có thiết bị

**Hậu quả:** User thấy “Không tìm thấy thiết bị” dù scan chưa chạy. **Sửa:** có trạng thái BluetoothDisabled/PermissionRequired/ScanFailed riêng.

### Lỗi 17 — Tạo một interface DeviceManager chứa mọi thứ

Một màn hình cần accelerometer lại phải mock 30 phương thức Bluetooth/camera. **Sửa:** interface nhỏ theo capability/use case, có trách nhiệm và vòng đời rõ.

### Lỗi 18 — Đưa context, camera frame hoặc GATT handle vào ViewModel state

**Hậu quả:** UI giữ tài nguyên framework lâu, khó fake và có nguy cơ leak. **Sửa:** adapter xử lý/đóng resource, emit domain data immutable hoặc ID an toàn.

### Lỗi 19 — Quyết định xin permission bên trong domain interface

Một repository không sở hữu Activity lifecycle có thể cố hiện dialog sai thời điểm. **Sửa:** permission request ở Activity/UI coordinator; adapter vẫn catch `SecurityException` khi dùng.

### Lỗi 20 — Tự lưu và upload mọi sensor event ngay khi callback tới

**Hậu quả:** Thu thập vượt nhu cầu, tốn pin/dữ liệu, có nguy cơ vi phạm riêng tư và tạo quá nhiều operation. **Sửa:** thu thập theo mục đích, chỉ lưu theo lựa chọn người dùng hoặc policy rõ, dùng Room transaction và WorkManager cho phần đồng bộ có thể hoãn.

### Lỗi 21 — WorkManager được dùng để giữ sensor listener luôn chạy

WorkManager không phải continuous foreground sensor streaming facility. **Sửa:** WorkManager xử lý dữ liệu đã lưu; nếu cần phiên đo background thực sự, xem xét quyền, loại service, notification và giới hạn hệ thống phù hợp.

### Lỗi 22 — Quên accountId khi ghi Room hoặc đồng bộ

**Hậu quả:** Dữ liệu cảm biến của A có thể hiển thị trong tài khoản B; Worker của A có thể gửi bằng token B. **Sửa:** tất cả truy vấn/operation gắn account scope, kiểm tra quyền tại backend và khi áp dụng kết quả.

### Lỗi 23 — Mã test giữ cố định trạng thái hardware available

**Hậu quả:** App không biết xử lý camera/NFC/Bluetooth thiếu phần cứng. **Sửa:** fake hỗ trợ capability state, test các thiết bị có và không có năng lực tương ứng.

### Lỗi 24 — Không đóng ImageProxy hoặc Bluetooth GATT connection

Camera pipeline có thể bị chặn, BLE connection treo/chiếm tài nguyên. **Sửa:** quy định ownership và cleanup ở adapter, `try/finally`, `awaitClose` hoặc close/cancel theo API.

### Lỗi 25 — Bắt mọi exception rồi hiện “Lỗi không xác định” không có lối thoát

Người dùng không biết nên cấp quyền, bật Bluetooth, chờ GPS hay thử lại. **Sửa:** map nguyên nhân có thể xử lý thành trạng thái domain và thông điệp rõ ràng; với lỗi nội bộ, ghi mã chẩn đoán không lộ dữ liệu nhạy cảm.

### Lỗi 26 — Coi việc đã commit Room là server đã đồng bộ

Ghi local thành công khác WorkManager đã enqueue, khác server ACK. **Sửa:** giữ outbox PENDING, có reconcile và chỉ nói “Đã đồng bộ” sau khi backend xác nhận đúng operation.

### Lỗi 27 — Xem sample NaN/Infinity như một số đo bình thường

Biểu đồ có thể hỏng, Room/server nhận dữ liệu vô nghĩa. **Sửa:** validate `isFinite` và policy giới hạn độ lớn, không tạo mẫu 0 giả để che lỗi.

### Lỗi 28 — Không phân biệt độ chính xác với tính đúng tuyệt đối

Sensor có thể báo accuracy HIGH nhưng vẫn có nhiễu, sai số hệ thống, ảnh hưởng trọng lực và sai số hiệu chuẩn. **Sửa:** dùng accuracy như thông tin chất lượng, không bảo đảm phép suy luận bước chân/vị trí chính xác.

### Lỗi 29 — Dùng một Android adapter trong JVM test và gọi đó là test “không phụ thuộc thiết bị”

Nếu test tạo SensorManager/Context thật, nó cần Android runtime hoặc Robolectric và không còn kiểm thử thuần domain. **Sửa:** inject fake ở test ViewModel; test adapter trên Android riêng.

### Lỗi 30 — Dùng mock quá chi tiết theo từng hàm framework

Mock mọi lời gọi `SensorManager.registerListener`, `Handler`, `SensorEvent` làm test gắn chặt implementation. **Sửa:** phần lớn test thao tác qua MotionDataSource với sự kiện domain; chỉ một số ít integration test xác minh adapter API và cleanup.

## 18. Bài tập thực hành

**Quy ước chung:** Các bài dưới đây là tình huống độc lập. Nếu không có yêu cầu khác, các mẫu đo gia tốc dùng **m/s²**, sensor timestamp dùng **nanoseconds** của hệ thống cảm biến, còn thời gian lưu ghi chú dùng epoch milliseconds từ WallClock. Không cộng dồn state giữa những bài độc lập.

### Bài 1 — Phân tách lớp phụ thuộc

Một ViewModel đang có:

~~~kotlin
class BadViewModel(
    context: android.content.Context
) : androidx.lifecycle.ViewModel() {
    val sensorManager = context.getSystemService(
        android.content.Context.SENSOR_SERVICE
    ) as android.hardware.SensorManager
}
~~~

Hãy vẽ lại sơ đồ phụ thuộc để ViewModel không import Android SensorManager. Xác định vị trí của interface, model, adapter Android và fake test. Vì sao chỉ tạo một `FakeViewModel` riêng không giải quyết được mục tiêu?

### Bài 2 — Thiết kế interface cho một lần lấy vị trí

Ứng dụng muốn người dùng bấm một nút để lấy **vị trí hiện tại đúng một lần**. Yêu cầu có các trạng thái: tìm được tọa độ, thiếu quyền, vị trí đang tắt, timeout/không có fix.

Chọn **suspend fun hay Flow**. Viết model kết quả và interface không import LocationManager/FusedLocationProviderClient. Sau đó tạo fake trả `NoFix`.

### Bài 3 — Kiểm thử magnitude

Fake phát hai mẫu:

~~~text
S1: x=3, y=4, z=0; t=1.000.000 ns; accuracy=HIGH
S2: x=0, y=0, z=9,81; t=2.000.000 ns; accuracy=MEDIUM
~~~

Hãy tính độ lớn S1 và xấp xỉ độ lớn S2. Có thể suy ra S2 nghĩa là thiết bị di chuyển nhanh hay không? Vì sao không?

### Bài 4 — Không có cảm biến

Một emulator không có accelerometer, `getDefaultSensor(TYPE_ACCELEROMETER)` trả null.

1. Adapter nên phát trạng thái gì?
2. Vì sao không trả mẫu x=y=z=0?
3. UI Compose nên hiển thị thông báo nào?
4. Cần test ở tầng nào để xác minh UI không crash?

### Bài 5 — Lỗi quên awaitClose

Adapter dùng:

~~~kotlin
callbackFlow {
    sensorManager.registerListener(listener, sensor, delay)
}
~~~

Hãy nêu lỗi vòng đời và hoàn thiện cấu trúc cleanup. Nếu màn hình được mở/đóng 20 lần và mỗi lần đăng ký listener mới nhưng không hủy, hiện tượng nào có thể xuất hiện?

### Bài 6 — Hai collector và một sensor

ViewModel đăng ký `observeMotion().collect` trong `init` để log, đồng thời `stateIn(viewModelScope)` collect cùng Flow cho UI.

1. Với callbackFlow cold, bao nhiêu registration có thể đang tồn tại?
2. Vì sao khi UI STOPPED, listener cho log vẫn có thể hoạt động?
3. Thiết kế lại bằng một upstream được chia sẻ theo lifecycle.

### Bài 7 — Fake SharedFlow phát quá sớm

Test viết:

~~~kotlin
val fake = ControllableFakeMotionDataSource()
fake.emit(MotionEvent.Unavailable)
val actual = fake.observeMotion().first()
~~~

Vì sao test có thể treo? Cần đổi thứ tự subscription/emit như thế nào, hoặc thay hợp đồng replay ra sao?

### Bài 8 — Hủy collection

Viết test dùng CountingMotionDataSource để xác nhận:

1. Chưa có collector: activeCollectors = 0.
2. UI bắt đầu collect: activeCollectors = 1.
3. UI stop/cancel collector: activeCollectors = 0.

Giải thích vì sao test này vẫn chưa chứng minh SensorManager thật unregister.

### Bài 9 — Clock giả

Một mẫu sensor có `sensorTimeNanos=987_654_321`, còn người dùng nhấn Lưu lúc WallClock trả `1_700_000_000_000` milliseconds.

Trong Room, nên lưu các trường thời gian nào và vì sao hai giá trị không thể so sánh trực tiếp như cùng một thời gian UTC?

### Bài 10 — BLE có quyền nhưng Bluetooth đang tắt

Fake BLE phát:

~~~text
Starting
BluetoothDisabled
~~~

Một màn hình chuyển sang **“Không tìm thấy thiết bị”**. Hãy giải thích vì sao thông điệp sai và đề xuất trạng thái UI/hành động thích hợp. Trên Android 12+, khi chuyển từ fake sang BLE scanning thật cần quan tâm loại quyền nào?

### Bài 11 — Camera frame và lifecycle

CameraX analyzer nhận một `ImageProxy`. Một developer đặt object này vào StateFlow và để Compose đọc sau vài giây.

Nêu hai rủi ro và đề xuất cách chuyển sang domain model an toàn. Khi không còn màn hình camera, ai phải dừng analyzer/unbind camera?

### Bài 12 — NFC foreground

Ứng dụng yêu cầu quét một thẻ NFC khi người dùng ở màn hình xác nhận. Fake phát TagDetected. Người dùng rời Activity trước khi tag thật được đưa vào vùng đọc.

Hãy chỉ ra owner của NFC reader mode, hành động cleanup cần thực hiện và lý do không dùng WorkManager để nhận tag trong background tùy ý.

### Bài 13 — Sensor dữ liệu rất nhanh

Accelerometer phát 100 mẫu/giây, Compose chỉ xử lý 10 lần/giây. App sử dụng `buffer(Channel.CONFLATED)`.

1. Có thể mất sample trung gian không?
2. Khi nào mất sample là chấp nhận được?
3. Nếu ứng dụng cần toàn bộ 100 mẫu/giây để phân tích, phải thay đổi kiến trúc gì?

### Bài 14 — Người dùng lưu một mẫu đo vào Room

Người dùng nhận S1 từ fake rồi bấm Lưu. Repository commit snapshot nhưng scheduler WorkManager bị lỗi trước khi enqueue.

1. UI có được nói “Đã lưu trên thiết bị” không?
2. Room phải chứa gì?
3. Cơ chế nào khôi phục lịch sync ở lần khởi động sau?
4. Có cần tạo một snapshot mới chỉ vì lịch sync lỗi không?

### Bài 15 — Đổi tài khoản khi callback về muộn

A đang xem stream vị trí. Người dùng logout A, login B. Callback A phát tọa độ sau đó và một thao tác lưu được kích hoạt.

Hãy đề xuất kiểm tra account/epoch, hủy subscription cũ và ràng buộc DAO để không ghi tọa độ A thành dữ liệu B. Vì sao việc thay đổi text tài khoản ở Compose chưa đủ?

### Bài 16 — Chọn fake, stub, mock hay thiết bị thật

Với mỗi mục đích sau, chọn công cụ phù hợp và lý giải:

1. Tính magnitude của (3, 4, 0).
2. Xác minh Activity xin quyền location khi chưa được cấp.
3. Xác minh adapter SensorManager unregisterListener.
4. Kiểm tra BLE scan trên điện thoại Android 12+ với thiết bị ngoại vi thật.
5. Kiểm tra ViewModel hiển thị Unavailable.
6. Kiểm tra WorkManager đồng bộ một snapshot và xử lý HTTP timeout.

### Bài 17 — Interface quá lớn

Một nhóm tạo:

~~~kotlin
interface EverythingDeviceManager {
    fun scanBle(): Flow<Any>
    fun getLocation(): Any?
    fun openCamera(): Any
    fun readNfc(): Any
    fun getAccelerometer(): Flow<Any>
}
~~~

Tìm ít nhất bốn vấn đề về trách nhiệm, kiểu dữ liệu, fake và vòng đời. Tái thiết kế thành các capability-specific interface với sealed result thích hợp.

### Bài 18 — Tình huống test không tái lập

Một test cần chạy trên CI:

~~~text
Hãy lắc điện thoại thật cho đến khi x ≈ 3, y ≈ 4, z ≈ 0
Chờ 5 giây rồi assert
~~~

Vì sao test dễ flake và không phù hợp CI? Hãy thay bằng ScriptedMotionDataSource và `runTest`, xác định đầu vào và kết quả kỳ vọng.

### Bài 19 — Kiểm thử dữ liệu lỗi

Fake phát:

~~~text
Reading(x=NaN, y=4, z=0)
Failure(UNKNOWN)
Unavailable
~~~

Hãy bổ sung chính sách validation để dữ liệu NaN không vào chart hoặc Room và UI không che một lỗi thành sample zero. Nên đặt kiểm tra ở tầng nào? Tại sao không catch tất cả rồi luôn hiển thị “Không có cảm biến”?

### Bài 20 — Kế hoạch kiểm thử đầy đủ

Thiết kế ít nhất **12 ca test**, bao gồm: có/không có accelerometer, mapping đúng, Flow cancellation, hai subscriber, fake replay, permission, BLE disabled/disconnected, camera cleanup, NFC lifecycle, Room transaction rollback, scheduler enqueue thất bại, account switching và device background restrictions.

Với mỗi ca, ghi **nguồn đầu vào (real/fake), trạng thái UI/domain mong đợi, tài nguyên cần cleanup và công cụ test**. Không chỉ ghi “PASS nếu không crash”.

## 19. Gợi ý tự đối chiếu

- **Bài 1:** ViewModel phụ thuộc `MotionDataSource` và MotionEvent domain. Adapter Android dùng SensorManager; ScriptedMotionDataSource và ControllableFakeMotionDataSource implement cùng interface. Tạo FakeViewModel riêng chỉ test code giả, không test ViewModel production.

- **Bài 2:** Với thao tác một lần, `suspend fun getCurrentLocation(): LocationResult` thường rõ hơn Flow. Model có Found(point), PermissionRequired, LocationDisabled, NoFix và Failed. Fake trả LocationResult.NoFix ngay; adapter Android xử lý quyền, settings, timeout và provider riêng.

- **Bài 3:** Độ lớn S1 = sqrt(3²+4²+0²) = **5 m/s²**. S2 ≈ **9,81 m/s²**. Accelerometer bao gồm trọng lực, nên số liệu đó có thể xuất hiện khi thiết bị nằm yên; không suy ra tốc độ hoặc người dùng đang chạy chỉ từ một mẫu.

- **Bài 4:** Adapter phát `MotionEvent.Unavailable`; mẫu 0 không đại diện trạng thái thiếu hardware. UI hiện “Thiết bị không hỗ trợ accelerometer”. Unit test dùng fake kiểm tra mapping; adapter thật cần instrumented/device test tình huống sensor null.

- **Bài 5:** Sau đăng ký, cần `awaitClose { manager.unregisterListener(listener) }` và dừng HandlerThread/resource tương ứng. Nếu quên, mỗi lần mở màn hình có thể thêm callback, tốn pin, tạo trùng dữ liệu và leak.

- **Bài 6:** Có thể có **hai đăng ký** vì hai lần collect cold Flow độc lập. Collector log trong `init` có thể sống tới lúc ViewModel clear, dù Compose STOPPED. Dùng một pipeline chia sẻ bằng `stateIn/shareIn` có owner và WhileSubscribed phù hợp; logging lấy từ pipeline đó thay vì tự tạo subscription giữ sensor.

- **Bài 7:** MutableSharedFlow replay=0 có thể bỏ event phát trước subscription; `first()` sẽ chờ mãi nếu không có event khác. Bắt đầu collector trước `emit` qua launch với dispatcher/testScheduler phù hợp hoặc dùng fake có replay=1 theo contract.

- **Bài 8:** Counting fake ban đầu 0, thành 1 khi upstream được collect, về 0 sau cancel và dọn test scheduler. Test xác minh Flow lifecycle; nó không xác minh phương thức SensorManager.unregisterListener được gọi thật, nên cần adapter spy/instrumented test.

- **Bài 9:** Lưu `sensorTimeNanos=987_654_321` nếu cần timing của sensor, lưu `savedAtEpochMillis=1_700_000_000_000` nếu cần ngày giờ người dùng thấy. Hai giá trị khác time base/đơn vị, không được lấy hiệu trực tiếp hoặc cast sensor nanos thành `Date`.

- **Bài 10:** BluetoothDisabled khác scan thành công nhưng không tìm được thiết bị. UI nên đề nghị bật Bluetooth hoặc cho retry hợp lệ. Android 12+ cần xem xét quyền Bluetooth Scan/Connect tùy thao tác; ở bản cũ có quy tắc quyền location và quyền Bluetooth khác theo API.

- **Bài 11:** ImageProxy có resource/lifecycle và dữ liệu frame lớn; lưu trong StateFlow có thể làm camera pipeline bị chặn và giữ dữ liệu nhạy cảm. Analyzer nên xử lý, `close()` đúng và phát kết quả domain nhỏ; camera lifecycle owner/unbind chịu trách nhiệm khi rời màn hình.

- **Bài 12:** NFC reader mode thuộc Activity foreground/session quét. Khi user rời màn hình, disable reader mode/hủy callback theo lifecycle; WorkManager không phải API quét NFC âm thầm khi Activity không hoạt động.

- **Bài 13:** Conflated buffer có thể bỏ sample cũ khi consumer chậm; chấp nhận được khi UI chỉ cần hiện số mới nhất. Nếu cần ghi đủ 100 mẫu/giây, cần ingestion pipeline riêng, bounded buffer/batching/đĩa lưu, đo throughput và xử lý backpressure thay vì im lặng bỏ mẫu.

- **Bài 14:** Nếu Room transaction đã commit, UI có thể báo “Đã lưu trên thiết bị, chờ đồng bộ”, ngay cả khi schedule thất bại. Room giữ snapshot và outbox PENDING. Reconcile ở cơ hội khởi động hợp lệ tiếp theo enqueue lại; không tạo snapshot/operationId mới cho chính thao tác cũ.

- **Bài 15:** Khi switch account, ngừng subscription A và tăng session/account generation, kiểm tra account/epoch trước khi xử lý response callback và trước Room insert. DAO query/update phải lọc account, Worker phải lấy credential đúng tài khoản. Thay tên ở Compose không thay quyền, scope hoặc callback đang chạy.

- **Bài 16:** Magnitude: pure unit test. Permission flow: Android UI/instrumented test. SensorManager unregister: instrumented/adapter gateway spy. BLE thật: thiết bị Android + ngoại vi thật. ViewModel Unavailable: fake JVM. Sync timeout: fake HTTP/repository + WorkManager test và staging/API integration cho idempotency.

- **Bài 17:** Interface khổng lồ vi phạm phân tách trách nhiệm, trả Any làm mất type safety, fake phải triển khai tính năng không liên quan, lifecycle/permission của mỗi API khác nhau. Tách `NearbyDeviceScanner`, `CurrentLocationSource`, `PhotoCaptureSource`, `NfcTagReader`, `MotionDataSource` và domain result có loại rõ ràng.

- **Bài 18:** Giá trị accelerometer vật lý dao động theo thiết bị/cách lắc, test bị phụ thuộc người thao tác, timing, scheduler và cảm biến. Dùng ScriptedMotionDataSource phát Reading(3,4,0) với timestamp cố định, `runTest` collect và assert magnitude 5 m/s². Chạy sensor thật trong integration test riêng.

- **Bài 19:** Kiểm tra `isFiniteMotion` ở tầng nhận/chuẩn hóa hoặc trước khi lưu và hiển thị; một policy rõ có thể loại mẫu không hữu hạn và phát Failure. Sau đó Failure/Unavailable được UI phân biệt. Không bắt mọi lỗi thành “Không có cảm biến”, vì nguồn có thể tồn tại nhưng dữ liệu hỏng, permission bị thu hồi hoặc provider tạm lỗi.

- **Bài 20:** Kết hợp unit test fake Flow/logic, coroutine-test cancellation, Room in-memory transaction, Android instrumented tests cho permission/lifecycle/adapter và device tests cho BLE/NFC/camera thật. Tất cả ca cần nêu owner/cleanup, trạng thái UI, dữ liệu bền và expected behavior sau process death; fake không chứng minh availability phần cứng thực tế.

## 20. Checklist kiến trúc và kiểm thử

### Contract và phân lớp

- [ ] Interface mô tả năng lực ứng dụng cần, không expose tràn lan API Android.
- [ ] Model domain không phụ thuộc Context, SensorEvent, BluetoothGatt, Camera ImageProxy hay Activity.
- [ ] Kiểu kết quả phân biệt Reading/Found, Unavailable, PermissionRequired, Disconnected và Failure khi phù hợp.
- [ ] Tất cả đơn vị được ghi rõ: m/s², nanoseconds, meters, RSSI dBm, UTC millis.
- [ ] Có mô tả nguồn là Flow cold/hot, replay, buffering và khi nào hủy subscription.
- [ ] Có quy ước ownership của nguồn thật, Repository và ViewModel.
- [ ] Không xây interface DeviceEverythingManager chứa các capability độc lập.

### Adapter Android

- [ ] Đã kiểm tra phần cứng thực sự có trước khi đăng ký nguồn.
- [ ] Đã kiểm tra quyền và bắt SecurityException khi thao tác; UI request quyền đúng lifecycle.
- [ ] Sensor/camera/BLE/NFC/USB resources có cleanup đúng.
- [ ] callbackFlow dùng awaitClose để unregister listener.
- [ ] SensorEvent/framework buffer được copy sang immutable domain model trong callback.
- [ ] Callback không xử lý network/Room/blocking I/O trên main thread.
- [ ] Tần số sampling và giới hạn background được đánh giá trên API/thiết bị mục tiêu.
- [ ] Dữ liệu không hữu hạn/invalid được xử lý bằng policy rõ ràng.
- [ ] Không log tọa độ, định danh thiết bị, payload riêng tư hoặc token khi debug.

### Coroutine và lifecycle

- [ ] ViewModel nhận interface qua DI, không trực tiếp tạo SensorManager trong init.
- [ ] Compose đọc StateFlow bằng collectAsStateWithLifecycle theo active state thích hợp.
- [ ] StateFlow dùng WhileSubscribed/owner rõ để upstream dừng khi không cần.
- [ ] Không collect cold Flow trùng nhiều nơi nếu sẽ tạo registration thừa.
- [ ] CancellationException không bị nuốt như một lỗi nghiệp vụ.
- [ ] Nếu có session background, quyền/notification/service được thiết kế theo API hiện hành.
- [ ] Không dùng GlobalScope như cách làm công việc thiết bị tồn tại vĩnh viễn.

### Fake và kiểm thử

- [ ] Có ScriptedMotionDataSource với đầu vào xác định, không cần thiết bị.
- [ ] Có fake phát Unavailable, Failure và dữ liệu bất thường, không chỉ Reading thành công.
- [ ] Với MutableSharedFlow replay=0, test subscribe trước khi emit.
- [ ] Dùng kotlinx-coroutines-test để kiểm soát Main dispatcher/virtual time.
- [ ] Có test magnitude, ViewModel mapping, exception và cleanup khi cancel.
- [ ] Có instrumented test xác minh callback registration/unregistration của adapter thật.
- [ ] Có test trên ít nhất một thiết bị có cảm biến và một trường hợp không hỗ trợ.
- [ ] Với BLE/location/camera/NFC, kiểm thử quyền và lifecycle trên Android thật.
- [ ] Fake success không được dùng để tuyên bố latency/tần số/accuracy của phần cứng.

### Room, WorkManager và quyền riêng tư

- [ ] Thu thập/lưu dữ liệu thiết bị phù hợp mục đích và lựa chọn người dùng.
- [ ] Repository lưu snapshot + outbox trong Room transaction khi cần đồng bộ.
- [ ] Không báo “đã lưu” trước local commit; không báo “đã đồng bộ” trước server ACK.
- [ ] Có reconcile nếu process chết giữa Room commit và WorkManager enqueue.
- [ ] Worker đồng bộ dữ liệu đã lưu; không tự mở sensor listener nền khi không có quyền/use case.
- [ ] Dữ liệu gắn accountId, session và operationId đúng phạm vi, không trộn tài khoản.
- [ ] Vị trí, camera và dữ liệu ngoại vi nhạy cảm có chính sách retention/backup/bảo vệ phù hợp.
- [ ] Không đưa token hoặc payload dữ liệu cá nhân vào WorkManager inputData/log.
- [ ] Đã xác minh hành vi với mạng mất, permission denied, logout và process death.

## 21. Tài liệu tham khảo

Các tài liệu Android/Kotlin dưới đây giúp kiểm tra API đúng theo phiên bản Android và thư viện dự án:

- **Android Developers — Sensors overview:** https://developer.android.com/develop/sensors-and-location/sensors/sensors_overview
- **Android Developers — SensorManager API:** https://developer.android.com/reference/android/hardware/SensorManager
- **Android Developers — SensorEvent API:** https://developer.android.com/reference/android/hardware/SensorEvent
- **Android Developers — Kotlin coroutines on Android:** https://developer.android.com/kotlin/coroutines
- **Kotlin — callbackFlow:** https://kotlinlang.org/api/kotlinx.coroutines/kotlinx-coroutines-core/kotlinx.coroutines.flow/callback-flow.html
- **Kotlin — SharedFlow và StateFlow:** https://kotlinlang.org/docs/flow.html
- **Android Developers — Collect Flow in lifecycle-aware manner:** https://developer.android.com/topic/libraries/architecture/coroutines
- **Android Developers — Hilt dependency injection:** https://developer.android.com/training/dependency-injection/hilt-android
- **Android Developers — Bluetooth permissions:** https://developer.android.com/develop/connectivity/bluetooth/bt-permissions
- **Android Developers — Location permissions:** https://developer.android.com/develop/sensors-and-location/location/permissions
- **Android Developers — CameraX lifecycle:** https://developer.android.com/media/camera/camerax/architecture
- **Android Developers — NFC:** https://developer.android.com/develop/connectivity/nfc
- **Android Developers — Room:** https://developer.android.com/training/data-storage/room
- **Android Developers — WorkManager:** https://developer.android.com/topic/libraries/architecture/workmanager
- **Android Developers — Testing Kotlin coroutines:** https://developer.android.com/kotlin/coroutines/test

**Lưu ý triển khai:** Mã ví dụ sử dụng Kotlin, Kotlin Flow, Android SensorManager, AndroidX Lifecycle/Compose và một số annotation Hilt; khi tích hợp cần plugin/dependencies, KSP/Room compiler, cấu hình Main dispatcher test, permission/Manifest nếu dùng các nguồn thiết bị khác. Bài học này không thay thế kiểm thử phần cứng thực tế trên từng Android version và không tuyên bố đã chạy Gradle hoặc kiểm thử emulator.

## 22. Ghi nhớ

**Tách nguồn dữ liệu thiết bị bằng interface** giúp ViewModel và nghiệp vụ chỉ biết **dữ liệu có nghĩa với ứng dụng**, không bị buộc phải gọi SensorManager, Bluetooth, GPS hay CameraX trực tiếp. Adapter Android chịu trách nhiệm tương tác phần cứng và cleanup; fake implement **cùng contract** để phát mẫu đo, trạng thái thiếu thiết bị hoặc lỗi một cách có thể tái lập. Đây là nền tảng của unit test nhanh, đáng tin cậy và khả năng thay nguồn dữ liệu mà không viết lại màn hình.

Với dữ liệu liên tục, **callbackFlow + awaitClose** biến callback thành Flow có cancellation rõ ràng. **stateIn(WhileSubscribed)** và **collectAsStateWithLifecycle** giúp việc đăng ký/hủy listener phù hợp khi màn hình xuất hiện hoặc biến mất. Lưu ý sensor timestamp, đơn vị và rủi ro bỏ sample nếu dùng conflated buffer; một kịch bản fake không xác minh được tần số/accuracy hay permission thật.

Trong ứng dụng sổ tay **Kotlin/Jetpack Compose**, chỉ lưu dữ liệu thiết bị khi có mục đích và chính sách rõ ràng: ViewModel nhận sự kiện, Repository commit Room, WorkManager đồng bộ các operation bền vững khi có điều kiện và server xác nhận. Tách đúng ranh giới này giúp kiểm thử riêng **UI/logic, adapter thiết bị và đồng bộ ngoại tuyến**, tránh rò tài nguyên hoặc trộn dữ liệu giữa tài khoản, đồng thời tạo cơ sở để đo hiệu năng và phát hành Android qua Google Play một cách có trách nhiệm.
