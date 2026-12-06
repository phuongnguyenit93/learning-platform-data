# ManagementFactory và các MXBean về bộ nhớ, luồng, lớp, biên dịch, GC

## Mục tiêu bài học

Sau bài này, bạn có thể:

- Giải thích vai trò của `java.lang.management` và `ManagementFactory` trong việc quan sát JVM đang chạy.
- Phân biệt platform MXBean, MBean server và JMX client; truy cập MXBean local hoặc qua kết nối quản trị từ xa.
- Đọc heap/non-heap usage, memory pool, peak usage và collection usage.
- Thiết lập memory threshold khi pool hỗ trợ và nhận notification khi vượt ngưỡng.
- Theo dõi số lượng thread, CPU time, stack snapshot và phát hiện deadlock bằng `ThreadMXBean`.
- Theo dõi class loading/unloading và thời gian JIT compilation bằng các MXBean tương ứng.
- Đọc collection count/time của từng garbage collector và hiểu giới hạn của các counter.
- Thiết kế một bộ snapshot/metrics an toàn, tránh polling quá dày hoặc tạo overhead lớn.
- Kết hợp MXBean với GC log, JFR, heap dump, thread dump và OS/container metrics để điều tra vấn đề runtime.

## 1. Management API trong JVM

Java cung cấp package `java.lang.management` để ứng dụng và công cụ quản trị truy vấn trạng thái của JVM. Các interface quản lý chuẩn được gọi là **platform MXBean**. MXBean là một dạng MBean được thiết kế để biểu diễn dữ liệu Java theo quy tắc tương thích của JMX.

`ManagementFactory` là lớp factory giúp lấy các platform MXBean và platform MBean server mà JVM cung cấp.

Các interface thường dùng:

| MXBean | Dữ liệu chính |
|---|---|
| `MemoryMXBean` | Heap và non-heap memory usage, pending finalization count trong các JDK còn API này |
| `MemoryPoolMXBean` | Usage, peak, collection usage và threshold của từng memory pool |
| `MemoryManagerMXBean` | Các memory manager và pool mà manager quản lý |
| `GarbageCollectorMXBean` | Collection count và collection time theo collector |
| `ThreadMXBean` | Thread count, peak count, thread info, CPU time, contention và deadlock detection |
| `ClassLoadingMXBean` | Số class đang loaded, tổng class đã load và số class đã unload |
| `CompilationMXBean` | Tên compiler và tổng thời gian compilation nếu runtime hỗ trợ |
| `RuntimeMXBean` | Uptime, start time, input arguments và runtime properties |
| `OperatingSystemMXBean` | Số processor khả dụng và system load average nếu hệ điều hành hỗ trợ |

Một số MXBean đại diện cho một instance duy nhất trong JVM, ví dụ `MemoryMXBean`, `ThreadMXBean` và `ClassLoadingMXBean`. Một số MXBean có nhiều instance, ví dụ `MemoryPoolMXBean` và `GarbageCollectorMXBean`.

### 1.1. Lấy MXBean bằng ManagementFactory

```java
import java.lang.management.ClassLoadingMXBean;
import java.lang.management.CompilationMXBean;
import java.lang.management.GarbageCollectorMXBean;
import java.lang.management.ManagementFactory;
import java.lang.management.MemoryMXBean;
import java.lang.management.MemoryPoolMXBean;
import java.lang.management.ThreadMXBean;

public final class RuntimeOverview {
    public static void print() {
        MemoryMXBean memory = ManagementFactory.getMemoryMXBean();
        ThreadMXBean threads = ManagementFactory.getThreadMXBean();
        ClassLoadingMXBean classes = ManagementFactory.getClassLoadingMXBean();
        CompilationMXBean compiler = ManagementFactory.getCompilationMXBean();

        System.out.println("Heap: " + memory.getHeapMemoryUsage());
        System.out.println("Threads: " + threads.getThreadCount());
        System.out.println("Loaded classes: " + classes.getLoadedClassCount());
        System.out.println("Total loaded: " + classes.getTotalLoadedClassCount());

        if (compiler != null && compiler.isCompilationTimeMonitoringSupported()) {
            System.out.println("Compilation ms: " + compiler.getTotalCompilationTime());
        }

        for (MemoryPoolMXBean pool : ManagementFactory.getMemoryPoolMXBeans()) {
            System.out.println("Pool " + pool.getName() + ": " + pool.getUsage());
        }

        for (GarbageCollectorMXBean gc : ManagementFactory.getGarbageCollectorMXBeans()) {
            System.out.printf("GC %s: count=%d, timeMs=%d%n",
                    gc.getName(), gc.getCollectionCount(), gc.getCollectionTime());
        }
    }
}
```

Đây là snapshot đơn giản. Các MXBean trả về dữ liệu tại thời điểm truy vấn; những giá trị khác nhau được đọc ở các thời điểm hơi khác nhau và không tạo thành một transaction nhất quán trên toàn JVM.

### 1.2. Singleton và nhiều instance

Với MXBean singleton, dùng getter tương ứng như `getMemoryMXBean()` hoặc `getThreadMXBean()`. Với MXBean có nhiều instance, dùng danh sách:

```java
ManagementFactory.getMemoryPoolMXBeans();
ManagementFactory.getMemoryManagerMXBeans();
ManagementFactory.getGarbageCollectorMXBeans();
```

Không giả định tên pool hoặc collector cố định giữa các collector/JDK. Ví dụ tên memory pool của G1 có thể khác Serial GC, Parallel GC, ZGC hoặc Shenandoah.

## 2. Platform MBean server và ObjectName

MXBean có thể được truy cập trực tiếp bằng Java interface hoặc qua JMX MBean server.

```java
import java.lang.management.ManagementFactory;
import javax.management.MBeanServer;

MBeanServer server = ManagementFactory.getPlatformMBeanServer();
```

Platform MBean server đăng ký các platform MXBean bằng ObjectName. Một số ObjectName chuẩn thường gặp:

| MXBean | ObjectName mẫu |
|---|---|
| Memory | `java.lang:type=Memory` |
| Threading | `java.lang:type=Threading` |
| Class loading | `java.lang:type=ClassLoading` |
| Compilation | `java.lang:type=Compilation` |
| Garbage collector | `java.lang:type=GarbageCollector,name=...` |
| Memory pool | `java.lang:type=MemoryPool,name=...` |

Tên instance cụ thể là do runtime cung cấp. Khi cần truy vấn nhiều collector/pool, hãy query theo ObjectName pattern hoặc lấy tên từ MXBean, không tự ghép chuỗi tên collector giả định.

### 2.1. Truy vấn MBean local

```java
import java.lang.management.ManagementFactory;
import javax.management.MBeanServer;
import javax.management.ObjectName;

MBeanServer server = ManagementFactory.getPlatformMBeanServer();
ObjectName pattern = new ObjectName("java.lang:type=GarbageCollector,name=*");

for (ObjectName name : server.queryNames(pattern, null)) {
    System.out.println(name);
}
```

MBean server hữu ích khi cần truy vấn attribute, invoke operation hoặc xây một lớp quản trị dùng chung. Với code Java thông thường, lấy MXBean interface thường dễ đọc và an toàn kiểu hơn.

### 2.2. Truy cập từ xa

JMX remote cho phép một công cụ quản trị kết nối tới MBean server của tiến trình khác. Phía client có thể dùng `JMXConnector` và `ManagementFactory.newPlatformMXBeanProxy()` để tạo proxy cho platform MXBean singleton.

Ví dụ phía client sau khi đã có kết nối được cấu hình:

```java
import java.lang.management.ManagementFactory;
import java.lang.management.MemoryMXBean;
import javax.management.MBeanServerConnection;

MBeanServerConnection connection = /* lay tu JMXConnector */ null;
MemoryMXBean memory = ManagementFactory.newPlatformMXBeanProxy(
        connection,
        ManagementFactory.MEMORY_MXBEAN_NAME,
        MemoryMXBean.class);

System.out.println(memory.getHeapMemoryUsage());
```

Đoạn code trên chỉ minh họa việc tạo proxy; trong ứng dụng thực tế, `connection` phải đến từ một `JMXConnector` đã kết nối và được đóng đúng lifecycle. Với MXBean có nhiều instance, client cần query ObjectName và tạo proxy cho từng instance phù hợp.

Không mở JMX remote endpoint ra mạng công cộng mà không có xác thực, phân quyền và mã hóa đường truyền. JMX có thể cho phép đọc thông tin runtime nhạy cảm hoặc gọi operation thay đổi trạng thái tiến trình. Bảo vệ credentials, giới hạn network access và chỉ cấp quyền tối thiểu.

## 3. MemoryMXBean: heap và non-heap

`MemoryMXBean` cung cấp hai snapshot chính:

```java
import java.lang.management.ManagementFactory;
import java.lang.management.MemoryMXBean;
import java.lang.management.MemoryUsage;

MemoryMXBean bean = ManagementFactory.getMemoryMXBean();
MemoryUsage heap = bean.getHeapMemoryUsage();
MemoryUsage nonHeap = bean.getNonHeapMemoryUsage();

System.out.printf("Heap used=%d committed=%d max=%d%n",
        heap.getUsed(), heap.getCommitted(), heap.getMax());
System.out.printf("Non-heap used=%d committed=%d max=%d%n",
        nonHeap.getUsed(), nonHeap.getCommitted(), nonHeap.getMax());
```

### 3.1. Ý nghĩa các trường MemoryUsage

| Trường | Ý nghĩa |
|---|---|
| `init` | Kích thước ban đầu được yêu cầu cho vùng memory; có thể không xác định |
| `used` | Lượng memory đang được sử dụng theo định nghĩa của memory pool/heap |
| `committed` | Lượng memory JVM đã commit và có thể sử dụng |
| `max` | Mức tối đa có thể sử dụng; có thể không xác định |

Giá trị `-1` có nghĩa runtime không xác định hoặc không hỗ trợ trường đó. Không chuyển `-1` thành zero vì sẽ làm sai dashboard và phép tính.

`used` không phải số byte object còn sống sau một GC đầy đủ. Heap usage có thể gồm object chưa được thu hồi, vùng đã cấp phát và những khác biệt theo collector. Muốn đánh giá live set, cần quan sát sau collection phù hợp hoặc dùng heap analysis.

