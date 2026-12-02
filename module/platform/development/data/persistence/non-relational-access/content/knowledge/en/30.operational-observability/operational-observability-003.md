# Đo lỗi theo loại thao tác và phân biệt lỗi kỹ thuật với điều kiện nghiệp vụ

## 1. Vì sao một tỷ lệ lỗi tổng hợp không đủ để vận hành NoSQL?

Trong chương **Quan sát vận hành** của module **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS**, Java truy cập các mô hình NoSQL document, key-value, wide-column và graph qua MongoDB, Redis, Cassandra và Neo4j. Mỗi datastore có access patterns, nhất quán, transaction, retry và failure semantics riêng. Vì vậy, một biểu đồ **“database error rate = 8%”** không đủ để kết luận hệ thống đang hỏng.

Giả sử một ứng dụng thương mại có kết quả trong năm phút:

```text
1.000 GET Redis cache -> 300 lần không tìm thấy key.
200 MongoDB INSERT -> 10 duplicate key do replay cùng operation ID.
100 Cassandra LWT -> 15 lần [applied]=false vì trạng thái đã đổi.
80 Neo4j read -> 3 lần timeout do connection pool cạn.
40 MongoDB transactions -> 2 lần unknown commit result.
```

Nếu cộng cả `cache miss`, duplicate được xử lý idempotent, LWT precondition false, timeout và unknown commit rồi chia tổng số operations, số liệu sẽ **trộn các hiện tượng khác bản chất**:

- **Cache miss** có thể là kết quả bình thường của một cơ chế caching.
- **Duplicate idempotent** có thể nghĩa request đã được xử lý thành công ở lần trước.
- **LWT not applied** có thể là business conflict, không phải sự cố Cassandra.
- **Connection timeout** là lỗi kỹ thuật làm giảm availability.
- **Unknown commit** là kết quả **chưa xác định**, không được tự kết luận thành công hoặc thất bại.

Nếu thay vào đó chỉ đếm exception, chúng ta cũng có thể bỏ sót điều kiện nghiệp vụ có tỷ lệ tăng bất thường: 80% thanh toán bị từ chối, 60% inventory reservations hết hàng, hoặc mọi optimistic-lock update đều thất bại. Những tình huống ấy **không nhất thiết là datastore outage**, nhưng có thể là sự cố sản phẩm hoặc lỗi logic ứng dụng.

**Bài học cốt lõi:** Quan sát cần phân loại **loại thao tác, kết quả quan sát, ý nghĩa nghiệp vụ, lỗi kỹ thuật, khả năng retry và độ chắc chắn về trạng thái đã ghi**. Đừng dùng một nhãn `success/failure` duy nhất cho toàn bộ NoSQL stack.

### 1.1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Định nghĩa taxonomy thao tác (read/write/delete/query/transaction/cache/stream/batch) và outcomes không trộn lẫn.
2. Phân biệt **kết quả bình thường, điều kiện nghiệp vụ bị từ chối, xung đột đồng thời, lỗi kỹ thuật tạm thời/lâu dài, timeout và unknown outcome**.
3. Thiết kế **metric dimensions có cardinality kiểm soát** cho MongoDB, Redis, Cassandra và Neo4j.
4. Tính **error rate theo thao tác**, tách logical commands khỏi driver attempts; hiểu denominator, đơn vị thời gian và retry amplification.
5. Đưa exception code/driver metadata về một **application error taxonomy** mà không làm mất chi tiết chẩn đoán.
6. Dùng **Micrometer trong Java** để ghi counter, timer/histogram và theo dõi request lifecycle; kết hợp tracing/OpenTelemetry có redaction.
7. Thiết kế dashboards, PromQL, SLI/SLO, alert và runbook cho các lỗi làm giảm tính sẵn sàng hoặc tính đúng dữ liệu.
8. Kiểm thử MongoDB duplicate/transaction retry, Redis misses/timeouts, Cassandra LWT/consistency và Neo4j graph conflicts.

### 1.2. Phạm vi kỹ thuật và định nghĩa

Các ví dụ theo **Java 17+, Spring Boot 3.x/Micrometer 1.x, MongoDB Java Driver, Lettuce/Spring Data Redis, Cassandra Java Driver 4.x, Neo4j Java Driver 5.x** ở các bộ phiên bản tương thích. Tên method/codes và semantics phụ thuộc server/driver version; mẫu code cần được xác minh theo BOM thực tế trước khi dùng production.

Trong bài:

- **Logical operation**: một ý định nghiệp vụ, ví dụ “tạo Order `o-42` với operation ID `op-9`”.
- **Attempt**: một lần thực hiện call/transaction attempt tới datastore để phục vụ ý định đó.
- **Outcome**: kết quả cuối đã quan sát/đối chiếu ở một phạm vi, không phải chỉ HTTP status.
- **Business condition**: trạng thái miền nghiệp vụ như `NOT_FOUND`, `ALREADY_EXISTS`, `INSUFFICIENT_STOCK`, `VERSION_CONFLICT`.
- **Technical failure**: không thực hiện/không xác định được hành động do hạ tầng, driver, timeout, cấu hình, resource hoặc lỗi thực thi.
- **Unknown outcome**: request phía Java thất bại trong việc xác nhận commit, nhưng server có thể đã áp dụng write.

## 2. Một yêu cầu đi qua nhiều tầng kết quả

### 2.1. Phân biệt outcome tại từng tầng

```mermaid
flowchart TD
    A[HTTP request / broker event] --> B[Validate + authorize]
    B --> C[Logical business operation]
    C --> D[Driver attempt 1]
    D --> E{Driver result}
    E -->|Transient error| F[Retry policy]
    F --> G[Driver attempt 2]
    G --> H[Store state / acknowledgement]
    E -->|Valid response| H
    H --> I[Domain interpretation]
    I --> J[Optional reconciliation]
    J --> K[Final logical outcome]
    I --> K
    K --> L[HTTP response / command receipt]
```

Một MongoDB `MongoWriteException` hoặc Neo4j `TransientException` xảy ra ở **tầng driver**. Một domain result như “Order đã được tạo trước đây với cùng operation ID” xảy ra ở **tầng nghiệp vụ**. HTTP 409 chỉ là **cách biểu diễn cho một API cụ thể**, không phải tiêu chuẩn phổ quát quyết định một metric phải là technical error hay business rejection.

### 2.2. Kết quả được quan sát khác trạng thái thật của database

```text
T1  Java gửi INSERT/UPDATE.
T2  Database áp dụng mutation và có thể commit.
T3  Network làm mất response.
T4  Client phát TimeoutException.
T5  Người dùng retry cùng operation ID.
```

Tại T4, client biết **response không nhận được** nhưng không chắc **mutation không diễn ra**. Nếu hệ ghi:

```text
operation_outcome="failed_not_applied"
```

thì metric và business state đang suy đoán sai. Ghi:

```text
attempt_outcome="timeout"
logical_outcome="unknown"
resolution_state="pending"
```

rồi dùng receipt/conditional read để đối chiếu. Không tự tính một `UNKNOWN` là success; cũng không đồng nhất nó với write bị rollback.

### 2.3. Ví dụ một logical operation và ba attempts

```text
operationId=op-42 (logical create Order)
  attempt 1: MongoDB connection error
  attempt 2: retryable transaction conflict
  attempt 3: transaction committed
logical outcome: SUCCESS
```

Metrics phù hợp:

```text
logical operations = 1, logical technical failures = 0
driver attempts = 3, driver technical errors = 2
retry attempts after first = 2
logical latency = tổng thời gian qua cả retries
```

Nếu chỉ xem `attempt error rate=2/3`, ta kết luận sai rằng 67% yêu cầu người dùng thất bại. Nếu chỉ xem `logical success=100%`, ta lại bỏ sót tín hiệu MongoDB đang không ổn định và latency tăng do retries. **Cần cả hai góc nhìn**.

## 3. Taxonomy outcomes: không trộn loại lỗi và trạng thái nghiệp vụ

### 3.1. Một taxonomy chuẩn hóa cho application

| Outcome | Ý nghĩa | Có tính vào technical availability failure? | Thao tác điển hình |
|---|---|---|---|
| `SUCCESS` | Yêu cầu thực hiện đúng contract | Không | Read found, insert committed |
| `EXPECTED_ABSENT` | Không có dữ liệu là kết quả bình thường | Không | Cache miss, optional lookup |
| `BUSINESS_REJECTED` | Precondition/business rule không đạt | Không mặc định | Hết hàng, trạng thái không được phép |
| `BUSINESS_NOT_FOUND` | Entity cần thao tác không tồn tại | Tùy contract, thường domain result | Order ID chưa tồn tại |
| `VERSION_CONFLICT` | CAS/optimistic lock/LWT condition không áp dụng | Không mặc định | Revision cũ, conditional write |
| `IDEMPOTENT_DUPLICATE` | Command đã thực hiện trước, replay được nhận diện hợp lệ | Không | Duplicate operation ID |
| `TECHNICAL_TRANSIENT` | Sự cố kỹ thuật có thể phục hồi với retry an toàn | Có nếu là kết quả logical cuối | Network, pool wait, leader election |
| `TECHNICAL_PERMANENT` | Lỗi kỹ thuật không nên retry cùng payload/config | Có | Invalid schema, permission, unsupported operation |
| `UNKNOWN_OUTCOME` | Không biết write/commit đã áp dụng chưa | Theo SLI riêng; không coi là success | Lost ACK sau commit |
| `CANCELLED` | Subscriber/caller hủy trước outcome xác định | Theo nguồn hủy và contract | HTTP disconnect, timeout downstream |

Một **business condition** vẫn có thể là sự cố nghiêm trọng. Ví dụ tỷ lệ `VERSION_CONFLICT` tăng đột biến có thể phản ánh hot key hoặc logic concurrent writers bị lỗi; một `BUSINESS_REJECTED` tăng mạnh có thể do rule validation bị triển khai sai. Chúng **cần dashboard/alert riêng**, thay vì ép vào technical error rate.

### 3.2. Business rejection không tự là “thành công” của sản phẩm

Ví dụ “không đủ số dư” có thể là kết quả **được hệ thống xử lý chính xác**, nhưng không có nghĩa conversion/checkout của người dùng thành công. Cần hai SLI khác:

- **Technical request availability**: Hệ có xử lý/yêu cầu và trả kết quả có ý nghĩa đúng contract không?
- **Business completion rate**: Bao nhiêu checkout thật sự đi đến `PAID`?

Không đánh tráo tiêu chí: một tỷ lệ `INSUFFICIENT_STOCK` cao không nên làm paging “Cassandra unavailable”, nhưng cần business alert về inventory/data quality.

### 3.3. Technical failure cũng có những loại con

Đề xuất `failure_kind` từ tập ổn định:

```text
CONNECTIVITY
TIMEOUT
POOL_EXHAUSTED
UNAVAILABLE
THROTTLED
TRANSIENT_TRANSACTION
AUTHENTICATION
AUTHORIZATION_CONFIG
SCHEMA_MAPPING
SERIALIZATION
INVALID_QUERY
RESOURCE_LIMIT
PROTOCOL
UNKNOWN_COMMIT
OTHER
```

Không tự ghép exception message vào label. Những nhãn này cần **định nghĩa chính thức, version hóa và có quy tắc mapping** để metric dashboards không thay đổi ý nghĩa giữa các teams.

### 3.4. Phân loại không dựa duy nhất vào exception class

Một lỗi “duplicate key” ở MongoDB có thể mang ba ý nghĩa:

1. Người dùng cố tạo một User mới bằng email đã tồn tại → **BUSINESS_REJECTED** với lý do `EMAIL_ALREADY_EXISTS`.
2. Request retry cùng operation ID/payload và bản ghi tương ứng đã có → **IDEMPOTENT_DUPLICATE**, có thể trả receipt thành công.
3. Hai workers cùng tạo cùng internal ID ngoài dự kiến → **BUG/DATA_INTEGRITY_INCIDENT** cần cảnh báo.

**Cùng database error code, khác domain semantics.** Classifier phải biết operation intent, unique constraint, operation ID, payload hash, nguồn có thẩm quyền và trạng thái đã kiểm chứng; không viết `if (code == 11000) return SUCCESS` cho mọi use case.

### 3.5. Sơ đồ quyết định cơ bản

```mermaid
flowchart TD
    A[Driver completed or returned error] --> B{Response known?}
    B -->|No, write could have committed| C[UNKNOWN_OUTCOME]
    C --> D[Resolve via receipt/business key]
    B -->|Yes| E{Technical execution error?}
    E -->|Yes| F{Retryable and safe?}
    F -->|Yes| G[Bounded retry]
    F -->|No| H[TECHNICAL_*]
    E -->|No| I{Business precondition satisfied?}
    I -->|Yes| J[SUCCESS / EXPECTED_ABSENT]
    I -->|No| K[BUSINESS_REJECTED / CONFLICT]
    G --> A
```

**Điểm quan trọng:** Retryability có hai yếu tố độc lập: **lỗi có vẻ transient** và **thao tác có thể phát lại an toàn**. Một Redis `INCR` có thể thất bại do timeout kỹ thuật nhưng retry mù vẫn nhân side effect.

## 4. Đo theo loại thao tác: định nghĩa một vocabulary ổn định

### 4.1. Vì sao phải biết loại thao tác?

Một `GET Redis` thường có tỷ lệ cache miss lớn và thời gian rất ngắn. Một MongoDB `withTransaction` có latency cao hơn, lỗi commit khó phân loại hơn. Một Neo4j variable-length traversal có thể tốn tài nguyên hơn point lookup. Nếu gom tất cả vào một histogram, percentiles và error rates mất ý nghĩa.

### 4.2. Operation taxonomy gợi ý

| `operation` | Ý định | Ví dụ MongoDB/Redis/Cassandra/Neo4j |
|---|---|---|
| `point_read` | Đọc theo khóa rõ | MongoDB findOne, Redis GET, CQL select by PK, Neo4j indexed MATCH |
| `range_read` | Đọc range/page | MongoDB range cursor, Cassandra clustering range |
| `search_query` | Lọc/sắp xếp/traverse phức tạp | MongoDB aggregation, Neo4j graph traversal |
| `insert_create` | Chỉ tạo khi chưa tồn tại | Insert, Redis SET NX, CQL INSERT IF NOT EXISTS, Cypher CREATE/MERGE theo contract |
| `upsert_replace` | Ghi snapshot với ID ổn định | MongoDB replaceOne, Redis SET, CQL UPSERT semantics |
| `partial_update` | Thay đổi subset fields | MongoDB `$set`, CQL UPDATE, Cypher SET |
| `conditional_write` | Chỉ ghi khi version/precondition khớp | CAS MongoDB, Redis script, Cassandra LWT, Neo4j revision guard |
| `delete` | Xóa một entity/key/relationship | deleteOne, Redis DEL, CQL DELETE, Cypher DELETE |
| `batch_write` | Nhiều items/lệnh trong một request | MongoDB bulkWrite, Cassandra batch, Redis pipeline |
| `transaction` | Unit of work có commit/rollback | MongoDB transaction, Neo4j transaction |
| `cache_lookup` | Đọc cache có thể miss | Redis GET/MGET |
| `cache_invalidate` | Xóa/vô hiệu hóa bản cache | Redis DEL/UNLINK |
| `stream_consume` | Đọc event/cursor | MongoDB Change Streams, Redis Streams, CDC consumer |
| `checkpoint_ack` | Xác nhận tiến độ | Redis XACK, Kafka offset, CDC resume token store |

Không gán `transaction` cho một MongoDB `insertOne` atomic single-document rồi suy nó có lifecycle của multi-document transaction. Cũng không xem Redis pipeline hay Cassandra batch là ACID transaction tương đương MongoDB/Neo4j.

### 4.3. Operation name do code định nghĩa

Nên tách:

- **operation**: vocabulary giới hạn, ví dụ `point_read`.
- **template**: query/business path ổn định, ví dụ `ORDER_BY_ID_V2`.
- **store**: `mongodb`, `redis`, `cassandra`, `neo4j`.
- **component**: `orders-api`, `outbox-projector`.

Không đặt `operation="GET /orders/o-42"`, `operation="MATCH (u:User {id:'u-42'})..."` hoặc `operation="redisKey:user:u-42"`: như vậy mỗi ID/query tạo một time series mới.

### 4.4. Đọc không có bản ghi: mong đợi hay bất thường?

| Ngữ cảnh | DB result | Outcome hợp lý |
|---|---|---|
| Redis cache lookup | Null/empty | `EXPECTED_ABSENT`, tăng cache miss |
| Optional Customer lookup | Empty | `EXPECTED_ABSENT` |
| GET Order theo ID trong API | Empty | `BUSINESS_NOT_FOUND`, có thể HTTP 404 |
| Update Order phải tồn tại | Matched=0 | `BUSINESS_NOT_FOUND` hoặc `VERSION_CONFLICT` sau đối chiếu |
| Cassandra SELECT by PK | Row absent | Domain result, không mặc định database error |
| Neo4j tìm relationship để xóa | No relationship | Có thể idempotent success hoặc not-found theo contract |

**Không lấy `rowsReturned=0` làm điều kiện duy nhất để đếm technical failures**. Số 0 có thể đúng và cần biểu diễn riêng để theo dõi chất lượng dữ liệu/read model.

## 5. Mô hình metric: logical operations và driver attempts

### 5.1. Ba nhóm metric tách biệt

