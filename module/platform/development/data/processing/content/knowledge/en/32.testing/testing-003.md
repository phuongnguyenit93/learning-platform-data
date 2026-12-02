# Kiểm thử trùng khóa, sai thứ tự và xung đột phiên bản

## 1. Vì sao ba loại lỗi này đặc biệt nguy hiểm?

Trong module **DATA_PROCESSING**, pipeline Java thường chuẩn hóa, lọc, biến đổi, gom nhóm, join và tổng hợp dữ liệu bằng Java Collections, Stream API hoặc một engine xử lý dữ liệu. Đầu vào thực tế có thể đến từ batch, message broker, database CDC hoặc nhiều worker phân tán. Khi ấy, **trùng khóa**, **sự kiện đến sai thứ tự** và **xung đột phiên bản** có thể làm kết quả sai dù chương trình vẫn chạy và không xuất hiện exception.

Ví dụ, hệ thống xử lý thay đổi trạng thái đơn hàng. Cùng một sự kiện được gửi lại sau timeout làm tổng tiền bị cộng hai lần; sự kiện phiên bản `v3` đến trước `v2` khiến trạng thái bị quay ngược; hai nguồn cùng phát ra `v5` với giá trị khác nhau khiến các bản sao dữ liệu không nhất quán. Cả ba trường hợp đều cần **hợp đồng dữ liệu, quy tắc giải quyết và bài kiểm thử có thể lặp lại**.

Sau bài học, người học có thể:

- Phân biệt trùng **event ID**, trùng **business key**, trùng **khóa join** và trùng **version**; biết khi nào trùng là hợp lệ.
- Kiểm thử thứ tự đến khác thứ tự nghiệp vụ, bao gồm replay, retry, dữ liệu đến muộn, cửa sổ thời gian và nhiều partition.
- Phát hiện và xử lý một version cũ, version bằng nhau nhưng payload khác nhau, event ID bị tái sử dụng và các lần cập nhật cạnh tranh.
- Viết unit test, property/metamorphic test và integration test cho batch, streaming và pipeline phân tán.
- Đưa ra tiêu chí PASS/FAIL bằng kết quả dữ liệu, invariant, metric và bằng chứng khôi phục.

## 2. Thiết kế hợp đồng dữ liệu trước khi viết test

Không thể kiểm thử “trùng khóa” nếu chưa xác định **khóa nào cần duy nhất**. Một bản ghi biến động có thể mang nhiều định danh khác nhau:

| Trường | Ý nghĩa | Quy tắc điển hình |
| --- | --- | --- |
| `eventId` | Định danh của **một sự kiện** bất biến | Hai lần nhận cùng ID phải có cùng nội dung; nếu nội dung khác là lỗi nghiêm trọng. |
| `orderId`/`entityKey` | Khóa nghiệp vụ của thực thể | Nhiều sự kiện có thể cùng khóa; chỉ trạng thái cuối cùng của projection mới duy nhất theo khóa. |
| `version` | Thứ tự cập nhật **của một thực thể** | Với cùng khóa, version lớn hơn biểu diễn trạng thái mới hơn nếu nhà phát hành cam kết version tăng đơn điệu. |
| `eventTime` | Thời điểm phát sinh sự kiện tại nguồn | Phục vụ event-time windows; không mặc định là version hoặc thứ tự phân phối. |
| `ingestTime` | Thời điểm hệ thống tiếp nhận | Phục vụ quan sát độ trễ; không chứng minh sự kiện nào mới hơn. |
| `schemaVersion` | Phiên bản cấu trúc payload | Dùng chọn schema/deserializer, **không** thay thế version nghiệp vụ. |
| `source`/`partition`/`offset` | Nguồn và vị trí đọc | Offset thường chỉ có thứ tự trong partition tương ứng, không suy ra thứ tự toàn cục. |

Ngoài ra cần thống nhất normalization của khóa: có phân biệt hoa/thường không, có trim khoảng trắng không, có chuẩn Unicode hay không, có cho phép `null`/chuỗi rỗng hay không. Chẳng hạn `"ORDER-7"` và `" order-7 "` có được coi là một khóa hay hai khóa? Câu trả lời phải được quyết định trong hợp đồng dữ liệu và được kiểm thử ở bước chuẩn hóa.

**Chọn mô hình dữ liệu đúng:** Với **event log cộng dồn** như `ItemPurchased`, mỗi sự kiện hợp lệ thường phải được áp dụng đúng một lần theo `eventId`; chỉ lấy version lớn nhất sẽ bỏ sót giao dịch. Với **snapshot/update** như `OrderBalanceChanged`, giá trị ở version lớn hơn có thể thay thế giá trị ở version cũ. Bài này dùng mô hình **snapshot theo thực thể** để minh họa reducer; phần kiểm thử tổng hợp sự kiện cộng dồn được nêu riêng.

## 3. Các bất biến cần giữ trong mọi lần chạy

Trước khi triển khai, hãy viết thành câu rõ ràng điều gì phải luôn đúng. Một pipeline snapshot thường có những bất biến sau:

1. **Đơn trị theo khóa:** projection cuối cùng có tối đa một trạng thái cho mỗi `entityKey`.
2. **Không thụt lùi version:** version đã chấp nhận của một khóa không giảm khi nhận một update cũ hơn.
3. **Idempotency:** áp dụng lại cùng một sự kiện bất biến không làm thay đổi trạng thái hoặc tổng hợp cuối cùng.
4. **Xung đột quan sát được:** hai giá trị khác nhau cho cùng `(entityKey, version)` phải sinh tín hiệu xung đột; không bị âm thầm chọn theo thứ tự đến.
5. **Tái lập kết quả:** nếu các version cho một khóa nhất quán và đã được nhìn thấy đầy đủ, hoán vị thứ tự đến không được đổi snapshot cuối cùng.
6. **Không mất bản ghi:** các bản ghi bị loại hoặc cách ly phải có lý do và bộ đếm; số lượng input phải đối soát với các nhóm kết quả phù hợp với chính sách đã chọn.

Bất biến số 5 có **điều kiện**: nếu hai sự kiện cùng version nhưng payload mâu thuẫn, việc chọn một giá trị đầu tiên và giữ nó sẽ phụ thuộc thứ tự đến. Chính sách đúng phải báo lỗi, cách ly hoặc dùng quy tắc giải quyết xung đột xác định từ trước; test không được giả định rằng mọi tập dữ liệu có thể hội tụ nếu hợp đồng chưa quy định cách hòa giải.

## 4. Lập bảng ca kiểm thử vàng (golden cases)

Với mỗi ca, tạo trạng thái khởi đầu riêng để test độc lập. Ví dụ các sự kiện có trường `(eventId, key, version, amountCents)`; tiền dùng **số nguyên đơn vị nhỏ nhất** để tránh sai khác do số thực.

| Ca | Trạng thái đầu | Sự kiện đưa vào | Kết quả kỳ vọng |
| --- | --- | --- | --- |
| T01 — lần đầu | Rỗng | `(E1, A, 1, 100)` | Tạo `A -> (v1, 100)`; `APPLIED`. |
| T02 — retry y hệt | Sau T01 | Phát lại đúng `E1` | `DUPLICATE_EVENT`; trạng thái vẫn `(v1, 100)`. |
| T03 — version mới | `A=(v1,100)` | `(E2, A, 2, 150)` | `APPLIED`; trạng thái thành `(v2,150)`. |
| T04 — đến muộn | `A=(v2,150)` | `(E3, A, 1, 100)` | `STALE`; không quay về v1. |
| T05 — cùng version, khác payload | `A=(v2,150)` | `(E4, A, 2, 999)` | `VERSION_CONFLICT`; báo lỗi và giữ nguyên trạng thái cho tới khi được hòa giải. |
| T06 — trùng ID nhưng đổi payload | Đã thấy `(E2,A,2,150)` | `(E2, A, 2, 151)` | `EVENT_ID_COLLISION`; không được coi là retry hợp lệ. |
| T07 — cùng version, cùng giá trị | `A=(v2,150)` | `(E5, A, 2, 150)` | `REDUNDANT_VERSION` theo policy projection; không thay đổi trạng thái. |
| T08 — nhiều khóa | `A=(v2,150)` | `(E6, B, 1, 200)` | B được cập nhật, A giữ nguyên. |
| T09 — version có khoảng trống | `A=(v1,100)` | `(E7, A, 3, 170)` | Phải theo policy: snapshot có thể nhận v3; event-log yêu cầu đủ v2 có thể phải buffer hoặc báo thiếu. |
| T10 — khóa không hợp lệ | Bất kỳ | `key=null` hoặc rỗng | Validation fail/quarantine, không tạo nhóm khóa `null`. |

Một bảng golden chỉ hữu ích khi lưu **input**, **expected snapshot**, **expected result code**, **số bản ghi lỗi/cách ly** và chính sách đang được kiểm thử. Đừng ghi PASS chỉ vì job không crash.

## 5. Kiểm thử trùng khóa: phân biệt các loại trùng

### 5.1. Trùng event ID do retry/replay

Trong hệ thống có retry, consumer restart hoặc giao hàng *at-least-once*, cùng một message có thể được đọc nhiều lần. Trường hợp này là **giao hàng lặp**, không nhất thiết là dữ liệu nguồn sai. Muốn idempotent, kiểm thử phải chứng minh:

- Đọc lại sự kiện giống hệt giữ nguyên kết quả; counter của duplicate tăng theo chính sách.
- Đọc lại sự kiện sau restart/checkpoint vẫn không làm cập nhật lần thứ hai.
- Hai message mang cùng `eventId` nhưng payload khác được báo **ID collision**.
- Dedup key không bị làm mất chỉ vì reset bộ nhớ; nếu dùng TTL/window, phải nêu rõ giới hạn đảm bảo khi sự kiện được gửi lại sau TTL.

Ví dụ với pipeline cộng dồn tiền: nhận giao dịch `E9` trị giá 100 hai lần mà tổng tăng 200 là lỗi. Khử trùng theo `orderId` cũng sai nếu một đơn hàng có nhiều giao dịch khác nhau. Cần dùng khóa phù hợp như `eventId` hoặc idempotency key của nghiệp vụ.

### 5.2. Trùng business key là điều bình thường trong chuỗi cập nhật

