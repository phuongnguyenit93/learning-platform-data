# Đọc cảm biến theo vòng đời và giới hạn tần suất nhận dữ liệu

> **Học phần:** Tích hợp mở rộng  
> **Phạm vi:** `ANDROID_APPLICATION_DEVELOPMENT` — phát triển ứng dụng Android bằng Kotlin và Jetpack Compose; tổ chức UI với ViewModel/StateFlow, dùng Room cho ghi chú, WorkManager cho tác vụ nền và đồng bộ offline, kiểm thử trên thiết bị, đo hiệu năng và phát hành qua Google Play. Bài này tập trung **đọc cảm biến đúng vòng đời**, tách **tốc độ lấy mẫu của phần cứng** khỏi **tần suất xử lý/hiển thị**, giảm tiêu thụ pin và kiểm thử trên các cấu hình thiết bị khác nhau.

## 1. Tình huống xuyên suốt: đo chuyển động khi người dùng mở một ghi chú

Ứng dụng ghi chú có một tính năng tùy chọn: khi người dùng đang xem màn “Thí nghiệm chuyển động”, app hiển thị gia tốc X/Y/Z và có thể lưu một **đoạn ghi ngắn** để gắn vào ghi chú học tập.

Yêu cầu:

- Người dùng **chủ động mở** màn thí nghiệm và nhìn thấy ba thành phần gia tốc; không cần ghi cảm biến khi rời màn.
- Cảm biến có thể phát dữ liệu nhiều chục lần mỗi giây, nhưng UI chỉ cần đổi **5 lần/giây**.
- Nếu cảm biến không tồn tại, màn hình phải hiện thông báo phù hợp chứ không crash.
- Khi màn hình chuyển sang `STOPPED`, phải ngừng listener để tránh hao pin.
- Khi quay lại màn hình, nếu được phép, tạo subscription mới và **không sử dụng timestamp/state đã cũ** như lần đo hiện tại.
- Khi người dùng chọn “Lưu đoạn đo”, chỉ các mẫu đã được **phê duyệt, giới hạn kích thước và gắn đúng tài khoản** mới được ghi vào Room; sync ra server bằng WorkManager sau đó.
- Khi tiến trình bị Android hủy, app có thể khôi phục ghi chú đã commit từ Room, **không giả định sensor listener vẫn chạy trong nền**.

Ví dụ thiết kế dùng `Sensor.TYPE_ACCELEROMETER`. Dữ liệu gia tốc bao gồm ảnh hưởng trọng lực và dùng đơn vị **m/s²**; nó **không** trực tiếp là vận tốc hay khoảng cách di chuyển.

## 2. Mục tiêu học tập

Sau bài, bạn có thể:

1. Phân biệt cảm biến continuous, on-change và one-shot; chọn đúng API đăng ký.
2. Đọc danh sách hoặc cảm biến mặc định bằng `SensorManager`, xử lý thiết bị thiếu phần cứng.
3. Đăng ký `SensorEventListener` đúng cách, kiểm return của `registerListener` và `unregisterListener` đối xứng.
4. Sử dụng lifecycle Activity, Compose và `repeatOnLifecycle` để ngắt thu thập khi không còn cần.
5. Phân biệt `samplingPeriodUs`, `maxReportLatencyUs`, timestamp của mẫu và tần suất render UI.
6. Hạn chế event tới UI mà không khiến tất cả callback phải recompose.
7. Hiểu batching/hardware FIFO, sự kiện đến thành cụm và giới hạn bảo đảm thời gian.
8. Nêu các giới hạn bảo mật/tần suất khi target Android 12+ và khi app chạy nền.
9. Tách luồng sensor dùng để hiển thị, thống kê và lưu dữ liệu theo yêu cầu.
10. Đo cadence thực, drop rate, latency và tình trạng pin thay vì tin tuyệt đối vào tham số đăng ký.
11. Viết unit test cho giảm tần suất, test lifecycle, test trên thiết bị/emulator.
12. Liên kết ghi đo cảm biến với Room/account/WorkManager mà không biến Worker thành listener cảm biến vô hạn.

## 3. Tổng quan kiến trúc: sensor khác nguồn dữ liệu Room

```mermaid
flowchart TD
    A["Cảm biến vật lý / sensor hub"] --> B["Android SensorService"]
    B --> C["SensorManager + SensorEventListener"]
    C --> D["Sensor source: snapshot có timestamp"]
    D --> E["Rate limiter / Flow coalescing"]
    E --> F["ViewModel / StateFlow UI"]
    F --> G["Compose chỉ render 5 Hz"]
    D --> H{"User có bấm ghi đoạn đo?"}
    H -->|Có| I["Bộ đệm giới hạn + chọn mẫu"]
    I --> J["Room: session + samples theo account"]
    J --> K["WorkManager đồng bộ khi phù hợp"]
    H -->|Không| L["Không lưu mẫu"]
    M["Lifecycle STARTED/STOPPED"] --> C
    N["Auth / account scope"] --> I
```

**Hai pipeline có mục đích khác nhau:**

- **Hiển thị:** chỉ cần một ảnh trạng thái gần hiện tại; việc bỏ bớt event là bình thường, miễn UI không biểu diễn sai ý nghĩa.
- **Ghi dữ liệu:** cần chính sách lưu mẫu/tần suất/timestamp/buffer riêng. Nếu ghi phục vụ phân tích khoa học, không được lẳng lặng dùng luồng đã `conflate` hay `sample` mà vẫn gọi là “đầy đủ mọi mẫu”.

Cùng dữ liệu ban đầu nhưng **hợp đồng độ đầy đủ khác nhau**. Đây là lý do không để UI tự quyết định dữ liệu nào cần lưu bền vững.

## 4. Các loại cảm biến và đặc điểm nhận event

| Cảm biến | Ví dụ Android API | Đặc tính cần lưu ý |
|---|---|---|
| Gia tốc kế | `Sensor.TYPE_ACCELEROMETER` | Thường continuous, các trục m/s²; có ảnh hưởng trọng lực. |
| Con quay hồi chuyển | `Sensor.TYPE_GYROSCOPE` | Thường continuous, rad/s; tiêu thụ năng lượng tùy phần cứng. |
| Ánh sáng | `Sensor.TYPE_LIGHT` | Thường on-change; không giả định số mẫu/giây đều. |
| Tiệm cận | `Sensor.TYPE_PROXIMITY` | Thường on-change; mức gần/xa phụ thuộc thiết bị. |
| Gia tốc tuyến tính | `Sensor.TYPE_LINEAR_ACCELERATION` | Loại bỏ ảnh hưởng trọng lực bằng ước lượng/hợp nhất; có thể không tồn tại. |
| Đếm bước | `Sensor.TYPE_STEP_COUNTER` | Semantics và quyền khác gia tốc; có thể yêu cầu `ACTIVITY_RECOGNITION` trên Android 10+. |
| Chuyển động đáng kể | `Sensor.TYPE_SIGNIFICANT_MOTION` | **One-shot trigger**; không dùng `registerListener` thông thường. |

**Không ép mọi loại cảm biến vào cùng một polling loop.** Với on-change, không có event mới có thể đơn giản nghĩa là giá trị chưa thay đổi. Với one-shot, API thường là `requestTriggerSensor(TriggerEventListener, sensor)`; ví dụ trong bài chỉ tập trung cảm biến continuous.

## 5. Đọc cảm biến mặc định và xử lý thiếu phần cứng

Android không yêu cầu mọi model máy có cùng bộ cảm biến. Một máy tính bảng hoặc emulator có thể thiếu cảm biến, hoặc sensor ảo hoạt động khác thiết bị thật.

```kotlin
import android.content.Context
import android.hardware.Sensor
import android.hardware.SensorManager

fun accelerometerOrNull(context: Context): Sensor? {
    val manager =
        context.getSystemService(Context.SENSOR_SERVICE)
            as SensorManager

    return manager.getDefaultSensor(
        Sensor.TYPE_ACCELEROMETER
    )
}
```

Khi return `null`:

- Render “Thiết bị không có cảm biến gia tốc hỗ trợ”.
- Ẩn/tắt nút “Bắt đầu đo” thay vì để một `!!` gây crash.
- Nếu tính năng chỉ là bổ sung, app ghi chú vẫn phải chạy bình thường.
- Không tự chuyển sang gyroscope/proximity vì các sensor đó **không đo cùng đại lượng**.
- Khi test, phân biệt “thiết bị thiếu cảm biến” và “đăng ký thất bại dù có sensor”.

### Khai báo Play device filtering có chủ đích

Nếu cảm biến chỉ phục vụ tính năng mở rộng:

```xml
<manifest ...>
    <uses-feature
        android:name="android.hardware.sensor.accelerometer"
        android:required="false" />
</manifest>
```

`required=false` cho phép ứng dụng được cài trên máy thiếu phần cứng; code **vẫn phải kiểm tra runtime**. Nếu tính năng cốt lõi thực sự không thể chạy thiếu sensor, `required=true` có thể được cân nhắc cùng tác động lọc thiết bị trên Google Play.

## 6. Quyền truy cập cảm biến không đồng nhất

Không có một permission runtime chung tên “READ_ALL_SENSORS” cho mọi loại cảm biến.

- Gia tốc kế/gyroscope thông thường **không yêu cầu** runtime permission như camera, nhưng chịu giới hạn nền/tần suất và quyền riêng tư tương ứng.
- `TYPE_STEP_COUNTER`/`TYPE_STEP_DETECTOR` trên một số bản Android có yêu cầu `ACTIVITY_RECOGNITION`; kiểm tra API/target và yêu cầu người dùng cấp quyền khi cần.
- Nhịp tim và một số cảm biến sức khỏe có quyền/điều kiện khác, gồm `BODY_SENSORS` và quy định truy cập nền tùy API.
- Sensor access khác vị trí GPS, camera và microphone: không “dùng ké” quyền của một nhóm cho nhóm khác.
- Một SDK bên thứ ba có thể đọc sensor thay app; cần kiểm tra SDK, công bố quyền và tuân thủ chính sách riêng tư.

Bài này dùng **gia tốc kế trực tiếp trong foreground** để tránh giả định sai rằng mọi sensor đều cần xin quyền người dùng như nhau.

### Sensor data có thể là dữ liệu riêng tư

