# Bộ định thời và dọn dẹp trạng thái cửa sổ

Trong dataflow, một cửa sổ (window) thường giữ trạng thái tạm thời để tổng hợp các event thuộc cùng một phạm vi, chẳng hạn số giao dịch trong một phút hoặc tổng doanh thu của một tài khoản trong một giờ. Trạng thái này không nên tồn tại mãi sau khi cửa sổ đã hoàn tất. Pipeline cần biết **khi nào phát kết quả, khi nào còn chấp nhận event đến muộn và khi nào có thể xóa state cùng các timer liên quan**.

Bộ định thời (timer) giúp scheduler thực hiện hành động tại một mốc thời gian hoặc sau một khoảng chờ. Trong xử lý stream, timer có thể dựa trên event time và watermark, hoặc dựa trên processing time của runtime. Hai loại timer phục vụ mục đích khác nhau. Một timer có thể kích hoạt việc phát kết quả; một timer khác có thể đánh dấu thời điểm cleanup. Nếu nhầm lẫn hai nhiệm vụ này, pipeline có thể xóa state quá sớm, giữ state vô hạn hoặc phát kết quả trùng.

Bài thuộc chương **Thời gian và cửa sổ** của module DATAFLOW_PROGRAMMING. Nội dung tập trung vào vòng đời window state, event-time và processing-time timers, watermark, allowed lateness, TTL, hủy timer, xử lý callback cũ, checkpoint và cách triển khai minh họa bằng Java 17 cùng Reactor.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích vai trò của timer trong việc kích hoạt window, phát kết quả và dọn dẹp state.
2. Phân biệt event-time timer với processing-time timer.
3. Mô tả vòng đời một cửa sổ từ lúc tạo state tới lúc cleanup.
4. Tính thời điểm cleanup dựa trên window end và allowed lateness.
5. Phân biệt trigger, firing, window close, cleanup và state TTL.
6. Xử lý event đến muộn trước và sau thời điểm cleanup.
7. Thiết kế timer cancellation, callback idempotent và bảo vệ trước timer cũ.
8. Giải thích tác động của watermark bị chậm, partition idle và clock skew.
9. Quản lý timer cùng state qua checkpoint, phục hồi và rescale.
10. Kiểm thử timer bằng virtual clock hoặc test scheduler thay vì phụ thuộc vào thời gian chờ thực.

## 2. Vì sao window state cần timer?

Một window thường giữ các dữ liệu như:

- Tổng, số lượng, min/max hoặc accumulator.
- Key dùng để nhóm event, chẳng hạn accountId hoặc deviceId.
- Window start và window end.
- Số event đã nhận, sequence hoặc thông tin dedup.
- Trạng thái đã phát kết quả hay chưa.
- Mốc allowed lateness và cleanup deadline.
- Timer ID hoặc generation dùng để quản lý callback.

Ví dụ, một cửa sổ doanh thu theo phút có thể giữ tổng doanh thu của từng cửa hàng. Khi cửa sổ đủ điều kiện phát kết quả, hệ thống gửi tổng tạm thời hoặc kết quả on-time. Nếu cho phép event đến muộn thêm 2 phút, state cần được giữ thêm khoảng đó để cập nhật kết quả. Sau khi hết thời gian chờ, hệ thống có thể xóa accumulator và timer.

~~~mermaid
flowchart LR
    E["Incoming events"] --> W["Window assignment"]
    W --> S["Window state"]
    S --> T["Trigger timer"]
    T --> O["Emit / update result"]
    S --> C["Cleanup timer"]
    C --> D["Remove state and timers"]
~~~

Không có cleanup phù hợp, state có thể tăng theo số window và key đã từng xuất hiện. Với nguồn unbounded, đây là nguy cơ tăng bộ nhớ liên tục.

### 2.1. Timer có nhiều mục đích

| Mục đích | Hành động khi timer kích hoạt |
| --- | --- |
| Early trigger | Phát kết quả tạm khi window vẫn đang nhận event |
| On-time trigger | Phát kết quả khi watermark hoặc thời điểm window đạt mốc |
| Processing-time trigger | Phát kết quả sau một khoảng thời gian thực |
| Session timeout | Kết thúc session sau khoảng không hoạt động |
| Cleanup timer | Xóa state và timer không còn cần thiết |
| Retry timer | Thử lại một thao tác đã thất bại |
| Retention timer | Xóa state theo chính sách lưu trữ |

Một window có thể có nhiều timer. Cần ghi rõ timer nào chỉ phát kết quả, timer nào quyết định window không còn nhận dữ liệu, và timer nào thực sự xóa state.

