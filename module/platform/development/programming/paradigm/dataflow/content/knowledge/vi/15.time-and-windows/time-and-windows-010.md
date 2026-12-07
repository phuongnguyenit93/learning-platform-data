# Tích lũy, thay thế và thu hồi kết quả đã phát trong Dataflow

Trong xử lý dataflow theo thời gian, một cửa sổ có thể được phát kết quả trước khi hệ thống chắc chắn đã nhận đủ mọi bản ghi thuộc cửa sổ đó. Ví dụ, dashboard cần hiển thị doanh thu trong phút hiện tại ngay khi có đơn hàng; sau đó một đơn hàng có timestamp cũ mới đến. Kết quả đã phát cần được cập nhật. Với các phép tính như join, distinct hoặc top-N, bản ghi muộn còn có thể làm cho một kết quả cũ không còn đúng và phải được thu hồi.

Bài thuộc chương **Thời gian và cửa sổ** của module **DATAFLOW_PROGRAMMING**. Nội dung giải thích cách tích lũy qua nhiều lần phát (*accumulating results*), thay thế kết quả cũ bằng phiên bản mới (*upsert/update*), và thu hồi kết quả không còn hợp lệ (*retraction/delete*). Ta cũng phân tích event time, watermark, early/on-time/late firing, allowed lateness, changelog, tính nhất quán của sink, checkpoint và phục hồi. Các ví dụ dùng Java 17 để minh họa một bộ quản lý cửa sổ đơn giản.

## 1. Vì sao kết quả đã phát có thể thay đổi?

Trong xử lý batch, thường đợi toàn bộ input rồi mới tính kết quả. Với stream vô hạn, không có thời điểm tự nhiên mà hệ thống biết chắc sẽ không còn event mới. Để giảm latency, hệ thống có thể phát kết quả tạm thời khi cửa sổ vẫn đang mở.

Ví dụ cửa sổ doanh thu từ 10:00 đến 10:01:

| Thời điểm hệ thống nhận | Event time của đơn hàng | Giá trị | Tổng tích lũy |
| --- | --- | ---: | ---: |
| 10:00:12 | 10:00:10 | +50 | 50 |
| 10:00:43 | 10:00:40 | +30 | 80 |
| 10:01:08 | 10:00:55 | +20 | 100 |

Nếu dashboard đã hiển thị 80 tại thời điểm 10:00:43, event thứ ba đến sau khi đồng hồ đã qua 10:01 nhưng vẫn thuộc cửa sổ 10:00–10:01 theo event time. Kết quả cần đổi từ 80 thành 100.

~~~mermaid
flowchart TD
    A["Cửa sổ 10:00–10:01"] --> B["Phát sớm: tổng 50"]
    B --> C["Tích lũy: tổng 80"]
    C --> D["Watermark qua cuối cửa sổ"]
    D --> E["Phát on-time: tổng 80"]
    E --> F["Event muộn +20 đến"]
    F --> G["Thay kết quả: tổng 100"]
    G --> H["Hết allowed lateness"]
    H --> I["Chốt kết quả và dọn state"]
~~~

Đây là hành vi bình thường trong streaming. Hệ thống cần biểu diễn rõ kết quả nào là tạm thời, kết quả nào thay thế kết quả trước, và khi nào không nhận thêm cập nhật cho cửa sổ đó.

## 2. Phân biệt tích lũy, thay thế và thu hồi

Ba khái niệm này mô tả các kiểu thay đổi đầu ra khác nhau.

- **Tích lũy (accumulation):** mỗi lần phát chứa trạng thái tổng hợp của tất cả dữ liệu đã được tính đến thời điểm đó trong cửa sổ.
- **Thay thế (replacement/upsert):** một kết quả mới cập nhật cùng một logical key, làm phiên bản cũ không còn là trạng thái hiện tại.
- **Thu hồi (retraction):** phát tín hiệu hủy một kết quả đã phát trước đó vì kết quả đó không còn đúng hoặc không còn tồn tại.

Ví dụ tổng doanh thu cửa sổ:
- Revision 1: tổng 50.
- Revision 2: tổng 80.
- Revision 3: tổng 100.

Nếu sink hỗ trợ upsert theo khóa cửa sổ, mỗi revision chỉ cần ghi đè giá trị hiện tại. Nếu sink chỉ hỗ trợ append, downstream có thể cần nhận tín hiệu thu hồi tổng cũ và kết quả mới.

### 2.1. Một logical result cần có khóa ổn định

Một kết quả cửa sổ thường được định danh bởi:

~~~text
resultKey = (groupKey, windowStart, windowEnd)
~~~

Ví dụ:
- groupKey: service-api.
- windowStart: 10:00:00.
- windowEnd: 10:01:00.

Mọi lần phát lại của cùng nhóm và cửa sổ đều dùng cùng logical key. Mỗi lần cập nhật tăng revision/version. Sink có thể dùng key để upsert và dùng revision để loại bỏ bản cập nhật cũ đến muộn.