Gia tốc và dữ liệu chuyển động có thể tiết lộ hành vi, hoạt động hoặc thông tin nhạy cảm khi tích lũy lâu dài. Chỉ lấy khi cần, giải thích mục đích, hạn chế lưu, không log raw samples, không gửi đi nếu chưa có cơ sở quyền/consent phù hợp.

## 7. Ba thông số rất hay bị nhầm

Khi gọi `registerListener`:

- `samplingPeriodUs`: **khoảng thời gian lấy mẫu mong muốn**, đơn vị **microsecond (µs)**, chỉ là **gợi ý** cho hệ thống.
- `maxReportLatencyUs`: **độ trễ giao sự kiện tối đa được yêu cầu** khi hỗ trợ batching, cũng bằng µs; không định nghĩa tốc độ dữ liệu được sinh ra.
- `event.timestamp`: thời điểm sample được ghi nhận ở sensor framework, đơn vị **nanosecond (ns)** theo đồng hồ monotonic của sensor; không phải `System.currentTimeMillis()`.

Một chuyển đổi cơ bản:

```text
samplingPeriodUs = 20_000 µs
                 = 0,020 s
                 ⇒ 1 / 0,020 = 50 mẫu/s mong muốn (50 Hz)

samplingPeriodUs = 50_000 µs
                 = 0,050 s
                 ⇒ 20 Hz mong muốn

UI refresh = 200 ms
           = 0,200 s
           ⇒ 5 lần cập nhật/s mong muốn

maxReportLatencyUs = 500_000 µs
                   = 0,5 s: có thể giao sự kiện thành cụm
```

**Không có phép đồng nhất** “đăng ký 50 Hz” = “callback luôn đều 20 ms” = “Compose recompose 50 lần/s”. Hệ thống có thể giao nhanh/chậm khác yêu cầu; batching có thể dồn sự kiện; UI có thể chỉ cần 5 Hz.

## 8. Chọn SENSOR_DELAY_* hay giá trị microsecond?

Android cung cấp các preset:

```kotlin
SensorManager.SENSOR_DELAY_NORMAL
SensorManager.SENSOR_DELAY_UI
SensorManager.SENSOR_DELAY_GAME
SensorManager.SENSOR_DELAY_FASTEST
```

Ý nghĩa: các mức độ nhanh chậm **theo mục tiêu sử dụng**, không phải hằng số mà bạn nên dùng để cam kết một số Hz chính xác trên mọi máy.

Nếu bài toán cần khoảng mong muốn rõ:

```kotlin
val desiredPeriodUs = 20_000 // 50 Hz mục tiêu.
manager.registerListener(
    listener,
    accelerometer,
    desiredPeriodUs
)
```

Dù dùng preset hay microsecond, hãy **đo `event.timestamp` thực tế** và năng lượng trên thiết bị. Đừng chọn `SENSOR_DELAY_FASTEST` cho một con số UI chỉ đổi mỗi 200 ms.

## 9. minDelay không phải bảo đảm callback thực tế

`Sensor.minDelay` (microsecond) mô tả thời gian tối thiểu phần cứng tuyên bố hỗ trợ trong điều kiện tương ứng. Với một số sensor on-change, nó có thể là `0`.

```kotlin
fun theoreticalMaxRateHz(sensor: Sensor): Double? {
    val minDelayUs = sensor.minDelay
    return if (minDelayUs > 0) {
        1_000_000.0 / minDelayUs.toDouble()
    } else {
        null
    }
}
```

Nếu trả `null`, **không chia cho 0** hay kết luận sensor chạy vô hạn Hz. Nếu trả 100 Hz, đó là chỉ dấu capability; tần suất app thực nhận còn phụ thuộc policy hệ thống, sensor, ứng dụng khác và công việc nền.

Trên phần cứng có nhiều instance một loại sensor, `getDefaultSensor` chọn mặc định theo policy Android. Nếu ứng dụng yêu cầu một sensor cụ thể, có thể tra `getSensorList(type)` và kiểm thuộc tính từng sensor theo bài toán.

## 10. Đăng ký listener đúng và không làm I/O trong callback

Ví dụ Activity đơn giản cho màn ghi chú thử nghiệm:

```kotlin
import android.hardware.Sensor
import android.hardware.SensorEvent
import android.hardware.SensorEventListener
import android.hardware.SensorManager
import android.os.Bundle
import androidx.activity.ComponentActivity

class MotionActivity : ComponentActivity(), SensorEventListener {
    private lateinit var manager: SensorManager
    private var accelerometer: Sensor? = null
    private var registered = false

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        manager = getSystemService(SENSOR_SERVICE) as SensorManager
        accelerometer = manager.getDefaultSensor(
            Sensor.TYPE_ACCELEROMETER
        )
        // UI phải có trạng thái "không hỗ trợ" khi null.
    }

    override fun onStart() {
        super.onStart()
        val sensor = accelerometer ?: return
        if (registered) return

        registered = manager.registerListener(
            this,
            sensor,
            50_000 // 20 Hz yêu cầu; UI sẽ throttle riêng.
        )
    }

    override fun onSensorChanged(event: SensorEvent) {
        if (event.sensor.type != Sensor.TYPE_ACCELEROMETER) return
        if (event.values.size < 3) return

        // Copy một snapshot nhỏ; không giữ object SensorEvent.
        val x = event.values[0]
        val y = event.values[1]
        val z = event.values[2]
        val recordedAtNs = event.timestamp

        // Chỉ chuyển snapshot tới tầng tính toán/UI nhẹ.
        // Không ghi từng mẫu vào Room hoặc gọi HTTP ở đây.
        onMotionSample(x, y, z, recordedAtNs)
    }

    override fun onAccuracyChanged(
        sensor: Sensor,
        accuracy: Int
    ) {
        // Nếu độ chính xác quan trọng, báo trạng thái phù hợp.
    }

    override fun onStop() {
        if (registered) {
            manager.unregisterListener(this)
            registered = false
        }
        super.onStop()
    }

    private fun onMotionSample(
        x: Float, y: Float, z: Float, timestampNs: Long
    ) {
        // Được định nghĩa ở tầng state/VM thực của ứng dụng.
    }
}
```

### Những chi tiết cần chú ý

- `registerListener` trả `Boolean`: đăng ký có thể thất bại; không coi listener luôn tồn tại.
- `unregisterListener(this)` phải dùng đúng listener đã đăng ký.
- `onStart/onStop` phù hợp khi chỉ cần sensor trong thời gian Activity visible/STARTED. Với privacy khắt khe chỉ muốn khi người dùng tương tác trực tiếp, cân nhắc `onResume/onPause`.
- `SensorEvent.values` là mảng chứa sample có thể được hệ thống tái sử dụng; **không** lưu chính object `SensorEvent` hoặc reference tới `values` để xử lý bất đồng bộ.
- Khi callback tới nhiều lần mỗi giây, chỉ làm tối thiểu. Không re-render toàn màn hình hoặc mở transaction database cho từng callback.

## 11. Chọn vòng đời STARTED hay RESUMED?

| Vòng đời | Khi nào đăng ký | Khi nào hủy | Phù hợp |
|---|---|---|---|
| `onStart/onStop` hoặc `repeatOnLifecycle(STARTED)` | Màn đang visible/STARTED. | Khi Activity không còn STARTED. | Dashboard sensor chỉ cần lúc người dùng thấy màn. |
| `onResume/onPause` hoặc `repeatOnLifecycle(RESUMED)` | Màn tương tác/resumed. | Khi mất focus/resumed. | Đo chỉ khi user đang tương tác trực tiếp. |
| `Application` lifetime | Khi process sống. | Quản lý thủ công. | **Không mặc định phù hợp** với dữ liệu chuyển động UI; dễ hao pin. |
| `Service/FGS` | Khi có use case nền chính đáng, được phép. | Khi việc nền kết thúc. | Ghi đo liên tục có UX/quyền/chính sách nền riêng. |
| `Worker` | Khi scheduler cho phép công việc bền vững. | Khi hoàn thành job. | Upload/đồng bộ bản ghi đã lưu, **không** thay vòng đo sensor thời gian thực. |

**Chọn một vòng đời có ý nghĩa nghiệp vụ**, không chỉ vòng đời kỹ thuật ngắn nhất. Nếu một composable vẫn nằm trong back stack nhưng không hiển thị, collector phải dừng theo lifecycle tương ứng.

## 12. Vòng đời khác nhau của Activity, ViewModel và Compose

Trong Android Compose:

- Activity có `LifecycleOwner` (STARTED/STOPPED).
- Composable tham gia **composition**; có thể recomposition nhiều lần.
- ViewModel có thể sống qua configuration changes và navigation owner.
- Cảm biến liên tục có thể tiếp tục phát ngay cả khi người dùng không còn xem màn **nếu subscription được giữ sai scope**.

Anti-pattern:

```kotlin
@Composable
fun BadMotionScreen(context: Context) {
    val sensorManager = context.getSystemService(
        Context.SENSOR_SERVICE
    ) as SensorManager
    val accelerometer = sensorManager.getDefaultSensor(
        Sensor.TYPE_ACCELEROMETER
    ) ?: return

    // SAI: register một listener mới trong mỗi recomposition.
    sensorManager.registerListener(
        object : SensorEventListener {
            override fun onSensorChanged(event: SensorEvent) {}
            override fun onAccuracyChanged(
                sensor: Sensor, accuracy: Int
            ) {}
        },
        accelerometer,
        SensorManager.SENSOR_DELAY_FASTEST
    )
}
```

Đoạn này cố ý là **anti-pattern có cấu trúc Kotlin**: dù đã tìm thấy cảm biến, việc đăng ký trực tiếp trong body Composable vẫn không có nơi hủy, gây callback trùng lặp và có thể chiếm CPU/pin.

**Không suy rằng `remember { ... }` tự unregister.** Nó giữ một object trong composition, còn callback hệ thống vẫn phải được tháo khi lifecycle không phù hợp.

## 13. Bọc SensorManager thành một nguồn Flow có hủy đăng ký

`callbackFlow` cho phép biến callback sang Flow và dùng `awaitClose` để **unregister khi collector bị cancel**. Nguồn này là cold flow: chỉ bắt đầu sensor khi có collector.

