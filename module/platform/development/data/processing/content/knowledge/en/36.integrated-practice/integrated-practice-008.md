# Xử lý sự kiện sai thứ tự trong cửa sổ thời gian

Trong chương **Thực hành tổng hợp** của module **DATA_PROCESSING**, ta kết nối kiến thức Java Collections và Stream API với pipeline chuẩn hóa, lọc, biến đổi, gom nhóm, join và tổng hợp. Khác với một danh sách hữu hạn đã sắp xếp, sự kiện streaming có thể đến **không đúng thứ tự thời gian xảy ra**. Một thanh toán lúc 10:02 có thể được hệ thống nhận sau thanh toán lúc 10:06 vì mạng chậm, hàng đợi có backlog, worker retry hoặc dữ liệu đến từ nhiều nguồn.

Nếu tính doanh thu theo cửa sổ 5 phút bằng cách nhìn thời gian nhận, một giao dịch thuộc khoảng 10:00–10:05 có thể bị cộng nhầm sang khoảng 10:05–10:10. Nếu đóng cửa sổ ngay khi thấy sự kiện có timestamp lớn hơn 10:05, hệ thống có thể loại mất các sự kiện đến chậm. Ngược lại, nếu không bao giờ đóng cửa sổ, trạng thái cần giữ sẽ tăng mãi.

Bài thực hành này xây dựng một bộ xử lý **event-time tumbling window** trong Java 17, mô phỏng **watermark**, **độ trễ cho phép**, **khử sự kiện lặp**, **sự kiện quá muộn**, **chốt kết quả** và **đối soát**. Sau đó, ta phân tích cách chuyển thiết kế sang streaming engine, batch và xử lý phân tán có checkpoint, backpressure và sink bền vững.

**Kết quả học tập:**

- Giải thích sự khác nhau giữa *event time*, *processing time*, thời điểm nhận và thứ tự quan sát.
- Xác định cửa sổ thời gian nửa mở `[start, end)`, watermark và chính sách late event.
- Xử lý sự kiện sai thứ tự mà không đóng nhầm cửa sổ hoặc cộng trùng khi replay.
- Tạo ví dụ Java 17 chạy độc lập, có tập đầu vào và đáp án kiểm chứng rõ ràng.
- Lựa chọn chính sách cuối cùng: chờ để phát một kết quả ổn định, phát kết quả tạm rồi cập nhật, hoặc chuyển sự kiện quá muộn sang nhánh riêng.
- Nhận diện ảnh hưởng của nhiều partition, dữ liệu tham chiếu thay đổi, giới hạn bộ nhớ, lỗi và checkpoint đến kết quả tổng hợp.

## 1. Bối cảnh thực hành và hợp đồng dữ liệu

Giả sử hệ thống nhận sự kiện thanh toán. Mỗi sự kiện có:

| Trường | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| `eventId` | Định danh duy nhất của sự kiện trong phạm vi nguồn đang xét | `P-004` |
| `region` | Nhóm dùng để tổng hợp doanh thu | `HN`, `HCM` |
| `eventTime` | Thời điểm thanh toán **thật sự xảy ra**, biểu diễn bằng UTC `Instant` | `2026-11-28T10:02:00Z` |
| `amountVnd` | Giá trị tiền theo đơn vị VND, không âm | `30000` |
| `arrivalOrder` | Thứ tự sự kiện được hệ thống quan sát trong bài thử | 4 |

Trong ví dụ, `eventId` là duy nhất trong một luồng dữ liệu đơn tenant. Ở hệ thống nhiều tenant, cần dùng khóa đầy đủ như `(tenantId, eventId)` để tránh coi sự kiện của hai tổ chức khác nhau là một.

**Quy tắc nghiệp vụ:** Chỉ cộng mỗi sự kiện thanh toán hợp lệ **một lần**, nhóm theo `region` và **cửa sổ 5 phút dựa trên event time**. Với tiền VND nguyên, dùng `long` kết hợp `Math.addExact` để phát hiện tràn; khi có tỷ giá hoặc tiền thập phân, dùng `BigDecimal` với quy tắc làm tròn rõ ràng.

Phạm vi bài tập:

- Cửa sổ *tumbling*: mỗi sự kiện thuộc **đúng một** cửa sổ 5 phút.
- Watermark minh họa bằng `maxEventTimeSeen - 2 phút`.
- Chấp nhận cập nhật cửa sổ đến khi watermark **đạt** `windowEnd + 2 phút`.
- Chỉ **phát kết quả cuối** khi cửa sổ đóng; không phát sớm rồi sửa trong phiên bản Java minh họa.
- Event trùng ID và payload được bỏ qua; event có cùng ID nhưng nội dung xung đột bị báo lỗi.
- Event của cửa sổ đã đóng được ghi nhận là **quá muộn** và không thay đổi kết quả đã công bố.

Những quy tắc này là **hợp đồng cụ thể của bài thực hành**. Các streaming engine có thể dùng mốc watermark/timer, grace period và cách xử lý sự kiện ở biên khác nhau; cần kiểm tra chính xác ngữ nghĩa của engine được sử dụng.

## 2. Event time, processing time và arrival time

Ba thời điểm thường bị nhầm lẫn:

1. **Event time:** Thời gian sự kiện xảy ra tại nguồn, ví dụ khách hàng thực hiện thanh toán lúc 10:02.
2. **Ingestion/arrival time:** Khi broker hoặc ứng dụng nhận được sự kiện, có thể muộn hơn do mạng, retry hoặc đồng bộ offline.
3. **Processing time:** Khi worker thực sự xử lý sự kiện; nếu queue dài, thời điểm này còn muộn hơn.

Ví dụ:

```text
Event A: xảy ra 10:01 → nhận 10:01:10 → xử lý 10:01:15
Event B: xảy ra 10:06 → nhận 10:06:02 → xử lý 10:06:20
Event C: xảy ra 10:02 → nhận 10:06:30 → xử lý 10:06:40

Thứ tự xử lý: A → B → C
Thứ tự event time: A → C → B
```

Nếu pipeline nhóm theo processing time, C có thể rơi vào cửa sổ khác với thời điểm nó thực sự xảy ra. Đối với doanh thu theo thời điểm giao dịch, ta phải dùng event time; đối với số request mà server **xử lý** trong 5 phút, processing time có thể là lựa chọn có chủ đích.

