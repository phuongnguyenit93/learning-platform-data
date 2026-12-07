# Watermark và giả thiết về tiến độ của dữ liệu

Trong một pipeline xử lý sự kiện, thứ tự dữ liệu đến không nhất thiết trùng với thứ tự sự kiện xảy ra. Một giao dịch có thể xảy ra lúc 10:00:02 nhưng đến hệ thống lúc 10:00:08 vì mạng chậm, retry hoặc một partition bị nghẽn. Nếu hệ thống chỉ dùng thời điểm nhận dữ liệu để đóng cửa sổ, tổng hợp theo thời gian có thể sai với ý nghĩa nghiệp vụ.

**Watermark** là tín hiệu tiến độ của event time. Nó cho downstream biết hệ thống tin rằng dữ liệu thuộc các mốc thời gian cũ hơn đã gần như được nhận đủ, để có thể kích hoạt cửa sổ, phát kết quả và dọn state. Watermark giúp xử lý dữ liệu đến không đúng thứ tự, nhưng nó dựa trên giả thiết về độ trễ và tiến độ của nguồn. Nó không phải bằng chứng tuyệt đối rằng sẽ không bao giờ có sự kiện cũ hơn xuất hiện.

Bài học thuộc chương **Thời gian và cửa sổ** của module **DATAFLOW_PROGRAMMING**, tập trung vào event time, watermark, dữ liệu đến muộn, nhiều partition, cửa sổ thời gian và cách vận hành pipeline phân tán.

## 1. Ba loại thời gian cần phân biệt

Một sự kiện có thể gắn với nhiều mốc thời gian:

| Loại thời gian | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Event time** | Thời điểm sự kiện thực sự xảy ra theo nghiệp vụ hoặc timestamp của nguồn | Giao dịch được tạo lúc 10:00:02 |
| **Ingestion time** | Thời điểm hệ thống tiếp nhận sự kiện vào pipeline | Broker nhận bản ghi lúc 10:00:05 |
| **Processing time** | Thời điểm một operator thực sự xử lý bản ghi | Worker xử lý bản ghi lúc 10:00:08 |

Ba mốc có thể khác nhau:

```text
Event xảy ra:       10:00:02
Broker nhận:        10:00:05
Worker xử lý:       10:00:08
```

Nếu mục tiêu là tính doanh thu theo phút giao dịch xảy ra, nên dùng event time. Nếu mục tiêu là đo tải của dịch vụ theo thời điểm máy xử lý, processing time có thể phù hợp hơn. Ingestion time hữu ích khi muốn quan sát độ trễ tiếp nhận của nền tảng.

Timestamp event time cần có nguồn gốc rõ ràng. Nếu lấy từ đồng hồ của thiết bị hoặc máy phát sự kiện, đồng hồ có thể lệch; nếu timestamp bị gán lại ở gateway, nó có thể phản ánh thời điểm tiếp nhận thay vì thời điểm nghiệp vụ. Đồng bộ đồng hồ giúp giảm sai lệch nhưng không loại bỏ hoàn toàn độ trễ mạng, retry hoặc sự kiện đến muộn.

## 2. Vì sao cần watermark?

Giả sử cần tính tổng giao dịch theo cửa sổ một phút:

```text
Window: [10:00:00, 10:01:00)

Event A: eventTime 10:00:10, arrives 10:00:11
Event B: eventTime 10:00:50, arrives 10:00:52
Event C: eventTime 10:00:35, arrives 10:01:08
```

Event C xảy ra trước khi cửa sổ kết thúc nhưng lại đến sau Event B. Nếu chỉ dựa trên thứ tự đến, hệ thống có thể đã phát kết quả cửa sổ trước khi nhận C. Watermark cung cấp một quy tắc để quyết định khi nào pipeline có thể coi event time đã tiến đủ xa để kích hoạt cửa sổ.

Không có watermark hoặc chính sách đóng cửa sổ phù hợp, hệ thống phải chọn giữa hai điều không mong muốn:

- Chờ vô thời hạn vì luôn có khả năng một sự kiện cũ hơn sẽ đến;
- Phát kết quả quá sớm và không có cách xử lý phần dữ liệu đến muộn.

Watermark cho phép hệ thống đưa ra quyết định có giới hạn dựa trên một giả thiết tiến độ được cấu hình và giám sát.

## 3. Watermark biểu thị điều gì?

Watermark thường được biểu diễn bằng một mốc event time W. Theo ngữ nghĩa phổ biến của các framework stream processing, khi downstream nhận watermark W, nó coi event time đã tiến tới W và **không kỳ vọng thêm sự kiện có timestamp nhỏ hơn hoặc bằng W**. Những cửa sổ có end time đã đi qua watermark có thể được kích hoạt.

Ví dụ:

```text
Current watermark = 10:01:00

Window [10:00:00, 10:01:00) -> đủ điều kiện trigger
Window [10:01:00, 10:02:00) -> chưa đủ điều kiện
```

Watermark là tín hiệu về **tiến độ event time**, không phải thời gian hiện tại trên đồng hồ máy. Một watermark 10:01:00 không có nghĩa đồng hồ hệ thống đang là 10:01:00; nó có nghĩa operator được phép tiến hành xử lý các mốc event time đã đi qua theo hợp đồng watermark.

### Watermark là một giả thiết có thể bị vi phạm

Nếu một sự kiện có timestamp 10:00:40 đến sau khi watermark đã vượt 10:01:00, sự kiện đó là **late event** theo ngữ nghĩa trên. Điều này có thể xảy ra do:

- Một partition hoặc producer bị chậm;
- Retry hoặc replay dữ liệu cũ;
- Mạng gián đoạn rồi gửi bù;
- Thiết bị offline và đồng bộ dữ liệu sau;
- Timestamp nguồn sai hoặc đồng hồ bị lệch;
- Một nguồn có độ trễ lớn hơn giới hạn đã cấu hình.

Vì vậy, watermark không bảo đảm dữ liệu cũ sẽ không bao giờ đến. Nó biểu diễn chính sách tiến độ mà hệ thống chấp nhận để cân bằng giữa kết quả sớm và khả năng nhận dữ liệu muộn.

### Watermark thường không giảm

Trong một luồng, watermark thường có tính đơn điệu: giá trị mới không nhỏ hơn giá trị trước đó. Nếu đã phát watermark 10:01:00, hệ thống không thể quay lại 10:00:30 để tuyên bố các cửa sổ cũ vẫn đang mở theo cùng hợp đồng.

Late event có thể được xử lý bằng cách cập nhật kết quả, phát output điều chỉnh hoặc chuyển sang luồng riêng. Nhưng việc đó không có nghĩa watermark bị lùi lại.

Chi tiết biên, ví dụ timestamp đúng bằng watermark được coi là late ở thời điểm nào, có thể phụ thuộc API và operator. Khi triển khai, cần đọc hợp đồng window/trigger của framework và kiểm thử giá trị đúng tại biên.

## 4. Tạo watermark từ giới hạn dữ liệu đến muộn

Một chiến lược phổ biến là **bounded out-of-orderness**: giả định sự kiện có thể đến lệch thứ tự tối đa một khoảng Δ.

Gọi:

- M: timestamp event time lớn nhất đã quan sát;
- Δ: độ trễ ngoài thứ tự tối đa mà hệ thống muốn cho phép;
- W: watermark được tạo.

Ước lượng đơn giản:

\[
W = M - \Delta
\]

Ví dụ, nếu timestamp lớn nhất đã thấy là 10:00:10 và cho phép lệch thứ tự 5 giây:

\[
W = 10{:}00{:}10 - 5s = 10{:}00{:}05
\]

Hệ thống giả định rằng sự kiện mới đến sau sẽ không có timestamp cũ hơn mốc 10:00:05. Nếu một sự kiện 10:00:03 xuất hiện sau đó, giả thiết đã bị vi phạm và sự kiện phải đi theo chính sách late-event.

