# Cache invalidation khi dữ liệu nguồn thay đổi

## 1. Vì sao cache đúng hôm qua có thể sai ngay sau khi cập nhật?

Một service Spring Boot đọc bảng `products` trong PostgreSQL, lưu kết quả vào Redis và trả qua `GET /products/{sku}`. Cache giúp giảm truy vấn và độ trễ. Nhưng khi `PUT /products/{sku}/price` cập nhật giá, hệ thống có hai bản sao thông tin: **dữ liệu nguồn ở PostgreSQL** và **bản đọc tối ưu trong Redis**.

Ví dụ:

~~~text
10:00:00  PostgreSQL: SKU-1, priceMinor=10000
10:00:01  GET /products/SKU-1 -> cache miss -> DB 10000 -> Redis 10000
10:00:02  PUT /products/SKU-1/price -> DB commit 12000
10:00:03  GET /products/SKU-1 -> Redis còn 10000?
~~~

Nếu không có chính sách invalidation, HTTP vẫn trả 200 nhưng giá đã lỗi thời. Bài kiểm thử chỉ assert API PUT trả `204 No Content` hoặc kiểm tra DB có giá mới **chưa đủ**: nó phải chứng minh lần đọc tiếp theo thấy giá phù hợp với cam kết nhất quán của hệ thống.

Bài **“Cache invalidation khi dữ liệu nguồn thay đổi”** thuộc chương **Cache và Redis** của mô-đun **VALIDATION_TESTING_SCOPE_INTEGRATION_TEST**. Phạm vi học là xác minh tương tác thật giữa API, service, database, messaging và phụ thuộc ngoài, thực hành JUnit, Spring TestContext, Testcontainers, fixture, transaction và cô lập dữ liệu nhằm tạo bộ test đáng tin cậy trong CI. Trong bài này, PostgreSQL là source of truth; Redis là một dependency thật được chạy trong Testcontainers. Khi có Kafka hoặc HTTP client, ta xác định rõ ranh giới nào được kiểm chứng riêng.

### Kết quả học tập

Sau bài, bạn có thể:

1. Phân biệt **cache-aside**, write-through, write-behind, TTL và event-driven invalidation.
2. Định nghĩa thời điểm cache cần bị xóa/cập nhật đối với **commit**, **rollback**, **delete** và dữ liệu thay đổi ngoài service.
3. Dùng Spring Cache với `@Cacheable` và cơ chế xóa cache **sau commit** thay vì xóa trước khi transaction hoàn tất.
4. Thiết kế khóa Redis đúng theo SKU/tenant/filter, xử lý cached null, list cache và serialization.
5. Viết JUnit + Spring Boot + PostgreSQL/Redis Testcontainers để kiểm tra read miss, cache hit, cập nhật thành công, rollback và nguồn ghi ngoài.
6. Nhận diện race “stale value được đưa trở lại cache”, cache stampede và lỗi lan truyền sự kiện nhiều service.
7. Phân biệt chứng cứ của test tích hợp DB/Redis với các bảo đảm nhất quán mạnh hơn mà cần thêm version, outbox hoặc transaction policy.
8. Cô lập fixture/cache keys và cleanup để suite chạy độc lập, song song trong CI.

## 2. Định nghĩa rõ các ranh giới dữ liệu

Trong ví dụ, một Product có `sku`, `priceMinor`, `stock` và `version`. PostgreSQL giữ dữ liệu canonical; Redis giữ snapshot phục vụ đọc.

| Thành phần | Vai trò | Tính chất cần kiểm tra |
| --- | --- | --- |
| PostgreSQL `products` | **Source of truth** | Ghi thành công chỉ có hiệu lực sau commit; rollback không đổi nguồn |
| Spring service ghi | Thực thi command và transaction | Kiểm tra rule và ghi đúng row; phát tín hiệu thay đổi đúng thời điểm |
| Spring service đọc | Đọc từ cache hoặc DB | Cache miss lấy đúng DB; cache hit trả đúng bản đã lưu |
| Redis | Dữ liệu thứ cấp dễ mất/expire | Không được coi là cơ sở quyết định nghiệp vụ quan trọng khi không có chính sách nhất quán |
| API controller | Cung cấp contract HTTP | Trả đúng payload sau cập nhật theo SLA nhất quán |
| Kafka/outbox nếu có | Truyền thay đổi đến consumer khác | Không nhầm commit DB với việc message đã được giao |
| Consumer/ETL khác | Có thể sửa dữ liệu nguồn | Phải tham gia cơ chế invalidation nếu dùng chung cache |

**Nguồn chân lý** là một quyết định của domain. Redis có thể là datastore chính ở một hệ khác; nhưng với cache-aside PostgreSQL ở đây, cache **không được phép ghi đè ngược lại** giá cũ lên database chỉ vì bản cache tồn tại.

### “Dữ liệu mới” cần định nghĩa theo thời điểm

Hai cam kết khác nhau:

- **Read-after-write trong một đường request sau commit:** khi PUT trả thành công, GET ngay sau đó phải thấy giá mới. Đây là cam kết khá mạnh; cơ chế invalidation asynchronous không luôn đáp ứng.
- **Eventual consistency có giới hạn:** cache có thể còn cũ sau commit trong một khoảng thời gian, ví dụ tới khi event được xử lý hoặc TTL hết. Nếu chọn mức này, phải công bố ngưỡng chấp nhận, retry policy và cách đo.

Đừng gọi một hệ thống “consistent” chung chung nếu không nói rõ **ai đọc**, **sau sự kiện nào**, **trong giới hạn thời gian nào** và **đường ghi nào**.

## 3. Cache invalidation là thao tác gì?

**Invalidation** thường nghĩa là làm cho bản cache hiện tại không còn được sử dụng, ví dụ xóa key Redis. Lần đọc sau là cache miss và nạp dữ liệu từ PostgreSQL. **Refresh/update cache** nghĩa là thay giá trị cache bằng bản mới.

~~~mermaid
flowchart LR
    C["HTTP GET"] --> Q["ProductQueryService"]
    Q --> R[("Redis cache")]
    R -->|"hit"| Q
    R -. "miss" .-> D[("PostgreSQL products")]
    D -->|"ProductView mới"| Q
    Q -->|"set với TTL"| R
    Q --> C
    W["HTTP PUT"] --> S["ProductCommandService"]
    S -->|"transaction commit"| D
    S -->|"sau commit"| E["Evict/refresh product key"]
    E --> R
~~~

Có hai yêu cầu độc lập:

1. **Không serve dữ liệu quá cũ so với hợp đồng** khi nguồn thay đổi.
2. **Không xóa/ghi giá trị cache sai thời điểm** khiến test chạy sai, gây tải DB không cần thiết hoặc nạp lại dữ liệu chưa commit.

Với invalidation bằng delete, mất cache thường chỉ làm chậm truy vấn kế tiếp; vẫn phải coi lỗi delete Redis là tình huống vận hành thực: nếu Redis không xóa được key, stale entry có thể sống đến TTL.

## 4. So sánh các chiến lược

| Chiến lược | Đường đọc | Đường ghi | Điểm mạnh | Rủi ro cần test |
| --- | --- | --- | --- | --- |
| **Cache-aside** | Cache miss → DB → đặt cache | Ghi DB rồi evict cache | Dễ dùng cho dữ liệu đọc nhiều | Race giữa read miss và writer, thất bại eviction |
| **Write-through** | Đọc cache/DB tùy thiết kế | Ghi DB và cập nhật cache trong quy trình | Cache mới ngay khi cả hai thành công | Không có transaction phân tán DB–Redis mặc định |
| **Write-behind** | Thường đọc cache trước | Ghi cache, đẩy DB bất đồng bộ | Có thể giảm latency write | Mất dữ liệu, ordering, retry và durability nếu cache chết |
| **TTL-only** | Miss sau khi hết hạn | Không xóa chủ động | Đơn giản; có giới hạn tồn tại nếu TTL hiệu lực | Đọc stale tới TTL; TTL không bảo đảm read-after-write |
| **Event-driven** | Reader dùng cache | Source phát event → consumer invalidates | Phù hợp nhiều services | Trễ event, crash/ordering, duplicate, DLQ |
| **Versioned keys** | Cache theo version | Version nguồn thay đổi → key mới | Giảm nguy cơ dùng lại giá trị cũ | Reader phải biết version mới một cách tin cậy |

