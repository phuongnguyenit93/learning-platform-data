# Kiểm thử khởi động-dừng lặp lại để phát hiện rò rỉ

Một ứng dụng có thể khởi động và dừng thành công một lần nhưng vẫn rò rỉ tài nguyên sau mỗi vòng đời. Ví dụ, mỗi lần tạo application context lại để sót một executor, mỗi lần mở database pool lại giữ một socket, hoặc mỗi lần đăng ký listener lại giữ một tham chiếu đến class loader cũ. Sau vài lần restart, số thread, file descriptor, kết nối hoặc bộ nhớ native tăng dần cho đến khi tiến trình chậm, không nhận thêm kết nối hoặc bị hệ điều hành kết thúc.

Kiểm thử khởi động-dừng lặp lại tạo nhiều instance ứng dụng liên tiếp trong cùng một tiến trình kiểm thử, chạy cùng một workload đại diện, dừng từng instance và đo tài nguyên sau khi cleanup hoàn tất. Cách kiểm thử này làm lộ ra những rò rỉ chỉ xuất hiện sau nhiều vòng đời, đồng thời xác minh rằng graceful shutdown thực sự thu hồi tài nguyên do instance sở hữu.

Sau bài học, người học có thể:

- Thiết kế vòng lặp kiểm thử startup/shutdown có workload và điều kiện đo ổn định.
- Theo dõi heap, non-heap, direct buffer, thread, file descriptor, socket, connection pool và queue.
- Phân biệt tăng trưởng tạm thời do JIT, cache hoặc GC với xu hướng rò rỉ theo từng vòng đời.
- Xác định tài nguyên còn sống sau shutdown và truy ngược về chủ sở hữu.
- Kiểm tra cả shutdown bình thường, startup thất bại, cleanup lặp lại và restart sau sự cố.

## 1. Rò rỉ tài nguyên biểu hiện như thế nào?

Rò rỉ xảy ra khi một tài nguyên đã hết nhu cầu sử dụng nhưng vẫn được giữ lại hoặc không được giải phóng đúng lúc. Trong ứng dụng JVM, đối tượng Java chỉ là một phần của bức tranh. Socket, file descriptor, thread, direct buffer, native allocation và kết nối đến dịch vụ bên ngoài đều có vòng đời riêng.

| Nhóm tài nguyên | Dấu hiệu sau nhiều vòng start/stop | Nguyên nhân thường gặp |
|---|---|---|
| Heap object | Lượng heap sống sau GC tăng dần; histogram xuất hiện nhiều object thuộc instance cũ | Listener chưa unregister, static collection giữ object, task queue còn tham chiếu |
| Metaspace/class loader | Số class loader hoặc lượng metaspace tăng qua mỗi lần reload | Thread context class loader, static reference, JDBC driver hoặc logging registry giữ class loader |
| Direct/mapped buffer | Direct memory hoặc số buffer không trở về vùng ổn định | ByteBuffer/native buffer không được release, cache không giới hạn, channel chưa đóng |
| Thread/executor | Số thread tăng theo số vòng; thread cũ vẫn ở trạng thái RUNNABLE, WAITING hoặc TIMED_WAITING | Executor không shutdown, scheduler còn task, thread không thoát khỏi vòng lặp hoặc giữ context class loader |
| File descriptor/socket | Số descriptor mở tăng; nhiều socket ở trạng thái ESTABLISHED, CLOSE_WAIT hoặc TIME_WAIT bất thường | Socket, file, channel, HTTP response body hoặc server listener chưa đóng |
| Connection pool | Pool cũ còn active connection, pool mới được tạo thêm sau mỗi lần restart | Pool không close, datasource bị giữ bởi singleton, connection không được trả về |
| Queue/buffer | Số phần tử hoặc dung lượng retained tăng sau mỗi lần dừng | Consumer chưa dừng, producer tiếp tục ghi, queue giữ payload hoặc callback |
| Tài nguyên hệ thống khác | CPU cleanup kéo dài, timer hoặc scheduled task tiếp tục chạy | Job không cancel, retry loop còn hoạt động, callback đăng ký nhiều lần |

Không phải mọi số đo tăng đều là rò rỉ. JVM có thể giữ heap đã cấp phát để tái sử dụng, JIT tạo code cache, DNS/HTTP client có cache hữu hạn và hệ điều hành giữ socket trong trạng thái TIME_WAIT một khoảng thời gian. Điều cần tìm là tài nguyên thuộc vòng đời đã kết thúc nhưng vẫn được giữ, hoặc một xu hướng tăng không đạt trạng thái ổn định sau khi workload và thời gian chờ được giữ cố định.

## 2. Xác định phạm vi và chủ sở hữu tài nguyên

Trước khi viết test, lập danh sách tài nguyên mà một application instance tạo ra. Với mỗi tài nguyên, ghi rõ ai cấp phát, ai đóng, tín hiệu xác nhận đã đóng và cách quan sát.