### 3.2. Heap và non-heap không bằng toàn bộ process memory

Non-heap usage thường bao gồm Metaspace, code cache và một số vùng quản lý runtime theo cách JVM báo cáo. Nó không đại diện đầy đủ cho mọi native allocation, direct buffer, JNI library hoặc RSS.

Để điều tra container memory, kết hợp `MemoryMXBean` với NMT, BufferPoolMXBean, OS process metrics và cgroup metrics.

### 3.3. Yêu cầu GC

`MemoryMXBean.gc()` yêu cầu JVM thực hiện garbage collection tương tự `System.gc()`. Đây là yêu cầu best-effort, không bảo đảm full collection, không bảo đảm object cụ thể được thu hồi ngay và không nên gọi trong vòng giám sát định kỳ.

## 4. MemoryPoolMXBean: theo dõi từng pool

`MemoryPoolMXBean` biểu diễn một memory pool do JVM quản lý. Pool có thể thuộc heap hoặc non-heap; số lượng và tên pool phụ thuộc collector, JDK và implementation.

```java
for (MemoryPoolMXBean pool : ManagementFactory.getMemoryPoolMXBeans()) {
    System.out.printf("name=%s type=%s usage=%s peak=%s collection=%s%n",
            pool.getName(),
            pool.getType(),
            pool.getUsage(),
            pool.getPeakUsage(),
            pool.getCollectionUsage());
}
```

Các phương thức quan trọng:

- `getUsage()`: usage hiện tại của pool.
- `getPeakUsage()`: usage cao nhất kể từ khi khởi động hoặc lần reset peak gần nhất.
- `resetPeakUsage()`: đặt lại peak nếu pool hỗ trợ thao tác này.
- `getCollectionUsage()`: usage sau collection gần nhất có ý nghĩa với pool, nếu được hỗ trợ.
- `getMemoryManagerNames()`: các memory manager quản lý pool.
- `isUsageThresholdSupported()` và `isCollectionUsageThresholdSupported()`: kiểm tra khả năng dùng threshold.

`getCollectionUsage()` có thể trả `null` nếu pool không hỗ trợ hoặc chưa có dữ liệu. Không giả định mọi pool đều có collection usage hoặc threshold.

### 4.1. Usage threshold

Usage threshold là ngưỡng được kiểm tra dựa trên usage hiện tại của một pool. Nếu pool hỗ trợ, có thể đặt threshold:

```java
for (MemoryPoolMXBean pool : ManagementFactory.getMemoryPoolMXBeans()) {
    if (pool.isUsageThresholdSupported()) {
        long thresholdBytes = 256L * 1024 * 1024;
        pool.setUsageThreshold(thresholdBytes);
        System.out.printf("Threshold enabled for %s%n", pool.getName());
    }
}
```

Giá trị ngưỡng phải phù hợp với loại pool và memory budget. Một pool có `max == -1` vẫn có thể hỗ trợ threshold; hãy đặt ngưỡng theo policy ứng dụng thay vì luôn tính từ `max`.

Khi usage vượt threshold, JVM có thể phát sinh memory notification. Notification không phải cảnh báo rằng OutOfMemoryError chắc chắn sắp xảy ra; nó là tín hiệu để hệ thống giám sát đánh giá xu hướng.

### 4.2. Collection usage threshold

Collection usage threshold kiểm tra usage sau collection gần nhất. Nó hữu ích để quan sát mức memory còn lại sau khi collector đã thu hồi những object có thể thu hồi trong pha đó.

Chỉ đặt nếu `isCollectionUsageThresholdSupported()` trả `true`. Ngưỡng này khác với usage threshold hiện tại: một pool có thể đang dùng nhiều memory trước GC nhưng giảm mạnh sau GC; hoặc collection usage vẫn cao sau nhiều lần collection, gợi ý live set lớn.

## 5. Memory notifications

`MemoryMXBean` là notification emitter. Khi threshold được hỗ trợ và bị vượt, JVM có thể phát notification với loại như:

- `MemoryNotificationInfo.MEMORY_THRESHOLD_EXCEEDED`
- `MemoryNotificationInfo.MEMORY_COLLECTION_THRESHOLD_EXCEEDED`

Ví dụ đăng ký listener:

```java
import java.lang.management.ManagementFactory;
import java.lang.management.MemoryMXBean;
import java.lang.management.MemoryNotificationInfo;
import javax.management.Notification;
import javax.management.NotificationEmitter;
import javax.management.NotificationListener;
import javax.management.openmbean.CompositeData;

MemoryMXBean memory = ManagementFactory.getMemoryMXBean();
NotificationEmitter emitter = (NotificationEmitter) memory;

NotificationListener listener = (Notification notification, Object handback) -> {
    String type = notification.getType();
    if (MemoryNotificationInfo.MEMORY_THRESHOLD_EXCEEDED.equals(type)
            || MemoryNotificationInfo.MEMORY_COLLECTION_THRESHOLD_EXCEEDED.equals(type)) {
        CompositeData data = (CompositeData) notification.getUserData();
        MemoryNotificationInfo info = MemoryNotificationInfo.from(data);
        System.out.printf("Memory threshold: pool=%s usage=%s count=%d%n",
                info.getPoolName(), info.getUsage(), info.getCount());
    }
};

emitter.addNotificationListener(listener, null, null);
```

