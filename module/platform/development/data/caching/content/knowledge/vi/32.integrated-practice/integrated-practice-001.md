# Xây cache có giới hạn cho danh mục tham chiếu

## Mục tiêu thực hành

Bài thực hành này xây dựng một cache có giới hạn cho **danh mục tham chiếu** (*reference catalog*) — dữ liệu được đọc thường xuyên, ít thay đổi, có cấu trúc tương đối ổn định và được nhiều request sử dụng lại. Ví dụ gồm danh sách quốc gia, tỉnh/thành, loại sản phẩm, phương thức giao hàng, đơn vị tiền tệ hoặc mã trạng thái nghiệp vụ.

Mục tiêu của module **DATA_CACHING** là giảm độ trễ và tải nguồn dữ liệu mà vẫn kiểm soát tính đúng đắn, độ mới và dung lượng. Vì vậy bài thực hành không chỉ tạo một `Map` để giữ dữ liệu. Chúng ta sẽ thiết kế **key đúng, TTL có hợp đồng, giới hạn bộ nhớ, eviction, cache miss có kiểm soát, invalidation và quan sát vận hành**, sau đó kết hợp Caffeine, Redis và Spring Cache ở những vị trí phù hợp.

Sau bài này, bạn có thể:

- Xác định dữ liệu nào phù hợp với reference cache và dữ liệu nào không.
- Viết cache key chuẩn hóa theo locale và generation/version của danh mục.
- Giới hạn Caffeine bằng `maximumSize` hoặc `maximumWeight` và giải thích trade-off.
- Chọn TTL theo freshness SLA, thêm jitter và giữ hard deadline qua nhiều tầng.
- Kết hợp Caffeine L1 với Redis L2 mà không reset tuổi dữ liệu.
- Coalesce các cache miss cùng key và bảo vệ nguồn bằng timeout/bulkhead.
- Invalidate theo event sau commit, xử lý duplicate/out-of-order event và stale loader.
- Thiết kế fallback khi Redis hoặc nguồn dữ liệu lỗi.
- Kiểm thử hit/miss, capacity, expiry, concurrency, invalidation và failure paths.
- Đo valid HIT, source loads, memory, eviction, p95/p99 và invalidation lag.

## 1. Bài toán và phạm vi

Một ứng dụng bán hàng có endpoint:

```http
GET /api/reference/catalog?locale=vi-VN
```

Endpoint trả danh sách danh mục tham chiếu để client dựng form và bộ lọc. Mỗi request có thể đọc vài trăm mục. Dữ liệu được cập nhật bởi một trang quản trị; sau khi admin thay đổi, ứng dụng cần hiển thị phiên bản mới trong một khoảng thời gian đã thống nhất.

Hiện trạng chưa có cache:

- Mỗi request đọc cùng một bảng hoặc gọi cùng một reference service.
- Phần lớn request nhận cùng một payload.
- Database/service nguồn tốn CPU, connection và network cho dữ liệu ít thay đổi.
- p95 tăng khi traffic tăng, dù dữ liệu không cần truy vấn lại mỗi lần.

### 1.1. Yêu cầu nghiệp vụ giả định

Các con số dưới đây là **đề bài để thực hành**, không phải cấu hình production bắt buộc:

| Yêu cầu | Giá trị giả định |
| --- | --- |
| Catalog | 5.000–20.000 entries theo locale |
| Locales | vi-VN, en-US, ja-JP |
| Read traffic | 2.000 requests/s ở peak |
| Write traffic | vài lần cập nhật mỗi giờ |
| Freshness | cập nhật thường thấy trong tối đa 60 giây |
| L1 | Caffeine trong từng JVM |
| L2 | Redis dùng chung giữa các pods |
| L1 TTL | tối đa 5 phút |
| L2 TTL | tối đa 30 phút, vẫn bị giới hạn bởi source deadline |
| Local capacity | khoảng 32 MiB payload-weight mỗi pod |
| L2 capacity | quota dành riêng cho reference cache |
| Availability | có thể phục vụ stale có giới hạn nếu nguồn tạm lỗi |
| Security | catalog public; nếu có tenant-specific catalog phải đưa verified tenant vào key |

**Điểm quan trọng:** freshness SLA 60 giây là hard business constraint. L1 TTL 5 phút không được phép khiến một snapshot vượt hard deadline 60 giây. TTL backend chỉ là một trong các giới hạn.

### 1.2. Ngoài phạm vi cache này

Không đưa chung vào cache reference catalog:

- Giá checkout cần được xác nhận tại thời điểm giao dịch.
- Tồn kho/reservation có thay đổi theo từng giao dịch.
- Quyết định authorization/permission có yêu cầu revoke tức thì.
- Dữ liệu cá nhân hóa theo user nếu key chưa mô tả đầy đủ visibility.
- Kết quả truy vấn tự do với cardinality rất cao và hầu như không có reuse.

Có thể có cache riêng cho các nhóm đó, nhưng chúng cần freshness, key và consistency contract khác.

## 2. Hợp đồng dữ liệu trước khi viết code

Định nghĩa cache entry:

```text
Logical data:
  Catalog(locale, entries)

Identity:
  locale + catalogGeneration

Value metadata:
  schemaVersion
  sourceVersion
  generatedAt
  validUntil
  immutable payload

Freshness:
  hard validUntil <= source/business deadline

Capacity:
  L1 maximumWeight
  L2 TTL + Redis maxmemory/quota

Invalidation:
  CatalogChanged(locale, generation)

Failure:
  cache error != cache miss
  source error != NOT_FOUND
```

### 2.1. Locale là một phần của identity

Không thể dùng một key `catalog` cho mọi locale nếu payload thay đổi theo ngôn ngữ. Key cần chuẩn hóa locale, ví dụ `vi-VN`, `en-US`. Việc chuẩn hóa phải theo contract của API; không tự lowercase cả chuỗi nếu BCP 47 semantics hoặc source ID yêu cầu giữ canonical casing.

### 2.2. Generation là phiên bản của danh mục

Mỗi lần admin publish catalog mới, nguồn authoritative tăng `generation`. Cache key có generation giúp request mới không đọc entry cũ:

```text
reference:catalog:k1:vi-VN:g104
reference:catalog:k1:vi-VN:g105
```

Entry generation 104 có thể còn vật lý trong Redis đến TTL, nhưng request đã biết generation 105 sẽ không truy cập nó. Cần bounded TTL để dọn entry cũ; không tăng generation từ client input.

### 2.3. Catalog public và catalog theo tenant

Nếu danh mục thật sự giống nhau cho mọi tenant, key có thể chỉ gồm locale + generation. Nếu một tenant có custom entries, verified tenant phải là một phần identity:

```text
reference:catalog:k1:tenant:t1:vi-VN:g105
```

Tenant phải được lấy từ authorization/context đã xác minh. Không dùng raw `X-Tenant-Id` do client tự gửi làm bằng chứng truy cập.

## 3. Kiến trúc end-to-end

```mermaid
flowchart TD
    A[HTTP request] --> B[Validate locale and access scope]
    B --> C[Read authoritative catalog generation]
    C --> D{Caffeine L1 hit and valid?}
    D -->|Yes| E[Return immutable catalog]
    D -->|No| F{Redis L2 hit and valid?}
    F -->|Yes| G[Promote with remaining hard TTL]
    G --> E
    F -->|No| H[Single-flight source load]
    H --> I[Validate schema, generation, validUntil]
    I --> J[Publish to Redis with bounded TTL]
    J --> K[Populate Caffeine with bounded TTL]
    K --> E
    I -->|Source/cache failure| L[Bounded stale fallback or controlled error]
    L --> E
    M[Admin commits catalog update] --> N[Transactional outbox event]
    N --> O[Advance generation / invalidate affected L1]
    O --> C
```

### 3.1. Luồng đọc

1. Validate request và locale.
2. Xác định generation hiện hành từ nguồn version/registry tin cậy.
3. Tạo key immutable từ locale + generation (+ tenant nếu cần).
4. Tra Caffeine L1.
5. Nếu L1 miss, tra Redis L2.
6. Nếu L2 hit, validate schema, identity, sourceVersion và hard deadline.
7. Promote vào L1 với **remaining TTL**, không cấp lại toàn bộ TTL.
8. Nếu cả hai miss, chỉ một loader cho cùng key gọi source trong mỗi cache instance; giới hạn tải nguồn.
9. Validate snapshot trước khi publish.
10. Ghi L2/L1 với TTL không vượt deadline; trả immutable result.

### 3.2. Luồng cập nhật

1. Admin ghi thay đổi vào database trong transaction.
2. Transaction tăng generation và ghi outbox event cùng transaction.
3. Sau commit, event consumer cập nhật generation registry/invalidate local L1.
4. Request tiếp theo dùng generation mới.
5. Consumers xử lý event idempotent và không hạ generation nếu event đến sai thứ tự.
6. TTL của generation cũ làm cleanup cuối cùng nếu một pod bỏ lỡ invalidation.