Nếu mỗi lần phát tạo một ID hoàn toàn mới, sink không biết kết quả mới thay thế kết quả nào và có thể hiển thị đồng thời nhiều tổng khác nhau cho cùng một cửa sổ.

## 3. Event time, processing time và watermark

Cập nhật kết quả đã phát thường xuất hiện khi dùng event time.

- **Event time:** thời điểm sự kiện xảy ra, nằm trong payload hoặc metadata.
- **Processing time:** thời điểm hệ thống xử lý sự kiện.
- **Ingestion time:** thời điểm hệ thống tiếp nhận sự kiện.

Ba mốc này có thể khác nhau đáng kể. Một event được tạo lúc 10:00:55 có thể tới hệ thống lúc 10:01:08 và được xử lý lúc 10:01:09.

### 3.1. Watermark là tín hiệu tiến độ

Watermark biểu diễn ước lượng tiến độ event time của nguồn hoặc pipeline. Khi watermark vượt qua cuối cửa sổ, hệ thống có thể phát kết quả on-time. Tuy nhiên, watermark không phải bằng chứng tuyệt đối rằng mọi event cũ hơn đã đến.

Event muộn vẫn có thể xuất hiện vì:
- Network delay.
- Retry từ producer.
- Broker replay.
- Một partition xử lý chậm.
- Clock hoặc timestamp sai lệch.
- Nguồn dữ liệu phát event không theo thứ tự.

### 3.2. Allowed lateness

Allowed lateness xác định khoảng thời gian sau khi watermark qua cuối cửa sổ mà hệ thống vẫn giữ state để chấp nhận event muộn.

Ví dụ:
- Window end: 10:01:00.
- Allowed lateness: 1 phút.
- Watermark đạt 10:01:00: cửa sổ có thể phát on-time.
- Watermark đạt 10:01:30: event muộn vẫn có thể cập nhật kết quả.
- Watermark đạt 10:02:00: cửa sổ có thể được chốt và state được dọn theo policy.

Các hệ thống có thể dùng quy ước ranh giới khác nhau cho thời điểm cleanup; cần thống nhất so sánh lớn hơn hay lớn hơn/bằng trong implementation. Điều cốt lõi là state phải còn tồn tại trong toàn bộ khoảng thời gian chấp nhận late event.

## 4. Vòng đời phát kết quả của một window

Một window có thể phát nhiều lần trước khi kết thúc:

~~~mermaid
stateDiagram-v2
    [*] --> Open
    Open --> EarlyEmitted: Trigger sớm
    EarlyEmitted --> OnTimeEmitted: Watermark qua window end
    Open --> OnTimeEmitted: Không có early firing
    OnTimeEmitted --> LateUpdated: Event muộn trong allowed lateness
    LateUpdated --> LateUpdated: Có thêm event muộn
    OnTimeEmitted --> Finalized: Hết allowed lateness
    LateUpdated --> Finalized: Hết allowed lateness
    Finalized --> Cleaned: Checkpoint/cleanup hoàn tất
    Cleaned --> [*]
~~~

Các giai đoạn thường gặp:

1. **Open:** window nhận event và cập nhật accumulator.
2. **Early firing:** phát kết quả tạm thời theo processing-time trigger, count trigger hoặc điều kiện khác.
3. **On-time firing:** phát khi watermark vượt cuối cửa sổ.
4. **Late firing:** phát lại sau khi có event muộn trong allowed lateness.
5. **Finalization:** không còn nhận cập nhật theo policy; kết quả cuối được xác nhận.
6. **Cleanup:** giải phóng state và metadata khi có thể phục hồi an toàn.

Không phải framework nào cũng có đúng các trạng thái hoặc tên gọi này. Đây là mô hình tư duy để thiết kế semantics và theo dõi vòng đời.

## 5. Accumulating panes và discarding panes

Khi trigger phát nhiều lần, cần xác định mỗi pane chứa dữ liệu nào.

### 5.1. Accumulating panes

Mỗi lần phát chứa toàn bộ aggregate của window tính đến lần firing đó.

Ví dụ:
- Pane 1: tổng 50.
- Pane 2: tổng 80.
- Pane 3: tổng 100.

Pane 2 đã bao gồm 50 từ pane 1. Vì vậy, nếu downstream cộng cả ba pane như ba delta độc lập, tổng sẽ sai thành 230.

Accumulating panes phù hợp với sink có upsert theo logical key: pane mới thay thế snapshot cũ.

### 5.2. Discarding panes

Mỗi lần phát chỉ chứa phần dữ liệu mới kể từ lần firing trước.

Ví dụ:
- Pane 1: delta 50.
- Pane 2: delta 30.
- Pane 3: delta 20.

Downstream cộng các delta để có tổng 100. Nếu đưa pane 3 = 20 vào sink dạng upsert như thể đó là snapshot cuối, giá trị hiện tại sẽ bị ghi thành 20 và sai.

