# Tái hiện rồi xử lý cuộc đua nạp dữ liệu sau vô hiệu hóa

## 1. Mục tiêu thực hành: vì sao cache đã bị xóa vẫn có thể chứa dữ liệu cũ?

Trong chương **Thực hành tổng hợp** của module **DATA_CACHING**, bài này tập trung vào một race condition rất dễ bị bỏ sót khi triển khai cache-aside: **một loader đọc dữ liệu cũ từ source, bị chậm lại, trong lúc đó writer cập nhật dữ liệu và invalidation xóa cache; loader cũ tiếp tục chạy rồi ghi lại dữ liệu đã lỗi thời sau khi invalidation hoàn tất**.

Đây thường được gọi là **stale-fill race**, **late put after invalidation** hoặc **read–invalidate–put race**. Lỗi có thể xảy ra với Redis L2, Caffeine L1 hoặc cả hai tầng. TTL hữu hạn chỉ giới hạn khoảng thời gian dữ liệu cũ tồn tại; nó không ngăn loader cũ tái tạo một entry stale ngay sau khi key vừa bị xóa.

Mục tiêu không chỉ là đọc một ví dụ lý thuyết. Người học sẽ:

1. Tạo một test tái hiện race có thứ tự xác định bằng `CountDownLatch`/barrier, không phụ thuộc `Thread.sleep`.
2. Chạy test với implementation cache-aside ngây thơ để nhìn thấy stale value xuất hiện sau invalidation.
3. Thêm generation/fencing token và source revision floor để chặn loader cũ publish.
4. Bảo vệ publish vào Redis bằng một thao tác atomic; đồng bộ invalidation với Caffeine L1.
5. Xử lý duplicate/out-of-order events, source replica lag, loader timeout và Redis failover.
6. Đo được stale publish bị từ chối, invalidation lag, L1/L2 hit/miss và source load.
7. Hoàn thành lab nhiều pods, kiểm thử hồi quy và runbook xử lý khi race đã xảy ra.

### 1.1. Hệ thống dùng trong bài

Một dịch vụ Spring Boot `catalog-api` có:

- PostgreSQL là source of truth.
- Redis là shared L2 cache.
- Caffeine là local L1 cache trên từng pod.
- Domain update được ghi cùng transactional outbox trong DB transaction.
- Outbox relay phát `ProductChanged` sau commit.
- Mỗi sản phẩm có một `sourceRevision` tăng đơn điệu theo lần commit.
- 8 application pods có thể cùng đọc một product key.

Sơ đồ dữ liệu:

~~~mermaid
flowchart LR
    API["API request"] --> L1["Caffeine L1"]
    L1 -->|MISS| L2["Redis L2"]
    L2 -->|MISS| SRC["PostgreSQL source"]
    SRC --> L2
    L2 --> L1
    W["Product writer"] --> DB["DB transaction"]
    DB --> OUT["Transactional outbox"]
    OUT --> EVT["Event relay / broker"]
    EVT --> INV["Invalidation consumers"]
    INV --> L2
    INV --> L1
~~~

Sơ đồ cho thấy các thành phần tham gia; **outbox không biến DB và Redis thành một transaction nguyên tử**. Giữa thời điểm DB commit và thời điểm invalidation consumer xử lý event vẫn có propagation lag. Bài sẽ tách rõ race do loader publish trễ với khoảng stale-read trước khi event đến.

### 1.2. Dữ liệu mẫu

Giả sử product `P123` có:

| Trạng thái | Source revision | Giá hiển thị |
| --- | ---: | ---: |
| Trước update | 41 | 1.250.000 VND |
| Sau update | 42 | 1.190.000 VND |

Mọi con số là dữ liệu giả cho lab. `sourceRevision` là revision nghiệp vụ do source cấp; không lấy timestamp của Redis `SET` thay cho revision.

## 2. Cache-aside ngây thơ và timeline gây lỗi

Một implementation đơn giản thường làm:

~~~java
ProductCard get(ProductKey key) {
    ProductCard cached = redis.get(key);
    if (cached != null) {
        return cached;
    }

    ProductCard loaded = repository.findById(key.productId());
    redis.set(key, loaded, ttl);
    return loaded;
}

void onProductChanged(ProductKey key) {
    redis.delete(key);
}
~~~

Code này có thể đúng trong happy path nhưng không có cơ chế nhận biết một loader bắt đầu **trước** invalidation và kết thúc **sau** invalidation.

### 2.1. Timeline stale-fill

~~~text
T0  Pod A: Redis GET P123 -> MISS.
T1  Pod A: PostgreSQL SELECT -> revision 41.
T2  Pod A: bị pause trước Redis SET.

T3  Writer: UPDATE P123 -> revision 42, COMMIT.
T4  Outbox relay phát ProductChanged(revision=42).
T5  Invalidation consumer: Redis DEL P123.
T6  Invalidation consumer: Caffeine L1 entries được invalidate.
T7  Pod A: tiếp tục chạy, Redis SET revision 41.
T8  Pod B: Redis GET -> HIT revision 41.
~~~

Tại `T6`, operator nhìn thấy key đã bị xóa và nghĩ cache sạch. Nhưng `T7` tạo lại entry cũ. **Delete không hủy những loader đang chạy**; nó chỉ tác động đến entry tồn tại tại thời điểm lệnh xóa có hiệu lực.

### 2.2. Vì sao TTL không sửa được race?

Giả sử stale value revision 41 được ghi lại với TTL 30 giây tại `T7`. Nó có thể được phục vụ thêm gần 30 giây dù source đã ở revision 42 từ `T3`. Nếu mỗi request stale lại refresh TTL hoặc L1 copy reset TTL, khoảng sai có thể kéo dài hơn.

TTL là giới hạn thời gian giữ entry tính từ một mốc cụ thể; nó không chứng minh **revision của value vẫn mới nhất**. Cần một guard ngăn publish value có revision thấp hơn revision đã biết sau invalidation.

### 2.3. Vì sao tăng TTL hoặc giảm TTL đều không phải lời giải?

- TTL dài: stale-fill có thể sống lâu hơn.
- TTL ngắn: cửa sổ stale nhỏ hơn nhưng race vẫn xảy ra; nhiều miss có thể tăng source load.
- Xóa key thêm lần nữa: loader khác vẫn có thể ghi trễ sau lần xóa thứ hai.
- Tăng retry: có thể làm source overload, trong khi stale loader vẫn còn chạy.
- Chỉ dùng `synchronized` trong một pod: các pods khác không cùng lock.

## 3. Tái hiện race một cách deterministic

Một test dùng `Thread.sleep(100)` để “hy vọng” loader A chậm thường flaky: máy nhanh/chậm hoặc CI scheduling thay đổi sẽ làm thứ tự không còn như dự kiến. Hãy dùng latch để điều khiển chính xác thời điểm loader được phép publish.

### 3.1. Test fixture đơn giản

~~~java
record ProductCard(String id, long priceMinor, long sourceRevision) {}

interface ProductRepository {
    ProductCard load(String productId);
}

interface ProductCache {
    ProductCard get(String productId);
    void put(String productId, ProductCard value);
    void invalidate(String productId);
}
~~~

Các interface trên là fixture của lab. Trong hệ thật, key còn phải có trusted tenant/locale/currency/price tier nếu những chiều đó ảnh hưởng representation.

### 3.2. Cache-aside implementation ngây thơ

~~~java
final class NaiveProductReader {
    private final ProductRepository repository;
    private final ProductCache cache;

    NaiveProductReader(ProductRepository repository, ProductCache cache) {
        this.repository = repository;
        this.cache = cache;
    }

    ProductCard get(String id) {
        ProductCard hit = cache.get(id);
        if (hit != null) return hit;

        ProductCard loaded = repository.load(id);
        cache.put(id, loaded);
        return loaded;
    }

    void invalidate(String id) {
        cache.invalidate(id);
    }
}
~~~

Test double tối thiểu để chạy ví dụ:

~~~java
import java.util.concurrent.ConcurrentHashMap;

final class InMemoryProductCache implements ProductCache {
    private final ConcurrentHashMap<String, ProductCard> values =
        new ConcurrentHashMap<>();

    @Override
    public ProductCard get(String key) {
        return values.get(key);
    }

    @Override
    public void put(String key, ProductCard value) {
        values.put(key, value);
    }

    @Override
    public void invalidate(String key) {
        values.remove(key);
    }
}
~~~

### 3.3. Dựng latch để chặn loader A

~~~java
import static org.junit.jupiter.api.Assertions.*;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import org.junit.jupiter.api.Test;

class StaleFillRaceTest {
    @Test
    void naiveLoaderCanRepublishOldRevisionAfterDelete() throws Exception {
        CountDownLatch sourceRead = new CountDownLatch(1);
        CountDownLatch allowPublish = new CountDownLatch(1);
        InMemoryProductCache cache = new InMemoryProductCache();

        ProductRepository repository = id -> {
            sourceRead.countDown();
            await(allowPublish);
            return new ProductCard(id, 1_250_000, 41);
        };
        NaiveProductReader reader =
            new NaiveProductReader(repository, cache);

        ExecutorService pool = Executors.newSingleThreadExecutor();
        try {
            Future<ProductCard> oldLoad = pool.submit(
                () -> reader.get("P123")
            );

            assertTrue(sourceRead.await(2, TimeUnit.SECONDS));
            reader.invalidate("P123"); // writer revision42 đã commit
            assertNull(cache.get("P123"));

            allowPublish.countDown();
            assertEquals(41, oldLoad.get(2, TimeUnit.SECONDS).sourceRevision());
            assertEquals(41, cache.get("P123").sourceRevision());
        } finally {
            allowPublish.countDown();
            pool.shutdownNow();
        }
    }

