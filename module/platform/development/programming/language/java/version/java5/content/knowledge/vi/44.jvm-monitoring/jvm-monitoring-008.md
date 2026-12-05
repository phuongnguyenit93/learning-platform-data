# ClassLoadingMXBean và số lớp được nạp

## 1. ClassLoadingMXBean theo dõi điều gì?

`ClassLoadingMXBean` là platform management bean của JVM, cung cấp các bộ đếm tổng quan về hoạt động nạp và gỡ nạp class. Ứng dụng có thể lấy bean qua `ManagementFactory.getClassLoadingMXBean()` để quan sát số lớp đang được nạp, tổng số lớp đã được nạp kể từ khi JVM khởi động và tổng số lớp đã được gỡ nạp.

Ba bộ đếm chính:

- `getLoadedClassCount()`: số lớp hiện đang được nạp trong JVM tại thời điểm lấy mẫu.
- `getTotalLoadedClassCount()`: tổng số lớp đã được nạp kể từ khi JVM khởi động.
- `getUnloadedClassCount()`: tổng số lớp đã được gỡ nạp kể từ khi JVM khởi động.

Bean còn cung cấp `isVerbose()` và `setVerbose(boolean)` để đọc hoặc thay đổi chế độ ghi thông tin chi tiết về class loading.

`ClassLoadingMXBean` thuộc `java.lang.management`, được giới thiệu từ Java 5 và vẫn là API chuẩn trong Java hiện đại. Nó hữu ích khi theo dõi tốc độ nạp class, hoạt động của class loader, quá trình khởi động ứng dụng và dấu hiệu class loader bị giữ lại sau redeploy.

Bài thuộc chương **Giám sát JVM** của module `JAVA_VERSION_JAVA5`. Module tập trung vào các nền tảng Java 5 còn thiết thực hiện nay, đồng thời phân biệt rõ API gốc với công cụ quan sát được bổ sung ở JDK mới. Ví dụ Java trong bài tương thích cú pháp Java 5.

## 2. Lấy ClassLoadingMXBean từ JVM

Cách lấy bean trực tiếp:

```java
import java.lang.management.ClassLoadingMXBean;
import java.lang.management.ManagementFactory;

public class ClassLoadingSnapshot {

    public static void main(String[] args) {
        ClassLoadingMXBean bean =
                ManagementFactory.getClassLoadingMXBean();

        System.out.println(
                "Currently loaded: " + bean.getLoadedClassCount()
        );

        System.out.println(
                "Total loaded: " + bean.getTotalLoadedClassCount()
        );

        System.out.println(
                "Total unloaded: " + bean.getUnloadedClassCount()
        );

        System.out.println(
                "Verbose: " + bean.isVerbose()
        );
    }
}
```

`ManagementFactory.getClassLoadingMXBean()` trả về bean đại diện cho hoạt động class loading của JVM hiện tại. Không cần tự tạo implementation của interface này.

Bean là góc nhìn toàn JVM, không gắn với riêng một ứng dụng, package hoặc class loader. Trong một process chạy nhiều ứng dụng, các bộ đếm có thể phản ánh hoạt động của tất cả thành phần cùng JVM.

### 2.1. Một JVM có một góc nhìn class loading tổng thể

ClassLoadingMXBean không trả lời trực tiếp các câu hỏi như:

- Class nào vừa được nạp?
- Class loader nào đã định nghĩa class đó?
- Class được nạp từ JAR hoặc module nào?
- Mỗi class chiếm bao nhiêu byte metadata?
- Một class cụ thể đã được gỡ nạp ở thời điểm nào?

Đây là các câu hỏi chi tiết hơn, cần công cụ logging, JFR, JMX bổ sung hoặc công cụ chẩn đoán của runtime. Không suy ra các thông tin này chỉ từ ba bộ đếm tổng hợp.

## 3. Hiểu đúng ba bộ đếm

| Phương thức | Kiểu trả về | Ý nghĩa |
| --- | --- | --- |
| `getLoadedClassCount()` | `int` | Số class hiện đang được nạp |
| `getTotalLoadedClassCount()` | `long` | Tổng số class đã được nạp từ khi JVM khởi động |
| `getUnloadedClassCount()` | `long` | Tổng số class đã được gỡ nạp từ khi JVM khởi động |

### 3.1. Loaded class count

`getLoadedClassCount()` là số lượng hiện tại. Giá trị có thể tăng khi ứng dụng nạp thêm class và giảm khi JVM gỡ nạp các class đủ điều kiện.

