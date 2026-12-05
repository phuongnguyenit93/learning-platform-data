# Phân biệt lỗi cache với cache miss thông thường

Khi ứng dụng gọi Redis để lấy một sản phẩm, có hai tình huống nhìn bề ngoài rất giống nhau: **Redis trả lời hợp lệ rằng key không tồn tại**, hoặc **Redis không trả lời vì mất kết nối/timeout**. Nếu code xử lý cả hai bằng cách trả `null` rồi truy vấn PostgreSQL, ứng dụng sẽ mất thông tin cần thiết để bảo vệ nguồn dữ liệu. Trong trạng thái bình thường, cache miss là một phần dự kiến của thuật toán cache-aside. Khi Redis Cluster gián đoạn, hàng nghìn “miss giả” có thể đồng loạt đổ vào database, gây **thác lỗi từ cache sang nguồn có thẩm quyền**.

Nguy hiểm hơn, có hệ thống biến cache lỗi thành `NOT_FOUND` và trả HTTP 404, hoặc dùng số đếm `0` để thay thế kết quả chưa xác minh. Một Redis timeout không chứng minh sản phẩm đã bị xóa, đơn hàng không tồn tại hay số dư bằng 0. **Phân loại đúng kết quả cache là điều kiện tiên quyết để vừa giữ hiệu năng vừa giữ tính đúng đắn.**

Bài **“Phân biệt lỗi cache với cache miss thông thường”** nằm trong chương **Khả năng chịu lỗi** của module **DATA_CACHING**. Mục tiêu của module là thiết kế cache nhằm **giảm độ trễ và tải nguồn**, đồng thời kiểm soát **độ mới, tính đúng đắn và dung lượng**; thực hành cache key, TTL, eviction, invalidation, chống cache stampede, cache phân tán với **Caffeine, Redis và Spring Cache**, rồi đo hiệu quả vận hành. Ở đây ta học cách **định nghĩa trạng thái HIT/MISS/STALE/ERROR**, phân biệt lỗi Redis, lỗi codec, lỗi loader và lỗi nguồn, chọn fallback theo nghiệp vụ, giới hạn lưu lượng khi cache hỏng, kiểm thử và quan sát hệ thống.

## 1. Một câu chuyện sự cố: “Redis timeout” biến thành “hết hàng”

Giả sử endpoint:

```http
GET /api/products/p-42/availability HTTP/1.1
Authorization: Bearer <redacted>
```

Ứng dụng ban đầu dùng:

```java
public Availability getAvailability(ProductKey key) {
    Availability cached = cache.get(key);
    if (cached != null) {
        return cached;
    }
    return repository.loadAvailability(key);
}
```

Đoạn này chỉ an toàn nếu `cache.get` có một hợp đồng rõ: **trả null chỉ khi không tìm thấy entry, còn lỗi phải được báo riêng**. Nhưng một wrapper quá “thuận tiện” có thể làm:

```java
Availability get(ProductKey key) {
    try {
        return redisGet(key);
    } catch (Exception ignored) {
        return null;
    }
}
```

Từ đó mọi lỗi Redis đều bị coi là miss. Khi Redis Cluster mất kết nối, API không nhìn thấy lỗi cache, hàng nghìn request cùng xuống database. Nếu code gọi nguồn tiếp tục có đoạn:

```java
try {
    return repository.loadAvailability(key);
} catch (Exception ignored) {
    return Availability.outOfStock(); // Nguy hiểm: lỗi DB không phải hết hàng.
}
```

thì **mất cache + nguồn quá tải** biến thành dữ liệu tồn kho sai.

### Nguyên tắc nền tảng

> **Không có cached value khác hoàn toàn với không biết cached value có tồn tại hay không vì cache backend đang lỗi.**

Hai trạng thái có thể dẫn đến cùng một hành động đọc nguồn, nhưng **nguyên nhân, metric, retry budget và độ tin cậy kết quả khác nhau**.

## 2. Mô hình các trạng thái tra cứu cache

Nên tách ít nhất các trạng thái:

| Trạng thái | Ý nghĩa | Có thể khẳng định gì? |
| --- | --- | --- |
| **HIT_VALID** | Cache có value, đúng schema/scope và còn hiệu lực | Có thể dùng theo freshness/consistency contract |
| **MISS** | Cache trả lời hợp lệ rằng không có entry dùng được | Chưa biết nguồn có dữ liệu hay không |
| **HIT_STALE** | Có bản cũ nhưng đã qua soft TTL hoặc yêu cầu refresh | Chỉ dùng nếu stale policy cho phép |
| **EXPIRED/INVALID** | Entry không đủ điều kiện sử dụng do hard deadline/schema/version/scope | Không được xem là hit hợp lệ |
| **CACHE_UNAVAILABLE** | Không thể xác định entry vì cache I/O lỗi, timeout, failover | Không được kết luận cache trống |
| **CACHE_DECODE_ERROR** | Nhận được bytes/value nhưng giải mã hoặc xác thực envelope thất bại | Entry có vấn đề, không đồng nghĩa business NOT_FOUND |
| **CACHE_OPERATION_REJECTED** | Thao tác cache bị từ chối bởi policy, quota hoặc cấu hình | Không phải một source result |

Không nhất thiết ứng dụng expose tất cả trạng thái như một enum công khai; nhưng **metrics, logs và fallback orchestration phải giữ được nguyên nhân**.

### Một sơ đồ quyết định

```mermaid
flowchart TD
    A[Request đã được xác thực/phân quyền] --> B[Đọc cache]
    B --> C{Kết quả tra cứu}
    C -->|HIT_VALID| H[Trả value nếu đáp ứng hợp đồng]
    C -->|MISS| L[Đọc nguồn qua single-flight/budget]
    C -->|HIT_STALE| S{Stale policy cho phép?}
    S -->|Có, trong deadline| ST[Trả stale có nhãn; refresh có kiểm soát]
    S -->|Không| L
    C -->|UNAVAILABLE / DECODE_ERROR| E[Đánh dấu cache degraded]
    E --> F{Có source budget?}
    F -->|Có| L
    F -->|Không| D[Degraded / 503 / fail-closed theo nghiệp vụ]
    L --> G{Nguồn trả gì?}
    G -->|FOUND| P[Trả value, cache put nếu an toàn]
    G -->|NOT_FOUND hợp lệ| N[Trả domain NOT_FOUND; negative cache nếu phù hợp]
    G -->|SOURCE_ERROR| X[Trả lỗi hoặc fallback được phép]
```

Lưu ý **trạng thái từ nguồn** là một trục riêng: `FOUND`, `NOT_FOUND`, `FORBIDDEN`, `SOURCE_UNAVAILABLE`, `CONFLICT` không thể được suy từ một cache miss.

## 3. Cache miss là một kết quả thành công của cache API

Một request Redis đơn giản:

```redis
GET "product:{tenant-A}:p-42:v3"
```

Nếu Redis xử lý thành công nhưng key không tồn tại, phản hồi ở mức RESP là một dạng **nil/null bulk reply** (tùy RESP version/client được biểu diễn theo cách thích hợp). Đó là **cache miss hợp lệ**.

Ví dụ quan sát bằng `redis-cli`:

```text
GET product:p-42
(nil)
```

Điều này có thể xảy ra do:

- Key chưa từng được cache.
- Key đã hết TTL.
- Key bị eviction do memory policy.
- Ứng dụng chủ động invalidate sau thay đổi nguồn.
- Cache mới khởi động hoặc Redis bị xóa dữ liệu hợp lệ.
- Namespace/key version thay đổi khi triển khai.
- Key được tạo từ tham số khác so với key đã lưu.

Từ một `GET` trả nil, **không thể tự biết chắc nguyên nhân là expiry, eviction hay chưa từng tồn tại**. Muốn phân tích cần thống kê expiration/eviction, trace invalidation, key version và thời gian.

### Hai điều Redis nil *không* chứng minh

1. Nó **không chứng minh PostgreSQL không có product p-42**.
2. Nó **không chứng minh các request song song sẽ chỉ tạo một lượt truy vấn nguồn**.

Trong cache-aside, miss bình thường dẫn tới một **loader có giới hạn**, và loader mới xác định kết quả nghiệp vụ.

## 4. Cache lỗi là không thể kết luận về trạng thái entry

Ngược với miss, một Redis timeout có thể xảy ra:

```text
Client -> GET key K
          (mạng timeout)
Client không biết:
  - Redis đã nhận lệnh hay chưa
  - Key K có tồn tại hay không
  - Value hiện hành là gì
  - Cluster đang định tuyến K sang node nào
```

Không thể biến sự không chắc chắn này thành một khẳng định “K không tồn tại”.

| Tình huống | Đúng cách diễn giải |
| --- | --- |
| GET trả nil hợp lệ | MISS |
| GET trả serialized value hợp lệ | Có thể HIT; còn phải kiểm schema/scope/freshness |
| TCP connect refused | CACHE_UNAVAILABLE |
| Pool acquisition timeout | CACHE_UNAVAILABLE / RESOURCE_EXHAUSTED |
| Redis command timeout | CACHE_UNAVAILABLE / UNKNOWN_OUTCOME |
| Auth Redis bị từ chối | CACHE_UNAVAILABLE / CONFIG_OR_PERMISSION_ERROR |
| `MOVED`/`ASK` chưa được client xử lý | Routing/topology issue, không phải miss |
| JSON payload hỏng | CACHE_DECODE_ERROR |
| Không đủ bộ nhớ khi SET | CACHE_WRITE_ERROR, không làm nguồn thành NOT_FOUND |
| Source SQL trả 0 row | Kết quả nghiệp vụ có thể NOT_FOUND, không phải cache miss |

Một client Redis cluster-aware có thể xử lý redirect tự động, nhưng khi vượt retry/deadline vẫn phải **phân loại thất bại** thay vì phát ra cache miss giả.

## 5. “Không có sản phẩm” là domain result, không phải cache state

Một nguồn có thẩm quyền có thể trả:

```text
Database query successful:
    0 rows for product (tenant-A, p-42)
    -> Domain NOT_FOUND
```

Đó là kết quả khác với:

```text
Redis query successful:
    no cached entry for (tenant-A, p-42)
    -> Cache MISS
```

Và cũng khác:

```text
Redis query failed:
    connection timed out
    -> Cache UNAVAILABLE
```

Một API có thể cần bốn trạng thái:

```text
FOUND(ProductCard)
NOT_FOUND
FORBIDDEN
SOURCE_UNAVAILABLE
```

Đừng để một wrapper cache trả `null` với ba nghĩa MISS, NOT_FOUND và NETWORK_ERROR. Người gọi không thể làm fallback đúng nếu thông tin bị mất từ tầng adapter.

### Một ví dụ với order

