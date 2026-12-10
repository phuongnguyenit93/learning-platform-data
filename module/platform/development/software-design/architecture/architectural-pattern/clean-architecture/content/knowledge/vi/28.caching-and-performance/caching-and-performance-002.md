# Đặt cache trong adapter hoặc decorator khi cache là chi tiết kỹ thuật

Cache giảm độ trễ và tải lên database hoặc dịch vụ bên ngoài bằng cách giữ tạm kết quả đã đọc. Trong Clean Architecture, nếu cache chỉ là **cách tối ưu kỹ thuật**, application không nên phải biết dữ liệu đang được lấy từ Redis, bộ nhớ cục bộ hay database. Đặt cache bên trong adapter hoặc bọc output port bằng decorator ở vòng ngoài để use case tiếp tục làm việc với contract ổn định.

Ví dụ use case cần đọc thông tin sản phẩm. Application định nghĩa port `ProductCatalog`. Adapter persistence đọc dữ liệu từ database; decorator `CachedProductCatalog` kiểm tra cache trước, gọi adapter khi cache miss và lưu kết quả. Composition root ghép hai implementation. Use case không chứa nhánh kiểm tra cache hit/miss và domain không phụ thuộc thư viện cache.

Bài thuộc chương **Cache và hiệu năng** của module Clean Architecture. Mục tiêu là xác định khi nào cache là chi tiết kỹ thuật, chọn vị trí đặt cache trong adapter/decorator, thiết kế key và TTL, xử lý invalidation, stale data, cache stampede và lỗi cache, rồi kiểm thử để bảo đảm tối ưu không làm đổi semantics của use case.

## 1. Cache là chi tiết kỹ thuật khi nào?

Một cache là chi tiết kỹ thuật khi nó chỉ thay đổi **cách lấy dữ liệu**, còn kết quả mà use case quan sát được vẫn tuân thủ cùng contract. Ví dụ, đọc thông tin sản phẩm từ Redis hay database đều trả cùng một `ProductSummary` theo chính sách freshness đã xác định.

Cache nên ở adapter/decorator khi:

- Mục tiêu là giảm số lần truy vấn hoặc giảm latency.
- Dữ liệu được lấy từ một nguồn có thẩm quyền khác, cache chỉ giữ bản sao tạm.
- Use case không cần lựa chọn giữa cache hit và cache miss.
- TTL, serialization, eviction và kết nối cache là chi tiết triển khai.
- Có thể thay Redis bằng local cache hoặc tắt cache mà không sửa policy nghiệp vụ.

Cache có thể trở thành một phần của policy nghiệp vụ khi freshness ảnh hưởng trực tiếp đến quyết định. Ví dụ, nghiệp vụ cho phép dùng tỷ giá tối đa 5 phút, hoặc chấp nhận tồn kho trễ tối đa 30 giây. Khi đó giới hạn freshness phải được thể hiện trong contract/use case và kiểm thử, thay vì bị ẩn trong một TTL tùy ý.

**Quy tắc thực dụng:** nếu bỏ cache mà kết quả nghiệp vụ vẫn đúng, cache thường là chi tiết kỹ thuật. Nếu dùng dữ liệu cũ làm thay đổi quyết định mà nghiệp vụ cho phép/không cho phép, freshness là một yêu cầu cần được mô hình hóa rõ.

### 1.1. Vị trí của cache trong kiến trúc

```mermaid
flowchart LR
    UC["Application use case"]
    PORT["ProductCatalog port"]
    DEC["CachedProductCatalog decorator"]
    DBAD["Database adapter"]
    CACHE[("Redis / local cache")]
    DB[("Database")]

    UC --> PORT
    DEC -. "implements port" .-> PORT
    DBAD -. "implements port" .-> PORT
    DEC --> DBAD
    DEC --> CACHE
    DBAD --> DB
```

Use case chỉ phụ thuộc `ProductCatalog`. Decorator và database adapter đều ở vòng ngoài, cùng hiện thực/được dùng qua contract phía trong. Decorator gọi adapter khi cache miss. Cache client, serializer và Redis SDK không được import vào application/domain.

### 1.2. Cache trong adapter hay decorator?

