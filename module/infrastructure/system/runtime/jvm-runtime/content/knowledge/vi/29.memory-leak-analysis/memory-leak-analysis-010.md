# Kiểm chứng bản sửa dưới tải lặp lại với cùng cách đo

## 1. Mục tiêu của phép kiểm chứng

Một bản sửa memory leak chỉ đáng tin khi hành vi bộ nhớ ổn định qua nhiều chu kỳ workload tương đương. Một lần chạy ngắn không đủ: heap có thể giảm sau GC nhưng direct buffer vẫn tăng; RSS có thể giữ high-water mark dù allocator đã giải phóng block; cache có thể tăng trong warmup rồi đạt plateau; hoặc leak chỉ xuất hiện sau lần chạy thứ hai khi resource lifecycle bị lặp lại.

Phép kiểm chứng cần trả lời:

1. Bản sửa có loại bỏ nguyên nhân giữ object/resource không cần thiết không?
2. Khi lặp lại cùng workload, lượng bộ nhớ còn giữ sau mỗi chu kỳ có tiếp tục tăng không?
3. Heap, Metaspace, direct buffer, thread, native memory và process/container memory có ổn định không?
4. Throughput, latency, error rate và correctness có giữ nguyên hoặc cải thiện không?
5. Kết quả có lặp lại được trên cùng môi trường và cùng cách đo không?
6. Nếu kết quả không đạt, có đủ bằng chứng để rollback và tiếp tục điều tra không?

Bài học này thuộc phạm vi phân tích memory leak trong JVM: từ Java heap và GC đến Metaspace, code cache, thread, direct/off-heap memory, native allocation, OS và container. Mục tiêu là kiểm chứng bản sửa bằng một thí nghiệm có thể lặp lại, không dựa vào một snapshot hoặc một lần restart.

## 2. Phân biệt leak, allocation churn và high-water mark

### 2.1. Memory leak trong Java heap

Heap leak thường xảy ra khi object không còn cần thiết nhưng vẫn reachable từ GC roots. Các nguồn phổ biến gồm:
- Cache không có giới hạn hoặc eviction.
- Collection, queue hoặc map giữ dữ liệu sau khi xử lý.
- Static registry, listener hoặc callback không được gỡ.
- ThreadLocal gắn với worker sống lâu.
- Session/request context bị giữ sau khi hoàn tất.
- Class loader cũ vẫn được giữ sau redeploy.

Dấu hiệu quan trọng là live set hoặc retained object tăng qua các chu kỳ workload tương đương.

### 2.2. Allocation churn

Allocation churn là tốc độ tạo object cao, nhưng phần lớn object được thu hồi sau khi không còn reachable. Allocation rate có thể lớn trong khi heap after-GC ổn định.

Một bản sửa có thể giảm churn mà không thay đổi live set; ngược lại, bản sửa leak có thể làm live set ổn định dù allocation rate vẫn cao. Vì vậy phải đo cả allocation rate lẫn retained/after-GC memory.

### 2.3. Native/off-heap growth

Heap ổn định không loại trừ leak ngoài heap. Cần xem:
- Direct/mapped buffer.
- Metaspace và class loader.
- Code cache.
- Platform thread stack.
- JNI/native library allocation.
- Allocator arena hoặc pool.
- Memory-mapped file và shared mapping.
- Cgroup file/kernel memory.

JMX, NMT, RSS/PSS và cgroup đo các phạm vi khác nhau. Không cộng chúng thành một tổng nếu không hiểu phạm vi và phần chồng lấp.

### 2.4. High-water mark không tự chứng minh leak

Một allocator có thể giữ vùng đã cấp phát để tái sử dụng thay vì trả ngay cho OS. RSS vì vậy có thể không giảm sau khi workload kết thúc, dù allocation đã được free.

Cache hoặc buffer pool cũng có thể tăng lúc warmup rồi đạt giới hạn ổn định. Cần kiểm tra xu hướng qua nhiều chu kỳ và xem pool có giới hạn hay không.

Một dấu hiệu đáng tin hơn leak là usage sau mỗi chu kỳ tương đương tiếp tục tăng, không đạt plateau, đồng thời tìm thấy object/resource không còn cần thiết vẫn bị giữ hoặc allocation/free evidence cho thấy resource không được giải phóng.

## 3. Viết giả thuyết và tiêu chí chấp nhận trước khi chạy

### 3.1. Giả thuyết phải kiểm chứng được

