# Quy tắc giữ hoặc loại dữ liệu vượt độ trễ cho phép

## 1. Vì sao dữ liệu đến muộn cần chính sách riêng?

Trong module **DATA_PROCESSING**, dữ liệu được đọc từ Java Collections, tệp, truy vấn hoặc sự kiện; sau đó chuẩn hóa, lọc, biến đổi, gom nhóm, join và tổng hợp bằng Java Stream API, batch hoặc hệ thống streaming phân tán. Khi xử lý sự kiện theo thời gian nghiệp vụ, **thứ tự phát sinh** thường không trùng với **thứ tự nhận và xử lý**.

Một giao dịch xảy ra lúc **10:04:00 UTC** nhưng mạng chậm khiến worker chỉ nhận nó lúc **10:06:20 UTC**. Nếu báo cáo doanh thu sử dụng cửa sổ event time **[10:00,10:05)**, giao dịch vẫn thuộc cửa sổ đó. Việc đưa nó sang cửa sổ 10:05–10:10 vì đến muộn sẽ làm thay đổi ý nghĩa báo cáo.

Tuy nhiên, cửa sổ cũ có thể đã được công bố hoặc state đã được giải phóng. Do đó hệ thống phải quyết định:

1. **Giữ trong kết quả đang mở** khi window chưa đạt ngưỡng đóng.
2. **Chấp nhận trong khoảng trễ cho phép** và phát một bản sửa kết quả nếu đã có output sơ bộ.
3. **Không cập nhật trực tiếp** khi đã vượt hạn cuối, nhưng có thể chuyển sang side output, quarantine hoặc một workflow repair.
4. **Loại khỏi báo cáo realtime kèm chứng cứ** nếu nghiệp vụ cho phép mức mất dữ liệu được công bố.

Không có quy tắc chung “cứ trễ hơn hai phút là xóa”. **Ngưỡng kỹ thuật** phải gắn với watermark, thời hạn cửa sổ, khả năng cập nhật kết quả và yêu cầu nghiệp vụ.

### 1.1. Mục tiêu học tập

Người học sẽ:

- Phân biệt out-of-order, trễ khi nhận và too-late theo event-time window.
- Hiểu watermark, window end, allowed lateness, cutoff, state TTL và replay horizon.
- Định nghĩa điều kiện đúng ngay tại cận thời gian, kể cả allowed lateness bằng 0.
- Thiết kế các tuyến WINDOW_OPEN, LATE_CORRECTION, TOO_LATE, DUPLICATE, INVALID.
- Viết ví dụ Java 17 với Instant, Duration, BigDecimal, Map và Stream API.
- Đảm bảo idempotency khi xử lý lại sự kiện, UPDATE/DELETE và correction.
- Xây dựng chiến lược batch repair, streaming side output và đối soát.
- Kiểm chứng tính đầy đủ kết quả cùng chi phí state, checkpoint và backpressure.

## 2. Các thời điểm và trạng thái không được trộn lẫn

| Khái niệm | Câu hỏi trả lời | Ví dụ |
| --- | --- | --- |
| **Event time** | Giao dịch xảy ra khi nào? | 10:04:00Z |
| **Ingestion/received time** | Gateway/broker nhận khi nào? | 10:06:20Z |
| **Processing time** | Worker thực hiện phép tính khi nào? | 10:06:21Z |
| **Window** | Sự kiện thuộc khoảng thời gian nghiệp vụ nào? | [10:00,10:05) |
| **Watermark** | Engine đã tiến tới mốc thời gian sự kiện nào? | 10:05:30Z |
| **Allowed lateness / grace** | Còn cho phép cập nhật sau ngưỡng đóng bao lâu? | 2 phút |
| **State TTL** | Keyed/window state được lưu tới khi nào? | Theo window và recovery policy |
| **Business correction horizon** | Kết quả đã chốt còn được điều chỉnh trong bao lâu? | Đến ngày khóa sổ |

**Khoảng nhận trễ** = receivedAt − eventTime, nếu đồng hồ có thể so sánh đáng tin. Với ví dụ, con số là **2 phút 20 giây**. Con số này **không tự quyết định** liệu cửa sổ có còn được cập nhật hay không.

### 2.1. Out-of-order chưa chắc là too-late

~~~text
Dòng đến:      A        B        C
Event time:  10:02    10:04    10:03
Nhận thứ tự:   1        2        3
~~~

C đến sau B nhưng có event time cũ hơn. Nó **out-of-order**. Nếu watermark của cửa sổ [10:00,10:05) vẫn thấp hơn windowEnd, C có thể được áp dụng bình thường. Không lấy việc eventTime nhỏ hơn eventTime lớn nhất đã thấy để tự kết luận quá hạn.

### 2.2. Watermark không phải Instant.now()

Watermark là một cơ chế tiến độ event time theo hợp đồng engine. Một số hệ thống ước tính nó từ timestamp lớn nhất đã quan sát trừ khoảng không theo thứ tự được cho phép; một số connector có cơ chế riêng. Watermark có thể chịu ảnh hưởng của partition chậm, nguồn idle, dữ liệu tương lai bị sai timestamp và backpressure.

Không thay watermark bằng processing time hoặc nhận định “đã qua giờ đồng hồ nên cửa sổ chắc chắn đóng”. Một job batch backfill sáu tháng trước không tự coi mọi event là quá hạn chỉ vì chạy ở thời điểm hiện tại.

## 3. Mô hình ngưỡng: window end, grace và cutoff

Giả sử dùng **tumbling event-time window** nửa mở:

\[
W=[start,end).
\]

Đặt G là khoảng grace không âm, đo bằng Duration. Với bài học này, quy tắc minh họa xác định:

\[
cutoff = end + G.
\]

Khi engine cung cấp watermark hiện hành **wm**, bộ phân loại dùng:

\[
Route(wm,end,G)=
\begin{cases}
WINDOW\_OPEN & wm < end\\
LATE\_CORRECTION & end \le wm < cutoff\\
TOO\_LATE & wm \ge cutoff.
\end{cases}
\]

**Quy ước cận trên:** watermark đúng bằng cutoff được coi là quá hạn. Đây là một chính sách minh họa tường minh, **không phải tuyên bố mọi framework có cùng timer/trigger**. Có engine định nghĩa firing tại windowEnd − 1ms hoặc quản lý allowed lateness khác; cần kiểm chứng semantics cụ thể trước khi triển khai.

### 3.1. Bảng ranh giới với grace hai phút

Window là **[10:00,10:05)**; grace=2 phút; cutoff=10:07.

