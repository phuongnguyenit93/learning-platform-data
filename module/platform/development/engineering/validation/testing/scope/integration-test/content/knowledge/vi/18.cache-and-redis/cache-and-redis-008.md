# Dependency cache không sẵn sàng và hành vi fallback

> **Chương:** Cache và Redis  
> **Module:** `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST`  
> **Định hướng:** Thiết kế kiểm thử tích hợp xác minh tương tác thật giữa API, service, database, messaging và phụ thuộc bên ngoài. Thực hành JUnit, Spring TestContext, Testcontainers, fixture, transaction và cô lập dữ liệu để tạo bộ test ổn định trong CI.

## Mục tiêu học tập

Hoàn thành bài này, bạn có thể:

1. Xác định cache là thành phần **tăng tốc** hay **nguồn quyết định bắt buộc**, từ đó chọn đúng chính sách khi Redis không sẵn sàng.
2. Phân biệt **cache miss**, **cache outage**, **request timeout**, **cache value lỗi định dạng**, **cache stale** và **backend database outage**.
3. Giải thích **fail-open**, **fail-closed**, đọc từ database, dùng dữ liệu stale có kiểm soát hoặc trả lỗi có chủ đích; hiểu tại sao không có một fallback áp dụng cho mọi API.
4. Thiết kế kiểm thử **API → service → Redis/PostgreSQL thật** bằng JUnit 5, Spring Boot, Spring Cache và Testcontainers.
5. Kiểm soát `CacheErrorHandler`, timeouts, retry, circuit breaker, cache key/TTL, invalidation, bảo mật dữ liệu và consistency.
6. Kiểm tra mất kết nối, Redis chậm, lỗi cả Redis lẫn database, phục hồi Redis, cache stampede và các hành vi khi nhiều requests đồng thời.
7. Viết oracle phân biệt HTTP response, dữ liệu database đã commit, số lần truy cập cache, thời gian đáp ứng, log/metrics và phần còn ngoài phạm vi.
8. Cô lập fixture, port động, connection pools và lifecycle của cache để các integration tests không chập chờn trong CI.

## 1. Tình huống: API còn phục vụ được khi Redis ngừng hoạt động?

Giả sử một hệ thống bán hàng có API `GET /products/{sku}`. Sản phẩm được lưu bền vững trong PostgreSQL; Redis giữ bản sao tạm thời của tên và giá sản phẩm nhằm giảm tải database. Một luồng đọc bình thường:

```mermaid
flowchart LR
    Client["HTTP client"] --> API["Spring MVC / ProductController"]
    API --> S["ProductCatalogService"]
    S -->|"GET product:key"| R[("Redis cache")]
    R -->|"hit"| S
    R -.->|"miss / unavailable"| S
    S -->|"query on miss/fallback"| DB[("PostgreSQL")]
    DB --> S
    S -.->|"best-effort populate"| R
    S --> API
```

Nếu Redis từ chối kết nối nhưng PostgreSQL vẫn khỏe, một API đọc **danh mục sản phẩm công khai** có thể tiếp tục trả dữ liệu từ PostgreSQL. Tuy nhiên, request có thể chậm hơn và database chịu nhiều tải hơn.

Với một API khác dùng Redis để lưu **trạng thái khóa tài khoản, hạn mức chống gian lận hoặc token đã bị thu hồi**, việc “bỏ qua Redis rồi cho phép” có thể trở thành lỗi bảo mật. Ở đó cần một nguồn xác thực thay thế thật sự tin cậy, hoặc từ chối request theo policy.

**Câu hỏi kiểm thử không chỉ là “API có trả 200 không?”** mà là:

- Request có chạy đúng nhánh fallback và trả **dữ liệu hợp lệ, không phải giá trị cứng**?
- Có truy cập database thật hay một mock được lập trình luôn trả success?
- Khi Redis treo, request có hết hạn trong thời gian hữu hạn không?
- Nếu PostgreSQL cũng lỗi, ứng dụng có trả lỗi rõ ràng thay vì giả thành công?
- Khi cache phục hồi, dữ liệu cũ có được dùng sai không?
- Khi nhiều requests fallback cùng lúc, database có chịu được tải và invariant còn đúng không?

## 2. Xác định vai trò của Redis trước khi chọn fallback

Không phải mọi thứ đặt trong Redis đều là “cache có thể bỏ qua”.

| Trường hợp dùng Redis | Vai trò | Chính sách khi không sẵn sàng (cần xác nhận yêu cầu) |
|---|---|---|
| Product catalog/feature nội dung công khai | Bản sao có thể tái tạo từ PostgreSQL | Có thể đọc DB và giảm chất lượng hiệu năng có kiểm soát |
| Profile public có TTL và dữ liệu không nhạy cảm | Bản sao có tuổi thọ | Có thể DB fallback; stale chỉ khi hợp đồng cho phép |
| Giá hiển thị hoặc tồn kho | Dữ liệu dễ thay đổi, sai có hậu quả | Ưu tiên nguồn sự thật; không dùng stale nếu có nguy cơ báo giá/đặt hàng sai |
| Token revocation/đăng nhập | Quyết định bảo mật | **Không được cho phép mặc định** nếu không xác minh được trạng thái |
| Rate limiter chống abuse | Kiểm soát an toàn và tài nguyên | Cần policy fail-closed hoặc cơ chế thay thế đáng tin; fail-open có rủi ro abuse |
| Idempotency key của giao dịch tài chính | Tránh double processing | Cần bảo đảm từ DB/constraint hoặc cơ chế bền vững; bỏ qua key có thể nhân đôi lệnh |
| Distributed lock | Điều phối truy cập đồng thời | Không tiếp tục như thể đang giữ lock; lock loss có thể làm mất safety |
| Queue/job state chỉ ở Redis | Có thể là nguồn dữ liệu chính của queue | Không tự có DB fallback; phải dựa trên hợp đồng durability |

**Nguyên tắc:** chỉ fail-open khi cache **không phải nguồn sự thật cũng không phải thành phần bảo vệ bất biến**. Nếu không chắc phần nào là nguồn sự thật, hãy làm rõ kiến trúc trước khi viết assertion “Redis down vẫn phải 200”.

### Giải nghĩa fail-open và fail-closed

- **Fail-open (tiếp tục có kiểm soát):** một lỗi cache không ngăn phép đọc sử dụng nguồn khác. Ví dụ Redis `GET` fail → query PostgreSQL và trả bản ghi hợp lệ.
- **Fail-closed (từ chối hoặc suy giảm có bảo vệ):** không thể xác minh một điều kiện an toàn, nên không thực hiện hành động có rủi ro. Ví dụ không thể xác thực quota khi Redis là nguồn bắt buộc → trả lỗi theo hợp đồng.
- **Stale fallback:** dùng bản sao cũ có giới hạn tuổi, chỉ nếu requirement cho phép mức chậm cập nhật cụ thể.
- **Graceful degradation:** chức năng chính vẫn phục vụ nhưng một phần thứ yếu bị tắt (ví dụ bỏ recommendations trong khi product details vẫn dựa trên DB).

“Fail-open” **không** đồng nghĩa bỏ hết exception trong mọi thao tác cache. Lỗi `GET`, `PUT` và **invalidation** có hệ quả khác nhau.

## 3. Những kiểu lỗi cần phân biệt trong integration test

Một `cache.get(key)` không trả value có thể do nhiều tình huống:

| Trạng thái | Tín hiệu quan sát | Hành vi đúng để cân nhắc |
|---|---|---|
| **Cache miss** | Redis còn hoạt động và key không có | Tải từ nguồn sự thật, có thể populate cache |
| **Redis refused/disconnected** | Không thể tạo connection, reset hoặc connection pool fail | Fallback DB nếu được phép; metrics/cache-down |
| **Redis chậm/timeout** | Command không hoàn tất trước deadline | Bounded fallback, không đợi vô hạn |
| **Sai credentials/ACL** | Redis trả lỗi xác thực/permission | Báo cấu hình lỗi, không coi là một miss bình thường; policy fallback vẫn cần ranh giới |
| **Key/value corrupt hoặc serializer sai** | Deserialization/format exception | Không tùy tiện trả giá trị; có thể fetch DB, ghi telemetry và xử lý invalidation an toàn |
| **Redis cluster failover/redirect** | Connection/route thay đổi, MOVED/ASK hoặc reconnect | Client xử lý theo config, tránh retry vô hạn |
| **Cache hit nhưng stale** | Key có value cũ vẫn được trả | Chính sách TTL/invalidation/versioning, không chữa bằng catch exception |
| **DB unavailable khi cache miss** | Cache khỏe nhưng PostgreSQL query fail | Trả lỗi hoặc fallback stale có policy; không bịa dữ liệu |
| **Cả Redis và DB unavailable** | Không có nguồn tin cậy | Error/fail-closed hoặc stale có điều kiện đã phê duyệt |

Đừng viết test dùng `when(cache.get()).thenReturn(null)` rồi tuyên bố “đã kiểm thử Redis mất kết nối”. Đó là **cache miss**, không phải network/driver failure.

Tương tự, lỗi deserialization có thể xuất hiện ngay sau khi triển khai code thay đổi kiểu cache value. Nếu test chỉ giả lập `RedisConnectionFailureException`, nó chưa bao phủ lỗi dữ liệu không tương thích dù cả hai có thể kích hoạt fallback theo policy.

## 4. Cache-aside khi đọc: bình thường và fallback

Giả sử PostgreSQL là nguồn sự thật cho product catalog. Một cache-aside read lý tưởng:

```text
GET /products/BOOK-001
  ├─ Cache HIT -> trả dữ liệu đã qua policy freshness
  ├─ Cache MISS -> query PostgreSQL -> best-effort cache PUT -> trả dữ liệu
  └─ Cache ERROR -> đo lỗi -> query PostgreSQL -> trả dữ liệu
                         └─ cache PUT có thể fail nhưng không đổi kết quả đọc
```