**Event time cũng cần được tin cậy:** timestamp từ thiết bị khách hàng có thể bị lệch đồng hồ, sửa đổi hoặc thiếu múi giờ. Một hệ thống thực tế cần kiểm tra timestamp không quá xa quá khứ/tương lai, định nghĩa nguồn thời gian đáng tin và có chính sách xử lý dữ liệu không hợp lệ.

## 3. Cửa sổ 5 phút có biên nửa mở

Với cửa sổ tumbling 5 phút, các khoảng thời gian ở UTC là:

```text
10:00:00Z ├──────────── [10:00, 10:05) ────────────┤ 10:05:00Z
10:05:00Z ├──────────── [10:05, 10:10) ────────────┤ 10:10:00Z
10:10:00Z ├──────────── [10:10, 10:15) ────────────┤ 10:15:00Z
```

Ký hiệu `[start, end)` nghĩa là **bao gồm mốc đầu và không bao gồm mốc cuối**:

- Event tại `10:04:59.999Z` thuộc cửa sổ `[10:00, 10:05)`.
- Event đúng `10:05:00Z` thuộc cửa sổ `[10:05, 10:10)`.
- Event đúng `10:10:00Z` thuộc cửa sổ `[10:10, 10:15)`.

Với timestamp tính bằng mili giây và `windowSize = 300000 ms`, có thể tính:

\[
\text{windowStartMs}
= \left\lfloor \frac{\text{eventEpochMs}}{300000}\right\rfloor
\cdot 300000
\]

Sử dụng `Math.floorDiv` thay vì chia nguyên cắt về 0 nếu cần hỗ trợ thời điểm trước epoch 1970. Trong ví dụ, các sự kiện đều ở ngày 28/11/2026 và có độ chính xác đến giây.

### Khi nào dùng sliding hoặc session window?

| Kiểu | Ví dụ | Ý nghĩa và lưu ý |
| --- | --- | --- |
| **Tumbling** | 10:00–10:05, 10:05–10:10 | Một event thuộc một cửa sổ, dễ đối soát tổng |
| **Sliding/hopping** | Cửa sổ dài 5 phút, trượt mỗi 1 phút | Một event có thể thuộc nhiều cửa sổ; không cộng tổng các cửa sổ như tổng giao dịch độc nhất |
| **Session** | Phiên kết thúc sau 10 phút không hoạt động | Sự kiện đến muộn có thể nối hai session trước đó, đòi hỏi cập nhật hoặc gộp state |

Ta dùng tumbling để tập trung vào xử lý sai thứ tự. Với window khác, ranh giới đóng và phép đối soát có thể phức tạp hơn.

## 4. Watermark và độ trễ cho phép là hai khái niệm khác nhau

**Watermark** là ước lượng tiến độ của **event time**: hệ thống cho rằng phần lớn dữ liệu có timestamp đến trước mốc đó đã được quan sát. Watermark không phải bằng chứng không bao giờ có sự kiện cũ nữa; sự kiện trễ hơn giả định vẫn có thể xuất hiện.

Trong mô phỏng đơn luồng:

\[
W = \max(\text{eventTime đã thấy}) - \text{outOfOrderBound}
\]

Chọn `outOfOrderBound = 2 phút`. Khi timestamp mới nhất là `10:06`, watermark là `10:04`. Một event lúc `10:02` nhận sau đó là **cũ hơn watermark**, nhưng chưa chắc đã quá muộn để nhận vào một cửa sổ.

**Allowed lateness** ở bài này là thời gian giữ cửa sổ thêm sau mốc kết thúc. Chọn `allowedLateness = 2 phút`, nên cửa sổ `[10:00, 10:05)` được chốt khi:

\[
W \geq \text{10:05} + \text{2 phút} = \text{10:07}
\]

Vì vậy:

- Watermark `10:04`: sự kiện `10:02` **vẫn được nhận** vào `[10:00, 10:05)`.
- Watermark `10:06:59`: một sự kiện `10:03` vẫn có thể được nhận theo chính sách bài này.
- Watermark `10:07` trở đi: cửa sổ `[10:00, 10:05)` **đã đóng**, event mới thuộc cửa sổ đó chuyển vào nhánh quá muộn.

Đừng đánh đồng “`eventTime < watermark`” với “phải loại event”. Trong mô hình có allowed lateness, một event có thể đến sau watermark nhưng vẫn sửa trạng thái của cửa sổ **chưa hết hạn**. Mặt khác, watermark/allowed lateness không phải hai cách cộng thời gian chờ vào processing time; chúng điều khiển **ngữ nghĩa tiến độ event time và vòng đời state**.

```mermaid
flowchart TD
    A["Nhận sự kiện"] --> B["Xác thực và kiểm tra định dạng"]
    B --> C{"Event ID đã xử lý?"}
    C -->|Có, cùng nội dung| D["Bỏ bản sao / tăng duplicateCount"]
    C -->|Có, nội dung xung đột| X["Báo lỗi dữ liệu"]
    C -->|Chưa| E["Tính cửa sổ theo event time"]
    E --> F{"Watermark đã vượt hạn đóng cửa sổ?"}
    F -->|Có| G["Too late / quarantine"]
    F -->|Chưa| H["Cập nhật count + sum theo key"]
    H --> I["Cập nhật max event time và watermark"]
    I --> J["Chốt các cửa sổ đã đủ điều kiện"]
```

**Thứ tự trong ví dụ:** Kiểm tra trạng thái cửa sổ bằng watermark **trước khi nhận event hiện tại**, sau đó cập nhật watermark nếu timestamp của event là mốc mới nhất. Điều này được thực hiện rõ trong chương trình Java ở dưới.

## 5. Dữ liệu thử: cố ý đảo thứ tự và gửi trùng

Chúng ta nhận chín lần gửi theo đúng thứ tự bên dưới. Cột thời gian là **event time UTC**, không phải thời gian nhận:

| Lượt đến | Event ID | Event time | Region | VND | Mục đích thử |
| ---: | --- | --- | --- | ---: | --- |
| 1 | P-001 | 10:01 | HN | 100 | Bản ghi đầu tiên |
| 2 | P-002 | 10:04 | HN | 50 | Cùng cửa sổ 10:00 |
| 3 | P-003 | 10:06 | HCM | 20 | Đẩy watermark lên 10:04 |
| 4 | P-004 | 10:02 | HN | 30 | Sai thứ tự, **vẫn được nhận** |
| 5 | P-002 | 10:04 | HN | 50 | Bản sao đúng nội dung, phải bỏ qua |
| 6 | P-005 | 10:10 | HN | 10 | Watermark lên 10:08, đóng cửa sổ 10:00 |
| 7 | P-006 | 10:03 | HN | 60 | Quá muộn, không được cộng vào cửa sổ đã đóng |
| 8 | P-007 | 10:07 | HCM | 40 | Cũ hơn watermark 10:08 nhưng cửa sổ 10:05 còn mở |
| 9 | P-008 | 10:15 | HN | 5 | Watermark lên 10:13, đóng cửa sổ 10:05 |

Mốc watermark sau mỗi lượt đến:

| Lượt đến | `maxSeenEventTime` | Watermark | Trạng thái cần chú ý |
| ---: | --- | --- | --- |
| 1 | 10:01 | 09:59 | Cửa sổ 10:00 đang mở |
| 2 | 10:04 | 10:02 | Cửa sổ 10:00 đang mở |
| 3 | 10:06 | 10:04 | Cửa sổ 10:00 đang mở |
| 4 | 10:06 | 10:04 | P-004 được nhận |
| 5 | 10:06 | 10:04 | P-002 trùng, không cộng thêm |
| 6 | 10:10 | 10:08 | Chốt `[10:00,10:05)` |
| 7 | 10:10 | 10:08 | P-006 bị đưa vào nhánh late |
| 8 | 10:10 | 10:08 | P-007 được nhận vào cửa sổ 10:05 |
| 9 | 10:15 | 10:13 | Chốt `[10:05,10:10)` |

**Đáp án cuối cùng** sau khi nguồn hữu hạn được đánh dấu hoàn tất:

| Window UTC | Region | Event được giữ | Count | Sum VND |
| --- | --- | --- | ---: | ---: |
| `[10:00,10:05)` | HN | P-001, P-002, P-004 | 3 | 180 |
| `[10:05,10:10)` | HCM | P-003, P-007 | 2 | 60 |
| `[10:10,10:15)` | HN | P-005 | 1 | 10 |
| `[10:15,10:20)` | HN | P-008 | 1 | 5 |
| **Tổng** | — | — | **7** | **255** |

Số lượt gửi **9 = 7 được nhận + 1 bản sao + 1 quá muộn**. Đây là bất biến đếm lần gửi của tập thử; nếu có sự kiện lỗi định dạng, cần thêm nhánh reject tương ứng. Tổng **255 VND** là tổng chỉ của những sự kiện được phép đóng góp; khoản 60 VND quá muộn không được âm thầm cộng vào báo cáo đã công bố.

## 6. Java 17 chạy độc lập: tumbling window với watermark

Chương trình sau sử dụng **chỉ Java standard library**, không cần Kafka, Flink hay thư viện ngoài. Nó cố tình giới hạn mô hình vào **một luồng quan sát và một tiến trình** để nhìn rõ logic của watermark trước khi triển khai checkpoint/partition phức tạp.

Các thành phần:

1. `Payment` chứa ID, vùng, event time và số tiền.
2. `WindowKey` chứa thời điểm bắt đầu cửa sổ và vùng.
3. `WindowState` giữ `count` và `sum`, cập nhật bằng `Math.addExact`.
4. `Processor` theo dõi mốc event time lớn nhất, watermark, ID đã thấy, cửa sổ đang mở và bản ghi quá muộn.
5. Khi watermark đạt `windowEnd + allowedLateness`, processor **phát kết quả cuối và xóa window state**.
6. `finishBoundedInput()` chỉ dùng khi biết chắc tập đầu vào **hữu hạn đã kết thúc**; streaming vô hạn không được tự flush tất cả cửa sổ chỉ vì tạm thời không có sự kiện.

### Mã nguồn

Lưu thành `OutOfOrderWindowDemo.java` và chạy bằng JDK 17:

```text
javac OutOfOrderWindowDemo.java
java OutOfOrderWindowDemo
```

