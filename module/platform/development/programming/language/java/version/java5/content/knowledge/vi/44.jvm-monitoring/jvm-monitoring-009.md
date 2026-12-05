# RuntimeMXBean, CompilationMXBean và đặc tính JVM

## 1. Bối cảnh và mục tiêu

Java Management Extensions (JMX) cung cấp API quản lý và giám sát JVM. Từ Java 5, package `java.lang.management` cung cấp các platform MXBean để đọc thông tin runtime mà không cần phụ thuộc trực tiếp vào implementation riêng của nhà cung cấp JVM.

Hai MXBean hữu ích khi quan sát vòng đời và hoạt động biên dịch của JVM:

- **`RuntimeMXBean`** mô tả runtime đang chạy: tên/định danh runtime, thời điểm khởi động, uptime, thông tin VM/specification, tham số khởi chạy, classpath và một số system properties.
- **`CompilationMXBean`** mô tả hệ thống biên dịch của VM: tên compiler, khả năng đo thời gian biên dịch và tổng thời gian biên dịch tích lũy.

Hai bean này bổ sung góc nhìn cho giám sát JVM. `RuntimeMXBean` giúp xác định process đang chạy phiên bản/cấu hình nào và đã hoạt động bao lâu. `CompilationMXBean` giúp quan sát chi phí biên dịch JIT nếu VM cung cấp metric đó. Chúng không thay thế đo CPU, heap, GC, thread hay latency của ứng dụng.

Các API trong bài có từ Java 5 và vẫn có giá trị trên JDK hiện đại. Nội dung tập trung vào API chuẩn; không dựa vào công cụ hoặc MXBean riêng của một vendor.

Sau bài học, bạn có thể:

- Lấy `RuntimeMXBean` và `CompilationMXBean` qua `ManagementFactory`.
- Đọc tên runtime, thông tin VM/specification, start time và uptime.
- Phân biệt VM input arguments với tham số của `main()`.
- Đọc có chọn lọc system properties và nhận diện dữ liệu nhạy cảm.
- Kiểm tra khả năng hỗ trợ compilation time trước khi đọc metric.
- Hiểu đơn vị và tính tích lũy của total compilation time.
- Tính delta metric giữa hai lần lấy mẫu mà không diễn giải sai.
- Đưa thông tin MXBean vào hệ thống giám sát mà vẫn bảo vệ JMX endpoint.

## 2. Lấy các platform MXBean

`ManagementFactory` là điểm truy cập chuẩn:

~~~java
import java.lang.management.CompilationMXBean;
import java.lang.management.ManagementFactory;
import java.lang.management.RuntimeMXBean;

RuntimeMXBean runtime = ManagementFactory.getRuntimeMXBean();
CompilationMXBean compilation =
        ManagementFactory.getCompilationMXBean();
~~~

`getRuntimeMXBean()` trả về MXBean mô tả runtime của JVM hiện tại. `getCompilationMXBean()` trả về MXBean của hệ thống biên dịch; giá trị có thể là `null` nếu VM không có compilation system.

Không tạo các implementation MXBean bằng `new`. Các đối tượng này đại diện cho runtime đang chạy và do JVM cung cấp.

`RuntimeMXBean` và `CompilationMXBean` là platform MXBean. Chúng có thể được truy cập trực tiếp trong process hoặc thông qua MBean server/JMX khi hệ thống quản trị được cấu hình. Việc lấy MXBean trong process không tự mở cổng quản trị từ xa.

## 3. RuntimeMXBean: định danh và thông tin VM

Các thuộc tính nhận dạng thường dùng:

| Phương thức | Ý nghĩa |
| --- | --- |
| `getName()` | Tên/định danh của runtime, thường có dạng phụ thuộc implementation. |
| `getVmName()` | Tên máy ảo Java. |
| `getVmVendor()` | Nhà cung cấp VM. |
| `getVmVersion()` | Phiên bản VM. |
| `getSpecName()` | Tên specification mà VM triển khai. |
| `getSpecVendor()` | Nhà cung cấp specification. |
| `getSpecVersion()` | Phiên bản specification. |
| `getManagementSpecVersion()` | Phiên bản Java Management specification mà VM hỗ trợ. |

Ví dụ:

~~~java
RuntimeMXBean runtime = ManagementFactory.getRuntimeMXBean();

