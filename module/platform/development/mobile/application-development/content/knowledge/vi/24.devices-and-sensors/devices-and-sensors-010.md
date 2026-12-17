# Đánh giá chi phí pin và bảo vệ dữ liệu cảm biến

Điện thoại có thể cung cấp gia tốc kế, con quay hồi chuyển, từ kế, bước chân, vị trí và những tín hiệu khác để xây tính năng nhận biết chuyển động. Nhưng một đoạn mã gọi API cảm biến liên tục có thể khiến CPU thường xuyên thức dậy, duy trì bộ đệm lớn, ghi nhiều dữ liệu, truyền mạng không cần thiết và làm hao pin. Cùng lúc, **dữ liệu cảm biến vốn không có tên hay email vẫn có thể tiết lộ lịch sinh hoạt, hành trình, trạng thái sức khỏe, môi trường làm việc hoặc danh tính gián tiếp** khi được phân tích và kết hợp với các nguồn khác.

Bài thuộc chương **Thiết bị và cảm biến** của mô-đun **MOBILE_APPLICATION_DEVELOPMENT**: thiết kế, kiểm thử và phát hành ứng dụng native Android/iOS với SDK gốc, vòng đời, quyền truy cập, lưu trữ ngoại tuyến và công việc nền; đồng thời đánh giá khả năng chọn giải pháp đa nền tảng. Bài tập trung vào **đo lường có căn cứ** và **bảo vệ dữ liệu theo mục đích**, không chỉ “giảm số lần gọi callback”.

**Nguyên tắc xuyên suốt:** mỗi luồng cảm biến phải trả lời được bốn câu hỏi: *đọc để làm gì, trong bao lâu, tốn tài nguyên bao nhiêu và ai được phép giữ/xem kết quả?* Nếu chỉ cần biết một thiết bị đang di chuyển hay đứng yên, không mặc nhiên phải ghi nguyên dữ liệu 50–100 Hz cả ngày rồi upload lên server.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt các loại cảm biến: vật lý, composite/virtual, wake-up/non-wake-up, sensor hub và dịch vụ suy luận như nhận dạng hoạt động.
2. Giải thích mối liên hệ **tần suất lấy mẫu – số callback – CPU wake-up – batching – thời gian sensor hoạt động – lưu trữ – mạng – pin** và các giới hạn của từng cách tối ưu.
3. Thiết kế thí nghiệm **baseline, kịch bản, thời lượng, biến kiểm soát, lặp lại, đo độ tin cậy và báo cáo** trên Android/iPhone thật.
4. Tính sơ bộ số mẫu, dung lượng thô, dòng điện gia tăng, mAh, Wh và phần trăm dung lượng pin từ **dữ kiện được giả định rõ**, không coi ước tính là phép đo vật lý.
5. Dùng Android `SensorManager`/`SensorEventListener` và iOS `CMMotionManager` theo vòng đời; dừng cảm biến khi màn hình hoặc tác vụ không còn cần.
6. Chọn sampling rate, event-driven API, batching, duty cycle, on-device aggregation và bounded buffer theo **yêu cầu chất lượng tín hiệu** thay vì hạ tần suất tùy tiện.
7. Thiết kế data-flow bảo vệ cảm biến: tối thiểu hóa dữ liệu, tách owner/tenant, kiểm soát quyền, lọc metadata, mã hóa/lưu trữ theo chính sách, retention và xóa.
8. Xử lý hệ điều hành thu hồi quyền, thiết bị không có sensor, kết quả sai số, sensor fusion, background restrictions, hết pin/mất mạng và tiến trình bị kết thúc.
9. Viết mã mẫu Kotlin/Swift và kế hoạch kiểm thử chức năng, hiệu năng năng lượng, riêng tư và khả năng khôi phục.

## 2. Tình huống thực hành: Nhật ký công việc đo chuyển động khi người dùng kiểm tra thiết bị

Ứng dụng **Nhật ký hiện trường** có một tính năng tăng cường: khi người dùng nhấn **“Bắt đầu đo chuyển động”**, app đọc gia tốc kế trong một phiên đo ngắn, hiển thị mức dao động tương đối rồi lưu **tóm tắt** vào ghi chú để kỹ thuật viên tham khảo. Người dùng vẫn có thể ghi nhật ký bằng chữ nếu không có sensor, không cấp quyền liên quan hoặc không muốn đo. Đây **không phải thiết bị đo chẩn đoán y tế hoặc an toàn công nghiệp đã được hiệu chuẩn**.

### 2.1. Nhu cầu và ràng buộc của feature

| Thuộc tính | Giá trị minh họa | Ý nghĩa |
|---|---|---|
| Hành động khởi động | User nhấn **Bắt đầu đo** | Không tự đo khi app launch |
| Cảm biến | Accelerometer | Đọc gia tốc ba trục, không giả định có trên mọi thiết bị |
| Tần suất mong muốn | **50 Hz** trong một chế độ thử | Khoảng 20 ms/mẫu theo *requested interval*, không bảo đảm nhận đúng 50 mẫu mỗi giây |
| Thời lượng mặc định | **60 giây/phiên** | Ngừng khi hết phiên hoặc user bấm Dừng |
| Dữ liệu được lưu | Thời lượng hợp lệ, số mẫu, chỉ số tổng hợp đã định nghĩa, phiên bản thuật toán | Không lưu mọi chuỗi raw nếu không có lý do được xác nhận |
| Dữ liệu không cần cho feature | GPS, microphone, contact, ảnh camera, advertising ID | Không gọi thu thập “phụ” để suy thêm thông tin |
| Khi không có sensor | Cho phép ghi chú/nhập nhận xét thủ công | Không khóa Save |
| Khi app rời foreground | Dừng phiên hoặc tuân theo chính sách background được user biết và OS cho phép | Không “quên” listener đang chạy |
| Khi offline | Lưu summary và pending sync local | Không cần gửi raw stream để tính feature |

**Trọng tâm định lượng riêng của bài:** ngoài phiên thực tế 60 giây, ta dựng một **kịch bản tải giả định chạy 4 giờ/ngày** để tính “điều gì xảy ra nếu quên dừng cảm biến”. Không cộng dồn kết quả của phiên 60 giây với kịch bản 4 giờ như thể chúng cùng chạy trong một phép đo.

### 2.2. Vì sao bài này không chỉ là “xin quyền”

Gia tốc kế có thể được sử dụng qua Android `SensorManager` hoặc iOS Core Motion mà **không luôn có một runtime permission dialog riêng** như camera/GPS. Điều này **không có nghĩa** dữ liệu được phép thu thập vô hạn hoặc vô mục đích. Một số loại cảm biến/chức năng (như đếm bước, dữ liệu cơ thể, một số motion/fitness APIs) có yêu cầu permission, usage description hoặc hạn chế khác tùy OS/target/API. Thiết kế phải đồng thời xét:

- **Khả năng kỹ thuật:** sensor có tồn tại không, OS cho sử dụng API không, dữ liệu có đủ chất lượng không?
- **Quyền nền tảng:** có permission/usage description/authorization cần thiết cho API cụ thể không?
- **Lựa chọn trong app:** user có chủ động bắt đầu phiên đo và có thể dừng không?
- **Chính sách dữ liệu:** chỉ số nào được lưu, gửi lên server, phân tích, chia sẻ và giữ bao lâu?

Một API không bật hộp thoại quyền **không miễn trách nhiệm privacy-by-design**.

## 3. Phân loại cảm biến và chi phí vận hành

### 3.1. Không phải cảm biến nào cũng có cùng chi phí

| Tín hiệu/nguồn | Cách nhận | Vấn đề năng lượng thường gặp | Vấn đề bảo vệ dữ liệu |
|---|---|---|---|
| Gia tốc kế | `TYPE_ACCELEROMETER`, `CMMotionManager` | Sensor hoạt động, callback cao, CPU nếu xử lý mỗi mẫu | Suy ra chuyển động, hoạt động thường ngày |
| Gyroscope | `TYPE_GYROSCOPE`, gyroscope updates | Công suất sensor/processing riêng, fusion có thể tốn thêm | Dấu hiệu thao tác, tư thế và hành vi |
| Magnetometer | Magnetic-field APIs | Sampling/fusion, xử lý nhiễu | Hỗ trợ fingerprint môi trường khi kết hợp |
| Rotation vector/device motion | Sensor fusion hoặc OS-generated | Có thể dùng nhiều phần cứng và CPU/sensor hub | Tư thế/chuyển động chi tiết |
| Step counter/pedometer | Sensor tổng hợp, Core Motion pedometer | Có thể tận dụng hardware/OS aggregation thay raw | Mô hình đi lại, hoạt động và lịch trình |
| Pressure/altimeter | Sensor áp suất, `CMAltimeter` khi hỗ trợ | Thường thấp hơn stream camera, vẫn cần kiểm chứng | Suy ra thay đổi độ cao/tầng |
| GPS/vị trí | Android Location, CoreLocation | GNSS/radio/CPU và thời gian fix có thể tốn hơn; phụ thuộc điều kiện | Vị trí, tuyến đường, nhà/nơi làm |
| Camera/microphone | CameraX/AVFoundation/Audio APIs | Capture, encode, ML, I/O lớn | Ảnh mặt người, hội thoại và dữ liệu nhạy cảm |
| Bluetooth peripheral/sensor ngoài | BLE scan/connection/notifications | Radio, scan duty cycle, connection intervals, retries | Thiết bị liên kết, sức khỏe/thói quen |

**Không có một bảng “mA cố định cho mỗi sensor” dùng chung mọi máy.** Sensor chip, bộ đồng xử lý, mức lấy mẫu, driver, nhiệt độ, chế độ màn hình, tác vụ CPU và thiết kế OS làm năng lượng khác nhau. Hãy đo trên **thiết bị mục tiêu** và báo trạng thái chạy, không áp một số đo của điện thoại khác như định mức sản phẩm.

### 3.2. Physical sensor, virtual sensor và sensor fusion

Một sensor virtual có thể kết hợp gia tốc kế, con quay hồi chuyển, từ kế và thuật toán nội bộ. Nếu UI chỉ cần hướng xoay tương đối, một API device-motion/rotation-vector do OS cung cấp có thể có lợi về chất lượng/lifecycle so với tự ghép dữ liệu từ ba listener, **nhưng không tự bảo đảm tiết kiệm pin**.

Nếu nhu cầu chỉ là **đếm bước trong ngày**, một step-counter/pedometer API có thể phù hợp hơn tự lấy gia tốc kế 50 Hz liên tục để phát hiện bước; tuy nhiên:

- Cần kiểm tra sensor/service có hỗ trợ và quyền đúng API.
- Dữ liệu bước chân có thể nhạy cảm về thói quen và sức khỏe.
- Giá trị counter có thể có ngữ nghĩa theo lần khởi động/OS persistence, không suy từ một callback như “số bước mới của ngày” nếu chưa có baseline/time window.
- Không giả định tất cả thiết bị có hardware step counter hoặc dữ liệu chính xác như thiết bị y tế.

## 4. Chi phí pin gồm nhiều phần, không chỉ sensor chip

Có thể mô hình hóa tổng năng lượng của tính năng theo những hạng mục tương tác:

\[
E_{\mathrm{feature}}\approx
E_{\mathrm{sensor}}+
E_{\mathrm{CPU}}+
E_{\mathrm{wake}}+
E_{\mathrm{storage}}+
E_{\mathrm{network}}+
E_{\mathrm{UI}}+
E_{\mathrm{coordination}}
\]

Đây là **mô hình phân tích**, không phải phép tách năng lượng đo được độc lập và cộng tuyệt đối. Các thành phần có thể chồng lắp: CPU giữ hệ thống thức cũng ảnh hưởng radio, màn hình sáng thay đổi baseline, batching có thể thay cả thời gian wake và độ trễ.

### 4.1. Sensor phần cứng và tốc độ lấy mẫu

Yêu cầu tần suất cao hơn có thể làm sensor/driver và CPU hoạt động nhiều hơn. Nhưng:

- `samplingPeriodUs`/`accelerometerUpdateInterval` là **mức yêu cầu**, không phải hợp đồng chính xác từng mẫu.
- Một số thiết bị chỉ có các mức tốc độ rời rạc và OS có thể cap/throttle, đặc biệt khi background.
- Driver/hardware khác nhau làm số callback và thời gian CPU khác nhau.
- Nếu mục đích chỉ cần biết “dao động tăng/giảm” trong 1 giây, chưa chắc cần 100 Hz.
- Nếu cần phân tích dao động có thành phần tần số cao, hạ tần suất quá mức sẽ gây **aliasing** và làm sai feature.

### 4.2. CPU callback và wake-up

Giả sử một listener nhận 50 callbacks/giây và mỗi callback làm việc nặng như JSON serialization, ghi SQLite, update Compose/SwiftUI state, hay gửi HTTP. Chi phí này có thể **lớn hơn** phần cảm biến trong một số kịch bản.

Giải pháp:

- Không ghi database **mỗi mẫu** nếu chỉ cần thống kê một cửa sổ.
- Không cập nhật UI 50 lần/giây khi người dùng chỉ nhìn được xu hướng mỗi 200–500 ms.
- Tính online aggregate hoặc batch trong memory với bounded buffer.
- Dùng queue/handler/actor tách xử lý nặng khỏi UI thread, không làm nghẽn callback sensor.
- Không dùng coroutine/Task mới không giới hạn **cho từng sample** mà thiếu backpressure.

### 4.3. Wake-up sensors và batching

Android phân biệt **wake-up** và **non-wake-up sensors** theo đặc tính event delivery; một wake-up sensor có thể đánh thức SoC để đưa sự kiện, nên cần đánh giá chi phí đánh thức và chính sách màn hình tắt. `maxReportLatencyUs` cho phép **batch delivery** trong một số điều kiện nếu driver/sensor hỗ trợ FIFO; nó không nhất thiết làm **tần suất phần cứng** giảm và không phải SLA event luôn được gom đúng số giây.

Batching có thể giảm wake-ups và việc xử lý phân mảnh, nhưng có chi phí:

- Độ trễ cập nhật tăng, không phù hợp thao tác cần phản hồi tức thời.
- FIFO có giới hạn; có thể mất mẫu nếu tải kéo dài hoặc cấu hình sai.
- Không phải sensor nào hỗ trợ FIFO/batching giống nhau.
- Cần cân nhắc dữ liệu đến dồn cục và khả năng xử lý backpressure.

### 4.4. Lưu trữ và truyền mạng

Một feature chỉ cần lưu **số lần vượt ngưỡng, mức RMS hoặc thời lượng** không nên mặc định lưu/truyền toàn bộ gia tốc thô. Ghi file liên tục, flush đĩa mỗi mẫu hay upload định kỳ quá ngắn có thể tạo chi phí I/O, mã hóa, radio wake-up và dung lượng.

Giữ raw data dài ngày còn làm tăng privacy risk. **Tối ưu năng lượng và tối thiểu hóa dữ liệu thường cùng hướng**, nhưng không phải lúc nào cũng vậy: thuật toán lọc phức tạp trên thiết bị có thể tốn CPU hơn lưu một lượng ngắn rồi xử lý trong một batch. Cần đo và phân tích theo yêu cầu riêng.

### 4.5. Màn hình và UX trong thí nghiệm

Màn hình sáng, độ sáng, tần suất vẽ biểu đồ, animation và sensor visualization có thể lấn át tác động của sensor. Nếu baseline chạy nền màn hình tắt còn phiên thử mở biểu đồ 60 fps, chênh lệch pin **không thể** được gán toàn bộ cho SensorManager. Phải giữ UI/display profile giống nhau khi đo chi phí gia tăng do sampling.

## 5. Các đòn bẩy tiết kiệm năng lượng

