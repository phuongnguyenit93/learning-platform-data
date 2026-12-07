# Kết quả cuối cùng và kết quả được cập nhật liên tục

Trong xử lý dữ liệu, một phép tính có thể tạo ra kết quả sau khi đã đọc xong toàn bộ dữ liệu đầu vào, hoặc phát ra kết quả từng phần trong khi dữ liệu vẫn tiếp tục đến. Hai cách này tạo ra hai kiểu trải nghiệm khác nhau cho người dùng downstream:

- **Kết quả cuối cùng (final result):** kết quả được công bố khi phạm vi dữ liệu đã xử lý được xác định là hoàn tất theo hợp đồng.
- **Kết quả cập nhật liên tục (continuously updated result):** kết quả được phát hoặc ghi nhiều lần khi có dữ liệu mới, khi cửa sổ tiến triển hoặc khi dữ liệu đến muộn làm thay đổi kết quả trước đó.

Trong một pipeline dataflow, lựa chọn này ảnh hưởng đến độ trễ, tính đầy đủ, state, checkpoint, cách ghi sink và cách consumer hiểu dữ liệu. Kết quả được cập nhật liên tục có thể là **tạm thời**, nhưng cũng có thể được đánh dấu **final cho một phạm vi cụ thể**. Ngược lại, một batch job có thể ghi kết quả trung gian trong lúc chạy; vì vậy batch và stream không đồng nghĩa tuyệt đối với final và provisional.

Bài học thuộc chương **Lô và luồng** của module `DATAFLOW_PROGRAMMING`. Trọng tâm là xác định khi nào một kết quả đủ điều kiện được xem là cuối cùng, khi nào cần phát bản cập nhật, và làm sao để downstream xử lý các bản cập nhật mà không nhân đôi hoặc làm sai trạng thái.

## 1. Hai kiểu kết quả trong một phép tổng hợp

Giả sử hệ thống nhận các sự kiện bán hàng và tính tổng doanh thu theo cửa hàng.

Với batch, hệ thống có thể đọc một snapshot dữ liệu của ngày, tính xong tất cả partition rồi công bố báo cáo:

```mermaid
flowchart LR
    D["Dataset ngày D"] --> P["Batch processing"]
    P --> A["Aggregate theo cửa hàng"]
    A --> F["Final report"]
```

Với stream, sự kiện tiếp tục đến trong ngày. Hệ thống cập nhật tổng doanh thu khi nhận từng sự kiện hoặc khi đến một mốc thời gian:

```mermaid
flowchart LR
    S["Event stream"] --> V["Validate"]
    V --> U["Incremental aggregate"]
    U --> R["Updated result"]
    R --> C["Dashboard / downstream"]
```

Ví dụ dữ liệu đến:

| Thời điểm xử lý | Sự kiện | Tổng tạm tính |
|---|---|---:|
| 09:00:01 | Đơn hàng 100.000 VND | 100.000 |
| 09:00:04 | Đơn hàng 250.000 VND | 350.000 |
| 09:00:08 | Đơn hàng 50.000 VND | 400.000 |

Dashboard có thể hiển thị 100.000, sau đó 350.000, rồi 400.000. Mỗi giá trị là một phiên bản mới của kết quả. Nếu một đơn hàng có event time thuộc 09:00 nhưng đến muộn sau đó, tổng có thể phải được cập nhật lại.

**Finality luôn gắn với một phạm vi và một quy tắc.** “Tổng doanh thu cuối cùng” có thể nghĩa là tổng của một file đã nhập xong, một ngày đã đóng, một window đã qua watermark và allowed lateness, hoặc toàn bộ dữ liệu của một snapshot. Không thể tuyên bố “final” mà không nói rõ phạm vi đó.

## 2. Final result không đồng nghĩa với batch trong mọi trường hợp

Batch thường xử lý một tập dữ liệu có ranh giới xác định: file, partition, snapshot, ngày nghiệp vụ hoặc truy vấn hữu hạn. Khi tất cả phần dữ liệu thuộc phạm vi đã được xử lý và sink đã hoàn tất commit, hệ thống có thể công bố kết quả cuối cùng của lần chạy.

Tuy nhiên:

- Một batch job có thể ghi progress, partial output hoặc checkpoint trong khi chạy.
- Một stream processor có thể phát kết quả final cho từng window sau khi watermark vượt qua ranh giới và hết thời hạn nhận dữ liệu muộn.
- Một pipeline streaming có thể xử lý snapshot hữu hạn rồi kết thúc.
- Một báo cáo batch có thể được chạy lại khi dữ liệu lịch sử được sửa; kết quả “final” của lần chạy trước không nhất thiết bất biến mãi mãi.

Vì vậy, cần phân biệt **mô hình xử lý** với **trạng thái kết quả**:

| Khái niệm | Trả lời câu hỏi |
|---|---|
| Batch processing | Tập dữ liệu nào được xử lý trong một lần chạy hữu hạn? |
| Stream processing | Dữ liệu đến và được xử lý liên tục như thế nào? |
| Provisional result | Kết quả hiện tại có thể còn thay đổi không? |
| Final result | Phạm vi nào đã hoàn tất theo hợp đồng? |
| Snapshot | Kết quả phản ánh dữ liệu tại thời điểm/phiên bản nào? |

Một hệ thống có thể kết hợp cả hai: stream tạo cập nhật nhanh cho dashboard, sau đó batch reconciliation chạy trên dữ liệu đầy đủ để đối soát và phát bản kết quả đã xác nhận.

## 3. Kết quả tạm thời và kết quả cuối cùng khác nhau ở điều gì?

Một kết quả tạm thời (provisional/early result) hữu ích khi người dùng cần phản hồi nhanh, dù dữ liệu có thể còn đến. Một kết quả cuối cùng ưu tiên tính đầy đủ trong phạm vi đã xác định.

| Thuộc tính | Kết quả tạm thời | Kết quả cuối cùng |
|---|---|---|
| Thời điểm phát | Khi đủ điều kiện sớm hoặc có cập nhật mới | Khi đạt điều kiện hoàn tất |
| Độ trễ | Thường thấp | Có thể cao hơn do phải chờ |
| Tính đầy đủ | Có thể thiếu dữ liệu đến muộn | Đầy đủ theo chính sách và phạm vi đã định |
| Khả năng thay đổi | Có; cần version/update semantics | Không đổi trong phạm vi final đã công bố, trừ khi có quy trình correction riêng |
| Cách hiển thị | “Đang cập nhật”, “tạm tính” | “Đã chốt”, “final” |
| Consumer | Có thể phải xử lý upsert/retract | Có thể dùng làm đầu vào báo cáo hoặc quyết toán |

Ví dụ tổng số đơn hàng của ngày:

- 10:00: 500 đơn — provisional.
- 12:00: 1.200 đơn — provisional.
- 23:59: nguồn nghiệp vụ đóng ngày nhưng một số sự kiện còn trễ — chưa chắc đã final.
- Sau cutoff và allowed lateness: 1.480 đơn — final theo chính sách cửa sổ.
- Ngày hôm sau phát hiện dữ liệu nguồn bị sửa: cần correction hoặc một snapshot báo cáo mới.

Kết quả cuối cùng không có nghĩa “không bao giờ thay đổi trong lịch sử”. Nó có nghĩa **không còn thay đổi trong phạm vi và theo quy tắc finality đã công bố**. Nếu nghiệp vụ cho phép điều chỉnh sau chốt, correction phải là một sự kiện/phiên bản mới có thể truy vết.

## 4. Event time, processing time và thời điểm chốt kết quả

Trong stream processing, cần phân biệt:

- **Event time:** thời điểm sự kiện thực sự xảy ra theo dữ liệu nguồn.
- **Processing time:** thời điểm hệ thống xử lý sự kiện.
- **Ingestion time:** thời điểm hệ thống tiếp nhận sự kiện, nếu được ghi riêng.

Ví dụ một đơn hàng xảy ra lúc 10:02 nhưng mạng bị gián đoạn, đến 10:07 mới được nhận. Event time là 10:02; processing/ingestion time có thể là 10:07.

Nếu dashboard tổng hợp theo processing time, sự kiện được cộng vào khoảng thời gian 10:07. Nếu báo cáo nghiệp vụ tổng hợp theo event time, nó thuộc window 10:00–10:05 và có thể làm thay đổi kết quả của window đó sau khi đã phát bản tạm tính.