System.out.println("Runtime name: " + runtime.getName());
System.out.println("VM name: " + runtime.getVmName());
System.out.println("VM vendor: " + runtime.getVmVendor());
System.out.println("VM version: " + runtime.getVmVersion());
System.out.println("Specification: " + runtime.getSpecName());
System.out.println("Specification version: " + runtime.getSpecVersion());
System.out.println("Management spec: "
        + runtime.getManagementSpecVersion());
~~~

`getName()` thường chứa PID và hostname, ví dụ `1234@host`, nhưng định dạng này không phải hợp đồng portable để tách PID. Hãy xem nó như một runtime identifier; nếu hệ thống cần PID chuẩn, lấy PID từ nền tảng/process supervisor hoặc API phù hợp với JDK mục tiêu.

Các thông tin VM/specification phù hợp để gắn vào log khởi động, diagnostic snapshot hoặc nhãn môi trường. Không nên giả định chúng là danh tính duy nhất của một instance JVM; nhiều process có thể có cùng tên và phiên bản VM.

## 4. Thời điểm khởi động và uptime

`RuntimeMXBean` cung cấp hai metric thời gian:

- `getStartTime()`: thời điểm JVM bắt đầu, tính bằng milliseconds từ epoch.
- `getUptime()`: thời gian JVM đã chạy, tính bằng milliseconds.

~~~java
RuntimeMXBean runtime = ManagementFactory.getRuntimeMXBean();

long startTimeMillis = runtime.getStartTime();
long uptimeMillis = runtime.getUptime();

System.out.println("Start time (epoch ms): " + startTimeMillis);
System.out.println("Uptime (ms): " + uptimeMillis);
~~~

Có thể đổi uptime sang giây để hiển thị:

~~~java
long uptimeSeconds = runtime.getUptime() / 1000L;
System.out.println("Uptime (seconds): " + uptimeSeconds);
~~~

Uptime là thời lượng kể từ lúc JVM khởi động, không phải thời gian process đã dùng CPU. Một JVM có uptime 10 giờ có thể chỉ sử dụng CPU một phần nhỏ trong khoảng đó.

`getStartTime()` hữu ích để nhận diện một JVM restart giữa hai lần lấy mẫu. Khi start time thay đổi, không nên lấy hiệu hai counter tích lũy trước/sau như thể chúng thuộc cùng một process.

## 5. Tham số khởi chạy, classpath và library path

`RuntimeMXBean` cung cấp một số thông tin cấu hình:

| Phương thức | Nội dung |
| --- | --- |
| `getInputArguments()` | Các đối số truyền cho JVM khi khởi chạy, không phải đối số ứng dụng truyền vào `main(String[] args)`. |
| `getClassPath()` | Classpath của ứng dụng. |
| `getLibraryPath()` | Đường dẫn thư viện native mà VM sử dụng. |
| `getBootClassPath()` | Boot class path trên VM hỗ trợ thuộc tính này. |
| `isBootClassPathSupported()` | Cho biết VM có hỗ trợ boot class path hay không. |

Ví dụ lấy số lượng VM arguments mà không in nội dung:

~~~java
import java.util.List;

RuntimeMXBean runtime = ManagementFactory.getRuntimeMXBean();
List<String> vmArguments = runtime.getInputArguments();

System.out.println("VM argument count: " + vmArguments.size());
~~~

`getInputArguments()` có thể chứa các giá trị `-Dkey=value`, đường dẫn, tham số agent hoặc cấu hình nội bộ. Một số hệ thống vô tình truyền password, token hoặc thông tin nhạy cảm qua command line. Không log toàn bộ danh sách này vào log tập trung.

Classpath và library path có thể tiết lộ cấu trúc triển khai, thư mục người dùng, tên artifact hoặc đường dẫn nội bộ. Chỉ xuất chúng khi có mục đích chẩn đoán và quyền truy cập phù hợp.

### 5.1. Boot class path không phải lúc nào cũng có

Không gọi `getBootClassPath()` một cách vô điều kiện:

~~~java
if (runtime.isBootClassPathSupported()) {
    String bootClassPath = runtime.getBootClassPath();
    // Chỉ sử dụng trong diagnostic có kiểm soát.
}
~~~