Ví dụ, lúc khởi động ứng dụng có thể nạp framework, dependency, proxy và các class nghiệp vụ. Khi hệ thống chạy lâu, số lớp hiện tại có thể tiếp tục tăng nếu ứng dụng tải plugin hoặc sinh class động.

Một giá trị cao tự nó không chứng minh có lỗi. Cần so sánh với baseline, tải thực tế, cấu trúc ứng dụng và xu hướng theo thời gian.

### 3.2. Total loaded class count

`getTotalLoadedClassCount()` là bộ đếm tích lũy kể từ khi JVM khởi động. Nó không giảm khi class được unload.

Nếu một class có cùng tên nhị phân được định nghĩa bởi hai class loader khác nhau, đó là hai định nghĩa class trong hai namespace loader khác nhau. Vì vậy, không hiểu bộ đếm tích lũy là số tên class duy nhất trong source code.

Ví dụ, ứng dụng có thể tạo nhiều class loader cho plugin hoặc module được triển khai lại. Tổng số class đã nạp có thể tăng nhanh dù số class hiện tại không tăng tương ứng.

### 3.3. Total unloaded class count

`getUnloadedClassCount()` là tổng số class đã được gỡ nạp kể từ khi JVM khởi động. Bộ đếm này giúp nhận biết JVM có đang thu hồi các nhóm class đã không còn được sử dụng hay không.

Class unloading thường gắn với vòng đời của class loader. Khi class loader định nghĩa các class không còn được tham chiếu và loader đủ điều kiện được thu hồi, JVM có thể gỡ nạp các class do loader đó định nghĩa.

Không có API chuẩn để yêu cầu gỡ nạp một class riêng lẻ theo tên. Ứng dụng phải quản lý tham chiếu và vòng đời class loader đúng cách.

### 3.4. Quan hệ giữa các bộ đếm

Về mặt khái niệm, số class hiện tại tương ứng với tổng số class đã nạp trừ số class đã unload. Tuy nhiên, các getter được gọi riêng lẻ nên không tạo thành một snapshot nguyên tử; hoạt động class loading/unloading có thể diễn ra giữa các lần đọc.

Khi phân tích, hãy xem đây là các số đo gần cùng thời điểm và ưu tiên xu hướng qua nhiều lần lấy mẫu. Không kết luận lỗi chỉ vì một phép trừ tại một thời điểm có chênh lệch nhỏ.

## 4. Đọc snapshot và ghi metric

Một snapshot nên có đủ ba bộ đếm cùng thời điểm lấy mẫu:

```java
import java.lang.management.ClassLoadingMXBean;
import java.lang.management.ManagementFactory;

public class ClassLoadingReporter {

    public static void main(String[] args) {
        ClassLoadingMXBean bean =
                ManagementFactory.getClassLoadingMXBean();

        report(bean);
    }

    private static void report(ClassLoadingMXBean bean) {
        int current = bean.getLoadedClassCount();
        long total = bean.getTotalLoadedClassCount();
        long unloaded = bean.getUnloadedClassCount();

        System.out.println("loaded.current=" + current);
        System.out.println("loaded.total=" + total);
        System.out.println("loaded.unloaded=" + unloaded);
    }
}
```

Trong hệ thống giám sát, xuất các giá trị thành metric có tên rõ ràng. Không gộp current count và cumulative count thành một metric vì chúng có cách diễn giải và hành vi khác nhau.

Có thể dùng các nhãn:

- `jvm_classes_loaded_current`: số class hiện đang được nạp.
- `jvm_classes_loaded_total`: tổng số class đã nạp kể từ khi JVM khởi động.
- `jvm_classes_unloaded_total`: tổng số class đã unload kể từ khi JVM khởi động.

Tên metric là quy ước của hệ thống quan sát, không phải tên thuộc tính bắt buộc của JMX.

## 5. Theo dõi delta và tốc độ nạp class

Một snapshot đơn lẻ chỉ cho biết trạng thái tại một thời điểm. Để hiểu hoạt động theo thời gian, lấy mẫu định kỳ rồi tính delta.

Giả sử có hai snapshot liên tiếp:

- `deltaLoaded`: chênh lệch của total loaded.
- `deltaUnloaded`: chênh lệch của total unloaded.
- `deltaCurrent`: chênh lệch của current loaded.

Công thức:

\[
\Delta loaded = total_{now} - total_{previous}
\]

\[
\Delta unloaded = unloaded_{now} - unloaded_{previous}
\]

\[
\Delta current = current_{now} - current_{previous}
\]

