# GarbageCollectorMXBean và thời gian, số lần thu gom

## 1. Garbage collection có thể quan sát qua JMX

JVM tự quản lý heap và thực hiện garbage collection (GC) khi cần thu hồi vùng nhớ không còn được sử dụng. Ứng dụng không nên dựa vào một lời gọi GC cụ thể để điều khiển hoạt động thu gom; thay vào đó, có thể quan sát số lần và thời gian GC mà JVM công bố qua Java Management Extensions (JMX).

Java cung cấp interface `java.lang.management.GarbageCollectorMXBean` để đọc các số liệu cơ bản của từng garbage collector:

- Số lần thu gom đã được ghi nhận.
- Tổng thời gian thu gom tích lũy, tính bằng millisecond và mang tính xấp xỉ.
- Các memory pool mà collector quản lý.
- Trạng thái hợp lệ của MXBean.

Đây là số liệu quản trị có chi phí truy vấn thấp, hữu ích để theo dõi xu hướng. Chúng không thay thế log sự kiện GC hoặc công cụ phân tích pause chi tiết.

## 2. Vị trí của GarbageCollectorMXBean trong Management API

`GarbageCollectorMXBean` thuộc package `java.lang.management` và mở rộng `MemoryManagerMXBean`. Có thể lấy các instance đang hoạt động trong JVM bằng:

~~~java
List<GarbageCollectorMXBean> collectors =
        ManagementFactory.getGarbageCollectorMXBeans();
~~~

Các API liên quan:

| API | Vai trò |
| --- | --- |
| `ManagementFactory` | Truy cập các MXBean của JVM hiện tại |
| `GarbageCollectorMXBean` | Số lần và thời gian GC của một collector |
| `MemoryManagerMXBean` | Thông tin chung về memory manager |
| `MemoryPoolMXBean` | Thông tin về từng memory pool |
| `RuntimeMXBean` | Thông tin runtime như thời điểm JVM khởi động |

Management API và GarbageCollectorMXBean có từ Java 5, phù hợp với phạm vi module và vẫn được duy trì trong Java hiện đại.

## 3. Mỗi MXBean đại diện cho một collector

Một JVM có thể công bố một hoặc nhiều GarbageCollectorMXBean. Tên và số lượng phụ thuộc garbage collector, cấu hình và implementation của JVM.

Một số runtime tách collector cho các vùng hoặc thế hệ heap khác nhau. Runtime khác có thể công bố collector theo cách khác. Không giả định luôn có đúng hai MXBean, cũng không hard-code tên collector của một nhà cung cấp.

Duyệt danh sách được trả về thay vì tìm một tên cố định:

~~~java
List<GarbageCollectorMXBean> collectors =
        ManagementFactory.getGarbageCollectorMXBeans();

for (GarbageCollectorMXBean collector : collectors) {
    System.out.println(collector.getName());
}
~~~

Tên collector hữu ích cho dashboard và log, nhưng là nhãn phụ thuộc implementation. Khi thay JDK, cấu hình GC hoặc nhà cung cấp JVM, tên có thể thay đổi.

## 4. getCollectionCount(): số lần thu gom tích lũy

`getCollectionCount()` trả về tổng số lần thu gom mà collector đã ghi nhận. Giá trị thường tăng theo thời gian hoạt động của collector/JVM.

Giá trị đặc biệt:

- Số không có nghĩa là chưa ghi nhận collection nào.
- Số dương là số lần thu gom đã được ghi nhận.
- `-1` có nghĩa implementation không xác định hoặc không cung cấp được số liệu.

Không diễn giải `-1` thành zero. Zero là một giá trị hợp lệ; `-1` biểu thị metric không khả dụng.

Count không cho biết có bao nhiêu object được giải phóng, bao nhiêu byte được thu hồi hay ứng dụng đã dừng bao lâu. Nó chỉ là số lần collection được MXBean báo cáo.

## 5. getCollectionTime(): thời gian thu gom tích lũy

`getCollectionTime()` trả về tổng thời gian thu gom ước lượng, tính bằng millisecond, mà collector đã ghi nhận.

Giá trị đặc biệt:

- Zero có thể là hợp lệ, chẳng hạn thời gian quá ngắn so với độ phân giải millisecond.
- Số dương biểu thị thời gian tích lũy mà implementation báo cáo.
- `-1` biểu thị thời gian không được xác định hoặc không được hỗ trợ.

Đây là thời gian xấp xỉ theo định nghĩa của MXBean. Không coi nó là phép đo chính xác thời gian ứng dụng bị stop-the-world, tổng CPU tiêu thụ bởi GC hoặc độ trễ của từng request.

## 6. Đọc count và time cùng nhau

Một snapshot cơ bản nên ghi nhận tên collector, số lần thu gom và thời gian tích lũy:

~~~java
import java.lang.management.GarbageCollectorMXBean;
import java.lang.management.ManagementFactory;
import java.util.List;

public final class GcMetrics {
    public static void printCurrent() {
        List<GarbageCollectorMXBean> collectors =
                ManagementFactory.getGarbageCollectorMXBeans();

        for (GarbageCollectorMXBean collector : collectors) {
            String name = collector.getName();
            long count = collector.getCollectionCount();
            long timeMillis = collector.getCollectionTime();

            System.out.println(
                    "collector=" + name
                    + ", count=" + count
                    + ", timeMs=" + timeMillis);
        }
    }
}
~~~

Mỗi lần gọi lấy số liệu hiện tại của các MXBean. Nếu cần xu hướng, lưu snapshot theo thời điểm và tính chênh lệch giữa hai lần lấy mẫu thay vì chỉ in giá trị tích lũy.

Không giả định danh sách collector luôn có cùng số phần tử trong suốt đời JVM. Code giám sát cần chấp nhận danh sách rỗng hoặc collector xuất hiện/biến mất theo runtime.

## 7. Kiểm tra metric không khả dụng

Cả count và time đều có thể trả `-1`. Hãy kiểm tra riêng từng metric:

~~~java
long count = collector.getCollectionCount();
long timeMillis = collector.getCollectionTime();

if (count >= 0L) {
    reportCount(count);
} else {
    reportMetricUnavailable("collectionCount");
}

if (timeMillis >= 0L) {
    reportCollectionTime(timeMillis);
} else {
    reportMetricUnavailable("collectionTime");
}
~~~

Một metric có thể khả dụng trong khi metric còn lại không khả dụng. Không suy ra trạng thái của time từ count hoặc ngược lại.

Khi xuất sang hệ thống metrics, có thể biểu diễn giá trị không khả dụng bằng trạng thái missing/unknown. Đừng chuyển `-1` thành zero vì dashboard sẽ hiểu sai rằng collector chưa từng chạy hoặc không tốn thời gian.

## 8. getMemoryPoolNames(): collector quản lý pool nào?

`getMemoryPoolNames()` trả về tên các memory pool được memory manager/collector quản lý. Thông tin này giúp liên hệ collector với pool trong dashboard.

~~~java
for (GarbageCollectorMXBean collector :
        ManagementFactory.getGarbageCollectorMXBeans()) {
    System.out.println("collector=" + collector.getName());

    String[] poolNames = collector.getMemoryPoolNames();
    for (int i = 0; i < poolNames.length; i++) {
        System.out.println("  pool=" + poolNames[i]);
    }
}
~~~

Tên pool cũng phụ thuộc implementation. Không suy luận chắc chắn thế hệ heap hoặc thuật toán GC chỉ từ tên chuỗi. Dùng `MemoryPoolMXBean` để đọc usage của pool khi cần đối chiếu.

## 9. MXBean là số liệu tích lũy, không phải số liệu của một khoảng thời gian

Count và time là bộ đếm tích lũy. Ví dụ, nếu tại lần lấy mẫu thứ nhất count bằng 40 và lần tiếp theo bằng 44, có 4 collection mới được ghi nhận trong khoảng đó.

Tương tự, nếu time tăng từ 320 ms lên 390 ms, collector ghi nhận thêm khoảng 70 ms collection time trong khoảng lấy mẫu.

Muốn tính tốc độ, cần có ít nhất hai snapshot. Giá trị tuyệt đối như count=44 không nói được trong 10 giây vừa qua có bao nhiêu lần GC; cần lấy hiệu giữa hai thời điểm.

