# Mốc tiến triển thời gian sự kiện (watermark)

Một hệ thống xử lý luồng nhận dữ liệu **không nhất thiết theo thứ tự sự kiện đã xảy ra**. Bản ghi lúc 10:01 có thể tới sau bản ghi lúc 10:07 do mạng, retry, nguồn khác tốc độ, phân vùng bị nghẽn hoặc quá trình phục hồi. Khi muốn tổng hợp “doanh thu của mỗi cửa sổ 5 phút”, operator phải quyết định **khi nào có đủ cơ sở để phát kết quả cho cửa sổ**, và **khi nào nên ngừng giữ state để chờ dữ liệu cũ**. Không thể chỉ dùng thời điểm nhận hoặc đợi “đến hết dữ liệu”, vì một luồng liên tục có thể không bao giờ kết thúc.

**Watermark** (*mốc tiến triển thời gian sự kiện*) giải quyết vấn đề này: đó là một tín hiệu cho biết bộ xử lý **đã tiến đến đâu theo event time** và có thể kích hoạt các quyết định về cửa sổ, timer, join và dọn state. Watermark không phải một timestamp tùy ý gắn vào event, không phải xác nhận rằng mọi event cũ đều đã tới, và không tự ngăn duplicate.

Trong chương **Thời gian và cửa sổ** của module **DATA_PROCESSING**, bài học này phân tích cách xây dựng và truyền watermark, cách phối hợp nhiều partition, idle source, dữ liệu đến trễ, allowed lateness, timer và checkpoint. Phần Java 17 minh họa sự khác biệt giữa **tính tiến độ** và **dùng tiến độ để quyết định kết quả**, đồng thời liên hệ Java Collections/Stream API với batch, streaming và hệ xử lý phân tán có state.

> **Ý chính:** Watermark là **ước lượng hoặc cam kết tiến độ theo chính sách nguồn**, không phải sự thật tuyệt đối về tương lai. Khi watermark đi qua một ranh giới thời gian, hệ thống được phép kích hoạt hành động **theo hợp đồng đã chọn**; nếu event cũ vẫn xuất hiện, phải có chính sách late-event và hiệu chỉnh kết quả.

## 1. Ba loại thời gian không thể tráo đổi

Mỗi event có thể mang nhiều timestamp:

| Loại thời gian | Mô tả | Dùng khi nào? |
|---|---|---|
| **Event time** | Thời điểm nghiệp vụ thật sự xảy ra trong dữ liệu, ví dụ lúc giao dịch được xác nhận | Xác định cửa sổ nghiệp vụ, tính trễ và as-of join |
| **Ingestion/receive time** | Lúc broker hoặc hệ nhận ghi nhận event | Đo thời gian vận chuyển, kiểm độ trễ nhận |
| **Processing time** | Lúc một worker thực thi logic xử lý event | Timeout vận hành, đo latency, một số trigger/TTL |

Giả sử nguồn phát:

```text
Sự kiện A: eventTime=10:01, nhận=10:07
Sự kiện B: eventTime=10:06, nhận=10:06

Thứ tự xảy ra: A -> B
Thứ tự nhận:   B -> A
```

Nếu dùng processing time để nhóm các sự kiện vào cửa sổ, A có thể rơi vào kỳ 10:05–10:10 dù thực tế thuộc 10:00–10:05. Nếu dùng event time, A vẫn thuộc kỳ đúng nhưng cần giải quyết vấn đề: **kỳ ấy đã phát kết quả hay đã chốt chưa?**

### Watermark là một tín hiệu khác với timestamp của event

Một event có `eventTime=10:06` không tự nói rằng sự kiện `10:01` sẽ không đến sau. Watermark `W=10:05` được một nguồn/engine đưa ra theo chính sách có nghĩa đại ý: “tiến độ event-time đã đến mốc 10:05; các event trước đó, nếu còn đến, sẽ được xem xét như dữ liệu trễ theo hợp đồng”. **Không tự kết luận** mọi event trước 10:05 đã hiện diện; đây là ranh giới ra quyết định, không phải chứng chỉ hoàn tất dữ liệu lịch sử.

## 2. Watermark được dùng để quyết định điều gì?

Một operator streaming có thể dùng watermark để:

1. **Kích hoạt cửa sổ event-time:** phát kết quả tạm/đầu tiên khi tiến độ vượt mốc kết thúc cửa sổ.
2. **Kích hoạt event-time timer:** thực thi một callback dựa trên mốc sự kiện đã hẹn.
3. **Quản lý allowed lateness:** cho phép sửa kết quả đã phát trong một khoảng bổ sung.
4. **Thu hồi keyed/window state:** xóa accumulator khi không còn nghĩa vụ nhận dữ liệu muộn theo hợp đồng.
5. **Xác định ranh giới của interval/stream join:** biết khi nào có thể kết luận không còn đối tác đến đúng hạn.
6. **Điều phối tiến độ và cảnh báo:** theo dõi worker hoặc partition nào đang giữ watermark ở phía sau.

Watermark **không** tự:

- Loại bản giao lại của cùng `eventId`.
- Bảo đảm phép cộng, join hoặc tính trung bình đúng.
- Xếp thứ tự revision của thay đổi CDC.
- Cam kết output đã được sink ghi bền.
- Bảo đảm event-time timestamp của producer đáng tin.
- Biến một luồng vô hạn thành batch hoàn tất nếu nguồn không công bố tiến độ/chốt dữ liệu.

**Watermark phục vụ thời gian của logic**, còn identity, versioning, dedup, checkpoint và idempotent sink là những hợp đồng khác phải phối hợp.

## 3. Cách hình thành watermark từ nguồn

Không có một thuật toán watermark phù hợp cho mọi hệ thống. Các cách thường gặp:

| Cách phát tiến độ | Ý tưởng | Ưu điểm và hạn chế |
|---|---|---|
| **Nguồn phát watermark tường minh** | Producer biết mốc commit/hoàn tất event-time và phát dấu tiến độ | Có thể mạnh hơn suy đoán nếu nguồn thật sự cam kết; phải kiểm bảo đảm |
| **Monotonic timestamps** | Giả định event-time đầu vào tăng không giảm | Nhanh, nhưng sai nếu nguồn có event đến sai thứ tự |
| **Bounded out-of-orderness** | Lấy event-time lớn nhất đã thấy trừ một khoảng dung sai | Thực dụng; không bảo đảm không còn sự kiện trễ quá khoảng |
| **Punctuated watermark** | Nhận marker/thông điệp chỉ tiến độ theo quy tắc nguồn | Dựa trên độ tin cậy và semantics của marker |
| **Periodic watermark** | Định kỳ phát mốc ước lượng từ dữ liệu/tín hiệu đã quan sát | Cần timer, policy cho nguồn không còn phát event |
| **Custom source progress** | Kết hợp offset, transaction/time partition hoặc mốc hoàn tất từ hệ nguồn | Chính xác hay không phụ thuộc hợp đồng nguồn |