**Redis Pub/Sub đơn thuần không phải durable event log.** Nếu bỏ lỡ event có thể vi phạm freshness SLA, cần outbox/durable broker/reconciliation hoặc authoritative generation check.
## 4. Thiết kế key và value

### 4.1. Typed key

```java
public record ReferenceCatalogKey(
        String tenantId,
        String locale,
        long generation) {

    public ReferenceCatalogKey {
        if (tenantId == null || tenantId.isBlank()) {
            throw new IllegalArgumentException("tenantId");
        }
        if (locale == null || locale.isBlank()) {
            throw new IllegalArgumentException("locale");
        }
        if (generation < 0) {
            throw new IllegalArgumentException("generation");
        }
    }
}
```

Nếu catalog public toàn hệ thống, có thể dùng sentinel scope được định nghĩa rõ thay cho tenant; không để client tự chọn sentinel. Một record immutable phù hợp làm key Caffeine; list/map lồng bên trong value cũng cần defensive copy.

### 4.2. Canonical locale

```java
import java.util.Locale;
import java.util.Set;

public final class LocalePolicy {
    private static final Set<String> SUPPORTED =
            Set.of("vi-VN", "en-US", "ja-JP");

    public String canonicalize(String raw) {
        if (raw == null || raw.isBlank()) {
            throw new IllegalArgumentException("locale required");
        }

        Locale parsed = Locale.forLanguageTag(raw.trim());
        String canonical = parsed.toLanguageTag();

        if (!SUPPORTED.contains(canonical)) {
            throw new IllegalArgumentException("unsupported locale");
        }
        return canonical;
    }
}
```

Ví dụ chỉ hỗ trợ ba locale trong đề bài. Hệ thống thực cần xác định rõ fallback locale (nếu có), không âm thầm biến locale lạ thành `vi-VN` vì điều đó có thể trả sai representation.

### 4.3. Immutable catalog value

```java
import java.util.List;

public record ReferenceItem(
        String code,
        String label,
        int displayOrder,
        boolean active) {}

public record ReferenceCatalog(
        int schemaVersion,
        String tenantId,
        String locale,
        long generation,
        long generatedAtEpochMillis,
        long validUntilEpochMillis,
        List<ReferenceItem> items) {

    public ReferenceCatalog {
        items = List.copyOf(items);
    }

    public long estimatedBytes() {
        long total = 256;
        for (ReferenceItem item : items) {
            total += 96L
                    + 2L * item.code().length()
                    + 2L * item.label().length();
        }
        return total;
    }
}
```

`estimatedBytes()` là **ước lượng payload weight**, không phải chính xác số byte heap của JVM. Object headers, references, map/list backing arrays, alignment và shared strings tạo overhead. Hệ thống cần calibrate bằng heap profiling và dùng safety factor.

### 4.4. Không đưa object mutable vào cache

Nếu caller có thể sửa list sau khi nhận, request sau có thể thấy dữ liệu bị thay đổi mà không có source update. Dùng `List.copyOf`, immutable map/DTO và không trả entity ORM còn gắn persistence context. Cache nên chứa **read model bất biến**, không chứa live mutable domain entity.

## 5. Thiết kế capacity: giới hạn rõ ràng ở từng tầng

Cache “có TTL” vẫn có thể tăng memory lớn nếu key cardinality cao và traffic tạo nhiều keys trước khi chúng expire. Phải có giới hạn capacity độc lập với TTL.

### 5.1. L1 Caffeine per pod

Caffeine hỗ trợ:

- `maximumSize`: giới hạn số entries.
- `maximumWeight` + `weigher`: giới hạn tổng weight ước lượng.
- Expiration theo write/access hoặc per-entry expiry.
- Admission/eviction policy thích hợp cho workload.
- Statistics và removal listener.

Với catalog payload có size khác nhau theo locale/tenant, `maximumWeight` thường dễ diễn đạt budget hơn `maximumSize`.

### 5.2. L2 Redis

Redis cần giới hạn:

- TTL cho mỗi key.
- `maxmemory`/quota và eviction policy.
- Số namespaces/generations cùng tồn tại.
- Payload max size và key cardinality.
- ACL/credential và network budget.
- Dung lượng replicas, persistence buffers và fragmentation.

Nếu Redis đang dùng chung sessions, rate limits hoặc control state, không tùy tiện thay `maxmemory-policy` cho toàn instance. Cache-only workload có thể phù hợp một Redis instance/cluster riêng với eviction policy đã review; logical DB number không tạo memory isolation.

### 5.3. Sizing ví dụ

Giả sử mỗi pod có:

```text
20.000 catalog variants (locales + tenants + generations)
Average estimated payload = 1.2 KiB
Payload estimate = 20.000 × 1.2 KiB ≈ 23.4 MiB
Budget for cache weight = 32 MiB
```

Đây mới là payload estimate. Đặt budget 32 MiB không có nghĩa heap chỉ tăng 32 MiB. Cần:

- Đo heap retained size thực tế.
- Để headroom cho object overhead và concurrent loads.
- Giới hạn số tenant/locale/generation thực tế.
- Xem pod count tăng có nhân bản L1 memory thế nào.
- Load test với payload lớn nhất, không chỉ average.

### 5.4. Giới hạn từng entry

Một catalog bất thường 20 MiB có thể chiếm phần lớn L1. Đặt `maxEntryWeight` và reject/không cache entry quá lớn. Có thể trả response từ source nếu payload vẫn hợp lệ nhưng không giữ trong cache, hoặc phân trang/chia shard catalog.

## 6. Caffeine L1: cấu hình bounded cache

Ví dụ dùng `maximumWeight`, weigher, expire-after-write và statistics:

```java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;

public final class LocalReferenceCache {
    private final Cache<ReferenceCatalogKey, ReferenceCatalog> cache;

    public LocalReferenceCache() {
        this.cache = Caffeine
                .<ReferenceCatalogKey, ReferenceCatalog>newBuilder()
                .maximumWeight(32L * 1024 * 1024)
                .weigher((key, value) ->
                        (int) Math.min(
                                Integer.MAX_VALUE,
                                Math.max(1, value.estimatedBytes())))
                .expireAfterWrite(Duration.ofMinutes(5))
                .recordStats()
                .build();
    }

    public ReferenceCatalog getIfPresent(ReferenceCatalogKey key) {
        return cache.getIfPresent(key);
    }

    public void put(
            ReferenceCatalogKey key,
            ReferenceCatalog value) {
        cache.put(key, value);
    }

    public void invalidate(ReferenceCatalogKey key) {
        cache.invalidate(key);
    }

    public void invalidateAll() {
        cache.invalidateAll();
    }

    public long estimatedEntryCount() {
        return cache.estimatedSize();
    }

    public long evictionCount() {
        return cache.stats().evictionCount();
    }
}
```

### 6.1. Vì sao không dùng `maximumSize` cho mọi cache?

Nếu mọi catalog có size gần nhau, `maximumSize` đơn giản và dễ hiểu. Nếu tenant A có 100 items còn tenant B có 20.000 items, một entry không có cùng cost. `maximumWeight` giúp budget theo ước lượng payload.

### 6.2. Weigher phải rẻ và ổn định

- Không gọi Redis/database trong weigher.
- Không serialize toàn payload mỗi lần weigh nếu có thể tính estimate một lần.
- Không trả weight âm/zero khi provider không cho phép.
- Không mutate value sau khi cache.
- Cập nhật policy nếu cách tính weight thay đổi; capacity metrics có thể đổi semantics.

### 6.3. TTL 5 phút ở ví dụ chỉ là L1 upper bound

Giả sử source `validUntil` còn 20 giây thì L1 chỉ được giữ tối đa 20 giây, không phải 5 phút. Phần promotion và per-entry deadline sẽ được nối ở phần sau.
## 7. L1 read path và single-flight loader

Một cache miss không nên tạo một source request cho từng caller nếu các requests đang hỏi cùng một key. Caffeine hỗ trợ `Cache.get(key, mappingFunction)` để coalesce việc load cùng key trong một cache instance theo semantics của provider.

### 7.1. Repository và generation provider

```java
public interface ReferenceCatalogRepository {
    ReferenceCatalog load(
            String tenantId, String locale, long generation);
}

public interface CatalogGenerationProvider {
    long currentGeneration(String tenantId, String locale);
}
```

`CatalogGenerationProvider` phải lấy generation từ nguồn có authority (hoặc local snapshot được cập nhật bằng durable event/reconciliation). Không dùng generation do query parameter/client gửi. Nếu local generation có thể bỏ lỡ event vô thời hạn, generation key không đủ bảo đảm freshness.

### 7.2. Kiểm tra generation trước và sau cache lookup

