# Concurrent access, cập nhật trùng và dữ liệu cache cũ

> **Chương:** Cache và Redis  
> **Module:** VALIDATION_TESTING_SCOPE_INTEGRATION_TEST  
> **Bối cảnh:** Học thiết kế kiểm thử tích hợp để xác minh tương tác thật giữa API, service, database, messaging và phụ thuộc bên ngoài; thực hành JUnit, Spring TestContext, Testcontainers, fixture, transaction và cô lập dữ liệu để tạo bộ test ổn định trong CI.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích nguyên nhân và hậu quả của **cache stampede**, **lost update**, **duplicate command**, **stale read** và **stale repopulation** trong hệ thống nhiều request/instance.
2. Phân biệt **PostgreSQL là nguồn sự thật (source of truth)** với **Redis là lớp tăng tốc đọc**; hiểu TTL và invalidation không phải cơ chế bảo đảm nhất quán tuyệt đối.
3. Thiết kế **cache-aside**, chống stampede, kiểm soát request trùng bằng business key và transaction database, xử lý write-after-invalidate race bằng **generation/version fencing** khi phù hợp.
4. Đánh giá các phương pháp **SET NX PX**, token lock, Lua compare-and-delete, single-flight, optimistic locking, DB unique constraint và transaction sau commit, cùng giới hạn của từng phương pháp.
5. Viết integration test bằng **JUnit Jupiter, Spring TestContext, Testcontainers PostgreSQL/Redis, JdbcTemplate và StringRedisTemplate** để kiểm chứng state thật, TTL, cache hit/miss, lỗi cạnh tranh và cleanup.
6. Xác định giới hạn của kiểm thử một instance, cách điều khiển interleaving bằng latch/barrier thay vì sleep, và cách đưa các scenario khó tái hiện vào CI ổn định.

## 1. Một API trả đúng dữ liệu chưa chứng minh cache đúng

Giả sử Inventory Service cung cấp:

~~~http
GET /v1/stock/SKU-42
POST /v1/reservations
Content-Type: application/json

{"orderId":"ORD-42","sku":"SKU-42","quantity":2}
~~~

**GET** được tăng tốc bằng Redis. **POST** dùng PostgreSQL transaction để giảm available và ghi reservation. Khi một người kiểm tra thủ công, mọi thứ có thể trông đúng:

1. Stock có **available=3**.
2. GET đầu trả 3 và làm nóng cache.
3. POST giữ 2, PostgreSQL chuyển stock thành 1.
4. Service xóa cache key.
5. GET sau trả 1.

Nhưng trong thực tế nhiều request diễn ra đồng thời. Có thể xảy ra:

- Hai request giữ hàng cùng **orderId** dẫn đến ghi trùng hoặc giảm stock hai lần.
- Hai request khác **orderId** cùng nhìn thấy available=1 và đều trừ hàng nếu code đọc-kiểm-tra-ghi không atomic.
- Một trăm GET cùng thấy Redis miss và đồng thời query PostgreSQL, gây **cache stampede**.
- Một GET đã đọc **giá trị cũ từ DB** nhưng chậm trước khi ghi cache; POST commit và xóa cache; GET cũ sau đó **SET lại dữ liệu cũ**.
- Một invalidation message qua Kafka bị trễ hoặc mất; các instance tiếp tục trả dữ liệu cache cũ.
- Một write cập nhật DB thành công nhưng Redis tạm thời mất kết nối, khiến cache vẫn cũ đến TTL.
- Hai event cập nhật giá trị đến không đúng thứ tự, sự kiện cũ ghi đè trạng thái mới.

Đây là những lỗi **liên quan nhưng không đồng nhất**. Cần phân biệt cơ chế, ranh giới transaction và bằng chứng cần kiểm thử trước khi chọn cách sửa.

## 2. Bản đồ trách nhiệm của PostgreSQL, Redis và ứng dụng

~~~mermaid
flowchart LR
    U[HTTP clients đồng thời] --> C[Inventory API]
    C --> Q[Stock Query Service]
    C --> W[Reservation Command Service]
    Q --> R[(Redis cache)]
    Q --> P[(PostgreSQL source of truth)]
    W --> P
    W -. Invalidate sau commit .-> R
    W -. Outbox/event nếu cần .-> K[(Kafka)]
    K -. Consumer cập nhật cache/projection .-> R
~~~

| Thành phần | Trách nhiệm | Không bảo đảm |
|---|---|---|
| **HTTP/controller** | Nhận request, validate, trả status và error code | Không tự chống race chỉ vì một request đã qua validation |
| **Application service** | Điều phối nghiệp vụ, cache policy, command/idempotency | Không thể commit PostgreSQL và Redis như một local ACID transaction |
| **PostgreSQL** | Transaction, UNIQUE/CHECK/FK, atomic conditional UPDATE, locks | Không tự invalid cache Redis |
| **Redis** | Lưu dữ liệu tạm, TTL, primitive atomic trên một Redis instance/primary | Không tự biết bản ghi PostgreSQL mới nhất |
| **Kafka/outbox** | Truyền sự kiện và xử lý bất đồng bộ khi được thiết kế | Không mặc định exactly-once side effect ở database đích |
| **Spring TestContext** | Dựng/cache ApplicationContext test, quản lý test infrastructure | Không tự cleanup DB, Redis hoặc broker |
| **Testcontainers** | Chạy dependency thực trong môi trường có kiểm soát | Không tự tạo ra race giữa hai request nếu test chỉ chạy tuần tự |

**Nguyên tắc ưu tiên:** Với nghiệp vụ giữ hàng, quyết định có được trừ stock và có ghi một reservation hợp lệ hay không phải được quyết định bằng **transaction/constraint của PostgreSQL**, không dựa vào available đọc từ Redis. Redis có thể cung cấp một thông tin **tham khảo** cho GET; nếu GET cần strong consistency, thiết kế đọc phải xác định rõ độ đảm bảo cần đạt.

## 3. Các loại lỗi cạnh tranh cần gọi đúng tên

### 3.1. Duplicate command: một ý định nghiệp vụ được gửi nhiều lần

Client gửi POST giữ hàng, server đã commit nhưng response bị mất. Client retry cùng **orderId**. Nếu code mỗi lần chỉ lấy stock rồi trừ:

~~~text
POST(orderId=ORD-42, quantity=2)
  → PostgreSQL commit reservation và giảm stock
  → HTTP response thất lạc
POST(orderId=ORD-42, quantity=2) lần hai
  → code lại giảm stock nếu không có idempotency
~~~

Đây là **duplicate command**, không phải cache stampede. Cần một **business idempotency key**, DB unique constraint, transaction và chính sách trả kết quả khi cùng key/payload; không nên giải quyết bằng cách tăng Redis TTL hay thêm @Cacheable.

### 3.2. Lost update hoặc oversell: hai ý định khác nhau tranh cùng tài nguyên

~~~text
Stock.available = 1

Request A: READ available=1
Request B: READ available=1
Request A: UPDATE available=0
Request B: UPDATE available=0

Hai request đều cho rằng đã giữ được một đơn vị.
~~~

Nếu code chỉ đọc entity, kiểm tra trong Java rồi ghi mà không có locking/version/conditional update, có thể mất cập nhật hoặc xác nhận giữ hàng vượt khả năng cung ứng. Cách chính xác thường dùng **atomic conditional SQL update**, optimistic lock hoặc pessimistic lock trong DB transaction.

### 3.3. Cache stampede: nhiều reader cùng tái tính một key

~~~text
Redis GET stock:SKU-42 → MISS
Redis GET stock:SKU-42 → MISS
Redis GET stock:SKU-42 → MISS
                ↓
  100 truy vấn cùng lúc đến PostgreSQL
                ↓
  Connection pool bị quá tải, latency tăng
~~~

Nếu key hết hạn hoặc bị invalid đồng thời, lượng reader của một hot key có thể dồn xuống DB. Redis vẫn có thể hoạt động bình thường; vấn đề nằm ở **đường xử lý cache miss**.

### 3.4. Stale read: trả giá trị cũ dù database đã mới

Ví dụ DB vừa commit available=1, Redis vẫn giữ available=3. Một GET lấy giá trị cache và trả **3**. Đây là **stale read**.

Staleness có thể được chấp nhận với mô tả sản phẩm ít quan trọng nhưng không được âm thầm dùng để quyết định **thanh toán, giữ hàng, giới hạn tín dụng hoặc phân quyền**. Mức độ chấp nhận phụ thuộc hợp đồng nghiệp vụ.

### 3.5. Stale repopulation: reader ghi dữ liệu cũ vào cache sau invalidation

~~~mermaid
sequenceDiagram
    participant R as Reader R
    participant C as Redis
    participant DB as PostgreSQL
    participant W as Writer W
    R->>C: GET stock:SKU-42 → MISS
    R->>DB: SELECT available → 3
    Note over R: Reader chậm trước khi SET
    W->>DB: UPDATE available=1, COMMIT
    W->>C: DEL stock:SKU-42
    R->>C: SET stock:SKU-42 = 3
    Note over C: Redis lại giữ giá trị CŨ
~~~

Đây là race **đọc trước – ghi sau**, còn gọi là **stale cache fill after invalidation**. Nhiều lập trình viên tưởng “write DB rồi DEL cache” đã loại được mọi stale read, nhưng một reader cũ đang chờ **vẫn có thể SET sau lệnh DEL**.

### 3.6. Out-of-order event: thông báo cũ đến sau thông báo mới

Khi cache được cập nhật qua Kafka:

~~~text
Event E1: stock.available=3, version=7
Event E2: stock.available=1, version=8

Consumer nhìn thấy E2 trước E1 do kiến trúc/tổ chức luồng.
Nếu SET mù quáng: Redis 1 → Redis 3 (sai).
~~~

Không mặc định Kafka đảo thứ tự record **trong cùng một partition**; Kafka bảo toàn thứ tự trong phạm vi partition được đọc đúng cách. Nhưng hệ thống có thể có nhiều topic/partition, retry, consumer parallel processing hoặc nguồn event khác khiến **thứ tự áp dụng vào cache** không theo version nghiệp vụ. Cần xem topology thực tế.

## 4. Cache-aside: điểm xuất phát và giới hạn của nó

### 4.1. Luồng đọc và ghi cơ bản

Với **cache-aside** (lazy loading):

~~~text
READ(key):
  value = Redis.GET(key)
  if value exists:
      return value
  value = PostgreSQL.SELECT(key)
  Redis.SET(key, value, ttl)
  return value

WRITE(command):
  BEGIN PostgreSQL transaction
  validate + UPDATE/INSERT
  COMMIT PostgreSQL transaction
  Redis.DEL(key)
~~~

**Lợi ích:** đơn giản, không cần Redis tham gia SQL transaction, cache chỉ chứa key được đọc. **Rủi ro:** miss stampede, reader stale fill, write commit xong nhưng invalidation fail, nhiều node/consumer không thống nhất thời điểm.

### 4.2. Không gọi Redis DEL trước khi commit như một quy tắc mặc định

Giả sử transaction update stock từ 3 xuống 1 **chưa commit**, writer xóa Redis ngay. Reader khác miss, query PostgreSQL theo isolation thông thường vẫn thấy **3**, rồi SET 3. Sau đó writer commit thành 1 mà **không invalid lần nữa** → cache cũ.

Vì vậy cách triển khai cache-aside phổ biến là **commit DB thành công rồi invalid cache**. Với Spring, có thể dùng after-commit callback hoặc event listener ở pha AFTER_COMMIT, nhưng vẫn phải xử lý khả năng crash hoặc Redis outage **giữa commit và DEL**.

### 4.3. AFTER_COMMIT cũng chưa tạo được ACID giữa PostgreSQL và Redis

~~~text
PostgreSQL COMMIT thành công
       ↓
Process crash / Redis timeout
       ↓
Cache key chưa bị xóa
~~~

Trong trường hợp này, DB đã đúng nhưng cache tiếp tục cũ cho đến TTL, retry/reconciliation hoặc một invalidation khác. Callback sau commit làm **thứ tự có chủ đích** nhưng không làm hai hệ thống trở thành một distributed transaction.

Đối với thay đổi có yêu cầu độ tin cậy cao, có thể ghi **transactional outbox** cùng transaction DB, rồi publisher gửi invalidation event với retry; consumer phải idempotent và chống event cũ áp dụng đè event mới. **TTL vẫn là một giới hạn tuổi thọ dự phòng**, không phải cam kết cập nhật ngay lập tức.