Không có chiến lược nào tự động đúng cho mọi domain. Giá hiển thị trên catalog có thể chấp nhận stale ngắn; số dư ví, giới hạn tín dụng hoặc quota cần mức nhất quán nghiêm ngặt hơn, đôi khi **không nên đọc dữ liệu quyết định từ cache không đồng bộ**.

### Trục quyết định

Khi thiết kế test, trả lời các câu hỏi:

- Một thay đổi giá có xuất phát từ **duy nhất service này**, hay có admin SQL, batch import và service khác?
- API hứa GET ngay sau PUT nhận giá mới, hay cho phép vài giây trễ?
- Nếu Redis mất kết nối khi DB đã commit thì trả error cho PUT hay chấp nhận và sửa sau?
- Có bao nhiêu loại cache phụ thuộc sản phẩm: `productBySku`, `productsByCategory`, search results, aggregate report?
- Có L1 cache trong tiến trình JVM (ví dụ Caffeine) cùng Redis L2 không?
- Dữ liệu cache có version/TTL/schema và namespace phù hợp không?

## 5. Invalidate trước commit, sau commit và rollback khác nhau

Xét transaction cập nhật `products.price_minor`.

~~~mermaid
sequenceDiagram
    actor Client
    participant API as Spring API
    participant TX as ProductCommandService TX
    participant DB as PostgreSQL
    participant Redis as Redis cache
    Client->>API: PUT price=12000
    API->>TX: changePrice
    TX->>DB: UPDATE products
    Note over TX,DB: Thay đổi chưa commit
    TX->>DB: COMMIT
    DB-->>TX: Commit thành công
    TX->>Redis: Evict productBySku[SKU-1]
    TX-->>API: Thành công
    API-->>Client: 204
    Client->>API: GET /products/SKU-1
    API->>Redis: GET key
    Redis-->>API: miss
    API->>DB: SELECT SKU-1
    DB-->>API: price=12000
    API-->>Client: 200, price=12000
~~~

**Mục tiêu mong muốn:** chỉ invalidates khi dữ liệu nguồn đã được commit thành công. Nếu transaction rollback, cache chứa giá cũ vẫn phù hợp với DB.

### 5.1. Vì sao xóa cache trước commit nguy hiểm?

Kịch bản cụ thể:

~~~text
T1: UPDATE price=12000 (chưa commit)
T1: DEL cache key
T2: GET -> cache miss -> SELECT DB -> đọc giá cũ=10000
T2: SET cache key=10000
T1: COMMIT price=12000
Kết quả: Redis chứa lại 10000 dù DB đã là 12000.
~~~

Đặt eviction sau commit **loại bỏ thứ tự lỗi cụ thể trên**, nhưng không giải quyết tất cả race (xem phần 15). Một test chỉ xác minh cache bị xóa “ở thời điểm nào đó” chưa đủ.

### 5.2. @CacheEvict và @Transactional không tự giải thích thứ tự

Một cách viết hấp dẫn:

~~~java
@Transactional
@CacheEvict(cacheNames = "productBySku", key = "#p0")
public void changePrice(String sku, long newPrice) {
    jdbc.update(
        "UPDATE products SET price_minor=? WHERE sku=?",
        newPrice, sku
    );
}
~~~

**Không nên tuyên bố một cách tuyệt đối rằng cách này luôn evict sau database commit.** Thứ tự giữa caching advice và transaction advice phụ thuộc proxy/advisor ordering, cách cấu hình và kiểu lời gọi. Còn nếu code đi vòng qua proxy (self-invocation), cả annotation có thể không được áp dụng như dự đoán.

Đối với bài học, ta sẽ dùng một tín hiệu thay đổi được **phát trong transaction** và listener chạy **sau commit** (`@TransactionalEventListener`). Cơ chế này giải quyết thứ tự trong cùng tiến trình, nhưng **chưa bảo đảm độ bền sự kiện nếu process crash**.

### 5.3. Rollback test cần assert cả nguồn và cache

Nếu một method ghi DB rồi ném exception để rollback:

- DB vẫn giữ giá cũ.
- Listener `AFTER_COMMIT` không được chạy.
- Redis có thể vẫn giữ bản cũ hợp lệ.
- Không có `ProductChanged` message phát ra nếu kiến trúc sử dụng outbox đúng trong cùng transaction.

Một test chỉ assert exception mà không kiểm tra DB và cache sau rollback có thể bỏ sót lỗi xóa cache sớm.

## 6. Ví dụ sản phẩm: schema và contract

Giả sử Spring Boot có product API:

~~~text
GET /products/{sku}
→ 200 {"sku":"SKU-1","priceMinor":10000,"stock":5,"version":0}

PUT /products/{sku}/price
Content-Type: application/json
{"priceMinor":12000}
→ 204 No Content

GET /products/{sku}
→ 200 {"sku":"SKU-1","priceMinor":12000,"stock":5,"version":1}
~~~

Đây là **API giả định** cho bài thực hành. Dự án thực tế có thể dùng endpoint/DTO khác, cần authentication/authorization và có thể áp dụng optimistic locking/ETag theo hợp đồng.

Product migration trên PostgreSQL có thể tạo bảng:

~~~sql
CREATE TABLE products (
    sku VARCHAR(100) PRIMARY KEY,
    price_minor BIGINT NOT NULL CHECK (price_minor >= 0),
    stock INTEGER NOT NULL CHECK (stock >= 0),
    version BIGINT NOT NULL DEFAULT 0
);

CREATE INDEX idx_products_version ON products(version);
~~~

Trong ví dụ này, `version` tăng mỗi lần ghi giá. **Không** tự kết luận `version` đã bảo vệ optimistic locking: SQL update bên dưới chưa có `WHERE version = ?`. Nếu hai writer đồng thời cần chống lost update, phải bổ sung điều kiện version và kiểm tra affected row hoặc dùng cơ chế locking tương ứng.

### Cache key được chọn

Cache name: `productBySku`. Logical key cho `@Cacheable` là SKU, ví dụ `"SKU-1"`. RedisCacheManager có thể tạo key vật lý với prefix namespace/cache name như `productBySku::SKU-1` tùy cấu hình.

Test nên thao tác qua `CacheManager.getCache("productBySku")` thay vì hard-code byte key Redis. Key vật lý, serialization, prefix và TTL có thể thay đổi theo cấu hình.

### Giá trị cache phải serialize được

Ví dụ Java record:

~~~java
import java.io.Serializable;

public record ProductView(
    String sku,
    long priceMinor,
    int stock,
    long version
) implements Serializable {
    private static final long serialVersionUID = 1L;
}
~~~

Với RedisCacheManager mặc định dùng serialization Java cho giá trị trong một số cấu hình Spring Data Redis, record cần hỗ trợ serialization phù hợp như trên. Nhiều ứng dụng chọn JSON serializer có cấu hình type và version rõ; không giả định dữ liệu cache từ release cũ deserialize được với release mới. Cơ chế Java native serialization không nên được coi là định dạng giao tiếp công khai hoặc sử dụng với input không tin cậy.

## 7. Spring Cache: giữ query bean thật và đọc từ Redis

Bật cache abstraction trong một cấu hình được Spring quản lý:

~~~java
import org.springframework.cache.annotation.EnableCaching;
import org.springframework.context.annotation.Configuration;

@Configuration
@EnableCaching
class ProductCacheConfiguration {}
~~~

Service đọc với `@Cacheable`:

~~~java
import org.springframework.cache.annotation.Cacheable;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class ProductQueryService {

    private final JdbcTemplate jdbc;

    public ProductQueryService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Cacheable(cacheNames = "productBySku", key = "#p0")
    @Transactional(readOnly = true)
    public ProductView get(String sku) {
        return jdbc.queryForObject(
            """
            SELECT sku, price_minor, stock, version
            FROM products
            WHERE sku = ?
            """,
            (rs, rowNum) -> new ProductView(
                rs.getString("sku"),
                rs.getLong("price_minor"),
                rs.getInt("stock"),
                rs.getLong("version")
            ),
            sku
        );
    }
}
~~~