| Vị trí | Dùng khi | Ví dụ |
| --- | --- | --- |
| Bên trong adapter | Cache gắn chặt với giao thức/provider hoặc chỉ phục vụ nội bộ adapter | HTTP adapter dùng ETag/conditional request; SDK cache token |
| Decorator quanh output port | Cache là tối ưu có thể áp dụng độc lập với implementation nguồn dữ liệu | `CachedProductCatalog` bọc JPA adapter |
| Application/domain | Chỉ khi freshness/cache behavior thực sự là policy nghiệp vụ | Use case yêu cầu dữ liệu có `asOf`/freshness rõ ràng |

Không đưa cache vào entity chỉ để entity tự đọc/ghi Redis. Entity sở hữu invariant và hành vi nghiệp vụ; nó không nên biết TTL, cache key hay serializer.

## 2. Bắt đầu từ output port của application

Application định nghĩa điều nó cần đọc, không định nghĩa cách cache hoạt động.

```java
import java.util.Objects;
import java.util.Optional;

public interface ProductCatalog {
    Optional<ProductSummary> findById(
            TenantId tenantId, ProductId productId);
}

public record TenantId(String value) {
    public TenantId {
        Objects.requireNonNull(value);
        if (value.isBlank()) throw new IllegalArgumentException("EMPTY_TENANT");
    }
}

public record ProductId(String value) {
    public ProductId {
        Objects.requireNonNull(value);
        if (value.isBlank()) throw new IllegalArgumentException("EMPTY_PRODUCT_ID");
    }
}

public record ProductSummary(
        ProductId id,
        String name,
        long priceMinorUnits,
        String currency,
        long revision) {}
```

`ProductSummary` là một read model bất biến dành cho use case. Không cache JPA entity, Hibernate proxy hoặc object chứa lazy collection; chúng gắn với persistence context và có thể không serialize an toàn. Adapter persistence chuyển record/entity lưu trữ sang kiểu application trước khi trả về.

Use case không cần biết có cache:

```java
public sealed interface ProductLookupResult {
    record Found(ProductSummary product) implements ProductLookupResult {}
    record NotFound() implements ProductLookupResult {}
}

public final class GetProduct {
    private final ProductCatalog catalog;

    public GetProduct(ProductCatalog catalog) {
        this.catalog = catalog;
    }

    public ProductLookupResult execute(
            TenantId tenantId, ProductId productId) {
        return catalog.findById(tenantId, productId)
                .<ProductLookupResult>map(ProductLookupResult.Found::new)
                .orElseGet(ProductLookupResult.NotFound::new);
    }
}
```

Khi cache được thêm hoặc bỏ, `GetProduct` không đổi. Đây là lợi ích chính của việc giữ cache ở vòng ngoài.

### 2.1. Vì sao key có tenant?

Một sản phẩm có thể có giá, tên hiển thị hoặc quyền xem khác nhau theo tenant. Nếu key chỉ là product ID, cache có thể trả dữ liệu tenant A cho tenant B. Key phải bao gồm mọi yếu tố làm thay đổi representation: tenant, product, locale, price list, currency, quyền truy cập hoặc phiên bản schema tùy contract.

Không đưa dữ liệu nhạy cảm như email, access token hay thông tin cá nhân trực tiếp vào key. Dùng ID opaque hoặc hash có kiểm soát nếu cần.

## 3. Decorator cache-aside cho output port

Cache-aside là mẫu phổ biến: đọc cache trước; nếu miss thì đọc nguồn chính; sau đó lưu kết quả vào cache. Cache không phải nguồn dữ liệu có thẩm quyền.

Để phân biệt cache miss với cache hit có giá trị `Optional.empty()`, cache store cần biểu diễn được cả hai trường hợp:

- `Optional.empty()` từ cache store: không có entry.
- `Optional.of(CacheEntry(Optional.empty()))`: đã cache kết quả not found.
- `Optional.of(CacheEntry(Optional.of(product)))`: đã cache sản phẩm.

Một abstraction nhỏ ở vòng ngoài:

```java
import java.time.Duration;
import java.util.Objects;
import java.util.Optional;

public record CacheEntry<T>(T value) {
    public CacheEntry {
        Objects.requireNonNull(value);
    }
}

public interface CacheStore<T> {
    Optional<CacheEntry<T>> get(String key);
    void put(String key, T value, Duration ttl);
    void evict(String key);
}

public final class CacheUnavailableException extends RuntimeException {
    public CacheUnavailableException(Throwable cause) {
        super("CACHE_UNAVAILABLE", cause);
    }
}
```

`CacheStore` thuộc infrastructure/cache layer; application không import interface này. Implementation có thể dùng Caffeine, Redis hoặc client khác. `CacheUnavailableException` cũng là exception của lớp hạ tầng/decorator, không phải business outcome.

