# Kết quả sớm, kết quả đúng thời điểm và cập nhật muộn

Trong xử lý stream theo **event time**, dữ liệu thường đến không đúng thứ tự thời điểm xảy ra. Một sự kiện lúc 10:00:15 có thể đến trước sự kiện lúc 10:00:05 vì mạng chậm, retry hoặc nguồn gửi lại. Nếu pipeline phải tổng hợp theo cửa sổ thời gian, hệ thống cần quyết định khi nào phát kết quả tạm thời, khi nào phát kết quả đúng thời điểm theo tiến độ event-time, và có tiếp tục cập nhật khi sự kiện đến muộn hay không.

Ba loại kết quả thường gặp là:

- **Early result:** kết quả tạm thời được phát trước khi window đến mốc on-time, thường để giảm độ trễ hoặc hiển thị tiến độ.
- **On-time result:** kết quả được phát khi watermark cho biết window đã đến hạn theo chính sách runtime.
- **Late update:** bản cập nhật sau lần on-time, khi dữ liệu đến muộn vẫn được chấp nhận trong thời gian cho phép.

Các kết quả này có thể cùng thuộc một window và có giá trị khác nhau theo thời điểm phát. Early không nhất thiết là sai; nó là snapshot dựa trên dữ liệu đã thấy. On-time không nhất thiết là tuyệt đối cuối cùng; watermark là ước lượng tiến độ. Late update có thể sửa hoặc bổ sung kết quả trước đó. Vì vậy, downstream phải biết cách phân biệt snapshot, phiên bản và kết quả final.

Bài này thuộc chương **Thời gian và cửa sổ** của module `DATAFLOW_PROGRAMMING`. Chúng ta sẽ tìm hiểu event time, processing time, watermark, early/on-time/late trigger, allowed lateness, pane accumulation, retraction/upsert, state retention và cách hiện thực một window đơn giản bằng Java.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt event time, processing time và thời điểm một event thực sự đến pipeline.
2. Giải thích vai trò của watermark và vì sao watermark không chứng minh tuyệt đối rằng không còn late event.
3. Phân biệt early result, on-time result, late update và finalization.
4. Chọn allowed lateness, state retention và chính sách xử lý event quá muộn.
5. Phân biệt accumulating pane, discarding pane và cách cập nhật kết quả downstream.
6. Thiết kế sink hỗ trợ upsert/retraction hoặc append-only output một cách nhất quán.
7. Hiện thực window event-time đơn giản và xác định giới hạn của ví dụ so với stream processor production.

## 1. Ba mốc thời gian của một sự kiện

Một event thường có ít nhất ba mốc cần phân biệt:

| Mốc | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Event time** | Thời điểm nghiệp vụ/sự kiện thực sự xảy ra, thường nằm trong payload | Cảm biến ghi nhận nhiệt độ lúc 10:00:05. |
| **Ingestion time** | Thời điểm hệ thống tiếp nhận event ở một ranh giới cụ thể | Gateway nhận event lúc 10:00:08. |
| **Processing time** | Thời điểm operator thực sự xử lý event | Worker xử lý event lúc 10:00:12. |

Ba thời điểm có thể khác nhau. Event time phù hợp khi cần báo cáo theo lúc sự kiện xảy ra; processing time phù hợp khi cần đo tải và độ trễ vận hành. Ingestion time hữu ích để phân tích khoảng chậm từ nguồn tới hệ thống.

### Ví dụ event đến sai thứ tự

```text
Event time       Arrival at processor
10:00:05         10:00:08   event A
10:00:15         10:00:16   event C
10:00:10         10:00:22   event B (late)
```

Nếu gom theo processing time, event B có thể rơi vào một khoảng khác so với khi gom theo event time. Nếu nghiệp vụ yêu cầu doanh thu theo phút phát sinh giao dịch, cần dùng event time và có chính sách cho B đến muộn.

### Window event-time

Giả sử tumbling window dài một phút:

```text
[10:00:00, 10:01:00)  -> window W1
[10:01:00, 10:02:00)  -> window W2
[10:02:00, 10:03:00)  -> window W3
```

Khoảng là nửa mở: event có timestamp đúng `10:01:00` thuộc W2, không thuộc W1. Quy tắc biên này giúp mỗi event rơi vào đúng một tumbling window liền kề.

## 2. Watermark: ước lượng tiến độ event time

**Watermark** là tín hiệu tiến độ event-time mà runtime dùng để quyết định rằng các event có timestamp trước một mốc đã có khả năng được quan sát đủ theo giả định/chính sách của nguồn. Nếu watermark đạt hoặc vượt cuối window, runtime có thể kích hoạt on-time trigger cho window đó.

```mermaid
flowchart LR
    E["Events with event time"] --> P["Stream processor"]
    P --> W["Watermark progress"]
    W --> T{"Watermark >= window end?"}
    T -->|"No"| H["Window remains open"]
    T -->|"Yes"| O["On-time trigger"]
    O --> L["Keep state for allowed lateness"]
```

