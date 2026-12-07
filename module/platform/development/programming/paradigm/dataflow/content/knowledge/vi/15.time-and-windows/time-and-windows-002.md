# Dấu thời gian và dữ liệu đến không đúng thứ tự

## 1. Vì sao dữ liệu đến không đúng thứ tự?

Trong **DATAFLOW_PROGRAMMING**, thứ tự sự kiện được hệ thống nhận không nhất thiết trùng với thứ tự chúng thực sự xảy ra. Mạng chậm, retry, batch gửi muộn, partition xử lý khác tốc độ và đồng hồ giữa các máy lệch nhau đều có thể khiến một sự kiện cũ đến sau sự kiện mới.

Ví dụ, thiết bị gửi E1 lúc 10:00:01, E2 lúc 10:00:03 và E3 lúc 10:00:02. Broker có thể nhận theo thứ tự E1, E2, E3. Nếu pipeline chỉ dùng thứ tự nhận, phép tính theo thời gian hoặc ghép sự kiện theo cửa sổ có thể cho kết quả sai.

Để xử lý vấn đề này, hệ thống cần xác định dấu thời gian có ý nghĩa gì, dùng mốc thời gian nào để phân tích và quyết định bao lâu thì có thể coi một khoảng thời gian đã tương đối đầy đủ. Watermark biểu diễn tiến độ event time; allowed lateness quy định hệ thống còn chấp nhận cập nhật kết quả trong bao lâu sau khi cửa sổ đã đến hạn.

## 2. Ba loại thời gian thường gặp

| Loại thời gian | Ý nghĩa | Ví dụ |
|---|---|---|
| **Event time** | Thời điểm sự kiện thực sự xảy ra theo nguồn hoặc miền nghiệp vụ | Cảm biến đo nhiệt độ lúc 10:00:01 |
| **Ingestion time** | Thời điểm hệ thống tiếp nhận sự kiện tại một ranh giới xác định | Broker ghi nhận message lúc 10:00:02 |
| **Processing time** | Thời điểm một operator thực sự xử lý sự kiện | Worker bắt đầu xử lý lúc 10:00:05 |

Event time phù hợp khi kết quả cần phản ánh lúc sự việc xảy ra. Ingestion time phù hợp khi đo độ trễ từ nguồn tới hệ thống. Processing time phù hợp cho timeout vận hành và đo thời gian xử lý. Một đơn hàng được tạo lúc 09:59:59 nhưng tới broker lúc 10:00:07 thuộc giờ khác nhau tùy mốc thời gian được chọn.

Để đo thời lượng một thao tác trong cùng tiến trình Java, nên dùng đồng hồ monotonic như System.nanoTime(). Để lưu thời điểm lịch sử hoặc trao đổi giữa các hệ thống, dùng timestamp UTC như Instant. Không so sánh System.nanoTime() giữa hai máy như timestamp toàn cục.

## 3. Chuẩn hóa timestamp

Ưu tiên ISO-8601 có hậu tố Z hoặc offset tường minh. LocalDateTime trong Java không chứa múi giờ nên không đủ để xác định một thời điểm tuyệt đối nếu thiếu thông tin bổ sung. Cần ghi rõ đơn vị giây, mili giây, micro giây hay nano giây; nhầm epoch seconds với epoch milliseconds làm thời điểm lệch rất lớn.

Đồng hồ thiết bị có thể nhanh hoặc chậm do cấu hình sai, mất đồng bộ NTP, thiết bị ngủ lâu hoặc reset. Timestamp tương lai quá xa có thể đẩy watermark tiến nhanh và khiến nhiều sự kiện hợp lệ bị xem là late. Nên xác thực timestamp so với ingestion time, theo dõi clock skew theo nguồn, ghi source ID và sequence number, và đưa timestamp lỗi sang nhánh quarantine. Nếu phải điều chỉnh timestamp, lưu cả giá trị gốc, giá trị chuẩn hóa và lý do điều chỉnh.

## 4. Out-of-order events