Một giả thuyết cần ghi rõ:
- **Triệu chứng:** metric nào tăng và trong điều kiện nào?
- **Nguyên nhân:** object/resource nào bị giữ hoặc không được giải phóng?
- **Bản sửa:** thay đổi lifecycle hoặc ownership nào?
- **Dự đoán:** metric nào phải thay đổi sau mỗi chu kỳ?
- **Điều có thể bác bỏ:** kết quả nào cho thấy bản sửa chưa xử lý nguyên nhân?

Ví dụ:

~~~text
Triệu chứng:
  Heap after-GC tăng sau mỗi batch import giống nhau.

Nguyên nhân dự kiến:
  Cache theo request giữ các entry đã hết vòng đời.

Bản sửa:
  Gắn cache với lifecycle của batch và giới hạn số entry.

Dự đoán:
  Sau khi drain mỗi batch, heap after-GC đạt plateau.
  Số entry trong cache không tăng qua các batch.
  RSS ổn định sau warmup.
  Throughput và error rate không xấu đi.

Bác bỏ giả thuyết:
  Cache size ổn định nhưng heap retained size vẫn tăng;
  cần tìm owner khác bằng heap dump/dominator tree.
~~~

### 3.2. Đặt ngưỡng trước khi xem kết quả

Không đặt tiêu chí sau khi đã nhìn thấy candidate. Ghi rõ:
- Mức tăng memory tối đa được chấp nhận trên mỗi chu kỳ.
- Slope tối đa theo phút hoặc theo số request.
- Thời gian quan sát sau khi drain.
- Số chu kỳ lặp.
- Ngưỡng p95/p99 latency, throughput và error rate.
- RSS/cgroup headroom tối thiểu.
- Điều kiện dừng nếu OOM, restart hoặc resource exhaustion.

Ngưỡng cụ thể phụ thuộc workload và SLO. Ví dụ minh họa: sau warmup, after-GC live set không tăng quá 1% heap max qua 5 chu kỳ giống nhau và không có xu hướng tăng liên tục. Không dùng con số này làm chuẩn chung cho mọi ứng dụng.

### 3.3. Phân biệt metric mục tiêu và guardrail

Nếu mục tiêu là loại bỏ heap leak, heap retained/after-GC là metric chính. Các guardrail gồm:
- Throughput và latency.
- Error/timeout rate.
- Allocation rate và GC CPU.
- RSS/PSS và cgroup memory.
- Direct buffer, thread count, Metaspace.
- Queue depth và in-flight request.

Một bản sửa giảm heap nhưng làm direct memory tăng không phải là kết quả đạt.

## 4. Chuẩn hóa môi trường baseline và candidate

### 4.1. Ghi chính xác runtime

Lưu:
- JDK vendor, version, build và JVM implementation.
- Collector và toàn bộ JVM flags.
- Xms/Xmx, Metaspace/code cache/stack flags.
- NMT/JFR/GC logging settings.
- OS/kernel, CPU model và architecture.
- Container image, memory limit, CPU quota và cgroup version.
- Application build/commit/image digest.
- Dependency và native library versions.

Không so sánh hai lần chạy nếu JDK, collector hoặc container limit khác nhau mà không ghi nhận.

### 4.2. Chạy baseline và candidate trong process riêng

Baseline là phiên bản trước bản sửa; candidate là phiên bản đã áp dụng bản sửa. Mỗi phiên bản nên chạy trong process mới để tránh state, class loader, cache hoặc allocator state của lần trước ảnh hưởng lần sau.

Giữ cùng:
- JVM flags và resource limits.
- Input data và dataset reset.
- Request mix, payload size và concurrency.
- Ramp-up, warmup và measurement duration.
- Dependency behavior và network conditions.
- Monitoring interval và recording settings.

Nếu phải thay đổi một flag để candidate khởi động được, ghi thành một biến độc lập và không quy toàn bộ khác biệt cho bản sửa code.

### 4.3. Giảm nhiễu từ môi trường

Tránh chạy baseline và candidate đồng thời trên cùng host nếu chúng tranh CPU/memory. Nếu phải chạy song song, cấp tài nguyên riêng và ghi rõ mức nhiễu.

Kiểm tra CPU throttling/noisy neighbor, host memory pressure và swap, disk I/O khi GC log hoặc dump được ghi, database/cache warmup, traffic burst hoặc background job, autoscaling và pod reschedule.

Nếu môi trường thay đổi giữa hai lượt, chạy lại hoặc ghi kết quả là inconclusive.

## 5. Thiết kế một chu kỳ tải lặp lại

Một chu kỳ nên có các pha giống nhau và được đánh dấu bằng timestamp:

1. **Start:** khởi chạy process với cấu hình đã ghi.
2. **Warmup:** nạp class, tạo connection, làm nóng JIT và cache.
3. **Baseline window:** ghi memory và performance trước khi phát tải kiểm chứng.
4. **Load:** chạy đúng workload, dữ liệu, concurrency và thời lượng đã định.
5. **Drain:** ngừng tạo request/task mới, chờ request đang chạy và queue hoàn tất.
6. **Quiescence:** chờ hệ thống ổn định trong khoảng thời gian cố định.
7. **Measurement:** ghi lại các metric ở cùng mốc lifecycle.
8. **Repeat:** chạy lại workload tương tự mà không restart process giữa các chu kỳ, trừ khi kịch bản kiểm thử yêu cầu restart.

Lặp lại đủ chu kỳ để thấy xu hướng. Ba chu kỳ có thể phát hiện một số lỗi lặp lại; năm đến mười chu kỳ thường cung cấp nhiều điểm hơn cho trend. Với leak chậm, cần thời gian dài hơn hoặc số request lớn hơn.

### 5.1. Vì sao phải có drain và quiescence?

Nếu chụp memory ngay khi request còn in-flight, object hợp lệ vẫn đang được sử dụng. So sánh hai lần chụp ở trạng thái queue khác nhau có thể tạo kết luận sai.

Drain giúp đưa workload về trạng thái tương đương. Quiescence là khoảng chờ cố định để background cleanup, async completion và GC tự nhiên có cơ hội tiến triển.

Không ép System.gc() ở một lượt mà không ép ở lượt kia. Explicit GC có thể thay đổi timing và gây pause; chỉ dùng khi đó là một phần được định nghĩa trước trong protocol và cả baseline/candidate đều thực hiện giống nhau.

### 5.2. Không reset state giữa các chu kỳ nếu đang kiểm tra leak tích lũy

Nếu restart process hoặc clear cache giữa mỗi chu kỳ, có thể che mất leak chỉ xuất hiện khi lifecycle lặp lại. Với mục tiêu kiểm tra tích lũy trong một process, giữ process sống qua nhiều chu kỳ.

Có thể có thêm một bài kiểm tra cold-start riêng, nhưng không trộn kết quả với phép đo tích lũy.

## 6. Giữ cùng workload và cùng cách đo

### 6.1. Định nghĩa workload bằng thông số cụ thể

Ghi số request hoặc record mỗi chu kỳ, request mix và payload distribution, concurrency/virtual users, ramp-up và think time, tốc độ request mục tiêu, dataset và trạng thái ban đầu, thời lượng load/drain, số chu kỳ và khoảng nghỉ giữa các chu kỳ.

Không chỉ ghi “tải trung bình” hoặc “stress test”. Workload phải đủ cụ thể để tái chạy.

### 6.2. Cố định measurement interval

Dùng cùng sampling interval, ví dụ 5 giây hoặc 10 giây, cho cả baseline và candidate. Đồng bộ timestamp với load generator, APM, GC log, JFR và cgroup metrics.

Nếu sampling interval thay đổi, slope và peak có thể không còn so sánh trực tiếp được.

### 6.3. Cố định nguồn dữ liệu và cách tính

Ví dụ:
- Heap used/committed/max: MemoryMXBean hoặc metric exporter cùng phiên bản.
- Heap after-GC: lấy từ GC log hoặc JFR ở collection tương đương.
- Direct buffer: BufferPoolMXBean.
- Metaspace/code cache: MemoryPoolMXBean và NMT.
- Native categories: NMT baseline/diff.
- Process memory: RSS/PSS/Private Bytes từ OS.
- Container memory: cgroup counters.
- Performance: cùng APM/load generator.

Không dùng heap histogram ở baseline và RSS ở candidate rồi kết luận bản sửa giảm memory.

## 7. Bộ metric cần ghi ở mỗi chu kỳ

| Nhóm | Metric | Mục đích |
|---|---|---|
| Java heap | used, committed, max | Theo dõi dung lượng và headroom |
| Live set | after-GC occupancy, retained size | Phát hiện dữ liệu sống tăng |
| Allocation | bytes/s, allocation per request | Phân biệt churn với retention |
| GC | count, pause, concurrent duration, GC CPU | Kiểm tra tác động collector |
| Metaspace | used/committed, class loader count | Phát hiện metadata/class loader growth |
| Code cache | used/free, compilation activity | Phát hiện code cache pressure |
| Direct/mapped | count, totalCapacity, memoryUsed | Theo dõi off-heap buffer |
| Threads | live/peak/platform thread count | Phát hiện thread/resource leak |
| Native memory | NMT category reserved/committed/diff | Xác định nhóm JVM tăng |
| OS process | RSS/PSS/Private Bytes, VSZ | Đo footprint process |
| Container | memory.current/max/events, CPU throttling | Xác định giới hạn cgroup |
| Application | throughput, p95/p99, errors, queue depth | Đảm bảo behavior không thoái lui |