| Metric đề xuất | Unit | Đếm khi nào? | Mục đích |
|---|---|---|---|
| `nosql.logical.operations` | logical commands | Một lần mỗi command/subscription hoàn tất hoặc được phân loại terminal | User-visible/error-budget view |
| `nosql.driver.attempts` | attempts | Mỗi lần gọi driver/transaction attempt | Retry amplification và hạ tầng |
| `nosql.logical.duration` | seconds | Từ bắt đầu logical command đến terminal outcome | Latency gồm retries/backoff |
| `nosql.driver.duration` | seconds | Thời gian một driver attempt | Hạ tầng/store latency |
| `nosql.retries` | retries | Một lần sau attempt đầu khi có retry thực sự | Retry amplification |
| `nosql.unknown.pending` | operations | Gauge số operations chưa đối chiếu | Rủi ro tính đúng dữ liệu |
| `nosql.inflight` | operations | Gauge active commands/attempts theo loại | Capacity |
| `nosql.batch.items` | items | Mỗi item thành công/lỗi trong batch | Tránh mất partial failures |
| `nosql.cache.events` | lookups | Hit/miss/invalidations | Cache efficiency |
| `nosql.business.conditions` | conditions | Khi domain precondition không đạt | Business/domain diagnosis |

Tên metric là **quy ước ví dụ**, không phải metric có sẵn ở mọi thư viện. Các SDK/auto-instrumentations có thể đã xuất những chỉ số tương tự với tên khác; cần inventory trước khi tạo metric trùng.

### 5.2. Định nghĩa denominator trước khi lập dashboard

Tỷ lệ technical failure theo **logical operations**:

\[
R_{\mathrm{logical,tech}} =
\frac{N_{\mathrm{technical\_terminal}}}{
N_{\mathrm{eligible\_logical\_operations}}}.
\]

Tỷ lệ lỗi kỹ thuật theo **driver attempts**:

\[
R_{\mathrm{attempt,tech}} =
\frac{N_{\mathrm{failed\_driver\_attempts}}}{
N_{\mathrm{driver\_attempts}}}.
\]

Hai giá trị phục vụ hai câu hỏi khác nhau và **không cộng hoặc so sánh trực tiếp** nếu đơn vị khác nhau. Denominator phải xác định các lớp nào được tính: có loại bỏ cancellation do client chủ động? Có tính validation bị từ chối **trước DB call**? Có phân loại unknown commit là failure riêng? Ghi trong metric contract để mọi dashboard tính nhất quán.

### 5.3. Ví dụ tính tay

Trong 5 phút, một API có:

```text
Logical operations: 1.000
  900 SUCCESS
   60 BUSINESS_REJECTED
   20 BUSINESS_NOT_FOUND (theo API contract)
   10 TECHNICAL_TRANSIENT terminal
    5 TECHNICAL_PERMANENT terminal
    5 UNKNOWN_OUTCOME

Driver attempts: 1.180
  1.090 successful responses (bao gồm business conflicts)
     90 technical failed attempts
```

Nếu denominator availability là **1.000 logical commands** và lỗi kỹ thuật chỉ gồm 15 terminal technical failures:

\[
R_{\mathrm{logical,tech}}=15/1000=1.5\%.
\]

Tỷ lệ unknown-outcome riêng:

\[
R_{\mathrm{unknown}}=5/1000=0.5\%.
\]

Attempt error rate:

\[
R_{\mathrm{attempt,tech}}=90/1180\approx7.63\%.
\]

Người dùng vẫn nhận được nhiều kết quả đúng dù retries che bớt lỗi hạ tầng. Nhưng **không được báo availability 98.5% mà che 0.5% unknown outcomes**: một write chưa xác nhận cần được coi là rủi ro riêng hoặc bad event trong SLO nếu hợp đồng yêu cầu kết quả xác định.

### 5.4. Không tính mỗi row là một logical operation

Một batch ghi 1.000 rows với 999 successes và một mapping error nên có:

```text
1 batch logical request (partial failure)
1.000 item outcomes
999 item successes
1 item failure
```

Nếu chỉ dùng exception ở request level, có thể bỏ sót item failure. Ngược lại, nếu đếm 1.000 items như 1.000 user requests, user-visible availability bị bóp méo. Đo **batch-level và item-level** riêng; với Cassandra batch, Redis pipelining và Mongo bulk, semantics/atomicity khác nhau phải được phản ánh.

### 5.5. Cancellation là outcome riêng

Một client đóng HTTP connection trước khi database trả kết quả có thể khiến Reactor nhận `CANCEL`. Nếu ghi ngay `SUCCESS` vì database sau đó đã thực hiện write, ta có thể che unknown user-visible outcome. Nếu ghi mọi cancellation là technical failure, users chủ động hủy stream/report cũng tạo alarm sai. Phân biệt:

- Caller-initiated cancellation.
- Application timeout/cancel do deadline.
- Driver/network cancellation/error.
- Confirmed vs unconfirmed commit sau cancellation.

Không phải mọi hệ có thể phân biệt chắc chắn nguyên nhân hủy; khi thiếu thông tin nên giữ `CANCELLED/UNKNOWN` và theo dõi riêng, không đoán.

## 6. MongoDB: duplicate keys, matching counts và transaction errors

### 6.1. Cùng một API lỗi, ba ngữ nghĩa khác nhau

Trong MongoDB, Java Driver có thể trả:

- Exception khi network/cluster/server/permission/schema có vấn đề.
- `UpdateResult` với `getMatchedCount()==0`.
- `DeleteResult` với `getDeletedCount()==0`.
- `InsertOneResult` thành công, hoặc duplicate key error khi unique index bị vi phạm.
- Change Stream cursor đóng/error hoặc resume token hết hiệu lực.
- Error labels đối với một số lỗi transaction/retryable writes.

Không gộp tất cả thành `mongo_error_total`.

| Operation | Driver/result | Business interpretation có thể | Metric nên có |
|---|---|---|---|
| Find by ID | `null` | Not-found thường hợp lệ | `BUSINESS_NOT_FOUND` hoặc `EXPECTED_ABSENT` |
| Insert unique Order ID | Error code 11000 | Duplicate operation, uniqueness conflict hoặc bug | Phân loại sau khi so receipt |
| Conditional update | `matchedCount=0` | Not-found hoặc revision conflict | `VERSION_CONFLICT` sau đối chiếu |
| Delete | `deletedCount=0` | Already absent hoặc sai ID | Theo idempotency contract |
| Transaction commit | Unknown commit result label | Có thể đã commit | `UNKNOWN_OUTCOME` + resolution |
| Transaction callback | Transient transaction error label | Có thể retry transaction an toàn theo contract | Attempt error, retry budget |
| Operation không được quyền | Auth/permission failure | Misconfiguration hoặc security policy | `TECHNICAL_PERMANENT`/security |
| MongoDB unavailable | Selection timeout/network | Hạ tầng không sẵn sàng | `TECHNICAL_TRANSIENT` |

### 6.2. Duplicate key code 11000 không tự là HTTP 409

Giả sử `orders` có unique index `(tenantId,operationId)`. Khi `insertOne` nhận duplicate key:

1. Đọc receipt/Order có cùng business key.
2. So request payload hash hoặc những fields cần thiết.
3. Nếu cùng logical command đã commit → `IDEMPOTENT_DUPLICATE`, trả kết quả ổn định.
4. Nếu cùng key nhưng payload khác → `BUSINESS_REJECTED` với `IDEMPOTENCY_KEY_REUSED`.
5. Nếu duplicate ở một unique index khác như `emailNormalized` → phân loại riêng.
6. Nếu không thể đọc trạng thái vì database unavailable → không đoán outcome; ghi `UNKNOWN_OUTCOME` hoặc technical failure theo bằng chứng.

MongoDB error code và exception details giúp xác định loại constraint, nhưng **không chứa toàn bộ ý định nghiệp vụ**.

### 6.3. Conditional update: `matchedCount=0` là tín hiệu, chưa phải kết luận

Ví dụ:

```java
import com.mongodb.client.MongoCollection;
import com.mongodb.client.model.Filters;
import com.mongodb.client.model.Updates;
import com.mongodb.client.result.UpdateResult;
import org.bson.Document;

UpdateResult updateOrderStatus(
        MongoCollection<Document> orders,
        String tenantId,
        String orderId,
        long expectedRevision,
        String newStatus) {
    return orders.updateOne(
        Filters.and(
            Filters.eq("tenantId", tenantId),
            Filters.eq("orderId", orderId),
            Filters.eq("revision", expectedRevision)),
        Updates.combine(
            Updates.set("status", newStatus),
            Updates.inc("revision", 1)));
}
```

Khi `matchedCount=0`:

- Order có thể chưa tồn tại.
- Order có thể đã bị xóa.
- Order có thể tồn tại nhưng revision mới hơn.
- Request có thể dùng tenant không có quyền.

Do đó không tăng một counter `mongodb_unavailable_total`. Nếu cần phân biệt, thực hiện lookup/receipt theo chính sách authorization và nhất quán thích hợp, nhưng lookup bổ sung cũng có thể race; business API nên trả conflict/not-found có contract nhất quán.

### 6.4. Modified count khác matched count

Với update đặt field về **chính giá trị hiện tại**, MongoDB có thể trả `matchedCount=1`, `modifiedCount=0`. Đó có thể là idempotent no-op hợp lệ, không phải write failure. Nếu cập nhật một revision counter bằng `$inc`, behavior lại khác. Metric cần biết **operation intent**, không chỉ so `modifiedCount==0`.

### 6.5. Transaction retry labels và unknown commit

MongoDB transaction errors có thể mang labels như:

- `TransientTransactionError`: cho phép application/driver suy xét retry **transaction body** theo contract.
- `UnknownTransactionCommitResult`: kết quả commit chưa chắc chắn; cần xử lý commit retry/resolution theo guidance của driver, **không tự chạy lại mọi business side effect**.

Các labels chỉ có ý nghĩa theo lỗi/API/phiên bản liên quan; không dùng một chuỗi tên label để bỏ qua tất cả validation/uniqueness errors. Một callback transaction được retry có thể chạy nhiều lần; không để callback tự gửi email, gọi payment gateway hay tăng Redis counter mà không có idempotency.

Metrics nên phân biệt:

```text
mongo_transaction_attempt_total{outcome="transient_error"}
mongo_transaction_attempt_total{outcome="commit_unknown"}
mongo_transaction_logical_total{outcome="success"}
mongo_transaction_resolution_total{result="confirmed_committed"}
mongo_transaction_resolution_total{result="still_unknown"}
```

Đây là các tên minh họa, **không phải nhãn driver tự xuất**. Đếm `commit_unknown` dù sau đó resolution xác nhận thành công để thấy chất lượng vận hành.

### 6.6. Cursor và Change Streams có outcome riêng

Một MongoDB `watch()` subscription có thể chạy hàng giờ. Không dùng timer logical request thông thường cho toàn bộ thời gian đó rồi báo p99 vô hạn. Đo:

- Event processing duration theo event.
- Cursor uptime và reconnect count.
- Resume errors/invalid tokens.
- Source-to-sink lag, oldest token age.
- Progress/checkpoint failures.

Một Change Stream không có event trong một phút **không tự là lỗi** nếu nguồn không có writes. Cần phân biệt idle source hợp lệ với feed stuck (source vẫn có commits nhưng checkpoint không tiến).

### 6.7. Đừng coi write concern/consistency là label tùy ý

MongoDB write concern, read concern, transaction options và topology ảnh hưởng nghĩa của ACK/visibility. Nếu cần chiều đo `consistency_policy`, dùng một tập nhỏ như `standard/strong_write/analytics` được cấu hình từ code, không gắn raw connection string hoặc tùy chọn tự do làm metric tag.

## 7. Redis: cache miss, TTL, conditional commands và lỗi hạ tầng

### 7.1. Redis GET null là cache miss, không phải Redis lỗi

Giả sử Java đọc:

```java
String value = redis.get("cache:product:t-7:p-42");
```

Nếu kết quả `null`, có thể là:

- Key chưa từng được cache.
- TTL hết hạn.
- Key đã bị invalidated.
- Cache bị evict theo policy.
- Key không tồn tại vì bug/tenant mismatch.

Ở tầng Redis command, **GET trả nil là một response hợp lệ**, không phải exception. Ở tầng business, một tỷ lệ miss quá cao có thể biểu thị cache ineffective, cache stampede hoặc incident; vì vậy có **cache hit/miss SLI riêng**, không gộp miss vào technical error.

### 7.2. Cache miss và Redis unavailable cần fallback khác nhau

```text
Cache MISS:
  Redis GET -> nil
  -> load MongoDB source
  -> optionally SET Redis
  -> return Product

Redis unavailable:
  Redis GET -> timeout / connection refused
  -> classify TECHNICAL_TRANSIENT for Redis attempt
  -> use source fallback if contract permits
  -> track degraded mode, not a normal MISS
```

Nếu fall back MongoDB thành công, logical Product read có thể `SUCCESS`, trong khi Redis attempt có technical error. Hai metrics đều cần thiết; nếu chỉ báo HTTP success, outage Redis trở nên vô hình cho tới khi MongoDB bị overload.

### 7.3. SET NX trả false là conditional outcome

```java
Boolean acquired = redis.setnx("lease:order:o-42", "worker-1");
```

`false` nghĩa key đã tồn tại theo command semantics. Nó có thể là:

- Lease đang do worker khác giữ (normal contention).
- Duplicate work đã được xử lý.
- Business concurrency conflict.

Không đánh dấu `TECHNICAL_PERMANENT` chỉ vì Boolean false. Với lease thực, dùng atomic `SET NX EX/PX` (API phù hợp) để gắn TTL cùng thao tác, và nhớ lease **không phải distributed fencing**. Timeout sau SET NX vẫn có thể là unknown outcome.

### 7.4. DEL 0 là idempotent no-op hay not-found?

`DEL key` trả số keys bị xóa. Trường hợp `0`:

| Use case | Hợp đồng |
|---|---|
| Invalidate cache best-effort | Thành công idempotent dù key đã không tồn tại |
| Bắt buộc xóa một lease có owner token | DEL không đủ; cần compare-and-delete script |
| Xóa session phải tồn tại | Có thể business not-found cần đánh giá |
| Privacy deletion toàn hệ | Redis DEL 0 không chứng minh các stores khác đã xóa |

Tương tự, `HGET` không có field có thể là cache miss/data contract violation. Result primitive không chứa domain intent.

### 7.5. Redis errors riêng

| Nhóm | Ví dụ | Phân loại gợi ý |
|---|---|---|
| Connectivity | Connection refused/reset, TLS failure | Technical transient/config tùy gốc |
| Timeout | Command chưa được xác nhận | Technical attempt timeout; write có thể unknown |
| Pool/queue | Client command queue/pool saturated | Resource/throttling |
| ACL | `NOPERM` / `NOAUTH` tương ứng | Security/config technical failure |
| Wrong data type | `WRONGTYPE` | Schema/application contract violation |
| Script execution | Lua runtime/unknown command/unsupported feature | Technical permanent hoặc bug |
| Cluster routing | Redirect/failover/topology config | Transient/config theo driver behavior |
| Cache nil/empty | Redis response hợp lệ | `EXPECTED_ABSENT` |
| Lock/guard false | Conditional non-applied | Business/contended outcome |

**Không retry vô hạn mọi `RedisCommandExecutionException`**. Một lệnh không hợp lệ, ACL denial hoặc script bug không tự hết sau backoff; retry storm có thể làm nặng thêm incident.

### 7.6. Redis Streams cần item/consumer-group metrics

Với `XREADGROUP` và `XACK`:

- Một batch rỗng có thể nghĩa **không có event mới**, không phải failure.
- Event đã apply nhưng chưa XACK có thể được reclaim và phát lại.
- `XPENDING` tăng là tín hiệu consumer stuck/lag, không phải số lỗi driver.
- `XAUTOCLAIM` thành công có thể phản ánh failover bình thường nhưng cần đếm.
- `XACK=0` có thể chỉ ra entry không thuộc pending group/đã được ack hoặc workflow sai; không gộp vào network error.

Metrics nên bao gồm `pending_count`, `oldest_pending_age`, `apply_error_total`, `redelivery_count`, `checkpoint/ack_error_total` và **source-to-sink lag**. Trimming stream làm mất payload là **continuity gap** khác với transient error.

### 7.7. Phân biệt cache hit ratio và availability

\[
\mathrm{cacheHitRatio} =
\frac{\mathrm{hits}}{\mathrm{hits}+\mathrm{misses}}.
\]

Không đưa Redis command errors vào `misses`, vì như vậy outage Redis làm cache hiệu quả kém trên dashboard mà không kích hoạt availability alert. Có thể thống kê thêm `cache lookup attempts`, `transport errors`, `fallback reads` và `source load amplification`.

## 8. Cassandra: consistency, timeout, LWT và batch outcomes

### 8.1. Cassandra SELECT không trả row là một domain result

Một `CqlSession.execute(boundStatement)` có thể trả `ResultSet` không có row. Với lookup theo primary key, đó thường là “entity absent”, không phải Cassandra unavailable.

Nhưng khi ứng dụng yêu cầu đọc **vừa ghi xong**, hãy xem consistency level, topology, clocks, replica availability và hợp đồng đọc. “Không nhìn thấy row ngay” có thể do read model/consistency policy, không nhất thiết source document không tồn tại.

### 8.2. LWT `[applied]=false` không phải server failure

Cassandra Lightweight Transactions hỗ trợ conditional writes, ví dụ:

```cql
INSERT INTO order_receipts (
    tenant_id, operation_id, order_id, status
) VALUES (?, ?, ?, ?)
IF NOT EXISTS;
```

Java Driver 4.x có thể dùng:

```java
import com.datastax.oss.driver.api.core.cql.ResultSet;

ResultSet rs = session.execute(prepared.bind(
    tenantId, operationId, orderId, "CREATED"));

boolean applied = rs.wasApplied();
if (!applied) {
    // Đọc/đối chiếu receipt và business intent;
    // không tự kết luận database unavailable.
}
```

