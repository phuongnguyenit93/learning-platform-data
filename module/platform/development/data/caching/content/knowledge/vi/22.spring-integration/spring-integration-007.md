# Xử lý lỗi qua CacheErrorHandler theo yêu cầu nghiệp vụ

> **Module:** DATA_CACHING · **Chương:** Tích hợp Spring
>
> Spring Cache giúp ứng dụng dùng cache qua `@Cacheable`, `@CachePut` và `@CacheEvict`, nhưng Redis timeout, lỗi serializer, mất kết nối hoặc cache provider bị quá tải vẫn có thể làm request thất bại. `CacheErrorHandler` cho phép can thiệp khi **một thao tác cache** phát sinh lỗi runtime: nên bỏ qua lỗi và tiếp tục đường nghiệp vụ (**fail-open**) hay cho lỗi lan lên để chặn hoặc xử lý riêng (**fail-closed**)? Câu trả lời không nằm ở câu lệnh `try/catch` mà ở **hợp đồng nghiệp vụ, nguồn dữ liệu có thẩm quyền, yêu cầu độ mới, khả năng phục hồi và tải nguồn**. Bài học xây chính sách theo từng thao tác và từng cache name, ví dụ Java/Spring, phương pháp kiểm thử và vận hành với Caffeine, Redis.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Mô tả vai trò của `CacheErrorHandler` trong Spring Cache và phân biệt nó với exception từ **method nghiệp vụ**, **cache loader**, **key SpEL**, **database** hay **Redis driver** bên ngoài tầng Spring Cache.
2. Giải thích bốn callback `handleCacheGetError`, `handleCachePutError`, `handleCacheEvictError` và `handleCacheClearError` với ngữ cảnh cache name, key, value, exception.
3. Quyết định **fail-open hay fail-closed** theo API/hạng mục dữ liệu, không áp dụng một luật “cache luôn không quan trọng” cho mọi trường hợp.
4. Tạo `CacheErrorHandler` tùy chỉnh, đăng ký qua `CachingConfigurer` và kiểm tra lời gọi `@Cacheable`/`@CachePut`/`@CacheEvict` đi qua Spring proxy.
5. Xử lý riêng lỗi GET, PUT, evict một key và clear cả vùng; phân biệt cache miss, lỗi cache, NotFound nguồn và timeout DB.
6. Tránh hiểu nhầm rằng nuốt lỗi eviction sau DB commit đã đảm bảo cache nhất quán, hoặc ném exception có thể rollback giao dịch đã commit.
7. Thiết kế timeout, retry budget, source bulkhead, circuit breaker và metrics để lỗi Redis không gây thác tải lên database.
8. Kiểm thử lỗi bằng cache provider giả lỗi, test transaction/outbox và bảo vệ freshness trên nhiều JVM với Caffeine L1/Redis L2.

## 2. Cache là bản sao; nghiệp vụ mới quyết định chính sách lỗi

Trong đường đọc cache-aside:

~~~mermaid
flowchart TD
    A["Request đọc product card"] --> B["Kiểm tra auth + key scope"]
    B --> C{"@Cacheable hỏi CacheManager"}
    C -->|Hit hợp lệ| D["Trả cache value"]
    C -->|Miss| E["Gọi repository/DB"]
    C -->|Cache GET error| F{"CacheErrorHandler policy"}
    F -->|Fail-open| E
    F -->|Throw/fail-closed| U["Lỗi hoặc service-level fallback an toàn"]
    E -->|Found| G["Cache PUT thử lưu kết quả"]
    G -->|OK| H["Trả source value"]
    G -->|Cache PUT error| I{"Error handler policy"}
    I -->|Best-effort| H
    I -->|Throw| U
    E -->|Authoritative NotFound| N["NotFound theo hợp đồng"]
    E -->|DB error| U
~~~

**Sơ đồ là đường đi điển hình khi dùng `@Cacheable` không đồng bộ đặc biệt**; hành vi thật còn phụ thuộc provider, version và operation. Với `sync=true`/`Cache.get(key, Callable)`, phải kiểm tra code path cụ thể vì một số lỗi loader có semantics khác và không phải mọi lỗi đều được chuyển thành “miss rồi chạy method”.

### 2.1. Ba trạng thái phải tách biệt

| Trạng thái | Ý nghĩa | Hành vi đúng |
| --- | --- | --- |
| **Cache miss** | Cache đã được hỏi thành công nhưng không có entry | Tải nguồn, có thể ghi cache nếu Found |
| **Cache error** | Không xác minh được entry do Redis/Caffeine/provider lỗi | Theo chính sách fail-open/fail-closed; **không kết luận NotFound** |
| **Authoritative NotFound** | Nguồn đủ thẩm quyền xác nhận không tồn tại | Có thể trả 404/negative-cache nếu scope/TTL cho phép |

Redis timeout **không phải** Redis `nil`; Redis `nil` cũng **không đủ** để kết luận database không có entity. Nếu code catch mọi `Exception` và trả `Optional.empty()`, ứng dụng có thể biến lỗi cache/DB thành 404 rồi cache tiếp kết quả âm sai.

### 2.2. Một bảng quyết định nghiệp vụ

| Trường hợp | Vai trò cache | Khi cache lỗi | Điều bắt buộc |
| --- | --- | --- | --- |
| Card danh mục công khai | Tối ưu latency, nguồn DB còn sẵn | **Có thể fail-open GET/PUT** và đọc nguồn | Timeout nguồn, giới hạn QPS, stale budget |
| Gợi ý/tìm kiếm có thể thiếu phần | Tối ưu, API cho phép degraded result | Có thể bỏ cache và trả partial theo hợp đồng | Không giả vờ đầy đủ khi thực tế thiếu dữ liệu |
| Quyết định cấp quyền | Nhạy cảm, yêu cầu revocation | **Không được mặc định fail-open thành allow** | Check quyền ở nguồn đáng tin hoặc fail closed |
| Giá cuối/giữ tồn kho | Quyết định giao dịch | Cache không được là căn cứ cuối | Transaction/conditional update tại nguồn |
| Redis dùng làm idempotency/lock/coordination | Có side effect và tính duy nhất | **Không nuốt lỗi để tiếp tục mù quáng** | Idempotency, fencing, durability phù hợp |
| Evict sau khi DB commit | Phục hồi độ mới bản sao | Có thể cần outbox/retry/alert, không chỉ swallow | Không được tuyên bố DB rollback nếu đã commit |

“Fail-open” trong **đọc cache** nghĩa là cho phép bỏ qua lớp tối ưu hóa và **thử đọc nguồn đúng hợp đồng**; nó **không** có nghĩa bỏ qua kiểm tra quyền hoặc trả dữ liệu stale vô điều kiện. “Fail-closed” có thể nghĩa là trả lỗi có kiểm soát, hoặc chuyển sang đường đọc nguồn mạnh; miễn là không tiếp tục quyết định trên thông tin chưa được xác minh.

## 3. CacheErrorHandler nằm ở lớp nào?

Spring Cache dùng một abstraction `Cache` (`get`, `put`, `evict`, `clear`). Khi lời gọi cache **bị ném `RuntimeException`** trong các đường mà Spring Cache error handler bao phủ, framework chuyển lỗi đến `CacheErrorHandler` được cấu hình.

~~~mermaid
flowchart LR
    S["Spring Cache AOP interceptor"] --> O["Cache operation"]
    O --> P["Cache provider Caffeine / Redis"]
    P -->|RuntimeException| H["CacheErrorHandler"]
    H -->|Return normally| R["Framework tiếp tục theo đường operation"]
    H -->|Throw| E["Exception propagate"]
~~~

`CacheErrorHandler` **không** là global exception handler cho toàn Spring Boot:

- Nó không tự xử lý exception do **repository/DB** ném trong business method.
- Nó không phải bộ lọc bắt mọi exception của **SpEL key evaluation**, cache name resolution hay tạo bean.
- Nó không thay `@ControllerAdvice`/service error mapping của HTTP API.
- Nó không bắt được lỗi cache khi application gọi Redis trực tiếp bằng `RedisTemplate` **ngoài** đường `@Cacheable`/`@CacheEvict`, trừ khi ứng dụng tự bọc đường gọi đó.
- Lỗi loader bên trong `Cache.get(key, Callable)` có thể được provider đóng gói thành `Cache.ValueRetrievalException` hoặc ném theo cách khác; đừng nuốt lỗi nghiệp vụ bằng chính sách “mọi cache exception đều bỏ qua”.
- Với nhiều cache names, invocation có thể sử dụng nhiều cache provider; không mặc định một handler callback đủ chứng minh tất cả đã cập nhật nguyên tử.

### 3.1. Bốn callback chính

~~~java
package org.springframework.cache.interceptor;

public interface CacheErrorHandler {
    void handleCacheGetError(
            RuntimeException exception,
            org.springframework.cache.Cache cache,
            Object key);

    void handleCachePutError(
            RuntimeException exception,
            org.springframework.cache.Cache cache,
            Object key,
            Object value);

    void handleCacheEvictError(
            RuntimeException exception,
            org.springframework.cache.Cache cache,
            Object key);

    void handleCacheClearError(
            RuntimeException exception,
            org.springframework.cache.Cache cache);
}
~~~

Đây là **chữ ký API minh họa**, không phải mã được yêu cầu tạo trong project; ứng dụng cần `implements CacheErrorHandler` của Spring, không tự khai báo lại interface cùng package.

| Callback | Tình huống thường gặp | Điều gì xảy ra nếu handler return? |
| --- | --- | --- |
| `handleCacheGetError` | `@Cacheable` đọc Redis bị timeout | Ở đường tra thường, Spring có thể xem như miss và chạy method |
| `handleCachePutError` | Lưu kết quả `@Cacheable`/`@CachePut` thất bại | Lỗi cache bị bỏ qua ở đường được bao phủ, value nguồn có thể vẫn được trả |
| `handleCacheEvictError` | `@CacheEvict(key=...)` không xóa được | Method/luồng có thể hoàn tất nhưng **entry cũ vẫn tồn tại** |
| `handleCacheClearError` | `@CacheEvict(allEntries=true)` lỗi clear | Một phần/toàn bộ vùng có thể còn value, tùy provider và lỗi |

Không nên dựa vào “handler return là chắc chắn cache không đổi”: lỗi timeout có thể xảy ra **sau khi Redis đã thực hiện thao tác nhưng trước khi trả ACK**. Với GET, outcome thường dễ xử lý bằng đọc nguồn; với PUT/EVICT/CLEAR, cần xét race, idempotency và độ mới.

### 3.2. Mặc định là gì?

Nếu không cài chính sách riêng, Spring Cache thường dùng `SimpleCacheErrorHandler`: **ném tiếp** exception của cache operation. Nhờ đó lỗi không bị giấu, nhưng với cache chỉ là tối ưu hóa, Redis outage có thể làm API đọc vốn có DB khỏe bị lỗi dây chuyền. Tùy business, nên có chiến lược phân nhóm thay vì luôn dùng default hoặc luôn swallow.

