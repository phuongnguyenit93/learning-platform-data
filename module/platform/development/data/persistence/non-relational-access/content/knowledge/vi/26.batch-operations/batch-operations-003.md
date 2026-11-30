# Giữ ánh xạ giữa bản ghi nguồn và kết quả từng thao tác

Một tiến trình Java nhập **1.200 sự kiện hoàn thành bài học** vào các kho dữ liệu. Hệ thống cắt danh sách thành những batch, bỏ các bản ghi không hợp lệ, gộp một số bản ghi trùng, rồi gửi các lệnh ghi đến MongoDB, Redis, Cassandra hoặc Neo4j. Một batch trả về **ba lỗi có chỉ số**, batch khác trả về một tập **lệnh chưa xử lý**, và batch thứ ba **mất phản hồi sau khi gửi**. Nếu ứng dụng chỉ lưu kết quả “batch thành công/thất bại” hoặc ghép phản hồi với bản ghi nguồn theo thứ tự một cách máy móc, nó có thể:

- Báo sai rằng bản ghi nguồn số 147 thất bại trong khi lỗi thực thuộc thao tác số 12 **của batch đã lọc**.
- Gửi lại toàn bộ batch dù 22 trong 25 lệnh đã được xác nhận xử lý, gây ghi đè dữ liệu mới hoặc side effect lặp.
- Đánh dấu bản ghi đã ghi thành công chỉ vì lệnh không xuất hiện trong danh sách lỗi, dù **write concern** hoặc kết nối mạng khiến kết quả chưa chắc chắn.
- Bỏ sót bản ghi không có item trả về do thao tác **không khớp điều kiện**, bị lọc, hay bị từ chối trước khi gửi.
- Không thể đối soát khi nhận phản hồi lỗi sau khi thứ tự các lệnh bất đồng bộ đã thay đổi.

Đó là lý do chủ đề **“Giữ ánh xạ giữa bản ghi nguồn và kết quả từng thao tác”** không đơn thuần là cộng số thành công. Đây là một hợp đồng về **định danh, thứ tự, bằng chứng hoàn tất và khả năng khôi phục** giữa dữ liệu nguồn và mỗi lệnh gửi tới kho đích.

Bài thuộc chương **Thao tác hàng loạt**, module `DATA_PERSISTENCE_NON_RELATIONAL_ACCESS`: học cách ứng dụng Java truy cập các mô hình lưu trữ NoSQL gồm document (MongoDB), key–value (Redis), wide-column (Cassandra) và graph (Neo4j), đồng thời đánh giá driver, đọc/ghi, chỉ mục, nhất quán, giao dịch, mở rộng và xử lý lỗi. Bài cũng đối chiếu **DynamoDB** vì API batch của nó cho ví dụ rất rõ về kết quả được xử lý một phần. Trọng tâm là cách thiết kế Java adapter có thể **truy vết nguồn → lệnh → kết quả** ngay cả khi có lọc, chia lô, chạy bất đồng bộ, retry, thứ tự trả về khác thứ tự gửi và mất phản hồi.

> **Quy tắc cốt lõi:** Không suy trạng thái của một bản ghi nguồn từ trạng thái chung của cả batch. Mỗi thao tác phải có **một reference ổn định**, kết quả chỉ được ghi nhận ở **mức độ mà phản hồi thực sự chứng minh**, và những kết quả không chắc chắn phải được đối soát hoặc replay theo cơ chế idempotent.

## 1. Hợp đồng dữ liệu: một bản ghi nguồn không đồng nghĩa một thao tác đích

Giả sử nguồn là một event log:

```json
{
  "sourceSystem": "learning-events",
  "sourcePartition": "tenant-t1-user-u42",
  "sourceOffset": "00000147",
  "eventId": "evt-901",
  "eventVersion": 4,
  "tenantId": "t1",
  "userId": "u42",
  "lessonId": "l03",
  "status": "COMPLETED"
}
```

Một event có thể tạo ra:

1. Một lệnh upsert tiến độ người học trong MongoDB.
2. Một lệnh ghi cache trạng thái gần nhất trong Redis.
3. Một lệnh lưu lịch sử hoạt động trong Cassandra.
4. Một lệnh cập nhật quan hệ đã học trong Neo4j.

Đây là **bốn thao tác đích khác nhau** với cùng nguồn. Một lời gọi MongoDB thành công **không** chứng minh Redis/Cassandra/Neo4j cũng đã thành công. Ngược lại, một nguồn có thể bị bỏ qua vì duplicate/version quá cũ, hoặc tạo nhiều thao tác con như ghi event và cập nhật checkpoint.

```mermaid
flowchart LR
  S["Source event evt-901 / offset 147"] --> T["Transform + validate"]
  T --> M["MongoDB: upsert progress"]
  T --> R["Redis: update cache"]
  T --> C["Cassandra: append event"]
  T --> N["Neo4j: update relation"]
  M --> L["Per-operation ledger"]
  R --> L
  C --> L
  N --> L
  L --> A["Ack/checkpoint nguồn khi đạt policy"]
```

Vì vậy đơn vị theo dõi tối thiểu nên là **source record × target operation** (hoặc một business operation ID duy nhất tương đương), không phải chỉ `eventId` nếu một event sinh nhiều side effects.

### 1.1. Ba lớp định danh không được trộn lẫn

| Lớp | Ví dụ | Dùng để làm gì? | Có ổn định khi retry? |
| --- | --- | --- | --- |
| **Source identity** | `learning-events/t1-u42/00000147` | Xác định vị trí bản ghi đầu vào | Phải ổn định khi đọc lại cùng nguồn |
| **Business/event identity** | `evt-901` | Chống xử lý lặp cùng một sự kiện, đối soát | Phải ổn định giữa các lần giao lại |
| **Operation identity** | `evt-901/mongodb-progress/v4` | Dedupe và kiểm toán từng hiệu ứng đích | Phải ổn định cho cùng ý định |
| **Target key** | `(tenantId=t1,userId=u42,lessonId=l03)` | Tìm đối tượng đích để đọc/ghi lại | Ổn định theo nghiệp vụ, nhưng nhiều operation có thể dùng chung |
| **Batch ID** | `batch-2026-11-29-14` | Điều phối một nhóm requests | Có thể đổi khi tách/chạy lại batch |
| **Local request index** | `12` | Tra lỗi có chỉ số trong một lời gọi driver | **Không** ổn định nếu batch được sắp xếp/tách lại |

**Operation ID không phải local index.** Một lần retry có thể chỉ gửi lại ba record, lúc đó operation vốn ở vị trí 12 của batch cũ có thể thành vị trí 0. Nếu lưu “operation 12 đã lỗi” mà không lưu reference, ứng dụng không còn biết nó thuộc event nào.

### 1.2. Một thao tác đích cũng không đồng nghĩa đã thay đổi một bản ghi

Một lệnh `UpdateOne` có thể match 1 document nhưng giá trị đã đúng nên `modifiedCount=0`. Một lệnh `MERGE` Neo4j có thể match node/cạnh đã tồn tại; một lệnh Redis `SETNX` có thể không ghi vì khóa đã có. Những trường hợp này cần phân biệt:

- **Request được xử lý/được xác nhận**.
- **Điều kiện nghiệp vụ có khớp hay không**.
- **Trạng thái dữ liệu thực sự có thay đổi hay không**.
- **Mục tiêu idempotency có được đáp ứng không**.

Không nên đặt tên một trạng thái chung `SUCCESS` rồi suy “đã tạo mới đúng một row”.

## 2. Bốn câu hỏi phải trả lời cho từng dòng nguồn

Mỗi bản ghi đầu vào cần theo dõi ít nhất:

1. **Nó có được chọn gửi không?** Validation, dedupe, route và điều kiện business có thể loại bỏ trước khi gọi database.
2. **Nếu gửi, lệnh nào được tạo?** Target store, key, operation type, payload/version, operation ID và request index.
3. **Response chứng minh được điều gì?** Đã xử lý, chưa xử lý, condition failed, lỗi được chỉ rõ, hay outcome chưa biết?
4. **Cần hành động gì tiếp?** Ack source, retry chỉ phần chưa xử lý, đối soát bằng khóa/operation ID, đưa vào retry queue/DLQ, hoặc báo lỗi cần sửa.

Một bảng mapping trong memory có thể đủ cho **một request ngắn**, nhưng pipeline bền vững phải có nơi lưu **checkpoint/ledger** hoặc cơ chế tái dựng deterministically từ source event khi worker crash.

### 2.1. Mô hình immutable source reference

```java
import java.util.Map;

record SourceRef(
    String sourceSystem,
    String sourcePartition,
    String sourceOffset,
    String eventId,
    long eventVersion
) {}

record OperationRef(
    SourceRef source,
    String operationId,
    String targetStore,
    String targetCollection,
    String operationKind,
    String targetKey,
    String payloadHash
) {}

record SubmittedOperation<T>(
    OperationRef reference,
    int batchNumber,
    int requestIndex,
    T command
) {}
```

`T` là lệnh đã được build cho driver, ví dụ MongoDB `WriteModel<Document>`, Redis command metadata hay DynamoDB `WriteRequest`. Trong thiết kế thật, cần encode `targetKey` theo format rõ, tránh ghép hai trường bằng dấu phân cách có thể gây collision; `payloadHash` nên được tính bằng chuẩn canonical hóa payload đáng tin, không chỉ `toString()` của một object/map tùy thứ tự.

**Bất biến:** Sau khi đã tạo `OperationRef` cho cùng business event và target, retry **không sinh lại operation ID tùy ý**. Nếu input khác payload nhưng giữ cùng operation ID, phải báo **idempotency conflict** thay vì coi đó là cùng một request.

## 3. Mỗi loại kết quả có một mức bằng chứng khác nhau

Không có một enum duy nhất khớp trọn mọi NoSQL driver. Một mô hình trung gian hữu ích:

| Trạng thái | Bằng chứng | Có thể tự ack source? |
| --- | --- | --- |
| `SKIPPED_VALIDATION` | Input không hợp lệ trước khi gửi | Không ack như đã ghi; xử lý theo policy |
| `SKIPPED_DUPLICATE` | Input trùng đã được đối soát | Có thể ack nếu chính sách dedupe được chứng minh |
| `NOT_SUBMITTED` | Chưa được gửi do batch ordered dừng sớm hoặc budget | Không |
| `ACKNOWLEDGED` | Adapter nhận phản hồi xử lý hợp lệ | Tùy operation semantics và durability policy |
| `NO_MATCH` | Có bằng chứng query/update không khớp một nguồn cụ thể | Theo mục tiêu nghiệp vụ |
| `CONDITION_REJECTED` | Lệnh điều kiện bị từ chối, phải xét duplicate/conflict | Không tự coi là thành công |
| `WRITE_REJECTED_KNOWN` | API chỉ rõ một lệnh ghi bị từ chối/lỗi; cần phân loại mã và đối soát | Không tự coi là thành công |
| `UNPROCESSED_RETRYABLE` | API báo rõ lệnh chưa xử lý trong partial response | Không; retry đúng phần này |
| `REJECTED_PERMANENT` | Lỗi validation/schema/permission được xác định | Không; sửa input hoặc cấu hình |
| `UNKNOWN_OUTCOME` | Timeout/reset/write concern làm kết quả không xác định | Không ack; đối soát/replay idempotent |
| `BUDGET_EXHAUSTED` | Hết attempts/deadline khi còn việc | Giữ lại để retry/điều tra |

**`ACKNOWLEDGED` không có nghĩa “đã sửa chính xác một bản ghi”.** Với bulk API, driver có thể chỉ có tổng `matchedCount` và `modifiedCount` cho cả batch; không có trạng thái riêng cho mỗi `UpdateOne`. Khi chưa có bằng chứng chi tiết, không tự đánh dấu `NO_MATCH` hoặc `MODIFIED` cho từng source row.

### 3.1. Phân biệt lỗi có phản hồi với mất phản hồi

```mermaid
flowchart TD
  A["Gửi một nhóm thao tác"] --> B{"Có response hợp lệ?"}
  B -->|Có| C{"Có per-item error/unprocessed?"}
  C -->|Không| D["Acknowledged theo API semantics"]
  C -->|Có| E["Map theo index/key/operation ref"]
  E --> F["Retry phần unprocessed hoặc xử lý lỗi rõ"]
  B -->|Không, timeout/reset| U["UNKNOWN_OUTCOME"]
  U --> R["Reconcile bằng op ID/version/key hoặc replay idempotent"]
```

Một ngoại lệ do client mất kết nối **không phải** bằng chứng server rollback toàn bộ. Và “response HTTP 200” **không phải** bằng chứng không có `UnprocessedItems` của DynamoDB hoặc không có phản hồi thất bại riêng của một số kiểu pipeline.

### 3.2. “Một batch atomic” khác “mỗi item có status”

Một giao dịch Neo4j chứa 100 lệnh có thể commit hoặc rollback **cả transaction**, nhưng một truy vấn `UNWIND` trả 80 row không tự nói 20 nguồn còn lại bị lỗi. Chúng có thể bị loại bởi `MATCH`, `WHERE`, hoặc trùng được gộp. Cassandra logged batch cũng không cung cấp bảng kết quả success/failure cho từng CQL statement như một API trả `List<Outcome>`. Cần hiểu atomicity, isolation và response contract **riêng** từng hệ.

## 4. Vì sao ánh xạ theo vị trí dễ sai sau lọc và chia batch?

Giả sử nguồn có 8 bản ghi:

| Source ordinal | Event | Validation/transform | Thao tác gửi |
| ---: | --- | --- | --- |
| 0 | `e100` | hợp lệ | Mongo upsert |
| 1 | `e101` | sai schema | không gửi |
| 2 | `e102` | hợp lệ | Mongo upsert |
| 3 | `e103` | trùng `e102` | bỏ theo dedupe policy |
| 4 | `e104` | hợp lệ | Mongo upsert |
| 5 | `e105` | hợp lệ | Mongo upsert |
| 6 | `e106` | hợp lệ | Mongo upsert |
| 7 | `e107` | hợp lệ | Mongo upsert |

Danh sách thao tác thực sau transform: `[e100,e102,e104,e105,e106,e107]`. Khi cắt batch size 3:

```text
Batch 0:
  request index 0 -> source ordinal 0 -> e100
  request index 1 -> source ordinal 2 -> e102
  request index 2 -> source ordinal 4 -> e104

Batch 1:
  request index 0 -> source ordinal 5 -> e105
  request index 1 -> source ordinal 6 -> e106
  request index 2 -> source ordinal 7 -> e107
```

Một lỗi có `index=1` trong **batch 1** thuộc `e106`, **không phải** source ordinal 1 (`e101`) và cũng không phải e102. Nếu worker tách lại các retry vào batch mới, vị trí có thể đổi lần nữa. Vì thế cần map `(batch/request identity, requestIndex) → OperationRef → SourceRef`.

### 4.1. Không dùng riêng index như mã định danh toàn cục

`index=1` chỉ có nghĩa trong request response chứa nó. Không lưu một bảng toàn hệ `errorIndex=1` để đối soát. Cần:

```text
requestAttemptId
batchId / subBatchId
localRequestIndex
operationId
sourceRef
targetKey
driverResponseCategory
timestamp
```

Một command bị gửi lại có thể xuất hiện ở nhiều attempts. Ledger cần cho phép nhiều attempt records cùng tham chiếu **một operation ID ổn định**.

### 4.2. Dedupe không được làm mất nguồn nào đã được quyết định

Nếu `e103` trùng `e102` và không gửi, cần một record `SKIPPED_DUPLICATE(source=e103, canonical=e102)` để đối soát. Nếu cùng payload và cùng event ID nhưng hai nguồn đã có side effect khác nhau, dedupe theo nội dung thô không đủ an toàn.

Dedupe key phải phù hợp nghiệp vụ, ví dụ `(tenantId,eventId,targetOperationKind)`. Hai events khác event ID nhưng cùng `lessonId` có thể là hai sự kiện hợp lệ; không gộp vô điều kiện chỉ vì chúng cập nhật cùng một target key.

## 5. Phân biệt identity, mapping, order và state

| Khái niệm | Cần giữ ổn định? | Tại sao |
| --- | --- | --- |
| `SourceRef` | Có | Chỉ ra input nào phát sinh lệnh |
| `OperationRef` | Có | Idempotency, audit, replay, status |
| `TargetKey` | Có theo nghiệp vụ | Kiểm tra đối tượng sau unknown outcome |
| `RequestAttemptId` | Mới cho mỗi lần gửi | Gắn response/lỗi của từng lần gọi |
| `requestIndex` | Mới theo request | Mongo indexed error/upsert mapping |
| `SubmissionOrder` | Có ý nghĩa với API ordered | Xác định tail chưa được thử |
| `CompletionOrder` | Có thể khác | Futures/callbacks hoàn thành không theo đầu vào |
| `PayloadHash` | Bất biến cho cùng intent | Phân biệt duplicate hợp lệ với conflict |
| `FinalOutcome` | Cập nhật đơn điệu theo bằng chứng | Tránh downgrade từ applied sang unknown do retry muộn |

**Không dùng thứ tự hoàn thành tương đương thứ tự nguồn**. Một async task thứ 50 có thể hoàn thành trước task thứ 2. Nếu liên tục append results rồi `zip` với source input, mapping sai ngay khi hoàn thành out-of-order.

## 6. Mô hình Java cho ledger của từng thao tác

Một adapter nên trả về result có identity, không trả đơn thuần `List<Boolean>`:

```java
enum OutcomeKind {
    SKIPPED_VALIDATION,
    SKIPPED_DUPLICATE,
    NOT_SUBMITTED,
    ACKNOWLEDGED,
    NO_MATCH,
    CONDITION_REJECTED,
    WRITE_REJECTED_KNOWN,
    UNPROCESSED_RETRYABLE,
    REJECTED_PERMANENT,
    UNKNOWN_OUTCOME,
    BUDGET_EXHAUSTED
}

record OperationOutcome(
    OperationRef operation,
    String attemptId,
    OutcomeKind kind,
    String errorCategory,
    String evidence,
    boolean requiresReconciliation
) {}
```

`errorCategory` nên là code đã chuẩn hóa, không chứa payload nhạy cảm hoặc thông tin xác thực; `evidence` chỉ lưu thông tin đủ để kiểm toán, như driver error code/index, request ID, version hoặc kết quả đối soát. Đừng lưu cả exception message thô vào public API nếu nó có thể chứa key/payload bí mật.

### 6.1. Bất biến thiết kế result ledger

1. Mỗi **source operation** có ID duy nhất và kết quả truy vết được.
2. Một operation có thể có nhiều attempts, nhưng chỉ một **ý định nghiệp vụ**.
3. Trạng thái đã được xác minh không bị ghi lùi bởi response đến muộn từ attempt cũ.
4. Lỗi tạm thời không bị lẫn với input sai.
5. Không xoá mất pending work khi hết retry budget.
6. Ack/checkpoint nguồn chỉ khi **các operation bắt buộc** đạt policy hoàn tất.
7. Những side effects không thể rollback giữa các kho cần cơ chế outbox/saga/compensation hoặc chấp nhận eventual consistency.
8. Lưu khả năng phân biệt `APPLIED`, `ALREADY_APPLIED`, `NO_MATCH` chỉ khi API hoặc bước readback **thực sự cung cấp bằng chứng**.

### 6.2. Thí dụ ledger sau một lần gửi

```text
source=event-100  op=mongo-progress/v4 attempt=a1  ACKNOWLEDGED
source=event-101  op=mongo-progress/v4 attempt=none SKIPPED_VALIDATION
source=event-102  op=mongo-progress/v4 attempt=a1  REJECTED_PERMANENT(E11000)
source=event-103  op=mongo-progress/v4 attempt=none SKIPPED_DUPLICATE(event-102)
source=event-104  op=mongo-progress/v4 attempt=a1  ACKNOWLEDGED
source=event-105  op=redis-cache/v4     attempt=a2  UNKNOWN_OUTCOME
```

Dòng `e103` không bị mất chỉ vì không có request gửi, và `e105` không bị đánh dấu là thất bại chắc chắn chỉ vì không nhận ACK từ Redis.

## 7. Quy trình pipeline: mapping trước khi gọi driver

```mermaid
flowchart TD
  A["Source records + stable IDs"] --> B["Validate / route / canonical dedupe"]
  B --> C["Emit one or more OperationRef per source"]
  C --> D["Build immutable batch commands + index map"]
  D --> E["Submit with attempt ID"]
  E --> F{"Complete API response?"}
  F -->|Có| G["Interpret indexed/keyed/per-command status"]
  F -->|Không| H["Mark UNKNOWN_OUTCOME"]
  G --> I["Update durable outcome ledger"]
  H --> I
  I --> J{"All mandatory target operations resolved?"}
  J -->|Có| K["Advance source checkpoint"]
  J -->|Không| L["Retry pending / reconcile / DLQ"]
```

Bước **build immutable batch commands + index map** rất quan trọng. Nếu vừa đang gửi request vừa xóa/sắp xếp `List<WriteModel>`, error indexes có thể không còn khớp. Chỉ build, đóng băng danh sách, tạo map và gửi. Việc retry tạo **batch mới** với map mới, vẫn trỏ về những `OperationRef` cũ.

### 7.1. Không ack toàn bộ Kafka partition khi có một operation chưa rõ

Nếu nguồn là Kafka, offset có semantics **tích lũy theo partition**: commit qua offset N ngụ ý những record trước đó đã đạt policy. Một event ở offset 147 còn `UNKNOWN_OUTCOME` có thể khiến checkpoint không được vượt qua nếu chưa có một **durable retry/outbox handoff** bảo đảm record đó sẽ không mất. Không thể chỉ nhìn batch cuối đã thành công rồi commit offset mới nhất nếu những offset trước còn pending trong memory.

Nếu dùng queue có ACK từng message, vẫn cần phân biệt một message đã chuyển công việc bền vững sang retry queue với việc tất cả side effect đã thành công. Không có lời hứa “exactly once across MongoDB, Redis, Cassandra, Neo4j” chỉ vì source broker có transactional producer.

## 8. Mỗi kho trả bằng chứng gì?

| Hệ và API | Có thứ tự per-command? | Bằng chứng per-item có thể đọc được | Điều **không** nên suy |
| --- | --- | --- | --- |
| **MongoDB `bulkWrite`** | Lỗi/upsert thường có **index của operation trong batch** | `writeErrors[index]`, `upserts[index]`, counters tổng, write concern errors | Counters tổng không cho biết chính xác từng update match/modified |
| **Redis pipeline** | Mỗi queued command có reply/future tương ứng theo thứ tự command **trên cùng connection** | Reply/exception theo từng command/future | Pipeline không làm toàn nhóm atomic; timeout không chứng minh rollback |
| **Cassandra `BatchStatement`** | Không có list status từng CQL statement | Kết quả mức batch/transaction semantics | Không có per-row success bitmap dù tên là “batch” |
| **Cassandra async single statements** | Futures có thể hoàn thành khác thứ tự | Kết quả/error đi với chính future của statement | Không ghép completion order với source list |
| **Neo4j `UNWIND`** | Row trả về theo query logic, không hứa thứ tự nếu không `ORDER BY` | Có thể `RETURN row.opId` hoặc `row.sourceIndex` | `MATCH`/`WHERE` có thể loại row; không có row không tự là lỗi write |
| **DynamoDB `BatchWriteItem`** | `UnprocessedItems` là tập request chưa xử lý, **không có index positional** | Map table → những `WriteRequest` chưa xử lý | HTTP 200 không đảm bảo mọi operation hoàn tất |
| **DynamoDB `BatchGetItem`** | `Responses` không đảm bảo thứ tự input | Items trả về và `UnprocessedKeys` | Key not found khác key chưa xử lý; không ánh xạ theo vị trí |

Chọn **chiến lược ánh xạ phù hợp với phản hồi của từng API**; không thể xây một hàm `zip(inputs,results)` duy nhất dùng đúng cho mọi hệ.
## 9. MongoDB: `bulkWrite`, `writeErrors[index]` và `upserts[index]`

MongoDB Java Sync Driver hỗ trợ `MongoCollection.bulkWrite(List<WriteModel<T>>, BulkWriteOptions)`. Phản hồi có:

- `BulkWriteResult`: bộ đếm tổng như inserted, matched, modified, deleted và danh sách upserts.
- `MongoBulkWriteException`: chứa thông tin về các lỗi ghi của một số operation, write concern error và phần kết quả đã có thể được xác nhận.
- `BulkWriteError.getIndex()`: chỉ số **operation trong danh sách bulk đưa tới lời gọi driver**, không phải số thứ tự của bản ghi nguồn trước khi lọc/tách batch.
- `BulkWriteUpsert.getIndex()`: ánh xạ từ **vị trí update model** đến ID bản ghi được upsert. Không phải mảng kết quả có đúng một phần tử cho mỗi nguồn.

### 9.1. `ordered=true` và `ordered=false` đổi cách xử lý lỗi

| Cấu hình | Tác động | Khi thấy lỗi ở index 2 |
| --- | --- | --- |
| `ordered(true)` | Thực thi theo thứ tự và dừng ở lỗi ghi đầu tiên trong điều kiện bình thường | Những operation sau lỗi có thể **chưa được gửi/thử** |
| `ordered(false)` | Driver/server có thể sắp xếp, chạy các thao tác độc lập và tiếp tục khi gặp lỗi ghi | Các operation khác có thể đã xử lý; **không** lấy lỗi index 2 làm ranh giới dừng |
| Write concern failure | Mức xác nhận độ bền/replication theo yêu cầu không đạt | Kết quả của một số hoặc toàn bulk có thể **không chắc chắn** |
| Mất kết nối trước response | Client không có phản hồi đầy đủ | Không biết chắc những operation nào đã commit |

Ví dụ một bulk **ordered** có `error index=2`: nếu server xử lý theo hợp đồng ordered và lỗi không phải loại làm kết quả mơ hồ, những operation đứng sau index 2 chưa được thực hiện trong luồng đó. Nhưng không áp quy tắc này cho **unordered**, lỗi mạng hoặc write concern không được đáp ứng.

### 9.2. Build `WriteModel` và danh sách reference cùng lúc

Ví dụ dùng create-only document có `_id` ổn định theo `tenantId + eventId`, nhằm cho phép đối soát duplicate:

```java
import com.mongodb.client.model.InsertOneModel;
import com.mongodb.client.model.WriteModel;
import org.bson.Document;

import java.util.ArrayList;
import java.util.List;

record ActivityEvent(
    SourceRef source,
    String tenantId,
    String eventId,
    String lessonId,
    String payloadHash
) {}

record PreparedMongoBulk(
    List<WriteModel<Document>> models,
    List<OperationRef> refs
) {}

static PreparedMongoBulk prepareMongoBulk(
        List<ActivityEvent> events) {

    List<WriteModel<Document>> models = new ArrayList<>();
    List<OperationRef> refs = new ArrayList<>();

    for (ActivityEvent e : events) {
        // Ví dụ tạo một ID từ các thành phần đã chuẩn hóa.
        // Production nên dùng codec/ID không thể bị trùng do dấu ngăn cách.
        String documentKey = e.tenantId() + ":" + e.eventId();

        Document doc = new Document("_id", documentKey)
            .append("tenantId", e.tenantId())
            .append("eventId", e.eventId())
            .append("lessonId", e.lessonId())
            .append("payloadHash", e.payloadHash());

        models.add(new InsertOneModel<>(doc));
        refs.add(new OperationRef(
            e.source(),
            e.eventId() + "/mongo-activity/v1",
            "mongodb",
            "LearningActivity",
            "INSERT_ONE",
            documentKey,
            e.payloadHash()
        ));
    }

    return new PreparedMongoBulk(
        List.copyOf(models),
        List.copyOf(refs)
    );
}
```