## 3. Vòng đời của một window

Với tumbling window event time có khoảng nửa mở `[start, end)`, event có timestamp bằng start được tính vào window; event có timestamp bằng end thuộc window kế tiếp.

Một vòng đời thường có các giai đoạn:

1. **Created:** event đầu tiên tạo window state.
2. **Accumulating:** event tiếp tục cập nhật accumulator.
3. **Fired early (optional):** trigger phát kết quả tạm trong khi window còn mở.
4. **On-time fired:** watermark tiến tới mốc kết thúc window và trigger phát kết quả on-time.
5. **Allowed lateness:** state tiếp tục được giữ để chấp nhận late event theo chính sách.
6. **Cleanup:** watermark hoặc timer đạt cleanup deadline; state và timer được xóa.

~~~mermaid
stateDiagram-v2
    [*] --> CREATED: first event
    CREATED --> ACCUMULATING: update state
    ACCUMULATING --> ACCUMULATING: more events
    ACCUMULATING --> EARLY_FIRED: early trigger
    EARLY_FIRED --> ACCUMULATING: more events
    ACCUMULATING --> ON_TIME_FIRED: watermark reaches window end
    EARLY_FIRED --> ON_TIME_FIRED: watermark reaches window end
    ON_TIME_FIRED --> ALLOWED_LATENESS: retain state
    ALLOWED_LATENESS --> ALLOWED_LATENESS: accepted late event
    ALLOWED_LATENESS --> CLEANED: cleanup deadline
    CLEANED --> [*]
~~~

Tên trạng thái và điều kiện firing cụ thể phụ thuộc framework. Một số runtime gộp trạng thái on-time với allowed lateness; một số runtime cho phép nhiều lần firing hoặc correction. Nguyên tắc chung là **phát kết quả không đồng nghĩa với xóa state ngay lập tức**.

### 3.1. Ví dụ window một phút, allowed lateness hai phút

Giả sử window là `[10:00, 10:01)` và allowed lateness là 2 phút:

| Mốc event time/watermark | Hành động |
| --- | --- |
| 10:00:10 | Event đầu tiên tạo state cho window |
| 10:00:40 | Event tiếp theo cập nhật state |
| Watermark đạt 10:01 | Window đủ điều kiện on-time firing |
| Watermark tiến trong khoảng 10:01–10:03 | Late event vẫn có thể cập nhật state theo policy |
| Watermark đạt cleanup deadline 10:03 | Cleanup state và timer |
| Sau cleanup | Event cũ được route tới late side output hoặc xử lý theo policy riêng |

Mốc chính xác có thể là `>` hoặc `>=` tùy API và cách framework biểu diễn timestamp cuối window. Khi triển khai, phải theo đúng semantics của runtime và kiểm thử giá trị biên.

## 4. Event-time timer và processing-time timer

### 4.1. Event-time timer

Event-time timer được kích hoạt khi watermark của pipeline tiến tới hoặc vượt mốc timestamp đã đăng ký.

Ví dụ:
- Window kết thúc lúc 10:01.
- Cleanup deadline là 10:03.
- Đăng ký timer event-time tại 10:03.
- Timer chỉ có thể chạy khi watermark tiến qua mốc đó.

Ưu điểm:
- Gắn với thời điểm sự kiện xảy ra, phù hợp phân tích theo event time.
- Kết quả ít phụ thuộc vào tốc độ worker xử lý.
- Có thể phối hợp với allowed lateness và chính sách late event.

Hạn chế:
- Nếu watermark không tiến, timer không kích hoạt dù processing time đã trôi qua.
- Partition im lặng hoặc dữ liệu timestamp bất thường có thể làm watermark toàn cục bị chậm.
- Event đến sau cleanup cần một chính sách riêng, không thể mặc định đưa trở lại window đã xóa.

### 4.2. Processing-time timer

Processing-time timer được kích hoạt theo đồng hồ của runtime. Ví dụ, sau khi nhận event đầu tiên, hệ thống đặt timer 30 giây để flush buffer hoặc kết thúc một phiên không hoạt động.

Ưu điểm:
- Không phụ thuộc watermark.
- Phù hợp timeout, idle cleanup, retry và flush định kỳ.
- Dễ sử dụng khi nguồn không cung cấp timestamp đáng tin cậy.

Hạn chế:
- Worker bị pause hoặc scheduler bận có thể làm callback chạy muộn.
- Kết quả phụ thuộc thời gian xử lý/nhận dữ liệu, không nhất thiết phản ánh thời điểm event xảy ra.
- Khó tái lập tuyệt đối nếu dựa vào đồng hồ thật trong test hoặc replay.