Đăng ký listener không tự đặt threshold. Ứng dụng phải kiểm tra khả năng của pool và gọi `setUsageThreshold()` hoặc `setCollectionUsageThreshold()` trước.

Trong ứng dụng chạy lâu, giữ reference tới listener để có thể gỡ đúng listener khi component shutdown:

```java
emitter.removeNotificationListener(listener);
```

Notification nên được dùng để kích hoạt cảnh báo hoặc lấy thêm snapshot. Tránh chạy tác vụ nặng, heap dump hoặc network call đồng bộ ngay trong callback của listener; hãy chuyển công việc sang executor có giới hạn.

## 6. ThreadMXBean: thread count, CPU time và deadlock

`ThreadMXBean` cung cấp snapshot và một số phép đo về thread do JVM quản lý.

### 6.1. Thread count

```java
ThreadMXBean threads = ManagementFactory.getThreadMXBean();

System.out.println("Current: " + threads.getThreadCount());
System.out.println("Peak: " + threads.getPeakThreadCount());
System.out.println("Started total: " + threads.getTotalStartedThreadCount());
```

- `getThreadCount()`: số thread đang sống mà JVM quản lý.
- `getPeakThreadCount()`: số thread sống cao nhất kể từ khi JVM khởi động hoặc reset peak.
- `getTotalStartedThreadCount()`: tổng số thread đã được tạo kể từ khi JVM khởi động.
- `getDaemonThreadCount()`: số daemon thread đang sống.

Các giá trị này giúp nhận diện thread growth, nhưng không phải số lượng mọi OS thread trong process. Native library có thể tạo OS thread không attach vào JVM nên không xuất hiện như Java thread trong `ThreadMXBean`.

### 6.2. Thread ID và ThreadInfo

```java
long[] ids = threads.getAllThreadIds();
ThreadInfo[] infos = threads.getThreadInfo(ids, 20);

for (ThreadInfo info : infos) {
    if (info != null) {
        System.out.printf("%s state=%s lock=%s owner=%s%n",
                info.getThreadName(),
                info.getThreadState(),
                info.getLockInfo(),
                info.getLockOwnerName());
    }
}
```

`ThreadInfo` là snapshot tại thời điểm truy vấn. Thread có thể kết thúc ngay sau đó; một phần tử `null` có thể biểu thị thread ID không còn tồn tại hoặc không có thông tin. `maxDepth` giới hạn số stack frame để giảm lượng dữ liệu.

### 6.3. CPU time

CPU time cho biết thời gian CPU mà thread đã tiêu thụ, khác với wall-clock time. Hỗ trợ và trạng thái bật CPU-time monitoring phụ thuộc JVM:

```java
if (threads.isThreadCpuTimeSupported()) {
    if (!threads.isThreadCpuTimeEnabled()) {
        threads.setThreadCpuTimeEnabled(true);
    }

    for (long id : threads.getAllThreadIds()) {
        long cpuNanos = threads.getThreadCpuTime(id);
        long userNanos = threads.getThreadUserTime(id);
        if (cpuNanos >= 0) {
            System.out.printf("thread=%d cpuMs=%.3f userMs=%.3f%n",
                    id, cpuNanos / 1_000_000.0, userNanos / 1_000_000.0);
        }
    }
}
```

`-1` có nghĩa không có dữ liệu cho thread đó hoặc phép đo không khả dụng. Bật CPU-time monitoring có thể cần quyền phù hợp và có overhead; xử lý `SecurityException`/`UnsupportedOperationException` trong môi trường bị giới hạn.

Để tính CPU rate, lấy hai snapshot cùng thread ID cách nhau một khoảng thời gian rồi tính delta CPU time chia cho wall-clock interval. Không so sánh giá trị tích lũy giữa hai thread như thể đó là CPU utilization tức thời.

### 6.4. Thread contention monitoring

`ThreadMXBean` có thể hỗ trợ contention monitoring để đo thời gian thread bị block hoặc chờ monitor/synchronizer. Trước khi bật, kiểm tra:

```java
if (threads.isThreadContentionMonitoringSupported()) {
    threads.setThreadContentionMonitoringEnabled(true);
}
```

Contended time/count có thể giúp tìm lock contention nhưng không thay thế profiler hoặc tracing ở mức method. Bật monitoring có thể tăng overhead, đặc biệt khi đọc thường xuyên trên workload nhiều thread.

### 6.5. Deadlock detection

```java
long[] deadlocked = threads.findDeadlockedThreads();
if (deadlocked != null) {
    ThreadInfo[] info = threads.getThreadInfo(deadlocked, true, true);
    for (ThreadInfo thread : info) {
        if (thread != null) {
            System.out.println(thread);
        }
    }
}
```

`findDeadlockedThreads()` tìm deadlock liên quan object monitor và ownable synchronizer nếu JVM hỗ trợ. `findMonitorDeadlockedThreads()` chỉ kiểm tra monitor deadlock. Kết quả `null` nghĩa là không phát hiện deadlock tại snapshot đó, không chứng minh ứng dụng không thể deadlock trong tương lai.

