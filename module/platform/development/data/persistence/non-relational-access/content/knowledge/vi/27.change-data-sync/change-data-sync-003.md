# Lưu con trỏ tiếp tục và xử lý gián đoạn kết nối

## 1. Mở đầu: kết nối lại chưa đủ để không mất dữ liệu

Giả sử một dịch vụ Java đồng bộ thay đổi tài liệu từ MongoDB sang Redis, Cassandra hoặc Neo4j. Dịch vụ lắng nghe change stream, xử lý sự kiện rồi ghi một **con trỏ tiếp tục** (resume token/checkpoint) để có thể khởi động lại sau lỗi.

Một chuỗi sự kiện dễ gặp:

```text
Nguồn MongoDB: event E100, E101, E102, E103...

Worker nhận E101
  -> lưu token E101
  -> bắt đầu cập nhật kho đích
  -> mất kết nối trước khi kho đích commit

Worker khởi động lại:
  -> resumeAfter(E101)
  -> nhận E102 trở đi

E101 đã bị bỏ qua vĩnh viễn ở đích.
```

Lỗi không nằm ở việc “không biết kết nối lại”, mà ở **thời điểm checkpoint**. Để giữ dữ liệu, con trỏ phải đại diện cho **ranh giới xử lý đã hoàn tất một cách bền vững**, không đơn giản là bản ghi vừa đọc.

Ngược lại, nếu ghi thành công rồi crash trước khi lưu checkpoint:

```text
Worker nhận E101
  -> cập nhật đích thành công
  -> crash trước khi lưu checkpoint

Khởi động lại từ E100:
  -> E101 được phát lại
  -> kho đích có thể nhận thao tác lần hai
```

Vì vậy thiết kế thực tế thường hướng tới **at-least-once delivery + idempotent processing**. Nếu muốn end-to-end exactly-once effect, phải chứng minh một giao thức giao dịch, deduplication hoặc source/sink atomic coordination cụ thể—không suy từ tên công nghệ “CDC” hay “resume token”.

Bài **“Lưu con trỏ tiếp tục và xử lý gián đoạn kết nối”** thuộc chương **Thay đổi và đồng bộ** của dịch vụ học tập `DATA_PERSISTENCE_NON_RELATIONAL_ACCESS`. Phạm vi module là cách Java truy cập các mô hình NoSQL document, key-value, wide-column và graph (MongoDB, Redis, Cassandra, Neo4j), cùng các vấn đề consistency, transaction, mở rộng và xử lý lỗi. Trong bài này, **độ bền checkpoint, phát lại, gap detection và vận hành khi disconnect** là trung tâm.

Sau bài học, bạn có thể:

1. Phân biệt resume token, stream ID, partition offset, CDC change ID, cursor phân trang và bookmark nhân quả.
2. Chọn nơi lưu checkpoint và ranh giới commit đúng cho từng workflow.
3. Thiết kế at-least-once replay với operation ID, version guard và checkpoint bền.
4. Phục hồi sau timeout, disconnect, leader election, consumer restart và hết hạn lịch sử nguồn.
5. Sử dụng MongoDB change streams, Redis Streams consumer groups, Neo4j CDC và Cassandra CDC đúng đặc tính.
6. Kết hợp snapshot ban đầu với dòng sự kiện thay đổi không tạo khoảng trống.
7. Viết Java adapter có retry budget, lease/fencing, xử lý theo partition và observability.
8. Kiểm thử lỗi ngay trước/sau commit, trước/sau checkpoint, nguồn đã xóa lịch sử và các trường hợp race.

## 2. “Con trỏ tiếp tục” có nhiều hình thức, không thể hoán đổi

Một con trỏ có thể biểu diễn vị trí trong một **dòng thay đổi**, trong một **truy vấn phân trang**, hoặc trạng thái nhân quả; chúng không cùng contract.

| Hệ/cơ chế | Vị trí được lưu | Ý nghĩa chính | Không phải |
| --- | --- | --- | --- |
| MongoDB change streams | `BsonDocument` resume token | Tiếp tục event stream sau mốc được giữ | Timestamp tùy ý hay document `_id` |
| Redis Streams `XREAD` | Entry ID `milliseconds-sequence` | Vị trí đọc entry của một stream | ACK đã xử lý |
| Redis consumer groups | Group last-delivered ID + PEL | Phân phối và theo dõi entry chưa ACK | Durable sink commit |
| Kafka Connect / Debezium | Offset do connector quản lý | Source-log snapshot/stream progress | Business exactly-once tự động |
| Neo4j CDC | Change identifier dạng opaque string | Đọc changes sau một mốc của database | Neo4j causal bookmark |
| Cassandra built-in CDC | CommitLog segment/position qua CDC consumer | Đọc mutation log khi được cấu hình | CQL paging state |
| DynamoDB Streams | Per-shard sequence number + topology | Đọc tiếp records từ shard | Snapshot toàn bảng |
| Database Query paging | Next page token, paging state | Tiếp tục duyệt kết quả query | CDC checkpoint |
| Neo4j bookmark | Causal dependency giữa transactions | Read-after-write theo dependency | Event offset / page cursor |

**Nguyên tắc:** token chỉ có nghĩa với **nguồn, phạm vi, query/options, phiên bản/protocol và lịch sử giữ lại** mà đã sinh nó. Không lấy token MongoDB của collection A để mở stream collection B, hoặc dùng Neo4j bookmark thay `db.cdc.query` change ID.

### 2.1. Read cursor khác applied checkpoint

Một worker có thể có hai mốc:

```text
READ_POSITION    = event 105 vừa được nhận
APPLIED_POSITION = event 102 đã ghi xong vào kho đích
```

Chỉ `APPLIED_POSITION` mới đủ điều kiện làm checkpoint để resume **trên cơ sở không bỏ sót**. Khoảng cách giữa hai mốc là số công việc đang xử lý. Mỗi lần crash, các sự kiện từ mốc applied có thể phải chạy lại.

### 2.2. Durable không đồng nghĩa không thể sai

Một token lưu vào Redis/SQL/MongoDB thành công nhưng được **cập nhật quá sớm** vẫn gây mất dữ liệu. Correctness cần đồng thời:

- Chọn đúng vị trí token.
- Chỉ advance sau effect đã bền.
- Ghi token đủ bền và có ownership/ordering.
- Biết replay có thể lặp.
- Không tiếp tục khi lịch sử nguồn không còn.

### 2.3. Các trạng thái cần phân biệt

- `RECEIVED`: event đã tới Java.
- `PROCESSING`: tác vụ đang chạy.
- `APPLIED`: sink xác nhận write bền theo contract.
- `CHECKPOINTED`: trạng thái resume tiến tới event đã applied.
- `ACKNOWLEDGED`: với nguồn có ACK riêng (Redis Streams/Kafka), nguồn nhận ACK theo protocol.
- `UNKNOWN`: client mất kết quả quyết định của write/ACK.
- `DEAD_LETTERED`: event không thể áp dụng theo policy; chỉ skip khi đã có quyết định bền rõ.
- `GAP_DETECTED`: không còn đủ lịch sử để replay.

Không tự đồng nhất `RECEIVED = APPLIED = ACKNOWLEDGED`.

## 3. Vòng đời một sự kiện được xử lý an toàn

```mermaid
sequenceDiagram
    participant SRC as CDC source
    participant APP as Java consumer
    participant SINK as Destination store
    participant CP as Checkpoint store
    SRC-->>APP: E101 + sourcePosition
    APP->>APP: validate key/revision/tenant
    APP->>SINK: applyIdempotently(E101)
    SINK-->>APP: durable success
    APP->>CP: save checkpoint E101
    CP-->>APP: checkpoint durable success
    APP->>SRC: ACK if source protocol requires
    Note over APP: E101 safe to replay or skip on restart
```

Thứ tự trên là **baseline an toàn cho at-least-once**, không khẳng định tất cả các bước có một transaction chung. Nếu checkpoint store/sink/ACK là các hệ độc lập, bất kỳ ngắt kết nối nào giữa chúng cũng có thể gây replay—do đó sink phải idempotent.

### 3.1. Ma trận crash

| Điểm crash | Sink có effect? | Checkpoint có tiến? | Restart cần làm gì? |
| --- | --- | --- | --- |
| Trước khi nhận event | Không | Không | Đọc từ checkpoint cũ |
| Sau nhận, trước write | Không | Không | Phát lại event |
| Sau write gửi đi, chưa ACK | **Có thể** | Không | Đối soát/ghi idempotent |
| Sau sink commit, trước checkpoint | Có | Không | Phát lại, dedup |
| Sau checkpoint commit, trước source ACK | Có | Có | Source có thể redeliver pending; dedup rồi ACK |
| Sau source ACK | Có | Có | Hoàn tất theo policy |
| Checkpoint advance trước sink commit | Không chắc | Có | **Rủi ro mất dữ liệu** |

### 3.2. Tại sao checkpoint sớm là lỗi nghiêm trọng?

Nếu lưu mốc `E101` rồi dùng `resumeAfter(E101)`, nguồn sẽ phát từ **sau E101**, trong khi sink có thể chưa có E101. Đây là **data loss**, không thể sửa bằng retry một event không còn được nguồn gửi lại theo mốc đã chọn.

### 3.3. Checkpoint muộn là lỗi cần chấp nhận và xử lý

Nếu sink đã commit E101 nhưng checkpoint vẫn E100, khi reconnect E101 có thể lặp. Với operation ID/revision guard, duplicate application có thể không tạo thêm business effect. Vì vậy **checkpoint muộn + idempotency** thường an toàn hơn **checkpoint sớm**.

## 4. Delivery guarantee: at-most-once, at-least-once và exactly-once effect

| Mức | Quy tắc cơ bản | Rủi ro |
| --- | --- | --- |
| **At-most-once** | Advance/ACK trước xử lý hoặc không replay | Có thể mất event khi crash |
| **At-least-once** | Process bền trước checkpoint/ACK | Event có thể chạy lặp |
| **Exactly-once processing effect** | Dedupe/giao dịch đảm bảo một business intent có hiệu lực đúng một lần | Cần phối hợp transaction, idempotency và retention |

Một hệ có thể phát event **nhiều lần** nhưng cập nhật projection **một lần về mặt logic**. Đây là hiệu quả mong muốn trong nhiều CDC pipelines.

### 4.1. Exactly-once trong phạm vi nào?

Phải nêu rõ:

- Exactly-once **ghi vào cùng database** nếu sink write + checkpoint dùng cùng transaction phù hợp?
- Exactly-once **Kafka processing** trong phạm vi transaction/offset cụ thể?
- Exactly-once **HTTP email gửi cho khách**? Khó hơn vì hệ mail không tham gia transaction.
- Exactly-once **update Redis + Neo4j + MongoDB**? Không có một transaction chung mặc định.

Không ghi một dòng “CDC bảo đảm exactly-once” khi chưa mô tả transaction boundary và các failure cases.

### 4.2. Operation ID không thay source position

`eventId` hoặc `sourceId + revision` là khóa phát hiện duplicate. `resumeToken` là vị trí trong stream. Cả hai cần được lưu theo vai trò riêng:

```text
resumeToken = "opaque-position-from-source"
eventId     = "tenant-A:order-701:revision-42"
```

Nếu chỉ lưu eventId, không có cách hợp lệ suy ra token chính xác để hỏi MongoDB change stream. Nếu chỉ lưu token, replay có thể ghi hai lần vì sink không có dedupe.

## 5. Chọn nơi lưu checkpoint

Một checkpoint cần survive restart/pod deletion và đáp ứng reliability/latency đã chọn. Có thể lưu:

| Vị trí | Khi phù hợp | Cần cẩn trọng |
| --- | --- | --- |
| Cùng database với projection sink | Có thể gói sink update + checkpoint trong một transaction | Source token có type khác, transaction size/contention |
| RDBMS checkpoint table | Dễ làm CAS/lease/audit | Không atomic với một sink Mongo/Redis độc lập |
| MongoDB checkpoint collection | BSON token lưu nguyên dạng, session transaction khả dụng | Cần đúng replica set/transaction semantics |
| Redis durable keys/streams | Latency thấp, có expiry/streams | Persistence/eviction/replication policy, không mặc định bền như RDBMS |
| Kafka Connect offset store | Phù hợp với Debezium/Kafka Connect | Không sửa offset tùy ý bỏ qua connector protocol |
| Distributed KV/config store | Có lease/CAS nếu engine hỗ trợ | Tách biệt với sink, cần fencing |
| File local pod | Chỉ cho demo/test | Pod replacement mất file, multi-instance không chia sẻ |
| In-memory AtomicReference | Theo dõi trạng thái tạm trong worker | Không phải checkpoint bền |

