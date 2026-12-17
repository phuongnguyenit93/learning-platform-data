# Đọc cảm biến chuyển động và lựa chọn tần suất lấy mẫu

Một ứng dụng kiểm tra thiết bị có thể muốn phát hiện điện thoại bị lắc, xác định hướng nghiêng của máy hoặc ghi lại rung động trong một khoảng ngắn. Cả Android và iOS đều cung cấp dữ liệu từ gia tốc kế, con quay hồi chuyển và một số cảm biến được hệ điều hành tổng hợp. Tuy nhiên, **gọi API nhận được ba số x/y/z không đồng nghĩa đã đo được chuyển động một cách đáng tin**: còn phải biết đó là gia tốc có chứa trọng lực hay không, đơn vị nào, hệ trục gắn với gì, timestamp thuộc đồng hồ nào và tần suất thực nhận có khớp tần suất đặt không.

Cảm biến còn tác động tới **pin, CPU, khả năng chạy nền, riêng tư và tính nhất quán dữ liệu**. Một màn hình chỉ hiện mức nghiêng có thể cập nhật mỗi 100–200 ms; một thuật toán phân tích dao động 12 Hz có thể cần lấy mẫu nhanh hơn nhiều. Nếu lấy mẫu quá chậm, dao động nhanh bị *aliasing*; nếu thu nhanh nhất rồi cập nhật UI và ghi database với từng mẫu, ứng dụng có thể nóng máy, tiêu pin và quá tải hàng đợi.

Bài học **“Đọc cảm biến chuyển động và lựa chọn tần suất lấy mẫu”** thuộc chương **Thiết bị và cảm biến**, trong dịch vụ **MOBILE_APPLICATION_DEVELOPMENT**: thiết kế, kiểm thử và phát hành ứng dụng Android/iOS bằng SDK gốc, quản lý vòng đời, quyền, lưu trữ ngoại tuyến và tác vụ nền, đồng thời đánh giá giải pháp đa nền tảng. Bài dùng **Kotlin + SensorManager** và **Swift + Core Motion**, cùng một tình huống giả lập **FieldNotes** đo rung thiết bị. Ví dụ số liệu chỉ phục vụ học tập, **không phải thiết bị đo đã hiệu chuẩn hoặc công cụ chẩn đoán an toàn công nghiệp/y tế**.

> **Nguyên tắc thiết kế:** Xác định đại lượng và **tần số tín hiệu cần quan sát** trước; sau đó chọn loại sensor, sampling rate, thời gian thu, latency và cách xử lý. Dùng **timestamp của mẫu** để đánh giá kết quả thực tế, không coi giá trị yêu cầu từ API là bảo đảm.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **accelerometer**, **gyroscope**, **gravity**, **linear acceleration**, **rotation vector** và **device motion** đã được sensor fusion.
2. Chuyển đổi đúng đơn vị **m/s²**, **g**, **rad/s** và góc; hiểu hệ trục gắn với thiết bị và phép đổi sang hệ quy chiếu khác.
3. Đọc mẫu chuyển động qua **Android SensorManager** và **iOS CMMotionManager**, xử lý trường hợp không có cảm biến.
4. Phân biệt **sensor sampling rate**, **event delivery rate**, **UI refresh rate**, **batching latency**, **thời gian quan sát** và **độ phân giải tần số**.
5. Tính chu kỳ lấy mẫu từ Hz, hiểu giới hạn Nyquist/aliasing và lý do cần margin cùng lọc chống alias.
6. Chọn tần suất theo yêu cầu chuyển động, độ nhạy mong muốn, pin, background và giới hạn OS/hardware.
7. Đo **effective sample rate**, khoảng cách giữa mẫu, jitter, gap, số mẫu mất và độ trễ callback bằng timestamp thực.
8. Thu nhận trên hàng đợi phù hợp, dùng **buffer có giới hạn**, lọc tín hiệu và cập nhật UI với tần suất thấp hơn.
9. Đảm bảo **start/stop** khớp Activity/scene lifecycle, xử lý callback đến muộn, nhiều màn hình và background constraints.
10. Thiết kế kiểm thử giả lập, đo bằng máy thật, thử khi thiết bị thiếu sensor, và ghi dữ liệu cảm biến có metadata/consent phù hợp.

## 2. Cảm biến “thô”, cảm biến tổng hợp và kết quả suy luận

Không nên coi mọi sensor là nguồn dữ liệu tương đương:

~~~mermaid
flowchart TD
    HW["Accelerometer / Gyroscope / Magnetometer hardware"] --> RAW["Raw sensor readings"]
    RAW --> FUSE["OS sensor fusion / calibration / filtering"]
    FUSE --> DERIVED["Gravity / Linear acceleration / Attitude / Rotation vector"]
    RAW --> PROCESS["App signal processing"]
    DERIVED --> PROCESS
    PROCESS --> FEATURE["RMS / Peak / Tilt / Shake event"]
    FEATURE --> UI["UI hiển thị / workflow"]
    FEATURE --> STORE["Local report / optional sync"]
~~~

- **Gia tốc kế** cung cấp số đo gia tốc biểu kiến trên ba trục, thường **bao gồm thành phần trọng lực** trong giá trị mà app nhận. Khi máy đứng yên, độ lớn vector thường gần `9,81 m/s²` (Android) hoặc `1 g` (iOS raw accelerometer), tùy hệ trục/tư thế và hiệu chuẩn.
- **Con quay hồi chuyển** đo vận tốc góc quanh các trục. Nó hữu ích để nhận biết xoay nhanh nhưng nếu chỉ tích phân vận tốc góc sẽ tích lũy **drift**.
- **Magnetometer** phản ánh từ trường; khi kết hợp với các sensor khác có thể giúp định hướng, nhưng bị ảnh hưởng bởi kim loại, nam châm và môi trường.
- **Gravity/linear acceleration/rotation vector** trên Android hay **CMDeviceMotion** trên iOS là dữ liệu đã xử lý/hợp nhất theo thuật toán của nền tảng; nó không phải “cảm biến phần cứng mới chắc chắn có riêng trong máy”.
- **Bước chân, hoạt động đi/chạy, phát hiện rung/lắc** có thể là kết quả của thuật toán OS hoặc app, không thể suy ra chính xác chỉ từ một mẫu acceleration.

### 2.1. Khi nào nên đọc raw, khi nào nên chọn fused?

| Nhu cầu | Ưu tiên dữ liệu | Lý do |
| --- | --- | --- |
| Biết máy đang nghiêng theo hướng nào | Gravity/rotation vector hoặc device motion attitude | Có hệ quy chiếu và lọc tốt hơn tự suy từ một mẫu raw |
| Vẽ biểu đồ gia tốc tức thời | Accelerometer raw | Cần hiểu cả thành phần trọng lực |
| Phân tích lực lắc do người dùng | Linear acceleration / `userAcceleration` | Đã giảm ảnh hưởng trọng lực, vẫn có noise/bias |
| Phát hiện thao tác xoay nhanh | Gyroscope / `rotationRate` | Đo tốc độ xoay theo rad/s |
| Theo dõi hướng 3D tương đối | Rotation vector/device motion fusion | Giảm drift hơn việc tích phân gyro đơn lẻ |
| Đếm bước trong app sức khỏe | OS step counter/pedometer nếu phù hợp | Không nên tái tạo thuật toán đơn giản rồi coi là chính xác |
| Phân tích dao động ở dải tần đã xác định | Accelerometer raw hoặc linear acceleration được kiểm chứng | Cần kiểm bandwidth/filtering thực tế |
| Cần yaw so với hướng Bắc | Attitude reference frame có magnetic heading khi hardware/conditions cho phép | Yaw từ frame arbitrary **không phải** hướng Bắc |

**Quan trọng:** linear acceleration là ước lượng, không nhất thiết loại trọng lực hoàn hảo khi máy xoay mạnh. Tín hiệu đã fusion có thể bị smoothing/latency hoặc thay đổi theo loại thiết bị. Phải kiểm tra algorithm requirements trước khi quyết định dùng nó thay raw.

## 3. Ma trận đại lượng, API và đơn vị

| Đại lượng | Android sensor | iOS Core Motion | Đơn vị thường dùng | Chú ý |
| --- | --- | --- | --- | --- |
| Gia tốc gồm trọng lực | `TYPE_ACCELEROMETER` | `CMAccelerometerData.acceleration` | Android **m/s²**; iOS **g** | Khi máy đứng yên vẫn có thành phần trọng lực |
| Gia tốc chuyển động đã bỏ trọng lực (ước lượng) | `TYPE_LINEAR_ACCELERATION` | `CMDeviceMotion.userAcceleration` | Android **m/s²**; iOS **g** | Fusion/filters có thể làm trễ |
| Vector trọng lực | `TYPE_GRAVITY` | `CMDeviceMotion.gravity` | Android **m/s²**; iOS **g** | Ước lượng hướng trọng lực trong hệ trục máy |
| Vận tốc góc | `TYPE_GYROSCOPE` | `CMGyroData.rotationRate` hoặc `CMDeviceMotion.rotationRate` | **rad/s** | Drift/bias, không phải góc tuyệt đối |
| Hướng/attitude | `TYPE_ROTATION_VECTOR`/`TYPE_GAME_ROTATION_VECTOR` | `CMDeviceMotion.attitude` | Quaternion/matrix/angle | Reference frame khác nhau |
| Từ trường | `TYPE_MAGNETIC_FIELD` | `CMMagnetometerData.magneticField` | **µT** | Nhiễu môi trường |
| Đếm bước từ OS | `TYPE_STEP_COUNTER`/`STEP_DETECTOR` (nếu có) | `CMPedometer` | Steps/event | Có quyền/chính sách motion/fitness riêng |
| Phân loại hoạt động | Activity Recognition API | `CMMotionActivityManager` | Category/confidence | Không phải 1:1 raw sensor, privacy riêng |

Không chuyển mọi `CMDeviceMotion` value sang m/s²: chỉ **acceleration** cần nhân `9,80665` khi chọn đơn vị SI; `rotationRate` vốn đã là rad/s. Không nhân đôi gravity hoặc tự cộng gravity vào `TYPE_LINEAR_ACCELERATION` nếu thuật toán cần pure user acceleration.

### 3.1. Chuyển đổi chuẩn giữa g và m/s²

Chọn standard gravity:

\[
g_0 = 9{,}80665\ \mathrm{m/s^2}, \qquad
a_{\mathrm{SI}} = a_{\mathrm{g}}\times g_0.
\]

Ví dụ iOS trả `userAcceleration.x = 0,20 g`. Khi quy đổi:

\[
0{,}20\times 9{,}80665 = 1{,}96133\ \mathrm{m/s^2}.
\]

Đây là **đổi đơn vị**, không phải hiệu chuẩn chất lượng sensor hoặc tính được lực tác dụng lên người. Nếu cần lực Newton thì còn cần khối lượng và mô hình vật lý phù hợp (`F = ma` trong điều kiện áp dụng).

### 3.2. Độ lớn vector độc lập với phép đổi trục thuần xoay

Với ba thành phần acceleration:

\[
|\boldsymbol{a}| = \sqrt{a_x^2+a_y^2+a_z^2}.
\]

Nếu chỉ đổi giữa hai hệ trục trực chuẩn bằng một phép quay chính xác, độ lớn giữ nguyên. Đây là feature đơn giản để phát hiện lắc mà không phụ thuộc hướng cầm máy quá nhiều. Nhưng **độ lớn làm mất thông tin hướng**; một rung dọc trục khác với quay máy dù có thể cho độ lớn tương tự.

## 4. Hệ trục thiết bị không phải hệ trục giao diện

Trên Android, hệ trục sensor thường được định nghĩa **gắn với thân máy theo natural orientation**, không xoay theo UI khi người dùng chuyển portrait/landscape. Thường dùng hình dung thiết bị portrait với màn hình hướng người dùng:

~~~text
         +Y (toward top edge)
          ^
          |
          |
 -X <-----+-----> +X (toward right edge)
          |
          v
         -Y

 +Z: hướng ra ngoài mặt màn hình
 -Z: hướng về mặt lưng thiết bị
~~~

Đây là mô hình trục gắn với thiết bị thường dùng trong Android sensor API; iOS cũng có hệ trục thiết bị, nhưng **không lấy trục của Android rồi giả định mọi framework Apple cùng hướng/dấu/quy chiếu**. Khi cần so sánh dữ liệu hai OS:

1. Ghi rõ sensor/API cụ thể và source frame.
2. Đo tư thế chuẩn có thể lặp lại (máy nằm phẳng, nghiêng 90°, xoay quanh trục).
3. Quy đổi thành một **canonical frame** bằng matrix/quaternion theo API thay vì đổi dấu cảm tính.
4. Test orientation, landscape, camera mounted differently, iPad orientation.
5. Lưu frame/reference-frame ID cùng dữ liệu để có thể đọc lại.

### 4.1. Device frame, screen frame và world frame

| Frame | Gắn với | Dùng cho |
| --- | --- | --- |
| **Device** | Phần cứng/thiết bị | Raw accelerometer/gyro |
| **Screen/UI** | Giao diện đang xoay | Hiển thị mũi tên điều khiển, game UI |
| **World/gravity** | Thế giới/hướng trọng lực | Nghiêng tương đối, phân tích chuyển động trong không gian |
| **Magnetic/true north** | Hệ quy chiếu từ/Bắc với điều kiện hiệu chuẩn | La bàn/heading nếu cần |
| **Body/mount** | Thiết bị gắn vào vật/giá đỡ | Phân tích rung trên một trục vật lý |

Với màn hình landscape, x/y của sensor **không tự biến thành x/y của UI**. Nếu app hiển thị nghiêng theo hướng người dùng cầm, cần biến đổi vector qua matrix phù hợp với rotation của màn hình.

### 4.2. Tránh nhầm hướng quay và trật tự Euler

Tích phân `gyro.z` để suy yaw có thể tích lũy bias và không xác định heading tuyệt đối. Góc Euler còn phụ thuộc thứ tự quay và có thể gặp gimbal lock; dùng quaternion/rotation matrix khi xử lý orientation 3D. Với một màn hình biểu diễn nghiêng đơn giản có thể dùng pitch/roll từ fused attitude nhưng cần định nghĩa frame và dấu.

## 5. Timestamp: thời điểm mẫu được đo khác lúc callback chạy

Một sensor event có ít nhất hai thời điểm:

- **Sample timestamp**: OS gán gần thời điểm đo, thường dùng đồng hồ monotonic.
- **Callback/arrival time**: thời điểm app nhận trên thread/queue; có thể trễ vì scheduling và batching.

~~~mermaid
sequenceDiagram
    participant S as Sensor hardware / fusion
    participant Q as OS FIFO / callback queue
    participant App as Signal processor
    participant UI as UI render
    S->>Q: Sample 1 at t=20 ms
    S->>Q: Sample 2 at t=40 ms
    S->>Q: Sample 3 at t=60 ms
    Note over Q: OS may batch/delay delivery
    Q-->>App: Samples 1, 2, 3 arrive near t=100 ms
    App->>App: Compute dt from sample timestamps
    App-->>UI: Throttled result
~~~