### 4.4. TTL chỉ giới hạn một dạng staleness

~~~text
SET stock:SKU-42 {"available":3} EX 30
~~~

TTL 30 giây có thể hạn chế thời gian một key tồn tại nếu không được làm mới. Nhưng:

- Reader đọc lại giá trị cũ và SET lại TTL có thể kéo dài thời gian sai.
- Nếu consumer ghi state cũ lặp lại, cache có thể tiếp tục sai dù từng key đều có TTL.
- TTL không ngăn double reservation hoặc lost update ở DB.
- Một lượng lớn key có TTL bằng nhau có thể đồng loạt hết hạn → stampede.
- Redis có cơ chế expire riêng; không nên dùng thời điểm key bị xóa chính xác theo từng mili-giây làm business clock.

**TTL là chính sách freshness/performance**, không phải biện pháp thay thế transaction và concurrency control.

## 5. Chống cập nhật trùng: xử lý ở database trước khi nghĩ đến Redis lock

### 5.1. Không dùng GET Redis để quyết định một lệnh đã xử lý hay chưa

Một cách sai:

~~~text
if Redis.GET("processed:ORD-42") == null:
    UPDATE stock
    INSERT reservation
    Redis.SET("processed:ORD-42", "done")
~~~

Hai request có thể cùng GET thấy null. Hoặc PostgreSQL đã commit nhưng Redis SET fail và client retry. Ngược lại, Redis SET thành công trước DB commit nhưng DB rollback sẽ làm hệ thống tưởng lệnh đã hoàn thành.

Redis có primitive atomic, nhưng một khóa **SET NX** đơn lẻ **không tự bảo đảm giao dịch với PostgreSQL**. Thứ tự commit, lỗi giữa các bước và thời điểm lock hết hạn phải được xét riêng.

### 5.2. Unique business key và một transaction là phòng tuyến chính

Schema PostgreSQL minh họa:

~~~sql
CREATE TABLE stock (
    sku VARCHAR(100) PRIMARY KEY,
    available INTEGER NOT NULL CHECK (available >= 0),
    version BIGINT NOT NULL DEFAULT 0
);

CREATE TABLE reservations (
    reservation_id UUID PRIMARY KEY,
    order_id VARCHAR(100) NOT NULL UNIQUE,
    sku VARCHAR(100) NOT NULL REFERENCES stock(sku),
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    status VARCHAR(20) NOT NULL
        CHECK (status IN ('RESERVED'))
);
~~~

**UNIQUE(order_id)** bảo vệ business key dưới concurrency, **CHECK(available>=0)** là phòng tuyến DB và **FK(sku)** ngăn reservation trỏ tới SKU không tồn tại. Tùy business contract, một order có thể có nhiều lines/SKU; lúc đó phải định nghĩa khóa idempotency phù hợp, ví dụ **UNIQUE(order_id, line_id)**, chứ không sao chép máy móc UNIQUE(order_id).

### 5.3. Atomic conditional UPDATE chống oversell

~~~sql
UPDATE stock
SET available = available - :quantity,
    version = version + 1
WHERE sku = :sku
  AND available >= :quantity
RETURNING available, version;
~~~

Đây là **một câu UPDATE có điều kiện chạy trong PostgreSQL**. Với các transaction concurrent cập nhật cùng row, database điều phối row lock và kiểm tra điều kiện theo quy tắc isolation; không phải hai request cùng lấy snapshot Redis rồi cùng giảm theo cách ngây thơ.

Nếu **không có row được cập nhật**, có thể SKU vắng mặt hoặc không đủ hàng. Service cần kiểm tra/ánh xạ theo hợp đồng; không mặc định mọi trường hợp trả cùng status. Nếu transaction sau đó INSERT reservation thất bại, việc UPDATE trước đó **phải rollback cùng transaction**.

### 5.4. Một quy trình command có thể kiểm tra được

~~~text
reserve(orderId, sku, quantity):
  BEGIN TRANSACTION PostgreSQL
    validate quantity
    INSERT reservation marker với UNIQUE(order_id)
      ON CONFLICT(order_id) DO NOTHING
    if marker không được tạo:
        load reservation hiện có
        if cùng request payload: trả kết quả đã có
        else: idempotency conflict
    UPDATE stock ... WHERE available >= quantity
    if không update được: throw → rollback cả marker
  COMMIT
  invalidate cache sau commit
  trả reservation result
~~~

**Đây là thuật toán tham khảo**, không phải code SQL có thể dán trực tiếp. Một bản hiện thực cần xử lý khi SKU không tồn tại (FK/404), transaction rollback khi lỗi, bảo vệ tính tương đương của payload, và không bắt exception unique trong transaction đã bị PostgreSQL đánh dấu aborted rồi tiếp tục truy vấn tùy tiện.

Hai yêu cầu khác nhau cần hai bài test:

| Scenario | Business key | Nguồn tranh chấp | Kết quả mong đợi |
|---|---|---|---|
| **Retry cùng một command** | Cùng orderId, cùng payload | Hai request hoặc event lặp | Một reservation, stock chỉ giảm một lần, response theo idempotency contract |
| **Hai khách tranh đơn vị cuối** | Hai orderId khác nhau, cùng SKU | Cùng stock row | Chỉ một request được giữ hàng nếu available=1 |

Không kiểm tra đủ hai scenario bằng một test “gửi POST hai lần tuần tự” và kết luận concurrent write đã an toàn.

### 5.5. Khác nhau giữa khóa Redis và constraint PostgreSQL

Một khóa Redis có thể giúp giảm lượng request cùng xử lý **theo cùng business key**, nhưng nên xem nó là **tối ưu phối hợp**, không phải nguồn duy nhất quyết định tính đúng đắn. Redis lock có thể hết hạn trước khi một transaction database hoàn tất; process có thể crash hoặc network partition.

**DB UNIQUE và atomic conditional UPDATE** vẫn cần khi dữ liệu cần chính xác. Nếu hệ thống dùng một distributed lock như một cơ chế correctness mạnh hơn, phải có bài toán **fencing token** được thực thi tại tài nguyên được bảo vệ, phân tích failover/clock/lease và trạng thái DB; một khóa Redis có thời hạn tự nó chưa đủ.

## 6. Cache stampede và cách giảm tải khi nhiều GET cùng miss

### 6.1. Single-flight trong một process

Một kỹ thuật là để **một request tải dữ liệu** cho một key trong khi request còn lại đợi kết quả tính toán của nó, ví dụ một map các **CompletableFuture** theo key:

~~~text
GET key:
  if cache HIT: return
  if inFlight[key] exists: wait on cùng future
  else:
      create inFlight[key]
      load DB một lần
      populate cache
      complete future
      remove inFlight[key]
~~~

Đây là **single-flight**: hữu ích để giảm truy vấn trùng trong cùng JVM. Nhưng nếu Inventory Service có năm pods, mỗi pod có map riêng và vẫn có thể cùng miss → vẫn có tối đa nhiều lần load. Single-flight **không phải distributed lock** và không giải quyết stale-fill race nếu writer đồng thời invalidation.

Trong Spring Cache, **@Cacheable(sync=true)** là một gợi ý đồng bộ hóa tải cache; mức độ hỗ trợ, phạm vi đồng bộ và semantics phụ thuộc **Cache implementation**. Không mặc định nó cung cấp mutex phân tán giữa nhiều pods hay bảo đảm atomic giữa PostgreSQL/Redis.

### 6.2. Lock cache-fill bằng SET NX PX

Redis cung cấp kiểu lệnh:

~~~redis
SET lock:stock:SKU-42 token-unique NX PX 5000
~~~

Nếu trả **OK**, caller nhận lease trong tối đa khoảng 5 giây theo thời gian server quản lý. Nếu lock đã tồn tại, không có OK, caller có thể:

- Poll cache lại với **backoff và timeout hữu hạn**.
- Chọn đọc trực tiếp DB sau deadline có kiểm soát khi cache chưa được làm nóng.
- Trả một lỗi/retry-after có chủ đích nếu hệ thống không thể đáp ứng tải.

**Không** để tất cả waiter cùng spin 1 ms rồi cùng query DB ở thời điểm cố định; như vậy chuyển stampede từ ngay lập tức thành stampede trễ.

### 6.3. Token giúp không xóa nhầm khóa của người khác

Một cách không an toàn:

~~~text
Client A lấy lock, lease hết hạn
Client B lấy lock mới
Client A chạy xong → DEL lock (xóa nhầm lock B)
~~~

Để release lease, nên **so sánh token và xóa trong một thao tác atomic**. Lua script Redis minh họa:

~~~lua
-- KEYS[1] = lock key; ARGV[1] = token do caller nắm giữ
if redis.call('GET', KEYS[1]) == ARGV[1] then
    return redis.call('DEL', KEYS[1])
end
return 0
~~~

Nếu dùng Redis Cluster, các key trong một Lua script phải thuộc cùng **hash slot** khi script tác động nhiều key. Với script chỉ có một key ở trên, vấn đề này không phát sinh.

**Quan trọng:** Compare-and-delete tránh xóa nhầm lock của B, nhưng **không làm công việc của A dừng lại** khi lease hết hạn. A vẫn có thể ghi kết quả cũ vào cache hoặc DB. Vì thế cache-fill lock nên kết hợp **version/generation validation**, và không dùng lease làm thay DB correctness.

### 6.4. Jitter TTL, negative cache và stale-while-revalidate

Các biện pháp khác:

| Cách | Tác dụng | Giới hạn/cần kiểm tra |
|---|---|---|
| **TTL jitter** | Phân tán thời điểm các key hết hạn | Không ngăn hot key miss đồng thời do invalidation |
| **Single-flight** | Gom cùng-key loads ở một process | Không phân tán qua nhiều pods |
| **SET NX PX cache-fill lock** | Giảm số loader trên nhiều instances khi lease phù hợp | Lease expiry, failover, stale-loader và waiter timeout |
| **Negative caching** | Cache “không tìm thấy” trong TTL ngắn, giảm penetration | Một SKU mới tạo có thể bị 404 cũ cho tới invalidation/TTL |
| **Stale-while-revalidate** | Trả stale hợp lệ theo policy và làm mới nền | Không phù hợp với dữ liệu yêu cầu chính xác tức thời |
| **Rate limit / concurrency cap** | Giới hạn truy vấn DB đồng thời | Có thể tăng latency/từ chối request |
| **Hot-key prewarm** | Giảm miss sau deploy hoặc TTL | Có thể làm nóng giá trị cũ nếu invalidation/ordering sai |

Đừng tự tuyên bố **stale-while-revalidate** phù hợp với việc quyết định có cho giữ hàng hay không. Nó có thể phù hợp với trang gợi ý hoặc thông tin trưng bày, trong khi lệnh reservation phải dựa vào PostgreSQL atomic update.

### 6.5. Giới hạn tài nguyên khi stampede vẫn xảy ra

Ngay cả sau khi thêm lock, cần quan sát:

- Redis GET/SET latency, hit/miss ratio và số key hot.
- Số loader active và số waiter theo key.
- Số connection đang dùng và waiting threads của HikariCP.
- PostgreSQL query time và các slow queries.
- Lease timeout, lock contention và số fallback DB reads.

Nếu lock holder bị lỗi trước khi SET cache, waiters cần **deadline**; nếu chỉ chờ không giới hạn, cache miss trở thành request treo. Khi fallback đọc DB, nên giới hạn concurrency để tránh dồn tải.

## 7. Race invalidation: tại sao DEL sau COMMIT vẫn chưa đủ?

### 7.1. Interleaving khiến cache cũ sống lại

Giả sử stock ở DB là 3 và cache đang miss:

| Thứ tự | Reader R | Writer W | PostgreSQL | Redis |
|---|---|---|---|---|
| T1 | GET miss | | available=3 | Không có key |
| T2 | SELECT → 3 | | available=3 | Không có key |
| T3 | Tạm dừng trước SET | UPDATE available=1; COMMIT | available=1 | Không có key |
| T4 | Đang dừng | DEL cache key | available=1 | Không có key |
| T5 | SET cache=3 | | available=1 | **Cache=3 sai** |
| T6 | GET khác HIT=3 | | available=1 | Vẫn sai đến invalidation/TTL |

Khi chạy tuần tự theo thứ tự **GET xong rồi POST xong**, race này không xuất hiện. Đó là lý do chỉ viết happy-path integration test không đủ.

