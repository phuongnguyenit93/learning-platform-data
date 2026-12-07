# Điều kiện phát kết quả (trigger)

Trong xử lý dataflow theo thời gian, việc đưa một sự kiện vào window và việc phát kết quả của window là hai quyết định khác nhau. Window xác định sự kiện thuộc phạm vi dữ liệu nào; **trigger** xác định khi nào hệ thống phát kết quả từ dữ liệu đã thu thập trong phạm vi đó.

Một window có thể nhận dữ liệu trong nhiều phút nhưng chỉ phát một lần khi hoàn tất. Nó cũng có thể phát sớm sau một số lượng event, phát lại khi watermark tiến triển, rồi tiếp tục cập nhật nếu có event đến muộn. Vì vậy, trigger là cơ chế điều khiển thời điểm phát kết quả và số lần một window tạo output.

Bài học thuộc chương **Thời gian và cửa sổ** của module DATAFLOW_PROGRAMMING. Trọng tâm là phân biệt window, watermark và trigger; chọn điều kiện phát theo event time, processing time hoặc số lượng dữ liệu; quản lý các lần phát sớm/đúng hạn/muộn; và giữ cho state cùng output nhất quán khi trigger chạy nhiều lần.

## 1. Window xác định phạm vi, trigger xác định thời điểm phát

Giả sử hệ thống tổng hợp doanh thu theo từng khoảng 5 phút. Window 10:00–10:05 xác định những event có event time thuộc khoảng đó. Trigger quyết định khi nào phát tổng hiện tại.

~~~mermaid
flowchart LR
    E["Events"] --> W["Assign window<br/>10:00–10:05"]
    W --> S["Window state"]
    S --> T{"Trigger condition"}
    T -->|"Count / timer / watermark"| F["Fire pane"]
    F --> O["Output"]
    S --> S
~~~

Hai khái niệm không thay thế nhau:

- **Window assignment:** gán event vào một phạm vi dữ liệu, thường dựa trên event time, processing time hoặc session key.
- **Trigger:** quyết định thời điểm phát một pane (một phần kết quả của window).
- **Watermark:** tín hiệu tiến độ event time mà engine dùng để đánh giá mức độ hoàn tất của dữ liệu theo thời gian sự kiện.
- **Allowed lateness:** khoảng thời gian bổ sung mà window còn giữ state để tiếp nhận event đến muộn theo chính sách.

Watermark thường kích hoạt event-time trigger, nhưng watermark không phải trigger. Trigger là quy tắc; watermark là tín hiệu thời gian được quy tắc đó quan sát.

Một window có thể phát nhiều pane. Ví dụ, dashboard nhận tổng doanh thu tạm tính mỗi khi có thêm 100 event, sau đó nhận bản cập nhật khi watermark đi qua cuối window và một bản final khi hết allowed lateness.

## 2. Trigger firing và pane là gì?

Một lần trigger thỏa điều kiện và yêu cầu operator phát output được gọi là **firing**. Kết quả được phát trong lần đó thường được gọi là **pane**.

Một window có thể tạo:

- Pane sớm (early pane) trước khi window hoàn tất.
- Pane đúng hạn (on-time pane) khi event-time watermark đạt mốc cuối window.
- Pane muộn (late pane) khi event đến trễ làm state thay đổi sau on-time firing.
- Pane cuối (final pane) khi hệ thống đóng window theo chính sách finality.

~~~mermaid
flowchart TD
    A["Window mở, state tích lũy"] --> B["Early firing"]
    B --> C["Watermark qua window end"]
    C --> D["On-time firing"]
    D --> E["Event muộn trong allowed lateness"]
    E --> F["Late firing"]
    F --> G["Hết allowed lateness"]
    G --> H["Final firing / cleanup"]
~~~

Tên gọi và thứ tự chính xác phụ thuộc framework. Có engine không phát pane rỗng; có engine cho phép nhiều late firing; có engine dùng trigger mặc định chỉ phát ở watermark và không tạo early pane. Hãy hiểu đây là mô hình khái niệm, rồi đối chiếu API và semantics cụ thể của runtime.

Trigger không nhất thiết chỉ chạy một lần. Nếu điều kiện là “mỗi 100 event”, nó có thể fire nhiều lần trong cùng window. Nếu điều kiện là “watermark qua cuối window”, thường đó là một mốc on-time; late event có thể kích hoạt các lần phát tiếp theo nếu chính sách cho phép.

