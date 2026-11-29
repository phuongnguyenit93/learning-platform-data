# Chỉ số JVM: heap, GC, Metaspace và số luồng

Một ứng dụng Java chạy trên Apache Tomcat có thể chậm dần dù HTTP connector vẫn mở, health endpoint vẫn trả `200` và CPU chưa đạt 100%. Nguyên nhân có thể là heap đang giữ nhiều đối tượng sống, Garbage Collector (GC) chiếm thời gian xử lý request, Metaspace tăng do classloader không được giải phóng sau redeploy, hoặc số luồng tăng vì request bị kẹt ở database, I/O hay lock. Ngược lại, có trường hợp heap `used` rất cao nhưng hệ thống vẫn khỏe: đó chỉ là thời điểm trước một chu kỳ GC bình thường. Vì vậy, người vận hành cần **đọc đúng ý nghĩa từng chỉ số, xu hướng theo thời gian và tương quan với triệu chứng của Tomcat** thay vì chỉ nhìn một phần trăm bộ nhớ.

Bài học thuộc chương **Giám sát** của module Apache Tomcat. Phạm vi tập trung vào Java Virtual Machine (JVM) chứa servlet container và các WAR được triển khai: heap, GC, Metaspace, class loading, platform threads, virtual threads khi được dùng, và quan hệ với connector/executor của Tomcat. Nội dung gồm cách lấy dữ liệu qua JMX/MXBean, lệnh chẩn đoán JDK, metric của Micrometer/Prometheus, thiết kế dashboard, cảnh báo, sizing, load test và runbook xử lý sự cố production.

Các ví dụ dựa trên HotSpot/OpenJDK 17+ và Tomcat 11; một số phần đề cập khả năng virtual threads trên Java 21+. **Tên memory pool, GC collector, MBean, nhãn metric và lệnh chẩn đoán có thể khác giữa JDK, GC algorithm và bản phân phối.** Luôn xác nhận JVM và cấu hình hiệu lực của node trước khi xây dashboard hoặc chạy lệnh nặng.

## 1. Bốn nhóm chỉ số và câu hỏi chúng trả lời

| Nhóm | Những chỉ số đại diện | Câu hỏi vận hành |
|---|---|---|
| **Heap** | used, committed, max, memory-pool usage, post-GC live set | JVM đang giữ bao nhiêu object và còn headroom không? |
| **GC** | collection count/time, pause duration p95/p99, allocation/promotion rate | JVM có phải dọn bộ nhớ quá thường xuyên hoặc tạm dừng quá lâu không? |
| **Metaspace / class loading** | Metaspace used/committed, loaded/unloaded classes, classloaders | Metadata lớp Java có tăng bất thường khi deploy/redeploy không? |
| **Threads** | live, peak, daemon, started, states, deadlocks, connector busy threads | Có nhiều thread hơn dự kiến, request bị block hay thread pool đang bão hòa không? |

Không nhóm nào có thể giải thích toàn bộ tình trạng JVM khi đứng một mình. Ví dụ:

- Heap tăng + request throughput tăng + GC pause ổn định có thể chỉ là tải hợp lệ.
- Heap sau GC tăng liên tục + GC dày + p99 HTTP latency tăng là tín hiệu điều tra retention/leak.
- Heap thấp nhưng RSS container cao có thể do Metaspace, native stacks, direct buffers, code cache hoặc bộ nhớ native khác.
- Threads tăng nhưng `currentThreadsBusy` của connector không tăng tương ứng có thể do executor tự tạo, scheduler, JDBC client, broker listener hoặc thư viện.
- Metaspace tăng sau mỗi redeploy có thể do classloader cũ còn được thread/listener/static reference giữ lại.

~~~mermaid
flowchart LR
    A["Client / HTTP traffic"] --> B["Tomcat Connector + Executor"]
    B --> C["Servlet, Filters, WAR"]
    C --> D["Java objects trong Heap"]
    C --> E["Class + ClassLoader trong Metaspace"]
    C --> F["Platform / Virtual threads"]
    D --> G["GC thu hồi bộ nhớ"]
    D --> H["Heap MXBeans / pool metrics"]
    E --> I["Metaspace + class loading metrics"]
    F --> J["ThreadMXBean / executor / JFR"]
    G --> K["GC MXBeans / JFR / GC logs"]
    B --> L["Tomcat JMX Connector metrics"]
    H --> M["Dashboard + Alerts"]
    I --> M
    J --> M
    K --> M
    L --> M
~~~

Mục tiêu giám sát là trả lời **đang xảy ra điều gì**, **tác động đến người dùng ra sao**, **xảy ra ở node/Context nào** và **cần thu thập thêm bằng chứng gì**.

## 2. JVM memory không đồng nghĩa với tổng bộ nhớ tiến trình

JVM sử dụng nhiều vùng bộ nhớ:

~~~text
Tomcat process (RSS / memory usage theo OS/container)
├── Java heap                    - Java objects, arrays, HTTP session data...
├── Metaspace                    - Class metadata
├── Compressed Class Space       - Metadata liên quan class pointers khi bật
├── Code Cache                   - JIT compiled machine code
├── Platform thread stacks       - Native stack cho các platform threads
├── Direct / mapped buffers      - NIO và thư viện native/off-heap
├── JVM native structures        - GC, compiler, symbol tables, arenas...
└── Native libraries / memory mappings / overhead khác
~~~

`-Xmx` là giới hạn heap tối đa theo cấu hình hiệu lực, **không phải giới hạn RSS của process**. Ví dụ đặt `-Xmx4g` trong container có memory limit 4 GiB là thiết kế rủi ro vì còn các vùng non-heap/native và chính runtime/container cần chỗ. Một JVM có `heap used = 2 GiB` không có nghĩa process chỉ dùng 2 GiB RAM.

### Ba nguồn đo khác nhau

| Nguồn | Cái được đo | Hạn chế |
|---|---|---|
| `MemoryMXBean` | Heap và non-heap usage do JVM quản lý | Không đại diện chính xác toàn bộ RSS/native allocations |
| JMX `MemoryPoolMXBean` | Từng memory pool như Old Gen, Metaspace, CodeHeap | Tên và khả năng đo thay đổi theo collector/JDK |
| OS/container | RSS, working set, cgroup memory usage/limit, OOM kills | Có thể gồm page cache, mappings và thành phần ngoài heap |

Nếu pod bị `OOMKilled` dù metric heap chỉ khoảng 50% `Xmx`, đừng kết luận exporter sai: cần xem **cgroup limit, RSS, direct memory, thread stacks, Metaspace và các native allocations**. Nếu có `java.lang.OutOfMemoryError: Java heap space` nhưng cgroup vẫn còn chỗ, đó là vấn đề khác: heap limit của JVM có thể đã chạm.

## 3. Đọc MemoryUsage: init, used, committed và max

JMX chuẩn cung cấp MBean `java.lang:type=Memory` với các thuộc tính `HeapMemoryUsage` và `NonHeapMemoryUsage`. Mỗi đối tượng `MemoryUsage` có bốn trường:

| Trường | Đơn vị | Ý nghĩa |
|---|---|---|
| `init` | Byte | Kích thước ban đầu JVM yêu cầu; có thể `-1` nếu không xác định |
| `used` | Byte | Bộ nhớ đang được sử dụng; heap used có thể gồm garbage chưa được GC dọn |
| `committed` | Byte | Dung lượng JVM đã cam kết cấp cho pool/heap, `committed >= used` |
| `max` | Byte | Giới hạn dung lượng nếu biết; có thể `-1` nghĩa là **undefined** |

Ví dụ giả định:

~~~text
Heap:
  init       = 1,073,741,824 B   (1 GiB)
  used       = 2,147,483,648 B   (2 GiB)
  committed  = 3,221,225,472 B   (3 GiB)
  max        = 4,294,967,296 B   (4 GiB)
~~~

Từ đó:

\[
\text{Heap used/max} = \frac{2\ \text{GiB}}{4\ \text{GiB}} = 50\%
\]

\[
\text{Heap used/committed} = \frac{2\ \text{GiB}}{3\ \text{GiB}} \approx 66.7\%
\]

Hai tỷ lệ cùng đúng nhưng trả lời câu hỏi khác nhau. `used/max` cho biết mức sử dụng so với **giới hạn cấu hình**; `used/committed` cho biết mức sử dụng so với **phần JVM đã committed tại thời điểm đó**. Cả hai không nói liệu phần đã dùng là live object cần giữ hay garbage có thể dọn ở GC sau.

### Các lưu ý dễ bị bỏ sót

- `max = -1` không phải một dung lượng âm; **không chia used cho max** khi mẫu số không xác định.
- JVM có thể tăng/giảm `committed` tùy collector và điều kiện, nên `committed` không phải đồng nghĩa với `used`.
- Heap usage được lấy ở một thời điểm; thường dao động dạng răng cưa khi allocation tăng rồi GC dọn.
- Không diễn giải `used` bằng thời gian sống của object nếu chưa có GC/JFR/heap analysis.
- Khi cộng metric theo memory pool, phải kiểm tra các pool thuộc `area=heap` hay `nonheap`; không cộng cả hai rồi gọi là heap.
- Dung lượng do JMX báo khác với resident memory do OS báo; không kỳ vọng khớp byte.

### Lấy ví dụ từ Java Management API

~~~java
import java.lang.management.ManagementFactory;
import java.lang.management.MemoryMXBean;
import java.lang.management.MemoryUsage;

public class HeapSnapshot {
    public static void main(String[] args) {
        MemoryMXBean bean = ManagementFactory.getMemoryMXBean();
        MemoryUsage heap = bean.getHeapMemoryUsage();
        MemoryUsage nonHeap = bean.getNonHeapMemoryUsage();

        System.out.printf("heap: used=%d committed=%d max=%d%n",
                heap.getUsed(), heap.getCommitted(), heap.getMax());
        System.out.printf("nonHeap: used=%d committed=%d max=%d%n",
                nonHeap.getUsed(), nonHeap.getCommitted(), nonHeap.getMax());
    }
}
~~~

