# Đếm theo khóa với cửa sổ và dữ liệu đến không đúng thứ tự

Trong dự án này, ta xây dựng một pipeline đếm lượt xem theo khóa campaign trong các cửa sổ thời gian một phút. Event có thể đến trễ hoặc sai thứ tự so với timestamp xảy ra; pipeline vẫn phải đưa event vào đúng cửa sổ event-time, cập nhật kết quả khi event đến muộn trong giới hạn cho phép, và chốt kết quả khi watermark đi qua thời hạn cuối.

Đây là bài thực hành thuộc chương **Dự án thực hành** của module **DATAFLOW_PROGRAMMING**. Bài tập nối các khái niệm dataflow graph, key-based state, windowing, event time, watermark, late event, idempotency, state cleanup và output correction thành một chương trình Java 17 có thể kiểm thử bằng timeline xác định.

Ta dùng một implementation nhỏ, độc lập framework để nhìn rõ semantics. Trong production, cùng contract này có thể được hiện thực bằng một stream processor có keyed state/checkpoint hoặc bằng các operator Reactive Streams có state store riêng. Một Publisher đơn thuần không tự cung cấp event-time windows, watermark hay durable recovery.

## 1. Mục tiêu và kết quả cần đạt

Sau khi hoàn thành, bạn có thể:

- Định nghĩa event-time tumbling window theo khoảng nửa mở [start, end);
- Đếm event theo key và window;
- Phân biệt event time với processing time;
- Tạo watermark từ mức độ out-of-order cho phép;
- Kết hợp watermark từ nhiều source partition;
- Xử lý event đến sau khi window đã phát kết quả nhưng trước khi hết allowed lateness;
- Phát correction có revision và một kết quả final;
- Loại duplicate theo event ID trong retention horizon;
- Thu hồi window state và dedup state đúng thời điểm;
- Viết test tái lập cho out-of-order, late, too-late, duplicate và watermark.

<badge>Deliverable</badge>

Một EventTimeWindowCounter Java 17, bộ test theo timeline, bảng output mong đợi, cùng checklist để chuyển implementation in-memory thành pipeline có checkpoint và sink bền vững.

## 2. Bài toán nghiệp vụ

Một website chạy nhiều campaign. Mỗi lần người dùng xem trang, source phát một event:

```json
{
  "eventId": "evt-1001",
  "campaignId": "summer-sale",
  "eventTime": "2026-12-06T10:00:12Z"
}
```

Dashboard cần số lượt xem của mỗi campaign theo từng phút. Source có thể gửi event trễ do mạng, batching, retry hoặc partition xử lý khác tốc độ. Ví dụ event xảy ra lúc 10:00:12 có thể đến sau event xảy ra lúc 10:00:45.

Count trong project là số PageView event duy nhất theo eventId, không phải số user duy nhất. Nếu cần unique users, state phải lưu tập userId hoặc approximate distinct structure như HyperLogLog theo window; đó là một bài toán khác về memory và accuracy.

Nếu dùng processing time để gán cửa sổ, event trễ có thể bị đếm vào phút nhận được thay vì phút xảy ra. Vì vậy bài toán sử dụng event time.

### Yêu cầu nghiệp vụ

1. Mỗi event hợp lệ được tính vào đúng campaign và cửa sổ event-time.
2. Cửa sổ có độ dài một phút, căn theo epoch UTC.
3. Event đến sai thứ tự vẫn được chấp nhận nếu window chưa hết thời hạn nhận dữ liệu.
4. Sau lần phát kết quả ban đầu, event đến muộn trong allowed lateness được tính lại và phát correction.
5. Khi watermark đi qua cleanup time, kết quả được đánh dấu final và state được xóa.
6. Duplicate eventId không được tăng count lần thứ hai trong deduplication horizon.
7. Event quá muộn được phân loại để quarantine/metrics, không âm thầm cộng vào cửa sổ đã chốt.

Trong project, eventId là định danh duy nhất trên toàn nguồn trong deduplication horizon. Nếu chỉ duy nhất trong từng producer, hãy ghép producerId vào dedup key.

## 3. Chốt semantics trước khi viết code

Để tránh hiểu watermark theo nhiều cách khác nhau, project định nghĩa contract cụ thể:

| Khái niệm | Contract của project |
| --- | --- |
| Window | Khoảng nửa mở [start, end), start được căn theo epoch |
| Event time | Timestamp xảy ra trong payload |
| Watermark W | Hệ thống kỳ vọng không còn event có eventTime nhỏ hơn W |
| Window firing | Phát kết quả lần đầu khi W >= end |
| Allowed lateness L | Giữ state thêm L sau end |
| Cleanup | Chốt final và xóa state khi W >= end + L |
| Late update | Event thuộc window đã firing nhưng W < end + L |
| Too late | Event thuộc window có W >= end + L |
| Duplicate | Event ID đã được chấp nhận trong retention horizon |

Đây là quy ước của bài tập. Một số framework biểu diễn window bằng maxTimestamp = end - 1 millisecond và trigger khi watermark đạt maxTimestamp; khi triển khai trên framework cụ thể, ánh xạ lại boundary theo đúng API của framework.

