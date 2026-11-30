# Thứ tự thay đổi theo khóa hoặc phân vùng

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt **thứ tự toàn cục**, **thứ tự trong một phân vùng**, **thứ tự theo một khóa nghiệp vụ** và **thứ tự nhân quả** trong pipeline thay đổi dữ liệu.
- Giải thích vì sao Kafka, Change Data Capture (CDC), Redis Streams, DynamoDB Streams hay một change feed khác **không tự tạo một thứ tự chung cho mọi entity và mọi kho NoSQL**.
- Chọn **partition/routing key** theo ranh giới cần bảo toàn thứ tự và hiểu tác động của tăng số partition, đổi key hoặc migration producer.
- Xây dựng event envelope chứa `eventId`, `aggregateKey`, `sourceVersion`, `operation`, `sourceCommitPosition` và metadata phục vụ retry/replay.
- Thiết kế **source-side sequence/version**, transactional outbox, snapshot + live changes, conditional writes, tombstone và reconciliation để chống cập nhật cũ ghi đè mới.
- Hiểu Kafka producer ordering, consumer group rebalance, parallel workers, offset commit **liên tục theo partition**, và rủi ro khi một tác vụ bất đồng bộ hoàn thành sau tác vụ gửi sau.
- Viết Java 17 với Kafka Consumer và một adapter áp dụng sự kiện theo version, phân biệt replay idempotent, gap, conflict, timeout và kết quả không xác định.
- Kiểm thử out-of-order, duplicate delivery, retry sau timeout, delete resurrection, re-partitioning, partial batch, snapshot cutover và lag.

## 1. Đặt vấn đề: đã xử lý đủ sự kiện nhưng trạng thái cuối vẫn sai

Trong module **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS**, ứng dụng Java kết nối MongoDB, Redis, Cassandra, Neo4j và các mô hình NoSQL khác, đánh giá index, giao dịch, tính nhất quán, mở rộng và lỗi. Chương **Thay đổi và đồng bộ** đề cập đến việc lấy thay đổi từ nguồn và cập nhật projection/cache/search/read model ở các kho còn lại.

Xét một đơn hàng trong MongoDB:

~~~text
Order shop-a/o-117

10:00:00  version 7: CREATED
10:00:02  version 8: PAID
10:00:03  version 9: REFUNDED
~~~

Đích Redis và Elasticsearch được cập nhật bởi Java workers. Nếu mạng hoặc thread scheduling khiến:

~~~text
Worker A: nhận event v7 -> chậm
Worker B: nhận event v8 -> ghi thành công
Worker C: nhận event v9 -> ghi thành công
Worker A: retry event v7 -> ghi đè trạng thái ở đích

Trạng thái cuối tại đích: CREATED (sai)
Trạng thái authoritative: REFUNDED (đúng)
~~~

**Có đủ cả ba sự kiện không đồng nghĩa đã áp dụng chúng đúng thứ tự.** Bảo đảm thứ tự phải được xác định đúng phạm vi (per key/per partition), xuyên qua producer, broker, consumer, retry queue và sink.

### 1.1. Thông điệp cốt lõi

> Một hệ thống có thể giữ thứ tự các record **bên trong một partition**, nhưng vẫn làm hỏng thứ tự **theo một entity** nếu cùng entity bị phân tán sang nhiều partitions, nhiều workers độc lập hoặc nhiều lượt retry không có version guard.

Ngược lại, nếu mọi sự kiện của cùng entity có một sequence đáng tin và sink từ chối ghi lùi phiên bản, ứng dụng có thể đạt **convergence của trạng thái cuối** ngay cả khi vận chuyển và xử lý không luôn tuần tự tuyệt đối. Cần phân biệt **áp dụng tất cả các transition** với **đưa projection về trạng thái mới nhất**: hai mục tiêu có thể đòi chiến lược khác nhau.

### 1.2. Mô hình đơn giản

~~~mermaid
flowchart TB
    A[(MongoDB source of truth)] --> O[Transactional outbox / CDC]
    O --> P[Partition routing by aggregateKey]
    P --> K1[Partition 0]
    P --> K2[Partition 1]
    P --> K3[Partition 2]
    K1 --> W1[Java consumer lane 0]
    K2 --> W2[Java consumer lane 1]
    K3 --> W3[Java consumer lane 2]
    W1 --> S[Version-aware sink]
    W2 --> S
    W3 --> S
    S --> R[(Redis / Search / Cassandra / Neo4j projection)]
    S --> C[Checkpoint + retry/DLQ + reconciliation]
~~~

Sơ đồ **không** khẳng định có một transaction ACID bao trùm các kho. Transactional outbox giải quyết atomicity giữa **business mutation và outbox record trong cùng nguồn có hỗ trợ**, còn việc cập nhật sink vẫn là asynchronous projection.

## 2. Chính xác thì “thứ tự” nào được bảo đảm?

### 2.1. Bốn loại thứ tự

| Loại | Định nghĩa | Ví dụ | Giới hạn |
| --- | --- | --- | --- |
| **Global total order** | Mọi event trong tập được đặt vào một thứ tự duy nhất | Một log đơn phân vùng | Nút nghẽn và không tự mở rộng sang kho khác |
| **Per-partition order** | Records trong cùng một partition có offset/position tuần tự | Kafka partition 3, offsets 40, 41, 42 | Không xác định quan hệ thứ tự với partition 4 |
| **Per-key order** | Mọi thay đổi của cùng aggregate theo một chuỗi hợp lệ | Order o-117: v7 → v8 → v9 | Cần routing/version/consumer đúng; không tự suy từ nhiều partitions |
| **Causal/happens-before** | A xảy ra trước B theo quan hệ nhân quả đã xác định | PaymentConfirmed dẫn tới ShipmentCreated | Có thể liên quan nhiều aggregates/streams và cần điều phối riêng |

**Per-partition order** có thể được dùng để thực hiện **per-key order** khi tất cả events của một key được đưa qua một partition ổn định và mọi stage giữ thứ tự. Điều ngược lại không đúng: một partition có thể chứa nhiều keys; thứ tự log của các keys khác nhau không nhất thiết là business causal order.

### 2.2. Một partition không tạo “thứ tự nghiệp vụ” khi producer đã sai

~~~text
Nguồn MongoDB commit:
  v8 lúc T1
  v9 lúc T2

Hai producers độc lập:
  producer B publish v9 trước
  producer A publish v8 sau

Broker partition log:
  offset 100: v9
  offset 101: v8
~~~

Broker giữ đúng **thứ tự được append vào partition**, nhưng đó không phải thứ tự commit nguồn. Nếu event publishing có concurrency, thứ tự Kafka offset có thể phản ánh **thứ tự publish**, không phải thứ tự logic business.

Để bảo vệ source order, cần source-assigned version/transaction position và chiến lược producer/dispatcher tương thích; **không chỉ** đặt cùng `key` cho hai Kafka records.

### 2.3. Khái niệm “theo khóa” phải ghi rõ khóa nào

Ví dụ service đặt hàng:

~~~text
tenantId=shop-a
customerId=c-99
orderId=o-117
paymentId=p-888
~~~

Có thể nhóm theo:

- `orderKey = tenantId + ":" + orderId` để bảo vệ trạng thái **mỗi order**.
- `customerKey` để serialize cập nhật **tổng hạn mức/customer balance**.
- `paymentKey` để cập nhật **một payment**.
- `warehouseKey` cho inventory **một kho hàng**.

Không có một lựa chọn key giúp tự động bảo toàn tất cả invariant. Nếu một chuyển tiền giữa hai tài khoản phải cập nhật **hai account keys**, per-account order chưa đủ để tạo atomic cross-account transfer.

### 2.4. Thứ tự log, thứ tự xử lý và thứ tự commit đích

~~~text
Log:        v10 -> v11 -> v12
Start work: v10 -> v11 -> v12
Finish:     v11 -> v12 -> v10
Sink:       v11 -> v12 -> v10  (sai nếu ordinary overwrite)
~~~

Ba thứ tự khác nhau:

1. **Record append/consume order**.
2. **Task start/completion order**.
3. **Durable mutation order ở sink**.

Mỗi bước bất đồng bộ có thể làm chúng tách nhau. Muốn đảm bảo cuối cùng, phải **serialize per-key writes** hoặc **fence stale writes ở sink bằng version/condition**, thường nên kết hợp cả hai.

### 2.5. Thứ tự sự kiện khác thời gian vật lý

Một event có:

~~~json
{
  "eventId": "evt-900",
  "aggregateKey": "shop-a|order:o-117",
  "sourceVersion": 9,
  "occurredAt": "2026-11-29T10:00:03.000Z",
  "publishedAt": "2026-11-29T10:00:05.000Z",
  "consumedAt": "2026-11-29T10:00:08.000Z"
}
~~~

Các timestamp giúp đo lag, nhưng **không thể tự làm version tổng quát** khi nhiều producer có clock skew, timestamp precision bằng nhau, late events hoặc restore. Dùng một **monotonic sequence/version gắn với aggregate ở source** nếu business cần so sánh update mới/cũ.

## 3. Event envelope cần đủ dữ liệu để quyết định thứ tự

### 3.1. Cấu trúc đề xuất

~~~json
{
  "eventId": "01J7-evt-009",
  "aggregateType": "Order",
  "tenantId": "shop-a",
  "aggregateId": "o-117",
  "aggregateKey": "shop-a|Order|o-117",
  "sourceVersion": 9,
  "eventType": "OrderRefunded",
  "schemaVersion": 2,
  "sourceCommitPosition": "opaque-source-position",
  "sourceCommittedAt": "2026-11-29T10:00:03Z",
  "payload": {
    "status": "REFUNDED",
    "refundAmountMinor": 129900
  }
}
~~~

`sourceCommitPosition` là một định danh **opaque** tùy nguồn, không tự parse hoặc so sánh giữa MongoDB, Kafka, Redis và Cassandra. `sourceVersion=9` có ý nghĩa **theo order o-117**, không mặc nhiên là phiên bản thứ 9 của toàn database.

### 3.2. Bảng ý nghĩa

| Trường | Vai trò |
| --- | --- |
| `eventId` | Dedup/retry, DLQ, audit, correlation |
| `aggregateKey` | Định tuyến partition/lane, đơn vị ordering |
| `sourceVersion` | Phát hiện stale, duplicate, gap theo aggregate |
| `eventType` | Quyết định mutation và transition semantics |
| `schemaVersion` | Chọn deserializer/upcaster |
| `sourceCommitPosition` | Snapshot/CDC checkpoint khi đúng miền nguồn |
| `sourceCommittedAt` | Đo lag; không thay sequence |
| `payload` | Snapshot mới hoặc delta, với contract khác nhau |

Nếu chỉ có một eventId ngẫu nhiên mà thiếu aggregate/sourceVersion, có thể dedup cùng một event nhưng **không biết hai events khác nhau cùng sửa một entity theo thứ tự nào**.

### 3.3. Ổn định định danh giữa các lần phát lại

~~~text
First delivery:
  eventId = evt-900, aggregateKey = shop-a|Order|o-117, version = 9

Replay after failure:
  eventId = evt-900, aggregateKey = shop-a|Order|o-117, version = 9
~~~

Không sinh event ID mới trong **mỗi retry** của cùng business event. Consumer cần phân biệt **same event replay** với **một event mới cùng nội dung**.

### 3.4. Payload snapshot và payload delta có semantics khác nhau

**Full-state event**:

~~~json
{
  "eventType": "OrderStateChanged",
  "sourceVersion": 9,
  "payload": {
    "status": "REFUNDED",
    "totalAmountMinor": 129900,
    "refundedMinor": 129900
  }
}
~~~

Nếu v8 bị mất nhưng v9 là **snapshot đầy đủ**, một projection có thể cập nhật trực tiếp từ v7 lên v9 sau khi xác minh version, miễn business/read-model contract cho phép bỏ qua transition trung gian.

**Delta event**:

~~~json
{
  "eventType": "BalanceDebited",
  "sourceVersion": 9,
  "payload": {
    "deltaMinor": -5000
  }
}
~~~

Với delta, bỏ qua v8 rồi áp v9 có thể mất một khoản thay đổi. Phải giữ **chuỗi liên tục**, phát hiện gap và replay/snapshot repair; không cho phép “chỉ nhận version lớn nhất” khi invariant cần áp đủ từng phép cộng/trừ.

### 3.5. Version chỉ đáng tin nếu nguồn cấp phát đúng

Một cách an toàn là cấp version trong **cùng transaction/mutation có condition** cập nhật aggregate:

~~~text
read current version = 8
condition version == 8
update entity version = 9
insert outbox event (aggregateKey, version=9)
commit both at authoritative source
~~~

Nếu hai workers cùng tính `v9` không có compare-and-set/transaction thích hợp, chúng có thể tạo duplicate version với **payload khác nhau**. Consumer phát hiện `same version, different fingerprint` phải coi là **data conflict**, không tùy ý nhận bản đến sau.

## 4. Sơ đồ các ranh giới có thể làm hỏng thứ tự

### 4.1. Chỉ một consumer thread không đủ khi source publisher song song

