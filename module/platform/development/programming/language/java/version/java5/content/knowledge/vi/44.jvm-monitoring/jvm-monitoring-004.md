# MemoryPoolMXBean và các vùng bộ nhớ

`MemoryPoolMXBean` là API quản lý JVM cho phép quan sát từng memory pool: vùng heap hoặc non-heap do JVM quản lý. Nó cung cấp mức sử dụng hiện tại, mức đỉnh, mức sử dụng sau lần garbage collection gần nhất và các ngưỡng cảnh báo nếu pool hỗ trợ. Khi đọc số liệu, cần phân biệt memory pool với bố cục heap nội bộ của từng garbage collector, đồng thời nhớ rằng direct buffer và nhiều vùng native memory không nhất thiết xuất hiện như một pool của `MemoryPoolMXBean`.

Trong Java hiện đại, `MemoryPoolMXBean` vẫn là API chuẩn thuộc `java.lang.management`, được đưa vào từ Java 5. Nó hữu ích cho JMX monitoring, dashboard, cảnh báo áp lực bộ nhớ và điều tra xu hướng tăng bộ nhớ. Tên pool, số lượng pool và cách chia vùng phụ thuộc JVM, garbage collector và cấu hình chạy; ứng dụng nên khám phá pool lúc chạy thay vì giả định một danh sách cố định.

Bài thuộc chương **Giám sát JVM** của module `JAVA_VERSION_JAVA5`. Module hệ thống hóa các nền tảng Java 5 còn thiết thực hiện nay như collections, concurrency, JMX và các API quản lý JVM. Nội dung tập trung vào cách hiểu đúng heap/non-heap pools, diễn giải `MemoryUsage`, thiết lập threshold, quan sát vùng ngoài heap và tránh kết luận sai khi chẩn đoán memory pressure.

## 1. Bức tranh bộ nhớ của JVM

JVM dùng nhiều loại bộ nhớ để thực thi chương trình. Ở mức giám sát, có thể bắt đầu bằng hai nhóm lớn:

| Nhóm | Vai trò | Ví dụ |
| --- | --- | --- |
| Heap | Lưu trữ object và array được cấp phát bởi ứng dụng | Eden, Survivor, Old Generation hoặc một pool heap tổng hợp |
| Non-heap | Lưu metadata lớp, mã máy đã biên dịch và dữ liệu nội bộ JVM | Metaspace, Compressed Class Space, Code Cache |

Heap và non-heap là cách phân loại ở API quản lý bộ nhớ. Không nên hiểu rằng toàn bộ bộ nhớ của tiến trình đều được biểu diễn bởi hai nhóm này. Thread stack, native allocation, direct buffer, thư viện native và một số vùng runtime có thể nằm ngoài các số liệu heap/non-heap mà `MemoryMXBean` cung cấp.

## 2. Memory pool là gì?

Memory pool là một vùng bộ nhớ được JVM quản lý và công bố qua management API. Một pool có thể do một hoặc nhiều memory manager quản lý. Garbage collector thường là một memory manager và có thể quản lý nhiều pool.

Ví dụ, một JVM dùng garbage collector generational có thể công bố các pool tương ứng với vùng cấp phát object mới, vùng sống sót qua một số chu kỳ GC và vùng object sống lâu. Một JVM khác có thể công bố một pool heap lớn hoặc các pool với tên khác.

Memory pool là đơn vị quan sát của management API. Nó không phải object Java, không phải một phân vùng cố định mà ứng dụng có thể tự cấp phát trực tiếp, và cũng không nhất thiết trùng một-một với khái niệm vùng nội bộ của collector.

## 3. MemoryPoolMXBean và các API liên quan

`ManagementFactory.getMemoryPoolMXBeans()` trả về danh sách `MemoryPoolMXBean` đang được JVM cung cấp:

```java
List<MemoryPoolMXBean> pools =
    ManagementFactory.getMemoryPoolMXBeans();

for (MemoryPoolMXBean pool : pools) {
    System.out.println(pool.getName());
    System.out.println(pool.getType());
}
```

Các API quản lý liên quan:

| API | Vai trò |
| --- | --- |
| `MemoryPoolMXBean` | Số liệu và threshold của từng memory pool |
| `MemoryMXBean` | Tổng quan heap/non-heap và notification về memory threshold |
| `MemoryManagerMXBean` | Quan hệ giữa memory manager và các pool được quản lý |
| `GarbageCollectorMXBean` | Thông tin collection count/time và các pool do collector quản lý |
| `BufferPoolMXBean` | Số liệu về buffer pool như direct và mapped buffer |