Nếu Redis lỗi khi đọc `order-123`, không được tự trả HTTP 404. Đối với order, trả 404 chỉ hợp lệ khi logic nguồn/authorization xác nhận trạng thái đó theo contract. Nếu database cũng không khả dụng, một `503 Service Unavailable` có thể đúng hơn `404` vì **không biết order có tồn tại hay không**.

## 6. Cache null và negative cache: hai khái niệm khác

Có những kết quả nguồn hợp lệ nhưng “không có object”. Ứng dụng có thể chọn **negative caching**:

```json
{
  "kind": "NOT_FOUND",
  "sourceRevision": 42,
  "validatedAt": "2026-12-05T03:00:00Z",
  "hardExpiresAt": "2026-12-05T03:00:05Z"
}
```

Entry này **có tồn tại trong cache**, nên ở tầng cache là **HIT**, trong khi payload mang nghĩa nghiệp vụ **NOT_FOUND**.

| Cache lookup | Giá trị trong cache | Kết quả nghiệp vụ |
| --- | --- | --- |
| MISS | Không có entry | Chưa biết |
| HIT | `FOUND(ProductCard)` | FOUND |
| HIT | `NOT_FOUND` (negative entry) | NOT_FOUND đã được xác minh tại thời điểm cache |
| ERROR | Không nhận value | Chưa biết |
| HIT | `FOUND(count=0)` | Số đếm thành công bằng 0 |

**Không biến lỗi timeout thành negative entry**: nếu Redis/DB chập chờn mà được cache thành NOT_FOUND, hệ thống có thể trả 404 sai trong nhiều giây/phút.

### Negative TTL thường phải khác positive TTL

Một resource có thể vừa được tạo, hoặc quyền/trạng thái vừa thay đổi. Vì vậy, negative TTL thường cần **ngắn và gắn với invalidation CREATE/permission change**. Không có một con số TTL đúng cho mọi nghiệp vụ. Đặc biệt với dữ liệu vừa tạo, read-your-writes có thể cần bypass negative cache hoặc yêu cầu minRevision.

## 7. Cache số 0, chuỗi rỗng và collection rỗng

Một lỗi ngôn ngữ lập trình phổ biến:

```javascript
const count = await redisGetCount(key);
if (!count) {
  return calculateFromDb();
}
return count;
```

Nếu `count=0`, nhánh `if (!count)` coi là miss, dù số 0 là một **kết quả hợp lệ**. Tương tự:

- `""` có thể là chuỗi hợp lệ.
- `false` có thể là Boolean hợp lệ.
- `[]` có thể là kết quả truy vấn rỗng hợp lệ.
- `Optional.empty()` có thể biểu diễn nguồn không có dữ liệu; Spring/cache provider có chính sách riêng về việc lưu nó.

Nên biểu diễn hit/miss bằng **trạng thái riêng**, thay vì dựa vào truthiness của value.

Ví dụ:

```text
CacheRead = Hit(value) | Miss | Unavailable(error) | Invalid(reason)
DomainRead = Found(value) | NotFound | Forbidden | SourceFailure
```

Hai kiểu này tương ứng **hai tầng abstraction**. Giữ chúng riêng giúp metric và fallback chính xác.

## 8. Redis Cluster: các lỗi định tuyến không phải cache miss

Trong Redis Cluster, một key thuộc hash slot nhất định. Khi topology thay đổi, client có thể gặp:

| Tín hiệu | Ý nghĩa thường gặp | Xử lý đúng |
| --- | --- | --- |
| `MOVED` | Slot owner đã thay đổi | Client cluster-aware cập nhật route và retry có giới hạn |
| `ASK` | Slot đang migration; redirect tạm | Client gửi theo protocol chuyển slot, có deadline |
| `TRYAGAIN` | Tạm thời chưa xử lý được thao tác | Retry có backoff và giới hạn |
| `CLUSTERDOWN` | Cluster chưa phục vụ được yêu cầu | Mark unavailable; circuit breaker/fallback |
| `READONLY` | Node không nhận ghi vì role hoặc trạng thái | Phân loại write error/topology; không phải key absent |
| Connection reset/timeout | Đường kết nối không chắc chắn | Mark unavailable; cân nhắc unknown outcome |
| `NOAUTH`/`NOPERM` | Auth/ACL sai | Lỗi cấu hình/quyền Redis; không retry nóng vô hạn |

**Không tự parse `MOVED` thành “key không ở đây nên không tồn tại”**. Một Redis client Cluster-aware phù hợp sẽ điều hướng; nếu cuối cùng thất bại, đó là cache backend unavailable chứ không phải miss.

### Timeout và unknown outcome của cache write

Với `GET`, timeout khiến client không biết giá trị; retry idempotent theo ngữ nghĩa đọc thường có thể chấp nhận trong budget. Với `INCRBY` hoặc script cập nhật, **timeout có thể xảy ra sau khi lệnh đã được Redis thực thi**. Retry một cách mù quáng có thể **áp dụng tác dụng phụ hai lần**.

Do đó đọc cache và viết counter/lock cần **retry policy khác nhau**. Cache lỗi không phải lúc nào cũng an toàn để retry không giới hạn.

## 9. Redis nil vs exception trong Java/Spring

Với `StringRedisTemplate`:

```java
String json = redis.opsForValue().get(key);
```

Trong đường gọi Redis đồng bộ thông thường:

- Nếu command thành công nhưng key vắng mặt, `json` thường là `null`.
- Nếu command không thành công, implementation/driver có thể ném `DataAccessException` hoặc lỗi tương ứng.
- Nếu command thành công trả chuỗi không đúng JSON schema, lỗi xảy ra ở **tầng deserialize**, không phải miss.

Một adapter không nên làm:

```java
try {
    return redis.opsForValue().get(key);
} catch (RuntimeException error) {
    return null; // Che mất nguyên nhân.
}
```

Thay vào đó, **giữ outcome loại lỗi** để tầng service quyết định có dùng fallback hay phải trả degraded.

### Cẩn thận với pipeline/transaction APIs

Một số Redis client abstraction có return semantics đặc biệt khi gọi trong pipeline/transaction. Đừng lấy kết quả `null` ở một **đường command đặc biệt** rồi suy ngay là GET miss như đường đồng bộ bình thường. Kiểm tra contract của client/version đang dùng và integration test với Redis thực.

## 10. Caffeine: cache cục bộ cũng có thể gặp lỗi

Caffeine hoạt động trong JVM, không có round-trip Redis, nhưng **không phải lúc nào load cũng thành công**.

Có thể có:

- `Cache.getIfPresent(key)` trả null vì native Caffeine không có value.
- `Cache.get(key, loader)` gọi loader rồi loader ném exception.
- `LoadingCache.get` trả lỗi từ loader.
- Async loader future hoàn tất exceptionally hoặc bị cancellation.
- Cache entry bị eviction/expire; đây là miss dự kiến.
- Ứng dụng vượt heap budget hoặc GC pause kéo dài; không nên coi đây là một “miss thông thường”.
- `refreshAfterWrite` có cơ chế refresh/lỗi tùy mode; cần kiểm tra behavior của provider thật.

### Phân biệt hai đường đọc

```java
ProductCard cached = caffeineCache.getIfPresent(key);
```

Trả null khi không có value trong native cache; đó là **cache miss**, không chứng minh nguồn không có product.

```java
ProductCard value =
    caffeineCache.get(key, k -> repository.loadCard(k));
```

Đường này **gộp lookup và loader**. Nếu repository timeout, lỗi có thể đi qua đường loader. Đừng gắn nhãn lỗi đó là **CACHE_UNAVAILABLE** chỉ vì stack trace đi qua Caffeine: nguyên nhân thực là **SOURCE_UNAVAILABLE**.

**Phân loại theo nơi lỗi bắt đầu**, không chỉ theo tên class wrapper ngoài cùng.

## 11. Spring Cache: `Cache.get(key)` và cached null

Spring Cache abstraction có:

```java
Cache.ValueWrapper wrapper = cache.get(key);
```

Hợp đồng quan trọng:

- `wrapper == null` thường biểu diễn cache không có mapping → **MISS**.
- `wrapper != null` cho biết có mapping, nhưng `wrapper.get()` **có thể là null** nếu implementation cho phép cached null.
- Nếu `cache.get(key)` ném lỗi provider, đó là **CACHE ERROR**.
- `Cache.get(key, Callable)` có thể gọi source loader trong cùng API; exception ở đây cần phân biệt **loader failure** với lỗi backend.

Ví dụ:

```java
Cache.ValueWrapper wrapper = cache.get(key);

if (wrapper == null) {
    // Cache MISS.
} else {
    Object value = wrapper.get();
    // value có thể null theo chính sách provider.
}
```

Không làm:

```java
Object value = cache.get(key).get(); // NPE khi MISS.
```

Và không kết luận `value==null` nhất thiết là miss trên mọi Spring Cache implementation. Với Caffeine native và Spring adapter, cách hỗ trợ null có thể khác vì Spring có cơ chế sentinel/adaptation.

## 12. `@Cacheable` có thể che sự khác biệt nếu không instrument

Một method:

```java
@Cacheable(
    cacheNames = "productCard",
    key = "#p0.tenantId().toString() + ':' + #p0.productId().toString()"
)
public ProductCard read(ProductKey key) {
    return repository.loadCard(key);
}
```

Từ phía controller, chỉ thấy trả `ProductCard` hoặc exception. Nhưng tại cache interceptor có thể có:

1. HIT → **không gọi body method**.
2. MISS → gọi repository, rồi put cache.
3. Cache GET error → tùy `CacheErrorHandler`, có thể **propagate lỗi hoặc bỏ qua cache** để gọi repository.
4. Cache PUT error → method đã lấy được source value nhưng lưu cache thất bại; error có thể được xử lý theo cấu hình.
5. Loader/source error → lỗi từ repository, không phải cache miss.

**Nếu chỉ đếm các lần repository chạy**, có thể nhầm MISS hợp lệ với CACHE_UNAVAILABLE khiến fallback. Cần metric ở cache operation, không chỉ ở business method.

### Bẫy self-invocation

Trong Spring proxy mode thông thường, `this.readCached(...)` gọi bên trong cùng bean có thể bỏ qua caching interceptor. Kết quả mọi request đều truy vấn DB. Đây là **bypass cấu hình/proxy**, không phải Redis miss hoặc Redis outage.

Phải test qua Spring bean/proxy thực tế và kiểm tra runtime `CacheManager`/cache adapter đúng.

## 13. `CacheErrorHandler`: xử lý lỗi không đồng nghĩa sửa cache

Spring Cache cho phép cấu hình `CacheErrorHandler` cho lỗi ở các cache operations tương ứng, gồm GET/PUT/EVICT/CLEAR.

Có hai cách xử lý phổ biến:

- **Propagate:** để lỗi cache lên caller. Phù hợp khi không có nguồn fallback an toàn, hoặc operation lỗi mang rủi ro correctness.
- **Suppress/log:** bỏ qua lỗi cache nhằm cho code tiếp tục trong một số tình huống, ví dụ cache GET lỗi nhưng nguồn vẫn phục vụ được.

