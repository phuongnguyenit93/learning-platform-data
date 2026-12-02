# Lưu điểm tiếp tục và chạy lại sau khi tiến trình bị dừng

## 1. Vì sao một batch cần checkpoint bền?

Một dịch vụ Java phải chuyển hàng triệu sự kiện vận đơn từ MongoDB sang một kho phân tích, đọc lịch sử Cassandra, cập nhật Redis và dựng projection Neo4j. Công việc có thể kéo dài nhiều giờ. Worker có thể bị dừng do deployment, `SIGKILL`, node lỗi, network timeout, quá tải bộ nhớ hoặc record hỏng.

Giả sử batch xử lý lần lượt các event `E001..E1000`. Đích đã ghi `E450` nhưng tiến trình chết trước khi lưu tiến độ. Khi khởi động lại, phải trả lời chính xác:

- Tiếp tục từ `E450` hay `E451`?
- Nếu `E450` được ghi hai lần, kết quả có thay đổi không?
- Nếu worker nhận timeout, có chắc write đã thất bại?
- Nếu hai workers cùng nhận job, ai được quyền cập nhật điểm tiếp tục?
- Nếu dữ liệu nguồn đã thay đổi, con trỏ cũ có còn chỉ đúng vị trí?
- Khi nào có đủ bằng chứng để đánh dấu job hoàn tất?

Bài **“Lưu điểm tiếp tục và chạy lại sau khi tiến trình bị dừng”** thuộc chương **Thao tác hàng loạt**, module **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS**. Module khảo sát truy cập NoSQL kiểu document, key-value, wide-column và graph với MongoDB, Redis, Cassandra, Neo4j; từ driver, chỉ mục, nhất quán, transaction đến lỗi và mở rộng. Bài này tập trung vào **khả năng phục hồi batch một cách đúng dữ liệu**, không chỉ việc lưu một biến `offset`.

**Mục tiêu học tập:** phân biệt các loại token/vị trí, thiết kế checkpoint sau sink ACK, hiểu at-least-once và idempotency, xây thứ tự keyset/high-watermark, lease/fencing, Java worker, phân trang từng loại NoSQL và fault-injection tests.

**Quy tắc quan trọng nhất:** checkpoint phải biểu diễn **phần việc đã được xác nhận xử lý an toàn**, không phải bản ghi cuối cùng được fetch từ nguồn.

## 2. Phân biệt cursor, paging state, resume token, watermark và checkpoint

| Khái niệm | Mục đích | Có tự là business checkpoint? |
| --- | --- | --- |
| Cursor DB | Giữ trạng thái đọc trong một phiên/truy vấn | Không; có thể hết hạn hoặc gắn kết nối |
| Page token / paging state | Chỉ trang tiếp theo của một câu truy vấn | Không; thường ràng buộc query/params/version |
| Offset / row count | Số rows đã bỏ qua | Không đáng tin khi tập dữ liệu biến đổi |
| Keyset position | Khóa cuối đã xử lý trong một thứ tự duy nhất | Có thể làm checkpoint nếu đáp ứng invariant |
| MongoDB change-stream resume token | Vị trí trong dòng thay đổi | Có thể lưu bền, chỉ dùng được khi còn history và cùng pipeline |
| Redis Streams ID / consumer group PEL | Vị trí/ownership của message trong stream | Hỗ trợ recovery, vẫn cần xác nhận effects trước `XACK` |
| High watermark / upper bound | Biên trên của **tập công việc được giao** | Không; khác tiến độ đã hoàn thành |
| Durable checkpoint | Tiến độ đã xác nhận cho job/partition/version cụ thể | Có, nếu lưu bền và có concurrency guard |
| Lease/owner | Ai đang có quyền chạy partition | Không thay vị trí xử lý |
| Fencing epoch | Lần sở hữu nào mới hơn | Chống worker cũ ghi ngược trạng thái |
| Idempotency receipt | Một thao tác ở đích đã áp dụng chưa | Chống lặp effects, không tự cấp nguồn dữ liệu tiếp |

Nếu `lastKey=E450`, cần biết ý nghĩa là `read`, `validated`, `sentToSink`, `sinkAcknowledged` hay `committedCheckpoint`. Cùng một key nhưng mức bảo đảm khác nhau hoàn toàn.

### 2.1. Danh tính của job phải được cố định

Một job có metadata như `jobId`, `tenantId`, `source`, `target`, `pipelineVersion`, `queryFingerprint`, `partitionId`, `upperBound` và `checkpointSchemaVersion`. Không tái dùng checkpoint nếu thay filter, tenant, sorting key, schema mapper hoặc target mà không migration có kiểm chứng.

Ví dụ một checkpoint của job xuất `PAID` sang Elasticsearch **không** dùng cho job xóa dữ liệu hay xuất `CANCELLED`, dù cùng collection MongoDB.

## 3. Cửa sổ crash: lưu checkpoint trước hay sau khi ghi đích?

```mermaid
sequenceDiagram
    participant W as Java Worker
    participant S as Source
    participant T as Target
    participant C as Durable Checkpoint
    W->>S: Fetch E450
    S-->>W: E450
    W->>T: Idempotent upsert(E450)
    T-->>W: Durable ACK
    W->>C: Set lastCompleted=E450
    C-->>W: Checkpoint ACK
```

| Thời điểm bị kill | Sink | Checkpoint | Phục hồi |
| --- | --- | --- | --- |
| Trước sink write | Chưa áp dụng E450 | E449 | Đọc lại E450 |
| **Sau sink commit, trước checkpoint ACK** | E450 đã áp dụng | E449 | Đọc lại E450; cần idempotent |
| Sau checkpoint durable ACK | E450 đã áp dụng | E450 | Tiếp tục sau E450 |

### 3.1. Checkpoint trước sink có thể mất dữ liệu

```text
read E450
persist checkpoint E450
CRASH
sink never receives E450
restart after E450 -> E450 permanently skipped
```

Đây là một dạng **at-most-once** không phù hợp cho migration/ETL có yêu cầu đầy đủ. Ghi vị trí ngay sau `fetch` là sai nếu chưa có một hàng đợi bền khác sở hữu phần việc tiếp theo.

### 3.2. Sink trước checkpoint dẫn đến reprocessing có kiểm soát

```text
read E450
sink upsert(destinationId=E450) -> committed
CRASH before checkpoint
restart: read E450 again
sink upsert(destinationId=E450) -> same logical effect
checkpoint advances E450
```

Thiết kế thường thực tế là **at-least-once processing + idempotent effect**. Chạy callback hai lần không sao nếu cả hai lần cùng tạo **một trạng thái đúng ở đích**. Nhưng `INCR`, gửi email, charging tiền và append log không có unique operation ID thường **không idempotent**.

### 3.3. Timeout sau khi gửi lệnh không chứng minh lệnh thất bại

```text
worker sends write(E450)
target commits
network loses ACK
worker times out
```

Worker không biết target đã commit hay chưa. Retry phải giữ **cùng operation identity** hoặc đối soát receipt, không tự tạo một thao tác nghiệp vụ mới. Không advance checkpoint chỉ vì “đã gửi”; cũng không tự rollback một write mà database có thể đã hoàn tất.

## 4. Các mức bảo đảm phải gọi đúng tên

| Mô hình | Kỹ thuật | Giới hạn |
| --- | --- | --- |
| At-most-once | Có thể advance sớm và không retry | Nguy cơ bỏ sót |
| At-least-once | Sink ACK trước checkpoint; replay khi nghi ngờ | Có thể xử lý lại cùng event |
| Exactly-once observable effect | At-least-once + idempotent/transactional sink | Phụ thuộc key, version, transaction boundary |
| Atomic sink + checkpoint | Một transaction chứa cả effect và vị trí | Không mặc định khả thi xuyên hai kho khác nhau |
| Source exactly-once delivery | Protocol stream có hợp đồng riêng | Không tự bảo đảm downstream effect chỉ áp một lần |

### 4.1. Idempotency không chỉ là cùng primary key

Một lệnh `UPSERT` cùng ID thường có thể lặp, **nhưng** nếu replay phiên bản cũ sau bản mới, nó có thể ghi đè dữ liệu mới hơn. Phải lưu `sourceVersion` và dùng compare-and-set/conditional update hoặc ngăn writer cũ.

- MongoDB: `replaceOne(..., upsert=true)` dùng deterministic ID, thêm version predicate nếu có concurrent updates.
- Redis: `SET key value` có thể lặp cùng giá trị, nhưng `INCR` thì không; Lua/transaction cần receipt atomic khi dùng increment.
- Cassandra: insert cùng primary key/value thường có khả năng hội tụ, nhưng TTL/timestamp/counter và conflict semantics cần kiểm tra.
- Neo4j: `MERGE` dựa trên khóa nghiệp vụ có thể chống tạo trùng relationship/node nếu constraint phù hợp; `SET x.count = x.count+1` không idempotent.
- Side effect ngoài DB: payment API, notification hoặc file exports cần idempotency key/receipt riêng.

Nếu sink và checkpoint cùng một MongoDB transaction hợp lệ, có thể commit chúng chung. Nếu checkpoint trong MongoDB còn sink là Neo4j, **MongoDB transaction không bao phủ Neo4j**; cần idempotency/outbox/reconciliation.

## 5. Thứ tự ổn định: chọn keyset thay vì offset sâu

Offset pagination như `skip(500000).limit(500)` hoặc `SKIP 500000 LIMIT 500` thường kém phù hợp để resume. Khi có insert/delete, vị trí offset thay đổi; replay có thể lặp hoặc mất item. Offset sâu cũng bắt engine phải bỏ qua nhiều rows.

### 5.1. Khóa sắp xếp phải duy nhất, bất biến

