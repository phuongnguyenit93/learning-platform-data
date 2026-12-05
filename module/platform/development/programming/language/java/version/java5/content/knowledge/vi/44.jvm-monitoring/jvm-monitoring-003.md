# MemoryMXBean và số liệu heap, non-heap

## 1. MemoryMXBean dùng để làm gì?

JVM quản lý nhiều vùng bộ nhớ để lưu đối tượng ứng dụng, metadata lớp, mã đã biên dịch và dữ liệu phục vụ runtime. Khi ứng dụng chậm, tăng độ trễ hoặc gặp `OutOfMemoryError`, cần biết vùng nào đang tăng, mức sử dụng có tiến gần giới hạn hay không và xu hướng đó có liên quan tới garbage collection (GC) hay không.

Java Management Extensions (JMX) cung cấp `MemoryMXBean` để quan sát trạng thái bộ nhớ của JVM đang chạy. API này thuộc `java.lang.management`, được đưa vào Java 5 và vẫn là nền tảng giám sát JVM trong các JDK hiện đại.

`MemoryMXBean` cung cấp hai số liệu tổng quan:

- `getHeapMemoryUsage()`: mức sử dụng bộ nhớ heap.
- `getNonHeapMemoryUsage()`: mức sử dụng bộ nhớ non-heap.

Kết quả là một đối tượng `MemoryUsage`, chứa các giá trị `init`, `used`, `committed` và `max`, tính bằng byte. Đây là số liệu quan sát tại thời điểm lấy mẫu; chúng không phải ảnh chụp nhất quán của toàn bộ JVM và không tự giải thích nguyên nhân tăng bộ nhớ.

Trong module `JAVA_VERSION_JAVA5`, bài học đặt trọng tâm vào API còn sử dụng trong Java hiện đại: cách đọc số liệu, phân biệt phạm vi heap/non-heap, đi sâu vào memory pool, đặt ngưỡng cảnh báo và kết hợp số liệu với GC cùng công cụ chẩn đoán.

Sau bài học, bạn có thể:

1. Lấy `MemoryMXBean` từ `ManagementFactory`.
2. Đọc và diễn giải bốn trường của `MemoryUsage`.
3. Phân biệt heap, non-heap, memory pool và native/off-heap memory.
4. Theo dõi pool bằng `MemoryPoolMXBean`.
5. Cấu hình usage threshold và collection usage threshold khi provider hỗ trợ.
6. Nhận notification và xây dựng cảnh báo có kiểm soát.
7. Kết hợp heap/non-heap với số liệu GC để nhận diện xu hướng.
8. Dùng JMX và công cụ chẩn đoán hiện đại để điều tra vấn đề bộ nhớ.

## 2. Lấy MemoryMXBean từ ManagementFactory

`ManagementFactory` là điểm truy cập các platform MXBean do JVM cung cấp. Lấy bean tổng quan bằng một lời gọi:

```java
import java.lang.management.ManagementFactory;
import java.lang.management.MemoryMXBean;

MemoryMXBean memoryBean =
        ManagementFactory.getMemoryMXBean();
```

Sau đó đọc hai nhóm số liệu:

```java
import java.lang.management.MemoryUsage;

MemoryUsage heap = memoryBean.getHeapMemoryUsage();
MemoryUsage nonHeap = memoryBean.getNonHeapMemoryUsage();

System.out.println("Heap: " + heap);
System.out.println("Non-heap: " + nonHeap);
```

`MemoryMXBean` cũng được đăng ký trong platform MBeanServer với ObjectName chuẩn `java.lang:type=Memory`. Vì vậy, công cụ JMX có thể đọc cùng dữ liệu mà không cần ứng dụng tự mở endpoint riêng.

Nên lấy bean một lần khi khởi tạo thành phần giám sát rồi đọc số liệu theo chu kỳ. Không tạo kết nối JMX remote mới cho từng metric hoặc từng request. Nếu ứng dụng chỉ cần quan sát nội bộ, platform MBeanServer cục bộ thường là đủ.

## 3. Heap và non-heap khác nhau thế nào?

**Heap** là vùng JVM dùng chủ yếu để cấp phát object và array của ứng dụng. Garbage collector quản lý vòng đời đối tượng trên heap. Heap thường là nơi cần theo dõi sát khi ứng dụng tạo nhiều object, giữ cache lớn hoặc có memory leak.

**Non-heap** là nhóm bộ nhớ JVM dùng ngoài heap, gồm method area và một số vùng phục vụ runtime. Các thành phần cụ thể phụ thuộc JVM implementation và phiên bản, thường có metadata lớp, runtime constant pool và mã máy đã biên dịch.

