# Theo dõi tập dữ liệu sống sau GC qua nhiều chu kỳ tải

Một dấu hiệu quan trọng của memory leak là lượng heap còn được giữ sau các đợt garbage collection tăng dần theo thời gian. Khi ứng dụng tạo object trong một chu kỳ tải, heap usage thường tăng. Sau GC, nhiều object tạm thời được thu hồi và mức sử dụng heap giảm. Phần còn lại sau collection phản ánh gần đúng tập object vẫn đang được giữ tại thời điểm đó. Nếu mức nền này tăng sau mỗi chu kỳ tải tương đương và không trở về plateau, cần điều tra retention.

Không thể kết luận leak chỉ từ một lần heap usage tăng hoặc một lần GC không làm heap giảm nhiều. Collector khác nhau có các pha thu gom khác nhau; young collection, mixed collection, concurrent cycle và full GC không tạo ra các snapshot có cùng ý nghĩa. Workload, cache warming, class loading, thread creation và dữ liệu nghiệp vụ cũng có thể làm live set tăng hợp lệ.

Phương pháp đáng tin cậy là đo sau các collection có thể so sánh, lặp lại cùng workload, ghi nhận GC phase và chuẩn hóa theo lượng công việc. Theo dõi cả xu hướng post-GC heap, số object, allocation, cache/queue metrics và native memory để phân biệt leak với tăng trưởng hợp lệ hoặc áp lực ngoài Java heap.

Bài học thuộc chương **Phân tích rò rỉ nhớ** của module RUNTIME_JVM_RUNTIME. Nội dung tập trung vào thiết kế phép đo tập dữ liệu sống sau GC qua nhiều chu kỳ tải, đọc GC logs, dùng JMX/JFR/jcmd và diễn giải plateau, slope cùng các giới hạn của phép đo.

## 1. Tập dữ liệu sống sau GC là gì?

### 1.1 Heap usage trước và sau collection

Trong một chu kỳ tải, ứng dụng có thể tạo nhiều object:

~~~text
Heap used
   ^
   |            allocation burst
   |          /^^^^^^^^^^^^^^^^\
   |         /                  \
   |________/                    \____
   |                                 \___ post-GC level
   +----------------------------------------> time
~~~

Heap usage thường tăng khi allocation diễn ra. Sau collection, object không còn reachable có thể được thu hồi và heap used giảm. Phần heap còn dùng sau một collection phù hợp được gọi trong bài học này là **post-GC live-set level** hoặc **mức nền sau GC**.

Đây là một chỉ báo thực nghiệm về lượng object đang được giữ, không phải một con số độc lập với collector. Kết quả phụ thuộc loại collection, thời điểm lấy mẫu, class unloading, reference processing, humongous objects và các chi tiết implementation.

### 1.2 Live set, retained heap và heap committed

Ba khái niệm cần phân biệt:

| Khái niệm | Ý nghĩa |
|---|---|
| Post-GC live-set level | Heap used quan sát được sau một collection/pha collection cụ thể. |
| Retained heap | Bộ nhớ có thể trở nên unreachable nếu một object/dominator bị loại khỏi graph, theo semantics của heap analyzer. |
| Committed heap | Vùng heap JVM đã commit để sử dụng; không đồng nghĩa với lượng object đang sống. |

Post-GC live-set level là số liệu theo thời gian của toàn heap. Retained heap là phép phân tích object graph để tìm object giữ bộ nhớ. Committed heap và RSS mô tả các khía cạnh cấp phát bộ nhớ khác.

### 1.3 Không phải mọi GC đều tạo cùng một điểm đo

Young GC chủ yếu thu gom young generation. Một object ở old generation có thể vẫn chiếm heap dù không còn được ứng dụng giữ, cho tới khi collector thu gom vùng đó. Với collector concurrent, việc đánh dấu và thu hồi có thể diễn ra qua nhiều pha.

Vì vậy, không lấy heap used sau một young GC rồi so trực tiếp với heap used sau một full GC để kết luận xu hướng live set. Ghi rõ loại collection và chỉ so các mốc có semantics tương đương.

## 2. Vì sao cần theo dõi qua nhiều chu kỳ tải?

### 2.1 Một snapshot không cho biết xu hướng

Một snapshot chỉ cho biết trạng thái tại một thời điểm. Nó không cho biết:

- Heap nền có tăng qua các chu kỳ hay không.
- Object tăng là tạm thời hay được giữ lâu dài.
- Tăng trưởng có tỷ lệ với request volume hay không.
- Cache đang warm-up hay đã vượt capacity.
- Sau khi traffic dừng, object có được thu hồi hay không.

Theo dõi nhiều chu kỳ giúp quan sát mức nền, tốc độ tăng và khả năng đạt plateau.

### 2.2 Ba dạng xu hướng thường gặp

~~~text
Post-GC used
  ^
  |                    /---- Leak-like growth
  |                ___/
  |           ____/          /---- Plateau after warm-up
  |      ____/          ____/
  |_____/         _____/       \___ Temporary churn
  +------------------------------------> load cycles
~~~

- **Plateau:** mức nền tăng lúc đầu rồi ổn định. Có thể là cache warming hoặc cấu trúc dữ liệu đạt trạng thái ổn định.
- **Tăng tuyến tính:** mức nền tiếp tục tăng theo chu kỳ hoặc request volume. Có thể là retention không giới hạn hoặc leak.
- **Churn:** heap trước GC tăng mạnh nhưng mức sau GC trở lại gần baseline. Vấn đề có thể nằm ở allocation rate/GC pressure thay vì retained objects.

Đây là các mẫu định hướng. Cần workload và GC phase tương đương trước khi diễn giải.

### 2.3 Tăng trưởng hợp lệ vẫn có thể làm live set tăng

Live set có thể tăng hợp lệ khi:

- Cache được warm-up và dần lấp đầy trong giới hạn.
- Ứng dụng nạp thêm class hoặc plugin.
- Connection pool hoặc thread pool mở rộng tới mức ổn định.
- Workload có cardinality dữ liệu lớn hơn.
- Batch job đang giữ kết quả cho tới khi hoàn tất.
- Session hoặc dữ liệu nghiệp vụ còn trong thời hạn hợp lệ.

Muốn gọi là leak, cần chứng minh object không còn cần thiết theo lifecycle nhưng vẫn được giữ, hoặc một cấu trúc tăng không có giới hạn/eviction như thiết kế mong muốn.

## 3. Thiết kế phép đo có thể so sánh

### 3.1 Thiết lập baseline

Trước khi chạy tải:

1. Ghi JDK vendor/version, collector và heap flags.
2. Ghi heap max, committed heap và container memory limit.
3. Khởi động ứng dụng với cấu hình cố định.
4. Hoàn tất warm-up đã định nghĩa.
5. Chờ GC/traffic ổn định.
6. Ghi post-GC baseline cùng thời điểm, uptime và loại collection.

Không lấy baseline ngay sau startup nếu các class, cache, connection pool và JIT vẫn đang warm-up, trừ khi mục tiêu chính là đo startup retention.

### 3.2 Lặp lại cùng một chu kỳ tải

Một chu kỳ kiểm thử có thể gồm:

1. Gửi một lượng request cố định với concurrency cố định.
2. Giữ workload trong khoảng thời gian đã chọn.
3. Dừng hoặc giảm traffic theo cùng một quy tắc.
4. Chờ collection tự nhiên có thể so sánh xảy ra.
5. Ghi heap used sau collection và loại GC.
6. Ghi request count, cache size, queue depth và thread count.
7. Lặp lại cùng chu kỳ nhiều lần.

Không dùng một chu kỳ 10.000 request để so với chu kỳ 100.000 request mà không chuẩn hóa theo lượng công việc.

### 3.3 Kiểm soát các biến

Giữ ổn định hoặc ghi nhận:

- Request rate, tổng request và concurrency.
- Payload size, dữ liệu đầu vào và phân bố key.
- Cache capacity, TTL và eviction policy.
- Queue depth, consumer rate và retry behavior.
- Thread/connection pool size.
- Feature flags và cấu hình ứng dụng.
- JDK, GC, heap flags và container limits.
- Warm-up, thời gian idle và thời điểm chụp.

Nếu một biến thay đổi, cần giải thích ảnh hưởng trước khi so sánh mức nền.

### 3.4 Chuẩn hóa theo workload

Khi số request giữa các lần chạy khác nhau, có thể tính delta post-GC heap trên mỗi request:

**Bytes per request = (post-GC heap sau - baseline post-GC heap) / số request đã xử lý**

