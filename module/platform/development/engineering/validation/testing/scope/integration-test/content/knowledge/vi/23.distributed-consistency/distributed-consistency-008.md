# Tái khởi động hoặc phát lại khi công việc bị ngắt

## 1. Vì sao restart không đơn giản là chạy lại từ đầu?

Một hệ thống xử lý đơn hàng nhận event từ Kafka, cập nhật PostgreSQL rồi gọi dịch vụ vận chuyển. Consumer nhận event `ShipmentRequested`, ghi reservation vào database và gửi HTTP request tạo shipment. Provider đã tạo shipment, nhưng process chết trước khi lưu provider reference và commit Kafka offset. Khi consumer khởi động lại, Kafka giao lại event. Nếu code gửi một request mới với idempotency key khác, khách hàng có thể bị tạo hai shipment cho cùng một đơn.

Một tình huống khác: batch job đã xử lý 9.000 records trong một file lớn, process dừng ở record tiếp theo. Chạy lại từ đầu có thể tạo dữ liệu trùng, gửi email lần hai hoặc ghi đè kết quả mới bằng dữ liệu cũ. Chạy tiếp từ một checkpoint sai có thể bỏ qua records chưa commit.

Vì vậy, **restart, resume và replay là các thao tác có semantics khác nhau**. Hệ thống phải biết công việc đã hoàn tất tới đâu, side effect nào đã commit, phần nào có thể lặp lại và điều kiện nào cần đối soát trước khi tiếp tục.

Bài **“Tái khởi động hoặc phát lại khi công việc bị ngắt”** thuộc chương **Nhất quán phân tán** của mô-đun **VALIDATION_TESTING_SCOPE_INTEGRATION_TEST**. Mô-đun học cách kiểm thử tương tác thật giữa API, service, database, messaging và phụ thuộc bên ngoài bằng JUnit, Spring TestContext, Testcontainers, fixture và transaction để tạo bộ test ổn định trong CI.

### Sau bài này, người học có thể

1. Phân biệt restart, resume, retry, replay, redrive và rebuild.
2. Nhận diện crash windows giữa database commit, message acknowledgment và external side effects.
3. Thiết kế checkpoint bền vững, inbox/outbox, idempotency key và version guard.
4. Khôi phục Kafka consumer từ committed offset mà không bỏ mất hoặc nhân business effects.
5. Phát lại một khoảng event có kiểm soát, không làm ảnh hưởng consumer group production.
6. Rebuild read model từ event history hoặc snapshot với cutover an toàn.
7. Kiểm thử crash/restart bằng PostgreSQL và Kafka Testcontainers.
8. Xây dựng recovery runbook, metrics và CI scenarios có deadline rõ.

## 2. Phân biệt restart, resume, retry, replay, redrive và rebuild

Các từ này thường bị dùng thay nhau, nhưng chúng mô tả những hành động khác nhau:

| Thuật ngữ | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Restart** | Khởi động lại process/container/service sau khi dừng | Kubernetes tạo lại consumer pod |
| **Resume** | Tiếp tục một công việc từ checkpoint đã lưu | Batch job tiếp tục từ cursor cuối đã commit |
| **Retry** | Thử lại một operation thất bại | Gửi lại HTTP request sau 503 |
| **Replay** | Đọc và xử lý lại records đã tồn tại | Đọc Kafka events từ offset cũ để rebuild projection |
| **Redrive** | Đưa message lỗi/DLT trở lại luồng xử lý | Chuyển dead-letter event về retry topic |
| **Rebuild** | Tạo lại state derived từ source/history | Dựng lại projection mới từ event log |

Restart chỉ khôi phục tiến trình. Nó không tự biết công việc nên tiếp tục từ đâu. Resume cần checkpoint đúng. Retry cần biết operation có an toàn khi lặp hay không. Replay có thể cố ý chạy lại những event đã xử lý, nên cần chế độ bảo vệ side effects. Rebuild thường tạo một projection mới rồi chuyển traffic sau khi đã bắt kịp source.

### Một câu hỏi phải trả lời trước khi restart

**Nếu chạy lại đúng operation vừa bị ngắt, điều gì có thể xảy ra lần thứ hai?**

- Database insert có unique key không?
- Kafka event có event ID ổn định không?
- External provider có idempotency key hoặc lookup-by-reference không?
- Email/SMS/payment đã được gửi hoặc capture chưa?
- Checkpoint được commit cùng side effect hay trước/sau nó?
- Có thể phân biệt operation chưa chạy với operation đã chạy nhưng response bị mất không?

Nếu không trả lời được, restart có thể tạo duplicate hoặc mất dữ liệu. Trạng thái “process đang chạy lại” không phải bằng chứng workflow được phục hồi an toàn.

## 3. Crash windows: lỗi xảy ra giữa hai bước không nguyên tử

Một distributed workflow thường đi qua nhiều hệ thống, mỗi hệ thống có transaction riêng. Những khoảng thời gian giữa các commits là nơi recovery phải xử lý.

### 3.1. Database commit trước message offset commit

~~~text
1. Kafka giao event E-10.
2. Consumer cập nhật projection trong PostgreSQL.
3. PostgreSQL COMMIT thành công.
4. Process crash trước khi commit Kafka offset.
5. Consumer restart, Kafka giao lại E-10.
~~~

Đây là redelivery bình thường của mô hình at-least-once. Nếu consumer không idempotent, projection có thể bị cập nhật hai lần. Nếu có inbox marker cùng transaction với projection, lần giao lại có thể trở thành no-op.

### 3.2. Commit offset trước database write

~~~text
1. Kafka giao event E-10.
2. Consumer commit offset kế tiếp.
3. PostgreSQL write thất bại.
4. Process restart từ offset đã commit.
5. E-10 không được giao lại tự động.
~~~

Đây là cửa sổ **mất business effect**. Với consumer ghi DB, offset không được xác nhận như thành công trước khi local transaction đã commit, trừ khi ứng dụng có một giao thức recovery khác được thiết kế và kiểm chứng.

### 3.3. Provider hoàn tất nhưng response bị mất

~~~mermaid
sequenceDiagram
    participant C as Consumer
    participant P as Provider
    participant DB as PostgreSQL
    C->>P: POST create shipment, key=K
    P->>P: Commit shipment S-100
    P--xC: Response timeout/lost
    Note over C: Không biết provider đã tạo shipment
    C->>DB: Chưa lưu provider reference
    Note over C,DB: Process restart, event được giao lại
~~~

Consumer không thể suy luận rằng timeout nghĩa là provider chưa làm gì. Retry với key mới có thể tạo shipment thứ hai. Cần một idempotency key ổn định, query trạng thái theo reference hoặc reconciliation trước khi gửi lại.

### 3.4. Publisher gửi Kafka thành công nhưng chưa đánh dấu outbox

~~~text
1. Outbox row E-10 đang pending.
2. Publisher gửi E-10, Kafka ACK.
3. Process crash trước UPDATE outbox SET published_at.
4. Publisher restart, E-10 vẫn pending.
5. E-10 được gửi lại.
~~~

Outbox giúp không mất ý định phát, nhưng publisher có thể phát duplicate. Consumer cần dedup theo event ID; publisher không được tự sinh event ID mới mỗi lần retry cùng outbox row.

## 4. Nguyên tắc recovery: durable progress và idempotent effects

Một quy trình recovery đáng tin cậy thường cần bốn yếu tố:

1. **Durable input:** công việc đầu vào còn tồn tại sau khi process chết (Kafka log, outbox, file/object storage, job table).
2. **Durable progress:** checkpoint/offset/version được lưu bền và có nghĩa rõ.
3. **Idempotent side effects:** chạy lại cùng logical operation không tạo hiệu ứng nghiệp vụ thứ hai.
4. **Reconciliation:** có thể phát hiện và xử lý trường hợp kết quả ngoài hệ thống không rõ (unknown outcome).

~~~mermaid
flowchart TD
    IN["Durable input"] --> READ["Read next unit of work"]
    READ --> APPLY["Apply idempotent effect"]
    APPLY --> COMMIT["Commit local state + checkpoint"]
    COMMIT --> NEXT["Continue"]
    APPLY -->|"Crash/failure"| REC["Restart / recovery"]
    REC --> READ
    REC --> CHECK["Reconcile unknown external outcome"]
    CHECK --> APPLY
~~~