~~~mermaid
flowchart LR
    S[(Source version order)] --> P1[Producer A]
    S --> P2[Producer B]
    P1 --> B[Broker partition]
    P2 --> B
    B --> C[One consumer thread]
    C --> D[(Sink)]
~~~

Consumer chỉ có thể giữ **thứ tự records nó đã nhận**, không đảo lại source commit order nếu producer publish đảo. Muốn sửa cần `sourceVersion`, source ordering/dispatcher hoặc cơ chế version guard.

### 4.2. Các điểm rủi ro

1. **Nguồn:** hai cập nhật đồng thời được gán version sai hoặc transaction thiếu outbox.
2. **CDC/publisher:** nhiều tiến trình publish cùng aggregate theo lịch độc lập.
3. **Broker:** cùng key đổi partition vì routing/partition count; nhiều topics không có total order.
4. **Consumer:** xử lý nhiều records của một partition bằng futures song song.
5. **Batcher:** gửi batch B trước A hoặc callback B hoàn thành trước A.
6. **Retry:** event cũ được đưa vào delay queue rồi đến đích sau event mới.
7. **Sink:** ordinary upsert không có CAS/version guard.
8. **Migration:** snapshot/backfill cũ ghi sau live event mới.
9. **Rebalance/failover:** worker cũ vẫn có I/O in-flight khi worker mới xử lý partition.
10. **Restore:** projection khôi phục từ snapshot cũ rồi tiếp nhận một log chưa được replay đầy đủ.

### 4.3. Ba lớp bảo vệ bổ sung

~~~text
Source:    trustworthy aggregateVersion + atomic outbox
Transport: stable partition routing + ordered dispatch per key
Sink:      conditional/version-aware mutation + repair
~~~

Không dựa vào một lớp đơn lẻ. Khi khả năng **conditional write ở sink** không có, phải giảm các nguồn reorder và công bố giới hạn bảo đảm; không thể tạo strict version fence chỉ bằng `Thread.sleep`.

## 5. Kafka: partition key quyết định phạm vi log ordering

### 5.1. Một topic có nhiều partitions

~~~text
orders-changes:
  partition 0: [o-117 v7][o-117 v8][o-117 v9]
  partition 1: [o-552 v3][o-552 v4]
  partition 2: [o-003 v1][o-003 v2]
~~~

Kafka cung cấp **offset order bên trong một partition**. Nó **không cung cấp global total order** giữa partition 0 và 1. Ngay cả khi hai records có timestamp khác nhau, không có phép ghép offset từ hai partitions để suy tổng thứ tự nghiệp vụ.

### 5.2. Đặt message key từ aggregate key

~~~java
import org.apache.kafka.clients.producer.ProducerRecord;

String topic = "orders-changes";
String key = tenantId + "|Order|" + orderId;
String payload = serializedEventJson;

ProducerRecord<String, String> record =
    new ProducerRecord<>(topic, key, payload);
~~~

Đây là cách thường dùng để các messages cùng key **có khả năng được định tuyến vào cùng partition** khi producer, partitioner và topic topology giữ nhất quán. **Không bảo đảm vĩnh viễn** nếu đổi partition count/partitioner hoặc producer custom routing. Cần xác minh key encoding không va chạm và cả snapshot publisher lẫn live publisher dùng **cùng policy**.

### 5.3. Cấu hình producer hỗ trợ giảm reordering nội bộ

~~~java
import java.util.Properties;
import org.apache.kafka.clients.producer.ProducerConfig;

Properties producerProps = new Properties();
producerProps.put(ProducerConfig.BOOTSTRAP_SERVERS_CONFIG,
        "kafka.example.test:9092");
producerProps.put(ProducerConfig.KEY_SERIALIZER_CLASS_CONFIG,
        "org.apache.kafka.common.serialization.StringSerializer");
producerProps.put(ProducerConfig.VALUE_SERIALIZER_CLASS_CONFIG,
        "org.apache.kafka.common.serialization.StringSerializer");
producerProps.put(ProducerConfig.ENABLE_IDEMPOTENCE_CONFIG, "true");
producerProps.put(ProducerConfig.ACKS_CONFIG, "all");
producerProps.put(ProducerConfig.RETRIES_CONFIG,
        String.valueOf(Integer.MAX_VALUE));
// Max in-flight và idempotence behavior cần kiểm theo Kafka client version.
~~~

`enable.idempotence=true` và `acks=all` hỗ trợ producer behavior theo **Kafka contract và cấu hình topic/broker**; chúng **không** ngăn hai producers độc lập publish source v9 trước v8, và không tạo exactly-once update giữa Kafka và MongoDB/Redis/Elasticsearch. Đừng chọn `retries=MAX_VALUE` mà bỏ overall delivery timeout; cần cấu hình `delivery.timeout.ms`/application deadline và lỗi callback phù hợp.

### 5.4. `partition(key)` không thay source version

Ngay cả khi cùng Kafka partition:

~~~text
Offset 100: Order v9
Offset 101: Order v8
~~~

Kafka đã giữ đúng thứ tự ghi log, nhưng ứng dụng vẫn phải phát hiện **v8 là stale**. Kết quả cuối đúng phụ thuộc version-aware sink/repair, không phải broker “tự sắp theo payload”.

### 5.5. Đổi số partitions có thể đổi routing của một key

Với default key partitioning dựa vào hash và số partitions, tăng partitions của topic có thể khiến một key trước đó ở partition 1 được gửi về partition mới. Trong giai đoạn chuyển đổi, records cũ và mới có thể nằm **hai partitions với hai consumers**, làm per-key end-to-end order bị ảnh hưởng.

Giải pháp tùy workload:

- Giữ partitioning ổn định cho topics đòi strict per-key order.
- Dùng một lớp routing/versioned topic và cutover có barrier/checkpoint nếu bắt buộc repartition.
- Drain old partition/backlog hoặc fence writes theo source version.
- Không tự giả định tăng partitions luôn an toàn chỉ vì key giữ nguyên string.

### 5.6. Một consumer group, một partition assignment tại thời điểm ổn định

Kafka consumer group thường giao mỗi partition cho **một member** của group tại một thời điểm ổn định; điều này không tạo bảo đảm rằng mọi thao tác async của consumer cũ đã dừng khi rebalance.

Khi rebalance:

~~~text
Consumer A đang xử lý partition 0, event v8 in-flight.
Rebalance chuyển partition 0 sang Consumer B.
Consumer B xử lý v9.
Consumer A hoàn thành network write v8 muộn.
~~~

Phải quản lý revoke/cancel/drain, fencing/epoch khi có thể và **sink version guards**; không dựa duy nhất vào assignment quyền đọc Kafka để ngăn in-flight write cũ.

## 6. Kafka offset và thứ tự commit của consumer

### 6.1. Offset là vị trí log, không là source version

~~~text
topic orders-changes / partition 3
  offset 210: order o-117 v7
  offset 211: order o-552 v4
  offset 212: order o-117 v8
~~~

Các offsets tăng theo partition, nhưng `sourceVersion` của từng order có chuỗi độc lập. Không dùng `offset 212 > 210` để so version của **hai order khác nhau**.

### 6.2. Commit offset tiếp theo, và chỉ khi an toàn

Trong Kafka Consumer, commit offset `213` có nghĩa consumer đã xác nhận **sẵn sàng tiếp tục từ 213** trên partition đó. Nếu event ở 211 chưa xử lý/chưa durable-handoff nhưng bạn commit 213, Kafka **không tự phát lại riêng offset 211** sau restart.

~~~text
offset 210: SUCCESS
offset 211: RETRY_PENDING nhưng chưa persist
offset 212: SUCCESS

Commit 213 = nguy cơ mất trách nhiệm offset 211.
~~~

Cần giữ **contiguous processed frontier** cho từng topic partition hoặc durable handoff unresolved event vào retry/DLQ có ownership trước khi tiến checkpoint.

### 6.3. Async processing phá thứ tự hoàn thành

Phản ví dụ:

~~~java
records.forEach(r ->
    java.util.concurrent.CompletableFuture.runAsync(
        () -> applyToSink(r)));
consumer.commitSync(); // SAI: chưa đợi từng outcome.
~~~

Lỗi gồm:

- Sink jobs có thể chạy đồng thời và reorder một key.
- `commitSync()` có thể chạy trước mọi write.
- Khi job lỗi, không có durable retry handoff.
- Khi rebalance, jobs vẫn có thể chạy.

Không khắc phục bằng việc `Thread.sleep(500)` trước commit; đó chỉ làm race ít xuất hiện trong test.

### 6.4. Bounded parallelism mà vẫn giữ per-key semantics

Một phương án:

~~~text
Kafka poll thread (không block dài)
   |
   +--> lane hash(aggregateKey) mod K
            lane A FIFO queue
            lane B FIFO queue
            lane C FIFO queue
   |
   +--> outcome tracker per TopicPartition
   |
   +--> commit only contiguous durable outcomes
~~~

**Điều kiện:** mỗi aggregate phải được đưa vào cùng lane trong suốt phạm vi áp dụng chính sách; các thao tác trong lane được thực hiện tuần tự, queue bounded, rebalance và restart có drain/fencing. Nếu `K` thay đổi giữa các phiên triển khai, routing lanes có thể thay đổi; sink version guard vẫn cần để bảo vệ giao nhau.

### 6.5. Đôi lúc xử lý tuần tự là lựa chọn đúng

Nếu workload không quá lớn hoặc mỗi partition có ít mutations, dùng **một Kafka consumer poll thread xử lý từng record đồng bộ** có thể dễ chứng minh correctness hơn futures phức tạp. Sau khi đo bottleneck, có thể tăng **số partitions và consumers** để song song giữa keys, thay vì song song vô tội vạ bên trong cùng một partition.

## 7. MongoDB Change Streams: resume token không phải sequence nghiệp vụ

### 7.1. Đọc change stream bằng Java driver

MongoDB hỗ trợ **Change Streams** trên deployments đủ điều kiện; Java Sync Driver có thể mở stream và lấy change events:

~~~java
import com.mongodb.client.MongoClient;
import com.mongodb.client.MongoCollection;
import com.mongodb.client.MongoCursor;
import com.mongodb.client.model.changestream.ChangeStreamDocument;
import com.mongodb.client.model.changestream.FullDocument;
import org.bson.Document;

void consumeChanges(MongoCollection<Document> collection) {
    try (MongoCursor<ChangeStreamDocument<Document>> cursor =
            collection.watch()
                    .fullDocument(FullDocument.UPDATE_LOOKUP)
                    .iterator()) {
        while (cursor.hasNext()) {
            ChangeStreamDocument<Document> event = cursor.next();
            // Persist/process with event ID, aggregate version and checkpoint.
            // Do NOT commit a resume token ahead of unfinished sink writes.
            handleEventWithCheckpoint(event);
        }
    }
}
~~~

`handleEventWithCheckpoint` là **hàm minh họa do ứng dụng phải hiện thực**, không thuộc MongoDB API; đoạn này không độc lập biên dịch nếu thiếu helper. Cần có lifecycle, shutdown, credential, timeout, version, resume logic và xử lý `invalidate`/history loss theo deployment.

### 7.2. `resumeToken` định vị stream, không so version entities

Một change event có resume token `_id`; MongoDB dùng nó để tiếp tục đọc stream khi còn đủ lịch sử và điều kiện hỗ trợ. **Không** giải mã token rồi coi nó là `aggregateVersion` cho mọi document, hoặc đem so sánh token của hai pipelines khác nhau để suy thứ tự toàn hệ.

~~~text
Source document order o-117:
  v7, v8, v9

Mongo change stream:
  opaque resume token for each delivered event

Java indexer:
  needs sourceVersion to reject stale event
  and resume token/checkpoint to restart stream
~~~

Hai trường giải quyết **hai vấn đề khác nhau**: nguồn đọc lại ở đâu và trạng thái nào mới hơn.

### 7.3. `fullDocument: updateLookup` có thể không là ảnh tại đúng thời điểm event

Khi chọn `UPDATE_LOOKUP`, driver/server có thể lookup phiên bản document **hiện tại tại lúc lookup**, không nhất thiết ảnh ngay sau mutation gây ra event. Nếu document đã được sửa tiếp, event update v8 có thể kèm `fullDocument` ở v9.

Do đó:

- Dùng `documentKey`, operation type và version nằm trong nguồn/event đáng tin.
- Không coi `fullDocument` do lookup muộn là snapshot lịch sử đúng của **event đó**.
- Khi xây read model hiện trạng, có thể chủ động lấy **phiên bản mới nhất từ nguồn** và upsert có version guard.
- Khi cần replay từng chuyển trạng thái chính xác, thiết kế outbox/change event có payload/version phát sinh **trong transaction nghiệp vụ**.

### 7.4. Multi-document transaction và thứ tự across aggregates

Một MongoDB transaction có thể sửa nhiều documents. Consumer nhận change events có thể cần `lsid`, transaction metadata hoặc application event envelope để hiểu quan hệ giữa các changes. **Không mặc định** có một global version tăng tuyến tính cho mọi aggregate chỉ từ một stream.

Nếu invariant cần đồng bộ hai documents như một business transaction, outbox record cho **business operation** có thể phù hợp hơn hai projections đọc/sửa độc lập; sink vẫn không tự có ACID cross-store.