```java
import java.time.Duration;
import java.time.Instant;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashMap;
import java.util.Iterator;
import java.util.List;
import java.util.Map;
import java.util.Objects;

public class OutOfOrderWindowDemo {

    record Payment(
        String eventId, String region, Instant eventTime, long amountVnd
    ) {}

    record WindowKey(long startEpochMillis, String region) {}

    record Report(
        Instant windowStart, Instant windowEnd,
        String region, long eventCount, long totalVnd
    ) {}

    static final class WindowState {
        private long count;
        private long sum;

        void add(Payment event) {
            // Tính cả hai phép cộng trước khi cập nhật state,
            // để overflow không để lại state cập nhật dở.
            long nextCount = Math.addExact(count, 1L);
            long nextSum = Math.addExact(sum, event.amountVnd());
            count = nextCount;
            sum = nextSum;
        }
    }

    static final class Processor {
        private static final long WINDOW_MS =
            Duration.ofMinutes(5).toMillis();
        private static final long OUT_OF_ORDER_MS =
            Duration.ofMinutes(2).toMillis();
        private static final long ALLOWED_LATENESS_MS =
            Duration.ofMinutes(2).toMillis();

        private final Map<WindowKey, WindowState> openWindows =
            new HashMap<>();
        private final Map<String, Payment> seenByEventId =
            new HashMap<>();
        private final List<Payment> tooLateEvents =
            new ArrayList<>();
        private final List<Report> emitted =
            new ArrayList<>();

        private long maxSeenEventMs = Long.MIN_VALUE;
        private long watermarkMs = Long.MIN_VALUE;
        private long acceptedCount;
        private long duplicateCount;
        private long tooLateCount;
        private boolean finished;

        void onEvent(Payment event) {
            if (finished) {
                throw new IllegalStateException(
                    "Nguồn hữu hạn đã được kết thúc"
                );
            }
            validate(event);

            // Demo: dedup toàn nguồn theo eventId.
            // Với nguồn vô hạn cần TTL/dedup store bền vững.
            Payment previous = seenByEventId.get(event.eventId());
            if (previous != null) {
                if (!previous.equals(event)) {
                    throw new IllegalArgumentException(
                        "Cùng eventId nhưng payload khác: " + event.eventId()
                    );
                }
                duplicateCount++;
                return;
            }

            long eventMs = event.eventTime().toEpochMilli();
            long startMs = Math.multiplyExact(
                Math.floorDiv(eventMs, WINDOW_MS), WINDOW_MS
            );
            long deadlineMs = Math.addExact(
                startMs, WINDOW_MS + ALLOWED_LATENESS_MS
            );

            // Cửa sổ đã chốt thì không sửa kết quả đã phát.
            if (watermarkMs >= deadlineMs) {
                tooLateCount++;
                tooLateEvents.add(event);
                return;
            }

            WindowKey key = new WindowKey(startMs, event.region());
            WindowState state = openWindows.computeIfAbsent(
                key, unused -> new WindowState()
            );
            state.add(event);
            seenByEventId.put(event.eventId(), event);
            acceptedCount++;

            if (eventMs > maxSeenEventMs) {
                maxSeenEventMs = eventMs;
                watermarkMs = Math.subtractExact(
                    maxSeenEventMs, OUT_OF_ORDER_MS
                );
                closeReadyWindows();
            }
        }

        private void closeReadyWindows() {
            Iterator<Map.Entry<WindowKey, WindowState>> iterator =
                openWindows.entrySet().iterator();

            while (iterator.hasNext()) {
                Map.Entry<WindowKey, WindowState> entry =
                    iterator.next();
                WindowKey key = entry.getKey();
                long deadlineMs = Math.addExact(
                    key.startEpochMillis(),
                    WINDOW_MS + ALLOWED_LATENESS_MS
                );
                if (watermarkMs >= deadlineMs) {
                    emitFinal(key, entry.getValue());
                    iterator.remove();
                }
            }
        }

        private void emitFinal(WindowKey key, WindowState state) {
            long endMs = Math.addExact(
                key.startEpochMillis(), WINDOW_MS
            );
            emitted.add(new Report(
                Instant.ofEpochMilli(key.startEpochMillis()),
                Instant.ofEpochMilli(endMs),
                key.region(), state.count, state.sum
            ));
        }

        // Chỉ áp dụng khi mọi input của nguồn hữu hạn đã được đọc.
        void finishBoundedInput() {
            if (finished) {
                return;
            }
            for (Map.Entry<WindowKey, WindowState> entry
                    : openWindows.entrySet()) {
                emitFinal(entry.getKey(), entry.getValue());
            }
            openWindows.clear();
            finished = true;
        }

        List<Report> reports() {
            return emitted.stream()
                .sorted(Comparator
                    .comparing(Report::windowStart)
                    .thenComparing(Report::region))
                .toList();
        }

        List<Payment> lateEvents() {
            return List.copyOf(tooLateEvents);
        }

        long acceptedCount() { return acceptedCount; }
        long duplicateCount() { return duplicateCount; }
        long tooLateCount() { return tooLateCount; }
        long watermarkMillis() { return watermarkMs; }

        private static void validate(Payment event) {
            Objects.requireNonNull(event, "event");
            if (event.eventId() == null || event.eventId().isBlank()
                    || event.region() == null || event.region().isBlank()
                    || event.eventTime() == null
                    || event.amountVnd() < 0L) {
                throw new IllegalArgumentException("Event không hợp lệ");
            }
        }
    }

    static Instant instant(String time) {
        return Instant.parse("2026-11-28T" + time + ":00Z");
    }

    static void check(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    public static void main(String[] args) {
        Payment duplicateOfP2 =
            new Payment("P-002", "HN", instant("10:04"), 50);

        List<Payment> arrivals = List.of(
            new Payment("P-001", "HN",  instant("10:01"), 100),
            duplicateOfP2,
            new Payment("P-003", "HCM", instant("10:06"), 20),
            new Payment("P-004", "HN",  instant("10:02"), 30),
            duplicateOfP2, // Cùng event ID và cùng payload.
            new Payment("P-005", "HN",  instant("10:10"), 10),
            new Payment("P-006", "HN",  instant("10:03"), 60),
            new Payment("P-007", "HCM", instant("10:07"), 40),
            new Payment("P-008", "HN",  instant("10:15"), 5)
        );

        Processor processor = new Processor();
        for (Payment event : arrivals) {
            processor.onEvent(event);
        }

        // Chưa gọi finish: watermark 10:13 đã đóng 2 cửa sổ.
        check(processor.reports().size() == 2,
            "Sai số cửa sổ được đóng theo watermark");
        check(processor.watermarkMillis()
                == instant("10:13").toEpochMilli(),
            "Sai mốc watermark");

        processor.finishBoundedInput();

        List<Report> expected = List.of(
            new Report(instant("10:00"), instant("10:05"),
                       "HN", 3, 180),
            new Report(instant("10:05"), instant("10:10"),
                       "HCM", 2, 60),
            new Report(instant("10:10"), instant("10:15"),
                       "HN", 1, 10),
            new Report(instant("10:15"), instant("10:20"),
                       "HN", 1, 5)
        );

        check(processor.reports().equals(expected),
            "Kết quả window khác đáp án");
        check(processor.acceptedCount() == 7,
            "Sai số event được nhận");
        check(processor.duplicateCount() == 1,
            "Không bắt đúng bản sao");
        check(processor.tooLateCount() == 1,
            "Không bắt đúng event quá muộn");
        check(processor.lateEvents().get(0).eventId().equals("P-006"),
            "Sai event được đưa vào nhánh late");
        check(arrivals.size()
                == processor.acceptedCount()
                 + processor.duplicateCount()
                 + processor.tooLateCount(),
            "Số lượt đến không được phân loại đầy đủ");

        long resultCount = processor.reports().stream()
            .mapToLong(Report::eventCount).sum();
        long resultAmount = processor.reports().stream()
            .mapToLong(Report::totalVnd).sum();
        check(resultCount == 7 && resultAmount == 255,
            "Sai tổng sau aggregate");

        System.out.println("PASS: 4 cửa sổ, 7 event, 255 VND");
        System.out.println("PASS: 1 duplicate, 1 too-late");
        processor.reports().forEach(System.out::println);
    }
}
```

### Kết quả kỳ vọng

Hai dòng xác nhận đầu tiên:

```text
PASS: 4 cửa sổ, 7 event, 255 VND
PASS: 1 duplicate, 1 too-late
```

Sau đó chương trình in bốn `Report` theo thời điểm bắt đầu, rồi theo vùng. Các giá trị cần khớp bảng đáp án ở mục 5.