Hai bản cập nhật `(E10, A, v1, 100)` và `(E11, A, v2, 150)` có cùng `A` nhưng không phải duplicate. Nếu dùng `Stream.distinct()` trên toàn record, chúng vẫn khác nhau; nếu `distinct()` trên `orderId` rồi giữ record đầu tiên, ta có thể làm mất v2. Muốn lấy snapshot cuối, reducer phải so version và xử lý trường hợp bằng version.

Trong Java, đoạn code dưới đây có hành vi cần chủ động kiểm thử:

```java
// Khi hai phần tử có cùng key, toMap không có merge function sẽ ném
// IllegalStateException. Đây là tín hiệu hữu ích để phát hiện khóa trùng
// nếu hợp đồng yêu cầu mỗi key chỉ xuất hiện một lần trong batch.
Map<String, Order> unique = orders.stream()
    .collect(Collectors.toMap(Order::id, Function.identity()));
```

`(oldValue, newValue) -> newValue` là merge function phổ biến nhưng chọn **bản ghi đến sau**, nên không thích hợp làm chính sách lấy version mới nhất khi input không có thứ tự ổn định. Trong parallel stream, không dựa vào cách encounter order hoặc quá trình gộp của collector để giải quyết xung đột nghiệp vụ. Nếu cần hợp nhất bằng `toMap`, merge function phải có tính chất phù hợp, kết quả độc lập thứ tự với dữ liệu hợp lệ và có chiến lược báo lỗi cho trường hợp xung đột.

### 5.3. Trùng khóa join tạo ra nhiều hàng ngoài dự kiến

Giả sử `orders` có một dòng cho `orderId=O1`, còn `customers` có hai dòng cho `customerId=C1`. Join theo `customerId` có thể nhân thành hai dòng cho O1; tổng doanh thu sau join tăng gấp đôi dù input đơn hàng ban đầu đúng.

Kiểm thử cardinality cần xác nhận một phía join có thật sự duy nhất theo khóa hay không. Với quan hệ một-nhiều hợp lệ, kiểm thử dựa trên số lượng/cấu trúc mong đợi của quan hệ, không áp điều kiện một-một một cách máy móc.

```sql
-- Chạy ở bảng dự kiến duy nhất theo khóa logic.
SELECT customer_id, COUNT(*) AS occurrences
FROM customers_snapshot
GROUP BY customer_id
HAVING COUNT(*) > 1;
```

Kết hợp số lượng trước/sau join, tập khóa, số dòng null/missing và tổng số tiền để phát hiện duplicate join. Khi normalization khóa có thể gây collision, kiểm thử cả giá trị gốc và giá trị chuẩn hóa.

## 6. Kiểm thử sai thứ tự: arrival order khác business order

Một message đến sớm không đồng nghĩa nó mới hơn về nghiệp vụ. Sự kiện `A,v2` có thể đến trước `A,v1` vì retry, đường truyền, nhiều consumer, CDC snapshot hoặc rebalance.

```mermaid
sequenceDiagram
    participant Source as Nguồn
    participant Pipe as Pipeline
    participant State as Projection
    Source->>Pipe: A, version 2, amount 150
    Pipe->>State: Ghi A = (v2,150)
    Source-->>Pipe: A, version 1, amount 100 (đến muộn)
    Pipe->>State: So version: v1 < v2, bỏ qua update cũ
    Note over State: Giữ A = (v2,150)
```

Hai kịch bản bắt buộc phải so sánh:

| Thứ tự nhận | Với phép gán ngây thơ `state[key] = record` | Với policy **version lớn hơn thắng** |
| --- | --- | --- |
| v1 rồi v2 | Kết thúc ở v2 | Kết thúc ở v2. |
| v2 rồi v1 | **Sai:** kết thúc ở v1 | Kết thúc ở v2; v1 bị phân loại `STALE`. |

Ngoài hai hoán vị đơn giản, cần kiểm thử `v3, v1, v2`, nhiều khóa xen kẽ nhau, cùng khóa đi qua nhiều lần restart, version có khoảng trống, và message đến muộn sau khi trạng thái dedup đã hết TTL.

**Không đánh đồng version và timestamp.** Clock của các producer có thể lệch; timestamp trùng nhau; các message có thể được backfill. Nếu business version là số tăng đơn điệu thì ưu tiên so version, không dùng `eventTime` hoặc `System.currentTimeMillis()` làm tiêu chí chọn snapshot mới nhất. Nếu không có version đáng tin, phải xác định nguồn thứ tự thay thế (ví dụ source offset/sequence theo khóa) cùng giới hạn bảo đảm của nó.

### Sai thứ tự trong cửa sổ streaming

Với event-time windows, một sự kiện có `eventTime` cũ có thể đến sau sự kiện mới. Windowing cần kiểm thử riêng về `watermark`, `allowed lateness`, window closure, late-event output và cơ chế cập nhật kết quả đã phát. Ví dụ window doanh thu 10:00–10:05 đã đóng, rồi một giao dịch có eventTime 10:03 mới đến: hệ thống phải thực hiện chính sách đã công bố (bỏ có ghi nhận, side output, hoặc hiệu chỉnh kết quả), không âm thầm mất dòng.

Phân biệt rõ hai loại thứ tự:

- **Thứ tự trạng thái của thực thể:** version/sequence theo `entityKey`, dùng để chống update cũ ghi đè update mới.
- **Thứ tự thời gian sự kiện:** event time/watermark, dùng để quyết định cửa sổ nhận dữ liệu và cách xử lý dữ liệu đến muộn.