### 7.2. Đổi thứ tự DEL/UPDATE không tự giải quyết

**DEL trước commit:** reader có thể miss, đọc DB chưa commit và SET state cũ.

**DEL sau commit:** reader cũ đã SELECT trước commit vẫn có thể SET sau DEL.

**DEL trước và sau commit:** giảm một số cửa sổ nhưng vẫn cần phân tích reader chậm vượt qua cả hai DEL; không tạo atomicity và còn có crash/failure gap. Các phương án double delete + delay cố định thường khó chứng minh đúng tuyệt đối và dễ flaky.

Nếu cần mức nhất quán mạnh, phải định nghĩa rõ **điểm tuyến tính hóa (linearization point)** hoặc lựa chọn đọc/ghi qua nguồn authoritative; không thể đạt strong consistency một cách miễn phí từ một cache-aside thiếu coordination.

### 7.3. Dùng generation/epoch để ngăn stale reader SET lại

Một phương án **giảm khả năng stale repopulation** là lưu thêm generation theo SKU trong Redis:

~~~text
stock:data:{SKU-42}   → JSON cached value
stock:epoch:{SKU-42}  → 7
~~~

Quy tắc:

1. Reader miss, đọc **epoch=e** trước khi tải dữ liệu từ PostgreSQL.
2. Reader query DB và chuẩn bị payload.
3. Reader chỉ SET cache **nếu epoch vẫn là e**, kiểm tra và SET trong **một Lua script atomic**.
4. Writer commit DB xong, **INCR epoch và DEL cache** trong một Lua script atomic.
5. Nếu writer thay đổi epoch trong lúc reader đang tải DB, reader cũ **không được SET** payload nữa; nó có thể retry/fallback DB theo chính sách có deadline.

**Tại sao script cần atomic?** Nếu code Java gọi **GET epoch** rồi **SET data** ở hai lệnh độc lập, writer vẫn có thể INCR/DEL giữa chúng. Lua script thực thi một nhóm thao tác atomically trong phạm vi Redis server/primary đó.

~~~lua
-- CACHE_FILL_IF_EPOCH_MATCH
-- KEYS[1] = data key, KEYS[2] = epoch key
-- ARGV[1] = JSON payload, ARGV[2] = epoch observed, ARGV[3] = TTL milliseconds
local current = redis.call('GET', KEYS[2])
if current == false then current = '0' end
if current ~= ARGV[2] then
    return 0
end
redis.call('PSETEX', KEYS[1], tonumber(ARGV[3]), ARGV[1])
return 1
~~~

~~~lua
-- INVALIDATE_AND_BUMP_EPOCH
-- KEYS[1] = epoch key, KEYS[2] = data key
redis.call('INCR', KEYS[1])
redis.call('DEL', KEYS[2])
return 1
~~~

Trong **Redis Cluster**, hai key dùng chung script phải nằm trong **cùng hash slot**. Cặp tên có **hash tag {SKU-42}** như ví dụ giúp chúng được hash chung. Nếu dùng các prefix/key builder khác, phải bảo đảm cả hai key có cùng tag theo đúng định dạng Redis Cluster.

### 7.4. Giới hạn của generation fencing

Phương pháp trên **ngăn một nhóm race cụ thể** khi Redis epoch được giữ nguyên và writer thực hiện bump:

- Reader lấy e=7, writer bump thành 8, reader sau đó không thể SET với e=7.
- Nếu reader SET trước khi writer bump, writer DEL sẽ loại dữ liệu đó ở bước invalidation.

Nhưng vẫn có ranh giới:

- **Khoảng từ PostgreSQL COMMIT đến Redis bump**: reader có thể thấy cache cũ. Đây là consistency window giữa hai hệ thống.
- **Redis outage sau COMMIT**: bump/invalidation thất bại, epoch không phản ánh lần ghi; cần TTL, durable outbox/retry hoặc fallback đọc DB.
- **Epoch key bị expire hoặc evict/reset**: generation có thể quay về một giá trị cũ; reader cũ có thể vô tình vượt check. Không TTL epoch tùy tiện nếu còn reader in-flight, và phải thiết kế lifecycle/memory cho số lượng keys lớn.
- **Redis failover và persistence/replication**: nếu một thao tác đã được ứng dụng coi là thành công nhưng không được giữ lại sau failover, fencing cũng có thể mất tác dụng. Không tuyên bố Redis script tạo transaction distributed bền vững với PostgreSQL.
- **Reader đã nhận payload cũ trước khi invalidation**: fencing chỉ bảo vệ SET, không tự sửa response đã được gửi.

Để bảo vệ correctness cấp dữ liệu, **database version (monotonically increasing)** và DB transaction là quan trọng. Với lệnh nghiệp vụ cần strong consistency, bỏ qua cache hoặc dùng một giao thức phối hợp có bảo đảm được phân tích chính thức.

### 7.5. So sánh version trong payload cũng cần thiết

Một cached payload có thể chứa:

~~~json
{
  "sku": "SKU-42",
  "available": 1,
  "version": 8
}
~~~

Khi nhận event khác thứ tự, chỉ cập nhật cache nếu **incomingVersion >= currentVersion** theo quy tắc cần thiết. Kiểm tra và update phải atomic trong Redis, ví dụ Lua script hoặc một cấu trúc dữ liệu/primitive phù hợp.

**Chú ý:** Nếu xóa payload version 8 đi rồi event version 7 đến, một phép “SET nếu key vắng mặt” vẫn có thể ghi version 7. Có thể cần **high-watermark/tombstone** lưu version mới nhất ngay cả khi xóa data key, tương tự generation. Không dùng version trong payload rồi cho rằng mọi ordering race đã được giải quyết khi payload bị DEL/expire.

## 8. Ví dụ Spring Boot: đọc stock qua Redis nhưng giữ PostgreSQL authoritative

### 8.1. Hợp đồng và giới hạn nhất quán

Ta xây một ứng dụng minh họa:

~~~http
GET /v1/stock/{sku}
POST /v1/reservations
~~~

**GET /v1/stock/{sku}** phục vụ thông tin tồn kho mang tính tham khảo, chấp nhận **bounded staleness** theo chính sách cache/TTL và invalidation. Response:

~~~json
{"sku":"SKU-42","available":3,"version":7}
~~~

**POST /v1/reservations** thực hiện transaction trong PostgreSQL; Redis không được dùng để phán quyết có đủ hàng hay không. Khi POST thành công, DB tăng version và gửi invalidation sau commit.

Trong dự án cần **strong read-after-write** ngay cả khi Redis vừa mất kết nối, endpoint GET không nên hứa chắc “đọc mới nhất” chỉ bằng cache-aside. Có thể bypass Redis cho truy vấn quan trọng hoặc chọn một cơ chế nhất quán được đặc tả rõ. Bài này ưu tiên minh họa cách **giảm staleness và test đúng giới hạn**, không tuyên bố hai hệ thống đã đạt linearizability.

### 8.2. Schema database và fixture

~~~sql
CREATE TABLE stock (
    sku VARCHAR(100) PRIMARY KEY,
    available INTEGER NOT NULL CHECK (available >= 0),
    version BIGINT NOT NULL DEFAULT 0
);

CREATE TABLE reservations (
    reservation_id UUID PRIMARY KEY,
    order_id VARCHAR(100) NOT NULL UNIQUE,
    sku VARCHAR(100) NOT NULL REFERENCES stock(sku),
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    status VARCHAR(20) NOT NULL
        CHECK (status = 'RESERVED')
);
~~~

Schema trên được giả định tạo bởi **Flyway/Liquibase migration thật**, không phải JUnit tự tạo bảng trước mỗi method. Trong hệ thống thật, reservation có thể có nhiều order lines và business key khác; hãy chỉnh unique constraint cho phù hợp.

### 8.3. Key namespace và payload

~~~text
stock:data:{SKU-42}   → {"sku":"SKU-42","available":3,"version":7}
stock:epoch:{SKU-42}  → "11"
~~~

Với Redis Cluster, cặp key có cùng hash tag **{SKU-42}** để Lua script tác động được cả hai key trong cùng slot. Nếu dự án không dùng Redis Cluster, quy ước key này vẫn hữu ích để định danh và cleanup.

**Không dùng một khóa tổng hợp như "stock" chứa toàn bộ catalogue** nếu mọi lần thay một SKU phải invalid một payload cực lớn. Thiết kế key phải gắn với đơn vị invalidation, số lượng keys, memory budget và yêu cầu query.

### 8.4. Record và read-through cache với kiểm tra generation

Ví dụ Java dưới đây dùng **Spring Boot 3.x, Spring Data Redis, Spring JDBC, Jackson**. Cần các starter, Redis connection và PostgreSQL datasource phù hợp. Những lớp nằm trong cùng package hoặc được import theo cấu trúc dự án.

~~~java
import java.util.List;

import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.data.redis.core.script.DefaultRedisScript;
import org.springframework.stereotype.Service;
import org.springframework.web.server.ResponseStatusException;
import org.springframework.http.HttpStatus;

record StockSnapshot(String sku, int available, long version) {}

@Service
class StockReadCache {
    private static final String FILL_IF_EPOCH_MATCH = """
        local current = redis.call('GET', KEYS[2])
        if current == false then current = '0' end
        if current ~= ARGV[2] then return 0 end
        redis.call('PSETEX', KEYS[1], tonumber(ARGV[3]), ARGV[1])
        return 1
        """;

    private static final String INVALIDATE_AND_BUMP = """
        redis.call('INCR', KEYS[1])
        redis.call('DEL', KEYS[2])
        return 1
        """;

    private static final DefaultRedisScript<Long> FILL_SCRIPT =
        new DefaultRedisScript<>(FILL_IF_EPOCH_MATCH, Long.class);

    private static final DefaultRedisScript<Long> INVALIDATE_SCRIPT =
        new DefaultRedisScript<>(INVALIDATE_AND_BUMP, Long.class);

    private static final long CACHE_TTL_MILLIS = 30_000;

    private final StringRedisTemplate redis;
    private final JdbcTemplate jdbc;
    private final ObjectMapper json;

    StockReadCache(StringRedisTemplate redis,
                   JdbcTemplate jdbc,
                   ObjectMapper json) {
        this.redis = redis;
        this.jdbc = jdbc;
        this.json = json;
    }

    static String dataKey(String sku) {
        return "stock:data:{" + sku + "}";
    }

    static String epochKey(String sku) {
        return "stock:epoch:{" + sku + "}";
    }

    StockSnapshot loadFromDb(String sku) {
        var rows = jdbc.query(
            """
            SELECT sku, available, version
            FROM stock
            WHERE sku = ?
            """,
            (rs, index) -> new StockSnapshot(
                rs.getString("sku"),
                rs.getInt("available"),
                rs.getLong("version")
            ),
            sku
        );
        return rows.stream().findFirst().orElseThrow(() ->
            new ResponseStatusException(
                HttpStatus.NOT_FOUND, "SKU not found"
            )
        );
    }

    StockSnapshot find(String sku) {
        for (int attempt = 0; attempt < 3; attempt++) {
            String hit = redis.opsForValue().get(dataKey(sku));
            if (hit != null) {
                return decode(hit);
            }

            String observedEpoch =
                redis.opsForValue().get(epochKey(sku));
            if (observedEpoch == null) {
                observedEpoch = "0";
            }

            StockSnapshot fromDb = loadFromDb(sku);
            if (installIfEpochMatches(sku, observedEpoch, fromDb)) {
                return fromDb;
            }
            // Writer đã đổi generation: không SET bản cũ.
            // Lặp lại trong giới hạn rồi fallback DB.
        }

        return loadFromDb(sku);
    }

    // Package-private để bài integration test dựng interleaving xác định.
    boolean installIfEpochMatches(String sku,
                                  String observedEpoch,
                                  StockSnapshot view) {
        Long installed = redis.execute(
            FILL_SCRIPT,
            List.of(dataKey(sku), epochKey(sku)),
            encode(view),
            observedEpoch,
            String.valueOf(CACHE_TTL_MILLIS)
        );
        return Long.valueOf(1).equals(installed);
    }

    void invalidateAfterCommit(String sku) {
        Long result = redis.execute(
            INVALIDATE_SCRIPT,
            List.of(epochKey(sku), dataKey(sku))
        );
        if (!Long.valueOf(1).equals(result)) {
            throw new IllegalStateException(
                "Redis invalidation not confirmed for " + sku
            );
        }
    }