Một công thức minh họa cho một partition:

\[
W_p(t)=\max_{e\text{ đã quan sát trên }p}\big(\mathrm{eventTime}(e)\big)-\Delta
\]

Trong đó `\Delta` là **độ sai thứ tự giả định cho phép** (*max out-of-orderness*). Ví dụ:

```text
Đã thấy event-time lớn nhất = 10:07
Độ sai thứ tự dự kiến     = 1 phút
Candidate watermark       = 10:06
```

Nếu sau đó có event-time 10:03, nó có thể là **late** so với watermark 10:06; sự kiện ấy không tự chứng minh watermark phải quay ngược. Nếu xuất hiện event 12:00 do clock producer sai, công thức trên có thể đẩy tiến độ quá xa, làm những cửa sổ trước đó bị đóng sớm. Vì vậy **kiểm event-time đầu vào**, timezone, clock skew và dữ liệu tương lai bất thường là phần bắt buộc của chính sách.

### Dung sai sai thứ tự không phải allowed lateness

Hai tham số thường bị gọi nhầm cùng là “thời gian chờ”:

- **Out-of-orderness `\Delta`:** ảnh hưởng cách **sinh watermark** từ những event đã thấy. Tăng `\Delta` làm watermark tiến chậm hơn, thường tăng latency nhưng giảm số event bị coi là late.
- **Allowed lateness `L`:** quy định cửa sổ **tiếp tục nhận cập nhật sau trigger đầu tiên** trong bao lâu theo event-time progress. Nó quyết định deadline xử lý muộn và thời hạn giữ state, không định nghĩa công thức nguồn phát watermark.

Chọn `\Delta=1 phút` và `L=2 phút` không có nghĩa sự kiện đến trễ tối đa ba phút theo **processing time**. Phải xét event-time và watermark của các partition liên quan, chính sách trigger, thời gian nhận và state thực tế.

## 4. Watermark cần tiến đơn điệu

Trong một run/operator, watermark đã công bố thường được duy trì **không lùi về quá khứ**. Nếu vừa báo `W=10:06` rồi sau đó báo `W=10:03`, một cửa sổ đã đóng có thể bị “mở lại” một cách không được thiết kế, các timer đã chạy có thể chạy sai và trạng thái đã xóa không tự trở lại.

Một quy tắc đơn giản ở mức logic:

\[
W_{\text{new}}=\max(W_{\text{current}},W_{\text{candidate}}).
\]

Điều này **không loại trừ** việc nhận event cũ: event-time của bản ghi mới có thể nhỏ hơn watermark hiện tại, lúc đó nó được phân loại theo chính sách late event. Watermark và event-time của từng bản ghi là hai luồng thông tin khác nhau.

### Event đến sớm hơn watermark có luôn bị loại?

**Không.** Một cửa sổ có thể đã phát kết quả tạm khi watermark đi qua `windowEnd` nhưng vẫn được giữ thêm thời gian **allowed lateness** để cập nhật. Nếu watermark chưa tới deadline đóng state, event thuộc cửa sổ vẫn có thể được chấp nhận.

Ví dụ:

```text
window    = [10:00, 10:05)
watermark = 10:06
lateness  = 2 phút
deadline  = 10:07

eventTime=10:03 đến lúc này:
  event cũ hơn watermark,
  nhưng cửa sổ còn nhận cập nhật => có thể ACCEPT.

watermark=10:07 theo quy tắc đóng >= deadline:
  eventTime=10:03 đến tiếp => TOO_LATE.
```

Phần minh họa sử dụng một quy ước tường minh để dễ học. Một engine thực tế có thể dùng timer tại `end-1 ms` hoặc điều kiện `>` thay vì `>=`; hãy bám tài liệu engine và test đúng ở mốc biên.

## 5. Watermark nhiều partition: thường bị chặn bởi đầu vào chậm

Khi operator xử lý đồng thời các partition, một mốc tiến độ chỉ an toàn theo chính sách **khi những đầu vào còn hoạt động liên quan đều đã tiến đủ xa**.

Trong mô hình phổ biến:

\[
W_{\text{operator}}
=\min_{p\in\text{active partitions}} W_p.
\]

Ví dụ có hai partition A và B, dùng `\Delta=1 phút`:

| Partition | Event-time lớn nhất đã thấy | Watermark cục bộ |
|---|---|---|
| A | 10:07 | **10:06** |
| B | 10:03 | **10:02** |
| **Operator** | — | **min = 10:02** |

Dù A đã thấy event 10:07, operator **chưa nên phát kết quả cửa sổ kết thúc 10:05** nếu B vẫn là đầu vào active và watermark B chỉ tới 10:02. B có thể tiếp tục gửi event cũ thuộc cửa sổ.

### Vì sao không lấy max watermark?

Nếu dùng `max(W_A,W_B)=10:06`, operator có thể chốt/trigger một cửa sổ trong khi B chưa có cơ hội cung cấp phần dữ liệu tương ứng. Hệ quả là event B tới sau bị coi trễ không cần thiết hoặc bị loại khi state đã hết hạn.

### Không có event chưa chắc đã hết dữ liệu

Một partition không phát event trong 30 phút có thể:

1. Thật sự hết việc trong khoảng đó.
2. Gặp sự cố hoặc mất kết nối.
3. Bị nghẽn, backlog chưa đọc tới.
4. Chờ một event có event-time cũ.

Nếu worker tự cho rằng “im lặng nghĩa là hoàn tất”, watermark có thể đi quá nhanh. Cần cơ chế xác định **idle** có thời hạn, tín hiệu nguồn/heartbeat hoặc chính sách runtime đã công bố, kèm đo độ tin cậy của giả định.

## 6. Idle partition: tránh chặn tiến độ nhưng không tạo bảo đảm mới

Nhiều hệ streaming cho phép đánh dấu partition **IDLE** để tạm loại watermark của partition đó khỏi phép `min`. Với ví dụ trên:

```text
Trước khi B được xác nhận IDLE:
  min(A=10:06, B=10:02) = 10:02

Khi B IDLE:
  chỉ A active => watermark operator có thể tiến tới 10:06

Khi B hoạt động trở lại:
  watermark đã công bố KHÔNG lùi từ 10:06 về 10:02
  event cũ từ B được xử lý theo chính sách late.
```

**Idle detection là quyết định đánh đổi latency và lateness.** Nếu đánh dấu idle quá sớm, các cửa sổ có thể phát kết quả tạm trước khi dữ liệu của partition quay lại. Nếu không bao giờ đánh dấu idle, một partition không còn event có thể giữ toàn pipeline không tiến.

Khi **mọi partition đều idle**, không nên tự coi điều đó là “đã hết nguồn vĩnh viễn” và đẩy watermark đến `Instant.MAX`. **Idle** là không có hoạt động tạm thời; **end-of-input** là một tín hiệu hoàn tất có hợp đồng riêng. Đối với batch hữu hạn đã chốt, end-of-input có thể cho phép flush toàn bộ các cửa sổ còn lại.

### Bắt đầu lại một partition idle

Một partition quay lại với event-time cũ có thể:

- Gửi event mà cửa sổ vẫn còn nhận trong allowed lateness.
- Gửi event quá muộn, cần nhánh đối soát.
- Tạm chặn **các bước tiến watermark tiếp theo** cho đến khi watermark cục bộ bắt kịp, tùy chính sách nguồn/runtime.

Điều quan trọng là không cho watermark **lùi** sau khi resume. Một số framework có chiến lược watermark alignment, hỗ trợ partition lag hoặc tạm dừng nguồn nhanh để giới hạn độ chênh lệch; chi tiết thuộc cấu hình và engine, không được tự áp như nhau cho mọi pipeline.

## 7. Java 17: mô phỏng watermark theo từng partition

Đoạn mã sau mô phỏng mô hình **bounded out-of-orderness**. Nó phù hợp để học thuật toán trên **tập sự kiện hữu hạn, đơn luồng**; các hàm `register`, `observe` và `setIdle` được gọi có chủ đích. Nó **không phải** watermark generator production có timeout/heartbeat, checkpoint hoặc distributed state.

### 7.1. Bộ theo dõi tiến độ

```java
import java.time.Duration;
import java.time.Instant;
import java.util.HashMap;
import java.util.Map;
import java.util.Objects;

record PartitionProgress(Instant maxEventTime, boolean idle) {}

final class WatermarkTracker {
    private final Duration outOfOrderBound;
    private final Map<String, PartitionProgress> partitions =
        new HashMap<>();
    private Instant current = Instant.MIN;

    WatermarkTracker(Duration outOfOrderBound) {
        Objects.requireNonNull(outOfOrderBound, "bound");
        if (outOfOrderBound.isNegative()) {
            throw new IllegalArgumentException("Negative delay");
        }
        this.outOfOrderBound = outOfOrderBound;
    }

    void register(String partitionId) {
        if (partitionId == null || partitionId.isBlank()) {
            throw new IllegalArgumentException("Invalid partition");
        }
        if (partitions.putIfAbsent(
                partitionId, new PartitionProgress(null, false)
            ) != null) {
            throw new IllegalStateException("Partition already registered");
        }
    }

    void observe(String partitionId, Instant eventTime) {
        Objects.requireNonNull(eventTime, "eventTime");
        PartitionProgress previous = requirePartition(partitionId);
        Instant oldMax = previous.maxEventTime();
        Instant newMax = oldMax == null || eventTime.isAfter(oldMax)
            ? eventTime : oldMax;

        // Có dữ liệu mới: partition không còn idle.
        partitions.put(
            partitionId, new PartitionProgress(newMax, false)
        );
        recompute();
    }

    void setIdle(String partitionId, boolean idle) {
        PartitionProgress previous = requirePartition(partitionId);
        partitions.put(
            partitionId,
            new PartitionProgress(previous.maxEventTime(), idle)
        );
        recompute();
    }

    Instant watermark() {
        return current;
    }

    private PartitionProgress requirePartition(String id) {
        PartitionProgress p = partitions.get(id);
        if (p == null) {
            throw new IllegalArgumentException("Unknown partition: " + id);
        }
        return p;
    }

    private void recompute() {
        Instant minimum = null;
        boolean activeFound = false;
        for (PartitionProgress p : partitions.values()) {
            if (p.idle()) {
                continue;
            }
            activeFound = true;

            // Một nguồn active chưa phát event giữ tiến độ lại.
            if (p.maxEventTime() == null) {
                return;
            }
            // Ví dụ dùng timestamp thuộc miền hợp lệ của nghiệp vụ.
            Instant candidate = p.maxEventTime().minus(outOfOrderBound);
            if (minimum == null || candidate.isBefore(minimum)) {
                minimum = candidate;
            }
        }

        // Không có partition active KHÔNG đồng nghĩa end-of-input.
        if (!activeFound) {
            return;
        }

        // Watermark đã phát chỉ tiến, không bao giờ lùi.
        if (minimum.isAfter(current)) {
            current = minimum;
        }
    }
}
```

Giải thích:

- `register` tạo mọi partition mà operator phải xét; một partition **active chưa có event** giữ tiến độ ở `Instant.MIN`. Nó chỉ được bỏ khỏi phép `min` khi được đánh dấu idle có căn cứ.
- `observe` chỉ tăng `maxEventTime` theo từng partition; event cũ không làm giảm candidate.
- `recompute` lấy **min của các candidate active**, sau đó lấy **max với watermark đã công bố** để không đi lùi.
- `setIdle` cần tín hiệu điều phối bên ngoài; demo không tự suy idle từ một timeout tùy tiện.
- Nếu timestamp quá gần `Instant.MIN` hoặc `Instant.MAX`, phép `minus` có thể bị tràn miền; production cần validate miền timestamp và xử lý lỗi.

### 7.2. Ví dụ hai partition và một partition idle

```java
import java.time.Duration;
import java.time.Instant;

Instant t0 = Instant.parse("2026-11-29T10:00:00Z");
WatermarkTracker tracker =
    new WatermarkTracker(Duration.ofMinutes(1));

tracker.register("A");
tracker.register("B");

tracker.observe("B", t0.plusSeconds(180)); // B thấy 10:03
// A chưa có event, watermark vẫn Instant.MIN.

tracker.observe("A", t0.plusSeconds(420)); // A thấy 10:07
Instant w1 = tracker.watermark();          // 10:02

tracker.setIdle("B", true);                // B được xác định idle
Instant w2 = tracker.watermark();          // 10:06

tracker.setIdle("B", false);               // B hoạt động trở lại
Instant w3 = tracker.watermark();          // vẫn 10:06

tracker.observe("B", t0.plusSeconds(240)); // B có event lúc 10:04
Instant w4 = tracker.watermark();          // vẫn 10:06; không lùi

if (!w1.equals(t0.plusSeconds(120))
        || !w2.equals(t0.plusSeconds(360))
        || !w3.equals(w2)
        || !w4.equals(w2)) {
    throw new AssertionError("Watermark progress is incorrect");
}
```

