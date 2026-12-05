# OperatingSystemMXBean và giới hạn ý nghĩa số liệu hệ thống

## 1. OperatingSystemMXBean cung cấp số liệu nào?

Java Management API cung cấp interface `java.lang.management.OperatingSystemMXBean` để quan sát thông tin về hệ điều hành và môi trường chạy JVM. Ứng dụng lấy instance thông qua `ManagementFactory.getOperatingSystemMXBean()`.

Interface chuẩn cung cấp thông tin nền tảng như tên hệ điều hành, kiến trúc, phiên bản, số processor mà JVM hiện nhìn thấy và system load average nếu nền tảng hỗ trợ.

JDK còn cung cấp extension `com.sun.management.OperatingSystemMXBean` với các metric bổ sung như CPU load toàn hệ thống, CPU time/CPU load của JVM process, bộ nhớ vật lý và swap. Đây là API mở rộng của JDK, không phải hợp đồng portable của Java SE; cần kiểm tra runtime/provider trước khi sử dụng.

Bài thuộc chương **Giám sát JVM** của module **JAVA_VERSION_JAVA5**. Nội dung tập trung vào cách đọc OperatingSystemMXBean, phân biệt số liệu hệ thống và process, hiểu giới hạn của load average/CPU/memory metrics, container awareness, cách lấy mẫu và diễn giải dữ liệu, tích hợp JMX và thiết kế cảnh báo. API chuẩn Java 5 vẫn còn áp dụng; extension và khả năng mới của JDK được ghi rõ phạm vi.

## 2. Lấy OperatingSystemMXBean từ ManagementFactory

Ví dụ cơ bản dùng API Java SE:

~~~java
import java.lang.management.ManagementFactory;
import java.lang.management.OperatingSystemMXBean;

public final class OsMetricsExample {

    public static void main(String[] args) {
        OperatingSystemMXBean os =
            ManagementFactory.getOperatingSystemMXBean();

        System.out.println("Name: " + os.getName());
        System.out.println("Arch: " + os.getArch());
        System.out.println("Version: " + os.getVersion());
        System.out.println(
            "Available processors: " + os.getAvailableProcessors()
        );

        double loadAverage = os.getSystemLoadAverage();

        if (loadAverage < 0.0) {
            System.out.println("Load average: unavailable");
        } else {
            System.out.println("Load average: " + loadAverage);
        }
    }
}
~~~

`ManagementFactory` trả về platform MXBean do JVM cung cấp. Ứng dụng không cần tự khởi tạo implementation của OperatingSystemMXBean.

Các method chuẩn có thể dùng trong Java 5:

| Method | Ý nghĩa |
|---|---|
| `getName()` | Tên hệ điều hành |
| `getArch()` | Kiến trúc hệ thống |
| `getVersion()` | Phiên bản hệ điều hành |
| `getAvailableProcessors()` | Số processor JVM hiện nhìn thấy |
| `getSystemLoadAverage()` | System load average; có thể không được hỗ trợ |

Đây là thông tin quan sát môi trường. Không dùng tên hoặc phiên bản OS để suy luận chính xác mọi đặc tính kernel, container hay cấu hình tài nguyên.

## 3. Phân biệt API Java SE và extension của JDK

Có hai interface cùng tên gần giống nhau:

| Interface | Phạm vi | Nội dung |
|---|---|---|
| `java.lang.management.OperatingSystemMXBean` | Java SE | Thông tin OS cơ bản, processor count, load average |
| `com.sun.management.OperatingSystemMXBean` | Extension JDK | Bổ sung CPU time/load và memory/swap metrics |

Interface trong `com.sun.management` thường có trên các JDK phổ biến nhưng không phải API portable giữa mọi Java implementation. Ứng dụng cần kiểm tra instance trước khi cast:

~~~java
OperatingSystemMXBean base =
    ManagementFactory.getOperatingSystemMXBean();

if (base instanceof com.sun.management.OperatingSystemMXBean) {
    com.sun.management.OperatingSystemMXBean extended =
        (com.sun.management.OperatingSystemMXBean) base;

    // Đọc các metric mở rộng được runtime hỗ trợ.
}
~~~

