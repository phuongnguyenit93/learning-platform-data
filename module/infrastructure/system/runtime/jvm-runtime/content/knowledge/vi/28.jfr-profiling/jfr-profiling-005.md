# Phân tích CPU, cấp phát, khóa, I/O và các sự kiện GC

## Mục tiêu bài học

Sau bài này, bạn có thể:

- Giải thích mô hình event, timestamp, duration, stack trace và recording của Java Flight Recorder (JFR).
- Phân tích CPU execution samples để tìm thread, method và call path tiêu thụ CPU.
- Đọc allocation events/samples để phân biệt allocation volume, allocation hot path và object retention.
- Nhận diện monitor contention, monitor wait và thread park; phân biệt lock contention với CPU saturation.
- Phân tích socket/file I/O events theo thời gian, kích thước và endpoint/path được ghi nhận.
- Đọc GC events, pause phases, concurrent phases và heap summary trong cùng timeline.
- Dùng **jcmd** và **jfr** để tạo, kiểm tra, dump, dừng và phân tích recording.
- Dùng Java Mission Control (JMC) để điều hướng các view CPU, memory, locks, I/O, threads và GC.
- Kết hợp nhiều event để hình thành giả thuyết nguyên nhân, tránh kết luận từ một event đơn lẻ.
- Chọn settings, duration và event detail phù hợp để kiểm soát overhead và bảo vệ dữ liệu production.

## 1. JFR là gì và vì sao hữu ích?

Java Flight Recorder (JFR) là hệ thống ghi nhận sự kiện của JVM và ứng dụng Java. JFR thu thập event có timestamp, duration và các trường dữ liệu tương ứng. Một số event có stack trace; một số event ghi thread, class, object type, byte count, endpoint hoặc thông tin GC tùy event.

JFR giúp điều tra những câu hỏi cần biết diễn biến theo thời gian:

- Thread nào tiêu thụ CPU trong giai đoạn latency tăng?
- Method nào tạo nhiều object hoặc tạo object lớn?
- Thread chờ monitor hay park ở đâu?
- Socket/file operation nào kéo dài?
- GC pause xảy ra lúc nào, dài bao lâu và heap thay đổi ra sao?
- CPU spike bắt đầu trước hay sau GC, lock contention hoặc I/O delay?

JFR phù hợp cho profiling và production diagnostics vì recording có thể được giới hạn bằng settings, thời gian và dung lượng. Tuy vậy, overhead không bằng zero. Cấu hình event càng dày, stack trace càng sâu và recording càng dài thì CPU, memory và disk I/O có thể tăng.

JFR là một phần của quy trình quan sát JVM. Nó bổ sung cho MXBean, GC log, thread dump, heap dump, NMT và OS/container metrics. JFR cung cấp timeline; heap dump cung cấp object graph và GC roots; thread dump cung cấp snapshot stack/lock; NMT và OS metrics giúp phân tích native memory.

## 2. Mô hình event và recording

### 2.1. Event

Mỗi JFR event có một tên và schema. Event thường chứa một số trường sau:

| Trường | Ý nghĩa |
|---|---|
| Start time | Thời điểm event bắt đầu hoặc được ghi nhận |
| Duration | Thời gian event kéo dài; event tức thời có thể không có duration đáng kể |
| Event thread | Thread liên quan đến event nếu event gắn với thread |
| Stack trace | Call stack tại thời điểm event nếu cấu hình và loại event hỗ trợ |
| Event-specific fields | Dữ liệu riêng như bytes, object class, GC cause, monitor class hoặc endpoint |

Event duration giúp xác định khoảng thời gian một thao tác kéo dài. Event timestamp giúp đối chiếu với log ứng dụng, GC log và metric dashboard. Hãy đồng bộ timezone/clock và dùng cùng mốc thời gian khi correlation.

### 2.2. Instant event và duration event

- **Instant event:** ghi nhận một sự kiện tại một thời điểm, ví dụ một số compilation hoặc class loading event.
- **Duration event:** có start time và duration, ví dụ socket read/write, file I/O, monitor enter hoặc GC phase.

Một event có duration dài không tự nó chứng minh đó là bottleneck. Cần xác định thread liên quan, thời điểm, số lần lặp lại và ảnh hưởng đến request latency.

### 2.3. Stack trace và sampling

Stack trace cho biết call path liên quan tới event. Sampling ghi nhận hoạt động theo chu kỳ hoặc theo mẫu, thay vì ghi từng instruction hay mọi thao tác.

Vì vậy:

- Sample là ước lượng thống kê về nơi execution tập trung.
- Số sample không phải số lần method được gọi chính xác.
- Sampling có thể bỏ lỡ method rất ngắn hoặc burst hiếm.
- Một event allocation sample không đồng nghĩa ghi nhận mọi object allocation.
- Cấu hình stack trace và event threshold ảnh hưởng độ chi tiết và overhead.

### 2.4. Recording

Recording là tập event được thu thập trong một khoảng thời gian, theo settings cụ thể. Recording có thể được lưu ra file **.jfr**, chạy trong thời gian giới hạn hoặc chạy dạng continuous với giới hạn dung lượng/thời gian.

Cần ghi lại:

- JDK vendor/version và build.
- Tên settings (default, profile hoặc custom).
- Thời gian bắt đầu/kết thúc.
- PID, hostname/container và application version.
- JVM flags, collector và memory/CPU limits.
- Event/threshold tùy chỉnh nếu có.

Nếu thiếu metadata này, hai recording có thể khó so sánh vì event set hoặc runtime khác nhau.

## 3. Bắt đầu và quản lý recording bằng jcmd

### 3.1. Xác định JVM

```bash
jcmd -l
jcmd <pid> VM.version
jcmd <pid> VM.command_line
```

Chạy lệnh với user có quyền attach vào JVM và trong đúng host/container PID namespace. Xác nhận PID bằng command line và thời điểm khởi động để tránh nhắm nhầm process.

### 3.2. Kiểm tra recording đang chạy

```bash
jcmd <pid> JFR.check
```

Lệnh cho biết các recording hiện có và trạng thái của chúng theo khả năng JDK.

### 3.3. Recording có thời lượng xác định

```bash
jcmd <pid> JFR.start name=runtime-profile settings=profile duration=3m filename=/secure-dumps/runtime-profile.jfr
```

Ví dụ này bắt đầu recording tên **runtime-profile**, dùng cấu hình **profile**, tự kết thúc sau ba phút và ghi file vào thư mục được bảo vệ.

Profile thường bật nhiều event hơn cấu hình nhẹ mặc định. Event set và threshold có thể thay đổi theo JDK; xem settings của đúng runtime thay vì giả định mọi phiên bản giống nhau.

### 3.4. Start, dump và stop thủ công

```bash
jcmd <pid> JFR.start name=incident settings=profile
jcmd <pid> JFR.dump name=incident filename=/secure-dumps/incident.jfr
jcmd <pid> JFR.stop name=incident
```

- **JFR.start** bắt đầu recording.
- **JFR.dump** ghi snapshot recording hiện tại ra file.
- **JFR.stop** dừng recording.
- **JFR.check** kiểm tra trạng thái recording.

Nếu chỉ dump mà không stop, recording có thể tiếp tục chạy. Hãy dừng khi không còn cần thu thập để tránh overhead và dung lượng không cần thiết.

### 3.5. Continuous recording

Continuous recording phù hợp khi sự cố khó tái hiện. Cấu hình có thể dùng disk repository hoặc buffer giới hạn, kèm giới hạn tuổi/dung lượng theo khả năng JDK.

Ví dụ minh họa:

```bash
jcmd <pid> JFR.start name=continuous settings=default disk=true maxage=30m maxsize=256m
```

Các tùy chọn và giá trị hợp lệ phụ thuộc JDK. Kiểm tra trợ giúp của JFR.start trên tiến trình. Với recording liên tục, cần biết dữ liệu cũ có thể bị ghi đè theo chính sách buffer; khi phát hiện incident, dump ngay để giữ cửa sổ liên quan.

### 3.6. Kiểm tra cú pháp theo JDK

```bash
jcmd <pid> help JFR.start
jcmd <pid> help JFR.dump
jcmd <pid> help JFR.stop
jcmd <pid> JFR.configure
```

Không phải mọi JDK/vendor đều hỗ trợ cùng option. Không sao chép một command line từ runtime khác mà chưa kiểm tra.

## 4. Phân tích CPU: execution samples và thread CPU

### 4.1. jdk.ExecutionSample

**jdk.ExecutionSample** là event sampling ghi nhận stack của thread đang thực thi Java tại thời điểm sample, tùy cấu hình và runtime. Tổng hợp các sample giúp thấy method/call path chiếm tỷ trọng lớn trong execution.

Cách diễn giải:

- Nhiều sample ở một method có thể cho thấy code path tiêu thụ CPU nhiều.
- Nhiều sample trong cùng call tree có thể chỉ ra một caller đang kích hoạt công việc nặng.
- Sample phân bố ở GC/compiler/runtime thread cần được phân biệt với application worker.
- Sample ít không chứng minh method không tốn CPU; method ngắn hoặc ít xảy ra có thể bị bỏ lỡ.

Execution samples không phải bộ đếm chính xác số lần gọi method và không đo wall-clock latency của request.

### 4.2. jdk.ThreadCPULoad và jdk.CPULoad

Tùy JDK và settings, JFR có thể ghi CPU load tổng thể hoặc theo thread. Các event này giúp đối chiếu execution sample với CPU usage.

Phân biệt:

- CPU load cao và nhiều execution sample trong application method: khả năng CPU-bound.
- CPU load thấp nhưng request chậm: xem lock wait, park, I/O, queue hoặc scheduler delay.
- CPU load cao chủ yếu ở GC/compiler thread: runtime work có thể đang chiếm CPU.
- CPU process cao nhưng Java execution samples không giải thích đủ: có thể có native code hoặc thread ngoài JVM; dùng OS/native profiler.

### 4.3. Phân tích trong JMC

Trong Java Mission Control:

1. Mở recording.
2. Chọn khoảng thời gian có CPU spike.
3. Xem Method Profiling hoặc Java Application views.
4. Sắp xếp theo sample count/weight.
5. Mở call tree để tìm caller và leaf method.
6. Lọc theo thread để phân biệt worker, GC, compiler và service thread.
7. Đối chiếu với thread CPU load và GC events.