## 3. Các nhóm điều kiện phát thường gặp

| Nhóm trigger | Điều kiện | Trường hợp phù hợp |
|---|---|---|
| **Event-count trigger** | Đủ N event hoặc record | Phát theo batch nhỏ, giảm overhead |
| **Processing-time trigger** | Đến một thời điểm theo đồng hồ runtime | Cập nhật dashboard theo chu kỳ |
| **Event-time trigger** | Watermark đạt một mốc event time | Phát kết quả theo tiến độ dữ liệu |
| **Inactivity/session trigger** | Không có event trong một khoảng thời gian | Chốt phiên sau thời gian im lặng |
| **Punctuation/control trigger** | Nhận marker hoặc tín hiệu điều khiển | Nguồn báo kết thúc một đoạn dữ liệu |
| **Custom trigger** | Điều kiện kết hợp từ state, timer và dữ liệu | Quy tắc nghiệp vụ riêng |

Một trigger có thể được cấu hình để lặp lại, dừng sau lần fire đầu tiên, hoặc tiếp tục cho tới khi window bị đóng. Cần biết trạng thái trigger được reset như thế nào sau mỗi firing.

## 4. Event-count trigger: phát sau N phần tử

Count trigger phát khi window đã nhận đủ một số lượng phần tử kể từ lần reset gần nhất hoặc từ đầu window, tùy cấu hình.

Ví dụ N = 3:

~~~text
Event 1 -> chưa fire
Event 2 -> chưa fire
Event 3 -> fire pane
Event 4 -> chưa fire
Event 5 -> chưa fire
Event 6 -> fire pane
~~~

Ưu điểm:

- Tạo batch có kích thước tương đối ổn định.
- Giảm số lần ghi sink so với phát sau từng event.
- Không phụ thuộc tốc độ đồng hồ.
- Hữu ích khi downstream xử lý theo lô.

Hạn chế:

- Nếu event đến thưa, window có thể không bao giờ đủ N để fire.
- Nếu event đến dồn dập, count trigger có thể fire liên tục và tạo nhiều I/O.
- Count trigger không chứng minh window đã hoàn tất hoặc dữ liệu đã đầy đủ.
- Nếu trigger reset count sau mỗi lần fire, cần xác định state được giữ hay xóa để tránh mất phần tích lũy.

Count trigger thường được kết hợp với processing-time hoặc event-time trigger để bảo đảm dữ liệu thưa vẫn được phát theo một giới hạn thời gian.

## 5. Processing-time trigger: phát theo đồng hồ xử lý

Processing-time trigger dùng đồng hồ runtime. Ví dụ, phát snapshot mỗi 30 giây kể từ lúc window bắt đầu hoặc kể từ lần firing gần nhất.

~~~mermaid
sequenceDiagram
    participant S as Stream processor
    participant T as Processing-time timer
    participant O as Output
    S->>T: Register timer at 10:00:30
    T-->>S: Timer fires
    S->>O: Emit current pane
    S->>T: Register next timer at 10:01:00
    T-->>S: Timer fires
    S->>O: Emit next pane
~~~

Phù hợp khi mục tiêu là giữ dashboard cập nhật đều theo thời gian thực của hệ thống, kể cả lúc dữ liệu đến không đều.

Cần lưu ý:

- Processing time có thể bị ảnh hưởng bởi scheduler chậm, GC pause hoặc tải cao.
- Timer có thể fire muộn hơn thời điểm dự kiến; không nên xem thời điểm timer được lên lịch là SLA chính xác tuyệt đối.
- Processing-time trigger không biết event thuộc thời gian nghiệp vụ nào.
- Nếu một event đến muộn nhưng có event time thuộc window cũ, processing-time trigger có thể phát update cho window đó tại thời điểm hiện tại.
- Khi restore, timer cần được khôi phục hoặc đăng ký lại theo semantics của engine.

Nếu hệ thống cần báo cáo theo giờ sự kiện, không nên dùng processing-time trigger như bằng chứng rằng một window event-time đã đầy đủ.

## 6. Event-time trigger và watermark

Event-time trigger phát khi watermark đạt hoặc vượt một mốc thời gian. Với window có end time là 10:05, trigger on-time thường fire khi watermark tiến tới hoặc qua 10:05 theo quy ước của engine.