Nếu ứng dụng biên dịch trực tiếp với extension, build cần có JDK API tương ứng. Trên Java module system, module dùng extension này cần khai báo phụ thuộc module `jdk.management`. Nếu mục tiêu là chạy trên nhiều vendor/runtime, giữ phần extension ở adapter tùy chọn và luôn có đường fallback về interface Java SE.

Không cast trực tiếp mà không kiểm tra. Một JVM có thể cung cấp interface chuẩn nhưng không cung cấp extension của JDK.

## 4. getAvailableProcessors() không phải số lõi vật lý

`getAvailableProcessors()` trả số processor mà JVM hiện có thể sử dụng theo cách runtime nhìn nhận. Con số này có thể khác số socket CPU vật lý, tổng core vật lý, logical processor của host hoặc CPU quota được cấp cho container.

Runtime hiện đại có thể nhận biết một số giới hạn container/cgroup và điều chỉnh số processor nhìn thấy. Hành vi phụ thuộc JDK, phiên bản cập nhật, hệ điều hành và cấu hình. Không giả định mọi JVM cũ đều nhận biết container hoặc mọi quota phân số đều được biểu diễn chính xác thành số nguyên.

Giá trị có thể thay đổi trong vòng đời JVM khi môi trường hoặc giới hạn tài nguyên thay đổi. Nếu hệ thống phụ thuộc vào số processor để điều chỉnh pool, hãy cân nhắc đọc lại theo chu kỳ thay vì cache vĩnh viễn.

Không dùng giá trị này làm bằng chứng rằng ứng dụng có thể tiêu thụ toàn bộ CPU của host. Trong container, CPU quota, cpuset và throttling có thể giới hạn năng lực thực tế.

## 5. getSystemLoadAverage() là load average, không phải CPU percentage

`getSystemLoadAverage()` trả system load average của khoảng thời gian gần nhất mà nền tảng hỗ trợ; hợp đồng Java mô tả giá trị trung bình trong một phút. Trên một số hệ điều hành, metric này không có sẵn và method trả số âm.

Load average không phải phần trăm CPU. Trên hệ Unix-like, nó thường phản ánh số tác vụ đang runnable hoặc chờ chạy và một số trạng thái chờ không ngắt được, theo quy ước của hệ điều hành.

Ví dụ trên máy có 8 logical CPU:

- Load average gần 2 không có nghĩa CPU đang dùng 2%.
- Load average gần 8 có thể biểu thị lượng công việc runnable xấp xỉ năng lực xử lý đồng thời.
- Load average 16 có thể cho thấy nhiều tác vụ đang phải chờ CPU, nhưng cần xem thêm CPU utilization, I/O wait và workload.
- Trên hệ điều hành có định nghĩa khác, không áp dụng máy móc cách diễn giải của Linux.

Không so sánh load average giữa hai máy mà không xét số CPU, OS semantics và workload. Giá trị 4 trên máy 4 CPU có ý nghĩa khác giá trị 4 trên máy 64 CPU.

## 6. Xử lý giá trị không khả dụng

Một số metric trả giá trị sentinel âm khi provider hoặc nền tảng không hỗ trợ. Ví dụ `getSystemLoadAverage()` trả giá trị âm nếu không có load average.

Với extension JDK, các metric load thường dùng `-1.0` để biểu thị không khả dụng; CPU time có thể trả `-1` nếu không thể đo. Hãy kiểm tra tài liệu đúng method và runtime đang chạy.

Quy tắc quan trọng:

- Không đổi giá trị âm thành 0 rồi ghi vào metrics backend.
- Không hiểu “không có số liệu” là “CPU không hoạt động”.
- Ghi nhận trạng thái unavailable riêng.
- Theo dõi tỷ lệ metric thiếu để phát hiện provider hoặc exporter thay đổi.
- Khi hiển thị dashboard, dùng null/gap hoặc trạng thái unavailable thay cho số 0 giả.

Nếu đổi unavailable thành zero, dashboard có thể báo hệ thống hoàn toàn nhàn rỗi dù thực tế không có dữ liệu.