Lưu ý:

- `#p0` tham chiếu đối số thứ nhất; không phụ thuộc Java compiler có giữ tên parameter `sku` hay không.
- Khi cache hit, Spring Cache có thể trả `ProductView` từ Redis mà không gọi method JDBC. Đó là behavior cần kiểm thử.
- Phải gọi qua Spring-managed **proxy**. Nếu một method trong cùng bean gọi `this.get(sku)`, Spring AOP proxy caching thường bị bỏ qua.
- Annotation `@Transactional(readOnly=true)` không biến Redis thành transaction participant; database read và cache population có vòng đời riêng.
- Query không tìm thấy ném exception (thường `EmptyResultDataAccessException`); nó **không** negative-cache một giá trị `null` trong mẫu này.
- Ở ví dụ, cache không phụ thuộc user/tenant. Nếu dữ liệu thuộc tenant, key phải chứa tenant đã được xác thực, không chỉ SKU (xem phần 14).

## 8. Spring transaction: ghi nguồn và phát sự kiện nội bộ

Command service chỉ ghi PostgreSQL; khi ghi thành công, nó phát một application event **trong transaction**. Transactional listener sẽ nhận event **sau commit**.

~~~java
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

record ProductChanged(String sku) {}

@Service
public class ProductCommandService {

    private final JdbcTemplate jdbc;
    private final ApplicationEventPublisher events;

    public ProductCommandService(
            JdbcTemplate jdbc,
            ApplicationEventPublisher events) {
        this.jdbc = jdbc;
        this.events = events;
    }

    @Transactional
    public void changePrice(String sku, long newPriceMinor) {
        if (newPriceMinor < 0) {
            throw new IllegalArgumentException(
                "Price must be non-negative"
            );
        }

        int changed = jdbc.update(
            """
            UPDATE products
            SET price_minor = ?, version = version + 1
            WHERE sku = ?
            """,
            newPriceMinor, sku
        );

        if (changed != 1) {
            throw new IllegalStateException(
                "Product not found or update failed"
            );
        }

        events.publishEvent(new ProductChanged(sku));
    }

    // Method riêng để test rollback; gọi qua bean Spring thật.
    @Transactional
    public void changePriceThenFail(
            String sku, long newPriceMinor) {

        jdbc.update(
            """
            UPDATE products
            SET price_minor = ?, version = version + 1
            WHERE sku = ?
            """,
            newPriceMinor, sku
        );

        events.publishEvent(new ProductChanged(sku));

        throw new IllegalStateException("forced rollback");
    }
}
~~~

`ProductChanged` trong đoạn này là một **in-process application event**, không phải Kafka event và **không bền** qua process crash. Nếu command throw exception trước commit, transaction rollback và listener `AFTER_COMMIT` không xử lý event đó.

### Cẩn trọng với các đường ghi ngoài service

Nếu cron job, import CSV hoặc service khác chạy SQL `UPDATE products` trực tiếp, chúng **không** gọi `ProductCommandService.changePrice`, và không phát `ProductChanged` qua publisher này. Khi đó Redis có thể giữ giá cũ tới TTL. Phải kiểm kê tất cả đường thay đổi source of truth hoặc thiết kế CDC/outbox/invalidation cấp hệ thống nếu cần.

## 9. Invalidation listener sau commit

~~~java
import org.springframework.cache.Cache;
import org.springframework.cache.CacheManager;
import org.springframework.stereotype.Component;
import org.springframework.transaction.event.TransactionPhase;
import org.springframework.transaction.event.TransactionalEventListener;

@Component
class ProductCacheInvalidator {

    private final CacheManager cacheManager;

    ProductCacheInvalidator(CacheManager cacheManager) {
        this.cacheManager = cacheManager;
    }

    @TransactionalEventListener(
        phase = TransactionPhase.AFTER_COMMIT
    )
    public void afterCommit(ProductChanged event) {
        Cache cache = cacheManager.getCache("productBySku");

        if (cache == null) {
            throw new IllegalStateException(
                "Missing cache productBySku"
            );
        }

        cache.evict(event.sku());
    }
}
~~~

Khi sự kiện được phát bên trong Spring transaction do proxy quản lý, listener chạy ở pha `AFTER_COMMIT`. Theo mặc định, `@TransactionalEventListener` **không chạy** nếu không có transaction đang hoạt động; thuộc tính `fallbackExecution` có thể thay đổi hành vi này, nhưng không nên bật bừa trong đường yêu cầu chính xác sau commit.

### Lợi ích và giới hạn

| Tình huống | Kỳ vọng với listener trên | Điều chưa được bảo đảm |
| --- | --- | --- |
| Update commit | Evict key tương ứng | Crash ngay sau commit có thể bỏ lỡ eviction |
| Update rollback | Không evict do event AFTER_COMMIT | Các writer khác có thể đã thay dữ liệu |
| Redis hoạt động | GET tiếp theo miss và nạp DB | Không loại trừ race read miss đang diễn ra |
| Redis outage lúc listener chạy | Operation evict có thể lỗi | DB đã commit; không có distributed transaction |
| App có nhiều instance cùng dùng Redis | Xóa shared key Redis | L1 local caches không tự bị xóa |
| Một thay đổi làm đổi product list/search | Chỉ xóa `productBySku` key | Cache cho list/filter/aggregate vẫn có thể cũ |

**Không có giao dịch nguyên tử mặc định giữa PostgreSQL commit và Redis DEL.** Nếu invalidation là yêu cầu bền vững, ứng dụng cần cơ chế như outbox, retry/repair và TTL fallback. Event Spring nội bộ giúp thực thi sau commit trong tiến trình còn sống, không thay thế durable event delivery.

### Không nhầm “sau commit” với “không có cửa sổ stale”

Ngay khi DB đã commit nhưng lệnh Redis DEL chưa hoàn tất, request GET khác có thể đọc giá cũ. Thậm chí ngay sau evict, một cache miss đã bắt đầu từ trước có thể đưa giá cũ trở lại Redis (phần 15). Muốn cam kết strict read-after-write trong mọi concurrency schedule, cần thiết kế version/fencing hoặc đường đọc không dùng cache trong một số tình huống, không chỉ đổi annotation.

## 10. Controller: kiểm thử cả HTTP contract và side effect

Một controller tối giản:

~~~java
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PutMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

record UpdatePriceRequest(long priceMinor) {}

@RestController
@RequestMapping("/products")
class ProductController {

    private final ProductQueryService queries;
    private final ProductCommandService commands;

    ProductController(
            ProductQueryService queries,
            ProductCommandService commands) {
        this.queries = queries;
        this.commands = commands;
    }

    @GetMapping("/{sku}")
    ProductView get(@PathVariable String sku) {
        return queries.get(sku);
    }

    @PutMapping("/{sku}/price")
    ResponseEntity<Void> putPrice(
            @PathVariable String sku,
            @RequestBody UpdatePriceRequest request) {

        commands.changePrice(sku, request.priceMinor());
        return ResponseEntity.noContent().build();
    }
}
~~~

Các kiểu và SQL trên là **ví dụ tự chứa về kiến trúc**, không phải code có sẵn trong Spring Boot. Ứng dụng thực cần xử lý `404` nếu SKU không tồn tại, validation đầu vào, security/authorization, logging và contract lỗi.

Với endpoint này, một integration test mạnh cần xác minh **từng ranh giới**:

1. Sau GET đầu, cache Redis thực đã chứa bản ProductView của SKU.
2. GET tiếp theo được phục vụ từ cache (có thể chứng minh bằng mutation DB trực tiếp trong môi trường test có chủ đích hoặc instrumentation SQL).
3. PUT đi qua controller/service thật và **commit** giá mới vào PostgreSQL.
4. Cache key cũ bị evict sau commit.
5. GET tiếp theo lấy được giá mới từ nguồn, rồi cache lại.
6. Khi transaction rollback, DB và cache không chuyển sang giá giả định mới.
7. Cache key của SKU khác không bị evict ngoài ý muốn.
8. Nếu source được sửa bởi đường không phát event, test mô tả rõ staleness và TTL/repair policy thay vì kết luận “tự đồng bộ”.

