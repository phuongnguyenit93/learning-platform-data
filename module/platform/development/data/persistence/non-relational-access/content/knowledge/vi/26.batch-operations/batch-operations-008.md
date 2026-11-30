# Điều tiết tốc độ khi nguồn lưu trữ trả tín hiệu quá tải

> **Module:** `DATA_PERSISTENCE_NON_RELATIONAL_ACCESS` — khảo sát cách ứng dụng Java truy cập các mô hình NoSQL document, key-value, wide-column và graph, thực hành chọn driver và thiết kế đọc/ghi với MongoDB, Redis, Cassandra, Neo4j, đồng thời đánh giá chỉ mục, nhất quán, giao dịch, mở rộng và xử lý lỗi.  
> **Chương:** Thao tác hàng loạt. Bài này giải thích cách **điều tiết tốc độ gửi batch** dựa trên tín hiệu quá tải từ kho dữ liệu, phối hợp **rate limiting, giới hạn số thao tác đang thực hiện, backpressure, exponential backoff, jitter, retry budget** và **bảo vệ tính đúng đắn của từng thao tác**.

Một worker Java cần đồng bộ 500.000 bản ghi sản phẩm sang kho NoSQL. Ban đầu, 10 workers gửi batch với tốc độ cao và hệ lưu trữ trả kết quả nhanh. Khi traffic tăng, những phản hồi `throttled` hoặc một phần `unprocessed` xuất hiện. Worker quyết định thử lại ngay, đồng thời tăng số luồng để “đẩy nhanh tiến độ”. Sau vài phút, tốc độ xử lý **thành công** giảm, queue phình to, timeout tăng và các bản ghi đã ghi có thể bị gửi lại sau khi writer khác cập nhật.

Đây không chỉ là lỗi cấu hình retry. Ứng dụng đã tạo một **vòng phản hồi dương**: kho quá tải → client retry nhiều hơn → kho nhận tải lớn hơn → quá tải nặng hơn. Cách đúng là coi phản hồi quá tải như **tín hiệu điều khiển tải**: giảm tốc độ đưa công việc mới vào, làm thưa retry, giới hạn lượng công việc đang thực hiện và quan sát liệu hệ đã phục hồi hay chưa.

**Nguyên tắc trung tâm:** Khi nguồn lưu trữ báo quá tải, mục tiêu không phải “gửi nhiều hơn cho tới khi có thành công”, mà là **giảm áp lực có kiểm soát để tối đa hóa số thao tác hữu ích hoàn thành**, trong khi không làm mất, nhân đôi hoặc đảo ngược tác dụng nghiệp vụ của batch.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Nhận diện tín hiệu quá tải khác với validation error, conflict nghiệp vụ, lỗi phân quyền, network timeout và lỗi query không hiệu quả.
2. Phân biệt **requests/giây**, **operations/giây**, **read/write capacity units**, **số requests in-flight**, **queue depth** và **độ trễ p95/p99**.
3. Dùng **token bucket**, **semaphore/bulkhead**, **bounded queue**, **backpressure** và điều khiển tốc độ thích ứng khi các store trả tín hiệu quá tải.
4. Giải thích chiến lược **additive increase / multiplicative decrease (AIMD)** cùng lợi ích và giới hạn khi áp dụng vào NoSQL batching.
5. Thiết kế retry **có phân loại lỗi**, exponential backoff + full jitter, giới hạn số lần thử, tổng deadline và tôn trọng server retry hints khi thật sự có.
6. Hiểu khác biệt giữa **retry subset chưa xử lý có response rõ ràng** và **timeout sau khi gửi khiến outcome không xác định**.
7. Giữ idempotency/version guard cho MongoDB, Redis, Cassandra, Neo4j, DynamoDB và read model/search trong các lần retry.
8. Viết Java 17 đồng bộ có admission gate cho một batch, và hiểu cách triển khai tương đương trong Reactor mà không block event loop.
9. Chọn giới hạn tốc độ theo bảng/partition/tenant/job để tránh hot key làm nghẽn cả hệ hoặc starvation.
10. Kiểm thử bằng fault injection, metrics và những tình huống partial success, timeout, overload kéo dài, recovery và consumer crash.

## 2. Nhìn quá tải như một bài toán điều khiển tải

Một luồng nhập liệu thường gồm:

```mermaid
flowchart LR
    P["Producer / HTTP / CDC"] --> Q["Bounded queue"]
    Q --> A["Admission gate\nrate + in-flight"]
    A --> B["Batch builder"]
    B --> D["NoSQL store"]
    D --> R["ACK / partial / throttle / error"]
    R --> C["Feedback controller\nmetrics + policy"]
    C --> A
    R --> O["Confirmed progress"]
    R --> X["Retry pending / reconcile unknown"]
    X --> Q
```

Có bốn quyết định riêng:

- **Admission:** Có cho công việc mới đi vào hệ thống tại thời điểm này không?
- **Concurrency:** Tối đa bao nhiêu batch/request cùng đang chờ kết quả?
- **Pacing:** Khoảng cách và tốc độ trung bình giữa các lần gửi?
- **Retry:** Với một kết quả chưa hoàn tất, *có được thử lại hay không*, thử phần nào và sau bao lâu?

Chúng liên quan nhưng không thay thế nhau. `maxConcurrency=8` không tạo giới hạn 80 requests/giây: nếu mỗi call chỉ mất 5 ms, 8 slots có thể phát sinh nhiều hơn 1.000 calls/giây. Ngược lại, `100 req/s` không ngăn 100 calls tích tụ cùng lúc khi mỗi call chậm 2 giây.

### 2.1. Vòng phản hồi sai

```text
Tốc độ incoming    = 1.000 writes/s
Khả năng phục vụ   =   500 writes/s
Thiếu hụt           =   500 writes/s

Client retry thất bại ngay lập tức:
  demand thêm -> queue, connections, CPU và p99 tăng
  số writes phục vụ thành công có thể giảm tiếp
```

Trong điều kiện lý tưởng, nếu lưu lượng vào liên tục lớn hơn lưu lượng phục vụ thì backlog tăng theo thời gian:

\[
\frac{dQ}{dt} \approx \lambda_{\text{in}}-\mu_{\text{service}}.
\]

Trong đó `Q` là lượng chờ, `λ` là tốc độ đến và `μ` là tốc độ xử lý hữu ích. Retry của công việc cũ cũng chiếm năng lực dịch vụ; nó không tạo thêm capacity.

### 2.2. Phân biệt tốc độ gửi với goodput

- **Offered load:** Tổng operations/requests được client gửi, gồm retries.
- **Throughput thành công:** Operations được storage xác nhận xử lý theo API contract.
- **Business goodput:** Các thao tác nghiệp vụ *đúng và duy nhất theo yêu cầu* hoàn tất, không ghi đè phiên bản mới hoặc phát sự kiện trùng.
- **Retry amplification:** Tổng network attempts / số logical operations (cùng định nghĩa mẫu và kỳ đo).

Một hệ có 2.000 network attempts/s nhưng chỉ 200 changes nghiệp vụ được commit đúng có thể hoạt động tệ hơn hệ gửi 400 attempts/s và hoàn thành 350 changes/s.

## 3. Nhận diện tín hiệu quá tải theo loại

Đừng xử lý mọi `exception` bằng cùng một vòng `retry(10)`. Cần phân biệt:

| Nhóm phản hồi | Dấu hiệu | Hướng xử lý |
| --- | --- | --- |
| **Throttling/capacity** | API báo giới hạn throughput, còn unprocessed subset, request bị từ chối do tài nguyên tạm thời | Giảm rate/concurrency; backoff+jitter; retry đúng phạm vi |
| **Quá nhiều việc đang thực hiện** | Pool checkout wait, queue đầy, client/server concurrency cap | Admission/bulkhead; xử lý backlog; kiểm tra pooling |
| **Lỗi transient khác** | Node failover, kết nối ngắt, leader/primary đổi | Phân loại retry safety; reconnect/backoff có giới hạn |
| **Timeout sau khi gửi** | Không nhận response dù server có thể đã áp writes | **UNKNOWN outcome**; kiểm tra idempotency/đối soát |
| **Validation/schema** | Request sai kiểu, key, batch size, payload, syntax | Sửa dữ liệu hoặc đưa quarantine, không retry mù |
| **Business conflict** | Duplicate key, conditional write thất bại, stale version | Conflict hoặc duplicate theo policy, không coi là throttling |
| **Authorization/quota cấu hình** | Không đủ quyền, hard quota, sai credentials | Sửa policy/quota; retry delay không giải quyết |
| **Query quá đắt** | Scan lớn, hot partition, index thiếu | Sửa query/data model; limiter chỉ giảm triệu chứng |

Một exception là **tín hiệu cần giải mã theo provider/driver**. HTTP status code cũng không đủ trong mọi store: có dịch vụ biểu diễn throttling bằng **mã lỗi riêng và HTTP 400**, trong khi công cụ tìm kiếm thường có 429. Phải đọc cả mã lỗi, trạng thái và response payload được tài liệu hóa.

### 3.1. Không đánh đồng timeout với throttling

Một timeout có thể do nghẽn hoặc quá tải, nhưng cũng có thể do mạng lỗi, GC pause, request quá nặng hay mất ACK sau khi **ghi đã commit**. Nếu ứng dụng tự động giảm rate với mọi timeout, đôi khi nó phản ứng sai; nếu retry mọi timeout, đôi khi tạo duplicate/overwrite. Hãy dùng timeout như **tín hiệu nghi ngờ**, kết hợp error category, latency, pool metrics và nguồn dữ liệu.

## 4. Tín hiệu cụ thể trên các NoSQL stores

