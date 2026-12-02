# Xử lý lỗi một phần giữa Redis và cơ sở dữ liệu

## 1. Bối cảnh: hai hệ thống hoạt động độc lập

Trong dịch vụ Java sử dụng Redis, dữ liệu nghiệp vụ thường được ghi bền vững vào PostgreSQL hoặc một cơ sở dữ liệu khác, còn Redis đóng vai trò cache, lưu các bản sao đã tính toán, dữ liệu tạm hoặc cấu trúc hỗ trợ truy cập nhanh. Redis cung cấp các kiểu dữ liệu như String, Hash, Set, Sorted Set và Streams, cùng TTL và cơ chế lưu bền RDB/AOF. Tuy nhiên, **một giao dịch ở cơ sở dữ liệu và một lệnh Redis không tự động tạo thành một giao dịch nguyên tử chung**.

Ví dụ: người dùng cập nhật giá sản phẩm. Database đã xác nhận `COMMIT` thành công, nhưng đúng lúc ứng dụng thực hiện `DEL cache:product:42`, kết nối Redis bị ngắt. Giá mới nằm trong database, còn giá cũ vẫn có thể nằm trong Redis. Nếu ứng dụng đọc cache trước khi kiểm tra nguồn, người dùng tiếp tục thấy giá cũ. Trường hợp này được gọi là **lỗi một phần** (*partial failure*): một bước thành công, bước khác thất bại hoặc chưa biết kết quả.

Bài học thuộc chương **Nhất quán dữ liệu** của module `DATABASE_ENGINE_KEY_VALUE_REDIS`. Mục tiêu là biết xác định nguồn sự thật, mô tả kết quả được phép sau lỗi, tổ chức cache-aside theo đúng thứ tự, khắc phục bất đồng bộ bằng outbox và retry, kiểm soát race condition, đồng thời đo được thời gian dữ liệu có thể lệch.

Sau bài học, bạn có thể:

1. Phân biệt lỗi Redis với lỗi database và trường hợp kết quả lệnh không chắc chắn.
2. Lập bảng trạng thái cho từng điểm cắt của quá trình ghi/đọc.
3. Thiết kế luồng cập nhật database trước, vô hiệu hóa cache sau, với cơ chế phục hồi nếu invalidation thất bại.
4. Dùng *transactional outbox* và consumer idempotent để giảm nguy cơ mất sự kiện vô hiệu hóa.
5. Phát hiện race khi request đọc cũ ghi lại cache sau một lần cập nhật mới.
6. Chọn giải pháp dựa trên yêu cầu nhất quán, độ mới cho phép, độ trễ và khả năng chịu tải của nguồn.
7. Thử nghiệm bằng fault injection và ghi nhận bằng chứng để phân biệt “đã đồng bộ” với “sẽ đồng bộ lại”.

> **Giả định chính:** trong các ví dụ cache-aside, database là *system of record*, Redis là lớp cache có thể tái tạo. Nếu Redis giữ trạng thái độc quyền không thể tái tạo, như một số session, sự kiện Streams hoặc bộ đếm nghiệp vụ, bài toán có yêu cầu durability và recovery riêng; không được áp dụng máy móc quy tắc “Redis hỏng thì bỏ qua”.

## 2. Định nghĩa hợp đồng nhất quán trước khi viết code

Trước khi chọn lệnh Redis, xác định **đọc sai hoặc chậm cập nhật đến đâu được phép**. Một số mức thường gặp:

| Yêu cầu | Ví dụ | Cách xử lý phù hợp |
|---|---|---|
| Cho phép stale trong khoảng có giới hạn | Mô tả sản phẩm, dữ liệu tham chiếu | Cache-aside, invalidation, TTL, theo dõi lag |
| Cần thấy giá trị vừa ghi của chính mình | Người dùng sửa hồ sơ và xem lại ngay | Đọc trực tiếp từ kết quả ghi/DB, bypass cache tạm, hoặc cơ chế version |
| Cần đọc dữ liệu mới nhất trong giao dịch | Duyệt số dư, xác nhận tồn kho, giá cuối cùng | Quyết định trong giao dịch ở nguồn có thẩm quyền |
| Không được mất thay đổi nghiệp vụ | Tạo đơn hàng, thanh toán, phát hành hóa đơn | Commit ở database; outbox/queue cho bước hậu xử lý |
| Có thể mất bản sao cache | Đọc danh mục, gợi ý, top-N được tái tạo | Có fallback, giới hạn tải và chính sách eviction |

Các khái niệm khác nhau không nên đánh đồng:

- **Atomicity trong một Redis instance:** một lệnh Redis hoặc đoạn Lua script có thể thực thi nguyên tử với dữ liệu Redis liên quan. Điều này **không mở rộng** sang transaction của PostgreSQL.
- **Transaction trong database:** có thể bảo đảm cập nhật các bảng của cùng database cùng thành công hoặc cùng rollback.
- **Eventual consistency:** sau khi database commit, Redis có thể cũ trong một khoảng cho đến khi invalidation/refresh hoàn tất.
- **Read-your-writes:** người vừa ghi cần nhìn thấy thay đổi của mình. Cache-aside đơn giản không tự bảo đảm điều này.
- **Durability:** Redis có RDB/AOF hoặc replication không có nghĩa các thao tác của Redis và database được commit cùng nhau. Redis `WAIT` hay `WAITAOF` cũng không tạo transaction phân tán với database.

Với mỗi luồng, hãy ghi rõ: **nguồn có thẩm quyền, TTL, giới hạn stale, yêu cầu sau ghi, đường fallback và điều kiện trả lỗi**. Nếu hệ thống đòi hỏi đúng tuyệt đối ở một quyết định quan trọng, đọc/cập nhật tại nguồn giao dịch phù hợp, thay vì dựa vào bản cache vừa được invalidation theo cơ chế bất đồng bộ.

## 3. Bản đồ lỗi một phần trên đường ghi

Xét thao tác đổi tên hiển thị sản phẩm. Luồng cache-aside thường chọn:

```mermaid
sequenceDiagram
    participant C as Client
    participant A as Java Service
    participant D as Database
    participant R as Redis
    C->>A: PUT /products/42
    A->>D: BEGIN + UPDATE
    D-->>A: COMMIT thành công
    A->>R: DEL cache:product:42
    alt Redis trả ACK
        R-->>A: Số key đã xóa
        A-->>C: Thành công
    else Redis timeout hoặc mất kết nối
        R--xA: Không có xác nhận đáng tin
        Note over A,D: DB vẫn đã commit
        A-->>C: Xử lý theo hợp đồng nghiệp vụ
    end
```

Tại đây, không được giả định lệnh Redis đã thực thi hay chưa chỉ từ việc client bị timeout: lệnh có thể đến Redis, được xử lý rồi mất phản hồi. Trạng thái đúng là **không biết kết quả** cho đến khi có bằng chứng bổ sung.

### 3.1. Bảng điểm cắt khi cập nhật

