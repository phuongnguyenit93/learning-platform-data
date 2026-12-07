# Ngữ nghĩa giao nhận ít nhất một lần, nhiều nhất một lần và đúng một lần

Trong dataflow, một bản ghi có thể đi qua nhiều ranh giới: producer gửi vào broker, consumer đọc dữ liệu, operator cập nhật state, sink ghi kết quả và hệ thống xác nhận offset. Khi mạng chập chờn hoặc worker dừng đột ngột, một thành phần có thể không biết thao tác trước đó đã thành công hay chưa. Hệ thống phải quyết định gửi lại, bỏ qua hay kiểm tra kết quả đã tồn tại.

Ba ngữ nghĩa giao nhận thường dùng là **at-most-once**, **at-least-once** và **exactly-once**. Chúng mô tả số lần một thông điệp hoặc hiệu ứng được quan sát trong một phạm vi contract. Chúng không có nghĩa chương trình chỉ chạy đúng một lần: task có thể thực thi lại, nhưng kết quả commit phải tuân theo bảo đảm đã chọn.

Bài thuộc chương **Lỗi và khôi phục** của module **DATAFLOW_PROGRAMMING**. Ta sẽ phân biệt delivery, processing và effect semantics; xem thời điểm ACK/commit tạo ra cửa sổ mất hoặc lặp dữ liệu; phân tích retry, replay, idempotency, deduplication, transactional inbox/outbox, checkpoint và sink commit. Các ví dụ dùng Java 17 để minh họa cách consumer xử lý lại an toàn và giới hạn của exactly-once khi có external side effect.

## 1. Ba loại bảo đảm cần phân biệt

Một pipeline có ít nhất ba câu hỏi khác nhau:

1. **Delivery:** message được chuyển tới consumer bao nhiêu lần?
2. **Processing:** logic của consumer có thể được chạy bao nhiêu lần?
3. **Effect:** thay đổi quan sát được ở database, state store hoặc hệ thống bên ngoài xuất hiện bao nhiêu lần?

Ba con số này không nhất thiết giống nhau. Broker có thể giao cùng message hai lần, consumer có thể chạy logic hai lần, nhưng database chỉ cập nhật một lần nếu consumer dùng idempotency key và transaction phù hợp.

| Ngữ nghĩa | Bảo đảm chính | Rủi ro còn lại |
| --- | --- | --- |
| At-most-once | Một message/operation được xử lý tối đa một lần trong contract | Có thể mất nếu xác nhận trước khi effect bền vững |
| At-least-once | Message tiếp tục được giao/xử lý cho tới khi xác nhận | Có thể lặp nếu effect thành công nhưng ACK chưa được ghi nhận |
| Exactly-once | Effect logic được commit đúng một lần trong phạm vi contract | Cần transaction, deduplication hoặc sink idempotent; không tự mở rộng sang mọi hệ thống bên ngoài |

### 1.1. Delivery không phải execution

Giả sử consumer nhận event order-42, cập nhật số dư rồi bị crash trước khi ACK. Broker không biết effect đã xảy ra và giao lại event. Consumer chạy lần thứ hai.

- Delivery count: 2.
- Execution count: 2.
- Effect count: có thể là 2 nếu cộng tiền trực tiếp; có thể là 1 nếu effect có deduplication.

Vì vậy, khi nói exactly-once, cần nêu rõ **exactly-once effect ở đâu**: trong state của stream processor, trong một database transaction, trong output topic hay cả chuỗi từ source tới external service.

### 1.2. Phạm vi contract

Một bảo đảm có thể chỉ áp dụng trong:
- Một consumer group.
- Một partition và offset range.
- Một checkpoint của stream processor.
- Một database transaction.
- Một topic đầu ra.
- Một cặp source/sink có transaction integration.

Không nên suy rộng bảo đảm của một ranh giới thành bảo đảm toàn hệ thống. Exactly-once trong stream runtime không tự bảo đảm email, thanh toán hoặc HTTP request tới dịch vụ không tham gia transaction sẽ chỉ xảy ra một lần.

## 2. At-most-once: xác nhận trước, có thể mất dữ liệu

At-most-once thường được triển khai bằng cách ACK hoặc commit offset trước khi xử lý effect.

~~~mermaid
sequenceDiagram
    participant C as Consumer
    participant B as Broker
    participant S as Sink

    B->>C: Deliver event 42
    C->>B: ACK / commit offset
    B-->>C: ACK recorded
    Note over C: Process crashes
    Note over S: No effect was committed
~~~