```java
import java.time.Clock;

public final class ReferenceCatalogReader {
    private final LocalReferenceCache local;
    private final CatalogGenerationProvider generations;
    private final ReferenceCatalogRepository repository;
    private final Clock clock;

    public ReferenceCatalogReader(
            LocalReferenceCache local,
            CatalogGenerationProvider generations,
            ReferenceCatalogRepository repository,
            Clock clock) {
        this.local = local;
        this.generations = generations;
        this.repository = repository;
        this.clock = clock;
    }

    public ReferenceCatalog get(
            String verifiedTenant, String canonicalLocale) {
        for (int attempt = 0; attempt < 2; attempt++) {
            long generation = generations.currentGeneration(
                    verifiedTenant, canonicalLocale);

            ReferenceCatalogKey key = new ReferenceCatalogKey(
                    verifiedTenant, canonicalLocale, generation);

            ReferenceCatalog value = local.getOrLoad(
                    key,
                    k -> repository.load(
                            k.tenantId(), k.locale(), k.generation()));

            boolean sameGeneration =
                    generations.currentGeneration(
                            verifiedTenant, canonicalLocale) == generation;

            boolean valid =
                    value.generation() == generation
                    && clock.millis() < value.validUntilEpochMillis();

            if (sameGeneration && valid) {
                return value;
            }

            local.invalidate(key);
        }

        throw new IllegalStateException(
                "Catalog changed during read; retry request");
    }
}
```

Đây là flow minh họa; `LocalReferenceCache.getOrLoad` bọc Caffeine `cache.get`. Retry có giới hạn để không loop vô hạn khi catalog thay đổi liên tục. Source loader phải trả đúng generation được yêu cầu hoặc fail; không tự lấy bất kỳ snapshot mới/cũ nào rồi gắn nhãn generation tùy ý.

### 7.3. Caffeine wrapper với loader

Đây là **phiên bản đầy đủ thay cho class wrapper minh họa ở mục 6**, vì reader cần thêm phương thức `getOrLoad`. Khi ghép thành project, chỉ giữ một định nghĩa `LocalReferenceCache`; có thể merge các methods statistics/invalidate từ ví dụ trước vào class này. Không khai báo hai class cùng tên trong một package.

```java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;
import java.util.function.Function;

public final class LocalReferenceCache {
    private final Cache<ReferenceCatalogKey, ReferenceCatalog> cache =
            Caffeine.<ReferenceCatalogKey, ReferenceCatalog>newBuilder()
                    .maximumWeight(32L * 1024 * 1024)
                    .weigher((key, value) ->
                            (int) Math.min(
                                    Integer.MAX_VALUE,
                                    Math.max(1, value.estimatedBytes())))
                    .expireAfterWrite(Duration.ofMinutes(5))
                    .recordStats()
                    .build();

    public ReferenceCatalog getOrLoad(
            ReferenceCatalogKey key,
            Function<ReferenceCatalogKey, ReferenceCatalog> loader) {
        return cache.get(key, loader);
    }

    public ReferenceCatalog getIfPresent(ReferenceCatalogKey key) {
        return cache.getIfPresent(key);
    }

    public void invalidate(ReferenceCatalogKey key) {
        cache.invalidate(key);
    }
}
```

Để ví dụ dễ đọc, wrapper dùng `expireAfterWrite(5m)` làm **memory retention upper bound**. Reader vẫn kiểm tra `validUntil` và generation trước khi trả; nếu hard deadline ngắn hơn 5 phút, entry bị reject/invalidate khi được đọc. Production có thể dùng per-entry `Expiry` để giải phóng memory sát hard deadline hơn.

### 7.4. Không đặt slow network work trong weigher hoặc expiry callback

Caffeine loader được phép gọi source theo loader contract, nhưng cần timeout/bulkhead. Weigher và expiry callbacks phải rất nhẹ, deterministic; không gọi Redis hoặc database bên trong.

## 8. Redis L2: serialize có version và TTL bounded

L2 giúp các pods dùng chung snapshot, giảm số lần gọi database khi L1 lạnh. Redis value cần schema version, locale/tenant/generation, source version và hard deadline để reader có thể validate.

### 8.1. Redis key

```text
reference:catalog:k1:public:vi-VN:g105
reference:catalog:k1:tenant:t1:vi-VN:g105
```

Prefix gồm environment/service nếu Redis được dùng chung. Không dùng raw URL hay serialized Java object làm key. Nếu thành phần key có ký tự delimiter tự do, dùng canonical encoding/length-prefix hoặc digest sau canonicalization.

### 8.2. Codec và store interface

```java
import java.time.Duration;
import java.util.Optional;

public interface ReferenceCatalogCodec {
    String encode(ReferenceCatalog value);
    ReferenceCatalog decode(String raw);
}

public interface ReferenceCatalogStore {
    Optional<ReferenceCatalog> get(ReferenceCatalogKey key);
    void put(
            ReferenceCatalogKey key,
            ReferenceCatalog value,
            Duration ttl);
    void invalidate(ReferenceCatalogKey key);
}
```

Contract quan trọng: `Optional.empty()` chỉ biểu thị **key không tồn tại**. Timeout, connection error và decode failure phải được báo thành error/typed outcome, không chuyển thành empty rồi gọi source không giới hạn.

### 8.3. Redis implementation skeleton

```java
import java.time.Clock;
import java.time.Duration;
import java.util.Optional;
import org.springframework.data.redis.core.StringRedisTemplate;

public final class RedisReferenceCatalogStore
        implements ReferenceCatalogStore {

    private final StringRedisTemplate redis;
    private final ReferenceCatalogCodec codec;
    private final Clock clock;

    public RedisReferenceCatalogStore(
            StringRedisTemplate redis,
            ReferenceCatalogCodec codec,
            Clock clock) {
        this.redis = redis;
        this.codec = codec;
        this.clock = clock;
    }

    @Override
    public Optional<ReferenceCatalog> get(
            ReferenceCatalogKey key) {
        String raw = redis.opsForValue().get(redisKey(key));
        if (raw == null) {
            return Optional.empty();
        }
        return Optional.of(codec.decode(raw));
    }

    @Override
    public void put(
            ReferenceCatalogKey key,
            ReferenceCatalog value,
            Duration policyTtl) {

        if (value.generation() != key.generation()
                || !value.locale().equals(key.locale())
                || !value.tenantId().equals(key.tenantId())) {
            throw new IllegalArgumentException("catalog identity mismatch");
        }

        long remaining =
                value.validUntilEpochMillis() - clock.millis();
        long ttlMillis = Math.min(
                policyTtl.toMillis(), remaining);

        if (ttlMillis <= 0) {
            return;
        }

        redis.opsForValue().set(
                redisKey(key),
                codec.encode(value),
                Duration.ofMillis(ttlMillis));
    }

    @Override
    public void invalidate(ReferenceCatalogKey key) {
        redis.delete(redisKey(key));
    }

    private String redisKey(ReferenceCatalogKey key) {
        String scope = key.tenantId().equals("public")
                ? "public"
                : "tenant:" + key.tenantId();

        return "reference:catalog:k1:"
                + scope + ":"
                + key.locale() + ":g" + key.generation();
    }
}
```

**Đây là adapter skeleton**, cần bổ sung input validation cho tenant/locale để tránh delimiter collision, codec JSON an toàn và metrics phân biệt MISS/ERROR/DECODE_REJECT. `tenantId="public"` chỉ là convention minh họa; production nên dùng một type/scope rõ ràng để không va với tenant ID hợp lệ.

### 8.4. Hard deadline thắng TTL cấu hình

`policyTtl` chỉ là maximum duration của cache layer. Nếu snapshot còn 7 giây đến `validUntil`, Redis chỉ được giữ tối đa 7 giây. Nếu snapshot đã hết hạn, không SET và không trả nó như valid HIT.
## 9. L1/L2 orchestration: giữ remaining TTL khi promote

Luồng L2 HIT:

1. Redis GET value.
2. Decode và kiểm tra schemaVersion/tenant/locale/generation.
3. Kiểm tra `now < validUntil`.
4. Tính `remaining = validUntil - now`.
5. Chỉ đưa vào L1 nếu remaining dương.
6. L1 expiry là `min(L1 policy max, remaining)` hoặc reader kiểm tra hard deadline mỗi lần HIT.
7. Nếu invalid, không promote; xử lý reload/invalidation theo policy.

### 9.1. Ví dụ TTL amplification

```text
Source snapshot validUntil = 12:01:00
Redis GET                 = 12:00:55
L1 configured TTL         = 5 minutes

Wrong: L1 lives until 12:05:55
Correct: L1 hard lifetime <= 5 seconds
```

TTL backend của Redis có thể ngắn hơn hard deadline vì capacity policy. Không bắt buộc lấy PTTL làm business deadline, nhưng L1 không được vượt hard `validUntil`, và không được bỏ qua invalidation/revoke.