Với một entry ở `models.get(i)`, source operation là `refs.get(i)`. Không cần giả `eventId` đã được encode sang `_id` bằng một định dạng toàn cầu; ví dụ chỉ yêu cầu ID **ổn định và không collision** trong schema thực.

**Ràng buộc quan trọng:** Nếu `events` có hai bản ghi cùng `tenantId,eventId` nhưng payload khác, không gửi hai `InsertOneModel` rồi coi duplicate key là “đã có dữ liệu giống hệt”. Phải đối soát `payloadHash` và version. Một unique key chỉ xác minh cùng ID; nó không chứng minh cùng ý định.

### 9.3. Java map indexed write errors về `OperationRef`

```java
import com.mongodb.MongoBulkWriteException;
import com.mongodb.MongoException;
import com.mongodb.bulk.BulkWriteError;
import com.mongodb.client.MongoCollection;
import com.mongodb.client.model.BulkWriteOptions;
import com.mongodb.client.model.WriteModel;
import org.bson.Document;

import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

static List<OperationOutcome> runMongoUnordered(
        MongoCollection<Document> collection,
        PreparedMongoBulk prepared,
        String attemptId) {

    List<WriteModel<Document>> models = prepared.models();
    List<OperationRef> refs = prepared.refs();

    if (models.size() != refs.size()) {
        throw new IllegalArgumentException("Mismatched mapping");
    }

    try {
        // Chỉ trả đầy đủ khi server/driver xác nhận
        // theo write concern đã cấu hình.
        collection.bulkWrite(
            models,
            new BulkWriteOptions().ordered(false)
        );

        List<OperationOutcome> result = new ArrayList<>();
        for (OperationRef ref : refs) {
            result.add(new OperationOutcome(
                ref, attemptId, OutcomeKind.ACKNOWLEDGED,
                null, "bulkWrite returned acknowledged response", false
            ));
        }
        return List.copyOf(result);

    } catch (MongoBulkWriteException failure) {
        Map<Integer, BulkWriteError> errors = new HashMap<>();
        for (BulkWriteError error : failure.getWriteErrors()) {
            errors.put(error.getIndex(), error);
        }

        boolean concernUnknown =
            failure.getWriteConcernError() != null;
        List<OperationOutcome> result = new ArrayList<>();

        for (int i = 0; i < refs.size(); i++) {
            OperationRef ref = refs.get(i);
            BulkWriteError error = errors.get(i);

            if (error != null) {
                // Duplicate key 11000 cần đối soát payload/operation ID.
                result.add(new OperationOutcome(
                    ref, attemptId,
                    OutcomeKind.WRITE_REJECTED_KNOWN,
                    "MONGO_WRITE_" + error.getCode(),
                    "write error at bulk operation index " + i,
                    true
                ));
            } else if (concernUnknown) {
                result.add(new OperationOutcome(
                    ref, attemptId,
                    OutcomeKind.UNKNOWN_OUTCOME,
                    "WRITE_CONCERN",
                    "write concern not satisfied",
                    true
                ));
            } else {
                // Unordered bulk: không có lỗi riêng ở index này.
                // Không suy modifiedCount cho riêng operation.
                result.add(new OperationOutcome(
                    ref, attemptId,
                    OutcomeKind.ACKNOWLEDGED,
                    null, "not listed as an indexed write error", false
                ));
            }
        }
        return List.copyOf(result);

    } catch (MongoException failure) {
        // Phân loại exception ở tầng cao hơn:
        // timeout/network có thể là UNKNOWN_OUTCOME;
        // validation/auth thường là lỗi cố định.
        List<OperationOutcome> unknown = new ArrayList<>();
        for (OperationRef ref : refs) {
            unknown.add(new OperationOutcome(
                ref, attemptId, OutcomeKind.UNKNOWN_OUTCOME,
                "MONGO_COMMAND_UNCONFIRMED",
                "no usable per-operation bulk response",
                true
            ));
        }
        return List.copyOf(unknown);
    }
}
```

**Giới hạn cố ý của ví dụ:** Nó minh họa **khả năng giữ mapping khi response có lỗi chỉ số**, không phải thư viện phân loại lỗi MongoDB hoàn chỉnh. Một số lỗi là lỗi nghiệp vụ/quyền, không phải timeout; production phải phân loại theo error code/driver exception, retryability labels và log. `WRITE_REJECTED_KNOWN` chỉ có nghĩa đã xác định lệnh bị từ chối: lỗi duplicate key 11000 có thể là retry trùng ý định hoặc xung đột dữ liệu, cần đối soát trước khi xếp terminal.

Ngoài ra, hãy cấu hình **write concern được xác nhận** khi muốn dùng `ACKNOWLEDGED`. Với `w:0` (unacknowledged writes), không được tuyên bố per-operation success; exception hoặc response counters có thể khác về khả năng quan sát. Mọi `ACKNOWLEDGED` ở đây chỉ là xác nhận theo write concern của lời gọi, **không** chứng minh read model khác hoặc downstream đã cập nhật.

### 9.4. `upserts[index]` và bộ đếm tổng không phải bảng trạng thái riêng

Một unordered bulk có ba `UpdateOneModel`:

```text
index 0 -> source e100 -> matched 1, modified 0
index 1 -> source e101 -> matched 0, inserted via upsert
index 2 -> source e102 -> matched 1, modified 1

BulkWriteResult:
  matchedCount = 2
  modifiedCount = 1
  upserts = [{index: 1, id: "..."}]
```

`upserts[0].index=1` cho thấy **operation ở vị trí 1** đã tạo document. Nhưng từ `matchedCount=2, modifiedCount=1`, không thể xác định chắc **index 0 hay index 2** là operation đã sửa dữ liệu nếu không có bằng chứng khác. Nếu API đòi outcome kiểu `CREATED`/`UPDATED`/`UNCHANGED` **cho từng nguồn**, cần đường ghi trả kết quả từng lệnh, query/readback qua operation ID, hoặc thiết kế audit/version thích hợp; đừng suy diễn từ counters.

### 9.5. Update có điều kiện và duplicate key khi upsert

Với `upsert=true`, hai writer cạnh tranh có thể đụng unique key, nhất là filter không khớp với unique index hoặc có trường version/soft-delete. MongoDB duplicate error code `11000` **không tự có nghĩa retry cùng request đã thành công**; một process khác cũng có thể tạo document có cùng business key nhưng payload khác. Đọc lại bằng key duy nhất và so `operationId/payloadHash/version` trước khi đổi trạng thái thành `ALREADY_APPLIED`.

## 10. DynamoDB: `UnprocessedItems` phải map bằng khóa, không bằng index

`BatchWriteItem` của DynamoDB nhận tối đa 25 `PutRequest`/`DeleteRequest` hợp lệ trong một lần gọi (cùng các giới hạn payload/cấu trúc khác). Nó **không** trả một list chứa `success=true/false` cho 25 phần tử. Một response thành công có thể chứa `UnprocessedItems` — những request **chưa xử lý** mà ứng dụng cần thử lại đúng phần đó.

```text
Source operations:
  e100 -> Put PK=T#t1#USER#u1, SK=LESSON#l1
  e101 -> Put PK=T#t1#USER#u2, SK=LESSON#l2
  e102 -> Put PK=T#t1#USER#u3, SK=LESSON#l3

BatchWriteItem response:
  UnprocessedItems = {
    "Progress": [Put(PK=T#t1#USER#u3, SK=LESSON#l3)]
  }

=> Chỉ operation e102 cần retry trong partial response này.
=> Không gửi lại e100/e101 chỉ vì batch ban đầu có 3 item.
```

**Không dựa trên vị trí trong `UnprocessedItems`**. Map này có thể nhóm theo nhiều bảng, thứ tự request có thể khác đầu vào. Khóa phải chứa **table name + toàn bộ partition/sort key đúng schema**. Nếu một batch có hai lệnh vào cùng item, DynamoDB có thể từ chối request; phải kiểm tra trùng target key trước khi gửi.

### 10.1. Java AWS SDK 2.x: định danh của một WriteRequest

```java
import software.amazon.awssdk.services.dynamodb.model.AttributeValue;
import software.amazon.awssdk.services.dynamodb.model.WriteRequest;

import java.util.Map;

record DynamoItemKey(String table, String pk, String sk) {}

static DynamoItemKey itemKey(
        String table,
        WriteRequest write) {

    Map<String, AttributeValue> values =
        write.putRequest() != null
            ? write.putRequest().item()
            : write.deleteRequest().key();

    AttributeValue pk = values.get("PK");
    AttributeValue sk = values.get("SK");

    if (pk == null || sk == null ||
        pk.s() == null || sk.s() == null) {
        throw new IllegalArgumentException(
            "Missing string PK/SK in example schema");
    }
    return new DynamoItemKey(table, pk.s(), sk.s());
}
```

Đây là hàm **riêng cho bảng bài tập có PK/SK kiểu String**, không phải encoder tổng quát cho mọi bảng DynamoDB. Bảng khác có thể dùng partition-only key, numeric/binary key; khi đó cần chuẩn hóa `AttributeValue` theo type một cách chính xác. **Đừng chỉ dùng SK hoặc event ID** nếu chúng không duy nhất trong toàn phạm vi bảng.

### 10.2. Map thành công và chưa xử lý bằng khóa item

```java
import software.amazon.awssdk.services.dynamodb.DynamoDbClient;
import software.amazon.awssdk.services.dynamodb.model.BatchWriteItemRequest;
import software.amazon.awssdk.services.dynamodb.model.BatchWriteItemResponse;
import software.amazon.awssdk.services.dynamodb.model.WriteRequest;

import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;

static List<OperationOutcome> mapBatchWriteResponse(
        String table,
        List<SubmittedOperation<WriteRequest>> submitted,
        BatchWriteItemResponse response,
        String attemptId) {

    List<WriteRequest> remaining = response
        .unprocessedItems()
        .getOrDefault(table, List.of());

    Set<DynamoItemKey> remainingKeys = new HashSet<>();
    for (WriteRequest write : remaining) {
        remainingKeys.add(itemKey(table, write));
    }

    List<OperationOutcome> outcomes = new ArrayList<>();
    Set<DynamoItemKey> allKeys = new HashSet<>();

    for (SubmittedOperation<WriteRequest> op : submitted) {
        DynamoItemKey key = itemKey(table, op.command());

        // DynamoDB BatchWrite không cho nhiều request cùng item
        // trong một batch; validate thay vì đoán cách ghép.
        if (!allKeys.add(key)) {
            throw new IllegalArgumentException(
                "Duplicate target item in batch: " + key);
        }

        boolean pending = remainingKeys.contains(key);
        outcomes.add(new OperationOutcome(
            op.reference(), attemptId,
            pending ? OutcomeKind.UNPROCESSED_RETRYABLE
                    : OutcomeKind.ACKNOWLEDGED,
            pending ? "DDB_UNPROCESSED" : null,
            pending ? "returned in UnprocessedItems"
                    : "processed according to BatchWrite response",
            false
        ));
    }
    return List.copyOf(outcomes);
}
```

**Tiền điều kiện bắt buộc:** response ở đây phải đến từ **đúng request** có danh sách `submitted` này, bảng có đúng khóa `PK/SK`, không trùng target key, và caller đã xác thực rằng các khóa xuất hiện trong `UnprocessedItems` đều thuộc input. Code minh họa **chưa** so khớp tập remaining với input, chưa xử lý nhiều tables hoặc ngoại lệ SDK. Production nên kiểm tra remaining keys là subset của submitted keys; nếu có key lạ hoặc response bất thường, đừng đánh dấu các operation còn lại là thành công.

### 10.3. Response lỗi hẳn không có `UnprocessedItems` đáng tin cậy

Nếu `BatchWriteItem` ném timeout/reset trước khi nhận phản hồi, ứng dụng **không có map `UnprocessedItems`** để biết những thao tác nào đã xử lý. Với `PutRequest` vô điều kiện, replay có thể ghi đè bản mới hơn. Chọn cơ chế idempotency theo khóa/version/operation ID, conditional `PutItem`/`UpdateItem` khi cần invariant, hoặc đối soát; **không** biến unknown thành “retry toàn bộ chắc chắn vô hại”.

### 10.4. `BatchGetItem` có hai kiểu vắng mặt

`BatchGetItem` trả:

- `Responses`: các item đã tìm được, **không bảo đảm thứ tự tương ứng input**.
- `UnprocessedKeys`: những khóa chưa được xử lý.
- Key không có trong cả `Responses` lẫn `UnprocessedKeys`: có thể là **không tìm thấy** ở lần đọc được thực hiện.

Ví dụ đầu vào 5 keys: `[A,B,C,D,E]`. Response trả item `B,D` và `UnprocessedKeys=[C]`. Nếu input hợp lệ, keys riêng biệt, projection giữ khóa, **A/E** là những key được xử lý nhưng không trả item ở response đó; không xếp C vào nhóm not-found.

Khi dùng `ProjectionExpression`, cần yêu cầu đủ **PK/SK** để map mỗi returned item về input. Không chỉ lấy `Responses` thành list và `zip` với danh sách nguồn.
## 11. Redis pipeline: gắn `RedisFuture` với đúng nguồn, không `zip` theo thời điểm hoàn thành