Tốc độ nạp class trung bình trong khoảng lấy mẫu:

\[
loadRate = \frac{\Delta loaded}{elapsedSeconds}
\]

### 5.1. Ví dụ tính delta

```java
int currentNow = bean.getLoadedClassCount();
long totalNow = bean.getTotalLoadedClassCount();
long unloadedNow = bean.getUnloadedClassCount();

long deltaLoaded = totalNow - previousTotal;
long deltaUnloaded = unloadedNow - previousUnloaded;
long deltaCurrent = currentNow - previousCurrent;

System.out.println("newly loaded=" + deltaLoaded);
System.out.println("newly unloaded=" + deltaUnloaded);
System.out.println("current change=" + deltaCurrent);
```

`previousTotal`, `previousUnloaded` và `previousCurrent` là các giá trị của snapshot trước. Sau khi ghi nhận delta, cập nhật chúng bằng snapshot mới để lần sau tiếp tục so sánh.

Nếu JVM khởi động lại hoặc monitoring agent đổi sang process khác, phải tạo baseline mới. Không tính delta qua hai process khác nhau.

### 5.2. Ví dụ monitor theo chu kỳ bằng Java 5

`ScheduledExecutorService` và `TimeUnit` có từ Java 5, có thể dùng để lấy snapshot định kỳ mà không phải tự viết vòng lặp sleep:

```java
import java.lang.management.ClassLoadingMXBean;
import java.lang.management.ManagementFactory;
import java.util.concurrent.Executors;
import java.util.concurrent.ScheduledExecutorService;
import java.util.concurrent.TimeUnit;

public class ClassLoadingMonitor {

    public static void main(String[] args) {
        final ClassLoadingMXBean bean =
                ManagementFactory.getClassLoadingMXBean();

        ScheduledExecutorService scheduler =
                Executors.newSingleThreadScheduledExecutor();

        Runnable sampler = new Runnable() {
            public void run() {
                int current = bean.getLoadedClassCount();
                long total = bean.getTotalLoadedClassCount();
                long unloaded = bean.getUnloadedClassCount();

                System.out.println(
                        "current=" + current
                        + ", total=" + total
                        + ", unloaded=" + unloaded
                );
            }
        };

        scheduler.scheduleAtFixedRate(
                sampler,
                0,
                30,
                TimeUnit.SECONDS
        );
    }
}
```

Đây là ví dụ tối giản để minh họa lấy mẫu. Trong dịch vụ thực tế, cần quản lý vòng đời scheduler, xử lý exception trong sampler, xuất metric đến hệ thống monitoring và dừng executor khi ứng dụng shutdown.

### 5.3. Tránh lấy mẫu quá dày

Class loading thường không cần lấy mẫu mỗi vài mili giây. Chọn chu kỳ dựa trên mục tiêu:

- Khi khởi động hoặc điều tra sự cố: lấy mẫu ngắn hơn trong khoảng thời gian có kiểm soát.
- Khi giám sát vận hành: lấy mẫu định kỳ theo phút hoặc chu kỳ phù hợp với dashboard.
- Khi theo dõi xu hướng dài hạn: lưu metric với timestamp và JVM identity.

Lấy mẫu quá dày tạo thêm log và dữ liệu quan sát mà không nhất thiết cải thiện chẩn đoán. Ba getter nhẹ hơn việc bật verbose class loading hoặc ghi lại từng sự kiện class.

## 6. Diễn giải các xu hướng thường gặp

| Quan sát | Có thể giải thích | Việc cần kiểm tra |
| --- | --- | --- |
| Current tăng lúc startup rồi ổn định | JVM nạp framework, dependency và class nghiệp vụ khi khởi động | So với baseline sau startup |
| Total tăng nhưng current gần như ổn định | Có class được nạp và unload trong quá trình chạy | Xem plugin, proxy, script engine hoặc class generation |
| Current tăng liên tục qua nhiều chu kỳ | Ứng dụng có thể đang tạo class loader hoặc class động liên tục | Kiểm tra redeploy, plugin lifecycle và classloader retention |
| Unloaded tăng sau redeploy/GC | Một số class loader cũ đã đủ điều kiện được thu hồi | Xác nhận xu hướng current và bộ nhớ metadata |
| Total tăng mạnh trong một đợt tải | Có thể có lazy initialization hoặc sinh class theo workload | So sánh với request rate và loại workload |
| Current giảm nhưng bộ nhớ chưa giảm tương ứng | Class count không phản ánh trực tiếp kích thước metadata hoặc heap | Kiểm tra MemoryPoolMXBean và dữ liệu GC |

