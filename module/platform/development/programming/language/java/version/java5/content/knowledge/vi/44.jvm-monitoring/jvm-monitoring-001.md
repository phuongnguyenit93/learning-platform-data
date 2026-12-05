# java.lang.management và mô hình Platform MXBean

## 1. Giám sát JVM bằng API chuẩn

Một ứng dụng Java đang chạy cần cung cấp thông tin để trả lời các câu hỏi vận hành: heap còn bao nhiêu, garbage collector hoạt động ra sao, có bao nhiêu thread, thread nào đang chờ lâu, JVM đã chạy bao lâu và runtime đang dùng phiên bản nào. Gói `java.lang.management` cung cấp API chuẩn để đọc nhiều loại thông tin này ngay trong tiến trình.

Trung tâm của gói là **Platform MXBean**. Đây là các management bean do JVM cung cấp, đại diện cho những thành phần quản lý như memory, garbage collection, thread, class loading, runtime và operating system. Ứng dụng lấy các bean qua `ManagementFactory` thay vì phụ thuộc vào cấu trúc nội bộ của một JVM vendor.

API `java.lang.management` và các Platform MXBean cơ bản được đưa vào Java 5. Chúng vẫn hữu ích trong Java hiện đại cho health diagnostics, metrics, troubleshooting và tích hợp JMX. Một số phương thức và trạng thái mở rộng được bổ sung ở các phiên bản sau; bài học sẽ ghi rõ khi cần.

Sau bài học, bạn có thể:

- Lấy các Platform MXBean bằng `ManagementFactory`.
- Đọc heap, non-heap, memory pool và thông tin garbage collector.
- Theo dõi số lượng thread, trạng thái thread và phát hiện deadlock.
- Đọc uptime, thông tin JVM, class loading và dữ liệu hệ điều hành ở mức portable.
- Hiểu Platform MBean Server và ObjectName.
- Thiết kế metric có ý nghĩa, tránh diễn giải sai số liệu tích lũy hoặc giá trị không được hỗ trợ.
- Phân biệt API chuẩn với extension phụ thuộc vendor và công cụ profiling chuyên sâu.

## 2. Mô hình Platform MXBean

JVM công bố các đối tượng quản lý theo từng nhóm chức năng. `ManagementFactory` là điểm truy cập chuẩn:

```text
Java application
      |
      v
ManagementFactory
      |
      +--> MemoryMXBean
      |       +--> Heap / Non-heap MemoryUsage
      |
      +--> MemoryPoolMXBean[]
      |       +--> Usage / Peak / Collection usage
      |
      +--> GarbageCollectorMXBean[]
      |       +--> Collection count / time
      |
      +--> ThreadMXBean
      |       +--> Thread count / ThreadInfo / deadlock
      |
      +--> RuntimeMXBean
      +--> ClassLoadingMXBean
      +--> CompilationMXBean
      +--> OperatingSystemMXBean
      |
      v
Platform MBean Server (JMX)
      |
      v
JConsole / JMX client / monitoring integration
```

Một số nguyên tắc:

- MXBean cung cấp góc nhìn quản lý, không phải API điều khiển mọi chi tiết của garbage collector hoặc scheduler.
- Mỗi MXBean có thể trả về dữ liệu không được hỗ trợ hoặc không có ý nghĩa trên một runtime cụ thể.
- Các bean đại diện cho cùng JVM; không tạo một bean mới bằng cách gọi `ManagementFactory`.
- Nhiều bean là read-only ở góc nhìn ứng dụng. Không giả định có thể thay đổi cấu hình JVM qua mọi MXBean.

## 3. ManagementFactory và các bean chính

Các phương thức truy cập thường dùng:

| Phương thức | MXBean | Dữ liệu chính |
| --- | --- | --- |
| `getMemoryMXBean()` | `MemoryMXBean` | Heap và non-heap |
| `getMemoryPoolMXBeans()` | `List<MemoryPoolMXBean>` | Từng memory pool |
| `getGarbageCollectorMXBeans()` | `List<GarbageCollectorMXBean>` | Bộ thu gom rác |
| `getThreadMXBean()` | `ThreadMXBean` | Thread, CPU time, deadlock |
| `getRuntimeMXBean()` | `RuntimeMXBean` | Uptime, start time, JVM properties |
| `getClassLoadingMXBean()` | `ClassLoadingMXBean` | Số lớp đã nạp và đã unload |
| `getCompilationMXBean()` | `CompilationMXBean` | Thông tin JIT compilation nếu có |
| `getOperatingSystemMXBean()` | `OperatingSystemMXBean` | Hệ điều hành, kiến trúc, CPU khả dụng |
| `getPlatformMBeanServer()` | `MBeanServer` | Truy cập platform MBean qua JMX |

Ví dụ lấy một số bean:

```java
import java.lang.management.GarbageCollectorMXBean;
import java.lang.management.ManagementFactory;
import java.lang.management.MemoryMXBean;
import java.lang.management.RuntimeMXBean;
import java.lang.management.ThreadMXBean;
import java.util.List;

MemoryMXBean memory =
        ManagementFactory.getMemoryMXBean();
ThreadMXBean threads =
        ManagementFactory.getThreadMXBean();
RuntimeMXBean runtime =
        ManagementFactory.getRuntimeMXBean();
List<GarbageCollectorMXBean> collectors =
        ManagementFactory.getGarbageCollectorMXBeans();
```

Các bean được trả về là điểm truy cập vào thông tin JVM hiện tại. Không cần tạo `MBeanServer` riêng chỉ để đọc các API quản lý cơ bản.

## 4. Đọc heap và non-heap bằng MemoryMXBean

`MemoryMXBean` cung cấp hai vùng tổng quát:

- **Heap memory**: vùng quản lý đối tượng Java; garbage collector thu hồi các object không còn reachable.
- **Non-heap memory**: vùng ngoài heap theo mô hình quản lý bộ nhớ JVM, thường gồm metadata của lớp và các vùng phục vụ runtime/JIT tùy implementation.

Ví dụ:

```java
import java.lang.management.MemoryMXBean;
import java.lang.management.MemoryUsage;
import java.lang.management.ManagementFactory;

MemoryMXBean memory =
        ManagementFactory.getMemoryMXBean();

MemoryUsage heap = memory.getHeapMemoryUsage();
MemoryUsage nonHeap = memory.getNonHeapMemoryUsage();

System.out.println("Heap used: " + heap.getUsed());
System.out.println("Heap committed: " + heap.getCommitted());
System.out.println("Heap max: " + heap.getMax());

System.out.println("Non-heap used: " + nonHeap.getUsed());
System.out.println("Non-heap committed: " + nonHeap.getCommitted());
System.out.println("Non-heap max: " + nonHeap.getMax());
```

Đơn vị của `MemoryUsage` là byte. Trong metric hoặc dashboard, nên đổi sang MiB/GiB và ghi rõ đơn vị.

### 4.1. Ý nghĩa used, committed và max

| Trường | Ý nghĩa |
| --- | --- |
| `init` | Mức bộ nhớ khởi tạo hoặc gợi ý ban đầu; có thể không xác định |
| `used` | Dung lượng đang được sử dụng theo cách tính của pool |
| `committed` | Dung lượng JVM đã cam kết có thể sử dụng |
| `max` | Giới hạn tối đa nếu xác định được |

Các trường không có quan hệ đơn giản kiểu `used = committed = max`. `committed` thường lớn hơn hoặc bằng `used`; `max` có thể lớn hơn `committed` hoặc không xác định. Giá trị `-1` nghĩa là runtime không cung cấp giới hạn tương ứng.

Không dùng `max == -1` để kết luận JVM không có giới hạn bộ nhớ. Đó chỉ là thông tin không được MXBean xác định cho vùng đang xét.

### 4.2. Tính tỷ lệ sử dụng heap

Chỉ tính tỷ lệ khi `max` là giá trị dương:

```java
MemoryUsage heap = memory.getHeapMemoryUsage();
long max = heap.getMax();

if (max > 0L) {
    double usedPercent =
            100.0 * heap.getUsed() / (double) max;
    System.out.println("Heap used: " + usedPercent + "%");
} else {
    System.out.println("Heap max is not defined");
}
```

Tỷ lệ heap used trên max là một tín hiệu, không phải kết luận duy nhất về sức khỏe JVM. Cần quan sát xu hướng theo thời gian, tốc độ tăng heap, GC activity, allocation rate và độ trễ ứng dụng.

## 5. MemoryPoolMXBean: nhìn sâu hơn từng vùng nhớ

`MemoryPoolMXBean` mô tả từng memory pool do JVM công bố. Tên và số lượng pool phụ thuộc implementation và garbage collector. Một runtime có thể có pool cho vùng heap trẻ, vùng heap già, metaspace hoặc code cache; tên cụ thể không phải hợp đồng portable giữa các JVM.

Ví dụ liệt kê các pool:

```java
import java.lang.management.ManagementFactory;
import java.lang.management.MemoryPoolMXBean;
import java.lang.management.MemoryUsage;
import java.util.List;

List<MemoryPoolMXBean> pools =
        ManagementFactory.getMemoryPoolMXBeans();

for (MemoryPoolMXBean pool : pools) {
    MemoryUsage usage = pool.getUsage();
    if (usage != null) {
        System.out.println(
                pool.getName()
                + " used=" + usage.getUsed()
                + " committed=" + usage.getCommitted()
                + " max=" + usage.getMax());
    }
}
```

Các phương thức đáng chú ý:

- `getUsage()`: mức sử dụng hiện tại của pool.
- `getPeakUsage()`: mức sử dụng cao nhất kể từ khi JVM bắt đầu hoặc kể từ lần reset peak.
- `resetPeakUsage()`: đặt lại peak nếu pool hỗ trợ.
- `getCollectionUsage()`: mức sử dụng sau lần collection gần nhất nếu pool hỗ trợ và có dữ liệu.
- `isUsageThresholdSupported()`: cho biết pool có hỗ trợ ngưỡng usage hay không.

Không hard-code tên pool như `Eden Space` hoặc `Old Gen` vào logic quan trọng. Tên pool có thể đổi theo collector, vendor hoặc phiên bản JDK. Dùng `getName()` cho mục đích hiển thị và phân loại có kiểm soát.

### 5.1. Usage threshold và notification

Một số pool hỗ trợ ngưỡng sử dụng. Ứng dụng có thể kiểm tra `isUsageThresholdSupported()` trước khi gọi `setUsageThreshold()`. Ngưỡng là cơ chế phát hiện điều kiện bộ nhớ, không phải công cụ giới hạn heap hoặc thay thế garbage collection.

Các pool có thể phát notification qua JMX khi ngưỡng được vượt qua. Trước khi triển khai, cần kiểm tra khả năng hỗ trợ, loại notification và chi phí theo dõi trên collector/runtime mục tiêu.

Không đặt ngưỡng quá thấp rồi gửi cảnh báo ở mỗi lần vượt qua. Hãy dùng hysteresis, sampling hoặc cơ chế chống lặp ở tầng monitoring để tránh cảnh báo liên tục khi usage dao động quanh ngưỡng.

## 6. GarbageCollectorMXBean và số liệu GC

`GarbageCollectorMXBean` cung cấp số liệu tích lũy của từng garbage collector:

- `getName()`: tên collector.
- `getCollectionCount()`: số lần collection đã ghi nhận.
- `getCollectionTime()`: tổng thời gian collection theo milliseconds.
- `getMemoryPoolNames()`: các pool mà collector quản lý.

Ví dụ:

```java
import java.lang.management.GarbageCollectorMXBean;
import java.lang.management.ManagementFactory;
import java.util.List;

List<GarbageCollectorMXBean> collectors =
        ManagementFactory.getGarbageCollectorMXBeans();

for (GarbageCollectorMXBean gc : collectors) {
    System.out.println(
            gc.getName()
            + " count=" + gc.getCollectionCount()
            + " timeMs=" + gc.getCollectionTime());
}
```

Giá trị `-1` biểu thị metric không được hỗ trợ hoặc không xác định. Count và time là số tích lũy trong vòng đời JVM, không phải số liệu của riêng khoảng thời gian gần nhất.

### 6.1. Tính GC rate từ hai lần lấy mẫu

Để tính hoạt động GC trong một khoảng, lấy hai mẫu cách nhau một khoảng thời gian:

```java
long countBefore = gc.getCollectionCount();
long timeBefore = gc.getCollectionTime();

// Chờ đến lần lấy mẫu tiếp theo ở tầng monitoring.

long countAfter = gc.getCollectionCount();
long timeAfter = gc.getCollectionTime();

if (countBefore >= 0L && countAfter >= countBefore) {
    long collectionsInInterval = countAfter - countBefore;
    System.out.println("Collections in interval: "
            + collectionsInInterval);
}

if (timeBefore >= 0L && timeAfter >= timeBefore) {
    long gcTimeInInterval = timeAfter - timeBefore;
    System.out.println("GC time in interval: "
            + gcTimeInInterval + " ms");
}
```

Khoảng chờ và lịch lấy mẫu thuộc trách nhiệm của hệ thống metrics. Không đưa `Thread.sleep()` vào code nghiệp vụ chỉ để đo GC.

`getCollectionTime()` là thời gian tích lũy do implementation báo cáo; không phải pause-time histogram, không thể hiện đầy đủ concurrent GC work và không thay thế dữ liệu latency. Để phân tích pause, allocation và nguyên nhân GC, dùng GC logs hoặc Java Flight Recorder trên JDK hỗ trợ.

Không gọi `System.gc()` như một thao tác monitoring định kỳ. Yêu cầu GC có thể bị bỏ qua, gây pause hoặc làm sai lệch hành vi cần quan sát.

## 7. ThreadMXBean: theo dõi hoạt động thread

`ThreadMXBean` cung cấp thông tin thread của JVM:

- `getThreadCount()`: số thread hiện tại.
- `getPeakThreadCount()`: số thread cao nhất kể từ khi JVM bắt đầu hoặc lần reset peak.
- `getTotalStartedThreadCount()`: tổng số thread đã được tạo kể từ khi JVM bắt đầu.
- `getDaemonThreadCount()`: số daemon thread hiện tại.
- `getAllThreadIds()`: danh sách thread ID hiện còn sống.
- `getThreadInfo()`: thông tin trạng thái và stack trace theo thread ID.

