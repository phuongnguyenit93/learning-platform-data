# Điều khiển đồng hồ để kiểm thử cửa sổ và dữ liệu đến trễ

Một pipeline **DATA_PROCESSING** có thể nhận các sự kiện bán hàng không đúng thứ tự, tính doanh thu theo cửa sổ 5 phút, join với danh mục sản phẩm rồi ghi kết quả tổng hợp. Sự kiện phát sinh lúc 10:02 có thể chỉ được xử lý lúc 10:07 vì mạng chậm. Nếu bài kiểm thử dùng thời gian máy thật và chờ `Thread.sleep()`, kết quả dễ thay đổi theo tốc độ CI, lịch thực thi luồng hoặc thời điểm chạy test.

Giải pháp là **kiểm soát nguồn thời gian một cách tường minh**. Với quy tắc dựa vào thời gian hiện tại, truyền `java.time.Clock` vào thành phần cần kiểm thử. Với cửa sổ **event time**, truyền timestamp trong bản ghi và chủ động điều khiển **watermark** (tiến trình thời gian sự kiện) trong bộ kiểm thử. Hai cơ chế này khác nhau và không thay thế lẫn nhau.

Bài thuộc chương **Kiểm thử**, áp dụng cho các pipeline chuẩn hóa, lọc, biến đổi, gom nhóm, join và tổng hợp bằng Java Collections/Stream API, cả xử lý batch và streaming. Mục tiêu là viết test có thể lặp lại cho **ranh giới cửa sổ, sự kiện đến trễ, thời gian chờ, trạng thái và kết quả cuối**, đồng thời hiểu giới hạn của đồng hồ giả khi chuyển sang Apache Flink, Spark hoặc ứng dụng bất đồng bộ.

## 1. Trước tiên phải xác định loại thời gian đang kiểm thử

| Khái niệm | Nguồn thời gian | Dùng cho việc gì? | Điều khiển trong test |
| --- | --- | --- | --- |
| **Event time** | Timestamp nghiệp vụ đi cùng bản ghi, ví dụ `order.occurredAt`. | Gom nhóm theo thời điểm sự kiện thực sự xảy ra. | Tạo event với `Instant` cố định, kể cả gửi sai thứ tự. |
| **Processing time** | Đồng hồ khi worker thực thi xử lý. | Timeout nghiệp vụ, TTL theo thời điểm xử lý, kích hoạt theo thời gian thực thi. | Tiêm `Clock.fixed` hoặc một `Clock` có thể tiến thời gian. |
| **Ingestion time** | Thời điểm bản ghi vào hệ thống hoặc broker. | Đo độ trễ nhập dữ liệu, SLA nguồn. | Gán timestamp nhập rõ ràng, tách khỏi event time. |
| **Watermark** | Tín hiệu logic về tiến triển event time của luồng. | Quyết định thời điểm cửa sổ có thể phát kết quả, dọn state, phân loại sự kiện muộn. | Gửi watermark do test quy định qua API hoặc test harness của engine. |
| **Deadline/elapsed time** | Mốc hạn và bộ đo khoảng thời gian. | Giới hạn chờ I/O, ngắt tác vụ, kiểm thử retry. | Dùng scheduler/clock giả hỗ trợ tác vụ đó; không mặc định `Clock` chi phối mọi timeout. |

Ví dụ cùng một đơn hàng:

```text
eventTime      = 2026-11-29T10:02:00Z  (thời điểm đặt hàng)
ingestionTime  = 2026-11-29T10:06:00Z  (vào hệ thống)
processingTime = 2026-11-29T10:07:00Z  (worker xử lý)
watermark      = 2026-11-29T10:05:00Z  (tiến trình event time hiện tại)
```

Sự kiện có `eventTime` 10:02 thuộc cửa sổ 10:00–10:05 dù được nhận lúc 10:06 và xử lý lúc 10:07. Việc nó còn được chấp nhận hay đã quá trễ phụ thuộc **watermark và chính sách allowed lateness**, không thể kết luận chỉ từ chênh lệch giữa `Instant.now()` và `eventTime`.

### Quy ước cửa sổ phải viết rõ

Với tumbling window 5 phút, dùng khoảng **đầu đóng, cuối mở**: `[10:00, 10:05)`.

- Event lúc **10:00:00.000** thuộc cửa sổ 10:00–10:05.
- Event lúc **10:04:59.999** vẫn thuộc cửa sổ 10:00–10:05.
- Event lúc **10:05:00.000** thuộc cửa sổ kế tiếp 10:05–10:10.
- Nếu cửa sổ được gắn với `Instant` UTC, kết quả không phụ thuộc múi giờ của máy chạy test.
- Với sliding/session window, quy tắc membership khác; phải định nghĩa độ dài, bước trượt hoặc khoảng gap trước khi viết test.

## 2. Vì sao test dựa vào thời gian thật thường không ổn định?

Ví dụ đáng tránh:

```java
long deadline = System.currentTimeMillis() + 1_000;
Thread.sleep(1_050);
assertTrue(System.currentTimeMillis() >= deadline);
```

Bài test này phụ thuộc lịch CPU, hiệu năng máy và scheduler. Nếu phải tạo hàng trăm tình huống timestamp, test chạy rất chậm. Nguy hiểm hơn, một bài test có thể **đạt** dù thuật toán xử lý event-time bị sai vì chỉ quan sát thời gian thực trôi qua.