Watermark **không phải đồng hồ hiện tại** và cũng không phải lời cam kết toán học rằng không còn event cũ hơn mốc đó. Một event có thể đến sau watermark vì nguồn phát chậm, partition bị lag, retry, network delay hoặc timestamp sai. Watermark là cơ chế cân bằng giữa độ trễ và mức độ đầy đủ mà hệ thống chấp nhận.

Một cách tạo watermark thường gặp là lấy timestamp event lớn nhất đã quan sát trên một nguồn/partition rồi trừ đi giới hạn out-of-order được cấu hình. Ví dụ, nếu max event time đã thấy là `10:00:50` và nguồn cho phép đảo thứ tự khoảng 10 giây, watermark ước lượng có thể ở quanh `10:00:40`. Đây là giả định về độ trễ/đảo thứ tự của nguồn; nếu event cũ hơn vẫn đến sau, nó sẽ được xử lý như late event theo policy.

### Watermark đơn điệu và watermark nhiều partition

Nhiều runtime yêu cầu watermark của một input/partition tiến về phía trước, không lùi lại. Với nhiều partition, tiến độ toàn cục thường bị chi phối bởi partition chậm nhất trong các partition còn hoạt động. Một partition im lặng hoặc bị kẹt có thể giữ watermark toàn cục đứng yên, khiến window không được chốt đúng lúc.

Runtime có thể dùng idle-partition detection để tạm loại partition không hoạt động khỏi phép tính watermark, nhưng điều này làm tăng khả năng event từ partition đó trở thành late khi nó hoạt động trở lại. Cách đánh dấu idle phải phù hợp với nguồn và chính sách completeness.

### Watermark không đồng nghĩa allowed lateness

- **Watermark** quyết định khi nào window được xem là đến mốc on-time.
- **Allowed lateness** quy định runtime tiếp tục giữ state/nhận event cho window đó bao lâu sau mốc on-time.

Hai tham số giải quyết hai câu hỏi khác nhau: khi nào phát kết quả theo tiến độ và khi nào ngừng chấp nhận cập nhật cho window.

## 3. Early result: phát snapshot trước mốc on-time

Early trigger phát kết quả khi window vẫn đang mở theo watermark. Trigger có thể dựa trên số lượng event, processing time, thời gian kể từ lần phát trước hoặc điều kiện nghiệp vụ.

Ví dụ window doanh thu `[10:00, 10:01)` nhận các giao dịch:

```text
10:00:05  +100
10:00:12  +200
10:00:35  +150
```

Nếu early trigger phát sau mỗi hai event, snapshot đầu tiên có tổng `300`; sau event thứ ba, một trigger khác có thể phát tổng `450`. Các snapshot này là kết quả theo prefix dữ liệu đã thấy, chưa phải tổng cuối cùng của window.

### Vì sao cần early result?

- Dashboard cần hiển thị xu hướng trước khi hết phút.
- Cảnh báo cần phản ứng sớm khi tổng hoặc số lỗi vượt ngưỡng tạm thời.
- Người vận hành cần thấy tiến độ của một batch/window dài.
- Downstream có thể bắt đầu công việc chuẩn bị trước khi window final.

### Rủi ro của early result

- Kết quả có thể thay đổi khi event tiếp theo đến.
- Consumer có thể nhầm snapshot tạm thời là kết quả cuối.
- Trigger quá thường xuyên làm tăng số lần ghi, chi phí network và tải sink.
- Nếu sink chỉ append mà consumer không biết phiên bản, các snapshot có thể bị cộng lặp thành kết quả sai.

Vì vậy, early output nên mang `windowId`, `paneIndex`/version và trạng thái `EARLY` hoặc `provisional`. Nếu downstream không hỗ trợ cập nhật, có thể phát vào kênh preview riêng thay vì trộn với bảng kết quả final.

## 4. On-time result: phát khi watermark chạm cuối window

Với window `[start, end)`, runtime thường kích hoạt on-time trigger khi watermark đạt hoặc vượt `end` theo quy tắc của framework. On-time result phản ánh state đã tích lũy tại thời điểm trigger chạy.

```mermaid
sequenceDiagram
    participant S as Source
    participant W as Window state
    participant M as Watermark
    participant O as Output
    S->>W: event 10:00:05 (+100)
    S->>W: event 10:00:35 (+150)
    M->>W: watermark = 10:01:00
    W->>O: ON_TIME result = 250
    Note over W: Giữ state nếu allowed lateness > 0
```

On-time có nghĩa là window đã đến mốc theo tiến độ event-time, **không có nghĩa dữ liệu chắc chắn hoàn chỉnh tuyệt đối**. Nếu một event timestamp 10:00:50 đến sau khi watermark đã vượt 10:01:00, event đó vẫn có thể được nhận như late event nếu state của window còn được giữ.

### Window không có event

Một số runtime chỉ tạo window state khi có event đầu tiên; khi đó window rỗng có thể không phát output. Nếu nghiệp vụ cần phát giá trị 0 cho mọi window, phải cấu hình/thiết kế empty-window emission hoặc tạo tick/control event. Không nên mặc định mọi framework đều tự phát window rỗng.