    private String encode(StockSnapshot view) {
        try {
            return json.writeValueAsString(view);
        } catch (JsonProcessingException e) {
            throw new IllegalStateException(
                "Cannot serialize stock snapshot", e
            );
        }
    }

    private StockSnapshot decode(String value) {
        try {
            return json.readValue(value, StockSnapshot.class);
        } catch (JsonProcessingException e) {
            throw new IllegalStateException(
                "Invalid cached stock snapshot", e
            );
        }
    }
}
~~~

**Giải thích từng phần:**

1. **dataKey** chứa payload với TTL. **epochKey** lưu generation dùng để phát hiện một lần invalidation đã xảy ra trong lúc reader đang nạp DB.
2. Reader miss, đọc generation, tải DB, dùng Lua **kiểm tra generation và SET** trong cùng thao tác Redis.
3. Writer sau khi commit gọi Lua **INCR generation và DEL payload** trong cùng thao tác Redis.
4. Nếu reader bị writer vượt qua, **FILL_SCRIPT** trả **0**; reader retry có giới hạn, không SET snapshot cũ.
5. Sau ba lần không thể cài cache, ví dụ chọn **đọc DB trực tiếp** để tránh retry vô hạn. Đây là một chính sách minh họa; hệ thống thực có thể áp dụng circuit breaker/backpressure.

**Không diễn giải sai:** Service này **không** bảo đảm ngay sau DB commit mọi GET đều thấy version mới. Vẫn có khoảng trước after-commit invalidation, Redis outage và vấn đề Redis failover. **Redis GET lỗi** hoặc **cached JSON hỏng** ở ví dụ đang ném exception; production cần định nghĩa rõ fail-open (bypass cache để đọc DB) hay fail-closed, log/circuit breaker, retry và xử lý dữ liệu cache hỏng an toàn theo nghiệp vụ.

### 8.5. Controller chỉ trả snapshot, không tự ghi cache

~~~java
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/v1/stock")
class StockController {
    private final StockReadCache cache;

    StockController(StockReadCache cache) {
        this.cache = cache;
    }

    @GetMapping("/{sku}")
    StockSnapshot find(@PathVariable String sku) {
        return cache.find(sku);
    }
}
~~~

Controller dùng đường HTTP thực, còn **StockReadCache** giải quyết chính sách cache-aside. Đừng gắn trực tiếp **RedisTemplate** vào hàng chục controller; ranh giới cache nên tập trung để có thể kiểm tra TTL, stale-fill và invalidation nhất quán.

### 8.6. Cache invalidation sau PostgreSQL commit

Ví dụ writer tối giản dưới đây chỉ thực hiện **atomic decrement** và invalid cache, chưa tạo reservation. Nó minh họa transaction boundary; một command giữ hàng đầy đủ phải bao gồm **INSERT reservation** và unique/idempotency như mục 5 trong cùng transaction.

~~~java
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.transaction.support.TransactionSynchronization;
import org.springframework.transaction.support.TransactionSynchronizationManager;

class OutOfStockException extends RuntimeException {
    OutOfStockException(String sku) {
        super("Insufficient stock for SKU: " + sku);
    }
}

@Service
class StockCommandService {
    private final JdbcTemplate jdbc;
    private final StockReadCache cache;

    StockCommandService(JdbcTemplate jdbc, StockReadCache cache) {
        this.jdbc = jdbc;
        this.cache = cache;
    }

    @Transactional
    public StockSnapshot reserveAvailable(String sku, int quantity) {
        if (quantity <= 0) {
            throw new IllegalArgumentException(
                "quantity must be positive"
            );
        }

        var rows = jdbc.query(
            """
            UPDATE stock
            SET available = available - ?,
                version = version + 1
            WHERE sku = ?
              AND available >= ?
            RETURNING sku, available, version
            """,
            (rs, i) -> new StockSnapshot(
                rs.getString("sku"),
                rs.getInt("available"),
                rs.getLong("version")
            ),
            quantity, sku, quantity
        );

        if (rows.isEmpty()) {
            throw new OutOfStockException(sku);
        }

        if (!TransactionSynchronizationManager
                .isSynchronizationActive()) {
            throw new IllegalStateException(
                "A managed transaction is required"
            );
        }

        TransactionSynchronizationManager.registerSynchronization(
            new TransactionSynchronization() {
                @Override
                public void afterCommit() {
                    cache.invalidateAfterCommit(sku);
                }
            }
        );

        return rows.get(0);
    }
}
~~~

Đoạn code dùng **JdbcTemplate** và transaction manager JDBC phù hợp. **@Transactional** phải được gọi qua Spring-managed proxy; self-invocation có thể bỏ qua transaction advice. Kiểu **JdbcTemplate.query(sql, rowMapper, args...)** được dùng để đọc dữ liệu do **UPDATE ... RETURNING** của PostgreSQL trả về.

**Cảnh báo quan trọng:** Callback afterCommit ở ví dụ này đang để lỗi Redis truyền ra; PostgreSQL đã commit rồi, vì thế một exception Redis có thể khiến caller hiểu nhầm lệnh chưa thành công. Trong production, phải **ghi nhận lỗi invalidation, retry đáng tin cậy**, hoặc tốt hơn dùng **transactional outbox** để không mất ý định invalidation sau crash. Đừng bắt lỗi và im lặng mà không có TTL/alert/recovery policy.

### 8.7. Transactional outbox làm tăng độ tin cậy invalidation

~~~text
BEGIN PostgreSQL TRANSACTION
  UPDATE stock
  INSERT reservation
  INSERT outbox_event(
      event_id, sku, stock_version, type='STOCK_CHANGED'
  )
COMMIT

Outbox publisher đọc event đã commit
    → publish Kafka hoặc gọi invalidation worker
    → worker bump epoch + DEL Redis
    → đánh dấu outbox delivered khi đủ bằng chứng
~~~

Khi dùng outbox, một event có thể được publish lại; worker phải **idempotent** và xử lý event cũ theo version. Một **INCR epoch** lặp vì cùng event không trực tiếp làm dữ liệu sai, nhưng có thể tăng invalidations và làm mất hit rate; nếu dùng version cụ thể, có thể ghi watermark theo nguyên tắc monotonic và tránh áp event cũ.

**Outbox giảm nguy cơ mất invalidation sau DB commit, nhưng không loại bỏ độ trễ eventual consistency.** Nếu strict consistency là yêu cầu của GET, cần chiến lược đọc khác thay vì chỉ dựa vào việc consumer chạy nhanh.

## 9. JUnit integration test với PostgreSQL và Redis thật

### 9.1. Mục tiêu phép thử

Đây là một **integration test của cache-aside và DB mutation**, không dùng mock Redis/DB. Mục tiêu:

1. Dùng PostgreSQL Testcontainers chứa stock row thật.
2. Dùng Redis Testcontainers chứa cache keys thật.
3. Gửi GET qua **MockMvc/Spring MVC** và xác nhận cache được tạo sau lần đọc đầu.
4. Gọi writer thật qua Spring proxy, kiểm tra SQL commit và Redis key bị invalidation.
5. Kiểm chứng không SET được snapshot cũ khi epoch đã đổi.
6. Cho hai writer cùng tranh một SKU có available=1 và xác nhận DB không âm, không có hai thành công.

Chúng ta kiểm tra đúng đường **HTTP → cache service → Redis/PostgreSQL** và **command service → PostgreSQL transaction → Redis invalidation**. Đoạn code writer ở mục 8 **chưa bao gồm reservation insert**, nên bộ test này không được dùng làm bằng chứng về idempotency của toàn bộ nghiệp vụ POST. Bài test riêng cho duplicate orderId nằm ở mục 10.

### 9.2. Cấu hình Spring Boot và Testcontainers

Ví dụ giả định Spring Boot 3.x có các dependency **spring-boot-starter-web**, **spring-boot-starter-jdbc**, **spring-boot-starter-data-redis**, **spring-boot-starter-test**, PostgreSQL JDBC driver, Testcontainers JUnit/PostgreSQL, Jackson và migration tạo bảng stock/reservations.

~~~java
import java.util.List;
import java.util.UUID;
import java.util.concurrent.Callable;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.http.MediaType;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.springframework.test.web.servlet.MockMvc;
import org.testcontainers.containers.GenericContainer;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.utility.DockerImageName;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertNull;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@Testcontainers
@SpringBootTest
@AutoConfigureMockMvc
class RedisStockIntegrationIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @Container
    static final GenericContainer<?> redisServer =
        new GenericContainer<>(DockerImageName.parse("redis:7-alpine"))
            .withExposedPorts(6379);

    @DynamicPropertySource
    static void connections(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add(
            "spring.datasource.username", postgres::getUsername
        );
        registry.add(
            "spring.datasource.password", postgres::getPassword
        );
        registry.add("spring.data.redis.host", redisServer::getHost);
        registry.add(
            "spring.data.redis.port",
            () -> redisServer.getMappedPort(6379)
        );
    }

    @Autowired MockMvc mvc;
    @Autowired JdbcTemplate jdbc;
    @Autowired StringRedisTemplate redis;
    @Autowired StockReadCache cache;
    @Autowired StockCommandService commands;

    private final String sku =
        "SKU-IT-" + UUID.randomUUID();

    @BeforeEach
    void seed() {
        jdbc.update(
            """
            INSERT INTO stock(sku, available, version)
            VALUES (?, 3, 0)
            """,
            sku
        );
    }

    @AfterEach
    void clean() {
        redis.delete(List.of(
            StockReadCache.dataKey(sku),
            StockReadCache.epochKey(sku)
        ));
        jdbc.update("DELETE FROM stock WHERE sku = ?", sku);
    }

    private int databaseAvailable() {
        return jdbc.queryForObject(
            "SELECT available FROM stock WHERE sku = ?",
            Integer.class, sku
        );
    }

    private long databaseVersion() {
        return jdbc.queryForObject(
            "SELECT version FROM stock WHERE sku = ?",
            Long.class, sku
        );
    }

    @Test
    void cacheIsFilledAndInvalidatedAfterDbCommit()
            throws Exception {
        mvc.perform(get("/v1/stock/{sku}", sku))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.available").value(3))
            .andExpect(jsonPath("$.version").value(0));

        assertTrue(
            redis.hasKey(StockReadCache.dataKey(sku))
        );

        StockSnapshot changed = commands.reserveAvailable(sku, 2);
        assertEquals(1, changed.available());
        assertEquals(1, databaseAvailable());
        assertEquals(1, databaseVersion());

        assertFalse(
            redis.hasKey(StockReadCache.dataKey(sku))
        );
        assertEquals(
            "1",
            redis.opsForValue().get(StockReadCache.epochKey(sku))
        );

        mvc.perform(get("/v1/stock/{sku}", sku))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.available").value(1))
            .andExpect(jsonPath("$.version").value(1));
    }

    @Test
    void staleReaderCannotFillAfterEpochChanged() {
        // Bắt đầu với cache miss và DB available=3, version=0.
        String observedEpoch = redis.opsForValue().get(
            StockReadCache.epochKey(sku)
        );
        if (observedEpoch == null) observedEpoch = "0";
        StockSnapshot oldView = cache.loadFromDb(sku);

        // Writer commit về available=1, version=1 và bump epoch.
        commands.reserveAvailable(sku, 2);
        assertEquals(1, databaseAvailable());

        // Giả lập chính xác reader bị chậm trước bước SET.
        boolean accepted = cache.installIfEpochMatches(
            sku, observedEpoch, oldView
        );

        assertFalse(accepted);
        assertNull(
            redis.opsForValue().get(StockReadCache.dataKey(sku))
        );

        StockSnapshot newView = cache.find(sku);
        assertEquals(1, newView.available());
        assertEquals(1, newView.version());
    }

    @Test
    void twoWritersCannotBothReserveLastUnit() throws Exception {
        // Đưa stock về đúng một đơn vị trước khi chạy concurrent case.
        jdbc.update(
            "UPDATE stock SET available = 1 WHERE sku = ?",
            sku
        );

        ExecutorService workers = Executors.newFixedThreadPool(2);
        CountDownLatch ready = new CountDownLatch(2);
        CountDownLatch start = new CountDownLatch(1);

        Callable<Boolean> attempt = () -> {
            ready.countDown();
            if (!start.await(5, TimeUnit.SECONDS)) {
                throw new IllegalStateException("Start barrier timed out");
            }
            try {
                commands.reserveAvailable(sku, 1);
                return true;
            } catch (OutOfStockException expected) {
                return false;
            }
        };

        try {
            Future<Boolean> a = workers.submit(attempt);
            Future<Boolean> b = workers.submit(attempt);
            assertTrue(ready.await(5, TimeUnit.SECONDS));
            start.countDown();

            int successes =
                (a.get(15, TimeUnit.SECONDS) ? 1 : 0)
                + (b.get(15, TimeUnit.SECONDS) ? 1 : 0);

            assertEquals(1, successes);
            assertEquals(0, databaseAvailable());
        } finally {
            start.countDown();
            workers.shutdownNow();
        }
    }
}
~~~

