# Theo dõi CPU, cấp phát, GC và các tác vụ chờ

Khi một ứng dụng Java chậm, nguyên nhân có thể nằm ở code đang tiêu thụ CPU, cấp phát object quá nhanh, garbage collector (GC) làm ứng dụng tạm dừng, tranh chấp monitor, I/O chậm hoặc tác vụ bị xếp hàng chờ worker. Các triệu chứng này thường xuất hiện cùng lúc. Ví dụ, allocation rate tăng có thể làm GC hoạt động thường xuyên hơn; một pool bão hòa có thể khiến request chờ dù CPU vẫn thấp; monitor contention có thể làm nhiều thread ở trạng thái chờ trong khi chỉ một thread thực sự chạy.

Trong JDK 27, cách điều tra hiệu quả là kết hợp **Java Flight Recorder (JFR)**, **jcmd**, **thread dump**, **Unified GC Logging** và metric của executor. Mỗi công cụ quan sát một phần khác nhau của hệ thống. JFR ghi sự kiện có timestamp và stack trace; GC log cho biết chu kỳ thu gom và safepoint; thread dump cho thấy trạng thái cùng call stack tại một thời điểm; metric của executor cho biết số task đang chạy, số task chờ và thời gian từ lúc submit đến lúc bắt đầu chạy.

## 1. Bắt đầu bằng việc xác định loại thời gian bị mất

Trước khi thay đổi GC, tăng số thread hoặc tăng kích thước pool, hãy xác định ứng dụng đang mất thời gian ở đâu. Một số mẫu thường gặp:

| Dấu hiệu | Khả năng cần kiểm tra | Nguồn dữ liệu phù hợp |
|---|---|---|
| CPU của JVM cao, nhiều stack sample tập trung ở một số method | Vòng lặp tốn CPU, thuật toán đắt, serialization, regex, xử lý dữ liệu | JFR **jdk.CPULoad**, **jdk.ThreadCPULoad**, **jdk.ExecutionSample** |
| CPU thấp nhưng response time cao | I/O, monitor, semaphore, future hoặc executor queue đang chờ | JFR **jdk.SocketRead**, **jdk.FileRead**, **jdk.JavaMonitorEnter**, **jdk.ThreadPark**; thread dump |
| Allocation rate tăng cùng tần suất GC | Tạo nhiều object tạm, boxing, copy collection, chuỗi trung gian | JFR allocation events, **jdk.ThreadAllocationStatistics**, GC log |
| Tổng thời gian pause tăng hoặc xuất hiện pause dài | GC pause, Full GC, safepoint hoặc heap pressure | JFR **jdk.GCPhasePause**, GC log, **jdk.SafepointBegin** và **jdk.SafepointEnd** |
| Thread BLOCKED tăng và cùng chờ một monitor | Critical section quá dài hoặc lock dùng chung | JFR **jdk.JavaMonitorEnter**, thread dump với lock information |
| Worker pool luôn bận, queue tăng và task bắt đầu muộn | Throughput của worker thấp hơn tốc độ submit, pool hoặc downstream đã bão hòa | **ThreadPoolExecutor** metrics, **ForkJoinPool** metrics, queue-wait metric |
| Nhiều thread WAITING hoặc TIMED_WAITING | Worker đang idle, đợi I/O, đợi Future, semaphore hoặc condition | JFR **jdk.ThreadPark**, **jdk.ThreadSleep**, thread dump và metric ứng dụng |

Không kết luận chỉ từ một snapshot. Một thread có trạng thái RUNNABLE không nhất thiết đang tiêu thụ CPU liên tục; nó cũng có thể đang ở native code hoặc chờ một hoạt động của hệ điều hành. Một thread WAITING trong pool có thể chỉ đang đợi task mới, hoàn toàn bình thường. Hãy đối chiếu dữ liệu theo cùng một khoảng thời gian và so sánh lúc bình thường với lúc có sự cố.

## 2. JFR: ghi lại hoạt động của JVM và ứng dụng

JFR là hệ thống ghi sự kiện tích hợp trong HotSpot JVM. Mỗi event có thể chứa timestamp, duration, thread, stack trace và các trường dữ liệu như loại object, kích thước cấp phát hoặc monitor đang tranh chấp. JFR phù hợp với điều tra hiệu năng vì có thể thu thập dữ liệu trong production với overhead thấp.

JDK 27 cung cấp hai cấu hình có sẵn trong thư mục **JAVA_HOME/lib/jfr**:

| Cấu hình | Mục đích | Cách dùng |
|---|---|---|
| **default.jfc** | Recording liên tục trong thời gian dài, cân bằng giữa dữ liệu và overhead | Mặc định được dùng khi bắt đầu recording nếu không chỉ định settings; overhead thường dưới 1% |
| **profile.jfc** | Thu thập nhiều event hơn để profiling trong một khoảng thời gian giới hạn | Dùng khi cần xem CPU stack, allocation và các event chi tiết; overhead thường dưới 2% với cấu hình profiling chuẩn |