## 4. Failure modes: hiểu nguyên nhân trước khi trả lời

| Nguyên nhân | GET | PUT | EVICT/CLEAR | Chiến lược khởi đầu |
| --- | --- | --- | --- | --- |
| Redis TCP/connect timeout | Không biết key có value hay không | Không chắc lệnh đã thực thi | Không chắc entry còn tồn tại | Bounded deadline; fallback read nếu an toàn; ghi cần reconcile |
| Redis primary failover/`MOVED` | Route cũ; client nên refresh topology | Write có outcome ambiguous | Delete/clear có thể fail một phần | Dùng cluster-aware client, retry replay-safe có giới hạn |
| Redis overloaded/connection pool cạn | Lỗi truy cập cache tăng | Ghi cache chậm | Eviction chậm | Bulkhead, backoff, load shedding, quan sát nguồn |
| Serializer/codec không tương thích | Decode value fail | Encode/serialize value fail | Key conversion/prefix có thể lệch | Alert cấu hình; không retry vô hạn cùng payload lỗi |
| Caffeine local lỗi bất thường | Có thể là bug/config/loader path | Có thể throw | Rare, nhưng có thể xảy ra | Không mặc định coi mọi lỗi là network transient |
| Cache region/key sai | Cache hit/miss bất thường, có thể không exception | Viết nhầm key/region | Xóa không trúng | Test key/cacheManager cùng reader; error handler không sửa key sai |
| DB source lỗi trong loader | Business source không sẵn | — | — | **Không** gọi đây là lỗi cache đơn thuần; policy nguồn riêng |

Quan trọng nhất: **phân loại operation và nghiệp vụ trước khi quyết định xử lý exception**. Một cơ chế “Redis lỗi thì log rồi return” cho cả GET/PUT/EVICT/CLEAR có thể giảm 500 nhất thời nhưng âm thầm cho phép cache cũ tồn tại sau commit.

## 5. Thiết kế chính sách theo cache name và thao tác

`CacheErrorHandler` nhận **cache, key, value và exception** chứ không có một tham số “nghiệp vụ hiện tại là thanh toán hay hiển thị”. Vì thế không nên đọc ngầm trạng thái người dùng từ `ThreadLocal` hoặc đoán mức rủi ro từ tên HTTP endpoint. Hãy **phân loại cache name/owner rõ ràng**:

~~~text
publicProductCards     -> best-effort GET/PUT; source DB vẫn là authority
publicSuggestions      -> best-effort GET/PUT; có degraded API contract
permissionDecisions    -> không bỏ qua lỗi để trả "được phép"
checkoutQuotes         -> không dùng cached quote làm giá commit
idempotencyMarkers     -> không coi lỗi Redis là cache miss an toàn
mutationInvalidations  -> theo outbox/reconciliation, không nuốt tùy tiện
~~~

### 5.1. Ma trận theo cache operation

| Operation | Best-effort catalog | Dữ liệu nhạy/đòi tính mới mạnh | Lý do |
| --- | --- | --- | --- |
| GET bị lỗi | Có thể **swallow để load source** nếu còn budget | Throw hoặc đọc nguồn có kiểm soát theo hợp đồng | Không thể chứng minh value cache đúng/chưa đổi |
| PUT bị lỗi | Có thể **swallow**, vẫn trả kết quả source | Throw/alert tùy cách cache ảnh hưởng invariants | Cache fill là tối ưu hóa nhưng đôi khi là một bước giao thức |
| EVICT một key bị lỗi | Không mặc định swallow; cần TTL + retry/outbox đã thiết kế | Thường coi là sự cố correctness cần xử lý | Có thể tiếp tục trả snapshot cũ sau UPDATE/DELETE |
| CLEAR cả vùng bị lỗi | Không mặc định swallow | Thường escalate/reconcile nghiêm ngặt | Có thể chỉ clear một phần, để lại nhiều snapshot cũ |

Chính sách nên **fail closed theo mặc định** đối với cache name chưa phân loại, và chỉ mở cho nhóm đã phân tích business. Một config mới dùng cache name `paymentAuthorization` không nên tự được hưởng “Redis lỗi thì bỏ qua” chỉ vì developer quên đăng ký policy.

### 5.2. Fail-open GET không phải fail-open nghiệp vụ

~~~text
@Cacheable GET lỗi
  -> bỏ qua lỗi cache
  -> gọi method đọc DB/API nguồn
  -> nếu nguồn xác nhận Found: trả Found
  -> nếu nguồn xác nhận Missing: trả NotFound
  -> nếu nguồn timeout: trả lỗi hoặc fallback theo contract nguồn
~~~

Nếu business method trả `null` để biểu thị lỗi DB, Spring có thể coi nó như kết quả hợp lệ hoặc provider có thể cache null sentinel. **Repository phải phân biệt authoritative NotFound và unavailable**, không bắt mọi exception rồi trả `Optional.empty()`.

### 5.3. Retry theo operation, không chỉ loại exception

- GET cache: retry một số lỗi kết nối có thể hợp lý nếu còn deadline và driver hỗ trợ; nếu quá ngân sách, fallback nguồn.
- PUT cache: nếu chỉ là bản sao derived, thường có thể **bỏ cache write lỗi**; retry muộn có thể ghi đè revision mới hoặc kéo dài TTL stale.
- EVICT cache: retry có thể an toàn đối với mục tiêu “entry vắng”, nhưng khi writer khác vừa ghi lại value mới, `DEL` retry muộn có thể tạo thêm miss; quan trọng hơn, thiếu invalidate làm stale.
- Counter, lock, queue, idempotency keys: **không áp fail-open đọc cache thông thường**; những thao tác này có side effect và yêu cầu replay/fencing riêng.

CacheErrorHandler **không tự cung cấp retry, circuit breaker, fencing hay outbox**. Nó chỉ là nơi quyết định lỗi provider có tiếp tục lan lên qua Spring caching advice hay không. Retry/transient classification nên thực hiện trong tầng có deadline rõ và biết operation có replay-safe.

## 6. Ví dụ CacheErrorHandler: chỉ nới cho cache read/write best-effort

Mẫu dưới chọn **allowlist** cho các cache chỉ tối ưu hóa đọc UI. Nó mặc định cho lỗi EVICT/CLEAR lan lên để không âm thầm giấu sự cố invalidation. Để ứng dụng production xử lý lỗi sau commit đúng nghĩa, cần thêm quy trình outbox/reconciliation ở mục 10.

### 6.1. Telemetry không ghi lộ cache key

~~~java
// CacheFailureTelemetry.java
public interface CacheFailureTelemetry {
    void record(
            String cacheName,
            String operation,
            String exceptionType);
}
~~~

~~~java
// LogCacheFailureTelemetry.java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.stereotype.Component;

@Component
public final class LogCacheFailureTelemetry
        implements CacheFailureTelemetry {
    private static final Logger log =
            LoggerFactory.getLogger(LogCacheFailureTelemetry.class);

    @Override
    public void record(
            String cacheName,
            String operation,
            String exceptionType) {
        // Ví dụ: thực tế nên dùng metric counter hữu hạn nhãn,
        // log sampling, trace IDs, alerting theo tỷ lệ lỗi.
        log.warn("Cache operation failed cache={} op={} type={}",
                cacheName, operation, exceptionType);
    }
}
~~~

Đừng log raw key hoặc serialized value: chúng có thể chứa tenant, user, token hoặc dữ liệu cá nhân. Đừng dùng key làm label Prometheus/Micrometer vì key cardinality có thể lên tới hàng triệu.

### 6.2. Chính sách xử lý bốn callback

~~~java
// BusinessCacheErrorHandler.java
import java.util.Set;
import org.springframework.cache.Cache;
import org.springframework.cache.interceptor.CacheErrorHandler;

public final class BusinessCacheErrorHandler
        implements CacheErrorHandler {

    private static final Set<String> BEST_EFFORT = Set.of(
            "publicProductCards",
            "publicSuggestions");

    private final CacheFailureTelemetry telemetry;

    public BusinessCacheErrorHandler(CacheFailureTelemetry telemetry) {
        this.telemetry = telemetry;
    }

    private void report(
            String op, Cache cache, RuntimeException error) {
        telemetry.record(
                cache.getName(),
                op,
                error.getClass().getSimpleName());
    }

    @Override
    public void handleCacheGetError(
            RuntimeException error, Cache cache, Object key) {
        report("get", cache, error);
        if (BEST_EFFORT.contains(cache.getName())) {
            // Fail-open: để Spring thử đường method/source
            // theo hành vi của operation hiện tại.
            return;
        }
        throw error;
    }

    @Override
    public void handleCachePutError(
            RuntimeException error, Cache cache,
            Object key, Object value) {
        report("put", cache, error);
        if (BEST_EFFORT.contains(cache.getName())) {
            // Cache fill không phải giao dịch nghiệp vụ.
            return;
        }
        throw error;
    }

    @Override
    public void handleCacheEvictError(
            RuntimeException error, Cache cache, Object key) {
        report("evict", cache, error);
        // Mặc định không âm thầm bỏ qua stale invalidation.
        throw error;
    }

    @Override
    public void handleCacheClearError(
            RuntimeException error, Cache cache) {
        report("clear", cache, error);
        // Có thể chỉ xóa được một phần vùng.
        throw error;
    }
}
~~~

**Đọc kỹ trade-off:** Mã cho lỗi eviction/clear lan lên **không chứng minh DB đã rollback**. Nếu một method vừa commit DB rồi eviction Redis timeout, ngoại lệ có thể khiến HTTP trả 500 dù business write đã hoàn tất. Đây là cơ chế **phát hiện lỗi, không phải giao thức phục hồi**, và business command phải có idempotency/transaction result handling. Các ví dụ after-commit/outbox sẽ làm rõ.

**Đừng dùng allowlist này để bảo vệ dữ liệu nhạy:** tên `publicProductCards` được chọn để thể hiện nguồn có thẩm quyền và policy stale đã được duyệt; ứng dụng thật cần quản lý danh mục chính sách bằng config/version review và test.

### 6.3. Đăng ký qua CachingConfigurer

~~~java
// CachingErrorConfiguration.java
import org.springframework.cache.annotation.CachingConfigurer;
import org.springframework.cache.annotation.EnableCaching;
import org.springframework.cache.interceptor.CacheErrorHandler;
import org.springframework.context.annotation.Configuration;

@Configuration
@EnableCaching
public class CachingErrorConfiguration
        implements CachingConfigurer {
    private final CacheFailureTelemetry telemetry;

    public CachingErrorConfiguration(
            CacheFailureTelemetry telemetry) {
        this.telemetry = telemetry;
    }

    @Override
    public CacheErrorHandler errorHandler() {
        return new BusinessCacheErrorHandler(telemetry);
    }
}
~~~

Spring dùng error handler được cung cấp bởi caching configuration cho những cache operations tương ứng. Một bean `CacheErrorHandler` thông thường **không nhất thiết tự được lấy làm handler** nếu caching infrastructure không được cấu hình để sử dụng; vì vậy dùng `CachingConfigurer#errorHandler` là cách minh họa rõ ràng. Nếu có nhiều `CachingConfigurer` hoặc nhiều cache managers, cần kiểm tra cấu hình bootstrap của Spring phiên bản đang dùng, không giả định precedence.