### Vì sao dùng [start, end)?

Hai window liên tiếp không chồng nhau:

- Window thứ nhất: [10:00:00, 10:01:00)
- Window thứ hai: [10:01:00, 10:02:00)

Event đúng 10:01:00 thuộc window thứ hai. Không event nào bị đếm vào cả hai window.

## 4. Phân biệt event time và processing time

| Loại thời gian | Nguồn | Dùng để |
| --- | --- | --- |
| Event time | Timestamp trong event | Gán window theo thời điểm nghiệp vụ |
| Ingestion time | Thời điểm source/collector nhận event | Đo trễ từ producer tới hệ thống |
| Processing time | Đồng hồ worker khi xử lý | Timeout, vận hành và scheduling |

Ví dụ:

| Event | Event time | Processing time |
| --- | --- | --- |
| E1 | 10:00:12 | 10:00:13 |
| E2 | 10:00:45 | 10:00:46 |
| E3 | 10:00:20 | 10:01:05 |

E3 tới sau E2 nhưng vẫn thuộc window 10:00–10:01. Nếu gán window theo processing time, E3 sẽ bị đếm nhầm sang phút 10:01.

Không dùng timestamp client một cách mù quáng. Cần xác thực timezone, clock skew, timestamp tương lai bất thường và nguồn phát timestamp. Nếu producer clock sai, event-time window cũng sai.

Implementation chuyển Instant sang epoch millisecond, vì vậy timestamp có độ chính xác nhỏ hơn millisecond sẽ bị truncate khi tính window. Nếu nghiệp vụ cần microsecond/nanosecond precision, dùng đơn vị thời gian tương ứng xuyên suốt window arithmetic và storage.

## 5. Thiết kế dataflow graph

```mermaid
flowchart LR
    S["Event source"] --> V["Validate schema"]
    V --> D["Deduplicate eventId"]
    D --> K["Key by campaignId"]
    K --> A["Keyed window state / count"]
    S -. "event-time progress" .-> T["Watermark / timers"]
    T --> A
    A --> O["Revisioned output"]
    O --> DB["Upsert sink"]
    D -. "invalid / too-late" .-> DLQ["Quarantine"]
    D -. "duplicate" .-> M["Duplicate metric"]
```

Mỗi stage có một trách nhiệm:

- Validate: kiểm tra eventId, campaignId và eventTime;
- Deduplicate: chặn delivery lặp trong horizon đã chọn;
- Key/window: xác định state key là campaignId + window start;
- Count state: cập nhật counter;
- Watermark/timer: phát provisional result, correction và final result;
- Sink: ghi kết quả theo revision để update đến sai thứ tự không ghi đè dữ liệu mới hơn.

Trong implementation nhỏ, các stage được gom vào một class để dễ chạy. Trong distributed runtime, mỗi stage có thể là operator riêng.

Khi phân tán, hai state key khác nhau: deduplication cần partition theo eventId, còn aggregation cần partition theo campaignId + window. Graph có thể cần repartition/shuffle giữa hai operator; không giả định một partitioning strategy tối ưu cho cả hai.

## 6. Mô hình event và output

Input record:

```java
public record PageView(
    String eventId,
    String campaignId,
    Instant eventTime
) {}
```

State key:

```text
(campaignId, windowStart, windowEnd)
```

Output record:

```java
public record CountResult(
    WindowKey window,
    long count,
    long revision,
    boolean finalResult
) {}
```

revision tăng mỗi lần phát kết quả cho cùng một window. Sink có thể dùng khóa (campaignId, windowStart) và chỉ chấp nhận revision lớn hơn revision đang lưu. Cách này bảo vệ khi hai async write hoàn tất sai thứ tự.

## 7. Tính window cho từng event

Với window size S millisecond và event timestamp t:

\[
start = \left\lfloor \frac{t}{S} \right\rfloor \times S
\]

\[
end = start + S
\]

Trong Java, dùng Math.floorDiv thay vì phép chia số nguyên thông thường để xử lý đúng timestamp trước epoch:

```java
long start = Math.multiplyExact(
    Math.floorDiv(eventTimeMillis, windowSizeMillis),
    windowSizeMillis
);
long end = Math.addExact(start, windowSizeMillis);
```

Ví dụ S = 60.000 ms:

| Event time | Window start | Window end |
| --- | --- | --- |
| 10:00:00.000 | 10:00:00 | 10:01:00 |
| 10:00:59.999 | 10:00:00 | 10:01:00 |
| 10:01:00.000 | 10:01:00 | 10:02:00 |

## 8. Watermark biểu diễn tiến độ event time

Watermark là tín hiệu tiến độ của event time. Theo contract của project, watermark W cho biết source/runtime kỳ vọng không còn event có timestamp nhỏ hơn W. Đây là một kỳ vọng dựa trên source behavior và out-of-order bound; watermark không phải bằng chứng toán học rằng không bao giờ có event cũ hơn.

### Watermark theo maximum observed timestamp

Một chiến lược phổ biến cho từng partition:

\[
W_p = maxEventTimeSeen_p - maxOutOfOrderness
\]

Watermark phải đơn điệu: giá trị mới không được nhỏ hơn giá trị đã phát trước đó.

Ví dụ maximum event time đã thấy là 10:01:20 và max out-of-order bound là 20 giây:

\[
W_p = 10{:}01{:}00
\]

Event đến sau có timestamp 10:00:50 vẫn có thể xuất hiện. Watermark chỉ cho biết hệ thống đã tiến tới mốc 10:01:00 theo policy; allowed lateness quyết định window còn giữ state để nhận correction bao lâu.

### Watermark không phải timer chạy theo wall clock

Nếu không có event mới, maximum observed timestamp có thể không tăng và watermark có thể đứng yên. Một hệ thống cần window đóng ngay cả khi source idle phải có chiến lược idle/periodic watermark phù hợp, nhưng không được tự đẩy watermark vượt quá dữ liệu còn có thể đến.

## 9. Kết hợp watermark từ nhiều partition

Giả sử source có ba partition P0, P1, P2. Watermark toàn source thường bị giới hạn bởi partition active chậm nhất:

\[
W_{global} = \min(W_{P0}, W_{P1}, W_{P2})
\]

Ví dụ:

| Partition | Watermark |
| --- | --- |
| P0 | 10:05:00 |
| P1 | 10:04:20 |
| P2 | 10:05:10 |
| Global | 10:04:20 |

P1 giữ global watermark lại. Đây là lý do một partition ít traffic hoặc bị kẹt có thể làm window ở toàn graph không đóng.

### Idle partition

Runtime có thể đánh dấu partition idle sau một khoảng không có dữ liệu và loại nó khỏi phép tính minimum. Khi partition hoạt động lại, event cũ có thể nằm sau global watermark và phải đi qua late-data policy.

Không đánh dấu idle quá sớm nếu source vẫn có dữ liệu in-flight. Cần xác định:

- Idle timeout;
- Cách resume partition;
- Event cũ khi partition resume;
- Metric số partition idle;
- Policy late event và replay.

## 10. Allowed lateness và vòng đời của một window

Gọi E là end của window, L là allowed lateness:

\[
cleanupTime = E + L
\]

Vòng đời:

```mermaid
stateDiagram-v2
    [*] --> Collecting
    Collecting --> Provisional: watermark >= end
    Provisional --> Provisional: late event before cleanup
    Provisional --> Final: watermark >= end + lateness
    Collecting --> Final: watermark jumps beyond cleanup
    Final --> [*]
```

| Watermark | Event thuộc window | Hành vi |
| --- | --- | --- |
| W < E | Đến đúng thứ tự hoặc sai thứ tự | Cộng count, chưa phát kết quả |
| E <= W < E + L | Window đã firing | Cộng count và phát correction |
| W >= E + L | Window đã cleanup | Đánh dấu too late, không cập nhật count |

Nếu watermark nhảy từ trước E tới sau E+L trong một lần, project phát một final result duy nhất với state hiện có. Không cần phát provisional rồi final ngay lập tức.

## 11. Ví dụ timeline mong đợi

Window: [10:00:00, 10:01:00), allowed lateness: 30 giây.

| Thứ tự nhận | Event time | Event ID | Watermark sau action | Kết quả |
| ---: | --- | --- | --- | --- |
| 1 | 10:00:10 | e1 | 09:59:50 | Count = 1 |
| 2 | 10:00:40 | e2 | 10:00:20 | Count = 2 |
| 3 | 10:00:15 | e3 | 10:00:20 | Count = 3, vẫn nhận dù timestamp nhỏ hơn watermark |
| 4 | — | — | Tiến tới 10:01:00 | Phát provisional count = 3 |
| 5 | 10:00:55 | e4 | 10:01:00 | Late update, correction count = 4 |
| 6 | — | — | Tiến tới 10:01:30 | Phát final count = 4 |
| 7 | 10:00:50 | e5 | 10:01:30 | Too late, không đổi count |

Điểm quan trọng: event e3 có timestamp nhỏ hơn watermark hiện tại nhưng window vẫn chưa firing tại thời điểm nhận (W < end). Event e4 tới sau lần firing nhưng trước cleanup nên được nhận và làm thay đổi kết quả. Event e5 tới đúng sau cleanup nên bị từ chối theo contract.

## 12. Khởi tạo project Java 17

Tạo một project Java 17 đơn giản với một class chính. Không cần framework để chạy mô hình; mục đích là kiểm chứng semantics trước khi đưa vào runtime phân tán.

Các kiểu dữ liệu và imports:

```java
import java.time.Instant;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashMap;
import java.util.Iterator;
import java.util.List;
import java.util.Map;
import java.util.Objects;

public final class EventTimeWindowCounter {
    public enum Disposition {
        ACCEPTED,
        DUPLICATE,
        TOO_LATE
    }

    public record PageView(
        String eventId,
        String campaignId,
        Instant eventTime
    ) {
        public PageView {
            if (eventId == null || eventId.isBlank()) {
                throw new IllegalArgumentException("eventId is required");
            }
            if (campaignId == null || campaignId.isBlank()) {
                throw new IllegalArgumentException("campaignId is required");
            }
            Objects.requireNonNull(eventTime, "eventTime");
        }
    }

    public record WindowKey(
        String campaignId,
        long startMillis,
        long endMillis
    ) {}

    public record CountResult(
        WindowKey window,
        long count,
        long revision,
        boolean finalResult
    ) {}

    public record EventOutcome(
        Disposition disposition,
        List<CountResult> emitted
    ) {
        public EventOutcome {
            emitted = List.copyOf(emitted);
        }
    }

    private static final class WindowState {
        private long count;
        private long revision;
        private boolean fired;
    }

    private final long windowSizeMillis;
    private final long allowedLatenessMillis;
    private final long dedupRetentionMillis;
    private final Map<WindowKey, WindowState> windows = new HashMap<>();
    private final Map<String, Long> seenEventIdsUntil = new HashMap<>();
    private long watermarkMillis = Long.MIN_VALUE;

    public EventTimeWindowCounter(
        long windowSizeMillis,
        long allowedLatenessMillis,
        long dedupRetentionMillis
    ) {
        if (windowSizeMillis <= 0) {
            throw new IllegalArgumentException("window size must be positive");
        }
        if (allowedLatenessMillis < 0) {
            throw new IllegalArgumentException("allowed lateness cannot be negative");
        }

        long minimumDedupRetention =
            Math.addExact(windowSizeMillis, allowedLatenessMillis);
        if (dedupRetentionMillis < minimumDedupRetention) {
            throw new IllegalArgumentException(
                "dedup retention must cover window size + allowed lateness"
            );
        }

        this.windowSizeMillis = windowSizeMillis;
        this.allowedLatenessMillis = allowedLatenessMillis;
        this.dedupRetentionMillis = dedupRetentionMillis;
    }

    public EventOutcome onEvent(PageView event) {
        Objects.requireNonNull(event, "event");
        long eventMillis = event.eventTime().toEpochMilli();

        long start = Math.multiplyExact(
            Math.floorDiv(eventMillis, windowSizeMillis),
            windowSizeMillis
        );
        long end = Math.addExact(start, windowSizeMillis);
        long cleanupTime = Math.addExact(end, allowedLatenessMillis);

        if (watermarkMillis >= cleanupTime) {
            return new EventOutcome(Disposition.TOO_LATE, List.of());
        }

        Long previousExpiry = seenEventIdsUntil.get(event.eventId());
        if (previousExpiry != null && previousExpiry > watermarkMillis) {
            return new EventOutcome(Disposition.DUPLICATE, List.of());
        }

        long dedupExpiry = Math.addExact(eventMillis, dedupRetentionMillis);
        seenEventIdsUntil.put(event.eventId(), dedupExpiry);

        WindowKey key = new WindowKey(event.campaignId(), start, end);
        WindowState state = windows.computeIfAbsent(
            key,
            ignored -> new WindowState()
        );
        state.count = Math.addExact(state.count, 1);

        if (!state.fired && watermarkMillis >= end) {
            // First event for this key/window can itself arrive after firing.
            state.fired = true;
        }

        if (state.fired) {
            return new EventOutcome(
                Disposition.ACCEPTED,
                List.of(snapshot(key, state, false))
            );
        }
        return new EventOutcome(Disposition.ACCEPTED, List.of());
    }

    public List<CountResult> onWatermark(Instant newWatermark) {
        Objects.requireNonNull(newWatermark, "newWatermark");
        long next = newWatermark.toEpochMilli();
        if (next < watermarkMillis) {
            throw new IllegalArgumentException("watermark must be monotonic");
        }
        watermarkMillis = next;

        List<CountResult> emitted = new ArrayList<>();
        Iterator<Map.Entry<WindowKey, WindowState>> iterator =
            windows.entrySet().iterator();

        while (iterator.hasNext()) {
            Map.Entry<WindowKey, WindowState> entry = iterator.next();
            WindowKey key = entry.getKey();
            WindowState state = entry.getValue();
            long cleanupTime = Math.addExact(
                key.endMillis(),
                allowedLatenessMillis
            );

            if (watermarkMillis >= cleanupTime) {
                emitted.add(snapshot(key, state, true));
                iterator.remove();
            } else if (!state.fired && watermarkMillis >= key.endMillis()) {
                state.fired = true;
                emitted.add(snapshot(key, state, false));
            }
        }

        seenEventIdsUntil.entrySet().removeIf(
            entry -> entry.getValue() <= watermarkMillis
        );
        sortResults(emitted);
        return List.copyOf(emitted);
    }

    public List<CountResult> finish() {
        List<CountResult> emitted = new ArrayList<>();
        for (Map.Entry<WindowKey, WindowState> entry : windows.entrySet()) {
            emitted.add(snapshot(entry.getKey(), entry.getValue(), true));
        }
        windows.clear();
        seenEventIdsUntil.clear();
        sortResults(emitted);
        return List.copyOf(emitted);
    }

    private static CountResult snapshot(
        WindowKey key,
        WindowState state,
        boolean finalResult
    ) {
        state.revision = Math.addExact(state.revision, 1);
        return new CountResult(
            key,
            state.count,
            state.revision,
            finalResult
        );
    }

    private static void sortResults(List<CountResult> results) {
        results.sort(
            Comparator
                .comparing((CountResult result) ->
                    result.window().campaignId())
                .thenComparingLong(result -> result.window().startMillis())
        );
    }
}
```