### 7.5. Khi resume token không còn dùng được

History có thể bị cắt do oplog window/retention, token không hợp lệ cho namespace/topology thay đổi, hoặc stream bị invalidate theo event tương ứng. Khi resume thất bại:

~~~text
DO NOT:
  catch exception -> start at "now" -> silently skip gap

DO:
  mark stream NEEDS_RECOVERY
  identify authoritative snapshot / restore point
  rebuild affected projection
  capture delta from safe fence/watermark
  reconcile counts, versions, deletes
~~~

Không giữ một resume token cũ rồi hứa có thể chạy lại vô hạn; retention là ràng buộc của kiến trúc.

## 8. Redis Streams: thứ tự theo stream, không theo toàn bộ Redis

### 8.1. Stream ID và consumer group

Redis Streams có entry IDs và consumer groups. Ví dụ:

~~~redis
XADD orders:shop-a * orderId o-117 version 7 status CREATED
XADD orders:shop-a * orderId o-117 version 8 status PAID
XADD orders:shop-a * orderId o-117 version 9 status REFUNDED
~~~

Thứ tự entry IDs có ý nghĩa trong **một stream**; không suy ra global order giữa `orders:shop-a` và `orders:shop-b`. Với concurrent producers, thứ tự `XADD` được server áp dụng là thứ tự append vào stream, không mặc nhiên phản ánh source transaction order ở MongoDB.

### 8.2. `XREADGROUP` và pending entries

Một consumer group có thể giao các entries khác nhau cho nhiều consumers. Thao tác xử lý cần:

1. Đọc entries theo scope/consumer.
2. Áp projection theo aggregate key/version.
3. Ghi durable outcome.
4. `XACK` chỉ sau khi xử lý an toàn.
5. Có cơ chế xử lý pending entries (`XPENDING`, `XAUTOCLAIM` theo version và policy) khi consumer chết.

Các entries được claim lại có thể chạy **sau** entries mới hơn, tạo replay/out-of-order thực tế. Không coi stream IDs hoặc thứ tự giao của consumer group là version guard tại sink.

### 8.3. Khi nào cần một stream per aggregate?

Một stream cho mỗi entity có thể làm đơn giản hóa local order nhưng tạo **rất nhiều keys/streams**, tiêu tốn memory, retention và khó quản lý consumer groups. Một stream chung per tenant/shard có thể hiệu quả hơn nhưng vẫn cần `aggregateKey` trong mỗi entry và kiểm version.

Không tạo hàng triệu streams chỉ để tránh viết một version check, nếu workload và resource model không cho phép.

### 8.4. Redis Cluster và cross-slot

Các streams/keys khác hash slots có thể nằm trên các nodes khác nhau; không suy thứ tự hay transaction nguyên tử xuyên nhiều slots. Nếu dùng Lua script kiểm version cùng một aggregate, **các keys mà script chạm phải phù hợp quy tắc slot** của cluster.

### 8.5. Redis Streams không thay transaction của nguồn

Nếu MongoDB commit v9 rồi publisher chết trước `XADD`, Redis Stream không có event v9; đây là **dual-write gap**. Transactional outbox ở MongoDB hoặc CDC thích hợp giải quyết ownership của event phát ra; Redis Stream có thể là transport nhưng không tự ghi bù mutation nguồn bị bỏ lỡ.

## 9. Cassandra, Neo4j và DynamoDB: phạm vi ordering phụ thuộc API

### 9.1. Cassandra: commit log/CDC không phải global ordered queue

Cassandra có replication và commit log theo node; dữ liệu phân phối theo partition key. Một CDC/log reader có thể thấy mutations từ nhiều nodes/replicas và thứ tự xử lý không tự là **một total order toàn cluster**.

Điều cần kiểm ở bản Cassandra/connector cụ thể:

- CDC source lấy record ở node/replica nào?
- Event identity và dedup khi có replica/retry.
- Ordering theo partition key, clustering key hay theo file/node?
- Mutation timestamp và xử lý last-write-wins.
- Cách tombstone/TTL được thể hiện.
- Quota CDC raw data/retention, overflow/backpressure.

**Không** tự giả định `writetime` là sequence tăng tuyệt đối theo business aggregate; timestamp có thể bằng nhau, đến từ nhiều writers và được giải quyết theo rules của Cassandra.

### 9.2. Cassandra per-partition writes và sequence

Ví dụ telemetry:

~~~text
partition key: (tenantId, deviceId, day)
clustering key: eventTime

Reading sequence 300 có eventTime 10:00:03
Reading sequence 301 có eventTime 10:00:01 (late measurement)
~~~

Thứ tự **ingest**, thứ tự **sourceSequence** và thứ tự **clustering key/eventTime** có thể khác nhau. Truy vấn `ORDER BY eventTime` cho kết quả theo thời gian đo, không có nghĩa message sequence được consume tương ứng. Với phép tính cumulative, cần dedup/sequence; với time-series immutable events, late events có thể được chấp nhận và rollup phải cập nhật theo watermark.

### 9.3. Neo4j: commit/bookmark không tự là version của business entity

Neo4j Java Driver hỗ trợ managed transactions và **bookmarks** để điều phối causal visibility khi sử dụng đúng sessions/bookmark manager. Bookmark cho phép client bảo đảm các giao dịch phụ thuộc quan sát tiến độ phù hợp theo contract Neo4j, **không** phải ID sự kiện nghiệp vụ để so giữa MongoDB và Redis.

Một event graph:

~~~text
DeviceMoved:
  aggregateKey=factory-a|Device|pump-07
  sourceVersion=42
  oldSite=site-1
  newSite=site-2
~~~

Nếu v43 (move to site-3) được áp trước v42, một ordinary `SET d.siteId=...` có thể lùi graph về site-2. Dùng nguồn version đáng tin cùng conditional/version-safe graph update hoặc serialized per-key pipeline.

### 9.4. Neo4j managed transaction retry không đồng nghĩa exactly-once external side effects

Java Driver có thể retry transaction function khi lỗi transient theo policy. Nếu callback vừa sửa graph vừa gọi một SDK search:

~~~java
session.executeWrite(tx -> {
    tx.run("MATCH ... SET ...");
    externalSearchSdk.upsert(...);  // Không nên nằm ở đây.
    return null;
});
~~~

SDK external có thể đã áp ghi ở lần callback đầu rồi callback chạy lại. Không có rollback đồng bộ giữa graph transaction và search store. Nên xuất outbox/change event và áp sink tách biệt; idempotent projection bắt buộc.

### 9.5. DynamoDB Streams: ordering theo item, không toàn bảng

DynamoDB Streams ghi lại thay đổi của table khi được bật và có sequence identifiers. Theo tài liệu AWS, Streams giữ **thứ tự thay đổi đối với một item**; nhiều stream shards có thể được xử lý song song, **không tạo total order của mọi items trong bảng**.

Nếu hai items `order:o-117` và `order:o-552` thay đổi, không dùng sequence của các shards khác nhau để suy ai commit trước theo một logic nghiệp vụ xuyên items.

Với consumer theo Kinesis/DynamoDB Streams, phải tuân thủ checkpoint, shard lineage và limits của API/connector cụ thể. Không lấy `sequenceNumber` trừ nhau như số học phiên bản business; ghi **sourceVersion** vào item nếu projection cần version guard.

### 9.6. Ma trận tóm tắt

| Nguồn | Đơn vị ordering có thể dựa vào | Điều KHÔNG tự được bảo đảm |
| --- | --- | --- |
| Kafka | Offset order per topic-partition | Global order across partitions |
| MongoDB Change Streams | Thứ tự events trong stream theo server contract; resume token | Source aggregate version hay snapshot exact từ lookup |
| Redis Streams | Entry order trong một stream | Global order giữa nhiều streams/consumer claims |
| Cassandra CDC | Theo semantics connector/node/partition được xác minh | Global cluster order |
| Neo4j transactions/bookmarks | Transaction/causal visibility theo driver contract | Cross-store event order |
| DynamoDB Streams | Ordered modifications của một item | Global table order |
| Elasticsearch/OpenSearch Bulk | Item response per submitted operation; index mutation semantics | Thứ tự business toàn pipeline khi nhiều bulks in-flight |

**Chọn phạm vi mạnh nhất thật sự cần**, sau đó xác minh source/version/routing/consumer/sink toàn đường; đừng chọn một lời hứa order dựa trên tên product.

## 10. Java: consumer Kafka tuần tự và commit an toàn

### 10.1. Hợp đồng cho adapter nhận event

Đoạn code dùng Kafka Consumer API và một `OrderedProjectionSink` do **ứng dụng tự định nghĩa**. Không ràng buộc MongoDB/Redis/Elasticsearch client vào lớp consumer.

~~~java
record ChangeEvent(
        String eventId,
        String aggregateKey,
        long sourceVersion,
        String eventType,
        String payloadJson) {}

enum ApplyOutcome {
    APPLIED,
    DUPLICATE_OR_STALE,
    GAP_NEEDS_RECOVERY,
    PERMANENT_FAILURE
}

interface OrderedProjectionSink {
    // Trả chỉ sau khi kết quả/durable handoff theo contract được xác nhận.
    ApplyOutcome apply(ChangeEvent event) throws Exception;
}

interface DurableQuarantine {
    // Return only after durable acknowledgement of the handoff.
    void send(ChangeEvent event, String category) throws Exception;
}
~~~

`DUPLICATE_OR_STALE` chỉ có thể được coi terminal khi **policy phân biệt** same event replay, stale superseded và same-version payload conflict. Không trộn mọi `version <= current` vào success nếu có thể là dữ liệu khác cùng version.

### 10.2. Consumer poll-loop cơ bản

~~~java
import java.time.Duration;
import java.util.List;
import java.util.Map;
import java.util.Properties;
import org.apache.kafka.clients.consumer.ConsumerConfig;
import org.apache.kafka.clients.consumer.ConsumerRecord;
import org.apache.kafka.clients.consumer.ConsumerRecords;
import org.apache.kafka.clients.consumer.KafkaConsumer;
import org.apache.kafka.clients.consumer.OffsetAndMetadata;
import org.apache.kafka.common.TopicPartition;

final class OrderedKafkaProjector {
    private final OrderedProjectionSink sink;
    private final DurableQuarantine quarantine;

    OrderedKafkaProjector(
            OrderedProjectionSink sink,
            DurableQuarantine quarantine) {
        this.sink = sink;
        this.quarantine = quarantine;
    }

    void run(Properties consumerProps) throws Exception {
        try (KafkaConsumer<String, String> consumer =
                new KafkaConsumer<>(consumerProps)) {
            consumer.subscribe(List.of("orders-changes"));

            while (!Thread.currentThread().isInterrupted()) {
                ConsumerRecords<String, String> records =
                        consumer.poll(Duration.ofMillis(500));

                // Mỗi partition được xử lý tuần tự trong poll batch.
                for (TopicPartition tp : records.partitions()) {
                    long nextSafeOffset = -1L;

                    for (ConsumerRecord<String, String> record :
                            records.records(tp)) {
                        ChangeEvent event = decodeAndValidate(record);

                        // Không commit nếu chưa xử lý thành công
                        // hoặc chưa có durable handoff.
                        ApplyOutcome result = sink.apply(event);

                        if (result == ApplyOutcome.GAP_NEEDS_RECOVERY) {
                            // Fail/stop; giữ offset để replay/repair.
                            throw new IllegalStateException(
                                "Gap requires recovery: "
                                + event.aggregateKey());
                        }
                        if (result == ApplyOutcome.PERMANENT_FAILURE) {
                            quarantine.send(event, "INVALID_EVENT");
                        }

                        nextSafeOffset = record.offset() + 1;
                    }

                    if (nextSafeOffset >= 0) {
                        consumer.commitSync(Map.of(
                            tp, new OffsetAndMetadata(nextSafeOffset)));
                    }
                }
            }
        }
    }

    private ChangeEvent decodeAndValidate(
            ConsumerRecord<String, String> record) {
        // Demo seam: replace by tested JSON deserializer + schema validation.
        return parseChangeEvent(record.key(), record.value());
    }

    private ChangeEvent parseChangeEvent(
            String key, String json) {
        throw new UnsupportedOperationException(
            "Implement schema-aware deserialization and key validation");
    }
}
~~~

**Các giả định quan trọng của ví dụ:**

- `consumerProps` phải có `enable.auto.commit=false`, `group.id`, bootstrap, deserializers và security đúng; không để auto commit chạy song song.
- `sink.apply()` trả **sau khi durable outcome thật sự được xác nhận**; nếu return sớm lúc gửi HTTP async, commit trên **không an toàn**.
- `quarantine.send()` phải durable, có owner/SLA; nếu nó lỗi, poll loop dừng và **không commit event lỗi**.
- `decodeAndValidate` là **seam minh họa**, cần hiện thực JSON/Avro/Protobuf schema + kiểm `record.key()` trùng `event.aggregateKey`.
- Code đơn giản hóa rebalance/shutdown/heartbeat và giới hạn thời gian xử lý: một `poll` quá lâu có thể vượt `max.poll.interval.ms`. Production cần pause/resume, bounded processing, `ConsumerRebalanceListener` và quản lý commit lỗi.
- Consumer processing **per partition trong cùng thread** bảo vệ thứ tự xử lý local, nhưng không khắc phục producer publish sai source order, nhiều writers cùng sink hoặc sự kiện đến trễ từ retry queue khác.