Nếu consumer crash sau ACK nhưng trước khi ghi sink, broker xem message đã hoàn tất và không giao lại. Event bị mất khỏi effect của pipeline.

Ưu điểm:
- Không tạo duplicate do broker redelivery trong phạm vi ACK.
- Độ trễ có thể thấp.
- Phù hợp với telemetry hoặc cập nhật tạm thời khi mất một phần dữ liệu được chấp nhận.

Nhược điểm:
- Có thể mất message khi crash, timeout hoặc lỗi trước effect.
- Không phù hợp với ledger, order, inventory hoặc dữ liệu cần đầy đủ.
- Nếu ACK được gửi nhưng response bị mất, trạng thái thực tế có thể mơ hồ; broker có thể đã ghi ACK dù consumer không biết.

### 2.1. Ví dụ

Consumer đọc offset 100, commit offset 101 rồi mới xử lý record 100. Nếu process chết giữa hai bước, lần chạy mới bắt đầu ở offset 101. Record 100 không được xử lý lại.

At-most-once không đồng nghĩa mọi message luôn được xử lý đúng một lần. Nó có nghĩa message không được xử lý lại theo contract; một số message có thể không tạo effect nào.

## 3. At-least-once: xử lý trước, xác nhận sau

At-least-once thường xử lý message và commit ACK/offset sau khi effect đã được xác nhận bền vững.

~~~mermaid
sequenceDiagram
    participant B as Broker
    participant C as Consumer
    participant S as Sink

    B->>C: Deliver event 42
    C->>S: Apply effect
    S-->>C: Commit successful
    Note over C: Crash before ACK
    B->>C: Redeliver event 42
    C->>S: Apply effect again
    S-->>C: Commit successful
    C->>B: ACK / commit offset
~~~

Cách này giảm nguy cơ mất message: nếu consumer chết trước khi ACK, broker giao lại. Tuy nhiên, crash sau sink commit và trước ACK có thể làm effect lặp.

At-least-once phù hợp khi:
- Sink hỗ trợ idempotent upsert.
- Effect có thể được deduplicated.
- Duplicate được chấp nhận hoặc có thể reconcile.
- Ưu tiên không mất dữ liệu hơn tránh xử lý lặp.

### 3.1. Cửa sổ duplicate

Các bước thường là:

1. Consumer nhận message.
2. Consumer xử lý và ghi sink.
3. Sink commit thành công.
4. Consumer gửi ACK hoặc commit offset.
5. Broker ghi nhận ACK.

Nếu process dừng ở bước 3, 4 hoặc response của bước 5 bị mất, consumer có thể nhận lại message. Đây là cửa sổ duplicate cốt lõi của at-least-once.

### 3.2. ACK sau khi effect bền vững

Không nên ACK chỉ vì:
- Message đã được đưa vào RAM queue.
- Async task đã được schedule.
- HTTP request đã được gửi nhưng chưa có kết quả.
- Write buffer đã nhận dữ liệu nhưng chưa flush/commit.
- Future đã được tạo nhưng chưa hoàn tất.

ACK phải gắn với điểm mà hệ thống có thể phục hồi effect theo contract. Nếu effect chỉ nằm trong RAM rồi process crash, message có thể bị mất dù consumer đã ACK.

## 4. Exactly-once: effect logic chỉ được commit một lần

Exactly-once thường đạt được bằng một trong hai hướng:

- **Atomic transaction:** input position, state update và output commit nằm trong một transaction/checkpoint protocol.
- **Idempotency/deduplication:** cho phép message được giao và xử lý lại, nhưng sink nhận diện cùng logical operation và chỉ áp dụng effect một lần.

~~~mermaid
flowchart TD
    I["Message có event ID ổn định"] --> C["Consumer nhận"]
    C --> D{"Đã xử lý event ID?"}
    D -->|Có| A["Không áp dụng effect lần nữa"]
    D -->|Chưa| T["Transaction"]
    T --> S["Ghi dedupe marker"]
    T --> E["Cập nhật business state"]
    S --> K["Commit cùng nhau"]
    E --> K
    K --> A
    A --> ACK["ACK / commit offset"]
~~~

Điều quan trọng là dedupe marker và business effect phải được commit nguyên tử. Nếu marker được ghi trước effect rồi crash, lần retry có thể bị bỏ qua dù effect chưa xảy ra. Nếu effect được ghi trước marker rồi crash, lần retry có thể tạo effect lần hai.

Exactly-once không yêu cầu code chỉ chạy một lần. Consumer có thể nhận lại message và chạy lại, nhưng các lần chạy phải hội tụ về một effect đã commit.

### 4.1. Exactly-once trong phạm vi nào?