Đây là các giả thuyết điều tra, không phải kết luận tự động. Ví dụ current count tăng có thể là ứng dụng khởi tạo cache hợp lệ; chỉ xem là bất thường khi xu hướng không phù hợp với vòng đời dự kiến.

## 7. Class loader và khả năng unload class

Java cho phép nhiều class loader định nghĩa các class độc lập. Hai class có cùng tên đầy đủ nhưng được định nghĩa bởi hai class loader khác nhau có thể được JVM xem là hai kiểu khác nhau.

Cơ chế này hỗ trợ:

- Plugin và extension.
- Container chạy nhiều ứng dụng.
- Reload thành phần trong môi trường phát triển hoặc vận hành.
- Framework tạo proxy hoặc class triển khai động.
- Cách ly namespace giữa các module tải độc lập.

Một class thường chỉ có thể được unload khi class loader đã định nghĩa nó đủ điều kiện được thu hồi. Việc không còn dùng một object thuộc class đó chưa đủ nếu class loader vẫn còn được tham chiếu.

### 7.1. Các tham chiếu có thể giữ class loader

Những nguồn tham chiếu thường cần điều tra:

- Static field của class được nạp bởi class loader sống lâu.
- Thread còn chạy và giữ context class loader cũ.
- ThreadLocal giữ object thuộc class loader cũ.
- Executor hoặc callback còn giữ task và class cũ.
- Cache toàn cục giữ Class, Method, Constructor hoặc proxy.
- Listener, registry hoặc MBean chưa được deregister.
- Framework/plugin registry chưa gỡ đăng ký thành phần khi shutdown.

Không phải mọi trường hợp đều là memory leak. Cần tìm đường tham chiếu giữ loader và xác định thành phần nào phải chịu trách nhiệm giải phóng.

### 7.2. Redeploy không đồng nghĩa class sẽ unload ngay

Sau khi redeploy, class loader cũ chỉ trở thành ứng viên thu hồi khi không còn đường tham chiếu mạnh từ các thành phần còn sống. Thời điểm class unloading phụ thuộc GC và implementation; không có thời hạn cố định.

Đừng gọi `System.gc()` như cơ chế vận hành để ép class unloading. Yêu cầu GC chỉ là gợi ý và không sửa được tham chiếu đang giữ class loader.

## 8. Phát hiện dấu hiệu class loader leak

Một quy trình điều tra thực tế:

1. Ghi snapshot class count trước redeploy.
2. Thực hiện redeploy theo quy trình bình thường.
3. Ghi snapshot sau redeploy và sau các chu kỳ GC tự nhiên.
4. Lặp lại nhiều lần với cùng workload.
5. So sánh current loaded, total loaded và unloaded.
6. Nếu current count tăng dần qua từng lần redeploy và unload không theo kịp, thu thập classloader statistics hoặc heap dump theo quy trình vận hành.
7. Tìm class loader cũ còn reachable và đường tham chiếu giữ nó.
8. Kiểm tra thread, ThreadLocal, static cache, listener, executor và registry.
9. Sửa vòng đời thành phần giữ tham chiếu rồi lặp lại phép đo.

Dấu hiệu đáng quan tâm là xu hướng có thể tái hiện qua nhiều chu kỳ, không phải một điểm đo riêng lẻ.

### 8.1. Class count không thay thế heap dump

ClassLoadingMXBean không cho biết object nào đang giữ class loader. Khi cần tìm đường tham chiếu, dùng heap dump và công cụ phân tích heap để xem GC roots, class loader instance và object graph.

Khi thu thập heap dump trong production, cần cân nhắc dung lượng file, thời gian pause, quyền truy cập và dữ liệu nhạy cảm trong heap.

### 8.2. Phân biệt class loader leak với class generation hợp lệ

Một số framework tạo proxy, adapter hoặc class cho biểu thức runtime. Số total loaded có thể tăng theo số schema, query hoặc kiểu dữ liệu mới được xử lý.

Kiểm tra cache và chính sách giới hạn số biến thể. Nếu ứng dụng có chủ đích tạo class theo input không giới hạn, có thể phát sinh tăng trưởng metadata ngay cả khi không có class loader leak.

## 9. Bật verbose class loading

`isVerbose()` cho biết chế độ verbose class loading hiện tại. `setVerbose(true)` bật chế độ này; `setVerbose(false)` tắt.

