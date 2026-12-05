# ManagementFactory và truy cập các MXBean nền tảng

Java Management Extensions (JMX) cung cấp cách quan sát trạng thái của JVM và các thành phần đang chạy. Trong Java, `java.lang.management.ManagementFactory` là điểm truy cập chuẩn để lấy các platform MXBean như bộ nhớ, garbage collector, thread, class loading, runtime và hệ điều hành.

Các MXBean này cho phép ứng dụng, công cụ vận hành hoặc JMX client đọc số liệu mà JVM công bố. Chúng hữu ích khi chẩn đoán heap tăng, thread tăng bất thường, GC hoạt động nhiều, class loader giữ class lâu hoặc JVM chạy với cấu hình khác dự kiến.

`ManagementFactory` và các platform MXBean cốt lõi có từ Java 5. Bài tập trung vào API chuẩn vẫn dùng được hiện nay, đồng thời đánh dấu những API bổ sung ở Java 6/7 và extension riêng của một JDK. Dữ liệu MXBean là số liệu quan sát theo provider/runtime; không nên coi mọi metric là chính xác tuyệt đối hoặc có cùng ý nghĩa trên mọi JVM.

## 1. ManagementFactory làm gì?

`ManagementFactory` cung cấp các factory method để lấy MXBean đại diện cho những thành phần được JVM quản lý:

| Factory method | MXBean | Nội dung quan sát |
| --- | --- | --- |
| `getMemoryMXBean()` | `MemoryMXBean` | Usage của heap và non-heap |
| `getMemoryPoolMXBeans()` | `MemoryPoolMXBean` | Mức sử dụng từng memory pool |
| `getMemoryManagerMXBeans()` | `MemoryManagerMXBean` | Các memory manager và pool liên quan |
| `getGarbageCollectorMXBeans()` | `GarbageCollectorMXBean` | Số lần và thời gian collection |
| `getThreadMXBean()` | `ThreadMXBean` | Số thread, CPU time và thông tin thread |
| `getRuntimeMXBean()` | `RuntimeMXBean` | Thời gian chạy, thông tin JVM và input arguments |
| `getClassLoadingMXBean()` | `ClassLoadingMXBean` | Số class được load/unload |
| `getCompilationMXBean()` | `CompilationMXBean` | Thông tin JIT compilation |
| `getOperatingSystemMXBean()` | `OperatingSystemMXBean` | Thông tin hệ điều hành và số processor |

Các factory method trả về interface chuẩn. JVM/provider cung cấp implementation thực tế; không cần phụ thuộc vào class implementation nội bộ.

MXBean là một kiểu MBean được thiết kế để trao đổi dữ liệu qua các kiểu mở (open types), giúp JMX client ở tiến trình khác có thể đọc dữ liệu mà không cần nạp class domain tùy biến của ứng dụng. Platform MXBean là các MXBean chuẩn do JVM cung cấp.

## 2. Lấy các platform MXBean đầu tiên

Ví dụ Java 5:

```java
import java.lang.management.ClassLoadingMXBean;
import java.lang.management.CompilationMXBean;
import java.lang.management.GarbageCollectorMXBean;
import java.lang.management.ManagementFactory;
import java.lang.management.MemoryMXBean;
import java.lang.management.MemoryPoolMXBean;
import java.lang.management.OperatingSystemMXBean;
import java.lang.management.RuntimeMXBean;
import java.lang.management.ThreadMXBean;
import java.util.List;

public final class JvmSnapshot {

    private JvmSnapshot() {
    }

    public static void printSnapshot() {
        MemoryMXBean memory = ManagementFactory.getMemoryMXBean();
        ThreadMXBean threads = ManagementFactory.getThreadMXBean();
        RuntimeMXBean runtime = ManagementFactory.getRuntimeMXBean();
        ClassLoadingMXBean classes =
                ManagementFactory.getClassLoadingMXBean();
        CompilationMXBean compilation =
                ManagementFactory.getCompilationMXBean();
        OperatingSystemMXBean os =
                ManagementFactory.getOperatingSystemMXBean();

        System.out.println("Uptime ms: " + runtime.getUptime());
        System.out.println("Heap: " + memory.getHeapMemoryUsage());
        System.out.println("Non-heap: " + memory.getNonHeapMemoryUsage());
        System.out.println("Threads: " + threads.getThreadCount());
        System.out.println("Peak threads: " + threads.getPeakThreadCount());
        System.out.println("Loaded classes: " + classes.getLoadedClassCount());
        System.out.println("Total loaded: " +
                classes.getTotalLoadedClassCount());
        System.out.println("Unloaded classes: " +
                classes.getUnloadedClassCount());
        System.out.println("Processors: " + os.getAvailableProcessors());

        if (compilation != null
                && compilation.isCompilationTimeMonitoringSupported()) {
            System.out.println("Compilation ms: " +
                    compilation.getTotalCompilationTime());
        }

        List<MemoryPoolMXBean> pools =
                ManagementFactory.getMemoryPoolMXBeans();
        for (int i = 0; i < pools.size(); i++) {
            MemoryPoolMXBean pool = pools.get(i);
            System.out.println("Pool " + pool.getName() +
                    ": " + pool.getUsage());
        }

        List<GarbageCollectorMXBean> collectors =
                ManagementFactory.getGarbageCollectorMXBeans();
        for (int i = 0; i < collectors.size(); i++) {
            GarbageCollectorMXBean gc = collectors.get(i);
            System.out.println("GC " + gc.getName() +
                    ": count=" + gc.getCollectionCount() +
                    ", timeMs=" + gc.getCollectionTime());
        }
    }
}
```

Ví dụ dùng generic `List`; generics đã có từ Java 5 nên kiểu phần tử được khai báo rõ ngay trong source baseline. Danh sách pool và collector có thể rỗng hoặc khác nhau giữa các JVM.

`getCompilationMXBean()` có thể trả về `null` nếu JVM không cung cấp compilation monitoring. Các metric không hỗ trợ thường được biểu diễn bằng giá trị đặc biệt như `-1`; cần kiểm tra điều kiện hỗ trợ trước khi diễn giải.

## 3. MemoryMXBean: heap và non-heap

`MemoryMXBean` cung cấp hai nhóm số liệu:

- `getHeapMemoryUsage()`: bộ nhớ heap, nơi phần lớn object Java được cấp phát.
- `getNonHeapMemoryUsage()`: vùng non-heap do JVM quản lý, thường gồm Metaspace hoặc vùng class metadata trên JDK hiện đại và các vùng runtime khác.

Mỗi kết quả là một `MemoryUsage`:

| Field | Ý nghĩa |
| --- | --- |
| `init` | Mức bộ nhớ ban đầu JVM yêu cầu; có thể là -1 nếu không xác định |
| `used` | Dung lượng đang được sử dụng |
| `committed` | Dung lượng JVM đã cam kết có thể sử dụng |
| `max` | Giới hạn tối đa; có thể là -1 nếu không xác định |

Quan hệ thường gặp là `used <= committed` và `committed <= max` khi max có giá trị xác định. Không nên giả định các giá trị luôn có đủ hoặc max luôn dương.

Ví dụ tính tỷ lệ sử dụng heap có kiểm tra dữ liệu:

```java
MemoryUsage usage =
        ManagementFactory.getMemoryMXBean().getHeapMemoryUsage();

long used = usage.getUsed();
long committed = usage.getCommitted();
long max = usage.getMax();

System.out.println("Heap committed: " + committed);
if (max > 0L) {
    double ratio = (double) used / (double) max;
    System.out.println("Heap usage: " + (ratio * 100.0) + "%");
} else {
    System.out.println("Heap max is undefined");
}
```

`committed` không phải lượng object đang sống; `used` cũng không đồng nghĩa chính xác với live set sau GC. Số liệu là snapshot tại thời điểm đọc và có thể thay đổi ngay sau đó.

