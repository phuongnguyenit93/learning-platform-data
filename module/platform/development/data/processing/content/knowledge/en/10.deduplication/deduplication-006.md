# Khử trùng lặp theo khoảng thời gian và giới hạn trạng thái

Trong một pipeline dữ liệu, cùng một sự kiện có thể đến nhiều lần do producer gửi lại, consumer khôi phục sau lỗi, đọc lại một batch hoặc cơ chế giao nhận *at-least-once*. Nếu mỗi lần đến đều làm tăng bộ đếm hoặc cộng thêm doanh thu, kết quả tổng hợp sẽ sai. Cách đơn giản là nhớ mọi định danh đã thấy và bỏ các bản ghi trùng. Tuy nhiên, với luồng chạy liên tục, tập định danh này sẽ tăng không giới hạn nếu không có chính sách thời gian lưu giữ.

**Khử trùng lặp theo khoảng thời gian** (time-bounded deduplication) đặt ra một hợp đồng: những bản ghi nào được coi là trùng, trong phạm vi thời gian nào, dựa trên loại thời gian nào, và điều gì xảy ra khi dữ liệu đến muộn hoặc trạng thái đã hết hạn. **Giới hạn trạng thái** (bounded state) đảm bảo bộ nhớ, dung lượng lưu trữ hoặc số phần tử đang theo dõi không tăng mãi theo thời gian.

Bài này thuộc chương **Khử trùng lặp** của module **DATA_PROCESSING**. Nội dung gắn trực tiếp với thiết kế pipeline chuẩn hóa, lọc, biến đổi, gom nhóm, join và tổng hợp bằng Java Collections, Stream API, đồng thời làm rõ cách áp dụng cho batch, streaming và hệ phân tán với cửa sổ thời gian, trạng thái, điều tiết tải, lỗi và kiểm chứng kết quả.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Xác định **khóa nhận diện bản ghi trùng** và phân biệt việc gửi lại cùng sự kiện với một sự kiện nghiệp vụ mới.
2. Phân biệt dedup toàn bộ dữ liệu, dedup trong **cửa sổ cố định** và dedup trong **khoảng thời gian trượt**.
3. Giải thích khác biệt giữa *event time*, *processing time*, watermark, độ trễ cho phép và TTL của trạng thái.
4. Viết một bộ khử trùng lặp minh họa bằng Java 17, sử dụng `Map`, `Set` và điều kiện hết hạn rõ ràng.
5. Ước lượng dung lượng state, đặt giới hạn và lựa chọn phản ứng an toàn khi chạm giới hạn.
6. Kiểm chứng rằng dedup không làm mất sự kiện hợp lệ hoặc đếm trùng khi retry, phục hồi hay xử lý song song.

## 2. Trước tiên phải định nghĩa thế nào là “trùng”

Xét luồng bán hàng có các bản ghi:

| Lần nhận | Nguồn | `eventId` | `orderId` | Loại sự kiện | Ý nghĩa |
|---:|---|---|---|---|---|
| 1 | POS | EV-101 | O-7 | CREATED | Sự kiện tạo đơn lần đầu |
| 2 | POS | EV-101 | O-7 | CREATED | Bản gửi lại của cùng sự kiện |
| 3 | POS | EV-102 | O-7 | PAID | Sự kiện thanh toán hợp lệ, khác sự kiện tạo đơn |
| 4 | CRM | EV-101 | O-8 | CREATED | Có thể là sự kiện khác vì thuộc nguồn khác |

Nếu hợp đồng định nghĩa `(sourceSystem, eventId)` là định danh sự kiện duy nhất, bản ghi thứ hai là trùng của bản ghi thứ nhất, còn bản ghi thứ ba và thứ tư phải được giữ.

Nếu chỉ dedup theo `orderId`, bản ghi **PAID** hợp lệ sẽ bị loại vì cùng đơn hàng `O-7`. Một đơn hàng có thể trải qua nhiều trạng thái và mỗi lần thay đổi có thể là sự kiện cần xử lý.

### Ba kiểu nhận diện thường gặp

| Cách nhận diện | Khóa ví dụ | Ưu điểm | Điều kiện và rủi ro |
|---|---|---|---|
| **Theo ID sự kiện** | `(sourceSystem, eventId)` | Rõ ràng nếu producer cấp ID ổn định khi retry | Producer không được cấp ID mới cho mỗi lần gửi lại |
| **Theo ID nghiệp vụ và phiên bản** | `(orderId, eventType, version)` | Phù hợp các bản cập nhật có số phiên bản | Cần định nghĩa event nào là cập nhật mới hợp lệ |
| **Theo dấu vân tay nội dung** | Hash các trường đã chuẩn hóa | Dùng khi nguồn không cung cấp ID đáng tin cậy | Hai sự kiện hợp lệ giống nội dung có thể bị gộp; hash có thể va chạm |

**Không nên mặc định “hai dòng giống nhau” là một sự kiện.** Hai lần mua sản phẩm giống nhau, cùng số tiền, cùng khách hàng vẫn có thể là hai giao dịch hợp lệ. Ngược lại, bản gửi lại có thể thay đổi trường kỹ thuật như `receivedAt` hoặc header; so sánh toàn bộ record sẽ không phát hiện trùng.

Khóa phải thể hiện đúng **phạm vi duy nhất**: theo nguồn, tenant, loại sự kiện hoặc phiên bản khi cần. Nếu mã `eventId` bị thiếu, không gộp tất cả bản ghi thiếu ID vào chung một khóa rỗng; hãy báo dữ liệu không hợp lệ hoặc dùng một chính sách thay thế đã được nghiệp vụ phê duyệt.

## 3. Vì sao khử trùng lặp không thể giữ state mãi?

Trong một batch hữu hạn, ta có thể dùng `HashSet` để lưu các khóa đã xuất hiện. Với stream chạy lâu dài, mỗi khóa mới lại thêm một entry:

```text
Ngày 1:  100.000 eventId mới   -> 100.000 khóa cần nhớ
Ngày 2:  100.000 eventId mới   -> 200.000 khóa nếu chưa dọn
Ngày 30: 100.000 eventId/ngày -> 3.000.000 khóa nếu chưa dọn
...
```