```kotlin
import android.content.Context
import android.hardware.Sensor
import android.hardware.SensorEvent
import android.hardware.SensorEventListener
import android.hardware.SensorManager
import kotlinx.coroutines.channels.Channel
import kotlinx.coroutines.channels.awaitClose
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.buffer
import kotlinx.coroutines.flow.callbackFlow

data class MotionSample(
    val x: Float,
    val y: Float,
    val z: Float,
    val timestampNs: Long,
    val accuracy: Int
)

class SensorUnavailableException :
    IllegalStateException("Accelerometer unavailable")

class AccelerometerSource(context: Context) {
    private val appContext = context.applicationContext

    fun samples(
        samplingPeriodUs: Int = 20_000
    ): Flow<MotionSample> = callbackFlow {
        val manager = appContext.getSystemService(
            Context.SENSOR_SERVICE
        ) as SensorManager

        val sensor =
            manager.getDefaultSensor(Sensor.TYPE_ACCELEROMETER)

        if (sensor == null) {
            close(SensorUnavailableException())
            return@callbackFlow
        }

        val listener = object : SensorEventListener {
            private var accuracy = SensorManager.SENSOR_STATUS_ACCURACY_MEDIUM

            override fun onSensorChanged(event: SensorEvent) {
                if (event.sensor.type != Sensor.TYPE_ACCELEROMETER ||
                    event.values.size < 3
                ) return

                val snapshot = MotionSample(
                    x = event.values[0],
                    y = event.values[1],
                    z = event.values[2],
                    timestampNs = event.timestamp,
                    accuracy = accuracy
                )

                // Không block thread callback khi collector chậm.
                trySend(snapshot)
            }

            override fun onAccuracyChanged(
                sensor: Sensor,
                accuracyValue: Int
            ) {
                accuracy = accuracyValue
            }
        }

        val ok = manager.registerListener(
            listener,
            sensor,
            samplingPeriodUs
        )
        if (!ok) {
            close(IllegalStateException("Sensor registration failed"))
            return@callbackFlow
        }

        awaitClose {
            manager.unregisterListener(listener)
        }
    }.buffer(Channel.CONFLATED)
}
```

### Có gì trong code trên?

- `context.applicationContext` không giữ Activity context lâu hơn vòng đời màn.
- `callbackFlow` đóng khi thiếu sensor hoặc đăng ký thất bại.
- `onSensorChanged` copy Float và timestamp ngay; không giữ reference tới mảng có thể tái sử dụng.
- `trySend` không block callback; `buffer(Channel.CONFLATED)` giữ mẫu mới nhất cho consumer chậm. Mẫu trung gian **bị bỏ có chủ đích**.
- `awaitClose` đảm bảo collector cancel → unregister listener.
- `onAccuracyChanged` cung cấp metadata độ chính xác; semantics phụ thuộc sensor cụ thể.
- Nếu collector chạy ở nhiều thread, cần chú ý shared state `accuracy`: production có thể chọn chạy callback/đọc metadata cùng một Handler hoặc state thread-safe. Ví dụ ưu tiên trình bày vòng đời/copy snapshot.

**Không dùng flow này để khẳng định đã lưu toàn bộ mẫu**. `CONFLATED` là lựa chọn có chủ đích cho UI; pipeline ghi dữ liệu cần buffer/backpressure và định nghĩa mất mẫu khác.

## 14. Tại sao không giữ SensorEvent/values để xử lý sau?

Anti-pattern:

```kotlin
val samples = mutableListOf<FloatArray>()

override fun onSensorChanged(event: SensorEvent) {
    // SAI: giữ tham chiếu tới mảng do sensor callback cung cấp.
    samples += event.values
}
```

Một số implementation tái sử dụng object/array callback. Kết quả nhiều entry có thể cùng trỏ đến dữ liệu sau cùng, sai timestamp hoặc sai phân tích.

Ít nhất cần:

```kotlin
override fun onSensorChanged(event: SensorEvent) {
    val copiedValues = event.values.copyOf()
    val timestampNs = event.timestamp

    // Gói thành data class bất biến trước khi enqueue.
    val sample = RawSensorSample(
        values = copiedValues,
        timestampNs = timestampNs
    )
    ingestSafely(sample)
}
```

`RawSensorSample`, `ingestSafely` là types/functions của ứng dụng. Với UI chỉ cần ba trục, copy thành ba `Float` riêng như `MotionSample` giúp tránh allocation mảng không cần thiết.

**Dữ liệu có timestamp của chính mẫu**, không gắn `System.currentTimeMillis()` ở lúc UI đọc lại một batch rồi coi mỗi row có thời điểm mới.

## 15. Đọc trong Compose bằng repeatOnLifecycle

Một pattern để subscription chỉ tồn tại khi màn hình STARTED:

```kotlin
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.lifecycle.compose.LocalLifecycleOwner
import androidx.lifecycle.repeatOnLifecycle
import kotlinx.coroutines.FlowPreview
import kotlinx.coroutines.flow.sample
import kotlinx.coroutines.flow.catch

@OptIn(FlowPreview::class)
@Composable
fun MotionScreen(
    source: AccelerometerSource,
    viewModel: MotionViewModel
) {
    val owner = LocalLifecycleOwner.current
    val ui by viewModel.uiState.collectAsStateWithLifecycle()

    LaunchedEffect(owner, source) {
        owner.lifecycle.repeatOnLifecycle(
            Lifecycle.State.STARTED
        ) {
            source.samples(samplingPeriodUs = 20_000)
                .sample(200L) // Tối đa khoảng 5 UI events/s.
                .catch { viewModel.showSensorError() }
                .collect { sample ->
                    viewModel.acceptSample(sample)
                }
        }
    }

    Text(ui.text)
}
```

`MotionViewModel` là ViewModel của project (ví dụ ở mục tiếp theo). Đoạn này cần các dependency AndroidX Lifecycle Compose/Kotlin Coroutines phù hợp. `sample` là API có thể cần opt-in `FlowPreview` theo phiên bản coroutines.

**Vì sao cả hai lifecycle?**

- `LaunchedEffect` hủy coroutine khi composable rời composition/key thay đổi.
- `repeatOnLifecycle(STARTED)` **cancel block khi lifecycle dừng và khởi động lại khi STARTED**.
- `callbackFlow.awaitClose` gỡ listener mỗi lần block bị cancel.
- `collectAsStateWithLifecycle` thu state từ ViewModel theo lifecycle, nhưng **một mình nó không tự cancel sensor registration nếu nguồn cảm biến đang được collect ở ViewModel scope khác**.
- Đừng dùng `LaunchedEffect(Unit)` rồi giữ listener mãi khi màn đã vào back stack không hiện nếu lifecycle owner vẫn STARTED. Scope navigation owner/visibility cần phù hợp cấu trúc màn thật.

## 16. ViewModel chỉ nhận snapshot đã giảm tải

ViewModel không cần cầm `SensorManager` hoặc `SensorEvent`:

```kotlin
import androidx.lifecycle.ViewModel
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlin.math.sqrt

data class MotionUiState(
    val text: String = "Chưa có dữ liệu"
)

class MotionViewModel : ViewModel() {
    private val mutableUi = MutableStateFlow(MotionUiState())
    val uiState: StateFlow<MotionUiState> =
        mutableUi.asStateFlow()

    fun acceptSample(sample: MotionSample) {
        val magnitude = sqrt(
            sample.x * sample.x +
            sample.y * sample.y +
            sample.z * sample.z
        )

        mutableUi.value = MotionUiState(
            text = "Gia tốc (m/s²): " +
                "x=" + "%.2f".format(sample.x) +
                ", y=" + "%.2f".format(sample.y) +
                ", z=" + "%.2f".format(sample.z) +
                ", |a|=" + "%.2f".format(magnitude)
        )
    }

    fun showSensorError() {
        mutableUi.value = MotionUiState(
            text = "Không thể đọc cảm biến trên thiết bị này"
        )
    }
}
```

Đây là ViewModel cho **demo UI**; format chuỗi theo locale có thể được thay bằng `NumberFormat`/resource theo ngôn ngữ. Với sản phẩm thật, nên giữ **dữ liệu số typed** trong UiState rồi format gần UI thay vì giữ mọi thông tin ở một chuỗi.

Khi UI cập nhật 5 Hz, Compose vẫn có thể recompose thêm hoặc ít lần vì các nguồn state khác; **5 Hz là mục tiêu phát update từ nguồn sensor**, không phải lời hứa cố định về số lần render framework.

## 17. Ba tầng giới hạn tần suất — chọn theo đúng vấn đề

| Tầng | Mục tiêu | Công cụ | Không bảo đảm |
|---|---|---|---|
| **Sensor sampling** | Giảm tốc độ phần cứng/phát event được yêu cầu. | `registerListener(..., samplingPeriodUs)` | Không áp Hz chính xác trên mọi thiết bị. |
| **Delivery/batching** | Gom nhiều event để giảm số lần đánh thức CPU. | `maxReportLatencyUs`, FIFO hỗ trợ. | Không giảm số mẫu được sinh; có thể thành burst. |
| **Consumer/UI rate** | Không recompose/update biểu đồ quá thường xuyên. | Flow `sample`, `conflate`, explicit rate gate. | Không tự ngừng sensor hay đảm bảo đủ mẫu cho phân tích. |

Với ví dụ:

- Sensor yêu cầu 50 Hz (`20_000 µs`).
- UI nhận khoảng 5 Hz (`sample(200L)`).
- Nếu cần lưu một đoạn đo trong 10 giây để phân tích, chọn một chiến lược ghi riêng và nói rõ đây là ~50 Hz lý thuyết, không hứa đúng 500 mẫu.

**`conflate()` khác `sample(200L)`:** conflate giữ mới nhất khi consumer chậm; nếu consumer rất nhanh vẫn có thể xử lý gần hết. sample chủ động phát theo nhịp lấy mẫu của operator, giúp giới hạn phát UI.

## 18. Giảm tần suất theo timestamp: mẫu thuần Kotlin dễ unit test

Nếu muốn giữ dữ liệu đại diện mỗi khoảng 200 ms theo **timestamp của sensor**:

```kotlin
class EventTimestampGate(
    private val minIntervalNs: Long
) {
    init {
        require(minIntervalNs > 0)
    }

    private var lastAcceptedNs: Long? = null

    fun accept(timestampNs: Long): Boolean {
        val previous = lastAcceptedNs
        if (previous == null) {
            lastAcceptedNs = timestampNs
            return true
        }

        if (timestampNs < previous) {
            // Bỏ event cũ/đến sai thứ tự.
            return false
        }

        if (timestampNs - previous >= minIntervalNs) {
            lastAcceptedNs = timestampNs
            return true
        }
        return false
    }

    fun reset() {
        lastAcceptedNs = null
    }
}
```