Những nguyên nhân gây test dễ lỗi ngẫu nhiên:

- Dùng `Instant.now()` hoặc `LocalDateTime.now()` trực tiếp trong business logic làm thời gian khó kiểm soát.
- Dùng `Thread.sleep()` để chờ cửa sổ mà không biết watermark đã tiến hay chưa.
- Đồng nhất “đã qua 5 phút ngoài đời” với “watermark đã đi qua cuối cửa sổ”.
- Test chạy ở múi giờ địa phương, trong khi dữ liệu được ghi theo UTC hoặc theo giờ có DST.
- Dùng mốc thời gian làm tròn không nhất quán: phút, giây, mili giây, nanô giây.
- Phát sự kiện bằng nhiều luồng rồi khẳng định thứ tự thực thi luôn giống thứ tự gọi gửi.

Nguyên tắc là tách **logic biến đổi thuần túy** khỏi các tác dụng phụ (đọc đồng hồ, chờ scheduler, I/O, cập nhật watermark). Sau đó test bằng những input và mốc thời gian xác định.

## 3. Kiểm soát processing time bằng `java.time.Clock`

Java cung cấp `Clock` để các thành phần phụ thuộc thời gian hiện tại có thể dùng đồng hồ do caller truyền vào. Production dùng `Clock.systemUTC()`; test dùng `Clock.fixed(...)`.

Ví dụ quy tắc nghiệp vụ: một bản ghi bị coi là quá cũ nếu tuổi của nó **lớn hơn 10 phút** tại thời điểm kiểm tra. Bản ghi mang timestamp tương lai bị gắn trạng thái riêng để không vô tình cho qua dữ liệu sai đồng hồ.

```java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.util.Objects;

public final class FreshnessPolicy {
    public enum Status { FRESH, EXPIRED, FUTURE_TIMESTAMP }

    private final Clock clock;
    private final Duration maxAge;

    public FreshnessPolicy(Clock clock, Duration maxAge) {
        this.clock = Objects.requireNonNull(clock);
        this.maxAge = Objects.requireNonNull(maxAge);
        if (maxAge.isNegative()) {
            throw new IllegalArgumentException("maxAge must be >= 0");
        }
    }

    public Status evaluate(Instant eventTime) {
        Objects.requireNonNull(eventTime);
        Duration age = Duration.between(eventTime, clock.instant());

        if (age.isNegative()) {
            return Status.FUTURE_TIMESTAMP;
        }
        return age.compareTo(maxAge) > 0
                ? Status.EXPIRED
                : Status.FRESH;
    }
}
```

Cách dùng trong ứng dụng và trong kiểm thử:

```java
Clock productionClock = Clock.systemUTC();
FreshnessPolicy production = new FreshnessPolicy(
        productionClock, Duration.ofMinutes(10));

Clock testClock = Clock.fixed(
        Instant.parse("2026-11-29T10:10:00Z"),
        java.time.ZoneOffset.UTC);

FreshnessPolicy underTest = new FreshnessPolicy(
        testClock, Duration.ofMinutes(10));

// Tại thời điểm test: tuổi đúng 10 phút vẫn FRESH.
assertEquals(FreshnessPolicy.Status.FRESH,
        underTest.evaluate(Instant.parse("2026-11-29T10:00:00Z")));
```

Ở đoạn cuối, `assertEquals` đến từ JUnit 5; ví dụ này là đoạn trích đặt trong phương thức test. Tất cả lời gọi `clock.instant()` trả về một thời điểm đã chọn, nên không cần ngủ hoặc hy vọng test đúng thời điểm.

**Chú ý:** `Clock.fixed` là đồng hồ đứng yên, không tự tăng khi test chạy. `Clock.offset(base, duration)` chỉ tạo đồng hồ lệch tương đối so với `base`; nếu `base` là đồng hồ hệ thống, thời gian vẫn trôi. `Clock.tick(...)` làm tròn nhịp quan sát; không có nghĩa test có thể chủ động phát tín hiệu cho scheduler.

### Test các ranh giới với JUnit 5

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneOffset;
import org.junit.jupiter.api.Test;

class FreshnessPolicyTest {
    private static final Instant NOW =
            Instant.parse("2026-11-29T10:10:00Z");

    private final FreshnessPolicy policy =
            new FreshnessPolicy(
                    Clock.fixed(NOW, ZoneOffset.UTC),
                    Duration.ofMinutes(10));

    @Test
    void exactlyTenMinutesIsStillFresh() {
        assertEquals(FreshnessPolicy.Status.FRESH,
                policy.evaluate(NOW.minus(Duration.ofMinutes(10))));
    }

    @Test
    void oneMillisecondBeyondLimitIsExpired() {
        assertEquals(FreshnessPolicy.Status.EXPIRED,
                policy.evaluate(
                        NOW.minus(Duration.ofMinutes(10))
                                .minusMillis(1)));
    }

    @Test
    void futureTimestampIsNotSilentlyAccepted() {
        assertEquals(FreshnessPolicy.Status.FUTURE_TIMESTAMP,
                policy.evaluate(NOW.plusMillis(1)));
    }
}
```

Các test xác minh **dấu so sánh tại ranh giới** (ở đây `> 10 phút` mới quá hạn) chứ không chỉ kiểm tra hai trường hợp cách xa ngưỡng.

## 4. Đồng hồ có thể tiến thời gian: kiểm thử nhiều giai đoạn không ngủ

Khi cần mô phỏng “trước hạn → đúng hạn → sau hạn” trong cùng một test, có thể tạo `MutableClock`. Cần giữ việc thay đổi thời gian có kiểm soát, tránh chia sẻ giữa các test song song.

```java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneId;
import java.util.Objects;
import java.util.concurrent.atomic.AtomicReference;