Một database có thể bảo đảm event ID chỉ được áp dụng một lần bằng unique constraint và transaction. Điều đó không tự bảo đảm một message đồng thời được publish đúng một lần lên broker khác.

Tương tự, stream processor có thể atomically commit operator state và source offsets trong checkpoint, nhưng nếu HTTP API bên ngoài không hỗ trợ idempotency key thì request vẫn có thể được thực hiện hai lần.

Hãy mô tả bảo đảm theo ranh giới cụ thể, ví dụ:
- Exactly-once state transition trong state backend.
- Exactly-once output records trong transactional topic.
- Exactly-once database effect theo event ID.
- At-least-once delivery tới external API với provider idempotency key.

## 5. Thời điểm ACK/commit quyết định cửa sổ lỗi

Bảng sau cho thấy vì sao chỉ đổi thứ tự hai thao tác có thể thay đổi semantics:

| Thứ tự | Crash window | Hệ quả |
| --- | --- | --- |
| ACK rồi effect | Sau ACK, trước effect | Message bị mất |
| Effect rồi ACK | Sau effect, trước ACK | Message được giao lại; effect có thể lặp |
| Atomic effect + ACK/offset | Trước transaction commit | Cả hai chưa có hiệu lực |
| Atomic effect + ACK/offset | Sau transaction commit | Cả hai đã có hiệu lực |
| Effect có dedupe rồi ACK | Sau effect, trước ACK | Redelivery không tạo effect lần hai |

Nếu source broker và sink không hỗ trợ transaction chung, không thể chỉ sắp xếp thứ tự ACK và write để loại bỏ cả mất dữ liệu lẫn duplicate. Cần idempotency, outbox/inbox hoặc một giao thức phối hợp khác.

## 6. Retry, timeout và kết quả không xác định

Một timeout không chứng minh operation thất bại. Consumer có thể gửi request, sink đã commit, nhưng response bị mất trên mạng. Khi retry, operation có thể chạy lần nữa.

Ví dụ:
- Consumer gửi charge(order-42, 500).
- Payment service thực hiện charge.
- Response bị mất.
- Consumer timeout và gửi lại.
- Nếu service không có idempotency key, khách hàng có thể bị charge hai lần.

Retry cần phân loại:
- **Transient failure:** timeout, throttling, connection reset; có thể retry.
- **Permanent failure:** schema invalid, dữ liệu không hợp lệ; retry vô hạn không giúp.
- **Ambiguous outcome:** không biết sink đã commit chưa; cần query trạng thái hoặc retry với cùng idempotency key.
- **Stale ownership:** task không còn lease; dừng commit và chờ assignment mới.

### 6.1. Backoff và jitter

Một policy thường dùng:
- Exponential backoff để tăng khoảng chờ sau mỗi lần lỗi.
- Jitter để nhiều worker không retry cùng thời điểm.
- Giới hạn số lần hoặc tổng thời gian retry.
- Giới hạn số request in-flight.
- Reset retry counter sau khi có tiến triển bền vững.

Không retry dồn dập khi database hoặc broker đang quá tải; điều đó có thể làm sự cố kéo dài hơn.

### 6.2. Poison message và dead-letter queue

Một message luôn làm consumer lỗi có thể chặn partition. Có thể retry có giới hạn rồi chuyển message sang DLQ để điều tra.

DLQ là một quyết định về semantics:
- Message đã được ghi bền vững vào DLQ thì consumer có thể ACK source theo contract.
- Nếu DLQ write thành công nhưng source ACK thất bại, message có thể được đưa vào DLQ lần nữa.
- Dùng event ID ổn định để deduplicate DLQ record.
- Theo dõi số lượng, tuổi và tỷ lệ message trong DLQ.
- Quy định replay sau khi sửa lỗi.

Chuyển message sang DLQ không có nghĩa business effect đã được thực hiện. Nó có nghĩa pipeline đã cách ly message theo policy. Nếu nghiệp vụ yêu cầu không được bỏ qua bất kỳ event nào, DLQ cần quy trình xử lý và xác nhận hoàn tất.

## 7. Idempotency: cho phép gọi lại mà không lặp effect

Một operation là idempotent nếu thực hiện một lần hay nhiều lần với cùng input vẫn tạo cùng trạng thái cuối:

\[
f(f(s, x), x) = f(s, x)
\]

Ví dụ đặt trạng thái đơn hàng thành PAID có thể idempotent nếu cập nhật theo order ID và version. Cộng thêm 500 vào số dư không idempotent nếu mỗi lần gọi đều cộng tiếp.

### 7.1. Idempotency key