### On-time và final là hai trạng thái khác nhau

Khi allowed lateness lớn hơn 0, runtime tiếp tục giữ state sau on-time. Kết quả on-time vì vậy có thể được cập nhật thêm. Chỉ khi state được đóng/cleanup theo chính sách lateness mới có thể xem phạm vi đó đã ngừng nhận update trong pipeline hiện tại. Ngay cả lúc ấy, nguồn bên ngoài vẫn có thể gửi event rất muộn; chúng cần được xử lý theo chính sách quá hạn.

Một window không có event có thể không có state để phát on-time pane. Nếu cần phát kết quả `0` cho mọi khoảng thời gian, phải cấu hình empty-window emission hoặc tạo tick/control event; hành vi này không nên được giả định mặc định.

## 5. Late update: cập nhật sau on-time

Một event được xem là late đối với window khi nó đến sau khi watermark đã đi qua mốc cuối window, nhưng window state vẫn còn trong thời gian được phép nhận late data. Runtime cập nhật state và có thể phát một pane mới.

Ví dụ:

```text
Window: [10:00:00, 10:01:00)
Allowed lateness: 2 phút

10:00:05 event +100       -> state sum=100
10:00:35 event +150       -> state sum=250
Watermark 10:01:00        -> ON_TIME sum=250
10:00:50 event +80 arrives at processing time 10:01:20
                           -> LATE update sum=330
Watermark 10:03:00        -> cleanup/finalize window
```

Event `+80` có event time thuộc window cũ nhưng đến sau on-time. Vì allowed lateness còn hiệu lực, state được cập nhật từ `250` thành `330` và sink cần nhận biết đây là bản cập nhật cho cùng window.

### Late event sau khi state đã bị cleanup

Khi watermark vượt cleanup threshold (`window end + allowed lateness` theo chính sách ví dụ), runtime giải phóng state. Event đến sau đó thường bị coi là **too late**. Các lựa chọn gồm:

- Drop và tăng metric `too_late_events_total`.
- Ghi vào side output/dead-letter để xử lý riêng.
- Gửi sang một correction pipeline có retention dài hơn.
- Phát cảnh báo nếu tỷ lệ quá muộn vượt ngưỡng.

Không thể cập nhật một aggregate đã cleanup nếu không còn state hoặc dữ liệu lịch sử cần thiết. Nếu nghiệp vụ yêu cầu sửa báo cáo nhiều ngày sau, cần một kho lưu trữ/recomputation path riêng thay vì chỉ tăng allowed lateness vô hạn.

## 6. Allowed lateness và vòng đời state

Allowed lateness là khoảng thời gian runtime tiếp tục giữ window state sau mốc on-time để chấp nhận event đến muộn. Trong ví dụ tumbling window, nếu `end = 10:01:00` và allowed lateness là 2 phút, cleanup threshold có thể được định nghĩa là `10:03:00`.

```mermaid
flowchart LR
    A["Window open"] -->|"Early trigger"| E["Early pane"]
    E --> A
    A -->|"Watermark >= end"| O["On-time pane"]
    O -->|"Late event before cleanup"| L["Update state + late pane"]
    L --> O
    O -->|"Watermark >= end + lateness"| C["Cleanup state"]
    C --> X["Too-late event: side output/drop"]
```

### Chọn allowed lateness

Allowed lateness quá ngắn làm tăng số event bị từ chối khi nguồn có độ trễ lớn. Allowed lateness quá dài làm state tồn tại lâu, tăng memory, checkpoint size và chi phí recovery.

Có thể bắt đầu bằng phân tích phân phối độ trễ event:

| Độ trễ event time so với watermark | Tỷ lệ tích lũy ví dụ |
| --- | ---: |
| Đến trước on-time | 97,0% |
| Late dưới 30 giây | 99,0% |
| Late dưới 2 phút | 99,8% |
| Late dưới 15 phút | 99,95% |
| Muộn hơn 15 phút | 0,05% |

Các số trên chỉ là ví dụ minh họa cách đọc phân phối, không phải ngưỡng khuyến nghị chung. Chọn lateness theo SLA, chi phí state và khả năng correction của nghiệp vụ. Với dữ liệu tài chính, có thể cần reconciliation ngoài stream để xử lý các điều chỉnh rất muộn.

### State retention không chỉ phụ thuộc lateness

Số window đang mở còn phụ thuộc window length, slide, số key, tốc độ event và số partition. Với sliding windows chồng lấn, một event có thể cập nhật nhiều window; state có thể lớn hơn nhiều so với tumbling window cùng độ dài. Cần đo số key/window thực tế và giới hạn cardinality/state size.

## 7. Pane: snapshot tích lũy hay phần tăng thêm?

Một window có thể phát nhiều lần: early, on-time rồi late. Mỗi lần phát được gọi là một **pane** hoặc một lần firing tùy thuật ngữ framework. Điều quan trọng là output của pane chứa toàn bộ state đã thấy hay chỉ chứa phần mới kể từ lần phát trước.