Đây là chỉ số so sánh gần đúng, không phải kích thước object của một request. Nếu workload có nhiều loại request, nên chuẩn hóa theo loại hoặc theo đơn vị nghiệp vụ phù hợp.

### 3.5 Đo cả khi tải dừng

Sau chu kỳ tải cuối, giữ ứng dụng idle trong một khoảng thời gian đã định và tiếp tục ghi:

- Heap used sau các collection tự nhiên.
- Old-generation/tenured occupancy nếu collector công bố.
- Cache/queue/session counts.
- Số thread và class loader.

Nếu mức nền giảm sau idle/GC, object có thể có lifecycle hữu hạn. Nếu không giảm, cần xác định chúng còn reachable vì lý do gì. Không ép full GC liên tục chỉ để làm đường biểu đồ đẹp hơn.

## 4. Đọc post-GC level theo collector

### 4.1 Generational collectors

Với collector phân thế hệ, young GC thu gom young generation và có thể promote object sống lâu sang old generation. Heap used sau young GC vì vậy không đại diện toàn bộ live set của heap.

Để quan sát xu hướng old/live occupancy:

- Ghi loại collection.
- Theo dõi old generation sau mixed/old/full collections nếu collector cung cấp.
- So sánh sau những pha thu gom tương đương.
- Xem promotion rate và allocation rate cùng lúc.

### 4.2 G1

G1 thu gom theo region. Young-only collection xử lý các young regions; mixed collection còn thu gom một tập old regions. Mức heap used sau young-only và mixed collection có thể khác đáng kể.

Khi đọc G1:

- Phân biệt young, mixed và Full GC.
- Theo dõi heap occupancy trước/sau collection trong GC logs.
- Xem old regions, humongous regions và concurrent marking.
- Không lấy một young pause làm mốc duy nhất cho toàn bộ live set.

### 4.3 Collectors concurrent

Một số collector thực hiện marking hoặc reclaim đồng thời với ứng dụng. Mức heap used quan sát ngay sau một pha chưa chắc đã phản ánh trạng thái ổn định sau khi chu kỳ hoàn tất.

Hãy xác định event/phase nào đánh dấu collection cycle đã hoàn tất theo collector đang dùng. So sánh cùng điểm trong chu kỳ và ghi nhận thời gian giữa các pha.

### 4.4 Full GC

Full GC thường là một điểm tham chiếu hữu ích để quan sát phần heap còn được giữ sau một collection sâu, nhưng có thể gây pause dài và thay đổi trạng thái ứng dụng. Nó không phải công cụ đo định kỳ miễn phí.

Chỉ cân nhắc explicit full GC trong môi trường thử nghiệm hoặc quy trình điều tra đã đánh giá impact. Không gọi System.gc() hay jcmd GC.run liên tục trong production để tạo số liệu post-GC.

## 5. Thu thập dữ liệu bằng unified GC logging

### 5.1 Bật GC logs

Trên JDK hiện đại dùng unified logging:

~~~bash
java -Xlog:gc*:file=/var/log/app/gc.log:time,uptime,level,tags:filecount=5,filesize=20M -jar service.jar
~~~

Ví dụ bật nhóm GC events, ghi timestamp/uptime/level/tags và xoay vòng file. Cú pháp tag và mức log có thể thay đổi theo JDK; kiểm tra java -Xlog:help và thử trên đúng runtime.

Nếu chỉ cần log tổng quát:

~~~bash
java -Xlog:gc:file=/var/log/app/gc.log:time,uptime -jar service.jar
~~~

Không bật mức debug quá chi tiết lâu dài nếu chưa đánh giá log volume và overhead.

### 5.2 Những thông tin cần trích xuất

Khi đọc log, ghi cho mỗi collection:

- Timestamp và uptime.
- Collector/phase: young, mixed, concurrent, old hoặc full theo cách collector công bố.
- Heap used trước và sau collection.
- Heap committed/max nếu có.
- Young/old generation hoặc region occupancy nếu có.
- Pause duration và concurrent phase duration.
- Promotion/evacuation/retained region indicators nếu collector công bố.
- Metaspace/class unloading nếu đang điều tra class growth.

Output ví dụ minh họa:

~~~text
[gc] GC(42) Pause Young ... 1200M->640M(2048M) 35.2ms
[gc] GC(57) Pause Mixed ... 1500M->710M(2048M) 48.1ms
[gc] GC(73) Pause Full ... 1600M->680M(2048M) 820.0ms
~~~

