# Kiểm thử đường trúng cache, trượt cache và tải thất bại

> **Chương:** Kiểm thử  
> **Module:** DATA_CACHING

Một endpoint `GET /products/42` trả dữ liệu từ **Caffeine** trong 2 ms khi cache hit, đọc **Redis** trong 5 ms nếu L1 miss, và gọi database trong 80 ms khi cả hai tầng miss. Nếu repository bị lỗi, endpoint có thể trả 503, dùng một bản stale được phép, hoặc báo `NOT_FOUND` khi database **thực sự xác nhận** sản phẩm không tồn tại. Ba trường hợp khác nhau này dễ bị trộn thành một nhánh `null`: code “có cache” nhưng không chứng minh được đã tiết kiệm truy vấn, cache lại lỗi hệ thống như 404, hoặc đưa dữ liệu cũ vào Redis sau một lần tải thất bại.

Bài học **“Kiểm thử đường trúng cache, trượt cache và tải thất bại”** thuộc chương **Kiểm thử** của module **DATA_CACHING**. Module hướng tới giảm độ trễ và tải nguồn dữ liệu nhưng vẫn kiểm soát **tính đúng đắn, độ mới và dung lượng**; có cache key, TTL, eviction, invalidation, chống cache stampede và cache phân tán; thực hành với **Caffeine, Redis và Spring Cache** rồi đo hiệu quả. Vì vậy, bài kiểm thử không chỉ hỏi “API có trả HTTP 200 không?” mà còn phải chứng minh **đường dữ liệu nào đã chạy, nguồn có bị gọi ngoài dự kiến không, phiên bản nào được trả và điều gì xảy ra với cache sau lỗi**.

Các đoạn Java dùng JUnit 5, Mockito, Spring Cache, Caffeine và Redis theo kiểu minh họa. Chúng xác định contract và cấu trúc test; một số helper/DTO trong dự án cần triển khai, và API cụ thể phải được kiểm với phiên bản thư viện đang sử dụng. Bài tập trung vào kiểm thử hành vi **HIT / MISS / LOAD FAILURE**; TTL, distributed invalidation, security và capacity chỉ được đưa vào khi ảnh hưởng trực tiếp tới ba đường này.

## 1. Mục tiêu học tập

Sau bài, bạn có thể:

1. Phân biệt cache **hit**, **miss**, **loader thành công**, **loader trả domain absent/empty** và **loader ném exception/timeout**.
2. Viết test có **oracle đúng**: response/value, số lần gọi source, thao tác cache, version, lỗi và side effects.
3. Xây unit tests với JUnit/Mockito cho cache-aside và integration tests qua Spring proxy.
4. Dùng **Ticker/Clock điều khiển được** để kiểm TTL mà không dựa vào `Thread.sleep`.
5. Kiểm âm tính: không lưu cache khi loader thất bại; không trả 404 vì Redis/DB lỗi; không đánh đồng null với danh sách rỗng.
6. Kiểm Redis connection error, serializer error, cache write failure và fallback theo deadline.
7. Tổ chức deterministic concurrency tests cho nhiều callers cùng key và nhiều keys khác nhau.
8. Hiểu phạm vi single-flight của Caffeine/Spring Cache so với hai JVM và Redis dùng chung.
9. Kiểm read-your-writes, version barrier, stale repopulation, cold cache và các chỉ số hit/miss.
10. Xây test matrix, fault-injection harness, acceptance criteria và checklist để đưa cache vào production an toàn.

## 2. Hợp đồng ba đường đọc

Đường đọc cơ bản:

~~~mermaid
flowchart TD
    A[Read request with key K] --> B{Cache lookup}
    B -->|HIT hợp lệ| C[Return cached value]
    B -->|MISS| D[Call authoritative loader]
    B -->|ERROR| E[Apply cache failure policy]
    D -->|Found| F[Validate and cache value]
    D -->|Domain ABSENT| G[Return not-found; optional negative cache]
    D -->|Exception or timeout| H[Propagate error or approved fallback]
    E -->|Source allowed| D
    E -->|No safe fallback| I[Fail closed / explicit error]
    F --> J[Return loaded value]
~~~

**HIT** nghĩa là đã lấy được entry **được phép sử dụng** theo key, version, TTL và quyền; chỉ “có bytes trong Redis” chưa chắc là HIT hợp lệ. **MISS** nghĩa là không có entry usable theo contract. **LOAD FAILURE** nghĩa là loader không thu được kết quả có thẩm quyền. Các nhánh có kết quả HTTP giống nhau trong một số API, nhưng cần telemetry/test riêng.

### Test oracle tối thiểu

| Nhánh | Result | Source loader | Cache write | Điều không được xảy ra |
| --- | --- | --- | --- | --- |
| HIT hợp lệ | Value được cache | **0 lần** cho request đó | Thường không cần | Gọi DB vô ích, trả sai tenant/version |
| MISS + source FOUND | Value từ source | **1 lần** trong luồng tuần tự | Có thể PUT theo policy | Bỏ validate rồi cache object sai |
| MISS + source ABSENT | 404/`ABSENT` có căn cứ | **1 lần** | Chỉ nếu negative-cache policy | Coi Redis miss là business absent |
| MISS + source EMPTY | Empty collection hợp lệ | **1 lần** | Có thể lưu empty result | Đánh đồng empty với failure |
| MISS + source ERROR | Exception/5xx/fallback hợp lệ | **1 lần hoặc số retry được phép** | **Không PUT như success** | Lưu null/404 giả làm dữ liệu thật |
| Cache GET error | Theo policy fallback | Tùy budget | Có thể thử PUT khi phục hồi | Coi network error là cached ABSENT |
| Source success + Cache PUT error | Có thể trả source value | Theo miss | PUT lỗi được đo | Đổi source success thành domain NOT_FOUND |

Số lần loader trong bảng áp dụng cho **request tuần tự, không retry tự động**. Trong luồng có retry/batching/concurrency, phải định nghĩa số lần dự kiến rõ, không mặc định một request luôn đúng một DB query.

## 3. Phân biệt năm trạng thái chứ không chỉ null

Một adapter có thể định nghĩa:

~~~java
sealed interface CacheLookup<T> {
    record Hit<T>(T value, long sourceVersion)
        implements CacheLookup<T> {}
    record Miss<T>() implements CacheLookup<T> {}
    record Failure<T>(String category)
        implements CacheLookup<T> {}
}

sealed interface SourceOutcome<T> {
    record Found<T>(T value, long sourceVersion)
        implements SourceOutcome<T> {}
    record Absent<T>(long sourceVersion)
        implements SourceOutcome<T> {}
    record Failed<T>(String category)
        implements SourceOutcome<T> {}
}
~~~

Đây là mô hình minh họa, không bắt buộc dùng Java sealed interfaces. Điều cần kiểm:

- `CacheLookup.Miss`: Redis/Caffeine chưa có usable entry.
- `SourceOutcome.Absent`: **nguồn đã hoàn thành thành công** và xác nhận không có record.
- `Found(emptyList)`: query thành công với result rỗng, không phải absent hoặc failure.
- `CacheLookup.Failure`: backend timeout, mất kết nối, deserialization error...
- `SourceOutcome.Failed`: source timeout, unavailable, DB exception hoặc không đáp ứng version.

Nếu repository trả `Optional.empty()` cho cả “không tồn tại” và “query timeout”, test không thể phân biệt; **sửa contract repository trước**.

## 4. Fixture xuyên suốt

Giả định sản phẩm có tenant:

~~~java
record ProductKey(String tenantId, long productId) {}

record ProductDto(
    long id,
    String sku,
    BigDecimal price
) {}

record VersionedProduct(
    ProductDto value,
    long sourceVersion
) {}
~~~

Fixtures dùng trong các test:

~~~text
K_A = ProductKey("tenant-a", 42)
K_B = ProductKey("tenant-b", 42)
P18 = VersionedProduct(ProductDto(42, "KEY-42", 99000), version=18)
P19 = VersionedProduct(ProductDto(42, "KEY-42", 109000), version=19)
~~~

Một test chuẩn:

~~~text
Given: L1/L2 cache state + repository behavior.
When: read(K_A, minVersion=18).
Then: returned value, exact source calls, cache mutations,
      sourceVersion, failure classification match policy.
~~~

### Fixture phải cô lập giữa tests

Không để test HIT phụ thuộc test MISS chạy trước. Dùng cache instance/namespace mới cho từng test, xóa dữ liệu thuộc test-run, reset mocks và đồng hồ nhân tạo. Với Redis integration, tránh `FLUSHALL` trên instance dùng chung; ưu tiên Testcontainers hoặc namespace test riêng và cleanup được kiểm soát.

## 5. Kim tự tháp kiểm thử cache

| Tầng | Mục tiêu | Công cụ gợi ý | Không chứng minh được |
| --- | --- | --- | --- |
| **Unit** | HIT/MISS, calls, negative/failure handling | JUnit 5, Mockito, fake cache | Network, Redis serializer, Spring proxy |
| **Provider contract** | Caffeine TTL/eviction/loading; Redis TTL/serialization | Caffeine Ticker, Redis container | Full application path |
| **Spring integration** | `@Cacheable`, key SpEL, CacheManager/advice | `@SpringBootTest`, managed beans | Cross-JVM L1 nếu chỉ một JVM |
| **Component/system** | L1/L2/source, network faults, concurrency | Hai app processes, Redis + DB test | Mọi production timing |
| **Load/chaos** | DB protection, stampede, p95/p99 cold cache | Replay workload, fault injection | Correctness nếu chỉ đo throughput |

Chỉ có Mockito và HTTP 200 **không chứng minh** Spring proxy, Redis TTL, serializer hoặc Caffeine concurrency đã hoạt động đúng.

## 6. Test oracle trước implementation

Một test tốt phân biệt **bên ngoài** (giá trị user thấy) và **bên trong** (side effects/tải nguồn).