Một key ổn định định danh logical operation:

~~~text
idempotencyKey = (consumerName, eventId, operationVersion)
~~~

Yêu cầu:
- Event ID phải ổn định qua producer retry và consumer replay.
- Không tạo ID mới cho mỗi attempt.
- Key phải có scope rõ ràng: consumer, tenant, operation hoặc sink.
- Payload khác nhau nhưng cùng key phải được phát hiện là conflict, không âm thầm coi là duplicate hợp lệ.
- Dedupe retention phải dài hơn khoảng thời gian có thể replay.

Nếu chỉ dùng offset, key thường cần cả topic, partition và offset. Offset có ý nghĩa trong một partition; không nên coi offset 100 của hai partition khác nhau là cùng một event.

### 7.2. Deduplication store

Một bảng inbox hoặc processed-events có unique key giúp nhận diện event đã áp dụng:

~~~sql
CREATE TABLE processed_events (
    consumer_name TEXT NOT NULL,
    event_id TEXT NOT NULL,
    processed_at TIMESTAMP NOT NULL,
    PRIMARY KEY (consumer_name, event_id)
);
~~~

Trong cùng transaction:
1. Insert event ID.
2. Nếu insert mới thành công, áp dụng business update.
3. Nếu unique conflict, event đã được xử lý; bỏ qua business update.
4. Commit transaction.
5. Chỉ sau commit mới ACK source.

Cú pháp insert-if-absent khác nhau giữa các database. Điều quan trọng là unique constraint và business update nằm trong cùng transaction.

### 7.3. Idempotent upsert

Một sink có thể lưu trạng thái mới nhất theo logical key và revision:

~~~sql
-- Pseudocode SQL: cú pháp conditional upsert phụ thuộc database
UPDATE account_projection
SET balance = :new_balance,
    last_event_sequence = :sequence
WHERE account_id = :account_id
  AND last_event_sequence < :sequence;
~~~

Nếu cùng event được gửi lại, điều kiện sequence ngăn cập nhật lần hai. Cần đảm bảo sequence có thứ tự và update được thực hiện nguyên tử; nếu có gap, phải áp dụng policy chờ/reorder phù hợp.

### 7.4. Retention của dedupe marker

Nếu xóa marker sau 24 giờ nhưng broker cho phép replay 7 ngày, một event cũ có thể tạo effect lần nữa vào ngày thứ ba. Dedupe retention phải dựa trên:
- Source retention.
- Checkpoint restore horizon.
- Maximum retry/replay window.
- Backup restore policy.
- Thời gian xử lý DLQ và backfill.

Nếu không thể giữ marker lâu như replay horizon, cần một version/sequence bền vững khác hoặc quy trình backfill có epoch riêng.

## 8. Transactional inbox và outbox

Inbox và outbox giải quyết hai ranh giới phổ biến giữa database và message broker.

### 8.1. Transactional inbox

Consumer nhận message và cần cập nhật database:
- Insert event ID vào inbox.
- Cập nhật business table nếu event ID chưa tồn tại.
- Commit cả hai trong một database transaction.
- ACK broker sau commit.

Nếu crash sau database commit nhưng trước ACK, broker giao lại. Inbox nhận ra event đã tồn tại và không lặp business update.

### 8.2. Transactional outbox

Producer cập nhật database và cần publish event tương ứng. Nếu ghi database trước rồi crash trước publish, event bị thiếu. Nếu publish trước rồi database rollback, event mô tả một thay đổi chưa xảy ra.

Outbox ghi business update và output intent trong cùng transaction:

~~~mermaid
sequenceDiagram
    participant A as Application
    participant D as Database
    participant P as Outbox publisher
    participant B as Broker

    A->>D: Transaction: update business row
    A->>D: Insert outbox event
    D-->>A: Commit
    P->>D: Read unpublished outbox rows
    P->>B: Publish event with stable ID
    B-->>P: Broker confirms
    P->>D: Mark outbox row published
~~~

Publisher có thể crash sau broker publish nhưng trước khi đánh dấu outbox row đã gửi. Khi restart, nó gửi lại event. Vì vậy outbox thường cung cấp at-least-once publication; consumer cần inbox/idempotency hoặc broker transaction để tránh duplicate effect.

### 8.3. Inbox và outbox kết hợp

Một chuỗi phổ biến:
1. Service A cập nhật business state và outbox trong một DB transaction.
2. Publisher gửi event từ outbox theo at-least-once.
3. Service B nhận event.
4. Inbox và business update của B commit trong một DB transaction.
5. Service B ACK broker sau commit.