Out-of-order event là sự kiện đến sau nhưng có event time sớm hơn sự kiện đã quan sát trước đó trong cùng phạm vi xử lý. Nguyên nhân gồm mạng không ổn định, retry, producer gửi batch, nhiều partition có tốc độ khác nhau, thiết bị gửi lại dữ liệu đã lưu và clock skew.

Thứ tự nhận E1, E3, E2 có thể tương ứng event time E1=10:00:01, E2=10:00:02, E3=10:00:03. Nếu downstream cần trình tự thời gian, pipeline phải chờ hoặc sắp xếp lại trong một phạm vi có giới hạn. Không thể luôn đợi chắc chắn không còn event cũ hơn nữa nếu nguồn là stream vô hạn.

Trong hệ thống phân tán, nhiều bài toán chỉ cần thứ tự theo deviceId, accountId hoặc partition thay vì một thứ tự toàn cục. Nếu timestamp trùng, có thể dùng tuple eventTime, sourceId, sequenceNumber làm tie-breaker ổn định; điều đó không chứng minh thứ tự thực tế giữa hai sự kiện.

## 5. Bounded out-of-orderness và watermark

Bounded out-of-orderness giả định dữ liệu thường đến trễ hoặc đảo thứ tự trong một giới hạn. Nếu event time lớn nhất đã thấy là 10:00:20 và giới hạn là 5 giây, một watermark heuristic là 10:00:15.

Watermark là mốc tiến độ event time mà runtime dùng để quyết định có thể phát kết quả cho các khoảng thời gian cũ tới đâu. Nó không phải timestamp của event tiếp theo, không phải thời điểm hiện tại của máy xử lý và không chứng minh tuyệt đối rằng không còn event cũ hơn.

Với một nguồn, có thể tính:

\\[
W_t=maxObservedEventTime_t-\\Delta
\\]

và bảo đảm watermark đơn điệu không giảm:

\\[
W_{t+1}=max(W_t,maxObservedEventTime_{t+1}-\\Delta).
\\]

Nếu nguồn ngừng phát, max event time không tăng và watermark có thể đứng yên. Runtime có thể đánh dấu partition idle hoặc phát watermark theo processing time, nhưng khi partition quay lại với event cũ, event đó có thể bị xem là late.

Với nhiều partition, watermark tổng hợp thường là giá trị nhỏ nhất của các partition còn active:

\\[
W_{global}=min(W_1,W_2,\\ldots,W_n).
\\]

Partition chậm nhất có thể giữ watermark toàn cục đứng yên. Loại partition idle khỏi phép tính giúp tiến độ tiếp tục nhưng làm tăng khả năng event cũ của partition đó đến sau watermark mới.

## 6. Allowed lateness và late-event policy

Allowed lateness quy định khoảng thời gian hệ thống tiếp tục giữ state và chấp nhận event trễ sau khi window đã tới hạn phát kết quả. Ví dụ window [10:00,10:05) đã phát kết quả khi watermark vượt 10:05; event 10:04:30 tới lúc 10:06 có thể cập nhật kết quả nếu allowed lateness còn hiệu lực.

| Chính sách | Hành vi |
|---|---|
| Drop | Bỏ event trễ |
| Side output / dead-letter | Tách event trễ sang luồng riêng để audit hoặc xử lý bù |
| Update / retraction | Cập nhật kết quả window đã phát nếu sink hỗ trợ |
| Recompute | Tính lại window hoặc partition bị ảnh hưởng |
| Accept within lateness | Giữ state thêm một khoảng để nhận event trễ |

Allowed lateness không giống reorder buffer. Reorder buffer giữ event trước khi phát theo thứ tự; allowed lateness nói về việc chấp nhận dữ liệu sau khi window đã đến hạn. Sink chỉ append cần version/key hoặc correction event để consumer hiểu kết quả cập nhật.

## 7. Window và event time

| Loại window | Cách nhóm | Tác động của event đến trễ |
|---|---|---|
| Tumbling | Các khoảng cố định, không chồng lấp | Có thể cập nhật window cũ nếu state còn được giữ |
| Sliding | Các khoảng trượt, có thể chồng lấp | Một event có thể ảnh hưởng nhiều window |
| Session | Nhóm hoạt động theo khoảng im lặng | Event trễ có thể nối hai session hoặc mở rộng session cũ |