public final class MutableClock extends Clock {
    private final AtomicReference<Instant> current;
    private final ZoneId zone;

    public MutableClock(Instant initial, ZoneId zone) {
        this(new AtomicReference<>(Objects.requireNonNull(initial)),
                Objects.requireNonNull(zone));
    }

    private MutableClock(AtomicReference<Instant> current, ZoneId zone) {
        this.current = current;
        this.zone = zone;
    }

    @Override
    public ZoneId getZone() {
        return zone;
    }

    @Override
    public Clock withZone(ZoneId newZone) {
        return new MutableClock(current, Objects.requireNonNull(newZone));
    }

    @Override
    public Instant instant() {
        return current.get();
    }

    public void advance(Duration duration) {
        Objects.requireNonNull(duration);
        if (duration.isNegative()) {
            throw new IllegalArgumentException("Cannot go backwards");
        }
        current.updateAndGet(now -> now.plus(duration));
    }
}
```

Ví dụ:

```java
MutableClock clock = new MutableClock(
        Instant.parse("2026-11-29T10:00:00Z"),
        java.time.ZoneOffset.UTC);

FreshnessPolicy policy = new FreshnessPolicy(
        clock, Duration.ofMinutes(10));

Instant occurredAt = clock.instant();
assertEquals(FreshnessPolicy.Status.FRESH,
        policy.evaluate(occurredAt));

clock.advance(Duration.ofMinutes(10));
assertEquals(FreshnessPolicy.Status.FRESH,
        policy.evaluate(occurredAt));

clock.advance(Duration.ofMillis(1));
assertEquals(FreshnessPolicy.Status.EXPIRED,
        policy.evaluate(occurredAt));
```

`AtomicReference` bảo đảm việc đọc/thay đổi `Instant` giữa các luồng là nguyên tử, nhưng điều đó **không tự tạo scheduler ảo** và không bảo đảm thứ tự thực thi các task bên ngoài. Đối với test đơn vị, tốt nhất giữ một đồng hồ riêng cho mỗi test và không thay đổi nó từ nhiều thread trừ khi đang chủ động kiểm thử cạnh tranh.

Một hạn chế quan trọng: truyền `MutableClock` vào code nghiệp vụ **không** khiến `Thread.sleep`, `CompletableFuture.orTimeout`, `ScheduledExecutorService` hoặc timeout HTTP tự tiến nhanh. Những cơ chế này dựa trên scheduler/bộ đếm thời gian riêng; nếu cần giả lập, phải tách scheduler thành dependency có thể điều khiển, sử dụng công cụ virtual time thích hợp hoặc chạy integration test có timeout thật.

## 5. Event time khác đồng hồ hệ thống: cần điều khiển watermark

Đối với window trên **event time**, tăng `MutableClock` của ứng dụng từ 10:05 lên 10:10 không làm cửa sổ tự đóng nếu thuật toán chưa nhận watermark mới. Ngược lại, có thể thử watermark 10:10 ngay lập tức dù processing clock vẫn là 10:00.

Đặt một hợp đồng kiểm thử đơn giản:

- Cửa sổ cố định 5 phút `[start, end)`, căn theo mốc UTC.
- Watermark được cấp từ ngoài, tăng đơn điệu và cho biết tiến trình event time.
- Khi `watermark >= end`, phát **ON_TIME** cho cửa sổ đã có dữ liệu.
- Cho phép cập nhật muộn trong khi `watermark < end + 2 phút`.
- Khi `watermark >= end + 2 phút`, phát **FINAL**, dọn trạng thái cửa sổ; các bản ghi mới cho cửa sổ đó bị từ chối là **TOO_LATE**.
- Một sự kiện được coi là **LATE_ACCEPTED** khi cửa sổ đã phát ON_TIME nhưng chưa qua mốc FINAL. Không có cơ chế tự động khử trùng lặp trong mô hình nhỏ này.

Đây là **ngữ nghĩa minh họa do bài test định nghĩa**. Không suy ra rằng Flink và Spark luôn phát chính xác các loại message ON_TIME/UPDATE/FINAL như vậy; engine thực có cách kích hoạt, output mode và dọn trạng thái khác nhau.

### Bảng diễn tiến kỳ vọng

| Hành động | Watermark | Cửa sổ event time | Kết quả |
| --- | --- | --- | --- |
| Nhận A: 10:01, 100 đồng | Chưa tiến | 10:00–10:05 | Nhận, tổng tạm thời 100. |
| Nhận B: 10:04, 50 đồng | Chưa tiến | 10:00–10:05 | Nhận, tổng tạm thời 150. |
| Tiến watermark tới 10:05 | 10:05 | 10:00–10:05 | Phát ON_TIME = 150. |
| Nhận C: 10:02, 30 đồng | 10:05 | 10:00–10:05 | LATE_ACCEPTED, phát UPDATE = 180. |
| Tiến watermark tới 10:07 | 10:07 | 10:00–10:05 | Phát FINAL = 180, giải phóng state. |
| Nhận D: 10:03, 20 đồng | 10:07 | 10:00–10:05 | TOO_LATE, không cộng thêm. |
| Nhận E: 10:05, 40 đồng | 10:07 | 10:05–10:10 | Nhận vào cửa sổ kế tiếp. |

Điểm cần nhìn ra: **C đến trễ so với watermark và đã qua mốc đóng lần đầu**, nhưng vẫn nằm trong khoảng được phép cập nhật. D đến sau mốc cuối cùng nên bị loại. E có event time đúng 10:05 nên thuộc cửa sổ khác.

## 6. Ví dụ Java 17: bộ tính cửa sổ có watermark do test điều khiển

Để thực hành logic cốt lõi mà chưa phụ thuộc Flink/Spark, tạo một bộ tổng hợp đơn giản theo `customerId`. Nó giữ tổng số tiền theo `[start, end)` và **chỉ thay đổi thời gian logic khi caller gọi `advanceWatermark`**. Mã dùng `long` (đơn vị tiền nhỏ nhất, ví dụ đồng hoặc cents tùy hệ thống) để tránh lỗi làm tròn số thực.

```java
import java.time.Duration;
import java.time.Instant;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Optional;
import java.util.Set;

