# Java Mission Control và cách đọc hồ sơ theo trục thời gian

Java Flight Recorder (JFR) thu thập các sự kiện về hoạt động của JVM và ứng dụng trong một khoảng thời gian. Java Mission Control (JMC) là bộ công cụ dùng để mở, lọc, trực quan hóa và phân tích recording đó. Khi đọc JFR trong JMC, cách tiếp cận hiệu quả là bắt đầu từ **trục thời gian**, xác định khoảng có vấn đề, rồi đối chiếu các nhóm sự kiện xảy ra trong cùng khoảng.

Một recording không chỉ là danh sách event. Nó chứa timestamp, duration (nếu event có thời lượng), thread, stack trace, payload và metadata tùy loại event. Nhìn timeline giúp trả lời câu hỏi “điều gì xảy ra trước, trong và sau lúc latency tăng?”, còn các bảng event và stack trace giúp xác định hoạt động nào chiếm thời gian hoặc tài nguyên.

Bài học này tập trung vào cách dùng JMC để đọc một recording theo trục thời gian: mở recording, hiểu overview và event model, chọn time range, lọc event, phân tích CPU/thread, GC/heap/allocation, lock, I/O và compiler, rồi ghép các tín hiệu thành một giả thuyết có thể kiểm chứng. Tên tab, biểu đồ và cách bố trí cụ thể có thể khác giữa các phiên bản JMC; hãy dựa trên ý nghĩa dữ liệu thay vì phụ thuộc một vị trí giao diện cố định.

## 1. Vai trò của JFR và JMC

JFR là cơ chế ghi sự kiện trong JVM. JMC là ứng dụng desktop và bộ công cụ phân tích recording. Hai thành phần phối hợp như sau:

~~~mermaid
flowchart LR
    A["Java application + JVM"] --> B["JFR recording"]
    B --> C[".jfr file"]
    C --> D["Java Mission Control"]
    D --> E["Timeline / event filters"]
    D --> F["Tables / stack traces"]
    E --> G["Hypothesis about runtime"]
    F --> G
~~~

JFR có thể ghi:

- CPU execution samples và thread activity.
- Garbage collection, heap summary và allocation.
- Monitor contention, thread park và synchronization.
- File I/O, socket I/O và một số sự kiện hệ điều hành/runtime.
- Class loading, compilation, deoptimization và exception events.
- Metadata về JVM, recording configuration và các event type đã ghi.

Không phải recording nào cũng chứa tất cả loại event. Tập event phụ thuộc JDK, recording settings, profile, duration, threshold, custom events và phiên bản runtime.

### 1.1. JMC làm gì?

JMC giúp:

- Mở và xem metadata của một JFR recording.
- Hiển thị tổng quan về JVM, heap, GC, threads và hoạt động ứng dụng.
- Chọn một khoảng thời gian trên timeline để giới hạn phân tích.
- Lọc, sắp xếp và nhóm event theo loại, thread, class, stack trace hoặc field.
- Xem call stack của sample/event khi recording có stack trace.
- Tạo rule hoặc automated analysis để phát hiện một số mẫu đáng chú ý.
- So sánh recording hoặc export dữ liệu tùy phiên bản/công cụ.

JMC không tự suy ra nguyên nhân business của mọi vấn đề. Nó cung cấp bằng chứng runtime; người phân tích cần kết hợp với request trace, application log, metrics và hiểu biết về workload.

## 2. Recording JFR trước khi mở JMC

JMC chỉ phân tích được những gì recording đã thu thập. Vì vậy, chất lượng phân tích phụ thuộc vào cách recording được tạo.

### 2.1. Bắt đầu recording bằng jcmd

Trên JDK có hỗ trợ JFR, có thể bắt recording bằng:

~~~bash
jcmd <pid> JFR.start name=production-profile settings=profile duration=5m filename=production-profile.jfr
~~~

Các tham số minh họa:

- `name`: tên recording trong JVM.
- `settings`: cấu hình event preset, thường gặp là `default` hoặc `profile`.
- `duration`: thời gian ghi, ví dụ `5m`.
- `filename`: đường dẫn file recording khi hoàn tất theo lệnh/phiên bản hỗ trợ.

Kiểm tra lệnh thực tế:

~~~bash
jcmd <pid> JFR.help
jcmd <pid> help JFR.start
~~~

Tên command và tham số có thể thay đổi theo JDK. Nếu muốn điều khiển recording theo nhiều bước, có thể dùng:

~~~bash
jcmd <pid> JFR.start name=incident settings=profile
jcmd <pid> JFR.check
jcmd <pid> JFR.dump name=incident filename=incident.jfr
jcmd <pid> JFR.stop name=incident
~~~

`JFR.dump` tạo snapshot recording đang chạy; `JFR.stop` kết thúc recording. Kiểm tra cú pháp và hành vi file output trên đúng JDK trước khi dùng trong runbook.

### 2.2. Recording settings

Các preset thường gặp:

- **default:** mức thu thập hướng đến quan sát liên tục với overhead thấp trong nhiều workload.
- **profile:** thu thập chi tiết hơn để điều tra performance, thường có nhiều event/sample hơn.

Đây là mô tả khái quát; event, threshold và period cụ thể phụ thuộc JDK và file cấu hình. Có thể tạo custom settings để bật event cần thiết hoặc thay đổi threshold/stack trace.