### 9.2. Pseudocode promote

```java
long remainingMillis =
        value.validUntilEpochMillis() - clock.millis();

if (remainingMillis <= 0) {
    return ReloadRequired.STALE;
}

Duration l1Ttl = min(
        configuredL1MaxTtl,
        Duration.ofMillis(remainingMillis));

local.putWithExpiry(key, value, l1Ttl);
```

`putWithExpiry` là wrapper cần triển khai bằng per-entry expiry hoặc adapter có TTL cụ thể. Không giả định mọi Spring Cache provider hỗ trợ TTL per entry thông qua `@Cacheable`.

## 10. Tích hợp Spring Cache khi không cần orchestration tùy chỉnh

Với một cache đơn giản, Spring Cache giảm boilerplate:

```java
import org.springframework.cache.annotation.Cacheable;
import org.springframework.stereotype.Service;

@Service
public class SpringReferenceCatalogReader {
    private final ReferenceCatalogRepository repository;

    public SpringReferenceCatalogReader(
            ReferenceCatalogRepository repository) {
        this.repository = repository;
    }

    @Cacheable(
        cacheNames = "referenceCatalog",
        key = "#p0",
        unless = "#result == null"
    )
    public ReferenceCatalog load(ReferenceCatalogKey key) {
        return repository.load(
                key.tenantId(), key.locale(), key.generation());
    }
}
```

### 10.1. Giới hạn cần biết

- `@Cacheable` không có TTL attribute portable giữa providers.
- TTL cấu hình ở Caffeine/Redis CacheManager hoặc custom adapter.
- `sync=true` phụ thuộc provider và thường không phải distributed lock giữa pods.
- Self-invocation trong proxy mode có thể bỏ qua interceptor.
- Authorization phải chạy ở use case trước method cached; HIT có thể skip method body.
- `unless` xét kết quả sau method; exception không được tự biến thành NOT_FOUND.
- Nếu cần per-entry hard deadline, remaining TTL, typed cache errors và generation fencing, explicit service/store orchestration thường rõ hơn một annotation duy nhất.

### 10.2. Cấu hình Redis per-cache TTL

```java
RedisCacheConfiguration defaults =
        RedisCacheConfiguration.defaultCacheConfig()
                .entryTtl(Duration.ofMinutes(10))
                .disableCachingNullValues();

Map<String, RedisCacheConfiguration> perCache = Map.of(
        "referenceCatalog",
        defaults.entryTtl(Duration.ofMinutes(30))
);

RedisCacheManager manager =
        RedisCacheManager.builder(connectionFactory)
                .cacheDefaults(defaults)
                .withInitialCacheConfigurations(perCache)
                .build();
```

Đây là mẫu cấu hình Spring Data Redis; kiểm tra API version và actual CacheManager được Spring chọn. TTL 30 phút ở đây vẫn phải bị hard deadline validation giới hạn; đổi cấu hình không tự rút TTL của keys đã ghi trước đó.

## 11. Negative caching cho mã danh mục không tồn tại

Một request tra `countryCode=ZZZ` có thể trả NOT_FOUND. Cache negative result giúp tránh query lặp cho ID sai, nhưng phải ngắn và có invalidation khi admin thêm mã mới.

```text
Found item:
  cache theo catalog generation và data freshness policy

NOT_FOUND từ nguồn:
  negative marker TTL ngắn, scope đúng

Source timeout / Redis error:
  ERROR, không cache như NOT_FOUND
```

Nếu negative marker dùng cùng generation key, khi admin publish generation mới, request mới tự chuyển sang namespace mới. Không dùng negative marker global nếu existence khác nhau theo tenant hoặc visibility.

### 11.1. Đừng cache source failure thành negative result

Nếu repository timeout rồi service catch exception và trả empty list, `@Cacheable` có thể lưu kết quả giả. Phân biệt:

- NOT_FOUND: nguồn đã trả kết quả xác nhận không tồn tại.
- EMPTY: query hợp lệ nhưng không có item.
- TIMEOUT: chưa biết kết quả vì nguồn không phản hồi.
- REDIS_ERROR: cache backend lỗi, không phải key MISS.

### 11.2. Giới hạn negative key cardinality

Một client có thể gửi hàng triệu mã ngẫu nhiên. Negative caching mọi mã có thể làm tăng cardinality và memory. Validate format, rate limit, dùng negative TTL ngắn, maximum capacity và admission policy; không cache mọi invalid input.
## 12. Invalidation theo generation và event sau commit

Khi admin cập nhật danh mục, cách đơn giản là xóa cache key cũ. Nhưng generation-based namespace giúp reader chuyển sang dữ liệu mới mà không cần biết mọi old keys còn ở đâu.

### 12.1. Event contract

```json
{
  "eventType": "ReferenceCatalogChanged",
  "eventSchemaVersion": 1,
  "tenantId": "public",
  "locale": "vi-VN",
  "generation": 105,
  "committedAt": "2026-12-05T04:00:00Z"
}
```

Event cần:

- Được ghi cùng transaction cập nhật catalog (transactional outbox).
- Có identity rõ tenant/locale và generation.
- Có version để consumers xử lý schema compatibility.
- Idempotent khi broker giao lại.
- Không hạ generation khi event cũ tới sau event mới.
- Có retry/DLQ/reconciliation nếu delivery cần durable.

### 12.2. Consumer cập nhật generation theo phép max

```java
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.atomic.AtomicLong;

public final class LocalCatalogGenerations {
    private final ConcurrentHashMap<String, AtomicLong> values =
            new ConcurrentHashMap<>();

    public long current(String scopeAndLocale) {
        AtomicLong value = values.get(scopeAndLocale);
        if (value == null) {
            throw new IllegalStateException("generation not initialized");
        }
        return value.get();
    }

    public void advance(String scopeAndLocale, long eventGeneration) {
        values.computeIfAbsent(
                scopeAndLocale, ignored -> new AtomicLong(eventGeneration))
              .accumulateAndGet(eventGeneration, Math::max);
    }
}
```

Đây là local in-memory illustration. Khi pod restart, generation phải được seed từ authoritative registry; nếu một pod lỡ event, cần durable event replay hoặc reconciliation. Không để `ConcurrentHashMap` local là nguồn sự thật duy nhất nếu freshness SLA yêu cầu mọi pod biết update.

### 12.3. Invalidate L1 cũ và L2 theo nhu cầu

Với key chứa generation, request mới không tra generation cũ. Có thể chủ động xóa old keys để giảm memory, nhưng không nhất thiết phải đồng bộ DEL mọi old key trong critical path. Caffeine L1 cũ vẫn cần TTL/cleanup; event consumer có thể invalidate theo tenant/locale prefix hoặc generation index nếu implementation hỗ trợ an toàn.

### 12.4. Invalidation không được chạy trước commit

Nếu invalidate trước transaction commit, request mới có thể load source vẫn chưa commit rồi cache lại value cũ. Dùng after-commit event/outbox. Event consumer xử lý idempotent và dùng generation monotonic để chống out-of-order.

## 13. Failure behavior: Redis/source lỗi không đồng nghĩa cache MISS

Thiết kế rõ các outcomes:

| Outcome | Nghĩa | Hành vi |
| --- | --- | --- |
| L1 HIT valid | Snapshot còn hợp lệ | Trả value |
| L1 MISS | Không có local entry | Thử L2 |
| L2 HIT valid | Snapshot hợp lệ | Promote remaining TTL |
| L2 MISS | Key không tồn tại | Load source có budget |
| L2 ERROR | Redis timeout/connection | Fallback bounded hoặc controlled error |
| STALE | Hard deadline/generation không hợp lệ | Reject; reload theo policy |
| SOURCE ERROR | Origin timeout/failure | Bounded stale chỉ nếu business cho phép |
| DECODE ERROR | Schema/codec không hỗ trợ | Reject, metric/alert, không giả MISS vô hạn |

### 13.1. Stale-if-error có giới hạn

Reference catalog public có thể cho phép stale trong một grace window khi source outage, nếu business chấp nhận. Value phải có cả:

- Soft deadline để bắt đầu refresh.
- Hard deadline cuối cùng.
- Source version/generation.
- Không có security-sensitive fields.
- Metrics đo stale-served.

Sau hard deadline, trả controlled error hoặc degraded response được thiết kế rõ; không serve stale vô hạn chỉ để endpoint luôn 200.

### 13.2. Fallback không được khuếch đại tải nguồn

Nếu Redis down, 2.000 requests/s không được đồng loạt gọi DB. Cần single-flight per key, origin bulkhead/rate limit, bounded queue, timeouts và retry budget. Khi hết budget, controlled degradation tốt hơn làm sập nguồn authoritative.
## 14. Chống cache stampede khi catalog hết hạn