### Vì sao dedup retention phải đủ dài?

Một event nằm ở đầu window có thể cần giữ event ID cho tới cleanup time của window. Vì vậy cấu hình tối thiểu trong project là:

\[
dedupRetention \ge windowSize + allowedLateness
\]

Production có thể cần retention dài hơn để bao phủ source replay/retry horizon. Nếu dedup store hết hạn trước khi window cleanup, duplicate có thể làm count tăng sai.

Implementation trên dùng in-memory HashMap để minh họa. State và dedup map không durable; process restart sẽ mất chúng. Không dùng class này như exactly-once processor production nếu chưa bổ sung checkpoint/state backend và sink idempotency.

Class demo giả định mọi lời gọi onEvent, onWatermark và finish được serialize trên một operator thread. HashMap không thread-safe; nếu nhiều worker cùng cập nhật, hãy partition theo campaignId và giữ một owner cho mỗi key, hoặc dùng mailbox/single-thread executor. Chỉ thêm synchronized không thay thế thiết kế ordering giữa event và watermark.

## 13. Chạy một timeline xác định

Tạo helper để tạo event và hiển thị output:

```java
import java.time.Instant;

static EventTimeWindowCounter.PageView event(
    String id,
    String campaign,
    Instant base,
    long offsetSeconds
) {
    return new EventTimeWindowCounter.PageView(
        id,
        campaign,
        base.plusSeconds(offsetSeconds)
    );
}
```

Ví dụ driver:

```java
Instant base = Instant.parse("2026-12-06T10:00:00Z");
long minute = 60_000L;
long lateness = 30_000L;

var counter = new EventTimeWindowCounter(
    minute,
    lateness,
    5 * minute
);

counter.onEvent(event("e1", "summer-sale", base, 10));
counter.onEvent(event("e2", "summer-sale", base, 40));

var outOfOrder = counter.onEvent(
    event("e3", "summer-sale", base, 15)
);
if (outOfOrder.disposition()
        != EventTimeWindowCounter.Disposition.ACCEPTED) {
    throw new AssertionError("out-of-order event should be accepted");
}

var duplicate = counter.onEvent(
    event("e2", "summer-sale", base, 40)
);
if (duplicate.disposition()
        != EventTimeWindowCounter.Disposition.DUPLICATE) {
    throw new AssertionError("duplicate must not increase the count");
}

var firstFire = counter.onWatermark(base.plusSeconds(60));
System.out.println(firstFire);

var late = counter.onEvent(
    event("e4", "summer-sale", base, 55)
);
System.out.println(late.emitted());

var finalResult = counter.onWatermark(base.plusSeconds(90));
System.out.println(finalResult);

var tooLate = counter.onEvent(
    event("e5", "summer-sale", base, 50)
);
if (tooLate.disposition()
        != EventTimeWindowCounter.Disposition.TOO_LATE) {
    throw new AssertionError("event after cleanup must be too late");
}
```

Driver sử dụng cùng class và helper đã khai báo ở trên. Có thể đặt tất cả trong một file demo hoặc chuyển helper vào test fixture.

Caller phải route Disposition.TOO_LATE sang quarantine/side output và tăng metric; Disposition.DUPLICATE chỉ tăng duplicate metric hoặc log có kiểm soát. Không biến hai trường hợp này thành exception chung khiến cả graph dừng.

## 14. Output mong đợi

Với window [10:00:00, 10:01:00) và allowed lateness 30 giây:

| Thời điểm xử lý | Action | Count | Revision | Final |
| --- | --- | ---: | ---: | --- |
| Trước watermark 10:01:00 | e1, e2, e3 được nhận | 3 | Chưa phát | — |
| Watermark = 10:01:00 | Initial firing | 3 | 1 | false |
| Nhận e4 lúc watermark 10:01:00 | Correction | 4 | 2 | false |
| Watermark = 10:01:30 | Cleanup/final | 4 | 3 | true |
| Nhận e5 sau cleanup | Too late | 4 | Không đổi | true |

Nếu sink nhận revision 3 trước revision 2 do network/async scheduling, sink phải giữ revision 3 và bỏ qua update revision 2 đến muộn.

## 15. Viết test cho window boundary

Test boundary để chắc chắn event đúng end thuộc window kế tiếp:

```java
Instant base = Instant.parse("2026-12-06T10:00:00Z");
var counter = new EventTimeWindowCounter(60_000, 30_000, 300_000);

counter.onEvent(event("a", "campaign-A", base, 59));
counter.onEvent(event("b", "campaign-A", base, 60));

var first = counter.onWatermark(base.plusSeconds(60));
var second = counter.onWatermark(base.plusSeconds(120));

// First result belongs to [10:00, 10:01).
// The event at exactly 10:01 belongs to [10:01, 10:02).
assertTrue(first.stream().anyMatch(r ->
    r.window().startMillis() == base.toEpochMilli()
));
assertTrue(second.stream().anyMatch(r ->
    r.window().startMillis() == base.plusSeconds(60).toEpochMilli()
));
```

Đoạn code là thân một test JUnit 5 có static import assertTrue. Window thứ hai chỉ firing khi watermark đạt end = 10:02:00; watermark 10:01:30 mới chỉ chốt window thứ nhất.

## 16. Test out-of-order, late và too-late

Các case tối thiểu:

| Case | Setup | Kỳ vọng |
| --- | --- | --- |
| Out-of-order trước firing | Event timestamp 40s rồi 20s, W < end | Cả hai được cộng |
| Late sau firing | W = end, event thuộc window cũ | Count tăng, revision mới |
| Event đầu tiên của key đến sau firing | Chưa có state cho key/window, W >= end và W < end + L | Tạo state, phát provisional ngay |
| Too late | W >= end + L | Disposition TOO_LATE |
| Duplicate | Gửi lại cùng eventId trong retention | Disposition DUPLICATE, count không tăng |
| Watermark lặp | Gửi lại cùng watermark | Không phát lại provisional/final |
| Watermark lùi | Gửi watermark nhỏ hơn hiện tại | Ném IllegalArgumentException |
| Watermark nhảy qua cleanup | Từ trước end sang sau end + L | Phát final một lần |
| Zero allowed lateness | L = 0, W >= end | Phát final ngay, event sau đó quá muộn |

Test duplicate cần xác nhận count và revision không đổi. Test late cần xác nhận correction có revision lớn hơn provisional và final có revision lớn hơn correction.

Ví dụ JUnit 5 cho trường hợp key/window chưa có state trước lần firing:

```java
@Test
void firstEventForKeyAfterFiringEmitsProvisionalResult() {
    Instant base = Instant.parse("2026-12-06T10:00:00Z");
    var counter = new EventTimeWindowCounter(60_000, 30_000, 300_000);

    counter.onWatermark(base.plusSeconds(60));
    var outcome = counter.onEvent(
        event("late-first", "new-campaign", base, 20)
    );

    assertEquals(EventTimeWindowCounter.Disposition.ACCEPTED,
        outcome.disposition());
    assertEquals(1, outcome.emitted().size());
    assertEquals(1, outcome.emitted().get(0).count());
    assertEquals(1, outcome.emitted().get(0).revision());
    assertFalse(outcome.emitted().get(0).finalResult());
}
```

Test này bắt lỗi thường gặp khi code chỉ phát correction nếu state đã tồn tại và đã được đánh dấu fired trước đó.

Đặt snippet trong class test JUnit 5 có import Test và static imports assertEquals, assertFalse; helper event được khai báo như ở phần driver.

## 17. Sinh watermark từ source partition

Counter ở trên nhận watermark từ bên ngoài. Source adapter chịu trách nhiệm sinh watermark.

Pseudocode cho một partition:

```java
long maxSeenEventTime = Long.MIN_VALUE;
long lastWatermark = Long.MIN_VALUE;
long outOfOrderMillis = 20_000L;

void onSourceEvent(PageView event) {
    long ts = event.eventTime().toEpochMilli();
    maxSeenEventTime = Math.max(maxSeenEventTime, ts);
    emitEvent(event);

    if (maxSeenEventTime != Long.MIN_VALUE) {
        long candidate = maxSeenEventTime - outOfOrderMillis;
        lastWatermark = Math.max(lastWatermark, candidate);
        emitWatermark(Instant.ofEpochMilli(lastWatermark));
    }
}
```

Đây là pseudocode rút gọn; trong production cần xử lý overflow, phát watermark theo cadence và bảo đảm event được chuyển tới operator trước watermark mới trên cùng channel có thứ tự (hoặc dùng barrier tương đương). Nếu watermark vượt qua event đang in-flight, operator có thể phân loại nhầm event đó là late/too-late.

### Global watermark

Giữ watermark mới nhất của từng partition active và lấy minimum. Nếu một partition idle, runtime có thể loại partition khỏi phép tính sau idle timeout. Khi partition resume, event cũ hơn global watermark phải theo late-data policy.

Không tạo global watermark bằng maximum của các partition; làm vậy có thể đóng window khi partition chậm vẫn còn event hợp lệ.

## 18. Sink cần hỗ trợ correction và upsert

Một window có thể phát nhiều kết quả:

1. Provisional result;
2. Một hoặc nhiều correction;
3. Final result.

Sink nên upsert theo khóa:

```text
(campaignId, windowStart)
```

Và chỉ áp dụng update nếu revision mới hơn revision đang lưu:

```sql
INSERT INTO campaign_window_count (
    campaign_id,
    window_start,
    window_end,
    event_count,
    revision,
    is_final
)
VALUES (?, ?, ?, ?, ?, ?)
ON CONFLICT (campaign_id, window_start)
DO UPDATE SET
    event_count = EXCLUDED.event_count,
    revision = EXCLUDED.revision,
    is_final = EXCLUDED.is_final
WHERE EXCLUDED.revision > campaign_window_count.revision;
```

Đây là cú pháp minh họa theo PostgreSQL. Database khác có cú pháp upsert tương ứng. Nếu sink không thể conditional upsert, cần serialization theo window key hoặc cơ chế version check tương đương.

Revision bảo vệ khỏi update đến sai thứ tự, nhưng không tự bảo đảm exactly-once transaction giữa source offset và sink. Nếu cần phục hồi không duplicate sau crash, cần transactional sink, idempotent write và checkpoint/source offset được phối hợp theo guarantee của runtime.

## 19. Quản lý state và cleanup

State tăng theo số key và số window còn mở. Với campaign cardinality cao, nhiều window có thể tồn tại đồng thời.

Ước lượng state:

\[
N_{windows} \approx activeKeys \times activeWindowsPerKey
\]

Ngoài counter, dedup map còn giữ event ID trong retention horizon. Theo dõi:

- Số window state đang mở;
- Số key active;
- Số event ID trong dedup state;
- Bytes ước lượng của state;
- Số correction và too-late event;
- Thời gian từ end tới cleanup.

Trong class demo, HashMap chạy trong một process và chỉ cleanup khi watermark tiến. Nếu watermark đứng yên, state cũng không được dọn. Production cần watermark progress monitoring, state TTL có semantics rõ và durable state backend.

Demo chỉ phát count cho những key/window đã có event. Nếu dashboard cần hiển thị cả window có count bằng zero, cần danh mục key cần theo dõi và cơ chế tạo window/timer ngay cả khi không có event.

## 20. Xử lý partition idle và watermark bị kẹt

Một partition không phát event mới có thể giữ global watermark ở một mốc cũ. Cần phân biệt:

- Partition thực sự idle;
- Partition bị chậm do backlog;
- Partition mất kết nối;
- Partition có event nhưng timestamp không tiến;
- Partition đang replay dữ liệu lịch sử.

Không đánh dấu mọi partition im lặng là idle ngay lập tức. Idle detection nên dựa trên source heartbeat/partition activity và có timeout cấu hình.

Khi partition resume:

- Watermark không được lùi;
- Event cũ có thể bị xem là late/too-late;
- Cần side output hoặc reconciliation nếu dữ liệu đó quan trọng;
- Ghi metric số event đến từ partition vừa resume.

## 21. Kiểm thử recovery và duplicate sau restart

Implementation in-memory ở project không giữ state qua restart. Để đưa vào production, cần lưu nhất quán:

- Window count state;
- Window lifecycle/fired flag và revision;
- Deduplication state;
- Watermark hoặc source progress;
- Source offset/partition position;
- Sink commit/revision.

Method finish() chỉ được gọi sau khi source đã complete và mọi event đã được đưa qua operator (không còn event in-flight). Nếu gọi finish trước khi drain xong, event tới sau sẽ bị bỏ vì state đã được clear.

### Kịch bản crash

1. Source phát e1, e2; state count = 2.
2. Runtime phát provisional count = 2.
3. Sink commit revision 1.
4. Runtime crash trước khi checkpoint source position.
5. Source replay e1, e2.
6. Dedup/checkpoint và sink idempotency phải ngăn count thành 4 hoặc ghi đè revision mới bằng kết quả cũ.

Không thể đạt guarantee này chỉ bằng HashMap và một revision counter trong heap. Phải xác định checkpoint boundary và transactional/idempotent sink.

## 22. Metrics và vận hành

| Metric | Ý nghĩa |
| --- | --- |
| input_events_total | Số event nhận |
| accepted_events_total | Số event được cộng |
| duplicate_events_total | Số event bị deduplicate |
| late_updates_total | Số event cập nhật window đã firing |
| too_late_events_total | Số event đến sau cleanup |
| current_watermark | Tiến độ event time |
| watermark_lag | Độ trễ watermark so với max event time |
| open_windows | Số window state còn giữ |
| dedup_entries | Số event ID còn trong retention |
| corrections_total | Số lần phát correction |
| final_windows_total | Số window đã chốt |
| partition_idle_count | Số partition bị đánh dấu idle |

Không gắn eventId hoặc userId làm metric label vì cardinality tăng không giới hạn. Dùng trace/log có kiểm soát để truy vết event cụ thể.

## 23. Mở rộng project

Sau khi hoàn thành tumbling window, có thể mở rộng:

- **Sliding window:** một event thuộc nhiều window; phải tính state và fan-out tăng;
- **Session window:** window được nối theo gap thời gian và có thể merge;
- **Multiple keys:** thêm region/deviceType và đo key skew;
- **Side output:** tách malformed và too-late event;
- **Reactive Streams:** tạo Publisher/Subscriber, request theo số event có thể xử lý, nhưng giữ event-time window state riêng;
- **Distributed state:** partition theo campaignId và checkpoint keyed state;
- **Correction sink:** phát delta thay vì full count snapshot;
- **Late-event reconciliation:** lưu event quá muộn vào durable topic để chạy backfill.