### Accumulating panes

Accumulating pane chứa kết quả tổng hợp từ đầu window đến thời điểm phát hiện tại.

```text
Events: +100, +150, +80
Early pane:  sum=250   (100 + 150)
On-time:     sum=250   (snapshot hiện tại)
Late pane:   sum=330   (100 + 150 + 80)
```

Mỗi pane là snapshot đầy đủ hơn của cùng window. Nếu sink append cả `250`, `250`, `330` rồi cộng tất cả, tổng thành `830` và sai. Sink nên upsert/replace theo khóa `windowId` hoặc phát retraction cho snapshot cũ trước khi phát snapshot mới.

### Discarding panes

Discarding pane chỉ chứa phần dữ liệu mới kể từ lần firing trước (hoặc phần state được flush theo semantics operator).

```text
Events: +100, +150, +80
Early pane:  +250  (100 + 150)
On-time:       +0  (nếu runtime phát empty pane; một số runtime bỏ pane rỗng)
Late pane:    +80
```

Sink có thể cộng các delta nếu mỗi pane được giao đúng một lần theo hợp đồng và không có duplicate. Nếu có retry/replay, cần pane ID hoặc sequence/version để deduplicate. Với aggregate phức tạp không có phép kết hợp đảo/nghịch hoặc delta rõ ràng, discarding panes có thể khó dùng hơn snapshot tích lũy.

### So sánh

| Chế độ | Nội dung pane | Cách sink thường xử lý | Rủi ro chính |
| --- | --- | --- | --- |
| **Accumulating** | Tổng hợp từ đầu window đến hiện tại | Upsert/replace theo `windowId` hoặc retract snapshot cũ | Append rồi cộng các snapshot sẽ đếm trùng. |
| **Discarding** | Dữ liệu mới kể từ lần firing trước | Append/cộng delta theo `paneId` | Mất pane hoặc xử lý trùng làm sai tổng. |
| **Retracting** | Có thể phát giá trị cần xóa/đảo cùng giá trị thay thế | Áp dụng retraction rồi update theo version | Sink phải hỗ trợ changelog/retraction đúng thứ tự. |

Tên gọi và chi tiết pane mode có thể khác giữa framework. Hãy kiểm tra operator đang phát snapshot, delta hay changelog; đừng suy ra semantics chỉ từ việc nó phát nhiều lần.

## 8. Cập nhật sink: append, upsert và retraction

Khi một window phát nhiều kết quả, downstream cần một hợp đồng lưu trữ tương ứng.

### Upsert theo window key

Với accumulating pane, một record kết quả có thể mang:

```text
WindowResult(
    windowId = "sales-10:00",
    paneIndex = 3,
    kind = LATE,
    sum = 330,
    count = 3,
    isFinal = false
)
```

Sink dùng `windowId` làm khóa để thay snapshot hiện tại. `paneIndex` hoặc version giúp bỏ update cũ đến trễ sau update mới. Khi nhận `FINAL`, sink đánh dấu window đã chốt theo pipeline này.

### Append-only với pane delta

Nếu sink chỉ append, mỗi pane phải mang delta không bị tính lại phần cũ. Ví dụ delta `+250`, rồi `+80`; tổng sink là `330`. Khi retry, `paneId=(windowId, paneIndex)` hoặc idempotency key ngăn cùng delta bị cộng hai lần.

### Retraction và changelog

Một số phép tổng hợp/join có thể cần sửa kết quả đã phát trước. Sink dạng changelog có thể nhận:

```text
INSERT window-10:00 sum=250
UPDATE_BEFORE window-10:00 sum=250
UPDATE_AFTER  window-10:00 sum=330
```

Hoặc biểu diễn thay đổi bằng delta `-250`, `+330` nếu aggregate và sink hỗ trợ phép đảo phù hợp. Không phải mọi aggregate đều có thể retract dễ dàng; ví dụ median hoặc approximate sketch có thể cần state riêng hoặc tính lại.

### Idempotency và thứ tự cập nhật

Đảm bảo giao nhận exactly-once ở runtime không tự làm mọi side effect ngoài hệ thống trở thành exactly-once. Sink cần transaction/checkpoint integration hoặc thao tác idempotent. Với upsert, version monotonic có thể ngăn pane cũ ghi đè pane mới. Với delta, deduplication theo pane ID là thiết yếu.

Nếu hai partition phát update cùng một window/key, cần xác định ai sở hữu state, cách merge và cách đảm bảo thứ tự version. Không nên dựa vào thứ tự đến của network nếu nó không phải một phần của hợp đồng.

## 9. Ví dụ timeline đầy đủ cho một window

Xét tumbling window một phút `[10:00, 10:01)`, early trigger sau mỗi hai event, on-time khi watermark đạt `10:01`, allowed lateness hai phút và cleanup khi watermark đạt `10:03`.