```mermaid
sequenceDiagram
    participant E as Event source
    participant P as Stream processor
    participant D as Dashboard
    E->>P: Event time 10:02, đến lúc 10:07
    Note over P: Window 10:00–10:05 đã phát provisional
    P->>D: Update window 10:00–10:05
    Note over D: Kết quả được điều chỉnh
```

Một báo cáo cần “ngày nghiệp vụ” thường nên dựa trên event time hoặc một timestamp nghiệp vụ có quy tắc timezone rõ ràng. Processing time hữu ích cho giám sát độ trễ và điều phối runtime, nhưng không nên âm thầm thay thế thời gian nghiệp vụ.

## 5. Window và watermark giúp xác định finality cho stream

Một nguồn stream có thể không bao giờ kết thúc. Do đó không có thời điểm tự nhiên để nói toàn bộ stream đã hoàn tất. Thay vào đó, hệ thống thường xác định phạm vi hữu hạn bằng **window**:

- Tumbling window: các khoảng không chồng lấn, ví dụ mỗi 5 phút.
- Sliding window: các khoảng trượt có thể chồng lấn.
- Session window: nhóm event theo khoảng im lặng hoặc hoạt động của một key.

**Watermark** là tín hiệu tiến độ event time mà engine sử dụng để ước lượng rằng phần lớn sự kiện trước một mốc thời gian đã đến. Watermark không phải bằng chứng tuyệt đối rằng sẽ không có event cũ hơn nào xuất hiện.

Ví dụ window 10:00–10:05, allowed lateness 2 phút:

```text
Window end             = 10:05
Allowed lateness       = 2 minutes
Finalization threshold = watermark passes 10:07
```

Khi watermark vượt ngưỡng theo ngữ nghĩa engine, state của window có thể được chốt và dọn. Event đến sau ngưỡng có thể bị bỏ, đưa vào side output hoặc xử lý bằng một chính sách correction khác. Chính sách phải được công bố rõ cho consumer.

### 5.1. Watermark không phải timer đơn giản

Watermark có thể được tính từ timestamp event, độ trễ cho phép, tốc độ nguồn, partition đang idle và chính sách của engine. Nếu một partition không phát dữ liệu, watermark tổng có thể bị giữ lại tùy cơ chế idle partition. Vì vậy, window có thể tồn tại lâu hơn dự kiến.

Khi thiết kế finality, cần biết:

- Watermark được tạo từ đâu.
- Có bao nhiêu độ trễ được cho phép.
- Partition idle được xử lý thế nào.
- Event đến sau finalization sẽ đi đâu.
- State được checkpoint và phục hồi ra sao.

## 6. Phát kết quả sớm, đúng hạn và kết quả cuối

Một window có thể phát nhiều lần:

1. **Early update:** phát kết quả trước khi watermark đến cuối window, để dashboard có dữ liệu nhanh.
2. **On-time update:** phát khi watermark đạt hoặc vượt cuối window theo trigger của engine.
3. **Late update:** cập nhật khi event đến muộn nhưng vẫn trong allowed lateness.
4. **Final result:** phát khi window đủ điều kiện đóng theo chính sách.

```mermaid
flowchart TD
    A["Window mở"] --> B["Event mới"]
    B --> C["Early update"]
    C --> D{"Watermark đã qua window end?"}
    D -->|Chưa| B
    D -->|Rồi, còn allowed lateness| E["On-time result"]
    E --> F["Nhận late events"]
    F --> G["Late update"]
    G --> H{"Hết allowed lateness?"}
    H -->|Chưa| F
    H -->|Rồi| I["Final result và dọn state"]
```

Không phải engine nào cũng dùng đúng tên hoặc thứ tự trigger như sơ đồ. Đây là mô hình khái niệm để phân biệt các loại cập nhật. Trong một hệ thống cụ thể, phải đối chiếu semantics của framework và sink.

### Ví dụ

Tổng doanh thu window 10:00–10:05:

| Phiên bản | Sự kiện đã tính | Tổng | Trạng thái |
|---|---|---:|---|
| v1 | 10:01 = 100; 10:03 = 50 | 150 | Early |
| v2 | Thêm 10:04 = 70 | 220 | On-time |
| v3 | Thêm event đến muộn có event time 10:02 = 30 | 250 | Late update |
| v4 | Hết allowed lateness | 250 | Final |

Downstream cần biết v2 và v3 thay thế hoặc điều chỉnh v1, không được cộng tất cả các giá trị 150 + 220 + 250 thành 620.

## 7. Cách biểu diễn bản cập nhật: append, upsert và retract

Khi kết quả thay đổi, sink cần biết bản cập nhật có ý nghĩa gì.

### 7.1. Append-only

Mỗi message là một sự kiện mới, không sửa message cũ. Phù hợp khi downstream có thể tự dựng trạng thái từ lịch sử hoặc khi mỗi output là một fact độc lập.

Ví dụ:

```text
WindowOpened(window=10:00-10:05)
RevenueUpdate(version=1, total=150)
RevenueUpdate(version=2, total=220)
RevenueUpdate(version=3, total=250)
WindowFinal(version=4, total=250)
```

Consumer phải biết các update là phiên bản của cùng một kết quả, không phải các khoản doanh thu độc lập để cộng lại.

### 7.2. Upsert theo khóa

Mỗi kết quả có khóa ổn định, ví dụ `(storeId, windowStart, windowEnd)`. Bản cập nhật mới ghi đè giá trị hiện tại của khóa đó:

```json
{
  "storeId": "STORE-7",
  "windowStart": "10:00",
  "windowEnd": "10:05",
  "total": 250,
  "version": 3,
  "final": false
}
```

Khi final, cùng key có thể được upsert với `final=true`. Cần version hoặc sequence để sink bỏ qua update cũ đến muộn sau update mới.

### 7.3. Retract và correction

Một số phép tính phức tạp không thể chỉ thay tổng hiện tại. Hệ thống có thể phát một thay đổi âm để thu hồi kết quả cũ rồi phát kết quả mới:

```text
retract(key, oldValue)
insert(key, newValue)
```

Ví dụ một join phát cặp A-B, sau đó event đến muộn làm cặp ghép thay đổi. Sink phải áp dụng retract của kết quả cũ và insert kết quả mới. Đây là change log (changelog) với các loại record như INSERT, UPDATE, DELETE hoặc RETRACT tùy framework.

| Chế độ | Ý nghĩa | Yêu cầu phía nhận |
|---|---|---|
| Append | Chỉ thêm event mới | Tự dựng state hoặc xử lý từng event |
| Upsert | Giá trị mới thay thế giá trị theo key | Lưu theo key, xử lý version |
| Retract | Thu hồi kết quả cũ | Áp dụng thay đổi âm/xóa và thêm giá trị mới |
| Snapshot | Gửi toàn bộ trạng thái tại một thời điểm | Xác định snapshot ID và phạm vi |

Không được trộn các chế độ này mà không có hợp đồng. Nếu consumer coi update upsert là event append, số liệu sẽ bị cộng trùng.

## 8. Aggregate liên tục cần giữ state gì?

Để phát kết quả liên tục, operator thường duy trì state trung gian. State tối thiểu phụ thuộc vào phép tính:

| Phép tính | State thường cần giữ | Có thể cập nhật tăng dần? |
|---|---|---|
| Count | Số lượng hiện tại | Có |
| Sum | Tổng hiện tại | Có |
| Average | Sum và count | Có |
| Min/Max | Giá trị cực trị và cấu trúc hỗ trợ khi xóa | Có; phức tạp hơn khi cần retract |
| Distinct count | Tập khóa hoặc cấu trúc xác suất | Có; cần quản lý cardinality |
| Join | Event đang chờ đối tác theo key/window | Có; state có thể lớn |
| Median/percentile | Cấu trúc thống kê hoặc sketch | Có; phụ thuộc thuật toán và yêu cầu chính xác |

Ví dụ trung bình không nên chỉ lưu giá trị trung bình hiện tại rồi cộng với event mới theo cách tùy tiện. Cần lưu tổng và số lượng:

```text
newSum   = oldSum + value
newCount = oldCount + 1
average  = newSum / newCount
```