Ví dụ:

```java
import java.lang.management.ManagementFactory;
import java.lang.management.ThreadMXBean;

ThreadMXBean threads =
        ManagementFactory.getThreadMXBean();

System.out.println("Current: " + threads.getThreadCount());
System.out.println("Peak: " + threads.getPeakThreadCount());
System.out.println("Started: "
        + threads.getTotalStartedThreadCount());
System.out.println("Daemon: " + threads.getDaemonThreadCount());
```

Các con số này giúp phát hiện xu hướng tăng thread bất thường, thread leak hoặc áp lực tạo thread. Số lượng thread lớn không tự động đồng nghĩa lỗi; cần đối chiếu với workload, thread pool và trạng thái thực tế.

## 8. Đọc ThreadInfo và stack trace

`ThreadInfo` mô tả một thread tại thời điểm lấy mẫu, gồm tên, trạng thái, thread ID, lock đang chờ, thread owner của lock và stack trace.

Ví dụ lấy thông tin thread với độ sâu stack giới hạn:

```java
import java.lang.management.ManagementFactory;
import java.lang.management.ThreadInfo;
import java.lang.management.ThreadMXBean;

ThreadMXBean threads =
        ManagementFactory.getThreadMXBean();
long[] ids = threads.getAllThreadIds();
ThreadInfo[] infos = threads.getThreadInfo(ids, 20);

for (ThreadInfo info : infos) {
    if (info != null) {
        System.out.println(
                info.getThreadName()
                + " state=" + info.getThreadState());

        StackTraceElement[] stack = info.getStackTrace();
        for (int i = 0; i < stack.length; i++) {
            System.out.println("    at " + stack[i]);
        }
    }
}
```

Thread có thể kết thúc giữa lúc lấy ID và lúc lấy `ThreadInfo`; khi đó phần tử tương ứng có thể là `null`. Đây là snapshot tại một thời điểm, không phải bản ghi liên tục của toàn bộ vòng đời thread.

Không ghi stack trace của tất cả thread vào log ở tần suất cao mà không đánh giá chi phí và dung lượng. Với hệ thống production, thường nên lấy mẫu theo sự kiện, ngưỡng hoặc thao tác chẩn đoán có kiểm soát.

## 9. Phát hiện deadlock

Deadlock xảy ra khi các thread chờ lẫn nhau và không thread nào có thể tiến triển. `ThreadMXBean` cung cấp API phát hiện deadlock:

- `findMonitorDeadlockedThreads()` tìm chu trình deadlock liên quan đến intrinsic monitor (`synchronized`).
- `findDeadlockedThreads()` tìm cả monitor và ownable synchronizers nếu JVM hỗ trợ.

Ví dụ tương thích với API Java 5:

```java
long[] deadlocked = threads.findMonitorDeadlockedThreads();

if (deadlocked != null && deadlocked.length > 0) {
    ThreadInfo[] deadlockedInfo =
            threads.getThreadInfo(deadlocked, 20);

    for (ThreadInfo info : deadlockedInfo) {
        if (info != null) {
            System.out.println(
                    "Deadlocked: " + info.getThreadName());
        }
    }
}
```

`findDeadlockedThreads()` và khả năng kiểm tra ownable synchronizers được bổ sung từ Java 6. Trên JDK hiện đại, có thể dùng API này để tìm deadlock rộng hơn; nếu cần tương thích Java 5, dùng `findMonitorDeadlockedThreads()` và hiểu rằng nó không phát hiện mọi deadlock dựa trên synchronizer.

Không nên chạy quét deadlock liên tục ở tần suất quá cao. Dùng theo lịch chẩn đoán hoặc khi có dấu hiệu thread bị treo.

## 10. Thread CPU time

Một số runtime hỗ trợ đo CPU time của thread. Trước khi dùng, kiểm tra:

- `isThreadCpuTimeSupported()`: JVM có hỗ trợ đo hay không.
- `isThreadCpuTimeEnabled()`: tính năng đang bật hay chưa.
- `getThreadCpuTime(id)`: CPU time tích lũy của thread.

Ví dụ:

```java
if (threads.isThreadCpuTimeSupported()
        && threads.isThreadCpuTimeEnabled()) {
    long id = Thread.currentThread().getId();
    long cpuNanos = threads.getThreadCpuTime(id);

    if (cpuNanos >= 0L) {
        System.out.println("Thread CPU ns: " + cpuNanos);
    }
}
```

CPU time không phải wall-clock time. Một thread có thể tồn tại 10 giây nhưng chỉ dùng CPU 200 milliseconds vì phần lớn thời gian chờ I/O, lock hoặc scheduler.