Nếu lấy `Date.now()`/`System.currentTimeMillis()` tại callback làm timestamp cho ba samples cùng được giao, bạn có thể đo sai tốc độ, tạo ra `dt≈0` và làm thuật toán rung/lắc trở nên bất ổn.

### 5.1. Trên Android

`SensorEvent.timestamp` tính bằng **nanosecond trong time base monotonic** tương thích `SystemClock.elapsedRealtimeNanos()`. Nó không phải Unix epoch time. Khi ước lượng sampling rate, dùng **hiệu** các timestamps:

\[
\Delta t_i = \frac{t_i-t_{i-1}}{10^9}\ \mathrm{s}.
\]

Không gắn trực tiếp số nanosecond này vào một API trường `createdAtUtc`; nếu cần UTC để báo cáo, hãy lưu một **time anchor** và mô tả uncertainty, tránh giả định đồng hồ wall clock không thể nhảy.

### 5.2. Trên iOS

`CMLogItem.timestamp`/`CMDeviceMotion.timestamp` biểu diễn thời gian tương đối trong monotonic/uplink time base của hệ thống (đơn vị **giây**). Không trộn thẳng với timestamp nanosecond Android. Với dữ liệu iOS:

\[
\Delta t_i = t_i-t_{i-1}
\]

vì `t` đã tính bằng giây. Khi muốn đồng bộ với video/audio/GPS hay server, cần thiết kế việc **đồng bộ đồng hồ, anchor và độ trễ** theo API; một timestamp “kể từ boot” của thiết bị A không so sánh trực tiếp được với thiết bị B.

### 5.3. Bốn thống kê nên đo

Giả sử các timestamp hợp lệ sau khi loại data-gap rõ ràng là `t0..tn`:

\[
f_{\mathrm{eff}} \approx \frac{n}{t_n-t_0}
\]

khi có **n khoảng**, tức **n+1 mẫu**. Nếu viết theo **N mẫu**:

\[
f_{\mathrm{eff}} \approx \frac{N-1}{t_{N-1}-t_0}.
\]

Bên cạnh đó tính median `Δt`, p95 `Δt`, max gap và fraction intervals lớn hơn ngưỡng (ví dụ `2,5 × target interval`). **Effective Hz** một mình có thể che những khoảng ngắt rất lớn hoặc bursts.

## 6. “Tần suất lấy mẫu” gồm nhiều lớp không giống nhau

| Khái niệm | Ký hiệu | Ví dụ | Vì sao khác |
| --- | --- | --- | --- |
| **Sensor hardware output** | `f_sensor` | Chip đo ở 100 Hz | Không phải app nào cũng nhận mọi mẫu |
| **Requested sampling rate** | `f_req` | App yêu cầu 50 Hz | OS có thể giới hạn/điều chỉnh |
| **Delivered sample rate** | `f_eff` | App nhận 47–50 Hz | Cần đo timestamp, phụ thuộc thiết bị |
| **Callback delivery frequency** | `f_callback` | Batching khiến callback đến dồn | Không đồng nghĩa số mẫu/giây |
| **Processing window rate** | `f_window` | Tính RMS mỗi 0,5 s | Có thể xử lý nhiều samples trong một window |
| **UI refresh rate** | `f_ui` | 10 Hz | Không cần redraw theo mọi sample |
| **Upload/sync frequency** | `f_sync` | Sau mỗi phiên 10 giây | Không phải sensor sampling rate |

**Tốc độ yêu cầu là một gợi ý/đích theo API và phần cứng, không phải cam kết timing hard real-time.** Android `registerListener` dùng sampling period microseconds; iOS `deviceMotionUpdateInterval` dùng seconds. Không chuyển nhầm đơn vị hoặc suy ra “50Hz chắc chắn được 500 samples sau 10 giây”.

### 6.1. Chuyển đổi Hz sang chu kỳ

\[
T=\frac{1}{f},\quad
T_{\rm ms}=\frac{1000}{f},\quad
T_{\rm \mu s}=\frac{10^6}{f}.
\]

| Tốc độ mong muốn | Chu kỳ | Android `samplingPeriodUs` | iOS interval (s) | Số samples xấp xỉ trong 10 giây |
| --- | --- | --- | --- | --- |
| 5 Hz | 200 ms | 200.000 | 0,200 | 50 |
| 10 Hz | 100 ms | 100.000 | 0,100 | 100 |
| 20 Hz | 50 ms | 50.000 | 0,050 | 200 |
| 25 Hz | 40 ms | 40.000 | 0,040 | 250 |
| 50 Hz | 20 ms | 20.000 | 0,020 | 500 |
| 100 Hz | 10 ms | 10.000 | 0,010 | 1.000 |
| 200 Hz | 5 ms | 5.000 | 0,005 | 2.000 |

Con số đếm là **xấp xỉ trong cửa sổ đo**, không bảo đảm đúng bằng `f × duration` do điểm đầu/cuối, startup latency, gaps, cap và batching.

### 6.2. Android constants chỉ là preset

`SensorManager.SENSOR_DELAY_NORMAL`, `SENSOR_DELAY_UI`, `SENSOR_DELAY_GAME`, `SENSOR_DELAY_FASTEST` là các preset tiện dụng, không nên suy rằng mọi máy sẽ gửi cùng một tốc độ cố định. Có thể truyền trực tiếp chu kỳ microseconds để diễn đạt yêu cầu rõ hơn và **luôn đo timestamp thực**.

### 6.3. Max reporting latency không phải sample period

Khi Android API cho phép `maxReportLatencyUs`, đó là **thời gian tối đa OS có thể tạm giữ samples để giao theo lô**, không phải một lời gọi lấy mẫu chậm lại. Yêu cầu `20.000 µs` sampling cùng `200.000 µs` max latency có nghĩa **mong muốn khoảng 50Hz** nhưng có thể nhận từng cụm samples với độ trễ tới mức được framework/hardware hỗ trợ. Đặt latency `0` nếu cần phản hồi tương tác thấp, chấp nhận wakeups nhiều hơn.

## 7. Nyquist, aliasing và chọn sampling rate từ tín hiệu

Nếu tín hiệu thực có thành phần dao động cao nhất cần quan sát ở `f_signal_max`, điều kiện **lý tưởng** của lấy mẫu đều không alias là:

\[
f_s > 2 f_{\mathrm{signal\_max}}
\]

đối với tín hiệu đã được **band-limited** trước khi lấy mẫu. `2f` là cận lý thuyết Nyquist, **không phải cấu hình sản xuất bảo đảm đo chính xác**. Với smartphone:

- Sensor và OS có thể có filtering/độ trễ/bandwidth riêng.
- Cường độ rung, đổi hướng nhanh, noise và sampling jitter tạo sai số.
- Nếu phổ có thành phần trên `f_s/2` nhưng không bị low-pass trước ADC/sampling, nó có thể bị alias thành tần số thấp.
- Sensor fusion linear acceleration/attitude có thể áp low-pass làm mất tín hiệu cao.
- Thuật toán phân loại có thể đòi nhiều samples mỗi chu kỳ hơn hai mẫu lý thuyết.

### 7.1. Ví dụ rung ở 12 Hz

Giả sử FieldNotes chỉ cần đánh giá rung trong dải đến **12 Hz**:

- `f_s=20 Hz`: Nyquist 10 Hz — **không đủ** cho 12 Hz.
- `f_s=25 Hz`: Nyquist 12,5 Hz — chỉ vừa vượt ngưỡng, margin rất mỏng.
- `f_s=50 Hz`: Nyquist 25 Hz — có khoảng trống hữu ích cho filtering và phân tích.
- `f_s=100 Hz`: Nyquist 50 Hz — có thể hữu ích nếu muốn nghiên cứu thêm thành phần nhanh hơn, nhưng nhiều dữ liệu/năng lượng hơn.
- `f_s=200 Hz`: không mặc nhiên tăng chất lượng nếu sensor thực/thuật toán/hardware không đạt; cần chứng cứ và chính sách OS.

**Với dải 0–12 Hz trong bài học**, đề xuất bắt đầu thử nghiệm ở **50 Hz** và đo chất lượng thực. Đây là một **giả định thiết kế để benchmark**, không phải chứng chỉ độ chính xác của thiết bị đo công nghiệp.

### 7.2. Alias nhìn thấy ra sao?

Một sóng có tần số thật `f=12 Hz` được lấy ở `f_s=20 Hz` có thể xuất hiện thành thành phần `|20−12|=8 Hz` trong tín hiệu rời rạc. Thuật toán đếm chu kỳ dựa trên data rời rạc có thể tuyên bố “8 lần/giây” dù nguồn dao động 12 lần/giây.

~~~text
Signal thật:     12 cycles / second
Sampling rate:   20 samples / second
Nyquist:         10 Hz
Observed alias:  8 Hz (một ví dụ lý tưởng)
~~~

Tăng sample rate không sửa mọi lỗi: **chống alias phải xảy ra trước bước giảm sampling**. Sau khi đã lấy mẫu ở tốc độ thấp, một low-pass filter chạy trong app không khôi phục được thành phần 12 Hz đã alias thành 8 Hz.

### 7.3. Window duration khác sample rate

Với tín hiệu dài `T_{\mathrm{window}}` giây, FFT có khoảng cách các bin lý tưởng:

\[
\Delta f = \frac{f_s}{N} \approx \frac{1}{T_{\mathrm{window}}}.
\]

Ví dụ 50 Hz trong 10 giây cho khoảng 500 samples, `Δf≈0,1 Hz` nếu cửa sổ đầy đủ và xử lý đúng. Nếu chỉ thu 1 giây, khoảng cách bin thô hơn (`≈1 Hz`), dù cùng sampling rate. Windowing, leakage, noise và zero padding cần hiểu khi diễn giải kết quả: **zero padding làm phổ nhìn mượt hơn, không tạo thêm thời gian quan sát thật**.

## 8. Ma trận chọn sampling rate từ yêu cầu sản phẩm

Các mức sau chỉ là **điểm xuất phát để benchmark**, không phải tốc độ được OS bảo đảm:

| Tình huống | Rate thử ban đầu | Cửa sổ/UI | Vì sao |
| --- | --- | --- | --- |
| Icon thiết bị đang nghiêng hay không | 5–10 Hz | UI ~5 Hz | Tín hiệu chậm |
| Điều khiển nghiêng đơn giản | 10–25 Hz | UI ~10–20 Hz | Phản hồi đủ nhanh, ít wakeup |
| Phát hiện lắc bằng threshold | 25–50 Hz | UI event ~5–10 Hz | Cần nhiều mẫu liên tiếp để chống nhiễu |
| Phân tích rung tới 12 Hz | 50 Hz | 10 giây, UI progress ~2 Hz | Nyquist 25 Hz, ~500 mẫu |
| Chuyển động nhanh/game | 50–100 Hz | UI theo frame budget | Yêu cầu latency cao hơn |
| Phân tích phổ nhanh được chứng minh cần | 100–200 Hz | Thu ngắn, xử lý theo batch | Bandwidth cao, tốn pin/CPU hơn |
| Đếm bước | Ưu tiên step/pedometer API | UI ~1 Hz | OS có thuật toán riêng |
| Màn hình không sử dụng motion | **0 Hz: stop** | Không có | Tiết kiệm pin và hạn chế thu thập |

Chỉ tăng rate nếu có test chứng minh chất lượng/latency cải thiện. Đừng chọn 200 Hz chỉ vì thiết bị quảng cáo gyro “nhanh”: OS, pipeline fusion, độ phân giải, noise và thuật toán đều có thể làm tốc độ đó vô ích.

### 8.1. Luồng ra quyết định

~~~mermaid
flowchart TD
    R["Xác định output và dải tần tín hiệu cần đo"] --> BW{"Đã biết bandwidth?"}
    BW -->|"Chưa"| PILOT["Pilot: fixture, dữ liệu thật, noise và drift"]
    PILOT --> BW
    BW -->|"Có"| TYPE["Chọn raw hay fused sensor"]
    TYPE --> RATE["Đặt rate > 2 x f_max và có margin"]
    RATE --> HW["Kiểm availability, minDelay, OS cap"]
    HW --> MEASURE["Đo actual timestamps, gaps, CPU, pin"]
    MEASURE --> OK{"Chất lượng và ngân sách đạt?"}
    OK -->|"Chưa"| TUNE["Đổi rate, filter, window, sensor"]
    TUNE --> MEASURE
    OK -->|"Đạt"| DONE["Giới hạn duration và dừng sensor"]
~~~

### 8.2. Tách ba nhịp

~~~text
Sensor collection:         50 samples/second
Signal processing:         every sample into bounded buffer
Feature summary (RMS):     every 0.5 second
UI updates:                5–10 times/second at most
Persistent storage:        one session / bounded batches
Network synchronization:   later, after user confirms
~~~

Không ép Compose/SwiftUI redraw với **mỗi** callback nếu chỉ hiển thị một giá trị RMS. Nếu cần waveform, dùng renderer/buffer để UI frame loop đọc dữ liệu mới nhất thay vì chuyển từng sensor event qua state của view.

## 9. Chi phí hiệu năng, pin, nhiệt và dữ liệu

Một sample có một timestamp 64-bit (8 byte) và ba `Float32` (12 byte) sẽ có **20 byte trường dữ liệu chính** khi serialize dạng binary đơn giản. `50Hz × 10s ≈ 500 samples`:

\[
500\times20 = 10\,000\ \mathrm{byte}.
\]

Đó chưa phải kích thước file sau JSON/database headers, account/session metadata, quality flags hoặc nhiều sensors. 100 Hz trong cùng 10 giây có xấp xỉ hai lần số samples. Nhưng nguồn tốn pin thường không nằm ở 10 KB mà ở:

- Sensor hardware/gyro/fusion được bật liên tục.
- Wakeups và callback chuyển threads/queues.
- Cấp phát object, GC, chuyển data sang UI.
- Tính toán FFT/filter/model inference và vẽ chart quá thường xuyên.
- Ghi Room/Core Data hoặc log từng sample.
- Giữ màn hình sáng hoặc truyền dữ liệu mạng.

**Không ước lượng battery cost chỉ bằng số byte.** Đo bằng công cụ năng lượng/CPU của Android Studio, Xcode Instruments hoặc thiết bị thật, giữ cùng điều kiện brightness/network/background để so sánh.

### 9.1. Giảm thời gian thu trước khi tăng rate

Thu 50 Hz trong 10 giây để bắt một biến cố dài vài giây có thể hợp lý. Thu 50 Hz liên tục một giờ chỉ để hiển thị “máy đang đứng yên” thường không hợp lý. **Độ dài cửa sổ** và **tần suất lấy mẫu** đáp ứng hai yêu cầu khác nhau; cần chọn cả hai theo đặc trưng sự kiện.

### 9.2. Sampling rate theo trạng thái

~~~text
IDLE: sensor stopped
PREVIEW: 10Hz for tilt indication
CAPTURE: 50Hz for a bounded 10-second recording
PROCESS: stop sensor; summarize buffered data
REVIEW: user sees measurements and quality
DONE: save/sync only approved fields
~~~

