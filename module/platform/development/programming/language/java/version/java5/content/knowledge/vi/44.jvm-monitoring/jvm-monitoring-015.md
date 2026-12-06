# Chi phí giám sát và giới hạn khả năng đo trên từng JVM

## 1. Giám sát JVM luôn có chi phí

Giám sát JVM giúp vận hành hiểu heap đang tăng hay giảm, garbage collection hoạt động ra sao, số thread có bất thường không và tiến trình có còn khỏe mạnh không. Java cung cấp JMX và các MXBean chuẩn để đọc nhiều số liệu của từng JVM. Những số liệu này hữu ích, nhưng việc thu thập chúng không miễn phí và không thể mô tả mọi chi tiết của ứng dụng.

Mỗi lần đọc metric có thể tiêu tốn CPU, cấp phát object, lấy khóa nội bộ, duyệt danh sách hoặc stack của thread, chuyển dữ liệu qua JMX và serialize kết quả. Khi scrape quá thường xuyên hoặc thu thập quá nhiều chi tiết, chính hệ thống giám sát có thể làm tăng tải, độ trễ và lượng dữ liệu.

Mục tiêu thực tế là chọn một tập metric đủ để phát hiện thay đổi quan trọng, lấy mẫu với tần suất phù hợp và hiểu giới hạn của từng phép đo. Không có một API hay một con số duy nhất phản ánh đầy đủ trạng thái của JVM.

Bài học tập trung vào các nền tảng còn áp dụng trong Java hiện đại:

- JMX platform MBean server và các MXBean chuẩn.
- Gauge, counter, delta và cách tính rate.
- Chi phí polling, stack trace, JMX serialization và export.
- Giới hạn của heap, non-heap, GC và thread metrics.
- Khác biệt giữa số liệu JVM, process, host và container.
- Thread CPU time và contention monitoring khi runtime hỗ trợ.
- JDK Flight Recorder trên runtime hiện đại.
- Tần suất lấy mẫu, cardinality, bảo mật và kiểm chứng overhead.

Các API quản lý cốt lõi có từ những phiên bản Java trước và vẫn hiện diện trong JDK hiện đại. Các extension phụ thuộc vendor hoặc JDK được nhận diện rõ, không coi là hợp đồng portable.

## 2. Đo cái gì và đo ở phạm vi nào?

Trước khi chọn MXBean, cần xác định câu hỏi vận hành. Một metric chỉ hữu ích khi biết nó đại diện cho phạm vi nào:

| Phạm vi | Ví dụ | Điều metric có thể trả lời |
| --- | --- | --- |
| JVM instance | Heap usage, GC count, thread count | Một tiến trình Java đang sử dụng tài nguyên ra sao? |
| OS process | CPU time của process, RSS | Process Java chiếm bao nhiêu CPU hoặc bộ nhớ vật lý? |
| Host | CPU load, physical memory, disk I/O | Máy chạy JVM đang chịu tải tổng thể thế nào? |
| Container | CPU quota, memory limit, throttling | JVM đang hoạt động dưới giới hạn container nào? |
| Application | Request rate, latency, error rate, queue depth | Người dùng và nghiệp vụ đang trải nghiệm điều gì? |
| Cluster/service | Availability, saturation, SLO | Toàn dịch vụ đang đáp ứng mục tiêu vận hành không? |

MXBean chuẩn thường mô tả JVM hoặc các khía cạnh quản lý của runtime. Chúng không tự cung cấp đầy đủ process, container, application hay cluster telemetry.

Ví dụ, heap còn trống không có nghĩa process còn nhiều RAM; process có CPU thấp không có nghĩa request latency tốt; GC time thấp cũng không chứng minh ứng dụng không bị nghẽn I/O. Ghép metric JVM với metric hệ điều hành và metric nghiệp vụ để giải thích nguyên nhân.

## 3. JMX và platform MXBean

Java Management Extensions (JMX) cung cấp cơ chế quản lý và quan sát object được đăng ký trong MBean server. `ManagementFactory` cung cấp các MXBean chuẩn của JVM đang chạy:

- `MemoryMXBean`: heap và non-heap memory usage.
- `MemoryPoolMXBean`: usage theo memory pool.
- `GarbageCollectorMXBean`: số lần và thời gian collection được báo cáo.
- `ThreadMXBean`: số thread và một số phép đo thread.
- `RuntimeMXBean`: thông tin runtime, start time và uptime.
- `ClassLoadingMXBean`: số class đã load, đang load và đã unload.
- `CompilationMXBean`: thông tin JIT compilation nếu runtime hỗ trợ.

Ví dụ lấy các MXBean:

~~~java
import java.lang.management.ManagementFactory;
import java.lang.management.MemoryMXBean;
import java.lang.management.ThreadMXBean;
import java.util.List;
import java.lang.management.GarbageCollectorMXBean;

MemoryMXBean memory =
        ManagementFactory.getMemoryMXBean();

ThreadMXBean threads =
        ManagementFactory.getThreadMXBean();

List<GarbageCollectorMXBean> collectors =
        ManagementFactory.getGarbageCollectorMXBeans();

System.out.println(
        "Heap used: " + memory.getHeapMemoryUsage().getUsed());