Cách này không cần một distributed transaction xuyên suốt hai database và broker, nhưng cần stable event ID, retention và quy trình replay.

## 9. Exactly-once trong stream processor

Một stream processor stateful thường phải đồng bộ:
- Source offsets đã đọc.
- Operator state.
- Timers và watermark.
- Pending output.
- Sink transaction hoặc commit marker.

Checkpoint phải biểu diễn một **consistent cut**: state của operator và vị trí input tương ứng với cùng một ranh giới logic.

~~~mermaid
flowchart LR
    S["Source offsets"] --> C["Checkpoint barrier"]
    C --> O1["Operator state A"]
    C --> O2["Operator state B"]
    O1 --> K["Checkpoint commit"]
    O2 --> K
    K --> T["Sink transaction commit"]
~~~

Các runtime có thể dùng checkpoint barriers, snapshot/restore và transactional sink. Khi restore:
1. Nạp state snapshot.
2. Khôi phục source offsets tương ứng.
3. Khôi phục timer/watermark/operator state.
4. Replay phần input chưa thuộc checkpoint đã commit.
5. Commit output theo transaction hoặc idempotent sink.

Nếu state được snapshot ở thời điểm khác với source offset, có thể bỏ record hoặc áp dụng lặp.

### 9.1. Two-phase commit

Một số sink dùng giao thức prepare/commit:
- **Prepare:** ghi output vào transaction chưa hiển thị/commit.
- **Checkpoint complete:** runtime xác nhận checkpoint thành công.
- **Commit:** sink transaction được commit để output trở nên visible.
- **Abort/recovery:** transaction chưa commit được abort hoặc khôi phục theo coordinator metadata.

Coordinator restart cần biết transaction nào đã prepare, checkpoint nào đã hoàn tất và transaction nào phải commit/abort. Transaction timeout và orphan transaction cũng cần policy rõ.

### 9.2. Exactly-once có giới hạn theo connector

Một runtime có thể cung cấp exactly-once cho state backend và một số sink connector. Connector khác chỉ hỗ trợ at-least-once. Cần đọc contract của từng source/sink:
- Source có replay và offset commit không?
- State backend có snapshot bền vững không?
- Sink có transaction hoặc upsert idempotent không?
- Recovery có thể reconcile transaction chưa rõ kết quả không?

Không được suy ra guarantee của toàn pipeline từ guarantee của riêng source.

## 10. Ordering và commit offset khi xử lý song song

Nhiều broker lưu thứ tự trong từng partition. Consumer có thể xử lý nhiều record đồng thời, nhưng offset commit phải phản ánh một prefix liên tục đã hoàn tất.

Ví dụ:
- Offset 10 hoàn tất.
- Offset 11 đang xử lý.
- Offset 12 hoàn tất.

Consumer không được commit next offset 13 vì khi restart, offset 11 sẽ bị bỏ qua. Nó chỉ được commit next offset 11, tức mọi record trước 11 đã hoàn tất.

~~~mermaid
flowchart LR
    A["Offset 10<br/>Done"] --> C["Commit next offset 11"]
    B["Offset 11<br/>Pending"] --> D["Chưa thể commit qua 11"]
    E["Offset 12<br/>Done"] --> D
~~~

Khi offset 11 hoàn tất, consumer có thể commit next offset 13. Với nhiều partition, mỗi partition có tiến độ và commit position riêng.

### 10.1. Per-key ordering

Nếu nghiệp vụ cần thứ tự theo account ID hoặc order ID:
- Partition theo key ổn định.
- Xử lý tuần tự trong partition hoặc serialize update theo key.
- Dùng sequence/version để phát hiện gap và duplicate.
- Không giả định thứ tự giữa các partition.

Exactly-once không tự bảo đảm thứ tự nghiệp vụ. Một hệ thống có thể không duplicate nhưng vẫn áp dụng event sai thứ tự.

## 11. Java 17: consumer at-least-once với transactional inbox

Ví dụ sau mô tả consumer có thể nhận event nhiều lần nhưng database chỉ áp dụng business effect một lần. Interface InboxStore.applyOnce phải thực hiện insert dedupe marker và business update trong cùng transaction bền vững.

~~~java
import java.util.Objects;

public final class AtLeastOnceConsumer {
    public record Event(
        String eventId,
        String accountId,
        long amountMinor
    ) {}

    public record Message(
        String messageId,
        Event event
    ) {}

    public interface Broker {
        void acknowledge(String messageId);
    }

    public interface InboxStore {
        // true nếu event mới được áp dụng; false nếu event đã xử lý.
        // Dedupe marker và business update phải commit cùng transaction.
        boolean applyOnce(Event event) throws Exception;
    }