Một catalog theo locale có thể là hot key. Khi hàng nghìn requests đồng thời gặp MISS, tất cả không được gọi repository cùng lúc.

### 14.1. Single-flight trong một JVM

`Cache.get(key, loader)` của Caffeine coalesce việc load cùng key trong cache instance. Điều này giảm duplicate work ở một pod; 10 pods vẫn có thể cùng load một key nếu L1 của chúng đồng thời cold.

### 14.2. Origin bulkhead và deadline

- Giới hạn số source loads đồng thời.
- Đặt timeout ngắn hơn request deadline.
- Retry chỉ cho lỗi transient và có budget.
- Không cho waiters chiếm source permits trong lúc chờ leader.
- Dùng bounded queue; queue đầy thì trả controlled overload.
- Có thể dùng distributed lease cho hot keys, nhưng lease cần owner token, expiry và fencing để stale leader không publish muộn.

### 14.3. TTL jitter

Nếu nhiều tenants/locales được prewarm cùng lúc, thêm jitter **chỉ rút ngắn** TTL trong hard freshness budget:

```java
import java.time.Duration;
import java.util.concurrent.ThreadLocalRandom;

public final class CacheTtlJitter {
    public static Duration shorten(Duration base) {
        if (base == null || base.isZero() || base.isNegative()) {
            throw new IllegalArgumentException("base TTL");
        }
        long percent = ThreadLocalRandom.current().nextLong(85, 101);
        return Duration.ofMillis(base.toMillis() * percent / 100);
    }
}
```

Với base TTL 60 giây, khoảng minh họa là 51–60 giây. Code production cần kiểm tra overflow và duration dưới millisecond; jitter không được làm vượt `validUntil`. Với một reference catalog, jitter giúp phân tán expiration giữa keys/tenants; nó không giải quyết một hot key duy nhất.

### 14.4. Refresh-ahead có chọn lọc

Có thể refresh nền catalog hot khi qua soft TTL, nhưng:

- Chỉ một refresh per key.
- Có origin budget và timeout.
- Giữ snapshot cũ trong stale grace chỉ khi business cho phép.
- Không thay hard deadline.
- Không refresh toàn bộ tenant/locale mỗi phút nếu không có reuse.
- Refresh error không xóa một value còn hợp lệ nếu policy cho stale.

## 15. Redis capacity và eviction policy

TTL không tự giới hạn tổng memory nếu key cardinality tăng nhanh hơn tốc độ expiry. Redis cần quota `maxmemory` và eviction policy phù hợp.

### 15.1. Redis cache-only và Redis dùng chung

- Với Redis dành riêng cho cache, policy như `allkeys-lru`/`allkeys-lfu` có thể phù hợp sau benchmark.
- Với Redis dùng chung sessions, rate limits hoặc control state, thay eviction policy có thể làm hỏng dữ liệu ngoài cache.
- Redis logical database không tạo memory isolation.
- Nếu cần quota/bảo đảm khác nhau, cân nhắc instance/cluster riêng hoặc service-level limits.

### 15.2. Dọn generation cũ

Generation key tránh truy cập entry cũ nhưng không xóa ngay chúng. Dùng TTL hữu hạn; cleanup chủ động chỉ nên:

- Theo namespace/tenant/locale có index hoặc key pattern được thiết kế trước.
- Có rate limit, batch nhỏ và observability.
- Tránh `KEYS`/quét toàn Redis trên production.
- Không dùng `FLUSHDB`/`FLUSHALL` trên Redis shared.

### 15.3. Admission và per-entry limits

Không cache:

- Catalog invalid/empty do lỗi nguồn.
- Payload vượt max entry bytes.
- Locale/tenant không được hỗ trợ.
- Một-off query không có reuse.
- Snapshot đã hard-expired.

Nếu catalog quá lớn, phân trang/shard theo domain thay vì tăng Redis maxmemory vô hạn.

## 16. Stale loader race và fencing

Generation-based key giảm việc ghi đè giữa các phiên bản, nhưng loader cũ vẫn có thể ghi vào namespace cũ hoặc bị một reader cũ sử dụng nếu pod chưa cập nhật generation.

```mermaid
sequenceDiagram
    participant A as Loader A
    participant DB as Catalog source
    participant W as Admin writer
    participant C as Cache
    A->>DB: Read generation 104
    DB-->>A: Snapshot g104
    Note over A: Loader A bị chậm
    W->>DB: Commit generation 105
    W->>C: Publish event / advance generation
    A->>C: Put g104
    Note over C: Request mới phải dùng g105
```

### 16.1. Invariant

Sau khi request đã quan sát generation 105, nó không được trả generation 104 như current catalog. Reader phải lấy generation từ authority/registry đã đồng bộ, không chọn key chỉ từ stale local value.

### 16.2. Vì sao generation trong key vẫn cần TTL?

Old key g104 có thể còn trong Redis sau update; TTL giúp thu hồi memory. Generation mới làm nó unreachable cho reader đúng, không làm entry biến mất vật lý. Cần theo dõi old-generation key count/bytes và cleanup có kiểm soát.

### 16.3. Không hạ generation khi event đến sai thứ tự

Consumer nhận g105 rồi sau đó g104: chỉ `max(current, eventGeneration)`; không ghi current=104. Nếu generation bị reset sau restore/replication, cần epoch/namespace mới hoặc authoritative version contract để tránh ABA.
## 17. Test plan cho cache reference catalog

Một cache chỉ được coi là hoàn thành khi kiểm tra cả **kết quả trả về**, **tải nguồn**, **capacity** và **hành vi khi lỗi**. Không chỉ test rằng gọi method hai lần nhận cùng object.

### 17.1. Ma trận kiểm thử tối thiểu

| Nhóm | Kịch bản | Assertion |
| --- | --- | --- |
| Key | Locale khác | Key khác, không lẫn labels |
| Key | Generation tăng | Reader dùng namespace mới |
| Scope | Tenant khác | Không share catalog riêng tenant |
| Immutability | Caller sửa list | Không sửa cached snapshot |
| L1 | Cùng key lặp lại | Source load một lần |
| L1 | Weight vượt budget | Entries bị evict, cache vẫn bounded |
| TTL | Hard deadline hết | Không serve snapshot cũ |
| L2 | Redis HIT | Promote với remaining TTL |
| L2 | Redis ERROR | Không coi như MISS |
| Negative | NOT_FOUND rồi CREATE | Generation mới thấy item |
| Invalidation | Duplicate/out-of-order event | Generation không giảm |
| Race | Loader g104 đến muộn sau g105 | Request mới không trả g104 |
| Stampede | N callers cùng key | Một source load trong local instance |
| Capacity | N keys one-off | Không tăng vô hạn |
| Failure | Source timeout | Không cache empty giả |
| Recovery | Source/Redis trở lại | Cache refill có budget |

### 17.2. Test locale và generation separation

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class ReferenceCatalogKeyTest {
    @Test
    void localeAndGenerationArePartOfIdentity() {
        ReferenceCatalogKey vi =
                new ReferenceCatalogKey("public", "vi-VN", 10);
        ReferenceCatalogKey en =
                new ReferenceCatalogKey("public", "en-US", 10);
        ReferenceCatalogKey newer =
                new ReferenceCatalogKey("public", "vi-VN", 11);

        assertNotEquals(vi, en);
        assertNotEquals(vi, newer);
    }

    @Test
    void tenantSpecificCatalogsDoNotShareKeys() {
        ReferenceCatalogKey t1 =
                new ReferenceCatalogKey("t1", "vi-VN", 10);
        ReferenceCatalogKey t2 =
                new ReferenceCatalogKey("t2", "vi-VN", 10);

        assertNotEquals(t1, t2);
    }
}
```

Nếu catalog public, chỉ dùng scope public theo contract. Test tenant isolation vẫn cần cho biến thể tenant-specific, nếu hệ thống có hỗ trợ.

### 17.3. Fake ticker để test expiration

```java
import static org.junit.jupiter.api.Assertions.*;
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;
import java.util.concurrent.atomic.AtomicLong;
import org.junit.jupiter.api.Test;

class ReferenceCacheExpiryTest {
    @Test
    void entryExpiresAfterConfiguredWriteDuration() {
        AtomicLong nanos = new AtomicLong();

        Cache<String, String> cache = Caffeine.newBuilder()
                .ticker(nanos::get)
                .expireAfterWrite(Duration.ofSeconds(10))
                .build();

        cache.put("vi-VN", "catalog-v10");
        assertEquals("catalog-v10", cache.getIfPresent("vi-VN"));

        nanos.set(Duration.ofSeconds(11).toNanos());
        assertNull(cache.getIfPresent("vi-VN"));
    }
}
```

Fake ticker làm test deterministic, không phải chờ `Thread.sleep`. Test hard deadline phải kiểm tra envelope `validUntil`, vì provider TTL và business deadline là hai điều kiện khác nhau.

### 17.4. Capacity test không phụ thuộc một key eviction cụ thể

Với W-TinyLFU/admission policy, không assert “key A luôn bị evict đầu tiên”. Thay vào đó:

- Nạp nhiều entries với tổng weight vượt maximum.
- Gọi `cleanUp()` khi test cần maintenance.
- Assert estimated weight/entry count nằm trong giới hạn theo provider contract.
- Assert eviction/removal metrics tăng.
- Assert một hot entry được đọc thường xuyên có behavior phù hợp workload, không giả định FIFO.

## 18. Test single-flight và generation race

### 18.1. N callers cùng một key

```java
import static org.junit.jupiter.api.Assertions.*;
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.util.concurrent.*;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;