| Processing time | Event time / watermark | Hành động | Output |
| --- | --- | --- | --- |
| 10:00:08 | Event A: 10:00:05, `+100` | Cập nhật state | Chưa đủ early trigger. |
| 10:00:18 | Event B: 10:00:12, `+150` | Early trigger | EARLY snapshot `250`. |
| 10:01:04 | Watermark `10:01:00` | Window đến hạn | ON_TIME snapshot `250`. |
| 10:01:20 | Late event C: 10:00:35, `+80` | State vẫn được giữ | LATE snapshot `330`. |
| 10:02:10 | Late event D: 10:00:50, `+20` | Cập nhật lần nữa | LATE snapshot `350`. |
| 10:03:00 | Watermark `10:03:00` | Cleanup threshold | FINAL snapshot `350`, giải phóng state. |
| 10:04:00 | Event E: 10:00:55, `+10` | Đã quá cleanup | Too-late: drop/side output/correction. |

```mermaid
flowchart TD
    A["Window open: sum=100"] --> E["Early pane: sum=250"]
    E --> O["On-time pane: sum=250"]
    O --> L1["Late pane: sum=330"]
    L1 --> L2["Late pane: sum=350"]
    L2 --> F["Final pane: sum=350; cleanup"]
    F --> X["Later event: too late"]
```

Timeline này minh họa một policy cụ thể. Framework có thể dùng dấu `>` thay vì `>=` tại biên watermark/cleanup, có thể không phát final pane riêng, hoặc có trigger/retention semantics khác. Khi triển khai, phải dùng đúng quy tắc của runtime đang chạy.

## 10. Ví dụ Java: early, on-time, late và cleanup

Ví dụ Java 17 sau mô phỏng tumbling window một phút. Early trigger phát sau mỗi hai event; on-time trigger chạy khi watermark đạt cuối window; late event được nhận tới cleanup threshold; sau đó event bị đếm là too-late. Ví dụ dùng accumulating snapshot để mỗi pane chứa tổng hiện tại của window.

```java
import java.time.Duration;
import java.time.Instant;
import java.util.HashMap;
import java.util.Iterator;
import java.util.Map;
import java.util.Objects;
import java.util.function.Consumer;

public class EventTimeWindowDemo {
    private static final Duration WINDOW = Duration.ofMinutes(1);

    record Event(String key, Instant eventTime, long value) {}
    record WindowId(String key, Instant start, Instant end) {}
    enum Kind { EARLY, ON_TIME, LATE, FINAL }
    record Result(WindowId window, long count, long sum, int paneIndex, Kind kind) {}

    static final class WindowState {
        long count;
        long sum;
        int paneIndex;
        boolean onTimeFired;

        void add(Event event) {
            count++;
            sum = Math.addExact(sum, event.value());
        }

        Result snapshot(WindowId id, Kind kind) {
            return new Result(id, count, sum, ++paneIndex, kind);
        }
    }

    private final Map<WindowId, WindowState> states = new HashMap<>();
    private final Duration allowedLateness;
    private final int earlyEvery;
    private final Consumer<Result> sink;
    private Instant watermark = Instant.MIN;
    private long tooLateEvents;

    EventTimeWindowDemo(Duration allowedLateness, int earlyEvery, Consumer<Result> sink) {
        if (allowedLateness.isNegative()) {
            throw new IllegalArgumentException("allowedLateness must be >= 0");
        }
        if (earlyEvery <= 0) {
            throw new IllegalArgumentException("earlyEvery must be > 0");
        }
        this.allowedLateness = allowedLateness;
        this.earlyEvery = earlyEvery;
        this.sink = Objects.requireNonNull(sink);
    }

    void process(Event event) {
        WindowId id = windowOf(event);
        Instant cleanupAt = id.end().plus(allowedLateness);

        // Equality is treated as expired by this example's boundary policy.
        if (!watermark.isBefore(cleanupAt)) {
            tooLateEvents++;
            return;
        }

        WindowState state = states.computeIfAbsent(id, ignored -> new WindowState());
        state.add(event);

        if (!watermark.isBefore(id.end())) {
            // A window first observed after its end emits a late pane, not an on-time pane.
            state.onTimeFired = true;
            sink.accept(state.snapshot(id, Kind.LATE));
        } else if (state.count % earlyEvery == 0) {
            sink.accept(state.snapshot(id, Kind.EARLY));
        }
    }

    void advanceWatermark(Instant nextWatermark) {
        if (nextWatermark.isBefore(watermark)) {
            throw new IllegalArgumentException("watermark must be monotonic");
        }
        watermark = nextWatermark;

        Iterator<Map.Entry<WindowId, WindowState>> iterator = states.entrySet().iterator();
        while (iterator.hasNext()) {
            Map.Entry<WindowId, WindowState> entry = iterator.next();
            WindowId id = entry.getKey();
            WindowState state = entry.getValue();

            if (!state.onTimeFired && !watermark.isBefore(id.end())) {
                state.onTimeFired = true;
                sink.accept(state.snapshot(id, Kind.ON_TIME));
            }

            if (!watermark.isBefore(id.end().plus(allowedLateness))) {
                sink.accept(state.snapshot(id, Kind.FINAL));
                iterator.remove(); // Release window state.
            }
        }
    }

    long tooLateEvents() {
        return tooLateEvents;
    }

    private static WindowId windowOf(Event event) {
        Objects.requireNonNull(event.key());
        Objects.requireNonNull(event.eventTime());
        long startSeconds = Math.floorDiv(event.eventTime().getEpochSecond(), WINDOW.getSeconds())
                * WINDOW.getSeconds();
        Instant start = Instant.ofEpochSecond(startSeconds);
        return new WindowId(event.key(), start, start.plus(WINDOW));
    }

    public static void main(String[] args) {
        Instant start = Instant.parse("2026-12-06T10:00:00Z");
        Instant end = start.plus(WINDOW);

        EventTimeWindowDemo demo = new EventTimeWindowDemo(
                Duration.ofMinutes(2), 2, System.out::println);

        demo.process(new Event("shop-1", start.plusSeconds(5), 100));
        demo.process(new Event("shop-1", start.plusSeconds(12), 150));
        demo.advanceWatermark(end); // ON_TIME snapshot: sum=250

        demo.process(new Event("shop-1", start.plusSeconds(35), 80));
        // LATE snapshot: sum=330

        demo.advanceWatermark(end.plus(Duration.ofMinutes(2)));
        // FINAL snapshot: sum=330; state is removed.

        demo.process(new Event("shop-1", start.plusSeconds(50), 10));
        System.out.println("tooLate=" + demo.tooLateEvents());
    }
}
```