Chọn profile quá nặng có thể tăng overhead, dung lượng file và lượng dữ liệu cần phân tích. Bắt đầu bằng recording phù hợp với câu hỏi chẩn đoán; tăng độ chi tiết khi đã biết cần event nào.

### 2.3. Thời lượng và dung lượng

Recording dài cung cấp bối cảnh rộng nhưng tạo file lớn và nhiều event. Recording ngắn có thể bỏ lỡ chu kỳ định kỳ, burst hoặc hiện tượng chỉ xảy ra khi tải tăng.

Khi chọn duration, cân nhắc:

- Tần suất triệu chứng.
- Độ dài một chu kỳ GC hoặc batch.
- Thời gian từ khi request bắt đầu đến khi hoàn tất.
- Số lượng event và stack trace.
- Dung lượng lưu trữ và thời gian xử lý recording.

Nếu dùng continuous recording với max age/max size, dữ liệu cũ có thể bị loại theo cấu hình. Hãy xác minh recording bao phủ đúng khoảng sự cố trước khi phân tích.

## 3. Mở recording trong Java Mission Control

Một quy trình cơ bản:

1. Mở JMC tương thích với định dạng/JDK recording.
2. Dùng chức năng mở file để chọn file `.jfr`.
3. Chờ JMC đọc metadata và dựng các trang phân tích.
4. Xem recording metadata: JVM, JDK version, start time, duration và recording settings.
5. Mở overview trước để hiểu tình trạng chung.
6. Chọn time range có triệu chứng rồi chuyển sang các trang event chi tiết.

JMC có thể được phân phối riêng với JDK tùy vendor/version. Không nhất thiết phải cài JMC cùng thư mục với JVM đang chạy, nhưng phiên bản JMC nên hỗ trợ recording được tạo bởi JDK đích.

### 3.1. Kiểm tra metadata trước khi đọc biểu đồ

Trước khi kết luận, xác nhận:

- Recording có đúng process/service không?
- JDK vendor và version nào tạo file?
- Start time và end time có khớp cửa sổ sự cố không?
- Recording duration có đủ dài để bao phủ triệu chứng không?
- Settings là default, profile hay custom?
- Có cảnh báo về lost events, recording truncation hoặc event không được ghi không?
- Có custom event hoặc plugin cần thiết để giải nghĩa field không?

Nếu timestamp lệch timezone hoặc clock của host không đồng bộ, đối chiếu với log và distributed trace có thể sai. Ghi nhận timezone, clock source và offset khi ghép nhiều nguồn dữ liệu.

## 4. Hiểu trục thời gian

Timeline trong JMC biểu diễn thời gian của recording từ lúc bắt đầu đến khi kết thúc. Tùy view, nó có thể hiển thị hoạt động theo event category, thread hoặc metric.

Các thành phần thường gặp:

- **Time axis:** vị trí thời gian trong recording.
- **Range/selection:** khoảng được chọn để lọc hoặc phân tích.
- **Event marker:** event tức thời hoặc event có timestamp.
- **Duration bar:** event kéo dài trong một khoảng thời gian.
- **Series/track:** chuỗi event hoặc metric theo loại/thread.
- **Overview chart:** biểu đồ tổng quan về một metric theo thời gian.

~~~mermaid
gantt
    title Ví dụ timeline của một recording
    dateFormat HH:mm:ss
    axisFormat %H:%M:%S
    section Application
    Request burst       :a1, 10:00:00, 30s
    CPU-heavy phase     :a2, 10:00:08, 12s
    section JVM
    Young GC            :b1, 10:00:12, 1200ms
    Monitor contention  :b2, 10:00:18, 4s
    section I/O
    Slow file read      :c1, 10:00:22, 5s
~~~

Sơ đồ trên chỉ minh họa cách các hoạt động có thể chồng lấn. Timeline thật dùng timestamp/duration trong recording; không phải mọi event đều có duration hoặc được hiển thị trên cùng một track.

### 4.1. Event tức thời và event có duration

Một event có thể là:

- **Instant event:** ghi nhận một thời điểm, ví dụ một số exception hoặc marker.
- **Duration event:** có start time và end time/duration, ví dụ file read, socket read, monitor wait hoặc GC phase tùy event model.
- **Sample event:** một mẫu tại thời điểm lấy mẫu, ví dụ execution sample hoặc allocation sample.

Không được đọc một sample như thể nó là toàn bộ thời gian method đã chạy. Execution sample cho biết thread đang ở stack nào tại thời điểm sample; nhiều sample cùng stack làm tăng bằng chứng rằng stack đó tiêu tốn CPU.

### 4.2. Timestamp và duration

Với event có duration:

- Start time cho biết lúc hoạt động bắt đầu.
- End time hoặc duration cho biết lúc hoàn tất/thời gian kéo dài.
- Event có thể chồng lấn với GC, lock wait hoặc I/O khác.

Với event sample:

- Timestamp là lúc sample được ghi.
- Không có nghĩa method chỉ chạy trong đúng một thời điểm đó.
- Tần suất sample ảnh hưởng độ phân giải và xác suất quan sát.

JFR event có thể lưu timestamp tương đối theo recording và metadata thời gian. Khi đối chiếu với log ngoài JVM, dùng timestamp đã chuẩn hóa và chú ý timezone/clock drift.