| Watermark hiện hành | Route | Ý nghĩa |
| --- | --- | --- |
| 10:04:59.999Z | WINDOW_OPEN | Chưa đạt ngưỡng đóng ban đầu |
| 10:05:00Z | LATE_CORRECTION | Đã qua end, vẫn trong grace |
| 10:05:30Z | LATE_CORRECTION | Được phép sửa nếu state/sink hỗ trợ |
| 10:06:59.999Z | LATE_CORRECTION | Ngay trước cutoff vẫn cho sửa |
| **10:07:00Z** | **TOO_LATE** | Chạm cutoff đã quá hạn |
| 10:10:00Z | TOO_LATE | Gửi tới đường xử lý quá hạn |

Nếu G bằng 0, cutoff trùng end; theo chính sách này watermark **>= end** đã quá hạn. Nếu một event có eventTime **đúng 10:05:00**, nó thuộc cửa sổ **[10:05,10:10)** — không phải late event của cửa sổ trước.

### 3.2. Tên WINDOW_OPEN không khẳng định dữ liệu đến đúng giờ

Có thể có eventTime nhỏ hơn watermark nhưng windowEnd vẫn lớn hơn watermark. Khi đó WINDOW_OPEN chỉ có nghĩa **cửa sổ vẫn mở theo quy tắc xử lý**, không khẳng định đồng hồ producer đúng hay không có độ trễ truyền.

### 3.3. Đừng đồng nhất grace với receivedAt − eventTime

Một bản ghi nhận trễ 20 phút vẫn có thể được chấp nhận trong một batch repair của ngày trước; ngược lại, một bản ghi chỉ nhận trễ vài giây vẫn có thể quá hạn nếu watermark đã vượt cutoff do tiến độ của luồng hoặc do dữ liệu timestamp sai.

## 4. Chọn hành động cho từng nhánh

| Route/chính sách | Hành vi | Điều kiện |
| --- | --- | --- |
| **WINDOW_OPEN** | Áp dụng vào state, đợi trigger hoặc phát kết quả tạm | Key/window state hợp lệ |
| **LATE_CORRECTION** | Cập nhật window và phát revision/retraction/upsert | Trong grace, còn state, sink hỗ trợ |
| **TOO_LATE_SIDE_OUTPUT** | Ghi sang luồng sửa sai có idempotency | Quan trọng về nghiệp vụ, quá cutoff |
| **QUARANTINE_FOR_REVIEW** | Cách ly kèm reason và metadata nguồn | Cần kiểm chứng hoặc xét duyệt |
| **BATCH_RECOMPUTE** | Tính lại window từ snapshot có thẩm quyền | Đã hết state nhưng cần sửa báo cáo |
| **POST_ADJUSTMENT** | Ghi bản điều chỉnh vào kỳ được phép | Kỳ kế toán cũ đã khóa |
| **DROP_WITH_AUDIT** | Không cập nhật kết quả realtime; ghi metric/chứng cứ tối thiểu | Mất dữ liệu được hợp đồng chấp nhận |
| **INVALID_TIME** | Báo lỗi parse/schema/time quality | Thiếu hoặc sai eventTime, không phải late |

**TOO_LATE không có nghĩa dữ liệu sai**. Một khoản thanh toán hợp lệ có thể quá hạn cho dashboard realtime, nhưng vẫn cần được bảo toàn để xử lý hạch toán. Việc **drop khỏi một phép aggregate** khác việc xóa dấu vết nghiệp vụ.

### 4.1. Flow xử lý minh họa

~~~mermaid
flowchart TD
    A["Nhận record + source metadata"] --> B{"Schema/event time hợp lệ?"}
    B -->|Không| X["INVALID -> quarantine"]
    B -->|Có| C["Xác định event identity / dedup"]
    C -->|Đã quyết định trước| D["DUPLICATE -> không apply lại"]
    C -->|Lần đầu| E["Tính window từ eventTime"]
    E --> F["Lấy watermark + grace policy"]
    F --> G{"wm < windowEnd?"}
    G -->|Có| H["WINDOW_OPEN -> update state"]
    G -->|Không| I{"wm < cutoff?"}
    I -->|Có| J["LATE_CORRECTION -> update + revision"]
    I -->|Không| K["TOO_LATE -> side output / review / drop"]
    H --> L["Durable result + checkpoint"]
    J --> L
    K --> M["Durable route/audit decision"]
    M --> L
~~~

Nếu invalid record, eventId conflict hoặc side output sink bị lỗi, phải có trạng thái riêng; không trộn mọi trường hợp vào TOO_LATE rồi retry vô hạn.

### 4.2. Lược đồ audit tối thiểu

~~~text
sourceSystem, topic/partition/offset hoặc sourcePosition
eventId / idempotency key
eventTime, receivedAt, windowStart, windowEnd
watermarkAtDecision, allowedLateness, cutoff
route, reasonCode, policyVersion
outputRevision hoặc repairCaseId
decisionCommittedAt, transaction/checkpointRef
~~~

Metadata này giúp trả lời **vì sao sự kiện bị loại khỏi báo cáo** và kiểm chứng một replay sau crash có được xử lý nhất quán không. Không lưu payload nhạy cảm vô hạn chỉ để phục vụ một dashboard.

## 5. Dữ liệu mẫu xuyên suốt

Bài toán: tổng hợp giao dịch USD theo **(customerId, windowStart, currency)**, dùng event-time tumbling window 5 phút, grace=2 phút. Watermark được **đưa vào từ engine/test**, không được tính từ đồng hồ hiện tại của worker.

| Lượt | eventId | eventTime | Watermark khi xử lý | Amount USD | Quyết định |
| ---: | --- | --- | --- | ---: | --- |
| 1 | e-1 | 10:01:00 | 10:03:00 | 10.00 | WINDOW_OPEN |
| 2 | e-2 | 10:04:00 | 10:05:30 | 5.00 | LATE_CORRECTION |
| 3 | e-3 | 10:02:00 | 10:07:00 | 2.50 | TOO_LATE |
| 4 | e-4 | 10:05:00 | 10:07:00 | 7.00 | WINDOW_OPEN, cửa sổ kế |
| 5 | e-2 replay | 10:04:00 | 10:07:10 | 5.00 | DUPLICATE |

Tất cả timestamp trên thuộc ngày **29/11/2026, UTC**. Kết quả logic:

- Window **[10:00,10:05)**: A = 10.00 + 5.00 = **15.00 USD**, count=2.
- Window **[10:05,10:10)**: A = **7.00 USD**, count=1.
- e-3 quá hạn kỹ thuật, được ghi riêng vào nhánh too-late với **2.50 USD**.
- e-2 replay không cộng thêm, dù watermark lần replay đã vượt cutoff.
- Tổng đã được áp dụng trực tiếp = **22.00 USD** (3 unique events).
- Nếu nghiệp vụ phải công nhận cả bốn eventId hợp lệ, tổng authoritative = **24.50 USD**; phần chênh **2.50 USD** cần workflow repair/adjustment.

Định nghĩa count ở đây theo **lần xuất hiện nguồn** khi phân loại: **5 = 2 window-open + 1 late accepted + 1 too late + 1 duplicate**.

## 6. Java 17: phân loại theo watermark và cập nhật state

Ví dụ bên dưới là mô phỏng trong RAM có thể chạy với Java 17 trở lên. Nó cố ý tách **watermark được cung cấp** khỏi eventTime; không giả vờ triển khai engine streaming, state store hay distributed transaction.

Hợp đồng:

- Event đã parse được eventTime dưới dạng Instant và amount USD dạng BigDecimal chính xác scale 2.
- Mỗi eventId là duy nhất về nghiệp vụ; cùng ID cùng payload là duplicate, cùng ID khác payload là conflict.
- Watermark trong bộ test không giảm.
- Window cố định 5 phút căn theo Unix epoch, grace 2 phút.
- Sự kiện quá hạn chỉ ghi vào tooLate map, không cộng vào totals.
- Dedup đặt trước xét lateness để replay không thay đổi quyết định đã có.

~~~java
import java.math.BigDecimal;
import java.time.Duration;
import java.time.Instant;
import java.util.EnumMap;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;

public class LateWindowExample {
    enum Route {
        WINDOW_OPEN, LATE_CORRECTION, TOO_LATE, DUPLICATE
    }

    record Event(
        String id, String customerId, String currency,
        BigDecimal amount, Instant eventTime
    ) {}

    record Input(Event event, Instant watermark) {}

    record WindowKey(
        String customerId, String currency, Instant start
    ) {}

    record Summary(long count, BigDecimal total) {
        Summary add(BigDecimal amount) {
            return new Summary(
                Math.addExact(count, 1L), total.add(amount));
        }
    }

    static class Processor {
        private final Duration windowSize;
        private final Duration grace;
        private final Map<String, Event> seen = new HashMap<>();
        private final Map<String, Event> tooLate = new HashMap<>();
        private final Map<WindowKey, Summary> totals =
            new HashMap<>();
        private Instant previousWatermark = null;

        Processor(Duration windowSize, Duration grace) {
            Objects.requireNonNull(windowSize, "windowSize");
            Objects.requireNonNull(grace, "grace");
            if (windowSize.isZero() || windowSize.isNegative()
                    || windowSize.getNano() != 0
                    || grace.isNegative()) {
                throw new IllegalArgumentException(
                    "Invalid window size or grace");
            }
            this.windowSize = windowSize;
            this.grace = grace;
        }

        static void validate(Event e) {
            Objects.requireNonNull(e, "event");
            if (e.id() == null || e.id().isBlank()
                    || e.customerId() == null
                    || e.customerId().isBlank()
                    || !"USD".equals(e.currency())
                    || e.amount() == null
                    || e.amount().signum() < 0
                    || e.amount().scale() != 2
                    || e.eventTime() == null) {
                throw new IllegalArgumentException("Invalid event");
            }
        }

        Instant windowStart(Instant instant) {
            long seconds = instant.getEpochSecond();
            long width = windowSize.getSeconds();
            long start = Math.multiplyExact(
                Math.floorDiv(seconds, width), width);
            return Instant.ofEpochSecond(start);
        }

        Route classify(Instant watermark, Instant end) {
            Instant cutoff = end.plus(grace);
            if (watermark.isBefore(end)) {
                return Route.WINDOW_OPEN;
            }
            if (watermark.isBefore(cutoff)) {
                return Route.LATE_CORRECTION;
            }
            return Route.TOO_LATE;
        }

        Route process(Input input) {
            Objects.requireNonNull(input, "input");
            Event e = input.event();
            Instant wm = Objects.requireNonNull(
                input.watermark(), "watermark");
            validate(e);

            if (previousWatermark != null
                    && wm.isBefore(previousWatermark)) {
                throw new IllegalStateException(
                    "Watermark regression in example");
            }
            previousWatermark = wm;

            Event old = seen.get(e.id());
            if (old != null) {
                if (!old.equals(e)) {
                    throw new IllegalStateException(
                        "Conflicting eventId");
                }
                return Route.DUPLICATE;
            }

            Instant start = windowStart(e.eventTime());
            Instant end = start.plus(windowSize);
            Route route = classify(wm, end);

            if (route == Route.TOO_LATE) {
                tooLate.put(e.id(), e);
            } else {
                WindowKey key = new WindowKey(
                    e.customerId(), e.currency(), start);
                totals.compute(key, (k, state) -> state == null
                    ? new Summary(1L, e.amount())
                    : state.add(e.amount()));
            }

            // Ghi ledger quyết định sau thao tác state trong RAM.
            seen.put(e.id(), e);
            return route;
        }

        Map<WindowKey, Summary> totals() {
            return Map.copyOf(totals);
        }

        Map<String, Event> tooLate() {
            return Map.copyOf(tooLate);
        }
    }

    static Event event(String id, String time, String amount) {
        return new Event(
            id, "A", "USD", new BigDecimal(amount),
            Instant.parse(time));
    }

    static Input arrival(Event event, String watermark) {
        return new Input(event, Instant.parse(watermark));
    }

    public static void main(String[] args) {
        Processor p = new Processor(
            Duration.ofMinutes(5), Duration.ofMinutes(2));

        Event e1 = event(
            "e-1", "2026-11-29T10:01:00Z", "10.00");
        Event e2 = event(
            "e-2", "2026-11-29T10:04:00Z", "5.00");
        Event e3 = event(
            "e-3", "2026-11-29T10:02:00Z", "2.50");
        Event e4 = event(
            "e-4", "2026-11-29T10:05:00Z", "7.00");

        List<Input> rows = List.of(
            arrival(e1, "2026-11-29T10:03:00Z"),
            arrival(e2, "2026-11-29T10:05:30Z"),
            arrival(e3, "2026-11-29T10:07:00Z"),
            arrival(e4, "2026-11-29T10:07:00Z"),
            arrival(e2, "2026-11-29T10:07:10Z")
        );

        EnumMap<Route, Integer> counts =
            new EnumMap<>(Route.class);
        for (Input row : rows) {
            Route route = p.process(row);
            counts.merge(route, 1, Math::addExact);
        }

        Instant t1000 =
            Instant.parse("2026-11-29T10:00:00Z");
        Instant t1005 =
            Instant.parse("2026-11-29T10:05:00Z");

        System.out.println(counts);
        // WINDOW_OPEN=2, LATE_CORRECTION=1,
        // TOO_LATE=1, DUPLICATE=1.

        System.out.println(p.totals().get(
            new WindowKey("A", "USD", t1000)));
        // Summary[count=2, total=15.00]

        System.out.println(p.totals().get(
            new WindowKey("A", "USD", t1005)));
        // Summary[count=1, total=7.00]

        System.out.println(p.tooLate().size()); // 1
    }
}
~~~