System.out.println(
        "Live threads: " + threads.getThreadCount());

for (int i = 0; i < collectors.size(); i++) {
    GarbageCollectorMXBean gc = collectors.get(i);
    System.out.println(
            gc.getName() + ": " + gc.getCollectionCount());
}
~~~

Các lời gọi trên đọc snapshot hoặc counter từ JVM. Không nên gọi tất cả MXBean nhiều lần trong một request nghiệp vụ. Tạo một chu kỳ thu thập có kiểm soát, gom các giá trị cần thiết rồi export.

## 4. Gauge và counter có cách diễn giải khác nhau

Metric dạng gauge mô tả giá trị tại thời điểm lấy mẫu. Ví dụ:

- Heap used hiện tại.
- Số thread hiện tại.
- Số class đang được load.
- Queue size tại thời điểm quan sát.

Metric dạng counter thường tăng tích lũy trong vòng đời process. Ví dụ:

- Tổng số GC collection được báo cáo.
- Tổng thời gian GC được báo cáo.
- Tổng số thread đã được tạo.
- Uptime hoặc tổng CPU time nếu extension cung cấp.

Không tính rate bằng cách lấy counter hiện tại chia cho uptime một cách máy móc nếu cần biết tốc độ trong khoảng gần nhất. Hãy lưu hai snapshot cùng process identity và tính delta theo thời gian:

\[
rate = \frac{counter_{new} - counter_{old}}{time_{new} - time_{old}}
\]

Nếu counter giảm, process có thể đã restart, JVM identity thay đổi hoặc counter không còn cùng vòng đời. Bỏ delta đó và khởi tạo baseline mới. Nếu giá trị là `-1`, API đang báo không xác định hoặc không hỗ trợ; không diễn giải thành số âm thực tế.

## 5. Chi phí polling phụ thuộc loại metric

Không phải mọi MXBean call đều có cùng chi phí. Đọc một gauge đơn giản thường rẻ hơn việc lấy thông tin của toàn bộ thread kèm stack trace. Chi phí còn tùy JVM, số thread, số memory pool, provider, tần suất gọi và cách export.

Các nguồn overhead thường gặp:

1. Gọi API quản lý và lấy snapshot.
2. Duyệt danh sách bean, memory pool hoặc thread.
3. Tạo object, map, chuỗi và nhãn metric.
4. Lấy stack trace hoặc thông tin lock của thread.
5. Serialize metric thành JMX response, JSON hoặc định dạng exporter.
6. Gửi metric qua mạng và xử lý ở collector.
7. Tạo log hoặc trace bổ sung để giải thích metric.
8. Tranh chấp tài nguyên CPU, allocation và lock với ứng dụng.

Polling càng thường xuyên thì chi phí tích lũy càng lớn. Chọn chu kỳ dựa trên mục tiêu phát hiện sự cố và tải thực tế; metric heap tổng quát thường không cần lấy ở cùng tần suất với event chẩn đoán ngắn hạn.

## 6. Tách metric thường trực và phép đo chẩn đoán sâu

Một thiết kế dễ vận hành có hai lớp:

| Lớp | Nội dung | Tần suất |
| --- | --- | --- |
| Metric thường trực | Heap, non-heap, GC counters, thread count, class count, uptime | Định kỳ, với chu kỳ phù hợp tải và SLO |
| Chẩn đoán theo nhu cầu | Thread dump, stack traces, lock details, JFR recording chuyên sâu | Khi có tín hiệu bất thường hoặc điều tra có chủ đích |

Không lấy full thread dump hoặc stack trace cho mọi thread ở mỗi lần scrape. Một JVM có hàng nghìn thread có thể tạo ra lượng dữ liệu lớn, tốn CPU, allocation, serialization và băng thông.

Hãy bắt đầu bằng metric nhẹ để phát hiện xu hướng. Khi cần tìm nguyên nhân, kích hoạt chẩn đoán có giới hạn thời gian, kiểm soát quyền truy cập và ghi lại thời điểm bắt đầu/kết thúc để đối chiếu với tải.

## 7. Heap usage không phải tổng bộ nhớ của process

`MemoryMXBean.getHeapMemoryUsage()` trả về `MemoryUsage` của heap:

- `init`: dung lượng khởi tạo được yêu cầu hoặc được báo cáo.
- `used`: lượng heap đang được sử dụng theo định nghĩa runtime.
- `committed`: lượng bộ nhớ heap mà JVM đã cam kết có thể sử dụng.
- `max`: giới hạn tối đa nếu runtime xác định được; có thể là `-1`.

`used` không phải kích thước heap đã commit. `committed` cũng không phải toàn bộ RAM vật lý mà process đang chiếm. Heap là một vùng trong bộ nhớ process; process còn có native memory, thread stacks, code cache, direct buffers, thư viện native và cấu trúc runtime khác.

Ví dụ đọc heap và non-heap:

~~~java
import java.lang.management.ManagementFactory;
import java.lang.management.MemoryMXBean;
import java.lang.management.MemoryUsage;

MemoryMXBean memory =
        ManagementFactory.getMemoryMXBean();

MemoryUsage heap = memory.getHeapMemoryUsage();
MemoryUsage nonHeap = memory.getNonHeapMemoryUsage();