**Điều kiện bắt buộc:** nhánh `ERROR` không được trả một giá trị mặc định sai, không được coi kết nối Redis failed là `product not found` và không được làm rơi ngoại lệ PostgreSQL thành HTTP `200` giả.

### Bảng quyết định cho API đọc

| Redis GET | PostgreSQL | Cache PUT | Kết quả kỳ vọng ở API public catalog |
|---|---|---|---|
| Hit hợp lệ | Không cần đọc | Không cần | Trả dữ liệu hit đúng contract |
| Miss | Thành công | Thành công | Trả dữ liệu DB và populate cache |
| Miss | Thành công | Lỗi | Trả dữ liệu DB, ghi cache-write failure |
| Lỗi/timeout | Thành công | Có thể cũng lỗi | Trả dữ liệu DB nếu policy fail-open; đo fallback |
| Miss/lỗi | Không có product | Không có | Trả `404` theo contract, không biến thành `500` vì cache miss |
| Lỗi/timeout | DB lỗi | Không thể | Trả lỗi dịch vụ có kiểm soát; không giả sản phẩm tồn tại |
| Hit cũ nhưng vẫn trong TTL | Không đọc | Không có | Có thể trả stale **nếu policy nhất quán dữ liệu cho phép** |

Một response `200` sau Redis outage chỉ là bước đầu. **Oracle** cần đảm bảo đúng `sku`/`price`/`currency` từ PostgreSQL, không phải body hard-code hoặc dữ liệu đã stale vượt hạn.

## 5. Cache ở đường ghi và invalidation không thể xử lý y như cache GET

Với product update, sau khi ghi PostgreSQL có thể cần `EVICT productBySku[sku]` hoặc cập nhật cache. Đây là ranh giới consistency quan trọng hơn việc populate cache:

```mermaid
sequenceDiagram
    participant API as Product API
    participant DB as PostgreSQL
    participant R as Redis
    API->>DB: BEGIN, UPDATE product
    DB-->>API: COMMIT
    API->>R: EVICT cached product
    R--xAPI: Timeout
    Note over API,R: DB đã mới, cache key cũ có thể vẫn tồn tại
```

Nếu chỉ bỏ qua mọi Redis exception, application có thể trả “update thành công” trong khi key cũ vẫn được đọc trên các instances. Tùy consistency contract, cần:

- TTL ngắn/giới hạn tuổi dữ liệu theo yêu cầu.
- **Versioned keys**: reader biết version mới từ nguồn có tính nhất quán đã xác nhận; không chỉ đổi string key mà thiếu cơ chế version.
- Invalidation sau commit có retry **bền vững** (ví dụ outbox event), có monitoring và idempotency.
- Cập nhật có điều kiện hoặc chiến lược consistency khác; không chỉ dựa vào xóa cache best-effort cho dữ liệu quan trọng.
- Trường hợp yêu cầu strong freshness, đọc DB hoặc thiết kế cache-coherence có cam kết rõ; nếu không thể bảo đảm, trả trạng thái degraded theo policy.

Nếu eviction lỗi **sau khi DB commit**, ném exception ra API không làm DB tự rollback. Retry của client có thể tạo side effect trùng nếu API không idempotent. Vì vậy test phải kiểm tra cả **DB committed state** và **nguy cơ cache stale** thay vì chỉ assert exception hoặc HTTP status.

### Đặc biệt với transaction và Spring Cache

`@CacheEvict`, `@CachePut` và `@Transactional` có thứ tự advice/transaction cụ thể, phụ thuộc cấu hình và cách gọi qua proxy. Đừng mặc định annotation bảo đảm Redis và PostgreSQL commit nguyên tử. Spring có các lựa chọn như transaction-aware cache manager để trì hoãn một số thao tác cache đến sau transaction commit, nhưng **Redis và PostgreSQL vẫn không trở thành một distributed transaction** chỉ nhờ annotation.

Để chứng minh invariant, integration test cần tạo kịch bản lỗi Redis **đúng giai đoạn update/evict**, query DB sau request và đọc cache khi Redis phục hồi. Không thể suy luận “không stale” chỉ từ một happy-path test với Redis khỏe.

## 6. Fail-open theo tính năng, không theo toàn bộ Redis connection

Một Redis instance có thể phục vụ nhiều mục đích: catalog caching, session storage, distributed rate limiter và idempotency key. Nếu global `CacheErrorHandler` nuốt hết exceptions, không có nghĩa **mọi Redis operation** tự động fail-open: nhiều người dùng `RedisTemplate` trực tiếp, Lua scripts hoặc session store không đi qua Spring Cache AOP.

Ngay cả trong cùng Redis cache, chính sách có thể khác:

| Tính năng | Được phép trả dữ liệu khi Redis down? | Bắt buộc test thêm |
|---|---|---|
| Public product name | Có, qua PostgreSQL có thẩm quyền | Không dữ liệu sai, response bounded, DB tải tăng |
| Internal price quote | Tùy yêu cầu freshness | Không chấp nhận giá cũ vượt hợp đồng |
| Session auth | Không mặc định | Token/session validation không fail-open |
| Request limiter | Không mặc định | Không vượt giới hạn abuse mà không có cơ chế bảo vệ khác |
| Idempotent payment | Không bỏ kiểm tra trùng | Unique constraint / durable idempotency in DB |

**Quy tắc thiết kế:** quyết định fail-open/fail-closed phải thuộc **hợp đồng nghiệp vụ hoặc security policy**, không được phát sinh từ việc “thêm catch RuntimeException vào Redis adapter”.

## 7. Timeout budget, retry và circuit breaker khi Redis không phản hồi

Nếu cache lookup thường hoàn tất sau vài millisecond nhưng connection treo hàng giây, fallback DB vẫn có thể trả dữ liệu đúng **quá muộn**. Tính đúng phải xét cả response và **deadline**.

Ví dụ một request có budget 800 ms (con số minh họa, không phải SLO chung):

```text
HTTP deadline:                        800 ms
  Redis GET connection/command:       tối đa 100 ms
  PostgreSQL query:                   tối đa 400 ms
  Serialize/response + dự phòng:     phần còn lại
```

Không đặt cache timeout 2 giây rồi kỳ vọng API hoàn tất trong 800 ms. Đồng thời phải tránh cộng một loạt retries khiến tổng thời gian vượt budget.

### Những timeout khác nhau

| Timeout | Bảo vệ | Khi test cần đo |
|---|---|---|
| Connection timeout | Không kết nối được tới Redis trong hạn định | Redis down/host unreachable |
| Command/read timeout | Lệnh đã gửi nhưng không có response kịp | Redis bị `CLIENT PAUSE`/network latency theo fault injector |
| Borrow/pool timeout | Không mượn được connection vì pool đầy | Nhiều concurrent requests |
| HTTP overall deadline | Tổng thời gian xử lý API | Fallback không chậm vượt yêu cầu |
| DB query/transaction timeout | Database cũng có thể bị chậm trong fallback | Không giữ request/connection vô hạn |

Trong Spring Boot, property tên chính xác phụ thuộc phiên bản và Redis client. Ví dụ các dự án Spring Boot 3.x/Lettuce thường dùng:

```properties
spring.data.redis.connect-timeout=500ms
spring.data.redis.timeout=500ms
```

Đây là cấu hình mẫu để kiểm chứng trên **version thực tế**, không phải lời hứa mọi lệnh Redis sẽ hết hạn chính xác tại 500 ms trong mọi topology/retry.

### Retry không mặc nhiên làm hệ thống bền bỉ hơn

Khi Redis đã down, hàng trăm requests đồng loạt thử kết nối lại nhiều lần có thể làm hết thread, queue và connection pool. Chính sách thường cần:

- Retry rất ít hoặc **không retry trên request path** đối với cache-aside read có DB fallback nhanh.
- Circuit breaker hoặc cơ chế tạm tránh Redis trong outage kéo dài, có half-open probing và metrics.
- Deadline, backoff và jitter nếu có retry; không để tổng thời gian vượt request budget.
- Rate limit/bulkhead cho **fallback DB**, vì Redis down có thể làm database bị stampede.
- Khi cache trở lại, phục hồi có kiểm soát thay vì mọi request đồng loạt populate lại.

**Circuit breaker không thay thế dữ liệu:** nó chỉ tránh gọi dependency lỗi trong một thời gian; request vẫn phải dùng nguồn sự thật hoặc fail theo policy. Test phải chứng minh hành vi đó thay vì chỉ assert “breaker OPEN”.

## 8. Stale fallback: dùng giá trị cũ phải có điều kiện

Một thiết kế có thể giữ **local cache/L1** để dùng khi Redis (L2) gặp sự cố. Nhưng nếu local cache có version cũ hoặc TTL quá dài, fallback stale có thể nguy hiểm.

```text
Read:
  1. Redis L2 hoạt động? → đọc value + kiểm tra validity/version
  2. Redis không sẵn sàng:
       a. Query PostgreSQL authoritative (ưu tiên nếu khỏe)
       b. Nếu DB cũng lỗi:
            - Dùng L1 stale chỉ nếu contract cho phép
              và tuổi dữ liệu <= maxStaleAge
            - Ngược lại trả lỗi đã định nghĩa
```

### Ba chính sách freshness

| Policy | Cách xử lý khi cache/DB không khỏe | Loại dữ liệu phù hợp |
|---|---|---|
| **No stale permitted** | Không thể đọc nguồn tin cậy → lỗi | Quyền truy cập, giá giao dịch, trạng thái thanh toán |
| **Bounded stale** | Dùng bản sao không quá 30 giây, có telemetry | Nội dung public ít thay đổi nếu đã phê duyệt |
| **Stale-while-revalidate** | Trả stale hợp lệ rồi cập nhật bất đồng bộ | Nội dung có hợp đồng chấp nhận chậm cập nhật và worker có kiểm soát |