Các dòng trên chỉ minh họa cách diễn giải. Format thực tế và tên phase phụ thuộc collector/JDK. Không so sánh 640M sau young collection với 710M sau mixed collection như hai mốc tương đương nếu collection semantics khác nhau.

### 5.3 Đọc xu hướng post-GC

Tạo bảng tóm tắt:

| Cycle | Collection phase | Heap before | Heap after | Requests | Cache entries |
|---:|---|---:|---:|---:|---:|
| 1 | Mixed | 1.4 GB | 620 MB | 50k | 120k |
| 2 | Mixed | 1.6 GB | 690 MB | 50k | 135k |
| 3 | Mixed | 1.8 GB | 760 MB | 50k | 150k |
| 4 | Mixed | 2.0 GB | 830 MB | 50k | 165k |

Ví dụ cho thấy post-GC level tăng khoảng 70 MB mỗi chu kỳ cùng cache entries tăng. Đây là tín hiệu cần điều tra cache/retention, nhưng chưa chứng minh leak. Cache có thể đang warm-up hoặc capacity/TTL được thiết kế như vậy.

### 5.4 Không lấy mọi dòng GC làm một điểm dữ liệu

GC log có thể chứa nhiều event cho một cycle, gồm pause, concurrent phases, remark, cleanup và event phụ. Xác định điểm kết thúc collection phù hợp trước khi ghi post-GC sample. Tránh đếm cùng một cycle nhiều lần.

Với concurrent collector, có thể cần theo dõi một chu kỳ hoàn chỉnh hoặc pha reclaim thay vì chỉ một pause. Dùng tên phase và tài liệu đúng collector để định nghĩa điểm đo.

## 6. Quan sát heap bằng jcmd

### 6.1 GC.heap_info

~~~bash
jcmd <pid> GC.heap_info
~~~

GC.heap_info cung cấp thông tin heap theo khả năng của JVM, thường gồm heap capacity/used và thông tin collector-specific. Nó hữu ích để kiểm tra nhanh trạng thái hiện tại, nhưng một lần chạy không thay thế chuỗi post-GC observations.

### 6.2 VM.info và VM.flags

~~~bash
jcmd <pid> VM.info
jcmd <pid> VM.flags -all
~~~

Ghi lại collector, heap sizing, flags và một số chi tiết runtime. Hai lần đo chỉ nên so sánh trực tiếp nếu JDK, collector và cấu hình liên quan tương đương.

### 6.3 Xác minh thời điểm và tác động

jcmd gửi diagnostic command tới JVM đang chạy. Một số command chỉ đọc nhẹ; một số command như histogram, heap dump hoặc explicit GC có thể gây tác động lớn. Đọc help của command và không chạy lệnh tạo full GC như một cách lấy sample định kỳ.

## 7. Dùng JMX để theo dõi post-GC heap

### 7.1 MemoryMXBean

MemoryMXBean cung cấp heap usage snapshot:

~~~java
import java.lang.management.ManagementFactory;
import java.lang.management.MemoryMXBean;
import java.lang.management.MemoryUsage;

MemoryMXBean memory = ManagementFactory.getMemoryMXBean();
MemoryUsage heap = memory.getHeapMemoryUsage();

long used = heap.getUsed();
long committed = heap.getCommitted();
long max = heap.getMax();
~~~

Các giá trị used/committed/max là snapshot tại thời điểm gọi. Nếu sampler chạy ngẫu nhiên giữa hai GC events, used có thể là giá trị trước collection hoặc giữa các pha, không nhất thiết là post-GC level.

### 7.2 MemoryPoolMXBean

~~~java
import java.lang.management.ManagementFactory;

ManagementFactory.getMemoryPoolMXBeans().forEach(pool -> {
    var usage = pool.getUsage();
    var afterGc = pool.getCollectionUsage();
    System.out.printf(
            "%s used=%s collectionUsage=%s%n",
            pool.getName(), usage, afterGc);
});
~~~

getCollectionUsage có thể trả về null nếu pool hoặc JVM không hỗ trợ. Pool names và ý nghĩa phụ thuộc collector; không hardcode tên Eden/Old nếu ứng dụng cần chạy trên nhiều collector.

### 7.3 Nhận GC notifications