### 6.1. Vì sao dùng Math.floorDiv?

Với event-time tumbling window dựa trên Unix epoch:

\[
start=\left\lfloor\frac{epochSeconds}{windowSeconds}\right\rfloor
\times windowSeconds.
\]

Math.floorDiv xử lý timestamp âm trước 1970 đúng theo phép làm tròn xuống. Với thời điểm có nanosecond, dùng epochSecond vẫn đưa bản ghi vào window nguyên giây phù hợp; một event đúng tại end thuộc cửa sổ mới.

### 6.2. Vì sao dedup trước xét quá hạn?

e-2 được chấp nhận khi watermark=10:05:30, sau đó broker phát lại khi watermark=10:07:10. Quyết định đã được ghi cho **cùng eventId và payload**, nên replay không tạo lần cộng mới và cũng không đẩy e-2 vào side output quá hạn.

Ngược lại, **cùng eventId nhưng payload khác** là conflict chứ không được coi là duplicate. Trong production cần fingerprint ổn định của payload nghiệp vụ, không dựa vào trường receivedAt vốn có thể đổi qua các lần chuyển tiếp.

### 6.3. Giới hạn của ví dụ Java

Map và ledger quyết định nằm **trong RAM**, mất khi JVM crash. Ví dụ không triển khai watermark nguồn, out-of-order handling của engine, state TTL, checkpoint, atomicity giữa aggregate và side output, versioned sink hoặc nhiều JVM. Khi dùng thực tế phải lưu state và bằng chứng commit bền vững, có idempotent side effects và xử lý race condition.

Code cũng không phát bản correction ra sink. Route LATE_CORRECTION chỉ thể hiện **cần cập nhật và phát phiên bản mới nếu đã có output**, chứ không tự bảo đảm dashboard thấy bản sửa.

### 6.4. Đối soát bằng Stream API

Trong phạm vi ví dụ có đối tượng p và các record đã định nghĩa, có thể dùng:

~~~java
Map<WindowKey, Summary> snapshots = p.totals();

long accepted = snapshots.values().stream()
    .mapToLong(Summary::count)
    .reduce(0L, Math::addExact);

BigDecimal usdTotal = snapshots.values().stream()
    .map(Summary::total)
    .reduce(BigDecimal.ZERO, BigDecimal::add);

System.out.println(accepted); // 3
System.out.println(usdTotal); // 22.00
~~~

Dữ liệu này chỉ gồm **accepted window contributions**, không bao gồm e-3 quá hạn. Với hopping windows, một event có thể đóng góp vào nhiều window nên tổng count của các windows không nhất thiết bằng số logical events.

## 7. Kết quả sơ bộ, correction và final-by-policy

Một window có thể đi qua các mốc:

~~~text
OPEN
  -> INITIAL_RESULT / PRELIMINARY
  -> GRACE_OPEN
  -> FINAL_BY_TECHNICAL_POLICY
  -> (nếu cần) REPAIRED_BY_NEW_REPORT_VERSION
~~~

Bản kết quả sơ bộ không phải kết quả không bao giờ thay đổi. Khi nhận late event trong grace, có thể phát **bản revision**:

~~~text
window = [10:00,10:05), customer=A, currency=USD
revision 1: count=1, total=10.00
revision 2: count=2, total=15.00
reason: LATE_CORRECTION
supersedes: revision 1
~~~

Nếu sink dùng upsert keyed theo window, revision 2 thay revision 1. Nếu sink append hai snapshots và consumer cộng cả 10.00 lẫn 15.00, kết quả sẽ sai **25.00**. Với append-only, cần dùng retraction, delta có idempotency key, hoặc consumer chọn revision hiện hành.

**Final-by-policy** chỉ nghĩa kết quả đã đóng theo quy tắc kỹ thuật; doanh nghiệp vẫn có thể yêu cầu đính chính sau đó. Không tuyên bố “đầy đủ tuyệt đối” nếu có nhánh too-late hoặc khả năng correction.

## 8. State TTL và thời hạn sửa không phải cùng một thứ

| Loại state/retention | Khóa ví dụ | Mục tiêu |
| --- | --- | --- |
| Window state | (customerId,currency,windowStart) | Giữ summary đến khi an toàn để đóng |
| Dedup state | eventId → fingerprint/decision | Ngăn replay và xử lý lại hai lần |
| Correction ledger | (windowKey,revision) | Ngăn ghi trùng phiên bản kết quả |
| Side-output queue | eventId → reason/sourceRef | Giữ too-late chờ xử lý |
| Source retention | topic/partition/offset hoặc log | Cho phép replay nguồn |
| Audit retention | decisionId/policyVersion | Truy vết việc loại/giữ |
| Business correction horizon | reportingDate/accountingPeriod | Quyết định được sửa kỳ nào |

Nếu grace=10 phút mà window state bị xóa sau 2 phút, hệ không thể áp dụng correction đúng như cam kết. Nếu dedup TTL chỉ 1 phút nhưng broker có thể replay sau một ngày, sự kiện có thể bị cộng lại dù window state vẫn mở.

### 8.1. Khi state window đã bị xóa

Không tạo state mới bằng **sum=0 rồi cộng late event** và gọi đó là tổng đầy đủ. Phải xem xét:

- Khôi phục snapshot/checkpoint của window.
- Tra phiên bản summary đã commit.
- Recompute từ nguồn có thẩm quyền.
- Ghi adjustment có version và liên kết giao dịch gốc.
- Quarantine nếu không thể xác minh dữ liệu cần sửa.

Trường hợp này khác lỗi parse. Có thể dùng reason **STATE_EXPIRED_FOR_CORRECTION** để tìm đường xử lý riêng.

### 8.2. Điều kiện giải phóng state

Ngoài watermark >= cutoff, cần kiểm tra không còn update inflight chưa commit, output cần thiết đã durable, side-output được lưu, checkpoint phục hồi được và có quy trình repair nếu nghiệp vụ yêu cầu.