TTL của Redis **không tự bảo đảm max stale age sau Redis outage**: nếu một bản sao đã rời Redis vào cache cục bộ, nó cần timestamp/version và kiểm soát tuổi **riêng**. Trong test phải sử dụng clock/fixture có thể kiểm soát thay vì `Thread.sleep` dài gây flaky.

### Trường hợp negative caching

Cache có thể lưu “không có sản phẩm”. Nếu chỉ kiểm tra `null`, ta không phân biệt **cache miss**, **negative cached 404** và **cache bị lỗi**. Một sản phẩm mới xuất hiện ngay sau khi cache đã lưu “not found” có thể bị báo 404 cho đến hết TTL. Policy negative caching phải có TTL ngắn, invalidation và tests cho “create after negative hit”, nếu domain cần nhìn thấy dữ liệu mới kịp thời.

Không trả một giá trị mặc định như `stock=0` hoặc `authorized=true` khi Redis lỗi chỉ để tránh exception; đây có thể là sai nghiệp vụ hoặc lỗ hổng an toàn.

## 9. Spring Cache: `@Cacheable` và `CacheErrorHandler`

Spring Cache abstraction có thể lưu kết quả `@Cacheable` bằng `RedisCacheManager`. Mặc định, lỗi của cache provider **không nhất thiết được nuốt**: cần một error policy rõ ràng nếu muốn DB fallback khi Redis `GET`/`PUT` lỗi.

### Ví dụ cache-aside trên product name

```java
import org.springframework.cache.annotation.Cacheable;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;

@Service
public class ProductCatalogService {
    private final JdbcTemplate jdbc;

    public ProductCatalogService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Cacheable(cacheNames = "productName", key = "#sku")
    public String findName(String sku) {
        return jdbc.queryForObject(
            "SELECT display_name FROM products WHERE sku = ?",
            String.class, sku);
    }
}
```

Đường thực thi cần qua **Spring-managed proxy**: `new ProductCatalogService(...)` hoặc một self-invocation `this.findName(...)` trong cùng bean có thể bỏ qua caching advice. Khi test chỉ gọi method Java trực tiếp, không thể khẳng định đã kiểm thử Redis.

### Một chính sách minh họa: bỏ qua lỗi GET/PUT, không bỏ qua EVICT/CLEAR

```java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.cache.Cache;
import org.springframework.cache.annotation.CachingConfigurer;
import org.springframework.cache.annotation.EnableCaching;
import org.springframework.cache.interceptor.CacheErrorHandler;
import org.springframework.context.annotation.Configuration;

@Configuration
@EnableCaching
public class ProductCacheFailurePolicy implements CachingConfigurer {
    private static final Logger log =
        LoggerFactory.getLogger(ProductCacheFailurePolicy.class);

    @Override
    public CacheErrorHandler errorHandler() {
        return new CacheErrorHandler() {
            @Override
            public void handleCacheGetError(
                    RuntimeException ex, Cache cache, Object key) {
                // Hệ thống metrics thực nên phân loại operation/error.
                log.warn("Cache GET failed for {}", cache.getName(),
                    ex);
                // Swallow: @Cacheable có thể chạy method gốc -> DB.
            }

            @Override
            public void handleCachePutError(
                    RuntimeException ex, Cache cache,
                    Object key, Object value) {
                log.warn("Cache PUT failed for {}", cache.getName(),
                    ex);
                // Swallow: DB read thành công vẫn có thể trả kết quả.
            }

            @Override
            public void handleCacheEvictError(
                    RuntimeException ex, Cache cache, Object key) {
                // Invalidation là vấn đề correctness, không fail-open
                // một cách vô điều kiện theo policy ở ví dụ này.
                throw ex;
            }

            @Override
            public void handleCacheClearError(
                    RuntimeException ex, Cache cache) {
                throw ex;
            }
        };
    }
}
```

**Giới hạn quan trọng của ví dụ:**

1. Đây chỉ là chính sách cho **Spring Cache AOP**; `RedisTemplate` trực tiếp, Redis session, rate limiting hoặc distributed locks không tự dùng cùng handler.
2. Khi handler **nuốt lỗi GET**, Spring Cache có thể coi không lấy được cached value rồi gọi method nghiệp vụ. Khi **PUT lỗi** được nuốt, kết quả method vẫn có thể được trả.
3. Chính sách throw khi EVICT/CLEAR chỉ **phát hiện lỗi**, **không khôi phục atomicity**. Nếu database đã commit, API có thể báo lỗi nhưng row mới vẫn tồn tại; cần thiết kế consistency/invalidation retry theo mục 5.
4. Với dữ liệu yêu cầu strong freshness, không thể áp dụng mặc định fail-open này chỉ vì method dùng `@Cacheable`.
5. Không log token/PII trong cache keys hoặc values; ví dụ chỉ ghi tên cache và stack trace. Trong production nên đo metrics và giới hạn tần suất log khi Redis down.
6. Cần cấu hình `RedisCacheManager`, Redis serialization và `@EnableCaching` thật; handler không có tác dụng nếu test thay CacheManager bằng `ConcurrentMapCacheManager` hoặc không qua proxy.

Nếu handler đã được đăng ký nhưng test API vẫn báo `500` khi Redis stop, hãy kiểm tra loại exception, cache manager được chọn, lời gọi có đi qua proxy hay không và có lệnh Redis khác trong service đang ném lỗi ngoài Spring Cache abstraction.

## 10. Spring MVC endpoint để kiểm tra đường thực thi thật

Controller minh họa dùng service trên, chỉ đọc dữ liệu public:

```java
import java.util.Map;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/products")
public class ProductController {
    private final ProductCatalogService catalog;

    public ProductController(ProductCatalogService catalog) {
        this.catalog = catalog;
    }

    @GetMapping("/{sku}")
    public Map<String, String> getProduct(@PathVariable String sku) {
        return Map.of("sku", sku, "name", catalog.findName(sku));
    }
}
```

Nếu query không tìm thấy product, `JdbcTemplate.queryForObject` có thể ném `EmptyResultDataAccessException`; ứng dụng thực cần map lỗi này thành `404` có error body ổn định. Bài test dưới đây dùng SKU đã seed, nên chỉ minh họa đường đọc thành công và Redis failure.

**Không nhầm boundary:** `@WebMvcTest` + mock `ProductCatalogService` chỉ xác minh controller/JSON, **không** xác minh Redis unavailable → PostgreSQL fallback. Muốn test điều đó, giữ service/JDBC/Redis thật trong application context.

## 11. Integration test: Redis ngừng hoạt động nhưng PostgreSQL còn khỏe

Mục tiêu của test:

1. Khởi động **Redis thật** và **PostgreSQL thật** bằng Testcontainers.
2. Seed một sản phẩm đã commit.
3. Gọi API qua **HTTP socket thực**; lần đầu lấy từ DB và populate cache.
4. Xác nhận key thật sự được ghi vào Redis — tránh trường hợp test xanh vì caching chưa bao giờ bật.
5. Làm Redis không còn sẵn sàng, rồi cập nhật dữ liệu trong PostgreSQL để tạo oracle phân biệt cached value và DB value.
6. Gửi HTTP request mới; API vẫn trả dữ liệu **mới từ PostgreSQL**, không lấy nhầm giá trị cached cũ hoặc rơi vào HTTP 500.

### Ví dụ JUnit 5 + Spring Boot + Testcontainers

Giả định application có `ProductController`, `ProductCatalogService` và `ProductCacheFailurePolicy` ở mục 9–10, cùng migration tạo `products(sku PRIMARY KEY, display_name)`.

```java
import com.fasterxml.jackson.databind.JsonNode;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.client.TestRestTemplate;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.annotation.DirtiesContext;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.GenericContainer;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.utility.DockerImageName;

import java.util.UUID;
import static org.assertj.core.api.Assertions.assertThat;

@Testcontainers
@DirtiesContext(classMode = DirtiesContext.ClassMode.AFTER_CLASS)
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT,
    properties = {
        "spring.cache.type=redis",
        "spring.data.redis.connect-timeout=500ms",
        "spring.data.redis.timeout=500ms"
    })
class RedisOutageProductHttpIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine")
            .withDatabaseName("catalog_it")
            .withUsername("it")
            .withPassword("it");

    @Container
    static final GenericContainer<?> redis =
        new GenericContainer<>(
            DockerImageName.parse("redis:7.2-alpine"))
            .withExposedPorts(6379);

    @DynamicPropertySource
    static void registerEndpoints(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add(
            "spring.datasource.username", postgres::getUsername);
        registry.add(
            "spring.datasource.password", postgres::getPassword);
        registry.add("spring.data.redis.host", redis::getHost);
        registry.add(
            "spring.data.redis.port",
            () -> redis.getMappedPort(6379));
    }

    @Autowired TestRestTemplate http;
    @Autowired JdbcTemplate jdbc;
    @Autowired StringRedisTemplate redisStrings;

    @Test
    void redisFailureFallsBackToCommittedPostgresValue() {
        String sku = "BOOK-" + UUID.randomUUID();
        jdbc.update(
            "INSERT INTO products(sku, display_name) VALUES (?, ?)",
            sku, "Original name");

        ResponseEntity<JsonNode> first = http.getForEntity(
            "/products/{sku}", JsonNode.class, sku);
        assertThat(first.getStatusCode()).isEqualTo(HttpStatus.OK);
        assertThat(first.getBody()).isNotNull();
        assertThat(first.getBody().path("name").asText())
            .isEqualTo("Original name");

        // Tên cache + prefix này là convention mặc định của
        // RedisCacheManager; nếu project customizes prefix thì đổi.
        assertThat(
            redisStrings.hasKey("productName::" + sku))
            .isTrue();

        // Chỉ một kịch bản outage trong class riêng:
        // không dùng lại Redis container đã stop cho test kế tiếp.
        redis.stop();

        // Source of truth đổi; cached value trước outage đã cũ.
        jdbc.update(
            "UPDATE products SET display_name = ? WHERE sku = ?",
            "Updated name", sku);

        ResponseEntity<JsonNode> afterOutage = http.getForEntity(
            "/products/{sku}", JsonNode.class, sku);
        assertThat(afterOutage.getStatusCode())
            .isEqualTo(HttpStatus.OK);
        assertThat(afterOutage.getBody()).isNotNull();
        assertThat(afterOutage.getBody().path("sku").asText())
            .isEqualTo(sku);
        assertThat(afterOutage.getBody().path("name").asText())
            .isEqualTo("Updated name");
    }
}
```