Kết quả có các pane `EARLY sum=250`, `ON_TIME sum=250`, `LATE sum=330`, `FINAL sum=330`, sau đó `tooLate=1`. `paneIndex` tăng theo từng output để sink có thể nhận diện thứ tự phiên bản.

### Giới hạn của ví dụ

- Đây là mô phỏng một tumbling window theo event time, không phải một stream processor production.
- Watermark được đẩy thủ công; ví dụ không tự tính watermark từ nhiều partition hoặc phát hiện partition idle.
- Event đến sau cleanup bị đếm và bỏ; không có side output/dead-letter implementation.
- Chỉ có một key và một loại aggregate `count/sum`; không xử lý session/sliding window hoặc state phân tán.
- Cleanup ở đúng `end + allowedLateness` theo quy ước của ví dụ; framework thực tế có thể dùng quy tắc biên khác.
- `FINAL` là control/result pane do ví dụ định nghĩa; không phải framework nào cũng phát final pane riêng.

## 11. Trigger: khi nào phát pane?

Trigger xác định thời điểm window phát một pane. Một window có thể có nhiều loại trigger kết hợp:

| Trigger | Điều kiện | Dùng cho |
| --- | --- | --- |
| **Early count trigger** | Đã nhận thêm N event | Snapshot sau mỗi nhóm N record. |
| **Early processing-time trigger** | Đã trôi qua một khoảng thời gian xử lý | Dashboard cập nhật định kỳ dù event đến không đều. |
| **On-time event-time trigger** | Watermark đạt mốc cuối window | Phát kết quả theo tiến độ event-time. |
| **Late trigger** | Có event muộn được chấp nhận sau on-time | Sửa snapshot hoặc phát delta. |
| **Final/cleanup trigger** | Watermark đạt cleanup threshold | Chốt theo chính sách và giải phóng state. |

Early trigger có thể phát nhiều lần. On-time trigger thường gắn với watermark. Late trigger có thể phát mỗi event, theo nhóm event hoặc theo timer; chọn tần suất ảnh hưởng số pane và chi phí sink. Final/cleanup là chính sách vòng đời state; không phải mọi framework phát một pane `FINAL` riêng.

### Trigger lặp quá dày

Nếu phát sau mỗi event, một window có hàng triệu event có thể tạo hàng triệu pane. Sink và network có thể trở thành bottleneck dù phép tổng hợp trong memory rất rẻ. Có thể giảm tần suất bằng count trigger, processing-time trigger, debounce hoặc coalesce updates; đổi lại snapshot ít mới hơn.

## 12. Độ trễ, độ đầy đủ và chi phí state

Thiết kế window thường cân bằng ba yếu tố:

- **Latency:** thời gian từ event đến output; early trigger giảm thời gian chờ.
- **Completeness:** mức độ dữ liệu muộn được chấp nhận; watermark và allowed lateness quyết định mốc xử lý.
- **Resource cost:** state, checkpoint, network update và sink write tăng theo số window/key và thời gian giữ state.

Một allowed lateness dài hơn không làm watermark chính xác hơn. Nó chỉ giữ state lâu hơn để có thể chấp nhận event muộn sau on-time. Nếu nguồn có event delay không giới hạn, không thể chọn một lateness hữu hạn để bảo đảm nhận mọi event; cần correction/reconciliation ngoài window runtime.

### Ước lượng state đang mở

Một ước lượng thô cho số window cần giữ state là:

```text
activeWindows ≈ activeKeys × windowsPerKey
stateBytes ≈ activeWindows × averageStateBytes
```