### 6.4. Cấu hình Redis hay Caffeine vẫn tách biệt

`CachingConfigurer#errorHandler` xác định **xử lý lỗi**, không tạo cache store hoặc TTL. Ứng dụng vẫn phải có `CacheManager`, ví dụ:

~~~text
publicProductCards -> RedisCacheManager (TTL ngắn)
publicSuggestions  -> CaffeineCacheManager (size/expiry bound)
permissionDecisions -> không dùng annotation cache làm
                       nguồn quyết định quyền
~~~

Với nhiều managers, chỉ định `cacheManager`/`cacheResolver` ở operation hoặc cấu hình routing phù hợp. Cùng một cache name trên Redis và Caffeine **không mặc nhiên tạo cache L1/L2**. Tránh chỉ chọn policy lỗi theo tên trong khi một tên cache được dùng cho hai loại dữ liệu có độ nhạy khác nhau.

## 7. Trên @Cacheable: lỗi GET khác lỗi repository

### 7.1. Một đường đọc chỉ dùng cache làm tối ưu

~~~java
// ProductKey.java
public record ProductKey(
        long tenantId, long productId, String locale) {}

// ProductCard.java
public record ProductCard(
        long tenantId, long productId,
        String locale, long revision, String title) {}
~~~

~~~java
// ProductRepository.java
import java.util.Optional;

public interface ProductRepository {
    // empty chỉ khi primary xác nhận không tồn tại.
    // Timeout/500 phải throw, không biến thành empty.
    Optional<ProductCard> findFromPrimary(ProductKey key);
}
~~~

~~~java
// PublicProductReader.java
import org.springframework.cache.annotation.Cacheable;
import org.springframework.stereotype.Service;

@Service
public final class PublicProductReader {
    private final ProductRepository repository;

    public PublicProductReader(ProductRepository repository) {
        this.repository = repository;
    }

    @Cacheable(
        cacheNames = "publicProductCards",
        key = "#p0.tenantId() + ':' + #p0.productId() + ':' + #p0.locale()",
        unless = "#result == null"
    )
    public ProductCard find(ProductKey key) {
        // Auth, tenant verification, validation phải ở
        // boundary chạy trên cả hit và miss.
        return repository.findFromPrimary(key).orElse(null);
    }
}
~~~

Khi Redis GET lỗi và `BusinessCacheErrorHandler` **return bình thường** trong `handleCacheGetError`, đường tra cache thông thường của Spring có thể tiếp tục như **miss** và gọi repository. Nếu repository trả Found, framework còn thử `put`; khi Redis vẫn lỗi, handler cũng có thể bỏ qua cache PUT của `publicProductCards` để trả result từ nguồn.

Không được suy ra fail-open GET nghĩa là **GET đã hoàn thành không lỗi ở Redis**. Đó là một quyết định **cho phép request tiếp tục mà không tin cache**. Nếu database không khả dụng, ứng dụng vẫn phải phản hồi lỗi nguồn; handler không được tự tạo một DTO giả.

### 7.2. @Cacheable(sync=true) cần kiểm tra riêng

~~~java
@Cacheable(
    cacheNames = "publicProductCards",
    key = "#p0",
    sync = true
)
public ProductCard find(String productId) {
    return repository.findById(productId);
}
~~~

Với `sync=true`, Spring có thể dùng `Cache.get(key, Callable)` của provider để phối hợp loader. Lỗi do **cache operation** và lỗi do **valueLoader** có thể được ném/đóng gói khác nhau; một số implementation trả `null` sau khi error handler bỏ qua lỗi, mà không chạy lại loader theo đúng cùng ngữ nghĩa như non-sync path. Vì vậy **không suy “swallow GET error = chắc chắn fallback DB” cho mọi `sync=true`/cache provider**.

Hãy chạy integration test trên đúng Spring + Caffeine/Redis version và mô phỏng hai trường hợp:

1. Lỗi cache GET/truy cập provider **trước khi loader chạy**.
2. Loader đã chạy nhưng **repository ném lỗi**, hoặc provider thất bại sau một phần công việc.

Nếu cần bảo đảm fallback độc lập với implementation path, đặt orchestration `L1 → L2 → DB` trong service rõ ràng với deadline/bulkhead và kiểm thử, thay vì dựa hoàn toàn vào một annotation.

### 7.3. Key và authorization không được bỏ qua khi hit

Một cached `ProductCard` cho tenant 42 không được trả cho tenant 84 có cùng `productId=982`. Khi cache hit, **method body không chạy**, nên kiểm tra quyền bên trong `find` không bảo vệ đủ. Endpoint/service wrapper phải xác minh principal, scope và quyền trước proxy lookup; key của reader/writer phải nhất quán về tenant, locale, visibility.

### 7.4. Không dùng cached value cũ để “cứu” mọi request

Khi Redis lỗi, một L1 Caffeine ở JVM có thể còn entry rev 41, DB đã rev 42. Quyết định có phục vụ stale hay không phụ thuộc hard age, minimum revision và use case. Với trang danh mục có giới hạn stale, có thể dùng degraded read rõ. Với quyền bị thu hồi hoặc giao dịch tiền, cần kiểm tra tại nguồn đủ mạnh hoặc fail closed.

## 8. @CachePut: business method thành công nhưng cache write lỗi

`@CachePut` **luôn gọi method** rồi cố gắng lưu result vào cache theo key, khác `@Cacheable` có thể bỏ qua method khi hit.

~~~java
@CachePut(
    cacheNames = "publicProductCards",
    key = "#p0.tenantId() + ':' + #p0.productId() + ':' + #p0.locale()"
)
public ProductCard recalculateCard(ProductKey key) {
    return repository.recalculateFromPrimary(key);
}
~~~

Nếu repository tính ra một `ProductCard` đúng rồi cache PUT Redis lỗi, policy best-effort có thể **bỏ qua lỗi lưu cache** và trả value nguồn. Giá trị đã tính **không cần** được Redis chấp nhận mới trở thành đúng theo nghiệp vụ hiển thị. Nhưng kết luận này chỉ đúng khi cache là bản sao có thể xây lại.

### 8.1. PUT lỗi sau khi Redis đã thực thi

~~~text
t0  Writer A gửi SET cache rev41.
t1  Redis thực thi SET nhưng response mất.
t2  Spring nhận timeout -> handleCachePutError(...)
t3  Writer B đã đặt cache rev42.
t4  Một retry muộn từ A SET lại rev41.
~~~

**Nuốt lỗi** ở t2 không xóa cache state đã được ghi; **retry muộn** ở t4 có thể ghi lùi revision. Với derived cache, thường tránh service-level retry mù cho `SET` sau khi kết quả không chắc chắn; nếu retry thì dùng revision/epoch/conditional update theo giao thức đã kiểm chứng.

### 8.2. @CachePut sau method có @Transactional

Nếu method vừa ghi DB vừa `@CachePut`, thứ tự cache advice so với transaction advice có thể khiến cache nhìn thấy value **trước DB commit**. DB rollback sau đó sẽ khiến cache chứa trạng thái không được chấp nhận. `CacheErrorHandler` **không sửa được lỗi thứ tự**. Tách transaction boundary, dùng callback sau commit hoặc transaction-aware cache policy như mục 10.

### 8.3. Không giấu lỗi serialize thuộc loại permanent

Redis serializer không hỗ trợ một field DTO mới hoặc có schema version mismatch. Lỗi PUT sẽ xảy ra **liên tục**; một policy swallow vĩnh viễn có thể làm hit rate giảm về 0 mà không ai biết. Bắt buộc ghi metric/alert theo loại lỗi, có dashboard và thang escalation; không retry vô hạn với cùng payload lỗi.

## 9. @CacheEvict và allEntries: vì sao không thể “nuốt hết lỗi”

### 9.1. Evict một key sau mutation

~~~java
@CacheEvict(
    cacheNames = "publicProductCards",
    key = "#p0.tenantId() + ':' + #p0.productId() + ':' + #p0.locale()"
)
public void evictAfterUpdate(ProductKey key) {
    // Chỉ gọi qua Spring proxy sau khi DB commit.
}
~~~

Nếu `cache.evict(key)` ném lỗi, handler có thể:

- **Throw**: bảo đảm lỗi được phát hiện, nhưng nếu DB đã commit, response lỗi không có nghĩa DB đã rollback.
- **Return**: không làm client thấy lỗi cache, nhưng entry cũ có thể còn và tiếp tục được trả; chỉ được chấp nhận khi có hợp đồng stale rõ và cơ chế retry/reconciliation/TTL đủ mạnh.

### 9.2. Clear toàn vùng còn khó hơn

~~~java
@CacheEvict(
    cacheNames = "publicProductCards",
    allEntries = true
)
public void publishNewCatalogEpoch() {
    // Caller phải tổ chức publish/commit trước cache clear.
}
~~~

Một Redis CacheManager có thể xóa vùng theo prefix/pattern với cơ chế duyệt key, chẳng hạn `KEYS` hoặc `SCAN` tùy cache writer/configuration. Trong Redis Cluster, key nằm trên nhiều primary; clear có thể **không hoàn tất nguyên tử**. CacheErrorHandler có thể thấy error nhưng không biết chính xác **key nào đã bị xóa** và key nào còn lại.

**Không dùng `allEntries=true` như một transaction hay cách xóa theo tenant**. Nếu cache name chứa nhiều tenant, clear là toàn vùng của manager được chọn, không chỉ tenant đang ghi. Việc clear khi traffic cao còn tạo miss storm làm DB QPS tăng mạnh.

### 9.3. Evict lỗi trong multi-cache operation

~~~java
@org.springframework.cache.annotation.Caching(evict = {
    @CacheEvict(cacheNames = "publicProductCards", key = "#p0"),
    @CacheEvict(cacheNames = "publicCatalogSummary", allEntries = true)
})
public void invalidateDependentCaches(String key) {
    // Hai cache names có thể cần hai thao tác.
}
~~~

Không có transaction nguyên tử đa cache name/provider tự động. Nếu xóa card thành công rồi clear summary lỗi, hệ thống có thể phục vụ **một phần revision mới, một phần revision cũ**. Handler không tự rollback eviction trước đó. Cần lên danh sách dependencies, retry theo từng vùng, event/outbox với revision và đo độ trễ hội tụ.

### 9.4. Một lần xóa thành công vẫn có thể bị repopulate bản cũ

~~~mermaid
sequenceDiagram
    participant R as Reader
    participant D as DB
    participant W as Writer
    participant C as Cache
    R->>C: miss K
    R->>D: SELECT K
    D-->>R: revision 41
    W->>D: UPDATE và COMMIT revision 42
    W->>C: @CacheEvict(K)
    C-->>W: success
    R->>C: PUT K=revision 41
    Note over C: Cache lại chứa bản cũ sau eviction
