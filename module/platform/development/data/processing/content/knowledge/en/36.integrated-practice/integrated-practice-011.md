# Mô phỏng lỗi rồi kiểm chứng khôi phục không mất hoặc nhân đôi kết quả

> **Chương: Thực hành tổng hợp — module `DATA_PROCESSING`.** Khi thiết kế pipeline chuẩn hóa, lọc, biến đổi, gom nhóm, join và tổng hợp bằng Java Collections/Stream API, kết quả đúng ở lần chạy bình thường là chưa đủ. Batch có thể dừng giữa hai file; streaming có thể phát lại sự kiện sau khi worker chết; xử lý phân tán có thể thay đổi owner của partition. Bài này hướng dẫn một bài thực hành **tiêm lỗi (fault injection) → khởi động lại → phát lại → đối soát**, với mục tiêu không bỏ sót sự kiện hợp lệ và không nhân đôi tác động lên kết quả. Phần mô phỏng dùng Java 17/JUnit 5, sau đó mở rộng sang checkpoint, state, cửa sổ thời gian, backpressure, sink thật và quy trình vận hành.

## 1. Mục tiêu và tiêu chí đạt

Sau bài học, người học có thể:

1. Giải thích vì sao **nguồn phát lại ít nhất một lần** (*at-least-once delivery*) có thể gây cộng trùng nếu sink không idempotent.
2. Phân biệt **đã xử lý trong RAM**, **đã commit sink**, **đã lưu vị trí nguồn** và **đã phản hồi thành công**: bốn mốc không tự động xảy ra cùng lúc.
3. Xây dựng bộ xử lý có **định danh sự kiện**, cập nhật tổng và dấu đã xử lý trong một ranh giới nguyên tử, rồi mới cập nhật checkpoint.
4. Mô phỏng lỗi ở ít nhất ba điểm, khởi động một worker mới từ state bền vững giả lập và đối soát bằng đáp án độc lập.
5. Thiết kế các phép kiểm chứng bổ sung cho dữ liệu lỗi, thay đổi/chỉnh sửa dữ liệu (CDC), cửa sổ thời gian, nhiều partition và sink thật.

**Điều kiện PASS của bài mô phỏng:** với bộ dữ liệu đã chốt, sau mọi lần phục hồi có thể hoàn tất đến offset cuối; tổng theo từng khách hàng khớp phép tính lại; mỗi `eventId` hợp lệ chỉ tạo hiệu ứng nghiệp vụ một lần; không bị trôi checkpoint và không chấp nhận âm thầm hai payload khác nhau mang cùng ID.

## 2. Hiểu chính xác “không mất hoặc nhân đôi”

Có ba khái niệm cần tách biệt:

| Tính chất | Ý nghĩa | Chưa đủ để kết luận |
| --- | --- | --- |
| **At-most-once** | Có thể bỏ sự kiện nhưng tránh phát lại | Không đáp ứng yêu cầu không mất dữ liệu |
| **At-least-once** | Sự kiện có thể được phát lại cho đến khi được xác nhận | Không tự chống cộng trùng vào bảng tổng |
| **Effectively-once tại sink** | Nhiều lần nhận cùng sự kiện nhưng **hiệu ứng nghiệp vụ đã commit** chỉ xảy ra một lần | Không có nghĩa mọi side effect ở mọi hệ thống đều exactly-once |

Trong bài thực hành, nguồn là danh sách sự kiện bất biến, mỗi vị trí có một `offset` liên tục. Mô hình cam kết hiệu ứng **effectively-once đối với một sink** nhờ `eventId` và giao dịch logic; checkpoint của nguồn được ghi **sau** khi sink commit. Mô phỏng không khẳng định đã chứng minh end-to-end exactly-once cho DB, broker, API bên ngoài hoặc nhiều sink độc lập.

**Bất biến cần kiểm tra:**

- **Không mất:** với mỗi vị trí nguồn đã được đánh dấu hoàn tất, sự kiện tương ứng đã có một kết quả bền vững: được áp dụng một lần, bị nhận dạng là phát lại hợp lệ, hoặc được ghi cách ly bền vững theo chính sách lỗi.
- **Không nhân đôi:** một `eventId` với cùng payload chỉ góp vào tổng một lần, bất kể bị đọc lại bao nhiêu lần hoặc xuất hiện ở nhiều offset.
- **Kết quả đúng:** tổng theo khóa ở sink = tổng tính lại từ tập `eventId` duy nhất có đóng góp, ở **cùng mốc nguồn và cùng quy tắc**.
- **Phục hồi lặp lại:** chạy lại worker thêm lần nữa sau khi hoàn tất không thay đổi kết quả, số ID đã ghi hay vị trí nguồn.

Các bất biến phụ thuộc hợp đồng đầu vào. Nếu hai sự kiện có cùng `eventId` nhưng payload khác nhau, đó là **xung đột cần xử lý**, không nên tùy tiện chọn bản đầu tiên rồi tuyên bố “không trùng”.

## 3. Phạm vi và dữ liệu cố định của bài thực hành

Ta xử lý sự kiện đơn hàng **append-only, bất biến**. Mỗi sự kiện gồm `offset`, `eventId`, `customerId`, số tiền nguyên cent và trạng thái. Khóa khách hàng được chuẩn hóa (loại khoảng trắng đầu/cuối, viết hoa bằng `Locale.ROOT`). Chỉ bản ghi `PAID` có `amountCents > 0` đóng góp doanh thu. Trạng thái `PENDING` và số tiền bằng 0 vẫn được ghi nhận là đã xử lý, nhưng không tăng tổng.

**Bộ đầu vào mẫu:**

| Offset | Event ID | Customer | Cent | Trạng thái | Hiệu ứng lần đầu |
| ---: | --- | --- | ---: | --- | --- |
| 0 | `e1` | ` a ` | 100 | PAID | A +100 |
| 1 | `e2` | B | 200 | PAID | B +200 |
| 2 | `e3` | A | 50 | PENDING | Không cộng |
| 3 | `e2` | B | 200 | PAID | Trùng đúng `e2`: không cộng |
| 4 | `e4` | A | 25 | PAID | A +25 |
| 5 | `e5` | B | 0 | PAID | Không cộng |