| Tiêu chí | Event-time timer | Processing-time timer |
| --- | --- | --- |
| Đồng hồ | Watermark/event timestamp | Đồng hồ runtime |
| Kích hoạt | Watermark tiến qua mốc | Thời gian thực đạt deadline |
| Phù hợp | Window event time, late data | Timeout, idle cleanup, flush |
| Có thể bị chậm bởi | Watermark bị kẹt | Scheduler/worker quá tải |
| Replay | Có thể tái lập theo watermark và event | Phụ thuộc clock và semantics restore |
| Khi nguồn im lặng | Có thể không kích hoạt nếu watermark không tiến | Vẫn có thể kích hoạt |

### 4.3. Timer theo count hoặc điều kiện

Không phải mọi trigger đều dựa trên thời gian. Pipeline cũng có thể phát kết quả sau mỗi 1.000 event, khi accumulator vượt ngưỡng hoặc khi một điều kiện nghiệp vụ được thỏa mãn.

Count trigger và processing-time trigger có thể phối hợp, ví dụ phát khi đạt 1.000 event hoặc sau 5 giây, tùy điều kiện nào tới trước. Cleanup vẫn cần quy tắc riêng.

## 5. Tính cleanup deadline

Với window event time có end timestamp và allowed lateness:

\[
cleanupTime = windowEnd + allowedLateness
\]

Ví dụ:
- `windowEnd = 10:01:00`
- `allowedLateness = 2 phút`
- `cleanupTime = 10:03:00`

Ở cleanup deadline, runtime có thể xóa accumulator, timer đăng ký cho window và metadata liên quan. Nếu framework định nghĩa end timestamp là inclusive, cần chuyển đổi đúng theo độ phân giải timestamp trước khi tính cleanup.

### 5.1. Window end và cleanup time là hai mốc khác nhau

- **Window end:** ranh giới dữ liệu thuộc window.
- **On-time firing:** thời điểm trigger phát kết quả theo watermark.
- **Cleanup time:** thời điểm state không còn được giữ để chấp nhận late event.
- **TTL:** giới hạn lưu trữ state theo chính sách retention, có thể độc lập với window end.

Không nên cộng allowed lateness hai lần nếu runtime đã tự tính cleanup timestamp. Cũng không nên dùng TTL ngắn hơn allowed lateness, vì state có thể bị xóa trước khi event muộn hợp lệ đến.

### 5.2. Cửa sổ session có deadline thay đổi

Session window có thể mở rộng khi event mới đến trước khi session timeout. Nếu event mới làm thay đổi end time, timer cũ cần được hủy hoặc vô hiệu hóa, rồi đăng ký deadline mới.

Ví dụ session timeout 30 phút:
- Event lúc 10:00 tạo session kết thúc dự kiến 10:30.
- Event lúc 10:20 kéo dài session, deadline mới là 10:50.
- Timer cũ 10:30 không được phép đóng session.
- Timer mới 10:50 kết thúc session nếu không có event tiếp theo.

Đây là tình huống phổ biến cần generation/version để phân biệt callback cũ và deadline hiện hành.

## 6. Trigger, firing và cleanup không phải một thao tác

Một lỗi thiết kế phổ biến là xóa window state ngay sau lần phát kết quả đầu tiên. Nếu pipeline cho phép early firing hoặc late update, việc xóa state sẽ khiến event đến sau không thể cập nhật đúng kết quả.

| Thành phần | Vai trò | Xóa state? |
| --- | --- | --- |
| Trigger | Xác định khi nào nên phát kết quả | Không nhất thiết |
| Firing | Thực hiện phát kết quả từ state hiện có | Không nhất thiết |
| Window close/on-time | Đánh dấu window đã tới mốc event-time chính | Chưa chắc |
| Allowed lateness | Khoảng thời gian tiếp tục giữ state cho late event | Không |
| Cleanup | Xóa state và timer đã hết vòng đời | Có |
| TTL expiry | Xóa state khi hết thời gian retention | Có, theo policy |

Ví dụ, một dashboard có thể nhận:
- Kết quả early lúc 10:00:30.
- Kết quả on-time lúc 10:01:00.
- Một late correction lúc 10:02:20.
- Cleanup lúc 10:03:00.

Sink phải biết các kết quả này là bản cập nhật cho cùng window, không phải bốn window độc lập. Có thể dùng khóa kết quả `(groupKey, windowStart, windowEnd)` cùng version hoặc update type để ghi đè đúng kết quả.