## 11. TTL và Redis configuration: một lớp phòng vệ, không phải invalidation đầy đủ

Với Spring Boot và RedisCacheManager, cấu hình test/sản phẩm có thể có:

~~~properties
spring.cache.type=redis
spring.cache.cache-names=productBySku
spring.cache.redis.time-to-live=PT5M
spring.cache.redis.cache-null-values=false
~~~

Ý nghĩa:

- Chọn Redis-backed Spring Cache khi cache auto-configuration và Redis connection tương ứng hiện diện.
- Đăng ký cache name `productBySku` theo policy.
- TTL 5 phút giới hạn thời gian một entry sống **kể từ lần ghi** theo cấu hình này; không tự động bảo đảm dữ liệu source luôn mới trong 5 phút.
- Không cache `null` theo cấu hình (nếu đường đọc có thể trả null), giảm một số tình huống negative-cache không mong muốn.

**Đây là cấu hình minh họa, phải kiểm tra hành vi theo Spring Boot/Spring Data Redis version đang dùng.** Một số kiểu cache có TTL theo cache, per-entry TTL, time-to-idle hoặc serializer/prefix cấu hình riêng. Nếu production dùng Redis Cluster hay nhiều cache tầng, cần test đúng cấu hình đó. Không thay đổi mọi TTL chỉ để một test pass.

### TTL không bảo đảm sự kiện

Nếu giá thay đổi tại 10:00:02, key Redis được set lúc 10:00:01 với TTL 5 phút nhưng thiếu eviction, client có thể thấy giá cũ gần 5 phút nữa. Nếu API hứa read-after-write ngay lập tức thì TTL là **không đủ**. Nếu hệ thống chấp nhận eventual consistency vài phút, TTL là cơ chế giới hạn rủi ro nhưng cần xác định và đo.

### Cách kiểm thử TTL

Ưu tiên test với TTL ngắn riêng và timeout có giới hạn (ví dụ Awaitility polling), không dùng `Thread.sleep(5000)` rồi hy vọng Redis expire đúng từng millisecond. Các test nhạy thời gian nên có tolerance và không đồng thời sửa `System.currentTimeMillis`/clock global. TTL test không được dùng thay cho test eviction sau commit: hai điều kiện khác nhau.

## 12. Integration test thực: PostgreSQL và Redis trong Testcontainers

Đối với bài kiểm tra invalidation, mock `CacheManager` hoặc `RedisTemplate` chỉ chứng minh code có gọi một phương thức. Chúng không xác minh Redis serialization, key prefix, TTL, Spring caching proxy hay PostgreSQL commit. Vì vậy, ta giữ **controller, service, transaction manager, PostgreSQL và Redis đều thật**, không mock ranh giới đang kiểm chứng.

### 12.1. Tiền đề của ví dụ

Giả sử ứng dụng Spring Boot đã có `ProductView`, `ProductQueryService`, `ProductCommandService`, `ProductController` và `ProductCacheInvalidator` từ phần trước. Migration tạo bảng `products` ở phần 6. Dependency gồm Spring Boot Test, JUnit Jupiter, AssertJ, Spring JDBC, Spring Cache, Spring Data Redis, PostgreSQL driver và Testcontainers.

Bài test sử dụng Spring MVC HTTP server ở cổng ngẫu nhiên. Với một dự án bật Spring Security, phải cung cấp authentication/CSRF đúng hợp đồng thay vì tắt security vô cớ. Listener `AFTER_COMMIT` được giả định chạy đồng bộ như cấu hình mặc định, vì đây là test read-after-write ngay sau HTTP PUT. Nếu production thực thi invalidation bất đồng bộ, hãy thay assertion tức thì bằng assertion theo deadline và ghi rõ eventual-consistency SLA.

### 12.2. Một lớp JUnit kiểm tra hai database thật

~~~java
import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import java.util.Map;
import java.util.UUID;

import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.client.TestRestTemplate;
import org.springframework.cache.Cache;
import org.springframework.cache.CacheManager;
import org.springframework.http.HttpEntity;
import org.springframework.http.HttpMethod;
import org.springframework.http.HttpStatus;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.annotation.DirtiesContext;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.GenericContainer;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@Testcontainers
@DirtiesContext(classMode = DirtiesContext.ClassMode.AFTER_CLASS)
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT,
    properties = {
        "spring.cache.type=redis",
        "spring.cache.cache-names=productBySku",
        "spring.cache.redis.time-to-live=PT5M",
        "spring.cache.redis.cache-null-values=false"
    }
)
class ProductCacheInvalidationIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @Container
    static final GenericContainer<?> redis =
        new GenericContainer<>("redis:7-alpine")
            .withExposedPorts(6379);

    @DynamicPropertySource
    static void sources(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url",
            postgres::getJdbcUrl);
        registry.add("spring.datasource.username",
            postgres::getUsername);
        registry.add("spring.datasource.password",
            postgres::getPassword);

        registry.add("spring.data.redis.host",
            redis::getHost);
        registry.add("spring.data.redis.port",
            () -> redis.getMappedPort(6379));
    }

    @Autowired TestRestTemplate http;
    @Autowired JdbcTemplate jdbc;
    @Autowired CacheManager cacheManager;
    @Autowired ProductCommandService commands;

    private String sku;

    private Cache cache() {
        Cache cache = cacheManager.getCache("productBySku");
        assertThat(cache).isNotNull();
        return cache;
    }

    @BeforeEach
    void seedCommittedFixture() {
        sku = "IT-CACHE-" + UUID.randomUUID();

        // Không dùng @Transactional trên JUnit method;
        // auto-commit thông thường giúp server thread thấy fixture.
        jdbc.update(
            """
            INSERT INTO products(sku, price_minor, stock, version)
            VALUES (?, ?, ?, ?)
            """,
            sku, 10000L, 5, 0L
        );

        cache().evict(sku);
    }

    @Test
    void committedPriceChangeInvalidatesCache() {
        var first = http.getForEntity(
            "/products/{sku}", ProductView.class, sku
        );

        assertThat(first.getStatusCode())
            .isEqualTo(HttpStatus.OK);
        assertThat(first.getBody()).isNotNull();
        assertThat(first.getBody().priceMinor())
            .isEqualTo(10000L);

        ProductView cached = cache().get(sku, ProductView.class);
        assertThat(cached).isNotNull();
        assertThat(cached.priceMinor()).isEqualTo(10000L);

        // Thay đổi DB trực tiếp, KHÔNG phát application event.
        // Test chứng minh GET thật đang dùng Redis cache.
        jdbc.update(
            """
            UPDATE products
            SET price_minor = 11000, version = version + 1
            WHERE sku = ?
            """,
            sku
        );

        var stillOld = http.getForEntity(
            "/products/{sku}", ProductView.class, sku
        );
        assertThat(stillOld.getBody()).isNotNull();
        assertThat(stillOld.getBody().priceMinor())
            .isEqualTo(10000L);

        // Update qua đường application có phát event AFTER_COMMIT.
        var update = http.exchange(
            "/products/{sku}/price",
            HttpMethod.PUT,
            new HttpEntity<>(Map.of("priceMinor", 12000L)),
            Void.class,
            sku
        );

        assertThat(update.getStatusCode())
            .isEqualTo(HttpStatus.NO_CONTENT);

        Long stored = jdbc.queryForObject(
            "SELECT price_minor FROM products WHERE sku = ?",
            Long.class, sku
        );
        assertThat(stored).isEqualTo(12000L);

        // Listener đồng bộ đã xóa bản cũ sau commit.
        assertThat(cache().get(sku)).isNull();

        var refreshed = http.getForEntity(
            "/products/{sku}", ProductView.class, sku
        );

        assertThat(refreshed.getStatusCode())
            .isEqualTo(HttpStatus.OK);
        assertThat(refreshed.getBody()).isNotNull();
        assertThat(refreshed.getBody().priceMinor())
            .isEqualTo(12000L);
        assertThat(refreshed.getBody().version()).isEqualTo(2L);

        ProductView newCache = cache().get(sku, ProductView.class);
        assertThat(newCache).isNotNull();
        assertThat(newCache.priceMinor()).isEqualTo(12000L);
    }

    @Test
    void rollbackKeepsDatabaseAndCacheAtOldPrice() {
        var first = http.getForEntity(
            "/products/{sku}", ProductView.class, sku
        );
        assertThat(first.getBody()).isNotNull();
        assertThat(first.getBody().priceMinor())
            .isEqualTo(10000L);

        assertThatThrownBy(
            () -> commands.changePriceThenFail(sku, 99999L)
        )
        .isInstanceOf(IllegalStateException.class)
        .hasMessage("forced rollback");

        Long stored = jdbc.queryForObject(
            "SELECT price_minor FROM products WHERE sku = ?",
            Long.class, sku
        );
        assertThat(stored).isEqualTo(10000L);

        ProductView unchanged = cache().get(
            sku, ProductView.class
        );
        assertThat(unchanged).isNotNull();
        assertThat(unchanged.priceMinor()).isEqualTo(10000L);
    }

    @AfterEach
    void cleanupOnlyOwnedData() {
        if (sku != null) {
            cache().evict(sku);
            jdbc.update(
                "DELETE FROM products WHERE sku = ?",
                sku
            );
        }
    }
}
~~~

