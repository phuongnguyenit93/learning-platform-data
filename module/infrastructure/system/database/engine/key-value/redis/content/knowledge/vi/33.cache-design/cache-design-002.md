# Cache-aside và vòng đời đọc–ghi

## Mục tiêu và bối cảnh

Trong module **DATABASE_ENGINE_KEY_VALUE_REDIS**, Redis là hệ thống dữ liệu khóa–giá trị với String, Hash, Set, Sorted Set, Streams, TTL, lưu bền, replication và clustering. Một ứng dụng Java thường dùng Redis làm **cache** để giảm độ trễ đọc và tải cho cơ sở dữ liệu chính. Chương **Thiết kế bộ nhớ đệm** cần trả lời được: ai tạo giá trị cache, khi nào cache hết hiệu lực, ghi vào đâu trước, và làm sao tránh đọc dữ liệu sai khi nhiều request chạy đồng thời?

**Cache-aside** (*lazy loading*) là mẫu thiết kế mà **ứng dụng trực tiếp điều phối cache**: kiểm tra Redis trước, đọc DB khi miss, sau đó nạp kết quả; khi dữ liệu nguồn thay đổi, ứng dụng vô hiệu hóa cache. DB vẫn là **source of truth**, còn cache có thể mất, hết hạn hoặc được tái tạo.

Sau bài học, bạn có thể:

1. Diễn giải luồng **cache hit → trả kết quả** và **cache miss → đọc DB → fill cache**.
2. Thực hiện ghi theo thứ tự **DB transaction → commit → invalidate** và nhận diện giới hạn nhất quán.
3. Thiết kế key, TTL, negative cache, serialization, eviction và Java client.
4. Phân tích race giữa reader và writer, hiện tượng stampede/avalanche và cách giảm thiểu.
5. Đặt tiêu chí quan sát hit rate, độ trễ, tải DB, sự cố Redis và dữ liệu stale.

## 1. Redis đứng ở đâu trong kiến trúc cache-aside?

Giả sử API bán hàng dùng PostgreSQL lưu `products(id, name, price, version)`; yêu cầu đọc thông tin sản phẩm xuất hiện nhiều hơn yêu cầu cập nhật. Một bản cache dạng JSON được lưu dưới key `catalog:product:v1:123` với TTL khoảng 5 phút.

```mermaid
flowchart LR
  U["Web / Mobile"] --> A["Java API"]
  A -->|"1. GET key"| R[("Redis cache")]
  R -->|"hit: trả JSON"| A
  R -.->|"miss"| A
  A -->|"2. SELECT product"| D[("SQL Database")]
  D -->|"3. product"| A
  A -->|"4. SET key EX ttl"| R
  A --> U
```

Ứng dụng là bên quyết định key, serialization, thời hạn sống và thời điểm invalidate. Redis **không tự biết** một dòng PostgreSQL vừa thay đổi.

| Khái niệm | Cách hiểu |
| --- | --- |
| Cache hit | Redis có bản sao hữu dụng, ứng dụng không cần đọc DB cho dữ liệu đó. |
| Cache miss | Key không có hoặc không sử dụng được; ứng dụng phải lấy nguồn gốc. |
| Cache fill | Ứng dụng ghi kết quả DB vào Redis. |
| Invalidation | Xóa hoặc làm hết hiệu lực bản sao khi dữ liệu nguồn đổi. |
| TTL / expiry | Key mất hiệu lực khi hết thời gian sống. |
| Eviction | Redis loại key do chính sách bộ nhớ, có thể sớm hơn TTL. |
| Stale data | Bản sao khác với phiên bản dữ liệu đã commit trong DB. |

Cache-aside phù hợp với dữ liệu **đọc nhiều, viết ít hơn, có thể tái tạo**, và có mức stale chấp nhận được. Không lấy cache stale làm căn cứ duy nhất cho số dư, thanh toán, chống gian lận, phân quyền hoặc bất kỳ quyết định nào bắt buộc nhất quán mạnh.

### So sánh với cách cache khác