Có thể dùng sampling thích nghi, nhưng cần hysteresis và tối thiểu thời gian mỗi mode để tránh bật/tắt hàng chục lần/giây. Khi user rời capture, xác định rõ **stop, pause hay cancel**, không phụ thuộc ngẫu nhiên vào UI render.

## 10. Android: SensorManager, hardware availability và đặc tính sensor

Android dùng `SensorManager` và `SensorEventListener`. Không phải smartphone nào cũng có mọi loại sensor, nhất là linear acceleration/gyro/rotation vector; dữ liệu fused có thể không khả dụng dù có accelerometer.

~~~kotlin
import android.content.Context
import android.hardware.Sensor
import android.hardware.SensorManager

fun inspectMotionSensors(
    context: Context
): List<String> {
    val manager = context.getSystemService(
        Context.SENSOR_SERVICE
    ) as SensorManager

    return listOf(
        Sensor.TYPE_ACCELEROMETER to "accelerometer",
        Sensor.TYPE_LINEAR_ACCELERATION to "linear acceleration",
        Sensor.TYPE_GYROSCOPE to "gyroscope",
        Sensor.TYPE_GRAVITY to "gravity",
        Sensor.TYPE_ROTATION_VECTOR to "rotation vector"
    ).map { (type, label) ->
        val sensor = manager.getDefaultSensor(type)
        if (sensor == null) {
            label + ": unavailable"
        } else {
            label + ": " + sensor.name +
                ", minDelay=" + sensor.minDelay +
                " us, fifoMax=" + sensor.fifoMaxEventCount
        }
    }
}
~~~

`sensor.minDelay` (µs) cho biết năng lực tối thiểu theo sensor reporting mode và implementation, **không bảo đảm effective Hz**. `fifoMaxEventCount` có thể bằng 0 nếu không có FIFO hỗ trợ batching. Một số sensors là **continuous**, một số **on-change**, **one-shot** hoặc **special trigger**: không đòi 50 callbacks/s từ step detector hoặc significant-motion trigger.

### 10.1. Khi sensor mong muốn không tồn tại

| Nhu cầu | Sensor ưu tiên | Fallback được chấp nhận |
| --- | --- | --- |
| Gia tốc 3 trục | `TYPE_ACCELEROMETER` | Không tự tạo zeros; disable measurement |
| Bỏ gravity | `TYPE_LINEAR_ACCELERATION` | Raw + validated gravity filter hoặc báo hạn chế |
| Mức nghiêng | `TYPE_GRAVITY`/`ROTATION_VECTOR` | Accelerometer filtered khi môi trường phù hợp |
| Quay nhanh | `TYPE_GYROSCOPE` | Không giả lập gyro từ accel |
| Step count | `TYPE_STEP_COUNTER` khi có và use case hợp lệ | Chọn API phù hợp hoặc disable |

Nếu feature bắt buộc chính xác chuyển động mà phần cứng không có gyro, nên **giảm phạm vi tính năng một cách trung thực** thay vì đưa ra các con số “gyro” tưởng tượng.

### 10.2. Trạng thái sensor trước và trong capture

- Kiểm `getDefaultSensor(type) != null` trước khi render nút tương ứng.
- Kiểm `registerListener` trả `true`; có thể thất bại dù sensor tồn tại.
- Kiểm sensor type, số giá trị và tính hữu hạn của Float trước xử lý.
- Ghi `SensorEvent.timestamp`, quality metadata và accuracy callback khi có ý nghĩa.
- Không giữ reference tới `SensorEvent` hoặc `values` để dùng bất đồng bộ: framework có thể tái sử dụng.
- Test khi hardware temporarily unavailable, process lifecycle và scheduler chịu tải.

## 11. Android: Kotlin collector 50Hz chạy trên HandlerThread

Ví dụ thực hiện **một phiên thu** accelerometer raw. Dùng `samplingPeriodUs=20_000`, `maxReportLatencyUs=0` để không cố ý batching; callback chạy trên một looper riêng, các giá trị được copy thành scalar.

~~~kotlin
import android.hardware.Sensor
import android.hardware.SensorEvent
import android.hardware.SensorEventListener
import android.hardware.SensorManager
import android.os.Handler
import android.os.HandlerThread

data class AccelerationSample(
    val timestampNs: Long,
    val ax: Float, // m/s^2, including gravity
    val ay: Float,
    val az: Float
)

class AccelerationCollector(
    private val manager: SensorManager,
    private val onSample: (AccelerationSample) -> Unit
) : SensorEventListener {
    private var thread: HandlerThread? = null
    @Volatile private var active = false

    // Caller serializes start/stop (e.g. one main-thread owner).
    fun start(targetHz: Int = 50): Boolean {
        require(targetHz in 1..200)
        if (active) return true

        val sensor = manager.getDefaultSensor(
            Sensor.TYPE_ACCELEROMETER
        ) ?: return false

        val worker = HandlerThread("motion-capture")
            .apply { start() }

        active = true
        val success = try {
            manager.registerListener(
                this,
                sensor,
                1_000_000 / targetHz,  // microseconds
                0,                      // deliver ASAP
                Handler(worker.looper)
            )
        } catch (_: SecurityException) {
            false
        }

        if (!success) {
            active = false
            worker.quitSafely()
            return false
        }
        thread = worker
        return true
    }

    override fun onSensorChanged(event: SensorEvent) {
        if (!active ||
            event.sensor.type != Sensor.TYPE_ACCELEROMETER ||
            event.values.size < 3
        ) return

        // Copy now: do not pass SensorEvent/values by reference.
        val sample = AccelerationSample(
            timestampNs = event.timestamp,
            ax = event.values[0],
            ay = event.values[1],
            az = event.values[2]
        )
        // Must be nonblocking and bounded; no Room/network here.
        onSample(sample)
    }

    override fun onAccuracyChanged(
        sensor: Sensor?,
        accuracy: Int
    ) {
        // Track quality changes if meaningful for this sensor.
    }

    fun stop() {
        active = false
        manager.unregisterListener(this)
        thread?.quitSafely()
        thread = null
    }
}
~~~

**Tích hợp cẩn thận:**

- Khởi tạo `SensorManager` từ `Context.SENSOR_SERVICE`; một screen/domain owner duy nhất quản lý collector, **không đăng ký lại trong mỗi lần Compose recomposition**.
- `onSample` phải đưa vào **ring buffer/queue có giới hạn**, không gọi insert database, HTTP hoặc cập nhật UI liên tục trên sensor callback.
- `@Volatile active` giảm callback sau stop nhưng **không thay generation guard** khi stop/start nhanh: callback capture A có thể còn đang queue khi capture B bắt đầu. Dùng capture ID/session generation và filter timestamp để ngăn lẫn.
- `quitSafely` có thể hoàn tất không ngay lập tức; quản lý lifecycle/thread coordination khi cần restart liên tiếp.
- `targetHz≤200` là giới hạn **của ví dụ**, không bảo đảm máy nào cũng trả 200Hz. Khi cần high-rate hơn phải review OS/hardware/privacy requirements.
- Khi dùng `TYPE_LINEAR_ACCELERATION` để ước lượng rung, phải đổi **cả sensor type lẫn đơn vị/semantics**; không nói raw accelerometer tự bỏ gravity.

### 11.1. Feature không có accelerometer

~~~kotlin
val sensorManager = context.getSystemService(
    Context.SENSOR_SERVICE
) as SensorManager

val collector = AccelerationCollector(sensorManager) { sample ->
    // processingBuffer is a bounded, project-specific queue.
    processingBuffer.offer(sample)
}

if (!collector.start(targetHz = 50)) {
    // UI: Thiết bị không hỗ trợ phép đo này.
    // Không tạo 500 mẫu (0,0,0) giả.
}
~~~

`processingBuffer` là ví dụ abstraction, không phải Android API có sẵn. Nếu buffer có chính sách drop, phải **ghi số mẫu mất**; không đánh dấu phép đo `VALID` khi đã vượt ngưỡng mất mẫu đã định.

## 12. Android: tách callback, xử lý tín hiệu và UI

~~~mermaid
flowchart LR
    SENSOR["Accelerometer ~50Hz"] --> COPY["Copy on HandlerThread"]
    COPY --> RING["Bounded ring buffer"]
    RING --> PROCESS["Filter, validate dt, compute windows"]
    PROCESS --> SUMMARY["RMS / peak / sample quality"]
    SUMMARY --> UI["Compose state throttled ~5–10Hz"]
    SUMMARY --> STORE["Batch/session summary in Room"]
~~~

### 12.1. Vì sao không cập nhật Compose State mỗi 20ms?

50 callbacks/s × nhiều `MutableState` × recompositions/charts có thể làm tăng CPU và GC. Đặt logic processing ngoài UI; chỉ emit `MotionUiState` khi có summary mới hoặc theo UI throttle. Nếu cần vẽ waveform, dùng bộ đệm và renderer lấy dữ liệu theo frame cadence, không append một immutable list lớn mới mỗi sensor event.

### 12.2. Buffer overflow: tùy mục tiêu, không có lựa chọn miễn phí

| Mục tiêu | Khi buffer đầy | Có thể xem kết quả hợp lệ? |
| --- | --- | --- |
| Preview nghiêng | Drop mẫu cũ, giữ latest | Thường được, vì UI chỉ cần trạng thái mới |
| Nhận biết gesture | Giữ đặc trưng peak và khoảng liên quan | Chỉ khi test chứng minh không miss gesture |
| RMS/FFT trong 10s | Mark DEGRADED, fail hoặc ngăn drop bằng thiết kế capacity | Không nếu thiếu mẫu vượt ngưỡng |
| Lưu raw để phân tích | Bounded high-throughput writer, kiểm file size | Chỉ khi quality flags và integrity đạt |
| Debug telemetry | Aggregate statistics thay raw stream | Không dùng để khẳng định đo chính xác |

### 12.3. RMS và peak: phải chọn đúng loại gia tốc

Với `N` giá trị `a_i` là **độ lớn gia tốc tuyến tính** đã loại gravity theo mô hình phù hợp:

\[
a_{\mathrm{RMS}}=
\sqrt{\frac{1}{N}\sum_{i=1}^{N}a_i^2},
\qquad
a_{\mathrm{peak}}=\max_i|a_i|.
\]

Nếu dùng **raw accelerometer**, khi máy đứng yên vẫn đo gần `9,81m/s²` và raw RMS không phải biên độ rung thực. Phải quy định data source, gravity removal/filters, calibration và dải tần trước khi so sánh kết quả đo giữa thiết bị.

## 13. Android: batching, FIFO và độ trễ từ phần cứng tới app

`SensorManager.registerListener(listener, sensor, samplingPeriodUs, maxReportLatencyUs, handler)` có tham số **sampling period** và **maximum reporting latency** khác nhau. Tham số thứ hai cho phép OS/hardware tạm giữ các sự kiện trong FIFO trước khi giao theo lô.

~~~kotlin
val samplingPeriodUs = 20_000    // ~50Hz target
val maxReportLatencyUs = 200_000 // allow ~200ms batching

val ok = sensorManager.registerListener(
    listener,
    accelerometer,
    samplingPeriodUs,
    maxReportLatencyUs,
    handler
)
~~~

Không có nghĩa bạn chắc chắn nhận đúng **10 mẫu mỗi callback** hoặc callback đúng mỗi 200 ms: FIFO có thể không hỗ trợ, đã đầy hoặc OS quyết định giao sớm hơn. Mỗi `SensorEvent` vẫn giữ timestamp **thời điểm cảm biến đo**. Đánh giá RMS/FFT theo sample timestamps và chất lượng stream, không theo giờ callback đến.

### 13.1. Ước lượng năng lực FIFO

Nếu FIFO dành cho sensor chứa được `C` events và thu ở `f_s`:

\[
T_{\mathrm{FIFO}}\approx C/f_s.
\]

Ví dụ FIFO chứa 100 events tại 50 Hz → thời lượng lý tưởng **2 giây**, nhưng `fifoMaxEventCount` không phải cam kết có đúng 2 giây FIFO riêng: cảm biến chia sẻ FIFO/hardware, reserved slots, wakeups và hệ điều hành ảnh hưởng hành vi. Thử thực tế trước khi đặt `maxReportLatencyUs=2_000_000`.

### 13.2. Batching có lợi khi nào?

- Thu metadata theo phiên nhưng **không yêu cầu phản hồi ngay**.
- Muốn giảm số lần CPU bị đánh thức; sensor hỗ trợ FIFO.
- App xử lý một batch sau khi hệ thống giao, với bounded buffer.

Không dùng batching dài nếu người dùng cần cảnh báo rung tức thì hoặc điều khiển real-time. Khi kết thúc, tìm hiểu `SensorManager.flush(listener)` và `onFlushCompleted` trong trường hợp được hỗ trợ; **stop ngay không nhất thiết đã drain toàn bộ FIFO**. Một session đo chất lượng cao cần chính sách rõ: đợi flush theo timeout hay đánh chất lượng `INCOMPLETE`.

## 14. Android 12+ và giới hạn high sampling

