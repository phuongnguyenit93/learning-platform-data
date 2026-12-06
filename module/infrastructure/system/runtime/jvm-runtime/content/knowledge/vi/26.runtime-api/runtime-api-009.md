# Giới hạn của số liệu chụp tại một thời điểm và chi phí gọi API quản trị

## Mục tiêu bài học

Các API quản trị của JVM như JMX, MXBean, ThreadMXBean, MemoryMXBean và GarbageCollectorMXBean cung cấp số liệu về heap, thread, GC, class loading và runtime. Tuy nhiên, một giá trị đọc được tại một thời điểm chỉ phản ánh trạng thái gần thời điểm gọi API. Nó không phải bản ghi đầy đủ của mọi sự kiện đã xảy ra, cũng không bảo đảm nhiều metric được lấy cùng một thời điểm.

Một snapshot có thể bỏ lỡ spike ngắn, che khuất khác biệt giữa các thread, hoặc kết hợp những giá trị được đọc cách nhau vài mili giây đến vài giây. Counter tích lũy cần được chuyển thành rate bằng delta; gauge có thể thay đổi ngay khi vừa đọc xong. Một số API chẩn đoán như lấy toàn bộ thread dump, đọc CPU time từng thread hoặc truy vấn JMX từ xa còn có chi phí CPU, allocation, serialization và network.

Bài học này giải thích giới hạn của số liệu snapshot và cách đánh giá chi phí quan sát. Bạn sẽ biết metric nào phù hợp để polling thường xuyên, API nào chỉ nên gọi khi có sự cố, cách gắn timestamp và tính delta, cũng như cách đo overhead do chính hoạt động monitoring tạo ra.

Sau bài học, bạn có thể:

- Phân biệt snapshot, counter, gauge, rate, histogram và event stream.
- Giải thích vì sao các MXBean không tạo ra một ảnh chụp nguyên tử của toàn JVM.
- Nhận diện những điều một snapshot heap, GC, thread hoặc OS metric không thể kết luận.
- Tính rate từ counter tích lũy và xử lý restart, giá trị unsupported hoặc reset.
- Đánh giá chi phí của ThreadMXBean, JMX remote, thread dump và diagnostic commands.
- Thiết kế chu kỳ polling theo mức chi phí và mục tiêu vận hành.
- Tránh tạo overhead, allocation pressure và cardinality quá lớn từ hệ thống monitoring.
- Kết hợp MXBean, JFR, logs và OS metrics để có timeline đáng tin cậy.
- Đo overhead của monitoring và đặt ngưỡng để giảm tần suất hoặc dừng truy vấn đắt tiền.

## 1. Snapshot là gì?

Snapshot là giá trị hoặc tập giá trị được đọc tại một thời điểm hoặc trong một khoảng thời gian ngắn. Ví dụ:

- Heap used tại thời điểm đọc MemoryMXBean.
- Số thread đang sống tại thời điểm đọc ThreadMXBean.
- Số lần và thời gian GC tích lũy từ khi JVM khởi động.
- Số buffer direct mà BufferPoolMXBean đang theo dõi.
- CPU load hoặc process memory mà OS MXBean expose.
- Số class đã load và số class đang được load.

Snapshot trả lời câu hỏi “hiện tại hoặc gần đây đang như thế nào?” Nó không tự trả lời “điều gì đã xảy ra giữa hai lần đo?” hoặc “giá trị đã thay đổi chính xác vào thời điểm nào?”.

### 1.1. Snapshot không phải event history

Giả sử hệ thống lấy heap usage mỗi 30 giây. Một request tạo ra 1 GiB object tạm thời, sau đó GC thu hồi phần lớn trước lần poll kế tiếp. Cả hai snapshot có thể cho thấy heap used gần như bình thường, trong khi spike đã xảy ra.

~~~text
Heap usage (minh họa)

1.5 GiB |        /\
1.0 GiB |       /  \
0.5 GiB |______/    \________
        |      |      |
        +----------------------> time
             poll 1   poll 2
~~~

Nếu hai lần poll nằm ngoài khoảng spike, snapshot không ghi nhận peak. Tăng tần suất polling có thể bắt được nhiều biến động hơn nhưng cũng làm tăng overhead và vẫn không bảo đảm bắt mọi event ngắn.

Event stream như JFR có thể ghi nhận sự kiện theo thời gian chi tiết hơn, nhưng recording cũng có cấu hình, giới hạn buffer, sampling và overhead riêng.

### 1.2. Snapshot có thể thay đổi ngay sau khi đọc

Một thread có thể kết thúc ngay sau khi getThreadCount trả về. Heap có thể tăng do allocation trước khi collector đọc memory pool tiếp theo. Một connection pool có thể cấp phát hoặc trả connection trong khi scraper đang đọc các MBean.

Do đó, snapshot thường là quan sát gần đúng tại thời điểm gọi, không phải một trạng thái bị đóng băng cho toàn process.

### 1.3. Một lần đọc không cho biết xu hướng

Một heap used 1.2 GiB có thể là mức ổn định bình thường sau GC, mức đang tăng dần do object retention, đỉnh tạm thời trước một collection, hoặc mức thấp sau một spike lớn vừa được thu hồi.