### 5.3. So sánh

| Đặc điểm | Accumulating | Discarding |
| --- | --- | --- |
| Pane mới chứa | Toàn bộ aggregate tới thời điểm phát | Chỉ dữ liệu mới từ lần phát trước |
| Sink phù hợp | Upsert/snapshot | Append/delta accumulator |
| Dữ liệu lặp giữa các pane | Có | Không, theo semantics pane |
| Late event | Aggregate snapshot được tính lại | Phát delta mới hoặc correction theo contract |
| Rủi ro phổ biến | Cộng lại các snapshot như delta | Ghi delta đè snapshot hiện tại |

Tên gọi và hành vi cụ thể phụ thuộc framework; cần kiểm tra trigger và accumulation mode của runtime đang dùng.

## 6. Upsert, update-before/update-after, retract và delete

Một changelog biểu diễn thay đổi của kết quả theo thời gian. Một số kiểu record thường gặp:

| Operation | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| INSERT | Tạo kết quả mới | Window/group chưa có row |
| UPDATE_BEFORE | Thu hồi phiên bản cũ trước khi thay | Tổng cũ là 80 |
| UPDATE_AFTER | Phát phiên bản mới | Tổng mới là 100 |
| UPSERT | Ghi trạng thái mới theo key | Đặt tổng hiện tại thành 100 |
| DELETE | Xóa kết quả đã tồn tại | Group không còn thỏa điều kiện |
| FINALIZE | Báo kết quả không còn chờ late update theo policy | Window đã qua cleanup threshold |

Một số hệ thống dùng cặp -U/+U cho update-before/update-after; một số hệ thống dùng upsert hoặc tombstone. Không có một tên operation phổ quát cho mọi framework.

### 6.1. Thay thế bằng upsert

Nếu sink hỗ trợ upsert:
- Gửi key của logical result.
- Gửi revision mới.
- Ghi giá trị aggregate mới.
- Sink thay giá trị hiện tại của key.

~~~text
UPSERT key=(api, 10:00, 10:01) revision=1 total=50
UPSERT key=(api, 10:00, 10:01) revision=2 total=80
UPSERT key=(api, 10:00, 10:01) revision=3 total=100
~~~

Trạng thái cuối ở sink là 100, không phải tổng của ba snapshot.

### 6.2. Thu hồi rồi phát lại

Nếu downstream cần changelog rõ ràng, update có thể được biểu diễn:

~~~text
INSERT        key=window-A revision=1 total=50
UPDATE_BEFORE key=window-A revision=1 total=50
UPDATE_AFTER  key=window-A revision=2 total=80
UPDATE_BEFORE key=window-A revision=2 total=80
UPDATE_AFTER  key=window-A revision=3 total=100
~~~

Một số hệ thống chỉ phát UPDATE_AFTER kèm key và revision; downstream phải hiểu đó là thay thế. Nếu dùng cặp retract/add, hai record của một update cần được xử lý nhất quán để không tạo khoảng thời gian mà aggregate bị mất hoặc bị đếm đôi.

### 6.3. Delete khi kết quả không còn tồn tại

Không phải mọi thay đổi đều chỉ làm số tổng tăng hoặc giảm. Ví dụ một truy vấn chỉ phát nhóm có count lớn hơn 10:
- Nhóm A có count 11 nên đã được phát.
- Late correction làm count đúng còn 9.
- Nhóm A không còn thỏa điều kiện.
- Pipeline phải phát DELETE/RETRACT cho kết quả A.

Tương tự, top-N có thể phải thu hồi một phần tử cũ khi phần tử khác vượt thứ hạng.

## 7. Khi nào cần retraction thay vì chỉ upsert?

Với aggregate một dòng trên mỗi window/key, upsert thường đủ nếu sink hỗ trợ ghi đè theo key. Retraction cần thiết hoặc hữu ích khi:
- Một row đã phát không còn tồn tại.
- Một join trước đó tạo cặp kết quả nhưng event mới làm cặp đó mất hiệu lực.
- Một bản ghi rời khỏi top-N.
- Một distinct result bị thu hồi vì dữ liệu nền thay đổi.
- Downstream tính aggregate từ các thay đổi và cần biết giá trị cũ bị trừ đi.
- Sink chỉ append và cần biểu diễn thay đổi bằng changelog.

Ví dụ downstream tính tổng từ các kết quả cửa sổ. Nếu window A đổi từ 80 thành 100, không thể chỉ append 100 rồi để downstream cộng thành 180. Phải gửi delta +20, hoặc retract 80 rồi add 100, hoặc upsert cùng key để thay snapshot.

**Retraction là thao tác dữ liệu có semantics**, không chỉ là log ghi rằng kết quả cũ sai. Mọi consumer downstream phải hiểu và áp dụng đúng operation.

## 8. Event muộn làm thay đổi kết quả như thế nào?