| Store / đường truy cập | Tín hiệu cần quan sát | Điều không nên suy ra |
| --- | --- | --- |
| **MongoDB** | Pool checkout timeout, server selection/connection errors, `maxTimeMS`/query timeout, `writeErrors`, `writeConcernError`, giới hạn tài nguyên/throughput theo triển khai | Không phải mọi `MongoTimeoutException` là server throttling; duplicate key là conflict, không phải quá tải |
| **Redis** | Latency, `SLOWLOG`, maxclients, memory pressure, `OOM` trong chính sách maxmemory, `BUSY` khi script chạy dài, mạng/pipeline saturation | Redis `MOVED`/`ASK` là routing cluster; `OOM` do policy có thể đòi sửa workload/cấu hình, không phải chỉ retry |
| **Cassandra** | Server overloaded hoặc busy signals theo driver/version, read/write timeouts, unavailable, pending compactions, coordinator/node metrics | Timeout hoặc unavailable không chứng minh “chưa ghi”; `BATCH` CQL không phải công cụ tăng throughput hàng loạt tùy ý |
| **Neo4j** | Transient/resource exhaustion errors, pool acquisition delay, query timeouts, lock contention và database/cluster metrics | Deadlock/constraint violation không đồng nghĩa thiếu capacity; phải phân loại theo mã lỗi và retry safety |
| **DynamoDB** | `ProvisionedThroughputExceededException`, `ThrottlingException`, `RequestLimitExceeded` khi áp dụng, `BatchWriteItem.UnprocessedItems`, `BatchGetItem.UnprocessedKeys` | Partial success HTTP 200 không nghĩa hoàn tất; throttling không nhất thiết có HTTP 429 |
| **Elasticsearch/OpenSearch** | HTTP 429 / rejected execution, bulk **per-item** rejection, thread-pool/queue pressure, indexing/search latency | Bulk HTTP 200 không bảo đảm mọi item đã index; mapping error không nên retry |
| **Vector/search extensions** | Quota/429, timeout, filtered ANN latency, index build/refresh backlog | Không nhất thiết có retry hint chung; tăng rate có thể làm recall/latency xấu đi |

Các class, mã lỗi và metrics chính xác phụ thuộc phiên bản driver, dịch vụ quản lý, chế độ capacity, vùng triển khai và cấu hình. Bảng cung cấp **cách phân loại**, không thay thế tài liệu/provider error taxonomy của hệ thống thực.

### 4.1. MongoDB: lỗi trong bulk và semantics của ordered/unordered

`bulkWrite` có thể gồm nhiều thao tác `insertOne/updateOne/deleteOne`. Tùy `ordered=true/false` và phản hồi, một lỗi có thể làm dừng phần còn lại hoặc các thao tác khác vẫn được áp dụng. Với unordered bulk, không thể suy toàn bộ batch dừng ở thao tác lỗi đầu tiên.

- Theo dõi acknowledged write count, write errors và write concern errors.
- Nếu có phần lỗi, đối chiếu theo **operation index/identity**, không chỉ tổng count.
- Không retry duplicate key như overload.
- `writeConcernError` hoặc mất response đòi đánh giá **độ chắc chắn của outcome**, không đơn giản tái phát cả batch.
- Khi cần optimistic locking, dùng filter theo business version/conditional update; kết quả thành công nhưng `modifiedCount=0` cần giải thích theo contract.

### 4.2. Redis: pipelining không phải một transaction tự động

Pipeline giảm số lượt mạng nhưng Redis vẫn xử lý lệnh theo semantics của từng command. Nếu command nào đó lỗi, phải kiểm tra reply tương ứng, không gộp tất cả vào “đã thành công”. Với Redis Cluster, lệnh và tuyến xử lý có thể phụ thuộc slot, và client có logic routing riêng.

Nếu Redis đang nghẽn:

- Điều tiết số commands/giây và kích thước pipeline, tránh tích lũy payload quá lớn.
- Đo server latency, client queue, connection pool và memory.
- Tránh retry mù `INCR`/`LPUSH`/`XADD` khi ACK mất: những thao tác đó có thể tạo hiệu ứng trùng.
- Dùng idempotency token/Lua script/conditional semantics khi nghiệp vụ yêu cầu replay an toàn.

### 4.3. Cassandra: không dùng logged batch như công cụ bulk throughput

CQL `BATCH` hữu ích cho các tình huống cụ thể, đặc biệt khi cần tính chất liên quan tới một số thay đổi logic. Nhưng batch trải trên nhiều partitions có thể tạo thêm chi phí cho coordinator và batchlog, gây áp lực thay vì tăng thông lượng. Thường nên thiết kế writes theo partition key, dùng prepared statements, async concurrency có giới hạn và kiểm tra consistency/timeout policy.

Khi `WriteTimeout` xảy ra, một số replica có thể đã nhận write. Retry phải dựa trên **idempotent statement, timestamp/version và semantics dữ liệu**; không cho rằng timeout là “chưa thao tác nào được thực hiện”.

### 4.4. Neo4j: overload có thể là query/cardinality problem

Một truy vấn traversal lan rộng trên supernode làm latency tăng không nhất thiết chỉ do số requests. Hạn chế concurrency giúp ổn định hệ nhưng cần thêm:

- `EXPLAIN`/`PROFILE` có kiểm soát để thấy expansion, rows, DB hits.
- Index/constraint phù hợp điểm bắt đầu query.
- Thiết kế cardinality/limit và transaction size đúng.
- Phân loại transient errors, deadlocks, timeouts và constraint conflicts.
- Không retry callback có side effect ngoài DB nếu callback có thể bị driver chạy lại.

## 5. Rate, concurrency và capacity không tương đương

Một ví dụ:

```text
Batch size trung bình = 20 writes
Rate gửi            = 15 batches/s
Tải logic           = 300 writes/s

Nếu mỗi write tiêu tốn trung bình 2 WCU
và có ảnh hưởng tới GSI:
  tải capacity thật có thể khác 300 WCU/s,
  cần tính theo kích thước, indexes và chi phí dịch vụ.
```

Đo batch count không đủ. Một Put 300 KB và một Put 1 KB có chi phí rất khác tùy store. Một batch có 25 writes cùng **hot partition** có thể bị throttle mặc dù tổng mức tiêu thụ ở toàn bảng còn dưới quota.

### 5.1. Công thức Little's Law là công cụ ước lượng, không phải quota

Với hệ gần ổn định:

\[
L = \lambda W
\]

- `L`: số request trung bình đang trong hệ.
- `λ`: tốc độ xử lý hoàn tất (requests/s).
- `W`: thời gian trung bình từ lúc vào hệ tới hoàn tất (s).

Nếu muốn duy trì 200 requests/s và mỗi request mất trung bình 0,05 giây, ta ước lượng khoảng 10 requests đang thực hiện. Nhưng khi p99 tăng lên nhiều giây, phân phối latency, queue và resource limits có thể khiến mức concurrency phù hợp khác đi. Không áp công thức như bảo đảm rằng cứ 10 in-flight sẽ đạt 200/s.

### 5.2. Các đơn vị cần chuẩn hóa

| Đơn vị | Ví dụ | Khi dùng |
| --- | --- | --- |
| Requests/s | 100 HTTP/DB calls/s | Network, RPC overhead |
| Operations/s | 2.000 row writes/s | Batch size thay đổi |
| Bytes/s | 50 MB/s | Payload/serialization/network |
| Capacity units | WCU/RCU hoặc tương đương | DynamoDB/store có quota theo đơn vị |
| In-flight requests | 16 concurrent RPCs | Driver pool, memory, queues |
| Queue depth/age | 8.000 jobs, oldest 45 s | SLO, backlog, admission |
| Per-partition rate | 20 writes/s trên một hot key | Khắc phục skew |
| Retries/logical operation | 1,7 calls/operation | Phát hiện retry amplification |

**Chọn đơn vị theo bottleneck**, không vì một chỉ số “đẹp” mà bỏ qua số bytes hay partition skew.

## 6. Admission control: quyết định nhận hay từ chối công việc

Một API hoặc worker không thể tạo buffer vô hạn để “chờ tới lượt”. Thiết kế cơ bản:

```text
Producer -> queue hữu hạn -> rate/concurrency gate -> storage

Nếu queue đầy:
  HTTP tương tác -> trả lỗi quá tải thích hợp / Retry-After
  background job -> ngừng poll hoặc chưa ACK công việc
  event stream -> pause/giảm demand theo broker/driver
  batch import -> lưu checkpoint, trả PARTIAL/ACCEPTED với job status
```

Đây là **backpressure ở ranh giới ứng dụng**, không chỉ là `sleep` sau exception. Không nên nhận thêm 100.000 jobs vào RAM trong khi hệ chỉ phục vụ được 1.000 jobs/phút.

### 6.1. Bounded queue và chính sách khi đầy

- **Reject:** Phù hợp HTTP synchronous; trả thông báo client retry có giới hạn.
- **Wait with deadline:** Có lợi với burst ngắn, nhưng không được giữ mọi request vô hạn.
- **Durable queue:** Phù hợp async imports/events, bảo vệ khỏi JVM crash.
- **Priority lanes:** Đảm bảo read người dùng không bị job backfill chiếm hết capacity.
- **Per-tenant quota:** Tránh một tenant chiếm toàn bộ request slots.
- **Drop hoặc coalesce:** Chỉ nếu dữ liệu có semantics cho phép, ví dụ chỉ cần **trạng thái mới nhất**, không áp cho ledger/event bắt buộc đủ từng bản ghi.

Không tự ACK queue upstream khi work chỉ vừa được đưa vào RAM mà chưa có bằng chứng xử lý hoặc một cơ chế durable handoff. Nếu consumer crash, các items đó có thể mất.

### 6.2. Fast fail có thể tốt hơn hàng chờ dài

Một request có deadline 2 giây, trong khi queue dự kiến cần 10 giây mới tới lượt. Giữ request chờ rồi timeout không có lợi cho client hay storage; **từ chối sớm** hoặc nhận async job với status ID sẽ giúp hệ ổn định hơn.

## 7. Token bucket: giới hạn tốc độ nhưng cho phép burst có kiểm soát

Token bucket có:

- `capacity`: số credits tối đa.
- `refillRate`: số credits/giây được thêm theo thời gian.
- `cost` của request: số credits phải trả trước khi gửi.

Ví dụ bucket 100 credits, refill 50 credits/s:

```text
Trong trạng thái đầy:
  có thể gửi đợt ngắn tốn <=100 credits.

Khi chạy lâu dài:
  tốc độ bình quân xấp xỉ <=50 credits/s
  nếu không có cơ chế tăng cấp khác.
```