public final class EventTimeWindow {
    public record Event(String customerId, Instant occurredAt, long amount) {}
    public record Key(String customerId, Instant start) {}
    public enum Phase { ON_TIME, UPDATE, FINAL }
    public enum Disposition { ACCEPTED, LATE_ACCEPTED, TOO_LATE }
    public record Output(Key key, long total, Phase phase) {}
    public record IngestResult(
            Disposition disposition, Optional<Output> update) {}

    private final Duration windowSize;
    private final Duration allowedLateness;
    private final Map<Key, Long> sums = new HashMap<>();
    private final Set<Key> initiallyEmitted = new HashSet<>();
    private Instant watermark = Instant.MIN;

    public EventTimeWindow(Duration windowSize, Duration allowedLateness) {
        this.windowSize = Objects.requireNonNull(windowSize);
        this.allowedLateness = Objects.requireNonNull(allowedLateness);
        if (windowSize.isZero() || windowSize.isNegative()
                || windowSize.toMillis() <= 0
                || allowedLateness.isNegative()) {
            throw new IllegalArgumentException("Invalid window configuration");
        }
    }

    private Instant windowStart(Instant eventTime) {
        long sizeMillis = windowSize.toMillis();
        long bucket = Math.floorDiv(eventTime.toEpochMilli(), sizeMillis);
        return Instant.ofEpochMilli(Math.multiplyExact(bucket, sizeMillis));
    }

    public IngestResult ingest(Event event) {
        Objects.requireNonNull(event);
        Objects.requireNonNull(event.customerId());
        Objects.requireNonNull(event.occurredAt());

        Key key = new Key(event.customerId(), windowStart(event.occurredAt()));
        Instant end = key.start().plus(windowSize);

        if (!watermark.isBefore(end.plus(allowedLateness))) {
            return new IngestResult(
                    Disposition.TOO_LATE, Optional.empty());
        }

        long newTotal = sums.merge(key, event.amount(), Math::addExact);

        if (initiallyEmitted.contains(key)) {
            return new IngestResult(
                    Disposition.LATE_ACCEPTED,
                    Optional.of(new Output(key, newTotal, Phase.UPDATE)));
        }

        return new IngestResult(Disposition.ACCEPTED, Optional.empty());
    }