| Tài nguyên | Chủ sở hữu điển hình | Bằng chứng đã thu hồi |
|---|---|---|
| Database pool | Application context hoặc datasource manager | Pool ở trạng thái closed; active connection bằng 0; worker thread của pool đã kết thúc |
| HTTP client | Service/client registry | Client đã close; connection manager không còn lease; selector/evictor thread đã dừng |
| Executor/scheduler | Module tạo executor | `isShutdown()` và `isTerminated()` đúng; không còn task của instance |
| Consumer/subscription | Message listener container | Không nhận message mới; consumer đã unsubscribe; callback đang chạy đã drain |
| Server socket/listener | Web server hoặc network module | Listener đóng; port không còn được process giữ; acceptor thread kết thúc |
| File/channel | Thành phần mở file | Channel đóng; descriptor không còn trong registry của instance |
| Direct buffer/cache | Buffer manager hoặc cache | Số buffer đang giữ và dung lượng retained trở về mức nền đã định nghĩa |
| Hook/listener đăng ký toàn cục | Thành phần đăng ký | Đã unregister khỏi registry; registry không còn tham chiếu instance cũ |

Tài nguyên cần một chủ sở hữu vòng đời rõ ràng. Nếu nhiều module cùng nghĩ mình sở hữu việc đóng một pool hoặc executor, việc cleanup dễ bị bỏ sót hoặc gọi lặp gây lỗi. Có thể dùng resource registry trong test để ghi nhận mỗi lần acquire/release, gắn resource với `instanceId` và báo cáo tài nguyên còn mở khi shutdown kết thúc.

Phân biệt tài nguyên riêng của instance với tài nguyên dùng chung của tiến trình. Logging backend, metrics registry hoặc shared HTTP client có thể được giữ sống qua nhiều lần tạo application context. Khi đó test cần xác nhận instance đã gỡ đăng ký hoặc trả lại lease, còn shared resource vẫn ở trạng thái hợp lệ. Không yêu cầu shared resource về 0 nếu thiết kế chủ đích giữ nó suốt vòng đời process.

## 3. Thiết kế vòng kiểm thử lặp lại

Một vòng kiểm thử tốt cần lặp lại đúng quy trình mà hệ thống thực hiện khi triển khai hoặc reload:

1. Tạo một application instance mới với định danh riêng.
2. Gọi startup và chờ điều kiện readiness thật sự, không chỉ chờ hàm `start()` trả về.
3. Gửi workload đại diện để kích hoạt các tài nguyên thường được tạo lười, như kết nối database, HTTP connection, cache entry, scheduler task và consumer.
4. Dừng nhận công việc mới, drain request/message đang chạy và gọi graceful shutdown.
5. Chờ các thread, pool, socket và tác vụ nền thuộc instance kết thúc trong giới hạn thời gian.
6. Chụp snapshot tài nguyên sau shutdown và ghi lại trạng thái của resource registry.
7. Tạo instance tiếp theo trong cùng JVM để kiểm tra xem tài nguyên của instance trước có bị giữ lại hay không.

Điểm quan trọng là tạo instance mới trong cùng tiến trình JVM. Nếu mỗi vòng đều khởi chạy một process mới rồi kết thúc process đó, hệ điều hành sẽ thu hồi phần lớn tài nguyên cấp process và có thể che mất rò rỉ do static reference, thread hoặc class loader trong một JVM sống lâu. Kiểm thử process restart vẫn hữu ích, nhưng cần bổ sung cho bài kiểm thử lặp vòng đời trong cùng process.

Không phải framework nào cũng hỗ trợ gọi `start()` rồi `stop()` trên cùng một object nhiều lần. Trừ khi contract của framework cho phép, hãy tạo application context mới ở mỗi vòng, đóng context cũ hoàn toàn rồi mới tạo context kế tiếp. Nếu có yêu cầu reload cùng một instance, viết một test riêng cho hành vi đó.

### 3.1. Warm-up và baseline

Nếu lấy snapshot ngay từ vòng đầu, test có thể báo nhầm rò rỉ do class loading, JIT compilation, tạo thread nội bộ, khởi tạo TLS hoặc cache hợp lệ. Vì vậy:

- Khởi động test harness và các công cụ quan sát trước khi lấy baseline.
- Chạy một số vòng warm-up để kích hoạt code path và cache dự kiến.
- Dùng workload có số request, kích thước payload, mức concurrency và thời gian chờ tương đương ở mỗi vòng.
- Sau warm-up, lấy nhiều snapshot ở trạng thái ổn định để xác định vùng nền thay vì dựa vào một điểm đo duy nhất.
- Ghi riêng tài nguyên nền của test runner và tài nguyên do application instance tạo ra.

Không loại bỏ mọi mức tăng sau warm-up như một điều bình thường. Cache có thể tăng đến một giới hạn rồi ổn định; nếu số entry hoặc dung lượng cache tiếp tục tăng theo từng vòng, cần kiểm tra chính sách eviction và key cardinality.

