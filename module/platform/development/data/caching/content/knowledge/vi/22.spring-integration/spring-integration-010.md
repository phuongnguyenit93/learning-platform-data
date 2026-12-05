# Đặt logic cache ở ranh giới dịch vụ phù hợp

## Mục tiêu học tập

Trong chương **Tích hợp Spring** của module **DATA_CACHING**, bài này tập trung vào một quyết định kiến trúc thường quan trọng hơn việc chọn `expireAfterWrite` hay `maximumSize`: **đặt logic cache tại đâu trong luồng xử lý để tăng tốc mà không làm biến mất kiểm tra quyền, không che lỗi nghiệp vụ và không phá hợp đồng dữ liệu**.

Một hệ thống có thể dùng Caffeine, Redis và Spring Cache đúng cú pháp nhưng vẫn sai nếu đặt `@Cacheable` trên một phương thức vừa kiểm tra quyền vừa truy cập database: **cache hit có thể khiến toàn bộ thân phương thức bị bỏ qua**. Ngược lại, đẩy việc xây key, TTL và invalidation vào mọi controller sẽ gây lặp, khó thay provider và dễ quên xóa dữ liệu phụ thuộc.

Sau bài học, bạn có thể:

- Phân biệt trách nhiệm của **controller/transport, application service, domain service, query service, repository và cache adapter**.
- Chọn ranh giới cache dựa trên **đơn vị dữ liệu tái sử dụng**, người sở hữu tính đúng đắn, độ mới, tenant/permission scope, độ ổn định của key và chi phí miss.
- Thiết kế đường **authorization luôn chạy**, dù phép đọc snapshot được phục vụ từ cache.
- Không cache nhầm toàn bộ HTTP response có chứa dữ liệu request-specific, token, user context hoặc thông tin cá nhân.
- Đặt `@Cacheable`, `@CachePut`, `@CacheEvict` ở service được Spring proxy intercept; biết khi nào cần một **cache-aside adapter** rõ ràng.
- Thiết kế **cache identity, immutable DTO/read model, sourceVersion, TTL và invalidation** phù hợp với ranh giới đã chọn.
- Xử lý **write transaction, after-commit invalidation, distributed L1/L2, stale refill, cache stampede và failure fallback**.
- Kiểm thử qua Spring context để chứng minh số lời gọi nguồn, key isolation, authorization, rollback và lỗi cache.
- Dùng metrics **hit/miss, origin QPS, p95/p99, memory/GC, stale served và invalidation lag** để đánh giá ranh giới cache.

## 1. Cache là tối ưu hóa cho một hợp đồng đọc, không phải nơi đặt logic nghiệp vụ tùy tiện

Giả sử API sản phẩm có:

```text
GET /tenants/{tenantId}/products/{sku}?locale=vi-VN
```

Đường xử lý có thể cần:

1. Xác thực người gọi.
2. Kiểm tra quyền xem sản phẩm thuộc tenant.
3. Đọc bản ghi hoặc snapshot nguồn.
4. Chuyển sang ngôn ngữ được yêu cầu.
5. Áp chính sách giá/visibility cho người dùng.
6. Trả HTTP response, thêm request ID và cache-control header.

Không phải mọi bước đều thích hợp để cache cùng nhau. Ví dụ:

- **Snapshot sản phẩm công khai trong một tenant** có thể tái sử dụng giữa nhiều người dùng.
- **Authorization decision** có thể thay đổi và phải tuân thủ hợp đồng bảo mật riêng.
- **Request ID** là duy nhất cho từng request, không được lấy từ cache snapshot.
- **Giá cá nhân hóa** phụ thuộc user/segment; dùng key chỉ có SKU là sai.
- **Định dạng HTTP/headers** không nhất thiết cùng vòng đời với dữ liệu domain.

Bởi vậy, câu hỏi đúng không phải “Đặt `@Cacheable` ở đâu để ít viết code nhất?”, mà là:

> **Giá trị nào có thể tái sử dụng an toàn giữa những lời gọi có cùng identity và trong một khoảng độ mới được phép?**

### 1.1. Một invariant thực dụng

Với mỗi cache entry, phải nói được:

```text
Cache key K xác định chính xác một logical result R
cho một scope S, ở một source version V hoặc freshness deadline D.

Nếu đọc cache HIT, ta được phép bỏ qua đúng phần công việc tạo R,
nhưng KHÔNG bỏ qua các kiểm tra vẫn cần chạy cho request hiện tại.
```

Nếu không thể nêu rõ **R, S, V/D** và những bước *không được bỏ qua*, ranh giới cache có thể đang đặt sai.

### 1.2. Cache có thể nằm ở nhiều tầng, nhưng phải có một owner về hợp đồng

Hệ thống có thể có:

- HTTP/CDN cache cho representation công khai.
- Application/query cache cho read model.
- Repository/data access cache cho dữ liệu ít biến đổi.
- Redis làm shared cache giữa pod.
- Caffeine làm L1 trong mỗi JVM.

**Có nhiều cache không tự sai**; sai là khi các tầng không thống nhất ai sở hữu key, TTL, invalidation, version và an toàn dữ liệu.

## 2. Bản đồ các ranh giới trong ứng dụng Spring

```mermaid
flowchart TD
    A[HTTP Controller] --> B[Authentication + input validation]
    B --> C[Application use case / authorization]
    C --> D[Query service hoặc read facade]
    D --> E{Cache boundary phù hợp}
    E -->|HIT| F[Immutable query snapshot]
    E -->|MISS| G[Data source adapter / repository]
    G --> H[(Database / Redis L2 / API nguồn)]
    H --> F
    F --> I[Per-request projection, privacy, response]
    I --> J[HTTP response]
    K[Command use case] --> L[Domain rule + DB transaction]
    L --> M[After-commit event/outbox]
    M --> N[Cache invalidation / generation]
    N --> E
```

Ranh giới được khuyến nghị cho nhiều ứng dụng CRUD/read-heavy là:

- **Controller:** truyền request, xác thực/validate transport, mapping HTTP.
- **Application service/use case:** điều phối, xác minh quyền và ràng buộc của request.
- **Query service/read facade:** xây một snapshot đọc ổn định, **được phép cache** theo logical key.
- **Domain service:** bảo vệ bất biến nghiệp vụ, không phụ thuộc việc cache hit hay miss.
- **Repository/source adapter:** truy cập nguồn có thẩm quyền.
- **Cache adapter:** chính sách key, TTL, encoding, provider, metrics và conditional publication nếu cần.

Đây là cấu trúc tham khảo, không phải quy tắc bắt buộc với mọi codebase. Một service nhỏ có thể gộp lớp nhưng **không được gộp các bước có hợp đồng bỏ qua khác nhau**.

## 3. So sánh các vị trí đặt cache

| Ranh giới | Cache được cái gì? | Ưu điểm | Rủi ro chính |
| --- | --- | --- | --- |
| **HTTP/CDN** | Response công khai theo URL/header | Giảm cả request tới app | Cache sai identity/cookie/authorization, invalidation HTTP khó |
| **Controller** | DTO/response gần transport | Tiện cho endpoint cố định | Dễ cache request ID, user context; logic bị lặp |
| **Application service** | Kết quả của một use case đọc | Gần business contract và các dependencies | Cache hit có thể skip authorization nếu annotation ở sai method |
| **Query service/read facade** | Snapshot đọc có logical identity rõ | Dễ tách auth/per-request logic khỏi data load | Cần thiết kế scope và caller contract chính xác |
| **Domain service** | Kết quả tính toán thuần, deterministic | Hợp với phép tính tốn CPU không có side effect | Dễ lẫn state/time-dependent rule; có thể không cần framework cache |
| **Repository/data access** | Entity/row/query result thấp tầng | Dễ chia sẻ giữa các use case | Khó invalidate aggregate, che thông tin transaction/ORM |
| **Cache adapter riêng** | Read model và policy qua port rõ | Dễ hỗ trợ L1/L2, version, negative TTL | Nhiều code hơn annotation đơn giản |

**Một lựa chọn mặc định tốt:** cache **read model ở query service/adapter**, để kiểm tra quyền và command transaction ở bên ngoài ranh giới cache. Tuy nhiên, nếu caching thấp tầng an toàn hơn hoặc response đã được chuẩn hóa công khai, có thể chọn vị trí khác sau khi đánh giá rủi ro.

### 3.1. Đặt cache càng cao không luôn càng tốt

Cache toàn response có thể tránh nhiều mapping/formatting, nhưng:

- Một field thay đổi theo từng request làm key khó ổn định.
- Dữ liệu được cá nhân hóa tạo cardinality lớn.
- Headers, user entitlements, session context có vòng đời riêng.
- Một thay đổi domain nhỏ có thể cần invalidate hàng loạt representations.

### 3.2. Đặt cache càng thấp không luôn càng tốt