Cần chuỗi snapshot hoặc event history để nhận diện xu hướng. Ngay cả khi có chuỗi, phải biết thời gian lấy mẫu và trạng thái workload để diễn giải.

## 2. Các loại metric và cách diễn giải

### 2.1. Gauge

Gauge phản ánh giá trị tại thời điểm quan sát và có thể tăng hoặc giảm.

Ví dụ:

- MemoryUsage.getUsed().
- ThreadMXBean.getThreadCount().
- Số direct buffer hiện được theo dõi.
- Số connection active hoặc queue depth.
- RSS hoặc process working set.

Không tính rate bằng cách cộng các gauge. Có thể tính delta giữa hai snapshot để biết mức thay đổi, nhưng delta không cho biết tất cả sự kiện đã xảy ra giữa hai thời điểm.

### 2.2. Counter

Counter tích lũy số lần hoặc tổng lượng từ một mốc bắt đầu.

Ví dụ:

- Số lần GC collection.
- Tổng collection time mà MXBean báo cáo.
- Số class đã load kể từ khi JVM khởi động.
- Số request hoàn tất.
- Số lần acquire hoặc close.

Counter thường không giảm trong một process lifecycle, nhưng có thể reset khi JVM restart, counter bị reset bởi implementation hoặc giá trị không được hỗ trợ.

### 2.3. Rate

Rate mô tả tốc độ thay đổi của counter:

~~~text
rate = (counter_now - counter_previous)
       / (timestamp_now - timestamp_previous)
~~~

Ví dụ: GC count tăng 6 lần trong 30 giây thì observed rate là 0.2 collections/second trong cửa sổ đó.

Rate phụ thuộc cửa sổ lấy mẫu. Cửa sổ dài làm mượt biến động nhưng che spike; cửa sổ ngắn nhạy hơn với burst và noise.

### 2.4. Histogram và percentile

Histogram lưu phân bố của nhiều quan sát, ví dụ thời gian chờ lock, request latency, thời gian close resource, thời gian một tác vụ hoặc duration của operation quản trị.

Average có thể che outlier. p95/p99/p999 cho biết phần đuôi phân bố, nhưng percentile cần đủ sample và cách tính phù hợp. Không lấy trung bình các p99 từ nhiều instance để suy ra p99 toàn hệ thống.

### 2.5. Event và trace

Event ghi nhận một sự kiện có timestamp và metadata, ví dụ thread start/end, GC phase, allocation sample hoặc file I/O event.

Trace nối các operation qua nhiều component. Event/trace cung cấp timeline phong phú hơn snapshot, nhưng có thể cần sampling, correlation ID và retention policy.

### 2.6. Bảng so sánh

| Loại dữ liệu | Trả lời câu hỏi | Giới hạn chính |
|---|---|---|
| Snapshot/gauge | Giá trị hiện tại là bao nhiêu? | Có thể bỏ lỡ spike giữa các lần poll |
| Counter | Từ đầu process đã có bao nhiêu sự kiện? | Cần delta/rate; reset khi restart |
| Rate | Tốc độ trong một cửa sổ là bao nhiêu? | Phụ thuộc sampling window |
| Histogram | Phân bố duration/size thế nào? | Cần đủ sample và bucket phù hợp |
| Event stream | Điều gì xảy ra theo timeline? | Có overhead, buffer và sampling policy |
| Trace | Một request đi qua đâu và mất thời gian ở đâu? | Cần instrumentation/correlation |

## 3. Vì sao nhiều MXBean không tạo một snapshot nguyên tử?

ManagementFactory trả về các MXBean cho từng subsystem. Mỗi method có thể đọc một tập trạng thái khác nhau và không có API chung bảo đảm tất cả bean được lấy tại cùng một instant.

Ví dụ scraper thực hiện:

1. Đọc heap usage.
2. Đọc thread count.
3. Đọc GC count/time.
4. Đọc direct buffer usage.
5. Đọc process CPU.
6. Đọc RSS từ OS.

Trong thời gian đó, application vẫn chạy, allocation tiếp tục, thread có thể start/stop và GC có thể bắt đầu/kết thúc. Các giá trị tạo thành một tập quan sát trong một cửa sổ thời gian, không phải một transaction snapshot.

### 3.1. Temporal skew

Nếu các lần gọi cách nhau 100 ms, metric đầu và cuối có thể đại diện cho hai trạng thái khác nhau. Khi gửi tất cả vào một dashboard với cùng timestamp scrape, người đọc dễ hiểu nhầm chúng đồng thời.

Cách cải thiện:

- Ghi thời điểm bắt đầu và kết thúc mỗi lần collection.
- Ghi thời gian riêng cho từng nhóm metric nếu việc đọc kéo dài.
- Dùng monotonic clock để đo duration trong process.
- Gắn wall-clock timestamp để liên kết với logs/JFR.
- Đặt tên metric hoặc metadata thể hiện sample window khi cần.

Không nên ghi một timestamp giả định cho toàn bộ dữ liệu nếu collector thực tế mất nhiều giây.