### 10.3. Cấu hình Consumer rõ ràng

~~~java
Properties props = new Properties();
props.put(ConsumerConfig.BOOTSTRAP_SERVERS_CONFIG,
        "kafka.example.test:9092");
props.put(ConsumerConfig.GROUP_ID_CONFIG,
        "order-projection-v1");
props.put(ConsumerConfig.KEY_DESERIALIZER_CLASS_CONFIG,
        "org.apache.kafka.common.serialization.StringDeserializer");
props.put(ConsumerConfig.VALUE_DESERIALIZER_CLASS_CONFIG,
        "org.apache.kafka.common.serialization.StringDeserializer");
props.put(ConsumerConfig.ENABLE_AUTO_COMMIT_CONFIG, "false");
props.put(ConsumerConfig.MAX_POLL_RECORDS_CONFIG, "100");
~~~

Giá trị `100` chỉ là **operational example**. Nó không định nghĩa source ordering hoặc một transaction boundary; phải đo latency và bảo đảm `max.poll.interval.ms`/heartbeats phù hợp thời gian xử lý. Kafka consumer không phải object để gọi `poll/commit` đồng thời từ nhiều application threads; các helper async cần cơ chế owner/coordination.

### 10.4. Rebalance và zombie writers

Khi assignment bị revoke nhưng thread hoặc future cũ vẫn đang có write pending:

~~~text
A -> partition 1 -> event v20, async write chưa xong
Rebalance
B -> partition 1 -> event v21, sink success
A -> async write v20 hoàn thành muộn
~~~

Muốn bảo vệ:

1. Dừng nhận mới/revoke lane của partition.
2. Chờ hoặc hủy pending tasks **theo semantics SDK**, không coi `cancel()` nghĩa server chưa ghi.
3. Chỉ commit contiguous completed offsets.
4. Dùng sink-side sourceVersion/CAS hoặc fencing epoch đáng tin để ngăn stale mutation.
5. Nếu không chắc outcome, giữ record để replay/repair.

**Fencing ở sink** quan trọng vì consumer group assignment không tự hủy external RPC đã phát.

## 11. Làn xử lý theo khóa khi muốn tăng concurrency

### 11.1. Partition affinity và lane affinity

Một consumer có thể nhận nhiều records trong một poll. Nếu phải song song giữa keys, chia thành lanes:

~~~text
lane = stableHash(aggregateKey) mod laneCount

lane 0 FIFO: order-A v1, order-A v2, order-B v5
lane 1 FIFO: order-C v8, order-D v4
lane 2 FIFO: order-E v1
~~~

**Yêu cầu:** dispatch **theo thứ tự log** vào từng lane và chỉ một mutation in-flight cho cùng key. Mỗi lane phải có bounded queue; failure của một key không được cho phép event mới cùng key vượt nó khi cần full transition order.

### 11.2. Cần phân biệt “strict sequential” với “latest state wins”

| Trường hợp | Quy tắc |
| --- | --- |
| Cập nhật snapshot sản phẩm | Có thể áp version lớn nhất (nếu sink version fence) |
| Cộng điểm thưởng từng giao dịch | Phải áp đủ từng event/dedup; gap không được bỏ |
| Điều khiển trạng thái order | Có thể cần kiểm tra transition hợp lệ, không chỉ MAX(version) |
| Ghi telemetry immutable | Có thể nhận late/out-of-order points nếu có event ID/key riêng |
| Materialized view search | Full-state v9 có thể supersede v8; deletion fence bắt buộc |

Một `lastVersion=9` ở sink không chứng minh đã thực hiện **mọi** side effect của v1...v8. Chọn strategy theo business invariant chứ không theo cách dễ code.

### 11.3. Bounded reorder buffer

Nếu event delta tới theo thứ tự:

~~~text
current=20
receive v22 (missing v21)
receive v23
receive v21
~~~

Có thể giữ v22/v23 trong một buffer nhỏ trong lúc đợi v21, sau đó áp 21→22→23. Nhưng phải có:

- Max number of buffered events per key.
- Max bytes per buffer.
- Gap timeout và deadline/recovery policy.
- Source re-fetch/replay hoặc DLQ nếu v21 không bao giờ đến.
- Persist buffer/replay position nếu không muốn crash làm mất event.
- Không chờ vô hạn khiến `max.poll.interval.ms` bị vượt.

Không đặt một `TreeMap<Long,Event>` vô hạn theo từng key và chờ lỗ hổng tự khép mãi mãi.

### 11.4. Ví dụ reducer thuần Java cho delta

~~~java
record AccountState(long version, long balanceMinor) {}
record DebitEvent(long version, long deltaMinor) {}

final class StrictVersionReducer {
    static AccountState apply(
            AccountState current,
            DebitEvent event) {
        if (event.version() <= current.version()) {
            // Với cùng version phải kiểm fingerprint/eventId
            // ở implementation thực trước khi coi là duplicate.
            return current;
        }
        if (event.version() != current.version() + 1) {
            throw new IllegalStateException(
                "Version gap: current=" + current.version()
                + " incoming=" + event.version());
        }
        return new AccountState(
            event.version(),
            Math.addExact(current.balanceMinor(),
                          event.deltaMinor()));
    }
}
~~~

Reducer này **không tự an toàn khi nhiều threads cùng đọc/sửa state**; phải chạy trong một lane/transaction hoặc dùng CAS của store. `Math.addExact` phát hiện overflow nhưng không thay yêu cầu ledger/dedup của một hệ tài chính.

### 11.5. Cấp độ song song hợp lý

Tăng partitions và workers để mở rộng **giữa aggregates**, giữ per-key sequential ordering khi cần. Nhưng nếu chỉ một key chiếm 90% events, key đó vẫn là hot spot; việc chia 1 key ra 8 partitions có thể phá invariant. Cần **đổi mô hình business** (ví dụ sharded counters với aggregation semantics) thay vì hứa vừa total order của một key vừa parallel write vô hạn.

## 12. Source version guard: đúng trạng thái cuối dù event đến sai thứ tự

### 12.1. Quy tắc “đã nhận bản mới hơn thì không ghi lùi”

Với **full-state projection**, giả sử:

~~~text
Sink has version=12, state=REFUNDED.
Receive event version=11, state=PAID.

Decision:
  version 11 < 12 -> STALE, do not overwrite.
~~~

Đây là một **monotonic version fence**. Nó giúp chống retry của event cũ, nhưng chỉ hợp lệ khi `version` thực sự có thứ tự đáng tin **cho cùng aggregate** và payload chứa snapshot đầy đủ/semantics cho phép bỏ qua phiên bản trung gian.

### 12.2. Bốn loại so sánh bắt buộc

| Incoming vs stored | Trường hợp | Hành động |
| --- | --- | --- |
| `vIncoming > vStored` | Event mới hơn | Apply nếu full-state + provider guard hợp lệ; delta cần kiểm gap |
| `vIncoming == vStored`, cùng `eventId`/fingerprint | Replay cùng event | `DUPLICATE`, không tái tạo side effect |
| `vIncoming == vStored`, khác payload/fingerprint | Producer/source conflict | Báo lỗi invariant, quarantine/đối soát |
| `vIncoming < vStored` | Stale/late event | `STALE_SKIPPED` theo contract |

**Không** tự gọi mọi event cùng version là duplicate nếu payload khác. Điều đó có thể che bug cấp version ở nguồn.

### 12.3. Vì sao read-then-write không đủ

Phản ví dụ:

~~~text
Sink version=10.
Worker A reads 10, wants write 11.
Worker B reads 10, wants write 12.
Worker B writes 12.
Worker A writes 11.
~~~

Cả hai workers đều “đã kiểm version” trước write, nhưng A vẫn ghi lùi do **TOCTOU race**. Điều kiện **phải được kiểm atomically tại nơi commit mutation** (CAS/conditional update/transaction) nếu cần bất biến dưới concurrency.

### 12.4. Khi sink không hỗ trợ CAS

Không giả lập strong CAS bằng:

~~~java
if (readVersion(id) < event.version()) {
    sdk.upsert(event); // Race giữa read và write.
}
~~~

Có thể giới hạn còn **một writer/lane cho mỗi aggregate**, dùng durable fencing/coordinator, lưu source version trong metadata và chạy reconciliation. Tuy nhiên khi một worker cũ còn I/O in-flight hoặc migration song song, vẫn có thể có race. Hãy **công bố giới hạn** và chọn store khác nếu invariant đòi strict no-stale-write.

## 13. Redis Lua: áp full-state event nếu version mới hơn

### 13.1. Chọn đúng phạm vi atomic

Redis hỗ trợ thực thi Lua script atomically theo semantics server. Một script tác động **một hash key** có thể đọc `sourceVersion` và ghi state **trong một lần thực thi**, tránh read-then-write race giữa nhiều clients cùng key.

Thiết kế khóa:

~~~text
Key: projection:{shop-a|Order|o-117}
Hash fields:
  sourceVersion = "9"
  eventFingerprint = "sha256:..."
  payloadJson = "{...}"
  deleted = "false"
~~~

`{...}` trong key là **Redis Cluster hash tag** minh họa; phải encode aggregate key collision-safe và không dùng dữ liệu không tin cậy thẳng vào key. Trong hệ có nhiều keys mỗi script, bảo đảm tất cả keys đúng slot; ở đây chỉ một key.

### 13.2. Lua script version-aware

~~~lua
local key = KEYS[1]
local incomingVersion = tonumber(ARGV[1])
local fingerprint = ARGV[2]
local payload = ARGV[3]
local deleted = ARGV[4]

if incomingVersion == nil or incomingVersion < 1 then
    return "INVALID_VERSION"
end

local storedVersionRaw =
    redis.call("HGET", key, "sourceVersion")

if storedVersionRaw ~= false then
    local storedVersion = tonumber(storedVersionRaw)
    if storedVersion == nil then
        return "CORRUPT_VERSION"
    end
    if incomingVersion < storedVersion then
        return "STALE"
    end
    if incomingVersion == storedVersion then
        local oldFingerprint =
            redis.call("HGET", key, "eventFingerprint")
        if oldFingerprint == fingerprint then
            return "DUPLICATE"
        else
            return "CONFLICT"
        end
    end
end

redis.call("HSET", key,
    "sourceVersion", ARGV[1],
    "eventFingerprint", fingerprint,
    "payloadJson", payload,
    "deleted", deleted)
return "APPLIED"
~~~

**Giới hạn quan trọng:** Lua `tonumber` của Redis dùng số dạng double; chỉ dùng script minh họa này khi `sourceVersion` là **số nguyên dương nằm trong miền được biểu diễn chính xác** (tối đa `2^53-1`). Nếu cần sequence 64-bit lớn, chọn cơ chế so sánh số nguyên chính xác khác hoặc định dạng **decimal zero-padded có cùng độ dài** và so chuỗi theo quy tắc đã test; không dùng `tonumber` rồi âm thầm làm tròn version.

### 13.3. Gọi script với Lettuce

~~~java
import io.lettuce.core.ScriptOutputType;
import io.lettuce.core.api.sync.RedisCommands;

String result = redis.eval(
    versionAwareLua,
    ScriptOutputType.VALUE,
    new String[] { projectionKey },
    Long.toString(event.sourceVersion()),
    event.fingerprint(),
    event.canonicalPayloadJson(),
    Boolean.toString(event.deleted()));
~~~

`redis`, `versionAwareLua`, `projectionKey` và `event` là biến giả định đã được ứng dụng cung cấp; đây là **đoạn tích hợp**, không phải một class tự chạy khi copy riêng. Cần import/kiểm type overload tương ứng Lettuce version. Hash/namespace cùng tenant phải được ràng buộc bởi principal và cấu hình tin cậy.

### 13.4. Giải thích các kết quả

~~~text
APPLIED          -> đã cập nhật projection Redis hash.
DUPLICATE        -> same version + same fingerprint; replay hợp lệ.
STALE            -> version nhỏ hơn đã lưu.
CONFLICT         -> same version nhưng payload khác, source invariant lỗi.
INVALID_VERSION  -> dữ liệu không hợp lệ.
CORRUPT_VERSION  -> stored data không thể parse, cần repair.
~~~

**Không** trả `APPLIED` là bằng chứng write đã an toàn trước mọi failure. Lua atomicity không đồng nghĩa AOF/RDB replication/quorum/backup durability; phải đánh giá write acknowledgment và persistence theo cấu hình Redis.

### 13.5. Chống delete resurrection

Khi source delete ở v10:

~~~text
event(v10, deleted=true) -> hash giữ version=10 và cờ deleted.
event(v9, deleted=false) đến trễ -> STALE.
~~~

Đó là **logical tombstone**. Nếu xóa hẳn Redis hash khi nhận delete và không giữ generation ở một durable guard khác, event v9 đến sau có thể tạo lại key như mới.