Cache một bản ghi repository giúp reuse nhiều use cases nhưng:

- Một use case cần nhiều bảng hoặc nhiều service; chỉ hit một bản ghi vẫn phải gọi các nguồn khác.
- ORM entity có lazy relations hoặc mutable state.
- Read model thay đổi theo phiên bản giao diện, locale và quyền.
- Một transaction write/read của cùng request có thể thấy giá trị cũ nếu local cache giữ snapshot trước commit.

**Chọn ranh giới theo đơn vị tái sử dụng, không theo tầng “gần database nhất”.**

## 4. Chọn đơn vị cache: row, aggregate, projection hay response?

Cùng một SKU có nhiều dạng dữ liệu:

```text
Product row:        id, tenant, base_price, category, sourceVersion
Product aggregate:  product + attributes + variants
Product view:       name, priceMinor, currency, stockLabel, locale
HTTP response:      view + links + requestId + user-specific flags
```

Bốn dạng này không có cùng:

- Chi phí nạp/serialize.
- Lượng người dùng được phép chia sẻ.
- TTL/freshness.
- Sự kiện invalidation.
- Kích thước bộ nhớ.
- Khả năng tái sử dụng giữa endpoints.

**Ví dụ quyết định**: nếu 90% requests dùng product detail công khai và 10% cần giá dành riêng cho thành viên, hãy cân nhắc cache **public product snapshot** rồi áp giá membership trong bước sau, thay vì cache toàn bộ response theo SKU.

### 4.1. Khi cache read model phù hợp

- Read model đã được tổng hợp theo domain nhưng không chứa yếu tố per-request.
- Có cache key được xác định từ input ổn định.
- Người sở hữu biết sự kiện nào khiến snapshot sai.
- DTO có thể immutable, không giữ reference JPA persistence context.
- Có nguồn để phục hồi khi miss/error.

### 4.2. Khi có thể cache kết quả tính toán thuần

Một hàm tổng hợp deterministic:

```text
shippingTableVersion + country + sizeClass -> shippingFee
```

Nếu không có side effect và mọi đầu vào đã được biểu diễn trong key, có thể cache kết quả tính toán. Nhưng cần kiểm soát **version của bảng giá**, không chỉ tham số.

Ngược lại, các phép tính có `now()`, random, feature flag, user context hoặc phụ thuộc hệ thống ngoài phải có strategy/version/TTL đúng trước khi cache.

## 5. Ranh giới bắt buộc: authorization phải chạy kể cả cache HIT

Đây là lỗi thiết kế có thể gây **lộ dữ liệu**.

### 5.1. Đặt @Cacheable sai chỗ

```java
@Cacheable(cacheNames = "productView", key = "#p0")
public ProductView readProduct(String sku, Principal principal) {
    authorization.checkCanRead(principal, sku);
    return repository.loadProductView(sku);
}
```

Nếu cache có key `SKU-123` từ request của user A, request của user B với cùng SKU có thể **hit trước khi thân method chạy**. Khi Spring interceptor phục vụ hit, `authorization.checkCanRead(...)` ở trong body **không được gọi**.

Ngoài ra, key chỉ có SKU không phân biệt tenant hoặc phạm vi visibility. Sai sót này không thể sửa bằng việc rút TTL từ 5 phút xuống 5 giây.

### 5.2. Tách use case kiểm tra quyền khỏi cached read service

```text
GET request
    |
    v
ProductQueryUseCase.getProduct(caller, tenantId, sku)
    |
    +-- authorization.assertCanRead(...)   <-- luôn thực thi
    |
    v
CachedProductSnapshotReader.read(tenantId, sku)
    |
    +-- Caffeine/Redis HIT: return snapshot
    +-- MISS: read source and cache
    |
    v
Response mapper / personalization
```

```mermaid
sequenceDiagram
    participant U as Caller
    participant A as Query use case
    participant Z as Authorization
    participant C as Cached snapshot reader
    participant D as Source
    U->>A: getProduct(caller, tenant, sku)
    A->>Z: assertCanRead(caller, tenant, sku)
    Z-->>A: ALLOW
    A->>C: read(tenant, sku)
    alt Cache HIT
        C-->>A: Public/tenant snapshot
    else Cache MISS
        C->>D: load snapshot
        D-->>C: snapshot + sourceVersion
        C-->>A: snapshot
    end
    A-->>U: Response sau per-request mapping
```

Nếu authorization trả DENY, cached reader **không được gọi**. Nếu payload thật sự phụ thuộc role/user, ngoài kiểm tra quyền còn phải **tách phần riêng hoặc đưa đúng scope vào key**.

### 5.3. Đừng suy rằng security filter ở HTTP là đủ cho mọi đường gọi

Use case còn có thể được gọi từ:

- Message consumer.
- Scheduled job.
- GraphQL resolver.
- CLI/internal API.
- Test/setup và những integration khác.

Phân quyền phải được đặt ở boundary bảo đảm cho **mọi entry point được phép gọi hành vi đó**, không chỉ controller cụ thể. Tránh đặt kiểm tra duy nhất trong thân method mà cache hit có thể skip.

## 6. Ví dụ Java: QueryUseCase luôn chạy, cached reader chỉ tải snapshot

Giả sử Java 17+, Spring Cache đã được bật, dữ liệu snapshot có thể chia sẻ an toàn **trong cùng tenant**. Những interface sau là type nghiệp vụ minh họa.

### 6.1. DTO, source port và policy

```java
public record ProductSnapshot(
        String tenantId,
        String sku,
        String title,
        long sourceVersion,
        long sourceUpdatedAtEpochMillis
) {}

public interface ProductSource {
    ProductSnapshot loadSnapshot(String tenantId, String sku);
}

public interface AccessPolicy {
    void assertCanRead(String actorId, String tenantId, String sku);
}
```

`ProductSnapshot` chỉ chứa các field cho phép chia sẻ trong tenant sau khi đã qua scope check. Nếu `title` là dữ liệu cá nhân hóa hoặc product view phụ thuộc user, record này **không an toàn để dùng làm shared snapshot theo tenant** nếu chưa tách phần riêng.

### 6.2. Cached query reader là bean riêng

```java
import org.springframework.cache.annotation.Cacheable;
import org.springframework.stereotype.Service;

@Service
public class CachedProductReader {
    private final ProductSource source;

    public CachedProductReader(ProductSource source) {
        this.source = source;
    }

    @Cacheable(
        cacheNames = "productSnapshot",
        keyGenerator = "productCacheKeyGenerator",
        unless = "#result == null"
    )
    public ProductSnapshot read(String tenantId, String sku) {
        return source.loadSnapshot(tenantId, sku);
    }
}
```

Ở đây `CachedProductReader.read` chỉ làm **nhiệm vụ có thể bỏ qua** khi cache hit: nạp snapshot từ nguồn. Không đặt authorization hoặc ghi nghiệp vụ trong thân method này.

### 6.3. Use case được gọi trên mọi request

```java
import org.springframework.stereotype.Service;

@Service
public class ProductQueryUseCase {
    private final AccessPolicy accessPolicy;
    private final CachedProductReader cachedReader;

    public ProductQueryUseCase(
            AccessPolicy accessPolicy,
            CachedProductReader cachedReader) {
        this.accessPolicy = accessPolicy;
        this.cachedReader = cachedReader;
    }

    public ProductSnapshot getProduct(
            String actorId, String tenantId, String sku) {

        accessPolicy.assertCanRead(actorId, tenantId, sku);
        return cachedReader.read(tenantId, sku);
    }
}
```

Vì `ProductQueryUseCase` và `CachedProductReader` là **hai Spring beans khác nhau**, lời gọi `cachedReader.read(...)` có thể đi qua proxy và dùng cache.

**Điều kiện an toàn:**

- `AccessPolicy` không lấy một cached decision thiếu freshness từ chính reader này theo vòng lặp không kiểm soát.
- Source phải trả snapshot thuộc đúng tenant + SKU; adapter có thể validate kết quả.
- Nếu snapshot là public data trong tenant, key theo tenant + SKU là đủ cho *identity*; nếu có locale/currency/version ảnh hưởng giá trị, phải bổ sung các phần đó.
- Controller không được tự gọi `CachedProductReader` bỏ qua use case có authorization.
- Các bean khác cũng không được truy cập cached reader như “API công khai không kiểm tra quyền” nếu dữ liệu thuộc phạm vi nhạy cảm. Hạn chế đường gọi bằng cấu trúc package/interface/permission phù hợp.

### 6.4. Sự khác biệt có thể kiểm chứng

Hai request của cùng user:

```text
Request 1:
  AccessPolicy check      : 1 lần
  ProductSource load      : 1 lần (MISS)

Request 2:
  AccessPolicy check      : thêm 1 lần
  ProductSource load      : 0 lần thêm (HIT)
```

**Đây là kết quả cần đạt:** bỏ qua *source load*, **không bỏ qua authorization**.