    private static void await(CountDownLatch latch) {
        try {
            if (!latch.await(2, TimeUnit.SECONDS)) {
                throw new AssertionError("Timed out waiting for test gate");
            }
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            throw new AssertionError(e);
        }
    }
}
~~~

`InMemoryProductCache` là test double cần implement bằng `ConcurrentHashMap`. Test này **cố ý chứng minh implementation sai**: sau khi `invalidate`, cache rỗng; khi mở latch, loader cũ ghi revision 41 trở lại. Test không phải assertion mong muốn cho production; nó là reproduction trước khi sửa.

### 3.4. Thứ tự chạy test cần được giữ

1. Bắt đầu loader A trên thread riêng.
2. Chờ `sourceRead` xác nhận A đã đọc source revision 41 và đang bị chặn.
3. Giả lập writer commit revision 42.
4. Gọi invalidation và xác nhận cache trống.
5. Mở `allowPublish`.
6. Xác nhận implementation ngây thơ ghi lại revision 41.

Không dùng sleep để điều khiển race; timeout trong `await` chỉ là **giới hạn test bị treo**, không quyết định thứ tự concurrency.

## 4. Nguyên tắc sửa: invalidation phải làm mất quyền publish của loader cũ

Chỉ xóa cache entry chưa đủ. Khi loader bắt đầu, nó cần nắm một **fencing token/generation**. Khi invalidation xảy ra, generation tăng. Trước khi publish, loader phải chứng minh token vẫn còn hiện hành và source revision không thấp hơn revision floor đã biết.

~~~text
Loader A starts:
    capturedGeneration = 7
    source returns revision41

Writer commits revision42
Invalidation:
    generation becomes 8
    revisionFloor becomes 42
    remove current cache entry

Loader A tries to publish:
    expected generation = 7
    current generation  = 8
    -> REJECT
~~~

Hai điều kiện bổ sung:

- `sourceRevision >= revisionFloor`: không cho source replica lag hoặc loader cũ ghi revision thấp hơn.
- `now < freshUntil`: không publish một snapshot đã hết freshness chỉ vì generation còn khớp.

**Generation** xác định một lần nạp còn thuộc thời kỳ trước hay sau invalidation. **Revision floor** xác định dữ liệu nguồn tối thiểu phải đạt. Chúng giải quyết hai vấn đề liên quan nhưng không thay thế nhau.

### 4.1. Phân biệt generation và source revision

| Giá trị | Ai cấp | Ví dụ | Dùng để |
| --- | --- | ---: | --- |
| Source revision | Source of truth | 41 → 42 | Xác định thứ tự cập nhật nghiệp vụ |
| Cache generation | Invalidation coordinator | 7 → 8 | Fencing loader đã bắt đầu trước invalidation |
| Loader ID | Request/attempt | `load-abc` | Trace/debug một attempt, không làm thứ tự |
| Freshness deadline | Source/policy | `10:00:30Z` | Giới hạn thời điểm được serve như fresh |

Không dùng timestamp client hoặc UUID random thay cho source revision nếu cần so sánh lớn/nhỏ. Nếu source không cấp revision monotonic, cần một version token/sequence có semantics tương đương được thiết kế ở nguồn.

Source phải tăng revision cho **mọi commit làm thay đổi bất kỳ projection/cache value nào phụ thuộc aggregate đó**. Nếu thay đổi giá hiển thị nhưng revision không tăng, revision floor không thể phát hiện stale value dù fencing code chạy đúng.

### 4.2. Invalidation event cần mang revision

Ví dụ event:

~~~json
{
  "eventId": "evt-90042",
  "eventType": "ProductChanged",
  "productId": "P123",
  "sourceRevision": 42,
  "committedAt": "2026-12-05T03:00:00Z"
}
~~~

Đây là payload minh họa; event thực tế cần định nghĩa tenant/aggregate identity, event schema version và metadata cần cho dependency mapping. Không đưa raw private data không cần thiết vào event.

### 4.3. Định nghĩa invariant trước khi code

Với một cache identity `K`, hệ thống cần giữ:

1. **No stale publish:** loader có generation cũ không được publish sau khi generation mới đã được áp dụng.
2. **No revision regression:** entry được serve/publish không thấp hơn revision floor đã biết cho consistency mode tương ứng.
3. **No deadline extension:** chuyển L2→L1 hoặc migrate value không kéo dài `freshUntil`.
4. **No scope reuse:** value phải khớp tenant/locale/currency/tier/visibility.
5. **Bounded work:** invalidation/reload/retry có deadline và concurrency budget.
6. **Observable rejection:** stale publish bị từ chối phải đo được; không biến thành cache miss im lặng khiến khó chẩn đoán.

## 5. Sửa trong một JVM: generation token + atomic per-key publish

Với Caffeine L1, có thể dùng generation map và thao tác `compute` trên cùng per-key map để tuần tự hóa publish với local invalidation. **Chỉ dùng `AtomicLong` check rồi gọi `cache.put` rời nhau là chưa đủ**: invalidation có thể xen giữa hai lệnh.

### 5.1. Local coordinator minh họa

~~~java
import com.github.benmanes.caffeine.cache.Cache;
import java.time.Clock;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.atomic.AtomicLong;

record CacheSnapshot(
    ProductCard value,
    long sourceRevision,
    long generation,
    java.time.Instant freshUntil
) {}

final class LocalFencedCache {
    private final Cache<String, CacheSnapshot> cache;
    private final ConcurrentHashMap<String, AtomicLong> generations =
        new ConcurrentHashMap<>();
    private final ConcurrentHashMap<String, AtomicLong> revisionFloors =
        new ConcurrentHashMap<>();
    private final Clock clock;

    LocalFencedCache(Cache<String, CacheSnapshot> cache, Clock clock) {
        this.cache = cache;
        this.clock = clock;
    }

    long captureGeneration(String key) {
        return generations.computeIfAbsent(
            key, ignored -> new AtomicLong()
        ).get();
    }

    long currentRevisionFloor(String key) {
        return revisionFloors.computeIfAbsent(
            key, ignored -> new AtomicLong()
        ).get();
    }

    CacheSnapshot getIfValid(String key, long minimumRevision) {
        CacheSnapshot[] result = {null};
        cache.asMap().computeIfPresent(key, (ignored, current) -> {
            long generation = captureGeneration(key);
            long floor = Math.max(
                currentRevisionFloor(key), minimumRevision
            );
            boolean valid =
                current.generation() == generation
                && current.sourceRevision() >= floor
                && clock.instant().isBefore(current.freshUntil());
            if (!valid) return null;
            result[0] = current;
            return current;
        });
        return result[0];
    }

    boolean publish(
        String key, long capturedGeneration, long minimumRevision,
        CacheSnapshot candidate
    ) {
        boolean[] accepted = {false};

        cache.asMap().compute(key, (ignored, current) -> {
            long generation = captureGeneration(key);
            long floor = Math.max(
                currentRevisionFloor(key), minimumRevision
            );
            boolean valid =
                generation == capturedGeneration
                && candidate.generation() == capturedGeneration
                && candidate.sourceRevision() >= floor
                && clock.instant().isBefore(candidate.freshUntil());

            if (!valid) return current;
            accepted[0] = true;
            return candidate;
        });
        return accepted[0];
    }

    void invalidate(String key, long committedRevision) {
        AtomicLong floor = revisionFloors.computeIfAbsent(
            key, ignored -> new AtomicLong()
        );
        floor.accumulateAndGet(committedRevision, Math::max);

        AtomicLong generation = generations.computeIfAbsent(
            key, ignored -> new AtomicLong()
        );
        generation.incrementAndGet();

        // Same per-key compute serialization as publish().
        cache.asMap().compute(key, (ignored, current) -> null);
    }
}
~~~

Đây là **mẫu minh họa cho local L1**, cần hoàn thiện theo codebase thực:

- `ProductCard`, `CacheSnapshot` và Caffeine cache type phải được định nghĩa đúng DTO/identity.
- Trong production, tránh dùng mutable boolean array nếu có thể dùng holder/return result rõ ràng; code được rút gọn để làm nổi bật synchronization boundary.
- `captureGeneration` và `currentRevisionFloor` ở đây là local metadata; invalidation handler phải cập nhật chúng trước khi local cache được coi là hợp lệ.
- `cache.asMap().compute` tuần tự hóa các thao tác trên cùng key; **publish và invalidate đều phải đi qua cùng synchronization primitive**. Một check generation bên ngoài rồi `put` trực tiếp sẽ tái tạo race.
- Metadata maps cũng phải có lifecycle/cleanup phù hợp; không để generation map tăng vô hạn khi entity keyspace lớn.

### 5.2. Vì sao thứ tự generation bump rồi invalidate quan trọng?

1. Invalidation tăng generation/floor trước.
2. Sau đó nó dùng cùng per-key compute để xóa entry L1.
3. Publisher dùng cùng compute và kiểm token ngay trong critical section.

Nếu publisher lấy compute lock trước, nó có thể ghi; invalidator sau đó lấy lock và xóa entry. Nếu invalidator tăng generation/xóa trước, publisher vào sau sẽ thấy token mismatch và từ chối. **Không tách check và put thành hai thao tác không đồng bộ.**

### 5.3. Test local fix với cùng latch

Thay `NaiveProductReader` bằng reader:

~~~java
ProductCard loadAndPublish(String key, long requiredRevision) {
    long token = fencedCache.captureGeneration(key);
    ProductCard source = repository.load(key);

    CacheSnapshot candidate = new CacheSnapshot(
        source, source.sourceRevision(), token,
        sourceFreshUntil(source)
    );

    boolean accepted = fencedCache.publish(
        key, token, requiredRevision, candidate
    );
    if (!accepted) {
        // Không trả candidate stale chỉ vì cache không nhận.
        return reloadOrRejectByConsistencyPolicy(key, source);
    }
    return source;
}
~~~