Kết quả chuẩn, tính tay:

- Đã đọc **6 vị trí**, nhưng chỉ có **5 `eventId` khác nhau**.
- Có **3 sự kiện tạo đóng góp tiền**: `e1`, `e2` và `e4`.
- Tổng `A = 125` cent, `B = 200` cent; tổng toàn pipeline = **325 cent**.
- Offset cuối đã hoàn tất là **5** (đánh số bắt đầu từ 0).

> Ví dụ này **không** mô tả CDC update/delete. Nếu `e2` được sửa tiền từ 200 thành 250, không thể chỉ gửi lại `e2` với payload mới và mong hệ thống tự cập nhật: mô hình hiện tại sẽ báo xung đột. Bài toán CDC cần `recordId + version`, lưu ảnh cũ/mới và áp dụng delta hoặc rebuild phù hợp. Ta giữ ví dụ append-only để thấy rõ cơ chế fault injection và chống replay trước khi mở rộng.

## 4. Kiến trúc mô phỏng và thứ tự commit

```mermaid
flowchart LR
    A[(Nguồn bất biến theo offset)] --> B[Worker / validate]
    B --> C{Sink transaction}
    C --> D[(Ledger eventId + tổng theo khóa)]
    D --> E[(Checkpoint offset)]
    E --> F[ACK / hoàn tất]
    B -.-> X1[Tiêm lỗi trước sink]
    D -.-> X2[Tiêm lỗi trước checkpoint]
    E -.-> X3[Tiêm lỗi trước ACK]
    A -. Phục hồi .-> B
```

Các thành phần:

1. **Source:** danh sách có vị trí 0..N, nguồn cho phép đọc lại khi worker khởi động.
2. **TxSink:** giữ hai cấu trúc cùng một ranh giới commit: `processed[eventId] = payload` và `totals[customer] = totalCents`. Lưu dấu trước khi cập nhật tổng, hoặc ngược lại, **không đủ** nếu hai ghi không nguyên tử.
3. **OffsetStore:** nhớ `lastCommittedOffset`; ban đầu là `-1`, ghi khi sink đã hoàn tất sự kiện.
4. **Worker:** đọc tuần tự những offset lớn hơn checkpoint. Nếu cùng sự kiện được gửi lại, sink nhận ra và không cộng lần hai.
5. **Fault injector:** cố ý ném lỗi tại một trong ba điểm, đại diện việc tiến trình ngừng trước khi người gọi thấy thành công.

**Thứ tự bắt buộc trong mô hình:**

```text
read next event
  -> validate input + identity
  -> sink transaction: dedup marker + business effect
  -> sink commit returns
  -> checkpoint(offset) durable
  -> ACK / return success
```

Tại mỗi ranh giới, lưu ý:

| Thời điểm dừng | Điều gì đã tồn tại? | Khi chạy lại |
| --- | --- | --- |
| **Trước sink commit** | Chưa có hiệu ứng của sự kiện hiện tại; checkpoint chưa tiến | Đọc lại và áp dụng sự kiện |
| **Sau sink commit, trước checkpoint** | Sink đã áp dụng một lần; checkpoint còn ở offset cũ | Đọc lại; marker `eventId` khiến hiệu ứng không lặp |
| **Sau checkpoint, trước ACK** | Sink và checkpoint đều đã hoàn tất | Worker mới bỏ qua offset đã xác nhận |

**Phản ví dụ nguy hiểm:** nếu checkpoint được ghi **trước** sink commit, rồi tiến trình dừng, worker mới sẽ bỏ qua sự kiện chưa từng tới sink. Đây là trường hợp *mất dữ liệu*, nên không sử dụng trình tự này.

## 5. Chuẩn bị bài lab

Yêu cầu để thực hành theo code: Java 17 trở lên và JUnit Jupiter 5 trên test classpath. Không cần broker hay DB thật để chạy **mô phỏng ở mức unit test**. Hai file ví dụ trong tài liệu là:

- `src/main/java/example/processing/RecoveryLab.java`: mô hình source, sink, checkpoint và chèn lỗi.
- `src/test/java/example/processing/RecoveryLabTest.java`: kiểm thử tự động khôi phục và đối soát.

Đây là **đường dẫn bài tập minh họa**; nội dung bài học không tự tạo hai file source trong dự án của người học. Nếu chạy thật, người học tạo chúng trong một dự án Java có JUnit 5 rồi chạy bài kiểm thử bằng IDE hoặc hệ thống build của dự án.

### 5.1. Mã mô phỏng Java 17

