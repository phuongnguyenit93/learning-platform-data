# Phân biệt trùng nội dung với cùng một sự kiện được gửi lại

Trong hệ thống xử lý dữ liệu, thấy hai bản ghi có nội dung giống hệt nhau **chưa đủ để kết luận một bản ghi là thừa**. Hai khách hàng có thể thực hiện hai giao dịch cùng số tiền, cùng thời điểm đến độ phân giải giây và cùng trạng thái. Ngược lại, **một sự kiện được gửi lại** sau timeout thường giữ nguyên định danh nghiệp vụ nhưng có thể khác thời điểm nhận, số lần thử hoặc metadata của lần giao nhận. Xóa theo nội dung trong trường hợp thứ nhất làm mất dữ liệu thật; giữ mọi bản sao trong trường hợp thứ hai làm tăng doanh thu, số lần nhấp hoặc lượng tồn kho một cách sai lệch.

Trong chương **Khử trùng lặp** của module **DATA_PROCESSING**, bài học này tập trung vào hai câu hỏi độc lập: **“hai bản ghi có cùng giá trị không?”** và **“hai bản ghi có đại diện cho cùng một sự kiện nghiệp vụ không?”**. Câu trả lời quyết định thiết kế pipeline chuẩn hóa, lọc, biến đổi, gom nhóm, join và tổng hợp bằng Java Collections/Stream API. Với batch, streaming hoặc xử lý phân tán, cần bổ sung phạm vi khóa, thời hạn lưu dấu sự kiện, checkpoint, xử lý lỗi và khả năng ghi đầu ra an toàn khi replay.

## 1. Hai nghĩa khác nhau của “trùng lặp”

**Trùng nội dung** (*content duplicate*) nghĩa là các trường được chọn để so sánh có cùng giá trị sau khi áp dụng quy tắc chuẩn hóa. Ví dụ hai dòng có cùng `customerId`, `amountCents` và `eventTime`. Phạm vi so sánh phải được nêu rõ: giống mọi byte, giống JSON sau chuẩn hóa hay giống một tập thuộc tính nghiệp vụ?

**Cùng một sự kiện được gửi lại** (*redelivery/replay*) nghĩa là các lần giao nhận khác nhau cùng đại diện cho **một sự kiện đã được tạo ở nguồn**. Nguồn thường phát hành một `eventId` ổn định cho sự kiện ấy. Khi hệ thống gửi lại vì timeout, retry, restart hoặc replay log, **định danh sự kiện gốc không đổi**; `deliveryAttempt`, `receivedAt` hoặc offset xử lý có thể khác.

| Dấu hiệu quan sát | Trùng nội dung | Cùng sự kiện được gửi lại |
|---|---|---|
| Căn cứ chính | Giá trị của những trường được chọn để so | Danh tính sự kiện được nguồn bảo đảm |
| Ví dụ | Hai khoản thanh toán đều 120.000 đồng | `eventId=evt-81` được gửi hai lần sau timeout |
| Có thể là hai sự kiện thật? | **Có** | **Không**, nếu ID thật sự định danh duy nhất một sự kiện |
| Payload có thể khác nhau? | Không ở các trường đang so | **Có thể**, ở metadata giao nhận; nếu khác dữ liệu nghiệp vụ phải kiểm tra xung đột/phiên bản |
| Cách xử lý mặc định an toàn | Giữ cả hai đến khi có quy tắc nghiệp vụ | Chỉ áp dụng tác động của cùng sự kiện một lần trong phạm vi chống trùng đã cam kết |

Một `hash` của payload giúp tìm các bản ghi có nội dung giống nhau; nó **không tự trở thành danh tính nghiệp vụ**. Tương tự, cùng `orderId` không luôn là cùng một sự kiện: đơn hàng có thể trải qua nhiều sự kiện hợp lệ như `CREATED`, `PAID`, `CANCELLED` hoặc các phiên bản cập nhật khác nhau.

## 2. Bốn tình huống phải phân biệt

Giả sử event dùng khóa định danh `(sourceId, eventId)`, còn payload nghiệp vụ đã chuẩn hóa gồm `customerId`, `amountCents`, `currency` và `eventTime`.

| Lần nhận | Khóa sự kiện | Nội dung nghiệp vụ | Diễn giải đúng |
|---|---|---|---|
| A | `(gateway-A, evt-01)` | KH01, 12.00 USD, 10:00 | Lần đầu thấy sự kiện 01 |
| B | `(gateway-A, evt-01)` | **Giống A** | Có khả năng là lần giao lại cùng sự kiện |
| C | `(gateway-A, evt-02)` | **Giống A** | Sự kiện **khác**; giữ nếu nguồn bảo đảm ID riêng và không có quy tắc khác |
| D | `(gateway-A, evt-01)` | KH01, **15.00 USD**, 10:00 | **Xung đột cùng ID** hoặc một bản cập nhật chưa được mô hình hóa |
| E | `(gateway-B, evt-01)` | **Giống A** | Khác nguồn, thường là khóa sự kiện khác nếu ID chỉ duy nhất trong từng nguồn |

Các quyết định:

- **A:** nhận và áp dụng một lần.
- **B:** nhận biết là gửi lại; tránh cộng hoặc ghi tác động lần nữa.
- **C:** giữ như giao dịch thật độc lập. Không loại chỉ vì payload bằng A.
- **D:** không âm thầm “lấy bản đầu”, “lấy bản cuối” hoặc cộng cả hai. Cần quy tắc xung đột hoặc hợp đồng sự kiện có `revision`/`sequence`.
- **E:** không coi là trùng A khi danh tính chỉ có hiệu lực trong từng nguồn.

Nếu producer phát lại **cùng thao tác nghiệp vụ nhưng tự cấp `eventId` mới**, chỉ nhìn `eventId` sẽ không phát hiện. Cần sửa hợp đồng nguồn để giữ ID gốc, hoặc dùng **khóa thao tác nghiệp vụ/idempotency key** được nguồn bảo đảm. Việc tự dựng khóa bằng `(customerId, amountCents, timestamp)` có thể gộp nhầm hai giao dịch độc lập.

### Tình huống thực tế: người dùng nhấn thanh toán hai lần

Hai lần nhấn cùng nút có thể tạo hai yêu cầu với cùng số tiền. Nếu hệ thống cung cấp **idempotency key ổn định cho một ý định thanh toán**, hai lần retry của *cùng ý định* có thể được xử lý như một thao tác. Nếu người dùng chủ động tạo **hai đơn hàng khác nhau**, hai khoản tiền bằng nhau vẫn phải được ghi nhận riêng. Không thể quyết định dựa trên số tiền hay khoảng cách thời gian nếu hợp đồng nghiệp vụ chưa xác định hành vi.

## 3. Xác định danh tính: sự kiện, thao tác và bản ghi khác nhau ra sao?

Ba loại khóa thường gặp có phạm vi khác nhau:

| Khóa | Đại diện cho | Ví dụ | Điều dễ nhầm |
|---|---|---|---|
| **`eventId`** | Một sự kiện được producer phát hành | Một lần phát `PaymentCaptured` | Producer phải giữ ID khi gửi lại |
| **`businessOperationId`** | Một thao tác hoặc ý định nghiệp vụ | Một yêu cầu thu tiền với idempotency key | Một thao tác có thể tạo **nhiều sự kiện hợp lệ** |
| **`entityId`** | Đối tượng được cập nhật nhiều lần | `orderId` | Mọi thay đổi của cùng đơn **không** phải bản sao |

Ví dụ `orderId=O1` có thể phát:

```text
event=evt-10, order=O1, type=ORDER_CREATED, revision=1
event=evt-11, order=O1, type=ORDER_PAID,    revision=2
event=evt-11, order=O1, type=ORDER_PAID,    revision=2  // gửi lại
event=evt-12, order=O1, type=ORDER_REFUNDED,revision=3
```

Khử trùng theo `orderId` sẽ làm mất sự kiện thanh toán và hoàn tiền. Khử trùng theo ID sự kiện sẽ loại đúng lần gửi lại của `evt-11` nếu ID bảo đảm ổn định. Nếu một event có nhiều revision theo thiết kế, danh tính có thể cần bộ `(sourceId, eventId, revision)` **hoặc** một cơ chế cập nhật trạng thái riêng; không tùy tiện đổi khóa mà chưa hiểu producer.

### Phạm vi duy nhất của khóa

Một ID chỉ có giá trị khi biết nó **duy nhất ở đâu**:

- `eventId` duy nhất trên toàn hệ thống: khóa chỉ cần eventId nếu nguồn thật sự cam kết.
- ID duy nhất **trong producer**: dùng `(producerId, eventId)`.
- ID duy nhất theo tenant: cần `(tenantId, eventId)`, có thể cộng `sourceId` tùy contract.
- ID có thể tái sử dụng sau một giai đoạn hoặc khi reset bộ đếm: cần namespace/epoch/version phù hợp.

Không dùng offset Kafka làm ID nghiệp vụ thay cho `eventId`: offset xác định **vị trí một bản ghi trong topic/partition**, còn một thao tác nghiệp vụ có thể được publish ở vị trí khác khi retry hoặc chuyển topic. Offset vẫn hữu ích cho checkpoint và phát hiện phát lại **cùng vị trí log** trong một phạm vi cụ thể.

## 4. So sánh nội dung đúng cách mà không xóa nhầm

Nội dung có thể giống nhau ở nhiều mức:

1. **Byte-for-byte:** byte payload trùng nhau. Hai JSON giống nghĩa nhưng khác thứ tự field hoặc khoảng trắng có thể khác byte.
2. **Cấu trúc:** parse JSON rồi so những field đã xác định; cách serialize, `null`, số và kiểu field phải thống nhất.
3. **Ngữ nghĩa:** chuẩn hóa đơn vị, locale, timestamp và mã định danh theo contract trước khi so. Ví dụ `12.0 USD` và `12.00 USD` cùng số tiền sau chuẩn hóa cent.