State không chỉ chiếm chỗ của chuỗi ID: mỗi entry còn có object, bộ băm, metadata, thời gian hiệu lực và overhead của hệ lưu trữ. State lớn có thể gây GC, truy cập chậm, checkpoint dài, khôi phục lâu hoặc cạn RAM/đĩa.

Để giới hạn trạng thái, phải trả lời:

- **Một bản gửi lại muộn đến mức nào vẫn cần bị coi là trùng?** Ví dụ trong vòng 2 giờ từ thời điểm sự kiện.
- **Dựa trên đồng hồ nào?** Thời điểm sự kiện hay thời điểm bộ xử lý nhìn thấy bản ghi?
- **State được dọn khi nào?** Khi cửa sổ đóng, sau TTL hay khi đã có tín hiệu tiến độ thời gian?
- **Dữ liệu xuất hiện sau khi hết hạn thì sao?** Bỏ là quá muộn, cho đi như sự kiện mới, hay chuyển sang đối soát riêng?
- **Nếu tần suất đầu vào vượt dự toán thì sao?** Tạm ngừng nguồn, tăng dung lượng state, dùng state ngoài bộ nhớ hay từ chối xử lý có kiểm soát?

Giới hạn theo **thời gian lưu** giúp state không tồn tại vô hạn, nhưng không bảo đảm một trần RAM tuyệt đối nếu lưu lượng hoặc số ID phân biệt có thể tăng đột biến. Cần giới hạn bổ sung theo **số khóa/byte** hoặc thiết kế lưu trữ có khả năng mở rộng.

## 4. Ba ngữ nghĩa thời gian phải phân biệt

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| **Event time** | Thời điểm nghiệp vụ ghi nhận sự kiện xảy ra | `2026-11-29T10:01:00Z` trong payload |
| **Processing time** | Thời điểm worker thực sự xử lý bản ghi | Worker đọc sự kiện lúc 10:07 |
| **Watermark** | Tín hiệu tiến độ event time mà engine dùng để quyết định cửa sổ có thể chốt theo chính sách | Watermark đạt 10:05 |

Nếu sự kiện xảy ra lúc 10:01 nhưng mạng chậm khiến worker xử lý lúc 10:07, cách dedup theo event time và theo processing time có thể cho kết quả khác nhau.

### Processing-time TTL

Với TTL 10 phút tính theo thời gian xử lý, ta có thể lưu lần đầu thấy `eventId` tại 10:07 và hết hạn lúc 10:17. Cơ chế này dễ triển khai nhưng phụ thuộc lịch xử lý, backlog và retry. Cùng nguồn dữ liệu nếu chạy lại vào ngày khác có thể không có cùng kết quả nếu không bảo toàn trạng thái.

Phải định nghĩa TTL được tính từ **lần chấp nhận đầu**, **lần thấy gần nhất**, hay **lần trùng gần nhất**. Nếu cứ gặp bản gửi lại lại gia hạn TTL, một ID liên tục bị gửi lại có thể tồn tại trong state rất lâu.

### Event-time window và allowed lateness

Với cửa sổ event time `[10:00, 10:05)`, bản ghi có `eventTime = 10:04:59` thuộc cửa sổ đó; bản ghi tại đúng 10:05 thuộc cửa sổ kế tiếp.

Nếu cho phép đến muộn thêm 2 phút, ta có thể đặt quy tắc **cửa sổ hết hạn khi watermark đạt 10:07**. Một sự kiện thuộc cửa sổ [10:00, 10:05) tới lúc watermark = 10:06 còn có thể được kiểm tra trùng; khi watermark đạt 10:07, state của cửa sổ đó được dọn và sự kiện đến sau phải đi theo chính sách *too late*.

Watermark không phải thời gian hệ thống và cũng không khẳng định chắc chắn mọi sự kiện cũ đã đến. Đây là tín hiệu tiến độ dựa trên chính sách của engine; sự kiện đến muộn vẫn có thể xảy ra, vì vậy kết quả của chúng phải được định nghĩa rõ.

## 5. Dedup trong cửa sổ cố định và khoảng trượt

Hai thiết kế này **không tương đương**.

### 5.1. Cửa sổ cố định (tumbling window)

Chia trục thời gian thành các khoảng liên tiếp, không chồng nhau, ví dụ:

```text
10:00          10:05          10:10
  |-------------|---------------|
       W0                W1

POS/EV-9 tại 10:04:59 -> khóa (W0, POS, EV-9)
POS/EV-9 tại 10:04:59 -> trùng trong W0
POS/EV-9 tại 10:05:01 -> khóa (W1, POS, EV-9), được xét là mới
```

Thường lưu `Set<EventKey>` cho từng cửa sổ. Khóa dedup thực tế là `(windowStart, sourceSystem, eventId)`. Khi cửa sổ hết hạn theo watermark và allowed lateness, toàn bộ state của cửa sổ có thể được xóa.

**Ưu điểm:** đơn giản, dễ gắn với tổng hợp theo cửa sổ, dọn state theo bucket rõ ràng.

**Giới hạn:** hai bản gửi lại nằm hai bên ranh giới cửa sổ **không bị coi là trùng**, dù cách nhau chỉ vài giây. Đây là hệ quả của hợp đồng cửa sổ, không phải lỗi mã nguồn. Nếu nghiệp vụ yêu cầu nhận diện trùng xuyên ranh giới, cần cách khác.

### 5.2. Khoảng thời gian trượt (rolling dedup horizon)

Ví dụ nghiệp vụ yêu cầu: *cùng `eventId` xuất hiện trong vòng 10 phút kể từ lần đầu được chấp nhận thì chỉ tính một lần*, bất kể ranh giới 5 phút.

Ta phải lưu trạng thái cho mỗi ID và so sánh thời điểm theo một quy tắc thống nhất. Với event time, bản ghi có thể đến **không đúng thứ tự**, nên chỉ lưu “lần gần nhất” và so sánh một chiều có thể sai: một sự kiện đến muộn có timestamp nhỏ hơn có thể bị bỏ qua hoặc làm thay đổi mốc thời gian được nhớ. Tùy hợp đồng, có thể phải lưu một tập mốc thời gian, giữ mốc chấp nhận đầu tiên trong một phiên xử lý, hoặc dùng hệ thống state hỗ trợ interval/timer.