Đừng chỉ nhìn top method toàn recording. Hãy chọn đúng cửa sổ incident và kiểm tra xem method đó có thực sự liên quan tới request chậm.

### 4.4. Ví dụ CPU-bound

Một endpoint tăng latency và CPU process gần 100%. JFR cho thấy execution samples tập trung ở **PricingEngine.calculate()** và một vòng lặp xử lý nhiều rule.

Giả thuyết cần xác minh:

- Số rule trên mỗi request có tăng không?
- Có lặp tính toán cùng dữ liệu không?
- Có thể cache kết quả hoặc giảm độ phức tạp không?
- Allocation trong cùng call path có làm GC tăng thêm không?

JFR chỉ ra nơi execution tập trung; profiler/benchmark và source review xác nhận cách sửa.

### 4.5. CPU sample không phải wall-clock profile

Một thread có thể chờ 2 giây trong socket read mà không tiêu thụ CPU trong phần lớn thời gian đó. Execution samples có thể không cho thấy socket wait là method top. Dùng I/O duration, ThreadPark, monitor events và request tracing để giải thích wall-clock latency.

## 5. Phân tích cấp phát: object allocation events

### 5.1. jdk.ObjectAllocationSample

Allocation sampling ghi nhận mẫu allocation và stack trace liên quan. Event có thể chứa class của object và trọng số/ước lượng kích thước allocation tùy JDK.

Nó hữu ích để tìm:

- Call path tạo nhiều object.
- Class allocation có volume lớn.
- Allocation burst trong một cửa sổ.
- Tạo array/buffer lớn.
- Allocation hot path có thể gây GC pressure.

Allocation sample không phải danh sách đầy đủ mọi object được tạo. Không cộng số event rồi coi là tổng allocation chính xác nếu chưa hiểu sampling weight và semantics của JDK.

### 5.2. Allocation rate và allocation pressure

Allocation rate thường được biểu diễn bằng bytes trên giây. Một workload có thể có:

- **Allocation rate cao, live set thấp:** tạo nhiều object ngắn hạn; GC có thể hoạt động thường xuyên nhưng không nhất thiết có leak.
- **Allocation rate vừa phải, live set tăng liên tục:** object bị giữ lại; cần tìm retention.
- **Allocation burst:** một thao tác tạo nhiều object trong thời gian ngắn, gây young GC hoặc latency spike.
- **Allocation object lớn:** array hoặc buffer lớn có thể làm tăng pressure và promotion.

Phân biệt allocation với retention. JFR allocation samples chỉ ra nơi tạo object; heap dump/dominator tree giúp xác định object còn sống vì reference nào.

### 5.3. Các event allocation chi tiết hơn

Tùy JDK/settings có thể gặp các event như:

- **jdk.ObjectAllocationInNewTLAB**
- **jdk.ObjectAllocationOutsideTLAB**
- **jdk.ObjectAllocationSample**

Các event có semantics và chi phí khác nhau. Event gắn với TLAB có thể được ghi khi allocation dẫn tới việc cấp phát/refill TLAB; event ngoài TLAB liên quan allocation đi qua đường ngoài TLAB. Không diễn giải chúng như một event cho mỗi object trong mọi cấu hình.

ObjectAllocationSample thường phù hợp để tìm allocation hot path với overhead có kiểm soát hơn việc ghi mọi allocation, nhưng vẫn cần đánh giá settings.

### 5.4. Phân tích allocation trong JMC

1. Mở Memory view hoặc Allocation view.
2. Chọn khoảng thời gian cần điều tra.
3. Xem allocation theo class và stack trace.
4. Xác định caller tạo nhiều bytes hoặc object.
5. Lọc theo thread nếu workload có nhiều loại worker.
6. Đối chiếu với GC events và heap occupancy.
7. Nếu nghi retention, lấy heap dump tại thời điểm phù hợp và tìm GC roots.

### 5.5. Ví dụ allocation churn

JFR cho thấy nhiều allocation byte arrays và String từ một parser. GC young collection tăng nhưng heap after GC ổn định.

Đây có thể là allocation churn thay vì leak. Hãy xem parser có tạo buffer mới cho mỗi record không, có thể tái sử dụng buffer hoặc giảm copy không, và benchmark lại throughput/CPU/GC sau sửa.

## 6. Phân tích khóa: monitor contention và thread park

### 6.1. jdk.JavaMonitorEnter

Event JavaMonitorEnter ghi nhận thread phải chờ để vào Java monitor trong trường hợp contention được ghi nhận theo settings/threshold. Event duration có thể cho thấy thời gian chờ monitor.

Cần phân biệt:

- Monitor enter nhanh, không contention: thường không tạo event duration đáng kể.
- Monitor contention kéo dài: nhiều thread chờ cùng monitor, làm giảm concurrency.
- Thread giữ monitor lâu: có thể đang làm việc trong synchronized block hoặc gọi I/O/native method khi vẫn giữ lock.

Event thường có class/identity của monitor và thread liên quan tùy JDK. Dùng stack trace để tìm điểm tranh chấp.

### 6.2. jdk.JavaMonitorWait

Event JavaMonitorWait liên quan Object.wait() và thời gian thread chờ condition trên monitor. Đây là cơ chế khác với thời gian chờ để acquire monitor.

Khi phân tích, xem:

- Thread nào gọi wait?
- Condition nào cần signal/notify?
- Có timeout hay chờ vô hạn?
- Producer/consumer có tiếp tục tiến triển?
- Thread có giữ monitor trong thời gian ngoài dự kiến không?

wait() giải phóng monitor tương ứng trong lúc chờ theo Java monitor semantics; khi được đánh thức, thread phải reacquire monitor trước khi tiếp tục.

### 6.3. jdk.ThreadPark

Event ThreadPark ghi nhận thread park/unpark activity, thường liên quan LockSupport.park() và các cấu trúc đồng bộ xây trên nó như nhiều synchronizer trong java.util.concurrent.

Park không tự động là lỗi. Thread pool worker idle, queue consumer hoặc future đang chờ có thể park bình thường. Quan tâm duration, tần suất, stack và tỷ lệ worker đang park so với worker xử lý task.

### 6.4. Monitor và synchronizer không giống nhau

- **synchronized** dùng Java monitor; monitor contention có thể xuất hiện trong JavaMonitorEnter.
- **ReentrantLock**, **Semaphore**, **CountDownLatch** và nhiều cấu trúc AQS dùng park/queue semantics; có thể xuất hiện ở ThreadPark.
- **Object.wait()** là monitor wait; không đồng nhất với LockSupport.park().

Đừng kết luận không có lock contention chỉ vì JavaMonitorEnter ít event. Hệ thống có thể chờ AQS, condition, semaphore hoặc queue.

### 6.5. Quy trình tìm lock bottleneck

1. Chọn cửa sổ có request latency tăng.
2. Xem JavaMonitorEnter, JavaMonitorWait và ThreadPark.
3. Sắp xếp theo duration hoặc tổng thời gian theo stack/thread.
4. Tìm monitor/synchronizer và call site lặp lại.
5. Xác định thread owner hoặc thread phát tín hiệu.
6. Đối chiếu thread dump để thấy lock ownership tại snapshot.
7. Kiểm tra critical section có I/O, logging, remote call hoặc tính toán dài không.
8. Xem contention có tăng theo concurrency không.
9. Sửa lock scope, lock granularity hoặc thiết kế queue.
10. Đo lại throughput, latency và event duration.

### 6.6. Ví dụ lock contention

JFR cho thấy nhiều JavaMonitorEnter kéo dài trên monitor của một cache. Stack trace chỉ ra mọi request đều vào cùng method Cache.refresh() và method này gọi HTTP service trong synchronized block.

Hướng sửa có thể là tách fetch remote khỏi critical section, dùng single-flight refresh hoặc cập nhật cache bằng snapshot/atomic swap. Cần bảo đảm consistency và tránh tạo stampede sau khi thay lock.

## 7. Phân tích I/O: socket và file events

### 7.1. Socket events

Các event phổ biến gồm:

- **jdk.SocketRead**
- **jdk.SocketWrite**

Event có thể ghi duration, bytes và endpoint/địa chỉ liên quan tùy JDK. Chúng giúp phát hiện thao tác socket kéo dài hoặc lượng I/O bất thường.

Khi phân tích socket read:

- Duration dài có thể do remote peer gửi chậm, network delay, server phía kia chưa trả dữ liệu hoặc protocol chờ thêm bytes.
- Bytes nhỏ và nhiều lần có thể chỉ ra chatty protocol hoặc buffer strategy chưa phù hợp.
- Thread có thể nằm trong native/socket read path trong khi CPU thấp.

Khi phân tích socket write:

- Duration dài có thể do socket buffer đầy, peer đọc chậm hoặc network congestion.
- Nhiều write nhỏ có thể làm tăng syscall/round-trip overhead.
- Bytes lớn và duration cao có thể phản ánh payload hoặc backpressure.

JFR socket events không thay thế packet capture hoặc network telemetry. Chúng cho góc nhìn tại JVM/JDK I/O call, không giải thích đầy đủ routing, retransmission hay kernel network behavior.

### 7.2. File events

Các event thường gặp:

- **jdk.FileRead**
- **jdk.FileWrite**

Chúng có thể ghi duration, bytes và path theo settings/JDK. Dùng để xác định file I/O kéo dài, ghi log quá nhiều hoặc thao tác đọc file lớn.

Cần xem:

- Path nào xuất hiện thường xuyên?
- Bytes mỗi operation và tổng bytes?
- Duration có tăng khi storage load tăng?
- I/O diễn ra trên request thread hay background worker?
- Có thao tác đồng bộ trong critical path không?

JFR không nhất thiết quan sát mọi native filesystem operation do thư viện ngoài JDK thực hiện. Đối chiếu OS disk metrics, native profiler và storage telemetry khi cần.

### 7.3. Threshold và event volume

I/O event có thể được cấu hình threshold để chỉ ghi thao tác đủ dài. Threshold cao làm recording nhỏ hơn nhưng có thể bỏ lỡ I/O chậm vừa phải; threshold thấp ghi nhiều event hơn và có thể tăng overhead.

Chọn threshold theo latency objective. Ví dụ, nếu request budget khoảng 200 ms, threshold 20–50 ms có thể hữu ích để khoanh vùng operation chiếm tỷ trọng lớn; đây chỉ là điểm khởi đầu để thử nghiệm, không phải giá trị mặc định.

### 7.4. Ví dụ I/O bottleneck