Các con số overhead là mức thường gặp, không phải cam kết cho mọi ứng dụng. Event có stack trace, ngưỡng duration thấp hoặc tần suất cao có thể làm tăng chi phí ghi. Khi đo latency nhạy cảm, hãy thử trên workload tương đương và theo dõi overhead của chính recording.

### Bắt đầu recording khi ứng dụng đang chạy

Trước tiên, tìm PID của JVM:

~~~bash
jcmd -l
~~~

Sau đó tạo recording profiling trong 5 phút:

~~~bash
jcmd 12345 JFR.start name=IncidentProfile settings=profile duration=5m filename=incident-profile.jfr
~~~

Thay 12345 bằng PID thực tế. Có thể kiểm tra recording:

~~~bash
jcmd 12345 JFR.check
~~~

Nếu cần lưu dữ liệu hiện có trước khi recording kết thúc:

~~~bash
jcmd 12345 JFR.dump name=IncidentProfile filename=incident-partial.jfr
~~~

Khi không cần recording nữa:

~~~bash
jcmd 12345 JFR.stop name=IncidentProfile
~~~

**jcmd** phải chạy trên cùng máy với JVM đích và dưới cùng effective user/group đã khởi chạy JVM. Các diagnostic command và option có thể khác nhau giữa các VM; dùng **jcmd <pid> help** hoặc **jcmd <pid> help JFR.start** để kiểm tra cú pháp mà tiến trình đó hỗ trợ.

Có thể bật recording từ lúc khởi chạy ứng dụng:

~~~bash
java -XX:StartFlightRecording=filename=application.jfr,settings=default,dumponexit=true -jar application.jar
~~~

**default** phù hợp cho recording liên tục; dùng **profile** cho một phiên profiling có thời hạn. Không cần bật **-XX:+FlightRecorder** trên JDK hiện đại. Tùy chọn này đã lỗi thời vì JFR được tích hợp sẵn.

### Đọc recording bằng JMC và jfr

JDK Mission Control (JMC) hiển thị recording theo các nhóm Code, Memory, Garbage Collections, Threads, Locks và I/O. Trang Automated Analysis Results có các rule giúp phát hiện dấu hiệu phổ biến. JMC là công cụ phân tích riêng, không phải một phần bắt buộc trong JDK.

Các lệnh CLI hữu ích:

~~~bash
jfr summary incident-profile.jfr
jfr view all-views incident-profile.jfr
jfr print --events jdk.CPULoad,jdk.ThreadCPULoad incident-profile.jfr
jfr print --events jdk.JavaMonitorEnter,jdk.ThreadPark incident-profile.jfr
jfr print --events jdk.GCPhasePause,jdk.GCHeapSummary incident-profile.jfr
~~~

**jfr summary** cho biết số lượng event và dung lượng recording. **jfr view** tổng hợp event thành bảng; dùng **jfr view types** để xem loại view có sẵn trong recording và **jfr view all-events** để liệt kê event. **jfr print** cho phép lọc event cụ thể và tăng độ sâu stack bằng **--stack-depth**.

Một số Java Application events mặc định chỉ ghi khi duration vượt ngưỡng, thường là 20 ms. Vì vậy, không thấy **JavaMonitorEnter**, **ThreadPark** hoặc I/O event không có nghĩa ứng dụng không có thời gian chờ; các lần chờ ngắn hơn ngưỡng có thể không được ghi. Có thể tạo cấu hình JFR riêng với threshold thấp hơn, nhưng nên bắt đầu bằng recording ngắn và theo dõi overhead.

Lưu ý khi phân tích memory: tính năng Heap Statistics bị tắt mặc định vì có thể gây một old GC ở đầu và cuối phiên ghi. Điều đó làm thay đổi pause và latency mà bạn đang muốn đo. Chỉ bật Heap Statistics khi điều tra live set hoặc memory leak và chấp nhận tác động của hai lần GC bổ sung.

## 3. Theo dõi CPU và tìm method tiêu thụ thời gian

Các event quan trọng:

| Event | Thông tin | Cách diễn giải |
|---|---|---|
| **jdk.CPULoad** | CPU load của JVM và toàn bộ máy theo thời gian | JVM thấp nhưng máy cao có thể là tiến trình khác đang tranh CPU |
| **jdk.ThreadCPULoad** | CPU load theo thread | Xác định thread tiêu thụ CPU nhiều |
| **jdk.ExecutionSample** | Stack sample của thread đang thực thi Java code | Tìm method và call path xuất hiện nhiều trong mẫu |

**ThreadCPULoad** và execution sampling là dữ liệu lấy mẫu, không phải phép đo chính xác từng nanosecond của mỗi method. Mẫu càng ít thì sai số càng lớn. Các thread đang chờ I/O, sleep hoặc lock không được lấy mẫu như thread đang chạy code; vì thế, một thread có nhiều execution sample thường là thread đang tiêu thụ CPU.