~~~text
Test: hitReturnsCachedValueWithoutRepositoryCall
Given: Cache K_A = P18. Repository configured to fail if invoked.
When: Read K_A.
Then: returned value P18/version18.
      expensive repository loader called 0 times.
      cache entry remains valid.
~~~

Nếu test chỉ assert response equal P18 nhưng repository vẫn bị gọi mỗi lần, cache không đạt mục tiêu giảm tải. Nếu chỉ assert repository chưa được gọi nhưng value là P18 của tenant B, test **pass performance mà fail correctness**.

Mockito `verifyNoInteractions(repository)` hợp cho HIT khi repository thật sự không có lý do khác được gọi. Tuy nhiên authorization/sourceVersion checks có thể vẫn phải truy vấn nguồn để bảo vệ độ mới/quyền. Cần xác định **loại source call nào cần bằng 0** thay vì gộp mọi DB call.

## 7. Baseline Java: cache-aside có thể test bằng cache thật

Caffeine là local JVM cache, phù hợp để dùng thật trong unit tests:

~~~java
interface ProductRepository {
    VersionedProduct findRequired(ProductKey key);
}

final class ProductCacheAside {
    private final Cache<ProductKey, VersionedProduct> cache;
    private final ProductRepository repository;

    ProductCacheAside(
            Cache<ProductKey, VersionedProduct> cache,
            ProductRepository repository) {
        this.cache = cache;
        this.repository = repository;
    }

    VersionedProduct read(ProductKey key) {
        VersionedProduct hit = cache.getIfPresent(key);
        if (hit != null) return hit;
        VersionedProduct loaded = repository.findRequired(key);
        cache.put(key, loaded);
        return loaded;
    }
}
~~~

Đây là baseline **chỉ hỗ trợ found value**: chưa có minVersion, negative-cache policy, coalescing hay source bulkhead. Không sao chép trực tiếp vào hệ thống có consistency/authorization requirements mà không bổ sung guardrails. Các test đầu tập trung vào HIT/MISS/FAILURE của một loader.

## 8. HIT: value phải đúng và loader không được gọi

~~~java
@Test
void hit_returnsCachedValue_withoutSourceLoad() {
    ProductRepository repo = mock(ProductRepository.class);
    Cache<ProductKey, VersionedProduct> cache =
        Caffeine.newBuilder().maximumSize(100).build();
    ProductKey key = new ProductKey("tenant-a", 42);
    VersionedProduct expected = new VersionedProduct(
        new ProductDto(42, "KEY-42", new BigDecimal("99000")), 18L);
    cache.put(key, expected);

    ProductCacheAside reader = new ProductCacheAside(cache, repo);
    VersionedProduct result = reader.read(key);

    assertEquals(expected, result);
    verifyNoInteractions(repo);
    assertSame(expected, cache.getIfPresent(key));
}
~~~

`assertSame` ở đây kiểm local cache trả **cùng object reference**, không phải yêu cầu cho Redis: Redis deserialize có thể tạo object mới. Trong cache correctness, so sánh **nội dung, version và scope** quan trọng hơn identity.

### HIT hai lần có phải gọi loader một lần?

Chỉ nếu trước đó cache cold:

~~~text
First call: MISS -> loader once -> PUT.
Second call: HIT -> loader zero additional times.
Total loader invocations: 1.
~~~

Test từ cache đã warm phải verify **zero** source calls, không phải một. Đừng nhầm tổng số calls trong test với số calls của request đang xét.

## 9. MISS: nạp nguồn rồi lần đọc sau phải HIT

~~~java
@Test
void miss_loadsExactlyOnce_andPopulatesCache() {
    ProductRepository repo = mock(ProductRepository.class);
    Cache<ProductKey, VersionedProduct> cache =
        Caffeine.newBuilder().maximumSize(100).build();
    ProductKey key = new ProductKey("tenant-a", 42);
    VersionedProduct expected = new VersionedProduct(
        new ProductDto(42, "KEY-42", new BigDecimal("99000")), 18L);
    when(repo.findRequired(key)).thenReturn(expected);

    ProductCacheAside reader = new ProductCacheAside(cache, repo);
    assertEquals(expected, reader.read(key));  // MISS
    assertEquals(expected, reader.read(key));  // HIT

    verify(repo, times(1)).findRequired(key);
    assertEquals(expected, cache.getIfPresent(key));
}
~~~

Test kiểm cả **số lần loader** và **PUT effect**. Nếu bỏ lệnh `cache.put`, results vẫn bằng nhau nhưng repository bị gọi hai lần, test thất bại. Nếu loader trả nhầm data của tenantB, assertions trên key/tenant/scope phải phát hiện.

### Một MISS không có nghĩa chỉ một DB query

`findRequired` có thể thực thi JOIN nhiều bảng hoặc gọi API khác. Khi mục tiêu giảm source load, instrument số **actual SQL statements/HTTP calls/CPU time** trong integration/load tests; Mockito chỉ xác nhận method invocation, không xác nhận query fan-out nội bộ.

## 10. Loader thất bại: không cache lỗi như kết quả thành công

~~~java
@Test
void failedLoad_doesNotPopulateCache_andLaterRequestCanRetry() {
    ProductRepository repo = mock(ProductRepository.class);
    Cache<ProductKey, VersionedProduct> cache =
        Caffeine.newBuilder().maximumSize(100).build();
    ProductKey key = new ProductKey("tenant-a", 42);
    VersionedProduct recovered = new VersionedProduct(
        new ProductDto(42, "KEY-42", new BigDecimal("99000")), 18L);

    when(repo.findRequired(key))
        .thenThrow(new IllegalStateException("source unavailable"))
        .thenReturn(recovered);

    ProductCacheAside reader = new ProductCacheAside(cache, repo);
    assertThrows(IllegalStateException.class, () -> reader.read(key));
    assertNull(cache.getIfPresent(key));

    assertEquals(recovered, reader.read(key));
    verify(repo, times(2)).findRequired(key);
    assertEquals(recovered, cache.getIfPresent(key));
}
~~~

Đối với API, exception có thể map thành 503/500 theo contract; quan trọng là **không biến loader failure thành `ABSENT`/404 giả**. Nếu hệ thống cố tình cache failure rất ngắn để giảm tải, phải đặt một **failure circuit state** riêng với deadline/alert, không gắn nhãn domain not-found.

### Không cache partial result vô tình

Nếu loader xây danh sách 100 items rồi lỗi ở item 70, không cache danh sách 70 items như full success trừ khi API có **partial-result contract** (completeness marker, source version, pagination semantics). Test output, cache entry và completeness flag.

## 11. Khi loader trả null: phải định nghĩa nghĩa của null

Caffeine synchronous cache thông thường **không lưu null value** như một entry hữu dụng. Với `Cache.get(key, mappingFunction)`, nếu mapping function trả null thì không nên giả định null đã trở thành negative-cache hit. Một giá trị `null` có thể xuất hiện khi:

- Repository không tìm thấy record và API cũ biểu diễn absent bằng null.
- Một exception đã bị nuốt rồi mapper trả null.
- Business data có trường nullable, nhưng cả result object không nhất thiết null.
- Redis wrapper trả null để biểu thị lookup miss.

Đề xuất dùng tagged result `FOUND`/`ABSENT`/`FAILED`. Ví dụ Caffeine cache có thể chứa `Optional<ProductDto>`, trong đó `Optional.empty()` biểu thị một `ABSENT` đã được **xác nhận từ nguồn**:

~~~java
Cache<ProductKey, Optional<ProductDto>> negativeAware =
    Caffeine.newBuilder()
        .maximumSize(1_000)
        .expireAfterWrite(Duration.ofSeconds(30))
        .build();
~~~

Khi dùng `Optional.empty()`, cần test đảm bảo source error **ném exception** chứ không bị map thành `Optional.empty()`. Với nghiệp vụ đòi metadata, dùng record/tag chứa sourceVersion, validatedAt, reason thay Optional. Negative TTL có thể khác positive TTL; một cấu hình trên chỉ minh họa kiến trúc, chưa tạo TTL khác cho từng loại value.

## 12. Negative cache: source ABSENT là kết quả hợp lệ

~~~text
First request K:
  Caffeine MISS -> repository confirms ABSENT at generation 18.
  Cache tagged ABSENT for up to 10 seconds.
Second request K:
  Cache HIT ABSENT -> 404, repository not called.
Source INSERT K with generation 19:
  Invalidate/bump generation; next read not stale ABSENT.
~~~

### Ma trận negative test

| Input/test | Expected result | Source calls |
| --- | --- | --- |
| Cold K, DB confirms absent | 404 có căn cứ, optional negative PUT | 1 |
| Repeat K before negative TTL | 404 cache HIT | 0 bổ sung |
| DB timeout trên cold K | Error/fallback, **không cache ABSENT** | Theo retry budget |
| INSERT K sau cached ABSENT | Found sau invalidate/version check | Source re-read |
| Tenant B có K, tenant A không có | Không trộn negative và positive | Theo đúng scope |
| Negative TTL expired | Source load lại, có thể Found | 1 cho miss mới |

Không test negative-cache bằng một `cache.getIfPresent` trả null duy nhất: null có thể chỉ là MISS. Cần wrapper/tag và assertions domain-level.

## 13. EMPTY_LIST không phải ABSENT hay lỗi

Giả sử endpoint `GET /products?category=unknown` trả `[]` vì query thành công nhưng không có sản phẩm:

~~~text
Cache MISS -> DB query returns empty list -> 200 [].
Cache the empty list if query policy allows.
Next request -> cache HIT empty list, no DB query.
~~~

Nếu DB query timeout, `[]` **không phải kết quả hợp lệ để cache** vì chưa xác minh query rỗng. Test phải phân biệt:

- `200 []` do query thành công.
- `404` do lookup một resource và xác nhận không tồn tại.
- `503` do source error/timeout.
- `MISS` ở Caffeine/Redis vì chưa có result usable.

### Membership invalidation