## 7. CPU load toàn hệ thống và CPU load của JVM process

Extension JDK có thể cung cấp các metric CPU riêng:

- `getCpuLoad()`: mức sử dụng CPU gần đây của toàn hệ thống; method này được bổ sung trong JDK 14.
- `getProcessCpuLoad()`: mức sử dụng CPU gần đây của JVM process.

Đây là hai phạm vi khác nhau. Nếu system CPU load cao nhưng process CPU load thấp, nguyên nhân có thể nằm ở process khác, kernel hoặc workload ngoài JVM. Nếu process load cao nhưng system load thấp, JVM có thể đang chiếm phần lớn CPU khả dụng.

Giá trị load được biểu diễn theo tỷ lệ trong khoảng 0.0 đến 1.0 khi có dữ liệu; giá trị âm biểu thị không khả dụng. Nhân 100 nếu muốn hiển thị phần trăm, nhưng phải giữ rõ metric là system hay process.

Không nhầm process CPU load với system CPU load. Cũng không cộng hai giá trị này vì process là một phần của hệ thống.

## 8. Đọc CPU metrics từ extension JDK hiện đại

Trên JDK có extension `com.sun.management.OperatingSystemMXBean`, có thể đọc process CPU load và process CPU time. Các JDK hiện đại còn cung cấp method `getCpuLoad()` cho CPU load toàn hệ thống.

Ví dụ dưới đây nhắm tới JDK hiện đại có các method được sử dụng:

~~~java
import java.lang.management.ManagementFactory;
import com.sun.management.OperatingSystemMXBean;

OperatingSystemMXBean os =
    (OperatingSystemMXBean)
        ManagementFactory.getOperatingSystemMXBean();

double systemCpu = os.getCpuLoad();
double processCpu = os.getProcessCpuLoad();
long processCpuTimeNanos = os.getProcessCpuTime();

if (systemCpu >= 0.0) {
    System.out.println("System CPU: " + (systemCpu * 100.0) + "%");
}

if (processCpu >= 0.0) {
    System.out.println("JVM process CPU: " + (processCpu * 100.0) + "%");
}

if (processCpuTimeNanos >= 0L) {
    System.out.println("JVM CPU time ns: " + processCpuTimeNanos);
}
~~~

`getCpuLoad()` được bổ sung trong JDK 14; không dùng đoạn code này nếu target compile/runtime không có method. Nếu phải hỗ trợ runtime cũ hơn, tạo adapter theo API thực tế của JDK đó hoặc chỉ dùng interface Java SE.

Extension JDK không nên được xem là API portable chỉ vì package có mặt trên một số vendor. Ghi rõ JDK/vendor đã kiểm thử và xử lý trường hợp không có extension.

## 9. Process CPU time là bộ đếm tích lũy

`getProcessCpuTime()` trả tổng thời gian CPU mà JVM process đã sử dụng, thường tính bằng nanosecond. Đây là bộ đếm tích lũy kể từ khi process bắt đầu, không phải thời gian chạy thực tế trên đồng hồ.

Một process có nhiều thread chạy song song có thể tích lũy CPU time nhanh hơn wall-clock time. Ví dụ, nếu hai thread thực sự chạy đồng thời trên hai CPU trong một giây, process có thể tích lũy xấp xỉ hai giây CPU time.

Metric này hữu ích khi tính mức sử dụng trung bình giữa hai lần lấy mẫu:

~~~text
deltaCpu = cpuTime(t2) - cpuTime(t1)
deltaWall = nanoTime(t2) - nanoTime(t1)

CPU percent of one logical CPU =
    deltaCpu / deltaWall * 100
~~~

Nếu muốn biểu diễn tỷ lệ trên tổng năng lực CPU mà JVM nhìn thấy:

~~~text
CPU capacity percent =
    deltaCpu / (deltaWall * availableProcessors) * 100
~~~

Đây là phép tính dựa trên hai sample và processor count tương ứng. Cần kiểm tra cả hai sample hợp lệ, delta dương và processor count lớn hơn 0. Nếu số processor hoặc quota thay đổi giữa hai sample, tỷ lệ chuẩn hóa có thể không còn so sánh trực tiếp được.