| Đòn bẩy | Điều nên làm | Đánh đổi cần ghi nhận |
|---|---|---|
| **Chỉ chạy khi cần** | Khởi động sau action, stop đúng lifecycle/timeout | Không thu dữ liệu ngoài phiên đã định |
| **Giảm sampling rate phù hợp** | Chọn thấp nhất vẫn đạt mục tiêu chất lượng | Có thể bỏ lỡ biến động nhanh, aliasing |
| **Batching** | Nhận mẫu theo lô nếu API/hardware cho phép | Tăng độ trễ, cần FIFO/buffer |
| **Duty cycling** | Đo từng cửa sổ có kiểm soát thay vì 100% thời gian | Có thể bỏ sót sự kiện giữa các cửa sổ |
| **Event-driven APIs** | Ưu tiên step counter/activity callbacks khi phù hợp | Không tương đương raw waveform; quyền/chất lượng khác |
| **On-device aggregate** | Chỉ lưu count/RMS/summary cần thiết | Không thể dựng lại tín hiệu raw sau khi bỏ |
| **Giảm UI refresh** | Vẽ trend 2–5 lần/giây thay vì mỗi sample | Hiển thị trễ hơn |
| **Giảm I/O/network** | Gộp ghi theo batch, sync summary khi có mạng | Cần journal để tránh mất state |
| **Bounded memory** | Ring buffer/cửa sổ giới hạn | Có policy khi overflow/drop |
| **Chọn sensor phù hợp** | Không bật cả accel/gyro/GPS khi không cần | Khác chất lượng/thông tin |

**Tiết kiệm pin không được đánh đổi bằng kết luận sai nguy hiểm.** Nếu feature phục vụ bảo vệ an toàn, phát hiện té ngã hoặc cảnh báo rủi ro, sampling/latency/false negatives cần được đánh giá với chuyên gia, thử nghiệm và validation tương ứng. Không dùng một ví dụ “RMS dao động” của bài làm bằng chứng an toàn hay y tế.

### 5.1. Chọn sampling rate theo thông tin tín hiệu

Nếu tín hiệu cần phân tích có tần số quan trọng tối đa \(f_{\max}\), định lý Nyquist đòi lấy mẫu **lớn hơn hai lần** tần số thành phần để biểu diễn lý tưởng, và thực tế cần chống aliasing, filter, margin, đặc tính sensor, jitter.

Ví dụ một feature chỉ theo dõi xu hướng 1–3 Hz có thể **thử** 10–25 Hz thay vì 100 Hz, nhưng đó là **giả thuyết thí nghiệm** chứ không phải khuyến cáo chắc chắn đủ. Nếu cần phát hiện rung động 40 Hz, lấy mẫu 25 Hz không đáp ứng yêu cầu; phải thiết kế lại feature và chấp nhận chi phí hoặc dùng thiết bị đo phù hợp.

### 5.2. Duty cycle không đồng nghĩa mọi năng lượng giảm tuyến tính

Một phiên thu trong 15 giây rồi nghỉ 45 giây có nominal duty cycle:

\[
d = \frac{15}{15+45}=0{,}25=25\%.
\]

Nếu sensor/CPU thực sự ngủ trong 45 giây, chi phí **phần hoạt động gia tăng** có thể giảm so với chạy liên tục. Nhưng startup/fusion warm-up, lost events, CPU wake-ups, job scheduling, storage flush và UI vẫn có chi phí. **Không nhân 25% vào mọi phần tổng năng lượng** nếu chưa đo.

### 5.3. Tập trung vào tính cần thiết, không vào “đo được bao nhiêu Hz”

Một bài toán có hai cấu hình cùng độ chính xác gần nhau:

- A: accelerometer 100 Hz, ghi raw 24 giờ, upload mỗi phút.
- B: accelerometer 25 Hz chỉ khi user mở phiên 60 giây, tính summary local, upload khi user lưu.

Cấu hình B thường có mô hình tài nguyên nhẹ hơn theo thiết kế, **nhưng** vẫn cần A/B test chất lượng thuật toán và năng lượng thực trước khi chọn. Nếu nghiệp vụ cần ghi lại tín hiệu từng giây để tái dựng sự kiện, B có thể không đủ.

## 6. Bài toán định lượng: mẫu, lưu trữ và hao pin

**Toàn bộ dữ kiện trong mục này là giả định để luyện tính**, không phải kết quả đo từ Android, iPhone hay một thiết bị có thật. Mỗi phép tính có đơn vị và các điều kiện riêng. Không dùng các số ước tính này để cam kết thời lượng pin thương mại.

### 6.1. Đếm số mẫu ở 50 Hz

Một sensor nhận trung bình \(f=50\) mẫu/giây trong \(t=60\) giây:

\[
N=f\times t=50\times60=\boxed{3\,000\ \text{mẫu}}.
\]

Nếu phiên chỉ chạy đúng 60 giây, số mẫu thực **có thể ít hoặc nhiều hơn** do jitter, drop, pause, sensor FIFO và driver. Test phải dùng timestamp/event count quan sát được; công thức trên là **số nominal**.

Nếu một lỗi lifecycle làm sensor chạy **4 giờ/ngày**:

\[
t = 4\times3\,600 = 14\,400\ \text{giây}
\]
\[
N=50\times14\,400=\boxed{720\,000\ \text{mẫu/ngày/sensor}}.
\]

Chạy 50 Hz không có nghĩa thiết bị cung cấp một mẫu mới chính xác mỗi 20 ms. Cần đo các khoảng `delta(timestamp)` và số missed samples trên thiết bị.

### 6.2. Dung lượng raw sensor log

Giả sử lưu mỗi sample gia tốc gồm:

- `timestamp`: một số nguyên 64-bit (**8 byte**).
- `x`, `y`, `z`: ba float32 (**3 × 4 = 12 byte**).
- Tổng payload **20 byte/sample**, **chưa** tính header, block alignment, index, nén, mã hóa, cấu trúc DB và metadata.

\[
B = N\times20.
\]

| Thời lượng | Số mẫu ở 50 Hz | Payload một sensor | Payload hai sensor cùng định dạng |
|---|---:|---:|---:|
| 60 giây | 3.000 | 60.000 B ≈ **60 kB** | 120.000 B ≈ 120 kB |
| 1 giờ | 180.000 | 3.600.000 B = **3,6 MB** | 7,2 MB |
| 4 giờ/ngày | 720.000 | 14.400.000 B = **14,4 MB** | 28,8 MB |
| 30 ngày, mỗi ngày 4 giờ | 21.600.000 | **432 MB** | **864 MB** |

Ở đây **MB thập phân = 1.000.000 byte**. Một sensor trong 4 giờ tương đương khoảng **13,73 MiB** với \(1\ \text{MiB}=1.048.576\) byte. Hai sensor trong 4 giờ khoảng **27,47 MiB**. Trong hệ thống thật, lưu JSON có thể nhiều hơn hẳn 20 byte/sample; nén binary có thể thấp hơn; không lấy dung lượng bảng làm cam kết bộ nhớ thực.

**Bài học privacy:** thu raw 4 giờ/ngày × 30 ngày tạo ra một tập tín hiệu có thể phân tích lại hoạt động theo thời gian. Nếu mục tiêu chỉ cần summary cho một ghi chú, việc giữ 432 MB/sensor/tháng làm tăng cả **chi phí lưu trữ** lẫn **rủi ro suy luận** không cần thiết.

### 6.3. So với bản tóm tắt mỗi phút

Giả sử sau mỗi phút, app lưu **một record 100 byte** gồm thời lượng, số mẫu, chỉ số tổng hợp và metadata kỹ thuật cần thiết. Trong 4 giờ:

\[
4\times60=240\ \text{records},\qquad
240\times100=\boxed{24\,000\ \text{byte}}.
\]

So với **14.400.000 byte raw một sensor**, tỷ lệ payload minh họa là:

\[
\frac{14\,400\,000}{24\,000}=\boxed{600\ \text{lần}}.
\]

**Điều kiện so sánh:** summary 100 B/phút ở ví dụ **không thể tái tạo** chính xác raw waveform 50 Hz. Kích thước record chỉ giả định, chưa tính DB overhead và encryption. Chỉ chọn aggregate khi nhu cầu phân tích/an toàn/kiểm toán **cho phép bỏ raw**. Nếu thật sự cần raw 60 giây để chẩn đoán, có thể giữ ngắn hạn có kiểm soát thay vì ghi suốt ngày.

### 6.4. Ước tính mAh và Wh từ một phép đo giả định

Giả sử **trên cùng thiết bị và cùng điều kiện** ở một thí nghiệm đối chứng đã quy đổi được **dòng điện trung bình**:

| Cấu hình | Dòng điện trung bình giả định |
|---|---:|
| Baseline: app mở, cùng độ sáng/network, không đọc sensor | **18 mA** |
| Feature: app tương tự nhưng đọc gia tốc 50 Hz + xử lý mẫu | **42 mA** |
| Chi phí gia tăng quan sát theo giả định | **24 mA** |

Với sensor chạy 4 giờ:

\[
\Delta Q = (42-18)\ \mathrm{mA}\times4\ \mathrm{h}
 = \boxed{96\ \mathrm{mAh}}.
\]

Giả sử pin có **dung lượng danh định 4.000 mAh**, tỷ lệ so dung lượng danh định:

\[
\frac{96}{4\,000}\times100\% = \boxed{2{,}4\%}.
\]

Với điện áp danh định 3,85 V **chỉ để quy đổi gần đúng**:

\[
\Delta E \approx 0{,}096\ \mathrm{Ah}\times3{,}85\ \mathrm{V}
=\boxed{0{,}3696\ \mathrm{Wh}}.
\]

**Đây không phải dự báo “pin tụt chính xác 2,4 điểm phần trăm”.** Dung lượng danh định khác dung lượng khả dụng theo tuổi pin, nhiệt độ, điện áp, tải, power management và trạng thái hệ thống. Mức mA cũng không thực sự cố định theo thời gian. Nếu công cụ chỉ cho **relative energy score** hoặc estimated impact, không tự đổi sang mAh bằng cách lấy score làm dòng điện.

### 6.5. Chi phí nominal của một phiên 60 giây

Dùng cùng giả định \(\Delta I =24\ \mathrm{mA}\), trong 1 phút:

\[
\Delta Q_{60s}=24\ \mathrm{mA}\times\frac{1}{60}\ \mathrm{h}
=\boxed{0{,}4\ \mathrm{mAh}}.
\]

Tỷ lệ với 4.000 mAh danh định là **0,01%**, năng lượng tương đương khoảng **0,00154 Wh** nếu vẫn lấy 3,85 V. Đây là **ngoại suy tuyến tính rất thô**: startup, sampling warm-up, cache, radio, màn hình và đo ở thời gian ngắn có thể làm sai số tương đối lớn. Hãy ưu tiên thí nghiệm đủ dài hoặc đo bằng thiết bị chuyên dụng nếu cần báo chi phí một phiên ngắn.

### 6.6. Duty cycle 25% trong cùng kịch bản 4 giờ

Giả định app chỉ bật sensor **15 giây rồi nghỉ 45 giây**, lặp trong 4 giờ, và **dòng gia tăng 24 mA chỉ tồn tại khi sensor active**:

\[
t_{\mathrm{active}}=4\ \mathrm{h}\times0{,}25=1\ \mathrm{h}.
\]
\[
\Delta Q_{\mathrm{duty}}
=24\ \mathrm{mA}\times1\ \mathrm{h}=\boxed{24\ \mathrm{mAh}}.
\]

So với chạy liên tục (96 mAh), mô hình lý tưởng **tiết kiệm 72 mAh/ngày**, tương đương **1,8% dung lượng 4.000 mAh danh định**. Nhưng startup/warm-up, sensor hub và phần baseline có thể khiến số đo thực khác, còn **75% thời gian không đo** có thể làm mất sự kiện quan trọng.

### 6.7. Bốn kết luận khác nhau của cùng một bảng số

1. **Số mẫu:** 60 giây 50 Hz tạo nominal 3.000 mẫu.
2. **Storage:** 4 giờ 50 Hz raw float+timestamp tạo nominal 14,4 MB/sensor nếu 20 B/mẫu.
3. **Energy:** dưới **giả định** 18/42 mA, phần gia tăng 4 giờ là 96 mAh.
4. **Giá trị sản phẩm:** không kết luận rằng 25% duty cycle “tốt hơn” khi chưa test false negative/latency của tính năng.

Không cộng \(\Delta E\) với MB hay số mẫu như chúng có đơn vị tương đương. Một sensor có số callback thấp không nhất thiết tốn ít pin hơn nếu nó làm GPU vẽ màn hình sáng lâu hơn.

## 7. Thiết kế thí nghiệm đo pin có thể so sánh

### 7.1. Phải có câu hỏi và tiêu chí chấp nhận

Ví dụ:

> “Trên thiết bị mục tiêu, tính năng đo dao động 50 Hz khi màn hình đang mở làm tăng năng lượng bao nhiêu so với cùng màn hình không bật sensor? Nếu giảm xuống 25 Hz hoặc batch callback, chỉ số phát hiện dao động và độ trễ còn đạt ngưỡng nghiệp vụ không?”

Để trả lời, thiết kế ít nhất bốn cấu hình:

| Mã | Sensor | Callback/batching | Mục đích |
|---|---|---|---|
| **EXP-B0** | Tắt | Không có | Baseline của cùng UI, cùng screen brightness |
| **EXP-S50** | Bật, request 50 Hz | Xử lý mẫu tối giản | Đo chi phí sensor + callback |
| **EXP-S25** | Bật, request 25 Hz | Cùng thuật toán/feature | Kiểm tra đánh đổi lấy mẫu và chất lượng |
| **EXP-BATCH** | Bật, request 50 Hz | Batch nếu hardware/API hỗ trợ | Đo wake-up, độ trễ và drop so với S50 |
| **EXP-AGG** | Bật theo cấu hình chọn | Chỉ aggregate, không ghi raw | Đo tác động CPU/storage/network |

Các cấu hình dùng **cùng tập tình huống/chuyển động có kiểm soát**, không so một lần người dùng ngồi yên với một lần họ chạy. Nếu feature phụ thuộc tư thế/động tác, dùng jig/robot/test rig được phép hoặc ít nhất protocol thao tác lặp lại; ghi mức biến thiên.

### 7.2. Kiểm soát biến gây nhiễu

| Biến | Cách kiểm soát/ghi lại |
|---|---|
| Thiết bị và tình trạng pin | Cùng model/thiết bị, dung lượng/tình trạng pin được ghi, không trộn pin cũ với mới |
| Nhiệt độ | Thử trong điều kiện ổn định, ghi nhiệt độ nếu có; tránh thermal throttling |
| Độ sáng & màn hình | Giữ cùng độ sáng, refresh/UI state, màn hình bật/tắt nhất quán |
| Network/radio | Cùng Wi-Fi/mobile/offline, không upload raw trong một kịch bản nhưng không ở kịch bản khác nếu chưa cô lập biến |
| Ứng dụng nền | Giảm thay đổi không liên quan, ghi update/backup/download gây nhiễu |
| CPU/thermal warm-up | Warm-up trước khi đo, phân tích các giai đoạn |
| Sensor availability/rate thực | Ghi sensor type, vendor, reported minDelay/FIFO, event timestamps |
| Vòng đời app | Cùng foreground/background state, không xem background time như foreground |
| Vị trí/động tác | Kịch bản chuyển động lặp lại, gắn nhãn ground truth |
| Charging | Không dùng mức % khi đang sạc để suy năng lượng tiêu hao mà không có phương pháp đo rõ |
| Phiên bản | Ghi app build, target SDK, Android/iOS version, sensor firmware nếu biết |

### 7.3. Lặp lại, randomize và so cặp

Một thí nghiệm tốt không đo một lần rồi kết luận. Nên:

1. Chạy baseline và biến thể trong **điều kiện gần tương đương**.
2. Đổi thứ tự A/B ở các lượt để hạn chế drift nhiệt/pin.
3. Đo đủ lâu để vượt độ phân giải của công cụ.
4. Bỏ hoặc gắn nhãn lượt có sự kiện ngoại lai (OS update, thông báo, cuộc gọi) theo quy tắc đặt trước.
5. Báo **mức phân tán**, số lần chạy, không chỉ một giá trị trung bình.
6. Giữ dấu vết build/config/test run, không gộp kết quả của nhiều thiết bị khác nhau thành “mA chung”.

### 7.4. Ví dụ năm phép đo **giả lập**