Ví dụ một tenant có các event sắp theo `(createdAt, eventId)`:

```text
ORDER BY createdAt ASC, eventId ASC
lastCompleted = ("2026-11-29T09:10:00Z", "E450")

Next:
WHERE (createdAt, eventId) > lastCompleted
ORDER BY createdAt, eventId
LIMIT 500
```

Nếu chỉ dùng `createdAt > lastTime`, những events cùng một timestamp bị bỏ sót. Nếu `createdAt` được sửa sau khi checkpoint, thứ tự cũng không còn ổn định. Cần primary/tie-breaker duy nhất, collation/type xác định và index phù hợp.

### 5.2. High watermark đóng phạm vi, nhưng không tạo snapshot

Một job có thể đóng phạm vi:

```text
lowerExclusive = (09:00, E000)
upperInclusive = (12:00, E900)
lastCompleted  = (09:10, E450)

Resume keys in (lastCompleted, upperInclusive]
```

**Cảnh báo:** `upperBound` lấy tại thời điểm khởi chạy không đảm bảo toàn bộ dữ liệu lúc ấy là tập bất biến. Một writer có thể tạo document `createdAt=08:00` sau khi worker đã đi qua vị trí đó; job có thể bỏ sót.

Muốn chứng minh completeness, cần **một trong những điều kiện**:
- Nguồn là manifest/snapshot cố định các keys.
- Dữ liệu append-only với key monotonic theo **thứ tự commit** và không có backdated insert vào đoạn đã duyệt.
- Phương thức snapshot/export được nguồn hỗ trợ, với lifecycle phù hợp.
- Source change stream/log kết nối an toàn quá trình backfill với tailing, có cutover token và đối soát.
- Quét bổ sung/reconciliation khi chấp nhận tính nhất quán cuối cùng.

Một cursor MongoDB chạy nhiều giờ, Cassandra paging state hay Neo4j bookmark **không mặc nhiên đóng băng toàn bộ tập dữ liệu nguồn**.

### 5.3. Đừng dùng event timestamp làm commit order nếu có late data

`eventTime` từ sensor có thể cách thời điểm ingest nhiều ngày. Một event mới đến lúc 12:00 nhưng chứa `eventTime=09:00`; checkpoint đã qua 09:00 không nhìn thấy nó khi chỉ quét `eventTime > last`. Chọn **ingest-sequence/snapshot input manifest** hoặc quy trình late-event reconciliation theo nghiệp vụ, không đổi ngầm nghĩa của timestamp.


## 6. Checkpoint bền phải chứa cả danh tính job và tính hợp lệ

Ví dụ một checkpoint cho một partition:

```json
{
  "_id": "export-november:tenant-SHOP-A:shard-04",
  "jobId": "export-november",
  "partitionId": "shard-04",
  "tenantId": "SHOP-A",
  "pipelineVersion": 3,
  "checkpointSchemaVersion": 2,
  "sourceKind": "mongo-keyset",
  "queryFingerprint": "sha256-of-frozen-definition",
  "inputManifestId": "manifest-2026-11",
  "upperBound": {
    "createdAt": "2026-11-29T12:00:00Z",
    "eventId": "E900"
  },
  "lastCompleted": {
    "createdAt": "2026-11-29T09:10:00Z",
    "eventId": "E450"
  },
  "state": "RUNNING",
  "processedCount": 450,
  "ownerId": "worker-7",
  "leaseEpoch": 12,
  "leaseUntil": "2026-11-29T12:00:30Z",
  "checkpointVersion": 38,
  "updatedAt": "2026-11-29T12:00:10Z"
}
```

| Field | Ý nghĩa |
| --- | --- |
| `jobId`, `partitionId` | Vị trí tiến độ thuộc một phần việc cố định |
| `tenantId` | Ngăn khôi phục chéo tenant |
| `pipelineVersion`, `checkpointSchemaVersion` | Chống dùng tiến độ với schema/logic khác |
| `queryFingerprint` | Ràng buộc query/filter/sort/params |
| `inputManifestId`, `upperBound` | Tập input được giao và điều kiện kết thúc |
| `lastCompleted` | Khóa cuối của **prefix liên tiếp** có effect đã xác nhận |
| `processedCount` | Metric/đối soát; không phải nguồn cursor |
| `state` | PENDING/RUNNING/RETRY/PAUSED/FAILED/COMPLETED |
| `ownerId`, `leaseEpoch`, `leaseUntil` | Sở hữu job |
| `checkpointVersion` | Compare-and-set chống lost update |

Dữ liệu checkpoint cần được ghi vào **kho durable theo RPO**: write acknowledgement/replication, backup/restore, quyền truy cập, retention và mã hóa phù hợp. Nếu chỉ có trong RAM thì mất khi process chết. Nếu lưu duy nhất trong Redis có eviction/TTL hoặc RDB/AOF không đáp ứng durability, failover có thể làm mất điểm tiếp tục.

Khi `checkpointSchemaVersion` hoặc `queryFingerprint` không khớp, worker phải báo **INVALID_CHECKPOINT/NEEDS_RECONCILIATION**, không tự đặt lastKey về đầu rồi chạy lại với side effect không được bảo vệ.

## 7. Lease, fencing token và compare-and-set

Worker A đang xử lý nhưng bị stall lâu hơn lease; worker B nhận job và tiến tới E480. A tỉnh dậy và cố ghi checkpoint E460:

```text
t0 A claims epoch=12
t1 A stalls; lease expires
t2 B claims epoch=13
t3 B saves lastCompleted=E480
t4 A tries to save E460   <-- must be rejected
```

Mọi update checkpoint cần một điều kiện nguyên tử:
1. `ownerId` đúng worker đang giữ quyền.
2. `leaseEpoch` trùng lần claim hiện tại.
3. Lease còn hiệu lực theo clock/lease policy đáng tin.
4. `checkpointVersion` đúng lần đọc gần nhất.
5. New lastKey tăng đơn điệu theo comparator cùng job/partition.
6. Job definition/manifest không đổi.

Minh họa CAS MongoDB:

```javascript
const result = db.job_checkpoints.updateOne(
  {
    _id: checkpointId,
    ownerId: workerId,
    leaseEpoch: expectedEpoch,
    checkpointVersion: expectedVersion,
    leaseUntil: { $gt: now }
  },
  {
    $set: { lastCompleted: nextKey, updatedAt: now },
    $inc: { checkpointVersion: 1 }
  }
);

if (result.matchedCount !== 1) {
  throw new Error("Stale owner, lease or checkpoint version");
}
```

Logic kiểm tra lastKey lớn hơn phải nằm trong một thao tác CAS hoặc được kiểm soát đáng tin khi đọc và cạnh tranh; không tin raw `nextKey` gửi từ một worker lỗi. Nếu command update checkpoint timeout, phải **đọc lại phiên bản đã commit** thay vì tự tăng version đoán.

**Fencing trên checkpoint chưa bảo vệ sink khác:** A có thể vẫn gửi Redis `SET` hoặc Neo4j `MERGE` sau khi lease hết hạn. Đích cần kiểm tra event version/fencing hoặc update idempotent không thể làm lùi trạng thái. Một lease ở MongoDB không atomically khóa Redis/Cassandra/Neo4j.

### 7.1. Heartbeat và graceful shutdown

- Định kỳ renew lease khi còn epoch và quyền.
- Nếu renew thất bại, dừng nhận chunk mới và tránh tiếp tục phát side effect.
- `SIGTERM`: dừng nhận việc, hoàn thành phần đang xử lý khi đủ thời gian, chỉ checkpoint hiệu ứng đã ACK rồi đóng sessions.
- `SIGKILL`/kernel crash: không có shutdown hook, nên recovery chỉ dựa vào trạng thái bền trước đó.
- Lease hết hạn cho phép worker khác reclaim nhưng không là bằng chứng write cũ đã rollback.

## 8. Chunking và prefix liên tiếp khi chạy song song

Có thể checkpoint từng item, từng subchunk (20 records) hoặc toàn page (500 records). Granularity càng lớn càng ít writes checkpoint nhưng replay sau crash càng nhiều.

**Batch size không đồng nghĩa atomicity:** MongoDB `bulkWrite`, Redis pipelining, Cassandra `BATCH` và nhiều câu lệnh Cypher có semantics partial failure khác nhau. Khi một batch có lỗi từng item, không đánh dấu tất cả là thành công chỉ vì nhận được một response.

### 8.1. Không bỏ qua lỗ hổng khi concurrency lớn hơn một

```text
E451 DONE
E452 DONE
E453 PENDING
E454 DONE
E455 DONE

Safe checkpoint: E452
Unsafe checkpoint: E455
```

Nếu lưu E455, restart sẽ bỏ qua E453. Chỉ advance **contiguous completed prefix**, hoặc chia source thành partitions có owner/checkpoint riêng. Có thể lưu bitmap/receipts cho các items hoàn tất out-of-order để giảm replay, nhưng không dùng lastKey lớn nhất của thread nhanh nhất.

### 8.2. Chọn batch size theo thực nghiệm

Giới hạn bằng:
- Driver page size và request/response bytes.
- Transaction timeout/row budget.
- In-flight requests, connection pool và heap/GC.
- Khả năng xác định failed items.
- Chi phí replay khi crash.
- Tỷ lệ throttling, timeouts và p95/p99 latency.

Một batch 100.000 items có thể gây timeout, khó xác định phần đã commit, thậm chí tốn nhiều round trips khi phải retry. Tăng size không phải cách duy nhất để tăng throughput.

## 9. Chuỗi xử lý chuẩn: fetch → apply → confirm → checkpoint