### 3.2. Không thể suy ra thứ tự nhân quả chỉ từ hai gauge

Ví dụ heap used tăng cùng lúc thread count tăng. Điều này không chứng minh thread mới tạo ra heap growth. Có thể workload tăng đồng thời làm cả hai metric tăng; hoặc thread count chỉ tăng do worker pool warm-up.

Cần thêm event, thread dump, allocation profile hoặc workload metrics để xác định quan hệ.

### 3.3. Snapshot phân tán qua JMX remote

JMX remote có thể gọi từng MBean qua connector. Mỗi request có network latency, serialization và server-side processing. Nếu scraper truy vấn hàng trăm attribute tuần tự, temporal skew có thể đáng kể.

Một số client có thể dùng bulk attribute retrieval trên cùng MBean hoặc gom request, nhưng không biến nhiều MBean thành một snapshot nguyên tử. Kiểm tra API thực tế và đo duration của scrape.

## 4. Giới hạn khi đọc MemoryMXBean và MemoryPoolMXBean

### 4.1. used không đồng nghĩa live set

MemoryUsage.getUsed() là số byte đang được dùng trong memory pool theo định nghĩa runtime. Với heap, giá trị có thể bao gồm object chưa được GC thu hồi, kể cả object đã không còn reachable nhưng chưa được collection xử lý.

Vì vậy:

- Heap used cao trước GC không tự chứng minh leak.
- Heap used thấp ngay sau GC không chứng minh mọi native resource đã được release.
- Live set cần được đánh giá qua nhiều collection và profile phù hợp.
- Heap dump cung cấp object graph tại thời điểm dump, nhưng cũng có chi phí và semantics riêng.

### 4.2. committed không phải RSS

committed là dung lượng memory mà JVM đã commit/có thể dùng theo cách quản lý của pool. Nó không đồng nghĩa với resident physical pages hoặc tổng memory accounting của container.

Một process có thể có heap committed lớn hơn heap used; OS có thể chưa resident toàn bộ pages. Ngược lại, native memory ngoài heap có thể làm RSS cao dù heap committed thấp.

### 4.3. max có thể không xác định

MemoryUsage.getMax() có thể trả -1 nếu runtime không xác định được maximum. Không coi -1 là số byte âm hoặc thay thế nó bằng 0 mà không giữ trạng thái unsupported/unknown.

### 4.4. Pool name và layout phụ thuộc collector

Các MemoryPoolMXBean và tên pool thay đổi theo collector/JDK. Không hard-code giả định luôn có Eden, Survivor và Old Gen với đúng tên cố định. Hãy liệt kê pool được runtime expose và dùng MemoryType/name cùng metadata.

### 4.5. Đọc heap snapshot không đo native memory

MemoryMXBean và MemoryPoolMXBean chủ yếu mô tả heap/non-heap pools mà JVM expose. JNI allocation, allocator của thư viện bên thứ ba, GPU memory hoặc nhiều mapping của OS có thể không xuất hiện trong các bean này.

Dùng NMT, BufferPoolMXBean, library-specific metrics và OS process metrics để bổ sung.

## 5. Giới hạn của GarbageCollectorMXBean

### 5.1. Collection count/time là số tích lũy

GarbageCollectorMXBean.getCollectionCount() và getCollectionTime() thường trả tổng từ khi collector/JVM hoạt động. Chúng không phải số lần hoặc thời gian chỉ trong lần scrape hiện tại.

Để xem rate, lưu counter trước và sau rồi tính delta theo timestamp. Nếu JVM restart, collector bean đổi hoặc counter giảm, đánh dấu reset và bắt đầu baseline mới.

### 5.2. Giá trị không hỗ trợ

Một số implementation có thể trả -1 khi không hỗ trợ count/time. Giữ giá trị unknown trong telemetry. Không tính rate từ -1 hoặc coi nó là counter thực.

### 5.3. Collection time không thay thế GC log

Collection time là số liệu tổng hợp do runtime cung cấp. Nó không cho biết đầy đủ:

- Pause duration của từng event.
- Concurrent phase nào đang chạy.
- GC worker CPU.
- Evacuation failure hoặc degenerated cycle.
- Allocation stall/pacing.
- Heap occupancy trước/sau từng phase.
- Tác động tới request p99.

Dùng GC unified logging hoặc JFR khi cần phân tích phase và timeline. Chú ý semantics collector-specific và cách runtime tính thời gian.

### 5.4. Collector bean có thể thay đổi

Một JVM có thể expose nhiều collector bean, và số bean/name phụ thuộc collector. Không hard-code một bean tên cố định hoặc giả định chỉ có một collector. Ghi name và kiểm tra các bean hiện có.

## 6. Giới hạn của ThreadMXBean

ThreadMXBean là công cụ hữu ích nhưng các method khác nhau có chi phí và mức chi tiết khác nhau.

### 6.1. Thread count là snapshot

getThreadCount() trả số thread đang sống tại thời điểm đọc. Thread có thể start hoặc terminate ngay sau đó. getPeakThreadCount() là peak kể từ khi JVM khởi động hoặc lần reset peak gần nhất, không phải peak trong cửa sổ monitoring hiện tại.