Redis pipeline giúp gửi nhiều command trên một connection mà không cần chờ từng round trip. Với RESP và một connection thông thường, replies tương ứng với thứ tự commands được gửi **trên connection đó**; thư viện như Lettuce cung cấp **future cho mỗi command**. Tuy nhiên:

- Pipeline **không** biến toàn nhóm thành transaction nguyên tử.
- Một command có thể trả lỗi trong khi những command trước/sau được thực hiện.
- Với async callbacks, **thứ tự callback hoàn thành** có thể không phải thứ tự bản ghi nguồn hoặc thứ tự bạn append vào queue kết quả.
- Timeout của future chỉ cho biết Java không nhận được kết quả đúng hạn, **không** xác nhận Redis chưa thực thi command.
- Redis Cluster có routing theo node và các pipeline semantics khác; không tự suy một thứ tự toàn cục cho nhiều connections.

### 11.1. Ví dụ Lettuce: record đi cùng future

```java
import io.lettuce.core.RedisClient;
import io.lettuce.core.RedisFuture;
import io.lettuce.core.api.StatefulRedisConnection;
import io.lettuce.core.api.async.RedisAsyncCommands;

import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.TimeUnit;

record RedisWrite(String key, String value) {}
record IssuedRedis(
    OperationRef reference,
    RedisFuture<String> future
) {}

static List<OperationOutcome> pipelineRedis(
        RedisClient client,
        List<SubmittedOperation<RedisWrite>> submitted,
        String attemptId) throws InterruptedException {

    List<OperationOutcome> outcomes = new ArrayList<>();

    // Demo dùng connection riêng: không tắt autoflush trên
    // connection đang được chia sẻ với request khác.
    try (StatefulRedisConnection<String, String> connection =
             client.connect()) {

        RedisAsyncCommands<String, String> commands =
            connection.async();
        List<IssuedRedis> issued = new ArrayList<>();

        connection.setAutoFlushCommands(false);
        try {
            for (SubmittedOperation<RedisWrite> item : submitted) {
                RedisWrite write = item.command();
                RedisFuture<String> future =
                    commands.set(write.key(), write.value());

                issued.add(new IssuedRedis(
                    item.reference(), future));
            }
            connection.flushCommands();
        } finally {
            connection.setAutoFlushCommands(true);
        }

        long deadline = System.nanoTime()
            + TimeUnit.MILLISECONDS.toNanos(800);

        for (IssuedRedis item : issued) {
            try {
                long remaining = deadline - System.nanoTime();

                if (remaining <= 0) {
                    throw new java.util.concurrent.TimeoutException(
                        "Redis pipeline deadline exhausted");
                }

                String reply = item.future().get(
                    remaining, TimeUnit.NANOSECONDS);

                outcomes.add(new OperationOutcome(
                    item.reference(),
                    attemptId,
                    "OK".equals(reply)
                        ? OutcomeKind.ACKNOWLEDGED
                        : OutcomeKind.UNKNOWN_OUTCOME,
                    null,
                    "Redis command reply recorded",
                    !"OK".equals(reply)
                ));
            } catch (java.util.concurrent.TimeoutException |
                     java.util.concurrent.ExecutionException error) {
                outcomes.add(new OperationOutcome(
                    item.reference(),
                    attemptId,
                    OutcomeKind.UNKNOWN_OUTCOME,
                    "REDIS_COMMAND_UNCONFIRMED",
                    "future did not yield trusted success reply",
                    true
                ));
            }
        }
    }

    return List.copyOf(outcomes);
}
```

**Ví dụ dùng `SET` thường, không phải `SET NX`:** lệnh `SET` thành công thường trả `OK`. Reply khác mong đợi được tạm xếp `UNKNOWN_OUTCOME` để buộc phân loại/đối soát; trong production phải diễn giải theo đúng loại command. Khi `SET NX` được dùng, reply có thể `null` vì key đã tồn tại — đây là **điều kiện không thỏa**, không phải lỗi mạng, và cần enum/trạng thái riêng.

**Lưu ý để vận hành đúng:**

- `client` là RedisClient được tạo và tái sử dụng ở application lifecycle. Mở/đóng connection riêng cho mỗi batch trong ví dụ chỉ làm rõ ownership; production dùng pool/long-lived connections với bảo vệ đồng thời đúng.
- Việc `setAutoFlushCommands(false)` trên connection dùng chung có thể giữ commands của request khác; phải sở hữu connection hoặc có thiết kế pipeline riêng.
- Nếu exception xảy ra **trong quá trình dispatch/flush** trước vòng đọc futures, đoạn minh họa có thể ném ngoại lệ. Tầng bao ngoài phải bảo toàn submitted references và ghi `UNKNOWN_OUTCOME` cho các commands chưa xác định; không quên chúng.
- Nếu thread bị interrupt, Java phải giữ cờ interrupt và chuyển những kết quả chưa xác minh sang pending/unknown. Đừng nuốt `InterruptedException` rồi ack toàn bộ.
- Nếu future timeout, nó vẫn có thể hoàn thành sau đó; ledger phải tránh một ACK đến muộn ghi đè trạng thái của retry mới không theo policy.
- Với Redis Cluster, kết nối/routing/reply phải theo abstraction cluster client phù hợp; code này dùng **standalone RedisClient** để dạy quan hệ future–source.

### 11.2. Có transaction Redis thì semantics khác

`MULTI/EXEC` có thể gom các lệnh thành transaction trên một Redis connection, nhưng phản hồi `EXEC` vẫn có danh sách reply tương ứng lệnh trong transaction, và **lỗi runtime của một command không tự rollback mọi command khác giống cơ sở dữ liệu SQL**. Redis transaction không phải một giao dịch phân tán giữa Redis–MongoDB–Cassandra. Đừng coi `EXEC` trả response là chứng cứ cache đã cập nhật mọi target nếu một command có lỗi hoặc reply chưa được kiểm tra.

### 11.3. Batch update cache theo version

Một `SET key value` không điều kiện có thể bị replay và đè kết quả mới hơn. Nếu cache của tiến độ người học chỉ được cập nhật khi event version tăng, dùng Lua script/Redis Function hoặc thao tác có điều kiện phù hợp để kiểm tra version nguyên tử cho **mỗi key**, rồi gắn reply với operation ID. Đừng dùng pipeline của nhiều `GET` rồi `SET` như một compare-and-set nguyên tử khi có concurrent writers.

## 12. Cassandra: `BatchStatement` không có per-row result; futures riêng mới có ánh xạ chi tiết

Trong Cassandra, khái niệm `BATCH` thường bị hiểu nhầm như một “bulk API có 100 success flags”. Thực tế:

- `LOGGED BATCH` dùng cơ chế batch log để hỗ trợ atomicity của nhóm mutations theo các bảo đảm của Cassandra, **không** tạo isolation kiểu SQL transaction tổng quát và không trả success/failure riêng cho từng statement.
- `UNLOGGED BATCH` không có batch log bảo vệ atomicity giữa nhiều partition; nó thường không giúp tăng throughput khi gom write qua nhiều partition.
- `COUNTER BATCH` có semantics riêng cho counter mutations; retry cần đặc biệt cẩn trọng vì cộng counter có thể không idempotent.
- Để có **status từng nguồn** cho những lệnh độc lập, có thể gửi các **single-row async statements** và giữ future của từng `OperationRef`, với concurrency cap/driver backpressure.

### 12.1. Java Driver 4.x: mỗi `CompletionStage` đi cùng nguồn

Ví dụ đơn giản lưu activity event với khóa `(tenant_id,event_id)`. Bảng được giả định đã tồn tại, không sửa schema ngoài phạm vi bài.

```java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.AsyncResultSet;
import com.datastax.oss.driver.api.core.cql.BoundStatement;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;

import java.util.ArrayList;
import java.util.List;
import java.util.UUID;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionStage;

record CassandraEvent(
    OperationRef reference,
    String tenantId,
    UUID eventId,
    String lessonId,
    String payload
) {}

static List<CompletableFuture<OperationOutcome>>
submitCassandraEvents(
        CqlSession session,
        List<CassandraEvent> events,
        String attemptId) {

    PreparedStatement prepared = session.prepare("""
        INSERT INTO learning_activity (
            tenant_id, event_id, lesson_id, payload
        ) VALUES (?, ?, ?, ?)
        """);

    List<CompletableFuture<OperationOutcome>> stages =
        new ArrayList<>();

    for (CassandraEvent event : events) {
        BoundStatement bound = prepared.bind(
            event.tenantId(),
            event.eventId(),
            event.lessonId(),
            event.payload()
        );

        CompletionStage<AsyncResultSet> stage =
            session.executeAsync(bound);

        // Capture event bên trong lambda: không đoán theo
        // thứ tự hoàn thành của stages.
        CompletableFuture<OperationOutcome> mapped =
            stage.handle((result, error) -> {
                if (error == null) {
                    return new OperationOutcome(
                        event.reference(), attemptId,
                        OutcomeKind.ACKNOWLEDGED, null,
                        "Cassandra statement acknowledged at CL",
                        false
                    );
                }
                return new OperationOutcome(
                    event.reference(), attemptId,
                    OutcomeKind.UNKNOWN_OUTCOME,
                    "CASSANDRA_WRITE_UNCONFIRMED",
                    "exception requires classification/reconciliation",
                    true
                );
            }).toCompletableFuture();

        stages.add(mapped);
    }
    return List.copyOf(stages);
}
```

**Điểm cốt lõi:** `event.reference()` nằm trong callback của **đúng future** nên response nào đến trước cũng không bị ghép sai nguồn. Code không materialize results dựa trên completion order rồi zip. Tuy nhiên, đây mới là **minh họa mapping**, không phải bản triển khai đầy đủ:

- Phải giới hạn số `executeAsync` đồng thời; gửi 1 triệu requests cùng lúc sẽ quá tải pool, coordinator và heap.
- `error != null` không mặc nhiên có nghĩa unknown: lỗi validation/authorization là loại cố định, timeout/unavailable có semantics khác. Phân loại exception Cassandra Driver cụ thể trước khi chọn retry/ledger state.
- `ACKNOWLEDGED` là xác nhận theo consistency level (CL) của thao tác, không chứng minh mọi replica đã đồng bộ hoặc thao tác phía khác đã commit.
- Lệnh `INSERT` vào Cassandra thường có dạng upsert; gửi lại payload cũ có thể ảnh hưởng lựa chọn timestamp/last-write-wins của cùng cell. Cần event ID/version/timestamp policy và không dùng replay mù để ghi lùi business state.
- Với `IF NOT EXISTS` (LWT), cần kiểm tra `result.wasApplied()` theo đúng API; một statement được thực thi nhưng condition false là **điều kiện không thỏa**, không phải “mạng lỗi”.
- Các futures có thể hoàn thành sau khi HTTP request đã timeout. Đừng dùng `CompletableFuture.cancel` để suy Cassandra đã rollback lệnh.

### 12.2. Khi thật sự dùng Cassandra BATCH

```cql
BEGIN LOGGED BATCH
  INSERT INTO learning_activity (
    tenant_id, event_id, lesson_id, payload
  ) VALUES ('t1', 11111111-1111-1111-1111-111111111111,
            'l03', 'COMPLETED');

  INSERT INTO activity_audit (
    tenant_id, event_id, status
  ) VALUES ('t1', 11111111-1111-1111-1111-111111111111,
            'RECORDED');
APPLY BATCH;
```

Đây là ví dụ **hai mutations có quan hệ logic** cần xem xét atomic batch, không phải đề xuất gom hàng nghìn partitions vào một BATCH để tăng tốc. Nếu coordinator không trả response vì timeout, kết quả của nhóm có thể chưa rõ; không thể đọc một per-row failure bitmap từ phản hồi BATCH.

**Atomicity và isolation khác nhau.** Logged batch hỗ trợ atomic application của mutations theo mô hình Cassandra nhưng không cung cấp isolation transaction SQL đa-partition trong mọi tình huống; readers có thể thấy intermediate state theo consistency/timing và cấu trúc dữ liệu. Khi cần feedback/ID từng record, chọn thao tác đơn lẻ có mapping/đối soát phù hợp hoặc thiết kế lại aggregate.

## 13. Neo4j: `UNWIND` phải echo `operationId` và chủ động giữ cardinality

`UNWIND $rows AS row` là cách phổ biến để truyền một danh sách record vào một Cypher query. Nhưng các clauses tiếp theo có thể làm **biến mất row** hoặc **nhân nhiều row**:

- `MATCH` không tìm thấy node sẽ **bỏ dòng** khỏi pipeline.
- `OPTIONAL MATCH` giữ dòng nhưng có thể làm ra nhiều dòng nếu nhiều relationships khớp.
- `MERGE` đảm bảo pattern theo semantics của Cypher trong transaction, nhưng muốn tránh duplicate node dưới concurrency phải có unique constraint/khóa phù hợp.
- Không có `ORDER BY` thì **không dựa vào thứ tự rows trả về** để ghép với danh sách nguồn.
- Transaction commit có thể thất bại sau khi Cypher đã `RETURN` records; chỉ kết luận đã commit sau khi **toàn write transaction hoàn tất**.

### 13.1. Ví dụ query đọc trả kết quả đúng một lần cho mỗi input

```cypher
UNWIND $rows AS input
OPTIONAL MATCH (s:Skill {
  tenantId: $tenantId,
  skillId: input.skillId
})
RETURN
  input.operationId AS operationId,
  input.sourceOffset AS sourceOffset,
  CASE WHEN s IS NULL
       THEN 'NOT_FOUND'
       ELSE 'FOUND'
  END AS outcome
ORDER BY input.sourceOffset;
```