## 7. Thiết kế key ở service boundary: đầy đủ identity nhưng không thừa

Nếu một snapshot phụ thuộc:

```text
tenantId, sku, locale, currency, visibility
```

thì key chỉ có `sku` có thể sai. Nếu snapshot thật sự **không** phụ thuộc locale/currency/user, đưa tất cả thông tin per-request vào key sẽ làm cache bị chia nhỏ, giảm hit rate và tăng bộ nhớ.

Một quy tắc:

> **Đưa vào key đúng các đầu vào làm thay đổi giá trị cache được lưu; kiểm tra riêng những điều kiện không được phép bị bỏ qua trên cache hit.**

### 7.1. Key object cho Caffeine trong JVM

```java
public record ProductKey(String tenantId, String sku) {
    public ProductKey {
        if (tenantId == null || tenantId.isBlank()) {
            throw new IllegalArgumentException("missing tenant");
        }
        if (sku == null || sku.isBlank()) {
            throw new IllegalArgumentException("missing sku");
        }
    }
}
```

KeyGenerator dùng chung cho cached reader:

```java
import java.lang.reflect.Method;
import org.springframework.cache.interceptor.KeyGenerator;
import org.springframework.context.annotation.Bean;

@Bean("productCacheKeyGenerator")
KeyGenerator productCacheKeyGenerator() {
    return (Object target, Method method, Object... args) -> {
        if (args.length != 2) {
            throw new IllegalArgumentException(
                    "expected tenantId and sku");
        }
        return new ProductKey(
                (String) args[0],
                (String) args[1]);
    };
}
```

`ProductKey` dùng `equals/hashCode` theo record components, thuận tiện cho **local Caffeine key**. Nếu cùng key phải lưu sang Redis, cần **canonical byte/string encoding rõ ràng**; không dựa vào `ProductKey.toString()` tùy tiện.

### 7.2. Key không thay authorization

Hai user cùng tenant có thể không cùng quyền. Dù key theo tenant + SKU hợp lệ về data identity, **AccessPolicy vẫn phải chạy**.

Nếu người dùng A và B nhìn thấy **payload khác nhau** vì entitlement, hãy:

- Cache phần public snapshot chung và áp entitlement sau cache; **hoặc**
- Tách cache theo permission scope có identity ổn định; **hoặc**
- Không cache payload cá nhân hóa trong bộ nhớ chia sẻ nếu không chứng minh được isolation.

**Đừng đặt raw token, cookie, email hoặc PII vào key**. Key có thể lọt vào logs, metrics, Redis diagnostics và memory dumps.

### 7.3. Key mismatch giữa read/write/evict

Một read method có 2 arguments, update method có 3 arguments:

```text
read(tenantId, sku)               -> SimpleKey(tenantId,sku)
update(tenantId, sku, newPrice)   -> SimpleKey(tenantId,sku,newPrice)
```

Nếu bỏ key declaration, `@CachePut` có thể cập nhật **entry khác** với `@Cacheable`. Dùng chung logical identity hoặc cùng KeyGenerator có hợp đồng tham số rõ. Cần test read/write/evict chạm **cùng key**.

## 8. Cache data snapshot, không cache cả transaction hay object sống

Một repository/JPA entity có thể giữ:

- Lazy relations chưa load.
- Collection mutable và dirty tracking.
- Reference tới session/persistence context.
- Graph object lớn hơn response cần dùng.
- Field nhạy cảm không nên được chia sẻ.
- Thuộc tính có thể thay đổi ngoài cache API.

Nếu cache trực tiếp entity:

```text
Cache HIT -> trả lại cùng object reference (Caffeine local)
         -> caller mutate value
         -> những request khác thấy state thay đổi không qua sourceVersion
```

Bởi vậy, dùng **immutable DTO/read model**, được tạo sau khi nguồn xác nhận một snapshot nhất quán.

### 8.1. Nạp dữ liệu phải hoàn tất trong transaction đọc phù hợp

Nếu snapshot gồm Product + Category + Price:

- Source adapter cần xây snapshot từ nguồn theo consistency contract.
- Nếu load ba bảng ở các mốc khác nhau có thể tạo read skew, cân nhắc transaction isolation/snapshot version hoặc nạp aggregate theo phiên bản.
- Cache không tự làm các dữ liệu không nhất quán thành nhất quán.

### 8.2. Không đặt side effect trong cacheable body

Sai ví dụ:

```java
@Cacheable(cacheNames = "productSnapshot", key = "#p0")
public ProductSnapshot load(String sku) {
    auditRequiredBusinessEvent(sku);
    chargeQuota(sku);
    return repository.find(sku);
}
```

Trên cache hit, toàn bộ body có thể bị skip, bao gồm cả audit và quota. Nếu các hành động đó **bắt buộc trên mỗi request**, chúng phải đặt **bên ngoài cache boundary** hoặc ở một bước được gọi bất kể hit/miss.

Không chỉ authorization mà còn bao gồm rate accounting, request audit, fraud checks và per-request legal/consent checks.

### 8.3. Có thể cache negative result, nhưng phải mô hình hóa đúng

```java
public enum LookupStatus {
    FOUND, NOT_FOUND
}

public record ProductLookup(
        LookupStatus status,
        ProductSnapshot product,
        long sourceVersion
) {}
```

`NOT_FOUND` chỉ được lưu khi **nguồn xác nhận không tồn tại**, không phải khi timeout, permission denied hoặc query lỗi. TTL của negative marker thường ngắn hơn FOUND; cần invalidation khi CREATE/RESTORE. Với Caffeine, dùng cache name riêng hoặc variable `Expiry` theo status.

## 9. Đặt cache ở boundary của query thay vì command

Command use case thường có các hành vi bắt buộc:

```text
PATCH product price:
    validate command
    authorize write
    enforce optimistic locking
    update database
    append outbox event
    commit transaction
    return authoritative result
```

**Không đặt `@Cacheable` trên command method**; cache hit có thể skip update, validation và side effects.

Một command có thể dùng `@CachePut` để ghi result mới hoặc `@CacheEvict` để loại value cũ **khi phù hợp**, nhưng đó chỉ là **thao tác phụ đối với source-of-truth write**.

### 9.1. Vì sao nhiều hệ thống chọn evict hơn put?

Nếu update trả boolean, void hoặc command receipt, nó không mang snapshot mới:

```java
@CachePut(cacheNames = "productSnapshot", key = "#p0")
public boolean changePrice(String sku, long newPrice) {
    return repository.changePrice(sku, newPrice);
}
```

Trong trường hợp này, `@CachePut` có thể đưa boolean vào cache vốn chờ `ProductSnapshot`. Thay vào đó:

- Return authoritative snapshot đúng type sau update rồi put có điều kiện; **hoặc**
- Evict đúng key và để query service reload trên lần đọc sau.

### 9.2. Một lệnh ghi không tự invalidates các read models phụ thuộc

Đổi giá có thể làm sai:

- `productSnapshot[SKU]`.
- `categoryList[category,page]`.
- `searchResult[filters,sort]`.
- `topProducts[category]`.
- `priceSummary[category]`.

Nếu query boundary cache các aggregate/list khác nhau, owner của từng cache cần biết **domain events nào làm nó mất hiệu lực**. Đó là lý do đặt cache vào query service rõ domain thường dễ quản trị hơn cache tùy tiện ở mỗi repository call.

## 10. Spring AOP: chọn ranh giới mà proxy thực sự intercept

Spring Cache thường dùng **proxy-based AOP**. Một annotation chỉ có hiệu lực khi lời gọi đi qua interceptor của bean được Spring quản lý.

### 10.1. Self-invocation làm cache bị bỏ qua

```java
@Service
public class ProductService {
    @Cacheable(cacheNames = "productSnapshot", key = "#p0")
    public ProductSnapshot load(String sku) {
        return repository.find(sku);
    }

    public ProductSnapshot getInside(String sku) {
        return this.load(sku);
    }
}
```

Ở proxy mode phổ biến, `this.load(sku)` không đi qua proxy. Kết quả là repository tiếp tục chạy và cache operation có thể không xảy ra.

**Thiết kế query reader thành bean riêng** như phần 6 vừa làm rõ boundary vừa giảm self-invocation risk.

### 10.2. Những điểm cần xem ở cấu hình thật

- `@EnableCaching` có được bật không?
- Bean có được Spring tạo, hay code dùng `new` trực tiếp?
- Method có thể được intercept theo proxy type hiện tại không? `private`/`final`/non-overridable methods có rủi ro.
- Có nhiều `CacheManager`/`CacheResolver` làm annotation dùng nhầm provider không?
- Annotation đặt ở interface/class có được nhận diện trong cấu hình proxy hiện tại không?
- Lời gọi là synchronous, `CompletableFuture` hay reactive? Các semantics caching giá trị resolved/async có thể khác theo Spring version.