**Suppress GET error thường khiến hệ thống tiếp tục như cache miss ở tầng annotation**, gọi method/source loader. Đây là **fail-open về availability**, không có nghĩa Redis đã trả miss. Nếu không instrument lỗi bị suppress, dashboard có thể cho thấy DB load tăng nhưng cache “không có lỗi”.

### Phác thảo một handler có phân biệt

```java
import org.springframework.cache.Cache;
import org.springframework.cache.interceptor.CacheErrorHandler;

final class ReadFallbackCacheErrorHandler
        implements CacheErrorHandler {

    @Override
    public void handleCacheGetError(
            RuntimeException exception, Cache cache, Object key) {
        // Emit metric: cache_get_error, region, exception family.
        // KHÔNG log raw key nếu có tenant/user/PII.
        // Chỉ suppress GET nếu source fallback có budget ở tầng khác.
    }

    @Override
    public void handleCachePutError(
            RuntimeException exception, Cache cache,
            Object key, Object value) {
        // Cache write failed: source read có thể vẫn thành công.
        // Nếu write failure là không thể chấp nhận, propagate.
        // Ví dụ này intentionally propagate để caller biết.
        throw exception;
    }

    @Override
    public void handleCacheEvictError(
            RuntimeException exception, Cache cache, Object key) {
        // Eviction failure có thể giữ stale entry -> không bỏ qua vô điều kiện.
        throw exception;
    }

    @Override
    public void handleCacheClearError(
            RuntimeException exception, Cache cache) {
        throw exception;
    }
}
```

Đây là **minh họa chính sách**, không phải cấu hình nên bật nguyên mẫu trong mọi service. Cần đăng ký handler qua cách Spring version đang dùng, ví dụ một `CachingConfigurer` phù hợp, và **test thứ tự interceptor cùng source fallback**.

### Vấn đề của suppress

Nếu GET lỗi bị suppress mà không có source limiter, 50.000 request/s có thể dồn xuống PostgreSQL. Nếu EVICT lỗi bị suppress sau commit, một cached value cũ có thể còn được trả dù DB đã cập nhật. **Phải chọn policy riêng theo operation và nghiệp vụ**, không chỉ “ignore all errors”.

## 14. GET, PUT và EVICT lỗi có hậu quả khác nhau

| Thao tác | Khi lỗi | Rủi ro chính | Policy cần cân nhắc |
| --- | --- | --- | --- |
| **GET** | Không biết value có hay không | Miss giả dẫn tới DB storm | Fallback có giới hạn hoặc degrade |
| **PUT** | Không lưu được result mới | Hit rate giảm, cache có thể giữ value trước tùy đường update | Quan sát; kiểm consistency/stale policy |
| **EVICT** | Bản cũ có thể còn | Stale read sau DB commit | Retry/outbox, version floor, fail-closed nếu bắt buộc |
| **CLEAR** | Không chắc cache region đã rỗng | Bản cũ không bị xóa | Không khẳng định purge thành công khi lỗi |
| **LOCK/UNLOCK** | Outcome có thể không rõ | Duplicate loader, lease bị giữ, hoặc xóa sai lock | Token, lease, bounded wait, idempotency |
| **INCRBY** | Có thể đã áp dụng trước timeout | Double increment khi retry | Dedupe/event ID, CAS/reconciliation |

Một lần PUT thất bại **không nhất thiết** khiến response đọc nguồn hiện tại sai; nhưng nếu PUT tham gia giao thức refresh/version guard cho coherence, có thể ảnh hưởng future reads. Một lần EVICT thất bại có thể nghiêm trọng hơn GET lỗi.

**Không trộn lỗi đọc cache với lỗi duy trì consistency.**

## 15. Fail-open và fail-closed phụ thuộc loại dữ liệu

**Fail-open về cache read**: cache lỗi → vẫn cho phép đọc từ nguồn trong ngân sách để duy trì dịch vụ.

**Fail-closed**: nếu không thể đảm bảo dữ liệu/khả năng kiểm tra cần thiết, từ chối hoặc degrade thay vì trả kết quả chưa xác minh.

| Use case | Hướng xử lý khi cache lỗi |
| --- | --- |
| Trang mô tả sản phẩm công khai | Đọc DB/read model khi còn source budget |
| Gợi ý sản phẩm | Có thể bỏ qua recommendations hoặc trả fallback an toàn |
| Badge số notification | Có thể ẩn badge hoặc ghi “đang cập nhật”, không dựng số 0 giả |
| Dashboard vận hành bounded-stale | Có thể trả stale trong hard freshness deadline và gắn `asOf` |
| Báo cáo đã chốt | Lấy artifact/snapshot bền vững, không coi Redis là nguồn |
| Số lượng hàng còn bán | Quyết định giữ/trừ tồn kho ở transaction nguồn |
| Quyền đã bị thu hồi | Phải kiểm quyền ở nguồn/chính sách đáng tin; không fail-open từ cache sai |
| Hạn mức thanh toán/rate limit an ninh | Không vô hiệu hóa kiểm soát chỉ vì Redis lỗi |
| Nhận dạng hoặc token xác thực | Không coi không lấy được cache là “được phép” |
| Quy trình ghi có yêu cầu invalidation mạnh | Có retry/compensation/version check trước khi xác nhận consistency |

**“Cache là optional optimization” không có nghĩa mọi thao tác được phép bỏ qua cache error mà vẫn an toàn.** Nhiều tổ chức dùng Redis cho rate limiting, distributed lock hoặc session/auth; đó có thể là **dependency nghiệp vụ**, không còn là cache-aside best-effort.

## 16. Đặt authorization trước cả cache hit và fallback

Ví dụ không an toàn:

```java
@Cacheable(cacheNames = "orderById", key = "#orderId")
public Order read(UserPrincipal actor, UUID orderId) {
    authorization.assertCanRead(actor, orderId);
    return repository.load(orderId);
}
```

Nếu cache hit làm Spring bỏ qua thân method, `authorization.assertCanRead` có thể **không chạy**, đặc biệt nguy hiểm nếu key thiếu tenant/actor/visibility scope.

Một cấu trúc tốt hơn:

```text
API
  -> AuthorizedOrderFacade (always invoked)
       -> validate authenticated tenant/actor
       -> authorize scope/permission
       -> CachedOrderReader
            -> cache lookup / bounded source fallback
```

- Key có tenant ID và mọi chiều ảnh hưởng representation.
- Authorization không được bỏ qua vì cache HIT.
- Fallback nguồn vẫn phải query theo tenant scope; không dùng ID trần cho lookup vượt tenant.
- Không log raw key/token/email khi Redis error.
- Lỗi permission không được “sửa” thành cache miss.

**Lỗi cache tuyệt đối không phải lý do để nới lỏng kiểm soát quyền.**

## 17. TTL/expiration gây miss nhưng không phải lỗi Redis

Một entry có:

```text
Key: productCard:t-A:p-42:v3
Redis SET TTL: 30s
T=0  cache put
T=31 Redis GET -> nil
```

Đây là **expiration miss bình thường**. Redis vẫn đang phục vụ đúng. Nếu controller tự gọi lại PostgreSQL và nạp value, đó là chu kỳ cache-aside hợp lệ.

### Eviction và memory pressure

Nếu Redis configured `maxmemory` với eviction policy loại một key trước TTL, GET sau đó cũng có thể là miss. Điều đó **không phải command error**, nhưng có thể là tín hiệu capacity/policy đang khiến cache không đạt mục tiêu.

Phân biệt:

- **Operational symptom:** miss rate tăng do eviction.
- **Failure of Redis command:** timeout/error.
- **Business correctness:** source result và freshness policy.

Miss hợp lệ nhưng quá nhiều vẫn cần vận hành: tăng memory budget, sửa admission, TTL, key cardinality hoặc hot set chứ không chỉ mở circuit breaker.

## 18. Soft TTL, hard deadline và dữ liệu stale

Một cached envelope có thể chứa:

```json
{
  "schemaVersion": 3,
  "sourceRevision": 42,
  "validatedAt": "2026-12-05T03:00:00Z",
  "softRefreshAt": "2026-12-05T03:00:10Z",
  "hardExpiresAt": "2026-12-05T03:00:30Z",
  "payload": {
    "id": "p-42",
    "name": "Balo"
  }
}
```

Giả sử Redis vẫn giữ entry vật lý trong suốt 30 giây:

- Trước `softRefreshAt`: HIT_VALID nếu schema/scope/revision phù hợp.
- Sau `softRefreshAt` nhưng trước `hardExpiresAt`: có thể HIT_STALE, **phục vụ stale trong giới hạn** và trigger refresh theo policy.
- Sau `hardExpiresAt`: **không được phục vụ như valid hit**; nếu policy không cho stale xa hơn thì phải fail/degrade hoặc nạp nguồn.

**Cache physical TTL và business hard deadline là hai khái niệm khác.** Physical expiry quyết định khi nào backend xóa entry; hard deadline quyết định **ứng dụng còn được dùng entry hay không**.

### Một lỗi phổ biến

Nếu Redis key được đặt TTL=10 giây và bị xóa đúng lúc soft TTL, hệ thống **không còn value stale để fallback**. Muốn stale-if-error thực sự hoạt động, phải **có nơi giữ stale value** tới thời hạn được phép — ví dụ một envelope còn sống qua soft deadline nhưng bị chặn ở hard deadline — hoặc lưu bản backup tách biệt, với chính sách memory rõ.

## 19. `stale-if-error` không đồng nghĩa trả stale vô thời hạn

Có hai ý tưởng thường gặp:

1. **Stale-while-revalidate:** phục vụ bản cũ trong cửa sổ được phép trong khi làm mới.
2. **Stale-if-error:** khi làm mới lỗi, có thể trả bản cũ **trong một cửa sổ lỗi được cho phép**.

Trong HTTP có `Cache-Control: stale-while-revalidate=N`, `stale-if-error=N` theo protocol khi được hỗ trợ. Trong application cache Redis/Caffeine, ứng dụng phải **tự cài đặt hoặc dùng adapter có contract rõ**, không tự có chỉ vì gắn header HTTP.

Ví dụ:

```text
softRefreshAt = T+10s
hardExpiresAt = T+30s

T+15s Redis/DB tạm unavailable:
    Value T có thể dùng nếu nghiệp vụ cho phép.
    Response mang asOf=T và trạng thái STALE.

T+35s Redis/DB vẫn unavailable:
    Value vượt hard deadline -> không trả như số liệu hiện hành.
```

### Không áp stale cho mọi dữ liệu