### 5.1. Checkpoint nên có bản ghi điều khiển đầy đủ

Một ví dụ:

```json
{
  "consumerId": "orders-to-search",
  "sourceSystem": "mongodb",
  "sourceScope": "shop.orders",
  "sourceEpoch": "replica-cluster-A",
  "partitionId": "single-watch-scope",
  "positionType": "MONGODB_RESUME_TOKEN",
  "position": {"_data": "opaque-token"},
  "pipelineFingerprint": "sha256-of-watch-pipeline-and-options",
  "schemaVersion": 2,
  "leaseOwner": "worker-3",
  "fencingEpoch": 184,
  "appliedThrough": "source-event-opaque",
  "updatedAt": "2026-11-29T08:00:00Z"
}
```

Ví dụ này là **định dạng nội bộ**, không phải token gửi ra client hay JSON chuẩn chung mọi kho. Với các hệ cung cấp token BSON/binary, cần serialization chính xác và không chỉnh sửa token.

### 5.2. Những trường không nên thiếu

- **Source identity + scope**: cluster/database/collection/stream/group.
- **Partition/shard identity**: nếu có nhiều nguồn độc lập.
- **Opaque position**: không biến thành integer tùy tiện.
- **Pipeline/filter/version fingerprint**: tránh resume với truy vấn thay nghĩa.
- **Lease owner/fencing epoch**: tránh hai worker cùng advance.
- **Checkpoint schema version**: để nâng cấp serialization.
- **Audit timestamp/progress**: phục vụ lag metrics, không thay source order.
- **Status/recovery mode**: RUNNING, REPLAYING, GAP_DETECTED, REBUILDING.

### 5.3. Dùng mã hóa/truy cập giới hạn khi cần

Resume tokens đôi khi chứa metadata cụ thể của source. Không đưa token thô vào public URL, log không được bảo vệ hoặc telemetry labels; giới hạn IAM/DB permissions cho checkpoint store. Nếu có multi-tenant worker, khóa checkpoint phải bao tenant/scope để không dùng mốc tenant A cho tenant B.

## 6. Checkpoint tăng theo thứ tự, không theo thời gian hoàn tất

Một sai lầm khi xử lý concurrent:

```text
Source order: E100, E101, E102
Worker A xử lý E100 chậm
Worker B xử lý E101 nhanh
Worker C xử lý E102 nhanh

Worker C lưu checkpoint E102
Worker A crash trước khi sink commit E100

Restart sau E102 -> mất E100.
```

Nếu checkpoint biểu thị **mốc mọi event trước đó đã xử lý bền**, chỉ được advance một **contiguous prefix**.

### 6.1. Một thuật toán cơ bản

Giả sử source event sequence tăng và có thể so sánh trong **cùng partition**:

```text
appliedThrough = 99
completeSet = {}

E101 finishes -> completeSet = {101}, checkpoint stays 99
E100 finishes -> completeSet = {100,101}, checkpoint = 101
E102 finishes -> completeSet = {102}, checkpoint = 102
```

Nếu token là opaque không cho so sánh số học, consumer vẫn phải giữ **thứ tự giao nhận** nội bộ hoặc serialize per partition để checkpoint hợp lệ. Đừng parse MongoDB resume token để suy "E101 > E100" như offset.

### 6.2. Đơn giản hơn: xử lý tuần tự per source partition

Một cách an toàn:

```java
Flux<ChangeEvent> events = source.events();

return events.concatMap(event ->
    applyIdempotently(event)
        .then(checkpoints.save(event.position()))
);
```

Đây là **pseudocode Reactor**: `source`/`checkpoints`/`ChangeEvent` là interfaces ứng dụng. Nó bảo đảm thứ tự trong **một subscription**, không bảo đảm distributed ownership hoặc atomicity với sink. Khi cần throughput, partition theo khóa aggregate rồi xử lý song song **giữa các partitions**, giữ order trong từng partition.

### 6.3. Không có thứ tự toàn cục thì cần vector offsets

Một topic có 8 partitions cần trạng thái offset theo partition. Không gom thành một số `max(offset)` toàn cục. Event E100 ở partition 0 và E100 ở partition 7 không phải cùng vị trí.

```json
{
  "positions": {
    "partition-0": "offset-1051",
    "partition-1": "offset-903",
    "partition-2": "offset-1204"
  }
}
```

Checkpoint thực tế phải giữ đúng type/format của hệ nguồn, không dùng các chuỗi minh họa trên để gọi SDK.

## 7. Atomic sink write và checkpoint: có thể giảm cửa sổ lỗi ở đâu?

Nếu sink update và checkpoint nằm trong **cùng database transaction**, có thể ghi chung:

```text
BEGIN transaction
  UPSERT projection for event E101
  UPDATE checkpoint to E101 with owner/epoch guard
COMMIT
```

Khi commit thành công, hai effect có thể cùng bền theo isolation/transaction guarantee của database. Nếu commit response mất, client vẫn có thể cần **reconcile**. Đặt transaction còn phải tuân thủ giới hạn kích thước, lifetime và topology.

### 7.1. Nếu sink và checkpoint là hai kho khác nhau

Ví dụ sink Neo4j còn checkpoint MongoDB:

```text
Neo4j commit succeeds
MongoDB checkpoint write fails
```

Không có atomic transaction chung mặc định. Phải chấp nhận replay và dùng `eventId`/source revision để không ghi lặp sai nghiệp vụ.

### 7.2. Checkpoint transaction không thay ACK của nguồn

Ngay cả khi sink+checkpoint atomic, Redis Streams vẫn cần `XACK` hoặc broker offset commit riêng. ACK thất bại có thể làm message được redeliver. Đó là trạng thái **bình thường của at-least-once**, không phải cơ sở bỏ idempotency.

### 7.3. Không dùng distributed lock để thay idempotency

Lease/lock giúp tránh hai workers cùng xử lý một partition, nhưng:

- Pod có thể bị pause, mất lease rồi tiếp tục ghi.
- Network partitions có thể khiến owner cũ tưởng mình vẫn là owner.
- Sink write đã gửi trước khi lock expire có thể commit sau worker mới.

Cần **fencing epochs và revision guards** ở nơi quyết định effect/checkpoint, hoặc thiết kế processor chịu replay an toàn.

## 8. Snapshot ban đầu + CDC: bootstrap không được có khoảng trống

Một bảng hiện có 5 triệu tài liệu. Nếu chỉ bắt đầu từ change stream mới, projection thiếu dữ liệu lịch sử. Nếu chỉ scan bảng, những writes xảy ra trong 3 giờ backfill có thể bị bỏ sót.

Một kế hoạch:

```mermaid
flowchart TD
    A["Plan source scope + target generation"] --> B["Establish source change capture boundary"]
    B --> C["Snapshot/backfill existing records"]
    C --> D["Replay captured changes"]
    D --> E["Catch up to watermark"]
    E --> F["Reconcile coverage, deletes, ACL"]
    F --> G["Activate projection / route traffic"]
    G --> H["Continuous CDC from committed checkpoint"]
```

### 8.1. Hai cách thường gặp

**Snapshot nhất quán + CDC boundary**: dùng cơ chế source có thể gắn snapshot với một log position, đọc snapshot rồi replay mọi change sau boundary.

**Capture-first + quét/reconcile**: mở và duy trì lưu changes trước khi quét, dùng source revision/guard để chống event cũ ghi đè event mới, rồi replay và kiểm định; nếu không có snapshot mạnh, phải xác định giới hạn/đối soát rõ.

### 8.2. Không mở change stream sau khi scan xong

```text
T0 scan begins
T1 source updates document A
T2 scan skips/has already read A
T3 scan finishes
T4 CDC stream starts at now
=> A update between T1-T4 can be lost
```

Cần snapshot-log boundary có bằng chứng hoặc capture changes trước/đồng thời với scan; không đơn giản lưu `Instant.now()` trước scan rồi giả định mọi nguồn đều có cursor theo timestamp đó.

### 8.3. Không lấy số lượng bản ghi làm bằng chứng hoàn chỉnh

Backfill 5 triệu documents, target có 5 triệu items không chứng minh:

- Đủ source IDs/revisions.
- Không có tombstones/deleted docs còn sống.
- Không có duplicate điểm.
- Đã bắt kịp source watermark.
- ACL/tenant metadata cập nhật.
- Model/index/schema version khớp.

Cần đối chiếu theo ID/revision, source offsets và domain invariants.

## 9. Khi token hết hạn: lịch sử nguồn có thể không còn

Resume tokens không phải “vé quay lại bất cứ lúc nào”. Một số nguồn chỉ giữ lịch sử hữu hạn:

- MongoDB cần oplog còn đủ history để tìm event/time tương ứng.
- Redis Streams có thể bị trim/xóa entries; group còn PEL nhưng payload đã không còn.
- Cassandra built-in CDC cần raw commitlog segments được collector xử lý trước khi vượt storage/retention policy.
- Neo4j CDC cần transaction logs chứa change ID.
- DynamoDB Streams có thời hạn lưu records hữu hạn.

Một lỗi dạng `ResumeTokenExpired` hoặc “cannot find log entry” không nên được xử lý bằng cách **đọc từ hiện tại** rồi báo success: việc đó có thể bỏ qua toàn bộ những sự kiện trong khoảng mất.

### 9.1. Quy trình khi phát hiện gap

```text
1. Stop advancing checkpoint
2. Mark pipeline = GAP_DETECTED / NEEDS_REBUILD
3. Alert + record last valid checkpoint/source identity
4. Stop or quarantine target writes when correctness requires
5. Re-establish source snapshot + log boundary
6. Rebuild/reconcile target generation
7. Replay available changes and verify deletions/ACL
8. Cut over only after quality/coverage/watermark gates
```

### 9.2. Giữ lịch sử nhiều hơn thời gian phục hồi dự kiến

Một ngân sách retention nên lớn hơn:

```text
worst expected downtime
+ maximum backfill duration
+ recovery/replay delay
+ operational investigation window
+ safety margin
```

Dù vậy, retention dài không tạo snapshot tự động và có chi phí lưu trữ. Theo dõi **lag theo thời gian còn trước khi log bị loại**, không chỉ lag theo số events.

## 10. Sơ đồ trạng thái kết nối và phục hồi

```mermaid
stateDiagram-v2
    [*] --> STARTING
    STARTING --> LEASE_ACQUIRED
    LEASE_ACQUIRED --> READING
    READING --> PROCESSING
    PROCESSING --> CHECKPOINTING
    CHECKPOINTING --> READING
    READING --> RETRY_WAIT: resumable I/O error
    PROCESSING --> RETRY_WAIT: transient sink error
    CHECKPOINTING --> RETRY_WAIT: transient checkpoint error
    RETRY_WAIT --> RECONNECTING
    RECONNECTING --> READING: resume succeeds
    RECONNECTING --> GAP_DETECTED: history unavailable
    READING --> STOPPED: shutdown/cancel
    RETRY_WAIT --> PAUSED: retry budget exhausted
    GAP_DETECTED --> REBUILDING
    REBUILDING --> VERIFYING
    VERIFYING --> READING: new validated boundary
    PAUSED --> RECONNECTING: operator approves retry
    STOPPED --> [*]
```

### 10.1. Retry chỉ nên diễn ra khi có căn cứ

- Kết nối bị reset, leader election, timeout đọc: có thể reconnect theo capability driver.
- Cấu hình sai/authentication failure: thường không retry vô hạn; sửa credentials/quyền.
- Invalid token/scope: không thử lại với cùng token vô hạn.
- History trimmed: cần rebuild, không lặp `resumeAfter` mãi.
- Validation/schema incompatibility: tạm dừng/quarantine, không bỏ event.
- Sink write timeout: có thể UNKNOWN, đối soát khi retry.