Một pipeline có thể đúng với thứ tự version nhưng vẫn tính sai window do cấu hình watermark. Cần test cả hai trục.

## 7. Kiểm thử xung đột phiên bản và chính sách hòa giải

“Xung đột phiên bản” có nhiều nghĩa. Trong kiểm thử bản ghi, ba dạng đặc biệt quan trọng:

| Tình huống | Dấu hiệu | Policy hợp lý |
| --- | --- | --- |
| Version cũ | `incoming.version < current.version` | Bỏ qua/cách ly là `STALE`, tùy hợp đồng có cần bổ sung sự kiện lịch sử. |
| Cùng `(key,version)` và cùng giá trị nghiệp vụ | Hai sự kiện khác eventId mang trạng thái tương đương | Xem là redundant hoặc báo duplicate theo policy; không ghi thêm hiệu ứng phụ. |
| Cùng `(key,version)` nhưng giá trị nghiệp vụ khác | Hai nguồn hoặc hai writer cùng sinh một revision mâu thuẫn | Phát hiện `VERSION_CONFLICT`, chặn cập nhật tự động và ghi bằng chứng. |
| Cùng `eventId` nhưng nội dung thay đổi | Producer tái sử dụng ID hoặc dữ liệu đã bị sửa | `EVENT_ID_COLLISION`, điều tra nguồn, không chấp nhận như replay. |
| Version nhảy `v1 -> v3` | Thiếu v2 hoặc nguồn đang gửi snapshot cách quãng | Với snapshot có thể nhận; với delta cần yêu cầu chuỗi liên tục/buffer. |

Không thể tự ý áp dụng `last-write-wins` dựa vào arrival time để giải quyết hai payload cùng version vì kết quả thay đổi theo cách phân phối message. Cũng không nên lấy `max(version)` rồi bỏ qua tình huống **hai giá trị khác nhau cùng version**: `max` không định nghĩa duy nhất một bản ghi. Chỉ dùng tie-breaker như `(version, sourcePriority, eventId)` khi nghiệp vụ thật sự cho phép, quy tắc được ghi rõ, ổn định giữa các worker và có test xung đột.

Với cập nhật cạnh tranh vào cùng bản ghi lưu trữ, kiểm thử **optimistic locking**. Ví dụ bảng có `version=7`:

```sql
UPDATE orders_projection
SET amount_cents = :newAmount,
    version = :newVersion
WHERE order_id = :orderId
  AND version = :expectedVersion;
```

Hai writer cùng đọc `expectedVersion=7` và định cập nhật lên 8: hệ thống phải bảo đảm cập nhật là nguyên tử, chỉ một writer thành công (`affectedRows=1`); writer còn lại nhận `affectedRows=0` và phải đọc lại, retry có kiểm soát hoặc báo conflict. Không thể dùng `SELECT` rồi `UPDATE` không điều kiện và kỳ vọng test đơn luồng sẽ bắt được lost update.

## 8. Hiện thực reducer nhỏ để kiểm thử bằng Java

Ví dụ sau sử dụng Java 17+, `record` và Java Collections. Đây là reducer **snapshot**: một entity có một giá trị `amountCents` hiện hành. Nó lưu dấu `eventId` để phát hiện replay, dùng version để chọn snapshot và trả mã kết quả thay vì âm thầm bỏ lỗi.

Đặt mã trong `src/main/java/example/processing/VersionedReducer.java`:

```java
package example.processing;

import java.time.Instant;
import java.util.HashMap;
import java.util.Map;
import java.util.Objects;

public final class VersionedReducer {
    public record Event(
            String eventId,
            String entityKey,
            long version,
            Instant eventTime,
            long amountCents) {

        public Event {
            if (eventId == null || eventId.isBlank()
                    || entityKey == null || entityKey.isBlank()
                    || eventTime == null || version < 1) {
                throw new IllegalArgumentException("Invalid event identity/version/time");
            }
        }
    }

    public record Snapshot(long version, long amountCents) { }

    public enum Result {
        APPLIED,
        DUPLICATE_EVENT,
        EVENT_ID_COLLISION,
        STALE,
        REDUNDANT_VERSION,
        VERSION_CONFLICT
    }

    private final Map<String, Event> seenEvents = new HashMap<>();
    private final Map<String, Snapshot> snapshots = new HashMap<>();

    public Result accept(Event incoming) {
        Objects.requireNonNull(incoming, "incoming");

        // Kiểm tra event ID trước version để phát hiện ID tái sử dụng.
        Event first = seenEvents.putIfAbsent(incoming.eventId(), incoming);
        if (first != null) {
            return first.equals(incoming)
                    ? Result.DUPLICATE_EVENT
                    : Result.EVENT_ID_COLLISION;
        }

        Snapshot current = snapshots.get(incoming.entityKey());
        if (current == null || incoming.version() > current.version()) {
            snapshots.put(incoming.entityKey(),
                    new Snapshot(incoming.version(), incoming.amountCents()));
            return Result.APPLIED;
        }
        if (incoming.version() < current.version()) {
            return Result.STALE;
        }
        return incoming.amountCents() == current.amountCents()
                ? Result.REDUNDANT_VERSION
                : Result.VERSION_CONFLICT;
    }

    public Map<String, Snapshot> snapshot() {
        return Map.copyOf(snapshots);
    }
}
```