Với window 5 phút dùng khoảng nửa mở, event time 10:04:59 thuộc [10:00,10:05), còn 10:05:00 thuộc [10:05,10:10). Quy tắc biên phải được định nghĩa thống nhất. Với session gap 5 phút, event 10:04 đến trễ có thể nối event 10:00 và 10:09 thành một session tùy semantics của runtime.

## 8. Reorder buffer

Nếu downstream cần nhận event theo event time, có thể dùng priority queue theo timestamp. Khi watermark tiến, phát các event có timestamp không vượt watermark. Reorder buffer tạo một khoảng chờ có chủ đích; nó không thể bảo đảm thứ tự hoàn hảo cho stream vô hạn nếu không có giới hạn độ trễ hoặc tín hiệu kết thúc.

### 8.1. Java 17: reorder buffer theo watermark

Ví dụ sau giả định một nguồn có giới hạn out-of-orderness cố định. Event được xếp theo event time, source ID và sequence để tạo thứ tự ổn định khi timestamp trùng.

```java
import java.util.Comparator;
import java.util.PriorityQueue;
import java.util.Queue;
import java.util.function.Consumer;

public final class EventTimeReorderBuffer {
    public record Event(long eventTimeMillis, String sourceId,
                        long sequence, String payload) {}

    private static final Comparator<Event> ORDER =
            Comparator.comparingLong(Event::eventTimeMillis)
                    .thenComparing(Event::sourceId)
                    .thenComparingLong(Event::sequence);

    private final long allowedOutOfOrdernessMillis;
    private final Queue<Event> pending = new PriorityQueue<>(ORDER);
    private final Consumer<Event> onTime;
    private final Consumer<Event> onLate;
    private long maxSeenEventTime = Long.MIN_VALUE;
    private long watermark = Long.MIN_VALUE;

    public EventTimeReorderBuffer(long allowedOutOfOrdernessMillis,
            Consumer<Event> onTime, Consumer<Event> onLate) {
        if (allowedOutOfOrdernessMillis < 0) {
            throw new IllegalArgumentException("lateness must be non-negative");
        }
        this.allowedOutOfOrdernessMillis = allowedOutOfOrdernessMillis;
        this.onTime = onTime;
        this.onLate = onLate;
    }

    public void onEvent(Event event) {
        // Chính sách ví dụ: timestamp <= watermark được xem là late.
        if (event.eventTimeMillis() <= watermark) {
            onLate.accept(event);
            return;
        }
        pending.add(event);
        maxSeenEventTime = Math.max(maxSeenEventTime, event.eventTimeMillis());
        long candidate = maxSeenEventTime - allowedOutOfOrdernessMillis;
        watermark = Math.max(watermark, candidate);
        emitThroughWatermark();
    }

    private void emitThroughWatermark() {
        while (!pending.isEmpty()
                && pending.peek().eventTimeMillis() <= watermark) {
            onTime.accept(pending.remove());
        }
    }

    public void onComplete() {
        while (!pending.isEmpty()) {
            onTime.accept(pending.remove());
        }
        watermark = Long.MAX_VALUE;
    }

    public long currentWatermark() {
        return watermark;
    }
}
```

Ví dụ sử dụng:

```java
public class ReorderBufferDemo {
    public static void main(String[] args) {
        var buffer = new EventTimeReorderBuffer(
                3_000,
                event -> System.out.println("ON_TIME " + event),
                event -> System.out.println("LATE " + event));

        buffer.onEvent(new EventTimeReorderBuffer.Event(
                10_000, "sensor-A", 1, "first"));
        buffer.onEvent(new EventTimeReorderBuffer.Event(
                8_000, "sensor-A", 2, "arrived within bound"));
        buffer.onEvent(new EventTimeReorderBuffer.Event(
                13_000, "sensor-A", 3, "advance watermark"));
        buffer.onEvent(new EventTimeReorderBuffer.Event(
                9_000, "sensor-A", 4, "older than watermark"));
        buffer.onComplete();
    }
}
```

Lưu hai lớp vào EventTimeReorderBuffer.java và ReorderBufferDemo.java trong cùng package, rồi biên dịch bằng JDK 17:

```bash
javac EventTimeReorderBuffer.java ReorderBufferDemo.java
java ReorderBufferDemo
```

Với allowedOutOfOrderness 3.000 ms, event 10.000 ms tạo watermark 7.000 ms nên chưa được phát. Event 8.000 ms được giữ. Khi event 13.000 ms tới, watermark tiến tới 10.000 ms và hai event 8.000, 10.000 ms được phát theo thứ tự. Event 9.000 ms tới sau watermark 10.000 ms nên được chuyển sang onLate. Khi nguồn hoàn tất, onComplete flush event 13.000 ms còn lại.

Đây là reorder buffer minh họa cho một nguồn, không phải watermark generator production. Nếu nguồn ngừng phát, watermark không tự tiến; event đang chờ có thể nằm trong queue tới khi có event mới hoặc end-of-input. Hệ thống thực tế cần periodic watermark/idle policy, giới hạn kích thước buffer, xử lý lỗi callback và quản lý nhiều partition. Quy tắc <= watermark là lựa chọn của ví dụ; runtime khác có thể định nghĩa biên late event khác.

## 9. Nhiều nguồn và watermark tổng hợp

Một operator có thể nhận event từ nhiều partition. Nếu chỉ dùng maxSeen toàn cục, partition nhanh có thể đẩy watermark vượt xa event của partition chậm, khiến dữ liệu hợp lệ từ partition chậm bị đánh dấu late.

| Partition | Max event time | Watermark cục bộ với độ trễ 5 giây |
|---|---|---|
| P1 | 10:10 | 10:05 |
| P2 | 10:04 | 09:59 |
| P3 | 10:08 | 10:03 |

Nếu cả ba partition active, watermark tổng hợp thường là 09:59. Nếu P2 idle và bị loại khỏi phép tính, watermark có thể tiến tới 10:03. Khi P2 quay lại, event cũ hơn watermark toàn cục phải đi qua late-event policy. Idle không phải end-of-input.

Watermark tổng hợp giả định timestamp giữa các nguồn cùng chuẩn và đủ đáng tin. Nếu P1 nhanh đồng hồ 2 phút còn P2 đúng giờ, watermark P1 có thể tiến quá sớm. Cần kiểm tra clock skew và giới hạn event time tương lai.

## 10. Join theo event time

Khi ghép hai stream, điều kiện khóa thường chưa đủ; hệ thống còn cần điều kiện thời gian. Ví dụ ghép OrderCreated và PaymentReceived nếu cùng orderId và payment xảy ra trong 30 phút sau khi tạo đơn:

\\[
match(o,p)\\iff o.orderId=p.orderId
\\land 0\\le p.eventTime-o.eventTime\\le30\\text{ phút}.
\\]

Nếu payment đến muộn theo processing time nhưng event time vẫn nằm trong khoảng hợp lệ, nó có thể được ghép nếu state của order còn được giữ. Nếu state đã bị dọn sau watermark/TTL, payment có thể trở thành unmatched hoặc late.

Join cần giữ một phía hoặc cả hai phía để chờ đối tác. Khi watermark tiến qua thời hạn khớp, runtime có thể chốt unmatched và dọn state. TTL theo processing time có thể xóa state sớm khi nguồn chậm; thời gian giữ state nên gắn với event time, watermark và chính sách lateness nếu nghiệp vụ cần bảo đảm theo event time.

## 11. Những giới hạn và lỗi thường gặp