Nếu CPU time chưa bật, API điều khiển bật/tắt có thể yêu cầu quyền quản lý và có chi phí tùy JVM. Không tự bật tính năng trên mọi request. Hãy đo trên runtime mục tiêu và chỉ bật khi thực sự cần.

## 11. RuntimeMXBean: thông tin tiến trình JVM

`RuntimeMXBean` cung cấp:

- `getName()`: tên định danh của runtime, thường gồm PID và thông tin host tùy JVM.
- `getVmName()`, `getVmVendor()`, `getVmVersion()`: thông tin VM.
- `getSpecName()`, `getSpecVersion()`, `getManagementSpecVersion()`: thông tin specification.
- `getStartTime()`: thời điểm JVM bắt đầu, milliseconds từ epoch.
- `getUptime()`: thời gian JVM đã chạy, milliseconds.
- `getInputArguments()`: các đối số truyền cho JVM khi khởi chạy.

Ví dụ:

```java
import java.lang.management.ManagementFactory;
import java.lang.management.RuntimeMXBean;
import java.util.List;

RuntimeMXBean runtime =
        ManagementFactory.getRuntimeMXBean();

System.out.println("VM: " + runtime.getVmName());
System.out.println("Vendor: " + runtime.getVmVendor());
System.out.println("Version: " + runtime.getVmVersion());
System.out.println("Uptime ms: " + runtime.getUptime());
System.out.println("Start time: " + runtime.getStartTime());

List<String> vmArgs = runtime.getInputArguments();
System.out.println("JVM argument count: " + vmArgs.size());
```

Không in toàn bộ system properties hoặc input arguments vào log công khai. Chúng có thể chứa đường dẫn nội bộ, token, mật khẩu hoặc cấu hình nhạy cảm nếu hệ thống vận hành truyền secret sai cách.

## 12. ClassLoadingMXBean và CompilationMXBean

### 12.1. Class loading

`ClassLoadingMXBean` cho biết:

- `getLoadedClassCount()`: số lớp hiện đang được nạp.
- `getTotalLoadedClassCount()`: tổng số lớp đã nạp kể từ khi JVM bắt đầu.
- `getUnloadedClassCount()`: tổng số lớp đã được unload.

Ví dụ:

```java
import java.lang.management.ClassLoadingMXBean;
import java.lang.management.ManagementFactory;

ClassLoadingMXBean classes =
        ManagementFactory.getClassLoadingMXBean();

System.out.println("Loaded now: "
        + classes.getLoadedClassCount());
System.out.println("Loaded total: "
        + classes.getTotalLoadedClassCount());
System.out.println("Unloaded total: "
        + classes.getUnloadedClassCount());
```

Số lớp đang nạp tăng liên tục có thể là tín hiệu cần điều tra, nhưng chưa đủ để kết luận classloader leak. Cần quan sát classloader, metaspace, deployment/reload behavior và heap dump khi cần.

### 12.2. JIT compilation

`CompilationMXBean` cung cấp tên compiler và tổng thời gian compilation nếu JVM hỗ trợ đo thời gian:

```java
import java.lang.management.CompilationMXBean;
import java.lang.management.ManagementFactory;

CompilationMXBean compilation =
        ManagementFactory.getCompilationMXBean();

if (compilation != null
        && compilation.isCompilationTimeMonitoringSupported()) {
    System.out.println(
            "Compilation time ms: "
            + compilation.getTotalCompilationTime());
}
```

Compilation time là số tích lũy và chỉ được cung cấp nếu implementation hỗ trợ. Nó không phải thời gian thực thi toàn bộ ứng dụng và cũng không cho biết trực tiếp method nào đang chậm.

## 13. OperatingSystemMXBean và tính portable

`OperatingSystemMXBean` cung cấp thông tin hệ điều hành như:

- Tên hệ điều hành.
- Kiến trúc.
- Phiên bản.
- Số processor khả dụng cho JVM.

Ví dụ:

```java
import java.lang.management.ManagementFactory;
import java.lang.management.OperatingSystemMXBean;

OperatingSystemMXBean os =
        ManagementFactory.getOperatingSystemMXBean();

System.out.println("OS: " + os.getName());
System.out.println("Arch: " + os.getArch());
System.out.println("Version: " + os.getVersion());
System.out.println("Processors: " + os.getAvailableProcessors());
```

Không nhầm `getAvailableProcessors()` với số CPU vật lý. JVM có thể nhìn thấy số processor bị giới hạn bởi container hoặc runtime configuration.

Các chỉ số như process CPU load, process CPU time hoặc memory footprint thường nằm trong API mở rộng của một vendor/JDK cụ thể hoặc công cụ hệ điều hành. Không dựa vào package nội bộ `sun.*` hay API không chuẩn làm nền tảng portable cho ứng dụng.

## 14. Platform MBean Server và JMX