| Nhóm | Nội dung thường gặp | Câu hỏi giám sát |
| --- | --- | --- |
| Heap | Object, array và cấu trúc dữ liệu của ứng dụng | Dữ liệu sống sau GC có tăng dần không? |
| Non-heap | Class metadata, runtime structures, JIT code cache | Metadata hoặc code cache có tiến gần giới hạn không? |
| Native/off-heap | Native allocation, direct buffer, thread stack và thư viện native | Bộ nhớ process có tăng dù heap ổn định không? |

Không đồng nhất non-heap với toàn bộ native memory. `MemoryMXBean.getNonHeapMemoryUsage()` không phải báo cáo tổng RSS của process và không bao gồm mọi vùng cấp phát ngoài heap. Ví dụ, direct byte buffer và native allocation cần được theo dõi bằng MXBean hoặc công cụ phù hợp riêng.

Tên và cách chia memory pool thay đổi theo garbage collector, JVM vendor và cấu hình. Không viết dashboard phụ thuộc cứng vào một tên pool như `PS Old Gen` hoặc giả định mọi JVM đều có cùng số pool.

## 4. Bốn trường của MemoryUsage

`MemoryUsage` mô tả một vùng bộ nhớ bằng bốn giá trị:

| Trường | Ý nghĩa |
| --- | --- |
| `init` | Mức bộ nhớ ban đầu mà JVM yêu cầu khi khởi tạo vùng đó; có thể là `-1` nếu không xác định |
| `used` | Số byte đang được sử dụng tại thời điểm lấy mẫu |
| `committed` | Số byte JVM đã cam kết có thể sử dụng; có thể thay đổi theo thời gian |
| `max` | Mức tối đa có thể dùng nếu xác định được; có thể là `-1` nếu không xác định |

Các quan hệ thường được bảo đảm trong một `MemoryUsage` hợp lệ:

- `used` không âm.
- `committed` lớn hơn hoặc bằng `used`.
- Nếu `max` được xác định, `max` lớn hơn hoặc bằng `committed`.
- `init` có thể không xác định.

Ví dụ: heap có `used = 600 MiB`, `committed = 768 MiB`, `max = 2 GiB`. JVM đang sử dụng 600 MiB, đã cam kết 768 MiB và có thể mở rộng tới giới hạn 2 GiB theo chính sách runtime.

`committed` không phải lượng dữ liệu ứng dụng đang giữ. `max` cũng không có nghĩa JVM đã dành sẵn toàn bộ vùng đó trong RAM. Cần đọc cả ba số liệu để hiểu trạng thái bộ nhớ.

## 5. Đọc số liệu và đổi byte sang MiB

Các giá trị trong `MemoryUsage` là byte. Khi hiển thị dashboard, nên đổi sang MiB hoặc GiB và ghi rõ đơn vị:

```java
import java.lang.management.MemoryUsage;

private static final double MIB = 1024.0 * 1024.0;

private static double toMiB(long bytes) {
    return bytes < 0 ? -1.0 : bytes / MIB;
}

private static void printUsage(
        String label,
        MemoryUsage usage) {

    System.out.printf(
            "%s: used=%.1f MiB, committed=%.1f MiB, max=%.1f MiB%n",
            label,
            toMiB(usage.getUsed()),
            toMiB(usage.getCommitted()),
            toMiB(usage.getMax()));
}
```

Giá trị `-1` phải được hiển thị là không xác định, không được chuyển thành số âm MiB rồi vẽ như một metric bình thường. Trong ví dụ production, nên format riêng giá trị không xác định thay vì in `-1.0 MiB`.

Không trộn MB theo hệ thập phân với MiB theo hệ nhị phân. Nếu dashboard dùng MiB, một MiB bằng 1.048.576 byte. Giữ đơn vị nhất quán khi so sánh với `-Xmx`, container memory limit hoặc số liệu từ hệ điều hành.

## 6. Tính tỷ lệ sử dụng mà không chia sai

Tỷ lệ `used / max` có ích khi `max` được xác định và lớn hơn 0. Nhưng `max` có thể là `-1` nếu JVM không xác định giới hạn. Không được chia cho `-1`, 0 hoặc giả định một giá trị không có.

```java
private static double usedRatio(MemoryUsage usage) {
    long max = usage.getMax();

    if (max <= 0) {
        return Double.NaN;
    }

    return (double) usage.getUsed() / (double) max;
}
```

Tỷ lệ `used / committed` trả lời câu hỏi khác: mức sử dụng so với phần JVM hiện đã cam kết. Tỷ lệ này có thể cao trong khi heap vẫn còn khả năng mở rộng tới `max`.

