# Thu thập JVM metrics qua JMX và thư viện như Micrometer

JVM cung cấp nhiều số liệu quan trọng về heap, memory pool, garbage collection, thread, class loading, uptime và buffer thông qua các Management API. Các API này được expose dưới dạng MXBean/MBean trong platform MBeanServer, vì vậy công cụ quản trị có thể đọc qua JMX. Trong ứng dụng, thư viện như Micrometer có thể bind các số liệu đó thành meter có tên, tag và kiểu dữ liệu nhất quán, rồi xuất sang Prometheus hoặc backend metrics khác.

Thu thập đúng số liệu giúp trả lời các câu hỏi vận hành: heap tăng do live set hay allocation burst? GC có đang dừng ứng dụng lâu hơn không? Thread tăng vì workload hay vì leak? Container bị CPU throttling dù host còn rảnh? Connection pool đang hết slot hay chỉ có utilization cao? Muốn trả lời, cần kết hợp JVM metrics với metrics của application, operating system và container. JVM không tự biết queue nghiệp vụ, connection pool của thư viện hoặc số request đang chờ nếu ứng dụng không instrument các thành phần đó.

Bài học này giải thích cách đọc MXBean/JMX, bind JVM metrics bằng Micrometer, thiết kế registry và export, chọn metric semantics, tránh cardinality cao, bảo vệ JMX endpoint và xây dựng dashboard/alert có ích cho quản lý tài nguyên runtime.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Mô tả quan hệ giữa JMX, MBeanServer, platform MXBean và metrics backend.
- Đọc heap, non-heap, memory pool, GC, thread, class loading và direct buffer.
- Phân biệt cumulative counter, gauge, timer và histogram.
- Bind JVM metrics vào Micrometer Registry.
- Xuất metrics tới Prometheus hoặc hệ thống giám sát khác.
- Kết hợp JVM metrics với OS, cgroup/container và application metrics.
- Hiểu giới hạn của GC count/time và các số liệu thread.
- Thiết kế tên metric, tag và label có cardinality kiểm soát.
- Bảo vệ remote JMX và endpoint metrics.
- Xây dashboard và alert dựa trên saturation, latency và xu hướng.
- Tránh scrape quá dày hoặc instrumentation gây overhead.
- Kiểm thử việc thu thập và export metrics trong môi trường thực tế.

## 1. Bức tranh tổng thể: từ JVM tới dashboard

Có ba lớp chính:

1. **Nguồn số liệu:** JVM MXBean, operating system, container, connection pool, executor và code nghiệp vụ.
2. **Lớp thu thập/chuẩn hóa:** JMX client, Micrometer binder, custom meter hoặc JMX Exporter.
3. **Lớp lưu trữ và quan sát:** Prometheus, OpenTelemetry Collector, vendor monitoring backend, dashboard và alerting.

~~~mermaid
flowchart LR
    A[JVM MXBeans] --> B[Micrometer binders]
    C[Application pools and queues] --> D[Custom meters]
    E[OS and container] --> F[System metrics]
    B --> G[MeterRegistry]
    D --> G
    F --> G
    G --> H[Prometheus or metrics backend]
    H --> I[Dashboards and alerts]
    A --> J[JMX clients]
    J --> K[JConsole / JMC / diagnostics]
~~~

JMX và Micrometer có thể cùng tồn tại:

- JMX cung cấp giao diện quản trị object-oriented: MBean, attribute và operation.
- Micrometer cung cấp mô hình metrics thống nhất: counter, gauge, timer, distribution summary và tag.
- JMX Exporter đọc MBean và chuyển chúng thành metrics theo format Prometheus.
- Micrometer có thể đọc trực tiếp JVM MXBean qua binder mà không cần remote JMX scrape.

Không nên nhầm JMX remote với metrics scrape. Một endpoint JMX có thể cho phép đọc và gọi operation quản trị; endpoint Prometheus thường chỉ xuất số liệu đã được chọn. Phạm vi quyền và rủi ro của chúng khác nhau.

## 2. JMX và MBean là gì?

JMX (Java Management Extensions) là API quản trị và giám sát cho Java application. Một MBean expose một tập attribute, operation và metadata. Client JMX có thể kết nối tới MBeanServer để đọc attribute hoặc gọi operation nếu được cấp quyền.

JVM tạo một **platform MBeanServer** chứa các MXBean tiêu chuẩn. MXBean là kiểu MBean được thiết kế để expose kiểu dữ liệu quản trị dễ tương tác qua JMX.

Một số platform MXBean quan trọng:

| MXBean | Thông tin chính |
|---|---|
| MemoryMXBean | Heap và non-heap memory |
| MemoryPoolMXBean | Usage theo memory pool/generation |
| GarbageCollectorMXBean | Collection count và collection time |
| ThreadMXBean | Thread count, peak, daemon, deadlock support |
| ClassLoadingMXBean | Số class đang load, đã load và unload |
| RuntimeMXBean | Uptime, start time, runtime metadata |
| OperatingSystemMXBean | Processor count và một số OS metrics |
| BufferPoolMXBean | Direct/mapped buffer count, capacity và memory used |
| CompilationMXBean | Tổng compilation time nếu JVM hỗ trợ |

Tên và attribute cụ thể có thể khác theo JVM implementation và version. Một số extension như process CPU load hoặc file descriptor count không nằm trong interface chuẩn Java SE.

### Platform MBeanServer

Trong Java có thể lấy platform MBeanServer bằng:

~~~java
import java.lang.management.ManagementFactory;
import javax.management.MBeanServer;

MBeanServer server = ManagementFactory.getPlatformMBeanServer();
~~~

Ứng dụng thường không cần tự tạo MBeanServer khác chỉ để đọc số liệu JVM. Dùng platform server giúp client và thư viện quản trị tìm các MXBean tiêu chuẩn ở vị trí thống nhất.