Không chia process CPU time cho uptime rồi gọi đó là CPU utilization hiện thời. Kết quả đó là mức sử dụng trung bình từ lúc process khởi động.

## 10. Lấy mẫu CPU bằng System.nanoTime()

Dùng `System.nanoTime()` để đo khoảng thời gian giữa hai lần lấy mẫu. Không dùng `System.currentTimeMillis()` cho phép tính elapsed time vì đồng hồ wall-clock có thể bị điều chỉnh.

Ví dụ:

~~~java
long previousCpu = os.getProcessCpuTime();
long previousWall = System.nanoTime();

Thread.sleep(1000L);

long currentCpu = os.getProcessCpuTime();
long currentWall = System.nanoTime();

if (previousCpu >= 0L
        && currentCpu >= previousCpu
        && currentWall > previousWall) {

    long deltaCpu = currentCpu - previousCpu;
    long deltaWall = currentWall - previousWall;

    double oneCpuPercent =
        (deltaCpu * 100.0) / deltaWall;

    int processors = os.getAvailableProcessors();

    double capacityPercent = processors > 0
        ? oneCpuPercent / processors
        : -1.0;

    System.out.println("CPU of one CPU: " + oneCpuPercent);
    System.out.println("CPU capacity: " + capacityPercent);
}
~~~

Đoạn code là ví dụ lấy mẫu đơn giản. Trong service thật, không gọi sleep trên request thread; dùng scheduler hoặc metrics collector riêng. Đồng thời xử lý metric unavailable, process restart, counter không hợp lệ và processor count thay đổi.

Không giả định chu kỳ lấy mẫu của provider giống chu kỳ lấy mẫu của ứng dụng. `getProcessCpuLoad()` là số liệu gần đây do provider tính; phép delta process CPU time của bạn là số liệu trung bình trên chính khoảng thời gian giữa hai lần đọc.

## 11. Memory metrics của OperatingSystemMXBean extension

Extension JDK cung cấp số liệu bộ nhớ vật lý và swap trên những runtime hỗ trợ. Các method hiện đại gồm:

| Method | Ý nghĩa |
|---|---|
| `getTotalMemorySize()` | Tổng bộ nhớ vật lý hệ thống mà provider báo cáo |
| `getFreeMemorySize()` | Bộ nhớ vật lý còn trống theo provider |
| `getTotalSwapSpaceSize()` | Tổng dung lượng swap |
| `getFreeSwapSpaceSize()` | Dung lượng swap còn trống |

`getTotalMemorySize()` và `getFreeMemorySize()` được bổ sung trong extension JDK từ JDK 14; cần target JDK có hỗ trợ. Chúng không thuộc interface Java SE chuẩn.

Số liệu physical memory là số liệu cấp hệ thống theo cách provider nhìn thấy. Trong môi trường container, giá trị có thể phản ánh host hoặc giới hạn mà runtime/provider nhận biết; không giả định mọi JDK đều báo chính xác memory limit của container.

`getFreeMemorySize()` không phải heap còn trống của JVM. Không dùng phép tính tổng physical memory trừ free physical memory để suy ra chính xác bộ nhớ mà Java application đang chiếm.

## 12. Phân biệt physical memory, JVM heap và virtual memory

Các khái niệm bộ nhớ thường bị nhầm:

| Metric | Phạm vi | API phù hợp |
|---|---|---|
| Physical memory | Bộ nhớ vật lý hệ thống | JDK OS MXBean extension hoặc OS/container metrics |
| JVM heap used/committed/max | Heap do JVM quản lý | MemoryMXBean |
| Non-heap memory | Metaspace, code cache và pool liên quan | MemoryMXBean/MemoryPoolMXBean |
| Direct buffer | Buffer ngoài heap do NIO quản lý | BufferPoolMXBean |
| Process resident memory (RSS) | Trang bộ nhớ thực sự resident của process | OS/container metrics hoặc exporter phù hợp |
| Virtual memory size | Không gian địa chỉ virtual của process | OS-specific process metrics |

Để xem heap:

~~~java
import java.lang.management.ManagementFactory;
import java.lang.management.MemoryMXBean;
import java.lang.management.MemoryUsage;

MemoryMXBean memory =
    ManagementFactory.getMemoryMXBean();

MemoryUsage heap = memory.getHeapMemoryUsage();

System.out.println("Heap used: " + heap.getUsed());
System.out.println("Heap committed: " + heap.getCommitted());
System.out.println("Heap max: " + heap.getMax());
~~~

`getMax()` có thể trả giá trị âm nếu không xác định. Heap committed là dung lượng JVM đã commit, không đồng nghĩa toàn bộ dung lượng đó đang được ứng dụng sử dụng.

Physical memory, RSS, virtual memory và heap có quan hệ nhưng không thể thay thế nhau. Ví dụ, RSS còn gồm thread stack, native memory, direct buffer, code cache và các vùng native khác ngoài heap.

## 13. Container và cgroup làm thay đổi cách diễn giải

Trong container, host có thể có nhiều CPU và RAM hơn phần tài nguyên được cấp cho container. Một số JDK hiện đại nhận biết container và điều chỉnh một phần thông tin mà JVM nhìn thấy; tuy nhiên mức độ hỗ trợ phụ thuộc phiên bản JDK, OS, cgroup version và cấu hình runtime.

Cần phân biệt:

- CPU quota: giới hạn thời gian CPU container được phép sử dụng trong một chu kỳ.
- CPU shares/weight: trọng số cạnh tranh CPU khi có contention, không phải quota cứng.
- Cpuset: tập CPU mà container được phép chạy.
- Memory limit: giới hạn bộ nhớ container.
- Host physical memory: tổng bộ nhớ của máy host.
- JVM heap max: giới hạn heap do cấu hình JVM và ergonomics quyết định.

`getAvailableProcessors()` không phải API đọc trực tiếp mọi chi tiết cgroup. `getTotalMemorySize()` cũng không nên được giả định là memory limit của container trên mọi runtime.

Đối với dashboard container, lấy CPU throttling, quota, memory limit/current usage từ container runtime hoặc cgroup metrics phù hợp. Dùng OperatingSystemMXBean như một góc nhìn của JVM/JDK và đối chiếu với nguồn container-level.

Nếu JVM chạy trong Kubernetes, cần đối chiếu request/limit của container với số liệu runtime. Một pod có thể bị CPU throttling dù CPU utilization trung bình chưa chạm 100% theo cách biểu diễn của một metric khác.

## 14. Không suy luận nguyên nhân chỉ từ một metric

OperatingSystemMXBean cung cấp tín hiệu, không tự chẩn đoán root cause.

Ví dụ:

- Load average cao nhưng process CPU thấp: có thể workload khác đang dùng CPU hoặc hệ thống chờ I/O.
- Process CPU cao và request latency cao: có thể ứng dụng đang tính toán nhiều, GC hoặc contention; cần xem thêm thread/GC/profile.
- Physical memory free thấp nhưng heap usage thấp: có thể native memory, cache hệ điều hành hoặc process khác đang dùng RAM.
- Swap usage tăng: có thể memory pressure, nhưng cần kiểm tra swap-in/out và latency.
- Available processors thấp hơn dự kiến: có thể container/cpuset hoặc runtime config.

Kết hợp nhiều nguồn:

- ThreadMXBean cho thread count, deadlock detection và CPU time theo thread nếu hỗ trợ.
- MemoryMXBean/MemoryPoolMXBean cho heap và non-heap.
- GarbageCollectorMXBean cho collection count/time.
- BufferPoolMXBean cho direct/mapped buffer pool.
- Application metrics cho request rate, latency, queue depth, errors.
- OS/container exporter cho CPU throttling, RSS, disk và network.

Không cảnh báo chỉ vì một số liệu tăng trong một sample. Xem xu hướng, thời gian duy trì và tác động đến service.

## 15. Platform MXBean cũng được công bố qua JMX

OperatingSystemMXBean là platform MXBean và được công bố trong platform MBean server. ObjectName chuẩn của operating system MXBean là:

~~~text
java.lang:type=OperatingSystem
~~~