## 7. Xử lý late event trước và sau cleanup

### 7.1. Late event trước cleanup

Nếu window đã on-time firing nhưng state vẫn còn trong allowed lateness, event đến muộn có thể:
- Cập nhật accumulator.
- Kích hoạt late firing.
- Tạo correction/upsert cho kết quả đã phát.
- Cập nhật counter và version của window.

Ví dụ tổng doanh thu window đã phát là 150. Một event muộn trị giá 20 đến trước cleanup; kết quả mới có thể là 170.

### 7.2. Late event sau cleanup

Sau khi state đã xóa, runtime không còn accumulator để cập nhật. Một số chính sách:

- Gửi event tới late side output hoặc DLQ.
- Ghi correction record để một pipeline đối soát khác xử lý.
- Recompute window từ nguồn lưu trữ nếu yêu cầu nghiệp vụ cho phép.
- Bỏ event và tăng metric nếu dữ liệu ngoài lateness contract không cần được nhận.

Không nên âm thầm tạo lại window đã cleanup nếu điều đó khiến sink nhận một kết quả “mới” mà không biết nó là correction của window cũ.

### 7.3. Late event và duplicate là hai vấn đề khác nhau

- **Late event:** event hợp lệ nhưng đến sau tiến độ event-time dự kiến.
- **Duplicate:** cùng một event hoặc operation được giao lại nhiều lần.
- **Out-of-order event:** event đến khác thứ tự so với sequence hoặc event time.

Một event có thể vừa late vừa duplicate. Dùng event ID hoặc idempotency key để dedup; dùng watermark/allowed lateness để quản lý độ trễ; dùng sequence nếu cần giữ thứ tự. Một cơ chế không thay thế được hai cơ chế còn lại.

## 8. State TTL và dọn dẹp timer

TTL (time-to-live) là chính sách giới hạn thời gian lưu state. Nó có thể áp dụng cho:
- State theo key không hoạt động trong một khoảng thời gian.
- Cache hoặc session metadata.
- Window state sau cleanup.
- Deduplication record cần giữ trong một khoảng replay nhất định.

TTL có thể được triển khai theo processing time hoặc event time tùy runtime. Một số hệ thống xóa state khi truy cập hoặc khi background compaction chạy; vì vậy TTL expiry không nhất thiết đồng nghĩa dữ liệu được giải phóng đúng tại mili giây deadline.

### 8.1. TTL không thay thế window cleanup

Window cleanup là quy tắc ngữ nghĩa: window đã hết thời gian chấp nhận event theo allowed lateness. TTL là quy tắc lưu trữ: state được giữ tối đa bao lâu theo policy.

Nếu TTL chỉ chạy theo processing time, nó có thể xóa state khi watermark chưa tiến đủ. Ngược lại, watermark có thể cleanup window nhưng một cache phụ hoặc dedup record vẫn cần retention lâu hơn.

### 8.2. Xóa cả timer lẫn state

Khi window cleanup, cần rà soát mọi tài nguyên gắn với window:
- Accumulator và count.
- Registered event-time timers.
- Processing-time timers.
- Reorder buffer hoặc late-event metadata.
- Callback/handle trong scheduler.
- Cache phụ và reference tới state object.
- Pending async task đang giữ state.

Nếu chỉ xóa map entry mà timer vẫn tồn tại, callback cũ có thể chạy và tạo lại state, phát kết quả sai hoặc giữ reference gây memory leak.

## 9. Hủy timer và bảo vệ trước callback cũ

Timer cancellation thường không bảo đảm callback chưa bắt đầu sẽ không chạy. Có thể xảy ra race:

1. Timer tới deadline và callback bắt đầu.
2. Event mới đến, cập nhật state và yêu cầu hủy timer cũ.
3. Callback cũ vẫn đang chạy.
4. Callback cũ xóa state hoặc phát kết quả dựa trên snapshot lỗi thời.

Một cách bảo vệ là gắn **generation/version** cho mỗi lần đăng ký timer:
- Mỗi lần gia hạn deadline, tăng generation.
- Callback mang generation đã chụp lúc đăng ký.
- Khi callback chạy, so sánh với generation hiện tại.
- Nếu khác nhau, callback cũ bỏ qua.
- Cleanup chỉ được thực hiện khi callback vẫn sở hữu generation hiện hành.