### 12.3. Phép kiểm chứng đã và chưa chứng minh

| Assertion | Bằng chứng | Chưa bảo đảm |
| --- | --- | --- |
| GET đầu có giá 10000 | API, DB và cache path hoạt động | Đường concurrent read |
| Redis chứa ProductView 10000 | Redis thật đã lưu được dữ liệu | Cache phiên bản khác có thể đọc dữ liệu cũ |
| Direct SQL đổi DB, GET vẫn 10000 | GET đang đọc cache thật | External writer được tự invalidate |
| PUT trả 204, DB giá 12000 | PostgreSQL đã commit giá mới | Không có race hoặc outage |
| Cache entry vắng sau PUT | Listener sync đã evict đúng key | Eviction vẫn bền khi process crash |
| GET tiếp trả 12000 và cache chứa mới | Reload từ DB rồi cache lại | Mọi service khác đã hết stale |
| Gây rollback và giá DB/cache không đổi | Transaction rollback, listener AFTER_COMMIT không evict | Tất cả lỗi infrastructure đều được xử lý |

Ví dụ có hai container class-scoped; `@DirtiesContext(AFTER_CLASS)` giúp cached Spring context không bị dùng lại với endpoint container đã dừng. Cách này có chi phí, không bắt buộc cho mọi suite sử dụng container có vòng đời dài hơn.

Mã giả định migration đã chạy trước khi seed, Spring Cache đã bật, Redis-backed `CacheManager` đã được chọn và không có các filter HTTP khác ngăn request. Các lớp production là các đoạn ở phần 6–10; cần ghép vào package/file Java hợp lệ khi triển khai. Test hiện chưa kiểm chứng Kafka, Redis outage hoặc concurrency race.

### 12.4. Tại sao không gắn @Transactional lên JUnit HTTP test?

Với `RANDOM_PORT`, HTTP server xử lý request ở thread/transaction khác. Một fixture insert trong transaction test chưa commit có thể không nhìn thấy từ server; và transaction rollback của test method **không** hoàn tác dữ liệu mà HTTP request đã commit.

Fixture ở đây dùng `JdbcTemplate` ngoài test transaction để tạo row đã commit. Sau test, xóa theo SKU của chính method, không `TRUNCATE` toàn bảng hoặc `FLUSHALL` Redis đang dùng chung. Nếu còn child tables/outbox events liên quan, phải dọn theo khóa ngoại và chờ background work đúng lifecycle.

## 13. Negative cache, create, delete và restore

Không chỉ update giá mới cần invalidation. Một cache có thể lưu **sự vắng mặt** của sản phẩm để tránh DB lookup, gọi là *negative caching*. Nếu SKU được tạo sau đó mà tombstone vẫn còn, API sẽ tiếp tục trả 404 sai.

| Dữ liệu nguồn thay đổi | Entry cũ cần xử lý | Điều kiểm tra |
| --- | --- | --- |
| Product được tạo sau khi cache 404 | Negative cache/tombstone | GET mới trả 200 đúng sản phẩm |
| Product bị hard-delete | Cached ProductView | GET trả 404, không tiếp tục trả 200 |
| Product soft-delete | Cached ProductView và các search lists | Không lộ sản phẩm đã ẩn |
| Product restore | Tombstone/negative entry | GET thấy sản phẩm đã khôi phục |
| Product đổi price | Detail, catalog sort-by-price | Giá và thứ tự danh sách cập nhật |
| Product đổi stock | Detail, availability, basket projections | Không hiển thị tồn kho sai ngoài SLA |
| Product đổi tenant/visibility | Key và quyền đọc | Không lộ dữ liệu ngoài tenant |
| Database tạm lỗi | Cache response policy | Không biến lỗi DB thành 404 vĩnh viễn |

`ProductQueryService` trong ví dụ ném exception nếu DB không có row; nó **không** lưu một ProductView null. Nếu app trả `Optional`, null hoặc tombstone có TTL, cần test các nhánh đó riêng. Không dùng policy `cache-null-values=false` làm bằng chứng đầy đủ cho negative caching; nó chỉ nói cách cache xử lý giá trị null theo cấu hình.

## 14. Cache key phải gắn với tenant, filter và contract

Một bug nguy hiểm là hai tenant đều có SKU `ABC` nhưng cache key chỉ là `ABC`. Tenant A đọc trước sẽ đặt giá trị; tenant B có thể đọc lại kết quả của A. Đây là lỗi cách ly và có thể là lỗi bảo mật, không đơn thuần là staleness.

Nếu dữ liệu phụ thuộc tenant:

~~~java
@Cacheable(
    cacheNames = "productByTenantAndSku",
    key = "#p0 + ':' + #p1"
)
ProductView get(String tenantId, String sku) {
    // SQL phải filter tenant_id = ? AND sku = ?
}
~~~

Tenant phải đến từ security principal đáng tin cậy, không chỉ tin một header bất kỳ do client gửi. Cache hit không được bỏ qua authorization khi quyền truy cập có thể thay đổi.

### Các loại cache phụ thuộc dữ liệu sản phẩm

~~~text
productBySku[SKU-1]           = ProductView(...)
productsByCategory[BOOKS]     = [SKU-1, SKU-2, ...]
catalogSortByPrice[BOOKS]     = [SKU-2, SKU-1, ...]
productCount[TENANT-A]        = 123
featuredProducts[LOCALE-vi]   = [...]
~~~

Khi thay giá, xóa `productBySku[SKU-1]` không tự sửa danh sách sort-by-price, count hoặc search. Cần xác định dependency graph của cache:

- Evict những query/list entries có thể truy được.
- Với cache danh sách động và nhiều key khó xác định, cân nhắc TTL ngắn, namespace epoch hoặc recomputation.
- `@CacheEvict(allEntries=true)` xóa toàn bộ một cache name, dễ đúng về phạm vi nhưng gây cache stampede/tải DB.
- Cache key cho list cần chứa đúng filter/sort/page/locale/tenant và policy về dữ liệu thay đổi.
- Không đưa access token, PII hoặc dữ liệu nhận dạng nhạy cảm vào key không được kiểm soát.

### Dữ liệu cache còn là hợp đồng serialization

Khi deploy phiên bản mới thay đổi `ProductView` hoặc serializer, Redis có thể vẫn chứa entry do phiên bản cũ ghi. Nếu rolling deployment có nhiều app version đọc chung namespace, cần test tương thích hoặc chủ động version cache namespace/invalidates key cũ.

Redis cache là dữ liệu thứ cấp nhưng **không tự bảo đảm** tương thích byte format. Nếu dùng Java native serialization mặc định, kiểm tra version/class compatibility; khi dùng JSON serializer, kiểm tra type metadata và cấu hình an toàn.

## 15. Race stale cache resurrection