`MemoryMXBean.gc()` yêu cầu JVM thực hiện garbage collection. Đây không phải nút “dọn heap” nên gọi định kỳ trong code giám sát; việc yêu cầu GC có thể gây pause và làm thay đổi hành vi cần quan sát. Hãy để GC hoạt động theo policy của JVM, chỉ dùng yêu cầu GC trong tình huống chẩn đoán có kiểm soát.

## 4. MemoryPoolMXBean: theo dõi từng vùng bộ nhớ

`MemoryPoolMXBean` cho biết tình trạng từng pool. Tên và số lượng pool phụ thuộc garbage collector và JVM:

| Nhóm pool thường gặp | Ý nghĩa |
| --- | --- |
| Eden / Survivor | Các vùng thường dùng trong generational heap |
| Old generation / Tenured | Vùng chứa object tồn tại lâu hơn |
| Metaspace | Class metadata trên JDK hiện đại |
| Code cache | Vùng lưu mã đã biên dịch bởi JIT trên các JVM hỗ trợ |

Tên trên chỉ là ví dụ; không hard-code một danh sách pool cố định. Một collector hoặc runtime khác có thể đặt tên khác, gộp pool hoặc không công bố một pool tương ứng.

Các method quan trọng:

- `getUsage()`: usage hiện tại của pool.
- `getPeakUsage()`: usage cao nhất kể từ khi khởi tạo hoặc reset peak.
- `getCollectionUsage()`: usage sau lần collection gần nhất có số liệu.
- `getType()`: heap hoặc non-heap.
- `getMemoryManagerNames()`: các manager quản lý pool.
- `isUsageThresholdSupported()` và `setUsageThreshold()`: kiểm tra/cấu hình ngưỡng usage nếu provider hỗ trợ.
- `isCollectionUsageThresholdSupported()` và `setCollectionUsageThreshold()`: ngưỡng usage sau collection nếu hỗ trợ.

Không phải pool nào cũng hỗ trợ threshold. Trước khi gọi setter, kiểm tra cờ hỗ trợ và xử lý `IllegalArgumentException` hoặc `UnsupportedOperationException` theo provider.

Các method trả về `MemoryUsage` có thể không có dữ liệu trên một số pool/provider. Kiểm tra giá trị `null` trước khi gọi `getUsed()` hoặc `getMax()`; không chuyển trạng thái unavailable thành 0.

Threshold notification có thể dùng để phát hiện pool tiến gần ngưỡng cấu hình. Đây là tín hiệu cảnh báo, không phải cam kết rằng JVM sẽ còn đủ bộ nhớ cho một allocation tiếp theo.

## 5. GarbageCollectorMXBean: số lần và thời gian GC

`GarbageCollectorMXBean` mở rộng `MemoryManagerMXBean` và cung cấp:

- `getCollectionCount()`: số lần collection được ghi nhận.
- `getCollectionTime()`: tổng thời gian collection ước tính, tính bằng milliseconds.
- `getMemoryPoolNames()`: các pool do collector quản lý.

Ví dụ:

```java
List collectors =
        ManagementFactory.getGarbageCollectorMXBeans();

for (int i = 0; i < collectors.size(); i++) {
    GarbageCollectorMXBean gc =
            (GarbageCollectorMXBean) collectors.get(i);

    long count = gc.getCollectionCount();
    long time = gc.getCollectionTime();

    if (count >= 0L && time >= 0L) {
        System.out.println(gc.getName() +
                ": avg collection ms=" +
                (count == 0L ? 0L : time / count));
    } else {
        System.out.println(gc.getName() +
                ": metric unsupported");
    }
}
```

Các giá trị `-1` nghĩa là metric không khả dụng theo provider. Tên collector và số lượng collector có thể khác nhau. Không suy ra thuật toán GC chỉ từ tên một bean nếu chưa biết JDK, collector configuration và provider.

`getCollectionTime()` không thay thế log GC hoặc công cụ phân tích pause chi tiết. Nó là số tổng hợp, có thể không phản ánh phân phối pause, concurrent phase hoặc độ trễ từng request. Để phân tích GC sâu trên JDK hiện đại, kết hợp log GC/JFR và dữ liệu ứng dụng.