### 10.2. Không ngủ vô hạn trong một loop

Chọn retry policy có:

- Max attempts hoặc max elapsed budget.
- Exponential backoff và jitter.
- Per-request connect/read/write timeout.
- Shutdown cancellation.
- Circuit breaker hoặc admission control để tránh retry storm.
- Metrics và operator alert khi budget hết.

Nếu nguồn trở lại sau khoảng downtime vượt retention, chỉ retry liên tục khiến lịch sử càng dễ hết hạn.

## 11. Hai lớp tự phục hồi: driver retry và application replay

Một MongoDB driver có thể tự resume một số change stream errors. Kafka Connect/Debezium cũng có offset handling. Nếu application thêm `retryWhen` bên ngoài, phải xác định **ai sở hữu reconnect** và **mốc checkpoint nào** là authoritative.

### 11.1. Driver-level resume không thay app checkpoint

Driver có thể nhớ token trong một cursor/session sống và xử lý failover ngắn. Nhưng khi JVM/pod chết, **state in-memory biến mất**. Application vẫn cần checkpoint durable hoặc connector offset store đáng tin.

### 11.2. Application-level resubscribe có thể chạy lại side effect

Nếu Reactor `Flux` được tạo từ cold change stream publisher:

```java
Flux<ChangeEvent> stream = createChangeStream();

stream.retryWhen(retryPolicy);
```

Retry có thể mở một subscription mới. Nếu checkpoint bị lưu sớm hoặc pipeline có duplicate side effect trước error, hệ có thể mất/nhân events. Nên **tách source subscription, idempotent apply và commit checkpoint**; khi reconnect, đọc checkpoint bền, không dựa vào operator retry tự động để biết “đã xử lý tới đâu”.

### 11.3. Chặn concurrent reconnect sessions

Một retry timer cũ và một supervisor mới có thể cùng mở consumer trên một partition sau network flap. Lease/fencing cùng ownership, cancellation và deadline giúp tránh multiple owners; sink revision/idempotency vẫn là tầng bảo vệ cuối.

## 12. Lưu con trỏ phải kèm bảo vệ theo owner và generation

Một worker có lease epoch 5, worker mới có epoch 6. Nếu worker cũ tỉnh lại và ghi checkpoint cao hơn mà chưa xử lý đủ, có thể làm mất event.

```text
Worker A: epoch=5, lastApplied=E101
A paused; lease expires

Worker B: epoch=6, replay E102 safely
B writes checkpoint E102

A wakes and attempts checkpoint E110
  -> must be rejected due to stale epoch
```

### 12.1. CAS checkpoint

Pseudocode:

```text
UPDATE checkpoint
SET position = :newPosition, updatedAt = now()
WHERE consumer_id = :id
  AND partition_id = :partition
  AND fencing_epoch = :currentEpoch
  AND position = :expectedPreviousPosition
```

Ngoài owner epoch, cần đảm bảo position advance hợp lệ theo **source order**, không so sánh opaque tokens tùy ý. Nếu nguồn không cho so sánh mốc bằng phép toán, sử dụng expected-position equality + serialized worker progress.

### 12.2. Lease expiry không hủy lệnh đã gửi

Worker A có thể gửi sink write trước khi mất lease, rồi response về sau B đã thay nó. Nếu sink không có epoch/revision guard hoặc stable event ID, side effect của A có thể làm hỏng state. Checkpoint CAS bảo vệ **checkpoint**, nhưng không tự bảo vệ **sink**.

### 12.3. Multi-tenant checkpoint isolation

Khóa consumer/partition nên bao source dataset, tenant/scope cần thiết và pipeline version khi đổi semantics. Không để worker tenant B vô tình lấy checkpoint của tenant A, hoặc reusing token từ filter cũ sau khi mở rộng phạm vi watch.

## 13. MongoDB change streams: lưu đúng BSON resume token

MongoDB change streams cho phép ứng dụng Java theo dõi các cập nhật của collection, database hoặc deployment khi cấu hình replica set/sharded cluster đáp ứng yêu cầu. Mỗi change event mang **resume token** ở `_id` của event; Java Driver cung cấp `ChangeStreamDocument.getResumeToken()`.

Ví dụ rút gọn:

```json
{
  "_id": {"_data": "OPAQUE_RESUME_TOKEN"},
  "operationType": "update",
  "ns": {"db": "shop", "coll": "orders"},
  "documentKey": {"_id": "ORDER-701"},
  "updateDescription": {
    "updatedFields": {"status": "PAID"}
  }
}
```

Đây là JSON minh họa, không phải bản EJSON đầy đủ. Token thực tế có thể có các trường BSON khác; **không** suy ra token từ `documentKey._id`, `updatedAt` hoặc giải mã `_data` thành timestamp tùy ý.

### 13.1. Event token và high-watermark

MongoDB có **event resume token** và **post-batch resume token** có thể đại diện một mốc tiến độ khi không có event mới. Một consumer có thể checkpoint high-watermark nếu driver/server hỗ trợ, nhưng chỉ khi **mọi event đứng trước mốc đó đã được áp dụng bền**. Không lấy high-watermark mới khi còn event cũ in-flight rồi coi hoàn tất.

### 13.2. Token phụ thuộc phạm vi watch và options

MongoDB khuyến cáo giữ nguyên scope, pipeline và options của change stream khi resume. Nếu đổi filter, `fullDocument` hoặc source deployment mà vẫn dùng token cũ, có thể gây lỗi hoặc thay đổi tập sự kiện. Lưu `pipelineFingerprint` cùng checkpoint và có protocol rebuild khi thay đổi contract.

### 13.3. BSON round-trip

```java
import org.bson.BsonDocument;

BsonDocument token = event.getResumeToken();
String encoded = token.toJson();
BsonDocument decoded = BsonDocument.parse(encoded);

org.junit.jupiter.api.Assertions.assertEquals(token, decoded);
```

`event` là `ChangeStreamDocument` trong ví dụ kiểm thử. Nên lưu BSON/EJSON đầy đủ (và định dạng/version) hoặc lưu BSON subdocument trong checkpoint collection; không chỉ tách chuỗi `_data` rồi vứt các fields khác.

## 14. MongoDB Java Sync Driver: đọc, ghi đích, checkpoint

Ví dụ Java Sync Driver theo hướng **xử lý tuần tự**:

```java
import com.mongodb.client.MongoCollection;
import com.mongodb.client.MongoChangeStreamCursor;
import com.mongodb.client.ChangeStreamIterable;
import com.mongodb.client.model.changestream.ChangeStreamDocument;
import org.bson.BsonDocument;
import org.bson.Document;

public final class MongoConsumer {
    private final MongoCollection<Document> source;
    private final MongoCheckpointStore checkpoints;
    private final ProjectionSink sink;

    public MongoConsumer(
        MongoCollection<Document> source,
        MongoCheckpointStore checkpoints,
        ProjectionSink sink
    ) {
        this.source = source;
        this.checkpoints = checkpoints;
        this.sink = sink;
    }

    public void consumeUntilStopped(StopSignal stop) {
        String consumerId = "orders-to-search";
        BsonDocument saved = checkpoints.loadToken(consumerId);

        ChangeStreamIterable<Document> watch = source.watch();
        if (saved != null) {
            watch = watch.resumeAfter(saved);
        }

        try (
            MongoChangeStreamCursor<ChangeStreamDocument<Document>> cursor =
                watch.cursor()
        ) {
            while (!stop.isStopped()) {
                var event = cursor.tryNext();

                if (event == null) {
                    // Một lần poll idle, không phải hết lịch sử.
                    continue;
                }

                BsonDocument token = event.getResumeToken();
                if (token == null) {
                    throw new IllegalStateException(
                        "Change event without resume token"
                    );
                }

                sink.applyIdempotently(event);
                checkpoints.saveToken(consumerId, token);
            }
        }
    }
}
```

`MongoCheckpointStore`, `ProjectionSink` và `StopSignal` là interfaces của project. Ví dụ chưa bao gồm retry supervisor, multi-worker lease/fencing, kiểm tra token validity, timeout và runbook xử lý gap.

### 14.1. `tryNext()==null` không có nghĩa luồng đã hoàn tất

Một change stream có thể không có event mới trong lần kiểm tra này nhưng tiếp tục phát ở tương lai. Đừng đánh dấu `COMPLETED` hoặc xóa checkpoint khi query tạm yên lặng.

### 14.2. Đừng ghi token trước sink commit

```java
// Sai: khi sink fail, event đã bị skip sau resumeAfter.
checkpoints.saveToken(consumerId, event.getResumeToken());
sink.applyIdempotently(event);
```

Đúng thứ tự: sink xác nhận bền, rồi checkpoint. Crash ở giữa sẽ làm replay, do đó sink phải dedupe.

### 14.3. Không tự tạo resume token từ đồng hồ Java

Một high-watermark resume token là token do server phát theo protocol. Không tự dùng `Instant.now()` hoặc tự tính mốc từ `clusterTime` nếu không có một giao thức bootstrap/retention được chứng minh.

## 15. MongoDB: `resumeAfter`, `startAfter` và `startAtOperationTime`

| Cách | Ý nghĩa | Dùng khi nào |
| --- | --- | --- |
| `resumeAfter(token)` | Tiếp tục sau event với token | Reconnect thông thường |
| `startAfter(token)` | Khởi tạo stream mới sau event, kể cả sau invalidate | Khi xử lý `invalidate` phù hợp |
| `startAtOperationTime(ts)` | Bắt đầu từ timestamp máy chủ đã định | Bootstrap có lịch sử còn giữ |
| Không có tham số | Bắt đầu theo default của watch | Chỉ khi không cần events lịch sử |

Ba lựa chọn không sử dụng cùng lúc trên một change stream.

### 15.1. Invalidate và collection lifecycle

Nếu collection bị drop/rename, stream có thể phát `invalidate`. Không dùng `resumeAfter` sau token của invalidate event; MongoDB cung cấp `startAfter` để tạo stream mới sau đó. Tuy nhiên việc tiếp tục notification không **tự rebuild projection** từ collection mới: phải xác minh namespace, collection identity, source schema và quyền.

### 15.2. Oplog history phải còn

Token lưu đúng vẫn không giúp nếu MongoDB đã trim oplog history tương ứng. Không đổi sang `startAtOperationTime(now)` để che khoảng mất; đánh dấu `GAP_DETECTED`, chạy snapshot+CDC hoặc reconciliation có bằng chứng.

### 15.3. `fullDocument(UPDATE_LOOKUP)` không phải post-image lịch sử tuyệt đối

Lookup có thể lấy phiên bản document **mới hơn** so với update event đang xử lý. Với pipeline cần mọi state transition, dùng source revision/guard và pre/post-image policy theo khả năng server; đừng coi mỗi `fullDocument` là ảnh chụp chính xác tại thời điểm event.

### 15.4. Driver tự resume không thay checkpoint bền

Java Driver có thể tự resume một số transient change stream errors trong process, nhưng khi JVM/pod chết thì state in-memory biến mất. Checkpoint repository vẫn bắt buộc nếu cần replay sau restart.

## 16. MongoDB Reactive Streams với Reactor: `concatMap`

```java
import com.mongodb.reactivestreams.client.MongoCollection;
import com.mongodb.reactivestreams.client.ChangeStreamPublisher;
import com.mongodb.client.model.changestream.ChangeStreamDocument;
import org.bson.BsonDocument;
import org.bson.Document;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

public Flux<ChangeStreamDocument<Document>> openWatch(
    MongoCollection<Document> source,
    BsonDocument saved
) {
    ChangeStreamPublisher<Document> publisher =
        source.watch();

    if (saved != null) {
        publisher = publisher.resumeAfter(saved);
    }

    return Flux.from(publisher);
}

public Mono<Void> consume(
    Flux<ChangeStreamDocument<Document>> events,
    AsyncSink sink,
    AsyncCheckpointStore checkpoints
) {
    return events.concatMap(event ->
        sink.applyIdempotently(event)
            .then(checkpoints.persist(
                event.getResumeToken()
            ))
    ).then();
}
```