Đây là chương trình minh họa chạy trong **chính JVM được giám sát**. Khi chạy bằng một tiến trình Java riêng, nó chỉ in số liệu của tiến trình đó, **không** tự đo JVM Tomcat khác. Để đọc từ xa, phải kết nối JMX đúng instance hoặc dùng exporter/agent được cài trong JVM Tomcat.

## 4. Memory pools: Eden, Survivor, Old Gen và sự khác nhau giữa GC

Thay vì chỉ nhìn tổng heap, có thể xem MBean dạng `java.lang:type=MemoryPool,name=<pool-name>`. Với HotSpot và G1, thường gặp:

- `G1 Eden Space`: nơi nhiều object mới được cấp phát; tăng/giảm nhanh.
- `G1 Survivor Space`: giữ object sống qua một số lần young GC.
- `G1 Old Gen`: chứa object sống lâu hơn hoặc được chuyển/promote.

Tuy nhiên, **không hardcode ba tên trên cho mọi JVM**. Collector khác có thể dùng tên khác, gộp memory region theo cách khác hoặc không biểu diễn “Young/Old” giống G1. Với ZGC hay Shenandoah, dashboard nên dựa trên các pool thực tế được JMX expose và khả năng đo của collector/JDK đang dùng.

| Vùng | Mẫu hình thường thấy | Nếu bất thường, cần xem thêm |
|---|---|---|
| Eden | Tăng nhanh rồi giảm sau young GC | Allocation rate, request rate, object churn |
| Survivor | Thay đổi theo live objects qua GC | Retention thời gian ngắn, tenuring behavior |
| Old / long-lived region | Ổn định tương đối hoặc tăng theo tải dài hạn | Session/cache lớn, classloader references, leak |
| Tổng heap | Đường răng cưa với các bước giảm | Headroom và tốc độ tăng đáy sau GC |

### Post-GC baseline quan trọng hơn một snapshot đơn lẻ

Giả sử:

~~~text
Thời gian       Heap used ngay sau GC
09:00           1.20 GiB
09:10           1.25 GiB
09:20           1.28 GiB
09:30           1.31 GiB
~~~

Nếu traffic và cache đang warm-up, đây có thể là trạng thái hợp lệ. Nhưng nếu sau khi hệ thống đã ổn định mà đáy heap tiếp tục tăng trong nhiều giờ, cùng với full/old GC và GC pause tăng, đó là tín hiệu cần xem **live set** và retained object graph.

Không lấy giá trị thấp nhất giữa hai scrape bất kỳ làm “after GC” một cách máy móc. Tốt hơn là thu thập GC event/collection usage hoặc ghi rõ rằng dashboard chỉ đang dùng **xấp xỉ gần nhất**.

### MemoryPoolMXBean có thể hỗ trợ collection usage

Một số pool expose `CollectionUsage` — usage sau một lần collection mà JVM ghi nhận. Hãy kiểm tra `isCollectionUsageThresholdSupported()`/`getCollectionUsage()` và collector thực tế. Dữ liệu có thể không có hoặc không cập nhật theo từng chu kỳ kỳ vọng. Không áp các pool metrics và threshold của G1 sang collector khác mà chưa kiểm chứng.

## 5. Garbage Collection: đừng chỉ nhìn số lần GC

GC giúp thu hồi các object không còn reachable. Người vận hành thường gặp các metric:

- `GarbageCollectorMXBean.getCollectionCount()`: số lần collection tích lũy.
- `GarbageCollectorMXBean.getCollectionTime()`: tổng thời gian collection tích lũy, tính bằng **milliseconds**.
- Độ dài mỗi **GC pause**, phân bố p50/p95/p99, số lần pause lâu.
- Allocation rate, promotion rate, old occupancy và live-data-size nếu exporter/JFR/collector cung cấp.
- GC cause, loại GC, concurrent phases và full-GC events trong GC log/JFR.

Theo Javadoc, `getCollectionCount()` và `getCollectionTime()` có thể trả `-1` nếu không có số liệu; `collectionTime` là con số tích lũy **xấp xỉ**, không phải phép đo latency từng request hay mọi pause. Với concurrent collectors, cách biểu diễn collection cycles và time không đồng nhất hoàn toàn với cách đếm stop-the-world pauses.

### Biến counter thành rate

Với hai snapshot ở thời điểm \(t_1\), \(t_2\):

\[
\text{GC events/second} \approx
\frac{\text{count}(t_2) - \text{count}(t_1)}{t_2 - t_1}
\]

\[
\text{Collection time ratio} \approx
\frac{\text{collectionTimeMs}(t_2) - \text{collectionTimeMs}(t_1)}
{1000 \times (t_2-t_1)}
\]

Ví dụ GC count tăng từ 1.000 lên 1.020 trong 60 giây thì khoảng 0,333 collection/giây. Nếu collectionTime tăng 6.000 ms trong cùng khoảng, tỷ lệ thời gian xấp xỉ 10%. **Không diễn giải tỷ lệ này là 10% CPU hoặc 10% stop-the-world chắc chắn** — khi nhiều GC worker/concurrent phases/collector accounting, ý nghĩa có thể khác. Để đánh giá ảnh hưởng người dùng, dùng pause histogram, GC log/JFR và request latency.

Khi JVM restart, cumulative counters trở về giá trị ban đầu. Một dashboard phải xử lý reset và tránh tính delta âm thành “GC chạy ngược”. Trong Prometheus, sử dụng `rate()`/`increase()` trên counter có scrape đầy đủ; không tự lấy hiệu hai điểm qua restart.

### Các tín hiệu GC nên ghép

| Tín hiệu | Câu hỏi | Cạm bẫy |
|---|---|---|
| GC count/rate | GC có xảy ra thường xuyên hơn không? | Nhiều young GC ngắn có thể bình thường |
| GC time ratio | Tổng chi phí thời gian collection có tăng? | Collector-specific, không phải pause p99 |
| GC pause p99/max | Client có thấy request bị dừng dài? | Cần histogram/event dữ liệu đúng |
| Old/live heap sau GC | Có dữ liệu sống tích lũy không? | Cache warm-up không phải luôn leak |
| Allocation rate | Ứng dụng tạo object quá nhanh? | High allocation có thể vẫn ổn nếu GC theo kịp |
| Full GC/GC cause | JVM chịu áp lực hoặc explicit GC? | Không phải mọi collector có khái niệm identical |

## 6. Young GC, old GC, concurrent GC và latency

Với mô hình generational phổ biến, phần lớn object sống ngắn và được thu hồi trong các đợt young collection. Những object sống lâu hơn có thể nằm trong old-generation/long-lived regions. Các collector hiện đại có thêm công việc concurrent; một “collection” có thể bao gồm nhiều giai đoạn.

**GC throughput** và **GC latency** khác nhau:

- Throughput: phần thời gian ứng dụng có thể làm việc so với overhead do GC.
- Latency: độ dài các lần application bị tạm dừng hoặc bị ảnh hưởng bởi hoạt động GC.
- Headroom: còn bao nhiêu heap trước khi collector cần dọn khẩn cấp hoặc allocation thất bại.

Một ứng dụng đạt throughput tốt nhưng có vài pause 1–2 giây có thể vi phạm SLO p99. Ngược lại, hàng trăm pause rất ngắn có thể được chấp nhận nếu p99 HTTP latency vẫn đạt mục tiêu.

~~~mermaid
sequenceDiagram
    participant R as HTTP requests
    participant JVM as JVM application threads
    participant GC as Garbage Collector
    participant M as Metrics

    R->>JVM: Xử lý và tạo objects
    JVM->>M: Heap used tăng, allocation tăng
    GC->>JVM: Bắt đầu collection / có thể pause
    GC->>M: GC event, pause duration, cause
    GC-->>JVM: Tiếp tục ứng dụng
    JVM->>M: Heap sau GC + request latency
~~~

Khi xem biểu đồ, xếp cùng thời gian:

1. Heap used/committed/max và Old/long-lived pool.
2. GC pauses p95/p99, count, collectionTime và GC causes.
3. HTTP requests/second, active sessions, p95/p99 latency, error rate.
4. CPU process/cgroup throttling và container memory/oom events.

Nếu các spike có tương quan nhưng không cùng chiều, cần đo sâu hơn trước khi quyết định tăng heap hoặc thay collector.

## 7. Bật GC logs có kiểm soát trên JDK 17+

JDK hiện đại có **Unified JVM Logging** qua `-Xlog`. Có thể ghi GC events và safepoints ra file xoay vòng:

~~~text
-Xlog:gc*,safepoint:file=/srv/tomcat/instance-a/logs/gc.log:time,uptime,level,tags:filecount=5,filesize=20M
~~~

Đây là **một JVM option**, không phải dòng đặt trong `logging.properties`. Ví dụ với tarball Tomcat, có thể khai báo `CATALINA_OPTS` qua `setenv.sh` đã được quản lý:

~~~bash
# Trích cấu hình staging; xác nhận đường dẫn có quyền ghi và đủ disk.
CATALINA_OPTS="$CATALINA_OPTS -Xlog:gc*,safepoint:file=$CATALINA_BASE/logs/gc.log:time,uptime,level,tags:filecount=5,filesize=20M"
export CATALINA_OPTS
~~~

Trước khi áp dụng:

- Kiểm tra JDK thực tế và cú pháp `java -Xlog:help` trên môi trường tương ứng.
- Đảm bảo log destination có quyền ghi, quota, retention và pipeline thu gom.
- Đo overhead; `gc*` chi tiết hơn `gc`, không bật `trace` đại trà.
- Kiểm tra chính sách xoay file: số lượng, filesize, restart, file bị giữ mở và nơi backup.
- Xác nhận launcher (systemd/Windows service/container) có thực sự nạp `CATALINA_OPTS` hay không.