## 5. Chọn time range đúng cách

Time range là công cụ quan trọng nhất khi đọc JMC. Thay vì xem toàn bộ recording cùng lúc, hãy chọn khoảng chứa triệu chứng và phân tích các event trong khoảng đó.

Quy trình:

1. Nhìn overview để tìm spike hoặc khoảng bất thường.
2. Đánh dấu thời điểm bắt đầu và kết thúc của triệu chứng.
3. Chọn một range bao phủ cả trước, trong và sau sự kiện.
4. Kiểm tra event count và metric trong range.
5. Thu hẹp range để xem chi tiết một pause, stall hoặc burst.
6. Mở rộng range trở lại để kiểm tra bối cảnh và nguyên nhân xuất hiện trước đó.

Ví dụ, nếu p99 request tăng trong khoảng 30 giây, đừng chỉ chọn đúng 30 giây đó. Hãy xem thêm một khoảng trước đó để tìm allocation burst, class loading, lock contention hoặc GC cycle có thể dẫn đến vấn đề.

### 5.1. Range quá hẹp

Nếu chọn đúng vài millisecond quanh một spike, có thể bỏ lỡ:

- Allocation tăng từ trước.
- Concurrent GC cycle khởi động sớm hơn.
- Thread pool queue tăng dần.
- Lock owner giữ monitor từ trước.
- Request đã chờ downstream trước khi bị pause.

Range hẹp hữu ích để phân tích event chi tiết nhưng không đủ cho quan hệ nhân quả.

### 5.2. Range quá rộng

Nếu chọn toàn bộ recording dài hàng giờ, event table có thể quá lớn và biểu đồ tổng hợp che mất burst ngắn. Hãy dùng overview để tìm vùng nghi vấn rồi lọc theo time range.

### 5.3. Giữ bối cảnh trước và sau

Một pattern hữu ích là ba vùng:

~~~text
Trước triệu chứng      Trong triệu chứng        Sau triệu chứng
------------------|------------------------|-------------------
Tác nhân có thể có   Hiện tượng quan sát      Recovery / hậu quả
~~~

Ví dụ:

- Trước: allocation rate tăng và old occupancy tăng.
- Trong: GC pause dài, request latency tăng.
- Sau: heap giảm, latency phục hồi hoặc vẫn tiếp tục tăng.

Đây là cách tổ chức câu hỏi. Chỉ khi event và metric hỗ trợ mới kết luận có quan hệ.

## 6. Đọc Overview trước các trang chi tiết

Overview cung cấp cái nhìn nhanh về recording. Các mục hiển thị thay đổi theo JMC version và recording settings, nhưng thường có thể tìm thấy các nhóm:

- JVM/recording metadata.
- CPU load hoặc execution activity.
- Heap usage và garbage collection.
- Allocation.
- Thread activity và contention.
- I/O hoặc exception.
- Class loading và compiler activity.

Hãy dùng overview để phát hiện khoảng bất thường, không dùng một biểu đồ duy nhất để kết luận.

### 6.1. CPU và load

Phân biệt:

- **Process CPU/load:** mức tiêu thụ CPU của process hoặc hệ thống.
- **Execution samples:** stack của thread được lấy mẫu trong lúc chạy.
- **Thread state:** thread đang RUNNABLE, BLOCKED, WAITING hay trạng thái khác.

CPU cao có thể do application code, GC, JIT compilation hoặc native code. Cần xem stack samples và thread identity để tách các nguồn.

### 6.2. Heap và GC

Biểu đồ heap có thể cho thấy used heap tăng, giảm sau GC hoặc tăng dần qua recording. Đối chiếu:

- Heap used/committed/max.
- GC pause và concurrent phases.
- Allocation rate.
- Heap after GC hoặc live data.

Heap used tăng trong lúc workload hoạt động là bình thường. Xu hướng after-GC tăng liên tục mới đáng chú ý khi đi cùng bằng chứng retention.

### 6.3. Thread activity

Xem số thread, trạng thái và thời gian hoạt động. Một thread ở WAITING không nhất thiết là vấn đề; thread pool thường có worker chờ task. Tập trung vào thread có trạng thái bất thường, stack lặp lại hoặc contention trùng với latency spike.

## 7. Event Browser và bộ lọc

Event Browser (hoặc trang tương đương theo phiên bản JMC) cho phép duyệt event đã ghi. Mỗi event type có các field riêng, chẳng hạn:

- Start time hoặc timestamp.
- Duration.
- Event/thread name và thread ID.
- Class, method hoặc resource liên quan.
- Bytes, count, size hoặc status.
- Stack trace nếu event cấu hình có ghi.

### 7.1. Lọc theo thời gian

Áp dụng time range đã chọn để chỉ xem event trong khoảng. Kiểm tra số lượng event sau khi lọc để chắc chắn không vô tình loại hết dữ liệu hoặc chọn nhầm khoảng.

### 7.2. Lọc theo event type

Chỉ bật nhóm event liên quan đến giả thuyết:

- CPU: execution samples, thread CPU load.
- GC: garbage collection, phases, heap summary.
- Allocation: allocation in TLAB/outside TLAB hoặc allocation sample tùy JDK.
- Lock: Java monitor enter/wait, thread park.
- I/O: file read/write, socket read/write.
- Runtime: class loading, compilation, deoptimization, exception.