### Vì sao dùng timestamp lớn nhất đã thấy?

Nếu dùng timestamp của sự kiện vừa đến gần nhất, một sự kiện cũ đến muộn có thể làm watermark lùi. Dùng giá trị lớn nhất đã quan sát giúp ước lượng tiến độ theo hướng đơn điệu. Khi phát watermark định kỳ, cần giữ:

\[
W_{\text{new}} = \max(W_{\text{previous}}, M-\Delta)
\]

Như vậy watermark không giảm khi dữ liệu đến không đúng thứ tự.

Vì ngữ nghĩa phổ biến coi timestamp nhỏ hơn hoặc bằng watermark là đã đi qua, một số generator trừ thêm một đơn vị độ phân giải thời gian (chẳng hạn 1 ms) khi tạo watermark từ M và Δ. Điều này giúp sự kiện đúng tại giới hạn out-of-order vẫn được xử lý trước khi watermark vượt qua nó. Cách xử lý biên khác nhau giữa framework và độ phân giải timestamp; hãy dùng đúng quy ước của runtime thay vì tự áp dụng phần trừ thêm một cách máy móc.

### Chọn Δ là một quyết định vận hành

- Δ nhỏ: watermark tiến nhanh, kết quả được phát sớm, state cửa sổ được giữ ngắn hơn; đổi lại có nhiều late event hơn nếu nguồn thực tế chậm.
- Δ lớn: có thêm thời gian cho dữ liệu đến muộn, giảm số late event; đổi lại cửa sổ đóng chậm, state tồn tại lâu hơn và latency tăng.

Không nên chọn Δ chỉ theo một sự kiện chậm nhất từng quan sát. Hãy dùng phân bố độ trễ thực tế, yêu cầu nghiệp vụ, dung lượng state và khả năng cập nhật kết quả sau khi phát.

### Periodic và punctuated watermark

Hai cách phát watermark thường gặp:

| Cách phát | Cơ chế | Điểm cần cân nhắc |
| --- | --- | --- |
| **Periodic** | Runtime hoặc source phát watermark theo chu kỳ thời gian | Dễ triển khai; tiến độ cập nhật có độ trễ tối đa phụ thuộc chu kỳ phát |
| **Punctuated** | Một bản ghi hoặc marker đặc biệt kích hoạt watermark | Có thể phản ánh tín hiệu tiến độ từ nguồn; producer phải phát marker đúng hợp đồng |

Periodic watermark không có nghĩa cứ mỗi giây watermark tự tăng một giây. Nếu nguồn không có dữ liệu mới, generator dựa trên max timestamp đã thấy có thể không tiến thêm. Muốn tiến watermark khi không có dữ liệu cần một cam kết riêng từ nguồn, heartbeat hoặc chính sách idleness có cơ sở.

## 5. Ví dụ tính watermark

Giả sử source nhận các event theo thứ tự đến như sau, với Δ=5 giây:

| Thứ tự đến | Event time | Max đã thấy M | Watermark ước lượng M-Δ |
| ---: | --- | --- | --- |
| 1 | 10:00:10 | 10:00:10 | 10:00:05 |
| 2 | 10:00:14 | 10:00:14 | 10:00:09 |
| 3 | 10:00:12 | 10:00:14 | 10:00:09 |
| 4 | 10:00:20 | 10:00:20 | 10:00:15 |
| 5 | 10:00:08 | 10:00:20 | 10:00:15 |

Ở bước 3, event time 10:00:12 đến sau 10:00:14 nhưng vẫn nằm trong khoảng out-of-order cho phép. Ở bước 5, event time 10:00:08 đến sau khi watermark đã tiến tới 10:00:15; đây là sự kiện đến muộn so với watermark.

Lưu ý: bảng là minh họa theo công thức. Generator thực tế thường phát watermark định kỳ, không nhất thiết phát một watermark mới ngay sau từng event.

## 6. Watermark khi có nhiều partition

Trong hệ thống phân tán, dữ liệu thường được chia thành nhiều partition. Mỗi partition có thể nhận sự kiện với tốc độ khác nhau và có watermark tiến độ riêng.