```java
ClassLoadingMXBean bean =
        ManagementFactory.getClassLoadingMXBean();

boolean previous = bean.isVerbose();

try {
    bean.setVerbose(true);

    // Thực hiện thao tác chẩn đoán trong thời gian ngắn.
} finally {
    bean.setVerbose(previous);
}
```

Verbose class loading tạo thêm thông tin về các lớp được nạp. Định dạng và đích ghi phụ thuộc runtime; không dùng nội dung log làm API dữ liệu ổn định để parse trong ứng dụng.

### 9.1. Dùng verbose có thời hạn

Chỉ bật khi cần điều tra có mục tiêu:

- Xác định nhóm class được nạp trong một giai đoạn.
- Kiểm tra thứ tự nạp khi khởi động.
- Quan sát class loader hoặc nguồn class trong một lần tái hiện.
- Đối chiếu sự kiện class loading với một thao tác nghiệp vụ.

Sau khi thu thập đủ dữ liệu, tắt verbose và lưu log theo chính sách retention. Tránh bật liên tục trên hệ thống có tải lớn vì log có thể rất nhiều.

### 9.2. Verbose không cung cấp đầy đủ classloader graph

Log class loading có thể cho biết class được nạp và một số thông tin nguồn tùy runtime, nhưng không thay thế heap analysis. Nó không tự chỉ ra vì sao class loader cũ còn reachable.

## 10. Quan sát qua JMX

`ClassLoadingMXBean` là platform MXBean và được đăng ký trong platform MBean server. Ứng dụng có thể đọc trực tiếp qua `ManagementFactory` hoặc hệ thống quản trị có quyền truy cập JMX.

Lấy platform MBean server trong process:

```java
import java.lang.management.ManagementFactory;
import javax.management.MBeanServer;

MBeanServer server =
        ManagementFactory.getPlatformMBeanServer();
```

MBean server cho phép công cụ quản trị đọc các thuộc tính được expose bởi platform MXBeans. Tên ObjectName chuẩn của ClassLoading MXBean là:

```text
java.lang:type=ClassLoading
```

Các thuộc tính JMX tương ứng có tên `LoadedClassCount`, `TotalLoadedClassCount`, `UnloadedClassCount` và `Verbose`. Một hệ thống monitoring có thể đọc các thuộc tính này qua JMX client hoặc exporter đã được quản lý thay vì tự mở cổng không bảo vệ.

### 10.1. Bảo vệ JMX remote

JMX remote có thể phơi bày thông tin vận hành và trong một số cấu hình cho phép thay đổi thuộc tính quản trị. Khi bật remote management:

- Bật xác thực và TLS theo cấu hình nền tảng.
- Giới hạn mạng truy cập bằng firewall hoặc network policy.
- Dùng tài khoản có quyền tối thiểu.
- Không public cổng JMX trực tiếp ra Internet.
- Quản lý credential và certificate như secret vận hành.
- Ghi audit cho thao tác quản trị nhạy cảm.

Không bật remote JMX chỉ để lấy ba bộ đếm nếu có thể thu thập metric nội bộ hoặc dùng agent monitoring đã được phê duyệt.

## 11. Giới hạn của ClassLoadingMXBean

ClassLoadingMXBean là nguồn metric tổng hợp, không phải profiler class loading.

Nó không cung cấp:

- Danh sách tên class đã nạp.
- Số class theo từng class loader.
- Thời điểm hoặc stack trace của từng lần nạp class.
- Dung lượng metadata của từng class.
- Tổng dung lượng metaspace.
- Đường tham chiếu khiến class loader không thể unload.
- Thời gian CPU dành cho class loading hoặc verification.

Không dùng số lượng class thay thế cho metric bộ nhớ. Một class nhỏ và một class có cấu trúc metadata lớn đều được tính là một class trong bộ đếm.

### 11.1. Kết hợp với các MXBean khác

Để điều tra sâu hơn, kết hợp:

| Câu hỏi | Nguồn quan sát phù hợp |
| --- | --- |
| Heap đang dùng bao nhiêu? | `MemoryMXBean` |
| Memory pool nào tăng? | `MemoryPoolMXBean` |
| GC diễn ra thế nào? | `GarbageCollectorMXBean` |
| Thread nào còn sống? | `ThreadMXBean` |
| Class loader nào còn tồn tại? | Heap dump, classloader statistics hoặc công cụ runtime |
| Class nào được nạp ở thời điểm nào? | Class loading log hoặc JFR |
| Metaspace đang tăng hay không? | Memory pool metrics và công cụ runtime |

Tên memory pool cụ thể có thể khác giữa JVM implementation. Hãy khám phá các pool mà runtime đang cung cấp thay vì hard-code tên pool cho mọi nhà cung cấp.

