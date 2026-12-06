# MemoryNotificationInfo và ngưỡng sử dụng bộ nhớ được hỗ trợ

## 1. Memory threshold notification dùng để làm gì?

JVM có thể phát notification khi mức sử dụng của một memory pool vượt qua ngưỡng đã cấu hình. Ứng dụng đăng ký listener trên MemoryMXBean, nhận notification và đọc dữ liệu chi tiết qua `MemoryNotificationInfo`.

Cơ chế này giúp ứng dụng hoặc hệ thống giám sát phản ứng sớm khi heap/pool tiến gần giới hạn, ví dụ ghi nhận cảnh báo, giảm tải, từ chối công việc mới hoặc thu thập diagnostic.

Notification chỉ là tín hiệu quan sát. Nó không tự giới hạn heap, không tự giải phóng object và không thay thế garbage collection. Ứng dụng vẫn cần thiết kế policy phản ứng và theo dõi metric định kỳ.

Các đoạn mã là snippet tập trung vào API đang giải thích. Khi ghép thành lớp hoàn chỉnh, thêm import tương ứng từ `java.lang.management.*`, `javax.management.*`, `javax.management.openmbean.CompositeData`, `java.util.*` và các package ứng dụng chứa hàm `report...`/`configure...`.

## 2. Vai trò của MemoryPoolMXBean và MemoryMXBean

Hai loại MXBean có vai trò khác nhau:

| MXBean | Trách nhiệm |
| --- | --- |
| `MemoryPoolMXBean` | Cung cấp usage của pool và cấu hình các threshold |
| `MemoryMXBean` | Phát memory notification cho JVM |
| `MemoryNotificationInfo` | Mô tả pool, usage và số lần threshold bị vượt tại notification |
| `NotificationEmitter` | API đăng ký và gỡ NotificationListener |

Threshold được đặt trên từng `MemoryPoolMXBean`. Notification được phát qua memory management notification emitter của JVM, thường lấy từ `ManagementFactory.getMemoryMXBean()`.

Không có một threshold duy nhất áp dụng cho toàn heap. Mỗi pool có khả năng hỗ trợ và ngưỡng riêng.

## 3. Hai loại threshold có semantics khác nhau

JMX định nghĩa hai loại memory threshold:

- Usage threshold: kiểm tra mức sử dụng hiện tại của memory pool.
- Collection usage threshold: kiểm tra mức sử dụng của pool sau một lần garbage collection phù hợp.

| Loại | Dữ liệu được kiểm tra | Thời điểm kiểm tra |
| --- | --- | --- |
| Usage threshold | `MemoryPoolMXBean.getUsage()` | Khi implementation cập nhật usage của pool |
| Collection usage threshold | `MemoryPoolMXBean.getCollectionUsage()` | Sau khi collection cập nhật usage sau GC |

Không phải pool nào cũng hỗ trợ cả hai loại. Phải gọi các hàm `is...ThresholdSupported()` trước khi cấu hình.

## 4. Usage threshold là ngưỡng theo mức sử dụng hiện tại

Usage threshold được đặt bằng `setUsageThreshold(long)`. Giá trị là số byte tuyệt đối, không phải phần trăm.

Khi usage của pool vượt ngưỡng, JVM có thể phát notification loại `MEMORY_THRESHOLD_EXCEEDED`. Pool cung cấp:

- `isUsageThresholdSupported()`: có hỗ trợ hay không.
- `getUsageThreshold()`: ngưỡng hiện tại.
- `setUsageThreshold(long)`: đặt ngưỡng.
- `getUsageThresholdCount()`: số lần usage threshold bị vượt theo pool.

Việc kiểm tra threshold phụ thuộc cách implementation cập nhật usage. Không coi notification là sự kiện cho từng lần cấp phát object hoặc đồng hồ đo chính xác theo từng byte.

## 5. Collection usage threshold là ngưỡng sau GC

Collection usage threshold dựa trên usage còn lại sau lần garbage collection gần nhất có liên quan đến pool. Nó hữu ích để nhận biết lượng bộ nhớ còn giữ lại sau GC vẫn cao.

Các API:

- `isCollectionUsageThresholdSupported()`.
- `getCollectionUsageThreshold()`.
- `setCollectionUsageThreshold(long)`.
- `getCollectionUsageThresholdCount()`.
- `getCollectionUsage()`.