Không phải recording nào cũng chứa từng event type. Nếu một bảng trống, kiểm tra settings và event availability trước khi kết luận sự kiện không xảy ra.

### 7.3. Group và sort

Các phép nhóm thường hữu ích:

- Theo thread: thread nào tạo event nhiều hoặc chiếm duration lớn?
- Theo stack trace: call path nào xuất hiện lặp lại?
- Theo class: class nào tạo nhiều object?
- Theo event type: nhóm hoạt động nào chiếm thời gian?
- Theo duration/size: event nào có giá trị lớn nhất?

Khi sort theo duration, nhớ kiểm tra tổng thời gian và số lượng event. Một event rất dài có thể là outlier; hàng nghìn event ngắn cũng có thể tạo tổng overhead đáng kể.

## 8. Phân tích CPU bằng execution samples

Execution sampling ghi lại stack của thread đang thực thi tại các thời điểm lấy mẫu. Trong JMC, có thể xem top methods, call tree hoặc stack trace theo recording/range.

Quy trình:

1. Chọn range có CPU hoặc latency bất thường.
2. Mở view execution/threads phù hợp.
3. Lọc thread thuộc application, GC, compiler hoặc service worker.
4. Xem top methods theo sample count/weight.
5. Mở call tree và stack trace để tìm call path.
6. So sánh với range bình thường hoặc recording baseline.

### 8.1. Sample count không phải số lần gọi

Nếu method xuất hiện trong 30% execution samples, điều đó không có nghĩa method được gọi đúng 30 lần trong 100 request. Nó cho biết stack chứa method xuất hiện trong tỷ lệ mẫu đó theo sampling configuration.

Sampling có thể bỏ lỡ method ngắn hoặc burst rất ngắn. Một method xuất hiện ít sample vẫn có thể quan trọng nếu mỗi lần gọi có latency cao hoặc nằm trên critical path.

### 8.2. Inclusive và self time

Khi JMC hiển thị call tree:

- **Self time/weight:** phần sample được quy cho frame/method đó trực tiếp.
- **Inclusive time/weight:** bao gồm cả phần công việc của các method được gọi bên dưới.

Một method wrapper có inclusive weight cao nhưng self weight thấp có thể chỉ là đường dẫn đến method tốn CPU ở sâu hơn. Tìm frame có self weight đáng kể để hiểu nơi thực sự tiêu thụ CPU.

### 8.3. Application CPU hay GC/JIT CPU?

Nếu process CPU tăng, phân loại stack theo thread:

- Application worker: business logic, serialization, parsing, compression.
- GC worker: marking, evacuation, reference processing.
- Compiler thread: JIT compilation.
- VM/service thread: runtime housekeeping.
- Native frame: JNI hoặc thư viện native.

Tách các nhóm này trước khi kết luận ứng dụng có một hot method. Nếu GC chiếm CPU, cần phân tích allocation/live set; nếu compiler thread tăng trong startup, có thể là warm-up/JIT.

## 9. Phân tích thread và trạng thái

JMC có thể hiển thị thread timeline, thread state hoặc các event liên quan đến thread. Tùy event settings, mức chi tiết có thể khác.

Một số câu hỏi:

- Thread nào hoạt động trong time range?
- Thread nào có nhiều execution samples?
- Thread nào chờ monitor hoặc park?
- Thread nào đang thực hiện I/O?
- Có burst thread creation không?
- Có thread pool worker nào bị block lâu?

### 9.1. RUNNABLE không đồng nghĩa CPU-bound

Thread state trong JVM là một góc nhìn runtime, không phải phép đo CPU. Dùng execution samples hoặc OS/JFR CPU metrics để xác định CPU consumption. Một thread RUNNABLE có thể đang ở native operation.

### 9.2. WAITING và TIMED_WAITING

Thread chờ queue, condition, future hoặc timer có thể là hành vi bình thường. Cần xem duration, stack và số thread cùng chờ. Nếu tất cả worker của pool cùng chờ một downstream future, throughput có thể giảm dù CPU thấp.

### 9.3. Thread lifecycle

Thread mới tạo và kết thúc liên tục có thể gây chi phí scheduling, stack memory và GC root scanning. Đối chiếu thread count, thread start/end events (nếu được ghi) và thread pool metrics.

## 10. Phân tích GC trên timeline

GC events trong JFR cho phép đối chiếu thời gian collection với hoạt động ứng dụng. Tùy collector/JDK, recording có thể chứa:

- Garbage collection event.
- GC phase events.
- Heap summary.
- Metaspace summary.
- Allocation events/samples.
- Evacuation, promotion hoặc concurrent phase metadata.

### 10.1. Tìm pause trùng với latency

1. Chọn time range request latency tăng.
2. Xem GC event và duration trong cùng khoảng.
3. Xem thread execution và thread states.
4. So sánh heap before/after và allocation rate.
5. Đối chiếu request trace để xác định request nào bị ảnh hưởng.

Một GC pause trùng timestamp với latency spike là bằng chứng tương quan. Để kết luận GC gây ra latency, cần xác định request có bị dừng/chờ trong pause hay bị tác động bởi GC CPU/memory bandwidth.

### 10.2. Pause và concurrent phase