- Trang danh mục công khai: có thể cho phép stale ngắn.
- Dashboard số liệu vận hành: có thể trả stale có nhãn.
- Trạng thái thanh toán/đơn hàng vừa ghi: có thể cần `minRevision` hoặc nguồn.
- Quyền truy cập đã thu hồi: không dùng stale authorization sai.
- Giá chốt đơn và số dư: phải kiểm tại nguồn/giao dịch.

**Stale fallback là một hợp đồng nghiệp vụ**, không phải biện pháp giảm lỗi “mặc định bật”.

## 20. Read-your-writes và `minRevision` khi cache gặp lỗi

Sau khi writer commit product revision 43, client có thể yêu cầu:

```text
GET product p-42
Required minRevision >= 43
```

Một L1 hit rev42 tuy còn TTL vẫn **không đạt yêu cầu**. Redis L2 rev42 cũng vậy. Nếu Redis lỗi, có thể fallback tới database/source, nhưng phải xác minh nguồn được đọc đủ mới (ví dụ đọc primary khi replica lag).

Một envelope:

```json
{
  "sourceRevision": 42,
  "hardExpiresAt": "2026-12-05T03:01:00Z",
  "payload": {"id":"p-42"}
}
```

Không đủ cho request cần rev43, dù `hardExpiresAt` chưa qua.

**HIT phải được kiểm theo request contract**, không chỉ theo sự tồn tại vật lý của key.

### Stale fill

Một loader rev42 có thể bắt đầu trước commit rev43 và kết thúc sau invalidate. Nếu nó ghi lại rev42 sau khi value cũ bị xóa, cache có thể “hồi sinh” bản cũ. `Cache GET` thành công/hit không giải quyết race này. Cần version-aware put, generation floor/tombstone hoặc kiểm nguồn theo chính sách.

## 21. Lỗi serializer/schema khác với missing key

Với Redis có thể xảy ra:

```text
GET key K -> có bytes JSON
JSON parse fail / unknown schema / required field missing
```

Đây là **CACHE_DECODE_ERROR**.

Không nên coi là MISS bình thường rồi **lặp đi lặp lại nạp nguồn** mà không xử lý entry hỏng:

- Một entry hỏng có thể vẫn ở Redis qua nhiều request.
- Nó có thể xuất hiện do rolling deploy hai phiên bản serializer.
- Một ứng dụng cũ có thể không đọc được schema mới.
- Có thể có dữ liệu sai tenant/visibility hoặc lỗi bảo mật.
- Người sửa code tưởng tăng hit rate nhưng thực ra chỉ che sự cố incompatible serialization.

### Các hành động có thể cân nhắc

1. Log có kiểm soát **cache region, schema version, codec error family**.
2. Đánh dấu decode error metric riêng.
3. Nếu policy cho phép, invalidate **đúng key**/namespace hỏng rồi nạp nguồn qua budget.
4. Không “best effort” deserialize thiếu field bắt buộc cho quyết định tài chính/quyền.
5. Dùng schema/version namespace, backward-compatible rollout hoặc dual-read/dual-write có giới hạn khi cần.
6. Test rolling deployment và rollback với Redis data thật.

**Không retry JSON parsing 100 lần**; retry hữu ích cho lỗi tạm thời, không phải schema không tương thích đã được lưu cố định.

## 22. Một kiểu kết quả cache tường minh trong Java

Thay vì để `null` gánh tất cả ý nghĩa, có thể mô hình hóa:

```java
import java.time.Instant;

sealed interface CacheRead
    permits CacheHit, CacheMiss, CacheUnavailable, CacheInvalid {}

record CacheHit(
    ProductCard value,
    long sourceRevision,
    Instant hardExpiresAt
) implements CacheRead {}

record CacheMiss() implements CacheRead {}

record CacheUnavailable(
    String operation,
    Throwable cause
) implements CacheRead {}

record CacheInvalid(
    String reason,
    Throwable cause
) implements CacheRead {}

record ProductCard(
    String productId,
    String name,
    long priceMinor
) {}
```

Ở đây `CacheHit` có payload miền ProductCard, **không gồm Domain NOT_FOUND**. Nếu muốn negative caching, dùng thêm một kiểu `CachedProductOutcome` hoặc sealed domain result riêng với thời hạn tương ứng.

Lợi ích:

- Compiler/call site buộc cân nhắc nhiều trạng thái.
- Metric có outcome rõ.
- Không có fallback ẩn trong Redis adapter.
- Dễ test error injection.
- Có thể phân biệt stale/invalid sau khi đọc được envelope.

**Đừng đưa raw `Throwable` ra response JSON**; nó chỉ dành cho xử lý/log nội bộ, nơi cần redact thông tin nhạy cảm.

## 23. Redis adapter minh họa: nil, IO error và decode error

Một đường adapter dùng `StringRedisTemplate` và Jackson:

```java
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.dao.DataAccessException;
import org.springframework.data.redis.core.StringRedisTemplate;

import java.time.Instant;

record ProductEnvelope(
    int schemaVersion,
    long sourceRevision,
    Instant hardExpiresAt,
    ProductCard payload
) {}

final class RedisProductCache {
    private final StringRedisTemplate redis;
    private final ObjectMapper mapper;

    RedisProductCache(StringRedisTemplate redis, ObjectMapper mapper) {
        this.redis = redis;
        this.mapper = mapper;
    }

    CacheRead get(String key) {
        final String json;
        try {
            json = redis.opsForValue().get(key);
        } catch (DataAccessException ex) {
            // Redis error, NOT a cache miss.
            return new CacheUnavailable("GET", ex);
        }

        if (json == null) {
            // Redis successfully answered: key absent.
            return new CacheMiss();
        }

        final ProductEnvelope envelope;
        try {
            envelope = mapper.readValue(json, ProductEnvelope.class);
        } catch (JsonProcessingException ex) {
            return new CacheInvalid("DECODE_ERROR", ex);
        }

        if (envelope.schemaVersion() != 3
                || envelope.payload() == null
                || envelope.hardExpiresAt() == null) {
            return new CacheInvalid("BAD_ENVELOPE", null);
        }

        return new CacheHit(
            envelope.payload(),
            envelope.sourceRevision(),
            envelope.hardExpiresAt()
        );
    }
}
```

Đây là **ví dụ tự chứa về phân loại**, không phải cache library hoàn chỉnh. Cần thêm key construction, metrics, timeout, object mapper hỗ trợ `Instant`/Java records, encoder, cache write/invalidation, circuit breaker, kiểm tra tenant scope và exception mapping theo Redis driver/version thực tế.

### Những gì adapter cố ý không làm

- Không tự gọi PostgreSQL.
- Không biến lỗi thành `CacheMiss`.
- Không tự coi expired value là HIT_VALID.
- Không mặc định xóa entry hỏng (cần policy).
- Không quyết định authorization thay API façade.
- Không che Redis outage bằng unbounded retry.

Ứng dụng có thể bắt thêm các runtime exceptions cụ thể của driver/codec, nhưng tránh `catch (Exception) { return Miss; }`. Lỗi lập trình/bug không nên bị chuyển âm thầm thành lỗi Redis.

## 24. Service orchestration: mỗi outcome đi một nhánh

Một cách diễn đạt có chủ ý về boundary:

```java
public ProductCard readProduct(UserPrincipal actor, ProductKey key) {
    authorization.assertCanRead(actor, key);

    CacheRead cached = redisCache.get(cacheKey(key));

    if (cached instanceof CacheHit hit) {
        boolean withinDeadline =
            clock.instant().isBefore(hit.hardExpiresAt());

        if (withinDeadline &&
            hit.sourceRevision() >= requiredMinRevision(actor, key)) {
            return hit.value();
        }
        // Value tồn tại nhưng không đạt freshness/version.
        metrics.increment("cache_read_invalid_freshness");
    }

    if (cached instanceof CacheUnavailable) {
        metrics.increment("cache_read_unavailable");
    } else if (cached instanceof CacheInvalid) {
        metrics.increment("cache_read_invalid");
    } else if (cached instanceof CacheMiss) {
        metrics.increment("cache_read_miss");
    }

    // Bounded source loader, not unconditional DB fallback.
    return sourceLoader.loadWithBudget(key);
}
```

Đây là **phác thảo service** cần `UserPrincipal`, `ProductKey`, `authorization`, `clock`, `metrics`, `sourceLoader` và chính sách revision thực. `loadWithBudget` phải xử lý riêng `SOURCE_NOT_FOUND` và `SOURCE_ERROR` thay vì trả một ProductCard không có khái niệm lỗi.

Điểm quan trọng: **cùng fallback có thể được gọi sau MISS hoặc ERROR, nhưng metric và admission khác nhau**. Khi cache lỗi hàng loạt, source budget mới là rào bảo vệ.

## 25. Source loader phải phân biệt lỗi nguồn với cache lỗi

Lúc đọc nguồn, cần tách:

```text
DB query succeeded, 1 row -> FOUND
DB query succeeded, 0 rows -> NOT_FOUND
DB connection pool exhausted -> SOURCE_UNAVAILABLE
SQL query timeout -> SOURCE_TIMEOUT
DB constraint/version conflict -> SOURCE_CONFLICT
Authorization denied -> FORBIDDEN
```

Không viết:

```java
try {
    return repository.findById(id).orElse(null);
} catch (Exception ignored) {
    return null; // Trộn NOT_FOUND với SOURCE_UNAVAILABLE.
}
```

Nếu cache có thể lưu negative entry, **chỉ cache NOT_FOUND đã được xác minh tại nguồn**, theo đúng scope và thời hạn.

### Một anti-pattern có hai tầng im lặng

```text
Redis GET timeout -> adapter returns null
DB query timeout -> repository returns null
Controller sees null -> HTTP 404
```

Lỗi dữ liệu giả là hậu quả nghiêm trọng hơn việc trả một lỗi rõ ràng. Khi không xác minh được trạng thái order/product do hạ tầng lỗi, một **5xx/503 có correlation ID** thường trung thực hơn 404 giả, trừ khi chính sách security cần che chi tiết nhưng vẫn phân loại nội bộ đúng.

## 26. Có nên bỏ qua lỗi cache GET để luôn ưu tiên availability?

Có thể, nhưng phải đặt điều kiện:

- Nguồn có đường fallback và có thể truy cập.
- Request có deadline đủ.
- Fallback được giới hạn concurrency/QPS.
- Không làm sai authorization, revision/freshness contract.
- Lỗi được instrument thành `CACHE_UNAVAILABLE`.
- Có circuit breaker ngăn mỗi request retry Redis đang chết.
- Có degraded mode/queue shedding khi nguồn vượt ngân sách.

Nếu không đáp ứng, việc “ignore cache exception” có thể **phá hỏng nguồn** và khiến sự cố lan rộng.

### Không chọn policy đồng nhất mọi endpoint

Ví dụ:

- `/catalog`: có thể fail-open sang projection/DB.
- `/checkout/confirm`: không dùng Redis cache làm nguồn quyết định tồn kho/giao dịch.
- `/admin/report-final`: cần đọc report snapshot bền vững hoặc báo unavailable, không tự dùng số cũ.
- `/authz`: kiểm quyền phải đúng; không fail-open từ lỗi Redis nếu không có nguồn quyền thay thế đáng tin.
- `/recommendations`: có thể bỏ qua section suggestions mà giữ chức năng mua hàng.

**Khả năng chịu lỗi là một chính sách theo use case, không phải một cờ `ignoreRedisErrors=true` cho toàn hệ thống.**

## 27. Retry: chỉ xử lý lỗi có khả năng tạm thời

Một ứng dụng không nên retry mọi lỗi giống nhau.

| Lỗi | Retry? | Vì sao |
| --- | --- | --- |
| Cache MISS | Không retry GET liên tục; dùng source loader | Không có lý do key tự xuất hiện tức thì |
| Redis transient timeout | Có thể 0–1 lần trong budget, tùy operation | Có thể hồi phục; nhưng retry nhiều gây thêm tải |
| `MOVED`/`ASK` | Client Cluster-aware xử lý theo protocol | Định tuyến, không phải business miss |
| Redis AUTH/ACL sai | Thường không retry nóng | Cần sửa credentials/config |
| Invalid JSON/schema | Không retry giống transient | Entry vẫn sai đến khi sửa/invalidate |
| Source `NOT_FOUND` hợp lệ | Không retry chỉ để đổi thành FOUND | Negative policy tùy nghiệp vụ |
| DB transient timeout | Có thể retry có giới hạn nếu read safe | Phải xét load và request deadline |
| Redis `INCRBY` timeout | Không retry mù | Lệnh có thể đã áp dụng |
| EVICT lỗi sau commit | Retry/durable invalidation theo policy | Giữ bản cũ ảnh hưởng correctness |

Một phương trình đơn giản về retry budget:

\[
T_{\text{retry total}}
\le T_{\text{request deadline}}
- T_{\text{other work}}
\]

Nếu deadline request chỉ 200ms mà Redis GET đã mất 150ms, thêm ba retry mỗi lần 150ms là vô ích.

### Backoff có jitter

Với retry được phép, dùng backoff và jitter để tránh hàng nghìn JVM retry đồng pha. Không làm `while(true) { redis.get(key); }` trên hot path. **Timeout phải bao gồm connect, pool acquire, command và tổng request** theo công cụ đang dùng.

## 28. Circuit breaker và trạng thái mở mạch

Circuit breaker giúp tránh gọi một cache backend đang lỗi liên tục.

```mermaid
stateDiagram-v2
    [*] --> CLOSED
    CLOSED --> OPEN: Tỷ lệ lỗi vượt ngưỡng
    OPEN --> HALF_OPEN: Hết cooldown
    HALF_OPEN --> CLOSED: Probe thành công theo policy
    HALF_OPEN --> OPEN: Probe thất bại
```

Ở trạng thái `OPEN`:

- Không liên tục gọi Redis theo cùng đường gây timeout.
- Request có thể sử dụng fallback với source budget hoặc trả degraded.
- Có metric `circuit_state` và open duration.
- Khi half-open, probe **có giới hạn** để tránh tạo wave mới.

### Không gộp mọi outcome thành circuit failure

- Cache miss hợp lệ **không phải** failure.
- Entry expired **không phải** failure.
- Một lỗi serializer cố định có thể cần alert/deployment rollback, không nhất thiết mở mạch network cho mọi key.
- Lỗi credential cấu hình là vấn đề cần sửa, không phải tín hiệu retry liên tục.
- Có thể dùng breaker khác cho Redis GET và DB loader theo cấu trúc hệ thống.

**Circuit breaker không sinh thêm DB capacity**. Nếu Redis circuit open, nguồn vẫn cần bulkhead/limit.

## 29. Bulkhead: bảo vệ PostgreSQL khi Redis hỏng

Giả sử:

```text
API traffic:          50.000 requests/s
Caffeine L1 hit:      90%
Redis L2 hit:         80% trên L1 miss
Source safe budget:   700 aggregate loads/s
```

Khi cả hai cache hoạt động:

\[
Q_{\text{L2}}=50.000(1-0{,}90)=5.000/s
\]

\[
Q_{\text{source}}=5.000(1-0{,}80)=1.000/s
\]

Trong giả định này, **ngay trạng thái bình thường** nguồn đã chịu 1.000 loads/s, **vượt budget 700/s**. Thiết kế chưa đạt yêu cầu trước khi Redis hỏng. Cần cải thiện hit, batching, projection hoặc giảm nguồn loads.

Nếu Redis unavailable:

\[
Q_{\text{source fallback candidate}}=5.000/s
\]

tức **gấp 5 lần** mức tải nguồn trước đó và hơn **7 lần** budget an toàn 700/s.

### Vì sao cần tách điều kiện trước khi nói “degrade”

Không thể chọn fallback unlimited chỉ vì mọi request đều quan trọng. Cần:

- Giới hạn concurrency source.
- Giới hạn request rate theo nhóm endpoint/tenant.
- Single-flight với key hot.
- Queue hữu hạn, timeout chờ permit.
- Trả degraded/503 có kiểm soát khi hết permit.
- Ưu tiên đường giao dịch cần nguồn hơn analytics/recommendations.
- Cảnh báo cả **source QPS baseline** lẫn traffic sau outage.

**Một lỗi cache không được tự động gây lỗi nguồn.**

## 30. Local semaphore không phải giới hạn toàn cụm

Một ví dụ Java:

```java
import java.util.concurrent.Semaphore;
import java.util.concurrent.TimeUnit;

final class BoundedSourceLoader {
    private final Semaphore permits = new Semaphore(12);
    private final ProductRepository repository;

    BoundedSourceLoader(ProductRepository repository) {
        this.repository = repository;
    }

    ProductCard load(ProductKey key) {
        boolean acquired = false;
        try {
            acquired = permits.tryAcquire(40, TimeUnit.MILLISECONDS);
            if (!acquired) {
                throw new SourceBusyException("source capacity exceeded");
            }
            return repository.loadCard(key);
        } catch (InterruptedException interrupted) {
            Thread.currentThread().interrupt();
            throw new SourceBusyException("interrupted", interrupted);
        } finally {
            if (acquired) {
                permits.release();
            }
        }
    }
}
```

`ProductRepository`, `ProductKey` và `SourceBusyException` là kiểu ứng dụng cần khai báo. `tryAcquire(40ms)` là hạn **chờ permit**, không tự giới hạn duration của JDBC query. Cần timeout ở driver/DB riêng.

Nếu có 20 JVM, mỗi JVM cho phép 12 source loads đồng thời:

\[
L_{\max,\text{cluster}}\approx20\times12=240
\]

Đây là **trần từ các local semaphores**, không phải giới hạn cluster-wide được điều phối. Khi autoscale lên 40 JVM, số có thể tăng lên 480. Nếu DB chịu tối đa 150 concurrent queries an toàn, mỗi-instance 12 vẫn quá cao. Cần quota theo autoscale, limiter tập trung ở nguồn hoặc điều phối khác.

## 31. Single-flight: giảm trùng load nhưng không chữa cache outage toàn diện

Với một key hot K:

```text
500 concurrent requests K
  -> local Caffeine get(key, loader)
  -> một loader trong một cache instance/JVM nếu coalescing đúng
  -> các caller khác đợi loader
```

Single-flight có thể giảm **source load trùng cho cùng key**. Nhưng:

- 500 key khác nhau vẫn có thể tạo 500 loaders.
- 20 JVM có thể có 20 loaders cùng K.
- Loader lỗi có thể khiến follower retry đồng loạt.
- Waiters vẫn chiếm memory/thread/futures.
- Không tạo distributed transaction hoặc data version guard.
- Redis shared cache chỉ chia sẻ value **sau khi có một lần put hợp lệ**.

### Khi leader lỗi

```text
200 follower chờ một loader K
Leader DB timeout
200 caller nhận lỗi
Mọi caller retry ngay -> 200 lượt load mới
```

Cần error cooldown phù hợp, retry backoff+jitter, request deadline, bounded waiter count và source circuit breaker. Không cache lỗi DB như `NOT_FOUND` chỉ để ép follower khỏi retry.

## 32. Khi cache read lỗi, có nên trả stale L1?

Có thể với một số read model:

```text
Caffeine L1 có snapshot validatedAt=T0
Redis L2 unavailable tại T0+15s
Hard deadline của snapshot T0+30s
```

Nếu nghiệp vụ cho phép stale trong 30 giây, ứng dụng có thể trả snapshot L1 đến hard deadline, kèm `asOf` và trạng thái phù hợp. Nhưng:

- L1 có thể còn entry vật lý lâu hơn hard deadline.
- Source revision có thể đã thay đổi.
- User có thể yêu cầu minRevision mới hơn.
- Authorization phải được kiểm tra trước hit.
- Nếu đang quyết định thanh toán/tồn kho, stale có thể không được phép.
- L1 ở các JVM khác có thể giữ các revision khác nhau.

**Fallback stale phải có nguồn/độ cũ rõ**, không phải “bất cứ object còn nằm trên heap” đều được dùng.

## 33. L1 Caffeine + L2 Redis: lỗi mỗi tầng có nghĩa riêng

```mermaid
flowchart TD
    R[Authorized read] --> L1{Caffeine L1}
    L1 -->|HIT_VALID| V[Return value]
    L1 -->|MISS| L2{Redis L2}
    L1 -->|HIT_STALE| SP[Check stale policy / minRevision]
    SP -->|Không đạt| L2
    L2 -->|HIT_VALID| PRO[Promote L1, giữ deadline nguồn]
    PRO --> V
    L2 -->|MISS| LOAD[Bounded source loader]
    L2 -->|ERROR| FB{Degrade policy + source budget}
    FB -->|Allowed| LOAD
    FB -->|No capacity| ERR[Explicit unavailable / fail-closed]
    LOAD --> DB[(Authoritative source)]
```

### Ba lỗi cần phân biệt

1. **L1 MISS, L2 HIT:** bình thường; promote và trả value.
2. **L1 MISS, L2 MISS:** bình thường; một loader được phép nạp nguồn.
3. **L1 MISS, L2 ERROR:** lỗi backend; không gọi nguồn vô hạn, phải ghi metric degraded.

Nếu L1 cache adapter bị lỗi do custom code/serialization, đó là một lỗi **khác** với Redis outage. Có thể bypass L1 và thử L2 trong budget nếu hợp đồng cho phép, nhưng đừng che lỗi cấu hình vĩnh viễn.

**Hai `CacheManager` không tự tạo pipeline này.** Phải có adapter/tiered cache thực sự điều phối các trạng thái.

## 34. Cache write lỗi: giữ response hay bắt người dùng đợi?

Giả sử:

```text
T0 cache miss
T1 DB load thành công: ProductCard rev42
T2 Redis SET timeout
```