Nhưng **so nội dung theo ngữ nghĩa vẫn không chứng minh cùng sự kiện**. Hai giao dịch độc lập có thể có cùng mọi trường nghiệp vụ đang được quan sát. Vì thế có thể dùng fingerprint/hash để **tìm các trường hợp đáng kiểm tra** hoặc hỗ trợ kiểm tra xung đột cùng ID, còn quyết định xóa sự kiện phải dựa vào danh tính và chính sách nghiệp vụ.

Một vài lưu ý:

- Chọn các field **ổn định thuộc payload nghiệp vụ**. `receivedAt`, `deliveryAttempt`, `traceId` có thể thay đổi ở mỗi lần gửi lại nên không dùng để xác định cùng nội dung nghiệp vụ.
- Hash chỉ là dấu vân tay; **có khả năng va chạm**. Với dữ liệu quan trọng cần so nội dung chuẩn hóa hoặc sử dụng thêm chứng cứ/đối chiếu khi hash bằng nhau.
- Cùng một `eventId` với hash khác có thể báo hiệu lỗi producer, sửa nội dung không có revision hoặc khác chuẩn hóa giữa các node.
- Tránh tạo fingerprint bằng cách nối chuỗi thiếu ranh giới: `("ab","c")` và `("a","bc")` sẽ giống nhau nếu nối thẳng. Nếu cần hash, dùng biểu diễn chuẩn có schema, độ dài/trường rõ và phiên bản.
- Với JSON chứa số và chuỗi, phải phân biệt `"12"` và `12` nếu schema không cho phép đánh đồng. Với tiền, chuẩn hóa đơn vị trước khi so.

## 5. Java 17: phân loại lần đầu, gửi lại và xung đột ID

Ví dụ dùng `record` để lưu **payload đã chuẩn hóa** và một khóa sự kiện ổn định. Nguồn giả định bảo đảm mỗi cặp `(sourceId, eventId)` định danh đúng một sự kiện và **không thay đổi payload nghiệp vụ** của sự kiện đó. `receivedAt` và `deliveryAttempt` là metadata vận chuyển, **không** tham gia kiểm tra sự trùng nội dung nghiệp vụ.

### 5.1. Các kiểu dữ liệu

```java
import java.time.Instant;

record PaymentPayload(
    String customerId,
    long amountCents,
    String currency,
    Instant eventTime
) {}

record PaymentEvent(
    String sourceId,
    String eventId,
    PaymentPayload payload,
    String deliveryAttempt,
    Instant receivedAt
) {}

record EventKey(String sourceId, String eventId) {}

sealed interface DedupDecision
    permits FirstOccurrence, Redelivery, IdentityConflict {}

record FirstOccurrence(PaymentEvent event)
    implements DedupDecision {}

record Redelivery(EventKey key, String deliveryAttempt)
    implements DedupDecision {}

record IdentityConflict(
    EventKey key,
    PaymentPayload original,
    PaymentPayload incoming
) implements DedupDecision {}
```

### 5.2. Bộ phân loại trên tập hữu hạn

```java
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;

final class PaymentDeduplicator {
    private PaymentDeduplicator() {}

    static void validate(PaymentEvent event) {
        if (event == null
                || event.sourceId() == null
                || event.sourceId().isBlank()
                || event.eventId() == null
                || event.eventId().isBlank()
                || event.payload() == null) {
            throw new IllegalArgumentException("Missing event identity/payload");
        }

        PaymentPayload p = event.payload();
        if (p.customerId() == null || p.customerId().isBlank()
                || p.currency() == null || !"USD".equals(p.currency())
                || p.eventTime() == null || p.amountCents() <= 0) {
            throw new IllegalArgumentException("Invalid canonical payment");
        }
    }

    static List<DedupDecision> classify(List<PaymentEvent> input) {
        Map<EventKey, PaymentPayload> seen = new HashMap<>();
        List<DedupDecision> decisions = new ArrayList<>(input.size());

        for (PaymentEvent event : input) {
            validate(event);
            EventKey key = new EventKey(
                event.sourceId(), event.eventId());
            PaymentPayload previous = seen.putIfAbsent(
                key, event.payload());

            if (previous == null) {
                decisions.add(new FirstOccurrence(event));
            } else if (Objects.equals(previous, event.payload())) {
                decisions.add(new Redelivery(
                    key, event.deliveryAttempt()));
            } else {
                decisions.add(new IdentityConflict(
                    key, previous, event.payload()));
            }
        }
        return List.copyOf(decisions);
    }
}
```

Điểm cần đọc kỹ:

- `seen` được khóa bởi **danh tính sự kiện**, không phải payload. Hai sự kiện khác ID nhưng giống payload tạo **hai `FirstOccurrence`**.
- Cùng key và cùng `PaymentPayload` tạo `Redelivery`; khác `receivedAt` hoặc `deliveryAttempt` **không biến thành một sự kiện mới**.
- Cùng key nhưng payload nghiệp vụ khác tạo `IdentityConflict` để xử lý riêng; không tự cộng hai lần hoặc âm thầm ghi đè.
- `record.equals` so tất cả field trong `PaymentPayload`. Ví dụ cố ý dùng `long amountCents` và `Instant` đã chuẩn hóa; không so chuỗi tiền theo locale hoặc JSON thô.
- Hàm có trạng thái `seen` **chỉ trong một lần gọi**. Nó phân loại tập hữu hạn theo thứ tự encounter của `List`; không có bảo đảm khử trùng giữa các batch/job hoặc sau restart.
- `validate` ném lỗi cho đầu vào không hợp lệ. Khi cần xử lý tiếp các bản ghi khác, bố trí một nhánh rejected/quarantine **trước** bộ phân loại với hợp đồng xử lý lỗi rõ ràng.