**Những quyết định cố ý trong bản demo:**

- Watermark tăng **đơn điệu** khi xuất hiện timestamp mới lớn hơn. Sự kiện cũ đến sau không làm watermark lùi về quá khứ.
- Trước khi nhận event mới, processor kiểm tra xem cửa sổ của event có vượt hạn chốt không; sau khi nhận, timestamp của event có thể đẩy watermark và chốt **những cửa sổ cũ hơn**.
- `seenByEventId` giữ ID toàn tập để minh họa chống replay. Với luồng vô hạn, map này **không có giới hạn bộ nhớ**, không phù hợp đưa thẳng vào production; cần state TTL, store bền vững hoặc cơ chế dedup do engine quản lý.
- Khi cửa sổ chốt, `WindowState` được xóa khỏi `openWindows`. Không cập nhật lại cửa sổ đã đóng; sự kiện quá muộn được đưa vào `tooLateEvents` để điều tra hoặc xử lý theo chính sách riêng.
- `finishBoundedInput()` chỉ có nghĩa với **nguồn hữu hạn thực sự đã đọc xong**; trong một streaming service không thể coi khoảng thời gian tạm ngừng nhận event là hết nguồn.
- `Math.addExact` phát hiện tràn số trên `count` và `sum`. Với nghiệp vụ có hoàn tiền/số âm, cần đổi quy tắc xác thực và kiểm chứng tổng tương ứng.

### Điều demo chưa cung cấp

Chương trình không có nguồn bền vững, checkpoint, transaction, ghi DB, xử lý nhiều partition, xác thực event hay khôi phục sau crash. Nó là **bộ mô phỏng học thuật của phép gom theo event time**. Để dùng trong production, một framework hỗ trợ watermark và state là lựa chọn thường thực tế hơn việc tự tái triển khai tất cả vòng đời streaming.

## 7. Tại sao cần cả out-of-order bound lẫn allowed lateness?

Giả sử nguồn đã thấy event mới nhất `10:10` và dùng `outOfOrderBound = 2 phút`:

```text
maxSeenEventTime = 10:10
watermark        = 10:08

window [10:00, 10:05)
  close deadline = 10:05 + 2 phút = 10:07
  watermark 10:08 >= 10:07 → đã chốt

window [10:05, 10:10)
  close deadline = 10:10 + 2 phút = 10:12
  watermark 10:08 < 10:12 → còn nhận event trễ
```

Hai tham số phục vụ hai mục tiêu:

| Tham số | Quyết định điều gì? | Đổi tham số có thể gây ra |
| --- | --- | --- |
| **Out-of-order bound** | Watermark tiến chậm bao nhiêu so với event mới nhất | Bound nhỏ → chốt sớm, nhiều sự kiện trễ; bound lớn → chậm công bố, giữ state lâu |
| **Allowed lateness** | Window vẫn nhận event sau mốc kết thúc đến hạn nào | Lateness nhỏ → ít sửa/chờ; lateness lớn → giữ state lâu, tăng độ trễ kết quả cuối |

Hai khoảng thời gian không phải một cam kết chắc chắn rằng hệ thống sẽ nhận hết dữ liệu. Chúng thể hiện **sự đánh đổi giữa độ trễ công bố, bộ nhớ trạng thái và mức độ chấp nhận sự kiện đến chậm**. Phải chọn từ phân phối độ trễ thực tế và SLA, không đoán theo cảm tính.

Khi watermark đến đúng hạn đóng `windowEnd + allowedLateness`, ví dụ tự chọn quy tắc **đóng ngay tại mốc bằng** (điều kiện `>=`). Tại một streaming engine cụ thể, cần xác minh mốc timer/allowed lateness tính theo timestamp cuối của window hay window end và cách engine xử lý event ở đúng biên.

## 8. Chính sách cho event quá muộn

Sau khi cửa sổ đã phát kết quả cuối, một event cũ đến trễ có ba hướng phổ biến:

1. **Bỏ khỏi kết quả chính, nhưng ghi nhận:** tăng counter và lưu metadata để biết bao nhiêu event/giá trị không được tính.
2. **Quarantine/side output:** đưa event đến một topic hoặc bảng riêng để điều tra, replay có kiểm soát hoặc xây báo cáo bổ sung.
3. **Sửa báo cáo đã công bố:** phát một bản correction/upsert hoặc retraction theo khóa window, nếu nghiệp vụ và hệ thống đích cho phép.

Trong demo, P-006 ở 10:03 đến sau watermark 10:08. Cửa sổ HN `[10:00,10:05)` đã chốt ở tổng **180 VND**, nên P-006 **không được cộng**. Nếu nghiệp vụ cho phép điều chỉnh lịch sử, kết quả HN của cửa sổ đó sẽ phải đổi thành **240 VND**. Không được đơn giản phát thêm một hàng `+60` vào bảng snapshot với cùng khóa rồi để người đọc ngầm tự cộng: cần hợp đồng update/retraction rõ ràng.

### Phát tạm sớm và cập nhật lại

Một streaming engine có thể phát aggregate trước khi cửa sổ hoàn tất để dashboard phản hồi nhanh. Ví dụ:

```text
Key = (tenant, region, windowStart)

UPSERT {key=(A,HN,10:00), count=2, sum=150, version=1}
UPSERT {key=(A,HN,10:00), count=3, sum=180, version=2}
FINAL  {key=(A,HN,10:00), count=3, sum=180, version=3}
```

Đây là ba **phiên bản của cùng một aggregate**, không phải ba giao dịch phải cộng vào nhau. Sink cần hiểu upsert hoặc changelog (đôi khi có `UPDATE_BEFORE`/`UPDATE_AFTER`), dùng khóa duy nhất và xử lý retry, thứ tự phiên bản. Nếu P-006 đến sau khi đánh dấu final mà vẫn cần tính vào báo cáo, phải có một cơ chế *correction* được thỏa thuận, không âm thầm sửa lịch sử mà người tiêu thụ không biết.

**Quy tắc vận hành:** Không để late event biến mất không dấu vết nếu nó ảnh hưởng báo cáo tài chính. Log/metric/quarantine cần giữ số lượng, phạm vi, độ trễ và lý do xử lý, đồng thời bảo vệ dữ liệu nhạy cảm trong side output.

## 9. Đối soát với một phép tính tuần tự trên dữ liệu đã chấp nhận