Dashboard nên hiển thị đồng thời:

- Used bytes: dữ liệu đang được sử dụng.
- Committed bytes: vùng JVM đã cam kết.
- Max bytes: giới hạn đã biết.
- Used/max: mức tiến gần giới hạn, nếu tính được.
- Used/committed: mức sử dụng phần đã cam kết.

Không dùng một tỷ lệ đơn lẻ để kết luận sắp hết heap. Cần xem xu hướng theo thời gian, GC, memory pool và giới hạn container/process.

## 7. Heap usage không phải số object còn sống chính xác

`getHeapMemoryUsage().getUsed()` phản ánh lượng heap đang được sử dụng theo cách JVM báo cáo tại thời điểm lấy mẫu. Nó có thể bao gồm object chưa được thu gom dù object đó không còn được ứng dụng tham chiếu; GC chưa chạy hoặc chưa hoàn tất có thể khiến số liệu còn cao.

Do đó:

- Heap used tăng sau mỗi đợt tải không tự động chứng minh memory leak.
- Heap used giảm sau GC là tín hiệu về lượng object đã được thu hồi.
- Heap used sau các chu kỳ GC tương đương tăng dần có thể là dấu hiệu cần điều tra.
- Một lần lấy mẫu không cho biết object nào đang giữ bộ nhớ.

Muốn biết object nào giữ heap, cần heap dump, allocation profiling hoặc Java Flight Recorder (JFR) tùy tình huống. `MemoryMXBean` là công cụ quan sát tổng quan, không phải object profiler.

## 8. Non-heap gồm những gì và có giới hạn gì?

Non-heap thường chứa các vùng liên quan đến metadata lớp và runtime, chẳng hạn:

- Class metadata, thường được quản lý trong Metaspace trên HotSpot hiện đại.
- Compressed class space trên cấu hình HotSpot có sử dụng.
- Code cache chứa mã máy do JIT compiler tạo.
- Một số vùng runtime khác theo JVM implementation.

Không phải mọi JVM đều công bố cùng pool hoặc cùng cách phân chia. `MemoryPoolMXBean` là cách phù hợp để xem các pool mà runtime hiện tại thực sự cung cấp.

Metaspace sử dụng native memory; việc tăng Metaspace có thể liên quan tới số lượng class được nạp, classloader bị giữ lại hoặc việc tạo class động. Code cache tăng có thể phản ánh hoạt động JIT. Nhưng chỉ nhìn tổng non-heap không đủ để xác định nguyên nhân.

Giới hạn `max` của non-heap có thể không xác định. Hãy xem từng pool, thông số JVM và công cụ native memory khi cần điều tra sâu hơn.

## 9. Xem chi tiết từng MemoryPoolMXBean

`MemoryMXBean` cho số liệu tổng quan. `MemoryPoolMXBean` cho biết mức sử dụng của từng pool mà JVM công bố.

Lấy danh sách pool:

```java
import java.lang.management.ManagementFactory;
import java.lang.management.MemoryPoolMXBean;
import java.lang.management.MemoryUsage;
import java.util.List;

List<MemoryPoolMXBean> pools =
        ManagementFactory.getMemoryPoolMXBeans();

for (MemoryPoolMXBean pool : pools) {
    MemoryUsage usage = pool.getUsage();

    System.out.println(
            pool.getName()
            + " type=" + pool.getType()
            + " usage=" + usage);
}
```

`MemoryType` thường phân loại pool thành `HEAP` hoặc `NON_HEAP`. Tên pool là thông tin do implementation cung cấp, không phải contract ổn định cho mọi collector.

Khi xuất metric, nên gắn nhãn bằng tên pool thực tế và loại pool. Không hard-code danh sách pool từ máy phát triển vào dashboard production mà không kiểm tra runtime triển khai.

## 10. Usage, peak usage và collection usage

`MemoryPoolMXBean` có thể cung cấp ba góc nhìn:

| Method | Ý nghĩa |
| --- | --- |
| `getUsage()` | Mức sử dụng hiện tại của pool |
| `getPeakUsage()` | Mức sử dụng cao nhất kể từ khi JVM khởi động hoặc lần reset peak gần nhất |
| `getCollectionUsage()` | Mức sử dụng sau lần collection gần nhất phù hợp với pool, nếu được hỗ trợ |

`getPeakUsage()` hữu ích để biết pool từng đạt đỉnh bao nhiêu dù snapshot hiện tại đã giảm. `resetPeakUsage()` đặt lại mốc peak; chỉ dùng khi dashboard hoặc quy trình vận hành có chủ đích, vì thao tác này làm mất mốc so sánh cũ.