| Điểm lỗi | Database | Redis cache | Hậu quả | Xử lý đúng |
|---|---|---|---|---|
| Trước ghi DB | Cũ | Có thể còn cũ | Không có thay đổi được commit | Trả lỗi hoặc retry thao tác DB theo quy tắc |
| DB rollback | Cũ | Có thể còn cũ | Không có cập nhật nghiệp vụ | Không phát thông báo “đã cập nhật” |
| DB commit thành công, trước `DEL` | **Mới** | Có thể **cũ** | Cửa sổ stale | Invalidate sau commit; có cơ chế retry bền vững |
| `DEL` thất bại chắc chắn | Mới | Có thể cũ | Cache cần invalidation lại | Retry qua outbox; TTL và giám sát làm lớp bảo vệ |
| `DEL` thành công, phản hồi bị mất | Mới | Đã xóa nhưng ứng dụng chưa biết | Retry có thể xảy ra | `DEL` lặp lại an toàn về ý nghĩa xóa |
| Redis đã xóa, cache miss tiếp theo | Mới | Đang trống | Đường đọc sẽ tải DB | Kiểm soát stampede, nạp bản mới khi hợp lệ |
| Redis xóa thành công nhưng DB source tiếp tục lỗi | Mới trước sự cố | Trống | Read miss có thể lỗi | Trả lỗi đúng sự thật hoặc stale-if-error được kiểm soát |

**Vì sao không nên xóa cache trước rồi mới commit database?**

Nếu xóa cache trước, một reader có thể miss và lấy giá trị **cũ** từ database vì transaction ghi chưa commit, rồi cache lại bản cũ. Sau đó transaction ghi commit nhưng không còn invalidation khác. Nếu database rollback, việc xóa cache trước không gây sai bản thân dữ liệu nhưng tạo thêm miss không cần thiết. Vì vậy, thứ tự phổ biến cho cache-aside write là **commit nguồn trước, invalidate cache sau**.

Tuy nhiên, **thứ tự này chỉ giảm một kiểu race, không loại bỏ mọi race**. Một request bắt đầu đọc DB trước khi commit có thể trả về và ghi cache sau khi `DEL` hoàn tất. Bài sẽ phân tích kỹ ở mục 8.

### 3.2. Vì sao không có “một transaction hai hệ thống” tự nhiên?

- `MULTI`/`EXEC` của Redis chỉ nhóm các lệnh phía Redis; không kết hợp vào transaction của JDBC.
- `@Transactional` của Spring áp dụng cho transaction manager được cấu hình. Một lời gọi Redis từ method này không mặc nhiên được database rollback/commit cùng.
- Hai hệ thống có hai failure domain: mạng, restart, failover, timeout và lưu bền khác nhau.
- Distributed transaction/2PC chỉ khả thi khi các participant và coordinator hỗ trợ giao thức phù hợp; không thể giả định Redis cache thông thường là một resource XA có thể tự tham gia cùng JDBC.

Giải pháp thực dụng là **thiết kế bất đồng bộ có thể phục hồi**, idempotency và chính sách chấp nhận stale rõ ràng, hoặc chuyển phần quyết định cần nhất quán sang cùng một nguồn giao dịch.

## 4. Quy trình ghi khuyến nghị: database commit, sự kiện outbox, invalidation

Chỉ gọi `DEL` trực tiếp sau `COMMIT` là chưa đủ: nếu Java process chết giữa hai bước, thao tác xóa bị mất vĩnh viễn cho đến khi TTL hết hoặc có tác vụ khác sửa. Để tránh “quên” invalidation, đặt **outbox event vào cùng transaction với thay đổi database**.

```mermaid
flowchart TD
    A["Nhận yêu cầu cập nhật"] --> B["Database transaction"]
    B --> C["UPDATE business row và INSERT outbox event"]
    C --> D{"COMMIT thành công?"}
    D -->|Không| E["Rollback toàn bộ và báo lỗi"]
    D -->|Có| F["Outbox relay đọc event chưa xử lý"]
    F --> G["DEL cache hoặc cập nhật version marker"]
    G --> H{"Redis ACK?"}
    H -->|Không| I["Ghi failure/backoff, retry an toàn"]
    I --> F
    H -->|Có| J["Đánh dấu outbox đã xử lý"]
```

### 4.1. Một schema outbox minh họa

Ví dụ với PostgreSQL:

```sql
CREATE TABLE product (
    id BIGINT PRIMARY KEY,
    title TEXT NOT NULL,
    version BIGINT NOT NULL DEFAULT 0
);

CREATE TABLE outbox_event (
    id UUID PRIMARY KEY,
    aggregate_type TEXT NOT NULL,
    aggregate_id BIGINT NOT NULL,
    aggregate_version BIGINT NOT NULL,
    event_type TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    processed_at TIMESTAMPTZ NULL,
    attempts INTEGER NOT NULL DEFAULT 0
);

CREATE INDEX idx_outbox_unprocessed
    ON outbox_event (created_at)
    WHERE processed_at IS NULL;
```

Một phiên cập nhật sử dụng optimistic locking và sinh outbox event **trong cùng transaction**:

```sql
BEGIN;

UPDATE product
SET title = :new_title,
    version = version + 1
WHERE id = :product_id
  AND version = :expected_version;

-- Bắt buộc kiểm tra affected rows = 1; nếu = 0 thì rollback/xử lý conflict.
INSERT INTO outbox_event (
    id, aggregate_type, aggregate_id,
    aggregate_version, event_type
) VALUES (
    :event_uuid, 'product', :product_id,
    :expected_version + 1, 'PRODUCT_CHANGED'
);

COMMIT;
```

Đoạn SQL minh họa một **luồng có kiểm tra row count trong application**. Nếu `UPDATE` không sửa đúng một dòng, application phải rollback, không chạy tiếp `INSERT`. ID event duy nhất cho phép retry/deduplicate; version đơn điệu của thực thể giúp phát hiện sự kiện cũ. Nếu database có nhiều writer, mọi writer của thực thể phải tham gia cùng hợp đồng version/outbox thì outbox mới bao phủ được các cập nhật.

### 4.2. Service Java chỉ nhận thành công sau commit

Một phác thảo Spring service:

```java
@Service
public class ProductService {
    private final ProductRepository products;
    private final OutboxRepository outbox;

    public ProductService(ProductRepository products, OutboxRepository outbox) {
        this.products = products;
        this.outbox = outbox;
    }

    @Transactional
    public Product updateTitle(long id, long expectedVersion, String title) {
        Product updated = products.updateTitleIfVersionMatches(
                id, expectedVersion, title);
        if (updated == null) {
            throw new OptimisticLockingFailureException(
                    "Product was modified concurrently");
        }
        outbox.insertProductChanged(
                UUID.randomUUID(), id, updated.getVersion());
        return updated;
    }
}
```