Một collector có thể có cả pause và concurrent work. Concurrent work không nhất thiết dừng application threads nhưng có thể cạnh tranh CPU và memory bandwidth. Khi đọc timeline, phân biệt duration của GC phase với duration của stop-the-world pause.

### 10.3. Allocation và live set

Allocation event/sample có thể giúp tìm class hoặc stack tạo object. Heap summary/after-GC cho biết dữ liệu còn sống ở các mốc được ghi.

Phân biệt:

- **Allocation churn:** tạo nhiều object nhưng phần lớn chết sớm.
- **Retention:** object tiếp tục reachable và giữ heap sau GC.
- **Native memory:** không nhất thiết xuất hiện đầy đủ trong Java heap events.

JFR allocation sampling không phải lúc nào cũng ghi mọi allocation. Dùng nó để tìm xu hướng/call path, rồi xác minh bằng histogram, heap dump hoặc metrics khi cần.

## 11. Phân tích allocation theo class và stack

Khi allocation rate cao:

1. Chọn khoảng có allocation spike.
2. Mở allocation view/event type tương ứng.
3. Nhóm theo class để tìm object type tạo nhiều.
4. Nhóm theo stack trace để tìm call path.
5. Kiểm tra kích thước và số lượng mẫu.
6. Đối chiếu với GC frequency và CPU.

Ví dụ, nhiều `byte[]` có thể đến từ serialization, network buffers, compression hoặc copy dữ liệu. Tên class không đủ để xác định nguyên nhân; stack trace và call site mới giúp thu hẹp.

### 11.1. Allocation in TLAB và outside TLAB

HotSpot có thể ghi các event allocation trong TLAB và ngoài TLAB:

- **TLAB:** thread-local allocation buffer, nơi nhiều object nhỏ được cấp phát nhanh.
- **Outside TLAB:** allocation không dùng vùng TLAB hiện tại, thường đáng chú ý với object lớn hoặc khi TLAB không phù hợp.

Không phải mọi allocation đều được ghi như một event riêng. Event có thể được sample hoặc threshold theo settings. Tổng bytes trong JFR vì thế không nhất thiết bằng chính xác mọi byte ứng dụng đã cấp phát.

## 12. Phân tích lock contention và thread park

Monitor contention xảy ra khi thread phải chờ lấy monitor đang được thread khác giữ. JFR có thể ghi các event liên quan đến monitor enter/wait hoặc thread park tùy settings.

Quy trình:

1. Chọn khoảng latency tăng.
2. Lọc event monitor contention/park.
3. Sort theo duration.
4. Nhóm theo monitor class/address hoặc stack nếu có.
5. Xác định thread chờ và stack tại thời điểm chờ.
6. Tìm thread owner trong thread dump hoặc event liên quan.
7. Kiểm tra lock có được giữ qua I/O hoặc xử lý lâu không.

### 12.1. Wait time và hold time khác nhau

- **Wait time:** thời gian thread chờ để lấy lock hoặc điều kiện.
- **Hold time:** thời gian thread sở hữu lock.

Một event contention có thể cho biết thời gian chờ, nhưng không phải lúc nào cũng cung cấp đầy đủ hold duration của owner. Cần ghép event, stack trace và thread dump để hiểu owner đang làm gì.

### 12.2. Thread park không luôn là lỗi

Thread pool worker park khi không có task là bình thường. Park duration chỉ đáng nghi khi:

- Thread quan trọng bị park trên critical path.
- Nhiều worker cùng park chờ một dependency.
- Park xảy ra cùng queue growth hoặc request timeout.
- Stack cho thấy chờ lock/future/condition không được giải phóng.

## 13. Phân tích file I/O và socket I/O

JFR có thể ghi một số event file read/write và socket read/write. Event có thể có duration, bytes, path/host/port hoặc stack tùy JDK/settings.

Khi đọc:

- Sort theo duration để tìm thao tác chậm.
- Sort theo bytes để tìm transfer lớn.
- Nhóm theo file path hoặc remote endpoint.
- Xem thread và stack trace.
- So sánh với application logs và downstream metrics.

### 13.1. File I/O

Một file read chậm có thể do filesystem, storage, page fault, antivirus, network filesystem hoặc lock ở application layer. JFR event là dấu hiệu hoạt động, không tự chứng minh storage là nguyên nhân cuối cùng.

### 13.2. Socket I/O

Socket read/write event có thể giúp tìm endpoint có duration dài hoặc lượng dữ liệu lớn. Đối chiếu với network latency, server-side logs, timeout và retry. Một thread chờ response lâu có thể làm cạn worker pool mà CPU vẫn thấp.

### 13.3. Event không xuất hiện không có nghĩa không có I/O

Event có thể không được bật, không vượt threshold, không được hỗ trợ trên runtime hoặc đi qua native/library path không được instrument như mong đợi. Xác minh recording settings và bổ sung OS/network telemetry nếu cần.

## 14. Class loading, JIT compilation và deoptimization

JFR có thể ghi các sự kiện class loading, compilation và deoptimization tùy cấu hình.

### 14.1. Class loading

Quan sát:

- Class load/unload count.
- Class load duration.
- Class loader liên quan.
- Stack trace hoặc initiating thread nếu có.

Một burst class loading khi startup có thể bình thường. Nếu class count tiếp tục tăng sau mỗi lần reload plugin, hãy điều tra classloader lifecycle và object giữ classloader.