### MXBean và MBean không phải metric time series

MXBean trả trạng thái tại thời điểm đọc hoặc các bộ đếm tích lũy kể từ khi JVM khởi động. Metrics backend cần chuỗi thời gian để so sánh theo thời điểm. Collector sẽ đọc, chuẩn hóa và lưu sample; counter cần được backend tính rate/delta khi phân tích.

## 3. Đọc heap và non-heap qua MemoryMXBean

MemoryMXBean trả MemoryUsage cho heap và non-heap:

~~~java
import java.lang.management.ManagementFactory;
import java.lang.management.MemoryMXBean;
import java.lang.management.MemoryUsage;

MemoryMXBean memoryBean = ManagementFactory.getMemoryMXBean();

MemoryUsage heap = memoryBean.getHeapMemoryUsage();
long heapUsed = heap.getUsed();
long heapCommitted = heap.getCommitted();
long heapMax = heap.getMax();

MemoryUsage nonHeap = memoryBean.getNonHeapMemoryUsage();
long nonHeapUsed = nonHeap.getUsed();
long nonHeapCommitted = nonHeap.getCommitted();
long nonHeapMax = nonHeap.getMax();
~~~

Ý nghĩa:

- **used:** số byte đang được sử dụng theo accounting của JVM tại thời điểm lấy mẫu.
- **committed:** lượng memory JVM đã được đảm bảo có thể sử dụng theo trạng thái hiện tại.
- **max:** giới hạn tối đa nếu JVM biết giá trị đó.
- **init:** giá trị khởi tạo được yêu cầu hoặc ước lượng.

max có thể là -1 nếu không xác định. Không tính tỷ lệ used/max khi max không dương; tránh chia cho 0 hoặc hiển thị một tỷ lệ giả.

### Heap used không bằng live set

Heap used có thể tăng trong lúc allocation rồi giảm sau GC. Live set thường được ước lượng bằng usage sau một chu kỳ GC phù hợp, không phải giá trị heap used ở một thời điểm bất kỳ.

Không ép full GC chỉ để lấy live set trong mỗi lần scrape. Full GC có thể gây pause và làm thay đổi hành vi đang quan sát. Dùng GC logs, JFR hoặc quan sát sau các chu kỳ GC tự nhiên để hiểu xu hướng.

### Heap committed không phải RSS

Committed heap là memory JVM đã commit cho heap. Process RSS còn bao gồm native memory, metaspace, thread stacks, direct buffers, code cache, JNI allocation, mapped pages và các vùng khác. Container memory limit cũng không chỉ bao gồm heap.

## 4. MemoryPoolMXBean: xem theo từng pool

MemoryPoolMXBean cung cấp usage của từng memory pool, ví dụ Eden, Survivor, Old Gen, Metaspace hoặc pool tương ứng với collector/JVM.

~~~java
import java.lang.management.ManagementFactory;
import java.lang.management.MemoryPoolMXBean;
import java.lang.management.MemoryUsage;

for (MemoryPoolMXBean pool : ManagementFactory.getMemoryPoolMXBeans()) {
    MemoryUsage usage = pool.getUsage();

    if (usage != null) {
        System.out.printf(
            "%s used=%d committed=%d max=%d%n",
            pool.getName(),
            usage.getUsed(),
            usage.getCommitted(),
            usage.getMax()
        );
    }
}
~~~

Tên pool không nên hard-code như một taxonomy cố định. G1, ZGC, Shenandoah và các JVM khác có thể expose tên hoặc cấu trúc pool khác nhau.

### Usage và collection usage

Một số pool hỗ trợ getCollectionUsage() để xem usage gần nhất sau GC collection. Kết quả có thể null nếu pool không hỗ trợ hoặc chưa có dữ liệu. Đây là số liệu chẩn đoán hữu ích, nhưng không nên coi mọi collector đều có cùng semantics.

### Pool threshold

MemoryPoolMXBean có thể hỗ trợ usage threshold hoặc collection usage threshold tùy pool. Threshold notification hữu ích cho cảnh báo, nhưng vẫn cần polling/metrics và xử lý notification an toàn. Không tạo quá nhiều notification hoặc thực hiện công việc nặng ngay trong callback.

## 5. GarbageCollectorMXBean: count và time

GarbageCollectorMXBean expose:

- Collection count.
- Collection time tích lũy theo millisecond.
- Tên collector.
- Memory pool được quản lý bởi collector nếu có.

~~~java
import java.lang.management.GarbageCollectorMXBean;
import java.lang.management.ManagementFactory;

for (GarbageCollectorMXBean gc :
        ManagementFactory.getGarbageCollectorMXBeans()) {
    System.out.printf(
        "%s count=%d timeMs=%d%n",
        gc.getName(),
        gc.getCollectionCount(),
        gc.getCollectionTime()
    );
}
~~~

Count/time thường là cumulative counter kể từ khi JVM start. Giá trị -1 có thể biểu thị unsupported. Khi phân tích, lấy delta/rate giữa các sample thay vì xem tổng tuyệt đối như một tốc độ.

\[
GC\ time\ rate =
\frac{\Delta cumulativeCollectionTime}{\Delta wallClockTime}
\]

Tỷ lệ này là phần thời gian tích lũy do GC báo cáo trong cửa sổ đo; cách tính và phạm vi pause phụ thuộc collector. Không đồng nhất nó với phần trăm CPU GC hoặc tổng application pause.

### GC count/time không cho biết pause distribution

Tổng collection time không đủ để biết p99 pause, concurrent phase, allocation stall hoặc safepoint pause. Kết hợp:

- GC logs với timestamp và pause duration.
- Java Flight Recorder events.
- Micrometer GC pause metrics nếu binder/version hỗ trợ.
- Safepoint logging khi điều tra stop-the-world behavior.