Với batch NoSQL, `cost` có thể dựa trên **số operations** hoặc ước tính WCU/bytes, không nhất thiết một token cho mọi batch. Một batch 25 writes nặng không nên nhận cùng chi phí như một batch 2 writes nhỏ nếu bottleneck là năng lực ghi.

### 7.1. Vì sao chỉ token bucket chưa đủ?

Giả sử token bucket cho 100 req/s nhưng storage bắt đầu trả chậm, latency tăng lên 3 giây. Số requests **đang thực hiện** có thể tăng dù rate vẫn giữ 100/s. Vì vậy thường cần **semaphore/bulkhead** ngoài token bucket.

### 7.2. Leaky bucket khác token bucket

Leaky-bucket/pacer cố làm nhẵn tốc độ phát theo nhịp, còn token bucket cho phép burst tới giới hạn khi có credits. Với kho nhạy cảm burst/hot partition, pacer hoặc rate limiter per-key có thể tốt hơn một bucket toàn cục cho phép bắn cả cụm requests cùng lúc. Chọn theo response latency/capacity model thực tế.

## 8. Semaphore/bulkhead: chặn số request đang chờ kết quả

Một gate đồng bộ đơn giản:

```java
import java.util.concurrent.Semaphore;
import java.util.concurrent.TimeUnit;

Semaphore slots = new Semaphore(8, true);

boolean acquired =
    slots.tryAcquire(500, TimeUnit.MILLISECONDS);

if (!acquired) {
    throw new IllegalStateException("Storage saturated locally");
}

try {
    callNoSqlStore();
} finally {
    slots.release();
}
```

`Semaphore` giới hạn tối đa tám calls **đồng thời qua gate này**. Tùy nghiệp vụ, việc không lấy được slot có thể là `RETRY_LATER`, HTTP overload response hoặc đưa job vào queue.

**Hai giới hạn:**

1. Mỗi JVM có gate riêng thì 20 JVMs × 8 = **tối đa 160 calls** toàn fleet trước khi tính các code paths bypass limiter.
2. Semaphore không quyết định số writes/s; nếu calls nhanh, throughput vẫn có thể vượt khả năng của storage.

Nếu đã có 50 workers cùng dùng một Java service, hãy chia ngân sách concurrency/rate từ cấp hệ thống, không định nghĩa `new Semaphore(8)` trong mỗi request.

## 9. Adaptive control: giảm nhanh khi quá tải, phục hồi từ từ

Một rate/concurrency limit tĩnh phù hợp tải tương đối ổn định. Khi workload biến động, có thể dùng phản hồi quá tải để điều chỉnh hạn mức theo dạng **AIMD**:

- **Multiplicative decrease:** Khi có tín hiệu quá tải đáng tin, giảm nhanh limit, ví dụ `newLimit=max(minLimit, floor(currentLimit × 0.7))`.
- **Additive increase:** Sau một cửa sổ đo ổn định không quá tải, tăng từ từ, ví dụ `currentLimit + 1` mỗi khoảng đánh giá.
- **Cooldown:** Đợi một khoảng đủ để quan sát tác dụng của thay đổi, tránh tăng–giảm liên tục do một response đơn lẻ.
- **Bounds:** Có `min/max` và số requests đủ lớn để đánh giá; tránh gửi không giới hạn chỉ vì vừa có ba request nhanh.

Giả mã:

```text
limit = 16
minLimit = 2
maxLimit = 64

every observationWindow:
  if overloadRatio > threshold
     or queueWaitP95 too high
     or storageThrottle observed:
       limit = max(minLimit, floor(limit * 0.7))
       enter cooldown
  else if healthy for multiple windows
       and no cooldown:
       limit = min(maxLimit, limit + 1)
```

Đây là **cơ chế gợi ý**, không phải bộ tham số chuẩn của mọi storage. Feedback có độ trễ, quá nhiều controllers độc lập có thể cùng tăng/giảm đồng pha. Nên thêm jitter/cooldown và kiểm thử dưới load.

### 9.1. Mặc định không nên điều chỉnh mọi núm cùng lúc

Nếu một lỗi 429 làm cả rate, concurrency và batch size giảm 10 lần cùng lúc, rất khó biết cơ chế nào giúp hệ phục hồi; throughput có thể tụt quá mức. Chọn một biến điều khiển chính, quan sát, rồi điều chỉnh biến thứ cấp theo nhu cầu:

- Storage đang từ chối vì **requests/giây**: giảm rate.
- Pool/connections đầy: giảm in-flight concurrency.
- Batch payload lớn/timeout: giảm batch size/bytes.
- Một partition nóng: throttle **theo key/partition**, đổi access pattern.
- Query gây spike: sửa query/index chứ không chỉ throttle toàn hệ.

### 9.2. Adaptive rate không thay autoscaling/capacity planning

Khi tổng workload cần xử lý lớn hơn năng lực bền vững hàng giờ, limiter chỉ làm backlog tăng chậm hơn hoặc cân bằng ở tốc độ phục vụ. Muốn đạt SLA cần capacity/quota phù hợp, partition design, tối ưu query và đôi khi thay đổi product expectation.

## 10. Retry: phân loại, ngân sách và exponential backoff

Một phản hồi “tạm thời không xử lý được” thường **không nên được gửi lại ngay**. Exponential backoff tạo khoảng nghỉ tăng theo số lần thất bại:

\[
d_n = \min(d_{\max},d_0\,2^{n-1}),
\qquad n=1,2,\dots
\]

Ví dụ `d0=100 ms`, `dmax=2.000 ms`:

| Lần thất bại | Delay cap |
| --- | ---: |
| 1 | 100 ms |
| 2 | 200 ms |
| 3 | 400 ms |
| 4 | 800 ms |
| 5 | 1.600 ms |
| 6 trở lên | 2.000 ms |

Nếu 1.000 workers đều ngủ đúng cap, chúng có thể cùng thức dậy và tạo một đợt quá tải mới. **Full jitter** chọn một số ngẫu nhiên từ 0 tới cap:

\[
\operatorname{sleep}_n\sim U(0,d_n).
\]

Kết quả tốt hơn thường đến từ **backoff + jitter + rate gate**, không phải chỉ một trong ba.

### 10.1. Server-provided retry hints

Một số HTTP APIs/proxy có thể trả `Retry-After` hoặc retry hint khác. Nếu **provider thật sự tài liệu hóa và cung cấp**, dùng hint như một phần của chính sách backoff và giới hạn bởi deadline. Không tự giả định Redis, MongoDB, Cassandra, Neo4j hoặc DynamoDB đều trả cùng header.

- Hint dạng số giây hoặc thời điểm tuyệt đối có cách parse khác nhau.
- Clock skew có thể ảnh hưởng thời điểm tuyệt đối.
- Hint dài hơn deadline thì trả/ghi trạng thái pending, không chờ vô hạn.
- Nhiều tenants cùng nhận hint có thể vẫn cần jitter để tránh cùng tái kết nối.

### 10.2. Retry budget gồm nhiều tầng

```text
Overall request/job deadline
├── Queue wait budget
├── Rate/slot admission wait
├── SDK-internal API attempts + timeouts
├── Application retry attempts + jitter
└── Response/reconciliation budget
```

Một ứng dụng cấu hình SDK retry 5 lần và application retry 6 lần có thể khiến mỗi logical batch gọi mạng nhiều hơn developer tưởng. Phải đo **actual requests on wire**, không chỉ số vòng lặp ở code ứng dụng.

### 10.3. Khi retry không phù hợp

Không retry tự động:

- Invalid schema/primary key/payload quá lớn.
- Authorization denied.
- Duplicate key/conditional conflict cần quyết định nghiệp vụ.
- Query không có index và luôn vượt `maxTimeMS`.
- Write không idempotent khi mất ACK và không biết outcome.
- Hard quota không được nâng hoặc endpoint không còn hợp lệ.

Thay vì retry, sửa dữ liệu, chuyển quarantine/DLQ hoặc trả lỗi có trách nhiệm.

## 11. Partial response khác exception và kết quả không rõ

Một batch có thể trả **phần chưa xử lý** mà không ném exception. Ví dụ DynamoDB `BatchWriteItem`:

```text
Input:  [A, B, C, D, E]
Response:
  UnprocessedItems = [B, E]

Biết chắc trong phạm vi response:
  A, C, D đã được dịch vụ xác nhận xử lý
  B, E chưa xử lý trong lần gọi này

Lần gửi tiếp:
  [B, E]  — không gửi lại A/C/D
```

Đây là **partial completion có tập con xác định**.

Ngược lại:

```text
Client gửi [A,B,C,D,E]
Server có thể xử lý một số items
Mạng mất response sau lúc gửi
Client nhận timeout
```

Client **không có `UnprocessedItems` hợp lệ** cho attempt đó, vì thế không được suy rằng tất cả A–E đều chưa chạy. Kết quả có thể **UNKNOWN**, đặc biệt với writes. Hành động tiếp theo phụ thuộc idempotency hoặc đối soát source/store bằng business key/version.

### 11.1. Bảng phân loại kết quả

| Trường hợp | Bằng chứng có thể dùng | Hành động |
| --- | --- | --- |
| Response thành công, không pending | Full completion theo API contract | Hoàn thành batch, còn xét business workflow |
| Response có unprocessed subset | Tập chưa xử lý xác định | Retry **chỉ subset** có backoff |
| Bulk có per-item errors | Lỗi và vị trí theo từng item | Tách retryable/terminal, không retry cả batch |
| Lỗi validation rõ | Shape/schema sai | Fail/quarantine, không retry |
| Throttling exception không có partial | Server báo quá tải, nhưng subset có thể không biết | Retry policy theo API và write semantics; giới hạn |
| Network timeout sau khi gửi | Outcome có thể không xác định | Operation ID/version check/reconciliation |
| Retry hết budget | Pending vẫn còn | Partial/failed, lưu durable pending |
| Caller hủy request | Server có thể vẫn xử lý | Không suy cancellation đồng nghĩa rollback |

**Phản hồi HTTP 200 của một batch chưa đủ** để trả `COMPLETED` nếu payload báo lỗi hoặc unprocessed. Và **HTTP 500/timeout chưa chứng minh chưa có write nào commit**.