Các interface này đều là management API chuẩn. Dùng chúng thay vì phụ thuộc vào tên class nội bộ của một JVM cụ thể.

`MemoryPoolMXBean`, `MemoryUsage`, `MemoryMXBean` và các MXBean quản lý GC thuộc nền tảng JMX/management được đưa vào từ Java 5. `BufferPoolMXBean` là API chuẩn được bổ sung từ Java 7. Metaspace là vùng quản lý class metadata của HotSpot từ Java 8; các công cụ NMT được mô tả riêng vì chúng đặc thù HotSpot.

## 4. Heap pool và non-heap pool

`MemoryPoolMXBean.getType()` trả về `MemoryType.HEAP` hoặc `MemoryType.NON_HEAP`.

- **HEAP**: pool thuộc heap, nơi object và array được cấp phát.
- **NON_HEAP**: pool thuộc nhóm non-heap, thường gồm metadata lớp và code cache.

Ví dụ tên pool có thể gặp trên một số bản HotSpot:

| Tên thường gặp | Nhóm thường gặp | Ý nghĩa |
| --- | --- | --- |
| `G1 Eden Space` | HEAP | Vùng dành cho object mới trong G1 |
| `G1 Survivor Space` | HEAP | Vùng object sống sót sau collection |
| `G1 Old Gen` | HEAP | Pool cho object thuộc vùng old |
| `Metaspace` | NON_HEAP | Metadata lớp |
| `Compressed Class Space` | NON_HEAP | Metadata class pointer khi bật compressed class pointers |
| `CodeHeap 'profiled nmethods'` | NON_HEAP | Một phần code cache |

Đây chỉ là ví dụ theo implementation. Tên, số lượng và cách chia pool có thể khác giữa HotSpot, OpenJ9, các collector và phiên bản JDK. Không hardcode `G1 Eden Space` hoặc `Metaspace` như một hợp đồng bắt buộc của Java.

## 5. Memory pool không đồng nghĩa với heap region

Một garbage collector có thể chia heap thành các vùng nội bộ (region), sau đó phân loại hoặc tái sử dụng chúng theo trạng thái. `MemoryPoolMXBean` công bố các pool theo cách JVM lựa chọn để quan sát. Ví dụ với G1, các pool Eden, Survivor và Old phản ánh nhóm vùng theo vai trò, nhưng region vật lý có thể thay đổi vai trò qua các chu kỳ.

Các collector khác có cách tổ chức khác. ZGC và Shenandoah có cơ chế quản lý heap khác với collector generational truyền thống; không nên suy luận cấu trúc nội bộ chỉ từ số lượng pool được công bố.

Khi dashboard hiển thị một pool tên Eden, hãy xem nó là một góc nhìn quản lý của JVM, không phải cam kết rằng vùng vật lý có địa chỉ và dung lượng cố định trong suốt vòng đời tiến trình.

## 6. MemoryUsage gồm những trường nào?

Các method `getUsage()`, `getPeakUsage()` và `getCollectionUsage()` trả về `MemoryUsage` hoặc `null` nếu số liệu không xác định. `MemoryUsage` có bốn trường:

| Trường | Ý nghĩa |
| --- | --- |
| `init` | Mức bộ nhớ ban đầu được JVM yêu cầu khi khởi tạo pool; có thể là `-1` nếu không xác định |
| `used` | Lượng bộ nhớ đang được sử dụng theo ước lượng tại thời điểm lấy mẫu |
| `committed` | Lượng bộ nhớ JVM cam kết có thể sử dụng cho pool |
| `max` | Giới hạn tối đa của pool nếu xác định được; có thể là `-1` nếu không xác định |

Các giá trị được tính bằng byte. `used`, `committed` và `max` không phải lúc nào cũng là những con số cố định; chúng có thể thay đổi khi JVM cấp phát, thu hồi hoặc mở rộng vùng bộ nhớ.

## 7. Phân biệt used, committed và max

Ba số liệu thường bị đọc nhầm:

- `used`: mức đang dùng theo snapshot hiện tại. Với heap, giá trị này có thể cao trước GC rồi giảm sau GC.
- `committed`: lượng bộ nhớ JVM đã cam kết cho pool và có thể sử dụng. Nó không đồng nghĩa lượng RAM vật lý đang resident trong process.
- `max`: giới hạn tối đa mà JVM có thể sử dụng cho pool nếu giới hạn được xác định. Giá trị `-1` nghĩa là không xác định, không phải bằng zero.

Ví dụ, `used = 600 MiB`, `committed = 1 GiB`, `max = 2 GiB` cho biết pool đang dùng khoảng 600 MiB trong 1 GiB đã commit và giới hạn được báo cáo là 2 GiB. Nó không chứng minh rằng process đang chiếm đúng 1 GiB RAM vật lý.