GC log do JVM ghi **khác** JULI file `catalina.YYYY-MM-DD.log` và khác `catalina.out`. Thêm handler JULI không tự bật `-Xlog:gc`.

### Ví dụ cách đọc một GC event

Một log có thể cho thấy pause cause, thời gian, heap trước/sau, số vùng thu hồi và thời điểm tương đối. Hãy tìm:

- Mốc thời gian tăng latency hoặc tăng HTTP timeouts.
- Những pause dài bất thường và khoảng cách giữa các pause.
- Heap sau GC có giảm đáng kể hay không.
- Có full/old collection, evacuation failure hoặc allocation stall không.
- GC events gần thời điểm container bị kill hay JVM báo OutOfMemoryError không.

Không suy ra “leak” chỉ vì một lần GC thu hồi ít: dữ liệu còn sống có thể là session/cache hợp lệ. Cần xu hướng lặp lại, traffic và heap object references.

## 8. Metaspace: theo dõi metadata của class và classloader

**Metaspace** là vùng bộ nhớ native do HotSpot quản lý để lưu class metadata. Đây là một phần non-heap và khác với các object Java trong heap. Một số vùng metadata được JVM expose riêng, ví dụ `Compressed Class Space` khi bật compressed class pointers.

Trong Tomcat, mỗi web application thường có WebappClassLoader riêng. Khi WAR được deploy, framework nạp servlet, filter, entity, proxy, class được tạo động và thư viện. Khi redeploy, classloader cũ chỉ có thể được giải phóng sau khi **không còn tham chiếu giữ lại nó và các class liên quan**, và JVM thực hiện unloading theo khả năng của collector.

### Những chỉ số cần theo dõi

| Chỉ số | Nguồn | Ý nghĩa |
|---|---|---|
| `Metaspace used` | `java.lang:type=MemoryPool,name=Metaspace` trên HotSpot | Lượng metadata đang dùng |
| `Metaspace committed` | Cùng pool | Dung lượng đã committed cho Metaspace |
| `Metaspace max` | Cùng pool, nếu có giá trị xác định | Giới hạn có hiệu lực nếu JVM expose |
| `Compressed Class Space used` | MemoryPool tương ứng nếu có | Metadata class pointers |
| `LoadedClassCount` | `java.lang:type=ClassLoading` | Số class hiện đang loaded |
| `TotalLoadedClassCount` | ClassLoading MXBean | Tổng class từng được nạp |
| `UnloadedClassCount` | ClassLoading MXBean | Tổng class đã được unload |
| Classloader statistics | `jcmd VM.classloader_stats`, JFR | Phân bố class/classloader và retention |

`TotalLoadedClassCount` và `UnloadedClassCount` là **counters tích lũy**. `LoadedClassCount` là snapshot. Số class tăng sau deployment hoặc application warm-up không tự là leak.

### Vì sao không thể nhìn MaxMetaspaceSize như Xmx?

`-XX:MaxMetaspaceSize=<size>` đặt trần Metaspace trong HotSpot. Khi không đặt, mức sử dụng có thể bị giới hạn chủ yếu bởi điều kiện native memory hoặc giới hạn khác của JVM/hệ điều hành, và JMX `max` có thể báo `-1`. Cần đọc chính JVM flags thực tế, không gán một giá trị tùy tiện cho metric `Metaspace max`.

Đặt trần quá thấp có thể gây:

~~~text
java.lang.OutOfMemoryError: Metaspace
~~~

trong khi heap vẫn còn headroom. Tăng `MaxMetaspaceSize` có thể hữu ích khi ứng dụng thực sự cần nhiều metadata, nhưng không thay việc điều tra classloader leak hoặc quá nhiều dynamic proxies/classes.

### Mô hình theo dõi qua các lần redeploy

Giả sử môi trường staging deploy lại cùng một WAR theo kế hoạch:

| Thời điểm | Metaspace sau ổn định | Loaded classes | Diễn giải |
|---|---:|---:|---|
| Sau deploy lần 1 | 160 MiB | 18.000 | Baseline |
| Sau deploy lần 2 | 168 MiB | 18.150 | Có thể do warm-up/caching |
| Sau deploy lần 3 | 205 MiB | 21.000 | Cần điều tra |
| Sau deploy lần 4 | 248 MiB | 24.200 | Tăng kéo dài đáng nghi |

Các số trên hoàn toàn giả định. Để xác định leak, cần thêm bằng chứng classloader cũ còn bị giữ bởi ThreadLocal, custom threads, timer, JDBC driver, logging library, static reference, JNDI/resource cleanup hoặc listener. Class unloading có thể không diễn ra ngay sau undeploy, nên không yêu cầu Metaspace lập tức giảm mỗi lần redeploy.

### Hành động giảm rủi ro

- Dọn thread, executor, timer, listener và subscriptions do WAR tạo trong lifecycle `contextDestroyed`.
- Tránh giữ class/object của webapp trong static cache thuộc parent classloader.
- Kiểm tra `ThreadLocal` của threads trong pool sống dài hơn Context.
- Đóng tài nguyên JDBC, network clients và các agent do WAR sở hữu.
- Giới hạn khả năng tạo class/proxy động không kiểm soát.
- Dùng heap dump, JFR, classloader stats và log leak detection của Tomcat để truy root.

Restart JVM làm biến mất các classloader còn bị giữ nhưng chỉ **che triệu chứng** nếu redeploy kế tiếp tiếp tục tạo leak. Production nên khắc phục root cause ở lifecycle/application code.

## 9. Chẩn đoán Metaspace mà không tạo rủi ro không cần thiết

Các công cụ JDK như `jcmd` hỗ trợ quan sát JVM HotSpot đang chạy. Cần chạy bằng tài khoản có quyền attach phù hợp, cùng môi trường/namespaces hỗ trợ attach và đúng PID Tomcat.

~~~bash
# PID=12345 chỉ là ví dụ; không chạy nếu chưa xác nhận process.
jcmd 12345 VM.version
jcmd 12345 VM.flags
jcmd 12345 VM.metaspace
jcmd 12345 VM.classloader_stats
~~~

- `VM.version` và `VM.flags` giúp xác nhận JDK/collector/giới hạn.
- `VM.metaspace` đưa các thống kê vùng metadata của HotSpot; output thay đổi giữa phiên bản.
- `VM.classloader_stats` cho thấy số class và metadata liên quan các classloader; đây không phải trực tiếp một đồ thị object retention.

Đối với các lệnh không rõ option hoặc impact trên JDK đang dùng, xem:

~~~bash
jcmd 12345 help VM.metaspace
jcmd 12345 help VM.classloader_stats
~~~

Đừng chạy lệnh chẩn đoán nặng liên tục qua cron với chu kỳ ngắn. Khi lượng class hoặc heap lớn, một số lệnh có thể gây overhead; thu thập có kiểm soát trong cửa sổ điều tra.

### JFR là một lớp bằng chứng bổ sung

Java Flight Recorder (JFR) ghi sự kiện thời gian thực với overhead có thể kiểm soát, tùy cấu hình. Trong môi trường được phép:

~~~bash
# JFR cho lab; đường dẫn phải có dung lượng, quyền và retention.
jcmd 12345 JFR.start name=tomcat-diagnostic settings=profile \
    duration=2m filename=/secure-diagnostics/tomcat-diagnostic.jfr
~~~

File JFR có thể chứa stack trace, class names, network/SQL metadata và dữ liệu nhạy cảm theo sự kiện được bật. Bảo vệ bằng mã hóa/quyền truy cập và không gửi ra kênh công khai. Trước khi dùng `settings=profile` trên production, kiểm tra overhead trên cùng JDK và workload.

## 10. ThreadMXBean: thread count là gì và không phải là gì?

`java.lang:type=Threading` là MXBean chuẩn cho **platform threads**. Các thuộc tính hữu ích:

| Thuộc tính/metric | Ý nghĩa |
|---|---|
| `ThreadCount` | Số platform threads sống tại thời điểm đo |
| `PeakThreadCount` | Số platform threads sống cao nhất kể từ startup hoặc lần reset |
| `DaemonThreadCount` | Số live platform threads thuộc loại daemon |
| `TotalStartedThreadCount` | Tổng số platform threads từng được start |
| `ThreadInfo` / `getThreadInfo` | Stack/state/lock information nếu khả dụng |
| `findDeadlockedThreads()` | Phát hiện một số loại deadlock liên quan monitor/ownable synchronizer |

**Quan trọng với Java 21+:** `ThreadMXBean` không đếm hoặc quản lý virtual threads. Vì vậy, một hệ thống dùng hàng chục nghìn virtual threads có thể vẫn có `ThreadCount` platform khá thấp. Không dùng `ThreadCount` làm tổng số mọi Java thread khi kiến trúc đã bật virtual threads.

### Thread states phải được hiểu theo ngữ cảnh

| Trạng thái | Nghĩa khái quát | Có luôn xấu không? |
|---|---|---|
| `RUNNABLE` | Đang chạy hoặc có thể đang chờ OS/native I/O tùy implementation | Không; không đồng nghĩa đang tiêu CPU |
| `BLOCKED` | Chờ vào Java monitor lock (`synchronized`) | Kéo dài có thể là lock contention |
| `WAITING` | Chờ vô thời hạn cho một điều kiện | Có thể là idle worker bình thường |
| `TIMED_WAITING` | Chờ có timeout, sleep/park | Thường bình thường; cần xem stack |
| `TERMINATED` | Thread đã kết thúc | Không có trong live count |
| `NEW` | Thread chưa start | Không có trong live count |

Một server có 150 threads trong `WAITING` có thể hoàn toàn khỏe vì thread pool idle. Một server có 40 threads `RUNNABLE` vẫn có thể chậm vì I/O hoặc CPU contention. **Thread count + state + stack trace + throughput/latency** mới đủ bối cảnh.

### Giải thích live/peak/started

Ví dụ:

~~~text
ThreadCount              = 135
PeakThreadCount          = 280
DaemonThreadCount        = 118
TotalStartedThreadCount  = 9,800
~~~

- 135 platform threads đang sống.
- 280 là peak lịch sử, **không phải** giới hạn cứng hiện tại.
- 118 daemon threads nằm trong 135, không cộng thêm.
- 9.800 threads đã từng được start kể từ JVM startup; nếu số này tăng rất nhanh có thể là thread churn, nhưng thread pools có thể tái sử dụng thread bình thường.

Không kết luận “thread leak” chỉ vì `TotalStartedThreadCount` tăng: đó là counter không giảm. Hãy điều tra khi **live count/peak tăng theo thời gian**, tên thread lạ tích lũy hoặc thread được tạo mới liên tục không có shutdown.

## 11. Virtual threads và Tomcat Executor

Java 21 hỗ trợ virtual threads chính thức; Tomcat 11 có `org.apache.catalina.core.StandardVirtualThreadExecutor` để chạy mỗi task trên một virtual thread khi được cấu hình. Đây là **lựa chọn chủ đích**, không mặc định mọi Tomcat 11 dùng virtual threads.

Ví dụ đoạn cấu hình trong `server.xml` (đúng vị trí con của `Service`, trước Connector dùng nó):

~~~xml
<Executor name="virtualExecutor"
          className="org.apache.catalina.core.StandardVirtualThreadExecutor"
          namePrefix="tomcat-virt-" />

<Connector port="8080"
           protocol="HTTP/1.1"
           executor="virtualExecutor" />
~~~

Đây là cấu hình minh họa, không phải tối ưu mặc định. Phải xác nhận JDK hỗ trợ và test framework/dependencies, backpressure của database/network, pinning và resource limits. Virtual threads rẻ hơn platform threads ở nhiều workload, nhưng không làm database connections, sockets, memory hay downstream concurrency trở thành vô hạn.

### Giám sát virtual threads bằng gì?

- Dùng JFR virtual-thread events, scheduler metrics nếu JVM/exporter hỗ trợ.
- Trên Java 21, Micrometer có binder riêng `micrometer-java21` cho các hiện tượng như pinning và thất bại khi start/unpark theo khả năng runtime.
- Trên JDK mới hơn, một số JVM expose scheduler MXBean với các thống kê virtual-thread; không giả định có mặt trên JDK 21.
- Dùng công cụ chẩn đoán của đúng JDK để lấy virtual-thread dump nếu cần; không dựa duy nhất vào `ThreadMXBean.dumpAllThreads()`.

Ngược lại, nếu Connector đang dùng `StandardThreadExecutor` hoặc pool nội bộ với platform threads, `ThreadMXBean` vẫn hữu ích nhưng chỉ là **số Java platform threads toàn JVM**. Nó bao gồm những Java threads của Tomcat, JDBC drivers, schedulers và thư viện; không chỉ threads phục vụ HTTP. Các JVM-internal/native worker threads (ví dụ một số GC/JIT workers) có thể không xuất hiện trong `ThreadMXBean` và cần được xem qua công cụ JVM/OS phù hợp.

## 12. Số luồng JVM và số luồng bận của Tomcat khác nhau

Tomcat expose các thống kê Connector/Executor qua MBean riêng, ví dụ ThreadPool dạng `Catalina:type=ThreadPool,name="http-nio-8080"` trên một cấu hình Connector phổ biến. **Tên MBean thực tế phụ thuộc Service, Connector, protocol, Executor và version** — hãy query danh sách thay vì hardcode tên.

| Chỉ số | Nguồn | Dùng để biết gì? |
|---|---|---|
| `ThreadCount` (JVM) | `java.lang:type=Threading` | Tổng live platform threads của JVM |
| `currentThreadCount` (Tomcat) | ThreadPool/Executor MBean nếu expose | Số worker threads đang có trong pool |
| `currentThreadsBusy` (Tomcat) | ThreadPool/Executor MBean nếu expose | Số worker threads đang bận phục vụ |
| `maxThreads` | Connector/Executor config và MBean | Giới hạn worker threads khi áp dụng |
| `connectionCount` / `maxConnections` | ProtocolHandler/Connector metrics | Số connection và giới hạn kết nối |
| `requestCount` / `errorCount` | GlobalRequestProcessor MBean | Lưu lượng và lỗi HTTP |
| `processingTime` / `maxTime` | Request processor | Thời gian xử lý tích lũy/đỉnh theo container metrics |

Nếu một Connector tham chiếu shared Executor, `maxThreads` cấu hình trên Connector có thể không phải ngưỡng thực tế của shared pool. Ngoài ra, với NIO và HTTP keep-alive, **một connection mở không nhất thiết chiếm một request worker thread liên tục**. Với Servlet async, thread có thể trả về pool trong khi request còn đang xử lý bất đồng bộ.

### Ví dụ xác định bottleneck

Giả sử:

~~~text
JVM ThreadCount               430
Tomcat currentThreadCount     200
Tomcat currentThreadsBusy     198
Tomcat maxThreads             200
HTTP p99 latency              4.2 seconds
DB connection pool active     30/30
CPU process                   35%
~~~

Có khả năng request worker đang chờ DB pool hoặc external I/O; CPU thấp không có nghĩa service dư năng lực. Hãy chụp thread dump và xem connection-pool wait time, SQL latency, request queue. **Đừng tự động tăng `maxThreads`** từ 200 lên 1.000 vì có thể làm nghẽn DB/downstream nặng hơn.

Trong ví dụ khác, JVM ThreadCount tăng từ 400 lên 2.000 nhưng `currentThreadsBusy` vẫn khoảng 30, hãy tìm thread do webapp tự tạo (timer, scheduler, messaging SDK, executor không shutdown) hoặc thread leak sau redeploy.

### Manager Server Status hữu ích nhưng không đủ

Tomcat Manager Server Status có thể hiển thị JVM memory, connector threads, busy threads và request information. Nó rất hữu ích cho chẩn đoán nhanh nhưng không thay hệ thống giám sát theo chuỗi thời gian và không expose mọi thông tin GC/Metaspace/virtual-thread cần thiết cho phân tích.

Ứng dụng Manager có quyền nhạy cảm; không mở `/manager/status` hoặc JMX proxy công khai chỉ để hệ thống monitoring scrape dễ hơn. Đặt quyền `manager-status`, mạng quản trị và xác thực phù hợp, hoặc dùng exporter được bảo vệ.

## 13. Lấy snapshot JVM từ ManagementFactory

Có thể tạo một đoạn Java chạy trong chính ứng dụng Tomcat để xuất số liệu có kiểm soát qua metrics backend, hoặc dùng nó trong chương trình lab. Ví dụ không phụ thuộc thư viện bên ngoài:

~~~java
import java.lang.management.ClassLoadingMXBean;
import java.lang.management.GarbageCollectorMXBean;
import java.lang.management.ManagementFactory;
import java.lang.management.MemoryMXBean;
import java.lang.management.MemoryPoolMXBean;
import java.lang.management.MemoryUsage;
import java.lang.management.ThreadMXBean;

public final class JvmSnapshot {
    private static void printUsage(String name, MemoryUsage usage) {
        if (usage == null) return;
        System.out.printf(
                "%s used=%d committed=%d max=%d bytes%n",
                name, usage.getUsed(),
                usage.getCommitted(), usage.getMax());
    }

    public static void main(String[] args) {
        MemoryMXBean memory = ManagementFactory.getMemoryMXBean();
        printUsage("heap", memory.getHeapMemoryUsage());
        printUsage("nonheap", memory.getNonHeapMemoryUsage());

        for (MemoryPoolMXBean pool
                : ManagementFactory.getMemoryPoolMXBeans()) {
            printUsage("pool " + pool.getName(), pool.getUsage());
        }

        for (GarbageCollectorMXBean gc
                : ManagementFactory.getGarbageCollectorMXBeans()) {
            long count = gc.getCollectionCount();
            long timeMillis = gc.getCollectionTime();
            System.out.printf("gc %s count=%d timeMs=%d%n",
                    gc.getName(), count, timeMillis);
            // -1 có nghĩa thống kê không xác định cho collector này.
        }

        ClassLoadingMXBean classes =
                ManagementFactory.getClassLoadingMXBean();
        System.out.printf("classes live=%d total=%d unloaded=%d%n",
                classes.getLoadedClassCount(),
                classes.getTotalLoadedClassCount(),
                classes.getUnloadedClassCount());

        ThreadMXBean threads = ManagementFactory.getThreadMXBean();
        System.out.printf(
                "platformThreads live=%d peak=%d daemon=%d totalStarted=%d%n",
                threads.getThreadCount(),
                threads.getPeakThreadCount(),
                threads.getDaemonThreadCount(),
                threads.getTotalStartedThreadCount());
    }
}
~~~

**Ranh giới quan trọng:** chạy `java JvmSnapshot` như một process riêng sẽ chỉ đo process `JvmSnapshot`. Muốn đo Tomcat, mã phải chạy trong Tomcat (và nên tích hợp vào metrics layer có bảo vệ), hoặc dùng **remote/local JMX connection** kết nối tới PID/server đó. Không expose một endpoint công khai để bất kỳ client nào cũng gọi được toàn bộ JVM diagnostic APIs.

### Hạn chế của snapshot

- Không cho biết p99 GC pause hay allocation rate chỉ bằng hai giá trị thời gian.
- Không tính virtual threads trên Java 21.
- Không quy trách nhiệm heap usage cho một WAR cụ thể.
- Không báo full process RSS và mọi native memory.
- Chỉ số `ThreadCount` được lấy gần thời điểm đo nhưng mỗi MXBean call có thể ở thời gian hơi khác nhau.
- Nếu monitor cần alert dài hạn, phải lưu time series có timestamp, node/instance label và xử lý restart/reset.

## 14. Dùng jcmd, jstat và thread dump để xác minh khi metric bất thường