Có thể lấy platform MBean server:

~~~java
import java.lang.management.ManagementFactory;
import javax.management.MBeanServer;

MBeanServer server =
    ManagementFactory.getPlatformMBeanServer();
~~~

Công cụ JMX có thể đọc attribute của platform MXBean nếu runtime/provider công bố chúng. Các attribute mở rộng phụ thuộc JDK. Tên attribute và khả năng hiển thị cần được kiểm tra trên runtime thực tế.

Không giả định mọi attribute extension đều có trên mọi Java implementation. Nếu exporter dùng JMX query, hãy xử lý attribute không tồn tại hoặc giá trị unavailable.

## 16. Bảo vệ JMX monitoring endpoint

JMX có thể tiết lộ tên process, phiên bản runtime, hệ điều hành, số liệu tài nguyên và một số thông tin vận hành khác. Remote JMX cũng có thể cung cấp thao tác quản trị nếu được cấu hình quyền rộng.

Nguyên tắc vận hành:

- Không mở remote JMX không xác thực ra mạng công cộng.
- Bật authentication và TLS khi cần remote access.
- Giới hạn network access bằng firewall, private network hoặc service mesh policy.
- Dùng tài khoản monitoring với quyền tối thiểu.
- Không đưa password JMX vào command line, log hoặc source control.
- Theo dõi và audit truy cập quản trị.
- Ưu tiên exporter/agent được quản lý thay vì tự mở một endpoint tùy tiện.

Các cấu hình remote JMX phụ thuộc runtime và môi trường triển khai. Hãy theo hướng dẫn bảo mật của JDK đang dùng; không coi việc chỉ đổi port là biện pháp bảo vệ.

## 17. Lấy mẫu và xuất metric đúng cách

Một collector thường lấy snapshot theo chu kỳ, chuyển thành metric có tên và label rõ ràng.

Ví dụ các metric có thể xuất:

| Metric | Loại dữ liệu | Ghi chú |
|---|---|---|
| `jvm_os_available_processors` | Gauge | Số processor JVM nhìn thấy |
| `jvm_os_system_load_average_1m` | Gauge | Không phải CPU percent |
| `jvm_process_cpu_time_seconds_total` | Counter | Bộ đếm CPU time tích lũy |
| `jvm_process_cpu_load_ratio` | Gauge | Process CPU load từ extension |
| `system_cpu_load_ratio` | Gauge | CPU load toàn hệ thống từ extension |
| `system_memory_total_bytes` | Gauge | Physical memory theo provider |
| `system_memory_free_bytes` | Gauge | Physical memory free theo provider |
| `system_swap_free_bytes` | Gauge | Swap còn trống |

Đối với CPU time, ưu tiên xuất counter tích lũy theo giây; hệ thống metrics có thể tính rate từ counter. Nếu tự tính phần trăm, ghi rõ mẫu số là một logical CPU hay tổng năng lực CPU khả dụng.

Label nên có cardinality thấp và ổn định. Không thêm username, request ID, session ID hoặc dữ liệu tùy biến mỗi request vào label.

Nếu metric không khả dụng, biểu diễn missing/unavailable thay vì ghi 0. Ghi kèm phiên bản JDK/provider trong metadata hoặc thông tin target để phân tích khác biệt giữa môi trường.

## 18. Chu kỳ lấy mẫu và độ trễ metric

CPU load do provider cung cấp thường là số liệu gần đây được tính từ một khoảng thời gian nội bộ. Nó không nhất thiết phản ánh đúng thời điểm gọi method và không nhất thiết đồng bộ với chu kỳ scrape của Prometheus hoặc agent.

Khi thiết kế collector:

- Chọn chu kỳ lấy mẫu phù hợp mục tiêu quan sát, không poll quá dày mà không có lý do.
- Giữ timestamp của sample.
- Không so sánh hai metric nếu cửa sổ lấy mẫu khác nhau mà không ghi nhận điều đó.
- Dùng delta counter với thời gian monotonic để tính rate.
- Xử lý process restart hoặc counter không hợp lệ.
- Giữ missing value riêng với zero.
- Tránh tạo nhiều collector độc lập cùng poll một metric với tần suất cao.