| Mẫu | Khi miss | Khi ghi |
| --- | --- | --- |
| **Cache-aside** | Ứng dụng tự đọc DB và tự nạp cache. | Thường ghi DB rồi xóa cache sau commit. |
| Read-through | Thư viện/lớp cache tự tải từ nguồn. | Phụ thuộc provider và chính sách. |
| Write-through | Luồng đọc tùy thiết kế. | Lớp cache phối hợp ghi tới nguồn. |
| Write-behind | Có thể đọc từ lớp cache. | Ghi nguồn sau, phải giải quyết độ bền, retry và mất dữ liệu. |

Bài này sử dụng cache-aside; ghi nghiệp vụ **không được coi là thành công chỉ vì `SET` trong Redis thành công**.

## 2. Vòng đời đọc: cache hit và cache miss

```mermaid
sequenceDiagram
  participant C as Client
  participant A as Java API
  participant R as Redis
  participant D as Database
  C->>A: GET /products/123
  A->>R: GET catalog:product:v1:123
  alt Hit
    R-->>A: JSON sản phẩm v7
    A-->>C: Response
  else Miss
    R-->>A: nil
    A->>D: SELECT ... WHERE id = 123
    D-->>A: Sản phẩm v7
    A->>R: SET key JSON EX 300
    A-->>C: Response
  end
```

Luồng đọc cơ bản:

1. Xây key theo entity ID, tenant, locale và version schema nếu có ảnh hưởng.
2. `GET` Redis. Hit thì deserialize và trả kết quả nếu bản sao hợp lệ.
3. Miss thì đọc DB. Nếu DB trả bản ghi, serialize và `SET` với TTL, sau đó trả kết quả.
4. Nếu Redis tạm không sẵn sàng, áp dụng fallback sang DB có giới hạn tải. Nếu DB lỗi, không giả định cache có thể thay thế nguồn đúng trong mọi nghiệp vụ.

Pseudocode:

```text
getProduct(id):
    key = "catalog:product:v1:" + id
    value = redis.GET(key)
    if value != nil:
        return deserialize(value)

    row = database.findById(id)
    if row == null:
        return NOT_FOUND

    redis.SET(key, serialize(row), EX = ttlWithJitter())
    return row
```

Lần cache miss chịu chi phí Redis + DB + fill cache, có thể **chậm hơn** đọc thẳng DB. Chỉ khi có đủ lượt hit, cache mới mang lại lợi ích tổng thể về tải và độ trễ.

### 2.1. Gắn TTL ngay khi tạo key

```bash
SET catalog:product:v1:123 "{\"id\":123,\"priceVnd\":15000000,\"version\":7}" EX 300
GET catalog:product:v1:123
TTL catalog:product:v1:123
PTTL catalog:product:v1:123
```

`SET ... EX 300` tạo giá trị và TTL trong **cùng một lệnh**. Nếu tách `SET` và `EXPIRE`, ứng dụng có thể chết giữa hai lệnh khiến key tồn tại vô hạn. Cần nhớ một `SET` mặc định ghi đè cùng key có thể bỏ TTL đang có nếu không dùng tùy chọn giữ TTL phù hợp.

Kết quả `TTL`:

- Số không âm: thời gian còn lại (giây).
- `-1`: key tồn tại nhưng không có TTL.
- `-2`: key không tồn tại, có thể do chưa ghi, hết hạn hoặc đã bị xóa.

TTL không đồng nghĩa key luôn tồn tại đến thời điểm đó: eviction hoặc `DEL` có thể loại key sớm hơn.

### 2.2. Kết quả không tồn tại và negative caching

Nếu ID sản phẩm không có trong DB, mỗi request sẽ miss, gây truy vấn DB lặp lại. Có thể lưu sentinel riêng `__NOT_FOUND__` 10–30 giây (*negative caching*) để giảm **cache penetration**.

Tuy nhiên, cần xóa negative-cache khi bản ghi được tạo; nếu không API có thể trả 404 dù DB đã có sản phẩm. Không chia sẻ kết luận phụ thuộc quyền truy cập giữa người dùng/tenant. Một `403 Forbidden` không phải `404 Not Found` chung để cache vào key công khai. Có thể tránh negative caching khi sự hiện diện của dữ liệu phải được phản ánh ngay lập tức.