### 9.3. Kết quả có ý nghĩa gì?

| Test | Bằng chứng thực | Điều chưa chứng minh |
|---|---|---|
| **cacheIsFilledAndInvalidatedAfterDbCommit** | Redis key, DB commit, epoch và HTTP response đúng trên đường tuần tự | Không có crash giữa commit/invalidation trong production |
| **staleReaderCannotFillAfterEpochChanged** | Lua conditional SET từ chối snapshot đã lấy trước invalidation | Mọi GET đều linearizable hoặc Redis không mất epoch khi failover |
| **twoWritersCannotBothReserveLastUnit** | PostgreSQL atomic UPDATE cho chỉ một thành công khi có hai lời gọi đồng thời | Mọi thuật toán đặt reservation/idempotency đều đúng |

**Vì sao không dùng Thread.sleep?** Test stale-fill cố tình chia protocol thành những bước có thể điều khiển và assert chính xác. Test concurrent dùng barrier để hai worker sẵn sàng trước khi phát lệnh; tuy nhiên barrier trước method **chưa chứng minh** hai transaction đã overlap ở lệnh SQL. Nếu cần chứng minh chi tiết lock contention, phải bổ sung instrumentation/hook tại đúng điểm transaction hoặc PostgreSQL lock instrumentation, cùng timeout/finally an toàn.

**Điểm thực dụng:** Nếu gọi nhiều thread trực tiếp vào bean **@Transactional** thông qua Spring proxy, mỗi thread có transaction context riêng. Không đặt **@Transactional** trên JUnit test method rồi mặc định nó sẽ được chia sẻ bởi các worker threads.

### 9.4. Vì sao không sử dụng sleep để test TTL?

Một test không nên chỉ:

~~~java
Thread.sleep(30_000);
assertNull(redis.opsForValue().get(key));
~~~

Điều này làm CI chậm, dễ flaky và chỉ đo một lần expire tại một thời điểm. Với bài test TTL, có thể lấy TTL còn lại:

~~~java
Long ttlMillis = redis.getExpire(
    StockReadCache.dataKey(sku),
    TimeUnit.MILLISECONDS
);
assertTrue(ttlMillis != null && ttlMillis > 0);
assertTrue(ttlMillis <= 30_000);
~~~

Đoạn code giả định key vừa được cache fill, **TimeUnit** đã được import và Redis vẫn còn key. Nó xác nhận cấu hình TTL nhưng **không chứng minh** cache sẽ expire đúng ở một mốc millisecond tuyệt đối. Nếu cần test expiration behavior, dùng TTL ngắn được cấu hình riêng cho test, polling có deadline và xử lý chênh lệch scheduling.

### 9.5. Không FLUSHALL một Redis được chia sẻ

Để cleanup bài test, ví dụ chỉ xóa:

~~~text
stock:data:{SKU-IT-unique}
stock:epoch:{SKU-IT-unique}
~~~

Không gọi **FLUSHALL** hoặc dùng **KEYS *** trên Redis chung giữa nhiều test/pod. FLUSHALL xóa dữ liệu của toàn instance; **KEYS** là phép quét có thể tốn tài nguyên khi keyspace lớn. Với Redis riêng hoàn toàn cho mỗi CI job, hủy container sau test là một cách reset mạnh; trong cùng suite, vẫn nên có test key namespace để tránh ảnh hưởng lẫn nhau.

## 10. Ví dụ idempotency: cùng orderId không được giảm stock hai lần

### 10.1. Vì sao bài test đơn thuần về cache chưa đủ?

Ở mục 9, **reserveAvailable(sku, quantity)** chỉ UPDATE stock. Nó chứng minh conditional SQL update nhưng chưa lưu business key nào để nhận diện client retry. Nếu stock có 5 đơn vị và client gọi hai lần **reserveAvailable(sku, 1)**, cả hai lần có thể thành công: chúng là hai lần gọi hợp lệ theo API đơn giản đó.

Để nói **“cập nhật trùng”**, phải có một **ý định nghiệp vụ nhận diện được**, ví dụ **orderId** hoặc **idempotencyKey**. Hai request cùng ý định không được gây hai side effects, kể cả khi chúng đến đồng thời.

### 10.2. Cần so sánh cả payload, không chỉ key

~~~text
Request A: orderId=ORD-42, sku=SKU-1, quantity=2
Request B: orderId=ORD-42, sku=SKU-1, quantity=2
  → Retry tương đương: trả kết quả đã có theo contract.

Request C: orderId=ORD-42, sku=SKU-1, quantity=10
  → Trùng key nhưng payload khác: trả conflict theo contract.
~~~

Nếu server chỉ nhìn thấy key tồn tại rồi bỏ qua khác biệt payload, một client có thể tưởng đã giữ **10** đơn vị dù reservation cũ chỉ giữ **2**. Cần định nghĩa cách chuẩn hóa payload, các field tham gia so sánh và retention của idempotency state.

### 10.3. Một service có SQL transaction thật

Ví dụ bổ sung cho schema ở mục 8, trong cùng Spring Boot application:

~~~java
import java.util.List;
import java.util.UUID;

import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.transaction.support.TransactionSynchronization;
import org.springframework.transaction.support.TransactionSynchronizationManager;

record ReservationReceipt(
    UUID reservationId,
    String orderId,
    String sku,
    int quantity
) {}

class IdempotencyConflictException extends RuntimeException {
    IdempotencyConflictException(String orderId) {
        super("Order ID already used with different payload: " + orderId);
    }
}

@Service
class ReservationCommandService {
    private final JdbcTemplate jdbc;
    private final StockReadCache cache;

    ReservationCommandService(
            JdbcTemplate jdbc, StockReadCache cache) {
        this.jdbc = jdbc;
        this.cache = cache;
    }

    @Transactional
    public ReservationReceipt reserve(
            String orderId, String sku, int quantity) {
        if (quantity <= 0) {
            throw new IllegalArgumentException(
                "quantity must be positive"
            );
        }

        UUID reservationId = UUID.randomUUID();
        int inserted = jdbc.update(
            """
            INSERT INTO reservations(
                reservation_id, order_id, sku, quantity, status
            )
            VALUES (?, ?, ?, ?, 'RESERVED')
            ON CONFLICT (order_id) DO NOTHING
            """,
            reservationId, orderId, sku, quantity
        );

        if (inserted == 0) {
            List<ReservationReceipt> existing = jdbc.query(
                """
                SELECT reservation_id, order_id, sku, quantity
                FROM reservations
                WHERE order_id = ?
                """,
                (rs, i) -> new ReservationReceipt(
                    rs.getObject("reservation_id", UUID.class),
                    rs.getString("order_id"),
                    rs.getString("sku"),
                    rs.getInt("quantity")
                ),
                orderId
            );

            ReservationReceipt prior = existing.stream()
                .findFirst()
                .orElseThrow(() ->
                    new IllegalStateException(
                        "Duplicate key exists but row was not found"
                    )
                );

            if (!prior.sku().equals(sku)
                    || prior.quantity() != quantity) {
                throw new IdempotencyConflictException(orderId);
            }
            return prior; // Không trừ stock lần thứ hai.
        }

        int updated = jdbc.update(
            """
            UPDATE stock
            SET available = available - ?,
                version = version + 1
            WHERE sku = ?
              AND available >= ?
            """,
            quantity, sku, quantity
        );
        if (updated != 1) {
            // RuntimeException làm rollback cả marker vừa INSERT.
            throw new OutOfStockException(sku);
        }

        TransactionSynchronizationManager.registerSynchronization(
            new TransactionSynchronization() {
                @Override
                public void afterCommit() {
                    cache.invalidateAfterCommit(sku);
                }
            }
        );
        return new ReservationReceipt(
            reservationId, orderId, sku, quantity
        );
    }
}
~~~

Đoạn này minh họa chiến lược **INSERT marker với UNIQUE trước, UPDATE stock có điều kiện sau**, tất cả trong **một PostgreSQL transaction**. Khi hai request cùng orderId đến đồng thời, UNIQUE index/transaction của PostgreSQL điều phối xung đột; request thứ hai không tự động làm thêm UPDATE stock nếu marker đã có và payload giống.

Nếu UPDATE stock thất bại vì không đủ hàng, **RuntimeException rollback marker INSERT**, không để lại một reservation “RESERVED” mà stock chưa bị trừ.

Các giới hạn phải ghi rõ:

- **SKU không tồn tại** có thể làm INSERT vi phạm FK trước khi service kịp phân biệt SKU_NOT_FOUND với OUT_OF_STOCK. Muốn API 404 cần validation/exception mapping phù hợp và bảo đảm rollback.
- Khi PostgreSQL bị timeout, deadlock hoặc mất kết nối, phải xử lý SQL exception/transaction outcome, không tuyên bố mọi lỗi đều là hết hàng.
- Một **orderId** trùng có payload khác được ví dụ ném **IdempotencyConflictException**. HTTP status tương ứng (thường 409) cần một controller/advice riêng; bài code service này không tự tạo HTTP response.
- **Cache invalidation sau commit** có thể thất bại sau khi DB đã lưu đúng; nên kết hợp outbox/retry để xử lý durable intent.
- Phương án giữ marker theo từng order cần quy tắc cleanup/retention dài hạn; xóa marker quá sớm có thể cho retry cũ tạo side effect mới.

### 10.4. Test concurrency cho duplicate command

Trong cùng kiểu test với PostgreSQL/Redis Testcontainers mục 9, có thể inject **ReservationCommandService** và tạo scenario:

~~~java
@Autowired ReservationCommandService reservations;

@Test
void simultaneousDuplicateCommandsOnlyDecreaseStockOnce()
        throws Exception {
    String orderId = "ORD-IT-" + UUID.randomUUID();
    ExecutorService pool = Executors.newFixedThreadPool(2);
    CountDownLatch ready = new CountDownLatch(2);
    CountDownLatch start = new CountDownLatch(1);

    Callable<ReservationReceipt> call = () -> {
        ready.countDown();
        if (!start.await(5, TimeUnit.SECONDS)) {
            throw new IllegalStateException("Barrier timed out");
        }
        return reservations.reserve(orderId, sku, 1);
    };

    try {
        Future<ReservationReceipt> a = pool.submit(call);
        Future<ReservationReceipt> b = pool.submit(call);
        assertTrue(ready.await(5, TimeUnit.SECONDS));
        start.countDown();

        ReservationReceipt first = a.get(15, TimeUnit.SECONDS);
        ReservationReceipt second = b.get(15, TimeUnit.SECONDS);

        assertEquals(first.reservationId(), second.reservationId());
        assertEquals(2, databaseAvailable()); // Ban đầu là 3.
        Integer rows = jdbc.queryForObject(
            """
            SELECT count(*) FROM reservations
            WHERE order_id = ?
            """,
            Integer.class, orderId
        );
        assertEquals(1, rows);
    } finally {
        start.countDown();
        pool.shutdownNow();
        pool.awaitTermination(5, TimeUnit.SECONDS);
        // Dọn đúng row của scenario trước khi @AfterEach xóa stock.
        jdbc.update(
            "DELETE FROM reservations WHERE order_id = ?", orderId
        );
    }
}
~~~

Đây là **method bổ sung** cho cùng lớp test của mục 9 (nơi đã có trường **sku**, **jdbc**, helper **databaseAvailable()** và imports concurrency). Cần đặt injection vào class và dùng cùng package với các lớp production để biên dịch được. Việc cleanup trong finally bảo đảm reservation bị xóa **trước @AfterEach xóa stock**, theo FK.

Test dùng hai thread và PostgreSQL thật; không mock repository. Tuy nhiên barrier trước service call **không ép hai INSERT chạy cùng thời điểm chính xác**. Để kiểm tra đầy đủ lock/commit interleavings, cần test ở các thời điểm cụ thể hơn bằng hook hoặc cơ chế điều phối transaction trong test environment. Nếu worker chưa thoát trước cleanup do một lỗi timeout nghiêm trọng, phải cô lập/hủy database test theo quy trình thay vì xóa fixture đang được thread khác sử dụng.