```java
package example.processing;

import java.util.HashMap;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Objects;
import java.util.Set;

public final class RecoveryLab {
    private RecoveryLab() {}

    public enum Status { PAID, PENDING }

    public record Payload(String customerId, long amountCents, Status status) {}

    public record Event(long offset, String eventId, String customerId,
                        long amountCents, Status status) {
        public Event {
            if (offset < 0 || eventId == null || customerId == null
                    || status == null || amountCents < 0) {
                throw new IllegalArgumentException("Invalid event");
            }
            eventId = eventId.strip();                 // ID phân biệt hoa/thường
            customerId = customerId.strip().toUpperCase(Locale.ROOT);
            if (eventId.isEmpty() || customerId.isEmpty()) {
                throw new IllegalArgumentException("Blank event/customer ID");
            }
        }

        public Payload payload() {
            return new Payload(customerId, amountCents, status);
        }
    }

    public enum CrashPoint {
        NONE,
        BEFORE_SINK_COMMIT,
        AFTER_SINK_BEFORE_CHECKPOINT,
        AFTER_CHECKPOINT_BEFORE_ACK
    }

    public record Fault(CrashPoint point, long atOffset) {
        public Fault {
            Objects.requireNonNull(point, "point");
        }

        public static Fault none() {
            return new Fault(CrashPoint.NONE, -1);
        }
    }

    public static final class SimulatedCrash extends RuntimeException {
        public SimulatedCrash(String message) {
            super(message);
        }
    }

    private static void failIf(Fault fault, CrashPoint point, long offset) {
        if (fault.point() == point && fault.atOffset() == offset) {
            throw new SimulatedCrash(point + " at offset " + offset);
        }
    }

    // GIẢ LẬP kho bền vững. Worker mới tiếp tục dùng cùng object này.
    // Hai map được tính hoàn chỉnh trước khi cập nhật state mô phỏng.
    public static final class TxSink {
        private Map<String, Payload> processed = Map.of();
        private Map<String, Long> totals = Map.of();

        public synchronized void applyOnce(Event event) {
            Objects.requireNonNull(event, "event");
            Payload payload = event.payload();
            Payload previous = processed.get(event.eventId());

            if (previous != null) {
                if (!previous.equals(payload)) {
                    throw new IllegalStateException(
                            "Same eventId with conflicting payload: "
                            + event.eventId());
                }
                return; // replay hợp lệ: không áp dụng lại
            }

            Map<String, Payload> nextProcessed = new HashMap<>(processed);
            Map<String, Long> nextTotals = new HashMap<>(totals);

            if (event.status() == Status.PAID && event.amountCents() > 0) {
                nextTotals.merge(event.customerId(),
                        event.amountCents(), Math::addExact);
            }
            nextProcessed.put(event.eventId(), payload);

            // Chuẩn bị trước khi thay snapshot công khai.
            Map<String, Payload> committedProcessed =
                    Map.copyOf(nextProcessed);
            Map<String, Long> committedTotals = Map.copyOf(nextTotals);
            processed = committedProcessed;
            totals = committedTotals;
        }

        public synchronized Map<String, Long> totals() {
            return totals;
        }

        public synchronized Set<String> processedIds() {
            return Set.copyOf(processed.keySet());
        }
    }

    // GIẢ LẬP checkpoint bền vững cho nguồn đơn partition và offset liên tục.
    public static final class OffsetStore {
        private long lastCommitted = -1;

        public synchronized long lastCommitted() {
            return lastCommitted;
        }

        public synchronized void commit(long next) {
            if (next != lastCommitted + 1) {
                throw new IllegalStateException(
                        "Offset gap: expected " + (lastCommitted + 1));
            }
            lastCommitted = next;
        }
    }

    public static final class Worker {
        private final TxSink sink;
        private final OffsetStore checkpoint;

        public Worker(TxSink sink, OffsetStore checkpoint) {
            this.sink = Objects.requireNonNull(sink, "sink");
            this.checkpoint = Objects.requireNonNull(checkpoint, "checkpoint");
        }

        public void run(List<Event> source, Fault fault) {
            Objects.requireNonNull(source, "source");
            Objects.requireNonNull(fault, "fault");

            for (Event event : source) {
                long last = checkpoint.lastCommitted();
                if (event.offset() <= last) {
                    continue; // đã hoàn tất tới mốc này
                }
                if (event.offset() != last + 1) {
                    throw new IllegalStateException(
                            "Source gap or out-of-order offset");
                }

                failIf(fault, CrashPoint.BEFORE_SINK_COMMIT,
                        event.offset());
                sink.applyOnce(event);

                failIf(fault, CrashPoint.AFTER_SINK_BEFORE_CHECKPOINT,
                        event.offset());
                checkpoint.commit(event.offset());

                failIf(fault, CrashPoint.AFTER_CHECKPOINT_BEFORE_ACK,
                        event.offset());
            }
        }
    }

    public static List<Event> fixture() {
        return List.of(
                new Event(0, "e1", " a ", 100, Status.PAID),
                new Event(1, "e2", "B", 200, Status.PAID),
                new Event(2, "e3", "A", 50, Status.PENDING),
                new Event(3, "e2", "B", 200, Status.PAID),
                new Event(4, "e4", "A", 25, Status.PAID),
                new Event(5, "e5", "B", 0, Status.PAID));
    }

    // Oracle riêng: dựng tập sự kiện duy nhất từ nguồn, không đọc sink.
    public static Map<String, Long> fullRecompute(List<Event> source) {
        Objects.requireNonNull(source, "source");
        Map<String, Payload> byEventId = new LinkedHashMap<>();

        for (Event event : source) {
            Payload old = byEventId.putIfAbsent(
                    event.eventId(), event.payload());
            if (old != null && !old.equals(event.payload())) {
                throw new IllegalStateException("Conflicting eventId");
            }
        }

        Map<String, Long> result = new HashMap<>();
        for (Payload payload : byEventId.values()) {
            if (payload.status() == Status.PAID
                    && payload.amountCents() > 0) {
                result.merge(payload.customerId(),
                        payload.amountCents(), Math::addExact);
            }
        }
        return Map.copyOf(result);
    }
}
```

**Điểm thiết kế quan trọng:**

- `eventId` được chuẩn hóa bằng `strip()` nhưng **không** đổi chữ hoa/thường; `customerId` được canonicalize theo hợp đồng minh họa. Thay hợp đồng khóa sẽ làm thay đổi kết quả và yêu cầu kiểm thử lại.
- Mọi event hợp lệ đều được đưa vào `processed`, kể cả `PENDING` hoặc 0 cent. Nhờ đó replay không thể nhân đôi tác dụng về sau khi pipeline thay đổi cách lọc.
- Giao dịch logic trong `applyOnce()` giữ **dấu chống trùng và tổng** đi cùng nhau; thao tác cộng dùng `Math.addExact` để không tràn số âm thầm.
- `OffsetStore.commit()` chỉ tiến từng bước vì source có **một partition và offset liên tục**. Dùng lại nguyên mẫu cho Kafka nhiều partition là sai; với nguồn nhiều partition phải lưu vector offset theo partition và đồng bộ theo cơ chế của runtime.
- Hai store **không bị tạo lại** khi dựng `new Worker(...)`: đó là cách mô phỏng việc một dịch vụ bên ngoài vẫn giữ dữ liệu sau khi tiến trình worker chết.