## 3. Vòng đời ghi: DB commit rồi xóa cache

Đối với bản ghi sản phẩm:

```mermaid
sequenceDiagram
  participant C as Client
  participant A as Java API
  participant D as SQL Database
  participant R as Redis
  C->>A: PATCH /products/123
  A->>D: BEGIN; UPDATE products
  D-->>A: Updated
  A->>D: COMMIT
  D-->>A: Commit successful
  A->>R: DEL catalog:product:v1:123
  R-->>A: Số key bị xóa
  A-->>C: Response theo kết quả ghi
```

Việc xóa cache **sau khi transaction commit** giúp lượt miss tiếp theo đọc dữ liệu mới từ DB nếu không có race. Hai điểm quan trọng:

- Nếu **xóa cache trước commit**, một reader có thể miss, đọc giá trị **cũ** vẫn đang được DB công bố, rồi nạp lại cache. Writer sau đó commit nhưng cache chứa bản cũ.
- Nếu **SET cache giá trị mới trước commit**, transaction DB có thể rollback trong khi Redis đã công bố một giá trị chưa từng commit. Ghi DB rồi invalidate thường đơn giản hơn việc giữ hai bản ghi đồng bộ.

Đừng nhầm việc lệnh SQL `UPDATE` chạy xong với transaction đã **COMMIT**. Trong Spring, `@Transactional` có thể commit **sau khi thân phương thức trả về**. Gọi `redis.delete` ngay giữa method có thể xảy ra sớm hơn commit. Cần sử dụng `afterCommit` hoặc kiến trúc sự kiện phù hợp.

| Mốc | Trạng thái DB | Trạng thái cache |
| --- | --- | --- |
| T0: trước ghi | v7 | v7 |
| T1: UPDATE trong transaction | v8 chưa commit | v7 |
| T2: COMMIT | v8 | v7 (tạm stale) |
| T3: DEL thành công | v8 | Không có key |
| T4: Reader miss, SELECT, SET | v8 | v8 |

Ngay cả khi mọi lệnh thành công, khoảng **T2–T3** là cửa sổ có thể đọc stale. Một người dùng cần *read-your-writes* có thể phải đọc trực tiếp DB cho đường đọc ngay sau ghi hoặc dùng cơ chế version/consistency mạnh hơn.

### 3.1. Nếu Redis DEL thất bại sau commit?

SQL transaction và Redis là hai hệ thống độc lập: `MULTI/EXEC` hay Lua chỉ bảo đảm atomic trong phạm vi Redis, **không bao trùm COMMIT của SQL DB**. Nếu process chết sau commit nhưng trước invalidate, Redis có thể giữ phiên bản cũ đến TTL; nếu Redis không có TTL, sai lệch có thể kéo dài hơn.

Khi yêu cầu invalidate tin cậy, dùng **transactional outbox**:

1. Cùng transaction SQL, ghi dữ liệu mới và một event outbox chứa entity ID, version, loại thay đổi.
2. Worker/CDC đọc event đã commit, xóa key cache, retry khi Redis lỗi và ghi nhận việc đã xử lý.
3. Theo dõi độ trễ outbox, idempotency và sự kiện đến sai thứ tự; thiết kế thêm version guard nếu cần.
4. Dùng dữ liệu nguồn cho những quyết định yêu cầu nhất quán mạnh.

**Redis Pub/Sub không phải kênh sự kiện bền vững**: subscriber rớt kết nối sẽ mất message. Redis Streams có lưu trữ và consumer group nhưng vẫn cần kiến trúc khởi tạo event từ transaction gốc, retry, ACK và retention đúng.

## 4. Race condition: vì sao DEL sau commit vẫn chưa đủ?

### 4.1. Reader nạp lại bản cũ sau khi writer vừa xóa

```text
T0: Redis không có key product:123
T1: R1 GET → MISS
T2: R1 SELECT DB → version=7; bị chậm trước khi SET
T3: W  COMMIT DB → version=8
T4: W  DEL cache → không có key để xóa
T5: R1 SET cache = version=7 EX 300
T6: R2 GET → HIT version=7, dù DB đã version=8
```