Các repository method ở đây là interface minh họa, cần implement bằng JDBC/JPA phù hợp. Transaction manager phải trỏ đúng database. **Không đặt lệnh Redis như một phần được cho là nguyên tử trong `@Transactional`.** Sau khi method giao dịch commit thành công, relay riêng mới thực hiện invalidation; do đó DB success không đồng nghĩa Redis đã được cập nhật ngay lập tức.

Nếu hợp đồng API cần **read-your-writes ngay sau sửa**, có thể trả thẳng dữ liệu đã commit trong response, hoặc ép các request tiếp theo của client đọc nguồn một khoảng/đến version yêu cầu. Đừng kỳ vọng outbox bất đồng bộ tự bảo đảm client nhìn thấy bản mới ngay.

### 4.3. Relay và quy tắc đánh dấu hoàn thành

Một consumer/worker nền:

```text
loop:
  event = claim_next_unprocessed_event_from_db()
  if none: wait_for_next_poll()
  else:
    try:
      redis.DEL(cache_key_for(event.aggregate_id))
      mark_event_processed_in_db(event.id)
    catch timeout_or_connection_error:
      record_attempt_and_backoff(event.id)
      leave_event_pending_for_retry
```

Đây là **pseudocode**, không phải code chạy nguyên xi. Khi có nhiều worker, việc chọn event cần locking/claim/lease để tránh xử lý đua, ví dụ `FOR UPDATE SKIP LOCKED` trong transaction ngắn hoặc một cơ chế claim phù hợp. Không giữ transaction DB mở suốt network call đến Redis nếu có thể tránh; cấu trúc claim/lease cần chịu được worker chết và lease hết hạn.

Các nguyên tắc bắt buộc:

- **Đánh dấu processed sau khi Redis ACK**, không đánh dấu trước khi gửi.
- Nếu Redis đã xóa nhưng worker chết trước khi đánh dấu, event sẽ được phát lại. `DEL` cùng key có thể chạy lặp lại mà không tạo giá trị sai, dù có thể gây thêm cache miss.
- Retry có giới hạn/backoff/jitter và metric; không quay vòng nóng khi Redis sập.
- Với **at-least-once delivery**, dedup theo event ID hoặc thực thể/version ở các consumer có side effect. Không gọi đây là exactly-once end-to-end.
- Ghi cảnh báo cho event mắc kẹt, dead-letter/manual investigation theo chính sách; không silently drop sau N lần retry.
- Outbox bảo đảm **đường phục hồi cho sự kiện đã commit**, nhưng không bảo đảm invalidation diễn ra cùng lúc với DB commit.

Cách triển khai có thể dùng polling outbox hoặc CDC (ví dụ đọc database change log). Với CDC, vẫn phải xét thời điểm commit, sự kiện bị gửi lặp, thay đổi schema và thứ tự theo aggregate. Nếu cần giảm latency stale, có thể thêm **`DEL` đồng bộ sau commit** để tăng tốc bình thường, nhưng outbox vẫn là đường đảm bảo khôi phục khi Java crash/Redis lỗi; hai đường invalidation có thể chạy trùng và phải được thiết kế idempotent.

## 5. Đường đọc: lỗi Redis không được biến thành dữ liệu giả

Luồng cache-aside:

```text
1. Thử đọc Redis.
2a. HIT hợp lệ -> trả giá trị.
2b. MISS -> đọc nguồn có thẩm quyền.
2c. Redis timeout/error -> quyết định bypass sang nguồn theo policy.
3. Nếu đọc nguồn thành công -> tùy policy, ghi cache best-effort có TTL.
4. Nếu nguồn cũng lỗi -> trả lỗi hoặc đáp ứng stale-if-error được cho phép rõ.
```

Bảng quyết định:

| Redis | Database | Đáp ứng nên cân nhắc |
|---|---|---|
| HIT hợp lệ | Không cần gọi | Trả cache nếu đáp ứng freshness/phân quyền |
| MISS | Có thể đọc | Đọc DB, cache lại nếu an toàn |
| MISS | Timeout/lỗi | Trả lỗi phù hợp; không cache response lỗi thành “không tồn tại” |
| Timeout | Có thể đọc | Bypass sang DB có giới hạn concurrency, timeout |
| Timeout | Timeout | Trả lỗi; chỉ phục vụ stale nếu có cơ chế và hợp đồng riêng |
| HIT nhưng payload hỏng / schema cũ | Có thể đọc | Đánh dấu cache invalid, đọc DB và tự phục hồi |
| HIT stale ngoài giới hạn | Có thể đọc | Bỏ bản cũ, đọc DB; ghi metric vi phạm |
| MISS do key bị xóa sau commit | Có thể đọc | Đi đường miss bình thường, tránh stampede |

**Phân biệt lỗi nguồn và kết quả không tồn tại.** Database trả “không tìm thấy bản ghi” có thể là một dữ liệu nghiệp vụ để negative-cache với TTL ngắn; database bị timeout thì không được âm thầm ghi `null`/404 vào cache. Nếu không, một sự cố nguồn nhất thời có thể biến thành lỗi dữ liệu kéo dài.

### 5.1. Java cache-aside có fallback minh họa

```java
public ProductView getProduct(long id) {
    String key = "cache:product:v2:" + id;
    String json = null;

    try {
        json = redis.opsForValue().get(key);
    } catch (RedisConnectionFailureException |
             QueryTimeoutException ex) {
        metrics.cacheFailure("product", ex.getClass().getSimpleName());
        // Có thể đọc database nếu limiter cho phép.
    }

    if (json != null) {
        try {
            ProductView cached = deserializeAndValidate(json);
            if (cached != null) {
                metrics.cacheHit("product");
                return cached;
            }
        } catch (RuntimeException invalidPayload) {
            metrics.cacheInvalidPayload("product");
        }
    }

    metrics.cacheMissOrBypass("product");
    ProductView current = productRepository.readPublicView(id);

    if (current != null) {
        try {
            redis.opsForValue().set(
                    key, serialize(current), Duration.ofMinutes(3));
        } catch (RedisConnectionFailureException |
                 QueryTimeoutException ex) {
            metrics.cacheWriteFailure("product");
            // Việc ghi cache thất bại không làm mất kết quả đã đọc từ DB.
        }
    }
    return current;
}
```

Đây là phác thảo để định vị luồng điều khiển. Nó **chưa giải quyết race stale refill**, kiểm soát miss đồng thời, lỗi serialization của nguồn hoặc negative caching. Với ứng dụng thực tế cần thêm truy cập theo tenant/role, kiểm tra phiên bản schema, deadline, circuit breaker, giới hạn số fallback và metrics tại HTTP layer. Bản cache không được thay thế kiểm tra quyền truy cập.

Không dùng catch mọi exception rồi tự động xem thành Redis miss: lỗi lập trình, schema hoặc quyền bị sai cần được ghi nhận riêng để tránh che giấu lỗi hệ thống.

### 5.2. Giới hạn tải khi Redis gặp sự cố