## 6. ThreadMXBean: quan sát thread và deadlock

`ThreadMXBean` cho phép đọc số lượng thread và thông tin thread:

| Method | Ý nghĩa |
| --- | --- |
| `getThreadCount()` | Số thread đang sống |
| `getPeakThreadCount()` | Số thread sống cao nhất kể từ khi JVM bắt đầu hoặc reset peak |
| `getTotalStartedThreadCount()` | Tổng số thread đã được tạo và bắt đầu |
| `getDaemonThreadCount()` | Số daemon thread đang sống |
| `getAllThreadIds()` | ID của các thread đang sống |
| `getThreadInfo(long[])` | Thông tin của các thread được yêu cầu |
| `findMonitorDeadlockedThreads()` | Tìm deadlock liên quan đến intrinsic monitor |

Ví dụ liệt kê thread và trạng thái:

```java
ThreadMXBean bean = ManagementFactory.getThreadMXBean();
long[] ids = bean.getAllThreadIds();
ThreadInfo[] infos = bean.getThreadInfo(ids);

for (int i = 0; i < infos.length; i++) {
    ThreadInfo info = infos[i];
    if (info != null) {
        System.out.println(info.getThreadName() +
                " state=" + info.getThreadState() +
                " lock=" + info.getLockName());
    }
}
```

Thread có thể kết thúc giữa hai lần đọc; phần tử `null` trong kết quả cần được bỏ qua. Danh sách là snapshot, không phải một view đồng bộ liên tục.

`findMonitorDeadlockedThreads()` có từ Java 5 và tìm deadlock liên quan đến monitor. Kết quả `null` nghĩa là không phát hiện thread deadlocked; nếu provider không hỗ trợ thao tác, method có thể ném `UnsupportedOperationException`. `findDeadlockedThreads()` bổ sung khả năng phát hiện deadlock liên quan đến ownable synchronizers trong Java 6. Không gọi method Java 6 nếu source phải biên dịch trên Java 5.

Thread dump từ MXBean hữu ích khi ứng dụng bị treo, nhưng đọc stack trace của hàng nghìn thread thường xuyên có thể tốn tài nguyên. Chỉ thu thập sâu theo lịch giám sát có kiểm soát hoặc khi phát hiện bất thường.

## 7. CPU time của thread

Một số JVM hỗ trợ đo CPU time cho thread:

- `isThreadCpuTimeSupported()` kiểm tra runtime có hỗ trợ hay không.
- `isThreadCpuTimeEnabled()` cho biết tính năng đã bật chưa.
- `setThreadCpuTimeEnabled(boolean)` bật/tắt nếu runtime cho phép.
- `getThreadCpuTime(long)` đọc CPU time của một thread.
- `getCurrentThreadCpuTime()` đọc CPU time của thread hiện tại.

Ví dụ:

```java
ThreadMXBean bean = ManagementFactory.getThreadMXBean();

if (bean.isThreadCpuTimeSupported()) {
    if (!bean.isThreadCpuTimeEnabled()) {
        bean.setThreadCpuTimeEnabled(true);
    }

    long id = Thread.currentThread().getId();
    long cpuNanos = bean.getThreadCpuTime(id);
    System.out.println("Current thread CPU ns: " + cpuNanos);
}
```

CPU time có thể không được hỗ trợ hoặc không bật. Kết quả âm, thường là `-1`, không phải CPU time âm mà là không có dữ liệu. Việc bật metric có thể có overhead; đánh giá trên workload thật trước khi bật liên tục.

## 8. RuntimeMXBean: thời gian chạy và thông tin JVM

`RuntimeMXBean` cung cấp thông tin về JVM đang chạy:

- `getName()`: tên định danh runtime, thường có dạng PID@hostname nhưng định dạng phụ thuộc implementation.
- `getVmName()`, `getVmVendor()`, `getVmVersion()`: thông tin VM.
- `getSpecName()`, `getSpecVersion()`, `getSpecVendor()`: thông tin JVM specification.
- `getStartTime()`: thời điểm JVM bắt đầu, milliseconds từ epoch.
- `getUptime()`: thời gian JVM đã chạy, milliseconds.
- `getInputArguments()`: các argument được truyền cho VM.
- `getSystemProperties()`: các system property của JVM.