```mermaid
flowchart TD
    A[Claim lease + validate manifest] --> B[Read lastCompleted and upperBound]
    B --> C[Fetch bounded page]
    C --> D{Has records?}
    D -->|No| E{Source completeness verified?}
    E -->|Yes| F[CAS mark COMPLETED]
    E -->|No| G[Pause and reconcile]
    D -->|Yes| H[Validate tenant, order, bounds]
    H --> I[Apply idempotent sink effect]
    I --> J{Durable ACK or receipt?}
    J -->|No| K[Bounded retry or pause]
    J -->|Yes| L[CAS checkpoint contiguous prefix]
    L --> M{Still owns lease?}
    M -->|Yes| C
    M -->|No| G
```

Nếu sink là một durable queue, `ACK enqueue` chỉ đủ khi job được định nghĩa là **bàn giao đến queue**; nó không chứng minh consumer cuối đã hoàn thành.

### 9.1. Xử lý partial failure và poison records

- **Retryable:** timeout, connection reset, throttling; retry có backoff, jitter, deadline.
- **Invalid/poison:** payload lỗi schema hoặc vi phạm rule không thể tự sửa; gửi DLQ/audit record bền và dừng partition hoặc skip **chỉ khi nghiệp vụ cho phép**.
- **Unknown effect:** ACK mất sau khi write đã được gửi; đối soát/idempotency trước retry.
- **Authorization/permanent:** sửa config/IAM/quyền hoặc dữ liệu, không chạy retry vô hạn.

Khi sink báo một số successes và một số failures, checkpoint chỉ tới khóa cuối của **prefix không có lỗ hổng**. Không dùng số record đã fetch/đã submit hoặc progress bar làm checkpoint. Với poison được phép skip, phải lưu durable skip receipt chứa lý do và version để job vẫn có thể kiểm toán.


## 10. Java 17: một worker checkpoint theo từng item có thể chạy lại

Mẫu sau tách nguồn, sink và checkpoint qua interfaces để không phụ thuộc một SDK cụ thể. Giả định input thuộc **manifest bất biến**, đã có upper bound ổn định và mỗi event có khóa thứ tự duy nhất.

```java
import java.time.Instant;
import java.util.List;
import java.util.concurrent.atomic.AtomicBoolean;

record EventKey(Instant createdAt, String eventId)
        implements Comparable<EventKey> {
    @Override
    public int compareTo(EventKey other) {
        int byTime = createdAt.compareTo(other.createdAt);
        return byTime != 0
            ? byTime
            : eventId.compareTo(other.eventId);
    }
}

record SourceEvent(
    String tenantId,
    EventKey key,
    long sourceVersion,
    String payload
) {}

record JobScope(
    String jobId,
    String tenantId,
    String manifestId,
    int pipelineVersion
) {}

record JobCheckpoint(
    String jobId,
    String tenantId,
    String manifestId,
    int pipelineVersion,
    String ownerId,
    long leaseEpoch,
    long checkpointVersion,
    EventKey lastCompleted,
    EventKey upperBound
) {}

interface BatchSource {
    // Returns sorted rows in (exclusive, upperInclusive].
    // A fixed input manifest and stable index are prerequisites.
    List<SourceEvent> fetch(
        JobScope scope,
        EventKey exclusive,
        EventKey upperInclusive,
        int maxItems
    );

    boolean coverageVerified(JobScope scope);
}

interface IdempotentSink {
    // Return only after the target effect is durably accepted
    // according to the declared sink contract.
    void apply(
        String operationId,
        SourceEvent event,
        long fencingEpoch
    );
}

interface DurableCheckpointRepository {
    JobCheckpoint claim(
        JobScope scope,
        String workerId
    );

    JobCheckpoint renew(JobCheckpoint current);

    // Atomic CAS: owner, epoch, version, validity, monotonic key.
    // Throws if ownership is stale or the write cannot be verified.
    JobCheckpoint advance(
        JobCheckpoint current,
        EventKey nextCompleted
    );

    void markCompleted(JobCheckpoint current);
}

final class ResumableBatchWorker {
    private static final int PAGE_SIZE = 100;

    private final BatchSource source;
    private final IdempotentSink sink;
    private final DurableCheckpointRepository checkpoints;
    private final AtomicBoolean stopping = new AtomicBoolean();

    ResumableBatchWorker(
        BatchSource source,
        IdempotentSink sink,
        DurableCheckpointRepository checkpoints
    ) {
        this.source = source;
        this.sink = sink;
        this.checkpoints = checkpoints;
    }

    void requestStop() {
        stopping.set(true);
    }

    void run(JobScope scope, String workerId) {
        JobCheckpoint cp = checkpoints.claim(scope, workerId);
        requireCompatible(scope, cp);

        while (!stopping.get()
                && !Thread.currentThread().isInterrupted()) {

            cp = checkpoints.renew(cp);

            List<SourceEvent> page = source.fetch(
                scope, cp.lastCompleted(),
                cp.upperBound(), PAGE_SIZE
            );

            if (page.size() > PAGE_SIZE) {
                throw new IllegalStateException(
                    "Source exceeded page budget");
            }

            if (page.isEmpty()) {
                if (!source.coverageVerified(scope)) {
                    throw new IllegalStateException(
                        "Input manifest not verified");
                }
                checkpoints.markCompleted(cp);
                return;
            }

            EventKey previous = cp.lastCompleted();
            for (SourceEvent event : page) {
                if (stopping.get()
                    || Thread.currentThread().isInterrupted()) {
                    return;
                }

                if (!scope.tenantId().equals(event.tenantId())) {
                    throw new SecurityException(
                        "Cross-tenant source event");
                }

                EventKey key = event.key();
                if ((previous != null
                        && key.compareTo(previous) <= 0)
                    || key.compareTo(cp.upperBound()) > 0) {
                    throw new IllegalStateException(
                        "Source ordering or bound violated");
                }

                cp = checkpoints.renew(cp);

                String operationId =
                    scope.jobId() + ":" +
                    scope.manifestId() + ":" +
                    key.eventId() + ":" +
                    event.sourceVersion();

                sink.apply(
                    operationId, event, cp.leaseEpoch()
                );

                cp = checkpoints.advance(cp, key);
                previous = key;
            }
        }
    }

    private static void requireCompatible(
        JobScope scope, JobCheckpoint cp
    ) {
        if (!scope.jobId().equals(cp.jobId())
            || !scope.tenantId().equals(cp.tenantId())
            || !scope.manifestId().equals(cp.manifestId())
            || scope.pipelineVersion() != cp.pipelineVersion()
            || cp.upperBound() == null
            || (cp.lastCompleted() != null
                && cp.lastCompleted().compareTo(cp.upperBound()) > 0)) {
            throw new IllegalStateException(
                "Checkpoint belongs to another job definition");
        }
    }
}
```

**Điều đoạn code bảo đảm ở ranh giới interface:** không advance trước `sink.apply`; phát hiện sai tenant/thứ tự; checkpoint được CAS; dừng an toàn giữa các items; khi không có trang nữa chỉ mark complete nếu nguồn đã xác minh input manifest.

**Điều code chưa tự bảo đảm:** các interfaces phải có implementation thực sự durable/atomic; `coverageVerified` cần bằng chứng nguồn đã đóng, không thể chỉ trả `true` từ một flag cấu hình; `renew` cần lease semantics đáng tin; sink phải idempotent và chống stale writes; driver timeout, backoff, retry budget và resource lifecycle cần triển khai ở adapters.

### 10.1. Vì sao checkpoint theo item trong ví dụ này?

Với `PAGE_SIZE=100`, `Source.fetch` không có nghĩa có 100 writes atomic. Worker tiến checkpoint mỗi item, nên replay tối đa quanh những effects chưa được checkpoint trước crash. Nếu checkpoint writes quá đắt, có thể thay bằng subchunk commit nhưng phải xác minh **toàn bộ subchunk** trước khi nhảy tới khóa cuối, kể cả khi có partial failure.

### 10.2. Lỗi trong `advance` phải làm dừng

`checkpoints.advance` có thể trả `CAS conflict`, lease expired hoặc timeout sau khi DB đã lưu. Khi đó không được bắt exception rồi tiếp tục gửi thêm events với checkpoint version đoán. Cần đọc lại checkpoint từ kho durable và reclaim đúng owner/epoch, hoặc để orchestrator khởi động lại job theo recovery policy.

### 10.3. Graceful shutdown không phụ thuộc cuối vòng lặp

`requestStop()` giúp dừng nhận thêm item giữa pages, nhưng không thay việc cấu hình:
- HTTP/DB client timeout để sink không block vô hạn.
- Lease heartbeat cho thao tác dài.
- Transaction/session close khi có exception.
- Deadline graceful shutdown của container.
- Replay/idempotency khi process bị kill không có cơ hội chạy cleanup.

## 11. MongoDB: keyset query cùng index và checkpoint CAS

Giả định source collection có các documents bất biến với:
- `tenantId` string.
- `manifestId` string xác định tập input đã đóng.
- `createdAt` BSON date không thay đổi.
- `eventId` string duy nhất trong tập và có collation thống nhất.

Index phù hợp:

```javascript
db.shipment_events.createIndex({
  tenantId: 1,
  manifestId: 1,
  createdAt: 1,
  eventId: 1
});
```

Query kế tiếp so sánh **cặp khóa**, không chỉ timestamp:

```javascript
db.shipment_events.find({
  tenantId: "SHOP-A",
  manifestId: "manifest-2026-11",
  $and: [
    {
      $or: [
        { createdAt: { $gt: ISODate("2026-11-29T09:10:00Z") } },
        {
          createdAt: ISODate("2026-11-29T09:10:00Z"),
          eventId: { $gt: "E450" }
        }
      ]
    },
    {
      $or: [
        { createdAt: { $lt: ISODate("2026-11-29T12:00:00Z") } },
        {
          createdAt: ISODate("2026-11-29T12:00:00Z"),
          eventId: { $lte: "E900" }
        }
      ]
    }
  ]
}).sort({ createdAt: 1, eventId: 1 }).limit(100);
```