`sourceFreshUntil`, `repository` và `reloadOrRejectByConsistencyPolicy` là logic ứng dụng cần định nghĩa. Với một request đã bắt đầu trước update, có thể caller vẫn nhận source snapshot cũ theo semantics của request; bài toán **không được phép là đưa snapshot cũ trở lại cache cho requests mới**. Nếu contract yêu cầu read-after-write cho chính caller đó, caller cũng phải kiểm revision floor và không trả candidate cũ.

Trong test, sau khi invalidation revision 42 đã hoàn tất, mở latch cho loader revision 41. Assert:

- `publish(...)` trả `false`.
- Cache L1 không chứa revision 41.
- `rejected_stale_publish` tăng đúng một lần.
- Reader không tự trả `ProductCard` revision 41 nếu request có required floor 42.

### 5.4. Không giữ lock trong lúc gọi database

Đừng bao quanh toàn bộ `repository.load()` bằng synchronized lock toàn keyspace. Source call có thể chậm hoặc timeout; giữ lock làm requests khác xếp hàng, tăng tail latency và lock contention. Chụp token **trước** source load, gọi source ngoài critical section, rồi chỉ giữ vùng atomic ngắn ở bước publish.

## 6. Multi-pod và Redis L2: fencing phải nằm ở nơi các pods cùng kiểm tra

Local generation map chỉ có hiệu lực trong một JVM. Nếu pod A biết generation 8 còn pod B vẫn là generation 7, B có thể publish/serve value cũ. **Redis L2 cần một guard shared/atomic** để mọi writer cùng tôn trọng.

### 6.1. Key layout cho một logical product

Ví dụ dùng Redis Cluster hash tag để các keys cần thao tác nguyên tử nằm cùng hash slot:

~~~text
catalog:{tenant42|P123}:card:v4:data
catalog:{tenant42|P123}:card:v4:generation
catalog:{tenant42|P123}:card:v4:revision-floor
~~~

`{tenant42|P123}` là hash tag minh họa, không nhất thiết dùng raw tenant/product IDs trong môi trường thực. Có thể tạo stable HMAC/fingerprint của canonical identity. Mọi dimensions ảnh hưởng representation phải được đưa vào identity; không bỏ currency/locale/price tier để gom keys.

Hash tag chỉ phục vụ cùng slot; **không** gom tất cả products vào một hash tag chung vì sẽ tạo hot shard.

### 6.2. Capture token trước khi đọc source

~~~text
1. GET generation and revision-floor from Redis.
2. Capture (generation=7, floor=41).
3. Read source; receive snapshot revision41.
4. Build immutable cache envelope with captured generation.
5. Publish through one atomic compare-and-set script.
~~~

Nếu generation/floor không đọc được do Redis unavailable, loader không được giả định token bằng 0 rồi ghi tự do. Tùy endpoint, bypass cache và trả source result theo consistency contract, hoặc safe error; không publish nếu không có fencing guarantee cần thiết.

### 6.3. Atomic publish Lua minh họa

Script sau kiểm tra generation, revision floor và TTL còn lại trong **một Redis operation**:

~~~lua
-- KEYS[1] = data key
-- KEYS[2] = generation key
-- KEYS[3] = revision-floor key
-- ARGV[1] = generation captured before source read
-- ARGV[2] = candidate source revision
-- ARGV[3] = remaining TTL in milliseconds
-- ARGV[4] = serialized envelope

local generation_raw = redis.call('GET', KEYS[2])
local floor_raw = redis.call('GET', KEYS[3])
if not generation_raw or not floor_raw then
    return -3 -- metadata missing/untrusted: fail closed
end

local current_generation = tonumber(generation_raw)
local revision_floor = tonumber(floor_raw)
local captured_generation = tonumber(ARGV[1])
local candidate_revision = tonumber(ARGV[2])
local ttl_ms = tonumber(ARGV[3])

if current_generation ~= captured_generation then
    return 0
end

if candidate_revision < revision_floor then
    return -1
end

if ttl_ms <= 0 then
    return -2
end

redis.call('SET', KEYS[1], ARGV[4], 'PX', ttl_ms)
return 1
~~~

Kết quả:

| Return | Ý nghĩa | Ứng dụng xử lý |
| ---: | --- | --- |
| `1` | Publish được chấp nhận | Có thể trả candidate nếu request consistency cũng đạt |
| `0` | Generation đã đổi | Stale loader bị fence; revalidate/retry có giới hạn |
| `-1` | Source revision thấp hơn floor | Đọc source nhất quán hơn, không publish |
| `-2` | Freshness TTL đã hết | Không publish như fresh |
| `-3` | Fencing metadata missing/untrusted | Fail closed, reconcile hoặc rotate namespace |

Đây là **script minh họa**, cần kiểm Redis version, numeric range của revision, serializer, script deployment và cluster key-slot. Nếu revision lớn hơn miền integer chính xác mà Lua `tonumber` biểu diễn, hãy dùng encoding/compare an toàn khác (ví dụ fixed-width decimal strings hoặc token phù hợp) thay vì mất độ chính xác. Không coi code rút gọn là production-ready chỉ bằng cách copy.

### 6.4. Atomic invalidation: nâng floor và xóa data

Invalidation cũng phải atomic đối với publish. Mẫu logic:

~~~lua
-- KEYS[1] = data key
-- KEYS[2] = generation key
-- KEYS[3] = revision-floor key
-- ARGV[1] = committed source revision

local event_revision = tonumber(ARGV[1])
local floor_raw = redis.call('GET', KEYS[3])
local generation_raw = redis.call('GET', KEYS[2])

if not floor_raw or not generation_raw then
    return -3 -- do not guess a new generation from a possibly old event
end

local current_floor = tonumber(floor_raw)

if event_revision > current_floor then
    redis.call('SET', KEYS[3], ARGV[1])
    redis.call('INCR', KEYS[2])
    redis.call('DEL', KEYS[1])
    return 1
end

return 0
~~~

Event cũ hoặc duplicate không làm floor lùi. Khi event revision 44 đã áp dụng, event revision 43 tới muộn sẽ không hạ floor. Nếu event revision 44 được xử lý lặp lại, script trên không bump generation lần nữa.

Script vẫn là ví dụ tối giản. Cần định nghĩa revision có thể vượt miền integer chính xác của Lua hay không, floor/generation giữ bao lâu, tombstone khi entity bị xóa, event schema và Redis failover/replay có thể làm mất metadata nào.

### 6.5. Hai scripts phải dùng cùng keys và hash slot

Redis Cluster yêu cầu các keys trong một Lua script multi-key thuộc cùng hash slot. Data, generation và revision-floor ở ví dụ cùng hash tag. Nếu invalidation cần xóa nhiều query-page keys thuộc các slots khác, không thể giả định một script duy nhất atomic trên toàn keyspace; cần dependency fanout/batch có bounded work và version barrier cho từng region.

### 6.6. Không chỉ kiểm generation ở writer

Mọi code path có thể ghi cache phải dùng cùng guard:

- Cache-aside read-through loader.
- Background refresh/refresh-ahead.
- Read repair từ legacy cache.
- Scheduled prewarm.
- Retry sau timeout.
- Event consumer rebuild.
- Dual-write hoặc migration worker.

Một writer không đi qua guard là lỗ hổng đủ để tái tạo stale-fill.

### 6.7. L2 read cũng cần kiểm tra data với generation/floor

Nếu reader gọi `GET data`, sau đó mới `GET generation` và `GET revision-floor`, invalidation có thể xen giữa các lệnh. Một read atomic nên lấy **data envelope + current generation + floor trong cùng Redis script/operation**, rồi chỉ trả value nếu:

~~~text
storedGeneration == currentGeneration
AND storedSourceRevision >= revisionFloor
AND storedFreshUntil > now
~~~

Có thể dùng Redis Hash lưu payload, generation và revision trong cùng data key, hoặc một Lua script đọc serialized envelope cùng metadata. Nếu dùng JSON/cjson hoặc numeric conversion trong Lua, phải xử lý precision/version như phần publish script. Redis TTL chỉ là giới hạn storage; application vẫn kiểm absolute `freshUntil`.

Nếu L2 read script trả valid hit, invalidation có thể xảy ra ngay sau khi script kết thúc. Request đó được xem là đã đọc trước invalidation theo linearization point của script; consistency contract và `minimumRevision` quyết định liệu response có được phép tới caller hay không.

## 7. Giới hạn của outbox: DB đã commit nhưng invalidation chưa tới

Fencing generation giải quyết race **sau khi invalidation đã được áp dụng**. Nhưng transactional outbox thường được relay bất đồng bộ. Có một cửa sổ khác:

~~~text
T0 Loader A captures generation7/floor41.
T1 Writer commits DB revision42 + outbox event.
T2 Pod B reads L1/L2 before event consumer applies.
T3 Loader A reads a lagging replica and gets revision41.
T4 Event relay is delayed; Redis floor remains41.
T5 Loader A publishes revision41 with generation7.
T6 Event revision42 finally arrives and invalidates it.
~~~

Nếu event chưa đến, Redis chưa biết floor phải là 42. Script atomic không thể kiểm một revision mà nó chưa được thông báo. **Không tuyên bố outbox + Redis Lua bảo đảm read-after-write tức thời**.

### 7.1. Chọn consistency contract rõ ràng

| Use case | Contract phù hợp | Cách đọc |
| --- | --- | --- |
| Public catalog với bounded staleness | Eventual consistency trong freshness budget được duyệt | Cache hit hợp scope, age trong deadline; event lag được đo |
| User vừa đổi profile và cần thấy ngay | Read-your-writes | Writer trả revision token; subsequent read yêu cầu revision tối thiểu |
| Checkout/stock/permission/authorization | Strong/current source decision theo nghiệp vụ | Đọc source/transaction authority; cache chỉ hỗ trợ phần không quyết định |
| Search index có lag | Bounded index consistency | So index generation/revision floor, retry/rebuild khi lag |