### 5.3. Ví dụ chứng minh hai hiện tượng khác nhau

```java
import java.time.Instant;
import java.util.List;

Instant t = Instant.parse("2026-11-29T10:00:00Z");
PaymentPayload p12 = new PaymentPayload("KH01", 1200L, "USD", t);
PaymentPayload p15 = new PaymentPayload("KH01", 1500L, "USD", t);

List<PaymentEvent> events = List.of(
    new PaymentEvent("gateway-A", "evt-01", p12, "try-1", t),
    new PaymentEvent("gateway-A", "evt-01", p12, "try-2",
        t.plusSeconds(5)),
    new PaymentEvent("gateway-A", "evt-02", p12, "try-1", t),
    new PaymentEvent("gateway-A", "evt-01", p15, "try-3",
        t.plusSeconds(9))
);

List<DedupDecision> result = PaymentDeduplicator.classify(events);
// result[0]: FirstOccurrence(evt-01)
// result[1]: Redelivery(evt-01)          // cùng event, nhận lại
// result[2]: FirstOccurrence(evt-02)     // cùng nội dung, khác event
// result[3]: IdentityConflict(evt-01)    // cùng ID, khác nội dung
```

Với hợp đồng minh họa, chỉ hai sự kiện lần đầu có thể đóng góp vào phép tổng hợp: `1200 + 1200 = 2400 cent`; bản gửi lại không cộng lần nữa, bản xung đột cần xử lý riêng. Nếu thay bằng `events.stream().distinct()` trên `PaymentEvent`, kết quả sẽ khác: record bao gồm `deliveryAttempt`/`receivedAt` nên cả hai lần nhận của `evt-01` có thể được coi là hai đối tượng khác nhau.

Ví dụ chưa xử lý khoản hoàn tiền, trạng thái giao dịch, hủy hoặc event sửa đổi. Khi một trong những yếu tố đó có hiệu lực, phải mở rộng **mô hình sự kiện và chính sách áp dụng**, thay vì chỉ thay hàm so sánh.

## 6. Vì sao `distinct()` và `groupingBy(...)` chưa giải quyết đủ?

Trong Java Stream API:

```java
List<PaymentEvent> differentByFullRecord = events.stream()
    .distinct()
    .toList();
```

`distinct()` sử dụng `equals/hashCode` của phần tử để xác định bản ghi “giống nhau”. Với `record PaymentEvent`, các field metadata vận chuyển cũng tham gia. Nếu muốn phân biệt danh tính sự kiện, cần chọn khóa đúng `(sourceId, eventId)` và xử lý xung đột, thay vì giả định `distinct()` biết các bất biến nghiệp vụ.

Ví dụ gom để kiểm tra:

```java
import java.util.Map;
import java.util.List;
import java.util.stream.Collectors;

Map<EventKey, List<PaymentEvent>> byIdentity =
    events.stream().collect(Collectors.groupingBy(
        e -> new EventKey(e.sourceId(), e.eventId())
    ));
```

`groupingBy` cho phép **nhìn mọi lần nhận của cùng key**, kiểm tra trùng nội dung, xung đột và quyết định một bản đại diện. Tuy nhiên, nó có thể phải giữ toàn bộ `List` theo từng key trong RAM. Với dữ liệu lớn, nên tổng hợp các thông tin tối thiểu hoặc dùng kho trạng thái ngoài bộ nhớ theo nhu cầu.

### Cẩn trọng với `toMap` và chính sách “giữ dòng đầu”

```java
Map<EventKey, PaymentEvent> firstByKey = events.stream().collect(
    Collectors.toMap(
        e -> new EventKey(e.sourceId(), e.eventId()),
        java.util.function.Function.identity(),
        (first, next) -> first
    )
);
```

Đoạn này giữ phần tử đầu tiên theo key trong một lượt xử lý có thứ tự, nhưng **âm thầm bỏ** mọi lần đến sau, bao gồm cả `IdentityConflict`. Nếu nguồn có thể phát nội dung mâu thuẫn, đây là cách che giấu lỗi. Trong `parallelStream`, sự phụ thuộc vào “đến đầu” còn cần xem kỹ encounter order và quy tắc merge. Hãy ghi rõ chính sách và báo xung đột trước khi chốt bản đại diện.

## 7. Dùng khóa idempotency ở sink: khử trùng phải gắn với tác động

Một pipeline có thể phát hiện duplicate trong RAM nhưng vẫn cộng doanh thu hai lần nếu crash **sau khi ghi thành công, trước khi xác nhận đã xử lý**:

```text
Receive evt-01 -> validate -> add +1200 to total -> DB commit
                                                  |
                                                  +-- crash trước ack
Restart -> receive evt-01 again -> add +1200 -> total bị nhân đôi
```

Do đó, xử lý “một lần về mặt tác động” cần cơ chế **idempotent sink** hoặc phối hợp state/checkpoint/transaction tương ứng. Nếu bảng marker sự kiện và tổng tiền ở **cùng một database**, có thể thực hiện trong **một transaction**:

```text
BEGIN
  kiểm tra/ghi khóa (sourceId, eventId) vào processed_events
  nếu khóa mới và payload hợp lệ:
      ghi tác động nghiệp vụ một lần
  nếu khóa đã tồn tại:
      so hash/payload để phân biệt replay hay conflict
COMMIT
ACK nguồn sau khi đã đạt độ bền cần thiết
```

Ví dụ DDL PostgreSQL để thiết lập bất biến khóa:

```sql
CREATE TABLE processed_events (
    source_id    TEXT NOT NULL,
    event_id     TEXT NOT NULL,
    payload_hash TEXT NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (source_id, event_id)
);
```

Đây chỉ là **một phần thiết kế lưu trạng thái**: muốn an toàn cần sử dụng transaction và câu lệnh ghi có kiểm tra xung đột, đồng thời cập nhật tổng/doanh thu trong cùng transaction nếu cùng DB. `payload_hash` hỗ trợ so sánh; trong trường hợp quan trọng vẫn cần khả năng kiểm tra payload gốc/chuẩn để tránh nhầm vì hash hoặc thay đổi thuật toán. Một khóa chính duy nhất **không** tự làm idempotent mọi side effect bên ngoài (API, email, queue, ngân hàng).

Nếu sink và state khử trùng nằm ở hai hệ thống không có giao dịch chung, cần thiết kế như **transactional outbox**, upsert theo khóa ổn định, sink có idempotency key, hoặc checkpoint/transaction được runtime hỗ trợ. Không gắn nhãn “exactly-once end-to-end” chỉ vì `HashSet.add` trả `false` ở lần thứ hai.

### Đầu ra aggregate nên có định danh ổn định

Với tổng theo khách và cửa sổ, khóa đầu ra có thể là `(customerId, windowStart, windowEnd, currency)`. Khi replay hoặc cập nhật sự kiện muộn, sink **upsert theo khóa kết quả** cùng phiên bản/revision sẽ an toàn hơn việc luôn `INSERT` một tổng mới. Nhưng nếu phép tổng đã đếm trùng trong state upstream, chỉ upsert lại giá trị sai **không sửa được nguyên nhân**; cần khử trùng hoặc tái tính tổng đúng trước khi ghi.

## 8. Batch: đối soát trùng nội dung và event gửi lại

Với file batch đã đóng, có thể làm theo các bước:

1. **Chốt snapshot đầu vào**: file/manifest, phạm vi thời gian, version schema và số bản ghi.
2. **Parse/normalize**: biến số tiền về một đơn vị, thời gian về `Instant`, chuẩn hóa khóa theo contract, tách bản ghi không hợp lệ.
3. **Xác định khóa event**: nguồn cam kết ID ổn định ở phạm vi nào?
4. **Nhóm/đối chiếu theo khóa event**: lần đầu, cùng key/cùng payload, cùng key/khác payload.
5. **Báo cáo “trùng nội dung khác ID” riêng** như tín hiệu chất lượng dữ liệu, **không tự loại** nếu chưa có quy tắc xác định đó là trùng nghiệp vụ.
6. **Công bố dữ liệu chuẩn và thống kê đối soát** sau khi các nhánh thành công; ghi runId/snapshotId để replay an toàn.

Các chỉ số minh họa:

```text
input=1000
invalid=10
valid=990
first_occurrence=940
redelivery=45
identity_conflict=5

1000 = 10 + 940 + 45 + 5
```

Phép cân bằng này đúng khi **mỗi đầu vào được phân loại đúng một lần trong một lượt batch** và các nhánh không mất dữ liệu. Chỉ số `content_equal_different_id` là **cờ chồng lấn**, không cộng nó vào phương trình như một nhánh phân loại độc lập: một sự kiện mới có thể trùng nội dung một sự kiện mới khác mà vẫn được tính ở `first_occurrence`.

Nếu phải xử lý nhiều file lớn, state key có thể vượt RAM. Có thể dùng **external sort theo `(sourceId,eventId)`**, partition hash với phiên bản nhất quán, hoặc cơ sở dữ liệu có unique key. Nếu partition theo payload hash, các lần gửi lại có payload thay đổi metadata nghiệp vụ có thể bị chia khác partition; partition theo **event identity** thường thích hợp cho chống gửi lại.

## 9. Streaming: cửa sổ chống trùng và thời hạn giữ trạng thái

Trong streaming at-least-once, một sự kiện có thể xuất hiện lại sau vài giây, nhiều giờ hoặc sau khi job khôi phục. Bộ khử trùng cần lưu trạng thái đã thấy theo key trong khoảng thời gian đủ để đáp ứng **cam kết retry/replay**.