**Giới hạn của mẫu:** đây là mã minh họa chưa được compile/chạy trên repository cụ thể. Cần Spring Boot Web, Spring Data Redis/Lettuce, `@EnableCaching`, RedisCacheManager thật, Spring JDBC, PostgreSQL migration, Spring Boot Test, JUnit, AssertJ và Testcontainers. `StringRedisTemplate` được dùng để xác nhận key khi Redis **đang khỏe**; không gọi nó sau `redis.stop()`. Test có **một test method trong class riêng** vì stop container sẽ ảnh hưởng các scenarios sau. `@DirtiesContext` tránh reuse context có Redis endpoint đã dừng. Quản lý start/stop và port cần phù hợp version Testcontainers/Spring Boot thực tế.

### Vì sao phải warm cache và kiểm tra key?

Nếu quên `@EnableCaching` hoặc gọi `ProductCatalogService.findName` bằng self-invocation bỏ qua AOP, cả hai HTTP requests đều truy vấn PostgreSQL và vẫn trả “Updated name”. Nếu test chỉ assert response sau outage, nó **không chứng minh đã xảy ra cache failure**. Việc xác nhận Redis key trước khi stop là một bằng chứng rằng cache path hoạt động ở điều kiện bình thường.

### Vì sao cập nhật DB sau khi Redis stop?

Nó tạo **oracle phân biệt**: giá trị đã từng cache là “Original name”, nguồn sự thật hiện tại là “Updated name”. Nếu sau outage API trả “Updated name”, kết hợp với bằng chứng cache đã được sử dụng trước đó, test có sức thuyết phục hơn khi nói nhánh fallback truy vấn DB.

Tuy nhiên test chưa đo được **số lần query DB**, thời gian đáp ứng hoặc hiệu ứng recovery. Khi những điều ấy thuộc acceptance criteria, thêm metrics/tracing, DB query counters phù hợp hoặc một bài test fault injection riêng; không suy ra từ một assertion body.

### Vì sao stop Redis không phải công cụ cho mọi loại lỗi?

`redis.stop()` chủ yếu gây **connection refusal/disconnection**, không mô phỏng hoàn toàn:

- Redis còn kết nối nhưng command phản hồi chậm.
- Chặn một chiều giữa client và server.
- Packet loss, jitter hoặc connection reset giữa request.
- ACL/credential sai, lỗi command cụ thể hoặc cluster failover.
- Recovery trong cùng application context với endpoint không thay đổi.

Vì vậy, dùng class này như **một bài chứng minh outage**, không coi nó đã bao phủ toàn bộ resilience.

## 12. Fault injection để kiểm tra timeout và phục hồi

Để giữ Redis container còn sống nhưng can thiệp **đường truyền**, có thể dùng một network proxy chuyên cho test như **Toxiproxy** trong Testcontainers:

```mermaid
flowchart LR
    APP["Spring Boot / Lettuce"] -->|"Redis host:port = proxy"| TOXI["Toxiproxy"]
    TOXI --> REDIS[("Redis container")]
    APP --> PG[("PostgreSQL container")]
    TEST["JUnit fault controller"] -.->|"add latency / cut link / restore"| TOXI
```

**Thiết kế test phải cấu hình Spring Redis client trỏ vào proxy** ngay từ lúc khởi động. Nếu application vẫn dùng mapped port trực tiếp của Redis, cắt proxy sẽ không gây outage thật; test có thể xanh giả.

Một kế hoạch test:

```text
GIVEN PostgreSQL và Redis còn khỏe
  warm key và xác nhận cache hit
WHEN proxy chặn kết nối tới Redis
  GET product
THEN API fallback từ PostgreSQL, không vượt deadline
WHEN proxy được mở lại
  chờ client reconnect với giới hạn
  GET product
THEN cache được populate trở lại và không trả stale value
```

### Cắt kết nối khác thêm độ trễ

| Fault | Cách quan sát | Oracle |
|---|---|---|
| Cut link | Client mất giao tiếp Redis | Fallback DB hoặc fail-closed theo policy |
| Latency > Redis command timeout | Cache operation bị timeout | API vẫn có bounded response |
| Packet loss/reset | Một số lệnh thất bại ngắt quãng | Không mất business invariant, metrics thể hiện lỗi |
| Redis khôi phục | Command bắt đầu thành công trở lại | Không trả value cũ trái policy; breaker/reconnect trở về |
| Chỉ DB chậm trong khi cache down | Hai dependency cùng suy giảm | HTTP deadline và error policy được tôn trọng |

Các API điều khiển fault khác nhau theo phiên bản Toxiproxy/Testcontainers; khi triển khai phải kiểm tra version cụ thể. Không dùng `Thread.sleep(5000)` làm công cụ mô phỏng hỏng Redis: sleep ở test thread không làm network command của Spring chậm đi.

### Test phục hồi cần tách khỏi test stop container

Nếu `redis.stop()` rồi `redis.start()` lại, mapped host port **có thể thay đổi** và Spring context cache/connection pool còn giữ URL cũ. Kết quả fail không nhất thiết chứng minh Redis client không reconnect đúng. Để thử recovery trên cùng endpoint, dùng proxy có **port ổn định trong một test run** hoặc cấu hình network/lifecycle phù hợp, rồi quan sát reconnect/cache repopulation.

## 13. Tách test HTTP contract, cache integration và database invariant

Một bộ tests có ý nghĩa thường chia:

| Test | Thành phần thật | Có thể thay | Bằng chứng |
|---|---|---|---|
| `@WebMvcTest` product response | MVC/controller/Jackson | Service mock | Mapping, validation và response JSON |
| Redis cache normal path IT | CacheManager/Redis thật, service thật | Controller có thể không tham gia | Miss → DB → populate; hit sau đó không query DB |
| Redis outage HTTP IT | HTTP server, service, Redis/PG thật | Không thay cache/repository | Redis lỗi nhưng API fallback DB đúng |
| Cache timeout IT | Redis client thật qua fault proxy | Redis server thật với network fault | Deadline/retry/breaker/fallback |
| Cache recovery IT | Redis/DB thật + proxy | Không thay cache policy | Restore không stale, repopulate/hit |
| Cache invalidation IT | Write service, DB, Redis thật | Provider ngoài không liên quan | DB commit/invalidation và reader freshness |
| Authorization fail-closed IT | Policy/authorization decision path thật | Bên thứ ba có thể stub theo contract | Redis lỗi không mặc nhiên cho phép |

Không phải bài nào cũng cần `@SpringBootTest(RANDOM_PORT)`: kiểm thử cụ thể `@Cacheable` và DB có thể dùng full Spring context không bật web server, nhưng test HTTP public path cần HTTP endpoint thực nếu đó là mục tiêu. **Tên annotation không thay thế bằng chứng ranh giới được kích hoạt.**

## 14. Invalidation, consistency và transaction của database

Redis không tham gia cùng một atomic transaction với PostgreSQL trong kiến trúc Spring Boot thông thường. Một `@Transactional` cho DB không tự làm Redis `DEL`/`SET` rollback theo DB.

### Hai lịch thực thi dễ sai

**A. Evict trước khi DB commit:**

```text
T1: BEGIN
T1: UPDATE products SET display_name='New'
T1: DEL Redis productName::sku
T2: GET Redis key -> miss
T2: SELECT PostgreSQL -> thấy 'Old' vì T1 chưa commit
T2: SET Redis = 'Old'
T1: COMMIT
Sau T1 commit, Redis vẫn có 'Old'
```

Đây là **race repopulation**: dù lệnh `DEL` thành công, một reader có thể tái tạo cache từ DB chưa thấy update. Giữ invalidation sau commit giúp tránh một số lịch này nhưng chưa loại hết các race của cache-aside.

**B. DB commit rồi evict lỗi:**

```text
T1: BEGIN; UPDATE products -> 'New'; COMMIT
T1: DEL cache key -> Redis timeout
T2: GET cache key -> 'Old' nếu Redis phục hồi với key cũ
```

Một response `500` sau eviction lỗi không đồng nghĩa T1 đã rollback. API client retry có thể ghi lại thao tác dù database đã commit, trừ khi mutation idempotent.

### Bằng chứng cần có khi test

| Scenario | Điều cần điều phối | Oracle |
|---|---|---|
| Update DB, evict thành công | Warm cache → update → commit → read | Giá trị mới được trả; không stale sau yêu cầu freshness |
| Invalidation lỗi đúng sau commit | Warm cache → DB commit → Redis evict fault | DB mới đã commit; failure được đo; cache stale bị giới hạn hoặc repair |
| Redis outage kéo dài qua update | Redis down trong lúc DB update | Fallback DB trả giá trị mới khi Redis down |
| Redis recovery sau outage | Redis còn key cũ hoặc bị flush theo kịch bản | Không đọc lại stale trái TTL/version policy |
| Race reader repopulate | Điều phối miss/DB snapshot/commit/SET | Không giữ kết quả cũ vượt consistency contract |