Một query trả rỗng có thể đổi sau `INSERT`; invalidation chỉ theo record IDs đã nằm trong result sẽ không biết object mới. Empty-result caching cần test **query generation/group invalidation**, không chỉ TTL.

## 14. Test TTL không ngủ bằng Ticker điều khiển được

Không viết:

~~~java
Thread.sleep(1_100);
assertNull(cache.getIfPresent(key));
~~~

Test kiểu này chậm và flaky khi CI quá tải, scheduler trì hoãn hoặc đơn vị thời gian bị làm tròn. Với Caffeine, inject `Ticker` dùng nanoseconds:

~~~java
@Test
void expiresAfterWrite_withoutSleeping() {
    AtomicLong nanos = new AtomicLong(0);
    Cache<String, String> cache = Caffeine.newBuilder()
        .ticker(nanos::get)
        .expireAfterWrite(Duration.ofSeconds(10))
        .build();

    cache.put("K", "value");
    assertEquals("value", cache.getIfPresent("K"));

    nanos.addAndGet(TimeUnit.SECONDS.toNanos(9));
    assertEquals("value", cache.getIfPresent("K"));

    nanos.addAndGet(TimeUnit.SECONDS.toNanos(2));
    assertNull(cache.getIfPresent("K"));
}
~~~

Đây là test TTL **theo get visibility**. Caffeine có maintenance/cleanup có thể thực hiện lazy; một entry expired không nên được trả từ `getIfPresent`, nhưng không nhất thiết bị loại vật lý khỏi internal map ngay đúng nanosecond. Đừng dùng `estimatedSize()` như oracle tuyệt đối cho immediate physical eviction.

### Expire-after-access khác expire-after-write

~~~text
expireAfterWrite(10 s):
  Repeated reads do not extend write-based deadline.

expireAfterAccess(10 s):
  Successful access can extend idle expiration deadline.
~~~

Với test `expireAfterAccess`, hãy điều khiển ticker đến giây 9, HIT, rồi đến giây 18 so với lúc bắt đầu: entry có thể vẫn sống nếu access đã reset idle period. Test mốc cuối từ **lần truy cập gần nhất**, không phải lần PUT.

## 15. TTL không bảo đảm cache entry sẽ còn đến hạn

Cache entry có thể bị evict do capacity **trước TTL**:

~~~java
Cache<String, String> cache = Caffeine.newBuilder()
    .maximumSize(1)
    .expireAfterWrite(Duration.ofHours(1))
    .build();

cache.put("A", "first");
cache.put("B", "second");
cache.cleanUp();
~~~

Với `maximumSize(1)`, sau maintenance cache không thể giữ cả A và B trong steady state, nhưng eviction/admission policy có thể quyết định entry nào còn, **không nên assert A nhất định mất và B nhất định còn** nếu thuật toán lựa chọn không cam kết thế. Test invariant về bound và việc entry bị loại được load lại đúng, thay vì overfit implementation.

### Phân biệt expire, evict và explicit invalidate

- Expire: TTL/TTI đạt giới hạn; lookup phải MISS theo hợp đồng.
- Evict: capacity/admission gây mất entry trước TTL.
- Invalidate: code/event chủ động xóa hoặc thay version.
- Cache read error: backend không truy cập/deserialize; **không giống ba kiểu MISS trên**.

Khi bài test mô phỏng source fail ở đúng lúc key expired, cần verify lỗi được xử lý đúng; không tự trả expired value như HIT nếu contract không cho stale.

## 16. Dùng Clock cho domain deadlines, không nhầm với Ticker

`Ticker` trong Caffeine đo thời gian trôi monotonic cho expiry nội bộ; `Clock` trong ứng dụng cho mốc UTC/time business:

~~~java
record CacheEnvelope<T>(
    T value,
    long sourceVersion,
    Instant validatedAt,
    Instant hardDeadline
) {}
~~~

Với fake `Clock.fixed(...)` hoặc mutable `Clock` trong unit tests, có thể kiểm:

~~~text
Given: envelope.validatedAt = 10:00 UTC
       envelope.hardDeadline = 10:05 UTC
When:  at 10:04 UTC, sourceVersion >= minVersion
Then:  cache HIT allowed

When:  at 10:06 UTC
Then:  entry rejected as stale, source reload or error
~~~

Test không reset `validatedAt/hardDeadline` khi promote value từ Redis L2 lên Caffeine L1; nếu không, một bản đã cũ 4 phút có thể bị “trẻ hóa” thêm 5 phút ở tầng mới.

### Lưu ý tính quyết định

Không gọi `Instant.now()` trực tiếp trong test assertions nếu time-sensitive; inject clock. Với Redis TTL real integration, có thể dùng bounded polling có timeout thay vì fake clock do Redis server time thuộc quá trình khác.

## 17. Test với value stale: tồn tại trong cache chưa chắc là HIT

Một entry vẫn có bytes nhưng sourceVersion thấp hơn request yêu cầu:

~~~text
Redis entry for K: P18, sourceVersion=18, not expired.
Read request: minVersion=19.
Expected: reject cached P18, load current snapshot or return
          bounded error, never respond P18 as valid HIT.
~~~

Test cần hai assertions: **không trả value thấp version** và **đường source được gọi hoặc lỗi được báo theo contract**. Nếu mã `getIfPresent` trả ngay value mà không check minVersion, Caffeine TTL còn dài không thể cứu đúng đắn.

### Khi source replica cũng cũ

~~~text
DB primary committed P19.
DB replica still returns P18.
Cache P18 rejected because minVersion=19.
Loader uses lagging replica and returns P18.
~~~

Hệ thống vẫn không đáp ứng RYW. Test phải inject source replica lag và yêu cầu loader route primary, chờ bounded watermark, hoặc báo `SourceNotFresh`; không PUT P18 trở lại dưới key/current revision.

## 18. Test cache GET failure khác với cache MISS

Redis GET có thể:

- Trả null/MISS theo protocol/serializer được định nghĩa.
- Ném Redis connection error hoặc timeout.
- Đọc được bytes nhưng deserialization fail.
- Trả value sai schema/version/tenant hoặc checksum.

Một adapter nên trả hoặc ném **typed failure** thay vì đánh đồng mọi tình huống thành null. Test một fake adapter:

~~~java
@Test
void redisReadError_isNotBusinessNotFound() {
    RemoteCache remote = mock(RemoteCache.class);
    ProductRepository repo = mock(ProductRepository.class);
    when(remote.get(any())).thenThrow(
        new CacheUnavailableException("redis unavailable"));

    // Ví dụ hệ thống chọn fail closed khi source budget hết.
    ResilientReader reader = fixtureReader(remote, repo, noSourcePermits());
    assertThrows(SourceOverloadedException.class,
        () -> reader.read(new ProductKey("tenant-a", 42)));

    verifyNoInteractions(repo);
}
~~~

`RemoteCache`, `ResilientReader` và fixture helpers là **API ứng dụng giả định**. Mục tiêu test là policy: cache failure không thành `ABSENT`; khi không còn source permit, request không vô tình query nguồn. Nếu API chọn source fallback, test khác phải chứng minh source load **có giới hạn**.

## 19. Test source thành công nhưng cache PUT thất bại

Tình huống:

~~~text
Redis GET K -> MISS.
Database load K -> FOUND P18.
Redis SET K -> connection timeout / OOM.
~~~

Với data cache thông thường, **giá trị P18 từ nguồn vẫn có thể trả thành công** nếu policy cho phép, dù cache write lỗi. Test:

~~~text
Then:
  return P18 / 200 if source and authorization valid;
  cachePutFailure counter increments;
  do not convert to 404 or retry Redis SET endlessly;
  next request may MISS again and re-read source,
  bounded by source budget / circuit breaker.
~~~

Một hệ thống phụ thuộc vào cache write để bảo đảm consistency hoặc deduplication có contract khác; không biến quy tắc này thành “mọi lỗi Redis PUT đều được bỏ qua”. Riêng **cache EVICT/DELETE error sau DB write** có nguy cơ stale data nên phải được xử lý khác PUT error.

## 20. Test source timeout không được cache thành ABSENT

Mã có mùi nguy hiểm:

~~~java
try {
    return repository.find(key);
} catch (RuntimeException ex) {
    return Optional.empty(); // Sai nếu empty nghĩa là not-found.
}
~~~

Nếu `Optional.empty()` được negative-cache, mọi requests sau đó có thể nhận 404 dù dữ liệu thực tồn tại. Test nên giả lập:

~~~text
1. Source timeout.
2. Cache has no ABSENT/FOUND entry for key.
3. API returns 503 or allowed fallback (not fake 404).
4. Source recovers; next request returns FOUND.
5. Later HIT returns FOUND without extra source load.
~~~

Với circuit breaker cố tình giữ failure state ngắn, đặt failure metadata ngoài domain cache và kiểm exception classification. Không dùng `null` chung cho cả source timeout và record không tồn tại.

## 21. Test retry budget và deadline: failure không được nhân bản

Giả sử Redis timeout 300 ms, DB timeout 400 ms và code retry ba lần; HTTP deadline là 500 ms. Nếu timeout độc lập, request có thể giữ thread quá lâu và làm cạn pool.

### Hợp đồng cần thử

- Có overall deadline tại request boundary.
- Redis lookup timeout không chiếm hết thời gian dành cho source/fallback.
- Retry chỉ cho lỗi có thể retry, có exponential backoff/jitter và tổng số lần bounded.
- Không retry vô hạn Redis `OOM`/serialization error như transient network failure.
- Một request đã hết deadline không được PUT partial/stale result sai generation sau đó.
- Callback cancel/future completion giải phóng semaphore/connection.

Một test dùng fake clock/executor hoặc async controllable futures có thể assert số attempts và state transitions; với timeout thật ở integration test, dùng polling/bounded wait và ngưỡng có buffer để tránh flaky CI.

### Ví dụ policy

~~~text
Request deadline: 500ms
Redis GET budget: 30ms max, no more than 1 retry
Source gate wait: 30ms
Source attempt: bounded by remaining deadline
Retry allowed only if remaining budget sufficient
~~~