System.out.println("Heap used/committed/max: "
        + heap.getUsed() + "/"
        + heap.getCommitted() + "/"
        + heap.getMax());

System.out.println("Non-heap used/committed/max: "
        + nonHeap.getUsed() + "/"
        + nonHeap.getCommitted() + "/"
        + nonHeap.getMax());
~~~

Không cộng heap used và non-heap used rồi gọi đó là RSS hoặc process memory. Hai số liệu không bao phủ mọi vùng native và không có cùng ý nghĩa với resident set size của hệ điều hành.

## 8. Memory pool giúp khoanh vùng nhưng vẫn là snapshot

`MemoryPoolMXBean` cho phép xem usage theo pool do JVM cung cấp. Tên và số lượng pool có thể thay đổi theo collector, JDK và cấu hình heap.

Có thể đọc danh sách pool:

~~~java
import java.lang.management.ManagementFactory;
import java.lang.management.MemoryPoolMXBean;
import java.lang.management.MemoryUsage;
import java.util.List;

List<MemoryPoolMXBean> pools =
        ManagementFactory.getMemoryPoolMXBeans();

for (int i = 0; i < pools.size(); i++) {
    MemoryPoolMXBean pool = pools.get(i);
    MemoryUsage usage = pool.getUsage();

    if (usage != null) {
        System.out.println(
                pool.getName() + " used=" + usage.getUsed()
                + " committed=" + usage.getCommitted());
    }
}
~~~

Một pool có thể không cung cấp usage ở một số thời điểm hoặc không hỗ trợ mọi ngưỡng. Không hardcode tên pool như một hợp đồng ổn định cho mọi collector. Dùng tên bean để hiển thị/nhận diện trong runtime hiện tại, nhưng không gắn logic nghiệp vụ vào danh sách pool cố định.

Snapshot pool không phải lịch sử allocation. Nó không cho biết object nào đã cấp phát, call site nào gây giữ object hoặc retention path nào ngăn GC thu hồi.

## 9. Memory threshold và notification có giới hạn

Một số `MemoryPoolMXBean` hỗ trợ usage threshold hoặc collection usage threshold. Ứng dụng có thể kiểm tra capability bằng các method hỗ trợ tương ứng và đăng ký notification listener trên `MemoryMXBean`.

Ngưỡng hữu ích để phát hiện pool tiến gần giới hạn, nhưng không phải cơ chế dự báo chính xác thời điểm hết bộ nhớ:

- Không phải pool nào cũng hỗ trợ threshold.
- Ngưỡng được kiểm tra theo hành vi và thời điểm của runtime/collector.
- Notification có thể đến sau khi trạng thái đã thay đổi.
- Threshold không ngăn allocation vượt giới hạn.
- Notification listener cũng có chi phí và cần được quản lý vòng đời.

Không bật threshold trên mọi pool theo mặc định. Chọn pool có ý nghĩa, xác minh capability, đặt ngưỡng phù hợp và kiểm thử với collector thực tế. Cần có xử lý lỗi khi runtime không hỗ trợ thao tác yêu cầu.

## 10. GC count và GC time không phải latency của từng lần GC

`GarbageCollectorMXBean` cung cấp `getCollectionCount()` và `getCollectionTime()`:

- Collection count là số lần collection mà bean báo cáo.
- Collection time là thời gian tích lũy được ước lượng cho các collection mà bean quản lý.

Các method có thể trả `-1` khi thông tin không được xác định. Thời gian collection thường là số tích lũy theo millisecond và có thể chỉ mang tính ước lượng. Nó không phải histogram pause time, không cho biết từng pause bắt đầu lúc nào và không đo đầy đủ mọi công việc concurrent của collector.

Ví dụ tính delta:

~~~java
long countNow = gc.getCollectionCount();
long timeNow = gc.getCollectionTime();

if (countPrevious >= 0 && countNow >= countPrevious
        && timeNow >= timePrevious) {

    long collections = countNow - countPrevious;
    long elapsedGcMillis = timeNow - timePrevious;

    System.out.println("Collections in interval: " + collections);
    System.out.println("Reported GC time delta: " + elapsedGcMillis);
}
~~~

Không cộng collection time của nhiều bean rồi gọi kết quả là tổng pause time của ứng dụng. Các collector có thể quản lý những pha hoặc vùng khác nhau; ý nghĩa và cách báo cáo phụ thuộc implementation. Dùng GC logs hoặc JFR khi cần phân tích pause, concurrent phase và nguyên nhân chi tiết.

## 11. GC metrics không giải thích nguyên nhân allocation hoặc retention

GC count tăng nhanh có thể liên quan đến allocation rate cao, heap nhỏ, workload thay đổi hoặc collector behavior. Nhưng chỉ nhìn count/time không chỉ ra object type hay call site gây allocation.

Các câu hỏi khác nhau cần công cụ khác nhau:

- Allocation rate: đo lượng object được tạo theo thời gian bằng event/profiling phù hợp.
- Object retention: phân tích heap dump hoặc object graph khi cần.
- Pause distribution: dùng GC event/log hoặc JFR.
- Promotion/old generation pressure: xem collector-specific metrics và event.
- Leak: quan sát xu hướng sau nhiều chu kỳ tải và phân tích object còn reachable.