Tài liệu Android nêu: đối với ứng dụng **target Android 12 (API 31) trở lên**, một số motion/position sensors được giới hạn tốc độ thu theo cơ chế `registerListener` khoảng **200 Hz**; `SensorDirectChannel` có hạn mức riêng, `RATE_NORMAL` thường gần 50 Hz. Muốn yêu cầu tốc độ cao hơn theo chính sách OS, cần khai báo `HIGH_SAMPLING_RATE_SENSORS`, đồng thời xử lý `SecurityException` và phần cứng không hỗ trợ. Xem [Android Sensor rate limiting](https://developer.android.com/develop/sensors-and-location/sensors/sensors_overview).

~~~xml
<!-- Chỉ thêm khi feature đã chứng minh cần lấy mẫu
     cao hơn ngưỡng và tuân thủ OS/Play policies. -->
<uses-permission
    android:name="android.permission.HIGH_SAMPLING_RATE_SENSORS" />
~~~

`HIGH_SAMPLING_RATE_SENSORS` **không phải** runtime prompt điển hình như `CAMERA`, và cũng **không hứa thiết bị có thể cung cấp** >200 Hz. Một số trạng thái privacy toàn hệ thống (ví dụ khi người dùng tắt microphone access theo chính sách Android) có thể làm motion sensor bị rate-limit bất kể manifest. Không cố gắng vòng qua privacy controls.

**FieldNotes chỉ thử 50 Hz cho dải rung tới 12 Hz nên không có lý do mặc định thêm quyền high sampling.**

### 14.1. Cần xác minh gì trước khi chạy 200Hz?

- `minDelay`/sensor maximum rate và loại sensor thực được dùng.
- Effective Hz bằng timestamp, gap p95/p99, callbacks bị nghẽn.
- Băng thông thực sau sensor fusion có còn đủ không?
- Trên thiết bị đích, thermal/pin có chấp nhận được không?
- Release target SDK/permissions, user controls và background availability.
- Thu nhiều sensor cùng lúc có tác động rate chung không?
- Độ trễ pipeline từ đo đến cảnh báo có đáp ứng SLA không?

**Đo sự thật trên target hardware**; không coi Android API parameter là cấu hình real-time được bảo đảm.

## 15. Android: vòng đời, nhiều màn hình và giới hạn background

Nếu đăng ký sensor mà không hủy khi màn hình không còn cần, app có thể nhận dữ liệu vô hạn. Với **preview chỉ hiển thị khi foreground**, có thể dùng `DefaultLifecycleObserver`:

~~~kotlin
import androidx.lifecycle.DefaultLifecycleObserver
import androidx.lifecycle.LifecycleOwner

class MotionPreviewObserver(
    private val collector: AccelerationCollector
) : DefaultLifecycleObserver {
    override fun onStart(owner: LifecycleOwner) {
        collector.start(targetHz = 10)
    }

    override fun onStop(owner: LifecycleOwner) {
        collector.stop()
    }
}
~~~

Trong Compose, gắn owner với lifecycle qua `DisposableEffect` và gỡ observer khi composable không còn trong composition. **Không gọi `registerListener` trong thân `@Composable`** vì recomposition có thể tạo đăng ký trùng.

### 15.1. Preview khác phiên đo 10 giây

- **Preview màn hình**: thường dừng ở `onStop`.
- **Capture một phiên**: domain owner có `captureId`, start time, duration, cancellation policy và phân biệt `RUNNING/COMPLETED/INTERRUPTED`. Chuyển landscape có thể recreate Activity; giữ hay dừng phiên phải được thiết kế.
- **Background acquisition**: yêu cầu rất khác. Android có hạn chế sensor khi app nền và các quy định foreground service theo version/target SDK; WorkManager **không biến một stream accelerometer thành một phép đo liên tục được hệ thống bảo đảm trong nền**.

Một `WorkManager` job hợp lý có thể xử lý **dữ liệu đã thu** hoặc upload summary khi có mạng. Không bật sensor background vô thời hạn chỉ vì đã có hàng đợi upload.

### 15.2. Callback từ capture A không được lẫn vào capture B

~~~text
T0: Start session A, captureId=41
T1: Stop A; callback A đã nằm trong queue
T2: Start session B, captureId=42
T3: Callback A đến muộn
Wrong: append callback A to current buffer B
Right: reject when generation/capture window mismatches
~~~

Một cờ `active` là cần thiết nhưng không đủ cho stop/restart nhanh; cần generation/capture ID gắn với owner/processing pipeline, timestamp window và tách buffer. Nếu phải drain FIFO, chốt kết quả sau khi đã biết trạng thái hoàn tất hoặc timeout.

### 15.3. Điều khiển sensor khi app chuyển tài khoản

Phép đo có thể được gắn phiếu `F-204` thuộc tài khoản `test-A`. Nếu user logout A rồi login B khi còn phiên đo chưa lưu, không được tự gắn dữ liệu của A vào phiếu B. **OS sensor permission ≠ domain authorization**. Session có thể bị dừng/đưa vào recovery theo policy; nội dung chỉ lưu/sync theo đúng account.

## 16. iOS: Core Motion và sự khác biệt giữa raw và fused

Apple cung cấp `CoreMotion`, đặc biệt `CMMotionManager` cho luồng chuyển động. Tài liệu Apple khuyên một ứng dụng nên quản lý **một CMMotionManager** để tránh nhiều instance ảnh hưởng tốc độ lấy dữ liệu.

| Luồng | API / data | Khi sử dụng |
| --- | --- | --- |
| Raw accelerometer | `startAccelerometerUpdates(to:withHandler:)`, `accelerometerUpdateInterval`, `CMAccelerometerData` | Cần xem gia tốc bao gồm gravity theo đơn vị g |
| Raw gyroscope | `startGyroUpdates(to:withHandler:)`, `gyroUpdateInterval`, `CMGyroData` | Cần vận tốc góc raw |
| Magnetometer | `startMagnetometerUpdates(to:withHandler:)` | Cần từ trường, có nhiễu |
| Fused device motion | `startDeviceMotionUpdates(to:withHandler:)`, `deviceMotionUpdateInterval` | Cần `userAcceleration`, `gravity`, `attitude`, `rotationRate` |
| Polling latest | `startDeviceMotionUpdates()` + đọc `deviceMotion` | Game/UI chỉ quan tâm sample mới nhất ở frame |
| OS pedometer | `CMPedometer` | Bước chân/distance/floors theo OS policy |
| OS activity | `CMMotionActivityManager` | Trạng thái hoạt động từ OS, authorization riêng |

`deviceMotionUpdateInterval` tính bằng **giây** và hệ thống có thể clamp theo hardware. Apple nhấn mạnh phải kiểm **timestamps của `CMDeviceMotion`** nếu thuật toán nhạy với khoảng cách mẫu. Nguồn: [CMMotionManager](https://developer.apple.com/documentation/coremotion/cmmotionmanager), [deviceMotionUpdateInterval](https://developer.apple.com/documentation/coremotion/cmmotionmanager/devicemotionupdateinterval).

### 16.1. Hai cách nhận updates

**Handler trên OperationQueue:**

~~~swift
motion.deviceMotionUpdateInterval = 1.0 / 50.0
motion.startDeviceMotionUpdates(to: queue) {
    sample, error in
    // Process on queue, not SwiftUI main thread.
}
~~~

**Polling latest data:**

~~~swift
motion.deviceMotionUpdateInterval = 1.0 / 50.0
motion.startDeviceMotionUpdates()

// Later, in a bounded UI/game loop:
if let latest = motion.deviceMotion {
    // Use latest for rendering; it may skip intermediate samples.
}
~~~

**Polling latest không phù hợp khi cần lưu đủ mọi mẫu phục vụ FFT/quality-controlled session**, vì app có thể đọc nhiều lần cùng latest sample hoặc bỏ qua các sample giữa hai lần poll. Handler stream cũng không bảo đảm tuyệt đối không mất mẫu; vẫn phải đo gaps.

### 16.2. Reference frame và heading

`CMDeviceMotion.attitude` được diễn giải theo **attitude reference frame**; nếu bài toán cần heading so với Bắc thì phải chọn frame/magnetic conditions/hardware thích hợp. Một frame tùy ý như `xArbitraryZVertical` chỉ ràng buộc trục z theo trọng lực, **không bảo đảm yaw là heading Bắc**. Nếu không cần heading, tránh gọi magnetometer không cần thiết.

## 17. iOS: Swift collector 50Hz bằng CMMotionManager

Ví dụ sau đo **user acceleration** từ fused device motion và đổi đơn vị g sang m/s². Sample được chuyển vào callback xử lý nền; UI chỉ nhận summary được throttle ở tầng khác.

~~~swift
import CoreMotion
import Foundation

struct MotionSample: Sendable {
    let timestampSeconds: TimeInterval
    let axMps2: Double
    let ayMps2: Double
    let azMps2: Double
    let rotationZRadPerSec: Double
}

final class MotionRecorder {
    private let manager: CMMotionManager
    private let queue: OperationQueue
    private let handle: (MotionSample) -> Void

    init(
        manager: CMMotionManager,
        handle: @escaping (MotionSample) -> Void
    ) {
        self.manager = manager
        self.handle = handle

        let worker = OperationQueue()
        worker.name = "fieldnotes.motion"
        worker.maxConcurrentOperationCount = 1
        worker.qualityOfService = .userInitiated
        self.queue = worker
    }

    func start(rateHz: Double = 50) -> Bool {
        guard manager.isDeviceMotionAvailable,
              rateHz > 0,
              rateHz <= 100 else {
            return false
        }

        // Desired interval; OS/hardware may clamp it.
        manager.deviceMotionUpdateInterval = 1.0 / rateHz

        let deliver = handle
        manager.startDeviceMotionUpdates(to: queue) {
            [deliver] data, error in
            guard let data else {
                // Report an error via a separate typed channel.
                return
            }

            let g = 9.80665
            let a = data.userAcceleration
            let reading = MotionSample(
                timestampSeconds: data.timestamp,
                axMps2: a.x * g,
                ayMps2: a.y * g,
                azMps2: a.z * g,
                rotationZRadPerSec: data.rotationRate.z
            )

            // Must not block and must not mutate SwiftUI
            // observable state directly off-main.
            deliver(reading)
        }
        return manager.isDeviceMotionActive
    }

    func stop() {
        manager.stopDeviceMotionUpdates()
    }
}
~~~

**Hợp đồng ví dụ:**

- `CMMotionManager` được **inject từ một owner chia sẻ**, không khởi tạo một manager mới mỗi SwiftUI view/render.
- `rateHz≤100` chỉ là **giới hạn demo**; device motion hardware maximum tùy thiết bị. Không tự khẳng định iOS bảo đảm 100Hz.
- `handle` không được làm I/O hoặc cập nhật `@State/@Observable` tùy tiện từ callback queue; chuyển summary lên `MainActor` theo nhịp UI. Nếu closure giữ view/recorder mạnh, cần xem lại lifetime/retain cycles.
- Stop có thể không đồng nghĩa mọi callback đã được xử lý; thêm `captureId`/generation, active flag được đồng bộ đúng và quy tắc drain nếu cần.
- `error` không được bỏ qua trong app thật: device motion có thể không sẵn, service fail, app bị background/suspend; đánh phiên đo `INTERRUPTED/UNAVAILABLE`.
- Nếu cần **raw accelerometer**, dùng `startAccelerometerUpdates(to:withHandler:)` thay vì `userAcceleration`; đừng so sánh raw Android với fused iOS mà không chuẩn hóa.

### 17.1. Vì sao dùng serial OperationQueue?

Từng sample cần giữ thứ tự, tính `dt` và update bounded signal state. Một serial queue giúp tránh data race khi tính filter/ring buffer, nhưng **không thay** bảo vệ nếu UI/main thread cũng ghi cùng state hoặc có nhiều MotionRecorder đồng thời. Dùng isolated owner/actor hoặc synchronization thích hợp; async Task tạo cho mỗi sample cũng có thể làm tăng scheduler overhead.

## 18. iOS: SwiftUI lifecycle, privacy và motion/fitness authorization

**SwiftUI `body` không phải điểm để start `CMMotionManager`.** Một owner với lifecycle rõ gọi start khi người dùng bật preview/đo và stop khi view không còn cần hoặc session kết thúc. `scenePhase` có thể hỗ trợ quyết định khi app active/inactive/background, nhưng quy trình capture đo 10 giây cần policy độc lập nếu user chuyển màn hình.

### 18.1. Phân biệt CMMotionManager và CMPedometer

Không nói “mọi motion sensor dùng chung một runtime dialog”:

- `CMMotionManager` dùng các stream accelerometer/gyro/device motion theo capabilities và iOS policy.
- `CMPedometer`, `CMMotionActivityManager` và một số motion/fitness APIs cần `NSMotionUsageDescription` và authorization theo framework. Thiếu key cho API yêu cầu có thể gây crash; xem [NSMotionUsageDescription](https://developer.apple.com/documentation/bundleresources/information-property-list/nsmotionusagedescription).
- Nếu chỉ cần bước chân, ưu tiên API chuyên biệt với quyền/mục đích phù hợp thay vì tự thu raw accelerometer cả ngày.
- Không thu movement history ngoài nhu cầu đã công bố; cảm biến chuyển động có thể tiết lộ hoạt động của người dùng.

**Info.plist usage description không phải quyền truy cập tùy ý và không thay chính sách App Privacy.** Trước khi tích hợp bất kỳ motion API nào, kiểm chính xác các usage keys và entitlement của API đó trên deployment target hiện hành.

### 18.2. iOS background không phải guarantee stream liên tục

`BackgroundTasks` hoặc background `URLSession` chủ yếu hỗ trợ công việc nền theo OS policy; **không biến stream device motion `CMMotionManager` thành thu thập vô hạn**. Một số API như `CMSensorRecorder` có chức năng ghi accelerometer history trên thiết bị và phiên bản hỗ trợ, cùng authorization/capability riêng; không áp dụng nếu app không thực sự có use case, không tự hứa “thu cả đêm” mà chưa thử thiết bị/OS thật.

### 18.3. UI chỉ hiển thị summary

~~~swift
// Architecture sketch, not a complete SwiftUI View:
// 50Hz background samples -> bounded signal processor
// -> emit RMS/peak around twice per second
// -> MainActor updates observable UI model
//
// start capture only after user action
// stop on explicit completion/cancel or policy transition
// no processing in SwiftUI body
~~~

Khi scene trở lại foreground, cần recheck `isDeviceMotionAvailable`/`isDeviceMotionActive` và đánh giá quality gaps; **không tự nối các samples trước và sau một khoảng suspend dài thành một tín hiệu lấy mẫu đều**.

## 19. Chuẩn hóa dữ liệu Android và iOS mà không làm mất ngữ nghĩa

Đừng xây một interface “`MotionSample(x,y,z,t)`” rồi cho rằng hai hệ điều hành đã giống nhau. Cần kèm đơn vị, sensor type và frame:

~~~text
MotionSampleCanonical {
    sourcePlatform: ANDROID | IOS
    sourceKind: RAW_ACCEL | USER_ACCEL | GYRO | FUSED_ATTITUDE
    timestampMonotonicSeconds: Double
    units: "m/s^2" | "rad/s" | "quaternion"
    referenceFrame: DEVICE | WORLD_RELATIVE | ...
    x, y, z: Double
    captureId: String
    samplingPolicyId: String
    qualityFlags: [ ... ]
}
~~~

**Không một sample nào tự trở thành cross-platform chỉ vì trường tên giống nhau.**

| Điểm cần quy đổi | Android | iOS | Quyết định domain |
| --- | --- | --- | --- |
| Acceleration raw | `m/s²` | `g` | Nhân iOS với `9,80665` nếu dùng SI |
| User/linear acceleration | `TYPE_LINEAR_ACCELERATION`, m/s² | `CMDeviceMotion.userAcceleration`, g | So sánh dải tần/latency fusion trước |
| Gyro | `rad/s` | `rad/s` | Kiểm hệ trục và dấu |
| Timestamp | `SensorEvent.timestamp` nanoseconds | `CMLogItem.timestamp` seconds | Chuẩn hóa về seconds **cùng mỗi thiết bị/phiên** |
| Coordinate frame | Sensor device axes | Device motion/attitude frame | Có transform/documentation rõ |
| Update interval | Microseconds | Seconds | `targetHz` lưu riêng, không dùng thay measured rate |
| Sampling limit | Android target/API/sensor rate rules | Hardware/Core Motion policy | Nhóm chỉ chọn mức đạt được cả hai hoặc hai profiles khác nhau |
| Availability | `getDefaultSensor()` | `isDeviceMotionAvailable` | Fallback/unavailable state |

### 19.1. Sensor trên điện thoại không luôn đo tại vị trí bạn muốn

Điện thoại cầm tay, bỏ túi, gắn chặt vào thiết bị, gắn lên tripod hay đặt trên bàn cho các tín hiệu rất khác nhau. Một phép đo rung trên máy công nghiệp chỉ có ý nghĩa nếu **điểm gá, hướng trục và độ ổn định của phép gắn** được tiêu chuẩn hóa. Với smartphone người dùng cầm bằng tay, vibration “thiết bị” có thể chủ yếu là chuyển động của bàn tay.

### 19.2. Cross-device comparison phải ghi điều kiện

Giá trị RMS của Android A và iPhone B **không mặc nhiên là hai phép đo tương đương** chỉ vì cùng 50 Hz:

- Sensor hardware, dynamic range, sensitivity và calibration khác nhau.
- Fused linear acceleration/`userAcceleration` có filters khác.
- Người dùng cầm máy và orientation khác.
- Timestamp jitter, sample loss, thermal và battery policy khác.
- OS updates có thể thay fusion filter.

Muốn so sánh, dùng protocol kiểm định/chấp nhận sai lệch trên thiết bị đại diện, không chỉ unit conversion.

## 20. Đo effective Hz, jitter, gaps và data validity

Cần một **quality gate** cho mỗi session thay vì chỉ trả `RMS=...`. Chọn dải hợp lệ ban đầu theo requirement, rồi đo:

- **N:** tổng số samples đã nhận và đã giữ trong window.
- **Duration monotonic:** `t_last−t_first`.
- **Effective Hz:** `(N−1)/duration` khi timestamps tăng đúng.
- **Median/p95 Δt:** tính đều đặn của sampling.
- **Maximum gap:** phát hiện OS suspend/batching/mất data.
- **Invalid samples:** NaN/Inf, missing axes, timestamp regression.
- **Buffer drops:** số samples bị loại vì queue đầy.
- **Actual duration vs requested:** có đủ 10 giây sau startup không?
- **Accuracy/calibration:** flags do sensor/API cung cấp nếu phù hợp.
- **Provenance:** sensor type, source fusion, OS/device, target Hz, mount/frame.

### 20.1. Kotlin function tính số đo quality từ timestamp

~~~kotlin
import kotlin.math.abs

data class TimingQuality(
    val sampleCount: Int,
    val durationSeconds: Double,
    val effectiveHz: Double,
    val medianIntervalMs: Double,
    val maxIntervalMs: Double,
    val largeGapCount: Int
)

fun analyzeTiming(
    timestampsNs: List<Long>,
    requestedHz: Double
): TimingQuality {
    require(requestedHz > 0.0)
    require(timestampsNs.size >= 2)

    val intervalsNs = timestampsNs.zipWithNext {
        earlier, later ->
        require(later > earlier) {
            "Timestamp must strictly increase"
        }
        later - earlier
    }

    val sortedNs = intervalsNs.sorted()
    val medianNs = if (sortedNs.size % 2 == 1) {
        sortedNs[sortedNs.size / 2].toDouble()
    } else {
        val middle = sortedNs.size / 2
        (
            sortedNs[middle - 1].toDouble() +
            sortedNs[middle].toDouble()
        ) / 2.0
    }

    val durationSeconds =
        (timestampsNs.last() - timestampsNs.first()) / 1e9

    val thresholdNs = (1e9 / requestedHz) * 2.5
    val gapCount = intervalsNs.count {
        it.toDouble() > thresholdNs
    }

    return TimingQuality(
        sampleCount = timestampsNs.size,
        durationSeconds = durationSeconds,
        effectiveHz =
            (timestampsNs.size - 1) / durationSeconds,
        medianIntervalMs = medianNs / 1e6,
        maxIntervalMs =
            intervalsNs.maxOrNull()!!.toDouble() / 1e6,
        largeGapCount = gapCount
    )
}
~~~

Code là function thuần để test và minh họa: trong pipeline thật, không nên giữ cả triệu timestamps chỉ để tính thống kê; có thể tính rolling stats hoặc giữ một buffer/window có giới hạn. **Nếu `timestampNs` overflow, reset sau reboot, data bị mix từ hai captures hoặc không tăng, function phải reject** thay vì tạo ra Hz âm hoặc chia 0. Mẫu `N=1` không đủ để ước lượng Hz.

### 20.2. Đừng đo Hz bằng callback arrival

~~~text
Sampling timestamps: 20, 40, 60, 80, 100 ms
Callback arrival:    120,120,120,120,120 ms (batched)

Wrong:
    dt = arrival(i) - arrival(i-1) = 0
Right:
    dt = sampleTimestamp(i) - sampleTimestamp(i-1) = 20 ms
    effective ~50 Hz
~~~

Mục tiêu latency lại là đại lượng khác: để biết **từ sensor sample đến UI render** mất bao lâu, cần time-base tương thích và đo thêm queue/processing/render. Batching giúp tiết kiệm wakeups nhưng thường làm tăng delivery latency.

### 20.3. Quality gate do product/algorithm đặt, không tự lấy ngẫu nhiên

Ví dụ **tiêu chí ban đầu cho buổi thử nghiệm**:

| Chỉ số | Ngưỡng thử nghiệm | Hành động nếu fail |
| --- | --- | --- |
| Window length | ≥9,8 giây dữ liệu liên tục trong phiên 10 giây | Retake / mark INCOMPLETE |
| Effective Hz | 45–55 Hz khi target 50 | Mark RATE_OUT_OF_RANGE |
| Max gap | ≤60 ms | Mark GAP_DETECTED nếu vượt |
| Large gap count | 0 khi threshold 50 ms | Mark DEGRADED nếu có |
| Buffer drops | 0 | Retake đối với dataset quality-sensitive |
| Finite values | 100% | Drop invalid nhưng đánh fail/diagnose |
| Hardware available | Có accelerometer và phù hợp spec | Disable measurement |
| Frame/mount | Phù hợp fixture | Yêu cầu gắn lại |

**Các ngưỡng chỉ phục vụ bài tập**, không phải tiêu chuẩn ISO, y khoa hay công nghiệp. Nên xem sự giao thoa của criteria: `max gap≤60 ms` nhưng `large gap count=0 với threshold 50 ms` nghĩa là kỳ vọng chặt hơn max-gap 60 ms. Nếu sản phẩm thực cần thống nhất, chọn một chính sách rõ và test chính sách đó. Với mobile real-world, một phiên có thể bị OS scheduling irregularities; không nên hứa mọi thiết bị đạt 45–55Hz.

### 20.4. Effective Hz có thể che khoảng trống

Giả sử 500 samples dồn chủ yếu trong 9 giây và có gap dài 1 giây, `(N−1)/10s≈50Hz` vẫn có thể trông “gần đúng” nếu sensor phát bursts trước/sau. **Median/p95/max gap, drops và timestamp series** mới cho biết session thực sự có đều hay không.

## 21. Lọc trọng lực, smoothing và biến đổi tín hiệu

Nếu dùng accelerometer raw để tìm gia tốc do người dùng gây ra, một **bộ lọc low-pass** đơn giản có thể ước lượng gravity:

\[
\hat g_i = \alpha_i\hat g_{i-1} +
(1-\alpha_i)a_i,\quad
a_{\mathrm{linear},i}=a_i-\hat g_i
\]

với:

\[
\alpha_i=\frac{\tau}{\tau+\Delta t_i}.
\]

`τ` là time constant; `Δt_i` phải dựa trên **timestamp** (giây), không giả định mọi sample đều đúng 20ms. Đây là một mô hình high-pass/low-pass đơn giản và **không tương đương** sensor fusion chuẩn của hệ điều hành khi máy xoay nhanh.

### 21.1. Kotlin ví dụ lọc vector gravity dựa trên dt

~~~kotlin
data class Vector3(
    val x: Double,
    val y: Double,
    val z: Double
) {
    operator fun minus(other: Vector3) =
        Vector3(x - other.x, y - other.y, z - other.z)

    operator fun times(k: Double) =
        Vector3(x * k, y * k, z * k)

    operator fun plus(other: Vector3) =
        Vector3(x + other.x, y + other.y, z + other.z)
}

class GravityEstimateFilter(
    private val tauSeconds: Double = 0.5
) {
    private var lastNs: Long? = null
    private var gravity: Vector3? = null

    fun step(sample: AccelerationSample): Vector3 {
        require(tauSeconds > 0.0)

        val a = Vector3(
            sample.ax.toDouble(),
            sample.ay.toDouble(),
            sample.az.toDouble()
        )

        val previousNs = lastNs
        val previousGravity = gravity

        if (previousNs == null || previousGravity == null) {
            lastNs = sample.timestampNs
            gravity = a
            return Vector3(0.0, 0.0, 0.0)
        }

        val dt = (sample.timestampNs - previousNs) / 1e9
        require(dt > 0.0 && dt.isFinite())
        val alpha = tauSeconds / (tauSeconds + dt)

        val updated =
            previousGravity * alpha + a * (1.0 - alpha)

        lastNs = sample.timestampNs
        gravity = updated
        return a - updated
    }

    fun reset() {
        lastNs = null
        gravity = null
    }
}
~~~

Đây là **bài tập signal processing**, không phải gravity-removal đạt chất lượng phòng thí nghiệm. Khi thiết bị xoay mạnh, gravity vector trong device frame cũng đổi; bộ lọc có thể coi một phần chuyển động/rotation là linear acceleration và ngược lại. Nếu `dt` quá lớn sau background, nên **reset filter**/mark gap theo policy thay vì lặng lẽ nối hai phase.

### 21.2. Lọc tín hiệu cũng có thể làm mất sự kiện

- Low-pass làm mượt nhưng cắt thành phần nhanh.
- High-pass loại trend/gravity ước lượng nhưng cũng loại chuyển động chậm cần đo.
- Moving average gây delay; window length tăng thì latency tăng.
- Dead-zone/threshold giảm nhiễu nhưng có thể bỏ thao tác nhẹ.
- Fusion attitude có thể có lag khác raw gyro.

Không áp “smoothing 10 mẫu” cho mọi Hz: 10 mẫu ở 10Hz là 1 giây, ở 100Hz là 0,1 giây. **Thiết kế filter trong đơn vị thời gian hoặc tần số**, không chỉ đếm samples.

### 21.3. Lọc chống alias và downsampling

Nếu OS/hardware cung cấp 100Hz và app muốn xử lý 25Hz, **cần low-pass trước khi decimate** để ngăn thành phần trên Nyquist 12,5Hz alias vào dải thấp. Chỉ lấy một trong bốn mẫu mà không chống alias có thể sai. Nếu hardware đã xuất stream 25Hz với alias, filter app sau đó **không khôi phục được tín hiệu gốc**.

### 21.4. Cần calibration và validation

Sensor có bias, scale error, nonorthogonality, noise và temperature drift. Test với thiết bị đặt yên và xoay giữa các hướng chuẩn có thể phát hiện lỗi đơn vị/hệ trục cơ bản, **nhưng không thay hiệu chuẩn thiết bị đo chuẩn**. Lưu filter configuration/sensor type nếu kết quả được so sánh qua các phiên hoặc OS versions.

## 22. Gesture: phát hiện lắc mà không tạo false positives

Một ví dụ đơn giản là phát hiện các peaks của độ lớn linear acceleration:

~~~text
Input:
    linear acceleration magnitude at ~25–50Hz

Candidate shake:
    magnitude > thresholdHigh for enough duration
    then returns below thresholdLow (hysteresis)
    repeat required peaks in a bounded time window

Output:
    SHAKEN event once per gesture, with cooldown
~~~

Không dùng một mẫu `|a| > 2m/s²` rồi tuyên bố đã lắc thành công cho mọi thiết bị:

- Raw accelerometer có gravity; nghiêng máy cũng thay đổi các thành phần.
- Một va đập đơn lẻ có thể vượt threshold nhưng không phải thao tác lắc.
- Đặt điện thoại trong túi và đang đi bộ tạo tín hiệu khác cầm trên tay.
- Sample rate thấp có thể miss peak; cao nhưng noise nhiều tạo false positives.
- Cần **hysteresis**, số peaks, min duration, refractory/cooldown period và timestamp-based windows.
- Khi user quay màn hình, logic không được reset tùy ý rồi phát lặp event.
- Nếu user từ chối thu hoặc thiết bị thiếu sensor, app vẫn nên có nút thay thế.

Với ứng dụng có yêu cầu an toàn cao, detection chỉ là **gợi ý tương tác**, không thay cảm biến rung được hiệu chuẩn hoặc phép đo tuân tiêu chuẩn.

## 23. Độ trễ: sampling latency, processing latency và rendering latency

Nếu muốn UI phản hồi sau khi lắc máy trong **≤150 ms**, phải xét toàn bộ:

\[
L_{\mathrm{total}}
\approx L_{\mathrm{sample}}+
L_{\mathrm{queue}}+
L_{\mathrm{process}}+
L_{\mathrm{UI}}.
\]

| Thành phần | Ví dụ | Cách cải thiện |
| --- | --- | --- |
| Chờ mẫu kế tiếp | 20ms ở 50Hz lý tưởng | Rate đủ cao so với SLA |
| Batching/FIFO | Có thể tới 200ms khi cho phép | `maxReportLatencyUs=0` cho realtime |
| Callback queue backlog | Tăng khi xử lý DB/ML trực tiếp | Bounded handoff, worker riêng |
| Filter/window | Moving average/FFT window dài | Chọn feature/window phù hợp |
| UI state/render | Đợi frame/render | Throttle hợp lý, không tạo hàng nghìn recompositions |
| Background wake/resume | Không có deadline bảo đảm | Không hứa realtime khi OS suspend |

Đặt 100Hz **không bảo đảm** latency <150ms nếu `maxReportLatencyUs=500ms` hoặc thuật toán cần cửa sổ 1 giây. Chọn sampling dựa cả **dải tần và end-to-end latency requirement**, không chỉ “càng nhanh càng tốt”.

## 24. Lưu trữ, quyền riêng tư và dữ liệu cảm biến trong app offline-first

Motion data có thể suy luận **đi lại, nhịp sinh hoạt, thao tác cá nhân và tình trạng thiết bị** dù không chứa GPS trực tiếp. Data inventory nên ghi:

| Dữ liệu | Thu ở đâu | Giữ bao lâu/để làm gì | Privacy rule |
| --- | --- | --- | --- |
| Raw 3-axis accelerometer | Foreground capture | Tạm trong bounded buffer khi tính feature | Không thu vô hạn theo mặc định |
| Fused user acceleration | Device Motion | 10s đo và summary | Ghi rõ data source/filter/frame |
| RMS/peak/quality | On-device processor | Lưu theo phiếu nếu user xác nhận | Liên kết account đúng quyền |
| Capture metadata | Local DB | Sensor type, requested/effective Hz, gap count | Không cần raw motion log nếu summary đủ |
| Attachment/report | Room/Core Data/SQLite | Theo retention policy sản phẩm | Account scoped, encryption/threat model |
| Sync outbox | Local persistent store | Cho tới ack/recovery | Không upload nhầm account |
| Diagnostics | Crash/analytics SDK | Chỉ aggregate metrics đã duyệt | Không gửi toàn bộ motion trace |
| Backup/export | App/private destinations | Theo policy, cần xóa đúng scope | Không hứa data đã mất nếu backup còn |

### 24.1. Schema đề xuất cho một lần đo

~~~json
{
  "captureId": "CAP-F204-1",
  "draftId": "F-204",
  "accountId": "test-A",
  "source": "ANDROID_ACCELEROMETER_RAW",
  "referenceFrame": "DEVICE",
  "units": "m/s2",
  "requestedHz": 50.0,
  "effectiveHz": 49.8,
  "durationSeconds": 10.0,
  "sampleCount": 499,
  "gapCount": 0,
  "bufferDropCount": 0,
  "rmsMps2": 0.36,
  "peakMps2": 1.7,
  "filter": "GRAVITY_REMOVAL_V1",
  "quality": "PASS"
}
~~~

**Số liệu giả định**, không phải kết quả đo từ điện thoại thật. Nếu source là `ANDROID_ACCELEROMETER_RAW` nhưng `rmsMps2` tính từ kết quả **sau gravity-removal**, nên thêm field `processedSignalKind` để tránh người đọc nhầm RMS raw; ví dụ này thể hiện lý do cần **tách raw source và processed feature** trong schema sản xuất.

### 24.2. Không lưu motion raw liên tục chỉ để “có dữ liệu”

Với mục tiêu đánh giá nhanh “máy có rung bất thường không”, có thể chỉ cần RMS, peak, effective Hz, duration, quality flags và metadata filter/version, không cần upload tất cả samples. Nếu người dùng muốn export raw cho nghiên cứu:

- Giới hạn duration/size và hiển thị mục đích.
- Dùng binary/chunked storage phù hợp, không giữ hàng triệu events trong `@State`.
- Có cơ chế xóa/export/retention, encryption và user authorization.
- Không log toàn bộ samples qua crash reporting/analytics.
- Khi token hết hạn/offline, giữ work theo đúng account và chính sách.
- Nếu user không đồng ý đo, dừng sensor; app không tiếp tục thu ngầm.

### 24.3. Quyền trên Android và iOS

Accelerometer/gyroscope tiêu chuẩn trên Android **thường không cần dangerous runtime permission** chỉ để nhận raw events; nhưng giới hạn high sampling, activity recognition/step counting, background restrictions và privacy controls là chuyện khác. Trên iOS, `CMMotionManager` và các motion/fitness APIs có requirements khác nhau; các API như `CMPedometer`/`CMMotionActivityManager` yêu cầu `NSMotionUsageDescription` và authorization theo tài liệu nền tảng. **Không gộp mọi motion API thành một quy tắc cấp quyền duy nhất**.

Nếu backend nhận dữ liệu chuyển động, OS permission không thay **purpose disclosure, account authorization, retention, user controls và store privacy declarations**. SDK inference/analytics bên thứ ba cũng phải nằm trong data inventory.

## 25. Kiến trúc một session đo hoàn chỉnh

~~~mermaid
flowchart TD
    USER["User nhấn Đo rung F-204"] --> PRE["Check account, sensor availability, purpose"]
    PRE --> START["Allocate captureId; start stream at 50Hz"]
    START --> BUFFER["Timestamped bounded samples"]
    BUFFER --> QUALITY["Timing/filter validation"]
    QUALITY --> WINDOW["Compute RMS/peak/windowed features"]
    WINDOW --> STOP["Stop sensor after bounded duration"]
    STOP --> GATE{"Quality policy pass?"}
    GATE -->|"Có"| REVIEW["Review summary + source metadata"]
    GATE -->|"Không"| RETAKE["Explain and offer retake"]
    REVIEW --> SAVE["Commit report to local DB"]
    SAVE --> OUTBOX["Outbox upload when authorized"]
    OUTBOX --> SERVER["Server validates account + result"]
    RETAKE --> START
~~~

### 25.1. Phân biệt kết quả kỹ thuật và kết luận nghiệp vụ

Một phép đo có thể **đúng về mặt thu nhận mẫu** (50Hz, đủ 10s, không gap) nhưng **không đủ cơ sở kết luận máy an toàn/nguy hiểm** vì smartphone không được hiệu chuẩn cho bài toán đó. Đưa về trạng thái:

- **MeasurementQuality:** valid/incomplete/gaps/sensor unavailable.
- **FeatureResult:** RMS/peak/observed dominant frequency.
- **BusinessDecision:** “cần kiểm tra chuyên môn” theo policy hoặc không đưa ra kết luận.

Không tự gắn “Máy hỏng” khi `RMS > 0,36` từ một thiết bị cầm tay; cần protocol chuẩn và chuyên gia nếu đây là quyết định an toàn.

### 25.2. Mất mạng không phải lý do dừng thu sensor trong foreground

Một session 10s có thể chạy và tạo summary local **không có Internet**. Sau khi người dùng lưu, outbox persist operation ID/report; WorkManager/URLSession đồng bộ khi được phép. **Không gọi HTTP trong sensor callback** và không coi “đã lưu local” là “backend đã nhận”.

## 26. Kiểm thử thuần: tín hiệu và timestamp giả lập

Trước khi mang app ra thiết bị thật, một processor cần được test bằng **mẫu tổng hợp có đáp án biết trước**:

| Dữ liệu test | Bất biến phải kiểm |
| --- | --- |
| 501 timestamp đều 20ms trong 10s | `effectiveHz=50`, `medianDt=20ms`, gap=0 |
| Một gap 120ms thay cho 20ms | `largeGapCount>0`, quality flag |
| Timestamp lặp hoặc đảo | Không chia 0/đọc Hz âm; reject |
| NaN/Infinity trên một trục | Không lưu valid RMS; reject/flag |
| Sensor standing still raw | Magnitude ~gravity, không coi là vibration RMS |
| Linear acceleration là 0 | RMS/peak bằng 0 trong điều kiện test |
| Sóng 5Hz tại sample rate 50Hz | Tần số tính gần 5Hz với window phù hợp |
| Sóng 12Hz tại sample rate 20Hz | Có thể thấy alias 8Hz; test cảnh báo |
| Two capture IDs trong cùng callback queue | Không trộn data phiên A/B |
| Buffer quá nhỏ | Drop count tăng, quality không PASS |
| Clock gap do app background | Session bị phân đoạn/mark INTERRUPTED |
| Device orientation đổi giữa phép đo | Canonical frame transform hoặc quality flag |
| Fused vs raw khác unit | Processor biết sensor type, không gộp mù |

### 26.1. Kotlin JUnit test cho TimingQuality

~~~kotlin
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class TimingQualityTest {
    @Test
    fun exactlyFiftyHzForTenSeconds() {
        val timestamps = (0..500).map { index ->
            1_000_000_000L + index * 20_000_000L
        }

        val result = analyzeTiming(timestamps, 50.0)

        assertEquals(501, result.sampleCount)
        assertEquals(10.0, result.durationSeconds, 1e-9)
        assertEquals(50.0, result.effectiveHz, 1e-6)
        assertEquals(20.0, result.medianIntervalMs, 1e-6)
        assertEquals(0, result.largeGapCount)
    }

    @Test
    fun detectsGapAndDoesNotHideItInAverage() {
        val times = listOf(
            0L, 20_000_000L, 40_000_000L,
            160_000_000L, 180_000_000L
        )
        val result = analyzeTiming(times, 50.0)

        assertEquals(1, result.largeGapCount)
        assertEquals(120.0, result.maxIntervalMs, 1e-6)
    }

    @Test
    fun repeatedTimestampIsInvalid() {
        val failed = runCatching {
            analyzeTiming(
                listOf(0L, 20_000_000L, 20_000_000L),
                50.0
            )
        }.isFailure
        assertTrue(failed)
    }
}
~~~

Test này chứng minh **hàm phân tích thời gian** hoạt động trên fixtures. Nó không kiểm được phần cứng có trả đủ mẫu hay không: cần test trên máy thật với Android instrumented tests và đo năng lượng.

### 26.2. Test signal filtering

Đối với `GravityEstimateFilter` ở mục 21:

~~~text
Given:
    input raw a = (0, 0, 9.80665) m/s2
    repeated at 50 Hz while at rest
Expect:
    estimated gravity converges near constant input
    linear output near (0,0,0)

Given:
    sustained rotation or varying orientation
Expect:
    output may contain transient errors
    do not claim physically correct separation
~~~

Nếu thêm một simulated 5Hz sine wave vào trục x, có thể kiểm frequency analysis gần 5Hz sau khi xử lý đúng; nhưng cần thiết kế initial conditions/windowing/filters trước khi viết tolerance. Với anti-alias test, **so sánh với ground truth signal**, không chỉ assert FFT có peak ở đâu rồi coi là đúng.

## 27. XCTest: kiểm thử quy đổi và thống kê sample trên iOS

Dữ liệu `CMDeviceMotion.userAcceleration` đo bằng g; tách bước chuyển đổi thành hàm thuần để test:

~~~swift
import Foundation

struct SIAcceleration: Equatable {
    let x: Double
    let y: Double
    let z: Double
}

func convertUserAccelerationToSI(
    xG: Double,
    yG: Double,
    zG: Double
) -> SIAcceleration {
    let g0 = 9.80665
    return SIAcceleration(
        x: xG * g0,
        y: yG * g0,
        z: zG * g0
    )
}

func effectiveRateHz(
    timestampsSeconds: [TimeInterval]
) -> Double? {
    guard timestampsSeconds.count >= 2 else {
        return nil
    }

    for index in 1..<timestampsSeconds.count {
        guard timestampsSeconds[index] >
              timestampsSeconds[index - 1] else {
            return nil
        }
    }

    let elapsed = timestampsSeconds.last! -
        timestampsSeconds.first!
    return Double(timestampsSeconds.count - 1) / elapsed
}
~~~

~~~swift
import XCTest

final class MotionMathTests: XCTestCase {
    func testAccelerationConversion() {
        let result = convertUserAccelerationToSI(
            xG: 0.2,
            yG: 0.0,
            zG: -0.1
        )
        XCTAssertEqual(result.x, 1.96133, accuracy: 1e-6)
        XCTAssertEqual(result.y, 0.0, accuracy: 1e-6)
        XCTAssertEqual(result.z, -0.980665, accuracy: 1e-6)
    }

    func testFiftyHzTimestampSeries() {
        let times = (0...500).map { i in
            100.0 + Double(i) * 0.02
        }
        let measured = effectiveRateHz(
            timestampsSeconds: times
        )
        XCTAssertNotNil(measured)
        XCTAssertEqual(measured!, 50.0, accuracy: 1e-6)
    }

    func testRepeatedTimestampIsNotTrusted() {
        XCTAssertNil(
            effectiveRateHz(
                timestampsSeconds: [1.0, 1.02, 1.02]
            )
        )
    }
}
~~~

Đây là **bộ tính toán thuần**, không cần hardware nên chạy được trên CI. Với `CMMotionManager` callback/`OperationQueue`, dùng abstraction injected/fake motion stream và tests đo ordering, cancellation, generation, background interrupts; **đừng phụ thuộc CI simulator có motion hardware thật**.

### 27.1. Test async callbacks mà không dựa vào sleep cố định

Có thể dùng test-controlled queue/barrier, injected clock và `XCTestExpectation` với một số mẫu đã biết. Không chỉ đặt `sleep(1)` rồi assert có đúng 50 mẫu, vì OS scheduling và simulator có thể gây flaky. Một test khác trên thiết bị thật có thể đánh giá phân phối sample intervals theo tolerance/percentile đã định.

### 27.2. Đừng lấy success của XCTest math làm success thiết bị

Kết quả `50.0Hz` từ timestamps dựng bằng code chứng minh tính toán đúng; nó **không chứng minh iPhone được thử có thể cấp device motion 50Hz ổn định**, không chứng minh RMS sensor chính xác và không xác nhận consumption của pin.

## 28. Ma trận kiểm thử thực địa: sensor, OS, lifecycle và pin

| Test | Android | iOS | Kỳ vọng |
| --- | --- | --- | --- |
| Không có accelerometer/gyro | Emulator/tablet/thiết bị thiếu sensor | Availability check/simulator | Không crash, disable/fallback |
| 10Hz tilt preview | `registerListener` target 10Hz | Update interval 0,1s | UI đủ mượt, không hao pin quá mức |
| 50Hz trong 10s | SensorManager + timestamps | DeviceMotion + timestamps | Report f_eff, p95 dt, gap |
| Yêu cầu quá hardware maximum | `minDelay`/register result | Hardware update interval clamp | Report actual Hz, không tin request |
| Android 12+ high-sampling rule | Target API 31+ | Không áp cùng permission | Rate cap/exception/fallback đúng |
| Batch 200ms vs no batching | `maxReportLatencyUs` | Queue/delivery behavior | Timestamp không đổi theo callback |
| 1 giây sensor bị block | Background/OS/cpu load | Suspend/queue delay | Gap/DEGRADED; không fake data |
| Rotate portrait→landscape | Sensor axes unchanged | Frame/attitude mapping | Không đảo trục UI sai |
| Máy đứng yên mặt phẳng | Raw + gravity | Raw + gravity | Magnitude ~g, linear ~0 theo tolerance |
| Xoay nhanh | Gyro/fusion | DeviceMotion/gyro | Không nhầm drift/filter lag với acceleration thật |
| Đặt túi vs cầm tay | Representative phone | Representative iPhone | False-positive được thống kê |
| App chuyển background | Activity stop/OS limits | Scene inactive/background | Sensor stop/interrupt đúng policy |
| Start–stop–start nhanh | HandlerThread queued event | OperationQueue queued event | Không lẫn captureIds |
| Đổi tài khoản | Room/outbox A→B | Core Data/outbox A→B | Không lưu/upload A dưới B |
| Hết dung lượng khi lưu | Room/file writer | Core Data/file writer | Local failure rõ, không báo Synced |
| File raw export | SAF/user destination | File exporter | Retention/metadata/PII đúng |
| Thu trong Low Power Mode / thermal | Android power/thermal policy | Low Power/thermal policy | Quality degradation/fallback rõ |
| Motion permission dùng pedometer | ACTIVITY_RECOGNITION khi applicable | NSMotionUsageDescription/authorization | Không trộn với raw stream |
| SDK crash/analytics bật | Android merged artifact | iOS privacy manifest | Không gửi full raw movement không duyệt |

### 28.1. Benchmarks cần ghi những gì?

~~~text
Device model + OS build + target SDK / deployment target
Sensor type and vendor; raw or fused
Requested Hz, measured Hz, median/p95/max dt
Batching max latency, callback queue/thread
Capture length, window size, filter configuration
CPU and energy measurements with baseline
Screen brightness / network / thermal / battery state
Number of buffer drops, session failures, interruptions
Accuracy/source reference frame
Data retention and actual transmitted fields
~~~

Không so hai kết quả pin khi một lần màn hình sáng 100%, lần còn lại tắt, hoặc một lần có upload 4G và lần khác offline. Benchmark cần baseline, lặp lại và điều kiện có thể giải thích.

### 28.2. Tiêu chí release nên dựa trên mục đích

Với tính năng hiển thị nghiêng, mất một số mẫu có thể vô hại; với dataset tính RMS/FFT, gaps lớn có thể không chấp nhận. Không áp một quality threshold cho tất cả. Nếu muốn phân tích rung dùng để **ra quyết định an toàn thiết bị**, phải có quy trình đo bằng cảm biến được hiệu chuẩn và đánh giá chuyên môn ngoài bài học.

## 29. Case Study: FieldNotes đo rung 10 giây tại phiếu F-204

### 29.1. Dữ kiện và yêu cầu đã chốt

Nhóm phát triển giả định muốn cung cấp **thông tin hỗ trợ khảo sát**, không chứng nhận chất lượng máy móc:

~~~text
Application: FieldNotes
Account: test-A
Draft: F-204 (unsynced)
User action: "Đo rung trong 10 giây"
Relevant signal band: 0–12 Hz (giả định bài tập)
Capture: foreground, user-initiated
Desired frequency: 50 samples per second
Desired duration: 10 seconds
UI: 2 progress updates per second
Upload: after user confirms, via offline outbox
Security: only authorized account may access report
No recording while user leaves screen without policy
Not a calibrated industrial diagnosis
~~~

### 29.2. Tính toán rate trước khi viết code

- `f_signal_max=12Hz` → Nyquist cần `f_s>24Hz` trong điều kiện band-limited lý tưởng.
- `25Hz` chỉ hơn Nyquist 12,5Hz rất ít; khó có filter margin.
- `50Hz` tạo Nyquist 25Hz; có khoảng để thử nghiệm processing dải 0–12Hz.
- `100Hz` có thể thu nhiều hơn nhưng phải chứng minh tăng chất lượng để bù CPU/pin.
- Requested Android period = `1.000.000 / 50 = 20.000 µs`.
- Requested iOS interval = `1 / 50 = 0,020 s`.
- Trong 10s có **khoảng 500 samples**, nhưng nếu lấy từ đúng hai endpoints cách nhau 10s tại interval 20ms, có **501 samples** (`t=0,0.02,...,10.00`). Phải định nghĩa cách đo window để không bị off-by-one.

### 29.3. Mô phỏng một phiên đo thành công

Giả định recorder đã thu được:

| Thuộc tính | Kết quả giả định |
| --- | --- |
| `firstMonotonicTimestamp` | 42,000 s |
| `lastMonotonicTimestamp` | 52,000 s |
| `N` | 501 samples |
| `effectiveHz` | `(501−1)/10 = 50,0Hz` |
| `median Δt` | 20,0 ms |
| `p95 Δt` | 21,0 ms |
| `max Δt` | 38,0 ms |
| `gapCount` với threshold 50ms | 0 |
| `bufferDropCount` | 0 |
| `processedLinearAccelerationRms` | 0,36 m/s² |
| `processedLinearAccelerationPeak` | 1,7 m/s² |
| `quality` | PASS theo chính sách thử nghiệm |

Các giá trị **bịa đặt có chủ đích để minh họa tính toán**, không đến từ một điện thoại thật. Kết luận hợp lệ: **phiên thu dữ liệu đạt ngưỡng chất lượng được định nghĩa cho thử nghiệm**; **không được kết luận “máy móc an toàn”**.

### 29.4. Nếu chỉ nhận 25Hz trên thiết bị cũ

~~~text
Requested: 50Hz
Measured: 24.7Hz
Observed Nyquist ≈12.35Hz
Relevant signal band up to 12Hz
QA: narrow margin; cannot claim reliable frequency analysis
Action: mark RATE_OUT_OF_RANGE, no fabricated samples;
        offer supported fallback or retake/device change
~~~

Không thể sửa bằng cách **nhân đôi mỗi sample** để biến 25 thành 50Hz: nó chỉ tạo bản sao dữ liệu, không thêm thông tin tần số. Nội suy cũng không tái tạo được thành phần đã alias hoặc mất trước khi lấy mẫu.

### 29.5. Nếu ứng dụng bị background sau giây thứ 6

~~~text
CaptureId = CAP-F204-1
t=0..6s: samples collected
t=6s: app goes background, sensor stops/suspends
t=10s: timer finishes but no continuous samples for 4s
Wrong: report as valid 10-second measurement
Correct: INTERRUPTED or DEGRADED;
         preserve partial data only if policy allows
         offer resume/new capture with clear semantics
~~~

Nếu business muốn resume sau một khoảng trống, phải xác định đó là **một phép đo ngắt quãng**, không phải window liên tục cho FFT như trước. Không nối samples ở `t=6s` và `t=10s` như hai điểm cách 20ms.

### 29.6. Nếu người dùng chuyển account ngay sau đo

Session được gắn `test-A/F-204`. Khi A logout và B login, report/attachment/outbox của A **không được ghi vào B** hoặc upload dưới token B. Quality và sensor permission không thay backend authorization. Nếu account A không còn được phép dùng report, policy retention/recovery sẽ quyết định giữ hay xóa local data.

### 29.7. Acceptance criteria của tính năng

| ID | Điều kiện chấp nhận | Bằng chứng |
| --- | --- | --- |
| AC-01 | Khi chưa bấm Đo, không có sensor stream nền | Lifecycle/energy test |
| AC-02 | Device thiếu sensor: UI rõ, không fake 0 | Device availability test |
| AC-03 | 50Hz request được ghi riêng với actual Hz | Data schema/test |
| AC-04 | Timing dùng sample timestamps, không arrival | Batched replay test |
| AC-05 | Đủ 10s và không gap/drops vượt policy | TimingQuality test |
| AC-06 | Android/iOS dùng đơn vị normalized, raw/fused đúng | Unit tests |
| AC-07 | iOS userAcceleration *9,80665 khi SI | XCTest |
| AC-08 | Stop/cancel làm ngừng streams/CPU phù hợp | Lifecycle/energy |
| AC-09 | Callback từ capture A không ghi vào B | Generation race test |
| AC-10 | Activity/scene background không tạo valid giả | OS background test |
| AC-11 | Không upload raw data ngoài approved purpose | Network/SDK audit |
| AC-12 | Offline lưu report, không gọi HTTP callback | Repository/outbox test |
| AC-13 | Account B không đọc/upload report A | Security/integration test |
| AC-14 | Filter/RMS/peak có version, source và quality | Report inspection |
| AC-15 | Kết quả không được dùng làm chứng chỉ an toàn | Product copy review |

## 30. Bảng quyết định sampling rate có thể dùng trong dự án

Trước mỗi tính năng motion mới, điền những trường sau:

~~~text
SamplingDecision {
  featureId: "VIBRATION-F204"
  output: "RMS/peak + quality, not a safety diagnosis"
  relevantBandHz: [0, 12]
  chosenSource:
    android: "accelerometer raw + validated filter"
    ios: "deviceMotion.userAcceleration"
  frame: "DEVICE, mount defined"
  targetHz: 50
  targetInterval:
    androidSamplingPeriodUs: 20000
    iosSeconds: 0.020
  observationDurationSeconds: 10
  maxAllowedGapMs: 50
  dropBudget: 0
  maxBatchLatencyMs: 0
  uiUpdatesPerSecond: 2
  startStopOwner: "bounded foreground capture session"
  fallback: "unavailable/interrupt/retry"
  privacy: "local summary, optional approved sync"
  validation: "fixture tests + device benchmark"
  reviewOwner: "mobile and measurement reviewers"
}
~~~

Bảng này cố ý ghi **target** và **acceptance metrics** riêng. Nếu nhóm phát hiện dải thực cần đo tới 40Hz, rate 50Hz không còn đáp ứng Nyquist; phải **mở review lại**, không “tối ưu filter” mà giữ nguyên config vì tiện.

### 30.1. Những câu hỏi trước khi merge

1. Dải tần có từ yêu cầu vật lý/fixture hay chỉ do developer đoán?
2. Có cần raw gyro, user acceleration, rotation vector hay chỉ nghiêng?
3. Data có normalize units/frame/time base qua hai OS không?
4. Sau khi xin rate, đã đo effective Hz, gap, jitter, energy chưa?
5. Có tách signal processing khỏi UI và tránh per-sample DB writes không?
6. Thu khi nào, dừng khi nào, user cancel hay app background thì sao?
7. Data quality fail có tạo trạng thái lỗi thay vì vẫn ghi PASS không?
8. Có test bằng thiết bị không sensor/OS giới hạn rate không?
9. Có privacy/retention policy cho raw sensor traces?
10. Sản phẩm có đang dùng dữ liệu để kết luận vượt quá độ tin cậy của smartphone không?

## 31. Các sai lầm triển khai thường gặp

| Anti-pattern | Hậu quả | Cách sửa |
| --- | --- | --- |
| Yêu cầu `SENSOR_DELAY_FASTEST` cho mọi màn hình | Hao pin/CPU, không tăng giá trị nếu UI chậm | Rate theo feature, stop khi không dùng |
| Tưởng requested 50Hz là guaranteed 50Hz | Thiếu mẫu nhưng vẫn báo kết quả hợp lệ | Đo effective Hz và timing quality |
| Dùng thời gian callback thay `SensorEvent.timestamp` | Sai `dt` khi OS batching/delay | Dùng sensor timestamps |
| Chuyển nanosecond Android thành seconds iOS mà không đổi đơn vị | Tốc độ chênh 10^9 lần | Canonical time units |
| Coi `g` iOS là `m/s²` Android | Gia tốc sai khoảng 9,81 lần | Đổi `g × 9,80665` |
| So raw Android với fused iOS trực tiếp | RMS, noise và latency không tương đương | Ghi sourceKind/filter, validate |
| Coi mọi `CMDeviceMotion.rotationRate` là raw gyro | Bỏ qua bias correction của fusion | Phân biệt raw `CMGyroData` và processed |
| Coi raw accelerometer có trọng lực là rung linear | Máy đứng yên vẫn có RMS ~9,81 | Chọn linear/fused hoặc gravity filter đã test |
| UI portrait→landscape thì đổi trục sensor tùy ý | Hướng nghiêng bị sai | Transform từ device frame sang screen/world |
| Tích phân gyro không có hiệu chỉnh | Heading drift theo thời gian | Fused attitude/reference frame khi phù hợp |
| Dùng timestamp như Unix epoch | Thời gian log/sync sai | Monotonic offset + time anchor |
| Coi sample arrival == measurement time | Nhiều `dt=0` khi batch | Sensor timestamp + latency metrics |
| Lấy mẫu 20Hz để đo 12Hz | Alias/nhận tần số sai | Nyquist + margin và anti-alias |
| Tăng từ 25 lên 50Hz bằng cách copy sample | Tạo dữ liệu giả, không khôi phục bandwidth | Thử sensor/thiết bị khác, đánh DEGRADED |
| Downsample bằng “lấy 1/4 mẫu” không low-pass | Aliasing khi decimate | Low-pass thích hợp trước giảm rate |
| Lọc smoothing theo N mẫu cố định ở mọi Hz | Time constant thay đổi theo rate | Filter theo seconds/frequency và dt thực |
| Mỗi callback ghi Room/Core Data ngay | Jank/writes dày, giảm pin | Bounded buffer + batch/session commit |
| Gửi mỗi sample lên server | Latency/network, tăng rò privacy | On-device features; sync summary khi cần |
| Recompose SwiftUI/Compose với 100Hz samples | Main thread quá tải | UI throttle/draw from bounded buffer |
| Không có overflow policy | Mất mẫu âm thầm/queue vô hạn | Capacity, drop count và quality gate |
| Không `unregisterListener`/`stopDeviceMotionUpdates` | Tiếp tục đo khi rời màn hình | Lifecycle ownership rõ |
| Bắt đầu sensor trong `@Composable` hoặc SwiftUI `body` | Đăng ký lặp khi render | Dedicated collector/owner |
| Tin WorkManager/BackgroundTasks đảm bảo sensor stream | Background thu không đủ, false success | OS policy, foreground bounded measurement |
| Quên captureId khi stop/start nhanh | Callback cũ lẫn vào phiên mới | Generation/epoch guard |
| Không test hardware unavailable | Crash/giá trị rỗng giả | Availability + fallback |
| Tính sample count từ `duration×Hz` rồi tự ghi | Che mất dữ liệu thực | Đếm samples đã nhận/commit |
| Một điện thoại “chạy được” coi là đúng mọi máy | Sai device rates/power/axes | Representative device matrix |
| Đo rung máy công nghiệp bằng điện thoại cầm tay rồi kết luận an toàn | Kết luận vượt độ tin cậy | Cố định mount và dùng thiết bị chuẩn nếu cần |
| Không ghi filter version/sensor source | Không tái lập kết quả | Metadata provenance trong report |
| Log raw motion traces vô hạn | Tốn bộ nhớ và rủi ro privacy | Data minimization/retention/consent |
| Logout A nhưng upload report dưới token B | Rò account/tenant | Account-scoped outbox và server authorization |
| Bỏ qua NaN/Inf/timestamp regression | RMS/FFT NaN hoặc divide zero | Validate/fail-safe |
| Batching 200ms nhưng mong cảnh báo <100ms | SLA không thể đạt | Bỏ latency hoặc đổi thiết kế |

## 32. Bài tập thực hành

### Bài A — Quy đổi tần suất

Một app cần 25Hz, 50Hz và 100Hz. Hãy tính `T_ms`, Android `samplingPeriodUs` và iOS `updateInterval` cho ba mức. Nếu developer nhập `50` vào `deviceMotionUpdateInterval` trên iOS, chuyện gì xảy ra?

### Bài B — Lấy mẫu quá chậm

Một sensor stream có tín hiệu dao động 12Hz nhưng app yêu cầu 20Hz. Tính Nyquist, nêu tần số alias lý tưởng có thể quan sát, và vì sao high-pass/low-pass trong app **sau khi thu** không khôi phục được tín hiệu thật.

### Bài C — Raw với user acceleration

Thiết bị để yên. Android `TYPE_ACCELEROMETER` có độ lớn khoảng `9,8 m/s²`; iOS `CMDeviceMotion.userAcceleration` gần 0g. Đây có phải hai sensor bị lỗi? Hãy giải thích phép đo trọng lực và hai nguồn dữ liệu khác nhau.

### Bài D — Đổi đơn vị và frame

iOS cho `userAcceleration=(0,20,−0,10,0,00) g`, Android cung cấp `linearAcceleration` m/s². Quy đổi x/y iOS sang SI. Có thể lập tức so sánh các giá trị theo trục mà không xác định mounting/orientation không?

### Bài E — Timestamp của batch

Android nhận 5 events có sensor timestamps 20,40,60,80,100ms nhưng cả năm callback đến lúc 150ms. Tính effective Hz cho 5 mẫu và giải thích vì sao dùng callback arrival time gây lỗi.

### Bài F — Tần suất UI khác capture

FieldNotes muốn thu 50Hz trong 10 giây nhưng giao diện chỉ cần progress bar 2Hz. Hãy thiết kế các lớp collector/buffer/processor/UI và số lần UI dự kiến cập nhật.

### Bài G — Chọn data source

Một tính năng chỉ cần biết máy nghiêng để hướng dẫn lắp đặt, tính năng khác cần đo rung trong dải 0–12Hz. Chọn raw/fused sensor cho từng tính năng và nêu cách xác minh sensor fusion không lọc mất dải rung.

### Bài H — Android 12+ high sampling

Ứng dụng target Android 12+ muốn 400Hz bằng `registerListener`. Quyền nào có thể liên quan? Có chắc khai báo permission sẽ có 400Hz không? Những giới hạn khác cần kiểm?

### Bài I — Batching và độ trễ

Collector yêu cầu 50Hz và `maxReportLatencyUs=200_000`, product yêu cầu cảnh báo trong 100ms. Có phù hợp không? Nếu không, đề xuất thay đổi và kế hoạch đo end-to-end latency.

### Bài J — Chất lượng phiên đo

Có `N=401` mẫu trong cửa sổ 10,00 giây và timestamp đầu/cuối đúng nhau theo cửa sổ. Tính effective Hz, so với target 50Hz, và cho biết vì sao cần thêm p95/max gap/drop count.

### Bài K — Đứt đoạn 1 giây

Một phiên 10 giây có đủ samples 0–6s, sau đó app background 1 giây và thu tiếp 7–10s. Có được nối dữ liệu rồi tính FFT như một stream đều 10 giây không? Đề xuất quality state và UX.

### Bài L — Android lifecycle

Một composable đăng ký `SensorEventListener` trong body; khi chuyển route và quay lại, có ba listeners đồng thời. Sửa ownership bằng lifecycle/coroutine/HandlerThread và nói rõ dừng khi nào.

### Bài M — SwiftUI/OperationQueue

Một `CMMotionManager` được tạo mới mỗi lần SwiftUI View render và callback 100Hz trực tiếp sửa `@State`. Điều gì sai? Hãy đề xuất injected manager, serial processing queue và throttled MainActor update.

### Bài N — Không có gyro

Một Android tablet chỉ có accelerometer. Có thể vẫn cung cấp mức nghiêng nào? Có nên giả lập đầy đủ tốc độ xoay 3D chỉ từ accelerometer? Nêu cách trình bày limited capabilities.

### Bài O — Lọc gravity

Với `τ=0,5s` và `dt=0,02s`, tính `α=τ/(τ+dt)` xấp xỉ. Bộ lọc sẽ phản ứng nhanh hay chậm với thay đổi trọng lực đột ngột? Nếu muốn theo dõi nghiêng nhanh, có nên tin filter này không?

### Bài P — Dữ liệu và riêng tư

Một app thu raw accelerometer liên tục cả ngày, upload mọi mẫu và gắn account ID, dù chỉ cần tính “lắc máy để xác nhận”. Hãy đề xuất giảm dữ liệu, thời gian thu, số lần callback, nơi xử lý, retention và phản hồi khi user tắt feature.

### Bài Q — Account switch

User A đo rung cho phiếu F-204, lưu local PENDING rồi logout. User B login, worker tiếp tục upload. Làm thế nào để tránh gửi report A bằng token B? Phân biệt permission sensor và quyền truy cập backend.

### Bài R — So sánh số liệu

Máy Android A có raw RMS `9,9m/s²` khi nằm yên; iPhone B có user acceleration RMS `0,05g` khi nằm yên. Có thể kết luận B “rung ít hơn 198 lần” không? Nêu cách chuẩn hóa source, gravity, frame và validation.

<details>
<summary>Gợi ý tự đối chiếu</summary>

- **A:** 25Hz→40ms/40.000µs/0,04s; 50Hz→20ms/20.000µs/0,02s; 100Hz→10ms/10.000µs/0,01s. Nhập 50 ở iOS có nghĩa **50 giây**, không phải 50Hz.
- **B:** Nyquist `20/2=10Hz`, 12Hz alias lý tưởng thành 8Hz. Alias đã xuất hiện trong số liệu, filter hậu kỳ không cứu được.
- **C:** Android raw có gravity; iOS userAcceleration là estimated non-gravity component. Không so trực tiếp.
- **D:** `x≈1,96133 m/s²`, `y≈−0,980665 m/s²`, `z=0`. Cần xác định/transform frame trước so từng trục.
- **E:** 5 mẫu cách 20ms trong 80ms → `(5−1)/0,08=50Hz`. Arrival time bằng nhau không phản ánh sampling.
- **F:** Collector 50Hz → bounded buffer/processor; UI mỗi 0,5s → khoảng 20 updates trong 10s, không cần 500 redraws.
- **G:** Tilt dùng gravity/attitude; vibration dùng raw/linear acceleration đã kiểm bandwidth/fusion và filter. Benchmark trên thiết bị thật.
- **H:** `HIGH_SAMPLING_RATE_SENSORS` và rate policy. Không bảo đảm 400Hz: sensor hardware, OS privacy, rate limit, queue/thermal vẫn có thể chặn.
- **I:** Batching có thể trễ 200ms, đã vượt 100ms. Dùng near-immediate delivery, processing nhanh, đo timestamp→UI latency.
- **J:** `f_eff=(401−1)/10=40Hz`, dưới target 50; p95/max gap và drops cho biết phân phối và lỗ hổng.
- **K:** Không coi là stream đều. `INTERRUPTED/DEGRADED`, tách windows hoặc cho retake; không tự chèn mẫu ảo.
- **L:** Register một lần ở owner, unsubscribe ở stop/dispose; không tạo listener trong body. Guard generation khi start lại.
- **M:** Apple khuyên một manager có owner; callback queue không phải MainActor. Throttle summary sang UI và stop đúng lifecycle.
- **N:** Có thể dùng gravity estimate/tilt khi thích hợp; gyro dynamics không thể tái tạo tin cậy chỉ từ accel.
- **O:** `α≈0,9615`; estimate gravity đổi chậm tương đối, có lag khi orientation đổi. Dùng fused attitude nếu cần phản hồi nhanh hơn.
- **P:** Chỉ bật khi user gesture, thu bounded duration, tính features on-device, lưu/upload summary cần thiết, giảm raw/retention.
- **Q:** Outbox có account/tenant + captureId, session epoch guard, server authorizes ownership; OS permission không thay quyền B với F-204 của A.
- **R:** Raw RMS chứa gravity, fused user acceleration đã lọc, units khác; không có tỷ lệ 198 lần hợp lệ khi chưa cùng quantity/calibration/frame.

</details>

## 33. Checklist kỹ thuật trước phát hành

**Mục đích và chọn sensor**

- [ ] Có định nghĩa đại lượng cần đo, dải tần và thời gian quan sát.
- [ ] Chọn raw accelerometer, gyro, gravity, linear acceleration hay fused attitude có lý do.
- [ ] Biết đơn vị Android/iOS, sensor frame và canonical conversion.
- [ ] Có fallback khi hardware sensor thiếu hoặc không đáp ứng rate.
- [ ] Không dùng motion sensor để đưa ra kết luận y tế/an toàn không được hiệu chuẩn.

**Sampling và xử lý**

- [ ] Quy đổi `Hz → µs` (Android), `Hz → seconds` (iOS) đúng.
- [ ] Requested Hz và measured effective Hz được ghi riêng.
- [ ] Đo median/p95/max `Δt`, gaps, invalid samples và buffer drops.
- [ ] Sampling > 2 × bandwidth có margin hợp lý và anti-alias trước downsampling.
- [ ] Hiểu hệ quả batching/FIFO đối với delivery latency.
- [ ] Filter có time constant tính theo thời gian thực và được test.
- [ ] RMS/peak/FFT dùng đúng loại data (raw vs linear) và đúng units.
- [ ] Buffer có capacity/overflow policy; không tăng RAM vô hạn.
- [ ] UI updates được throttle, không redraw mỗi sensor event khi không cần.
- [ ] Không ghi Room/Core Data hoặc gửi network trực tiếp trong sensor callback.

**Android**

- [ ] Dùng `getDefaultSensor`, xử lý `null` và `registerListener=false`.
- [ ] Dùng `SensorEvent.timestamp` thay vì callback wall clock.
- [ ] Copy data ngay vì `SensorEvent/values` được tái sử dụng.
- [ ] Xử lý thread, `unregisterListener`, `quitSafely` và callback đến muộn.
- [ ] Test Android 12+ sensor rate limit khi target API 31+ và privacy toggles.
- [ ] Không thêm `HIGH_SAMPLING_RATE_SENSORS` nếu không thực sự cần.
- [ ] Không hứa background capture chỉ vì có WorkManager/foreground service.
- [ ] Compose lifecycle/Activity rotation và session generation được kiểm.

**iOS**

- [ ] Quản lý `CMMotionManager` ở owner được chia sẻ, không mỗi SwiftUI View.
- [ ] Kiểm `isDeviceMotionAvailable`/`isAccelerometerAvailable` trước khi dùng.
- [ ] `deviceMotionUpdateInterval` tính bằng seconds và có thể bị clamp.
- [ ] Quy đổi `CMAcceleration` từ g khi lưu vào SI.
- [ ] Xử lý callback queue, `MainActor`, cancellation và stop.
- [ ] Phân biệt raw `CMGyroData` với fusion `CMDeviceMotion`.
- [ ] Kiểm `NSMotionUsageDescription`/authorization cho các API motion & fitness cần.
- [ ] Không giả định background `CMMotionManager` stream được duy trì vô hạn.

**Kiểm thử, privacy và release**

- [ ] Unit tests cho timestamps, sampling math, unit conversion, filters, invalid/gap.
- [ ] Device tests ở nhiều sensor vendors, OS versions, Low Power và thermal states.
- [ ] Test no hardware, background interruption, rotation và capture start/stop race.
- [ ] Test effective Hz/p95/max gap và các quality gates trên datasets thật.
- [ ] Test data account isolation: user B không đọc/sync report A.
- [ ] Raw motion collection theo purpose, bounded duration và approved retention.
- [ ] Không gửi sensor traces vào SDK analytics/crash trái phạm vi.
- [ ] Dữ liệu offline chỉ sync khi auth/permissions/operation IDs hợp lệ.
- [ ] Báo cáo ghi sensor source, rate requested/actual, units, filter version và quality.
- [ ] Sản phẩm không hứa độ chính xác vượt khả năng phần cứng được thử nghiệm.

## 34. Tổng kết

- **Sensor raw và dữ liệu đã fusion không giống nhau.** Accelerometer raw có gravity; Android linear acceleration/iOS `userAcceleration` là ước lượng đã xử lý và có giới hạn riêng.
- **Đơn vị không thống nhất giữa hai hệ:** Android acceleration phổ biến là m/s²; Core Motion `CMAcceleration` là g; gyroscope thường rad/s. Hệ trục cũng phải được chuẩn hóa.
- **Sampling rate phải chọn từ dải tần tín hiệu, latency và ngân sách pin**. Chọn 50Hz cho ví dụ rung tới 12Hz là điểm khởi đầu có margin, không phải tốc độ đo được bảo đảm.
- **Nyquist `f_s>2f_max` là điều kiện lý tưởng**, không tự giải quyết aliasing, filtering, jitter hoặc đo rung bằng điện thoại cầm tay.
- **Timestamp của mẫu quan trọng hơn thời điểm callback đến.** Batching có thể dồn nhiều events vào một lần giao; dùng monotonic timestamps để tính `dt` và Hz thực.
- **Requested ≠ delivered:** luôn đo effective Hz, p95/max gaps, buffer drops và chất lượng dữ liệu trước khi công bố phép đo thành công.
- **Android SensorManager** có thread, batching/FIFO và high-sampling restrictions theo OS/target. **Apple CMMotionManager** có interval tính bằng giây, hardware clamp và manager lifecycle; không nên mở nhiều manager.
- **Không làm nặng callback hoặc UI**: copy mẫu, đưa qua buffer giới hạn, tính features trên worker, update UI theo nhịp chậm hơn, dừng sensor đúng lúc.
- **Foreground/background và account là hai ranh giới phải thiết kế rõ.** Job đồng bộ không thay quyền thu motion nền; OS sensor access không thay backend authorization.
- **Thử nghiệm quyết định chất lượng:** test dữ liệu giả để chứng minh thuật toán, test device thật để chứng minh hardware/scheduling/energy và test lifecycle để tránh callback cũ làm sai phiên đo.
- **Kết quả RMS/peak không tự là chứng nhận an toàn**. Chỉ đưa ra kết luận tương ứng với mức hiệu chuẩn, protocol và bằng chứng đo.

Một ứng dụng đọc cảm biến tốt không phải là ứng dụng **lấy được nhiều mẫu nhất**, mà là ứng dụng **chọn đủ mẫu cho mục đích, hiểu giới hạn từng mẫu, tiết kiệm tài nguyên và báo đúng mức tin cậy của dữ liệu**.

## Tài liệu tham khảo chính thức

- Android Developers — [Motion sensors](https://developer.android.com/develop/sensors-and-location/sensors/sensors_motion).
- Android Developers — [Sensors overview](https://developer.android.com/develop/sensors-and-location/sensors/sensors_overview).
- Android Developers — [SensorManager API](https://developer.android.com/reference/android/hardware/SensorManager).
- Android Developers — [SensorEvent API](https://developer.android.com/reference/android/hardware/SensorEvent).
- Android Developers — [Sensor API](https://developer.android.com/reference/android/hardware/Sensor).
- Android Developers — [SensorEventListener API](https://developer.android.com/reference/android/hardware/SensorEventListener).
- Android Developers — [Android sensor batching](https://developer.android.com/develop/sensors-and-location/sensors/sensors_overview#sensor-batching).
- Android Developers — [SensorDirectChannel API](https://developer.android.com/reference/android/hardware/SensorDirectChannel).
- Android Developers — [Activity recognition transition API](https://developer.android.com/develop/sensors-and-location/location/transitions).
- Android Developers — [App lifecycle](https://developer.android.com/guide/components/activities/activity-lifecycle).
- Android Developers — [WorkManager for persistent work](https://developer.android.com/develop/background-work/background-tasks/persistent).
- Android Developers — [Energy Profiler / Power analysis](https://developer.android.com/studio/profile/power-profiler).
- Android Developers — [Privacy and security](https://developer.android.com/privacy-and-security).
- Apple Developer — [Core Motion](https://developer.apple.com/documentation/coremotion).
- Apple Developer — [CMMotionManager](https://developer.apple.com/documentation/coremotion/cmmotionmanager).
- Apple Developer — [Getting raw accelerometer events](https://developer.apple.com/documentation/coremotion/getting-raw-accelerometer-events).
- Apple Developer — [Getting raw gyroscope events](https://developer.apple.com/documentation/coremotion/getting-raw-gyroscope-events).
- Apple Developer — [Getting processed device-motion data](https://developer.apple.com/documentation/coremotion/getting-processed-device-motion-data).
- Apple Developer — [CMAcceleration](https://developer.apple.com/documentation/coremotion/cmacceleration).
- Apple Developer — [CMDeviceMotion](https://developer.apple.com/documentation/coremotion/cmdevicemotion).
- Apple Developer — [deviceMotionUpdateInterval](https://developer.apple.com/documentation/coremotion/cmmotionmanager/devicemotionupdateinterval).
- Apple Developer — [CMPedometer](https://developer.apple.com/documentation/coremotion/cmpedometer).
- Apple Developer — [CMMotionActivityManager](https://developer.apple.com/documentation/coremotion/cmmotionactivitymanager).
- Apple Developer — [NSMotionUsageDescription](https://developer.apple.com/documentation/bundleresources/information-property-list/nsmotionusagedescription).
- Apple Developer — [BackgroundTasks](https://developer.apple.com/documentation/backgroundtasks).
- Apple Developer — [XCTest](https://developer.apple.com/documentation/xctest).
- Apple Developer — [Instruments](https://developer.apple.com/documentation/xcode/instruments).
- Apple Developer — [App privacy details](https://developer.apple.com/app-store/app-privacy-details/).