~~~mermaid
sequenceDiagram
    participant E as Event handler
    participant S as Window state
    participant T1 as Old timer
    participant T2 as New timer
    E->>S: Extend window deadline
    S->>S: generation = generation + 1
    S->>T1: cancel old timer
    S->>T2: register new generation
    T1-->>S: stale callback fires
    S-->>T1: generation mismatch, ignore
    T2-->>S: current callback fires
    S->>S: cleanup state
~~~

Cleanup cũng cần idempotent. Nếu callback, shutdown hook và retry cùng yêu cầu cleanup, chỉ một lần được quyền xóa/phát kết quả cuối. Dùng atomic state transition hoặc thao tác compare-and-set giúp tránh double cleanup.

## 10. Java 17: processing-time cleanup với ScheduledExecutorService

Ví dụ dưới đây minh họa một state store trong JVM. Mỗi window key giữ tổng và số event; mỗi event mới gia hạn inactivity TTL. Timer callback chỉ xóa state nếu generation của nó vẫn là generation hiện hành.

Ví dụ này minh họa **processing-time inactivity cleanup**. Nó không thay thế event-time timer dựa trên watermark của một stream processor phân tán.

~~~java
import java.math.BigDecimal;
import java.time.Duration;
import java.time.Instant;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;
import java.util.concurrent.Executors;
import java.util.concurrent.ScheduledExecutorService;
import java.util.concurrent.ScheduledFuture;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicReference;
import java.util.function.Consumer;

public class WindowStateCleanup implements AutoCloseable {
    record WindowKey(String groupKey, Instant windowStart) {}

    record WindowSnapshot(
        WindowKey key,
        long count,
        BigDecimal total
    ) {}

    private static final class WindowState {
        long count;
        BigDecimal total = BigDecimal.ZERO;
        long generation;
        ScheduledFuture<?> cleanupTask;
    }

    private final ConcurrentMap<WindowKey, WindowState> states =
        new ConcurrentHashMap<>();
    private final ScheduledExecutorService timer =
        Executors.newSingleThreadScheduledExecutor();
    private final long ttlMillis;
    private final Consumer<WindowSnapshot> onCleanup;

    public WindowStateCleanup(
            Duration ttl,
            Consumer<WindowSnapshot> onCleanup) {
        if (ttl.isNegative() || ttl.isZero() || ttl.toMillis() <= 0) {
            throw new IllegalArgumentException("TTL must be positive");
        }
        this.ttlMillis = ttl.toMillis();
        this.onCleanup = onCleanup;
    }

    public void add(WindowKey key, BigDecimal amount) {
        states.compute(key, (ignored, current) -> {
            WindowState state =
                current == null ? new WindowState() : current;

            if (state.cleanupTask != null) {
                state.cleanupTask.cancel(false);
            }

            state.count++;
            state.total = state.total.add(amount);
            long currentGeneration = ++state.generation;

            state.cleanupTask = timer.schedule(
                () -> cleanupIfCurrent(key, currentGeneration),
                ttlMillis,
                TimeUnit.MILLISECONDS
            );
            return state;
        });
    }

    private void cleanupIfCurrent(WindowKey key, long expectedGeneration) {
        AtomicReference<WindowSnapshot> removed = new AtomicReference<>();

        states.computeIfPresent(key, (ignored, state) -> {
            if (state.generation != expectedGeneration) {
                return state; // callback cũ, bỏ qua
            }

            removed.set(new WindowSnapshot(
                key,
                state.count,
                state.total
            ));
            return null; // xóa state đúng generation
        });

        WindowSnapshot snapshot = removed.get();
        if (snapshot != null) {
            onCleanup.accept(snapshot);
        }
    }

    @Override
    public void close() {
        timer.shutdownNow();
        states.clear();
    }

    public static void main(String[] args) throws InterruptedException {
        try (var store = new WindowStateCleanup(
                Duration.ofSeconds(2),
                snapshot -> System.out.println(
                    snapshot.key() + " count=" + snapshot.count()
                        + " total=" + snapshot.total()
                )
        )) {
            WindowKey key = new WindowKey(
                "STORE-01",
                Instant.parse("2026-12-06T10:00:00Z")
            );

            store.add(key, new BigDecimal("100.00"));
            Thread.sleep(1_000);
            store.add(key, new BigDecimal("25.00"));

            // TTL được gia hạn bởi event thứ hai.
            Thread.sleep(2_500);
        }
    }
}
~~~

Diễn tiến:
- Event đầu tiên tạo state và đặt cleanup timer 2 giây.
- Sau 1 giây, event thứ hai cập nhật tổng và tăng generation; timer cũ bị hủy.
- Callback cũ nếu vẫn chạy sẽ thấy generation không khớp và bỏ qua.
- Timer mới hết hạn sau 2 giây kể từ event thứ hai; state được snapshot rồi xóa.