## 12. Idempotency và tính đúng đắn khi giảm tải rồi retry

Rate limiter làm giảm số attempts, nhưng **không tự tạo exactly-once**. Khi một write được thử lại sau độ trễ, trạng thái trên storage có thể đã thay đổi bởi producer khác.

### 12.1. Ví dụ ghi đè sau khi retry muộn

```mermaid
sequenceDiagram
    participant A as Worker A
    participant DB as Storage
    participant B as Worker B
    A->>DB: Put product version=7
    DB->>DB: Commit V7
    DB--xA: ACK bị mất
    B->>DB: Put product version=8
    DB-->>B: ACK V8
    Note over A: Backoff rồi retry V7
    A->>DB: Put product version=7
    DB-->>A: ACK (ghi đè V8 nếu unconditional)
```

Retry sau overload có thể làm data quality **tệ hơn** nếu write không có điều kiện version.

Giải pháp tùy store:

- **MongoDB:** Update filter theo `_id + expectedVersion` hoặc new-version guard tại thao tác atomic.
- **Redis:** Lua script/conditional update theo key/version, hoặc dùng operation ID để chống lặp.
- **Cassandra:** Prepared statements + idempotency phù hợp, LWT/conditional update khi thực sự cần CAS; lưu ý timeout chưa chắc không commit.
- **Neo4j:** Write transaction với version/invariant check và điều kiện concurrency phù hợp.
- **DynamoDB:** `PutItem/UpdateItem` có `ConditionExpression`; `BatchWriteItem` không hỗ trợ condition.
- **Search/vector projection:** Stable document ID, sourceVersion, engine-side version guard hoặc per-key sequencer.

### 12.2. Thao tác có vẻ idempotent nhưng chưa chắc an toàn

`SET key=value` cùng giá trị, một PUT cùng JSON hay DELETE cùng key có thể là idempotent **trong một môi trường không có concurrent writers**. Nếu writer khác cập nhật/tái tạo item giữa attempts, replay cũ vẫn có thể phá dữ liệu mới. Ngoài ra, event stream và audit side effects có thể phát sinh nhiều lần tùy hệ.

Các thao tác như `INCR`, `LPUSH`, `XADD`, cộng counter, gửi email hay publish event **không nên retry mù** khi ACK mất.

### 12.3. Giữ operation ID ổn định

Một job có thể lưu:

```text
jobId
operationId
businessKey
sourceVersion
payloadHash
attemptCount
lastKnownOutcome
nextRetryAt
lastErrorCategory
ownerLease
```

Khi worker restart, nó tiếp tục **cùng logical operation**, không tạo operation ID mới chỉ vì request tới lại. Với mỗi key/version, chọn policy ghi, dedupe và reconciliation có thể kiểm chứng.

## 13. Chọn kích thước batch và chia việc đúng cách

Một batch lớn giảm overhead/request nhưng làm tăng payload, thời gian xử lý, memory và xác suất gặp partial failure/timeout. Một batch quá nhỏ tăng số network calls.

| Kích thước | Điểm mạnh | Rủi ro |
| --- | --- | --- |
| 1 operation | Outcome theo item, condition API dễ dùng | Nhiều RPCs |
| 5–10 operations | Linh hoạt khi throttling mạnh | Tốn overhead hơn |
| 25 operations | Có thể khai thác batch API phù hợp | Cần xử lý partial/byte limits |
| Nhiều trăm ops nếu API hỗ trợ | Giảm network round-trips | Oversized payload, p99 và retry cost |
| Batch theo cùng partition | Có thể có locality cho một số workload | Rủi ro hot partition/coordinator overload |
| Batch trải nhiều partitions | Phân tải, tùy API có lợi | Không tự tạo atomic transaction |

**Không tồn tại con số “25 là tối ưu cho mọi NoSQL”.** DynamoDB `BatchWriteItem` có giới hạn 25 operations, `BatchGetItem` 100 keys; MongoDB bulk, Redis pipelines và Cassandra driver có khả năng/giới hạn khác. Ngoài số items, cần giới hạn **bytes, estimated capacity, hot keys và thời gian RPC**.

### 13.1. Đừng tăng batch size khi backend đang nghẽn

Nếu request bị timeout do payload lớn hoặc partition nóng, tăng kích thước batch có thể làm request tồn tại lâu hơn, giữ slot và làm retry tốn nhiều hơn. Thử giảm batch size cùng giảm concurrency/rate **có kiểm soát**, đo goodput và p99 trước khi kết luận.

### 13.2. Chunking phải giữ identity của từng operation

```text
Logical job = 1.000 items
Chunk-000 = items 0..24
Chunk-001 = items 25..49
...

Mỗi item có:
  operationId = jobId + itemId + sourceVersion
  correlationIndex
  payloadHash
```

Nếu phản hồi partial, chỉ chuyển **subset chưa xử lý** vào retry queue; nhưng phải lưu mapping operation ID, không phụ thuộc vị trí của item trong batch retry đã được rút gọn.

## 14. Java 17: token bucket và giới hạn in-flight đồng bộ

Ví dụ sau là **cơ chế tham chiếu cho một process Java đồng bộ**; dùng `System.nanoTime()` để đo deadline/backoff và một `Semaphore` dùng chung. Nó **không** phải rate limiter phân tán; nhiều JVM cần phối hợp ngân sách ở mức service/fleet.

### 14.1. TokenBucket thread-safe

```java
import java.util.concurrent.TimeUnit;

final class TokenBucket {
    private final double capacity;
    private final double tokensPerSecond;
    private double tokens;
    private long lastNanos = System.nanoTime();

    TokenBucket(double capacity, double tokensPerSecond) {
        if (!(capacity >= 1.0)
                || !(tokensPerSecond > 0.0)
                || !Double.isFinite(capacity)
                || !Double.isFinite(tokensPerSecond)) {
            throw new IllegalArgumentException("Invalid rate");
        }
        this.capacity = capacity;
        this.tokensPerSecond = tokensPerSecond;
        this.tokens = capacity;
    }

    synchronized boolean tryTake(int cost) {
        if (cost < 1 || cost > capacity) {
            throw new IllegalArgumentException("Invalid token cost");
        }

        long now = System.nanoTime();
        long elapsed = Math.max(0L, now - lastNanos);
        lastNanos = now;

        tokens = Math.min(
            capacity,
            tokens + elapsed * (tokensPerSecond / 1e9)
        );

        if (tokens < cost) {
            return false;
        }
        tokens -= cost;
        return true;
    }
}
```

Chú ý:

- `tryTake` **không block**; caller quyết định đợi hoặc trả `RETRY_LATER`.
- Mỗi token là **đơn vị do ứng dụng chọn**; nếu dùng count writes, nó chưa phản ánh item size/index write cost.
- `capacity` phải đủ cho `cost` tối đa hoặc yêu cầu phải chia nhỏ trước.
- Token bucket là per-process. Để giới hạn fleet-wide, chia ngân sách hoặc dùng bộ điều phối/gate tương ứng.
- Ví dụ dùng double cho rate; nếu cần accounting cực chính xác hay thời gian rất dài, kiểm tra numeric precision/clock behavior và dùng thư viện đã được kiểm chứng.

### 14.2. Gate ghép rate với concurrency, có deadline

```java
import java.time.Duration;
import java.util.concurrent.Semaphore;
import java.util.concurrent.TimeUnit;

final class BatchGate {
    private final TokenBucket tokens;
    private final Semaphore inflight;

    BatchGate(TokenBucket tokens, int maxInflight) {
        if (maxInflight < 1) {
            throw new IllegalArgumentException("Invalid in-flight");
        }
        this.tokens = tokens;
        this.inflight = new Semaphore(maxInflight, true);
    }

    boolean enter(int cost, long deadlineNanos)
            throws InterruptedException {
        while (System.nanoTime() < deadlineNanos) {
            // Không giữ semaphore trong thời gian đợi token.
            if (inflight.tryAcquire()) {
                boolean admitted = false;
                try {
                    admitted = tokens.tryTake(cost);
                    if (admitted) {
                        return true;
                    }
                } finally {
                    if (!admitted) {
                        inflight.release();
                    }
                }
            }

            long remaining = deadlineNanos - System.nanoTime();
            if (remaining <= 0) {
                return false;
            }
            TimeUnit.NANOSECONDS.sleep(
                Math.min(remaining, TimeUnit.MILLISECONDS.toNanos(10))
            );
        }
        return false;
    }

    void exit() {
        inflight.release();
    }
}
```

`enter` giới hạn số calls in-flight và tần suất tiêu token. Một thread được phép chờ **tối đa tới deadline**, nhưng cách polling 10 ms không đảm bảo fairness hay tối ưu CPU dưới tải rất lớn; production có thể dùng async rate limiter, queue điều phối và primitive có notification phù hợp. Không gọi `exit()` khi `enter()` trả `false`.

### 14.3. Retry budget và jitter

```java
import java.util.concurrent.ThreadLocalRandom;
import java.util.concurrent.TimeUnit;

static long jitterMillis(int consecutiveFailures) {
    int exponent = Math.min(
        Math.max(0, consecutiveFailures - 1), 6
    );
    long capMs = Math.min(2_000L, 100L << exponent);
    return ThreadLocalRandom.current().nextLong(capMs + 1L);
}

static boolean pauseBeforeRetry(
    int failureNumber,
    long deadlineNanos
) throws InterruptedException {
    long remaining = deadlineNanos - System.nanoTime();
    if (remaining <= 0) {
        return false;
    }

    long nanos = Math.min(
        TimeUnit.MILLISECONDS.toNanos(jitterMillis(failureNumber)),
        remaining
    );

    TimeUnit.NANOSECONDS.sleep(nanos);
    return System.nanoTime() < deadlineNanos;
}
```

Delay mang tính minh họa. Khi provider cung cấp retry hint phù hợp, tính toán policy riêng thay vì bỏ qua; khi API timeout riêng lớn hơn deadline còn lại, caller vẫn có thể vượt tổng deadline nếu không cấu hình client timeout/request cancellation tương ứng.