### 11.2. Class count và metaspace là hai loại số đo khác nhau

Class count đo số lượng class. Metaspace là vùng bộ nhớ native dùng cho metadata class trên HotSpot từ Java 8 trở lên. Số class tăng thường có thể đi kèm metadata tăng, nhưng mức tăng byte phụ thuộc kích thước class, class loader, constant pool và metadata liên quan.

Dùng `MemoryPoolMXBean` hoặc công cụ runtime để đo bộ nhớ. Không suy ra dung lượng metaspace bằng cách nhân class count với một hệ số cố định.

## 12. Công cụ quan sát trên JDK hiện đại

ClassLoadingMXBean là API ổn định để theo dõi số lượng tổng quan. Khi cần chi tiết, có thể kết hợp công cụ theo phiên bản JDK đang chạy.

### 12.1. Unified logging từ JDK 9

JDK 9 giới thiệu unified logging. Có thể bật nhóm log class loading và unloading bằng tùy chọn JVM:

```text
-Xlog:class+load=info,class+unload=info
```

Tùy chọn này là cấu hình lúc khởi động JVM; không phải phương thức của ClassLoadingMXBean. Cú pháp và mức log cần được kiểm tra trên đúng JDK mục tiêu.

Trên JDK cũ hơn, tùy chọn verbose class loading có thể được dùng theo tài liệu runtime. Không đưa cú pháp unified logging vào script khởi chạy yêu cầu chạy trên Java 5.

### 12.2. Java Flight Recorder

Java Flight Recorder trên JDK hiện đại có thể thu thập sự kiện class loading/unloading cùng các sự kiện runtime khác. Dữ liệu sự kiện giúp điều tra thời điểm, nguồn và hoạt động liên quan khi cần mức chi tiết cao hơn các bộ đếm tổng hợp.

JFR không phải một phần của API Java 5. Tính năng, cách bật và quyền sử dụng phụ thuộc bản JDK và phân phối runtime. Dùng JDK Mission Control hoặc công cụ tương thích để phân tích bản ghi theo chính sách vận hành.

### 12.3. Chọn công cụ theo câu hỏi

- Cần dashboard tổng quan: ClassLoadingMXBean.
- Cần xu hướng theo thời gian: metric delta từ các bộ đếm.
- Cần biết class nào được nạp: class loading log hoặc JFR.
- Cần biết loader nào còn sống: classloader statistics hoặc heap dump.
- Cần biết memory metadata tăng: MemoryPoolMXBean và công cụ runtime.

Chọn công cụ ít gây tác động nhất đủ trả lời câu hỏi. Chỉ thu thập log hoặc dump chi tiết khi có mục tiêu điều tra và kế hoạch lưu trữ phù hợp.

## 13. Đặt ngưỡng cảnh báo

Không có một ngưỡng số class chung phù hợp cho mọi ứng dụng. Số lớp phụ thuộc framework, thư viện, plugin, proxy generation và cách triển khai.

Có thể xây dựng cảnh báo dựa trên baseline và xu hướng:

- Current loaded vượt dải bình thường sau startup.
- Current loaded tiếp tục tăng qua nhiều cửa sổ thời gian khi workload ổn định.
- Total loaded tăng nhanh bất thường so với request rate hoặc số lần deploy.
- Unloaded không tăng sau các chu kỳ redeploy mà hệ thống dự kiến phải thu hồi loader cũ.
- Class loading rate tăng đột biến cùng latency hoặc metadata memory tăng.

Cảnh báo nên có thời gian duy trì để tránh báo động do một đợt lazy initialization bình thường. Kết hợp với memory pool và GC trước khi kết luận có leak.

## 14. Lỗi thường gặp khi đọc metric class loading