Đối với dữ liệu có yêu cầu freshness mạnh, cách thiết kế có thể là đọc trực tiếp PostgreSQL cho quyết định quan trọng (ví dụ giá giao dịch), dùng version check với nguồn version tin cậy, hoặc chọn một giao thức invalidation bền vững. Không coi TTL dài là biện pháp sửa lỗi consistency.

### Outbox cho invalidation

Một phương án có thể ghi `ProductUpdated` vào outbox **cùng DB transaction**, rồi worker sau commit phát yêu cầu invalidation có retry và idempotency. Lợi ích: nếu Redis down, yêu cầu invalidation vẫn tồn tại bền vững và có thể xử lý lại.

**Giới hạn:** asynchronous outbox vẫn có độ trễ giữa DB commit và cache evict. Nếu API cam kết mọi read sau update thấy ngay giá trị mới, cần thêm cơ chế consistency phù hợp hoặc tạm bypass cache; outbox một mình không chứng minh *read-your-write* tức thời.

## 15. Những thao tác không được fail-open tùy tiện

### Authorization và session revocation

Giả sử API xóa quyền truy cập bằng một revocation set trong Redis. Nếu Redis mất kết nối và code sau:

```java
try {
    return !revokedTokens.contains(tokenId);
} catch (RuntimeException redisFailure) {
    return true; // NGUY HIỂM: không xác minh được vẫn cho phép!
}
```

thì hệ thống có thể cho phép token đã bị thu hồi. Nếu Redis là nguồn duy nhất có thẩm quyền để quyết định revocation, chính sách an toàn có thể là **deny/503** khi không xác minh được, hoặc dùng nguồn thứ hai thật sự đủ tin cậy theo thiết kế.

Test bắt buộc:

1. Dùng token/identity thử nghiệm và policy đã xác nhận.
2. Redis khỏe: token được phép/bị từ chối đúng dữ liệu revocation.
3. Tạo outage **trước khi** thực hiện kiểm tra revocation.
4. Gửi request với token thuộc đường rủi ro; assert **không được thực hiện hành động được bảo vệ** khi trạng thái revocation không thể xác minh.
5. Kiểm tra DB side effect không xuất hiện; không chỉ assert HTTP status.

**Không áp dụng mẫu fail-open product catalog** cho security data nếu chưa có phân tích rủi ro và yêu cầu rõ. Các hệ thống có offline-verifiable credentials hoặc cơ chế revocation khác có thể dùng policy khác, nhưng phải được kiểm thử theo đúng cam kết.

### Rate limiting

Nếu nhiều service instances cùng dùng Redis làm token bucket, chuyển sang **local-only counter** khi Redis down sẽ làm giới hạn tổng thể không còn chính xác. Trong ứng dụng có nguy cơ abuse, cách degrade có thể là giảm hạn mức, fail-closed cho thao tác nhạy cảm hoặc dùng một bộ rate limiter khác đủ tin cậy. Policy cần nêu rõ hành vi với legitimate traffic và client retry.

### Distributed lock/idempotency

Nếu Redis quản lý lock cho một mutation quan trọng, timeout hoặc mất lock **không chứng minh** caller vẫn giữ quyền thực thi. Không cho code tiếp tục thao tác tài chính như thể khóa còn hợp lệ. Cần fencing tokens/DB constraint/transactional invariants theo thiết kế; test phải tạo **hai requests đồng thời** và assert không có double update.

Không dùng Redis cache key làm bảo đảm duy nhất cho idempotency khi một lệnh mutation có tác dụng không thể đảo ngược. Một durable uniqueness constraint hoặc transactional idempotency record có thể cần thiết.

## 16. Cache stampede khi Redis down: tính đúng dưới tải đồng thời

Một request đơn lẻ có thể fallback đúng, nhưng 100 requests cùng bị cache miss/outage có thể đồng loạt query PostgreSQL. Đây là **thundering herd/cache stampede**.

```text
Normal:
  100 HTTP requests -> Redis HIT -> ít DB queries

Redis down:
  100 HTTP requests -> Redis ERROR
                    -> 100 DB queries cùng lúc
                    -> DB pool queue / timeout / database overload
```

### Cơ chế giảm tác động

| Cơ chế | Giúp gì? | Rủi ro/giới hạn |
|---|---|---|
| Bounded Redis timeout | Không giữ mỗi request quá lâu ở cache | Nhiều requests vẫn đổ sang DB |
| DB connection-pool/bulkhead | Giới hạn concurrent DB work | Có thể trả lỗi khi vượt hạn; cần hợp đồng rõ |
| Single-flight theo key trong process | Hợp nhất nhiều loads cùng key | Không tự phối hợp giữa nhiều service instances |
| Short-lived local cache | Giảm DB QPS khi Redis mất | Stale/memory/invalidation cần policy |
| Circuit breaker | Tránh lặp gọi Redis đang lỗi | Không tự chặn DB stampede |
| Jitter TTL và cache warm | Tránh nhiều keys hết hạn cùng lúc | Không bảo đảm không stampede khi outage toàn cụm |
| Graceful load shedding | Bảo vệ nguồn sự thật khi quá tải | Phải chọn ưu tiên request và status rõ |

### Concurrency test có mục tiêu

Một kiểm thử có thể dùng `ExecutorService` với 20 workers, `CountDownLatch` cho tất cả cùng bắt đầu sau khi Redis fault được bật:

```java
int users = 20;
ExecutorService pool = Executors.newFixedThreadPool(users);
CountDownLatch start = new CountDownLatch(1);

try {
    List<Future<ResponseEntity<String>>> futures =
        new ArrayList<>();
    for (int i = 0; i < users; i++) {
        futures.add(pool.submit(() -> {
            if (!start.await(5, TimeUnit.SECONDS)) {
                throw new AssertionError("Start gate timed out");
            }
            return http.getForEntity(
                "/products/{sku}", String.class, sku);
        }));
    }
    start.countDown();

    for (Future<ResponseEntity<String>> result : futures) {
        ResponseEntity<String> response =
            result.get(10, TimeUnit.SECONDS);
        // Assert status + dữ liệu theo chính sách bảo vệ DB.
    }
} finally {
    start.countDown();
    pool.shutdownNow();
}
```

Đây là đoạn test harness, cần imports `java.util.List`, `ArrayList`, `java.util.concurrent.*`, fixture `sku` và HTTP client đã cấu hình. Nó **chưa khẳng định** mọi request phải trả `200` dưới tải: policy có thể cho một tỷ lệ request nhận `503` có kiểm soát để bảo vệ DB. Các assertions thực tế phải kiểm tra QPS/latency/connection pool và business correctness theo SLO.

**Không bắt đầu bằng sleep:** latch tạo điểm xuất phát tương đối đồng thời; đo kết quả và deadline qua `Future.get(timeout)`. Nếu có nhiều instances, single-flight trong một JVM không đủ; cần test phù hợp topology hoặc ghi rõ giới hạn.

## 17. Redis phục hồi: không đồng nghĩa mọi value đều hợp lệ

Sau outage, có ít nhất ba trạng thái có thể xảy ra:

1. Redis process restart làm **mất cache keys**; request đầu tiên gây miss, tải DB và populate lại.
2. Redis/network reconnect nhưng **keys cũ vẫn còn**; stale values có thể tồn tại nếu invalidation trong outage bị bỏ lỡ.
3. Client pool hoặc circuit breaker còn ở trạng thái open/suy giảm dù server đã khỏe; cần thời gian/health probe để phục hồi đúng.

### Oracle cho recovery

| Điều cần kiểm | Vì sao cần |
|---|---|
| Redis command thành công trở lại | Chứng minh connection/proxy thật được phục hồi |
| Request trả dữ liệu đúng version từ DB | Tránh stale key sau outage |
| Cache được repopulate và hit theo policy | Chứng minh cache không bị tắt vĩnh viễn |
| Error rate giảm về mức bình thường | Quan sát phục hồi, không chỉ một request thành công |
| Database traffic giảm khi cache hit quay lại | Tránh phục hồi Redis nhưng mọi request vẫn đi DB |
| Invalidation pending được xử lý hoặc TTL hết | Giới hạn window của stale |

Một test phục hồi nên giữ Redis endpoint ổn định qua fault injection, không dựa vào việc `stop()` rồi `start()` cùng container với mapped port có thể đổi. Hãy thiết kế test class có lifecycle rõ, kiểm soát breaker state và không reuse Spring context đang trỏ tới dependency đã stop.

### Warm-up và chống xung đột với request đang chạy

Nếu khi Redis vừa trở lại mà mọi request cùng repopulate key, có thể tạo write amplification hoặc set stale value theo thứ tự không mong muốn. Dùng phiên bản dữ liệu, invalidation/TTL phù hợp, kiểm soát concurrency và retry theo policy. Test nên điều phối “DB update trong lúc cache outage → recovery → GET” thay vì chỉ ping Redis và kết luận hồi phục hoàn toàn.

## 18. Quan sát và đo fallback: không chỉ nhìn HTTP 200

Một dịch vụ đang fail-open có thể vẫn trả `200` trong khi Redis đã ngừng hoạt động nhiều giờ và PostgreSQL đang quá tải. Vì vậy phải quan sát **tín hiệu hạ tầng và nghiệp vụ**.

| Metric/log | Mục đích |
|---|---|
| `cache_get_errors_total` theo cache name và failure class | Phát hiện Redis GET thất bại |
| `cache_fallback_db_total` | Đếm request đọc DB vì Redis không dùng được |
| `cache_fallback_latency` | Đo chi phí fallback lên latency API |
| `cache_put_failures_total` | Phát hiện dữ liệu không được populate trở lại |
| `cache_invalidation_failures_total` | Cảnh báo rủi ro stale, ưu tiên cao |
| `cache_stale_served_total` và độ tuổi stale | Theo dõi quyết định dùng stale đúng hợp đồng |
| `cache_breaker_state` | Biết breaker OPEN/HALF_OPEN/CLOSED |
| `db_pool_pending_connections` và query latency | Phát hiện thundering herd từ Redis |
| `redis_reconnect_attempts` | Theo dõi health/recovery |
| HTTP 5xx/4xx và latency percentiles | Nhìn tác động mà client cảm nhận |