### 10.5. Khi nào cần một idempotency table riêng?

Trong ví dụ, orderId được lưu ngay trên reservation và giữ vai trò khóa duy nhất. Với API phức tạp:

- Một request có thể tạo nhiều reservations.
- Response cần được phát lại giống lần trước.
- Command có trạng thái **IN_PROGRESS**, **SUCCEEDED**, **FAILED_RETRYABLE**.
- Key có TTL/retention do business quy định.
- Một command gồm DB ghi, outbound HTTP, outbox và nhiều bước bất đồng bộ.

Khi đó một **idempotency_records** table riêng với unique key, request fingerprint, trạng thái và kết quả có thể phù hợp hơn. Nó vẫn phải được thiết kế giao dịch đúng và test concurrency; không được xem việc cache idempotency key vào Redis trong 10 phút là đủ cho các side effect tài chính quan trọng.

## 11. Redis cache và transaction khi có nhiều service hoặc Kafka consumer

### 11.1. Sự kiện có thể đến lại, đến muộn hoặc đến sai thứ tự áp dụng

Giả sử Order Service gửi event giữ hàng, Inventory Service xử lý DB rồi phát event **StockChanged** để một cache projector cập nhật Redis:

~~~text
Order Service → Kafka reservation.requested
Inventory Consumer → PostgreSQL COMMIT
  → outbox stock.changed (sku, dbVersion)
  → Kafka stock.changed
  → Cache Projector → Redis
~~~

Với mỗi key SKU, có thể thiết kế event:

~~~json
{
  "eventId": "EVT-42",
  "sku": "SKU-42",
  "available": 1,
  "version": 8
}
~~~

**Đừng** mặc định consumer nhận một event đúng một lần. Consumer có thể restart, retry sau lỗi ack, gặp message duplicate hoặc replay. Mặc dù Kafka bảo toàn thứ tự trong phạm vi một partition, code xử lý song song, các nguồn event khác nhau hoặc một cache projector khởi động lại vẫn có thể làm state được **áp dụng** không theo version nghiệp vụ.

### 11.2. Invalidation-only so với write-through từ event

| Chính sách | Xử lý event | Lợi ích | Rủi ro |
|---|---|---|---|
| **Invalidate-only** | Bump generation và xóa data key | Reader mới tải lại từ PostgreSQL | Nhiều cache miss sau event, và DB→Redis vẫn eventual |
| **Update cache payload** | SET JSON từ event | Reader hit ngay khi nhận event | Event cũ đến sau có thể ghi đè payload mới |
| **Version-aware update** | Chỉ SET nếu incomingVersion mới hơn watermark | Hạn chế out-of-order overwrite | Cần lưu high-watermark bền/nhất quán; failover/expiry vẫn là vấn đề |
| **Rebuild projection** | Đọc dữ liệu authoritative theo event key | Không tin toàn bộ event payload | DB/API load tăng, cần điều phối khi nhiều events |

**Không dùng Redis SET vô điều kiện** với các event có thể áp dụng không đúng thứ tự. Cũng không dùng việc hủy subscription/consumer sau khi gửi một event để chứng minh idempotency: phải có bằng chứng event đã thực sự được xử lý hoặc bỏ qua.

### 11.3. Transactional outbox không tự đảm bảo read-after-write

Outbox bảo đảm việc ghi dữ liệu nghiệp vụ và ý định gửi event nằm trong cùng PostgreSQL transaction, nhưng publisher/consumer vẫn có độ trễ:

~~~text
T1: DB commit version 8
T2: Client GET ngay, Redis còn version 7
T3: Outbox worker publish
T4: Redis invalidation được áp dụng
T5: GET mới đọc version 8
~~~

Đây là **eventual consistency window**. Nếu một API contract bắt buộc ngay sau command phải trả kết quả mới, có thể trả **state đã commit trong response POST**, thực hiện một GET bypass cache theo request context, hoặc chọn chiến lược consistency khác. Không hứa độ trễ 0 chỉ vì có outbox.

### 11.4. Không ack Kafka ngay sau subscribe() rồi bỏ completion

Nếu consumer dùng Reactor:

~~~java
void onMessage(StockChanged event) {
    updateRedis(event).subscribe();
    acknowledge(); // Có thể ACK trước khi Redis update hoàn tất!
}
~~~

Đây là anti-pattern khi framework không hỗ trợ kiểu xử lý này: **subscribe()** khởi động công việc async, không có nghĩa công việc đã thành công. Nếu consumer ack trước khi Redis cập nhật rồi process crash, event có thể bị coi là đã xử lý.

Cần dùng **cơ chế async completion/ack** do framework Kafka đang dùng hỗ trợ, ghi nhận failure, retry hoặc DLQ theo chính sách; không đơn giản thay bằng **block()** trên event loop. Với Redis cache thuộc lớp dẫn xuất, missed invalidation phải có TTL/reconciliation hoặc durable retry policy.

### 11.5. Kiểm thử cùng Redis/PostgreSQL chưa chứng minh Kafka

Nếu chỉ dùng StockReadCache + JDBC trong integration test, bạn **chưa** chạy Kafka broker hoặc consumer thật. Muốn xác minh toàn bộ luồng:

1. Dựng PostgreSQL, Redis và Kafka test containers phù hợp.
2. Seed fixture stock, reservation, outbox/inbox theo đúng Given.
3. Publish **một event có eventId/version riêng** rồi chờ projector/consumer xử lý.
4. Gửi replay của cùng event và một event cũ đến sau event mới khi topology test cho phép.
5. Chờ trạng thái cuối bằng polling hữu hạn; assert Redis không giữ version cũ, DB không có duplicate side effect.
6. Kiểm tra tín hiệu xử lý đủ messages, không chỉ thấy Redis đã có một key.

Test cần đặt chính sách group ID/topic/namespace cô lập để chạy song song với những tests khác, và phải hoàn tất consumer/cleanup trước khi xóa fixture.

## 12. Failure modes: điều gì xảy ra nếu Redis, PostgreSQL hoặc mạng gặp lỗi?

### 12.1. Redis unavailable khi đọc cache

Với dữ liệu như mô tả stock chỉ mang tính tham khảo, có thể chọn **fail-open**: Redis timeout → bypass cache → đọc PostgreSQL. Nhưng cần:

- Giới hạn thời gian đợi Redis, không chờ vô hạn.
- Có circuit breaker/backoff và **giới hạn số request fallback DB**, tránh mọi GET dồn xuống PostgreSQL trong Redis outage.
- Ghi metric **cache_unavailable**, **db_fallback**, request latency và error rate.
- Nếu PostgreSQL cũng lỗi, trả status phù hợp thay vì trả số tồn kho bịa ra.

Với **authorization**, **risk control**, **rate limit** hoặc token revocation, fail-open có thể tạo lỗ hổng; một số trường hợp phải fail-closed. Chính sách phải theo nghiệp vụ, không theo sở thích tối ưu latency.

### 12.2. Redis unavailable sau PostgreSQL COMMIT

Trường hợp khó:

~~~text
POST reserve
  PostgreSQL UPDATE + INSERT thành công
  COMMIT
  Redis DEL thất bại
~~~

Ở đây **không được rollback database giả** bằng cách gửi một lệnh bù trừ ngẫu nhiên khi không hiểu transaction outcome. Một cách đúng:

1. Ghi nhận kết quả transaction đã commit.
2. Ghi nhận invalidation pending qua cơ chế đáng tin cậy (outbox tạo trong cùng transaction, hoặc recovery policy phù hợp).
3. Retry invalidation idempotent với version/epoch kiểm soát.
4. Dùng TTL làm một chốt giới hạn staleness phụ trợ.
5. Không trả “reserve thất bại” theo cách khiến client gửi lại và tạo side effect trùng; command phải được bảo vệ bằng idempotency.

Một callback afterCommit có exception là tín hiệu **sự cố đồng bộ cache**, không đồng nghĩa với PostgreSQL rollback.

### 12.3. PostgreSQL unavailable nhưng Redis còn dữ liệu

Nếu API GET cho phép stale trong ngưỡng, có thể cân nhắc trả giá trị cached kèm metadata cảnh báo/age hoặc quy tắc cache fallback. Nhưng nếu yêu cầu là available chính xác để chấp nhận reservation, **không được quyết định từ cached available** khi DB không thể xử lý atomic transaction.

POST phải thất bại có kiểm soát hoặc được xếp hàng theo kiến trúc rõ, không tự tạo reservation “thành công” chỉ vì Redis cho biết có hàng.

### 12.4. Redis eviction và memory pressure

TTL không phải cách duy nhất một key biến mất. Redis có thể evict data key theo **maxmemory-policy**, hoặc instance được restart/failover.

Đối với generation fencing:

- Data key mất → cache miss, có thể refill.
- **Epoch key mất** → một reader cũ có thể hiểu generation trở về 0, làm suy yếu fencing.
- Nếu epoch keys **không có TTL**, số key theo SKU có thể tăng không ngừng, cần memory budget, lifecycle và giải pháp cleanup an toàn.
- Nếu dùng một Redis instance cho cả data và epoch với chính sách allkeys eviction, epoch cũng có thể bị evict.

Do đó, thiết kế epoch ở mục 8 là **một mẫu dạy giao thức tránh stale-fill race**, không phải triển khai bảo đảm nhất quán trong mọi chế độ eviction/failover. Với yêu cầu mạnh, cần lưu watermark đáng tin cậy hơn, kiểm soát Redis persistence/eviction hoặc dựa trực tiếp vào database version.

### 12.5. Redis lock hết hạn trong khi worker vẫn chạy

~~~text
Client A: SET lock NX PX 5000 → acquired
Client A: PostgreSQL query hoặc downstream bị treo 8 giây
Redis: lease A hết hạn sau 5 giây
Client B: nhận lock mới, bắt đầu load
Client A: quay lại và muốn SET cache
~~~

Token compare-and-delete ngăn A xóa lock B, **nhưng không tự chặn A SET payload**. Khi cache fill cần correctness, A phải kiểm tra **epoch/version** trước khi SET; khi thực hiện side effect nghiệp vụ, cần **DB constraint/transaction/fencing** ở tài nguyên được bảo vệ.

Tăng lease lên vài phút mà không hiểu worst-case latency chỉ làm race ít gặp hơn, không tạo bảo đảm đúng.

### 12.6. Redis replication và failover

Trên Redis primary, Lua script giúp thực hiện nhóm thao tác atomically đối với các key trong script. Nhưng replication có thể bất đồng bộ và failover/persistence có thể thay đổi mức độ bền vững. Không nên suy ra **một script atomic ở Redis** có nghĩa **toàn bộ DB+Redis+Kafka có linearizable transaction**.

Nếu yêu cầu dữ liệu liên quan tiền, stock hoặc quyền truy cập, document rõ mức consistency và đo đạc phục hồi sau failover. Khi thiếu bảo đảm đủ mạnh, chọn PostgreSQL authoritative read/write cho những hành vi quan trọng.

## 13. Chiến lược kiểm thử: correctness, concurrency, resilience và performance

### 13.1. Ma trận test theo rủi ro

| Rủi ro | Given | When | Then cần kiểm chứng | Công cụ |
|---|---|---|---|---|
| Cache miss ban đầu | DB stock=3; Redis key vắng | GET | HTTP 200; Redis lưu snapshot=3 | MockMvc/WebTestClient + PostgreSQL/Redis thật |
| Cache hit | Redis có snapshot và DB có dữ liệu | GET lần hai | Response đúng; giảm tải DB theo cơ chế đo phù hợp | Metrics/count query hoặc test hook, không chỉ so thời gian |
| TTL | Key vừa được lưu | Đọc TTL | TTL dương và trong khoảng cấu hình | StringRedisTemplate |
| Invalidation sau commit | Cache=3; DB stock=3 | Command giữ 2 | DB=1; data key invalid; lần GET sau thấy 1 | Spring transaction + Redis/PostgreSQL thật |
| Rollback | available=1 | Command giữ 2 gây lỗi | DB không đổi, không có reservation dở | JDBC transaction test |
| Stale-fill race | Reader đã tải version cũ, chưa SET | Writer commit + bump, reader SET | FILL bị từ chối, DB authoritative | Lua script + interleaving test |
| Hai writer tranh stock | DB available=1 | Hai order khác cùng giữ 1 | Một thành công; available=0 | Barrier + PostgreSQL thật |
| Duplicate orderId | DB available=3 | Hai request cùng orderId/payload | Một reservation, stock giảm đúng một lần | Unique constraint + transaction thật |
| Same key, different payload | Đã có orderId | Gửi quantity khác | Conflict, không thêm side effect | PostgreSQL + application service |
| Lock lease expiry | A nhận lease, B chiếm sau expiry | A release | A không xóa lock B | Redis token Lua |
| Hot key stampede | N GET cùng cache miss | Load đồng thời | Số DB loads có giới hạn theo policy | Load test + DB metrics |
| Redis lỗi sau commit | DB update đúng | Invalidation fail | Idempotency/outbox/recovery hoạt động | Fault injection + DB/Redis |
| Event replay/out-of-order | version 7 và 8 | Publish theo lịch test | Redis không lùi về 7 | Kafka + Redis + watermark |
| Concurrent tests | Nhiều test dùng DB/Redis chung | Chạy song song | Không xóa nhầm fixture/key | Test namespaces và cleanup |