Với trang đầu chưa có `lastCompleted`, bỏ điều kiện lower bound, không dùng một timestamp `0` giả nếu dữ liệu có giá trị cũ hơn. Nếu input gồm cùng timestamp, tie-breaker `eventId` bảo vệ không bỏ items tại ranh giới.

### 11.1. Java MongoDB synchronous driver tạo keyset filter

```java
import java.time.Instant;
import java.util.ArrayList;
import java.util.Date;
import java.util.List;

import com.mongodb.client.MongoCollection;
import com.mongodb.client.model.Filters;
import com.mongodb.client.model.Sorts;
import org.bson.Document;
import org.bson.conversions.Bson;

final class MongoKeysetSource {
    private final MongoCollection<Document> events;

    MongoKeysetSource(MongoCollection<Document> events) {
        this.events = events;
    }

    List<Document> nextPage(
        String tenantId,
        String manifestId,
        EventKey exclusive,
        EventKey upper,
        int maxItems
    ) {
        if (maxItems < 1 || maxItems > 500) {
            throw new IllegalArgumentException(
                "maxItems outside 1..500");
        }

        List<Bson> conditions = new ArrayList<>();
        conditions.add(Filters.eq("tenantId", tenantId));
        conditions.add(Filters.eq("manifestId", manifestId));

        if (exclusive != null) {
            Date lower = Date.from(exclusive.createdAt());
            conditions.add(Filters.or(
                Filters.gt("createdAt", lower),
                Filters.and(
                    Filters.eq("createdAt", lower),
                    Filters.gt("eventId", exclusive.eventId())
                )
            ));
        }

        Date upperTime = Date.from(upper.createdAt());
        conditions.add(Filters.or(
            Filters.lt("createdAt", upperTime),
            Filters.and(
                Filters.eq("createdAt", upperTime),
                Filters.lte("eventId", upper.eventId())
            )
        ));

        return events.find(Filters.and(conditions))
            .sort(Sorts.ascending("createdAt", "eventId"))
            .limit(maxItems)
            .into(new ArrayList<>());
    }
}
```

Trong code này, `EventKey` được định nghĩa ở phần 10. MongoDB lưu `Date` ở độ chính xác millisecond; phải xác định định dạng timestamp/precision ở nguồn cho khớp `Instant` Java, không làm tròn bất nhất. Cần bảo đảm collation `eventId` trùng với comparator của Java; nếu dùng collation khác mặc định, so sánh chuỗi Java có thể không cùng thứ tự. Không dùng `Date` làm ID duy nhất khi có nhiều events cùng millisecond.

### 11.2. MongoDB checkpoint CAS và durability

Một cập nhật checkpoint theo filter `_id`, `ownerId`, `leaseEpoch`, `checkpointVersion` và hạn lease, kết hợp `$set:lastCompleted` cùng `$inc:checkpointVersion`, phải kiểm tra `matchedCount=1`. Cần write concern và read concern phù hợp với mong muốn bền khi failover; nếu ACK mất, đọc lại state trước quyết định retry.

**Không dựa vào write concern một cách máy móc:** trường hợp primary failover hoặc timeout có thể tạo outcome chưa rõ. Dùng checkpoint version và sink idempotency để phục hồi, không tự advance lạc quan.

### 11.3. Dùng MongoDB `bulkWrite` sao cho có thể replay

```javascript
// Ý tưởng, không phải nguồn tạo id ngẫu nhiên cho lần retry:
{
  updateOne: {
    filter: { _id: "job-123:E450", sourceVersion: 5 },
    update: { $set: { status: "PROCESSED" } },
    upsert: true
  }
}
```

Một `upsert` theo deterministic ID/sourceVersion có thể dễ đối soát. Nhưng nếu có unique key chỉ gồm event ID và một version mới đã ghi ở đích, replay bản cũ phải bị chặn bởi version/conditional logic. Khi unordered bulk có partial errors, cần thu thập từng outcome và checkpoint **chỉ prefix hoàn thành**, không dựa vào tổng số matched/modified.

## 12. MongoDB Change Streams: lưu resume token sau khi effect hoàn tất

Một batch theo **stream thay đổi** khác với một lần quét tài liệu. MongoDB change stream phát event mang `resume token` opaque. Có thể mở lại stream bằng `resumeAfter` hoặc `startAfter` khi đáp ứng điều kiện.

```text
change event E450 with resume token T450
 -> apply sink idempotently
 -> durable ACK
 -> persist T450 as lastAppliedToken
 -> next startup watch().resumeAfter(T450)
```

Điểm phải nhớ:
- `resumeAfter` tiếp tục **sau** event tương ứng token. Lưu token trước khi xử lý E450 sẽ làm E450 bị bỏ qua.
- `startAfter` có thể dùng để tiếp tục sau `invalidate` event trong những điều kiện được MongoDB hỗ trợ; `resumeAfter` không dùng sau `invalidate`.
- Token chỉ có thể dùng khi **oplog vẫn giữ đủ history** để định vị lại; pause quá lâu có thể dẫn tới `ChangeStreamHistoryLost` hoặc lỗi tương tự.
- Giữ **cùng pipeline/options và namespace semantics**; thay filter có thể làm token không còn dùng như mong đợi.
- Resume token không phải số thứ tự để tự giải mã rồi cộng 1; coi là opaque.
- Driver có thể tự retry/resume một số lỗi; durable business checkpoint vẫn là token **đã xử lý**, không phải token driver vừa fetch trước sink success.

Nếu token hết hiệu lực, không “resume từ bây giờ” rồi tuyên bố không mất event. Cần backfill/reconciliation từ nguồn bền/snapshot mới, đánh dấu gap và xử lý theo SLA.

### 12.1. Kết hợp initial snapshot với tailing tránh khoảng trống

Một thiết kế khởi tạo projection thường phải:
1. Chốt source change-stream position/cutover boundary theo protocol an toàn.
2. Quét snapshot hoặc manifest của dữ liệu hiện hữu.
3. Áp các changes kể từ boundary, idempotent theo key/version.
4. Kiểm tra gap/lag và công bố projection-ready watermark.

Không mặc định “quét xong rồi mới mở `watch()`” vì các ghi trong khoảng hai bước có thể bị bỏ sót. Muốn correctness phải dùng cutover/snapshot protocol được chứng minh hoặc chấp nhận reconciliation.

## 13. Redis `SCAN`: cursor giúp duyệt nhưng không bảo đảm snapshot

Redis `SCAN` là lệnh cursor-based để duyệt keys; `HSCAN`/`SSCAN`/`ZSCAN` có nguyên lý tương tự.

```text
SCAN 0 MATCH tracking:* COUNT 100
 -> cursor 301, returnedKeys=[...]
SCAN 301 MATCH tracking:* COUNT 100
 -> cursor 791, returnedKeys=[...]
...
SCAN 0 (cursor returned as 0) -> full iteration ended
```

Cảnh báo quan trọng:
- Cursor có thể trả **cùng key nhiều lần**: sink/processor phải idempotent.
- Mỗi call có thể trả **0 keys dù cursor chưa bằng 0**.
- `COUNT` là hint, không hứa số phần tử đúng bằng `COUNT`.
- Khi keyspace thay đổi, key thêm/xóa trong quá trình duyệt có thể xuất hiện hoặc không theo contract; đây **không phải snapshot**.
- Cursor Redis không chứa business success state của sink; nếu chỉ lưu cursor mới sau `SCAN` nhưng chưa xử lý đủ keys đã trả, restart có thể bỏ sót keys.

Nếu yêu cầu “xuất tất cả keys có tại một thời điểm”, hãy thiết kế **snapshot/manifest** hoặc lưu key IDs vào tập bền trước khi xử lý; `SCAN` trên keyspace thay đổi không chứng minh completeness tuyệt đối.

### 13.1. Lưu cursor chỉ sau khi xử lý đầy đủ response batch

Nếu `SCAN cursor=301` trả 200 keys và `nextCursor=791`, chỉ checkpoint `791` sau khi **200 keys đã được xử lý an toàn** hoặc đã được bàn giao vào queue bền với receipt. Nếu crash sau 199 keys, giữ cursor 301 để chạy lại batch và dedup 199 keys đã làm.

Không thể lấy `SCAN` cursor làm checkpoint vô hạn có snapshot assurance; state có thể trở nên không còn hữu ích sau thay đổi lớn về keyspace hoặc lifecycle.

## 14. Redis Streams: consumer group, pending entries và reclaim

Khác `SCAN`, Redis Streams cung cấp stream IDs và cơ chế consumer groups có `pending entries list (PEL)` cho messages đã giao nhưng chưa `XACK`.

Một vòng xử lý:

```text
XREADGROUP GROUP export-group worker-A
  COUNT 100 STREAMS shipment-events >

Process message ID 1700000000000-0
  -> write idempotent sink effect
  -> receive durable ACK
  -> XACK shipment-events export-group 1700000000000-0
```

Khi worker A crash trước `XACK`, message còn pending (trừ khi stream bị trim/delete hoặc policy làm mất nguồn). Worker B có thể xem pending với `XPENDING` và reclaim idle messages bằng `XAUTOCLAIM` theo điều kiện version/policy, thay vì chỉ đọc những messages mới với `>`.

### 14.1. `XACK` cũng là một commit barrier

- **ACK trước sink:** crash sau ACK làm mất khả năng worker khác nhận lại message → có thể bỏ sót.
- **Sink trước ACK:** crash làm message pending, worker mới reclaim → có thể xử lý lại; cần idempotent.
- ACK bị timeout: cần xem PEL/stream status, không tự suy command thành công hay thất bại.