`getCollectionUsage()` có thể trả về `null` nếu pool không hỗ trợ hoặc chưa có dữ liệu phù hợp. Không giả định mọi pool đều có collection usage.

Số liệu sau collection thường hữu ích khi phân tích lượng dữ liệu còn lại sau GC, nhưng ý nghĩa cụ thể phụ thuộc pool và collector. Không so sánh hai pool khác loại như thể chúng có cùng vòng đời.

## 11. Đặt usage threshold khi pool hỗ trợ

Một số memory pool hỗ trợ ngưỡng sử dụng. Khi mức usage vượt ngưỡng, JVM có thể phát notification để ứng dụng hoặc công cụ giám sát xử lý.

Trước khi cấu hình, kiểm tra `isUsageThresholdSupported()`. Không gọi `setUsageThreshold()` trên pool không hỗ trợ:

```java
for (MemoryPoolMXBean pool :
        ManagementFactory.getMemoryPoolMXBeans()) {

    if (pool.isUsageThresholdSupported()) {
        MemoryUsage usage = pool.getUsage();
        long max = usage.getMax();

        if (max > 0) {
            long threshold = max * 80 / 100;
            pool.setUsageThreshold(threshold);
        }
    }
}
```

Đoạn ví dụ minh họa ngưỡng 80% của `max`; production cần tính theo policy và kiểm tra overflow khi nhân số lớn. Có thể đặt ngưỡng tuyệt đối theo byte nếu đó là yêu cầu vận hành.

Một số pool không có `max` xác định hoặc không hỗ trợ threshold. Hãy bỏ qua có chủ đích và ghi nhận capability thay vì coi đó là lỗi của JVM.

`isUsageThresholdExceeded()` cho biết pool hiện vượt ngưỡng; `getUsageThresholdCount()` cung cấp số lần vượt ngưỡng được ghi nhận theo contract của bean. Đây là tín hiệu cảnh báo, không phải lệnh tự động gọi GC.

## 12. Collection usage threshold

`isCollectionUsageThresholdSupported()` cho biết pool có hỗ trợ ngưỡng dựa trên mức sử dụng sau collection hay không. Nếu hỗ trợ, có thể đặt bằng `setCollectionUsageThreshold(long)`.

Ngưỡng này hữu ích để theo dõi lượng bộ nhớ còn lại sau GC. Nếu pool tiếp tục có usage sau collection cao, ứng dụng có thể đang giữ nhiều object sống hoặc vùng đó chưa được thu hồi theo kỳ vọng.

Phải kiểm tra capability trước khi đặt:

```java
for (MemoryPoolMXBean pool :
        ManagementFactory.getMemoryPoolMXBeans()) {

    if (pool.isCollectionUsageThresholdSupported()) {
        pool.setCollectionUsageThreshold(256L * 1024L * 1024L);
    }
}
```

Ngưỡng tuyệt đối 256 MiB chỉ là ví dụ. Một pool nhỏ có thể không bao giờ đạt mức đó; một pool lớn có thể cần ngưỡng cao hơn. Chọn theo kích thước pool, tải ứng dụng và mục tiêu cảnh báo.

`isCollectionUsageThresholdExceeded()` và `getCollectionUsageThresholdCount()` giúp đọc trạng thái và số lần vượt. Một pool có thể hỗ trợ usage threshold nhưng không hỗ trợ collection usage threshold; hai capability phải được kiểm tra riêng.

## 13. Nhận memory threshold notification

Trong các implementation JDK hỗ trợ, platform `MemoryMXBean` phát notification khi memory pool vượt usage threshold hoặc collection usage threshold. Có thể đăng ký listener qua `NotificationEmitter`:

```java
import java.lang.management.ManagementFactory;
import java.lang.management.MemoryMXBean;
import java.lang.management.MemoryNotificationInfo;
import javax.management.Notification;
import javax.management.NotificationEmitter;
import javax.management.NotificationListener;
import javax.management.openmbean.CompositeData;

MemoryMXBean memoryBean =
        ManagementFactory.getMemoryMXBean();

NotificationEmitter emitter =
        (NotificationEmitter) memoryBean;

NotificationListener listener =
        new NotificationListener() {
    public void handleNotification(
            Notification notification,
            Object handback) {

        String type = notification.getType();

        if (MemoryNotificationInfo.MEMORY_THRESHOLD_EXCEEDED.equals(type)
                || MemoryNotificationInfo.MEMORY_COLLECTION_THRESHOLD_EXCEEDED
                        .equals(type)) {

            CompositeData data =
                    (CompositeData) notification.getUserData();

            MemoryNotificationInfo info =
                    MemoryNotificationInfo.from(data);

            System.out.println(
                    "Pool=" + info.getPoolName()
                    + ", usage=" + info.getUsage()
                    + ", count=" + info.getCount());
        }
    }
};

emitter.addNotificationListener(listener, null, null);
```