Không xóa source/dedup ledger chỉ dựa trên một timer wall-clock khi vẫn còn replay/correction horizon chưa hết.

## 9. Quyết định nghiệp vụ: thời gian thực và nguồn authoritative

Không phải mọi dòng dữ liệu quá hạn đều nên bị xử lý như nhau.

| Tình huống | Lựa chọn sau grace | Vì sao |
| --- | --- | --- |
| Dashboard xu hướng doanh thu | Side output + hourly repair | Cần hiển thị nhanh nhưng vẫn đối soát |
| Hạch toán thanh toán | Sổ giao dịch và correction bắt buộc | Không mất giao dịch chỉ vì realtime window đóng |
| Cảnh báo an ninh | Không tạo alert cũ, vẫn lưu forensic | Giữ ý nghĩa điều tra |
| Telemetry best effort | Drop-with-audit nếu SLA cho phép | Giảm state/chi phí |
| Giám sát thiết bị quan trọng | Quarantine và liên hệ nguồn | Số đo quá hạn vẫn có giá trị |
| Báo cáo đã khóa sổ | Điều chỉnh trong kỳ phù hợp | Không sửa lén kỳ đã công bố |

Nếu có quyết định DROP, cần có số lượng, nguyên nhân, khoảng thời gian và tỷ lệ thiếu. **Không xuất báo cáo đã loại nhiều sự kiện hợp lệ như thể là tập dữ liệu hoàn chỉnh**.

## 10. Watermark khi có nhiều partition và dữ liệu đến không đều

Trong streaming phân tán, các partition có thể tiến ở tốc độ khác nhau:

~~~text
partition-0 watermark = 10:10
partition-1 watermark = 10:04
~~~

Nếu window operator nhận dữ liệu từ cả hai partition, không thể xem tiến độ toàn cục đã là 10:10 chỉ vì partition-0 nhanh hơn. Nhiều engine phối hợp watermark theo **tiến độ thấp nhất của các input còn hoạt động**, với cơ chế đánh dấu nguồn idle riêng.

### 10.1. Partition idle

Khi partition-1 không phát dữ liệu trong thời gian dài, watermark của nó có thể đứng yên và khiến window chưa đóng. Cơ chế **idle-source detection** có thể cho phép bỏ qua tạm thời partition đó để tiến độ hệ thống không bị đình trệ.

Nhưng nếu partition này hoạt động lại và phát event có eventTime cũ, event đó có thể bị xem là late. Cần thiết kế:

- Điều kiện đánh dấu idle, ngưỡng timeout và lúc phục hồi hoạt động.
- Quy tắc tiếp nhận event cũ sau khi nguồn hoạt động lại.
- Metric per-partition watermark lag và watermark stall.
- Không dùng watermark của partition nhanh nhất để ép đóng mọi window.
- Giữ side output/repair để xử lý các bản ghi hợp lệ quá hạn kỹ thuật.

### 10.2. Future timestamp gây đóng cửa sổ quá sớm

Một producer gửi nhầm eventTime năm 2099. Nếu watermark được tính từ timestamp lớn nhất quan sát, mốc sai này có thể đẩy watermark vượt xa, khiến hàng loạt event đúng bị loại.

Cần kiểm tra **timestamp range, clock skew và chất lượng nguồn** trước khi cho tác động lên watermark. Timestamp tương lai lỗi là **INVALID/FUTURE_EVENT_TIME**, khác với quá hạn của window. Không tự cho watermark lùi lại sau khi đã phát trong engine yêu cầu watermark đơn điệu; cần workflow phục hồi/khởi tạo lại phù hợp.

### 10.3. Backpressure và watermark

Sink chậm có thể tạo hàng đợi nhiều batch; sự kiện vẫn có eventTime cũ, trong khi thời gian chờ xử lý tăng. Cần kiểm soát queue bounded, số thao tác inflight, checkpoint và source commit để không đánh dấu message hoàn thành chỉ vì đã đưa vào buffer.

Tăng grace không nhất thiết giải quyết được sink bottleneck; cần đo latency, queue depth, watermark lag và throughput committed.

## 11. Late UPDATE và DELETE không phải chỉ cộng thêm amount

Một bản cập nhật CDC có thể đổi customerId, amount hoặc eventTime của thực thể:

~~~text
before: order-17, customer=A, 10.00 USD, eventTime=10:04
after:  order-17, customer=B, 12.00 USD, eventTime=10:06
~~~

Nếu revision mới được nguồn xác nhận:

1. Retract old contribution khỏi A/window [10:00,10:05).
2. Apply new contribution vào B/window [10:05,10:10).
3. Ghi correction hoặc output version cho cả hai nhóm.
4. Commit entity state, aggregate state và source progress nhất quán.

Nếu window cũ đã vượt grace nhưng nghiệp vụ vẫn phải sửa, không được bỏ phép retract rồi chỉ cộng phần mới. Cần một **repair run/compensation** có phiên bản và đối soát.

### 11.1. Event time khác thứ tự cập nhật

Một CDC UPDATE mới hôm nay có thể sửa giao dịch xảy ra hôm qua. Dùng **MAX(eventTime)** để xác định revision mới nhất có thể loại nhầm update mới. Hãy dựa vào source revision, log position hoặc transaction sequence trong phạm vi nguồn cho phép; dùng event time/effective time để gán group và window.

Với dữ liệu bitemporal, còn phải phân biệt **valid time** (giá/quy tắc có hiệu lực khi nào) và **system time** (hệ thống biết thay đổi khi nào). Sửa quá khứ sau grace có thể cần giữ cả lịch sử đã công bố và bản đính chính mới.

## 12. Sink output: upsert, retraction và phiên bản

Chấp nhận late event chưa có nghĩa người dùng sẽ nhìn thấy số đúng nếu sink/consumer không hiểu correction.

| Sink semantics | Hai lần công bố 10.00 rồi 15.00 | Cách dùng đúng |
| --- | --- | --- |
| Upsert snapshot | Revision 1 → revision 2 | Chỉ revision mới nhất có hiệu lực |
| Retract + insert | REMOVE 10.00, ADD 15.00 | Áp dụng cặp thay đổi một lần |
| Delta | +5.00, correctionId riêng | Cộng delta idempotent |
| Append-only snapshots | Hai record 10.00 và 15.00 | Chọn bản hiện hành, không cộng hai snapshot |
| Versioned report files | report-v1 và report-v2 | Công bố manifest/con trỏ version mới |
| Accounting adjustment | Bút toán +5.00 có tham chiếu | Không âm thầm viết đè kỳ đã chốt |