**Phạm vi của ví dụ:** reducer giữ trạng thái trong RAM, hoạt động theo một luồng và so sánh payload nghiệp vụ bằng `amountCents`; nó không phải triển khai production cho consumer đa luồng, không lưu dedup state bền vững và chưa thực hiện transaction cho side effects. Trong production phải định nghĩa đầy đủ những trường tham gia so sánh, persist trạng thái/dedup nếu cần, phân vùng đúng khóa, dùng cập nhật nguyên tử và phối hợp checkpoint/offset với kết quả đã ghi. Reducer cũng chưa cưỡng chế version liên tục vì đang xét snapshot, không phải delta log.

## 9. JUnit 5 kiểm chứng retry, đảo thứ tự và conflict

Đặt các test vào `src/test/java/example/processing/VersionedReducerTest.java`. Dự án cần có JUnit Jupiter trong test dependencies và cấu hình runner tương ứng. Mỗi test tạo reducer mới để không rò trạng thái giữa các ca.

```java
package example.processing;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.time.Instant;
import java.util.Map;
import org.junit.jupiter.api.Test;

class VersionedReducerTest {
    private VersionedReducer.Event event(String id, long version, long amount) {
        return new VersionedReducer.Event(
                id, "order-42", version,
                Instant.parse("2026-01-01T00:00:00Z").plusSeconds(version),
                amount);
    }

    @Test
    void replaySameEventMustNotChangeState() {
        VersionedReducer reducer = new VersionedReducer();
        var e1 = event("E1", 1, 100);

        assertEquals(VersionedReducer.Result.APPLIED, reducer.accept(e1));
        assertEquals(VersionedReducer.Result.DUPLICATE_EVENT, reducer.accept(e1));
        assertEquals(Map.of("order-42", new VersionedReducer.Snapshot(1, 100)),
                reducer.snapshot());
    }

    @Test
    void outOfOrderVersionsMustConvergeToNewestSnapshot() {
        var v1 = event("E1", 1, 100);
        var v2 = event("E2", 2, 150);

        VersionedReducer inOrder = new VersionedReducer();
        inOrder.accept(v1);
        inOrder.accept(v2);

        VersionedReducer reversed = new VersionedReducer();
        reversed.accept(v2);
        assertEquals(VersionedReducer.Result.STALE, reversed.accept(v1));

        assertEquals(inOrder.snapshot(), reversed.snapshot());
        assertEquals(new VersionedReducer.Snapshot(2, 150),
                reversed.snapshot().get("order-42"));
    }

    @Test
    void sameVersionWithDifferentValueMustBeReported() {
        VersionedReducer reducer = new VersionedReducer();
        reducer.accept(event("E2", 2, 150));

        assertEquals(VersionedReducer.Result.VERSION_CONFLICT,
                reducer.accept(event("E3", 2, 999)));
        assertEquals(new VersionedReducer.Snapshot(2, 150),
                reducer.snapshot().get("order-42"));
    }

    @Test
    void reusedEventIdWithChangedPayloadMustBeRejected() {
        VersionedReducer reducer = new VersionedReducer();
        reducer.accept(event("E2", 2, 150));

        assertEquals(VersionedReducer.Result.EVENT_ID_COLLISION,
                reducer.accept(event("E2", 2, 151)));
        assertEquals(new VersionedReducer.Snapshot(2, 150),
                reducer.snapshot().get("order-42"));
    }

    @Test
    void equivalentSnapshotFromDifferentEventIsRedundant() {
        VersionedReducer reducer = new VersionedReducer();
        reducer.accept(event("E1", 1, 100));
        assertEquals(VersionedReducer.Result.REDUNDANT_VERSION,
                reducer.accept(event("Eother", 1, 100)));
    }

    @Test
    void missingBusinessKeyMustFailValidation() {
        assertThrows(IllegalArgumentException.class,
                () -> new VersionedReducer.Event("E1", "", 1, Instant.now(), 100));
    }
}
```

Các assertion tập trung vào **kết quả và phân loại sự kiện**. Test đảo thứ tự cố ý không yêu cầu chuỗi `Result` giống nhau: nhận v1 trước sẽ `APPLIED`, nhưng nhận v1 sau v2 sẽ `STALE`; điều cần bất biến là snapshot cuối cùng. Ngược lại, ca có xung đột phải xác nhận được tín hiệu conflict và không âm thầm ghi đè.

## 10. Kiểm thử nâng cao bằng thuộc tính và hoán vị

Fixture cố định dễ đọc nhưng không phủ hết tổ hợp. Với bộ sinh sự kiện có điều kiện, ta có thể kiểm tra các *property*:

| Property | Cách sinh dữ liệu | Assertion |
| --- | --- | --- |
| **Idempotency** | Sinh N event ID khác nhau; chèn thêm bản sao nguyên vẹn của mỗi sự kiện | Snapshot cuối không đổi, số bản duplicate tăng phù hợp. |
| **Permutation invariance** | Các update cùng khóa có version duy nhất; đảo ngẫu nhiên thứ tự | Snapshot cuối có version và payload lớn nhất theo version. |
| **Isolation by key** | Trộn hai tập update của khóa A và B | State A không bị thay đổi bởi sự kiện chỉ dành cho B. |
| **No downgrade** | Sinh các version không âm, cho version nhỏ hơn đến sau | Version đã áp dụng không giảm. |
| **Conflict detection** | Cố tình tạo hai payload khác nhau cùng `(key,version)` | Có ít nhất một kết quả/record conflict, tùy policy; không coi như dữ liệu nhất quán. |
| **Event ID integrity** | Giữ nguyên ID nhưng thay payload của một event | Phải có tín hiệu ID collision và không có side effect từ bản mâu thuẫn. |
| **Replay after restart** | Lưu state/dedup, khởi động lại, đưa lại các event đã commit | Kết quả không tăng/ghi lặp; trạng thái hồi phục giống trước restart. |

Property-based testing (ví dụ jqwik hoặc tự tạo generator có seed) nên ghi lại `seed`, danh sách input tối thiểu và thứ tự phát để tái lập khi thất bại. Với N nhỏ, có thể liệt kê toàn bộ hoán vị; với N lớn, lấy mẫu bằng seed cố định. Không nên áp dụng thuộc tính hoán vị cho **event có tác dụng cộng dồn không giao hoán**, các update phụ thuộc trình tự hoặc bộ dữ liệu chứa conflict mà chưa có chính sách giải quyết xác định.

Một chiến lược bổ sung là **metamorphic test**: chạy pipeline với input gốc, rồi chạy lại khi thêm duplicate, xáo trộn thứ tự trong giới hạn hợp đồng, chia batch khác nhau hoặc đổi số worker. So sánh kết quả nghiệp vụ và các invariant thay vì dựa vào thời gian hoàn thành hoặc thứ tự xuất kết quả không được bảo đảm.

## 11. Phân biệt test batch, streaming và xử lý phân tán

### 11.1. Batch với Java Collections và Stream API

Batch có thể kiểm soát thứ tự input, nên cần cố tình tạo các lần chạy đảo thứ tự, dữ liệu trùng sau join và các file có nhiều record cùng khóa. Một pipeline dùng `groupingBy(Order::id)` phải kiểm tra số phần tử trong từng nhóm; một pipeline dùng `toMap` cần xác nhận chính sách merge có hợp đồng rõ ràng. Nếu yêu cầu chọn phiên bản mới nhất, không dùng `(a,b)->b` như phép xử lý mặc định cho input không có thứ tự ổn định.

Ví dụ test tổng doanh thu theo đơn hàng sau khi join phải phát hiện trường hợp một dòng trong bảng tham chiếu bị nhân đôi. Kiểm tra ít nhất count/số key duy nhất, số bản ghi bị reject và tổng tiền trước/sau join theo quy tắc nghiệp vụ. Số dòng đầu ra *không luôn bằng* số dòng đầu vào vì filter và aggregation, nên invariant phải phản ánh rõ từng bước biến đổi.

### 11.2. Streaming và event-time windows

Giả lập các trường hợp: duplicate được gửi sau ACK timeout; sự kiện v2 đến trước v1; một sự kiện đến sau watermark; consumer bị restart trước/sau checkpoint; sự kiện đã gửi ra sink nhưng chưa commit offset; backpressure khiến hàng đợi tăng; state hết TTL trước khi duplicate quay lại. Với window, kiểm tra **kết quả cuối, late-event handling và các lần cập nhật lại** chứ không chỉ quan sát số dòng đến sink ở lần đầu.

Các bảo đảm *at-most-once*, *at-least-once* và *exactly-once* phụ thuộc phạm vi nguồn, state, checkpoint và sink. Không suy ra “exactly-once end-to-end” chỉ từ cấu hình consumer. Khi sink không hỗ trợ transaction/atomic commit, cần idempotent write hoặc cơ chế tương đương và kiểm thử khi crash đúng ranh giới commit.

### 11.3. Xử lý phân tán, partition và concurrency

Thứ tự thường chỉ được duy trì trong một partition hoặc một luồng xử lý theo khóa. Nếu cùng một `entityKey` bị phân tán sang nhiều partition không đúng quy tắc, hai worker có thể ghi cùng trạng thái theo thứ tự khác nhau. Cần test:

- Partitioning có đưa các bản cập nhật của cùng khóa về đúng nơi xử lý hay không.
- Rebalance, scale-out/scale-in, retry task có giữ được invariant version và dedup không.
- Hai writer cạnh tranh cùng version có bị khóa/đối soát bằng transaction hoặc compare-and-swap không.
- Checkpoint/state được lưu và phục hồi đúng khi worker bị kill giữa hai thao tác đọc và ghi.
- Metric conflict, duplicate, stale có được tổng hợp mà không đếm thiếu/đếm lại khi retry không.

Trong ví dụ reducer ở trên, `HashMap` là cấu trúc **không an toàn cho cập nhật đồng thời**. Không được gọi `accept` đồng thời từ nhiều thread rồi xem unit test đơn luồng là bằng chứng correctness. Kiểm thử concurrency cần chạy trên kho trạng thái và phương thức ghi nguyên tử thực tế của ứng dụng; dùng barrier/latch để chủ động tạo cạnh tranh và assert chỉ một phiên bản thắng theo policy.

## 12. Kiểm thử phiên bản schema và khả năng đọc dữ liệu cũ