Không tính tỷ lệ `used / max` nếu `max < 0` hoặc `max == 0`. Với pool không có max xác định, theo dõi `used`, `committed`, xu hướng tăng và các tín hiệu khác.

## 8. Đọc usage hiện tại, peak và collection usage

Ba góc nhìn chính:

| Method | Ý nghĩa | Cách dùng |
| --- | --- | --- |
| `getUsage()` | Ước lượng mức dùng hiện tại | Dashboard và cảnh báo tức thời |
| `getPeakUsage()` | Mức cao nhất từ khi JVM chạy hoặc từ lần reset peak gần nhất | Quan sát đỉnh tải |
| `getCollectionUsage()` | Mức dùng của pool sau lần collection gần nhất nếu JVM hỗ trợ | Theo dõi phần bộ nhớ còn lại sau GC |

`getCollectionUsage()` có thể trả `null` nếu pool không cung cấp số liệu sau collection. Nó không có nghĩa là pool đang dùng zero byte. Với pool không được garbage collector quản lý hoặc collector không cung cấp số liệu tương ứng, không có collection usage để báo cáo.

## 9. Ví dụ liệt kê các memory pool

Ví dụ sau chỉ dùng management API chuẩn và cú pháp Java cơ bản:

```java
import java.lang.management.ManagementFactory;
import java.lang.management.MemoryPoolMXBean;
import java.lang.management.MemoryUsage;
import java.util.Arrays;
import java.util.List;

public final class MemoryPoolReport {
    public static void main(String[] args) {
        List<MemoryPoolMXBean> pools =
            ManagementFactory.getMemoryPoolMXBeans();

        for (MemoryPoolMXBean pool : pools) {
            System.out.println("Pool: " + pool.getName());
            System.out.println("Type: " + pool.getType());
            System.out.println("Valid: " + pool.isValid());
            System.out.println("Managers: "
                + Arrays.toString(pool.getMemoryManagerNames()));

            printUsage("Current", pool.getUsage());
            printUsage("Peak", pool.getPeakUsage());
            printUsage("After collection", pool.getCollectionUsage());
            System.out.println();
        }
    }

    private static void printUsage(String label, MemoryUsage usage) {
        if (usage == null) {
            System.out.println(label + ": unavailable");
            return;
        }

        System.out.println(label
            + ": init=" + usage.getInit()
            + ", used=" + usage.getUsed()
            + ", committed=" + usage.getCommitted()
            + ", max=" + usage.getMax());
    }
}
```

Code không giả định pool nào phải tồn tại. Nó cũng xử lý trường hợp `MemoryUsage` là `null` và in số liệu byte để tránh mất độ chính xác khi chuyển đổi.

Để có góc nhìn tổng quan, `MemoryMXBean` cung cấp heap usage và non-heap usage:

```java
MemoryMXBean memory = ManagementFactory.getMemoryMXBean();
printUsage("Heap total", memory.getHeapMemoryUsage());
printUsage("Non-heap total", memory.getNonHeapMemoryUsage());
```

Hai số liệu này phù hợp cho dashboard tổng quan; `MemoryPoolMXBean` cung cấp phần phân rã theo pool. Lấy mẫu từng pool và tổng heap/non-heap không phải một snapshot nguyên tử, vì vậy không nên yêu cầu tổng các pool phải khớp tuyệt đối với số liệu aggregate ở mọi thời điểm.

## 10. Peak usage và resetPeakUsage()

`getPeakUsage()` trả về mức sử dụng cao nhất kể từ khi pool được tạo hoặc kể từ lần gọi `resetPeakUsage()` gần nhất:

```java
for (MemoryPoolMXBean pool :
        ManagementFactory.getMemoryPoolMXBeans()) {
    MemoryUsage peak = pool.getPeakUsage();
    if (peak != null) {
        System.out.println(pool.getName()
            + " peak used=" + peak.getUsed());
    }
}
```

`resetPeakUsage()` hữu ích khi muốn đo đỉnh trong một cửa sổ quan sát mới. Tuy nhiên, reset là thao tác dùng chung trên pool của JVM; nếu nhiều hệ thống monitoring cùng dùng, một bên có thể reset mốc mà bên kia đang theo dõi. Chỉ reset khi quyền sở hữu và ý nghĩa của cửa sổ đo đã rõ.

## 11. Liên hệ pool với memory manager

`MemoryPoolMXBean.getMemoryManagerNames()` cho biết các memory manager quản lý pool đó. Chiều ngược lại, `MemoryManagerMXBean.getMemoryPoolNames()` liệt kê các pool do manager quản lý.