### 3.2. Số vòng và thời gian chờ

Số vòng cần đủ lớn để xu hướng tăng có thể phân biệt với nhiễu. Có thể dùng một số vòng nhỏ trong pull request để phát hiện lỗi rõ ràng, nhiều vòng hơn trong CI integration test và một bài soak test dài hơn theo lịch. Chọn số vòng dựa trên thời gian chạy, tốc độ rò rỉ cần phát hiện và mức dao động của môi trường.

Sau khi gọi shutdown, không chụp snapshot ngay lập tức. Chờ các điều kiện kết thúc có ý nghĩa như executor terminated, consumer stopped, pool closed và resource registry không còn resource đang mở. Có thể dùng một khoảng settle time có giới hạn cho GC, Cleaner hoặc hệ điều hành, nhưng không dùng sleep cố định làm bằng chứng duy nhất rằng tài nguyên đã được thu hồi.

## 4. Đo các nhóm tài nguyên trong JVM và container

Nên kết hợp metric ở cấp ứng dụng, JMX/JVM và hệ điều hành. Mỗi nguồn trả lời một câu hỏi khác nhau: ứng dụng biết resource nào thuộc instance; JVM cho biết trạng thái heap, thread và buffer pool; hệ điều hành cho biết process đang giữ bao nhiêu descriptor và tài nguyên native.

### 4.1. Heap và đối tượng còn sống

Theo dõi `MemoryMXBean` và `MemoryPoolMXBean` để quan sát heap used, committed, max, old generation và non-heap. Để tìm leak, quan tâm đến lượng object còn sống sau khi workload kết thúc và sau các chu kỳ GC phù hợp. Heap committed có thể không giảm dù object đã được thu hồi; đây không tự động là leak.

Khi nghi ngờ heap leak:

- So sánh histogram class ở các mốc sau cùng một số vòng lặp.
- Tìm loại object tăng đều, chẳng hạn listener, task, request context, cache entry hoặc application context cũ.
- Dùng heap dump và đường dẫn GC root để tìm tham chiếu đang giữ object.
- Kiểm tra static map, ThreadLocal, callback registry, executor queue và thread context class loader.

`System.gc()` chỉ là gợi ý cho JVM và không bảo đảm một lượng object cụ thể được thu hồi. Nếu dùng trong bài kiểm thử chẩn đoán, hãy coi nó là một bước hỗ trợ tạo snapshot, không phải điều kiện chứng minh đã hết leak. Không đưa `System.gc()` vào luồng shutdown production để che triệu chứng.

### 4.2. Non-heap và direct buffer

Theo dõi metaspace, compressed class space, code cache và các vùng non-heap. Với `ByteBuffer.allocateDirect()` hoặc thư viện native, heap dump có thể không phản ánh đầy đủ dung lượng đang giữ. `BufferPoolMXBean` cung cấp số lượng buffer, tổng capacity và memory used cho các pool như `direct` và `mapped`.

Nếu direct memory tăng sau mỗi vòng:

- Xác định ai tạo buffer và buffer được chia sẻ hay sở hữu riêng theo request/instance.
- Kiểm tra channel, selector, native wrapper và thư viện có cơ chế release riêng.
- Kiểm tra cache buffer có giới hạn dung lượng và eviction hay không.
- Dùng Native Memory Tracking (NMT) khi JVM được khởi chạy với cấu hình hỗ trợ để xem xu hướng native allocation.

Không giả định mọi direct buffer được giải phóng đồng bộ ngay khi gọi `close()` trên đối tượng bao quanh. Một số thư viện dùng Cleaner hoặc pool riêng; cần đo theo contract của thư viện và chờ điều kiện giải phóng có thể quan sát.

### 4.3. Thread và executor

`ThreadMXBean` cung cấp số thread platform đang sống, peak thread count và tổng số thread đã được tạo. So sánh số thread sau mỗi lần shutdown với baseline; nếu số lượng tăng theo chu kỳ, lấy thread dump và phân loại theo tên, stack trace, state và context class loader.

Các dấu hiệu thường gặp:

- Tên thread chứa prefix của pool hoặc instance cũ vẫn còn sau khi stop.
- Thread scheduler vẫn chờ đến lần chạy kế tiếp vì task chưa cancel.
- Thread bị giữ ở socket read, queue take hoặc latch do shutdown không phát tín hiệu kết thúc.
- Thread context class loader trỏ đến class loader của application context đã đóng.
- Executor báo shutdown nhưng chưa terminated vì một task không phản hồi interrupt.

`ThreadMXBean` chủ yếu quan sát platform thread. Nếu ứng dụng dùng virtual thread, bổ sung metric hoặc sự kiện JFR phù hợp với JDK đang chạy và instrumentation ở tầng ứng dụng; không suy ra số virtual thread chỉ từ `getThreadCount()`.

Một thread có trạng thái WAITING không tự động là leak. Điều cần xác minh là thread có thuộc instance đã dừng hay không, có còn công việc hợp lệ không và có thể kết thúc theo shutdown deadline hay không.