    public List<Output> advanceWatermark(Instant next) {
        Objects.requireNonNull(next);
        if (next.isBefore(watermark)) {
            throw new IllegalArgumentException("Watermark must be monotonic");
        }
        watermark = next;

        List<Output> emitted = new ArrayList<>();
        // Copy để có thể xóa state khi đang duyệt.
        for (Map.Entry<Key, Long> entry :
                new ArrayList<>(sums.entrySet())) {

            Key key = entry.getKey();
            Instant end = key.start().plus(windowSize);
            long total = entry.getValue();

            if (!watermark.isBefore(end.plus(allowedLateness))) {
                emitted.add(new Output(key, total, Phase.FINAL));
                sums.remove(key);
                initiallyEmitted.remove(key);
            } else if (!watermark.isBefore(end)
                    && initiallyEmitted.add(key)) {
                emitted.add(new Output(key, total, Phase.ON_TIME));
            }
        }
        return emitted;
    }
}
```

Các giả định của ví dụ:

- `windowSize` được khai báo theo **bội số mili giây dương**; sự kiện và mốc thời gian sử dụng nằm trong phạm vi biểu diễn được bằng epoch milliseconds. Với ứng dụng cần chính xác đến nanô giây, phải thay phép nhóm bucket.
- Bảng `HashMap` không bảo đảm **thứ tự phát output** khi nhiều cửa sổ đóng cùng lúc; test nên so sánh theo key, phase và giá trị thay vì dựa vào thứ tự duyệt map.
- Đoạn mã **không** xử lý deduplication, transaction, nguồn phân tán, event-time timer của engine hay watermark theo từng partition. Mục tiêu là kiểm thử logic nghiệp vụ trong một tiến trình.
- Khi watermark nhảy thẳng qua `end + allowedLateness`, ví dụ phát `FINAL` ngay mà có thể không phát `ON_TIME` trước. Quy tắc này được định nghĩa rõ để tránh sự nhập nhằng trong test.
- Một cửa sổ **không có bất kỳ sự kiện nào** sẽ không phát output; nếu nghiệp vụ cần kết quả 0 cho khoảng thời gian vắng dữ liệu, phải tạo cửa sổ rỗng theo lịch riêng.

Điều cần phân biệt: `ingest` nhận `Event.occurredAt` từ dữ liệu, còn `advanceWatermark` nhận tín hiệu **logic** từ test. Không dòng nào gọi `Instant.now()` hay `sleep()`.

## 7. JUnit 5: kiểm thử cửa sổ, đến trễ và ranh giới chính xác

Với lớp `EventTimeWindow` ở trên, ta có thể viết test hoàn toàn đồng bộ, không phụ thuộc tốc độ CPU hoặc thời gian chạy của môi trường CI.

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.time.Duration;
import java.time.Instant;
import org.junit.jupiter.api.Test;

class EventTimeWindowTest {
    private static Instant at(String time) {
        return Instant.parse("2026-11-29T" + time + "Z");
    }

    @Test
    void lateEventUpdatesWindowBeforeFinalWatermark() {
        EventTimeWindow windows = new EventTimeWindow(
                Duration.ofMinutes(5), Duration.ofMinutes(2));

        var first = windows.ingest(
                new EventTimeWindow.Event("A", at("10:01:00"), 100));
        var second = windows.ingest(
                new EventTimeWindow.Event("A", at("10:04:00"), 50));

        assertEquals(EventTimeWindow.Disposition.ACCEPTED,
                first.disposition());
        assertEquals(EventTimeWindow.Disposition.ACCEPTED,
                second.disposition());

        var initial = windows.advanceWatermark(at("10:05:00"));
        assertEquals(1, initial.size());
        assertEquals(EventTimeWindow.Phase.ON_TIME, initial.get(0).phase());
        assertEquals(150, initial.get(0).total());

        var late = windows.ingest(
                new EventTimeWindow.Event("A", at("10:02:00"), 30));
        assertEquals(EventTimeWindow.Disposition.LATE_ACCEPTED,
                late.disposition());
        assertEquals(180, late.update().orElseThrow().total());
        assertEquals(EventTimeWindow.Phase.UPDATE,
                late.update().orElseThrow().phase());

        var finished = windows.advanceWatermark(at("10:07:00"));
        assertEquals(1, finished.size());
        assertEquals(EventTimeWindow.Phase.FINAL, finished.get(0).phase());
        assertEquals(180, finished.get(0).total());

        var tooLate = windows.ingest(
                new EventTimeWindow.Event("A", at("10:03:00"), 20));
        assertEquals(EventTimeWindow.Disposition.TOO_LATE,
                tooLate.disposition());
        assertTrue(tooLate.update().isEmpty());
    }

    @Test
    void eventExactlyAtWindowEndBelongsToNextWindow() {
        EventTimeWindow windows = new EventTimeWindow(
                Duration.ofMinutes(5), Duration.ofMinutes(2));

        windows.ingest(new EventTimeWindow.Event(
                "A", at("10:04:59.999"), 10));
        windows.ingest(new EventTimeWindow.Event(
                "A", at("10:05:00.000"), 20));

        var emitted = windows.advanceWatermark(at("10:05:00"));
        assertEquals(1, emitted.size());
        assertEquals(at("10:00:00"), emitted.get(0).key().start());
        assertEquals(10, emitted.get(0).total());

        // Cửa sổ thứ hai chưa được phát khi watermark mới 10:05.
        var next = windows.advanceWatermark(at("10:10:00"));
        assertTrue(next.stream().anyMatch(output ->
                output.key().start().equals(at("10:05:00"))
                        && output.total() == 20));
    }

    @Test
    void watermarkCannotMoveBackwards() {
        EventTimeWindow windows = new EventTimeWindow(
                Duration.ofMinutes(5), Duration.ofMinutes(2));

        windows.advanceWatermark(at("10:06:00"));

        assertThrows(IllegalArgumentException.class,
                () -> windows.advanceWatermark(at("10:05:00")));
    }
}
```

**Vì sao test thứ hai chỉ kiểm tra sự tồn tại của kết quả?** Ở watermark 10:10, cửa sổ đầu có thể phát `FINAL`, trong khi cửa sổ thứ hai phát `ON_TIME`. Vì bộ ví dụ dùng `HashMap`, thứ tự hai kết quả không phải một phần hợp đồng; phép kiểm tra dựa vào key và tổng là bền vững hơn.

Đây là logic **không đồng bộ với dữ liệu nguồn thật nhưng đồng bộ trong test**: mọi bước được kích hoạt bằng lệnh kiểm thử, nên test hoàn thành ngay khi chạy các phép gọi phương thức.

## 8. Ma trận ca kiểm thử cho cửa sổ và late data

Một bài test tốt phải có cả trường hợp bình thường lẫn những tình huống sát ranh giới. Với cửa sổ 5 phút và allowed lateness 2 phút như trên:

| Ca kiểm thử | Dữ liệu đầu vào/tín hiệu | Điều cần xác minh |
| --- | --- | --- |
| Đầu cửa sổ | Event `10:00:00.000` | Thuộc `[10:00, 10:05)`. |
| Ngay trước cuối cửa sổ | Event `10:04:59.999` | Vẫn thuộc cửa sổ đầu. |
| Đúng tại cuối cửa sổ | Event `10:05:00.000` | Thuộc cửa sổ kế tiếp. |
| Sai thứ tự nhưng chưa đóng | Gửi 10:04 rồi 10:01; watermark chưa đạt 10:05. | Cùng một tổng, không phụ thuộc thứ tự đến. |
| Watermark đúng mốc đóng | Watermark tiến tới 10:05. | Phát ON_TIME của cửa sổ đầu theo hợp đồng ví dụ. |
| Late nhưng còn trong hạn | Watermark 10:05, eventTime 10:02. | LATE_ACCEPTED và UPDATE, tổng tăng. |
| Ngay trước hạn cuối | Watermark `10:06:59.999`, eventTime 10:03. | Vẫn chấp nhận cập nhật. |
| Đúng hạn cuối | Watermark `10:07:00.000`, eventTime 10:03. | TOO_LATE, state cửa sổ đã được dọn. |
| Watermark lùi | Sau 10:06, gửi watermark 10:05. | Bị từ chối theo hợp đồng monotonic. |
| Watermark nhảy xa | Từ 10:00 đến 10:20. | Đóng/dọn state đúng; không cần đủ mọi tick trung gian. |
| Nguồn nhàn rỗi | Một partition không có event mới. | Kiểm tra chính sách watermark/idleness khi tích hợp engine thật. |
| Event trùng | Nhận cùng event ID hai lần. | Xác nhận chính sách deduplication; **ví dụ Java chưa triển khai**. |
| Time zone/DST | Hai thời điểm UTC đại diện cùng khoảng wall-clock gây nhầm lẫn. | Nhóm cửa sổ dựa vào `Instant`, quy tắc zone nếu dùng ngày nghiệp vụ. |
| Lỗi khôi phục | Lưu state, mô phỏng restart và replay event. | Kết quả không trùng/mất theo bảo đảm của engine và sink. |

Thay vì viết một test khổng lồ bao phủ tất cả, có thể chia thành unit test thuần Java cho quy tắc ranh giới, integration test engine cho watermark/timer và bài kiểm tra end-to-end cho nguồn, sink, checkpoint, restart.

## 9. Flink và Spark: đồng hồ giả của Java không điều khiển mọi bộ máy

### Với Apache Flink

Flink xử lý event-time qua timestamps, watermarks và các toán tử/window có trạng thái. Trong integration test, cần **cấp sự kiện và watermark có kiểm soát** qua các phương thức, source thử nghiệm hoặc test harness phù hợp với phiên bản Flink đang dùng. Nếu kiểm thử processing-time timer, cần công cụ/harness quản lý thời gian xử lý của operator, chứ không chỉ truyền `Clock.fixed` vào đoạn mã nghiệp vụ.

Cần chú ý:

- Watermark của nhiều partition thường phụ thuộc watermark nhỏ nhất hoặc chiến lược kết hợp; một partition nhàn rỗi có thể làm chậm tiến trình.
- Window được phát khi watermark/timer đạt điều kiện mà API của Flink định nghĩa; các quy ước nội bộ về timestamp cuối cửa sổ có thể khác mô hình Java minh họa.
- `allowedLateness`, side output cho late data, trigger và state cleanup có ngữ nghĩa riêng theo từng loại window/operator.
- Trong kiểm thử khôi phục, phải xác minh state qua checkpoint/savepoint và khả năng replay của source; tăng đồng hồ không thể mô phỏng sự cố của job manager hoặc sink.
- Kiểm thử chính xác thời điểm cuối cửa sổ phải dựa vào **tài liệu và API của phiên bản Flink cụ thể**.

### Với Apache Spark Structured Streaming

Structured Streaming hỗ trợ event-time watermark và window aggregation. Kết quả được phát theo **trigger/micro-batch** và output mode phù hợp. Vì thế cần kiểm thử cả nội dung kết quả và thời điểm query đã xử lý dữ liệu, thay vì chỉ thay đổi `Clock` trong code Java.

Các điểm cần quan sát:

- `withWatermark` quy định ngưỡng trễ cho các phép có state phù hợp; kết quả còn phụ thuộc việc watermark được cập nhật qua dữ liệu/trigger.
- Chế độ `append`, `update` hoặc `complete` có phạm vi hỗ trợ và thời điểm phát kết quả khác nhau.
- Watermark không có nghĩa mọi event đến dưới đúng ngưỡng được bảo đảm chấp nhận và mọi event vượt ngưỡng bị loại tại một mốc tuyệt đối, bất kể lịch batch.
- Có thể dùng đầu vào thử nghiệm có thứ tự phát rõ ràng và ghi ra sink phục vụ test; điều khiển query để xử lý hết phần dữ liệu đã cung cấp theo API/phiên bản đang dùng.
- Thử nghiệm restart cần checkpoint location tách biệt cho từng ca, không tái sử dụng checkpoint không tương thích giữa test.

**Không lấy số liệu từ ví dụ thuần Java rồi suy ra chính xác output của Flink hay Spark.** Mỗi engine có hợp đồng window, watermark, late data và output mode riêng. Khi làm integration test, cần dùng chính engine để xác nhận.

## 10. Kiểm thử timer, retry, timeout và bất đồng bộ

Trong pipeline dữ liệu, **logic thời gian** không chỉ là cửa sổ:

- Retry sau 1 giây và tăng dần thời gian giữa các lần thử.
- Hủy `Future` khi tác vụ xử lý quá hạn.
- Dừng nhận dữ liệu khi nguồn có độ trễ vượt SLA.
- Xóa state theo TTL hoặc lịch cleanup.
- Phát báo cáo sau khi kết thúc ngày nghiệp vụ.