Đừng kết luận GC ổn chỉ vì số collection thấp. Một collection dài có thể quan trọng hơn hàng trăm collection ngắn.

## 6. ThreadMXBean: thread count và deadlock

ThreadMXBean cung cấp:

- Current thread count.
- Peak thread count.
- Total started thread count.
- Daemon thread count.
- CPU time/contention monitoring nếu JVM hỗ trợ và đã bật.
- Khả năng tìm deadlocked thread.

~~~java
import java.lang.management.ManagementFactory;
import java.lang.management.ThreadMXBean;

ThreadMXBean threads = ManagementFactory.getThreadMXBean();

int live = threads.getThreadCount();
int peak = threads.getPeakThreadCount();
int daemon = threads.getDaemonThreadCount();
long totalStarted = threads.getTotalStartedThreadCount();
long[] deadlocked = threads.findDeadlockedThreads();
~~~

findDeadlockedThreads() có thể cần kiểm tra monitor/synchronizer trên nhiều thread. Dùng như diagnostic operation có kiểm soát, không nhất thiết chạy ở mỗi scrape interval ngắn.

### Thread count không phải concurrency hữu ích

Thread count cao có thể gồm daemon thread, scheduler, framework và worker. Nó không nói bao nhiêu request đang active hoặc đang bị block ở đâu.

Kết hợp:

- Thread count và peak.
- Executor active count.
- Executor queue depth/rejection.
- Thread state distribution.
- Blocked time/lock contention.
- Thread dump khi có triệu chứng.

Không tạo metric label theo thread name hoặc thread ID cho từng thread; cardinality sẽ tăng theo số thread và vòng đời thread.

### CPU time và contention monitoring

ThreadMXBean có thể hỗ trợ CPU time và contention monitoring nhưng việc bật một số tính năng có overhead. Chỉ bật khi JVM hỗ trợ và đã đo chi phí. JFR/thread dump thường phù hợp hơn cho điều tra sâu theo thời điểm.

## 7. ClassLoadingMXBean và RuntimeMXBean

ClassLoadingMXBean cung cấp:

- Current loaded class count.
- Total loaded class count từ khi JVM start.
- Total unloaded class count.

Tăng class count liên tục có thể phản ánh dynamic class generation, proxy, script engine hoặc classloader leak. Tuy nhiên, loaded class count tự nó không chứng minh leak; cần xem unloading, classloader lifecycle và heap dominator.

RuntimeMXBean cung cấp:

- Uptime.
- Start time.
- VM name/version/vendor.
- Input arguments và một số runtime properties.

Không expose input arguments hoặc system properties tùy tiện qua endpoint public. Các giá trị này có thể chứa path, secret, token hoặc thông tin môi trường. Chỉ xuất metadata đã chọn và đã kiểm soát.

## 8. BufferPoolMXBean: direct và mapped buffer

NIO BufferPoolMXBean cho biết count, total capacity và memory used của buffer pool, thường gồm direct và mapped buffer.

~~~java
import java.lang.management.BufferPoolMXBean;
import java.lang.management.ManagementFactory;

for (BufferPoolMXBean pool :
        ManagementFactory.getPlatformMXBeans(BufferPoolMXBean.class)) {
    System.out.printf(
        "%s count=%d capacity=%d used=%d%n",
        pool.getName(),
        pool.getCount(),
        pool.getTotalCapacity(),
        pool.getMemoryUsed()
    );
}
~~~

Direct buffer có thể nằm ngoài Java heap nhưng vẫn tiêu thụ native/container memory. Nếu chỉ theo dõi heap, process có thể bị kill vì container memory vượt limit dù heap còn tương đối thấp.

Các số liệu buffer pool chỉ phản ánh những buffer được quản lý qua cơ chế JVM expose. JNI/native allocation hoặc thư viện native riêng có thể cần NMT, JFR, allocator metrics hoặc công cụ hệ điều hành.

## 9. OperatingSystemMXBean và process CPU

OperatingSystemMXBean chuẩn có thể cung cấp số processor khả dụng và system load average nếu nền tảng hỗ trợ. Một số JVM expose extension như com.sun.management.OperatingSystemMXBean với process CPU load, system CPU load, process CPU time và memory information.

Các extension này không hoàn toàn portable. API và metric semantics có thể khác giữa Java version, vendor và OS. Dùng Micrometer system binders hoặc container metrics phù hợp thay vì giả định mọi method tồn tại ở mọi JVM.

### CPU của host và CPU của container

Trong container, host có thể còn CPU nhưng process bị quota/throttling. Theo dõi:

- Process CPU usage.
- System CPU usage.
- Container CPU quota/usage.
- Throttled periods/time.
- CPU limit và số CPU effective.
- Run queue/runnable backlog nếu có.

Không lấy availableProcessors() làm bằng chứng duy nhất về CPU quota. JDK hiện đại có container awareness tốt hơn, nhưng cấu hình và version vẫn cần kiểm chứng.

## 10. File descriptor và các resource ngoài JVM

JMX platform MXBean không có một interface chuẩn cross-platform cho mọi file descriptor. Một số JVM expose Unix-specific extension hoặc attribute riêng. Micrometer có binder hệ thống trên những platform được hỗ trợ; container/runtime metrics cũng có thể cung cấp FD usage.

Ngoài FD, cần metric từ application:

- Open file/stream count nếu app quản lý.
- HTTP client connection pool active/idle/pending.
- JDBC pool active/idle/pending/acquire latency.
- Executor active/queued/rejected.
- Queue depth, oldest age và queued bytes.
- Socket connection count và error rate.
- Request in-flight và request duration.

JVM MXBean không thể tự biết mọi pool do thư viện bên thứ ba quản lý. Dùng binder của thư viện, Spring Boot metrics integration hoặc instrument API của pool.