`version` nghiệp vụ và `schemaVersion` cần bộ test khác nhau. Ví dụ schema v1 có `amountCents` bắt buộc; schema v2 thêm `currency` với default được quy định. Một consumer mới có đọc được dữ liệu v1 đã lưu không? Một consumer cũ còn hoạt động có đọc được dữ liệu do producer mới viết không? Cần kiểm tra dựa trên quy tắc compatibility của format/schema registry đang dùng, không giả định mọi thay đổi thêm trường đều tương thích ở hai chiều.

Ma trận cơ bản:

| Writer | Reader | Ca kiểm thử |
| --- | --- | --- |
| Schema v1 | Reader v1 | Tình huống nền; deserialize và validate bình thường. |
| Schema v1 | Reader v2 | Replay dữ liệu lịch sử, giá trị mặc định và semantics của trường mới. |
| Schema v2 | Reader v1 | Khả năng bỏ qua trường mới hoặc từ chối, tùy định dạng/hợp đồng. |
| Schema v2 lỗi | Reader v2 | Thiếu trường, sai kiểu, null bất hợp lệ, precision sai. |

Đặc biệt cần test payload trùng `eventId` nhưng khác **schema encoding**: phải quyết định cách nhận diện cùng sự kiện theo business payload sau chuẩn hóa hay theo bytes gốc. Nếu schema thay đổi làm thay đổi ý nghĩa giá trị, cùng `version` nghiệp vụ có thể trở thành conflict dù việc deserialize thành công.

Phiên bản framework, connector và JDK cũng cần đối chiếu trước khi deploy vì có thể làm serializer hoặc state format thay đổi. Đó là kiểm thử **tương thích môi trường**, khác với quy tắc chọn version mới nhất của một entity; cả hai đều có thể ảnh hưởng đến khả năng replay/checkpoint.

## 13. Tạo bài kiểm thử tích hợp có thể lặp lại

Một bài test tích hợp end-to-end nên thực hiện theo chuỗi sau:

1. **Khởi tạo sạch và cô lập:** tạo topic/table/state riêng cho từng case, chọn seed cố định, phiên bản schema cụ thể và thiết lập thời gian giả lập khi cần.
2. **Nạp golden input:** gồm bản gốc, duplicate, đổi thứ tự, sự kiện trễ, thiếu version và ít nhất một conflict có chủ đích.
3. **Kích hoạt lỗi có kiểm soát:** restart consumer, kill worker sau khi ghi sink nhưng trước khi commit offset, rebalance/scale khi phù hợp.
4. **Chờ điều kiện kết thúc có giới hạn:** ví dụ watermark vượt cuối window, tất cả offset mục tiêu được consume, hoặc batch hoàn thành; tránh `sleep` cố định như tiêu chí duy nhất.
5. **Đối soát trạng thái và đầu ra:** truy xuất snapshot theo key, version cuối, totals, số dòng dedup/stale/conflict/quarantine, audit log và DLQ.
6. **Chạy lại/replay:** nạp cùng sự kiện lần nữa, kiểm tra idempotency qua restart và bảo đảm sink không phát sinh side effect ngoài dự kiến.
7. **Lưu bằng chứng:** input, expected output, actual output, seed, thời gian, offset, version ứng dụng/schema, config checkpoint và log/metric liên quan.

Chỉ dùng clock hệ thống để đo thời gian, timeout và lateness khi kiểm thử cần thiết; với logic quyết định version hoặc window, hãy dùng **clock có thể điều khiển** hoặc dữ liệu eventTime cố định để giảm flaky test. Mỗi lần chạy nên có run ID để phân biệt số liệu giữa các ca.

## 14. Tiêu chí PASS/FAIL và quan sát sau triển khai

| Chỉ số/đối soát | Kỳ vọng kiểm thử | Khi nào FAIL |
| --- | --- | --- |
| `duplicates_detected` | Đúng số bản phát lại đã cài trong fixture | Duplicate làm thêm side effect hoặc không được nhận diện theo chính sách. |
| `stale_events` | Version cũ bị nhận diện và không ghi đè snapshot mới | State version giảm hoặc số liệu sai sau đảo thứ tự. |
| `version_conflicts` | Bắt được mọi cặp `(key,version)` khác payload trong phạm vi dữ liệu đã nhận | Xung đột bị merge âm thầm. |
| `event_id_collisions` | ID giống nhưng nội dung khác được cách ly/báo lỗi | Payload bị coi là retry bình thường. |
| `output_invariants` | Số key, tổng, count, join cardinality phù hợp golden dataset | Dữ liệu bị nhân bản hoặc bị bỏ sót. |
| `replay/restart` | Trạng thái và side effect giữ nguyên sau restart/reprocess theo hợp đồng | Double count, mất ghi hoặc replay không hội tụ. |
| `late_events` | Theo đúng chính sách watermark/allowed lateness | Sự kiện muộn bị mất hoặc thêm sai vào window. |
| `concurrent_writes` | Cập nhật cạnh tranh được giải quyết theo atomic policy | Lost update, nhiều writer cùng ghi thành công trái hợp đồng. |