JFR cho thấy SocketRead duration dài trên request worker, CPU samples thấp và monitor contention không đáng kể. Đây là dấu hiệu request đang chờ remote response hơn là CPU-bound.

Đối chiếu endpoint, timeout, retry, connection pool, downstream latency và network metrics. Có thể cần timeout phù hợp, connection pooling, bulkhead hoặc xử lý bất đồng bộ; không tăng thread pool vô hạn để che thời gian chờ.

## 8. Phân tích GC events và heap behavior

### 8.1. jdk.GarbageCollection

Event GarbageCollection ghi nhận một collection, gồm thời gian và thông tin collector/cause theo schema JDK. Event giúp đặt GC vào timeline của request latency, CPU và allocation.

Các câu hỏi:

- GC xảy ra bao nhiêu lần trong incident?
- Collection duration hoặc pause duration thay đổi không?
- Cause là allocation pressure, metadata threshold, explicit request hay nguyên nhân khác?
- Collection xảy ra sau allocation burst nào?
- CPU samples có tập trung ở GC worker không?

### 8.2. Pause phases và concurrent phases

Tùy collector/JDK, JFR có các event phase như:

- **jdk.GCPhasePause**
- **jdk.GCPhaseConcurrent**
- Các phase event phân cấp hoặc chi tiết hơn.

Phân biệt:

- **Pause phase:** application thread bị dừng trong phần collection cần stop-the-world.
- **Concurrent phase:** collector làm việc đồng thời với application thread; không nhất thiết dừng toàn bộ ứng dụng.

Một GC event tổng thể có thể bao gồm nhiều phase. Đừng cộng duration của tất cả phase theo cách đơn giản rồi coi đó là tổng stop-the-world pause; phase có thể lồng nhau hoặc chạy concurrent.

### 8.3. jdk.GCHeapSummary

GC heap summary event cung cấp thông tin heap trước/sau collection theo cấu hình/JDK. Dùng nó để xem occupancy thay đổi thế nào quanh GC.

Nếu heap before GC cao nhưng after GC giảm mạnh, allocation churn có thể là một phần nguyên nhân. Nếu after GC tiếp tục tăng qua nhiều chu kỳ, live set có thể tăng hoặc object bị giữ lại. Cần xác minh bằng heap dump khi cần tìm reference path.

### 8.4. GC và safepoint correlation

GC pause thường cần phối hợp thread tại safepoint. JFR có thể ghi GC/safepoint-related events tùy JDK/settings. Nếu pause dài, tách các thành phần:

- Thời gian thread reaching safepoint.
- Thời gian VM operation/GC pause.
- Thời gian concurrent GC work.
- Thời gian application bị ảnh hưởng bởi CPU contention hoặc scheduling.

Đối chiếu unified logging với tag safepoint và gc khi cần phân tích sâu hơn. JFR cung cấp timeline tổng hợp; GC/safepoint log có thể cho detail khác.

### 8.5. Ví dụ GC pressure

JFR cho thấy allocation samples tăng mạnh trước nhiều young GC events; GC pause ngắn nhưng xảy ra dày. Heap after GC ổn định.

Giả thuyết ban đầu là allocation churn. Tìm top allocation stack, tối ưu object creation/copy và benchmark lại. Nếu heap after GC tăng dần thay vì ổn định, chuyển sang điều tra retention bằng heap dump.

## 9. Đối chiếu nhiều nhóm event trong cùng timeline

Các nhóm event chỉ có ý nghĩa đầy đủ khi đặt cạnh nhau.

| Dấu hiệu kết hợp | Giả thuyết cần kiểm tra |
|---|---|
| CPU samples tập trung ở application method, CPU load cao | CPU-bound computation hoặc thuật toán tốn kém |
| Allocation samples tăng trước GC frequency | Allocation churn hoặc burst |
| Heap after GC tăng qua nhiều chu kỳ | Live set growth hoặc retention |
| JavaMonitorEnter duration cao cùng request latency | Monitor contention trên critical path |
| ThreadPark tăng nhưng CPU thấp | Worker chờ queue, future, semaphore hoặc condition |
| SocketRead duration cao, CPU samples thấp | Downstream/network wait |
| FileWrite duration cao cùng I/O pressure | Storage/logging bottleneck |
| GC pause trùng latency spike | GC có thể góp phần vào tail latency |
| GC concurrent phase dài cùng CPU saturation | Collector và application cạnh tranh CPU |
| Native method samples/CPU cao nhưng Java samples thấp | Native code hoặc JNI path cần OS/native profiling |

Một giả thuyết cần ít nhất hai nguồn bằng chứng khi nguyên nhân có nhiều khả năng cạnh tranh. Ví dụ, SocketRead dài cùng CPU thấp gợi ý network wait, nhưng cần downstream metrics và request tracing để xác định dịch vụ nào chậm.

## 10. Phân tích recording bằng jfr CLI

### 10.1. Summary

```bash
jfr summary /secure-dumps/runtime-profile.jfr
```

Summary cho biết thời gian recording, số event và thống kê cơ bản theo event type. Bắt đầu ở đây để hiểu recording chứa những gì.

### 10.2. In một nhóm event

```bash
jfr print --events jdk.ExecutionSample,jdk.ObjectAllocationSample /secure-dumps/runtime-profile.jfr
```