Heap dump có thể rất lớn, tạo I/O và pause đáng kể, đồng thời chứa dữ liệu nhạy cảm. Chỉ tạo theo quy trình chẩn đoán có quyền, dung lượng và nơi lưu an toàn.

## 12. Thread count rẻ hơn full thread inspection

`ThreadMXBean` cung cấp các gauge như:

- `getThreadCount()`: số thread đang sống.
- `getPeakThreadCount()`: số thread sống cao nhất kể từ khi JVM bắt đầu hoặc reset peak.
- `getDaemonThreadCount()`: số daemon thread đang sống.
- `getTotalStartedThreadCount()`: tổng số thread đã được tạo theo counter của JVM.

Đây là các số liệu hữu ích để theo dõi thread leak, pool tăng bất thường hoặc tải thay đổi. Nhưng thread count không cho biết thread đang làm gì, đang chờ tài nguyên nào hay có bao nhiêu request bị nghẽn.

Không gọi `getAllThreadIds()` rồi lấy stack trace của tất cả thread ở mọi chu kỳ metric thường trực. Khi cần điều tra, giới hạn tần suất, độ sâu stack và phạm vi thread; cân nhắc dùng công cụ chẩn đoán của JDK phù hợp runtime.

## 13. Thread CPU time là capability tùy chọn

`ThreadMXBean` có thể hỗ trợ đo CPU time theo thread. Không phải runtime nào cũng hỗ trợ hoặc bật sẵn. Kiểm tra capability trước:

~~~java
ThreadMXBean threads =
        ManagementFactory.getThreadMXBean();

if (threads.isThreadCpuTimeSupported()) {
    if (!threads.isThreadCpuTimeEnabled()) {
        threads.setThreadCpuTimeEnabled(true);
    }

    long threadId = Thread.currentThread().getId();
    long cpuNanos = threads.getThreadCpuTime(threadId);

    System.out.println("Thread CPU nanos: " + cpuNanos);
}
~~~

Việc bật CPU-time monitoring có thể phát sinh overhead và phụ thuộc quyền quản lý của runtime. Giá trị có thể là `-1` nếu không khả dụng hoặc không đo được. Hãy kiểm tra trạng thái hỗ trợ, đo chi phí trước/sau khi bật và tránh lấy CPU time cho mọi thread quá thường xuyên nếu thread count lớn.

CPU time của một thread là thời gian CPU được tính cho thread đó, không phải wall-clock latency. Một thread chờ I/O lâu có thể có wall time cao nhưng CPU time thấp.

Nếu cần theo dõi nhiều thread, lấy danh sách ID và giới hạn phạm vi đo. Không gọi method cho mọi ID ở mỗi lần scrape nếu chưa đo chi phí:

~~~java
long[] ids = threads.getAllThreadIds();

for (int i = 0; i < ids.length; i++) {
    long cpuNanos = threads.getThreadCpuTime(ids[i]);

    if (cpuNanos >= 0) {
        // Ghi nhận theo thread trong một lần chẩn đoán có giới hạn.
    }
}
~~~

Đoạn này minh họa việc lặp qua thread ID; nó không khuyến nghị export mỗi thread thành metric thường trực. Thread ID thay đổi theo vòng đời thread và tạo nhiều series nếu giữ lịch sử không giới hạn.

## 14. Thread contention monitoring và thông tin lock

`ThreadMXBean` có thể hỗ trợ contention monitoring để đo thời gian thread chờ monitor hoặc synchronizer theo khả năng runtime. Trước khi bật, kiểm tra `isThreadContentionMonitoringSupported()` và trạng thái hiện tại.

Phép đo contention giúp tìm điểm nghẽn đồng bộ, nhưng bật theo dõi có thể làm tăng chi phí. Ngoài ra, `ThreadInfo` và stack trace có thể đắt hơn gauge đơn giản. Không lấy toàn bộ lock information ở tần suất cao chỉ để có dashboard chi tiết.

Khi điều tra contention:

1. Ghi nhận thread count, CPU và application latency.
2. Lấy một snapshot ThreadInfo có giới hạn khi đã có dấu hiệu.
3. Đối chiếu lock owner, waiting thread và stack trace.
4. Lặp lại snapshot có kiểm soát để phân biệt chờ thoáng qua với nghẽn kéo dài.
5. Tắt chế độ đo nếu không còn cần và runtime cho phép.

Thread dump là ảnh chụp tại một thời điểm. Một snapshot không chứng minh deadlock kéo dài; cần kết hợp nhiều nguồn dữ liệu và thời điểm.

## 15. Class loading metrics không đo đầy đủ footprint của class

`ClassLoadingMXBean` cung cấp số class đang được load, tổng số class đã load và số class đã unload. Đây là chỉ báo xu hướng, hữu ích khi nghi ngờ classloader leak hoặc dynamic class generation tăng bất thường.

Tuy nhiên, số lượng class không phải kích thước metadata chính xác. Cùng số class có thể có footprint khác nhau tùy class, constant pool, method metadata, classloader và runtime. Không suy ra Metaspace còn bao nhiêu chỉ từ số class.