## 7. ClassLoadingMXBean: class loading và unloading

Class loading tăng trong startup và warm-up thường là bình thường. Tuy nhiên, nếu số class loaded tăng liên tục sau mỗi lần deploy, tạo proxy hoặc tải plugin, cần kiểm tra class loader lifecycle.

```java
import java.lang.management.ClassLoadingMXBean;
import java.lang.management.ManagementFactory;

ClassLoadingMXBean classes = ManagementFactory.getClassLoadingMXBean();

System.out.println("Currently loaded: " + classes.getLoadedClassCount());
System.out.println("Total loaded: " + classes.getTotalLoadedClassCount());
System.out.println("Total unloaded: " + classes.getUnloadedClassCount());
```

Ý nghĩa:

- `getLoadedClassCount()`: số class hiện đang được JVM coi là loaded.
- `getTotalLoadedClassCount()`: tổng class đã được load kể từ khi JVM bắt đầu.
- `getUnloadedClassCount()`: tổng class đã unload kể từ khi JVM bắt đầu.
- `setVerbose(true)`: yêu cầu VM bật verbose class loading output nếu runtime hỗ trợ.

Số class loaded tăng không tự động có nghĩa classloader leak. Hãy theo dõi cả unloaded count, số class loader, Metaspace và heap roots. Class chỉ có thể unload khi class loader tương ứng có thể được thu hồi và các điều kiện runtime cho phép.

### 7.1. Dấu hiệu classloader retention

- `getLoadedClassCount()` tăng qua nhiều chu kỳ deploy và không giảm.
- `getUnloadedClassCount()` gần như không tăng trong workload có plugin/class loader lifecycle.
- Metaspace committed tăng liên tục.
- Heap dump cho thấy class loader bị giữ bởi static field, thread context class loader, ThreadLocal hoặc registry.

MXBean cung cấp counter tổng quan; để xác định class loader cụ thể cần classloader statistics, heap dump hoặc JFR/class loading events.

## 8. CompilationMXBean: theo dõi JIT compilation

`CompilationMXBean` cho biết compiler name và tổng compilation time nếu JVM hỗ trợ time monitoring.

```java
CompilationMXBean compilation = ManagementFactory.getCompilationMXBean();

if (compilation != null) {
    System.out.println("Compiler: " + compilation.getName());
    if (compilation.isCompilationTimeMonitoringSupported()) {
        System.out.println("Total compilation ms: " +
                compilation.getTotalCompilationTime());
    }
}
```

Đây là counter tích lũy. Lấy hai snapshot để tính delta trong khoảng đo. Nó không cho biết method nào được compile, compilation level nào được dùng hoặc compilation queue có bị nghẽn không.

Để phân tích JIT sâu hơn, dùng JFR compiler events, compilation log phù hợp hoặc công cụ như JITWatch tùy JDK/workflow. Không bật logging chi tiết vĩnh viễn nếu chưa cân nhắc overhead và dung lượng log.

## 9. GarbageCollectorMXBean: collection count và time

Mỗi `GarbageCollectorMXBean` đại diện một collector/GC manager được runtime công bố.

```java
for (GarbageCollectorMXBean gc : ManagementFactory.getGarbageCollectorMXBeans()) {
    System.out.printf("name=%s count=%d timeMs=%d pools=%s%n",
            gc.getName(),
            gc.getCollectionCount(),
            gc.getCollectionTime(),
            java.util.Arrays.toString(gc.getMemoryPoolNames()));
}
```

Các trường chính:

- `getName()`: tên collector theo runtime.
- `getCollectionCount()`: số collection được ghi nhận; có thể trả `-1` nếu không xác định.
- `getCollectionTime()`: tổng thời gian collection theo milliseconds; có thể trả `-1` nếu không xác định.
- `getMemoryPoolNames()`: tên các pool collector quản lý.

Counter là tích lũy từ khi JVM khởi động. Để tính tần suất, lấy delta count chia cho elapsed time. Để ước lượng tỷ lệ thời gian collection, lấy delta collection time chia cho wall-clock interval, nhưng phải hiểu cách collector báo thời gian và tránh diễn giải như tổng pause time chính xác cho mọi collector.

### 9.1. Vì sao GC MXBean không thay thế GC log?

MXBean cung cấp số liệu tổng quan, không cung cấp đầy đủ phase breakdown, pause cause, heap before/after, evacuation failure hoặc concurrent phase detail.

Một collector có thể có nhiều pha hoặc nhiều MXBean. Tên và cách phân nhóm khác nhau giữa G1, Parallel, Serial, ZGC, Shenandoah và JDK. Không hard-code tên `G1 Young Generation` hoặc `G1 Old Generation` như một contract phổ quát.

### 9.2. `getLastGcInfo()` là extension

Một số HotSpot JDK cung cấp `com.sun.management.GarbageCollectorMXBean` trong module `jdk.management`, có thêm `getLastGcInfo()` và các chi tiết GC mở rộng. Đây không phải method của interface chuẩn `java.lang.management.GarbageCollectorMXBean`; code dùng nó phụ thuộc extension/JDK.

Nếu cần portability, dùng interface chuẩn và GC logging/JFR cho dữ liệu chuyên sâu. Nếu dùng extension, kiểm tra module, vendor và khả năng hỗ trợ trước khi gọi.