Ví dụ lọc event I/O và GC:

```bash
jfr print --events jdk.SocketRead,jdk.SocketWrite,jdk.FileRead,jdk.FileWrite /secure-dumps/runtime-profile.jfr
jfr print --events jdk.GarbageCollection,jdk.GCPhasePause,jdk.GCPhaseConcurrent,jdk.GCHeapSummary /secure-dumps/runtime-profile.jfr
```

Tên event tồn tại và trường dữ liệu phụ thuộc JDK/settings. Nếu event không có trong recording, kiểm tra metadata và event configuration trước khi kết luận ứng dụng không có hoạt động đó.

### 10.3. Lọc theo thời gian và format

Công cụ jfr print hỗ trợ các option lọc/định dạng tùy JDK, ví dụ lọc khoảng thời gian hoặc xuất JSON/XML. Xem:

```bash
jfr help print
jfr help summary
```

Với recording lớn, lọc event và khoảng thời gian trước khi in. Dump toàn bộ event ra terminal có thể tạo output rất lớn và làm khó tìm tín hiệu.

### 10.4. Dùng JMC

JMC thường hiệu quả hơn CLI khi cần tương tác với timeline, stack tree, histogram và event browser. Một workflow:

1. Mở file .jfr trong JMC.
2. Xem recording overview để xác nhận thời gian và event count.
3. Chọn incident window.
4. Mở CPU/Method Profiling.
5. Mở Memory/Allocation.
6. Mở Locks/Threads.
7. Mở I/O.
8. Mở Garbage Collections.
9. Chọn event cụ thể để xem stack và fields.
10. Ghi lại timestamp, thread, stack và giả thuyết.

Tên tab/view có thể thay đổi theo phiên bản JMC.

## 11. Custom settings và chọn event

### 11.1. default và profile

Các settings phổ biến thường gồm default và profile. Default hướng tới recording nhẹ hơn/quan sát nền; profile thường thu nhiều event/stack hơn để điều tra. Chi tiết cụ thể thay đổi theo JDK.

Không mặc định dùng profile liên tục trên mọi instance nếu chưa đo overhead. Chọn theo câu hỏi và thời lượng cần thiết.

### 11.2. Custom .jfc

JFR settings có thể được tùy biến bằng file .jfc để bật/tắt event, đặt threshold, period và stack trace. Có thể lấy bản settings đi kèm JDK rồi điều chỉnh.

Một chiến lược:

- Bật ExecutionSample để tìm CPU hot path.
- Bật allocation sampling để tìm allocation hot path.
- Bật monitor/park events để điều tra contention.
- Bật socket/file I/O events với threshold phù hợp.
- Bật GC/heap summary events để tương quan collection và heap.
- Chỉ bật stack trace hoặc event detail ở mức cần thiết.

Không bật mọi event ở threshold thấp chỉ vì có thể. Event volume và stack trace có thể làm tăng recording size và overhead.

### 11.3. Kiểm tra event metadata

JDK có thể cung cấp thông tin event/setting qua JFR tooling hoặc JMC. Dùng metadata của đúng runtime để kiểm tra:

- Event có tồn tại không?
- Event có enabled không?
- Event có threshold/period không?
- Stack trace có được bật không?
- Event có trường nào?
- Event có bị throttled hoặc giới hạn theo sampling không?

Không lấy schema từ một phiên bản JDK rồi giả định nó giống mọi vendor/version.

## 12. Dùng JFR API trong ứng dụng

Ngoài jcmd, ứng dụng có thể tạo recording bằng API jdk.jfr.Recording. Ví dụ:

```java
import jdk.jfr.Recording;
import java.nio.file.Path;
import java.time.Duration;

public final class RecordingExample {
    public static void capture() throws Exception {
        try (Recording recording = new Recording()) {
            recording.setName("targeted-capture");
            recording.setToDisk(true);
            recording.setMaxSize(64L * 1024 * 1024);
            recording.setMaxAge(Duration.ofMinutes(2));
            recording.start();

            // Thuc hien workload can quan sat.
            runWorkload();

            recording.stop();
            recording.dump(Path.of("targeted-capture.jfr"));
        }
    }

    private static void runWorkload() {
        // Application operation.
    }
}
```

Ví dụ minh họa lifecycle. Trong ứng dụng thực tế, không nên tạo recording mới cho từng request. Hãy quản lý quyền điều khiển recording, tên, duration, disk limit và shutdown lifecycle ở một component quản trị có giới hạn.

Ứng dụng cũng có thể định nghĩa custom event bằng API jdk.jfr.Event để ghi business milestone hoặc correlation identifier. Không đưa dữ liệu cá nhân, token hoặc payload nhạy cảm vào custom event.

## 13. Overhead, sampling bias và giới hạn diễn giải

### 13.1. Overhead

Overhead phụ thuộc:

- Số event được bật.
- Tần suất sampling.
- Stack trace depth và số event có stack.
- Threshold của duration events.
- Recording duration.
- Disk recording, buffer size và tốc độ ghi.
- Workload, CPU, JDK và collector.

Bắt đầu với cấu hình nhẹ, tái hiện incident trong cửa sổ ngắn, sau đó tăng detail nếu cần.

### 13.2. Sampling bias