```java
for (MemoryManagerMXBean manager :
        ManagementFactory.getMemoryManagerMXBeans()) {
    System.out.println("Manager: " + manager.getName());
    System.out.println("Valid: " + manager.isValid());
    System.out.println("Pools: "
        + Arrays.toString(manager.getMemoryPoolNames()));
}
```

`GarbageCollectorMXBean` là một dạng memory manager. Một pool có thể liên quan đến nhiều manager; do đó không giả định mỗi pool chỉ thuộc đúng một GC.

## 12. Quan sát garbage collector cùng memory pool

`GarbageCollectorMXBean` cung cấp `getCollectionCount()` và `getCollectionTime()`:

```java
for (GarbageCollectorMXBean gc :
        ManagementFactory.getGarbageCollectorMXBeans()) {
    System.out.println(gc.getName()
        + ": count=" + gc.getCollectionCount()
        + ", timeMs=" + gc.getCollectionTime()
        + ", pools=" + Arrays.toString(gc.getMemoryPoolNames()));
}
```

Các bộ đếm thường là số tích lũy từ khi JVM khởi chạy và có thể trả `-1` nếu không hỗ trợ. Ghép xu hướng GC count/time với `getCollectionUsage()` giúp phân biệt allocation pressure với phần dữ liệu còn sống sau collection. Không kết luận memory leak chỉ từ một lần GC chậm hoặc một snapshot pool.

## 13. Usage threshold là gì?

Một số pool hỗ trợ đặt ngưỡng sử dụng. Khi JVM phát hiện mức dùng vượt ngưỡng, management API có thể báo trạng thái vượt ngưỡng và phát notification.

Các method chính:

| Method | Ý nghĩa |
| --- | --- |
| `isUsageThresholdSupported()` | Pool có hỗ trợ usage threshold hay không |
| `setUsageThreshold(long)` | Đặt ngưỡng theo byte |
| `getUsageThreshold()` | Đọc ngưỡng đã đặt |
| `isUsageThresholdExceeded()` | Kiểm tra mức dùng hiện tại đã vượt ngưỡng |
| `getUsageThresholdCount()` | Số lần ngưỡng được ghi nhận là vượt |

Không phải pool nào cũng hỗ trợ threshold. Luôn kiểm tra `isUsageThresholdSupported()` trước khi cấu hình; không giả định mọi pool heap hoặc non-heap đều có khả năng này.

Thời điểm JVM kiểm tra usage threshold do implementation quyết định và thường gắn với các điểm kiểm tra bộ nhớ như garbage collection. Vì vậy, threshold notification không phải callback đồng bộ ngay tại lệnh cấp phát làm usage vượt ngưỡng.

## 14. Đặt usage threshold

Ví dụ đặt ngưỡng 256 MiB cho các pool hỗ trợ:

```java
long thresholdBytes = 256L * 1024L * 1024L;

for (MemoryPoolMXBean pool :
        ManagementFactory.getMemoryPoolMXBeans()) {
    MemoryUsage current = pool.getUsage();
    if (pool.isUsageThresholdSupported()
            && current != null
            && (current.getMax() < 0
                || thresholdBytes <= current.getMax())) {
        pool.setUsageThreshold(thresholdBytes);
        System.out.println("Threshold set for " + pool.getName()
            + ": " + pool.getUsageThreshold());
    }
}
```

Trong ứng dụng thực tế, ngưỡng nên cấu hình theo từng pool và giới hạn của môi trường. Một ngưỡng tuyệt đối giống nhau cho mọi pool có thể không hợp lý vì kích thước pool khác nhau. Xử lý `IllegalArgumentException` nếu giá trị không hợp lệ với pool hoặc vượt giới hạn được hỗ trợ.

## 15. Collection usage threshold

Một số pool hỗ trợ ngưỡng dựa trên mức sử dụng sau collection:

- `isCollectionUsageThresholdSupported()` kiểm tra khả năng hỗ trợ.
- `setCollectionUsageThreshold(long)` đặt ngưỡng byte.
- `getCollectionUsageThreshold()` đọc ngưỡng.
- `isCollectionUsageThresholdExceeded()` kiểm tra mức sau collection có vượt ngưỡng.
- `getCollectionUsageThresholdCount()` đọc số lần vượt ngưỡng được ghi nhận.

Ngưỡng này hữu ích với pool được GC quản lý: nếu lượng bộ nhớ còn lại sau collection vẫn cao, ứng dụng có thể đang giữ nhiều object sống hoặc đang tiến gần giới hạn dung lượng. Tuy vậy, đây là tín hiệu quan sát, không phải bằng chứng chắc chắn của memory leak.