Decorator:

```java
import java.time.Duration;
import java.util.Objects;
import java.util.Optional;

public final class CachedProductCatalog implements ProductCatalog {
    private final ProductCatalog source;
    private final CacheStore<Optional<ProductSummary>> cache;
    private final Duration ttl;

    public CachedProductCatalog(
            ProductCatalog source,
            CacheStore<Optional<ProductSummary>> cache,
            Duration ttl) {
        this.source = Objects.requireNonNull(source);
        this.cache = Objects.requireNonNull(cache);
        this.ttl = Objects.requireNonNull(ttl);
        if (ttl.isNegative() || ttl.isZero()) {
            throw new IllegalArgumentException("TTL_MUST_BE_POSITIVE");
        }
    }

    @Override
    public Optional<ProductSummary> findById(
            TenantId tenantId, ProductId productId) {
        Objects.requireNonNull(tenantId);
        Objects.requireNonNull(productId);

        String key = keyOf(tenantId, productId);

        try {
            var cached = cache.get(key);
            if (cached.isPresent()) {
                return cached.get().value();
            }
        } catch (CacheUnavailableException ex) {
            // Cache là tối ưu: bỏ qua cache và đọc nguồn chính.
            return source.findById(tenantId, productId);
        }

        var result = source.findById(tenantId, productId);

        try {
            cache.put(key, result, ttl);
        } catch (CacheUnavailableException ex) {
            // Không làm hỏng một lần đọc thành công chỉ vì cache lỗi.
            // Production code nên tăng metric/log có kiểm soát.
        }

        return result;
    }

    private String keyOf(TenantId tenantId, ProductId productId) {
        return "catalog:v2:tenant:" + tenantId.value()
                + ":product:" + productId.value();
    }
}
```

Ví dụ chọn **fail-open**: khi cache không khả dụng, đọc từ nguồn chính. Đây là lựa chọn phù hợp nếu database đủ sức chịu tải và cache chỉ là tối ưu. Chỉ bắt exception cache đã phân loại; không bắt `Exception` hoặc `RuntimeException` chung vì có thể nuốt bug trong decorator hay serializer. Trong production, cần metric cho cache unavailable, hit/miss, lỗi decode và latency.

Nếu cache là thành phần bắt buộc để bảo vệ nguồn chính khỏi tải quá lớn, fail-open có thể gây overload database. Khi đó cần bulkhead/rate limit ở nguồn, circuit breaker và degraded mode có chủ đích. Không mặc định rằng fail-open luôn đúng.

### 3.1. Không cache lỗi kỹ thuật như dữ liệu bình thường

Nếu database timeout, decorator không nên ghi một `Optional.empty()` vào cache như thể sản phẩm không tồn tại. Chỉ cache kết quả nghiệp vụ đã xác định rõ. Technical failure phải đi theo error contract của port; không biến thành cache hit giả.

### 3.2. Negative caching

Có thể cache kết quả not found để tránh truy vấn lặp cho một ID không tồn tại. Tuy nhiên, negative cache nên có TTL ngắn hơn cache dữ liệu hợp lệ nếu sản phẩm có thể được tạo mới. Khi tạo sản phẩm, cần evict key not-found hoặc chờ TTL hết hạn theo freshness policy.

Không cache `null` để biểu diễn nhiều ý nghĩa. Dùng `Optional`/typed entry và phân biệt rõ miss với not found.

## 4. Thiết kế cache key và TTL

Cache key xác định hai request có được phép dùng chung một kết quả hay không. Nếu thiếu một chiều của dữ liệu, có thể trả sai hoặc rò dữ liệu.

Ví dụ key cho product summary:

```text
catalog:v2:tenant:<tenant-id>:product:<product-id>
```

Nếu representation phụ thuộc locale và price list:

```text
catalog:v2:tenant:<tenant-id>:locale:<locale>
          :price-list:<price-list-id>:product:<product-id>
```

Các nguyên tắc:

- **Đủ phân biệt:** đưa vào key mọi input làm thay đổi kết quả.
- **Có namespace/version:** `catalog:v2` giúp tách key khi schema/representation đổi.
- **Ổn định:** cùng một request logic tạo cùng một key qua các instance.
- **Không chứa secret/PII:** dùng ID nội bộ hoặc giá trị đã chuẩn hóa.
- **Có giới hạn độ dài và ký tự:** tránh key tùy ý từ input người dùng.
- **Có tenant boundary:** không dùng chung key giữa các tenant nếu dữ liệu khác nhau.