Evict **sau commit** loại bỏ một thứ tự lỗi thường gặp nhưng chưa giải quyết mọi concurrency schedule.

~~~mermaid
sequenceDiagram
    participant Reader as Reader T1
    participant DB as PostgreSQL
    participant Writer as Writer T2
    participant Redis as Redis
    Reader->>Redis: GET SKU -> miss
    Reader->>DB: SELECT price
    DB-->>Reader: 10000
    Note over Reader,Redis: Reader T1 chậm trước cache SET
    Writer->>DB: UPDATE price=12000
    Writer->>DB: COMMIT
    Writer->>Redis: DEL cache key
    Reader->>Redis: SET cache key=10000
    Note over Reader,Redis: Bản cũ sống lại sau eviction
~~~

Một bài test tuần tự không thấy vấn đề này. Các chiến lược giảm rủi ro:

| Cách xử lý | Ý tưởng | Giới hạn |
| --- | --- | --- |
| TTL ngắn | Bản stale cuối cùng expire | Vẫn stale trong TTL |
| Single-flight cache fill | Giảm nhiều reader nạp cùng một key | Không tự chặn writer race |
| Versioned cache keys | Key V1 và V2 khác nhau | Reader phải biết version mới qua nguồn đáng tin |
| Version comparison và Redis CAS/Lua | Không cho version cũ ghi đè version mới | Cần fencing state và phép so sánh atomic đúng |
| Outbox/CDC invalidate | Không mất tín hiệu thay đổi | Eventual latency và ordering vẫn tồn tại |
| Bypass cache cho critical reads | Đọc source trực tiếp | Tốn DB và cần xác định tập endpoint |

**Không coi “xóa cache hai lần cách nhau 500 ms” là bằng chứng không còn race.** Delayed double deletion chỉ giảm xác suất trong vài workload, không thể chứng minh mọi interleaving.

### Khóa theo version chỉ đúng khi reader biết version hiện tại

~~~text
DB version=2.
Reader đã biết version 2 từ nguồn tin cậy
  -> tra product:SKU-1:v:2

Reader T1 nạp V1 muộn
  -> ghi product:SKU-1:v:1
  -> không thể ghi đè trực tiếp entry V2.
~~~

Nếu reader vẫn nhận version=1 từ một cache khác, nó có thể tiếp tục đọc V1. Versioned keys không miễn phí và không tự tạo read-after-write consistency. Test phải bao gồm **đường lấy version** hoặc dùng một fencing/CAS state cập nhật đủ mạnh.

## 16. Lỗi Redis và cam kết của API

Xét tình huống PostgreSQL commit thành công nhưng Redis DEL timeout:

~~~text
COMMIT PostgreSQL: price=12000.
DEL Redis: timeout.
API: trả 204 hay 503?
GET kế tiếp: có thể trả cache giá 10000.
~~~

Không có một lựa chọn đúng cho mọi sản phẩm:

- Nếu ưu tiên **durability DB**, hệ thống có thể trả write success và dùng outbox/retry/TTL để repair cache; client phải chấp nhận stale trong giới hạn đã công bố.
- Nếu API hứa **read-after-write nghiêm ngặt**, không thể đơn giản trả 500 sau DB commit rồi tuyên bố update đã rollback. Cần thiết kế version/fence, nguồn đọc mạnh hơn hoặc một protocol xác nhận mà client hiểu đúng.
- Nếu Redis GET thất bại, chọn fallback DB, circuit breaker hoặc lỗi HTTP phù hợp. Không được tự biến lỗi Redis thành “product không tồn tại” và cache một 404 sai.
- Nếu Redis SET lỗi sau DB read, một hệ dùng cache như tối ưu hóa có thể trả dữ liệu DB mà không lưu cache, nhưng phải quan sát metrics.
- Nếu hệ có thêm Caffeine L1, evict Redis L2 không tự evict L1 trong mọi JVM; cần cơ chế cross-instance invalidation và TTL thích hợp.

**Test Redis outage** nên dùng fault injection hoặc Redis container riêng, xác minh DB commit/rollback thật, HTTP response đúng contract, retry/repair và không treo vô hạn. Không dừng một container dùng chung giữa các test đang chạy song song.

Không gắn “eviction lỗi” vào transaction rollback một cách nhầm lẫn: hai hệ dữ liệu không tham gia một distributed transaction tự động.

## 17. Khi nhiều service ghi dữ liệu: outbox và event-driven invalidation

`@TransactionalEventListener(AFTER_COMMIT)` giúp sắp thứ tự listener trong **một tiến trình còn sống**, nhưng nếu process chết ngay sau PostgreSQL commit và trước Redis eviction thì sự kiện nội bộ có thể mất. Khi nhiều service, batch jobs hoặc consumer cùng sửa nguồn, cần cơ chế lưu tín hiệu thay đổi bền hơn.

### 17.1. Transactional outbox

~~~mermaid
flowchart LR
    API["ProductCommandService"] --> TX["PostgreSQL transaction"]
    TX --> PROD[("products")]
    TX --> OUT[("outbox_events")]
    OUT --> PUB["Outbox publisher / CDC"]
    PUB --> KAFKA[("Kafka ProductChanged")]
    KAFKA --> CON["Invalidation consumer"]
    CON --> REDIS[("Redis cache")]
    KAFKA --> SEARCH["Search/index consumer"]
~~~

Quy trình:

1. Command cập nhật `products` và ghi `outbox_events` **trong cùng transaction PostgreSQL**.
2. Commit thành công bảo toàn cả data change và ý định gửi event; rollback hủy cả hai.
3. Publisher/CDC chuyển outbox record tới Kafka, có retry và checkpoint.
4. Consumer đọc event, xác định cache name/tenant/SKU và evict Redis.
5. Nếu xử lý thất bại, consumer retry/DLQ theo policy và không xác nhận offset thành công quá sớm.

Outbox hạn chế mất hẳn tín hiệu do crash sau DB commit, nhưng Kafka và Redis **không tự tham gia transaction PostgreSQL**. Delivery vẫn có thể at-least-once, duplicate hoặc trễ, và Redis có thể còn stale trong cửa sổ nhất quán được công bố.

### 17.2. Evict khác refresh theo payload event

Lệnh xóa cache đúng key thường idempotent: xóa hai lần vẫn để key vắng. Nhưng nếu consumer **refresh trực tiếp từ payload event**, một record cũ được retry có thể đến sau record mới:

~~~text
Source DB đã ở version 5.
Event version 5 đến trước -> cache price=12000.
Event version 4 bị retry, đến sau -> cache price=10000.
~~~

Nếu consumer không so version, cache bị ghi lùi. Khi refresh, cần chống stale event bằng version guard, đúng ordering và Redis compare-and-set hoặc Lua nếu việc so/ghi phải atomic. `eventId` hỗ trợ deduplicate, còn `product.version` giúp chống ghi lùi; hai mục tiêu không đồng nhất.

### 17.3. Ma trận test outbox–Kafka–Redis

| Mục tiêu | Ranh giới thật | Assertion |
| --- | --- | --- |
| Commit sinh event bền | Spring service + PostgreSQL | Có row product mới và outbox đúng SKU/version |
| Rollback không sinh event | Spring service + PostgreSQL | Cả dữ liệu nguồn và outbox đều không đổi |
| Publish đúng contract | Outbox publisher + Kafka Testcontainers | Topic, key, headers, payload và version đúng |
| Consumer evict Redis | Kafka consumer + Redis Testcontainers | Key SKU thay đổi bị xóa, SKU khác giữ nguyên |
| Event duplicate | Broker + consumer | Không tạo side effect sai khi replay cùng event ID |
| Event cũ đến muộn | Consumer + Redis | Không refresh cache từ V5 về V4 |
| Redis outage giữa xử lý | Consumer + fault injection | Message retryable, ack không được báo thành công sai |
| Multi-instance app | Hai app instances/L1 caches | Không còn stale ngoài SLA |

Đừng gọi một JUnit test mock `ProductChangedPublisher` là bằng chứng consumer đã xóa Redis. Mỗi ranh giới cần ít nhất một phép kiểm chứng với tài nguyên thật tương ứng khi điều đó quan trọng với hệ thống.