Quy trình:

1. Mở JFR recording và xem CPU load theo thời gian.
2. Nếu CPU JVM cao, chuyển sang **ThreadCPULoad** để xác định thread.
3. Xem Hot Methods và Call Tree trong JMC để tìm method có nhiều sample.
4. Đi từ method nóng đến caller để xác định đoạn code tạo tải.
5. So sánh stack sample với allocation và lock events để tránh tối ưu nhầm method chỉ là nơi chờ hoặc nơi gọi một dependency chậm.

Ví dụ: CPU tổng thể của máy gần 100%, nhưng CPU JVM chỉ 25%. Khi đó, tăng số worker Java có thể làm tình hình tệ hơn. Hãy kiểm tra process khác, container CPU throttling hoặc giới hạn CPU của máy. Nếu CPU JVM cao và **ThreadCPULoad** cho thấy vài worker gần như luôn bận, xem call tree của những worker đó để tìm vòng lặp hoặc phép tính đắt.

Không dùng số lượng thread RUNNABLE thay cho CPU metric. Thread dump chỉ là snapshot; JFR CPU sampling giúp biết thread nào thực sự chạy nhiều trong cả khoảng quan sát.

## 4. Theo dõi allocation rate và áp lực bộ nhớ

Một ứng dụng có heap còn trống vẫn có thể gặp GC thường xuyên nếu tạo object với tốc độ cao. Điều cần phân biệt là:

- **Allocation rate:** số byte object được tạo trong một đơn vị thời gian.
- **Live set:** lượng object còn sống sau khi GC hoàn tất.
- **Retained heap:** lượng bộ nhớ sẽ được giải phóng nếu một object hoặc nhóm object không còn reachable.

Allocation rate cao không tự động có nghĩa memory leak. Nếu object chỉ sống ngắn và được thu hồi nhanh, live set có thể ổn định dù allocation rất lớn. Memory leak thường biểu hiện ở live set hoặc retained heap tăng dần qua nhiều chu kỳ GC.

Các event cần quan sát:

| Event | Mục đích |
|---|---|
| **jdk.ObjectAllocationSample** | Lấy mẫu allocation để tìm class, thread và stack trace tạo áp lực cấp phát |
| **jdk.ObjectAllocationInNewTLAB** | Ghi allocation liên quan đến việc cấp TLAB mới |
| **jdk.ObjectAllocationOutsideTLAB** | Ghi allocation ngoài TLAB |
| **jdk.ThreadAllocationStatistics** | Thống kê lượng byte được cấp phát theo thread |
| **jdk.OldObjectSample** | Hỗ trợ truy tìm object cũ có khả năng liên quan đến memory leak khi event được bật và cấu hình phù hợp |

**ObjectAllocationSample** là event lấy mẫu. Trọng số mẫu giúp ước lượng áp lực allocation theo class hoặc stack trace; không coi mỗi sample là một object duy nhất hoặc tổng số byte chính xác. Các event allocation chi tiết hơn có thể tạo nhiều dữ liệu và overhead cao hơn, nên chỉ bật khi cần phân tích sâu.

Trong JMC, mở Memory hoặc TLAB Allocations để xem class, thread và allocation site chiếm phần lớn dung lượng. Hãy tìm stack trace tạo object lặp đi lặp lại, chẳng hạn:

- Tạo collection hoặc buffer mới trong từng vòng lặp.
- Chuyển đổi qua lại giữa String, byte array và JSON object.
- Boxing primitive hoặc tạo wrapper trong hot path.
- Copy list/map thay vì tái sử dụng hoặc duyệt view.
- Tạo object tạm trong logging hoặc format chuỗi.

Đo allocation theo từng thread giúp phát hiện worker hoặc request handler tạo nhiều object hơn phần còn lại. Sau khi thay đổi code, ghi lại JFR trong cùng workload và so sánh byte/giây, số GC, tổng pause và response time. Chỉ giảm số object chưa chắc cải thiện hiệu năng nếu code mới tiêu tốn nhiều CPU hơn hoặc giữ object sống lâu hơn.

## 5. Đọc GC event và đo thời gian ứng dụng thực sự bị dừng

JFR có các event thường dùng:

| Event | Ý nghĩa |
|---|---|
| **jdk.GarbageCollection** | Một chu kỳ GC và loại collector/cause |
| **jdk.GCPhasePause** | Một pha GC tạm dừng ứng dụng |
| **jdk.GCHeapSummary** | Tóm tắt heap tại các mốc GC |
| **jdk.SafepointBegin**, **jdk.SafepointEnd** | Khoảng thời gian JVM đưa thread đến safepoint và kết thúc thao tác |
| **jdk.SystemGC** | Lời gọi System.gc hoặc yêu cầu GC tường minh liên quan |