## 10. OperatingSystemMXBean và dữ liệu process

`OperatingSystemMXBean` cung cấp một số thông tin hệ điều hành:

```java
import java.lang.management.ManagementFactory;
import java.lang.management.OperatingSystemMXBean;

OperatingSystemMXBean os = ManagementFactory.getOperatingSystemMXBean();
System.out.println("OS: " + os.getName());
System.out.println("Available processors: " + os.getAvailableProcessors());
System.out.println("System load average: " + os.getSystemLoadAverage());
```

`getSystemLoadAverage()` có thể trả giá trị âm nếu không khả dụng. Đây là system load average theo nền tảng, không phải CPU utilization của riêng JVM.

Một số JDK cung cấp extension `com.sun.management.OperatingSystemMXBean` để đọc process CPU load, process CPU time, physical memory và swap. Các extension này không thuộc interface chuẩn portable; kiểm tra đúng JDK trước khi dùng.

Trong container, đối chiếu với cgroup CPU/memory metrics. `getAvailableProcessors()` có thể phản ánh CPU mà JVM nhận diện, nhưng không thay thế kiểm tra quota/throttling của container runtime.

## 11. RuntimeMXBean: thông tin tiến trình JVM

`RuntimeMXBean` cung cấp:

- `getStartTime()` và `getUptime()`.
- `getVmName()`, `getVmVendor()`, `getVmVersion()`.
- `getInputArguments()`.
- `getSystemProperties()`.

Ví dụ:

```java
RuntimeMXBean runtime = ManagementFactory.getRuntimeMXBean();
System.out.println("VM: " + runtime.getVmName() + " " + runtime.getVmVersion());
System.out.println("Uptime ms: " + runtime.getUptime());
System.out.println("Start time: " + runtime.getStartTime());
System.out.println("Input args: " + runtime.getInputArguments());
```

Input arguments và system properties có thể chứa đường dẫn, token hoặc thông tin nhạy cảm nếu ứng dụng truyền secret sai cách. Không đưa toàn bộ output này vào log/endpoint giám sát công khai. Chỉ xuất các trường cần thiết và lọc dữ liệu nhạy cảm.

## 12. Xây một snapshot tổng hợp

Trong thực tế, ứng dụng thường xuất MXBean data thành metrics để hệ thống giám sát thu thập. Hãy đặt tên metric ổn định, giữ đơn vị rõ ràng và tránh label có cardinality cao như thread ID hoặc tên class tùy biến.

Ví dụ snapshot tối giản:

```java
import java.lang.management.*;
import java.util.List;

public final class JvmSnapshot {
    public static void print() {
        MemoryMXBean memory = ManagementFactory.getMemoryMXBean();
        MemoryUsage heap = memory.getHeapMemoryUsage();
        MemoryUsage nonHeap = memory.getNonHeapMemoryUsage();

        ThreadMXBean threads = ManagementFactory.getThreadMXBean();
        ClassLoadingMXBean classes = ManagementFactory.getClassLoadingMXBean();

        System.out.printf("jvm_memory_heap_used_bytes %d%n", heap.getUsed());
        System.out.printf("jvm_memory_heap_committed_bytes %d%n", heap.getCommitted());
        System.out.printf("jvm_memory_nonheap_used_bytes %d%n", nonHeap.getUsed());
        System.out.printf("jvm_threads_live %d%n", threads.getThreadCount());
        System.out.printf("jvm_threads_peak %d%n", threads.getPeakThreadCount());
        System.out.printf("jvm_classes_loaded %d%n", classes.getLoadedClassCount());
        System.out.printf("jvm_classes_unloaded_total %d%n", classes.getUnloadedClassCount());

        List<GarbageCollectorMXBean> collectors =
                ManagementFactory.getGarbageCollectorMXBeans();
        for (GarbageCollectorMXBean gc : collectors) {
            System.out.printf("jvm_gc_collection_count{collector=\"%s\"} %d%n",
                    gc.getName(), gc.getCollectionCount());
            System.out.printf("jvm_gc_collection_time_ms_total{collector=\"%s\"} %d%n",
                    gc.getName(), gc.getCollectionTime());
        }
    }
}
```

Ví dụ chỉ minh họa ánh xạ metric; production exporter cần escape label theo format, xử lý giá trị `-1`, kiểm soát cardinality và bảo đảm output không bị trộn giữa các lần scrape.

### 12.1. Counter và gauge

- Gauge: giá trị có thể tăng/giảm như heap used, live thread count hoặc loaded class count hiện tại.
- Counter: giá trị tích lũy như total started threads, total loaded/unloaded classes hoặc GC collection count/time.

Đừng xuất counter tích lũy thành gauge nếu hệ thống metrics cần tính rate. Với counter, backend có thể tính `rate()`/delta theo thời gian.

### 12.2. Đơn vị và giá trị không xác định

Đặt suffix rõ như `_bytes`, `_seconds`, `_milliseconds` hoặc `_total`. Chuẩn hóa đơn vị trước khi xuất. Nếu MXBean trả `-1`, xuất trạng thái unsupported/missing hoặc bỏ metric theo convention của exporter; không ghi zero vì zero mang nghĩa đo được và không có hoạt động.