Tên metrics là **đề xuất đặt tên**, không phải bảo đảm framework tự xuất ra chính xác các metrics đó. Sử dụng Micrometer/observability stack theo version thực tế. Không đưa `sku`, request ID, token hoặc cache key đầy đủ vào metric labels vì cardinality và riêng tư.

### Test có thể assert metric nào?

Một lỗi Redis GET có thể được chứng minh bằng log/metric test probe của `CacheErrorHandler` hoặc Redis fault proxy, trong khi response API + DB oracle chứng minh business fallback. Không nên chỉ assert `cache_fallback_db_total` tăng rồi suy ra dữ liệu trả đúng: counter cũng có thể tăng trong một request thất bại do DB.

Trong CI, lưu correlation ID, fault start/end, trạng thái DB và exception type. Với outage hàng loạt, giới hạn log lặp để không che các sự kiện quan trọng trong hàng nghìn stack traces.

## 19. Ma trận kiểm thử lỗi Redis và phần chưa được chứng minh

Trước khi viết bài test, hãy liệt kê **cái gì phải hoạt động**, **cái gì phải thất bại có kiểm soát**, và **bằng chứng nào phải có**. Tránh một test duy nhất vừa restart Redis, vừa dừng PostgreSQL, vừa gửi Kafka khiến failure khó phân loại.

| ID | Given | Fault/When | Then (oracle chính) | Ranh giới chưa được chứng minh |
|---|---|---|---|---|
| `CACHE-01` | PG và Redis khỏe, key chưa có | GET product lần đầu | HTTP đúng, query DB, Redis key xuất hiện | Outage/recovery |
| `CACHE-02` | Redis đã warm key | GET product lần hai | Trả đúng cache value, DB không bị query lại nếu mục tiêu là hit | Redis mất kết nối |
| `CACHE-03` | PG khỏe, Redis đang down | GET product | DB fallback đúng, deadline bounded | Redis chậm nhưng không down |
| `CACHE-04` | PG khỏe, Redis latency quá timeout | GET product | Bounded fallback, metric timeout | Redis cluster failover |
| `CACHE-05` | Redis miss, PG lỗi | GET product | Lỗi theo hợp đồng, không trả body giả | Cả hai dependency đồng thời lỗi |
| `CACHE-06` | Redis down và PG down | GET product | Fail rõ hoặc stale hợp lệ theo policy | Phục hồi |
| `CACHE-07` | Redis outage lúc DB update | Update rồi read | Không trả dữ liệu stale ngoài giới hạn | Network partition kéo dài |
| `CACHE-08` | DB đã commit, Redis evict fail | Read từ instance khác | Stale được ngăn/hạn chế hoặc phát hiện/repair | Chưa chắc publisher outbox chạy |
| `CACHE-09` | Redis được mở lại | GET nhiều lần | Reconnect, cache populate/hit, không stale | Tải lớn production |
| `CACHE-10` | N requests cùng một key | Redis cut | DB được bảo vệ, response/errors đúng policy | Multi-instance nếu mới test một JVM |
| `CACHE-11` | Có token revoked | Redis không sẵn sàng | Không cho phép hành động bảo vệ nếu revocation không xác minh được | Provider auth khác nếu mock |
| `CACHE-12` | Redis dùng cho limit/idempotency | Redis down, requests đồng thời | Không vượt invariant chống trùng/chống abuse đã định | Hệ thống thanh toán live |

### Mỗi test cần oracle đa lớp

| Lớp | Ví dụ assertion | Vì sao không đủ nếu dùng một mình |
|---|---|---|
| HTTP | `200` + đúng `sku`/`name` hoặc lỗi `503` theo policy | Không chứng minh DB đã được query |
| Redis | Key có trước outage; fault proxy xác nhận lệnh thất bại | Không chứng minh response đúng |
| PostgreSQL | Row dữ liệu gốc còn đúng; query/connection metrics | Không chứng minh UI/API trả đúng |
| Timeout | Request hoàn tất trước deadline test đã xác nhận | Không chứng minh fallback lấy giá trị đúng |
| Consistency | Sau update/recovery không đọc stale ngoài policy | Không chứng minh mọi race chưa được tạo |
| Security | Không có protected side effect khi không thể xác thực | Không chứng minh traffic bình thường được xử lý tốt |
| Monitoring | Counter lỗi/fallback tăng đúng | Không thay thế assertions nghiệp vụ |

**Tránh assertion không phân biệt được lỗi:** test khi Redis down vẫn nhận `200` có thể là vì service dùng một in-memory fake, vì `@Cacheable` không được kích hoạt, vì API đang trả hard-coded JSON, hoặc vì connection fault chưa được áp dụng. Cần xác nhận Redis đã thực sự được sử dụng trước fault và thao tác thật sự fail sau fault.

## 20. Thiết kế test cho Redis và PostgreSQL cùng không sẵn sàng

Trường hợp Redis lẫn database cùng lỗi có thể khác xa bài fallback đơn giản.

```text
Redis GET -> connection refused
PostgreSQL SELECT -> connection timeout
HTTP request deadline -> ??
```

### Những kết quả hợp lệ có thể được yêu cầu

- **Catalog không cho stale:** trả `503 Service Unavailable` hoặc error contract tương đương trước deadline; không trả danh mục giả từ default value.
- **Catalog cho bounded stale:** có thể trả snapshot L1 hợp lệ còn trong max-stale window, kèm metadata/cảnh báo theo contract nếu có.
- **Auth/rate limiting:** chính sách bảo vệ phải được áp dụng; không được fallback sang `allow=true` khi cả nguồn kiểm tra đều lỗi.

Để kiểm thử, cần tạo fault **độc lập** cho mỗi dependency. Nếu `postgres.stop()` trên một test class đang dùng datasource/caching context và sau đó các methods khác còn chạy, chúng sẽ bị ảnh hưởng ngoài ý muốn. Hãy dùng class/containers riêng cho kịch bản, hoặc fault proxies có thể bật/tắt theo từng connection; bảo đảm cleanup và Spring context lifecycle phù hợp.

### Vì sao không nên catch tất cả exceptions rồi trả HTTP 200?

```java
// Anti-pattern: làm mất phân biệt lỗi và bỏ qua consistency.
try {
    return catalogService.getProduct(sku);
} catch (Exception e) {
    return ProductDto.empty(sku); // BUG: có thể biến DB outage thành "thành công"
}
```

Một fallback hợp lệ phải trả **dữ liệu có nguồn, đủ tươi và đúng contract**, hoặc **từ chối** khi điều kiện cần không tồn tại. Exception có thể cần phân loại: cache connection failure, database unavailable, product not found, serialization corrupted, validation error — không gộp tất cả thành một response success.

### Sai lầm không rõ ràng: Redis có hit trong khi DB down

Nếu Redis vẫn hoạt động và chứa một value cũ, API có thể trả `200` dù DB đang down. Điều này có thể được chấp nhận cho public catalog với TTL và consistency đã phê duyệt, nhưng không phải bảo đảm cho mọi trạng thái tài chính, tồn kho hoặc authorization.

Test phải xác nhận **độ tươi/value source** chứ không chỉ xem Redis có hit hay không. Nếu yêu cầu “phải xem trạng thái DB mới nhất” thì cache hit không thể thay thế một read đủ nhất quán theo thiết kế.

## 21. Fixture, isolation và lifecycle trong CI

### Dữ liệu đúng theo từng scenario

Mỗi test nên tạo `sku = "it-" + UUID`, seed sản phẩm riêng trong PostgreSQL và để cache key phụ thuộc vào SKU đó. Nếu cùng Redis instance cho nhiều tests, dùng prefix/cache namespace phân biệt hoặc container riêng theo class. Nếu muốn kiểm tra hai requests cùng key, chúng phải cố ý dùng **chung SKU trong cùng scenario**.

Không dùng `FLUSHALL` khi tests khác đang chia sẻ Redis: có thể xóa data/cache của scenario khác, gây false failures. Với cache key bị trùng giữa các tests, `DEL` một key cụ thể chưa đủ an toàn nếu key đó thuộc test khác; hãy có ownership rõ.

### Thứ tự commit giữa DB và cache

Nếu dữ liệu fixture được insert trong **test-managed transaction chưa commit**, API chạy qua `@SpringBootTest(RANDOM_PORT)` ở server thread thường không thấy row; lúc đó test có thể trả `404` và bị hiểu nhầm là fallback sai.

Lựa chọn:

- Đừng đặt `@Transactional` trên HTTP integration test nếu không cần; seed bằng `JdbcTemplate` đã auto-commit.
- Dùng `@BeforeTransaction` hoặc `TransactionTemplate` để commit fixture trước HTTP.
- Query DB từ kết nối/transaction độc lập sau request để kiểm tra state.
- Không dựa vào rollback của test thread để xóa dữ liệu đã commit qua HTTP server.

### Mapped ports và container network

Với Spring Boot chạy trong JVM test:

```text
spring.data.redis.host = redis.getHost()
spring.data.redis.port = redis.getMappedPort(6379)
spring.datasource.url = postgres.getJdbcUrl()
```

Nếu Spring Boot itself chạy trong Docker network, host và cổng có thể khác: container-to-container dùng network alias và internal port, không mặc định `localhost` trỏ tới Redis container. Testcontainers có thể map cổng khác nhau trong mỗi CI run; không hard-code `6379` trên host để truy cập Redis.