Các số trên là ví dụ, không phải SLA phổ quát. Test phải kiểm **elapsed upper bound có độ dung sai hợp lý** và attempt counters, không assert chính xác 500.000.000 ns wall time trên máy CI.

## 22. Key correctness là một phần của HIT/MISS test

Hai resources cùng `productId=42` nhưng khác tenant:

~~~text
K_A = tenant-a / 42 -> Product A.
K_B = tenant-b / 42 -> Product B.
~~~

Nếu key generator chỉ lấy `productId`, test có thể thấy request B HIT cached Product A mà không gọi source — đây là **hit sai**, nguy hiểm hơn miss thừa.

### Ba assertions

1. `cacheKey(K_A) != cacheKey(K_B)` theo domain isolation.
2. Sau khi warm K_A, đọc K_B phải MISS và gọi source B, không trả A.
3. Sau khi warm cả hai, đọc mỗi key trả đúng value/scope, không thêm source load.

Test thêm currency, locale, schema, rule/algorithm version, user permission scope khi chúng ảnh hưởng output. Một cache key được hash SHA-256 nhưng serializer canonical **bỏ trường quan trọng** vẫn sai; test input changes có semantic effects phải cho different keys.

## 23. Spring Cache: test phải đi qua proxy thật

Ví dụ một service:

~~~java
@Service
class SpringProductReader {
    private final ProductRepository repository;

    SpringProductReader(ProductRepository repository) {
        this.repository = repository;
    }

    @Cacheable(cacheNames = "products", key = "#p0")
    public VersionedProduct get(ProductKey key) {
        return repository.findRequired(key);
    }
}
~~~

Khi `@EnableCaching` đã được bật và bean được gọi qua Spring proxy, `@Cacheable` có thể short-circuit method body trên HIT. Nhưng:

~~~java
SpringProductReader reader = new SpringProductReader(mockRepo);
reader.get(key);
reader.get(key);
~~~

Đoạn trên là object tự tạo, **không qua proxy**, nên annotation không có tác dụng trong proxy mode. Test phải lấy `SpringProductReader` từ ApplicationContext, dùng CacheManager thật và source mock/spy trong context.

### Test contract qua Spring context

~~~text
Given:
  Spring @EnableCaching configured with chosen CacheManager.
  Cache "products" clear in isolated test environment.
  Mock repository returns P18 for K_A.
When:
  Call Spring-managed reader.get(K_A) twice.
Then:
  First is MISS, second is HIT.
  Repository invoked exactly once.
  Cache contains P18 under expected serialized key.
~~~

Test integration nên assert result và source calls. Chỉ assert `CacheManager.getCache("products") != null` chưa chứng minh interceptor hoạt động.

## 24. Spring self-invocation làm test hiểu nhầm HIT

~~~java
@Service
class SelfCallingReader {
    @Cacheable("products")
    public VersionedProduct load(ProductKey key) {
        return repository.findRequired(key);
    }

    public VersionedProduct read(ProductKey key) {
        return this.load(key);
    }
}
~~~

Với Spring proxy-based AOP, `this.load` không đi qua caching advice; hai requests `read(key)` có thể gọi source hai lần. Không sửa được chỉ bằng `proxyTargetClass=true`. Test nên:

1. Gọi bean method `read(key)` hai lần và xác minh số lượt loader.
2. Gọi method `load(key)` qua external Spring proxy hai lần để đối chứng.
3. Di chuyển `load` sang **bean riêng** rồi inject vào facade, kiểm lại.

### Chỉ đếm source calls đúng không?

Nếu service có riêng một authorization check bắt buộc mỗi request, repo spy có thể ghi nhiều lời gọi khác. Hãy verify **expensive product loader method** đúng một lần, đồng thời verify authorization gate chạy **hai lần**, không xóa nó để “test đẹp”.

## 25. Spring key SpEL và CacheManager phải được kiểm tra

Với `@Cacheable(cacheNames="products", key="#p0")`, default single method argument được dùng làm key object. Behavior giữa ConcurrentMap, Caffeine và Redis phụ thuộc KeyGenerator/key serializer/configuration.

### Những lỗi cần test

- Dùng `#id` khi parameter name không được metadata compiler giữ, SpEL có thể không resolve như mong muốn; `#p0` có vị trí rõ.
- Key chứa mutable DTO: `equals/hashCode` thay đổi sau cache put.
- Key thiếu tenant, currency, algorithm/schema version.
- Hash/serialization key khác giữa App A và B.
- Có nhiều CacheManagers nhưng annotation dùng nhầm tên.
- Cache name sai → không tạo hoặc không truy cập đúng cache cần test.
- `@Cacheable` đặt trên private/self-invoked method → không qua proxy theo cấu hình.

Test phải dùng **key identity có ý nghĩa nghiệp vụ** và xác nhận thao tác GET/PUT/evict trúng đúng cache provider, không chỉ nhìn HTTP 200.

## 26. Spring `sync=true`: kiểm trong giới hạn provider

~~~java
@Cacheable(
    cacheNames = "products",
    key = "#p0",
    sync = true
)
public VersionedProduct get(ProductKey key) {
    return repository.findRequired(key);
}
~~~

`sync=true` yêu cầu provider đồng bộ computation cùng key trong những API hỗ trợ; cách thực hiện và khả năng hỗ trợ phụ thuộc Cache implementation. Một Caffeine-backed Spring cache có thể dùng load function coalescing trong JVM; một Redis-backed implementation **không mặc nhiên** bảo đảm only-one-loader trên mọi JVM.

### Test hợp lệ

~~~text
Given:
  Cache empty, 10 callers same key, Spring-managed bean.
  Repository loader blocked by a test barrier.
When:
  Start callers concurrently, release loader once.
Then:
  All callers receive expected P18.
  Loader invocation count meets provider's
  documented per-instance contract.
  No stuck waiters; failures propagate consistently.
~~~

Không kết luận exactly-once across Redis Cluster từ một test 10 threads trong một JVM. Không kết hợp `sync=true` với cache operation settings không tương thích (ví dụ nhiều cache names/`unless`) mà không kiểm API Spring version và integration behavior.

## 27. Spring CacheErrorHandler và đường tải thất bại

Trong một số implementation, Spring CacheInterceptor gọi `CacheErrorHandler` khi GET/PUT/EVICT/CLEAR gặp runtime exception.

~~~java
@Configuration
@EnableCaching
class CacheErrors implements CachingConfigurer {
    @Override
    public CacheErrorHandler errorHandler() {
        return new CacheErrorHandler() {
            @Override
            public void handleCacheGetError(
                    RuntimeException e, Cache c, Object k) {
                // GET lỗi: policy có thể cho target method chạy.
            }

            @Override
            public void handleCachePutError(
                    RuntimeException e, Cache c,
                    Object k, Object v) {
                // Ghi metrics, cho phép source success nếu phù hợp.
            }

            @Override
            public void handleCacheEvictError(
                    RuntimeException e, Cache c, Object k) {
                throw e; // Không che invalidation failure.
            }

            @Override
            public void handleCacheClearError(
                    RuntimeException e, Cache c) {
                throw e;
            }
        };
    }
}
~~~

Test bằng CacheManager/provider thật và fault-injecting adapter để xác định behavior Spring version đang dùng. **Handler nuốt GET error** có thể khiến target method được gọi, nhưng phải có **source bulkhead/rate budget** riêng; đừng mở floodgate đến database khi Redis outage.

### PUT vs EVICT failure

Source trả P18 thành công nhưng Redis PUT fail: có thể cho response P18 và alert nếu cache là best-effort data cache. DB đã cập nhật P19 nhưng Redis EVICT fail: có thể tiếp tục trả cached P18, nên **không được nuốt lỗi âm thầm** nếu consistency contract đòi invalidation. Một test chung “Redis exception ignored” là không đầy đủ.

## 28. Integration test cache manager Caffeine vs Redis

Với `CaffeineCacheManager`:

- Một JVM thử nghiệm, có thể điều khiển Ticker nếu cache underlying được cấu hình inject.
- `@Cacheable` HIT có thể trả cùng immutable object instance.
- Khi reset ApplicationContext, cache L1 thường bắt đầu cold.

Với `RedisCacheManager`:

- Kiểm key serializer, value serializer, cache name prefix, `TTL` của entry thực.
- TTL là server-side, test thường dùng bounded polling thay vì Caffeine fake ticker.
- Value sau HIT có thể là object mới được deserialize; assert **equal value/schema/sourceVersion**, không assert same reference.
- Redis GET failure/PUT failure và serialization mismatch cần fault injection.
- Test namespace collision giữa multiple services/tenants và rolling serialization changes.

### L1 + L2 không tự hình thành từ hai managers

`CompositeCacheManager` chủ yếu chọn cache trong danh sách managers, **không tự tạo pipeline** “Caffeine MISS → Redis HIT → Caffeine promotion” cho cùng key. Nếu ứng dụng có dual-tier adapter, phải viết integration tests cho **chính adapter đó**. Không test L1/L2 behavior bằng cấu hình không thực sự được dùng.

## 29. Cache annotation không phải security boundary

Ví dụ:

~~~java
@Cacheable(cacheNames = "profiles", key = "#id")
public Profile getProfile(long id) {
    auth.requireCanRead(id);
    return repository.find(id);
}
~~~

Trên HIT, method body có thể được skip, kéo theo `auth.requireCanRead(id)` không chạy. Test:

~~~text
Given: User A is authorized, populates cache.
When: User B is unauthorized, requests same profile key.
Then: Access denied; no profile bytes returned.
~~~

Thiết kế nên đưa authorization vào facade/guard chạy **trước** cached data method; test HITS phải verify **security check chạy mỗi request** và object cache key giữ tenant/scope. Không tối ưu zero source calls bằng cách xóa kiểm quyền hiện hành bắt buộc.

## 30. Redis integration: phải kiểm bytes và TTL thật