Nếu VM không hỗ trợ, `getBootClassPath()` có thể ném `UnsupportedOperationException`. Trên các JDK hiện đại, mô hình runtime/module và cách phân phối class nền tảng đã thay đổi; không xây dựng logic ứng dụng phụ thuộc vào việc boot class path luôn tồn tại.

## 6. System properties của JVM

`getSystemProperties()` trả về map các system properties của runtime:

~~~java
import java.util.Map;

Map<String, String> properties = runtime.getSystemProperties();

String javaVersion = properties.get("java.version");
String vmName = properties.get("java.vm.name");
String osName = properties.get("os.name");
String userDir = properties.get("user.dir");
~~~

Nên đọc theo allowlist các key thực sự cần cho chẩn đoán. Ví dụ `java.version`, `java.vm.name` và `os.name` thường hữu ích để gắn vào thông tin môi trường.

Không dump toàn bộ map. System properties có thể chứa cấu hình proxy, đường dẫn nội bộ, tên người dùng, endpoint, token hoặc dữ liệu do ứng dụng tự đặt. Tránh đưa các giá trị nhạy cảm vào log, metric label hoặc dashboard nhiều người truy cập.

Một số thao tác đọc thông tin quản lý có thể bị hạn chế trong môi trường bảo mật hoặc bởi policy của runtime. Xử lý `SecurityException` ở lớp thu thập metric và báo trạng thái thiếu dữ liệu thay vì làm hỏng luồng xử lý nghiệp vụ.

## 7. CompilationMXBean: hệ thống biên dịch

JVM có thể thực thi bytecode bằng interpreter, compiler JIT hoặc kết hợp các chế độ đó. `CompilationMXBean` cung cấp thông tin về hệ thống biên dịch:

| Phương thức | Ý nghĩa |
| --- | --- |
| `getName()` | Tên hệ thống compiler, nếu có. |
| `isCompilationTimeMonitoringSupported()` | Cho biết VM có hỗ trợ đo tổng thời gian biên dịch hay không. |
| `getTotalCompilationTime()` | Tổng thời gian biên dịch tích lũy, tính bằng milliseconds. |

Không phải mọi VM đều có compilation system. `ManagementFactory.getCompilationMXBean()` có thể trả `null`. Ngay cả khi bean tồn tại, metric thời gian biên dịch vẫn có thể không được hỗ trợ.

Ví dụ:

~~~java
CompilationMXBean compilation =
        ManagementFactory.getCompilationMXBean();

if (compilation == null) {
    System.out.println("No compilation system is exposed");
} else {
    System.out.println("Compiler: " + compilation.getName());

    if (compilation.isCompilationTimeMonitoringSupported()) {
        long totalMillis =
                compilation.getTotalCompilationTime();
        System.out.println("Total compilation time (ms): "
                + totalMillis);
    } else {
        System.out.println("Compilation time monitoring unsupported");
    }
}
~~~

Hãy gọi `getTotalCompilationTime()` sau khi kiểm tra `isCompilationTimeMonitoringSupported()`. Nếu không được hỗ trợ, thao tác đọc có thể ném `UnsupportedOperationException`.

## 8. Hiểu đúng total compilation time

`getTotalCompilationTime()` trả về tổng thời gian VM đã dành cho biên dịch kể từ khi runtime bắt đầu. Đơn vị là milliseconds. Đây là counter tích lũy, không phải:

- CPU time tổng của toàn JVM.
- Wall-clock uptime.
- Thời gian một request cụ thể đã tiêu tốn.
- Thời gian thực thi method sau khi JIT compile.
- Phần trăm CPU mà compiler đang sử dụng.

Ví dụ, nếu counter tăng từ 12.000 ms lên 12.450 ms trong một khoảng lấy mẫu, VM đã ghi nhận thêm khoảng 450 ms thời gian biên dịch trong khoảng đó. Không có nghĩa ứng dụng bị dừng 450 ms; compiler có thể chạy song song với các thread ứng dụng.

Metric này hữu ích khi phân tích startup, warm-up hoặc workload có nhiều code được compile. Nó không đủ để kết luận JIT đang gây vấn đề. Hãy đối chiếu với CPU, latency, compilation events và các metric khác của runtime.

## 9. Lấy mẫu và tính delta