Một oracle đơn giản có thể lấy **chính tập sự kiện được chấp nhận** rồi tính lại bằng Java Stream API hoặc SQL. Điều này kiểm chứng phép tổng hợp và join theo nhóm, nhưng **không tự chứng minh chính sách xác định late event đúng**; phần đó phải đối chiếu với timeline đầu vào và những quyết định watermarks.

Với 7 event hợp lệ P-001, P-002, P-003, P-004, P-005, P-007, P-008:

```java
// acceptedEvents là List<Payment> đã được phân loại là ACCEPTED,
// tức không chứa duplicate/too-late/invalid.
record GroupKey(Instant windowStart, String region) {}

Map<GroupKey, Long> sums = acceptedEvents.stream()
    .collect(java.util.stream.Collectors.groupingBy(
        e -> {
            long millis = e.eventTime().toEpochMilli();
            long start = Math.floorDiv(millis, 300_000L) * 300_000L;
            return new GroupKey(Instant.ofEpochMilli(start), e.region());
        },
        java.util.stream.Collectors.summingLong(Payment::amountVnd)
    ));
```

Đây là **đoạn mã minh họa** nằm trong ngữ cảnh đã có `Payment`, `acceptedEvents` và các import `Map`, `Instant`. `summingLong` không tự báo tràn `long`; với tiền lớn, cần collector cộng bằng `Math.addExact`/`BigDecimal` hoặc số nguyên lớn hơn.

Với dữ liệu đã được chấp nhận, có thể chạy tham chiếu SQL trên PostgreSQL (từ phiên bản hỗ trợ `date_bin`):

```sql
-- accepted_events là bảng chứa sự kiện đã qua kiểm tra,
-- chống trùng và được chính sách watermark chấp nhận.
SELECT
    date_bin(
        INTERVAL '5 minutes',
        event_time,
        TIMESTAMPTZ '1970-01-01 00:00:00+00'
    ) AS window_start,
    region,
    COUNT(*) AS event_count,
    SUM(amount_vnd) AS total_vnd
FROM accepted_events
WHERE run_id = :run_id
GROUP BY window_start, region
ORDER BY window_start, region;
```

`:run_id` là placeholder của thư viện hỗ trợ named parameter, không phải cú pháp `PreparedStatement` thuần; khi dùng JDBC thuần hãy thay bằng `?` và bind. Cần chốt cùng `runId`, snapshot và ngữ nghĩa timestamp (UTC, timezone, độ phân giải) để so công bằng.

**Các bất biến đối soát của bài:**

\[
\text{arrivals}
= \text{accepted} + \text{duplicate} + \text{tooLate}
= 7 + 1 + 1 = 9
\]

\[
\sum_{\text{windows}} \text{eventCount} = 7,\qquad
\sum_{\text{windows}} \text{totalVnd} = 255
\]

Đối soát thêm **theo từng `(windowStart,region)`**, không chỉ so tổng. Nếu một event HN bị nhóm nhầm sang HCM, tổng toàn hệ thống vẫn có thể bằng 255 nhưng báo cáo theo vùng đã sai.

Trong pipeline thật, thêm các nhánh `invalid`, `skipped`, `failed`, `retried`, `uncommitted` khi có; số lần thử không được bị nhầm là số sự kiện nghiệp vụ duy nhất.

## 10. Tích hợp làm giàu dữ liệu và phép join theo thời gian

Pipeline thực tế thường không chỉ cộng số tiền từ nguồn, mà còn cần chuẩn hóa mã vùng, lọc trạng thái và join dimension như phân khúc khách hàng. Với event-time processing, join phải trả lời: **dùng dữ liệu tham chiếu ở thời điểm nào?**

Ví dụ khách hàng C01 thuộc phân khúc RETAIL trước 10:05 và VIP từ 10:05:

| customerId | segment | validFrom UTC | validTo UTC |
| --- | --- | --- | --- |
| C01 | RETAIL | 00:00 | 10:05 |
| C01 | VIP | 10:05 | chưa có mốc kết thúc |

Sự kiện xảy ra lúc **10:02** nhưng đến **10:08** phải được gắn với **RETAIL** nếu hợp đồng là *as-of event-time join*. Nếu join vào bảng khách hàng hiện tại tại 10:08, kết quả sẽ thành VIP dù giao dịch cũ.

Một điều kiện SQL dạng temporal dimension (giả sử khoảng hiệu lực nửa mở):

```sql
SELECT p.event_id, p.amount_vnd, d.segment
FROM accepted_payments p
JOIN customer_versions d
  ON d.tenant_id = p.tenant_id
 AND d.customer_id = p.customer_id
 AND d.valid_from <= p.event_time
 AND (d.valid_to > p.event_time OR d.valid_to IS NULL);
```

Hợp đồng dữ liệu phải bảo đảm không có **khoảng hiệu lực chồng lắp** cho một customer trong cùng tenant; nếu không, join có thể nhân bản giao dịch và cộng trùng doanh thu. Trong processing Java, có thể chuẩn hóa/kiểm tra khóa rồi tra cứu phiên bản phù hợp, nhưng tránh gọi API riêng cho mỗi item khi có thể cache/bulk lookup hoặc join tại nguồn dữ liệu phù hợp.

**Cần giữ nguyên thứ tự logic:** Xác định event có hợp lệ và thuộc phạm vi tenant, kiểm tra ID trùng, xác định phiên bản dimension theo event time, sau đó tổng hợp theo key. Nếu dimension được sửa ngược lịch sử, phải quyết định có tính lại kết quả đã công bố hay không.

## 11. Khi triển khai lên streaming engine

Một engine như Flink, Kafka Streams hoặc nền tảng xử lý sự kiện khác thường cung cấp cơ chế window, watermark/grace, state, checkpoint và sink. Thiết kế khái niệm:

```mermaid
flowchart LR
    A["Broker / input"] --> B["Parse + validate"]
    B --> C["Dedup eventId"]
    C --> D["Gán event time, watermark"]
    D --> E["Key by tenant + region"]
    E --> F["Tumbling window 5 phút"]
    F --> G["State sum + count"]
    G --> H["Chốt / cập nhật / late side output"]
    H --> I["Idempotent sink + audit"]
```

### Watermark trong môi trường nhiều partition