### 12.1. Crash ngay sau khi sink đã ghi

~~~text
t0  e-2 tới trong grace
t1  Aggregate A/window10:00 tăng từ 10.00 lên 15.00
t2  Sink ghi revision 2 thành công
t3  Worker crash trước khi checkpoint nguồn
t4  Broker replay e-2; watermark lúc này đã quá cutoff
~~~

Nếu chỉ xét watermark tại t4, worker có thể đưa e-2 vào too-late mặc dù nó **đã được cộng** ở t2. Cần dedup/decision ledger bền vững, idempotent sink hoặc transaction/checkpoint có phối hợp để không tạo hai tác dụng phụ mâu thuẫn.

### 12.2. Timeout không chứng minh đã rollback

Khi sink timeout, transaction có thể đã commit nhưng phản hồi mất. Trước retry, tra cứu theo **windowKey, revision, correctionId và checksum**. Nếu kết quả đã tồn tại và khớp, ghi nhận thành công. Nếu cùng key/revision có payload khác, xử lý **OUTPUT_CONFLICT**, không âm thầm ghi đè.

### 12.3. Một event có thể tác động nhiều cửa sổ

Trong hopping windows, một sự kiện có thể thuộc nhiều cửa sổ. Nếu UPDATE/DELETE sửa sự kiện đó, phải retract/apply đúng **tất cả cửa sổ bị ảnh hưởng**. Với session windows, late event có thể nối hai session và yêu cầu merge/retraction, không chỉ thêm một phần tử.

## 13. Ngày nghiệp vụ và timezone

Với báo cáo doanh thu theo ngày, cửa sổ phải gắn với **ngày kinh doanh** và múi giờ, không chỉ UTC calendar date.

~~~text
2026-11-29T16:59:59Z -> 23:59:59 ngày 29/11 tại Việt Nam
2026-11-29T17:00:00Z -> 00:00:00 ngày 30/11 tại Việt Nam
~~~

Nếu báo cáo theo Asia/Ho_Chi_Minh với cutoff nửa đêm, hai sự kiện thuộc hai ngày khác nhau. Một record phát sinh trước nửa đêm mà được xử lý ngày hôm sau vẫn thuộc ngày phát sinh nếu hợp đồng là event-time revenue.

### 13.1. Calendar window khác cửa sổ cố định 24 giờ

Ở vùng có DST, ngày lịch có thể dài 23 hoặc 25 giờ. Ví dụ:

~~~java
import java.time.Duration;
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneId;

ZoneId zone = ZoneId.of("America/New_York");
LocalDate day = LocalDate.of(2026, 11, 1);
Instant start = day.atStartOfDay(zone).toInstant();
Instant end = day.plusDays(1).atStartOfDay(zone).toInstant();

System.out.println(Duration.between(start, end).toHours());
// 25 trong ngày DST kết thúc ở New York.
~~~

Duration.ofDays(1) luôn là 24 giờ, không tự đại diện một ngày địa phương có DST. Với business cutoff 06:00 hoặc lịch ca đặc biệt, phải dùng **business calendar** và policy version riêng.

### 13.2. Ngày giao dịch khác ngày kế toán

Một giao dịch hợp lệ có thể phát sinh ngày 29/11 nhưng ghi sổ ngày 30/11. Báo cáo ngày giao dịch có thể dùng paidAt/occurredAt, còn báo cáo kế toán dùng posting date theo nguồn có thẩm quyền. Late-data cutoff của stream không tự quyết định được phép sửa kỳ kế toán đã khóa.

## 14. Batch backfill, repair và full recomputation

Một batch lịch sử có thể xử lý dữ liệu sáu tháng trước theo **snapshot và kỳ dữ liệu được chỉ định**. Không nên coi toàn bộ dữ liệu là quá hạn chỉ vì Instant.now() cách eventTime sáu tháng.

### 14.1. Quy trình sửa dữ liệu quá hạn

~~~mermaid
flowchart LR
    A["Too-late side output"] --> B["Repair queue bền vững"]
    B --> C["Truy authoritative snapshot + dedup"]
    C --> D["Recompute affected window / chứng minh delta"]
    D --> E["Đối soát count, sum, currency"]
    E --> F["Publish version / adjustment"]
    F --> G["Đánh dấu repair committed"]
~~~

Một repair run nên lưu event identity, source position, window/key/currency, policyVersion, sourceSnapshotId, runId, outputVersion và cơ chế xác định lại kết quả khi retry.

### 14.2. Replacement khác delta

Báo cáo realtime có tổng 22.00 USD; sau đối soát batch authoritative, tổng đúng là 24.50 USD.

- **Full replacement:** công bố snapshot 24.50 thay snapshot 22.00.
- **Delta có chứng minh:** phát correction +2.50 với idempotency key nếu không có thay đổi khác.

Không cộng 22.00 + 24.50 thành 46.50. Với UPDATE/DELETE/chuyển nhóm phải tính delta từ before/after hoặc recompute đầy đủ theo snapshot.

### 14.3. Side-output sink bị lỗi

Một sự kiện too-late đã được chọn chuyển repair nhưng ghi vào queue thất bại thì chưa thể coi là đã giải quyết. Cần retry/idempotency, transaction/outbox hoặc checkpoint phù hợp; không commit nguồn vượt qua bản ghi cần bảo toàn.

## 15. Cách chọn grace dựa trên dữ liệu và SLO

Không có một con số 2, 10 hay 30 phút dùng cho mọi hệ thống. Cần đo độ trễ thực tế và mô phỏng watermark trên dữ liệu đại diện.

### 15.1. Đo gì?

- receivedAt − eventTime với nguồn có đồng hồ đáng tin: p50/p95/p99/p99.9.
- Watermark lag, watermark stall và chênh giữa các partition.
- Tỷ lệ WINDOW_OPEN, LATE_CORRECTION, TOO_LATE, DUPLICATE.
- Active key-windows, state bytes, checkpoint size và restore duration.
- Tải correction lên sink và số output revisions/window.
- Repair backlog, oldest pending event và thời gian xử lý repair.
- Mức lệch giữa realtime results với authoritative batch.

Nếu p99 độ trễ nguồn→nhận là sáu phút, grace một phút có thể tạo nhiều record quá hạn. Tuy nhiên, **không thể suy chính xác tỷ lệ TOO_LATE chỉ từ p99 lag**, vì quyết định còn phụ thuộc watermark, windowEnd và tiến độ từng partition.

### 15.2. Chi phí tăng grace

Grace lớn hơn làm window state tồn tại lâu, có thể tăng RAM/disk, số checkpoint bytes, restore time và lượng correction. Nếu số key lớn hoặc hot key skew, chi phí có thể tăng đáng kể.