Để điều tra tăng non-heap hoặc Metaspace, kết hợp memory pool metrics, classloader lifecycle, JFR và công cụ chẩn đoán phù hợp. Tránh gắn class name hoặc classloader identity có cardinality cao vào metric label.

Ví dụ đọc counter class loading:

~~~java
import java.lang.management.ClassLoadingMXBean;
import java.lang.management.ManagementFactory;

ClassLoadingMXBean classes =
        ManagementFactory.getClassLoadingMXBean();

long loadedNow = classes.getLoadedClassCount();
long totalLoaded = classes.getTotalLoadedClassCount();
long unloaded = classes.getUnloadedClassCount();

System.out.println("Loaded now: " + loadedNow);
System.out.println("Total loaded: " + totalLoaded);
System.out.println("Unloaded: " + unloaded);
~~~

`getLoadedClassCount()` là gauge; hai giá trị còn lại là counter tích lũy trong vòng đời JVM. Dùng delta cho counter và reset baseline khi process restart.

## 16. CPU metrics: phân biệt load của host và CPU của JVM

`OperatingSystemMXBean` chuẩn cung cấp một số thông tin hệ điều hành, nhưng khả năng và ý nghĩa metric phụ thuộc nền tảng. Ví dụ, system load average nếu có thường phản ánh tải của hệ điều hành, không phải phần trăm CPU riêng của process Java.

Một số JDK cung cấp extension như `com.sun.management.OperatingSystemMXBean` với process CPU time/load hoặc memory information. Đây không phải API portable của Java SE; method, đơn vị, giá trị không khả dụng và hành vi có thể thay đổi theo JDK/vendor.

Khi dùng extension:

- Kiểm tra interface và method có trên runtime mục tiêu.
- Ghi rõ nguồn metric và đơn vị.
- Xử lý giá trị không hỗ trợ hoặc sentinel.
- Không coi system load average là process CPU.
- Đối chiếu với process/container metrics từ hệ điều hành.

Không tự tính CPU phần trăm từ một snapshot duy nhất. Nếu có process CPU time dạng counter, tính delta theo thời gian và chuẩn hóa theo số CPU logic hoặc quota được cấp theo định nghĩa của nền tảng đo.

## 17. Container làm thay đổi cách hiểu giới hạn tài nguyên

Trong môi trường container, JVM có thể chạy dưới CPU quota và memory limit. Số CPU logic nhìn thấy, giới hạn heap, native memory và RSS có thể chịu ảnh hưởng bởi runtime version, container awareness và cấu hình.

Một metric host-level có thể cho thấy máy còn nhiều CPU trong khi container đã bị throttling. Heap usage thấp cũng không đảm bảo process không chạm memory limit vì native memory và page cache có thể góp phần vào giới hạn container.

Nên thu thập riêng:

- JVM heap/non-heap và GC.
- Process CPU time, RSS và thread count từ nguồn OS/container phù hợp.
- Container CPU quota, throttling và memory limit/current usage.
- Application latency, throughput và error rate.

JMX MXBean không thay thế cgroup/container telemetry. Đọc đúng phạm vi nguồn metric để tránh kết luận sai rằng JVM "còn dư tài nguyên".

## 18. Sampling tạo ra khoảng mù

Metric polling chỉ quan sát những thời điểm được lấy mẫu. Một sự kiện xảy ra rồi kết thúc giữa hai lần scrape có thể không xuất hiện trong gauge. Ví dụ, heap tăng vọt rồi được GC thu hồi trước lần poll tiếp theo; thread pool nghẽn trong vài trăm millisecond; một pause ngắn xảy ra giữa hai snapshot.

Chu kỳ lấy mẫu cần phù hợp câu hỏi:

- Metric xu hướng tài nguyên: có thể dùng chu kỳ thưa hơn.
- Alert cần phát hiện nhanh: cần chu kỳ ngắn hơn nhưng phải đánh giá overhead.
- Sự kiện ngắn và phân bố latency: dùng event/histogram hoặc tracing phù hợp, không chỉ polling gauge.
- Điều tra sự cố: tăng mức quan sát tạm thời rồi quay lại cấu hình bình thường.

Không tăng polling rate vô hạn để giảm khoảng mù. Hãy chọn nguồn event phù hợp nếu cần biết chính xác thời điểm và phân bố của một hiện tượng.

## 19. Trung bình che khuất đỉnh và phân bố

Một dashboard chỉ hiển thị average có thể che khuất tail latency, spike hoặc một nhóm thread bất thường. Ví dụ, CPU trung bình 20% trong một phút không loại trừ việc một core bị bão hòa hoặc một khoảng ngắn đạt 100%.

Với metric dạng phân bố, ưu tiên histogram/percentile được tạo từ instrumentation phù hợp. JMX gauge đơn lẻ không tự tạo histogram request latency. Với GC pause, dùng event/log hoặc JFR thay vì suy ra percentile từ collection time tích lũy.

Không tính percentile từ các average đã được aggregate. Giữ histogram buckets hoặc raw observations theo thiết kế telemetry, đồng thời kiểm soát dung lượng và cardinality.

## 20. JFR bổ sung event-level diagnostics trên JDK hiện đại