## 10. Tính delta count và delta time

Với hai snapshot hợp lệ:

\[
\Delta count = count_{current} - count_{previous}
\]

\[
\Delta time = time_{current} - time_{previous}
\]

Chỉ tính delta khi cả hai giá trị đều không âm và giá trị hiện tại không nhỏ hơn giá trị trước. Nếu metric chuyển từ không khả dụng sang khả dụng, hoặc giảm bất thường, hãy lấy snapshot hiện tại làm baseline mới.

Không phát ra delta âm. Counter có thể bị đặt lại do JVM restart hoặc bean thay đổi; monitor cần phát hiện trường hợp đó thay vì báo tốc độ GC âm.

## 11. Dùng System.nanoTime để đo khoảng lấy mẫu

Thời điểm lấy mẫu nên dùng `System.nanoTime()` để đo thời gian trôi qua. Đồng hồ này phù hợp đo duration vì không bị thay đổi bởi chỉnh giờ hệ thống như đồng hồ lịch.

`System.nanoTime()` có từ Java 5:

~~~java
long startedAt = System.nanoTime();

// Lấy snapshot đầu tiên, chờ khoảng giám sát, lấy snapshot tiếp theo.

long elapsedNanos = System.nanoTime() - startedAt;
double elapsedMillis = elapsedNanos / 1000000.0;
~~~

Không dùng `System.currentTimeMillis()` để tính duration nếu có thể tránh được; thời gian lịch có thể nhảy khi đồng hồ hệ thống được đồng bộ hoặc chỉnh thủ công.

Với monitor từ xa, lấy thời điểm monotonic ở chính tiến trình monitor cho mỗi lần nhận snapshot. Không trừ giá trị nanoTime của hai JVM khác nhau vì origin của nanoTime không được chia sẻ giữa process.

## 12. Mẫu snapshot có timestamp monotonic

Một đối tượng snapshot có thể giữ các giá trị tại cùng một thời điểm:

~~~java
final class GcSample {
    final String collectorName;
    final long collectionCount;
    final long collectionTimeMillis;
    final long sampledAtNanos;

    GcSample(String name, long count, long timeMillis,
             long sampledAtNanos) {
        this.collectorName = name;
        this.collectionCount = count;
        this.collectionTimeMillis = timeMillis;
        this.sampledAtNanos = sampledAtNanos;
    }
}

static List<GcSample> captureGcSamples() {
    long now = System.nanoTime();
    List<GcSample> samples = new ArrayList<GcSample>();

    for (GarbageCollectorMXBean collector :
            ManagementFactory.getGarbageCollectorMXBeans()) {
        if (collector.isValid()) {
            samples.add(new GcSample(
                    collector.getName(),
                    collector.getCollectionCount(),
                    collector.getCollectionTime(),
                    now));
        }
    }
    return samples;
}
~~~

Đây là snapshot đơn giản theo tên collector. Trong monitor lâu dài, nếu tên hoặc tập bean thay đổi, hãy coi bean mới là baseline mới. Nếu runtime cung cấp định danh bean ổn định qua JMX ObjectName, có thể dùng định danh đó để ghép snapshot; không chỉ dựa vào tên hiển thị khi cần phân biệt chính xác.

## 13. Tính số collection trung bình mỗi phút

Nếu khoảng lấy mẫu dài $T$ millisecond và delta count là $C$, tốc độ báo cáo là:

\[
collectionsPerMinute = \frac{C \times 60000}{T}
\]

Ví dụ: 6 collection trong 30 giây tương đương khoảng 12 collection mỗi phút.

Đây là tốc độ trong khoảng quan sát, không phải dự báo cố định. Tốc độ có thể thay đổi theo allocation rate, heap pressure, workload, cấu hình collector và trạng thái ứng dụng.

Nếu khoảng lấy mẫu quá ngắn, số liệu có thể dao động mạnh. Chọn cửa sổ đủ dài cho mục đích dashboard, đồng thời giữ dữ liệu thô nếu cần phân tích spike.

## 14. Tính thời gian trung bình được báo cáo cho mỗi collection