Tombstone giữ dữ liệu lâu có thể trái yêu cầu retention/privacy; nên giữ **metadata tối thiểu (ID hash/generation/version)** ở storage có quyền và TTL phù hợp nguồn replay window, hoặc dùng sink hỗ trợ external version/delete tombstone. Không tự `EXPIRE` tombstone sau 1 phút khi retry queue có thể giữ event cũ 7 ngày.

### 13.6. Ghi version cao hơn không thay đổi nguyên tắc delta

Script trên cho phép nhảy từ `v7` đến `v9`; phù hợp với **full-state snapshot** ở mỗi event. Nếu mỗi event là `increment(counter)`, chỉ so version lớn hơn là **sai**: nhảy v7→v9 có thể bỏ mất v8. Với delta:

~~~text
Require incomingVersion == storedVersion + 1
else GAP -> replay or source repair.
~~~

Nếu hệ có bản snapshot state authoritative hiện tại, có thể chuyển sang upsert full-state sau gap, nhưng phải định nghĩa rõ việc **không áp các side effects trung gian** có được phép không.

## 14. MongoDB sink: conditional update theo version và xử lý race

### 14.1. Tại sao update filter phải có version?

Với collection projection `order_views`:

~~~json
{
  "_id": "shop-a|Order|o-117",
  "sourceVersion": 8,
  "status": "PAID",
  "lastEventId": "evt-8"
}
~~~

Muốn áp v9 khi current v8, dùng **atomic conditional update**:

~~~java
import static com.mongodb.client.model.Filters.and;
import static com.mongodb.client.model.Filters.eq;
import static com.mongodb.client.model.Updates.combine;
import static com.mongodb.client.model.Updates.set;
import com.mongodb.client.MongoCollection;
import com.mongodb.client.result.UpdateResult;
import org.bson.Document;

UpdateResult result = collection.updateOne(
    and(
        eq("_id", "shop-a|Order|o-117"),
        eq("sourceVersion", 8L)),
    combine(
        set("sourceVersion", 9L),
        set("status", "REFUNDED"),
        set("lastEventId", "evt-9")));

if (result.getMatchedCount() == 0L) {
    // Không tự coi là success hoặc permanent failure.
    // Đọc lại sourceVersion/lastEventId để phân biệt
    // duplicate, stale, gap hoặc concurrent update.
}
~~~

`updateOne` trong MongoDB kiểm filter và mutation atomically trên **một document**. Phương pháp này không giả định có transaction xuyên Redis/Elasticsearch, nhưng **không tự tạo document khi chưa tồn tại**.

### 14.2. `upsert=true` với version filter có thể gây duplicate key

Sai lầm thường gặp:

~~~java
collection.updateOne(
    and(eq("_id", id), lt("sourceVersion", incomingVersion)),
    updates,
    new UpdateOptions().upsert(true));
~~~

Nếu document `_id` đã tồn tại với version mới hơn, filter **không match**, `upsert(true)` có thể cố tạo document mới cùng `_id` và gặp duplicate-key error, thay vì “bỏ qua stale một cách im lặng”.

Một chiến lược:

1. Với aggregate mới, `insertOne` có `_id` deterministic và unique index, xử lý duplicate-key bằng re-read.
2. Với aggregate đã có, `updateOne` theo filter version/CAS, không dùng blind upsert.
3. Nếu CAS không match, đọc `sourceVersion`/`eventId` hiện tại rồi phân loại stale, duplicate, gap hoặc race.
4. Retry CAS có **ngân sách** khi race có thể giải quyết.
5. Giữ tombstone/version metadata nếu cần chống stale resurrection.

**Không** catch mọi duplicate key rồi báo success; có thể là cùng ID nhưng payload/tenant khác.

### 14.3. Full-state áp bỏ qua gap có được không?

Giả sử read model là `OrderSummary` toàn bộ:

~~~text
Source: v9 REFUNDED
Sink:   v7 CREATED
Event v9 payload full state
~~~

Có thể **áp v9 trực tiếp** nếu ứng dụng chỉ cần hiện trạng, không cần thực thi transitions v8/v9 thành side effect. Nhưng nếu ứng dụng gửi email `OrderPaid` khi v8, bỏ qua v8 không phải lựa chọn hợp lệ. Phải chia **current-state projector** khỏi **event-processing workflow** có invariant per transition.

### 14.4. Source version và storage engine version không giống nhau

MongoDB document có thể có `sourceVersion` do ứng dụng tự lưu; Redis không tự hiểu version đó; Cassandra write timestamp và Neo4j bookmark cũng không cùng miền. **Không so sánh**:

~~~text
MongoDB sourceVersion=42
Kafka offset=901
Redis stream ID=1740000000000-0
Neo4j bookmark=<opaque>
~~~

như cùng một số thứ tự. Mỗi giá trị chỉ có nghĩa **trong scope được định nghĩa**, cần map source entity version xuyên stores nếu muốn bảo vệ state.

## 15. Snapshot + CDC: tránh backfill cũ ghi đè live event mới

### 15.1. Bài toán migration

Bạn cần lập chỉ mục lại 10 triệu sản phẩm:

~~~text
T0: bắt đầu snapshot MongoDB, Product p-01 version=7.
T1: user cập nhật p-01 thành version=8.
T2: live CDC event v8 đã index vào Elasticsearch.
T3: backfill snapshot v7 được ghi muộn vào index.
~~~

Nếu ordinary `index` không có version guard, search projection có thể quay về v7 sau khi đã thấy v8. Đây là **backfill/live race**, rất phổ biến trong migration/restore.

### 15.2. Quy trình cutover có fence

Một kiến trúc điển hình:

~~~mermaid
sequenceDiagram
    participant DB as Authoritative DB
    participant CDC as Change log
    participant BF as Backfill worker
    participant S as Search projection
    DB-->>CDC: Start capturing from safe position P0
    DB-->>BF: Snapshot data around P0
    BF->>S: index snapshots with sourceVersion
    CDC->>S: replay changes after P0 with version guard
    Note over S: v9 luôn thắng v8 đối với cùng aggregate
    S-->>DB: validate completeness / lag watermark
~~~

Điểm khó là tạo **snapshot nhất quán với log position**. Tùy DB/CDC connector, có thể dùng snapshot protocol được hỗ trợ, high-watermark/low-watermark, dual-read, bounded overlap và reconciliation. Không chọn `P0` bằng cách đọc đồng hồ của worker rồi giả mọi writes trước đó đã xuất hiện trong snapshot.

### 15.3. Hai cách tổ chức có đánh đổi

**Cách A: snapshot trước, replay delta sau**

- Chọn snapshot boundary và bắt đầu giữ change log đúng vị trí.
- Backfill dữ liệu.
- Replay delta từ boundary.
- Chuyển live consumption khi catch up.

**Cách B: snapshot và live đồng thời**

- Hai luồng có thể áp vào sink song song.
- Bắt buộc **sink version guard** để snapshot cũ không overwrite live mới.
- Phải phân biệt records đã bị delete trong lúc snapshot.
- Cần monitor cả snapshot progress và CDC lag.

Không chọn B khi sink không hỗ trợ version/CAS và có nhiều workers độc lập mà vẫn hứa không bao giờ ghi lùi.

### 15.4. Deletion trong snapshot cực kỳ khó

~~~text
Snapshot đọc p-01 v7 active.
Live event delete p-01 v8.
Backfill p-01 v7 tới đích sau delete.
~~~

Nếu delete ở đích **xóa hẳn mọi version guard**, snapshot v7 có thể tái tạo item. Giải pháp: logical tombstone/ledger version còn hiệu lực suốt replay window, version-aware delete hoặc replay-based reconciliation rõ. Đồng thời phải tuân thủ quy định xóa vật lý/PII và retention; không giữ toàn bộ payload đã bị xóa trong tombstone.

### 15.5. Change log retention là một ràng buộc khôi phục

Nếu log/stream chỉ giữ 24 giờ nhưng backfill cần 48 giờ, bạn có thể **mất khả năng replay đoạn đầu**. Cần:

- Retention > thời gian snapshot/backfill + outage/retry dự phòng.
- Checkpoint theo source positions và key ranges/segments.
- Cảnh báo khi consumer lag gần giới hạn retention.
- Cơ chế snapshot mới/reconciliation nếu lịch sử bị mất.

Không catch `resume token expired` rồi tiếp tục từ latest và vẫn báo projection đã đầy đủ.

## 16. Retry, timeout và đường xử lý kết quả không xác định

### 16.1. Khi network timeout, có thể write đã được áp

~~~mermaid
sequenceDiagram
    participant W as Java Worker
    participant S as Sink
    W->>S: apply v9
    S->>S: Commit v9
    S--xW: response lost
    Note over W: Unknown outcome
    W->>S: replay same eventId v9
    S-->>W: DUPLICATE, already v9
~~~

Không suy timeout là write thất bại chắc chắn. Nếu record là increment/delta **không idempotent**, retry có thể gây hiệu ứng kép; cần event ledger/dedup transactionally cùng mutation hoặc source snapshot compensation.

### 16.2. Retry queue có thể đảo thứ tự

~~~text
v7 -> 429 -> delayed retry queue (backoff 30 s)
v8 -> success immediate
v9 -> success immediate
v7 -> retry after 30 s
~~~

Nếu business đòi mỗi transition theo thứ tự, phải **chặn v8/v9 của cùng key** cho đến khi v7 đã xử lý/durable-remediated; queue per-key FIFO có retry head-of-line và cơ chế tránh poison event. Nếu business chỉ cần current-state, version guard giúp v7 bị **STALE** khi đến sau.

### 16.3. Bounded retry và poison events

Phân loại:

| Lỗi | Hành động |
| --- | --- |
| 429 / transient 5xx / node unavailable | Retry có backoff + jitter, deadline, giảm concurrency |
| Validation/mapping error | Quarantine/DLQ, sửa schema/transformer trước replay |
| Same-version khác payload | Source version conflict, điều tra |
| Gap (delta thiếu v8) | Dừng key, replay missing range hoặc load authoritative snapshot |
| Timeout sau gửi | Unknown; replay idempotent hoặc reconcile |
| Auth denied | Fail closed, alert; không retry vòng lặp không giới hạn |
| Resume token/history loss | Rebuild/recovery path, không silent skip |

Không dùng một `catch(Exception) -> retry()` cho mọi trường hợp. Khi một event vào DLQ, cần nêu rõ liệu **có được tiếp tục xử lý events sau nó của cùng aggregate hay không**. Với delta strict-order, bỏ qua event lỗi có thể phá invariant.

### 16.4. Durable handoff trước khi checkpoint

~~~text
Kafka offset 200: v9, sink 429
Producer ghi retry queue
Retry queue ACK bền vững
Consumer có thể commit 201 theo policy nếu responsibility chuyển hẳn
~~~

Điều này **chỉ an toàn** nếu retry queue sở hữu event (payload/event ID, retention, DLQ, monitoring) và còn khả năng đảm bảo per-key order/version invariants với các events sau. Nếu không, giữ source offset chưa commit để broker redeliver.

### 16.5. Đừng để SDK retry policy vô tình nhân số attempts

~~~text
SDK attempts=3
Application attempts=5
Queue redeliveries=4
~~~

Tổng attempts có thể tăng rất lớn khi dependency đang lỗi. Đặt **end-to-end retry budget**, biết SDK internal retries, phân biệt worker retry với business replay, dừng khi quá deadline/age, và dùng durable quarantine thay vì spin-loop.

## 17. Delete, tombstone và TTL: thứ tự phải tồn tại sau khi dữ liệu mất

### 17.1. Xóa vật lý sớm có thể làm mất version fence

~~~text
v10: OrderDeleted, sink physically deletes projection.
v9:  OrderUpdated arrives late, sink sees absent item.
v9:  ordinary upsert recreates document.
~~~

Đây là **resurrection**. Nếu một projection lưu version ngay trong item, physical delete có thể bỏ mất bằng chứng `v10`.

### 17.2. Các phương án

| Phương án | Lợi ích | Giới hạn |
| --- | --- | --- |
| Logical tombstone (`deleted=true`, `version=10`) | Có fence tại sink | Query phải filter, retention/privacy |
| Separate version ledger | Có thể xóa payload khỏi index, vẫn giữ generation | Hai nơi cần transaction/CAS thích hợp |
| Provider-native external version delete | Engine có thể chặn stale writes trong một window | Version tombstone retention có thể hữu hạn |
| Strict serialized stream + replay fence | Không cần giữ tombstone vô hạn nếu không có late retry | Rebalance/migration/restore vẫn có cửa sổ |
| Rebuild từ authoritative snapshot | Khôi phục kết quả cuối | Tốn thời gian, cần log retention |

Không có phương án đơn giản bảo đảm chống mọi stale resurrection **vĩnh viễn** khi hệ cho phép retry/replay vô hạn mà không giữ bất kỳ dấu vết version/generation nào.

### 17.3. TTL của sink khác version retention

Redis cache có thể `EXPIRE` sau 1 ngày, còn message retry queue giữ 7 ngày. Sau TTL, một event cũ có thể bị coi là “record đầu tiên” khi replay. Với cache có thể rebuild, hệ có thể chấp nhận stale window **nếu có read-through authoritative**; với dữ liệu quyền truy cập hoặc trạng thái nghiệp vụ nhạy cảm, cần barrier/guard đủ lâu hoặc fail closed.