Giả sử window 10:00–10:01 có các event:
- 10:00:10, amount 50.
- 10:00:40, amount 30.
- 10:00:55, amount 20 nhưng đến sau watermark.

Một chuỗi phát kết quả có thể là:

| Revision | Trigger | Operation | Aggregate | Trạng thái |
| ---: | --- | --- | ---: | --- |
| 1 | Early | UPSERT | 50 | Tạm thời |
| 2 | Early | UPSERT | 80 | Tạm thời |
| 3 | On-time watermark | UPSERT | 80 | On-time |
| 4 | Late event | UPSERT | 100 | Đã điều chỉnh |
| 5 | Cleanup watermark | FINALIZE | 100 | Đã chốt |

Revision 3 có thể trùng giá trị với revision 2 nhưng mang ý nghĩa lifecycle khác: watermark đã qua window end. Một implementation có thể không phát lại snapshot nếu không cần, nhưng vẫn cần lưu trạng thái on-time internally.

### 8.1. Event đến sau allowed lateness

Khi state đã được cleanup, pipeline không còn accumulator để cập nhật bình thường. Tùy contract, event quá muộn có thể:
- Bị drop và tăng metric.
- Được đưa vào side output/dead-letter.
- Được lưu vào luồng correction/backfill riêng.
- Kích hoạt tính lại window từ nguồn lịch sử.
- Tạo một revision/epoch mới nếu sink hỗ trợ correction sau finalization.

Không nên âm thầm nhận event quá muộn rồi cập nhật state mới thiếu các event trước đó; kết quả có thể không còn đầy đủ.

## 9. Trigger và chính sách phát kết quả

Trigger quyết định khi nào phát pane. Một số dạng phổ biến:

- **Count trigger:** phát sau N event.
- **Processing-time trigger:** phát theo khoảng thời gian thực.
- **Event-time trigger:** phát khi watermark qua mốc.
- **Early trigger:** phát trước khi window được xem là on-time để giảm latency.
- **Late trigger:** phát lại khi event muộn cập nhật state.
- **Composite trigger:** kết hợp nhiều điều kiện.

Trigger càng thường xuyên thì kết quả càng mới, nhưng:
- Tăng số lần ghi sink.
- Tăng lượng changelog.
- Tăng chi phí network và state update.
- Tăng khả năng downstream nhận nhiều revision gần nhau.

Cần cân bằng latency với chi phí và khả năng xử lý của sink.

### 9.1. Early firing không đồng nghĩa kết quả chính xác cuối cùng

Early result là snapshot tốt nhất tại thời điểm phát, dựa trên dữ liệu đã nhận. Nó có thể thay đổi khi event mới đến. UI hoặc API nên thể hiện trạng thái provisional/estimated nếu người dùng có thể hiểu nhầm đó là số cuối cùng.

### 9.2. Finalization là tín hiệu riêng

Một kết quả có thể được cập nhật sau on-time firing. Vì vậy, “on-time” không đồng nghĩa “final”. Nên phân biệt:
- On-time: watermark đã vượt window end.
- Late-updatable: state vẫn được giữ để nhận event muộn.
- Finalized: policy không còn chấp nhận update bình thường.
- Cleaned: state đã được giải phóng sau khi checkpoint/output an toàn.

## 10. Ví dụ Java 17: quản lý window và phát upsert revision

Ví dụ sau mô phỏng tumbling window theo event time. Mỗi event cập nhật aggregate và tạo UPSERT mới với revision tăng dần. Watermark qua window end tạo trạng thái on-time; watermark qua end cộng allowed lateness phát FINALIZE và dọn state.

Đây là mô hình minh họa trong một JVM, không phải implementation production của một stream processor. Nó bỏ qua persistence, partition concurrency, trigger phức tạp và transaction với sink.

~~~java
import java.time.Duration;
import java.time.Instant;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.HashSet;
import java.util.Iterator;
import java.util.List;
import java.util.Map;
import java.util.Set;

public class RevisableWindowAggregate {
    record Event(
        String eventId,
        String groupKey,
        Instant eventTime,
        long amount
    ) {}

    record WindowKey(
        String groupKey,
        Instant start,
        Instant end
    ) {}

    enum Operation {
        UPSERT,
        FINALIZE
    }

    enum Phase {
        EARLY,
        ON_TIME,
        LATE,
        FINAL
    }

    record Change(
        Operation operation,
        WindowKey key,
        long revision,
        long sum,
        long count,
        Phase phase
    ) {}

    static final class WindowState {
        long sum;
        long count;
        long revision;
        boolean onTimeFired;
        final Set<String> seenEventIds = new HashSet<>();
    }

    private final long windowMillis;
    private final Duration allowedLateness;
    private final Map<WindowKey, WindowState> states = new HashMap<>();
    private Instant watermark = Instant.MIN;

    public RevisableWindowAggregate(
            Duration windowSize, Duration allowedLateness) {
        this.windowMillis = windowSize.toMillis();
        this.allowedLateness = allowedLateness;
        if (windowMillis <= 0 || allowedLateness.isNegative()) {
            throw new IllegalArgumentException("Invalid window configuration");
        }
    }