Sampling không ghi mọi thao tác. Method rất ngắn có thể ít sample dù được gọi nhiều; method dài có thể xuất hiện nhiều hơn. Allocation sampling có trọng số và có thể lấy mẫu theo cơ chế runtime.

Hãy dùng samples để xác định vùng cần điều tra, sau đó xác minh bằng benchmark, counter, trace hoặc instrument cụ thể.

### 13.3. Threshold có thể che mất sự kiện ngắn

Nếu chỉ ghi I/O/lock events dài hơn threshold, operation ngắn hơn sẽ không xuất hiện. Threshold quá cao có thể bỏ lỡ hàng trăm thao tác vừa phải cộng lại thành bottleneck; threshold quá thấp có thể tạo nhiều event.

Chọn threshold dựa trên latency budget và phân bố duration.

### 13.4. JFR không phải packet capture hoặc native profiler toàn diện

JFR quan sát các event JVM/JDK instrument. Nó không nhất thiết thấy mọi syscall, native allocation, kernel scheduling detail hoặc packet retransmission. Khi Java samples không giải thích CPU, dùng OS/native profiler. Khi socket event không giải thích network issue, dùng network telemetry/packet diagnostics theo quy trình được phép.

### 13.5. JFR không chứng minh nguyên nhân chỉ bằng correlation

Hai event xảy ra cùng thời điểm không có nghĩa event thứ nhất gây ra event thứ hai. Ví dụ GC pause trùng latency spike có thể là nguyên nhân hoặc cùng bị gây ra bởi tải tăng. Cần kiểm tra thứ tự, duration, thread/request correlation và dữ liệu độc lập.

## 14. Quy trình điều tra theo triệu chứng

### 14.1. CPU cao

1. Bắt đầu recording bằng settings phù hợp trong cửa sổ có CPU spike.
2. Xem ExecutionSample theo thread và call tree.
3. Đối chiếu ThreadCPULoad/CPULoad nếu có.
4. Tách application thread khỏi GC/compiler/runtime thread.
5. Nếu nghi native CPU, dùng OS/native profiler.
6. Benchmark method hot path và đo lại sau sửa.

### 14.2. Allocation/GC tăng

1. Chọn incident window có GC/allocation pressure.
2. Xem allocation samples theo class và stack.
3. Xem GarbageCollection, pause phases và heap summary.
4. Nếu after-GC heap ổn định, ưu tiên điều tra allocation churn.
5. Nếu after-GC heap tăng, lấy histogram rồi heap dump để tìm retained object.
6. Tối ưu allocation hoặc lifecycle và đo lại GC/latency.

### 14.3. Lock contention

1. Xem JavaMonitorEnter, JavaMonitorWait và ThreadPark.
2. Sắp xếp theo duration, stack và thread.
3. Đối chiếu thread dump để xác định owner/waiter.
4. Kiểm tra critical section có I/O hoặc công việc dài không.
5. Sửa lock scope/order hoặc concurrency design.
6. So sánh contention duration, throughput và p95/p99.

### 14.4. I/O chậm

1. Xem socket/file events theo duration và bytes.
2. Lọc theo thread và endpoint/path.
3. Đối chiếu request trace và downstream/storage metrics.
4. Kiểm tra timeout, retry, connection pool và backpressure.
5. Xác minh không có I/O trong synchronized block.
6. Đo lại latency và event duration.

### 14.5. GC pause hoặc CPU cạnh tranh

1. Xem GC event và phase timeline.
2. Đối chiếu execution samples trên GC worker và application thread.
3. Xem heap before/after, allocation rate và live set.
4. Kiểm tra safepoint logs nếu reaching safepoint chiếm thời gian.
5. Đối chiếu CPU quota/throttling và container metrics.
6. Chỉ thay collector/heap flags sau khi đã xác định phần chi phối.

## 15. Bảo vệ recording và vận hành production

JFR recording có thể chứa:

- Tên class, package, method và stack trace nội bộ.
- Thread names, endpoint, hostname hoặc file path.
- Thông tin request context nếu custom event ghi vào.
- Thông tin runtime và cấu trúc ứng dụng.

Thực hành an toàn:

- Ghi file vào volume hạn chế quyền.
- Không đặt recording trong web root hoặc thư mục chia sẻ công khai.
- Không đưa token, password, request body hoặc dữ liệu cá nhân vào custom event.
- Dùng retention policy và xóa recording sau thời gian điều tra.
- Giới hạn quyền attach và quyền điều khiển JFR.
- Theo dõi dung lượng disk/repository cho continuous recording.
- Ghi metadata về PID, JDK, settings và incident timestamp.
- Chỉ chia sẻ file qua kênh được tổ chức phê duyệt.

Trong container, kiểm tra writable path, ephemeral storage quota và quyền filesystem. Recording có thể làm đầy disk dù heap và RSS vẫn ổn định.