**Ranh giới của mô phỏng:** `synchronized` và copy-map là giao dịch logic ở **một tiến trình còn sống**, không phải commit bền vững qua mất điện hoặc kill JVM. Trong production, `processed_event` và `totals` phải được ghi nguyên tử trong DB/transactional state backend thật. `OffsetStore` cũng phải là checkpoint bền vững. Các unit test dưới đây **không chứng minh** tính bền vững của ổ đĩa, durability của DB, isolation đa worker hoặc giao dịch xuyên broker–sink.

## 6. Viết JUnit 5: chèn lỗi rồi khởi động lại

Ta chạy mỗi `CrashPoint` ở **mọi offset**. Mỗi phép thử tạo sink và checkpoint mới, cho worker đầu tiên gặp lỗi, sau đó **dựng worker thứ hai trên cùng hai store**. Worker thứ hai chạy không chèn lỗi, đọc tiếp nguồn và phải đạt đúng oracle.

```java
package example.processing;

import static org.junit.jupiter.api.Assertions.*;

import java.util.List;
import java.util.Map;
import java.util.Set;
import org.junit.jupiter.api.Test;
import example.processing.RecoveryLab.CrashPoint;
import example.processing.RecoveryLab.Event;
import example.processing.RecoveryLab.Fault;
import example.processing.RecoveryLab.OffsetStore;
import example.processing.RecoveryLab.SimulatedCrash;
import example.processing.RecoveryLab.Status;
import example.processing.RecoveryLab.TxSink;
import example.processing.RecoveryLab.Worker;

class RecoveryLabTest {
    private static final List<Event> SOURCE = RecoveryLab.fixture();
    private static final Map<String, Long> EXPECTED =
            Map.of("A", 125L, "B", 200L);
    private static final Set<String> EXPECTED_IDS =
            Set.of("e1", "e2", "e3", "e4", "e5");

    private static void assertFullyRecovered(
            TxSink sink, OffsetStore checkpoint) {
        assertEquals(5L, checkpoint.lastCommitted());
        assertEquals(EXPECTED, RecoveryLab.fullRecompute(SOURCE));
        assertEquals(EXPECTED, sink.totals()); // oracle tính tay
        assertEquals(RecoveryLab.fullRecompute(SOURCE), sink.totals());
        assertEquals(EXPECTED_IDS, sink.processedIds());
    }

    @Test
    void happyPathAndRepeatedRestartRemainStable() {
        TxSink sink = new TxSink();
        OffsetStore checkpoint = new OffsetStore();

        new Worker(sink, checkpoint).run(SOURCE, Fault.none());
        assertFullyRecovered(sink, checkpoint);

        for (int i = 0; i < 3; i++) {
            new Worker(sink, checkpoint).run(SOURCE, Fault.none());
            assertFullyRecovered(sink, checkpoint);
        }
    }

    @Test
    void crashAtEveryOffsetAndEveryPointThenResumeWithoutLoss() {
        for (CrashPoint point : CrashPoint.values()) {
            if (point == CrashPoint.NONE) continue;

            for (long offset = 0; offset < SOURCE.size(); offset++) {
                TxSink sink = new TxSink();
                OffsetStore checkpoint = new OffsetStore();
                Worker first = new Worker(sink, checkpoint);
                Fault fault = new Fault(point, offset);

                assertThrows(SimulatedCrash.class,
                        () -> first.run(SOURCE, fault),
                        point + " offset=" + offset);

                Worker restarted = new Worker(sink, checkpoint);
                restarted.run(SOURCE, Fault.none());
                assertFullyRecovered(sink, checkpoint);

                // Lần restart tiếp theo cũng không tạo hiệu ứng mới.
                new Worker(sink, checkpoint).run(SOURCE, Fault.none());
                assertFullyRecovered(sink, checkpoint);
            }
        }
    }

    @Test
    void afterSinkCommitBeforeCheckpointReallyReplays() {
        TxSink sink = new TxSink();
        OffsetStore checkpoint = new OffsetStore();
        Worker worker = new Worker(sink, checkpoint);

        assertThrows(SimulatedCrash.class, () ->
                worker.run(SOURCE, new Fault(
                        CrashPoint.AFTER_SINK_BEFORE_CHECKPOINT, 0)));

        assertEquals(-1L, checkpoint.lastCommitted());
        assertEquals(Map.of("A", 100L), sink.totals());
        assertEquals(Set.of("e1"), sink.processedIds());

        new Worker(sink, checkpoint).run(SOURCE, Fault.none());
        assertFullyRecovered(sink, checkpoint); // e1 không cộng lần hai
    }

    @Test
    void conflictingPayloadIsRejectedWithoutAdvancingCheckpoint() {
        List<Event> inconsistent = List.of(
                new Event(0, "e1", "A", 100, Status.PAID),
                new Event(1, "e1", "A", 999, Status.PAID));
        TxSink sink = new TxSink();
        OffsetStore checkpoint = new OffsetStore();

        assertThrows(IllegalStateException.class, () ->
                new Worker(sink, checkpoint).run(
                        inconsistent, Fault.none()));

        assertEquals(0L, checkpoint.lastCommitted());
        assertEquals(Map.of("A", 100L), sink.totals());
        assertEquals(Set.of("e1"), sink.processedIds());
    }

    @Test
    void sourceGapStopsProcessingInsteadOfSkippingEvents() {
        List<Event> gap = List.of(
                new Event(0, "e1", "A", 100, Status.PAID),
                new Event(2, "e2", "B", 200, Status.PAID));
        TxSink sink = new TxSink();
        OffsetStore checkpoint = new OffsetStore();

        assertThrows(IllegalStateException.class, () ->
                new Worker(sink, checkpoint).run(gap, Fault.none()));
        assertEquals(0L, checkpoint.lastCommitted());
        assertEquals(Map.of("A", 100L), sink.totals());
    }
}
```