    private WindowKey assign(Event event) {
        long eventMillis = event.eventTime().toEpochMilli();
        long startMillis =
            Math.floorDiv(eventMillis, windowMillis) * windowMillis;
        Instant start = Instant.ofEpochMilli(startMillis);
        return new WindowKey(
            event.groupKey(),
            start,
            start.plusMillis(windowMillis)
        );
    }

    public synchronized List<Change> onEvent(Event event) {
        WindowKey key = assign(event);
        Instant cleanupAt = key.end().plus(allowedLateness);

        // Window đã qua cleanup threshold: không còn state để cập nhật.
        if (!watermark.isBefore(cleanupAt)) {
            return List.of();
        }

        WindowState state = states.computeIfAbsent(
            key, ignored -> new WindowState()
        );

        // Event ID ổn định giúp tránh cộng lại cùng một event.
        if (!state.seenEventIds.add(event.eventId())) {
            return List.of();
        }

        state.sum = Math.addExact(state.sum, event.amount());
        state.count = Math.addExact(state.count, 1L);
        state.revision++;

        Phase phase = watermark.isBefore(key.end())
            ? Phase.EARLY
            : Phase.LATE;

        return List.of(new Change(
            Operation.UPSERT,
            key,
            state.revision,
            state.sum,
            state.count,
            phase
        ));
    }

    public synchronized List<Change> onWatermark(Instant nextWatermark) {
        if (nextWatermark.isBefore(watermark)) {
            throw new IllegalArgumentException("Watermark must be monotonic");
        }
        watermark = nextWatermark;

        List<Change> changes = new ArrayList<>();
        Iterator<Map.Entry<WindowKey, WindowState>> iterator =
            states.entrySet().iterator();

        while (iterator.hasNext()) {
            Map.Entry<WindowKey, WindowState> entry = iterator.next();
            WindowKey key = entry.getKey();
            WindowState state = entry.getValue();

            if (!state.onTimeFired && !watermark.isBefore(key.end())) {
                state.onTimeFired = true;
                state.revision++;
                changes.add(new Change(
                    Operation.UPSERT,
                    key,
                    state.revision,
                    state.sum,
                    state.count,
                    Phase.ON_TIME
                ));
            }

            Instant cleanupAt = key.end().plus(allowedLateness);
            if (!watermark.isBefore(cleanupAt)) {
                state.revision++;
                changes.add(new Change(
                    Operation.FINALIZE,
                    key,
                    state.revision,
                    state.sum,
                    state.count,
                    Phase.FINAL
                ));
                iterator.remove();
            }
        }

        return List.copyOf(changes);
    }

    public static void main(String[] args) {
        RevisableWindowAggregate aggregate =
            new RevisableWindowAggregate(
                Duration.ofMinutes(1),
                Duration.ofMinutes(1)
            );

        Instant base = Instant.parse("2026-12-06T10:00:00Z");

        System.out.println(aggregate.onEvent(new Event(
            "order-1", "api", base.plusSeconds(10), 50
        )));
        System.out.println(aggregate.onEvent(new Event(
            "order-2", "api", base.plusSeconds(40), 30
        )));

        System.out.println(aggregate.onWatermark(base.plusSeconds(60)));

        // Event time vẫn nằm trong window cũ, nhưng event tới muộn.
        System.out.println(aggregate.onEvent(new Event(
            "order-3", "api", base.plusSeconds(55), 20
        )));

        System.out.println(aggregate.onWatermark(base.plusSeconds(120)));
    }
}
~~~

Output khái quát:

~~~text
UPSERT revision=1 sum=50 phase=EARLY
UPSERT revision=2 sum=80 phase=EARLY
UPSERT revision=3 sum=80 phase=ON_TIME
UPSERT revision=4 sum=100 phase=LATE
FINALIZE revision=5 sum=100
~~~

### 10.1. Điều ví dụ này minh họa

- Cùng một logical window key có nhiều revision.
- Event muộn được chấp nhận trong allowed lateness và tạo snapshot mới.
- Event ID trùng không được cộng lần thứ hai.
- Watermark phải tăng đơn điệu.
- Finalize chỉ xảy ra sau window end cộng allowed lateness.
- State được dọn sau khi tạo tín hiệu finalize trong ví dụ.

Trong hệ thống production, việc phát Change và xóa state phải được phối hợp với checkpoint hoặc transaction. Không được xóa state trong RAM rồi crash trước khi output FINALIZE được lưu bền vững.

### 10.2. Giới hạn của mô hình minh họa

- seenEventIds tăng theo số event trong window; production cần dedupe state có giới hạn hoặc offset/checkpoint.
- Ví dụ dùng tumbling window cố định; sliding/session window cần logic gán và merge state riêng.
- HashMap trong một JVM không xử lý ownership hoặc replication giữa worker.
- FINALIZE là control change; sink phải hiểu operation này.
- Nếu event quá muộn, method trả danh sách rỗng; production nên trả decision rõ như ACCEPTED, DUPLICATE, TOO_LATE hoặc gửi side output.