Khi cache bình thường đạt 98% hit, một nguồn xử lý 2.000 request/s có thể chỉ nhận khoảng 40 request/s. Nếu Redis down, nguồn bất ngờ nhận đến 2.000 request/s, tức cao gấp 50 lần so với trạng thái cache khỏe theo mô hình một lookup/một nguồn đọc.

Cần chuẩn bị:

- **Timeout ngắn và deadline tổng** để không treo request ở Redis rồi lại chờ DB quá lâu.
- **Circuit breaker** tránh tiếp tục gửi vô hạn vào Redis đang hỏng; định kỳ thăm dò phục hồi.
- **Bulkhead/semaphore** giới hạn số fallback đồng thời xuống DB.
- **Single-flight/request coalescing** cho cùng key hot, tránh hàng nghìn miss cùng dựng một giá trị.
- **Rate limit và degrade** theo ưu tiên nghiệp vụ, chỉ áp dụng stale-if-error trong giới hạn đã được chấp thuận.
- **Thử nghiệm cold-start** và Redis timeout, không chỉ kiểm tra cache luôn khỏe.

Nếu một luồng bắt buộc đúng dữ liệu nguồn mà DB đang lỗi, trả lỗi có kiểm soát đáng tin hơn việc tự dựng kết quả thành công từ dữ liệu cũ không rõ độ mới.

## 6. Retry, idempotency và trạng thái “không biết”

### 6.1. Timeout không xác nhận lệnh đã thất bại

Khi Redis timeout sau lệnh `DEL`, có hai khả năng:

1. Redis chưa thực thi lệnh nên cache cũ vẫn còn.
2. Redis đã thực thi nhưng response không tới client.

Vì vậy, khi mục tiêu là **vô hiệu hóa key**, retry `DEL` thường an toàn về mặt ngữ nghĩa: xóa key không tồn tại cũng không tạo dữ liệu mới. Lệnh `DEL` trả số key bị xóa; trả `0` không đồng nghĩa invalidation thất bại, vì key có thể đã vắng mặt.

Với thao tác không idempotent như `INCR`, `LPUSH`, `XADD` hoặc cập nhật một trạng thái cộng dồn, retry sau timeout có thể nhân đôi hiệu ứng. Nếu Redis giữ dữ liệu quan trọng kiểu này, cần operation ID/deduplication và thiết kế riêng. Không coi tất cả lệnh Redis đều retry tùy ý.

### 6.2. Retry nghiệp vụ và retry invalidation là hai lớp khác nhau

Giả sử database đã commit thanh toán rồi trả timeout cho client trước khi nhận được xác nhận. Client retry yêu cầu thanh toán có thể tạo giao dịch thứ hai nếu không có idempotency key tại nguồn. Việc event invalidation Redis có thể lặp lại **không giải quyết** idempotency của hành động thanh toán.

Đối với API ghi, nên có:

- ID yêu cầu hoặc idempotency key gắn với nghiệp vụ.
- Unique constraint/trạng thái giao dịch trong database để chống ghi lặp.
- Xử lý optimistic locking hoặc row lock khi có cập nhật đồng thời.
- Outbox event có ID riêng để phát lại an toàn.
- API response phản ánh kết quả DB đã commit; nếu chưa xác định được kết quả DB, client dùng endpoint/status có thể kiểm tra bằng idempotency key.

Nếu DB commit thành công nhưng invalidate thất bại, có nên trả 500? **Không có đáp án chung**. Với một luồng eventual consistency, việc trả 500 dễ khiến client retry một thay đổi đã commit, nên có thể trả kết quả thành công của nghiệp vụ và lưu invalidation pending qua outbox. Với một hợp đồng bắt buộc không được phục vụ cache cũ sau ghi, chỉ trả thành công khi đã đáp ứng điều kiện đã định hoặc hướng client đọc nguồn; có thể cần cơ chế giao dịch khác. Phải tách **thành công của database** khỏi **sự hoàn tất của đồng bộ cache** trong thiết kế API và telemetry.

## 7. Các chiến lược cập nhật và đánh đổi

| Chiến lược | Luồng đơn giản | Ưu điểm | Rủi ro khi lỗi một phần |
|---|---|---|---|
| Cache-aside + invalidate | DB commit → `DEL` | Dễ triển khai, dữ liệu có nguồn chuẩn | Cửa sổ stale; mất invalidate nếu crash nếu không có outbox |
| Cache-aside + outbox | DB update + outbox commit → relay `DEL` | Có thể retry và audit | Đồng bộ bất đồng bộ, vẫn có thời gian stale |
| Write-through | Ứng dụng cập nhật DB và cache trong một luồng | Cache thường gần dữ liệu mới | Một bên thành công, một bên lỗi; không có atomicity chung |
| Write-behind | Ghi Redis rồi flush về DB | Latency ghi thấp | Có thể mất dữ liệu nghiệp vụ trước flush; recovery phức tạp |
| CDC-driven invalidation | DB commit → CDC event → Redis invalidate | Bao phủ nhiều writer trong DB | Lag, duplicate/out-of-order event, backpressure |
| Versioned cache / fencing | Mỗi bản mang version, cập nhật theo thứ tự | Ngăn một số event cũ ghi đè bản mới | Cần version đúng nguồn, logic và marker có vòng đời |
| Strong read from DB | Đọc trực tiếp nguồn khi quyết định quan trọng | Giảm rủi ro đọc stale cache | Độ trễ và tải nguồn cao hơn |

Đây là các **mẫu kiến trúc**, không phải công thức áp dụng một lần cho mọi loại dữ liệu. Cache dùng để hiển thị có thể chấp nhận eventual consistency, còn thanh toán hoặc cấp phát tài nguyên thường cần transaction ở nguồn có thẩm quyền.

### 7.1. Khi nào áp dụng TTL như lưới an toàn?

TTL giúp hạn chế thời gian tồn tại của một bản cache nếu invalidation bị bỏ sót, nhưng không phải bằng chứng dữ liệu luôn đúng. Ví dụ TTL 5 phút là khoảng sống **tính từ lúc entry được ghi**; nếu request đọc giá cũ rồi ghi cache lại sau một lần invalidation, TTL có thể bắt đầu từ thời điểm ghi lại. Một chuỗi lỗi/race hoặc refresh sai có thể khiến dữ liệu cũ tồn tại lâu hơn dự đoán.

TTL nên đi kèm: event invalidation, retry bền vững, version/fencing nếu cần, giám sát độ cũ và kiểm chứng endpoint quan trọng. Redis eviction cũng có thể loại bỏ key chưa hết TTL, nên mọi đường đọc phải chịu được cache miss.

## 8. Race condition khó thấy: cache bị nạp lại bằng dữ liệu cũ

Không phải chỉ khi `DEL` thất bại mới có dữ liệu stale. Xét hai request song song:

```text
t1  Reader A: GET Redis -> MISS
t2  Reader A: SELECT product v7 từ DB (snapshot trước khi cập nhật)
t3  Writer B: UPDATE product thành v8; COMMIT
t4  Writer B: DEL cache:product:42 -> thành công
t5  Reader A: SET cache:product:42 = v7, TTL 300 s
t6  Reader C: GET Redis -> HIT v7 (DB hiện là v8)
```

`DEL` đã trả thành công nhưng **giá trị cũ tái xuất hiện**. Đây là race giữa **cache fill** và **invalidation**. Chỉ áp thứ tự “DB commit trước, DEL sau” vẫn còn cửa sổ này. Sự kiện outbox có thể giúp xóa lại khi relay chạy, nhưng nếu sự kiện chỉ phát đúng một lần và đã xử lý trước bước t5 thì bản cũ vẫn có thể sống tới TTL.

### 8.1. Những cách giảm rủi ro

**Cách A — Giới hạn stale rõ và chấp nhận được:** dùng TTL ngắn, invalidation đủ tin cậy, theo dõi độ lệch. Thích hợp hiển thị dữ liệu ít rủi ro; không tuyên bố linearizability.

**Cách B — Version trong payload và kiểm tra trước khi dùng:** mỗi bản có `version` từ DB. Caller quan trọng đọc version nguồn hoặc lấy dữ liệu trực tiếp DB; nếu cache version thấp thì bỏ qua. Cách này có thêm chi phí đọc version và cần bảo đảm nguồn cung cấp version có thẩm quyền.

**Cách C — Monotonic version/fencing trong Redis:** event cập nhật mang phiên bản mới; Redis giữ **watermark** để từ chối thao tác fill bằng version cũ. Nếu thiết kế đúng, reader A mang v7 sẽ không thể ghi đè sau khi watermark v8 đã được đặt. Redis Lua dùng để so sánh + cập nhật nguyên tử trên một key.

**Cách D — Serialize theo key:** dùng khóa hoặc single-flight cho fill/invalidation nếu phù hợp tải và thời gian giữ khóa; phải tính crash, lease expiry, fencing token và không biến lock thành điểm nghẽn. Chỉ một Redis lock đơn giản không đủ bảo đảm consistency khi lease hết hạn giữa chừng.

**Cách E — Read-your-writes ở client:** sau write, trả giá trị đã commit hoặc bypass cache cho request kế tiếp đến khi quan sát version đủ mới. Đây là một hợp đồng có phạm vi client, không đồng nghĩa mọi reader toàn hệ thống đều thấy ngay.

### 8.2. Ví dụ bảo vệ theo version với Redis Hash và Lua

Giả sử DB có `product.version` tăng đơn điệu. Cache dùng hash với hai field: `version` và `payload`. Khi DB commit version mới, event gửi đến Redis để đặt marker và xóa payload. Khi reader lấy từ DB, reader chỉ được ghi cache nếu version không cũ hơn marker.

**Script nạp cache** (nội dung minh họa chạy bằng `EVAL` hoặc quản lý qua `SCRIPT LOAD`):

```lua
-- KEYS[1]: cache key
-- ARGV[1]: version số nguyên từ database
-- ARGV[2]: payload đã serialize
-- ARGV[3]: TTL mili giây
local incoming = tonumber(ARGV[1])
local current = tonumber(redis.call('HGET', KEYS[1], 'version') or '-1')

if current > incoming then
    return 0  -- Dữ liệu nguồn đọc đã cũ hơn watermark
end

if current == incoming
   and redis.call('HEXISTS', KEYS[1], 'payload') == 1 then
    return 0  -- Đã có bản cùng version, không cần ghi lại
end

redis.call('HSET', KEYS[1],
           'version', ARGV[1],
           'payload', ARGV[2])
redis.call('PEXPIRE', KEYS[1], ARGV[3])
return 1
```

**Script invalidation theo version**:

```lua
-- KEYS[1]: cache key
-- ARGV[1]: version mới đã commit ở database
-- ARGV[2]: TTL giữ marker mili giây
local incoming = tonumber(ARGV[1])
local current = tonumber(redis.call('HGET', KEYS[1], 'version') or '-1')

if current > incoming then
    return 0  -- Event cũ tới muộn: bỏ qua
end

redis.call('HSET', KEYS[1], 'version', ARGV[1])
redis.call('HDEL', KEYS[1], 'payload')
redis.call('PEXPIRE', KEYS[1], ARGV[2])
return 1
```

Khi cache key còn chỉ có `version` mà không có `payload`, reader xem là **MISS** và đọc nguồn; reader không được coi marker là dữ liệu hợp lệ. Trước khi trả cache cần lấy `version` và `payload` trên cùng một lệnh hoặc script để tránh đọc hai trạng thái khác nhau. Dùng `HMGET` cho hai field và giải mã payload theo schema; nếu payload vắng mặt phải bypass.

Phần này là **một kỹ thuật giảm race có điều kiện**, không phải một lời hứa nhất quán mạnh:

- Watermark nằm ở Redis có thể **bị eviction, hết TTL, mất do restart/failover hoặc chưa được outbox relay gửi tới**. Nếu marker biến mất, reader cũ có thể ghi lại v7.
- TTL marker cần vượt thời gian tối đa một lượt đọc DB/fill cũ còn có thể hoàn tất, có tính đến retry, nhưng vẫn phải xử lý lag relay/clock và mất marker. Không có một TTL ngẫu nhiên nào bảo đảm không có race vĩnh viễn.
- Các event phải mang version **đã commit**, lấy từ nguồn; mọi đường ghi phải tuân thủ version.
- Redis Cluster yêu cầu các key trong cùng một Lua script thuộc cùng hash slot; ví dụ trên dùng **một key** để đơn giản hóa. Với nhiều key liên quan, cân nhắc hash tag và ảnh hưởng hotspot.
- `tonumber` trong Lua là số thực; với version 64-bit có thể vượt vùng số nguyên biểu diễn chính xác (2^53). Nếu hệ thống có version rất lớn, dùng biểu diễn/so sánh an toàn phù hợp, tránh chuyển đổi gây sai thứ tự.
- Script không xác nhận DB commit; nó chỉ ràng buộc thứ tự cập nhật **bên trong Redis**. Với yêu cầu đọc chắc chắn mới nhất, tiếp tục dùng database hoặc một cơ chế được thiết kế có bảo đảm tương ứng.

Trong các hệ thống không cần độ chặt đến mức này, outbox + TTL + hợp đồng stale có thể đơn giản và hiệu quả hơn. Độ phức tạp version/fencing phải được biện minh bằng mức rủi ro.

## 9. Event đến sai thứ tự và xử lý lặp

Trong hệ thống có nhiều writer hoặc consumer, sự kiện `product v9` có thể được xử lý trước sự kiện `product v8`. Nếu consumer **SET payload** theo event mà không kiểm tra version, event v8 đến muộn có thể ghi đè dữ liệu mới v9.

Một số quy tắc:

1. Event phải mang `aggregate_id`, `aggregate_version`, `event_id` và thời điểm/loại nghiệp vụ.
2. Consumer thực hiện update theo **version đơn điệu**, bỏ qua version thấp hơn watermark đã thấy.
3. Event cùng ID có thể được phát lại; việc xử lý cần idempotent.
4. Nếu chỉ làm `DEL`, event cũ đến muộn thường gây **miss thừa** chứ không trực tiếp chèn giá trị cũ; tuy nhiên vẫn cần giải quyết stale refill ở đường đọc.
5. Nếu cần bảo đảm thứ tự nghiêm ngặt theo aggregate, dùng partition theo aggregate ID hoặc cơ chế đồng bộ phù hợp; không mặc định mọi queue bảo đảm thứ tự xuyên nhiều partition/worker.
6. Khi consumer có thêm side effect (email, thanh toán, stream publish), `DEL` idempotent không làm các side effect khác tự idempotent.

### 9.1. Tại sao “exactly once” thường là tuyên bố quá mạnh?

Relay có thể gửi thành công đến Redis rồi chết trước khi đánh dấu outbox đã xử lý. Khi hoạt động lại, nó gửi lần nữa. Đó là mô hình **at-least-once** với dedup/idempotency. Để bảo đảm exactly-once hiệu ứng nghiệp vụ trên nhiều hệ thống, cần định nghĩa phạm vi và áp dụng các ràng buộc cụ thể; không suy ra từ việc sử dụng Redis Streams, một queue hay outbox.

**Redis Streams** có thể vận chuyển sự kiện invalidation hoặc nghiệp vụ, nhưng phải thiết kế consumer group, pending entries, ACK và recovery sau crash. Nếu Stream chỉ tồn tại trong Redis còn Redis đang lỗi, nó không tự thay thế **outbox được commit cùng transaction DB**.

## 10. Redis replication, failover và durability có làm hết lỗi không?

Redis có replication, Sentinel, Cluster và persistence. Chúng giúp khả năng sẵn sàng hoặc lưu bền của **Redis**, nhưng không đảm bảo hai hệ thống luôn đồng bộ.

| Cơ chế | Có thể giúp gì | Không tự giải quyết gì |
|---|---|---|
| Redis RDB | Snapshot định kỳ để phục hồi | Một DB commit và Redis invalidate không atomic |
| Redis AOF | Lưu lệnh Redis theo cấu hình fsync | Outbox event DB không được commit cùng AOF |
| Redis replication | Có bản sao để phục vụ HA | Replica có thể trễ, chưa chắc chứa lệnh mới nhất |
| Sentinel | Giám sát và failover cho Redis không Cluster | Không chứng minh cache đã được invalidate ở tất cả reader |
| Redis Cluster | Phân chia hash slot, mở rộng tải | Không tạo giao dịch nguyên tử với SQL database |
| `WAIT` / `WAITAOF` | Có thể tăng xác nhận replication/persistence theo điều kiện lệnh và phiên bản | Không biến Redis thành participant của JDBC transaction |

Nếu một ứng dụng cho phép đọc từ Redis replica, phải tính **replication lag**: một invalidate hoặc update trên primary chưa xuất hiện ở replica ngay lập tức. Đối với cache-aside, tùy mô hình, đọc từ primary sẽ tránh một phần rủi ro lag trong Redis nhưng không xóa được cửa sổ DB/Redis. Với dữ liệu cần quyết định giao dịch chính xác, sử dụng nguồn có thẩm quyền ở mức consistency phù hợp.

Khả năng Redis key mất vì eviction, TTL hay failover là một phần bình thường của cache, nên hệ thống phải tái tạo an toàn, tránh mất thông tin nghiệp vụ và không suy diễn `GET nil` là database cũng không còn bản ghi.

## 11. Kiểm thử lỗi một phần bằng fault injection

Các test đường thuận chỉ chứng minh hệ thống hoạt động khi mọi dịch vụ khỏe. Muốn kiểm chứng thiết kế, cố ý tạo lỗi tại các mốc đã xác định trong môi trường tách biệt.

### 11.1. Ma trận thử nghiệm

| Tình huống tiêm lỗi | Bước tác động | Kỳ vọng tối thiểu |
|---|---|---|
| Database rollback | Trước commit | Outbox rollback theo; không gửi xác nhận ghi thành công |
| Redis không truy cập được | Sau khi DB commit | DB giữ dữ liệu mới, outbox còn pending, relay retry |
| Java process crash | Sau commit, trước `DEL` | Event đã commit được xử lý sau restart |
| Redis xử lý `DEL` nhưng ACK bị mất | Trước khi relay đánh dấu event | Relay lặp lại an toàn; event cuối cùng processed |
| Đảo thứ tự event | v9 trước v8 | Không ghi đè v9 bằng payload v8 |
| Reader A cache miss trước khi writer B commit | Reader fill sau invalidation | Race được phát hiện; các policy version/fencing làm việc như dự kiến |
| Redis read timeout | Trong `GET` | Fallback có giới hạn; không đánh đồng lỗi với key không tồn tại |
| Redis down + DB quá tải | Trong fallback | Giới hạn request, phản hồi lỗi rõ, tránh cascade |
| Redis Cluster failover | Khi đang invalidation | Không đánh mất event pending; kiểm tra lag và consistency |
| Payload sai schema hoặc bị lỗi | Trả về cache hit | Không phục vụ dữ liệu sai; tái tạo hoặc báo lỗi rõ |
| Lệnh invalidation trùng | Relay replay cùng event | Không tạo side effect nghiệp vụ lặp |
| TTL hết trước khi relay | Cache miss bình thường | Đọc lại DB đúng, outbox vẫn hoàn tất theo policy |

Có thể thử trên Docker/testcontainers hoặc môi trường staging bằng cách chặn network, restart service, tắt Redis, đặt timeout, cho consumer tạm dừng rồi chạy lại. Thực hiện đúng giới hạn môi trường đã được cho phép, không tiêm lỗi vào production khi chưa có quy trình quản trị phù hợp.

### 11.2. Các assertion có giá trị

Trong test, cần xác nhận **trạng thái thật sau lỗi**, không chỉ assertion mã HTTP:

```text
Given:
  DB product id=42, version=7, price=100
  Redis có cache v7
When:
  Cập nhật DB price=120, version=8
  Redis DEL thất bại vì timeout
Then:
  DB trả version=8, price=120
  Outbox chứa event v8 pending
  API không báo rằng DB rollback nếu commit đã thành công
When:
  Redis hoạt động lại và outbox relay retry thành công
Then:
  Event được đánh dấu processed
  Đọc lại không trả cache version cũ quá giới hạn hợp đồng
  Metric invalidation lag phản ánh thời gian chậm
```

Với eventual consistency, test có thể chờ đến một **deadline có giới hạn** rồi kết luận PASS/FAIL; không chờ vô hạn cho đến khi điều kiện tình cờ xảy ra. Nếu freshness SLO yêu cầu 99,9% invalidation hoàn tất trong 10 giây, cần đo phân phối thời gian chờ chứ không chỉ xác nhận cuối cùng có một lần thành công.