### 17.4. Không bỏ qua deletion do event filter

Một CDC consumer lọc bỏ `delete` để “giảm tải” có thể để lại hồ sơ cũ trong Elasticsearch/Redis/Neo4j. Cần xác minh:

- Loại delete: hard delete, soft delete, TTL expiry, GDPR erasure.
- CDC có phát event tương ứng hay không; TTL/compaction không phải lúc nào cũng có event ở mọi connector.
- Khi backfill không thấy item đã xóa, làm sao xóa projection cũ?
- Quy trình xóa backups/DLQ/read models theo retention và quyền riêng tư.

Đừng suy “source không trả record trong snapshot” là đủ để xóa mọi projection nếu snapshot có filter/partial coverage.

## 18. Khi một nghiệp vụ chạm nhiều aggregates hoặc nhiều phân vùng

### 18.1. Per-key ordering không tương đương cross-key transaction

Ví dụ chuyển số dư từ tài khoản A sang B:

~~~text
Transfer t-901:
  Debit Account A, sourceVersion A=15.
  Credit Account B, sourceVersion B=22.
~~~

Nếu hai accounts được định tuyến tới hai Kafka partitions:

~~~text
partition 0: A v15 -> applied
partition 1: B v22 -> delayed 429
~~~

Per-account ordering hoàn toàn đúng nhưng màn hình chỉ nhìn một projection có thể thấy debit trước credit. Nếu business phải bảo đảm **định luật bảo toàn số dư** trong một transaction, hãy thực hiện invariant ở **nguồn có thẩm quyền** có transactional boundary thích hợp, rồi phát một business transfer event hoặc saga/state machine cho các read models.

### 18.2. Transactional outbox và operation ID

Ở nguồn:

~~~text
BEGIN TRANSACTION
  update authoritative aggregate(s)
  insert outbox(eventId=t-901, transactionId=tx-901,
                affectedKeys=[A,B], source positions...)
COMMIT
~~~

Tính atomic giữa những mutation nguồn và outbox phụ thuộc **database/transaction thật sự sử dụng**. Kafka transaction hoặc MongoDB transaction của riêng hệ đó **không** tạo ACID xuyên Redis, Cassandra, Neo4j và search engine.

### 18.3. Các cách diễn đạt kết quả cho read model

1. **Một aggregate projection:** update từng key theo version; màn hình có thể tạm nhìn không đồng bộ giữa keys.
2. **Business-operation projection:** nhận event `TransferSettled(t-901)` và cập nhật một read model theo `transferId`.
3. **Saga/process manager:** theo dõi các bước `PENDING/COMPLETED/FAILED`, đảm bảo retry và compensation theo policy.
4. **Snapshot/cutoff read:** hiển thị dữ liệu tới một watermark đã được chứng minh cho tập dữ liệu được hỗ trợ, nếu yêu cầu nhất quán báo cáo.

Không giải quyết vấn đề bằng cách nhét nhiều unrelated keys vào một Kafka partition rồi gọi đó là ACID transaction; partition order chỉ xử lý thứ tự append, không xử lý atomic writes ở nhiều sinks.

### 18.4. Causal ordering qua nhiều streams

Một shipping event phụ thuộc payment:

~~~text
PaymentCaptured(payment p-1)
  -> OrderMarkedPaid(order o-1)
  -> ShipmentCreated(shipment s-1)
~~~

Nếu ba aggregates ở ba partitions, message `ShipmentCreated` có thể được consume trước `OrderMarkedPaid` ở một read model. Cần `causationId`, `correlationId`, `requiredVersion` hoặc dependency check ở coordinator; khi chưa đủ prerequisite, giữ pending có cận và replay/repair. Đừng coi event timestamp là bằng chứng mọi prerequisite đã áp dụng ở sink.

## 19. Repartitioning, schema migration và đổi routing key

### 19.1. Thay đổi hash/partition count có thể làm gãy chuỗi một key

Thiết kế ban đầu:

~~~text
topic orders-v1 (4 partitions)
key shop-a|Order|o-117 -> partition 1
~~~

Sau nâng lên 8 partitions hoặc thay partitioner:

~~~text
topic orders-v1 (8 partitions)
same key -> partition 5

Old v7 remains in partition 1.
New v8 goes to partition 5.
~~~

Hai partitions được xử lý độc lập và không có total order giữa chúng. Trong lúc backlog đang tồn tại, v8 có thể ghi trước v7 hoặc ngược lại. Cần một kế hoạch có fence nếu yêu cầu strict per-key order.

### 19.2. Kế hoạch chuyển đổi có kiểm soát

1. **Version routing policy** và ghi đầy đủ topic/partition/producer version vào telemetry.
2. Chặn/dừng phát mới hoặc thiết lập cutover barrier theo phạm vi aggregate cần bảo vệ.
3. Drain/checkpoint các partitions cũ tới ranh giới an toàn.
4. Bật routing mới, đảm bảo producer/CDC/snapshot đều dùng policy mới.
5. Giữ source version guard ở sinks trong suốt migration.
6. Đối soát các aggregates có cross-over và late retries.
7. Không xóa old topic/queue cho tới khi replay/retention plan cho phép.

Với hệ throughput cao không thể dừng, có thể chuyển sang **versioned topic mới**, dual-read/forwarder có ownership rõ và sink fence; cần thử fault injection, không chỉ chạy một smoke test.

### 19.3. Đổi khóa nghiệp vụ và identity mapping

Nếu một entity thay `customerId` hoặc chuyển tenant, dùng `customerId` làm Kafka key có thể làm chuỗi events phân tán giữa các partitions. Cân nhắc **immutable technical ID** làm aggregate key, còn tenant/customer field là thuộc tính có quy trình migration rõ.

Trong multi-tenant design, tránh đụng ID giữa tenants:

~~~text
aggregateKey = encode(tenantId, aggregateType, immutableEntityId)
~~~

Encoding phải collision-safe; không chỉ `tenantId + id` không separator. Nếu tenant chuyển quyền sở hữu, phải xác định source aggregate identity có đổi hay không và các old projections cần deletion/tombstone tương ứng.

### 19.4. Schema evolution không được làm mất version field

Một event mới `schemaVersion=3` có thể thêm nested attributes, rename trạng thái hoặc đổi type. Upcaster/serializer cần:

- Giữ `eventId`, `aggregateKey`, `sourceVersion` đầy đủ.
- Không tự đổi aggregate key khi giải mã sự kiện cũ.
- Không gán missing sourceVersion bằng `System.currentTimeMillis()`.
- Kiểm tra những events đã enqueue với schema cũ trước deployment.
- Có test replay từ event log lịch sử thật/fixture đã phân loại.

Nếu old event thiếu version, đưa vào **compatibility migration** với chính sách riêng; không để SDK adapter tự “đoán” version.

### 19.5. Đổi number of worker lanes

Ngay cả khi Kafka partition routing giữ nguyên, nếu application tăng `laneCount` từ 4 lên 8 trong khi old futures còn in-flight, cùng `aggregateKey` có thể được xử lý ở hai lanes trong lúc rollout. Dùng drain/restart fencing và sink version guard; trong hệ nhiều instances, lane number cục bộ không là một distributed lock.

## 20. Quan sát: đo reorder, gap và độ mới theo đúng phạm vi

### 20.1. Không chỉ đo consumer lag

| Chỉ số | Ý nghĩa |
| --- | --- |
| `source_event_lag_seconds` | Từ source commit tới consume/index |
| `consumer_lag_records{topic,partition}` | Records còn đợi theo partition |
| `event_apply_outcome_total{class}` | APPLIED, DUPLICATE, STALE, GAP, CONFLICT |
| `out_of_order_events_total` | Event nhỏ hơn stored version, theo source scope |
| `version_gap_total` | Thiếu sequence trong strict-delta flow |
| `gap_wait_seconds` | Thời gian chờ missing version |
| `per_key_queue_depth` dạng sampled/aggregate | Head-of-line blocking |
| `retry_pending_events` | Work chưa durable-applied |
| `source_checkpoint_lag` | Vị trí nguồn đã durable-handled |
| `checkpoint_commit_failures` | Broker/checkpoint issues |
| `late_delete_resurrections_detected` | Vi phạm deletion fence |
| `reconciliation_divergence_total` | So sánh source và projection không khớp |
| `snapshot_cdc_catchup_lag_seconds` | Tiến độ rebuild/cutover |
| `rebalance_inflight_writes` | Work còn khi revoke partition |
| `sink_write_unknown_total` | Timeout/transport chưa rõ outcome |

**Một Kafka consumer lag thấp không chứng minh projection chính xác.** Consumer có thể commit offset quá sớm trong khi retry queue chưa durable, hoặc đã áp stale events làm dữ liệu cuối sai.

### 20.2. Không dùng khóa nghiệp vụ làm metric label

Tránh đưa trực tiếp:

~~~text
aggregateKey, eventId, customerId, orderId, raw resumeToken
~~~

vào metric labels: cardinality cao và nguy cơ lộ thông tin. Có thể dùng `aggregateType`, `tenantTier`, `partition`, `outcome`, `schemaVersion`, `provider` dạng low-cardinality; correlation ID cụ thể nằm ở trace/log được bảo vệ và có retention.

### 20.3. Trace một chuỗi v7→v9

~~~text
aggregateKeyHash=...
source:
  event v7 committed at T1
  event v8 committed at T2
  event v9 committed at T3

transport:
  v7 Kafka p3/o210
  v8 Kafka p3/o211
  v9 Kafka p3/o212

sink:
  v7 APPLIED
  v8 RETRY_PENDING 429
  v9 deferred (strict delta) OR APPLIED (full-state)
  v8 recovered / STALE according to contract
~~~

Nếu full-state read model cho phép nhảy version, `v9 APPLIED` trước `v8` có thể hợp lệ. Nếu strict delta, thứ tự đó phải chặn cho đến khi v8 được áp. **Không thể đọc metric reorder rồi kết luận lỗi khi chưa biết domain policy.**

### 20.4. SLO nên tách correctness và freshness

Ví dụ SLO **do nhóm dự án tự đề xuất**, không phải vendor guarantee:

~~~text
Freshness:
  99% ProductUpdated events become searchable within 20 seconds.

Correctness:
  0 detected stale-overwrite after sourceVersion fence.
  Every unresolved event is durably owned by retry/DLQ.

Recovery:
  Snapshot + CDC cutover completes within planned RTO.
  Source event retention covers maximum outage + rebuild.

Security:
  Authorization revocation never exposed by stale projection
  for protected download endpoints.
~~~

Freshness 20 giây không tự đảm bảo source version monotonic hay phép tính số dư đúng. Dùng SLO của từng projection và đường truy cập, tránh một con số “sync fast” chung.

### 20.5. Phát hiện reorder bằng sample reconciliation

Một job đọc:

~~~text
Source order o-117: version=12, status=REFUNDED
Redis view:         version=12, status=REFUNDED
Search view:        version=11, status=PAID
Graph view:         version=12, site=site-2
~~~

Job có thể đưa search view vào repair queue với **source snapshot v12**, nhưng không tự áp search v11 ngược về source. Mỗi projection có version/lag riêng và có thể thiếu fields, nên so sánh **canonical projected fields**, không so raw JSON khác schema.

## 21. Ma trận kiểm thử correctness và failure

### 21.1. Unit tests của event ordering

| Kịch bản | Kỳ vọng |
| --- | --- |
| v7, v8, v9 theo thứ tự | Kết quả cuối v9 |
| v9, v7, v8 với full-state | Không ghi lùi, cuối v9 |
| v7 lặp lại cùng event ID/fingerprint | Duplicate/no side effect |
| Cùng version, payload khác | Conflict, không coi duplicate |
| Strict delta: v9 tới khi current v7 | Gap, không áp v9 |
| Strict delta: v8 xuất hiện sau gap | Tiếp tục v8 rồi v9 |
| Delete v10, old update v9 tới muộn | Không resurrection |
| TTL xóa version guard trước retry | Test phát hiện risk/policy |
| Two writers CAS cùng doc | Chỉ một mutation thắng mỗi expected version |
| Timeout sau server commit | Replay-safe, không double effect |
| Producer publish v9 trước v8 | Sink vẫn chống stale |
| Rebalance khi v8 I/O in-flight | Writer cũ không overwrite v9 |
| Partition count tăng làm key đổi partition | Cutover + version guard |
| Snapshot v7 áp sau live v8 | v7 bị stale-skip |
| Redis stream pending claim lại v7 | Không lùi state |
| Kafka poll batch có lỗi ở offset giữa | Không commit vượt unresolved |
| DLQ durable handoff xong mới commit | Event được durable-owned |
| Source CDC resume history mất | Dừng/rebuild; không silent skip |

### 21.2. Tests unit reducer Java

Ví dụ **JUnit 5** dưới đây kiểm tra phép biến đổi trạng thái theo chuỗi version ở cấp hàm thuần, không thay kiểm thử concurrency với database thật.