`AsyncSink` và `AsyncCheckpointStore` trả `Mono<Void>`; đây là skeleton composition. Change stream dài hạn thường không `onComplete` tự nhiên; worker phải có shutdown/cancel/reconnect supervisor.

### 16.1. Vì sao `concatMap`?

Nó giữ thứ tự xử lý và checkpoint trong một subscription. `flatMap` không giới hạn có thể ghi checkpoint của event E105 trước khi E103 hoàn tất. Khi cần xử lý song song, phải quản lý **contiguous completed prefix** và phân vùng event, không chỉ chọn offset lớn nhất.

### 16.2. Reload checkpoint khi reconnect

Một `Flux` được tạo từ token E100 rồi `retryWhen` có thể retry bằng token **E100** dù đã checkpoint E150. Supervisor nên load checkpoint bền sau mỗi disconnect rồi tạo **một publisher mới**, và dừng/rebuild khi token invalid hoặc lịch sử đã hết.

## 17. MongoDB restore, schema changes và poison events

Khi database được restore, collection bị thay thế, watch pipeline đổi hoặc source incarnation khác, một token cũ có thể không còn hợp lệ. Phải xác minh token/scope, giữ checkpoint để điều tra, và chọn bootstrap lại khi cần.

Một event có schema mới hoặc codec lỗi có thể khiến worker liên tục fail ở cùng token. Không tự “skip event và tiến checkpoint” nếu chưa có chính sách xử lý poison event:

1. Quarantine raw event/metadata an toàn.
2. Ghi nguyên nhân và evidence durable.
3. Quyết định retry sau sửa code/schema, hoặc skip được phê duyệt.
4. Chỉ tiến checkpoint sau quyết định và business reconciliation.

Nếu chỉ `onErrorResume(e -> Mono.empty())` cho mọi lỗi codec, pipeline có thể mất events mà monitoring không phát hiện.

## 18. Redis Streams: ID, group offset và Pending Entries List

Trong Redis Streams consumer groups, cần phân biệt:

- **Stream entry ID** `milliseconds-sequence` do `XADD` sinh ra.
- **Group last-delivered ID** do Redis quản lý.
- **PEL (Pending Entries List)** chứa entry đã giao nhưng chưa `XACK`.
- **Consumer owner** đang phụ trách entry.
- **Sink ledger** ghi business event nào đã apply.
- **`XAUTOCLAIM` cursor** là mốc quét PEL, không phải source checkpoint.

### 18.1. Group bắt đầu từ đâu?

```redis
XGROUP CREATE orders-events orders-projector $ MKSTREAM
```

`$` bắt đầu từ stream tail hiện tại, không tự xử lý những entries cũ. Nếu muốn duyệt lịch sử còn giữ:

```redis
XGROUP CREATE orders-events orders-projector 0-0 MKSTREAM
```

Nếu xây projection mới, chọn start boundary bằng snapshot+stream protocol thay vì mặc định `$` và bỏ dữ liệu cũ.

### 18.2. `XREADGROUP ... >` không lấy pending cũ

```redis
XREADGROUP GROUP orders-projector consumer-A COUNT 10 BLOCK 2000 STREAMS orders-events >
```

`>` thường lấy những entries **chưa từng được giao** cho group; không tự lấy pending của pod đã chết. Với Redis versions mới có tùy chọn claim khác, phải kiểm tra capability.

### 18.3. Pending ≠ processed

Một entry trong PEL có thể chưa được sink áp dụng, hoặc đã áp dụng nhưng ACK mất. `XACK` phải dựa trên durable sink success, không chỉ dựa trên event đã được delivered.

## 19. Redis Streams: ACK sau sink commit

```mermaid
sequenceDiagram
    participant R as Redis Stream PEL
    participant W as Java consumer
    participant D as Projection sink
    R-->>W: XREADGROUP E101
    W->>D: applyIdempotently(E101)
    D-->>W: durable ACK
    W->>R: XACK E101
    R-->>W: removed from PEL
```

```redis
XACK orders-events orders-projector 1795953600000-0
```

`XACK` xóa ID khỏi **PEL**, không xóa entry khỏi Redis Stream. Trim/`XDEL` là thao tác khác và có thể làm payload biến mất trước khi consumer xử lý.

### 19.1. Crash sau sink commit, trước ACK

Event có thể được reclaim và xử lý lại. Sink idempotency theo event ID/revision giúp không tạo double-effect; sau khi xác minh ALREADY_APPLIED, consumer mới có thể ACK.

### 19.2. ACK trước sink commit gây data loss

```text
XREADGROUP E101
XACK E101
sink.apply(E101) -> failure
```

PEL không còn E101. Nếu không có một durable log/ledger khác, không thể đơn giản recover entry. `NOACK` chỉ nên dùng khi nghiệp vụ chấp nhận occasional loss.

### 19.3. XACK trả 0 cần kiểm tra

XACK có thể trả 0 khi ID không nằm trong PEL, ví dụ đã ACK hoặc không tồn tại. Không map mọi trường hợp thành lỗi kết nối rồi retry business mutation mù; tra group/sink state.

## 20. Redis pending recovery: `XPENDING` và `XAUTOCLAIM`

Một consumer đọc pending entries của **chính nó** bằng ID `0`:

```redis
XREADGROUP GROUP orders-projector consumer-A STREAMS orders-events 0
```

Nếu pod mới consumer-B thay consumer-A đã chết, dùng claim/reclaim:

```redis
XPENDING orders-events orders-projector
XAUTOCLAIM orders-events orders-projector consumer-B 60000 0-0 COUNT 100
```

`XAUTOCLAIM` (Redis 6.2+) chọn entries pending đủ idle, chuyển ownership và trả cursor để quét tiếp. Cursor trả `0-0` nghĩa là kết thúc **lượt quét**, không chứng minh không còn pending mới đủ điều kiện ở lần sau.

### 20.1. Claim sớm gây concurrent processing

Nếu A đang xử lý E101 lâu nhưng B claim sau min-idle-time quá ngắn, A/B có thể cùng apply E101. Min-idle và lease settings giảm trùng, nhưng **không thay sink idempotency**.

### 20.2. Trim/DEL entries trong PEL

Nếu Redis Stream bị trim, một PEL entry có thể không còn payload. Redis versions hỗ trợ cleanup các IDs thiếu khi reclaim; **không suy rằng cleanup PEL = business event đã xử lý**. Phải quan sát missing history và reconcile với source/ledger có thẩm quyền.

### 20.3. Redis versions có recovery syntax khác nhau

Tính năng `XREADGROUP CLAIM`/`XNACK` được bổ sung ở các dòng Redis mới. Không copy cú pháp mới cho Redis 6/7; pin version và kiểm tra API.

## 21. Java Spring Data Redis: read, apply, ACK

Một worker dùng Spring Data Redis blocking template (không chạy trên event-loop):

```java
import java.time.Duration;
import java.util.List;
import org.springframework.data.redis.connection.stream.*;
import org.springframework.data.redis.core.StringRedisTemplate;

public final class RedisGroupConsumer {
    private final StringRedisTemplate redis;
    private final ProjectionSink sink;

    public RedisGroupConsumer(
        StringRedisTemplate redis,
        ProjectionSink sink
    ) {
        this.redis = redis;
        this.sink = sink;
    }

    public void pollOneBatch() {
        String stream = "orders-events";
        String group = "orders-projector";

        List<MapRecord<String, Object, Object>> batch =
            redis.opsForStream().read(
                Consumer.from(group, "consumer-A"),
                StreamReadOptions.empty()
                    .count(10)
                    .block(Duration.ofSeconds(2)),
                StreamOffset.create(
                    stream, ReadOffset.lastConsumed()
                )
            );

        if (batch == null) {
            return;
        }

        for (var record : batch) {
            sink.applyIdempotently(record);
            redis.opsForStream().acknowledge(
                stream, group, record.getId()
            );
        }
    }
}
```

`ReadOffset.lastConsumed()` và group có mapping theo Spring Data Redis/Redis protocol; kiểm chứng đúng phiên bản dependency. Code chưa có pending recovery, grace shutdown, lease, error mapping hay retries. Nếu dùng Spring ReactiveRedisTemplate, không bridge blocking code trực tiếp lên Netty event loop.

### 21.1. Startup và kiểm tra pending

- Query PEL để biết backlog.
- Claim entries thuộc consumer cũ sau idle threshold.
- Apply idempotently + ACK.
- Tiếp tục đọc entries mới.
- Lặp pending recovery định kỳ, không chỉ một lần lúc startup.

### 21.2. Giữ stream history phù hợp

Nếu `XTRIM` xóa E101 khi PEL chưa được áp dụng, recovery không tạo lại payload đã mất. Retention, persistence/replication và max memory policy phải phù hợp recovery budget.

## 22. Cassandra CDC: checkpoint thuộc commitlog collector, không phải CQL paging

Apache Cassandra built-in Change Data Capture hoạt động qua **commitlog segments** và khu vực `cdc_raw` trong cấu hình được hỗ trợ. Không có một API CQL chung kiểu `WATCH table RESUME AFTER token` như MongoDB.

Một collector phải biết:

```text
source cluster/node identity
CDC-enabled keyspace.table
commitlog segment ID
position within segment
source mutation/event identity
schema/decoder version
applied sink checkpoint
lease owner/fencing epoch
```

Định dạng vị trí thực phụ thuộc collector/connector, không phải một số offset global trên toàn cluster.

### 22.1. Mỗi node có lịch sử thấp tầng của chính nó

Cassandra có nhiều nodes/replicas; một logical mutation có thể xuất hiện trên nhiều commitlogs tùy replication/connector. Không lấy thứ tự file segment của node A để suy thứ tự mutation toàn cluster, và không tin source CDC tự dedupe theo business event ID.

### 22.2. Khi dọn `cdc_raw`?

Nếu collector xóa segment sau khi **đọc** nhưng trước khi sink commit, crash có thể làm mất replay. Nếu không dọn, CDC disk quota tăng; Cassandra có thể **từ chối writes đối với CDC-enabled tables** khi không còn capacity theo cấu hình.

Một runbook phải có cả:

- Giới hạn dung lượng và cảnh báo CDC directory.
- Retention/backlog budget so với tốc độ consumer.
- Durable collector checkpoint và sink ACK.
- Quy trình xóa segment an toàn.
- Phục hồi khi segment thiếu/damaged.
- Test schema change và tombstones.

### 22.3. CQL paging state không phải CDC cursor

`AsyncResultSet.fetchNextPage()` hoặc `PagingState` là vị trí trong một query result, không đại diện log mutation. Nó không bảo đảm snapshot từ đầu tới cuối khi nguồn có concurrent writes, và không có chức năng resume CDC event history.

### 22.4. Connector riêng có contract riêng

Nếu dùng một collector kiểu DataStax CDC, Debezium hoặc tự đẩy commitlogs vào Kafka, **offset store của connector** trở thành tầng đáng tin tương ứng. Không tự dựng token bằng timestamp Java và ghi đè offset do connector quản lý.

## 23. Neo4j CDC: change ID khác transaction bookmark

Neo4j CDC cung cấp procedures trên các edition/deployment/version được hỗ trợ, trả **opaque change identifiers**. Change ID gắn với một database cụ thể.

```cypher
CALL db.cdc.earliest()
```

Lấy earliest change ID còn khả dụng.

```cypher
CALL db.cdc.current()
```

Lấy current change ID theo semantics của procedure.

```cypher
CALL db.cdc.query($from)
YIELD id, txId, seq, metadata, event
RETURN id, txId, seq, metadata, event
LIMIT $limit
```

`db.cdc.query` trả changes **sau** `from`. Khi sink applied một event, lưu `id` được trả về; không tự parse thành timestamp/transaction counter để tính ID tiếp.

### 23.1. Java query và lưu ID

```java
try (var session = driver.session(
    org.neo4j.driver.SessionConfig.forDatabase("neo4j")
)) {
    var records = session.executeRead(tx ->
        tx.run("""
            CALL db.cdc.query($from)
            YIELD id, txId, seq, event
            RETURN id, txId, seq, event
            LIMIT $limit
            """,
            java.util.Map.of(
                "from", lastCommittedId,
                "limit", 100
            )
        ).list()
    );

    for (var row : records) {
        String changeId = row.get("id").asString();
        sink.applyIdempotently(row);
        checkpoints.saveNeo4j("graph-to-index", changeId);
    }
}
```