Mô phỏng dùng **một biến `maxSeenEventTime`**. Trong môi trường phân tán, một partition nhận event đến 10:30, còn partition khác mới nhận đến 10:04. Nếu lấy max của toàn cụm để đóng cửa sổ, có thể loại nhầm dữ liệu hợp lệ ở partition chậm.

Nhiều hệ thống xác định watermark hiệu lực ở downstream dựa trên **minimum của các input watermark còn hoạt động**, với chính sách xử lý input idle. Cần hiểu cơ chế cụ thể của engine: một partition idle không có tín hiệu có thể làm toàn pipeline không tiến watermark; nhưng đánh dấu idle sai có thể gây chốt sớm và tăng late events.

Khi key theo `(tenantId, region)`, phải đảm bảo mỗi event tới đúng keyed state, state được checkpoint và ownership được chuyển an toàn khi rescale. Thứ tự đến giữa các partition khác nhau thường không xác định, vì vậy thuật toán tổng hợp phải dùng phép gộp kết hợp, không dựa vào “ai chạy trước”.

### Checkpoint, replay và sink

Một đường đi an toàn có thể là:

```text
Nhận event / offset
  → validate, dedup và cập nhật state
  → checkpoint state và tiến độ nguồn phù hợp
  → sink ghi kết quả với transaction hoặc idempotent upsert
  → công bố checkpoint/offset theo cơ chế được bảo đảm
```

Trình tự chính xác phụ thuộc engine. **Không tự giả định** tất cả nguồn/sink có transaction nguyên tử hoặc exactly-once end-to-end. Khi checkpoint thành công nhưng sink ngoài chưa ghi, hoặc sink đã ghi nhưng offset chưa được xác nhận, cần cơ chế giao dịch, replay hoặc idempotency.

Nếu process bị kill, `HashMap` trong demo mất sạch. Ở production, cửa sổ đang mở, dữ liệu dedup và tiến độ watermark phải được lưu/khôi phục theo framework; sink đã phát kết quả phải có khóa như `(tenantId, region, windowStart)` cùng version để tránh ghi trùng khi chạy lại.

### Dữ liệu đến muộn và hiệu năng

Watermark chậm có thể giúp nhận nhiều sự kiện muộn nhưng kéo dài thời gian giữ state và độ trễ báo cáo cuối. Khi tải lớn, cần theo dõi:

- Watermark lag và khoảng cách giữa event time với processing time.
- Số cửa sổ đang mở, kích thước state và chi phí checkpoint.
- Tỷ lệ sự kiện quá muộn, duplicate, invalid và correction.
- Queue depth, thời gian chờ, consumer lag, backpressure và độ trễ của sink.
- Phân bố dữ liệu theo key để phát hiện một region/tenant gây skew.

Tăng worker không giải quyết được mọi vấn đề: nếu writer DB chỉ có 10 connection hoặc dịch vụ ngoài giới hạn request, tăng concurrency có thể làm hàng đợi dài thêm. Ưu tiên lọc/chuẩn hóa sớm, bounded queues, batching và kiểm soát tải theo tài nguyên.

## 12. Trường hợp khó và quyết định thiết kế

| Tình huống | Rủi ro | Quyết định cần làm rõ |
| --- | --- | --- |
| Event đúng `10:05:00Z` | Lệch cửa sổ nếu tính biên sai | Dùng `[start,end)`, vào cửa sổ 10:05 |
| Event cũ hơn watermark nhưng window còn mở | Bị loại sai nếu chỉ so `eventTime < W` | Kiểm tra ngưỡng chốt thực sự `windowEnd + lateness` |
| Event đến sau khi window đóng | Bỏ mất doanh thu | Quarantine, correction hoặc chính sách late được phê duyệt |
| Hai event cùng ID và payload | Đếm trùng do retry | Dedup theo ID trong phạm vi phù hợp |
| Hai event cùng ID nhưng payload khác | Xung đột dữ liệu bị ghi đè | Báo lỗi/quarantine, không tự chọn tùy ý |
| Update phiên bản đơn hàng | Cộng cả cũ và mới | Chọn phiên bản thắng, dùng delta/retraction nếu cần |
| Partition đến tiến độ khác nhau | Watermark toàn cụm tiến quá nhanh | Kết hợp watermarks đúng theo engine, xử lý idle |
| Thiết bị ghi timestamp sai | Event vào sai window | Kiểm tra clock skew, giới hạn timestamp, nguồn tin cậy |
| Dimension thay đổi | Join theo trạng thái hiện tại làm lệch lịch sử | Temporal/as-of join theo event time |
| Window có không sự kiện | Không có dòng kết quả trong demo | Nếu cần 0 cho mọi vùng, phải tạo lịch window/reference rõ |
| Nguồn tạm thời im lặng | Window không đóng trong streaming | Chính sách idleness/watermark, không tự coi là EOF |
| Replay sau checkpoint lỗi | Tổng tăng trùng | State/checkpoint và idempotent sink |
| Event chứa nhiều tenant | Lẫn dữ liệu giữa tổ chức | Khóa dedup/state/window và quyền phải bao gồm tenant |

### Về tính đúng của số tiền

Với dữ liệu tài chính, `double` có thể cho tổng khác theo thứ tự gộp khi chạy song song. Bài này dùng VND nguyên và `Math.addExact`; ứng dụng có số tiền thập phân nên dùng `BigDecimal` và quy tắc rounding rõ ràng. Nếu chạy cửa sổ phân tán, kết quả phải **không phụ thuộc thứ tự merge**, tức phép gộp cần có identity và associativity phù hợp. Khi có tràn số hoặc phép biến đổi không kết hợp, phải đổi kiểu biểu diễn hoặc thuật toán.

### Về dữ liệu sai và bảo mật

Event lỗi schema, trạng thái không hợp lệ hoặc timestamp ngoài ngưỡng cần được tách riêng trước khi làm tổng. Không nên dùng `null` để ngầm kết thúc nguồn trong một reader tùy biến, hoặc âm thầm lọc mất các giao dịch bị parse lỗi. Quarantine, log và traces chứa payload vẫn là tài nguyên cần bảo vệ; phân quyền theo tenant và không ghi dữ liệu nhạy cảm không cần thiết vào metrics.

## 13. Kế hoạch kiểm thử tích hợp

Trong kiểm thử, cần đối soát cả các **quyết định chấp nhận/loại** và **kết quả cuối**, không chỉ nhìn tổng số tiền.