~~~text
windowEnd = 10:05
onTime condition: watermark >= windowEnd
~~~

Watermark biểu thị tiến độ event time mà runtime ước lượng. Nó không bảo đảm tuyệt đối rằng sẽ không còn event có timestamp trước 10:05. Event đến sau watermark có thể vẫn hợp lệ nếu window còn allowed lateness.

Ví dụ:

- Window 10:00–10:05.
- Watermark đi qua 10:05: on-time trigger fire.
- Event có event time 10:03 đến lúc watermark đang ở 10:06: event này đến muộn nhưng vẫn có thể được nhận.
- Allowed lateness là 2 phút.
- Khi watermark đạt 10:07, window có thể final và state được dọn theo chính sách.

Cần phân biệt mốc trigger với mốc cleanup. Một engine có thể phát on-time pane khi watermark qua window end, nhưng giữ state thêm trong allowed lateness để nhận late event.

## 7. Kết hợp early, on-time và late trigger

Một chính sách phổ biến cho dashboard là:

1. Phát early pane theo count hoặc processing-time để người dùng thấy tiến độ.
2. Phát on-time pane khi watermark qua cuối window.
3. Phát late pane khi event muộn cập nhật aggregate trong allowed lateness.
4. Finalize và dọn state khi watermark qua ngưỡng cuối cùng.

~~~mermaid
flowchart TD
    W["Window state"] --> E{"Early condition?"}
    E -->|Đủ count / timer| EP["Emit EARLY"]
    E -->|Chưa| WT{"Watermark >= window end?"}
    EP --> WT
    WT -->|Chưa| W
    WT -->|Rồi| OP["Emit ON_TIME"]
    OP --> L{"Có late event?"}
    L -->|Có, còn lateness| LP["Update state, emit LATE"]
    LP --> L
    L -->|Watermark qua end + lateness| F["FINAL / cleanup"]
~~~

Không nên mặc định mọi late event đều tạo một output ngay lập tức. Nếu late event đến dồn dập, có thể gom chúng bằng count hoặc processing-time trigger để giảm write amplification. Đổi lại, downstream sẽ thấy kết quả chậm hơn một chút.

Nếu window cần chốt chính xác theo event time, hãy định nghĩa rõ:
- Mốc on-time firing.
- Allowed lateness.
- Trigger cho late update.
- Hành vi với event đến sau finalization.
- Thời điểm cleanup state.

## 8. Trigger kết hợp và trigger lặp

Nhiều hệ thống cho phép ghép điều kiện trigger. Ví dụ:

- Fire khi đủ 100 event **hoặc** đã qua 10 giây.
- Fire khi đủ 100 event **và** watermark đã qua window end.
- Fire lần đầu khi có event, sau đó lặp mỗi 1 phút.
- Fire early nhiều lần, rồi dừng khi final.

Có thể mô tả bằng logic:

~~~text
fire when:
  countSinceLastFire >= 100
  OR processingTime >= nextTimer
~~~

Với điều kiện AND, cần chú ý cả hai điều kiện có thể không bao giờ đồng thời đúng. Ví dụ “đủ 100 event AND watermark qua window end” sẽ không fire nếu event thưa hoặc watermark không tiến triển.

Một trigger composite nên có:
- Quy tắc ưu tiên và kết hợp AND/OR.
- State riêng cho từng nhánh điều kiện.
- Quy tắc reset sau firing.
- Quy tắc dừng sau finalization.
- Hành vi khi một nhánh bị hủy hoặc timer bị thay thế.

Trigger lặp cần tránh đăng ký vô hạn timer hoặc để timer cũ còn hoạt động sau khi window đã final. Khi một window bị merge, chẳng hạn session window gộp hai session, state và timer của trigger cũng cần được hợp nhất theo semantics của engine.

## 9. Trigger firing không tự quyết định dữ liệu được phát là snapshot hay delta

Trigger chỉ quyết định **khi nào** phát. Nó không tự quyết định output đại diện cho toàn bộ state hay chỉ phần dữ liệu mới kể từ lần phát trước.

Có hai chế độ phổ biến:

### Accumulating mode

Mỗi pane chứa kết quả tích lũy từ đầu window đến thời điểm firing.

~~~text
v1: total = 150
v2: total = 220
v3: total = 250
~~~