Thứ tự an toàn thường là: xử lý input, commit business effect cùng inbox/checkpoint trong transaction local, rồi xác nhận input theo cơ chế tương ứng. Nếu hai bước không thể atomic, thiết kế phải chấp nhận redelivery và làm side effect idempotent.

### Không phải mọi tác vụ đều có thể chạy lại nguyên trạng

- Tính lại một projection từ immutable events thường có thể replay.
- Trừ tồn kho hoặc ghi ledger cần dedup và version/sequence.
- Gửi email không thể “undo”; cần idempotency/provider reference hoặc suppression khi replay.
- Gọi payment provider cần kiểm tra trạng thái giao dịch trước khi capture lại.
- Gửi command tới service khác cần command ID ổn định và inbox ở service nhận.

## 5. Checkpoint: lưu tiến độ ở ranh giới có thể khôi phục

Checkpoint là dấu mốc bền cho biết công việc đã được xử lý tới đâu. Nó có thể là Kafka committed offset, cursor trong database, batch execution context, sequence number hoặc watermark của snapshot.

### 5.1. Checkpoint phải mô tả chính xác phạm vi

Một checkpoint tốt cần trả lời:

- Thuộc job, partition, tenant, file hay aggregate nào?
- Đang chỉ tới **đơn vị tiếp theo cần xử lý** hay **đơn vị cuối đã commit**?
- Checkpoint được ghi sau business effect nào?
- Có version/schema của checkpoint không?
- Nếu job config thay đổi, checkpoint cũ còn tương thích không?
- Ai có quyền reset hoặc replay checkpoint?

Ví dụ:

~~~json
{
  "jobName": "daily-order-export",
  "runId": "run-2026-12-12-01",
  "source": "orders",
  "lastCommittedOrderId": "O-9000",
  "checkpointVersion": 2,
  "updatedAt": "2026-12-12T03:00:00Z"
}
~~~

Đây là metadata minh họa. Nếu dùng ID làm cursor, query tiếp theo cần stable ordering và điều kiện rõ, ví dụ `WHERE id > :lastId ORDER BY id`. Không dùng OFFSET trên một tập dữ liệu đang thay đổi làm checkpoint bền vì insert/delete có thể khiến records bị bỏ qua hoặc đọc lặp.

### 5.2. Checkpoint và business write cần cùng transaction khi ở cùng database

Nếu job cập nhật dữ liệu và checkpoint trong cùng PostgreSQL, có thể commit cả hai cùng transaction:

~~~sql
BEGIN;

UPDATE imported_orders
SET status = 'APPLIED'
WHERE source_id = :sourceId;

UPDATE job_checkpoint
SET last_committed_id = :sourceId,
    updated_at = now()
WHERE job_name = :jobName;

COMMIT;
~~~

Nếu process chết trước COMMIT, cả business update và checkpoint rollback. Nếu commit xong, cả hai được lưu. Tuy nhiên, nếu business effect ở một database khác hoặc external provider, transaction local không bao phủ nó; cần inbox/outbox/idempotency hoặc saga.

### 5.3. Chunk processing

Batch job thường chia input thành chunks:

~~~text
Read records 1..100
  -> validate
  -> write business rows
  -> write checkpoint=100
  -> COMMIT

Read records 101..200
  -> process fails at record 157
  -> ROLLBACK chunk
  -> restart from checkpoint=100
~~~

Chunk transaction giúp replay một vùng có giới hạn. Nếu một phần side effect nằm ngoài DB transaction (email, HTTP call), rollback chunk không hoàn tác những side effects đó. Cần outbox hoặc idempotency cho chúng.

## 6. Kafka consumer restart: offset là tiến độ của group, không phải business truth

Kafka lưu committed offset theo consumer group và partition. Khi consumer restart với cùng group ID, nó tiếp tục từ offset đã commit theo policy. Một vài điểm cần nhớ:

- Offset là vị trí tiếp theo cần đọc trong partition; committed offset thường biểu thị record tiếp theo.
- Consumer poll có thể đọc records chưa commit; restart sẽ giao lại từ committed offset cuối.
- `enable.auto.commit=true` có thể commit theo lịch độc lập với DB transaction, tạo cửa sổ mất business effect nếu cấu hình/processing không phù hợp.
- `enable.auto.commit=false` cho phép listener/container quản lý acknowledgment, nhưng không làm DB và Kafka offset thành một transaction.
- `auto.offset.reset=earliest` chỉ áp dụng khi group chưa có committed offset hợp lệ (hoặc offset không còn trên log); nó không tự reset một group đã có offset.
- Dùng group ID mới để replay tạo một consumer cursor riêng, không thay offset của consumer production hiện tại.
- Rebalance có thể giao lại partition và làm event đang xử lý xuất hiện lần nữa.

### Cấu hình Spring Kafka thường gặp cho DB consumer

~~~properties
spring.kafka.consumer.enable-auto-commit=false
spring.kafka.listener.ack-mode=record
spring.kafka.consumer.auto-offset-reset=earliest
spring.kafka.consumer.properties.max.poll.records=100
~~~

Đây là điểm khởi đầu, không phải cấu hình đúng cho mọi workload. `ack-mode=record` có semantics theo Spring Kafka version và listener container; cần xác minh commit xảy ra sau khi listener xử lý thành công. Nếu listener giao công việc bất đồng bộ rồi return, container có thể commit trong khi worker chưa hoàn tất. Khi đó cần thiết kế async acknowledgment/partition pause và ordering riêng.

## 7. Inbox pattern: chống duplicate sau restart

Consumer DB thường dùng bảng inbox/processed events với unique key. Insert marker và business update nằm trong **cùng transaction**:

~~~sql
CREATE TABLE processed_events (
    consumer_name VARCHAR(100) NOT NULL,
    event_id VARCHAR(100) NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (consumer_name, event_id)
);
~~~

Ví dụ xử lý:

~~~java
@Transactional
public void apply(OrderEvent event) {
    int inserted = jdbc.update(
        """
        INSERT INTO processed_events(consumer_name, event_id)
        VALUES ('order-projection', ?)
        ON CONFLICT (consumer_name, event_id) DO NOTHING
        """,
        event.eventId()
    );

    if (inserted == 0) {
        return; // Event đã được áp trong transaction trước.
    }

    projectionRepository.apply(event);
}
~~~

Nếu projection write fail, transaction rollback cả inbox marker. Nếu commit thành công rồi consumer crash trước offset commit, Kafka giao lại event; unique key khiến lần sau no-op. Đây là at-least-once delivery với idempotent local effect, không phải exactly-once xuyên mọi hệ thống.

### Inbox key cần scope đúng

Nếu một event được nhiều consumers xử lý, khóa thường gồm `(consumer_name,event_id)` chứ không chỉ event ID toàn cục. Nếu event được gửi đến nhiều projection khác nhau, mỗi consumer có trạng thái xử lý riêng. Retention của inbox phải dài hơn cửa sổ replay/retention event mà hệ thống cam kết; xóa marker quá sớm có thể làm replay lịch sử tạo duplicate effects.

## 8. Outbox publisher restart: gửi lại cùng event ID

Outbox giữ event ID và payload trong database nguồn. Publisher đọc row pending, gửi Kafka với key phù hợp, rồi đánh dấu published. Nếu crash giữa broker ACK và cập nhật published marker, publisher sẽ gửi lại **cùng event ID**.

~~~mermaid
sequenceDiagram
    participant DB as Outbox DB
    participant P as Publisher
    participant K as Kafka
    P->>DB: Read pending row E-10
    P->>K: Publish E-10
    K-->>P: ACK
    Note over P: Crash trước mark published
    P->>DB: Restart, E-10 vẫn pending
    P->>K: Publish E-10 lần nữa
    K-->>P: ACK
    P->>DB: Mark E-10 published
~~~

Consumer dedup xử lý duplicate. Publisher cần:

- Event ID ổn định, không tạo ID mới khi gửi lại cùng row.
- Claim/lease để tránh nhiều workers gửi cùng row ngoài chủ đích.
- Retry/backoff và timeout.
- Không mark published trước khi nhận broker ACK.
- Metrics về pending age, retry count và rows bị claim quá hạn.
- Chính sách per-aggregate ordering nếu version sau không được phát trước version trước.
## 9. Consumer restart: xử lý lại record mà không nhân business effect

Với DB consumer, một recovery path phổ biến là:

1. Consumer nhận record và mở transaction PostgreSQL.
2. Insert inbox marker theo `(consumer_name,event_id)`.
3. Áp business effect/projection.
4. Commit PostgreSQL.
5. Listener return thành công, container commit Kafka offset theo policy.
6. Nếu process chết giữa bước 4 và 5, record được giao lại; inbox marker biến lần thứ hai thành no-op.