**Không dựa vào việc chỉ thấy `@Cacheable` trong source để kết luận cache đang hoạt động.** Viết integration test qua Spring context và đếm calls tới source.

## 11. Khi nào dùng annotation, khi nào dùng cache adapter?

### 11.1. @Cacheable phù hợp nếu

- Một method đọc **pure-ish** theo input và snapshot nguồn.
- Key ổn định, scope rõ.
- TTL/capacity mặc định theo cache name đủ.
- Body không có per-request side effect bắt buộc.
- Một provider/local cache đáp ứng hợp đồng.
- Miss/error và null policy đơn giản.

```java
@Cacheable(
    cacheNames = "productSnapshot",
    keyGenerator = "productCacheKeyGenerator",
    unless = "#result == null"
)
public ProductSnapshot read(String tenantId, String sku) {
    return source.loadSnapshot(tenantId, sku);
}
```

### 11.2. Cache adapter phù hợp nếu

- Cần Caffeine L1 → Redis L2 → database với TTL/version cùng một contract.
- Cần **remaining hard TTL** tính từ metadata nguồn, không phải full TTL từ lúc populate.
- Cần conditional write theo `sourceVersion`/generation để tránh stale refill.
- Có negative cache policy, single-flight, timeout, circuit breaker và fallback phức tạp.
- Muốn metrics riêng cho L1 hit, L2 conditional hit, origin load và error.
- Có read-after-write/authorization consistency chặt hoặc cross-pod invalidation.

Ví dụ port ứng dụng:

```java
public interface ProductSnapshotQuery {
    ProductSnapshot getSnapshot(String tenantId, String sku);
}
```

Implementation có thể dùng Caffeine/Redis nội bộ mà **domain use case không biết provider**.

### 11.3. Đừng ép CompositeCacheManager thành L1/L2 protocol

`CompositeCacheManager` thường **chọn một CacheManager có thể trả cache theo tên**, không mặc định:

```text
L1 miss -> L2 read -> origin load -> populate L2 và L1
```

Nếu manager đầu tạo cache name động, nó có thể luôn trả local cache, khiến Redis manager sau không được dùng. Để có two-level cache đúng nghĩa, cần adapter có **read order, write/invalidation propagation, fallback, TTL và version** được định nghĩa rõ.

## 12. Thiết kế Caffeine L1, Redis L2 đúng ranh giới

```mermaid
flowchart TD
    U[ProductQueryUseCase: auth luôn chạy] --> Q[ProductSnapshotQuery port]
    Q --> A{Caffeine L1 còn hợp lệ?}
    A -->|HIT| R[Immutable snapshot]
    A -->|MISS| B{Redis L2 value hợp lệ?}
    B -->|HIT| C[Populate L1 với remaining freshness]
    C --> R
    B -->|MISS| D[Single-flight / origin limiter]
    D --> E[(Authoritative source)]
    E --> F[Snapshot + sourceVersion + deadline]
    F --> G[Conditional publish L2 và L1]
    G --> R
    R --> V[Per-request projection/response]
```

Đặt logic **điều phối nhiều tầng** ở adapter/query boundary, không ở mỗi controller.

### 12.1. Một đường đọc khái quát

```text
readSnapshot(tenantId, sku):
    identity = canonicalize(tenantId, sku)

    l1 = caffeine.getIfPresent(identity)
    if freshAndValid(l1):
        return l1

    l2 = redis.get(identity)
    if freshAndValid(l2):
        populateL1WithRemainingLifetime(identity, l2)
        return l2

    return singleFlight(identity, () -> {
        budget = originLimiter.acquireWithinDeadline()
        if !budget:
            return allowedFallbackOrError()

        snapshot = source.loadAuthoritative(identity)
        validateIdentityVersionDeadline(snapshot)

        publishL2Conditionally(identity, snapshot)
        populateL1WithRemainingLifetime(identity, snapshot)
        return snapshot
    })
```

**Đây là pseudocode**, không phải một API có sẵn tên `populateL1WithRemainingLifetime` trong Spring/Caffeine. Cần triển khai TTL variable/explicit validation và xử lý race thực tế.

### 12.2. L1/L2 là hai phạm vi bộ nhớ riêng

| Caffeine L1 | Redis L2 |
| --- | --- |
| Trong một JVM/process | Qua mạng, dùng chung giữa pods |
| Rất nhanh khi hit | Có network latency |
| Nhân bộ nhớ theo số pod | Tập trung/chia shard theo deployment |
| Mất khi pod restart | Phụ thuộc Redis topology/persistence |
| `invalidate` local | Xóa key Redis không tự xóa mọi L1 |
| `maximumSize`/`Expiry` Caffeine | `maxmemory`/`EXPIRE` Redis |

Một update trên Pod A không tự invalidate cache Caffeine của Pod B. Nếu Redis v42 nhưng Pod B còn L1 v41, Pod B vẫn có thể trả stale **mà không hỏi Redis**. Đây là vấn đề nhất quán đa instance, không giải quyết bằng cách di chuyển annotation sang controller.

## 13. TTL và freshness phải gắn với nguồn chứ không chỉ với nơi đặt cache

Giả sử:

```text
T0    Redis L2 có product v41 từ nguồn, hard deadline T0+5m
T+4m  Pod mới đọc Redis và ghi vào Caffeine L1
T+5m  Theo nguồn, v41 không còn hợp lệ
```

Nếu L1 dùng `expireAfterWrite(5m)` bắt đầu ở T+4m, nó có thể phục vụ v41 đến T+9m **nếu không có kiểm tra deadline/invalidations**.

Cần phân biệt:

- **Local entry TTL:** tuổi từ lần ghi vào Caffeine.
- **Redis key TTL:** tuổi của key ở Redis, có thể đã chạy trước khi L1 load.
- **Source freshness deadline:** giới hạn dữ liệu gốc đã được xác nhận theo hợp đồng.
- **Business version:** thứ tự sự kiện cập nhật có thẩm quyền.

### 13.1. Quy tắc remaining TTL

```text
remainingHardTtl =
    max(0, sourceDeadline - authoritativeClockNow)

l1EffectiveTtl =
    min(l1ConfiguredMaxTtl, remainingHardTtl)
```

`Caffeine.expireAfter(Expiry)` có thể tính thời hạn theo metadata của value. Nếu chỉ có fixed TTL mà không thể cấp thời lượng theo từng entry, có thể **kiểm tra hard deadline ở đường đọc** hoặc chọn adapter phù hợp hơn.

Không so trừ trực tiếp `System.nanoTime()` với Unix epoch millis: Caffeine `Ticker` dùng nano từ mốc tùy ý, còn deadline epoch dùng wall clock có đơn vị và time zone rõ.

### 13.2. TTL không thay invalidation

Database commit v42 tại T+1m nhưng cache v41 còn hạn tới T+5m. Nếu nghiệp vụ cần thấy giá mới sớm hơn, event invalidation/version revalidation phải có cơ chế riêng.

**Một cache entry còn TTL không chứng minh nó còn đúng**.

## 14. Ranh giới command transaction và invalidation sau commit

Một cách tổ chức:

```text
ProductCommandUseCase
    |
    +-- authorize write / validate domain
    +-- update authoritative database trong transaction
    +-- ghi durable outbox event trong cùng transaction
    +-- commit
              |
              v
     Event dispatcher / consumer
              |
              +-- invalidate productSnapshot tenant+sku
              +-- invalidate list/search dependencies
              +-- propagate tới L1 instances / Redis
```

### 14.1. Vì sao không put cache ngay trong DB transaction mà mặc định an toàn?

Nếu cache put xảy ra **trước commit**, transaction rollback có thể để lại value chưa được công nhận. Nếu commit thành công nhưng cache write fail, DB và cache lệch. Nếu hai writers hoàn tất ngoài thứ tự, put không điều kiện có thể ghi lùi.

| Timeline | Kết quả có thể xảy ra |
| --- | --- |
| Cache put v42 → DB rollback | Cache có v42 nhưng nguồn vẫn v41 |
| DB commit v42 → process crash trước evict | Cache vẫn có v41 |
| DB commit v43 → cache put v43 → put v42 đến muộn | Cache quay về v42 |
| DB commit v42 → event invalidate chậm/mất | Một số pod tiếp tục phục vụ v41 |

`@Transactional` và `@CachePut` **không tạo ACID transaction chung** giữa database với Redis/Caffeine.

### 14.2. TransactionAwareCacheManagerProxy giải quyết một phần

Spring có `TransactionAwareCacheManagerProxy` để một số thao tác cache như `put`/`evict` được phối hợp với transaction synchronization và có thể **defer tới after-commit** khi có transaction phù hợp.

Điều này giảm nguy cơ cache nhận value từ một transaction đã rollback, nhưng **không biến update DB + cache thành atomic**, không có durable retry sau crash, không invalidate các JVM khác và không bảo vệ khỏi stale refill ngoài thứ tự.