class SingleFlightTest {
    @Test
    void concurrentSameKeyLoadsOncePerCacheInstance()
            throws Exception {
        Cache<String, String> cache = Caffeine.newBuilder().build();
        AtomicInteger loads = new AtomicInteger();
        CountDownLatch started = new CountDownLatch(1);
        CountDownLatch release = new CountDownLatch(1);
        ExecutorService pool = Executors.newFixedThreadPool(8);

        try {
            Callable<String> task = () -> cache.get("vi-VN", key -> {
                loads.incrementAndGet();
                started.countDown();
                try {
                    if (!release.await(2, TimeUnit.SECONDS)) {
                        throw new IllegalStateException("test timeout");
                    }
                } catch (InterruptedException e) {
                    Thread.currentThread().interrupt();
                    throw new IllegalStateException(e);
                }
                return "catalog-v10";
            });

            Future<String> first = pool.submit(task);
            assertTrue(started.await(2, TimeUnit.SECONDS));

            Future<String>[] others = new Future[7];
            for (int i = 0; i < others.length; i++) {
                others[i] = pool.submit(task);
            }

            release.countDown();

            assertEquals("catalog-v10", first.get(2, TimeUnit.SECONDS));
            for (Future<String> future : others) {
                assertEquals("catalog-v10",
                        future.get(2, TimeUnit.SECONDS));
            }
            assertEquals(1, loads.get());
        } finally {
            release.countDown();
            pool.shutdownNow();
        }
    }
}
```

Test minh họa coalescing **trong một Caffeine cache instance**. Nó không chứng minh distributed single-flight giữa nhiều pods. Trong suite production có thể dùng `List<Future<String>>` thay generic array để tránh unchecked warning.

### 18.2. Test generation race

Ép thứ tự:

1. Reader A lấy generation 104 và bắt đầu load.
2. Admin commit generation 105.
3. Generation provider advance lên 105.
4. A hoàn tất g104.
5. Reader A phải phát hiện generation đổi, invalidate/retry hoặc trả controlled retry.
6. Request mới chỉ dùng g105.

Không chỉ assert event handler chạy; assert **response cuối** không phải g104.
## 19. Redis/Testcontainers integration

Một Map mock không kiểm tra Redis TTL, serializer, key prefix hoặc timeout. Dùng Redis instance cô lập trong CI:

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;
import org.testcontainers.containers.GenericContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@Testcontainers
class ReferenceRedisFixtureTest {
    @Container
    static final GenericContainer<?> redis =
            new GenericContainer<>("redis:7-alpine")
                    .withExposedPorts(6379);

    @Test
    void redisContainerIsAvailable() {
        assertTrue(redis.getMappedPort(6379) > 0);
        // Wire the project's RedisConnectionFactory/client here.
        // SET two locale/generation keys with different TTLs.
        // Assert GET, PTTL, invalidation and codec behavior.
    }
}
```

Đây là fixture skeleton; cần kết nối Spring Data Redis/Lettuce/Jedis thực tế của dự án để hoàn thiện assertions. Pin image và client versions; không dùng Redis production hoặc dữ liệu nhạy cảm.

### 19.1. Assertions với Redis thật

- Key vi-VN và en-US khác nhau.
- Generation 104 và 105 không overwrite nhau.
- `PTTL` nằm trong khoảng hợp lý và không âm khi key tồn tại có expiry.
- `TTL=-1` được phát hiện nếu policy bắt buộc expiry.
- `DEL` key g104 không xóa g105.
- Decode sai schema là error/reject, không phải NOT_FOUND.
- Redis timeout được phân loại ERROR, không tăng source loads vượt budget.
- Value được promote vào L1 không vượt source `validUntil`.

## 20. Spring integration test và auth boundary

Nếu ứng dụng dùng Spring Cache, test qua bean do Spring quản lý:

- `@EnableCaching`/auto configuration hoạt động.
- `@Cacheable` thật sự được intercept qua proxy.
- CacheManager được chọn là Caffeine hay Redis đúng như dự kiến.
- Hai calls cùng key tạo một source load.
- Hai locales/generations tạo entries khác nhau.
- `@CacheEvict`/event invalidation tác động đúng key.
- `condition` và `unless` có semantics mong đợi.
- Self-invocation trong proxy mode thông thường có thể bypass interceptor.
- Authorization được thực thi **trước** cached reader, nên vẫn chạy khi cache HIT.

Một test auth boundary nên:

1. Request đầu qua authorization và cache MISS.
2. Request thứ hai vẫn qua authorization nhưng cache HIT.
3. Revoke quyền.
4. Request tiếp theo bị DENY dù entry vẫn còn trong L1/L2.

Catalog public có thể không cần principal-specific ACL; nếu thêm tenant/private catalog, test isolation là bắt buộc. Cache key chứa tenant không tự cấp quyền cho caller.
## 21. Observability: phân biệt cache HIT hợp lệ với storage HIT

Một metric global `cache_hit_rate` có thể che các lỗi: Redis trả bytes nhưng schema sai; L1 HIT nhưng hard deadline đã qua; tenant mismatch bị reject; cache ERROR bị đếm nhầm thành MISS.

### 21.1. Bộ metrics đề xuất

| Metric | Ý nghĩa |
| --- | --- |
| `reference_cache_lookup_total{tier,result}` | Lookup theo L1/L2 và HIT/MISS/STALE/ERROR |
| `reference_cache_valid_hit_total` | Value thực sự vượt qua validation |
| `reference_cache_origin_load_total{result}` | Actual source load bắt đầu/kết thúc |
| `reference_cache_load_duration` | Latency source load |
| `reference_cache_entry_weight` | Weight estimate đang resident ở L1 |
| `reference_cache_eviction_total{cause}` | Eviction/expiration/removal cause |
| `reference_cache_generation` | Generation hiện hành theo bounded labels |
| `reference_cache_invalidation_lag` | Commit đến khi các pods biết generation mới |
| `reference_cache_stale_rejected_total` | Value bị reject do hard deadline/version |
| `reference_cache_decode_error_total` | Schema/codec errors |
| `reference_cache_singleflight_waiters` | Số callers đang chờ cùng loader |
| `reference_cache_origin_rejected_total` | Bulkhead/rate-limit rejection |

Tên metric chỉ là quy ước. Không dùng locale tùy ý, tenant ID, raw key hoặc catalog item code làm labels nếu chúng tạo cardinality lớn; dùng cache family/tier/result và dimension bounded.

### 21.2. Storage HIT khác valid HIT

```text
Redis GET returns bytes
    -> storage_hit = 1

Decode schema, identity, generation and deadline pass
    -> valid_hit = 1

If any validation fails
    -> stale/schema/scope reject, not valid_hit
```

Dashboard nên hiển thị riêng hai bước. Nếu storage HIT cao nhưng valid HIT thấp, có thể đang giữ nhiều legacy/stale entries hoặc serializer mismatch.

### 21.3. Tính overall hit rate đúng

Giả sử:
- L1 HIT = 80% trên mọi requests.
- Redis L2 HIT = 75% trên phần L1 MISS.

Tỷ lệ request được phục vụ từ cache:

\[
H = 0.80 + (1-0.80)\times0.75 = 0.95
\]

Kết quả 95% chỉ đúng với đường đọc tuần tự, không có bypass/error/stale rejection và mẫu số L2 là **L1 misses**. Không cộng 80% + 75%.

### 21.4. MISS không đồng nghĩa database query

Single-flight, batch loads, refresh-ahead, retry và cancellation làm source loads khác lookup misses. Ghi metric tại loader boundary để biết actual origin work.

## 22. Load test và capacity validation

Dùng workload đại diện:

```text
2.000 requests/s
Locales: vi-VN 70%, en-US 25%, ja-JP 5%
Catalog updates: 3/hour
10 application pods
L1 max weight: 32 MiB/pod
L2 Redis: bounded memory quota
```

### 22.1. Các kịch bản cần chạy