### 9.1. Phân biệt ba vị trí crash

| Điểm crash | DB state | Kafka offset | Kết quả khi restart |
| --- | --- | --- | --- |
| Trước DB commit | Transaction rollback | Chưa commit | Event được giao lại và xử lý bình thường |
| Sau DB commit, trước offset commit | Business effect đã có | Chưa commit | Event giao lại; inbox dedup |
| Sau offset commit | Business effect đã commit | Đã commit | Consumer tiếp tục record kế tiếp |

Nếu code commit offset trước DB, crash ở giữa có thể làm mất event. Nếu code commit DB trước offset, duplicate là có thể xảy ra nhưng được xử lý bằng idempotency. Với DB side effect, lựa chọn thường an toàn hơn là **at-least-once + idempotent transaction**.

### 9.2. Listener phải chờ local transaction hoàn tất

~~~java
@Component
class InvoiceEventListener {

    private final ObjectMapper json;
    private final InvoiceProjectionService projection;

    InvoiceEventListener(
            ObjectMapper json,
            InvoiceProjectionService projection) {
        this.json = json;
        this.projection = projection;
    }

    @KafkaListener(
        id = "invoice-projection",
        topics = "invoice.events",
        groupId = "invoice-read-model"
    )
    public void onRecord(ConsumerRecord<String, String> record)
            throws JsonProcessingException {
        InvoiceEvent event = json.readValue(
            record.value(), InvoiceEvent.class
        );

        projection.apply(event); // Transaction hoàn tất trước return.
    }
}
~~~

Không giao việc cho thread pool rồi return ngay nếu container sẽ coi listener đã xử lý xong. Nếu phải xử lý bất đồng bộ, cần ack coordination, pause/resume partitions, backpressure và policy khi rebalance; không chỉ gọi `CompletableFuture.runAsync` rồi hy vọng mọi việc đúng thứ tự.

## 10. Replay Kafka có kiểm soát

Replay có thể cần khi read model có bug và cần rebuild, consumer bị lỗi trong một khoảng thời gian, một downstream service mới cần đọc lịch sử, schema projection thay đổi hoặc một sự cố vận hành cần tái xử lý một range đã xác định.

### 10.1. Không reset consumer group production theo phản xạ

| Cách làm | Phạm vi ảnh hưởng | Khi phù hợp |
| --- | --- | --- |
| Tạo consumer group replay mới | Offset độc lập, consumer production không bị reset | Rebuild projection hoặc phân tích dữ liệu |
| Reset offset group hiện tại | Consumer production đọc lại records | Chỉ khi có runbook, maintenance window và idempotency |
| Copy range sang replay topic | Luồng replay tách biệt, có metadata nguồn | Redrive có audit và rate limit |
| Reprocess DLT | Chỉ records lỗi được chọn | Sau khi nguyên nhân lỗi đã được sửa |
| Rebuild vào projection mới | Tách biệt dữ liệu live và dữ liệu rebuild | Thay đổi schema hoặc cần cutover an toàn |

**Ưu tiên group replay riêng** khi cần đọc lại lịch sử. Reset offset group đang phục vụ production có thể làm các consumers khác cùng group đọc lại records và tạo duplicate side effects.

### 10.2. Offset reset không giống seek

- `auto.offset.reset=earliest` chỉ áp dụng khi group chưa có offset hợp lệ.
- Reset committed offsets là thao tác quản trị group; cần xác định topic, partitions và offset range.
- `consumer.seek(partition, offset)` thay đổi vị trí đọc của consumer instance hiện tại; nó không tự ghi committed offset mới cho group cho tới khi commit.
- Tạo group ID mới là cách đơn giản để có cursor độc lập, nhưng vẫn phải đặt retention và start offsets phù hợp.
- Offset là theo từng partition. Replay range phải khai báo offset bắt đầu/kết thúc cho **từng partition**, không dùng một con số toàn topic.

### 10.3. Runbook replay tối thiểu

Trước khi chạy replay:

1. Xác định topic, partition, start/end offsets và event types.
2. Xác định target database/projection và consumer version.
3. Kiểm tra schema compatibility, event retention và snapshot/checkpoint cần thiết.
4. Chọn group ID riêng hoặc replay topic; không vô tình reset group live.
5. Bật dry-run hoặc chỉ đếm records nếu công cụ hỗ trợ.
6. Giới hạn throughput/concurrency để không làm quá tải DB/provider.
7. Xác định side effects nào bị suppress, deduplicate hoặc gửi lại có chủ đích.
8. Ghi replay run ID, operator, code version, range và thời điểm.
9. Theo dõi lag, error/DLT, duplicate, version gap và reconciliation.
10. Chỉ cutover projection sau khi đã bắt kịp live tail và xác minh dữ liệu.

### 10.4. Ví dụ đọc range bằng consumer riêng

~~~java
TopicPartition partition =
    new TopicPartition("orders.events", 2);

consumer.assign(List.of(partition));
consumer.seek(partition, startOffset);

while (consumer.position(partition) < endOffset) {
    ConsumerRecords<String, String> records =
        consumer.poll(Duration.ofMillis(250));

    for (ConsumerRecord<String, String> record : records.records(partition)) {
        if (record.offset() >= endOffset) {
            break;
        }
        replayHandler.apply(record);
    }
}
~~~

Đây là pseudocode cho replay runner: cần cấu hình consumer group riêng, giới hạn end offset, xử lý record bị compacted/expired, timeout, retry và shutdown. `consumer.position()` có thể vượt endOffset do poll lấy batch lớn hơn; handler phải kiểm tra offset từng record như ví dụ. Không commit offset vào group production khi replay runner chỉ đọc dữ liệu để rebuild.

## 11. DLT redrive: đưa message lỗi trở lại luồng

Dead-letter topic lưu message không thể xử lý sau retry policy. Redrive là hành động có chủ đích, không phải copy mọi message về topic chính rồi hy vọng chúng chạy được.

Một DLT record nên giữ metadata đủ để điều tra:

- Original topic, partition và offset.
- Message key và payload gốc.
- Event ID, aggregate ID và version.
- Exception class/code, retry count và thời điểm lỗi.
- Correlation/causation IDs.
- Consumer group và handler version đã thất bại.

### 11.1. Redrive cần giữ logical identity

Khi gửi lại cùng logical event, giữ nguyên event ID để inbox dedup hoạt động. Có thể thêm metadata như `redriveRunId`, `redriveAttempt` hoặc `replayedFrom` trong headers, nhưng không đổi event ID chỉ để né unique constraint. Nếu payload cần sửa, phải tạo một corrective event có identity/causation mới và audit rõ thay đổi.

### 11.2. Ordering và version gap khi redrive

Giả sử v4 bị đưa vào DLT nhưng main consumer đã áp v5:

- Với full-state snapshot, projection có thể giữ v5 và no-op v4.
- Với delta event, bỏ v4 có thể làm mất một biến động nghiệp vụ; phải xử lý gap hoặc rebuild.
- Nếu v4 là prerequisite cho saga, redrive có thể làm thay đổi trạng thái hiện tại; handler phải kiểm tra state machine.
- Redrive từ DLT có thể tới sau các event mới hơn, dù nó mang timestamp cũ.

Không dùng DLT như một kho lưu trữ “để sau tính”. Phải có owner, alert, retention, retry policy, replay approval và quy trình xác minh sau redrive.

## 12. Version guard và replay event cũ

Replay thường phát lại event cũ sau khi projection đã có state mới. Consumer cần phân biệt payload có thể thay thế state và payload phải áp tuần tự.

### Full-state snapshot

~~~sql
INSERT INTO order_projection(order_id, version, state)
VALUES (:orderId, :version, :state)
ON CONFLICT (order_id)
DO UPDATE SET
    version = EXCLUDED.version,
    state = EXCLUDED.state
WHERE order_projection.version < EXCLUDED.version;
~~~

Với snapshot đầy đủ, v3 có thể thay v2; replay v2 sau đó không ghi lùi projection.

### Delta event

~~~sql
UPDATE account_balance
SET balance_minor = balance_minor + :delta,
    applied_version = :incomingVersion
WHERE account_id = :accountId
  AND applied_version = :incomingVersion - 1;
~~~