## 13. Tần suất polling và overhead

MXBean tiện lợi nhưng không miễn phí. Chi phí phụ thuộc method, JDK, số thread/pool và độ sâu snapshot.

Khuyến nghị:

- Poll memory, thread count, class count và GC counters theo chu kỳ vừa phải, ví dụ vài giây đến vài chục giây tùy nhu cầu.
- Không gọi `getThreadInfo()` cho toàn bộ thread với full stack quá thường xuyên.
- Chỉ bật CPU-time hoặc contention monitoring khi cần và đã đo overhead.
- Không gọi `MemoryMXBean.gc()` trong metrics scraper.
- Không tạo một thread mới cho mỗi lần scrape; dùng scheduler có vòng đời rõ ràng.
- Không chạy heap dump hoặc diagnostic command nặng bên trong MXBean notification listener.
- Dùng JFR hoặc profiler cho phân tích chuyên sâu thay vì polling mọi API liên tục.

MXBean snapshot không phải transaction nhất quán. Khi cần correlation chính xác, gắn timestamp cho mỗi snapshot và đối chiếu với JFR/GC log.

## 14. Bảo mật và quyền truy cập

Local MXBean access thường có thể dùng trực tiếp trong tiến trình. Remote JMX cần cấu hình endpoint, authentication, authorization và transport security theo deployment.

Các nguyên tắc:

- Không mở cổng JMX remote không xác thực ra Internet hoặc mạng không tin cậy.
- Dùng TLS và credential rotation theo chính sách tổ chức.
- Hạn chế quyền đọc/invoke theo nhóm vận hành.
- Không xuất system properties/input arguments chưa lọc.
- Bảo vệ JFR, thread dump và heap dump vì chúng có thể chứa dữ liệu nhạy cảm.
- Đóng `JMXConnector` và gỡ notification listener khi component kết thúc.

## 15. Kết hợp MXBean với công cụ chẩn đoán

| Dấu hiệu từ MXBean | Công cụ bổ sung | Câu hỏi điều tra |
|---|---|---|
| Heap used cao hoặc collection usage cao | GC log, heap dump, JFR | Live set lớn, allocation churn hay leak? |
| Non-heap/Metaspace tăng | NMT, class loading stats, heap dump | Class loader nào còn được giữ? |
| Thread count tăng liên tục | Thread dump, JFR, OS thread metrics | Thread pool không giới hạn, thread leak hay native thread? |
| CPU time tập trung ở vài thread | JFR, async/native profiler | Method hoặc native call nào dùng CPU? |
| Deadlock detected | Thread dump và lock graph | Thread nào giữ lock và chờ lock nào? |
| Class loaded tăng, unloaded không tăng | Classloader statistics, heap dump | Class loader còn reachable từ đâu? |
| Compilation time tăng mạnh | JFR compiler events, compilation log | Warm-up, deoptimization hay compile churn? |
| GC collection time tăng | GC log, safepoint log, JFR | Pause nào dài, concurrent work nào tốn CPU? |

### 15.1. MXBean và JFR

MXBean phù hợp cho metric tổng quan và snapshot định kỳ. JFR phù hợp để xem timeline event, allocation, thread scheduling, CPU sample, GC phase và compiler activity. Hai nguồn bổ sung nhau:

- MXBean cho biết trạng thái/counter tại thời điểm scrape.
- JFR giải thích hoạt động xảy ra trong khoảng thời gian.
- GC log cung cấp chuỗi collection và phase details.
- Thread dump cung cấp stack/lock snapshot.
- Heap dump cung cấp object graph và retention.

## 16. Quy trình xây monitoring JVM bằng MXBean

1. **Chọn câu hỏi vận hành:** memory pressure, thread growth, classloader retention, JIT warm-up hay GC overhead.
2. **Chọn MXBean phù hợp:** Memory/Pool, Thread, ClassLoading, Compilation hoặc GarbageCollector.
3. **Kiểm tra capability:** threshold support, CPU-time support, contention support và giá trị `-1`/`null`.
4. **Chọn loại metric:** gauge hay counter; đặt đơn vị và tên ổn định.
5. **Chọn chu kỳ scrape:** đủ để phát hiện xu hướng nhưng không tạo overhead đáng kể.
6. **Đặt threshold có chủ đích:** chỉ với pool hỗ trợ và có policy xử lý notification.
7. **Bảo vệ JMX:** giới hạn quyền và bảo vệ remote endpoint.
8. **Gắn timestamp/runtime identity:** JDK version, collector và process start time giúp so sánh đúng.
9. **Tạo dashboard/cảnh báo:** cảnh báo theo xu hướng và nhiều tín hiệu, tránh một snapshot đơn lẻ.
10. **Điều tra sâu khi cần:** dùng GC log, JFR, thread dump, heap dump, NMT hoặc OS metrics.
11. **Kiểm tra overhead:** đo CPU, allocation và scrape latency sau khi bật exporter.
12. **Đóng lifecycle:** dừng scheduler, gỡ listener và đóng remote connector khi ứng dụng shutdown.