Đây là **stale repopulation**. Thứ tự “commit rồi xóa” không chặn một reader đã đọc giá trị cũ ghi vào cache sau lần xóa. TTL giới hạn tuổi thọ key được tạo nhưng **không đưa ra cam kết nhất quán tức thời**.

Các giải pháp có mức độ phức tạp khác nhau:

- Chấp nhận stale có thời hạn với TTL ngắn nếu nghiệp vụ cho phép.
- Gắn version/sequence với dữ liệu và dùng một **watermark hoặc tombstone đáng tin cậy** để ngăn reader phiên bản cũ ghi lại. Chỉ so sánh với phiên bản cache **hiện có** chưa đủ vì key có thể đã bị xóa.
- Dùng invalidation đáng tin cậy (outbox/CDC) và kiểm tra version trước khi trả hoặc fill khi SLO yêu cầu.
- Buộc đọc DB trên đường quan trọng; cân nhắc thay đổi kiến trúc nếu cần strong consistency.

Mẹo **xóa hai lần, lần thứ hai sau một khoảng chờ** có thể giảm xác suất race trong vài hệ thống nhưng không bảo đảm: reader có thể treo lâu hơn khoảng chờ.

### 4.2. Hai writer và thứ tự sự kiện

W1 commit v8, W2 commit v9. Nếu cả hai cùng **ghi đè cache** từ dữ liệu của mình, W1 có thể set v8 **sau** W2, gây lùi phiên bản. Invalidation bằng `DEL` đơn giản hơn, nhưng race với reader fill vẫn tồn tại; event outbox xử lý trễ có thể xóa cache mới hơn (gây thêm miss), nên cần cân nhắc version và idempotency.

### 4.3. Stampede, penetration, avalanche

| Tình huống | Diễn biến | Cách giảm tác động |
| --- | --- | --- |
| **Cache stampede** | 1.000 request cùng miss một key hot và cùng truy vấn DB | Singleflight/coalescing, lock theo key có TTL, stale-while-revalidate nếu được phép |
| **Cache penetration** | Nhiều ID không tồn tại luôn miss | Negative caching ngắn hạn, xác thực ID, rate limit |
| **Cache avalanche** | Nhiều key hết hạn cùng lúc hoặc Redis không khả dụng | TTL jitter, prewarm key hot, giới hạn đồng thời fallback và bảo vệ DB |

Để giảm stampede xuyên nhiều instance, có thể dùng lock tạm:

```bash
SET lock:catalog:product:123 unique-token NX PX 3000
```

Chỉ request lấy lock mới tải từ DB; các request còn lại đợi có giới hạn và đọc lại cache hoặc dùng fallback. Cần **giải phóng lock có kiểm tra token bằng thao tác nguyên tử** (ví dụ Lua: GET token rồi DEL trong cùng script). Không gọi `DEL lockKey` không điều kiện, vì lock cũ có thể đã hết hạn và được instance khác sở hữu. Lock giảm tải, không tự bảo đảm mọi thao tác nghiệp vụ nhất quán trong failover.

## 5. Thiết kế cache key, serialization và TTL

### 5.1. Cache key phải phản ánh đúng dữ liệu

Ví dụ:

```text
catalog:product:v1:123
catalog:product:v1:tenant42:123
catalog:category:list:v2:tenant42:tablet:page1
catalog:product-missing:v1:123
```

Tên key thể hiện namespace, loại nội dung, version schema, entity ID và tenant/locale/currency nếu những yếu tố đó làm dữ liệu khác nhau. Không chứa mật khẩu, token hoặc thông tin nhạy cảm ngay trong key.

Với **Redis Cluster**, key có hash tag dạng `{group}` được định tuyến vào cùng slot khi cần thao tác nhiều key; lạm dụng cùng một tag cho mọi product có thể dồn tải lên một shard. Các truy vấn product độc lập thường không cần ép chung slot.