Consumer thường phải upsert theo result key và version. Nếu consumer append rồi cộng cả ba snapshot, tổng sẽ sai thành 620.

### Discarding mode

Sau mỗi firing, phần dữ liệu đã phát được loại khỏi phần tích lũy tiếp theo; pane sau chỉ chứa phần mới kể từ lần fire trước (tùy operator/engine).

~~~text
pane1: delta = 150
pane2: delta = 70
pane3: delta = 30
~~~

Consumer có thể cộng các delta nếu hợp đồng xác nhận chúng không trùng và được giao đúng thứ tự.

Một số engine còn hỗ trợ retract hoặc changelog để thu hồi kết quả cũ khi late data làm thay đổi phép tính. Đây là semantics riêng của operator/sink; không phải trigger nào cũng tự sinh retract.

| Output mode | Nội dung mỗi pane | Cách consumer thường xử lý |
|---|---|---|
| Accumulating | Snapshot tích lũy | Upsert theo key/version |
| Discarding | Phần mới kể từ lần phát trước | Cộng delta đúng một lần |
| Retracting/changelog | Thay đổi thêm, sửa hoặc xóa | Áp dụng INSERT/UPDATE/DELETE/RETRACT |

Khi thiết kế trigger, phải chọn output mode đồng thời với sink contract. Một trigger fire đúng thời điểm vẫn có thể tạo kết quả sai nếu consumer hiểu nhầm snapshot thành delta.

## 10. Trigger, watermark, allowed lateness và cleanup

Bốn khái niệm này thường được cấu hình cùng nhau nhưng có vai trò khác nhau:

| Thành phần | Trả lời câu hỏi |
|---|---|
| Window | Event thuộc phạm vi dữ liệu nào? |
| Trigger | Khi nào phát pane từ state hiện tại? |
| Watermark | Runtime đã tiến tới đâu trên event-time timeline? |
| Allowed lateness | Sau on-time boundary còn giữ state bao lâu để nhận event muộn? |
| Cleanup/retention | Khi nào state và timer được giải phóng? |

Ví dụ window end 10:05, allowed lateness 2 phút:

~~~text
watermark >= 10:05 -> on-time trigger
watermark >= 10:07 -> finalization / cleanup eligible
~~~

Nếu trigger fire ở 10:05 nhưng state bị xóa ngay, event đến muộn lúc 10:06 không còn được áp dụng. Điều này mâu thuẫn với allowed lateness 2 phút. Vì vậy, trigger và lifecycle state phải được thiết kế đồng bộ.

Một event đến sau khi state đã cleanup có thể:
- Bị loại bỏ.
- Được đưa vào side output để xử lý riêng.
- Tạo correction/revision ở một pipeline khác.
- Làm phát sinh cảnh báo late-data.

Chọn một hành vi và ghi rõ trong hợp đồng dữ liệu.

## 11. Trigger cho global window và dữ liệu không có ranh giới tự nhiên

Global window gom dữ liệu vào một phạm vi không có end time tự nhiên. Do đó, event-time end-of-window trigger không thể tự fire như với fixed window.

Các lựa chọn thường gặp:
- Count trigger để phát sau mỗi N event.
- Processing-time trigger để phát theo chu kỳ.
- Punctuation/control marker từ nguồn để báo kết thúc một đoạn.
- Custom trigger dựa trên điều kiện nghiệp vụ.
- Kết hợp nhiều điều kiện và retention để giới hạn state.

Vì global window không tự đóng, phải có chính sách dọn state, snapshot và giới hạn dung lượng. Nếu chỉ phát snapshot định kỳ nhưng không reset hoặc compact state, state có thể tăng vô hạn. Nếu reset sau mỗi lần fire, phải chắc chắn output mode là delta và downstream xử lý đúng.

## 12. Trigger và session window

Session window được hình thành từ các event của cùng key trong một khoảng hoạt động; khoảng im lặng đủ dài có thể kết thúc session. Khi event mới đến, hai session có thể được gộp nếu khoảng cách giữa chúng thỏa điều kiện.

Điều này ảnh hưởng trigger:
- Timer inactivity của session có thể bị hủy hoặc dời khi event mới đến.
- Khi hai session merge, state và trigger state phải merge theo.
- On-time/finalization của session phụ thuộc semantics event-time và watermark của engine.
- Late event có thể nối lại session hoặc tạo correction nếu session đã chốt.