Ứng dụng **đã có source value hợp lệ**. Nếu cache chỉ là tối ưu đọc, có thể trả ProductCard cho client và ghi nhận `cache_put_error`; request không cần thất bại chỉ vì cache chưa lưu được value.

Nhưng cần phân biệt:

- **Read-through PUT của một snapshot mới:** cache write lỗi thường chủ yếu ảnh hưởng hit rate và future load.
- **Invalidation/PUT bảo đảm freshness sau cập nhật:** cache write thất bại có thể khiến các reader khác vẫn thấy bản cũ.
- **Cache dùng làm session/state/lock:** write error có thể ảnh hưởng tính đúng đắn, không nên tự fail-open.
- **Cached result chứa thông tin nhạy cảm:** sai cache key/serializer có thể dẫn tới rò rỉ, phải fail-closed khi không xác minh được scope.

**Không thiết kế một chính sách “ignore all Redis writes” dùng chung** cho cả read optimization và consistency protocol.

## 35. Lỗi eviction/invalidation sau DB commit

Writer cập nhật dữ liệu:

```text
T0 begin transaction
T1 UPDATE product -> revision 43
T2 COMMIT
T3 evict cache key K
T4 Redis timeout tại T3
```

Nếu ứng dụng bỏ qua lỗi tại T4 và không có đường phục hồi, một cache entry rev42 có thể được phục vụ tới TTL hoặc lâu hơn tùy cấu hình. **Đây không phải một cache miss**; là **invalidation failure** tác động correctness.

Biện pháp:

- Phát event **sau commit** có retry.
- Transactional outbox/CDC khi cần durable invalidation.
- Version/generation key giúp tránh đọc entry cũ.
- Read-your-writes `minRevision` với request quan trọng.
- TTL/hard freshness giới hạn cửa sổ stale.
- Reconciliation và dead-letter monitoring.

Một listener in-process `AFTER_COMMIT` không tự bền vững nếu app crash sau commit trước khi gửi event. Nếu freshness SLO nghiêm ngặt, cần đường phục hồi.

## 36. Stale fill: race không phải lỗi Redis

```mermaid
sequenceDiagram
    participant A as Reader A
    participant DB as PostgreSQL
    participant W as Writer
    participant C as Redis
    A->>DB: Read product rev42
    DB-->>A: Rev42
    W->>DB: UPDATE rev43; COMMIT
    W->>C: DEL cache K thành công
    A->>C: SET cache K rev42 sau DEL
    Note over C: Stale fill dù Redis hoàn toàn khỏe
```

Nếu Redis GET ở T cuối trả value rev42, đó có thể là **cache HIT về mặt hạ tầng** nhưng **dữ liệu sai về freshness** theo hợp đồng. Không được gọi tình huống này là “Redis lỗi”.

### Cách bảo vệ

- Version-aware put so revision.
- Generation/floor/tombstone tồn tại qua DELETE nếu cần.
- Atomic compare-and-put trong cache nếu phù hợp.
- Invalidation sau commit, có retry/reconciliation.
- Check `minRevision` theo request.
- Nguồn có thẩm quyền cho quyết định không được stale.

**Một HIT không tự đồng nghĩa “đúng và mới”.** Cần cả cache operation success lẫn policy validation success.

## 37. Tải nguồn tăng do miss hợp lệ cũng cần bảo vệ

Cache miss không phải lỗi, nhưng **miss storm** vẫn có thể xảy ra:

- Rolling deployment đổi key namespace v3→v4.
- Toàn cụm Caffeine restart lúc traffic cao.
- TTL đồng pha, hàng nghìn key expire cùng lúc.
- Redis eviction do maxmemory áp lực.
- Một chiến dịch marketing tạo vô số key mới.
- Hot keys được invalidate đồng thời.

Vì vậy source loader không thể chỉ áp bulkhead **khi Redis error**. Ngay cả `MISS` hợp lệ cũng cần:

- Single-flight per key.
- Admission control theo query cost.
- Bulkhead/concurrency limit.
- Warmup/precompute có chọn lọc.
- TTL jitter/refresh planning.
- Capacity sizing/eviction monitoring.
- Retry budget và queue shedding.

Điều khác nhau là **triage và recovery**: miss bình thường cần tối ưu hit/capacity; cache error cần sửa backend/connectivity/config và bảo vệ fallback.

## 38. Cache lỗi không đồng nghĩa Redis server đã chết

Lỗi có thể xảy ra ở nhiều lớp:

```text
Application
  -> Spring Cache interceptor / custom adapter
  -> Serializer / key encoder
  -> Redis client / connection pool
  -> Network / TLS
  -> Redis node / shard / Cluster
```

Một số trường hợp:

| Lớp | Lỗi | Cách điều tra |
| --- | --- | --- |
| Key generation | Tenant ID bị thiếu, key invalid | Kiểm key contract và tests |
| Spring proxy | Self-invocation không đi qua cache | Kiểm bean/method call path |
| Codec | JSON format/schema mismatch | Kiểm serializer version, rolling deploy |
| Connection pool | Chờ pool timeout | Kiểm pool size, leaked connections, latency |
| Network | TLS/DNS/reset/packet loss | Kiểm network errors và endpoints |
| Redis node | CPU latency, eviction/OOM | Kiểm node metrics, maxmemory/policy |
| Redis Cluster | MOVED/ASK/resharding | Kiểm topology refresh/retry budget |
| Cache policy | Entry quá cũ hoặc scope sai | Kiểm TTL, hard deadline, auth |
| Source loader | PostgreSQL timeout | Không gắn nhãn là Redis failure |

**Đừng tăng TTL vô điều kiện để “chữa timeout”** nếu nguyên nhân là pool exhaustion hoặc cluster routing; hành động ấy có thể kéo dài stale data mà không xử lý lỗi gốc.

## 39. Spring reactive/async cache: lỗi có thể đến sau khi method trả về

Trong Spring Framework hỗ trợ caching cho `CompletableFuture`, Reactor `Mono`/`Flux` (từ mốc 6.1 và tùy provider), cache operation hoặc source loader có thể **hoàn tất bất đồng bộ**. Khi đó:

- Lỗi có thể xuất hiện trong `CompletableFuture` exceptional completion.
- Reactive publisher có thể phát `onError` sau khi subscribe.
- Lỗi Redis async lookup cần phân biệt với **empty completion**.
- `Mono.empty()` từ nguồn có thể là kết quả hợp lệ; không có nghĩa cache miss hay Redis unavailable.
- `CacheErrorHandler` không nên được giả định xử lý **mọi lỗi phát ra sau method return** giống đường synchronous.

Ví dụ nguy hiểm:

```java
Mono<ProductCard> read(ProductKey key) {
    return redisReactiveLookup(key)
        .onErrorResume(error -> Mono.empty())
        .switchIfEmpty(repository.loadReactive(key));
}
```

Code này **che mọi lỗi thành empty**, khiến fallback không biết Redis lỗi hay thật sự không có key. Nó còn có thể che schema/security failures nếu catch quá rộng.

### Một hướng tốt hơn

```text
reactiveRedisLookup(key):
    onNext(Hit(value)) | onNext(Miss)
    onNext(Unavailable(error)) | onNext(Invalid(reason))

service:
    flatMap by explicit outcome
    budgeted source fallback
    preserve source onError as source failure
```

Dùng reactive client hỗ trợ nonblocking thực sự nếu chạy WebFlux; đừng gọi `StringRedisTemplate.opsForValue().get` trực tiếp trên event loop rồi mong `Mono` làm I/O thành nonblocking.

## 40. HTTP response khi cache và nguồn cùng lỗi

Một API cần tránh:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"available":false}
```

nếu server chỉ không xác minh được nguồn vì Redis/DB outage.

Một hợp đồng trung thực hơn cho endpoint không thể phục vụ:

```http
HTTP/1.1 503 Service Unavailable
Content-Type: application/problem+json
Cache-Control: no-store
Retry-After: 5

{
  "type": "about:blank",
  "title": "Service temporarily unavailable",
  "status": 503,
  "detail": "The requested state could not be verified."
}
```

`Retry-After` chỉ nên gửi khi có hướng dẫn retry phù hợp; `5` ở đây là ví dụ, không phải lời hứa hệ thống chắc hồi phục sau 5 giây. Không expose Redis host, internal stack trace hoặc keys nhạy cảm ra public response.

### Nếu trả stale có chủ đích

API có thể chọn response có metadata:

```json
{
  "state": "STALE_BUT_ALLOWED",
  "asOf": "2026-12-05T03:00:00Z",
  "hardExpiresAt": "2026-12-05T03:00:30Z",
  "product": {"id":"p-42","name":"Balo"}
}
```

Chỉ dùng nếu **policy cho phép và deadline chưa qua**, không phải một cách luôn trả 200 để giấu mọi lỗi.

## 41. Observability: phân biệt MISS và ERROR bằng metric

Không nên chỉ có một counter `cache_miss_total` cho mọi thất bại.

| Metric | Mục đích |
| --- | --- |
| `cache_lookup_total{outcome="hit/miss/error/invalid/stale"}` | Biết cache trả được gì |
| `cache_command_error_total{family="timeout/auth/cluster/codec"}` | Phân loại lỗi |
| `cache_get_latency_seconds` p95/p99 | Phát hiện Redis chậm ngay trước outage |
| `cache_put_error_total` | Cache write failure |
| `cache_evict_error_total` | Invalidation failure ảnh hưởng độ mới |
| `cache_circuit_state` | Circuit open/half-open |
| `cache_fallback_attempt_total{reason=...}` | Tải fallback do miss hay error |
| `source_load_total{outcome="found/notfound/error"}` | Kết quả thực của nguồn |
| `source_load_inflight`, `source_load_duration_seconds` | Source concurrency và p99 |
| `source_bulkhead_rejected_total` | Đã vượt budget chưa? |
| `coalesced_load_total` / waiter latency | Single-flight có hiệu quả không? |
| `redis_evicted_keys`, `redis_expired_keys` | Tách eviction/expiry khỏi command failure |
| `redis_memory_used`, connection pool wait | Điều tra capacity |
| `cache_revision_gap` / `commit_to_visible_lag` | Cache hit có stale vượt SLO? |
| `http_503_total`, `http_404_total` | Phát hiện 404 giả hoặc degrade bất thường |

### Hit rate phải có denominator rõ

\[
H=\frac{N_{\text{hits}}}
{N_{\text{hits}}+N_{\text{misses}}}
\]

Nếu bỏ các lookup errors khỏi mẫu số, hit rate có thể nhìn **cao giả** trong outage. Có thể công bố **hit rate trên successful cache lookups**, đồng thời báo **cache availability/error rate** riêng.

\[
A_{\text{cache lookup}} =
\frac{N_{\text{hits}}+N_{\text{misses}}}
{N_{\text{hits}}+N_{\text{misses}}+N_{\text{errors}}}
\]

Đây là định nghĩa minh họa cho metric nội bộ, không phải chỉ số mặc định của mọi thư viện. Các trạng thái INVALID/STALE cần thống nhất cách đếm trong dashboard.

**Không gắn raw cache key, tenant ID, user ID hoặc PII thành metric labels không giới hạn**.

## 42. Log và tracing: giữ nguyên nhân mà không rò dữ liệu

Một log có kiểm soát:

```json
{
  "event": "cache_lookup_failed",
  "cacheRegion": "productCardL2",
  "operation": "GET",
  "backend": "redis-cluster",
  "errorFamily": "TIMEOUT",
  "attempt": 1,
  "deadlineRemainingMs": 70,
  "traceId": "trace-example-123",
  "fallback": "SOURCE_REJECTED_BY_BUDGET"
}
```

Không log:

- Raw JWT, session cookie, API token.
- Email/số điện thoại/PII từ cache key.
- Redis password/connection string bí mật.
- Toàn bộ value nhạy cảm.
- Một metric label động cho mọi key.

### Trace span hữu ích

```text
HTTP request
  -> Authorization
  -> Cache L1 GET [MISS]
  -> Redis L2 GET [TIMEOUT]
  -> Source budget [ACQUIRED]
  -> PostgreSQL query [FOUND]
  -> Redis L2 PUT [ERROR]
  -> HTTP 200