Nếu `(tenantId,skillId)` được đảm bảo duy nhất và `rows` có `operationId` phân biệt, query sẽ giữ **một dòng cho mỗi input**, kể cả khi node không tồn tại. Không cần đối chiếu vị trí `records.get(i)` với `rows.get(i)`; thay vào đó xây map `operationId → OperationRef`.

Nếu schema không bảo đảm uniqueness, `OPTIONAL MATCH` vẫn có thể trả **nhiều** rows cho một input. Vì vậy ràng buộc khóa và validation cardinality là điều kiện của hợp đồng mapping.

### 13.2. Ví dụ ghi event với operation ID được echo

```cypher
UNWIND $rows AS input
MERGE (e:LearningEvent {
  tenantId: $tenantId,
  eventId: input.eventId
})
ON CREATE SET
  e.lessonId = input.lessonId,
  e.operationId = input.operationId,
  e.eventVersion = input.eventVersion
RETURN
  input.operationId AS operationId,
  e.eventId AS eventId,
  e.operationId AS storedOperationId,
  e.eventVersion AS storedVersion;
```

Nhờ `RETURN input.operationId`, client có thể biết row nào tương ứng source nào, bất kể server trả results theo thứ tự nào. Nếu đã tồn tại event khác payload nhưng cùng key, chỉ `MERGE` không tự chứng minh đây là cùng operation; cần đối chiếu `storedOperationId/storedVersion` và payload hash theo hợp đồng.

**Đừng đánh dấu một dòng là committed ngay khi query bắt đầu trả result.** Nếu transaction cuối cùng rollback, tất cả row trước đó không phải tác động đã lưu. Với Neo4j Driver 5.x `Session.executeWrite`, managed transaction callback có thể retry; không publish event ngoài DB, gửi email hoặc ACK Kafka ngay bên trong callback.

### 13.3. Java Driver 5.x giữ identity khi đọc kết quả

```java
import org.neo4j.driver.Driver;
import org.neo4j.driver.Session;
import org.neo4j.driver.SessionConfig;
import org.neo4j.driver.Values;

import java.util.HashMap;
import java.util.List;
import java.util.Map;

record GraphCommand(
    OperationRef operation,
    String skillId
) {}

record GraphStatus(String operationId, String status) {}

static List<GraphStatus> verifySkills(
        Driver driver,
        String tenantId,
        List<GraphCommand> commands) {

    List<Map<String, Object>> rows =
        commands.stream().map(item -> Map.<String, Object>of(
            "operationId", item.operation().operationId(),
            "sourceOffset", item.operation()
                .source().sourceOffset(),
            "skillId", item.skillId()
        )).toList();

    try (Session session =
             driver.session(SessionConfig.forDatabase("neo4j"))) {
        return session.executeRead(tx -> tx.run("""
            UNWIND $rows AS input
            OPTIONAL MATCH (s:Skill {
              tenantId: $tenantId, skillId: input.skillId
            })
            RETURN input.operationId AS operationId,
                   CASE WHEN s IS NULL
                     THEN 'NOT_FOUND'
                     ELSE 'FOUND'
                   END AS status
            """, Values.parameters(
            "rows", rows,
            "tenantId", tenantId
        )).list(record -> new GraphStatus(
            record.get("operationId").asString(),
            record.get("status").asString()
        )));
    }
}
```

Dùng `operationId` để ghép kết quả về source mapping đã xây ở Java. Nếu `rows` có 100 operation ID khác nhau mà query trả 98 rows, **không** tự gán hai dòng còn thiếu là “lỗi thứ 99 và 100”: phải kiểm tra cardinality/constraints/query semantics. Với `executeRead`, kết quả có thể được retry/quan sát ở một trạng thái khác nếu graph thay đổi; nó không phải bằng chứng cho một write transaction khác đã commit.

### 13.4. Không gửi `UNWIND` không giới hạn

Một Cypher request với 500.000 maps có thể tạo transaction dài, gây heap/lock/timeout lớn. Chia batch theo record count **và bytes**, xác định mỗi batch ID, timeout và transaction boundary. Nếu một transaction chứa 100 rows rollback, chúng được xem theo trạng thái của **cả transaction**; không suy 90 rows đầu đã commit chỉ vì Java đã đọc 90 dòng từ result.
## 14. Batch-level result không thể tự nội suy thành per-record outcome

Một số driver chỉ trả tổng:

```text
batchSize      = 100
insertedCount  = 40
matchedCount   = 50
modifiedCount  = 30
upsertedCount  = 10
errors         = []
```

Ngay cả nếu tổng các bộ đếm trông hợp lý, vẫn **không** được suy:

```text
source 0..39   = INSERTED
source 40..89  = MATCHED
source 90..99  = UPSERTED
```

Các counters không biểu diễn một danh sách kết quả cùng thứ tự. Một `UpdateOne` có thể match nhưng không modify; một `upsert` có index riêng; các loại write operations không đóng góp vào counters theo cách đơn giản cộng một lần mỗi source. Để có per-record outcome, cần xác minh API có **index/key/result** riêng, hoặc thực hiện readback/chiến lược ghi khác.

### 14.1. Bảng ranh giới quan sát được

| Kiểu trả về | Có thể khẳng định | Không thể khẳng định |
| --- | --- | --- |
| Tổng count + success | Một số lượng thao tác được xác nhận theo định nghĩa API | Bản ghi nào tạo, bản ghi nào sửa nếu không có index |
| Danh sách indexed errors | Những operation ở index cụ thể có lỗi | Mọi operation khác đã bền vững nếu có write concern/network uncertainty |
| `UnprocessedItems` | Những lệnh được liệt kê là chưa xử lý | Những lệnh có response mất hẳn đều chưa xử lý |
| Futures cho từng command | Reply của command ứng với future | Timeout future đồng nghĩa server chưa thực thi |
| `UNWIND RETURN opId` | Các rows trả có opId cụ thể | Không trả row nghĩa transaction lỗi hoặc dữ liệu đã được commit |
| CQL `BatchStatement` thành công | Batch được xác nhận theo CL/semantics | Per-statement inserted/updated/unchanged cho từng source |

**Thiết kế API không nên nói dối về mức bằng chứng.** Nếu response chỉ cho biết “đã xử lý batch”, có thể trả `ACKNOWLEDGED` ở mức operation submission nhưng không gắn nhãn `CREATED`/`MODIFIED` khi không có dữ liệu.

## 15. Từ response đến status: ánh xạ phải được kiểm tra hai chiều

Không đủ chỉ map từng error về một source. Cần kiểm tra:

1. **Mỗi thao tác submit có đúng một `OperationRef`.**
2. **Mọi indexed result/error** đều có index trong khoảng `[0, requestSize)`.
3. Với API key-based, **mọi returned key** thuộc tập request đã gửi.
4. Nếu một response chứa duplicate index/key bất thường, đánh dấu lỗi hợp đồng; đừng xử lý như hai kết quả hợp lệ.
5. **Mọi source được chọn gửi** xuất hiện trong ledger, kể cả khi phản hồi thiếu hoặc bị timeout.
6. **Mọi source bị skip** có lý do rõ và policy ack/retry.
7. Không để một result đến từ **attempt khác** ghi nhầm vào current batch.
8. Nếu có one-to-many transform, mỗi operation con có trạng thái riêng trước khi tổng hợp source state.

### 15.1. Đóng băng batch và sinh local index một lần

```java
import java.util.ArrayList;
import java.util.List;

record PendingCommand<T>(
    OperationRef operation,
    T command
) {}

static <T> List<SubmittedOperation<T>> freezeBatch(
        int batchNumber,
        List<PendingCommand<T>> pending) {

    List<SubmittedOperation<T>> submitted = new ArrayList<>();

    for (int localIndex = 0;
         localIndex < pending.size(); localIndex++) {

        PendingCommand<T> item = pending.get(localIndex);
        submitted.add(new SubmittedOperation<>(
            item.operation(),
            batchNumber,
            localIndex,
            item.command()
        ));
    }

    return List.copyOf(submitted);
}
```

`freezeBatch` không cho phép mapping đổi chỉ vì một lệnh hoàn tất trước. Nếu batch được sắp theo partition key/hotspot hoặc chia lại, phải gọi `freezeBatch` **sau bước sắp xếp cuối cùng**, trước khi gửi, và lưu attempt ID để gắn đúng response.

### 15.2. Kiểm tra index từ driver response

```java
import java.util.HashMap;
import java.util.List;
import java.util.Map;

static <T> Map<Integer, OperationRef> indexMap(
        List<SubmittedOperation<T>> submitted) {

    Map<Integer, OperationRef> byIndex = new HashMap<>();

    for (SubmittedOperation<T> item : submitted) {
        OperationRef previous = byIndex.put(
            item.requestIndex(), item.reference());

        if (previous != null) {
            throw new IllegalArgumentException(
                "Duplicate request index");
        }
    }

    for (int i = 0; i < submitted.size(); i++) {
        if (!byIndex.containsKey(i)) {
            throw new IllegalArgumentException(
                "Missing request index " + i);
        }
    }
    return Map.copyOf(byIndex);
}
```

Nếu MongoDB trả lỗi index 7 nhưng batch chỉ có 5 operations, đây là **mismatch response–request** hoặc bug adapter; không được dùng index 7 như source offset 7 hoặc ánh xạ sang một batch khác. Hãy ghi trạng thái cần điều tra và giữ toàn bộ operation references.

### 15.3. Matching response theo key khác matching theo content

DynamoDB `UnprocessedItems` chứa lại `WriteRequest`; người mới có thể so `toString()` của object hoặc JSON không chuẩn để tìm nguồn. Nhưng thứ tự map trong JSON, serializer, default values hoặc attribute representations có thể gây sai.

Tốt hơn là xác định khóa **canonical theo schema**: `(tableName, PK, SK)` với loại `S/N/B`, rồi lưu mapping. Nếu một batch chứa hai writes tới cùng key (DynamoDB có thể từ chối), không có phép suy nguồn nào đúng chỉ từ key; **phải chặn duplicate target key ở build phase** hoặc phân nhóm chúng theo đúng semantics trước khi gửi.

## 16. One-to-many và many-to-one: không phải lúc nào cũng là song ánh

Một bản ghi nguồn `evt-901` sinh bốn thao tác, tức:

```text
source evt-901
  -> MongoDB progress upsert (mandatory)
  -> Cassandra event history append (mandatory)
  -> Redis cache invalidate (best-effort)
  -> Neo4j skill relation update (eventually consistent)
```

Nếu MongoDB/Cassandra thành công nhưng Redis timeout, đã “xử lý source” xong chưa? Câu trả lời phụ thuộc **policy cam kết**:

- **All mandatory sync**: chỉ ACK nguồn khi những thao tác bắt buộc đã đạt xác nhận/đối soát.
- **Durable handoff**: ACK nguồn khi bản ghi cùng các pending target operations đã được lưu **bền vững** vào outbox/retry log; downstream có thể hoàn tất sau.
- **Best effort**: có thể cho phép cache update thất bại khi source đã lưu bền; phải có TTL/invalidation/rebuild để tránh stale vô hạn.
- **Saga/compensation**: nếu partial side effects không chấp nhận, định nghĩa bù trừ thay vì giả rollback xuyên MongoDB–Cassandra–Neo4j–Redis.

```mermaid
flowchart TD
  E["Source evt-901"] --> M["Mongo mandatory"]
  E --> C["Cassandra mandatory"]
  E --> R["Redis best effort"]
  E --> N["Neo4j projected async"]
  M --> G{"Mandatory operations resolved?"}
  C --> G
  G -->|Có| ACK["Ack source / durable checkpoint"]
  G -->|Chưa| HOLD["Keep pending, reconcile/retry"]
  R -. "Repair via TTL/cache invalidation" .-> HOLD
  N -. "Outbox checkpoint" .-> ACK
```

Một input có thể tạo **nhiều operation results**; không trả một boolean “source success” nếu người tiêu thụ cần biết trạng thái từng đích.

### 16.1. Many-to-one: gộp nhiều event thành một update

Có thể gom 100 event hoàn thành vào một aggregate `completedCount +100`. Khi đó một thao tác đích tương ứng **100 sources**, và một failure không xác định riêng event nào đã “được tính” nếu không có operation ID/version/chốt tập event IDs.

Nếu muốn exactly-once business counting:

1. Dedupe từng event ID trước khi aggregate.
2. Ghi nhận tập input event IDs hoặc mốc offset/version được aggregate.
3. Ghi aggregate cùng checkpoint có transaction/condition phù hợp.
4. Nếu mất ACK, xác minh checkpoint/operation ID trước khi cộng lại.
5. Không thay `+100` thành `+100` lần nữa khi retry mà chưa biết batch đầu đã áp dụng hay chưa.

Một mẫu **idempotent snapshot** thường dễ đối soát hơn additive update: `SET completedCount = countAtVersion42` với version gate có thể tránh nhân đôi nếu tính được nguồn chuẩn. Nhưng nó yêu cầu định nghĩa version/counter source và không áp vô điều kiện khi event lộn thứ tự.

### 16.2. Dedupe khiến nhiều nguồn chung một canonical operation

`e101` và `e102` có thể cùng `eventId=e100`. Nếu adapter chứng minh chúng cùng intent và dedupe `e102`, ledger phải giữ:

```text
e101 -> canonicalOperation=event-100/progress
e102 -> SKIPPED_DUPLICATE of event-100/progress
```

Nếu canonical operation vẫn `UNKNOWN_OUTCOME`, source `e102` chưa thể được coi business-applied chỉ vì đã được dedupe khỏi batch; nó phụ thuộc vào việc canonical operation được giải quyết hoặc chuyển bền vững vào retry workflow.

## 17. Idempotency: lý do retry cùng operation ID thay vì retry “cùng vị trí”