Delta v4 chỉ được áp khi projection đang ở v3. Nếu đang ở v2, v4 phải chờ v3 hoặc chạy reconciliation. Nếu đang ở v4 trở lên, phải xác định v4 đã áp hay event là duplicate/outdated; không cộng lại.

### Replay không được bỏ qua business transition

Một projection có thể được rebuild từ snapshot cuối, nhưng ledger, audit trail, inventory movements và financial transactions có thể cần toàn bộ facts theo thứ tự. Đừng áp last-write-wins cho dữ liệu cộng dồn chỉ vì replay cần chạy nhanh.
## 13. Rebuild read model: dựng mới rồi cutover

Khi read model schema thay đổi hoặc dữ liệu bị sai, một chiến lược an toàn là rebuild vào **projection mới** thay vì xóa bảng đang phục vụ traffic.

~~~mermaid
flowchart TD
    SRC["Event history + snapshot"] --> BUILD["Rebuild consumer / new group"]
    BUILD --> V2[("Projection v2")]
    LIVE["Live events"] --> TAIL["Capture live tail / watermark"]
    TAIL --> V2
    V2 --> VERIFY["Validate counts, versions, invariants"]
    VERIFY --> CUT{"Caught up and verified?"}
    CUT -->|"Yes"| SWITCH["Switch read traffic to v2"]
    CUT -->|"No"| BUILD
    SWITCH --> OLD["Retain old projection for rollback window"]
~~~

### 13.1. Quy trình rebuild

1. Tạo projection table/schema mới và consumer group riêng.
2. Chọn snapshot có watermark rõ (ví dụ source version/offset tới thời điểm T).
3. Load snapshot vào projection mới.
4. Replay events sau watermark theo từng partition/aggregate.
5. Đồng thời capture live tail để không mất events phát sinh trong lúc rebuild.
6. Kiểm tra counts, totals, versions, sample records và domain invariants.
7. Đợi projection mới bắt kịp live source theo SLA.
8. Chuyển traffic bằng alias/view/feature flag.
9. Giữ projection cũ trong rollback window.
10. Sau khi ổn định mới dọn dữ liệu cũ theo retention policy.

### 13.2. Snapshot và event history phải cùng một mốc

Nếu snapshot được lấy tại thời điểm T nhưng event replay bắt đầu từ offset trước T, event có thể được áp hai lần. Nếu bắt đầu sau T, event ở khoảng giữa có thể bị bỏ qua. Snapshot cần lưu watermark tương ứng theo partition/aggregate và consumer phải biết rõ cách tiếp tục.

Không lấy `MAX(id)` của một bảng outbox rồi coi đó là commit watermark nếu ID được cấp trước transaction commit và transactions có thể commit khác thứ tự. Chọn watermark theo semantics thực của source log/CDC hoặc một protocol snapshot nhất quán.

### 13.3. Cutover là một bước nghiệp vụ vận hành

Không chuyển read traffic chỉ vì replay consumer đã hết backlog tạm thời. Cần xác minh:

- Projection mới đạt watermark/source version hiện tại.
- Không có version gap hoặc DLT chưa xử lý.
- Tổng số lượng/tổng tiền/aggregate counts khớp với source trong phạm vi đã chọn.
- Queries quan trọng chạy đúng schema mới.
- Consumer live tiếp tục cập nhật projection mới sau cutover.
- Rollback route về projection cũ còn khả thi trong thời gian dự phòng.

## 14. Replay và external side effects: tránh gửi lại email, payment hoặc shipment

Một replay consumer có thể tái thực hiện code từng gọi HTTP provider. Nếu không tách side effect, rebuild projection có thể vô tình:

- Gửi lại email/SMS.
- Tạo payment/charge mới.
- Tạo shipment/label mới.
- Gửi webhook tới đối tác.
- Phát command mới sang service khác.

### 14.1. Tách projection replay khỏi command side effects

Thiết kế tốt thường phân biệt consumer cập nhật read model với handler thực hiện command/side effect. Khi replay:

- Chỉ bật projection handler cần rebuild.
- Suppress external side effects theo chế độ replay đã được định nghĩa.
- Không suppress business events cần thiết để dựng state.
- Nếu replay phải tạo lại side effect, sử dụng idempotency key ổn định và được phê duyệt.
- Ghi rõ run ID và actor để audit.

### 14.2. Idempotency key cho unknown outcome

Với provider tạo shipment, key có thể là một logical action ID ổn định theo order và loại hành động. Mọi retry/replay cùng action dùng cùng key. Nếu provider không hỗ trợ idempotency, cần lookup/reconciliation hoặc một state machine lưu kết quả chưa xác định; không tự sinh key mới sau timeout.

### 14.3. Replay mode không phải bypass security

Không tắt authorization, signature validation hoặc kiểm tra tenant chỉ vì đang chạy replay. Dữ liệu lịch sử vẫn có thể chứa payload độc hại, schema cũ hoặc dữ liệu nhạy cảm. Replay runner cần service identity ít quyền, allowlist topics/offsets và audit.

## 15. Batch job restart: checkpoint, lease và cursor ổn định

Batch job có thể bị dừng bởi deploy, node failure hoặc timeout. Một job restart an toàn cần checkpoint bền và bảo vệ hai worker cùng chạy một job.

### 15.1. Job execution state

~~~sql
CREATE TABLE job_execution (
    job_name VARCHAR(120) NOT NULL,
    run_id VARCHAR(120) NOT NULL,
    status VARCHAR(30) NOT NULL,
    last_committed_id BIGINT,
    lease_owner VARCHAR(120),
    lease_until TIMESTAMPTZ,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (job_name, run_id)
);
~~~

Lease giúp xác định worker nào đang sở hữu run. Khi lease hết hạn, worker khác có thể tiếp quản sau khi kiểm tra checkpoint. Worker cũ phải dùng fencing token/version để không tiếp tục ghi khi đã mất quyền sở hữu.

### 15.2. Keyset pagination thay OFFSET

~~~sql
SELECT id, payload
FROM source_records
WHERE id > :lastCommittedId
ORDER BY id
LIMIT :chunkSize;
~~~

Sau khi chunk business writes commit, checkpoint mới được ghi cùng transaction. ID cần stable và monotonic theo contract. Nếu nguồn thay đổi dữ liệu cũ, job cần snapshot isolation, watermark hoặc version filter để không đọc một tập dữ liệu đang thay đổi theo cách không xác định.

### 15.3. Restart phải phân biệt job run với job definition

- Job name/version định nghĩa logic xử lý.
- Run ID xác định một lần chạy cụ thể.
- Checkpoint thuộc run và version schema tương ứng.
- Nếu code logic thay đổi, quyết định resume checkpoint cũ hay tạo run mới/rebuild.
- Không tái sử dụng checkpoint của một job version không tương thích mà không có migration.

## 16. Saga recovery: tiếp tục state machine, không chạy lại toàn bộ workflow

Một saga lưu state của từng bước để process restart có thể tiếp tục từ bước chưa hoàn tất:

~~~mermaid
stateDiagram-v2
    [*] --> PENDING_INVENTORY
    PENDING_INVENTORY --> PENDING_PAYMENT: inventory reserved
    PENDING_INVENTORY --> CANCELLED: inventory rejected
    PENDING_PAYMENT --> CONFIRMED: payment captured
    PENDING_PAYMENT --> PAYMENT_UNKNOWN: timeout
    PAYMENT_UNKNOWN --> CONFIRMED: reconciliation says captured
    PAYMENT_UNKNOWN --> PENDING_PAYMENT: provider says not found
    PENDING_PAYMENT --> COMPENSATING: payment failed
    COMPENSATING --> CANCELLED: inventory released
    COMPENSATING --> COMPENSATION_RETRY: release failed
    COMPENSATION_RETRY --> CANCELLED: retry succeeds
~~~

### 16.1. Saga state phải lưu đủ dữ liệu phục hồi

- Saga ID và business aggregate ID.
- Step hiện tại, state và attempt count.
- Command/event IDs đã phát.
- External provider references và idempotency keys.
- Deadline/timeout và next retry time.
- Compensation status và lỗi cuối.
- Correlation/causation metadata.
- Version để tránh hai workers cùng tiến hành một bước.

### 16.2. Unknown outcome cần reconcile trước khi retry

Nếu payment request timeout, saga không nên mặc định payment failed. State có thể là `PAYMENT_UNKNOWN`. Recovery worker truy vấn provider theo reference/idempotency key:

- Provider báo captured: cập nhật saga sang CONFIRMED hoặc bước tiếp theo.
- Provider báo chưa có giao dịch: retry cùng key nếu contract cho phép.
- Provider không xác định được: giữ trạng thái pending reconciliation, retry query và alert theo deadline.
- Không có lookup/idempotency support: cần quy trình xử lý thủ công hoặc thiết kế giảm rủi ro trước khi gửi command.

### 16.3. Compensation cũng có thể bị ngắt

Nếu inventory release đã commit nhưng saga chưa lưu bước compensation hoàn tất, restart có thể gửi release lần nữa. Release reservation cần reservation ID và phải idempotent: cùng một reservation chỉ chuyển từ RESERVED sang RELEASED một lần; lần sau trả kết quả đã release, không tăng stock lần hai.
## 17. JUnit + Kafka/PostgreSQL Testcontainers: mô phỏng consumer restart sau DB commit

Test quan trọng nhất cho DB consumer là tái hiện cửa sổ:

- Consumer A nhận event.
- PostgreSQL commit inbox marker và business effect.
- Consumer A đóng/crash trước khi commit Kafka offset.
- Consumer B dùng cùng group nhận lại event.
- Inbox dedup khiến business effect không bị ghi lần hai.
- Consumer B commit offset sau khi xử lý thành công.

Sơ đồ:

~~~mermaid
sequenceDiagram
    participant K as Kafka
    participant A as Consumer A
    participant DB as PostgreSQL
    participant B as Consumer B
    K->>A: Event E-10
    A->>DB: BEGIN, insert inbox + apply effect
    DB-->>A: COMMIT
    Note over A: Dừng trước offset commit
    A-xK: Consumer close/crash
    K->>B: Giao lại E-10
    B->>DB: Insert inbox conflict, no-op
    B->>K: Commit offset
~~~

### 17.1. Integration test

Ví dụ dùng Testcontainers 1.x KafkaContainer, PostgreSQL, Spring Boot TestContext, Kafka Java client và Awaitility. Ứng dụng test cần DataSource/KafkaTemplate cấu hình từ dynamic properties; schema được tạo bằng migration hoặc fixture riêng.

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import java.time.Duration;
import java.time.Instant;
import java.util.List;
import java.util.Map;
import java.util.Properties;
import java.util.UUID;
import java.util.concurrent.TimeUnit;

import org.apache.kafka.clients.admin.AdminClient;
import org.apache.kafka.clients.admin.AdminClientConfig;
import org.apache.kafka.clients.admin.NewTopic;
import org.apache.kafka.clients.consumer.ConsumerConfig;
import org.apache.kafka.clients.consumer.ConsumerRecord;
import org.apache.kafka.clients.consumer.KafkaConsumer;
import org.apache.kafka.clients.producer.ProducerRecord;
import org.apache.kafka.common.TopicPartition;
import org.apache.kafka.common.serialization.StringDeserializer;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.kafka.core.KafkaTemplate;
import org.springframework.test.annotation.DirtiesContext;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.springframework.transaction.support.TransactionTemplate;
import org.testcontainers.containers.KafkaContainer;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.utility.DockerImageName;

@Testcontainers
@DirtiesContext(classMode = DirtiesContext.ClassMode.AFTER_CLASS)
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.NONE)
class ConsumerRestartRecoveryIT {

    @Container
    static final KafkaContainer kafka =
        new KafkaContainer(DockerImageName.parse(
            "confluentinc/cp-kafka:7.6.1"
        ));

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void dependencies(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
        registry.add("spring.kafka.bootstrap-servers",
            kafka::getBootstrapServers);
    }

    @Autowired JdbcTemplate jdbc;
    @Autowired TransactionTemplate transaction;
    @Autowired KafkaTemplate<String, String> producer;

    @BeforeEach
    void createTestTables() {
        jdbc.execute("""
            CREATE TABLE IF NOT EXISTS processed_events (
                consumer_name VARCHAR(100) NOT NULL,
                event_id VARCHAR(100) NOT NULL,
                PRIMARY KEY (consumer_name, event_id)
            )
            """);

        jdbc.execute("""
            CREATE TABLE IF NOT EXISTS applied_effects (
                event_id VARCHAR(100) PRIMARY KEY,
                order_id VARCHAR(100) NOT NULL,
                state VARCHAR(40) NOT NULL
            )
            """);
    }

    private ConsumerRecord<String, String> pollOne(
            KafkaConsumer<String, String> consumer)
            throws Exception {

        Instant deadline = Instant.now().plusSeconds(10);

        while (Instant.now().isBefore(deadline)) {
            var records = consumer.poll(Duration.ofMillis(200));
            if (!records.isEmpty()) {
                return records.iterator().next();
            }
        }

        throw new AssertionError("Timed out waiting for Kafka record");
    }

    private void applyOnce(ConsumerRecord<String, String> record) {
        transaction.executeWithoutResult(status -> {
            int inserted = jdbc.update(
                """
                INSERT INTO processed_events(consumer_name, event_id)
                VALUES ('order-consumer', ?)
                ON CONFLICT (consumer_name, event_id) DO NOTHING
                """,
                record.key()
            );

            if (inserted == 1) {
                jdbc.update(
                    """
                    INSERT INTO applied_effects(event_id, order_id, state)
                    VALUES (?, ?, ?)
                    """,
                    record.key(), record.key().substring(0, 8),
                    record.value()
                );
            }
        });
    }

    private Properties consumerProperties(String groupId) {
        Properties properties = new Properties();
        properties.put(
            ConsumerConfig.BOOTSTRAP_SERVERS_CONFIG,
            kafka.getBootstrapServers()
        );
        properties.put(ConsumerConfig.GROUP_ID_CONFIG, groupId);
        properties.put(
            ConsumerConfig.KEY_DESERIALIZER_CLASS_CONFIG,
            StringDeserializer.class.getName()
        );
        properties.put(
            ConsumerConfig.VALUE_DESERIALIZER_CLASS_CONFIG,
            StringDeserializer.class.getName()
        );
        properties.put(ConsumerConfig.ENABLE_AUTO_COMMIT_CONFIG, false);
        properties.put(
            ConsumerConfig.AUTO_OFFSET_RESET_CONFIG, "earliest"
        );
        return properties;
    }

    @Test
    void redeliveryAfterDatabaseCommitDoesNotDuplicateEffect()
            throws Exception {

        String topic = "it-restart-" + UUID.randomUUID();
        String group = "it-group-" + UUID.randomUUID();
        String eventId = UUID.randomUUID().toString();

        try (AdminClient admin = AdminClient.create(Map.of(
                AdminClientConfig.BOOTSTRAP_SERVERS_CONFIG,
                kafka.getBootstrapServers()))) {
            admin.createTopics(
                List.of(new NewTopic(topic, 1, (short) 1))
            ).all().get(10, TimeUnit.SECONDS);
        }

        producer.send(new ProducerRecord<>(
            topic, eventId, "PAID"
        )).get(10, TimeUnit.SECONDS);

        TopicPartition partition = new TopicPartition(topic, 0);
        long firstOffset;

        // Consumer A xử lý DB transaction nhưng cố ý không commit offset.
        try (KafkaConsumer<String, String> consumerA =
                 new KafkaConsumer<>(consumerProperties(group))) {
            consumerA.assign(List.of(partition));
            consumerA.seekToBeginning(List.of(partition));

            ConsumerRecord<String, String> first = pollOne(consumerA);
            firstOffset = first.offset();

            applyOnce(first);

            Long dbCount = jdbc.queryForObject(
                "SELECT COUNT(*) FROM applied_effects WHERE event_id = ?",
                Long.class, eventId
            );
            assertThat(dbCount).isEqualTo(1L);

            // Đóng consumer trước commitSync: mô phỏng crash window.
        }

        // Consumer B cùng group, không có committed offset nên đọc lại từ đầu.
        try (KafkaConsumer<String, String> consumerB =
                 new KafkaConsumer<>(consumerProperties(group))) {
            consumerB.assign(List.of(partition));

            ConsumerRecord<String, String> redelivered =
                pollOne(consumerB);

            assertThat(redelivered.offset()).isEqualTo(firstOffset);
            assertThat(redelivered.key()).isEqualTo(eventId);

            applyOnce(redelivered);

            consumerB.commitSync(Map.of(
                partition,
                new org.apache.kafka.clients.consumer.OffsetAndMetadata(
                    redelivered.offset() + 1
                )
            ));
        }

        Long processed = jdbc.queryForObject(
            """
            SELECT COUNT(*) FROM processed_events
            WHERE consumer_name = 'order-consumer' AND event_id = ?
            """,
            Long.class, eventId
        );
        Long effects = jdbc.queryForObject(
            "SELECT COUNT(*) FROM applied_effects WHERE event_id = ?",
            Long.class, eventId
        );

        assertThat(processed).isEqualTo(1L);
        assertThat(effects).isEqualTo(1L);
    }
}
~~~