Giá trị cho 5 Hz là `minIntervalNs=200_000_000L`. Ví dụ:

```text
event.timestamp (ms quy đổi tương đối): 0, 20, 40, ..., 180, 200, 220
accepted:                            0,                 200
```

### Cảnh báo về batch

Nếu FIFO giao 20 sự kiện một lúc, timestamp gate có thể chọn các mẫu có timestamp cách nhau 200 ms **nhưng consumer vẫn nhận nhiều mẫu được chọn trong cùng một burst**. Nó giới hạn **độ dày mẫu theo thời gian đo**, không bảo đảm UI chỉ update 5 lần mỗi giây thời gian thực.

Để kiểm soát render theo thời gian nhận, dùng Flow `sample` hoặc một gate dựa trên `SystemClock.elapsedRealtimeNanos()` khi UI xử lý. **Hai thời gian có ý nghĩa khác nhau** và không nên đổi chỗ một cách ngẫu nhiên.

## 19. Đo tốc độ thực nhận từ sensor timestamps

Không tính tần suất bằng số event / thời gian từ khi màn hình mở nếu có thời gian pause hoặc batching. Có thể tính từ **delta timestamp hợp lệ**:

```kotlin
data class CadenceMetrics(
    val validIntervals: Int,
    val meanHz: Double?
)

fun meanRateHz(timestampsNs: List<Long>): CadenceMetrics {
    val deltas = timestampsNs.zipWithNext { a, b -> b - a }
        .filter { it > 0L }

    if (deltas.isEmpty()) {
        return CadenceMetrics(0, null)
    }

    val meanDeltaNs =
        deltas.map { it.toDouble() }.average()

    return CadenceMetrics(
        validIntervals = deltas.size,
        meanHz = 1_000_000_000.0 / meanDeltaNs
    )
}
```

**Giới hạn của phép tính:** đây là trung bình giữa **những mẫu app đã giữ**. Nếu Flow bị `conflate` hoặc rate gate đã loại mẫu trước khi đo, kết quả sẽ là tốc độ **sau giảm mẫu**, không phải tần suất raw listener nhận. Đặt bộ đếm raw **trước** bước giảm tải khi cần đo sensor delivery thật.

Để đánh giá độ đều, nên thêm percentiles `Δt` (p50/p95), số interval quá dài, số event hợp lệ, mức accuracy và thời gian app STOPPED. Không kết luận chỉ từ một giá trị meanHz.

## 20. Batching bằng maxReportLatencyUs

Khi không cần phản hồi tức thì và cảm biến có hardware FIFO, có thể yêu cầu batching:

```kotlin
val sensor = manager.getDefaultSensor(
    Sensor.TYPE_ACCELEROMETER
) ?: return

val samplingPeriodUs = 50_000    // ~20 Hz mục tiêu
val maxReportLatencyUs = 500_000 // tối đa ~0,5 s mong muốn

val ok = manager.registerListener(
    listener,
    sensor,
    samplingPeriodUs,
    maxReportLatencyUs
)
```

Một thiết bị có FIFO có thể đo khoảng 20 Hz nhưng **giao event thành một hoặc nhiều đợt**. Khi buffer đầy hoặc deadline tới, ứng dụng nhận nhiều callback liên tiếp; timestamp từng event vẫn mô tả thời điểm sample.

Kiểm tra khả năng phần cứng:

```kotlin
val maxFifoEvents = sensor.fifoMaxEventCount
val reservedFifoEvents = sensor.fifoReservedEventCount
val wakeUp = sensor.isWakeUpSensor
```

- Nếu `maxFifoEvents == 0`, không có FIFO phần cứng tương ứng; đăng ký latency dương có thể cư xử gần như không batching.
- `maxReportLatencyUs` là yêu cầu độ trễ tối đa mong muốn, **không phải đồng hồ hẹn chắc chắn** trong mọi hoàn cảnh.
- Bộ đệm nhỏ có thể đầy và gửi sớm.
- Non-wake-up sensor không tự đánh thức application processor khi thiết bị suspend; dữ liệu có thể không được nhận nếu app/OS đang ngủ.
- Batching giúp giảm wake-up khi được hỗ trợ, **không thay thế** việc unregister khi màn hình dừng.

## 21. SensorEventListener2, flush và các ranh giới của batching

Nếu sản phẩm thực sự cần chốt một batch trước khi dừng việc thu thập, `SensorEventListener2` có callback `onFlushCompleted`:

```kotlin
import android.hardware.Sensor
import android.hardware.SensorEvent
import android.hardware.SensorEventListener2

class BatchAwareListener : SensorEventListener2 {
    override fun onSensorChanged(event: SensorEvent) {
        // Copy sample nhỏ và enqueue vào buffer có giới hạn.
    }

    override fun onAccuracyChanged(sensor: Sensor, accuracy: Int) {
    }

    override fun onFlushCompleted(sensor: Sensor) {
        // Nhận biết yêu cầu flush đã hoàn tất cho sensor.
        // Có thể chốt trạng thái batch tại đây.
    }
}
```

Khi đã đăng ký một listener phù hợp:

```kotlin
val requested = manager.flush(batchAwareListener)
```

**Không giả định `flush()` luôn thành công**: phải kiểm giá trị trả, trạng thái đăng ký và chính sách hỗ trợ của device. Với `SensorEventListener2`, callback có thể tới sau yêu cầu, và cần điều phối với thao tác dừng/đóng ghi đo; không gọi unregister rồi chờ một callback chắc chắn sẽ tới sau đó.

Một ứng dụng ghi chú đơn giản chỉ cần hiển thị X/Y/Z thường **không cần batching hoặc flush thủ công**. Hãy dùng nó khi có yêu cầu năng lượng/dữ liệu rõ ràng, không vì muốn code phức tạp hơn.

## 22. Độ chính xác, nhiễu và hệ tọa độ

`SensorEvent` không đảm bảo mẫu hoàn toàn chính xác, cũng không tự chuyển đổi dữ liệu về hệ tọa độ của giao diện.

- Gia tốc kế đo **m/s²** theo trục **thiết bị** và bao gồm ảnh hưởng trọng lực.
- Gyroscope thường trả **rad/s**, không phải độ/giây.
- Các trục sensor có hệ tọa độ gắn với thiết bị; khi giao diện xoay, **không** mặc nhiên xoay cùng hệ trục sensor.
- Một cảm biến ánh sáng có thể chỉ phát khi mức lux thay đổi.
- `onAccuracyChanged` có thể báo mức accuracy tùy loại sensor; không nên biến mọi sample thành “đã hiệu chuẩn” mà không kiểm.

Một magnitude đơn giản:

```kotlin
import kotlin.math.sqrt

fun accelerationMagnitude(
    x: Float, y: Float, z: Float
): Float = sqrt(x * x + y * y + z * z)
```

Nếu thiết bị nằm yên, magnitude có thể ở gần gia tốc trọng trường chứ **không gần 0**. Nếu muốn gia tốc loại bỏ trọng lực, cần sensor/thuật toán thích hợp; không đơn giản lấy độ lớn của raw accelerometer làm “mức di chuyển”.

**Không suy vận tốc/vị trí bằng tích phân liên tục các mẫu gia tốc thô** mà bỏ qua drift, calibration, bias và hệ tọa độ — kết quả có thể nhanh chóng sai lệch.

## 23. Android 12+: rate limiting cho một số cảm biến chuyển động

Theo Android Developers, với app **target Android 12 (API 31) trở lên**, dữ liệu từ một số cảm biến như accelerometer, gyroscope và geomagnetic field bị **giới hạn tần suất** để bảo vệ quyền riêng tư:

- `SensorManager.registerListener(...)`: giới hạn ở **200 Hz** cho những sensor chịu chính sách này.
- `SensorDirectChannel`: giới hạn thường về mức `RATE_NORMAL`, khoảng 50 Hz.
- Nếu use case có nhu cầu thu mẫu nhanh hơn mức này và thiết bị hỗ trợ, phải đánh giá và khai `HIGH_SAMPLING_RATE_SENSORS` theo contract.
- Nếu **microphone access toggle** ở trạng thái tắt trên thiết bị phù hợp, các giới hạn liên quan có thể vẫn được áp dụng dù app đã khai quyền này.
- `HIGH_SAMPLING_RATE_SENSORS` **không bảo đảm** phần cứng sẽ giao tốc độ yêu cầu, và không cho phép bỏ qua hạn chế background.

```xml
<!-- Chỉ thêm khi có nhu cầu hợp lệ, đã kiểm thử và đánh giá quyền riêng tư. -->
<manifest ...>
    <uses-permission
        android:name=
            "android.permission.HIGH_SAMPLING_RATE_SENSORS" />
</manifest>
```

**Ví dụ bài học chỉ cần 20–50 Hz**, không nên thêm quyền tăng tốc độ mẫu để “phòng khi cần”. Nếu đăng ký quá nhanh mà không đáp ứng quy tắc nền tảng, có thể gặp `SecurityException`; xử lý và test theo target SDK thực tế.