Không gộp “message đã giao từ Redis” với “effect đã commit ở MongoDB/Neo4j”. Nhận message chưa đủ để `XACK`.

### 14.2. Retention và trimming có thể phá recovery

Nếu stream được `XTRIM` hoặc `DEL` quá sớm, một pending ID có thể không còn payload để replay. Cần quy định:
- Max processing delay.
- Stream retention lớn hơn tối đa lag/retry/recovery.
- PEL reclaim policy, idle threshold và owner naming.
- DLQ/dead-letter với audit khi payload thiếu.
- Idempotency TTL đủ dài hơn thời gian message có thể replay.

`XREADGROUP ... >` thường lấy messages **chưa được giao** cho group, không tự thu hồi pending từ worker đã chết. Một consumer group cần cả luồng xử lý **new** lẫn **stale pending** và checkpoint/receipt ở sink.


## 15. Cassandra: paging state khác checkpoint nghiệp vụ

Apache Cassandra Java Driver hỗ trợ:
- `ResultSet` đồng bộ, có thể tự fetch trang kế khi iterator cần thêm rows.
- `AsyncResultSet` bất đồng bộ, `currentPage()`/`hasMorePages()`/`fetchNextPage()`.
- `PagingState` để tiếp tục query cùng statement khi xử lý có ngắt quãng.

**Hợp đồng quan trọng:** paging state phải được sử dụng với **cùng query string và cùng parameters**. Đây là token opaque của driver/protocol, không phải business ID. Safe paging-state wrapper có thể phát hiện mismatch sớm; không sửa bytes, không dùng token thuộc tenant/partition khác.

### 15.1. Paging state thường trỏ tới **trang tiếp theo**

Với một query page 100 rows:

```text
Fetch page P1: E001..E100
Driver exposes next-page pagingState = PS2

Process E001..E075
CRASH

If persisted PS2 already: resume from E101 -> E076..E100 are LOST.
```

Vì vậy **không checkpoint paging state của trang tiếp theo trước khi đã xử lý toàn bộ trang hiện tại**. Nếu muốn checkpoint ngay giữa trang, lưu **business key cuối đã xử lý** hoặc một receipt cho những rows đã xong; khi resume có thể đọc lại từ đầu trang và idempotent replay.

Các method `getAvailableWithoutFetching()` và `getExecutionInfo().getSafePagingState()` trong synchronous driver giúp xác định page hiện tại và state cho trang kế. Cần tiêu thụ đủ page trước khi dùng token mới làm checkpoint. Với `AsyncResultSet.currentPage()`, chỉ fetch trang sau khi hoàn tất processing theo semantics đã chọn.

### 15.2. Query theo partition và clustering key có thể ổn định hơn opaque paging state

Giả sử một partition chứa events đã được chốt với một `seq_no` duy nhất và bất biến:

```sql
CREATE TABLE event_history_by_shipment (
    tenant_id text,
    shipment_id text,
    seq_no bigint,
    event_id text,
    payload text,
    PRIMARY KEY ((tenant_id, shipment_id), seq_no)
) WITH CLUSTERING ORDER BY (seq_no ASC);
```

Một job cho shipment cụ thể có thể đọc:

```sql
SELECT seq_no, event_id, payload
FROM event_history_by_shipment
WHERE tenant_id = ?
  AND shipment_id = ?
  AND seq_no > ?
  AND seq_no <= ?
ORDER BY seq_no ASC
LIMIT ?;
```

`lastCompletedSeq` là một checkpoint nghiệp vụ dễ xác minh hơn paging state opaque, **nếu** tất cả `seq_no` đã phân phối thật sự thuộc một input set cố định và có thứ tự phù hợp. Không suy rằng giá trị số tăng = thứ tự commit khi việc cấp số và ghi event diễn ra ở những thao tác độc lập; có thể có gaps do write chưa commit hoặc late arrival.

### 15.3. Paging state không tạo snapshot

Một query Cassandra được chia trang không tự bảo đảm table không thay đổi giữa requests. Tombstone, TTL, writes mới và consistency level có thể ảnh hưởng kết quả. Đặc biệt, một partition quá lớn có thể làm paging và reprocessing tốn tài nguyên ngay cả khi driver có state. Cần:
- Source read model phân vùng đúng access pattern.
- TTL/retention lớn hơn recovery window.
- Consistency level theo yêu cầu dữ liệu.
- Không quét cluster bằng `ALLOW FILTERING` vô tội vạ hoặc toàn table trong critical batch.
- Keyset/manifest hoặc reconciliation khi cần exact input membership.

### 15.4. Scan nhiều partitions phải checkpoint riêng

Cassandra tối ưu truy vấn theo partition key. Nếu job cần xử lý tất cả shipments của tenant, phải có **manifest các shipment IDs/partition ranges** được tạo/đóng theo quy trình tin cậy, rồi cấp riêng checkpoint cho từng partition; không chạy một query toàn keyspace và coi `pagingState` là vị trí nghiệp vụ duy nhất.

Token-range scans dùng cho một số quy trình backup/migration có thể cần API riêng; Cassandra token không phải thứ tự business event và topology changes làm công việc phức tạp. Thử nghiệm trên dataset/driver thật, không coi một sample partition nhỏ đại diện cho cả cluster.

## 16. Neo4j: resume theo khóa node, không dùng bookmark như page cursor

Neo4j `Session` và `Result`/`ReactiveResult` có vòng đời theo session/transaction. Một cursor `Result` đang streaming **không phải đối tượng có thể serialize tùy ý** để mở lại sau khi process bị kill.

Với một collection node bất biến dùng để export, chọn keyset:

```cypher
CREATE CONSTRAINT export_event_key IF NOT EXISTS
FOR (e:ExportEvent)
REQUIRE (e.tenantId, e.eventId) IS UNIQUE;
```

```cypher
MATCH (e:ExportEvent {
    tenantId: $tenantId,
    manifestId: $manifestId
})
WHERE e.eventId > $lastCompletedId
  AND e.eventId <= $upperBoundId
RETURN e.eventId AS eventId,
       e.payload AS payload
ORDER BY eventId ASC
LIMIT $pageSize;
```

Ví dụ giả định `eventId` cùng một collation/ordering và không thay đổi, `manifestId` đã đóng. Trang đầu xử lý riêng khi chưa có `lastCompletedId`, không truyền null vào predicate rồi hy vọng các comparisons với null trở thành true.

### 16.1. Java Neo4j Driver: session per unit, map trong transaction

```java
import java.util.List;
import java.util.Map;

import org.neo4j.driver.Driver;
import org.neo4j.driver.Session;
import org.neo4j.driver.SessionConfig;

final class Neo4jKeysetReader {
    private final Driver driver;
    private final String database;

    Neo4jKeysetReader(Driver driver, String database) {
        this.driver = driver;
        this.database = database;
    }

    List<String> nextIds(
        String tenantId,
        String manifestId,
        String lastId,
        String upperId,
        int pageSize
    ) {
        if (lastId == null) {
            throw new IllegalArgumentException(
                "first-page query must be selected explicitly");
        }
        if (pageSize < 1 || pageSize > 1000) {
            throw new IllegalArgumentException("invalid page size");
        }

        String cypher = """
            MATCH (e:ExportEvent {
                tenantId: $tenantId,
                manifestId: $manifestId
            })
            WHERE e.eventId > $lastId
              AND e.eventId <= $upperId
            RETURN e.eventId AS eventId
            ORDER BY eventId ASC
            LIMIT $limit
            """;

        try (Session session = driver.session(
                SessionConfig.forDatabase(database))) {

            return session.executeRead(tx ->
                tx.run(
                    cypher,
                    Map.of(
                        "tenantId", tenantId,
                        "manifestId", manifestId,
                        "lastId", lastId,
                        "upperId", upperId,
                        "limit", pageSize
                    )
                ).list(record ->
                    record.get("eventId").asString()
                )
            );
        }
    }
}
```

Đây là cách đọc **một trang nhỏ** và đóng session sau khi mapping xong. Với `executeRead`, callback có thể được retry khi lỗi transient; giữ callback **chỉ đọc**, không gửi side effects sang Redis hay Cassandra bên trong callback.

`Neo4j bookmarks` phục vụ causal visibility/read-your-writes trong các tình huống cluster phù hợp, **không đại diện tới node cuối đã export**. Bookmarks không thay business checkpoint và không biến nhiều trang thành một snapshot bất biến.

### 16.2. Không paginate path enumeration như export nodes

Một truy vấn graph `MATCH p=(a)-[:NEXT_HOP*1..10]->(b) RETURN p SKIP ...` có thể nở theo số paths và chu trình. Nếu mục tiêu là export **các nodes**, duyệt node IDs ổn định theo manifest/index. Nếu mục tiêu là toàn bộ paths, phải định nghĩa độ sâu, ordering, đường đi được phép, duplicate policy và ngân sách riêng; `LIMIT` cuối không tự hạn chế traversal work.

Một `MERGE` ở sink cũng phải có constraint phù hợp để chống tạo node/relationship lặp; nếu property `revision` đã mới hơn, replay bản cũ không được ghi lùi.

## 17. Job phân vùng: mỗi shard có lease và checkpoint riêng

Một job lớn có thể chia thành các partitions:
- Theo tenant và shipment IDs đã manifest.
- Theo khoảng khóa bất biến.
- Theo business date buckets đã closed.
- Theo source shard/range hợp lệ với database.

```text
job shipment-export-2026-11
  partition 00: keys A..D  -> worker 1, checkpoint K018
  partition 01: keys E..H  -> worker 2, checkpoint K120
  partition 02: keys I..N  -> worker 3, checkpoint K054
  partition 03: keys O..Z  -> pending
```