`wasApplied()==false` có thể nghĩa record đã có hoặc precondition không khớp. Với cùng event ID/payload, application có thể phân loại idempotent replay; với payload khác, đó là conflict. **Driver success không có nghĩa business condition đã áp dụng**, nhưng **business conflict không phải technical outage**.

### 8.3. ReadTimeout, WriteTimeout, Unavailable khác nhau

| Tình huống | Ý nghĩa vận hành | Hành động |
|---|---|---|
| Read timeout | Không có response đạt điều kiện trong timeout | Retry theo request/consistency, kiểm tra coordinator/replica |
| Write timeout | Không xác nhận write theo yêu cầu | Outcome có thể đã áp dụng ở một phần replicas; cần idempotent/reconcile |
| Unavailable/insufficient replicas | Không đáp ứng CL/availability | Alert availability/topology, cân nhắc degrade policy |
| Driver client timeout | Client không nhận kết quả trong deadline | Cần biết request đã gửi chưa, có thể unknown |
| LWT not applied | Conditional state mismatch | Business conflict/replay |
| Invalid CQL/schema error | Query/DDL/config không hợp lệ | Technical permanent/deploy issue |
| Hot partition/resource throttling | Latency/timeouts/throttling tăng | Investigate key distribution/limits |

Tên exception class và metadata khác nhau theo driver/version. Chỉ định `failure_kind` dựa trên **typed exceptions, server error codes, statement metadata và idempotency**; không dựa vào regex trên exception message.

### 8.4. Consistency Level là một phần hợp đồng SLI

Một operation `LOCAL_QUORUM` và một operation `ONE` có availability/latency/visibility khác nhau; không nên so chúng như cùng một workload nếu SLI yêu cầu độ nhất quán xác định. Có thể phân loại bằng **service policy** như `critical_write` hoặc `analytics_read` thay vì metric tag raw consistency value có thể thay đổi tùy từng request.

Đừng “sửa” write timeout rate bằng cách hạ consistency level mà không phân tích bất biến dữ liệu và SLA; dashboard xanh hơn có thể đi kèm đọc dữ liệu cũ, mất bảo đảm nghiệp vụ.

### 8.5. Cassandra batch là không gian riêng của metrics

Một CQL batch không có semantics tương đương transaction đa row bất kỳ trong MongoDB. Với logged/unlogged batch, partition layout, write behavior và failures cần theo contract Cassandra. Không giả định batch ACK nghĩa mọi projection trong bốn kho đã commit.

Đo:

- Batch requests, rows/mutations per batch.
- Batch sizes (bytes), p95/p99, timeouts.
- LWT contention, coordinator/partition hot spots.
- Unknown write outcomes và reconciliation.
- Retry attempts, idempotence classification và DLQ khi cần.

### 8.6. Cassandra CDC và paging errors không nên nhập chung

`CqlSession` có thể sống lâu; async paging fetch có thể lỗi ở page 3 sau khi caller đã xử lý page 1–2. Đếm một logical stream/page operation cần có progress và partial consumption; không mặc định toàn query “0 records applied”. CDC pipeline có thêm `cdc_raw disk pressure`, connector lag, schema incompatibility và history loss: đó là **continuity correctness metrics**, không chỉ CQL request errors.

## 9. Neo4j: graph absence, constraint conflicts và transaction retries

### 9.1. Không tìm thấy node/relationship thường không phải lỗi kỹ thuật

Một Cypher:

```cypher
MATCH (o:Order {tenantId:$tenantId, orderId:$orderId})
RETURN o
```

trả 0 records nếu không có node phù hợp. Ứng dụng có thể coi đó là domain not-found. Nhưng nếu query là graph projection từ MongoDB, “edge chưa xuất hiện” có thể chỉ là **projection lag**, không có nghĩa Order authoritative chưa tồn tại.

Đo riêng:

- Graph query technical failure.
- Graph lookup not-found rate.
- Source-to-graph revision lag.
- Missing/orphan relationships trong reconciliation.

### 9.2. MERGE thành công nhưng không tạo mới

```cypher
MATCH (u:User {tenantId:$tenant,uid:$userId})
MATCH (o:Order {tenantId:$tenant,orderId:$orderId})
MERGE (u)-[:PLACED]->(o)
```

Nếu pattern đã tồn tại, `MERGE` có thể match thay vì create. Đây có thể là **idempotent success**. Nếu không có anchor node, query có thể không tạo relationship mà cũng không phát một technical exception; service cần kiểm tra business outcome theo contract.

Đừng suy rằng summary counter “relationshipsCreated=0” luôn có nghĩa operation thất bại. Có thể do edge đã tồn tại hoặc anchor chưa tồn tại; phải có domain check/receipt.

### 9.3. Constraint violation có nhiều nghĩa

Neo4j uniqueness/key constraints có thể trả client/constraint errors khi duplicate. Cần phân biệt:

- Idempotent replay cùng business key.
- Hai entity khác nhau tranh chấp cùng unique value.
- Lỗi ứng dụng tạo graph không nhất quán.

Không coi mọi constraint exception là transient technical failure; retry nguyên query không đổi có thể thất bại vĩnh viễn.

### 9.4. Transient database errors và managed transaction retry

Neo4j Java Driver có cơ chế phân loại transient/client errors và managed transaction APIs có thể retry phù hợp theo contract. Các vấn đề như leader failover, connection loss hoặc lock contention cần quan sát:

- Attempt count và retry reason.
- Transaction duration bao gồm retries.
- Number of concurrent managed transactions.
- Pool wait time, server query latency.
- Unknown commit outcome sau lỗi network.

Nếu transaction callback có side effect ngoài Neo4j (Redis INCR, email send), retry có thể nhân chúng. **Không để metrics success sau retry che lặp business effect**.

### 9.5. Graph traversal có thể không lỗi nhưng vẫn làm hỏng SLO

Một traversal từ supernode có thể trả dữ liệu đúng nhưng quá chậm hoặc quá nhiều records. Đo `visited/result counts` nếu có metadata phù hợp, p95/p99, page size, query timeout, graph fan-out và active sessions. Một “zero exception” dashboard không đủ chứng minh query healthy.

### 9.6. Session/transaction và read-after-write

Neo4j Driver có transaction/bookmark/session semantics giúp quản lý causal consistency trong các điều kiện được hỗ trợ. Đừng coi việc một read trả stale/empty từ read replica thành “Order not found” nếu application đã hứa read-your-writes. Đồng thời, không chuyển một bất đồng bộ graph projection thành authority để quyết định payment/authorization theo yêu cầu mạnh.

## 10. Đồng bộ đa kho: khi source thành công nhưng projection chưa theo kịp

### 10.1. Một logical business command sinh nhiều technical attempts

Ví dụ:

```text
Client -> OrderService
   -> MongoDB transaction: Order + Outbox committed
   -> Outbox relay
        -> Redis cache invalidation
        -> Cassandra audit append
        -> Neo4j User-Order edge
        -> Search index upsert
```

MongoDB commit là mốc authoritative, còn Redis/Cassandra/Neo4j/search là các read models hoặc audit consumers được cập nhật bất đồng bộ theo contract. Nếu Neo4j outage 15 giây:

- `CreateOrder` vẫn có thể là **SUCCESS** ở nguồn.
- Neo4j sink attempts có **TECHNICAL_TRANSIENT** và backlog tăng.
- Graph projection **STALE/NOT_YET_APPLIED**; không phải “Order đã rollback”.
- Nếu business API cần graph ngay để quyết định quyền, phải có chiến lược authoritative read/revalidate hoặc workflow sync phù hợp.

Không gộp một MongoDB success và một Neo4j temporary failure thành một exception duy nhất “Order creation failed” nếu đã commit nguồn.

### 10.2. Đo lag theo revision và theo thời gian

Các thước đo:

- **Source revision**: phiên bản mới nhất của aggregate ở authoritative store.
- **Applied revision**: phiên bản mà sink đã commit.
- **Revision lag**: khoảng cách giữa hai phiên bản nếu revision tăng đều và cùng aggregate.
- **Event age/processing lag**: thời gian từ source commit tới khi sink apply.
- **Backlog age/count**: events đã nhận nhưng còn pending.
- **Continuity gap**: event/source position không còn replay được do log retention/trim.

Không suy rằng *revision lag 3* luôn tương đương 3 giây. Không suy *event timestamp* do client tự cấp là đồng hồ chính xác của server; clock skew và timestamp semantics cần được kiểm soát.

### 10.3. Sai lệch dữ liệu không luôn sinh exception

Một Java projector:

```java
// PHẢN MẪU: snapshot cũ có thể ghi đè revision mới hơn.
searchClient.index(staleDocument);
```

có thể nhận HTTP 200/driver ACK, nhưng đã làm projection sai. Vậy **technical success** không tự là **data correctness success**. Cần reconciliation:

```text
source Order revision 22
Redis cached revision 21
Neo4j projected revision 20
Cassandra audit has event IDs 20, 21, 22
```

Những trạng thái này giúp xác định lag/incorrect projection ngay cả khi tất cả client calls đều trả thành công.

### 10.4. Những chỉ số correctness bổ sung

| Metric | Định nghĩa | Cảnh báo khi |
|---|---|---|
| `projection_lag_seconds` | Thời gian event từ source tới sink apply | Vượt SLO nhiều window |
| `projection_stale_entities` | Số mẫu/đối tượng có revision đích cũ | Tăng vượt ngưỡng đã xác minh |
| `projection_missing_entities` | Có ở source nhưng thiếu ở sink ngoài cửa sổ lag | Reconciliation vượt mức |
| `projection_tombstone_conflicts` | Late event cố hồi sinh entity đã xóa | Tăng đột biến |
| `outbox_oldest_unpublished_age` | Tuổi outbox event chưa relay xong | Vượt recovery budget |
| `cdc_continuity_gap_total` | Lỗi không thể resume do thiếu history | Bất kỳ trường hợp production quan trọng |
| `dlq_pending_age` | Tuổi oldest event cần manual/automated repair | Vượt SLA |

**Lưu ý metric cardinality:** Không xuất mỗi `aggregateId` thành label trong Prometheus. Đo counts/age theo component/store/queue có số lượng giới hạn; event IDs cụ thể chỉ dùng trong logs/traces có sampling/redaction hoặc bản ghi durable.

### 10.5. Workflows nhiều nguồn authoritative

Nếu thanh toán ở payment provider và inventory ở Cassandra, không có một MongoDB transaction nào đủ bảo vệ toàn bộ workflow. Cần saga/state machine/compensation, mỗi bước có outcomes:

```text
ORDER_CREATED
STOCK_RESERVED | STOCK_REJECTED | STOCK_UNKNOWN
PAYMENT_CAPTURED | PAYMENT_REJECTED | PAYMENT_UNKNOWN
ORDER_CONFIRMED | ORDER_COMPENSATING | ORDER_RECONCILING
```

Những states này là **workflow/domain progress**, không chỉ `nosql_operation_error_total`. Đo số saga đang mắc kẹt, tuổi trung bình, attempts theo step, compensation failures và số incidents phải xử lý thủ công.

## 11. Thiết kế metric dimensions: giữ đủ để điều tra nhưng không nổ cardinality

### 11.1. Đề xuất schema metrics

Một set tags giới hạn:

```text
store       = mongodb | redis | cassandra | neo4j
component   = orders_api | order_projector | audit_writer
operation   = point_read | insert_create | conditional_write |
              delete | cache_lookup | transaction | stream_consume
template    = ORDER_BY_ID_V2 | ORDER_CREATE_V1 | ...
outcome     = success | expected_absent | business_rejected |
              business_not_found | version_conflict |
              idempotent_duplicate | technical_transient |
              technical_permanent | unknown_outcome | cancelled
failure_kind= none | timeout | connectivity | unavailable |
              throttled | pool_exhausted | schema_mapping |
              invalid_query | unknown_commit | other
```

Không cần mọi metric đều có tất cả labels. Càng nhiều chiều, số series là **tích Descartes** của số giá trị ở từng chiều: 4 stores × 15 operations × 10 outcomes × 12 failure kinds × 30 templates × 5 components có thể tạo hàng chục nghìn series, kể cả tổ hợp vô nghĩa.

### 11.2. Cấm các tags có cardinality không kiểm soát

Không dùng:

```text
tenantId
userId
orderId
sessionId
operationId
requestId
redisKey
rawCypher
rawCql
mongodbFilterJson
exceptionMessage
connectionUriWithPassword
free-form query text
```

trong metric labels. Chúng tạo một time series cho từng giá trị, gây chi phí RAM/storage/query và nguy cơ tiết lộ PII/secrets. **Trace IDs hoặc operation IDs** nằm trong tracing/logging có quota/redaction, không nằm trong Prometheus labelset.

### 11.3. Nguyên tắc “label có registry”

Mỗi team nên đăng ký:

| Chiều | Chủ sở hữu | Tập giá trị |
|---|---|---|
| `store` | Platform | 4 loại/nhóm cố định |
| `operation` | Persistence layer | Enum cố định |
| `template` | Repository owner | Tên query templates đã review |
| `outcome` | Domain+platform | Enum và định nghĩa version |
| `failure_kind` | SRE/platform | Enum được mapping từ driver metadata |
| `component` | Deployment | Service/module name ổn định |

Nếu một template bị rename, cần migration/dual query dashboards hoặc versioning; không đổi label sau mỗi refactor vì graph sẽ mất continuity.

### 11.4. Dùng exemplars/tracing thay vì metric per ID

Một spike timeout cần biết yêu cầu nào bị ảnh hưởng. Có thể dùng:

- Metric aggregate theo operation/template.
- Trace sampling/exemplars khi backend hỗ trợ.
- Structured log có correlation ID và hash/redaction phù hợp.
- Durable incident records cho unknown operations cần reconciliation.

Đừng tăng cardinality chỉ để “click từ biểu đồ sang request”; dùng observability backend phù hợp và quyền truy cập riêng.

### 11.5. Tách counters, gauges và histograms

| Loại | Dùng cho | Bẫy |
|---|---|---|
| **Counter** | Tổng số operations, attempts, retries, failures, condition events | Reset khi process restart; dùng rate/increase |
| **Gauge** | In-flight, pool pending, DLQ size, unknown pending | Có thể mất trạng thái khi instance chết; aggregation phải đúng |
| **Timer/Histogram** | Latency operations/attempts, batch size, event age | Percentile không thể cộng tùy tiện giữa instances |
| **DistributionSummary** | Count/bytes per batch, result size | Chi phí bucket/labels; không dùng value như tag |

Với Prometheus, nên dùng histogram buckets được thiết kế theo latency SLO khi cần aggregate p95/p99 qua nhiều instances. **Percentiles local client-side không cộng được** bằng cách lấy trung bình p95 từng pod.

## 12. Micrometer trong Java: ghi một logical outcome đúng một lần

### 12.1. Design interfaces trước khi viết metrics

Ví dụ Java 17+:

```java
enum StoreKind {
    MONGODB, REDIS, CASSANDRA, NEO4J
}

enum OperationKind {
    POINT_READ, CONDITIONAL_WRITE, INSERT_CREATE,
    DELETE, CACHE_LOOKUP, TRANSACTION, STREAM_CONSUME
}

enum OperationOutcome {
    SUCCESS,
    EXPECTED_ABSENT,
    BUSINESS_REJECTED,
    BUSINESS_NOT_FOUND,
    VERSION_CONFLICT,
    IDEMPOTENT_DUPLICATE,
    TECHNICAL_TRANSIENT,
    TECHNICAL_PERMANENT,
    UNKNOWN_OUTCOME,
    CANCELLED
}

enum FailureKind {
    NONE, TIMEOUT, CONNECTIVITY, UNAVAILABLE,
    THROTTLED, POOL_EXHAUSTED, SCHEMA_MAPPING,
    INVALID_QUERY, AUTHENTICATION, AUTHORIZATION_CONFIG,
    TRANSIENT_TRANSACTION, UNKNOWN_COMMIT, OTHER
}
```

Các enums chỉ minh họa một taxonomy **sở hữu bởi ứng dụng**. Khi hệ có nhiều services, chia sẻ schema/contract và tránh mỗi service dùng chữ “failure” theo nghĩa riêng.

### 12.2. Tách outcome khỏi exception

```java
record OperationAssessment(
    OperationOutcome outcome,
    FailureKind failureKind
) {
    static OperationAssessment success() {
        return new OperationAssessment(
            OperationOutcome.SUCCESS, FailureKind.NONE);
    }

    static OperationAssessment notFound() {
        return new OperationAssessment(
            OperationOutcome.BUSINESS_NOT_FOUND,
            FailureKind.NONE);
    }

    static OperationAssessment timeout() {
        return new OperationAssessment(
            OperationOutcome.TECHNICAL_TRANSIENT,
            FailureKind.TIMEOUT);
    }
}
```

Một `BusinessResult` có thể được trả thành công từ driver nhưng assessed là `BUSINESS_REJECTED`; một exception kết nối có thể tạo `TECHNICAL_TRANSIENT`. **Kết quả nghiệp vụ phải được explicit**, không ép mọi kết quả khác success thành exception.

### 12.3. Instrumenter synchronous đơn giản