Dữ liệu có thể là String chứa JSON hoặc Redis Hash chứa các field. Nếu dùng Hash, phải xác định rõ cấp key/field được đặt TTL theo phiên bản Redis và client thực tế. Các cache danh sách phân trang, Sorted Set ranking hoặc tập sản phẩm theo danh mục cần liệt kê **mọi phụ thuộc** để invalidate đúng; đổi giá của một sản phẩm có thể ảnh hưởng nhiều list/ranking.

### 5.2. Serialization và migration

JSON dễ debug nhưng tốn byte và CPU; Protobuf/MessagePack có thể hiệu quả hơn tùy ứng dụng. Version schema trong key (ví dụ `v1`, `v2`) cho phép triển khai song song và để TTL dọn key cũ. Khi deserialize hỏng, hãy xóa bản cache không dùng được và đọc DB; phải đo số lần cache corruption thay vì che mọi lỗi thành hit.

Đừng biến dữ liệu cache thành nguồn kiểm tra quyền không có revalidation, và tránh các format deserialize có thể thực thi hành vi không an toàn.

### 5.3. TTL theo tính chất dữ liệu

| Dữ liệu | TTL thử nghiệm | Rủi ro |
| --- | --- | --- |
| Chi tiết sản phẩm ít đổi | 5–15 phút | Nếu invalidate lỗi, có thể stale |
| Danh sách bán chạy | 30–120 giây | Thay đổi nhanh, nhiều hot key |
| Negative cache cho ID sai | 10–30 giây | Vừa tạo bản ghi nhưng vẫn báo không có |
| Cấu hình công khai | 1–10 phút | Phải invalidation khi publish |
| Số dư, hạn mức, quyền truy cập | Không dựa vào cache stale để quyết định | Yêu cầu nhất quán mạnh hoặc kiểm tra nguồn |

Các ngưỡng chỉ dùng **để bắt đầu đo và tinh chỉnh**, không phải mặc định an toàn. Dùng jitter để tránh nhiều key hết hạn đồng thời, chẳng hạn TTL ngẫu nhiên trong khoảng **240–360 giây**. Không lấy “hit rate càng cao càng tốt” làm mục tiêu duy nhất, vì TTL dài cũng có thể kéo dài stale.

### 5.4. Bộ nhớ và eviction

Nếu Redis là cache chuyên dụng, thiết lập `maxmemory` và `maxmemory-policy` theo workload; có thể thử `allkeys-lru` hoặc `allkeys-lfu` và đo hit rate/latency. Nếu Redis dùng chung cho Streams, session hay trạng thái cần lưu bền, eviction trên mọi key có thể gây mất dữ liệu không thuộc cache.

- **Expiration:** key hết TTL.
- **Eviction:** key bị Redis loại sớm vì chính sách bộ nhớ.
- **Invalidation:** ứng dụng chủ động làm cache hết hiệu lực.

Ba hiện tượng đều có thể khiến ứng dụng nhìn thấy miss, nhưng cần theo dõi bằng metric khác nhau.

## 6. Triển khai Java: Spring Data Redis và SQL DB

Ví dụ dùng Spring Boot, `StringRedisTemplate`, Jackson và `TransactionTemplate`. Giả định có `Product` (DTO serializable) và `ProductRepository` hỗ trợ `Optional<Product> findById(long id)`, `void updatePrice(long id, long priceVnd)`; chúng thao tác trên **cùng SQL DB** với transaction manager. Đây là mẫu luồng cơ bản, chưa xử lý stampede hay version guard. Sản phẩm trong ví dụ có ID toàn cục và dữ liệu công khai; ứng dụng đa tenant phải đưa tenant vào key và xác thực quyền.

### 6.1. Đọc: cache → DB → fill