## 15. Java AWS SDK v2: retry chỉ UnprocessedItems qua shared gate

Ví dụ này dùng **DynamoDB BatchWriteItem** vì API có tín hiệu **UnprocessedItems** rõ ràng. Đây là một trường hợp minh họa nguyên lý chung cho các NoSQL batches khác, **không** đồng nghĩa MongoDB/Redis/Cassandra/Neo4j cùng có API này.

### 15.1. Kết quả phân biệt completed và partial

```java
import java.util.List;
import java.util.Map;
import software.amazon.awssdk.services.dynamodb.model.WriteRequest;

record ChunkOutcome(
    int calls,
    int confirmedOperations,
    Map<String, List<WriteRequest>> pending
) {
    boolean completed() {
        return pending.isEmpty();
    }
}
```

`confirmedOperations` là **số operations được dịch vụ xác nhận xử lý trong các response hợp lệ**; không phải số item mới tạo (Put có thể overwrite, Delete có thể nhắm key không tồn tại).

### 15.2. Gửi một chunk đã validate

```java
import java.time.Duration;
import java.util.List;
import java.util.Map;
import software.amazon.awssdk.services.dynamodb.DynamoDbClient;
import software.amazon.awssdk.services.dynamodb.model.BatchWriteItemRequest;
import software.amazon.awssdk.services.dynamodb.model.BatchWriteItemResponse;
import software.amazon.awssdk.services.dynamodb.model.WriteRequest;

static int count(Map<String, List<WriteRequest>> groups) {
    return groups.values().stream()
        .mapToInt(List::size).sum();
}

static ChunkOutcome writeOneChunk(
    DynamoDbClient db,
    Map<String, List<WriteRequest>> initial,
    BatchGate gate,
    Duration budget
) throws InterruptedException {
    int operationCount = count(initial);
    if (operationCount < 1 || operationCount > 25) {
        throw new IllegalArgumentException("Expected 1..25 writes");
    }
    if (budget.isZero() || budget.isNegative()) {
        throw new IllegalArgumentException("Invalid deadline");
    }

    long deadlineNanos = System.nanoTime() + budget.toNanos();
    Map<String, List<WriteRequest>> pending = Map.copyOf(initial);
    int confirmed = 0;
    int calls = 0;

    while (!pending.isEmpty() && calls < 6) {
        int cost = count(pending);

        if (!gate.enter(cost, deadlineNanos)) {
            return new ChunkOutcome(
                calls, confirmed, Map.copyOf(pending)
            );
        }

        BatchWriteItemResponse response;
        try {
            calls++;
            response = db.batchWriteItem(
                BatchWriteItemRequest.builder()
                    .requestItems(pending)
                    .build()
            );
        } finally {
            gate.exit();
        }

        Map<String, List<WriteRequest>> next =
            response.unprocessedItems();

        confirmed += cost - count(next);
        pending = next;

        if (pending.isEmpty()) {
            return new ChunkOutcome(calls, confirmed, Map.of());
        }

        if (calls < 6 &&
                !pauseBeforeRetry(calls, deadlineNanos)) {
            break;
        }
    }

    return new ChunkOutcome(
        calls, confirmed, Map.copyOf(pending)
    );
}
```

**Các ranh giới cần hiểu trước khi dùng trong production:**

- `initial` là **một chunk tối đa 25 operations**, chưa tính byte/item-size limits, duplicate keys và schema validation — caller phải validate/chunk trước.
- `BatchGate` được **chia sẻ giữa workers** trong cùng instance; cấu hình `TokenBucket.capacity` ít nhất bằng batch cost tối đa.
- `pending` sau mỗi **response hợp lệ** chỉ là những `UnprocessedItems` chưa được xử lý. Vòng sau không tự gửi lại phần đã xác nhận xử lý.
- Khi hết deadline/attempts, `ChunkOutcome.pending` phải được **lưu bền vững** hoặc chuyển tới workflow phục hồi, không báo import hoàn tất.
- Khi `db.batchWriteItem` ném **exception không có partial response**, ví dụ chủ động **để exception lan ra**, không tự retry original batch. Caller phải phân loại validation/throttling/network, đánh dấu có thể `UNKNOWN` và áp idempotency/reconciliation policy.
- Nếu trước exception đã có các responses partial thành công, caller cần **ghi nhận tiến độ bền vững** trên từng vòng; method demo chỉ trả `ChunkOutcome` khi bình thường. Không dùng duy nhất exception type để suy toàn bộ chunk chưa ghi.
- SDK v2 có **retry strategy riêng**. Số `calls` ở đây đếm calls ở tầng ứng dụng, **không** phải tổng requests thực gửi trên mạng nếu SDK retry nội bộ.
- `budget` có thể bị vượt trong một `db.batchWriteItem` đang treo do SDK/client timeout riêng; phải cấu hình `apiCallTimeout/apiCallAttemptTimeout` dựa trên deadline còn lại.
- Không gọi `Thread.sleep`/đợi semaphore trên Reactor event-loop. Đây là ví dụ **synchronous worker**.
- Gate tĩnh này chưa thực hiện **AIMD động**. Có thể đặt controller điều chỉnh rate/concurrency ở một tầng riêng, hoặc dùng limiter/bulkhead hỗ trợ cập nhật cấu hình và quan sát tải.

### 15.3. Phải nghĩ đến retry khi method ném exception

Giả sử `writeOneChunk` đã xác nhận 20/25 operations ở attempt 1, rồi attempt 2 bị network timeout. Caller **không biết** subset attempt 2 đã commit tới đâu. Nếu chỉ catch exception rồi chạy lại từ 25 operations ban đầu, đã tái phát cả 20 operations chắc chắn xử lý và có thể làm ghi đè dữ liệu mới hơn.

Production cần **progress journal theo operation ID/batch ID**, ghi received/processed/pending/unknown, hoặc thiết kế writes theo idempotent/version-safe semantics để retry có kiểm soát. Code demo chỉ minh họa cách điều tiết một chunk có partial responses, không phải cơ chế exactly-once.

### 15.4. Trả partial theo trạng thái thay vì boolean giả

```text
completed = true:
  pending rỗng theo mọi response hợp lệ
  cần xét các bước workflow khác trước khi báo job COMPLETED

completed = false:
  có subset chưa xử lý sau response hợp lệ
  lưu durable pending + nextRetryAt

exception không có response:
  không có bằng chứng đầy đủ
  outcome của attempt có thể UNKNOWN
  reconcile theo business key/version
```

Với đọc (`BatchGetItem`), còn phải phân biệt **key chưa xử lý** (`UnprocessedKeys`) và **key đã đọc nhưng không có item**. Đừng biến key chưa được đọc thành NOT_FOUND chỉ vì thiếu trong `Responses`.

## 16. Rate feedback thích ứng cho DynamoDB và các kho có capacity units

DynamoDB thường có năng lực đọc/ghi theo RCU/WCU, chế độ provisioned/on-demand và hiệu ứng hot partition/GSI. Nếu chỉ limit “10 batches/s” mà mỗi batch item-size khác nhau, tải thật biến động mạnh.

Một policy gợi ý:

```text
Estimate cost:
  Put/Delete -> ước lượng từ kích thước item và index cost.
  Get -> nhất quán eventual/strong, size/RCU.
  Batch overhead -> đo thực qua ConsumedCapacity nếu API hỗ trợ.

Feedback:
  UnprocessedItems > 0
  ProvisionedThroughputExceeded / Throttling reason
  p95/p99 API latency
  pool acquisition delay
  capacity consumption + hot-key distribution

Control:
  reduce sending rate on sustained overload
  cap in-flight batches
  retry unprocessed subset with jitter
  adjust concurrency slowly after healthy windows
```

`ReturnConsumedCapacity` có thể hỗ trợ đo **capacity đã tiêu thụ**, nhưng không tự biến thành phân loại “write nào thành công”. Dùng **response unprocessed** cho tiến độ; dùng consumed capacity, CloudWatch và profiling để chỉnh limiter.

### 16.1. Per-table và per-partition throttling

Một gate chung cho toàn bộ storage có thể không đủ:

```text
Table A -> hot tenant / hot partition
Table B -> vẫn khỏe
Global gate giảm 80% -> cả B bị ảnh hưởng không cần thiết
```

Có thể cần **hierarchical limits**: global service budget, per-table budget và per-hot-key/tenant budget. Thực tế partition vật lý thường không lộ dưới dạng ID ổn định cho client; dùng **business partition key hoặc key prefix** làm đơn vị điều tiết gần đúng, đo skew và hiệu quả.

Không dùng raw tenant ID làm metric label cardinality cao; policy giới hạn theo tenant vẫn có thể triển khai trong bộ điều phối với key-state eviction/TTL.

## 17. Reactor/Reactive Streams: backpressure không phải requests-per-second limiter

Trong WebFlux, Project Reactor giúp không chặn thread khi chờ I/O, nhưng vẫn phải áp admission và rate.

Ví dụ giới hạn số truy vấn reactive đang chạy:

```java
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;
import java.util.List;

record ReadResult(String id, boolean found, String name) {}

List<String> ids = List.of("A", "B", "C");
Flux<ReadResult> results = Flux.fromIterable(ids)
    .flatMap(id -> reactiveRepository.findById(id)
        .map(doc -> new ReadResult(id, true, doc.getName()))
        .switchIfEmpty(Mono.just(
            new ReadResult(id, false, null)
        )),
        12
    );
```

`flatMap(...,12)` giới hạn tối đa **12 inner publishers đang được subscribe** trong pipeline này. Nó **không** giới hạn 12 operations/giây, không bảo vệ toàn fleet và không tự giảm concurrency khi store báo overload.

### 17.1. Backpressure tại nguồn

Reactive Streams có demand `request(n)` giúp downstream điều tiết upstream publisher. Nhưng:

- Nguồn **hot** hoặc broker với buffer riêng có thể tiếp tục sinh event.
- Một request DB đã gửi có thể vẫn chạy sau khi cancel.
- `limitRate(n)` điều chỉnh demand/prefetch, **không phải** quota N requests/giây.
- `onBackpressureBuffer` cần giới hạn; buffer vô hạn chỉ dời vấn đề sang heap.
- `onBackpressureDrop` chỉ thích hợp khi **tác vụ có thể mất** theo hợp đồng, không dùng cho ledger/import bắt buộc đủ từng item.