### 4.4. File descriptor và socket

Trên nền tảng Unix, `com.sun.management.UnixOperatingSystemMXBean` có thể cung cấp số file descriptor đang mở và giới hạn tối đa. Có thể đối chiếu với `/proc/<pid>/fd` trên Linux hoặc công cụ hệ điều hành tương đương. Số descriptor tổng có thể dao động do log rotation, DNS, metric exporter hoặc test runner, vì vậy hãy phân loại descriptor theo loại và chủ sở hữu khi có thể.

Kiểm tra riêng socket và listener:

- Listener server phải đóng và không còn accept thread của instance.
- Client socket phải được trả về pool hoặc đóng khi pool dừng.
- HTTP response body/stream phải được consume hoặc close để connection được trả lại.
- Socket ở `CLOSE_WAIT` có thể chỉ ra ứng dụng chưa đóng phía local sau khi peer đóng.
- `TIME_WAIT` thường do TCP stack quản lý sau khi kết nối đóng; số lượng TIME_WAIT đơn lẻ không chứng minh ứng dụng giữ file descriptor.

Đối chiếu số descriptor tổng với danh sách descriptor và socket để tránh kết luận sai từ một con số. Trong container, giới hạn file descriptor có thể khác giới hạn của host; đo trong đúng namespace và giới hạn mà process thực sự sử dụng.

### 4.5. Connection pool, queue và cache

Đo các metric ở cấp thư viện nếu có: total, active, idle, pending, acquisition timeout và số lần tạo/đóng connection. Sau khi instance dừng, pool do instance sở hữu cần đóng và không còn active lease. Nếu pool dùng chung, số connection có thể vẫn khác 0 nhưng số lease của instance phải về 0.

Với queue và buffer, theo dõi cả số phần tử lẫn dung lượng byte. Một queue có ít phần tử nhưng giữ payload lớn vẫn có thể gây áp lực heap. Kiểm tra producer đã dừng trước consumer, task đang chờ đã được cancel hoặc drain và callback không còn giữ request context.

Cache hợp lệ có thể giữ dữ liệu qua nhiều vòng. Đặt giới hạn entry/byte, TTL hoặc eviction policy và kiểm tra cache đạt plateau. Nếu mỗi instance tạo namespace riêng, xác minh namespace cũ được xóa khi instance đóng hoặc có thời hạn hết hạn rõ ràng.

### 4.6. CPU và thời gian cleanup

CPU không phải tài nguyên thường được “giải phóng” giống socket, nhưng CPU cao kéo dài sau shutdown có thể cho thấy retry loop, scheduler hoặc cleanup task vẫn chạy. Ghi thời lượng startup, thời lượng drain, thời lượng close từng resource và process CPU time trước/sau từng vòng.

Nếu shutdown thường xuyên chạm deadline hoặc CPU tiếp tục tăng sau khi readiness đã false, kiểm tra task nền, callback và retry policy. Không chỉ đo tổng thời gian dừng; cần biết bước nào giữ tiến trình lâu nhất.

## 5. Snapshot tài nguyên bằng Java

Ví dụ dưới đây minh họa cách lấy một số chỉ số JVM bằng API quản trị. Chỉ số file descriptor được đọc khi nền tảng hỗ trợ; giá trị `-1` biểu thị không có dữ liệu. Metric connection pool cần được lấy từ adapter của thư viện đang dùng.

```java
import java.lang.management.BufferPoolMXBean;
import java.lang.management.ManagementFactory;
import java.lang.management.MemoryMXBean;
import java.lang.management.ThreadMXBean;
import java.util.List;

import com.sun.management.UnixOperatingSystemMXBean;

public final class RuntimeSnapshot {
    public final long heapUsedBytes;
    public final long directBufferBytes;
    public final long directBufferCount;
    public final int livePlatformThreads;
    public final long totalStartedThreads;
    public final long openFileDescriptors;

    private RuntimeSnapshot(
            long heapUsedBytes,
            long directBufferBytes,
            long directBufferCount,
            int livePlatformThreads,
            long totalStartedThreads,
            long openFileDescriptors) {
        this.heapUsedBytes = heapUsedBytes;
        this.directBufferBytes = directBufferBytes;
        this.directBufferCount = directBufferCount;
        this.livePlatformThreads = livePlatformThreads;
        this.totalStartedThreads = totalStartedThreads;
        this.openFileDescriptors = openFileDescriptors;
    }

    public static RuntimeSnapshot capture() {
        MemoryMXBean memory = ManagementFactory.getMemoryMXBean();
        ThreadMXBean threads = ManagementFactory.getThreadMXBean();

        long directBytes = 0;
        long directCount = 0;
        List<BufferPoolMXBean> pools =
                ManagementFactory.getPlatformMXBeans(BufferPoolMXBean.class);
        for (BufferPoolMXBean pool : pools) {
            if ("direct".equals(pool.getName())) {
                directBytes = Math.max(0, pool.getMemoryUsed());
                directCount = pool.getCount();
                break;
            }
        }

        long openFiles = -1;
        java.lang.management.OperatingSystemMXBean os =
                ManagementFactory.getOperatingSystemMXBean();
        if (os instanceof UnixOperatingSystemMXBean) {
            openFiles = ((UnixOperatingSystemMXBean) os)
                    .getOpenFileDescriptorCount();
        }

        return new RuntimeSnapshot(
                memory.getHeapMemoryUsage().getUsed(),
                directBytes,
                directCount,
                threads.getThreadCount(),
                threads.getTotalStartedThreadCount(),
                openFiles);
    }
}
```