Khi collection usage vượt ngưỡng, JVM có thể phát notification loại `MEMORY_COLLECTION_THRESHOLD_EXCEEDED`.

Ngưỡng này không được kiểm tra ở mỗi lần cấp phát. Nó phụ thuộc vào chu kỳ collection và pool hỗ trợ. Nếu GC không diễn ra, notification collection threshold có thể chưa xuất hiện dù mức sử dụng hiện tại đang cao.

## 6. Kiểm tra pool hỗ trợ threshold trước khi đặt

Không gọi setter một cách mù quáng. Một số pool không hỗ trợ usage threshold hoặc collection usage threshold; setter có thể ném `UnsupportedOperationException`.

~~~java
for (MemoryPoolMXBean pool :
        ManagementFactory.getMemoryPoolMXBeans()) {
    if (pool.isUsageThresholdSupported()) {
        System.out.println(
                pool.getName() + " supports usage threshold");
    }

    if (pool.isCollectionUsageThresholdSupported()) {
        System.out.println(
                pool.getName() + " supports collection threshold");
    }
}
~~~

Tên pool và khả năng hỗ trợ phụ thuộc JVM/collector. Không hard-code rằng một pool có tên cụ thể luôn tồn tại hoặc luôn hỗ trợ threshold.

## 7. Threshold dùng đơn vị byte và cần hợp lệ

Các setter nhận số byte. Giá trị threshold phải dương; giá trị không hợp lệ có thể gây `IllegalArgumentException`. Nếu pool không hỗ trợ loại threshold, setter có thể gây `UnsupportedOperationException`.

Khi maximum usage đã xác định, ngưỡng cần nằm trong giới hạn mà pool chấp nhận. `MemoryUsage.getMax()` có thể bằng `-1` khi không xác định; không tự đổi giá trị đó thành zero.

Ví dụ kiểm tra trước khi đặt:

~~~java
static void setUsageThresholdIfSupported(
        MemoryPoolMXBean pool, long thresholdBytes) {
    if (!pool.isUsageThresholdSupported()) {
        return;
    }
    if (thresholdBytes <= 0L) {
        throw new IllegalArgumentException("threshold must be positive");
    }

    MemoryUsage usage = pool.getUsage();
    long max = usage == null ? -1L : usage.getMax();
    if (max >= 0L && thresholdBytes > max) {
        throw new IllegalArgumentException(
                "threshold exceeds the pool maximum");
    }

    pool.setUsageThreshold(thresholdBytes);
}
~~~

Đây là helper kiểm tra các điều kiện phổ biến; provider vẫn là nơi xác định chính xác threshold nào được chấp nhận.

## 8. Chọn threshold từ max khi max đã biết

Một policy có thể đặt cảnh báo ở một tỷ lệ của maximum pool usage. Ví dụ 80% max:

~~~java
static long thresholdAtEightyPercent(MemoryPoolMXBean pool) {
    MemoryUsage usage = pool.getUsage();
    if (usage == null || usage.getMax() <= 0L) {
        return -1L; // Chưa đủ thông tin để tính threshold tự động.
    }

    long max = usage.getMax();
    return max - max / 5L;
}
~~~

Giá trị trả về là byte tuyệt đối để truyền cho setter. Nếu max không xác định hoặc không dương, hãy dùng ngưỡng cấu hình tường minh hoặc chỉ polling; không suy ra max từ committed.

Ngưỡng 80% chỉ là ví dụ. Chọn tỷ lệ dựa trên headroom, tốc độ cấp phát, thời gian phản ứng và đặc điểm workload. Không dùng một tỷ lệ chung cho mọi ứng dụng.

## 9. Cấu hình collection usage threshold

Collection usage threshold cũng là số byte tuyệt đối. Cần kiểm tra hỗ trợ trước, sau đó kiểm tra trạng thái pool và maximum nếu có:

~~~java
static void setCollectionThresholdIfSupported(
        MemoryPoolMXBean pool, long thresholdBytes) {
    if (!pool.isCollectionUsageThresholdSupported()) {
        return;
    }
    if (thresholdBytes <= 0L) {
        throw new IllegalArgumentException("threshold must be positive");
    }

    MemoryUsage usage = pool.getCollectionUsage();
    long max = usage == null ? -1L : usage.getMax();
    if (max >= 0L && thresholdBytes > max) {
        throw new IllegalArgumentException(
                "threshold exceeds the pool maximum");
    }

    pool.setCollectionUsageThreshold(thresholdBytes);
}
~~~