getAllThreadIds() trả danh sách ID ở thời điểm gọi; một thread có thể kết thúc trước khi truy vấn getThreadInfo() cho ID đó. Code phải chấp nhận phần tử null hoặc thread không còn tồn tại.

### 6.2. ThreadInfo không phải lịch sử thread

getThreadInfo() cho biết trạng thái, stack trace, lock và thông tin thread ở thời điểm quan sát. Nó không ghi lại thread đã làm gì trước đó hoặc trong bao lâu.

Một snapshot RUNNABLE không chứng minh thread đang tiêu thụ CPU; thread có thể đang chờ native I/O hoặc hoạt động theo cách OS/runtime biểu diễn. Cần đối chiếu thread CPU time, OS thread state và nhiều snapshot.

### 6.3. Lấy toàn bộ thread info có chi phí

Các API như dumpAllThreads, getThreadInfo cho nhiều ID hoặc yêu cầu monitor/synchronizer details có thể:

- Duyệt qua nhiều thread.
- Tạo mảng và nhiều object ThreadInfo.
- Thu thập stack trace.
- Thu thập monitor/synchronizer metadata.
- Tốn CPU và allocation, đặc biệt khi có rất nhiều thread.
- Tạo output lớn khi serialize hoặc ghi log.

Chi phí cụ thể phụ thuộc JVM, số thread, độ sâu stack, lựa chọn monitor detail và cách gọi. Không poll toàn bộ dump nhiều lần mỗi giây.

### 6.4. Deadlock detection

findDeadlockedThreads() và findMonitorDeadlockedThreads() có thể hữu ích khi điều tra sự cố. Chúng cần kiểm tra quan hệ lock trên tập thread và không nên gọi liên tục như một metric rẻ.

Dùng theo lịch chậm hoặc khi có tín hiệu contention/deadlock. Sau khi phát hiện, thu thread dump để hiểu stack và lock owner.

### 6.5. CPU time và contention monitoring

getThreadCpuTime() và getThreadUserTime() có thể cần hỗ trợ từ OS/JVM và có chi phí phụ thuộc implementation. isThreadCpuTimeSupported() và isThreadCpuTimeEnabled() giúp kiểm tra capability.

Contention monitoring có thể bị tắt mặc định. setThreadContentionMonitoringEnabled(true) làm runtime thu thập thêm thông tin wait/blocked time và có thể tạo overhead. Chỉ bật khi cần điều tra và đo tác động.

### 6.6. Ví dụ lấy thread count và CPU time có kiểm soát

~~~java
import java.lang.management.ManagementFactory;
import java.lang.management.ThreadMXBean;

ThreadMXBean bean = ManagementFactory.getThreadMXBean();

System.out.println("live=" + bean.getThreadCount());
System.out.println("peak=" + bean.getPeakThreadCount());

if (bean.isThreadCpuTimeSupported()
        && bean.isThreadCpuTimeEnabled()) {
    long[] ids = bean.getAllThreadIds();

    for (long id : ids) {
        long cpuNanos = bean.getThreadCpuTime(id);
        if (cpuNanos >= 0) {
            System.out.printf("thread=%d cpuMs=%.3f%n",
                    id, cpuNanos / 1_000_000.0);
        }
    }
}
~~~

Ví dụ này phù hợp cho một lần khảo sát có giới hạn. Với process có hàng nghìn thread, truy vấn CPU time từng thread và in mọi kết quả mỗi giây có thể tạo overhead đáng kể. Nên giới hạn tần suất, chỉ theo dõi thread quan trọng hoặc tổng hợp ở phía collector.

## 7. Chi phí của các API quản trị

Chi phí không chỉ là thời gian thực thi method. Nó có thể bao gồm CPU, allocation, lock contention, safepoint interaction, serialization, network và lưu trữ dữ liệu.

### 7.1. Các thành phần chi phí

| Thành phần | Ví dụ | Hệ quả |
|---|---|---|
| CPU | Duyệt thread, tính trạng thái, đọc counters | CPU monitoring tăng |
| Allocation | Tạo ThreadInfo, arrays, CompositeData | Tăng allocation và GC |
| Runtime coordination | Thu thập stack/monitor metadata | Có thể làm chậm hoạt động đồng thời |
| Serialization | Chuyển MBean attributes thành wire format | CPU và heap tăng |
| Network | JMX remote round trip | Latency và timeout |
| Logging | Ghi thread dump hoặc JSON metrics lớn | Disk I/O, log volume |
| Cardinality | Một time series cho mỗi thread/resource | Monitoring backend quá tải |
| Contention | Nhiều scraper cùng query bean | Tranh chấp và duplicate work |

Không phải mọi API đều gây safepoint hoặc stop-the-world. Chi phí và synchronization behavior phụ thuộc method/JDK/implementation. Không suy luận rằng mọi lần gọi MXBean đều dừng ứng dụng.

### 7.2. Polling quá thường xuyên