**Ví dụ:** bản A lúc 10:04:59 và bản gửi lại lúc 10:05:01 phải bị gộp nếu hợp đồng là rolling horizon 10 phút; tumbling 5 phút sẽ không gộp.

| Tiêu chí | Tumbling window | Rolling horizon / TTL theo ID |
|---|---|---|
| Khóa state | `(window, eventId)`, có thể kèm nguồn | `eventId` hoặc khóa nghiệp vụ đầy đủ |
| Ranh giới | Cố định theo lịch cửa sổ | Gắn với thời điểm gốc hoặc lần thấy theo chính sách |
| Trùng qua ranh giới cửa sổ | Có thể không phát hiện | Có thể phát hiện trong horizon |
| Dọn state | Theo thời điểm đóng cửa sổ | Theo hết hạn của từng khóa |
| Event đến không đúng thứ tự | Xử lý nhờ watermark/lateness của cửa sổ | Cần thiết kế kỹ quy tắc so sánh và timer |
| Khả năng tái lập | Tốt nếu event time, watermark và policy cố định | Tùy loại thời gian, chính sách cập nhật TTL và replay |

Một dạng khác là **sliding windows** chồng nhau trong hệ xử lý cửa sổ. Không đồng nhất nó với rolling TTL theo ID: một sự kiện có thể tham gia nhiều cửa sổ, và phải chỉ rõ mục tiêu dedup là trên từng cửa sổ hay trên toàn khoảng thời gian trượt.

## 6. Ví dụ batch hữu hạn với Java Collections và Stream API

Với dữ liệu batch vừa bộ nhớ, `LinkedHashMap` giúp lấy **lần xuất hiện đầu tiên theo thứ tự List**, đồng thời giữ thứ tự của các phần tử được chọn:

```java
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

record BatchEvent(String source, String eventId, long amountCents) {}
record EventKey(String source, String eventId) {}

List<BatchEvent> input = List.of(
        new BatchEvent("POS", "EV-101", 1200),
        new BatchEvent("POS", "EV-101", 1200), // Gửi lại
        new BatchEvent("POS", "EV-102", 500),  // Sự kiện mới
        new BatchEvent("CRM", "EV-101", 900)   // Khác nguồn
);

Map<EventKey, BatchEvent> firstById = new LinkedHashMap<>();
for (BatchEvent event : input) {
    if (event.source() == null || event.eventId() == null
            || event.source().isBlank() || event.eventId().isBlank()) {
        throw new IllegalArgumentException("Thiếu khóa sự kiện");
    }
    firstById.putIfAbsent(
            new EventKey(event.source(), event.eventId()), event);
}

List<BatchEvent> kept = List.copyOf(firstById.values());
System.out.println(kept.size()); // 3
System.out.println(input.size() - kept.size()); // 1 bản trùng
```

`putIfAbsent()` chọn bản ghi đầu được duyệt cho mỗi khóa. Nếu chính sách là **giữ bản ghi mới nhất theo event time**, cần comparator và quy tắc hòa điểm rõ ràng, không được dùng `putIfAbsent()` rồi mô tả là “giữ mới nhất”.

`Stream.distinct()` thường dùng `equals()/hashCode()` để so sánh phần tử. Với `record BatchEvent` ở trên, hai bản ghi cùng ID nhưng khác `amountCents` sẽ **không bằng nhau** theo `equals()`; nếu hợp đồng nghiệp vụ nói chúng trùng theo `EventKey` thì `distinct()` trên toàn record không đủ. Ngoài ra, `distinct()` trên một stream không giới hạn có thể phải giữ trạng thái tăng liên tục; nó không tự có TTL hoặc watermark.

Từ góc độ bộ nhớ, map batch cần khoảng `O(D)` entry cho `D` khóa phân biệt, chưa kể danh sách đầu vào. Với batch rất lớn, đọc theo chunk và lưu khóa trong state bền vững hoặc chia partition phù hợp; khử trùng lặp riêng từng chunk **không** loại được bản trùng nằm ở hai chunk.

## 7. Java 17: bộ dedup theo event-time window có giới hạn state

Ví dụ sau cố ý mô tả **một đơn vị xử lý trong một JVM**, nhận watermark từ bên ngoài. Nó không tự tính watermark dựa trên đồng hồ hoặc lấy sự kiện mới nhất làm watermark. Thuật toán lưu các khóa đã chấp nhận cho từng cửa sổ 5 phút, cho phép trễ 2 phút và đặt trần số entry đang hoạt động.

Các trạng thái trả về:

- `ACCEPTED`: khóa chưa thấy trong cửa sổ còn hợp lệ; được xử lý tiếp.
- `DUPLICATE`: đã thấy đúng khóa trong cửa sổ đó; bỏ đóng góp trùng.
- `TOO_LATE`: cửa sổ đã đóng theo watermark và độ trễ cho phép; xử lý theo chính sách late event.
- Khi vượt `maxActiveEntries`: **phát sinh lỗi dung lượng** để caller tạm dừng/điều tiết tải hoặc chuyển sang state store khác, không xóa tùy tiện các khóa chưa hết hạn.