Listener nên làm việc nhẹ: ghi metric, gửi event nội bộ hoặc đánh thức một worker. Không thực hiện heap dump, gọi GC hay truy vấn nặng ngay trên thread phát notification. Có thể chuyển event sang executor có giới hạn.

Notification chỉ xuất hiện khi pool hỗ trợ threshold, ngưỡng đã được cấu hình và điều kiện vượt ngưỡng xảy ra. Không dùng notification làm cơ chế duy nhất; polling định kỳ vẫn hữu ích để lấy snapshot và phục hồi trạng thái sau khi listener bị gián đoạn.

## 14. Heap và GC: xem xu hướng thay vì một snapshot

Để hiểu heap, cần kết hợp `MemoryMXBean` với số liệu garbage collector. `ManagementFactory.getGarbageCollectorMXBeans()` trả danh sách `GarbageCollectorMXBean`.

Các metric thường dùng:

- `getCollectionCount()`: số lần collection được ghi nhận; có thể là `-1` nếu không xác định.
- `getCollectionTime()`: tổng thời gian collection tính bằng millisecond; có thể là `-1` nếu không xác định.
- `getMemoryPoolNames()`: các pool mà collector quản lý.

Các giá trị count/time là số tích lũy từ khi JVM khởi động. Muốn tính tốc độ, lấy chênh lệch giữa hai lần lấy mẫu và chia cho khoảng thời gian. Không cộng thời gian của các collector rồi mặc định đó là thời gian pause wall-clock duy nhất; collector có thể chạy đồng thời hoặc có semantics khác nhau theo implementation.

Một xu hướng cần điều tra là heap used sau các chu kỳ GC tương đương tăng dần trong khi workload ổn định. Điều đó có thể gợi ý object sống lâu, cache tăng không giới hạn hoặc classloader bị giữ lại, nhưng phải xác minh bằng profiling/heap dump.

## 15. Ví dụ tổng hợp: xuất snapshot heap và non-heap

Ví dụ sau tạo snapshot đơn giản cho log hoặc metric collector:

```java
import java.lang.management.ManagementFactory;
import java.lang.management.MemoryMXBean;
import java.lang.management.MemoryUsage;

public final class MemorySnapshot {
    private static final double MIB = 1024.0 * 1024.0;

    public static void print() {
        MemoryMXBean bean =
                ManagementFactory.getMemoryMXBean();

        printUsage("heap", bean.getHeapMemoryUsage());
        printUsage("nonHeap", bean.getNonHeapMemoryUsage());
    }

    private static void printUsage(
            String name,
            MemoryUsage usage) {

        System.out.printf(
                "%s used=%.1fMiB committed=%.1fMiB max=%s%n",
                name,
                usage.getUsed() / MIB,
                usage.getCommitted() / MIB,
                formatMax(usage.getMax()));
    }

    private static String formatMax(long max) {
        if (max < 0) {
            return "undefined";
        }
        return String.format("%.1fMiB", max / MIB);
    }
}
```

Trong ứng dụng thực tế, thay `System.out` bằng metrics API hoặc logger có cấu trúc. Gắn timestamp, application instance, JVM version và tên pool để dữ liệu có thể so sánh giữa các lần triển khai.

Không tạo một thread polling không giới hạn hoặc ghi log mỗi vài millisecond. Chu kỳ lấy mẫu cần phù hợp mục tiêu giám sát và chi phí overhead.

## 16. Polling, threshold và cảnh báo

Có hai cách quan sát bổ sung nhau:

| Cách | Điểm mạnh | Giới hạn |
| --- | --- | --- |
| Polling định kỳ | Có snapshot đều, dễ dựng dashboard và xu hướng | Có thể bỏ lỡ đỉnh ngắn giữa hai lần lấy mẫu |
| Threshold notification | Báo khi pool vượt ngưỡng được cấu hình | Chỉ có trên pool hỗ trợ; cần quản lý listener và ngưỡng |

Một hệ thống giám sát tốt thường kết hợp cả hai. Polling tạo chuỗi thời gian; notification giúp phát hiện sự kiện vượt ngưỡng nhanh hơn.

Cảnh báo nên dựa trên nhiều tín hiệu:

- Used/max cao trong nhiều mẫu liên tiếp.
- Heap used sau GC tăng qua nhiều chu kỳ.
- Collection count/time tăng nhanh bất thường so với baseline.
- Non-heap pool như Metaspace hoặc Code Cache tiến gần giới hạn.
- Process/container memory tăng trong khi heap ổn định.
- Tỷ lệ lỗi allocation hoặc `OutOfMemoryError` tăng.

Tránh cảnh báo chỉ dựa trên một lần chạm ngưỡng. Dùng thời gian duy trì, hysteresis và mức cảnh báo khác nhau để giảm flapping. Ngưỡng nên được hiệu chỉnh theo tải bình thường và SLO của dịch vụ.

## 17. Phân biệt heap, direct buffer và native memory

`MemoryMXBean` không đại diện đầy đủ mọi loại bộ nhớ mà process sử dụng. Ví dụ:

- Direct buffer có thể dùng native memory ngoài Java heap.
- Thread stack tiêu thụ native memory theo số lượng và kích thước thread.
- JNI hoặc thư viện native có thể cấp phát memory ngoài heap.
- Memory-mapped file ánh xạ vùng file vào không gian địa chỉ process.
- Metaspace là non-heap nhưng vẫn sử dụng native memory trong HotSpot.

Có thể quan sát buffer pool qua `BufferPoolMXBean` trên JDK hỗ trợ:

```java
import java.lang.management.BufferPoolMXBean;
import java.lang.management.ManagementFactory;
import java.util.List;

List<BufferPoolMXBean> bufferPools =
        ManagementFactory.getPlatformMXBeans(
                BufferPoolMXBean.class);

for (BufferPoolMXBean pool : bufferPools) {
    System.out.println(
            pool.getName()
            + " count=" + pool.getCount()
            + " capacity=" + pool.getTotalCapacity()
            + " used=" + pool.getMemoryUsed());
}
```

`BufferPoolMXBean` được bổ sung sau Java 5; đây là API phù hợp trên JDK hiện đại khi ứng dụng cần theo dõi direct/mapped buffer pool. `getMemoryUsed()` có thể không xác định theo contract, nên kiểm tra giá trị âm.

Khi heap ổn định nhưng RSS/container memory tiếp tục tăng, mở rộng điều tra sang direct buffer, thread/stack, native library và memory mapping. Không kết luận process memory leak chỉ từ heap metric.

## 18. JMX và truy cập số liệu từ xa

Platform MXBean có thể được đọc qua platform MBeanServer. Công cụ giám sát JMX có thể kết nối để đọc `java.lang:type=Memory` và các MBean memory pool.

Trong production:

- Chỉ bật remote JMX khi có nhu cầu vận hành rõ ràng.
- Bật authentication và TLS theo chính sách triển khai.
- Giới hạn mạng nguồn có thể truy cập JMX.
- Cấp quyền read-only cho hệ thống chỉ cần quan sát.
- Không công khai cổng JMX không xác thực ra Internet.
- Theo dõi việc thay đổi cấu hình threshold hoặc các thao tác quản trị khác.

Local JMX và remote JMX có threat model khác nhau. Không coi việc dùng một cổng khó đoán là biện pháp bảo mật. Bảo vệ credential và certificate như các bí mật vận hành.

Nếu nền tảng monitoring đã thu thập platform metrics qua agent, ưu tiên cơ chế tích hợp được quản lý tập trung thay vì mở thêm endpoint remote không cần thiết.

## 19. Kết hợp MemoryMXBean với JFR và công cụ chẩn đoán

Khi metric tổng quan cho thấy bất thường, dùng công cụ chuyên sâu để tìm nguyên nhân:

- **Java Flight Recorder (JFR):** quan sát allocation, GC, class loading, thread và các sự kiện runtime theo khoảng thời gian.
- **`jcmd`:** truy vấn trạng thái JVM và thực hiện các thao tác chẩn đoán được runtime hỗ trợ.
- **Heap dump:** phân tích object graph, retained size và đường tham chiếu giữ object.
- **Native Memory Tracking (NMT) trên HotSpot:** hỗ trợ theo dõi một số nhóm native memory khi đã bật theo cấu hình JVM.
- **JMX:** xem snapshot, pool usage, threshold và GC bean.

Các công cụ có chi phí và yêu cầu quyền khác nhau. Heap dump có thể chứa dữ liệu nhạy cảm; lưu trữ và chia sẻ phải được kiểm soát. JFR thường phù hợp để quan sát workload trong thời gian chạy với cấu hình được cân nhắc.