Để kiểm thử các hành vi đó, phân biệt **đồng hồ đọc thời điểm** và **bộ lập lịch kích hoạt công việc**.

| Thành phần | `Clock` giả giúp kiểm thử? | Cần thêm gì khi có timer thực? |
| --- | --- | --- |
| Quy tắc `isExpired(Instant)` | Có, nếu logic đọc từ `Clock` được inject. | Thường không. |
| Kiểm tra độ mới dữ liệu theo processing time | Có. | Tách event timestamp, kiểm tra timestamp tương lai. |
| `ScheduledExecutorService.schedule` | Không tự kích hoạt chỉ vì tăng `Clock`. | Scheduler giả/virtual time hoặc integration test có timeout thật. |
| `CompletableFuture.orTimeout` | Không tự hoàn thành timeout bằng `Clock.fixed`. | Test scheduler/timeout thích hợp; cần kiểm tra hủy và side effects. |
| `Thread.sleep` / `Object.wait` | Không tự hết chờ khi tăng `MutableClock`. | Tránh sleep trong unit test; dùng đồng bộ hóa/timer giả. |
| Flink event-time window | Không đủ. | Điều khiển timestamp + watermark/timer engine. |
| Spark stateful streaming | Không đủ. | Điều khiển input, trigger/query progress và watermark. |

**Đừng biến bài test logic cửa sổ thành bài test tốc độ máy.** Đối với unit test, truyền vào timestamp/watermark; đối với integration test bắt buộc chạy engine thật, dùng input có kiểm soát và chờ theo trạng thái quan sát được với timeout an toàn, không ngủ cố định để đoán tiến độ.

Khi đo khoảng thời gian thực thi, `System.nanoTime()` phù hợp hơn `System.currentTimeMillis()` để đo elapsed time; nó cũng **không** bị điều khiển bởi `Clock.fixed`. Với logic cần fake elapsed time, hãy trừu tượng hóa nguồn đo thời lượng hoặc bộ điều khiển thời gian tương ứng.

## 11. Kiểm thử tính đúng của kết quả, không chỉ “cửa sổ đã đóng”

Trong DATA_PROCESSING, cửa sổ thường chứa phép `filter`, `map`, `groupBy`, `join` và tổng hợp. Bài test cần kiểm chứng tính đúng khi sự kiện tới sai thứ tự, tới muộn hoặc được xử lý lại.

Các bất biến hữu ích:

1. **Tính xác định:** cùng tập sự kiện và cùng chính sách, kết quả cuối phải như nhau khi thay đổi thứ tự gửi trong phạm vi được phép.
2. **Bảo toàn số liệu:** khi không filter hay bỏ bản ghi, tổng theo các cửa sổ phải bằng tổng các sự kiện được chấp nhận (không trùng).
3. **Không double-count:** cùng event ID được replay sau lỗi không làm tổng tăng nếu hợp đồng yêu cầu deduplication.
4. **Kết quả muộn:** event được chấp nhận sau ON_TIME phải cập nhật kết quả hoặc được xử lý theo output mode đã công bố; không âm thầm bỏ.
5. **Không hồi sinh state đã đóng:** event bị đánh dấu TOO_LATE không mở lại cửa sổ đã FINAL trong mô hình ví dụ.
6. **Ranh giới rõ ràng:** event đúng cuối cửa sổ thuộc cửa sổ kế; kết quả không phụ thuộc zone mặc định.
7. **Sự kiện đến trễ và xử lý lỗi khác nhau:** timestamp cũ không mặc nhiên là dữ liệu hỏng; dữ liệu sai schema không mặc nhiên là sự kiện đến trễ.
8. **Khôi phục:** cùng nguồn dữ liệu sau restart không tạo kết quả thiếu/trùng nếu kết hợp source, checkpoint và sink đáp ứng bảo đảm đã yêu cầu.

Với phép join hai stream, thêm test cho thời gian tương quan giữa hai phía, sự kiện bên trái/phải tới trước, dữ liệu chỉ xuất hiện một phía và điều kiện hết hạn state. Với cửa sổ nhiều partition, kiểm thử watermark khi một partition chậm hoặc nhàn rỗi và trường hợp dữ liệu đến sau khi state đã được dọn.

### Nên giữ bằng chứng test nào?

Khi có lỗi, log hoặc assertion nên giúp trả lời:

- `eventId`, `eventTime`, `ingestionTime` và thứ tự nhận sự kiện.
- Watermark **trước và sau** mỗi lần cấp vào engine.
- Window key, `[start, end)`, allowed lateness và output mode.
- Đầu ra theo từng revision (ON_TIME/UPDATE/FINAL hoặc ngữ nghĩa tương đương).
- Số bản ghi accepted, late accepted, dropped, invalid và deduplicated.
- Phiên bản job/schema/rule, checkpoint và kết quả đối soát với dữ liệu kỳ vọng.

Không nên in toàn bộ payload nhạy cảm vào log; lưu ID, giá trị tổng hợp, hash hoặc mẫu đã ẩn thông tin khi cần điều tra.

## 12. Tình huống vận dụng và lỗi thường gặp