~~~java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class StrictVersionReducerTest {
    @Test
    void appliesOnlyNextDelta() {
        AccountState initial = new AccountState(7, 10_000);
        AccountState next = StrictVersionReducer.apply(
            initial, new DebitEvent(8, -1_000));
        assertEquals(8L, next.version());
        assertEquals(9_000L, next.balanceMinor());
    }

    @Test
    void rejectsGapInsteadOfSkippingDelta() {
        AccountState initial = new AccountState(7, 10_000);
        assertThrows(IllegalStateException.class, () ->
            StrictVersionReducer.apply(
                initial, new DebitEvent(9, -1_000)));
    }

    @Test
    void duplicateDoesNotApplyIncrementTwice() {
        AccountState initial = new AccountState(8, 9_000);
        AccountState result = StrictVersionReducer.apply(
            initial, new DebitEvent(8, -1_000));
        assertEquals(initial, result);
        // Test production còn phải xác minh eventId/fingerprint.
    }
}
~~~

Đây là **unit tests cho reducer minh họa**, không chứng minh sink CAS/concurrent safety hay Kafka offset semantics. Cần integration/fault tests cho các tầng còn lại.

### 21.3. Test Kafka ordering và offset commit

Một fixture:

~~~text
TopicPartition: orders-changes-3
offset 100: order A v7 -> applied
offset 101: order B v9 -> sink 429
offset 102: order A v8 -> applied
~~~

Với policy **pause partition until retry**, checkpoint an toàn tối đa là **101** (Kafka committed offset tiếp theo sau offset 100), chưa phải 103. Nếu event 101 đã được durable-handoff sang retry queue và semantics thứ tự cho key B vẫn được giữ ở queue, consumer có thể checkpoint xa hơn **theo policy ownership được kiểm chứng**.

Một test phải assert:

- Commit xảy ra **sau durable outcome**.
- Không commit offset bỏ qua lỗ hổng.
- Consumer restart có thể replay và không double-apply.
- Rebalance khi có async work không tạo stale overwrite.
- `record.key()` khớp `aggregateKey` hoặc được phát hiện sai routing.

### 21.4. Integration test CDC

Với MongoDB Change Streams ở môi trường test hợp lệ:

1. Tạo source document v1.
2. Commit v2, v3 theo transaction/version policy.
3. Đọc change events và checkpoint resume token.
4. Restart consumer, resume từ checkpoint, bảo đảm không bỏ gap.
5. Kiểm `UPDATE_LOOKUP` khi document được cập nhật thêm: không giả payload historical.
6. Tạo delete và verify tombstone/repair behavior.
7. Thử history loss trên môi trường cô lập nếu có thể, xác minh code chuyển sang recovery, không skip.

Các thay đổi có thể phụ thuộc replica set/sharded cluster/topology/version. Không gọi đơn vị test này như xác minh universal order cho mọi MongoDB deployment.

### 21.5. Test Redis stream và Lua version fence

- `XADD` v7, v8, v9 vào một stream.
- Chạy consumer group và kiểm `XACK` chỉ sau durable apply.
- Để v7 pending, áp v9 trước, rồi `XAUTOCLAIM`/replay v7.
- Lua phải trả `STALE`, Redis hash giữ v9.
- Gửi cùng version/payload fingerprint → `DUPLICATE`.
- Gửi cùng version, fingerprint khác → `CONFLICT`.
- Gửi delete v10, replay update v9 → không resurrection.
- Test version > `2^53-1`: **không** cho phép script `tonumber` làm tròn âm thầm.

### 21.6. Test concurrency và CAS sink

Hai workers cố áp versions khác nhau lên cùng document:

~~~text
Worker A: version 8
Worker B: version 9
Network completion order nondeterministic
~~~

Kiểm rằng terminal projection là version 9 **theo full-state semantics**, không phụ thuộc thread scheduling. Nếu API/version guard không hỗ trợ điều đó, test phải thể hiện giới hạn thay vì giả pass.

### 21.7. Fault injection khi mạng và storage lỗi

- ACK lost sau sink write.
- Kafka broker disconnect/rebalance.
- Worker crash giữa apply và offset commit.
- Retry queue ACK lost sau persist.
- Redis unavailable, cache TTL hết hạn.
- MongoDB source restore sang snapshot cũ.
- Search index rebuild, snapshot backfill tới sau live CDC.
- Graph consumer ghi v8 ở node/cluster có stale read.
- Delta gap không bao giờ được lấp.
- Source event retention hết trước khi rebuild hoàn tất.

Đo **state cuối, invariant, missing records và checkpoint ownership** thay vì chỉ assert exception.

## 22. Case study: đồng bộ trạng thái đơn hàng qua nhiều kho NoSQL

### 22.1. Bối cảnh

Một sàn thương mại điện tử:

| Thành phần | Vai trò |
| --- | --- |
| MongoDB `orders` | Authoritative order state và version |
| MongoDB `outbox` | Sự kiện cùng transaction với mutation phù hợp |
| Kafka `orders-changes` | Durable log, routing theo `tenantId/orderId` |
| Redis | Current-state cache để đọc nhanh |
| Elasticsearch/OpenSearch | Search/list orders projection |
| Cassandra | Event timeline/audit projection theo order và thời gian |
| Neo4j | Quan hệ order–customer–product khi thật sự cần graph |
| Java consumers | Nhận, phân loại, áp projection, retry và checkpoint |

Nghiệp vụ muốn màn hình đặt hàng cập nhật nhanh, tìm kiếm được đơn hàng và xem lịch sử. Tuy vậy **trạng thái thanh toán có thẩm quyền** nằm ở MongoDB/payment domain, không được xác nhận chỉ bằng một Elasticsearch hit.

### 22.2. Aggregate và sự kiện

~~~json
{
  "eventId": "evt-order-117-v9",
  "aggregateKey": "shop-a|Order|o-117",
  "sourceVersion": 9,
  "eventType": "OrderStateChanged",
  "schemaVersion": 2,
  "payload": {
    "orderId": "o-117",
    "status": "REFUNDED",
    "paidMinor": 129900,
    "refundedMinor": 129900
  }
}
~~~

Ở đây `OrderStateChanged` chứa **full state các field mà projections cần**. Đó là điều kiện để Redis/search có thể nhận v9 trước v8 và vẫn hội tụ về v9 (nếu dùng version fence). Nếu phát `RefundApplied(delta=-129900)` làm một phép cộng/trừ vào số dư, phải giữ đúng strict delta sequence hoặc có ledger/dedup riêng.

### 22.3. Routing và offset

~~~text
aggregateKey: shop-a|Order|o-117

orders-changes topic:
  Partition 3, offset 210: o-117 v7 CREATED
  Partition 3, offset 211: o-117 v8 PAID
  Partition 3, offset 212: o-117 v9 REFUNDED

Order o-552 may be on another partition.
~~~

Cùng key trong một partition giúp consumer sequential **khi producer đã publish theo source order**. Source-assigned version vẫn phải hiện diện để xử lý replays và kiểm tra ordering across stages.

### 22.4. Một sự cố: v8 lỗi Redis, v9 vẫn qua search

~~~text
Redis worker:
  v7 APPLIED
  v8 TIMEOUT UNKNOWN
  v9 APPLIED via full-state version fence
  later v8 retry -> STALE

Search worker:
  v7 indexed
  v8 429 -> retry queue
  v9 indexed
  later v8 -> version conflict / STALE according to strategy

Cassandra audit worker:
  v7 appended eventId=evt-v7
  v8 appended eventId=evt-v8
  v9 appended eventId=evt-v9
~~~

Mỗi projection có logic khác:

- **Redis current-state:** chỉ cần cuối cùng version=9 và status=REFUNDED; timeout v8 có thể được đối soát từ v9.
- **Elasticsearch current-state:** phải bảo vệ against stale write ở sink. Nếu API không dùng conditional/external versioning hoặc cơ chế tương đương, `v8` retry có thể overwrite `v9`.
- **Cassandra audit timeline:** cần lưu đủ **từng event duy nhất**; không được bỏ v8 chỉ vì đã có v9. Dùng stable event ID/key và idempotency policy phù hợp.

Vì vậy **không áp dụng một chính sách retry/order chung cho tất cả các loại read model**.

### 22.5. Một sự cố khác: order bị xóa

~~~text
v10 OrderDeleted (authorized retention workflow)
v9 OrderStateChanged arrives late from old retry queue
~~~

Redis/search cần version/tombstone fence để v9 không dựng lại order. Cassandra audit data retention và PII erasure có policy khác. Nếu nghiệp vụ xóa theo quyền riêng tư, một tombstone không được lưu lại payload nhạy cảm không cần thiết; version metadata có thể cần giữ ở nơi được cấp quyền với thời hạn rõ.

### 22.6. Khi Kafka tăng partition count

Trong đợt migration:

~~~text
old partition: v10 (delete)
new partition: v11 (recreate authorized with new generation)
~~~

Nếu có **re-create thực sự** sau delete, source version/generation phải thể hiện lần sinh mới. Một ID bị tái sử dụng với version reset từ 1 mà không có generation có thể bị tombstone version 10 từ đời trước chặn hoặc bị stale replay đời cũ ảnh hưởng.

Một envelope mạnh hơn:

~~~json
{
  "aggregateKey": "shop-a|Order|o-117",
  "generation": 2,
  "sourceVersion": 1,
  "eventType": "OrderCreated"
}
~~~

So sánh `(generation, sourceVersion)` **chỉ khi cả hai được nguồn cấp phát và có thứ tự rõ**, không tự so tuples khi generation chỉ là chuỗi môi trường. Đừng reset version âm thầm khi restore/re-create.

### 22.7. Khi source event history hết hạn

Nếu consumer bị ngừng hai ngày nhưng Kafka retention chỉ một ngày, projection có thể thiếu v8/v9 mà offset cũ không còn. Không tự đổi offset sang latest và báo đã đồng bộ. Kế hoạch:

1. Tạm dừng/đánh dấu projection đang rebuild.
2. Lấy snapshot authoritative và boundary đáng tin.
3. Backfill với source version/conditional writes.
4. Replay còn lại của change log từ fence.
5. Reconcile deletes, counts và sampled checksums.
6. Chỉ công bố searchable/ready sau khi đạt freshness/correctness SLO.

### 22.8. Bảng lựa chọn theo loại read model

| Read model | Thứ tự quan trọng | Bảo vệ |
| --- | --- | --- |
| Redis current-state | Không ghi lùi version | Atomic Lua/CAS, tombstone |
| Search index | Stale updates không overwrite | External version/OCC hoặc serialized writers + repair |
| Cassandra append-only audit | Mỗi event xuất hiện đúng logic/dedup | Unique event key, source sequence/gap handling |
| Neo4j relationship projection | Các liên kết phải phù hợp source version | Conditional update/transaction và reconciliation |
| Kafka source checkpoint | Không bỏ qua unresolved offsets | Contiguous frontier/durable handoff |

### 22.9. Invariant kiểm tra cuối cùng

~~~text
Authoritative:
  Order o-117 version=9, REFUNDED

Redis:
  sourceVersion=9, status=REFUNDED

Search:
  sourceVersion=9, status=REFUNDED

Audit:
  eventIds v7, v8, v9 present exactly as intended

Kafka:
  all events before committed offset are terminal
  or durably handed off with retained ownership
~~~

Nếu một bảng đáp ứng còn bảng khác chưa, báo trạng thái projection lag/reconciliation, không tự nói toàn hệ đã sync chỉ vì một worker có backlog bằng 0.

## 23. Bài tập thực hành và đáp án

### 23.1. Thứ tự trong partition có bảo đảm order source không?

**Tình huống:** Producer A publish v8 chậm; producer B publish v9 nhanh. Cả hai dùng cùng Kafka key.

**Đáp án:** Không. Broker append v9 trước v8 nếu chúng đến theo thứ tự đó. Cùng key chỉ giúp chúng vào một partition theo routing ổn định; cần source version/ordered publisher hoặc sink guard.

### 23.2. Hai aggregates cùng partition có cùng version domain không?

~~~text
offset 100: Order A v7
offset 101: Order B v9
offset 102: Order A v8
~~~

**Đáp án:** Không. Offset so vị trí log của records trong partition; sourceVersion so cập nhật **trong mỗi aggregate**. Không so `Order B v9` với `Order A v8` để suy ai mới hơn trên một entity.

### 23.3. Vì sao `eventId` không đủ?

**Đáp án:** `eventId` giúp dedup/replay **một** event. Hai events khác nhau cùng sửa một entity cần source version hoặc source ordering policy để nhận biết stale/causal relationship.

### 23.4. Full-state v9 đến trước v8

**Hỏi:** Có thể bỏ v8 không?

**Đáp án:** Chỉ khi đích là **materialized current-state projection** và event v9 chứa đủ state, sourceVersion đáng tin, sink có version guard. Nếu v8 đại diện một side effect độc lập (email, ledger transaction), bỏ v8 là sai.

### 23.5. Delta v9 đến khi current v7

**Đáp án:** Không thể cộng delta v9 rồi coi đã đầy đủ. Cần v8 hoặc authoritative snapshot/reconciliation để tái tạo state, giữ các side effects bắt buộc theo business contract.

### 23.6. Cùng version nhưng payload khác