```

Một request có thể **thành công về HTTP** nhưng có **hai lỗi Redis**. Nếu chỉ đo HTTP 5xx, đội vận hành có thể không phát hiện cache backend đang hỏng và DB tải tăng.

## 43. Alert đúng: không chỉ dựa vào error rate

Một số alert/điều kiện điều tra:

- Redis error rate tăng trên một ngưỡng trong khoảng đo.
- Cache lookup latency p99 gần request deadline.
- Source fallback từ cache error tăng bất thường.
- DB pool wait/concurrency gần giới hạn.
- Redis eviction tăng liên tục, làm hit rate giảm.
- Serialization/decode error xuất hiện sau deployment.
- Cache invalidation retry backlog tăng.
- `commit_to_visible_lag` vượt freshness SLO.
- Circuit breaker open kéo dài.
- Cache region đột ngột trả nhiều `NOT_FOUND` sau outage.

### SLI phải gắn với trải nghiệm và correctness

Một ứng dụng có thể xử lý được Redis outage mà vẫn trả 200 đa số request nhờ fallback, nhưng nếu DB p99 tăng từ 50ms lên 3s và timeout rate tăng, đó không phải thành công. Nên theo dõi đồng thời:

1. **Cache health**.
2. **Source protection**.
3. **User-visible availability/latency**.
4. **Freshness/consistency/security**.

Đặt alert dựa trên baseline thực đo và ngân sách dịch vụ, không sao chép ngưỡng tùy ý từ ví dụ.

## 44. Ma trận kiểm thử phân loại kết quả cache

| Tình huống | Kỳ vọng |
| --- | --- |
| Redis GET nil đúng protocol | MISS, không ERROR |
| Redis GET value hợp lệ | HIT_VALID nếu metadata đạt policy |
| Redis GET timeout | CACHE_UNAVAILABLE, không MISS |
| Redis connection refused | CACHE_UNAVAILABLE |
| Redis auth/ACL sai | CONFIG/PERMISSION ERROR, không retry nóng vô hạn |
| Redis `MOVED`/`ASK` khi resharding | Client redirect theo protocol, không fake miss |
| Redis `CLUSTERDOWN` | Backend unavailable, bounded fallback |
| Redis SET timeout sau DB load | Cache PUT error, source result vẫn có thể trả theo policy |
| Redis EVICT fail sau DB commit | Retry/version guard/freshness policy |
| JSON sai schema | CACHE_DECODE_ERROR, không tự coi NOT_FOUND |
| Java Caffeine `getIfPresent` vắng | Cache miss cục bộ |
| Caffeine loader ném SQL timeout | SOURCE_ERROR, không gắn Redis failure |
| Spring `Cache.get` trả null wrapper | MISS |
| Spring cached-null wrapper | HIT mapping theo provider contract |
| Cache key chứa value 0 | HIT với 0, không miss |
| Negative `NOT_FOUND` hợp lệ | Domain NOT_FOUND HIT, có negative TTL |
| DB đọc 0 row sau cache miss | Domain NOT_FOUND |
| DB timeout sau cache miss | SOURCE_UNAVAILABLE |
| Cache outage và source cũng outage | Không trả 404/0 giả |
| L1 MISS, L2 HIT | Promote an toàn, không reset hard deadline |
| L1 HIT rev42, request minRevision=43 | Không phục vụ rev42 như valid |
| L1 MISSED sau eviction | Miss hợp lệ, theo dõi capacity |
| 1.000 key cùng expire | Không coi command error; chống miss storm |
| 20 JVM cùng hot-key miss | Không giả distributed one-loader |
| Same-key loader thất bại | Không retry storm không giới hạn |
| Cache circuit open | Fallback có source budget, metric rõ |
| Source semaphore hết permit | Degraded/error đúng contract |
| Authorization bị thu hồi | Không dùng cache hit để bypass auth |
| Redis key chứa payload tenant khác | Invalid/security failure, không trả cho caller |
| Rolling deploy đổi codec/schema | Detect decode error và rollback/namespace strategy |
| L2 timeout trong Spring CacheErrorHandler suppress | Source load có budget và metric error |
| CacheErrorHandler evict suppress | Test phát hiện stale entry sau commit |
| Reactive `Mono.empty()` từ source | Không đồng nghĩa Redis timeout |
| Follower cancel shared future | Không vô tình hủy công việc của caller khác |
| Redis outage recovery | Half-open/probe, hit rate/QPS phục hồi có kiểm soát |

**Kiểm thử với provider thật** cho Redis Cluster/serialization và Spring Cache adapters; mock in-memory không thể chứng minh behavior failover, timeout và error translation.

## 45. Fault injection: tái hiện cache lỗi có kiểm soát

Một kế hoạch thử nghiệm trong môi trường kiểm thử/staging:

### Case A — Miss bình thường

```text
1. Chọn key K mới, nguồn có product.
2. Xác nhận Redis GET nil.
3. Gọi API qua cache adapter.
4. Kỳ vọng source load đúng budget và value được put.
5. Gọi lại: HIT.
6. Kiểm outcome metrics: MISS -> HIT.
```

### Case B — Redis không truy cập được

```text
1. Làm Redis endpoint timeout từ application test.
2. Gọi 500 request cùng K qua 2 JVM.
3. Đếm CACHE_UNAVAILABLE, không ghi thành MISS.
4. Đo actual source loads và concurrency.
5. Xác minh nguồn không vượt source budget.
6. Khi Redis hồi phục, retry/probe có giới hạn.
```

### Case C — Dữ liệu cache hỏng

```text
1. Ghi payload JSON schema sai vào đúng test key.
2. GET vẫn thành công ở mức Redis command.
3. Adapter trả CACHE_DECODE_ERROR.
4. Dùng invalidation/quarantine/rebuild theo policy.
5. Không biến value thành NOT_FOUND hoặc leak cho tenant khác.
```

### Case D — Fail GET vs fail EVICT

```text
1. Cache GET timeout: nguồn fallback nếu được phép.
2. Writer commit revision mới.
3. Làm cache EVICT fail.
4. Xác minh invalidation event được retry hoặc version guard chặn stale.
5. Không báo thành công về correctness nếu chưa thỏa hợp đồng.
```

### Case E — TTL/eviction

```text
1. Cho key expire bình thường -> MISS.
2. Tạo áp lực eviction có kiểm soát.
3. Đo cache miss rate và evicted_keys.
4. Không gọi đây là Redis command failure.
5. Kiểm source load vẫn được giới hạn.
```

### Case F — Cache và DB cùng lỗi

```text
1. Redis unavailable.
2. PostgreSQL source query timeout.
3. API trả failure/degraded theo domain contract.
4. Không có HTTP 404 giả, count=0 giả, outOfStock giả.
5. Logs/traces xác định hai lỗi riêng.
```

**Thử nghiệm fault injection phải ở môi trường được phép, có giới hạn tải**, không tự làm hỏng production để xác nhận lý thuyết.

## 46. Ví dụ test contract cho adapter Redis

Một test khung:

```java
@Test
void cacheMissIsNotCacheUnavailable() {
    redisFake.replyWithMissingKey();

    CacheRead result = cache.get("product:t-A:p-42");
    assertInstanceOf(CacheMiss.class, result);
}

@Test
void redisTimeoutIsNotConvertedIntoMiss() {
    redisFake.failGetWithTimeout();

    CacheRead result = cache.get("product:t-A:p-42");
    assertInstanceOf(CacheUnavailable.class, result);
}

@Test
void malformedPayloadIsClassifiedSeparately() {
    redisFake.replyWithString("{not-json");

    CacheRead result = cache.get("product:t-A:p-42");
    assertInstanceOf(CacheInvalid.class, result);
}