Platform MXBean có thể được truy cập qua các interface Java trực tiếp hoặc qua Platform MBean Server. JMX sử dụng `ObjectName` để định danh từng MBean.

Lấy MBean Server:

```java
import java.lang.management.ManagementFactory;
import javax.management.MBeanServer;

MBeanServer server =
        ManagementFactory.getPlatformMBeanServer();
```

Có thể truy vấn các object name của memory pool:

```java
import java.util.Set;
import javax.management.MalformedObjectNameException;
import javax.management.ObjectName;

Set<ObjectName> names;
try {
    names = server.queryNames(
            new ObjectName("java.lang:type=MemoryPool,*"),
            null);
} catch (MalformedObjectNameException e) {
    throw new IllegalStateException(e);
}

for (ObjectName name : names) {
    System.out.println(name);
}
```

Các object name chuẩn thường có domain `java.lang`, ví dụ:

| MXBean | ObjectName mẫu |
| --- | --- |
| Memory | `java.lang:type=Memory` |
| Threading | `java.lang:type=Threading` |
| Runtime | `java.lang:type=Runtime` |
| Operating system | `java.lang:type=OperatingSystem` |
| Class loading | `java.lang:type=ClassLoading` |
| Garbage collector | `java.lang:type=GarbageCollector,name=...` |
| Memory pool | `java.lang:type=MemoryPool,name=...` |

Tên cụ thể có thể chứa ký tự cần quote hoặc khác nhau theo từng pool/collector. Khi tạo `ObjectName` động, dùng constructor hoặc quoting API phù hợp, không nối chuỗi tùy tiện từ dữ liệu không tin cậy.

### 14.1. Local MBean Server và remote JMX

`getPlatformMBeanServer()` cho phép truy cập MBean trong tiến trình. Nó không tự mở cổng mạng hay tự cấu hình remote management.

Remote JMX cần connector và cấu hình riêng. Nếu bật remote management trong production, phải bật xác thực, mã hóa kênh, giới hạn network access và quản lý quyền đọc/ghi MBean. Không phơi cổng JMX không xác thực ra mạng công cộng.

Với hệ thống monitoring, nên cấp quyền tối thiểu cần thiết. Phần lớn dashboard quan sát chỉ cần quyền đọc. Các thao tác có thể thay đổi cấu hình hoặc tác động runtime cần được giới hạn chặt hơn.

## 15. Thiết kế metric và cảnh báo có ý nghĩa

MXBean cung cấp raw measurements. Hệ thống quan sát nên chuyển chúng thành metric có tên, đơn vị, nhãn và ngữ nghĩa rõ:

| Metric gợi ý | Nguồn | Cách diễn giải |
| --- | --- | --- |
| `jvm_memory_used_bytes` | `MemoryMXBean` / `MemoryPoolMXBean` | Bộ nhớ đang dùng |
| `jvm_memory_committed_bytes` | `MemoryUsage` | Bộ nhớ JVM đã cam kết |
| `jvm_memory_max_bytes` | `MemoryUsage` | Giới hạn nếu có; không xác định thì không xuất như số âm |
| `jvm_gc_collection_count_total` | `GarbageCollectorMXBean` | Bộ đếm tích lũy |
| `jvm_gc_collection_time_ms_total` | `GarbageCollectorMXBean` | Thời gian tích lũy theo báo cáo của JVM |
| `jvm_threads_live` | `ThreadMXBean` | Số thread hiện tại |
| `jvm_threads_peak` | `ThreadMXBean` | Đỉnh thread từ lần reset hoặc lúc khởi động |
| `jvm_classes_loaded` | `ClassLoadingMXBean` | Số lớp đang nạp |
| `jvm_uptime_seconds` | `RuntimeMXBean` | Uptime |

Nguyên tắc:

- Giữ counter tích lũy ở dạng counter; tính rate hoặc delta ở tầng monitoring.
- Không xuất `-1` như một số liệu thật; đánh dấu metric không được hỗ trợ hoặc bỏ metric đó.
- Không dùng tên memory pool làm nhãn có cardinality không kiểm soát nếu runtime tạo nhiều tên khác nhau.
- Dùng đơn vị nhất quán: byte, milliseconds hoặc seconds.
- Cảnh báo theo xu hướng và tác động người dùng, không chỉ theo một mẫu đơn lẻ.
- Đối chiếu memory usage với latency, allocation, GC và sức khỏe request.

Một heap usage cao sau GC có thể là bình thường nếu ứng dụng giữ nhiều object sống. Ngược lại, heap usage thấp không loại trừ vấn đề native memory, thread leak hoặc CPU saturation.

## 16. Lấy mẫu an toàn trong ứng dụng

MXBean có thể được đọc định kỳ bởi một thành phần monitoring. Nên tách việc lấy mẫu khỏi request path:

```java
import java.lang.management.ManagementFactory;
import java.lang.management.MemoryUsage;
import java.lang.management.RuntimeMXBean;
import java.lang.management.ThreadMXBean;

public final class JvmMonitoring {
    public static final class JvmSnapshot {
        private final long heapUsed;
        private final long heapCommitted;
        private final int liveThreads;
        private final long uptimeMillis;

        public JvmSnapshot(
                long heapUsed,
                long heapCommitted,
                int liveThreads,
                long uptimeMillis) {
            this.heapUsed = heapUsed;
            this.heapCommitted = heapCommitted;
            this.liveThreads = liveThreads;
            this.uptimeMillis = uptimeMillis;
        }

        public long getHeapUsed() {
            return heapUsed;
        }

        public long getHeapCommitted() {
            return heapCommitted;
        }

        public int getLiveThreads() {
            return liveThreads;
        }

        public long getUptimeMillis() {
            return uptimeMillis;
        }
    }

    public static JvmSnapshot captureJvmSnapshot() {
        MemoryUsage heap =
                ManagementFactory.getMemoryMXBean()
                        .getHeapMemoryUsage();
        ThreadMXBean threads =
                ManagementFactory.getThreadMXBean();
        RuntimeMXBean runtime =
                ManagementFactory.getRuntimeMXBean();

        return new JvmSnapshot(
                heap.getUsed(),
                heap.getCommitted(),
                threads.getThreadCount(),
                runtime.getUptime());
    }
}
```

Đây là ví dụ mô hình hóa một snapshot nhỏ. Trong code thực tế, bổ sung import và đặt class/method trong service phù hợp. Không gọi API chẩn đoán nặng như dump toàn bộ thread hoặc quét deadlock trên mỗi request.

Các lần đọc MXBean không tạo ra một snapshot giao dịch nhất quán tuyệt đối giữa mọi subsystem. Memory, thread và uptime được đọc ở những thời điểm hơi khác nhau. Với dashboard vận hành, sai khác nhỏ này thường chấp nhận được; không dùng chúng làm điều kiện đồng bộ logic nghiệp vụ.

## 17. Giới hạn và chi phí của monitoring

Một số thao tác có chi phí hoặc giới hạn:

- Đọc một vài counter thường nhẹ, nhưng truy vấn nhiều thread và stack trace có thể tốn chi phí đáng kể.
- `getThreadInfo()` trả snapshot; thread có thể đổi trạng thái ngay sau khi đọc.
- Deadlock scan có thể tốn chi phí theo số thread và cấu trúc lock.
- Memory pool names, pool count và GC bean count phụ thuộc JVM/collector.
- Một số metric trả `-1`, `null` hoặc trạng thái unsupported.
- Các lần lấy mẫu quá dày có thể tạo tải đáng kể và làm nhiễu hệ thống.

Nên đặt chu kỳ lấy mẫu theo nhu cầu. Các counter tổng quát có thể lấy thường xuyên hơn; stack trace, deadlock scan và diagnostic dump nên được kích hoạt theo ngưỡng hoặc thao tác có chủ đích.

## 18. Platform MXBean, JConsole và công cụ chuyên sâu

Platform MXBean phù hợp cho metric và chẩn đoán cơ bản. Các công cụ khác có thể bổ sung góc nhìn:

- **JConsole**: quan sát memory, thread, class loading và MBean qua JMX.
- **Java Flight Recorder (JFR)**: ghi nhận sự kiện runtime, allocation, lock contention, GC và CPU theo thời gian trên JDK hỗ trợ.
- **jcmd**: chạy các diagnostic command của JVM để lấy thông tin sâu hơn khi điều tra.
- **GC logs**: phân tích chu kỳ collection, pause và hành vi collector.

MXBean không thay thế profiler hoặc event recording. Khi cần tìm allocation hot spot, CPU hot method hoặc lock contention theo thời gian, dùng công cụ chuyên sâu phù hợp thay vì suy luận từ một vài counter.

## 19. Những lỗi thường gặp