```java
for (MemoryPoolMXBean pool :
        ManagementFactory.getMemoryPoolMXBeans()) {
    MemoryUsage current = pool.getUsage();
    long thresholdBytes = 400L * 1024L * 1024L;
    if (pool.isCollectionUsageThresholdSupported()
            && current != null
            && (current.getMax() < 0
                || thresholdBytes <= current.getMax())) {
        pool.setCollectionUsageThreshold(thresholdBytes);
    }
}
```

Chọn ngưỡng theo dung lượng thực tế của pool. Nếu `getCollectionUsage()` trả `null`, không hiển thị nó như zero và không tính tỷ lệ dựa trên một giá trị không có.

## 16. Nhận memory threshold notification

`MemoryMXBean` phát notification khi usage threshold hoặc collection usage threshold bị vượt ở pool có hỗ trợ. Notification chứa tên pool, loại notification, số lần vượt và `MemoryUsage` tại thời điểm thông báo.

```java
MemoryMXBean memoryBean = ManagementFactory.getMemoryMXBean();
NotificationEmitter emitter = (NotificationEmitter) memoryBean;

NotificationListener listener = new NotificationListener() {
    public void handleNotification(
            Notification notification, Object handback) {
        String type = notification.getType();

        if (MemoryNotificationInfo.MEMORY_THRESHOLD_EXCEEDED.equals(type)
                || MemoryNotificationInfo
                    .MEMORY_COLLECTION_THRESHOLD_EXCEEDED.equals(type)) {
            CompositeData data =
                (CompositeData) notification.getUserData();
            MemoryNotificationInfo info =
                MemoryNotificationInfo.from(data);

            System.out.println("Pool: " + info.getPoolName());
            System.out.println("Count: " + info.getCount());
            System.out.println("Used: " + info.getUsage().getUsed());
        }
    }
};

emitter.addNotificationListener(listener, null, null);
```

Ví dụ dùng JMX notification API chuẩn. Trong ứng dụng có lifecycle rõ ràng, giữ tham chiếu `listener` để gọi `removeNotificationListener()` khi component monitoring dừng.

## 17. Xử lý notification nhẹ và có kiểm soát

Không chạy tác vụ nặng trong `handleNotification()`. Listener có thể được gọi trên notification dispatcher thread; nếu callback thực hiện truy vấn chậm, gửi email đồng bộ hoặc gọi dịch vụ bên ngoài, nó có thể làm nghẽn luồng phát notification.

Nên:

- Đọc nhanh `poolName`, `type`, `count` và usage cần thiết.
- Đưa sự kiện vào queue có giới hạn hoặc executor riêng.
- Gộp các notification lặp theo pool và khoảng thời gian.
- Ghi nhận trạng thái hồi phục khi usage xuống dưới ngưỡng.
- Có chính sách backpressure khi hệ thống nhận quá nhiều sự kiện.

Notification là tín hiệu để kích hoạt quan sát/điều tra, không phải cơ chế tự động giải phóng bộ nhớ. Không gọi `System.gc()` như phản ứng mặc định mỗi khi ngưỡng bị vượt.

## 18. Threshold không phải bảo đảm tránh OutOfMemoryError

Threshold chỉ thông báo khi JVM phát hiện điều kiện vượt ngưỡng theo cơ chế của pool. Nó không khóa allocation, không dành trước bộ nhớ để xử lý cảnh báo và không bảo đảm callback chạy trước khi ứng dụng gặp `OutOfMemoryError`.

Vì vậy:

- Đặt ngưỡng đủ sớm để có thời gian quan sát, nhưng không dùng nó làm giới hạn an toàn tuyệt đối.
- Kết hợp với heap usage, collection usage, GC time, allocation rate và số liệu process.
- Không coi notification count là số lần cấp phát thất bại.
- Không giả định notification luôn được phát ngay tại đúng thời điểm một object làm usage vượt ngưỡng.

## 19. Metaspace và metadata lớp

Metaspace lưu metadata phục vụ class loading. Từ Java 8, HotSpot dùng Metaspace thay cho PermGen; trong ứng dụng hiện đại, nên giám sát pool Metaspace nếu JVM công bố nó.

Metaspace thường nằm trong non-heap và sử dụng native memory. Mức dùng có thể tăng khi ứng dụng nạp nhiều class, tạo proxy/dynamic class hoặc liên tục tạo class loader mới mà không thể thu hồi.

Một dấu hiệu cần điều tra là Metaspace tăng theo thời gian cùng số class loaded tăng liên tục, đặc biệt sau các lần redeploy hoặc tạo class loader động. Tuy nhiên, một snapshot cao chưa đủ kết luận leak; cần xem xu hướng class unloading, class loader lifecycle và giới hạn cấu hình.