Snapshot này không thay thế resource registry hoặc metric của connection pool. `heapUsedBytes` chịu ảnh hưởng của GC và workload; `livePlatformThreads` bao gồm cả thread của JVM và test harness; `openFileDescriptors` có thể dao động vì hoạt động của process. Hãy dùng snapshot để theo dõi xu hướng, rồi kết hợp với thread dump, descriptor listing và metric gắn với instance để tìm chủ sở hữu.

Có thể bổ sung một adapter cho pool:

```java
public interface PoolProbe {
    int totalConnections();
    int activeConnections();
    int idleConnections();
    int pendingAcquires();
}
```

Nếu pool đóng cùng application context và metric object không còn truy cập được sau shutdown, hãy lưu số liệu cuối cùng vào test recorder trước khi close hoặc expose một registry chỉ dùng trong test. Không giữ pool cũ sống chỉ để đọc metric vì chính test harness có thể tạo ra leak.

## 6. Ví dụ vòng lặp kiểm thử với JUnit

Ví dụ sau mô tả cấu trúc của một integration test. `ApplicationFactory`, `ManagedApplication`, `PoolProbe` và `ResourceTracker` là adapter theo ứng dụng cụ thể; chúng cần được nối với lifecycle API và instrumentation của dự án.

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.time.Duration;
import java.util.ArrayList;
import java.util.List;

import org.junit.jupiter.api.Test;

class RepeatedLifecycleLeakTest {
    private static final int CYCLES = 30;
    private static final Duration START_TIMEOUT = Duration.ofSeconds(30);
    private static final Duration STOP_TIMEOUT = Duration.ofSeconds(20);

    private final ApplicationFactory factory = TestEnvironment.factory();
    private final ResourceTracker tracker = TestEnvironment.resourceTracker();

    @Test
    void repeatedStartStopDoesNotAccumulateOwnedResources() throws Exception {
        TestEnvironment.initializeInstrumentation();

        // Warm up class loading, JIT, pools and representative code paths.
        for (int i = 0; i < 3; i++) {
            runOneCycle("warmup-" + i);
        }
        TestEnvironment.awaitStableBaseline();

        RuntimeSnapshot baseline = RuntimeSnapshot.capture();
        List<RuntimeSnapshot> afterStop = new ArrayList<>();

        for (int i = 0; i < CYCLES; i++) {
            String instanceId = "leak-cycle-" + i;
            afterStop.add(runOneCycle(instanceId));
        }

        TestEnvironment.assertNoUnboundedGrowth(baseline, afterStop);
    }