Nếu có correction làm loại bỏ một event, phải trừ giá trị và giảm count. Với min/max, nếu event đang là cực trị bị retract, cần biết giá trị tiếp theo; chỉ lưu một con số min hiện tại là không đủ.

State có thể được chia theo key và window. Cần giới hạn số key, thời gian retention, allowed lateness, kích thước state và cách checkpoint. Nếu window không bao giờ đóng hoặc cardinality tăng vô hạn, state có thể tăng đến cạn bộ nhớ.

## 9. Snapshot, checkpoint và khôi phục kết quả

**Snapshot** là ảnh chụp trạng thái/kết quả tại một thời điểm hoặc một phiên bản dữ liệu. **Checkpoint** là cơ chế lưu tiến độ và state xử lý để có thể khôi phục sau lỗi. Chúng có thể liên quan nhưng không đồng nghĩa.

Một hệ thống streaming có thể checkpoint:

- Offset hoặc sequence đã đọc từ nguồn.
- State của aggregate/window/join.
- Watermark và timer liên quan.
- Tiến độ sink hoặc transaction metadata, nếu framework hỗ trợ.

Khi restart, hệ thống cần khôi phục state và vị trí đọc nhất quán. Nếu restore state cũ nhưng đọc lại input từ vị trí mới hơn, dữ liệu có thể bị thiếu; nếu restore state mới nhưng đọc lại input cũ, dữ liệu có thể bị tính hai lần.

Một batch reconciliation có thể tạo snapshot cuối cùng của dữ liệu lịch sử. Snapshot nên có ID hoặc timestamp, phạm vi partition, cutoff và phiên bản logic để có thể truy vết báo cáo được tạo từ đâu.

**Checkpoint không tự bảo đảm exactly-once ở mọi sink.** Nếu ghi database hoặc gọi API ngoài không tham gia cơ chế transaction phù hợp, vẫn có thể xuất hiện side effect lặp khi phục hồi. Cần idempotency key, upsert theo khóa, transaction hoặc giao thức commit tương ứng.

## 10. Thiết kế hợp đồng cho kết quả liên tục

Một record kết quả nên cho biết ít nhất:

| Trường | Mục đích |
|---|---|
| `resultKey` | Khóa ổn định cho phạm vi kết quả |
| `windowStart/windowEnd` | Phạm vi thời gian, nếu là window |
| `value` | Giá trị aggregate hoặc trạng thái |
| `version/sequence` | Thứ tự phiên bản |
| `status` | EARLY, ON_TIME, LATE, FINAL hoặc trạng thái do hệ thống định nghĩa |
| `isFinal` | Kết quả đã đạt điều kiện finality chưa |
| `eventTimeCutoff` | Mốc event time đã được xét |
| `updatedAt` | Thời điểm cập nhật theo processing time |
| `correctionOf` | Tham chiếu phiên bản bị thay thế/điều chỉnh nếu cần |
| `schemaVersion` | Phiên bản schema |

Ví dụ:

```json
{
  "resultKey": "STORE-7|10:00|10:05",
  "windowStart": "2026-12-06T10:00:00+07:00",
  "windowEnd": "2026-12-06T10:05:00+07:00",
  "value": {
    "revenueMinor": 250000,
    "orderCount": 3
  },
  "version": 4,
  "status": "FINAL",
  "isFinal": true,
  "updatedAt": "2026-12-06T10:08:10+07:00",
  "schemaVersion": 1
}
```

Các trường trong ví dụ là một hợp đồng minh họa. Nếu sink sử dụng upsert, `resultKey` phải ổn định; nếu dùng append changelog, version/sequence phải đủ để dựng lại trạng thái và xử lý message đến sai thứ tự.

Không nên chỉ đặt tên topic là `final-results` rồi giả định mọi message đều final. Trạng thái final cần được thể hiện trong payload hoặc metadata có hợp đồng rõ.

## 11. Ví dụ Java 17: cập nhật kết quả theo sự kiện và chốt window

Ví dụ sau mô phỏng một window theo event time. Mỗi event làm tăng tổng và phát một phiên bản mới. Khi watermark vượt qua cuối window cộng allowed lateness, kết quả được đánh dấu final. Đây là mô phỏng logic; không phải implementation watermark của một stream-processing engine.