### 9.1. TTL là một quyết định nghiệp vụ và vận hành

Giả sử state khử trùng giữ ID trong 24 giờ. Một `evt-01` được gửi lại sau **25 giờ** có thể bị coi là sự kiện mới vì dấu vết đã hết hạn. Khi đó hệ thống **không thể tuyên bố chống trùng không giới hạn**. Cần xác định:

- Thời hạn producer có thể retry và consumer có thể replay dữ liệu cũ.
- Thời hạn tồn tại của offset/log hoặc bản backfill; có thể replay lịch sử sau nhiều tháng không?
- TTL tính theo **processing time**, **event time** hay một cơ chế khác; bản ghi đến muộn ảnh hưởng thế nào?
- Sau TTL, sink có một idempotency key bền vững ở cấp nghiệp vụ để bảo vệ tác động hay không?
- Khi khôi phục từ checkpoint, state seen-key và tiến độ nguồn có được khôi phục tương thích không?

**Watermark** đánh giá tiến triển event-time cho cửa sổ, **không tự chứng minh** mọi bản gửi lại đã kết thúc. Không nên chọn TTL chống trùng chỉ bằng kích thước cửa sổ báo cáo. Một sự kiện thuộc cửa sổ 5 phút vẫn có thể bị replay sau nhiều ngày.

### 9.2. State theo khóa và phân vùng

```text
Producer --> partition by event key --> stateful deduplicator
                                         | first occurrence
                                         +---> aggregate/window --> sink
                                         | replay
                                         +---> metrics
                                         | same ID, different payload
                                         +---> conflict/quarantine
```

Trong xử lý phân tán, các bản ghi có cùng khóa event phải được đưa tới **cùng owner state**, hoặc truy cập một kho marker nhất quán có bảo đảm ghi nguyên tử. Hai worker cùng kiểm `if (!seen.contains(key))` rồi cùng ghi có thể tạo race và tính hai lần. Dùng `putIfAbsent` nguyên tử trong kho phù hợp, unique constraint hoặc runtime keyed state được checkpoint.

Nếu nhiều partition cùng phát sự kiện trùng nhau nhưng partition key không tương thích, cần repartition theo `EventKey` trước dedup, hoặc một kho dedup chung. Khi rescale/rebalance, phải chuyển state phù hợp; chỉ phân phối lại worker mà mất seen-key sẽ làm sự kiện cũ trở thành “mới”.

### 9.3. Trùng trong dữ liệu cập nhật và retraction

Với luồng **upsert/change-log**, cùng `entityId` có thể xuất hiện nhiều phiên bản hợp lệ. Chỉ dùng entityId để drop mọi bản sau là sai. Phải phân biệt:

- **Replay của một change event**: cùng `changeEventId` hoặc cùng `(entityKey, version)` theo contract.
- **Update mới**: version tăng; cần thay trạng thái cũ, không cộng nguyên giá trị mới vào tổng nếu tổng mô tả trạng thái hiện tại.
- **Delete/tombstone**: loại đóng góp cũ khỏi trạng thái, không “bỏ qua vì trùng ID”.

Nếu một payment đổi từ 1000 cent sang 1500 cent, tổng trạng thái hiện tại cần tăng **500 cent**, hoặc tính lại từ state; cộng cả 1500 vào 1000 sẽ sai. Nếu dữ liệu là sổ append-only có bản điều chỉnh riêng, cần mô hình **sự kiện bù trừ** thay vì giả sử update nguyên bản. Ngữ nghĩa này phải được định nghĩa trước phép dedup.

## 10. Xung đột cùng ID: xử lý thế nào?

Khi `EventKey` trùng nhưng payload nghiệp vụ khác, không thể suy ra chắc chắn đó là một lần gửi lại:

| Nguyên nhân khả dĩ | Dấu hiệu | Hướng xử lý |
|---|---|---|
| Producer tái sử dụng ID do lỗi | Cùng ID nhưng giao dịch/khách khác | Quarantine và báo lỗi producer |
| Payload bị sửa khi retry | Cùng eventId, amount/timestamp đổi | Xác minh contract bất biến; nếu vi phạm thì báo xung đột |
| Thay schema/chuẩn hóa giữa các lần nhận | Payload thô khác nhưng nội dung chuẩn có thể bằng nhau | So dữ liệu theo cùng phiên bản diễn giải; giữ raw để truy vết |
| Sự kiện hỗ trợ revision rõ ràng | Cùng entity/event group, revision tăng | Dùng version/sequence, áp dụng update theo thứ tự |
| Hệ thống nguồn gộp nhiều luồng ID | ID chỉ duy nhất trong từng tenant/source | Sửa namespace của khóa |

Chính sách “lấy bản cuối” chỉ phù hợp khi có **thứ tự phiên bản đáng tin cậy**. Thứ tự đến mạng, thời điểm consumer nhận hay offset từ hai partition không mặc nhiên xác định phiên bản mới nhất về nghiệp vụ. Nếu hai bản có cùng revision nhưng khác nội dung, đó vẫn là xung đột cần xử lý theo contract.