```java
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import java.util.function.Supplier;

final class NoSqlOperationMetrics {
    private final MeterRegistry registry;

    NoSqlOperationMetrics(MeterRegistry registry) {
        this.registry = registry;
    }

    void record(
            StoreKind store,
            OperationKind operation,
            String queryTemplate,
            OperationAssessment assessment,
            long elapsedNanos) {

        String storeTag = store.name().toLowerCase(java.util.Locale.ROOT);
        String opTag = operation.name().toLowerCase(java.util.Locale.ROOT);
        String outcomeTag = assessment.outcome().name()
            .toLowerCase(java.util.Locale.ROOT);
        String failureTag = assessment.failureKind().name()
            .toLowerCase(java.util.Locale.ROOT);

        Counter.builder("nosql.logical.operations")
            .tag("store", storeTag)
            .tag("operation", opTag)
            .tag("template", queryTemplate)
            .tag("outcome", outcomeTag)
            .tag("failure_kind", failureTag)
            .register(registry)
            .increment();

        Timer.builder("nosql.logical.duration")
            .tag("store", storeTag)
            .tag("operation", opTag)
            .tag("template", queryTemplate)
            .tag("outcome", outcomeTag)
            .register(registry)
            .record(elapsedNanos, java.util.concurrent.TimeUnit.NANOSECONDS);
    }
}
```

**Điều kiện an toàn:** `queryTemplate` phải là **ID từ allowlist/config/code**, không phải câu query động. MeterRegistry thường quản lý cache meters theo tên/tags; đừng tạo tags không giới hạn. Trong production có thể tối ưu việc lookup meters, dùng common tags/filters và chuẩn hóa histogram buckets; ví dụ trên ưu tiên rõ ý tưởng.

### 12.4. Đo tại ranh giới logical command, không chỉ trong repository

```java
record FindOrderResult(boolean found, String orderId) {}

FindOrderResult findOrderInstrumented(
        String tenantId, String orderId) {
    long started = System.nanoTime();
    OperationAssessment assessment = null;

    try {
        FindOrderResult result = doReadOrder(tenantId, orderId);
        assessment = result.found()
            ? OperationAssessment.success()
            : OperationAssessment.notFound();
        return result;
    } catch (Exception failure) {
        assessment = classifyTechnicalOrUnknown(failure);
        throw failure;
    } finally {
        if (assessment != null) {
            metrics.record(
                StoreKind.MONGODB,
                OperationKind.POINT_READ,
                "ORDER_BY_ID_V2",
                assessment,
                System.nanoTime() - started);
        }
    }
}
```

Các helpers `doReadOrder`, `classifyTechnicalOrUnknown` và field `metrics` là abstractions do ứng dụng cung cấp. Ví dụ nhấn mạnh: **ghi metric đúng một lần cho logical outcome đã phân loại**, kể cả khi method trả kết quả not-found; luôn rethrow exception để caller không bị che lỗi. Một classifier thật cần biết operation semantics và exception/context; không thể suy mọi timeout read/write như nhau.

### 12.5. Dùng monotonic clock cho duration

`System.nanoTime()` phù hợp đo elapsed duration hơn `System.currentTimeMillis()`, vì wall clock có thể chỉnh theo NTP. Muốn tính event lag theo timestamp của hai hệ, phải xử lý clock skew và nguồn thời gian đáng tin cậy; không dùng `nanoTime` từ hai processes để so tuyệt đối.

### 12.6. Không đếm logical success trước khi transaction commit

Trong MongoDB/Neo4j transaction, một thao tác `insert` có thể phát result sớm nhưng transaction tổng thể chưa commit. Nếu instrumenter đặt dưới `repository.save()`, nó có thể ghi `SUCCESS` trong khi commit sau đó thất bại. Đặt logical outcome metric tại **ranh giới đã xác nhận commit/rollback/resolution**, và dùng separate driver-attempt metric cho từng query con.

### 12.7. Khi business condition không phải exception

Ví dụ `tryReserveStock()` trả:

```java
sealed interface ReserveStockResult {
    record Reserved(String reservationId)
        implements ReserveStockResult {}
    record InsufficientStock(long available)
        implements ReserveStockResult {}
    record RevisionConflict(long observedRevision)
        implements ReserveStockResult {}
}
```

Tầng service map:

```text
Reserved             -> SUCCESS
InsufficientStock    -> BUSINESS_REJECTED (reason=INSUFFICIENT_STOCK)
RevisionConflict     -> VERSION_CONFLICT
```

Không cần dùng exception cho điều kiện xảy ra thường xuyên. Cũng không nên gắn `available` hoặc `observedRevision` làm metric tag; đó là values có cardinality rất lớn.

## 13. Lớp phân loại lỗi: từ driver metadata sang ý nghĩa có thể hành động

### 13.1. Một classifier không nên phục vụ tất cả store bằng string matching

Phản mẫu:

```java
// PHẢN MẪU: text message khác nhau theo locale/driver/version.
if (error.getMessage().contains("timeout")) {
    return OperationOutcome.TECHNICAL_TRANSIENT;
}
if (error.getMessage().contains("duplicate")) {
    return OperationOutcome.SUCCESS;
}
```

Message có thể đổi, bị lồng trong exception khác hoặc chứa thông tin người dùng/secret. Thay vào đó:

- Kiểm tra **typed exception** và driver/server error codes.
- Với MongoDB, xem error labels và duplicate key code theo operation/constraint.
- Với Redis, tách connection/timeout, command execution/ACL/wrongtype.
- Với Cassandra, xem timeout/unavailable/conditional result, consistency policy và statement idempotence.
- Với Neo4j, xem error classification/codes và transaction state.
- Kết hợp với **operation intent** và domain receipt, không chỉ exception.

### 13.2. Input của classifier cần có ngữ cảnh

```java
record OperationContext(
    StoreKind store,
    OperationKind operation,
    String templateId,
    boolean mutationMayHaveBeenSent,
    boolean idempotentCommand
) {}

interface OperationErrorClassifier {
    OperationAssessment classify(
        OperationContext context, Throwable failure);
}
```

Không đưa business/tenant IDs vào metric tags, nhưng classifier có thể cần chúng **trong bộ nhớ để đối chiếu**. `mutationMayHaveBeenSent` không luôn biết chắc; nếu thiếu bằng chứng, đừng mặc định `false`. Với write timeout, outcome có thể unknown ngay cả khi idempotent command cho phép retry an toàn.

### 13.3. Ví dụ mapper MongoDB mức thấp

```java
import com.mongodb.MongoException;

OperationAssessment classifyMongoLowLevel(
        OperationContext ctx, Throwable failure) {
    Throwable root = unwrap(failure);
    if (root instanceof MongoException mongo) {
        if (mongo.hasErrorLabel("UnknownTransactionCommitResult")) {
            return new OperationAssessment(
                OperationOutcome.UNKNOWN_OUTCOME,
                FailureKind.UNKNOWN_COMMIT);
        }
        if (mongo.hasErrorLabel("TransientTransactionError")) {
            return new OperationAssessment(
                OperationOutcome.TECHNICAL_TRANSIENT,
                FailureKind.TRANSIENT_TRANSACTION);
        }
        if (mongo.getCode() == 11000) {
            // CHƯA biết đó là replay thành công hay violation!
            // Bỏ lại cho domain-level resolver phân loại.
            return new OperationAssessment(
                OperationOutcome.BUSINESS_REJECTED,
                FailureKind.NONE);
        }
    }
    return genericTechnicalAssessment(ctx, root);
}
```

`unwrap` và `genericTechnicalAssessment` là helpers do ứng dụng triển khai. Mục đích: dùng metadata typed khi có, nhưng **đừng hard-code mọi duplicate thành business rejected** ở đây; ví dụ đang trả một *đánh giá tạm*, domain layer phải kiểm tra unique constraint/receipt để phân loại cuối thành `IDEMPOTENT_DUPLICATE`, `BUSINESS_REJECTED` hoặc data integrity incident.

Một mapping production tốt hơn có thể trả **LowLevelErrorCategory.DUPLICATE_KEY** rồi resolver ở tầng domain xác định final outcome. Nếu thất bại trong resolution vì database unavailable, logical outcome không được mặc định business failure.

### 13.4. Phân loại lỗi nested/wrapped

Spring data access abstractions có thể wrap driver exception vào `DataAccessException` hoặc lỗi Reactor/CompletionStage; không unwrap bằng cách “lấy root cause cuối cùng” vô điều kiện nếu lớp giữa có metadata quan trọng (transaction labels, SQL/CQL state, retry-after). Nên xây per-adapter extractor:

1. Nhận direct typed exception.
2. Kiểm tra wrapper của Spring/driver.
3. Giữ metadata có ích cho debugging.
4. Tránh infinite cause cycles.
5. Fallback `OTHER` khi không chắc, **không tự chèn business classification**.

### 13.5. Unknown outcome phải có resolution state machine

```text
UNKNOWN
  -> RESOLVING
      -> CONFIRMED_COMMITTED
      -> CONFIRMED_NOT_APPLIED
      -> CONFLICTED / NEEDS_MANUAL_RECONCILIATION
      -> STILL_UNKNOWN
```

Application có thể truy vấn idempotency receipt theo operation ID, unique business key và payload hash. Điều này **không đơn giản là đọc cache hoặc read replica có thể stale**. Nếu receipt không tồn tại trong một lần đọc, chưa chắc write không xảy ra khi consistency/replication lag hoặc transaction còn in flight. Cần deadline/retry policy và nguồn có thẩm quyền.

Metrics:

```text
unknown_detected_total
unknown_resolution_total{result="confirmed_committed|..."}
unknown_pending
unknown_oldest_age_seconds
```

Không chỉ log warning rồi bỏ qua: unconfirmed payments/orders có thể cần operational recovery workflow.

### 13.6. Classification có thể thay đổi sau reconciliation

Một logical operation ban đầu `UNKNOWN_OUTCOME` rồi được xác nhận committed. Không nên **giảm một counter đã tăng** để sửa lịch sử; counters là monotonic. Dùng:

- Counter `initial_outcome_unknown_total` khi phát hiện.
- Counter `resolution_total{result=confirmed_committed}` sau resolution.
- Gauge `unknown_pending` cho backlog hiện tại.
- Durable receipt/state machine làm nguồn sự thật về trạng thái cuối.

Việc chỉ cập nhật một metric “logical outcome success” lần thứ hai có thể làm **đếm hai lần cùng một logical operation**. Nếu muốn báo cáo final business outcome, nên dùng receipt ledger hoặc metric riêng theo transition, với định nghĩa rõ có thể cập nhật lại và window/time attribution.

## 14. Instrumentation Reactor: không ghi success trước khi stream hoàn tất

### 14.1. Cold Publisher có thể được subscribe nhiều lần

Trong Reactor:

```java
Mono<OrderReceipt> write = orderService.create(command);
```

đây thường là **một Publisher**, chưa phải một operation đã thực thi. Nếu hai callers `subscribe()` vào cùng cold Publisher, có thể tạo hai attempts hoặc hai logical invocations tùy cách tổ chức. Metrics cần đặt scope:

- Một subscription tương ứng **một observed invocation** ở service boundary.
- Một logical business command nên có **operation ID** ổn định nếu retry/replay.
- Retry nội bộ không làm metric logical operation tăng mỗi attempt.

Nếu cần đếm **unique logical commands theo operation ID** xuyên process restarts, Prometheus Counter trong từng pod không đủ; phải có durable receipt/ledger để dedup, rồi xuất aggregated counts từ nguồn thích hợp.

### 14.2. Reactor observer minh họa

```java
import java.util.function.Function;
import java.util.function.Supplier;
import java.util.concurrent.atomic.AtomicReference;
import reactor.core.publisher.Mono;

final class ReactiveMetricsObserver {
    private final NoSqlOperationMetrics metrics;

    ReactiveMetricsObserver(NoSqlOperationMetrics metrics) {
        this.metrics = metrics;
    }

    <T> Mono<T> observe(
            StoreKind store,
            OperationKind operation,
            String template,
            Supplier<Mono<T>> source,
            Function<T, OperationAssessment> classifyValue,
            Function<Throwable, OperationAssessment> classifyError,
            OperationAssessment emptyOutcome) {

        return Mono.defer(() -> {
            final long started = System.nanoTime();
            AtomicReference<OperationAssessment> assessment =
                new AtomicReference<>(new OperationAssessment(
                    OperationOutcome.UNKNOWN_OUTCOME,
                    FailureKind.OTHER));

            return source.get()
                .doOnSuccess(value -> assessment.set(
                    value == null
                        ? emptyOutcome
                        : classifyValue.apply(value)))
                .doOnError(error -> assessment.set(
                    classifyError.apply(error)))
                .doOnCancel(() -> assessment.set(
                    new OperationAssessment(
                        OperationOutcome.CANCELLED,
                        FailureKind.NONE)))
                .doFinally(signal -> metrics.record(
                    store, operation, template,
                    assessment.get(),
                    System.nanoTime() - started));
        });
    }
}
```

**Giới hạn của mẫu:**

- Đây là observer cho một **Mono terminal result**; `Flux` stream dài cần semantics khác.
- `Mono<Void>` hoàn tất với value `null`, vì vậy caller phải truyền **emptyOutcome=SUCCESS** nếu thành công là empty completion; với lookup optional có thể chọn `EXPECTED_ABSENT`.
- `doOnError` classification phải không ném thêm exception; nên có fallback/try-catch ở boundary thật.
- `doOnCancel` đo **client-observed cancel**, không khẳng định write chưa commit; cần resolution nếu mutation đã gửi.
- Metrics là side effect có thể không chạy nếu process bị SIGKILL; durable receipt mới là nguồn cho exactly-once business outcome.
- `doFinally` có thể được gọi một lần trên subscription ở operator này, nhưng retry/flatMap placement quyết định có bao nhiêu subscriptions được quan sát. Test để tránh double counting.

### 14.3. Đặt retry bên trong observer logical

```java
Mono<OrderReceipt> logical =
    Mono.defer(() -> mongoWriter.oneAttempt(command))
        .retryWhen(safeRetryPolicy);

return observer.observe(
    StoreKind.MONGODB,
    OperationKind.TRANSACTION,
    "CREATE_ORDER_V1",
    () -> logical,
    receipt -> OperationAssessment.success(),
    error -> classifier.classify(ctx, error),
    new OperationAssessment(
        OperationOutcome.UNKNOWN_OUTCOME,
        FailureKind.OTHER));
```

`mongoWriter`, `safeRetryPolicy` và `classifier` là dependency/app-defined; ví dụ minh họa vị trí. `safeRetryPolicy` **chỉ được retry những tình huống toàn transaction/command có semantics replay an toàn**; nếu trong `oneAttempt` đã commit rồi chỉ mất ACK, cần resolution trước khi retry toàn bộ transaction. Một operator `retryWhen` không tự xử lý `UnknownTransactionCommitResult`.

### 14.4. Ghi attempt metrics ở lớp thấp hơn

```text
Logical observer wraps:
  [ Retry policy wraps:
      [ Driver attempt observer wraps:
          MongoClient/Redis/CqlSession/Neo4j Driver operation ]]]
```

Khi retry xảy ra:

- Attempt observer ghi error/success mỗi lần gọi.
- Retry counter tăng sau decision retry.
- Logical observer ghi **một terminal outcome**.

Nếu framework auto-instrumentation đã đo driver attempts, không tự bọc tất cả operations lần nữa với cùng metric name rồi double count. So sánh exact scopes: SQL/NoSQL client spans và application logical command spans khác nhau.

### 14.5. Không dùng `doOnNext` làm commit signal

Với reactive MongoDB/Neo4j transaction:

```java
return repository.save(order)
    .doOnNext(saved -> recordLogicalSuccess()) // PHẢN MẪU.
    .as(transactionalOperator::transactional);
```

`saved` có thể được phát trước khi transaction commit hoàn tất. Nên đặt logical observer **ngoài** transactional publisher, nơi framework chỉ hoàn tất sau transaction boundary được xử lý theo contract; vẫn phải đối chiếu unknown commit result. Không coi một item emitted là “business effect durable” nếu transaction commit có thể thất bại.

### 14.6. Tránh dùng `onErrorResume(Mono.empty())` che lỗi

```java
return redis.opsForValue().get(key)
    .onErrorResume(error -> Mono.empty());
```

Đoạn này biến Redis timeout thành **cache miss** nếu không có metric và policy riêng. Điều đó có thể phù hợp với một fallback có chủ đích, nhưng nên:

1. Ghi Redis attempt technical failure.
2. Distinguish fallback from natural miss.
3. Gọi source authoritative nếu cần.
4. Ghi logical read outcome sau source read.
5. Alert Redis outage nếu fallback volume tăng.

Nếu `onErrorResume` nằm trước instrumentation của Redis, có thể che sạch errors trên dashboard.

### 14.7. Stream consumers khác request/response APIs

Với Change Streams/Redis Streams/Kafka CDC, đo:

- Một **event apply attempt** cho mỗi event.
- Một **event final effect** sau idempotency/revision guard.
- ACK/checkpoint success/failure.
- Current pending/inflight/lag.

Không dùng “stream Flux completed” làm metric thành công: nguồn tail vô hạn có thể không bao giờ complete cho đến shutdown. `take(10)` hoặc cancellation bởi consumer không đồng nghĩa 10 events đã checkpoint.

## 15. Tracing/OpenTelemetry: tìm nguyên nhân mà không làm rò dữ liệu

### 15.1. Một trace từ request đến NoSQL

```mermaid
flowchart TD
    A[HTTP POST /orders] --> B[OrderService.create]
    B --> C[MongoDB transaction span]
    C --> D[MongoDB insert Order]
    C --> E[MongoDB insert Outbox]
    B --> F[Business outcome / receipt]
    E --> G[Outbox event]
    G --> H[CDC / broker consumer]
    H --> I[Neo4j apply span]
    H --> J[Redis invalidate span]
    H --> K[Cassandra audit span]
```