Không đồng nhất thời lượng của một chu kỳ GC với thời gian ứng dụng bị dừng. Nhiều collector thực hiện phần lớn công việc đồng thời với ứng dụng. Để đánh giá tác động latency, hãy xem **tổng thời gian pause** (sum of pauses) trong khoảng đo, pause lớn nhất và phân bố pause. Một chu kỳ GC kéo dài nhiều giây nhưng chỉ có các pause ngắn có thể ảnh hưởng ít hơn một chu kỳ có pause dài.

Các dấu hiệu cần chú ý:

- Full GC xuất hiện trong lúc tải bình thường.
- Pause lớn trùng với request latency spike.
- Tổng pause tăng theo thời gian hoặc vượt ngân sách latency.
- Allocation rate tăng trước khi GC chạy dày hơn.
- Heap sau GC tăng dần qua các chu kỳ, có thể do live set tăng.
- Safepoint duration tăng dù GC pause không tăng tương ứng; khi đó cần kiểm tra safepoint operation hoặc thời gian đưa thread vào safepoint.

### GC logging bằng Unified Logging

Trong JDK 27, dùng Unified Logging với **-Xlog**, ví dụ:

~~~bash
java -Xlog:gc*,safepoint=info:file=gc-%p.log:time,uptimemillis,level,tags:filecount=5,filesize=20M -jar application.jar
~~~

Lệnh này ghi các log có tag GC và safepoint, kèm thời gian thực, uptime, level và tag; file log được xoay vòng theo kích thước và số file cấu hình. Có thể dùng **-Xlog:gc** để bắt đầu với mức thông tin cơ bản, rồi tăng chi tiết khi cần.

Nếu ứng dụng đã chạy và cần thay đổi logging, dùng **jcmd <pid> VM.log** để kiểm tra cú pháp và cấu hình Unified Logging tại runtime. Không cần khởi động lại chỉ để xem log nếu JVM và cấu hình cho phép bật tag tương ứng.

Các tùy chọn cũ như **-Xloggc**, **-verbose:gc**, **PrintGCDetails**, **PrintGCDateStamps** thuộc cách cấu hình cũ hoặc đã deprecated/obsolete tùy tùy chọn. Dùng **-Xlog** và kiểm tra **java -Xlog:help** để biết tag và level của chính JDK đang chạy.

Không bật **System.gc()** để “kiểm tra GC” trong lúc đo hiệu năng. Một full collection bị ép có thể tạo pause nhân tạo và làm sai kết quả. Cũng không suy luận cần tăng heap chỉ từ số lần GC; hãy xem live set, allocation rate, heap occupancy sau GC và giới hạn bộ nhớ của process/container.

## 6. Theo dõi monitor contention, sleep và park

Ba event dễ bị nhầm:

| Event | Điều xảy ra | Câu hỏi cần trả lời |
|---|---|---|
| **jdk.JavaMonitorEnter** | Thread phải chờ để vào một monitor đang được thread khác giữ | Thread nào đang giữ lock? Critical section kéo dài ở đâu? |
| **jdk.JavaMonitorWait** | Thread gọi **Object.wait()** và chờ được notify/notifyAll hoặc timeout | Điều kiện nào cần được báo hiệu? Có thread nào quên notify? |
| **jdk.ThreadPark** | Thread bị park qua **LockSupport.park()** hoặc cơ chế dựa trên nó | Thread đang chờ Future, semaphore, queue, synchronizer hay executor? |

**JavaMonitorEnter** là tín hiệu chính cho contention khi vào synchronized block/method. **JavaMonitorWait** thể hiện thao tác chờ trên monitor qua **Object.wait**; nó khác với việc bị chặn khi cố vào monitor. **ThreadPark** thường xuất hiện trong các thành phần java.util.concurrent, ví dụ worker đợi task, thread đợi Future hoặc semaphore.

Trong JFR, xem duration, event thread, monitor class, previous owner và stack trace. Nếu cùng một monitor xuất hiện nhiều lần với thời gian chờ lớn, xác định code giữ monitor và giảm công việc trong critical section. Không gọi network, database, file I/O hoặc xử lý nặng trong khi đang giữ lock nếu có thể tránh.

Một số event Java Application mặc định chỉ ghi khi duration lớn hơn khoảng 20 ms. Nếu nghi contention ngắn nhưng lặp lại rất thường xuyên, hãy dùng recording ngắn với threshold thấp hơn và so sánh overhead. Một lượng lớn lần chờ 1–2 ms có thể cộng thành latency đáng kể dù không xuất hiện trong recording mặc định.

## 7. Dùng thread dump để xem trạng thái worker

Thread dump cho biết trạng thái và stack trace tại thời điểm chụp. Với JDK 27, ưu tiên **jcmd**:

~~~bash
jcmd -l
jcmd 12345 Thread.print
jcmd 12345 Thread.print -l -e
~~~

**-l** yêu cầu in thêm thông tin về các lock của java.util.concurrent; **-e** yêu cầu extended thread information. Mức tác động của **Thread.print** phụ thuộc số lượng thread. Chụp nhiều dump cách nhau vài giây giúp phân biệt thread đang chạy liên tục với thread chỉ tạm thời bận.