~~~

Đây là **stale repopulation**, không phải lỗi provider, nên `CacheErrorHandler` có thể **không nhận callback nào cả**. Nếu nghiệp vụ chỉ chấp nhận eventual stale ngắn, TTL/hard stale age có thể là một phần chính sách; nếu cần bảo đảm mạnh, cần source revision/epoch/fence hoặc đường read có transaction đúng mức. `sync=true` chỉ coalesce loader cùng key trong phạm vi provider, **không tạo giao dịch DB–cache**.

## 10. Transaction boundary, AFTER_COMMIT và lỗi cache sau khi đã ghi DB

Nguyên tắc: **kết quả transaction nguồn** và **kết quả cập nhật cache** là hai sự kiện khác nhau.

~~~text
DB transaction:
    BEGIN
    UPDATE product revision 41 -> 42
    COMMIT                    <-- business write success

Sau commit:
    invalidate Redis/Caffeine key
    [có thể success, error hoặc outcome unknown]
~~~

Một `@Transactional` và `@CacheEvict` gắn cùng method **không mặc nhiên** bảo đảm eviction chạy sau DB commit: các interceptor có thứ tự riêng. Nếu evict trước commit, reader có thể miss và nạp bản cũ, rồi source mới commit. Nếu cache put trước commit, DB rollback có thể để lại value chưa từng được chấp nhận.

### 10.1. Giải pháp với bean transaction riêng

~~~java
// ProductTransactionalWriter.java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class ProductTransactionalWriter {
    private final ProductRepository repository;

    public ProductTransactionalWriter(ProductRepository repository) {
        this.repository = repository;
    }

    @Transactional
    public ProductCard rename(ProductKey key, String title) {
        return repository.updateAndReturnNewRevision(key, title);
    }
}
~~~

~~~java
// ProductWriteFacade.java
import org.springframework.cache.annotation.CacheEvict;
import org.springframework.stereotype.Service;

@Service
public class ProductWriteFacade {
    private final ProductTransactionalWriter writer;

    public ProductWriteFacade(ProductTransactionalWriter writer) {
        this.writer = writer;
    }

    @CacheEvict(
        cacheNames = "publicProductCards",
        key = "#p0.tenantId() + ':' + #p0.productId() + ':' + #p0.locale()"
    )
    public ProductCard rename(ProductKey key, String title) {
        // Writer là một bean khác: transactional proxy commit
        // trước khi lời gọi này hoàn tất bình thường.
        return writer.rename(key, title);
    }
}
~~~

Giả định `ProductRepository.updateAndReturnNewRevision` là method nghiệp vụ đã được triển khai theo DB/transaction, không phải API của Spring Cache. Cách tách bean khiến ranh giới **transaction của writer** hoàn tất trước khi façade return trong trường hợp đơn giản. Nhưng vẫn có khả năng **crash sau COMMIT và trước cache eviction**, và lỗi eviction vẫn có thể làm façade ném exception dù DB đã ghi xong.

### 10.2. Đăng ký invalidation sau commit bằng event

~~~java
// ProductChanged.java
public record ProductChanged(ProductKey key, long revision) {}
~~~

~~~java
// ProductCommandService.java
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public final class ProductCommandService {
    private final ProductRepository repository;
    private final ApplicationEventPublisher events;

    public ProductCommandService(
            ProductRepository repository,
            ApplicationEventPublisher events) {
        this.repository = repository;
        this.events = events;
    }

    @Transactional
    public ProductCard rename(ProductKey key, String title) {
        ProductCard saved =
                repository.updateAndReturnNewRevision(key, title);
        events.publishEvent(
                new ProductChanged(key, saved.revision()));
        return saved;
    }
}
~~~

~~~java
// ProductAfterCommitListener.java
import org.springframework.stereotype.Component;
import org.springframework.transaction.event.TransactionPhase;
import org.springframework.transaction.event.TransactionalEventListener;

@Component
public final class ProductAfterCommitListener {
    private final PublicProductCacheInvalidator invalidator;

    public ProductAfterCommitListener(
            PublicProductCacheInvalidator invalidator) {
        this.invalidator = invalidator;
    }

    @TransactionalEventListener(
            phase = TransactionPhase.AFTER_COMMIT
    )
    public void onChanged(ProductChanged changed) {
        invalidator.evict(changed.key());
    }
}
~~~

~~~java
// PublicProductCacheInvalidator.java
import org.springframework.cache.annotation.CacheEvict;
import org.springframework.stereotype.Service;

@Service
public final class PublicProductCacheInvalidator {
    @CacheEvict(
        cacheNames = "publicProductCards",
        key = "#p0.tenantId() + ':' + #p0.productId() + ':' + #p0.locale()"
    )
    public void evict(ProductKey key) {
        // Listener gọi bean khác -> đi qua caching proxy.
    }
}
~~~

Với transaction đang hoạt động và cấu hình phù hợp, `@TransactionalEventListener(AFTER_COMMIT)` chỉ xử lý event khi transaction commit. **Không có nghĩa event đã bền qua process crash**: event trong memory có thể mất, listener thất bại không rollback một COMMIT đã xong, và retry lời gọi HTTP có thể lặp thao tác nguồn.

### 10.3. Outbox để không “mất ý định invalidate”

Khi một thay đổi phải được thông báo đáng tin, dùng **transactional outbox** ở DB nguồn:

~~~mermaid
flowchart TD
    A["DB transaction"] --> B["UPDATE product revision 42"]
    B --> C["INSERT outbox: invalidate K revision 42"]
    C --> D["COMMIT cả business row và outbox row"]
    D --> E["Outbox worker đọc pending event"]
    E --> F["Evict / publish invalidation cho các tầng"]
    F -->|"OK"| G["Mark delivered/checkpoint"]
    F -->|"Error"| H["Retry bounded + backoff; alert lag"]
    H --> E
~~~

Outbox giúp **ghi bền ý định** cùng source transaction, nhưng consumer có thể nhận event nhiều lần hoặc khác thứ tự. Event nên có `eventId`, `entityId`, `revision`, `scope`; consumer cần idempotency và xử lý ordering/revision. Nếu Caffeine ở nhiều pod, chỉ evict Redis L2 trong worker chưa đủ làm các L1 hết stale.

### 10.4. Error handler có thay thế retry outbox không?

**Không.** `CacheErrorHandler` chỉ có lỗi và ngữ cảnh cache operation tại thời điểm thực thi. Nó **không tự biết** transaction DB đã commit, outbox row nào đang pending, đã fan-out tới pod nào, hay số lần retry hợp lệ. Có thể dùng handler để **ghi metric/escalate** và để một hệ thống reconciliation riêng phục hồi. Không nên tạo retry vô hạn ngay trong callback handler vì callback có thể chạy trên request thread đang bị deadline ràng buộc.

### 10.5. Cẩn thận với Cache.evict() gọi trực tiếp

~~~java
org.springframework.cache.Cache cache =
        cacheManager.getCache("publicProductCards");
if (cache != null) {
    cache.evict(key);
}
~~~

Đây là gọi trực tiếp `Cache`, **không nhất thiết đi qua caching interceptor**; vì vậy `CacheErrorHandler` được đăng ký cho Spring annotation path **không chắc nhận được exception đó**. Nếu viết invalidation worker bằng API trực tiếp, phải có `try/catch`/retry/telemetry riêng, hoặc tổ chức lời gọi qua bean có `@CacheEvict` và Spring proxy.

## 11. CacheErrorHandler với Caffeine L1 và Redis L2

Một ứng dụng có thể có:

~~~text
Pod A:
  Caffeine L1 [card K rev 41]
             |
  Redis L2 shared [card K rev 42]
             |
  DB primary [card K rev 42]

Pod B:
  Caffeine L1 [card K rev 42]
~~~

Trong sơ đồ này, nếu pod A hit L1 thì **không hỏi Redis L2**. Redis hồi phục, Redis key được cập nhật hoặc Redis eviction thành công đều không làm L1 của pod A tự đổi. CacheErrorHandler cho lỗi Redis không sửa bài toán coherence này.

### 11.1. Phân loại lỗi theo cache layer

| Tầng/lỗi | Hành vi khả thi | Giới hạn |
| --- | --- | --- |
| Caffeine L1 GET lỗi | Có thể bỏ L1 và hỏi L2/source nếu API best-effort | Caffeine lỗi thường không phải network transient; cần điều tra |
| Redis L2 GET timeout | Có thể fallback source trong budget | Không biến timeout thành NotFound; không flood DB |
| Redis L2 PUT lỗi | Có thể trả result nguồn và bỏ cache fill | Request sau còn miss; retry muộn có thể ghi lùi |
| Redis L2 EVICT lỗi | Lên lịch repair qua outbox/alert; chỉ swallow nếu business đã phê duyệt | L1 và L2 có thể stale sau commit |
| Caffeine L1 EVICT chỉ ở một pod | Local entry bị xóa | Các pod khác còn entry cũ |
| Redis L2 CLEAR lỗi một phần | Reconciliation theo epoch/keyspace; giám sát | Không biết chắc tất cả keys đã được xóa |

### 11.2. Redis Pub/Sub invalidation cũng có lỗi riêng

Nếu ứng dụng dùng Redis Pub/Sub để báo cho các pod xóa Caffeine L1, một subscriber offline trong vài giây có thể **bỏ lỡ message**, rồi reconnect mà không nhận lại event cũ. `CacheErrorHandler` không được gọi cho **missed Pub/Sub message** vì không có cache operation nào ném exception tại lời gọi annotation. Cần hard TTL, revision/epoch, replayable event log hoặc periodic reconciliation theo SLA.

### 11.3. Redis Cluster failover và write ambiguity

Primary Redis có thể trả lỗi kết nối/MOVED/ASK/READONLY khi đổi vai trò hoặc slot migration. Một write gửi đi rồi mất ACK có thể **đã được thực thi**, hoặc đã bị mất do replica chưa bắt kịp sau failover. Cần phân biệt cache-derived writes (có thể rebuild) với state dùng cho lock, quota, idempotency. **Không dùng chính sách chung swallow cho những state có side effect.**

### 11.4. Tên cache phải phản ánh owner và policy

Nếu cùng cache name `productCards` có lúc chứa UI public card, có lúc chứa permission-dependent DTO, handler không thể biết từ tên cache rằng khi nào được phép fail-open. Hãy tách cache name hoặc đưa policy dữ liệu ra ranh giới có thể kiểm chứng. Việc phân loại “public” **không thay thế kiểm tra quyền** trên mỗi request.

## 12. Fail-open nhưng không để fallback làm quá tải nguồn

Một outage Redis có thể khiến hàng nghìn request cùng bỏ cache và chạy repository. Nếu **mọi** request đang hit cache trước đó bỗng đọc DB, tính sẵn sàng của cache được cứu bằng cách gây lỗi cho **source of truth**.

### 12.1. Dòng thác sự cố cần tránh