Giả sử ba partition có watermark:

| Partition | Watermark |
| --- | --- |
| P0 | 10:05:00 |
| P1 | 10:04:30 |
| P2 | 10:03:50 |

Watermark downstream thường được tính bằng **giá trị nhỏ nhất của các partition đang hoạt động**:

\[
W_{\text{downstream}} = \min(W_0,W_1,\ldots,W_n)
\]

Trong ví dụ, watermark downstream là 10:03:50. P2 chậm nhất nên nó quyết định mức tiến độ an toàn chung. Nếu dùng watermark lớn nhất, downstream có thể đóng cửa sổ trong khi một partition khác vẫn còn sự kiện thuộc cửa sổ đó.

### Vì sao một partition chậm có thể giữ cả pipeline?

Nếu P2 không có dữ liệu mới, watermark của nó có thể đứng yên. Khi downstream lấy minimum, các partition nhanh hơn không thể tự đẩy watermark chung tiến lên. Đây là hành vi có chủ đích để tránh tuyên bố tiến độ vượt quá một input còn hoạt động.

Một số runtime hỗ trợ **idle source/partition detection**. Khi partition được xác định là idle, runtime tạm loại watermark của nó khỏi phép tính minimum:

```text
Active partitions:
P0 = 10:05:00
P1 = 10:04:30
P2 = idle

Downstream watermark = min(P0, P1) = 10:04:30
```

Idleness phải dựa trên timeout/heartbeat hoặc tín hiệu nguồn đáng tin cậy. Nếu đánh dấu idle quá sớm, partition có thể quay lại với event time cũ hơn watermark chung; các sự kiện đó sẽ là late event. Nếu không đánh dấu idle, một partition thực sự ngừng phát có thể giữ watermark và state của các cửa sổ mãi không được dọn.

### Partition hoạt động trở lại

Khi partition idle phát dữ liệu trở lại, cần có chính sách rõ:

- Tiếp tục theo watermark toàn cục hiện tại và xử lý sự kiện cũ như late event;
- Cho phép cập nhật kết quả trong allowed lateness;
- Chuyển phần quá muộn sang side output hoặc lưu để reconciliation;
- Nếu có thể, yêu cầu source phát watermark/heartbeat để tái gia nhập theo hợp đồng tiến độ.

Không nên tự động lùi watermark chung khi partition hoạt động lại, vì các operator phía sau có thể đã đóng cửa sổ và dọn state.

## 7. Watermark khi một operator có nhiều input

Một operator có thể nhận dữ liệu từ nhiều upstream input. Ví dụ, một join kết hợp stream giao dịch và stream tỷ giá. Mỗi input có watermark riêng; operator thường dùng watermark nhỏ nhất trong các input đang hoạt động để quyết định event time chung đã tiến đến đâu.

```mermaid
flowchart LR
    A["Transaction stream<br/>W = 10:05"] --> J["Join operator"]
    B["Exchange-rate stream<br/>W = 10:02"] --> J
    J --> O["Output<br/>W <= 10:02"]
```

Nếu stream tỷ giá chậm hơn, join phải giữ state lâu hơn để chờ tỷ giá phù hợp với giao dịch cũ. Đây là hệ quả của việc bảo toàn khả năng ghép dữ liệu theo event time.

Một số nền tảng có **watermark alignment** để hạn chế một input tiến quá xa so với input khác. Alignment có thể giảm lượng state phải giữ ở nhánh nhanh, nhưng có thể điều tiết source nhanh và làm throughput/latency thay đổi. Đây là tính năng phụ thuộc runtime, không phải hành vi bắt buộc của mọi mô hình dataflow.

## 8. Watermark và cửa sổ thời gian

Window operator gom sự kiện theo một miền event time. Với tumbling window một phút:

```text
[10:00:00, 10:01:00)
[10:01:00, 10:02:00)
[10:02:00, 10:03:00)
```