**Đọc kết quả test:** vòng lặp thử 3 điểm lỗi × 6 vị trí = **18 kịch bản crash/restart**. Mỗi kịch bản kiểm tra lại kết quả theo khóa, danh sách ID đã áp dụng và offset cuối; không chỉ kiểm tra “không ném exception”. Test `afterSinkCommitBeforeCheckpointReallyReplays` trực tiếp xác nhận trường hợp khó: sink đã cộng 100 cent nhưng checkpoint còn `-1`, nên restart đọc lại `e1` và bị dedup.

Để phát hiện lỗi nghiêm trọng, thử **phá cấu hình có chủ đích** trong một bản nháp code riêng: chuyển `checkpoint.commit(event.offset())` lên trước `sink.applyOnce(event)`. Lúc tiêm crash giữa hai bước, nguồn có thể bị đánh dấu hoàn tất dù tổng chưa cập nhật. Một phép thử âm nên bắt được sai lệch này; không đưa logic lỗi đó vào production.

## 7. Bảng dự đoán trạng thái ở từng điểm tiêm lỗi

Giả sử tiêm lỗi tại `offset=4` (sự kiện `e4`, A +25). Trước khi đọc offset 4, checkpoint đã tới 3, sink có `A=100, B=200`, và `e1/e2/e3` đã được ghi dấu.

| Điểm tiêm lỗi | Checkpoint ngay khi crash | Tổng ngay khi crash | Hành vi khi restart |
| --- | ---: | --- | --- |
| Trước sink commit offset 4 | 3 | A=100, B=200 | Áp dụng `e4`, cập nhật offset 4 |
| Sau sink, trước checkpoint offset 4 | 3 | A=125, B=200 | Đọc lại `e4`; thấy marker nên không cộng lần hai |
| Sau checkpoint, trước ACK offset 4 | 4 | A=125, B=200 | Bỏ qua `e4`, tiếp tục offset 5 |

Sau khi hoàn thành offset 5, **cả ba trường hợp** phải đạt `A=125, B=200` và checkpoint 5. Không nên chỉ so tổng toàn hệ thống: một lỗi chuyển nhầm 25 cent từ A sang B có thể giữ nguyên tổng chung 325 cent nhưng vẫn sai.

## 8. Hợp đồng “đã xử lý” phải rõ ràng với mọi nhánh dữ liệu

Trong code mô phỏng, mọi event đều hợp lệ về cấu trúc, chỉ khác việc có đóng góp tiền hay không. Một pipeline thật thường thêm parse/validate/filter, join và quarantine. Quy tắc an toàn:

1. **Không hợp lệ về cấu trúc:** không được âm thầm tăng checkpoint rồi bỏ record; cần dừng hoặc ghi **quarantine bền vững** cùng `source offset`, `eventId`, error code và phiên bản rule.
2. **Hợp lệ nhưng bị filter:** được đánh dấu đã xử lý theo ID dù không tạo output. Một sự kiện `PENDING` không phải là “mất” chỉ vì không làm tăng doanh thu.
3. **Phát lại với payload giống nhau:** bỏ hiệu ứng lặp; có thể vẫn tính vào metric `delivery_attempts`.
4. **Phát lại với payload mâu thuẫn:** dừng/cách ly để điều tra, không ghi đè marker hoặc tiếp tục checkpoint như thể thành công.
5. **Phép join không có dữ liệu tham chiếu:** chọn rõ inner join, left join hay chờ lookup; một bản ghi bị loại theo inner join có thể hợp lệ, nhưng thiếu reference do sự cố không nên bị coi là filter nghiệp vụ.
6. **Sink timeout không rõ commit:** truy vấn theo `eventId/operationId` hoặc retry idempotent, không quyết định chỉ từ phản hồi timeout.
7. **Lỗi overflow hoặc lỗi logic:** không được commit “đã xử lý” nếu business effect chưa commit; trong ví dụ `Math.addExact` ném trước khi state mới được thay thế.

Một điều kiện đủ ở quy mô xử lý từng sự kiện là:

```text
Checkpoint chỉ được vượt qua offset N khi mọi offset <= N
đã có hiệu ứng nghiệp vụ bền vững HOẶC có quyết định
loại/cách ly bền vững, có thể truy vết, theo đúng hợp đồng.
```

Quyết định cách ly không bảo đảm bản ghi đã được tính vào kết quả tài chính. Khi đối soát, phải công khai số `rejected/quarantined` và khả năng chạy lại những bản ghi ấy.

## 9. Từ mô phỏng sang sink thật: atomicity, idempotency và checkpoint

### 9.1. Ví dụ kiến trúc với database giao dịch

Với PostgreSQL hoặc DB có giao dịch tương đương, mô hình bảng có thể gồm:

```sql
-- SQL minh họa, không phải migration đã triển khai.
CREATE TABLE processed_events (
    event_id       TEXT PRIMARY KEY,
    payload_digest TEXT NOT NULL
);

CREATE TABLE customer_totals (
    customer_id    TEXT PRIMARY KEY,
    cents          BIGINT NOT NULL
);

CREATE TABLE source_checkpoints (
    consumer_name  TEXT NOT NULL,
    partition_id   INTEGER NOT NULL,
    last_offset    BIGINT NOT NULL,
    PRIMARY KEY (consumer_name, partition_id)
);
```

**Transaction của sink** phải gắn marker và cập nhật tổng trong cùng giao dịch:

```text
BEGIN TRANSACTION
  1. Thử INSERT processed_events(event_id, payload_digest).
  2. Nếu marker đã tồn tại:
       - đối chiếu payload_digest để phát hiện conflict;
       - nếu trùng hợp lệ: không cộng totals.
  3. Nếu INSERT marker mới thành công:
       - UPSERT customer_totals bằng phép cộng chính xác.
  4. COMMIT cả marker và totals.
Nếu lỗi trước COMMIT: rollback cả hai.
Sau COMMIT thành công mới commit checkpoint nguồn.
```