Khi response bị mất, điều quan trọng không phải index cũ là bao nhiêu, mà là **ý định ghi** nào đã hoặc chưa được áp dụng. Một operation ID phù hợp:

```text
operationId =
  hash(
    sourceSystem,
    sourcePartition,
    sourceRecordIdentity,
    targetStore,
    targetOperationKind,
    targetKey,
    businessVersion
  )
```

Đây là ý tưởng định danh **deterministic**, không phải công thức bắt buộc. Cần đảm bảo canonical encoding không va chạm, version scheme đúng và payload hash riêng để phát hiện **cùng ID nhưng khác nội dung**.

### 17.1. Đặc tính retry theo loại lệnh

| Lệnh | Gửi lại nguyên payload | Cần chú ý |
| --- | --- | --- |
| `INSERT` với unique ID | Có thể gặp duplicate key | Đối soát payload/operation ID; không coi mọi duplicate là thành công |
| `UPSERT SET state=COMPLETED` | Có thể idempotent ở giá trị state | Concurrent update/version mới hơn có thể bị ghi lùi |
| `INCR count`/`$inc` | **Không idempotent** | Thực thi hai lần cộng hai lần |
| Redis `SET key value` | Có vẻ idempotent với cùng value | Có thể đè cache mới, TTL/timestamp thay đổi |
| Redis `SET NX` | Lần thứ hai có thể trả nil | Phải đọc/so cùng intent, không suy nil là lỗi |
| Cassandra `INSERT` | Có thể ghi đè cùng khóa/cell | Timestamp/TTL/last-write-wins và version policy |
| Neo4j `MERGE` edge | Có thể match cạnh đã có | Unique constraints, pattern và side effect khác vẫn cần đối soát |
| DynamoDB `BatchWrite Put` | Có thể thay toàn item theo key | Không có per-item conditional write, nguy cơ ghi đè |
| DynamoDB `UpdateItem` có condition | Có thể ngăn version cũ | `ConditionalCheckFailed` cần phân biệt duplicate với conflict |

`Idempotent` là thuộc tính của **toàn bộ thao tác nghiệp vụ**, không chỉ của câu lệnh nhìn bề ngoài. Nếu retry `SET updatedAt=now()`, timestamp mới khiến phản hồi/side effects không giống lần đầu dù key và value chính tương tự.

### 17.2. Đừng sinh ID mới ở mỗi retry

Sai:

```java
// Sai khi gọi lại sau timeout:
String operationId = java.util.UUID.randomUUID().toString();
sendWrite(operationId);
```

Trong một retry đúng, `operationId` đã được tạo từ source event hoặc lưu bền vững trước attempt đầu:

```java
record OperationEnvelope(
    String operationId,
    String payloadHash,
    OperationRef sourceAndTarget
) {}

// Tất cả attempts mới của cùng ý định dùng lại envelope này.
```

`sendWrite(...)` trong snippet là API giả định của adapter, không phải method có sẵn trong MongoDB/Redis/Cassandra. Việc dùng lại operation ID chỉ có tác dụng khi **backend hoặc lớp đối soát thực sự áp dụng** ID/version để khử trùng; chỉ gắn string vào log không tự làm write idempotent.

### 17.3. Đối soát `UNKNOWN_OUTCOME`

Ví dụ đã gửi Mongo insert `_id=t1:evt-901` nhưng mất ACK:

1. Dừng tạo attempt với ID mới.
2. Đọc document bằng khóa duy nhất và mức consistency cần thiết.
3. Nếu document tồn tại, so `operationId/payloadHash/version` với intent gốc.
4. Nếu hoàn toàn khớp, có thể ghi `ALREADY_APPLIED` theo policy.
5. Nếu tồn tại nhưng khác payload, ghi `CONFLICT`/điều tra, **không** overwrite mù.
6. Nếu không thấy, xem xét lag/consistency/outcome cửa sổ chưa rõ; chỉ retry cùng lệnh idempotent trong budget.
7. Nếu vẫn không thể kết luận, giữ pending bền vững, không thả mất source.

Với counter increment, readback “giá trị đang là 100” **không** tự chứng minh event cụ thể đã được cộng một lần. Cần ledger/idempotency key gắn cùng transaction/counter update hoặc thiết kế aggregate snapshot theo version.

## 18. Retry từng phần với exponential backoff và deadline

Dùng một chính sách retry riêng theo **loại kết quả**:

| Loại | Retry? | Cách |
| --- | --- | --- |
| `UNPROCESSED_RETRYABLE` | Có, nếu còn budget | Gửi lại **đúng phần còn lại** |
| `UNKNOWN_OUTCOME` | Chỉ khi có idempotency/reconciliation | Kiểm tra trạng thái hoặc replay an toàn |
| `CONDITION_REJECTED` | Không retry nguyên input ngay | Xác minh duplicate/optimistic conflict |
| `REJECTED_PERMANENT` | Không | Sửa payload/schema/quyền |
| `SKIPPED_VALIDATION` | Không gửi DB | Trả lỗi đầu vào hoặc quarantine |
| `ACKNOWLEDGED` | Không | Cập nhật ledger/checkpoint theo policy |
| `NO_MATCH` | Theo nghiệp vụ | 404, conflict, hoặc no-op hợp lệ |

### 18.1. Full jitter tránh retry storm

Có thể chọn trần chờ:

\[
d_a = \min(d_{\max}, d_{\text{base}}\cdot 2^{a-1})
\]

Sau đó chọn `sleepMs` ngẫu nhiên trong `[0,d_a]`. Dùng exponential backoff + jitter giúp giảm nhiều worker cùng retry ngay khi MongoDB primary, Redis node, Cassandra partition hoặc DynamoDB throughput đang quá tải.

**Không** tạo một vòng retry có thể chạy vô hạn trong HTTP request. Retry policy phải có:

- Max attempts.
- Overall deadline, bao gồm SDK internal retries.
- Max in-flight writes/query.
- Concurrency cap/bulkhead cho từng store.
- Bounded queue + DLQ/quarantine cho lỗi lâu dài.
- Không retry những operation đã có ACK trong một partial response đáng tin.
- Cơ chế giữ/khôi phục pending sau worker crash.

### 18.2. “Retry đúng phần còn lại” không đồng nghĩa các store có chung algorithm

- DynamoDB: lấy đúng `UnprocessedItems`/`UnprocessedKeys`.
- MongoDB: với indexed write errors, phân loại errors, ordered tail và write concern; **không** suy tất cả phần không có lỗi đều an toàn nếu outcome không chắc chắn.
- Redis: retry commands có reply lỗi retryable hoặc chưa rõ khi chúng **idempotent**, không dựa vào vị trí callback.
- Cassandra: retry statement theo CL/idempotence/driver policy, không replay counter increments mù.
- Neo4j: managed transaction có thể được retry cả callback, nên mọi side effect ngoài DB trong callback phải được loại bỏ; nếu client mất ACK commit, đối soát operation ID trước replay.
- Batch ở nhiều kho: không có một transaction manager mặc nhiên commit/rollback tất cả.

## 19. Chia batch theo số lượng, kích thước và phạm vi giao dịch

Chia batch không chỉ bằng số record. Phải tính:

- **Số requests tối đa** mà từng API cho phép.
- **Tổng bytes** của payload và kích thước item.
- **Phân phối partition keys** và hotspot.
- **Số writes đồng thời** và bộ nhớ của Java.
- **Thời gian transaction/session**.
- **Mức write concern/consistency**.
- **Độ trễ retry/đối soát** và khả năng lưu state bền vững.

Ví dụ DynamoDB `BatchWriteItem` giới hạn 25 Put/Delete operations mỗi request và các giới hạn kích thước; `BatchGetItem` giới hạn tối đa 100 item keys và 16 MB dữ liệu trả về theo các quy tắc API. Trong MongoDB, driver/server có giới hạn batch size/document size/message size phụ thuộc lệnh và phiên bản; không lấy giới hạn DynamoDB áp vào MongoDB. Redis pipeline không có trần “25 commands” giống DynamoDB, nhưng pipeline quá lớn có thể tăng memory/latency; Cassandra không nên gom nhiều partitions vào logged batch chỉ để tăng tốc.

### 19.1. Khi batch được chia lại, mapping phải được xây lại

```text
Original attempt:
  batch A [e100,e101,e102,e103,e104]
  errors/unprocessed: [e101,e104]

Retry attempt:
  batch B [e101,e104]
  request index 0 = e101
  request index 1 = e104
```

**Không chuyển nguyên error indexes [1,4] từ attempt A sang B.** Giữ `OperationRef(e101)`, `OperationRef(e104)` và tạo `SubmittedOperation` mới với indexes `0,1`. Ledger có thể ghi lịch sử:

```text
op=e101  attempt=A index=1  UNPROCESSED
op=e101  attempt=B index=0  ACKNOWLEDGED

op=e104  attempt=A index=4  UNPROCESSED
op=e104  attempt=B index=1  UNKNOWN_OUTCOME
```

Không gọi op=e104 là thành công chỉ vì nó đã được retry; nó vẫn cần đối soát hoặc một attempt có bằng chứng hợp lệ.

### 19.2. Gộp batch có thể đổi thứ tự business updates

Nếu e100 version 7 và e101 version 8 cùng sửa progress key, chạy unordered/async có thể khiến version 7 ghi sau version 8. Cần version gate, ordering theo key, hoặc lệnh idempotent có thể đi đến cùng trạng thái dù reordering. **Ordered batch** chỉ giữ thứ tự trong những phạm vi cụ thể của API, không đảm bảo thứ tự tuyệt đối xuyên worker instances, shards hoặc các datastore.

## 20. Durable ledger và source checkpoint: tránh mất công việc khi worker crash

Một ledger durable tối thiểu có thể theo dõi:

```text
OperationLedger
  operationId        -> stable unique key
  sourceSystem
  sourcePartition
  sourceOffset
  sourceEventId
  targetStore
  targetKey
  payloadHash
  businessVersion
  latestOutcome
  lastAttemptId
  attemptCount
  nextRetryAt
  acknowledgedAt
  lastEvidenceCode
  sourceCheckpointEligibility
```

Một bảng/collection tách biệt có thể lưu **attempt history** để không mất thông tin khi một ACK muộn đến sau một timeout. Ledger cần có trạng thái cập nhật **có điều kiện theo version/sequence** để một worker cũ không ghi đè outcome đã được xác minh.

### 20.1. Trạng thái thường có thể chuyển

```mermaid
stateDiagram-v2
    [*] --> READY
    READY --> SENT
    SENT --> ACKNOWLEDGED: accepted response
    SENT --> UNPROCESSED_RETRYABLE: partial response
    SENT --> REJECTED_PERMANENT: known permanent error
    SENT --> UNKNOWN_OUTCOME: timeout/ambiguous ack
    UNPROCESSED_RETRYABLE --> READY: scheduled retry
    UNKNOWN_OUTCOME --> RECONCILING
    RECONCILING --> ACKNOWLEDGED: verified applied
    RECONCILING --> READY: safe replay
    RECONCILING --> CONFLICT: mismatched intent
    ACKNOWLEDGED --> [*]
    REJECTED_PERMANENT --> [*]
    CONFLICT --> [*]
```

Đây là **state model minh họa**, chưa bao gồm SKIPPED/DLQ và business policies. Một số trạng thái “kết thúc” vẫn cần audit/compensation. Không chuyển `UNKNOWN_OUTCOME → ACKNOWLEDGED` vì “đã chờ 5 giây mà không còn exception”.

### 20.2. Ack nguồn theo một trong hai hợp đồng có chủ đích

**Hợp đồng A — xử lý đồng bộ đầy đủ:** Commit offset/ACK message chỉ khi các mandatory operations đã đạt chính sách xác nhận. Khi lỗi, giữ nguồn để replay, nhưng phải chống duplicate.

**Hợp đồng B — handoff bền vững:** Lưu toàn bộ intents/operation refs vào outbox/ledger trong một transaction bền vững của nguồn (nếu kiến trúc cho phép), rồi ACK event đầu vào. Các workers độc lập tiếp tục đẩy vào MongoDB/Redis/Cassandra/Neo4j. Khi worker crash, pending operations vẫn có thể được quét/retry.

Không dùng **volatile in-memory queue** làm bằng chứng handoff bền vững trước khi ACK Kafka. Một process crash có thể làm mất toàn bộ pending operations.

### 20.3. Reconciliation khi dữ liệu ở nhiều kho đã lệch

Ví dụ:

```text
MongoDB progress:  version=8 ACK
Cassandra activity: eventId=e901 ACK
Redis cache:       version=7 UNKNOWN/STALE
Neo4j projection:  version=6 pending

Business source of truth: version=8
```

Một reconciler có thể lấy source version 8, phát lệnh cập nhật cache có version gate và đẩy projector tới version 8. Không cần rollback MongoDB chỉ vì Redis cache stale nếu policy cho phép eventual consistency; nhưng không được gắn nhãn “toàn hệ đã đồng bộ” khi chưa có checkpoint của những projections đó.
## 21. Tính đúng của mapping quan trọng hơn throughput của một lần gửi

Một batch API có thể nhanh hơn từng request riêng, nhưng một adapter sai mapping sẽ khó điều tra hơn lỗi chậm. Khi thiết kế lớp dùng chung nhiều storage, đừng cố ép mọi kết quả về `List<SuccessFlag>`.

### 21.1. Ba đại lượng đếm phải tách biệt

Giả sử 1.000 source records đi qua một pipeline:

```text
sourceRecordsRead          = 1000
validationRejected         =   20
deduplicatedSources        =   30
canonicalSourcesToProcess  =  950

operationsEmitted          = 1800
operationsSubmitted        = 1780
operationsNotSubmitted     =   20

databaseAcknowledged       = 1680
knownRejected              =   10
unprocessedRetryable       =   50
unknownOutcome             =   40
                             ----
operation outcomes         = 1780
```