@Test
void zeroIsAValidCachedCount() {
    countCacheFake.replyWithCount(0);

    CountCacheRead result = countCache.read("paid-count:t-A:today");
    assertEquals(0, ((CountHit) result).value());
}
```

`redisFake`, `countCacheFake`, `CountCacheRead` và `CountHit` là fixture/type minh họa; cần triển khai theo test framework và actual client. Test ở trên chỉ xác nhận **mapping outcome**; phải có integration test với Redis thật, Spring proxy và fault injection để chứng minh behavior lúc network outage.

### Test cần có assertion về fallback

```text
Given Redis GET timeout
And source budget exhausted
When request arrives
Then source loader is NOT invoked
And API returns explicit degraded/unavailable
And cache_lookup_total{outcome=error} increases
And cache_lookup_total{outcome=miss} does NOT increase
```

Đây mới là khác biệt quyết định về khả năng chịu lỗi.

## 47. Runbook khi tỷ lệ “cache miss” tăng đột ngột

1. **Xác định outcome nào tăng:** miss thật hay errors bị suppress?
2. Kiểm logs/metrics của `CacheErrorHandler` và custom adapter.
3. Kiểm Redis get p99, timeout, pool wait, cluster routing.
4. Kiểm Redis `evicted_keys`/`expired_keys` và memory pressure.
5. Kiểm thay đổi key namespace, serializer, TTL sau deployment.
6. Kiểm Caffeine JVM restart/rolling deployment/cold start.
7. Kiểm DB fallback QPS, connection pool wait, source concurrency.
8. Kiểm negative/cache-zero value mapping và phiên bản schema.
9. Kiểm circuit breaker state và retry amplification.
10. Kiểm stale values, hard deadlines và version floors.
11. Nếu Redis thật sự lỗi, kích hoạt bounded fallback/degraded policy.
12. Nếu miss do eviction, cân nhắc capacity/admission/TTL/working set.
13. Nếu MISS do version rollout, warmup có chọn lọc, không hạ SLO bằng stale kéo dài.
14. Nếu error là decode mismatch, sửa rollout/namespace/codec, không retry nóng.
15. Sau phục hồi, xác nhận hit rate, source QPS và p99 về ngưỡng an toàn.

**Đừng chữa mọi spike miss bằng cách tăng Redis memory ngay lập tức**. Nếu có Redis timeout bị handler chuyển thành miss, tăng memory không giải quyết kết nối; nếu có key explosion, tăng RAM chỉ che hệ quả tạm thời.

## 48. Runbook khi Redis Cluster không khả dụng

### Ngay khi phát hiện

- Ghi nhận scope: node, slot, tenant/cache region, operation GET/PUT/EVICT.
- Xác nhận lỗi là timeout/topology/ACL/codec hay miss thật.
- Kích hoạt circuit breaker và source bulkhead theo cấu hình có sẵn.
- Ưu tiên critical reads, hạn chế analytics/recommendations trong degraded mode.
- Chặn unbounded retries và request queue growth.
- Không biến error thành NOT_FOUND hoặc số 0.

### Khi điều tra

- Kiểm cluster health, failover, resharding và client topology refresh.
- Kiểm connection pool, TLS/DNS/network giữa các instances và Redis.
- Kiểm retry/timeout budgets có nhân request load không.
- Kiểm DB/projection fallback có gần capacity không.
- Kiểm cached stale values có còn trong hard deadline không.
- Kiểm invalidation events đang backlog và khả năng reconciliation.

### Khi phục hồi

- Cho circuit breaker half-open có giới hạn.
- Warmup hot keys có chọn lọc, không bắn toàn bộ corpus cùng lúc.
- Tiếp tục retry invalidation sau commit cần thiết.
- So version/source revision trước khi phục vụ snapshot cũ.
- Kiểm cache fill, p99 và nguồn QPS trở về mức an toàn.
- Kiểm source correctness, không chỉ Redis ping thành công.

Redis trở lại online **không tự chứng minh mọi invalidation bị bỏ lỡ đã được áp dụng**; cần kiểm tra consistency backlog và replay.

## 49. Bài tập tình huống: Redis outage trong giờ cao điểm

Một nền tảng thương mại giả định:

```text
Application:
    20 Spring Boot JVM
    Caffeine L1 local
    Redis Cluster L2 shared
    PostgreSQL authoritative source

Traffic:
    50.000 GET/s
    L1 hit = 90%
    L2 conditional hit = 80% trên L1 misses

Source:
    aggregate/product loads trung bình 300ms
    safe QPS budget = 700 loads/s
    safe concurrent source load = 150

Caching:
    ProductCard positive TTL = 30s
    NOT_FOUND negative TTL = 5s
    Dashboard stale policy = max 30s nếu có asOf
    Payment/stock decisions không dựa vào stale

Fault:
    Redis Cluster timeout 30s
    Một handler hiện tại bắt mọi exception và trả null
    Client đồng loạt retry lỗi 3 lần
    Một số writer vừa COMMIT revision 43 nhưng invalidation bị lỗi
```

### Câu hỏi

1. Redis GET nil và GET timeout khác nhau ở điều gì?
2. Cache MISS có chứng minh product không tồn tại trong PostgreSQL không?
3. Nếu Redis trả cached `NOT_FOUND`, tại tầng cache đó là MISS hay HIT?
4. Nếu cached count bằng 0, có được coi là MISS không?
5. Nếu Redis GET thành công nhưng JSON hỏng, phân loại thế nào?
6. Khi loader trong `CaffeineCache.get(key,loader)` ném DB timeout, nguồn lỗi hay cache lỗi?
7. `CacheErrorHandler` suppress GET error có thể khiến source tải tăng ra sao?
8. Tại sao cache EVICT fail sau commit có thể nguy hiểm hơn PUT fail khi đọc nguồn?
9. Tại sao `MOVED`/`ASK`/`CLUSTERDOWN` không phải Redis key miss?
10. Nếu Redis `INCRBY` timeout, tại sao retry mù có thể double increment?
11. Có thể trả stale Dashboard 20s tuổi khi hard deadline 30s không? Cần điều kiện gì?
12. Có được trả stale authorization khi user vừa bị thu hồi quyền không?
13. Nếu toàn bộ L1 misses rơi xuống DB khi Redis lỗi, source candidate QPS là bao nhiêu?
14. Nếu DB chịu 700 loads/s, fallback unlimited có an toàn không?
15. Nếu 20 JVM mỗi JVM giới hạn 12 concurrent source loads, tổng trần local là bao nhiêu? Có đạt safe 150 không?
16. Vì sao single-flight per-JVM không bảo đảm một loader toàn cụm?
17. Khi handler bỏ qua Redis error, metric nào giúp phân biệt miss thật với error?
18. Cache hit rev42 có được dùng cho request yêu cầu `minRevision=43` không?
19. Nếu Redis khôi phục nhưng event invalidation bị mất, có nên lập tức tin mọi cached value không?
20. Đề xuất một runbook 5 bước để phục hồi mà không gây DB stampede.

### Phân tích định lượng

Lượt gọi L2 trong trạng thái bình thường:

\[
Q_{L2}=50.000\times(1-0{,}90)=5.000/s
\]

Lượt gọi nguồn khi Redis L2 hit 80% trong nhóm L1 miss:

\[
Q_{source}=5.000\times(1-0{,}80)=1.000/s
\]

Nguồn chịu an toàn **700 loads/s**, nên ngay trạng thái bình thường đã vượt budget. Phải cải thiện hit ratio, batch/query design, materialization hoặc giới hạn tải.

Khi Redis unavailable:

\[
Q_{\text{potential fallback}}=5.000/s
\]

Mức này **gấp 5 lần** source traffic bình thường và hơn **7 lần** budget 700/s.

Nếu nguồn mất 300ms:

\[
N_{\text{requests during a load}}=5.000\times0{,}3=1.500
\]

Đây là **số request fallback candidate đến trong 300ms**, không tự đồng nghĩa 1.500 DB queries đồng thời nếu có single-flight/source limiter.

Nếu có 20 JVM × 12 permits:

\[
20\times12=240\ \text{concurrent loads}
\]

240 vẫn vượt safe concurrent source load **150**, vì local semaphores không tạo global budget.

### Phác thảo chính sách đề xuất

- **MISS:** qua bounded loader; khi nguồn thành công có thể put cache.
- **CACHE_UNAVAILABLE:** metric riêng, circuit breaker, fallback chỉ trong source quota.
- **HIT_STALE:** chỉ phục vụ trong hard deadline và theo use case; không áp cho quyết định giao dịch.
- **DECODE_ERROR:** quarantine/invalidate đúng key, sửa serializer/rollout; không coi là NOT_FOUND.
- **SOURCE_NOT_FOUND:** chỉ negative cache sau khi xác minh, TTL/invalidation đúng.
- **SOURCE_ERROR:** degraded/5xx, không tạo count=0/404 giả.
- **EVICT_FAIL:** durable retry/version guard/reconciliation; không bỏ qua correctness.
- **RECOVERY:** half-open probe, controlled warmup, kiểm invalidation backlog, giám sát DB QPS và freshness.

## 50. Checklist trước khi cho phép cache fail-open

- [ ] Mọi code path phân biệt cache HIT/MISS/ERROR.
- [ ] Cache read có outcome tường minh; không bắt mọi lỗi rồi trả null.
- [ ] Domain `NOT_FOUND` và cache `MISS` là hai trạng thái khác.
- [ ] Count=0/empty list/false/null được mapping đúng contract.
- [ ] Redis GET nil không bị ghi nhận như command failure.
- [ ] Timeout/ACL/Cluster redirect chưa xử lý không bị coi là miss.
- [ ] Codec/schema mismatch có metric/rollback/invalidation policy riêng.
- [ ] Caffeine loader exceptions được gắn nguồn đúng (cache vs source).
- [ ] Spring CacheErrorHandler có chính sách GET/PUT/EVICT/CLEAR riêng.
- [ ] Suppress cache GET error vẫn phát metric `CACHE_UNAVAILABLE`.
- [ ] Source fallback có QPS/concurrency budget, không unlimited.
- [ ] Timeout, retry và jitter nằm trong deadline request.
- [ ] Circuit breaker không tính cache miss hợp lệ là lỗi.
- [ ] Single-flight có scope rõ, không giả distributed one-loader.
- [ ] Follower waiters có deadline và queue limit.
- [ ] Physical TTL và hard freshness deadline được phân biệt.
- [ ] Stale-if-error có nơi lưu stale value và ranh giới thời gian hợp lệ.
- [ ] Value cache đạt minRevision/tenant/schema/visibility nếu request yêu cầu.
- [ ] Authorization luôn thực thi trước cache hit.
- [ ] Lỗi invalidation sau commit có retry và reconciliation.
- [ ] Có test stale fill và Redis timeout/failover.
- [ ] Cache outage không tạo business 404/COUNT=0/OUT_OF_STOCK giả.
- [ ] Cache lỗi + source lỗi có response degraded/error rõ.
- [ ] Có metric lookup errors, source fallback reason, DB QPS, p99 và freshness.
- [ ] Có kế hoạch cold start, prewarm, recovery và rollout rollback.
- [ ] Cache vẫn là tầng tối ưu; nguồn có thẩm quyền quyết định các invariant mạnh.

## Kết luận

**Cache miss thông thường là một kết quả tra cứu hợp lệ: backend đã trả lời rằng không có entry dùng được. Lỗi cache là tình huống backend hoặc adapter không thể trả lời đúng, nên ứng dụng không biết entry có tồn tại hay không.** Chúng có thể cùng dẫn đến đọc nguồn, nhưng phải được phân loại khác nhau, bởi **cache miss không phải business NOT_FOUND, cache timeout không phải cache miss, và source failure không phải kết quả nghiệp vụ bằng 0**.

Trong DATA_CACHING, khả năng chịu lỗi không dừng ở việc `try/catch` exception rồi truy vấn PostgreSQL. Cần tách **HIT/MISS/STALE/UNAVAILABLE/DECODE_ERROR** khỏi các trạng thái nguồn, kiểm tra **TTL/hard deadline, source revision và tenant scope**, phân biệt GET/PUT/EVICT failure, đặt **circuit breaker, single-flight, source bulkhead, deadline và retry budget**. Với Caffeine, Redis Cluster và Spring Cache, hãy kiểm tra behavior thật của provider và `CacheErrorHandler`, đo **cache error rate, miss rate, fallback QPS, latency, freshness và business correctness**. Chỉ một hệ thống **không bịa kết quả khi hạ tầng lỗi và không kéo nguồn dữ liệu sụp theo cache** mới thực sự đạt khả năng chịu lỗi.