1. **Warm steady state:** tất cả locale hot; đo valid HIT và p95/p99.
2. **Cold start:** restart đồng thời nhiều pods; đo source LOAD peak.
3. **Hot key expiry:** cho vi-VN hết hạn khi traffic peak; đo single-flight waiters.
4. **High cardinality:** tạo nhiều tenant/locale/generation variants; kiểm tra capacity.
5. **Large payload:** catalog gần max entry weight; xác minh không chiếm toàn L1.
6. **Redis outage:** timeout/failure; kiểm tra origin bulkhead.
7. **Source outage:** stale-if-error trong grace window và hard deadline.
8. **Update burst:** nhiều event liên tiếp; kiểm tra generation monotonic.
9. **Miss storm:** nhiều invalid locale/code; kiểm tra validation/admission.
10. **Pod scale-out:** thêm pods lạnh; kiểm tra tổng origin loads.

### 22.2. Ví dụ sizing origin budget

Nếu 2.000 requests/s và L1+L2 valid hit đạt 98%, logical cache misses còn khoảng:

\[
2000 \times (1-0.98)=40\ \text{misses/s}
\]

Nhưng nếu Redis outage hoặc namespace cold, source loads có thể tiến gần 2.000/s nếu không có coalescing/bulkhead. Capacity planning phải xét **worst-case miss rate**, không chỉ warm steady-state hit rate.

### 22.3. Headroom cho L1 nhân theo pod count

Nếu mỗi pod cho L1 budget 32 MiB và có 20 pods, tổng heap weight budget theo cluster là khoảng 640 MiB. Đây chưa gồm object overhead. Scale từ 10 lên 20 pods có thể gần gấp đôi memory dành cho local copies. L1 giảm network/Redis latency nhưng nhân bản dữ liệu; L2 giúp chia sẻ snapshots.

### 22.4. Pass criteria

- Hard freshness không bị vi phạm.
- Không có cross-locale/tenant contamination.
- L1 resident weight nằm trong budget.
- Redis memory và eviction/write errors trong ngưỡng.
- Origin QPS/concurrency dưới safe budget ở cold start/outage.
- p95/p99 không vượt SLO.
- Event invalidation lag trong freshness SLA.
- Cache errors được phân loại, không giả MISS/NOT_FOUND.
## 23. Runbook vận hành

### 23.1. Khi database tải tăng sau khi bật cache

1. Xem L1/L2 valid HIT theo cache family.
2. Kiểm tra Redis error/timeout, key prefix và serializer.
3. Xem source LOAD thực tế, hot key và high-cardinality misses.
4. Kiểm tra cache có bị eviction do memory pressure không.
5. Kiểm tra event invalidation có đang xóa quá rộng không.
6. Bật bulkhead/rate limit và bounded fallback.
7. Prewarm có chọn lọc hot catalogs, không warm mọi tenant/query.
8. Chỉ điều chỉnh TTL nếu freshness SLA cho phép.
9. Canary lại và theo dõi DB pool wait/p95/p99.

### 23.2. Khi catalog cũ vẫn xuất hiện sau admin update

1. Lấy generation đã commit từ nguồn authoritative.
2. So generation registry trên từng pod.
3. Kiểm tra event/outbox lag, duplicate và consumer errors.
4. Kiểm tra L1 pod nào còn key cũ; Redis L2 key/generation nào được đọc.
5. Kiểm tra loader cũ có publish sau event không.
6. Tăng generation/bypass cache có kiểm soát nếu cần.
7. Không dùng `FLUSHDB`/`FLUSHALL` trên shared Redis.
8. Xác nhận response mới và invalidation lag sau khi xử lý.

### 23.3. Khi Redis memory gần giới hạn

- Xem `used_memory`, `maxmemory`, fragmentation và shard skew.
- Xem số keys theo namespace/generation và payload size.
- Kiểm tra keys không TTL (`TTL=-1`).
- Xem `evicted_keys` và cache SET failures.
- Giảm retention của old generations, enforce max entry size.
- Cân nhắc quota/instance riêng cho cache.
- Test origin budget trước khi dọn nhiều keys.

### 23.4. Khi Redis lỗi

- Phân biệt connection error/timeout với true MISS.
- Giữ origin load dưới bulkhead budget.
- Cho phép stale catalog chỉ trong grace window nếu policy đã phê duyệt.
- Sau hard deadline, trả controlled error/degraded response.
- Kiểm tra circuit breaker half-open và recovery không tạo stampede.
- Khi Redis phục hồi, tránh đồng loạt rewrite toàn bộ catalog.
## 24. Ghép L1, L2 và source thành một read path

Các thành phần trước đó có thể ghép theo thuật toán sau. Đây là **pseudocode orchestration**: types đã được định nghĩa ở các mục trước; xử lý timeout/typed outcomes và per-entry expiry cần adapter theo dự án.

```java
public ReferenceCatalog getCatalog(
        VerifiedCatalogScope scope, String rawLocale) {

    String locale = localePolicy.canonicalize(rawLocale);

    for (int attempt = 0; attempt < 2; attempt++) {
        long generation =
                generationProvider.currentGeneration(
                        scope.tenantId(), locale);

        ReferenceCatalogKey key = new ReferenceCatalogKey(
                scope.tenantId(), locale, generation);

        ReferenceCatalog value = local.getOrLoad(key, requestedKey -> {
            // L2 error must be distinguishable from an L2 MISS.
            Optional<ReferenceCatalog> shared = l2.get(requestedKey);

            if (shared.isPresent()
                    && isValid(shared.get(), requestedKey, clock.millis())) {
                return shared.get();
            }

            ReferenceCatalog loaded = source.load(
                    requestedKey.tenantId(),
                    requestedKey.locale(),
                    requestedKey.generation());

            validateOrThrow(loaded, requestedKey, clock.millis());

            Duration ttl = remainingBoundedTtl(
                    loaded.validUntilEpochMillis(),
                    clock.millis(),
                    l2Policy.maxAge());

            if (!ttl.isZero() && !ttl.isNegative()) {
                l2.put(requestedKey, loaded, ttl);
            }
            return loaded;
        });

        boolean generationStillCurrent =
                generationProvider.currentGeneration(
                        scope.tenantId(), locale) == generation;

        if (generationStillCurrent
                && isValid(value, key, clock.millis())) {
            return value;
        }

        local.invalidate(key);
    }

    throw new CatalogChangedDuringReadException();
}
```

Trong code production, cần inject các dependencies localePolicy, generationProvider, local, l2, source, clock và l2Policy. VerifiedCatalogScope phải được tạo sau authorization. Nếu Redis GET lỗi, l2.get phải ném/return typed ERROR. Chỉ fallback bỏ qua L2 khi có **origin budget** và policy cho phép; không catch mọi exception rồi giả thành Optional.empty().

### 24.1. Các helper phải kiểm tra identity lẫn freshness

```java
boolean isValid(
        ReferenceCatalog value,
        ReferenceCatalogKey key,
        long nowMillis) {

    return value.schemaVersion() == SUPPORTED_SCHEMA
            && value.tenantId().equals(key.tenantId())
            && value.locale().equals(key.locale())
            && value.generation() == key.generation()
            && nowMillis < value.validUntilEpochMillis();
}

Duration remainingBoundedTtl(
        long validUntilMillis,
        long nowMillis,
        Duration policyMaxAge) {

    long remaining = validUntilMillis - nowMillis;
    if (remaining <= 0) {
        return Duration.ZERO;
    }
    return min(policyMaxAge, Duration.ofMillis(remaining));
}
```

Nếu isValid trả false, không trả value chỉ vì Redis/Caffeine báo HIT. Metrics cần chỉ ra reason: schema, tenant, locale, generation hay hard deadline.

### 24.2. Tách authorization khỏi cache reader

```text
HTTP controller
  -> authorization.requireCatalogRead(actor, requestedTenant)
  -> VerifiedCatalogScope
  -> ReferenceCatalogFacade.getCatalog(scope, locale)
  -> L1 -> L2 -> source
```

Catalog public có thể có authorization đơn giản, nhưng nếu có tenant-specific data thì scope phải được xác minh trước khi tạo key. Không đặt kiểm tra quyền bắt buộc bên trong method bị Spring @Cacheable intercept vì HIT có thể skip body.

## 25. Lộ trình triển khai bài thực hành

Thực hiện theo thứ tự để có thể đo được lợi ích và phát hiện lỗi sớm:

### Bước 1 — Đo baseline chưa cache

- Ghi QPS, p50/p95/p99 của endpoint.
- Đếm source queries/requests và thời gian trung bình.
- Đo payload bytes, số entries, số locales/tenants.
- Đo DB CPU/connection pool wait.
- Chọn freshness SLA và origin load budget.

### Bước 2 — Viết identity và immutable value

- Chuẩn hóa locale theo allowlist.
- Dùng ReferenceCatalogKey(tenant, locale, generation).
- Định nghĩa schemaVersion, sourceVersion, validUntil.
- Defensive-copy collections; không cache mutable entities.
- Test locale/generation/tenant separation.