| Lượt | Baseline giả định | Sensor 50 Hz giả định | Chênh lệch |
|---|---:|---:|---:|
| 1 | 18 mA | 39 mA | 21 mA |
| 2 | 17 mA | 40 mA | 23 mA |
| 3 | 20 mA | 45 mA | 25 mA |
| 4 | 18 mA | 42 mA | 24 mA |
| 5 | 19 mA | 46 mA | 27 mA |
| **Trung bình** | **18,4 mA** | **42,4 mA** | **24,0 mA** |

Chênh lệch trung vị **24 mA**, độ lệch chuẩn mẫu của năm chênh lệch khoảng **2,24 mA**. Mục đích là minh họa phép đo theo cặp và mức phân tán; **đây không phải dữ liệu thu thập thực tế** và số lượt nhỏ chưa đủ để cam kết hiệu quả pin qua mọi máy.

### 7.5. Quyết định tối ưu phải xét cả năng lượng và chất lượng

Một cấu hình chỉ được chọn khi:

- Tiêu chí chính xác/false positives/false negatives đạt ngưỡng **đặt trước**.
- Độ trễ báo kết quả phù hợp UX/safety requirement.
- Tăng năng lượng so baseline ở mức chấp nhận cho thời lượng thực tế.
- RAM, dung lượng local, số callback, drop rate nằm trong giới hạn.
- Không mở rộng thu thập hoặc retention vượt mục đích.
- Trạng thái app rời foreground/không có sensor/OS permission bị thu hồi đã có lối an toàn.

**Không chọn** cấu hình “mA thấp nhất” nếu nó chỉ báo động sau khi sự kiện đã qua hoặc bỏ phần lớn dữ liệu cần để phân tích đúng.

## 8. Công cụ quan sát trên Android và iOS

### 8.1. Android

- **Android Studio Profiler**: quan sát CPU, memory, execution/callback hotspots; giao diện/công cụ năng lượng có thể khác theo phiên bản Studio/OS.
- **Perfetto/system trace**: phân tích main thread, scheduler, wakelocks và những vùng hoạt động CPU phù hợp; phải gắn marker cho khoảng feature on/off.
- **ADB `dumpsys batterystats`** hoặc các công cụ phân tích batterystats: cung cấp thống kê OS có phạm vi/độ chính xác và quyền truy cập phụ thuộc phiên bản; **không nhất thiết là dòng mA riêng của sensor**.
- **`dumpsys sensorservice`** khi môi trường cho phép: có thể xem sensor registrations/cấu hình hiện hành để tìm listener bị quên unregister; output/quyền truy cập thay đổi theo OS.
- **External power monitor** trong phòng thí nghiệm: khi cần số mA/Wh đáng tin, kết hợp điện áp/dòng và cách cô lập nguồn, thiết bị theo hướng dẫn an toàn.

Một vài lệnh chẩn đoán **để người học tham khảo trên test device** (không phải lệnh cần chạy khi viết bài):

```bash
adb shell dumpsys sensorservice
adb shell dumpsys batterystats
adb shell dumpsys power
```

Không mặc định các lệnh trả toàn bộ field trên thiết bị retail, không dùng tùy chọn reset battery stats hoặc thay đổi cấu hình điện thoại người khác nếu chưa có quyền. Việc chạy `dumpsys` **không tự kiểm chứng** câu hỏi năng lượng; nó chỉ là một nguồn bằng chứng.

### 8.2. iOS

- **Xcode Instruments – Energy Log/energy-related instruments** (tùy phiên bản Xcode/iOS): cho tín hiệu/ước tính hoạt động năng lượng, hữu ích để so sánh cấu hình. Chỉ số có thể là **mức tương đối**, không phải ampe kế.
- **Time Profiler và system tracing**: tìm chi phí CPU khi callback Core Motion/đọc dữ liệu và cập nhật SwiftUI.
- **OSLog signposts/instrumentation**: đánh dấu bắt đầu/kết thúc phiên, số mẫu, tác vụ aggregate để gắn hành vi với khoảng quan sát.
- **Thông tin energy diagnostics/Organizer/MetricKit** nếu có và phù hợp phạm vi phiên bản: xem xu hướng ứng dụng trong sử dụng thực, nhưng không suy thành mA nếu metric không cung cấp điều đó.
- **Thiết bị đo ngoài** khi thật sự cần công suất vật lý tuyệt đối và lab có quy trình phù hợp.

Simulator hữu ích cho logic, màn hình, state và unit tests, **không dùng làm nguồn chân lý cho pin/sensor timing trên iPhone thật**. Cần kiểm tra trên ít nhất một thiết bị vật lý của mỗi nền tảng được hỗ trợ khi đưa ra kết luận năng lượng.

### 8.3. Giới hạn phép đo dựa trên phần trăm pin

Đo “pin từ 79% xuống 78% trong 5 phút” là một thước đo **rất thô**: fuel gauge làm tròn, nhiệt độ và tải nền có thể lớn hơn chênh lệch do sensor. Không chuyển một bước 1% thành mA chính xác. Nếu không có công cụ tốt, có thể ghi kết quả **định tính/giới hạn** và đánh dấu chưa đủ bằng chứng, thay vì bịa độ chính xác.

## 9. Android: dùng SensorManager theo nhu cầu và vòng đời

### 9.1. Lấy sensor an toàn

Android `SensorManager.getDefaultSensor(type)` có thể trả `null`. Không đăng ký cảm biến “cho chắc” ở `Application.onCreate()` rồi quên dừng. Với feature đọc gia tốc, nên:

1. User bấm **Bắt đầu đo** trong một màn hình rõ mục đích.
2. App kiểm tra cảm biến có tồn tại và đang hoạt động hợp lệ.
3. Chỉ đăng ký listener khi UI/owner cần dữ liệu.
4. Thu **cửa sổ giới hạn** theo thời gian/số mẫu.
5. Stop/unregister khi user dừng, hết phiên, owner `onStop` hoặc bị hủy.
6. Lưu một **summary** có đơn vị và version; dữ liệu raw chỉ giữ nếu có mục đích được phép.

### 9.2. Mã Kotlin mẫu: listener có start/stop

```kotlin
import android.hardware.Sensor
import android.hardware.SensorEvent
import android.hardware.SensorEventListener
import android.hardware.SensorManager

data class AccelerationFrame(
    val elapsedRealtimeNs: Long,
    val xMetersPerSecondSquared: Float,
    val yMetersPerSecondSquared: Float,
    val zMetersPerSecondSquared: Float
)

class ForegroundAccelerometerSampler(
    private val manager: SensorManager,
    private val onSample: (AccelerationFrame) -> Unit
) : SensorEventListener {
    private val sensor: Sensor? =
        manager.getDefaultSensor(Sensor.TYPE_ACCELEROMETER)
    private var active = false

    fun isAvailable(): Boolean = sensor != null

    fun start(): Boolean {
        val selected = sensor ?: return false
        if (active) return true

        // 20_000 microseconds: request nominal 50 Hz.
        // 2_000_000 microseconds: batch delivery hint if supported.
        val registered = manager.registerListener(
            this,
            selected,
            20_000,
            2_000_000
        )
        active = registered
        return registered
    }

    fun stop() {
        if (active) {
            manager.unregisterListener(this)
            active = false
        }
    }

    override fun onSensorChanged(event: SensorEvent) {
        if (!active || event.sensor.type != Sensor.TYPE_ACCELEROMETER) {
            return
        }
        if (event.values.size < 3) return

        // Đọc/copy ngay: SensorEvent và values không phải bộ nhớ
        // mà listener được giữ vô thời hạn sau callback.
        val frame = AccelerationFrame(
            elapsedRealtimeNs = event.timestamp,
            xMetersPerSecondSquared = event.values[0],
            yMetersPerSecondSquared = event.values[1],
            zMetersPerSecondSquared = event.values[2]
        )
        onSample(frame)
    }

    override fun onAccuracyChanged(
        sensor: Sensor?,
        accuracy: Int
    ) = Unit
}
```

**Cách đọc mã:**

- `TYPE_ACCELEROMETER` thường có ba trục, đơn vị **m/s²**, giá trị thông thường **bao gồm trọng lực**. Không gọi RMS gia tốc toàn phần là “mức rung động đã tách trọng lực” nếu chưa xử lý phù hợp.
- `event.timestamp` sử dụng timebase monotonic liên quan đến thời gian từ khi khởi động của Android, không phải Unix timestamp. Không đưa thẳng số nanosecond này lên API như ngày giờ UTC.
- `registerListener` ở overload này nhận `samplingPeriodUs` và `maxReportLatencyUs`. Các tham số là **yêu cầu/hint** chịu giới hạn hardware/OS, không bảo đảm giao 50 Hz hoặc dồn chính xác mỗi hai giây.
- `SensorEvent` do framework quản lý có thể được tái sử dụng; mã **copy các giá trị cần thiết** vào model, không đưa đối tượng `SensorEvent` gốc qua queue bất đồng bộ.
- `onSample` chạy theo luồng callback của listener (trong ví dụ có thể là main thread nếu đăng ký từ main mà không cung cấp handler); **phải xử lý rất nhẹ**, không query Room, ghi JSON hay update Compose 50 lần/s trong callback.
- `active` và `start/stop` phải được truy cập theo cùng owner/thread hoặc được đồng bộ hóa khi production có nhiều luồng; ví dụ không phải một class thread-safe tổng quát.

### 9.3. Quản lý lifecycle: Stop là điều kiện, không phải tối ưu tùy chọn

Ví dụ khi dùng màn hình Compose, việc user rời màn hình phải dừng sensor ngay:

```kotlin
import android.hardware.SensorManager
import androidx.compose.foundation.layout.Column
import androidx.compose.material3.Button
import androidx.compose.material3.Text
import androidx.compose.runtime.*
import androidx.compose.ui.platform.LocalLifecycleOwner
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.LifecycleEventObserver

@Composable
fun MotionMeasurementControls(
    manager: SensorManager,
    onSample: (AccelerationFrame) -> Unit
) {
    val owner = LocalLifecycleOwner.current
    val latestOnSample by rememberUpdatedState(onSample)
    val sampler = remember(manager) {
        ForegroundAccelerometerSampler(manager) { frame ->
            latestOnSample(frame)
        }
    }
    var isMeasuring by remember { mutableStateOf(false) }

    DisposableEffect(owner, sampler, isMeasuring) {
        if (!isMeasuring) {
            onDispose { sampler.stop() }
        } else {
            // Chỉ start nếu UI vẫn ở foreground đủ điều kiện.
            if (owner.lifecycle.currentState
                    .isAtLeast(Lifecycle.State.STARTED)) {
                if (!sampler.start()) isMeasuring = false
            }
            val observer = LifecycleEventObserver { _, event ->
                if (event == Lifecycle.Event.ON_STOP) {
                    sampler.stop()
                    isMeasuring = false
                }
            }
            owner.lifecycle.addObserver(observer)
            onDispose {
                owner.lifecycle.removeObserver(observer)
                sampler.stop()
            }
        }
    }

    Column {
        Text(if (isMeasuring) "Đang đo" else "Không đo")
        Button(onClick = { isMeasuring = !isMeasuring }) {
            Text(if (isMeasuring) "Dừng" else "Bắt đầu đo")
        }
    }
}
```

**Mã Compose là ví dụ nối vòng đời**, chưa có bộ đếm 60 giây, thiếu thông báo riêng cho trạng thái sensor không tồn tại và chưa có bounded buffer/Room. `isMeasuring` sử dụng `remember` chứ không `rememberSaveable` để **không tự khởi động phiên đo sau process death**. UI production nên cho biết “Không có cảm biến khả dụng”, hẹn **timeout 60 giây theo monotonic clock** và có một owner/service được thiết kế rõ nếu nghiệp vụ thực sự cần hoạt động ngoài màn hình.

Với Activity/Fragment cổ điển, có thể gọi `start()` khi feature được user kích hoạt trong thời điểm phù hợp và `stop()` tại `onStop()`/khi kết thúc. Không chỉ unregister ở `onDestroy()`: hệ điều hành có thể giữ Activity/Fragment ở trạng thái stopped một thời gian dài mà không destroy.

### 9.4. Gộp mẫu và tách UI khỏi callback

Một ví dụ **thống kê cấp cửa sổ**:

```kotlin
import kotlin.math.sqrt

data class AccelerationSummary(
    val sampleCount: Long,
    val rmsMagnitudeMps2: Double,
    val algorithmVersion: Int = 1
)

class AccelerationWindow {
    private var count = 0L
    private var squaredMagnitudeSum = 0.0

    // Chỉ gọi từ một consumer thread/actor có ownership rõ.
    fun add(frame: AccelerationFrame) {
        val x = frame.xMetersPerSecondSquared.toDouble()
        val y = frame.yMetersPerSecondSquared.toDouble()
        val z = frame.zMetersPerSecondSquared.toDouble()
        squaredMagnitudeSum += x * x + y * y + z * z
        count++
    }

    fun snapshot(): AccelerationSummary =
        AccelerationSummary(
            sampleCount = count,
            rmsMagnitudeMps2 = if (count == 0L) 0.0
                else sqrt(squaredMagnitudeSum / count)
        )

    fun clear() {
        count = 0L
        squaredMagnitudeSum = 0.0
    }
}
```

Với gia tốc kế thông thường, **RMS magnitude bao gồm trọng lực**, nên một điện thoại đứng yên vẫn cho giá trị quanh 9,81 m/s² khi sensor lý tưởng, **không phải độ rung động bằng 0**. Nếu mục tiêu là đánh giá rung động, phải định nghĩa rõ cách loại gravity/low-frequency, cảm biến linear acceleration phù hợp, hiệu chuẩn, độ nhiễu và unit tests. Ví dụ chỉ dạy cách **giữ summary thay vì raw**.

**Không chia sẻ một `AccelerationWindow` không thread-safe giữa callback và UI.** Hãy chuyển mẫu sang một bounded channel/serial executor; khi queue đầy, ghi số mẫu bị drop và chọn chính sách (bỏ cũ, dừng phiên hoặc báo thiếu dữ liệu), không để bộ nhớ tăng không giới hạn. UI có thể quan sát summary mỗi 250–500 ms thay vì mỗi 20 ms.

### 9.5. Batching Android: kiểm tra khả năng, không đoán

Một sensor có thể quảng bá:

- `minDelay` hoặc các thuộc tính liên quan tốc độ cập nhật.
- `fifoMaxEventCount` và `fifoReservedEventCount` để hiểu FIFO/batching support.
- `isWakeUpSensor()` cho đặc tính wake-up (với API có hỗ trợ).

Trước khi bật batching, ghi lại thông số sensor và đo **thời gian thực nhận các sự kiện**, số mẫu, độ trễ và pin. Nếu FIFO không có hoặc OS xử lý khác, đặt `maxReportLatencyUs` lớn **không tự tạo** mức tiết kiệm như giả định. Khi cần lấy dữ liệu đang batch, API `flush(listener)` có semantics và callback riêng; không gọi flush liên tục cho mỗi frame vì làm mất lợi ích batching.

### 9.6. Quyền Android cho các loại cảm biến khác

Không gom tất cả sensors vào cùng một permission. Gia tốc kế cơ bản có thể không đòi runtime permission chuyên biệt, nhưng các API bước chân/hoạt động có thể đòi `ACTIVITY_RECOGNITION` (ví dụ trên Android 10/API 29+ theo điều kiện); body/health sensors có hệ quyền và hạn chế riêng. Trên những phiên bản Android hiện đại, tốc độ lấy mẫu các cảm biến chuyển động có thể bị giới hạn vì quyền riêng tư; nếu dự án có nhu cầu sampling rất cao, cần kiểm tra quyền/giới hạn như `HIGH_SAMPLING_RATE_SENSORS` và target SDK theo tài liệu platform.

**Không xin permission hoạt động/thân thể chỉ vì feature đang đọc accelerometer** nếu API đó không cần; ngược lại, không giả định step counter/body sensors có cùng quyền như accelerometer. Khi thiếu quyền, giữ chức năng ghi chú và hiển thị “Không thể tự đo” cùng đường nhập tay.

### 9.7. Một listener không phải background service