Metric load average có cửa sổ một phút theo hợp đồng method, trong khi process CPU load là “recent” theo provider. Không gộp chúng thành một series hoặc áp cùng ngưỡng mà không xét semantics.

## 19. Thiết kế cảnh báo từ OperatingSystemMXBean

Một cảnh báo hữu ích cần liên kết metric với tác động dịch vụ:

- Load average cao kéo dài và request latency tăng có thể cho thấy CPU pressure.
- Process CPU load cao kéo dài kết hợp queue tăng có thể cho thấy ứng dụng bão hòa CPU.
- System CPU cao nhưng process CPU thấp gợi ý xem workload ngoài JVM hoặc host.
- Physical memory free thấp kết hợp container memory gần limit có thể báo nguy cơ OOM.
- Swap-in/out tăng và latency xấu có thể cho thấy memory pressure.
- Available processors thay đổi có thể cần xem lại pool sizing hoặc container configuration.

Dùng ngưỡng theo baseline của workload, thời gian duy trì và mức độ ảnh hưởng. Không cảnh báo chỉ vì load average vượt một số cố định trên mọi loại máy.

Nếu metric trả unavailable, tạo cảnh báo về chất lượng telemetry khi metric đó là bắt buộc. Không chuyển unavailable thành cảnh báo CPU bằng 0 hoặc 100.

## 20. Ví dụ tổng hợp: collector có fallback

Ví dụ Java SE lấy thông tin portable và kiểm tra extension trước khi đọc metric mở rộng:

~~~java
import java.lang.management.ManagementFactory;
import java.lang.management.OperatingSystemMXBean;

public final class OperatingSystemCollector {

    public static void collect() {
        OperatingSystemMXBean base =
            ManagementFactory.getOperatingSystemMXBean();

        System.out.println("os.name=" + base.getName());
        System.out.println("os.arch=" + base.getArch());
        System.out.println(
            "os.processors=" + base.getAvailableProcessors()
        );

        double load = base.getSystemLoadAverage();

        if (load >= 0.0) {
            System.out.println("os.load.average.1m=" + load);
        } else {
            System.out.println("os.load.average.1m=unavailable");
        }

        if (base instanceof com.sun.management.OperatingSystemMXBean) {
            com.sun.management.OperatingSystemMXBean extended =
                (com.sun.management.OperatingSystemMXBean) base;

            double processLoad = extended.getProcessCpuLoad();
            long processCpuTime = extended.getProcessCpuTime();

            if (processLoad >= 0.0) {
                System.out.println(
                    "jvm.process.cpu.load=" + processLoad
                );
            }

            if (processCpuTime >= 0L) {
                System.out.println(
                    "jvm.process.cpu.time.ns=" + processCpuTime
                );
            }
        }
    }
}
~~~

Ví dụ này dùng các method phổ biến của extension JDK; nếu target JDK/provider không có method hoặc interface, cần adapter phù hợp. Nó không gọi các method JDK mới hơn như `getCpuLoad()` hoặc `getTotalMemorySize()`, vì vậy có thể biên dịch trên các JDK có extension tương ứng cũ hơn. Để dùng method mới, tạo collector riêng với target JDK phù hợp.

Trong production, không in metric trực tiếp ra stdout theo mỗi lần gọi. Đưa giá trị vào metrics registry có timestamp, đơn vị, trạng thái availability và label ổn định.

## 21. Những giới hạn và sai lầm thường gặp