### 14.2. JIT compilation

Compilation event giúp thấy:

- Method nào được compile.
- Compiler/tier nếu event cung cấp.
- Compilation duration.
- Compilation thread.
- Code cache hoặc compiler activity qua event/metrics tương ứng.

JIT compilation có thể tăng CPU trong warm-up. Khi phân tích production steady state, phân biệt startup warm-up với compilation liên tục do workload thay đổi hoặc method churn.

### 14.3. Deoptimization

Deoptimization đưa execution từ compiled code về interpreter hoặc mức thực thi khác khi một assumption của compiled code không còn hợp lệ. Event deoptimization có thể giúp tìm method/trigger theo khả năng recording.

Một deoptimization event đơn lẻ không chứng minh performance regression. Hãy xem tần suất, method, recompilation sau đó và tương quan với latency/CPU.

## 15. Exceptions và các event runtime khác

JFR có thể ghi exception statistics hoặc exception events tùy settings. Event có thể bao gồm class exception, message, thread và stack trace, nhưng không phải recording nào cũng thu mọi exception chi tiết.

Dùng để:

- Tìm exception xảy ra dày trong một time range.
- Nhận diện stack tạo exception lặp lại.
- Tương quan exception burst với latency hoặc retry.

Không coi mọi exception là lỗi nghiêm trọng. Một số framework dùng exception cho control flow, nhưng exception quá nhiều vẫn có thể tạo CPU/allocation overhead.

## 16. Đọc stack trace và event payload

Stack trace trong JFR thường mô tả call path tại thời điểm event/sample được ghi. Khi đọc:

1. Xác định thread và event type.
2. Xem frame trên cùng là nơi event được ghi hay method đang thực thi.
3. Đi xuống stack để tìm caller thuộc ứng dụng.
4. Phân biệt framework/runtime frame với application frame.
5. Mở source hoặc symbol tương ứng nếu có.

Stack trace có thể bị giới hạn độ sâu, thiếu symbol hoặc không được ghi nếu settings tắt stack trace. Không có stack trace không có nghĩa event vô ích; các field như thread, class, duration, bytes vẫn có thể giúp lọc.

### 16.1. Thread identity

Tên thread có thể giống nhau hoặc được tái sử dụng. Khi có thể, dùng thread ID và đối chiếu với thread dump trong cùng process/recording. Không dựa vào tên như `pool-1-thread-3` nếu ứng dụng có nhiều pool trùng tên.

### 16.2. Event threshold

Một số duration event chỉ được ghi khi duration vượt threshold để giảm overhead và kích thước recording. Nếu không thấy event ngắn, điều đó không chứng minh thao tác không xảy ra. Kiểm tra threshold trong settings trước khi diễn giải event count.

## 17. Tương quan nhiều nhóm sự kiện

Điểm mạnh của JMC là đặt nhiều tín hiệu lên cùng một timeline. Ví dụ khi request latency tăng:

~~~mermaid
flowchart TD
    A["Latency spike"] --> B{"Có GC pause trùng thời điểm?"}
    B -- "Có" --> C["Kiểm tra pause, heap, allocation"]
    B -- "Không" --> D{"Có CPU samples tập trung?"}
    D -- "Có" --> E["Xem hot stack và thread"]
    D -- "Không" --> F{"Có monitor/park wait?"}
    F -- "Có" --> G["Xem lock owner và wait duration"]
    F -- "Không" --> H{"Có I/O duration dài?"}
    H -- "Có" --> I["Đối chiếu endpoint/file và downstream"]
    H -- "Không" --> J["Kiểm tra queue, scheduler, event coverage"]
~~~

Sơ đồ là cây câu hỏi gợi ý. Nhiều nguyên nhân có thể xảy ra đồng thời; không nên dừng ở nhánh đầu tiên có tín hiệu.

### 17.1. Ví dụ: latency tăng cùng GC

Giả sử trong range 14:02:10–14:02:25:

- Request p99 tăng từ 120 ms lên 900 ms.
- JFR ghi một GC pause 650 ms.
- Heap used trước GC cao và giảm đáng kể sau GC.
- Allocation rate tăng trong 30 giây trước đó.

Giả thuyết ban đầu: allocation burst làm heap pressure tăng, dẫn đến pause và kéo dài request đang chạy. Cần kiểm tra thêm:

- Request nào overlap với pause?
- Allocation stack nào tăng?
- Live set sau GC có tăng hay giảm?
- Có Full GC/evacuation issue không?
- Có CPU throttling hay concurrent GC overhead không?

Chỉ khi request timeline overlap và các bằng chứng phù hợp mới kết luận GC là nguyên nhân chính.

### 17.2. Ví dụ: CPU cao nhưng pause thấp

Timeline cho thấy:

- GC pause nhỏ.
- CPU execution samples tập trung vào JSON serialization.
- Application worker threads chiếm phần lớn samples.
- Allocation samples có nhiều byte array và temporary String.

Giả thuyết: serialization vừa tiêu thụ CPU vừa tạo nhiều object. Hướng xử lý là profile call path, giảm copy/temporary object hoặc tối ưu serialization. Đổi collector có thể không giải quyết gốc rễ.

### 17.3. Ví dụ: CPU thấp nhưng request vẫn chậm