## 18. Concurrency test: điều phối race thay vì ngủ và hy vọng

Test tuần tự ở phần 12 có giá trị nhưng chưa chứng minh hành vi khi GET cache miss và PUT commit giao nhau. Để tái hiện race ở phần 15, cần chặn **đúng thời điểm giữa DB SELECT và Redis SET** bằng barrier/latch hoặc test hook có chủ đích.

Các bước:

1. Seed SKU riêng, giá V1=10000; Redis miss.
2. Cho reader T1 đọc V1 từ PostgreSQL, rồi giữ lại **trước cache SET**.
3. Writer T2 commit giá V2=12000 và evict Redis.
4. Mở T1 để nó tiếp tục cache SET giá V1.
5. Kiểm tra Redis thật và API response theo consistency policy.
6. Nếu hợp đồng yêu cầu không stale, version/fence/CAS phải từ chối V1.
7. Release tất cả hook trong `finally` và đặt timeout cho chờ đợi.

Khung điều phối cần gắn vào đúng test adapter, chưa phải test hoàn chỉnh:

~~~java
CountDownLatch beforeCacheSet = new CountDownLatch(1);
CountDownLatch resumeCacheSet = new CountDownLatch(1);

// Hook chạy trong reader sau DB SELECT, trước cache write:
beforeCacheSet.countDown();
if (!resumeCacheSet.await(5, TimeUnit.SECONDS)) {
    throw new AssertionError("cache-set gate timeout");
}

// Test thread:
// - Khởi chạy T1.
// - assertTrue(beforeCacheSet.await(5, TimeUnit.SECONDS));
// - Writer T2 commit V2 rồi evict.
// - resumeCacheSet.countDown();
// - Assert Redis thật không giữ V1 nếu cam kết strict.
// - Luôn release latch trong finally.
~~~

Một Mockito mock chỉ ghi nhận phương thức SET không đủ để chứng minh Redis thật đã chặn stale write. Có thể dùng một test-only decorator quanh `Cache` để điều phối, trong khi PostgreSQL/Redis vẫn thật.

### Kiểm tra phạm vi invalidation khi hai SKU khác nhau

- Tạo `skuA` và `skuB` với giá khác nhau.
- Warm cache cho cả hai.
- Update A; evict entry A.
- Xác minh B **vẫn còn cache entry** và có giá đúng.
- GET A reload V2, GET B giữ kết quả hợp lệ.

Nếu code vô tình gọi `cache.clear()` hoặc `@CacheEvict(allEntries=true)`, body HTTP sau đó có thể vẫn đúng do reload, nhưng test kiểm tra entry B sẽ phát hiện việc invalidation quá rộng.

**Không dùng `Thread.sleep(100)` để giả định race chắc chắn xảy ra.** CI bận và scheduler thực tế có thể đảo thứ tự các thao tác. Nếu sản phẩm chấp nhận bounded staleness thay vì strict, test phải có deadline/tolerance theo SLA thực.

## 19. Observability: hiểu hit/miss, lỗi và lag giữa commit–evict

Một bộ integration test tốt có thể cung cấp thông tin chẩn đoán khi một release thay đổi hành vi caching.

| Chỉ số/dấu vết | Giúp phát hiện | Lưu ý |
| --- | --- | --- |
| Cache hit/miss theo cache name | Cache bị bypass, key thay đổi, stampede | Tránh đưa SKU làm metric label cardinality cao |
| Redis command latency/timeout | Redis kết nối chậm hoặc lỗi | Không quy mọi lỗi HTTP cho Redis |
| Thời gian DB commit → eviction | Độ trễ stale window | Đo theo trace/correlation, không chỉ thời điểm log tùy tiện |
| Outbox pending/retry/DLQ | Tín hiệu thay đổi chưa được tiêu thụ | Theo dõi lag và recovery |
| Query count PostgreSQL | Cache hit không còn hiệu quả | Tách khỏi query background khác |
| Cache version vs source version | Bản cache cũ | Chỉ dùng probe và dữ liệu không nhạy cảm |
| GET sau PUT theo request ID | Contract read-after-write | Đồng nhất các điểm đo và request scope |

**Không in secret, token, dữ liệu cá nhân hoặc toàn bộ serialized Redis value vào CI log.** Cache key có thể chứa tenant, email hoặc identifier nhạy cảm; có thể cần masking/hashing và giới hạn cardinality.

### Phân tầng phép kiểm thử

| Tầng test | Mục tiêu | Tài nguyên |
| --- | --- | --- |
| Unit | Quy tắc chọn key và event type | Pure methods |
| Component | Listener chọn đúng cache name/key | Có thể mock CacheManager |
| Integration | Redis thật, PostgreSQL thật, transaction thật | Testcontainers |
| HTTP contract | PUT/GET trả dữ liệu theo SLA | Server/HTTP client thật |
| Reliability | Redis outage, Kafka lag, stale race | Fault injection, Kafka, barriers |
| Performance | Tải DB, stampede, miss rate | Bộ dữ liệu đại diện và metrics |

Unit/mock tests vẫn hữu ích ở phạm vi của chúng; chúng không thay bằng chứng integration về Redis và PostgreSQL.

## 20. Ma trận test tối thiểu và những lỗi dễ bỏ sót

Một API sản phẩm có thể có nhiều đường thay đổi dữ liệu. Test invalidation chỉ kiểm tra “đổi giá một lần rồi GET lại” chưa phải đủ cho toàn hệ thống.

| Kịch bản | PostgreSQL source | Redis cache | Assertion HTTP/business |
| --- | --- | --- | --- |
| GET lần đầu | Có Product V1 | Miss rồi set V1 | HTTP 200, giá V1 |
| GET lần hai | Không đổi | Hit V1 | Chứng minh cache được sử dụng |
| Direct SQL ngoài service | V1 → V2 | Vẫn V1 tới invalidation/TTL | Thể hiện chính xác staleness ngoài phạm vi |
| PUT commit qua service | V2, version tăng | Evict entry V1 | GET sau PUT thấy V2 theo SLA |
| PUT rollback | Giữ V1 | V1 còn hợp lệ | Không lộ giá V2 chưa commit |
| Create sau negative cache | Thêm row | Negative cache bị xóa | Không giữ 404 sai |
| Delete hoặc soft-delete | Xóa hoặc ẩn row | Positive entry bị xóa | 404/ẩn theo contract |
| Update A, B không đổi | Chỉ A có version mới | A evict, B còn | Không xóa nhầm cache B |
| Tenant khác cùng SKU | Hai source rows | Cache keys riêng | Không đọc chéo tenant |
| Cached catalog sort theo giá | Giá thay đổi | List được invalidated/refreshed | Pagination/sort mới đúng |
| Redis GET timeout | DB vẫn sẵn | Không khả dụng | Fallback/error đúng chính sách |
| Redis DEL timeout sau commit | V2 đã commit | V1 có thể còn | Không báo DB rollback giả, có repair |
| GET miss chậm + PUT commit | DB lên V2 | V1 không sống quá SLA | Version/fencing nếu cần |
| Outbox + Kafka event | Product/outbox đúng | Consumer evict | Topic/key/payload và Redis đúng |
| Duplicate/out-of-order event | DB ở version mới | Không refresh lùi | Idempotency/version guard |
| Rolling deployment | Cache data từ release cũ | Old serialized bytes | Reader mới xử lý hoặc namespace version mới |

### Những anti-pattern cần tránh