Cần cân bằng **latency SLO, completeness, state budget, sink capability, correction cost và business correction horizon**. Không tăng grace chỉ để metric dropped giảm trong khi state store mất ổn định.

### 15.3. Thay đổi chính sách phải có phiên bản

Nếu một run dùng grace=2 phút và run khác dùng 20 phút, chúng có thể phân loại cùng nguồn thành những tập khác nhau. Hãy lưu **latePolicyVersion**, window definition, timezone/cutoff và watermark strategy. Backfill hay đổi policy cần provenance và đối soát; không âm thầm sửa kết quả đã công bố.

## 16. Quan sát, chỉ số và bất biến

| Metric | Ý nghĩa |
| --- | --- |
| events_received_total | Số occurrence nguồn nhận được |
| events_invalid_time_total | Timestamp không hợp lệ |
| events_window_open_total | Được áp dụng khi cửa sổ còn mở |
| events_late_accepted_total | Được áp dụng trong grace |
| events_too_late_total | Vượt cutoff kỹ thuật |
| events_duplicate_total | Replay trùng được nhận diện |
| events_dropped_total | Bị loại theo chính sách |
| events_quarantined_total | Cách ly chờ kiểm tra |
| corrections_committed_total | Output revision đã commit |
| repair_queue_size / oldest_repair_age | Backlog và độ tuổi pending |
| watermark_lag_seconds | Tiến độ watermark theo engine |
| active_window_state_bytes | Dung lượng keyed/window state |
| checkpoint_age_seconds | Tuổi checkpoint bền vững |
| state_expired_for_correction_total | State cũ không còn khi cần sửa |
| future_event_clock_skew_total | Timestamp tương lai bất thường |

### 16.1. Bất biến số occurrence

Khi một occurrence chỉ thuộc một nhánh, và không có pending:

\[
N_{\mathrm{received}} =
N_{\mathrm{windowOpen}}+
N_{\mathrm{lateAccepted}}+
N_{\mathrm{tooLate}}+
N_{\mathrm{duplicate}}+
N_{\mathrm{invalid}}.
\]

Trong ví dụ:

\[
5=2+1+1+1+0.
\]

Count của các tumbling windows đã áp dụng:

\[
N_{\mathrm{applied}}
=\sum_{window,key}count(window,key)=3.
\]

Amount đã áp dụng = **22.00 USD**, trong khi tổng bốn sự kiện unique hợp lệ = **24.50 USD**. Chênh **2.50 USD** phải được giải thích bởi e-3 quá hạn và tình trạng repair. Không tự công bố số 22.00 như số liệu toàn bộ khi nguồn authoritative yêu cầu đầy đủ.

### 16.2. Đối soát theo cửa sổ

Grand total bằng nhau không chứng minh từng cửa sổ đúng, nhất là khi nhầm receivedAt với eventTime. Cần so **(windowStart,groupKey,currency,policyVersion)** và số correction. Với hopping windows, một event có thể được gán vào nhiều cửa sổ; tổng count theo windows phải so với **số lần gán event–window**, không phải unique event count.

Metric không nên mang raw eventId/customerId làm nhãn cho mọi record vì cardinality và dữ liệu nhạy cảm; giữ trace chi tiết trong audit có phân quyền.

## 17. Lỗi thiết kế thường gặp

**Lấy receivedAt − eventTime > grace làm tiêu chí duy nhất.** Đây là độ trễ thu nhận, không phải thuật toán watermark/window.

**Dùng processingTime thay eventTime.** Retry cùng event làm đổi window.

**Coi out-of-order là too-late.** Window vẫn có thể mở dù nhận thứ tự đảo.

**Nhầm cận [start,end).** Event đúng tại end thuộc window mới.

**Không định nghĩa watermark đúng cutoff.** Hai worker có thể phân loại khác nhau.

**Trộn INVALID_EVENT_TIME với TOO_LATE.** Không phân biệt lỗi nguồn với quá hạn.

**Drop không audit.** Dashboard báo đầy đủ dù loại dữ liệu hợp lệ.

**Chấp nhận correction nhưng consumer cộng nhiều snapshot.** 10.00 + 15.00 bị hiểu thành 25.00.

**Dedup TTL hết trước replay horizon.** Cùng event được áp dụng lại.

**Xóa state khi còn correction inflight.** Kết quả và checkpoint không nhất quán.

**Xử lý UPDATE như INSERT.** Quên retract nhóm/window cũ.

**Ép watermark theo partition nhanh nhất.** Partition chậm bị loại hàng loạt.

**Không kiểm soát future timestamp.** Một record sai đẩy watermark quá xa.

**Không đo state sau khi tăng grace.** Checkpoint và restore kéo dài.

**Quên timezone/cutoff.** Doanh thu bị chuyển sang ngày khác.

**Không có owner cho side-output backlog.** Event không bị drop nhưng cũng không bao giờ được repair.

## 18. Ma trận kiểm thử và fault injection

| Test | Điều kiện | Kỳ vọng |
| --- | --- | --- |
| T01 | Window [10:00,10:05), wm=10:04:59.999 | WINDOW_OPEN |
| T02 | wm đúng 10:05, grace 2 phút | LATE_CORRECTION theo quy tắc bài |
| T03 | wm=10:06:59.999, grace 2 phút | LATE_CORRECTION |
| T04 | wm đúng cutoff 10:07 | TOO_LATE |
| T05 | Grace=0, wm đúng end | TOO_LATE |
| T06 | EventTime đúng 10:05:00 | Thuộc window [10:05,10:10) |
| T07 | Out-of-order nhưng window còn mở | Được áp dụng |
| T08 | Received lag lớn, wm vẫn trước end | Không tự drop |
| T09 | Event time null/invalid | INVALID_EVENT_TIME |
| T10 | Future timestamp cực xa | Clock-skew check, không đẩy watermark |
| T11 | Replay e-2 sau cutoff | DUPLICATE, không double count |
| T12 | Cùng ID, amount khác | EVENT_ID_CONFLICT |
| T13 | Replay e-3 too-late | Không tạo hai repair cases |
| T14 | Late correction version 2 gửi hai lần | Idempotent sink |
| T15 | Sink timeout sau commit | Reconcile bằng revision/correctionId |
| T16 | Window state mất trước correction | STATE_EXPIRED, repair |
| T17 | Dedup TTL ngắn hơn replay horizon | Phát hiện double-apply risk |
| T18 | Watermark nhiều partition khác nhau | Không lấy watermark lớn nhất |
| T19 | Idle partition trở lại | Theo chính sách idleness |
| T20 | Watermark giảm trong Java demo | Từ chối regression |
| T21 | Hopping window | Đối soát assignment count |
| T22 | UPDATE chuyển customer/window | Retract old, apply new |
| T23 | DELETE sau kỳ đã chốt | Adjustment/repair hợp đồng |
| T24 | Ranh giới ngày VN tại UTC 17:00 | Đúng business date |
| T25 | Ngày DST dài 25 giờ | Calendar window không giả 24 giờ |
| T26 | Batch backfill event sáu tháng trước | Không tự drop do now |
| T27 | Thay grace/timezone giữa runs | Policy version và đối soát |
| T28 | 5 occurrences mẫu | Routes 2/1/1/1, accepted amount 22.00 |
| T29 | 4 logical events | Source total 24.50, chênh 2.50 |
| T30 | Side-output write lỗi | Không checkpoint giả hoàn tất |
| T31 | Crash sau sink write trước source commit | Replay không double apply |
| T32 | Backpressure tạo queue lớn | Bounded queue và tiến độ đúng |
| T33 | Hai correction cùng revision khác payload | OUTPUT_CONFLICT |
| T34 | Tăng grace khi cardinality cao | Benchmark resource và recovery |
| T35 | Repair backlog vượt SLA | Alert và escalation |