### 7.2. Revision token cho read-your-writes

Sau commit, writer có thể trả:

~~~json
{
  "productId": "P123",
  "committedRevision": 42
}
~~~

Caller hoặc request context tiếp theo mang `minimumRevision=42`. Reader chỉ chấp nhận cache/source snapshot có `sourceRevision >= 42`; nếu replica hoặc cache thấp hơn, đọc primary/consistent path hoặc chờ trong bounded deadline rồi trả safe error theo API contract.

Token phải được gắn với đúng aggregate/tenant và không thể bị client sửa để truy cập dữ liệu khác. Đây là consistency token, không phải quyền truy cập.

### 7.3. Synchronous invalidation sau commit có ích nhưng chưa phải transaction chung

Writer có thể sau DB commit cố cập nhật revision floor/generation Redis trước khi trả response, trong khi outbox vẫn bảo đảm retry/replay nếu process crash. Điều này **thu hẹp** propagation gap nhưng vẫn có khoảng giữa DB commit và Redis update; process có thể crash ngay trong khoảng đó. Nếu contract không chấp nhận gap, cần source revision check/read barrier hoặc kiến trúc consistency mạnh hơn, không chỉ thêm một Redis call.

### 7.4. Source replica lag

Nếu floor đã là 42 nhưng read replica trả revision41:

1. Không publish revision41.
2. Ghi metric `source_revision_below_floor`.
3. Retry có giới hạn sang primary/consistent read nếu endpoint cho phép.
4. Nếu không thể đạt required revision trong deadline, trả trạng thái an toàn theo API contract.

Không lặp retry vô hạn trên replica lag; nó vừa không làm replica bắt kịp nhanh hơn, vừa khuếch đại tải.

## 8. Caffeine L1 trên nhiều pods: invalidation phải đến từng local cache

Guard Redis L2 ngăn stale data được publish vào shared Redis sau generation bump. Nhưng mỗi pod còn Caffeine L1. Một pod không nhận event có thể tiếp tục serve entry local cũ dù Redis đã sạch.

### 8.1. Topology fanout

~~~mermaid
flowchart TD
    OUT["Outbox relay"] --> BUS["Event bus"]
    BUS --> A["Pod A consumer"]
    BUS --> B["Pod B consumer"]
    BUS --> C["Pod C consumer"]
    A --> A1["Bump local floor/gen; evict L1"]
    B --> B1["Bump local floor/gen; evict L1"]
    C --> C1["Bump local floor/gen; evict L1"]
~~~

Nếu mọi pod phải nhận cùng event:

- Redis Pub/Sub có thể broadcast tới subscribers đang online nhưng không lưu event cho subscriber offline.
- Một Redis Streams consumer group chung phân phối messages giữa consumers; nó **không tự broadcast cùng event tới mọi pod**.
- Có thể dùng per-pod consumer group/offset, một broadcast topic có durable subscription, hoặc cơ chế version validation/reconciliation khác.

Chọn topology theo số pods, event rate, retention và recovery. Không mặc định “consumer group = fanout”.

### 8.2. Pod offline hoặc bỏ lỡ event

Nếu pod B mất kết nối event stream:

1. Đánh dấu local invalidation state là **untrusted/disconnected**.
2. Khi reconnect, replay events từ offset bền vững nếu topology hỗ trợ.
3. Nếu không chứng minh đã bắt kịp, clear hoặc mark L1 region untrusted trước khi nhận traffic.
4. Chỉ bật lại local hits sau khi replay/reconcile hoặc so generation/version theo consistency contract.

Một local cache vẫn hit 99% trong thời gian listener chết không phải tín hiệu khỏe; nó có thể đang giữ data stale.

### 8.3. L1 hit validation trade-off

| Cách | Ưu điểm | Chi phí/giới hạn |
| --- | --- | --- |
| Mỗi L1 hit đọc shared generation | Có thể thấy floor mới nhanh hơn | Thêm network round trip, giảm lợi ích L1 |
| Broadcast + local generation, clear on gap | L1 nhanh khi event healthy | Cần durable fanout/replay và gap detection |
| L1 TTL rất ngắn | Giới hạn thời gian giữ | Không bảo đảm read-after-write; tăng L2 QPS |

Với eventual consistency, broadcast/replay + short bounded freshness có thể phù hợp. Với strict path, dùng source/version barrier; không giả định TTL vài giây tạo ra strong consistency.

### 8.4. L1 publish cũng phải dùng generation

Luồng đúng:

~~~text
L1 miss
  -> capture local generation
  -> Redis L2 read / source load
  -> validate schema/scope/freshUntil/revision
  -> local atomic publish only if generation unchanged
~~~

Không chỉ guard Redis `SET`; nếu L1 copy được tạo từ một `CacheSnapshot` đã cũ sau event, Caffeine vẫn có thể tái nhiễm stale data.

## 9. Generation/floor metadata: retention, ABA và failover

Generation key không thể biến mất tùy ý khi còn loader cũ. Nếu key bị expire/evict rồi tạo lại từ 0, một loader mang token 0 từ thời điểm trước có thể trông như hợp lệ lần nữa. Đây là dạng **ABA problem**.

### 9.1. Ví dụ metadata mất gây ABA

~~~text
T0 generation key absent -> loader A captures default 0.
T1 writer commits revision42; invalidation sets gen=1, floor=42.
T2 Redis evicts/loses generation and floor metadata.
T3 keys are recreated with default generation=0/floor=0.
T4 loader A resumes with token0, source revision41.
T5 compare sees generation0 and floor0 -> incorrectly accepts.
~~~

Đây là lý do không nên dùng default generation `0` một cách vô điều kiện sau khi metadata có thể đã bị mất.

### 9.2. Retention phải vượt thời gian loader còn sống

Một chiến lược retention phải tính:

~~~text
metadata retention >=
    maximum in-flight loader duration
  + maximum cache freshness/retention window
  + event replay/reconciliation window
  + safety margin for failover/clock/operations
~~~

Điều kiện này chỉ có ý nghĩa nếu **loader có hard deadline/cancellation**. Nếu background refresh hoặc async task có thể chạy vô hạn, không có TTL hữu hạn nào bảo đảm token cũ không sống lâu hơn tombstone.

### 9.3. Không giải quyết retention bằng một map vô hạn

Giữ generation/floor vĩnh viễn cho mọi ID có thể tạo một keyspace metadata vô hạn, lặp lại đúng lỗi capacity của module. Có thể cân nhắc:

- Source revision/epoch bền vững trong source of truth làm authority.
- Tombstone retention bounded theo hard max loader duration + replay window.
- Một generation registry riêng có quota/cleanup và reconciliation.
- Epoch/namespace rotation toàn vùng khi cần, có migration và cold-start budget.
- Từ chối publish nếu metadata missing/untrusted thay vì tự mặc định token 0.

Thiết kế cần cân bằng **fencing correctness và bounded metadata storage**; không có cách miễn phí.

### 9.4. Redis maxmemory eviction không được âm thầm xóa fencing metadata

Nếu data và generation/floor cùng nằm trong Redis `allkeys-*`, metadata có thể bị evict. Nếu metadata mất, stale-fill protection có thể mất hiệu lực. Các lựa chọn:

1. Tách fencing metadata sang store/pool có eviction semantics phù hợp và đủ durable.
2. Đặt key metadata với retention/policy được kiểm soát và alert khi thiếu.
3. Khi phát hiện metadata missing sau khi đã từng có state, **fail closed**: mark cache identity untrusted, source revalidate và tạo generation epoch mới an toàn.
4. Có thể bỏ cache cho một thời gian ngắn nếu không thể chứng minh token.

Không coi Redis GET trả nil là generation 0 an toàn nếu không biết key chưa từng được tạo hay đã bị evict.

### 9.5. Failover và async replication

Redis primary có thể đã nhận generation/floor mới nhưng replica failover chưa có đầy đủ writes. Sau failover, generation/floor có thể lùi. Nếu correctness phụ thuộc strict monotonic revision, Redis-only metadata không phải authority cuối cùng; cần source revision floor/consistency token hoặc reconciliation từ outbox/source. Khi phát hiện failover/offset regression, mark affected cache regions untrusted trước khi tiếp tục serve L1/L2 theo policy.

### 9.6. Khởi tạo metadata và phục hồi khi bị mất

`GET generation = nil` không cho biết key này chưa từng được sử dụng hay metadata cũ đã bị eviction. Vì vậy:

1. `capture` không được trả token mặc định `0` khi metadata missing; trả trạng thái `untrusted`.
2. Publish script trả `-3` nếu generation hoặc revision floor thiếu.
3. Invalidation script cũng trả `-3` nếu metadata không đầy đủ; không tự dùng event đang đến làm floor mới vì event có thể là duplicate/out-of-order.
4. Recovery đọc **revision hiện tại từ authoritative source** hoặc durable fencing registry, xác minh event/consumer progress, rồi tạo epoch/namespace mới.
5. Nếu không thể chứng minh epoch mới khác mọi token còn in-flight, disable cache path/rotate namespace và drain/cancel loaders cũ trước khi bật lại.

Một key mới thật sự có thể được bootstrap từ primary source trong một thao tác initialize-and-publish có guard. Nhưng khi không có durable marker phân biệt “new key” với “metadata bị mất”, không được tự suy ra rằng đây là lần đầu. Việc rotate namespace (ví dụ v4→v5) cô lập các loader cũ vẫn ghi vào v4; new readers chỉ dùng v5 sau khi source state đã được xác minh.

**Nguyên tắc:** metadata mất là một trạng thái correctness/dependency, không phải cache miss thông thường. Fail closed có thể giảm hit rate tạm thời nhưng ngăn stale loader được chấp nhận bằng token bị tái sử dụng.