Code minh họa, chưa có polling, retry supervisor, stream initialization, lease/fencing, batching. Nếu `lastCommittedId` là null, chọn boundary theo `db.cdc.earliest/current` hoặc snapshot+CDC protocol; không tự truyền null rồi coi đã lấy đủ lịch sử.

### 23.2. Retention và backup restore

Khi transaction logs chứa change ID đã bị dọn, CDC có thể báo `ScanFailure`/`InvalidIdentifier`. Change ID từ database A không dùng cho B; restore backup có thể thay incarnation. Không reset sang `db.cdc.current()` để “khởi động lại nhanh” rồi bỏ qua changes.

### 23.3. Bookmark ≠ change ID

Neo4j bookmark giúp giữ causal consistency giữa transactions. CDC change ID định vị event stream. Dùng bookmark làm tham số `from` của `db.cdc.query` là sai.

### 23.4. CDC không clone metadata nguyên dạng

CDC phù hợp đồng bộ sự kiện nodes/relationships, không tái tạo toàn bộ database metadata/internal IDs trong mọi trường hợp. Nếu cần exact copy, backup/cluster/restore có contract khác.

## 24. DynamoDB Streams: per-shard checkpoint, iterator ngắn hạn

DynamoDB Streams bổ sung ví dụ managed CDC. Consumer phải:

1. Khám phá shards theo stream ARN.
2. Lấy shard iterator ở vị trí phù hợp.
3. `GetRecords` để nhận batch.
4. Áp dụng sink/ledger bền.
5. Lưu **sequence number đã applied** theo shard.
6. Theo dõi closed/child shards và tiếp tục đọc.
7. Xử lý iterator expiry bằng cách lấy iterator mới.

### 24.1. Shard iterator không phải durable checkpoint

Shard iterator có thời hạn. Không lưu iterator làm resume token qua downtime dài; lưu stream identity, shard ID, last successfully applied sequence number. Khi hồi phục, tạo iterator mới tại `AFTER_SEQUENCE_NUMBER` hoặc chiến lược equivalent theo contract, không tự tạo sequence number từ timestamp.

### 24.2. Retention chỉ 24 giờ

DynamoDB Streams giữ events trong khoảng **24 giờ**; records cũ hơn có thể bị trim. Nếu worker mất kết nối dài hơn cửa sổ, cần rebuild/reconcile từ bảng nguồn hoặc một log bền khác—không thể replay history đã mất chỉ vì vẫn có checkpoint.

### 24.3. Không có offset global cho mọi shards

Shards có sequence order riêng, có thể split/close và sinh child shards. Một `lastSequenceNumber` duy nhất cho cả table không đủ. Giữ per-shard offsets, lineage và owner checkpoint để không bỏ shard mới.

### 24.4. Table scan pagination không thay stream sequence

`LastEvaluatedKey`/`ExclusiveStartKey` của Query/Scan là vị trí duyệt data, không phải event sequence và không tạo snapshot nhất quán của cả bảng. Bootstrap+stream cần giao thức ghép hai nguồn quan sát khác nhau.

## 25. Debezium/Kafka Connect: tách source offset khỏi sink consumer offset

Một kiến trúc thường có hai giai đoạn:

```mermaid
flowchart LR
    S[("MongoDB / Cassandra / Database")] --> C["CDC connector"]
    C --> K[("Kafka topics")]
    K --> W["Java projection consumer"]
    W --> D[("Redis / Neo4j / Search")]
    C --> O1["Connector offset store"]
    W --> O2["Consumer group offset / checkpoint"]
```

**Hai offsets không đồng nghĩa**:

- Connector offset biểu thị tiến độ source capture thành Kafka theo protocol của connector.
- Java consumer offset biểu thị tiến độ xử lý Kafka records ở sink.

Nếu connector đã publish event E101 vào Kafka nhưng Java chưa apply, consumer offset không được advance qua E101.

### 25.1. Kafka Connect flush interval và replay

Một connector có thể phát events sau last flushed offset nhưng crash trước khi durable offset mới được ghi. Sau restart, connector có thể emit lại một số events. Đây là lý do **at-least-once downstream processing** và sink idempotency vẫn quan trọng.

### 25.2. Debezium MongoDB source metadata

Ở các phiên bản Debezium tương ứng, event metadata có thể mang `source.resume_token` của MongoDB dưới dạng Extended JSON, trong khi connector lưu internal offset theo format riêng. Không sửa/parse tùy tiện internal offset Kafka Connect rồi coi nó như một MongoDB driver token.

Các snapshot read events không nhất thiết có resume token riêng cho mỗi document như change-stream event; connector có giao thức snapshot boundary của nó. Không coi null token trên snapshot record là “metadata bị mất”.

### 25.3. Commit Kafka consumer offset sau sink durability

Một consumer processing model:

```text
poll Kafka partition P, offset 100
apply idempotently to sink
receive durable ACK
commit offset 101 as next position
```

Nếu consumer group coordinator giao lại partition do rebalance, worker cũ phải dừng và không advance checkpoint/side effects trái owner; event replay vẫn phải an toàn.

### 25.4. Một Kafka topic nhiều partitions không có global order

Ordering trong Kafka theo partition. Nếu cần giữ thứ tự cập nhật của cùng aggregate, chọn key/partitioning nhất quán và revision guard. Không trộn offsets từ P0/P1 thành max global.

## 26. Thiết kế Java: tách `SourcePosition`, `EventId` và `Checkpoint`

Một interface đa nguồn không nên giả vờ mọi position là `long`.

```java
public sealed interface SourcePosition
        permits MongoPosition, RedisPosition, Neo4jPosition,
                CassandraPosition, DynamoShardPosition {}

public record MongoPosition(
    org.bson.BsonDocument token
) implements SourcePosition {}

public record RedisPosition(
    String stream,
    String entryId
) implements SourcePosition {}

public record Neo4jPosition(
    String database,
    String changeId
) implements SourcePosition {}

public record CassandraPosition(
    String nodeId,
    String segment,
    long byteOffset
) implements SourcePosition {}

public record DynamoShardPosition(
    String streamArn,
    String shardId,
    String sequenceNumber
) implements SourcePosition {}
```

**Ý tưởng thiết kế**: dùng sealed types để ngăn truyền nhầm token giữa adapters. Nó không cố định serialization format cho connector thật—ví dụ Cassandra connector có thể dùng offset schema khác byte offset.

### 26.1. Một envelope sự kiện chuẩn hóa có provenance

```java
public record ChangeEnvelope<T>(
    String sourceName,
    String partitionKey,
    String eventId,
    String entityId,
    long entityRevision,
    String operationType,
    SourcePosition position,
    T payload
) {}
```

Nếu nguồn không có `entityRevision`, không tùy tiện lấy timestamp local thay thế. Cần source-specific ordering/operation identity hoặc source snapshot/fence ở tầng ứng dụng. `eventId` phải ổn định qua replay.

### 26.2. Tách source reader và sink writer

```java
public interface ChangeSource<T> {
    reactor.core.publisher.Flux<ChangeEnvelope<T>> streamFrom(
        SourcePosition checkpoint
    );
}

public interface ProjectionWriter<T> {
    reactor.core.publisher.Mono<ApplyOutcome> applyIdempotently(
        ChangeEnvelope<T> event
    );
}

public interface CheckpointStore {
    reactor.core.publisher.Mono<Checkpoint> load(
        String consumerId,
        String partitionId
    );

    reactor.core.publisher.Mono<Checkpoint> persistApplied(
        Checkpoint expected,
        SourcePosition newAppliedPosition
    );
}

public enum ApplyOutcome {
    APPLIED,
    ALREADY_APPLIED,
    REJECTED_REQUIRES_REPAIR
}
```

`Checkpoint` là type ứng dụng chứa source identity, current position, fencing epoch và audit metadata. `persistApplied` phải có **CAS/fencing semantics** thay vì blind overwrite khi chạy multi-instance, và trả lại **Checkpoint mới đã commit** để worker sử dụng làm expected state của event tiếp theo.

### 26.3. Giao diện không tạo ra guarantees giống nhau

`ChangeSource.streamFrom` phải có implementation riêng cho MongoDB token, Redis group PEL, Neo4j CDC, Cassandra collector hoặc Kafka offsets; không suy một `Flux` chung nghĩa là mọi source có cùng retry/resume behavior.

## 27. Java Reactor pipeline: commit thứ tự trong một partition

Với một partition do **một subscription/worker sở hữu**, ví dụ xử lý tuần tự và giữ checkpoint mới nhất:

```java
public Mono<Void> runPartition(
    String consumerId,
    String partitionId
) {
    return checkpointStore.load(consumerId, partitionId)
        .flatMapMany(initial ->
            Flux.defer(() -> {
                // State chỉ thuộc subscription này.
                var progress =
                    new java.util.concurrent.atomic.AtomicReference<>(initial);

                return changeSource.streamFrom(initial.position())
                    .concatMap(event ->
                        projectionWriter.applyIdempotently(event)
                            .flatMap(outcome -> {
                                if (outcome ==
                                        ApplyOutcome.REJECTED_REQUIRES_REPAIR) {
                                    return Mono.<Checkpoint>error(
                                        new IllegalStateException(
                                            "Repair required"
                                        )
                                    );
                                }

                                Checkpoint expected = progress.get();
                                return checkpointStore.persistApplied(
                                        expected,
                                        event.position()
                                    )
                                    .doOnNext(progress::set);
                            })
                    );
            })
        )
        .then();
}
```

**Quan trọng:** `concatMap` giữ các cập nhật `progress` theo thứ tự trong subscription này; sau mỗi `persistApplied` thành công, giá trị expected cho event tiếp theo được lấy từ **checkpoint vừa được lưu**, không phải initial checkpoint. Code vẫn chỉ là skeleton: phải có lease/fencing, kiểm tra source identity, driver cleanup, reconnect supervisor và CAS ở checkpoint store. Không chia `progress` cho nhiều partitions/subscriptions hoặc đổi sang `flatMap` đồng thời rồi giả định thứ tự vẫn đúng.

### 27.1. Một stateful consumer đúng hơn

Pseudocode rõ ý định:

```text
checkpoint = checkpointStore.load()
while lease remains valid:
    event = source.nextAfter(checkpoint.position)
    outcome = sink.applyIdempotently(event)
    if outcome is APPLIED or ALREADY_APPLIED:
        checkpoint = checkpointStore.advanceCAS(
            expected = checkpoint,
            newPosition = event.position
        )
    else:
        pause and require repair
```

Với Reactor có thể implement bằng state carrier trong `concatMap` hoặc một actor/partition worker có serialized state. Không làm shared mutable `AtomicReference` rồi chạy `flatMap` concurrent mà mất kiểm soát thứ tự.

### 27.2. Đừng gọi `subscribe()` nội bộ rồi ACK ngay

```java
// SAI: subscribe là fire-and-forget.
sink.applyIdempotently(event).subscribe();
return checkpointStore.persistApplied(
    currentCheckpoint, event.position()
);
```

`persistApplied` có thể hoàn tất trước write. Đúng là **compose publishers** bằng `then(...)`, không subscribe riêng khiến lifecycle tách khỏi checkpoint.

### 27.3. Source reconnect cần reload state

Với `retryWhen` thông thường, upstream resubscribe có thể bắt đầu tại token đã capture trước. Một supervisor nên:

1. Catch lỗi được phép retry.
2. Cancel/close source subscription cũ.
3. Bounded backoff/jitter.
4. **Reload persisted checkpoint**, kiểm tra lease/epoch.
5. Mở stream mới tại mốc phù hợp.
6. Dedupe mọi event được phát lại.

## 28. Transactional checkpointing và fencing trong cùng sink

Nếu sink là MongoDB, một transaction có thể cập nhật projection và checkpoint collection **trong cùng MongoDB transaction** theo deployment support. Pseudocode:

```text
begin MongoDB transaction
  UPSERT projection entity with sourceRevision guard
  INSERT/VERIFY operation ledger eventId
  CAS checkpoint:
    sourceId + partitionId + ownerEpoch + previousToken
    -> newToken
commit
```

Nếu commit ACK mất, chỉ có thể xác minh qua ledger/checkpoint, không đơn giản coi rollback. Transaction size/lifetime, write conflicts và multi-document transaction constraints phải được kiểm tra.

### 28.1. Không đòi một transaction chung giữa nhiều NoSQL

Khi MongoDB là source, Neo4j là projection và Redis là checkpoint:

```text
Mongo CDC -> Neo4j apply -> Redis checkpoint
```

Không có transaction ACID chung mặc định. Dùng idempotent Neo4j `MERGE`/uniqueness/operation ledger, Redis checkpoint có persistence/lease, và reconcile khi một phase fail.

### 28.2. Outbox pattern giúp liên kết source write với event

Nếu application trực tiếp kiểm soát source writes, có thể tạo business record + outbox event trong cùng transaction của **source database**. Connector đọc outbox và fan-out; điều này giảm dual-write gap giữa source record và event creation.

Tuy vậy outbox chưa làm consumer Kafka/Redis/Neo4j exactly-once. Downstream vẫn cần idempotency/ack discipline.

### 28.3. Dedupe ledger cần retention

Một operation ID có thể được retry sau nhiều ngày. Nếu dedupe ledger bị xóa trước cửa sổ replay tối đa, event cũ có thể được áp dụng lần nữa. Chọn retention dựa trên source history, queue redelivery, DR/rebuild và business requirements.

## 29. Xử lý disconnect: ai quyết định thời điểm thử lại?

Một chiến lược reconnect nên có:

| Loại lỗi | Retry? | Cần làm gì trước resume? |
| --- | --- | --- |
| Connection reset/read timeout | Có thể, bounded | Close cursor, reload checkpoint |
| Primary failover/election | Có thể, driver-aware | Kiểm tra owner/source identity |
| Auth expired | Sau refresh credentials | Không bỏ qua security |
| Permission revoked | Không mù | Sửa IAM/role |
| Invalid token/source scope | Không | Dừng và điều tra/bootstrap |
| History trimmed | Không replay từ mốc cũ | Gap/reconciliation/rebuild |
| Sink throttled/transient 5xx | Có thể | Idempotency, bounded backoff |
| Sink validation/schema fail | Không mù | Quarantine/repair |
| Checkpoint CAS stale owner | Không | Release ownership/reload lease |
| Write timeout after send | Outcome UNKNOWN | Reconcile eventId/revision |

### 29.1. Retry budget phải nhỏ hơn retention risk

Nếu event log chỉ giữ một ngày, một reconnect loop thử lại theo cùng lỗi suốt 36 giờ khiến history biến mất. Sau số lần/time budget, pipeline nên **pause và alert**, không im lặng “đang retry” vĩnh viễn.

### 29.2. Tránh retry storm khi source hồi phục

100 pods cùng reconnect vào MongoDB/Redis có thể gây đột biến tải. Dùng exponential backoff+jitter, giới hạn connection attempts và resource pools; rate limit cleanup/recreation để không làm tăng backlog.

### 29.3. Circuit breaker không xóa backlog

Breaker giúp bảo vệ tài nguyên khi sink unavailable nhưng source retention vẫn trôi. Khi breaker mở quá lâu, phải cảnh báo **remaining retention headroom** và quyết định chuyển sang durable buffer hoặc rebuild.

## 30. Hủy subscription, shutdown và source cursor lifecycle

Một `Flux` đang chạy có thể bị cancel khi:

- Pod nhận SIGTERM.
- Worker mất lease.
- Circuit breaker/supervisor ngừng source.
- HTTP client disconnect.
- Reactor timeout operator chuyển sang fallback.

**Cancel** là yêu cầu dừng đọc/chạy tiếp, không chứng minh lệnh ghi đã gửi bị rollback.

### 30.1. Graceful shutdown đúng thứ tự

```text
STOP accepting new work
STOP fetching source batches
DRAIN in-flight operations within deadline
VERIFY durable sink acknowledgments
ADVANCE contiguous checkpoints
ACK source pending entries if protocol requires
CLOSE source cursor/session
RELEASE lease/ownership
EXIT
```

Nếu deadline tới trước khi hết in-flight, giữ checkpoint cũ và cho replay; không advance mốc chỉ để shutdown “sạch”.

### 30.2. HTTP subscriber không nên sở hữu durable CDC worker

Một SSE subscription phục vụ UI có thể bị cancel khi browser đóng tab. Nếu CDC worker chỉ chạy trong `GET /events` response, user disconnect có thể làm dừng đồng bộ nghiệp vụ. Tách worker/source processor có lifecycle riêng khỏi luồng hiển thị.

### 30.3. Resource cleanup thuộc cả ba đường

Với Reactor, `usingWhen` có thể quản lý cleanup async cho complete/error/cancel; `doFinally` ghi outcome. Cần test:

- Query cursor đóng sau error.
- Retry không giữ cursor cũ song song.
- Session/connection lease trả về pool.
- Pending events chưa applied vẫn có thể replay.
- Lease không được release trước khi hoàn tất/abandon in-flight sink calls theo policy.

## 31. Thứ tự per-key, tombstones và version guard

CDC không chỉ cần “mỗi event được thấy”, mà còn cần áp dụng **đúng version**.

```text
E100: order-701 revision 10 -> PENDING
E101: order-701 revision 11 -> PAID
E102: order-701 revision 12 -> DELETED
```

Nếu E102 được apply trước nhưng E101 retry sau, một sink đơn giản `upsert(status=PAID)` có thể hồi sinh record đã xóa. Cần:

- Version monotonic authoritative.
- Per-key ordered processing hoặc atomic revision CAS.
- Tombstone/deletion ledger với version.
- Idempotency key stable.
- Query filter loại deleted revisions.

### 31.1. Không dùng wall-clock thay source revision tùy ý

Nhiều nguồn/hosts có clock skew. `Instant.now()` của worker không bảo đảm E101 xảy ra trước E102. Nếu source không có revision, chọn một sequence/protocol có chứng minh ordering, hoặc coi conflict cần reconciliation.

### 31.2. Độ bao phủ checkpoint khác correctness của materialized view

Một worker có thể checkpoint E102 trong khi sink vẫn chứa `PAID` vì đã bỏ qua delete handler. Checkpoint hợp lệ ở mức xử lý không chứng minh business projection đúng; thêm audit/invariant tests:

```text
source says DELETED rev12
target must not expose order-701
ledger must report applied rev12
```

### 31.3. Rebuild không được làm revive deleted content

Trong snapshot+CDC, một backfill worker có thể đang embed/index revision cũ khi delete event mới đã xử lý. Revision fence và deletion ledger phải áp dụng cả trong giai đoạn dựng index mới, không chỉ steady-state.

## 32. Vận hành đa consumer: lease, rebalance và ownership

Khi scale 10 workers cho 100 partitions, cần quản lý:

- Phân công partition cho owner.
- Lease timeout/heartbeat.
- Fencing epoch tăng khi đổi owner.
- In-flight drain và checkpoint commit.
- Rebalance safe handoff.
- Quy tắc tránh two-active writers.
- Idempotency và source revision guards.

### 32.1. Rebalance là một loại disconnect bình thường

Kafka consumer group rebalance, Redis worker replacement hay shard reassignment đều làm ownership đổi. Không log tất cả như “database corruption”; nhưng cần chắc chắn owner cũ không checkpoint trái epoch.

### 32.2. Lease phải có fencing

```text
worker A epoch=20
  paused for GC
lease expires
worker B epoch=21
  commits E201

A wakes with E210 and stale epoch 20
  checkpoint must reject
  sink writes must be fenced or idempotent
```

Một distributed lock không có fencing vẫn có thể để owner cũ thực hiện write muộn.

### 32.3. Không tách ownership khỏi sink correctness

Checkpoint CAS ngăn mốc tiến sai, nhưng nếu sink đã nhận write cũ thì business state vẫn có thể bị ghi lùi. Có thêm source revision CAS, deterministic event IDs, hoặc single-writer ownership được enforcement tại sink.

## 33. Bảo mật checkpoint và phục hồi

Một resume token/offset có thể chứa metadata nguồn; một checkpoint có thể tiết lộ tenant/source identity hoặc gắn với quyền đọc dữ liệu. Cần:

- Mã hóa connection và checkpoint storage.
- Giới hạn quyền đọc/sửa checkpoint cho đúng service role.
- Không đưa raw tokens vào URL công khai/metrics labels.
- Validate source scope, tenant và pipeline fingerprint trước resume.
- Audit những lần reset/rebuild/chuyển owner.
- Không tự thực hiện `start at latest` để che permission errors.
- Khi xóa dữ liệu theo yêu cầu riêng tư, bảo đảm replay không hồi sinh tài liệu đã bị thu hồi.
- Phân biệt checkpoint corruption và invalid credentials; không ghi đè checkpoint để tự “sửa”.

### 33.1. Không xem token là credential nhưng vẫn bảo vệ

Token có thể không đủ để truy cập nguồn khi không có IAM/DB credentials, nhưng nó có thể làm lộ thông tin môi trường hoặc giúp hướng truy vấn; xử lý như operational secret/metadata có ACL, không public.

### 33.2. Kiểm soát tenant trong retry

Một worker đọc checkpoint tenant A rồi retry request với context tenant B vì mutable global state có thể làm sink/cursor truy xuất sai dữ liệu. Lấy tenant từ principal/job manifest được tin cậy và gắn vào checkpoint key + query/filter ở mọi lần reconnect.

## 34. Quan sát tiến độ bằng chỉ số nào?

| Nhóm | Metric gợi ý | Ý nghĩa |
| --- | --- | --- |
| Source ingest | `events_read_total` | Đã nhận bao nhiêu events |
| Sink application | `events_applied_total` | Bao nhiêu effect bền |
| Duplicate detection | `events_already_applied_total` | Replay/idempotency |
| Checkpoint | `checkpoint_committed_total` | Mốc đã advance |
| Last applied | `applied_source_position` (opaque trong log) | Mốc bền theo partition |
| Lag | `cdc_lag_seconds` / source sequence delta | Nguy cơ vượt retention |
| Retention | `history_headroom_seconds` | Còn bao lâu trước trim |
| Reconnect | `reconnect_attempts_total` | Chất lượng kết nối |
| Retry | `retry_budget_exhausted_total` | Cần operator |
| Gap | `source_gap_detected_total` | Phải rebuild |
| PEL | `redis_pending_entries` | Entries chưa XACK |
| Cassandra CDC | `cdc_raw_bytes` | Nguy cơ chặn writes |
| Lease | `stale_fencing_attempts_total` | Hai owners tranh chấp |
| Security | `cursor_scope_mismatch_total` | Sai tenant/source/pipeline |
| Deletions | `tombstone_application_lag` | Rủi ro dữ liệu bị hồi sinh |
| Outcome unknown | `write_unknown_total` | Cần reconciliation |

### 34.1. Không dùng token raw làm label

Opaque resume tokens có cardinality lớn và có thể nhạy cảm. Metric labels nên dùng store, partition class, operation type, error class, deployment; token chi tiết ở secured logs/traces khi thực sự cần.

### 34.2. Theo dõi retention headroom

Một pipeline vẫn “running” nhưng applied lag 22 giờ trong DynamoDB Streams 24 giờ là cảnh báo nghiêm trọng. Đo headroom dựa trên source retention, throughput tiêu thụ và checkpoint đã applied, không chỉ đếm số reconnects.

### 34.3. Xác minh kết quả bằng reconciliation

Không chỉ dựa vào counters pipeline:

- Số source entities eligible vs target distinct IDs.
- Revision watermark đã applied.
- Tombstones/deletes đã phản ánh.
- Không thiếu events qua từng partition.
- No duplicate business side effects.
- ACL/tenant invariants.
- Tỷ lệ poison/DLQ unresolved.

## 35. Ma trận kiểm thử gián đoạn kết nối và checkpoint

Một unit test chỉ chứng minh `sink.applyIdempotently` được gọi chưa đủ. Cần kiểm thử từng khoảng thời gian trong vòng đời một event.