Mỗi partition phải có **phạm vi không chồng lấn** theo ordering/manifest, owner/leaseEpoch, `lastCompleted` và trạng thái riêng. Một scalar checkpoint tổng cho cả job **không** thể chứng minh mọi partitions đã hoàn tất.

### 17.1. Điều kiện hoàn tất toàn job

Chỉ đánh dấu `job=COMPLETED` khi:
1. Mọi partition trong input manifest đã `COMPLETED`.
2. Không có partition bị `FAILED/PAUSED` hoặc poison chưa được xử lý theo policy.
3. Sink effects/receipts được xác nhận đầy đủ, không chỉ `fetchedCount`.
4. Đã đối soát counts/checksum/version trong giới hạn áp dụng.
5. Không còn unowned input ranges/gaps giữa các boundaries.
6. Nếu có downstream projection, “đã ghi vào queue” không được nhầm với “đã tới cuối pipeline”.

Một `processedCount=1000000` có thể sai do duplicates; cần so manifest keys, distinct IDs, summaries và invariants thay vì chỉ cộng các counters.

### 17.2. Parallel completion barrier

Với một partition xử lý bằng 8 tasks đồng thời, chỉ có thể advance lastKey tới **prefix có thứ tự đã hoàn thành**. Một partition coordinator có thể lưu bitmap các keys đã xong bên phải lỗ hổng; khi E453 hoàn tất, nó lập tức có thể advance qua E455 nếu các receipts tương ứng đã bền. Nhưng tránh tạo một completion bitmap vô hạn trong RAM nếu item bị lỗi dài hạn trong khi các task sau vẫn chạy.

## 18. Retry, DLQ và lỗi có thể chạy lại

| Lỗi | Đã biết effect? | Phản ứng |
| --- | --- | --- |
| Mất kết nối trước khi gửi command | Chưa gửi, nếu driver xác nhận như vậy | Retry có giới hạn |
| Timeout sau khi gửi write | **Không xác định** | Cùng operation ID + receipt/reconciliation |
| Source read timeout | Chưa có page đáng tin | Fetch lại từ lastCompleted |
| Sink validation error | Thất bại theo schema | Quarantine/DLQ, dừng hoặc skip có audit |
| MongoDB duplicate key | Có thể effect đã tồn tại | So payload/version/receipt, không coi mọi duplicate là thành công |
| Redis `XACK` timeout | ACK chưa rõ | Kiểm tra pending/claim state, sink vẫn idempotent |
| Cassandra write timeout | Có thể đã áp một phần | Không retry counter non-idempotent mù quáng |
| Neo4j managed transaction retry | Callback có thể được gọi lại | Không đặt external effects không idempotent trong callback |
| Lease CAS conflict | Worker mất quyền | Dừng và để owner mới xử lý |
| Checkpoint parse/version mismatch | Không thể tin vị trí | Dừng, migration/reconciliation |
| Paging token expired/incompatible | Không thể tiếp tục bằng token | Quay lại business key/manifest với replay an toàn |
| Snapshot/manifest data đã bị TTL xóa | Có gap thật | Restore nguồn, mở incident, không mark complete |
| Target partial success | Chỉ một phần có ACK | Replay có idempotency, chỉ advance prefix |
| Permission error | Không được phép | Sửa auth/ACL, không dùng tài khoản đặc quyền fallback |

### 18.1. Retry phải có ngân sách đầu-cuối

Nếu mỗi item retry 10 lần và một chunk có 500 items, thời gian batch có thể kéo dài ngoài lease/HTTP deadline. Áp dụng:
- Exponential backoff và jitter.
- Max attempts / max elapsed time.
- Circuit breaker/bulkhead khi backend quá tải.
- Dead-letter hoặc pause khi lỗi lâu dài.
- Ghi error code và correlation ID có hạn chế PII.
- Renew lease đúng policy trong giai đoạn backoff.

Không đổi `maxRetries=∞` chỉ vì job có thể chạy nhiều ngày. Một job bị treo trên record E453 trong khi source TTL xóa dần là **một sự cố dữ liệu**, không phải progress bình thường.

## 19. Phục hồi khi hỏng token, mất checkpoint hoặc thay đổi pipeline

### 19.1. Token không hợp lệ

- MongoDB change stream resume token quá cũ: xem nguồn oplog/history và cần backfill/reconciliation.
- Cassandra paging state thuộc query khác: lỗi hoặc kết quả không đáng tin, chọn lại same-statement safe token hoặc quay lại keyset.
- Redis SCAN cursor qua keyspace mutable: không chứng minh snapshot, cần rerun/dedup hoặc input manifest.
- Neo4j driver result đã đóng session: không thể serialize rồi mở lại; query theo business key.

**Không** bỏ qua lỗi và set `COMPLETED`. Phải có trạng thái `NEEDS_REBUILD/NEEDS_RECONCILIATION` được operator nhận biết.

### 19.2. Pipeline/schema version thay đổi

Một batch đang chạy `mapperVersion=3` nhưng deployment mới dùng mapper v4. Nếu tiếp tục cùng job, một nửa đích có thể theo schema v3, nửa còn lại theo v4. Các chiến lược:
1. Pin job vào implementation/version v3 đến hết.
2. Pause rồi migration/rebuild có audit và checkpoint compatible test.
3. Tạo job v4 mới trên manifest riêng, ghi vào namespace mới và cutover sau reconciliation.
4. Dual-write/versioned read model nếu nghiệp vụ chấp nhận.

Không chỉ tăng giá trị field `pipelineVersion` trên checkpoint cũ để làm lỗi biến mất.

### 19.3. Mất hẳn checkpoint

Nếu checkpoint không còn nhưng sink có idempotency receipts, có thể dựng lại tiến độ bằng:
- Manifest nguồn, quét/tái xử lý có bound và dedup.
- Sink receipts theo operationId để xác minh prefix.
- Cross-check counts/digests và source watermark.
- Một checkpoint backup đã xác thực với version/epoch phù hợp.

Nếu không còn nguồn cũng không có receipts, **không thể cam kết không mất hoặc không lặp dữ liệu**. Phải báo giới hạn, mở incident và xác định mức phục hồi theo RPO/RTO.

## 20. Vận hành: theo dõi tiến độ thật, không chỉ số rows đã đọc

| Chỉ số | Câu hỏi |
| --- | --- |
| `source_records_fetched_total` | Đã đọc bao nhiêu records? |
| `sink_effects_acked_total` | Bao nhiêu effects đã được xác nhận bền? |
| `checkpoint_commits_total` | Bao nhiêu lần ghi tiến độ thành công? |
| `checkpoint_lag_seconds/keys` | Còn cách biên job bao xa? |
| `replayed_records_total` | Bao nhiêu events chạy lại sau restart? |
| `idempotency_conflicts_total` | Bao nhiêu operations bị nhận diện trùng? |
| `checkpoint_cas_conflicts_total` | Có owner/lease/version tranh chấp không? |
| `lease_renewal_failures_total` | Workers có bị mất quyền? |
| `inflight_items/chunks` | Có tích lũy work chưa được checkpoint không? |
| `dead_letter_records_total` | Có poison records chưa được xử lý? |
| `source_retention_headroom` | Nguồn sẽ hết hạn trước khi job bắt kịp không? |
| `job_restart_count` | Crash/failover xảy ra bao nhiêu lần? |
| `sink_latency_p95/p99` | Đích đang chậm đến mức nào? |
| `source_query_duration_p95/p99` | Page/read pattern có phù hợp index/partition? |
| `job_partitions_completed/total` | Toàn job đã hoàn thành thật bao nhiêu phần? |
| `reconciliation_mismatches` | Có sai khác count/checksum/projection version? |

Một progress bar nên phân biệt `fetched`, `applied`, `checkpointed`, `verified` và `published`. Nếu chỉ hiển thị 99% theo fetch count, có thể đánh lừa operator khi sink bị lỗi từ lâu.

### 20.1. Log theo operation/correlation, không phát tán dữ liệu nhạy cảm

Ghi `jobId`, `partitionId`, epoch, checkpoint version, error code, elapsed time và correlation ID theo chính sách. Không log raw payload, credentials, tokens (Mongo change stream, Cassandra paging state, Redis session) hoặc PII tùy tiện. Token checkpoint có thể mở đường đọc dữ liệu khác nếu bị lộ; phải mã hóa và hạn chế quyền.

### 20.2. Runbook phục hồi sau crash

1. Xác định job/partition nào đang RUNNING/STALE và owner/epoch cuối.
2. Kiểm tra lease đã hết hạn hay worker cũ còn hợp lệ.
3. Claim với epoch mới bằng CAS, không overwrite người đang chạy.
4. Validate checkpoint schema, query fingerprint, manifest, upper bound.
5. Xác minh nguồn còn đủ dữ liệu/stream history.
6. Khởi động đọc sau **lastCompleted**, không phải sau lastFetched.
7. Replay idempotent những effects trong crash window.
8. Theo dõi CAS conflicts, source gap, partial sink errors, DLQ.
9. Đối soát trước khi mark partition/job completed.
10. Đóng incident với bằng chứng input/output/retention và các hành động cải thiện.

Một runbook tốt phải mô tả cả **trường hợp không thể resume** do input quá cũ, token mất hiệu lực hoặc schema thay đổi; lúc ấy giải pháp là backfill/rebuild, không nhấn nút “resume” vô hạn.


## 21. Ma trận fault injection: phải thử crash đúng giữa các bước

Các test cần có **điểm dừng có chủ đích** trong worker/adapter, nguồn cố định và sink có receipts. Chạy trong môi trường test, không kill production database để chứng minh điều đã biết về protocol.