Một queue bền vững với consumer demand được quản lý là lựa chọn tốt cho ingestion; không nên dùng Reactor `Flux` trong RAM làm storage of record của pending writes.

### 17.2. RetryWhen có filter và budget

```java
import reactor.util.retry.Retry;
import java.time.Duration;

Mono<ReadResult> read = reactiveRepository.findById(id)
    .map(doc -> new ReadResult(id, true, doc.getName()))
    .retryWhen(
        Retry.backoff(3, Duration.ofMillis(100))
            .maxBackoff(Duration.ofSeconds(2))
            .jitter(0.5)
            .filter(error -> isRetryableTransientRead(error))
    );
```

Đây là **read-only** illustration: xác định `isRetryableTransientRead` bằng error classifier của driver/version. `Retry.backoff` đã bao gồm backoff/jitter theo API; không thêm một vòng retry vô hạn bên ngoài. Trong production, áp thêm overall request deadline và rate/concurrency gate **cho cả attempts**, không chỉ logical subscription.

### 17.3. Không sleep trên event loop

Sai:

```java
return flux.flatMap(item -> {
    Thread.sleep(500);
    return reactiveRepository.save(item);
});
```

`Thread.sleep` chặn Reactor event loop nếu chạy trên thread đó, làm throughput và responsiveness của cả service giảm. Dùng async scheduler/timer, non-blocking delay, hoặc reactive rate-limiter integration đã được kiểm chứng.

Ví dụ delay cho retry chuyên biệt:

```java
return Mono.delay(Duration.ofMillis(backoffMillis))
    .then(reactiveRepository.findById(id));
```

`Mono.delay` không tự quyết định **khi nào được phép gửi request** theo global budget; cần phối hợp gate/admission logic. Nếu `findById` được tạo từ cold publisher, `then` subscribe nó sau timer; với future/hot work đã khởi chạy, phải bảo đảm delay thật sự trì hoãn *dispatch*.

## 18. Retry storm và nhiều worker instances

Với 100 workers, mỗi worker gửi 20 batches/s:

```text
Initial offered load = 2.000 batches/s

Server chỉ xử lý hiệu quả 1.000 batches/s.
Nếu 50% thất bại và retry ngay, 1.000 batches/s dư
được cộng lên offered load của kỳ sau.

Không có rate control:
  backlog/retry amplification có thể leo thang.
```

Giải pháp ở cấp fleet:

- **Global budget** chia về từng process theo số instances/tenant priority.
- **Per-resource rate + concurrency**; không cho hot key chiếm mọi slots.
- **Backoff có jitter/cooldown** để các instances không cùng khởi động lại.
- **Durable queue/checkpoints**, tránh mất work khi scale down.
- **Centralized telemetry** và control loop có smoothing/circuit states.
- **Autoscaling** dựa trên goodput/queue age, không chỉ CPU usage của workers.
- **Capacity planning** phía DB trước khi tăng số consumers.

### 18.1. Hệ quả của autoscaling sai

Nếu queue backlog tăng vì DB throttling và autoscaler lập tức tăng số worker gấp đôi, tổng incoming traffic vào DB tăng, dù hệ không có thêm capacity. Cần phân biệt **consumer compute bottleneck** với **storage capacity bottleneck**. Tăng consumer chỉ giúp khi DB có headroom thực.

### 18.2. Fairness và ưu tiên

Một batch backfill dài có thể chiếm 90% storage budget khiến API người dùng timeout. Tách lanes:

```text
Priority high:  interactive queries
Priority normal: product writes
Priority low:   reindex/backfill

Shared global cap + reserved/min budgets
per lane và per tenant
```

Không làm “strict priority” đến mức job thấp luôn đói vĩnh viễn. Áp weighted fair queuing, reserved capacity hoặc quotas theo chính sách sản phẩm.

## 19. Circuit breaker và bulkhead khác retry

**Circuit breaker** mở khi tỷ lệ lỗi/slow calls đạt ngưỡng, từ chối nhanh thêm calls trong một khoảng cooldown và sau đó thử một số calls ở half-open. Nó phù hợp khi backend liên tục lỗi, giúp ngăn hệ tiếp tục đổ tải.

**Bulkhead** giới hạn số concurrent requests/resources ở một đường truy cập để lỗi không lan toàn service.

**Rate limiter** khống chế tốc độ dispatch.

**Retry** xử lý một operation thất bại theo chính sách.

Chúng phục vụ những câu hỏi khác nhau; không nên chỉ có circuit breaker rồi bỏ rate limiter. Một breaker mở có thể khiến queue dồn lại; khi half-open, nếu tất cả workers cùng mở cửa không có jitter/rate pacing, có thể gây **thundering herd**.

### 19.1. Chọn đúng ranh giới breaker

Nếu chỉ bảng `ProductCatalog` hoặc shard/index A quá tải, breaker toàn hệ NoSQL có thể gây downtime không cần thiết cho B/C khỏe mạnh. Nhưng chia breaker nhỏ quá theo từng key tạo nhiều trạng thái khó quản lý. Chọn theo **resource có lỗi chung** và cardinality có thể vận hành.

### 19.2. Không làm mất pending khi breaker mở

Khi circuit breaker đang open, background worker phải giữ operation ở queue/checkpoint hoặc trả `RETRY_LATER`; không ACK/xóa event chỉ vì chưa thể gửi xuống backend.

## 20. Hot partition: giảm tốc độ thôi có thể chưa đủ

Một nguyên nhân quá tải lâu dài là partition-key distribution xấu:

```text
1.000.000 writes/ngày

90% writes thuộc key:
  tenant-a|global-feed

Các keys khác:
  phân bổ trên hàng nghìn partitions
```

Dù global table capacity còn dư, hotspot có thể giới hạn tốc độ cho key đó. Phương án:

- **Key sharding/bucketing** nếu có thể thay data model và chấp nhận chi phí đọc/ghép.
- **Per-key queue** bảo đảm ordering và điều tiết riêng.
- **Time-window bucketing** khi hợp đồng truy vấn hỗ trợ.
- **Pre-aggregation** hoặc coalescing nếu business chỉ cần trạng thái mới nhất.
- **Index/query redesign** để không duyệt supernode/partition khổng lồ.
- **Batch distribution** theo keys thay vì gửi cùng một hot key liên tục.

**Cảnh báo:** Sharding có thể làm mất khả năng query/transaction theo một key tự nhiên và tăng độ phức tạp. Không đổi partition key chỉ để “giảm throttling” mà không đánh giá access patterns, consistency và chi phí reconciliation.

## 21. Retry, versioning và thứ tự thao tác trong queue

Hệ xử lý events có version:

```text
Product#42:
  V10 -> đã commit
  V11 -> throttled, đưa retry queue
  V12 -> xử lý thành công sau V11 vì đi đường khác
  Retry V11 sau 5 giây
```

Nếu V11 là update unconditional, retry có thể **ghi ngược** V12. Cần một chính sách:

1. **Serialize per aggregate key:** Không xử lý V12 khi V11 còn pending, nếu nghiệp vụ bắt buộc thứ tự từng event.
2. **Conditional version writes:** Chỉ áp V11 nếu storedVersion phù hợp; nếu đã V12 thì skip stale theo domain.
3. **Operation-specific semantics:** Một số events là snapshot toàn phần, một số là delta; skip stale delta có thể làm mất effect bắt buộc, cần replay/rebuild theo nguồn.
4. **Source-of-truth reconciliation:** Tái dựng projection từ trạng thái authoritative thay vì phát lại blindly từng command.
5. **Exactly-once illusion warning:** Queue at-least-once + idempotent consumer không tự tạo transaction xuyên MongoDB/Redis/Cassandra/Neo4j.

### 21.1. Tách công việc có thể coalesce khỏi event ledger

Một cache refresh “đưa cache về Product V12” có thể bỏ qua V11 nếu đã có V12 đúng. Một ledger ghi từng giao dịch tiền thì **không được** bỏ V11 chỉ vì V12 đã hoàn tất; cần business transaction/sequence phù hợp.

Điều tiết tốc độ phải hiểu **tác dụng nghiệp vụ**, không chỉ “bỏ bớt messages cũ để nhẹ tải”.

## 22. Giám sát: biết hệ thật sự phục hồi hay chỉ gửi ít đi

Một hệ tốt phải đo **hành vi thành công và hàng đợi**, không chỉ số retries.

| Metric | Ý nghĩa |
| --- | --- |
| `nosql_batch_requests_sent_total` | Số API calls đi ra |
| `nosql_batch_operations_attempted_total` | Tổng operations trong các attempts, bao gồm gửi lại |
| `nosql_batch_operations_confirmed_total` | Số thao tác xác nhận theo API contract |
| `nosql_batch_unprocessed_total` | Số ops trả lại chưa xử lý |
| `nosql_throttled_total` | Throttle/capacity signals được phân loại |
| `nosql_overload_ratio` | Tỷ lệ requests/operations có overload |
| `nosql_retry_amplification` | Attempts per logical operation |
| `nosql_inflight_requests` | Số calls đang hoạt động |
| `nosql_admission_wait_p95_ms` | Chờ token/slot |
| `nosql_queue_depth` | Lượng chờ |
| `nosql_oldest_pending_age_s` | Độ trễ của item đang chờ lâu nhất |
| `nosql_rate_limit_credits_per_sec` | Hạn mức đang áp |
| `nosql_circuit_state` | CLOSED/OPEN/HALF_OPEN |
| `nosql_unknown_outcomes_total` | Mất response/outcome cần đối soát |
| `nosql_goodput_ops_per_sec` | Operations có ý nghĩa nghiệp vụ hoàn thành |
| `nosql_storage_latency_p95_p99` | Độ trễ call tới store |
| `nosql_job_completion_latency_p99` | End-to-end từ enqueue tới hoàn tất |
| `nosql_dlq_total` | Số operations terminal/quarantine |