## 10. Test lại stale-fill sau khi thêm fencing

Một test regression tốt phải dùng cùng timeline với test ngây thơ. Khác biệt duy nhất là loader phải publish qua guard.

### 10.1. JUnit test: loader cũ bị từ chối

~~~java
import static org.junit.jupiter.api.Assertions.*;
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import org.junit.jupiter.api.Test;

class FencedStaleFillTest {
    @Test
    void oldLoaderCannotRepublishAfterInvalidation() throws Exception {
        Cache<String, CacheSnapshot> raw = Caffeine.newBuilder()
            .maximumSize(100)
            .build();
        Clock clock = Clock.fixed(
            Instant.parse("2026-12-05T03:00:00Z"), ZoneOffset.UTC
        );
        LocalFencedCache fenced = new LocalFencedCache(raw, clock);
        CountDownLatch sourceRead = new CountDownLatch(1);
        CountDownLatch allowPublish = new CountDownLatch(1);
        ExecutorService pool = Executors.newSingleThreadExecutor();

        try {
            Future<Boolean> oldLoad = pool.submit(() -> {
                long token = fenced.captureGeneration("P123");
                sourceRead.countDown();
                await(allowPublish);

                ProductCard stale = new ProductCard("P123", 1_250_000, 41);
                CacheSnapshot candidate = new CacheSnapshot(
                    stale, 41, token,
                    Instant.parse("2026-12-05T03:00:20Z")
                );
                return fenced.publish("P123", token, 0, candidate);
            });

            assertTrue(sourceRead.await(2, TimeUnit.SECONDS));
            fenced.invalidate("P123", 42); // writer đã commit revision42
            assertNull(raw.getIfPresent("P123"));

            allowPublish.countDown();
            assertFalse(oldLoad.get(2, TimeUnit.SECONDS));
            assertNull(raw.getIfPresent("P123"));
        } finally {
            allowPublish.countDown();
            pool.shutdownNow();
        }
    }

    private static void await(CountDownLatch latch) {
        try {
            if (!latch.await(2, TimeUnit.SECONDS)) {
                throw new AssertionError("Timed out waiting for test gate");
            }
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            throw new AssertionError(e);
        }
    }
}
~~~

Test này chứng minh **loader đã capture generation trước invalidation** không thể đưa revision41 trở lại local cache sau khi revision floor đã lên 42. Nó không chứng minh Redis L2, event fanout hoặc failover đã đúng; những phần đó cần integration tests riêng.

### 10.2. Test revision floor ngay cả khi generation token chưa đổi

Một test bổ sung đặt candidate revision41 trong khi current floor đã là42. Kết quả phải reject dù generation token trùng. Điều này bảo vệ trường hợp loader đọc replica lag hoặc một writer path không capture token đúng thời điểm.

### 10.3. Test deadline đã hết

Dùng `Clock.fixed` hoặc fake clock để tạo candidate có `freshUntil <= now`; publish phải bị từ chối. Không dùng wall-clock sleep để làm test TTL/flakiness.

### 10.4. Test invalidation và publish đồng thời

Chạy nhiều iterations với barrier để hai thao tác tranh cùng key; sau khi cả hai futures hoàn tất, assert:

- Cache không chứa generation trước.
- Source revision trong cache không thấp hơn floor.
- Nếu publish linearize trước invalidation, invalidation xóa nó.
- Nếu invalidation linearize trước publish, publish bị reject.

Test không được phụ thuộc vào thứ tự scheduler; chỉ cần assert invariant sau khi cả hai futures hoàn tất.

## 11. Outbox event: duplicate, out-of-order và idempotent invalidation

Event broker có thể redeliver, retry hoặc giao event trễ. Invalidation handler phải **idempotent** và không để revision floor lùi.

### 11.1. Out-of-order event

Giả sử event revision44 tới trước revision43:

~~~text
Event rev44:
    floor = max(currentFloor, 44) = 44
    bump generation
    invalidate data

Event rev43 arrives later:
    max(44, 43) = 44
    do not lower floor
    do not restore older state
~~~

Không dùng thứ tự nhận event làm thứ tự nguồn. So sánh `sourceRevision`/aggregate sequence; nếu event có revisions không liên tục, có thể cần gap detection/replay thay vì giả định chỉ cần max.

### 11.2. Duplicate event

Nếu event revision44 được xử lý hai lần, floor không được lùi hoặc generation tăng vô hạn do mỗi retry. Có thể dùng event ID dedupe hoặc logic so sánh revision; script mẫu chỉ bump khi revision lớn hơn floor hiện tại.

### 11.3. Event thiếu revision hoặc sai aggregate identity

Không thể fence stale-fill đáng tin cậy nếu event không xác định được aggregate/revision. Hãy reject/quarantine event không hợp lệ, tăng metric và alert consumer; đừng đặt floor về 0 hoặc xóa nhầm cache key của tenant khác.

### 11.4. Xóa entity cần tombstone revision

Khi product bị delete, một event tombstone cần mang revision/epoch mới. Nếu chỉ xóa row và không có revision tombstone, loader cũ có thể tái tạo entity trước khi cache negative result được nạp. Giữ deletion marker đủ lâu để các loaders/events cũ không thể resurrect value; negative cache phải được gắn scope và source revision.

### 11.5. Idempotency không thay event completeness

Outbox đảm bảo event được lưu cùng DB transaction và relay có thể retry, nhưng không tự bảo đảm consumer nào cũng nhận đúng một lần hoặc mọi derived query key được tìm thấy. Cần consumer lag, replay, reconciliation và dependency mapping riêng.

## 12. Invalidation theo dependency: entity key không phải toàn bộ cache

Một `ProductChanged` event có thể ảnh hưởng nhiều representations. Nếu chỉ xóa `product:P123`, các query pages, negative lookups, category counts hoặc recommendation snapshots có thể giữ dữ liệu sai.

### 12.1. Bản đồ dependency minh họa

| Thay đổi source | Cache regions bị ảnh hưởng | Vì sao |
| --- | --- | --- |
| Product name đổi | ProductCard, name-sorted QueryPage, category projection | Field hiển thị và thứ tự trang đổi |
| Price đổi | ProductCard theo tier/currency, price-filtered/sorted pages | Product có thể vào/ra top-N |
| Product bị ẩn | ProductCard visibility, search/category pages, negative/visibility results | Không được tiếp tục serve item |
| Product mới được tạo | Negative NotFound, empty search/category pages, counts | Kết quả trước đây rỗng có thể thay đổi |
| Quyền tenant thay đổi | Private projections/entitlements theo scope | Không được giữ cached allow hoặc dữ liệu private |
| Category membership đổi | Category pages, counts, navigation tree | Entity có thể chuyển giữa các query sets |

### 12.2. Vì sao xóa entity key không sửa query page?

Giả sử cached top-20 page đang chứa `P101..P120`. Product `P999` trước đó nằm ngoài top-20. Khi giá P999 giảm và trở thành rẻ nhất, query result đúng phải có P999 và một product cũ bị đẩy ra. Xóa `ProductCard:P999` không ảnh hưởng cached ID list `P101..P120`; page vẫn sai.

Các lựa chọn:

- Dùng query-generation/version theo filter/sort domain và tăng generation khi event ảnh hưởng predicate.
- Có dependency index đủ để invalidate query families, kèm giới hạn cardinality và chi phí duy trì.
- Dùng TTL ngắn như một phần bounded-staleness contract, đồng thời có synthetic probes.
- Bypass cache với query không thể invalidation đáng tin cậy.

Không tạo một global generation cho mọi query nếu một product update sẽ làm toàn bộ search cache lạnh và source quá tải.

### 12.3. Aggregate revision và projection generation

Một `sourceRevision` của product có thể fence entity snapshot, nhưng query page phụ thuộc nhiều products/index generation. Có thể cần entity revision, category/price-index generation, search index watermark và projection schema version riêng. Không so revision của hai aggregate khác nhau như cùng sequence nếu nguồn không định nghĩa thứ tự chung.

### 12.4. Invalidation handler theo thứ tự có thể retry

~~~text
consume ProductChanged(event):
    validate event schema and aggregate identity
    update Redis entity revision floor + generation atomically
    delete/revalidate entity L2 key
    publish/broadcast local invalidation event to all pods
    update bounded query dependency generations
    record event applied offset/revision and lag
    acknowledge event only after durable steps complete
~~~

Các bước Redis, broker broadcast và local L1 không tạo một transaction phân tán chung. Handler cần idempotency/retry, trạng thái untrusted khi partial failure và reconciliation khi pod/event consumer offline. Không ack event trước khi phần state cần thiết đã được ghi bền vững theo contract.

### 12.5. Thay đổi quyền và visibility phải fail closed

Nếu event là `ProductHidden` hoặc `RoleRevoked`, stale grace không tự động được phép. Một response cached trước đó có thể không còn quyền hiển thị. Với authorization, kiểm tra quyền tại boundary hoặc đọc source authority; cache scope fingerprint là một lớp chống reuse nhầm, **không thay thế authorization**.

## 13. Spring service orchestration: đọc, load, publish và invalidate

`@Cacheable` đơn lẻ không đủ để thực hiện fencing. Với race cần guard, service phải có đường đọc/ghi tường minh hoặc custom cache adapter bảo đảm mọi publish đi qua compare-and-set.

### 13.1. Pseudocode của đường đọc