Từ bảng này, ít nhất **bốn loại bằng chứng** cần được phân biệt:

1. **Functional correctness:** response và dữ liệu nghiệp vụ cuối đúng.
2. **Concurrency correctness:** interleaving cụ thể không làm vi phạm invariant.
3. **Resilience correctness:** lỗi Redis/DB/message không tạo kết quả sai hoặc side effect trùng.
4. **Performance:** thời gian/throughput/hit rate dưới một workload xác định.

Một test chức năng xanh không tự suy ra performance/HA hoặc tính đúng đắn của mọi interleaving.

### 13.2. Dùng điều phối deterministically thay cho sleep ngẫu nhiên

Với concurrency, có thể tạo **test hook** ở một điểm rõ ràng (chỉ tồn tại trong test harness) để kiểm soát thứ tự:

~~~text
Reader:
  GET Redis → MISS
  SELECT PostgreSQL → stock=3
  [HOOK: dừng trước SET]

Writer:
  UPDATE PostgreSQL → stock=1
  COMMIT + Redis invalidate

Test:
  [HOOK: cho Reader tiếp tục]
  Assert reader không thể SET stock=3
~~~

Trong ví dụ mục 9, ta tách các bước bằng phương thức package-private **installIfEpochMatches(...)** rồi chạy theo một interleaving xác định. Một test thread thật có thể dùng **CountDownLatch**, **CyclicBarrier** hoặc **Phaser** tại đúng điểm hook, nhưng phải có deadline và **finally** để giải phóng worker nếu assertion fail.

Không dùng **Thread.sleep(100)** trong production method để tạo race, vì nó có thể thay đổi hành vi đang cần kiểm tra, làm CI chậm và không đảm bảo thứ tự trên máy khác.

### 13.3. Test rollback phải kiểm tra đủ hai bảng

Một test nghiệp vụ nên:

~~~text
Given:
  stock.available = 1
  không có reservation của ORD-FAIL

When:
  reserve quantity=2

Then:
  response là OUT_OF_STOCK hoặc lỗi theo contract
  stock.available vẫn = 1
  reservations(orderId=ORD-FAIL) = 0
  Redis không bị sử dụng để quyết định stock có đủ
~~~

Nếu service INSERT reservation marker trước khi UPDATE stock (như mục 10), việc UPDATE thất bại phải rollback marker trong cùng DB transaction. Chỉ assert exception mà không đọc lại DB có thể bỏ sót một transaction boundary bị đặt sai.

### 13.4. Test cache stampede bằng metrics, không chỉ đồng hồ

Để chứng minh single-flight giảm DB loads, có thể:

- Gắn **query counter** cho đúng đường cache miss của service, hoặc quan sát query metrics tại database.
- Seed một key, xóa cache, cho N GET đồng thời bắt đầu qua barrier.
- Kiểm tra số DB loads theo kỳ vọng của cơ chế single-flight/lock đang áp dụng.
- Đo hit/miss ratio, concurrency, connection pool utilization và tổng latency.
- Với nhiều pods, dùng test topology có **nhiều app instances** thay vì kết luận từ một JVM rằng distributed lock hoạt động.

Với cache key rất hot và service chạy một pod, single-flight trong JVM có thể cho một DB query. Với năm pods, mỗi pod có thể có một loader nếu chỉ dùng local single-flight; đừng viết assertion “chỉ một query toàn hệ thống” khi implementation không hứa điều đó.

### 13.5. Test fault injection sau commit

Một scenario có giá trị:

~~~gherkin
Scenario: Redis invalidation thất bại sau khi reservation đã commit
  Given stock available = 3
  And Redis đang có stock snapshot = 3
  And một lỗi Redis được tiêm đúng sau PostgreSQL COMMIT
  When đặt reservation quantity = 2, orderId = ORD-X
  Then PostgreSQL có đúng một reservation ORD-X
  And stock available = 1
  And invalidation intent vẫn còn để retry hoặc TTL policy được áp dụng
  And retry cùng orderId không giảm stock lần hai
~~~

**Không** kết luận cơ chế outbox hoạt động chỉ vì test mock RedisTemplate ném exception. Nếu cần chứng minh outbox durable, test phải đọc **outbox row thật**, khởi động publisher/worker thật trong phạm vi, cho Redis recover và assert invalidation cuối đã áp dụng. Mock failure injection có thể hữu ích để tạo nhánh lỗi chính xác nhưng không thay dependency thực của luồng phục hồi.

### 13.6. Không assert một SLA quá chặt trong CI chung

Một JUnit assertion kiểu “100 GET phải hoàn tất trong 50ms” có thể flaky do Docker startup, CPU contention, GC, I/O và scheduling trên runner. Test correctness/concurrency nên dùng **timeout đủ để phát hiện deadlock/hang**, không dùng thời gian chạy từng request làm phép kiểm tra chính.

Đối với performance, chạy một **thí nghiệm riêng có workload và môi trường kiểm soát**: number of pods, Redis deployment mode, PostgreSQL pool size, dataset cardinality, hit ratio, p95/p99 latency, throughput và error rate. Thu thập metrics và phân tích thay vì chỉ một con số milliseconds.

## 14. Spring Cache abstraction, transaction và bài toán nhiều instance

### 14.1. @Cacheable giúp giảm code nhưng không xóa ranh giới nhất quán

Spring Cache có các annotation thường gặp:

~~~java
@Cacheable(cacheNames = "stockBySku", key = "#sku")
public StockSnapshot find(String sku) {
    return loadFromDatabase(sku);
}

@CacheEvict(cacheNames = "stockBySku", key = "#sku")
public void evict(String sku) {
    // Evict qua Spring Cache abstraction khi method được gọi qua proxy.
}
~~~

Đây là minh họa cơ chế AOP/cache advice, **không phải mã thay thế trực tiếp** cho StockReadCache có generation protocol ở mục 8. Spring Cache giúp tránh lặp mã quản lý GET/PUT/EVICT nhưng việc có đạt:

- Atomic check-and-fill trên Redis,
- Distributed single-flight giữa pods,
- Invalidation **sau commit** đúng DB transaction,
- Version-aware protection khi event cũ đến sau,
- Durable recovery khi Redis down,

hay không vẫn phụ thuộc cache provider, cách dùng annotation, transaction, key serializer và các cơ chế bổ sung.

**@Cacheable(sync=true)** không được mặc định là distributed Redis lock cho mọi Spring Boot version/provider. **@CacheEvict** chạy theo cache advice ở thời điểm do annotation/proxy quy định; không tự giả định nó luôn diễn ra sau database COMMIT. Với method có **@Transactional**, thứ tự các interceptors và kết quả transaction phải được xác nhận bằng test.

### 14.2. AOP self-invocation có thể làm cache annotation không chạy

~~~java
class StockService {
    public StockSnapshot getStock(String sku) {
        return cachedStock(sku); // Gọi nội bộ trong cùng bean.
    }

    @Cacheable(cacheNames = "stock", key = "#sku")
    public StockSnapshot cachedStock(String sku) {
        return readDb(sku);
    }
}
~~~

Trong cấu hình Spring AOP dựa trên proxy, lời gọi nội bộ **this.cachedStock(...)** thường **không đi qua cache proxy**, tương tự trường hợp self-invocation của @Transactional. Bài test cần đi qua bean/proxy giống production hoặc thiết kế lại thành phần trách nhiệm, không tự gọi một method rồi nghĩ annotation chắc chắn hoạt động.

### 14.3. Cache key phải có namespace và ownership

Nếu một ứng dụng đa tenant dùng:

~~~text
stock:data:{SKU-42}
~~~

cho tất cả tenants, một tenant có thể đọc nhầm snapshot của tenant khác. Khi SKU không global unique, key phải bao gồm tenant identity được xác thực:

~~~text
stock:data:{tenant-A:SKU-42}
stock:epoch:{tenant-A:SKU-42}
~~~

Quy tắc:

- Tenant identity phải đến từ **security context đáng tin**, không chỉ header client tự khai báo.
- Cache key chứa mọi tham số làm thay đổi kết quả (tenant, locale, currency, permissions khi phù hợp).
- Không cache thông tin nhạy cảm trong shared key vô chủ.
- Cleanup chỉ xóa namespace/test keys thuộc quyền sở hữu.
- Nếu policy authorization thay đổi, phải xác định invalidation strategy cho cached authorization decisions.

Sai key namespace có thể tạo **rò rỉ dữ liệu**, không chỉ staleness hay performance issue. Không sửa bằng cách giảm TTL mà bỏ qua ranh giới tenant.

### 14.4. Spring TestContext cache và Redis container không cùng vòng đời

Khi Spring TestContext cache ApplicationContext của một test class, Redis connection factory, serializer và DataSource trong context cũng có thể được dùng lại. Nếu **@Container static** Redis/PostgreSQL thuộc vòng đời class đã dừng nhưng ApplicationContext còn cache và được tái sử dụng bởi class khác, kết nối có thể trỏ đến container đã chết.

Đừng hiểu nhầm **ApplicationContext cache** với **Redis cache**:

| Cache | Lưu gì? | Có thể bị mất do? | Ai quản lý? |
|---|---|---|---|
| **Spring TestContext cache** | ApplicationContext đã bootstrap | Context eviction/@DirtiesContext, JVM mới | Spring TestContext |
| **Redis data cache** | Business payload, TTL, epoch keys | DEL/expiry/eviction/Redis restart | Ứng dụng/Redis |
| **Hibernate first-level cache** | Managed entities theo persistence context | Clear/close/session lifecycle | JPA/Hibernate |
| **Local single-flight map** | In-flight futures theo key trong JVM | Request completion/process restart | Application code |

**@DirtiesContext không xóa Redis key**. **Redis FLUSHALL không khởi tạo lại Spring context**. Và **EntityManager.clear()** không invalid Redis. Mỗi tài nguyên cần cleanup đúng phạm vi.

### 14.5. Đặt đúng mô hình Redis deployment trong bài test

Một **GenericContainer redis:7-alpine** chạy đơn lẻ cho bằng chứng tốt về Redis commands, Lua, TTL và kết nối Spring. Nó chưa mô phỏng:

- Redis Sentinel failover.
- Redis Cluster nhiều hash slots/nodes và MOVED/ASK.
- Replication lag hoặc acknowledged write bị mất sau failover.
- Network partitions giữa app pods và Redis.
- Memory pressure/eviction theo cấu hình production.

Nếu các hiện tượng này là rủi ro trọng yếu, phải có suite **resilience/system integration** với topology gần thực tế, hoặc môi trường staging chuyên biệt. Không kết luận một lần test Redis standalone xanh là mọi trường hợp failover đã được bảo vệ.

## 15. Chẩn đoán lỗi cache cũ và lỗi ghi trùng qua logs, metrics

### 15.1. Những số liệu nên quan sát

| Metric/log field | Câu hỏi được giải đáp |
|---|---|
| **cache hit/miss ratio** theo endpoint và key class | Cache có hiệu quả hay luôn miss? |
| **cache fill rejected due to epoch change** | Có stale-fill race đang diễn ra không? |
| **cache invalidation failures/retries** | PostgreSQL commit xong Redis có bị chậm cập nhật? |
| **cache entry age/version** | Client đang thấy snapshot version nào so với DB? |
| **hot-key load count / waiters** | Có stampede theo key không? |
| **Redis latency/timeouts/evictions/memory** | Redis có đang chịu áp lực hoặc mất kết nối? |
| **PostgreSQL active connections/lock waits** | Race hay stampede làm cạn pool/lock không? |
| **unique conflict by business key** | Có retry hoặc duplicate command? |
| **reservation_id/order_id/event_id** | Có đủ correlation để theo dõi idempotency? |
| **outbox lag / Kafka consumer lag** | Invalidation event có bị trễ? |