Sự kiện mới từ B có `eventTime=10:04` **đến sau watermark 10:06**, vì vậy có thể là late event. Nó có được nhận vào cửa sổ 10:00–10:05 hay không phụ thuộc **allowed lateness/retention**, không chỉ kiểm `eventTime < watermark`.

**Các giới hạn của mẫu:** danh sách partition phải được đăng ký chính xác và quản lý khi phân vùng được thêm/bớt; một partition mới active có timestamp thấp có thể làm chậm bước tiến tiếp theo dù watermark không lùi. `HashMap` không thread-safe. Không có khả năng lưu state qua restart, idle timeout đáng tin, nguồn phát watermark tường minh hay cơ chế xử lý dấu tiến độ trên network. `Instant.MIN` là sentinel phục vụ mô phỏng, không phải khuyến nghị serialization bừa bãi cho mọi engine.

## 8. Watermark kích hoạt cửa sổ: điểm kết thúc và hạn nhận muộn

Với **tumbling window** dài năm phút, một event có event-time `10:04:59.999` nằm trong `[10:00,10:05)`, còn event đúng `10:05` thuộc cửa sổ sau:

\[
W_k=[\mathrm{start}_k,\mathrm{end}_k).
\]

Giả sử policy:

- **Trigger đầu tiên:** khi `watermark >= windowEnd`.
- **Cho phép cập nhật muộn:** khi `windowEnd <= watermark < windowEnd + allowedLateness`.
- **Đóng và dọn state:** khi `watermark >= windowEnd + allowedLateness`.
- **Event đến sau đóng:** đi vào nhánh `TOO_LATE`, không lặng lẽ cộng vào một accumulator mới mang cùng khóa.

Mẫu thời gian:

```text
event time:
10:00                   10:05          10:07
  |-----------------------|--------------|
  [  window 10:00–10:05 )   allowed lateness 2 phút
                          ^              ^
                       INITIAL         FINAL / cleanup
                        at W=10:05       at W=10:07
```

**Phát INITIAL không bằng FINAL.** Nếu state còn giữ sau trigger đầu, một event cũ nhưng hợp lệ có thể làm thay đổi tổng/counter và buộc downstream nhận một `UPDATE`. Tại mốc FINAL, kết quả được xem là chốt **theo late-data policy thông thường**, không phải khẳng định không bao giờ có correction lịch sử.

### Phân biệt độ trễ xử lý với allowed lateness

Nếu một event xảy ra 10:03 và được nhận lúc 10:30 nhưng watermark **vẫn chỉ 10:04** do một partition chậm, event vẫn có thể thuộc một cửa sổ **chưa được trigger**. Ngược lại, một event 10:03 được nhận lúc 10:06 có thể đã quá hạn nếu watermark nhảy lên 10:10. Vì vậy không xác định “late” chỉ bằng `processingNow - eventTime`; phải dùng watermark và chính sách của operator.

## 9. Java 17: phân loại giai đoạn cửa sổ bằng watermark

Tách logic **đánh giá cửa sổ** khỏi bộ phát watermark giúp hiểu rằng hai công đoạn có nhiệm vụ riêng. Đoạn code dưới đây hoạt động trên một watermark đã được operator nhận, không tự tính watermark từ thời gian máy.

```java
import java.time.Duration;
import java.time.Instant;
import java.util.Objects;

enum WindowPhase {
    OPEN,            // Chưa qua mốc end
    LATE_ACCEPTED,   // Đã trigger, còn nhận cập nhật muộn
    CLOSED           // Đã qua deadline đóng
}

final class WindowDeadline {
    private WindowDeadline() {}

    static WindowPhase phase(
            Instant windowEnd,
            Duration allowedLateness,
            Instant watermark) {
        Objects.requireNonNull(windowEnd, "windowEnd");
        Objects.requireNonNull(allowedLateness, "allowedLateness");
        Objects.requireNonNull(watermark, "watermark");
        if (allowedLateness.isNegative()) {
            throw new IllegalArgumentException("Negative lateness");
        }

        Instant closeAt = windowEnd.plus(allowedLateness);
        if (!watermark.isBefore(closeAt)) {
            return WindowPhase.CLOSED;
        }
        if (!watermark.isBefore(windowEnd)) {
            return WindowPhase.LATE_ACCEPTED;
        }
        return WindowPhase.OPEN;
    }
}
```

Kiểm thử ở các mốc biên:

```java
Instant end = t0.plusSeconds(300);       // 10:05
Duration lateness = Duration.ofMinutes(2);

WindowPhase p1 = WindowDeadline.phase(
    end, lateness, t0.plusSeconds(299)); // OPEN

WindowPhase p2 = WindowDeadline.phase(
    end, lateness, t0.plusSeconds(300)); // LATE_ACCEPTED

WindowPhase p3 = WindowDeadline.phase(
    end, lateness, t0.plusSeconds(419)); // LATE_ACCEPTED

WindowPhase p4 = WindowDeadline.phase(
    end, lateness, t0.plusSeconds(420)); // CLOSED

if (p1 != WindowPhase.OPEN
        || p2 != WindowPhase.LATE_ACCEPTED
        || p3 != WindowPhase.LATE_ACCEPTED
        || p4 != WindowPhase.CLOSED) {
    throw new AssertionError("Wrong window deadline policy");
}
```

Những biến `t0` và `tracker` ở ví dụ trước thuộc cùng mạch minh họa; khi chuyển code vào dự án, tổ chức chúng trong class/test có scope rõ ràng. **Biên FINAL bằng `>= closeAt` là lựa chọn của ví dụ**; hãy map sang timer semantics của engine triển khai thật.

### Không được chỉ giữ mỗi trạng thái CLOSED

`WindowPhase` cho biết sự kiện **được phép** cập nhật theo thời gian hay không, nhưng không chứng minh:

- Event có `eventId` chưa từng được áp dụng.
- Event có đúng `groupKey`, đơn vị tiền và schema.
- State accumulator của cửa sổ còn tồn tại và được restore đúng.
- Output phiên bản trước đã ghi thành công ở sink.

Vì vậy một stage hoàn chỉnh phải kết hợp validation, dedup/version, state và sink commit. Nếu một nguồn bắn lại cùng event hợp lệ 10 lần trong `LATE_ACCEPTED`, cửa sổ **không** được tăng `COUNT` 10 lần.

## 10. Watermark, trigger và update/retraction đầu ra

Một cửa sổ có thể phát nhiều thông điệp:

| Thời điểm phát | Loại output | Số event | Tổng cent |
|---|---|---:|---:|
| Watermark qua 10:05 | `INITIAL` | 3 | 5.000 |
| Event 10:03 tới muộn, còn hạn | `UPDATE` | 4 | 8.000 |
| Watermark qua 10:07 | `FINAL` | 4 | 8.000 |

Ba thông điệp này **không có nghĩa** đã tạo ra ba khoản doanh thu `5.000 + 8.000 + 8.000`. Chúng là ba **phiên bản của cùng một giá trị tổng**. Downstream có thể dùng:

```text
resultKey = (tenantId, customerId, windowStart, windowEnd)
v1 INITIAL -> total=5000
v2 UPDATE  -> total=8000
v3 FINAL   -> total=8000

Kết quả đang có hiệu lực = total của version mới nhất = 8000.
```

Nếu sink hỗ trợ `UPSERT`, cần khóa kết quả ổn định và version/sequence không bị thay đổi tùy tiện khi retry. Với sink append-only, có thể cần changelog/retraction/delta rõ ràng, kèm consumer hiểu cách áp dụng. **Không tự append tổng mới** rồi cho phép báo cáo `SUM(total)` trên mọi phiên bản output.

### Khi event thuộc một khóa chưa từng xuất hiện nhưng watermark đã qua end

Một trường hợp dễ bỏ sót: watermark đã vượt `windowEnd`, sau đó **khách hàng mới** xuất hiện lần đầu với event-time thuộc cửa sổ cũ nhưng vẫn trước deadline đóng. Nếu chưa có accumulator, pipeline phải quyết định:

- Tạo state cho khóa mới và **phát INITIAL ngay** (nếu policy cho phép late first arrival), hoặc
- Gắn trạng thái riêng rồi phát cập nhật/tái tính theo giao thức sink.

Không nên chờ “watermark lần nữa mới đúng bằng end” vì watermark đã qua mốc ấy và thường chỉ tiến. Nếu engine dùng trigger/timer theo key, việc tạo key/timer sau watermark đã qua phải được kiểm theo semantics thực tế.

## 11. Timer và cleanup: không được dọn state trước khi hết trách nhiệm

Một operator có thể cần hai loại mốc:

```text
windowEnd              -> trigger INITIAL
windowEnd + lateness   -> finalize, cleanup accumulator
```

Trong mô hình có **late updates**, xóa toàn bộ window accumulator ngay sau INITIAL sẽ khiến event muộn phải cộng từ 0 hoặc không còn khả năng cập nhật bản tổng. Bởi vậy cần phân biệt:

- **Output emission:** công bố một phiên bản kết quả.
- **Window closure:** chốt quyền tiếp nhận dữ liệu muộn theo hợp đồng.
- **State eviction:** thu hồi cấu trúc tính toán, có thể muộn hơn closure vật lý.
- **Result retention:** lưu kết quả đã chốt trong sink; có thể dài hơn rất nhiều so với state.

### Sliding window và session window

- **Sliding window:** một event có thể đóng góp vào nhiều cửa sổ chồng lấn. Watermark phải điều phối **mốc end và cleanup của từng cửa sổ**, không xóa dấu đóng góp cũ nếu còn cửa sổ khác cần dùng.
- **Session window:** ranh giới do khoảng cách hoạt động, không cố định như tumbling. Event đến muộn có thể **nối hai session** vốn đã phát riêng, khiến cần merge state và retract/upsert kết quả cũ.
- **Interval/temporal join:** muốn kết luận bản ghi bên trái không còn match phía phải, phải xem giới hạn event-time có thể match và watermark của **phía phải**, không chỉ timer của phía trái.

**Timer xử lý theo processing time** có mục đích khác: xử lý timeout vận hành, retry, heartbeat hoặc idle detection. Không thay timer event-time bằng `Thread.sleep` hay `Instant.now()` rồi kỳ vọng kết quả cửa sổ vẫn đúng khi nguồn đến lệch.

## 12. Watermark và dữ liệu sửa hồi tố

Một event-time watermark đi qua `10:07` có thể đóng cửa sổ 10:00–10:05 theo chính sách nhận muộn hai phút. Nhưng ngày mai nguồn gửi một **bản chỉnh sửa hợp lệ** cho giao dịch ngày hôm trước:

```text
eventId = payment-81
revision = 4
old amount = 1000 cent
new amount = 1500 cent
effectiveEventTime = hôm trước
```

Đây không phải bản giao lại `payment-81` đơn giản. Nếu event là **full after-image** có revision mới, cần cập nhật trạng thái thực thể và thực hiện bù trừ:

\[
\text{aggregateNew}
=\text{aggregateOld}
-\text{contributionOld}
+\text{contributionNew}.
\]

Nếu cửa sổ cũ đã FINAL và state bị dọn, việc sửa có thể cần:

1. Đường **historical correction** dựa trên snapshot/changelog đã chốt.
2. Bản ghi điều chỉnh ở kỳ kế tiếp nếu hợp đồng kế toán yêu cầu.
3. Tính lại cửa sổ bị ảnh hưởng và phát phiên bản kết quả mới.
4. Audit/version để người tiêu dùng giải thích khác biệt giữa báo cáo cũ và báo cáo được sửa.

**Watermark không thay cho version guard.** Revision 3 đến sau revision 4 vẫn là stale, dù event-time của nó mới hơn. Ngược lại, revision 5 sửa eventTime rất cũ có thể là change hợp lệ ở góc độ entity nhưng phải đi qua nhánh correction vì cửa sổ lịch sử đã chốt.

### Với delta/patch phải kiểm chuỗi thay đổi

Nếu nguồn phát patch thay vì full after-image, không được chọn revision cao nhất rồi bỏ toàn bộ revision cũ mà vẫn kỳ vọng giá trị cuối đúng. Một số phép patch không giao hoán; cần buffer/replay các revision thiếu hoặc phục hồi snapshot đủ mới. Watermark chỉ đo **tiến độ thời gian nghiệp vụ**, không khẳng định đã nhận đủ chuỗi version theo entity.