Mockito Redis GET/SET không chứng minh serializer, key prefix, network, TTL hay Redis Server behavior. Một Redis instance **cô lập cho test** có thể được tạo bằng Testcontainers:

~~~java
@Testcontainers
@SpringBootTest
class RedisCacheIntegrationTest {
    @Container
    static GenericContainer<?> redis = new GenericContainer<>(
        DockerImageName.parse("redis:7-alpine"))
        .withExposedPorts(6379);

    @DynamicPropertySource
    static void redisProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.data.redis.host", redis::getHost);
        registry.add("spring.data.redis.port",
            () -> redis.getMappedPort(6379));
    }

    // @Autowired service/cache manager and real assertions below.
}
~~~

Ví dụ dành cho Spring Boot có thuộc tính `spring.data.redis.*`, cần imports/dependencies Testcontainers/JUnit/Spring. Tag `redis:7-alpine` chỉ minh họa môi trường test; dự án nên pin/version-test tương thích production. Nếu không có Docker/containers ở CI, phải báo test chưa chạy thay vì nói pass.

### Assertions cụ thể

~~~text
Given Redis test owned namespace is empty.
When read K_A:
  Cache MISS -> source returns P18 -> Redis stores.
Then:
  Redis entry exists under expected prefix/serializer.
  A second read hits cache, no additional source load.
  Redis PTTL positive and at most configured TTL.
  Decoded payload has correct schema, version, tenant.
~~~

Không assert TTL chính xác từng mili giây vì network/command scheduling trôi thời gian. Dùng range tolerance và timeout. `PTTL` trả negative codes cho absent/no-expiry; phải assert expected positive TTL đúng policy, không nhầm `-1` (no expiration) với success.

## 31. Redis serialization: result bằng nhau không cần cùng object

Serialization có thể làm hỏng cache dù cache HIT:

- String key và JDK serialization key không cùng raw Redis key.
- JSON enum/record/`BigDecimal` đổi representation giữa releases.
- Serializer mới không đọc DTO schema cũ.
- Cache value chứa sourceVersion thiếu trong serializer.
- Key prefix/method argument khác giữa JVM A và B.

### Test cần kiểm

1. App A ghi P18 qua serializer thật.
2. Đọc bằng cùng App A, verify value equality/version.
3. Đọc qua bean/instance dùng serializer config giống production.
4. Nếu test rolling upgrade, App B version mới đọc entry cũ: chấp nhận/reject **theo kế hoạch compatibility**.
5. Với schema mismatch, app ghi metric và fallback đúng; không trả null/`ABSENT` như business result.

**Không dùng Java native object serialization cho dữ liệu không tin cậy** theo mặc định; lựa chọn format và deserialization safeguards là phần cần review. Trong tests, dùng DTO/serializer tương tự production, không thay bằng `StringRedisTemplate` nếu hệ thống thật dùng JSON codec có metadata riêng.

## 32. Redis key bị xóa khi HIT trong Caffeine

Với pipeline L1→L2:

~~~text
App A L1 holds P18.
Redis L2 P18 is explicitly deleted.
App A read K -> L1 HIT P18, Redis not queried.
App B L1 cold -> Redis MISS, loads source.
~~~

Không mặc định Redis `DEL` khiến App A MISS. Test chính xác đường adapter thực thi:

- Warm L1 A/L2 và kiểm source calls.
- Xóa đúng Redis test key, không dùng shared `FLUSHALL`.
- Gọi App A, verify L1 HIT và Redis GET delta = 0 nếu adapter ưu tiên L1.
- Gọi App B local-cold, verify Redis MISS và source load có kiểm soát.
- Với invalidation/version event có contract, verify A không tiếp tục dùng P18 sau yêu cầu v19.

Một hệ thống chỉ dùng RedisCacheManager trực tiếp sẽ không có behavior này; test phải thể hiện **topology thực**, không dựng behavior tưởng tượng.

## 33. Một MISS đồng thời: test deterministic thay vì sleep

Khi nhiều threads đọc một key cold, đoạn baseline ở mục 7 dùng `getIfPresent` rồi `put` riêng biệt **không coalesce**. Hai callers có thể cùng miss và gọi DB hai lần.

### Bố trí barrier

~~~text
Given cache K empty.
Loader enters and blocks on controllable latch.
Start 16 callers reading K; wait until all started.
Release loader once; gather all Futures with deadline.
Then assert:
  - All successful values are correct and versioned.
  - Source invocation count fits implementation contract.
  - No thread is stuck; in-flight state released.
  - Error handling is deterministic if loader fails.
~~~

Cần có `ready`/`start` latches và timeout để test không treo CI. `CountDownLatch.await(timeout)`, `ExecutorService` và `Future.get(timeout)` hữu ích hơn `Thread.sleep(100)` để “tạo concurrency”.

### Ba kỳ vọng tùy implementation

| Implementation | Kỳ vọng |
| --- | --- |
| `getIfPresent` → compute → `put` không khóa | Duplicate loads **có thể xảy ra**, không assert once |
| Caffeine `cache.get(K, mappingFunction)` | Mapping function có atomic per-key load phù hợp trong một instance; test đúng contract |
| Distributed Redis cache ở hai JVM | Không mặc nhiên chỉ một loader, cần coordination riêng nếu muốn bounded global duplicates |

Không đổi implementation để ép test “chỉ một lần” nếu product requirement không hề cam kết single-flight; hãy đo duplicate load cost và chọn giải pháp phù hợp.

## 34. Caffeine `Cache.get`: test coalescing đúng phạm vi

Ví dụ loader được gộp **trong một Caffeine cache instance**:

~~~java
Cache<ProductKey, VersionedProduct> cache =
    Caffeine.newBuilder().maximumSize(100).build();

AtomicInteger loads = new AtomicInteger();
VersionedProduct result = cache.get(key, k -> {
    loads.incrementAndGet();
    return expensiveSourceLoad(k);
});
~~~

Một concurrency test cho 16 callers dùng cùng `cache.get(key, loader)`, ngăn loader hoàn tất bằng latch và đo `loads.get()`. Với loader thành công và cùng key, Caffeine cung cấp atomic mapping semantics cho API này. Test còn cần verify:

- Các callers đều nhận cùng version/result, không có mutable result bị sửa sau HIT.
- Không bị deadlock do mapping function gọi recursive cache operations không phù hợp.
- Khi mapping function lỗi, exception truyền đúng; entry không bị cache như result.
- Lần retry sau lỗi được phép load lại khi source phục hồi.
- Các keys độc lập không bị một global lock vô tình serial hóa toàn bộ throughput.

`Cache.get` không có nghĩa một loader chạy một lần trên **mọi JVM**; lặp lại test qua App A/B để xác nhận giới hạn.

## 35. Concurrent failures: mọi waiter phải biết loader lỗi

Giả sử 20 callers cùng chờ một `CompletableFuture` in-flight cho key K:

~~~text
Caller A creates future for K.
Callers B..T await same future.
Source load throws TimeoutException.
Future completes exceptionally for all waiters.
In-flight entry is removed/retired according to policy.
Next request after recovery may start a new load.
~~~

Test phải kiểm **fan-out của lỗi** và cleanup, không chỉ request đầu:

- Tất cả waiters nhận failure cùng category hoặc approved fallback, không có caller nhận `ABSENT` giả.
- Không giữ failed future vô hạn nếu policy cho phép retry.
- Caller cancel một mình không hủy job đang phục vụ những waiters khác trừ khi contract quy định.
- Retry sau lỗi dùng backoff và bounded concurrency; không tạo retry storm 20 source calls cùng lúc.
- Source permit được trả lại sau timeout/cancel.

Một cache layer có thể chủ động giữ failure sentinel rất ngắn để giảm tải backend; phải test nó **riêng** và không để sentinel đồng nghĩa với domain not-found.

## 36. Test đa JVM: Caffeine local, Redis shared

Hai threads trong một `@SpringBootTest` vẫn chia cùng heap. Để test L1 per-JVM, dùng **hai tiến trình Spring Boot A và B độc lập**, cùng Redis L2/DB test:

~~~mermaid
flowchart TB
    T[Test harness HTTP client] --> A[App A JVM]
    T --> B[App B JVM]
    A --> CA[(Caffeine L1 A)]
    B --> CB[(Caffeine L1 B)]
    A --> R[(Redis L2 test)]
    B --> R
    A --> DB[(Database test)]
    B --> DB
~~~

### Bài test warm/hit/miss

~~~text
1. A/B healthy, instance IDs different, Redis test empty.
2. GET K via A -> A L1 MISS, Redis L2 MISS, source returns P18.
3. GET K via A -> A L1 HIT, no Redis/source request.
4. GET K via B -> B L1 MISS, Redis L2 HIT, no source load.
5. GET K via B -> B L1 HIT.
6. Restart A only -> A L1 cold, Redis L2 still warm.
7. GET K via A -> Redis L2 HIT, no source load.
~~~

Nếu hệ thống chỉ dùng RedisCacheManager, bỏ các kỳ vọng L1. Nếu có dual-tier adapter nhưng vẫn gọi Redis trên mỗi HIT để kiểm generation, expected Redis GET delta phải phản ánh chính sách đó. **Bài test phải khớp code path thực tế**.

### Identity của hai processes

Harness cần endpoint test-only báo `appInstanceId`/`cacheInstanceId` hoặc cơ chế tương tự; xác minh chúng khác nhau. Route HTTP trực tiếp A/B, đừng để load balancer âm thầm gửi cả hai lượt đến A rồi kết luận Redis shared.

## 37. Redis failure trong hai JVM: HIT local và MISS remote

Kịch bản:

~~~text
A has valid L1 P18, B has no L1 entry.
Redis suddenly unavailable (network fault only in test).
A read K -> allowed L1 HIT under freshness contract.
B read K -> Redis GET ERROR, not MISS.
B tries source within budget or returns explicit 503.
Redis recovers -> B may repopulate L2, A remains correct.
~~~