Khi watermark đạt hoặc vượt end time của cửa sổ, operator có thể kích hoạt tính toán cho cửa sổ đó. Ví dụ, watermark 10:01:00 cho phép trigger cửa sổ [10:00:00, 10:01:00) theo quy tắc window thông dụng.

Watermark không tự tính tổng hay tự chọn loại cửa sổ. Nó cung cấp tín hiệu tiến độ để trigger/window operator biết khi nào có thể tiến hành.

### Tumbling, sliding và session window

| Loại cửa sổ | Cách nhóm | Vai trò của watermark |
| --- | --- | --- |
| **Tumbling** | Các cửa sổ cố định, không chồng lấp | Kích hoạt từng cửa sổ khi watermark đi qua end time |
| **Sliding** | Các cửa sổ có thể chồng lấp | Một event có thể thuộc nhiều cửa sổ; watermark kích hoạt từng cửa sổ tương ứng |
| **Session** | Gom hoạt động cách nhau không quá một khoảng gap | Watermark hỗ trợ xác định khi nào session có thể kết thúc nếu không còn event nối dài |

Với session window, một event đến muộn có thể nối hai session trước đó. Runtime phải xử lý việc merge state hoặc phát kết quả điều chỉnh theo hợp đồng của session operator.

## 9. Late event và allowed lateness

Khi event đến sau watermark của cửa sổ, operator có thể:

1. **Drop:** bỏ sự kiện muộn và ghi metric.
2. **Side output:** chuyển sang luồng riêng để xử lý hoặc kiểm toán.
3. **Update result:** giữ state thêm một khoảng allowed lateness và phát kết quả cập nhật khi có late event.
4. **Reconciliation:** lưu dữ liệu muộn để chạy tính toán đối soát riêng.

**Allowed lateness** là khoảng thời gian event-time bổ sung mà window operator giữ state sau khi watermark đã đi qua end time. Ví dụ:

```text
Window:           [10:00:00, 10:01:00)
Watermark:        10:01:00
Allowed lateness: 2 minutes
Cleanup point:    approximately 10:03:00
```

Một event có timestamp thuộc cửa sổ 10:00 nhưng đến trong thời gian allowed lateness có thể cập nhật kết quả, tùy trigger và API của framework. Sau khi state bị cleanup, event đến muộn hơn thường không thể cập nhật cửa sổ đó và phải được drop hoặc đưa sang đường xử lý riêng.

Thời điểm cleanup chính xác, điều kiện so sánh biên và cách phát lại kết quả phụ thuộc window operator/runtime. Cần kiểm thử event đến ngay trước, đúng tại và ngay sau ranh giới allowed lateness.

### Kết quả cập nhật cần có semantics rõ

Nếu window đã phát tổng 100 rồi late event làm tổng thành 120, downstream cần biết 120 là:

- Giá trị thay thế cho kết quả trước;
- Một delta +20;
- Một revision mới có version cao hơn;
- Hay một bản ghi điều chỉnh độc lập.

Nếu không có version hoặc update key, sink có thể cộng cả 100 và 120 thành 220. Vì vậy, late update phải đi cùng hợp đồng output và idempotency phù hợp.

## 10. Viết watermark generator đơn giản bằng Java

Đoạn code dưới đây minh họa chiến lược bounded out-of-orderness. Nó theo dõi timestamp lớn nhất đã quan sát và tính watermark khi được gọi định kỳ. Đây là logic minh họa độc lập, không phải API cụ thể của một framework.