## 11. Micrometer: mô hình metrics thống nhất

Micrometer cung cấp facade cho các backend metrics. Ứng dụng tạo meter và ghi số liệu qua MeterRegistry; registry cụ thể quyết định cách publish hoặc scrape.

Các kiểu meter chính:

| Meter | Dùng cho | Ví dụ |
|---|---|---|
| Counter | Sự kiện tăng đơn điệu | Rejected task, request error |
| Gauge | Giá trị hiện tại | Heap used, active connections, queue size |
| Timer | Thời gian và số lần thực thi | Pool acquire latency, request duration |
| DistributionSummary | Phân bố giá trị không phải thời gian | Payload size, response bytes |
| LongTaskTimer | Công việc đang chạy lâu | Export/report operation |
| FunctionCounter/FunctionTimer | Đọc counter/time từ object có sẵn | Pool hoặc component có cumulative stats |

Counter không nên giảm. Gauge có thể tăng/giảm. Timer ghi count và total time, và có thể xuất histogram/percentile tùy cấu hình backend.

### MeterRegistry

Một ứng dụng thường có một registry hoặc composite registry được quản lý bởi framework. Ví dụ:

- PrometheusMeterRegistry.
- SimpleMeterRegistry cho test/local.
- CompositeMeterRegistry khi publish nhiều backend.

Không tạo một registry mới cho mỗi request hoặc mỗi operation. Registry giữ meter identity và state; tạo lặp lại gây overhead và có thể tạo nhiều series.

## 12. Bind JVM metrics bằng Micrometer

Micrometer có các binder đọc platform MXBean và đăng ký meter tương ứng.

Ví dụ dùng Micrometer Core trực tiếp:

~~~java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.binder.jvm.ClassLoaderMetrics;
import io.micrometer.core.instrument.binder.jvm.JvmGcMetrics;
import io.micrometer.core.instrument.binder.jvm.JvmMemoryMetrics;
import io.micrometer.core.instrument.binder.jvm.JvmThreadMetrics;
import io.micrometer.core.instrument.binder.jvm.UptimeMetrics;
import io.micrometer.core.instrument.binder.system.ProcessorMetrics;

JvmGcMetrics bindJvmMetrics(MeterRegistry registry) {
    new ClassLoaderMetrics().bindTo(registry);
    new JvmMemoryMetrics().bindTo(registry);
    new JvmThreadMetrics().bindTo(registry);
    new UptimeMetrics().bindTo(registry);
    new ProcessorMetrics().bindTo(registry);

    JvmGcMetrics gcMetrics = new JvmGcMetrics();
    gcMetrics.bindTo(registry);
    return gcMetrics;
}
~~~

Ví dụ minh họa cho Micrometer version có các binder này. Kiểm tra artifact/version đang dùng vì binder, metric name và tag có thể thay đổi giữa các major version. Một số binder như GC có thể đăng ký listener; nếu tạo thủ công, giữ object trả về trong lifecycle owner và đóng nó khi ứng dụng shutdown theo contract của version đó. Nếu framework quản lý binder, để framework sở hữu lifecycle.

### Spring Boot Actuator

Trong Spring Boot, khi có Actuator và một Micrometer registry phù hợp trên classpath, nhiều JVM/system binders được auto-configure. Tránh bind lại cùng binder thủ công nếu framework đã đăng ký, vì có thể tạo meter trùng hoặc listener thừa.

Một cấu hình ví dụ để expose endpoints:

~~~yaml
management:
  endpoints:
    web:
      exposure:
        include: health,info,metrics,prometheus
~~~

Đây chỉ là cấu hình exposure minh họa. Cần thêm security policy, network restriction và cấu hình registry phù hợp. Không expose toàn bộ Actuator endpoints ra internet chỉ để lấy metrics.

### Prometheus registry

Khi dùng Prometheus registry, ứng dụng expose scrape endpoint như /actuator/prometheus theo cấu hình framework. Prometheus pull metrics theo scrape interval và lưu time series.

Metric name hiển thị trong Prometheus có thể có suffix _total, _seconds, _bytes hoặc dạng histogram bucket tùy meter và registry. Kiểm tra output thực tế thay vì giả định tên giống hoàn toàn giữa backend.

## 13. Micrometer metric thường gặp cho JVM

Tên metric có thể thay đổi theo version và registry, nhưng các nhóm thường gặp gồm:

| Nhóm | Metric thường gặp | Ý nghĩa |
|---|---|---|
| Memory | jvm.memory.used | Memory đang dùng theo area/pool |
| Memory | jvm.memory.committed | Memory đã commit |
| Memory | jvm.memory.max | Maximum nếu có |
| GC | jvm.gc.pause | Pause event/duration theo binder |
| GC | jvm.gc.live.data.size | Ước lượng live data ở collector hỗ trợ |
| GC | jvm.gc.max.data.size | Max data size nếu binder hỗ trợ |
| Threads | jvm.threads.live | Live thread count |
| Threads | jvm.threads.peak | Peak thread count |
| Threads | jvm.threads.daemon | Daemon thread count |
| Class loading | jvm.classes.loaded | Current loaded class count |
| Class loading | jvm.classes.unloaded | Unloaded class count/rate tùy meter |
| Uptime | process.uptime | Process uptime |
| CPU | process.cpu.usage | Process CPU usage nếu binder/OS hỗ trợ |
| CPU | system.cpu.usage | System CPU usage nếu hỗ trợ |

Đây là danh sách định hướng, không phải contract bất biến. Luôn kiểm tra tên, unit, tag và semantics của phiên bản Micrometer đang triển khai.

## 14. Tạo custom Gauge cho queue và pool

JVM binders không tự expose mọi resource application. Ví dụ queue depth và pool pending cần instrument từ object thật.