Một số HotSpot GC MXBeans phát notification chứa GC information và memory usage before/after collection. Có thể dùng com.sun.management.GarbageCollectionNotificationInfo để thu thập đúng thời điểm GC event thay vì polling ngẫu nhiên.

Ví dụ rút gọn:

~~~java
import com.sun.management.GarbageCollectionNotificationInfo;
import java.lang.management.GarbageCollectorMXBean;
import java.lang.management.ManagementFactory;
import javax.management.NotificationEmitter;
import javax.management.NotificationListener;
import javax.management.openmbean.CompositeData;

for (GarbageCollectorMXBean gcBean :
        ManagementFactory.getGarbageCollectorMXBeans()) {
    if (gcBean instanceof NotificationEmitter) {
        NotificationEmitter emitter = (NotificationEmitter) gcBean;
        NotificationListener listener = (notification, handback) -> {
            if (!GarbageCollectionNotificationInfo.GARBAGE_COLLECTION_NOTIFICATION
                    .equals(notification.getType())) {
                return;
            }
            var info = GarbageCollectionNotificationInfo.from(
                    (CompositeData) notification.getUserData());
            var gcInfo = info.getGcInfo();
            var after = gcInfo.getMemoryUsageAfterGc();
            // Chỉ chuyển dữ liệu cần thiết vào queue; tránh xử lý nặng trong listener.
            after.forEach((pool, usage) ->
                    metricsQueue.offer(new GcPoolSample(
                            info.getGcName(), pool, usage.getUsed())));
        };
        emitter.addNotificationListener(listener, null, null);
    }
}
~~~

Đây là ví dụ dùng API extension của HotSpot/JDK, không phải mọi JVM provider đều bảo đảm hỗ trợ. GcPoolSample và metricsQueue là kiểu/queue do ứng dụng định nghĩa. Listener nên làm ít việc, không serialize toàn bộ object hoặc ghi log đồng bộ trong callback.

Memory usage after GC từ notification cho phép ghi nhận theo collection event và memory pool. Cần map pool vào nhóm young/old theo collector đang dùng; không giả định tên pool giống nhau giữa G1, Parallel, ZGC và các collector khác.

### 7.4 Metrics cần lưu

Cho mỗi GC notification, có thể lưu:

- GC name và action/cause.
- Start time, duration và GC ID nếu API cung cấp.
- Pool usage before/after.
- Timestamp nhận notification.
- Request count và application metrics gần thời điểm đó.

Giữ metric theo thời gian với cardinality có giới hạn. Không tạo label theo object, session hoặc request ID cho mỗi sample.

## 8. Dùng JFR để tương quan collection và workload

### 8.1 GC events

JFR có các event liên quan garbage collection và heap summary, ví dụ jdk.GarbageCollection và jdk.GCHeapSummary trên các runtime hỗ trợ. Event cụ thể, field và thời điểm phát phụ thuộc JDK.

Dùng JFR để tương quan:

- GC start/end và duration.
- Heap summary trước/sau collection.
- Allocation pressure.
- Thread/CPU behavior.
- Application custom events hoặc workload markers.

Kiểm tra event metadata của runtime và dùng jfr summary/print hoặc JDK Mission Control để xác nhận event thực tế có trong recording.

### 8.2 Đánh dấu workload cycle

Nếu ứng dụng có thể phát custom JFR event, ghi marker cho:

- Bắt đầu cycle.
- Kết thúc cycle.
- Tổng request/batch item.
- Loại workload.
- Cache size hoặc queue depth đã được tổng hợp.

Marker giúp liên kết post-GC sample với đúng chu kỳ tải. Không ghi payload, token hoặc dữ liệu cá nhân vào custom event.

### 8.3 JFR không thay thế GC logs

JFR cung cấp event timeline và tương quan sâu. GC logs vẫn hữu ích cho chi tiết collector phase, heap region và pause format theo cấu hình log. Kết hợp hai nguồn giúp hiểu cả mức nền lẫn cách collector thu gom.

## 9. Phân biệt heap growth với native và Metaspace growth

### 9.1 Heap không phải toàn bộ process memory

RSS của process có thể tăng dù post-GC Java heap ổn định. Các vùng khác gồm:

- Metaspace và class metadata.
- Code cache.
- Thread stacks.
- Direct buffers.
- JNI/native allocations.
- GC structures và JVM internal memory.
- Memory-mapped files và native libraries.