JMX và metrics backend cho biết **xu hướng**. Khi cần nguyên nhân chi tiết, các công cụ trong JDK giúp lấy snapshot từ JVM Tomcat đang chạy. Một quy trình đúng là: xác nhận PID → kiểm tra lệnh không phá hủy → thu thập thông tin nhẹ trước → chỉ dùng heap dump/JFR profile nặng khi cần và được phép.

### Xác định JVM trước khi attach

~~~bash
# Liệt kê JVM đang chạy mà tài khoản có thể nhìn thấy.
jcmd -l

# PID 12345 chỉ là ví dụ: xác nhận nó là JVM Tomcat mục tiêu.
jcmd 12345 VM.version
jcmd 12345 VM.command_line
jcmd 12345 VM.flags
~~~

Nếu Tomcat chạy trong Kubernetes/container, PID trong namespace có thể khác PID trên host; công cụ `jcmd`/`jstat` cần chạy từ môi trường cho phép attach tới đúng JVM, cùng version JDK tương thích. Không lấy PID từ file pid cũ hoặc tên process mơ hồ rồi kết luận đã đo đúng instance.

### Các lệnh chẩn đoán và mức ảnh hưởng

| Lệnh | Thông tin | Lưu ý |
|---|---|---|
| `jcmd 12345 GC.heap_info` | Tóm tắt heap | Tùy collector/JDK, không phải heap dump |
| `jstat -gcutil 12345 1000 5` | Mẫu GC/heap utilization mỗi 1 giây, 5 lần | Header/semantics phụ thuộc JDK/collector |
| `jcmd 12345 VM.metaspace` | Thống kê Metaspace HotSpot | Cần đúng JDK hỗ trợ command |
| `jcmd 12345 VM.classloader_stats` | Số class theo classloader | Không tự chứng minh classloader leak |
| `jcmd 12345 Thread.print -l` | Platform thread stack/lock info | Output lớn; có overhead khi rất nhiều threads |
| `jcmd 12345 JFR.start ...` | Recording thời gian và stack/event | Chọn settings/size/retention phù hợp |
| `jcmd 12345 GC.class_histogram` | Các class theo số instance/shallow bytes | Có thể gây GC/pause; kiểm tra impact |
| `jcmd 12345 GC.heap_dump <file>` | Full heap graph | Có thể gây pause lớn, file rất lớn và chứa secret |

Các lệnh đọc nhẹ **không có nghĩa bằng 0 overhead**. Không chạy `GC.heap_dump` theo timer giám sát 10 giây một lần hoặc trong incident mà không xác nhận disk, ảnh hưởng tới latency, quyền ghi và quy trình bảo vệ file.

### Ví dụ jstat -gcutil

~~~bash
jstat -gcutil 12345 1000 5
~~~

JDK HotSpot truyền thống có thể xuất các cột:

~~~text
 S0   S1    E     O      M    CCS    YGC   YGCT   FGC   FGCT    GCT
 ...
~~~

`E` là Eden utilization (%), `O` là Old utilization (%), `M` là Metaspace utilization theo capacity được report, `YGC`/`FGC` và `YGCT`/`FGCT` là những thống kê GC theo collector/JDK. Cột và ý nghĩa không hoàn toàn ổn định qua mọi collector/JDK; `-gcutil` không thay metric pause histogram, và một phép đọc 5 giây không đủ kết luận memory leak.

### Khi cần tìm retained objects

Heap dump là bằng chứng quan trọng nhưng nhạy cảm:

~~~bash
# CHỈ sau khi đã đánh giá impact, có quyền và ổ đĩa đủ lớn.
jcmd 12345 GC.heap_dump /secure-diagnostics/tomcat-heap.hprof
~~~

Phân tích bằng Eclipse Memory Analyzer (MAT) hoặc công cụ tương đương:

1. Xem histogram tìm `byte[]`, `String`, `HashMap`, session DTO hoặc cache lớn.
2. Xem Dominator Tree/retained heap để biết root nào giữ đối tượng.
3. Truy vết tới `HttpSession`/Manager, static fields, ThreadLocal, classloaders, listeners.
4. So sánh hai snapshot sau chu kỳ tải tương đương, tránh nhầm peak traffic thành leak.
5. Xóa hoặc lưu có giới hạn những bản dump theo chính sách bảo mật.

Shallow heap size và retained heap size khác nhau. Một object nhỏ có thể giữ một Map lớn qua references; một object trong cache dùng chung có thể vẫn sống khi xóa một session. Không chỉ dựa trên danh sách class histogram để ra quyết định.

### Phân tích thread dump

~~~bash
jcmd 12345 Thread.print -l
~~~

Trong thread dump, xem:

- Tên thread (`http-nio-8080-exec-*`, `tomcat-exec-*`, custom worker, scheduler).
- Stack trace lặp lại của nhiều request threads.
- `BLOCKED` trên một monitor, lock owner và lặp chờ.
- `WAITING` ở JDBC connection pool, socket I/O, Future.get, queue poll.
- Thread tự tạo bởi web application còn hoạt động sau redeploy.
- Tên thread từ thư viện không thuộc Tomcat, ví dụ Kafka/HTTP client/telemetry SDK.

Một snapshot chưa đủ cho mọi kết luận: chụp vài lần cách nhau phù hợp giúp thấy thread có tiến triển hay bị kẹt mãi ở một stack. Trong JDK dùng virtual threads, `Thread.print`/`ThreadMXBean` không thể thay thế hoàn toàn virtual-thread diagnostics; dùng công cụ JDK/JFR hỗ trợ virtual threads.

## 15. Thiết kế pipeline metric: JVM + Tomcat + OS/container

Một stack thường gặp:

~~~mermaid
flowchart TD
    A["Tomcat JVM"] --> B["JMX MXBeans + Catalina MBeans"]
    C["WAR application"] --> D["Micrometer binders / app metrics"]
    B --> E["JMX Exporter / monitoring agent"]
    D --> F["Micrometer Prometheus registry / exporter"]
    E --> G["Prometheus / OpenTelemetry Collector"]
    F --> G
    H["Node / cgroup / container exporter"] --> G
    G --> I["Dashboard: heap, GC, Metaspace, threads, Tomcat, latency"]
    I --> J["Alertmanager / on-call"]
~~~

Các thành phần trong sơ đồ là **những lựa chọn**, không bắt buộc cài tất cả. Spring Boot có thể đã expose một số metric Micrometer qua Actuator; một Tomcat standalone với nhiều WAR có thể dùng JMX exporter agent thay vì thêm library vào từng WAR. Quan trọng là **không nhân đôi metric** từ hai exporter rồi cộng sai số liệu.

### Chọn nguồn cho từng metric

| Metric cần có | Nguồn có thể dùng | Cảnh báo về semantics |
|---|---|---|
| Heap/non-heap memory pools | JMX MemoryMXBean/MemoryPoolMXBean, Micrometer JvmMemoryMetrics | Theo pool/area; metric max có thể undefined |
| GC events & pauses | JMX GarbageCollectorMXBean, Micrometer JvmGcMetrics, JFR/GC log | Counter/time khác pause histogram; kiểm tra collector |
| Metaspace/class count | JMX MemoryPool/ClassLoading, Micrometer ClassLoaderMetrics | Class unloading không xảy ra ngay mỗi redeploy |
| Platform threads | ThreadMXBean, Micrometer JvmThreadMetrics | Không tính virtual threads |
| Virtual threads | JFR và binder/JDK MXBean phù hợp | Phụ thuộc Java 21+/JDK và exporter |
| Tomcat worker busy/connections | Catalina JMX ThreadPool/Executor/GlobalRequestProcessor | Shared executor khác Connector local pool |
| CPU/RSS/cgroup limits | OS/container agent | Khác JVM heap; OOMKilled khác Java heap OOME |
| HTTP latency/errors | Tomcat Valve/app framework/tracing | Phải liên kết với GC và thời điểm lỗi |

### Đảm bảo nhãn và cardinality có kiểm soát

Nhãn hữu ích thường là:

~~~text
environment, cluster, service, instance, node, connector,
area, memory_pool, collector, gc_action, outcome
~~~

Tên chính xác phụ thuộc exporter. Không tạo một time series cho **mỗi session ID, request ID, thread ID hoặc user ID**, vì cardinality lớn sẽ làm hỏng chính hệ thống quan sát. Những định danh chi tiết phù hợp hơn với log hoặc trace có sampling và bảo vệ dữ liệu.

### Scrape interval và retention

- Dùng khoảng scrape phù hợp tốc độ thay đổi metric và mục tiêu SLO, ví dụ 15–30 giây cho nhiều gauge.
- GC pause p99 cần **histogram/event stream** đủ độ phân giải; scrape một gauge sau 30 giây có thể bỏ lỡ pause ngắn.
- Thread count, heap used và request rate nên dùng cùng label `instance` và timestamp.
- Theo dõi uptime/restarts để biết cumulative counters đã reset.
- Giám sát collector/exporter bị mất, không nhầm “không có metric” với “giá trị bằng 0”.
- Lưu xu hướng dài hạn để phát hiện slow leak sau nhiều ngày hoặc nhiều lần deploy.

## 16. Prometheus/Micrometer: biểu thức mẫu và cách tránh đọc sai

Micrometer cung cấp các binders như `JvmMemoryMetrics`, `JvmGcMetrics`, `ClassLoaderMetrics`, `JvmThreadMetrics`. Khi đi qua Prometheus registry, meter names có thể được chuyển thành tên theo convention (ví dụ `jvm_memory_used_bytes`). **Không mặc định mọi exporter dùng cùng tên, tag hoặc loại metric**; kiểm tra trực tiếp `/actuator/prometheus` (nếu được bật/bảo vệ) hoặc output exporter trên môi trường staging.

### Heap used theo node (nếu exporter có nhãn area)

~~~promql
sum by (instance) (jvm_memory_used_bytes{area="heap"})
~~~

### Heap utilization dựa trên pool max đã xác định