| Sai lầm | Vì sao sai | Cách xử lý |
|---|---|---|
| Xem load average là CPU percentage | Hai metric có semantics khác nhau | Đọc như load average, xét OS và processor count |
| Xem available processors là số core vật lý | JVM có thể nhìn thấy quota/cpuset/runtime limit | Diễn giải là số processor JVM hiện nhìn thấy |
| Xem system CPU load là process CPU load | Khác phạm vi đo | Xuất hai metric riêng |
| Xem physical free memory là heap free | Hai vùng quản lý khác nhau | Dùng MemoryMXBean cho heap |
| Xem total physical memory là container limit | Provider có thể báo host/system view | Đọc cgroup/container metrics riêng |
| Đổi -1 thành 0 | Mất nghĩa unavailable | Giữ missing state |
| Dùng CPU time tích lũy làm CPU percent hiện thời | Thiếu delta và elapsed time | Lấy hai sample và tính rate |
| Dùng currentTimeMillis để đo elapsed | Wall clock có thể nhảy | Dùng nanoTime |
| Giả định extension com.sun là portable | Không thuộc Java SE contract | Feature detection và fallback |
| Poll quá dày | Tăng overhead và tạo dữ liệu nhiễu | Chọn chu kỳ có mục đích |
| Chẩn đoán root cause từ một metric | Một metric không đủ ngữ cảnh | Kết hợp JVM, application và OS metrics |
| Mở JMX remote không bảo vệ | Lộ thông tin và thao tác quản trị | Authentication, TLS, network restrictions |

## 22. Bài tập tự kiểm tra

### Bài 1 — API chuẩn

Lấy OperatingSystemMXBean từ đâu?

**Đáp án:** `ManagementFactory.getOperatingSystemMXBean()`.

### Bài 2 — Processor count

`getAvailableProcessors()` có luôn là số core vật lý của host không?

**Đáp án:** Không. Nó là số processor JVM hiện nhìn thấy; có thể bị ảnh hưởng bởi runtime và giới hạn container.

### Bài 3 — Load average

`getSystemLoadAverage()` trả về CPU percentage phải không?

**Đáp án:** Không. Đây là load average; trên một số nền tảng không hỗ trợ thì trả giá trị âm.

### Bài 4 — Process CPU

Khác biệt giữa process CPU time và process CPU load là gì?

**Đáp án:** CPU time là bộ đếm tích lũy thời gian CPU process đã dùng; CPU load là ước lượng mức sử dụng gần đây theo provider.

### Bài 5 — Physical memory

`getFreeMemorySize()` có phải heap free của JVM không?

**Đáp án:** Không. Nó là số liệu bộ nhớ vật lý theo extension JDK; dùng MemoryMXBean để xem heap.

### Bài 6 — Unavailable

Vì sao không đổi metric -1 thành 0?

**Đáp án:** Vì -1 biểu thị metric không khả dụng, còn 0 biểu thị đã đo và không có tải. Hai ý nghĩa khác nhau.

### Bài 7 — Container

Vì sao cần đối chiếu OperatingSystemMXBean với cgroup metrics?

**Đáp án:** OS MXBean có thể phản ánh system/host view hoặc cách runtime nhận biết; cgroup metrics cho biết quota và giới hạn thực tế của container.

### Bài 8 — CPU sampling

Muốn tính process CPU percentage từ CPU time, cần những giá trị nào?

**Đáp án:** Hai sample process CPU time, hai mốc System.nanoTime(), và processor count nếu muốn chuẩn hóa theo tổng năng lực CPU.

## 23. Ghi nhớ khi áp dụng trong Java hiện đại

**OperatingSystemMXBean là nguồn telemetry về hệ điều hành và môi trường JVM, không phải một bảng điều khiển đầy đủ cho sức khỏe ứng dụng.** Interface chuẩn Java SE cung cấp tên, kiến trúc, phiên bản, processor count và load average. Extension JDK bổ sung CPU time/load cùng physical memory và swap metrics, nhưng cần feature detection và không được coi là API portable.

Load average không phải CPU percentage; process CPU khác system CPU; physical memory khác heap; host memory khác container limit. Giá trị âm thường biểu thị unavailable và phải được giữ nguyên ý nghĩa. Khi tính CPU rate, lấy delta CPU time trên delta monotonic wall time.

Kết hợp OS MXBean với MemoryMXBean, ThreadMXBean, GC metrics, application metrics và container metrics. Lấy mẫu theo chu kỳ hợp lý, bảo vệ JMX endpoint và thiết kế cảnh báo theo xu hướng cùng tác động dịch vụ. Chỉ dùng metric đúng phạm vi và đúng semantics để tránh kết luận sai về CPU, memory hoặc năng lực thực tế của JVM.