~~~java
ProductCard read(ProductKey key, long minimumRevision) {
    ProductCard l1 = localCache.getIfValid(key, minimumRevision);
    if (l1 != null) return l1;

    CacheToken token = redisFence.capture(key);
    if (!token.isTrusted()) {
        return sourcePolicy.readWithoutCache(key, minimumRevision);
    }

    CacheRead<ProductCard> l2 = redisCache.get(key);
    if (l2.isValidHit(token.revisionFloor(), minimumRevision)) {
        localCache.publishIfCurrent(key, token, l2.value());
        return l2.value();
    }
    if (l2.isUnavailable()) {
        return sourcePolicy.onRedisUnavailable(key, minimumRevision);
    }

    ProductSnapshot source = repository.readConsistent(key, minimumRevision);
    if (source.revision() < Math.max(token.revisionFloor(), minimumRevision)) {
        return sourcePolicy.onReplicaBehind(key);
    }

    CacheEnvelope<ProductCard> candidate =
        projector.toEnvelope(source, token.generation());
    PublishResult result = redisFence.publishIfCurrent(key, token, candidate);
    if (result.accepted()) {
        localCache.publishIfCurrent(key, token, candidate);
        return candidate.payload();
    }

    return sourcePolicy.onPublishRejected(key, minimumRevision);
}
~~~

Các types/methods là **pseudocode**, không phải một class copy-and-run. Điều cần giữ là thứ tự:

1. L1 hit phải qua freshness/scope/revision policy.
2. Capture fencing token trước source read.
3. Phân biệt L2 MISS với UNAVAILABLE/INCOMPATIBLE.
4. Source result phải đạt revision floor/required revision.
5. L2 publish atomic compare-and-set.
6. L1 publish cũng kiểm token; event có thể tới giữa L2 và L1 writes.
7. Nếu publish bị reject, không tự trả stale value như thể nó đã hợp lệ.

### 13.2. Vì sao không dùng `@Cacheable` cho toàn bộ method?

`@Cacheable` thường kiểm tra cache và trả hit trước khi method body chạy. Nếu fencing token, source revision hoặc authorization chỉ được kiểm trong method body, hit có thể bypass các checks đó. Có thể dùng Spring Cache cho regions đơn giản, nhưng với đường cần fencing, hãy đặt validation ở cache adapter/service boundary được gọi **trước khi serve**.

### 13.3. Invalidation path của writer

~~~text
DB transaction:
    update product to revision42
    insert outbox ProductChanged(revision42)
COMMIT

Outbox consumer:
    apply Redis floor/generation script
    invalidate local L1 on every pod
    invalidate dependent query generations
    persist/reconcile consumer progress
~~~

Nếu product update phải có read-your-writes tức thời, response của writer cần cung cấp committed revision và reader áp `minimumRevision`; không chỉ chờ asynchronous event.

### 13.4. Cache write lỗi không được biến thành source transaction lỗi

Nếu DB commit revision42 thành công nhưng Redis invalidation tạm lỗi, outbox phải retry. API write response có thể phụ thuộc consistency contract:

- Với eventual public catalog, có thể trả committed response nhưng event lag/temporary stale window phải được bounded và quan sát.
- Với read-your-writes, trả revision token và buộc lần đọc kế tiếp đạt token.
- Với security/authorization, có thể cần đồng bộ revoke barrier/fail closed trước khi tuyên bố thao tác hoàn tất.

Không rollback DB bằng cách giả định Redis `DEL`/Lua và PostgreSQL commit là một atomic transaction; cũng không báo write thất bại rồi client retry mutation mà không có idempotency key.

## 14. Source loader concurrency, single-flight và retry khi publish bị fence

Khi loader stale bị reject, nhiều request có thể đồng loạt retry. Nếu mỗi lần invalidation đều tạo một đợt reload, stale-fill đã được chặn nhưng source có thể bị **retry storm**.

### 14.1. Quy tắc retry

- Retry có giới hạn và deadline end-to-end.
- Source read phải đạt revision floor; dùng primary/consistent read nếu policy cho phép.
- Coalesce same-key reloads trong mỗi pod.
- Dùng global source concurrency budget khi nhiều pods cùng miss.
- Không retry liên tục nếu event generation thay đổi liên tiếp; có thể trả safe error/busy response.
- Không ghi candidate cũ vào cache để “giảm số retry”.

### 14.2. Single-flight local không phải global lock

Caffeine `LoadingCache.get(key)` hoặc cơ chế coalescing local có thể gộp nhiều calls cùng key trong một JVM. 8 pods vẫn có thể cùng thực hiện một source load. Nếu cần global coordination, phải thiết kế lease/fencing/timeout và crash recovery; **không dùng một Redis lock không có fencing token** rồi tin rằng holder cũ không thể publish sau khi lease hết hạn.

### 14.3. Lease lock cần fencing token, không chỉ lock key

Một distributed lock TTL hết hạn trong khi holder A vẫn đang query DB; holder B lấy lock mới, đọc revision42 và publish; sau đó A tỉnh dậy và publish revision41. Lock TTL một mình không ngăn A ghi trễ. Fencing token tăng đơn điệu và được kiểm ở publish point mới bảo vệ được.

### 14.4. Bulkhead và backpressure

Đặt giới hạn:

~~~text
max in-flight source loads per pod
max global source loads for cache region
max waiters per single-flight key
max loader duration/deadline
max retry attempts and retry budget
max prewarm/invalidation rebuild rate
~~~

Giới hạn là theo region/source capacity; không dùng một queue vô hạn để biến overload thành latency hàng phút. Khi vượt budget, shed load hoặc trả safe error theo API contract.

### 14.5. Jitter không thay fencing

TTL jitter có thể giảm nhiều keys hết hạn cùng lúc, nhưng một loader đã bắt đầu trước invalidation vẫn có thể ghi stale sau khi event đến. Jitter giải quyết synchronized expiration, generation/revision guard giải quyết stale publish. Cần cả hai khi workload yêu cầu.

## 15. Observability: chứng minh stale-fill đã bị chặn

Một dashboard chỉ có Redis hit ratio không thể cho biết loader stale có publish sau invalidation hay không. Cần instrument **quyết định publish, revision guard, event propagation, local L1 health và source retries**.

### 15.1. Metric contract đề xuất

Các metric sau là **custom application metrics** cần được instrument; không tự xuất hiện chỉ vì bật Actuator/Micrometer:

~~~text
cache_publish_total{region,tier,outcome}
cache_stale_publish_rejected_total{region,tier,cause}
cache_revision_below_floor_total{region,tier}
cache_generation_mismatch_total{region,tier}
cache_invalidation_event_total{region,result}
cache_invalidation_lag_seconds_bucket{region,le}
cache_local_consumer_state{region,state}
cache_local_cache_untrusted_total{region,cause}
cache_source_load_total{region,result}
cache_source_load_inflight{region}
cache_source_revision_lag_total{region,source}
cache_fence_metadata_missing_total{region}
cache_fence_metadata_recovered_total{region}
~~~

Quy ước:

- `outcome`: `accepted`, `rejected_generation`, `rejected_revision`, `rejected_expired`, `error`.
- `cause`: enum giới hạn như `generation_changed`, `revision_below_floor`, `deadline_elapsed`, `metadata_missing`.
- `result`: `applied`, `duplicate`, `out_of_order`, `invalid`, `retry`.
- `state`: `healthy`, `disconnected`, `replaying`, `untrusted`.

Không đưa product ID, tenant ID, full cache key, event ID hoặc loader ID làm Prometheus label. Các IDs đó có thể dùng trong sampled secure traces/logs đã redact; metric labels cần cardinality thấp.

### 15.2. Invalidation lag phải đo từ commit đến apply

`cache_invalidation_lag_seconds` nên phản ánh thời gian từ **source commit/outbox timestamp** tới lúc guard/floor được cập nhật ở nơi cần thiết. Chỉ đo broker publish-to-consume chưa bao gồm relay delay và local L1 fanout. Nếu có 8 pods, có thể cần đo local apply lag hoặc trạng thái consumer theo pod trong telemetry system có cardinality controls.

### 15.3. Loader duration và rejected publish

Một spike `rejected_generation` sau event burst có thể là bằng chứng fencing đang chặn loader cũ; không tự động coi là lỗi. Nhưng nếu tỷ lệ reject tăng liên tục, source load/retry tăng và API p99 xấu, có thể invalidation quá rộng hoặc loader quá chậm.

Đặt cạnh:

- `cache_source_load_inflight`.
- Source loader p95/p99.
- Rejected publish rate.
- `source_revision_below_floor`.
- Redis Lua errors/latency.
- Caffeine local untrusted/disconnected pods.
- API SLO/error-budget burn.

### 15.4. PromQL mẫu

Stale publish bị từ chối theo region:

~~~promql
sum by (region, cause) (
  rate(cache_stale_publish_rejected_total[5m])
)
~~~

Tỷ lệ publish bị từ chối do generation mismatch:

~~~promql
sum by (region) (
  rate(cache_publish_total{outcome="rejected_generation"}[5m])
)
/
sum by (region) (
  rate(cache_publish_total[5m])
)
~~~

p99 invalidation lag từ histogram:

~~~promql
histogram_quantile(
  0.99,
  sum by (le, region) (
    rate(cache_invalidation_lag_seconds_bucket[5m])
  )
)
~~~

Source load attempts/s:

~~~promql
sum by (region) (
  rate(cache_source_load_total[5m])
)
~~~

Đây là truy vấn minh họa theo metric contract trên. Kiểm tra histogram buckets/labels thực tế trước khi tạo alert; không average p99 per-pod.

### 15.5. Alert phân biệt correctness và capacity

| Signal | Hành động |
| --- | --- |
| Confirmed stale serve dưới hard freshness/security contract | Page/contain ngay |
| Scope mismatch hoặc revision regression được serve | Page/contain ngay |
| Invalidation lag vượt approved consistency budget | Hold rollout hoặc page theo endpoint impact |
| Pod local consumer disconnected/untrusted | Ngừng local cache hits hoặc remove pod khỏi traffic |
| Rejected stale publish tăng nhưng API/source vẫn ổn | Informational/diagnostic; kiểm event burst và loader duration |
| Rejected publish + source QPS/p99 tăng | Hold ramp, source protection và điều tra retry amplification |
| Fence metadata missing/evicted | Fail closed cho cache path liên quan, reconcile |
| Redis Lua/script errors tăng | Dependency alert; không bypass guard bằng SET thường |