Giả sử scraper gọi 15 MXBean mỗi 100 ms, mỗi call mất trung bình 2 ms. Chi phí thực tế không chỉ là 30 ms/second: remote serialization, allocation, burstiness và tác động lên application threads có thể làm overhead lớn hơn.

Nếu nhiều instance cùng scrape ở chu kỳ đồng bộ, chúng có thể tạo burst lên JMX endpoint hoặc monitoring backend. Dùng jitter để tránh tất cả instance query cùng lúc.

### 7.3. Monitoring có thể làm thay đổi hệ thống được đo

Đây là observer effect: hoạt động đo tạo ra một phần tải mới.

Ví dụ:

- Tạo ThreadInfo[] liên tục làm tăng allocation.
- Ghi stack trace lớn làm tăng log I/O.
- Query MBean từ xa tăng CPU và network.
- Tạo label theo thread ID làm tăng cardinality.
- Bật contention monitoring thay đổi chi phí runtime.
- Lấy heap dump tạo pause/IO và file lớn.

Vì vậy, phải đo overhead của chính telemetry, không giả định monitoring miễn phí.

## 8. JMX local và remote

### 8.1. Local MXBean access

ManagementFactory.getMemoryMXBean() hoặc getThreadMXBean() cho phép truy cập platform MXBean trong cùng process. Việc lấy reference bean thường rẻ, nhưng gọi method cụ thể vẫn có chi phí tùy dữ liệu cần thu.

Không tạo lại toàn bộ monitoring framework hoặc truy vấn toàn bộ bean trong hot path của request.

### 8.2. Remote JMX

Remote JMX cho phép một process khác truy vấn MBean qua connector. Một request có thể cần network round trip, authentication/authorization, serialization/deserialization, MBean server dispatch, attribute lookup và conversion.

Remote JMX có thể timeout hoặc thất bại do network, endpoint, credential hoặc MBean server overload. Xử lý như một dependency quan sát không hoàn hảo: có timeout, retry có giới hạn và trạng thái unavailable.

### 8.3. Không expose JMX tùy tiện ra mạng công cộng

JMX có thể cung cấp thông tin nhạy cảm và trong một số cấu hình cho phép thao tác quản trị. Bảo vệ endpoint bằng network isolation, authentication, TLS và authorization phù hợp. Không bật remote management với cổng mở và không có kiểm soát.

### 8.4. Bulk retrieval không đồng nghĩa atomic snapshot

Có thể dùng MBeanServerConnection.getAttributes() để lấy nhiều attribute của cùng MBean trong một lần gọi, giảm round trip. Tuy nhiên, giá trị vẫn được đọc theo implementation và không bảo đảm đồng bộ với MBean khác.

Gom request giúp giảm overhead network, không loại bỏ temporal skew.

## 9. Phân tầng telemetry theo chi phí

Một chiến lược tốt không gọi mọi API với cùng tần suất.

### 9.1. Tier 1: metric rẻ, tần suất cao

Ví dụ:

- Heap used/committed.
- Thread count.
- GC count/time counters.
- Class count.
- Pool active/idle/pending.
- Request throughput và latency histogram.

Có thể poll mỗi vài giây tùy hệ thống và overhead đo được. Không có chu kỳ chuẩn cho mọi ứng dụng.

### 9.2. Tier 2: metric trung bình, tần suất thấp hơn

Ví dụ:

- Memory pool usage chi tiết.
- BufferPoolMXBean.
- OS process CPU/memory.
- Thread CPU time cho tập thread giới hạn.
- Native Memory Tracking summary.
- JMX attributes nhiều trường.

Poll thưa hơn hoặc chỉ khi có dấu hiệu bất thường.

### 9.3. Tier 3: diagnostics đắt, theo trigger

Ví dụ:

- Full thread dump có monitor/synchronizer details.
- Deadlock detection.
- Heap dump.
- NMT detail/diff.
- JFR recording profile chi tiết.
- Native profiler hoặc core dump.

Chỉ chạy khi có incident, ngưỡng cảnh báo hoặc một phiên điều tra có thời hạn. Xác định nơi lưu, dung lượng, quyền truy cập và tác động trước khi thu.

### 9.4. Sơ đồ tiered observation

~~~mermaid
flowchart TD
    A["Application workload"] --> B["Tier 1: cheap gauges/counters"]
    B --> C{"Anomaly threshold crossed?"}
    C -->|"No"| B
    C -->|"Yes"| D["Tier 2: richer MXBean / OS metrics"]
    D --> E{"Need deeper evidence?"}
    E -->|"No"| F["Correlate and diagnose"]
    E -->|"Yes"| G["Tier 3: JFR / thread dump / heap dump / NMT detail"]
    G --> F
~~~

Tier 3 không nên tự kích hoạt vô hạn khi process đã quá tải. Có cooldown, rate limit và circuit breaker để tránh diagnostics làm sự cố nặng hơn.

## 10. Tính delta và xử lý reset đúng cách

### 10.1. Lưu giá trị và timestamp trước đó

Một counter cần cặp dữ liệu (value, timestamp) để tính rate. Dùng monotonic time như System.nanoTime() cho elapsed duration trong cùng process. Wall-clock time dùng để correlate giữa máy và log, nhưng có thể bị điều chỉnh.