~~~mermaid
flowchart TD
    A["Redis GET timeout hàng loạt"] --> B["CacheErrorHandler swallow"]
    B --> C["Nhiều @Cacheable gọi DB cùng lúc"]
    C --> D["DB connection pool đầy"]
    D --> E["API timeout"]
    E --> F["Gateway/client retry"]
    F --> C
~~~

**Fail-open chỉ được bật cho request có phương án nguồn nằm trong ngân sách.** Handler callback không biết source pool còn bao nhiêu connections và thường không có toàn bộ request deadline; việc kiểm soát tải phải nằm ở service/repository/infrastructure.

### 12.2. Source bulkhead ở nơi có thẩm quyền

~~~java
// BoundedProductSource.java - minh họa kiểm soát song song trong một JVM.
import java.util.Optional;
import java.util.concurrent.Semaphore;

public final class BoundedProductSource {
    private final ProductRepository repository;
    private final Semaphore permits = new Semaphore(32);

    public BoundedProductSource(ProductRepository repository) {
        this.repository = repository;
    }

    public Optional<ProductCard> find(ProductKey key) {
        // Không chờ vô hạn khi nguồn quá tải.
        if (!permits.tryAcquire()) {
            throw new SourceOverloadedException(
                    "Product source concurrency budget exhausted");
        }
        try {
            // DB query timeout còn phải được cấu hình ở repository.
            return repository.findFromPrimary(key);
        } finally {
            permits.release();
        }
    }
}
~~~

`SourceOverloadedException` là exception ứng dụng phải định nghĩa riêng và map thành phản hồi phù hợp (thường là lỗi tạm thời hoặc load shedding); **không** đổi thành NotFound. `Semaphore(32)` là ví dụ một JVM, không phải global rate limit: 30 pod có thể tạo 960 concurrent loads nếu mỗi pod đều cho 32 permits. Cần cân nhắc giới hạn toàn cụm khi nguồn nhỏ.

### 12.3. Những cơ chế hỗ trợ

| Cơ chế | Lợi ích | Lưu ý |
| --- | --- | --- |
| Overall request deadline | Không để Redis retry + DB fallback vượt thời gian API | Deadline phải bao trùm các tầng, không reset tùy tiện |
| Redis command timeout | Tránh thread bị chặn quá lâu | Timeout không chứng minh lệnh đã/ chưa thực thi |
| Circuit breaker cho Redis | Giảm cố gắng gọi Redis lỗi liên tục | Open breaker dẫn mọi GET sang nguồn có thể làm DB sập |
| Source bulkhead/semaphore | Giới hạn số loader đồng thời | Cần nguồn lỗi/reject rõ, không biến thành 404 |
| Single-flight per hot key | Gộp miss cùng key trong một JVM | Không gộp các pod; không bảo vệ vô hạn key khác nhau |
| TTL jitter/refresh có kiểm soát | Giảm đồng bộ hết hạn của nhiều key | Không giải quyết một key siêu nóng khi cold miss toàn cụm |
| Backoff + jitter | Hạn chế bão reconnect/retry | Cần số lần retry tối đa và budget |
| Degraded response | Cho API không nhạy tiếp tục một phần | Phải được hợp đồng API cho phép; tránh giả full/ fresh |

### 12.4. Không retry mọi exception cache như nhau

Một lỗi `RedisConnectionFailureException` trong failover có thể phục hồi; lỗi key serializer không tương thích hoặc auth/ACL sai thường cần sửa cấu hình. Retry liên tục cùng payload không giúp. Trong error handler, có thể ghi `exceptionType` và báo động, nhưng **quyết định retry chi tiết** tốt hơn đặt ở Redis client/service có deadline, circuit breaker và operation semantics. Đừng cộng nhiều tầng retry mà không đo tổng attempts.

### 12.5. Không dùng stale như một “lối thoát” mặc định

Nếu L1 còn rev 41, source đã rev 42 và Redis outage, phục vụ rev 41 chỉ hợp lý khi độ cũ tối đa của snapshot vẫn nằm trong SLA và không liên quan quyết định giao dịch. Với read-your-writes mạnh, client có thể mang `minRevision=42` để từ chối rev 41. Không để “service degraded” thành cách bỏ qua an toàn hoặc bảo mật.

## 13. Quan sát CacheErrorHandler mà không che giấu sự cố

Một handler return bình thường thường làm request thành công, nghĩa là metric HTTP 5xx có thể **không tăng** dù Redis đã lỗi hàng loạt. Vì vậy phải instrument **đường cache**, **đường nguồn** và **độ mới**.

| Nhóm | Tín hiệu cần đo | Ý nghĩa |
| --- | --- | --- |
| Error handler | Lỗi GET/PUT/EVICT/CLEAR theo cache name, provider, exception type | Chính sách fail-open/fail-closed có đang hoạt động? |
| Fallback | Số request bỏ cache, DB/API fallback, rejected permits | Redis outage có đang tạo nguồn load lớn? |
| Redis | Connection failures, command timeout, redirect, pool saturation | Lỗi mạng, topology hay cấu hình? |
| Caffeine L1 | Hit/miss, entry age, eviction, GC heap | L1 che giấu Redis lỗi hoặc stale lâu quá không? |
| Cache lifecycle | TTL expiration, clear latency, invalidation attempts/failures | Bao nhiêu bản sao còn có nguy cơ stale? |
| DB source | QPS, pool usage, p95/p99, 5xx, replica lag | Nguồn có chịu nổi fallback không? |
| API | p50/p95/p99, timeout/error ratio, load shedding | Người dùng có nhận được đáp án đúng trong deadline? |
| Correctness | Stale reads, source revision gap, commit-to-visible, read-your-writes violations | Cache có vượt ngân sách độ mới không? |
| Outbox | Pending invalidations, oldest pending age, retry attempts | Lỗi eviction sau commit có được phục hồi không? |
| Multi-pod | Error/fallback/hit rate theo pod và layer | Có pod kẹt stale L1 hoặc client topology cũ không? |

### 13.1. Ví dụ bộ đếm Micrometer với nhãn hữu hạn

~~~java
// MeterCacheFailureTelemetry.java
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import org.springframework.stereotype.Component;

@Component
public final class MeterCacheFailureTelemetry
        implements CacheFailureTelemetry {
    private final MeterRegistry registry;

    public MeterCacheFailureTelemetry(MeterRegistry registry) {
        this.registry = registry;
    }

    @Override
    public void record(
            String cacheName,
            String operation,
            String exceptionType) {
        Counter.builder("data.cache.operation.errors")
                .tag("cache", cacheName)
                .tag("operation", operation)
                .tag("exception", exceptionType)
                .register(registry)
                .increment();
    }
}
~~~

Đây là ví dụ khi ứng dụng **đã có dependency Micrometer**. Mọi nhãn phải có cardinality có giới hạn: các cache names được cấu hình tĩnh, operation nằm trong bốn loại, exception được chuẩn hóa theo nhóm. Không đưa raw key, user ID, tenant ID không giới hạn, URL query hoặc token làm metric labels.

Nếu `LogCacheFailureTelemetry` và `MeterCacheFailureTelemetry` đều là `@Component` implement cùng interface, Spring có thể bị **ambiguous injection**; trong ứng dụng thật chỉ chọn một, dùng `@Primary`/`@Qualifier` hoặc tạo composite telemetry rõ ràng.

### 13.2. Alert theo ảnh hưởng, không chỉ error count

Một Redis GET lỗi trong 10.000 request có thể không đáng báo động tức thì; nhưng 30% GET errors trong 2 phút cộng DB QPS cao và rejected fallback là tín hiệu quan trọng. Lỗi `EVICT` sau commit ở cache chứa quyền hoặc visibility có thể cần alert nghiêm ngặt hơn cùng event lag. Một mục tiêu tốt là đo **thời gian từ DB commit đến khi các pod không còn trả revision cũ**, không chỉ thời gian Redis phục hồi.

### 13.3. Logging có sampling và correlation

Log theo cache name, operation, error family, trace ID; redaction/sampling để không biến outage thành log storm. Tránh ghi payload/value vào log vì có thể chứa PII hoặc dữ liệu nhạy. Với Redis failover, trace nên cho thấy cache GET lỗi, source fallback, DB load duration và response outcome; không cần hiển thị nguyên Redis key.

## 14. Những lỗi mà handler không thể chữa

### 14.1. Wrong cache key hoặc thiếu tenant

Reader cache theo `productId`, writer invalidates theo `tenantId+productId`. Không có exception, nhưng entry sai vẫn hit. **CacheErrorHandler không được gọi**; cần test key generation và ủy quyền đúng scope.

### 14.2. Stale re-population không phát lỗi

Reader lấy rev 41 trước commit, writer commit 42 và evict, reader put rev 41 sau đó. Mọi thao tác cache có thể **thành công**, nên handler không thấy lỗi. Cần version/epoch/hard stale age và barrier tests, không phải thêm `try/catch`.

### 14.3. Cache name hoặc CacheManager giải quyết sai

Annotation trỏ `cacheNames="publicCards"` nhưng manager chỉ có `publicProductCards`. Việc resolution cache name có thể fail trước một thao tác `Cache.get`/`put` cụ thể, nên không bảo đảm `CacheErrorHandler` sẽ “swallow”. Sửa config/cache resolver, kiểm tra startup/integration test.

### 14.4. Error từ business loader

Repository bị timeout, throws `DataAccessException` hoặc một `RuntimeException` khác từ method. Đây là lỗi nguồn; **không được nuốt và trả Missing** bằng cache policy. Với `@Cacheable(sync=true)`, exception loader có thể được đóng gói thành `Cache.ValueRetrievalException`; vẫn phải giữ nguyên nghĩa và source error handling.

### 14.5. API Redis gọi trực tiếp

Một service có `redisTemplate.opsForValue().get(key)` nằm ngoài Spring cache interceptor. Dù đã đăng ký `CachingConfigurer#errorHandler`, lỗi direct Redis call **không tự đi qua handler này**. Cần xử lý tại service, decorator riêng hoặc hạ tầng client.

### 14.6. Ngắt kết nối Pub/Sub không tạo cache operation error

Consumer invalidation mất message trong khi offline và Caffeine ở pod khác vẫn giữ bản cũ; không nhất thiết có method `@CacheEvict` nào ném exception ở pod đó. Không thể sửa bằng cách thêm một callback `handleCacheEvictError`. Cần giao thức event bền, replay/reconciliation hoặc TTL phù hợp.

## 15. Kiểm thử tích hợp bằng cache giả lập lỗi

Một unit test gọi trực tiếp `new BusinessCacheErrorHandler(...)` có thể xác minh callback **return/throw**, nhưng không chứng minh Spring thực sự gọi handler khi `@Cacheable` hay `@CacheEvict` dùng cache provider. Nên có test qua **Spring context/proxy**, với cache giả có thể chủ động ném lỗi GET, PUT, EVICT, CLEAR.

### 15.1. Cache giả lỗi để điều khiển từng operation

~~~java
// SwitchableFailureCache.java
import org.springframework.cache.Cache;
import org.springframework.cache.concurrent.ConcurrentMapCache;