| Lỗi | Hậu quả | Cách phòng tránh |
|---|---|---|
| Dùng processing time thay event time mà không nhận ra | Sự kiện bị xếp sai ngày/giờ nghiệp vụ | Chọn time semantics rõ ràng |
| Timestamp thiếu timezone | Các nguồn lệch nhiều giờ | Dùng UTC/offset tường minh |
| Nhầm giây với mili giây | Window và watermark sai nghiêm trọng | Chuẩn hóa đơn vị tại biên ingest |
| Tin watermark là bảo đảm tuyệt đối | Event hợp lệ đến muộn bị bỏ | Xác định lateness policy và correction |
| Dùng max timestamp toàn cục cho nhiều partition | Partition chậm bị đánh dấu late hàng loạt | Watermark theo partition rồi tổng hợp |
| Không xử lý partition idle | Watermark đứng yên, state không được dọn | Idle detection có kiểm soát |
| Watermark tiến do timestamp tương lai sai | Window đóng quá sớm | Validate timestamp và clock skew |
| Reorder buffer không có giới hạn | Bộ nhớ tăng khi event time không tiến | Capacity, timeout, spill và late policy |
| Chỉ sắp xếp theo timestamp | Kết quả không ổn định khi timestamp trùng | Tie-break bằng source/sequence |
| Dọn state quá sớm | Không ghép được event đến trễ hợp lệ | Đồng bộ TTL với watermark và allowed lateness |

Không có cách nào bảo đảm sắp xếp hoàn hảo cho một stream vô hạn với bộ nhớ hữu hạn nếu nguồn có thể phát event cũ tùy ý trong tương lai. Muốn kết thúc việc chờ, hệ thống phải có giả định về lateness, tín hiệu kết thúc hoặc chính sách chấp nhận kết quả tạm thời.

## 12. Kiểm thử và quan sát

Một bộ kiểm thử event-time nên bao gồm:

1. Đúng thứ tự: event đến theo event time; kết quả và watermark tiến đúng.
2. Đảo thứ tự trong giới hạn: event cũ tới trước khi watermark vượt timestamp của nó; event được sắp xếp đúng.
3. Late beyond bound: event tới sau watermark; đi đúng side output/drop/update policy.
4. Timestamp trùng: tie-breaker tạo thứ tự ổn định.
5. Timestamp tương lai bất thường: không đẩy watermark tiến ngoài giới hạn cho phép.
6. Clock skew: một partition nhanh/chậm đồng hồ không làm sai toàn bộ phép tính.
7. Partition idle: watermark được xử lý theo idle policy; khi partition quay lại, late event được quản lý.
8. End-of-input: reorder buffer flush dữ liệu còn lại.
9. Window correction: event trễ trong allowed lateness cập nhật đúng kết quả.
10. Late sau allowed lateness: được loại hoặc chuyển side output đúng hợp đồng.
11. Join: event đến lệch hai phía vẫn ghép được khi còn trong time range.
12. Restart/replay: watermark, offset và state được khôi phục nhất quán theo checkpoint.

Các metric hữu ích:

| Metric | Ý nghĩa |
|---|---|
| current_watermark | Mốc event time hiện tại của operator |
| watermark_lag | Chênh lệch giữa event time quan sát mới nhất và watermark |
| event_time_lag | Chênh lệch giữa processing/ingestion time và event time |
| late_event_count | Số event bị xem là late |
| late_event_age | Event đến trễ bao lâu so với watermark/window |
| reorder_buffer_depth | Số event đang chờ phát theo thứ tự |
| oldest_buffered_event_age | Tuổi event cũ nhất đang chờ |
| partition_watermark | Tiến độ của từng partition |
| idle_partition_count | Số partition đang bị đánh dấu idle |
| window_state_size | State đang giữ cho các window mở |

Chỉ theo dõi số late event là chưa đủ. Cần phân tích theo source/partition/device để tìm nguồn có clock skew hoặc mạng chậm, và theo dõi watermark lag để phát hiện operator không thể đóng window.

## 13. Bài tập tự thực hành

**Bài 1 — Phân biệt thời gian.** Một thiết bị tạo event lúc 10:00:00, gateway nhận lúc 10:00:03 và worker xử lý lúc 10:00:08. Hãy xác định event time, ingestion time và processing time. Nếu tính số phép đo theo phút xảy ra tại thiết bị, nên dùng mốc nào?

**Bài 2 — Tính watermark.** Giới hạn out-of-orderness là 4 giây. Max event time đã thấy lần lượt là 10:00:10, 10:00:15, 10:00:13 và 10:00:20. Tính watermark đơn điệu sau mỗi lần cập nhật.