~~~promql
100 *
sum by (instance) (jvm_memory_used_bytes{area="heap"})
/
sum by (instance) (jvm_memory_max_bytes{area="heap"})
~~~

Biểu thức thứ hai chỉ có ý nghĩa nếu tất cả các pool được tính có `max` hợp lệ, numerator/denominator bao cùng tập pool, và series không bị double export. Với JVM/GC có pool max undefined, có thể tạo metric riêng từ `HeapMemoryUsage.max` ở cấp MemoryMXBean thay vì cộng max từng pool. **Đừng âm thầm loại bỏ pool có max không xác định nhưng vẫn giữ used của chúng trong tử số.**

### GC pause thời gian tích lũy theo rate

~~~promql
sum by (instance) (rate(jvm_gc_pause_seconds_sum[5m]))
~~~

Nếu meter `jvm_gc_pause_seconds` được export dưới dạng Prometheus timer/histogram với `_sum` và `_count`, lệnh trên xấp xỉ số giây pause được ghi nhận trên mỗi giây. Nó **không phải GC pause p99**. Khi có histogram buckets, có thể dùng `histogram_quantile` đúng với labels, buckets và số liệu cần đánh giá; nếu exporter không tạo buckets thì không thể dựng p99 đáng tin cậy chỉ từ `_sum`/`_count`.

### Platform thread count

~~~promql
jvm_threads_live_threads
~~~

Đây chỉ là metric nếu `JvmThreadMetrics` hoặc exporter tương đương đã expose. Với Java 21 virtual threads, phải bổ sung nguồn riêng; đừng dùng số này làm “tổng live virtual+platform threads”.

### Cách kiểm chứng dashboard

1. Lấy MBean/`jcmd` snapshot trên một JVM test.
2. So với metric exporter của cùng `instance`, nhớ rằng snapshot không đồng thời tuyệt đối.
3. Tạo request load ngắn và xác nhận các chuỗi heap, GC, Tomcat busy có phản ứng.
4. Restart JVM thử nghiệm để xác nhận counter reset được xử lý.
5. Chuyển từ một collector sang collector khác ở lab nếu có kế hoạch làm thật; kiểm tra pool names/metric labels.
6. Nếu dùng nhiều WAR chung JVM, nhớ rằng JVM metrics phản ánh **cả process**, không phải từng WAR.

## 17. Dashboard vận hành tối thiểu

Một dashboard JVM/Tomcat production không cần hàng trăm biểu đồ trước khi có giá trị. Bốn nhóm chính có thể bố trí:

| Khu vực dashboard | Biểu đồ tối thiểu | Đọc cùng |
|---|---|---|
| Memory | heap used/committed/max, old/live baseline, nonheap/Metaspace | process RSS, cgroup limit và OOM events |
| GC | event rate, time ratio, pause p95/p99/max, cause | request p95/p99 latency, CPU/throttle |
| Classes | Metaspace used/committed, loaded/unloaded classes | deploy/redeploy timeline, version |
| Threads | platform live/peak, Tomcat busy/max, thread states nếu có | RPS, DB pool wait, connection count |

Thêm **deployment annotations** lên cùng timeline. Một thay đổi tăng Metaspace, allocation rate hoặc thread count ngay sau rollout sẽ dễ nhận ra hơn nhiều nếu chart đánh dấu thời điểm deploy, restart và thay JVM flags.

### Dashboard không nên trộn node trước khi tìm nguyên nhân

Tổng heap của 20 JVM có thể vẫn bình thường trong khi một node bị tăng live set liên tục. Nên có:

- Tổng quan toàn service cho on-call.
- Drill-down theo `instance/pod` và `connector`.
- Bộ lọc theo bản phát hành/JDK/GC collector.
- Biểu đồ so sánh node tương đồng (same-size instances).
- Correlation với traffic, session count và DB latency.

Nếu thực hiện aggregation phải tránh cộng hai replica của cùng exporter hoặc cộng cùng một JVM do hai agent thu. Với GC pause histograms, phải dùng phép cộng buckets theo đúng nhãn rồi mới tính quantile; không tính trung bình các p99 đơn lẻ của các node.

## 18. Thiết kế alert theo xu hướng và SLO, không theo một số trần tùy tiện

Một rule kiểu “heap > 80% trong một phút” có thể báo giả khi trước GC, và có thể bỏ sót leak nếu heap baseline từ 30% lên 75% trong nhiều ngày. Một rule tốt cần biết **số đo, thời gian duy trì, mức tải và tác động đến dịch vụ**.

| Điều kiện | Mức ưu tiên gợi ý | Cần xác minh |
|---|---|---|
| Heap live/after-GC tăng bền vững qua nhiều giờ | Điều tra sớm | Cache warm-up hay giữ objects bất thường? |
| Heap gần max + GC thu hồi ít + error tăng | Khẩn cấp | OOME sắp xảy ra, phân tích live set/GC logs |
| GC pause p99 vượt SLO hoặc full GC kéo dài | Cao | Request latency, collector cause, CPU throttling |
| Metaspace tăng sau mỗi redeploy, không hạ | Điều tra | Classloader leak, dynamic proxies |
| Metaspace chạm giới hạn cấu hình + OOME | Khẩn cấp | MaxMetaspaceSize và classloader roots |
| JVM thread live tăng không trở về baseline | Điều tra | Executor leak, ThreadLocal, scheduler |
| `currentThreadsBusy/maxThreads` cao lâu + request queue tăng | Cao | DB pool wait, slow dependencies, servlet blocking |
| Process RSS/cgroup gần limit dù heap còn thấp | Cao | Native/direct memory/stack/Metaspace |
| Restart/OOMKilled hoặc mất metric JVM | Khẩn cấp theo SLO | Crash, node/pod evictions, collector failure |

Các mức trên là **ưu tiên tương đối**, không phải ngưỡng phải dùng chung. Nên xây:

- Warning về xu hướng giảm headroom trước khi có lỗi.
- Critical về tác động người dùng và nguy cơ ngừng phục vụ.
- Alert trên **tỷ lệ và tốc độ tăng**, không chỉ một số tuyệt đối.
- Alert suppression/deploy annotations đúng quy trình, tránh che sự cố khi rollout lỗi.
- Kiểm tra hiệu quả alert trong load test và postmortem.

### Ví dụ không nên báo động

Một node có heap used từ 55% lên 85% trong 30 giây, sau young GC giảm còn 52%, p99 latency bình thường và RSS an toàn. Nếu biểu đồ GC cho thấy chu kỳ này lặp ổn định, cảnh báo “heap >80% tức thì” có thể chỉ gây nhiễu.

### Ví dụ cần hành động

Heap used sau GC tăng từ 45% lên 75% trong ba giờ, old/live pool tăng, số session không đổi, GC pause p99 và request latency cùng tăng. Đây là dấu hiệu cần điều tra object retention, không chỉ nâng `-Xmx`.

## 19. Bốn tình huống chẩn đoán thường gặp

### Tình huống A — Heap tăng cùng số HTTP sessions

Biểu đồ:

~~~text
activeSessions             ↑ ↑ ↑
heap used-after-GC         ↑ ↑ ↑
Metaspace                  ổn định
platform threads           ổn định
GC pause                   tăng dần
HTTP latency p99           tăng dần
~~~

Giả thuyết hợp lý: mỗi session giữ một object graph có kích thước đáng kể hoặc timeout quá dài. Những câu cần trả lời:

1. Có thay đổi traffic/login rate không?
2. Có endpoint public vô tình tạo `HttpSession` bằng `getSession()` thay vì `getSession(false)` không?
3. Có attribute giữ file upload, ảnh, danh sách sản phẩm, Hibernate entity hoặc cache per-user không?
4. Session timeout và số session hết hạn có phù hợp workload?
5. Các session đã logout có còn bị reference từ nơi khác giữ không?

**Kiểm tra:** ghép Manager `activeSessions`, `sessionCounter`, `expiredSessions` với old/live heap, thử load test có login/logout/idle timeout; nếu cần, dùng MAT tìm retained graph dưới `StandardManager`. Không đổ lỗi ngay cho GC thuật toán khi phần dữ liệu ứng dụng cần giữ đã vượt capacity.

### Tình huống B — Metaspace tăng sau mỗi lần redeploy

Biểu đồ:

~~~text
deployment count        1       2       3       4
Metaspace used          150M    170M    208M    244M
Loaded classes          17k     19k     23k     27k
heap-after-GC           gần ổn định
~~~

Giả thuyết: classloaders cũ không unload được hoặc framework tạo class/proxy động tăng liên tục. Kiểm tra `jcmd VM.classloader_stats`, heap dump path to GC roots, ThreadLocal, executor/listener chưa shutdown, JDBC driver và logging bridge sau redeploy.

**Không** kết luận chỉ vì một lần tăng ngay sau deploy; framework startup có thể warm-up JIT/dynamic proxies/cache hợp lệ. Cần thấy nhiều lần lặp và classloader cũ còn tồn tại sau giai đoạn ổn định.

### Tình huống C — HTTP chậm, threads bận, CPU thấp

Biểu đồ:

~~~text
Tomcat currentThreadsBusy       195 / 200
HTTP p99                        7.8s
DB connection pool active       30 / 30
DB pool pending                 180
JVM platform ThreadCount        270
Heap / GC                       bình thường
CPU                             30%
~~~

Khả năng cao request đang chờ DB pool, query hoặc remote dependency. Lấy thread dumps ở một vài thời điểm và đối chiếu JDBC pool metrics/SQL latency/tracing.

Tăng `maxThreads` có thể làm queue dài hơn, tăng số request dồn vào database và khiến timeout nhiều hơn. Khắc phục thường ở đường chờ và backpressure: tối ưu query, timeout, pool sizing, giảm concurrency, circuit breaker hoặc caching hợp lý.

### Tình huống D — Pod OOMKilled dù heap chỉ 55%

Thông tin giả định:

~~~text
Container memory limit          4 GiB
Heap max (-Xmx)                 3 GiB
Heap used                       1.65 GiB  (55% Xmx)
Process/cgroup memory           gần 4 GiB
Platform threads               1.700
Metaspace committed             450 MiB
Direct buffers / native        chưa đo
Termination reason             OOMKilled
~~~

Không thể gọi đây là “heap memory leak” chỉ vì pod bị kill. Cần đo:

- RSS và cgroup memory usage/breakdown, container limit, kernel OOM events.
- Native thread count/stacks, direct/mapped buffers, Metaspace, Code Cache.
- JVM Native Memory Tracking nếu **được bật từ startup**.
- File/memory mappings và native library allocations (NMT không phải lúc nào bao phủ mọi allocation).
- Thời điểm cgroup memory spike so với connection count, request rate, redeploy và upload.

Nếu có bằng chứng native memory chiếm nhiều, giảm `-Xmx` chỉ là một cách tạo headroom, không phải sửa gốc. Có thể cần sửa direct-buffer leak, thread explosion hoặc chính sách container sizing.

## 20. JVM memory sizing và headroom trong container

Một cách lập ngân sách gần đúng:

\[
\text{Process memory budget}
\approx
\text{Heap committed} + \text{Metaspace}
+ \text{Code cache} + \text{Thread stacks}
+ \text{Direct/native allocations} + \text{Other overhead}
\]

Đây là **công thức khái niệm**. Một số phép đo native/committed/virtual memory có phần chồng nhau hoặc chưa thực sự resident; không cộng máy móc các giá trị từ mọi nguồn rồi gọi đó là chính xác RSS. Mục tiêu là không quên những vùng ngoài heap khi chọn container memory limit.

### Ví dụ sizing giả định

Giả sử Tomcat chạy trong cgroup memory limit 6 GiB, thiết kế đề xuất:

| Thành phần | Ngân sách tạm tính |
|---|---:|
| Java heap max | 4 GiB |
| Metaspace + class metadata | 350 MiB |
| Code cache và JVM internals | 300 MiB |
| Native stacks, direct buffers, TLS/network | 700 MiB |
| Phần dự phòng/dao động/độ lệch đo | khoảng 650 MiB |

Các số này chỉ để minh họa cách lập **budget**; không phải “công thức Tomcat 6 GiB chuẩn”. Heap committed có thể nhỏ hơn max, còn native/RSS phụ thuộc GC, JDK, số thread, NIO buffers, workloads và container accounting. Cần đo trên staging giống production và dùng high-water mark thực tế.

### Ba yếu tố thay đổi sau deploy

1. **Phiên bản WAR và thư viện**: nhiều class hơn, cache lớn hơn hoặc mã hóa JSON khác có thể tăng Metaspace/heap.
2. **Cấu hình Tomcat/Connector**: `maxThreads`, `maxConnections`, Executor, HTTP/2/TLS, session manager và queue ảnh hưởng memory.
3. **JDK/GC algorithm**: allocation behavior, GC structures, class unloading, native memory, pool names và metric semantics có thể thay.

Vì vậy, tuning `-Xmx`, `MaxMetaspaceSize` hay `maxThreads` phải đi cùng load test và giới hạn container. Không áp một tỷ lệ `Xmx = 80%` memory limit cho mọi loại ứng dụng; heap-heavy service và connection-heavy service có nhu cầu native khác nhau.

## 21. Runbook khi JVM/Tomcat suy giảm hiệu năng

### 21.1 Triage trong những phút đầu

1. **Xác định phạm vi:** một pod, một Tomcat instance, một Context, cả cluster hay một dependency?
2. **Nhìn triệu chứng người dùng:** HTTP latency, error rate, timeout, throughput, SLO và health.
3. **Chụp metric nhẹ:** heap used/committed/max, Metaspace, GC pauses, threads, connector busy, RSS/cgroup, CPU, restart count.
4. **So với thay đổi gần đây:** deploy WAR, JVM flags, traffic, DB latency, session TTL, load balancer routing.
5. **Chỉ định PID/instance chính xác** để thu thập log/diagnostic; tránh dùng lệnh trên JVM nhầm.
6. **Bảo toàn bằng chứng:** xuất chart, relevant GC log, access logs, JVM flags và sample timeline.
7. **Bảo vệ dịch vụ:** rate-limit, drain node, giảm workload hoặc rollback khi phù hợp; không tăng thread/heap một cách mù quáng.

### 21.2 Nhánh heap/GC

Nếu heap gần max và GC thường xuyên:

- Kiểm tra GC log: pause duration, cause, heap before/after, allocation stalls.
- Xác minh live set tăng hay chỉ heap răng cưa thông thường.
- Đối chiếu active sessions, caches, HTTP payload sizes, broker consumers.
- Nếu có thể, lấy heap histogram/heap dump dưới sự giám sát và phân tích retained graph.
- Kiểm tra memory leak từ `ThreadLocal`, session, static cache, classloader hoặc dữ liệu user chưa cleanup.
- Áp thay đổi có kiểm soát: giảm nguồn allocation/retention, cache bounds, session timeout, batching hoặc heap sizing theo kết quả load test.

**Không dùng `System.gc()`, `jcmd GC.run` hoặc ép full GC liên tục làm giải pháp production.** Explicit GC có thể gây pause đáng kể và làm che triệu chứng; chỉ sử dụng khi được phê duyệt và hiểu Collector/flags cụ thể.

### 21.3 Nhánh Metaspace

Nếu `Metaspace used` tăng liên tục:

- Kiểm tra `ClassLoadingMXBean` và deployment timeline.
- Dùng `VM.classloader_stats`/`VM.metaspace` để xem classloaders và vùng metadata.
- Kiểm tra thread/executor/listener/driver/resource cleanup sau WAR redeploy.
- Nếu `OutOfMemoryError: Metaspace`, đánh giá `MaxMetaspaceSize` và số class thật cần dùng.
- Khi nghi ngờ compromise, bảo vệ heap/JFR dump như bằng chứng và xác minh artifact hash trước khi cleanup.

Nếu cần khôi phục nhanh, rolling restart node sạch có thể tạm giải phóng classloader cũ, nhưng phải có kế hoạch sửa gốc và test redeploy nhiều chu kỳ.

### 21.4 Nhánh threads/executor

Nếu JVM `ThreadCount` tăng hoặc Tomcat `currentThreadsBusy` chạm giới hạn:

- Lấy vài thread dumps để tìm stuck stacks, locks, DB wait, network timeouts.
- Phân biệt platform vs virtual threads và shared Executor vs Connector local pool.
- Xem connection pool size, pending queue, HTTP request arrival rate và executor rejection.
- Tìm scheduler/executor do WAR tự tạo không shutdown.
- Không dừng/kill thread bằng API nguy hiểm; sửa lifecycle và cancellation cooperatively.
- Nếu deadlock được xác nhận, xác định lock order/object owners rồi sửa code; rolling restart chỉ là biện pháp giảm thiểu tạm thời.

### 21.5 Nhánh native/container OOM

Nếu container OOMKilled nhưng heap thấp:

- Xem cgroup memory events và process RSS, không chỉ JMX heap.
- Kiểm tra native thread count, `-Xss`/thread stack usage, direct buffers, Metaspace, Code Cache, native library allocations.
- Kiểm tra JFR/GC logs và Native Memory Tracking nếu đã bật.
- Cân nhắc giảm concurrency/buffer memory hoặc tăng container headroom sau khi có bằng chứng.
- Đừng chỉ mở rộng `-Xmx` vì có thể khiến native OOM xảy ra sớm hơn.

## 22. Native Memory Tracking và những giới hạn

HotSpot có **Native Memory Tracking (NMT)** để quan sát các nhóm native allocations được JVM theo dõi. NMT thường cần bật từ khi JVM start:

~~~text
-XX:NativeMemoryTracking=summary
~~~

Sau đó có thể dùng:

~~~bash
# Chỉ thực hiện nếu đã bật NMT và có quyền attach.
jcmd 12345 VM.native_memory summary
~~~

NMT giúp thấy các hạng mục như Java Heap, Class, Thread, Code, GC, Compiler và Internal theo implementation. Nhưng:

- NMT có overhead; chọn `summary`/`detail` theo chính sách production.
- NMT không phải profiler bao quát **mọi native allocation của ứng dụng/thư viện bên ngoài JVM**.
- Reserved, committed và resident bytes không đồng nghĩa.
- Các nhóm và tên thay đổi theo JDK.
- Không thể mặc nhiên bật NMT trên JVM đang chạy chỉ bằng gọi `jcmd` nếu chưa có instrumentation tương ứng từ startup.

Khi NMT không đầy đủ, phối hợp công cụ OS/container, JFR, native allocator profiling được phê duyệt và JVM flags. Không kết luận “native memory leak” chỉ từ chênh lệch RSS và NMT mà không xem page cache, memory mappings, allocator arenas và thời điểm đo.

## 23. Bảo vệ endpoint metrics và công cụ chẩn đoán

Monitoring không nên trở thành một cổng tấn công mới. JMX có thể expose **cả thao tác quản trị**, không chỉ chỉ số read-only; Tomcat Manager/JMX Proxy còn có các quyền nhạy cảm trên web application.

- Không bật JMX remote không xác thực hoặc bind công khai ra Internet.
- Dùng local JMX khi phù hợp; nếu remote, dùng TLS, authentication, network ACL và nguyên tắc least privilege.
- Tách account monitor chỉ đọc khỏi account có quyền quản trị MBean.
- Không expose `/actuator/prometheus` hoặc exporter endpoint cho Internet nếu chưa có policy/network protection.
- Kiểm soát nhãn metric: không để username, session ID, bearer token, raw URL query hoặc personal data thành labels.
- Bảo vệ quyền đọc các file `.hprof`, `.jfr`, GC logs, thread dumps và diagnostic artifacts.
- Theo dõi việc scrape bị mất hoặc exporter/collector restart, không coi missing series là giá trị `0`.
- Giới hạn tần suất chẩn đoán nặng, rate-limit và audit các thao tác JMX/`jcmd` được phép.