Lưu cả raw data, không chỉ ảnh dashboard hoặc giá trị cuối cùng. Ghi đơn vị rõ ràng: bytes, MiB, count, milliseconds, requests/s.

## 8. Thu thập heap và GC evidence nhất quán

### 8.1. GC log

Với JDK 9 trở lên, có thể bật unified logging trong cấu hình test:

~~~bash
-Xlog:gc*,gc+heap=debug,safepoint=info:file=gc.log:time,uptime,level,tags
~~~

Dùng cùng mức logging và rotation cho baseline/candidate. Đối chiếu heap before/after và occupancy sau collection, collection cause và loại GC, pause duration và tổng pause, promotion/old occupancy, concurrent cycle duration, allocation stall hoặc evacuation failure nếu có.

Không chỉ so sánh số lần GC. Candidate có thể chạy nhanh hơn và xử lý nhiều request hơn, nên cần chuẩn hóa theo số request hoặc byte dữ liệu.

### 8.2. Heap info và histogram

Có thể lấy heap snapshot:

~~~bash
jcmd <pid> GC.heap_info
~~~

Histogram:

~~~bash
jcmd <pid> GC.class_histogram
~~~

Cú pháp và semantics phụ thuộc JDK. Histogram có thể tốn CPU và gây pause; kiểm tra help của runtime và lấy ở cùng mốc lifecycle trong cả hai phiên bản.

### 8.3. Heap dump và retained graph

Nếu giả thuyết liên quan object retention, lấy heap dump tại cùng pha, ví dụ sau chu kỳ thứ năm và sau drain/quiescence:

~~~bash
jcmd <pid> GC.heap_dump /secure/path/candidate-cycle-05.hprof
~~~

Dùng công cụ như Eclipse MAT để so sánh class histogram và instance count, retained size và dominator tree, paths to GC roots, cache/map/queue size, ThreadLocal/static field/listener reference và object graph của resource đã hết lifecycle.

Heap dump có thể gây pause, tạo file lớn và chứa dữ liệu nhạy cảm. Đánh giá disk, tác động latency và quyền truy cập trước khi chạy. Không lấy dump ở baseline/candidate với option khác nhau.

### 8.4. Không nhầm allocation sample với tổng allocation

JFR allocation sample hữu ích để tìm call path tạo object nổi bật, nhưng là sampling. Dùng cùng JDK, settings, duration và event configuration cho hai phiên bản.

Nếu cần tổng byte chính xác, dùng counter/profiler phù hợp hoặc phép đo allocation chuyên dụng. Không suy ra tổng allocation từ số sample.

## 9. Đo Metaspace, direct buffer, thread và native memory

### 9.1. JMX memory pools

MemoryMXBean và MemoryPoolMXBean cho heap/non-heap pool usage. Ghi cả Metaspace, Compressed Class Space và Code Cache nếu runtime cung cấp.

BufferPoolMXBean cho các pool direct/mapped:

~~~java
for (java.lang.management.BufferPoolMXBean pool :
        ManagementFactory.getPlatformMXBeans(BufferPoolMXBean.class)) {
    System.out.printf("%s,%d,%d,%d%n",
        pool.getName(), pool.getCount(),
        pool.getTotalCapacity(), pool.getMemoryUsed());
}
~~~

Dùng cùng JDK và cùng metric exporter ở cả hai lượt. Tên pool phụ thuộc runtime.

### 9.2. Native Memory Tracking

Nếu NMT đã bật từ startup:

~~~bash
jcmd <pid> VM.native_memory baseline
jcmd <pid> VM.native_memory summary
jcmd <pid> VM.native_memory summary.diff
~~~

Có thể so sánh nhóm Class, Thread, Code, GC, Compiler và Internal. NMT không bao phủ mọi allocation của thư viện native bên thứ ba; ghi rõ giới hạn đó trong báo cáo.

NMT có overhead. Bật cùng chế độ ở baseline/candidate và đánh giá tác động; không bật chỉ ở candidate rồi so với baseline không có NMT.

### 9.3. Thread count và native stack

Dùng ThreadMXBean hoặc metric exporter để ghi live/peak thread count. Trên Linux, có thể đối chiếu:

~~~bash
ps -p <pid> -o pid,nlwp,rss,vsz,%cpu
cat /proc/<pid>/status
~~~

Thread dump giúp xác định thread nào còn sống sau mỗi chu kỳ. Nếu thread count tăng sau mỗi batch, kiểm tra executor lifecycle, scheduler, listener và native thread creation.

### 9.4. OS và cgroup memory

Linux:

~~~bash
cat /proc/<pid>/smaps_rollup
cat /proc/<pid>/cgroup
cat /sys/fs/cgroup/memory.current
cat /sys/fs/cgroup/memory.max
cat /sys/fs/cgroup/memory.events
~~~

Nếu process thuộc sub-cgroup, dùng đúng path. Cgroup có thể tính file cache, kernel memory và process khác; không đồng nhất memory.current với RSS của JVM.

Trên Windows, ghi cùng counters Working Set, Private Bytes và Virtual Size bằng Performance Monitor hoặc process API. Không so sánh Working Set trực tiếp với heap used.

## 10. Java sampler cho snapshot định kỳ

Ví dụ dưới đây ghi các metric JVM cơ bản theo chu kỳ cố định. Chạy cùng bản sampler và cùng interval trên baseline/candidate. Đây là snapshot sampler, không thay thế GC log, JFR hoặc OS metrics.

~~~java
import java.lang.management.*;
import java.time.Instant;
import java.util.concurrent.TimeUnit;

public final class MemoryCycleSampler {
    private static long poolUsed(String token) {
        long total = 0;
        boolean found = false;
        for (MemoryPoolMXBean pool :
                ManagementFactory.getMemoryPoolMXBeans()) {
            if (pool.getName().toLowerCase().contains(token)) {
                MemoryUsage usage = pool.getUsage();
                if (usage != null && usage.getUsed() >= 0) {
                    total += usage.getUsed();
                    found = true;
                }
            }
        }
        return found ? total : -1;
    }

    private static long bufferUsed(String name) {
        for (BufferPoolMXBean pool :
                ManagementFactory.getPlatformMXBeans(BufferPoolMXBean.class)) {
            if (pool.getName().equalsIgnoreCase(name)) {
                return pool.getMemoryUsed();
            }
        }
        return -1;
    }

    private static long gcTotal(boolean time) {
        long total = 0;
        for (GarbageCollectorMXBean gc :
                ManagementFactory.getGarbageCollectorMXBeans()) {
            long value = time ? gc.getCollectionTime() : gc.getCollectionCount();
            if (value >= 0) {
                total += value;
            }
        }
        return total;
    }

    public static void main(String[] args) throws Exception {
        MemoryMXBean memory = ManagementFactory.getMemoryMXBean();
        ThreadMXBean threads = ManagementFactory.getThreadMXBean();

        System.out.println(
            "timestamp,heapUsed,heapCommitted,nonHeapUsed,metaspaceUsed," +
            "codeCacheUsed,directUsed,mappedUsed,threads,peakThreads,gcCount,gcTimeMs"
        );

        for (int i = 0; i < 720; i++) {
            MemoryUsage heap = memory.getHeapMemoryUsage();
            MemoryUsage nonHeap = memory.getNonHeapMemoryUsage();

            System.out.printf(
                "%s,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d%n",
                Instant.now(),
                heap.getUsed(),
                heap.getCommitted(),
                nonHeap.getUsed(),
                poolUsed("metaspace"),
                poolUsed("code"),
                bufferUsed("direct"),
                bufferUsed("mapped"),
                threads.getThreadCount(),
                threads.getPeakThreadCount(),
                gcTotal(false),
                gcTotal(true)
            );

            TimeUnit.SECONDS.sleep(5);
        }
    }
}
~~~

Ví dụ lấy mẫu trong một giờ với chu kỳ 5 giây. Điều chỉnh thời lượng theo thí nghiệm nhưng giữ nguyên ở cả hai phiên bản. Nếu pool không tồn tại, sampler ghi -1; không diễn giải giá trị này là zero usage.

GC count/time là số tích lũy từ lúc JVM khởi động và collection time không nhất thiết là tổng GC CPU time. Khi phân tích, tính delta giữa hai snapshot và kết hợp GC log/JFR.

## 11. Tính xu hướng tăng qua nhiều chu kỳ

### 11.1. Slope theo thời gian

Với một metric như heap after-GC hoặc direct memory sau drain:

~~~text
growth slope = (value_end - value_start) / elapsed_time
~~~