Trace giúp phân tích **request nào chậm, call nào retry, connection pool nào bị nghẽn**, còn metrics tổng hợp dùng để phát hiện xu hướng/SLO. Không kỳ vọng một HTTP request span luôn kéo dài qua nhiều giờ CDC delivery; với background workers, dùng **trace links/correlation event ID** theo instrumentation framework và sampling policy.

### 15.2. Tracing attributes nên giới hạn

Các attributes gợi ý:

```text
db.system.name = mongodb
db.operation.name = update
app.query_template = ORDER_UPDATE_CAS_V2
app.outcome = version_conflict
app.failure_kind = none
app.retry_attempt = 2
app.component = orders_api
```

Tên semantic conventions của OpenTelemetry có thể đổi theo version; dùng attributes chính thức tương ứng với instrumentation đang áp dụng, và thêm custom app attributes có chuẩn nội bộ. **Không ghi raw queries với bound PII, Redis keys, Mongo documents, user emails, credentials hay operation IDs bừa bãi** vào spans; event/correlation identifiers phải qua redaction/sampling và access controls.

### 15.3. Metrics, logs và traces phục vụ câu hỏi khác nhau

| Công cụ | Câu hỏi chính | Ví dụ |
|---|---|---|
| Metrics | Có bao nhiêu errors, tăng từ khi nào, SLO có bị vi phạm? | Timeout 3% trên MongoDB transaction |
| Trace | Call nào ở đâu làm request chậm/thất bại? | Attempt 2 chờ Neo4j pool 800 ms |
| Structured logs | Lỗi cụ thể và quyết định classification nào? | Operation op-42 đang unknown và chờ resolve |
| Durable business ledger | Effect đã commit thực tế chưa? | Receipt theo operation ID và revision |

Metrics/traces không thay thế **durable source of truth**. Khi nghi payment/order bị ghi hai lần, cần kiểm tra authoritative records và idempotency receipts, không chỉ lấy 1 dòng log “request completed”.

### 15.4. Sampling có thể che lỗi hiếm

Tracing có thể lấy mẫu 1% requests để tiết kiệm chi phí; một unknown commit error hiếm có thể **không có full trace**. Vì vậy counters/ledgers phải ghi mọi outcome quan trọng theo contract (không phụ thuộc tracing sampling). Với errors nghiêm trọng, cân nhắc tail-based sampling hoặc event-driven diagnostic collection, nhưng phải kiểm soát PII và capacity.

### 15.5. Liên hệ retry attempts trong trace

Một trace cần cho thấy:

```text
logical_command CREATE_ORDER
  attempt=1: transient connection error
  backoff=100ms
  attempt=2: write committed, ACK lost
  resolution: receipt found
  logical outcome: confirmed success
```

Nếu chỉ có một span “CREATE_ORDER success 900ms”, retry amplification bị che. Ngược lại, nếu mỗi attempt là một root request trace, không thấy chúng thuộc cùng logical command. Instrumentation cần **cấu trúc parent/child hoặc links có correlation thích hợp**, không gắn operationId làm metric label.

## 16. Dashboard Prometheus/Grafana: thao tác, kết quả và độ trễ

### 16.1. Một dashboard tối thiểu không nên chỉ có HTTP status

Đối với mỗi `store + operation + template`:

1. Logical operation throughput (ops/s).
2. Logical technical failure rate.
3. Business reject/not-found/conflict rates.
4. Unknown outcome count và pending age.
5. Driver attempt error rate và retry amplification.
6. Logical latency p50/p95/p99.
7. Driver latency p95/p99 và pool active/pending.
8. Backlog/lag/reconciliation cho consumers.
9. Resource saturation (CPU, disk, memory, connections).
10. Last deployment/configuration change annotation.

Đối với MongoDB transaction, thêm commit/abort, write conflicts và oplog/replica health. Với Redis thêm hit/miss, pool/queue và eviction. Với Cassandra thêm per-CL timeout/unavailable, hot partitions và LWT contention. Với Neo4j thêm pool wait, active transactions và graph query fan-out.

### 16.2. Prometheus naming từ Micrometer cần được kiểm tra

Một Counter Micrometer tên `nosql.logical.operations` thường được chuyển thành time series Prometheus dạng:

```text
nosql_logical_operations_total{
  store="mongodb",
  operation="transaction",
  template="CREATE_ORDER_V1",
  outcome="technical_transient",
  failure_kind="timeout"
}
```

Timer `nosql.logical.duration` thường xuất ra `_seconds_count`, `_seconds_sum` và, **nếu bật histogram buckets phù hợp**, `_seconds_bucket`. Exact naming/export configuration có thể khác giữa Micrometer Registry versions và exporters; **xem /actuator/prometheus thực tế**, không copy queries nếu tên khác.

Ví dụ enabling histogram có thể thực hiện theo Spring Boot metrics distribution configuration hoặc `Timer.builder(...).publishPercentileHistogram()`. Lựa chọn buckets theo latency SLO và kiểm soát chi phí series.

### 16.3. Tính tỷ lệ technical terminal failure

PromQL minh họa, nhóm theo store và operation:

```promql
sum by (store, operation) (
  rate(nosql_logical_operations_total{
    outcome=~"technical_transient|technical_permanent"
  }[5m])
)
/
clamp_min(
  sum by (store, operation) (
    rate(nosql_logical_operations_total[5m])
  ),
  1e-9
)
```

Đây là tỷ lệ **logical terminal technical failure** nếu mỗi logical subscription được đếm đúng một lần. `UNKNOWN_OUTCOME` nên được hiển thị riêng và có thể được tính là bad event theo SLO của ứng dụng. Nếu bộ đếm cũng thu nhận bước validation trước DB, hãy thay metric/denominator tương ứng.

### 16.4. Tỷ lệ business conflicts

```promql
sum by (store, operation) (
  rate(nosql_logical_operations_total{
    outcome="version_conflict"
  }[5m])
)
/
clamp_min(
  sum by (store, operation) (
    rate(nosql_logical_operations_total[5m])
  ),
  1e-9
)
```

Không gộp nó với availability failure; đặt panel bên cạnh và so với baseline/seasonality. Một đợt migration tăng optimistic locking conflicts có thể chỉ ra hotspot hoặc race logic, dù technical error rate vẫn thấp.

### 16.5. Unknown outcomes

```promql
sum by (store, operation) (
  increase(nosql_logical_operations_total{
    outcome="unknown_outcome"
  }[10m])
)
```

Panel này cho thấy **newly detected unknowns trong mười phút**, không phải pending unresolved. Cần thêm một gauge như `nosql_unknown_pending` xuất từ durable resolution queue; với một lỗi có ảnh hưởng tiền/tồn kho, pending age có thể quan trọng hơn total count.

### 16.6. p95 latency bằng histogram

Nếu Prometheus có histogram buckets:

```promql
histogram_quantile(
  0.95,
  sum by (le, store, operation) (
    rate(nosql_logical_duration_seconds_bucket[5m])
  )
)
```

Gộp histograms cùng bucket schema/units hợp lệ trước khi ước lượng quantile. Không lấy trung bình các p95 theo instance. Với templates có latency rất khác nhau, query theo `template` hoặc panel riêng; một p95 pha trộn point read và graph traversal có thể không có ý nghĩa.

### 16.7. Retry amplification ratio

Nếu có `nosql_driver_attempts_total` và `nosql_logical_operations_total` theo cùng workload:

```promql
sum by (store, operation) (
  rate(nosql_driver_attempts_total[5m])
)
/
clamp_min(
  sum by (store, operation) (
    rate(nosql_logical_operations_total[5m])
  ),
  1e-9
)
```

Tỷ lệ 1.0 gần nghĩa trung bình một driver attempt/logical command; 1.4 có thể báo retry amplification. **Chỉ diễn giải như vậy khi mỗi logical operation tương ứng một loại driver attempt**. Một transaction hợp pháp có ba CQL/Mongo calls đã làm ratio lớn hơn 1 dù không retry. Khi workflow có nhiều subcommands, nên instrument **attempts của cùng một unit retry** hoặc đo `retries per command` riêng.

### 16.8. Cache hit ratio

```promql
sum(rate(nosql_cache_events_total{result="hit"}[5m]))
/
clamp_min(
  sum(rate(nosql_cache_events_total{result=~"hit|miss"}[5m])),
  1e-9
)
```

Exclude technical error responses khỏi denominator hit/miss, nhưng hiển thị **Redis command failure rate và fallback reads** cạnh đó. Nếu cache đã bị vô hiệu hóa có chủ đích, hit ratio 0 không tự là outage.

### 16.9. Vấn đề traffic thấp

Khi chỉ có ba requests/phút, một lỗi làm error rate 33%; alert `>1%` ngay có thể gây nhiễu. Một hệ thống tốt dùng thêm:

- Minimum event count trong window.
- Multi-window error budget burn rate.
- Duration/for threshold và severity.
- Operation criticality, không dùng một ngưỡng cho mọi service.

Nhưng **unknown payment commits** có thể xứng đáng cảnh báo ngay dù chỉ một event; không áp minimum traffic để che lỗi tính đúng dữ liệu nghiêm trọng.

## 17. SLI, SLO và alerting: đặt mục tiêu theo contract

### 17.1. Mỗi SLI phải ghi chính xác tử số/mẫu số

Ví dụ cho `CREATE_ORDER`:

```text
Eligible logical requests:
  Valid authenticated commands accepted for processing.

Good outcomes:
  Confirmed committed, hoặc idempotent replay được xác nhận.

Bad outcomes:
  Terminal technical error, unknown commit vượt resolution deadline.

Excluded/separate:
  Business rejection do rule hợp lệ, invalid request,
  user-initiated cancellation theo policy.
```

Không tự loại bỏ những khó chịu của người dùng khỏi SLO để metric đẹp hơn. Nếu SLO API hứa trả kết quả xác định trong ba giây, một unknown commit mà service chưa resolve sau deadline **không phải good event**, kể cả sau đó database xác nhận đã commit.

### 17.2. Availability và correctness không đồng nghĩa

| SLO | Ví dụ good event | Ví dụ bad event |
|---|---|---|
| Read technical availability | Trả found/not-found đúng contract trong deadline | Database unavailable/timeout không fallback được |
| Write acknowledged availability | Confirmed outcome trong deadline | Timeout/unknown không được resolve |
| Data correctness | Projection revision đúng, không resurrect delete | Stale overwrite, missing event |
| Cache service health | Cache hit/miss được xử lý bình thường | Redis outage nếu cache là critical dependency |
| Business fulfillment | Đơn hàng được xác nhận/giao theo deadline | Stuck saga, payment rejected theo policy |
| CDC continuity | Không thiếu event trong replay window | Token expired/stream trimmed làm mất đoạn |

Một hệ có 99.99% HTTP 200 nhưng 0.5% Order bị duplicate vẫn là sự cố lớn; cần SLO correctness/idempotency riêng.

### 17.3. Chia severity theo tác động

| Tín hiệu | Severity gợi ý | Hành động |
|---|---|---|
| Single cache miss | Không alert | Metric hit/miss |
| Cache miss ratio tăng sau deploy | Warning/troubleshooting | Kiểm tra TTL/eviction/key format |
| Technical error rate tăng trên critical write | Page nếu vượt SLO burn policy | Kiểm tra DB health/retry |
| Unknown payment/order commit tồn đọng | Page hoặc ticket theo criticality | Resolve receipt/ledger |
| Neo4j projection lag vài giây trong SLA | Không page | Dashboard |
| CDC continuity gap làm mất event | Page/data correctness incident | Dừng/rebuild/reconcile |
| Cassandra LWT conflict rate đột biến | Warning hoặc page tùy business impact | Investigate hot partition/logic |
| High p99 MongoDB/Neo4j pool wait | Warning/page khi đã tác động SLO | Admission control/scale/query |
| Schema mapping error sau release | Page cho critical path | Rollback/sửa migration/DLQ |
| Redis ACL denied trên service mới | Security/config alert | Sửa permissions, không bật admin vô điều kiện |

Severity không suy chỉ từ error class; nó cần business criticality, traffic volume, baseline, blast radius, retry recovery và deadline.

### 17.4. Multi-window burn rates

Một SLO 99.9% cho phép error budget khoảng 0.1% trong window. **Burn rate** là tốc độ tiêu thụ error budget so với mức cho phép. Có thể alert trên hai cửa sổ ngắn/dài để giảm nhiễu, ví dụ 5 phút + 1 giờ cho rapid burn và 30 phút + 6 giờ cho sustained burn, nhưng thresholds phải được tính từ SLO/business constraints và traffic thực.

Không paste một “standard SRE number” rồi áp vào mọi NoSQL operation. Một cache best-effort khác payment commit hay security revocation.

### 17.5. Alert phải điều tra được

Một alert hữu ích nên có:

```text
Title: High logical technical failure on CREATE_ORDER
Store: mongodb
Operation: transaction
Template: CREATE_ORDER_V1
Window: 5m (và sustained window)
Observed: 3.2% terminal technical failures
Expected: below 0.5% (example policy)
Related: attempts, retry rate, pool, topology
Runbook: /runbooks/order-mongodb-transaction
```

Runbook URL ở đây là **minh họa**, không phải file đã được tạo. Không gửi alert chỉ có một exception message hoặc một raw MongoDB query chứa customer data.

### 17.6. Chống “metrics masking”

Những thao tác có thể vô tình làm dashboard xanh:

```text
Redis GET timeout -> onErrorResume(Mono.empty()) -> count cache miss.
Mongo transaction commit uncertain -> classify success ngay.
Neo4j write conflict -> catch Exception -> ignore.
Cassandra LWT [applied]=false -> count write success.
CDC mapping error -> ack event rồi không DLQ.
```

Để phòng:

- Luôn instrument **trước fallback** cho driver attempts.
- Logic terminal outcome kiểm tra business receipt.
- Không swallow exceptions bắt buộc.
- Ghi riêng fallback/degraded mode/unknown.
- Fault-injection test chứng minh metric không đổi sai khi operator placement thay đổi.

## 18. Kết hợp timeout, retries và saturation để tìm nguyên nhân

### 18.1. Một timeout không phải một root cause

Timeout có thể do:

- Pool connection wait dài.
- Server CPU/disk saturation.
- Hot key/partition/supernode.
- Query plan thiếu index.
- Network/retransmission/TLS/DNS.
- Retry storm tạo tải thứ cấp.
- Transaction giữ lock quá lâu.
- Application event loop bị block.

Tìm nguyên nhân cần **correlate nhiều metrics**, không chỉ đổi timeout từ 2 giây thành 20 giây. Tăng timeout đôi khi che tạm lỗi nhưng tăng in-flight operations và làm pool cạn nhanh hơn.

### 18.2. Chuỗi phản hồi dương gây outage

```mermaid
flowchart TD
    A[Database latency tăng] --> B[Client timeouts]
    B --> C[Retries tăng]
    C --> D[In-flight ops / pool pending tăng]
    D --> E[Server contention tăng]
    E --> A
```

Đo timeout rate, retry rate, pool pending, p99 DB latency và queue age cùng thời điểm để phát hiện vòng lặp này. Cần **bounded retries, exponential backoff + jitter, circuit breaker/bulkhead, admission control và capacity planning**.

### 18.3. Retry budget: phân biệt “đã thử” và “đã được phép thử lại”

Một retry policy nên ghi:

```text
attempts_started
attempts_failed_by_kind
retry_decisions_allowed
retry_decisions_denied_by_reason
retry_delay_ms
deadline_exceeded
operation_resolution_outcome
```

“Lỗi transient” là điều kiện cần nhưng **không đủ** để retry. Nếu một `Redis INCR`, Cassandra counter hoặc Neo4j `CREATE` có thể đã commit trước timeout, phải idempotent/resolve trước khi phát lại.

### 18.4. Phân biệt saturation và bad queries

| Pattern | Gợi ý vấn đề | Kiểm tra |
|---|---|---|
| p99 cao, CPU DB cao, cùng template chậm | Missing index/large scan | Explain/PROFILE và data distribution |
| p99 cao, pool pending cao, DB ít dùng CPU | Client pool/leaked resources | Active/idle/pending, cursor/session lifetime |
| Chỉ một tenant/partition chậm | Hot partition/key/supernode | Key distribution, query plan, limits |
| Errors tăng sau deploy | Schema/client compatibility | Version, query templates, mapping |
| Retries tăng trước khi user errors | Recoverable transient incident | Attempt metrics, topology/network |
| Business conflict tăng, technical errors thấp | Concurrency/domain issue | Version guard, lock contention |
| Unknown outcomes tăng sau network flap | Lost ACK/commit confirmation | Receipt resolution and state machine |

Không đưa tenant IDs làm Prometheus labels chỉ để điều tra hot tenants. Có thể dùng aggregated tenant tiers, sampled traces hoặc internal access-controlled diagnostics.

### 18.5. Cơ chế fail-fast không thay báo lỗi đúng

Circuit breaker có thể từ chối requests khi database đã quá tải. Những rejections thuộc **technical service availability/degraded behavior**, không phải business `INSUFFICIENT_STOCK`. Dùng outcome/failure kind như `TECHNICAL_TRANSIENT/THROTTLED` hoặc `CIRCUIT_OPEN` theo taxonomy; đo số fallback thực hiện thành công. Nếu fallback trả dữ liệu cũ, phải nêu rõ **staleness** và authorization limitations.

### 18.6. Không lấy cache hit ratio làm mục tiêu tuyệt đối

Hit ratio 95% có thể là tốt, nhưng cache entry stale 10 phút cho giá thanh toán có thể không chấp nhận được. Hit ratio 20% có thể vẫn hợp lý cho workload long-tail với cache TTL ngắn. Kết hợp **data freshness, source load, latency và correctness SLO**; đừng tăng TTL chỉ để làm một đường biểu đồ đẹp.

## 19. Structured logging và audit: bằng chứng không đồng nghĩa raw payload