~~~java
long nowNanos = System.nanoTime();
long countNow = gcBean.getCollectionCount();

long deltaCount = countNow - previousCount;
long elapsedNanos = nowNanos - previousNanos;

if (previousCount >= 0
        && countNow >= previousCount
        && elapsedNanos > 0) {
    double collectionsPerSecond =
            deltaCount * 1_000_000_000.0 / elapsedNanos;
}
~~~

Nếu counter giảm, có thể process restart, bean đổi hoặc implementation reset. Không phát ra rate âm như thể đó là hoạt động thật; đánh dấu reset và tạo baseline mới.

### 10.2. Giá trị -1 là unknown

Một số MXBean trả -1 cho dữ liệu không hỗ trợ hoặc không xác định. Trước khi tính delta, kiểm tra cả giá trị trước và sau. Không biến unknown thành 0 vì điều đó tạo spike giả ở lần kế tiếp.

### 10.3. Cửa sổ sampling

Rate 1 phút có thể làm mượt burst 5 giây. Rate 1 giây có thể phản ánh biến động nhanh hơn nhưng nhạy với jitter và chi phí scrape. Chọn cửa sổ theo mục tiêu cảnh báo và tần suất sự kiện.

### 10.4. Restart và process identity

Khi process restart, counter tích lũy bắt đầu lại. Dùng process start time, PID kết hợp identity hoặc runtime uptime để phát hiện instance mới. PID có thể được tái sử dụng nên không dùng PID đơn lẻ làm identity dài hạn.

### 10.5. Ví dụ đọc GC counters an toàn

~~~java
import java.lang.management.GarbageCollectorMXBean;
import java.lang.management.ManagementFactory;

for (GarbageCollectorMXBean gc :
        ManagementFactory.getGarbageCollectorMXBeans()) {
    long count = gc.getCollectionCount();
    long timeMs = gc.getCollectionTime();

    if (count < 0 || timeMs < 0) {
        System.out.println(gc.getName() + ": unsupported");
        continue;
    }

    System.out.printf("%s count=%d timeMs=%d%n",
            gc.getName(), count, timeMs);
}
~~~

Đoạn code đọc snapshot counters. Để tính rate, lưu giá trị và timestamp qua các lần poll, đồng thời xử lý bean name thay đổi và process restart.

## 11. Tránh overhead trong code monitoring

### 11.1. Không gọi management API trong hot path

Không nên gọi full thread dump, deadlock detection hoặc đọc mọi thread CPU time trong mỗi request. Thu thập ở background thread có giới hạn, sau đó publish metric đã tổng hợp.

### 11.2. Giới hạn tần suất và thời gian

- Dùng scheduler với chu kỳ rõ ràng.
- Thêm jitter giữa các instance.
- Đặt timeout cho remote JMX.
- Giới hạn số retry.
- Không chồng lấn hai lần scrape nếu lần trước chưa xong.
- Bỏ qua hoặc giảm chi tiết khi collector đang quá tải.
- Ghi metric về chính scrape duration và scrape failures.

### 11.3. Không tạo object graph quá lớn

Tránh giữ toàn bộ ThreadInfo[], stack trace và CompositeData lâu hơn cần thiết. Tổng hợp số liệu, lọc thread cần theo dõi và giải phóng reference sau khi gửi.

Không serialize toàn bộ thread dump thành metric labels. Dùng diagnostic artifact riêng, có access control và retention.

### 11.4. Không khóa application khi scrape

Instrumentation nên đọc dữ liệu từ API quản trị mà không giữ application lock lâu. Nếu tự viết registry resource, dùng cấu trúc thread-safe và snapshot copy có giới hạn. Không lấy global lock trong khi duyệt mọi resource nếu điều đó chặn request.

### 11.5. Cardinality và label design

Không dùng thread name, thread ID, request ID, file path hoặc object identity làm label không giới hạn. Thay vào đó, nhóm theo pool, subsystem, resource type hoặc role. Nếu cần thread-level detail, lưu trong profile hoặc log có giới hạn.

### 11.6. Scrape duration là metric bắt buộc

Ghi:

- management_scrape_duration_seconds.
- management_scrape_failures_total.
- management_scrape_skipped_total.
- management_api_calls_total theo nhóm API.
- management_snapshot_age_seconds.
- management_payload_bytes nếu hữu ích.

Nếu scrape duration tăng cùng application latency, monitoring có thể đang tạo áp lực hoặc endpoint bị quá tải.

## 12. Ví dụ một collector nhẹ có timestamp

Ví dụ sau minh họa việc lấy một số metric cơ bản, giữ thời điểm bắt đầu/kết thúc và không thu full thread dump:

~~~java
import java.lang.management.GarbageCollectorMXBean;
import java.lang.management.ManagementFactory;
import java.lang.management.MemoryMXBean;
import java.lang.management.ThreadMXBean;
import java.time.Instant;
import java.util.List;

public final class RuntimeSnapshot {
    public record Sample(
            Instant wallTime,
            long startedNanos,
            long completedNanos,
            long heapUsed,
            long heapCommitted,
            int liveThreads,
            List<GcSample> collectors) {}