    private final Broker broker;
    private final InboxStore store;

    public AtLeastOnceConsumer(Broker broker, InboxStore store) {
        this.broker = Objects.requireNonNull(broker);
        this.store = Objects.requireNonNull(store);
    }

    public void onMessage(Message message) throws Exception {
        Event event = message.event();

        if (event.eventId() == null || event.eventId().isBlank()) {
            throw new IllegalArgumentException("Missing stable event ID");
        }

        // Có thể được gọi lại nếu ACK thất bại hoặc response bị mất.
        store.applyOnce(event);

        // Chỉ ACK sau khi transaction trong store đã commit.
        broker.acknowledge(message.messageId());
    }
}
~~~

### 11.1. Phân tích các điểm crash

| Điểm crash | Điều xảy ra khi retry |
| --- | --- |
| Trước applyOnce | Event được giao lại và được áp dụng |
| Trong transaction trước commit | Transaction rollback; retry áp dụng event |
| Sau DB commit, trước ACK | Event được giao lại; inbox nhận ra duplicate và bỏ qua effect |
| Sau ACK | Broker không cần giao lại theo contract |

Ví dụ cho phép delivery và method onMessage chạy nhiều lần. Business effect trong database chỉ được commit một lần nếu applyOnce thực sự atomic và event ID ổn định.

### 11.2. Vì sao không ACK trong finally?

Nếu ACK nằm trong finally, consumer có thể xác nhận message ngay cả khi applyOnce ném exception hoặc transaction rollback. Khi đó event bị mất khỏi retry path.

ACK phải nằm sau commit thành công. Nếu ACK call timeout với kết quả không rõ, để broker có thể redeliver; inbox xử lý duplicate an toàn.

### 11.3. Phạm vi của ví dụ

- InboxStore cần database transaction và unique constraint; interface Java không tự tạo durability.
- Broker ACK và database commit không nằm trong cùng transaction.
- Cơ chế inbox biến duplicate delivery thành một business effect duy nhất trong database.
- Nếu method gọi thêm HTTP API hoặc gửi email, các side effect đó vẫn cần idempotency/transaction riêng.

## 12. External side effect và giới hạn exactly-once

Các thao tác như gửi email, SMS, gọi HTTP, tạo ticket hoặc charge payment thường nằm ngoài transaction của stream processor.

Nếu consumer gọi API rồi crash trước khi lưu ACK:
- API có thể đã thực hiện side effect.
- Consumer retry.
- API có thể thực hiện lần nữa.

Các chiến lược:
- Gửi idempotency key ổn định mà provider hỗ trợ.
- Query operation status trước khi retry khi API hỗ trợ.
- Ghi intent vào outbox và dùng publisher có retry.
- Dùng saga/compensation nếu nghiệp vụ cho phép đảo ngược.
- Reconcile định kỳ giữa local state và provider.
- Đưa operation vào trạng thái pending/unknown khi kết quả timeout mơ hồ.

Compensation không phải rollback hoàn hảo. Ví dụ gửi email không thể thu hồi email đã đến hộp thư; hoàn tiền cũng không làm cho lần charge ban đầu chưa từng xảy ra. Nên thiết kế API và contract để thể hiện trạng thái operation thay vì giả định external side effect có thể exactly-once tự nhiên.

## 13. Producer retry và duplicate message

Duplicate có thể xuất hiện trước khi consumer nhận message:
- Producer gửi thành công nhưng không nhận ACK.
- Producer retry cùng logical event.
- Application tạo lại event sau restart.
- Outbox publisher gửi lại row chưa được đánh dấu published.

Nên dùng:
- Stable event ID được tạo trước lần gửi đầu.
- Producer idempotence hoặc sequence khi broker hỗ trợ.
- Outbox row ID làm event ID.
- Consumer inbox để deduplicate ở nơi effect được commit.
- Payload hash/version để phát hiện cùng ID nhưng nội dung khác.

Idempotent producer có thể ngăn duplicate do retry ở protocol broker, nhưng không tự ngăn ứng dụng tạo hai event mới cho cùng một business action.

## 14. Retry, DLQ và tính đầy đủ của dữ liệu

Retry policy ảnh hưởng tới liveness và ordering:
- Retry vô hạn có thể giữ partition tại một poison message.
- Skip message có thể làm aggregate sai hoặc tạo lỗ hổng sequence.
- DLQ bảo toàn payload để xử lý sau, nhưng luồng chính đã tiến qua event đó.
- Reorder buffer có thể giữ message sau khi phát hiện sequence gap, nhưng cần quota và timeout.