Không đưa các tham số PermGen-era vào cấu hình mới. Đó là cơ chế đã bị loại bỏ; hãy dùng công cụ và cấu hình phù hợp với Metaspace của runtime hiện tại.

## 20. Code Cache và mã máy đã biên dịch

Code Cache là vùng non-heap dùng lưu mã máy được JIT compiler tạo ra và các cấu trúc liên quan. Một số JVM công bố một hoặc nhiều pool code cache qua `MemoryPoolMXBean`.

Code Cache đầy có thể ảnh hưởng khả năng biên dịch tối ưu hoặc khiến JVM chuyển sang chế độ hoạt động kém hiệu quả hơn. Khi theo dõi:

- Quan sát `used`, `committed` và `max` của pool code cache nếu có.
- Xem các pool code heap riêng nếu JVM chia nhỏ.
- Đối chiếu với compiler/JIT log và hành vi throughput.
- Không giả định tên hoặc số lượng code cache pool giống nhau trên mọi JVM.

## 21. Direct buffer không nhất thiết nằm trong MemoryPoolMXBean

`ByteBuffer.allocateDirect()` cấp phát vùng nhớ ngoài heap để phục vụ I/O hoặc tương tác native. Dung lượng direct buffer không nhất thiết được tính vào heap pool; vì vậy heap còn thấp không có nghĩa process không chịu áp lực bộ nhớ.

Java cung cấp `BufferPoolMXBean` để quan sát các buffer pool mà JVM công bố. Ví dụ:

```java
for (BufferPoolMXBean pool :
        ManagementFactory.getPlatformMXBeans(BufferPoolMXBean.class)) {
    System.out.println("Buffer pool: " + pool.getName());
    System.out.println("Count: " + pool.getCount());
    System.out.println("Capacity: " + pool.getTotalCapacity());
    System.out.println("Memory used: " + pool.getMemoryUsed());
}
```

Các số liệu thường gồm số buffer, tổng capacity và lượng memory ước tính. `getMemoryUsed()` có thể trả `-1` nếu JVM không xác định được lượng memory; `getTotalCapacity()` là tổng capacity của các buffer, không nhất thiết bằng lượng native memory thực tế. `BufferPoolMXBean` được bổ sung từ Java 7; đây là API chuẩn còn áp dụng trong Java hiện đại. Direct buffer pool và mapped buffer pool có thể được công bố riêng.

## 22. Native memory và Native Memory Tracking

Không phải mọi native allocation đều được biểu diễn bởi `MemoryPoolMXBean` hoặc `BufferPoolMXBean`. Với HotSpot, Native Memory Tracking (NMT) có thể hỗ trợ điều tra các nhóm native memory:

```text
java -XX:NativeMemoryTracking=summary -jar app.jar
jcmd <pid> VM.native_memory summary
```

NMT là công cụ đặc thù HotSpot, không phải API Java portable. Phải bật NMT khi JVM khởi chạy; không thể bật hồi tố cho một tiến trình đang chạy. NMT có overhead, vì vậy cần cân nhắc mức theo dõi và môi trường triển khai.

Khi heap ổn định nhưng RSS/process memory tăng, hãy kiểm tra direct buffers, thread stacks, metaspace, code cache, JNI/native libraries và NMT nếu runtime hỗ trợ. Không quy mọi phần chênh lệch giữa RSS và heap về một memory pool duy nhất.

## 23. Phân tích memory leak qua xu hướng sau GC

Một cách tiếp cận hữu ích là quan sát `getCollectionUsage()` theo thời gian đối với các pool có hỗ trợ:

1. Lấy mẫu usage hiện tại và collection usage theo chu kỳ.
2. Ghi kèm timestamp, pool name, type và GC count.
3. So sánh lượng dùng sau collection ở tải tương đương.
4. Tìm xu hướng retained usage tăng dần qua nhiều chu kỳ.
5. Đối chiếu với class histogram, heap dump hoặc profiler khi cần xác định object giữ tham chiếu.

Nếu usage trước GC tăng nhưng sau GC trở về mức ổn định, có thể đó là allocation churn bình thường. Nếu usage sau GC tăng dần dưới tải tương đương, đó là tín hiệu cần điều tra retained objects hoặc cache tăng không giới hạn.

Không dùng một đường biểu diễn tăng ngắn hạn để kết luận leak. Tải, cache warm-up, batch job và thay đổi workload đều có thể làm đường usage tăng hợp lệ.

## 24. Lập dashboard theo pool