| ID | Tình huống | Kết quả phải xác minh |
| --- | --- | --- |
| C01 | Kill trước khi fetch E450 | Resume từ lastCompleted cũ, không mất E450 |
| C02 | Kill sau fetch, trước sink | Không advance; đọc lại E450 |
| C03 | **Kill sau sink commit, trước checkpoint** | E450 replay, đích chỉ có một logical effect |
| C04 | Kill sau checkpoint ACK | Resume sau E450, không cần xử lý lại |
| C05 | Sink commit nhưng response mất | Retry cùng operationId hoặc đối soát, không double effect |
| C06 | Checkpoint update commit nhưng ACK mất | Readback checkpoint version/epoch, không đoán |
| C07 | Worker A stall hết lease | Worker B claim epoch mới |
| C08 | A tỉnh và ghi checkpoint lùi | CAS/fencing từ chối |
| C09 | A gửi effect tới sink sau mất lease | Sink idempotent/version guard chặn stale overwrite |
| C10 | Graceful shutdown giữa page | Chỉ những rows đã ACK được checkpoint |
| C11 | SIGKILL, không chạy shutdown hook | Phục hồi từ durable checkpoint |
| C12 | Checkpoint chỉ có `lastFetched` | Test phát hiện nguy cơ skip (không dùng làm lastCompleted) |
| C13 | Hai events cùng `createdAt` | Keyset tie-breaker `eventId` không bỏ sót |
| C14 | Event mới có `eventTime` cũ được ingest sau | Reconciliation/manifest bắt được, không hứa snapshot sai |
| C15 | Key sort bị sửa trong lúc job chạy | Job fail invariant hoặc snapshot giữ cố định |
| C16 | Source xóa item trước khi xử lý | Coverage mismatch, không hoàn tất giả |
| C17 | Offset pagination khi insert/delete | Test cho thấy repeat/skip, chọn keyset |
| C18 | UpperBound thay trong khi resume | Query fingerprint/job definition validation chặn |
| C19 | ManifestId bị đổi | Không dùng checkpoint cũ trên input set mới |
| C20 | Worker v4 đọc checkpoint schema v3 | Migration có kiểm chứng hoặc reject |
| C21 | Partial bulk: E451,E452 ACK; E453 fail; E454 ACK | Checkpoint tối đa E452 |
| C22 | Xử lý song song completions out of order | Chỉ advance contiguous prefix |
| C23 | Poison event không parse được | DLQ/audit bền, pause/skip theo policy |
| C24 | DLQ write timeout | Không coi poison đã xử lý nếu chưa có receipt |
| C25 | Source read timeout | Fetch lại sau lastCompleted, không nhảy page |
| C26 | Redis SCAN trả trùng key | Sink idempotent, không nhân đôi tác dụng |
| C27 | Redis SCAN trả 0 keys nhưng cursor chưa 0 | Tiếp tục iteration |
| C28 | Redis SCAN giữa keyspace mutating | Không tuyên bố snapshot |
| C29 | Redis Streams ACK trước sink rồi crash | Test chứng minh nguy cơ mất message, thiết kế cấm |
| C30 | Redis Streams sink success, crash trước XACK | PEL/reclaim xử lý lại an toàn |
| C31 | Consumer chết còn pending messages | `XPENDING`/`XAUTOCLAIM` khôi phục đúng |
| C32 | XREADGROUP chỉ đọc `>` sau crash | Không bỏ quên pending entries |
| C33 | Stream bị trim trước replay | Phát hiện missing payload, cảnh báo retention gap |
| C34 | Mongo change stream token hợp lệ | `resumeAfter` không bỏ/thừa event chưa xử lý |
| C35 | Token từ pipeline khác | Reject/migration, không tái dùng tùy ý |
| C36 | Mongo change stream history mất | Rebuild/backfill, không resume từ hiện tại im lặng |
| C37 | Invalidate event | Đánh giá `startAfter` đúng giới hạn |
| C38 | Snapshot scan rồi mở stream quá muộn | Test race/missing event, dùng cutover an toàn |
| C39 | Cassandra paging state lưu giữa page | Không làm mất rows chưa xử lý |
| C40 | Cassandra paging state khác query/params | Safe wrapper phát hiện mismatch |
| C41 | Cassandra data TTL/tombstones giữa các trang | Không hứa snapshot/coverage sai |
| C42 | Quét nhiều Cassandra partitions | Mỗi partition có checkpoint/owner riêng |
| C43 | Neo4j result sau khi session đóng | Không serialize live cursor làm checkpoint |
| C44 | Neo4j bookmark bị nhầm lastKey | Phân biệt causal visibility với job progress |
| C45 | Neo4j `SKIP` sâu với graph thay đổi | Keyset/manifest tránh skip/duplicate |
| C46 | Neo4j managed read callback retry | Không nhân đôi external side effect |
| C47 | Target Redis `INCR` chạy lại | Test phát hiện double increment, thay idempotent effect |
| C48 | Sink version 8 đã ghi, replay version 7 | Conditional update ngăn ghi lùi |
| C49 | Input manifest gồm partition thiếu owner | Job chưa thể COMPLETED |
| C50 | FetchedCount = expected nhưng sink ACK thiếu | Không hoàn tất chỉ dựa vào fetched count |
| C51 | Idempotency receipt TTL ngắn hơn replay window | Phát hiện nguy cơ double effect, tăng retention |
| C52 | Worker không renew lease trong retry backoff dài | Có mất quyền và dừng an toàn |
| C53 | Throttling liên tiếp | Retry có jitter/budget, không tạo storm |
| C54 | Checkpoint store failover mất acknowledged write | Durability/RPO test và đối soát |
| C55 | Khôi phục từ backup checkpoint cũ | Replay với receipts, không ghi đè version mới |
| C56 | Tenant A dùng checkpoint/cursor tenant B | Scope/ACL chặn đọc chéo |
| C57 | QueryFingerprint bị giả mạo | Integrity check không cho resume query khác |
| C58 | Log chứa raw resume token/PII | Logging policy redacts sensitive data |
| C59 | Partition completed nhưng downstream projection chưa theo | Watermark tách biệt, không publish sớm |
| C60 | Schema mapper đổi trong deployment | Pin version/migrate/rebuild, không resume nửa vời |

### 21.1. Unit test kiểm tra sắp thứ tự khi trùng timestamp

```java
import static org.junit.jupiter.api.Assertions.*;
import java.time.Instant;
import org.junit.jupiter.api.Test;

final class EventKeyTest {
    @Test
    void distinguishesEventsAtSameTimestamp() {
        Instant time =
            Instant.parse("2026-11-29T09:10:00Z");

        EventKey first = new EventKey(time, "E450");
        EventKey second = new EventKey(time, "E451");

        assertTrue(first.compareTo(second) < 0);
        assertTrue(second.compareTo(first) > 0);
    }
}
```

Test này chỉ chứng minh **Java comparator**, chưa chứng minh MongoDB collation/Cassandra clustering sort trùng comparator. Cần integration tests với dữ liệu và schema thật.

### 21.2. Unit test về idempotent sink (mô hình nhỏ)

```java
import static org.junit.jupiter.api.Assertions.*;
import java.util.HashMap;
import java.util.Map;
import org.junit.jupiter.api.Test;

final class ReplayEffectTest {
    @Test
    void replayAfterCommitBeforeCheckpointHasOneEffect() {
        Map<String, String> sinkState = new HashMap<>();

        String operationId =
            "export-november:manifest-2026-11:E450:v1";

        // The first sink call commits successfully.
        sinkState.putIfAbsent(operationId, "PROCESSED");

        // Crash before durable checkpoint; restart replays E450.
        sinkState.putIfAbsent(operationId, "PROCESSED");

        assertEquals(1, sinkState.size());
        assertEquals("PROCESSED", sinkState.get(operationId));
    }
}
```

Đây là **mô hình logic**, không phải chứng cứ hai replicas hoặc hai writers cùng lúc dùng `putIfAbsent` của Java là transaction của database. Đích thật cần unique constraint/conditional write/transaction đáp ứng atomicity và durability.

### 21.3. Kịch bản kiểm thử tích hợp bắt buộc

Một bài kiểm thử recovery thực tế nên:
1. Tạo 1.000 events trong manifest bất biến, có cùng timestamp và duplicate event IDs cần xử lý theo policy.
2. Chạy worker tới E450; tiêm crash ngay **sau sink ACK, trước checkpoint write**.
3. Khởi động worker mới với owner/epoch mới.
4. Đo replay count, kiểm tra 1.000 distinct operation IDs tại sink, không missing/duplicates.
5. Dùng failpoint làm checkpoint write timeout sau commit; đọc lại version, không mất progress.
6. Cho worker cũ tỉnh sau khi lease hết; thử ghi effect/checkpoint cũ, chặn stale owner.
7. Tạo partial bulk E453 failure trong khi E454 đã ACK; không advance qua E453.
8. Thay query fingerprint/manifest; worker phải từ chối resume.
9. Rút ngắn source retention để token mất history; kích hoạt `NEEDS_REBUILD`.
10. Đối soát counts/checksums và trạng thái từng partition trước khi mark complete.

Không chỉ test mock `CheckpointRepository`: cần test server thật cho MongoDB write concern, Redis PEL reclaim, Cassandra paging state và Neo4j session/transaction retry trong những đường xử lý thực sự dùng.

## 22. Bài thực hành: xây một batch chuyển lịch sử vận đơn có thể resume

Một công ty giao hàng muốn chuyển dữ liệu lịch sử từ MongoDB sang kho phân tích. Java worker đọc **1 triệu events** theo tenant và khoảng khóa, mỗi event có `eventId`, `createdAt`, `sourceVersion`, payload. Redis dùng thông báo tiến độ, Cassandra lưu một số lịch sử scan theo partition, Neo4j nhận projection quan hệ nếu nghiệp vụ cần.