### 11.3. Một bài test race có thể tái lập

Sử dụng barrier/latch ở service test:

1. Reader A `GET` Redis thấy MISS; dừng A ngay sau khi lấy DB version 7.
2. Writer B cập nhật DB thành version 8, commit và chạy invalidation thành công.
3. Cho A tiếp tục thực hiện cache fill với version 7.
4. Reader C kiểm tra Redis và kết quả API.
5. Chạy cùng lịch với cache-aside thường và với cơ chế version/fencing. Ghi rõ vì sao trường hợp đầu có thể stale.

Đây là kiểm thử quan trọng vì lỗi race có thể xuất hiện rất hiếm trong production nhưng khó phân tích sau khi xảy ra.

## 12. Quan sát và cảnh báo để phát hiện lệch dữ liệu

Cần quan sát cả quá trình **từ DB commit đến cache được điều chỉnh**, đồng thời theo dõi nguồn và request.

| Nhóm metric | Ví dụ | Ý nghĩa |
|---|---|---|
| DB write | `db_write_success_total`, `db_write_conflict_total` | Commit và conflict ở nguồn |
| Outbox | `outbox_pending_events`, `outbox_oldest_age_seconds` | Event bị tồn đọng và thời gian chờ |
| Relay | `cache_invalidation_attempt_total`, `cache_invalidation_failure_total` | Retry và lỗi kết nối |
| Lag | `cache_invalidation_lag_seconds` histogram | Khoảng từ DB commit đến ACK Redis |
| Cache lookup | `cache_hit_total`, `cache_miss_total`, `cache_error_total` | Tỷ lệ cache hit và bypass |
| Độ mới | `cache_stale_detected_total`, `cache_version_reject_total` | Bản stale và từ chối ghi version cũ |
| API | p50/p95/p99, error/timeout, source fallback | Trải nghiệm thực tế |
| Redis | `INFO stats`, `INFO memory`, `INFO persistence` | Health và hành vi cache |
| Database | QPS, CPU, lock wait, pool saturation | Tải tăng khi cache gặp vấn đề |

Đừng gắn `product_id`, `user_id` hoặc raw Redis key vào label của hệ thống metrics vì cardinality và dữ liệu nhạy cảm. Dùng route và cache family; lưu event ID/aggregate ID trong log có kiểm soát khi cần truy vết.

Một số ngưỡng cảnh báo **minh họa**:

- Event outbox lâu nhất chưa xử lý `> 30 giây` trong khi freshness target là 10 giây.
- Tỷ lệ invalidation failure tăng bất thường sau deploy.
- Cache stale detection tăng, nhưng chỉ số `DEL` thành công vẫn cao: nghi ngờ stale refill hoặc đọc Redis replica trễ.
- Cache hit ratio sụt mạnh và origin QPS/p99 tăng: nghi ngờ Redis outage, eviction, TTL mass expiry hoặc invalidation storm.

**Lưu ý về ý nghĩa metric:** `cache_invalidation_lag_seconds` đo đến thời điểm Redis ACK của relay, không chứng minh mọi reader đã ngừng thấy giá trị cũ trong các trường hợp có race, replica lag hoặc local cache phía ứng dụng. Muốn đo “freshness người dùng thấy” cần sampling/kiểm chứng giá trị ở tầng đọc.

## 13. Runbook khi phát hiện Redis và database lệch nhau

Một quy trình xử lý sự cố cần giúp người vận hành đưa ra quyết định mà không làm hỏng nguồn dữ liệu.

### Bước 1 — Xác định nguồn có thẩm quyền

Với cache-aside, database là nguồn chuẩn. Kiểm tra bản ghi thực tế, transaction/version đã commit và độ mới yêu cầu. Nếu chưa xác định transaction DB đã commit hay chưa, dùng idempotency key hoặc truy vấn trạng thái nghiệp vụ trước khi phát lại yêu cầu.

### Bước 2 — Xác nhận phạm vi lỗi

Xem Redis có liên lạc được không, key/value version nào đang tồn tại, các ứng dụng có cùng hiện tượng không, có local cache/CDN phía trước không, có đang đọc Redis replica không. Xem outbox pending, consumer lag và event bị retry.

### Bước 3 — Bảo vệ truy cập

Nếu dữ liệu stale gây rủi ro, tạm bypass cache hoặc chuyển các endpoint quan trọng sang đường đọc nguồn với giới hạn tải. Nếu database không chịu nổi toàn bộ traffic, dùng feature flag giảm tính năng không cốt lõi, rate limit, admission control hoặc trả lỗi có kiểm soát.

### Bước 4 — Khôi phục cơ chế invalidation

Khắc phục Redis connectivity, quyền ACL, routing, failover hoặc consumer lỗi; chạy lại outbox pending với backoff. Với một số key cụ thể và đã xác nhận DB là nguồn chuẩn, có thể invalidation lại sau khi đánh giá ảnh hưởng. Đừng dùng `FLUSHALL` trên production để “xử lý cho chắc”: thao tác này có thể xóa trạng thái không phải cache và gây cache stampede nghiêm trọng.

### Bước 5 — Đối soát

Kiểm tra version và payload đại diện theo cache family; đối soát cả nguồn DB, Redis và API response. Nếu có lỗi event bị mất do bug, có thể dùng job reconciliation theo danh sách aggregate đã thay đổi hoặc một cơ chế quét có giới hạn. Không chạy `KEYS *` diện rộng trên Redis production để kiểm kê.

### Bước 6 — Đóng sự cố có bằng chứng

Lưu timeline, số event pending, max/p99 lag, tỉ lệ dữ liệu stale được quan sát, độ trễ API và thay đổi cấu hình. Điều chỉnh test fault injection, TTL hoặc luồng outbox để lỗi tương tự được phát hiện sớm hơn.

## 14. Những sai lầm phổ biến