```java
import java.time.Duration;
import java.time.Instant;
import java.util.HashMap;
import java.util.HashSet;
import java.util.Iterator;
import java.util.Map;
import java.util.Objects;
import java.util.Set;

public class EventTimeWindowDedupDemo {
    record Event(
            String sourceSystem,
            String eventId,
            Instant eventTime,
            long amountCents
    ) {}

    record EventKey(String sourceSystem, String eventId) {}

    enum Outcome { ACCEPTED, DUPLICATE, TOO_LATE }

    static final class WindowDeduplicator {
        private final long windowSeconds;
        private final Duration allowedLateness;
        private final long maxActiveEntries;

        // windowStartEpochSecond -> các ID đã chấp nhận trong cửa sổ đó.
        private final Map<Long, Set<EventKey>> seenByWindow =
                new HashMap<>();
        private long activeEntries = 0L;
        private Instant watermark = Instant.MIN;

        WindowDeduplicator(
                long windowSeconds,
                Duration allowedLateness,
                long maxActiveEntries
        ) {
            if (windowSeconds <= 0 || maxActiveEntries <= 0
                    || allowedLateness == null
                    || allowedLateness.isNegative()) {
                throw new IllegalArgumentException("Cấu hình không hợp lệ");
            }
            this.windowSeconds = windowSeconds;
            this.allowedLateness = allowedLateness;
            this.maxActiveEntries = maxActiveEntries;
        }

        // synchronized chỉ bảo vệ state của đối tượng này trong một JVM.
        synchronized Outcome process(Event event) {
            Objects.requireNonNull(event, "event");
            Objects.requireNonNull(event.eventTime(), "eventTime");
            if (event.sourceSystem() == null
                    || event.sourceSystem().isBlank()
                    || event.eventId() == null
                    || event.eventId().isBlank()) {
                throw new IllegalArgumentException(
                        "Thiếu sourceSystem hoặc eventId");
            }

            long start = Math.multiplyExact(
                    Math.floorDiv(
                            event.eventTime().getEpochSecond(),
                            windowSeconds),
                    windowSeconds);
            Instant expiresAt = Instant.ofEpochSecond(start)
                    .plusSeconds(windowSeconds)
                    .plus(allowedLateness);

            if (!expiresAt.isAfter(watermark)) {
                return Outcome.TOO_LATE;
            }

            EventKey key = new EventKey(
                    event.sourceSystem(), event.eventId());
            Set<EventKey> seen = seenByWindow.get(start);
            if (seen != null && seen.contains(key)) {
                return Outcome.DUPLICATE;
            }

            // Không âm thầm cho bản ghi đi qua nếu state đã đầy.
            if (activeEntries >= maxActiveEntries) {
                throw new IllegalStateException(
                        "Quá giới hạn state, cần backpressure");
            }
            if (seen == null) {
                seen = new HashSet<>();
                seenByWindow.put(start, seen);
            }
            seen.add(key);
            activeEntries++;
            return Outcome.ACCEPTED;
        }

        // Watermark phải tiến không lùi; nguồn watermark do engine quản lý.
        synchronized void advanceWatermark(Instant newWatermark) {
            Objects.requireNonNull(newWatermark, "newWatermark");
            if (newWatermark.isBefore(watermark)) {
                throw new IllegalArgumentException(
                        "Watermark không được đi lùi");
            }
            watermark = newWatermark;

            Iterator<Map.Entry<Long, Set<EventKey>>> iterator =
                    seenByWindow.entrySet().iterator();
            while (iterator.hasNext()) {
                Map.Entry<Long, Set<EventKey>> window = iterator.next();
                Instant expiresAt =
                        Instant.ofEpochSecond(window.getKey())
                                .plusSeconds(windowSeconds)
                                .plus(allowedLateness);
                if (!expiresAt.isAfter(watermark)) {
                    activeEntries -= window.getValue().size();
                    iterator.remove();
                }
            }
        }

        synchronized long activeEntries() {
            return activeEntries;
        }
    }

    static Event event(String source, String id, String occurredAt) {
        return new Event(source, id, Instant.parse(occurredAt), 100);
    }

    public static void main(String[] args) {
        WindowDeduplicator dedup = new WindowDeduplicator(
                5 * 60, Duration.ofMinutes(2), 10_000);
        dedup.advanceWatermark(
                Instant.parse("2026-11-29T10:03:00Z"));

        System.out.println(dedup.process(event(
                "POS", "EV-9", "2026-11-29T10:04:59Z")));
        System.out.println(dedup.process(event(
                "POS", "EV-9", "2026-11-29T10:04:59Z")));
        System.out.println(dedup.process(event(
                "CRM", "EV-9", "2026-11-29T10:04:59Z")));
        System.out.println(dedup.process(event(
                "POS", "EV-9", "2026-11-29T10:05:01Z")));

        dedup.advanceWatermark(
                Instant.parse("2026-11-29T10:07:00Z"));
        System.out.println(dedup.process(event(
                "POS", "EV-10", "2026-11-29T10:03:00Z")));
        System.out.println("activeEntries=" + dedup.activeEntries());
    }
}
```

Kết quả:

```text
ACCEPTED
DUPLICATE
ACCEPTED
ACCEPTED
TOO_LATE
activeEntries=1
```

Giải thích:

1. POS/EV-9 ở 10:04:59 được chấp nhận trong cửa sổ `[10:00, 10:05)`.
2. Lần đến tiếp theo có cùng khóa và cùng cửa sổ nên là `DUPLICATE`.
3. CRM/EV-9 được chấp nhận vì khóa gồm cả nguồn; nó là sự kiện khác theo hợp đồng.
4. POS/EV-9 ở 10:05:01 thuộc `[10:05, 10:10)` nên vẫn được chấp nhận trong ví dụ **tumbling window**. Nếu thực tế là bản gửi lại cần loại xuyên ranh giới, phải đổi hợp đồng và thuật toán.
5. Khi watermark đạt 10:07, state của cửa sổ `[10:00, 10:05)` được dọn. POS/EV-10 mang event time 10:03 trở thành `TOO_LATE` ngay cả khi ID của nó chưa từng xuất hiện.
6. Sau khi dọn, còn một entry POS/EV-9 thuộc cửa sổ `[10:05, 10:10)`.

Ví dụ giữ `EventKey` nguyên văn; hệ thống thật có thể cần chuẩn hóa định danh trước dedup **theo hợp đồng nguồn**, chẳng hạn bỏ khoảng trắng được phép. Không tự viết hoa hay bỏ dấu một ID nếu ID đó phân biệt chữ hoa hoặc dấu. Thời điểm tương lai bất thường, timestamp thiếu múi giờ và giá trị sai định dạng cũng cần được kiểm tra ở tầng nạp/chuẩn hóa.

### Phạm vi đúng đắn của ví dụ