### Bước 3 — Bật Caffeine bounded L1

- Chọn maximumWeight hoặc maximumSize theo size distribution.
- Giới hạn max entry weight.
- Chọn TTL upper bound và hard deadline validation.
- Bật statistics.
- Test expiration/capacity/single-flight bằng fake ticker và concurrency test.

### Bước 4 — Thêm Redis L2

- Chọn prefix/versioned key.
- Dùng JSON/schema codec có version.
- Đặt TTL bounded bởi source validUntil.
- Phân biệt MISS, ERROR và decode reject.
- Test TTL/PTTL bằng Redis thật trong CI.

### Bước 5 — Ghép read path

- Generation provider lấy version authoritative.
- L1 → L2 → source theo flow đã định.
- Promote L2 value bằng remaining hard TTL.
- Bảo vệ source bằng bulkhead/timeout.
- Không phục vụ stale quá hard deadline.

### Bước 6 — Thêm invalidation

- Admin update và generation tăng trong transaction.
- Ghi outbox event cùng transaction.
- Consumers advance generation theo phép max.
- Có retry/replay/reconciliation.
- Test duplicate, out-of-order, pod restart và missed event.

### Bước 7 — Quan sát và canary

- Dashboard valid HIT, source LOAD, memory, eviction, invalidation lag.
- Bật cache cho một phần traffic.
- Warm hot locales có bounded budget.
- Tăng traffic khi p99, source load và freshness đều đạt.
- Có feature flag/bypass nếu Redis/cache lỗi.

### Bước 8 — Đánh giá sau triển khai

So sánh cùng workload:

- Source LOAD giảm bao nhiêu?
- p95/p99 thay đổi thế nào?
- Memory/Redis network tăng bao nhiêu?
- Stale reject/served có vượt SLA?
- Eviction và cache write errors có tăng?
- Scale-out có nhân bản L1 vượt heap budget?
- Cache có tạo cost cao hơn source cho low-reuse entries không?
## 26. Bài tập thực hành và tiêu chí hoàn thành

### 26.1. Nhiệm vụ

Tạo một reference catalog cache cho ba locale vi-VN, en-US, ja-JP với các yêu cầu:

1. Cache key chứa tenant scope, locale và generation.
2. Catalog value immutable và có schema/source version, validUntil.
3. Caffeine L1 có giới hạn weight 32 MiB/pod.
4. L1 không phục vụ snapshot quá hard deadline.
5. Redis L2 dùng prefix versioned và TTL bounded.
6. Nhiều callers cùng key không tạo nhiều source loads trong một pod.
7. Admin update tăng generation và phát outbox event sau commit.
8. Event duplicate/out-of-order không làm generation lùi.
9. Redis timeout khác MISS; source timeout khác NOT_FOUND.
10. Có metrics valid HIT, source loads, eviction, invalidation lag và p95/p99.
11. Có test capacity, expiry, invalidation, generation race và Redis TTL.
12. Có runbook cho Redis outage, stale catalog và origin overload.

### 26.2. Dữ liệu test mẫu

```json
{
  "schemaVersion": 1,
  "tenantId": "public",
  "locale": "vi-VN",
  "generation": 105,
  "generatedAtEpochMillis": 1796439600000,
  "validUntilEpochMillis": 1796439660000,
  "items": [
    {
      "code": "CATEGORY_ELECTRONICS",
      "label": "Điện tử",
      "displayOrder": 10,
      "active": true
    },
    {
      "code": "CATEGORY_HOME",
      "label": "Gia dụng",
      "displayOrder": 20,
      "active": true
    }
  ]
}
```

Timestamp là fixture minh họa. Trong test nên dùng Clock.fixed(...) để không phụ thuộc thời gian thật.

### 26.3. Kịch bản chấp nhận

| Kịch bản | Kết quả mong đợi |
| --- | --- |
| Hai GET cùng key/generation | L1 HIT ở lần sau, source load một lần |
| Locale en-US sau vi-VN | Không trả labels tiếng Việt |
| Generation 106 sau update | Reader không dùng g105 |
| L2 HIT còn hard TTL 4 giây | L1 giữ tối đa 4 giây |
| Source trả snapshot hết hạn | Không publish/serve |
| 20 callers cùng key khi MISS | Một loader trong local cache instance |
| Event g106 rồi g105 | Current generation vẫn là 106 |
| Redis timeout | ERROR; source fallback có budget |
| Source timeout | Không cache NOT_FOUND/empty giả |
| L1 weight vượt budget | Cache bounded, eviction observable |
| Pod restart | Generation được seed lại từ authority |
| Event bị lỡ | Replay/reconciliation hoặc freshness guard phát hiện |

### 26.4. Câu hỏi tự đánh giá

1. Vì sao TTL không thay thế capacity limit?
2. Vì sao locale và generation phải nằm trong key?
3. Khi nào cần tenant trong key?
4. maximumWeight khác maximumSize thế nào?
5. Vì sao estimatedBytes() không phải heap measurement chính xác?
6. Vì sao L1 không được cấp lại full TTL khi nạp L2?
7. Vì sao Caffeine single-flight không đồng nghĩa distributed lock?
8. Vì sao Redis ERROR không phải MISS?
9. Vì sao NOT_FOUND khác TIMEOUT?
10. Vì sao generation phải tăng sau commit và xử lý theo phép max?
11. Vì sao generation-based namespace vẫn cần TTL cleanup?
12. Vì sao stale loader có thể ghi g104 sau khi g105 đã publish?
13. Vì sao Redis DEL không xóa Caffeine của mọi pod?
14. Vì sao global hit rate có thể che stale/decode errors?
15. Khi Redis outage, làm gì để không dồn 2.000 requests/s xuống DB?

### 26.5. Gợi ý đáp án

1. TTL chỉ giới hạn tuổi; high-cardinality keys vẫn có thể chiếm memory trước khi expire.
2. Locale làm đổi representation, generation làm đổi snapshot.
3. Khi catalog có dữ liệu tùy tenant; tenant phải được verified.
4. Size đếm entries, weight giới hạn cost ước lượng theo entry.
5. JVM object overhead, references, alignment và shared objects chưa được tính đầy đủ.
6. Vì tuổi nguồn đã trôi; chỉ remaining hard TTL mới bảo toàn freshness.
7. Single-flight thường chỉ trong một cache instance/JVM.
8. Redis không phản hồi không chứng minh key không tồn tại.
9. NOT_FOUND là kết quả authoritative; TIMEOUT không biết kết quả.
10. Để request mới không dùng snapshot chưa commit; phép max chống event cũ làm lùi version.
11. Key cũ không còn được truy cập nhưng vẫn chiếm memory vật lý.
12. Loader đã đọc snapshot cũ trước update và hoàn tất muộn; cần generation check/fencing.
13. Caffeine là local memory độc lập từng JVM.
14. HIT có thể là physical storage HIT nhưng không hợp schema, generation hoặc hard deadline.
15. Bulkhead/rate limit, single-flight, bounded queue, controlled degradation và fallback có budget.

### 26.6. Definition of done

- [ ] Key/locale/generation/tenant scope được test.
- [ ] Value immutable, schema-versioned và có hard deadline.
- [ ] L1 capacity được giới hạn và đo.
- [ ] L2 Redis TTL bounded và serializer có version.
- [ ] L2→L1 không gia hạn source age.
- [ ] Cache miss cùng key được coalesce trong local instance.
- [ ] Origin concurrency và timeout có budget.
- [ ] Invalidation sau commit, generation monotonic và recoverable.
- [ ] Redis ERROR/source ERROR phân biệt MISS/NOT_FOUND.
- [ ] Stale generation không được serve sau khi đã biết generation mới.
- [ ] Metrics và dashboard theo cache tier/family có đủ.
- [ ] Runbook outage/stale/overload đã được diễn tập.

## Ghi nhớ

**Xây cache có giới hạn cho danh mục tham chiếu** là bài toán phối hợp identity, freshness, capacity và vận hành. Key phải mô tả đúng locale, generation và tenant scope; value phải immutable, có schema/source version và hard validUntil. Caffeine L1 cần maximumWeight/maximumSize, Redis L2 cần TTL/quota và serializer có version. Khi promote L2 sang L1, chỉ dùng **remaining hard TTL**, không cấp lại toàn bộ thời gian. Generation và outbox invalidation giúp request mới chuyển sang snapshot mới; single-flight, jitter và origin bulkhead giảm stampede nhưng không thay freshness checks. Phân biệt valid HIT với storage HIT, MISS với ERROR, NOT_FOUND với source timeout. Chỉ coi cache hoàn thành khi test được **capacity, expiry, concurrency, invalidation, failure và recovery**, đồng thời đo source LOAD, p95/p99, memory và invalidation lag trong workload đại diện.