Đơn vị có thể là MiB/phút. Dùng nhiều điểm đo để fit xu hướng thay vì chỉ lấy hai snapshot đầu/cuối. Một điểm bất thường có thể làm sai slope.

### 11.2. Chuẩn hóa theo workload

Nếu số request hoàn tất giữa các lượt khác nhau, tính thêm:

~~~text
growth per request =
  (retained_bytes_after - retained_bytes_before) / completed_requests
~~~

Hoặc theo batch:

~~~text
net retained growth per cycle =
  post-drain value of cycle N - post-drain value of cycle N-1
~~~

So sánh baseline và candidate bằng cùng đơn vị. Nếu candidate xử lý nhiều request hơn, số byte tăng tuyệt đối có thể cao hơn nhưng growth/request lại thấp hơn.

### 11.3. Nhận diện plateau

Một pool có thể tăng trong warmup rồi ổn định. Hãy phân biệt:
- **Warmup growth:** tăng ban đầu do JIT, cache, connection pool và class loading.
- **Bounded retention:** tăng tới giới hạn rồi plateau.
- **Leak trend:** tiếp tục tăng qua các chu kỳ tương đương, không có giới hạn hoặc không đạt plateau.
- **Transient in-flight memory:** giảm sau drain/quiescence.
- **Allocator high-water mark:** RSS giữ cao nhưng allocation/ownership evidence cho thấy vùng nhớ có thể tái sử dụng.

Candidate đạt khi slope của metric liên quan leak giảm về mức nằm trong ngưỡng định trước và không có xu hướng tăng qua các chu kỳ quan sát.

### 11.4. Dùng median và độ biến động

Chạy nhiều lần độc lập. Báo median, min/max hoặc percentile phù hợp và độ biến động. Nếu kết quả baseline/candidate chênh lệch nhỏ hơn noise môi trường, chưa đủ cơ sở khẳng định bản sửa có hiệu quả.

Không chọn riêng lần chạy đẹp nhất. Giữ raw samples và cách tính để người khác tái lập.

## 12. So sánh baseline và candidate

Bảng kết quả phải dùng cùng cửa sổ lifecycle và cùng đơn vị:

| Metric sau warmup/drain | Baseline | Candidate | Kết luận |
|---|---:|---:|---|
| Heap after-GC | Giá trị đo | Giá trị đo | Live set có plateau không? |
| Retained size của nhóm object nghi ngờ | Giá trị đo | Giá trị đo | Reference chain còn tồn tại không? |
| Direct buffer memory | Giá trị đo | Giá trị đo | Có tăng theo chu kỳ không? |
| Metaspace | Giá trị đo | Giá trị đo | Class loader/metadata có ổn định không? |
| Code cache | Giá trị đo | Giá trị đo | Có pressure hoặc growth bất thường không? |
| Platform thread count | Giá trị đo | Giá trị đo | Có thread tích lũy không? |
| NMT Thread/GC/Class/Code | Giá trị đo | Giá trị đo | Native category nào thay đổi? |
| RSS/PSS | Giá trị đo | Giá trị đo | Process footprint có plateau không? |
| Cgroup memory | Giá trị đo | Giá trị đo | Còn headroom và không có OOM event? |
| Growth bytes/request | Giá trị đo | Giá trị đo | Slope giảm về ngưỡng chấp nhận? |
| p99/throughput/errors | Giá trị đo | Giá trị đo | Behavior ứng dụng có giữ SLO? |

Không điền số dự đoán vào cột kết quả. Gắn link hoặc tên artifact cho từng giá trị.

### 12.1. Bản sửa được xác nhận

Kết quả ủng hộ bản sửa khi:
- Metric liên quan nguyên nhân leak không còn tăng qua chu kỳ.
- Object/resource không còn bị giữ ngoài lifecycle dự kiến.
- Slope sau warmup/drain nằm trong ngưỡng chấp nhận.
- Không chuyển growth sang direct memory, Metaspace, thread hoặc native category khác.
- Throughput, latency, correctness và error rate đạt guardrail.
- Kết quả lặp lại được ở nhiều run hoặc canary.

### 12.2. Bản sửa chưa được xác nhận

Không kết luận pass nếu:
- Chỉ heap used giảm nhưng RSS/direct memory tiếp tục tăng.
- Chỉ một chu kỳ đạt, các chu kỳ sau tăng trở lại.
- Process bị restart giữa phép đo làm mất state tích lũy.
- Candidate chạy ít request hơn baseline.
- Sampling interval hoặc metric source khác nhau.
- Không có evidence về owner hoặc resource lifecycle.
- Kết quả nằm trong noise và không phân biệt được hai phiên bản.