## 13. Join hai luồng: watermark của mỗi phía đều quan trọng

Giả sử nối hai loại event theo `orderId`:

```text
OrderCreated  O7, eventTime=10:02, đến=10:07
PaymentMade   O7, eventTime=10:03, đến=10:04

Điều kiện join: hai event cùng orderId, lệch nhau không quá 5 phút.
```

Nếu chỉ dựa vào processing time, payment có thể bị loại như “không có order”. Nhưng theo event time, đây là một match hợp lệ. Streaming join phải giữ **pending state ở cả hai phía** đủ lâu theo điều kiện thời gian và tiến độ watermark liên quan.

Với interval join có điều kiện `t_L - a <= t_R <= t_L + b`, một bản bên trái `t_L` có thể được dọn khi tiến độ phía phải đã vượt **thời điểm muộn nhất còn có thể match** `t_L+b` và các điều kiện allowed lateness/retention đã thỏa. Ranh giới chính xác tùy kiểu join và framework.

### Outer join và kết luận “không có đối tác”

Một `LEFT OUTER JOIN` có thể phát dòng với phần phải `null` sau khi **đủ căn cứ rằng không còn match theo hợp đồng**. Phát quá sớm sẽ khiến một order đến muộn tạo match nhưng kết quả `null` trước đó còn tồn tại và bị đếm như một bản khác.

Nếu engine cho phát kết quả outer join **tạm**, downstream phải hỗ trợ update/retraction. Watermark của một phía đi nhanh không tự chứng minh phía còn lại đã hoàn tất, nên thường phải phối hợp watermark của **cả hai đầu vào**.

### Fan-out vẫn phải kiểm riêng

Một watermark hợp lệ không bảo đảm **mỗi khóa chỉ có một match**. Nếu `L(k)=100` và `R(k)=20`, equality join có thể tạo `2000` cặp đầu ra. Khóa bị replay hoặc bảng tham chiếu chứa nhiều phiên bản không được lọc có thể nhân số dòng hơn nữa. Cần giới hạn buffer, kiểm cardinality và định nghĩa grain của kết quả ngoài chính sách thời gian.

## 14. Watermark, backpressure và độ trễ vận hành

Một watermark đi chậm có thể do:

- Phân vùng nguồn thật sự chứa event-time cũ hoặc đang backlog.
- Partition không còn dữ liệu nhưng chưa được đánh dấu idle.
- Nguồn phát timestamp lỗi/clock lệch.
- Độ sai thứ tự `\Delta` đặt quá lớn so với thực tế.
- Watermark upstream không được truyền hoặc downstream đang nghẽn.
- Worker checkpoint quá lâu, GC pause, network shuffle, state backend chậm.

Trong một streaming pipeline, **watermark lag** có thể tăng khi tốc độ xử lý chậm. Tuy nhiên một watermark cũ không tự xác định nguyên nhân: cần kết hợp **event ingestion lag, backlog, processing latency, idle partitions, checkpoint duration** và health của nguồn.

### Không dùng watermark để “chữa” thiếu tài nguyên

Giảm `\Delta` hoặc đánh dấu partition idle liên tục có thể đẩy watermark nhanh hơn, làm cửa sổ cleanup sớm và giảm state, nhưng đồng thời **đổi điều kiện late-event** và có thể tăng số bản ghi phải chuyển sang reconciliation. Đây là **thay đổi ngữ nghĩa**, không chỉ một tối ưu cấu hình.

Các cơ chế điều tiết phù hợp gồm:

- **Backpressure** khi sink/state store không theo kịp nguồn.
- Quota về số khóa, bytes, timers, pending join và số output đang chờ ack.
- Bounded retry và backoff cho lỗi tạm thời; không retry vô hạn trong RAM.
- State backend/spill ra đĩa khi cần, có checkpoint và giới hạn storage.
- Phân vùng theo key, quan sát skew/hot key, điều chỉnh workload.

**Không được tự xóa window state đang còn trách nhiệm nhận late event** chỉ vì heap sắp đầy. Nếu không thể tiếp tục đúng, fail an toàn và giữ khả năng replay/recovery tốt hơn âm thầm phát kết quả thiếu dữ liệu.

## 15. Batch, streaming và phân tán có cách dùng watermark khác nhau

| Khía cạnh | Batch hữu hạn | Streaming liên tục | Hệ phân tán |
|---|---|---|---|
| Ranh giới đầu vào | Có snapshot/file và điểm kết thúc | Không có điểm kết thúc chung | Nhiều partition/worker tiến khác nhau |
| Sắp xếp | Có thể sort theo event-time trước khi group | Không thể đợi vô hạn để sort toàn bộ | Sort cục bộ không tạo thứ tự toàn cục |
| Watermark | Có thể mô phỏng tiến độ hoặc flush khi end-of-input | Là tín hiệu thời gian quan trọng để trigger/cleanup | Cần hợp nhất tiến độ, xử lý idle và rescale |
| Dữ liệu đến muộn | Có thể nạp lại snapshot/cập nhật batch | Cần allowed lateness và correction path | Có thể lệch do một partition chậm |
| Trạng thái | Accumulator của các chunk/cửa sổ | Keyed/window state kéo dài | State ownership, backend, checkpoint |
| Recovery | Chạy lại trên snapshot cố định | Restore state + source offsets + timers | Khôi phục watermark/state theo partition tương thích |

**Batch:** nếu input hoàn toàn hữu hạn và đã chốt, ta có thể đọc đủ, sort hoặc group theo eventTime rồi phát một kết quả cuối. Có thể dùng một tín hiệu **end-of-input** để flush cửa sổ còn lại. Điều này khác với việc một partition streaming chỉ tạm không có event.

**Streaming:** watermark thường là tín hiệu không thể thiếu cho event-time window và join; nó đi cùng các chính sách trigger, allowed lateness, checkpoint và source replay.

**Phân tán:** watermark qua một phép shuffle/operator nhiều input cần tôn trọng tiến độ của các nguồn upstream có thể ảnh hưởng đến kết quả; việc rescale và restore phải giữ state/offset/timer/watermark phù hợp, không tự nhận tiến độ lớn nhất của một worker là tiến độ toàn job.

### Watermark alignment và hot partition