Ở production, nên giám sát tỷ lệ duplicate, stale, conflict theo source/topic/schema version; consumer lag, state size, TTL expiry, checkpoint failure, retry rate và DLQ. Một tỷ lệ duplicate nhỏ có thể là hiện tượng bình thường của at-least-once; **ngưỡng cảnh báo** cần dựa vào baseline thực tế. Trái lại, ID collision và version conflict có thể yêu cầu dừng cập nhật khóa liên quan vì chúng trực tiếp đe dọa tính đúng đắn của dữ liệu.

## 15. Sai lầm thường gặp và cách thiết kế test bắt lỗi

| Sai lầm | Vì sao sai | Test nên có |
| --- | --- | --- |
| Dùng `distinct()` trên toàn record để khử trùng giao dịch | Duplicate theo business key và duplicate theo event ID có định nghĩa khác nhau | Cùng `eventId` đổi payload; cùng key khác eventId; nhiều event hợp lệ một key. |
| Dùng `(old, new) -> new` làm merge mặc định | Kết quả phụ thuộc input arrival order | Đảo `v1,v2` thành `v2,v1`, chạy cả batch/parallel nếu được hỗ trợ. |
| Chỉ kiểm tra kết quả khi input được sắp xếp | Không phản ánh retry và out-of-order | Hoán vị `v3,v1,v2`, trộn nhiều key và restart. |
| Chọn `max(version)` và bỏ qua payload | Không thấy hai bản cùng version mâu thuẫn | Hai event khác ID, cùng version, khác giá trị. |
| Dùng `eventTime` như phiên bản cập nhật | Clock có thể lệch, backfill có thể cũ, nhiều event cùng timestamp | Timestamp đảo với version; cùng timestamp khác nội dung. |
| Dedup chỉ trong RAM nhưng tuyên bố an toàn qua restart | Restart mất tập event đã thấy | Ghi kết quả, restart, phát lại event cũ. |
| Kiểm tra đúng snapshot nhưng bỏ qua side effect | DB đúng nhưng email/notification/sink bị gửi hai lần | Replay quanh ranh giới commit và đếm tác dụng phụ. |
| Kiểm thử chỉ trên một worker | Không bắt được race và partition skew | Hai writer dùng barrier; rebalance và scale thử nghiệm. |
| Dùng version nghiệp vụ để đo tương thích schema | Cùng entity revision vẫn có thể bị đọc sai encoding | Ma trận writer/reader nhiều phiên bản và replay dữ liệu cũ. |

## 16. Bài thực hành tự đánh giá

**Bối cảnh:** Một hệ thống nhập thay đổi tồn kho từ hai worker Kafka, sau đó cập nhật bảng `inventory_snapshot` và tính báo cáo. Input có các record `(eventId, sku, version, quantity)`:

```text
I1, SKU-9, 1, 10
I2, SKU-9, 3, 7
I1, SKU-9, 1, 10   # replay
I3, SKU-9, 2, 8    # stale so với v3
I4, SKU-9, 3, 99   # conflict với v3
I5, SKU-8, 1, 5
I2, SKU-9, 3, 77   # cùng eventId nhưng khác payload
```

Hãy trả lời và kiểm chứng bằng test:

1. Trạng thái kỳ vọng của `SKU-9` và `SKU-8` nếu chính sách là snapshot “version lớn hơn thắng, cùng version khác giá trị thì cách ly”? Liệt kê mã kết quả cho từng input.
2. Nếu đảo thành `I3, I2, I1` (bỏ các record conflict), trạng thái cuối có đổi không? Vì sao chuỗi mã kết quả có thể khác?
3. Nếu `quantity` là **delta tăng/giảm** thay vì snapshot tuyệt đối, chính sách chỉ lấy version lớn nhất còn hợp lệ không? Phải đổi golden data và invariant nào?
4. Nếu `I2` đã ghi ra database rồi consumer crash trước khi commit offset, bạn sẽ kiểm thử khả năng replay và idempotent sink ra sao?
5. Nếu cùng `SKU-9` có thể được xử lý bởi hai writer đồng thời, cập nhật version trong database phải có tính nguyên tử thế nào?

**Gợi ý đối chiếu:** Với snapshot, sau I2 trạng thái `SKU-9=(v3,7)`; I1 phát lại là `DUPLICATE_EVENT`; I3 là `STALE`; I4 là `VERSION_CONFLICT`; I5 tạo `SKU-8=(v1,5)`; I2 có payload khác là `EVENT_ID_COLLISION`. Nếu nghiệp vụ là delta, việc loại v1/v2 chỉ vì v3 cao hơn sẽ bỏ sót thay đổi hợp lệ: cần xử lý từng event ID đúng một lần, đồng thời xử lý sequence/gap theo hợp đồng và đối soát kết quả tổng hợp.

## 17. Tổng kết

Kiểm thử trùng khóa, sai thứ tự và xung đột phiên bản là kiểm thử **đúng dữ liệu theo hợp đồng**, không chỉ kiểm thử chương trình có chạy hay không. Với **DATA_PROCESSING**, cần tách event identity khỏi business key, tách version trạng thái khỏi timestamp và schema version, rồi xác nhận từng chính sách bằng golden cases, test hoán vị, replay, cạnh tranh và phục hồi. Một pipeline đáng tin cậy phải có khả năng đưa ra kết quả nhất quán cho dữ liệu hợp lệ và phát hiện, ghi nhận rõ ràng dữ liệu mâu thuẫn để không làm sai trạng thái và phép tổng hợp ở các bước tiếp theo.