| Cách làm | Vì sao rủi ro? | Thay thế |
| --- | --- | --- |
| Chỉ assert PUT trả 204 | Cache có thể vẫn stale | GET tiếp và assert Redis |
| Chỉ assert JDBC UPDATE thành công | Không kiểm tra cache | CacheManager/Redis assertions |
| Mockito `verify(evict)` được gọi | Không xác minh Redis thật, key prefix hoặc serialization | Redis Testcontainers |
| Evict trước transaction commit | Reader có thể nạp dữ liệu cũ | Invalidation sau commit |
| Tin một Spring event nội bộ luôn bền | Process crash làm mất tín hiệu | Outbox/CDC khi cần |
| Dùng TTL 10 phút nhưng hứa read-after-write ngay | Cửa sổ stale quá rộng | Protocol hoặc cache invalidation mạnh hơn |
| Dùng `FLUSHALL` trong teardown | Xóa data của test khác trên Redis chung | Evict theo key/namespace của test |
| `@Transactional` trên JUnit HTTP test để dọn DB | Server thread đã commit độc lập | Cleanup theo owner hoặc DB disposable |
| Cache key không có tenant | Data leak qua kết quả cache | Tenant scope và authorization |
| Chỉ evict product detail | Catalog/search/count cache còn cũ | Dependency graph cho cache |
| Cache event V1 đến muộn ghi đè V2 | Dữ liệu cache bị ghi lùi | Version guard/compare atomic |
| Dùng `Thread.sleep` để tái hiện race | Test flaky, không có bằng chứng chắc | Barrier/fault injection có kiểm soát |
| Tắt Redis/Kafka container dùng chung trong test lỗi | Làm test song song fail ngoài phạm vi | Resource riêng cho fault tests |

**Đặc biệt:** read-after-write, cache coherence trong nhiều instance và exactly-once event delivery là những mục tiêu khác nhau. Một testcase chỉ kiểm chứng một trong số đó không được diễn giải là đã bảo đảm hai mục tiêu còn lại.

## 21. Bài tập thực hành: giá, tồn kho và catalog cache

Hệ thống thương mại điện tử gồm:

- `GET /products/{sku}` đọc PostgreSQL qua Redis cache TTL 10 phút.
- `PUT /products/{sku}/price` cập nhật giá.
- `POST /orders` trừ tồn kho và ghi outbox.
- `GET /catalog?category=BOOKS&sort=price` dùng cache cho danh sách.
- Batch import hàng đêm cập nhật giá bằng SQL trực tiếp.
- Một service khác nhận Kafka `ProductChanged` để làm mới cache Caffeine nội bộ.

**Yêu cầu:**

1. Liệt kê các cache entries cần invalidates khi price, stock, visibility hoặc tenant ownership thay đổi.
2. Thiết kế đường PUT bảo đảm PostgreSQL commit trước Redis eviction trong một app.
3. Nếu batch import không qua service, đề xuất cách phát tín hiệu thay đổi đủ bền.
4. Viết JUnit PostgreSQL/Redis Testcontainers theo chuỗi miss → hit → PUT V2 → GET V2.
5. Viết test rollback, bảo đảm cache không có giá V2 chưa commit.
6. Kiểm tra giá đổi làm thay đổi thứ tự trong cached catalog; không chỉ detail.
7. Thiết kế cache key đúng cho hai tenant có cùng mã SKU.
8. Tái hiện race T1 đọc V1 rồi T2 commit/evict, sau đó T1 SET; nêu biện pháp bảo vệ.
9. Thiết kế Kafka/outbox consumer với eventId, version, retry/DLQ và xử lý replay.
10. Khi Redis outage sau commit, xác định response API và repair policy để client không hiểu sai trạng thái giao dịch.

### Gợi ý đáp án

| Vấn đề | Hướng xử lý |
| --- | --- |
| Detail | Evict `productBySku[sku]` |
| Catalog | Invalidate list cache, category epoch hoặc TTL có deadline |
| Stock | Evict availability/basket projections phụ thuộc stock |
| Commit | `@TransactionalEventListener(AFTER_COMMIT)` cho đường synchronous cơ bản |
| Batch import | Outbox trong DB transaction, CDC hoặc writer governance |
| Redis test | Hai container thật, Spring Cache thật, GET/PUT HTTP thật |
| Rollback | DB giữ V1, cache V1 vẫn hợp lệ |
| Tenant | Key chứa tenant đã xác thực, filter DB theo tenant |
| Race | Version/fencing/CAS, hoặc công bố bounded stale window |
| Message | Outbox/Kafka Testcontainers, duplicate và replay policy |
| Redis outage | Repair/TTL hoặc strict read path phù hợp, không báo rollback giả |

### Câu hỏi suy luận

**1.** Nếu test JUnit chỉ assert `verify(cache.evict("SKU-1"))` pass, có thể kết luận GET kế tiếp không bao giờ trả giá cũ không?

**Không.** Chưa có bằng chứng Redis vật lý xóa đúng key/prefix, không có L1 cache khác, và không có reader cũ đang chuẩn bị SET lại V1.

**2.** Nếu listener dùng `AFTER_COMMIT`, tại sao vẫn có thể thấy giá cũ?

Vì có khoảng thời gian giữa commit và DEL, Redis DEL có thể lỗi, source có thể được sửa từ đường không phát event, hoặc cache miss trước đó có thể ghi lại dữ liệu cũ sau invalidation.

**3.** Nếu Kafka consumer nhận event duplicate, việc `DEL` cùng key hai lần có làm mất dữ liệu PostgreSQL không?

Thông thường không, vì Redis là cache thứ cấp; nhưng việc consumer vừa đọc vừa refresh theo event có thể có rủi ro riêng. Cần bảo đảm ID/version và idempotency theo hành vi thực, không suy ra từ tên method.

## 22. Checklist trước khi chạy CI

- [ ] Xác định source of truth và mức nhất quán API hứa sau commit.
- [ ] Đã kiểm kê mọi nguồn ghi: service, admin, batch job, consumer và hệ ngoài.
- [ ] Invalidation áp dụng sau commit; rollback không tạo cache của dữ liệu chưa commit.
- [ ] Cache miss, hit và reload PostgreSQL được kiểm tra độc lập.
- [ ] Redis thật được dùng trong Testcontainers khi cần chứng minh cache behavior.
- [ ] PostgreSQL schema, constraints và transaction chạy trên database thật.
- [ ] HTTP test seed fixture đã commit, cleanup theo unique owner key.
- [ ] Cache key chứa tenant/filter/locale/scope có ảnh hưởng kết quả.
- [ ] Cache hit không bỏ qua authorization.
- [ ] Có xử lý detail, list, search, count và aggregate caches khi nguồn đổi.
- [ ] Create/delete/restore/soft-delete/negative cache có policy riêng.
- [ ] TTL, key prefix, serializer và cache value version được kiểm chứng.
- [ ] Không nhầm TTL với bảo đảm invalidation tức thì.
- [ ] Redis read/write/evict timeout có fallback, repair hoặc response policy rõ.
- [ ] Spring application event in-process không bị coi là durable event.
- [ ] Nếu cần delivery bền, outbox/Kafka/consumer được kiểm chứng với tài nguyên thật.
- [ ] Có test concurrency theo barrier nếu SLA yêu cầu chặn stale resurrection.
- [ ] Evict một SKU không xóa nhầm SKU khác.
- [ ] Multi-instance/local L1 cache có cơ chế invalidation nếu được sử dụng.
- [ ] Suite không dùng `FLUSHALL` trên Redis chung hoặc xóa bảng của test khác.
- [ ] Redis/PostgreSQL host và port lấy động từ Testcontainers.
- [ ] Spring TestContext cache không giữ connection tới container đã bị dừng.
- [ ] Async tests có deadline, không sleep theo phỏng đoán hoặc nuốt lỗi teardown.
- [ ] Không log secret, dữ liệu cá nhân hoặc security metadata nhạy cảm trong cache keys/metrics.

**Kết luận:** cache invalidation là một phần của **hợp đồng dữ liệu**, không chỉ là lời gọi Redis `DEL`. Với PostgreSQL là source of truth, cần xác minh chính xác commit/rollback, phạm vi cache key, mọi đường thay đổi và mức stale được chấp nhận. `@Cacheable` kết hợp listener sau commit giải quyết một đường update tuần tự, nhưng race, Redis outage, cập nhật ngoài ứng dụng và event delivery nhiều service cần TTL, version/fencing, outbox hoặc thiết kế read path mạnh hơn. Integration test đáng tin cậy phải đi qua **PostgreSQL và Redis thật**, kiểm tra response và trạng thái cache sau mutation, rồi bổ sung kịch bản Kafka/concurrency tại những ranh giới nghiệp vụ yêu cầu.