## 16. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| Execution samples là số lần gọi method chính xác | Đây là sampling thống kê, không phải invocation counter |
| Không có sample nghĩa method không tốn CPU | Method ngắn/hiếm có thể bị bỏ lỡ |
| Allocation samples ghi mọi object | Đây là mẫu allocation; cần hiểu weight/semantics |
| Allocation nhiều đồng nghĩa memory leak | Allocation churn và retention là hai vấn đề khác nhau |
| JavaMonitorEnter bao phủ mọi loại lock | AQS/park/synchronizer có thể xuất hiện qua ThreadPark hoặc event khác |
| ThreadPark luôn là bottleneck | Worker idle hoặc chờ queue có thể park bình thường |
| SocketRead dài chứng minh mạng lỗi | Có thể do peer, protocol, backpressure hoặc ứng dụng phía kia |
| JFR ghi mọi native syscall | JFR ghi event được instrument; dùng OS/native profiler cho phần còn lại |
| GC event duration bằng stop-the-world pause | Event tổng thể có thể bao gồm concurrent phases; phân biệt phase pause |
| Cộng mọi GC phase duration cho ra pause tổng | Phase có thể lồng nhau hoặc concurrent |
| Profile không có overhead | Settings profile vẫn có chi phí và khác nhau theo JDK |
| Recording đang chạy nhưng event không xuất hiện nghĩa là không có hoạt động | Event có thể disabled, threshold cao hoặc không được hỗ trợ |
| Correlation đồng nghĩa causation | Cần thêm bằng chứng và kiểm tra thứ tự/tác động |
| JFR thay thế heap dump | JFR là timeline; heap dump cho object graph và GC roots |

## 17. Quy trình chuẩn cho một lần profiling

1. **Nêu câu hỏi:** CPU, allocation, lock, I/O hay GC?
2. **Xác nhận runtime:** PID, JDK, flags, collector, container limits.
3. **Chọn recording settings:** default/profile/custom theo event cần quan sát.
4. **Giới hạn phạm vi:** duration, max age, max size và output path.
5. **Ghi baseline:** workload, request rate, latency, CPU, heap và RSS.
6. **Start recording:** dùng jcmd hoặc JFR API theo quyền vận hành.
7. **Tái hiện/đợi incident:** ghi timestamp và correlation ID phù hợp, tránh dữ liệu nhạy cảm.
8. **Dump/stop recording:** giữ lại đúng cửa sổ cần phân tích.
9. **Xem summary:** xác nhận event count, thời gian và recording completeness.
10. **Phân tích theo nhóm:** CPU, allocation, locks, I/O và GC.
11. **Đối chiếu:** MXBean, GC log, thread dump, heap dump, NMT và OS metrics.
12. **Viết giả thuyết:** nêu evidence, alternative explanation và mức độ chắc chắn.
13. **Thử thay đổi:** benchmark trên workload tương đương.
14. **Xác minh:** so sánh latency, throughput, CPU, allocation, lock duration, I/O và GC.
15. **Lưu/xóa artifact:** tuân thủ access control và retention policy.

## 18. Tự kiểm tra sau bài học

1. JFR event có thể chứa những trường dữ liệu nào?
2. Phân biệt instant event và duration event.
3. jdk.ExecutionSample cho biết điều gì và không thể chứng minh điều gì?
4. Vì sao execution sample không phải wall-clock latency profile?
5. jdk.ObjectAllocationSample giúp tìm allocation hot path ra sao?
6. Allocation churn khác object retention như thế nào?
7. Phân biệt JavaMonitorEnter, JavaMonitorWait và ThreadPark.
8. Vì sao ThreadPark không tự động là lock bottleneck?
9. Socket read duration dài có thể bắt nguồn từ những yếu tố nào?
10. Phân biệt GarbageCollection, GCPhasePause, GCPhaseConcurrent và GCHeapSummary.
11. Vì sao không được cộng mọi GC phase duration thành stop-the-world pause?
12. Khi nào nên dùng default, profile hoặc custom .jfc settings?
13. Dùng JFR.start, JFR.dump, JFR.stop và JFR.check trong workflow nào?
14. JFR có thể bỏ lỡ loại hoạt động nào cần OS/native profiler?
15. Những dữ liệu nhạy cảm nào có thể xuất hiện trong recording?
16. Cần đối chiếu JFR với công cụ nào để xác minh giả thuyết?

## Tài liệu tham khảo

- [JDK Flight Recorder documentation](https://docs.oracle.com/en/java/javase/27/jfapi/flight-recorder-configurations.html)
- [Java Flight Recorder command jcmd](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jcmd.html)
- [JFR command-line tool jfr](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jfr.html)
- [JDK Flight Recorder API](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.jfr/jdk/jfr/package-summary.html)
- [Java Mission Control](https://www.oracle.com/java/technologies/jdk-mission-control.html)

## Ghi nhớ

JFR ghi event có timestamp, duration và dữ liệu theo schema để tái dựng hoạt động JVM theo thời gian. ExecutionSample giúp tìm CPU hot path nhưng là sampling; ObjectAllocationSample giúp tìm allocation hot path nhưng không ghi mọi object và không chứng minh retention. JavaMonitorEnter, JavaMonitorWait và ThreadPark mô tả các kiểu chờ khác nhau; socket/file events giúp tìm I/O duration và bytes; GarbageCollection, GC pause/concurrent phases và heap summary giúp tương quan collection với latency và memory. Dùng jcmd/jfr hoặc JMC để quản lý và phân tích recording, chọn settings/threshold/duration theo câu hỏi, rồi đối chiếu với GC log, thread/heap dump, MXBean và OS metrics. Sampling, event coverage và threshold có giới hạn; correlation chưa phải causation. Bảo vệ recording, giới hạn dung lượng và xóa theo retention policy.