    public record GcSample(String name, long count, long timeMs) {}

    public static Sample capture() {
        long started = System.nanoTime();
        Instant wallTime = Instant.now();

        MemoryMXBean memory = ManagementFactory.getMemoryMXBean();
        ThreadMXBean threads = ManagementFactory.getThreadMXBean();

        var heap = memory.getHeapMemoryUsage();

        List<GcSample> gcSamples =
                ManagementFactory.getGarbageCollectorMXBeans()
                        .stream()
                        .map(RuntimeSnapshot::readGc)
                        .toList();

        int liveThreads = threads.getThreadCount();
        long completed = System.nanoTime();

        return new Sample(
                wallTime,
                started,
                completed,
                heap.getUsed(),
                heap.getCommitted(),
                liveThreads,
                List.copyOf(gcSamples));
    }

    private static GcSample readGc(GarbageCollectorMXBean gc) {
        return new GcSample(
                gc.getName(),
                gc.getCollectionCount(),
                gc.getCollectionTime());
    }
}
~~~

Ví dụ yêu cầu Java 16+ vì dùng record và Stream.toList(). Có thể thay bằng class thông thường hoặc collector tương ứng nếu baseline thấp hơn.

### 12.1. Cách diễn giải sample window

startedNanos và completedNanos cho biết thời gian capture. wallTime là mốc wall clock gần thời điểm bắt đầu. Các bean được đọc tuần tự bên trong khoảng này, vì vậy không coi tất cả field có cùng instant.

Nếu capture mất 200 ms, dashboard nên thể hiện timestamp/age phù hợp. Với remote JMX, ghi cả request duration và timeout.

### 12.2. Không biến snapshot thành sự thật tuyệt đối

Tên record là RuntimeSnapshot, nhưng về semantics nó là một tập quan sát có khoảng thời gian. Khi cần consistency mạnh hơn, phải dùng cơ chế instrumentation riêng có sequence/version hoặc một event stream; MXBean không cung cấp transaction snapshot toàn JVM.

## 13. Khi nào cần thread dump, heap dump và JFR?

### 13.1. Thread dump

Dùng khi:

- Thread count tăng bất thường.
- Request bị treo hoặc throughput giảm.
- Lock contention hoặc deadlock nghi ngờ.
- Executor queue tăng và worker không tiến triển.

Lấy một vài dump cách nhau vài giây có thể giúp phân biệt thread đang chạy, chờ lock hoặc bị block. Không lấy hàng chục full dump liên tục nếu chưa đánh giá chi phí và dung lượng.

### 13.2. Heap dump

Dùng khi:

- Heap sau GC có xu hướng tăng.
- Có nghi ngờ object retention.
- Cần dominator tree hoặc GC root paths.
- Muốn tìm cache/collection giữ object.

Heap dump có thể tốn thời gian, tạo file lớn và ảnh hưởng latency/memory. Xác định dung lượng đĩa, quyền truy cập và cách bảo vệ dữ liệu trước khi tạo. Không dùng heap dump như metric polling.

### 13.3. JFR

JFR phù hợp khi cần timeline của GC, allocation, thread, lock, CPU hoặc I/O. Recording có thể chạy liên tục với profile phù hợp hoặc bật theo trigger. Chọn event settings theo mục tiêu; event chi tiết hơn có thể tăng overhead và file size.

### 13.4. NMT và OS metrics

NMT giúp theo dõi một số native memory categories của HotSpot. OS metrics cho RSS, virtual memory, file descriptors, handles, socket states và CPU. Hai nguồn này bổ sung cho MXBean nhưng có semantics khác nhau.

## 14. Thiết kế cảnh báo từ snapshot

### 14.1. Dùng nhiều tín hiệu

Không cảnh báo chỉ vì heap used vượt một ngưỡng tại một lần scrape. Kết hợp:

- Heap occupancy và xu hướng sau GC.
- Allocation rate và GC frequency.
- Pause distribution.
- RSS/container memory.
- Thread count và thread growth.
- Request latency/error rate.
- Pool active/idle/pending.
- Scrape age và scrape failures.

### 14.2. Hysteresis

Dùng ngưỡng vào và ngưỡng thoát khác nhau để tránh cảnh báo bật/tắt liên tục. Ví dụ, cảnh báo khi metric vượt ngưỡng trong một số cửa sổ liên tiếp và chỉ clear khi xuống thấp hơn ngưỡng clear.

### 14.3. Xử lý stale data

Nếu scraper timeout, không giữ giá trị cũ như thể đó là giá trị hiện tại. Publish scrape failure và sample age. Dashboard cần phân biệt zero, unknown và stale.

### 14.4. Không cảnh báo từ counter thô

GC count tăng là bình thường. Dùng delta/rate và liên hệ với allocation, latency, CPU. Tương tự, total class loaded tăng trong startup là bình thường; class unload và loaded count cần được diễn giải theo lifecycle.

## 15. Đo overhead của chính monitoring

### 15.1. Thiết kế A/B

Chạy cùng workload trong hai cấu hình:

- A: monitoring tối thiểu hoặc tắt phần collector đang thử.
- B: monitoring bật với tần suất và API thực tế.

Giữ JDK, heap, CPU quota, request mix và duration giống nhau. Lặp lại đủ lượt để giảm ảnh hưởng noise.

### 15.2. Metric cần so sánh

- Application throughput.
- Request p50/p95/p99.
- CPU process và CPU throttling.
- Allocation rate và GC frequency.
- Heap usage và RSS.
- Management scrape duration.
- Số object được tạo bởi telemetry nếu có profiler.
- JMX network bytes và timeout.
- Log volume/disk I/O.

Nếu monitoring làm p99 tăng hoặc CPU tăng đáng kể, giảm tần suất, giảm chi tiết hoặc chuyển diagnostics đắt sang trigger.

### 15.3. Đo riêng API đắt

Benchmark dumpAllThreads, deadlock detection hoặc per-thread CPU queries riêng trên các mức thread count khác nhau. Không extrapolate kết quả từ máy 20 thread sang process 10.000 thread.

### 15.4. Không bỏ monitoring chỉ vì có overhead

Mục tiêu là chọn mức quan sát có ích với chi phí chấp nhận được. Một metric rẻ giúp phát hiện sự cố sớm có thể tiết kiệm nhiều hơn chi phí scrape. Hãy định lượng trade-off thay vì bật tất cả hoặc tắt tất cả.

## 16. Những ngộ nhận cần tránh

| Ngộ nhận | Cách hiểu đúng |
|---|---|
| MXBean snapshot là trạng thái nguyên tử của JVM | Các bean được đọc riêng và có temporal skew |
| Heap used là live set | Có thể gồm object chưa được GC xử lý |
| Heap committed bằng RSS | Hai metric có semantics khác nhau |
| GC collection time là pause time | Đây là số tổng hợp, không thay thế từng event log |
| Thread count là lịch sử thread | Nó chỉ là số sống tại thời điểm đọc |
| ThreadInfo cho biết thread đã làm gì | Nó là snapshot stack/state, không phải lịch sử |
| -1 nghĩa là 0 | Thường biểu thị unsupported/unknown |
| Poll càng nhanh càng tốt | Poll nhanh tăng overhead và vẫn có thể bỏ lỡ event |
| Full thread dump là metric rẻ | Nó có thể tạo CPU, allocation và output lớn |
| JMX remote giống local call | Có network, serialization, auth và timeout |
| Tất cả MXBean được đọc cùng timestamp | Không có transaction snapshot chung |
| Monitoring không ảnh hưởng ứng dụng | Observer effect có thể làm tăng CPU, allocation và latency |
| JFR ghi mọi thứ không mất dữ liệu | Recording có event settings, sampling, buffer và overhead |
| Một counter tăng nghĩa là có vấn đề | Cần delta/rate và workload context |
| RSS không giảm chứng minh GC không chạy | Native allocator/OS có thể giữ memory |

## 17. Checklist thiết kế runtime monitoring

- Mỗi metric là gauge, counter, rate, histogram hay event?
- Metric có semantics và đơn vị được ghi rõ không?
- Counter có xử lý restart, reset và -1 không?
- Mỗi sample có timestamp và scrape duration không?
- Các MBean được đọc tuần tự có temporal skew không?
- Poll interval có dựa trên mục tiêu phát hiện và overhead không?
- API đắt có chỉ chạy theo trigger không?
- Thread dump/heap dump/JFR có giới hạn tần suất và retention không?
- Có timeout, retry cap và jitter cho remote JMX không?
- Monitoring có tránh hot path và global lock không?
- Có giới hạn thread-level labels/cardinality không?
- Có theo dõi scrape duration, failure và sample age không?
- Dashboard phân biệt zero, unknown và stale không?
- Có đo overhead bằng A/B workload không?
- Có kết hợp MXBean với JFR, GC logs và OS metrics khi cần không?
- Có bảo vệ JMX endpoint và diagnostic artifacts không?

## Ghi nhớ

Số liệu từ MXBean là các quan sát riêng lẻ, không phải một snapshot nguyên tử của toàn JVM và không lưu đầy đủ lịch sử giữa hai lần đọc. Gauge mô tả trạng thái tại thời điểm lấy mẫu; counter tích lũy cần delta/rate và phải xử lý restart hoặc giá trị unsupported; histogram và event stream giúp hiểu phân bố/timeline. MemoryMXBean không cho biết toàn bộ native memory, GarbageCollectorMXBean không thay thế GC logs, và ThreadMXBean không biến thread dump thành lịch sử hoạt động. Các API chẩn đoán có thể tạo CPU, allocation, serialization, network và log overhead. Hãy phân tầng telemetry: metric rẻ poll thường xuyên, metric chi tiết poll thưa hơn, diagnostics đắt chạy theo trigger. Gắn timestamp, đo scrape duration, đặt timeout/rate limit, tránh cardinality vô hạn và kiểm chứng observer effect bằng benchmark. Một hệ thống monitoring tốt phải cung cấp đủ bằng chứng để chẩn đoán mà không trở thành nguồn tải mới khó kiểm soát.