Đăng ký SensorEventListener trong Activity không bảo đảm ứng dụng được phép thu thập không giới hạn sau khi rời foreground. Nếu có yêu cầu background thực, phải thiết kế theo **use case, OS restrictions, chính sách foreground service/background execution, quyền và sự đồng ý/khả năng dừng rõ ràng**. Không tạo một foreground service vĩnh viễn chỉ để né lifecycle nếu tính năng chỉ là phiên 60 giây người dùng mở màn hình.

Việc SensorManager trả registration success **không chứng minh** luồng sẽ tiếp tục qua process death, screen off, Doze hay OEM policy. Một phép đo nền là yêu cầu sản phẩm và privacy khác, cần thí nghiệm riêng.

## 10. iOS: dùng Core Motion đúng lifecycle và đơn vị

Core Motion cung cấp nhiều nguồn khác nhau như gia tốc kế, con quay hồi chuyển, dữ liệu motion tổng hợp, pedometer và altimeter khi thiết bị hỗ trợ. Một app cần bắt đầu và dừng đúng API, xử lý các callback từ queue không phải main, kiểm soát số mẫu và **không nhầm đơn vị** khi so với Android.

### 10.1. Gia tốc kế iOS dùng đơn vị g

Đây là khác biệt dễ làm hỏng kết quả liên nền tảng:

| Nguồn | Giá trị trục | Đơn vị thường gặp |
|---|---|---|
| Android `Sensor.TYPE_ACCELEROMETER` | `SensorEvent.values[0..2]` | **m/s²** |
| iOS `CMMotionManager.accelerometerData.acceleration` | `CMAcceleration.x/y/z` | **g** (bội số gia tốc trọng trường chuẩn) |
| iOS `CMDeviceMotion.userAcceleration` | gia tốc đã tách thành phần trọng lực theo fusion model | **g** |
| iOS `CMDeviceMotion.rotationRate` | tốc độ quay | **rad/s** |

Để so gia tốc trên hai nền tảng theo cùng hệ đơn vị:

\[
a_{\mathrm{m/s^2}}\approx a_g\times9{,}80665.
\]

Đây là hằng số chuyển đổi **standard gravity** để thống nhất đơn vị, không phải một phép hiệu chuẩn đo thực tế trên từng thiết bị. Hai thiết bị có bias, noise, orientation và filter khác nhau; chỉ nhân 9,80665 **không chứng minh** dữ liệu tương đương.

### 10.2. Swift: một phiên đọc có stop rõ ràng

```swift
import Foundation
import CoreMotion

struct MotionSample: Sendable {
    let secondsSinceBoot: TimeInterval
    let xMetersPerSecondSquared: Double
    let yMetersPerSecondSquared: Double
    let zMetersPerSecondSquared: Double
}

final class ForegroundMotionCapture {
    private let motion = CMMotionManager()
    private let deliveryQueue: OperationQueue = {
        let queue = OperationQueue()
        queue.name = "note.motion.capture"
        queue.maxConcurrentOperationCount = 1
        return queue
    }()

    var isAvailable: Bool {
        motion.isAccelerometerAvailable
    }

    // Consumer phải thread-safe và rất nhẹ. Không cập nhật SwiftUI
    // hoặc ghi database trực tiếp trong callback của OperationQueue.
    func start(
        onSample: @escaping @Sendable (MotionSample) -> Void
    ) -> Bool {
        guard isAvailable else { return false }
        if motion.isAccelerometerActive { return true }

        motion.accelerometerUpdateInterval = 1.0 / 50.0
        motion.startAccelerometerUpdates(to: deliveryQueue) {
            data, error in
            guard error == nil, let data else { return }
            let standardGravity = 9.80665
            let a = data.acceleration
            let sample = MotionSample(
                secondsSinceBoot: data.timestamp,
                xMetersPerSecondSquared: a.x * standardGravity,
                yMetersPerSecondSquared: a.y * standardGravity,
                zMetersPerSecondSquared: a.z * standardGravity
            )
            onSample(sample)
        }
        return motion.isAccelerometerActive
    }

    func stop() {
        motion.stopAccelerometerUpdates()
    }
}
```

**Giải thích:**

- `accelerometerUpdateInterval=1.0/50.0` là **khoảng thời gian đề nghị**; event rate đo được có thể khác.
- `MotionSample.secondsSinceBoot` là thời gian monotonic tương đối của Core Motion, **không phải UTC**; Android timestamp là nanoseconds với timebase của Android. Không so trực tiếp hai số timestamp từ hai điện thoại.
- Cơ chế callback chạy trên `OperationQueue`, không phải main; một collector có lock/actor/serial queue hoặc ring buffer phải sở hữu dữ liệu. Đừng tạo unbounded `Task { @MainActor ... }` cho mọi sample.
- `start()` chưa tự tạo timeout; caller phải dừng sau 60 giây hoặc khi view/session không còn hợp lệ.
- Sau `stop()` có thể còn callback đã được xếp hàng. Một sản phẩm thật cần **session ID/active-generation guard** ở consumer để bỏ event đến muộn, nhất là khi người dùng chuyển tài khoản.
- Ví dụ không có store/network, chưa được chạy/đo năng lượng trong tài liệu.

### 10.3. SwiftUI và vòng đời

Với SwiftUI, một `ObservableObject`/model chủ sở hữu phiên có thể tạo `ForegroundMotionCapture` khi user nhấn Bắt đầu, gọi `stop()` khi user bấm Dừng, khi hết thời lượng và khi view rời foreground phù hợp. Việc gắn đơn thuần `.task { start() }` khi màn hình xuất hiện **không tôn trọng lựa chọn user** nếu app tự bắt đầu sampling mọi lần màn hình hiện.

Nếu task xử lý mẫu kéo dài trên background queue, không để nó giữ `View`/model đã hết vòng đời; phân tách **raw short-lived stream** khỏi **summary đã commit**. Có thể thiết kế:

```text
User Start -> SessionID + start(CoreMotion) -> serial bounded processor
          -> UI summary at most every 250 ms
          -> On Stop / session deadline / view exit: stop updates
          -> finalize aggregate -> persist summary if user confirms

Late callback with old SessionID -> ignored
Process restart -> session not auto-resumed unless product requires
```

Đừng mặc định iOS sẽ giữ Core Motion callback liên tục qua suspended/terminated app. Thu thập chạy nền là một bài toán OS, quyền, pin và sản phẩm **khác** với phép đo foreground 60 giây.

### 10.4. Pedometer thay raw stream khi phù hợp

Nếu mục tiêu chỉ là tổng bước theo khoảng thời gian, `CMPedometer` và các API motion/fitness có thể tránh phải tự phân tích gia tốc raw hàng giờ. Tuy nhiên cần:

- Kiểm tra `CMPedometer.isStepCountingAvailable()` và API khả dụng.
- Cung cấp usage description phù hợp như `NSMotionUsageDescription` khi SDK yêu cầu cho việc truy cập motion/fitness.
- Xử lý authorization denial/restricted theo cơ chế API và Settings; không gọi kết quả `nil` là “0 bước”.
- Định nghĩa khung thời gian, timezone/đếm qua ngày, người dùng đổi thiết bị và dữ liệu chưa đầy đủ.
- Không ngầm đồng bộ dữ liệu bước chân lên backend nếu tính năng chỉ cần hiển thị local.

**Không coi Core Motion pedometer là HealthKit.** Nếu sản phẩm dùng HealthKit, các kiểu dữ liệu sức khỏe có hệ quyền và chính sách riêng, không được tự suy rằng motion permission cấp quyền đọc mọi health record. Tính năng theo dõi sức khỏe đòi hỏi đánh giá privacy, tính đúng và rủi ro cao hơn ví dụ Nhật ký.

### 10.5. Khi bị từ chối hoặc thiếu khả năng

Một API cảm biến không khả dụng có thể do **không có hardware, không đủ quyền, không có dữ liệu, thiết bị bận, hạn chế platform hoặc lỗi xử lý**. UI nên phân biệt nguyên nhân khi xác định được:

| Tình trạng | Phản hồi |
|---|---|
| Không có accelerometer | “Thiết bị này không hỗ trợ đo chuyển động”; cho nhập nhận xét |
| API motion cần quyền nhưng user denied | “Không thể dùng đo tự động lúc này”; không lặp prompt, có fallback |
| Dữ liệu về quá ít | “Phiên đo chưa đủ mẫu đáng tin”; không ghi summary số 0 giả |
| User rời màn hình | Dừng stream; giữ draft ghi chú đã lưu |
| App bị hệ thống kết thúc | Không coi phiên 60 giây đã hoàn tất; khôi phục state theo policy |
| Sensor bị noise/saturation | Báo chất lượng tín hiệu, không đưa kết quả như đã xác thực |

## 11. Quản lý mẫu, thời gian và độ chính xác đo

### 11.1. Requested sampling rate khác actual sampling rate

Từ timestamp monotonic của các sample theo một sensor, có thể tính:

\[
\Delta t_i = t_i-t_{i-1},\qquad
f_{\mathrm{observed}}\approx
\frac{N-1}{t_{\mathrm{last}}-t_{\mathrm{first}}}.
\]

Điều kiện: ít nhất hai mẫu, các timestamp theo **cùng timebase**, đơn vị \(\Delta t\) đổi đúng ra giây. Nếu 3.001 mẫu trải trong đúng 60 giây theo timestamp, observed rate xấp xỉ **50 Hz**, dù callback giao theo lô. Phép này đo **trung bình trong khoảng**, không chứng minh mọi khoảng đều đều.

Nên ghi thêm:

- Min/median/p95 khoảng cách giữa **sensor timestamps**.
- Số khoảng trống trên một ngưỡng đặt trước.
- Số sample trùng timestamp, reorder hoặc không hợp lệ.
- Thời gian trễ từ event timestamp đến lúc callback được xử lý (có đồng bộ đúng clock).
- Số sample bị drop vì overflow/cancellation.
- Sensor accuracy/calibration metadata khi API cung cấp.

**Không dùng thời gian nhận callback thay sensor timestamp** để suy tốc độ lấy mẫu khi có batching. Mười sự kiện giao cùng lúc có thể đại diện cho 10 mẫu đo trải trong một khoảng trước đó.

### 11.2. Khi nào dữ liệu cảm biến không đáng tin

| Vấn đề | Hậu quả | Cách xử lý |
|---|---|---|
| Aliasing do sampling thấp | Biến động nhanh xuất hiện sai tần số | Thiết kế low-pass/anti-aliasing và sampling đủ |
| Noise/bias/drift | Sai chỉ số tổng hợp và suy luận | Calibration/test với tín hiệu chuẩn |
| Trọng lực trong accelerometer | RMS không bằng độ rung động thuần | Tách gravity thích hợp, kiểm chứng thuật toán |
| Khác hệ trục/định hướng thiết bị | X/Y/Z đổi nghĩa khi cầm máy khác | Định nghĩa coordinate frame/transform |
| Sensor hub/FIFO trễ | Callback đến dồn cục | Dựa vào timestamp, hạn mức buffer |
| Drop samples | Summary có thể sai | Theo dõi coverage, quality flag |
| Timestamp wall clock thay đổi | Sai thời lượng/tốc độ | Dùng monotonic clock cho phép đo |
| Device nóng hoặc throttling | Sampling và CPU behavior thay | Ghi điều kiện, phân tích riêng |
| Tín hiệu bị spoof/thiết bị bị tác động | Dữ liệu không đáng tin | Không xem sensor là bằng chứng xác thực không thể giả |

### 11.3. Không so gia tốc giữa Android/iOS khi thiếu chuẩn hóa

Cùng một chuyển động, Android đưa `m/s²` và iOS `g` theo API. Ngay cả khi đổi đơn vị, kết quả còn phụ thuộc:

- Orientation/coordinate conventions.
- Có chứa gravity hay dùng user acceleration.
- Filtering và sample interpolation khác nhau.
- Khác hardware/calibration và mức requested rate.
- Trường hợp thiết bị được đeo/cầm khác tư thế.

Một test đa nền tảng phải nói rõ **sensor type, units, coordinate frame, algorithm version, sampling/coverage và ground truth** trước khi so RMS/dự đoán. “Android hiện 9,8, iPhone hiện 1,0” có thể là **cùng độ lớn trọng lực ở hai đơn vị khác nhau**, không phải lỗi sensor.

## 12. Mô hình threat: dữ liệu chuyển động có thể tiết lộ gì?

### 12.1. Raw motion không vô hại chỉ vì không phải ảnh/GPS

| Dữ liệu | Điều có thể suy ra trong một số điều kiện | Rủi ro |
|---|---|---|
| Chuỗi gia tốc/gyro liên tục | Nhịp vận động, thao tác, giai đoạn đứng/ngồi/đi | Phân tích thói quen không được user mong đợi |
| Pattern bước chân | Tần suất di chuyển, lịch sinh hoạt, yếu tố dấu vết nhận diện gián tiếp | Profiling và tái nhận dạng khi kết hợp |
| Kết hợp chuyển động với timestamps | Khoảng giờ làm việc/nghỉ ngơi, các lần di chuyển | Theo dõi lịch cá nhân |
| Áp suất và thay đổi độ cao | Chuyển tầng/độ cao tương đối | Suy vị trí nội bộ trong một số bối cảnh |
| Chuyển động + GPS/Wi‑Fi/BLE | Hành trình, điểm dừng, môi trường | Tăng mạnh khả năng nhận dạng/vị trí |
| Chuyển động + dữ liệu sức khỏe | Hoạt động thể chất, thay đổi chức năng vận động | Rủi ro riêng tư/sức khỏe cao |
| Tín hiệu gần sensor/thiết bị công nghiệp | Nhận biết môi trường/thiết bị đang sử dụng | Lộ thông tin hoạt động nơi làm việc |

Không khẳng định **mọi mẫu accelerometer tự xác định được danh tính**. Rủi ro phụ thuộc độ dài, nhãn thời gian, thuật toán, khả năng liên kết và dữ liệu phụ. Nhưng **bảo vệ từ lúc thiết kế** vẫn cần thiết: độ chính xác/chi tiết và thời gian thu càng lớn, khả năng suy luận ngoài mục đích có thể tăng.

### 12.2. Đối tượng và điểm rò rỉ

```mermaid
flowchart LR
    SENSOR["Sensor hardware / OS"] --> SDK["Android/iOS SDK"]
    SDK --> BUF["In-memory bounded buffer"]
    BUF --> AGG["On-device summary"]
    AGG --> DB["App-private local DB"]
    DB --> OUT["Pending outbox / network"]
    OUT --> API["Backend / authorized viewers"]
    SDK -. "Không mặc định" .-> RAW["Raw sensor stream"]
    RAW -. "Chỉ nếu có mục đích" .-> TEMP["Encrypted temporary storage"]
    TEMP -. "TTL / owner / delete" .-> CLEAN["Cleanup"]
    DB --> LOG["Telemetry redacted"]
```

Mỗi mũi tên là một **điểm cần quyết định**. Mục tiêu chính của Nhật ký là sensor → summary → note; **raw stream và backend không bắt buộc** nếu summary chỉ cần xem trên thiết bị.

### 12.3. Các attacker/risks nên cân nhắc

- Ứng dụng/SDK phụ được tích hợp nhưng thu dữ liệu quá mức.
- Bug lộ raw stream qua logs, crash dump hoặc analytics.
- File tạm/cache được backup/chia sẻ trái chính sách.
- Callback nền sau khi user đã bấm Dừng hoặc đổi account.
- Backend role/tenant check sai khiến người dùng B đọc summary của A.
- Thiết bị đã bị compromise làm tăng rủi ro dữ liệu local.
- Người có quyền xem một summary dùng nó để suy ra thời gian/địa điểm làm việc ngoài mục đích công bố.
- Tấn công replay/fake sensor events khiến kết quả sai — sensor không phải nguồn chứng cứ chống giả mạo tuyệt đối.

Thiết kế bảo vệ phải dựa trên **mục đích, bên nhận, thời gian lưu, khả năng liên kết với danh tính và mức hậu quả**, không chỉ dựa vào nhãn “raw” hay “aggregate”.

## 13. Thiết kế riêng tư theo vòng đời dữ liệu cảm biến