Do tổng thời gian biên dịch là counter tích lũy, hệ thống giám sát thường lấy hai mẫu rồi tính chênh lệch:

~~~java
long firstStartTime = runtime.getStartTime();
long firstCompilationTime = compilation.getTotalCompilationTime();

// ... chờ tới lần lấy mẫu tiếp theo ...

long secondStartTime = runtime.getStartTime();
long secondCompilationTime = compilation.getTotalCompilationTime();

if (firstStartTime == secondStartTime
        && secondCompilationTime >= firstCompilationTime) {
    long compilationMillis =
            secondCompilationTime - firstCompilationTime;
    System.out.println("Compilation during interval (ms): "
            + compilationMillis);
} else {
    // JVM đã restart hoặc counter không còn liên tục.
    // Bắt đầu một chu kỳ lấy mẫu mới.
}
~~~

Khi tính delta:

1. Ghi nhận `getStartTime()` cùng mẫu đầu tiên.
2. Lấy lại cả start time và compilation time ở mẫu tiếp theo.
3. Chỉ trừ counter nếu start time không đổi và counter không giảm.
4. Nếu JVM restart hoặc counter reset/không hợp lệ, khởi tạo baseline mới.
5. Gắn timestamp của hệ thống giám sát để biết khoảng lấy mẫu thực tế.

Không chia delta compilation milliseconds cho uptime để gọi kết quả là CPU utilization. Nếu cần tỷ lệ thời gian biên dịch trên khoảng quan sát, có thể tính tỷ lệ tham khảo `deltaCompilationTime / elapsedWallTime`, nhưng đây không phải phần trăm CPU process và có thể vượt 100% khi nhiều compiler thread hoạt động song song.

## 10. Ví dụ thu thập snapshot có chọn lọc

Ví dụ sau gom thông tin runtime và compilation vào một lần đọc:

~~~java
import java.lang.management.CompilationMXBean;
import java.lang.management.ManagementFactory;
import java.lang.management.RuntimeMXBean;
import java.util.Map;

public final class JvmSnapshot {
    public static void print() {
        RuntimeMXBean runtime =
                ManagementFactory.getRuntimeMXBean();

        System.out.println("Runtime: " + runtime.getName());
        System.out.println("VM: " + runtime.getVmName());
        System.out.println("VM version: " + runtime.getVmVersion());
        System.out.println("VM vendor: " + runtime.getVmVendor());
        System.out.println("Start time: " + runtime.getStartTime());
        System.out.println("Uptime ms: " + runtime.getUptime());

        Map<String, String> properties =
                runtime.getSystemProperties();
        System.out.println("Java version: "
                + properties.get("java.version"));
        System.out.println("OS name: "
                + properties.get("os.name"));

        CompilationMXBean compilation =
                ManagementFactory.getCompilationMXBean();
        if (compilation != null
                && compilation.isCompilationTimeMonitoringSupported()) {
            System.out.println("Compiler: " + compilation.getName());
            System.out.println("Compilation time ms: "
                    + compilation.getTotalCompilationTime());
        } else {
            System.out.println("Compilation time metric unavailable");
        }
    }
}
~~~

Ví dụ chỉ in một số trường đã chọn. Trong production, nên trả snapshot về collector hoặc logger có cấu trúc, gắn runtime start time và không log các giá trị nhạy cảm.

Các MXBean là nguồn dữ liệu tại thời điểm gọi. Những phương thức được gọi liên tiếp không tạo ra một snapshot nguyên tử của toàn JVM; các counter và uptime có thể thay đổi giữa hai lời gọi.

## 11. Truy cập qua MBeanServer và JMX

`ManagementFactory.getPlatformMBeanServer()` trả về platform MBean server của JVM:

~~~java
import java.lang.management.ManagementFactory;
import javax.management.MBeanServer;

MBeanServer mbeanServer =
        ManagementFactory.getPlatformMBeanServer();
~~~

Platform MBean server đăng ký các platform MXBean để công cụ quản trị có thể truy vấn theo JMX. Các ObjectName chuẩn thường dùng cho hai bean:

- `java.lang:type=Runtime`
- `java.lang:type=Compilation`