TTL là thời gian tối đa một entry được giữ trước khi hết hạn. Chọn TTL theo tốc độ thay đổi dữ liệu, hậu quả khi dùng dữ liệu cũ, khả năng invalidation và chi phí nguồn chính.

| Loại dữ liệu | Chiến lược thường gặp | Điều cần cân nhắc |
| --- | --- | --- |
| Danh mục/metadata ít thay đổi | TTL dài hơn, invalidation khi cập nhật | Tính đúng của thông tin hiển thị |
| Product detail/giá bán | TTL ngắn hoặc event invalidation | Giá có thể thay đổi giữa lúc xem và checkout |
| Kết quả not found | TTL ngắn | Bản ghi mới có thể vừa được tạo |
| Tồn kho | TTL rất ngắn hoặc không cache ở quyết định cuối | Không bán vượt tồn kho |
| Quyền truy cập/session | Chính sách chuyên biệt, thường không dùng cache chung tùy tiện | Thu hồi quyền và cô lập người dùng |
| Báo giá/tra cứu ngoài | TTL theo hạn sử dụng của dữ liệu | Provider freshness và SLA |

TTL không bảo đảm dữ liệu luôn mới trong suốt thời gian entry còn sống. Nếu yêu cầu nghiệp vụ cần dữ liệu mới hơn TTL, phải đọc nguồn chính hoặc kiểm tra revision/version.

## 5. Invalidation: cập nhật nguồn chính thì làm gì với cache?

Cache-aside dễ triển khai nhưng invalidation là phần khó. Có ba cách phổ biến.

### 5.1. TTL expiration

Không cần phát sự kiện xóa; entry tự hết hạn. Cách này đơn giản, nhưng dữ liệu có thể cũ đến hết TTL. Phù hợp với dữ liệu ít thay đổi hoặc nơi nghiệp vụ chấp nhận bounded staleness.

### 5.2. Evict sau commit

Khi cập nhật sản phẩm, chỉ evict sau khi transaction ghi nguồn chính commit thành công. Nếu evict trước commit, request đọc đồng thời có thể nạp lại dữ liệu cũ trong lúc transaction chưa commit.

Với Spring, một event listener ở tầng ngoài có thể chạy sau commit:

```java
import org.springframework.stereotype.Component;
import org.springframework.transaction.event.TransactionPhase;
import org.springframework.transaction.event.TransactionalEventListener;

public record ProductChanged(TenantId tenantId, ProductId productId) {}

@Component
public final class ProductCacheInvalidator {
    private final CacheStore<Optional<ProductSummary>> cache;

    public ProductCacheInvalidator(
            CacheStore<Optional<ProductSummary>> cache) {
        this.cache = cache;
    }

    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    public void on(ProductChanged event) {
        cache.evict(keyOf(event.tenantId(), event.productId()));
    }

    private String keyOf(TenantId tenantId, ProductId productId) {
        return "catalog:v2:tenant:" + tenantId.value()
                + ":product:" + productId.value();
    }
}
```

Đây là ví dụ gắn với Spring transaction event. `ProductChanged` phải được phát trong transaction cập nhật; listener chỉ xóa cache sau khi commit. Nếu eviction thất bại, metric/alert và TTL là lớp bảo vệ bổ sung. Với hệ thống phân tán, event in-memory không đủ tin cậy để bảo đảm invalidation được giao.

### 5.3. Transactional outbox cho invalidation phân tán

Nếu nhiều service/instance cùng dùng cache hoặc cache invalidation cần được giao bền vững, ghi một event outbox trong cùng transaction với dữ liệu:

```mermaid
flowchart TD
    CMD["Update product use case"]
    TX["Database transaction"]
    ROW["Update product row"]
    OUT["Insert ProductChanged outbox event"]
    PUB["Outbox publisher"]
    CON["Cache invalidation consumer"]
    C[("Distributed cache")]
    CMD --> TX
    TX --> ROW
    TX --> OUT
    OUT --> PUB
    PUB --> CON
    CON --> C
```

Publisher có thể gửi event nhiều lần; consumer phải idempotent. Lưu event ID đã xử lý hoặc thiết kế thao tác evict có thể lặp an toàn. Outbox bảo đảm event được lưu cùng thay đổi nguồn chính; nó không tự làm cho cache update và database commit trở thành một transaction phân tán.

### 5.4. Race giữa đọc và invalidation

Một race có thể xảy ra:

1. Request A cache miss và đọc phiên bản cũ từ database.
2. Request B cập nhật sản phẩm, commit phiên bản mới rồi evict cache.
3. Request A hoàn tất chậm và ghi phiên bản cũ vào cache sau khi eviction đã xảy ra.

Vì vậy, “evict after commit” vẫn chưa loại bỏ mọi stale write. Tùy mức nhất quán, có thể dùng revision/version trong cache entry, generation key, compare-and-set, write-through hoặc fencing. Với dữ liệu quan trọng, đọc lại nguồn chính/kiểm tra version ở thời điểm quyết định cuối. TTL chỉ giới hạn thời gian stale, không loại bỏ race ngay lập tức.

## 6. Cache stampede và tải đồng thời

Khi một key hết hạn, nhiều request cùng cache miss có thể đồng loạt truy vấn database. Hiện tượng này gọi là **cache stampede** hoặc thundering herd.

Biện pháp phù hợp tùy tải:

- **Single-flight/request coalescing:** trong một instance, chỉ một request tải key; các request khác chờ cùng kết quả.
- **Distributed lock:** chỉ dùng khi cần phối hợp nhiều instance và có lease/timeout an toàn; lock không được giữ vô hạn.
- **TTL jitter:** cộng/trừ một khoảng ngẫu nhiên để nhiều key không hết hạn cùng lúc.
- **Refresh ahead:** làm mới entry trước khi hết hạn nếu dữ liệu và tải phù hợp.
- **Stale-while-revalidate:** trả dữ liệu cũ trong một cửa sổ cho phép, đồng thời làm mới nền.
- **Rate limit/bulkhead:** giới hạn tải đi xuống nguồn chính khi cache mất tác dụng.

Không dùng stale-while-revalidate cho dữ liệu mà một quyết định phải dựa trên trạng thái hiện hành, trừ khi nghiệp vụ cho phép rõ độ trễ đó. Distributed lock cũng không thay thế idempotency hoặc transaction correctness.

## 7. Local cache hay distributed cache?

| Loại | Ưu điểm | Giới hạn |
| --- | --- | --- |
| Local/in-memory | Latency thấp, triển khai đơn giản | Mỗi instance có bản sao riêng; invalidation không đồng bộ tự nhiên |
| Distributed (ví dụ Redis) | Nhiều instance chia sẻ entry; TTL và eviction tập trung | Thêm network hop, vận hành, serialization và failure mode |
| Multi-level (local + distributed) | Có thể giảm latency và tải Redis | Invalidation và consistency phức tạp hơn |

Chọn theo dữ liệu, traffic và yêu cầu nhất quán. Không thêm Redis chỉ vì “hệ thống lớn”; local cache có thể đủ cho metadata ít thay đổi. Ngược lại, local cache cho quyền truy cập hoặc dữ liệu tenant-sensitive cần invalidation và key scoping rất cẩn thận.

Với distributed cache, cần xác định TTL/eviction policy, giới hạn memory và kích thước entry, serialization format/schema version, timeout/retry cho cache client, authentication/network isolation, hành vi khi cache unavailable và metrics hit ratio/miss ratio/eviction/latency/error rate.

## 8. Cache failure policy: fail-open hay fail-closed?

Cache có thể timeout, mất kết nối, hết memory hoặc trả entry không deserialize được. Quyết định fallback cần theo semantics:

- **Fail-open:** bỏ qua cache, đọc nguồn chính. Hợp lý khi nguồn chính chịu được tải tăng và cache chỉ tối ưu.
- **Fail-closed:** từ chối request khi cache lỗi. Chỉ hợp lý khi policy/bảo mật yêu cầu không thể tiếp tục an toàn nếu thiếu cache hoặc hệ thống có degraded mode được định nghĩa.
- **Serve stale:** trả entry cũ trong giới hạn được cho phép và có thể quan sát. Chỉ dùng khi nghiệp vụ chấp nhận.

Không nên fail-closed chỉ vì cache được triển khai bằng Redis. Cache thường không phải nguồn dữ liệu có thẩm quyền. Nhưng fail-open trong giờ cao điểm có thể làm database quá tải; phải kết hợp bulkhead, rate limit và circuit breaker cho nguồn chính.

Nếu cache entry corrupt, có thể evict entry đó rồi đọc nguồn chính; ghi metric để điều tra. Không biến lỗi deserialize thành giá trị mặc định hoặc dữ liệu rỗng.

## 9. Composition root ghép decorator