### 13.1. Tối thiểu hóa từ điểm thu

Với tính năng “Đo chuyển động 60 giây”:

1. Chỉ bắt đầu khi user **chọn rõ tính năng**.
2. Chỉ đăng ký accelerometer; không tự bật GPS, BLE, gyroscope, microphone hoặc camera nếu thuật toán không cần.
3. Thực hiện **online aggregation** trên thiết bị nếu có thể.
4. Dừng sensor ngay khi phiên kết thúc/rời ngữ cảnh phù hợp.
5. Nếu user xác nhận Lưu, ghi summary có schema/version/quality; **không lưu raw mặc định**.
6. Chỉ đồng bộ summary nếu mục đích của tính năng yêu cầu và backend đã có auth/retention đúng.
7. Cho user xem và xóa kết quả theo chính sách; không giấu việc thu dữ liệu cảm biến.

**Không giả định dữ liệu đã tổng hợp là vô danh.** Một chỉ số “RMS theo phút” kèm note ID, account ID và thời gian chính xác vẫn có thể tiết lộ hoạt động và được liên kết với người cụ thể.

### 13.2. Một chính sách retention minh họa

| Loại dữ liệu | Lưu ở đâu | Thời gian đề xuất **riêng cho bài tập** | Điều kiện xóa |
|---|---|---|---|
| Raw event trong phiên đang đo | Bounded memory ring buffer | Tối đa cửa sổ phiên **60 giây** | Stop/session timeout/cancel |
| Raw phục vụ debug được user chủ động chấp thuận | File app-private riêng, bảo vệ theo scope | Ví dụ **không quá 24 giờ** trong test lab; production cần policy riêng | TTL, user delete, logout, hết mục đích |
| Summary đã được user xác nhận | DB app-private gắn note ID/account | Theo thời hạn giữ ghi chú hoặc chính sách sản phẩm đã công bố | Note delete/retention/account delete |
| Pending summary chưa có server ACK | Outbox bền vững | Cho đến khi ACK/giải quyết hoặc xử lý retention đặc biệt | Không xóa chỉ vì “đã cũ” nếu còn pending |
| Dữ liệu telemetry chất lượng kỹ thuật | Số liệu tổng hợp, hạn chế định danh | TTL tối thiểu phục vụ vận hành | TTL/policy giám sát |
| Bản trên backend nếu tính năng cần sync | Server partition theo tenant/role | Theo hợp đồng, quyền và retention | Backend deletion/retention workflow |

Các con số 60 giây/24 giờ ở đây là **ví dụ để luyện thiết kế**, không phải giới hạn pháp lý hoặc tiêu chuẩn bảo mật mặc định cho mọi loại dữ liệu cảm biến. Một ứng dụng sức khỏe hoặc theo dõi người lao động cần xem xét hệ quả và yêu cầu khác; không sao chép retention của bài tập vào production mà không review.

### 13.3. “User bấm Dừng” nên có nghĩa gì?

Trên màn hình hiện trường:

- **Dừng đo:** ngừng sensor callbacks và hoàn tất/loại buffer theo chính sách.
- **Hủy phiên:** không commit summary, xóa dữ liệu tạm thuộc phiên; giữ ghi chú văn bản đã lưu.
- **Lưu kết quả:** user thấy metric/giải thích đơn vị/quality và xác nhận gắn vào note.
- **Xóa kết quả đã lưu:** xóa summary theo owner và tạo operation xóa trên backend nếu đã đồng bộ, thay vì chỉ ẩn UI.

Đừng đổi “Dừng đo” thành “ngừng hiển thị nhưng vẫn đo âm thầm”. Nếu tính năng có thu thập nền khác, cần UI/chính sách và cơ chế dừng rõ ràng, phù hợp platform requirements.

### 13.4. Data flow nên có gate theo purpose và owner

```text
User intent (sessionId, accountScope, purpose)
    |
    v
Capability/permission/hardware check
    |
    v
Foreground SensorManager / CMMotionManager
    |
    v
Bounded collector (in-memory, raw short-lived)
    |
    +--> quality checks: count/timing/drop/units
    |
    v
Window aggregation (algorithmVersion, declared units)
    |
    v
User confirmation if result is attached to note
    |
    v
Local database transaction: summary + pending operation
    |
    +--> user can delete/replace, record stays owner-scoped
    |
    v
Optional backend ACK (only if purpose requires sync)
```

Một thao tác **chỉ hiển thị tạm trên màn hình** có thể kết thúc trước bước lưu. Không nên ghi summary vào telemetry/remote analytics trước khi user quyết định lưu nếu chính sách tính năng không nêu điều đó.

## 14. Quyền, consent và phân quyền truy cập

### 14.1. Permission hệ điều hành không thay cho lựa chọn nghiệp vụ

Gia tốc kế trên nhiều thiết bị Android có thể không mở runtime prompt; iOS một số motion APIs cũng có hành vi quyền riêng theo API. Điều này không biến **sự im lặng của OS** thành “user đồng ý cho app giám sát chuyển động 24 giờ”.

Thiết kế giao diện nên ghi:

> “Đo chuyển động trong khoảng 60 giây bằng cảm biến trên điện thoại. Kết quả chỉ là chỉ số tham khảo; ứng dụng không ghi âm hoặc thu vị trí. Chỉ lưu tóm tắt vào ghi chú nếu bạn chọn Lưu. Bạn có thể dừng bất cứ lúc nào.”

Điều kiện là mô tả **đúng với implementation thực**. Nếu app vẫn lưu raw hoặc gửi summary cho backend/analytics, phải nói rõ đúng mục đích, không dùng lời mô tả “chỉ trên máy” sai sự thật.

### 14.2. Tách ba tầng quyết định

| Tầng | Câu hỏi | Ví dụ |
|---|---|---|
| OS/API authorization | Có được gọi sensor API cụ thể không? | Step counter/motion fitness có thể đòi permission hoặc usage description |
| In-app user intent | Có muốn đo **phiên này** không? | Bấm Bắt đầu/Dừng |
| Processing/sharing choice | Có muốn lưu/gửi **kết quả này** không? | Xác nhận gắn summary vào CV-042 |

Không bật sensor trong background vì user từng cấp permission cho pedometer. Không dùng summary vốn để đo “dao động thiết bị” nhằm suy sức khỏe hoặc chấm điểm hiệu suất nhân viên mà chưa có mục đích/quyền xử lý thích hợp.

### 14.3. Kiểm tra account/session generation

Giả sử user A bắt đầu đo, sau đó logout và B login. Một callback/Task xử lý mẫu từ session A đến muộn không được gắn summary vào ghi chú B.

Định danh cần kiểm tra:

```text
SensorSession {
  sessionId: opaque-unique
  accountScope: opaque-A
  sessionGeneration: 17
  noteId: CV-042
  startedAtMonotonic: ...
  purpose: "one-shot vibration summary"
  state: ACTIVE / STOPPED / CANCELLED / FINALIZED
}
```

Khi finalize, repository **kiểm tra sessionId/accountScope/generation/noteId** trong transaction. Nếu account không còn active hoặc user đã hủy, bỏ dữ liệu của session và dọn buffer/file tạm. Một callback late/old session không được gọi **start()** cho một màn hình khác vì sensor permission còn granted.

### 14.4. Server phải kiểm tra quyền riêng, không tin client

Nếu summary được đồng bộ:

- Backend kiểm tra token thuộc account/tenant được phép và noteId owner.
- Không cho B fetch raw/summary của A qua thay đổi request ID.
- Kiểm tra operation ID/idempotency, revision và policy trạng thái note.
- Chỉ lưu metric được schema hỗ trợ, không nhận raw payload không có contract/size limit.
- Có delete/retention và audit phù hợp cho dữ liệu đã lưu.

Tính năng có thể chạy **hoàn toàn local** nếu sản phẩm không cần sync; **đừng thêm server transmission** chỉ vì module đã có networking layer.

## 15. Lưu trữ, mã hóa, backup và xóa dữ liệu cảm biến

### 15.1. Mỗi storage class có mức bảo đảm riêng

| Trường hợp | Android | iOS | Lưu ý |
|---|---|---|---|
| Buffer thô đang xử lý | RAM/bounded queue | RAM/serial queue | Dọn khi stop/cancel |
| File debug thô tạm, có lý do | App-private cache/staging với TTL | App-private Caches/tmp với cleanup | OS có thể xóa; không dùng làm dữ liệu duy nhất đã cam kết |
| Summary cần giữ offline | Room/SQLite, app-private files khi cần | SwiftData/Core Data/SQLite, Application Support | Bền vững theo chính sách, owner-scoped |
| Pending summary chưa ACK | DB outbox | Persistent outbox | Không bỏ chỉ vì background scheduler kết thúc |
| Key/token | Keystore-backed approach theo threat model | Keychain/File Protection theo threat model | Không hardcode key cùng file raw |
| Dữ liệu không nên backup | Cấu hình backup phù hợp | File/URL backup exclusion phù hợp | Backup và restore policy phải đồng bộ với DB/key |

Sandbox OS là một ranh giới hữu ích, **không bảo đảm** chống root/jailbreak, backup/snapshot, log ngoài app hoặc dữ liệu đã được chia sẻ. Với dữ liệu nhạy cảm hơn, cần đánh giá mã hóa tại rest/in transit, quyền truy cập khi thiết bị khóa, vòng đời khóa và threat model thực tế.

### 15.2. Hạn chế bản sao dữ liệu thô

Một mẫu raw có thể vô tình tồn tại ở:

- Bộ đệm của sensor adapter.
- Bản sao chuyển giữa threads/actors.
- File staging trước khi aggregate.
- Debug file và crash report attachment.
- Telemetry/analytics events.
- Database “thử nghiệm tạm”.
- Export, share sheet, bản sao của ứng dụng khác.
- Backup hoặc server staging nếu từng upload.

**“Không ghi raw vào bảng chính” chưa đủ** nếu app vẫn đẩy mỗi frame vào Logcat/OSLog hoặc event analytics. Kiểm tra data flow **từ sensor đến mọi sink**, không chỉ schema cuối.

### 15.3. Quy tắc xóa phải xét active reader/worker

Một raw debug file có TTL 24 giờ nhưng vẫn được một phép xuất báo cáo mà user chủ động chạy có thể cần chờ **active lease** kết thúc rồi mới dọn. Ngược lại, một upload summary chưa có ACK **không trở thành disposable cache** chỉ vì mtime quá cũ.

Luồng dọn có thể gồm:

1. Xác định owner, sessionId, loại file, retention.
2. Kiểm tra active leases, pending operations và state.
3. Đánh dấu eligible/deleting có điều kiện để tránh reader mới.
4. Xóa file/local row theo policy, ghi journal để có thể retry khi process death.
5. Với backend, gửi deletion command khi cần và phân biệt local deletion với server ACK.

Không hứa “đã xóa vật lý mọi bản sao trên flash/cloud” sau một lệnh `delete()`. Flash wear-leveling, snapshots và backup làm **xóa theo đường dẫn** không đồng nghĩa byte đã được ghi đè. Một mô hình crypto-erasure chỉ đúng với các giả định khóa và bản sao plaintext được kiểm soát.

### 15.4. Backup/restore và khóa mã hóa

Nếu DB summary được backup nhưng key mã hóa không được restore, app có thể không đọc được. Nếu DB được restore nhưng raw debug file cố ý exclude, manifest không được trỏ tới một file đã mất rồi crash. Reconciliation phải xử lý **mất file**, **khóa không còn**, **dữ liệu phiên cũ** và **account bị logout**.

Đối với summary đã gửi server, khôi phục từ backend phải qua auth/quyền hiện hành và revision; không tự ghép dữ liệu A vào user B vì local account ID trùng chuỗi hiển thị.

## 16. An toàn với dữ liệu nhạy cảm và analytics

### 16.1. Những gì nên và không nên log

| Có thể ghi nếu thật sự cần và policy cho phép | Tránh ghi log/crash analytics thô |
|---|---|
| Sensor type và availability (giảm định danh) | Raw 3-axis samples liên tục |
| Requested/actual rate, sample count | GPS/camera/microphone không liên quan |
| Drop count, processing latency histogram | Nội dung ghi chú/ảnh/âm thanh riêng tư |
| Aggregate duration và tình trạng quality | Full account email/định danh thiết bị có thể liên kết |
| Feature session result code (không gắn PII) | Access token, refresh token, signed URL |
| Trạng thái listener registered/unregistered | File path chứa tên/tài liệu người dùng |

Ngay cả `sampleCount` cộng với thời điểm bắt đầu/kết thúc chính xác và một stable device ID cũng có thể trở thành dữ liệu nhạy cảm về lịch làm việc. Giảm độ phân giải thời gian, rút thời hạn và giới hạn access theo nhu cầu thực.

### 16.2. Tổng hợp không mặc nhiên là anonymization

Một RMS 60 giây, số bước mỗi giờ hoặc nhãn “đang đi lại” vẫn có thể liên quan cá nhân nếu lưu theo note ID/account và timestamp. Không gọi dữ liệu “anonymous” chỉ vì đã bỏ raw x/y/z. Nếu cần xử lý phân tích đám đông, phải có mô hình privacy phù hợp; **không dùng thuật ngữ differential privacy** khi chưa triển khai và kiểm chứng cơ chế với tham số bảo vệ thực sự.

### 16.3. Dữ liệu bước chân và sức khỏe cần thận trọng hơn

Cảm biến hoạt động có thể bị dùng để suy thói quen vận động hoặc trạng thái sức khỏe, dù ban đầu feature chỉ đếm bước. Hãy giới hạn:

- Mục đích hiển thị hoặc user-selected note.
- Đối tượng được xem (người dùng/đơn vị quản lý).
- Khoảng thời gian được giữ và granularity.
- Tính cần thiết của upload, backup, export.
- Quy trình thu hồi quyền/xóa dữ liệu.
- Các yêu cầu health/privacy bổ sung khi thực sự khai thác dữ liệu sức khỏe.

Không biến demo “đánh giá rung động” thành một **bộ chẩn đoán bệnh**, **theo dõi nhân viên** hoặc **thiết bị báo nguy** chỉ bằng một classifier chưa được validate.

## 17. Kiểm thử định lượng bằng hàm thuần Kotlin và Swift

Trước khi kết nối SensorManager/Core Motion, nên tách phép tính nominal thành hàm thuần. Bằng cách đó, người học có thể kiểm tra **đơn vị** và điều kiện thí nghiệm mà không cần hardware.

### 17.1. Kotlin: số mẫu, byte và mAh

```kotlin
data class SensorLoadEstimate(
    val nominalSamples: Long,
    val payloadBytes: Long,
    val incrementalMilliampHours: Double
)

fun estimateSensorLoad(
    samplingHz: Int,
    durationSeconds: Long,
    bytesPerSample: Int,
    extraMilliampere: Double
): SensorLoadEstimate {
    require(samplingHz > 0)
    require(durationSeconds >= 0L)
    require(bytesPerSample > 0)
    require(extraMilliampere >= 0.0 && extraMilliampere.isFinite())

    val samples = Math.multiplyExact(
        samplingHz.toLong(), durationSeconds
    )
    val bytes = Math.multiplyExact(
        samples, bytesPerSample.toLong()
    )
    val hours = durationSeconds / 3600.0
    return SensorLoadEstimate(
        nominalSamples = samples,
        payloadBytes = bytes,
        incrementalMilliampHours = extraMilliampere * hours
    )
}
```

Đây là **công thức giả định tốc độ không đổi**. Nếu thiết bị thực nhận 43,6 Hz hoặc mất sample, phải dùng event count/timestamp quan sát thay cho `samplingHz * duration`. Nếu `extraMilliampere` là ước tính từ profiler score không có đơn vị mA, **không được** truyền thẳng vào hàm.