### 10.1. Giới hạn của ví dụ

- Đây là state trong bộ nhớ của một JVM; process restart sẽ mất state và timer.
- TTL tính từ event cuối cùng, không phải window end cộng allowed lateness.
- Callback cleanup phát snapshot sau khi xóa map entry. Nếu sink có thể lỗi, production cần persist/outbox hoặc transaction để tránh mất snapshot giữa cleanup và emit.
- close dừng scheduler và xóa state còn lại; ứng dụng thực tế cần quyết định drain, persist hoặc discard trước khi đóng.
- Timer callback và event update được tuần tự hóa theo key nhờ ConcurrentHashMap.compute, nhưng các thao tác bên ngoài map cần có chính sách đồng bộ riêng.

## 11. Reactor: window timeout và giới hạn phạm vi buffer

Reactor cung cấp operator window theo processing time hoặc theo số lượng phần tử. Ví dụ dưới đây đóng một window khi đạt 100 event hoặc sau 1 giây, tùy điều kiện nào tới trước:

~~~java
import reactor.core.publisher.Flux;
import java.time.Duration;
import java.util.List;

public class ReactorWindowTimeout {
    record Event(String key, long amount) {}

    public static void main(String[] args) {
        Flux<Event> source = Flux.interval(Duration.ofMillis(5))
            .map(index -> new Event("STORE-01", index));

        Flux<List<Event>> batches = source
            .windowTimeout(100, Duration.ofSeconds(1))
            .concatMap(window -> window.collectList());

        batches.subscribe(batch ->
            System.out.println("Window size = " + batch.size())
        );
    }
}
~~~

Đây là window dựa trên thời gian runtime và count. Nó không tự tạo event-time watermark hoặc allowed lateness. Nếu event có timestamp nguồn, cần một framework/operator có event-time semantics để quyết định cửa sổ và cleanup theo watermark.

### 11.1. Window completion và state cleanup

Khi inner window hoàn tất, subscriber có thể phát aggregate và giải phóng collection của window. Tuy nhiên, nếu ứng dụng tự duy trì state ngoài inner publisher, state đó vẫn cần cleanup riêng.

Không nên giữ mọi window đã hoàn tất trong một list hoặc cache vô thời hạn. Cần xác định khi nào downstream đã nhận kết quả, có cần retry/replay hay không và bao lâu mới xóa metadata phục vụ dedup.

## 12. Timer trong hệ thống phân tán và checkpoint

Trong một runtime phân tán, timer và state cần được phục hồi nhất quán. Nếu state được checkpoint nhưng timer bị mất, window có thể không bao giờ cleanup. Nếu timer được phục hồi nhưng state không có, callback có thể chạy trên một window không tồn tại.

Một số nguyên tắc:

1. Snapshot state cùng danh sách timer hoặc thông tin đủ để tái tạo timer.
2. Gắn timer với key, window và generation.
3. Khi restore, đăng ký lại timer theo semantics của runtime.
4. Callback phải idempotent vì sau recovery có thể có retry hoặc callback được kích hoạt lại.
5. Khi rescale, chuyển state và timer cùng key sang owner mới.
6. Dùng owner epoch/fencing để ngăn worker cũ tiếp tục cleanup state sau khi mất quyền sở hữu.

### 12.1. Event-time timer và watermark khi restore

Event-time timer thường được phục hồi cùng event-time state và được kích hoạt khi watermark tiếp tục tiến. Nếu watermark khôi phục từ checkpoint, runtime phải đảm bảo timer không bị kích hoạt sai thứ tự so với state.

### 12.2. Processing-time timer khi restore

Timer theo processing time có thể đã quá hạn trong lúc job dừng. Runtime cần quy định timer được kích hoạt ngay sau restore, đặt lại theo thời gian còn lại hay tính lại deadline. Hành vi cụ thể phụ thuộc framework và loại timer; không nên giả định mọi thư viện đều xử lý giống nhau.

Với timeout nghiệp vụ, hãy lưu deadline tuyệt đối hoặc mốc cần thiết trong state nếu cần khôi phục đúng ý nghĩa. Khi restore, so sánh deadline với clock hiện tại và áp dụng policy đã định nghĩa.

## 13. Timer scale, watermark lag và quan sát vận hành

Một pipeline có hàng triệu key và nhiều window có thể tạo ra số lượng timer rất lớn. Timer cần được quản lý như một tài nguyên.