### 14.3. Durable outbox khi cần cam kết phân tán

Nếu yêu cầu event không mất khi process crash:

1. Ghi **domain change + outbox record trong cùng DB transaction**.
2. Dispatcher/CDC phát event sau commit, có retry/observability.
3. Consumer xử lý trùng một cách idempotent.
4. Invalidate L1/L2 theo key/group/sourceVersion/generation.
5. Reader kiểm tra hard freshness khi domain yêu cầu.

`@TransactionalEventListener(phase = AFTER_COMMIT)` hữu ích cho callback sau commit trong process, nhưng **không tự tương đương outbox durable**. Với hệ nhỏ chấp nhận eventual consistency và TTL ngắn, có thể dùng cơ chế đơn giản hơn theo SLA.

## 15. Ranh giới invalidation: ai chịu trách nhiệm các cache phụ thuộc?

Một quyết định quan trọng là **domain owner** phải hiểu tác động của sự kiện:

```text
ProductPriceChanged(tenant, sku, oldCategory, newCategory, sourceVersion)
    |
    +-- Product detail cache: invalidate tenant+sku
    +-- Category list: invalidate các group liên quan
    +-- Search query: update generation/index revision
    +-- Aggregate: invalidate price summary/ranking
    +-- Per-pod L1: thông báo và version guard
```

Không để controller xử lý từng loại cache bằng nhiều `cacheManager.getCache(...).evict(...)` rải rác. Controller chỉ biết một use case HTTP; event domain có thể đến từ batch import, message consumer hoặc admin tool.

### 15.1. Khi nào dùng @CacheEvict đơn giản?

```java
@CacheEvict(
    cacheNames = "productSnapshot",
    keyGenerator = "productCacheKeyGenerator"
)
public void invalidate(String tenantId, String sku) {
    // Local cache invalidation khi gọi qua Spring proxy.
}
```

Phù hợp khi cache một key đơn giản, nguồn thay đổi trong cùng service và hệ thống chấp nhận local/TTL semantics.

**Không được hiểu** annotation trên là một thông báo tới mọi pod hoặc một transaction với database.

### 15.2. Khi nào cần generation/versioned keys?

Với search result có hàng triệu filter/page khác nhau, không dễ biết hết key bị ảnh hưởng. Một generation theo domain/category/index có thể làm reader chọn namespace mới, để key thế hệ cũ tự expire.

Nhưng generation cũng phải được đọc nhất quán: mất control key hoặc writer cũ ghi lại dữ liệu phải được kiểm soát bằng version/fencing. Không dùng quét `KEYS pattern*` trên Redis lớn như một “invalidation transaction” mặc định.

### 15.3. Ngăn stale refill

```text
T1 Loader A đọc source v41, xử lý chậm
T2 Source commit v42 + invalidate cache
T3 Loader B đọc và publish v42
T4 Loader A hoàn tất, cố put v41
```

Chỉ gọi `evict` ở T2 không đủ nếu A được phép put lại v41 ở T4. Với invariant không được lùi version, cần **conditional publish theo sourceVersion**, generation/tombstone hoặc revalidation tại nguồn. Cache boundary có adapter chuyên trách sẽ dễ áp invariant đó hơn nhiều lời `cache.put` phân tán.

## 16. Ranh giới cache và cache stampede

Một cache miss không chỉ là chi phí đọc: khi key nóng hết TTL hoặc L1/L2 bị clear đồng loạt, nhiều request có thể cùng gọi nguồn.

### 16.1. @Cacheable(sync=true) trong một JVM

```java
@Cacheable(
    cacheNames = "productSnapshot",
    keyGenerator = "productCacheKeyGenerator",
    sync = true
)
public ProductSnapshot read(String tenantId, String sku) {
    return source.loadSnapshot(tenantId, sku);
}
```

Khi Spring provider hỗ trợ cơ chế `Cache.get(key, Callable)` phù hợp, Caffeine có thể giúp nhiều thread cùng key **chia sẻ một lần tính/loader trong cùng cache object/JVM**.

Các lưu ý:

- `sync=true` không tạo **distributed single-flight** giữa nhiều pods.
- Không giới hạn tổng số loader khi **các key khác nhau** đồng loạt miss.
- Có giới hạn annotation khi dùng `sync=true`, ví dụ không phối hợp tùy ý `unless` hoặc nhiều cache operation cùng method; phải xác minh theo Spring version.
- Nạp được một lần không đảm bảo source trả version mới nhất.
- Loader lỗi/timeouts cần fallback và backpressure riêng.

### 16.2. Bảo vệ nguồn ở cache adapter

Nên có thêm:

- **Per-key single-flight** ở phạm vi phù hợp.
- **Global concurrency limit** tới nguồn.
- **Rate limit** theo QPS/tenant/source service.
- **Bounded queue**, deadline và circuit breaker.
- TTL jitter nằm **trong freshness budget**.
- Prewarm hot keys có giới hạn sau deploy/Redis restart.
- Retry/backoff có jitter, không lặp vô hạn khi nguồn đang lỗi.

Ví dụ nếu 10.000 key khác nhau cùng MISS, single-flight theo key **không giảm được 10.000 loads khác nhau**; vẫn cần origin budget.

### 16.3. Đừng đưa lock nghiệp vụ vào @Cacheable body rồi tin hit vẫn thực hiện

Nếu mỗi request cần một phép kiểm tra hạn mức hay lock giao dịch, kiểm tra đó phải nằm ngoài phần code có thể bị skip. Lock để gộp loader là implementation detail của cache adapter; lock để bảo vệ nghiệp vụ là invariant riêng.

## 17. Thiết kế fail-open/fail-closed theo từng đường đọc

Cache là optimization, nhưng khi lỗi xảy ra:

```text
Caffeine HIT:
    return valid snapshot

Caffeine MISS, Redis TIMEOUT:
    fallback authoritative source (nếu được phép và còn ngân sách)
    hoặc trả lỗi có kiểm soát

Redis HIT nhưng decoder error/sourceVersion không hợp lệ:
    reject cache candidate, ghi telemetry, reload/fail-safe

Authoritative source TIMEOUT:
    không cache thành NOT_FOUND
    stale fallback chỉ khi domain cho phép
```

### 17.1. Redis error không đồng nghĩa cache miss

- **MISS:** key không tồn tại hoặc hết hạn.
- **ERROR:** Redis không phản hồi, codec hỏng, network timeout hoặc permission lỗi.
- **STALE:** có payload nhưng không đạt hard freshness/version check.

Nếu gộp cả ba vào một counter `miss`, dashboard có thể “trông bình thường” trong outage. Logic fallback cũng khác nhau: một Redis error có thể cần circuit breaker, còn miss bình thường có thể gọi source.

### 17.2. Authorization phải fail-safe

Khi authorization provider lỗi, đừng vì “có cache hit” mà trả snapshot riêng tư. Access policy có thể có cache riêng nhưng phải được thiết kế với identity, TTL và revocation semantics phù hợp. Trường hợp hard security/financial decision cần authoritative check hoặc hợp đồng mạnh hơn TTL.

### 17.3. Không phát side effect quan trọng từ removal listener

Caffeine removal listener hữu ích cho telemetry, nhưng callback không phải durable transaction log. Không dựa vào eviction/expiration để “phải gửi một sự kiện nghiệp vụ đúng một lần”. Event nghiệp vụ thuộc command/outbox boundary.

## 18. Thiết kế cache scope cho tenant, locale và cá nhân hóa

Một mô hình phân tách data:

```text
Shared product snapshot (tenant + SKU + sourceVersion)
        |
        +-- localized presentation (locale)
        +-- personalized price (customer segment)
        +-- authorization/visibility (caller)
        +-- requestId/tracing headers (request)
```

Có nhiều cách tổ chức:

**Phương án A — Cache phần chung:** chỉ lưu product snapshot không cá nhân hóa, sau đó áp locale/price/visibility ở boundary luôn chạy.

**Phương án B — Cache projection theo scope:** cache value theo `tenant + sku + locale + currency + visibilityGroup` nếu các biến đó quyết định toàn bộ kết quả và số lượng tổ hợp kiểm soát được.

**Phương án C — Không cache presentation nhạy cảm:** nếu dữ liệu quá riêng tư, thay đổi thường hoặc quyền không thể biểu diễn bằng key an toàn.

### 18.1. Chi phí tăng cardinality

Giả sử:

```text
10.000 SKUs × 10 locales × 3 currencies × 20 segments
= 6.000.000 key combinations
```

Đó chỉ là **trần số tổ hợp giả định**, không phải số key đang được dùng. Nhưng nếu mỗi combination được đưa vào Caffeine/Redis, hit rate có thể thấp và memory rất lớn.