Java Flight Recorder (JFR) cung cấp khả năng ghi event để điều tra allocation, GC, thread scheduling, lock contention, I/O và nhiều hoạt động runtime khác tùy phiên bản JDK và cấu hình recording.

JFR phù hợp khi cần hiểu điều gì xảy ra giữa các lần polling MXBean. Nó có thể cung cấp timeline và event detail mà gauge/counter không có. Tuy nhiên, recording không miễn phí: số event, stack trace, threshold, duration và cấu hình recording ảnh hưởng overhead và kích thước file.

Cách sử dụng có kiểm soát:

- Bắt đầu từ cấu hình recording phù hợp mục tiêu, tránh bật mọi event ở mức chi tiết cao.
- Dùng thời lượng và dung lượng giới hạn.
- Chỉ bật stack trace cho event thực sự cần call-site attribution.
- Đo overhead trên workload đại diện.
- Bảo vệ file recording vì có thể chứa class name, đường dẫn, thông tin request hoặc dữ liệu nhạy cảm.
- Kiểm tra khả năng JFR và event có trên JDK/provider mục tiêu.

JFR có sẵn trong các JDK hiện đại được hỗ trợ, nhưng khả năng event và cách điều khiển phụ thuộc phiên bản. Đây là công cụ chẩn đoán theo event, không thay thế metric thường trực và không phải API Java 5.

## 21. JMX remote có rủi ro vận hành và bảo mật

Platform MBean server có thể được truy cập trong process; việc mở remote JMX tạo thêm bề mặt quản trị. Một client có quyền gọi MBean operation có thể đọc thông tin nhạy cảm hoặc kích hoạt hành động ảnh hưởng runtime.

Khi cần remote management:

- Chỉ mở trên management network hoặc endpoint riêng được kiểm soát.
- Bật authentication và TLS theo cấu hình JDK.
- Dùng tài khoản/quyền tối thiểu và phân tách read-only với quyền thao tác.
- Giới hạn nguồn kết nối bằng network policy/firewall.
- Không mở JMX unauthenticated trên interface công khai.
- Quản lý credential, certificate và rotation.
- Ghi audit cho thao tác quản trị và theo dõi truy cập bất thường.

Không đưa mật khẩu JMX vào command line hoặc log. Cấu hình remote JMX thay đổi theo JDK và môi trường triển khai; kiểm tra tài liệu runtime mục tiêu thay vì sao chép cấu hình cũ không còn phù hợp.

## 22. Cardinality và kích thước dữ liệu telemetry

Một metric có label như `jvm_id`, `pool`, `collector` thường có cardinality vừa phải nếu tập giá trị được kiểm soát. Nếu gắn user ID, request ID, session ID, URL đầy đủ hoặc exception message, số time series có thể tăng rất nhanh.

Cardinality cao gây:

- Tăng bộ nhớ và CPU ở agent, collector và backend.
- Tăng network traffic và chi phí lưu trữ.
- Tăng thời gian query và khó tìm tín hiệu quan trọng.
- Có nguy cơ đưa dữ liệu cá nhân hoặc bí mật vào telemetry.

Dùng label ổn định, giới hạn số giá trị và đưa ID chi tiết vào trace/log có kiểm soát thay vì metric label. Không tạo một time series mới cho mỗi request hoặc mỗi object.

## 23. Exporter cũng tiêu tốn tài nguyên của JVM

Một JMX exporter hoặc agent telemetry chạy trong JVM có thể đọc bean, chuyển ObjectName thành metric, tạo label, serialize và gửi dữ liệu. Chi phí phụ thuộc số rule, số bean, tần suất scrape, số label và cách exporter xử lý object.

Để giảm overhead:

- Chỉ thu thập bean/attribute phục vụ câu hỏi vận hành.
- Tránh rule wildcard quá rộng và query toàn bộ MBean server.
- Hạn chế stack trace, per-thread và per-pool detail ở scrape thường trực.
- Cache metadata ổn định nếu exporter hỗ trợ an toàn.
- Đặt timeout và backpressure cho export.
- Theo dõi chính agent/exporter như một phần workload.
- So sánh tải khi exporter bật và tắt trong môi trường thử nghiệm.

Không chạy nhiều agent cùng thu thập cùng một tập metric nếu không có lý do. Trùng lặp scrape làm tăng chi phí và có thể tạo hai nguồn dữ liệu khác nhau về tên, đơn vị hoặc cách aggregate.

## 24. Đo overhead của chính hệ thống giám sát

Muốn biết monitoring có gây ảnh hưởng không, cần đo trên workload đại diện và so sánh cùng điều kiện:

1. Chạy baseline không bật phần thu thập đang đánh giá.
2. Bật metric cơ bản, giữ nguyên tải và thời gian quan sát.
3. Bật thêm nhóm metric tốn kém theo từng bước.
4. So sánh CPU, allocation, GC, throughput và latency.
5. Tăng số thread/connection để kiểm tra chi phí tăng theo quy mô.
6. Kiểm tra cả chi phí exporter, network và backend nếu có.
7. Lặp lại đủ lần để tránh kết luận từ nhiễu ngẫu nhiên.

Không chỉ nhìn CPU trung bình. Monitoring có thể làm tăng allocation hoặc tail latency mà CPU average ít thay đổi. Cũng không kết luận overhead bằng zero khi chưa đo; mức tác động phụ thuộc JVM, collector, workload và cách thu thập.