| Hiện tượng | Nguyên nhân thường gặp | Cách khắc phục |
| --- | --- | --- |
| Test thỉnh thoảng trượt vì chạy gần đúng phút đổi cửa sổ. | Đọc `Instant.now()` trực tiếp. | Inject `Clock` hoặc truyền `Instant` rõ ràng. |
| Test chạy chậm vì phải chờ 7 phút để có late event. | Dùng `sleep` để giả lập thời gian. | Tiến watermark ảo và gửi event-time đã chọn. |
| Đã tăng `Clock` nhưng Flink window không phát kết quả. | Nhầm processing clock với watermark. | Cấp watermark/timer theo API engine. |
| Bản ghi đúng 10:05 vào cửa sổ đầu trong test. | Sai quy tắc đóng/mở ranh giới. | Sử dụng `[start, end)` và kiểm tra điểm biên. |
| Test trên CI khác kết quả local. | Zone mặc định, DST, scheduler hoặc thứ tự luồng khác nhau. | Dùng `Instant`/UTC, nguồn thời gian inject, assertion không dựa vào thứ tự tùy ý. |
| Event đã quá hạn vẫn tăng tổng. | Không kiểm tra cleanup/horizon. | Test tại `end + allowedLateness` và một mili giây trước đó. |
| Replay sau restart làm tăng doanh thu. | Thiếu deduplication/idempotency. | Kiểm tra event ID, checkpoint và sink commit end-to-end. |
| Structured Streaming chưa có output dù đã gửi hết dữ liệu. | Trigger/watermark chưa tiến để phát kết quả. | Kiểm tra tiến độ query và ngữ nghĩa watermark/output mode. |
| Một partition nhàn rỗi làm cửa sổ không đóng. | Watermark chung chưa tiến. | Test idle partition và cấu hình watermark/idleness phù hợp engine. |
| Test chỉ kiểm tra `isDone()` hoặc “job chạy xong”. | Chưa kiểm tra kết quả nghiệp vụ. | Đối soát tổng, số bản ghi, cửa sổ và output cuối. |

**Tình huống A:** Đơn hàng có `eventTime=10:02`, xử lý lúc 10:08, watermark đang 10:04. Với cửa sổ `[10:00,10:05)` và allowed lateness 2 phút, có thể gọi đó là TOO_LATE không?

**Trả lời:** Theo mô hình ví dụ, **chưa**. Watermark vẫn trước mốc đóng cửa sổ, nên event được nhận. Processing time 10:08 không tự thay thế watermark 10:04.

**Tình huống B:** Watermark đã đạt 10:05, một sự kiện `10:03` mới xuất hiện; watermark chưa đạt 10:07. Kết quả cần đổi thế nào?

**Trả lời:** Trong mô hình Java ở trên, sự kiện được nhận muộn và phát UPDATE. Hệ thống thực cần xác định cách cập nhật/thu hồi kết quả cũ theo trigger và output mode.

**Tình huống C:** Test tăng `MutableClock` 3 giây rồi chờ `CompletableFuture.orTimeout(3, SECONDS)` hoàn thành ngay. Tại sao test không hoạt động?

**Trả lời:** `orTimeout` dùng cơ chế lập lịch riêng, không lấy thời gian từ `MutableClock` do test tạo. Cần thử với abstraction scheduler thích hợp hoặc kiểm thử timeout thật có giới hạn.

**Tình huống D:** Watermark tiến thẳng từ 10:00 đến 10:20 khi trong state có cửa sổ `[10:00,10:05)`. Có cần phát ON_TIME và UPDATE trước FINAL không?

**Trả lời:** Không nhất thiết. Trong hợp đồng ví dụ, nó phát FINAL trực tiếp. Với Flink/Spark, hành vi tùy trigger, watermark và output mode. Unit test phải khớp với hợp đồng đã được định nghĩa thay vì đoán số lần phát.

## 13. Checklist trước khi kết luận test đạt

- Đã xác định rõ **event time, processing time, ingestion time và watermark** chưa?
- Logic nghiệp vụ đã nhận `Clock` hoặc timestamp từ bên ngoài, không ẩn `Instant.now()` trong hàm thuần túy chưa?
- Đã kiểm tra điểm đầu, ngay trước điểm cuối và đúng điểm cuối cửa sổ chưa?
- Đã thử sự kiện đúng thứ tự, sai thứ tự, đến muộn trong hạn và quá hạn chưa?
- Test dùng watermark/scheduler điều khiển được, tránh `Thread.sleep()` để đoán trạng thái chưa?
- Khi watermark vượt mốc đóng, có kiểm tra phát kết quả, update, cleanup và state còn lại chưa?
- Có kiểm tra kết quả sau join, filter, aggregate, deduplication và replay không?
- Nếu dùng Flink/Spark, đã chạy integration test trên engine thật với semantics đúng phiên bản chưa?
- Đã xác minh source/sink, checkpoint, trạng thái khôi phục và đối soát dữ liệu ở mức end-to-end chưa?

**Ghi nhớ:** Muốn kiểm thử cửa sổ và dữ liệu đến trễ ổn định, phải **kiểm soát thời gian mà thuật toán thực sự sử dụng**. `Clock` giúp cố định hoặc tiến thời gian xử lý của logic Java có tiêm đồng hồ; **event-time window cần timestamp và watermark được điều khiển riêng**. Test tốt xác minh ranh giới, late update, cleanup và tính đúng của kết quả mà không phụ thuộc vào việc chờ đồng hồ thực trôi qua.