| Kịch bản | Kết quả phải kiểm chứng |
| --- | --- |
| Nguồn rỗng | Không tạo window giả; không crash |
| Một event ở mốc đầu window | Được nhận vào window đó |
| Event đúng mốc cuối | Chuyển sang window tiếp theo |
| Hai region cùng window | Hai key state độc lập |
| Event sai thứ tự nhưng window mở | Được cộng đúng window cũ |
| Event đúng ngưỡng đóng | Theo đúng quy tắc `>=` đã chọn |
| Event quá muộn | Không thay đổi report final, được ghi vào late side output |
| Replay cùng event ID | Không cộng thêm lần thứ hai |
| ID trùng nhưng payload khác | Báo lỗi dữ liệu, không âm thầm bỏ |
| Tràn số `long` | Phát hiện bằng `Math.addExact` |
| Hai partition tiến watermark khác nhau | Không đóng cửa sổ vì chỉ một partition nhanh |
| Idle partition | Tiến watermark theo đúng chính sách engine |
| Restart trước/sau sink commit | Không mất hoặc ghi trùng dữ liệu |
| Nhiều tenant trùng event ID | Không dedup hoặc tổng hợp chéo tenant |
| Window không có sự kiện | Không tạo group nếu hợp đồng không yêu cầu điền giá trị 0 |

### Kiểm thử theo thuộc tính

**Bất biến tổng hợp:** với tập event đã chấp nhận và thuộc tumbling window không chồng lấn:

\[
\sum_{\text{windows}} \text{count} = \text{acceptedUniqueEvents}
\]

**Bất biến số tiền:** nếu mỗi event góp đúng một lần và không đổi số tiền:

\[
\sum_{\text{windows}} \text{amount} =
\sum_{\text{accepted events}} \text{amount}
\]

**Bất biến không trùng:** với hai lần nhận cùng `eventId` và payload, tổng kết quả không thay đổi. Với engine có bounded dedup TTL, bất biến này chỉ được bảo đảm **trong phạm vi TTL/khả năng chống trùng của sink**, không tự động cho toàn bộ lịch sử.

**Bất biến chia–gộp:** khi chia input thành nhiều partition không trùng và watermark/late policy được phối hợp nhất quán, tổng theo key phải bằng phép gộp kết quả cục bộ. Lưu ý: chỉ hoán vị input rồi kỳ vọng **late events y hệt** là không hợp lý nếu watermark phát triển dựa trên **thứ tự đến**. Hai thứ tự đến có thể làm khác sự kiện được nhận; muốn kiểm thử tính đúng, phải giữ cùng chính sách watermark và đối chiếu danh sách quyết định chấp nhận của từng lịch đến.

## 14. Bài tập tự thực hành

**Bài 1 — Điều chỉnh watermark.** Thay out-of-order bound từ 2 phút thành 1 phút, giữ allowed lateness 2 phút và cùng thứ tự sự kiện. Ghi lại watermark sau mỗi sự kiện, thời điểm đóng window và danh sách event quá muộn. Giải thích vì sao thay tham số có thể đổi kết quả.

**Bài 2 — Kiểm tra biên.** Thêm event tại `10:05:00Z`, `10:04:59Z` và event đúng thời điểm khi watermark đạt ngưỡng chốt cửa sổ. Viết assertion kiểm tra mỗi event được xếp đúng cửa sổ hoặc bị đưa vào late theo hợp đồng.

**Bài 3 — Early results.** Chỉnh `Processor` để phát số liệu tạm sau mỗi event được nhận, với khóa `(region,windowStart)` và `version` tăng dần. Thiết kế sink upsert để mỗi khóa chỉ có một giá trị hiện hành; chứng minh không thể cộng trực tiếp các bản upsert như những giao dịch độc lập.

**Bài 4 — Correction sau final.** Với P-006 trị giá 60 VND đến quá muộn, thiết kế một bảng điều chỉnh lịch sử có audit và quyền phê duyệt. Chỉ rõ cách report HN cửa sổ 10:00 thay từ 180 sang 240 VND mà không tính hai lần.

**Bài 5 — Dữ liệu theo khách hàng.** Bổ sung `customerId` và bảng `customer_versions` có khoảng hiệu lực. Join theo event time, kiểm tra khi dimension đổi phân khúc giữa 10:00 và 10:05. Phát hiện join fan-out nếu hai khoảng hiệu lực chồng lắp.

**Bài 6 — Nhiều tenant/partition.** Bổ sung `tenantId`, tạo hai tenant cùng `eventId=P-001`, phân vùng theo `(tenantId,region)`. Kiểm chứng kết quả không trộn tenant, đồng thời mô phỏng một partition bị chậm và cách engine tổng hợp watermark.

**Bài 7 — Fault injection.** Lưu checkpoint cho open windows và seen IDs; giả lập crash sau khi sink nhận kết quả nhưng trước khi nguồn được xác nhận. Sau restart, phát lại event, đảm bảo kết quả cuối và số khóa duy nhất khớp oracle.

**Bài 8 — Load test.** Sinh 100.000 event có timestamp phân bố lệch và 5% duplicate, giới hạn queue/worker. Đo throughput, queue wait p95/p99, watermark lag, số cửa sổ mở, số late, kích thước dedup state và thời gian checkpoint. Không tối ưu chỉ dựa vào throughput nếu kết quả hoặc quota DB/API bị sai.

## Ghi nhớ

Xử lý sự kiện sai thứ tự trong cửa sổ thời gian không chỉ là `groupBy(timestamp / 5 phút)`. Pipeline phải phân biệt **event time** và **processing time**, định nghĩa rõ cửa sổ `[start,end)`, cách watermark tiến, thời điểm được phép cập nhật, cách xử lý late event và cơ chế chống trùng khi replay. Phép tổng hợp cần được đối soát theo từng window/key và có trạng thái bền vững nếu chạy liên tục.

Trong **DATA_PROCESSING**, bài thực hành này kết nối chuẩn hóa, lọc, join, aggregation, Java Collections/Stream API, xử lý streaming/phân tán và vận hành hệ thống. Một thiết kế đúng phải **không làm mất hoặc cộng trùng sự kiện một cách âm thầm**, đồng thời kiểm soát memory, backpressure, checkpoint và khả năng giải thích kết quả khi dữ liệu đến muộn hoặc có lỗi.