```java
import java.time.Instant;
import java.util.Comparator;
import java.util.List;

public class ContinuousResultDemo {
    record SaleEvent(String eventId, long amountMinor, Instant eventTime) {}

    record Result(
            String windowKey,
            long totalMinor,
            long version,
            boolean isFinal,
            Instant updatedAt) {}

    static final class WindowAggregate {
        private final String key;
        private final Instant end;
        private long total;
        private long version;
        private boolean finalized;

        WindowAggregate(String key, Instant end) {
            this.key = key;
            this.end = end;
        }

        Result add(SaleEvent event, Instant processingTime) {
            if (finalized) {
                throw new IllegalStateException("Window đã final");
            }
            total += event.amountMinor();
            version++;
            return snapshot(processingTime, false);
        }

        Result finalizeAt(Instant watermark, Instant processingTime,
                          long allowedLatenessSeconds) {
            Instant threshold = end.plusSeconds(allowedLatenessSeconds);
            if (watermark.isBefore(threshold)) {
                throw new IllegalStateException("Watermark chưa đủ điều kiện");
            }
            finalized = true;
            version++;
            return snapshot(processingTime, true);
        }

        private Result snapshot(Instant updatedAt, boolean isFinal) {
            return new Result(key, total, version, isFinal, updatedAt);
        }
    }

    public static void main(String[] args) {
        Instant windowEnd = Instant.parse("2026-12-06T03:05:00Z");
        WindowAggregate aggregate =
                new WindowAggregate("STORE-7|10:00|10:05", windowEnd);

        List<SaleEvent> events = List.of(
                new SaleEvent("EV-1", 100_000,
                        Instant.parse("2026-12-06T03:01:00Z")),
                new SaleEvent("EV-2", 70_000,
                        Instant.parse("2026-12-06T03:04:00Z")),
                new SaleEvent("EV-3", 30_000,
                        Instant.parse("2026-12-06T03:02:00Z"))
        );

        Instant processingTime = Instant.parse("2026-12-06T03:06:00Z");
        events.stream()
                .sorted(Comparator.comparing(SaleEvent::eventTime))
                .forEach(event -> {
                    Result update = aggregate.add(event, processingTime);
                    System.out.println("UPDATE v" + update.version()
                            + " total=" + update.totalMinor()
                            + " final=" + update.isFinal());
                });

        Instant watermark = Instant.parse("2026-12-06T03:08:00Z");
        Result finalResult = aggregate.finalizeAt(
                watermark, processingTime, 120);

        System.out.println("FINAL v" + finalResult.version()
                + " total=" + finalResult.totalMinor()
                + " final=" + finalResult.isFinal());
    }
}
```

Lưu thành `ContinuousResultDemo.java`, biên dịch bằng `javac ContinuousResultDemo.java` và chạy `java ContinuousResultDemo` (Java 17 trở lên). Kết quả:

```text
UPDATE v1 total=100000 final=false
UPDATE v2 total=130000 final=false
UPDATE v3 total=200000 final=false
FINAL v4 total=200000 final=true
```

**Những điểm ví dụ minh họa:**

- Mỗi event làm thay đổi state và tạo một snapshot kết quả có version tăng dần.
- Kết quả provisional có thể được consumer hiển thị ngay.
- Finalization kiểm tra watermark vượt qua window end cộng allowed lateness.
- Sau khi final, ví dụ từ chối event mới thuộc window đó. Hệ thống thật có thể thay vào đó đưa late event vào side output hoặc phát correction theo chính sách.

**Giới hạn của ví dụ:** nó không kiểm tra duplicate `eventId`, không có state store/checkpoint, không quản lý nhiều window, không mô phỏng watermark từ nhiều partition và không bảo đảm transaction với sink. Danh sách event được sắp theo event time chỉ để output dễ đọc; hệ thống streaming thực tế phải xử lý sự kiện đến sai thứ tự. Timestamp trong ví dụ dùng UTC (`Z`); khi hiển thị theo giờ địa phương, cần chuyển timezone rõ ràng.

## 12. Consumer phải xử lý update như thế nào?