### 19.1. Một sự kiện lỗi nên có các trường ổn định

```json
{
  "time": "2026-11-29T10:30:00Z",
  "service": "orders-api",
  "operation": "transaction",
  "template": "CREATE_ORDER_V1",
  "store": "mongodb",
  "layer": "driver_attempt",
  "outcome": "technical_transient",
  "failureKind": "connectivity",
  "retryAttempt": 2,
  "durationMs": 410,
  "traceId": "trace-reference",
  "operationReference": "redacted-reference"
}
```

Đây là **log format minh họa**. `traceId`/operation references có thể được ghi trong hệ tracing/logging có access controls, retention và sampling phù hợp; không dùng chúng như labels của metrics. `operationReference` có thể là opaque internal reference/hash chứ không cần raw order ID hoặc tenant ID.

### 19.2. Không log connection strings hoặc bound values tùy tiện

Những trường có thể chứa secret/PII:

```text
mongodb://username:password@host/db
redis://:password@host
cassandra contact points with credentials
neo4j bolt URI/user/password
MongoDB filter containing customer email/address
Cypher/CQL query parameters containing personal data
Redis key with raw tenant/user ID
raw exception message including query fragments
```

Sử dụng redaction, query template IDs và server-side structured fields. Khi cần xem raw statement trong sự cố được phê duyệt, phải tuân thủ truy cập giới hạn, sampling, retention và audit; không bật toàn bộ logging driver ở DEBUG vô thời hạn trên production.

### 19.3. Log theo signal nhưng không phát lặp quá mức

Một driver attempt timeout có thể tạo:

- Log ở driver pool/network.
- Log trong repository wrapper.
- Log ở service retry layer.
- Log ở HTTP exception handler.

Nếu mỗi lớp đều `log.error(fullStackTrace)`, một sự cố có thể gây log storm và tăng chi phí. Nên:

- Driver/attempt level: metrics tăng đầy đủ, debug/log sampling.
- Logical terminal failure: structured log với correlation/error class.
- Unknown outcome: durable incident/receipt record và alert rõ.
- Security/PII: redacted log, không full payload.

**Không vì giảm log mà nuốt exceptions hoặc bỏ metric.** Logging volume và outcome correctness là hai vấn đề khác.

### 19.4. Nhiều lần retry cùng một logical command

Một log dễ theo dõi:

```text
operation=CREATE_ORDER logical_ref=redacted
attempt=1 outcome=TIMEOUT retry_decision=SAFE_RETRY
attempt=2 outcome=TRANSIENT_TRANSACTION retry_decision=SAFE_RETRY
attempt=3 outcome=COMMITTED
logical_outcome=SUCCESS
logical_elapsed_ms=1260
```

Trong business ledger, giữ **operation ID thật** theo access-controlled storage để reconcile; trong logs phổ biến có thể dùng internal reference/hash. Không cần đưa ID thật vào mọi metric label để thấy toàn bộ vòng đời.

### 19.5. Auditing khác availability observability

Một bảng audit `OrderStatusChanged` có thể được giữ bền vững cho mục đích pháp lý/nghiệp vụ; nó không thay counter/logs về driver timeouts. Ngược lại, một counter `write_success_total` không chứng minh event audit tồn tại hay user đã được phép sửa Order. Khi cần bằng chứng tính đúng, dùng **transactional outbox/audit log/ledger** có retention và access controls phù hợp.

## 20. Runbook: triệu chứng nào cần phản ứng gì?

### 20.1. Runbook A — Technical write errors tăng

**Triệu chứng:** `TECHNICAL_TRANSIENT` trên `MongoDB transaction`, `Cassandra conditional_write` hoặc `Neo4j insert_create` vượt baseline.

1. Xác minh **logical error rate** và **attempt error rate**, xem retries có che errors hay không.
2. Chia theo store, operation, template, failure kind; loại trừ tăng traffic bình thường.
3. Xem pool active/idle/pending, server CPU/disk, network, replica/leader health.
4. Đối chiếu deploy/config/credential rotation/topology change gần nhất.
5. Tìm retry storm, connection pool exhaustion hoặc hot key/partition.
6. Giới hạn upstream concurrency hoặc bật degrade/circuit breaker theo runbook.
7. **Không** tự hạ write concern/consistency hoặc bỏ transaction để “hạ error rate”.
8. Kiểm tra unknown writes cần reconciliation trước khi retry không idempotent.
9. Sau phục hồi, xác minh correctness, queue backlog, residual unknowns và SLO.

### 20.2. Runbook B — Business conflicts tăng nhưng DB vẫn healthy

**Triệu chứng:** `VERSION_CONFLICT` hoặc Cassandra `[applied]=false` tăng; latency/pool bình thường.

1. Xác định conflict là expected concurrency hay bất thường.
2. Theo dõi revision/operation intent tại source, không dùng raw user ID làm Prometheus tags.
3. Kiểm tra hotspot và số writers cạnh tranh cùng aggregate/partition.
4. Kiểm tra optimistic-lock logic, duplicate subscribers/retries, event ordering.
5. Với idempotent replay, xác minh payload hash cùng operation ID rồi trả receipt.
6. Với true conflicting command, trả domain conflict; không retry vô hạn.
7. Nếu business rules thay đổi sau deploy, đối chiếu validation version và feature flags.
8. Theo dõi tỷ lệ conflict về baseline, đừng chuyển metric thành technical failure để tạo cảnh báo sai.

### 20.3. Runbook C — Redis cache miss tăng bất thường

**Triệu chứng:** Cache hit ratio giảm, MongoDB read load tăng, nhưng Redis connectivity vẫn khỏe.

1. Kiểm tra key format/namespace và tenant encoding có đổi sau deploy không.
2. Kiểm tra TTL, eviction policy, memory pressure, invalidation bursts.
3. Xem workload mới, phân bố long-tail và tỷ lệ keys chưa từng được cache.
4. Tìm cache stampede: nhiều requests đồng thời cùng một missing key.
5. Đánh giá read-through caching/coalescing, bounded concurrency và TTL jitter.
6. Không gọi `GET nil` là Redis outage; theo dõi source latency riêng.
7. Đảm bảo không cache stale price/authorization lâu hơn business policy.

### 20.4. Runbook D — Redis outage bị che bởi fallback

**Triệu chứng:** HTTP requests vẫn thành công nhưng MongoDB QPS và p99 tăng mạnh.

1. Kiểm tra Redis attempt errors, fallback counter, pool/connection timeout.
2. Chặn retry storm Redis; không retry mỗi request hàng chục lần khi cluster không sẵn sàng.
3. Điều chỉnh cache fallback capacity và source admission control.
4. Xem MongoDB có chịu được source load hay không.
5. Phân loại HTTP logical success tách Redis technical failures.
6. Sau recovery, phục hồi cache có kiểm soát; tránh tất cả instances refresh cùng một lúc.

### 20.5. Runbook E — Cassandra LWT contention/timeout

**Triệu chứng:** LWT not-applied tăng, write timeouts hoặc coordinator latency tăng.

1. Tách `wasApplied=false` khỏi actual timeouts/unavailable.
2. Kiểm tra CL, replica health, network và statement idempotence.
3. Xem partition-key distribution, hot tenants và frequency của cùng operation ID.
4. Không coi false return của LWT là failed coordinator.
5. Với write timeout, xem outcome có unknown không; đọc receipt theo consistency policy.
6. Dùng backoff/admission control; không blind retry counter mutations.
7. Nếu schema/query pattern sai, sửa data model thay vì chỉ tăng driver timeout.

### 20.6. Runbook F — Neo4j query rất chậm nhưng gần như không lỗi

**Triệu chứng:** Graph traversal p99 tăng, relationshipsCreated thấp hoặc active transactions kéo dài.

1. Kiểm tra query template và Cypher `PROFILE/EXPLAIN` trong môi trường phù hợp.
2. Tìm supernode, unconstrained path expansion, missing business-key index.
3. Kiểm tra driver pool wait so với server execution time.
4. Giới hạn traversal depth, result count và query timeout.
5. Xem không có anchor node/relationship là domain not-found hay projection lag.
6. Kiểm tra session/transaction cleanup trên cancel/error.
7. Xác minh mutation graph idempotent và source revision mới nhất.

### 20.7. Runbook G — Unknown commit result

**Triệu chứng:** Order/Payment command timeout sau khi gửi write, không có ACK commit rõ ràng.

1. Ghi durable `UNKNOWN` cho operation ID và tạo resolution task.
2. Không gửi lại command với **operation ID mới**.
3. Truy vấn authoritative receipt/unique business key theo consistency thích hợp.
4. Xác minh payload hash và expected revision.
5. Nếu committed, trả receipt cũ và đánh dấu `CONFIRMED_COMMITTED`.
6. Nếu chắc chắn không áp dụng, retry/compensate theo business policy.
7. Nếu không thể kết luận, giữ `STILL_UNKNOWN` và escalate theo deadline.
8. Đếm detection/resolution transitions, unknown pending và oldest age.
9. Chỉ xử lý thủ công khi có audit/evidence; không suy diễn từ client timeout.

### 20.8. Runbook H — CDC/batch partial failures

**Triệu chứng:** Bulk response tổng thể OK nhưng một số items không được apply, hoặc CDC lag tăng.

1. Kiểm tra **per-item outcomes**, không chỉ request-level response.
2. Phân loại schema error, transient throttling, conflict, duplicate và stale revision.
3. Chỉ checkpoint/ack events đã confirmed apply hoặc được ghi bền vững vào DLQ theo policy.
4. Không advance source offset vượt event chưa hoàn tất khi xử lý song song.
5. Đo oldest pending, DLQ age, source history retention, sink errors và retry queue.
6. Nếu token expired/log trimmed, ghi continuity gap rồi rebuild/reconcile.
7. Kiểm thử delete tombstone, out-of-order events và resume sau crash.

### 20.9. Runbook I — Permission và schema errors sau deploy

**Triệu chứng:** Các technical permanent failures tăng đột biến ngay sau rollout.

1. Xác định driver/server version, auth role, schema mappings/index constraints.
2. Kiểm tra query template IDs vừa thay.
3. Nếu quyền không đủ, sửa ACL/RBAC theo least privilege, không cấp admin vô điều kiện.
4. Với mapping/schema incompatibility, rollback hoặc migrate có kiểm soát.
5. Tránh auto-retry các requests có cùng malformed payload/unsupported command.
6. Nếu dữ liệu đã partially written, chạy reconciliation; không chỉ fix exception.
7. Bổ sung integration regression test để chặn tái diễn.

### 20.10. Runbook J — Dashboard xanh nhưng khách hàng phàn nàn

**Triệu chứng:** HTTP 200 và no exceptions, nhưng người dùng thấy đơn hàng/số dư/trạng thái sai.

1. So sánh authoritative source state/receipt với read model/cache.
2. Kiểm tra logical outcome được ghi sau commit hay trước commit.
3. Tìm `onErrorResume(Mono.empty())`, swallowed errors, fallback stale data.
4. Xem projection lag, DLQ, outbox pending và reconciliation mismatches.
5. Kiểm tra duplicate/reordered events, revision guards, tombstone retention.
6. Xác minh permission/visibility có bị đánh giá từ stale graph/cache không.
7. Chạy focused end-to-end assertion về business invariants, không chỉ HTTP status.

**Tất cả runbook đều cần xác nhận blast radius, thông báo stakeholders và lưu bằng chứng theo chính sách.** Metric chỉ dẫn hướng điều tra; nó không thay transaction logs/authoritative source khi quyết định sửa dữ liệu.

## 21. Kế hoạch kiểm thử instrumentation và classification

### 21.1. Test matrix theo store

| Store/operation | Fault/condition | Logical outcome kỳ vọng | Attempt outcome/kỹ thuật |
|---|---|---|---|
| MongoDB findById | Không có document | BUSINESS_NOT_FOUND | Driver success |
| MongoDB optional lookup | Không có document | EXPECTED_ABSENT | Driver success |
| MongoDB create | Duplicate operation ID và same payload | IDEMPOTENT_DUPLICATE | Duplicate key response |
| MongoDB create | Duplicate unique email với user khác | BUSINESS_REJECTED | Duplicate key response |
| MongoDB update | `matchedCount=0` vì stale revision | VERSION_CONFLICT | Driver success |
| MongoDB update | `modifiedCount=0` nhưng value đã bằng current | SUCCESS/no-op | Driver success |
| MongoDB transaction | Transient transaction error rồi commit | SUCCESS | Một failed, một successful attempt |
| MongoDB commit | Lost ACK sau commit | UNKNOWN_OUTCOME rồi resolve | Commit unknown |
| Redis GET | Key không tồn tại | EXPECTED_ABSENT | Driver success |
| Redis GET | Connection timeout, Mongo fallback success | SUCCESS ở API; Redis technical error | Timeout |
| Redis SET NX | false vì lease đang giữ | BUSINESS_REJECTED/contended | Driver success |
| Redis DEL | 0 khi invalidate cache | SUCCESS idempotent | Driver success |
| Redis script | WRONGTYPE/invalid script | TECHNICAL_PERMANENT | Command error |
| Cassandra SELECT | Zero row | BUSINESS_NOT_FOUND hoặc expected | Driver success |
| Cassandra LWT | `wasApplied=false` | VERSION_CONFLICT / duplicate | Driver success |
| Cassandra INSERT | Write timeout sau send | UNKNOWN_OUTCOME | Timeout |
| Cassandra query | Unavailable replicas | TECHNICAL_TRANSIENT | Unavailable |
| Neo4j MATCH | Zero node | BUSINESS_NOT_FOUND hoặc lag | Driver success |
| Neo4j MERGE | Edge đã tồn tại, no new relationship | IDEMPOTENT_DUPLICATE/SUCCESS | Driver success |
| Neo4j transaction | Transient error + safe retry | SUCCESS | Multiple attempts |
| Neo4j constraint | True uniqueness violation | BUSINESS_REJECTED | Constraint exception |
| CDC consumer | Duplicate event đã apply | IDEMPOTENT_DUPLICATE | Sink may be no-op |
| CDC consumer | Lost history/expired token | TECHNICAL_PERMANENT + continuity gap | Source read error |

**Không có một mapping duy nhất** cho mọi app. Test phải ghi rõ business contract để phân biệt `BUSINESS_NOT_FOUND` với `EXPECTED_ABSENT` và `VERSION_CONFLICT` với duplicate replay.

### 21.2. Assert metric delta thay vì chỉ response

Một test instrumenter đơn giản:

```java
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.assertEquals;

class OutcomeMetricTest {
    @Test
    void recordsBusinessNotFoundSeparately() {
        var registry = new SimpleMeterRegistry();
        var metrics = new NoSqlOperationMetrics(registry);

        metrics.record(
            StoreKind.MONGODB,
            OperationKind.POINT_READ,
            "ORDER_BY_ID_V2",
            OperationAssessment.notFound(),
            1_000_000L);

        var counter = registry.find("nosql.logical.operations")
            .tags("store", "mongodb",
                  "operation", "point_read",
                  "template", "ORDER_BY_ID_V2",
                  "outcome", "business_not_found",
                  "failure_kind", "none")
            .counter();

        org.junit.jupiter.api.Assertions.assertNotNull(counter);
        assertEquals(1.0, counter.count());
    }
}
```

Ví dụ này kiểm tra Micrometer mapping cho một outcome, **không chứng minh MongoDB thật trả not-found**. Cần integration test repository/driver kết hợp classifier để bảo đảm classification được gọi trong đúng trường hợp.

### 21.3. Test retry amplification

Tạo một fake driver operation có:

```text
attempt 1 -> transient exception
attempt 2 -> transient exception
attempt 3 -> success
```

Assert:

- `driver_attempts_total` tăng 3.
- `driver_attempt_failed_total` tăng 2.
- `logical_operations_total{outcome=success}` tăng 1.
- `logical_operations_total{outcome=technical_transient}` không tăng.
- Logical duration bao gồm backoff của cả chuỗi.
- Trace/log có correlation giữa attempts mà metrics không có high-cardinality labels.

### 21.4. Test unknown outcome sau commit

Trong test integration/chaos có kiểm soát:

1. Gửi write với operation ID ổn định.
2. Cho server commit nhưng làm client mất commit ACK.
3. Xác minh classifier không ghi `FAILED_NOT_APPLIED`.
4. Lưu `UNKNOWN_OUTCOME`/resolution task.
5. Đọc authoritative receipt và xác nhận committed.
6. Đảm bảo Order không tạo bản thứ hai.
7. Đếm một unknown detected, một resolution confirmed committed, pending về 0.

Không giả lập bằng một `throw new TimeoutException()` trước khi gửi request rồi tuyên bố đã kiểm tra actual commit uncertainty. Test thật cần network fault injection hoặc fixture mô phỏng đúng **điểm mất ACK sau commit**.

### 21.5. Test cache miss vs unavailable

Case A:

```text
Redis GET -> nil
MongoDB read -> success
cache_miss += 1
redis_technical_failure += 0
logical_read_success += 1
```

Case B:

```text
Redis GET -> connection refused
MongoDB read -> success
cache_miss += 0
redis_technical_failure += 1
fallback_read += 1
logical_read_success += 1
```

Nếu hai cases tạo metric giống nhau, instrumenter đang làm mất tín hiệu vận hành.

### 21.6. Test LWT and MERGE semantics

Với Cassandra:

- INSERT LWT applied=true → business write success.
- INSERT LWT applied=false và same idempotency payload → replay/duplicate.
- INSERT LWT applied=false, revision/payload khác → business conflict.
- Write timeout không đọc được receipt → unknown.

Với Neo4j:

- `MERGE` existing relationship, domain invariant đã đạt → idempotent success.
- Missing anchor node làm query không tạo relationship → not-found/dependency lag theo business.
- Unique constraint mismatch → domain rejection hoặc integrity incident.
- Leader failover/managed transaction retry được ghi attempt nhưng logical outcome không double-count.

### 21.7. Test metric cardinality

Sinh 10.000 requests với 10.000 order IDs nhưng cùng:

```text
store=mongodb
operation=point_read
template=ORDER_BY_ID_V2
outcome=success
failure_kind=none
```

Số distinct labelsets cho metric đó **không được tăng theo số Order IDs**. Kiểm tra registry meter count và metrics endpoint; thay IDs/tenant names trong requests không làm tăng số time series ngoài các enum/known templates.

### 21.8. Test metrics không chứa secrets/PII

Gửi request có token/auth header, email, Redis key với user ID. Assert:

1. Metrics labels không chứa raw ID/query/URI/secret.
2. Structured logs redacted sensitive parameters.
3. Trace attributes đã được sanitize theo policy.
4. Error response không chứa full driver stack trace hoặc sensitive query.
5. Security audit vẫn có đủ incident correlation mà không ghi payload không cần thiết.

### 21.9. Test cancellation và timeout trong reactive flow

Dùng `StepVerifier`/reactor-test để kiểm tra cancellation/timeout, nhưng cần phân biệt:

- `CANCELLED` đã được ghi.
- Resource cleanup sau cancel được thực hiện.
- Database write phía server có thể vẫn commit, nên pending resolution được tạo nếu cần.
- Không ghi một lần `SUCCESS` và một lần `CANCELLED` cho cùng subscription vì race.
- Long-lived Flux consumer có event-level metrics, không chỉ stream-level completion.

Nếu cancellation và onError cùng cạnh tranh, dùng terminal signal semantics/synchronization rõ và test deterministic; không đoán outcome từ thứ tự log đến.

### 21.10. Kiểm thử trên topology thật

Mock-only tests không chứng minh:

- MongoDB replica set transaction commit/rollback labels.
- Redis cluster timeout/ACL/lease semantics.
- Cassandra consistency/LWT và replica unavailable.
- Neo4j transaction/constraint/leader failover behavior.

Dùng integration environments phù hợp version, feature flags, auth và topology; ghi coverage gaps nếu test lab không có mô hình tương ứng. Không chạy fault injection phá hủy trên production ngoài quy trình được phê duyệt.

## 22. Những phản mẫu làm sai số liệu vận hành

### 22.1. Phản mẫu ở lớp outcome

| Nhận định/cách làm sai | Hậu quả | Cách sửa |
|---|---|---|
| “Không có exception tức là đã thành công nghiệp vụ” | Cassandra LWT false, Mongo matched=0, Neo4j no anchor bị bỏ qua | Interpret typed results theo contract |
| “Mọi exception đều là system outage” | Duplicate key/domain conflict làm technical error rate tăng sai | Context-aware classification |
| “Mọi HTTP 404 là database failure” | Optional not-found/cache miss thành paging nhiễu | Tách API/domain/DB outcomes |
| “Redis GET null là timeout” | Cache miss ratio bị lẫn vào availability | Cache hit/miss riêng |
| “DEL 0 chắc chắn thất bại” | Idempotent invalidation bị báo lỗi | Xác định delete contract |
| “Mongo modifiedCount=0 phải retry” | No-op hợp lệ bị nhân side effects | Dùng matchedCount/version/business intent |
| “Mongo E11000 lúc nào cũng success” | Unique email conflict/bug bị che | Resolve bằng unique constraint + receipt |
| “Cassandra wasApplied=false nghĩa cluster lỗi” | LWT contention báo outage sai | Business precondition classification |
| “Neo4j MERGE không tạo edge nghĩa error” | Replay hợp lệ bị báo lỗi | Check invariant/anchor/summary |
| “Timeout chắc chắn write chưa tới DB” | Retry gây duplicate write/payment | UNKNOWN_OUTCOME + idempotency |
| “Retryable exception nghĩa replay mọi code an toàn” | External side effects trùng | Retry unit theo idempotency/driver contract |
| “Transaction callback đã trả item nghĩa commit xong” | Commit failure bị ghi success | Instrument sau transaction terminal |
| “Một Java @Transactional commit cả bốn kho” | Partial multi-store states bị nhầm rollback | Outbox/saga + per-sink outcomes |

### 22.2. Phản mẫu ở lớp metrics

| Nhận định/cách làm sai | Hậu quả | Cách sửa |
|---|---|---|
| “Chỉ đo số exception ở driver” | Không thấy business conflict và source-sink drift | Domain condition metrics + correctness |
| “Chỉ đo HTTP 500” | Retries/fallback che hạ tầng lỗi | Attempt metrics |
| “Mỗi attempt tính thành một user request” | Error budget sai | Logical vs attempt metrics |
| “Một batch HTTP OK nghĩa mọi items OK” | Mất partial errors | Per-item outcome metrics |
| “Đếm cả business reject vào DB availability failure” | SLO kỹ thuật bị nhiễu | Separate SLI |
| “Không cần unknown category, cứ fail hoặc success” | Che lost ACK/commit uncertainty | UNKNOWN_OUTCOME + resolution |
| “Trace ID làm metric label để tiện tìm” | Cardinality/PII bùng nổ | Metrics aggregate, trace/log correlation |
| “Redis key/tenant ID là label hợp lệ” | High-cardinality series + privacy | Stable template/tenant tier |
| “Average p95 từ 10 pods là cluster p95” | Quantile sai | Histogram bucket aggregation |
| “Tăng timeout là giảm lỗi” | Che pool saturation, latency và unknown | Root cause + bounded retries |
| “Percentile tính trên cả read và transaction” | Không phản ánh operation type | Per-operation histograms |
| “Counter có thể giảm khi unknown được resolve” | Sai counter semantics | Transition counters + pending gauge |
| “Đếm success hai lần khi resolve unknown” | Double count logical commands | Distinct initial/final/transition metrics |
| “Business ID trong exception message dùng làm label” | Leaks/cost và label churn | Enum error kind, scrub logs |
| “Không có dữ liệu ở stream một phút là outage” | False positive khi nguồn idle | Check source change rate/progress |

### 22.3. Phản mẫu trong Reactor và retry

| Phản mẫu | Hậu quả | Sửa |
|---|---|---|
| `doOnNext(recordSuccess)` trước transaction commit | Đếm business success quá sớm | Observe transactional Publisher terminal |
| `onErrorResume(Mono.empty())` trước attempt metrics | Redis outage bị coi miss | Instrument error trước fallback |
| `retryWhen` bọc cả instrumenter logical | Một command có nhiều logical counts | Observe ngoài retry boundary |
| `subscribe()` thủ công trong service | Side effect ngoài transaction, khó đo | Compose Publisher |
| `doFinally` tự subscribe cleanup async | Lỗi cleanup/termination nằm ngoài flow | `usingWhen` hoặc transaction manager |
| `Mono.just(blockingCall())` trên WebFlux | Blocking trước subscription, event loop starvation | True reactive hoặc fromCallable/boundedElastic |
| `Flux.collectList()` cho stream khổng lồ | OOM dù Flux non-blocking | Bounded paging/stream |
| `flatMap(64)` + checkpoint mỗi completion | Bỏ events chậm sau crash | Contiguous checkpoint |
| `Mono.when` cho writes nhiều kho và coi atomic | Partial writes | Source transaction + outbox/saga |
| Đóng client/driver per request | Pool churn/connection failures | Singleton client lifecycle |

### 22.4. Phản mẫu ở lớp phản ứng sự cố

| Phản ứng sai | Rủi ro | Phản ứng đúng |
|---|---|---|
| Hạ Cassandra CL để metric xanh | Mất consistency contract | Phân tích availability vs correctness |
| Nâng pool size vô hạn | DB contention tăng | Đo pool wait/active, giảm concurrency/query duration |
| Bật retry vô hạn với E11000 | Vô ích, tăng tải | Domain resolution |
| Bỏ index/tenant filter cho query chạy | Rò dữ liệu và scan toàn bảng | Giữ authorization; tối ưu query |
| Xóa Redis PEL/CDC token để hết lag | Mất event continuity | Rebuild/reconcile với bằng chứng |
| Xem fallback cache là healthy Redis | Outage bị che, MongoDB overload | Redis attempt errors + fallback |
| Disable logging/metrics mọi nơi khi lỗi | Mất bằng chứng | Bounded sampling + critical counters/ledger |
| Dùng metric làm nguồn sửa payments | Không có exact commit facts | Authoritative receipt/ledger |

## 23. Bài tập thực hành

### Bài tập 1 — Thiết kế taxonomy theo operation

Một Order service chạy:

```text
MongoDB: find/order insert/transaction
Redis: GET, SET NX, DEL
Cassandra: LWT insert receipt, audit write
Neo4j: MATCH and MERGE relationship
```

1. Liệt kê ít nhất 10 operation names không chứa raw IDs.
2. Chọn outcomes cho mỗi operation: success, expected absence, business rejection, version conflict, technical failure, unknown.
3. Chỉ ra loại event nào là driver response không có exception.
4. Định nghĩa một logical operation và một driver attempt.
5. Thêm policy cho “duplicate key cùng operation ID nhưng payload khác”.
6. Chọn các metric dimensions có cardinality giới hạn.
7. Viết bảng mapping driver code/result → low-level error → final domain outcome.

**Đầu ra:** taxonomy document, bảng mapping và test cases cho các trường hợp nhập nhằng.

### Bài tập 2 — Tính error rates đúng mẫu số

Cho dữ liệu:

```text
5 phút:
  2.000 logical operations
  1.700 successful
    200 business rejected
     50 expected absent
     30 terminal technical failures
     20 unknown outcomes

  2.500 driver attempts
    160 technical failed attempts
```

1. Tính logical technical failure rate.
2. Tính unknown-outcome rate.
3. Tính driver attempt technical failure rate.
4. Giải thích vì sao không cộng 200 business rejects vào datastore outage rate.
5. Nếu 20 unknown được resolve committed sau 30 phút, metric nào tăng, metric nào giảm?
6. Nếu transactions luôn thực hiện ba driver subcommands, attempt/logical ratio có còn là pure retry amplification?
7. Viết SLI contract rõ tử số/mẫu số và loại trừ.

### Bài tập 3 — MongoDB duplicate key và idempotency

Một Order command có `operationId=op-9`:

1. Gửi `insertOne` và ghi Order/receipt.
2. Gửi lại cùng operationId và payload, gặp Mongo duplicate key.
3. Resolve receipt, trả lại kết quả cũ, classify `IDEMPOTENT_DUPLICATE`.
4. Gửi cùng operationId nhưng payload khác, classify business conflict.
5. Gửi insert tạo duplicate unique email, phân biệt với replay ID.
6. Dùng metrics chứng minh technical error rate không tăng từ duplicate có chủ đích.
7. Khi receipt lookup timeout, classify unknown/technical theo bằng chứng, không tự success.
8. Viết integration test chạy trên MongoDB có unique indexes phù hợp.

### Bài tập 4 — MongoDB matched/modified counts

Tài liệu:

```json
{
  "tenantId": "t-7",
  "orderId": "o-42",
  "status": "CREATED",
  "revision": 10
}
```

1. Viết conditional update với `revision=10`.
2. Gửi lại update bằng revision 10 sau khi revision đã là 11.
3. Giải thích `matchedCount=0` khác timeout thế nào.
4. Chạy SET không đổi value và kiểm tra matched vs modified.
5. Khi `matchedCount=0`, phân biệt not-found và conflict bằng domain check hợp lệ.
6. Thiết kế metrics không coi `modifiedCount=0` tự động là technical error.

### Bài tập 5 — MongoDB transaction retry và lost ACK

1. Xây transaction Order + Outbox trong MongoDB topology hỗ trợ.
2. Inject transient transaction error làm transaction cần retry.
3. Ghi driver attempts/retries và logical outcome.
4. Inject commit acknowledgement loss sau khi transaction thực sự commit.
5. Không gửi lại với operationId mới.
6. Resolve bằng receipt/source, ghi unknown detected và confirmed committed.
7. Assert chỉ có một logical Order và một outbox event.
8. Giải thích vì sao `doOnNext(recordSuccess)` có thể đo sai nếu đặt trước commit.

### Bài tập 6 — Redis cache miss và lỗi kết nối

Với `Product p-42`:

1. GET Redis trả nil, fallback MongoDB success.
2. GET Redis connection timeout, fallback MongoDB success.
3. So metrics trong hai trường hợp: `cache_miss`, `redis_attempt_technical_failure`, `fallback_count`, `logical_success`.
4. Nếu MongoDB cũng timeout, logical outcome là gì?
5. Thiết kế alert Redis outage nhưng không page với một cache miss đơn lẻ.
6. Thử TTL expiration/eviction và giải thích vì sao hit ratio không phải availability rate.
7. Không cache giá checkout từ stale read model nếu policy đòi authoritative price.

### Bài tập 7 — Redis SET NX và DEL

1. SET NX với lease key chưa tồn tại, nhận success.
2. SET NX khi key đã tồn tại, nhận false.
3. Phân biệt false của conditional command với Redis exception.
4. DEL một cache key đã xóa từ trước trả 0; xác định idempotent success.
5. DELETE một resource nghiệp vụ bắt buộc tồn tại cần outcome khác hay không?
6. Test timeout ngay sau Redis đã thực hiện SET NX; kết quả có chắc là false/success không?
7. Dùng token/lease/fencing và metric duplicate processing nếu có worker cũ hoạt động sau TTL.

### Bài tập 8 — Cassandra LWT và consistency

1. Tạo bảng receipt có conditional insert `IF NOT EXISTS`.
2. Thực hiện lần đầu, `wasApplied=true`.
3. Thực hiện lại cùng operation ID, `wasApplied=false`.
4. Với payload khớp, classify duplicate; với payload khác, classify conflict.
5. Inject write timeout/replica unavailable ở các consistency policies.
6. Xác định trường hợp unknown write outcome cần đọc receipt theo nguồn có thẩm quyền.
7. So attempts/error rate với business rejected rate.
8. Không hạ CL chỉ vì metric timeout tăng mà chưa phân tích business consistency.

### Bài tập 9 — Neo4j MERGE và query latency

1. Tạo constraints/indexes trên User/Order business IDs.
2. Chạy `MERGE` một relationship mới.
3. Chạy lại cùng logical event, `MERGE` có thể không tạo relationship mới.
4. Assert final graph invariant, không chỉ `relationshipsCreated>0`.
5. Khi anchor node không tồn tại, classify not-found hoặc projection lag theo contract.
6. Inject transient error có managed transaction retry; đo attempts riêng.
7. Profile một traversal trên supernode, xem p99 và pool wait.
8. Viết alert chậm query ngay cả khi không có exception.

### Bài tập 10 — Batch write có partial failures

Cho 500 documents:

```text
450 committed
20 duplicate idempotent
20 domain conflicts
10 technical failures
```

1. Định nghĩa batch-level outcome.
2. Đo item-level outcomes mà không gọi 500 items là 500 HTTP requests.
3. Tính item technical failure rate và business conflict rate.
4. Chỉ retry 10 items kỹ thuật với stable IDs/payload/revisions.
5. Khi response toàn batch bị mất, xử lý unknown outcome thế nào?
6. Viết test partial item statuses, timeout và duplicate replay.
7. Nếu 10 items vào DLQ, batch được đánh giá hoàn tất hay chưa theo contract?

### Bài tập 11 — Dashboard PromQL cho hai tầng

Giả sử metrics:

```text
nosql_logical_operations_total
nosql_driver_attempts_total
nosql_logical_duration_seconds_bucket
nosql_cache_events_total
nosql_unknown_pending
```

1. Viết throughput theo store/operation.
2. Viết logical technical error rate.
3. Viết unknown outcome events trong 10 phút.
4. Viết business conflict rate.
5. Viết p95 latency bằng histogram_quantile.
6. Viết cache hit ratio loại technical errors khỏi denominator.
7. Viết một alert có minimum traffic/dual windows thích hợp.
8. Phân tích vì sao average p95 các pods không đúng.

### Bài tập 12 — Cardinality và PII

Một nhóm đề xuất labels:

```text
tenantId, orderId, userId, redisKey, rawQuery, errorMessage
```

1. Tính số series ước tính nếu có 100.000 order IDs và 20.000 users.
2. Xác định PII/secrets có thể lọt vào monitoring backend.
3. Viết lại thành store, operation, template, outcome, failureKind.
4. Dùng tracing/logging có redaction để drill-down.
5. Test 10.000 requests với 10.000 IDs nhưng stable meter count.
6. Tạo policy metric schema review trước khi thêm nhãn mới.

### Bài tập 13 — Reactive instrumentation

1. Viết `Mono.defer` + logical observer dùng `doOnSuccess/doOnError/doOnCancel/doFinally`.
2. Chọn empty outcome đúng với `Mono<Void>` và optional lookup.
3. Đặt retry policy **bên trong** logical observer nhưng instrument attempts riêng.
4. Test hai failed attempts rồi success: logical count chỉ +1.
5. Test Mono được subscribe hai lần với cùng operation ID và dedup receipt.
6. Test cancel sau gửi write, không ghi success khi chưa có confirmation.
7. Test transaction callback đã emit item nhưng commit fail.
8. Kiểm tra cleanup và metric side effects không che exception gốc.

### Bài tập 14 — Incident: dashboard xanh nhưng Order mất

Một hệ báo:

```text
HTTP success rate = 99.99%
MongoDB Order created
Outbox pending increased
Neo4j graph missing 12% of newest Orders
Redis cache returns old status for 4 minutes
```