Test phải assert **lỗi remote cache không bị diễn giải thành domain not-found**, và không để Redis timeout chiếm hết request deadline. Kiểm source load/concurrency khi nhiều keys từ B cùng cần fallback.

### Không dùng lỗi mạng để giả định dữ liệu Redis đã mất

Một Redis service unreachable có thể **vẫn chứa keys**. Khi kết nối hồi phục, app không nên tự `FLUSHALL` rồi warm lại mọi dữ liệu. Test riêng hai trường hợp: mất kết nối tạm thời và keyspace thực sự rỗng.

## 38. Race: loader cũ hoàn tất sau khi key bị invalidate

~~~mermaid
sequenceDiagram
    participant A as App A loader
    participant DB as Source
    participant W as Writer App B
    participant R as Redis
    A->>DB: Read product P18
    DB-->>A: P18
    A->>A: Hold before cache PUT
    W->>DB: COMMIT update P19
    W->>R: Invalidate old key / generation
    A->>R: Attempt PUT P18 after commit
    Note over R: Stale repopulation risk!
~~~

Đây là một **timing bug** không thể kiểm tốt bằng sleep. Đặt barrier đúng **sau khi loader đã đọc P18 nhưng trước khi PUT**:

1. Start A GET K, capture P18.
2. Commit P19 ở B, nhận committedVersion=19.
3. Chạy invalidation/version update có proof theo contract.
4. Release A để nó thử publish P18.
5. GET K có `minVersion=19` phải **không** trả P18; xác minh cache state/version.

Nếu versioned immutable keys được dùng (`product:42:v18` và `product:42:v19`), A có thể lưu P18 dưới **key v18 riêng**, nhưng request current v19 không được chọn nó. Nếu dùng same key, cần atomic publication/version fence hoặc reconciliation phù hợp. Client-side `GET version` rồi `SET` riêng không atomic khi writer khác xen vào.

## 39. Kiểm invalidate và negative INSERT cùng một ma trận

| Đường biến đổi | Cache trước | Source sau commit | Assertion |
| --- | --- | --- | --- |
| UPDATE P18→P19 | Positive P18 | P19 | Current read không trả P18 |
| DELETE P18 | Positive P18 | ABSENT | Read trả ABSENT mới, không giữ positive cũ |
| INSERT K | Negative ABSENT | P19 | Negative entry invalidated/version-rejected |
| UPDATE category membership | Query `[]` hoặc old list | New list | Query generation đổi, không trả old empty |
| Source write ROLLBACK | P18 | P18 | Không công bố P19 chưa commit |
| Invalidation event lost | L1 P18 ở App B | P19 | RYW/minVersion vẫn không trả P18 |
| Loader P18 completes late | MISS ban đầu | P19 | Không overwrite P19 entry |
| Redis DEL error | P18 còn remote | P19 | Error reported; retries/version barrier |

Các test này mở rộng HIT/MISS theo **tính đúng đắn khi nguồn thay đổi**. Tránh tạo test chỉ verify `@CacheEvict` được gọi, vì thông báo đã gọi chưa có nghĩa Redis/JVM khác thực sự loại entry và không bị loader cũ nạp lại.

## 40. Fault injection: chọn lỗi đại diện, không phá shared services

| Điểm inject | Mô phỏng | Oracle chính |
| --- | --- | --- |
| Repository method | `SQLException`, timeout, slow query | Không cache failure thành `ABSENT` |
| Cache L1 | Explicit invalidate, capacity eviction | Source/L2 path đúng |
| Redis GET | Socket timeout/connection refused | Failure phân biệt MISS |
| Redis SET | Connection/OOM error | Source result vẫn đúng theo policy |
| Redis DEL | Error sau source commit | Không che stale risk, durable retry |
| Redis value bytes | Serializer/schema mismatch | Không trả DTO sai hoặc fake empty |
| Redis key expired | TTL dưới test clock/server | Loader chạy lại đúng policy |
| Concurrent same key | Barrier trước source return | Coalescing theo provider contract |
| Concurrent different keys | Burst unique keys | Global source budget |
| DB replica | Version thấp hơn minVersion | Không cache/result stale |
| Event relay | Message delay/loss/reorder | Reconciliation, monotonic version |
| App restart | L1 cold, L2 còn | L2 hit hoặc bounded source load |
| Full Redis cold | Cache keyspace test rỗng | Không tạo DB overload |

Chỉ chạy `FLUSHDB`, simulate network partition, restart Redis hoặc thao tác destructive trên **container/instance test mà run sở hữu**. Không thử trên production hay môi trường shared để “xác nhận” một nhánh.

## 41. Chỉ số và assertions trên từng tầng

Giả sử:

- \(N\): requests tới read adapter.
- \(H_1\): L1 hits.
- \(M_1=N-H_1\): L1 misses.
- \(H_2\): L2 hits trong những lượt đi tới L2.
- \(M_2=M_1-H_2\): L2 misses, bỏ qua errors/bypasses cho mô hình đơn giản.

Khi đó:

\[
\text{L1 hit rate}=\frac{H_1}{N}
\qquad
\text{L2 conditional hit rate}=\frac{H_2}{M_1}
\]

\[
\text{End-to-end cache hit rate}
=\frac{H_1+H_2}{N}
\]

Nếu \(N=1000\), \(H_1=700\), \(H_2=240\), thì L1 hit 70%, L2 conditional hit \(240/300=80\%\), combined hit 94%, chỉ khoảng 60 requests đến source **trong mô hình không retry/failure**.

### Metrics cần quan sát

| Metric đề xuất | Giúp kiểm |
| --- | --- |
| `cache_l1_hits/misses` | Caffeine thật sự chặn bao nhiêu requests |
| `cache_l2_hits/misses/errors` | Redis HIT/MISS/ERROR tách biệt |
| `cache_key_version_rejects` | Entries có nhưng không usable |
| `source_loader_invocations` | Số lần loader **thực sự** chạy |
| `source_db_queries` | Query fan-out và retries bên trong |
| `cache_put_failures` | Source success nhưng write fail |
| `cache_evict_failures` | Consistency risk sau commit |
| `load_failures_by_category` | Timeout vs not-found vs invalid input |
| `inflight_loads` | Concurrency/stampede |
| `retry_attempts` | Retry storm |
| `source_queue_wait/pool_pending` | Backpressure/DB saturation |
| `cache_entry_age/source_version` | Freshness và RYW |
| `http_request_p50/p95/p99` | User-observed latency |
| `redis_memory/evicted_keys` | Capacity effect |

Metric names là **mẫu cho instrumentation**, không khẳng định Caffeine/Redis exporter đã có đầy đủ. Đừng gắn raw cache key/user ID làm metric labels vì cardinality, hiệu năng và privacy. Dùng cache region, result class, failure category, source type, version bucket.

### Đừng tin hit rate nếu số liệu sai mẫu số

Redis `keyspace_misses` chỉ đếm Redis operations, **không đếm L1 hits**. Một Redis hit rate thấp sau khi Caffeine L1 hot không đủ kết luận cache kém. Và combined cache hit cao không chứng minh **correctness**; phải test value/sourceVersion/tenant, chứ không chỉ counters.

## 42. Case study: endpoint “nhanh” nhưng cache test vẫn phải fail

**Bối cảnh giả định:** một dịch vụ Spring Boot có 8 JVM, Caffeine L1 30 giây và Redis L2 5 phút. Endpoint đọc thông tin sản phẩm theo tenant, hỗ trợ `minVersion` để đáp ứng read-your-writes; API phân biệt FOUND, ABSENT và lỗi tải. Khi cache HIT, mục tiêu là không chạy expensive product loader; khi MISS, nạp nguồn và cache result hợp lệ; khi loader fail, phải giữ nguyên tính đúng đắn.

### Thiết kế sai ban đầu

~~~java
@Cacheable(cacheNames = "products", key = "#p0.productId()")
public ProductDto get(ProductKey key) {
    try {
        return repository.find(key).orElse(null);
    } catch (RuntimeException ex) {
        return null;
    }
}
~~~

Các lỗi:

1. Key chỉ chứa `productId`, bỏ tenant và version → có thể HIT sai tenant.
2. `null` gộp cả ABSENT và ERROR → không có source failure semantics.
3. Nếu cache provider/wrapper cho phép cache null sentinel, lỗi DB có thể bị giữ như negative entry.
4. `@Cacheable` không tự bảo vệ `minVersion`/RYW; không có version envelope.
5. Unit test tạo `new ProductService(...)` không đi qua Spring proxy.
6. Khi nhiều JVM cùng miss, có thể đồng loạt gọi database.

### Test cũ (không đủ)

~~~java
@Test
void getReturnsProduct() {
    when(repository.find(any()))
        .thenReturn(Optional.of(expected));
    assertEquals(expected, new ProductService(repository).get(key));
}
~~~

Test trên chỉ xác nhận **source method happy path**. Nó không test Spring Cache, không có lượt HIT thứ hai, không verify source count, không nạp lỗi, không kiểm tenant/version. Một implementation hoàn toàn không có cache cũng PASS.

### Test mới có giá trị

| Test | Given | When | Then |
| --- | --- | --- | --- |
| HIT tránh DB | Warm K_A/P18 | Read K_A | P18, loader zero |
| MISS populate | Empty K_A | Read twice | P18, loader exactly one |
| Load failure | Empty; DB timeout | Read | 503/fallback, no ABSENT PUT |
| Source recovers | First fail, next FOUND | Two reads | Second success/cache populate |
| Domain absent | DB confirms absent | Two reads | 404 according negative policy |
| Empty query | Query returns `[]` | Two reads | 200 [], not 503/404 |
| Tenant mismatch | Warm tenantA/42 | Read tenantB/42 | No cross-tenant HIT |
| RYW version | Cache P18, minVersion19 | Read | Never return P18 |
| TTL expire | Fake time crosses deadline | Read | Loader invoked under policy |
| Redis GET error | L1 cold, Redis timeout | Read | Distinct error, source gate |
| Redis PUT error | DB returns P18 | Read | Source result correct; metric |
| Two JVM | A warm, B L1 cold | Read B | Redis L2 HIT if configured |
| Concurrent same key | 20 callers cold | Read together | Loader calls meet coalescing contract |
| Old loader race | P18 load held, commit P19 | Release loader | P18 cannot overwrite current P19 |