Một dashboard thực tế nên hiển thị các metric theo từng pool:

| Metric | Ý nghĩa | Gợi ý hiển thị |
| --- | --- | --- |
| `memory_pool_used_bytes` | Usage hiện tại | Line chart theo pool |
| `memory_pool_committed_bytes` | Dung lượng đã commit | So sánh với used |
| `memory_pool_max_bytes` | Giới hạn nếu xác định | Hiển thị unavailable nếu `-1` |
| `memory_pool_peak_used_bytes` | Mức đỉnh | Theo cửa sổ quan sát |
| `memory_pool_collection_used_bytes` | Usage sau GC | Chỉ hiển thị khi có dữ liệu |
| `memory_pool_usage_threshold_exceeded_total` | Số lần vượt threshold | Counter |
| `gc_collection_time_ms_total` | Thời gian GC tích lũy | Theo GC manager |

Nên gắn nhãn `pool`, `type`, `JVM instance` và collector khi có thể. Tên pool phụ thuộc runtime; dashboard phải chấp nhận pool mới xuất hiện hoặc pool cũ không còn hợp lệ sau thay đổi cấu hình/JDK.

## 25. Lấy mẫu định kỳ và giới hạn chi phí

Management API hữu ích cho monitoring định kỳ, nhưng không nên truy vấn dày đặc không có lý do. Một chu kỳ vài giây hoặc theo nhu cầu vận hành thường đủ cho dashboard; profiler chuyên sâu dùng công cụ riêng.

Khi lấy mẫu:

- Lấy tất cả pool trong một vòng và gắn cùng timestamp.
- Ghi rõ `null` hoặc `-1` là unavailable/undefined.
- Không giả định snapshot giữa các pool là nguyên tử cùng một thời điểm.
- Không gọi `resetPeakUsage()` mỗi lần poll.
- Giữ cardinality metric ổn định bằng cách kiểm soát label.
- Xử lý pool `isValid() == false` khi runtime thay đổi.

## 26. JMX và bảo vệ endpoint monitoring

MXBean có thể được truy cập local hoặc qua JMX connector tùy cách triển khai. Nếu mở remote JMX:

- Bật authentication và TLS theo cấu hình nền tảng.
- Giới hạn mạng truy cập bằng firewall hoặc network policy.
- Dùng tài khoản quyền tối thiểu và quản lý credential an toàn.
- Không công khai cổng JMX không xác thực ra Internet.
- Theo dõi ai có quyền đọc hoặc gọi operation quản lý.

Số liệu memory có thể tiết lộ đặc điểm workload và trạng thái vận hành. Một số operation quản lý còn có thể tác động JVM; vì vậy endpoint monitoring cần được bảo vệ như một giao diện quản trị.

## 27. Các giới hạn khi diễn giải số liệu

- `used` là ước lượng tại thời điểm truy vấn, không phải phép đo chính xác tuyệt đối mọi byte đang resident.
- `committed` không bằng RSS và không chứng minh RAM vật lý đã được chạm tới.
- `max == -1` có nghĩa không xác định, không phải vô hạn được bảo đảm.
- `getCollectionUsage()` có thể không được hỗ trợ hoặc trả `null`.
- Tên và cấu trúc pool phụ thuộc JVM/collector.
- Direct/native memory có thể nằm ngoài `MemoryPoolMXBean`.
- Một notification threshold không dự báo chắc chắn thời điểm `OutOfMemoryError`.

Đọc số liệu theo đúng phạm vi của từng API giúp tránh so sánh sai giữa heap, non-heap, direct buffer và process memory.

## 28. Lỗi thường gặp

| Lỗi | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Giả định mọi JVM có cùng tên pool | Monitoring hỏng khi đổi JDK/collector | Khám phá pool động |
| Coi `max = -1` là zero hoặc vô hạn | Tính tỷ lệ sai | Đánh dấu undefined |
| Coi `committed` là RSS | Ước lượng sai RAM process | Dùng OS/process metrics riêng |
| Coi non-heap bao gồm mọi native memory | Bỏ sót direct buffer và native allocation | Bổ sung BufferPoolMXBean/NMT |
| Gọi `getCollectionUsage()` rồi mặc định null là zero | Dashboard báo sai | Hiển thị unavailable |
| Chỉ nhìn usage trước GC để kết luận leak | Nhầm allocation churn với retained objects | Theo dõi sau collection |
| Đặt threshold trên pool không hỗ trợ | Runtime exception hoặc không có cảnh báo | Kiểm tra capability trước |
| Làm việc nặng trong notification listener | Nghẽn notification dispatcher | Enqueue sự kiện và xử lý async |
| Reset peak từ nhiều collector monitoring | Mất mốc peak của hệ thống khác | Quy định một chủ sở hữu reset |
| Dùng JMX remote không bảo vệ | Lộ thông tin và quyền quản trị JVM | Authentication, TLS, network restriction |
| Dùng tham số PermGen cũ | Cấu hình không còn tác dụng | Theo dõi Metaspace trên runtime hiện đại |