```java
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.dao.DataAccessException;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.support.TransactionSynchronization;
import org.springframework.transaction.support.TransactionSynchronizationManager;
import org.springframework.transaction.support.TransactionTemplate;

import java.time.Duration;
import java.util.Optional;
import java.util.concurrent.ThreadLocalRandom;

@Service
public class ProductCacheService {
    private static final Logger log =
        LoggerFactory.getLogger(ProductCacheService.class);

    private final ProductRepository repository;
    private final StringRedisTemplate redis;
    private final ObjectMapper mapper;
    private final TransactionTemplate transactions;

    public ProductCacheService(ProductRepository repository,
                               StringRedisTemplate redis,
                               ObjectMapper mapper,
                               TransactionTemplate transactions) {
        this.repository = repository;
        this.redis = redis;
        this.mapper = mapper;
        this.transactions = transactions;
    }

    private static String key(long id) {
        return "catalog:product:v1:" + id;
    }

    private static Duration ttl() {
        return Duration.ofSeconds(
            240 + ThreadLocalRandom.current().nextLong(121)
        );
    }

    public Optional<Product> findById(long id) {
        String k = key(id);
        try {
            String cached = redis.opsForValue().get(k);
            if (cached != null) {
                try {
                    return Optional.of(mapper.readValue(cached, Product.class));
                } catch (JsonProcessingException invalid) {
                    log.warn("Corrupt product cache key={}", k, invalid);
                    redis.delete(k);
                }
            }
        } catch (DataAccessException redisFailure) {
            log.warn("Redis read failed key={}", k, redisFailure);
            return repository.findById(id);
        }

        Optional<Product> result = repository.findById(id);
        result.ifPresent(product -> {
            try {
                redis.opsForValue().set(
                    k, mapper.writeValueAsString(product), ttl()
                );
            } catch (JsonProcessingException | DataAccessException error) {
                // Đã đọc DB thành công; cache fill lỗi được ghi metric.
                log.warn("Cache fill failed key={}", k, error);
            }
        });
        return result;
    }

    // Phương thức ghi ở mục 6.2.
}
```

Khi Redis không đọc được, đoạn mã fallback trực tiếp về DB. Production cần timeout ngắn, circuit breaker và giới hạn tải vào DB để sự cố Redis không gây **thundering herd**. Mẫu trên bỏ qua negative cache, stampede và stale repopulation để làm rõ vòng đời cơ bản.

### 6.2. Ghi: transaction DB → invalidate sau commit

Thêm phương thức sau vào lớp `ProductCacheService`:

```java
public void changePrice(long id, long priceVnd) {
    transactions.executeWithoutResult(status -> {
        repository.updatePrice(id, priceVnd);

        TransactionSynchronizationManager.registerSynchronization(
            new TransactionSynchronization() {
                @Override
                public void afterCommit() {
                    try {
                        redis.delete(key(id));
                    } catch (DataAccessException error) {
                        log.error("Invalidate failed after COMMIT, id={}", id, error);
                        // Production: cần transactional outbox để retry.
                    }
                }
            }
        );
    });
}
```

Callback `afterCommit` đảm bảo thứ tự trong trường hợp ứng dụng còn chạy và commit thành công. Nếu process sập sau commit, callback có thể **không chạy**. Log lỗi cũng không đưa event vào hàng đợi bền vững; nếu SLA yêu cầu, cần transactional outbox như mục 3.1.

Không tự động retry mọi thao tác ghi nghiệp vụ khi socket Redis timeout: các lệnh không idempotent như `INCR`, `LPUSH`, `XADD` có thể đã thực thi dù client chưa nhận được phản hồi. Với cache-aside, khôi phục Redis và nạp lại từ nguồn sẽ an toàn hơn việc biến cache thành nguồn duy nhất.

### 6.3. Redis Cluster, Sentinel và replica

Nếu ứng dụng dùng Redis Cluster, Java client phải hiểu hash slot, redirect `MOVED`/`ASK` và refresh topology; không sử dụng một connection standalone cố định tới node bất kỳ. Với Sentinel, client lấy địa chỉ primary từ Sentinel và có chính sách reconnect khi failover. Đọc Redis replica có thể bị **replication lag**, làm cache fill hoặc kiểm tra read-your-writes sai kỳ vọng nếu đọc dữ liệu liên quan từ replica; phải xác minh consistency model thực tế.

## 7. Đo tác động trên Redis và trong ứng dụng

Các lệnh dành cho môi trường thử nghiệm:

```bash
# Khởi tạo thử nghiệm
SET catalog:product:v1:123 "{\"id\":123,\"version\":7}" EX 300
GET catalog:product:v1:123
TTL catalog:product:v1:123

# Mô phỏng sau khi DB đã commit phiên bản mới
DEL catalog:product:v1:123
GET catalog:product:v1:123

# Số liệu Redis
INFO stats
INFO keyspace
INFO memory
CONFIG GET maxmemory maxmemory-policy
```

`INFO stats` có `keyspace_hits`, `keyspace_misses`, `expired_keys`, `evicted_keys`; `INFO memory` có `used_memory` và các chỉ số liên quan. Đừng dùng `KEYS *` để dò toàn bộ key trong production vì nó có thể chặn Redis khi nhiều key; `SCAN` giảm việc chặn nhưng không trả snapshot nhất quán nếu key đang thay đổi.

Công thức hit rate:

\[
\text{Hit rate} = \frac{\text{cache hits}}{\text{cache hits}+\text{cache misses}}\times100\%
\]

Ví dụ 9.000 hit / (9.000 hit + 1.000 miss) = **90%** trong một cửa sổ đo. Nên đo **ở ứng dụng** theo key namespace/endpoint; số hit/miss toàn Redis có thể bao gồm nhiều dữ liệu và client khác, không phản ánh chính xác API sản phẩm.

| Metric | Vì sao cần |
| --- | --- |
| Application hits, misses, fills, negative-cache hits | Xác định cache có giảm lượt đọc DB thực sự. |
| p50/p95/p99 latency cache và endpoint | Biết cache có cải thiện trải nghiệm người dùng. |
| DB QPS, CPU, connection pool | Nhận diện stampede và tải fallback khi Redis lỗi. |
| `expired_keys`, `evicted_keys`, `used_memory` | Phân biệt TTL với áp lực bộ nhớ. |
| Redis error, timeout, reconnect, failover | Phân biệt miss bình thường với sự cố hạ tầng. |
| Invalidations failed, outbox lag, stale-read incidents | Đo chất lượng cập nhật dữ liệu. |
| Lock contention, singleflight waiting | Biết hot key có làm nhiều request đổ về DB. |

Một hệ thống có hit rate 95% nhưng giá hiển thị sai trong nhiều phút vẫn có thể không đạt yêu cầu nghiệp vụ. Cần SLO về **độ trễ + tính đúng + khả năng chịu lỗi**, không chỉ tối ưu hit rate.

## 8. Kiểm thử tình huống khó trước khi lên production

| Tình huống | Cách dựng thử | Kết quả cần chứng minh |
| --- | --- | --- |
| Cold cache | Xóa key, gửi request đầu tiên | DB được đọc, key mới có TTL và payload đúng. |
| Cache hit | Gửi request lần hai | Không phải gọi DB, latency giảm. |
| Cập nhật sau hit | Thay giá DB, commit và invalidate | Reader tiếp theo lấy bản mới trong trường hợp tuần tự. |
| Stale repopulation | Giữ reader sau SELECT v7, writer commit v8 và DEL, rồi cho reader SET v7 | Nhận diện stale; áp dụng chính sách version/consistency thích hợp. |
| Stampede | 100–1.000 request cùng miss key hot | DB không quá tải sau singleflight/lock có giới hạn. |
| Negative cache | Request ID không có rồi tạo ID đó | Không duy trì 404 sai quá ngưỡng đã định. |
| Redis unavailable | Dừng Redis trong staging | Fallback hoạt động có giới hạn; không kéo sập DB. |
| Failed invalidation | DB commit xong, chặn Redis DEL | Có cảnh báo, cơ chế hồi phục hoặc stale được giới hạn. |
| Serialization migration | Cache JSON theo schema cũ | Không gây lỗi ứng dụng; có cách miss/fill lại. |
| Eviction | Giới hạn maxmemory trong staging | Miss tăng có kiểm soát, không ảnh hưởng dữ liệu cần lưu bền. |
| Đa tenant | Truy vấn cùng ID trong hai tenant | Không lẫn dữ liệu hay quyền giữa tenant. |