Một cache cho snapshot chung rồi xử lý cá nhân hóa sau có thể hiệu quả hơn, **nếu** phần chung thực sự an toàn và không bỏ qua kiểm tra quyền.

### 18.2. Cache identity phải đồng nhất qua các đường

Đối với dữ liệu liên quan quyền:

- Không chuẩn hóa tenant/SKU theo kiểu tạo collision.
- Không dựa vào raw `Principal.toString()` hay access token làm key.
- Không đưa PII vào metric labels/log raw key.
- Đảm bảo refresh/update/invalidation dùng cùng identity contract.
- Có quy trình thu hồi khi quyền bị thay đổi và xử lý dữ liệu đã được cache ở nhiều pod.

## 19. Test Spring proxy: chứng minh cache chỉ bỏ qua source load

Đây là test quan trọng nhất cho ranh giới cache.

### 19.1. Kịch bản cần kiểm chứng

```text
1. User A được phép đọc t1/SKU-123.
2. Lần đọc đầu source.loadSnapshot được gọi 1 lần.
3. Lần đọc thứ hai cùng key source KHÔNG được gọi thêm.
4. AccessPolicy được gọi 2 lần: mỗi request một lần.
5. User B không được phép đọc, dù cache đã có key: trả DENY.
6. Tenant t2 cùng SKU không dùng entry của t1.
```

### 19.2. Ví dụ test Java/Spring rút gọn

Giả sử đã có các type và beans từ phần 6, cùng cấu hình `productCacheKeyGenerator`.

```java
import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;

import com.github.benmanes.caffeine.cache.Caffeine;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.cache.CacheManager;
import org.springframework.cache.annotation.EnableCaching;
import org.springframework.cache.caffeine.CaffeineCacheManager;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.test.context.junit.jupiter.SpringJUnitConfig;

@SpringJUnitConfig(classes = ProductQueryBoundaryTest.Config.class)
class ProductQueryBoundaryTest {
    @Configuration
    @EnableCaching
    static class Config {
        @Bean
        ProductSource source() {
            return mock(ProductSource.class);
        }

        @Bean
        AccessPolicy accessPolicy() {
            return mock(AccessPolicy.class);
        }

        @Bean
        CachedProductReader cachedReader(ProductSource source) {
            return new CachedProductReader(source);
        }

        @Bean
        ProductQueryUseCase query(
                AccessPolicy policy, CachedProductReader reader) {
            return new ProductQueryUseCase(policy, reader);
        }

        @Bean
        CacheManager cacheManager() {
            CaffeineCacheManager manager =
                    new CaffeineCacheManager("productSnapshot");
            manager.setCaffeine(Caffeine.newBuilder()
                    .maximumSize(100)
                    .recordStats());
            return manager;
        }

        // Đồng nhất với bean key generator ở phần 7.
        @Bean("productCacheKeyGenerator")
        org.springframework.cache.interceptor.KeyGenerator keyGenerator() {
            return (target, method, args) ->
                    new ProductKey(
                            (String) args[0],
                            (String) args[1]);
        }
    }

    @Autowired ProductQueryUseCase query;
    @Autowired AccessPolicy policy;
    @Autowired ProductSource source;

    @Test
    void authorizationRunsOnHitButSourceDoesNot() {
        ProductSnapshot v42 = new ProductSnapshot(
                "t1", "SKU-123", "Keyboard", 42L, 1000L);

        when(source.loadSnapshot("t1", "SKU-123"))
                .thenReturn(v42);

        assertEquals(v42, query.getProduct("u1", "t1", "SKU-123"));
        assertEquals(v42, query.getProduct("u1", "t1", "SKU-123"));

        verify(policy, times(2))
                .assertCanRead("u1", "t1", "SKU-123");
        verify(source, times(1))
                .loadSnapshot("t1", "SKU-123");
    }
}
```

Đây là ví dụ minh họa dùng các type đã định nghĩa, Spring Test, Caffeine và Mockito tương ứng. Trong test suite thật, cần clear cache/reset mocks hoặc tách context giữa tests để tránh dữ liệu còn lại từ test trước.

### 19.3. Test denied caller ngay cả khi cache nóng

Dùng Mockito để `AccessPolicy` throw với user bị từ chối:

```java
doThrow(new SecurityException("denied"))
    .when(policy)
    .assertCanRead("u2", "t1", "SKU-123");

assertThrows(
    SecurityException.class,
    () -> query.getProduct("u2", "t1", "SKU-123"));
```

Điều quan trọng: **không gọi cached reader sau khi DENY**, nên một cache entry đã có không làm lộ snapshot. Nên viết test này riêng và xác minh cả count/entry points như message consumers nếu use case được tái sử dụng ở đó.

## 20. Ma trận kiểm thử ranh giới và consistency

| Tình huống | Điều kiện PASS |
| --- | --- |
| Same key, same scope, 2 reads | Source load 1 lần, authorization 2 lần |
| Caller bị DENY trên hot key | Không có snapshot bị tiết lộ |
| Cùng SKU, khác tenant | Cache entries độc lập |
| Locale/currency thay đổi output | Key hoặc post-cache projection đúng hợp đồng |
| Read method bị self-invocation | Test phát hiện proxy bypass |
| Bean tạo bằng `new` | Không mặc định annotation còn hiệu lực |
| Cache key read/write khác số args | Golden tests phát hiện lệch key |
| Snapshot nguồn có JPA lazy fields | Cache chỉ immutable DTO hợp lệ |
| Null/not-found | Negative wrapper/TTL riêng; timeout không bị cache thành NOT_FOUND |
| Caffeine expired | Đọc mới không trả entry hết hạn |
| L1 cache miss, L2 hit | Populate L1 với remaining hard TTL |
| DB commit v42, Pod B còn L1 v41 | Event/version/TTL hạn chế stale theo SLA |
| Loader v41 hoàn tất sau commit v42 | Không ghi lùi khi domain yêu cầu |
| Rollback DB | Không cache result chưa commit theo thiết kế |
| DB commit, cache put fail | Retry/reconciliation/fallback có metric |
| Update giá ảnh hưởng search ranking | Invalidation các read model phụ thuộc |
| Redis outage | Phân biệt ERROR với MISS, nguồn được bảo vệ |
| Cùng key bị request đồng thời | Single-flight/coalescing trong phạm vi thực |
| 10.000 key khác nhau miss | Rate/concurrency limiter giữ source budget |
| Scale pod từ 4 lên 12 | Cold L1 và Redis QPS được đo |
| Permission revocation | Reader không được phục vụ dữ liệu trái phép |
| Cache clear toàn namespace | Origin burst nằm trong ngân sách |
| Source code đổi key/serializer | Version/migration đúng, không đọc nhầm |
| Metrics chỉ lấy một pod | Dashboard không nhầm với fleet hit rate |

### 20.1. Fault injection cần có

1. Redis timeout sau khi L1 miss.
2. Database query trả stale version từ replica lag.
3. DB commit xong nhưng event invalidation trễ hoặc bị replay.
4. Update v42/v43 hoàn tất ngược thứ tự.
5. Cache cold-start sau rolling deploy.
6. Large payload làm memory/GC tăng.
7. Auth provider DENY và timeout trong lúc cache đã nóng.

**Kết quả phải được đánh giá theo cả correctness và performance**, không chỉ “HTTP trả 200”.

## 21. Quan sát đúng cache boundary

Một đường request đi qua nhiều tầng cần biết **đã bỏ qua công việc nào**.

Ví dụ metrics do application định nghĩa:

```text
product_query_requests_total
product_authorization_allow_total
product_authorization_deny_total
product_l1_hit_total
product_l1_miss_total
product_l2_hit_total
product_l2_miss_total
product_l2_error_total
product_origin_load_total
product_origin_load_duration_seconds
product_cache_decode_error_total
product_cache_stale_rejected_total
product_cache_invalidation_lag_seconds
```

Tên metric là **gợi ý instrument**, không phải danh sách chắc chắn có sẵn từ Spring Boot/Caffeine.

### 21.1. Đo ratio theo đúng mẫu số

- `L1 hit rate` = L1 hits / (L1 hits + L1 misses) trong cùng cửa sổ.
- `L2 conditional hit rate` = L2 hits / (L2 hits + L2 misses) cho các request **thực sự xuống L2 và nhận response hợp lệ**.
- `Origin call rate` = số source requests thực tế, sau single-flight/retries, không suy tự động từ số L1 misses.
- `Authorization check count` nên tỷ lệ với số request cần kiểm tra, kể cả L1 hit.

Nếu không có attempts trong cửa sổ, ratio nên là **N/A**, không báo 100% do chia cho 0.

### 21.2. Những số đo bổ sung