### 18.1. Kiểm thử đúng các cận

Ngoài dữ liệu thường, cần kiểm thử **wm=end−1ns**, **wm=end**, **wm=cutoff−1ns**, **wm=cutoff**, cùng event đúng tại windowEnd. Nếu engine chỉ hỗ trợ millisecond, kiểm thử ở precision thật và không tự kỳ vọng nanosecond được bảo toàn mọi nơi.

## 19. Bài tập vận dụng: giao dịch quá hạn nhưng không mất tiền

Một pipeline:

~~~text
Kafka -> validate/normalize -> dedup eventId
      -> event-time window 5 phút + grace 2 phút
      -> sum BigDecimal theo (customerId,currency,window)
      -> upsert dashboard
      -> too-late side output -> repair batch
~~~

Giả định paidAt là event time có thẩm quyền; receivedAt chỉ dùng cho metric. Dashboard realtime chấp nhận kết quả sơ bộ, nhưng báo cáo tài chính cuối cùng phải bao gồm mọi giao dịch hợp lệ.

**Yêu cầu:**

1. Thiết kế schema event gồm eventId, source position, paidAt, receivedAt, currency, amount, schemaVersion.
2. Xác định ngưỡng WINDOW_OPEN, LATE_CORRECTION, TOO_LATE với phép so sánh chính xác.
3. Định nghĩa sink hỗ trợ upsert/retraction theo window revision.
4. Giải thích replay e-2 sau cutoff phải là DUPLICATE, không apply lại hay tạo side output mới.
5. Chọn side output, quarantine hay repair cho e-3 quá hạn, dựa trên yêu cầu tài chính.
6. Định nghĩa state TTL, dedup TTL, broker retention và audit retention tách nhau.
7. Mô tả partition idle, future timestamp, backpressure và watermark skew.
8. Với CDC UPDATE thay paidAt/customerId, thiết kế retract old và apply new.
9. Đưa ra checkpoint/transaction hoặc idempotent sink cho crash sau write trước commit.
10. Thiết kế batch repair với runId, snapshot, policyVersion, outputVersion và đối soát.
11. Đo late accepted, too late, dropped, correction count và repair backlog.
12. Đánh giá khi grace tăng từ 2 lên 20 phút: tài nguyên, completeness và latency.
13. Viết test cho grace=0 và watermark đúng cutoff.
14. So kết quả realtime 22.00 với authoritative 24.50 USD trên cùng snapshot.

### 19.1. Bài tập Java mở rộng

Từ LateWindowExample:

- Bổ sung reasonCode và latePolicyVersion vào Decision.
- Viết side-output sink idempotent theo eventId.
- Lưu seen/tooLate qua một interface state store bền vững.
- Tạo output revisions trong nhánh LATE_CORRECTION.
- Thêm test wm=end, wm=cutoff và epoch âm.
- Thử ID conflict và replay sau restore.
- Thêm nhiều currency vào dữ liệu nhưng không trộn currency khi đối soát.
- Xây dựng batch recompute cửa sổ 10:00 từ nguồn authoritative.

## 20. Checklist trước khi triển khai

- [ ] Phân biệt event time, ingestion time, processing time.
- [ ] Cửa sổ [start,end), grace, cutoff và phép so sánh ranh giới đã được công bố.
- [ ] Đã kiểm tra watermark/allowed lateness thực tế của framework.
- [ ] Có route tách WINDOW_OPEN, LATE_CORRECTION, TOO_LATE, DUPLICATE, INVALID.
- [ ] Chủ nghiệp vụ chấp thuận KEEP, CORRECT, SIDE_OUTPUT, QUARANTINE hoặc DROP.
- [ ] Không đánh mất giao dịch quan trọng chỉ vì realtime window đóng.
- [ ] Sink hỗ trợ revision/upsert/retraction hoặc workflow repair tương đương.
- [ ] Dedup/correction ledger chịu được retry qua ranh giới cutoff.
- [ ] State TTL tương thích với grace, replay horizon và correction horizon.
- [ ] Source/state/sink/side-output commit có recovery và idempotency.
- [ ] Đã xử lý clock skew, future timestamps, watermark stalls, partition idle và backpressure.
- [ ] Có timezone, business cutoff và policy version nếu dùng business calendar.
- [ ] Batch backfill không phân loại theo wall-clock của worker.
- [ ] Có metric, audit, repair owner và alert backlog.
- [ ] Đối soát theo window, key, currency và authoritative snapshot.
- [ ] Đã test cutoff equality, zero grace, UPDATE/DELETE, crash và nhiều partition.

**Kết luận:** Quy tắc giữ hoặc loại dữ liệu vượt độ trễ cho phép phải dựa trên **ngữ nghĩa nghiệp vụ**, **event-time window**, **watermark** và **grace/cutoff có quy ước rõ**, không chỉ lấy thời gian nhận trừ thời gian phát sinh. Sự kiện còn trong grace có thể tạo correction; sự kiện quá cutoff có thể cần side output, batch repair hoặc điều chỉnh có audit. Trong DATA_PROCESSING, kết hợp Java Instant/Duration, Collections, Stream API với state TTL, dedup, checkpoint, idempotent sink và đối soát giúp pipeline batch, streaming và phân tán giữ đúng dữ liệu khi có late events.