~~~java
import io.micrometer.core.instrument.Gauge;
import io.micrometer.core.instrument.MeterRegistry;

Gauge.builder(
        "worker.queue.size",
        executor,
        e -> e.getQueue().size()
    )
    .description("Tasks waiting in the worker executor")
    .register(registry);
~~~

Gauge nên tham chiếu object có lifecycle dài hơn meter. Micrometer gauge thường giữ reference yếu tới object được đo; nếu object bị garbage collect, gauge có thể ngừng cung cấp giá trị hữu ích. Giữ reference tới executor/pool trong component owner.

Không tạo gauge mới mỗi lần queue size thay đổi. Đăng ký meter một lần, sau đó gauge đọc giá trị hiện tại.

### Pool metrics

Nếu dùng HikariCP, có thể dùng binder/tích hợp tương ứng hoặc expose các giá trị:

- Active connections.
- Idle connections.
- Total connections.
- Pending threads.
- Connection timeout count.
- Acquire duration.

Không dùng một meter chung cho nhiều pool nếu cần phân biệt. Dùng tag pool name ổn định, không dùng tên connection/request động.

### Executor metrics

Theo dõi:

- Active worker count.
- Pool size.
- Queue size/capacity.
- Completed task count.
- Rejected task count.
- Task execution duration.
- Queue wait duration.

ThreadPoolExecutor expose một số count cơ bản; rejected count thường cần instrument trong RejectedExecutionHandler hoặc lớp submitter.

## 15. Counter, Gauge và Timer đúng semantics

### Counter

Dùng cho số sự kiện tích lũy:

~~~java
Counter rejected = Counter.builder("worker.tasks.rejected")
    .description("Tasks rejected by the worker executor")
    .register(registry);

rejected.increment();
~~~

Không dùng Gauge để đếm tổng sự kiện nếu giá trị chỉ tăng. Backend cần rate/increase để xem số event trong cửa sổ.

### Gauge

Dùng cho trạng thái hiện tại:

~~~java
Gauge.builder(
        "database.pool.active",
        dataSource,
        source -> readActiveConnections(source)
    )
    .register(registry);
~~~

Hàm đọc gauge nên rẻ, không block và không mở thêm connection để đo chính connection pool.

### Timer

Dùng cho duration:

~~~java
Timer acquireTimer = Timer.builder("database.pool.acquire")
    .publishPercentileHistogram()
    .register(registry);

Connection connection = acquireTimer.recordCallable(dataSource::getConnection);
~~~

Ví dụ gọi recordCallable cần nằm trong method khai báo hoặc xử lý exception phù hợp; DataSource.getConnection() có thể ném SQLException. Timer ghi thời gian acquire và vẫn cho exception truyền ra caller.

Đo cả count và duration. Percentile histogram có chi phí và tạo series; chỉ bật cho metric quan trọng và chọn bucket phù hợp.

### Không đo thời gian bằng wall-clock

Timer của Micrometer dùng clock abstraction/monotonic timing phù hợp cho duration. Với custom code, dùng Timer hoặc System.nanoTime() thay vì trừ currentTimeMillis().

## 16. Naming và unit

Tên metric nên:

- Mô tả resource hoặc operation.
- Có unit rõ ràng trong convention của backend.
- Không chứa giá trị động.
- Có cùng semantics giữa các instance.
- Dùng một naming convention nhất quán.

Ví dụ tốt:

- runtime.heap.used hoặc binder metric chuẩn.
- database.pool.acquire với unit seconds trong timer.
- worker.queue.size.
- worker.tasks.rejected.
- http.client.requests với tags method/status/outcome theo tập hữu hạn.

Tránh tên như heap_used_for_user_123 hoặc request_to_customer_x. Giá trị phân biệt nên là tag chỉ khi cardinality được giới hạn và có ích.

Không tự đổi tên metric binder chuẩn chỉ vì muốn tên đẹp hơn; dashboard và alert cần nhất quán với version/backend.

## 17. Tag và cardinality

Mỗi tổ hợp tên metric + tag values có thể tạo một time series. Tag cardinality cao có thể làm metrics backend tốn RAM, CPU, storage và query time.

Tag thường an toàn nếu tập giá trị hữu hạn:

- service.
- environment.
- region.
- endpoint template.
- HTTP method.
- status class.
- pool name đã cấu hình.
- resource area.
- GC action/cause nếu số lượng hữu hạn.

Tránh:

- User ID.
- Request ID.
- Session ID.
- Raw URL có path parameter.
- SQL query đầy đủ.
- Exception message.
- Thread ID hoặc thread name động.
- Cache key.
- Tenant ID không giới hạn.

Với tenant metrics, dùng top-N, aggregation hoặc một tập tenant được chọn có giới hạn. Chi tiết theo request nên nằm trong log/trace có sampling, không biến thành label của mọi time series.

## 18. JMX trực tiếp và JMX Exporter

Có hai cách phổ biến để đọc MBean:

### JMX client

JConsole, Java Mission Control hoặc một JMX client có thể kết nối tới MBeanServer để đọc attributes và gọi operation. Cách này hữu ích cho điều tra, nhưng không phải lúc nào cũng phù hợp để scrape metrics ở tần suất cao.

### Prometheus JMX Exporter

JMX Exporter có thể chạy như Java agent hoặc standalone exporter, đọc MBean và chuyển chúng thành Prometheus exposition format. Cấu hình mapping quyết định MBean attribute nào được export, tên metric và label.

Ví dụ cấu hình khái niệm:

~~~yaml
rules:
  - pattern: 'java.lang<type=Memory><HeapMemoryUsage>(used|committed|max)'
    name: jvm_memory_heap_$1_bytes
    type: GAUGE
~~~