### Phân biệt monitor và điều khiển

`MemoryMXBean.gc()` là một operation có thể yêu cầu explicit GC. Một tài khoản JMX có quyền invoke operation không còn là “chỉ xem metric” theo nghĩa thông thường. Nếu giám sát qua JMX remote, phải bảo vệ authorization và không xây exporter có khả năng gọi các operation quản trị không cần thiết.

Nếu mở ứng dụng Manager chỉ để đọc server status, chỉ cấp đúng `manager-status` theo chính sách và hạn chế mạng. Không cấp `manager-script`, `manager-jmx` hoặc quyền deploy cho account scrape.

## 24. Bài thực hành: xác nhận heap, GC, Metaspace và thread metrics

Thực hành trên **staging/lab**, không chạy các thao tác tạo tải hoặc chẩn đoán nặng trên production nếu chưa phê duyệt.

### Chuẩn bị

- Một Tomcat 11 test chạy trên HotSpot/OpenJDK 17+.
- Một WAR có endpoint đơn giản và mô phỏng allocation/concurrency an toàn.
- Quyền truy cập local JMX/JConsole hoặc JMC, không cần mở JMX remote công khai.
- JDK tools (`jcmd`, `jstat`), logging path và dashboard/metrics exporter nếu có.
- Một bản baseline gồm JDK version, GC flags, `-Xmx`, `MaxMetaspaceSize`, Connector/Executor config.

### Lab A — Heap và GC

1. Ghi lại `HeapMemoryUsage` used/committed/max và tên tất cả memory pools.
2. Ghi GC count/time và nếu có, GC pause histogram.
3. Tạo workload với RPS thấp rồi tăng dần trong một phạm vi an toàn.
4. So sánh heap used, GC frequency, allocation rate và request latency.
5. Ngừng tải, quan sát heap sau GC và thời gian quay về baseline.
6. Không ép `System.gc()` để làm sạch chart; cần hiểu hành vi collector tự nhiên.

Kỳ vọng: heap thường không phải đường thẳng; hình răng cưa là bình thường. Một spike không đủ để kết luận leak.

### Lab B — Metaspace và redeploy

1. Ghi `Metaspace used/committed` và `LoadedClassCount`.
2. Deploy một WAR đã kiểm soát, đợi warm-up rồi đo lại.
3. Redeploy theo chu kỳ có khoảng nghỉ và đo `VM.classloader_stats`.
4. Ghi nhận số classloader còn tồn tại và sự thay đổi qua các chu kỳ.
5. Nếu chỉ số tăng không trở về, điều tra executor, listener, ThreadLocal và references; tránh vội xóa file hoặc tăng trần.

Kỳ vọng: một số thay đổi ban đầu là bình thường; khi ứng dụng/traffic đã ổn định, classloaders cũ không nên tích lũy vô hạn.

### Lab C — Threads và Connector

1. Ghi platform ThreadCount/PeakThreadCount cùng `currentThreadsBusy` của Tomcat.
2. Tạo workload có đủ concurrency, không vượt sức chịu tải staging.
3. Quan sát thread count khi idle, khi đang tải và sau khi ngừng tải.
4. Thử một dependency giả có latency cao để thấy `currentThreadsBusy` tăng.
5. Thu thread dump và xác định thread đang chờ I/O/lock.
6. Nếu dùng JDK 21 virtual executor, ghi chú rằng ThreadMXBean không đếm virtual threads; dùng JFR/JDK virtual-thread diagnostics.

Kỳ vọng: live thread count không nhất thiết bằng số connection mở, đặc biệt với NIO/keep-alive/Servlet async.

### Lab D — Dashboard và alert

1. Xác minh exporter metrics khớp khoảng gần với JMX snapshots.
2. Tạo Prometheus queries cho heap, GC pause, Metaspace và platform threads từ series thực tế.
3. Vẽ trên cùng timeline request rate, latency p99 và deploy annotations.
4. Khởi động lại staging JVM, xác minh counters không trở thành delta âm.
5. Giả lập alert heap peak ngắn và sustained post-GC growth để kiểm tra false positives.
6. Ghi rõ nguồn đo, đơn vị, nhãn, SLO và runbook được mở từ alert.

## 25. Checklist giám sát JVM cho Tomcat production

- [ ] Xác định đúng JDK/JVM, collector, `-Xms`/`-Xmx`, `MaxMetaspaceSize` và launcher thực tế.
- [ ] Theo dõi heap `used`, `committed`, `max` bằng byte, không chia khi `max=-1`.
- [ ] Có breakdown memory pools phù hợp GC đang dùng, không hardcode G1 cho mọi collector.
- [ ] Có baseline old/live heap sau GC hoặc xấp xỉ được ghi chú rõ.
- [ ] Theo dõi GC count/time, pause duration p95/p99/max và GC causes khi khả dụng.
- [ ] Không diễn giải collectionTime như chính xác tổng STW pause/CPU.
- [ ] Có GC logging hoặc JFR được cấu hình có retention và giới hạn overhead.
- [ ] Theo dõi Metaspace used/committed, class loading/unloading và redeploy timeline.
- [ ] Có phương pháp kiểm tra classloader leak sau redeploy, không chỉ tăng `MaxMetaspaceSize`.
- [ ] Theo dõi platform threads live/peak/started/daemon và trạng thái/lock khi có incident.
- [ ] Khi dùng Java 21 virtual threads, có nguồn quan sát riêng, không dựa vào ThreadMXBean.
- [ ] So sánh JVM ThreadCount với Tomcat `currentThreadsBusy`/`maxThreads` và request queue.
- [ ] Có metric DB pool, external latency và request p95/p99 để tìm bottleneck thật.
- [ ] Theo dõi process RSS, cgroup memory limit và OOMKilled ngoài JMX heap.
- [ ] Có baseline native memory/threads/direct buffers và NMT nếu phù hợp.
- [ ] Chọn metric exporter và labels có chủ đích, không double count nhiều nguồn.
- [ ] Prometheus counters xử lý JVM restart/reset và missing series.
- [ ] Dashboard drill-down theo instance/pod, connector, JDK, GC, release.
- [ ] Alert gắn với SLO, thời gian kéo dài và xu hướng; không chỉ một ngưỡng heap tức thì.
- [ ] JMX/exporter endpoints, `.hprof`/`.jfr`/logs được bảo vệ khỏi truy cập không phép.
- [ ] Có runbook cho heap pressure, GC pause, Metaspace leak, thread saturation và native OOM.
- [ ] Đã test startup/restart, load spike, redeploy, exporter fail và incident drill trên staging.

## Kết luận

Giám sát JVM của Tomcat cần nhìn **bốn nhóm liên kết**: heap phản ánh dữ liệu Java đang được giữ, GC cho biết chi phí dọn bộ nhớ và pause, Metaspace phản ánh class metadata/classloader lifecycle, còn thread metrics mô tả một phần concurrency và blocking. Các giá trị như `heap used`, `collectionTime`, `ThreadCount` hay `Metaspace committed` đều có ý nghĩa cụ thể, nhưng **không tự kết luận server khỏe hay bệnh** nếu thiếu thời gian, collector, workload và request latency.

Một hệ thống quan sát đáng tin cậy kết hợp JVM MXBeans, Tomcat Connector/Executor metrics, JFR/GC log, OS/container memory, application request metrics và deployment timeline. Người vận hành cần hiểu sự khác nhau giữa heap với RSS, giữa GC cumulative time và pause p99, giữa platform threads với virtual threads, giữa total JVM threads và busy Tomcat workers. Cuối cùng, hãy dùng dashboard để phát hiện **xu hướng**, alerts để bảo vệ SLO, và thu thập diagnostic có kiểm soát để tìm **nguyên nhân gốc** trước khi thay `-Xmx`, GC collector hoặc `maxThreads`.

## Tài liệu tham khảo

- [Apache Tomcat 11 — Monitoring and Managing Tomcat](https://tomcat.apache.org/tomcat-11.0-doc/monitoring.html)
- [Apache Tomcat 11 — Manager App: Server Status](https://tomcat.apache.org/tomcat-11.0-doc/manager-howto.html)
- [Apache Tomcat 11 — The Executor (thread pool)](https://tomcat.apache.org/tomcat-11.0-doc/config/executor.html)
- [Apache Tomcat 11 — HTTP Connector](https://tomcat.apache.org/tomcat-11.0-doc/config/http.html)
- [Apache Tomcat 11 — Security Considerations](https://tomcat.apache.org/tomcat-11.0-doc/security-howto.html)
- [Java SE 17 — MemoryMXBean API](https://docs.oracle.com/en/java/javase/17/docs/api/java.management/java/lang/management/MemoryMXBean.html)
- [Java SE 17 — MemoryUsage API](https://docs.oracle.com/en/java/javase/17/docs/api/java.management/java/lang/management/MemoryUsage.html)
- [Java SE 17 — GarbageCollectorMXBean API](https://docs.oracle.com/en/java/javase/17/docs/api/java.management/java/lang/management/GarbageCollectorMXBean.html)
- [Java SE 21 — ThreadMXBean API và virtual-thread limitations](https://docs.oracle.com/en/java/javase/21/docs/api/java.management/java/lang/management/ThreadMXBean.html)
- [Java SE 17 — jcmd Command](https://docs.oracle.com/en/java/javase/17/docs/specs/man/jcmd.html)
- [Java SE 17 — jstat Command](https://docs.oracle.com/en/java/javase/17/docs/specs/man/jstat.html)
- [Java SE 17 — java Command và Unified JVM Logging](https://docs.oracle.com/en/java/javase/17/docs/specs/man/java.html)
- [Micrometer — JVM Metrics](https://docs.micrometer.io/micrometer/reference/reference/jvm.html)
- [Eclipse Memory Analyzer (MAT)](https://eclipse.dev/mat/)