Các biện pháp:
- Gom các deadline gần nhau thành timer bucket nếu semantics cho phép.
- Dùng timer wheel hoặc scheduler chuyên dụng khi số timer rất lớn.
- Tránh tạo một thread cho mỗi timer.
- Hạn chế số window/key còn active bằng TTL và retention.
- Hủy timer khi window bị thay thế hoặc state không còn cần thiết.
- Theo dõi callback trễ, timer backlog và thời gian cleanup.

### 13.1. Metric nên theo dõi

| Metric | Ý nghĩa |
| --- | --- |
| Active window state count | Số window đang giữ state |
| Registered timer count | Số timer hiện hành |
| Timer firing lag | Chênh lệch giữa deadline và thời điểm callback thực thi |
| Watermark lag | Khoảng cách giữa event time mới nhất và watermark |
| Late event count | Số event đến sau mốc on-time |
| Post-cleanup event count | Số event đến sau khi state đã bị xóa |
| Cleanup duration | Thời gian xóa state và phát kết quả cuối |
| Stale callback count | Số callback bị bỏ do generation không còn hiện hành |
| State bytes | Dung lượng state theo operator/key/window |

Không nên dùng từng key hoặc windowId làm label metric có cardinality cao. Có thể ghi ID trong log/trace có kiểm soát, còn metric nên nhóm theo operator, timer type, result và partition.

### 13.2. Watermark bị kẹt

Nếu watermark không tiến, event-time cleanup timer có thể không chạy và state tiếp tục tồn tại. Cần kiểm tra:
- Partition nào không phát event hoặc chưa được đánh dấu idle.
- Timestamp nguồn có tăng đơn điệu không.
- Một producer có gửi timestamp quá cũ không.
- Watermark alignment hoặc min watermark của các input có đang chặn không.
- Có backlog khiến event time tiến chậm hơn processing time không.

Không nên chữa watermark lag bằng cách giảm TTL tùy tiện nếu điều đó làm mất late event hợp lệ. Cần sửa nguyên nhân tiến độ event time hoặc điều chỉnh allowed lateness theo yêu cầu dữ liệu.

## 14. Kiểm thử timer và cleanup

Test dựa trên Thread.sleep thường chậm và dễ flaky. Nên dùng clock có thể điều khiển, virtual time hoặc test scheduler do framework cung cấp.

Ma trận kiểm thử:

| Kịch bản | Kết quả cần xác minh |
| --- | --- |
| Window nhận event đầu tiên | State được tạo và timer được đăng ký |
| Event tiếp theo trong window | Accumulator cập nhật đúng |
| Watermark đạt window end | On-time trigger chạy đúng một lần theo policy |
| Late event trong allowed lateness | State được cập nhật và correction được phát |
| Watermark đạt cleanup deadline | State và timer liên quan bị xóa |
| Event sau cleanup | Đi vào late side output hoặc policy đã chọn |
| Event gia hạn session | Timer cũ bị hủy/vô hiệu hóa |
| Callback cũ chạy sau khi gia hạn | Generation mismatch khiến callback bị bỏ qua |
| Cleanup được gọi nhiều lần | Không phát kết quả cuối trùng |
| Restore sau checkpoint | State và timer tiếp tục đúng semantics |
| Watermark bị kẹt | Metric cảnh báo, state không bị xóa sớm |
| Timer backlog | Callback lag và số active timer được quan sát |

### 14.1. Kiểm thử ranh giới thời gian

Nếu window là `[10:00, 10:01)`, cần kiểm tra:
- Event đúng 10:00:00 thuộc window.
- Event ngay trước 10:01:00 thuộc window hiện tại.
- Event đúng 10:01:00 thuộc window kế tiếp.
- Event sau window end nhưng trước cleanup có được chấp nhận theo allowed lateness không.
- Event đúng cleanup boundary được framework xử lý theo quy tắc `>` hay `>=`.

Kiểm thử ranh giới giúp tránh lỗi lệch một millisecond hoặc một tick, đặc biệt khi runtime dùng timestamp precision khác nhau.

## 15. Lỗi thiết kế thường gặp