Nếu delta count lớn hơn zero và delta time hợp lệ:

\[
averageReportedTime = \frac{\Delta time}{\Delta count}
\]

Kết quả là thời gian collection trung bình mà MXBean báo cáo trong cửa sổ lấy mẫu, đơn vị millisecond/collection.

Không tính khi delta count bằng zero vì phép chia không có ý nghĩa. Nếu delta time không khả dụng, không báo giá trị trung bình giả bằng zero.

Đây không phải latency của application request và cũng không nhất thiết là thời gian pause trung bình. Tên metric trên dashboard nên thể hiện rõ đây là thời gian collector báo cáo.

## 15. Xử lý counter giảm hoặc collector thay đổi

Một monitor không nên giả định mọi snapshot luôn có thể trừ trực tiếp. Các trường hợp cần reset baseline:

- JVM được restart nên bộ đếm bắt đầu lại.
- Collector bean bị thay thế khi cấu hình/runtime thay đổi.
- Tên hoặc tập collector thay đổi.
- Giá trị trước hoặc sau là `-1`.
- Counter hiện tại nhỏ hơn counter trước.
- Khoảng thời gian lấy mẫu không hợp lệ.

Khi phát hiện trường hợp này, bỏ delta của cửa sổ đó, ghi nhận sự kiện rebaseline và bắt đầu so sánh từ snapshot mới.

Nếu monitor kết nối tới nhiều JVM, gắn mỗi snapshot với process identity/instance ID. Không trộn counter của hai process chỉ vì chúng có cùng tên collector.

## 16. Không cộng mọi collector một cách máy móc

Một JVM có thể có nhiều collector MXBean, chẳng hạn collector phụ trách các vùng heap khác nhau. Tổng count của chúng là tổng số lần từng bean báo cáo, nhưng không nhất thiết tương đương số chu kỳ GC toàn JVM theo cách người vận hành hiểu.

Tương tự, cộng collection time của tất cả bean không tự động tạo ra tổng thời gian ứng dụng bị pause. Cách collector đo thời gian và mức độ chồng lấp giữa các hoạt động phụ thuộc implementation.

Khuyến nghị:

- Hiển thị count/time theo từng collector trước.
- Ghi rõ quy tắc nếu dashboard cần aggregate.
- Không đặt tên aggregate là “total pause” nếu chưa có định nghĩa đo lường phù hợp.
- Đối chiếu với GC log hoặc event-level telemetry khi cần thời gian pause thực tế.

## 17. Collection time không phải pause time chính xác

`getCollectionTime()` là thời gian thu gom tích lũy xấp xỉ do collector báo cáo. Không có cam kết rằng metric này bằng tổng thời gian mọi application thread bị dừng.

Điều này quan trọng với collector có hoạt động concurrent hoặc parallel:

- Một phần công việc GC có thể diễn ra đồng thời với ứng dụng.
- Các pha xử lý có thể được triển khai khác nhau giữa JVM.
- Thời gian được báo cáo có thể không phản ánh trực tiếp độ trễ người dùng.
- Độ phân giải millisecond có thể làm mất chi tiết của collection rất ngắn.

Để điều tra latency spike, cần dùng GC log hoặc telemetry theo từng sự kiện phù hợp với JDK/collector đang chạy. MXBean là tín hiệu xu hướng, không phải công cụ đo pause ở độ phân giải cao.

## 18. Ví dụ tính delta an toàn

Hàm sau minh họa cách kiểm tra counter và khoảng lấy mẫu trước khi tính rate:

~~~java
static void reportDelta(GcSample previous, GcSample current) {
    if (!previous.collectorName.equals(current.collectorName)) {
        reportRebaseline(current.collectorName);
        return;
    }

    long elapsedNanos =
            current.sampledAtNanos - previous.sampledAtNanos;
    if (elapsedNanos <= 0L) {
        reportInvalidSampleWindow();
        return;
    }

    long oldCount = previous.collectionCount;
    long newCount = current.collectionCount;
    if (oldCount < 0L || newCount < 0L || newCount < oldCount) {
        reportCountUnavailableOrReset();
        return;
    }

    long deltaCount = newCount - oldCount;
    double collectionsPerMinute =
            deltaCount * 60000000000.0 / elapsedNanos;

    long oldTime = previous.collectionTimeMillis;
    long newTime = current.collectionTimeMillis;
    if (oldTime >= 0L && newTime >= oldTime) {
        long deltaTime = newTime - oldTime;
        if (deltaCount > 0L) {
            double averageMs = (double) deltaTime / deltaCount;
            reportGcRate(collectionsPerMinute, averageMs);
        } else {
            reportGcRateWithoutAverage(collectionsPerMinute);
        }
    } else {
        reportGcRateWithoutTime(collectionsPerMinute);
    }
}
~~~

Các hàm `report...` là điểm tích hợp dashboard/log của ứng dụng. Ví dụ cố ý không biến metric không khả dụng thành zero. Trong hệ thống thật, cần phân biệt counter reset với metric unsupported và gắn process identity để tránh ghép nhầm snapshot.

## 19. Polling và chi phí giám sát

Đọc MXBean định kỳ thường nhẹ hơn việc thu thập và phân tích log chi tiết, nhưng vẫn nên có cadence phù hợp:

- Chọn chu kỳ lấy mẫu dựa trên nhu cầu vận hành.
- Không poll quá dày chỉ để tạo biểu đồ có vẻ mượt.
- Lấy các metric trong cùng một snapshot gần thời điểm nhau.
- Giữ timestamp, process identity và tên collector.
- Tránh tạo thread mới ở mỗi lần poll.
- Tránh log một dòng cho mỗi truy vấn nếu không có giá trị chẩn đoán.

Một monitor có thể dùng ScheduledExecutorService để lấy mẫu định kỳ. API này có từ Java 5. Cần quản lý shutdown và xử lý exception để một lần lỗi không làm dừng toàn bộ tác vụ lấy mẫu.

## 20. Local JMX và remote JMX

`ManagementFactory.getGarbageCollectorMXBeans()` đọc MXBean của JVM hiện tại. Khi vận hành từ một process giám sát riêng, có thể dùng JMX Remote để truy vấn MBean server của JVM mục tiêu nếu remote management đã được cấu hình.

Với remote JMX:

- Xác định rõ JVM/instance đang được truy vấn.
- Bật xác thực và TLS cho kênh JMX remote theo cấu hình runtime hỗ trợ.
- Giới hạn network access bằng bind address/firewall.
- Chỉ cấp quyền đọc các MBean cần thiết cho monitor.
- Không công khai cổng JMX không xác thực trên mạng không tin cậy.

Không gửi credential quản trị qua mạng không mã hóa. Lưu credential trong secret store của hệ thống giám sát, xoay vòng theo policy và không đưa username/password vào URL hoặc log.

Không bật remote JMX bằng cách mở cổng tùy tiện trong production. Cấu hình và tên thuộc tính khởi chạy có thể khác theo JDK; theo tài liệu runtime đang triển khai và kiểm tra chính sách bảo mật trước khi bật.

## 21. Kết hợp với metric khác để tìm nguyên nhân

GC count/time một mình không đủ để kết luận memory leak hoặc heap thiếu. Hãy đối chiếu với:

- Heap usage và memory pool usage.
- Tốc độ cấp phát object nếu có telemetry phù hợp.
- Số lần collection và thời gian theo từng collector.
- GC log theo phiên bản JDK.
- Throughput và latency của ứng dụng.
- Số request, tải nền và thời điểm deploy/configuration change.

Ví dụ, count tăng nhanh có thể do workload tạo nhiều object ngắn hạn. Nếu heap sau GC liên tục tăng và không trở về mức ổn định, cần điều tra retention/object reference. Không kết luận memory leak chỉ từ số lần GC tăng.

## 22. Những lỗi thường gặp