**Bài 3 — Phân loại late event.** Watermark hiện tại là 10:00:16. Event có timestamp 10:00:14 tới. Với chính sách ví dụ coi eventTime <= watermark là late, event này đi đâu? Nếu allowed lateness của window còn hiệu lực, hệ thống có thể làm gì?

**Bài 4 — Watermark nhiều partition.** Ba partition có watermark lần lượt 10:10, 10:04 và 10:08. Nếu cả ba active, watermark tổng hợp là bao nhiêu? Nếu partition thứ hai được đánh dấu idle và bị loại khỏi phép tính, watermark có thể tiến tới mốc nào?

**Bài 5 — Buffer đầy.** Event đến 2.000 bản ghi/giây, consumer phát theo thứ tự được 1.500 bản ghi/giây. Reorder buffer có capacity 10.000, ban đầu rỗng. Nếu tốc độ không đổi, khoảng bao lâu buffer đầy? Nêu ít nhất hai cách xử lý.

**Bài 6 — Watermark và EOF.** Một partition không phát event trong 10 phút nhưng chưa gửi end-of-input. Có thể kết luận partition đã hoàn tất không? Watermark có thể bị ảnh hưởng thế nào?

**Bài 7 — Window và late event.** Window [10:00,10:05) đã phát kết quả khi watermark vượt 10:05. Một event 10:04:30 tới sau 30 giây. Hãy giải thích vai trò của allowed lateness và một cách phát correction.

### Gợi ý đáp án

- **Bài 1:** Event time 10:00:00, ingestion time 10:00:03, processing time 10:00:08. Tính phép đo theo thời điểm xảy ra tại thiết bị nên dùng event time.
- **Bài 2:** Watermark là maxSeen trừ 4 giây và không giảm: 10:00:06, 10:00:11, vẫn 10:00:11, rồi 10:00:16.
- **Bài 3:** Event 10:00:14 cũ hơn watermark 10:00:16 nên được phân loại late theo chính sách ví dụ. Nếu window còn trong allowed lateness, có thể cập nhật aggregate và phát bản correction/version mới.
- **Bài 4:** Khi cả ba active, watermark tổng hợp là min = 10:04. Nếu partition thứ hai được đánh dấu idle, min của hai partition còn active là 10:08.
- **Bài 5:** Chênh lệch là 500 bản ghi/giây; buffer đầy sau 10.000 / 500 = 20 giây. Có thể tăng năng lực consumer, điều tiết nguồn, spill, giới hạn lateness hoặc chuyển event quá trễ sang side output; capacity lớn hơn chỉ trì hoãn thời điểm đầy.
- **Bài 6:** Không. Im lặng chỉ cho biết partition có thể đang idle. Watermark tổng hợp có thể đứng yên nếu partition vẫn được tính là active; có thể dùng heartbeat/idle detection theo chính sách.
- **Bài 7:** Nếu allowed lateness còn hiệu lực, giữ state window và cập nhật kết quả. Sink có thể nhận correction với cùng window key và version hoặc một retract/update event. Nếu đã quá allowed lateness, event đi theo side output/drop policy.

## 14. Tổng kết

Timestamp xác định sự kiện thuộc thời điểm nào; event time, ingestion time và processing time trả lời các câu hỏi khác nhau. Do mạng, retry, partition và clock skew, thứ tự đến không nhất thiết trùng thứ tự event time. Watermark giúp runtime ước lượng tiến độ event time, bounded out-of-orderness xác định khoảng chờ để sắp xếp, còn allowed lateness quy định thời gian tiếp tục nhận event sau khi window đã đến hạn.

Trong **DATAFLOW_PROGRAMMING**, hãy chuẩn hóa timestamp và timezone ở biên nguồn, xác định phạm vi thứ tự cần bảo đảm, theo dõi watermark theo partition và thiết kế late-event policy rõ ràng. Reorder buffer cần có giới hạn; window và join phải giữ state đủ lâu để nhận dữ liệu hợp lệ nhưng không vô hạn. Watermark không phải EOF và cũng không phải bảo đảm tuyệt đối rằng không còn event cũ. Muốn hoàn tất xử lý đúng, hệ thống phải công bố giả định về lateness, cách sửa kết quả và hành vi khi dữ liệu đến muộn hơn giới hạn.