```java
import java.util.OptionalLong;

public final class BoundedOutOfOrdernessWatermark {
    private final long maxOutOfOrdernessMillis;
    private long maxObservedTimestamp = Long.MIN_VALUE;
    private long lastEmittedWatermark = Long.MIN_VALUE;

    public BoundedOutOfOrdernessWatermark(long maxOutOfOrdernessMillis) {
        if (maxOutOfOrdernessMillis < 0) {
            throw new IllegalArgumentException("Bound must be non-negative");
        }
        this.maxOutOfOrdernessMillis = maxOutOfOrdernessMillis;
    }

    public void onEvent(long eventTimestampMillis) {
        maxObservedTimestamp = Math.max(
            maxObservedTimestamp, eventTimestampMillis
        );
    }

    // Call periodically from the source/runtime.
    public OptionalLong onPeriodicEmit() {
        if (maxObservedTimestamp == Long.MIN_VALUE) {
            return OptionalLong.empty();
        }

        long candidate =
            maxObservedTimestamp - maxOutOfOrdernessMillis;
        lastEmittedWatermark = Math.max(
            lastEmittedWatermark, candidate
        );
        return OptionalLong.of(lastEmittedWatermark);
    }

    // Use only when a bounded input has truly reached end-of-input.
    public long onEndOfInput() {
        lastEmittedWatermark = Long.MAX_VALUE;
        return lastEmittedWatermark;
    }
}
```

Ví dụ với bound 5.000 ms:

```java
var generator = new BoundedOutOfOrdernessWatermark(5_000);

generator.onEvent(10_000); // event time 10 seconds
System.out.println(generator.onPeriodicEmit().orElseThrow()); // 5_000

generator.onEvent(14_000); // event time 14 seconds
System.out.println(generator.onPeriodicEmit().orElseThrow()); // 9_000

generator.onEvent(12_000); // arrives out of order
System.out.println(generator.onPeriodicEmit().orElseThrow()); // 9_000
```

Watermark không giảm khi event time 12.000 đến sau 14.000. Trong code production, cần xử lý an toàn phép trừ timestamp để tránh overflow ở biên kiểu số, xác thực timestamp bất thường và chọn đơn vị thời gian nhất quán.

Không gọi onEndOfInput() chỉ vì source tạm thời không có dữ liệu. Long.MAX_VALUE chỉ phù hợp khi một nguồn hữu hạn đã thực sự kết thúc và không còn sự kiện nào được phát. Với nguồn vô hạn, watermark cuối như vậy sẽ đóng tất cả cửa sổ và khiến dữ liệu tiếp theo trở thành late.

## 11. Watermark khi kết hợp nhiều partition

Một downstream operator chỉ có thể tiến watermark chung theo tiến độ của các input đang hoạt động. Mã giả:

```java
record PartitionProgress(long watermark, boolean idle) {}

static long combinedWatermark(
    java.util.List<PartitionProgress> partitions,
    long previousWatermark
) {
    return partitions.stream()
        .filter(partition -> !partition.idle())
        .mapToLong(PartitionProgress::watermark)
        .min()
        .stream()
        .map(value -> Math.max(previousWatermark, value))
        .findFirst()
        .orElse(previousWatermark);
}
```

Hàm minh họa lấy minimum của các partition active và không làm watermark lùi. Nếu không có partition active, nó giữ nguyên watermark trước đó thay vì tự tăng. Runtime thực tế có thể biểu diễn trạng thái idle/no-active-input bằng API riêng.

Nếu partition idle quay lại với watermark thấp hơn mức downstream đã phát, downstream không lùi. Những event cũ từ partition đó cần theo chính sách late-event.

## 12. Những giả thiết cần có để watermark đáng tin cậy

Watermark chỉ hữu ích nếu các giả thiết tạo ra nó phù hợp với nguồn dữ liệu:

| Giả thiết | Nếu sai thì điều gì xảy ra? | Cách kiểm soát |
| --- | --- | --- |
| Timestamp event time phản ánh thời điểm nghiệp vụ | Sự kiện bị xếp nhầm cửa sổ | Xác định nguồn timestamp, timezone và clock skew |
| Out-of-order bound đủ bao phủ độ trễ thông thường | Nhiều late event | Đo phân bố lateness, điều chỉnh bound |
| Timestamp không nhảy quá xa về tương lai | Watermark tiến đột ngột, dữ liệu bình thường thành late | Validate timestamp, giới hạn future skew, quarantine outlier |
| Partition phát watermark đúng tiến độ | Một partition giữ watermark chung | Heartbeat, idleness detection, giám sát partition |
| Input được ghép có tiến độ tương thích | Join giữ state lâu hoặc phát quá sớm | Min watermark, alignment khi phù hợp |
| Checkpoint khôi phục cả state và tiến độ | Sau restart có thể đóng cửa sổ sai hoặc xử lý lặp | Checkpoint source offsets, operator state và watermark progress nhất quán |
| Late-event policy phù hợp nghiệp vụ | Mất dữ liệu hoặc sink nhận bản cập nhật sai | Allowed lateness, side output, revision/idempotency |