## 29. Bài thực hành

### Bài 1: Phân loại pool

**Câu hỏi:** `MemoryPoolMXBean.getType()` trả `HEAP` và `NON_HEAP` có ý nghĩa gì?

**Đáp án:** Nó phân loại pool thuộc heap hay non-heap theo management API. Nó không mô tả toàn bộ native memory của process.

### Bài 2: Diễn giải max

**Câu hỏi:** Một pool có `max = -1`. Dashboard nên hiển thị gì?

**Đáp án:** Giới hạn không xác định hoặc unavailable; không đổi thành zero và không chia used cho max.

### Bài 3: Collection usage

**Câu hỏi:** `getCollectionUsage()` trả `null`. Có thể kết luận pool đang dùng 0 byte không?

**Đáp án:** Không. Số liệu sau collection không được cung cấp hoặc không xác định.

### Bài 4: Threshold

**Câu hỏi:** Vì sao phải kiểm tra `isUsageThresholdSupported()` trước khi gọi `setUsageThreshold()`?

**Đáp án:** Không phải mọi pool đều hỗ trợ threshold; kiểm tra capability giúp tránh gọi operation không được hỗ trợ.

### Bài 5: Heap thấp nhưng process memory cao

**Câu hỏi:** Cần quan sát thêm vùng nào?

**Đáp án:** Direct/mapped buffer qua BufferPoolMXBean, Metaspace, Code Cache, thread stacks và native allocations; NMT có thể hỗ trợ trên HotSpot.

### Bài 6: Nghi ngờ memory leak

**Câu hỏi:** Tín hiệu nào có giá trị hơn một snapshot heap usage cao?

**Đáp án:** Xu hướng collection usage/retained usage tăng dần qua nhiều chu kỳ GC dưới workload tương đương, sau đó xác minh bằng heap dump hoặc profiler.

## 30. Quy tắc áp dụng trong Java hiện đại

1. Dùng `ManagementFactory.getMemoryPoolMXBeans()` để khám phá pool động.
2. Phân loại bằng `MemoryType.HEAP` và `MemoryType.NON_HEAP`.
3. Hiểu đúng `init`, `used`, `committed`, `max`; giữ nguyên ý nghĩa unavailable của `-1`.
4. So sánh current, peak và collection usage; không coi `null` là zero.
5. Liên hệ pool với memory manager và garbage collector thay vì hardcode tên pool.
6. Kiểm tra `isUsageThresholdSupported()` hoặc `isCollectionUsageThresholdSupported()` trước khi đặt threshold.
7. Dùng MemoryMXBean notification để phát hiện vượt ngưỡng, xử lý callback nhẹ và có backpressure.
8. Theo dõi Metaspace và Code Cache như các vùng non-heap quan trọng.
9. Dùng BufferPoolMXBean cho direct/mapped buffers; dùng NMT khi cần phân tích native memory trên HotSpot.
10. Chẩn đoán leak bằng xu hướng sau GC và xác minh bằng heap dump/profiler.
11. Kết hợp JMX metrics với process/OS metrics; không đồng nhất committed với RSS.
12. Bảo vệ remote JMX bằng authentication, TLS và network restriction.

`MemoryPoolMXBean` cung cấp góc nhìn chuẩn, có thể tự động hóa và độc lập với công cụ vendor cho từng pool do JVM công bố. Khi kết hợp đúng với `MemoryMXBean`, `GarbageCollectorMXBean`, `BufferPoolMXBean` và công cụ native-memory phù hợp, đội vận hành có thể phân biệt heap pressure, non-heap growth, direct-buffer usage và native-memory pressure mà không suy diễn vượt quá ý nghĩa của từng metric.

## Tài liệu API tham khảo

- [MemoryPoolMXBean — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.management/java/lang/management/MemoryPoolMXBean.html)
- [MemoryUsage — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.management/java/lang/management/MemoryUsage.html)
- [MemoryMXBean — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.management/java/lang/management/MemoryMXBean.html)
- [MemoryNotificationInfo — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.management/java/lang/management/MemoryNotificationInfo.html)
- [BufferPoolMXBean — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.management/java/lang/management/BufferPoolMXBean.html)
- [ManagementFactory — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.management/java/lang/management/ManagementFactory.html)