| Mã | Fault/điều kiện | Kết quả phải chứng minh |
| --- | --- | --- |
| T01 | Consumer chưa nhận event thì crash | Restart từ last committed checkpoint |
| T02 | Đã nhận E101, crash trước sink call | E101 được replay |
| T03 | Sink call gửi đi, response mất trước ACK | UNKNOWN; idempotency/reconcile |
| T04 | Sink commit, checkpoint chưa ghi | E101 replay nhưng không double effect |
| T05 | Checkpoint commit, Redis XACK chưa gọi | E101 pending/reclaim, dedupe rồi ACK |
| T06 | Redis XACK trước sink write | Test phát hiện thiết kế mất event, sửa thứ tự |
| T07 | MongoDB watch không có event trong một poll | Không coi là stream complete |
| T08 | MongoDB resumeAfter token hợp lệ | Nhận events sau checkpoint |
| T09 | MongoDB invalidate event | Không dùng resumeAfter qua invalidate |
| T10 | Mongo oplog không còn token | GAP_DETECTED, không start from now |
| T11 | Mongo watch pipeline fingerprint đổi | Reject/rebootstrap hợp lệ |
| T12 | Mongo token BSON có fields khác `_data` | Serialize/deserialize nguyên vẹn |
| T13 | Redis worker chết với pending E101 | XAUTOCLAIM rồi apply + ACK |
| T14 | Redis idle threshold thấp, hai workers claim | Không double business effect |
| T15 | Redis PEL entry đã bị trim | Gap alert/reconcile, không im lặng ACK |
| T16 | Neo4j database restore/token sai database | Invalid change ID được phát hiện |
| T17 | Neo4j CDC log retention expired | Không tự reset current ID |
| T18 | Cassandra CDC collector lag/disk quota | Cảnh báo trước khi source writes bị chặn |
| T19 | Cassandra segment xử lý dở rồi restart | Resume/dedupe theo connector protocol |
| T20 | DynamoDB shard iterator hết hạn | Recreate iterator từ checkpoint sequence |
| T21 | DynamoDB Streams vượt 24h retention | Gap/rebuild |
| T22 | Child shard sau parent close | Không bỏ sót shard lineage |
| T23 | Kafka connector crash trước offset flush | Có thể replay, sink idempotent |
| T24 | Kafka consumer rebalance khi in-flight | Old owner fenced, checkpoint đúng |
| T25 | E102 hoàn tất trước E101 | Checkpoint không vượt E101 |
| T26 | Worker epoch cũ tỉnh lại | CAS checkpoint bị reject |
| T27 | Worker cũ ghi sink muộn sau delete | Revision/tombstone fence chặn |
| T28 | Checkpoint store unavailable | Không ACK source sớm |
| T29 | Source reconnect 100 pods đồng thời | Backoff/jitter, không storm |
| T30 | Auth/permission bị thu hồi | Fail closed; không đổi token để lách |
| T31 | Shutdown giữa 100 in-flight events | Bounded drain; remainder replay |
| T32 | Delete event khi backfill đang chạy | Không hồi sinh deleted entity |
| T33 | Snapshot+CDC có inserts/updates giữa scan | Không gap; coverage đúng |
| T34 | Poison event không decode được | Quarantine/repair, checkpoint không nhảy bừa |
| T35 | Query index/cursor dùng sai tenant | Scope mismatch bị reject |
| T36 | Replay sau DLQ retention hết | Runbook quyết định xử lý gap minh bạch |

### 35.1. Test phải có điểm rơi lỗi cụ thể

```mermaid
flowchart LR
    A["Receive event"] --> B["Send sink write"]
    B --> C["Sink commit"]
    C --> D["Persist checkpoint"]
    D --> E["ACK source"]
    A -. Fault1 .-> F1["Crash before sink"]
    B -. Fault2 .-> F2["Unknown write outcome"]
    C -. Fault3 .-> F3["Replay possible"]
    D -. Fault4 .-> F4["Pending redelivery"]
```

Fault **sau commit trước response** khác fault **trước khi gửi** dù Java cùng thấy timeout. Dùng proxy/test harness có điều khiển hoặc fault-injection hook trong staging, không gây sự cố lên production.

### 35.2. Verify source và sink state, không chỉ API response

Một test nên đọc lại:

- Source event ID/revision tồn tại.
- Sink state đúng, không duplicate/không stale.
- Durable checkpoint thực tế đã lưu tới đâu.
- PEL/committed consumer offset tương ứng (nếu nguồn có ACK).
- Số lần apply thực tế/ledger entries.
- Recovery state/alert khi gap.

Nếu chỉ `StepVerifier.verifyComplete()` trên một fake publisher, chưa chứng minh transaction và ACK ở external stores.

## 36. Ví dụ bài test Java cho thứ tự commit và replay

Giả sử có interface:

```java
public interface Sink {
    reactor.core.publisher.Mono<Void> apply(String eventId);
}

public interface CursorStore {
    reactor.core.publisher.Mono<Void> save(String token);
}
```

Một test dùng Reactor `PublisherProbe` để điều khiển completion của sink:

```java
import reactor.core.publisher.Mono;
import reactor.core.publisher.Sinks;
import reactor.test.StepVerifier;

import java.util.concurrent.atomic.AtomicInteger;
import java.util.concurrent.atomic.AtomicReference;

import static org.junit.jupiter.api.Assertions.*;

@Test
void doesNotCheckpointBeforeSinkAcknowledges() {
    Sinks.One<Void> sinkAck = Sinks.one();

    AtomicInteger writes = new AtomicInteger();
    AtomicReference<String> savedToken =
        new AtomicReference<>();

    Sink sink = eventId -> Mono.defer(() -> {
        writes.incrementAndGet();
        return sinkAck.asMono();
    });

    CursorStore cursor = token -> Mono.fromRunnable(
        () -> savedToken.set(token)
    );

    Mono<Void> processing = sink.apply("E101")
        .then(cursor.save("TOKEN_E101"));

    StepVerifier.create(processing)
        .expectSubscription()
        .then(() -> {
            assertEquals(1, writes.get());
            assertNull(savedToken.get());
            sinkAck.tryEmitEmpty();
        })
        .verifyComplete();

    assertEquals("TOKEN_E101", savedToken.get());
}
```

Đây là unit test **ordering of publishers**, không phải bằng chứng sink commit bền trên database thật. `Sinks.One` sống trong memory; integration test phải giả lập commit đã xảy ra nhưng ACK bị drop.

### 36.1. Test replay sau checkpoint failure

```text
Initial checkpoint: TOKEN_E100
Event E101 reaches sink: APPLIED
Checkpoint save TOKEN_E101 fails
Restart from TOKEN_E100
E101 delivered again
Sink returns ALREADY_APPLIED
Checkpoint advances TOKEN_E101
Final state: one logical effect
```

Cần kiểm tra count effects, không chỉ count calls: sink có thể nhận hai requests nhưng business state đúng một lần.

### 36.2. Test contiguous progress

```text
E100 processing slow
E101 done
E102 done

Checkpoint must remain before E100
E100 completes
Checkpoint may advance through E102
```

Nếu source token opaque, test dùng **ordinals nội bộ của batch** chỉ để track contiguous ack, không serialize ordinal thành thay thế cho token nguồn.

### 36.3. Test reconnect không dùng checkpoint stale

Lần đầu worker mở từ TOKEN_E100, sau đó apply E101/E102 và ghi TOKEN_E102. Khi socket reset, supervisor phải load TOKEN_E102 từ durable store, không tiếp tục tạo publisher mới bằng TOKEN_E100 đã capture ở closure cũ.

## 37. Bài tập tình huống

### A. Checkpoint trước khi ghi sink

Worker nhận E101, lưu resume token ngay rồi mới cập nhật Neo4j. Neo4j trả timeout và worker restart.

**Câu hỏi:** event có thể mất không? Cần sửa thế nào?

**Gợi ý:** checkpoint trước durable sink tạo gap. Lưu sau commit, dùng sink idempotency cho trường hợp ACK mất.

### B. Không có event trong 30 giây

Mongo change stream `tryNext()` trả null. Worker coi như `onComplete` và đóng job.

**Gợi ý:** null ở một lần poll là idle; stream dài hạn tiếp tục chờ, có shutdown signal/health checks. Có thể cập nhật high-watermark token nếu driver hỗ trợ và safe boundary.

### C. Retry MongoDB sau drop collection

Change stream nhận invalidate khi collection bị drop rồi tạo lại. Worker chỉ gọi `resumeAfter(invalidateToken)`.

**Gợi ý:** `startAfter` dùng qua invalidate cho stream mới; nhưng còn phải kiểm chứng source identity, content reconstruction và projection rebuild.

### D. Token BSON bị cắt

Checkpoint store chỉ lưu `token._data` và bỏ `_typeBits`. Sau upgrade driver, resume thất bại.

**Gợi ý:** lưu **BsonDocument** nguyên dạng, có serialization version và round-trip tests.

### E. Redis group chỉ đọc `>` sau restart

Consumer-A đã nhận E101 nhưng chưa XACK rồi chết. Consumer-B chỉ đọc `XREADGROUP ... >` và không bao giờ thấy E101.

**Gợi ý:** PEL recovery bằng XPENDING/XAUTOCLAIM/XCLAIM, apply idempotently rồi ACK.

### F. Redis XAUTOCLAIM quá sớm

E101 cần 2 phút để apply, nhưng min-idle-time chỉ 10 giây. Hai consumers xử lý đồng thời.

**Gợi ý:** capacity/idle timeout đúng SLA, heartbeat/ownership, idempotent sink. Claim không phải distributed exactly-once lock.

### G. Neo4j change ID từ database khác

Một worker lưu CDC ID từ `neo4j` rồi dùng trên `tenant_b` sau khi đổi database config.

**Gợi ý:** change IDs database-local; checkpoint key/scope validation, abort/rebootstrap. Neo4j bookmark không thể thay change ID.

### H. Cassandra CDC disk quota đầy

Collector bị lỗi ba ngày, directory `cdc_raw` phình to, Cassandra bắt đầu từ chối writes.

**Gợi ý:** cảnh báo headroom, tăng/thiết kế capacity, phục hồi collector, không xóa segments chưa xử lý để chữa lỗi nhanh.

### I. DynamoDB Streams nghỉ quá 24 giờ

Một app giữ last sequence number nhưng downtime 48 giờ.

**Gợi ý:** records có thể đã trim. Không thể resume dữ liệu đã mất; cần rebuild/snapshot/reconcile và stream boundary mới.

### J. Hai partitions cùng số offset

Kafka P0 và P1 đều có offset 100. Ứng dụng lưu một số max=100 cho cả topic.

**Gợi ý:** offset theo partition; không gộp thành global position.

### K. Checkpoint cao nhất từ task xong nhanh

E101 và E102 hoàn tất; E100 còn đang apply. Java lưu E102.

**Gợi ý:** contiguous prefix, không checkpoint qua E100 chưa applied.

### L. Một pod mất lease nhưng chưa biết

Worker A epoch=5 bị pause, worker B epoch=6 nhận partition. A tỉnh lại và lưu checkpoint E200.

**Gợi ý:** CAS/fencing epoch chặn A; sink cần idempotency/revision guard để A không ghi lùi.

### M. Poision event schema thay đổi

Một event E101 không parse được sau schema migration. Worker ghi checkpoint E101 và xử lý tiếp.

**Gợi ý:** mất event. Quarantine bền, sửa decoder hoặc quyết định skip được phê duyệt/kiểm toán.

### N. Backfill rồi mới bật stream

Job scan 2 triệu records trong 3 giờ, chỉ sau khi scan xong mới mở change stream.

**Gợi ý:** gap giữa scan và stream; capture-first hoặc snapshot+log boundary được source bảo đảm, rồi replay/verify.

### O. Sink đã commit nhưng app thấy timeout

Redis INCR hoặc Neo4j CREATE commit, ACK mất; worker retry và tăng lần hai.

**Gợi ý:** UNKNOWN, operation ID cố định, ledger, conditional writes, `MERGE`/constraints theo business invariant, không retry mù.

### P. HTTP client disconnect làm dừng job