Không nên xem timer session như một trigger độc lập với window assignment. Window xác định session nào chứa event; trigger quyết định khi nào phát state của session hiện tại.

## 13. Trigger state và checkpoint/recovery

Trigger có thể giữ:
- Số event kể từ lần fire gần nhất.
- Thời điểm processing-time timer kế tiếp.
- Mốc event-time cần chờ.
- Cờ đã on-time fire hay chưa.
- Số late update hoặc trạng thái final.
- Metadata cho timer và composite condition.

Các dữ liệu này cần được checkpoint cùng window state. Nếu restore aggregate nhưng mất count/timer state, trigger có thể fire thiếu hoặc fire lặp. Nếu restore timer nhưng không restore cờ final, window đã đóng có thể phát thêm output không hợp lệ.

Sink cũng cần xử lý trường hợp firing đã ghi thành công nhưng checkpoint chưa commit, khiến sau restart pane được phát lại. Có thể dùng transaction, idempotent upsert theo key/version hoặc sequence để tránh side effect lặp.

## 14. Ví dụ Java 17: early, on-time, late và final trigger

Ví dụ dưới đây mô phỏng một window 10:00–10:05. Trigger phát early sau mỗi hai event, phát on-time khi watermark đạt window end, phát late update khi event muộn được nhận trong allowed lateness 2 phút, rồi phát final khi watermark đạt 10:07.

~~~java
import java.time.Duration;
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;

public class WindowTriggerDemo {
    record SaleEvent(String id, long amountMinor, Instant eventTime) {}

    record Pane(String kind, long totalMinor, long version) {}

    static final class WindowState {
        private final Instant windowEnd;
        private final Duration allowedLateness;

        private long totalMinor;
        private long version;
        private int eventsSinceEarly;
        private boolean onTimeFired;
        private boolean finalized;

        WindowState(Instant windowEnd, Duration allowedLateness) {
            this.windowEnd = windowEnd;
            this.allowedLateness = allowedLateness;
        }

        Pane onEvent(SaleEvent event) {
            if (finalized) {
                System.out.println("Late-after-final: " + event.id());
                return null;
            }

            totalMinor = Math.addExact(totalMinor, event.amountMinor());

            if (!onTimeFired) {
                eventsSinceEarly++;
                if (eventsSinceEarly >= 2) {
                    eventsSinceEarly = 0;
                    return emit("EARLY");
                }
                return null;
            }

            // Event đến sau on-time firing nhưng trước finalization.
            return emit("LATE");
        }

        List<Pane> onWatermark(Instant watermark) {
            List<Pane> panes = new ArrayList<>(2);
            if (!onTimeFired && !watermark.isBefore(windowEnd)) {
                onTimeFired = true;
                eventsSinceEarly = 0;
                panes.add(emit("ON_TIME"));
            }

            Instant finalAt = windowEnd.plus(allowedLateness);
            if (onTimeFired && !finalized
                    && !watermark.isBefore(finalAt)) {
                finalized = true;
                panes.add(emit("FINAL"));
            }

            return panes;
        }

        private Pane emit(String kind) {
            version++;
            return new Pane(kind, totalMinor, version);
        }
    }

    static void print(Pane pane) {
        if (pane != null) {
            System.out.println(pane.kind()
                    + " v" + pane.version()
                    + " total=" + pane.totalMinor());
        }
    }

    static void printAll(List<Pane> panes) {
        panes.forEach(WindowTriggerDemo::print);
    }