Có thể dùng JConsole hoặc một JMX client được cấu hình phù hợp để quan sát thuộc tính và thao tác quản lý được expose. `getPlatformMBeanServer()` chỉ lấy server trong process; muốn truy cập từ xa cần cấu hình connector/agent JMX riêng.

Không mở JMX remote endpoint không xác thực trên mạng công cộng. Với quản trị từ xa:

- Bật authentication và phân quyền người dùng.
- Dùng TLS cho kết nối quản trị.
- Giới hạn địa chỉ mạng/firewall và chỉ cấp quyền cần thiết.
- Không để credential JMX trong command line hoặc log.
- Tách quyền đọc metric khỏi quyền thực hiện thao tác quản trị nếu nền tảng hỗ trợ.
- Theo dõi truy cập quản trị như một kênh đặc quyền.

JMX có thể cung cấp thông tin chi tiết về runtime và cấu hình. Quyền đọc rộng có thể tiết lộ đường dẫn, tham số khởi chạy hoặc system properties; quyền ghi/operation còn có thể tác động tới JVM. Không xem cổng JMX là endpoint monitoring vô hại.

## 12. Đưa metric vào hệ thống giám sát

Một collector có thể xuất các trường có giá trị ổn định:

| Metric/field | Loại dữ liệu | Cách sử dụng |
| --- | --- | --- |
| `runtime_start_time_ms` | Timestamp | Phát hiện restart và xác định thế hệ process. |
| `runtime_uptime_ms` | Gauge | Quan sát thời gian process đã sống. |
| `runtime_vm_name` | Metadata | Phân nhóm theo loại VM. |
| `runtime_vm_version` | Metadata | Đối chiếu môi trường triển khai. |
| `compilation_time_total_ms` | Counter | Theo dõi tổng thời gian biên dịch tích lũy. |
| `compilation_time_delta_ms` | Delta theo interval | Quan sát hoạt động biên dịch trong khoảng lấy mẫu. |
| `compilation_time_supported` | Boolean/state | Phân biệt metric bằng 0 với metric không được hỗ trợ. |

Không biến các trường có cardinality cao như classpath, library path, input arguments hoặc toàn bộ system properties thành metric labels. Chúng làm tăng cardinality, gây lộ thông tin và khó kiểm soát chi phí lưu trữ. Nếu cần, lưu trong diagnostic snapshot có kiểm soát quyền truy cập và thời hạn lưu trữ.

Khi bean không tồn tại hoặc metric không hỗ trợ, biểu diễn rõ trạng thái `unavailable`/`unsupported`; không ghi số 0 vì số 0 có thể bị hiểu nhầm là JVM chưa từng compile.

## 13. Giới hạn và khác biệt giữa các JVM

JMX API là chuẩn, nhưng giá trị cụ thể phụ thuộc runtime:

- `getName()` không có định dạng portable để trích PID.
- VM name/vendor/version thay đổi theo nhà cung cấp và bản build.
- `getInputArguments()` chỉ phản ánh VM input arguments mà implementation cung cấp; không phải danh sách đối số ứng dụng.
- Boot class path không được hỗ trợ trên mọi VM và không phải khái niệm phù hợp cho mọi runtime hiện đại.
- `CompilationMXBean` có thể không tồn tại hoặc không hỗ trợ compilation-time monitoring.
- Tên compiler và cách đo compilation time phụ thuộc implementation.

Không dùng các method này làm logic điều khiển nghiệp vụ. Chúng phục vụ chẩn đoán, telemetry và quản trị.

## 14. Những lỗi thường gặp