| Sai lầm | Vì sao sai | Cách khắc phục |
|---|---|---|
| Xóa Redis trước DB commit | Reader có thể nạp lại dữ liệu cũ trước khi commit | DB commit rồi mới invalidate |
| Tin rằng `@Transactional` bao cả Redis | Transaction manager không tự atomic với Redis | Outbox/compensation và hợp đồng consistency rõ |
| Gọi `DEL` sau commit nhưng không có retry bền vững | Crash giữa hai bước làm mất invalidation | Commit outbox event cùng DB |
| Nhận timeout `DEL` là lệnh chắc chắn chưa chạy | ACK có thể bị mất sau khi Redis đã xử lý | Retry idempotent và kiểm chứng |
| Đánh dấu outbox “processed” trước khi gọi Redis | Crash có thể bỏ qua event vĩnh viễn | Chỉ ACK sau thao tác thành công |
| Cho consumer event v8 ghi đè v9 | Event có thể đến sai thứ tự | Version monotonic/fencing |
| Chỉ xét `DEL` thành công | Reader cũ có thể cache lại v7 sau `DEL` | Test stale refill và dùng policy phù hợp |
| Dùng TTL để hứa không stale | TTL bắt đầu khi set, refresh/race có thể gia hạn | Theo dõi version/freshness hoặc bypass DB |
| Redis lỗi thì trả 404 | Timeout không phải “không tồn tại” | Phân biệt MISS, ERROR và NOT_FOUND |
| Bật fallback vô giới hạn | DB sập khi mất cache | Bulkhead, deadline, circuit breaker |
| Retry toàn bộ yêu cầu ghi khi response lỗi | DB có thể đã commit, nghiệp vụ bị thực hiện lặp | Idempotency key và kiểm tra trạng thái DB |
| Coi replication/AOF là giao dịch xuyên hệ thống | Chỉ bảo vệ phần Redis ở một mức nào đó | Xác định riêng consistency DB/Redis |
| Xóa mọi key để xử lý bất đồng bộ | Dễ gây mất dữ liệu khác và tăng tải nguồn | Invalidate có phạm vi, đối soát và rollback |

## 15. Bài tập thực hành

### Bài tập A — Phân tích ma trận lỗi

Một dịch vụ ghi giá sản phẩm vào PostgreSQL, Redis giữ `cache:product:42` với TTL 10 phút. Lúc 10:00, DB đã commit giá mới. Lệnh `DEL` bị timeout; Redis giữ bản cũ tới 10:09. Hệ thống cam kết dữ liệu hiển thị không cũ quá 60 giây.

Hãy trả lời:

1. Database có cần rollback vì Redis timeout không? Vì sao?
2. SLO về freshness có đạt không?
3. Nên lưu bằng chứng nào để phân biệt invalidate bị thất bại và ACK bị mất?
4. Thiết kế một bản ghi outbox, retry/backoff và cảnh báo khi event chưa xử lý quá 60 giây.
5. Nếu đây là giá **dùng để tính tiền thanh toán**, đường đọc nào phải thay đổi?

### Bài tập B — Phân tích concurrency

Có ba tác vụ: Reader A, Writer B và Reader C. Lịch sự kiện:

```text
A: Redis miss -> DB read version 12
B: DB commit version 13 -> Redis DEL success
A: Redis SET version 12 with TTL 5 minutes
C: Redis hit version 12
```

Hãy giải thích vì sao “DB commit trước, DEL sau” vẫn không đủ. Vẽ sơ đồ hoặc viết test barrier/latch tái lập tình huống. So sánh ít nhất hai lựa chọn: chấp nhận stale có giới hạn, hoặc version watermark/fencing. Chỉ ra điều gì xảy ra nếu watermark bị eviction.

### Bài tập C — Thiết kế outbox trong Java

Thiết kế API thay đổi tên sản phẩm, database có optimistic locking. Trong cùng transaction, ghi thay đổi sản phẩm và một outbox event duy nhất. Xây consumer có cơ chế claim, retry, đánh dấu processed sau Redis ACK. Tạo bài kiểm tra khi:

- Database rollback.
- Redis down 5 phút rồi hoạt động trở lại.
- Relay chết sau `DEL` nhưng trước khi update processed.
- Event version 15 đến sau version 16.

Với mỗi trường hợp, xác nhận database version, outbox pending, cache value, trạng thái HTTP và metric cảnh báo.

### Bài tập D — Kiểm tra khả năng chịu lỗi của đường đọc

Ứng dụng phục vụ 3.000 request/s, cache hit ratio 99%; mỗi request khi miss phải đọc DB. Ước lượng DB QPS bình thường theo mô hình một lookup/một DB read. Khi Redis down hoàn toàn, DB có thể nhận tối đa bao nhiêu QPS nếu không giới hạn fallback? Nếu giới hạn an toàn của DB là 300 QPS, đề xuất cơ chế admission/rate limit và phản hồi cho phần request còn lại.

*Gợi ý:* lúc cache khỏe có khoảng 30 DB reads/s; lúc cache down có thể lên 3.000 reads/s nếu không có biện pháp giảm tải, vượt khả năng nguồn gấp 10 lần.

## 16. Câu hỏi tự kiểm tra

1. Partial failure giữa DB và Redis khác một database rollback như thế nào?
2. Vì sao `MULTI`/`EXEC` và `@Transactional` không tạo transaction chung?
3. Database đã commit, Redis `DEL` timeout: có thể khẳng định Redis chưa xóa key không?
4. Vì sao cache invalidation phải đặt sau commit?
5. Transactional outbox bảo đảm điều gì và **không** bảo đảm điều gì?
6. Vì sao `DEL` retry tương đối an toàn nhưng `INCR` retry có thể nguy hiểm?
7. Có thể xuất hiện cache stale sau khi `DEL` thành công không? Hãy đưa lịch sự kiện.
8. Event invalidation nhận không đúng thứ tự có thể gây hậu quả gì?
9. `TTL` có thay thế được cam kết read-your-writes không?
10. Nếu Redis là nơi duy nhất lưu session hoặc event nghiệp vụ thì chính sách xử lý có gì khác?
11. Đo thời gian outbox lag có đủ để xác nhận người dùng không còn thấy dữ liệu cũ không?
12. Khi Redis sập, vì sao fallback DB phải có giới hạn concurrency?
13. Trong Redis Cluster, sử dụng Lua nhiều key cần thỏa yêu cầu gì?
14. Khi nào cần bỏ qua cache và đọc trực tiếp database có thẩm quyền?

## Tài liệu tham khảo

- Redis, *Transactions*: https://redis.io/docs/latest/develop/using-commands/transactions/
- Redis, *Key expiration*: https://redis.io/docs/latest/commands/expire/
- Redis, *DEL*: https://redis.io/docs/latest/commands/del/
- Redis, *EVAL*: https://redis.io/docs/latest/commands/eval/
- Redis, *Persistence*: https://redis.io/docs/latest/operate/oss_and_stack/management/persistence/
- Redis, *Replication*: https://redis.io/docs/latest/operate/oss_and_stack/management/replication/
- Redis, *Streams*: https://redis.io/docs/latest/develop/data-types/streams/
- PostgreSQL, *Transaction Isolation*: https://www.postgresql.org/docs/current/transaction-iso.html/
- Spring Framework, *Transaction Management*: https://docs.spring.io/spring-framework/reference/data-access/transaction.html/

> **Ghi nhớ:** Với cache có nguồn dữ liệu ở database, thay đổi nghiệp vụ được xác nhận bằng transaction của nguồn. Redis có thể thất bại riêng, nên cần cơ chế khôi phục invalidation sau commit, xử lý timeout/idempotency, kiểm soát reader ghi lại dữ liệu cũ và đo độ lệch thực tế. Nếu một quyết định không chấp nhận dữ liệu stale, hãy thực hiện quyết định tại nguồn có thẩm quyền và theo mức cô lập phù hợp.