Các trạng thái thường gặp:

| Trạng thái | Ý nghĩa | Cách đọc trong thực tế |
|---|---|---|
| **RUNNABLE** | Thread có thể đang thực thi trong JVM hoặc native code | So sánh nhiều dump và JFR CPU sample để xác định thread có thực sự tiêu thụ CPU |
| **BLOCKED** | Đang chờ monitor lock | Tìm monitor đang chờ và thread giữ lock |
| **WAITING** | Chờ một hành động khác mà không có timeout | Kiểm tra Object.wait, Future.get, LockSupport.park, queue hoặc condition |
| **TIMED_WAITING** | Chờ có timeout | Kiểm tra sleep, timed wait, poll hoặc timeout của synchronizer |
| **NEW / TERMINATED** | Chưa chạy / đã kết thúc | Thường không phải worker đang xử lý request |

Đừng coi tất cả WAITING là lỗi. Worker pool thường có nhiều thread chờ queue khi không có việc. Cần xem stack trace và metric queue cùng thời điểm.

### Virtual threads

Thread dump HotSpot từ **Thread.print** chứa platform threads và các virtual thread đang mounted. Để xem tất cả platform và virtual threads, dùng:

~~~bash
jcmd 12345 Thread.dump_to_file -format=text threads.txt
jcmd 12345 Thread.dump_to_file -format=json threads.json
~~~

JSON phù hợp cho công cụ tự động phân tích. Thread dump dạng file có timestamp và lock information nhưng không phải snapshot nhất quán kiểu stop-the-world và không tự chạy deadlock detection. Vì vậy, dùng nó để xem tập virtual thread lớn, còn dùng **Thread.print** khi cần HotSpot thread dump cùng stack trace của các thread đang mounted.

JDK 27 có các lệnh chẩn đoán virtual thread:

~~~bash
jcmd 12345 Thread.vthread_pollers
jcmd 12345 Thread.vthread_scheduler
~~~

**Thread.vthread_pollers** cung cấp thông tin về virtual thread đang bị chặn trong socket/network I/O. **Thread.vthread_scheduler** cung cấp thông tin về scheduler và tình trạng hoạt động/queue của virtual thread.

JFR event **jdk.VirtualThreadPinned** báo virtual thread bị pin vào carrier lâu hơn threshold. JDK 27 bật event này mặc định với threshold 20 ms. Pinning có thể làm giảm khả năng mở rộng khi virtual thread thực hiện native/foreign call hoặc gặp một số tình huống monitor. Các event **jdk.VirtualThreadStart** và **jdk.VirtualThreadEnd** có thể cần bật riêng trong recording. Virtual threads thích hợp cho nhiều tác vụ I/O có blocking; chúng không làm code CPU-intensive chạy nhanh hơn.

## 8. Theo dõi executor queue và thời gian chờ trước khi chạy

JFR ghi được CPU, lock, park và I/O events, nhưng không có một event chuẩn chung cho độ sâu queue của mọi executor. Queue depth, active worker và số task đã hoàn thành cần được lấy từ executor hoặc metric của ứng dụng. Đây là phần bắt buộc nếu muốn phân biệt worker đang bận với task đang chờ được nhận.

### ThreadPoolExecutor

Với **ThreadPoolExecutor**, có thể quan sát:

| Metric | API | Ý nghĩa |
|---|---|---|
| Số worker hiện tại | **getPoolSize()** | Số thread đang tồn tại trong pool |
| Worker đang thực thi | **getActiveCount()** | Số worker ước lượng đang chạy task |
| Task đang chờ | **getQueue().size()** | Số task hiện có trong work queue |
| Dung lượng queue còn lại | **getQueue().remainingCapacity()** | Mức headroom trước khi queue đầy với queue có giới hạn |
| Task đã submit | **getTaskCount()** | Tổng số task ước lượng đã được lên lịch |
| Task hoàn tất | **getCompletedTaskCount()** | Tổng số task ước lượng đã hoàn tất |
| Pool lớn nhất từng đạt | **getLargestPoolSize()** | Mức worker cao nhất đã đạt |

Ví dụ ghi snapshot metric:

~~~java
import java.util.concurrent.ThreadPoolExecutor;

static void logPool(ThreadPoolExecutor pool) {
    System.out.printf(
            "pool=%d active=%d queued=%d remaining=%d submitted=%d completed=%d largest=%d%n",
            pool.getPoolSize(),
            pool.getActiveCount(),
            pool.getQueue().size(),
            pool.getQueue().remainingCapacity(),
            pool.getTaskCount(),
            pool.getCompletedTaskCount(),
            pool.getLargestPoolSize());
}
~~~

Các giá trị trên là số liệu ước lượng trong lúc pool thay đổi liên tục. Hãy lấy theo chu kỳ và xem xu hướng thay vì xem một giá trị đơn lẻ. Queue tăng liên tục trong khi active count chạm giới hạn thường cho thấy tốc độ submit vượt tốc độ xử lý.