| Sai lầm | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Dùng total loaded như số class hiện tại | Không thấy class đã unload | Dùng getLoadedClassCount cho số hiện tại |
| Dùng current count để đo số lần nạp | Bỏ qua class loading/unloading trong khoảng thời gian | Lấy delta của total loaded |
| Coi total loaded là số tên class duy nhất | Đếm sai khi nhiều class loader định nghĩa cùng tên | Hiểu đây là bộ đếm tích lũy của JVM |
| Coi unloaded count là số class đang unload | Nhầm bộ đếm tích lũy với tốc độ | Tính delta giữa hai snapshot |
| Kết luận leak từ một snapshot | False positive | Quan sát nhiều chu kỳ và kiểm tra loader retention |
| Cho rằng unload xảy ra ngay sau redeploy | Đánh giá sai vòng đời class loader | Chờ điều kiện GC và điều tra tham chiếu |
| Gọi System.gc để ép unload | Không bảo đảm kết quả, có thể gây tác động vận hành | Sửa tham chiếu giữ loader và quan sát GC tự nhiên |
| Coi class count là memory usage | Ước lượng sai metadata | Đọc MemoryPoolMXBean và công cụ runtime |
| Bật verbose liên tục | Log lớn và thêm overhead | Bật theo cửa sổ điều tra |
| Parse log verbose như API ổn định | Phụ thuộc implementation/version | Dùng MXBean cho metric và JFR/log chỉ để điều tra |
| Expose JMX remote không bảo vệ | Lộ thông tin và quyền quản trị | Xác thực, TLS, firewall và least privilege |
| Dùng unified logging trên Java 5 | JVM cũ không hiểu tùy chọn | Chỉ dùng unified logging từ JDK 9 trở lên |

## 15. Ví dụ hoàn chỉnh: snapshot và delta theo chu kỳ

Ví dụ dưới đây dùng Java 5 API để lấy snapshot đầu tiên, sau đó tính delta giữa các lần lấy mẫu. Để đơn giản, vòng lặp chạy trong main; ứng dụng thực tế nên tích hợp với lifecycle của service.

```java
import java.lang.management.ClassLoadingMXBean;
import java.lang.management.ManagementFactory;

public class ClassLoadingDeltaMonitor {

    public static void main(String[] args)
            throws InterruptedException {

        ClassLoadingMXBean bean =
                ManagementFactory.getClassLoadingMXBean();

        int previousCurrent = bean.getLoadedClassCount();
        long previousTotal = bean.getTotalLoadedClassCount();
        long previousUnloaded = bean.getUnloadedClassCount();

        while (true) {
            Thread.sleep(30000L);

            int current = bean.getLoadedClassCount();
            long total = bean.getTotalLoadedClassCount();
            long unloaded = bean.getUnloadedClassCount();

            long deltaLoaded = total - previousTotal;
            long deltaUnloaded = unloaded - previousUnloaded;
            long deltaCurrent = current - previousCurrent;

            System.out.println(
                    "current=" + current
                    + ", total=" + total
                    + ", unloaded=" + unloaded
                    + ", deltaLoaded=" + deltaLoaded
                    + ", deltaUnloaded=" + deltaUnloaded
                    + ", deltaCurrent=" + deltaCurrent
            );

            previousCurrent = current;
            previousTotal = total;
            previousUnloaded = unloaded;
        }
    }
}
```

Đoạn code là ví dụ quan sát, không phải một monitoring service hoàn chỉnh. Trước khi dùng trong production, bổ sung cơ chế dừng thread, xử lý interrupt theo lifecycle, timestamp, JVM identity và xuất metric tới hệ thống monitoring.

### 15.1. Thêm load rate

Nếu cần tốc độ trung bình, lưu timestamp bằng `System.nanoTime()` ở mỗi snapshot:

```java
long previousTime = System.nanoTime();

// Sau lần lấy mẫu kế tiếp:
long now = System.nanoTime();
double elapsedSeconds =
        (now - previousTime) / 1000000000.0;

double loadRate = deltaLoaded / elapsedSeconds;

System.out.println("classes.loaded.per.second=" + loadRate);

previousTime = now;
```

`System.nanoTime()` phù hợp để đo khoảng thời gian trôi qua trong cùng process. Không dùng nó làm timestamp lịch hoặc so sánh giữa hai lần khởi động JVM.

## 16. Checklist vận hành

- Metric có phân biệt current, total loaded và total unloaded không?
- Có timestamp và JVM/process identity cho mỗi snapshot không?
- Baseline có được reset khi JVM restart không?
- Dashboard có dùng delta để tính load/unload rate không?
- Có so sánh với baseline startup và workload thực tế không?
- Xu hướng tăng có được quan sát qua nhiều cửa sổ không?
- Redeploy có được theo dõi qua nhiều chu kỳ để phát hiện loader retention không?
- Khi nghi leak, có thu thập classloader statistics hoặc heap dump phù hợp không?
- Có phân biệt class count với heap/metaspace usage không?
- Verbose class loading có được bật có thời hạn không?
- JMX remote có xác thực, TLS và giới hạn mạng không?
- Unified logging chỉ được cấu hình trên JDK 9+?
- JFR và công cụ phân tích có phù hợp runtime triển khai không?
- Không dùng bộ đếm này để kết luận một class cụ thể hoặc loader cụ thể đang leak?