### 15.6. Trace một loader

Một trace hữu ích có thể ghi:

~~~text
cache.load:
    region=product_card
    tier=l2
    captured_generation=7
    candidate_source_revision=41
    result=rejected_generation
    loader_duration_ms=180
~~~

Không ghi raw key, private payload hoặc tenant identifiers. Trace giải thích **vì sao** loader bị reject; metric đo tần suất trên toàn hệ.

## 16. Bài lab tích hợp: tái hiện, sửa và chứng minh trên L1/L2

Lab nên chạy trong một project Spring Boot test hoặc module sandbox với Redis test instance và PostgreSQL test data. Nếu không có broker thật, có thể dùng in-memory event dispatcher để test ordering, sau đó bổ sung integration test cho durable fanout.

### 16.1. Chuẩn bị fixture

Tạo product `P123` với:

~~~text
revision 41
priceMinor 1250000
freshUntil = T0 + 30 seconds
~~~

Source writer có thao tác:

~~~sql
BEGIN;
UPDATE product
SET price_minor = 1190000,
    revision = 42
WHERE product_id = 'P123';

INSERT INTO outbox(event_type, aggregate_id, aggregate_revision, payload)
VALUES ('ProductChanged', 'P123', 42, :event_payload);
COMMIT;
~~~

SQL chỉ minh họa transactional outbox; schema/index/locking thực tế phụ thuộc database. Cần bảo đảm update và outbox row cùng transaction, không phát event trước commit.

### 16.2. Test 1 — tái hiện bug không fencing

1. Đưa revision41 vào source.
2. Bắt đầu loader A; cho source read trả revision41 rồi pause bằng latch.
3. Commit revision42 và phát event.
4. Invalidation xóa Redis L2 và Caffeine L1.
5. Mở latch để loader A chạy tiếp và SET revision41.
6. Đọc từ pod B; xác nhận cache trả revision41.

**Expected:** test tái hiện lỗi phải đỏ nếu assertion mong cache không có stale value. Ghi lại timeline để người học thấy invalidation đã thành công trước khi stale write xuất hiện.

### 16.3. Test 2 — fencing local L1

1. Tạo Caffeine cache bounded và local generation coordinator.
2. Lặp timeline ở Test 1.
3. Gọi local invalidation với committed revision42 trước khi mở latch.
4. Assert loader A `publish=false`, L1 không có revision41.
5. Đọc lại source revision42, publish hợp lệ qua generation mới.

**Expected:** không thể tái tạo stale entry bằng loader A cũ.

### 16.4. Test 3 — fencing Redis L2 bằng Lua

1. Dùng Redis test instance, tạo data/generation/floor keys cùng hash slot.
2. Loader A capture generation7/floor41.
3. Invalidation script áp revision42, tăng generation và xóa data.
4. Loader A gọi publish script với token7/revision41.
5. Assert return `0` (generation mismatch) hoặc reject tương ứng.
6. Một loader mới capture generation8, đọc revision42 và publish với remaining TTL dương.
7. Assert Redis data envelope có revision42, TTL không vượt `freshUntil`.

Chạy cả trường hợp publish script linearize **trước** invalidation: sau khi invalidation script hoàn tất, data key phải bị xóa.

### 16.5. Test 4 — source replica lag

1. Redis floor đã là42.
2. Source replica fixture trả revision41.
3. Reader phải reject source snapshot, không publish.
4. Primary trả revision42; reader có thể publish nếu token vẫn current.
5. Nếu deadline hết trước khi primary trả, trả safe error theo policy.

### 16.6. Test 5 — duplicate và out-of-order events

Gửi theo thứ tự:

~~~text
ProductChanged rev44
ProductChanged rev44 (duplicate)
ProductChanged rev43 (late)
ProductChanged rev45
~~~

Assert:

- Floor cuối cùng là45, không lùi.
- Duplicate không tạo generation churn vô hạn.
- Event rev43 không làm cache revision44/45 trở thành valid nếu policy yêu cầu floor45.
- Event rev45 invalidates/revalidates đúng entity và dependent projections.

### 16.7. Test 6 — nhiều pods và pod offline

Khởi động 3 local consumers A/B/C:

1. Tất cả cache revision41.
2. Ngắt consumer B.
3. Commit revision42; A/C nhận invalidation và bump local generation.
4. B vẫn offline; kiểm local state của B chuyển `untrusted` hoặc traffic bị chặn.
5. B reconnect và replay/reconcile.
6. Chỉ sau khi bắt kịp, B mới cho phép L1 hits.

Test topology cần phản ánh broker thực tế. Nếu dùng một consumer group chung phân phối event, test sẽ cho thấy một pod có thể không nhận event; không gọi đó là broadcast.

### 16.8. Test 7 — metadata eviction/ABA

1. Loader A capture token0.
2. Invalidation nâng floor42/generation1.
3. Xóa/evict test metadata keys.
4. Mở loader A.
5. Assert hệ nhận ra metadata missing/untrusted và **không** default về token0 rồi publish revision41.

Đây là test quan trọng khi Redis dùng `allkeys-*` hoặc failover có thể làm mất metadata.

### 16.9. Test 8 — cache stampede sau invalidation

Cho 8 pods đồng thời miss một hot key sau event:

- Đo source load attempts, single-flight waiters và global in-flight.
- Assert concurrency không vượt budget.
- Assert mọi candidate publish đều qua generation/revision guard.
- Assert API deadline và safe error policy.

### 16.10. Test 9 — derived query page

Cached top-20 page không chứa P999. Sau khi price P999 giảm:

- Invalidate hoặc bump query generation phù hợp.
- Rebuild page từ source/index.
- Assert P999 xuất hiện đúng vị trí và một item cũ bị loại.
- Không chỉ kiểm entity ProductCard.

### 16.11. Test 10 — read-your-writes

Writer commit revision42 và trả `minimumRevision=42`. Ngay sau đó reader thử lấy cache revision41 trong khi outbox còn lag. Assert reader không trả revision41 cho request đó; nó phải đọc source nhất quán hơn hoặc trả safe error khi deadline hết.

## 17. Tiêu chí PASS cho lab

| Nhóm | Điều kiện PASS |
| --- | --- |
| Reproduction | Test ngây thơ tái hiện stale-fill với latch, không dùng sleep để sắp thứ tự |
| Local fencing | L1 reject loader cũ sau generation bump |
| Distributed fencing | Redis publish/invalidate atomic theo cùng identity/hash slot |
| Revision | Không serve/publish dưới revision floor đã biết |
| Freshness | TTL/L1 copy không vượt source `freshUntil` |
| Event delivery | Duplicate/out-of-order idempotent; pod gap được phát hiện/reconcile |
| Metadata | Missing/evicted/failover state không tự default thành generation an toàn |
| Source safety | Retry/single-flight/bulkhead bounded sau rejection/miss |
| Derived cache | Query membership/order/negative cache được cập nhật đúng |
| Observability | Rejected publish, invalidation lag, consumer state và source load đo được |
| API semantics | Read-your-writes/strong paths đạt required revision; eventual paths nằm trong budget |

**Không đạt** nếu chỉ có Redis key bị xóa tại một thời điểm mà không test loader đang chạy, hoặc nếu stale value không xuất hiện trong test nhưng không chứng minh được mọi writer path đều dùng fencing.

## 18. Runbook: phát hiện và xử lý stale-fill trong môi trường chạy thật

### 18.1. Khi nào mở incident?

Các tín hiệu có thể kích hoạt điều tra:

- Synthetic probe hoặc source-revision check phát hiện cache trả revision thấp hơn floor.
- `cache_stale_publish_rejected_total` tăng đột biến sau event burst.
- Một key được invalidated nhưng xuất hiện lại với source revision cũ.
- L1 local consumer disconnected/untrusted hoặc event offset bị gap.
- Redis failover/eviction làm fencing metadata missing.
- Invalidation lag vượt freshness/consistency budget.
- API p99/source QPS tăng cùng stale publish rejection/retry.

Một rejected publish đơn lẻ **có thể là guard đang hoạt động đúng**. Incident phụ thuộc việc stale value có được serve, consistency contract có bị vượt, metadata có đáng tin và source có bị quá tải không.

### 18.2. Chẩn đoán theo thứ tự

1. **Xác nhận user impact/correctness:** endpoint, tenant/scope, source revision hiện tại và revision được serve.
2. **Xác định cache tier:** Caffeine L1, Redis L2 hay derived query/negative cache.
3. **Dựng timeline:** source commit, outbox insert/publish, consumer apply, loader start/source read, publish attempt, cache read sau đó.
4. **Kiểm token:** captured generation, current generation, revision floor, `freshUntil` và metadata trust state.
5. **Kiểm source:** primary hay replica, replica lag, revision monotonicity và transaction commit.
6. **Kiểm event:** duplicate/out-of-order, consumer lag/gap, pod offline, replay/ack status.
7. **Kiểm source pressure:** retries, single-flight waiters, DB pool pending, source QPS/p99.

Không kết luận “Redis DEL thất bại” chỉ từ việc key xuất hiện lại; cần tìm **writer nào đã publish sau DEL**.

### 18.3. Nếu stale value đã được serve

- Tạm bypass/disable affected cache region theo policy; với security/authorization, fail closed.
- Đọc source authority và xác minh revision/representation đúng.
- Áp revision floor/generation mới và targeted invalidate mọi tiers/derived keys liên quan.
- Đánh dấu local caches không bắt kịp là untrusted; clear/replay trước khi cho phép L1 hits.
- Bảo vệ source bằng bounded concurrency; không purge toàn hệ nếu DB đang sát capacity.
- Ghi lại payload schema, source revision và event IDs trong secure diagnostics đã redact.
- Tạo regression test deterministic từ timeline thực.