## 25. Thiết kế chu kỳ thu thập theo mức độ rủi ro

Một cấu hình thực tế có thể chia metric thành ba nhóm:

| Nhóm | Ví dụ | Nguyên tắc |
| --- | --- | --- |
| Cơ bản | Heap/non-heap, GC counters, thread count, class count, uptime | Thu thập định kỳ, ít nhãn, ít object detail |
| Chẩn đoán nhẹ | Memory pool, thread CPU time nếu hỗ trợ, process CPU extension | Bật có chọn lọc, kiểm tra capability và overhead |
| Chẩn đoán sâu | Thread stack, contention detail, JFR event, heap dump | Kích hoạt theo sự cố, giới hạn thời gian và quyền |

Tần suất cụ thể phải được kiểm chứng với workload. Một dịch vụ latency-sensitive có thể cần chu kỳ và công cụ khác một batch job chạy hàng giờ. Metric chẩn đoán sâu không nên chạy liên tục nếu chi phí và dữ liệu thu được không tương xứng lợi ích.

## 26. Diễn giải metric theo xu hướng và tương quan

Một con số đơn lẻ hiếm khi đủ để kết luận. Ví dụ:

- Heap used tăng liên tục sau GC có thể gợi ý retention, nhưng cần so sánh cùng pha workload và heap dump/JFR trước khi kết luận leak.
- GC count tăng nhưng latency không đổi có thể là hoạt động bình thường của collector.
- Thread count tăng cùng queue depth và latency có thể gợi ý thread pool mở rộng hoặc thread leak.
- CPU thấp nhưng latency cao có thể do I/O, lock hoặc dependency bên ngoài.
- Non-heap tăng cùng class count tăng có thể liên quan dynamic class loading, nhưng không chứng minh classloader leak.

Dùng correlation theo thời gian giữa JVM, process, container và application metrics. Giữ process start time hoặc instance identity để phân biệt restart với counter reset. Ghi rõ đơn vị, loại metric, nguồn và phạm vi trong dashboard.

## 27. Những giới hạn cần ghi rõ trong dashboard

Mỗi metric nên có mô tả để người vận hành không hiểu quá mức:

| Metric | Giới hạn diễn giải |
| --- | --- |
| Heap used | Snapshot heap, không phải RSS hay tổng process memory |
| Non-heap used | Không bao phủ toàn bộ native memory |
| GC collection count | Có thể không hỗ trợ; không phải số pause latency |
| GC collection time | Counter tích lũy xấp xỉ, không phải histogram pause |
| Thread count | Không cho biết thread đang làm gì |
| Thread CPU time | Có thể không hỗ trợ; khác wall-clock time |
| System load average | Thường là tải host, không phải CPU riêng process |
| Memory pool usage | Tên/số pool phụ thuộc JVM và collector |
| Class count | Không phải kích thước Metaspace chính xác |
| JFR events | Phụ thuộc JDK, recording settings và overhead |

Metric không có đơn vị hoặc semantics rõ ràng dễ dẫn đến cảnh báo sai. Đặt tên theo đơn vị, ví dụ byte, millisecond, nanosecond, count hoặc ratio; ghi rõ gauge/counter và nguồn bean.

## 28. Những lỗi thường gặp

| Lỗi | Hệ quả | Cách xử lý |
| --- | --- | --- |
| Poll mọi MXBean ở tần suất rất cao | Tăng overhead và dữ liệu | Chọn metric theo mục tiêu, đo chi phí |
| Lấy full thread dump mỗi scrape | CPU, allocation và network tăng | Chỉ chẩn đoán khi có tín hiệu |
| Coi heap used là process memory | Đánh giá sai nguy cơ OOM container | Đo thêm RSS/native/container memory |
| Coi GC time là pause time | Kết luận sai về latency | Dùng GC event/log hoặc JFR |
| Chia counter cho uptime để suy ra rate hiện tại | Mất biến động gần nhất | Tính delta theo interval |
| Không xử lý counter reset | Tạo rate âm hoặc spike giả | Dùng process identity và reset baseline |
| Coi `-1` là số liệu hợp lệ | Metric sai | Đánh dấu unavailable |
| Coi system load là process CPU | Chẩn đoán sai phạm vi | Dùng process metric từ nguồn phù hợp |
| Hardcode tên memory pool | Hỏng khi đổi collector/JDK | Khám phá pool runtime và xử lý động |
| Bật thread CPU/contention mà không đo | Tăng chi phí | Kiểm tra capability, benchmark và chỉ bật khi cần |
| Gắn request ID vào metric label | Cardinality tăng mạnh | Dùng trace/log cho ID chi tiết |
| Mở remote JMX không bảo vệ | Rò thông tin và quyền quản trị | Authentication, TLS, network isolation |
| Bật mọi JFR event liên tục | Tăng file và overhead | Recording có mục tiêu, thời hạn, dung lượng |
| Coi monitoring là phép đo tuyệt đối | Bỏ qua sampling blind spot | Kết hợp event, trace, log và metric |

## 29. Bài tập thực hành