Dữ liệu sản phẩm không nhạy cảm có thể chấp nhận eventual consistency trong một ngưỡng. Dữ liệu tài chính hoặc phân quyền cần đi qua một cơ chế xác thực lại từ nguồn bảo đảm hơn. Không dùng một chiến lược cache-aside duy nhất cho mọi loại dữ liệu mà không phân loại theo độ quan trọng.

## 9. Bài thực hành: API danh mục sản phẩm

**Bối cảnh:** Một Java API có `GET /products/{id}` và `PATCH /products/{id}`, SQL DB là source of truth. Dùng Redis để cache product detail; triển khai service như mục 6 trong staging.

Thực hiện:

1. Đo baseline không cache với 100 request đọc một sản phẩm; lưu p95, DB query count và lỗi.
2. Thêm `GET` / `SET EX` theo cache-aside; quan sát hit/miss, key và TTL.
3. Thực hiện một lần cập nhật giá; xác minh DB commit rồi mới `DEL`, request kế tiếp miss rồi fill dữ liệu mới.
4. Dàn dựng lịch T0–T6 của mục 4.1, chứng minh stale repopulation có thể xảy ra.
5. Tạo 500 request đồng thời tới cùng một key vừa hết hạn; đo DB QPS, bổ sung singleflight/lock và so sánh.
6. Giả lập Redis lỗi, một invalidation thất bại và negative cache cũ; ghi lại quyết định xử lý tương ứng.
7. Điều chỉnh TTL, jitter và policy dựa trên baseline; lập bảng các chỉ số trước/sau.

**Tiêu chí đạt:** luồng đọc/ghi đúng thứ tự, hit không gọi DB, miss có TTL, cập nhật DB không phụ thuộc Redis thành công, có phương án khi invalidation lỗi, đo được hit rate/latency/tải DB và trình bày rõ mức stale được chấp nhận.

### Câu hỏi tự kiểm tra

1. Vì sao Redis không tự biết bản ghi SQL đã thay đổi trong cache-aside?
2. Vì sao phải invalidate **sau commit** mà không chỉ sau câu lệnh UPDATE?
3. Nếu R1 miss, lấy bản cũ trước khi W commit, rồi SET sau khi W DEL, điều gì xảy ra?
4. `TTL = -1` và `TTL = -2` khác nhau thế nào; eviction khác expiry ở điểm nào?
5. Vì sao negative-cache 404 có thể nguy hiểm ngay sau khi tạo sản phẩm?
6. Cơ chế nào giúp giảm số lượt DB read khi hàng nghìn request cùng miss một key?
7. Vì sao Redis transaction không tạo transaction atomic với SQL DB?
8. Khi Redis lỗi và application chuyển về DB, phải đặt giới hạn gì để không gây sự cố dây chuyền?
9. Khi nào cần dùng Redis Cluster hash tag và tại sao lạm dụng nó gây lệch tải?
10. Hit rate rất cao nhưng dữ liệu sai có thể xem thiết kế cache thành công không?

## Tài liệu tham khảo

- [Redis — SET](https://redis.io/docs/latest/commands/set/): thao tác ghi có TTL bằng `EX`/`PX`.
- [Redis — EXPIRE](https://redis.io/docs/latest/commands/expire/): thời hạn sống của key.
- [Redis — Key eviction](https://redis.io/docs/latest/develop/reference/eviction/): giới hạn bộ nhớ và eviction policy.
- [Redis — Distributed locks](https://redis.io/docs/latest/develop/use/patterns/distributed-locks/): token, TTL và giải phóng khóa an toàn.
- [Redis — Cluster specification](https://redis.io/docs/latest/operate/oss_and_stack/reference/cluster-spec/): hash slot và hash tags.
- [Spring Data Redis reference](https://docs.spring.io/spring-data/redis/reference/): template, serializer và client Redis.
- [Spring Framework — Transaction-bound Events](https://docs.spring.io/spring-framework/reference/data-access/transaction/event.html): callback và sự kiện trong giai đoạn `AFTER_COMMIT`.