## 17. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| MXBean là profiler đầy đủ | MXBean cung cấp snapshot/counter; profiler/JFR giải thích hoạt động sâu hơn |
| `MemoryMXBean` heap usage là live set | Usage có thể gồm object chưa thu hồi; cần GC context hoặc heap analysis |
| Non-heap bằng toàn bộ native memory | Non-heap không bao quát mọi direct buffer/JNI/native allocation/RSS |
| Mọi memory pool đều hỗ trợ threshold | Phải kiểm tra `isUsageThresholdSupported()` và collection-threshold support |
| `max == -1` nghĩa pool không dùng memory | `-1` nghĩa giá trị tối đa không xác định |
| GC count/time luôn không âm | Runtime có thể trả `-1` khi không xác định hoặc không hỗ trợ |
| GC MXBean cho biết pause từng phase | Dùng GC log/JFR để xem phase và pause detail |
| Thread count là mọi OS thread | Native thread không attach có thể không xuất hiện trong ThreadMXBean |
| Thread `RUNNABLE` chắc chắn dùng CPU | Có thể đang trong native call hoặc chờ OS; đối chiếu CPU/stack |
| `getThreadCpuTime()` là CPU utilization tức thời | Đây là counter tích lũy; cần lấy delta theo thời gian |
| Loaded class tăng chắc chắn là leak | Cần đối chiếu unload count, class loader lifecycle và Metaspace |
| Compilation time cho biết method nào được JIT | Đây là tổng thời gian; dùng JFR/compiler log để phân tích method |
| Gọi `MemoryMXBean.gc()` là cách lấy snapshot sạch | Đây là yêu cầu GC best-effort và có thể ảnh hưởng workload |
| Remote JMX chỉ là endpoint đọc số liệu | JMX có thể expose dữ liệu nhạy cảm và operation quản trị; cần bảo vệ |

## 18. Tự kiểm tra sau bài học

1. `ManagementFactory` cung cấp những loại platform MXBean nào?
2. Phân biệt MXBean singleton và MXBean có nhiều instance.
3. `MemoryUsage` có những trường nào và giá trị `-1` biểu thị điều gì?
4. Vì sao heap usage không đồng nghĩa live set và non-heap không đồng nghĩa toàn bộ native memory?
5. Usage threshold khác collection usage threshold như thế nào?
6. Khi nào `MemoryPoolMXBean` không cho phép đặt threshold?
7. `ThreadMXBean` có thể cung cấp những số liệu nào về thread và CPU time?
8. Vì sao phải lấy delta của CPU time thay vì đọc một snapshot để suy ra utilization?
9. `findDeadlockedThreads()` khác `findMonitorDeadlockedThreads()` như thế nào?
10. ClassLoadingMXBean giúp nhận diện classloader retention bằng cách nào?
11. CompilationMXBean không cung cấp được những thông tin JIT chi tiết nào?
12. Vì sao GarbageCollectorMXBean không thay thế GC log và JFR?
13. Khi nào cần dùng extension `com.sun.management` thay vì interface chuẩn?
14. Những biện pháp nào cần có trước khi mở JMX remote?
15. Vì sao không nên lấy full stack của mọi thread ở tần suất cao?

## Tài liệu tham khảo

- [Java SE 27 API: `ManagementFactory`](https://docs.oracle.com/en/java/javase/27/docs/api/java.management/java/lang/management/ManagementFactory.html)
- [Java SE 27 API: `MemoryMXBean`](https://docs.oracle.com/en/java/javase/27/docs/api/java.management/java/lang/management/MemoryMXBean.html)
- [Java SE 27 API: `MemoryPoolMXBean`](https://docs.oracle.com/en/java/javase/27/docs/api/java.management/java/lang/management/MemoryPoolMXBean.html)
- [Java SE 27 API: `ThreadMXBean`](https://docs.oracle.com/en/java/javase/27/docs/api/java.management/java/lang/management/ThreadMXBean.html)
- [Java SE 27 API: `GarbageCollectorMXBean`](https://docs.oracle.com/en/java/javase/27/docs/api/java.management/java/lang/management/GarbageCollectorMXBean.html)
- [Java Management Extensions (JMX) Technology](https://docs.oracle.com/en/java/javase/27/management/java-management-extensions-jmx-technology.html)

## Ghi nhớ

`ManagementFactory` cung cấp các platform MXBean để quan sát JVM qua interface chuẩn: `MemoryMXBean`/`MemoryPoolMXBean` cho heap, non-heap và pool threshold; `ThreadMXBean` cho thread, CPU time, contention và deadlock; `ClassLoadingMXBean` cho loaded/unloaded classes; `CompilationMXBean` cho tổng compilation time; `GarbageCollectorMXBean` cho collection count/time. Các MXBean trả snapshot/counter, có thể có giá trị `-1`, `null` hoặc capability không được hỗ trợ; tên pool/collector phụ thuộc JDK và collector. Hãy kiểm tra capability trước khi dùng threshold hoặc CPU monitoring, tính delta cho counter, giữ đơn vị và cardinality ổn định, polling ở tần suất vừa phải và bảo vệ remote JMX. Dùng MXBean cho monitoring tổng quan, rồi kết hợp GC log, JFR, thread dump, heap dump, NMT và OS/container metrics khi cần tìm nguyên nhân sâu hơn.