Một số pool có thể chưa có collection usage hữu ích cho tới khi GC cập nhật. Nếu usage null hoặc max chưa xác định, cần áp dụng cấu hình rõ ràng và xử lý lỗi provider thay vì giả định có số liệu.

## 10. Notification type được định danh bằng hằng số

`MemoryNotificationInfo` định nghĩa hai notification type:

| Hằng | Giá trị type | Ý nghĩa |
| --- | --- | --- |
| `MEMORY_THRESHOLD_EXCEEDED` | `java.management.memory.threshold.exceeded` | Usage threshold bị vượt |
| `MEMORY_COLLECTION_THRESHOLD_EXCEEDED` | `java.management.memory.collection.threshold.exceeded` | Collection usage threshold bị vượt |

Nên so sánh `Notification.getType()` với hằng số API thay vì tự gõ chuỗi type trong nhiều nơi. Hằng số giúp tránh lỗi chính tả và làm rõ loại sự kiện.

Một notification chỉ cho biết một threshold đã bị vượt tại một pool. Nó không có nghĩa toàn bộ JVM đã hết heap hoặc chắc chắn sắp crash.

## 11. MemoryNotificationInfo chứa dữ liệu gì?

`MemoryNotificationInfo` cung cấp ba trường chính:

- `getPoolName()`: tên memory pool phát sinh notification.
- `getUsage()`: MemoryUsage được ghi nhận tại thời điểm notification được tạo.
- `getCount()`: số lần threshold tương ứng đã bị vượt theo pool tại thời điểm đó.

Usage bao gồm các trường `init`, `used`, `committed` và `max`. Các trường có thể mang giá trị `-1` nếu không xác định theo hợp đồng MemoryUsage.

Không coi `getUsage()` là usage hiện tại tại thời điểm listener xử lý callback. Callback có thể được xử lý trễ; nếu cần snapshot hiện tại, đọc lại `MemoryPoolMXBean.getUsage()` hoặc `getCollectionUsage()` sau khi nhận notification.

## 12. Notification userData được đóng gói dưới dạng CompositeData

Notification phát ra có `userData` chứa biểu diễn Open MBean của MemoryNotificationInfo, thường là `CompositeData`.

Chuyển đổi bằng factory method:

~~~java
Object userData = notification.getUserData();
if (userData instanceof CompositeData) {
    MemoryNotificationInfo info =
            MemoryNotificationInfo.from((CompositeData) userData);
}
~~~

Kiểm tra kiểu trước khi cast. Nếu notification đến từ MBean server khác, provider hoặc phiên bản không tương thích, userData có thể không có shape như ứng dụng mong đợi. Xử lý lỗi chuyển đổi thay vì để listener chết ngoài dự kiến.

## 13. Đăng ký NotificationListener trên MemoryMXBean

MemoryMXBean phát notification qua NotificationEmitter của platform implementation. Có thể đăng ký listener như sau:

~~~java
MemoryMXBean memoryBean = ManagementFactory.getMemoryMXBean();
if (!(memoryBean instanceof NotificationEmitter)) {
    throw new IllegalStateException(
            "MemoryMXBean does not expose notifications");
}

NotificationEmitter emitter =
        (NotificationEmitter) memoryBean;

NotificationListener listener = new NotificationListener() {
    public void handleNotification(
            Notification notification, Object handback) {
        handleMemoryNotification(notification);
    }
};

emitter.addNotificationListener(listener, null, null);
~~~

Đăng ký trên platform MXBean của JVM hiện tại. Giữ lại reference của listener để có thể gỡ nó khi ứng dụng shutdown hoặc component ngừng hoạt động.

Nếu dùng JMX remote, đăng ký listener trên MBeanServerConnection theo cơ chế remote notification; cần cấu hình xác thực, TLS và quyền truy cập JMX phù hợp.

## 14. Xử lý notification và đọc MemoryNotificationInfo

Một handler nên lọc type, kiểm tra userData và chuyển thành dữ liệu ứng dụng:

~~~java
static void handleMemoryNotification(Notification notification) {
    String type = notification.getType();

    if (!MemoryNotificationInfo.MEMORY_THRESHOLD_EXCEEDED.equals(type)
            && !MemoryNotificationInfo
                    .MEMORY_COLLECTION_THRESHOLD_EXCEEDED.equals(type)) {
        return;
    }

    Object userData = notification.getUserData();
    if (!(userData instanceof CompositeData)) {
        reportMalformedMemoryNotification(type);
        return;
    }

    try {
        MemoryNotificationInfo info =
                MemoryNotificationInfo.from((CompositeData) userData);

        MemoryUsage usage = info.getUsage();
        reportThresholdEvent(
                type,
                info.getPoolName(),
                info.getCount(),
                usage.getUsed(),
                usage.getCommitted(),
                usage.getMax());
    } catch (IllegalArgumentException e) {
        reportMalformedMemoryNotification(type);
    }
}
~~~

Các hàm `report...` là điểm tích hợp của ứng dụng. Trong hệ thống thực tế, không log toàn bộ notification hoặc dữ liệu nhạy cảm; ghi nhận pool, loại threshold, count và usage cần thiết.

## 15. Đăng ký listener trước khi đặt threshold

Để giảm khả năng bỏ lỡ sự kiện lúc khởi tạo:

1. Lấy MemoryMXBean và đăng ký listener.
2. Duyệt MemoryPoolMXBean.
3. Kiểm tra loại threshold được hỗ trợ.
4. Đặt threshold.
5. Đọc usage hiện tại để tạo baseline ban đầu.

Nếu pool đã vượt ngưỡng trước khi listener được đăng ký, không nên giả định notification trước đó sẽ được phát lại. Snapshot ban đầu giúp phát hiện trạng thái đã vượt ngưỡng ngay khi monitor khởi động.

Ví dụ thứ tự:

~~~java
NotificationEmitter emitter =
        (NotificationEmitter) ManagementFactory.getMemoryMXBean();
emitter.addNotificationListener(listener, null, null);

for (MemoryPoolMXBean pool :
        ManagementFactory.getMemoryPoolMXBeans()) {
    if (pool.isUsageThresholdSupported()) {
        configurePoolThreshold(pool);
        MemoryUsage current = pool.getUsage();
        inspectInitialUsage(pool.getName(), current);
    }
}
~~~

Các helper cấu hình và kiểm tra baseline thuộc ứng dụng. Listener cần sẵn sàng trước khi thay đổi threshold để tránh khoảng thời gian không có người nhận sự kiện.

## 16. Threshold count và notification count

Có hai nơi để đọc số lần threshold bị vượt:

- `MemoryPoolMXBean.getUsageThresholdCount()` hoặc `getCollectionUsageThresholdCount()`.
- `MemoryNotificationInfo.getCount()` trong payload notification.

Các count này gắn với pool và loại threshold tương ứng. Chúng hữu ích để đối chiếu xem monitor có bỏ lỡ notification hay không.

Count không phải số object được thu gom và cũng không phải số lần GC tổng quát. Một pool có thể có usage threshold count khác collection usage threshold count. Nếu loại threshold không được hỗ trợ hoặc implementation không cung cấp counter, getter có thể trả `-1`; kiểm tra capability và biểu diễn unavailable riêng.

Nếu count trả giá trị không khả dụng theo implementation, biểu diễn missing/unknown. Không đổi thành zero.

## 17. Threshold crossing và hysteresis

Notification threshold là sự kiện khi usage vượt ngưỡng, không phải polling callback cho mọi lần đọc khi usage đang cao. Khi usage vẫn nằm trên ngưỡng, không nên kỳ vọng một notification mới cho mỗi lần cấp phát hoặc mỗi lần monitor poll.

Khi usage giảm xuống dưới threshold rồi vượt lại, pool có thể ghi nhận một lần vượt mới. Vì vậy, hệ thống cảnh báo cần hiểu semantics crossing và tránh gửi cảnh báo lặp theo mỗi snapshot.

Có thể dùng hysteresis ở tầng ứng dụng: đặt ngưỡng cảnh báo cao, ngưỡng phục hồi thấp hơn và chỉ đánh dấu healthy khi usage giảm đủ thấp trong một khoảng ổn định. Hysteresis giúp tránh alert chập chờn khi usage dao động sát ngưỡng.

Notification có thể được xử lý sau thời điểm phát. `MemoryNotificationInfo.getUsage()` là snapshot gắn với sự kiện; nếu callback cần quyết định dựa trên trạng thái hiện tại, đọc lại usage từ pool thay vì coi payload là phép đo mới nhất.