    public static void main(String[] args) {
        Instant windowEnd = Instant.parse("2026-12-06T03:05:00Z");
        WindowState window =
                new WindowState(windowEnd, Duration.ofMinutes(2));

        // Các event đã được assign vào cùng window 10:00–10:05.
        window.onEvent(new SaleEvent(
                "E1", 100, Instant.parse("2026-12-06T03:01:00Z")));
        print(window.onEvent(new SaleEvent(
                "E2", 50, Instant.parse("2026-12-06T03:02:00Z")));

        // Watermark qua window end: phát on-time pane.
        printAll(window.onWatermark(
                Instant.parse("2026-12-06T03:05:00Z")));

        // Event time 10:04 nhưng đến sau on-time firing.
        print(window.onEvent(new SaleEvent(
                "E3", 30, Instant.parse("2026-12-06T03:04:00Z")));

        // Watermark qua window end + 2 phút: chốt window.
        printAll(window.onWatermark(
                Instant.parse("2026-12-06T03:07:00Z")));
    }
}
~~~

Lưu thành **WindowTriggerDemo.java**, biên dịch bằng **javac WindowTriggerDemo.java** rồi chạy **java WindowTriggerDemo** (Java 17 trở lên). Output dự kiến:

~~~text
EARLY v1 total=150
ON_TIME v2 total=150
LATE v3 total=180
FINAL v4 total=180
~~~

**Cách đọc ví dụ:**

- E1 và E2 làm count trigger đạt 2, nên phát EARLY với tổng 150.
- Watermark đạt 10:05, nên phát ON_TIME với cùng tổng tích lũy 150.
- E3 có event time thuộc window cũ nhưng được nhận sau on-time firing; state còn mở trong allowed lateness nên tổng thành 180 và phát LATE.
- Watermark đạt 10:07, window được đánh dấu FINAL.

Ví dụ dùng accumulating output: mỗi pane chứa tổng từ đầu window. Consumer phải upsert theo window key và version; không cộng bốn snapshot với nhau.

**Giới hạn:** đây là mô phỏng một window và một watermark đơn giản, không phải trigger engine production. Code giả định event đã được assign vào đúng window; chưa kiểm tra duplicate ID, out-of-order watermark, nhiều partition, timer persistence, checkpoint hay sink transaction. Trong hệ thống thật, late event sau finalization cần được xử lý theo chính sách đã chọn thay vì chỉ in log.

## 15. Kiểm thử trigger

Trigger cần được kiểm thử bằng dữ liệu và thời gian có thể điều khiển, thay vì phụ thuộc đồng hồ thật.

Các tình huống quan trọng:

1. **Count boundary:** N-1 event chưa fire; event thứ N fire đúng một lần.
2. **Count reset:** sau firing, xác nhận bộ đếm được reset đúng và event tiếp theo thuộc pane nào.
3. **Sparse input:** count không đạt ngưỡng nhưng processing-time trigger vẫn phát nếu được cấu hình.
4. **Watermark boundary:** kiểm tra ngay trước, đúng tại và ngay sau window end.
5. **Late event:** event đến sau on-time nhưng trước finalization phải cập nhật đúng.
6. **After final:** event sau cleanup bị drop, side-output hoặc correction đúng hợp đồng.
7. **Composite trigger:** xác nhận AND/OR và reset state theo đúng logic.
8. **Timer cancellation:** timer cũ không fire sau khi window/session bị merge hoặc final.
9. **Checkpoint/restore:** count, timer và cờ on-time/final được khôi phục; không fire lặp ngoài hợp đồng.
10. **Sink semantics:** accumulating pane được upsert; discarding pane được cộng như delta; retract được áp dụng đúng.

Nên dùng virtual clock/test harness của framework nếu có. Test với timestamp cố định giúp tái lập chính xác các ranh giới và tránh flaky test do thời gian thực.

## 16. Các lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Coi watermark là trigger | Nhầm tín hiệu tiến độ với quy tắc phát | Mô tả trigger quan sát watermark ra sao |
| Coi on-time firing là final | Bỏ late event còn hợp lệ | Giữ state theo allowed lateness |
| Chỉ dùng count trigger | Dữ liệu thưa có thể không bao giờ phát | Kết hợp timer hoặc watermark |
| Dùng processing time để chốt event-time window | Event đến muộn bị phân loại sai | Dùng watermark và late policy |
| Trigger lặp nhưng không reset count/timer | Fire liên tục hoặc không fire nữa | Định nghĩa trigger state transition |
| Mỗi pane snapshot bị append như delta | Tổng downstream bị cộng trùng | Upsert theo key/version |
| Discarding pane bị coi là snapshot | Mất phần dữ liệu trước đó | Hợp đồng delta rõ ràng |
| Cleanup ngay sau on-time | Late event không được xử lý dù còn lateness | Tách on-time firing và cleanup threshold |
| Timer không được hủy khi session merge | Fire sai window hoặc phát trùng | Merge/cancel timer state |
| Không checkpoint trigger state | Restore fire thiếu hoặc lặp | Snapshot count, timer và firing flags |
| Trigger quá thường xuyên | Write amplification, tăng tải sink | Debounce, count/time batching |
| Global window không có cleanup | State tăng vô hạn | Trigger + retention + capacity policy |

## 17. Quy trình chọn trigger cho một window

Khi thiết kế trigger, hãy xác định:

1. **Mục tiêu output:** phản hồi nhanh, batch nhỏ, báo cáo đúng hạn hay kết quả final?
2. **Time domain:** event time, processing time hay control marker?
3. **Điều kiện fire:** count, timer, watermark, inactivity hay custom?
4. **Tần suất:** fire một lần, lặp theo chu kỳ hay theo ngưỡng?
5. **Trigger state:** counter/timer/flag nào cần lưu và reset?
6. **Late data:** on-time boundary và allowed lateness là gì?
7. **Output mode:** accumulating, discarding hay retract/changelog?
8. **Sink contract:** append, upsert theo key/version hay áp dụng delta?
9. **Cleanup:** khi nào state và timer được giải phóng?
10. **Recovery:** trigger state, watermark và sink progress được checkpoint thế nào?
11. **Capacity:** số pane, timer, state và write rate tối đa là bao nhiêu?
12. **Testing:** kiểm thử boundary, sparse input, late event, restore và duplicate firing ra sao?

Không có trigger tốt nhất cho mọi pipeline. Trigger phù hợp là trigger đáp ứng SLA độ trễ và độ đầy đủ, đồng thời có semantics output mà sink có thể xử lý chính xác.

## 18. Bài tập vận dụng

Một pipeline tính tổng doanh thu theo cửa hàng trong tumbling window 5 phút. Cấu hình:

- Window: 10:00–10:05.
- Early trigger: mỗi 2 event.
- On-time trigger: watermark đạt window end.
- Allowed lateness: 2 phút.
- Late trigger: phát ngay khi có event muộn được nhận.
- Output mode: accumulating.
- Sink: upsert theo window key và version.

Các event:

| Event | Event time | Thời điểm nhận | Amount |
|---|---|---|---:|
| E1 | 10:01 | 10:01 | 100 |
| E2 | 10:02 | 10:02 | 50 |
| E3 | 10:04 | 10:06 | 30 |
| E4 | 10:03 | 10:08 | 20 |

Giả sử watermark lần lượt đạt 10:05 sau E2 và 10:07 sau E3; trước khi E4 đến, window đã qua ngưỡng finalization 10:07.

**Câu hỏi:**

1. Trigger nào fire sau E2 và tổng được phát là bao nhiêu?
2. Khi watermark đạt 10:05, pane nào được phát?
3. E3 có được nhận vào window không? Tổng mới là bao nhiêu?
4. Khi watermark đạt 10:07, window chuyển trạng thái gì?
5. E4 đến sau finalization cần được xử lý theo chính sách nào?
6. Vì sao sink upsert theo key/version không được cộng các snapshot?
7. Nếu chỉ có count trigger mà không có timer/watermark trigger, dữ liệu thưa có rủi ro gì?

**Đáp án gợi ý:**

1. Early trigger fire sau E2 vì đủ 2 event; tổng tích lũy là 150.
2. On-time trigger fire khi watermark đạt window end 10:05; snapshot vẫn là 150.
3. Có. E3 có event time trong window và đến trước finalization; tổng mới là 180, phát late pane.
4. Window đủ điều kiện finalization và cleanup theo cấu hình allowed lateness.
5. E4 đến sau finalization; drop, side output hoặc correction/reconciliation tùy hợp đồng. Không tự mở lại state đã dọn nếu hệ thống không hỗ trợ.
6. Mỗi pane là snapshot tích lũy của cùng window; version mới thay thế version cũ, không phải delta độc lập.
7. Nếu không đủ số event, trigger có thể không fire; kết quả bị giữ lâu dù window đã có dữ liệu. Cần trigger theo thời gian hoặc watermark phù hợp.

### Ghi nhớ

**Window xác định dữ liệu thuộc phạm vi nào; trigger xác định khi nào phát kết quả từ phạm vi đó.** Count và processing-time trigger giúp phát sớm; event-time trigger dựa vào watermark để phát on-time; late trigger cho phép cập nhật trong allowed lateness. Trigger firing không tự làm window final và không quyết định snapshot hay delta. Hãy quản lý trigger state, timer, output mode, sink versioning và cleanup như một hợp đồng thống nhất để kết quả được phát đúng lúc và không bị nhân đôi.