Một contract cần quy định:
- Retry tối đa bao nhiêu lần hoặc trong bao lâu?
- Lỗi nào retry, lỗi nào permanent?
- Khi nào chuyển DLQ?
- Ai chịu trách nhiệm replay DLQ?
- Replay có giữ event ID gốc không?
- Có cho phép phát correction sau khi downstream đã xử lý event tiếp theo không?
- Thứ tự theo partition/key được phục hồi thế nào?

Nếu replay DLQ tạo event ID mới, inbox không nhận ra đó là event cũ và có thể áp dụng effect lần nữa. Thông thường nên giữ original event ID và thêm replay attempt/source metadata.

## 15. Quan sát delivery semantics

Các metric hữu ích:

| Metric | Ý nghĩa |
| --- | --- |
| messages_delivered_total | Tổng lượt giao message |
| messages_acked_total | Tổng ACK/commit |
| messages_redelivered_total | Số lượt giao lại |
| processing_attempts_total | Số lần logic được chạy |
| deduplicated_events_total | Số event bị bỏ qua do đã xử lý |
| idempotency_conflicts_total | Cùng key nhưng payload/version mâu thuẫn |
| source_commit_lag | Khoảng cách giữa vị trí đọc và commit |
| sink_commit_failures_total | Số lần sink commit thất bại |
| outbox_pending_count | Số outbox row chưa publish |
| inbox_rows_count | Số marker đã xử lý |
| dlq_messages_total | Số message cách ly |
| unknown_external_outcomes_total | Số side effect có kết quả chưa xác định |

Theo dõi thêm:
- Tỷ lệ duplicate theo source/partition.
- Tuổi message lâu nhất chưa ACK.
- Số offset hoàn tất nhưng chưa commit được vì gap.
- Retry delay và số lần retry.
- Dedupe retention so với source retention.
- Chênh lệch giữa DB commit và broker ACK.
- Số transaction prepare quá hạn.

Không dùng từng event ID làm metric label có cardinality cao. Dùng structured log/trace với eventId, partition, offset, attempt và idempotencyKey để truy vết.

## 16. Kiểm thử failure window

Kiểm thử phải chủ động dừng process ở các ranh giới commit, không chỉ kiểm tra happy path.

| Điểm dừng/crash | At-most-once | At-least-once không dedupe | At-least-once + inbox |
| --- | --- | --- | --- |
| Trước effect | Có thể mất nếu ACK đã commit | Redelivery và xử lý | Redelivery và xử lý |
| Sau effect, trước ACK | Message đã ACK thì không retry | Effect có thể lặp | Duplicate bị inbox bỏ qua |
| ACK response bị mất | Có thể không rõ broker đã ACK chưa | Có thể redelivery | Có thể redelivery, effect vẫn một lần |
| DB transaction rollback | Nếu đã ACK: có thể mất | Retry effect | Retry effect |
| Sau DB commit, trước ACK | Tùy thứ tự có thể mất | Duplicate effect | Duplicate delivery, không duplicate effect |

Các test nên bao gồm:
1. Crash trước khi sink bắt đầu.
2. Crash giữa transaction.
3. Crash sau DB commit nhưng trước ACK.
4. ACK request timeout và broker redelivery.
5. Hai consumer xử lý cùng event đồng thời.
6. Cùng event ID nhưng payload khác.
7. Replay sau khi dedupe marker hết retention.
8. Offset hoàn tất không liên tục do xử lý song song.
9. Outbox publish thành công nhưng mark-published thất bại.
10. External API thành công nhưng response bị mất.
11. DLQ replay sau khi business state đã tiến xa.
12. Restore checkpoint và phát lại changelog.

Bất biến quan trọng:
- Không ACK trước điểm durability đã định.
- Cùng logical event không tạo business effect trùng trong phạm vi idempotency contract.
- Không commit offset vượt qua record chưa hoàn tất.
- Dedupe marker và business update không thể commit riêng rẽ.
- Retry giữ nguyên logical event ID.
- External side effect có idempotency hoặc trạng thái reconciliation.
- Guarantee được ghi rõ cho từng ranh giới source, state và sink.

## 17. Sai lầm thường gặp