### Timestamp tương lai có thể làm watermark nhảy vọt

Vì generator thường dùng max timestamp đã thấy, một bản ghi lỗi có timestamp ở tương lai có thể đẩy watermark tiến quá xa. Khi các sự kiện hợp lệ tiếp theo đến, chúng có thể bị coi là late hàng loạt.

Nên kiểm tra timestamp với giới hạn hợp lý so với ingestion time hoặc metadata nguồn. Tuy nhiên, không nên âm thầm thay event time bằng processing time nếu nghiệp vụ yêu cầu event time; hãy quarantine, gắn cờ hoặc áp dụng quy tắc sửa timestamp có thể kiểm toán.

### Watermark và đồng hồ hệ thống

Watermark dựa trên event time của dữ liệu và chính sách tiến độ. Nó không yêu cầu mọi worker có đồng hồ wall-clock hoàn toàn giống nhau. Tuy vậy, nếu timestamp sự kiện được tạo từ nhiều đồng hồ thiết bị, clock skew giữa các thiết bị có thể làm tăng lateness và tạo watermark bất thường.

Hãy đồng bộ đồng hồ nguồn khi có thể, ghi rõ timezone/đơn vị timestamp, và theo dõi độ lệch giữa event time với ingestion/processing time.

## 13. Quan sát và điều chỉnh watermark trong production

Các metric quan trọng:

- Current watermark theo source, partition và operator;
- Khoảng cách giữa watermark và max event timestamp đã thấy;
- Lateness distribution: event time đến trễ bao lâu so với processing/ingestion time;
- Số late event, số event bị drop và số event chuyển side output;
- Số partition idle, thời gian idle và thời điểm partition hoạt động lại;
- Số window đang mở, kích thước keyed/window state và tốc độ cleanup;
- Thời gian trigger window và thời gian phát kết quả;
- Checkpoint duration, restore progress và watermark sau phục hồi.

Quy trình điều chỉnh:

1. Đo lateness theo từng source/partition, không chỉ lấy trung bình toàn hệ thống.
2. Chọn out-of-order bound dựa trên percentile và yêu cầu nghiệp vụ; xác định phần đuôi phân bố cần xử lý bằng late-event policy.
3. Đặt chu kỳ phát watermark phù hợp với latency mong muốn và overhead.
4. Kiểm tra partition idle có làm watermark dừng hay không.
5. Quan sát state/window retention khi tăng bound hoặc allowed lateness.
6. Kiểm tra late update ở sink có idempotent và có revision semantics không.
7. Thử tình huống restart, replay, partition phục hồi và timestamp bất thường.

Tăng out-of-order bound và allowed lateness cùng lúc có thể làm state tồn tại lâu hơn đáng kể. Cần tính cả số key, số window, kích thước state và chi phí checkpoint.

## 14. Lỗi thiết kế thường gặp