## 13. Ví dụ: kiểm chứng sửa cache giữ object vô hạn

Giả sử một service import dữ liệu theo batch. Bản cũ lưu kết quả từng batch trong static map mà không xóa entry. Bản sửa giới hạn cache và xóa dữ liệu theo lifecycle của batch.

Thiết kế:

1. Dùng cùng dataset gồm 100.000 record cho mỗi batch.
2. Giữ concurrency và tốc độ import giống nhau.
3. Warmup một lần, sau đó chạy 8 batch liên tiếp trong cùng process.
4. Sau mỗi batch, drain queue và chờ quiescence 30 giây.
5. Ghi heap after-GC tự nhiên, cache entry count, retained size khi lấy snapshot, RSS, direct buffer và thread count.
6. Lặp toàn bộ protocol trên baseline và candidate trong process riêng.
7. So sánh post-drain memory sau batch 2 đến batch 8, bỏ qua warmup ban đầu theo protocol đã định.

Kết quả mong đợi:
- Baseline: cache entry count và retained size tăng theo batch.
- Candidate: cache entry count bị giới hạn hoặc trở về baseline sau mỗi batch.
- Candidate: heap after-GC đạt plateau; RSS có thể giữ high-water mark nhưng không tăng theo chu kỳ.
- Throughput và p99 không thoái lui ngoài ngưỡng.
- Heap dump cho thấy reference chain giữ cache entry đã biến mất hoặc giảm đúng như dự đoán.

Nếu heap after-GC ổn định nhưng RSS vẫn tăng, tiếp tục kiểm tra direct buffer, NMT, thread và allocator. Không quy mọi thay đổi RSS cho cache.

## 14. Điều kiện dừng, rollback và xử lý kết quả không rõ

### 14.1. Dừng phép thử khi

- OOM, container OOM-kill hoặc restart xảy ra.
- RSS/cgroup memory chạm ngưỡng an toàn.
- Error rate, timeout hoặc p99 vượt guardrail.
- Queue depth tăng không kiểm soát.
- Throughput giảm mạnh hoặc dependency bị quá tải.
- Disk gần đầy khi ghi GC log/JFR/heap dump.
- Instrumentation tạo overhead làm sai workload.

Ghi lại thời điểm dừng, metric cuối và artifact đã có. Không xóa dữ liệu hoặc restart trước khi lưu phần evidence cần thiết nếu quy trình incident cho phép.

### 14.2. Rollback

Nếu candidate gây regression:
1. Dừng rollout hoặc load test.
2. Lưu candidate logs, metrics và revision.
3. Khôi phục code/config baseline đã lưu.
4. Restart theo deployment policy nếu thay đổi cần startup.
5. Xác nhận process chạy đúng revision và flags.
6. Chạy smoke test và kiểm tra health/error rate.
7. Ghi rõ lý do rollback và giả thuyết tiếp theo.

### 14.3. Kết quả inconclusive

Ghi INCONCLUSIVE nếu workload không tương đương, thời lượng quá ngắn, môi trường nhiễu, số chu kỳ chưa đủ hoặc metric không đo đúng vùng nghi ngờ.

Không chuyển INCONCLUSIVE thành PASS chỉ vì không thấy OOM. Tăng thời lượng, bổ sung metric hoặc tạo reproduction nhỏ hơn rồi chạy lại.

## 15. Mẫu protocol và báo cáo kiểm chứng

~~~text
Experiment ID:
Incident / issue:
Application baseline revision:
Application candidate revision:
JDK vendor/version/build:
Collector and JVM flags:
OS / container / CPU quota / memory limit:

Leak hypothesis:
Suspected owner/resource:
Code fix:
Primary acceptance metric:
Guardrail thresholds:

Workload:
Dataset and reset procedure:
Concurrency / rate:
Warmup duration:
Load duration per cycle:
Drain procedure:
Quiescence duration:
Number of repeated cycles:
Sampling interval:

Measurement sources:
  Heap / GC:
  JMX / BufferPool:
  Metaspace / Code Cache:
  Thread count / dump:
  NMT:
  RSS / PSS / Private Bytes:
  Cgroup:
  JFR / heap dump:

Baseline artifacts:
Candidate artifacts:
Raw data location and checksums:

Post-drain growth slope:
Growth per request/cycle:
Retained object/resource evidence:
Performance comparison:
Environment variance:

Decision: PASS / FAIL / INCONCLUSIVE
Rollback performed:
Post-rollback verification:
Remaining risks:
Next experiment:
~~~