Nếu một partition dẫn quá xa các partition khác, operator có thể phải giữ nhiều cửa sổ/changelog pending vì watermark chung chưa tiến. Một số framework hỗ trợ **watermark alignment** để làm chậm nguồn nhanh, giới hạn chênh lệch tiến độ event-time. Đây là công cụ giảm áp lực state nhưng có đánh đổi throughput; không thay thế việc kiểm trễ nguồn và thiết kế partition.

### Sự kiện sai timestamp làm watermark nhảy quá xa

Nếu nguồn gửi `eventTime=2099` do lỗi parse hoặc đơn vị giây/mili-giây bị nhầm, candidate watermark có thể tiến quá xa. Hậu quả: cửa sổ gần hiện tại phát FINAL, state bị cleanup, các sự kiện bình thường đến sau bị phân loại TOO_LATE. Nên:

1. Parse timestamp thành `Instant` có kiểm tra và đúng đơn vị.
2. Kiểm khoảng thời gian hợp lý so với nguồn và business context.
3. Cách ly bản ghi nằm ngoài miền cho phép thay vì đưa ngay vào bộ phát watermark.
4. Gắn metric cho future-skew và cảnh báo có thể truy vết.
5. Không cố lùi watermark sau khi đã phát; cần quy trình backfill/correction nếu đã ảnh hưởng kết quả.

## 16. Checkpoint và tính bền vững của tiến độ sự kiện

Watermark là **tiến độ logic**. Khi crash, operator có thể phải khôi phục:

| Thành phần | Vì sao cần khôi phục cùng phạm vi? |
|---|---|
| Source partition offsets | Biết vị trí replay/thông điệp nào có thể quay lại |
| Watermark hoặc state của watermark generator | Tránh phát tiến độ không tương thích sau restart |
| Window/keyed accumulators | Không mất đóng góp đã xử lý |
| Event-time timers | Kích hoạt trigger/cleanup đúng mốc khi restore |
| Seen-event IDs hoặc version state | Replay không nhân tổng hoặc ghi lùi entity |
| Output emission versions/commit markers | Sink nhận ra bản ghi lại của INITIAL/UPDATE/FINAL |
| Schema/normalization version | Chạy lại không làm đổi khóa hoặc đơn vị |

**Checkpoint hoàn tất** theo runtime thường có bảo đảm về state và source progress, nhưng không mặc nhiên bao trùm **sink bên ngoài**. Ví dụ:

```text
Event -> cập nhật window state
      -> phát UPDATE vào sink
      -> crash trước khi checkpoint/offset bền

Restart -> replay event
        -> có thể phát lại UPDATE
```

Nếu sink append một dòng tổng mới mỗi lần, replay tạo số liệu trùng. Cần `UPSERT` theo khóa cửa sổ và version, transactional sink hoặc side effect idempotent. Khi timeout, không thể mặc định “sink chưa ghi”; phải retry theo idempotency key hoặc tra commit marker.

### Watermark tiến nhưng dữ liệu đích chưa được xác nhận

Không đồng nghĩa “watermark đã qua 10:07” với “báo cáo 10:00–10:05 đã ghi bền”. Timer có thể chạy và tạo kết quả trong RAM nhưng sink vẫn lỗi. Bất biến phục hồi phải đảm bảo **đầu ra tương ứng** hoặc một quyền sở hữu retry bền đã được xác nhận trước khi tiến độ nguồn/checkpoint được coi an toàn theo giao thức đã chọn.

## 17. Kiểm thử watermark ở các ranh giới quan trọng

Một bộ test tốt cần tiêm **sự kiện, watermark và trạng thái idle** riêng lẻ để phân biệt lỗi tính tiến độ với lỗi cửa sổ.

| Ca kiểm thử | Tình huống | Kỳ vọng |
|---|---|---|
| Chưa đủ nguồn | A có event, B active chưa có event | Watermark chung chưa nhảy qua B |
| Cùng partition sai thứ tự | Thấy 10:07 rồi event 10:03 | Max event-time không giảm; watermark không lùi |
| Hai partition | A=10:06, B=10:02 | Operator giữ min của active inputs |
| Partition idle | B được xác nhận idle | Có thể tiến theo A mà không tự coi end-of-input |
| Partition resume | B gửi event cũ sau khi idle | Watermark không lùi; event được xét theo lateness |
| Tất cả idle | Không còn partition active | Không tự phát `Instant.MAX` như nguồn đã hết |
| Out-of-order bound | Tăng `\Delta` từ 1 lên 3 phút | Candidate watermark tiến chậm hơn với cùng dữ liệu |
| Future timestamp | Một bản có eventTime vượt miền hợp lý | Reject/quarantine; không đẩy watermark bừa |
| Window `[start,end)` | Event đúng tại `end` | Thuộc cửa sổ tiếp theo |
| Ngay trước `end` | Watermark `end - 1 ms` | Window còn OPEN theo policy ví dụ |
| Watermark đúng `end` | Trigger đầu tiên | Phát INITIAL, có thể giữ state |
| Watermark giữa end và close | Event cũ chưa từng xử lý | Cho late update nếu còn hạn |
| Late first arrival | Key mới xuất hiện sau trigger nhưng trước close | Nhận và phát kết quả theo chính sách |
| Đúng tại close | Watermark `end + L` | CLOSED theo quy tắc `>=` của bài |
| Quá hạn | Event của window đã đóng | Side output/reconcile, không tái tạo accumulator cũ |
| Gửi lại cùng event | Cùng identity/payload khi window còn mở | Không cộng lại; dedup riêng |
| Watermark nhảy xa | Tiến một bước qua end và close | Không phát các bản tổng mâu thuẫn/đúp |
| Session merge | Event muộn nối hai session | Merge state, update/retract output đã phát |
| Join hai nguồn | Một phía chậm, phía kia nhanh | Không finalize unmatched trước điều kiện join |
| Crash sau output | Sink đã commit, checkpoint chưa bền | Replay idempotent |
| Rescale | Key và nguồn chuyển worker | Tiến độ + state/timers được restore đúng |
| Quota state | Nhiều cửa sổ vì watermark bị chậm | Backpressure/alert, không bỏ dữ liệu không báo |

### Kiểm thử trực tiếp bằng Java 17

Sử dụng các lớp ở mục 7 và 9:

```java
WatermarkTracker test = new WatermarkTracker(
    Duration.ofMinutes(1)
);
test.register("A");
test.register("B");

test.observe("A", t0.plusSeconds(420)); // A=10:07
if (!test.watermark().equals(Instant.MIN)) {
    throw new AssertionError("Uninitialized B must hold progress");
}

test.observe("B", t0.plusSeconds(180)); // B=10:03
if (!test.watermark().equals(t0.plusSeconds(120))) {
    throw new AssertionError("Min active watermark is wrong");
}

test.setIdle("B", true);
if (!test.watermark().equals(t0.plusSeconds(360))) {
    throw new AssertionError("Idle exclusion did not advance");
}

test.observe("B", t0.plusSeconds(60)); // event cũ, B active
if (!test.watermark().equals(t0.plusSeconds(360))) {
    throw new AssertionError("Published watermark must not regress");
}

WindowPhase status = WindowDeadline.phase(
    t0.plusSeconds(300),
    Duration.ofMinutes(2),
    test.watermark()
);
if (status != WindowPhase.LATE_ACCEPTED) {
    throw new AssertionError("Window should still accept late event");
}
```

Đoạn kiểm thử chỉ chứng minh chính sách ở mức **mô phỏng cục bộ**. Production cần kiểm thêm watermark do runtime/broker phát, timer được checkpoint/restore, idle detector, hành vi tại biên thời gian, source replay, full sink commit và kết quả cuối sau rescale. Khi đối soát với batch trên cùng snapshot, phải ghi rõ **late policy**: streaming có thể loại một event quá hạn trong khi batch tính lại đầy đủ; hai kết quả không thể so thẳng như thể cùng phạm vi.

## 18. Metrics và đối soát tiến độ

Không nên chỉ nhìn “watermark đang bằng mấy giờ”. Các chỉ số hữu ích:

| Chỉ số | Cách đọc |
|---|---|
| `input_event_time_max` từng partition | Event-time lớn nhất đã quan sát ở nguồn |
| `source_watermark` từng partition | Mốc tiến độ cục bộ từ policy nguồn |
| `operator_watermark` | Tiến độ sau khi hợp nhất các input active |
| `watermark_lag` | Chênh lệch thời gian đo/giám sát với watermark, phải định nghĩa rõ |
| `idle_partitions` | Các nguồn bị loại khỏi phép min vì idle |
| `late_accepted_count` | Event cũ hơn watermark nhưng được nhận vào state |
| `too_late_count` | Event bị chuyển nhánh do qua deadline |
| `window_initial_count` / `window_final_count` | Số lần phát ban đầu/chốt |
| `late_update_emissions` | Số output cần thay thế vì late event |
| `open_windows` / `window_state_bytes` | Áp lực state theo key/cửa sổ |
| `event_time_skew_rejects` | Timestamp sai hoặc vượt miền cho phép |
| `checkpoint_duration` / `restore_failures` | Rủi ro khôi phục và mất tiến độ |
| `sink_commit_lag` / `backpressure_time` | Vì sao kết quả phát chưa bền hoặc output bị chậm |

Nên lưu `pipelineVersion`, cấu hình watermark generator, `\Delta`, `L`, schema version, timezone, source snapshot/log range và những lần thay đổi chính sách. **Watermark lag** cần được diễn giải cùng backlog/idle: một watermark 10 phút sau giờ hiện tại có thể là bất thường, nhưng một nguồn batch đang phát dữ liệu lịch sử năm trước cũng có thể có watermark năm trước theo chủ đích.

### Tỷ lệ too-late cần mẫu số đúng

Ví dụ muốn đánh giá chất lượng nguồn:

```text
tooLateRate = tooLateEvents / validFirstSeenEvents
```

Nếu mẫu số đếm **lượt nhận** kể cả replay còn tử số đếm **event identity mới**, tỷ lệ không còn phản ánh đúng phạm vi. Nên phân biệt `delivery_attempts`, `unique_events_accepted`, `redeliveries`, `invalid_timestamp`, `late_accepted` và `too_late` theo các nhánh rời nhau hoặc công bố metric chồng lấn. Không dùng cùng một bản giao lại để tăng cả hai nhóm mà vẫn kỳ vọng tổng nhánh bằng số lượt nhận.

## 19. Checklist trước khi triển khai

1. **Event-time nguồn ở đâu?** Có đúng đơn vị, timezone, độ phân giải và được validate không?
2. **Nguồn phát watermark tường minh hay ước lượng?** Nếu dùng `maxObserved - \Delta`, `\Delta` xuất phát từ số liệu độ trễ nào?
3. **Watermark có bảo đảm tiến đơn điệu?** Có tình huống restart/rescale làm lùi không?
4. **Nhiều partition được hợp nhất thế nào?** Có lấy min các input liên quan thay vì lấy max của nguồn nhanh nhất không?
5. **Idle được xác định thế nào?** Khi partition trở lại với event cũ, kết quả và watermark ra sao?
6. **End-of-input khác idle ở đâu?** Có cơ chế flush cuối batch mà không làm giả tín hiệu streaming không?
7. **Window** dùng tumbling, sliding, session hay global? Khoảng `[start,end)` và ranh giới thực thi đã được test chưa?
8. **Trigger đầu tiên, allowed lateness và FINAL** có quy tắc cụ thể không? State giữ đến khi nào?
9. **Late event còn hạn** có sửa output được không? Sink có keyed upsert/retraction/version đúng không?
10. **Too-late event** có side output, historical correction/backfill hay chính sách loại có ghi nhận không?
11. **Identity và revision** có được kiểm độc lập với watermark để không cộng replay/ghi lùi CDC không?
12. **Temporal join** có dùng watermark cả hai phía và giữ pending đến đúng deadline không?
13. **Checkpoint** có lưu state, offsets, timers và output version, phối hợp sink idempotency không?
14. **Tài nguyên** có quota state, xử lý partition chậm, backpressure, hot key và cảnh báo watermark lag không?
15. **Kiểm thử** đã bao gồm timestamp tương lai bất thường, watermark nhảy xa, idle-resume, late first arrival, crash/replay và rescale chưa?

**Kết luận:** watermark là **mốc tiến triển của thời gian sự kiện** để một pipeline có thể đưa ra quyết định khi dữ liệu đến không theo thứ tự và luồng không có điểm kết thúc. Hãy thiết kế cách sinh watermark có căn cứ, hợp nhất tiến độ đúng giữa các partition, phân biệt idle với end-of-input, và xác định rõ trigger, allowed lateness và thời hạn state. Khi gắn watermark với **danh tính event, phiên bản thay đổi, bù trừ kết quả, checkpoint và idempotent sink**, pipeline DATA_PROCESSING có thể tính toán theo event-time với độ trễ hợp lý mà vẫn phát hiện, giải thích và xử lý được các sự kiện đến muộn hoặc sai thứ tự.