```kotlin
import org.junit.Assert.assertEquals
import org.junit.Test

class SensorBudgetTest {
    @Test
    fun oneMinuteAt50HzHas3000NominalSamples() {
        val m = estimateSensorLoad(50, 60, 20, 24.0)
        assertEquals(3_000L, m.nominalSamples)
        assertEquals(60_000L, m.payloadBytes)
        assertEquals(0.4, m.incrementalMilliampHours, 0.000001)
    }

    @Test
    fun fourHoursProduces14400000BytesAnd96mAhIncrement() {
        val m = estimateSensorLoad(50, 4L * 3600, 20, 24.0)
        assertEquals(720_000L, m.nominalSamples)
        assertEquals(14_400_000L, m.payloadBytes)
        assertEquals(96.0, m.incrementalMilliampHours, 0.000001)
    }

    @Test(expected = IllegalArgumentException::class)
    fun cannotEstimateAtZeroSamplingRate() {
        estimateSensorLoad(0, 60, 20, 24.0)
    }
}
```

Hai test số liệu 60 giây và 4 giờ thuộc **hai kịch bản độc lập**; không được cộng hai `incrementalMilliampHours` nếu báo cáo chỉ đo một phiên.

### 17.2. Swift: cùng semantics với đơn vị rõ

```swift
import Foundation

struct SensorBudget {
    let nominalSamples: Int64
    let payloadBytes: Int64
    let incrementalMilliampHours: Double
}

enum BudgetError: Error {
    case invalidInput
    case overflow
}

func estimateSensorBudget(
    samplingHz: Int64,
    durationSeconds: Int64,
    bytesPerSample: Int64,
    extraMilliampere: Double
) throws -> SensorBudget {
    guard samplingHz > 0,
          durationSeconds >= 0,
          bytesPerSample > 0,
          extraMilliampere.isFinite,
          extraMilliampere >= 0 else {
        throw BudgetError.invalidInput
    }
    let (samples, sampleOverflow) = samplingHz
        .multipliedReportingOverflow(by: durationSeconds)
    let (bytes, byteOverflow) = samples
        .multipliedReportingOverflow(by: bytesPerSample)
    guard !sampleOverflow, !byteOverflow else {
        throw BudgetError.overflow
    }
    return SensorBudget(
        nominalSamples: samples,
        payloadBytes: bytes,
        incrementalMilliampHours:
            extraMilliampere * Double(durationSeconds) / 3600.0
    )
}
```

```swift
import XCTest

final class SensorBudgetTests: XCTestCase {
    func testOneMinute50Hz() throws {
        let b = try estimateSensorBudget(
            samplingHz: 50,
            durationSeconds: 60,
            bytesPerSample: 20,
            extraMilliampere: 24
        )
        XCTAssertEqual(b.nominalSamples, 3_000)
        XCTAssertEqual(b.payloadBytes, 60_000)
        XCTAssertEqual(
            b.incrementalMilliampHours,
            0.4,
            accuracy: 0.000001
        )
    }

    func testFourHours50Hz() throws {
        let b = try estimateSensorBudget(
            samplingHz: 50,
            durationSeconds: 4 * 3600,
            bytesPerSample: 20,
            extraMilliampere: 24
        )
        XCTAssertEqual(b.nominalSamples, 720_000)
        XCTAssertEqual(b.payloadBytes, 14_400_000)
        XCTAssertEqual(
            b.incrementalMilliampHours,
            96,
            accuracy: 0.000001
        )
    }
}
```

**Các test trong bài chưa được chạy**. Chúng xác minh phép tính, không đo năng lượng thực hay chứng minh Core Motion hoạt động nền. Nếu triển khai production, cần unit test thêm overflow/NaN, số mẫu thiếu, duration=0, dữ liệu không hợp lệ và thuật toán aggregate.

### 17.3. Thử nghiệm chất lượng thuật toán

Không chỉ kiểm tra mAh. Với feature RMS/dao động:

| Kiểm tra | Đầu vào có kiểm soát | Expected |
|---|---|---|
| Sensor đứng yên | Thiết bị không đổi tư thế | Accelerometer magnitude có gravity, không mặc định 0 |
| Rung nhẹ/rung mạnh | Test rig/fixture lặp lại | Chỉ số có xu hướng phù hợp thuật toán đã định nghĩa |
| Đổi hướng điện thoại | Xoay orientation có kiểm soát | Nếu dùng magnitude, kết quả ít phụ thuộc trục hơn nhưng vẫn có sai số |
| Drop 5% số mẫu | Fake stream bỏ mẫu | Summary có coverage/quality flag, không nói “đủ mẫu” |
| Sample timestamp trùng/đảo thứ tự | Fixture sai | Chặn hoặc báo chất lượng, không chia cho duration âm |
| NaN/Infinity | Fake frame | Không ghi kết quả không hợp lệ vào DB/server |
| Android m/s² vs iOS g | Cùng giá trị trọng lực giả | Sau conversion giá trị nhất quán trong sai số |
| User Stop giữa phiên | Fake source phát sự kiện tiếp | Consumer bỏ event session đã dừng |
| App rời màn hình | Lifecycle simulation | Sensor unregister/stop và callback cũ bị bỏ |

Với tín hiệu giả, so sánh tính toán chính xác hơn so với đo sensor thật; với thiết bị thật, cần báo mức nhiễu/tolerance/thiết bị. Không dùng một threshold chọn sau khi nhìn kết quả để tuyên bố mô hình đã đạt.

## 18. Khi thiết bị hoặc hệ điều hành không đáp ứng

### 18.1. Ma trận lỗi và fallback

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| `getDefaultSensor` trả null | Sensor không có/hardware không hỗ trợ | Không crash, ghi chú thủ công |
| `registerListener` trả false | Registration không thành công | Báo chưa thể đo, không hiển thị trạng thái đang đo |
| Không nhận event sau start | Device/OS throttling, quyền/API, driver, app lifecycle | Timeout theo monotonic clock, stop và báo insufficient |
| iOS `isAccelerometerAvailable=false` | Hardware không hỗ trợ | Fallback, không giả kết quả 0 |
| iOS callback trả error | Core Motion không khả dụng/driver | Stop/cleanup và ghi lý do kỹ thuật an toàn |
| Sampling thấp hơn requested | Throttling, sensor capability, FIFO/batch | Log rate thực, đánh dấu quality |
| Callback dồn cục | Batching/FIFO/scheduling | Dùng sensor timestamps, bounded buffer |
| Callback xảy ra khi đã stop | Queue đã có event | Chặn theo session ID/generation |
| CPU cao nhưng sensor power không đổi | Code mỗi sample làm I/O/UI | Profile callback, batch aggregate |
| RAM tăng liên tục | Unbounded queue/retained raw | Ring buffer + overflow policy |
| Disk đầy | Ghi raw/debug quá nhiều | Không làm mất note; dừng raw, report storage error |
| App mất mạng khi upload summary | Outbox pending/ACK unknown | Retry idempotent, không gửi raw thay thế |
| Đang đo rồi user logout | Session owner không còn | Stop, drop stale callbacks, dọn theo account |
| Permission liên quan motion bị denied | OS API hạn chế | Không cố lách, fallback |
| User thu hồi quyền giữa phiên | ToC/ToU race | Stop/handle exception, không tiếp tục capture |
| Điện thoại nóng/throttle | Sensor/CPU/radio/display tải cao | Dừng theo policy, báo không đủ chất lượng |
| Mất battery power/process death | Không có callback kết thúc bảo đảm | Journal session incomplete, không coi là complete |
| Summary không khớp Android/iOS | Khác đơn vị/axis/filter | Chuẩn hóa g→m/s², timestamp và thuật toán |
| Hết phiên nhưng pin tiếp tục giảm | Listener/worker vẫn chạy | Audit register/unregister, background operations |
| Raw data xuất hiện trong logs | Instrumentation debug chưa dọn | Bỏ raw, kiểm tra sinks, privacy review |

### 18.2. Tự đo bằng event count thay vì suy từ số lần bấm Start

Một session có thể bị start hai lần do UI recomposition/race, hoặc listener không unregister ở onStop. Cần theo dõi các chỉ số nội bộ không nhạy cảm:

```text
session ID: opaque
requested rate: 50 Hz
actual number of samples: [measured]
first/last monotonic timestamp: [internal, sanitized]
registered callback count: [measured]
late callbacks after stop: [measured]
dropped frames / invalid frames: [measured]
UI refresh count: [measured]
raw file count: 0 by default
summary persisted: YES only after confirmation
server ACK: separate flag from local save
```

Đoạn này là **mẫu cấu trúc**, không phải số liệu thực nghiệm. Không log raw 3-axis values, GPS/PII để “chứng minh” sensor đang hoạt động.

## 19. Khi kết hợp GPS, BLE hoặc camera: chi phí và privacy thay đổi

### 19.1. Sensor fusion và location

Nếu nhóm muốn biết “kỹ thuật viên đang ở khu nào khi thiết bị rung”, thêm GPS hoặc BLE có thể tăng giá trị nhưng cũng **mở rộng đáng kể** phạm vi thu thập:

- Location permission và lựa chọn người dùng phải được tôn trọng.
- Không tự bật background tracking vì accelerometer đang hoạt động.
- Kết hợp timing + location có thể tạo hồ sơ hành trình/nhân sự.
- Kết nối BLE/radio và GNSS có thể làm kết quả pin bị chi phối bởi subsystem mới; phải đo riêng.
- Summary “mức dao động” không tự cần tọa độ chính xác; nếu user muốn gắn nơi làm việc, có thể **nhập tay**.

Với mục tiêu bài là **phần năng lượng và bảo vệ dữ liệu cảm biến chuyển động**, không cộng kết quả đo GPS vào “chi phí gia tốc kế” mà không tách biến.

### 19.2. BLE scan theo sự kiện thay vì quét vô hạn

Nếu tính năng có sensor bên ngoài qua BLE:

- Chỉ scan khi user muốn tìm thiết bị, đặt giới hạn thời lượng.
- Sau khi ghép nối, dùng connection/notification policy phù hợp thay quét liên tục nếu SDK hỗ trợ.
- Theo dõi số lần scan/reconnect, gói nhận, radio duty, pin và lỗi retry.
- Tách ID của peripheral khỏi user identity khi có thể; kiểm tra encryption/authentication theo thiết bị.
- Không coi địa chỉ BLE hoặc tên thiết bị là dữ liệu vô hại mặc định; chúng có thể nhận diện tài sản hoặc vị trí.

### 19.3. Camera/ML không cùng lớp chi phí với accelerometer

Nếu chuyển sang nhận dạng đối tượng bằng camera:

- Camera pipeline, image processing/GPU/NPU và màn hình có thể tiêu tốn năng lượng lớn; phải thiết kế benchmark khác.
- Quyền CAMERA và mô tả mục đích riêng.
- Giảm frame rate/resolution khi vẫn đạt chất lượng; không tự ghi toàn bộ video để “dễ debug”.
- Dữ liệu ảnh có thể nhận diện người/vật/tài sản, cần retention và export policy mạnh hơn.

**Không dùng kết quả mA của một sensor 50 Hz để dự đoán chi phí GPS/camera/BLE.** Bản chất subsystem và cách OS cấp quyền/điều phối khác nhau.

## 20. Trạng thái offline, outbox và đồng bộ summary

### 20.1. Kết thúc phiên không nhất thiết gửi ngay

Trong app Nhật ký, summary sau khi user xác nhận có thể được lưu như:

```json
{
  "accountScope": "test-A",
  "noteId": "CV-042",
  "sensorSessionId": "motion-session-010",
  "sensorType": "accelerometer",
  "sampleCount": 3000,
  "nominalSamplingHz": 50,
  "durationSeconds": 60,
  "units": "m/s^2",
  "metric": {
    "kind": "rms_magnitude_including_gravity",
    "value": 9.83,
    "algorithmVersion": 1
  },
  "quality": {
    "complete": true,
    "droppedSamples": 0
  },
  "syncState": "PENDING_SYNC"
}
```

**Đây chỉ là dữ liệu giả lập.** Con số 3.000 là nominal cho 50 Hz × 60 giây, `9.83` không phải kết quả đo thực tế và **không phải độ rung**. Một session thật phải ghi sampleCount/coverage thực, không điền mặc định 3.000 hoặc `complete=true` nếu bị OS hủy trước thời hạn.

### 20.2. Lưu local đúng thứ tự

1. User xác nhận Lưu summary sau khi session hoàn tất/đủ chất lượng.
2. Local transaction ghi summary + pending operation ID và owner.
3. UI báo **“Đã lưu trên thiết bị · Chờ đồng bộ”**.
4. Khi có mạng và được OS cho chạy, gửi summary theo API với auth, idempotency và payload đã validate.
5. Khi backend ACK đúng operation/revision, cập nhật local thành synced.
6. Nếu timeout, giữ pending/ACK unknown và retry **cùng operation ID**; không gửi raw data hoặc tạo note mới như workaround.
7. Khi note bị xóa hoặc account logout, áp dụng retention/deletion policy và không để worker cũ gửi bằng tài khoản mới.

Không coi `WorkManager Result.success()` hay iOS BGTask completion là server ACK. Cả hai nền tảng đều có thể hạn chế/thời gian chạy nền không bảo đảm; dữ liệu đã commit local phải bền vững qua process death.

### 20.3. Tối thiểu hóa network cũng là tối ưu pin

Nếu feature chỉ cần summary vài chục hoặc vài trăm byte thay vì raw hàng MB, upload ít dữ liệu hơn **có thể** giảm chi phí I/O/radio và hạn chế rủi ro rò dữ liệu. Nhưng gửi một summary mỗi giây khiến radio thức liên tục có thể tốn hơn gom nhiều summary và đồng bộ theo đợt. Chọn thời điểm network phải cân bằng độ trễ sản phẩm, khả năng offline, data freshness và chi phí wake-up; không hardcode “mỗi mẫu một POST”.

## 21. Quy trình thực nghiệm xuyên Android và iOS

### 21.1. Ba mốc kiểm tra không được gộp

| Mốc | Cần chứng minh | Bằng chứng |
|---|---|---|
| **Chức năng** | Session chỉ đo khi user chọn, dừng đúng lifecycle và tạo metric có quality | Session log/monotonic timestamps/summary |
| **Năng lượng** | So baseline với biến thể trong điều kiện kiểm soát, có độ phân tán | Công cụ đo/tracing + bảng run metadata |
| **Quyền riêng tư** | Không giữ/gửi raw quá mục đích, không rò account hoặc logs | Data flow review, storage/query, network/backend audit |

Không lấy kết luận “đã đăng ký sensor thành công” làm bằng chứng năng lượng tốt. Không lấy “pin hao ít” làm bằng chứng dữ liệu không bị rò. Và không lấy “không có raw file” làm bằng chứng không có raw trong logs/analytics.

### 21.2. Thứ tự thí nghiệm được đề xuất

1. Dùng **thiết bị thử nghiệm** đã được phép, ghi model, Android/iOS, build/SDK, tình trạng pin/nhiệt, môi trường mạng và cài đặt màn hình.
2. Xác nhận core note editor hoạt động khi **không có cảm biến**, sau đó mới bật feature tăng cường.
3. Chạy unit tests về công thức bytes/mAh và aggregate, **không sử dụng số của test làm số đo pin**.
4. Dùng tín hiệu giả/rig để kiểm tra chất lượng của 25/50 Hz, xử lý gravity và số mẫu bị drop.
5. Chạy **EXP-B0** baseline, sau đó **EXP-S50**, lặp nhiều lượt và đổi thứ tự có kiểm soát.
6. Lặp cho **EXP-S25** và **EXP-BATCH** nếu hardware hỗ trợ; đo lại latency/accuracy, không chỉ mAh.
7. Chạy một lượt user Stop, rời màn hình, screen off và process death theo quy trình device test, xác minh listener/CPU không tiếp tục hoạt động ngoài chính sách.
8. Kiểm tra app-private files, DB, outbox và logs: raw phải vắng mặt theo chính sách mặc định, summary có owner/algorithm version.
9. Thử offline, server ACK lost, logout/login và deletion/retention, xác minh không gửi dữ liệu sensor của phiên khác.
10. Tổng hợp kết quả theo **PASS/FAIL/BLOCKED/N/A** cùng số liệu và hạn chế, không giả định simulator cho kết quả năng lượng thật.

### 21.3. Đánh giá false positive/false negative cùng battery