Đây là **metric logic gợi ý ở ứng dụng**, không khẳng định SDK/CloudWatch/Prometheus đã có sẵn chính xác các tên này. Labels nên hữu hạn: `store`, `table/index` nếu cardinality cho phép, `operationType`, `errorCategory`, `outcome`. Không gắn raw user/tenant ID, key/PII hoặc full exception stack vào metric labels.

### 22.1. Đồ thị cần xem cùng nhau

```text
Time ->
  incoming ops/s
  confirmed goodput/s
  throttle ratio
  in-flight
  queue depth + oldest age
  p95/p99 service latency
  app/SDK retry rate
  adaptive rate/concurrency limit
```

Một controller có thể giảm in-flight và throttle ratio xuống, nhưng nếu oldest pending age vẫn tăng liên tục, **chưa khôi phục được SLO công việc**. Cần mở rộng capacity hoặc giảm nguồn sản xuất.

### 22.2. Log có ích

```text
jobId=job-42
batchId=batch-018
attempt=3
logicalOperations=25
sentOperations=4
confirmedOperations=3
unprocessedOperations=1
errorCategory=THROTTLED_PARTIAL
limitOpsPerSecond=200
inflight=5
nextRetryAt=...
outcome=PARTIAL
```

Không log raw payload/credentials; job/batch IDs cần policy truy cập và retention. Nếu error category UNKNOWN, log cần phân biệt nó với THROTTLED_PARTIAL để không đánh mất vấn đề đối soát.

## 23. Kịch bản thử nghiệm: storage bắt đầu throttle

Giả sử bảng NoSQL xử lý ổn định ~400 writes/s trên workload đang chạy. Bốn worker cùng nhập mỗi worker 150 writes/s:

```text
Offered load = 4 × 150 = 600 writes/s
Goodput capacity ~400 writes/s (giả định đo được)

Nếu không điều tiết:
  backlog tối thiểu tăng ~200 writes/s
  và retry có thể làm offered load còn lớn hơn.
```

Một policy thử nghiệm:

```text
Initial fleet budget = 300 writes/s
Observe window = 5 seconds
Healthy window count before increase = 3
Overload response -> cut rate by 30%
Healthy window -> increase cautiously (ví dụ +20 ops/s)
Max in-flight batch calls = 16 fleet budget
Per-job queue = bounded, durable
Retry cap = 6 app attempts
Retry backoff cap = 2s, full jitter
Overall batch deadline = 10s
```

Con số minh họa để xây test; không phải cấu hình mặc định của bất cứ sản phẩm nào. Nếu SDK retries đã tốn phần đáng kể deadline, giảm application attempts. Nếu từng batch 25 writes tốn WCU biến động, phải dùng capacity-weighted budget.

### 23.1. Quan sát kết quả thử nghiệm

| Giai đoạn | Mong đợi | Dấu hiệu cần sửa |
| --- | --- | --- |
| Tải dưới capacity | Throttle thấp, queue ổn định | Latency cao dù load thấp: query/pool/GC |
| Bắt đầu quá tải | Controller giảm rate/concurrency có giới hạn | Retry tăng mà offered load không giảm |
| Tải đã giảm | Goodput ổn định, pending giảm | Chỉ throttle giảm, pending age vẫn tăng |
| Phục hồi | Tăng limit từ từ, không spike | Controller tăng ngay quá nhanh, lại 429 |
| Lỗi node/partition | Phân loại đúng UNKNOWN/transient | Retry mù writes và duplicate/overwrite |
| Backfill cùng user traffic | Reserved capacity cho user | Job nền làm user p99 vượt SLO |

### 23.2. Không dùng mỗi CPU để autoscale

DB throttling có thể xuất hiện khi app CPU rất thấp (do app đang chờ I/O), và autoscaler theo CPU sẽ không thấy vấn đề. Ngược lại, CPU app cao do JSON serialization không có nghĩa DB cần tăng capacity. Cần quan sát **queue/goodput/error/DB metrics** phù hợp từng tài nguyên.

## 24. Kiểm thử đơn vị và fault injection

Trọng tâm của bài không chỉ là “retry eventually succeeds”, mà là **không tạo thêm tải không kiểm soát và không phá dữ liệu**.

| Kịch bản | Thiết lập | Kỳ vọng |
| --- | --- | --- |
| Token bucket đủ credits | Gửi trong quota | Được nhận |
| Token bucket hết credits | Rate thấp, burst cao | Đợi có deadline hoặc trả RETRY_LATER |
| Semaphore đầy | In-flight max=2, có 3 calls | Call thứ ba không vượt slots |
| Queue đầy | Producer vượt service lâu dài | Reject/pause/durable handoff, không OOM |
| BatchWrite partial | 25 ops, 5 UnprocessedItems | Retry đúng 5, không gửi lại 20 |
| BatchGet partial | 20 keys, 3 UnprocessedKeys | Không coi 3 keys là NOT_FOUND |
| Error validation | Key/schema sai | Terminal/quarantine, không retry |
| SDK throttle | Transient overload, retry policy | Bounded retries/backoff, giảm demand |
| HTTP timeout sau gửi | Server đã commit, response mất | Outcome UNKNOWN; không retry destructive write mù |
| Retry exhaustion | Pending không rỗng sau 6 attempts | PARTIAL có durable pending |
| Jitter nhiều workers | 100 workers bị throttle cùng lúc | Retry times được giãn, không đồng pha hoàn toàn |
| Adaptive AIMD | 429/throttle ratio tăng | Giảm nhanh, tăng chậm sau recovery |
| Hot partition | 90% requests cùng key | Per-key limiter, không throttle nhầm toàn bộ |
| Global fleet | 10 JVMs có local limiter | Tổng tải nằm trong fleet budget |
| Redis INCR | ACK mất sau increment | Không làm tăng counter hai lần |
| Cassandra timeout | Một số replicas có thể đã ghi | Không kết luận write chưa thực hiện |
| MongoDB version conflict | Writer V12 trước retry V11 | Không ghi ngược |
| Neo4j write callback retry | Side effect ngoài DB | Không publish trùng |
| Search bulk HTTP 200 + item 429 | Một số items bị reject | Retry đúng retryable failed items |
| Per-tenant fairness | Tenant A burst, B tương tác | B không bị starvation |
| Client cancellation | Cancel khi request đang chạy | Không coi remote writes đã rollback |
| Crash lúc pending | Worker restart | Recover không làm mất/nhân hiệu ứng nghiệp vụ |
| Long overload | 10 phút không phục hồi | Queue age alert/DLQ phù hợp; không chờ vô hạn |
| Rate controller oscillation | Recovery–throttle liên tục | Cooldown/hysteresis làm giảm dao động |

### 24.1. Test theo script cho partial response

```text
Given:
  request [A,B,C,D,E]
  attempt 1: unprocessed [B,E]
  attempt 2: unprocessed [E]
  attempt 3: unprocessed []
When:
  controlled retry chạy
Then:
  sent attempts = [A,B,C,D,E] -> [B,E] -> [E]
  logical operations = 5
  confirmed operations = 5
  completed = true
  backoff invoked giữa attempts 1/2 và 2/3
  không gửi lại A,C,D sau attempt 1
```

### 24.2. Test controller bằng fake clock

Để tránh flaky tests, tách `Clock/Ticker` hoặc `System.nanoTime` thành interface testable trong implementation thật. Unit test token refill/AIMD bằng fake clock, không dựa `Thread.sleep(1000)`; test integration mới dùng timing/backpressure thực.

### 24.3. Fault injection cho timeout sau commit

```text
Given:
  Product V7 write đã commit
  response bị chặn trên mạng
  Writer B commit V8
When:
  Worker A muốn retry V7
Then:
  Không overwrite V8 nếu domain yêu cầu version monotonic
  Outcome A được reconcile/mark UNKNOWN
  Không publish completed event sai
```

Chỉ chạy fault injection trên môi trường test/staging được phép, không cố tạo dữ liệu hỏng trong production.

## 25. Những sai lầm phổ biến

1. **Retry ngay khi bị throttle.** Làm tăng áp lực vốn đang quá tải.
2. **Tăng threads để chữa pool/storage saturation.** Có thể làm p99 và timeout tệ hơn.
3. **Chỉ giới hạn concurrency, không giới hạn rate.** Calls rất nhanh vẫn vượt quota.
4. **Chỉ giới hạn rate, không giới hạn in-flight.** Calls chậm tích tụ thành hàng trăm requests.
5. **Gộp mọi errors thành “retryable”.** Validation và conflicts không tự được sửa.
6. **Dùng HTTP status 429 làm tín hiệu duy nhất.** DynamoDB và native drivers có taxonomy khác.
7. **Retry toàn bộ batch sau partial response.** Gửi lại operations đã hoàn thành.
8. **Coi timeout sau gửi là “không commit”.** Có thể duplicate hoặc overwrite.
9. **Không kiểm tra kết quả từng item của bulk.** HTTP success có thể có partial errors.
10. **Không có backoff hoặc không có jitter.** Thundering herd.
11. **Có maxAttempts nhưng không có tổng deadline.** SDK timeout × app retries kéo dài vô hạn theo SLA.
12. **SDK retry và app retry chồng nhiều tầng.** Retry amplification khó kiểm soát.
13. **Không có durable pending/reconciliation.** JVM crash làm mất batch chưa xử lý.
14. **Cho rằng token bucket giải quyết hot partition.** Quota toàn bảng khác phân phối theo key.
15. **Lấy batch count làm thay cho actual capacity units/bytes.** Công việc mỗi request không đồng nhất.
16. **Dùng Cassandra BATCH để tăng bulk throughput không có căn cứ.** Có thể làm coordinator nóng.
17. **Dùng Redis pipeline và tưởng mọi lệnh atomic.** Cần hiểu command replies/transactions.
18. **Coi Redis MOVED/ASK là server overload.** Chúng phục vụ routing.
19. **Đưa dữ liệu đã xóa/bị thu hồi vào retry queue rồi ghi lại.** Cần version/tombstone guard.
20. **Tăng số workers theo backlog khi bottleneck là storage.** Autoscaling làm tăng tải.
21. **Cho rate limiter per HTTP request.** Mỗi request tạo quota riêng, không có hiệu lực tổng.
22. **Có queue không giới hạn.** Giữ mọi lỗi trong RAM, cuối cùng OOM.
23. **Dùng Reactor limitRate như ops-per-second limiter.** Chỉ là demand/backpressure policy.
24. **Gọi Thread.sleep trên event loop.** Chặn I/O cho các requests khác.
25. **Không biết thành công đo theo ACK hay business effect.** Goodput bị thổi phồng.
26. **AIMD tăng quá nhanh hoặc giảm mọi thông số cùng lúc.** Oscillation hoặc mất throughput.
27. **Không có per-tenant fairness.** Một job nền chiếm hết capacity.
28. **Dùng error rate trung bình che đuôi p99.** Nhóm keys nhỏ vẫn có thể đói dài.
29. **Không bảo vệ version khi replay Put/Delete.** Late retry phá trạng thái mới.
30. **Không xem queue age khi throttle giảm.** Có thể SLO vẫn đang thất bại.