Ví dụ:

```java
RuntimeMXBean runtime = ManagementFactory.getRuntimeMXBean();

System.out.println("VM: " + runtime.getVmName());
System.out.println("VM version: " + runtime.getVmVersion());
System.out.println("Start time: " + runtime.getStartTime());
System.out.println("Uptime ms: " + runtime.getUptime());
System.out.println("Input args: " + runtime.getInputArguments());
```

Không đưa toàn bộ input arguments hoặc system properties vào endpoint monitoring công khai. Một số hệ thống triển khai có thể vô tình đặt credential, token hoặc đường dẫn nhạy cảm trong tham số khởi động/property. Chỉ xuất các trường đã allowlist và che dữ liệu nhạy cảm.

## 9. ClassLoadingMXBean và CompilationMXBean

`ClassLoadingMXBean` theo dõi hoạt động class loading:

- `getLoadedClassCount()`: số class hiện đang được load.
- `getTotalLoadedClassCount()`: tổng số class đã được load kể từ khi JVM bắt đầu.
- `getUnloadedClassCount()`: tổng số class đã được unload.

Nếu loaded class tăng liên tục cùng với số class loader tăng, ứng dụng có thể đang tạo class động hoặc giữ class loader lâu hơn dự kiến. Tuy nhiên, chỉ số này không tự xác định nguyên nhân; cần kiểm tra class loader, framework và heap dump khi cần.

`CompilationMXBean` cung cấp thông tin JIT compilation:

- `isCompilationTimeMonitoringSupported()`: kiểm tra có hỗ trợ đo thời gian compilation không.
- `getTotalCompilationTime()`: tổng thời gian compilation tính bằng milliseconds khi được hỗ trợ.

Không phải mọi VM đều có JIT compiler hoặc cung cấp đầy đủ metric. Kiểm tra `null` và cờ supported trước khi dùng.

## 10. OperatingSystemMXBean

`OperatingSystemMXBean` chuẩn cung cấp:

- `getName()`: tên hệ điều hành.
- `getArch()`: kiến trúc.
- `getVersion()`: phiên bản hệ điều hành.
- `getAvailableProcessors()`: số processor mà JVM nhìn thấy.

Ví dụ:

```java
OperatingSystemMXBean os =
        ManagementFactory.getOperatingSystemMXBean();

System.out.println("OS: " + os.getName());
System.out.println("Architecture: " + os.getArch());
System.out.println("Version: " + os.getVersion());
System.out.println("Available processors: " +
        os.getAvailableProcessors());
```

Một số JDK cung cấp extension như `com.sun.management.OperatingSystemMXBean` với metric CPU hoặc memory cấp hệ điều hành. Đây là API phụ thuộc JDK/vendor, không thuộc interface chuẩn `java.lang.management.OperatingSystemMXBean`. Chỉ dùng khi ứng dụng chấp nhận phụ thuộc runtime cụ thể và có fallback; không đưa extension này thành yêu cầu portable của Java 5.

`getSystemLoadAverage()` có từ Java 6 trên interface chuẩn. Giá trị có thể là số âm nếu không khả dụng; không giả định method này có trong baseline Java 5.

## 11. Truy cập platform MBeanServer

`ManagementFactory.getPlatformMBeanServer()` trả về MBeanServer chứa các platform MXBean. Đây là điểm truy cập JMX trong cùng JVM:

```java
import javax.management.MBeanServer;
import javax.management.ObjectName;

MBeanServer server =
        ManagementFactory.getPlatformMBeanServer();

ObjectName memoryName =
        new ObjectName("java.lang:type=Memory");

Object heapUsage = server.getAttribute(
        memoryName, "HeapMemoryUsage");

System.out.println("Heap usage: " + heapUsage);
```

Các ObjectName platform thường có dạng:

| MXBean | ObjectName |
| --- | --- |
| Memory | `java.lang:type=Memory` |
| Threading | `java.lang:type=Threading` |
| Runtime | `java.lang:type=Runtime` |
| Operating System | `java.lang:type=OperatingSystem` |
| Class Loading | `java.lang:type=ClassLoading` |
| Compilation | `java.lang:type=Compilation` |
| Garbage Collector | `java.lang:type=GarbageCollector,name=...` |
| Memory Pool | `java.lang:type=MemoryPool,name=...` |

Tên pool và collector là giá trị do JVM công bố; cần escape ObjectName đúng cách nếu tự tạo tên từ dữ liệu có ký tự đặc biệt. Dùng các interface ManagementFactory khi có thể; dùng MBeanServer/ObjectName khi cần tích hợp với JMX client hoặc truy cập thuộc tính theo tên.

Platform MBeanServer là đối tượng trong process. Việc lấy được MBeanServer không tự mở cổng mạng hoặc bật remote JMX.

## 12. Các API được bổ sung sau Java 5

Một số API quản lý hữu ích trên JDK hiện đại không có trong baseline Java 5:

| API | Mốc phiên bản | Ghi chú |
| --- | --- | --- |
| `ManagementFactory.getPlatformMXBean(Class)` | Java 6 | Lấy một platform MXBean theo interface |
| `ManagementFactory.getPlatformMXBeans(Class)` | Java 6 | Lấy danh sách platform MXBean cùng interface |
| `ThreadMXBean.findDeadlockedThreads()` | Java 6 | Bổ sung phát hiện deadlock qua ownable synchronizers |
| `OperatingSystemMXBean.getSystemLoadAverage()` | Java 6 | Load average, có thể không khả dụng |
| `BufferPoolMXBean` | Java 7 | Theo dõi buffer pool như direct/mapped buffer |
| `PlatformLoggingMXBean` | Java 7 | Quản lý cấu hình logging platform |

Nếu source phải biên dịch bằng Java 5, chỉ gọi các API baseline Java 5. Nếu ứng dụng chạy trên JDK mới nhưng vẫn cần tương thích binary/source với Java 5, hãy đặt phần tích hợp API mới trong module/adapter có baseline phù hợp hoặc kiểm tra khả năng qua cơ chế tương thích đã thiết kế; không tham chiếu trực tiếp class chưa có trong runtime cũ.

Không nhầm các extension vendor như `com.sun.management.*` với API portable. Kiểm tra tài liệu JDK/provider và phiên bản triển khai trước khi dùng.

## 13. Tích hợp giám sát qua JMX remote

Platform MXBean có thể được đọc bởi công cụ trong cùng process thông qua Java API hoặc bởi JMX client qua connector được cấu hình. Remote JMX là một ranh giới mạng và bảo mật riêng:

```text
Monitoring client
      |
      | authenticated + encrypted JMX connection
      v
JMX connector / agent
      |
      v
Platform MBeanServer
      |
      v
Platform MXBeans
      |
      v
JVM metrics
```

Khi bật remote JMX:

- Chỉ bind vào interface mạng cần thiết; tránh public exposure.
- Bắt buộc xác thực client và mã hóa transport bằng TLS theo cấu hình JDK hỗ trợ.
- Dùng tài khoản/quyền đọc metric tối thiểu; tách quyền monitor khỏi quyền quản trị.
- Bảo vệ password/access configuration và file trust/key store.
- Giới hạn firewall, VPN hoặc network policy tới các monitoring client được phép.
- Không truyền credential qua URL hoặc ghi credential vào log.
- Kiểm thử kết nối và quyền truy cập trên đúng JDK/provider.

Không bật remote JMX không xác thực hoặc không mã hóa chỉ để tiện kiểm tra. Nếu môi trường có hệ thống monitoring agent được quản lý, ưu tiên cấu hình tích hợp theo tiêu chuẩn vận hành của nền tảng.

## 14. Xây dựng snapshot định kỳ

Một snapshot hữu ích thường kết hợp nhiều nhóm metric:

| Nhóm | Metric gợi ý | Dấu hiệu cần điều tra |
| --- | --- | --- |
| Heap | used, committed, max | used tăng qua nhiều chu kỳ và không giảm sau GC |
| Memory pool | usage, peak, threshold count | Một pool chạm ngưỡng lặp lại |
| GC | collection count/time | Tần suất hoặc thời gian GC tăng mạnh |
| Thread | live, peak, daemon, deadlock | Thread tăng liên tục, deadlock hoặc nhiều thread blocked |
| Class loading | loaded, total, unloaded | Loaded class tăng bất thường theo thời gian |
| Runtime | uptime, start time | Restart ngoài dự kiến hoặc uptime reset |
| OS | processor count | Khác biệt giữa container/runtime và cấu hình kỳ vọng |

Khi so sánh theo thời gian, lưu timestamp và giá trị counter. Ví dụ, GC count/time và total started threads là counter tích lũy; lấy delta giữa hai lần sampling thường có ý nghĩa hơn so sánh giá trị tuyệt đối.

Không thu thập quá dày. Tần suất sampling phải cân bằng độ trễ phát hiện và overhead. Các thao tác lấy toàn bộ stack trace hoặc tìm deadlock nên chạy theo nhu cầu hoặc chu kỳ dài hơn so với đọc heap usage.

## 15. Diễn giải số liệu đúng cách

Một metric riêng lẻ hiếm khi đủ để kết luận:

- Heap used cao có thể là workload bình thường nếu heap ổn định và GC xử lý tốt.
- Heap committed cao không có nghĩa tất cả dung lượng đó đang chứa object sống.
- GC collection time cao cần đối chiếu với latency, throughput và GC log.
- Thread count tăng có thể do workload tăng, thread pool không giới hạn hoặc thread leak.
- Loaded class count tăng có thể là hoạt động bình thường của ứng dụng; cần so sánh theo thời gian và class loader.
- CPU time không phải wall-clock time; thread chờ I/O có thể có wall time cao nhưng CPU time thấp.
- System load average không phải CPU utilization và có thể không có trên một số nền tảng.

Kết hợp metric JVM với application metrics, request latency, throughput, error rate, GC logs, thread dump và OS/container metrics để tìm nguyên nhân.

## 16. Giới hạn và an toàn khi giám sát

MXBean thường cung cấp dữ liệu đọc, nhưng một số interface có thao tác làm thay đổi JVM như reset peak, bật CPU time, đổi threshold hoặc yêu cầu GC. Chỉ cấp quyền thực hiện các thao tác này cho operator có trách nhiệm.

Các nguyên tắc:

- Chỉ công bố các metric cần thiết.
- Không trả system properties, VM arguments hoặc thông tin nhạy cảm cho người dùng cuối.
- Giới hạn tần suất gọi các thao tác tốn chi phí.
- Xử lý metric không hỗ trợ và giá trị -1.
- Không giả định tên GC, memory pool hoặc implementation giống nhau trên mọi JDK.
- Giữ quyền remote JMX ở mức tối thiểu và dùng TLS/authentication.
- Ghi nhận phiên bản JDK, vendor, collector và cấu hình khi lưu metric để so sánh đúng ngữ cảnh.

Nếu một MXBean trả null hoặc một method báo không hỗ trợ, ghi nhận rõ metric unavailable; không thay bằng số 0 vì 0 có nghĩa khác với không có dữ liệu.

## 17. Lỗi thường gặp