Nên ghi số lượng xung đột, lưu tham chiếu tới cả hai payload theo chính sách bảo mật và cho phép đối soát. Tránh log toàn bộ dữ liệu thanh toán hoặc thông tin nhận dạng không cần thiết.

## 11. Các kỹ thuật và đánh đổi

| Kỹ thuật | Phù hợp | Ưu điểm | Giới hạn |
|---|---|---|---|
| `HashSet<EventKey>` trong batch | Dữ liệu hữu hạn, key đủ nhỏ | Đơn giản, tra cứu trung bình nhanh | Mất khi restart; không tự phát hiện payload xung đột |
| `Map<EventKey, Payload>` | Batch cần phân loại replay/conflict | So payload theo cùng ID | Tốn bộ nhớ theo số key |
| External sort theo key | Batch rất lớn | Có thể xử lý ngoài RAM | Tốn I/O và cần input snapshot ổn định |
| Unique key trong DB | Nhiều consumer, cần idempotency bền | Ràng buộc nguyên tử tại kho dữ liệu | Chỉ bảo vệ tác động nằm trong transaction/bảo đảm thiết kế |
| Keyed state + checkpoint | Streaming có partition rõ | Đáp ứng replay trong phạm vi retention | TTL, rescale, checkpoint và sink cần phối hợp |
| Bloom filter | Gợi ý key **có thể đã thấy** | Tiết kiệm bộ nhớ | **False positive** có thể làm mất sự kiện thật nếu dùng để drop trực tiếp |
| Hash/fingerprint nội dung | Tìm dữ liệu giống nhau, kiểm tra bất thường | Hữu ích cho data quality | Không định danh event; nguy cơ collision |
| Fuzzy similarity | Dọn dữ liệu con người nhập | Nhận diện ứng viên gần giống | Sai số/false match; cần chính sách và đôi khi xác nhận thủ công |

Một Bloom filter có thể báo “đã thấy” với key thực tế **chưa từng xuất hiện**; do đó với thanh toán, tồn kho hoặc thống kê quan trọng, không nên bỏ bản ghi chỉ dựa vào tín hiệu Bloom dương tính. Có thể dùng nó như tầng lọc trước, rồi xác nhận bằng kho khóa chính xác. Bloom âm tính trong cấu hình đúng cho biết key chưa được ghi vào bộ lọc, nhưng vẫn cần tính đến lifecycle/state chưa đồng bộ.

## 12. Kiểm chứng bằng các ca phân biệt identity và content

Một bộ kiểm thử dedup chỉ đưa vào hai dòng giống hoàn toàn sẽ không phát hiện lỗi nguy hiểm nhất: **xóa nhầm hai sự kiện thật có cùng nội dung**.

| Ca kiểm thử | Dữ liệu | Kết quả mong đợi |
|---|---|---|
| Replay thường | Cùng `EventKey`, cùng payload, khác `receivedAt` | Một lần áp dụng, lần sau `Redelivery` |
| Trùng nội dung khác ID | Khác `eventId`, payload giống nhau | Hai `FirstOccurrence` |
| Trùng ID khác source | `(A, evt-1)` và `(B, evt-1)` | Hai sự kiện nếu ID scoped theo source |
| Cùng ID khác tiền | `evt-1`: 1200 rồi 1500 cent | `IdentityConflict`, không tự ghi đè |
| Event của cùng entity | `ORDER_CREATED` và `ORDER_PAID` cùng orderId | Cả hai được giữ theo danh tính event |
| Producer phát lại với ID mới | Cùng business operation nhưng ID mới | Chỉ loại nếu có operation key đáng tin; khác thì báo thiếu bảo đảm |
| Metadata thay đổi | `deliveryAttempt` hoặc trace ID thay đổi | Không tạo sự kiện mới |
| Khác cách biểu diễn | `12.0` và `12.00` theo contract tiền | So giá trị chuẩn, không so text máy móc |
| Trùng sau restart | Đã ghi sink, crash trước ack, replay | Sink không nhân đôi tác động |
| TTL hết hạn | Replay sau hạn giữ dấu | Kết quả theo cam kết; không tuyên bố chống trùng vô hạn |
| Cạnh tranh giữa worker | Hai worker nhận cùng ID đồng thời | Chỉ một tác động được commit nếu hệ thống cam kết |
| Update và delete | `entityId` cũ có revision mới/tombstone | Cập nhật hoặc loại đóng góp cũ đúng ngữ nghĩa |
| Chi phí state | Hàng triệu key, một key nóng, sink chậm | State và backpressure nằm trong giới hạn đã định |

Ví dụ kiểm trực tiếp các quyết định ở mục 5:

```java
List<DedupDecision> decisions = PaymentDeduplicator.classify(events);

if (decisions.size() != 4
        || !(decisions.get(0) instanceof FirstOccurrence)
        || !(decisions.get(1) instanceof Redelivery)
        || !(decisions.get(2) instanceof FirstOccurrence)
        || !(decisions.get(3) instanceof IdentityConflict)) {
    throw new AssertionError("Event identity classification is incorrect");
}
```