Trong môi trường production, **không ghi payload nhạy cảm** vào log chỉ để dễ debug. Có thể dùng ID giả hoặc correlation IDs an toàn, áp dụng quy định retention và access control.

### 15.2. Quy trình điều tra một incident cụ thể

**Triệu chứng:** POST trả 201, DB available=1, nhưng GET ngay sau vẫn trả available=3.

Điều tra theo thứ tự:

1. **Xác nhận source of truth:** SELECT PostgreSQL bằng query/connection phù hợp, có đúng available=1/version mới không?
2. **Xác nhận cache key:** GET có cùng tenant/SKU/namespace không? Có serializer mismatch khiến đọc nhầm key không?
3. **Kiểm tra trình tự COMMIT/invalidation:** Lệnh DEL có chạy sau commit? Có exception Redis bị nuốt?
4. **Đọc epoch/watermark và payload version:** Redis đang giữ epoch nào, payload version nào?
5. **Tìm stale reader SET:** Có cache fill bắt đầu trước commit và kết thúc sau invalidation không?
6. **Xem outbox/Kafka:** Nếu dùng event, sự kiện có tồn tại, được publish và consumer xử lý không?
7. **Xem TTL và eviction policy:** Key có được SET lại với version cũ, kéo dài TTL không?
8. **Lập test interleaving** tái hiện lỗi, assert DB và Redis, rồi mới chọn sửa.

**Không** chữa triệu chứng này bằng cách tăng TTL hoặc tăng Redis connection pool một cách ngẫu nhiên. Nếu DB đúng mà Redis sai, trọng tâm là đồng bộ cache, ordering và failure handling; nếu DB sai, trọng tâm chuyển sang transaction/conditional update/idempotency.

### 15.3. Phân loại “GET cũ” và “đã ghi trùng”

| Triệu chứng | Dấu hiệu trong DB | Dấu hiệu trong Redis | Kết luận sơ bộ |
|---|---|---|---|
| GET trả available=3, DB=1 | DB có version mới | Payload cache version cũ | Stale cache/read/invalidation |
| POST retry tạo hai reservations | DB có 2 rows/side effects | Cache có thể đúng hoặc sai | Duplicate command/idempotency failure |
| Hai order đều thành công khi chỉ còn 1 stock | DB state vi phạm hoặc business records sai | Cache có thể đã hiển thị 1 | Concurrency/transaction/locking failure |
| 200 GET đồng thời gây DB pool timeout | DB query count tăng mạnh | Cache miss hàng loạt | Cache stampede/load coordination |
| Ứng dụng không khởi động sau test class trước | JDBC/Redis connection refused | Redis container đã dừng | TestContext + container lifecycle |
| Event version 7 ghi đè version 8 | DB vẫn đúng | Redis lùi về 7 | Out-of-order cache update |

Một hệ thống có thể đồng thời mắc hai lỗi (ví dụ cache stale và duplicate business command). Sửa Redis trước mà không kiểm tra unique/atomicity ở DB có thể để lại lỗi dữ liệu thật.

## 16. Bài tập thực hành

### Bài tập A — Phân tích race sau invalidation

Cho:

~~~text
DB available=3, Redis miss
Reader R SELECT DB=3
Writer W UPDATE DB=1, COMMIT
Writer W DEL Redis key
Reader R SET Redis=3
~~~

Hãy:

1. Gọi đúng tên lỗi và xác định vì sao **DEL sau COMMIT** vẫn chưa đủ.
2. Vẽ sequence diagram thể hiện từng thao tác ở DB/Redis.
3. Đề xuất giao thức generation/epoch, trong đó reader chỉ SET nếu epoch chưa thay đổi.
4. Viết test interleaving có thể điều khiển: lấy epoch cũ, writer commit+bump, rồi thử conditional SET.
5. Nêu ít nhất hai trường hợp giao thức trên vẫn không bảo đảm strong read-after-write (ví dụ commit→invalidation gap và Redis outage).

**Tiêu chí đạt:** Không chỉ thêm một Thread.sleep giữa DEL và SET rồi cho rằng race biến mất.

### Bài tập B — Duplicate orderId và dữ liệu bất biến

Stock available=3; client gửi hai request giữ **quantity=2**, cùng **orderId=ORD-A** và payload y hệt do mất HTTP response.

Hãy mô tả:

- Database cần có constraint gì?
- Transaction phải cập nhật những bảng nào?
- Retry cùng payload nên trả kết quả cũ hay một status khác theo hợp đồng?
- Nếu cùng orderId nhưng quantity=3 thì xử lý thế nào?
- Integration test cần assert số reservations, available cuối, reservationId và HTTP response ra sao?
- Nếu Redis invalidation lỗi sau commit, làm sao để retry không trừ stock lần hai?

**Đáp án mong đợi:** Chỉ một reservation, stock giảm đúng một lần, không dùng Redis lock làm nguồn correctness duy nhất.

### Bài tập C — Hai khách tranh đơn vị tồn cuối

Given stock available=1, chưa có reservation của **ORD-A** và **ORD-B**. When hai request với hai orderId khác nhau đồng thời giữ quantity=1.

Thiết kế test:

1. Hai request chạy qua **hai transaction/connection PostgreSQL thật**.
2. Có barrier để phát gần đồng thời, và hook nếu cần ép overlap ở điểm SQL.
3. Chờ cả hai hoàn tất với timeout hữu hạn.
4. Assert **một** request thành công, **available=0**, **một** reservation được commit.
5. Nếu một request thất bại, không có reservation marker dở dang.

Giải thích vì sao kiểm tra **hai lần gọi tuần tự** không đủ chứng minh concurrency control.

### Bài tập D — Stampede trên hot key

Một key **catalog:product-1** được 1.000 GET mỗi giây, TTL 30 giây. Sau khi key hết hạn, PostgreSQL tăng 200 truy vấn cùng lúc.

Đề xuất hai giải pháp, ví dụ **single-flight trong pod** và **cache-fill lock qua Redis**, rồi so sánh:

- Số lần load trên một pod và toàn bộ năm pods.
- Lease expiry, token release và behavior khi holder crash.
- TTL jitter và negative cache.
- Bộ metric/tracing cần có.
- Vì sao không được lấy kết quả load giảm làm bằng chứng hoàn toàn không còn stale data.

### Bài tập E — Event cũ đến sau event mới

Kafka projector nhận:

~~~json
{"sku":"SKU-1","available":1,"version":8}
{"sku":"SKU-1","available":3,"version":7}
~~~

Hãy thiết kế một atomic Redis update chỉ cho phép version mới hơn watermark, kể cả khi data key đã bị xóa. Nêu cách kiểm thử bằng Redis thật và rủi ro khi watermark key bị evict/reset.

**Gợi ý:** Chỉ so sánh với version trong payload hiện hữu sẽ không đủ nếu payload không còn trong Redis.

### Bài tập F — Redis outage ngay sau DB commit

Một reservation đã commit PostgreSQL và ghi outbox row; Redis từ chối connection trong lúc invalidation. Hãy thiết kế:

1. Cách ghi nhận/khôi phục invalidation intent.
2. Retry policy và idempotency của event projector.
3. Thời gian chấp nhận stale read ở GET và khi nào bypass cache.
4. Kiểm thử với Redis/PostgreSQL thật và fault injection tại ranh giới.
5. Vì sao callback afterCommit throwing exception không chứng minh transaction DB rollback.

### Bài tập G — Review một thiết kế sai

Cho code giả:

~~~java
if (redis.opsForValue().get("stock:" + sku) > quantity) {
    redis.opsForValue().decrement("stock:" + sku, quantity);
    repository.save(new Reservation(orderId, sku, quantity));
    return CREATED;
}
return CONFLICT;
~~~

Hãy chỉ ra ít nhất sáu vấn đề: cache không authoritative, non-atomic check/decrement, race/oversell, Redis/DB không cùng transaction, thiếu idempotency/UNIQUE, cache miss/eviction, kiểu dữ liệu Redis không rõ, thiếu rollback/side effect handling và thiếu business key isolation. Viết lại ở mức thuật toán với **PostgreSQL transaction, atomic conditional update, reservation unique key**, rồi invalid cache sau commit.

## 17. Checklist review concurrency, Redis cache và CI

- [ ] Xác định **PostgreSQL là authoritative** cho lệnh giữ hàng; không quyết định reserve dựa vào available trong Redis.
- [ ] Phân biệt duplicate command, lost update/oversell, cache stampede, stale read và stale repopulation.
- [ ] API có business idempotency key rõ, unique constraint tương ứng và kiểm tra payload tương đương.
- [ ] Retry cùng key không tạo reservation mới và không trừ stock lần nữa.
- [ ] Hai order khác key tranh stock dùng atomic conditional UPDATE hoặc locking/optimistic version phù hợp.
- [ ] State sau rollback được kiểm tra ở **tất cả bảng** liên quan, không chỉ assert exception.
- [ ] Cache-aside có TTL và invalidation strategy được mô tả rõ, bao gồm consistency window.
- [ ] Invalidation xảy ra có chủ đích sau DB commit; hiểu không có atomicity giữa PostgreSQL/Redis.
- [ ] Có recovery policy cho Redis outage hoặc process crash giữa commit và invalidation.
- [ ] Khi dùng outbox/Kafka, eventId, version, retry/idempotency và thứ tự áp dụng được kiểm tra.
- [ ] Stale-fill race có test với interleaving xác định: reader load cũ, writer bump, reader không thể cài cache cũ.
- [ ] Generation/epoch được lưu, invalidated atomically bằng Lua khi cần; các key chung script thuộc cùng Redis Cluster hash slot.
- [ ] Đã đánh giá Redis key eviction, persistence/failover, lifespan của epoch và giới hạn memory.
- [ ] Nếu dùng Redis lock, lease có timeout, token unique, compare-and-delete atomic và deadline cho waiters.
- [ ] Không dùng lock lease ngắn làm bảo đảm correctness cho một transaction lâu mà không có fencing ở tài nguyên đích.
- [ ] Stampede mitigation có metric loaders/waiters; single-flight local không bị gọi nhầm distributed lock.
- [ ] Redis serializer/namespace/tenant identity đúng; không để các tenant đọc chung cache key không được phép.
- [ ] Redis unavailable có fail-open/fail-closed theo hợp đồng, circuit breaker và DB fallback concurrency cap.
- [ ] Không lạm dụng **@Cacheable(sync=true)** hoặc **@CacheEvict** rồi giả định transaction/cluster semantics không được kiểm chứng.
- [ ] Spring TestContext cache và Testcontainers lifecycle tương thích giữa các classes; không trỏ đến container đã stop.
- [ ] Fixture PostgreSQL và Redis có key riêng, cleanup đúng FK và không dùng FLUSHALL trên instance chia sẻ.
- [ ] JUnit test concurrent có barrier/hook, timeout và finally; không dùng sleep cố định để thử race.
- [ ] Test đúng phạm vi: MockMvc + Redis/PostgreSQL thật không tự chứng minh Kafka/system topology hoặc Redis failover.
- [ ] Đo hit/miss, invalidation failure, version skew, DB pool, Redis latency, hot-key loads và outbox lag.
- [ ] CI dùng database/container test được phép, không hardcode port, chạy Gradle/JUnit task thích hợp và lưu reports/log an toàn.
- [ ] Kết luận phân biệt **correctness**, **resilience**, **performance** và consistency level đã thực sự được chứng minh.

**Ghi nhớ:** **Redis không phải nguồn sự thật cho các cập nhật nghiệp vụ phải chính xác**. Một hệ thống nhiều request cần phòng tuyến **transaction, atomic SQL và unique/idempotency ở PostgreSQL**, cùng cache-aside có TTL/invalidation, kiểm soát stampede và ngăn stale-fill sau invalidation khi cần. Hãy dùng **JUnit, Spring TestContext, Testcontainers, fixture độc lập, interleaving có điều khiển và state database/Redis thật** để chứng minh từng bất biến, đồng thời mô tả rõ các giới hạn khi Redis failover, mạng lỗi hoặc Kafka xử lý bất đồng bộ trong CI.