Timeline cho thấy:

- CPU samples thấp.
- Nhiều worker park/wait.
- Socket read duration dài với một endpoint.
- Request queue tăng.

Giả thuyết: downstream/network latency làm worker chờ và cạn pool. Cần kiểm tra dependency, timeout, connection pool và retry policy thay vì chỉ tune GC.

## 18. Phân biệt tương quan và quan hệ nhân quả

Hai event cùng xuất hiện trong một time range không đủ chứng minh event thứ nhất gây event thứ hai. Khi phân tích:

- Kiểm tra event nào bắt đầu trước.
- Xem duration có overlap hay không.
- Xác định thread nào bị ảnh hưởng.
- So sánh range bình thường với range lỗi.
- Đối chiếu application metrics/logs/traces.
- Tạo một giả thuyết có thể kiểm chứng bằng workload hoặc recording khác.

Ví dụ, GC pause và latency spike cùng lúc có thể liên quan trực tiếp. Nhưng nếu request đã chờ DB trước pause, phần lớn latency có thể do DB. Ngược lại, concurrent GC không tạo pause lớn nhưng có thể làm CPU contention tăng.

## 19. So sánh recording bình thường và recording lỗi

So sánh hai recording có ích khi:

- Cùng JDK/vendor và cấu hình recording tương đương.
- Cùng application build.
- Workload/offered load gần nhau.
- Time range tương ứng cùng giai đoạn xử lý.
- Event settings và sampling period không khác đáng kể.

Các chỉ số nên so sánh:

| Nhóm | So sánh |
|---|---|
| CPU | Execution sample distribution, top stacks, process CPU |
| GC | Pause distribution, collection count, heap after GC |
| Allocation | Bytes/sample theo class và stack |
| Threads | Thread count, state distribution, contention |
| I/O | Duration, bytes và endpoint/file |
| Compiler | Compilation/deoptimization frequency |
| Exceptions | Event count, class và stack |

Không so sánh sample count trực tiếp nếu recording duration hoặc sampling period khác nhau. Chuẩn hóa theo thời gian, request count hoặc workload tương ứng.

## 20. Recording settings và event coverage

Nếu JMC không hiển thị event mong đợi, kiểm tra recording settings:

- Event type có được enabled không?
- Stack trace có được bật cho event đó không?
- Threshold có loại event ngắn không?
- Period của sampling có quá thưa không?
- Recording có bị giới hạn size/age?
- Runtime có hỗ trợ event trên phiên bản đó không?
- Có event bị lost hoặc dropped không?

Custom JFR configuration có thể được tạo để tăng chi tiết một nhóm event. Hãy chỉ bật event cần thiết, chọn threshold hợp lý và thử overhead trên môi trường đại diện.

### 20.1. Sampling period

Execution sampling thường lấy mẫu theo chu kỳ. Chu kỳ dày hơn có thể tăng độ phân giải nhưng cũng tăng event volume và overhead. Chu kỳ thưa hơn giảm dữ liệu nhưng có thể bỏ lỡ method ngắn hoặc burst.

Không diễn giải sample count như phép đếm chính xác số lần gọi. Dùng sampling để định vị hot path, sau đó dùng benchmark, instrumentation hoặc profiler phù hợp để đo chi tiết.

### 20.2. Lost events và recording truncation

Nếu recording báo lost events hoặc file bị cắt, event count có thể không đại diện cho toàn bộ hoạt động. Kiểm tra recording metadata và warning trước khi dùng dữ liệu để kết luận. Nếu dữ liệu không đủ, ghi lại một recording mới với settings/duration phù hợp.

## 21. Tạo báo cáo phân tích từ JMC

Một báo cáo hữu ích nên ngắn gọn nhưng có thể kiểm chứng:

1. **Bối cảnh:** service, build, JDK, collector, workload và thời điểm.
2. **Triệu chứng:** latency, CPU, heap hoặc error metric.
3. **Recording:** duration, settings, event coverage và lost-event status.
4. **Time range:** khoảng được chọn và lý do.
5. **Quan sát:** event, duration, thread, stack và metric cụ thể.
6. **Giả thuyết:** quan hệ có thể giải thích hiện tượng.
7. **Giới hạn:** event thiếu, threshold, sampling và dữ liệu không có.
8. **Bước kiểm chứng:** benchmark, recording tiếp theo hoặc thay đổi có kiểm soát.

Tránh báo cáo kiểu “JFR cho thấy GC chậm” mà không nêu event/phase, duration, range và ảnh hưởng tới request.

## 22. Quy trình thực hành từ đầu đến cuối

Giả sử một Java API có p99 tăng đột biến:

### Bước 1: Thu thập bối cảnh

Ghi timestamp, timezone, service instance, build, JDK, collector, traffic, request p99/p99.9, CPU, memory và error rate.

### Bước 2: Tạo recording

~~~bash
jcmd <pid> JFR.start name=latency-investigation settings=profile duration=5m filename=latency-investigation.jfr
~~~

Nếu recording đang chạy liên tục, dùng `JFR.dump` để lưu snapshot phù hợp. Kiểm tra cú pháp trên JDK cụ thể.

### Bước 3: Mở trong JMC

Mở file, xác minh metadata và xem overview. Kiểm tra duration, JDK, settings và lost events.

### Bước 4: Chọn range