### 17.2. Vì sao test này tái hiện đúng crash window?

- Kafka broker thật lưu record và giữ group offsets.
- Consumer A commit PostgreSQL thông qua transaction thật.
- Consumer A đóng mà không gọi commit offset.
- Consumer B dùng **cùng group ID**, nhận lại offset cũ.
- Inbox unique key khiến lần giao lại không ghi business effect lần hai.
- Consumer B chỉ commit offset sau khi transaction xử lý hoàn tất.

Đoạn test dùng manual assignment để kiểm soát partition/offset, không nhằm kiểm tra rebalance coordinator. Test rebalance thật cần hai members subscribe cùng group và chờ assignment/revocation events. Ngoài ra, hàm apply trong ví dụ dùng event key làm event ID; production contract nên có event ID trong payload/header và key Kafka là aggregate ID.

### 17.3. Giới hạn của ví dụ

Test chứng minh DB side effect idempotent qua một lần redelivery. Nó chưa chứng minh HTTP/email side effects được bảo vệ, cũng chưa kiểm tra outbox publisher, retry topic hay DLT. Nếu ứng dụng có side effect ngoài DB, hãy thêm HTTP stub và idempotency/reconciliation test riêng. Schema test nên được tạo qua migration thật nếu mục tiêu bao gồm xác minh migration.
## 18. Test outbox publisher restart sau broker ACK

Một failure test khác dừng publisher **sau khi Kafka đã ACK nhưng trước khi outbox row được đánh dấu published**. Khi publisher restart, row vẫn pending và được gửi lại. Điều cần chứng minh là cùng event ID xuất hiện hai lần trên broker nhưng consumer inbox chỉ tạo một business effect.

### 18.1. Điểm dừng có chủ đích

Có thể tạo một test hook chỉ bật trong test:

~~~java
public interface PublishCheckpoint {
    void afterBrokerAcknowledged(String eventId);
}
~~~

Trong test, implementation của hook dùng latch để chặn publisher ngay sau khi future send hoàn tất. Test thực hiện:

1. Seed một outbox row có event ID cố định.
2. Chạy publisher worker A.
3. Đợi hook xác nhận broker ACK.
4. Dừng worker/process trước câu UPDATE published marker.
5. Xác minh outbox row vẫn pending.
6. Chạy publisher worker B.
7. Xác minh Kafka có hai records cùng event ID (duplicate delivery).
8. Chạy consumer thật với inbox dedup.
9. Assert projection/business effect chỉ có một logical result.

Hook phải nằm **sau broker ACK và trước mark-published**, không chặn trước send rồi gọi đó là crash window. Latch luôn được release trong `finally` để test không treo.

### 18.2. Điều cần kiểm tra ngoài số lượng messages

Không chỉ assert Kafka có hai records. Hãy assert:

- Cả hai records có cùng event ID, aggregate ID và aggregate version.
- Outbox row cuối cùng được đánh dấu published.
- Consumer có một processed marker cho event ID.
- Business effect không bị nhân đôi.
- Nếu consumer nhận duplicate sau khi đã xử lý version cao hơn, projection không ghi lùi.
- Retry/metrics ghi nhận duplicate nhưng không làm run báo thất bại nếu duplicate là behavior được dự liệu.

Nếu publisher tự sinh event ID mới ở lần gửi lại, inbox dedup theo event ID sẽ không phát hiện duplicate logical action. Đây là lỗi contract của outbox publisher.

## 19. Test replay group riêng không làm thay offset production

Khi cần rebuild projection, một replay consumer group phải có offset độc lập với group đang phục vụ traffic.

~~~mermaid
flowchart LR
    TOPIC[("orders.events")]
    TOPIC --> LIVE["live group: order-read-model"]
    TOPIC --> REPLAY["replay group: order-read-model-rebuild"]
    LIVE --> LIVE_DB[("Projection live")]
    REPLAY --> NEW_DB[("Projection rebuild")]
    NEW_DB --> CHECK["Validate + catch up"]
    CHECK --> SWITCH["Cutover"]
~~~

### 19.1. Kịch bản kiểm thử

1. Tạo topic riêng có records v1, v2, v3.
2. Live group đọc v1/v2 và commit offset tương ứng.
3. Tạo replay group mới với group ID riêng và `auto.offset.reset=earliest`.
4. Replay group đọc lại v1/v2/v3 vào projection mới.
5. Xác minh live group offset không thay đổi do replay.
6. Xác minh projection mới hội tụ đúng version/state.
7. Gửi thêm live event v4, đảm bảo projection mới bắt kịp live tail trước cutover.

Một test có thể đọc group offsets qua AdminClient hoặc consumer group tooling để xác minh hai group có committed positions độc lập. Không reset offset live group chỉ để làm replay test đơn giản hơn.

### 19.2. Replay range cần được giới hạn

Replay runner phải biết start/end offsets theo từng partition. Nếu consumer poll lấy records vượt end offset, handler phải bỏ qua records ngoài range và không commit nhầm cursor. Với compacted topic, offset range có thể có holes; không giả định mọi số offset đều có record. Với retention, offset cũ có thể không còn; runner phải fail rõ hoặc dùng snapshot phù hợp.

### 19.3. Rebuild không gửi lại command

Projection rebuild nên ghi vào database/schema riêng. Không dùng cùng handler phát payment, email hoặc shipment commands. Nếu code dùng chung, tách side effect qua port hoặc replay mode policy rõ; test xác minh replay không gọi provider stub ngoài phạm vi đã chọn.

## 20. Test batch checkpoint và resume sau chunk rollback

Một batch job xử lý các records theo ID tăng dần. Mỗi chunk cập nhật business table và checkpoint trong cùng transaction. Nếu chunk thứ hai fail, checkpoint phải giữ ở chunk đầu; restart tiếp tục từ record tiếp theo của chunk đã commit.

~~~mermaid
flowchart TD
    START["Read checkpoint=100"] --> CH1["Process 101..200"]
    CH1 --> C1["Commit business rows + checkpoint=200"]
    C1 --> CH2["Process 201..300"]
    CH2 --> FAIL["Failure at 257"]
    FAIL --> ROLLBACK["Rollback chunk 201..300"]
    ROLLBACK --> RESTART["Restart from checkpoint=200"]
    RESTART --> CH2
~~~

### 20.1. Ma trận checkpoint

| Điểm dừng | Business rows | Checkpoint | Resume behavior |
| --- | --- | --- | --- |
| Trước chunk transaction | Không thay đổi | Giữ cũ | Đọc lại chunk |
| Giữa chunk trước commit | Transaction rollback | Giữ cũ | Đọc lại toàn chunk |
| Sau commit business + checkpoint | Đã áp toàn chunk | Đã tăng | Tiếp tục chunk kế |
| Checkpoint commit riêng trước business | Có thể thiếu business | Đã tăng sai | Có thể bỏ records; thiết kế phải loại bỏ |
| Business commit riêng trước checkpoint | Đã áp business | Chưa tăng | Có thể chạy lại; cần idempotency |

### 20.2. JUnit test nên tạo lỗi đúng điểm

- Seed records có IDs liên tục và checkpoint ban đầu.
- Chạy job chunk size nhỏ, inject exception trước commit chunk thứ hai.
- Assert chunk đầu và checkpoint đã commit.
- Assert chunk thứ hai rollback cả business rows và checkpoint.
- Restart job với cùng run ID.
- Assert records sau checkpoint được xử lý, không thiếu và không tạo duplicate.
- Assert cuối cùng mọi records thuộc input snapshot có đúng một business result.

Không dùng OFFSET pagination trên nguồn thay đổi trong khi job chạy. Dùng stable keyset cursor hoặc snapshot/watermark. Nếu dữ liệu nguồn có update/delete đồng thời, xác định rõ snapshot semantics và version filter.

### 20.3. Lease và fencing chống hai worker resume cùng job