Đây chỉ là một ví dụ kế toán. `operationsEmitted` có thể lớn hơn source count vì một source tạo nhiều targets. Tổng các trạng thái cuối của những operation được **submit trong cùng snapshot** phải khớp số submitted, trừ những trạng thái có định nghĩa đặc biệt/không mutually exclusive — thiết kế enum sao cho mỗi operation có một outcome được phân loại rõ cho một attempt.

Một số chỉ tiêu không cộng trực tiếp được:

- Số source records hoàn tất có thể ít hơn số operations acknowledged.
- `modifiedCount` MongoDB có thể nhỏ hơn `matchedCount` mà không có lỗi.
- Số items returned của `BatchGetItem` có thể ít hơn số key được xử lý vì keys không tồn tại.
- Số rows `UNWIND RETURN` có thể nhỏ/lớn hơn source count vì Cypher plan.
- Số futures hoàn thành khác số operations thực sự commit nếu một future nhận timeout sau khi server đã thực thi.

### 21.2. Invariant kế toán

Với mỗi lần gọi có `N` operations đã submit, sau khi xử lý response/exception phải có **N outcome records hoặc N trạng thái “chưa có bằng chứng” được ghi rõ**. Không để một operation im lặng biến mất vì một exception. Nếu có validation trước send, nguồn bị reject/skip vẫn có ledger/audit ở cấp source.

Với batch 25 PutRequests, một response có 4 `UnprocessedItems` và 21 được xác nhận xử lý theo API nghĩa:

\[
25 = 21 + 4
\]

Nhưng với response **bị mất hoàn toàn**, không có phân hoạch có bằng chứng; không được tự đặt `25 = 0 + 25 unprocessed`. Trạng thái hợp lý là **25 unknown** (hoặc tập operation cụ thể hơn nếu có evidence độc lập).

## 22. Tình huống thực tế: input thay đổi giữa lúc chuẩn bị và gửi

Một worker có thể chuẩn bị commands khi business source đang ở version 8, rồi nhận thêm event version 9 trước khi batch được gửi. Câu hỏi không chỉ là mapping còn đúng, mà là **intent có còn hợp lệ**.

### 22.1. Snapshot input và command immutable

Trước khi gửi, nên đóng băng:

```text
operationId      = evt-901/progress/v8
sourceRef        = events/p1/00000147
tenantId         = t1
targetKey        = progress/t1/u42/l03
expectedVersion  = 7
incomingVersion  = 8
payloadHash      = hash(canonical payload of v8)
commandKind      = CONDITIONAL_SET
batchId          = A
localIndex       = 3
attemptId        = A-1
```

Nếu event v9 đến sau, không được thay đổi object command v8 tại cùng index trước khi driver nhận nó, vì phản hồi sẽ không còn khớp payload hash/intent lưu trong ledger. Có thể hủy **trước khi gửi** theo policy hoặc gửi v8 với version gate; không lén sửa command của một attempt đang chạy.

### 22.2. Ordered writes không giải quyết ordering toàn hệ

MongoDB `ordered(true)` chỉ giữ thứ tự **trong lời gọi bulk** theo semantics của driver/server, không đảm bảo worker A và B sẽ commit theo thứ tự nguồn ở những lời gọi riêng biệt. Cassandra futures có thể tới coordinator khác; Redis Cluster phân phối slots; Neo4j transactions có thể retry. Nếu hai versions cùng target key cần thứ tự, dùng:

- Version/compare-and-set ở storage.
- Single-writer per aggregate/partition khi hợp lý.
- Ordered processing theo source partition **cộng thêm** version guard nếu có replay.
- Event sourcing/append log rồi dựng read model theo checkpoint.
- Không cập nhật `lastWriteWins` mù bằng arrival time nếu event time/version là thẩm quyền.

### 22.3. Payload hash và canonicalization

Hash của payload phải từ **biểu diễn canonical ổn định**: field order, Unicode normalization, số `1` vs `1.0`, timezone, null/absent field và giá trị mặc định phải có quy tắc. Nếu hai requests có cùng operation ID và payload hashes khác nhau, coi là **conflict** hoặc input corruption; không tự chọn payload cuối cùng đến.

Hash còn cần lưu model/schema version: một sự kiện được transform dưới hai phiên bản logic khác nhau có thể cho payload khác; pipeline phải biết khi nào replay dùng transform cũ hay tái xây từ source theo schema mới.

## 23. Observability: metric theo trạng thái, không theo mã nguồn riêng lẻ

| Tín hiệu | Mục đích |
| --- | --- |
| `sourceRecordsRead` | Tổng lượng đầu vào |
| `validationRejectedCount` | Số source không tạo command |
| `deduplicatedSourceCount` | Nguồn được map sang canonical operation |
| `commandsEmitted/submitted` | Workload đích đã tạo và gửi |
| `acknowledgedOperations` | Lượng operation đã được xác nhận theo API |
| `unprocessedOperations` | Số lượng còn ở partial response |
| `unknownOutcomeOperations` | Mức độ cần đối soát |
| `reconciliationSuccess/Conflict` | Chất lượng recovery và idempotency |
| `retryAttempts/backoffMillis` | Retry amplification |
| `batchSize/items/bytes` | Ngưỡng dispatch/overload |
| `batchLatencyP50/P95/P99` | Độ trễ mỗi lời gọi driver |
| `sourceToTargetLagSeconds` | Độ trễ từ event nguồn tới đích |
| `ledgerPendingAge` | Công việc pending quá lâu |
| `sourceCheckpointLag` | Event source chưa được ACK đến đâu |
| `writeConcernErrorRate` | Các ACK durability chưa chắc |
| `driverPoolWait/inFlight` | Tắc nghẽn connection/concurrency |
| `idempotencyConflictCount` | Cùng op ID khác payload/version |
| `perOperationResultMissingCount` | Driver response thiếu/mismatch |
| `DLQCount` | Operation cần xử lý thủ công |

Không dùng `eventId`, `userId`, `tenantId`, `sourceOffset` hay raw target key làm **metric labels** vì cardinality cao/nhạy cảm. Có thể dùng operation ID dưới dạng log/correlation trace có kiểm soát quyền truy cập và chính sách retention, kết hợp hash đã chuẩn hóa để điều tra.

### 23.1. Log theo attempt phải có định danh đủ để đối soát

Ví dụ log cấu trúc đã rút gọn:

```json
{
  "event": "batch_operation_outcome",
  "targetStore": "mongodb",
  "batchId": "batch-A",
  "attemptId": "attempt-A1",
  "requestIndex": 2,
  "operationId": "evt-901/mongo-activity/v1",
  "outcome": "UNKNOWN_OUTCOME",
  "errorCategory": "WRITE_CONCERN",
  "reconcileRequired": true
}
```

Ở môi trường production, operation ID có thể chứa thông tin nhận dạng; khi đó log cần mã hóa/hash theo chính sách. Không log connection URI kèm mật khẩu, toàn bộ document payload, Redis values hoặc dữ liệu người học nhạy cảm chỉ để debug một batch.

### 23.2. Đo “batch thành công” không đủ

Một dashboard chỉ có `batchSuccessRate=98%` sẽ che một batch 25 item xử lý 24 item và để lại 1 unprocessed mỗi lần. Phải đo cả **per-operation completion rate**, pending count/age, version conflicts, unknown outcomes, số lệnh được retry và tỉ lệ reprocessing từ broker.

## 24. Ma trận kiểm thử ánh xạ nguồn → thao tác → kết quả

| Test | Dữ liệu/điều kiện | Điều phải chứng minh |
| --- | --- | --- |
| Lọc một record ở giữa | Source 8, record 1 invalid | Request index không bị nhầm với source ordinal |
| Dedupe một source | e103 trùng e102 | e103 có status skip/canonical link, không biến mất |
| Chia hai batch | 6 lệnh, batch size 3 | Error index 1 của batch 1 map đúng e106 |
| Retry tách batch | Lần đầu lỗi indexes 1,4; lần sau chỉ 2 ops | Index mới 0/1 map về cùng operation IDs |
| Mongo ordered error | Error ở index 2 | Tail được đánh dấu NOT_SUBMITTED theo response contract |
| Mongo unordered errors | 2 indexed errors giữa 10 ops | Map đúng 2 source, không xem các ops sau lỗi là skipped |
| Mongo write concern error | Ack durability không đủ | Những op liên quan là UNKNOWN, không ACK mù |
| Mongo upsert index | Upsert ở index 3 | Chỉ e ở vị trí 3 được gắn upsert ID |
| Mongo matched/modified counts | matched 2, modified 1 | Không đoán per-item modified từ counters tổng |
| Duplicate key khi retry | _id tồn tại với hash giống | Reconcile thành already-applied nếu đúng intent |
| Duplicate key khác payload | _id trùng nhưng hash khác | Conflict/DLQ, không coi duplicate là success |
| Redis async callbacks đảo thứ tự | B hoàn thành trước A | Mỗi future vẫn gắn đúng OperationRef |
| Redis SETNX null | Khóa đã tồn tại | Không coi nil như lỗi mạng |
| Redis timeout sau SET | Mất ACK sau server apply | UNKNOWN, idempotent reconciliation |
| Cassandra async partial errors | Một statement fails, hai successful | Futures gắn đúng source; phân loại theo error |
| Cassandra BATCH timeout | Client không nhận response | Không tạo bitmap per-statement giả |
| Cassandra counter retry | UPDATE counter đã áp dụng rồi timeout | Không cộng lại mù |
| Neo4j MATCH bỏ dòng | Một input không có node | Phát hiện missing result; dùng OPTIONAL MATCH nếu muốn row |
| Neo4j OPTIONAL MATCH duplicate | Hai nodes cùng business key | Không có per-input cardinality guarantee nếu thiếu constraint |
| Neo4j UNWIND return reordered | Query trả thứ tự khác | Ghép theo opId, không theo list index |
| Neo4j transaction rollback | Đã thấy rows trước commit failure | Không báo committed |
| DynamoDB 25 writes, 4 unprocessed | Successful partial response | Retry đúng 4 theo PK/SK, không retry 21 |
| DynamoDB unprocessed reordered | Items trong map không theo input | Key-based correlation đúng |
| DynamoDB batch duplicate key | Hai Put cùng PK/SK | Validation reject trước submit |
| DynamoDB BatchGet missing key | Item không ở response hoặc pending | Phân biệt NOT_FOUND với UNPROCESSED |
| DynamoDB response lost | Timeout trước khi có `UnprocessedItems` | UNKNOWN, không giả tất cả unprocessed |
| Multiple target operations | Một source -> Mongo/Cassandra/Redis | Không ack source nếu mandatory target chưa đạt policy |
| Cross-tenant duplicate | Cùng event ID nhưng tenant khác | Không trộn operation IDs/target keys |
| V8 tới trước V7 | Out-of-order worker | Version gate ngăn write rollback |
| Crash sau DB commit, trước ACK | Worker restart/replay | Stable operation ID + ledger/reconcile tránh side effect lặp |
| Crash sau source ACK, trước enqueue retry | Không có durable handoff | Test phát hiện mất operation, sửa outbox/ACK ordering |
| Tải 10.000 messages | Batch/bytes/in-flight budget | Không tạo unbounded futures/pipelines |
| Ledger có late result | ACK A-2 tới trước timeout A-1 | Không downgrade confirmed outcome |

### 24.1. Unit test Java: source index khác request index

```java
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.List;
import java.util.Map;

class BatchMappingTest {

    private OperationRef op(String id) {
        SourceRef source = new SourceRef(
            "learning-events", "partition-0",
            "offset-" + id, id, 1L);

        return new OperationRef(
            source, id + "/mongo-activity",
            "mongodb", "events", "INSERT",
            "tenant-t1/" + id, "hash-" + id
        );
    }

    @Test
    void mapsErrorIndexWithinItsOwnBatch() {
        // Giả sử e101 bị validation reject; e103 bị dedupe.
        List<PendingCommand<String>> first = List.of(
            new PendingCommand<>(op("e100"), "cmd100"),
            new PendingCommand<>(op("e102"), "cmd102"),
            new PendingCommand<>(op("e104"), "cmd104")
        );
        List<PendingCommand<String>> second = List.of(
            new PendingCommand<>(op("e105"), "cmd105"),
            new PendingCommand<>(op("e106"), "cmd106"),
            new PendingCommand<>(op("e107"), "cmd107")
        );

        Map<Integer, OperationRef> firstIndex =
            indexMap(freezeBatch(0, first));
        Map<Integer, OperationRef> secondIndex =
            indexMap(freezeBatch(1, second));

        assertEquals("e102",
            firstIndex.get(1).source().eventId());
        assertEquals("e106",
            secondIndex.get(1).source().eventId());
    }

    @Test
    void retryHasNewIndexesButSameOperationIds() {
        List<PendingCommand<String>> retry = List.of(
            new PendingCommand<>(op("e104"), "cmd104"),
            new PendingCommand<>(op("e106"), "cmd106")
        );

        Map<Integer, OperationRef> retryIndex =
            indexMap(freezeBatch(2, retry));

        assertEquals("e104",
            retryIndex.get(0).source().eventId());
        assertEquals("e106",
            retryIndex.get(1).source().eventId());
    }
}
```

Đoạn mã là một **unit-test minh họa** chạy cùng các records/helpers đã định nghĩa trong bài. Kiểm thử rằng `requestIndex` được tạo trên danh sách sau transform/batching, không phải sao chép từ source ordinal. Nó **không** thay thế integration tests với driver thật để xác minh loại error index/key/result API trả.

### 24.2. Fake response cho partial success

Một fake DynamoDB client có thể trả:

```text
Attempt A:
  input = [e100,e101,e102,e103,e104]
  UnprocessedItems = [e101,e104]

Attempt B:
  input = [e101,e104]  // giữ đúng operation IDs
  UnprocessedItems = [e104]

Attempt C:
  input = [e104]
  UnprocessedItems = []

Final:
  e100 ACK from A
  e101 ACK from B
  e102 ACK from A
  e103 ACK from A
  e104 ACK from C
```

Các kết quả có thể được hoàn tất bằng nhiều attempts; ledger phải giữ sourceRef cho tất cả. Nếu B bị timeout thay vì có response hợp lệ, **không** suy e101/e104 chưa ghi; cả hai cần đối soát. Nếu C hết deadline trước khi gửi, e104 còn pending, không được đánh dấu ACK.

### 24.3. Integration test phải quan sát cả trạng thái đích

- Đọc MongoDB document theo `_id`, đối chiếu operation ID/version/hash sau lỗi 11000.
- Với Redis, kiểm tra giá trị và version của key, không chỉ reply `OK`.
- Với Cassandra, đọc row bằng khóa partition/clustering phù hợp, xét CL và tính mới.
- Với Neo4j, đọc node/relationship theo tenant và ID, xác minh giao dịch không bị ghi một phần ngoài policy.
- Với DynamoDB, xác minh chỉ đúng operations được retry trong partial response, và dùng conditional/readback khi cần business idempotency.

Không chạy fault injection chỉ ở Java fake client rồi tuyên bố đã kiểm chứng server/replication semantics. Phải có môi trường thử nghiệm tương ứng và dữ liệu dễ khôi phục; không chủ động ngắt production writes chỉ để kiểm thử.

## 25. Bài tập thực hành: nhập 1.200 nguồn và ba loại phản hồi

Nền tảng học tập nhận 1.200 events với `SourceRef` và `eventId`. Trong đó:

- 12 events sai schema, không được gửi xuống storage.
- 8 events trùng chính xác canonical operation đã có.
- 1.180 canonical events cần được ghi lịch sử MongoDB.
- Mỗi event có thể phát thêm Redis cache invalidation và Cassandra activity append.
- Adapter MongoDB chia các batches theo giới hạn có kiểm soát.
- Một bulk MongoDB unordered trả indexed errors ở `[2,17]`; một lệnh khác báo duplicate `11000`.
- Một DynamoDB BatchWrite (đối với read model riêng) nhận 25 Put, trả `UnprocessedItems` gồm 3 requests.
- Một nhóm Redis SET commands đã được gửi nhưng client mất kết nối trước ACK.
- Một Neo4j `UNWIND` trả 98 rows cho 100 inputs do `MATCH` bỏ hai inputs không tồn tại.
- Broker chỉ được checkpoint khi không còn mandatory operations bị mất không thể phục hồi.

### 25.1. Câu hỏi

1. Vì sao không thể dùng `sourceOrdinal` làm MongoDB bulk `writeError.index`?
2. Tính số source records có thể tạo thao tác MongoDB sau khi loại 12 invalid và 8 duplicate, giả định không có transform khác.
3. Vẽ `SourceRef → OperationRef → SubmittedOperation → OperationOutcome` cho một event.
4. Khi tách batch size 100, index 17 của batch thứ 4 được ánh xạ thế nào?
5. Vì sao bulk MongoDB unordered lỗi ở index 2 **không** có nghĩa indices 3..N chưa được thử?
6. Nếu bulk ordered lỗi ở index 2 với write error xác định, phần tail được ghi status gì?
7. `matchedCount=2, modifiedCount=1` có đủ để chỉ ra source nào modified không?
8. Khi `BulkWriteUpsert.index=5`, phải dùng map nào để tìm source?
9. Duplicate `11000` vì retry cùng `_id` có luôn là success không? Cần đọc trường gì?
10. Vì sao `writeConcernError` phải tách với indexed write errors?
11. Với DynamoDB 25 Put, có 3 `UnprocessedItems`, gửi lại bao nhiêu operations?
12. Làm sao map `UnprocessedItems` khi thứ tự của map không giống input?
13. Nếu batch DynamoDB timeout trước response, có thể gán 25 operations là `UNPROCESSED_RETRYABLE` không?
14. `BatchGetItem` có 10 requested keys, 7 items, 2 unprocessed — key thứ 10 có thể thuộc loại gì?
15. Vì sao item trả về từ BatchGet không nên ghép theo vị trí array?
16. Trong Redis pipeline, nên gắn callback/future với thông tin nào?
17. Một Redis SET timeout có chứng minh lệnh chưa thực thi không?
18. Vì sao Redis `MULTI/EXEC` không tương đương SQL transaction có rollback mọi runtime error?
19. Với Cassandra, vì sao `LOGGED BATCH` không trả 100 outcomes riêng?
20. Nếu muốn per-event status trong Cassandra, có thể dùng `CompletionStage` và hạn mức concurrency như thế nào?
21. Vì sao retry Cassandra counter mutation sau timeout có thể nhân đôi?
22. Trong Neo4j, vì sao `MATCH` có thể làm mất input row sau `UNWIND`?
23. Vì sao `OPTIONAL MATCH` vẫn có thể làm **nhân** rows?
24. Cách nào để trả `operationId` từ một Cypher mutation và map kết quả?
25. Khi transaction Neo4j trả rows rồi commit thất bại, được ghi `ACKNOWLEDGED` chưa?
26. Đề xuất quy tắc chống ghi lùi nếu version 8 tới trước version 7 cho cùng progress key.
27. Nếu một nguồn sinh Mongo/Cassandra/Redis operations, khi nào được ack nguồn?
28. Phân biệt `source checkpoint` và `outbox/ledger durable handoff`.
29. Thiết kế retry có backoff, max attempts, deadline và reconciliation.
30. Thiết kế test “crash sau DB commit trước ACK”, giải thích vì sao stable operation ID cần thiết.
31. Nếu hai nguồn được gộp thành một counter increment, làm thế nào xác minh mỗi event đã được tính đúng một lần?
32. Đề xuất metric để phát hiện operations bị mất khỏi map hoặc pending queue ngày càng lâu.
33. Nếu một response có indexed error nằm ngoài range của submitted batch, adapter phải làm gì?
34. Cần những trường nào trong audit log để prime/worker truy lại chính xác lệnh gây lỗi?
35. Khi nào nên chọn ghi từng thao tác để có chi tiết per-record thay vì bulk tối đa throughput?

### 25.2. Gợi ý đáp án

- **Số canonical sources:** 1.200 − 12 − 8 = **1.180**, theo giả định đề bài; 1.180 source này có thể tạo hơn 1.180 target operations vì one-to-many.
- **Indexed errors:** tạo map theo `(attemptId,localRequestIndex)` rồi truy `OperationRef/SourceRef`; không dùng global source ordinal.
- **MongoDB:** ordered tail có thể chưa gửi; unordered có thể xử lý các lệnh khác. Counters tổng không cho biết source nào modified.
- **DynamoDB:** sau partial response có 3 unprocessed, chỉ retry **3**; nếu mất response thì outcome chưa biết và cần idempotency/reconciliation.
- **Redis/Cassandra:** mỗi future/callback đóng gói đúng source ref, không zip theo thứ tự callback hoàn thành.
- **Neo4j:** trả `input.operationId`, dùng `OPTIONAL MATCH` khi cần row cho mọi input, kiểm tra unique constraints để không nhân hàng; chỉ kết luận commit sau transaction thành công.
- **Version:** dùng CAS/condition/unique op ID hoặc ordered processor theo key; không gửi lại counter increment mù.
- **Ack:** chỉ commit/checkpoint khi mandatory operations đạt policy hoặc đã có durable handoff bảo đảm công việc tiếp tục sau crash.
- **Kiểm thử:** cả lỗi có index, partial keyed response, no response, duplicates, late ack, concurrent versions, invalid inputs và source-to-target reconciliation.

## 26. Checklist phát hành và kết luận

Trước khi sử dụng một adapter batch trong Java:

1. **Identity nguồn:** có source system/partition/offset/event ID và cách phục hồi nguồn?
2. **Identity operation:** có operation ID ổn định trên mỗi target side effect?
3. **Dedupe:** một duplicate source có link tới canonical operation hay bị bỏ mất?
4. **Payload:** có canonical hash/version giúp phân biệt retry giống hệt với conflict?
5. **Transform:** one-to-many và many-to-one đã được mô hình hóa rõ?
6. **Batch mapping:** đã đóng băng danh sách commands sau filter/sort trước dispatch?
7. **Index:** indexed errors/upserts được ánh xạ theo **local batch index**, không theo source ordinal?
8. **Key-based result:** DynamoDB pending được match theo table + full target key, không theo thứ tự?
9. **Async:** futures/callbacks mang reference, không zip theo completion order?
10. **Partial success:** có phân loại acknowledged, unprocessed, rejected và unknown riêng?
11. **No response:** timeout/reset/write concern có được xem là unknown khi thiếu bằng chứng?
12. **Counters:** không suy per-item inserted/matched/modified từ counters tổng?
13. **No-op:** đã phân biệt ACK với NO_MATCH, already-applied và skipped condition?
14. **MongoDB:** ordered/unordered, error index, upsert index và write concern được hiểu đúng?
15. **Redis:** pipeline/transaction semantics, SETNX nil, cluster routing và timeout được xử lý?
16. **Cassandra:** logged batch không giả per-row results; async futures và CL/idempotency rõ?
17. **Neo4j:** `UNWIND` trả input opId, không làm rơi/nhân rows ngoài ý định, commit check rõ?
18. **DynamoDB:** Retry đúng UnprocessedKeys/UnprocessedItems, không xem mất response là partial có bằng chứng?
19. **Retry:** max attempts, jitter, overall deadline và retry budget được áp?
20. **Idempotency:** lệnh tăng counter, overwrite cache/progress và event replay không nhân side effects?
21. **Concurrency:** version gate/ordering theo target key chống ghi lùi?
22. **Ledger:** pending và attempts được ghi bền vững; late responses không ghi đè kết quả đã xác minh?
23. **Checkpoint:** ACK nguồn không vượt qua pending mandatory work chưa được handoff durable?
24. **Security:** tenant/key từ auth/context, logs/metrics không lộ dữ liệu nhạy cảm?
25. **Capacity:** batch size, bytes, pool wait, in-flight limit và hotspot được kiểm soát?
26. **Metrics:** có pending age, unknown outcome count, retry amplification và mismatched response count?
27. **Test:** lọc/dedupe/split/reorder/partial/unknown/crash/version conflicts được bao phủ?
28. **Recovery:** có DLQ, replay, reconciliation và quy trình xử lý conflict?
29. **Multi-store:** source of truth, mandatory vs best-effort targets, projection lag được công bố?
30. **Contract:** API trả **bằng chứng thực có** thay vì phỏng đoán per-record success?

**Kết luận:** Giữ ánh xạ giữa bản ghi nguồn và kết quả từng thao tác là điều kiện để batch processing **đúng, có thể retry và kiểm toán được**. Trong MongoDB, ánh xạ thường đi qua **local write index**; DynamoDB trả **tập Unprocessed keys/requests** cần đối chiếu theo khóa; Redis và Cassandra có thể gắn **future với command**; Neo4j có thể `RETURN operationId` cho từng input nhưng phải kiểm soát cardinality và transaction commit. Các cơ chế khác nhau về tính nguyên tử, ordering, durability và bằng chứng per-item.

Thiết kế có thể kiểm chứng luôn gồm **SourceRef → OperationRef → Attempt/RequestIndex → Outcome**, cộng với **operation ID/version/payload hash** ổn định, ledger bền vững, retry đúng phần cần thiết và đối soát `UNKNOWN_OUTCOME`. Chỉ khi hợp đồng này rõ ràng mới nên tối ưu batch size, pipeline depth và throughput. Trong hệ sử dụng nhiều kho NoSQL, **một thao tác được xác nhận ở một kho không tương đương mọi projection đã hoàn tất**: source checkpoint và bản đồ pending operations phải duy trì được qua sự cố và replay.

### Tài liệu tham khảo định hướng

- MongoDB Java Sync Driver — bulk write operations, ordered/unordered và kết quả: https://www.mongodb.com/docs/drivers/java/sync/current/crud/bulk/
- MongoDB Manual — Bulk write operations và write concern: https://www.mongodb.com/docs/manual/core/bulk-write-operations/
- AWS DynamoDB API — `BatchWriteItem` và `UnprocessedItems`: https://docs.aws.amazon.com/amazondynamodb/latest/APIReference/API_BatchWriteItem.html
- AWS DynamoDB API — `BatchGetItem` và `UnprocessedKeys`: https://docs.aws.amazon.com/amazondynamodb/latest/APIReference/API_BatchGetItem.html
- AWS SDK for Java 2.x — DynamoDB examples: https://docs.aws.amazon.com/sdk-for-java/latest/developer-guide/java_dynamodb_code_examples.html
- Redis — Pipelining: https://redis.io/docs/latest/develop/using-commands/pipelining/
- Redis — Transactions: https://redis.io/docs/latest/develop/using-commands/transactions/
- Lettuce — Async API và pipelining: https://redis.github.io/lettuce/user-guide/
- Apache Cassandra — Batch statements và consistency: https://cassandra.apache.org/doc/latest/
- Apache Cassandra Java Driver 4.x — Async queries, batch statements và idempotence: https://docs.datastax.com/en/developer/java-driver/4.17/
- Neo4j Java Driver Manual — Sessions, transaction functions và results: https://neo4j.com/docs/java-manual/current/
- Neo4j Cypher Manual — `UNWIND`, `MATCH`/`OPTIONAL MATCH` và query semantics: https://neo4j.com/docs/cypher-manual/current/