### Thước đo hiệu quả

Giả sử traffic \(Q=2{,}000\) reads/s, Caffeine hit 75%, Redis conditional hit 80%:

\[
Q_{\mathrm{source}}
=2000(1-0.75)(1-0.80)=100\ \text{loads/s}
\]

Nếu Redis L2 bị xóa toàn bộ và L1 vẫn hit 75%, source load **có thể lên khoảng 500/s** khi không coalescing. Nếu database safe budget chỉ 250/s, phải test **bounded source admission** chứ không chỉ test chức năng. Đây là số minh họa, không phải benchmark thực.

### Điều kiện bàn giao

- Kết quả có thể so theo value/sourceVersion/tenant, không chỉ HTTP status.
- Unit/provider/Spring/2-JVM tests tách lớp và chạy độc lập.
- Redis/key/serializer, source error semantics và TTL có assertions cụ thể.
- Concurrent tests có barriers/deadlines và không quá phụ thuộc timing.
- Lỗi tải nguồn không được lưu thành 404 giả hoặc cache success.
- Sau update v19, không có đường HIT/fallback trả v18 khi `minVersion=19`.
- Source load/p95/p99 nằm trong ngân sách kể cả cold cache.

## 43. Ma trận kiểm thử có thể đưa vào test plan

| Cache trạng thái | Source trạng thái | Request | Kết quả mong đợi | Cần verify |
| --- | --- | --- | --- | --- |
| HIT P18 | Healthy | minVersion18 | P18 | loader 0 |
| HIT P18 | Down | minVersion18 | P18 nếu chưa cần check nguồn | không gọi loader ngoài contract |
| HIT P18 | Healthy | minVersion19 | Reject P18 → source | watermark |
| HIT P18 expired | Healthy P19 | current | P19 | source load + PUT |
| HIT P18 expired | Timeout | current | Error hoặc permitted stale | không cache timeout |
| MISS | FOUND P18 | minVersion18 | P18 + cache | source exactly once sequential |
| MISS | ABSENT confirmed | ordinary GET | 404 + optional negative entry | no fake DB error |
| MISS | Empty query | search | 200 [] | empty distinct absent |
| MISS | Timeout | ordinary GET | 5xx/fallback | no success PUT |
| MISS | P18 replica | minVersion19 | bounded error/primary | no stale P18 |
| Redis GET ERROR | Healthy source | ordinary GET | Bounded fallback | metric GET error |
| Redis GET ERROR | Overloaded source | ordinary GET | 503/approved fallback | no unbounded loader |
| Redis PUT ERROR | FOUND P18 | ordinary GET | P18 if best-effort policy | metric PUT failure |
| Redis EVICT ERROR | Source committed P19 | current GET | version gate/retry | no stale success |
| Caffeine L1 MISS | Redis HIT P18 | minVersion18 | P18, promote L1 | source 0 |
| Caffeine L1 HIT | Redis MISS | minVersion18 | P18 if allowed | Redis 0 if local-first |
| Both tiers MISS | Source FOUND | ordinary GET | P18, L2/L1 repopulate | actual source loads |
| Both tiers cold | Many unique keys | burst | bounded throughput | source QPS/queue |
| Both tiers MISS | Source throws | concurrent same key | consistent errors | waiters cleanup |
| Negative HIT ABSENT | INSERT committed | minVersion new | Found after invalidation | not stale 404 |
| Query empty HIT | New product INSERT | query generation new | New list | membership invalidation |
| Old loader P18 | Commit P19 while loading | current | never overwrite v19 | fence/CAS |

### Priority của tests

**P0 correctness:** cross-tenant HIT, cached error as 404, RYW version reject, loader stale repopulation và authorization bypass. **P0 resilience:** repeated cold MISS không phá nguồn, Redis timeout không thành giả success. **P1 performance:** hit rate, coalescing, TTL/capacity trong workload thường. Mức ưu tiên cụ thể tùy hệ thống, nhưng đừng bỏ correctness tests chỉ vì happy-path cache hit rate đẹp.

## 44. Bài tập tình huống có đáp án gợi ý

### Bài A — Test “cache hoạt động” có đủ không?

Test gọi `getProduct(42)` một lần, assert trả ProductDto đúng, dùng service tạo bằng `new`. Có chứng minh Spring `@Cacheable` HIT không?

**Gợi ý:** không. Cần Spring-managed proxy và ít nhất hai lần gọi cùng key, verify repository loader count/actual cache state.

### Bài B — HIT và nguồn

Cache đã chứa P18, mock repository cũng sẵn sàng trả P18. Test chỉ assert result bằng P18. Vì sao chưa đủ?

**Gợi ý:** code có thể gọi repository vô ích. Verify loader **zero** trong đường HIT, đồng thời assert value/version/tenant.

### Bài C — MISS không PUT

Lần đầu MISS trả P18, lần hai cũng trả P18 nhưng repository được gọi hai lần. Test nên fail ở đâu?

**Gợi ý:** expected only one load khi hai calls tuần tự trong TTL; verify repo invocation total=1 và cache contains expected P18.

### Bài D — DB timeout thành null

Repository catch timeout rồi trả `null`; controller map null thành 404. Có thể cache null/negative không?

**Gợi ý:** không. Timeout không chứng minh absent. Dùng typed error/exception, không cache như domain NOT_FOUND.

### Bài E — Negative HIT

DB xác nhận ID 42 không có; app cache `ABSENT` 10 giây. Lần hai query cùng key thì nên gọi DB bao nhiêu lần bổ sung?

**Gợi ý:** 0 nếu entry còn hợp lệ; nhưng phải phân biệt absent marker với cache MISS.

### Bài F — INSERT sau negative cache

DB INSERT ID 42 thành công trong lúc negative entry còn TTL 10 giây. Có nên tiếp tục trả 404 cho request `minVersion` mới?

**Gợi ý:** không nếu policy đòi read-your-writes/current. Negative entry phải invalidate hoặc bị version check từ chối.

### Bài G — Danh sách rỗng

GET category không có sản phẩm trả 200 `[]`. DB sau đó timeout; test dùng `Optional.empty()` cho cả hai. Vấn đề?

**Gợi ý:** mất semantics query result vs infrastructure failure; cần result types khác và test nguồn lỗi không cache empty.

### Bài H — Test TTL bằng sleep

Test `Thread.sleep(1001)` rồi assert expired. Vì sao dễ flaky?

**Gợi ý:** scheduler/CI load và timing tolerance; dùng Caffeine Ticker nhân tạo, cho Redis integration dùng bounded polling.

### Bài I — Weight eviction

Cache `maximumSize(1)` PUT A rồi B. Test luôn assert A mất và B còn. Có chắc?

**Gợi ý:** không nên phụ thuộc eviction/admission policy không cam kết thứ tự. Assert capacity invariant và reload semantics.

### Bài J — Redis GET timeout

Redis socket timeout nhưng handler trả `CacheMiss`. Source lại outage. API map thành 404. Test nào bắt được?

**Gợi ý:** inject cache read failure riêng, assert 5xx/fail-closed hoặc policy fallback, không cached ABSENT.

### Bài K — Redis SET fail

DB FOUND P18, Redis SET bị từ chối. Có bắt buộc HTTP 500 không?

**Gợi ý:** tùy contract. Với best-effort data cache, có thể trả P18 và ghi cache-put error; không biến thành 404.

### Bài L — Redis EVICT fail

DB commit P19 rồi Redis DEL fail. Có được bỏ qua giống PUT failure không?

**Gợi ý:** không mặc nhiên. Có stale-read risk; cần durable invalidation/reconciliation/version barrier và alert.

### Bài M — Self-invocation

`this.load(key)` gọi method có `@Cacheable`. Test qua Spring facade cho thấy loader chạy hai lần. Nguyên nhân?

**Gợi ý:** call không đi qua Spring proxy; tách cached method sang bean khác hoặc dùng adapter trực tiếp.

### Bài N — Cache key thiếu tenant

Tenant A/B cùng productId42, cache key chỉ `42`. Có thể test “DB không bị gọi lần hai” PASS mà vẫn sai?

**Gợi ý:** có. B có thể nhận cached Product A. Test key isolation và cross-tenant correctness.

### Bài O — `sync=true` trên hai JVM

Một test 16 threads trong App A chứng minh loader chạy một lần. Có đủ để nói Redis distributed single-flight không?

**Gợi ý:** không. Test qua App B riêng JVM; provider behavior và coordination toàn cụm khác local coalescing.

### Bài P — Source load cùng một key

Baseline `getIfPresent → load → put` gặp 20 concurrent callers. Nếu DB bị gọi 20 lần, có phải cache implementation hỏng?

**Gợi ý:** có thể là behavior hợp với thiết kế không có coalescing. Nếu muốn per-key single-flight, dùng Caffeine `Cache.get(K, mappingFunction)` hoặc in-flight future và test mới.

### Bài Q — Loader exception shared future

Mọi callers cùng chờ future, loader timeout. Một caller nhận `ABSENT`, một caller treo vĩnh viễn. Test thiếu gì?

**Gợi ý:** fan-out exceptional completion, waiters cleanup và bounded deadlines; không giữ failed futures vĩnh viễn.

### Bài R — Caffeine và Redis result identity

Test Redis HIT dùng `assertSame(resultBefore, resultAfter)`. Có nên không?

**Gợi ý:** không, Redis serialization thường tạo object mới. Assert semantic equality/version/schema, không reference identity.

### Bài S — Redis TTL

Redis `PTTL(key)` trả `-1` sau PUT; test chỉ assert GET có value. Nhầm gì?