Lưu ý về queue policy:

- Với corePoolSize chưa đạt, **ThreadPoolExecutor** ưu tiên tạo worker thay vì queue task.
- Khi số worker đạt corePoolSize, executor ưu tiên queue task.
- Nếu queue không nhận thêm task, executor có thể tạo worker đến maximumPoolSize; nếu vẫn không thể nhận, task bị từ chối qua RejectedExecutionHandler.
- Queue không giới hạn có thể tăng vô hạn khi tốc độ submit luôn lớn hơn tốc độ xử lý; trong cấu hình đó, maximumPoolSize thường không có tác dụng mở rộng sau core pool.
- Queue có giới hạn giúp kiểm soát bộ nhớ và tạo backpressure, nhưng cần chọn capacity và rejection policy phù hợp.

Theo dõi cả số lần **RejectedExecutionException**, task bị loại bỏ và task chạy trong submitter thread nếu dùng **CallerRunsPolicy**. Nếu queue đầy nhưng không ghi nhận rejection, có thể chính sách đang chạy task trên caller và đẩy latency sang request thread.

### ForkJoinPool

Với **ForkJoinPool**, các metric hữu ích gồm:

- **getPoolSize()** và **getRunningThreadCount()**.
- **getQueuedSubmissionCount()** — số task submit vào pool nhưng chưa bắt đầu chạy.
- **getQueuedTaskCount()** — số task ước lượng nằm trong queue của worker.
- **getStealCount()** — số task worker đã lấy từ queue của worker khác.

Hai loại queue count có ý nghĩa khác nhau. Không cộng chúng một cách máy móc thành một con số queue chung nếu không hiểu mô hình work-stealing của pool.

### Đo queue wait time

Queue depth cho biết backlog nhưng không trực tiếp cho biết một task đã chờ bao lâu. Có thể đo thời gian từ lúc submit đến lúc bắt đầu thực thi bằng đồng hồ monotonic:

~~~java
import java.util.concurrent.atomic.LongAdder;

final class TaskTiming {
    private static final LongAdder queueWaitNanos = new LongAdder();
    private static final LongAdder startedTasks = new LongAdder();

    static Runnable measureQueueWait(Runnable task) {
        long submittedAt = System.nanoTime();
        return () -> {
            queueWaitNanos.add(System.nanoTime() - submittedAt);
            startedTasks.increment();
            task.run();
        };
    }

    static long totalQueueWaitNanos() {
        return queueWaitNanos.sum();
    }

    static long startedTasks() {
        return startedTasks.sum();
    }
}
~~~

Ví dụ submit:

~~~java
pool.execute(TaskTiming.measureQueueWait(() -> processOrder(order)));
~~~

Tổng queue wait chia cho số task bắt đầu cho ra mean queue wait trong khoảng đo. Trong production, nên dùng histogram để lấy p50, p95 và p99, đồng thời gắn request ID hoặc task type để tìm nhóm task chờ lâu. Nếu bọc Runnable/FutureTask trong executor chung, hãy giữ đúng ngữ nghĩa cancellation, remove và purge của ứng dụng; wrapper đơn giản trên chỉ minh họa phép đo cho execute.

### Virtual-thread executor

**Executors.newVirtualThreadPerTaskExecutor()** tạo một virtual thread cho mỗi task; đây không phải thread pool có work queue giống **ThreadPoolExecutor**. Không dùng **getQueue().size()** để quan sát nó. Khi dùng virtual threads, hãy theo dõi số task đang được submit, số task đang chờ tài nguyên bên ngoài như connection pool/semaphore, queue của downstream client và các metric scheduler qua **VirtualThreadSchedulerMXBean**.

JDK 27 cung cấp **getQueuedVirtualThreadCount()** và **getMountedVirtualThreadCount()** trên **VirtualThreadSchedulerMXBean**. Đây là số liệu ước lượng; chúng hữu ích để phát hiện scheduler backlog hoặc thiếu platform carrier. Chúng không thay thế metric của database connection pool, HTTP client hoặc giới hạn concurrency của nghiệp vụ.

## 9. Kết hợp JFR, GC log, thread dump và executor metrics

Điều tra một incident sẽ hiệu quả hơn khi mọi dữ liệu cùng khoảng thời gian:

1. Ghi lại timestamp bắt đầu/kết thúc sự cố, latency, throughput, error rate và tải đầu vào.
2. Bắt đầu JFR recording đủ dài để chứa giai đoạn bình thường và giai đoạn chậm. Dùng **default** cho continuous recording hoặc **profile** cho phiên điều tra ngắn.
3. Lấy GC log từ cùng JVM và cùng thời điểm; kiểm tra pause, GC cause, heap sau GC và safepoint.
4. Khi latency tăng, chụp một vài thread dump cách nhau vài giây. Với virtual thread, bổ sung **Thread.dump_to_file**.
5. Lấy metric executor, queue, connection pool, semaphore và downstream client theo cùng chu kỳ.
6. Đặt các dữ liệu lên cùng timeline và tìm sự kiện bắt đầu trước khi latency tăng, không chỉ tìm sự kiện xảy ra cùng lúc.