Không dùng `MemoryMXBean.gc()` như biện pháp sửa memory leak. Method này yêu cầu JVM thực hiện garbage collection, nhưng không bảo đảm thu hồi object còn reachable và có thể làm tăng pause. Hãy dùng GC request chủ yếu cho chẩn đoán có kiểm soát, không đặt trong đường xử lý request bình thường.

## 20. Cách nhận diện một số tình huống vận hành

| Quan sát | Giả thuyết cần kiểm tra | Bước điều tra |
| --- | --- | --- |
| Heap used tăng rồi giảm sau GC | Tải tạo object lớn nhưng được thu hồi | So sánh allocation rate, GC frequency và latency |
| Heap used sau GC tăng đều | Object sống lâu hoặc retained data tăng | JFR, heap dump và dominator tree |
| Heap used thấp nhưng committed cao | JVM đã commit vùng lớn để phục vụ tải hoặc chưa thu hẹp | Xem GC, heap policy và workload; committed không phải live data |
| Non-heap tăng, heap ổn định | Class metadata hoặc code cache tăng | Xem từng MemoryPoolMXBean, class loading và JIT |
| RSS tăng, heap/non-heap không giải thích được | Direct buffer, thread stack hoặc native allocation | BufferPoolMXBean, NMT, OS/container metrics |
| Collection time tăng | GC tốn thời gian hơn hoặc workload thay đổi | So sánh delta theo thời gian, collector và latency |
| Threshold notification lặp liên tục | Ngưỡng quá thấp hoặc pool dao động quanh ngưỡng | Điều chỉnh threshold, hysteresis và alert duration |

Các hàng trong bảng là giả thuyết, không phải chẩn đoán chắc chắn. Luôn đối chiếu với workload, phiên bản JVM, GC đang dùng và số liệu hệ điều hành.

## 21. Các lỗi thường gặp

| Lỗi | Vì sao sai | Cách khắc phục |
| --- | --- | --- |
| Coi `used` là lượng object còn sống chính xác | Chưa chắc GC đã thu gom dữ liệu không còn reachable | Quan sát sau GC và dùng heap profiling khi cần |
| Coi `committed` là bộ nhớ ứng dụng đang giữ | Đây là vùng JVM đã cam kết, không phải live object size | Hiển thị used và committed riêng |
| Coi `max = -1` là 0 | `-1` biểu thị không xác định | Xử lý như giá trị không có |
| Chia `used/max` khi max không xác định | Tạo tỷ lệ vô nghĩa hoặc chia sai | Kiểm tra max lớn hơn 0 trước |
| Đồng nhất non-heap với native memory | Không phải toàn bộ native allocation đều nằm trong số liệu này | Theo dõi buffer, NMT và OS metrics riêng |
| Hard-code tên memory pool | Pool phụ thuộc collector và JVM | Lấy danh sách runtime qua MXBean |
| Gọi threshold trên pool không hỗ trợ | Có thể nhận exception hoặc cấu hình không hợp lệ | Kiểm tra capability trước |
| Nghĩ notification thay thế polling | Có thể bỏ lỡ snapshot hoặc pool không hỗ trợ | Kết hợp event và polling |
| Chạy xử lý nặng trong notification listener | Làm chậm thread phát notification | Chuyển event sang worker có giới hạn |
| Gọi `gc()` để xử lý leak | Không thu hồi object còn reachable | Điều tra reference và allocation |
| Chỉ nhìn một snapshot | Không thấy xu hướng hoặc chu kỳ GC | Lưu time series và so sánh theo thời gian |
| Mở JMX remote không bảo vệ | Có thể lộ dữ liệu hoặc quyền quản trị JVM | Authentication, TLS, network restriction và least privilege |

## 22. Bài tập tự đánh giá

### Bài 1. Bốn trường MemoryUsage

`used`, `committed` và `max` khác nhau thế nào?

**Đáp án:** `used` là lượng đang dùng; `committed` là lượng JVM đã cam kết có thể sử dụng; `max` là giới hạn tối đa nếu xác định được. `init` là mức ban đầu và có thể không xác định.

### Bài 2. Max không xác định

Vì sao không được tính `used / max` khi `max` bằng `-1`?

**Đáp án:** `-1` biểu thị không xác định, không phải giới hạn bằng 0 hay một số âm có ý nghĩa. Tỷ lệ phải được bỏ qua hoặc hiển thị không có dữ liệu.

### Bài 3. Heap và non-heap

Metaspace thuộc heap hay non-heap?

**Đáp án:** Metaspace là non-heap trong HotSpot hiện đại. Nó dùng native memory và cần xem pool/runtime metrics để điều tra.

### Bài 4. Pool threshold