Ví dụ feature chỉ phân loại “dao động vượt ngưỡng” trên một tập fixture có nhãn do nhóm đã kiểm soát. Với mỗi cấu hình:

```text
groundTruthPositive: số cửa sổ thực sự có hiện tượng cần tìm
truePositive: phát hiện đúng
falsePositive: cảnh báo khi không có hiện tượng
falseNegative: bỏ sót hiện tượng
median/p95DetectionLatency: độ trễ từ ground truth tới báo cáo
observedSamplingHz: theo timestamps thực
dropRate: dropped / (observed+dropped) với cách đếm được nêu rõ
incrementalEnergy: theo phép đo phù hợp, có units và uncertainty
```

Không dùng accuracy tổng thể khi dữ liệu mất cân bằng nghiêm trọng mà bỏ qua false negatives. Với ứng dụng an toàn, tiêu chí có thể cần mạnh hơn và người chịu trách nhiệm phê duyệt; ví dụ của bài chỉ là phương pháp học tập, **không xác thực một hệ thống cảnh báo an toàn**.

### 21.4. Lịch sử sensor session có ý nghĩa gì?

Một lịch sử hợp lệ khác với raw log:

```text
SessionID: session-010
Scope: test-A
Purpose: user-requested motion summary
State: COMPLETED / INCOMPLETE / CANCELLED / SYNC_PENDING / ACKED
Sampling requested/observed: [rates]
Duration monotonic: [seconds]
Sample/invalid/drop counts: [numbers]
Units and algorithmVersion: [version]
Raw persisted: NO by default
Summary user-confirmed: YES/NO
Backend ACK: independent status
```

Không lưu toàn bộ chuỗi accelerometer chỉ để hiển thị “Lần đo gần nhất”. Nếu cần audit đầy đủ do một quy định/nghiệp vụ cụ thể, phải thiết kế retention/authorization/bảo mật riêng; không biến raw log thành một phần bắt buộc của mọi session.

## 22. Ma trận kiểm thử chi phí pin và bảo vệ dữ liệu cảm biến

**Các ca sau là kế hoạch kiểm thử, chưa phải kết quả đã chạy.** Dùng `PASS` nếu có bằng chứng quan sát đúng expected, `FAIL` khi sai, `BLOCKED` nếu thiếu thiết bị/công cụ/điều kiện, `N/A` nếu API/feature thực sự không áp dụng và đã ghi lý do.

| Mã | Điều kiện/thao tác | Kỳ vọng | Lớp |
|---|---|---|---|
| **SEN-01** | Mở ghi chú, không bấm Bắt đầu đo | Không đăng ký sensor; Save text vẫn hoạt động | Android/iOS UI |
| **SEN-02** | Device không có accelerometer | Không crash; hiển thị “không hỗ trợ”, cho nhập tay | Capability |
| **SEN-03** | Android `getDefaultSensor` trả null | Không gọi register với sensor null; không ghi summary giả | Android unit/device |
| **SEN-04** | Android `registerListener` trả false | Không hiển thị “đang đo”; có fallback | Android adapter |
| **SEN-05** | iOS `isAccelerometerAvailable=false` | Không start capture; core note vẫn dùng được | iOS device |
| **SEN-06** | User chủ động bấm Bắt đầu đo | Chỉ lúc đó tạo sensor session ID và subscribe | UI/domain |
| **SEN-07** | User bấm Dừng | Unregister/stop và dọn buffer theo policy | Lifecycle |
| **SEN-08** | Phiên đạt deadline 60 giây | Sensor dừng, summary có duration/quality thật | Timing |
| **SEN-09** | Android Activity/Compose rời `STARTED` | Listener stop, không tiếp tục thụ động | Android lifecycle |
| **SEN-10** | iOS SwiftUI view rời ngữ cảnh đo | `stopAccelerometerUpdates()`, không giữ stream | iOS lifecycle |
| **SEN-11** | User đổi màn hình và callback sensor đến muộn | Không gắn frame vào màn hình/phiên khác | Race |
| **SEN-12** | A logout, B login khi A đang đo | Hủy A, B không nhận summary hoặc raw của A | Account isolation |
| **SEN-13** | User bấm Start hai lần rất nhanh | Không đăng ký hai listener/session cùng owner | Concurrency |
| **SEN-14** | App process chết giữa session | Không tự coi session hoàn tất; dọn incomplete state | Recovery |
| **SEN-15** | App khởi động lại sau process death | Không tự start camera/sensor không có intent mới theo policy | Recovery |
| **SEN-16** | Bật/tắt màn hình trong khi dùng feature foreground | Không vượt vòng đời thiết kế; trạng thái không bị hỏng | Device |
| **SEN-17** | Android sensor không có FIFO batching | Không hứa batch 2 giây; ghi capability và actual behavior | Android hardware |
| **SEN-18** | Android có FIFO và `maxReportLatencyUs` | Đo callback burst, timestamp và latency thực | Batching |
| **SEN-19** | Android dùng wake-up vs non-wake-up sensor khi hỗ trợ | Quan sát wake-up/battery khác nhau theo fixture, không đoán | Power |
| **SEN-20** | Stop sau khi batching còn frame | Không có raw callback stale được commit vào session đã đóng | Buffer |
| **SEN-21** | Requested 50 Hz cho 60 giây | Nominal 3.000 mẫu; actual được đo riêng | Unit/device |
| **SEN-22** | 50 Hz trong 4 giờ giả định | Nominal 720.000 mẫu, không lấy làm device measurement | Unit |
| **SEN-23** | 20 B/sample và 720.000 mẫu | Payload nominal 14.400.000 B một sensor | Unit |
| **SEN-24** | 50 Hz, 60 giây, 20 B/sample | Payload nominal 60.000 B một sensor | Unit |
| **SEN-25** | Hai sensor cùng kích thước payload trong 4 giờ | Tổng nominal 28,8 MB, không nhầm MiB | Unit |
| **SEN-26** | 4 giờ, summary 100 B/phút | 240 records=24.000 B, ratio raw/summary=600 | Unit |
| **SEN-27** | Android vs iOS cùng gia tốc giả định | Chuẩn hóa iOS g→m/s² trước khi so | Cross-platform |
| **SEN-28** | iOS g=1, Android gần 9,80665 m/s² tĩnh | Không báo sai gấp 9,8 lần do khác đơn vị | Unit |
| **SEN-29** | Gia tốc kế đứng yên | RMS magnitude có gravity; không báo “độ rung = 9,81” | Algorithm |
| **SEN-30** | Sensor timestamp có batch delivery | Observed Hz tính từ timestamps, không từ callback burst | Timing |
| **SEN-31** | Timestamp đảo ngược/trùng bất thường | Bắt invalid và đánh dấu quality, không chia âm/0 | Algorithm |
| **SEN-32** | Fake stream thiếu 5% mẫu | Coverage/drop flag rõ; không tự gán complete | Quality |
| **SEN-33** | Fake frame chứa NaN/Infinity | Không lưu metric không hợp lệ | Validation |
| **SEN-34** | Buffer quá hạn/quá dung lượng | Bounded backpressure, không OOM, ghi drop count | Memory |
| **SEN-35** | UI update mỗi sample so với mỗi 250 ms | Đo CPU/render workload; không khẳng định từ số callback | Performance |
| **SEN-36** | Baseline giả định 18 mA, feature 42 mA | Chênh lệch **24 mA** đúng đơn vị | Unit |
| **SEN-37** | 24 mA thêm trong 4 giờ | **96 mAh**, ~2,4% danh định 4.000 mAh | Unit |
| **SEN-38** | 24 mA thêm trong 60 giây | **0,4 mAh** trong mô hình tuyến tính giả định | Unit |
| **SEN-39** | 96 mAh × 3,85 V danh định | ~**0,3696 Wh**; nêu giả định điện áp | Unit |
| **SEN-40** | Duty cycle 15s/45s trong 4 giờ | Nominal active 1h, ideal +24mAh, chưa coi measured | Unit |
| **SEN-41** | Giữ độ sáng, network, app state như nhau | Chênh lệch được quy vào cấu hình test có căn cứ | Measurement |
| **SEN-42** | Đổi thứ tự 5 lần baseline/feature | Báo kết quả từng lượt, trung bình và phân tán | Experiment |
| **SEN-43** | Device nóng/thermal throttling trong lượt đo | Gắn nhãn/đánh giá lại, không gộp mù | Measurement |
| **SEN-44** | iOS Instruments chỉ có relative energy score | Không biến score thành mA không có calibration | Measurement integrity |
| **SEN-45** | Battery meter giảm 1% trong thời gian ngắn | Không kết luận công suất sensor tuyệt đối | Measurement integrity |
| **SEN-46** | Giảm rate 50 Hz xuống 25 Hz | Đo lại false negatives, latency và pin trước khi chốt | Quality/power |
| **SEN-47** | Batch 2 giây ảnh hưởng UI | Không nhận latency vượt acceptance threshold | Quality/power |
| **SEN-48** | Duty cycling bỏ sót sự kiện giữa hai cửa sổ | Test phát hiện giới hạn, không báo “đảm bảo quan sát đủ” | Algorithm |
| **SEN-49** | User chọn đo 60 giây và không chọn lưu raw | Không có raw stream trong files/DB/log/analytics | Privacy audit |
| **SEN-50** | User hủy phiên sau 20 giây | Không commit summary như hoàn tất; buffer được dọn | Privacy/lifecycle |
| **SEN-51** | Feature không dùng GPS/microphone | App không gọi các API đó hoặc tự upload dữ liệu liên quan | Data minimization |
| **SEN-52** | Summary có noteId/accountScope | Backend và local DB kiểm tra đúng owner | Authorization |
| **SEN-53** | User muốn xóa summary đã sync | Local và server deletion state/revision đúng policy | Retention |
| **SEN-54** | Raw debug file quá TTL, không active lease | Eligible cleanup, không dọn file owner khác | Storage |
| **SEN-55** | User yêu cầu giữ raw tạm vì mục đích test được phép | TTL, access, purpose và explicit consent được ghi | Privacy |
| **SEN-56** | User mất quyền/OS service disabled | Stop API liên quan, fallback và thông báo đúng | Permissions |
| **SEN-57** | App offline khi user xác nhận summary | Local summary + pending outbox bền vững | Offline |
| **SEN-58** | Server commit nhưng response ACK mất | Retry cùng operation ID, không tạo record/summary trùng | Idempotency |
| **SEN-59** | Pending summary cũ gặp cleanup TTL | Không xóa trước ACK/retention policy thích hợp | Data safety |
| **SEN-60** | Account A logout và callback/worker cũ đến | Không gửi/ghi dữ liệu A dưới tài khoản B | Security |
| **SEN-61** | Dữ liệu debug có tọa độ hoặc raw x/y/z trong telemetry | Phát hiện và loại khỏi logs/analytics | Privacy audit |
| **SEN-62** | Restore backup thiếu file/key | Xử lý missing state, không crash hoặc leak sai scope | Recovery |
| **SEN-63** | Cùng build trên simulator và thiết bị thật | Chỉ dùng thiết bị thật để kết luận năng lượng | Evidence quality |
| **SEN-64** | Sensor ngoài BLE scan chạy vô hạn | Test phát hiện không stop/chi phí radio vượt policy | BLE power/privacy |
| **SEN-65** | Version thuật toán aggregate được nâng | Summary lưu version, migration/interpretation đúng | Compatibility |
| **SEN-66** | Release review phát hiện permission/sensor SDK dư | Đánh giá lại quyền, dữ liệu thu, policy và regression | Release/security |

### 22.1. Nhóm ưu tiên bắt buộc khi kiểm chứng lần đầu

Để chứng minh **hai mục tiêu của bài**, ưu tiên:

- **Vòng đời/pin:** `SEN-01/06/07/08/09/10/12/14/17/18/35/41/42/46/47`.
- **Số liệu/cảm biến:** `SEN-21..30` và `SEN-36..40`, kèm `SEN-31..34` cho dữ liệu lỗi.
- **Quyền riêng tư:** `SEN-49..62`.

Các nhóm trên chỉ là **mã tham chiếu đến bảng 66 ca**, không phải danh sách tests đã chạy. Khi thiếu iPhone hoặc sensor FIFO tương ứng, dùng `BLOCKED` hay `N/A` có giải thích, **không tự giả định PASS**.

### 22.2. Mẫu biên bản cho phép đo năng lượng

```text
Case: SEN-41 / EXP-S50 vs EXP-B0
Run ID: [fixture ID không nhận dạng người dùng]
Platform: Android / iOS
Device and OS: [model, OS version, build]
App and SDK: [version, target/deployment]
Battery/temperature state: [reported value + nguồn]
Screen/network conditions: [brightness, Wi-Fi/mobile/offline]
Motion fixture/ground truth: [mô tả thao tác có kiểm soát]

EXP-B0: sensor off, same UI, observed measurement [unit]
EXP-S50: accelerometer requested 50 Hz
          actual rate [Hz], dropped [count], latency [ms]
          observed measurement [unit]
Measured delta: [same units, uncertainty/dispersion]
Profiler/tool: [tool+version, energy score hay current thật?]
Repeated runs: [n, order, exclusions and reasons]

Privacy evidence:
  raw persisted? [YES/NO, cách kiểm tra]
  summary fields/retention? [chi tiết không nhạy cảm]
  OS permission/capability? [state, không token]
Expected: [ngưỡng có căn cứ đặt trước]
Actual: [số đã quan sát]
Result: PASS / FAIL / BLOCKED / N/A
```

Một báo cáo chỉ ghi **“pin giảm 1%”** mà không có baseline cùng điều kiện và công cụ/đơn vị phù hợp **chưa đủ** cho kết luận rằng sensor feature có thêm 24 mA. Một test có ít dữ liệu nhưng không có false-negative validation cũng chưa đủ để chọn cấu hình rate thấp.

### 22.3. Biên bản cho quyền riêng tư và lưu trữ

```text
Case: SEN-49
Scenario: user records one 60-second session and saves summary only
Account scope: test-A; note: CV-042
Expected raw storage: NONE (except bounded in-memory while active)
Expected saved data: summary+algorithmVersion+quality, owner-scoped
Expected analytics: no raw x/y/z, no precise GPS, no private note text
Test actions:
  1. Start, run, Stop, confirm Save summary.
  2. Read app-private test DB/files with authorized test tooling.
  3. Review sanitized network requests and telemetry sinks.
  4. Logout test-A; check no cross-account data in test-B.
  5. Validate delete/retention using scoped test data.
Actual: [điền khi chạy]
Result: PASS / FAIL / BLOCKED / N/A
Evidence: [screenshot/config/audit without personal content]
```

**Không tự đoán “không có dữ liệu” chỉ từ màn hình không có nút Export.** Cần kiểm tra storage, network, analytics sinks và backup policy theo phạm vi có quyền. Nếu không quan sát được backend/SDK của bên thứ ba, ghi hạn chế cụ thể.

## 23. Bài thực hành tổng hợp: đo chuyển động nhưng không hao pin và thu dữ liệu quá mức

### 23.1. Đề bài

Bạn chịu trách nhiệm cho **cùng một tính năng Nhật ký hiện trường** trên Android native và iOS native. Nhân viên có thể tạo ghi chú `CV-042`, bấm **Bắt đầu đo** để thu gia tốc một phiên, xem chỉ số tổng hợp rồi quyết định có gắn nó vào ghi chú hay không. Tính năng không nhằm chẩn đoán sức khỏe hoặc xác nhận an toàn công nghiệp.

Các dữ kiện **cố định riêng cho bài thực hành này**:

| Dữ kiện | Giá trị |
|---|---|
| Sensor | Accelerometer, ba trục |
| Requested sampling rate | 50 Hz |
| Phiên sử dụng bình thường | 60 giây |
| Raw payload giả định | timestamp 8 B + 3 float32 × 4 B = **20 B/mẫu** |
| Kịch bản lỗi **riêng** | Listener bị quên dừng, hoạt động 4 giờ/ngày |
| Dung lượng pin giả định | 4.000 mAh danh định |
| Điện áp danh định giả định | 3,85 V |
| Dòng baseline giả định | 18 mA trong điều kiện đối chứng |
| Dòng với feature 50 Hz giả định | 42 mA cùng điều kiện |
| Duty cycle để khảo sát | 15 giây on / 45 giây off, trong 4 giờ kịch bản |
| Summary ví dụ | 100 B/phút; có sampleCount, algorithmVersion, quality |
| Network | Có thể offline, backend ACK không bảo đảm tới ngay |
| Privacy | Raw không lưu mặc định; summary chỉ gắn vào ghi chú sau user xác nhận |