## 11. Mô hình retract cho downstream

Khi downstream không hỗ trợ upsert snapshot, có thể biểu diễn thay đổi bằng cặp retract/add.

Giả sử aggregate cũ là 80, aggregate mới là 100:

~~~text
UPDATE_BEFORE key=api/window-10:00 sum=80
UPDATE_AFTER  key=api/window-10:00 sum=100
~~~

Hoặc dùng delta:

~~~text
RETRACT key=api/window-10:00 amount=-80
INSERT  key=api/window-10:00 amount=100
~~~

Hai biểu diễn có semantics khác nhau:
- UPDATE_BEFORE/UPDATE_AFTER mô tả ảnh chụp cũ và mới.
- Delta mô tả lượng thay đổi để downstream cộng vào accumulator.

Không nên trộn lẫn chúng. Nếu gửi -80 rồi +100, downstream phải hiểu đó là delta; nếu gửi UPDATE_BEFORE 80 và UPDATE_AFTER 100, downstream phải thay row theo key.

### 11.1. Thu hồi một kết quả đã phát

Ví dụ query phát danh sách nhóm có tổng lớn hơn 1.000:
- Trước late event, nhóm A có tổng 1.100 nên được phát.
- Event correction làm tổng đúng thành 900.
- A không còn thỏa điều kiện.
- Pipeline phát DELETE/RETRACT cho row A.

~~~mermaid
flowchart TD
    A["Aggregate A = 1,100"] --> B["Điều kiện > 1,000"]
    B --> C["INSERT A"]
    D["Late correction -200"] --> E["Aggregate A = 900"]
    E --> F["Không còn thỏa điều kiện"]
    F --> G["DELETE / RETRACT A"]
~~~

Consumer phải xóa row đã lưu. Nếu chỉ phát kết quả mới mà không phát delete, dữ liệu cũ sẽ tồn tại mãi ở sink.

## 12. Tác động tới các phép toán phức tạp

### 12.1. Group by và aggregate

Một event muộn có thể thay đổi sum, count, min, max hoặc average. Upsert theo (groupKey, window) thường phù hợp nếu mỗi group/window có một row hiện tại.

### 12.2. Join

Một event đến muộn có thể tạo ra cặp join mà trước đó chưa tồn tại. Ngược lại, correction hoặc tombstone có thể làm cặp join cũ mất hiệu lực. Khi đó pipeline cần phát insert và retract tương ứng.

### 12.3. Distinct

Nếu một giá trị chỉ còn một nguồn tạo ra, khi nguồn đó bị retract thì kết quả distinct có thể phải biến mất. State cần theo dõi số nguồn hoặc reference count, không thể chỉ lưu boolean đã thấy.

### 12.4. Top-N và ranking

Khi điểm số thay đổi, phần tử có thể vào hoặc rời top-N. Pipeline cần retract row rời khỏi tập kết quả và insert/update row mới. Nếu chỉ append các bảng xếp hạng mới, consumer sẽ giữ nhiều phiên bản mâu thuẫn.

### 12.5. Session window merge

Hai session có thể ban đầu được xem là hai cửa sổ riêng. Khi một event muộn nối khoảng cách giữa chúng, runtime có thể merge thành một session lớn hơn. Khi đó cần thu hồi hai kết quả session cũ và phát kết quả của session mới.

## 13. Sink và downstream phải hiểu changelog

Một pipeline chỉ đúng khi mọi stage downstream hiểu semantics của operation.

| Sink/consumer | Cách xử lý phù hợp |
| --- | --- |
| Database hỗ trợ upsert | Dùng primary key ổn định và version để ghi đè |
| Materialized view | Áp dụng insert/update/delete vào state hiện tại |
| Append-only log | Lưu changelog; reader dựng trạng thái mới nhất |
| Counter/aggregate downstream | Nhận delta hoặc retract/add đúng semantics |
| Dashboard snapshot | Thay giá trị theo key và revision |
| External side effect | Dùng compensation hoặc workflow nghiệp vụ riêng |

Nếu downstream chỉ nhận append, nó không tự biết record mới là snapshot thay thế hay delta cộng thêm. Schema output cần có operation, key, revision và payload đủ để diễn giải.

### 13.1. Version chống ghi đè ngược

Trong hệ phân tán, revision 5 có thể đến sink trước revision 4 do retry hoặc network. Sink nên chỉ chấp nhận revision mới hơn revision hiện tại:

~~~text
apply(change):
    current = read(change.key)

    if change.revision <= current.revision:
        ignore stale or duplicate change
    else:
        apply operation
        store change.revision
~~~

Kiểm tra revision và cập nhật row cần nguyên tử. Nếu chỉ đọc version rồi ghi riêng rẽ, hai worker có thể cùng chấp nhận và ghi đè lẫn nhau.