### Ví dụ A: CPU cao và allocation cao

- **jdk.CPULoad** và **jdk.ThreadCPULoad** cùng tăng.
- **ExecutionSample** tập trung ở một method tạo object hoặc serialize dữ liệu.
- **ObjectAllocationSample** cho thấy cùng stack trace tạo nhiều object.
- Sau đó GC frequency hoặc tổng pause tăng.

Giả thuyết có thể là hot path vừa tiêu tốn CPU vừa tạo allocation. Tối ưu thuật toán hoặc giảm object tạm, rồi đo lại cùng workload. Không vội tăng heap nếu live set ổn định và vấn đề chính là allocation churn.

### Ví dụ B: CPU thấp, request chậm, queue tăng

- CPU JVM thấp.
- Worker của **ThreadPoolExecutor** gần như đều active.
- Queue depth và queue-wait p95 tăng.
- JFR có nhiều **SocketRead**, **ThreadPark** hoặc event chờ downstream.

Khả năng cao worker bị giữ bởi I/O hoặc tài nguyên bên ngoài. Tăng số worker có thể tăng số kết nối và làm downstream quá tải. Hãy xem thời gian chờ socket/database, giới hạn connection pool, timeout và backpressure.

### Ví dụ C: monitor contention

- **jdk.JavaMonitorEnter** có duration cao và lặp lại trên cùng monitor class.
- Nhiều thread trong dump ở BLOCKED và chờ cùng một lock.
- Stack trace của previous owner cho thấy một critical section dài.

Rút ngắn vùng giữ lock, tránh I/O khi đang giữ lock hoặc thay đổi cấu trúc đồng bộ nếu phù hợp. Sau thay đổi, so sánh tổng thời gian monitor contention và p95/p99 latency.

### Ví dụ D: GC pause trùng latency spike

- GC log và JFR **GCPhasePause** ghi nhận pause đúng thời điểm request latency tăng.
- **GCHeapSummary** cho thấy heap trước/sau GC.
- Allocation events cho biết thread hoặc class đang tạo nhiều object.
- Tổng pause hoặc pause lớn nhất tăng theo tải.

Xác định pause đến từ collector phase nào, heap pressure hay allocation burst. Nếu GC cycle kéo dài nhưng pause ngắn, latency có thể do yếu tố khác. Luôn dùng sum of pauses và đối chiếu request timeline.

## 10. Một bộ lệnh điều tra thực tế

Các lệnh sau là điểm bắt đầu cho một JVM HotSpot trên JDK 27. Thay PID và đường dẫn bằng giá trị của môi trường thực tế:

~~~bash
# Liệt kê JVM có thể attach.
jcmd -l

# Kiểm tra lệnh chẩn đoán có sẵn cho JVM.
jcmd 12345 help

# Ghi profiling trong 5 phút.
jcmd 12345 JFR.start name=Incident settings=profile duration=5m filename=incident.jfr

# Kiểm tra recording đang chạy.
jcmd 12345 JFR.check

# Chụp thread dump có lock và extended information.
jcmd 12345 Thread.print -l -e

# Tạo thread dump bao gồm virtual threads.
jcmd 12345 Thread.dump_to_file -format=json threads.json

# Sau khi có file JFR.
jfr summary incident.jfr
jfr print --events jdk.CPULoad,jdk.ThreadCPULoad,jdk.ExecutionSample incident.jfr
jfr print --events jdk.ObjectAllocationSample,jdk.ThreadAllocationStatistics incident.jfr
jfr print --events jdk.GarbageCollection,jdk.GCPhasePause,jdk.GCHeapSummary incident.jfr
jfr print --events jdk.JavaMonitorEnter,jdk.JavaMonitorWait,jdk.ThreadPark incident.jfr
~~~

Để bật GC log cho lần khởi động tiếp theo:

~~~bash
java -Xlog:gc*,safepoint=info:file=gc-%p.log:time,uptimemillis,level,tags:filecount=5,filesize=20M -jar application.jar
~~~

**jcmd** có thể chạy lệnh có tác động đáng kể như heap dump hoặc class histogram. Chỉ dùng khi có câu hỏi chẩn đoán cụ thể và chấp nhận tác động. Tránh **GC.run** trong khi đo hiệu năng vì nó gọi **System.gc()** và làm sai timeline GC tự nhiên.

## 11. Phân biệt công cụ hiện hành với cách làm cũ