`synchronized` giúp tránh hai thread cùng thấy “chưa tồn tại” trên **một đối tượng**, nhưng không tạo bảo đảm atomic giữa nhiều JVM/worker. State vẫn chỉ nằm trong RAM, chưa có snapshot/checkpoint, TTL bền vững, transaction hay liên kết với việc ghi sink. Nếu tiến trình chết và đọc lại từ offset cũ, các ID đã xử lý có thể được nhận lại trừ khi state được khôi phục cùng tiến độ.

Mỗi lần cập nhật watermark, ví dụ duyệt mọi cửa sổ đang lưu; đây là cách đơn giản để hiểu cơ chế. Hệ thống lớn thường dùng timer theo cửa sổ, cấu trúc có thứ tự theo thời điểm hết hạn hoặc state backend có TTL để tránh quét toàn bộ state thường xuyên.

## 8. Ước lượng và kiểm soát dung lượng state

Số entry cần lưu phụ thuộc vào **tổng số khóa khác nhau trên các cửa sổ chưa hết hạn**, không đơn thuần vào tổng số sự kiện đã đến.

Gọi:

- `r`: tốc độ trung bình tạo **khóa dedup mới** (ID duy nhất/giây), khác với tốc độ tổng số message.
- `W`: độ dài cửa sổ.
- `L`: allowed lateness.
- `B`: dung lượng trung bình cho mỗi entry bao gồm overhead.

Để **ước lượng sơ bộ khi tốc độ ổn định**, state còn sống có thể tương ứng với dữ liệu trong khoảng khoảng `W + L` giây trước watermark, nên số entry có thể ở bậc `r × (W + L)`. Đây là một mốc lập kế hoạch, **không phải trần đảm bảo**: thời gian sống thực của từng bucket khác nhau, watermark có thể ngừng tiến, tốc độ đến có thể bùng phát và nhiều cửa sổ có thể cùng tồn tại.

Ví dụ:

```text
r = 2.000 ID mới/giây
W = 5 phút = 300 giây
L = 2 phút = 120 giây

Ước lượng theo horizon 420 giây:
2.000 × 420 = 840.000 entry

Nếu giả định 120 byte/entry (chỉ minh họa):
840.000 × 120 ≈ 100,8 MB
```

Con số 120 byte/entry **không phải kích thước thực của `HashSet`**; số byte phụ thuộc định dạng ID, JVM, hash table, serializer, metadata và state backend. Cần đo trên dữ liệu và môi trường chạy thực tế, cộng thêm biên an toàn cho traffic burst, checkpoint và GC.

### Có ít nhất ba giới hạn khác nhau

| Loại giới hạn | Mục đích | Khi chạm ngưỡng |
|---|---|---|
| Giới hạn **thời gian** | Không giữ khóa quá hạn | Dọn state theo watermark/timer/TTL |
| Giới hạn **số entry/byte** | Kiểm soát RAM/đĩa tối đa | Backpressure, spill, mở rộng state backend, hoặc từ chối có kiểm soát |
| Giới hạn **số tác vụ/đầu vào đang chờ** | Tránh producer vượt khả năng xử lý | Điều tiết poll, queue, batch hoặc parallelism |

Không được âm thầm đuổi một khóa **chưa hết hạn** chỉ để nhường RAM rồi tiếp tục xử lý như không có gì xảy ra: bản gửi lại của khóa ấy sẽ bị nhận nhầm là mới. Nếu bắt buộc phải loại sớm, phải thừa nhận thay đổi hợp đồng dedup, hoặc đưa dữ liệu sang một bộ nhớ chính xác khác.

### Exact state và cấu trúc xác suất

`HashSet`/keyed state chính xác có thể đưa ra quyết định đúng theo khóa đã lưu. **Bloom filter** dùng ít bộ nhớ hơn nhưng có khả năng **false positive**: khóa mới bị báo “đã thấy”. Nếu dùng trực tiếp để loại sự kiện, hệ thống có thể mất dữ liệu hợp lệ. Với số liệu tài chính hoặc nghiệp vụ không được mất bản ghi, có thể dùng filter như lớp **tiền kiểm** rồi đối chiếu với state chính xác trước khi bỏ, hoặc dùng state bền vững khác.

Một vài cấu trúc xác suất còn cần cơ chế xoay bucket hoặc làm mới để hỗ trợ hết hạn. Không giả định một Bloom filter thông thường tự có TTL chính xác theo khóa.

## 9. Thứ tự xử lý trong pipeline: chuẩn hóa, dedup, join và tổng hợp

```mermaid
flowchart TD
    A[Nhận bản ghi từ file / message] --> B[Giải mã và kiểm tra schema]
    B --> C[Chuẩn hóa các trường cấu thành khóa dedup]
    C --> D{Khóa hợp lệ?}
    D -->|Không| E[Quarantine / error metric]
    D -->|Có| F[Kiểm tra thời gian và điều kiện quá muộn]
    F --> G{Đã thấy khóa trong phạm vi?}
    G -->|Có| H[Đếm duplicate, không đóng góp thêm]
    G -->|Chưa| I[Ghi state dedup, xử lý tiếp]
    I --> J[Filter / join / groupBy / aggregate]
    J --> K[Ghi sink và xác nhận tiến độ]
    F -->|Quá muộn| L[Late-event policy]
    E --> M[Đối soát theo trạng thái]
    H --> M
    L --> M
    K --> M
```

Sơ đồ mô tả luồng logic; trong hệ thống thật phải phối hợp **cập nhật state dedup, cập nhật state tổng hợp, ghi sink và commit offset/checkpoint** để tránh sai khi lỗi ở giữa.

### Vì sao thường dedup trước tổng hợp?

Giả sử hai message trùng ID cùng mang `amountCents = 1200`. Nếu cộng tiền trước rồi mới phát hiện trùng, tổng có thể là 2400 thay vì 1200. Tương tự, dedup thường cần chạy trước các phép đếm, cộng, join nhiều-nhiều hoặc tạo side effect, khi hợp đồng yêu cầu mỗi sự kiện chỉ đóng góp một lần.

Tuy nhiên, vị trí dedup phụ thuộc **khóa nghiệp vụ**:

- Nếu cần dedup theo ID **sự kiện gốc**, làm trước các phép biến đổi có thể phân tách một sự kiện thành nhiều bản ghi.
- Nếu `flatMap` tạo ra nhiều dòng hợp lệ từ một sự kiện, không dedup từng dòng bằng ID gốc trừ khi đã thêm định danh cho các phần tử con. Nếu không, các dòng con khác nhau sẽ bị coi là trùng.
- Nếu mỗi bản cập nhật đơn hàng là sự kiện mới, không dedup chỉ theo `orderId` trước khi cập nhật trạng thái.
- Nếu dữ liệu từ nhiều nguồn có cùng mã `eventId`, cần khóa kèm `sourceSystem` hoặc vùng định danh thích hợp.

### Chọn “bản nào được giữ”

Một số hệ thống chỉ cần **bỏ bản gửi lại**, nên bản đầu tiên hợp lệ trong cửa sổ được giữ. Hệ khác cần **giữ bản có version cao nhất** hoặc **bản cập nhật cuối cùng theo event time**, đây là một bài toán chọn bản ghi và cập nhật state, không còn là kiểm tra đã thấy ID thuần túy. Cần thêm comparator, xử lý out-of-order và quy tắc phát lại/upsert hoặc retraction tại sink.

## 10. Batch, streaming và xử lý phân tán

### Batch hữu hạn

Trong batch, có thể định nghĩa phạm vi dedup là **một ngày**, một tập file hoặc toàn bộ bảng nguồn. Nếu chỉ đọc từng file rồi dedup nội bộ, bản trùng nằm giữa hai file vẫn lọt. Phải thống nhất khóa và phạm vi dedup trước khi partition, hoặc thực hiện bước hợp nhất khóa giữa các partition.

Nếu chia dữ liệu theo hash của khóa dedup, mọi bản ghi cùng khóa được đưa về cùng worker để kiểm tra. Nhưng **hash partition** không tự bảo đảm thứ tự bản ghi; khi cần giữ bản đầu/mới nhất theo event time phải dùng tiêu chí chọn rõ ràng. Với input cực lớn, xem xét external sort, database unique constraint hoặc keyed state thay vì giữ tất cả ID trên heap.

### Streaming

Luồng streaming cần trả lời thời điểm dọn state và cách xử lý late event. Watermark có thể bị giữ lại nếu một partition chậm; điều này làm tăng số bucket chưa đóng. Nếu đặt processing-time TTL như cơ chế bảo vệ bộ nhớ, state có thể bị dọn **trước khi cửa sổ event-time đủ điều kiện đóng**, làm thay đổi ngữ nghĩa. Sự kết hợp watermark, allowed lateness và TTL phải được thiết kế sao cho không có khoảng trống không mong muốn.

Trong Kafka hoặc các broker tương tự, thứ tự offset được đảm bảo trong một partition theo cơ chế của hệ thống, nhưng không có thứ tự toàn cục giữa mọi partition. Offset, eventId và eventTime trả lời ba câu hỏi khác nhau. Khi consumer đổi partition hoặc cân bằng lại nhóm, keyed state và checkpoint cần được phân phối/khôi phục cùng khóa.

### Phân tán và tính atomic

Nếu hai worker cùng tra `eventId` trong hai `HashSet` độc lập, cả hai có thể báo “chưa thấy” và cùng chấp nhận bản trùng. Cần một chiến lược nhất quán:

1. **Keyed partitioning** để mọi bản ghi cùng khóa được xử lý tuần tự trên cùng operator/state owner.
2. **Kho lưu trữ với thao tác tạo nếu chưa tồn tại (atomic put-if-absent)** và TTL/phạm vi thích hợp.
3. **Ràng buộc duy nhất tại sink** cho khóa nghiệp vụ nếu sink hỗ trợ, phối hợp với xử lý retry/transaction.

Chọn cách nào phụ thuộc mức bảo đảm mong muốn, độ trễ, thông lượng và khả năng phục hồi. `ConcurrentHashMap.putIfAbsent()` chỉ giải quyết tính nguyên tử trong **cùng một JVM**, không bảo đảm các tiến trình khác nhau cùng thấy một kết quả.

## 11. Exactly-once, checkpoint và retry

Dedup theo cửa sổ **không tự tạo ra exactly-once từ đầu đến cuối**. Xét tình huống:

```text
1. Consumer nhận EV-101.
2. Bộ dedup đánh dấu EV-101 đã thấy.
3. Pipeline ghi doanh thu của EV-101 vào sink.
4. Tiến trình chết trước khi commit offset/checkpoint.
5. Consumer khởi động và đọc lại EV-101.
```

Kết quả đúng hay sai phụ thuộc state dedup đã được khôi phục **đồng bộ** với tiến độ nguồn và trạng thái sink hay chưa:

- Nếu state dedup mất nhưng sink đã ghi, phát lại có thể cộng doanh thu hai lần.
- Nếu state dedup được lưu nhưng sink chưa ghi, khôi phục sai ranh giới có thể bỏ mất doanh thu.
- Nếu sink ghi theo `eventId` bằng một thao tác idempotent/unique phù hợp, việc phát lại có thể không tạo kết quả trùng, nhưng phải kiểm chứng cả xử lý dữ liệu thay đổi và lỗi giao dịch.

Các cơ chế như checkpoint nhất quán, transaction, transactional outbox, upsert idempotent hoặc ràng buộc unique có thể hỗ trợ tùy nền tảng. Không gọi một pipeline “exactly-once” chỉ vì đã dùng `Set` hoặc loại trùng theo ID.

**Giới hạn của dedup horizon:** khi trạng thái hết hạn, cùng ID xuất hiện lại có thể được coi là mới hoặc bị phân loại quá muộn tùy hợp đồng. Nếu yêu cầu **một ID chỉ được ghi đúng một lần trong toàn bộ lịch sử**, phải có ràng buộc dài hạn/bền vững hơn, chẳng hạn bảng khóa duy nhất ở sink. Không thể vừa giữ rất ít state tạm thời vừa hứa nhận diện mọi bản trùng trong tương lai không giới hạn mà không có nguồn sự thật lâu dài.