public final class SwitchableFailureCache extends ConcurrentMapCache {
    public volatile boolean failGet;
    public volatile boolean failPut;
    public volatile boolean failEvict;
    public volatile boolean failClear;

    public SwitchableFailureCache(String name) {
        super(name);
    }

    @Override
    public Cache.ValueWrapper get(Object key) {
        if (failGet) throw new IllegalStateException("fake GET failure");
        return super.get(key);
    }

    @Override
    public void put(Object key, Object value) {
        if (failPut) throw new IllegalStateException("fake PUT failure");
        super.put(key, value);
    }

    @Override
    public void evict(Object key) {
        if (failEvict) throw new IllegalStateException("fake EVICT failure");
        super.evict(key);
    }

    @Override
    public void clear() {
        if (failClear) throw new IllegalStateException("fake CLEAR failure");
        super.clear();
    }
}
~~~

Đây là fake local cache **chỉ để kiểm thử semantics của Spring caching advice**, không mô phỏng connection reset thật, lỗi Redis serialization, Cluster failover hay replica lag. Với `sync=true`, provider có thể gọi `get(key, Callable)` nên phải xây fake chuyên biệt cho overload đó và chạy integration test riêng.

### 15.2. Service dùng annotation để kiểm tra

~~~java
// TestCardStore.java
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.atomic.AtomicInteger;

public final class TestCardStore {
    public final ConcurrentHashMap<String, String> rows =
            new ConcurrentHashMap<>();
    public final AtomicInteger reads = new AtomicInteger();

    public String read(String key) {
        reads.incrementAndGet();
        return rows.get(key);
    }

    public void write(String key, String value) {
        rows.put(key, value);
    }
}
~~~

~~~java
// TestCardService.java
import org.springframework.cache.annotation.CacheEvict;
import org.springframework.cache.annotation.CachePut;
import org.springframework.cache.annotation.Cacheable;

public class TestCardService {
    private final TestCardStore store;

    public TestCardService(TestCardStore store) {
        this.store = store;
    }

    @Cacheable(cacheNames = "publicProductCards", key = "#p0")
    public String read(String key) {
        return store.read(key);
    }

    @CachePut(cacheNames = "publicProductCards", key = "#p0")
    public String recalculate(String key) {
        return store.read(key);
    }

    @CacheEvict(cacheNames = "publicProductCards", key = "#p0")
    public void write(String key, String value) {
        store.write(key, value);
    }

    @CacheEvict(cacheNames = "publicProductCards", allEntries = true)
    public void clearRegion() {
        // Operation do Spring caching advice thực hiện.
    }
}
~~~

### 15.3. Context dùng đúng handler, không giả lập proxy bằng cách gọi trực tiếp

~~~java
// TestCachingConfig.java
import java.util.List;
import org.springframework.cache.CacheManager;
import org.springframework.cache.annotation.CachingConfigurer;
import org.springframework.cache.annotation.EnableCaching;
import org.springframework.cache.interceptor.CacheErrorHandler;
import org.springframework.cache.support.SimpleCacheManager;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
@EnableCaching
public class TestCachingConfig implements CachingConfigurer {
    @Bean
    SwitchableFailureCache testCache() {
        return new SwitchableFailureCache("publicProductCards");
    }

    @Bean
    CacheManager cacheManager(SwitchableFailureCache cache) {
        SimpleCacheManager manager = new SimpleCacheManager();
        manager.setCaches(List.of(cache));
        manager.afterPropertiesSet();
        return manager;
    }

    @Bean
    TestCardStore store() {
        return new TestCardStore();
    }

    @Bean
    TestCardService cardService(TestCardStore store) {
        return new TestCardService(store);
    }

    @Override
    public CacheErrorHandler errorHandler() {
        return new BusinessCacheErrorHandler(
                (cacheName, operation, errorType) -> {
                    // Unit test có thể đếm callback qua fake telemetry.
                });
    }
}
~~~

Ví dụ này giả định các class ở các file trước nằm trong **cùng project/package phù hợp**, Spring Context/Cache/JUnit 5 có trong dependencies. `SimpleCacheManager` không phải Redis, chỉ phục vụ test có kiểm soát.

### 15.4. Test fail-open GET và PUT

~~~java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;
import org.springframework.context.annotation.AnnotationConfigApplicationContext;

public class CacheErrorIntegrationTest {
    @Test
    void getAndPutErrorsFallbackForBestEffortCache() {
        try (var ctx = new AnnotationConfigApplicationContext(
                TestCachingConfig.class)) {
            var cache = ctx.getBean(SwitchableFailureCache.class);
            var store = ctx.getBean(TestCardStore.class);
            var service = ctx.getBean(TestCardService.class);

            store.write("A", "rev7");
            cache.failGet = true;
            cache.failPut = true;

            // GET provider throws; GET handler swallows.
            // Body reads authoritative source; cache PUT throws;
            // PUT handler swallows; caller still receives source value.
            assertEquals("rev7", service.read("A"));
            assertEquals(1, store.reads.get());

            cache.failGet = false;
            cache.failPut = false;
            assertNull(cache.get("A")); // Không có entry sau PUT lỗi.

            assertEquals("rev7", service.read("A"));
            assertEquals(2, store.reads.get());
            assertEquals("rev7", service.read("A")); // Cache hit.
            assertEquals(2, store.reads.get());
        }
    }
}
~~~

Test này minh họa **đường `@Cacheable` thường, không dùng `sync=true`**. Nó kiểm tra hai callback GET và PUT trên path thật qua proxy; không nên chỉ kiểm tra “HTTP trả 200” mà bỏ qua tải nguồn tăng.

### 15.5. Test lỗi eviction sau write: nguồn có thể đã cập nhật

~~~java
@Test
void evictionErrorDoesNotUndoAlreadyCompletedSourceWrite() {
    try (var ctx = new AnnotationConfigApplicationContext(
            TestCachingConfig.class)) {
        var cache = ctx.getBean(SwitchableFailureCache.class);
        var store = ctx.getBean(TestCardStore.class);
        var service = ctx.getBean(TestCardService.class);

        store.write("A", "rev7");
        assertEquals("rev7", service.read("A")); // Fill cache.

        cache.failEvict = true;
        assertThrows(IllegalStateException.class,
                () -> service.write("A", "rev8"));

        // Business method đã ghi source fake trước khi evict lỗi.
        assertEquals("rev8", store.rows.get("A"));

        cache.failEvict = false;
        // Cache có thể vẫn giữ rev7; handler throw không xóa được.
        assertEquals("rev7", service.read("A"));
    }
}
~~~

Trong service fake, store là in-memory source; với DB thật, cần test transaction/commit boundary và idempotency riêng. Ý nghĩa trọng tâm: **propagate lỗi cache eviction không làm business write tự quay lui**. Nếu client thấy lỗi rồi retry `write`, kết quả có thể bị lặp nếu thao tác nguồn không idempotent.

### 15.6. Test clear cả vùng và cache name nhạy

~~~java
@Test
void clearErrorIsNotSwallowed() {
    try (var ctx = new AnnotationConfigApplicationContext(
            TestCachingConfig.class)) {
        var cache = ctx.getBean(SwitchableFailureCache.class);
        var service = ctx.getBean(TestCardService.class);
        cache.put("A", "rev7");

        cache.failClear = true;
        assertThrows(IllegalStateException.class,
                service::clearRegion);

        cache.failClear = false;
        assertEquals("rev7", cache.get("A").get());
    }
}
~~~

Và kiểm tra chính sách fail-closed với cache name ngoài allowlist:

~~~java
@Test
void unknownCacheNameDoesNotFailOpen() {
    BusinessCacheErrorHandler handler =
            new BusinessCacheErrorHandler(
                    (cache, operation, error) -> {});
    var strictCache =
            new org.springframework.cache.concurrent.ConcurrentMapCache(
                    "permissionDecisions");
    var failure = new IllegalStateException("Cache unavailable");

    assertThrows(IllegalStateException.class, () ->
            handler.handleCacheGetError(
                    failure, strictCache, "someKey"));
}
~~~

Đoạn cuối là test policy trực tiếp, không thay thế integration test qua annotation. Các method `@Test` ở mục 15.5–15.6 được đặt **bên trong** class `CacheErrorIntegrationTest` khi tạo tệp test thật, dùng lại các import JUnit và Spring ở mục 15.4.

### 15.7. Ma trận kiểm thử ngoài fake cache

| Bài test | Điều phải chứng minh |
| --- | --- |
| Redis GET timeout | GET best-effort có thể fallback, nhưng DB có deadline/bulkhead |
| Redis PUT timeout sau source success | Không trả NotFound giả, cache vẫn có thể rỗng |
| Cache serializer exception | Alert và không retry cùng payload vô hạn |
| EVICT lỗi sau DB COMMIT | Outbox/pending repair và business response rõ |
| Redis CLEAR lỗi giữa nhiều key | Không giả cả vùng đã sạch; reconciliation theo epoch |
| `@Cacheable(sync=true)` GET lỗi | Kiểm chứng đúng path provider, không giả tự fallback |
| Cache loader/source lỗi | Không bị handler nuốt thành cache miss giả |
| Key wrong tenant | Cache không trả chéo dữ liệu dù không có exception |
| L1 Caffeine pod A, B và Redis L2 | Evict L2 không tự xóa L1 trên B |
| Redis primary failover | Command timeout, routing refresh, retry budget, source QPS |
| Burst cache miss sau fail-open | DB pool không cạn, reject có kiểm soát |
| Pub/Sub invalidation bị bỏ lỡ | TTL/epoch/reconciliation ngăn stale quá contract |

**Không chạy thử failover phá hoại trên production chỉ để chứng minh handler hoạt động.** Dùng môi trường kiểm thử có Redis Cluster/Sentinel tương đương, fault proxy, trace và fake repository đủ kiểm soát.

## 16. Tình huống nghiệp vụ: fail-open hay fail-closed?

### A. Redis GET timeout, nhưng danh mục công khai có DB khỏe

Một API trả card cho trang sản phẩm. Redis Cluster đang failover; cache GET timeout, method repository có thể đọc primary và ứng dụng không có cam kết cache hit bắt buộc.

**Quyết định:** Với cache đã được phân loại best-effort, `handleCacheGetError` có thể log/metric rồi return để Spring chạy source path. Đặt timeout và source bulkhead; nếu DB overload, trả lỗi tạm thời hoặc degraded response theo API contract. Đừng viết Missing vào cache chỉ vì Redis GET timeout.

### B. Cache được dùng để xác nhận quyền đã bị thu hồi

Hệ thống dùng Redis lưu `canApprove(user, invoice)` và đặt một global error handler swallow GET. Redis lỗi, service mặc định `canApprove=true` để “không chặn khách hàng”.

**Quyết định:** Đây là **lỗi bảo mật**. Không dùng một cache miss/error làm căn cứ cấp quyền. Đường kiểm tra quyền phải đọc nguồn đáng tin hoặc fail closed; không đưa cache name này vào allowlist best-effort. TTL ngắn không thay thế chính sách revocation đúng thời điểm.