**Hỏi:** Có được coi là duplicate chỉ vì `sourceVersion=11` bằng stored version?

**Đáp án:** Không. So eventId/fingerprint và dữ liệu nguồn; đây có thể là bug source version cấp trùng hoặc corruption. Phải báo conflict/đối soát.

### 23.7. Kafka commit vượt offset lỗi

~~~text
Offset 10 success.
Offset 11 error, chưa enqueue retry.
Offset 12 success.
~~~

**Đáp án:** Không commit offset 13. Tối đa commit next offset 11 nếu 10 an toàn; hoặc durable-handoff 11 đúng policy trước khi tiến xa hơn.

### 23.8. Retry một event v6 sau v8

**Đáp án:** Với current-state projection, version guard nên trả `STALE`, không overwrite v8. Với delta workflow, cần xác minh v6 đã được áp/ledger, không bỏ qua một side effect chưa làm chỉ dựa vào bản hiện trạng.

### 23.9. Rebalance và in-flight write

**Đáp án:** Consumer A có thể hoàn thành RPC cũ sau khi B nhận partition. Dùng revoke/drain, epoch/fencing khi phù hợp, và atomic source version guard ở sink.

### 23.10. Redis Lua version quá lớn

**Hỏi:** `tonumber("9007199254740993")` có thể được dùng để so version tuyệt đối chính xác không?

**Đáp án:** Không; số đó vượt miền nguyên biểu diễn chính xác của double. Dùng representation và phép so sánh integer chính xác hoặc thiết kế sequence nằm trong miền kiểm chứng; test boundary.

### 23.11. MongoDB updateLookup sau event

**Hỏi:** `UPDATE_LOOKUP` gắn với change event v8 có chắc là snapshot chính xác của document ngay tại v8?

**Đáp án:** Không. Document có thể đã được sửa tiếp trước lookup; có thể nhận state mới hơn. Nếu cần lịch sử đầy đủ, phát event payload trong transactional outbox ở source và kiểm version.

### 23.12. DynamoDB Streams có order toàn bảng?

**Đáp án:** Không. Thứ tự thay đổi của một item được hỗ trợ trong phạm vi stream service contract; không dùng sequence IDs giữa các shards/items để xây global order.

### 23.13. Snapshot v7 viết sau live v8

**Đáp án:** Dùng version fence để snapshot v7 không ghi lùi; snapshot/CDC cutover cần checkpoint/boundary chính xác và reconciliation, không chỉ một timestamp ngẫu nhiên.

### 23.14. Redis XACK có thay persistence source không?

**Đáp án:** Không. `XACK` xác nhận consumer-group pending entry được xử lý theo policy; nó không tạo transaction chung với MongoDB mutation hoặc search projection. Chỉ ack sau khi durable outcome được xác nhận.

### 23.15. Khi nào phải thiết kế global ordering?

**Đáp án:** Chỉ khi một invariant thật sự yêu cầu tất cả events của một miền chung được sắp thứ tự tuyến tính. Điều đó có chi phí thông lượng/liveness và thường nên được giải quyết tại authority/transaction/ledger thích hợp, không biến mọi Kafka topic thành single partition một cách mặc định.

### 23.16. Thực hành thiết kế

Vẽ một luồng:

~~~text
MongoDB Order (versioned) -> Outbox -> Kafka partition by orderKey
  -> Java version-aware projector
  -> Redis + Search + Audit event store
  -> Retry/DLQ + source checkpoint
~~~

Trong bản thiết kế cần trả lời:

1. Ai cấp `sourceVersion`, có bảo đảm unique/monotonic không?
2. Vì sao chọn `orderKey` làm partition key?
3. Thay đổi partition count sẽ có barrier/fencing nào?
4. Trường hợp `v8` lỗi nhưng `v9` đến thì xử lý ra sao?
5. `Redis delete v10` có giữ tombstone/version đủ thời gian không?
6. Nếu Kafka retry khi sink timeout, idempotency đặt ở đâu?
7. Khi source history bị truncate, có đường rebuild hay không?
8. Dùng metric gì để chứng minh state đúng và freshness đạt SLO?

## 24. Các anti-pattern cần nhận diện khi code review

### 24.1. Dùng timestamp làm version mặc định

~~~java
long version = System.currentTimeMillis();
~~~

Clock skew, resolution và nhiều producers có thể cấp trùng hoặc đảo. Dùng một source-owned sequence/conditional version trong scope đúng; timestamp vẫn cần cho observability.

### 24.2. Dùng `hash(key) % partitionCount` như một hợp đồng bất biến vĩnh viễn

Khi partition count/partitioner thay đổi, mapping key → partition có thể đổi. Cần migration barrier/consistent routing policy và version guard ở sink.

### 24.3. Consumer futures chạy song song rồi commit ngay

~~~java
for (var record : records) {
    executor.submit(() -> sink.apply(record));
}
consumer.commitSync(); // Chưa bảo đảm writes thành công.
~~~

Vừa có thể reorder cùng key vừa commit vượt pending/failed work. Phải quản lý per-key lanes, completion outcomes, contiguous offset frontier và rebalance.

### 24.4. Read-before-write không CAS

~~~java
if (store.getVersion(id) < version) {
    store.upsert(id, payload);
}
~~~

Hai writers vẫn race. Dùng atomic conditional update khi provider hỗ trợ hoặc công bố giới hạn với serialized writer + repair.

### 24.5. Retry lại event với `eventId` mới

Làm hệ dedup coi replay như nghiệp vụ khác. Giữ stable eventId/operationId cho cùng business mutation.

### 24.6. Xóa dữ liệu mà bỏ mất version fence

Old update có thể tạo lại bản ghi sau delete. Cần tombstone/generation/retention policy, không chỉ `DEL key` hoặc `DELETE document`.

### 24.7. Commit nguồn sau khi đã đưa message vào RAM

Một in-memory retry list sẽ mất sau process crash. Phải có durable queue/replay checkpoint và xác nhận ownership trước commit.

### 24.8. “Kafka có exactly-once” nên MongoDB + Elasticsearch cũng exactly once

Kafka transactions/Streams processing guarantees có **phạm vi được hỗ trợ** trong Kafka và connectors phù hợp; chúng không tự tạo một distributed transaction trên tất cả external databases. Với sink bên ngoài, cần idempotency, transactional pattern phù hợp, version guard và reconciliation.

### 24.9. Bỏ qua event lỗi để “giải tắc” partition

Với delta, bỏ event v8 làm v9 sai; với full-state có thể recover bằng v9 nếu contract cho phép. Quyết định phải theo domain và được audit, không theo convenience.

### 24.10. Đếm số event đã consume thay cho dữ liệu cuối đúng

Một worker có `consumer_lag=0` vẫn có thể:

- Ghi version cũ lên bản mới.
- Bỏ qua event khi retry queue lỗi.
- Làm sống lại record đã delete.
- Không index đủ snapshot ban đầu.

Luôn có reconciliation từ authoritative source và test end state.

## 25. Checklist áp dụng thứ tự theo khóa hoặc phân vùng

1. **Xác định invariant cần per-key, per-partition, causal hay global order**.
2. **Định nghĩa immutable aggregate key** với tenant scope/collision-safe encoding.
3. **Source cấp sequence/version đáng tin** trong một atomic mutation/transaction thích hợp.
4. **Không lấy event timestamp, Kafka offset hoặc resume token làm sourceVersion** khi chúng khác miền.
5. **Event ID ổn định** qua retry/redelivery.
6. **Schema version/encoding có migration policy**, không đánh mất key/version.
7. **Producer và CDC snapshot dùng cùng partitioning policy**.
8. **Xác minh producer ordering với concurrent publishers**, không chỉ tin Kafka key.
9. **Không ngầm hứa total order across Kafka partitions**.
10. **Partition count/routing changes có cutover barrier, drain và sink fence**.
11. **Consumer giữ record ordering khi dispatch vào lanes**.
12. **Không có hai writes cùng key in-flight không kiểm soát** khi yêu cầu strict order.
13. **Rebalance/drain/old-worker late completion được xử lý**.
14. **Offset commit theo contiguous frontier per TopicPartition**.
15. **Retry/DLQ phải durable trước khi source checkpoint** nếu chuyển ownership.
16. **Phân biệt full-state projection với strict delta workflow**.
17. **Full-state có native version/CAS guard ở sink nếu cần chống overwrite**.
18. **Delta phát hiện gap và có bounded buffer/replay/repair policy**.
19. **Same version, different fingerprint là conflict** chứ không tự duplicate.
20. **Transport timeout coi là unknown outcome**, retry phải replay-safe.
21. **Cassandra event time, write timestamp và source sequence được tách biệt**.
22. **MongoDB resume token không bị tự giải mã thành business version**.
23. **Redis Streams pending/reclaim không được làm lùi state**.
24. **DynamoDB Streams ordering theo item không bị thổi phồng thành toàn bảng**.
25. **Neo4j bookmarks là causal visibility tool, không global source sequence**.
26. **Snapshot + live CDC có boundary và version fence**.
27. **Delete/TTL có tombstone/generation và retention/PII policy**.
28. **CDC/history retention đủ cho outage + rebuild**, có recovery path khi hết.
29. **Cross-aggregate invariants được giải tại authority/saga**, không giả partition order là ACID.
30. **Metrics đo stale, gap, conflict, unknown, lag và reconciliation**, không chỉ consumer offset lag.
31. **Integration/fault tests có producer reorder, rebalance, retry, delete và cutover**.
32. **Tài liệu hợp đồng nêu chính xác scope ordering và các giới hạn**.

## Kết luận

**Thứ tự thay đổi theo khóa hoặc phân vùng** không chỉ là việc gắn một Kafka key vào message. Kafka bảo toàn thứ tự append trong một partition; MongoDB Change Streams dùng resume token để tiếp tục stream; Redis Streams có entry IDs trong mỗi stream; Cassandra CDC, Neo4j transactions/bookmarks và DynamoDB Streams đều có **phạm vi ordering riêng**. Không hệ nào tự tạo thứ tự toàn cục, một transaction xuyên mọi kho hoặc nguồn phiên bản nghiệp vụ chung.

Một thiết kế Java bền vững cần **chọn đúng aggregate key**, cấp **sourceVersion đáng tin ở nguồn**, dùng transactional outbox/CDC với replay retention, routing ổn định, consumer lanes/offset checkpoint đúng, **conditional/version-aware sink writes** và DLQ/reconciliation. Với **full-state projection**, một phiên bản mới nhất có thể cho phép bỏ qua các snapshot cũ và vẫn hội tụ về trạng thái hiện tại; với **delta và side effect nghiệp vụ**, phải xử lý đủ từng transition hoặc có chiến lược khôi phục invariant riêng. Delete/tombstone, retry sau timeout, rebalance và snapshot/backfill đều phải được kiểm tra dưới cùng một contract.

Đích đến của pipeline không phải “đã nhận đủ events” mà là **dữ liệu được áp dụng đúng semantics, đúng thứ tự cần thiết, không mất trách nhiệm xử lý và có khả năng đối soát khi mạng, phiên bản hoặc topology thay đổi**.

## Tài liệu chính thức để đối chiếu

- [Apache Kafka documentation — Design](https://kafka.apache.org/documentation/#design) — partitions, offsets, producer/consumer behavior và consistency scope.
- [Apache Kafka Producer configs](https://kafka.apache.org/documentation/#producerconfigs) — idempotence, retries, ordering, delivery timeouts và partitioning behavior theo version.
- [Apache Kafka Consumer configs](https://kafka.apache.org/documentation/#consumerconfigs) — manual offset commits, polling, rebalances và processing limits.
- [MongoDB Change Streams](https://www.mongodb.com/docs/manual/changeStreams/) — stream/resume tokens, `fullDocument` lookup và invalidation.
- [MongoDB Java Driver — Change Streams](https://www.mongodb.com/docs/drivers/java/sync/current/aggregation/change-streams/) — Java API và resume behavior.
- [Redis Streams documentation](https://redis.io/docs/latest/develop/data-types/streams/) — entries, IDs, consumer groups và pending messages.
- [Redis XAUTOCLAIM](https://redis.io/docs/latest/commands/xautoclaim/) — chuyển ownership của pending entries.
- [Apache Cassandra CDC documentation](https://cassandra.apache.org/doc/latest/cassandra/managing/operating/cdc.html) — cơ chế CDC và giới hạn vận hành theo bản triển khai.
- [Neo4j Java Driver transaction documentation](https://neo4j.com/docs/java-manual/current/transactions/) — managed transactions, retries và bookmarks.
- [Amazon DynamoDB Streams](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/Streams.html) — item-level ordering và stream processing.
- [Debezium outbox event router](https://debezium.io/documentation/reference/stable/transformations/outbox-event-router.html) — outbox event envelope và key routing.

**Lưu ý triển khai:** Những bảo đảm về thứ tự phải được xác minh lại theo **phiên bản SDK/connector/broker/database, topology thực, partitioner/routing policy và schema event**. Các ví dụ nghiệp vụ trong bài là mô hình học tập; không tự coi cấu hình minh họa là bảo đảm của nhà cung cấp hoặc cam kết toàn hệ khi chưa có integration/fault tests.