Với tumbling window dài 1 phút và allowed lateness 2 phút, một key có thể đồng thời giữ state của vài window gần đây, tùy tốc độ watermark và cách runtime cleanup. Với sliding window, một event có thể thuộc nhiều window; `windowsPerKey` tăng theo tỷ lệ giữa window length và slide interval. Đây chỉ là ước lượng ban đầu; cần tính thêm hash map overhead, timers, pane metadata, checkpoint và skew của key.

### Hot key và watermark stall

Một key nhận nhiều event hơn hẳn các key khác có thể chiếm phần lớn state và CPU. Một partition chậm có thể giữ watermark toàn cục đứng lại, làm nhiều window cùng mở lâu hơn dự kiến. Theo dõi watermark lag theo partition, state size theo operator và phân phối event theo key giúp tìm nguyên nhân.

## 13. Tương tác với các hệ thống stream processing

Các framework stream processing có khái niệm tương tự nhưng tên gọi, quy tắc biên và hành vi cleanup có thể khác. Khi đọc API, hãy xác minh:

- Watermark được gắn với timestamp nào và được tổng hợp qua nhiều input/partition ra sao?
- On-time trigger được kích hoạt tại `window end`, `maxTimestamp` hay một mốc nội bộ khác?
- Allowed lateness tính từ window end hay max timestamp của window?
- Có phát empty window không?
- Accumulating/discarding pane hoặc changelog được định nghĩa thế nào?
- Late event sau cleanup được drop, side output hay có thể tạo lại window state?
- Checkpoint/recovery có khôi phục watermark, timer và pane version nhất quán không?

Không nên giả định hai framework có cùng semantics chỉ vì đều có khái niệm watermark hoặc allowed lateness. Ví dụ trong bài dùng mốc `end` và cleanup `end + allowedLateness` để giải thích; khi chuyển sang một runtime cụ thể, phải ánh xạ theo tài liệu/API của runtime đó.

### Event-time output và sink transaction

Nếu sink ghi vào database, upsert theo `windowId` và version có thể làm các pane accumulating idempotent. Nếu sink phát thông báo ra ngoài, consumer cần biết đó là snapshot provisional, update hay final. Với nhiều output system, checkpoint và commit phải phối hợp để tránh tình trạng state đã checkpoint nhưng sink chưa commit, hoặc sink đã ghi mà checkpoint chưa lưu.

## 14. Quy trình thiết kế window có cập nhật muộn

1. **Chọn time domain:** event time hay processing time; xác định nguồn timestamp và kiểm tra clock skew/invalid timestamp.
2. **Định nghĩa window:** tumbling, sliding, session hoặc count window; ghi rõ biên `[start, end)`.
3. **Định nghĩa watermark:** nguồn tạo watermark thế nào, nhiều partition kết hợp ra sao và xử lý idle partition như thế nào.
4. **Chọn early trigger:** theo count, processing time hoặc điều kiện nghiệp vụ; quyết định có cần preview hay không.
5. **Chọn on-time semantics:** mốc trigger, empty-window policy và cách đánh dấu pane.
6. **Chọn allowed lateness:** dựa trên phân phối event delay, SLA và chi phí state.
7. **Định nghĩa too-late policy:** drop, side output, dead-letter hoặc correction pipeline.
8. **Chọn pane mode:** accumulating, discarding hay retracting; quy định sink append/upsert/retraction.
9. **Đặt cleanup:** thời điểm giải phóng state, timers và metadata.
10. **Kiểm thử/recovery:** event đảo thứ tự, watermark jump, partition idle, restart và duplicate pane.

## 15. Kiểm thử và quan sát

### Các ca kiểm thử cần có

- Event đến đúng thứ tự và trước watermark: kiểm tra early trigger và on-time output.
- Event đến sau event-time của nó nhưng trước watermark: xác minh vẫn thuộc đúng window và chưa bị xem là late theo watermark.
- Event đến sau on-time nhưng trước cleanup: xác minh late update thay đổi snapshot đúng.
- Event đến đúng cleanup boundary và ngay sau boundary: xác minh quy tắc `>=`/`>` của runtime.
- Watermark nhảy qua cả end và cleanup: xác minh on-time/final/cleanup theo thứ tự đã định nghĩa.
- Watermark của partition bị đứng: xác minh window state và cảnh báo watermark lag.
- Duplicate event hoặc pane sau recovery: xác minh deduplication/idempotency.
- Event timestamp sai tương lai hoặc quá cũ: xác minh validation và too-late policy.
- Window rỗng: xác minh có/không phát output theo cấu hình.
- Late update tới sink sau pane mới hơn: xác minh version không cho phép ghi đè dữ liệu mới bằng update cũ.

### Metrics hữu ích