Không gọi mọi trường hợp RSS tăng là Java heap leak.

### 9.2 Theo dõi Metaspace và class loading

Nếu heap post-GC ổn định nhưng process memory tăng:

- Ghi Metaspace used/committed.
- Theo dõi class loaded/unloaded count.
- Kiểm tra class loader lifecycle.
- Đọc GC log với thông tin metaspace nếu cần.

Class loader leak có thể giữ class metadata ngoài Java heap; heap dump vẫn có thể giúp tìm object/class loader reference nhưng không đo toàn bộ Metaspace.

### 9.3 Direct buffers và native memory

Theo dõi BufferPoolMXBean cho direct/mapped buffers:

~~~java
ManagementFactory.getPlatformMXBeans(
        java.lang.management.BufferPoolMXBean.class)
    .forEach(pool -> System.out.printf(
            "%s count=%d capacity=%d used=%d%n",
            pool.getName(), pool.getCount(),
            pool.getTotalCapacity(), pool.getMemoryUsed()));
~~~

Số liệu buffer pool hữu ích nhưng không phải tổng native memory. Có thể dùng Native Memory Tracking nếu JVM được khởi động với cấu hình phù hợp, đồng thời đối chiếu OS/cgroup metrics.

### 9.4 Thread count và stack memory

Nếu số thread tăng qua từng chu kỳ, thread stacks và native thread structures có thể làm RSS tăng. Theo dõi ThreadMXBean count, OS thread count, executor metrics và thread lifecycle.

## 10. Diễn giải xu hướng qua nhiều chu kỳ

### 10.1 Plateau sau warm-up

Nếu post-GC heap tăng trong vài chu kỳ đầu rồi ổn định, có thể ứng dụng đang lấp cache, nạp class hoặc mở rộng pool tới capacity. Xác minh bằng cache entries, class count và pool size.

### 10.2 Tăng gần tuyến tính

Nếu post-GC level tăng sau mỗi chu kỳ tải tương đương, tính slope:

**Growth per cycle = (post-GC level cuối - post-GC level đầu) / số khoảng chu kỳ**

Ví dụ:

| Cycle | Post-GC heap |
|---:|---:|
| 0 | 600 MB |
| 1 | 660 MB |
| 2 | 720 MB |
| 3 | 780 MB |
| 4 | 840 MB |

Mức nền tăng khoảng 60 MB mỗi chu kỳ. Đây là tín hiệu retention tăng, nhưng cần so sánh request volume, cache cardinality, loại collection và workload trước khi gọi là leak.

### 10.3 Tăng theo số request

Nếu cùng 100.000 request làm post-GC heap tăng 50 MB, có thể tính delta khoảng 500 byte/request. Lặp lại ở nhiều mức request volume:

| Tổng request | Delta post-GC heap | Delta/request |
|---:|---:|---:|
| 50.000 | 25 MB | 500 B |
| 100.000 | 50 MB | 500 B |
| 200.000 | 100 MB | 500 B |

Mẫu này gợi ý retained data tăng theo request. Tuy nhiên, cache theo key hoặc session hợp lệ cũng có thể tăng theo số request duy nhất. Cần kiểm tra eviction, TTL và nghiệp vụ.

### 10.4 Mức nền giảm khi idle

Nếu heap nền giảm sau khi workload dừng và collection hoàn tất, object có thể có lifetime hữu hạn. Nếu chỉ giảm một phần, phần còn lại có thể là cache, singleton, session hoặc object bị giữ ngoài ý muốn.

Không bắt buộc post-GC heap phải trở lại đúng baseline ban đầu. Cache hợp lệ và runtime warm-up có thể làm baseline mới cao hơn.

### 10.5 Chú ý promotion và old-generation occupancy

Young objects sống qua nhiều collection có thể được promote. Old occupancy tăng tạm thời có thể là kết quả promotion, không nhất thiết là leak. Cần quan sát sau mixed/old collection hoặc chu kỳ concurrent hoàn chỉnh và theo dõi promotion rate.

## 11. Phân biệt retention leak, cache growth và allocation churn