| Metric | Chứng minh điều gì? |
| --- | --- |
| Caffeine hit/miss theo cache name | Bớt source loads nhờ local cache? |
| Redis L2 QPS/latency | L1 miss có tạo áp lực tầng sau? |
| Origin QPS + p95/p99 | Nguồn có được bảo vệ? |
| API latency p50/p95/p99 | Trải nghiệm thực tế có tốt hơn? |
| Heap/RSS, GC pause p99 | Có trả giá bằng bộ nhớ/GC không? |
| Removal causes: SIZE/EXPIRED | Miss do capacity hay TTL? |
| Cache entry count/weight | Budget có được kiểm soát? |
| Stale served / version regression | Cache có giữ tính đúng đắn? |
| Invalidation lag | Các pod nhận event kịp thời? |
| Authorization deny after hot cache | Có bỏ qua quyền không? |
| Cold-start time to useful hit rate | Autoscaling/deploy ảnh hưởng gì? |

### 21.3. Tránh đo nhầm

- Caffeine stats per JVM là cache operations, không nhất thiết là số HTTP requests.
- Không trung bình đơn giản hit rate giữa các pod nếu volume khác nhau: tổng hits và tổng lookups rồi tính.
- Không gắn raw key/tenant/user/email làm metric label có cardinality cao.
- Không coi `cache.put.success` ghi trong method body là bằng chứng interceptor đã put xong; instrument adapter/provider nếu cần.
- Không gọi cache tốt chỉ vì hit rate cao nếu stale violations, PII leakage hoặc p99/GC vượt giới hạn.

## 22. Cân bằng hiệu năng và trách nhiệm: ví dụ định lượng

Giả sử endpoint nhận 2.000 request/s:

```text
Authorization/per-request checks: 1 ms
Read model source load:          25 ms
Response mapping:                 2 ms
Cache hit lookup:                0,2 ms
Cache hit ratio (cùng scope):    80%
```

Đây là **số giả lập** để minh họa, không phải benchmark.

Nếu đặt cache đúng tại read model boundary:

```text
Cache HIT:
    auth 1 ms + cache 0,2 ms + mapping 2 ms ≈ 3,2 ms

Cache MISS:
    auth 1 ms + cache 0,2 ms + source 25 ms + mapping 2 ms ≈ 28,2 ms

Mean ước lượng:
    0,8 × 3,2 + 0,2 × 28,2 ≈ 8,2 ms
```

Ước lượng bỏ qua queueing, serialization, GC, network và variation; chỉ minh họa **không cần cache authorization** vẫn có thể giảm phần lớn latency do source load.

Nếu đặt cache quanh cả use case có authorization, hit có thể giảm thêm một chút latency nhưng **bỏ qua kiểm tra quyền** — không được coi đó là tối ưu hóa chấp nhận được.

### 22.1. Latency không phải mục tiêu duy nhất

Giả sử cache size tăng gấp 4, hit rate thêm 3 điểm phần trăm nhưng p99 tăng do GC và stale served tăng do TTL dài. Không nên chọn phương án đó chỉ vì mean thấp hơn.

Đánh giá đa mục tiêu:

```text
Correctness và security invariants  -> bắt buộc
Freshness SLO                       -> bắt buộc
Origin/resource budget              -> giới hạn
User latency p95/p99                -> mục tiêu
Cache hit rate                      -> chỉ số trung gian
```

## 23. Refactor code đang cache sai vị trí

Một ví dụ thường gặp:

```java
@RestController
class ProductController {
    @Cacheable(cacheNames = "productResponse", key = "#sku")
    @GetMapping("/products/{sku}")
    ProductResponse get(
            @PathVariable String sku,
            Principal principal) {

        accessPolicy.assertCanRead(principal.getName(), sku);
        ProductEntity entity = repository.find(sku);
        return mapper.toResponse(entity, principal);
    }
}
```

**Vấn đề:**

- Annotation bao trùm authorization.
- Key không chứa tenant/scope.
- Response có thể được cá nhân hóa theo principal.
- Controller phụ thuộc trực tiếp repository.
- Entity có thể cần nhiều field chỉ sử dụng ở một nơi.
- Invalidation theo HTTP endpoint thay vì domain owner.

### 23.1. Thiết kế sau refactor

```text
ProductController
  -> ProductQueryUseCase.getProduct(actor, tenant, sku)
       -> AccessPolicy.assertCanRead(actor, tenant, sku)
       -> CachedProductReader.read(tenant, sku)
            -> ProductSource.loadSnapshot(tenant, sku) khi MISS
       -> PresentationService.toResponse(snapshot, actor, locale)
```

**Giới hạn của sơ đồ**: nếu `PresentationService` tự đọc dữ liệu nhạy cảm/đáng cache khác, nó cũng cần hợp đồng riêng; nhưng bước authorization tổng thể vẫn phải chạy.

### 23.2. Các bước refactor an toàn

1. **Inventory** từng field response: công khai, tenant scoped, per-user, ephemeral.
2. Xác định những bước bắt buộc chạy trên mọi request: auth, quota, audit, consent.
3. Trích xuất **immutable read model** cho phần data có thể reuse.
4. Định nghĩa canonical key, cache name và nguồn có thẩm quyền.
5. Đưa `@Cacheable` vào query reader bean hoặc cache adapter phù hợp.
6. Giữ authorization ở use case **bên ngoài cacheable method**.
7. Chuyển invalidation về domain event/command owner.
8. Thêm unit/integration tests cho key/permissions, hit/miss và source calls.
9. Triển khai shadow metrics hoặc feature flag khi cần để so correctness/latency.
10. Theo dõi staleness, cache errors, heap/GC, QPS và p99 sau rollout.

Không đổi vừa key schema, vừa TTL, vừa serializer, vừa topology mà thiếu thử nghiệm và rollback; khó quy nguyên nhân nếu phát sinh stale hoặc overload.

## 24. Những lỗi thiết kế boundary thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| `@Cacheable` bao cả authorization | Hit bỏ qua kiểm tra quyền | Tách use case luôn chạy và cached reader |
| Cache toàn HTTP response per-user bằng SKU | Rò/sai dữ liệu cá nhân hóa | Cache snapshot chung; per-request projection |
| Cache command/update bằng `@Cacheable` | Hit bỏ qua business write | Chỉ cache read; write + evict/put an toàn |
| Đặt cache logic rải trong controller | Trùng key/TTL/invalidation | Query service/cache adapter owner |
| Cache JPA entity mutable | Lazy/mutable race, giữ graph lớn | Immutable DTO snapshot |
| Read/update dùng key khác nhau | Update cache không làm mới read | Cùng logical key contract |
| Thiếu tenant/locale/visibility trong key | Trả sai data scope | Key bao đủ các biến ảnh hưởng payload |
| Thêm quá nhiều user-specific fields vào key | Cardinality lớn, hit thấp | Tách phần chung và per-request phần riêng |
| Tự gọi `this.cachedMethod()` | Spring proxy bị bỏ qua | Bean riêng hoặc explicit adapter |
| Tin @CacheEvict ở Pod A xóa Pod B | Caffeine local không đồng bộ | Event/version/generation cross-pod |
| Dùng CompositeCacheManager như L1/L2 | Chỉ chọn manager theo cache name | Adapter multi-tier đúng read/write protocol |
| Reset full TTL khi copy L2→L1 | Kéo dài độ cũ nguồn | Remaining hard freshness TTL |
| `@Transactional` + `@CachePut` coi là atomic | Cache có thể lệch DB | After-commit/outbox, TTL, reconciliation |
| Put snapshot v41 sau v42 | Cache bị ghi lùi | Conditional publish theo sourceVersion |
| Chỉ invalidate detail | List/search/ranking vẫn stale | Dependency invalidation |
| Single-flight chỉ trong JVM | Multi-pod/key storm vẫn quá tải | Global source rate/concurrency limit |
| Redis ERROR coi là MISS | Che sự cố và retry quá tải | Phân loại HIT/MISS/ERROR/STALE |
| Dùng null cho NOT_FOUND/timeout | Cache kết quả sai | Wrapper trạng thái và negative TTL |
| Chỉ đo cache hit rate | Không phát hiện security/stale/GC | Metrics correctness + latency + resources |
| Removal listener phát business event | Event có thể mất/trễ | Domain event/outbox ở command boundary |

## 25. Checklist ra quyết định đặt cache ở ranh giới nào

Trước khi thêm annotation hoặc cache client, trả lời:

1. **Ai sở hữu dữ liệu?** Source of truth là đâu và event nào làm snapshot thay đổi?
2. **Đơn vị cache?** Row, aggregate, query DTO, response hay calculation?
3. **Có bước nào bắt buộc chạy mỗi request?** Authentication, authorization, quota, audit, trace?
4. **Value có dữ liệu cá nhân hóa/nhạy cảm không?** Có thể tách phần dùng chung?
5. **Key xác định toàn bộ identity chưa?** Tenant, locale, currency, visibility, version và filter?
6. **Có sourceVersion/deadline đáng tin không?** TTL có vượt freshness SLO không?
7. **Body của cached method có side effects không?** Nếu có, tách chúng ra.
8. **Spring proxy có intercept lời gọi không?** Self-invocation, visibility, async và managers?
9. **Có nhiều cache tiers/pods không?** Ai publish và invalidate từng tầng?
10. **Write transaction xử lý cache khi rollback/commit thế nào?** After-commit/outbox có cần?
11. **Có dependent list/search results không?** Ai tính invalidation dependencies?
12. **Concurrently loaded version cũ có thể ghi đè version mới không?** Cần fencing/generation?
13. **Cache miss và cache outage xử lý ra sao?** Fallback/limiter/circuit breaker đã có?
14. **Khi scale 10× pods, tổng L1 RAM tăng thế nào?** Origin cold-start budget?
15. **Có test đúng invariants chưa?** Cache hit không skip auth, cross-tenant isolation, rollback, stale?
16. **Có metrics chứng minh lợi ích không?** Source QPS, p99, heap/GC, stale và error outcomes?
17. **Có kế hoạch migration và rollback không?** Key schema, TTL, provider/config?
18. **Nếu bỏ cache hoàn toàn, nghiệp vụ còn đúng không?** Nếu không, hãy xem lại xem đây có thật là cache tối ưu hóa hay một state store bắt buộc.

Một ranh giới tốt **giảm phần việc có thể bỏ qua** nhưng giữ các kiểm tra bắt buộc và trách nhiệm dữ liệu ở đúng owner.

## 26. Bài tập tình huống

Một nền tảng thương mại điện tử có **12 pod Spring Boot**, mỗi pod dùng Caffeine L1 và cùng đọc Redis L2. Database catalog là nguồn dữ liệu gốc. Một method controller hiện tại:

```java
@Cacheable(cacheNames = "productResponse", key = "#sku")
public ProductResponse getProduct(
        String sku, UserPrincipal user, String tenantId, String locale) {

    accessPolicy.assertCanView(user, tenantId, sku);
    ProductEntity product = productRepository.load(tenantId, sku);
    return productMapper.toResponse(product, user, locale);
}
```

Hệ thống đang có các hiện tượng:

- User B có thể nhận response đã cache từ request của User A.
- Cùng SKU tồn tại ở hai tenant nhưng nội dung khác nhau.
- Method trả dữ liệu đúng khi MISS, nhưng khi HIT một số check nghiệp vụ không chạy.
- Thay đổi giá từ batch import không làm controller tự invalidate.
- Redis L2 có v43 nhưng một pod vẫn trả Caffeine L1 v41.
- Một loader cũ v42 hoàn tất sau khi hệ thống đã publish v43.
- Pod mới sau deploy có L1 lạnh, source QPS tăng.
- Nhóm chỉ nhìn hit rate 95% và cho rằng cache “rất tốt”.

### 26.1. Câu hỏi

1. Trong method hiện tại, những bước nào có thể bị bỏ qua do `@Cacheable` HIT? Tại sao đó là rủi ro?
2. Vì sao key chỉ có `sku` là sai khi có nhiều tenant và per-user response?
3. Nên cache **ProductEntity**, **immutable ProductSnapshot** hay toàn **ProductResponse**? Hãy nêu điều kiện để chọn.
4. Đề xuất ranh giới hai beans `ProductQueryUseCase` và `CachedProductReader` để auth luôn chạy.
5. Nếu DTO snapshot phụ thuộc locale nhưng không phụ thuộc user, key cần gì? Phần nào nên giữ per-request?
6. Nếu cả hai user cùng có quyền xem snapshot giống nhau, có nhất thiết đưa userId vào key không?
7. Vì sao `this.cachedMethod(...)` từ cùng bean có thể làm cache không hoạt động?
8. Khi nào `@Cacheable` đủ và khi nào nên dùng cache adapter tường minh?
9. Vì sao `CompositeCacheManager` không tự tạo orchestration Caffeine L1 → Redis L2?
10. Nếu Redis L2 chứa snapshot v41 đã cũ 4/5 phút, L1 còn được cấp TTL bao lâu?
11. Khi batch import commit v43, đường invalidation nên dựa vào controller hay event từ domain owner?
12. Ngoài product detail, cache nào có thể cần invalidation khi giá thay đổi?
13. Nếu Loader A v42 hoàn tất sau khi B publish v43, phải bảo vệ gì để không ghi lùi?
14. Nếu Redis TIMEOUT, có thể gán đó là cache MISS và báo hit rate bình thường không?
15. `@Cacheable(sync=true)` bảo vệ được gì và không bảo vệ được gì trên 12 pods?
16. Vì sao việc cache snapshot immutable quan trọng hơn cache JPA entity mutable?
17. Nếu accessPolicy trả DENY trên một hot key, số lần source load có thể là bao nhiêu? Có được phép trả cache HIT cho user đó không?
18. Đề xuất ba integration tests về authorization, key isolation và Spring proxy.
19. Đề xuất bốn fault/race tests về DB commit/invalidation, Redis error, stale refill và cold start.
20. Nêu ít nhất tám metrics để đánh giá thành công, bao gồm cả correctness và performance.

### 26.2. Gợi ý đối chiếu

1. Trên HIT, Spring có thể skip **toàn thân method**, gồm authorization và response mapping; đó là lỗ hổng an toàn.
2. SKU thiếu tenant; response tùy user và locale phải được phân biệt hoặc tách phần cá nhân hóa khỏi cache.
3. Thường cache immutable snapshot với scope rõ; chỉ cache response nếu thực sự shareable và key/Vary tương ứng, không chứa request-only fields.
4. Use case luôn gọi `accessPolicy.assertCanView` trước; sau đó gọi Spring bean cached reader chỉ nạp snapshot khi MISS.
5. Nếu giá trị cached phụ thuộc locale, key phải có locale; nếu locale chỉ dùng ở bước projection, không cần locale trong snapshot key. User-specific fields xử lý sau auth.
6. Không, nếu payload snapshot thực sự giống nhau và auth luôn kiểm tra; đưa userId thừa làm giảm hit rate.
7. Self-invocation bypass proxy trong proxy mode thông thường; tách bean hoặc dùng adapter.
8. Annotation phù hợp cho read đơn giản; adapter khi cần L1/L2, TTL per-entry, version CAS, conditional publish hay complex fallback.
9. Composite chỉ chọn cache theo name từ manager, không tự triển khai per-key multi-tier read-through.
10. **Tối đa khoảng 1 phút**, theo source hard deadline; không reset full 5 phút từ lần copy.
11. Domain event/outbox sau commit, không phụ thuộc request đi qua một controller.
12. Category list, search results, ranking, price summary, facet/aggregate nếu phụ thuộc giá.
13. Conditional publish theo sourceVersion/generation/fencing, hoặc read authoritative/reconciliation theo yêu cầu.
14. Không. ERROR khác MISS; cần riêng metrics và fallback/limiter.
15. Coalesce cùng key trong một JVM/provider hỗ trợ; không tự điều phối 12 pods hoặc limit 50.000 key khác nhau.
16. Immutable snapshot không bị mutate ngoài cache API, dễ version/serialize và giảm lazy object graph.
17. Không cần load nguồn vì DENY xảy ra trước reader; tuyệt đối không trả cached payload cho user không có quyền.
18. Hai HIT nhưng auth gọi hai lần; cùng SKU khác tenant không chung entry; test qua ApplicationContext phát hiện proxy/self-invocation.
19. Event trễ/replay, Redis timeout, v42 hoàn tất sau v43, rolling deploy L1 cold + origin limiter.
20. Auth denies, cache L1/L2 hits/misses/errors, origin QPS, source p99, API p95/p99, heap/GC, stale served/version regression, invalidation lag, TTL/deadline violations, cache put/evict errors.

## Ghi nhớ

**Đặt cache ở ranh giới dịch vụ phù hợp nghĩa là chỉ cho phép bỏ qua đúng phần công việc có thể tái sử dụng.** Trong nhiều ứng dụng Spring, lựa chọn tốt là **query service hoặc cache adapter sở hữu immutable read model**, còn application use case vẫn chạy **authorization, quota, audit và per-request business checks** trên mọi lời gọi. `@Cacheable` có thể skip toàn bộ method body khi HIT; vì vậy không đặt kiểm tra bắt buộc vào body đó. Dùng **key/scope ổn định**, test Spring proxy, version/deadline nguồn và invalidation theo domain owner. Với Caffeine L1 và Redis L2, cần protocol read-through, remaining TTL, distributed invalidation và chống stale refill; `CompositeCacheManager` hoặc một vài annotation không tự tạo consistency phân tán. Hãy đánh giá ranh giới cache theo **correctness/security trước**, rồi đến hit rate, origin QPS, p95/p99, heap/GC và chi phí vận hành — không đánh đổi đúng dữ liệu chỉ để giảm thêm một lời gọi nguồn.