Trong ứng dụng thật, UPSERT phải xử lý cạnh tranh khi nhiều worker cập nhật cùng khóa, kiểu số/overflow, transaction isolation và giới hạn retry. Nếu checkpoint cũng nằm **cùng DB**, có thể cập nhật nó trong một giao dịch chung với sink khi kiến trúc cho phép. Nếu offset ở broker khác DB, thường phải chấp nhận replay sau sink commit và dùng dedup/idempotency để bảo đảm hiệu ứng duy nhất. Không khẳng định có một transaction phân tán nếu hệ thống không thực sự hỗ trợ.

**Marker retention:** lưu `eventId` đủ lâu cho toàn bộ khả năng phát lại. Nếu xóa marker sau 24 giờ trong khi nguồn cho phép replay 7 ngày, một sự kiện cũ có thể được tính lại. Nếu khối lượng quá lớn, cần chiến lược dedup có checkpoint/snapshot, retention, phạm vi partition và chính sách backfill được chứng minh đúng.

### 9.2. Không nhầm một upsert tổng với “exactly-once”

Một câu lệnh kiểu `UPDATE totals SET cents = cents + :amount` **không idempotent**: thực thi hai lần cộng hai lần. Đặt `eventId` vào log của ứng dụng nhưng không khóa/commit cùng kết quả cũng chưa đủ.

Ngược lại, ghi bản ghi có khóa định danh tự nhiên bằng `INSERT ... ON CONFLICT ...` chỉ có thể idempotent **đối với bản ghi ấy**, không tự bảo đảm một email, một API request, một báo cáo đã export hoặc một transaction ở sink thứ hai không bị lặp. Mọi side effect cần hợp đồng riêng, outbox/inbox hoặc cơ chế phối hợp tương ứng.

## 10. Mô phỏng crash ở hệ thống thật: tăng mức độ khó

Unit test chỉ khởi tạo lại object `Worker`. Để kiểm chứng mất điện, kill process hoặc broker redelivery, triển khai thí nghiệm cấp tích hợp **trên môi trường kiểm thử có thể hủy và tái tạo**, không tiêm lỗi tùy ý vào production:

| Cấp độ | Cách gây lỗi | Bằng chứng cần thu |
| --- | --- | --- |
| Unit | Ném `SimulatedCrash` tại hook cố định | Sink/offset mô phỏng đúng sau restart |
| Integration | Dừng process worker trước commit, sau commit hoặc lúc nhận timeout | DB ledger, totals, offset, transaction result đúng |
| Broker + DB | Dừng worker sau DB COMMIT trước broker ACK/offset COMMIT | Broker redeliver; sink dedup, không cộng lại |
| Checkpoint/state | Ngắt lúc snapshot, restore từ checkpoint trước | State và source position nhất quán |
| Distributed | Thu hồi lease/rebalance partition khi worker cũ còn chạy | Worker cũ không ghi được sau khi mất quyền (*fencing*) |
| End-to-end | Khôi phục service có sink và consumer thực | Đầu ra cuối khớp oracle; không lặp tác động downstream |

Chu trình thực nghiệm đề nghị:

1. **Chốt fixture** có `eventId`, `partition/offset`, checksum và số tiền mong đợi tính tay.
2. **Chạy baseline** không lỗi, lấy đối soát full recomputation so với sink.
3. **Tiêm lỗi đúng một vị trí**; lưu log về vị trí nguồn, thao tác commit và thời điểm dừng.
4. **Khởi động worker mới** từ checkpoint thực, không tự chỉnh offset bằng tay.
5. **Đợi nguồn/sink về cùng mốc cắt**; phân biệt “đã ACK” với “đã publish”.
6. **Kiểm tra ledger và output**: `missing ID`, `extra ID`, `duplicated effect`, tổng theo khách hàng và cửa sổ.
7. **Lặp lại** ở nhiều vị trí, kiểu lỗi và số lượng worker; lưu seed/config để tái hiện.

Khi không điều khiển được thời điểm crash chính xác, đặt **hook kiểm thử** quanh ranh giới giao dịch và dùng proxy gây lỗi mạng, fault-injection framework hoặc test harness phù hợp. Không sử dụng `Thread.sleep()` đơn thuần để giả định crash luôn xảy ra đúng giữa hai commit.

## 11. Batch, streaming và phân tán khác nhau ở đâu?

### 11.1. Batch

Một batch có thể đọc nhiều file và tạo bảng tổng. Thiết kế an toàn:

- Input snapshot/manifest liệt kê **đúng tập file**, checksum và phiên bản rule.
- Ghi kết quả vào đường dẫn hoặc bảng **candidate** riêng theo `runId`, không sửa in-place bản đang phục vụ.
- Sau khi xử lý hết, ghi manifest kết quả và đối soát; chỉ khi PASS mới công bố bằng con trỏ/transaction phù hợp.
- Khi worker chết, retry dùng cùng `runId` để nhận dạng các output đã commit hoặc tạo phiên bản candidate mới có kiểm soát.
- Một batch “DONE” nhưng thiếu một partition hoặc file không đạt tiêu chí không mất dữ liệu.

### 11.2. Streaming và cửa sổ thời gian

Khi dùng event time, khóa đối soát có thể là `(customerId, windowStart)`. Ví dụ với cửa sổ UTC `[10:00, 10:05)`, sự kiện lúc `10:04:59.999` thuộc cửa sổ bắt đầu 10:00; `10:05:00.000` thuộc cửa sổ 10:05. Ngoài dedup, cần kiểm tra:

- **Watermark và allowed lateness:** sự kiện đến muộn có được áp dụng, sửa cửa sổ đã xuất hay đưa vào nhánh late/drop?
- **State retention:** mất dấu dedup hoặc xóa window state quá sớm sẽ khiến replay sai.
- **Timer và checkpoint:** restore phải phục hồi cả state cửa sổ, lịch timer và vị trí nguồn theo hợp đồng runtime.
- **Output cập nhật:** nếu window có nhiều phiên bản tạm, sink phải hỗ trợ upsert/retraction hay version output; không xem mỗi thông điệp cập nhật là một khoản cộng mới.
- **Backpressure:** GC pause hoặc sink chậm có thể làm lag tăng; giới hạn queue và tốc độ replay, không hy sinh tính đúng để xử lý nhanh hơn.