| Metric | Ý nghĩa |
| --- | --- |
| `watermark_lag_seconds{source}` | Khoảng cách giữa processing progress và event-time watermark theo định nghĩa hệ thống. |
| `window_state_count{operator}` | Số window đang giữ state. |
| `window_state_bytes{operator}` | Dung lượng state ước tính hoặc đo được. |
| `early_panes_total{operator}` | Số pane early đã phát. |
| `on_time_panes_total{operator}` | Số pane on-time đã phát. |
| `late_updates_total{operator}` | Số late pane/update đã phát. |
| `too_late_events_total{operator}` | Số event bị từ chối sau cleanup. |
| `window_cleanup_delay_seconds{operator}` | Thời gian từ on-time tới cleanup thực tế. |
| `pane_sink_write_seconds{sink}` | Thời gian ghi pane xuống sink. |

Không dùng `windowId`, `eventId`, `userId` hoặc key có cardinality lớn làm label metrics. Dùng tên operator/source/sink hữu hạn và nhóm nguyên nhân; chi tiết từng window thuộc log/trace có retention phù hợp.

## 16. Bài tập tự kiểm tra

**Câu 1.** Một event có event time 10:00:10 nhưng đến processor lúc 10:01:20. Nó chắc chắn thuộc window 10:01 không?

**Đáp án:** Không. Window được xác định theo event time, nên nếu tumbling window là `[10:00, 10:01)`, event vẫn thuộc window 10:00. Thời điểm đến chỉ ảnh hưởng việc nó có bị xem là late so với watermark hay không.

**Câu 2.** Watermark đã vượt cuối window. Có thể kết luận không còn event nào thuộc window đó sẽ đến không?

**Đáp án:** Không tuyệt đối. Watermark là ước lượng tiến độ theo chính sách runtime; event vẫn có thể đến muộn. Allowed lateness quy định state còn được giữ bao lâu để nhận những event đó.

**Câu 3.** Early pane phát tổng `250`, on-time pane cũng phát tổng `250`, late pane phát tổng `330`. Nếu sink cộng cả ba snapshot accumulating thì kết quả có đúng không?

**Đáp án:** Không. Nó sẽ cộng trùng các phần tử cũ. Sink nên upsert/replace theo `windowId`, hoặc dùng pane delta/retraction với semantics phù hợp.

**Câu 4.** Allowed lateness là 2 phút và window kết thúc lúc 10:01. Theo quy ước ví dụ, cleanup threshold là khi nào?

**Đáp án:** 10:03. Ví dụ dùng `windowEnd + allowedLateness` và xem watermark bằng cleanup threshold là đã hết hạn.

**Câu 5.** Một event đến sau cleanup threshold. Có thể cập nhật window state đã bị xóa không?

**Đáp án:** Không bằng state runtime đã cleanup. Cần drop, side output/dead-letter hoặc correction/recomputation path có lưu trữ lịch sử.

**Câu 6.** Vì sao allowed lateness quá dài có thể gây áp lực bộ nhớ?

**Đáp án:** Window state, timers và metadata phải tồn tại lâu hơn; số window/key đồng thời mở tăng, làm tăng memory và checkpoint size.

**Câu 7.** Một partition ngừng phát event và watermark toàn cục đứng yên. Hệ quả có thể là gì?

**Đáp án:** Các window không đạt on-time/cleanup threshold, nên state bị giữ lâu và late/early pane behavior thay đổi. Idle-partition detection có thể giúp tiến watermark nhưng tăng khả năng event của partition đó thành late khi quay lại.

**Câu 8.** Sink append-only muốn cộng pane. Nên chọn dạng pane nào và cần thêm gì để chống retry?

**Đáp án:** Dùng discarding/delta pane và một `paneId` hoặc sequence/version để deduplicate. Nếu pane là accumulating snapshot, append rồi cộng sẽ đếm trùng.

## Ghi nhớ

- **Event time** quyết định event thuộc window nào; processing time quyết định khi nào runtime thực hiện công việc.
- **Watermark** biểu diễn tiến độ event-time và kích hoạt on-time behavior; nó không chứng minh tuyệt đối không còn late event.
- **Early result** là snapshot tạm thời trước on-time; **on-time result** được phát khi watermark đạt mốc; **late update** sửa/bổ sung state sau on-time trong allowed lateness.
- **Allowed lateness** giữ state sau on-time; khi cleanup, event quá muộn cần drop, side output hoặc correction path.
- **Accumulating pane** chứa snapshot toàn window tới hiện tại và thường cần upsert/retraction; **discarding pane** chứa delta và cần pane ID/idempotency.
- **Finalization** là chính sách đóng state; không phải framework nào cũng phát final pane riêng.
- **Latency, completeness và resource cost** đánh đổi với nhau: early trigger giảm độ trễ, lateness tăng khả năng nhận event muộn nhưng giữ state lâu hơn.
- **Watermark lag, hot key và partition idle** có thể làm state tồn tại lâu; cần metrics và kiểm thử recovery.

Khi thiết kế window, hãy định nghĩa rõ **khi nào phát snapshot, khi nào xem là on-time, chấp nhận late event tới đâu và sink cập nhật kết quả theo cách nào**. Bốn quyết định đó tạo thành hợp đồng nhất quán giữa event-time processing, state retention và downstream output.