## 14. Checkpoint, replay và exactly-once

Một late update có thể được phát lại sau crash. Nếu sink nhận cùng UPSERT hai lần, upsert theo key/version có thể idempotent. Nhưng nếu sink cộng delta hai lần, kết quả sẽ sai.

Để phục hồi nhất quán, checkpoint thường bao gồm:
- Window key và accumulator state.
- Watermark hiện tại.
- Trigger state: early/on-time/late đã fire hay chưa.
- Revision/version hiện tại.
- Event ID hoặc input offset đã xử lý.
- Pending changelog chưa commit.
- Window cleanup time.

Cần phối hợp:
1. Cập nhật accumulator.
2. Tạo changelog record.
3. Ghi output bền vững hoặc chuẩn bị commit.
4. Commit state/checkpoint và input offset theo transaction/barrier phù hợp.

Nếu checkpoint state trước khi output được lưu, crash có thể khiến event bị xem là đã xử lý nhưng sink chưa nhận correction. Nếu output đã lưu nhưng checkpoint chưa commit, event có thể replay và phát duplicate. Dedupe/version và transaction/outbox giúp xử lý các ranh giới này.

Exactly-once là bảo đảm xuyên suốt giữa input, state và sink. Chỉ bật một cờ ở source hoặc consumer không đủ nếu external side effect không hỗ trợ idempotency hoặc transaction.

## 15. Retention và cleanup state

State phải được giữ đủ lâu để:
- Nhận event muộn trong allowed lateness.
- Tạo các late firing cần thiết.
- Phục hồi sau crash theo checkpoint.
- Hoàn tất output commit hoặc pending changelog.
- Xử lý dedupe trong khoảng replay có thể xảy ra.

Chỉ cleanup khi:
- Watermark đã qua cleanup threshold.
- Không còn late update được chấp nhận theo policy.
- Finalization/output đã được commit.
- Checkpoint đủ mới để phục hồi.
- Không còn downstream hoặc consumer cần changelog chưa xử lý.

Nếu xóa state ngay khi watermark qua window end, event đến trong allowed lateness không thể cập nhật aggregate. Ngược lại, giữ state vô hạn làm memory và state store tăng không giới hạn.

## 16. Quan sát và vận hành

Các metric hữu ích:

| Metric | Ý nghĩa |
| --- | --- |
| window_open_count | Số window đang mở |
| window_state_bytes | Dung lượng state window |
| watermark_lag_seconds | Khoảng cách giữa processing time và watermark |
| late_events_total | Số event đến sau watermark/window end |
| too_late_events_total | Số event vượt allowed lateness |
| early_firings_total | Số lần phát sớm |
| on_time_firings_total | Số lần phát on-time |
| late_firings_total | Số lần phát do event muộn |
| changelog_upserts_total | Số upsert |
| changelog_retractions_total | Số retract/delete |
| changelog_pending_count | Số thay đổi chưa commit |
| stale_revision_total | Số revision cũ bị loại |
| window_finalize_delay_seconds | Độ trễ từ cleanup threshold tới finalize |

Theo dõi thêm:
- Tỷ lệ event đến muộn theo source/partition.
- Kích thước allowed lateness và tuổi state.
- Tốc độ update của sink.
- Chênh lệch giữa revision được tạo và revision đã commit.
- Số correction sau on-time firing.
- Số session window bị merge.
- Số event bị side-output hoặc drop.

Không nên dùng từng window key hoặc event ID làm label metric có cardinality cao. Dùng log và trace để truy vết từng kết quả.

## 17. Kiểm thử tích lũy, thay thế và thu hồi

| Kịch bản | Kết quả cần xác nhận |
| --- | --- |
| Event đến đúng thứ tự trước window end | Early/on-time aggregate đúng |
| Event đến sau watermark nhưng trong allowed lateness | Aggregate được cập nhật bằng revision mới |
| Event trùng | Không cộng hai lần |
| Event vượt allowed lateness | Drop/side-output/correction theo policy |
| Accumulating pane | Snapshot mới thay snapshot cũ, không cộng lặp |
| Discarding pane | Downstream cộng delta đúng một lần |
| Group không còn thỏa điều kiện | DELETE/RETRACT được phát |
| Session windows merge | Kết quả cũ được thu hồi, kết quả merged được phát |
| Revision đến ngược thứ tự | Sink bỏ revision cũ |
| Crash trước output commit | Event/state được replay đúng |
| Crash sau output commit trước checkpoint | Duplicate được xử lý idempotent |
| Finalize và cleanup | Không còn late update ngoài policy |
| Sink chậm | Changelog có backpressure và không tăng vô hạn |