## 18. Usage threshold và collection threshold bổ sung cho nhau

Hai threshold trả lời hai câu hỏi khác nhau:

- Usage threshold: pool đang dùng nhiều bộ nhớ đến mức nào?
- Collection usage threshold: sau GC, lượng bộ nhớ còn giữ lại có vẫn cao không?

Một usage threshold bị vượt có thể do allocation burst tạm thời. Nếu collection usage sau GC thấp, áp lực có thể đã giảm. Nếu collection usage vẫn cao và tiếp tục tăng qua nhiều chu kỳ, cần điều tra object retention, cache không giới hạn hoặc memory leak.

Không kết luận memory leak từ một notification. Đối chiếu với xu hướng heap/pool usage, GC log, allocation profile và workload.

## 19. Threshold không thay thế polling

Notification giúp phản ứng khi crossing xảy ra; polling giúp quan sát trạng thái hiện tại và xu hướng liên tục.

Một monitor tốt thường kết hợp:

- Notification để kích hoạt cảnh báo hoặc thu thập diagnostic.
- Polling định kỳ để xây dựng time series.
- Threshold count để phát hiện chênh lệch giữa số lần crossing và sự kiện đã nhận.
- GC log/JFR hoặc công cụ tương đương để điều tra chi tiết khi cần.

Notification listener có thể chưa được đăng ký, component có thể restart hoặc quá trình gửi/nhận có thể bị gián đoạn. Không dùng notification như một event store bền vững.

## 20. Listener phải nhẹ và không block

Không thực hiện công việc nặng trong `handleNotification`:

- Không gọi hệ thống alert từ xa đồng bộ.
- Không ghi file lớn hoặc tạo heap dump ngay trong callback.
- Không chạy truy vấn database kéo dài.
- Không giữ lock ứng dụng lâu.
- Không thực hiện GC thủ công để phản ứng với mọi threshold event.

Nên trích xuất dữ liệu cần thiết rồi chuyển sang queue có giới hạn hoặc executor chuyên dụng. Nếu queue đầy, có policy rõ như gộp event theo pool, tăng dropped-event counter hoặc phát cảnh báo nội bộ; không dùng queue không giới hạn làm tăng áp lực heap.

## 21. Cleanup listener và vòng đời component

Khi monitor dừng, gỡ listener để tránh giữ reference tới component đã shutdown:

~~~java
try {
    emitter.removeNotificationListener(listener);
} catch (ListenerNotFoundException e) {
    // Listener đã được gỡ hoặc không còn đăng ký.
}
~~~

Nếu component được khởi động/dừng nhiều lần, quản lý trạng thái registration để không đăng ký trùng listener. Đóng executor/queue mà listener đã gửi công việc vào theo đúng thứ tự shutdown.

Không gọi remove với một listener object khác instance đã đăng ký; lưu lại đúng reference dùng khi add.

## 22. Chọn ngưỡng theo workload và headroom

Threshold là cấu hình vận hành, không phải hằng số chung cho mọi JVM. Cần cân nhắc:

- Pool nào đang được theo dõi và có hỗ trợ threshold không.
- Maximum usage có xác định hay không.
- Allocation rate và thời gian phản ứng của ứng dụng.
- Thời gian cần để scale out, giảm tải hoặc từ chối request.
- Dung lượng headroom để ứng dụng hoàn thành xử lý hiện tại.
- Khác biệt giữa usage hiện tại và usage sau GC.
- Tác động của alert noise khi workload dao động.

Không đặt ngưỡng quá sát maximum nếu ứng dụng cần thời gian phản ứng. Cũng không đặt quá thấp khiến cảnh báo liên tục nhưng không có hành động hữu ích.

## 23. Những lỗi thường gặp