    private RuntimeSnapshot runOneCycle(String instanceId) throws Exception {
        tracker.beginInstance(instanceId);
        ManagedApplication app = factory.create(instanceId);

        try {
            app.start();
            assertTrue(app.awaitReady(START_TIMEOUT),
                    "Application did not become ready: " + instanceId);
            TestEnvironment.exerciseRepresentativeWorkload(app);
        } finally {
            // stop() must also be safe after partial startup failure.
            app.stop(STOP_TIMEOUT);
        }

        assertTrue(app.awaitTerminated(STOP_TIMEOUT),
                "Application did not terminate: " + instanceId);
        assertEquals(0, tracker.openResourceCount(instanceId),
                "Resources still owned by " + instanceId + ": "
                        + tracker.describeOpenResources(instanceId));
        assertEquals(0, app.finalPoolMetrics().activeConnections());
        assertEquals(0, app.finalPoolMetrics().pendingAcquires());
        TestEnvironment.awaitOwnedThreadsExit(instanceId, STOP_TIMEOUT);
        TestEnvironment.awaitResourceSettle();
        RuntimeSnapshot snapshot = RuntimeSnapshot.capture();
        tracker.endInstance(instanceId);
        return snapshot;
    }
}
```

Đây là skeleton để thể hiện các điểm đồng bộ cần có, không phải một test có thể biên dịch nguyên trạng khi chưa định nghĩa adapter của dự án. Đặc biệt, `stop()` phải an toàn sau startup một phần; `finalPoolMetrics()` cần trả snapshot metric đã ghi trước khi pool đóng; `ResourceTracker` phải theo dõi tài nguyên thật ở thời điểm acquire/release; `awaitOwnedThreadsExit()` cần lọc thread theo owner hoặc prefix có kiểm soát thay vì yêu cầu toàn JVM không còn thread. Nếu `factory.create()` tự cấp phát tài nguyên, hãy bắt đầu tracking trước bước tạo và bảo đảm factory rollback khi constructor/factory thất bại.

Trong test thực tế, hãy đảm bảo cleanup trong `finally` để nếu assertion hoặc workload thất bại, instance hiện tại vẫn được dừng. Ví dụ trên gọi `stop()` trong `finally`; adapter cần hỗ trợ cleanup an toàn sau startup một phần. Một test leak detector không được tự tạo thêm leak khi chính nó gặp lỗi.

## 7. Đánh giá xu hướng thay vì một snapshot đơn lẻ

Đặt baseline `B` sau warm-up. Gọi `S(i)` là snapshot sau khi vòng thứ `i` đã dừng và settle. Với một chỉ số như số descriptor hoặc dung lượng direct buffer, tính:

\[
\Delta_i = S(i) - B
\]

Nếu `Δ` tăng theo từng vòng và không đạt plateau, đó là dấu hiệu cần điều tra. Có thể tính thêm slope gần đúng:

\[
\text{slope} = \frac{S(n)-S(k)}{n-k}
\]

trên một đoạn vòng lặp sau warm-up. Slope dương kéo dài cho thấy tăng trưởng theo chu kỳ; slope gần 0 sau một giai đoạn tăng có thể phù hợp với cache hoặc pool có giới hạn. Đây là tín hiệu sàng lọc, không phải kết luận tự động.

Áp dụng tiêu chí khác nhau cho từng loại metric:

| Metric | Tiêu chí sau shutdown |
|---|---|
| Resource registry theo instance | Phải bằng 0 resource còn mở; nếu không, báo lỗi với tên và owner |
| Active connection/lease thuộc instance | Bằng 0; shared pool có thể vẫn còn idle connection theo thiết kế |
| Pending task/request/message của instance | Bằng 0 hoặc có trạng thái drain đã được định nghĩa rõ |
| Thread thuộc instance | Không còn thread sống sau deadline; nếu có, lưu stack trace và owner |
| File descriptor thuộc instance | Đóng hết; số descriptor tổng của process trở về vùng nền trong tolerance đã cấu hình |
| Direct buffer/native memory | Không tăng vô hạn; xác minh buffer pool hoặc native allocation đạt plateau |
| Heap sau GC | Không có xu hướng retained object tăng theo số vòng; xác minh bằng histogram/heap dump khi cần |
| Metaspace/class loader | Không tăng theo mỗi lần tạo context đã đóng; tìm class loader cũ còn được giữ |
| Startup/shutdown duration | Không tăng dần bất thường; ghi riêng bước chậm và timeout |

Không dùng một ngưỡng byte hoặc thread chung cho mọi ứng dụng. Ngưỡng phải dựa trên baseline của môi trường CI, kích thước workload, phiên bản JDK, agent giám sát và giới hạn container. Với metric có nhiễu, dùng median hoặc percentile của nhiều snapshot và tolerance được cấu hình rõ. Với invariant như resource registry còn mở hoặc active lease sau khi stop, nên fail ngay thay vì chỉ cảnh báo slope.

Một cách trực quan là vẽ mỗi metric theo số vòng lặp, đồng thời đánh dấu baseline và ngưỡng cho phép. Đường tăng tuyến tính thường gợi ý mỗi vòng giữ lại một lượng tài nguyên; đường tăng rồi phẳng có thể là cache hoặc pool đã đạt giới hạn; dao động quanh baseline có thể là nhiễu runtime. Cần kiểm tra loại tài nguyên và owner trước khi kết luận.

## 8. Kiểm thử các đường lỗi và tình huống cạnh tranh

Chỉ kiểm tra startup thành công rồi shutdown bình thường là chưa đủ. Rò rỉ thường xuất hiện khi một bước thất bại giữa chừng hoặc shutdown chạy trong lúc tài nguyên vẫn bận.

| Tình huống | Cách tạo lỗi kiểm thử | Điều cần xác minh |
|---|---|---|
| Startup thất bại sau khi cấp phát một phần | Làm bước thứ N ném exception sau khi mở pool/socket/executor | Các bước đã thử khởi tạo được rollback theo thứ tự ngược; không còn resource của instance |
| Dependency không sẵn sàng | Tắt database/broker hoặc làm DNS/connect timeout | Retry có deadline; startup không mở readiness; cleanup hoàn tất |
| Shutdown khi có request đang chạy | Giữ một request trong thời gian xác định rồi gọi stop | Không nhận request mới; request đang chạy được drain hoặc bị hủy theo policy; pool không đóng quá sớm |
| Shutdown khi consumer đang xử lý message | Giữ handler ở trạng thái đang chạy rồi stop | Consumer ngừng nhận message mới; ack/nack/retry tuân theo contract; handler được drain |
| Stop gọi hai lần | Gọi `stop()` liên tiếp hoặc gửi hai tín hiệu dừng trong test | Cleanup idempotent; không tạo exception che lỗi gốc hoặc đóng nhầm shared resource |
| Timeout trong cleanup | Tạo task không phản hồi interrupt hoặc socket chậm đóng | Shutdown tuân thủ deadline chung; ghi rõ tài nguyên còn lại và hành động cuối cùng |
| Start/stop cạnh tranh | Gọi stop khi startup chưa hoàn tất hoặc hai lệnh lifecycle đến gần nhau | State transition được tuần tự hóa; không để listener mở sau khi đã chuyển STOPPING |
| Restart liên tiếp | Tạo nhiều context mới trong cùng JVM | Không tích lũy listener, thread, class loader, connection hoặc registration cũ |
| Cleanup của một resource ném lỗi | Cho một `close()` thất bại nhưng các resource khác vẫn đóng được | Tiếp tục cleanup phần còn lại; lỗi cleanup được ghi nhận và không che nguyên nhân startup/shutdown ban đầu |

Với startup failure injection, nên thử lỗi ở nhiều vị trí khác nhau: sau khi tạo executor, sau khi mở database pool, sau khi đăng ký listener và ngay trước khi readiness true. Điều này kiểm tra rollback của từng prefix trong dependency order, thay vì chỉ kiểm tra một đường lỗi cố định.

## 9. Công cụ chẩn đoán khi test phát hiện tăng trưởng

Khi test báo tăng trưởng, lưu snapshot, log và artifact chẩn đoán theo `instanceId` và số vòng. Không chỉ ghi một dòng “memory leak”; cần đủ dữ liệu để so sánh trước/sau.

### 9.1. Thread dump và JMX

Lấy thread dump ở baseline và sau một số vòng cuối. So sánh tên thread, stack trace, state và context class loader. Nếu thread có prefix giống nhau xuất hiện lặp lại, truy ngược về nơi tạo executor hoặc scheduler. Dùng `ThreadMXBean` để lấy ID và stack trace của thread còn sống khi cần.

JMX có thể cung cấp heap, non-heap, buffer pool, thread và metric từ thư viện pool. Hãy gắn nhãn metric với application instance hoặc resource owner ở tầng ứng dụng để phân biệt thread của JVM, agent giám sát và thread do module tạo.

### 9.2. Java Flight Recorder

JFR giúp quan sát allocation, GC, thread start/end, file I/O, socket I/O và thời gian CPU. Có thể bật recording trong một lần soak test hoặc tạo recording ngắn quanh các vòng lặp cuối. Dùng sự kiện để xác định code path nào liên tục cấp phát object hoặc tạo thread/socket.

Ví dụ khởi chạy một tiến trình kiểm thử với recording:

```bash
java -XX:StartFlightRecording=filename=repeat-lifecycle.jfr,settings=profile,dumponexit=true -jar lifecycle-leak-test.jar
```

Tên option và khả năng ghi sự kiện phụ thuộc phiên bản JDK. Hãy kiểm tra `java -version` và cấu hình JFR của runtime trong CI; recording profile có thể tăng overhead và tạo file lớn.

### 9.3. Native Memory Tracking

Nếu nghi ngờ native memory hoặc metaspace, bật Native Memory Tracking khi khởi chạy JVM, ví dụ `-XX:NativeMemoryTracking=summary`. Sau khi tiến trình ổn định, tạo baseline và so sánh sau các vòng lặp bằng `jcmd`:

```bash
jcmd <pid> VM.native_memory baseline
jcmd <pid> VM.native_memory summary
jcmd <pid> VM.native_memory summary.diff
```

NMT có overhead và không theo dõi mọi allocation native của mọi thư viện bên thứ ba. Dùng nó để khoanh vùng xu hướng, sau đó đối chiếu với metric của thư viện, profiler native hoặc công cụ hệ điều hành.

### 9.4. Heap dump và class histogram

Khi heap retained tăng, lấy class histogram ở cùng điều kiện workload và sau cùng số vòng. Nếu một loại object tăng đều, tạo heap dump để xem đường dẫn từ GC root. Chú ý các collection static, ThreadLocal, listener registry, callback và queue. Với ứng dụng reload module hoặc plugin, kiểm tra class loader cũ có còn được tham chiếu bởi thread hoặc registry toàn cục không.

Heap dump và recording có thể chứa dữ liệu nhạy cảm trong payload hoặc object graph. Chỉ lưu artifact trong nơi kiểm thử được kiểm soát, giới hạn quyền truy cập và thời gian lưu theo chính sách của dự án.

## 10. Đọc kết quả và truy nguyên nguyên nhân

Khi một metric tăng, hãy xác định nó thuộc loại tài nguyên nào, owner nào tạo ra và thời điểm nào trong vòng đời nó được cấp phát. Một quy trình điều tra có thể đi theo thứ tự:

1. Xác nhận workload, số vòng, JDK, giới hạn container và instrumentation giống nhau giữa các lần chạy.
2. Xác định metric tăng là heap, native, thread, descriptor, connection, queue hay CPU cleanup.
3. So sánh snapshot ngay sau startup, sau workload và sau shutdown để khoanh vùng giai đoạn tài nguyên bị giữ.
4. Dùng owner registry, thread dump, descriptor listing, pool metric hoặc heap/native profiler để tìm resource cụ thể.
5. Truy ngược nơi acquire/create và xác định nhánh cleanup tương ứng có được gọi hay không.
6. Sửa lifecycle owner, thêm assertion hồi quy và chạy lại cùng workload trong cùng điều kiện.

Ví dụ: nếu số thread tăng đúng một thread sau mỗi vòng, so sánh tên và stack trace của các thread mới. Nếu tất cả đều là `cache-refresh-*`, tìm scheduler hoặc executor tạo bởi cache module và xác minh `shutdown()` cùng `awaitTermination()` được gọi. Nếu số thread không tăng nhưng direct memory tăng, xem `BufferPoolMXBean` và NMT; kiểm tra buffer cache hoặc native client có giữ buffer sau khi application context đóng.

Nếu số descriptor tăng nhưng pool active bằng 0, phân loại descriptor. Có thể HTTP client đã trả lease nhưng một server socket hoặc file stream khác vẫn mở. Nếu heap sau GC tăng nhưng descriptor và thread ổn định, tìm retained object, listener và class loader. Mỗi loại dấu hiệu cần công cụ phù hợp; không kết luận mọi rò rỉ từ heap usage.

## 11. Đưa kiểm thử vào CI và vận hành

Nên chia test thành các mức để cân bằng tốc độ và độ nhạy:

- **Pull request:** vài vòng lặp với workload nhỏ, kiểm tra invariant như không còn resource registry, active lease hoặc thread thuộc instance.
- **CI integration:** nhiều vòng trong cùng JVM, dùng dependency thật hoặc container test, thu thập snapshot sau từng vòng và kiểm tra xu hướng.
- **Nightly/soak:** số vòng lớn hơn, thời gian chạy dài, workload có concurrency và payload đa dạng; lưu JFR/NMT khi cần.
- **Pre-release:** chạy trong giới hạn CPU, memory, file descriptor và grace period tương tự môi trường triển khai để xác minh hành vi khi gần ngưỡng.

Mỗi lần chạy nên lưu phiên bản ứng dụng, JDK, hệ điều hành/container, giới hạn tài nguyên, cấu hình pool, số vòng, workload, baseline, snapshot cuối và artifact chẩn đoán. Nếu CI dùng agent hoặc profiler, hãy giữ cấu hình đó ổn định giữa các lần so sánh.

Không để test thất bại chỉ vì một snapshot heap đơn lẻ dao động. Thay vào đó, fail cứng với invariant vi phạm và dùng xu hướng nhiều vòng cho metric chịu nhiễu. Khi phát hiện leak, báo rõ metric, baseline, giá trị sau từng vòng hoặc slope, owner nghi vấn và artifact cần xem. Một cảnh báo có thể hành động được sẽ giúp người sửa tìm đúng resource nhanh hơn.

## 12. Checklist hoàn tất

Trước khi coi bài kiểm thử startup/shutdown lặp lại là đáng tin cậy, hãy xác minh:

- [ ] Mỗi tài nguyên có owner, thao tác acquire/release và bằng chứng cleanup.
- [ ] Test tạo application context mới trong cùng JVM qua nhiều vòng.
- [ ] Workload kích hoạt các tài nguyên được tạo lười và giống nhau giữa các vòng.
- [ ] Warm-up và baseline được đo sau khi instrumentation đã sẵn sàng.
- [ ] Shutdown chờ drain, pool close, executor termination và resource registry hoàn tất.
- [ ] Heap, non-heap, direct buffer, thread, file descriptor, socket và pool được quan sát bằng nguồn phù hợp.
- [ ] Shared resource được phân biệt với resource riêng của instance.
- [ ] Tiêu chí đánh giá dùng invariant và xu hướng qua nhiều snapshot, có tolerance theo môi trường.
- [ ] Có test startup thất bại giữa chừng, stop lặp lại, request/message đang chạy và cleanup timeout.
- [ ] Khi phát hiện tăng trưởng, test lưu đủ log, snapshot, thread dump hoặc recording để truy nguyên.
- [ ] Test harness luôn cleanup instance hiện tại ngay cả khi assertion hoặc workload thất bại.

Một kiểm thử tốt không chỉ chứng minh ứng dụng dừng mà còn chứng minh những tài nguyên thuộc instance đã dừng không tiếp tục sống qua vòng tiếp theo. Khi lặp lại cùng workload trong cùng JVM và theo dõi xu hướng theo từng vòng, nhóm phát triển có thể phát hiện sớm leak ở heap, native memory, thread, socket, pool và các thành phần nền trước khi chúng trở thành sự cố production.