Một dashboard hoặc service downstream cần biết nó nhận loại kết quả nào.

### Với upsert

- Dùng `resultKey` để xác định bản ghi hiện tại.
- Chỉ áp dụng version mới hơn version đã lưu.
- Nếu nhận lại cùng version, xử lý idempotent.
- Nếu nhận version cũ hơn, bỏ qua hoặc lưu audit theo chính sách.

### Với append changelog

- Dùng sequence/version để dựng trạng thái.
- Xử lý INSERT/UPDATE/DELETE/RETRACT đúng loại.
- Lưu offset/sequence đã áp dụng để phục hồi.
- Không cộng mọi snapshot như các delta độc lập.

### Với final result

- Chỉ đưa vào quy trình quyết toán hoặc báo cáo đã chốt khi `isFinal=true` theo hợp đồng.
- Ghi lại snapshot ID, cutoff và version logic.
- Nếu có correction sau chốt, phát một phiên bản điều chỉnh có audit trail.

Một consumer chỉ hỗ trợ append không thể tự động hiểu upsert/retract. Cần adapter chuyển đổi hoặc chọn sink có ngữ nghĩa phù hợp.

## 13. Độ trễ, độ đầy đủ và chi phí state

Việc phát sớm giúp giảm latency nhưng có thể tạo nhiều update và khiến downstream phải xử lý correction. Chờ lâu hơn giúp nhận được nhiều event muộn và giảm số lần sửa, nhưng kết quả đến chậm.

| Lựa chọn | Được lợi | Đánh đổi |
|---|---|---|
| Phát mỗi event | Cập nhật rất nhanh | Nhiều message, write amplification |
| Phát theo microbatch | Giảm overhead, có nhịp cập nhật | Trễ tối đa theo thời gian gom lô |
| Phát theo trigger/window | Dễ quản lý tần suất và finality | Cần state và watermark |
| Chỉ phát final | Consumer đơn giản, ít correction | Người dùng phải chờ |
| Early + late updates | Vừa nhanh vừa có thể sửa | Sink phải hỗ trợ version/retract |

State retention càng dài thì khả năng chấp nhận event muộn càng cao, nhưng memory/disk và chi phí checkpoint tăng. Cần cân bằng theo SLA và quy tắc nghiệp vụ, không chọn allowed lateness chỉ vì muốn giữ dữ liệu lâu nhất có thể.

Một pipeline thường có thể phát provisional cho dashboard, đồng thời lưu raw event bền vững để batch reconciliation tạo snapshot final. Cách này tách nhu cầu phản hồi nhanh khỏi yêu cầu đối soát chính xác.

## 14. Các lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Gọi mọi update là final | Consumer dùng số liệu chưa đầy đủ | Có status/finality rõ ràng |
| Cộng mọi snapshot update | Tổng bị cộng trùng | Upsert theo key hoặc xử lý changelog |
| Chỉ dùng processing time cho báo cáo event time | Sự kiện đến muộn vào sai kỳ | Quy định event time và timezone |
| Watermark được coi là bảo đảm không còn event muộn | Bỏ hoặc xử lý sai dữ liệu đến trễ | Allowed lateness và late-event policy |
| Không có version/sequence | Update cũ ghi đè update mới | Version tăng đơn điệu theo result key |
| State window không được dọn | Memory tăng theo thời gian | Watermark, TTL và state retention |
| Chỉ lưu average hiện tại | Không thể cập nhật đúng khi thêm/xóa event | Lưu sum/count hoặc state đủ để retract |
| Checkpoint không đồng bộ với sink | Mất hoặc lặp side effect khi restore | Transactional sink hoặc idempotency |
| Final result không có snapshot/cutoff | Không tái lập được báo cáo | Ghi snapshot ID, cutoff và logic version |
| Consumer không hỗ trợ retract | Kết quả sau correction sai | Chọn sink hỗ trợ changelog hoặc materialize lại |

## 15. Quy trình thiết kế kết quả cuối cùng và cập nhật liên tục

Trước khi công bố một phép tính trong dataflow, hãy xác định:

1. **Phạm vi kết quả:** toàn bộ dataset, một partition, một key, một session hay một window?
2. **Nguồn có kết thúc không?** Nếu không, điều kiện nào tạo ra phạm vi hữu hạn?
3. **Thời gian nào có ý nghĩa?** Event time, processing time hay cutoff nghiệp vụ?
4. **Khi nào phát update?** Mỗi event, theo batch, timer, watermark hay trigger?
5. **Điều kiện finality là gì?** Nguồn complete, snapshot commit, watermark + allowed lateness hay đối soát?
6. **Late event được xử lý thế nào?** Bỏ, side output, update, retract hay correction sau final?
7. **Output semantics là gì?** Append, upsert, retract hay snapshot?
8. **Version và idempotency ra sao?** Làm thế nào để nhận update lặp hoặc đến sai thứ tự?
9. **State được giữ và khôi phục thế nào?** TTL, checkpoint, snapshot, retention và partition.
10. **Consumer được phép làm gì?** Hiển thị provisional, tính tiếp hay chỉ dùng final cho quyết toán?

Một hợp đồng tốt mô tả cả **giá trị** và **trạng thái của giá trị**. Consumer cần biết kết quả thuộc phạm vi nào, phiên bản nào và đã final chưa.

## 16. Bài tập vận dụng

Một hệ thống tính số đơn hàng theo cửa hàng trong window event time 10 phút. Nguồn có thể gửi event trễ tối đa 3 phút theo chính sách hiện tại. Dashboard cần cập nhật mỗi khi có dữ liệu mới; báo cáo đối soát chỉ dùng kết quả cuối cùng.

Các event đến:

| Event | Event time | Processing time | Cửa hàng | Giá trị |
|---|---|---|---|---:|
| E1 | 10:01 | 10:01 | S1 | 100 |
| E2 | 10:04 | 10:04 | S1 | 50 |
| E3 | 10:02 | 10:12 | S1 | 30 |
| E4 | 10:11 | 10:11 | S1 | 70 |

**Câu hỏi:**

1. E3 thuộc window nào nếu window tumbling là 10:00–10:10?
2. Nếu dashboard đã hiển thị tổng 150 trước khi E3 đến, kết quả cần thay đổi ra sao?
3. Vì sao không được cộng snapshot 150 và snapshot mới 180 thành 330?
4. Nếu allowed lateness là 3 phút, điều kiện finality của window 10:00–10:10 cần dựa vào gì?
5. E4 thuộc window nào?
6. Sink nên dùng append, upsert hay retract nếu dashboard chỉ cần giá trị hiện tại theo cửa hàng/window?
7. Báo cáo đối soát cần lưu metadata gì để tái lập kết quả?

**Đáp án gợi ý:**

1. E3 có event time 10:02 nên thuộc window 10:00–10:10, dù processing time là 10:12.
2. Tổng được cập nhật từ 150 lên 180 (theo dữ liệu minh họa và giả định E1/E2/E3 đều hợp lệ).
3. Vì 150 và 180 là hai snapshot của cùng một result key; snapshot mới thay thế snapshot cũ, không phải delta.
4. Dựa trên watermark vượt qua window end cộng allowed lateness theo semantics của engine. Mốc processing time 10:13 không tự chứng minh watermark đã vượt ngưỡng.
5. E4 có event time 10:11 nên thuộc window 10:10–10:20.
6. Upsert theo khóa `(storeId, windowStart, windowEnd)` kèm version/finality là phù hợp nếu dashboard chỉ cần trạng thái hiện tại. Nếu cần lịch sử mọi thay đổi, dùng append changelog.
7. Snapshot ID, window/cutoff, watermark/finality policy, schema version, logic version và nguồn/partition progress.

### Ghi nhớ

**Kết quả cuối cùng và kết quả cập nhật liên tục khác nhau ở điều kiện hoàn tất và hợp đồng thay đổi.** Với batch hoặc snapshot hữu hạn, kết quả có thể final khi toàn bộ phạm vi đã được xử lý và commit. Với stream không giới hạn, cần xác định phạm vi như window, dùng event time/watermark/allowed lateness để chốt, đồng thời mô tả update bằng append, upsert hoặc retract. Version, idempotency, state retention và checkpoint giúp downstream tiếp nhận cập nhật đúng mà không cộng trùng hoặc bỏ sót correction.