| Dấu hiệu | Nguyên nhân | Cách xử lý |
| --- | --- | --- |
| Window state không bao giờ được xóa | Event-time watermark bị kẹt | Theo dõi watermark lag, idle partition và timestamp nguồn |
| Late event bị mất | Cleanup xảy ra trước allowed lateness | Tính đúng cleanup deadline và retention |
| Callback cũ xóa state mới | Timer cancel có race | Generation/version guard |
| Kết quả window bị phát trùng | Cleanup hoặc trigger không idempotent | State transition nguyên tử, result version và idempotency |
| Memory tăng theo số window | Không cleanup state hoặc timer | TTL, cleanup timer và metric active state |
| Timer chạy muộn | Scheduler quá tải hoặc callback blocking | Tách callback, giới hạn công việc và theo dõi firing lag |
| Session đóng quá sớm | Không gia hạn hoặc vô hiệu timer cũ | Reschedule với generation mới |
| Restore làm mất cleanup | State và timer checkpoint không nhất quán | Snapshot/restore cùng metadata timer |
| State bị xóa nhưng timer còn sống | Cleanup chỉ xóa map entry | Hủy timer và giải phóng reference liên quan |
| TTL làm mất event hợp lệ | Dùng processing-time TTL thay allowed lateness | Tách retention kỹ thuật và semantics event time |

## 16. Bài tập thực hành

Một pipeline tổng hợp số lượt truy cập theo cửa sổ 5 phút, nhóm theo pageId.

- Window dùng event time `[09:00, 09:05)`.
- Allowed lateness là 3 phút.
- Có early trigger mỗi 1 phút theo processing time.
- Cleanup dựa trên event-time watermark.
- Sink lưu kết quả theo `(pageId, windowStart, windowEnd)`.

Yêu cầu:

1. Xác định thời điểm on-time firing và cleanup deadline nếu window end là 09:05.
2. Event có event time 09:04:30 đến lúc watermark 09:06 được xử lý thế nào?
3. Event có event time 09:03:00 đến sau khi watermark đã qua cleanup deadline 09:08 cần đi đâu?
4. Phân biệt early trigger mỗi phút với cleanup timer.
5. Nếu event mới làm session timeout thay đổi, giải thích vì sao cần hủy hoặc vô hiệu hóa timer cũ.
6. Thiết kế generation guard để callback cũ không xóa state mới.
7. Nếu watermark bị kẹt tại 09:04 trong khi processing time là 09:20, điều gì xảy ra với event-time cleanup?
8. Nếu process restart sau checkpoint lúc watermark 09:07, cần phục hồi state và timer ra sao?
9. Đề xuất ba metric để phát hiện timer backlog và state leak.
10. Viết pseudocode hoặc Java để xóa state chỉ khi callback đang chạy có generation hiện hành.

### Gợi ý đối chiếu

- On-time firing khi watermark đạt mốc window end 09:05 theo semantics của runtime; cleanup deadline là 09:08.
- Event 09:04:30 tới lúc watermark 09:06 là late nhưng vẫn trong allowed lateness, nên có thể cập nhật state và phát correction.
- Event đến sau cleanup cần late side output, DLQ hoặc correction/recompute flow.
- Early trigger phát kết quả tạm; cleanup timer xóa state sau khi hết thời gian chấp nhận late event.
- Generation tăng khi gia hạn timer; callback chỉ cleanup nếu generation của nó bằng generation trong state.
- Watermark đứng ở 09:04 thì event-time cleanup chưa chạy dù processing time đã là 09:20.
- Restore state, watermark và timer metadata nhất quán; timer đã đến hạn cần được kích hoạt theo semantics framework.
- Metric hữu ích: active window state count, registered timer count, timer firing lag, watermark lag và stale callback count.

## 17. Ghi nhớ

- Timer điều khiển trigger, timeout và cleanup; các mục đích này cần được phân biệt.
- Event-time timer phụ thuộc watermark; processing-time timer phụ thuộc đồng hồ runtime.
- Window end, on-time firing, allowed lateness và cleanup deadline là các mốc khác nhau.
- Công thức thường dùng là `cleanupTime = windowEnd + allowedLateness`, nhưng phải tuân theo quy ước timestamp của framework.
- Late event trước cleanup có thể cập nhật state; sau cleanup cần side output, correction hoặc policy khác.
- TTL là chính sách lưu trữ, không thay thế semantics của window cleanup.
- Hủy timer không bảo đảm callback chưa bắt đầu sẽ không chạy; generation guard và cleanup idempotent giúp bảo vệ state.
- Checkpoint/restore cần giữ nhất quán state, watermark và timer.
- Theo dõi active state, timer count, watermark lag và callback lag để phát hiện state leak.

Khi thiết kế window lifecycle, hãy xác định **mốc nào phát kết quả, mốc nào ngừng nhận late event, mốc nào xóa state và timer nào sở hữu từng hành động**. Ranh giới rõ ràng giúp pipeline kiểm soát bộ nhớ, xử lý dữ liệu đến muộn và phục hồi an toàn.