| Nhu cầu | Cách dùng trên JDK 27 | Cần tránh |
|---|---|---|
| Ghi profiling | JFR **default.jfc** hoặc **profile.jfc**; điều khiển bằng **jcmd JFR.*** | Bật cờ Flight Recorder cũ không còn cần thiết |
| Đọc recording | **jfr summary**, **jfr view**, **jfr print**, JMC | Dựa vào công cụ parser không còn được duy trì |
| Thread dump | **jcmd Thread.print**, **Thread.dump_to_file** | Dùng **jstack** làm lựa chọn mặc định khi JDK hướng dẫn ưu tiên **jcmd** |
| GC log | Unified Logging **-Xlog:gc*** và **safepoint** | **-Xloggc**, **-verbose:gc** và các GC logging flags cũ đã được thay thế/deprecated |
| Theo dõi queue | Metric trực tiếp từ **ThreadPoolExecutor**, **ForkJoinPool**, scheduler và application metrics | Giả định JFR có một event queue-depth chung cho mọi executor |
| Đo CPU | JFR CPU load và execution sampling kết hợp OS process metrics | Chỉ suy ra CPU từ số thread RUNNABLE |

JDK 27 vẫn có thể cung cấp một số công cụ cũ vì lý do tương thích, nhưng tài liệu Oracle khuyến nghị ưu tiên **jcmd** cho diagnostic command. Dùng **jcmd <pid> help <command>** để kiểm tra khả năng cụ thể của VM thay vì sao chép tùy chọn từ một phiên bản Java cũ.

## 12. Checklist khi điều tra sự cố hiệu năng

- Ghi lại thời điểm và triệu chứng: latency, throughput, error rate, CPU, heap và số task đang chờ.
- Dùng JFR continuous recording với **default.jfc**; chuyển sang **profile.jfc** cho phiên profiling có giới hạn.
- Xem **CPULoad**, **ThreadCPULoad** và execution sample trước khi tối ưu code.
- Phân biệt allocation rate với live set; dùng allocation sample để tìm hot allocation site.
- So sánh GC cycle duration, từng pause, tổng pause và safepoint duration.
- Dùng **JavaMonitorEnter** cho lock contention, **JavaMonitorWait** cho **Object.wait**, **ThreadPark** cho park/synchronizer.
- Chụp nhiều thread dump để thấy thread nào tiếp tục chạy, tiếp tục blocked hoặc chờ cùng một tài nguyên.
- Theo dõi queue depth, active workers, rejected tasks và queue-wait p95/p99 ở executor.
- Với virtual threads, xem scheduler queue/mounted count, pinning và downstream resource pool.
- Đặt JFR, GC log, thread dump và application metrics trên cùng timeline.
- Chỉ bật event threshold thấp hoặc heap statistics khi thật sự cần và đã cân nhắc overhead.
- Sau khi thay đổi, chạy lại cùng workload và so sánh bằng cùng bộ metric.

## Kết luận

Không có một công cụ đơn lẻ giải thích đầy đủ vì sao ứng dụng Java chậm. JFR cho biết CPU sample, allocation, GC phase, monitor contention và các khoảng chờ; GC log cho thấy pause cùng safepoint; thread dump cho biết trạng thái và stack của worker; executor metrics cho biết task đang xếp hàng và chờ bao lâu trước khi chạy. Khi các nguồn dữ liệu được đồng bộ trên cùng timeline, có thể phân biệt CPU bottleneck, allocation churn, GC pause, lock contention, I/O wait và executor saturation. Trên JDK 27, ưu tiên JFR, **jcmd**, Unified Logging và metric từ concurrency API hiện hành; tránh dựa vào GC flags hoặc công cụ chẩn đoán cũ đã được thay thế.

## Tài liệu tham khảo

- [Oracle Java SE 27 Troubleshooting Guide — Troubleshoot Performance Issues Using Flight Recorder](https://docs.oracle.com/en/java/javase/27/troubleshoot/troubleshoot-performance-issues-using-jfr.html)
- [Oracle Java SE 27 Troubleshooting Guide — Diagnostic Tools](https://docs.oracle.com/en/java/javase/27/troubleshoot/diagnostic-tools.html)
- [Oracle Java SE 27 Core Libraries — Virtual Threads](https://docs.oracle.com/en/java/javase/27/core/virtual-threads.html)
- [Oracle Java SE 27 — The jfr Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jfr.html)
- [Oracle Java SE 27 — The java Command and Unified Logging](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html)
- [Java SE 27 API — ThreadPoolExecutor](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/ThreadPoolExecutor.html)
- [Java SE 27 API — ForkJoinPool](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/ForkJoinPool.html)
- [Java SE 27 API — VirtualThreadSchedulerMXBean](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.management/jdk/management/VirtualThreadSchedulerMXBean.html)
- [Java SE 27 API — jdk.jfr package](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.jfr/jdk/jfr/package-summary.html)
- [Oracle Java SE 27 Flight Recorder API Guide — Flight Recorder Configurations](https://docs.oracle.com/en/java/javase/27/jfapi/flight-recorder-configurations.html)
- [Oracle Java SE 27 Troubleshooting Guide — Troubleshoot Process Hangs and Loops](https://docs.oracle.com/en/java/javase/27/troubleshoot/troubleshoot-process-hangs-loops.html)