| Sai lầm | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Coi `-1` là zero | Dashboard báo sai metric | Biểu diễn unavailable riêng |
| Coi collection time là pause time chính xác | Đánh giá sai latency | Dùng GC event/log cho pause |
| Chỉ đọc một collector tên cố định | Bỏ sót collector khác | Duyệt danh sách MXBean |
| Cộng count mọi collector rồi gọi là số chu kỳ GC | Aggregate sai semantics | Báo cáo từng bean, định nghĩa aggregate |
| Cộng time rồi gọi là total application pause | Có thể đếm sai hoạt động concurrent/overlap | Không diễn giải thành pause nếu chưa có cơ sở |
| So sánh giá trị tích lũy giữa hai JVM | Trộn hai bộ đếm khác process | Gắn process identity |
| Tính delta khi counter giảm | Tạo rate âm hoặc vô nghĩa | Rebaseline khi counter reset |
| Chia delta time cho delta count bằng zero | NaN/Infinity hoặc báo cáo sai | Chỉ tính average khi delta count > 0 |
| Dùng currentTimeMillis để đo interval | Clock adjustment làm méo duration | Dùng nanoTime |
| Giả định count là số object đã giải phóng | Sai ý nghĩa metric | Count chỉ là số collection được báo cáo |
| Poll quá dày | Tăng overhead và noise | Chọn cadence theo nhu cầu |
| Mở remote JMX không bảo vệ | Lộ thông tin quản trị JVM | Authentication, TLS và network restriction |

## 23. Bài tập thực hành

**Bài tập 1 — Liệt kê collector.** Gọi `ManagementFactory.getGarbageCollectorMXBeans()`, in tên, count, time và memory pool names. Chạy trên hai cấu hình JVM khác nhau và so sánh tên/số lượng bean.

**Bài tập 2 — Metric unavailable.** Thiết kế hàm xuất count/time xử lý riêng giá trị `-1`. Xác minh dashboard không biến unavailable thành zero.

**Bài tập 3 — Snapshot.** Tạo lớp snapshot có collector name, count, time và `System.nanoTime()`. Lấy hai snapshot cách nhau một khoảng và tính delta.

**Bài tập 4 — Rate.** Tính collections per minute từ delta count và elapsed monotonic time. Thử cửa sổ không có collection và cửa sổ có nhiều collection.

**Bài tập 5 — Average time.** Tính delta time/delta count khi count tăng. Xử lý riêng delta count bằng zero và collection time không khả dụng.

**Bài tập 6 — Counter reset.** Mô phỏng JVM restart hoặc counter giảm. Xác minh monitor rebaseline thay vì phát delta âm.

**Bài tập 7 — Nhiều collector.** Chạy JVM có nhiều GC MXBean. Hiển thị metric theo từng bean và giải thích vì sao không cộng máy móc thành total pause.

**Bài tập 8 — Remote monitoring.** Kết nối JMX từ monitor process tới JVM test được bảo vệ. Xác minh chỉ tài khoản monitor có quyền đọc MBean cần thiết.

**Bài tập 9 — Tương quan latency.** Tạo workload cấp phát object, lấy GC count/time cùng heap usage và latency. So sánh tín hiệu, tránh kết luận memory leak chỉ từ một metric.

## 24. Ghi nhớ

- `GarbageCollectorMXBean` cung cấp số lần và thời gian thu gom theo từng collector.
- `getCollectionCount()` là bộ đếm collection tích lũy; `-1` nghĩa là không xác định/không hỗ trợ.
- `getCollectionTime()` là thời gian thu gom tích lũy xấp xỉ, đơn vị millisecond; `-1` nghĩa là không có metric.
- Zero là giá trị hợp lệ và khác với unavailable.
- Dùng hai snapshot để tính delta; dùng `System.nanoTime()` để đo khoảng lấy mẫu.
- Chỉ tính rate khi counter hợp lệ, không giảm và thời gian lấy mẫu dương.
- Tính average reported collection time chỉ khi delta count lớn hơn zero và delta time hợp lệ.
- Tên, số lượng collector và memory pool phụ thuộc implementation; không hard-code tên cụ thể.
- Không cộng các collector rồi mặc định đó là số chu kỳ GC hoặc total application pause.
- Collection time không phải phép đo chính xác stop-the-world pause hay CPU time.
- Kết hợp MXBean với memory pool usage, GC log và latency để điều tra vấn đề.
- JMX Management API và GarbageCollectorMXBean có từ Java 5 và vẫn áp dụng trong Java hiện đại.