Các bất biến cần kiểm tra:
- Revision tăng đơn điệu cho cùng logical result key.
- Upsert snapshot luôn biểu diễn aggregate hiện tại, không phải delta.
- Retract phải tham chiếu đúng kết quả hoặc version đã phát.
- Không xóa state trước khi output và checkpoint đạt ranh giới an toàn.
- Không phát update bình thường sau FINALIZE nếu contract không cho phép correction epoch mới.
- Consumer dựng lại cùng trạng thái cuối khi replay changelog.

## 18. Sai lầm thường gặp

| Sai lầm | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Coi on-time result là final | Bỏ mất event muộn hợp lệ | Giữ state theo allowed lateness |
| Cộng các accumulating panes như delta | Tổng bị đếm lặp | Dùng upsert snapshot hoặc retract/add |
| Ghi discarding pane như snapshot | Giá trị bị thay bằng delta nhỏ | Cộng delta theo đúng semantics |
| Chỉ phát kết quả mới, không thu hồi row cũ | Sink giữ dữ liệu lỗi thời | Phát update/delete/retract |
| Không có logical result key | Không biết revision nào thay revision nào | Key theo group và window |
| Không có revision | Update cũ ghi đè update mới | Version tăng đơn điệu |
| Cleanup ngay sau window end | Late event không thể cập nhật | Cleanup sau allowed lateness |
| Watermark bị xem là bảo đảm tuyệt đối | Event muộn bị mất ngoài dự kiến | Xác định late policy và source assumptions |
| Retract được xử lý như delta | Downstream aggregate sai | Phân biệt row changelog và numeric delta |
| Gửi side effect không thể đảo ngược như thể retract được | Không thể thu hồi email/giao dịch đã thực hiện | Dùng compensation/workflow nghiệp vụ |
| Checkpoint và output không nhất quán | Mất correction hoặc duplicate | Transaction, outbox và idempotency |
| Không kiểm thử session merge | Kết quả cửa sổ cũ còn tồn tại | Test retract hai session và insert session mới |

## 19. Bài tập tự luyện

**Bài 1 — Accumulating hay discarding?**

Một cửa sổ phát các pane có tổng lần lượt 10, 25 và 40. Đây là accumulating hay discarding pane? Downstream nên xử lý thế nào?

*Gợi ý:* Accumulating; mỗi pane là snapshot tổng đến thời điểm phát. Dùng upsert theo key, không cộng 10 + 25 + 40.

**Bài 2 — Delta pane.**

Một cửa sổ phát delta 10, 15 và 15. Tổng cuối là bao nhiêu?

*Gợi ý:* 40. Đây là cách xử lý discarding pane nếu các pane chứa phần mới kể từ lần phát trước.

**Bài 3 — Late event.**

Window end là 12:01, allowed lateness là 30 giây. Watermark đang ở 12:01:20. Event có event time 12:00:50 đến. Có thể cập nhật không?

*Gợi ý:* Có nếu window state chưa cleanup và policy chấp nhận late event; watermark vẫn chưa qua cleanup threshold 12:01:30.

**Bài 4 — Retract.**

Một nhóm có count 11 và được phát vì điều kiện count lớn hơn 10. Correction làm count thành 9. Downstream cần nhận operation nào?

*Gợi ý:* DELETE/RETRACT row cũ vì nhóm không còn thỏa điều kiện.

**Bài 5 — Revision đảo thứ tự.**

Sink đã nhận revision 8 rồi mới nhận revision 7. Nên xử lý thế nào?

*Gợi ý:* Bỏ revision 7 là stale/duplicate; so sánh và cập nhật version phải nguyên tử.

**Bài 6 — Session merge.**

Hai session đã phát riêng. Một event muộn nối chúng thành một session. Changelog cần biểu diễn điều gì?

*Gợi ý:* Retract/delete hai kết quả session cũ và insert/upsert kết quả của session hợp nhất.

**Bài 7 — Exactly-once.**

State đã cập nhật late event nhưng output correction chưa commit. Nếu worker crash, checkpoint nên hỗ trợ điều gì?

*Gợi ý:* Replay event hoặc pending changelog một cách nhất quán; dùng transaction/barrier/outbox và idempotency để sink không mất hoặc áp dụng correction hai lần.

## Kết luận

**Tích lũy** giữ lại toàn bộ đóng góp đã nhận trong cửa sổ; **thay thế** cập nhật snapshot hiện tại theo logical key; **thu hồi** loại bỏ kết quả đã phát nhưng không còn hợp lệ. Ba thao tác này là nền tảng để xử lý early result, on-time result, late event, session merge và các phép toán có kết quả thay đổi theo thời gian.

Muốn triển khai đúng, cần xác định event-time window, watermark, allowed lateness, trigger và accumulation mode; chọn upsert hay retract theo khả năng của sink; gắn logical key và revision ổn định; rồi phối hợp state, changelog, checkpoint và cleanup. Kết quả on-time vẫn có thể được sửa trong allowed lateness, còn FINALIZE là mốc lifecycle riêng. Mọi stage downstream phải hiểu changelog để trạng thái cuối không bị đếm lặp, giữ row cũ hoặc mất correction sau retry và crash.