Khi kiểm tổng theo sự kiện, thử **đổi kích thước batch** và **đảo thứ tự các event**. Với nguồn chỉ có replay giống payload và danh tính ổn định, kết quả tập unique cuối phải giữ nguyên. Khi có xung đột cùng ID, đầu ra “giữ bản đầu” có thể phụ thuộc thứ tự; thiết kế tốt nên báo xung đột thay vì âm thầm phát ra một tổng giả ổn định.

## 13. Quan sát và đối soát khi vận hành

Các chỉ số nên có phạm vi và định nghĩa rõ ràng:

| Chỉ số | Cách hiểu |
|---|---|
| `input_attempts` | Số lượt nhận từ transport, **có thể có replay** |
| `unique_event_keys` | Số khóa sự kiện lần đầu được thấy trong phạm vi state |
| `redelivery_count` | Lần nhận trùng khóa, cùng payload nghiệp vụ |
| `identity_conflict_count` | Trùng khóa nhưng khác payload chuẩn |
| `content_equal_different_id` | Cờ chất lượng dữ liệu, **không tự là dữ liệu cần xóa** |
| `invalid_count{reason}` | Bản ghi lỗi schema, ID, đơn vị, timestamp |
| `dedup_state_entries`, `state_evictions` | Số key được lưu và đã hết hạn |
| `replay_age` | Độ trễ từ lần đầu đến lần nhận lại |
| `checkpoint_lag`, `sink_retry_count` | Nguy cơ replay và trùng tác động |

Một metric không nên dùng từng `eventId` hoặc `customerId` làm label vì cardinality cao; dùng nhãn như source loại, mã lỗi và version hợp đồng. ID cụ thể có thể lưu trong log/tracing theo quy định để điều tra, tránh lộ thông tin cá nhân hoặc nhạy cảm.

### Mẫu hợp đồng khử trùng

| Thuộc tính | Quy định minh họa |
|---|---|
| Khóa danh tính | `(sourceId, eventId)`; producer không tái sử dụng trong phạm vi đã công bố |
| Trường so nội dung | `customerId`, `amountCents`, `currency`, `eventTime` sau chuẩn hóa |
| Trường bỏ qua khi so payload | `receivedAt`, `deliveryAttempt`, trace metadata |
| Lần đầu | Phát event vào nhánh xử lý nghiệp vụ |
| Cùng ID, cùng payload | Ghi metric replay, không áp dụng tác động lần nữa |
| Cùng ID, khác payload | Quarantine/xung đột; không tự lấy bản đầu/cuối |
| Khác ID, cùng payload | Giữ cả hai như sự kiện riêng |
| Thời hạn state | Bằng hoặc dài hơn thời hạn replay cần bảo vệ theo cam kết; được ghi thành cấu hình phiên bản |
| Bảo đảm sink | Ghi idempotent/transaction phù hợp với loại tác động |
| Khôi phục | State seen-key và tiến độ nguồn được khôi phục nhất quán trong phạm vi runtime |
| Đối soát | Phân loại first/replay/conflict/invalid với counters và run metadata |

## 14. Câu hỏi tự kiểm tra

1. Hai giao dịch khác `eventId` nhưng cùng khách, cùng tiền và cùng thời gian đến mili giây. Vì sao **không** mặc định bỏ một?
2. Cùng `eventId` được gửi lại với `receivedAt` mới. Field nào nên dùng xác định sự kiện, field nào chỉ dùng theo dõi lần giao?
3. Vì sao `Stream.distinct()` trên một Java record có cả `deliveryAttempt` không tương đương khử trùng theo event ID?
4. Cùng `orderId` có ba sự kiện `CREATED`, `PAID`, `REFUNDED`. Khử trùng theo `orderId` sẽ sai ra sao?
5. Cùng `eventId` nhưng amount thay đổi. Khi nào đó là xung đột, khi nào là bản cập nhật có version hợp lệ?
6. Vì sao state TTL 24 giờ không bảo vệ được một lần replay sau một tuần?
7. Sau khi sink commit, consumer crash trước khi ack; muốn tránh cộng tiền lần nữa cần hợp đồng gì?
8. Một Bloom filter báo key đã thấy. Vì sao không được dùng kết quả ấy để trực tiếp loại giao dịch tài chính?
9. Trong xử lý phân tán, điều gì xảy ra nếu hai lần gửi cùng event được định tuyến sang hai worker không dùng chung state?
10. Với dữ liệu batch, vì sao `content_equal_different_id` không được cộng vào `redelivery_count` khi đối soát?

**Kết luận:** “trùng nội dung” là quan hệ giữa **giá trị**, còn “sự kiện được gửi lại” là quan hệ giữa **các lần giao nhận của một danh tính sự kiện**. Hãy thiết kế khóa ID đúng phạm vi, kiểm tra nội dung chuẩn hóa chỉ để xác minh/xử lý xung đột, giữ riêng các sự kiện thật dù chúng giống nhau và gắn khử trùng với cơ chế ghi idempotent. Những quyết định đó mới giúp pipeline tổng hợp đúng khi dữ liệu được gửi lại, cập nhật, phân trang, xử lý theo lô hoặc phân tán.