Một dịch vụ Java chạy trong container có heap usage thấp nhưng process thường xuyên bị memory limit kill. Dashboard chỉ lấy `MemoryMXBean.getHeapMemoryUsage()`, `GarbageCollectorMXBean.getCollectionTime()` và `ThreadMXBean.getThreadCount()` mỗi phút. Nhóm vận hành kết luận JVM không thiếu bộ nhớ và GC không có vấn đề.

**Câu hỏi:**

1. Vì sao heap usage thấp không chứng minh process còn đủ memory?
2. Những vùng nào ngoài heap có thể góp phần vào process memory?
3. Vì sao cần metric RSS và container memory limit/current usage?
4. GC collection time có phải tổng pause time không?
5. `getCollectionCount()` hoặc `getCollectionTime()` có thể trả giá trị nào khi không hỗ trợ?
6. Vì sao nên tính delta của counter theo từng interval?
7. Thread count có thể giải thích được contention không?
8. Khi nào nên lấy ThreadInfo hoặc stack trace?
9. Vì sao thread CPU time cần kiểm tra capability?
10. System load average khác process CPU như thế nào?
11. JFR có thể bổ sung thông tin nào mà MXBean polling không có?
12. Vì sao cần đo overhead của exporter?
13. Tần suất polling một phút có thể bỏ lỡ điều gì?
14. Cần bảo vệ remote JMX bằng những biện pháp nào?
15. Vì sao không gắn request ID vào metric label?

### Đáp án định hướng

1. Heap chỉ là một phần bộ nhớ; native memory, thread stack, direct buffer và code/runtime data vẫn tiêu thụ tài nguyên.
2. Thread stacks, direct buffers, native libraries, code cache và metadata runtime.
3. Container có thể giới hạn tổng memory của process; host và JVM heap metrics không mô tả đầy đủ giới hạn đó.
4. Không. Đây là thời gian tích lũy được báo cáo/ước lượng, không phải histogram pause.
5. Có thể trả `-1` khi thông tin không xác định hoặc không hỗ trợ.
6. Delta phản ánh thay đổi trong khoảng đo và giúp phát hiện tốc độ tăng.
7. Không. Thread count không cho biết thread đang chờ monitor hay lock nào.
8. Khi metric thường trực gợi ý nghẽn hoặc cần điều tra có chủ đích, với tần suất và độ sâu giới hạn.
9. Runtime có thể không hỗ trợ hoặc chưa bật, và bật đo có thể tốn overhead.
10. Load average thường phản ánh host; process CPU đo thời gian CPU của process.
11. Event timeline như GC, allocation, lock contention và thread scheduling tùy JDK/cấu hình.
12. Exporter cũng đọc bean, tạo label, serialize và gửi dữ liệu, nên có thể ảnh hưởng workload.
13. Spike heap, pause ngắn, contention thoáng qua hoặc sự kiện kết thúc giữa hai lần scrape.
14. Authentication, TLS, network isolation, quyền tối thiểu và audit.
15. Mỗi request tạo time series mới, làm cardinality và chi phí backend tăng nhanh.

## 30. Checklist thiết kế giám sát JVM

Trước khi triển khai dashboard và alert, xác nhận:

1. **Scope:** metric thuộc JVM, process, host, container hay application?
2. **Source:** MXBean chuẩn hay extension phụ thuộc vendor/JDK?
3. **Semantics:** gauge, counter, snapshot hay event?
4. **Unit:** byte, millisecond, nanosecond, count hay ratio?
5. **Unavailable:** đã xử lý `-1`, null và capability không hỗ trợ?
6. **Counter reset:** có process identity và baseline mới sau restart?
7. **Memory:** phân biệt heap, non-heap, native, RSS và container limit?
8. **GC:** không diễn giải collection time thành pause histogram?
9. **Threads:** phân biệt thread count với stack/lock inspection?
10. **Optional metrics:** thread CPU/contention có được kiểm tra hỗ trợ và overhead?
11. **Sampling:** chu kỳ có phù hợp mục tiêu phát hiện và tải?
12. **Deep diagnostics:** thread dump/JFR/heap dump có được kích hoạt có kiểm soát?
13. **Cardinality:** label có ổn định và giới hạn?
14. **Exporter:** có đo overhead và tránh scrape trùng lặp?
15. **Security:** JMX remote có authentication, TLS và network restriction?
16. **Correlation:** dashboard ghép JVM với process/container/application metrics?
17. **Validation:** có benchmark bật/tắt monitoring trên workload đại diện?
18. **Operations:** có quy trình tăng/giảm mức giám sát khi điều tra và cleanup?

Giám sát từng JVM là phép quan sát có giới hạn và có chi phí. JMX/MXBean cung cấp nền tảng portable cho heap, GC, thread, class loading và runtime, nhưng nhiều giá trị là snapshot hoặc counter tích lũy; một số phép đo sâu chỉ khả dụng tùy runtime và có thể tốn kém. Hãy phân biệt JVM với process/host/container, tính rate từ delta, dùng JFR hoặc công cụ event khi cần chẩn đoán sâu, bảo vệ JMX remote và đo overhead của chính hệ thống giám sát. Mục tiêu là dữ liệu đủ tin cậy để ra quyết định mà không làm monitoring trở thành nguồn tải mới.