Composition root quyết định có bật cache không và decorator nào được dùng:

```java
import java.time.Duration;
import java.util.Optional;

@Configuration
public class CatalogConfiguration {
    @Bean
    ProductCatalog productCatalog(
            JpaProductCatalogAdapter databaseAdapter,
            CacheStore<Optional<ProductSummary>> cacheStore) {
        return new CachedProductCatalog(
                databaseAdapter,
                cacheStore,
                Duration.ofMinutes(3));
    }
}
```

Khi cần tắt cache ở môi trường test hoặc development, composition root có thể inject trực tiếp `JpaProductCatalogAdapter`. Application không thay đổi. Có thể xếp nhiều decorator nếu mỗi decorator có trách nhiệm rõ, ví dụ metrics/tracing và cache; thứ tự cần được hiểu vì decorator ngoài cùng sẽ quan sát hành vi của decorator bên trong.

Cache decorator không nên được tạo thủ công trong use case. Nó cũng không nên tự đọc environment variable để chọn Redis; configuration và provider selection thuộc bootstrap.

## 10. Kiểm thử cache decorator

Test cần chứng minh cache là tối ưu và không đổi contract của `ProductCatalog`.

### 10.1. Fake cache cho unit test

```java
import java.time.Duration;
import java.util.HashMap;
import java.util.Map;
import java.util.Optional;

final class InMemoryCacheStore<T> implements CacheStore<T> {
    private final Map<String, CacheEntry<T>> values = new HashMap<>();
    private Duration lastTtl;

    @Override
    public Optional<CacheEntry<T>> get(String key) {
        return Optional.ofNullable(values.get(key));
    }

    @Override
    public void put(String key, T value, Duration ttl) {
        values.put(key, new CacheEntry<>(value));
        lastTtl = ttl;
    }

    @Override
    public void evict(String key) {
        values.remove(key);
    }

    Duration lastTtl() {
        return lastTtl;
    }
}
```

Fake trên bỏ qua thời gian hết hạn để unit test hành vi hit/miss; TTL có thể được assert qua `lastTtl()`. TTL thật và eviction policy cần integration test với cache implementation thực tế.

### 10.2. Cache hit không gọi nguồn chính

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.time.Duration;
import java.util.Optional;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;