| Lỗi | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Coi used, committed và max là một đại lượng | Đọc sai áp lực bộ nhớ | Phân biệt dung lượng đang dùng, đã cam kết và giới hạn |
| Giả định max luôn dương | Chia cho 0 hoặc tính tỷ lệ sai | Xử lý max = -1 hoặc không xác định |
| Coi GC time là tổng pause chính xác | Bỏ sót concurrent phase và độ trễ từng pause | Đối chiếu GC log/JFR và latency |
| Hard-code tên memory pool/collector | Hỏng trên JVM khác | Duyệt danh sách MXBean runtime trả về |
| Coi -1 là số liệu bằng 0 | Metric unsupported bị diễn giải sai | Đánh dấu unavailable |
| Dùng findDeadlockedThreads trong source Java 5 | Không biên dịch trên Java 5 | Dùng findMonitorDeadlockedThreads hoặc nâng baseline |
| Coi NOT có thread CPU time là CPU time bằng 0 | Chẩn đoán sai | Kiểm tra supported/enabled và giá trị trả về |
| Gọi MemoryMXBean.gc() định kỳ | Tạo pause và làm méo workload | Để GC policy của JVM điều khiển |
| Đọc stack trace mọi thread liên tục | Tăng overhead và lượng dữ liệu | Chỉ lấy thread detail khi cần |
| Public remote JMX không xác thực | Lộ thông tin và có thể cho phép thao tác quản trị | TLS, authentication, least privilege và firewall |
| Công khai VM arguments/system properties | Có thể lộ secret | Allowlist và redact trước khi xuất |
| Dùng extension com.sun như API portable | Phụ thuộc vendor/JDK | Dùng interface chuẩn hoặc adapter có fallback |

## 18. Bài tập thực hành

### Bài 1 — Lấy MXBean

API nào lấy MemoryMXBean và ThreadMXBean?

**Đáp án:** `ManagementFactory.getMemoryMXBean()` và `ManagementFactory.getThreadMXBean()`.

### Bài 2 — MemoryUsage

Phân biệt used, committed và max.

**Đáp án:** used là dung lượng đang sử dụng; committed là dung lượng JVM đã cam kết; max là giới hạn tối đa nếu xác định được.

### Bài 3 — GC metric

`getCollectionTime()` trả -1. Có thể coi thời gian GC là 0 không?

**Đáp án:** không. -1 biểu thị metric không khả dụng; 0 là một giá trị đo khác.

### Bài 4 — Deadlock Java 5

Method nào của ThreadMXBean tìm deadlock monitor trong Java 5?

**Đáp án:** `findMonitorDeadlockedThreads()`. `findDeadlockedThreads()` bổ sung phát hiện ownable synchronizers từ Java 6.

### Bài 5 — Class loading

Metric nào cho biết số class hiện đang được load?

**Đáp án:** `ClassLoadingMXBean.getLoadedClassCount()`.

### Bài 6 — ObjectName

ObjectName chuẩn của Memory MXBean là gì?

**Đáp án:** `java.lang:type=Memory`.

### Bài 7 — API version

`BufferPoolMXBean` thuộc Java 5 hay Java 7?

**Đáp án:** Java 7. Không dùng trực tiếp trong source baseline Java 5.

### Bài 8 — Bảo vệ JMX

Có nên mở remote JMX công khai không xác thực để monitoring client truy cập dễ dàng?

**Đáp án:** không. Dùng TLS, authentication, quyền tối thiểu và giới hạn mạng truy cập.

## Ghi nhớ

- `ManagementFactory` là điểm truy cập chuẩn tới các platform MXBean của JVM và có từ Java 5.
- Các bean cốt lõi gồm Memory, MemoryPool, MemoryManager, GarbageCollector, Thread, Runtime, ClassLoading, Compilation và OperatingSystem.
- `MemoryUsage` phân biệt init, used, committed và max; max có thể không xác định.
- GC count/time và nhiều metric khác có thể trả -1 khi provider không hỗ trợ.
- `ThreadMXBean` hỗ trợ quan sát thread và tìm monitor deadlock; phát hiện ownable synchronizer deadlock bằng API bổ sung từ Java 6.
- Tên memory pool và collector phụ thuộc JVM; hãy duyệt bean thay vì hard-code.
- `getPlatformMBeanServer()` cung cấp platform MBeanServer trong process; nó không tự bật remote JMX.
- Một số API như `getPlatformMXBeans()`, `findDeadlockedThreads()` và `BufferPoolMXBean` thuộc Java 6/7, không phải baseline Java 5.
- Remote JMX phải có TLS, authentication, least privilege và network restriction.
- Diễn giải metric theo thời gian và kết hợp application metrics, GC logs, thread dump và OS metrics.