Có phải mọi `MemoryPoolMXBean` đều hỗ trợ usage threshold không?

**Đáp án:** Không. Phải kiểm tra `isUsageThresholdSupported()` trước khi đặt ngưỡng.

### Bài 5. Collection usage

`getCollectionUsage()` có luôn trả về `MemoryUsage` không?

**Đáp án:** Không. Nó có thể trả `null` khi pool không hỗ trợ hoặc chưa có dữ liệu phù hợp.

### Bài 6. Notification

Vì sao listener không nên tạo heap dump ngay trong callback?

**Đáp án:** Thao tác nặng có thể làm chậm thread phát notification và gây thêm áp lực tài nguyên. Nên gửi event sang worker có giới hạn.

### Bài 7. Heap ổn định, RSS tăng

Nên xem thêm dữ liệu nào?

**Đáp án:** Direct/mapped buffer qua BufferPoolMXBean, thread count/stack, native allocation qua NMT và số liệu process/container.

### Bài 8. Memory leak

Heap used sau GC tăng dần có đủ chứng minh leak không?

**Đáp án:** Chưa. Đây là tín hiệu cần điều tra. Cần phân tích retained object, allocation và workload bằng JFR hoặc heap dump.

## 23. Checklist giám sát production

1. Thu thập heap và non-heap usage theo chu kỳ có kiểm soát.
2. Lưu riêng `init`, `used`, `committed`, `max` và đơn vị byte/MiB.
3. Xử lý `-1` khi max hoặc init không xác định.
4. Không tính tỷ lệ nếu max không hợp lệ.
5. Thu thập danh sách memory pool từ runtime thay vì hard-code tên.
6. Theo dõi usage, peak usage và collection usage khi pool hỗ trợ.
7. Kiểm tra capability trước khi cấu hình threshold.
8. Đăng ký notification listener nhẹ và có lifecycle rõ ràng.
9. Kết hợp polling với notification và hysteresis.
10. Thu thập GC count/time cùng timestamp và tính delta đúng cách.
11. So sánh heap used sau GC qua nhiều chu kỳ.
12. Theo dõi direct/mapped buffer khi ứng dụng sử dụng NIO.
13. Đối chiếu non-heap với class loading và code cache.
14. Đối chiếu heap/process memory với container và OS metrics.
15. Bảo vệ JMX remote bằng authentication, TLS và network restriction.
16. Kiểm soát quyền truy cập heap dump, JFR recording và dữ liệu chẩn đoán.
17. Kiểm thử dashboard trên đúng JVM vendor, collector và JDK production.
18. Định nghĩa runbook trước khi cảnh báo tự động kích hoạt thao tác quản trị.

## 24. Tài liệu tham khảo

- [Java SE 26 API — MemoryMXBean](https://docs.oracle.com/en/java/javase/26/docs/api/java.management/java/lang/management/MemoryMXBean.html): số liệu heap/non-heap và thao tác quản lý bộ nhớ.
- [Java SE 26 API — MemoryUsage](https://docs.oracle.com/en/java/javase/26/docs/api/java.management/java/lang/management/MemoryUsage.html): init, used, committed và max.
- [Java SE 26 API — MemoryPoolMXBean](https://docs.oracle.com/en/java/javase/26/docs/api/java.management/java/lang/management/MemoryPoolMXBean.html): pool usage, peak, threshold và collection threshold.
- [Java SE 26 API — MemoryNotificationInfo](https://docs.oracle.com/en/java/javase/26/docs/api/java.management/java/lang/management/MemoryNotificationInfo.html): thông tin notification khi vượt memory threshold.
- [Java SE 26 API — BufferPoolMXBean](https://docs.oracle.com/en/java/javase/26/docs/api/java.management/java/lang/management/BufferPoolMXBean.html): số liệu buffer pool.
- [Java Management Extensions (JMX) Technology Overview](https://docs.oracle.com/en/java/javase/26/management/java-management-extensions-jmx-technology-overview.html): platform MBeanServer và giám sát JVM.
- [Java Flight Recorder Runtime Guide](https://docs.oracle.com/en/java/javase/26/jfapi/): ghi nhận và phân tích sự kiện runtime.

**Ghi nhớ:** `MemoryMXBean` cung cấp snapshot tổng quan heap và non-heap; `MemoryUsage` cho biết used, committed và max. Đi sâu bằng `MemoryPoolMXBean`, threshold và GC metrics để nhận diện xu hướng. Khi heap ổn định nhưng process memory tăng, cần xem direct buffer và native memory bằng công cụ phù hợp. Số liệu là tín hiệu để điều tra, không tự nó chứng minh memory leak.