| Lỗi | Nguyên nhân | Cách xử lý |
| --- | --- | --- |
| Coi `used` là toàn bộ bộ nhớ process | MXBean heap/non-heap không bao gồm mọi native allocation | Kết hợp OS/container metrics và công cụ native memory |
| Coi `max == -1` là không có giới hạn | Giá trị chỉ không được xác định | Biểu diễn metric unsupported/unknown |
| Hard-code tên memory pool | Tên pool phụ thuộc JVM và collector | Liệt kê bean và dùng tên như metadata |
| Coi GC count/time là metric của khoảng hiện tại | Đây là counter tích lũy | Lấy delta giữa hai mẫu |
| Dùng GC time làm pause time chính xác | Metric không thể hiện đầy đủ concurrent work và pause distribution | Dùng GC logs/JFR để phân tích pause |
| Kết luận thread leak chỉ từ thread count cao | Workload hoặc pool có thể cần nhiều thread | Quan sát xu hướng, stack và thread lifecycle |
| Bỏ qua phần tử `null` trong ThreadInfo | Thread có thể kết thúc giữa hai lần gọi | Kiểm tra null trước khi dùng |
| Dùng `findMonitorDeadlockedThreads()` để tìm mọi deadlock | API này tập trung vào monitor | Dùng `findDeadlockedThreads()` trên JDK hỗ trợ ownable synchronizers |
| In toàn bộ runtime arguments/properties | Có thể làm lộ secret hoặc thông tin nội bộ | Chỉ xuất trường đã allowlist |
| Cho rằng `getPlatformMBeanServer()` mở remote JMX | API trả MBeanServer trong tiến trình | Cấu hình connector remote riêng và bảo vệ truy cập |
| Dùng API `sun.*` hoặc extension vendor làm chuẩn portable | Phụ thuộc implementation | Ưu tiên `java.lang.management` và API chuẩn |
| Lấy stack trace/deadlock liên tục | Tăng chi phí và làm nhiễu hệ thống | Lấy mẫu theo sự kiện hoặc ngưỡng |

## 20. Bài tập tự kiểm tra

1. Platform MXBean là gì và `ManagementFactory` có vai trò gì?
2. Phân biệt `MemoryMXBean` với `MemoryPoolMXBean`.
3. Giải thích `used`, `committed`, `max` và trường hợp `max == -1`.
4. Vì sao không nên hard-code tên memory pool?
5. `GarbageCollectorMXBean` cung cấp những counter nào?
6. Vì sao cần tính delta giữa hai lần lấy mẫu GC?
7. Phân biệt wall-clock time với thread CPU time.
8. Viết đoạn lấy thread count và peak thread count.
9. `ThreadInfo` chứa những thông tin gì và vì sao có thể null?
10. Phân biệt `findMonitorDeadlockedThreads()` với `findDeadlockedThreads()`.
11. Nêu các trường hợp nên dùng JFR hoặc GC logs thay cho MXBean.
12. `getPlatformMBeanServer()` có tự bật remote JMX không?
13. Vì sao không nên xuất toàn bộ JVM input arguments vào log?
14. Thiết kế metric heap, GC và thread có đơn vị và semantics rõ ràng.

## 21. Nguyên tắc áp dụng trong Java hiện đại

- Dùng `ManagementFactory` và các Platform MXBean chuẩn cho metric JVM cơ bản.
- Theo dõi heap, non-heap, memory pool, GC, thread, class loading và uptime theo nhu cầu.
- Hiểu `used`, `committed`, `max`, counter tích lũy và giá trị unsupported trước khi xây dashboard.
- Dùng delta cho GC count/time; không nhầm GC time với pause-time distribution.
- Kiểm tra thread snapshot và deadlock có kiểm soát; không chạy diagnostic nặng trên mọi request.
- Phân biệt API Java 5 với API được bổ sung sau đó, như phát hiện deadlock trên ownable synchronizer từ Java 6.
- Dùng Platform MBean Server cho truy cập JMX trong tiến trình; bảo vệ connector nếu bật remote JMX.
- Không phụ thuộc package nội bộ hoặc extension vendor khi cần portability.
- Dùng JFR, jcmd và GC logs cho phân tích sâu hơn MXBean.
- Không đưa dữ liệu nhạy cảm từ system properties hoặc VM arguments vào log/metric.

## Tài liệu tham khảo

- [Java SE 25 API – java.lang.management](https://docs.oracle.com/en/java/javase/25/docs/api/java.management/java/lang/management/package-summary.html) — mô hình management interface và Platform MXBean.
- [Java SE 25 API – ManagementFactory](https://docs.oracle.com/en/java/javase/25/docs/api/java.management/java/lang/management/ManagementFactory.html) — truy cập platform management beans và MBean Server.
- [Java SE 25 API – MemoryMXBean](https://docs.oracle.com/en/java/javase/25/docs/api/java.management/java/lang/management/MemoryMXBean.html) — heap và non-heap memory.
- [Java SE 25 API – ThreadMXBean](https://docs.oracle.com/en/java/javase/25/docs/api/java.management/java/lang/management/ThreadMXBean.html) — thread metrics, thread info và deadlock detection.
- [Java SE 25 API – GarbageCollectorMXBean](https://docs.oracle.com/en/java/javase/25/docs/api/java.management/java/lang/management/GarbageCollectorMXBean.html) — collection count và collection time.
- [Java SE 25 JMX Technology Documentation](https://docs.oracle.com/en/java/javase/25/jmx/) — MBean, ObjectName và JMX management.
- [Java Flight Recorder Runtime Guide](https://docs.oracle.com/en/java/javase/25/jfapi/) — ghi nhận và phân tích sự kiện runtime.