### C. Lỗi database bị biến thành Optional.empty()

Repository catch `DataAccessException` rồi trả `Optional.empty()`; `@Cacheable` chuyển kết quả thành Missing và cache 404 trong 60 giây.

**Quyết định:** Sai phân loại **source error** thành **authoritative NotFound**. Sửa repository: Found/NotFound/error phải phân biệt, lỗi DB propagate/được xử lý theo nguồn. CacheErrorHandler không chữa được lỗi này vì đây không phải lỗi thao tác cache.

### D. Redis PUT lỗi sau khi tính toán báo cáo thành công

Service tốn 2 giây tính report từ DB, gọi `@CachePut` để lưu kết quả. Redis gặp lỗi serialization; API hiện trả 500, mặc dù báo cáo chính xác đã tính xong.

**Quyết định:** Nếu report là bản sao có thể tái tạo, có thể fail-open PUT để trả result; cần báo lỗi serializer, sửa schema/codec và giám sát source CPU/loader concurrency vì cache không lưu được sẽ khiến tính lại liên tục. Đừng retry cùng payload lỗi vô hạn.

### E. @CacheEvict lỗi sau DB COMMIT khiến client retry UPDATE

Writer đã commit revision 42, Redis DEL timeout; handler throw, API trả 500. Client retry thao tác tăng số lượng và khiến DB có revision 43 dù user chỉ gửi một yêu cầu logic.

**Quyết định:** Không coi lỗi cache là bằng chứng business write rollback. Cần idempotent mutation theo request ID, phân tách kết quả commit và invalidation, outbox/reconciliation. Nếu business chấp nhận 202/pending cache convergence, hợp đồng phải ghi rõ, không tự động trả thành công giả khi cache còn dữ liệu nhạy stale.

### F. Một handler swallow toàn bộ GET/PUT/EVICT/CLEAR

App chuyển từ Redis sang Caffeine + Redis, đội chọn “log rồi return” cho mọi callback để không ảnh hưởng availability. Sau đó invalidation event ở Redis lỗi 30 phút, API vẫn 200 nhưng card stale kéo dài.

**Quyết định:** Thay bằng chính sách **theo cache name và thao tác**; fail-open chỉ ở GET/PUT được duyệt, EVICT/CLEAR cần alert/retry/repair rõ. Có thể cho phép evict best-effort ở những vùng có hard TTL và stale budget được chứng minh, không phải mặc định chung.

### G. Caffeine L1 của pod B không nhận event

Pod A xử lý UPDATE, Redis L2 đã xóa key; pod B offline Pub/Sub trong một khoảng, vẫn giữ Caffeine rev 41.

**Quyết định:** Error handler ở A không thể biết B mất message. Cần TTL/hard age, revision/epoch hoặc event log có replay/reconciliation; đo commit-to-visible trên nhiều pod. Với API read-your-writes, có thể yêu cầu minimum revision hoặc bypass cache local.

### H. @Cacheable(sync=true) ở một provider không fallback như kỳ vọng

Đội thử non-sync `@Cacheable` và thấy GET lỗi được swallow rồi DB chạy. Khi bật `sync=true` để giảm stampede, một code path trả null hoặc ném `ValueRetrievalException` khác dự kiến.

**Quyết định:** Không suy từ non-sync sang sync. Thử trực tiếp `Cache.get(key, Callable)` trên provider/version; tách loader error khỏi provider access error. Nếu cần fallback mạnh và thời hạn rõ, viết orchestration service thay vì mong CacheErrorHandler tự bảo đảm.

### I. Handler đã log nhiều lỗi nhưng HTTP 5xx không tăng

Redis chập chờn, 40% GET gặp timeout. Handler return; toàn bộ request chuyển đọc DB, DB p99 tăng gấp nhiều lần nhưng tỷ lệ HTTP 200 chưa giảm.

**Quyết định:** Theo dõi cache error rate, source QPS, fallback attempts, API p99, DB pool và số rejected loads. Thêm bulkhead/circuit breaker và giới hạn nguồn, không chờ 5xx rồi mới xử lý.

### J. Redis key serializer lỗi sau khi nâng schema

Một phiên bản app dùng key/value schema mới, pod cũ decode lỗi. Handler swallow GET rồi DB load; PUT mới cũng lỗi. Các pod có hit rate rất khác.

**Quyết định:** Đây là lỗi tương thích/persistence của cache representation, thường không được chữa bằng retry. Quản lý schema version/prefix, rolling deployment compatibility, migration và TTL dọn namespace cũ. Alert theo app version/provider.

### K. @CacheEvict(allEntries=true) gặp lỗi giữa quá trình quét

Cache Redis có hàng triệu key; vùng được clear qua chiến lược quét/xóa. Lệnh timeout giữa các batch và handler chỉ nhận một exception.

**Quyết định:** Không kết luận “đã xóa hết” hoặc “chưa xóa gì”. Cần xem cache writer/Redis Cluster topology, theo dõi clear latency và reconciliation theo epoch. Khi cần chuyển catalog đồng nhất, versioned key/snapshot thường dễ chứng minh hơn clear một vùng lớn đang có traffic.

### L. Handler cấu hình đúng nhưng một method vẫn không đi qua nó

Service gọi `this.evictAfterCommit(key)` trong cùng bean, method có `@CacheEvict`. Entry vẫn còn nhưng handler không có log lỗi.

**Quyết định:** Đây là **self-invocation bypass Spring proxy**, không phải cache provider operation lỗi. Tách bean/đường gọi qua proxy hoặc dùng Cache API trực tiếp với error handling riêng. Test bằng `ApplicationContext`; test Java object trực tiếp không xác minh AOP.

### M. RedisTemplate gọi trực tiếp không được CacheErrorHandler bắt

Một handler đã được đăng ký qua `CachingConfigurer`, nhưng job nền dùng `redisTemplate.opsForValue().set(...)` và vẫn nhận timeout chưa xử lý.

**Quyết định:** CacheErrorHandler chỉ phục vụ Spring Cache interceptor path. Direct RedisTemplate/client calls cần resilience wrapper của riêng job, với replay safety, idempotency, timeout và metrics; không kỳ vọng interceptor AOP chặn mọi Redis call.

### N. Retry EVICT muộn xóa entry vừa được làm mới

Writer A evict key sau commit nhưng response mất. Reader B nạp value revision 42 và ghi cache. A retry DEL muộn khiến key lại miss, tạo source load dư.

**Quyết định:** DEL trên một key ít thay đổi có thể idempotent về trạng thái “key vắng”, nhưng dưới concurrency retry muộn có side effect hiệu năng. Với derived cache có thể chấp nhận extra miss trong budget; với lock/coordination thì DEL trễ có thể xóa state của owner khác, phải dùng token/fencing.

### O. App thêm cache name nhạy nhưng chưa cấu hình policy

Nhóm mới tạo `sessionPermissions` và gọi `@Cacheable`. Một global handler best-effort mặc định khiến Redis outage bị bỏ qua mà caller trả một quyền fallback không an toàn.

**Quyết định:** Dùng **allowlist và default throw** để cache name lạ không tự fail-open. Review mỗi cache theo owner, freshness, quyền/tenant và source fallback. Khi thêm tên vào allowlist, phải có test và giám sát.

### P. Source fallback có tối đa 32 concurrent reads/pod nhưng cluster có 60 pod

Một Redis outage làm 60 pod cùng fallback; mỗi pod cho 32 reads, tổng có thể đạt 1.920 concurrent DB calls.

**Quyết định:** Semaphore cục bộ chưa bảo vệ nguồn toàn cụm. Cần tổng nguồn capacity plan, global rate limit/bulkhead khi phù hợp, load shedding, hot-key coalescing và canary. Quy tắc “best-effort GET” phải được kiểm tra dưới peak traffic, không chỉ với một pod.

## 17. Runbook khi CacheErrorHandler báo lỗi tăng đột ngột

### 17.1. Triage theo operation

~~~text
Cache GET errors tăng?
  -> Kiểm tra Redis/Caffeine và đường fallback.
  -> Source QPS/p99 có tăng? API còn trong SLO không?
  -> Có trả NotFound giả, stale trái hợp đồng không?

Cache PUT errors tăng?
  -> Kiểm tra codec/schema, Redis role, network.
  -> API có đang tính lại nguồn nhiều lần?
  -> Có retry muộn làm ghi lùi revision hay reset TTL?

Cache EVICT/CLEAR errors tăng?
  -> Có DB commits tương ứng chưa được invalidate?
  -> Outbox/pending repair còn bao nhiêu?
  -> TTL/hard age và read-your-writes đang được bảo vệ?
  -> Clear có một phần, nhiều pods L1 còn dữ liệu cũ?
~~~

### 17.2. Quy trình phản ứng có thứ tự

1. **Bảo vệ correctness trước:** xác định cache name/operation có chứa dữ liệu nhạy hoặc quyết định nghiệp vụ không. Nếu có, route về nguồn đủ mạnh hoặc fail closed; không tự bật global fail-open để hạ 5xx.
2. **Nhìn cả API và nguồn:** so cache errors với DB QPS/pool, API p99 và stale violations. Một error handler swallow tốt ở tầng cache nhưng làm DB sập vẫn là sự cố.
3. **Xác minh Redis/Caffeine:** failover/topology redirect, DNS/TLS/ACL, Redis memory/CPU, client connection pool, serializer/schema và cache region prefix.
4. **Giới hạn dồn tải:** điều chỉnh source bulkhead/load shedding, giảm retry tầng trên, hoãn warmup hàng loạt trong khi Redis phục hồi.
5. **Phục hồi invalidation:** kiểm tra outbox/consumer checkpoint, xử lý lỗi từng key/region có revision guard, quan sát lag trên các pod.
6. **Xác minh hội tụ:** so source revision với value từ L1/L2 trên các pod, kiểm tra read-your-writes và TTL. Không dừng ở “Redis PING đã OK”.
7. **Ghi nhận:** xác định lúc bắt đầu/khôi phục, số lần fail-open, source fallback peak, những write có outcome ambiguous và cải thiện cần làm.

### 17.3. Điều kiện rollback một policy

Một thay đổi handler từ strict sang swallow chỉ được coi là cải thiện nếu thỏa mãn **đồng thời**:

~~~text
Không vi phạm authorization/transaction correctness.
Stale reads không vượt freshness budget.
DB/source QPS và p95/p99 vẫn trong giới hạn an toàn.
Cache operation error được quan sát bằng metric/alert.
Eviction/clear failures có repair path và owner.
Thử Redis outage/cold start trên tải đại diện đã PASS.
~~~

Nếu không đạt, rollback policy hoặc giảm phạm vi cache best-effort, thay vì chỉ nới timeout và nuốt thêm exception.

## 18. Bài tập thiết kế: ba cache name, một Redis outage

### Bối cảnh

Một Spring Boot service có:

~~~text
publicProductCards:
  5.000 GET/s, 90% cache hits khi Redis khỏe
  DB primary có thể đọc card hiện hành
  UI chấp nhận stale có giới hạn, không dùng để chốt tiền