Một sự kiện được xử lý **đúng một lần** vẫn có thể không xuất hiện trong kết quả cuối nếu chính sách quá muộn cho phép loại. Khi đó “không mất dữ liệu” phải được định nghĩa cho cả **đầu ra nghiệp vụ** và **dấu vết loại có chủ đích**.

### 11.3. Phân tán và nhiều partition

Bài mẫu có một offset tuyến tính. Trong hệ thống nhiều partition, cần:

- Lưu checkpoint theo **(topic/stream, partition)**; mốc cắt là vector offset, không lấy offset cực đại chung.
- Bảo đảm mỗi khóa cần thứ tự có cùng owner, hoặc dùng đồng bộ/transaction bảo toàn quy tắc.
- Khi rebalance, **fencing** ngăn worker mất lease tiếp tục ghi state/sink.
- Kiểm tra worker cũ và mới có thể xử lý cùng event trong khoảng chuyển giao: dedup và transaction vẫn phải chống double count.
- Khi rescale, khôi phục đúng state và rule version; không “tạo lại map trống” rồi nối vào checkpoint cũ.

Với CDC **update/delete**, `eventId` riêng lẻ chưa đủ: cần biết `recordId`, `version`, payload trước/sau và cách thu hồi đóng góp cũ. Khi sửa khóa join hay window, bản ghi có thể chuyển nhóm; test phải kiểm tra trừ ở nhóm cũ và cộng vào nhóm mới. Đừng áp công thức append-only của bài mẫu cho CDC mà không thay hợp đồng.

## 12. Đối soát phục hồi: không chỉ một tổng chung

Một báo cáo đầy đủ nên ghi:

| Nhóm | Ví dụ chỉ số | Ý nghĩa |
| --- | --- | --- |
| Nguồn | `input_cut`, `offset_by_partition`, `records_read` | Nhánh nào đã nhìn thấy bản ghi nào |
| Định danh | `unique_event_ids`, `replay_deliveries`, `conflicts` | Trùng hợp lệ hay xung đột payload |
| Tính đúng | `totals_by_key`, `mismatched_keys`, `missing_keys` | Sai bản ghi/khóa nào |
| State | `checkpoint_version`, `last_committed_offset`, `dedup_size` | Có thể resume đúng sau crash không |
| Lỗi | `quarantined_records`, `retry_attempts`, `unknown_commits` | Các trường hợp chưa đủ điều kiện hoàn tất |
| Hiệu năng | `source_lag`, `sink_latency`, `checkpoint_duration`, `backpressure` | Recovery có bắt kịp tải mà không quá sức không |

Với bộ fixture của bài, biên bản PASS cuối cùng có thể là:

```text
source_cut                 : offset 5
records_in_source          : 6
unique_event_ids           : 5
duplicate_delivery_rows    : 1
paid_positive_unique_ids   : 3
processed_ids_in_sink      : {e1,e2,e3,e4,e5}
last_committed_offset      : 5
expected_totals_cents      : {A=125, B=200}
actual_totals_cents        : {A=125, B=200}
mismatched_keys            : 0
missing_or_extra_ids       : 0
status                     : VERIFIED
```

Nếu checkpoint đã tới 5 nhưng `processedIds` thiếu `e4`, đó là tín hiệu nguy hiểm dù kết quả của một phép tổng cuối vô tình bằng nhau. Nếu tổng A giảm, cần xác minh dữ liệu nguồn, sự kiện lọc, state, version rule và lỗi sink. Nếu chưa đợi một partition hoàn tất mốc cut, gắn trạng thái `NOT_READY` chứ không báo sai thuật toán.

### 12.1. Dùng full recomputation làm oracle nhưng vẫn cần đáp án độc lập

Hàm `fullRecompute()` trong bài quét toàn bộ input rồi dựng tập ID duy nhất, không sử dụng state tăng dần. Đây là một oracle thuận tiện. Tuy nhiên, nếu hai thuật toán chia sẻ cùng một quy tắc chuẩn hóa sai, chúng vẫn có thể khớp nhau. Vì vậy kiểm thử còn cần **đáp án tính tay**, dữ liệu biên, property-based testing và kiểm tra hợp đồng nghiệp vụ với người chịu trách nhiệm.

## 13. Những lỗi thiết kế cần chủ động phát hiện

| Sai lầm | Hậu quả | Phép thử gợi ý |
| --- | --- | --- |
| Commit offset trước sink | Mất bản ghi khi crash đúng khoảng giữa | Inject crash sau offset nhưng trước sink |
| Cộng totals trước rồi mới lưu dedup marker ở transaction khác | Sau crash replay cộng lần hai | Crash sau cộng, trước marker |
| Ghi marker trước rồi mới cộng ở transaction khác | Marker tồn tại nhưng tổng thiếu | Crash sau marker, trước cộng |
| Chỉ dedup trong `HashSet` RAM của worker | Mất dấu sau kill/redeploy | Khởi động process mới, phát lại nguồn |
| TTL marker ngắn hơn thời gian replay | Sự kiện cũ lại được cộng | Replay event nằm ngoài TTL |
| Cùng ID nhưng payload khác bị bỏ qua | Che giấu xung đột dữ liệu | Test khác `amountCents` nhưng cùng `eventId` |
| Dùng `double` tính doanh thu | Sai số tổng hoặc lệch theo thứ tự | Test cent, overflow và kết quả theo khóa |
| Chỉ kiểm tra `job.status=SUCCESS` | Không thấy sink thiếu partition/bản ghi | Đối soát source cut, counts, IDs, totals |
| Tự bỏ poison event rồi commit offset | Thất lạc dữ liệu không có audit | Kiểm tra quarantine bền vững trước commit |
| Replay dữ liệu CDC như append-only | Double count khi update và không xử lý delete | Test update, tombstone, version |
| Tái dùng checkpoint khi đổi rule | State có ngữ nghĩa cũ, tổng không còn đúng | Rebuild/migration + full recomputation |
| Không kiểm tra sink sau timeout commit | Retry lặp hoặc tuyên bố thất bại sai | Truy vấn theo ID, retry idempotent |