## 12. Chính sách cho bản ghi quá muộn và state đầy

| Trường hợp | Cách xử lý khả dụng | Đánh đổi |
|---|---|---|
| Bản ghi thuộc cửa sổ đã hết hạn | Gắn `TOO_LATE`, ghi vào luồng riêng/đối soát, bỏ đóng góp theo SLA | Có thể bỏ sự kiện hợp lệ đến quá trễ; phải công khai chính sách |
| Event mới nhưng key chưa có do state bị mất | Dừng và khôi phục checkpoint, hoặc dùng state store bền vững | Khôi phục chậm nhưng giữ tính đúng đắn tốt hơn |
| Số ID duy nhất tăng đột biến | Tạm ngừng nhận, spill sang backend, mở rộng tài nguyên | Giảm throughput hoặc tăng chi phí |
| Bản gửi lại sau TTL | Chấp nhận hoặc xử lý qua kiểm tra dài hạn theo hợp đồng | Quyết định khả năng trùng sau horizon |
| Thiếu ID/ID không hợp lệ | Quarantine hoặc áp quy tắc fallback đã xác nhận | Tránh xóa nhầm mọi bản ghi thiếu ID |
| Bảng state bị lỗi khi ghi | Không ack/commit đầu vào chưa xử lý an toàn; retry có kiểm soát | Có thể xử lý lại khi hồi phục |

Lưu ý: “đủ thời gian” không đồng nghĩa “đủ bộ nhớ”. Nếu state chạm trần trước khi một cửa sổ được phép đóng, **không** dọn sớm ID còn hợp lệ rồi tiếp tục nhận dữ liệu mà không công bố thay đổi độ chính xác. Hãy đưa tải ngược về nguồn (backpressure) hoặc chọn kho state khác.

## 13. Chỉ số vận hành và kiểm chứng tính đúng

### Các chỉ số cần theo dõi

| Nhóm | Chỉ số | Mục đích |
|---|---|---|
| Đầu vào | `received_count`, `valid_count` | Biết quy mô và chất lượng đầu vào |
| Phân loại | `accepted_count`, `duplicate_count`, `too_late_count`, `invalid_count` | Đối soát từng trường hợp |
| State | `active_entries`, số cửa sổ mở, byte lưu, số lần evict | Theo dõi rò rỉ hoặc thời gian giữ state quá lâu |
| Thời gian | Watermark lag, event-time skew, phân bố độ trễ đến | Đánh giá chính sách allowed lateness |
| Quá tải | Capacity errors, backpressure duration, queue size | Tránh mất tính đúng đắn khi đầy bộ nhớ |
| Phục hồi | Checkpoint latency, restore duration, replay count | Phát hiện sai lệch khi restart |
| Đầu ra | Số sự kiện góp tổng, ID trùng ở sink, tổng tiền sau dedup | Kiểm chứng ảnh hưởng nghiệp vụ |

Đừng đặt `eventId` làm **nhãn metric** vì cardinality quá cao; thay vào đó ghi log sự kiện lỗi có kiểm soát, sampling hoặc bảng đối soát phù hợp quyền truy cập.

### Bất biến cơ bản

Với mọi record đầu vào đã được phân loại chính xác một lần trong một lượt xử lý:

```text
received = accepted + duplicate + too_late + invalid
```

Nếu record bị chặn vì hết dung lượng mà chưa có quyết định cuối, nó **chưa thuộc một trong các trạng thái hoàn tất**; cần ghi riêng `inFlight/retry` hoặc `failedCapacity` theo cách đo, không đánh dấu là accepted. Tại một ranh giới đã hoàn tất, bất biến phải bao gồm đầy đủ mọi nhánh nghiệp vụ.

Nếu hợp đồng nói một sự kiện được chấp nhận đúng một lần **trong từng cửa sổ**:

```text
Với mỗi (window, sourceSystem, eventId):
  count(accepted records có khóa đó) <= 1
```

Tổng tiền sau dedup phải bằng tổng tiền của **các sự kiện được chấp nhận**, với đúng chính sách chọn bản ghi, không nhất thiết bằng tổng tiền thô ban đầu vì dữ liệu trùng đã bị loại.

### Bộ kiểm thử cần có

| Tình huống | Kỳ vọng |
|---|---|
| Một ID gửi hai lần trong cùng cửa sổ | Lần đầu `ACCEPTED`, lần sau `DUPLICATE` |
| Cùng ID ở hai nguồn khác nhau | Không bị gộp nếu khóa có `sourceSystem` |
| Hai ID khác nhau trên cùng đơn hàng | Không bị gộp chỉ vì cùng `orderId` |
| Cùng ID ngay hai phía ranh giới cửa sổ | Hai lần `ACCEPTED` theo tumbling; xem lại nếu nghiệp vụ muốn rolling |
| Sự kiện đến muộn trước lúc cửa sổ hết hạn | Vẫn được xét dedup dựa trên state còn giữ |
| Watermark đạt đúng `windowEnd + allowedLateness` | State cửa sổ được dọn, bản mới của cửa sổ là `TOO_LATE` |
| Watermark đi lùi | Từ chối cập nhật không hợp lệ |
| `maxActiveEntries` đã đầy | Dừng/điều tiết, không tự “quên” khóa hợp lệ |
| Nhiều thread gọi trên một đối tượng | Không đồng thời chấp nhận hai bản trùng với khóa giống nhau |
| Hai worker độc lập nhận bản trùng | Cần keyed state hoặc atomic store; test end-to-end |
| Restart giữa ghi sink và commit | Khôi phục/ghi idempotent theo đúng bảo đảm |
| Bản gửi lại sau khi TTL hết | Hành vi khớp chính sách về horizon và too-late |

### Kiểm tra thử bằng ví dụ

Với output Java ở mục 7, có bốn sự kiện được phân loại khi cửa sổ còn mở: ba `ACCEPTED`, một `DUPLICATE`. Sau khi watermark tiến tới 10:07, thêm một event được phân loại `TOO_LATE`. Tổng cộng:

```text
received = 5
accepted = 3
duplicate = 1
too_late = 1
invalid = 0
5 = 3 + 1 + 1 + 0
```

State còn một entry vì cửa sổ đầu đã hết hạn. Các số đếm trên là **minh họa theo hợp đồng cửa sổ**, không khẳng định rằng cùng `eventId` chỉ được xuất hiện một lần trên toàn bộ lịch sử.

## 14. Các sai lầm phổ biến

1. **Khử trùng lặp chỉ theo `orderId`** rồi loại mất các cập nhật hợp lệ của cùng đơn hàng.
2. **Dùng `Stream.distinct()` cho luồng vô hạn** và cho rằng nó tự giới hạn bộ nhớ hoặc nhớ ID trong đúng khoảng thời gian.
3. **Nhầm event time với processing time**, dẫn tới hai lần replay cho hai kết quả khác nhau.
4. **Dùng tumbling 5 phút nhưng mong đợi nhận diện bản trùng cách nhau vài giây qua ranh giới cửa sổ**.
5. **Xóa state ngay khi cửa sổ kết thúc** trong khi vẫn còn allowed lateness.
6. **Tự phát watermark từ event time lớn nhất mà không xét nguồn chậm**, khiến bản đến trễ hợp lệ bị phân loại quá muộn.
7. **Cho rằng đặt TTL là đủ để RAM luôn nằm dưới trần**, dù lưu lượng và cardinality có thể bùng phát.
8. **Đuổi ID còn hạn khi đầy state**, rồi tiếp tục ghi sink như thể không giảm độ chính xác.
9. **Để hai worker dedup trên các map độc lập** cho cùng khóa mà không có phân vùng nhất quán hoặc thao tác atomic.
10. **Không đồng bộ dedup state, tiến độ nguồn và đầu ra**, làm retry dẫn tới cộng trùng hoặc bỏ sót.
11. **Không có chính sách cho late event hoặc ID thiếu**, tạo số liệu đẹp trên dashboard nhưng mất dữ liệu khi đối soát.
12. **Lưu vĩnh viễn mọi eventId để hứa “exactly-once”**, dù không có khả năng quản lý quy mô trạng thái và lỗi.

## 15. Bài tập vận dụng

**Bài 1 — Khóa dedup.** Một đơn hàng `O-7` có sự kiện `CREATED` (EV-1), `PAID` (EV-2) và một bản gửi lại của EV-1. Hãy chọn khóa để bỏ đúng một bản trùng mà vẫn giữ cả hai thay đổi hợp lệ. Nêu điều gì xảy ra nếu dùng `orderId`.

**Bài 2 — Ranh giới cửa sổ.** Cửa sổ tumbling 5 phút chạy từ 10:00. Cùng `eventId` xuất hiện tại 10:04:58 và 10:05:02. Theo thiết kế của mục 7, có bao nhiêu event được chấp nhận? Nếu nghiệp vụ yêu cầu cùng ID trong vòng 10 phút chỉ tính một lần, cần thay đổi hợp đồng thế nào?

**Bài 3 — Watermark và late event.** Một sự kiện có event time 10:04:00 thuộc `[10:00, 10:05)`. Với allowed lateness 2 phút, nó còn được kiểm tra trạng thái dedup khi watermark là 10:06:59 không? Khi watermark là 10:07:00 thì sao?

**Bài 4 — Giới hạn state.** Một luồng tạo 5.000 ID duy nhất/giây, cửa sổ 10 phút, allowed lateness 5 phút. Ước lượng bậc số entry cần giữ khi watermark tiến đều. Giải thích tại sao con số này chưa phải giới hạn bộ nhớ cứng và cách ứng phó với lưu lượng tăng gấp 4.

**Bài 5 — Retry và sink.** Hệ thống nhận EV-10, đánh dấu đã thấy, ghi thành công báo cáo rồi chết trước checkpoint. Tại sao một `HashSet` trong RAM không đủ ngăn doanh thu bị cộng hai lần sau restart? Đề xuất một cơ chế lưu trạng thái/ghi sink phù hợp.

**Bài 6 — Phân tán.** Hai worker cùng nhận một ID vì việc phân partition không theo khóa dedup. Hãy giải thích tình huống race condition và đề xuất chiến lược phân vùng hoặc lưu trữ nguyên tử.

**Bài 7 — Chất lượng dữ liệu.** Có 10.000 message, 9.400 accepted, 450 duplicate, 120 too-late và 30 invalid. Kiểm tra bất biến phân loại. Nếu tổng tiền thô cao hơn tổng tiền sau dedup, cần đối chiếu thêm những thông tin nào để xác định đó là kết quả đúng theo hợp đồng?

### Gợi ý cho bài 3

Cửa sổ `[10:00, 10:05)` hết hạn tại watermark **10:07:00** nếu allowed lateness = 2 phút. Tại 10:06:59, hệ thống còn giữ state và tiếp tục xét ID của sự kiện; tại đúng 10:07:00, state được dọn và sự kiện từ cửa sổ này chuyển sang chính sách `TOO_LATE`.

## 16. Ghi nhớ

Khử trùng lặp theo thời gian gồm **ba quyết định gắn chặt với nhau**: định nghĩa đúng **khóa sự kiện**, xác định **phạm vi thời gian được phép phát hiện trùng**, và quản lý **vòng đời state** theo chính sách đến muộn. Trong DATA_PROCESSING, tumbling-window dedup, rolling dedup và dedup toàn lịch sử là các hợp đồng khác nhau. Mỗi cách cần xử lý đồng bộ với phép chuẩn hóa, join, tổng hợp, checkpoint và sink.

Giới hạn thời gian lưu state giúp tránh giữ ID mãi mãi, nhưng hệ thống vẫn cần trần số entry/byte, backpressure và phương án xử lý khi đầy. Cuối cùng, phải kiểm chứng cả **số bản ghi bị loại, bản ghi bị giữ, số tiền và hành vi sau retry/replay**; một pipeline chỉ nhanh và tiết kiệm RAM mà không xác định rõ lúc nào được phép “quên” một ID thì chưa phải một pipeline khử trùng lặp đáng tin cậy.