publicSuggestions:
  1.000 GET/s, có thể trả suggestions rỗng/partial khi degraded
  mỗi miss cần một truy vấn khá tốn CPU

permissionDecisions:
  300 GET/s, dữ liệu quyền có thể bị thu hồi tức thì
  cache KHÔNG được quyết định "allow" khi chưa kiểm tra đủ

Redis:
  failover làm 60% cache GET tạm timeout trong 20 giây.
DB:
  chịu an toàn tối đa 700 reads/s tổng cụm (giả định).
~~~

### 18.1. Chọn chính sách

| Cache | GET error | PUT error | EVICT/CLEAR error |
| --- | --- | --- | --- |
| `publicProductCards` | Fail-open tới source **trong nguồn budget**, quá tải thì 503/degraded theo contract | Bỏ cache fill có metric, tránh replay write mù | Alert + outbox/reconcile; chỉ chấp nhận stale nếu trong hard-age policy |
| `publicSuggestions` | Có thể trả partial/degraded hoặc đọc nguồn có giới hạn | Bỏ cache fill, đo cache effectiveness | Evict/clear theo thay đổi mô hình/dataset version; repair event |
| `permissionDecisions` | Không biến cache error thành “allow”; check nguồn authoritative hoặc fail closed | Không dùng cache write thành nguồn quyền | Bảo vệ revocation; lỗi invalidate là correctness incident |

**Tính tải thô:** public cards có 5.000 GET/s, 90% hits nghĩa là baseline khoảng 500 misses/s nếu mọi miss tải nguồn; trong outage phần hits bị lỗi có thể làm nguồn nhận **hàng nghìn reads/s**, vượt 700 reads/s. Đây chỉ là phép tính minh họa, chưa tính loader coalescing, L1 hit, source retries và phần requests bị circuit breaker chặn. Vì vậy **không** chỉ áp fail-open cho `publicProductCards` mà không có bulkhead/rate limit. `publicSuggestions` còn có chi phí CPU cao, cần riêng budget.

### 18.2. Câu hỏi tự kiểm tra

1. Nếu Redis PUT card lỗi sau khi DB đọc đúng, API phải trả 500 hay value nguồn? Tại sao?
2. Nếu Redis EVICT card lỗi ngay sau UPDATE commit, callback return bình thường có chứng minh cached value còn mới không?
3. Nếu 10.000 keys cùng cold miss sau failover, single-flight theo key trong một pod có giới hạn đủ DB QPS toàn cụm không?
4. Một permission cache GET lỗi và service trả `true` vì “fail-open”, lỗi nằm ở tầng cache hay **quyết định an toàn nghiệp vụ**?
5. Trong `@Cacheable(sync=true)`, vì sao phải test provider/version thay vì copy kết luận từ non-sync?
6. Làm sao phân biệt cache GET error, cache miss, authoritative NotFound và DB unavailable trong metrics/API?
7. Khi cần invalidate nhiều L1 pods sau commit, vì sao Redis Pub/Sub reconnect không đủ chứng minh mọi pod đã nhận event?

### 18.3. Hướng giải

1. Có thể trả value nguồn với best-effort cache PUT nếu kết quả nghiệp vụ độc lập cache write và đã đủ đúng scope; vẫn đo lỗi cache và source load.
2. Không. EVICT timeout có thể chưa xóa, đã xóa nhưng ACK mất hoặc một reader cũ repopulate. Cần outbox/revision/TTL/hard-age theo hợp đồng.
3. Không. Local single-flight chỉ gộp request cùng key trong một JVM; 30 pod có thể có 30 loader cho cùng key và vô số key khác cũng miss.
4. Đây là lỗi hợp đồng phân quyền; cache unavailable không đồng nghĩa đã xác minh được quyền. Nên check nguồn hoặc fail closed.
5. Spring/provider có đường `Cache.get(key, Callable)`, error/loader semantics khác; handler không phải lời hứa “mọi lỗi đều chạy lại method”.
6. Có bốn outcome tách biệt, metric/cache error riêng, repository errors riêng và API status/typed results theo source.
7. Pub/Sub không bảo đảm replay message đã bỏ lỡ; cần durable event/epoch/reconciliation/hard TTL tùy yêu cầu.

## 19. Checklist triển khai CacheErrorHandler theo yêu cầu nghiệp vụ

### 19.1. Hợp đồng dữ liệu và phân loại cache

- [ ] Đã phân loại cache name theo **best-effort**, business critical và state điều phối; mặc định fail-closed cho tên chưa duyệt.
- [ ] Biết source of truth, phạm vi tenant/principal, độ nhạy và mức stale có thể chấp nhận của từng value.
- [ ] Cache hit không bỏ qua authorization; key bao gồm đủ tenant, locale, projection và visibility.
- [ ] Không dùng cached snapshot làm căn cứ cuối cho thanh toán, tồn kho hoặc quyền quan trọng khi nghiệp vụ cần current state.
- [ ] Phân biệt cache miss, cache error, source Found, authoritative NotFound và source failure.

### 19.2. Đăng ký và bốn callback

- [ ] Dùng `CachingConfigurer#errorHandler` hoặc cơ chế cấu hình tương thích được xác minh, không chỉ khai báo bean rồi giả Spring đã dùng.
- [ ] Kiểm tra `handleCacheGetError` được áp cho cache name được phép fail-open, các tên khác throw/đi nguồn mạnh theo contract.
- [ ] Với `handleCachePutError`, biết business result có thể trả dù cache fill thất bại; không nuốt mãi lỗi serializer.
- [ ] Với `handleCacheEvictError`, có chiến lược stale/invalidation repair; không nhầm throw với DB rollback.
- [ ] Với `handleCacheClearError`, có kế hoạch lỗi clear một phần, giới hạn tải và reconciliation.
- [ ] Error handler không giữ/ghi raw cache keys và values chứa PII trong log/metrics.
- [ ] Không retry vô hạn ngay trong handler; có deadline và biết loại operation có an toàn để replay hay không.
- [ ] Đã kiểm thử non-sync `@Cacheable` và `@Cacheable(sync=true)` riêng trên provider/version thực.

### 19.3. Ranh giới framework và transaction

- [ ] Các lời gọi annotation đi qua Spring AOP proxy; không tự gọi nội bộ method khiến advice bị bỏ qua.
- [ ] Đã kiểm tra `CacheManager`/`CacheResolver`, cache names, SpEL/`KeyGenerator` và key prefix/serializer.
- [ ] Business method/DB loader exceptions không bị đổi thành cache miss hoặc NotFound.
- [ ] Direct `RedisTemplate`/`Cache.evict` calls có error policy riêng nếu không đi qua caching interceptor.
- [ ] Đã xác định DB transaction commit boundary so với `@CachePut`/`@CacheEvict`; không suy mặc định eviction luôn sau commit.
- [ ] Có event `AFTER_COMMIT`/transaction-aware configuration hoặc outbox phù hợp; biết giới hạn mất event khi crash.
- [ ] Có eventId/revision/idempotency cho các mutation/outbox consumers có thể retry.
- [ ] Đã kiểm thử reader cũ ghi lại snapshot sau eviction; có revision/epoch/hard age nếu contract cần.

### 19.4. Nguồn, resilience và đa tầng

- [ ] Redis connect/command timeout, Cluster/Sentinel discovery và topology failover được kiểm thử.
- [ ] Redis lỗi hàng loạt không làm DB/source pool quá tải; có source bulkhead và giới hạn QPS tổng cụm khi cần.
- [ ] Đã giới hạn retry budgets ở Redis driver, service, gateway và client để tránh nhân attempts.
- [ ] Có load shedding/degraded API response rõ khi không còn nguồn budget.
- [ ] Không dùng circuit breaker “open” để vô tình chuyển toàn bộ traffic sang DB vượt capacity.
- [ ] Nếu có Caffeine L1 + Redis L2, đã có policy coherence và invalidation đa pod; không coi L2 mới làm L1 tự mới.
- [ ] Không dựa vào Pub/Sub một mình cho invalidation bắt buộc khi subscriber có thể offline.
- [ ] Khi Redis write outcome ambiguous, tránh replay muộn gây revision regression hoặc gia hạn stale TTL.

### 19.5. Kiểm thử và giám sát

- [ ] Fake provider gây lỗi riêng GET/PUT/EVICT/CLEAR; test qua Spring context/real proxy.
- [ ] Kiểm tra fail-open GET thực sự gọi source; cache PUT lỗi không làm rớt result best-effort.
- [ ] Kiểm tra fail-closed với cache name chưa đăng ký trong allowlist.
- [ ] Kiểm tra case source loader throws và `sync=true`; không giả handler bắt tất cả.
- [ ] Test after-commit event, rollback, crash window, eviction timeout và outbox retry.
- [ ] Test Caffeine L1 multi-pod, Redis Cluster clear/failover, stale repopulation và negative caching.
- [ ] Đo cache error by operation/name, source QPS, fallback reject, API p95/p99, revision gap, event lag.
- [ ] Metrics dùng nhãn cardinality hữu hạn; logging có sampling và không lộ key/value nhạy cảm.
- [ ] Có owner/runbook/alert cho policy failure và canary/rollback nếu stale hoặc tải nguồn vượt ngân sách.

## 20. Tổng kết nguyên tắc thiết kế

Để dùng `CacheErrorHandler` đúng, hãy đi theo thứ tự:

~~~text
1. Xác định nghiệp vụ:
   Cache chỉ tối ưu hay chứa state quyết định?

2. Phân loại lỗi:
   Cache GET, PUT, EVICT, CLEAR hay lỗi DB/loader khác?

3. Chọn fail-open/fail-closed:
   Theo cache name + thao tác + freshness/availability contract.

4. Giữ đúng transaction:
   Source commit, after-commit invalidation, outbox/repair khi cần.

5. Bảo vệ nguồn:
   Timeout, deadline, single-flight, bulkhead, bounded retry/load shedding.

6. Kiểm thử:
   Spring proxy, provider-specific sync mode, failure injection,
   concurrent stale-write race và đa JVM.

7. Quan sát:
   Không chỉ HTTP 5xx mà cả cache errors, nguồn QPS,
   API p99, event lag và stale violations.
~~~

**Ghi nhớ:** `CacheErrorHandler` quyết định **một lỗi thao tác cache có được lan ra ngoài Spring caching advice hay không**; nó **không** sửa được cache key sai, database loader lỗi, mất Pub/Sub event, stale-write race hay thiếu transaction. **Fail-open GET/PUT** có thể giữ API đọc danh mục hoạt động khi Redis gặp sự cố, nếu nguồn còn ngân sách và dữ liệu được xác minh. **Evict/clear failure** lại có thể khiến bản cũ tồn tại sau commit và cần giao thức phục hồi riêng. Tối ưu DATA_CACHING chỉ thành công khi vừa giảm độ trễ/tải nguồn, vừa duy trì **tính đúng đắn, độ mới và dung lượng** theo hợp đồng nghiệp vụ.