**Gợi ý:** `-1` nghĩa là key tồn tại nhưng không có expire; phải test TTL positive/within limit nếu retention policy bắt buộc.

### Bài T — P18 cached, request minVersion19

Caffeine HIT value P18 chưa expired, code return ngay. Test cần fail không?

**Gợi ý:** có khi RYW/minVersion là contract. Version check phải từ chối P18 bất kể TTL.

### Bài U — Loader PUT sau invalidation

App A đọc P18, B commit P19+evict, A PUT P18 cuối. Vì sao test `DEL succeeded` chưa đủ?

**Gợi ý:** stale repopulation. Dùng barrier sau source read, trước publish; assert version fencing/current key.

### Bài V — Redis Cluster node lỗi

Một integration test Redis standalone pass khi chặn GET. Có đủ bảo đảm Redis Cluster hash-slot failure behavior?

**Gợi ý:** chưa. Topology-specific integration cần Cluster thật/đường routing/timeout phù hợp.

### Bài W — Hit rate tính sai

1000 requests: L1 HIT 700; trong 300 L1 misses, Redis HIT 240. L2 conditional hit rate và combined hit rate?

**Gợi ý:** \(240/300=80\%\); combined \((700+240)/1000=94\%\), nguồn khoảng 60 loads theo mô hình không retry/error.

### Bài X — Cache cold trong rollout

Redis L2 mất hết key, App A/B restart làm L1 cold, DB safe budget 250 loads/s nhưng workload tạo 2000 unique misses/s. Một test chức năng mỗi key trả đúng 200 liệu có đủ?

**Gợi ý:** không. Cần source concurrency/rate budget, load shedding, bounded queues, đo p95/p99/DB QPS và bảo vệ correctness khi fallback bị từ chối.

### Bài Y — Authorize trên cached method body

User A được phép, nạp profile vào cache. User B không được phép nhưng cùng key; method body chứa `checkAuth` không chạy trên HIT. Test cần có gì?

**Gợi ý:** Spring integration với hai principals; verify gate chạy trên mọi request bên ngoài cached method và B không nhận protected value.

### Bài Z — Khi nào một test được coi là đạt?

Test Redis GET timeout pass vì response 503. Có cần kiểm gì thêm?

**Gợi ý:** có. Không negative-cache error, không retry vô hạn, source permits/threads được release, metrics đúng, không để stale/error result trong cache và request tiếp theo hồi phục được.

## 45. Checklist thực thi và review test suite

### Thiết kế contract

- [ ] Có định nghĩa rõ `HIT`, `MISS`, `CACHE_ERROR`, `FOUND`, `ABSENT`, `EMPTY_RESULT`, `LOAD_FAILURE`.
- [ ] Domain not-found chỉ được tạo từ source query **thành công**, không phải timeout/connection error.
- [ ] Có version/tenant/permission scope trong test oracle, không chỉ assert HTTP 200.
- [ ] Quy định khi nào được phục vụ stale và hardDeadline/minVersion nào bắt buộc.
- [ ] Xác định cơ chế negative caching riêng và thời hạn lưu ABSENT phù hợp.
- [ ] Xác định cache write failure có cho phép trả source success không; evict failure phải có policy khác.
- [ ] Đặt retry/overall deadline/source concurrency budget theo đường lỗi.

### Unit/provider tests

- [ ] Test cache HIT value + **zero expensive loader calls** theo đúng boundary.
- [ ] Test cold MISS, loader FOUND, cache PUT và subsequent HIT.
- [ ] Test cache loader throw/timeout không để entry mang false ABSENT/success.
- [ ] Test source hồi phục sau failure và cache có thể nạp lại.
- [ ] Test domain ABSENT, empty-list, invalid input, source exception là kết quả khác nhau.
- [ ] Test negative TTL và INSERT làm negative entry stale.
- [ ] Test tenant/key differentiation, canonical key và schema/algorithm versions.
- [ ] Caffeine dùng test Ticker/Clock, không sleep dài để kiểm TTL.
- [ ] Test expiration visibility khác immediate physical cleanup/`estimatedSize`.
- [ ] Test capacity eviction không phụ thuộc thứ tự victim của policy không cam kết.
- [ ] Test immutable cache result/defensive copy nếu API trả mutable DTO.

### Spring/Redis integration

- [ ] `@EnableCaching` được bật trong context dùng để kiểm thử.
- [ ] Test gọi Spring-managed bean qua proxy, không chỉ dùng `new`.
- [ ] Test key SpEL/KeyGenerator, cache name và CacheManager đúng provider.
- [ ] Test self-invocation/proxy call path, cache adapter thực chứ không chỉ annotation.
- [ ] Test `@Cacheable` HIT không bỏ qua authorization/validation bắt buộc.
- [ ] Test `sync=true` theo provider behavior/version thực, không suy là distributed lock.
- [ ] Redis test có instance/namespace **cô lập thuộc test run**.
- [ ] Redis serializer/prefix/schema/`PTTL` và result version được assert trên entry thật.
- [ ] Redis GET timeout vs actual MISS được test riêng.
- [ ] Redis SET/PUT OOM/network failures không biến source success thành not-found.
- [ ] Redis EVICT/CLEAR failures không bị nuốt nếu ảnh hưởng correctness.
- [ ] Rolling serializer/version compatibility có acceptance riêng khi nhiều ứng dụng dùng Redis.

### Concurrency và nhiều tiến trình

- [ ] Per-key coalescing test dùng barriers/latches và futures có deadline.
- [ ] Loader failure shared giữa waiters không tạo unbounded retries/hung futures.
- [ ] Cancellation release source permits và không phá waiters khác ngoài contract.
- [ ] Burst many-unique-key MISS có global source rate/concurrency budget.
- [ ] Có test **hai JVM độc lập**, Caffeine L1 A/B riêng, Redis L2 chung.
- [ ] Redis deletion không bị hiểu nhầm tự xóa Caffeine L1 của mọi JVM.
- [ ] Redis outage tách với Redis dataset loss; recovery không mass-flush vô lý.
- [ ] Loader P18 hoàn tất sau commit P19 không được stale-repopulate current key.
- [ ] DB replica lag không trả version thấp hơn `minVersion` bắt buộc.
- [ ] Event/permission/invalidation gap không làm cached HIT sai quyền hoặc sai source version.

### Test reliability và vận hành

- [ ] Fixtures cô lập, có setup/cleanup deterministic, không phụ thuộc test order.
- [ ] Không thao tác `FLUSHALL`, stop Redis hay fault injection trên shared production.
- [ ] Concurrent/barrier tests có timeout trong mọi đường và cleanup executors.
- [ ] Không dùng `Thread.sleep` làm cơ chế đồng bộ test chính.
- [ ] Asynchronous tests dùng bounded polling/condition-based wait thay vì assert thời gian tuyệt đối.
- [ ] Có đo actual source method invocations **và** SQL/API fan-out.
- [ ] Metrics HIT/MISS/ERROR theo từng tầng có mẫu số đúng.
- [ ] Đo source QPS/queue/pool/p95/p99 và duplicate computations khi cache cold.
- [ ] Không đưa raw key, user ID hoặc PII vào high-cardinality metric labels.
- [ ] Test report ghi rõ những trường hợp chưa chạy vì thiếu Docker/Redis/topology.
- [ ] Acceptance có cả correctness, availability và hiệu năng; không coi hit rate cao là bằng chứng đủ.

### Chú ý khi sửa code sau một test thất bại

Không “sửa test để pass” bằng cách bỏ assertion source calls hoặc ẩn exception. Trước tiên hỏi: kết quả sai là do **logic cache**, **test fixture không cô lập**, **Spring proxy không kích hoạt**, **provider API behavior hiểu sai**, hay **contract chưa rõ**? Nếu contract thiếu, quyết định ở mức nghiệp vụ rồi mới cập nhật cả implementation lẫn test.

## 46. Tổng kết

**Kiểm thử đường trúng cache, trượt cache và tải thất bại** là nền tảng để dùng cache mà không đánh đổi tính đúng đắn. **HIT** phải trả đúng value/version/scope và tránh những expensive source loads không cần thiết; **MISS** phải nạp từ nguồn có thẩm quyền, lưu kết quả hợp lệ và tạo HIT khi đọc lại; **LOAD FAILURE** phải giữ nguyên phân biệt lỗi hạ tầng với `ABSENT`, `EMPTY_RESULT` và một giá trị nghiệp vụ thành công.

Với **Caffeine**, dùng cache instance thật và fake `Ticker` để kiểm expiry, eviction, negative caching và per-key load concurrency. Với **Spring Cache**, test phải đi qua **Spring-managed proxy**, xác nhận cache name/key SpEL và không để HIT bỏ qua authorization. Với **Redis**, test provider thật trong môi trường cô lập để kiểm serialization, TTL, kết nối và cache read/write failures. Với **L1 + L2**, cần ít nhất hai JVM độc lập mới kiểm được local/remote cache semantics và lỗi khi một pod chưa warm.

Không chỉ đo HTTP 200 hay hit rate. Một test cache tốt còn chứng minh **số source loads, side effects, exception classification, sourceVersion/minVersion, stale repopulation, queue/deadline và khả năng phục hồi**. Lỗi khó nhất thường xuất hiện khi nhiều requests cùng miss hoặc một loader cũ hoàn tất sau invalidation, nên hãy dùng barriers và fault injection có kiểm soát thay vì phụ thuộc vào timing ngẫu nhiên.

**Nguyên tắc cuối:** mỗi nhánh cache phải có một test oracle giải thích được **đã đọc từ đâu, đã trả dữ liệu gì, đã gọi nguồn bao nhiêu lần và đã xử lý lỗi/phiên bản ra sao**. Khi HIT, MISS và LOAD FAILURE được kiểm chứng bằng các lớp test phù hợp, cache mới giúp giảm độ trễ và tải nguồn mà vẫn bảo vệ đúng dữ liệu, độ mới và ngân sách vận hành.