| Sai lầm | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Gọi at-least-once là exactly-once | Duplicate effect bị bỏ sót | Tách delivery và effect semantics |
| ACK trước khi effect bền vững | Mất message khi crash | ACK sau commit hoặc dùng transaction |
| Effect rồi ACK nhưng không dedupe | Duplicate khi crash giữa hai bước | Inbox, idempotency key hoặc sink upsert |
| Tạo event ID mới mỗi lần retry | Dedupe không nhận ra cùng operation | Giữ stable ID từ lần đầu |
| Ghi dedupe marker và business state riêng rẽ | Marker không khớp effect | Commit trong cùng transaction |
| Xóa marker quá sớm | Replay cũ tạo effect lần nữa | Retention theo replay horizon |
| Commit offset vượt qua record pending | Bỏ mất record chưa xử lý | Commit contiguous completed prefix |
| Dùng exactly-once của source để suy ra sink | External output vẫn duplicate/mất | Kiểm tra contract từng connector |
| Retry mọi lỗi vô hạn | Poison message chặn partition | Phân loại lỗi, backoff, DLQ |
| DLQ rồi quên replay | Dữ liệu nghiệp vụ thiếu | Quy trình ownership, audit và backfill |
| Gọi payment API không có idempotency key | Có thể charge hai lần | Provider key và reconciliation |
| Coi timeout là thất bại chắc chắn | Retry tạo side effect lặp | Xử lý ambiguous outcome |

## 18. Bài tập tự luyện

**Bài 1 — Chọn thứ tự ACK.**

Consumer muốn at-least-once. Nên ACK trước hay sau khi database transaction commit?

*Gợi ý:* Sau commit. Nếu crash sau commit nhưng trước ACK, event được giao lại; inbox/idempotency cần ngăn effect lặp.

**Bài 2 — Cửa sổ duplicate.**

Database đã cập nhật số dư, nhưng consumer crash trước ACK. Điều gì xảy ra nếu không có dedupe?

*Gợi ý:* Broker giao lại và số dư có thể được cộng lần thứ hai.

**Bài 3 — Exactly-once scope.**

Stream processor commit operator state và source offset bằng checkpoint transaction. Nó gọi thêm một HTTP API không hỗ trợ idempotency key. Có thể tuyên bố exactly-once cho HTTP effect không?

*Gợi ý:* Không. HTTP side effect nằm ngoài transaction và có thể lặp khi response/ACK bị mất.

**Bài 4 — Idempotency key.**

Producer retry cùng order nhưng tạo event ID mới mỗi lần. Vì sao inbox không deduplicate được?

*Gợi ý:* Inbox thấy các logical operation khác nhau. ID phải ổn định qua mọi retry.

**Bài 5 — Offset liên tục.**

Offset 10 và 12 đã hoàn tất, offset 11 đang pending. Next offset tối đa có thể commit là bao nhiêu?

*Gợi ý:* 11, vì chỉ offset 10 và các record trước nó đã hoàn tất; chưa thể commit qua offset 11.

**Bài 6 — Transactional outbox.**

Publisher đã gửi event thành công nhưng crash trước khi đánh dấu outbox row published. Khi restart, điều gì cần xảy ra?

*Gợi ý:* Publisher có thể gửi lại; consumer cần stable event ID và inbox/idempotency.

**Bài 7 — Dedupe retention.**

Source giữ dữ liệu 7 ngày nhưng inbox marker chỉ giữ 1 ngày. Rủi ro khi replay sau 3 ngày là gì?

*Gợi ý:* Marker đã bị xóa, event cũ có thể tạo business effect lần nữa.

**Bài 8 — Poison message.**

Một event schema sai liên tục thất bại và chặn partition. Hãy nêu cách xử lý mà vẫn giữ khả năng điều tra và replay.

*Gợi ý:* Retry có giới hạn, ghi payload/metadata vào DLQ bền vững, ACK source sau khi DLQ commit, giữ event ID gốc và có quy trình sửa rồi replay.

## Kết luận

**At-most-once** tránh xử lý lặp nhưng có thể mất message nếu xác nhận trước effect. **At-least-once** ưu tiên không mất message bằng cách xử lý trước rồi ACK, đổi lại có thể giao và chạy lại. **Exactly-once** bảo đảm effect logic chỉ commit một lần trong một phạm vi xác định, thường nhờ transaction/checkpoint hoặc idempotency và deduplication.

Để chọn đúng semantics, phải xác định ranh giới source, operator state, database và external sink; đặt ACK sau durability point; giữ event ID ổn định; commit dedupe marker cùng business update; quản lý offset theo prefix liên tục; và kiểm thử các điểm crash giữa effect với ACK. Transactional inbox/outbox giúp phối hợp database với broker, còn external API cần idempotency key hoặc reconciliation riêng. Exactly-once là contract của toàn bộ đường đi được bảo vệ, không phải nhãn có thể tự suy ra từ một thành phần đơn lẻ.