## 24. Những lỗi thường gặp trong project

| Lỗi | Hậu quả | Cách sửa |
| --- | --- | --- |
| Dùng processing time làm window key | Event trễ bị đếm nhầm phút | Dùng timestamp của event |
| Coi watermark là đồng hồ wall-clock | Window đóng sai khi source idle | Sinh watermark theo source progress |
| Lấy max watermark của partition | Đóng window trước khi partition chậm phát event | Dùng minimum của partition active |
| Không có allowed lateness | Event trễ sau firing bị mất khỏi count | Giữ state thêm lateness horizon |
| Không có cleanup | Window/dedup state tăng mãi | Cleanup theo watermark/TTL |
| Cộng duplicate event | Count bị phóng đại | Dedup theo stable event ID |
| Phát correction không có revision | Sink có thể bị update cũ ghi đè | Conditional upsert theo revision |
| Gọi provisional là final | Consumer downstream chốt số quá sớm | Phân biệt provisional/final |
| Nghĩ in-memory state là durable | Restart làm mất count | Checkpoint/state backend |
| Bỏ qua idle partition | Global watermark bị kẹt | Idle detection và late policy khi resume |

## 25. Checklist hoàn thành

### Semantics

- [ ] Window là [start, end) và boundary được test.
- [ ] Event time được phân biệt với processing time.
- [ ] Watermark đơn điệu và có contract rõ.
- [ ] Global watermark lấy minimum của active partitions.
- [ ] Allowed lateness và cleanup time được định nghĩa.
- [ ] Event too late có policy riêng.

### Correctness

- [ ] Event đến sai thứ tự vẫn được gán đúng window.
- [ ] Duplicate eventId không tăng count.
- [ ] Late update phát revision mới.
- [ ] Final result chỉ phát khi cleanup.
- [ ] Sink upsert không cho revision cũ ghi đè revision mới.
- [ ] Finish chỉ chạy sau khi source complete và in-flight events đã drain.

### State và vận hành

- [ ] Window state và dedup state có cleanup.
- [ ] Watermark lag và idle partition được quan sát.
- [ ] State size/key skew có giới hạn và cảnh báo.
- [ ] Recovery/checkpoint/source offset được xác định.
- [ ] Too-late/quarantine và replay có retention policy.

## 26. Bài tập tự kiểm tra

**Câu 1.** Event có timestamp đúng 10:01:00 thuộc window [10:00:00, 10:01:00) hay window kế tiếp?

*Đáp án:* Window kế tiếp [10:01:00, 10:02:00), vì end là exclusive.

**Câu 2.** Watermark bằng 10:01:00, window kết thúc 10:01:00 và allowed lateness 30 giây. Event thuộc window đó đến lúc 10:01:10 sẽ được xử lý thế nào?

*Đáp án:* Window đã firing nhưng chưa cleanup. Event được cộng và phát correction.

**Câu 3.** Cùng event đến khi watermark đã bằng 10:01:30 thì sao?

*Đáp án:* W >= end + lateness, event là too late và không cập nhật state đã chốt.

**Câu 4.** Vì sao global watermark dùng minimum của active partition?

*Đáp án:* Window chỉ có thể đóng khi mọi partition active đã tiến qua end; dùng maximum có thể bỏ sót event từ partition chậm.

**Câu 5.** Vì sao event ID dedup retention phải ít nhất bao phủ window size + allowed lateness?

*Đáp án:* Một event ở đầu window có thể được retry tới gần cleanup time. Nếu dedup state hết hạn trước đó, duplicate có thể tăng count sai.

**Câu 6.** Vì sao output cần revision?

*Đáp án:* Provisional, correction và final có thể đi qua async sink và hoàn tất sai thứ tự. Sink chỉ áp dụng revision mới hơn.

**Câu 7.** HashMap trong demo có bảo đảm recovery sau restart không?

*Đáp án:* Không. Cần durable keyed state/checkpoint, source position và sink commit/idempotency được phối hợp.

**Câu 8.** Nếu một partition idle lâu rồi resume với event cũ, điều gì cần xảy ra?

*Đáp án:* Watermark không lùi; event phải theo late/too-late policy, side output hoặc reconciliation.

## Ghi nhớ

Đếm theo key với event-time window cần ba cơ chế phối hợp: key/window xác định nơi lưu count, watermark quyết định khi nào kết quả được phát, và allowed lateness quyết định state được giữ thêm bao lâu để nhận event trễ. Dữ liệu đến sai thứ tự không phải lỗi nếu window chưa cleanup.

Hãy định nghĩa rõ [start, end), watermark convention, partition aggregation, idle behavior và cleanup boundary. Phát provisional/correction/final với revision để sink upsert an toàn; deduplicate theo event ID trong retention horizon; cleanup state theo watermark. In-memory demo giúp kiểm chứng logic, còn production cần checkpoint, durable state, source offset và sink idempotency để phục hồi sau crash.