Đây là ví dụ minh họa mapping; cú pháp rule chính xác phụ thuộc version JMX Exporter. Kiểm tra sample output thực tế, đặc biệt với ObjectName có dấu phẩy, thuộc tính composite và tên pool có ký tự đặc biệt.

### Micrometer hay JMX Exporter?

| Tiêu chí | Micrometer binders | JMX Exporter |
|---|---|---|
| Nguồn JVM | Đọc MXBean trực tiếp trong app | Đọc MBean |
| Application metrics | Tích hợp trực tiếp với code | Cần expose thành MBean hoặc nguồn khác |
| Naming/tags | Qua Meter API và binder | Qua mapping rules |
| Cấu hình | Trong ứng dụng/framework | Exporter config |
| Remote JMX | Không bắt buộc cho binder local | Có thể cần tùy mode triển khai |
| Use case | Metrics ứng dụng + JVM thống nhất | Legacy MBean hoặc MBean-specific scrape |

Không nhất thiết chọn duy nhất một cách. Micrometer phù hợp cho instrumentation mới; JMX Exporter hữu ích khi cần thu thập MBean từ ứng dụng cũ hoặc thư viện đã expose JMX.

## 19. Bảo vệ JMX remote

JMX remote có thể expose nhiều thông tin runtime và operation quản trị. Không bind cổng JMX ra internet hoặc network không tin cậy.

Nguyên tắc:

- Chỉ bật remote JMX khi có nhu cầu vận hành rõ ràng.
- Giới hạn network bằng private network, firewall hoặc tunnel.
- Bật authentication và TLS theo môi trường.
- Dùng tài khoản quyền tối thiểu, tách read-only nếu có thể.
- Quản lý credential như secret, không ghi vào command line/log dễ lộ.
- Không dùng cấu hình không authentication trong production.
- Theo dõi access và thay credential định kỳ.
- Kiểm tra RMI registry và connector port; không chỉ mở một cổng rồi cho rằng đã an toàn.
- Tắt remote JMX khi không cần.

Local platform MBeanServer vẫn có thể được Micrometer đọc trong process mà không cần mở remote JMX port.

### Không expose management operation cho người dùng cuối

MBean có thể chứa operation thay đổi runtime. Metrics endpoint nên có quyền read-only và network restriction. Không cho người dùng cuối gọi JMX operation như set threshold, trigger GC hoặc thay đổi configuration.

## 20. Spring Boot Actuator và endpoint metrics

Spring Boot Actuator cung cấp endpoint health, metrics và Prometheus khi dependency tương ứng được cấu hình. Endpoint metrics cho phép tra cứu meter; endpoint Prometheus xuất exposition format để scraper đọc.

Một cấu hình minh họa:

~~~yaml
management:
  endpoints:
    web:
      exposure:
        include: health,info,metrics,prometheus
  endpoint:
    health:
      show-details: when_authorized
~~~

Cấu hình thực tế cần tùy Spring Boot version. Endpoint exposure không đồng nghĩa endpoint được bảo vệ; cần Spring Security hoặc network policy để chỉ monitoring system và operator được phép truy cập.

Không expose env, configprops, heapdump, threaddump hoặc shutdown endpoints ra public. Chúng có thể chứa dữ liệu nhạy cảm hoặc tạo tác động lớn lên process.

## 21. Container và host metrics cần đi cùng JVM metrics

JVM metrics không phản ánh toàn bộ resource của container.

Theo dõi thêm:

- Container memory current/limit và OOM events.
- CPU usage, quota và throttling.
- Container PID/thread count.
- File descriptor limit và usage.
- Network bytes, packets, errors và connection state.
- Disk I/O và ephemeral storage.
- Process RSS và native memory.
- Restart count và termination reason.

Ví dụ heap còn 500 MiB nhưng process RSS gần container memory limit vì direct buffer/native memory. Chỉ nhìn jvm.memory.used sẽ bỏ sót rủi ro bị OOMKilled.

### Cgroup version và runtime

Metric path và tên file cgroup khác nhau giữa cgroup v1/v2 và container runtime. Dùng agent/exporter hoặc platform integration đã hiểu môi trường thay vì hard-code path trong application.

## 22. Sampling interval và overhead

Scrape quá dày làm tăng overhead ở collector, network, storage và query backend. Scrape quá thưa có thể bỏ lỡ spike ngắn.

Chọn interval theo:

- Tốc độ thay đổi của resource.
- SLO và thời gian phát hiện mong muốn.
- Số lượng instance và metric series.
- Cost của binder hoặc JMX query.
- Retention và query pattern.

Ví dụ:

- JVM heap/thread/pool thường có thể scrape mỗi 15–30 giây cho dashboard vận hành.
- Critical saturation signal có thể cần sampling nhanh hơn hoặc event-driven notification.
- JFR/heap dump/thread dump là diagnostic artifact, không phải metric scrape định kỳ.

Các khoảng thời gian chỉ là ví dụ. Kiểm thử overhead trong môi trường production-like và tránh mọi collector cùng scrape đúng một thời điểm nếu tạo burst.

### JMX query cũng có cost

Một số attribute đọc nhanh, một số operation có thể lock hoặc scan nhiều thread. Không gọi dumpAllThreads, findDeadlockedThreads hoặc heap diagnostic trong mỗi scrape thông thường. Tách metrics polling nhẹ khỏi diagnostic action có kiểm soát.

## 23. Histogram và percentile

Latency p50/p95/p99 hữu ích hơn average khi có tail latency. Micrometer có thể publish histogram buckets tùy registry và cấu hình.

Histogram giúp backend tính percentile tổng hợp qua nhiều instance, trong khi client-side percentile thường không thể aggregate chính xác giữa các process.

Chọn bucket quanh SLO và vùng latency thường gặp. Histogram cho mỗi tag combination tạo thêm series, nên chỉ bật cho operation quan trọng.