**Yêu cầu sản phẩm:**
- Job có `jobId`, `tenantId`, `pipelineVersion` và input manifest bất biến.
- Mỗi partition có `lastCompleted`, `upperBound`, lease và checkpoint CAS bền.
- Page size tối đa 500; concurrency tối đa 8 workers/partition theo cấu hình.
- Một event không được tạo hai logical effects ở đích khi replay.
- Có deadline, retry có jitter và DLQ cho record lỗi.
- Dừng/khởi động lại không làm mất sự kiện hay ghi lùi version.
- Chỉ đánh dấu hoàn tất sau khi mọi partitions verified và không có gap.

### 22.1. Các nhiệm vụ

1. Vẽ timeline crash trước fetch, sau fetch, sau sink ACK, trước/sau checkpoint ACK.
2. Viết giải thích vì sao checkpoint-before-sink có thể mất event, checkpoint-after-sink có thể replay nhưng an toàn khi idempotent.
3. Chọn khóa `(createdAt,eventId)` có index và định nghĩa rõ khi nào tập input trở nên bất biến.
4. Chốt input manifest/snapshot hoặc kế hoạch backfill+change-stream cutover không có gap.
5. Thiết kế YAML/JSON checkpoint có job/partition/query fingerprint, lastCompleted, upperBound, leaseEpoch, checkpointVersion.
6. Implement `claim`, `renew`, `advance`, `markCompleted` bằng CAS và trường owner/epoch đúng.
7. Viết Java `BatchSource` trả sorted pages, validate boundaries và tenant.
8. Viết `IdempotentSink` dùng deterministic `operationId` + version check.
9. Thử `SIGKILL` sau sink ACK trước checkpoint; xác minh effect không bị nhân đôi.
10. Thử mất ACK của checkpoint update; đọc lại state/epoch rồi quyết định retry.
11. Làm worker A hết lease và worker B nhận epoch mới; chứng minh A không thể ghi checkpoint lùi.
12. Tạo một partial batch với E453 lỗi nhưng E454/E455 thành công; chứng minh lastCompleted không vượt E452.
13. Cho input nhận event có eventTime cũ sau khi job đã quét thời gian đó; thiết kế reconciliation.
14. So sánh MongoDB keyset với change-stream resume token, và nêu window khi token không còn history.
15. Duyệt Redis SCAN với duplicate/empty pages; tại sao cursor không chứng minh snapshot?
16. Dùng Redis Streams consumer group và PEL reclaim; ACK sau khi effect thành công.
17. Dùng Cassandra `AsyncResultSet` và paging state; thử lưu token quá sớm làm mất rows trong page.
18. Dùng Neo4j keyset để export nodes có ID ổn định, không dùng bookmark như cursor.
19. Chia job 1 triệu events thành nhiều partitions, xác định nguồn manifest và completion criteria.
20. Có monitoring về checkpoint lag, replay count, ownership conflicts, dead-letter, retention headroom.
21. Viết ít nhất 15 tests của ma trận C01..C60, trong đó có 5 crash/fault injection tests trên backend thật.
22. Chuẩn bị runbook khi input history đã bị TTL xóa và không thể resume trực tiếp.
23. Thử deployment mapper version mới trong lúc job đang dở; thiết kế policy pin/migrate/rebuild.
24. Đề xuất idempotency receipt retention đủ dài hơn vòng đời retry/recovery và thời gian nguồn còn replay được.

**Tiêu chí đạt:** phần việc đã fetch **không** bị coi như đã xử lý, kết quả ở đích có thể kiểm chứng sau replay, checkpoint tiến đơn điệu theo ownership/version, batch không vượt qua lỗ hổng và `COMPLETED` chỉ được công bố khi phạm vi input đã được xác minh.

## 23. Checklist trước khi đưa batch resumable vào production

1. **Định nghĩa tiến độ:** `lastCompleted` là hiệu ứng đã ACK, không phải lastFetched.
2. **Input set rõ:** manifest/snapshot/high watermark kèm invariant về late inserts.
3. **Khóa thứ tự duy nhất:** có tie-breaker, không đổi sau khi quét.
4. **Không dùng OFFSET sâu làm checkpoint:** ưu tiên keyset/partition-specific token đúng contract.
5. **Checkpoint durable:** write concern/RPO/backup/restore/retention được kiểm thử.
6. **Checkpoint có metadata:** jobId, partitionId, tenant, pipelineVersion, schemaVersion, queryFingerprint.
7. **Có upperBound:** job có điều kiện kết thúc, không đuổi mãi các writes mới.
8. **Có CAS/lease/fencing:** worker cũ không được lùi checkpoint.
9. **Sink idempotent:** có stable operation ID và version guard.
10. **Unknown outcome rõ ràng:** timeout sau write không phải confirmed failure.
11. **Checkpoint sau sink ACK:** không commit vị trí khi chưa có durable effect.
12. **Partial batch đúng:** chỉ tiến qua contiguous completed prefix.
13. **Retry bounded:** có backoff, jitter, deadline, không retry storm.
14. **Poison record rõ:** DLQ/receipt bền và skip policy được phê duyệt.
15. **Không nhầm batch với transaction:** Mongo bulk/Redis pipeline/Cassandra BATCH/Neo4j writes khác semantics.
16. **Nguồn có retention headroom:** token/chunk chưa xử lý không bị xóa trước recovery.
17. **MongoDB keyset:** compound index, stable key và collation đúng.
18. **MongoDB change streams:** token sau ACK, cùng pipeline, oplog còn history.
19. **Redis SCAN:** duplicate và empty pages hợp lệ, không là snapshot.
20. **Redis Streams:** XACK sau effect, reclaim pending và retention đúng.
21. **Cassandra paging:** chỉ checkpoint next-page token sau khi xử lý đủ current page.
22. **Cassandra partition model:** batch lớn theo manifest và checkpoint từng partition.
23. **Neo4j:** bookmarks không là business cursor, sessions/resources đóng đúng vòng đời.
24. **Chia shards không chồng lấn:** có manifest và owner cho từng phần.
25. **Completion có đối soát:** không chỉ dùng fetchedCount hoặc progress bar.
26. **Shutdown và crash có test:** SIGTERM graceful và SIGKILL không chạy hook.
27. **Khôi phục từ backup cũ:** replay idempotent, không ghi lùi data version.
28. **Token/PII được bảo vệ:** encryption/ACL, không log raw cursor secrets.
29. **Thay đổi pipeline có policy:** pin version, migrate có audit hoặc rebuild.
30. **Giám sát đủ tín hiệu:** lag, replays, CAS conflicts, DLQ, pool saturation, retention headroom.
31. **Không lạm dụng exactly-once:** phát biểu đúng ranh giới hiệu ứng.
32. **Có runbook không thể resume:** rebuild/backfill/reconcile thay vì ngụy tạo thành công.

## 24. Tài liệu kỹ thuật và những điều cần kiểm tra theo phiên bản

- [MongoDB Change Streams](https://www.mongodb.com/docs/manual/changestreams/): `resumeAfter`, `startAfter`, `invalidate`, resume tokens và yêu cầu oplog history.
- [MongoDB Java Sync Driver](https://www.mongodb.com/docs/drivers/java/sync/current/): `find`, sorting, pagination, bulk writes, write concern và transactions.
- [Redis `SCAN`](https://redis.io/docs/latest/commands/scan/): trùng keys, empty pages, `COUNT` hint và giới hạn snapshot.
- [Redis `XREADGROUP`](https://redis.io/docs/latest/commands/xreadgroup/), [`XPENDING`](https://redis.io/docs/latest/commands/xpending/), [`XAUTOCLAIM`](https://redis.io/docs/latest/commands/xautoclaim/), [`XACK`](https://redis.io/docs/latest/commands/xack/): consumer groups, pending/reclaim/ack.
- [Apache Cassandra Java Driver Paging](https://apache.github.io/cassandra-java-driver/4.18.0/core/paging/): `ResultSet`, `AsyncResultSet`, safe paging state và giới hạn same-statement.
- [Apache Cassandra Java Driver Non-blocking](https://apache.github.io/cassandra-java-driver/4.18.0/core/non_blocking/): async pages và resource lifecycle.
- [Neo4j Java Driver Manual](https://neo4j.com/docs/java-manual/current/): sessions, managed transactions, bookmarks và query patterns.
- [Neo4j Cypher Manual](https://neo4j.com/docs/cypher-manual/current/): `ORDER BY`, keyset, indexes, transaction semantics.
- [Java `ExecutorService` và concurrency APIs](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/package-summary.html): cancellation, thread interruption và lifecycle.

**Giới hạn phiên bản:** token formats và driver APIs có thể thay đổi. Không deserialize Cassandra paging state hoặc Mongo resume token theo cấu trúc tự đoán; không dùng cùng cursor khác query/tenant; không coi Redis SCAN có snapshot nếu keyspace thay đổi. Đối chiếu release đang chạy và kiểm thử trên topology thực, đặc biệt các tình huống failover/TTL.

**Kết luận:** batch chạy lại an toàn là thiết kế **giao thức hoàn tất công việc**, không phải chỉ lưu một số `offset`. Cần chọn tập nguồn và thứ tự ổn định, lưu checkpoint bền **sau khi sink xác nhận**, chấp nhận replay trong crash window nhưng chống hiệu ứng lặp, quản lý lease/CAS/fencing, và chỉ hoàn tất khi mọi partition được đối soát. Với MongoDB, Redis, Cassandra và Neo4j, cursor hoặc paging token giúp tiếp tục truy vấn theo điều kiện nhất định, nhưng **business checkpoint phải chứng minh phần việc nào đã được xử lý an toàn**.