Chọn vùng bao phủ trước, trong và sau latency spike. Ghi lại mốc thời gian và tương quan với request metrics.

### Bước 5: Phân tích theo thứ tự

1. CPU/execution samples.
2. Thread state và contention.
3. GC pause, heap và allocation.
4. File/socket I/O.
5. Class loading, JIT và exception events.

Thứ tự có thể thay đổi theo triệu chứng. Nếu đã biết downstream I/O chậm, bắt đầu từ I/O thay vì luôn bắt đầu với GC.

### Bước 6: Mở stack/event chi tiết

Với event đáng chú ý, xem thread, duration, stack, class, bytes và các field liên quan. Phân biệt event tức thời với sample và duration event.

### Bước 7: Hình thành giả thuyết

Viết một giả thuyết cụ thể, ví dụ: “Trong range lỗi, worker threads dành phần lớn thời gian chờ socket read tới endpoint X; CPU và GC không tăng tương ứng.”

### Bước 8: Kiểm chứng

Đối chiếu trace/log của endpoint, đo timeout/retry/connection pool hoặc chạy recording mới sau một thay đổi có kiểm soát.

## 23. Những giới hạn của JMC/JFR

- JFR chỉ chứa event đã được bật và thu thập trong recording.
- Sampling không phải tracing từng method invocation.
- Event threshold có thể bỏ qua event ngắn.
- Stack trace có thể bị giới hạn hoặc không có.
- Native code và hoạt động ngoài JVM có thể cần profiler/OS tool riêng.
- Heap dump và JFR trả lời câu hỏi khác nhau; JFR không thay heap graph đầy đủ.
- JMC view và event schema thay đổi theo phiên bản.
- Recording dài hoặc profile chi tiết có thể tạo file lớn và overhead.
- Một event correlation không chứng minh causal relationship.
- JFR không tự biết ngữ nghĩa của request, transaction hoặc business operation nếu ứng dụng không phát custom event.

## 24. Bảo vệ dữ liệu recording

JFR có thể chứa class name, method name, file path, host/port, stack trace, application arguments, thread name và một số payload/field tùy event. Xem recording như artifact chẩn đoán nội bộ:

- Lưu ở vị trí có quyền truy cập hạn chế.
- Không gửi recording ra ngoài nếu chưa được phép.
- Redact thông tin nhạy cảm khi trích dẫn hoặc chia sẻ kết quả.
- Đặt retention và xóa recording theo chính sách.
- Hạn chế bật event custom có payload nhạy cảm.

Không mặc định rằng file `.jfr` không có dữ liệu nhạy cảm chỉ vì nó không phải heap dump.

## 25. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| JMC tự thu thập dữ liệu khi mở file | JFR recording phải được tạo trước; JMC phân tích recording |
| Mọi JFR recording đều có cùng event | Event phụ thuộc JDK, settings, threshold và custom configuration |
| Timeline hiển thị mọi method invocation | Execution samples là mẫu, không phải trace từng lời gọi |
| Sample count bằng số lần method được gọi | Nó phản ánh số mẫu có stack chứa method |
| RUNNABLE nghĩa là thread đang dùng CPU | Cần CPU samples/OS metrics để xác định |
| GC pause và request latency là một metric | Chúng liên quan nhưng có cách đo và phạm vi khác nhau |
| Concurrent GC không ảnh hưởng latency | Có thể cạnh tranh CPU và memory bandwidth |
| Event không xuất hiện nghĩa hoạt động không xảy ra | Event có thể tắt, bị threshold, không hỗ trợ hoặc bị lost |
| Một event dài luôn là nguyên nhân gốc | Cần stack, thread, bối cảnh và kiểm chứng |
| Stack frame trên cùng luôn là business code | Có thể là runtime/framework/native boundary |
| Heap allocation samples bằng toàn bộ allocation | Sampling/threshold có thể không ghi mọi allocation |
| JFR thay thế heap dump | JFR giúp xem hoạt động theo thời gian; heap dump giúp phân tích object graph tại snapshot |
| Recording dài luôn tốt hơn | Recording dài tăng bối cảnh nhưng cũng tăng file và dữ liệu |
| JMC view giống nhau ở mọi version | UI, event schema và tên view thay đổi theo phiên bản |

## Ghi nhớ

JFR ghi lại hoạt động JVM dưới dạng event; JMC giúp mở recording, xem overview, chọn time range và phân tích event theo timeline. Hãy xác minh metadata, duration, settings và lost events trước khi kết luận. Dùng range đủ rộng để thấy tác nhân trước triệu chứng và hậu quả sau đó, rồi thu hẹp để đọc event, thread, duration, field và stack trace.

Execution samples định vị hot path chứ không đếm chính xác method calls. Thread state cần được đối chiếu với CPU samples; GC pause cần được đối chiếu với request timeline; allocation sample cần được xác minh bằng heap/GC evidence; I/O duration cần được so với downstream telemetry. Tương quan trên timeline giúp hình thành giả thuyết, còn log, trace, metrics và thí nghiệm có kiểm soát giúp kiểm chứng quan hệ nhân quả. Recording chỉ phản ánh event đã được cấu hình và thu thập, vì vậy hãy chọn settings phù hợp, cân nhắc overhead và bảo vệ file JFR như dữ liệu chẩn đoán có thể nhạy cảm.