Không cộng percentile của các instance để ra percentile cluster. Dùng histogram bucket aggregation hoặc backend query phù hợp.

## 24. Dashboard JVM và resource

Một dashboard thực dụng có thể chia nhóm:

### Memory

- Heap used/committed/max.
- Heap pool usage.
- Live set sau GC nếu có.
- Non-heap/metaspace.
- Direct/mapped buffer used.
- Process RSS/container memory.

### GC

- Pause duration p50/p95/p99.
- Collection count/rate.
- Collection time rate.
- Allocation rate.
- Old-gen occupancy.
- GC CPU nếu có.

### Threads and execution

- Live/peak/daemon threads.
- Executor active/queue/rejected.
- Blocked/runnable/waiting distribution.
- Request in-flight.
- Task queue wait và execution duration.

### Pools and network

- DB/HTTP pool active/idle/pending.
- Acquire latency p95/p99.
- Connection timeout.
- Socket/FD usage.
- Request error và timeout theo dependency.

### Runtime health

- Process uptime/restarts.
- CPU process/system/container.
- CPU throttling.
- Request throughput và latency.
- Queue depth/oldest age.
- Mode/degradation state.

Đặt cùng trục thời gian để thấy mối quan hệ. Ví dụ heap tăng, GC pause tăng, request p99 tăng và executor queue tăng có thể là một chuỗi nguyên nhân liên quan.

## 25. Alert dựa trên xu hướng và tác động

Không alert chỉ vì heap used vượt 80% trong một sample. Kết hợp:

- Ngưỡng và thời gian duy trì.
- Tốc độ tăng live set.
- GC pause và allocation.
- Queue/pool saturation.
- Request SLO.
- Container headroom.
- Error/rejection rate.

Ví dụ rule khái niệm:

~~~text
ALERT HeapPressure
WHEN heap_live_set / heap_max > 0.85
FOR 5 minutes
AND gc_pause_p99 > service_gc_pause_budget
OR allocation_rate remains above sustainable baseline
~~~

Đây là logic minh họa, cần viết lại theo cú pháp alert engine và grouping thực tế. Đặt ngoặc logic rõ ràng để không vô tình kích hoạt theo precedence AND/OR.

### Alert theo symptom và cause

- Cause: heap live set cao, DB pool pending, CPU throttling.
- Symptom: request p99 cao, timeout, rejection, throughput giảm.
- User impact: core SLO violation hoặc business operation thất bại.

Một alert resource chưa chắc cần page nếu service vẫn khỏe; nhưng symptom kéo dài cần được ưu tiên. Dashboard phải giúp operator liên kết cause và impact.

## 26. Tránh metric trùng lặp và không nhất quán

Một ứng dụng có thể cùng lúc export JVM memory qua Micrometer, JMX Exporter và agent khác. Điều đó tạo series trùng và làm dashboard khó đọc.

Quy định:

- Chọn nguồn chuẩn cho mỗi metric family.
- Ghi rõ metric owner và naming.
- Tránh bind cùng binder nhiều lần.
- Không trộn unit bytes với MiB trong cùng metric.
- Không cộng committed memory với used memory.
- Không coi heap max là container memory limit.
- Chuẩn hóa tag service/instance/environment.
- Ghi lại version Micrometer/JDK khi đổi metric semantics.

Nếu cần chuyển nguồn, giữ dashboard/query tương thích hoặc cập nhật có kiểm soát.

## 27. Custom JMX MBean cho metric nghiệp vụ/runtime

Ứng dụng có thể expose custom MBean cho trạng thái đặc thù mà JVM không biết, ví dụ:

- Current pending tasks.
- Resource budget mode.
- Retry token balance.
- Active tenant quotas.
- Last successful cleanup timestamp.
- Number of rejected operations.

Tuy nhiên, với time-series metrics mới, Micrometer thường thuận tiện hơn. Custom MBean hữu ích cho quản trị/diagnostic hoặc tích hợp legacy.

Không expose object graph, secret hoặc operation nguy hiểm. MBean attribute nên có semantics rõ và không thực hiện I/O/blocking trong getter.

## 28. Ví dụ: kết hợp JVM binder và application meters

~~~java
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.Gauge;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import io.micrometer.core.instrument.binder.jvm.ClassLoaderMetrics;
import io.micrometer.core.instrument.binder.jvm.JvmMemoryMetrics;
import io.micrometer.core.instrument.binder.jvm.JvmThreadMetrics;
import java.util.concurrent.ThreadPoolExecutor;

final class RuntimeMetrics {
    private final Counter rejected;
    private final Timer taskExecution;
    private final ThreadPoolExecutor executor;

    RuntimeMetrics(
            MeterRegistry registry,
            ThreadPoolExecutor executor) {
        this.executor = executor;

        new JvmMemoryMetrics().bindTo(registry);
        new JvmThreadMetrics().bindTo(registry);
        new ClassLoaderMetrics().bindTo(registry);

        Gauge.builder(
                "worker.queue.size",
                executor,
                e -> e.getQueue().size()
            )
            .description("Tasks waiting in the worker executor")
            .register(registry);

        this.rejected = Counter.builder("worker.tasks.rejected")
            .register(registry);

        this.taskExecution = Timer.builder("worker.task.execution")
            .publishPercentileHistogram()
            .register(registry);
    }

    void onRejected() {
        rejected.increment();
    }

    void recordTask(Runnable task) {
        taskExecution.record(task);
    }
}
~~~

Đây là ví dụ rút gọn. Trong ứng dụng thực tế:

- JVM binders nên được đăng ký một lần ở application lifecycle.
- Không tạo RuntimeMetrics cho từng request.
- Executor phải có lifecycle dài hơn gauge.
- RejectedExecutionHandler phải gọi onRejected() khi task bị từ chối.
- Timer cần đo đúng phần execution; nếu cần queue wait, ghi timer riêng.
- Nếu dùng Spring Boot auto-configuration, tránh đăng ký lại các binder đã có.

## 29. Kiểm thử việc thu thập metrics

Kiểm thử ba lớp:

### Binder và meter registration

- Registry có meter dự kiến.
- Meter type đúng: gauge/counter/timer.
- Tag set ổn định.
- Không tạo meter mới khi lặp lại cùng lifecycle.
- Giá trị gauge thay đổi theo object được đo.
- Counter tăng đúng khi sự kiện xảy ra.

### Export và scrape

- Endpoint trả HTTP thành công với quyền phù hợp.
- Prometheus exposition parse được.
- Metric name, unit và labels đúng.
- Scrape không làm request latency tăng đáng kể.
- Registry không bị tạo lại theo request.
- Không expose endpoint quản trị ngoài phạm vi.

### Runtime behavior

- Heap allocation burst thể hiện qua memory/GC metrics.
- Tạo thread có kiểm soát làm thread count thay đổi.
- Executor queue/rejection được ghi nhận.
- DB pool pending/acquire latency phản ánh saturation.
- Direct buffer usage thay đổi khi ứng dụng allocate/release.
- Container CPU throttling được quan sát ở platform layer.

Không cố tạo OOM hoặc deadlock trên production để kiểm tra alert. Dùng test environment, load test và fault injection có giới hạn.

## 30. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách khắc phục |
|---|---|---|
| Chỉ xem heap used | Bỏ sót native/container memory | Kết hợp RSS, direct buffer và cgroup |
| Dùng GC total time làm pause p99 | Hiểu sai tail pause | Dùng GC logs/JFR/histogram |
| Coi thread count là active request | Sai capacity analysis | Kết hợp executor và in-flight metrics |
| Scrape deadlock scan quá thường xuyên | Tạo overhead | Chạy diagnostic có kiểm soát |
| Expose remote JMX không bảo vệ | Rò rỉ thông tin/quyền quản trị | Auth, TLS và network restriction |
| Expose mọi Actuator endpoint | Lộ config/heap/thread dump | Chỉ expose cần thiết và authorize |
| Tag request ID/user ID | Cardinality bùng nổ | Tag tập giá trị hữu hạn |
| Tạo gauge mỗi lần cập nhật | Duplicate meter/series | Register một lần, đọc object state |
| Gauge không giữ owner object | Gauge mất giá trị khi object bị GC | Quản lý lifecycle/reference |
| Đo thời gian bằng wall clock | Sai khi clock nhảy | Timer hoặc nanoTime |
| Bind JVM binder hai lần | Meter/listener trùng | Chọn một nơi đăng ký |
| Không đo queue/pool | Không thấy saturation application | Instrument component cụ thể |
| Dùng metric name không unit | Khó so sánh backend | Chuẩn hóa naming/unit |
| Scrape quá dày | Tăng overhead và storage | Chọn interval theo nhu cầu |
| Cộng percentile giữa instance | Percentile sai | Aggregate histogram buckets |
| Coi host CPU là container CPU | Bỏ sót throttling | Theo dõi cgroup metrics |
| Đọc MBean getter có blocking I/O | Scrape làm nghẽn ứng dụng | Getter nhẹ, cache snapshot |

## 31. Checklist triển khai

- [ ] Xác định JDK, JVM vendor và Micrometer/Spring Boot version.
- [ ] Chọn nguồn chuẩn cho mỗi metric family.
- [ ] Bind JVM memory, GC, thread, class loading và uptime.
- [ ] Theo dõi direct buffer và native/container memory.
- [ ] Bổ sung OS/cgroup CPU, throttling, RSS và FD metrics.
- [ ] Instrument connection pool, executor, queue và socket.
- [ ] Dùng counter cho sự kiện tích lũy, gauge cho trạng thái, timer cho duration.
- [ ] Chuẩn hóa metric name và unit.
- [ ] Giữ tag cardinality hữu hạn.
- [ ] Đăng ký binder/registry một lần theo lifecycle.
- [ ] Chọn scrape interval và histogram bucket theo SLO.
- [ ] Bảo vệ JMX remote và metrics endpoints.
- [ ] Không expose diagnostic/management endpoints công khai.
- [ ] Xây dashboard có JVM, application và container signals cùng trục thời gian.
- [ ] Alert theo saturation và user impact.
- [ ] Kiểm thử binder, export, scrape và overhead.
- [ ] Ghi nhận metric changes khi nâng JDK/Micrometer.

## Kết luận

JMX và platform MXBean cung cấp cách đọc trạng thái quản trị của JVM như heap, memory pool, GC, thread, class loading, uptime và direct buffer. Micrometer chuẩn hóa các số liệu đó thành meter để export tới Prometheus hoặc metrics backend khác. Tuy nhiên, JVM metrics chỉ là một phần của bức tranh runtime: queue, connection pool, executor, socket và business operation cần instrumentation riêng; CPU quota, FD, RSS và container memory cần nguồn OS/platform.

Để quan sát có ích, phải hiểu semantics của từng metric, phân biệt counter với gauge và timer, theo dõi percentile/histogram phù hợp, kiểm soát tag cardinality và tránh scrape diagnostic operation quá thường xuyên. Remote JMX và Actuator endpoints cần được giới hạn quyền truy cập vì chúng có thể tiết lộ thông tin hoặc cho phép thao tác quản trị.

Dashboard nên đặt JVM, application và container signals trên cùng timeline để liên hệ resource pressure với latency, rejection và user impact. Khi nâng JDK, Micrometer hoặc registry, kiểm tra lại metric name, unit, tags và semantics trước khi tin các alert cũ.