| Lỗi | Hệ quả | Cách khắc phục |
| --- | --- | --- |
| Coi watermark là đồng hồ hiện tại | Đóng cửa sổ theo sai mốc thời gian | Dùng watermark như tín hiệu event-time progress |
| Coi watermark là bảo đảm tuyệt đối không còn event cũ | Bỏ hoặc xử lý sai late event | Xem watermark là giả thiết, có late-event policy |
| Dùng processing time thay event time cho nghiệp vụ | Sự kiện bị xếp vào cửa sổ theo thời điểm nhận | Chọn timestamp theo ý nghĩa nghiệp vụ |
| Chọn out-of-order bound quá nhỏ | Late event tăng và kết quả thiếu | Đo lateness thực tế, điều chỉnh bound |
| Chọn bound quá lớn | Cửa sổ đóng chậm, state tăng | Cân bằng latency với tỷ lệ late event |
| Lấy max watermark của nhiều partition | Đóng cửa sổ trước khi partition chậm gửi dữ liệu | Dùng min watermark của input active |
| Không xử lý idle partition | Watermark chung bị giữ vô thời hạn | Idleness detection có timeout/heartbeat |
| Đánh dấu idle quá sớm | Partition quay lại phát nhiều late event | Chọn idle timeout phù hợp và theo dõi resume |
| Tin timestamp tương lai không kiểm tra | Watermark nhảy vọt | Validate, giới hạn skew và quarantine |
| Late update không có revision/idempotency | Sink cộng trùng kết quả | Định nghĩa replace/delta/version và idempotency |
| Gửi watermark cuối cho stream vô hạn | Mọi event tiếp theo thành late | Chỉ phát end-of-input watermark khi nguồn hữu hạn kết thúc thật |

## 15. Bài tập tự kiểm tra

**Câu 1.** Một event xảy ra lúc 10:00:10 nhưng worker xử lý lúc 10:00:18. Nếu tính doanh thu theo phút giao dịch xảy ra, nên dùng loại thời gian nào?

*Đáp án:* Event time 10:00:10. Processing time phản ánh thời điểm worker xử lý và có thể đưa giao dịch vào sai cửa sổ nghiệp vụ.

**Câu 2.** Max event timestamp đã thấy là 12:00:20, out-of-order bound là 8 giây. Watermark ước lượng là bao nhiêu?

*Đáp án:* 12:00:12, theo công thức W=M-Δ.

**Câu 3.** Ba partition active có watermark lần lượt 12:05, 12:03 và 12:04. Watermark downstream thường là bao nhiêu?

*Đáp án:* 12:03, vì downstream lấy minimum của các input đang hoạt động.

**Câu 4.** Một partition im lặng lâu khiến watermark chung đứng yên. Có nên tự động bỏ partition đó ngay không?

*Đáp án:* Không nên bỏ ngay. Cần idleness policy dựa trên timeout/heartbeat phù hợp. Khi partition quay lại với event cũ, phải xử lý theo late-event policy.

**Câu 5.** Watermark đã qua end time của một cửa sổ, sau đó event thuộc cửa sổ đó mới đến. Có thể làm gì?

*Đáp án:* Drop, side output, cập nhật trong allowed lateness hoặc reconciliation riêng, tùy hợp đồng nghiệp vụ và framework.

**Câu 6.** Vì sao không nên phát watermark Long.MAX_VALUE khi source chỉ tạm thời không có dữ liệu?

*Đáp án:* Mốc này báo toàn bộ event time đã kết thúc. Nếu source tiếp tục phát, các event sau sẽ bị coi là late. Chỉ dùng khi bounded source thực sự kết thúc.

## Ghi nhớ

**Watermark biểu thị tiến độ event time mà pipeline tin rằng đã đạt tới**, dựa trên giả thiết về thứ tự đến và độ trễ của nguồn. Nó giúp window/join operator quyết định khi nào kích hoạt và dọn state. Với dữ liệu đến không đúng thứ tự, watermark thường được ước lượng từ timestamp lớn nhất đã thấy trừ đi out-of-order bound; với nhiều partition hoặc nhiều input, downstream thường lấy watermark nhỏ nhất của các input đang hoạt động.

Watermark không loại bỏ late event và không phải đồng hồ wall-clock. Hãy chọn bound từ dữ liệu thực tế, xử lý idle partition, quy định allowed lateness/side output, kiểm tra timestamp bất thường và bảo đảm sink hiểu kết quả cập nhật. Khi giả thiết tiến độ được đo lường và vận hành rõ ràng, pipeline có thể phát kết quả đúng thời điểm mong muốn mà vẫn kiểm soát được state và dữ liệu đến muộn.