| Dấu hiệu | Retention/leak | Cache growth hợp lệ | Allocation churn |
|---|---|---|---|
| Post-GC heap | Tăng dai dẳng, không plateau | Tăng rồi đạt giới hạn/plateau | Gần ổn định |
| Cache size | Có thể không giới hạn | Tăng theo warm-up, có capacity/TTL | Không nhất thiết tăng |
| Allocation rate | Có thể cao hoặc bình thường | Có thể cao lúc warm-up | Thường cao |
| Heap trước GC | Tăng | Tăng | Tăng mạnh |
| Heap sau GC | Tăng qua chu kỳ | Ổn định sau warm-up | Trở về gần mức nền |
| Sau idle | Vẫn giữ object không cần thiết | Giữ phần cache theo policy | Temporary objects được thu hồi |

Các mẫu có thể chồng lấn. Ví dụ cache không giới hạn vừa là cache growth vừa là retention defect. Cần đối chiếu yêu cầu nghiệp vụ và object graph.

## 12. Từ xu hướng sang xác định object owner

Khi post-GC live set tăng ổn định qua nhiều chu kỳ:

1. Dùng GC logs/JFR để xác nhận mức nền và collection phase.
2. Dùng application metrics để tìm cache, queue, session, retry hoặc thread pool tăng cùng thời điểm.
3. Chụp class histogram để tìm class/array có count hoặc shallow bytes tăng.
4. Chụp heap dump khi cần object graph.
5. Dùng dominator tree và path to GC roots để tìm owner/reference path.
6. Đối chiếu code lifecycle: cleanup, eviction, unregister, close và remove.
7. Sửa nguyên nhân rồi lặp cùng workload để xác minh live set đạt plateau.

Histogram và heap dump trả lời câu hỏi khác nhau. Histogram giúp chọn class; heap dump cho biết instance/reference graph. Xu hướng post-GC giúp quyết định khi nào cần đi sâu hơn.

## 13. Quy trình thực hành hoàn chỉnh

1. **Định nghĩa giả thuyết:** heap leak, cache không giới hạn, backlog hay native memory?
2. **Cố định môi trường:** JDK, collector, heap flags, container limits và build.
3. **Xác định workload:** request mix, concurrency, payload, duration và số chu kỳ.
4. **Warm-up:** chờ JIT, class loading, cache và connection pools ổn định theo mục tiêu.
5. **Bật telemetry:** GC unified logs, JMX notifications hoặc JFR GC events.
6. **Ghi baseline:** post-GC heap/pool usage, cache size, queue depth, thread/class counts.
7. **Chạy cycle 1:** ghi request count, allocation/GC events và post-GC level.
8. **Lặp cycle:** giữ workload và collection phase có thể so sánh.
9. **Đo idle recovery:** quan sát sau khi traffic dừng.
10. **Chuẩn hóa:** tính delta/cycle và delta/request.
11. **Đánh giá plateau/slope:** phân biệt warm-up, bounded cache, churn và retention.
12. **Mở rộng điều tra:** histogram, heap dump, dominator và GC-root path khi cần.
13. **Xác định owner:** tìm cache/queue/ThreadLocal/listener/static field/class loader hoặc native reference.
14. **Sửa và xác minh:** lặp lại cùng workload, so sánh post-GC live set và application metrics.

## 14. Ví dụ thực hành: cache tăng theo mỗi chu kỳ

Một API service được chạy bốn chu kỳ, mỗi chu kỳ 50.000 request với cùng concurrency và payload distribution. GC logs cho thấy các điểm đo đều là mixed collections sau khi chu kỳ tải hoàn tất:

| Cycle | Post-GC heap | Cache entries | Queue depth |
|---:|---:|---:|---:|
| 0 | 620 MB | 120.000 | 0 |
| 1 | 680 MB | 135.000 | 0 |
| 2 | 740 MB | 150.000 | 0 |
| 3 | 800 MB | 165.000 | 0 |
| 4 | 860 MB | 180.000 | 0 |

Post-GC heap tăng 60 MB và cache entries tăng 15.000 mỗi chu kỳ. Queue depth ổn định bằng 0. Điều này gợi ý cache là nguồn tăng trưởng cần kiểm tra.

Các bước tiếp:

1. Xác nhận cache có chủ ý lưu key duy nhất theo request hay không.
2. Kiểm tra capacity, TTL, eviction count và key cardinality.
3. Xem histogram để xác định class cache entry/value tăng.
4. Chụp heap dump và xem dominator/path to roots nếu cần xác định owner.
5. Nếu cache phải có giới hạn, cấu hình weight/capacity hoặc TTL phù hợp.
6. Chạy lại bốn chu kỳ cùng workload.