### 18.4. Nếu stale publish bị reject liên tục

Kiểm loader duration, query latency, event frequency và invalidation scope. Một source load kéo dài hơn nhiều event có thể liên tục mất generation. Biện pháp:

- Giảm source loader latency hoặc chia query thành bounded work.
- Coalesce/reuse một loader mới sau khi event ổn định.
- Tạm giảm traffic hoặc shed load cho hot key.
- Dùng source read nhất quán hơn nếu replica lag.
- Tránh retry loop không giới hạn.

Không tắt fencing để “khôi phục hit rate”; điều đó làm race quay lại.

### 18.5. Nếu local consumer bị mất kết nối

1. Đánh dấu pod `untrusted` và ngừng serve local cache hits cho region bị ảnh hưởng.
2. Kiểm broker connectivity, offset/consumer group topology và event backlog.
3. Replay events hoặc reconcile với current source revision/generation.
4. Nếu không thể chứng minh bắt kịp, clear L1 và warm lại có giới hạn.
5. Chỉ đưa pod về traffic khi consumer healthy và synthetic probe đạt.

### 18.6. Nếu fencing metadata bị evict hoặc Redis failover

- Không mặc định metadata nil thành generation0.
- Disable cache path/namespace bị ảnh hưởng.
- Đọc source authority hoặc durable registry để xây lại floor.
- Nếu không thể chứng minh epoch mới không trùng token in-flight, rotate namespace và drain/cancel old loaders.
- Khởi động lại consumer/replay outbox từ offset an toàn.
- Warm hot keys theo bounded rate, đo source load và API p99.

### 18.7. Recovery criteria

Chỉ đóng incident khi:

- Không còn stale serve vượt contract trên probes/traffic được kiểm.
- Revision floor/generation metadata được tin cậy hoặc cache region đã chuyển sang namespace mới.
- Tất cả pods có local invalidation state healthy/reconciled.
- Outbox/consumer lag nằm trong budget và không còn gap chưa xử lý.
- Source QPS, in-flight loads, retries và DB pool đã trở lại an toàn.
- L1/L2 cache warm lại có kiểm soát; không có miss storm mới.
- Có regression test và owner cho root cause.

Một cache trống vì đã purge toàn bộ nhưng DB vẫn quá tải **chưa phải phục hồi**.

## 19. Checklist triển khai và các lỗi thường gặp

### 19.1. Checklist trước khi đưa fencing vào production

| Hạng mục | Điều kiện PASS |
| --- | --- |
| Source version | Mỗi thay đổi liên quan cache có source revision/epoch tăng đơn điệu |
| Cache identity | Key bao gồm đầy đủ tenant/locale/currency/tier/visibility dimensions |
| Loader lifecycle | Mọi loader có hard deadline/cancellation |
| Capture | Token được capture trước source read; metadata missing không default an toàn |
| Publish | Mọi writers dùng atomic compare-and-set với generation/revision/freshness |
| Invalidation | Floor/generation update và data delete atomic trong cùng Redis slot |
| L1 | Publish/invalidate dùng cùng per-key synchronization; mọi pods nhận/replay event |
| Outbox | DB mutation + outbox cùng transaction; consumer idempotent/retryable |
| Event ordering | Duplicate/out-of-order không làm floor lùi |
| Derived cache | Query membership/order/count và negative results có dependency invalidation |
| Metadata retention | Floor/generation sống lâu hơn loader/replay window hoặc có durable authority |
| Failover | Metadata regression/missing làm cache untrusted; có reconciliation |
| Freshness | L1/L2 TTL không vượt absolute source deadline |
| Source safety | Single-flight, bulkhead, deadlines và retry budgets được kiểm |
| Observability | Rejected publish, revision lag, event lag, local consumer state, source load |
| Tests | Naive reproduction fail; fenced local/distributed tests pass |
| Runbook | Containment, recovery, owner và rollback rõ |

### 19.2. Các lỗi thiết kế cần tránh

1. **Chỉ DEL cache rồi nghĩ loader đang chạy đã bị hủy.** Loader vẫn có thể ghi sau đó.
2. **Check generation rồi `put` riêng.** Invalidation có thể xen giữa check và write.
3. **Chỉ dùng local `synchronized`.** Không bảo vệ các pods khác.
4. **Dùng Redis lock TTL mà không có fencing token.** Holder cũ có thể tỉnh lại sau lease expiry.
5. **Coi outbox là transaction chung DB–Redis.** Event vẫn có propagation lag.
6. **Default missing generation thành 0.** Có thể tái sử dụng token cũ sau eviction/ABA.
7. **Để Redis `allkeys-*` evict revision floor/generation.** Cache data có thể được bảo vệ còn metadata bảo vệ lại mất.
8. **So source timestamp thay revision không có semantics.** Clock skew và precision có thể làm thứ tự sai.
9. **Cho replica lag publish dưới floor.** Stale data được tái tạo dù invalidation đã đến.
10. **Reset TTL khi copy L2→L1.** Một snapshot cũ được phục vụ lâu hơn.
11. **Chỉ invalidate entity key.** Query page/negative cache vẫn sai.
12. **Dùng một consumer group chung như broadcast.** Không phải mọi pods đều nhận cùng event.
13. **Ack event trước khi local/shared invalidation bền vững.** Consumer có thể mất event sau crash.
14. **Retry loader vô hạn khi generation liên tục đổi.** Tạo source storm.
15. **Trả source snapshot stale cho caller dù publish bị reject.** Cần kiểm request consistency riêng.
16. **Chỉ test happy path.** Race cần latch/barrier tạo đúng thứ tự.
17. **Dùng `Thread.sleep` để sắp concurrency.** Test flaky và khó tái lập.
18. **Không test failover/metadata loss.** Guard có thể hỏng khi Redis state lùi hoặc mất.
19. **Đưa product/tenant IDs vào metric labels.** Cardinality và privacy risk.
20. **Tắt guard khi rejected publish tăng.** Che triệu chứng bằng cách tái mở lỗi correctness.

### 19.3. Câu hỏi tự kiểm tra

1. Mô tả timeline stale-fill với loader A, writer và invalidation consumer.
2. Vì sao test dùng latch đáng tin hơn test dùng `Thread.sleep`?
3. Fencing generation khác source revision floor ở điểm nào?
4. Vì sao check token rồi gọi `cache.put` là chưa atomic?
5. `compute` cần được dùng ở cả publish và invalidate như thế nào để local L1 không bị stale-fill?
6. Vì sao local lock không đủ cho 8 pods?
7. Redis Lua publish cần kiểm tra những điều kiện nào?
8. Vì sao data, generation và revision-floor keys cần cùng Redis Cluster hash slot?
9. Vì sao Lua `tonumber` có thể không an toàn với revision 64-bit lớn?
10. Outbox giải quyết vấn đề nào và không giải quyết vấn đề nào?
11. Làm sao đáp ứng read-your-writes khi event invalidation còn lag?
12. Nếu read replica trả revision dưới floor, reader nên làm gì?
13. Vì sao Redis Pub/Sub không bảo đảm pod offline nhận lại invalidation?
14. Một consumer group chung khác broadcast per-pod như thế nào?
15. ABA xảy ra ra sao khi generation/floor bị eviction rồi tạo lại?
16. Vì sao không thể giữ generation metadata vô hạn mà không xét capacity?
17. Khi nào nên rotate namespace thay vì tự khởi tạo lại metadata bị mất?
18. Vì sao ProductChanged cần invalidate query pages dù entity key đã bị xóa?
19. Single-flight local có bảo vệ database khỏi 8 pods cùng miss không?
20. Một rejected publish tăng có luôn là incident không? Cần nhìn những tín hiệu nào?
21. Những metrics nào chứng minh invalidation lag đã vượt consistency budget?
22. Tại sao source timeout không được biến thành negative cache?
23. Khi stale value đã được serve, containment nào bảo vệ source và correctness?
24. Nêu các điều kiện cần đạt trước khi đóng incident stale-fill.

### 19.4. Kết luận

**Tái hiện rồi xử lý cuộc đua nạp dữ liệu sau vô hiệu hóa** đòi hỏi nhiều hơn một lệnh `DEL`. Loader có thể đã đọc source revision cũ trước khi writer commit, rồi hoàn tất sau khi cache bị xóa và tái tạo dữ liệu sai. Cách sửa là cấp fencing token trước source read, nâng generation/revision floor khi invalidation, và chỉ publish nếu token còn hiện hành, revision đạt floor, scope đúng và source deadline chưa hết.

Trong hệ Caffeine L1 + Redis L2, guard phải bảo vệ **mọi write path và mọi pod**. Redis publish/invalidation cần atomic compare-and-set; local L1 cần per-key synchronization và event fanout/replay. Transactional outbox bảo đảm event được ghi cùng DB commit nhưng vẫn có propagation lag; read-your-writes hoặc strong consistency cần revision token/source barrier riêng. Metadata fencing phải có retention/failover plan, nếu mất thì fail closed hoặc rotate namespace thay vì default generation về 0.

Đối với **DATA_CACHING**, lab đạt khi test latch tái hiện lỗi ở implementation ngây thơ, test fencing chặn được stale-fill ở L1/L2, event duplicate/out-of-order và pod offline được xử lý, source concurrency vẫn trong budget, và dashboard/runbook chứng minh hệ đã phục hồi. **Cache chỉ được coi là đúng khi value được phục vụ phù hợp với source revision, freshness deadline và scope hiện tại — kể cả khi một loader cũ vẫn đang chạy.**