1. Giải thích vì sao HTTP success không chứng minh data correctness.
2. Định nghĩa projection lag/missing-entity metrics.
3. Xác định source-of-truth cho Order state.
4. Kiểm tra outbox relay, DLQ, CDC checkpoint, retry và tombstone.
5. Thiết kế reconciliation để sửa projections.
6. Định nghĩa data correctness SLO tách request availability.
7. Tạo runbook và severity phù hợp nếu authorization dùng stale graph.

### Bài tập 15 — Sự cố do retry storm

Một Redis cluster tăng p99 và các services tự retry 5 lần trong vòng 500 ms:

1. Đo attempt errors, retries, logical errors, pool pending, server load.
2. Vẽ feedback loop dẫn đến retry amplification.
3. Đề xuất backoff+jitter, retry budget, admission control và circuit breaker.
4. Với GET cache, cho phép fallback ra sao?
5. Với INCR counter, vì sao retry sau timeout không an toàn?
6. Xây alert phát hiện retries tăng **trước** khi user-facing errors vượt ngưỡng.
7. Đánh giá false positives khi traffic thấp.

### Bài tập 16 — Thiết kế SLO theo contract

Ba operations:

```text
GET optional Product metadata
CREATE Order with transactional outbox
PAYMENT capture with external provider
```

1. Định nghĩa eligible logical requests cho từng operation.
2. Định nghĩa good/bad outcomes, business rejection và unknown.
3. Chọn technical availability SLI.
4. Chọn correctness/business completion SLI.
5. Quyết định có page một unknown payment commit hay không, theo deadline nào.
6. Chọn multi-window burn rates phù hợp với criticality.
7. Viết ownership/runbook và bước reconciliation.

### Bài tập 17 — Kiểm thử regression sau refactor

PR mới chuyển:

```java
return redis.get(key).onErrorResume(e -> Mono.empty());
```

thành:

```java
return redis.get(key)
    .doOnError(e -> metrics.recordRedisError(e))
    .onErrorResume(e -> fallbackFromMongo());
```

1. Chứng minh metric Redis technical failure không còn bị che.
2. Xác định fallback chỉ nên chạy với loại errors nào.
3. Tránh `doOnError` ghi trùng khi retry/re-subscribe.
4. Test MongoDB fallback cũng timeout.
5. Không đếm cache miss cho Redis exception.
6. Kiểm tra data freshness/authorization ở source fallback.
7. Test circuit breaker khi Redis unavailable kéo dài.

## 24. Câu hỏi tự kiểm tra

1. Vì sao `database error rate` tổng hợp không đủ để vận hành hệ Java đa kho?
2. Phân biệt **logical operation** với **driver attempt** theo một lệnh tạo Order có retry.
3. Khi 1 logical command có ba attempts rồi success, số logical errors và attempt errors nên là bao nhiêu?
4. `EXPECTED_ABSENT` khác `BUSINESS_NOT_FOUND` ở business contract thế nào?
5. Redis `GET` trả nil có phải Redis unavailable không?
6. MongoDB `matchedCount=0` có phải network error không?
7. MongoDB `modifiedCount=0` nhưng `matchedCount=1` có thể là success không?
8. Cassandra LWT `wasApplied=false` có nghĩa là timeout không?
9. Neo4j `MERGE` không tạo relationship mới có thể là kết quả hợp lệ trong trường hợp nào?
10. Một duplicate key error ở MongoDB có thể là replay thành công, domain conflict hoặc bug như thế nào?
11. Tại sao không phân loại error dựa riêng vào exception message chứa chữ `duplicate`?
12. Technical transient và technical permanent khác nhau ở chiến lược retry nào?
13. Vì sao một timeout sau khi gửi write không chứng minh write chưa được áp dụng?
14. `UNKNOWN_OUTCOME` nên được lưu và đối chiếu thế nào?
15. Tại sao không được tính success khi commit ACK chưa chắc chắn?
16. Khi unknown được resolve thành committed, nên cập nhật counters/gauges ra sao để không đếm đôi?
17. MongoDB `TransientTransactionError` và `UnknownTransactionCommitResult` cần xử lý khác nhau thế nào?
18. Vì sao callback trong retryable transaction không nên gửi email hoặc tăng Redis counter tùy tiện?
19. Redis SET NX false có khác Redis technical error không?
20. Redis DEL trả 0 có là failure khi invalidate cache best-effort không?
21. Redis ACL error và WRONGTYPE có nên retry giống connectivity timeout không?
22. Cache hit ratio có nên tính Redis errors thành cache misses không?
23. Tại sao fallback MongoDB có thể che một Redis outage khỏi HTTP 500 dashboard?
24. Điều gì xảy ra khi fallback chuyển quá nhiều QPS sang authoritative source?
25. Cassandra ReadTimeout/WriteTimeout/Unavailable khác nhau về outcome certainty như thế nào?
26. Tại sao hạ consistency level để giảm timeout có thể làm correctness tệ hơn?
27. Một CQL batch có tự bảo đảm distributed transaction MongoDB+Redis+Neo4j không?
28. Neo4j constraint violation có luôn là technical permanent failure không?
29. Tại sao graph projection không có edge chưa chứng minh Order authoritative chưa tồn tại?
30. Một graph traversal không ném exception nhưng p99 cao có cần alert không?
31. Làm sao đo driver pool wait khác server execution latency?
32. Một `Mono<T>` được tạo nhưng chưa subscribe đã được tính logical operation chưa?
33. Khi một `Mono` cold được subscribe hai lần, metrics và idempotency có rủi ro gì?
34. Vì sao `doOnNext(recordSuccess)` trước transaction commit có thể sai?
35. `doFinally` xử lý cancellation khác `doOnSuccess` ra sao?
36. `Mono<Void>` hoàn tất rỗng có phải business not-found không?
37. Một `Flux` Change Stream tail vô hạn có nên đo “toàn stream thành công” không?
38. Tại sao cần event-level apply/ack metrics cho CDC?
39. Một Bulk response HTTP OK có thể chứa item failures không?
40. Khi batch 1.000 records có một item failed, đo request-level và item-level như thế nào?
41. Vì sao retries có thể làm attempt error rate lớn dù logical error rate thấp?
42. Khi tính attempt/logical ratio, vì sao một transaction có nhiều subcommands cần được xử lý riêng?
43. Những nhãn metric nào tạo cardinality cao hoặc rò PII?
44. Tại sao query template ID thường an toàn hơn raw query string làm label?
45. Counter, gauge và histogram khác nhau thế nào?
46. Vì sao không thể cộng p95 của nhiều pods bằng cách lấy trung bình?
47. Tại sao histogram buckets phải có schema/đơn vị phù hợp khi gộp?
48. Tỷ lệ technical failure theo logical operations có tử số và mẫu số là gì?
49. Unknown outcomes nên được tính vào SLI availability như thế nào nếu API hứa confirmed result trong ba giây?
50. Business rejection hợp lệ có thể vẫn làm business completion rate xấu đi như thế nào?
51. Vì sao một SLO cho cache read khác SLO cho payment commit?
52. Khi traffic rất thấp, alert chỉ dựa tỷ lệ lỗi có thể nhiễu thế nào?
53. Khi nào một unknown payment command cần alert ngay dù chỉ một event?
54. Retry storm có thể làm pool/database quá tải theo vòng lặp nào?
55. Làm sao phân biệt một MongoDB missing index với client pool leak?
56. Khi Cassandra LWT conflicts tăng nhưng availability vẫn tốt, cần điều tra gì?
57. Nếu Redis cache miss tăng, vì sao không tăng TTL vô hạn để cải thiện dashboard?
58. Khi graph data sai nhưng HTTP 200 cao, metrics correctness nào giúp phát hiện?
59. Vì sao source revision lag không tự tương đương time lag?
60. Một CDC checkpoint đã tiến nhưng sink chưa commit là loại lỗi nào?
61. Tại sao raw event payload/log/trace attributes có thể gây rò thông tin?
62. Metrics labels có nên chứa `operationId` để correlate retries không?
63. Tracing sampling có thể khiến một rare unknown commit không có trace đầy đủ như thế nào?
64. Khi lỗi technical transient được retry thành công, nên ghi nhận attempt và logical outcomes ra sao?
65. Một `@Transactional` trên một datastore có bảo đảm atomicity xuyên MongoDB, Redis, Cassandra và Neo4j không?
66. Nếu một operation đã committed nhưng Kafka/Neo4j projection chưa cập nhật, logical source outcome có cần đảo thành failed không?
67. Tại sao `ERROR_UNKNOWN` không nên tự chuyển thành `FAILED_NOT_APPLIED` chỉ từ client timeout?
68. Khi auth/policy service unavailable, có nên chạy query không có tenant guard để tránh timeout không?
69. Unit tests với fake repository có chứng minh server transaction labels và LWT behavior không?
70. Những bằng chứng gì cần có trước khi tuyên bố incident đã phục hồi hoàn toàn?

## 25. Checklist triển khai và kết luận

### 25.1. Quy trình thiết kế một hệ đo lỗi có thể tin cậy

```mermaid
flowchart TD
    A[Define business operation contract] --> B[Map driver result and exceptions]
    B --> C[Classify domain vs technical vs unknown]
    C --> D[Separate logical operation and attempt]
    D --> E[Choose metrics + controlled tags]
    E --> F[Instrument after correct commit boundary]
    F --> G[Add tracing/log redaction]
    G --> H[Define SLI/SLO and alerts]
    H --> I[Run fault injection and integration tests]
    I --> J[Publish dashboards and runbooks]
    J --> K[Reconcile correctness after incidents]
```

### 25.2. Checklist taxonomy và semantics

| Câu hỏi | Bằng chứng cần có |
|---|---|
| Logical command được định nghĩa ở đâu? | Business operation contract/operation ID |
| Retry attempts được đo riêng? | Driver attempt counter và test retries |
| Khi không có dữ liệu có phải lỗi không? | `EXPECTED_ABSENT` vs `BUSINESS_NOT_FOUND` per operation |
| Conditions như LWT false/matchedCount 0 có được phân loại đúng? | Integration tests từng datastore |
| Duplicate ID có được đối chiếu payload/receipt? | Idempotency key unique + conflict tests |
| Unknown commit có state machine/resolution? | Durable ledger, resolution metrics |
| Lỗi transient có retry policy an toàn không? | Retryability + idempotency review |
| Business rejected được đo riêng? | Business condition counters/dashboards |
| Technical permanent có bị retry vô hạn? | Error taxonomy và retry filter tests |
| Connection/schema/permission errors có mapping rõ? | Typed adapter classifier |
| Domain state và HTTP status có bị đánh đồng? | API-to-operation outcome contract |

### 25.3. Checklist instrumentation

| Câu hỏi | Bằng chứng |
|---|---|
| Logical metric chỉ được ghi một lần khi terminal? | Observer unit test/attempt count |
| Success được ghi **sau commit confirmation**? | Transaction integration tests |
| Mono.empty dùng outcome đúng contract? | Reactive observer tests |
| Cancellation được quan sát mà không tự coi rollback? | Cancellation/unknown resolution tests |
| Driver auto-metrics có bị double count? | Meter inventory và instrumentation review |
| Latency timer dùng monotonic clock? | `System.nanoTime` hoặc Micrometer Timer |
| Retry latency được tính ở logical duration? | Backoff/fault-injection test |
| Histograms có buckets và labels phù hợp? | Prometheus scrape + p95 query |
| Không dùng unbounded IDs trong metrics? | Cardinality regression test |
| Logs/traces có redaction và sampling? | Security tests |
| DB pool/queue/batch/CDC metrics có mặt? | Dashboard kiểm tra thực tế |

### 25.4. Checklist riêng từng kho

| Datastore | Những tín hiệu phải phân biệt |
|---|---|
| **MongoDB** | Find absent, duplicate key, matched vs modified, transaction transient, unknown commit, cursor/resume errors |
| **Redis** | GET nil vs timeout, SET NX false vs connection error, DEL 0, TTL/eviction, Redis Streams pending/reclaim |
| **Cassandra** | SELECT absent, LWT wasApplied false, ReadTimeout/WriteTimeout/Unavailable, CL policy, hot partitions, CDC raw pressure |
| **Neo4j** | MATCH absent, MERGE no-op, constraint violation, transient transaction retries, pool wait, graph fan-out |
| **Cross-store** | Source commit vs projections lag, outbox pending, DLQ, stale revisions, tombstones, reconciliation |

### 25.5. Checklist dashboard, alert và vận hành

1. Có panel **logical technical failure** theo store/operation/template.
2. Có panel **driver attempt errors** và retry amplification.
3. Business conflicts/not-found/cache misses được hiển thị **riêng**.
4. Unknown detected/pending/resolved và oldest pending được theo dõi.
5. Có latency p50/p95/p99 đúng operation, buckets và histogram aggregation.
6. Pool saturation, queue age, hot partitions/graph queries được theo dõi.
7. Có projection lag/data correctness metrics, không chỉ HTTP success.
8. SLO có mẫu số rõ và business/reliability contracts được ghi nhận.
9. Alerts tính đến traffic volume, multi-window burn và business criticality.
10. Alerts có owner/runbook và các metrics liên quan để điều tra.
11. Logs/traces không chứa raw credentials, PII, operation IDs dưới nhãn công khai.
12. Runbooks bao gồm incident sau ACK loss, duplicate delivery, missing projection và token history expiry.
13. Regression tests kiểm tra lỗi phân loại lại sau refactor/fallback/retry.
14. Sau incident, kiểm chứng **nguồn dữ liệu có thẩm quyền và tính đúng cuối cùng**, không chỉ nhìn error rate về 0.

### 25.6. Bảng quyết định nhanh theo kết quả thực tế

| Tín hiệu từ driver/application | Đừng kết luận | Kết quả/việc cần làm |
|---|---|---|
| Redis GET nil | “Redis lỗi” | Cache miss/expected absence; fallback nếu cần |
| Mongo findOne null | “Mongo không sẵn sàng” | Domain not-found theo contract |
| Mongo duplicate E11000 | “Lệnh chắc thất bại” | Resolve uniqueness, receipt/payload |
| Mongo commit unknown | “Chưa commit” | Unknown + reconciliation |
| Mongo update matched=0 | “Database timeout” | Not-found/optimistic conflict |
| Cassandra LWT not applied | “Cassandra outage” | Domain precondition conflict/replay |
| Cassandra write timeout | “Write không có tác dụng” | Unknown outcome/idempotency |
| Neo4j MERGE created=0 | “Graph write thất bại” | Kiểm tra invariant/anchor |
| Neo4j no node | “Source entity không tồn tại” | Domain not-found hoặc projection lag |
| HTTP 200 với fallback | “Mọi dependency đều khỏe” | Tách attempt error và degraded mode |
| Batch request success | “Mọi item thành công” | Inspect per-item outcomes |
| CDC no new events | “Consumer chết” | Kiểm tra source activity/progress |
| User cancels HTTP | “Write rollback” | Theo dõi cancel và resolution nếu đã gửi |

### 25.7. Nguyên tắc cần ghi nhớ

1. **Đo đúng đơn vị:** một logical business command có thể gồm nhiều driver attempts; dùng cả hai góc nhìn và không trộn denominators.
2. **Kết quả không exception vẫn có ý nghĩa nghiệp vụ:** Redis nil, Cassandra LWT false, Mongo matched=0, Neo4j no-op phải được diễn giải theo contract.
3. **Một exception không tự nói toàn bộ ý nghĩa:** Mongo duplicate key có thể là idempotent replay, domain conflict hoặc bug; classifier cần ngữ cảnh.
4. **Unknown write không phải write chắc chắn thất bại:** timeout/lost commit ACK cần operation ID ổn định và reconciliation.
5. **Business rejection khác technical failure, nhưng vẫn có thể nghiêm trọng:** giữ SLI/alerts khác nhau cho availability, domain health và business completion.
6. **Không đánh dấu thành công trước transaction commit:** Reactor onNext, HTTP response hoặc driver ACK ở tầng trung gian chưa chắc là confirmed final state.
7. **Đo cả retry amplification, saturation và correctness:** một dashboard chỉ có HTTP 200 hoặc exceptions sẽ bỏ sót degraded mode và dữ liệu stale/duplicate.
8. **Metrics ít cardinality, logs/traces có kiểm soát:** dùng stable operation/template/outcome enums; không gắn raw IDs, connection URIs hay user data.
9. **SLO phải được định nghĩa từ hợp đồng người dùng và dữ liệu:** source authoritative, deadline, data freshness và độ chắc chắn về commit quyết định good/bad events.
10. **Kiểm thử failure modes thật:** timeout, failover, duplicate, LWT false, graph missing anchor, Redis disconnect, retry/cancel và lost ACK, không chỉ mock success.

**Kết luận:** Quan sát vận hành một nền tảng Java truy cập MongoDB, Redis, Cassandra và Neo4j không thể dựa vào một biểu đồ lỗi tổng hợp. Một chương trình đo lường đáng tin cậy phải phân biệt **loại thao tác, logical command với driver attempt, điều kiện nghiệp vụ với lỗi kỹ thuật, kết quả đã xác nhận với outcome chưa biết**, đồng thời theo dõi retries, tài nguyên, latency và sai lệch dữ liệu giữa các kho. Bằng **taxonomy thống nhất, Micrometer/OpenTelemetry có giới hạn cardinality, SLI/SLO đúng mẫu số, alert gắn runbook và kiểm thử có fault injection**, nhóm vận hành có thể nhận biết khi nào hệ thống thực sự không sẵn sàng, khi nào một điều kiện nghiệp vụ diễn ra bình thường, và khi nào cần đối chiếu trạng thái để bảo vệ tính đúng của dữ liệu.