| Giả định sai | Thực tế |
| --- | --- |
| `getUptime()` là CPU time. | Đây là thời gian từ khi JVM khởi động, tính bằng milliseconds. |
| `getName()` luôn có định dạng `pid@host`. | Định dạng phụ thuộc implementation; không parse như hợp đồng portable. |
| `getInputArguments()` trả đối số `main()`. | Nó trả VM input arguments, không phải application arguments. |
| Có thể log toàn bộ input arguments. | Có thể lộ password, token, đường dẫn và cấu hình nhạy cảm. |
| `getSystemProperties()` chỉ chứa thuộc tính vô hại. | Map có thể chứa thông tin do ứng dụng đặt hoặc dữ liệu nhạy cảm. |
| `getBootClassPath()` luôn được hỗ trợ. | Kiểm tra `isBootClassPathSupported()`; method có thể ném UnsupportedOperationException. |
| `getCompilationMXBean()` luôn trả bean. | VM không có compilation system có thể trả `null`. |
| `getTotalCompilationTime()` luôn gọi được. | Phải kiểm tra `isCompilationTimeMonitoringSupported()` trước. |
| Total compilation time là CPU utilization. | Đây là counter thời gian biên dịch tích lũy, không phải CPU time tổng. |
| Delta compilation time là thời gian request bị chặn. | Compiler có thể chạy song song; delta không bằng pause hoặc latency request. |
| Counter giảm nghĩa JVM compile nhanh hơn. | Có thể process restart hoặc metric không liên tục; kiểm tra start time. |
| Lấy platform MBean server tự mở JMX remote. | Đây là MBean server trong process; remote connector cần cấu hình riêng. |
| JMX chỉ đọc thông tin vô hại. | Có thể lộ cấu hình và cung cấp thao tác quản trị đặc quyền; bảo vệ endpoint. |

## 15. Bài tập tự kiểm tra

**Câu 1.** `RuntimeMXBean` được lấy qua API nào?

**Đáp án:** `ManagementFactory.getRuntimeMXBean()`.

**Câu 2.** `getStartTime()` và `getUptime()` khác nhau thế nào?

**Đáp án:** `getStartTime()` là timestamp epoch milliseconds khi JVM bắt đầu; `getUptime()` là thời lượng JVM đã chạy tính bằng milliseconds.

**Câu 3.** `getInputArguments()` có trả các đối số truyền vào `main()` không?

**Đáp án:** Không. Nó trả các đối số truyền cho JVM khi khởi chạy.

**Câu 4.** Vì sao không nên log toàn bộ `getSystemProperties()`?

**Đáp án:** Map có thể chứa endpoint, đường dẫn, tên người dùng, token hoặc cấu hình nhạy cảm; chỉ đọc và xuất các key được allowlist.

**Câu 5.** Khi nào `getCompilationMXBean()` có thể trả `null`?

**Đáp án:** Khi VM không có compilation system được expose.

**Câu 6.** Đơn vị của `getTotalCompilationTime()` là gì?

**Đáp án:** Milliseconds, dưới dạng counter tích lũy kể từ lúc JVM khởi động.

**Câu 7.** Vì sao phải ghép delta compilation time với runtime start time?

**Đáp án:** Để phát hiện JVM restart; không trừ hai counter thuộc hai process khác nhau.

**Câu 8.** `getPlatformMBeanServer()` có tự mở cổng JMX từ xa không?

**Đáp án:** Không. Nó trả về platform MBean server trong process; remote connector cần cấu hình riêng và phải được bảo vệ.

## Ghi nhớ

`RuntimeMXBean` cung cấp định danh, thông tin VM/specification, start time, uptime, VM input arguments, classpath và system properties. Chỉ đọc các giá trị cần thiết vì tham số khởi chạy và cấu hình có thể chứa dữ liệu nhạy cảm. `CompilationMXBean` có thể không tồn tại; hãy kiểm tra bean và `isCompilationTimeMonitoringSupported()` trước khi đọc `getTotalCompilationTime()`. Metric này là milliseconds tích lũy dành cho biên dịch, không phải CPU utilization hoặc thời gian request bị chặn. Khi lấy delta, kiểm tra runtime start time để phát hiện restart. Platform MBean server không tự mở remote JMX; bảo vệ mọi connector quản trị bằng authentication, TLS và giới hạn quyền.

### Tài liệu tham khảo

- [Java SE API — RuntimeMXBean](https://docs.oracle.com/javase/8/docs/api/java/lang/management/RuntimeMXBean.html): thông tin runtime, uptime, start time, arguments và system properties.
- [Java SE API — CompilationMXBean](https://docs.oracle.com/javase/8/docs/api/java/lang/management/CompilationMXBean.html): compiler và compilation time monitoring.
- [Java SE API — ManagementFactory](https://docs.oracle.com/javase/8/docs/api/java/lang/management/ManagementFactory.html): truy cập platform MXBean và platform MBean server.
- [Java SE API — java.lang.management](https://docs.oracle.com/javase/8/docs/api/java/lang/management/package-summary.html): kiến trúc management MXBean của JVM.