Báo cáo phải giữ raw data, command line, timestamp và checksum. Ghi rõ số chu kỳ đã chạy và chu kỳ nào bị loại khỏi phân tích, kèm lý do.

## 16. Những sai lầm thường gặp

| Sai lầm | Vì sao làm sai kết luận | Cách làm tốt hơn |
|---|---|---|
| Chỉ chạy một batch | Leak tích lũy có thể chưa lộ | Lặp nhiều chu kỳ trong cùng process |
| Restart giữa các chu kỳ | Xóa state tích lũy | Giữ process sống trong phép thử chính |
| So sánh workload khác nhau | Memory khác do lượng công việc | Cố định input, rate và concurrency |
| Chụp memory khi queue còn backlog | Object in-flight bị hiểu là leak | Drain và chờ quiescence giống nhau |
| Chỉ nhìn heap used | Bỏ sót native/off-heap growth | Đo heap, direct, NMT, RSS và cgroup |
| Chỉ nhìn RSS | Allocator/high-water mark bị hiểu là leak | Tìm ownership, allocation/free và plateau |
| Gọi System.gc() không nhất quán | Thay đổi timing và pause | Dùng GC tự nhiên hoặc protocol explicit giống hệt |
| Bật JFR/NMT chỉ ở candidate | Overhead và coverage khác nhau | Cấu hình giống nhau ở cả hai lượt |
| Dùng allocation sample làm tổng byte | Sampling không ghi mọi allocation | Dùng counter/profiler phù hợp |
| So sánh số tuyệt đối khi throughput khác | Không chuẩn hóa theo công việc | Tính bytes/request hoặc bytes/batch |
| Chỉ giữ ảnh dashboard | Không thể tái phân tích | Lưu raw samples và artifact |
| Kết luận pass vì không OOM | Leak có thể chậm và chưa chạm giới hạn | Đánh giá slope qua nhiều chu kỳ |
| Không đặt rollback criteria | Candidate có thể tiếp tục gây hại | Định nghĩa stop/rollback trước thử nghiệm |

## 17. Checklist hoàn tất kiểm chứng bản sửa

- [ ] Ghi giả thuyết, nguyên nhân dự kiến và metric chấp nhận trước khi chạy.
- [ ] Lưu baseline revision, candidate revision, JDK, flags và container limits.
- [ ] Chuẩn hóa dataset, workload, concurrency, warmup và duration.
- [ ] Chạy baseline/candidate trong process riêng.
- [ ] Giữ process sống qua nhiều chu kỳ của cùng phép thử.
- [ ] Drain và quiescence tại cùng mốc trước khi đo.
- [ ] Dùng cùng sampling interval, JMX/NMT/JFR/GC logging settings.
- [ ] Ghi heap after-GC, allocation, direct buffer, Metaspace, code cache và thread count.
- [ ] Ghi RSS/PSS/Private Bytes và cgroup memory/CPU events.
- [ ] Tính growth slope và bytes/request hoặc bytes/cycle.
- [ ] So sánh retained object/resource evidence khi cần.
- [ ] Kiểm tra throughput, latency, error rate và correctness.
- [ ] Lặp đủ chu kỳ và run để phân biệt xu hướng với noise.
- [ ] Lưu raw artifacts, timestamp, command và checksum.
- [ ] Đánh dấu PASS/FAIL/INCONCLUSIVE theo tiêu chí đã định.
- [ ] Có rollback và xác minh sau rollback nếu candidate thất bại.

## 18. Ghi nhớ

Kiểm chứng memory leak fix cần cùng workload, cùng môi trường, cùng cách đo và nhiều chu kỳ lặp lại. Hãy warmup, chạy tải, drain, chờ quiescence rồi ghi metric tại cùng mốc lifecycle. Giữ process sống qua các chu kỳ nếu cần phát hiện memory tích lũy.

Đo đồng thời heap after-GC/live set, allocation rate, retained object, Metaspace, code cache, direct buffer, thread count, NMT, RSS/PSS và cgroup. Tính slope theo thời gian và bytes trên mỗi request/batch; phân biệt warmup growth, bounded retention, allocator high-water mark và leak tiếp tục tăng.

Một bản sửa chỉ được xác nhận khi xu hướng tăng liên quan nguyên nhân đã biến mất, không chuyển memory pressure sang vùng khác, và performance/correctness vẫn đạt guardrail. Lưu raw evidence, lặp lại thí nghiệm và giữ đường rollback. Nếu dữ liệu chưa đủ hoặc môi trường không tương đương, kết luận là inconclusive và tiếp tục kiểm chứng.