Nếu cache đạt capacity và post-GC heap ổn định, đó có thể là warm-up hợp lệ. Nếu cache tiếp tục tăng không giới hạn dù workload lặp lại, cần sửa eviction/lifecycle. Số liệu minh họa không đại diện cho một cache implementation cụ thể.

## 15. Các sai lầm khi đo live set

| Sai lầm | Vì sao sai | Cách khắc phục |
|---|---|---|
| So sánh sau young GC với sau full GC | Hai collection có phạm vi thu gom khác nhau. | Ghi phase và so các mốc tương đương. |
| Chỉ chụp một snapshot | Không thể suy ra xu hướng. | Lặp nhiều chu kỳ tải và idle. |
| So sánh workload khác nhau | Request mix/cardinality có thể làm live set thay đổi hợp lệ. | Cố định hoặc chuẩn hóa workload. |
| Dùng heap committed làm live set | Committed là capacity JVM cấp cho heap, không phải object đang sống. | Dùng heap used sau collection phù hợp. |
| Gọi System.gc() liên tục | Làm thay đổi workload và có thể gây pause lớn. | Ưu tiên GC tự nhiên/log/notification; explicit GC chỉ trong thí nghiệm kiểm soát. |
| Kết luận từ RSS | RSS gồm heap và nhiều vùng native khác. | Theo dõi heap, Metaspace, buffers, threads và OS metrics riêng. |
| Coi cache growth là leak ngay | Cache có thể warm-up hoặc tăng theo capacity hợp lệ. | Đối chiếu TTL, capacity, eviction và yêu cầu nghiệp vụ. |
| Chỉ theo dõi heap used trung bình | Average che khuất post-GC floor và peak. | Lưu từng GC event và mức sau collection. |

## 16. Checklist vận hành

- Ghi JDK vendor/version, collector, heap flags và container limits.
- Xác định warm-up và workload cycle rõ ràng.
- Giữ request volume, concurrency, payload và key cardinality ổn định.
- Ghi collection type/phase cho mỗi sample.
- So sánh post-GC level sau các pha có semantics tương đương.
- Theo dõi cả heap used, committed, old/pool usage và pause time.
- Gắn request count, cache size, queue depth và thread count với mỗi chu kỳ.
- Lặp nhiều chu kỳ và có khoảng idle để quan sát recovery.
- Tính delta/cycle hoặc delta/request khi workload khác nhau.
- Dùng GC logs, JMX notifications hoặc JFR để thu thập theo thời điểm collection.
- Không ép full GC liên tục trên production chỉ để lấy sample.
- Phân biệt Java heap với Metaspace, direct buffers, thread stacks và native memory.
- Chuyển sang histogram/heap dump khi cần tìm class và reference owner.
- Xác minh nguyên nhân bằng cùng workload sau khi sửa lifecycle.

## 17. Những điểm cần ghi nhớ

- Post-GC live-set level là heap used sau một collection/pha collection cụ thể, dùng làm chỉ báo thực nghiệm về object đang được giữ.
- Young, mixed, old, concurrent và full collections không tạo các mốc có cùng semantics.
- Một snapshot không chứng minh leak; cần nhiều chu kỳ tải tương đương và quan sát sau idle.
- Plateau sau warm-up có thể là cache/pool hợp lệ; mức nền tăng dai dẳng là tín hiệu cần điều tra retention.
- Chuẩn hóa theo request hoặc đơn vị nghiệp vụ giúp so sánh các workload có quy mô khác nhau.
- GC unified logs, JMX GC notifications và JFR giúp gắn heap usage với đúng collection event.
- MemoryMXBean polling là snapshot tại thời điểm gọi; GC notifications giúp lấy memory usage sau collection nếu JVM hỗ trợ.
- jcmd GC.heap_info cho trạng thái tức thời, không thay thế chuỗi quan sát theo thời gian.
- Heap committed và RSS không đồng nghĩa với post-GC live set.
- RSS có thể tăng do Metaspace, direct buffers, thread stacks hoặc native allocations dù Java heap ổn định.
- Không dùng explicit full GC liên tục trên production để tạo số liệu.
- Khi xu hướng cho thấy retention, dùng histogram, heap dump, dominator và GC-root path để xác định owner; sửa lifecycle rồi lặp cùng workload để xác minh.