@Test
void cacheHitSkipsDatabaseAdapter() {
    var tenant = new TenantId("tenant-a");
    var id = new ProductId("product-7");
    var product = new ProductSummary(id, "Keyboard", 2500, "USD", 4);

    var cache = new InMemoryCacheStore<Optional<ProductSummary>>();
    ProductCatalog source = (t, p) -> {
        throw new AssertionError("source should not be called");
    };

    cache.put(
            "catalog:v2:tenant:tenant-a:product:product-7",
            Optional.of(product),
            Duration.ofMinutes(3));

    var cached = new CachedProductCatalog(
            source, cache, Duration.ofMinutes(3));

    assertEquals(Optional.of(product), cached.findById(tenant, id));
}
```

Test xác minh hit trả đúng giá trị và không chạm nguồn chính.

### 10.3. Cache miss đọc nguồn rồi lưu kết quả

```java
@Test
void cacheMissLoadsSourceAndStoresResult() {
    var tenant = new TenantId("tenant-a");
    var id = new ProductId("product-7");
    var product = new ProductSummary(id, "Keyboard", 2500, "USD", 4);
    var cache = new InMemoryCacheStore<Optional<ProductSummary>>();
    var calls = new AtomicInteger();

    ProductCatalog source = (t, p) -> {
        calls.incrementAndGet();
        return Optional.of(product);
    };

    var cached = new CachedProductCatalog(
            source, cache, Duration.ofMinutes(3));

    assertEquals(Optional.of(product), cached.findById(tenant, id));
    assertEquals(Optional.of(product), cached.findById(tenant, id));
    assertEquals(1, calls.get());
    assertEquals(Duration.ofMinutes(3), cache.lastTtl());
}
```

Lần đầu miss nên gọi nguồn và put cache; lần thứ hai hit nên không gọi lại nguồn.

### 10.4. Negative cache và tenant isolation

Thêm test xác minh:

- `Optional.empty()` có thể được cache như một hit âm, không bị nhầm với cache miss.
- Một tenant khác tạo key khác và không nhận dữ liệu tenant hiện tại.
- Locale/price list cũng nằm trong key nếu chúng thay đổi `ProductSummary`.
- Cache miss không bao giờ được map thành `NotFound` nếu nguồn chính ném lỗi kỹ thuật.

### 10.5. Cache unavailable không làm hỏng read khi dùng fail-open

```java
@Test
void unavailableCacheFallsBackToSource() {
    var product = new ProductSummary(
            new ProductId("product-7"), "Keyboard", 2500, "USD", 4);

    CacheStore<Optional<ProductSummary>> unavailable = new CacheStore<>() {
        @Override
        public Optional<CacheEntry<Optional<ProductSummary>>> get(String key) {
            throw new CacheUnavailableException(
                    new RuntimeException("connection refused"));
        }

        @Override
        public void put(
                String key, Optional<ProductSummary> value, Duration ttl) {
            throw new AssertionError("put is not attempted after get fails");
        }

        @Override
        public void evict(String key) {}
    };

    ProductCatalog source = (tenant, id) -> Optional.of(product);
    var cached = new CachedProductCatalog(
            source, unavailable, Duration.ofMinutes(3));

    assertEquals(
            Optional.of(product),
            cached.findById(new TenantId("tenant-a"),
                    new ProductId("product-7")));
}
```

Test này chỉ phù hợp với policy fail-open đã chọn. Nếu hệ thống dùng fail-closed hoặc stale fallback, hãy test đúng policy đó và lý do nghiệp vụ/vận hành.

### 10.6. Integration và concurrency tests

Với cache thực tế, cần kiểm tra TTL hết hạn, serialization/versioning, eviction, timeout, restart và behavior khi Redis unavailable. Với tải đồng thời, kiểm tra nhiều request cùng miss có gây stampede không; invalidation có thể bị race với read đang chạy không; event duplicate có làm sai state không.

## 11. Những dữ liệu không nên cache tùy tiện

Không cache mọi thứ chỉ vì truy vấn chậm. Đánh giá hậu quả của dữ liệu cũ:

- **Số dư và giao dịch tài chính:** không dùng cache stale để quyết định ghi nợ/ghi có.
- **Tồn kho:** có thể cache cho màn hình tham khảo, nhưng bước reserve/checkout phải xác nhận bằng thao tác nguyên tử ở nguồn chính.
- **Authorization/permission:** cache cần TTL/invalidation rõ để thu hồi quyền không bị trễ ngoài giới hạn cho phép.
- **Giá và báo giá:** phải biết thời điểm hiệu lực, currency, price list và expiry.
- **Dữ liệu cá nhân/tenant:** cần key isolation, encryption/retention và quyền xóa phù hợp.
- **Dữ liệu có chi phí tính toán cao nhưng bất biến:** thường là ứng viên tốt nếu key/version ổn định.

Cache không thay thế transaction, locking, optimistic concurrency hay constraint của database. Nó cũng không phải nguồn sự thật cho quyết định cần tính nguyên tử.

## 12. Anti-pattern và cách khắc phục

| Anti-pattern | Hậu quả | Cách sửa |
| --- | --- | --- |
| Use case tự gọi Redis | Application phụ thuộc chi tiết hạ tầng | Bọc output port bằng decorator |
| Entity tự cache/evict | Domain biết TTL và cache client | Giữ cache ở adapter/infrastructure |
| Cache cả JPA entity/proxy | Lazy loading, serialization lỗi, persistence leakage | Cache read model/DTO bất biến |
| Key chỉ gồm product ID | Rò dữ liệu giữa tenant/locale/price list | Đưa đủ chiều representation vào key |
| Cache timeout thành not found | Kết quả nghiệp vụ sai | Giữ technical failure riêng |
| Cache negative vô thời hạn | Bản ghi mới vẫn bị coi là không tồn tại | TTL ngắn và evict khi tạo mới |
| Evict trước commit | Request khác có thể nạp lại dữ liệu cũ | Evict sau commit/outbox |
| Tin evict sau commit loại bỏ mọi race | Read cũ có thể ghi lại sau eviction | Version/generation/fencing hoặc TTL |
| Retry cache lỗi vô hạn | Tăng tải và kéo dài request | Timeout ngắn, giới hạn retry, fallback |
| Serve stale cho quyết định tài chính | Giao dịch dựa trên dữ liệu không còn đúng | Xác nhận nguồn chính trong command path |
| Không đo hit ratio/latency | Không biết cache có lợi hay đang gây tải | Metrics, tracing và load test |

## 13. Quy trình đưa cache vào một output port

1. Xác định query và nguồn dữ liệu có thẩm quyền.
2. Định nghĩa output port bằng kiểu application-owned, không có cache/vendor type.
3. Xác định representation bất biến cần cache; không lưu ORM entity/proxy.
4. Thiết kế key đủ tenant, locale, currency, permission và version khi các yếu tố đó ảnh hưởng kết quả.
5. Chọn TTL/negative TTL theo freshness requirement.
6. Implement cache-aside decorator hoặc cache nội bộ adapter.
7. Chọn fail-open, fail-closed hay stale fallback; chỉ bắt lỗi cache đã phân loại.
8. Thiết kế invalidation sau commit; dùng outbox khi cần phân phối bền vững.
9. Đánh giá stampede, race, memory bound và tải nguồn chính.
10. Ghép decorator ở composition root; có thể tắt/thay cache mà không sửa use case.
11. Test hit/miss, negative result, tenant isolation, TTL, cache outage và invalidation.
12. Đo hit ratio, latency, eviction, stale serving và database load trước/sau khi bật cache.

## 14. Bài tập thực hành

**Bài tập A — Chọn vị trí:** Một use case đọc thông tin sản phẩm qua `ProductCatalog`. Hãy vẽ dependency graph khi dùng decorator cache và giải thích vì sao application không cần import Redis client.

**Bài tập B — Thiết kế key:** Product summary thay đổi theo tenant, locale và price list. Viết cache key và giải thích rủi ro nếu thiếu một thành phần.

**Bài tập C — Negative cache:** Một mã sản phẩm chưa tồn tại nhưng có thể được tạo sau đó. Chọn negative TTL, cách evict khi tạo mới và test phân biệt cache miss với cached not found.

**Bài tập D — Invalidation:** Phân tích race giữa một request đọc cũ và một request cập nhật/evict. Đề xuất versioned key, generation hoặc outbox phù hợp với yêu cầu nhất quán.

**Bài tập E — Failure policy:** Redis timeout trong khi database còn khỏe. Chọn fail-open hay fail-closed, nêu tác động tải lên database và cơ chế bảo vệ cần bổ sung.

**Bài tập F — Cache stampede:** Một key phổ biến hết hạn cùng lúc trên nhiều instance. Thiết kế single-flight, TTL jitter hoặc refresh-ahead; nêu giới hạn của distributed lock.

**Bài tập G — Kiểm thử:** Viết unit test chứng minh cache hit không gọi adapter, miss gọi adapter một lần, cache unavailable tuân thủ fail-open và tenant khác không dùng chung entry.

### Câu hỏi tự kiểm tra

1. Khi nào cache là chi tiết kỹ thuật và khi nào freshness là policy nghiệp vụ?
2. Vì sao cache thường nằm trong adapter hoặc decorator ở vòng ngoài?
3. Cache decorator phụ thuộc interface nào và được ghép ở đâu?
4. Vì sao cache miss khác với kết quả not found?
5. Những yếu tố nào phải có trong cache key?
6. TTL bảo đảm điều gì và không bảo đảm điều gì?
7. Vì sao evict phải diễn ra sau commit?
8. Race nào vẫn có thể xảy ra sau khi evict sau commit?
9. Khi nào dùng transactional outbox cho invalidation?
10. Cache stampede là gì và có thể giảm bằng cách nào?
11. Fail-open có rủi ro gì với nguồn chính?
12. Vì sao không nên cache JPA entity/proxy?
13. Dữ liệu nào cần xác nhận lại từ nguồn chính trước khi ghi?
14. Những test nào chứng minh cache không làm thay đổi contract của use case?
15. Metrics nào giúp biết cache thực sự cải thiện hiệu năng?

## 15. Kết luận

**Đặt cache trong adapter hoặc decorator khi cache là chi tiết kỹ thuật** giúp application tiếp tục phụ thuộc vào output port ổn định, còn TTL, key, serialization, eviction và cache client nằm ở vòng ngoài. Decorator cache-aside có thể kiểm tra cache, gọi adapter nguồn chính khi miss và lưu kết quả mà không thay đổi use case.

Thiết kế cần chú ý key isolation, negative caching, invalidation sau commit, race với request đọc đồng thời, stampede và policy khi cache unavailable. Với dữ liệu ảnh hưởng quyết định tài chính, tồn kho hoặc quyền truy cập, cache không thay thế xác nhận ở nguồn chính. Composition root quyết định bật/tắt decorator; unit và integration tests chứng minh hit/miss, freshness và failure policy vẫn tuân thủ contract.