| Sai lầm | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Đặt threshold trên MemoryMXBean | Dùng sai API | Đặt trên từng MemoryPoolMXBean |
| Không kiểm tra support | Setter có thể ném UnsupportedOperationException | Gọi is...ThresholdSupported trước |
| Nhầm usage threshold với collection threshold | Diễn giải sai thời điểm và ý nghĩa | Tách usage hiện tại và usage sau GC |
| Dùng phần trăm trực tiếp cho setter | Sai đơn vị | Chuyển policy thành byte tuyệt đối |
| Coi max = -1 là zero | Tính threshold sai | Xử lý unknown riêng |
| Coi notification là một sự kiện cho mỗi allocation | Alert sai và quá nhiều | Hiểu semantics threshold crossing |
| Bỏ qua userData CompositeData | ClassCastException | Kiểm tra kiểu và dùng MemoryNotificationInfo.from |
| Đăng ký listener sau khi đặt threshold | Có thể bỏ lỡ trạng thái crossing ban đầu | Đăng ký trước và đọc initial snapshot |
| Coi notification usage là usage hiện tại | Dữ liệu có thể đã cũ khi callback chạy | Đọc lại pool usage nếu cần trạng thái mới |
| Block trong listener | Tăng độ trễ xử lý notification | Đưa công việc sang queue/executor giới hạn |
| Dùng queue không giới hạn | Tạo áp lực heap mới | Bounded queue và policy khi đầy |
| Không gỡ listener | Rò rỉ reference và component | removeNotificationListener khi shutdown |
| Kết luận memory leak từ một event | Chẩn đoán sai | Đối chiếu xu hướng sau GC và allocation |

## 24. Bài tập thực hành

**Bài tập 1 — Liệt kê threshold support.** Duyệt tất cả MemoryPoolMXBean và in usage/collection threshold support, usage hiện tại, max và threshold count.

**Bài tập 2 — Đặt usage threshold.** Chọn pool hỗ trợ, đặt threshold theo byte và xác minh getter trả lại giá trị cấu hình.

**Bài tập 3 — Đặt collection threshold.** Chọn pool hỗ trợ collection usage threshold, tạo workload test và quan sát usage sau GC.

**Bài tập 4 — Nhận notification.** Đăng ký NotificationListener trên MemoryMXBean, lọc hai notification type và chuyển userData từ CompositeData thành MemoryNotificationInfo.

**Bài tập 5 — Kiểm tra payload.** In poolName, count, used, committed và max. So sánh usage trong payload với usage đọc lại sau callback.

**Bài tập 6 — Startup race.** Đăng ký listener trước khi đặt threshold. Khởi động monitor khi usage đã cao và xác minh initial snapshot phát hiện trạng thái hiện tại.

**Bài tập 7 — Hysteresis.** Tạo workload làm usage dao động quanh ngưỡng. Thiết kế cảnh báo và phục hồi với hai mức threshold ứng dụng.

**Bài tập 8 — Listener backpressure.** Chuyển event sang bounded queue. Mô phỏng queue đầy và xác minh hệ thống ghi nhận dropped/coalesced event mà không tăng heap vô hạn.

**Bài tập 9 — Cleanup.** Khởi động/dừng monitor nhiều lần. Xác minh listener không đăng ký trùng và được remove đúng instance.

**Bài tập 10 — Chẩn đoán retention.** So sánh usage threshold với collection usage threshold qua nhiều GC cycle. Chỉ kết luận retention bất thường khi xu hướng và profile hỗ trợ nhận định.

## 25. Ghi nhớ

- Threshold được cấu hình trên MemoryPoolMXBean; MemoryMXBean phát notification.
- Usage threshold theo mức sử dụng hiện tại; collection usage threshold theo mức còn lại sau GC.
- Không phải memory pool nào cũng hỗ trợ cả hai loại; luôn kiểm tra isUsageThresholdSupported và isCollectionUsageThresholdSupported.
- Threshold là số byte tuyệt đối và phải hợp lệ với pool; max có thể không xác định.
- MemoryNotificationInfo chứa poolName, MemoryUsage và count; notification userData thường là CompositeData.
- Phân biệt MEMORY_THRESHOLD_EXCEEDED và MEMORY_COLLECTION_THRESHOLD_EXCEEDED.
- Đăng ký listener trước khi đặt threshold và đọc initial snapshot để phát hiện trạng thái đã vượt ngưỡng.
- Threshold notification phản ánh crossing, không phải event cho từng allocation hoặc mỗi lần poll.
- Listener phải nhẹ; chuyển công việc nặng sang bounded queue/executor.
- Notification không thay thế polling, GC logs hoặc JFR; kết hợp các nguồn để điều tra memory pressure.
- Gỡ listener khi component shutdown và quản lý đúng vòng đời executor/queue.
- JMX MemoryMXBean, MemoryPoolMXBean và MemoryNotificationInfo thuộc Management API từ Java 5 và vẫn áp dụng trong Java hiện đại.