Khi worker A bị pause lâu và lease hết hạn, worker B có thể tiếp quản. Nếu A tỉnh lại và tiếp tục ghi, hai workers cùng xử lý một run. Dùng lease owner + monotonically increasing fencing token; mỗi write/checkpoint phải xác nhận token hiện tại. Test nên cố ý cho worker A ghi sau khi B đã lấy lease và xác minh A bị từ chối.
## 21. Fault injection và ma trận recovery

Recovery test phải tạo lỗi tại **đúng điểm giữa hai thao tác**. Một test chỉ kill process ngẫu nhiên có thể dừng ở vị trí khác mỗi lần và không chứng minh crash window cụ thể.

| Kịch bản | Điểm chèn lỗi | Kỳ vọng sau restart/replay |
| --- | --- | --- |
| Consumer chết trước DB commit | Trong transaction local | Event được giao lại, business effect được áp một lần |
| Consumer chết sau DB commit | Trước Kafka offset commit | Redelivery xảy ra, inbox biến thành no-op |
| Offset commit trước DB write | Fault test anti-pattern | Chứng minh có thể mất event; cấu hình production không được làm vậy |
| Publisher chết trước Kafka send | Outbox row pending | Restart gửi event |
| Publisher chết sau broker ACK | Trước mark published | Duplicate event cùng ID; consumer dedup |
| External provider timeout | Sau khi provider có thể đã xử lý | Reconcile theo idempotency key/reference |
| Projection DB unavailable | Consumer handler | Offset không được ack như success; retry có giới hạn |
| DLT redrive | Trước/giữa các event versions | Version guard/gap policy giữ business state |
| Replay worker dừng giữa range | Sau một số offsets đã xử lý | Tiếp tục theo checkpoint, không bỏ records |
| Lease hết hạn khi worker cũ còn chạy | Trước write/checkpoint | Fencing token từ chối worker cũ |
| Rebuild consumer crash | Giữa snapshot và event tail | Tiếp tục từ watermark đã xác minh |
| Saga crash giữa compensation | Sau external action, trước saga update | Reconcile rồi tiếp tục, không lặp compensation |

### 21.1. Dùng latch/test hook thay cho sleep

Ví dụ test hook có thể đặt:

- Sau PostgreSQL commit, trước acknowledgment.
- Sau Kafka broker ACK, trước mark-published.
- Sau provider response, trước lưu external reference.
- Sau khi lấy lease, trước khi ghi checkpoint.

Hook chỉ tồn tại trong test profile hoặc test seam được kiểm soát. Luôn có timeout và release trong `finally`. Không để test hook có thể bật nhầm trong production.

### 21.2. Chọn fault theo invariant

Một test crash phải kết thúc bằng assertion về dữ liệu:

- Số business effects đúng bằng số logical actions.
- Không có event bị mất trong input range.
- Checkpoint không vượt qua phần chưa commit.
- Projection version không lùi.
- Saga ở trạng thái có thể tiếp tục hoặc cần manual review rõ ràng.
- External side effect có reference/idempotency result được lưu hoặc được reconcile.

Chỉ assert process restart thành công hoặc container healthy là chưa đủ.

## 22. Recovery runbook: thao tác vận hành phải có giới hạn

Replay có thể làm thay đổi dữ liệu thật và phát lại side effects. Runbook cần giới hạn phạm vi và có audit.

### 22.1. Trước khi replay

- Xác nhận incident/root cause đã được xử lý; nếu chưa, replay sẽ tạo lại lỗi.
- Chọn topic/group/partition/offset range hoặc job run/checkpoint cụ thể.
- Xác định consumer version, schema compatibility và event retention.
- Xác định target database/projection; ưu tiên target mới nếu rebuild lớn.
- Xác định external side effects được suppress hay được gửi lại.
- Kiểm tra idempotency/inbox retention còn bao phủ replay range.
- Ước lượng throughput, DB load, quota và thời gian chạy.
- Ghi người yêu cầu, người phê duyệt, replay run ID và rollback plan.

### 22.2. Trong khi replay

- Chạy dry-run/record count nếu có.
- Bắt đầu ở tốc độ thấp, tăng dần theo metrics.
- Giới hạn concurrency theo partitions và downstream capacity.
- Theo dõi consumer lag, error/DLT, duplicate, version gap, DB locks và outbox backlog.
- Dừng nếu invariant bị vi phạm hoặc downstream quá tải.
- Không đổi group production offsets ngoài kế hoạch được phê duyệt.
- Lưu checkpoint tiến độ replay để có thể resume chính replay run.

### 22.3. Sau replay

- So sánh source và projection counts/totals/versions.
- Kiểm tra missing ranges và DLT còn tồn.
- Xác minh không có duplicate external actions.
- Chờ live tail bắt kịp trước cutover.
- Ghi lại thời gian, offset ranges, code version và kết quả.
- Giữ projection cũ/backup trong rollback window.
- Dọn temporary topics, replay groups và temporary data theo retention.

### 22.4. Không dùng replay như một cách sửa dữ liệu tùy tiện

Nếu event gốc sai payload hoặc business logic sai, replay cùng event bằng cùng logic sẽ tạo lại kết quả sai. Cần corrective event/migration/backfill được review, có audit và xác định invariant sau sửa. Không chỉnh sửa lịch sử bất biến để che một lỗi đã xảy ra nếu hệ thống cần audit trail.

## 23. Observability và tiêu chí phục hồi thành công

Một hệ thống có thể restart thành công nhưng vẫn không phục hồi được business workflow. Theo dõi tiến độ và correctness bằng metadata bền:

| Metric/log field | Câu hỏi trả lời |
| --- | --- |
| Consumer group/partition/committed offset | Đã xác nhận tiến độ tới đâu? |
| Last processed event ID/version | Event nào đã tạo business effect cuối cùng? |
| Inbox duplicate count | Bao nhiêu records được giao lại? |
| Outbox pending age/retry count | Ý định phát nào chưa tới broker? |
| DLT count/oldest age | Công việc lỗi nào chưa được redrive? |
| Replay run ID/start/end offsets | Lần replay nào đang chạy, phạm vi nào? |
| Checkpoint/run version/lease owner | Job nào đang sở hữu tiến độ? |
| Projection watermark/source version | Read model đã bắt kịp tới đâu? |
| Saga state age/compensation attempts | Workflow nào bị mắc ở bước phục hồi? |
| External provider reference/reconciliation status | Side effect ngoài hệ thống đã xảy ra chưa? |

### 23.1. Recovery SLO

Ví dụ các cam kết có thể đo:

- Consumer restart tiếp tục xử lý trong 30 giây sau khi broker/database healthy.
- Outbox pending lâu nhất dưới 60 giây trong điều kiện vận hành bình thường.
- Replay 100.000 records hoàn tất trong một cửa sổ được công bố mà không vượt quota downstream.
- Không có duplicate payment/shipment/email logical action sau crash/retry.
- Projection mới bắt kịp live source trước khi cutover.
- Mọi saga pending quá deadline có retry, reconciliation hoặc alert.

Đây là ví dụ, không phải giá trị mặc định. SLO phải dựa vào RTO/RPO, business impact, throughput, provider limits và vận hành thực tế.

### 23.2. Log đủ để điều tra, không lộ dữ liệu nhạy cảm

Ghi event ID, aggregate ID, topic/partition/offset, checkpoint, replay run ID, attempt và error category nếu được phép. Không log bearer token, password, API key, payment credentials hoặc raw PII payload. Metrics không nên dùng mọi event ID làm label vì cardinality cao; dùng structured logs/traces có retention và access control phù hợp.

## 24. Phân tầng integration tests và chạy trong CI

Không cần mọi PR chạy replay hàng triệu records hoặc kill/restart cả cluster. Chia suite theo chi phí và rủi ro:

| Suite | Khi chạy | Dependency | Điều chứng minh |
| --- | --- | --- | --- |
| Unit | Mỗi PR | Không cần container | Checkpoint math, state machine, idempotency decision |
| DB integration | Mỗi PR | PostgreSQL Testcontainers | Inbox/outbox/checkpoint cùng transaction |
| Kafka restart | Mỗi PR | Kafka + PostgreSQL Testcontainers | Redelivery sau DB commit không duplicate |
| Publisher recovery | Mỗi PR hoặc chọn lọc | Kafka + source DB | Broker ACK rồi crash vẫn recover |
| Replay group | Mỗi PR hoặc nightly | Kafka + projection DB | Replay không thay offset live, projection hội tụ |
| Batch resume | Mỗi PR | PostgreSQL | Chunk rollback/checkpoint/resume |
| Saga recovery | Nightly/pre-release | DB, Kafka, HTTP stub | Unknown outcome và compensation retry |
| Rebuild/cutover | Pre-release | Broker + source/target DB | Snapshot, watermark, live tail, switch |
| Chaos/partition | Reliability pipeline | Isolated cluster/fault proxy | Recovery khi dependency mất kết nối |