### Spring TestContext cache và container lifecycle

`@Container` static có thể được Testcontainers JUnit extension stop sau class, trong khi Spring TestContext cache giữ application context chứa `RedisConnectionFactory` và JDBC URL tới container cũ. Class sau có thể nhận `Connection refused`.

Giải pháp là thiết kế container lifecycle theo context, dùng container theo suite khi phù hợp, hoặc `@DirtiesContext` có chủ đích. **Đừng dùng `@DirtiesContext` để thay thế cleanup Redis keys/DB rows đã commit** — nó chỉ ảnh hưởng Spring application context.

### Mô phỏng fault mà không phá suite

| Nguy cơ | Cách tránh |
|---|---|
| Một test stop Redis dùng chung | Container/fault proxy riêng cho test class hoặc scenario |
| Test quên gỡ network fault | `try/finally` restore proxy; test timeout cũng phải cleanup |
| Pool chỉ có một connection khi nhiều threads | Cấu hình đủ connections hoặc test degradation policy có chủ đích |
| Fault làm test treo | Timeout ở driver/HTTP/Future/Awaitility và log chẩn đoán |
| Redis recovery test dùng endpoint cũ | Proxy cổng ổn định, context lifecycle rõ |
| Đồng thời chạy `FLUSHDB` hoặc `FLUSHALL` | Không xóa shared cache; namespace hoặc container riêng |
| Kafka/outbox worker dùng Redis/PG cùng namespace | Tách scope hoặc kiểm soát lifecycle chính xác |
| Test phụ thuộc thứ tự methods | Dữ liệu setup riêng; không yêu cầu method trước warm cache |

### CI cần báo cáo điều gì?

Khi test outage fail, ghi **test method, injected fault, Redis endpoint dạng metadata, SQL/HTTP stage, expected/actual response, elapsed time và metrics**. Tránh log credentials hoặc payload cá nhân. Kiểm tra JUnit report có method executed thật; một build thành công với test skipped/0 tests không chứng minh fallback.

## 22. Chẩn đoán sự cố: test fail do hệ thống hay test setup?

| Triệu chứng | Nguyên nhân có thể | Điều cần kiểm tra |
|---|---|---|
| Redis down nhưng API vẫn nhanh như cache hit | Cache AOP không kích hoạt, in-memory manager, fault không áp dụng | CacheManager bean, Redis key trước fault, proxy port |
| Redis down trả 500 dù GET được định nghĩa fail-open | Default CacheErrorHandler ném lỗi, có lệnh Redis ngoài Spring Cache | Handler đăng ký, exception origin, proxy |
| Redis down, API 200 nhưng tên sản phẩm cũ | Local L1 stale, fallback sai nguồn, Redis fault không thật | DB update/commit, actual source và TTL |
| Test stop Redis làm cả suite lỗi | Dùng Redis container/context chung | Lifecycle, @DirtiesContext, test ownership |
| Test local PASS, CI timeout | Network/driver timeout quá dài hoặc DB pool thiếu | Timeouts, pool, fault stage, CI resource |
| Redis hoạt động lại nhưng app vẫn fallback mãi | Breaker OPEN, client reconnect lỗi, endpoint thay đổi | Breaker state, mapped port, connection factory |
| DB quá tải khi Redis down | Herd/cache stampede | DB connections pending, rate/load, single-flight |
| Update DB thành công nhưng GET sau recovery thấy cũ | Invalidation thất bại hoặc race repopulation | Commit ordering, event outbox, Redis key TTL |
| Cache corruption thành HTTP 500 | Serializer/record version không tương thích | Key format/version, error policy, targeted eviction |
| Outage test an ninh vẫn cho phép mutation | Global fail-open áp dụng nhầm vào auth/rate limiter | Security policy, side effects và deny path |
| Test cleanup báo connection refused | Cleanup Redis sau khi đã stop | Không dùng Redis sau stop; container riêng và teardown |
| Test suite chỉ fail khi chạy song song | Key collisions, FLUSHALL, shared fault proxy | Namespace/ownership và sequencing |

### Chẩn đoán theo đường đi của một request

```text
HTTP request
  → Spring Controller có được gọi không?
  → CacheManager có phải RedisCacheManager không?
  → Redis GET đã thực sự được gửi/chặn/thất bại chưa?
  → Error handler có swallow đúng loại lỗi không?
  → Service method gốc có query PostgreSQL không?
  → Product row đã commit và query ra value nào?
  → Redis PUT có bị retry/block trong request path không?
  → Response đúng contract, đúng deadline không?
```

Nếu một stage chưa có bằng chứng, đừng kết luận một stage xa hơn đã được kiểm chứng. Ví dụ exception từ Lettuce không chứng minh DB fallback đã xảy ra; phải có DB oracle hoặc response đủ phân biệt kèm tracing/metrics.

## 23. Bài thực hành hướng dẫn: xây bộ test Redis outage

**Bối cảnh:** Orders platform có endpoint `GET /products/{sku}` đọc product name và public description qua Redis cache-aside; PostgreSQL là nguồn sự thật. Một endpoint khác `POST /payments` dùng Redis cho một bước rate limit và DB có unique idempotency key. Redis có thể down, chậm hoặc phục hồi.

### Bài 1 — Chọn chính sách đúng theo domain

Hãy phân loại các ca:

1. Product name public, DB khỏe, Redis không kết nối được.
2. Price confirmation cho thanh toán, cache chứa giá cũ, DB khỏe.
3. Token revocation check thất bại do Redis timeout.
4. Payment idempotency key chỉ đặt trong Redis và Redis bị mất dữ liệu.
5. DB và Redis đều down, product catalog có stale local value 20 giây và hợp đồng cho phép tối đa 30 giây.

**Đáp án định hướng:**

- (1) Có thể fail-open từ DB.
- (2) Dùng giá từ nguồn có tính nhất quán phù hợp, không lấy cache cũ để quyết định thanh toán.
- (3) Không mặc định allow; deny/fail-closed hoặc xác minh từ nguồn tin cậy khác.
- (4) Redis key không đủ làm bảo đảm durable; cần thiết kế idempotency/unique constraint ở nguồn bền vững.
- (5) Có thể dùng bounded stale **chỉ nếu contract thật sự cho phép** và chứng minh tuổi dữ liệu; không chấp nhận stale khi vượt 30 giây.

### Bài 2 — Viết integration test có thể phân biệt fallback

Yêu cầu:

1. Khởi động Redis và PostgreSQL Testcontainers; HTTP qua `RANDOM_PORT`.
2. Seed SKU riêng, query lần đầu và xác nhận Redis có key.
3. Làm Redis lỗi, update `display_name` của SKU trong PostgreSQL và commit.
4. Gửi lại HTTP GET, assert đúng giá trị DB mới và status theo policy.
5. Ghi nhận metrics/cache fault để chứng minh không phải cache hit.
6. Không reuse Redis container đã stop cho các test khác.

**Đáp án định hướng:** bài `RedisOutageProductHttpIT` ở mục 11 cho khung; bổ sung elapsed-time/metric assertions khi SLO yêu cầu. Không thay `ProductCatalogService` bằng mock vì như vậy sẽ không đi qua Redis/DB thật.

### Bài 3 — Timeout chứ không phải connection refused

Sử dụng Toxiproxy hoặc fault injector tương đương, thêm latency vượt Redis command timeout trong khi PostgreSQL vẫn khỏe.

Hãy mô tả: cấu hình Redis client kết nối proxy, kích hoạt fault trước request, đo elapsed time, xác nhận DB fallback, khôi phục proxy trong `finally` và không để mất namespace. Nếu Redis client tiếp tục chờ retry vượt HTTP deadline, test phải **FAIL** dù cuối cùng trả đúng body.

### Bài 4 — Mất invalidation sau DB commit

Cho cache có `name=Old`, DB update `name=New` đã commit nhưng Redis eviction lỗi:

- Nếu Redis giữ `Old` sau recovery, test có được PASS không?
- Một outbox event có đủ bảo đảm mọi GET ngay sau update đều là `New`?
- Cần thêm gì nếu hợp đồng yêu cầu freshness tức thời?

**Đáp án định hướng:** không PASS nếu giá trị stale vượt contract; outbox có retry giúp repair bền vững nhưng có window trễ; có thể cần bypass cache/version verification hoặc thiết kế consistency mạnh hơn.

### Bài 5 — Tải đồng thời

Gửi 20 requests đọc **cùng SKU** trong lúc Redis không sẵn sàng, dùng latch và timeout hữu hạn. So:

- Số DB queries.
- Thời gian response P95 trong test và tỷ lệ success/error theo policy.
- Connection pool pending và hành vi load shedding.
- Giá trị trả về có đúng từ nguồn sự thật không.

Giải thích vì sao một bài test với **một request** không chứng minh dịch vụ vẫn ổn khi Redis outage trên toàn cụm. Không giả định 20 requests phải chạy song song tuyệt đối chỉ vì executor có 20 threads; cần kiểm soát start gate và tài nguyên thực tế.

### Bài 6 — Redis recovery và stale data

Warm cache giá trị A, update database thành B trong khi Redis network cut, rồi restore proxy. Kiểm tra ngay theo contract, sau thời gian repair/TTL và sau nhiều GET. Nếu application dùng breaker, chứng minh breaker trở lại trạng thái phục vụ Redis thay vì cứ fallback DB mãi.

### Bài 7 — Code review một error handler nguy hiểm

```java
public void handleCacheGetError(RuntimeException e,
                                Cache c, Object key) {
    // Ignore silently.
}
public void handleCacheEvictError(RuntimeException e,
                                  Cache c, Object key) {
    // Ignore silently too.
}
```

Hãy xác định:

- Không có metrics/log khi Redis down.
- Eviction fail có thể để cache stale sau database commit.
- Dùng handler chung không chứng minh auth/rate limiter an toàn.
- Lỗi deserialization/schema không nên mặc nhiên được coi là cache miss vô hại.
- Không có retry/invalidation repair hay TTL theo consistency requirement.

Đề xuất chính sách có **phân biệt operation và business context**, kèm unit tests cho classifier và integration tests trên Redis/PostgreSQL thật.

### Tiêu chí nghiệm thu thực hành

| Nội dung | Bằng chứng cần có |
|---|---|
| Domain policy | Fail-open/fail-closed/stale được giải thích theo invariant |
| Cache path thật | Redis key tồn tại khi khỏe và fault thật sự áp dụng |
| Database path thật | PostgreSQL Testcontainers, query committed source |
| Outage fallback | Body đúng từ DB hoặc error đúng policy khi nguồn không có |
| Bounded latency | Driver và HTTP deadlines có assert/đo |
| Invalidation | DB update và cache freshness đúng contract khi lỗi/restore |
| Recovery | Cache reconnect/repopulate và không dùng stale trái quy tắc |
| Security | Không thực hiện protected side effects khi không đủ điều kiện |
| CI isolation | Dynamic ports, fixture riêng, lifecycle fault cleanup |
| Scope | Ghi rõ ranh giới đã kiểm chứng và còn ngoài scope |

## 24. Redis outage trong luồng HTTP → database → messaging

Trong các ứng dụng tích hợp, cache có thể nằm **ngoài** request HTTP: Kafka consumer hoặc outbox worker dùng Redis để tra cấu hình, chống trùng, rate limit hoặc lưu projection. Khi Redis down, chúng có transaction/acknowledgment riêng, không tự kế thừa transaction của HTTP request.

```mermaid
sequenceDiagram
    participant H as Orders API
    participant DB as PostgreSQL
    participant P as Outbox publisher
    participant K as Kafka
    participant C as Consumer
    participant R as Redis cache
    H->>DB: BEGIN; order + outbox; COMMIT
    DB-->>H: commit success
    H-->>H: Trả HTTP 201
    P->>DB: Load outbox
    P->>K: Publish OrderCreated
    K->>C: Deliver event
    C->>R: GET cached lookup
    R--xC: Redis unavailable
    Note over C,DB: Consumer phải chọn DB fallback, retry, DLQ hoặc fail-closed theo domain
```

### Hai transaction khác nhau

`T-Order` đã commit order/outbox trên PostgreSQL trước khi Kafka consumer bắt đầu xử lý. Nếu Redis lỗi trong consumer, **không thể rollback `T-Order` bằng cách ném exception trong listener**. Consumer có thể mở `T-Consumer` riêng, rollback side effect của lần xử lý và retry theo chính sách.

### Thiết kế đúng theo vai trò cache

- Nếu consumer chỉ cần cache tên sản phẩm public để bổ sung notification, có thể query PostgreSQL và tiếp tục khi Redis lỗi.
- Nếu consumer dùng Redis để xác thực một điều kiện an toàn bắt buộc, không được bỏ qua điều kiện rồi commit side effect nhạy cảm.
- Nếu consumer dùng Redis làm idempotency cache duy nhất, Redis restart có thể xóa dấu vết event cũ; dùng unique constraint/durable inbox nếu hợp đồng đòi chính xác một side effect logic.
- Nếu listener retry vì Redis down, phải biết khi nào Kafka offset được ack, khi nào message chuyển dead-letter và có tạo side effect trùng khi redelivery không.

### Test yêu cầu quan sát điều gì?

1. Event phải được publish **thật** tới Kafka Testcontainers; không chỉ gọi `listener.handle(...)` hoặc verify mock producer.
2. Tạo Redis fault trước giai đoạn consumer cần dữ liệu, kiểm chứng event đi vào đúng listener.
3. Quan sát DB side effect theo `eventId` và trạng thái retry/dead-letter theo policy.
4. Restore Redis và chờ xử lý lại nếu policy có retry; bảo đảm không tạo side effect trùng.
5. Khẳng định bằng chứng **consumer đã hoàn tất** chứ không chỉ có outbox row hoặc HTTP `201`.

Một `@SpringBootTest(RANDOM_PORT)` test API ghi outbox nhưng tắt Kafka worker là hợp lệ khi mục tiêu chỉ là HTTP/DB transaction. Phải ghi rõ **Kafka/consumer chưa được kiểm chứng**; dùng bài riêng để xác nhận event propagation khi cache lỗi.

## 25. Checklist thiết kế và review kiểm thử Redis fallback

- [ ] Đã xác định Redis đang là **cache tăng tốc** hay dependency giữ business/security invariant.
- [ ] Có chính sách fail-open, fail-closed hoặc stale rõ cho từng loại thao tác.
- [ ] Phân biệt cache **MISS** với Redis **ERROR/TIMEOUT**; không coi exception là “product không tồn tại”.
- [ ] Khi cache miss/lỗi, đã xác minh nguồn dữ liệu fallback là PostgreSQL/service có thẩm quyền thật.
- [ ] Không trả default value sai hoặc HTTP success giả khi Redis và nguồn fallback cùng không sẵn sàng.
- [ ] Với dữ liệu nhạy cảm, không bỏ kiểm tra auth, token revocation, rate limit hoặc idempotency khi Redis lỗi.
- [ ] Redis GET/PUT và EVICT/CLEAR có error policy riêng, không nuốt tất cả RuntimeException.
- [ ] Spring Cache proxy, `@EnableCaching` và `RedisCacheManager` thực sự được kích hoạt trong test.
- [ ] Có bằng chứng Redis key được populate trước khi fault; không test outage bằng một cache chưa từng hoạt động.
- [ ] Redis và PostgreSQL là dependencies thật khi claim là integration; không dùng Mockito mock cho ranh giới mục tiêu.
- [ ] Redis fault được tạo ở network/command phù hợp, không nhầm cache miss với connection refused.
- [ ] Redis timeouts, retries, breaker và HTTP deadline được giới hạn, có kiểm chứng khi dependency chậm.
- [ ] Không dùng `Thread.sleep` để suy đoán đã xảy ra latency fault hoặc worker completion.
- [ ] Data fixture đã được commit trước request HTTP/server thread khi cần đọc.
- [ ] ID/keys có namespace riêng; không dùng `FLUSHALL` khi nhiều tests có thể cùng chạy.
- [ ] Sau Redis outage, response được đối chiếu với **giá trị DB hiện tại** để phát hiện stale fallback.
- [ ] Đã kiểm tra failure path khi PostgreSQL cũng down; có error contract chính xác.
- [ ] Có chiến lược TTL, max-stale-age, invalidation hoặc versioning theo yêu cầu freshness.
- [ ] DB update và cache eviction được test ở đúng thứ tự commit, kể cả khi invalidation lỗi.
- [ ] Đã kiểm tra Redis reconnect/repopulate sau restore mà không dựa vào mapped port thay đổi.
- [ ] Có test load/concurrency hoặc cơ sở định lượng cho nguy cơ thundering herd.
- [ ] Database connection pool và fallback admission control đủ khả năng bảo vệ nguồn sự thật.
- [ ] Metrics lỗi Redis, fallback DB, latency, stale, invalidation và breaker được đo phù hợp.
- [ ] Logs/metric labels không làm lộ token, PII hoặc tạo high-cardinality do key/request ID.
- [ ] Spring context cache và Testcontainers Redis/PG lifecycle không reuse endpoint container đã stop.
- [ ] Fault injector được reset trong `finally`; không phá test sau hoặc dùng chung proxy ngoài scope.
- [ ] Không coi `@DirtiesContext` hoặc rollback của JUnit test là cleanup của dữ liệu DB/cache đã commit.
- [ ] Nếu Kafka/outbox thuộc yêu cầu, đã chạy broker/consumer thật và kiểm tra outcome theo event ID.
- [ ] Test report xác nhận methods executed, không phải 0 tests/skipped; có diagnostic khi Redis lỗi.
- [ ] Báo cáo nêu rõ **đã kiểm chứng** và **chưa kiểm chứng**, không lấy một HTTP `200` làm bằng chứng toàn hệ thống chống chịu Redis outage.

## 26. Tổng kết

**Dependency cache không sẵn sàng là một tình huống thiết kế nghiệp vụ, không chỉ là exception ở Redis driver.** Với catalog mà PostgreSQL là nguồn sự thật, một cache `GET` lỗi có thể được xử lý bằng đọc DB rồi trả response hợp lệ, nhưng vẫn cần deadline, monitoring và bảo vệ database khi nhiều requests cùng fallback. Với authorization, rate limiting, idempotency hoặc distributed locks, bỏ qua Redis có thể vi phạm invariant nghiêm trọng; cần fail-closed hoặc một cơ chế thay thế có độ tin cậy tương đương.

Trong Spring Boot, `@Cacheable` và `CacheErrorHandler` giúp tách cache khỏi service logic, nhưng **GET/PUT thất bại không giống invalidation thất bại** và cache không tự commit nguyên tử cùng PostgreSQL. Một integration test tốt phải tạo Redis thật, biết cache đã hoạt động trước lỗi, inject outage/timeout có kiểm soát, quan sát nguồn dữ liệu đã commit và response theo contract, rồi kiểm tra recovery/staleness khi cần. Khi có worker hoặc Kafka, phải thử riêng transaction, retry, idempotency và side effect của consumer.

**Câu hỏi tự kiểm tra:** Khi Redis down, hệ thống còn **quyền** phục vụ request hay không? Nếu có, dữ liệu đến từ đâu, được phép cũ bao lâu và tổng thời gian/DB load được giới hạn thế nào? Sau khi Redis phục hồi, điều gì ngăn key cũ trở thành sự thật mới? Một bộ test đáng tin phải có bằng chứng cụ thể cho các câu hỏi đó.