**Hai kịch bản không cộng dồn:** (a) phiên chủ động **60 giây** là luồng sản phẩm bình thường; (b) **4 giờ/ngày** chỉ dùng để định lượng hậu quả nếu chạy kéo dài hoặc mô phỏng một thiết kế khác. Không dùng kết quả 4 giờ để tuyên bố một phiên 60 giây tiêu thụ 96 mAh.

### 23.2. Yêu cầu triển khai

1. **Dựng UI core:** ghi chú nhập chữ vẫn lưu trên thiết bị khi không có sensor hoặc user bấm Bỏ qua.
2. **Android:** viết một SensorManager wrapper kiểm tra `TYPE_ACCELEROMETER` tồn tại; start từ nút user, unregister khi Dừng, hết deadline hoặc lifecycle rời màn hình.
3. **iOS:** viết một CMMotionManager wrapper tương đương; không auto start trong init/body/onAppear; dừng trong flow người dùng và owner lifecycle.
4. **Chuẩn hóa đơn vị:** Android accel là m/s²; Core Motion accelerometer là g. Chuyển iOS sang m/s² trước khi so.
5. **Thiết kế buffer:** không ghi Room/SwiftData/JSON mỗi callback; có bounded queue và theo dõi overflow/drop rate.
6. **Viết summary:** tính RMS magnitude **có gravity** theo ví dụ, ghi đúng metric/units/algorithmVersion, coverage và quality flags. Nếu cần “rung động đã tách trọng lực”, đề xuất thuật toán/test mới thay vì đổi nhãn.
7. **Tính nominal** số mẫu và payload của một phiên 60 giây.
8. **Tính nominal** số mẫu, raw payload, mAh, Wh và tỷ lệ pin ở kịch bản 4 giờ. Nêu các giả định khiến kết quả không phải đo thực.
9. **Tính duty cycle 25%** và phần năng lượng lý tưởng trong cùng 4 giờ; đề xuất test phát hiện sự kiện bị bỏ sót.
10. **Tạo EXP-B0, EXP-S50, EXP-S25 và EXP-BATCH**, ghi variables phải giữ cố định, công cụ đo trên Android/iPhone và cách lặp/randomize.
11. **Phân biệt thông số đo:** sampling requested/observed, event count, callback count, event timestamps, CPU, wakeups, latency và energy.
12. **Privacy threat model:** liệt kê rủi ro suy luận hành vi, kết hợp GPS/BLE, raw logs, analytics, data retention và người có quyền xem.
13. **Retention:** đề xuất raw in memory 60 giây, optional debug raw chỉ khi có mục đích/chấp thuận và TTL rõ, summary theo note policy; không xóa outbox chưa ACK.
14. **Offline:** khi user xác nhận summary mà không có mạng, lưu summary + pending operation trong local transaction, sync sau và chỉ báo server ACK khi nhận kết quả khớp.
15. **Xử lý tình huống race:** user Dừng, chuyển màn hình, A logout/B login, callback cũ tới muộn; đảm bảo không rò summary.
16. **Kiểm thử trên thiết bị:** ít nhất các ca `SEN-01, SEN-02, SEN-06, SEN-07, SEN-08, SEN-09, SEN-10, SEN-12, SEN-14, SEN-21, SEN-23, SEN-27, SEN-29, SEN-30, SEN-34, SEN-36, SEN-37, SEN-38, SEN-40, SEN-41, SEN-42, SEN-46, SEN-49, SEN-50, SEN-52, SEN-57, SEN-58, SEN-60, SEN-63`; ghi `BLOCKED` nếu thiếu thiết bị/công cụ cần thiết.
17. **Báo cáo:** đối chiếu expected/actual, units, tool/OS/device/app build, cách đo, số lượt, chất lượng feature và giới hạn privacy; không tạo số liệu thực nghiệm giả.

### 23.3. Bảng tự đối chiếu phép tính

| Hạng mục | Công thức | Kết quả |
|---|---|---|
| Mẫu 60 giây | \(50\times60\) | **3.000** mẫu |
| Raw một sensor trong 60 giây | \(3.000\times20\) | **60.000 byte** |
| Mẫu 4 giờ | \(50\times4\times3.600\) | **720.000** mẫu |
| Raw một sensor trong 4 giờ | \(720.000\times20\) | **14.400.000 byte = 14,4 MB** |
| Raw hai sensor tương tự trong 4 giờ | \(2\times14,4\) | **28,8 MB** |
| Summary 100 B mỗi phút trong 4 giờ | \(4\times60\times100\) | **24.000 byte** |
| Tỷ lệ raw/summary trong 4 giờ | \(14.400.000 / 24.000\) | **600 lần** |
| Dòng gia tăng | \(42-18\) | **24 mA** |
| Dung lượng thêm trong 4 giờ | \(24\times4\) | **96 mAh** |
| Tỷ lệ danh định | \(96/4.000\times100\) | **2,4%** |
| Năng lượng ở 3,85 V giả định | \(0,096\times3,85\) | **0,3696 Wh** |
| Mô hình tuyến tính cho một phiên 60 giây | \(24\times(1/60)\) | **0,4 mAh** |
| Duty 15s on/45s off | \(15/(15+45)\) | **25%** |
| Thời gian active duty trong 4 giờ | \(4\times0,25\) | **1 giờ** |
| Mô hình lý tưởng của duty | \(24\times1\) | **24 mAh** |
| Tiết kiệm lý tưởng so chạy liên tục | \(96-24\) | **72 mAh** |

**Không tự suy rằng EXP-S25 sẽ tiêu thụ 1/2 mAh của EXP-S50.** Sensor hardware có chế độ tốc độ, startup cost và OS batching; cần đo. Tương tự, 24 mAh của duty cycle **chưa phải số đo đã quan sát**.

### 23.4. Bản chấp nhận sản phẩm phải bao gồm chất lượng

Một báo cáo có thể đề xuất acceptance criteria **cho bản thử nghiệm**, ví dụ:

- Không bật listener cho tới khi user bấm Bắt đầu.
- Đã unregister khi người dùng dừng/rời foreground.
- Không có raw persisted hoặc upload khi feature chỉ yêu cầu summary.
- Summary có units/algorithmVersion/quality và không bị gắn nhầm tài khoản.
- Cấu hình đo phải vượt kiểm tra chất lượng với ground truth do nhóm đặt trước.
- Có số liệu năng lượng từ **thiết bị thật**, với baseline matched và mức phân tán; nếu chưa có, ghi **chưa kết luận**.

Các ngưỡng số như “drop dưới 1%” hoặc “cảnh báo dưới 500 ms” nếu được dùng phải là **yêu cầu đã thỏa thuận cho tình huống cụ thể**, không phải tiêu chuẩn áp dụng chung cho mọi sensor/app. Trước khi dùng metric cho mục đích an toàn, cần validation nghiêm ngặt hơn.

### 23.5. Bài tập kiểm tra lựa chọn kỹ thuật

Từ yêu cầu “ghi nhận một chỉ số dao động mỗi phiên 60 giây”, hãy so:

**Giải pháp A:** bật accelerometer ngay khi app launch, 100 Hz suốt phiên sử dụng, lưu raw JSON mọi mẫu và upload định kỳ, tắt ở `onDestroy()`.

**Giải pháp B:** user bấm Bắt đầu, 50 Hz hoặc mức thấp nhất đã được validation, bounded processing trên thiết bị, dừng ở user Stop/timeout/owner Stop, chỉ lưu summary có quality/version khi user xác nhận.

Trong tình huống bài, B có kiến trúc **hợp mục đích và giới hạn dữ liệu hơn**; A có rủi ro listener chạy lâu, CPU/IO/network, raw storage và privacy lớn. Tuy nhiên **chưa thể kết luận định lượng B tiết kiệm chính xác bao nhiêu pin** hoặc có đủ chất lượng phát hiện trước khi chạy thí nghiệm kiểm chứng.

## 24. Review kiến trúc và checklist trước phát hành

### 24.1. Các câu hỏi code review theo luồng dữ liệu

| Giai đoạn | Câu hỏi cần có câu trả lời |
|---|---|
| Feature definition | Sensor dùng cho mục đích nào, có fallback khi không có không? |
| Permissions/purpose | API nào đòi OS authorization/usage description? Có user intent rõ không? |
| Start | Chỉ start sau action hợp lệ và tránh đăng ký trùng? |
| Stop | Có unregister khi Stop, timeout, owner rời foreground, logout? |
| Callback | Không làm CPU/DB/UI việc nặng; có bounded queue? |
| Units | Android/iOS có cùng đơn vị/hệ trục sau chuẩn hóa? |
| Quality | Timestamp/coverage/dropped/invalid/calibration được xử lý? |
| Energy | Baseline matched? Độ sáng/radio/thermal được kiểm soát? |
| Storage | Raw short-lived? Summary có đúng schema/version/retention? |
| Privacy | Có suy luận hành vi/vị trí/health ngoài purpose? Có log raw không? |
| Sync | Có outbox/idempotency/ACK? Không tự upload raw? |
| Security | Account/tenant isolation, backend role check, key/backup đúng? |
| Accessibility | Dùng được bằng chữ khi không có sensor, UI giải thích trạng thái đo? |
| QA | Có test device thật, error path và evidence trung thực? |

### 24.2. Checklist bàn giao

- [ ] Không khởi động sensor trước khi user chọn tính năng.
- [ ] Không đăng ký sensor trong Application lâu dài cho phiên ngắn.
- [ ] Có start/stop idempotent, deadline và cleanup theo lifecycle.
- [ ] Thiết bị thiếu sensor/permission vẫn tạo ghi chú bằng chữ được.
- [ ] Không dùng callback count thay sensor timestamps khi có batching.
- [ ] Có requested Hz, observed Hz, drop/latency/quality trong report.
- [ ] Android `m/s²` và iOS `g` được chuẩn hóa đúng.
- [ ] Chỉ số aggregate có định nghĩa rõ (bao gồm/tách trọng lực), units và algorithmVersion.
- [ ] Không ghi Room/SwiftData/JSON/HTTP trong mỗi callback.
- [ ] Queue và UI refresh có giới hạn, kiểm soát backpressure.
- [ ] Có baseline và thí nghiệm A/B trên thiết bị thật; không lấy % pin ngắn hạn làm mA.
- [ ] Không đánh đồng kết quả giả định 96 mAh với số đo thực.
- [ ] Đã so chất lượng/latency khi đổi rate, batching hoặc duty cycle.
- [ ] Raw không persist mặc định; nếu persist có purpose, TTL, protection và owner.
- [ ] Log/analytics/network không chứa raw x/y/z, GPS, token hoặc dữ liệu ngoài purpose.
- [ ] Có policy consent/in-app intent, quyền OS, retention và xóa rõ.
- [ ] Tài khoản A không rò sample, summary hoặc callback sang B.
- [ ] Backend kiểm tra owner/role/revision/idempotency nếu sync summary.
- [ ] Outbox summary chưa ACK không bị xóa bởi TTL cache.
- [ ] Backup/restore/key loss và file missing được xử lý.
- [ ] Có test process death, sensor unavailable, OS throttling và account switch.
- [ ] Báo cáo ghi **PASS/FAIL/BLOCKED/N/A**, công cụ, đơn vị, điều kiện, số lượt và giới hạn.

## 25. Câu hỏi tự kiểm tra

1. Vì sao chi phí năng lượng của một feature cảm biến không chỉ bằng công suất của sensor chip?
2. Nếu sensor đọc 50 Hz, có bảo đảm callback đến chính xác mỗi 20 ms không? Vì sao?
3. Tại sao việc ghi SQLite hoặc update UI cho mọi sample có thể làm hao pin?
4. Android `maxReportLatencyUs` có giảm tần suất phần cứng không, hay chủ yếu tác động delivery? Điều kiện FIFO là gì?
5. Wake-up sensor và non-wake-up sensor có thể khác chi phí khi screen off ra sao?
6. Với gia tốc kế 50 Hz trong 60 giây, nominal sample count là bao nhiêu?
7. Với 20 byte/sample, 4 giờ 50 Hz một sensor tạo bao nhiêu MB thập phân?
8. Vì sao dung lượng JSON thực tế không nhất thiết đúng 20 byte/sample?
9. 100 B/summary mỗi phút trong 4 giờ có bao nhiêu byte và đánh đổi gì so raw?
10. Baseline 18 mA, feature 42 mA: chênh lệch là bao nhiêu và vì sao đây là số giả định của bài?
11. Chi phí gia tăng trong 4 giờ là bao nhiêu mAh theo mô hình? Tương đương bao nhiêu % pin danh định 4.000 mAh?
12. Tại sao phần trăm pin được OS báo không phải ampe kế chính xác?
13. Duty 15 giây on/45 giây off có tỷ lệ bao nhiêu? Vì sao không được tự kết luận mọi năng lượng giảm cùng tỷ lệ?
14. Khi giảm sampling 50 Hz xuống 25 Hz, cần test điều gì ngoài mAh?
15. Điều kiện Nyquist liên quan gì tới khả năng bỏ lỡ dao động nhanh khi giảm sampling?
16. Vì sao Android accelerometer và iOS Core Motion accelerometer không thể so raw số trực tiếp?
17. iOS acceleration tính theo `g` chuyển sang m/s² bằng hằng số nào? Có đủ để hai thiết bị tương đương tuyệt đối không?
18. Vì sao RMS magnitude từ accelerometer đứng yên không phải 0?
19. Khi có sensor batching, tại sao phải dùng event timestamp thay vì callback wall time để tính observed rate?
20. Những chỉ số nào chứng minh một phiên 60 giây có coverage và chất lượng đủ?
21. Vì sao raw movement có thể là dữ liệu riêng tư ngay cả khi không chứa tên hoặc GPS?
22. Một summary có noteId/account và thời gian có chắc chắn là dữ liệu anonymous không?
23. Vì sao không nên tự gắn GPS khi user chỉ chọn đo chuyển động?
24. Điều gì xảy ra nếu user A logout trước khi callback session A được xử lý?
25. Tại sao app không nên tự khởi động lại sensor sau process death chỉ vì một cờ đang đo từng được lưu?
26. Raw tạm quá 24 giờ nhưng có active reader: có được xóa mù theo timestamp không?
27. Một file raw đã xóa ở app-private cache có chắc chắn không còn bản sao ở backup/analytics không?
28. Nếu app offline và user xác nhận lưu summary, làm sao phân biệt local commit với server ACK?
29. Vì sao WorkManager hoặc iOS BGTask completed không thay thế backend idempotency?
30. Một thí nghiệm iOS Simulator có đủ để kết luận sensor làm hao pin bao nhiêu trên iPhone thật không?

**Kết luận:** tối ưu cảm biến không chỉ là giảm từ 50 Hz xuống 25 Hz. Một thiết kế đúng cần **chỉ đo khi có mục đích, dừng đúng vòng đời, giới hạn callback/buffer, chuẩn hóa đơn vị, kiểm tra chất lượng, đo pin trên thiết bị thật với baseline có thể so sánh, và giới hạn dữ liệu theo mục đích cùng thời hạn**. Với tình huống ví dụ, 50 Hz trong 60 giây có nominal 3.000 mẫu, còn một listener quên dừng trong 4 giờ có thể tạo 14,4 MB raw một sensor theo định dạng giả định và chi phí gia tăng **96 mAh chỉ dưới giả định dòng điện của bài**. App Nhật ký vẫn phải lưu được nội dung khi không có sensor; raw không được tự thu thập/lưu/gửi rộng hơn điều user đã chọn. Thành công là **mức năng lượng được chứng minh trong điều kiện thử nghiệm mà chất lượng feature vẫn đạt, đồng thời dữ liệu cảm biến được người dùng kiểm soát và bảo vệ**.