### 24.1. Điều kiện CI ổn định

- Pin Testcontainers image/version; không dùng tag trôi cho suite cần reproducibility.
- Tạo topic, consumer group, job run và fixture riêng.
- Chờ listener assignment/readiness trước khi gửi event.
- Dùng Awaitility hoặc polling có deadline, không sleep cố định.
- Không để JUnit transaction rollback thay cho server/consumer thread transaction.
- Tách database nguồn và projection khi cần chứng minh boundary độc lập.
- Fault injection có latch, timeout và teardown.
- Không reset offsets/topic/table của test khác khi chạy parallel.
- Replay test không dùng external sandbox production; provider giả lập bằng HTTP stub.
- Khi fail, log replay range/checkpoint/offset/version nhưng không log secrets.

### 24.2. Phân loại lỗi

| Quan sát | Khả năng cần điều tra |
| --- | --- |
| Offset tiến nhưng inbox/business row thiếu | Commit offset sai thời điểm hoặc effect bị mất |
| Inbox row có nhưng business row thiếu | Marker và effect không cùng transaction |
| Outbox pending mãi | Publisher/lease/broker hoặc serialization lỗi |
| Broker có duplicate cùng event ID | Publisher crash window; có thể bình thường nếu consumer dedup |
| Duplicate business effect | Inbox/idempotency boundary sai |
| Replay group làm live group đổi offset | Dùng nhầm group hoặc thao tác reset group |
| Checkpoint vượt qua chunk rollback | Checkpoint không atomic với business writes |
| Worker cũ vẫn ghi sau lease expiry | Thiếu fencing token |
| Projection rebuild lệch source | Snapshot watermark/replay range/gap sai |
| Saga PAYMENT_UNKNOWN tồn tại lâu | Reconciliation/alert/retry không hoạt động |

Không tăng deadline vô hạn hoặc bỏ dedup assertion để làm suite xanh. Phân loại dependency outage, code regression và test harness issue; giữ lại evidence của lần chạy.

## 25. Bài tập: phục hồi luồng tạo shipment sau timeout

Một hệ thống có:

- Orders service ghi order và outbox vào PostgreSQL.
- Kafka topic `shipment.commands` truyền yêu cầu tạo shipment.
- Fulfillment consumer đọc event và gọi provider qua HTTP.
- Provider có hỗ trợ idempotency key và lookup shipment theo client reference.
- Consumer ghi provider shipment ID vào PostgreSQL rồi commit Kafka offset.
- Một lần deploy làm consumer dừng sau khi provider tạo shipment nhưng trước khi DB commit.

### Yêu cầu

1. Vẽ crash window từ Kafka delivery tới provider side effect, DB commit và offset commit.
2. Xác định event ID, order ID, idempotency key và provider reference nào cần được lưu bền.
3. Thiết kế inbox table và transaction cập nhật shipment state.
4. Khi restart và nhận lại event, consumer phải query provider hay gửi POST lại? Nêu điều kiện theo provider contract.
5. Nếu provider không hỗ trợ lookup/idempotency, thiết kế reconciliation/manual review.
6. Viết JUnit với Kafka + PostgreSQL Testcontainers mô phỏng DB commit trước offset commit và redelivery.
7. Viết HTTP stub test cho provider đã tạo shipment nhưng response timeout.
8. Viết replay group test để rebuild fulfillment projection mà không tạo shipment mới.
9. Thiết kế DLT redrive cho event payload cũ sau khi fix parser.
10. Đề xuất metrics và runbook để vận hành recovery an toàn.

### Gợi ý giải

| Vấn đề | Hướng xử lý |
| --- | --- |
| Kafka redelivery | Cùng group ID và committed offset cũ sẽ giao lại |
| Provider unknown outcome | Lookup bằng client reference/idempotency key trước retry |
| Duplicate event | Inbox unique key theo consumer/event ID |
| External duplicate | Stable provider idempotency key gắn với logical shipment action |
| DB/checkpoint | Commit shipment reference và inbox trong cùng transaction |
| Offset | Ack sau local transaction success |
| Replay | Group riêng, side effects bị suppress hoặc idempotent |
| DLT | Giữ event ID/original metadata, redrive có audit |
| Test | Kafka/PostgreSQL thật, HTTP stub deterministic, latch tại crash point |
| Recovery | Reconcile, metrics, deadline, manual review nếu provider không xác định |

**Câu hỏi suy luận A:** Consumer đã nhận HTTP timeout, có nên tạo idempotency key mới cho lần retry không?

**Không.** Nếu cùng logical shipment action, key phải ổn định. Key mới có thể khiến provider tạo shipment thứ hai.

**Câu hỏi suy luận B:** Consumer đã commit PostgreSQL nhưng chưa commit Kafka offset, có thể xóa inbox marker để event được xử lý lại không?

**Không.** Xóa marker có thể nhân business effect. Giữ marker và để redelivery trở thành no-op, rồi commit offset sau khi handler hoàn tất.

**Câu hỏi suy luận C:** Replay projection có cần gọi lại provider tạo shipment không?

**Không.** Rebuild projection chỉ cần dựng state từ facts đã lưu. Side effect tạo shipment là command nghiệp vụ riêng; replay projection phải suppress command path.

## 26. Checklist review restart/replay trước khi chạy CI

- [ ] Phân biệt restart, resume, retry, replay, redrive và rebuild.
- [ ] Xác định durable input và durable checkpoint cho từng job/consumer.
- [ ] Checkpoint chỉ tiến sau khi business effect trong phạm vi transaction đã commit.
- [ ] Kafka offset không được commit trước DB side effect nếu contract yêu cầu at-least-once.
- [ ] Inbox marker và local business update cùng transaction.
- [ ] Outbox event ID ổn định qua publisher retries.
- [ ] Crash windows sau DB commit, broker ACK và external provider response có test riêng.
- [ ] External side effects có idempotency key hoặc reconciliation cho unknown outcome.
- [ ] Replay dùng group ID/topic/range riêng, không reset group production ngoài runbook.
- [ ] Offset range được xác định theo từng partition và có end boundary.
- [ ] DLT redrive giữ event ID/original metadata và có owner.
- [ ] Full snapshot và delta event có policy version/gap khác nhau.
- [ ] Rebuild dùng snapshot watermark đúng và bắt kịp live tail trước cutover.
- [ ] Replay projection không vô tình gửi email/payment/shipment commands.
- [ ] Batch job dùng stable keyset cursor hoặc snapshot, không dựa OFFSET trên nguồn biến động.
- [ ] Lease có fencing token để worker cũ không tiếp tục ghi sau khi mất ownership.
- [ ] Saga state, retry, unknown outcome và compensation progress được lưu bền.
- [ ] Test dùng Kafka/PostgreSQL Testcontainers tại các boundary cần chứng minh.
- [ ] Consumer restart test chứng minh redelivery sau DB commit không duplicate.
- [ ] Publisher restart test chứng minh duplicate cùng event ID được deduplicate.
- [ ] Replay group test không làm thay offset live group.
- [ ] Batch test chứng minh chunk rollback không tiến checkpoint.
- [ ] Async tests có readiness, polling deadline và teardown rõ.
- [ ] Fixture, topic, group, run ID và event ID được cô lập khi CI chạy song song.
- [ ] Recovery logs/metrics có đủ offset, event ID, checkpoint và replay run ID nhưng không lộ secrets.
- [ ] Runbook có dry-run, scope, rate limit, audit, stop criteria và rollback plan.
- [ ] Mọi test chỉ tuyên bố đúng guarantee mà nó đã thực sự kiểm chứng.

**Nguyên tắc cốt lõi:** restart chỉ làm process chạy lại; resume cần checkpoint đúng; replay cần phạm vi, identity và side-effect policy; rebuild cần snapshot/watermark và cutover có kiểm chứng. Khi một công việc bị ngắt, hệ thống phải xác định được phần nào đã commit, phần nào có thể được giao lại và external outcome nào còn chưa rõ. Integration tests đáng tin cậy cần **tái hiện crash window có chủ đích bằng PostgreSQL, Kafka và HTTP stubs thật**, sau đó xác minh recovery không làm mất event, không nhân business effect và không vượt checkpoint đã commit.