Nguồn đối chiếu: [Android Developers — Sensors overview, Sensor rate-limiting](https://developer.android.com/develop/sensors-and-location/sensors/sensors_overview).

## 24. Android 9+: hạn chế truy cập sensor trong background

Trên Android 9 (API 28) trở lên, Android hạn chế app ở **background** nhận dữ liệu từ nhiều cảm biến continuous, on-change và one-shot. Vì vậy:

- Không dựa vào listener được đăng ký trong Activity để lấy sensor sau khi màn dừng.
- Không tạo một `Application` singleton register vĩnh viễn rồi mong nó vẫn nhận mẫu khi app ở background.
- Với nhu cầu foreground UI, **unregister ở `onStop` hoặc `onPause` phù hợp** là hướng chính.
- Nếu sản phẩm có use case chính đáng ghi đo kéo dài khi người dùng chuyển khỏi màn, phải đánh giá **foreground service** cùng type, permission, điều kiện bắt đầu từ background và chính sách Google Play/Android hiện hành; không tự bypass bằng WorkManager hoặc broadcast.
- Doze, standby và OEM power management còn tác động tới hành vi; test thực tế và công bố rõ giới hạn cho người dùng.

**Foreground service không phải giấy phép chạy sensor vô thời hạn.** Nó có các yêu cầu và hạn chế riêng; hãy thiết kế phiên đo được người dùng chủ động khởi chạy, có dấu hiệu đang hoạt động và cơ chế dừng rõ ràng khi thực sự cần background measurement.

Nguồn: [Android Developers — Sensors overview, best practices](https://developer.android.com/develop/sensors-and-location/sensors/sensors_overview).

## 25. Đừng dùng WorkManager để đăng ký sensor liên tục

Một anti-pattern:

```kotlin
class WrongSensorWorker(
    context: Context,
    params: WorkerParameters
) : CoroutineWorker(context, params) {
    override suspend fun doWork(): Result {
        // SAI VỀ MÔ HÌNH:
        // đăng ký SensorEventListener, rồi while(true) chờ mẫu
        // để "giữ sensor chạy vĩnh viễn" trong background.
        return Result.success()
    }
}
```

`WorkManager` có ích cho **công việc bền vững có điểm kết thúc**, constraints và retry; nó **không là API thay thế foreground continuous sensing** và không cam kết chạy ở chính xác thời điểm/tốc độ đo.

**Đường đi đúng cho ứng dụng ghi chú:**

```text
User START ghi đo khi màn foreground
    ↓
Sensor subscription theo lifecycle và trạng thái user consent
    ↓
Bộ đệm giới hạn / bản đo đã xác minh
    ↓
Room transaction commit phiên đo
    ↓
enqueue WorkManager gửi bản ghi khi đủ mạng
    ↓
Server ACK, cập nhật metadata đúng account
```

Đối với công việc HTTP sync đã lưu, Worker không cần khởi tạo `SensorManager`. Nó đọc Room outbox và gửi payload bền vững có idempotency command ID.

## 26. Tính toán chi phí mẫu, CPU và dung lượng

Giả sử yêu cầu **50 Hz** liên tục trong **2 phút**:

```text
50 mẫu/giây × 120 giây = 6.000 mẫu lý thuyết

Nếu UI cập nhật 5 Hz:
5 lần/giây × 120 giây = 600 lần phát UI lý thuyết

Tỷ lệ UI : sensor = 600 : 6.000 = 1 : 10
```

Đây là **ước lượng minh họa**, không phải bảo đảm Android giao đúng 6.000 mẫu.

Nếu mỗi mẫu logic chứa `x, y, z` (3 Float = 12 B), `timestampNs` (Long = 8 B) và `accuracy` (Int = 4 B), tổng trường dữ liệu thô là **24 B/mẫu** trước overhead của object/DB/serialization. Với 6.000 mẫu: **144.000 B** (≈ 140,6 KiB) chỉ tính các trường này.

Trong thực tế:

- Kotlin object có overhead và allocation riêng.
- Room row + index có overhead.
- JSON/Protobuf/CSV có chi phí serialization khác nhau.
- Buffer Flow và list giữ nhiều object có thể tăng bộ nhớ đáng kể.
- Tần suất đánh thức CPU và callback recompose cũng ảnh hưởng pin.

**Hãy đo trên thiết bị**, không lấy 24 B/mẫu làm dự báo dung lượng SQLite chính xác.

## 27. Tách ba cấu hình năng lượng theo nhu cầu

| Tình huống | Sensor sampling mục tiêu | UI update mục tiêu | Hành động khi màn dừng |
|---|---|---|---|
| Nhãn gia tốc đơn giản | ~10–20 Hz | ~2–5 Hz | Unregister. |
| Biểu đồ chuyển động khi người dùng tương tác | ~20–50 Hz | ~10–20 Hz hoặc theo frame/nhu cầu | Unregister hoặc giảm mức nếu cần theo policy. |
| Đo đoạn dữ liệu ngắn chủ động | Mức đã kiểm thử theo phân tích, có thể 50 Hz | UI độc lập, ví dụ 5 Hz | Chốt/hủy đo rõ ràng, commit buffer theo policy. |
| Phân tích hiếm, không cần realtime | Ưu tiên loại sensor phù hợp/on-change | Khi giá trị thay đổi, không polling | Unregister. |

Các con số **là lựa chọn minh họa của sản phẩm**, không phải bộ preset SDK bắt buộc. Mỗi cảm biến có minDelay, năng lượng và quality khác nhau.

Một chính sách điều chỉnh:

- Nếu người dùng tắt biểu đồ, giảm tốc hoặc hủy subscription.
- Nếu chỉ cần một ngưỡng biến đổi thô, không chọn `FASTEST`.
- Nếu accuracy xuống thấp, hiện trạng thái degraded thay vì giữ một chỉ số đẹp nhưng sai.
- Khi screen stop hoặc mất quyền, ngừng thu thập và giải phóng tài nguyên.
- Không ghi raw motion vào analytics/Crashlytics chỉ để debug tần suất.

## 28. Thay sampling rate khi UI chuyển chế độ

Muốn chuyển từ 20 Hz sang 50 Hz, cách dễ hiểu là **unregister listener cũ rồi register lại** với tham số mới trong một lifecycle rõ ràng. Không giả định gọi `registerListener` liên tiếp trên cùng listener tạo đúng hai subscription hay luôn áp cấu hình mới như ý.

Pseudocode:

```text
onRateChanged(newRateUs):
    nếu không STARTED hoặc chưa có sensor: chỉ cập nhật preference
    hủy collector hiện tại (awaitClose -> unregister)
    tạo collector mới với samplingPeriodUs mới
    reset bộ lọc/timestamp gate theo phiên đo
    UI hiện "Đang điều chỉnh..."
    đo rate nhận thực sau khi ổn định
```

Với Compose:

```kotlin
// Khi user chọn mode mới, đưa mode vào key của LaunchedEffect
// hoặc Flow flatMapLatest theo mode trong scope STARTED.
// Đừng vừa giữ listener Activity vừa giữ listener ViewModel
// nếu ứng dụng chỉ cần một subscription theo màn.
```

**Lựa chọn một owner** cho sensor subscription để tránh “hai người nghe” cùng đăng ký, tăng tải và khó test. Nếu nhiều màn cần dùng chung sensor khi visible, một sensor repository có reference counting và lifecycle rõ có thể phù hợp hơn, nhưng cần chính sách kết thúc khi không còn subscriber.

## 29. Timestamps: sensor time khác wall-clock và thời gian callback

Ba mốc:

| Mốc | Đơn vị/công cụ | Mục tiêu |
|---|---|---|
| **Sensor event time** | `SensorEvent.timestamp`, nanosecond monotonic. | Tính delta giữa mẫu, lấy đạo hàm/tích phân một cách có kiểm soát. |
| **Delivery time** | `SystemClock.elapsedRealtimeNanos()` hoặc mốc monotonic khi callback tới. | Đo trễ từ sample đến app, ước lượng hàng đợi/batching. |
| **Wall clock** | `System.currentTimeMillis()`. | Gắn nhãn ngày/giờ người dùng nhìn thấy khi lưu bản ghi. |

Không lấy `timestampNs / 1_000_000` rồi coi đó là Unix epoch milliseconds. Sensor timestamps **không phải** thời gian lịch.

Một mẫu dữ liệu để persist khi user chủ động lưu:

```kotlin
data class RecordedMotionPoint(
    val elapsedNsFromStart: Long,
    val x: Float,
    val y: Float,
    val z: Float,
    val accuracy: Int
)

fun toRecordedPoint(
    sample: MotionSample,
    sessionStartSensorNs: Long
): RecordedMotionPoint? {
    val delta = sample.timestampNs - sessionStartSensorNs
    if (delta < 0) return null

    return RecordedMotionPoint(
        elapsedNsFromStart = delta,
        x = sample.x,
        y = sample.y,
        z = sample.z,
        accuracy = sample.accuracy
    )
}
```

Lưu **delta monotonic** cho việc phân tích; lưu riêng thời gian bắt đầu ở wall clock nếu cần hiển thị lịch. Không trộn timestamps của hai phiên đo khác nhau khi process restart hoặc sensor được đăng ký lại mà không có cơ chế mốc rõ ràng.

## 30. Account A/B và phiên đo: không ghi sang chủ sở hữu khác

Ứng dụng ghi chú hỗ trợ nhiều tài khoản. Cảm biến là dữ liệu từ thiết bị, nhưng bản ghi lưu vào note thuộc **một tài khoản cụ thể**.

```kotlin
data class RecordingScope(
    val accountId: String,
    val sessionGeneration: Long,
    val noteId: String,
    val sessionId: String
)
```

Quy trình:

1. Người dùng A bắt đầu đo trong note A/N42. Tạo `RecordingScope(A, gen41, N42, sessionID)` bất biến.
2. Các mẫu được thu vào buffer giới hạn; nếu người dùng chuyển tài khoản, **cancel subscription và không ghi thêm cho phiên cũ**.
3. Khi chọn “Lưu”, một Room transaction kiểm account/generation vẫn hợp lệ và note thuộc A.
4. Khi A→B, không tự đổi owner của mẫu đã đo thành B chỉ vì biến `currentAccountId` đã đổi.
5. Nếu logout giữa khi đang lưu, transaction phải chặn commit ngoài quyền theo chính sách.
6. Worker đồng bộ bản ghi đã commit dùng owner scope của outbox và credential phù hợp, không lấy token B gửi dữ liệu A.

**Một sensor sample không tự có accountId.** Account là ngữ cảnh nghiệp vụ do user chọn, phải được gắn tại ranh giới ghi dữ liệu, không suy ra từ một singleton mutable sau suspend.

## 31. Lưu một phiên đo vào Room có giới hạn

Schema minh họa:

```kotlin
import androidx.room.Entity
import androidx.room.Index

@Entity(
    tableName = "motion_sessions",
    primaryKeys = ["accountId", "sessionId"],
    indices = [Index(value = ["accountId", "noteId"])]
)
data class MotionSessionEntity(
    val accountId: String,
    val sessionId: String,
    val noteId: String,
    val startedWallTimeMillis: Long,
    val sampleCount: Int
)

@Entity(
    tableName = "motion_points",
    primaryKeys = ["accountId", "sessionId", "sampleIndex"],
    indices = [Index(value = ["accountId", "sessionId"])]
)
data class MotionPointEntity(
    val accountId: String,
    val sessionId: String,
    val sampleIndex: Int,
    val elapsedNsFromStart: Long,
    val x: Float,
    val y: Float,
    val z: Float,
    val accuracy: Int
)
```

Để triển khai đầy đủ, nên thêm **foreign key ghép** (`accountId`, `sessionId`) từ points tới sessions và index tương ứng, nếu ứng dụng muốn cascade delete/đảm bảo integrity.

Không lưu tất cả mẫu vô hạn vào một `MutableList` trong ViewModel. Hãy chọn trước:

- Giới hạn độ dài phiên, ví dụ 30 giây (sản phẩm phải quyết định).
- Giới hạn số mẫu, ví dụ tối đa 1.500 điểm ở 50 Hz mục tiêu trong 30 giây.
- Chính sách overflow: ngừng thu và báo user, chọn mẫu có chủ đích, hoặc ghi streaming theo từng batch được người dùng chấp thuận.
- Chính sách xóa khi user hủy, logout hoặc xóa ghi chú.
- Quyền truy cập của tài khoản và cách mã hóa/backup dữ liệu nếu nhạy cảm.

Nếu buffer bị overflow, **báo rõ “mất mẫu”**; không tiếp tục quảng bá bản ghi là đầy đủ.

## 32. Sensor data và đồng bộ offline: tách collector khỏi sync Worker

Một flow offline-first:

```mermaid
sequenceDiagram
    participant U as User
    participant S as Sensor source
    participant R as Recording repository
    participant DB as Room
    participant W as WorkManager
    participant API as Backend
    U->>S: Start đo A/gen41
    S-->>R: Các MotionSample (đã copy)
    U->>R: Stop / lưu 20 s
    R->>DB: Transaction lưu session/points + outbox
    R-->>U: Đã lưu trên máy
    R->>W: Enqueue sync work (NETWORK)
    Note over W: Có thể chờ mạng, không đọc sensor
    W->>DB: Đọc command thuộc đúng account A
    W->>API: Gửi payload, commandId/idempotency
    API-->>W: ACK
    W->>DB: Transaction ACK theo account/sequence
```

Điểm phân biệt:

- **Sensor source** sống theo tương tác foreground.
- **Room** giữ snapshot đã được người dùng quyết định lưu.
- **WorkManager** chỉ gửi dữ liệu đã commit, không giữ listener chạy liên tục.
- **UI StateFlow** hiển thị “Đang đo”, “Chưa lưu”, “Đã lưu offline”, “Đồng bộ xong” theo nguồn trạng thái đúng; không coi upload enqueue là server ACK.

Đừng để một callback cảm biến bất ngờ làm network request riêng cho từng mẫu.

## 33. Permission và trạng thái mất quyền giữa phiên

Với các cảm biến yêu cầu runtime permission, một lần cấp quyền ở đầu phiên không bảo đảm ứng dụng còn quyền trong suốt mọi tình huống:

- User có thể thu hồi permission trong Settings.
- App có thể chạy trên API level có điều kiện permission thay đổi.
- Privacy toggles và chính sách sensor có thể làm data bị chặn/giới hạn.
- Process restart có thể khiến state UI cũ không còn phản ánh quyền hiện tại.

Vì vậy:

1. Kiểm permission **khi bắt đầu** (nếu sensor loại đó cần).
2. Xử lý `SecurityException` và khả năng `registerListener` trả `false`.
3. Nếu mất quyền, ngừng đo và hiện state giải thích, không ghi “mẫu 0” như thể số đo thật.
4. Không tự xin permission không liên quan chỉ vì app có sensor.
5. Không log raw health/motion data hoặc cá nhân hóa consent bằng một text ẩn.

Ví dụ gia tốc kế không yêu cầu runtime permission thông thường, nên UI sẽ chủ yếu xử lý **hardware unavailable/registration failure/lifecycle stop**. Khi thay sensor type, cần đánh giá lại quyền thực tế.

## 34. Test unit: rate gate có thể kiểm tra bằng timestamp giả

Bài tập đầu tiên cho phép kiểm giảm tần suất không phụ thuộc sensor phần cứng:

```kotlin
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class EventTimestampGateTest {

    @Test
    fun emitsFirstAndThenAtLeast200msApart() {
        val gate = EventTimestampGate(200_000_000L)

        assertTrue(gate.accept(1_000_000_000L))
        assertFalse(gate.accept(1_020_000_000L))
        assertFalse(gate.accept(1_199_999_999L))
        assertTrue(gate.accept(1_200_000_000L))
        assertFalse(gate.accept(1_220_000_000L))
    }

    @Test
    fun ignoresOldTimestamps() {
        val gate = EventTimestampGate(200_000_000L)

        assertTrue(gate.accept(300_000_000L))
        assertFalse(gate.accept(250_000_000L))
        assertTrue(gate.accept(500_000_000L))
    }

    @Test
    fun newRecordingCanResetGate() {
        val gate = EventTimestampGate(200_000_000L)

        assertTrue(gate.accept(5_000_000_000L))
        assertFalse(gate.accept(5_100_000_000L))

        gate.reset()

        assertTrue(gate.accept(6_000_000_000L))
    }
}
```

**Giới hạn test:** kết quả đúng chỉ chứng minh thuật toán giảm mẫu theo **event timestamp**, không đo pin, số lần UI recompose hoặc SensorManager có giao đúng tần suất trên thiết bị.

## 35. Test Flow: hủy collector phải dọn listener

Đối với `callbackFlow`, test cần chứng minh ít nhất hai chiều:

1. Khi collect bắt đầu, sensor listener được register đúng một lần.
2. Khi collect bị cancel do `repeatOnLifecycle` dừng, `awaitClose` gọi unregister đúng instance.

Android `SensorManager` là framework service; để unit test rõ ràng, có thể tạo abstraction:

```kotlin
interface SensorRegistration {
    fun register(onSample: (MotionSample) -> Unit): Boolean
    fun unregister()
}

class FakeSensorRegistration : SensorRegistration {
    var registerCount = 0
    var unregisterCount = 0
    private var callback: ((MotionSample) -> Unit)? = null

    override fun register(
        onSample: (MotionSample) -> Unit
    ): Boolean {
        registerCount++
        callback = onSample
        return true
    }

    override fun unregister() {
        unregisterCount++
        callback = null
    }

    fun emit(sample: MotionSample) {
        callback?.invoke(sample)
    }
}
```

Kịch bản test coroutine:

```text
GIVEN FakeSensorRegistration và nguồn Flow bọc interface
WHEN test collector start
THEN registerCount=1

WHEN fake.emit(S1), fake.emit(S2) rất nhanh
THEN policy conflation có thể giữ S2, không block callback

WHEN cancel collector
THEN unregisterCount=1

WHEN start collector mới
THEN registerCount=2 (nếu cần tiếp tục)
AND callback cũ không nhận mẫu nữa
```

Đây là test blueprint: cần xây adapter `callbackFlow` trên `SensorRegistration` và dùng `kotlinx.coroutines.test`/test dispatcher, không cần sensor phần cứng để kiểm logic cleanup.

## 36. Test lifecycle Activity và Compose

Tình huống instrumentation:

- Activity tạo ở `CREATED`, chưa có subscription.
- Chuyển sang `STARTED`, đăng ký listener.
- `RESUMED`, nhận sample và render UI ở mức giới hạn.
- Gọi `onStop` do user nhấn Home: subscription được hủy.
- Quay lại `STARTED`: có subscription mới, timestamp gate/reset theo session phù hợp.
- Thay đổi orientation: không còn listener trùng từ Activity cũ.
- Pop màn Compose khỏi back stack: subscription dừng dù ViewModel sống theo một scope khác.
- Đưa app vào multi-window/PiP theo nhu cầu UX: xác định lifecycle tương ứng với chính sách đo.
- Tắt quyền/cảm biến không hỗ trợ: màn hiển thị lỗi có ý nghĩa, không crash.

**Không chỉ test bằng cách gọi `onSensorChanged` trực tiếp**. Nó không chứng minh việc Android đăng ký/hủy callback, lifecycle, luồng thread hoặc chính sách background.

Một số test có thể chạy bằng fake sensor registration + test `LifecycleOwner`; phần còn lại cần emulator/device để xác minh sensor thật và hành vi OS.

## 37. Test thiết bị: độ đều, độ trễ và pin

Test trên thiết bị thật có camera/sensor/firmware/OEM khác nhau. Kịch bản đo khoảng 60 giây khi màn đang STARTED:

| Chỉ số | Thu thập bằng cách nào? | Kỳ vọng theo bài |
|---|---|---|
| Raw callback count | Đếm tại `onSensorChanged` trước mọi throttle. | Không cam kết đúng tần suất yêu cầu; báo số thực. |
| Delta sensor timestamps | `timestamp[n]-timestamp[n-1]`. | Phân phối hợp lý theo sensor và rate hạn chế. |
| UI state emissions | Đếm `MotionViewModel.acceptSample`. | Gần mức giới hạn do `sample(200)` nếu có input đều. |
| Latency | So mốc monotonic delivery và sample đúng semantics. | Được đo; có thể tăng khi batching. |
| Dropped/conflated count | Bộ đếm tại boundary pipeline. | Dự kiến có loại mẫu trong luồng UI. |
| Listener active sau STOP | Instrument fake/counter, Android profiler. | **0 listener do màn sở hữu** sau cleanup. |
| CPU/wakeups | Profiler/system traces thích hợp. | Không tăng bất thường khi màn đã dừng. |
| Pin | So sánh nhiều lần với baseline cùng điều kiện. | Có bằng chứng chứ không đo một lần rồi kết luận. |

Khi đo pin, **không** dùng một lần test 30 giây và suy ra phần trăm pin chính xác cho ngày dài. Độ sáng, nhiệt độ, radio, background apps và phiên bản firmware đều ảnh hưởng. Đánh giá **trước/sau thay đổi** dưới các điều kiện gần giống nhau và nói rõ sai số.

## 38. Ma trận test theo thiết bị và vòng đời

| ID | Điều kiện | Hành động | Bất biến |
|---|---|---|---|
| T01 | Thiết bị có accelerometer | Mở màn | Listener đăng ký, nhận sample. |
| T02 | Thiết bị không có accelerometer | Mở màn | UI báo không hỗ trợ, không crash. |
| T03 | Foreground | Mở màn 3 lần | Không tồn tại 3 listener song song. |
| T04 | `STARTED` → `STOPPED` | Nhấn Home | Unregister/Flow cancel. |
| T05 | `STOPPED` → `STARTED` | Quay lại | Register lại đúng một lần. |
| T06 | Compose recomposition | Đổi theme | Không register thêm listener. |
| T07 | Sensor 50 Hz yêu cầu | Đo raw timestamps | Không giả định đúng tuyệt đối 50 Hz. |
| T08 | UI cần 5 Hz | Thu sample nhanh | UI emissions giảm, không block callback. |
| T09 | Batching latency dương | Giao event thành burst | Phân biệt sample time và delivery time. |
| T10 | FIFO không hỗ trợ | Yêu cầu batching | Fallback không crash/không hứa batch. |
| T11 | Accuracy thay đổi | Gửi metadata test | UI/state xử lý degraded, không khẳng định calibration. |
| T12 | Background Android 9+ | Chuyển app ra nền | Không dựa vào continuous sensor callbacks. |
| T13 | Android 12+, target 31+ | Yêu cầu rate cao | Quan sát rate limit/permission theo policy. |
| T14 | User tắt quyền khi sensor cần quyền | Resume | Báo lỗi, không lưu dữ liệu giả. |
| T15 | Recording 20 giây | Stop và lưu | Room points có timestamp/owner, giới hạn rõ. |
| T16 | Buffer overflow | Vượt giới hạn mẫu | Báo mất mẫu/ngừng theo policy, không OOM. |
| T17 | A đo rồi chuyển B | Commit/late sample | Không ghi mẫu A thành bản đo của B. |
| T18 | A→B→A | Callback phiên A cũ | Không nhận state cũ khi generation đổi. |
| T19 | Process kill | Mở lại app | Không giữ listener cũ; Room vẫn có bản ghi đã commit. |
| T20 | Offline | Save recording | Lưu Room, sync WorkManager đợi mạng. |
| T21 | Sync HTTP timeout | Worker retry | Không đánh dấu ACK giả và không đọc sensor mới. |
| T22 | Gyroscope/Light on-change | Thay sensor type | Đúng đơn vị/mode, không áp tần suất fixed vô lý. |
| T23 | Sensor values array reused | Phát mẫu liên tiếp | Snapshot lưu trước không bị thay ngầm. |
| T24 | Đổi sampling config | 20 → 50 Hz | Cleanup listener trước, đo cadence mới. |
| T25 | Bật tắt screen nhiều lần | Thử nhiều lượt | CPU/battery không tiếp tục tăng do listener rò. |
| T26 | Force-stop | Chưa chủ động mở lại | Không giả định Worker/sensor được đánh thức tự động. |

**Ma trận phân biệt kiểm thử framework, pipeline, cơ sở dữ liệu và thiết bị thật.** Có thể test nhiều case bằng fake trong CI, nhưng sensor clock và hiệu năng năng lượng cần test thiết bị thực.

## 39. Những lỗi thường gặp

| Hiện tượng | Nguyên nhân | Cách sửa |
|---|---|---|
| App hao pin khi màn đã đóng | Không unregister listener. | Hủy theo STOPPED/PAUSED, đo active subscriptions. |
| Cùng mẫu làm UI giật | Recompose/format/ghi DB trong mỗi callback 100 Hz. | Hạ sampling hợp lý, throttle UI riêng. |
| Callback hơn 50 Hz dù yêu cầu 50 | Sampling period chỉ là hint. | Đo rate thực và consumer gate. |
| 20 mẫu cùng tới một lúc | Sensor batching/FIFO. | Dùng event timestamps; Flow sample theo delivery cho UI. |
| Nhầm latency 500.000 µs thành 500 s | Sai đơn vị. | 500.000 µs = 0,5 s; test chuyển đổi. |
| Tính delta bằng Unix time | Nhầm clock/timebase. | Dùng SensorEvent.timestamp monotonic. |
| Không có dữ liệu trên emulator | Sensor không tồn tại/không được mô phỏng. | Kiểm getDefaultSensor null, test device thật. |
| Crash khi sensor null | Dùng `getDefaultSensor(...)!!`. | Fallback UI và tùy chọn feature required=false. |
| Mẫu trong list tự đổi | Giữ event.values/reference. | Copy immutable snapshot. |
| Rate gate 5 Hz vẫn recompose dồn vào một batch | Gate theo sensor timestamp, không theo delivery. | Dùng Flow sample/delivery gate khi render. |
| Conflate làm mất dữ liệu đo thực nghiệm | Dùng UI pipeline cho recording. | Tách collector và policy lưu/overflow. |
| `FASTEST` nhưng không nhanh hơn 200 Hz | Rate limiting Android 12+/target. | Xem permission, cap, phần cứng và nhu cầu hợp lệ. |
| Worker đọc sensor trong background không có callback | Hiểu sai WorkManager và hạn chế sensor nền. | Ghi ở foreground, Worker sync dữ liệu đã lưu. |
| App mất tốc độ sau đổi chế độ | Đăng ký listener chồng hoặc không reset gate. | Cancel/re-register có owner và test. |
| Số gia tốc bằng 9,8 khi nằm yên | Raw accelerometer có trọng lực. | Giải thích semantics, không coi là “đang chạy”. |
| Đổi orientation làm trục X/Y hiển thị sai ý nghĩa | Không chuyển hệ tọa độ. | Thống nhất coordinate frame/transform. |
| Rớt quyền thì hiển thị 0 m/s² | Lẫn “không đo được” với giá trị 0. | State Error/Unavailable, không fake mẫu. |
| A logout nhưng mẫu bị lưu vào note B | Lấy currentAccount sau suspend. | RecordingScope bất biến, transaction gate/owner. |
| Process chết thì mất đoạn đo chưa lưu | Chỉ giữ buffer RAM. | Giới hạn phiên, có chính sách persist batch/UX. |
| Logging hết raw motion | Debug quá chi tiết, dữ liệu riêng tư. | Metric tổng hợp/redaction, quyền truy cập telemetry. |
| Pin đo một lần và kết luận cải thiện | Không có baseline/kiểm soát điều kiện. | So nhiều lượt cùng điều kiện, báo sai số. |

## 40. Bài tập thực hành

### Bài 1 — Ba tần suất khác nhau

Sensor yêu cầu `samplingPeriodUs=20_000`; UI dùng `sample(200L)`. Hãy tính **tốc độ mục tiêu** ở hai tầng, nêu vì sao số callback/giây thực có thể khác cả hai con số.

### Bài 2 — Vòng đời

Màn đo chuyển động chỉ dùng khi người dùng nhìn thấy. Bạn chọn `onStart/onStop` hay `onCreate/onDestroy`? Điều gì xảy ra nếu Activity stop mà listener vẫn tiếp tục nhận mẫu?

### Bài 3 — Cảm biến không tồn tại

Một emulator trả `getDefaultSensor(TYPE_ACCELEROMETER)==null`. Hãy viết UI state và chính sách bật/tắt nút bắt đầu đo; có nên crash để “buộc có hardware” không?

### Bài 4 — Conflate khác sample

Giải thích sự khác biệt giữa `buffer(Channel.CONFLATED)` và `Flow.sample(200)`. Nếu mục tiêu là UI 5 Hz, khi collector rất nhanh, cách nào trực tiếp hơn?

### Bài 5 — Sensor timestamp

Có ba mẫu với timestamp ns: `1_000_000_000`, `1_020_000_000`, `1_040_000_000`. Tính delta milliseconds và nhịp Hz lý thuyết. Có thể đổi trực tiếp timestamp đầu thành ngày tháng Unix không?

### Bài 6 — Batched delivery

Đăng ký 50 Hz với `maxReportLatencyUs=500_000`; một đợt 20 mẫu được giao gần như cùng lúc. Hãy phân biệt sensor event timestamp và lúc callback tới; nếu UI throttle bằng event timestamp thì điều gì có thể xảy ra?

### Bài 7 — Tài khoản

A/gen41 bắt đầu đo trong note N42, rồi chuyển sang B/gen42; một callback cũ đến muộn. Có được gắn mẫu này vào B/N42 chỉ vì noteId giống nhau không? Hãy thiết kế guard.

### Bài 8 — One-shot trigger

Sản phẩm muốn dùng `TYPE_SIGNIFICANT_MOTION`. Có thể dùng y hệt `registerListener(SensorEventListener)` của gia tốc kế không? API nào phù hợp?

### Bài 9 — Giá trị gia tốc

Thiết bị nằm yên, `|a|≈9,8 m/s²`. Có thể kết luận máy đang dịch chuyển không? Vì sao `TYPE_LINEAR_ACCELERATION` khác raw accelerometer?

### Bài 10 — Dung lượng

Ở 50 Hz mục tiêu trong 120 giây, có bao nhiêu mẫu lý thuyết? Nếu tính 24 bytes/trường logic mỗi mẫu, tổng bytes trước overhead là bao nhiêu? Những overhead nào còn thiếu?

### Bài 11 — Background và WorkManager

Một nhóm muốn đặt PeriodicWorkRequest mỗi 15 phút để bật accelerometer 60 giây dù app không mở. Có đáng tin trên Android 9+ không? Thiết kế lại phù hợp use case.

### Bài 12 — Unit test cleanup

Hãy dùng fake registration để xác minh hai lần STARTED/STOPPED tạo hai lần register và hai lần unregister, không callback rò sau STOPPED.

### Bài 13 — Android 12 giới hạn 200 Hz

Ứng dụng target API 31+ muốn đo gyroscope 500 Hz. Có điều kiện nào liên quan quyền/toggle/hardware, và tại sao 500 Hz vẫn không được bảo đảm?

### Bài 14 — Khi app mất mạng

Người dùng ghi đoạn sensor 20 giây, bấm Lưu khi offline. Trình tự Room/WorkManager nào cho phép dữ liệu không mất và không coi enqueue là ACK?

### Bài 15 — Đánh giá dữ liệu mẫu

Một app dùng UI `sample(200ms)` để lưu “bản ghi đủ 50 Hz”; điều gì sai về mặt dữ liệu? Hãy nêu cách tách hai nhánh và chính sách overflow.

### Bài 16 — Mất quyền/độ chính xác

Nếu app chuyển sang đọc cảm biến sức khỏe cần permission, user thu hồi quyền giữa phiên. UI và recording pipeline nên phản ứng thế nào? Có nên lưu mẫu 0 cho đoạn thiếu?

### Bài 17 — Kiểm thử thiết bị

Lập kế hoạch đo CPU/battery/timestamp trong 60 giây theo ba chế độ: 20 Hz, 50 Hz và FASTEST; nêu ít nhất sáu metric và phương pháp so sánh đáng tin.

## 41. Lời giải gợi ý và tự đối chiếu

**Bài 1.** `20_000 µs = 0,02s` ⇒ **50 Hz yêu cầu**. `200 ms = 0,2s` ⇒ khoảng **5 emissions/s** vào UI khi stream có dữ liệu đều. Sensor rate là hint, sample operator có scheduling, batching và lifecycle nên không cam kết đúng hai con số trên mọi thiết bị.

**Bài 2.** Chọn `onStart/onStop` nếu cần khi Activity visible. Không unregister có thể để cảm biến tiêu thụ pin, tiếp tục callback vào UI cũ và giữ Activity reference lâu hơn cần thiết.

**Bài 3.** State `Unavailable`, nút bắt đầu đo bị disabled và thông báo thiết bị không hỗ trợ. Không crash. Có thể giữ app ghi chú dùng bình thường với optional feature.

**Bài 4.** `CONFLATED` giữ mới nhất khi downstream chậm; collector nhanh có thể nhận gần hết mẫu. `sample(200)` chủ động lấy giá trị mới nhất theo nhịp khoảng 200 ms, phù hợp mục tiêu UI 5 Hz. Cả hai không tự hủy sensor khi màn ngừng.

**Bài 5.** Delta bằng 20.000.000 ns = **20 ms**, tương ứng **50 Hz** giữa hai mẫu. Timestamp sensor không phải Unix epoch.

**Bài 6.** Event timestamps phản ánh lúc đo; callback tới cùng một burst. Rate gate theo event time có thể vẫn đưa nhiều mẫu được chọn vào UI rất nhanh; để hạn chế tốc độ render theo thời gian thực, cần delivery-time gate hoặc Flow sample.

**Bài 7.** Không. Mẫu thuộc `RecordingScope(A,gen41,N42)`, phải ngừng/không commit sau khi session gate đổi sang B. Transaction kiểm owner và generation; không đổi nhãn A thành B.

**Bài 8.** Không; one-shot trigger phù hợp với `requestTriggerSensor(TriggerEventListener, sensor)` và semantics tự reset/đăng ký lại theo contract.

**Bài 9.** Không. Raw accelerometer có ảnh hưởng trọng lực; máy đứng yên vẫn có magnitude gần 9,8 m/s². Linear acceleration cung cấp ước lượng loại trọng lực và có noise/availability riêng.

**Bài 10.** 50 × 120 = **6.000 mẫu**. 6.000 × 24 = **144.000 B** (khoảng 140,6 KiB) chưa tính object, SQLite rows/index, serialization và metadata.

**Bài 11.** Không đáng tin cho continuous sensing khi background vì Android 9+ hạn chế sensor access, WorkManager không bảo đảm thời điểm và không thay foreground service. Ghi đo khi user chủ động foreground; sync đã lưu bằng Worker. Nếu use case background thiết yếu, thiết kế FGS/quyền/UX đúng platform hiện hành.

**Bài 12.** Mỗi STARTED collector register 1, mỗi STOPPED cancel và awaitClose unregister 1; sau 2 vòng count 2/2. Sau STOPPED, fake.emit không được chạm state UI.

**Bài 13.** Có thể cần khai `HIGH_SAMPLING_RATE_SENSORS` theo policy target 31+, nhưng microphone toggle, phần cứng, minDelay, nền và các giới hạn OS khác vẫn có thể ngăn rate này. Permission không bảo đảm 500 Hz.

**Bài 14.** Chốt buffer theo giới hạn và owner, transaction Room ghi recording+outbox, báo “Đã lưu trên máy”, enqueue WorkManager có network constraint; Worker gửi idempotent rồi mới ACK Room khi server xác nhận.

**Bài 15.** UI sample(200ms) chỉ giữ tối đa khoảng 5 mẫu/s từ 50 Hz đầu vào, nên không có bản ghi đủ 50 Hz. Tách pipeline ghi với backpressure/buffer và policy overflow, lưu timestamp thật, gắn nhãn tần suất đo được thực tế.

**Bài 16.** Dừng thu, state `PermissionRequired/Unavailable`, ghi metadata khoảng thiếu nếu policy cho phép; không lưu 0 như phép đo thật. Yêu cầu lại quyền khi hợp lý và người dùng đồng ý.

**Bài 17.** Đo raw count, median/p95 delta timestamp, UI emissions, callback latency, dropped/conflated count, CPU, wakeups, pin và nhiệt. Chạy nhiều lượt cùng độ sáng/thiết bị/tác vụ nền; so baseline và thông báo sai số/biến thiên.

## 42. Checklist triển khai

- [ ] Xác định sensor type và reporting mode; không dùng continuous listener cho one-shot.
- [ ] Kiểm `getDefaultSensor` nullable và cấu hình Play `uses-feature` có chủ đích.
- [ ] Chỉ xin permission thực sự cần cho sensor được dùng; đánh giá privacy.
- [ ] UI phân biệt NoSensor/PermissionRequired/Error/Ready/Recording.
- [ ] `SensorManager.registerListener` kiểm Boolean và xử lý `SecurityException` khi phù hợp.
- [ ] `unregisterListener` luôn khớp instance đã register.
- [ ] Có owner rõ cho subscription: Activity hoặc Compose/lifecycle Flow, không double-register.
- [ ] Khi STOPPED/PAUSED theo policy, listener được tháo và không còn callback leak.
- [ ] Compose không đăng ký trong body; dùng `LaunchedEffect + repeatOnLifecycle` hoặc lifecycle effect phù hợp.
- [ ] `callbackFlow` dùng `awaitClose` để cleanup khi cancel và copy event data.
- [ ] Không giữ `SensorEvent` hay `event.values` mutable từ callback.
- [ ] Không làm Room transaction, HTTP hay UI formatting nặng trên mỗi sensor callback.
- [ ] Đã chọn samplingPeriodUs bằng µs, không nhầm milliseconds/nanoseconds.
- [ ] Đã phân biệt sample clock, delivery clock và wall clock.
- [ ] Mục tiêu UI 2–10 Hz dùng rate limiter riêng, không coi sensor rate là UI rate.
- [ ] Đã xác định chính sách mất mẫu của luồng conflate/sample và ghi dữ liệu.
- [ ] Khi dùng batching, kiểm FIFO, wake-up semantics, flush/latency và burst behavior.
- [ ] Không hứa `maxReportLatencyUs` giao đúng thời điểm tuyệt đối.
- [ ] Đã kiểm rate limits Android 12+/target 31+ cho sensor chịu chính sách.
- [ ] Không thêm `HIGH_SAMPLING_RATE_SENSORS` nếu không có nhu cầu hợp lệ.
- [ ] Không dựa vào sensor callbacks nền trên Android 9+ để xây tính năng bền vững.
- [ ] WorkManager chỉ dùng xử lý/upload dữ liệu đã lưu, không liên tục đăng ký sensor.
- [ ] Đã xác định cơ chế tự dừng ghi đo, giới hạn thời lượng/buffer và overflow.
- [ ] Bản ghi chứa timestamp theo thời điểm đo, owner account/generation/note đúng.
- [ ] Room transaction kiểm gate trước commit; WorkManager ACK đúng owner.
- [ ] Privacy policy rõ việc ghi/lưu/chia sẻ dữ liệu chuyển động.
- [ ] Unit test rate gate, fake subscription cleanup, dữ liệu A/B không lẫn.
- [ ] Instrumentation test lifecycle/recomposition/process kill/permission.
- [ ] Đo cadence/battery/CPU trên thiết bị thật, không chỉ emulator.
- [ ] Khi nâng targetSdk/Android version, kiểm lại sensor permissions, throttling và background rules.

## 43. Tài liệu Android chính thức để đối chiếu

Các API và hạn chế nền tảng có thể phát triển theo `targetSdk` và phiên bản hệ điều hành. Khi triển khai production, tham khảo:

1. [Sensors overview](https://developer.android.com/develop/sensors-and-location/sensors/sensors_overview) — vòng đời, tần suất, giới hạn Android 12, quyền riêng tư và background restrictions.
2. [Motion sensors](https://developer.android.com/develop/sensors-and-location/sensors/sensors_motion) — trục, đơn vị, đặc điểm accelerometer/gyroscope, gravity.
3. [SensorManager API](https://developer.android.com/reference/android/hardware/SensorManager) — `registerListener`, `unregisterListener`, `flush`, batching.
4. [Sensor API](https://developer.android.com/reference/android/hardware/Sensor) — reporting mode, `minDelay`, FIFO, wake-up.
5. [SensorEvent API](https://developer.android.com/reference/android/hardware/SensorEvent) — timestamp, values, accuracy.
6. [Lifecycle-aware coroutines](https://developer.android.com/topic/libraries/architecture/coroutines) — `repeatOnLifecycle` và cancel/restart collector.
7. [WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager) — sync/upload bền vững với constraints.
8. [Android 9 behavior changes](https://developer.android.com/about/versions/pie/android-9.0-changes-all) — hạn chế sensor khi ứng dụng ở background.

Các đoạn code trong bài là những **ví dụ định hướng**; project phải bổ sung dependency, DAO/DI, chính sách phiên, permission cụ thể và test thiết bị. Không coi snippets một phần là một ứng dụng hoàn chỉnh copy-paste.

## 44. Tổng kết

**Đọc cảm biến theo vòng đời và giới hạn tần suất nhận dữ liệu** là phối hợp **quyền truy cập, timing, năng lượng và tính nhất quán dữ liệu**. `SensorManager.registerListener` chỉ yêu cầu một sampling period, không cam kết tốc độ chính xác; `maxReportLatencyUs` là cơ chế batching có điều kiện; `Flow.sample`/rate gate giúp giảm cập nhật UI nhưng không thay thế việc giảm sampling và **unregister** khi màn dừng.

Trong ứng dụng Android bằng Kotlin/Jetpack Compose, hãy giữ **sensor subscription theo STARTED/RESUMED**, copy sample có timestamp monotonic, hiển thị bằng ViewModel/StateFlow ở mức vừa đủ và chỉ lưu **đoạn ghi hữu hạn được người dùng chủ động chọn** vào Room. WorkManager đồng bộ bản ghi sau commit khi có mạng, chứ không phải giải pháp đo sensor nền liên tục. Kiểm thử sensor thiếu, lifecycle dừng/khởi động lại, Android 9+/12+ rate/background rules, batching, A→B→A và process death trên thiết bị thật giúp đạt mục tiêu: **dữ liệu có ý nghĩa, UI mượt, pin hợp lý và không rò mẫu ra sai tài khoản**.