## 14. Bài tập mở rộng

**Bài 1 — Crash đúng lúc có duplicate.** Tiêm lỗi sau sink commit tại offset 3 (bản `e2` bị phát lại). Trước và sau restart, quan sát `processedIds`, `totals` và `lastCommitted`. Giải thích tại sao checkpoint vẫn phải tiến qua offset 3 dù không cộng thêm tiền.

**Bài 2 — Cố ý tạo lỗ hổng.** Tách thao tác `processed.put(id)` và `totals.merge(...)` thành hai giao dịch không chung commit. Mô tả hai điểm crash dẫn tới **mất** hoặc **nhân đôi** kết quả. Đề xuất cách sửa bằng DB transaction.

**Bài 3 — Nhiều partition.** Chia sáu sự kiện vào hai partition có offset riêng. Thiết kế `Map<Partition, Offset>`, mốc đối soát dạng vector và test khi một partition đã tới offset cuối nhưng partition kia còn lag. Đừng dùng `max(offset)` làm bằng chứng chung.

**Bài 4 — Event đến muộn.** Thêm `eventTime`, tumbling window 5 phút và watermark. Cho một event đã được dedup đến sau khi window được công bố; xác định liệu phải điều chỉnh output, tạo bản sửa hay cách ly theo chính sách.

**Bài 5 — CDC update.** Biến `e2` thành một thực thể `orderId=o2` có `version=1 amount=200` và `version=2 amount=250`. Thiết kế lại state theo `orderId/version`, trừ đóng góp cũ trước khi cộng đóng góp mới; thêm tombstone xóa bản ghi rồi replay phiên bản cũ để chứng minh không hồi sinh.

**Bài 6 — Kết nối sink thật.** Trên môi trường kiểm thử, tạo bảng marker và tổng trong DB transactional, sau đó kill worker tại điểm **DB COMMIT xong nhưng offset chưa COMMIT**. So `processed_events`, `customer_totals` và mốc nguồn với oracle. Lặp lại sau lỗi mạng trả timeout không rõ commit.

## 15. Runbook ngắn cho một sự cố phục hồi

1. **Phát hiện:** ghi `jobId`, loại lỗi, khoảng thời gian, partition/offset, backlog và dữ liệu bị tác động.
2. **Khoanh vùng:** xác nhận source retention còn đủ, snapshot/rule version không đổi, checkpoint cuối đáng tin cậy và sink đã commit đến đâu.
3. **Dừng an toàn:** tránh hai worker cùng ghi state nếu không có fencing/transaction; giữ nguyên dữ liệu để điều tra.
4. **Xác định ranh giới:** trước sink, sau sink trước offset, hay sau offset? Nếu timeout không rõ trạng thái, hỏi sink bằng identity thay vì đoán.
5. **Phê duyệt phục hồi:** chốt `inputCut`, source offset vector, rule version, idempotency policy, quota và phạm vi sink; không cho backfill tự ghi đè kết quả đang phục vụ.
6. **Replay có kiểm soát:** bắt đầu từ checkpoint hợp lệ, rate limit khi cần, tiếp tục dùng marker bền vững; ghi log/correlation ID cho retry.
7. **Đối soát:** so bản ghi theo ID, tổng theo khóa/window và tình trạng DLQ trên **cùng mốc**, không chỉ nhìn message count hay status job.
8. **Công bố:** chỉ publish candidate sau khi kiểm chứng và được phê duyệt, dùng con trỏ/transaction có điều kiện để không lộ kết quả dở.
9. **Báo cáo:** lưu nguyên nhân, timeline, số lần retry, sai lệch trước/sau, RTO/RPO đạt được và bằng chứng phục hồi.
10. **Ngăn tái phát:** bổ sung test injection, alert về checkpoint lag/mismatch, giới hạn replay và kiểm tra retention của nguồn/marker.

## 16. Checklist hoàn thành bài lab

- [ ] Có fixture bất biến với ít nhất một event bị phát lại và đáp án tổng theo khóa tính tay.
- [ ] Tách danh tính sự kiện khỏi offset nguồn; trùng ID cùng payload có tác dụng một lần.
- [ ] Marker chống trùng và business effect thuộc **cùng ranh giới commit**.
- [ ] Checkpoint chỉ được cập nhật sau khi sink đã có kết quả bền vững hoặc quarantine được ghi theo hợp đồng.
- [ ] Đã tiêm lỗi trước sink, sau sink trước checkpoint và sau checkpoint trước ACK.
- [ ] Khởi động worker mới từ state/checkpoint được giữ lại, không lén reset kết quả.
- [ ] Kiểm tra toàn bộ ID, tổng theo từng khóa và vị trí cuối sau mỗi lần phục hồi.
- [ ] Test phát hiện payload xung đột cùng ID, nguồn thiếu offset và tràn số.
- [ ] Phân biệt kết quả mô phỏng trong RAM với bảo đảm giao dịch bền vững của DB/broker thật.
- [ ] Có kế hoạch kiểm thử thêm cho multi-partition, state/window, backpressure, DLQ và CDC nếu hệ thống sử dụng chúng.
- [ ] Có gói bằng chứng đối soát, runbook và tiêu chí PASS/FAIL trước khi publish.

**Ghi nhớ:** Khôi phục an toàn không được chứng minh bằng việc “worker chạy lại không lỗi”. Điều phải chứng minh là **mọi sự kiện đã được xác nhận đều có kết quả bền vững, mọi lần phát lại đều không nhân đôi hiệu ứng, và kết quả cuối khớp oracle tại cùng mốc nguồn và cùng quy tắc**. Hãy chủ động tiêm lỗi **giữa các ranh giới commit**, không chỉ ở đầu và cuối job.