Một WebFlux endpoint chạy cả CDC projector bên trong request. Browser đóng tab và toàn bộ pipeline bị cancel.

**Gợi ý:** tách durable worker lifecycle khỏi HTTP subscriber; SSE chỉ nhận thông tin read/status.

## 38. Anti-pattern và cách khắc phục

| Anti-pattern | Hậu quả | Thay bằng |
| --- | --- | --- |
| Lưu token ngay khi đọc | Có thể skip event chưa applied | Commit checkpoint sau sink ACK |
| Không có event thì complete | Chết consumer khi nguồn idle | Long-lived polling + lifecycle |
| Token chỉ là timestamp Java | Không thuộc source protocol | Opaque source resume token |
| Parse/token increment thủ công | Mốc không còn hợp lệ | Giữ nguyên BSON/ID/offset |
| Dùng paging state làm CDC offset | Không theo thay đổi dữ liệu | CDC-specific position |
| Retry reconnect mà không reload checkpoint | Phát lại rất nhiều event/stale state | Reload durable applied cursor |
| Một offset cho nhiều partitions | Bỏ sót events | Per-shard/per-partition offsets |
| Checkpoint max finished ID | Bỏ qua in-flight event nhỏ hơn | Contiguous completed prefix |
| Không pin source pipeline/options | Resume sai scope | Checkpoint fingerprint |
| Mongo resumeAfter qua invalidate | Invalid stream resume | startAfter + rebuild policy |
| Token expired thì start “now” | Mất history im lặng | GAP_DETECTED + rebootstrap |
| Redis chỉ đọc `>` | Pending orphan messages | XPENDING/XAUTOCLAIM recovery |
| Redis XACK trước commit | Data loss | Durable sink then ACK |
| Redis XTRIM không xét consumers | Event payload mất | Retention/reconciliation |
| Redis XAUTOCLAIM minIdle quá ngắn | Two consumers cùng xử lý | Ownership + idempotency |
| Cassandra CDC segments bị giữ vô hạn | CDC disk đầy, write failures | Collector capacity/runbook |
| Neo4j bookmark thay change ID | Cursor sai loại | db.cdc.query ID |
| Dùng checkpoint MongoDB trên tenant khác | Cross-tenant leak | Source/tenant scoped keys |
| Không có fencing cho lease | Old worker ghi checkpoint muộn | Epoch CAS, sink revision guards |
| Mỗi retry tạo random event ID | Không dedupe được | Stable intent/event ID |
| Dedupe ledger hết hạn trước replay window | Old event double applied | Retention theo recovery policy |
| Retry mọi error không giới hạn | Retry storm, history trim | Error classification + bounded budget |
| `subscribe()` async write rồi checkpoint ngay | Checkpoint trước sink | Compose Mono/Flux với then/concatMap |
| Một transaction xuyên Redis+Neo4j+Mongo | Giả atomicity | At-least-once/outbox/ledger |
| Checkpoint đã tiến nên coi target đúng | Deletes/schema có thể sai | Business reconciliation |
| Backfill trước, CDC sau | Bỏ writes trong khoảng trống | Snapshot+CDC boundary |
| Không test lost ACK | Double side effects production | Fault injection sau commit |
| Không tách durable worker và HTTP | User disconnect làm ngưng đồng bộ | Worker independent lifecycle |

## 39. Checklist code review và triển khai

### 39.1. Source và cursor

- [ ] Đã xác định source scope, database, collection/stream/table và deployment identity?
- [ ] Token/ID/offset được giữ **opaque** theo đúng source SDK?
- [ ] Đã phân biệt source CDC cursor với query paging cursor?
- [ ] Có pipeline/options fingerprint và checkpoint schema version?
- [ ] Có thể serialize/deserialize token nguyên vẹn qua restart?
- [ ] Nếu nhiều partitions/shards, có checkpoint riêng theo từng partition?
- [ ] Có chiến lược bootstrap, snapshot+CDC boundary không tạo gap?
- [ ] Có hiểu invalidate/history retention của nguồn cụ thể?
- [ ] Có policy khi token expired, không âm thầm start latest?

### 39.2. Sink, checkpoint và ACK

- [ ] Sink write idempotent theo event ID/aggregate revision?
- [ ] Có guard để event cũ không overwrite revision mới?
- [ ] Có tombstone/deletion ledger chống hồi sinh deleted entities?
- [ ] Checkpoint chỉ advance **sau** durable sink acknowledgment?
- [ ] Có contiguous-prefix commit khi concurrency >1?
- [ ] Nếu sink và checkpoint cùng transaction, đã kiểm tra isolation/limits?
- [ ] Nếu khác stores, đã chấp nhận replay với dedupe?
- [ ] Redis XACK hoặc broker commit được thực hiện sau sink/checkpoint theo policy?
- [ ] Có xử lý ACK/checkpoint timeout với UNKNOWN outcome?
- [ ] Dedupe retention phủ mọi retry/redelivery/rebuild window?

### 39.3. Reconnect, ownership và operations

- [ ] Có retry owner, backoff/jitter, time budget và error classification?
- [ ] Mỗi reconnect có reload last **applied** checkpoint?
- [ ] Có đóng source cursor/session cũ khi mở kết nối mới?
- [ ] Có lease/fencing cho multi-worker/partition ownership?
- [ ] Old worker không được advance checkpoint hoặc ghi lùi sink?
- [ ] Có graceful drain và replay unfinished in-flight work?
- [ ] Có giám sát lag, retention headroom, stuck pending và CDC disk?
- [ ] Có runbook GAP_DETECTED và rebuild/restore?
- [ ] Có fault injection trước/sau sink commit và checkpoint?
- [ ] Có test failover, rebalances và pod restart trên topology thật?

### 39.4. Bảo mật và độ đúng nghiệp vụ

- [ ] Checkpoint store có ACL/tenant isolation và TLS?
- [ ] Không log raw tokens/PII vào metric labels?
- [ ] Auth/permissions được kiểm tra khi reconnect?
- [ ] Không replay tạo lại dữ liệu đã bị privacy-erased?
- [ ] Có source/target revision reconciliation và delete verification?
- [ ] Có audit trail cho manual cursor reset/skip/rebuild?
- [ ] Biết rõ delivery guarantee theo từng connector/engine version?
- [ ] Đã ghi hạn chế của Redis Pub/Sub, Cassandra paging, Mongo updateLookup?

## 40. Runbook ngắn cho on-call khi consumer bị gián đoạn

Khi giám sát báo CDC lag tăng, reconnect loops hoặc token invalid, xử lý theo thứ tự:

1. **Xác nhận nguồn và phạm vi**: connector, database/tenant, partition, pipeline version; tránh can thiệp nhầm consumer.
2. **Đọc trạng thái checkpoint**: last applied position, owner epoch, cập nhật lần cuối và source history headroom; không chỉnh token thủ công.
3. **Phân loại lỗi**: network transient, auth, schema, invalid cursor, trimmed history, sink/CP failure.
4. **Kiểm tra sink**: business revision/tombstone/ledger có applied events gần mốc checkpoint chưa.
5. **Bảo đảm ownership**: release stale owner, fencing epoch, không để hai workers cùng commit mốc.
6. **Nếu lỗi tạm thời**: bounded reconnect, reload checkpoint bền, idempotent replay và theo dõi lag.
7. **Nếu thiếu lịch sử**: mark GAP_DETECTED, dừng auto reset, xác định snapshot+CDC/reconciliation plan.
8. **Kiểm tra deletion/ACL**: bảo đảm source deletes không bị hồi sinh bởi backfill/replay.
9. **Xác minh catch-up**: source head/target watermark, per-partition coverage, duplicates, pending backlog.
10. **Ghi audit**: mốc trước/sau, root cause, operator action và proof of recovery.

Không sửa `status=RUNNING` hay xóa checkpoint để dashboard xanh trở lại nếu chưa chứng minh target đồng bộ đúng.

## 41. Ghi nhớ

- **Resume token là vị trí nguồn; checkpoint là vị trí đã xử lý bền.** Hai giá trị chỉ trùng khi không còn event đang xử lý và checkpoint đã commit.
- **Ghi sink trước, lưu checkpoint sau** là quy tắc nền tảng để không bỏ qua events. Nếu crash sau sink nhưng trước checkpoint, phải chấp nhận replay.
- **At-least-once + idempotency** thường là lựa chọn thực dụng. Exactly-once effect cần transaction/fencing/dedup rõ ràng, không đến tự động từ Reactor hoặc CDC.
- **Nguồn khác nhau có cursor khác nhau**: MongoDB BSON token, Redis group/PEL, Neo4j CDC change ID, Cassandra CDC commitlogs, DynamoDB Streams shard sequence number.
- **MongoDB `resumeAfter` khác `startAfter`**, và token chỉ có ích khi oplog còn lịch sử và pipeline/options tương thích.
- **Redis `XREADGROUP ... >` không tự reclaim pending**; cần XPENDING/XAUTOCLAIM và XACK sau durable sink.
- **Neo4j change ID không phải causal bookmark**, Cassandra paging state không phải CDC offset, DynamoDB shard iterator tạm thời không phải checkpoint lâu dài.
- **Không checkpoint vượt qua event còn in-flight**: xử lý tuần tự per partition hoặc dùng contiguous-prefix commit.
- **Khi history bị trim, không start “now” một cách im lặng**; mark GAP_DETECTED và chạy rebuild/reconciliation.
- **Lease cần fencing và sink revision guards** để worker cũ không ghi muộn sau khi mất ownership.
- **Client cancel/timeout không chứng minh write rollback**. Lost ACK làm outcome UNKNOWN; dùng operation ledger và idempotency.
- **Snapshot+CDC cần boundary không gap**, nhất là trong thời gian backfill dài.
- **Đo correctness cùng lag**: source revisions, delete/ACL state, pending entries, retry budget và retention headroom.

## 42. Tài liệu tham khảo chính thức

Những API, defaults, edition limits và error codes có thể thay đổi theo phiên bản; đối chiếu đúng driver/server đang dùng:

- [MongoDB Change Streams — Resume tokens, resumeAfter/startAfter, postBatchResumeToken](https://www.mongodb.com/docs/manual/changestreams/)
- [MongoDB Java Sync Driver — Change Streams](https://www.mongodb.com/docs/drivers/java/sync/current/logging-monitoring/change-streams/)
- [MongoDB Java Reactive Streams Driver — Change Streams](https://www.mongodb.com/docs/languages/java/reactive-streams-driver/current/logging-monitoring/change-streams/)
- [Redis — XREADGROUP và Pending Entries List](https://redis.io/docs/latest/commands/xreadgroup/)
- [Redis — XACK](https://redis.io/docs/latest/commands/xack/)
- [Redis — XPENDING](https://redis.io/docs/latest/commands/xpending/)
- [Redis — XAUTOCLAIM](https://redis.io/docs/latest/commands/xautoclaim/)
- [Apache Cassandra — Change Data Capture](https://cassandra.apache.org/doc/stable/cassandra/managing/operating/cdc.html)
- [Neo4j CDC — Procedures db.cdc.earliest/current/query](https://neo4j.com/docs/cdc/current/procedures/)
- [Neo4j CDC — Troubleshooting retention/invalid IDs](https://neo4j.com/docs/cdc/current/troubleshooting/)
- [DynamoDB Streams — Stream retention, shards, API](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/Streams.html)
- [Debezium MongoDB Connector — Resume tokens and Kafka Connect offsets](https://debezium.io/documentation/reference/stable/connectors/mongodb.html)
- [Spring Data Redis — Redis Streams](https://docs.spring.io/spring-data/redis/reference/redis/redis-streams.html)
- [Reactor — Error Handling and Testing](https://projectreactor.io/docs/core/release/reference/coreFeatures/error-handling.html)

**Phạm vi kiểm chứng:** Bài này diễn giải thiết kế, ví dụ Java, recovery strategy và test scenarios ở bước viết Knowledge. Ví dụ source/sink checkpoint interfaces chỉ là minh họa và cần được triển khai theo engine/version cụ thể. Việc chạy integration tests, fault injection trên cluster thật và kiểm định nội dung học thuật chuyên sâu nằm ở bước Content QA tiếp theo.