## 26. Bài tập thực hành

**Bối cảnh:** Java service đồng bộ 200.000 Product records: MongoDB là source, Redis cache, Cassandra giữ activity theo key và Neo4j lưu quan hệ; một nhánh indexer cũng ghi vào DynamoDB/Search. Worker chạy song song và nhận signals quá tải. Nhiệm vụ không chỉ tăng tốc import mà phải giữ source version, tránh duplicate và đạt SLO completion.

### Bài tập A — Phân loại phản hồi

Cho các phản hồi:

```text
A. DynamoDB BatchWriteItem:
   HTTP 200, UnprocessedItems=5/25.

B. MongoDB:
   duplicate key khi insert.

C. Cassandra:
   WriteTimeout sau khi request đã gửi.

D. Elasticsearch bulk:
   HTTP 200, 1 item 429, 1 item mapping error.

E. Redis:
   MOVED đến node cluster khác.

F. Neo4j:
   write transaction transient error.
```

Với từng trường hợp, xác định có phải **capacity overload** hay không, có subset rõ ràng hay outcome UNKNOWN, và khi nào retry được. Đề xuất telemetry và policy phân loại của đúng driver/version.

### Bài tập B — Thiết kế gate và retry Java

Xây một `BatchDispatcher` Java 17 gồm:

- Shared TokenBucket theo resource và cost per request.
- Semaphore/Bulkhead với queue wait deadline.
- Max request/bytes/batch validation.
- Full jitter exponential backoff.
- Retry đúng subset xác nhận chưa xử lý.
- Phân loại transient/terminal/unknown outcome.
- Metrics attempts, pending, confirmed, queue age, p95/p99.
- Durable job state sau partial response.

Viết unit tests bằng fake clock, injected fake storage client và assertions trên chuỗi batch sizes/IDs gửi qua mạng.

### Bài tập C — Tính capacity và concurrency

Một bảng xử lý trung bình 800 write units/s. Trung bình mỗi operation cần 2 units; một index phụ cũng có chi phí đáng kể. API dự kiến gửi 1.000 operations/s.

1. Vì sao gửi 1.000 ops/s có thể vượt capacity dù số batch chỉ 40/s?
2. Nếu 100 req/s và latency trung bình 80 ms, dùng Little's Law ước lượng concurrency tối thiểu ở trạng thái ổn định.
3. Nếu latency p99 tăng lên 2 giây, có nên tăng concurrent requests ngay?
4. Đề xuất quota per-job/per-tenant và rate adaptation, nêu cần đo thêm loại capacity nào.

### Bài tập D — Thiết kế AIMD

Tạo controller có `minLimit=4`, `maxLimit=64`:

- Khi overload ratio vượt 5% trong một cửa sổ đánh giá, giảm multiplicative.
- Khi khỏe liên tiếp ba cửa sổ, tăng additive.
- Có cooldown/hysteresis.
- Không tăng ngay trong khi queue latency/p99 vượt ngân sách.
- So sánh điều chỉnh **rate** với điều chỉnh **in-flight concurrency**.

Mô phỏng 10 phút load tăng giảm. Vẽ limit, throttle ratio, goodput và queue age, giải thích dao động.

### Bài tập E — Phân biệt partial và unknown

Batch 25 writes:

```text
Attempt1: 20 processed, 5 unprocessed
Attempt2: server có thể xử lý 3/5 nhưng response mất
Attempt3: worker restart
```

Nêu chính xác thông tin **biết chắc**, **chưa biết** và policy phục hồi. Thiết kế operation IDs/version guard để không replay 20 operations đã xác nhận và không ghi đè bản mới khi đối soát 5 operations có kết quả chưa rõ.

### Bài tập F — Per-key ordering và hot partition

Một Product có V8/V9/V10 trong queue; V9 bị throttle, V10 áp trước. Retry V9 sau 15 giây.

- Khi nào có thể bỏ V9 an toàn, khi nào phải replay delta?
- Dùng conditional update/version ở MongoDB và một store thứ hai ra sao?
- Nếu 90% writes dồn một tenant hot key, điều tiết theo tenant/key khác global limiter thế nào?
- Làm sao không để tenant khác bị starvation?

### Bài tập G — Reactor backpressure và worker scale

Triển khai consumer đọc event bằng Reactor:

1. Dùng `flatMap` có giới hạn concurrency.
2. Áp rate gate thực sự, không chỉ `limitRate`.
3. Dùng bounded queue hoặc broker demand control.
4. Thêm retry policy cho read vs write, có cancellation/deadline.
5. Mô phỏng storage throttle kéo dài và consumer scale-out.
6. Đo offered load, goodput, pending age và retry amplification.

Giải thích vì sao worker autoscaling dựa duy nhất trên queue depth có thể tạo retry storm.

### Bài tập H — Kiểm thử vận hành

Trên staging, tạo ba mức tải: dưới quota, gần quota và vượt quota. Mỗi mức chạy ít nhất một kịch bản với 429/throttling, partial success và timeout after commit. Kiểm tra:

- Không có mất event, duplicate business effect hoặc stale overwrite.
- Queue/deadline có giới hạn.
- Backoff có jitter và không đồng pha.
- Goodput phục hồi sau khi giảm tải.
- Cảnh báo bật khi pending age/p99 vượt SLO.
- Chuyển PARTIAL/UNKNOWN sang COMPLETED có **bằng chứng**.

**Tiêu chí chấm:** Bài làm phải chứng minh **throttle feedback dẫn tới giảm offered load**, giữ **progress theo từng operation**, tách **partial xác định** và **unknown**, không retry terminal lỗi, có **version/idempotency guard**, và đo **business goodput + queue age** thay vì chỉ số attempts.

## 27. Checklist trước khi bật batch ingestion ở production

- [ ] Đã xác định storage capacity/resource bottleneck từ metrics thật, không chỉ nhìn exception.
- [ ] Đã phân biệt overload, terminal validation, conflict, transient failover và timeout outcome unknown.
- [ ] Batch size/count/bytes/estimated capacity đáp ứng giới hạn API.
- [ ] Gộp requests không làm mất operation identity, sourceVersion và correlation.
- [ ] Có shared rate limiter và in-flight bulkhead; không tạo limiter mới cho mỗi HTTP request.
- [ ] Có bounded/durable queue, policy reject/pausing/priority khi đầy.
- [ ] Rate budget được chia hợp lý theo instance, store/table/index và tenant.
- [ ] Có chính sách xử lý hot partition/hot key và fairness.
- [ ] Retry chỉ phần đã được **response rõ ràng** đánh dấu chưa xử lý.
- [ ] Xác minh per-item result của bulk/API phù hợp.
- [ ] Có exponential backoff + jitter, attempt cap và tổng deadline.
- [ ] Khi provider có retry hint hợp lệ, có policy tôn trọng trong deadline.
- [ ] SDK retry và application retries được thống kê chung để tránh amplification.
- [ ] Không retry validation, authorization hay business conflict như lỗi quá tải.
- [ ] Timeout sau khi gửi được coi có thể UNKNOWN; có idempotency/reconciliation.
- [ ] Conditional version/CAS/operation ledger ngăn ghi ngược khi retry muộn.
- [ ] Không dùng Cassandra logged batch làm throughput optimization mặc định.
- [ ] Redis pipeline và các operations không idempotent được xử lý đúng response/replay semantics.
- [ ] Reactive Streams backpressure không bị hiểu nhầm là request-per-second limiter.
- [ ] Không sleep/block event-loop; hạn chế driver pool, heap và buffer.
- [ ] AIMD/adaptive control có bounds/cooldown/hysteresis; có thể rollback cấu hình.
- [ ] Rate limit không bị bypass ở các code paths khác (HTTP, workers, scheduled jobs).
- [ ] Có quan sát goodput, offered load, retry amplification, throttle ratio, p95/p99 và queue age.
- [ ] Có cảnh báo starvation, DLQ và oldest pending age, không chỉ lỗi trung bình.
- [ ] Không ACK queue trước khi có durable handoff hoặc confirmed completion đúng contract.
- [ ] Client cancellation không được diễn giải thành DB write rollback.
- [ ] Có test partial response, missing ACK, duplicate, stale version và concurrent writers.
- [ ] Có fault/load test quá tải kéo dài, hồi phục và sự cố node/partition.
- [ ] Không phát “job completed” khi còn pending/unknown operations.
- [ ] Có quy trình vận hành để tăng capacity, sửa partition keys/index/query hoặc giảm nguồn tải khi throttle kéo dài.

**Tiêu chí hoàn thành:** Khi một NoSQL store trả tín hiệu quá tải trong lúc Java xử lý batch, bạn phải trả lời được **(1)** tín hiệu nào là throttling thật và phần nào đã xử lý, **(2)** vì sao cần phối hợp rate limiter, concurrency gate, queue và backoff, **(3)** retry subset/UNKNOWN outcome được xử lý ra sao mà không làm sai dữ liệu, **(4)** điều khiển tải được điều chỉnh theo capacity/partition/tenant thế nào và **(5)** metrics/fault tests nào chứng minh goodput, pending age và tính đúng đắn thực sự cải thiện. Nếu chỉ tăng retries hoặc thread count mà không chứng minh được năm điều đó, hệ thống chưa có chiến lược điều tiết tốc độ an toàn.