## 17. Bài tập tự kiểm tra

1. ClassLoadingMXBean thuộc package nào?
2. Cách lấy bean từ JVM hiện tại là gì?
3. getLoadedClassCount() đo số lượng nào?
4. getTotalLoadedClassCount() khác getLoadedClassCount() ra sao?
5. getUnloadedClassCount() là bộ đếm hiện tại hay tích lũy?
6. Vì sao total loaded có thể tăng trong khi current loaded ổn định?
7. Hai class cùng tên do hai class loader định nghĩa có được xem là cùng một class runtime không?
8. Class loader có vai trò gì trong class unloading?
9. Vì sao redeploy không bảo đảm class loader cũ được unload ngay?
10. Những loại tham chiếu nào có thể giữ class loader cũ?
11. Có thể dùng ClassLoadingMXBean để biết class cụ thể vừa nạp không?
12. Vì sao class count không phải metric metaspace?
13. Khi nào nên bật verbose class loading?
14. Vì sao không nên bật verbose liên tục trên production?
15. Cách tính delta total loaded giữa hai snapshot là gì?
16. Vì sao phải reset baseline khi JVM restart?
17. Unified logging class load/unload có từ JDK nào?
18. Khi nào cần heap dump thay vì chỉ xem MXBean?
19. Vì sao không nên gọi System.gc() để ép class unloading?
20. Những metric nào nên kết hợp khi điều tra classloader leak?

**Gợi ý đáp án:**

1. java.lang.management.
2. ManagementFactory.getClassLoadingMXBean().
3. Số class hiện đang được nạp.
4. Total loaded là bộ đếm tích lũy từ khi JVM khởi động.
5. Bộ đếm tích lũy số class đã unload.
6. Vì class được nạp mới và class cũ có thể được unload trong cùng khoảng thời gian.
7. Không; định nghĩa class còn gắn với class loader.
8. Class loader cần đủ điều kiện được thu hồi thì các class do nó định nghĩa mới có thể unload.
9. Vì thread, static field, ThreadLocal hoặc registry có thể còn giữ loader.
10. Thread context class loader, ThreadLocal, static cache, executor, listener và registry.
11. Không; bean chỉ cung cấp bộ đếm tổng hợp.
12. Vì một class có kích thước metadata khác class khác và bean không đo byte.
13. Khi cần chẩn đoán class loading trong một khoảng thời gian có mục tiêu.
14. Vì log có thể lớn và tăng overhead.
15. total hiện tại trừ total ở snapshot trước.
16. Bộ đếm bắt đầu lại theo vòng đời JVM mới.
17. JDK 9.
18. Khi cần tìm object graph và GC root giữ class loader.
19. Vì GC request không bảo đảm unload và không sửa tham chiếu còn sống.
20. Current/total/unloaded class counts, memory pool, GC, classloader statistics và heap dump.

## 18. Tài liệu tham khảo

- [Java SE API — ClassLoadingMXBean](https://docs.oracle.com/en/java/javase/25/docs/api/java.management/java/lang/management/ClassLoadingMXBean.html): các bộ đếm loaded/unloaded và verbose mode.
- [Java SE API — ManagementFactory](https://docs.oracle.com/en/java/javase/25/docs/api/java.management/java/lang/management/ManagementFactory.html): lấy platform MXBeans và platform MBean server.
- [Java SE API — MemoryPoolMXBean](https://docs.oracle.com/en/java/javase/25/docs/api/java.management/java/lang/management/MemoryPoolMXBean.html): theo dõi memory pool riêng biệt với class count.
- [Java SE API — ClassLoader](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/ClassLoader.html): vòng đời và cơ chế định nghĩa class theo class loader.
- [Java Platform Management and Monitoring](https://docs.oracle.com/en/java/javase/25/management/): kiến trúc MXBean và giám sát JVM.
- [Java Flight Recorder documentation](https://docs.oracle.com/en/java/javase/25/jfapi/): thu thập và phân tích sự kiện runtime trên JDK hiện đại.

**Ghi nhớ:** ClassLoadingMXBean cung cấp ba góc nhìn khác nhau: số class hiện tại, tổng số class đã nạp và tổng số class đã unload. Dùng snapshot và delta để theo dõi xu hướng; kết hợp vòng đời class loader, GC, memory pool và công cụ chẩn đoán khi điều tra leak. Bộ đếm tổng hợp không xác định class hoặc loader gây ra vấn đề, và không thay thế metric bộ nhớ.
