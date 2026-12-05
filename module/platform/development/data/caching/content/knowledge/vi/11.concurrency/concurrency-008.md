# Ngăn tác vụ nạp cũ ghi kết quả sau khi đã vô hiệu hóa

## 1. Đặt vấn đề: xóa cache thành công nhưng dữ liệu cũ quay lại

Trong chương **Đồng thời** của module **DATA_CACHING**, hiệu năng chỉ có ý nghĩa khi cache vẫn bảo vệ **tính đúng đắn, độ mới và ngân sách dung lượng**. Một vấn đề đồng thời quan trọng là **stale-fill race**: một request đã tải dữ liệu cũ từ nguồn nhưng hoàn tất chậm, rồi ghi dữ liệu cũ vào cache **sau khi một request khác đã cập nhật và vô hiệu hóa cache thành công**.

Giả sử tenant `t17` có sản phẩm `42` với `name = "Bàn phím A"` và `revision = 10`. Một request đọc `R` bắt đầu cache miss, đọc giá trị A từ database. Cùng lúc, request ghi `W` cập nhật tên thành B, commit revision 11 rồi evict cache. Sau đó R mới gọi `cache.put(key, A)`:

~~~text
Thời gian | Reader R                        | Writer W                  | Cache / Database
--------- | ------------------------------- | ------------------------- | -----------------
t1        | cache.get(product42) -> MISS    |                           | Cache trống
t2        | DB.load() -> A, revision 10      |                           | DB rev10
t3        | R tạm dừng                      | UPDATE -> COMMIT B, rev11 | DB rev11
t4        |                                 | cache.evict(product42)    | Cache trống
t5        | cache.put(product42, A rev10)   |                           | Cache lại chứa A!
t6        | Request tiếp theo GET           |                           | HIT A (stale)
~~~

Lệnh evict đã chạy đúng **sau commit**, không bị lỗi, nhưng dữ liệu cũ vẫn được hồi sinh. Trong cache-aside, thao tác `load()` và `put()` là **hai bước riêng biệt**; writer có thể commit và invalidate ở giữa. Đây là lỗi khác với việc event invalidation bị mất hoặc đến trễ.

Bài học tập trung vào cách **ngăn loader bắt đầu trong một thế hệ cache cũ được phép công bố kết quả sau invalidation**, đặc biệt khi dùng **Caffeine L1, Redis L2 và Spring Cache**. Đây cũng là nền tảng để chống cache stampede, xử lý cache phân tán và đo hiệu quả vận hành.

### Mục tiêu sau bài học

- Phân tích được interleaving gây stale-fill và nêu bất biến cần bảo vệ.
- Phân biệt epoch/generation của cache với revision dữ liệu nguồn.
- Hiểu và triển khai *guarded put* — chỉ ghi nếu trạng thái invalidation không đổi.
- Giải thích vì sao kiểm tra rồi ghi phải **nguyên tử** trong phạm vi chia sẻ, và khi nào dùng lock local, CAS hoặc Redis Lua.
- Xử lý sự kiện trễ, Redis timeout, read replica lag, L1 stale và rollback.
- Tạo test cố tình chặn loader cũ bằng latch và đo hit rate, p95/p99, DB QPS, số lần guard từ chối.

## 2. Vì sao các biện pháp thường gặp không chặn được stale-fill?

### 2.1. Evict sau commit là cần thiết nhưng chưa đủ

Một writer nên commit DB trước khi xóa cache. Nếu evict **trước commit**, reader miss có thể tải phiên bản cũ khi DB chưa công bố phiên bản mới rồi cache lại. Nhưng ngay cả evict **sau commit**, loader bắt đầu từ trước commit vẫn có thể ghi chậm sau evict.

~~~mermaid
sequenceDiagram
    participant R as Reader R
    participant DB as Database
    participant W as Writer W
    participant C as Cache
    R->>C: get(key) MISS
    R->>DB: SELECT
    DB-->>R: A, rev10
    W->>DB: UPDATE + COMMIT rev11
    W->>C: evict(key)
    C-->>W: OK
    R->>C: put(key, A, rev10)
    Note over C: Giá trị cũ xuất hiện sau evict
~~~

**Bất biến cần thiết:** nếu một lần invalidation xảy ra trong khi loader đang chạy, loader đó **không được put** giá trị đã tải vào **trạng thái cache hiện hành** nếu không chứng minh được nó còn hợp lệ.

### 2.2. Phân biệt các race gần giống nhau

| Lỗi | Kịch bản | Biện pháp chính |
| --- | --- | --- |
| **Stale-fill sau evict** | R đọc rev10, W commit rev11 + evict, R put rev10 | Epoch/generation, guarded put |
| **Write-back sai thứ tự** | Callback put rev12 trước, callback put rev11 sau | Atomic revision compare-and-set |
| **Event invalidation trễ/mất** | DB rev11 nhưng cache vẫn giữ rev10 | Durable event, TTL, revision/reconciliation |
| **Replica lag** | Cache đã sang epoch mới nhưng DB replica trả rev10 | Đọc nguồn đủ mới hoặc kiểm tra requiredRevision |
| **L1 chưa được thông báo** | Redis L2 đã xóa nhưng Caffeine L1 ở JVM B vẫn hit rev10 | Đồng bộ epoch/invalidation L1, TTL có giới hạn |

Giải quyết một lỗi không có nghĩa đã giải quyết mọi lỗi khác.

### 2.3. Các “bản vá” chưa đủ

- **TTL ngắn:** bản cũ có thể được put sau evict và bắt đầu TTL mới. TTL giới hạn tuổi của entry, không phân biệt bản ghi cũ mới.
- **LRU/LFU eviction:** xử lý áp lực dung lượng; không biết revision của dữ liệu nguồn.
- **`SET NX` hoặc put-if-absent:** sau evict, cache trống; loader cũ có thể chính là người ghi đầu tiên.
- **Single-flight / `@Cacheable(sync = true)`:** hạn chế nhiều loader cùng key (tùy provider), không đồng bộ transaction DB với invalidation trên toàn cụm.
- **`synchronized` trong một JVM:** không bảo vệ một writer/loader trên JVM khác cùng dùng Redis.
- **GET epoch rồi SET value bằng hai lệnh độc lập:** invalidation có thể chen vào khoảng trống giữa kiểm tra và ghi.

## 3. Generation/epoch: lưu vết rằng cache đã bị vô hiệu hóa

Ta cấp cho mỗi key logic một số thế hệ `generation` hoặc `epoch`:

~~~text
logicalKey = product:tenant=t17:id=42
epoch(logicalKey) = 18
valueKey = product:tenant=t17:id=42:gen=18
~~~

Khi dữ liệu đổi, writer **tăng epoch sau commit**: 18 → 19. Loader ghi nhớ epoch tại thời điểm bắt đầu. Nó chỉ có thể put nếu epoch hiện tại vẫn bằng epoch cũ.

~~~text
READER:
    e0 = getCurrentEpoch(logicalKey)
    value = cache.get(valueKey(logicalKey, e0))
    if value exists:
        return value

    loaded = trustedSource.load(logicalKey)

    if atomicCheckEpochAndPut(logicalKey, e0, loaded):
        return loaded
    else:
        # Invalidation đã diễn ra khi loader chạy.
        discard loaded and retry with current epoch (bounded retries)
~~~

~~~text
WRITER:
    BEGIN
    change DB and increment dataRevision
    COMMIT SUCCESS
    advanceEpoch(logicalKey)
~~~

Có hai lớp bảo vệ:

1. **Tên key có generation.** Reader đã thấy epoch 19 không đọc entry ở `gen=18` nữa. Loader cũ ghi vào thế hệ cũ, nếu còn xảy ra, sẽ không làm ô nhiễm key thế hệ mới.
2. **Guarded put nguyên tử.** Loader kiểm tra epoch **ngay trong thao tác ghi**; nếu epoch đổi, loader bị từ chối put và tránh tạo bản sao vô ích.

Đây là **logical invalidation**: key generation cũ có thể vẫn ở Redis hoặc RAM cho đến khi TTL, eviction hoặc dọn dẹp loại bỏ chúng. Việc tăng generation không tự giải phóng bộ nhớ.

### Giới hạn bảo đảm

Epoch guard bảo vệ đúng kịch bản loader từ **trước invalidation** không ghi vào generation hiện hành, với điều kiện reader nhìn thấy epoch mới và mọi put đều đi qua guard. Nó **không** loại bỏ khoảng trống từ DB commit đến khi epoch thực sự tăng, không bảo đảm source trả phiên bản mới, và không bắt request đã bắt đầu trước commit tự động đổi kết quả giữa chừng.

Nếu nghiệp vụ cần đọc ngay sau ghi với tính nhất quán mạnh, phải thiết kế đường đọc/transaction riêng thay vì chỉ dựa vào cache-aside + invalidation bất đồng bộ.

## 4. Bảo vệ trong một JVM: lock quanh epoch và thao tác put

Với cache local, có thể dùng lock/monitor để đồng bộ tăng epoch và publish value. Ví dụ Java minh họa nguyên tắc, **không phải cache production**:

~~~java
import java.util.HashMap;
import java.util.Map;
import java.util.function.Function;

public final class LocalGuardedCache<K, V> {
    private final Map<K, V> values = new HashMap<>();
    private final Map<K, Long> epochs = new HashMap<>();

    public V load(K key, Function<K, V> loader) {
        long observedEpoch;

        synchronized (this) {
            V hit = values.get(key);
            if (hit != null) return hit;
            observedEpoch = epochs.getOrDefault(key, 0L);
        }

        // Truy vấn DB không giữ lock để tránh chặn các request khác.
        V loaded = loader.apply(key);

        synchronized (this) {
            long current = epochs.getOrDefault(key, 0L);
            if (observedEpoch != current) {
                return null; // Loader cũ: caller phải retry.
            }
            if (loaded != null) values.put(key, loaded);
            return loaded;
        }
    }

    public synchronized void invalidate(K key) {
        epochs.merge(key, 1L, Long::sum);
        values.remove(key);
    }
}
~~~

Giả định mọi thao tác truy cập `values` và `epochs` đều đi qua các method đồng bộ. `null` dùng để biểu diễn “từ chối put”, nên bài tập này không hỗ trợ value null hợp lệ và cần caller retry có giới hạn. Ở thực tế, nên dùng kiểu kết quả riêng hoặc trạng thái `Rejected` để không lẫn với miss.

**Ưu điểm:** ranh giới nguyên tử dễ đọc, không giữ lock trong lúc query DB. **Hạn chế:** monitor toàn cục gây contention, map metadata có thể lớn dần, không có TTL, stats, giới hạn RAM và không bảo vệ nhiều JVM. Có thể cải tiến bằng lock theo key, nhưng phải quản lý vòng đời lock để không gây rò bộ nhớ.

### Epoch và lỗi ABA

Không được tự ý xóa metadata epoch rồi gán lại `0` trong khi loader cũ còn giữ `observedEpoch=0`. Nó có thể nhìn thấy `0` lần nữa và nhầm tưởng chưa từng có invalidation. Đây là **ABA problem**: giá trị hiện tại bằng giá trị ban đầu nhưng trạng thái đã thay đổi ở giữa.

Một chiến lược phải bảo đảm **epoch không bị tái sử dụng khi còn tác vụ cũ có thể ghi**. Trong một process, có thể duy trì counter tăng đơn điệu cho key còn hoạt động; trong Redis phân tán, cần xét cả persistence, restart, eviction của epoch và quy trình khôi phục.

## 5. Redis: atomically check epoch rồi mới ghi dữ liệu

Trong cụm nhiều instance, lock local không đủ. Redis cho phép gom kiểm tra epoch và thao tác ghi thành **một Lua script**, ví dụ với key có Redis Cluster hash tag:

~~~text
epochKey = product:{t17:42}:epoch
dataKey  = product:{t17:42}:data:g18
~~~

Trong đó `{t17:42}` là hash tag giúp các key cùng hash slot trên Redis Cluster. Khi triển khai, cần chuẩn hóa/encode tenant và ID để không nhầm phạm vi và không cho input tùy ý tạo key nguy hiểm.

### 5.1. Lua guarded put theo generation

~~~lua
-- KEYS[1] = epochKey
-- KEYS[2] = dataKey của expected generation
-- ARGV[1] = expectedEpoch dạng chuỗi, ví dụ "18"
-- ARGV[2] = serializedValue
-- ARGV[3] = ttlMilliseconds > 0

local current = redis.call("GET", KEYS[1])
if not current then
    current = "0"
end

if current ~= ARGV[1] then
    return 0  -- REJECTED: đã invalidated trong lúc nạp.
end

redis.call("PSETEX", KEYS[2], tonumber(ARGV[3]), ARGV[2])
return 1      -- ACCEPTED
~~~

Redis thực thi script nguyên tử đối với các lệnh liên quan, nên `INCR epochKey` không chen vào giữa `GET epoch` và `PSETEX dataKey`. Script chỉ hoạt động như mong đợi khi:

- Mọi loader tuân thủ cùng quy tắc key/generation và guarded put.
- Các key mà script chạm vào được khai báo bằng `KEYS`, có cùng hash slot trên Redis Cluster.
- TTL dương, serializer tương thích, và lỗi thực thi được xử lý rõ ràng.
- Epoch được duy trì tin cậy; **không tự coi Redis timeout là epoch 0**.

Một script này **không tự kiểm tra revision của value**. Nếu hai loader trong cùng generation đọc từ nguồn có độ mới khác nhau, loader rev10 vẫn có thể ghi đè rev11 nếu không thêm revision guard hoặc đảm bảo chỉ đọc nguồn đủ mới.

### 5.2. Đường đọc có bounded retry

Mã giả:

~~~text
load(logicalKey):
    for attempt in 1..3:
        epoch = readEpochOrFail(logicalKey)  # key chưa khởi tạo -> 0 theo chính sách
        dataKey = composeKey(logicalKey, epoch)

        value = cache.get(dataKey)
        if value is valid:
            return value

        loaded = DB_PRIMARY.read(logicalKey)
        accepted = guardedPut(epochKey, dataKey, epoch, loaded, ttl)

        if accepted:
            return loaded

        # Bị từ chối: không dùng loaded như dữ liệu mới.
        # Đọc lại epoch rồi thử lại.

    return DB_PRIMARY.read(logicalKey)   # fallback không ghi cache
~~~

Không retry vô hạn khi writer liên tục cập nhật; retry cũng là nguồn tải mới lên DB. Fallback phải theo **hợp đồng consistency**: đọc primary chỉ là một lựa chọn nếu hệ thống DB cung cấp tính mới cần thiết. Với dữ liệu nhạy về giá, tồn kho hoặc quyền, có thể phải xử lý theo transaction nghiệp vụ thay vì chọn fallback chung.

### 5.3. Ví dụ gọi script từ Spring Boot

Trong Java, một service dựa trên `StringRedisTemplate` có thể thực hiện:

~~~java
public boolean putIfEpochUnchanged(
        String epochKey,
        String valueKey,
        String expectedEpoch,
        String jsonValue,
        long ttlMillis) {

    if (ttlMillis <= 0) {
        throw new IllegalArgumentException("TTL must be positive");
    }

    Long result = redisTemplate.execute(
        guardedPutScript,                    // RedisScript<Long>
        List.of(epochKey, valueKey),
        expectedEpoch, jsonValue, Long.toString(ttlMillis));

    return Long.valueOf(1L).equals(result);
}
~~~

Đây là **đoạn mã minh họa trong một service**: `redisTemplate` và `guardedPutScript` cần được inject, bean script chứa Lua ở trên, các import được lược bỏ. Khi Redis không phản hồi, ứng dụng phải phân biệt exception/timeout với `REJECTED`; **không** âm thầm dùng một mã lỗi làm bằng chứng value mới đã được lưu.

## 6. Revision dữ liệu khác generation cache như thế nào?

| Thuật ngữ | Giải đáp câu hỏi | Phạm vi |
| --- | --- | --- |
| **Data revision**: `rev10`, `rev11` | Snapshot nào đã được DB xác nhận mới hơn? | Theo tài nguyên/aggregate của database |
| **Cache epoch**: `g18`, `g19` | Cache đã trải qua invalidation khi loader chạy chưa? | Theo key hoặc nhóm cache |
| **Schema version**: `v2` | Định dạng key/value đã đổi sau deploy chưa? | Theo hợp đồng cache/schema |

Với reader từ **replica đang lag**, epoch có thể đã là 19 nhưng replica vẫn trả sản phẩm rev10. Guarded put chỉ nhìn epoch sẽ chấp nhận rev10 vào thế hệ mới.

Vì thế, khi cần freshness theo revision, phải kết hợp:

- **Read primary** hoặc nguồn có read consistency phù hợp.
- **Required revision watermark**, chẳng hạn watermark rev11 được giữ tại vị trí đáng tin cậy khi invalidation.
- **Atomic check** rằng `loadedRevision >= requiredRevision` lúc ghi cache, thay vì kiểm tra trước rồi put rời rạc.
- Retry/bypass khi replica chưa bắt kịp watermark.

### 6.1. Đảo thứ tự update: tại sao cần revision guard riêng?

~~~text
W1 commit rev11, callback chậm.
W2 commit rev12, callback ghi C rev12 vào cache.
Callback W1 đến sau, ghi B rev11.
=> Cache bị hạ từ rev12 xuống rev11 nếu put không kiểm soát.
~~~

Nếu handler chỉ **evict**, callback cũ tới muộn thường làm thêm miss nhưng không trực tiếp ghi dữ liệu cũ. Nếu handler **refresh/put**, phải từ chối snapshot rev11 khi state đã ở rev12. Làm `GET` rồi `SET` không nguyên tử trên Redis vẫn có race; sử dụng CAS/Lua hoặc cơ chế version phù hợp ở nơi lưu dữ liệu.

**Lưu ý với nhóm cache:** revision của sản phẩm A không phải revision của cả danh mục chứa A và B. Sự kiện chuyển danh mục 7→9 rồi 9→12 có thể đến sai thứ tự; không bỏ event cũ chỉ bằng revision sản phẩm nếu nó còn phải invalidate **danh mục 7**.

## 7. Vai trò của Spring Cache và Caffeine

### 7.1. `@Cacheable(sync = true)` có tác dụng gì?

Ví dụ:

~~~java
@Service
public class ProductQueryService {
    private final ProductRepository repository;

    public ProductQueryService(ProductRepository repository) {
        this.repository = repository;
    }

    @Cacheable(
        cacheNames = "productSummary",
        key = "#p0 + ':' + #p1",
        sync = true
    )
    public ProductSummary getSummary(String tenantId, long id) {
        return repository.findSummary(tenantId, id);
    }
}
~~~

`sync = true` yêu cầu cache provider hỗ trợ đồng bộ việc nạp cho cùng key, giúp giảm nhiều lượt tải nguồn trùng nhau khi miss. Nó **không đồng nghĩa** với việc có một transaction bao trọn DB update, eviction và loader ở mọi instance.

- Trong JVM, cơ chế nạp nguyên tử của provider có thể giảm cuộc đua giữa các loader với nhau.
- Writer trên JVM khác có thể vừa commit/evict Redis trong khi JVM hiện tại vẫn xử lý loader cũ.
- `sync = true` có ràng buộc với các thuộc tính của `@Cacheable`; không dùng cùng `unless` trên một annotation.
- Nếu freshness yêu cầu ngăn stale-fill, cần kiểm chứng tương tác evict/loader theo **provider cụ thể** hoặc dùng version/epoch guard ở lớp điều phối.

### 7.2. Caffeine không tự phối hợp Redis

Caffeine là cache trong bộ nhớ mỗi JVM; Redis có thể là L2 dùng chung. Đưa `CaffeineCacheManager` và `RedisCacheManager` vào `CompositeCacheManager` không tự tạo read-through L1 → L2 → DB. Một hệ nhiều tầng thực sự cần service/adapter hoặc thư viện điều phối:

~~~text
L1.get -> miss -> L2.get -> miss -> DB.load
populate L2 (guard) -> populate L1 (guard)
~~~

Khi invalidation, mọi tầng cần được xử lý:

~~~text
DB commit rev11 -> nâng epoch hoặc evict L2
                -> phát sự kiện invalidate tới các JVM L1
                -> L1 chuyển epoch / xóa key cũ
~~~

Nếu chỉ Redis đổi generation mà JVM B vẫn lấy Caffeine L1 theo key cũ **không kiểm epoch**, nó vẫn hit bản cũ. Có thể dùng TTL L1 ngắn, broadcast invalidation, revision check, hoặc bỏ L1 với dữ liệu cần độ mới chặt.

Redis Pub/Sub truyền nhanh nhưng không phát lại thông báo cho subscriber offline; dùng durable event, TTL dự phòng hoặc reconciliation nếu nghiệp vụ không chấp nhận mất thông báo.

## 8. Việc tăng epoch phải xảy ra sau commit, nhưng vẫn có khoảng hở

Một writer đúng thứ tự nên:

~~~text
BEGIN TRANSACTION
  UPDATE product SET name=B, revision=11
COMMIT SUCCESS
INCR(epochKey) hoặc gửi invalidation event bền vững
~~~

Nếu tăng epoch trước commit, reader có thể chọn generation mới và nạp DB version cũ khi transaction chưa commit. Nếu transaction rollback thì epoch tăng vô ích, hoặc tác động đến dữ liệu không được công bố.

Với Spring có thể dùng hook:

~~~java
@TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
public void onCommitted(ProductChanged event) {
    // advanceEpoch hoặc evict sau DB commit
}
~~~

Nhưng `AFTER_COMMIT` chỉ giải quyết **thứ tự thực thi khi JVM còn sống**. Nếu process crash ngay sau DB commit và trước khi tăng epoch, cache vẫn có thể dùng thế hệ cũ. Lỗi Redis ở callback cũng không thể rollback DB đã commit.

### 8.1. Transactional outbox và event trễ/mất

Khi cần độ tin cậy qua crash, ghi **sản phẩm và event outbox trong cùng DB transaction**. Relay/CDC đọc event đã commit, publish tới broker bền vững, consumer áp dụng invalidation. Cách này giúp event không biến mất chỉ vì process writer crash sau commit.

Những vấn đề tiếp theo phải xử lý:

1. Outbox relay có thể publish thành công nhưng crash trước checkpoint, khiến event phát lại. **Consumer phải idempotent.**
2. Nếu chỉ `INCR epoch` mỗi lần nhận event, duplicate sẽ tăng nhiều generation và làm cache miss không cần thiết. Dùng event ID gắn với side effect đủ nguyên tử, hoặc revision/generation được cấp bền vững từ nguồn rồi cập nhật theo max.
3. Consumer xử lý thất bại không được ACK như thành công; cần retry/backoff, DLQ có giám sát và đối soát.
4. Event chậm tạo **cửa sổ stale** từ commit đến khi L1/L2 nhận đủ invalidation. TTL giúp giới hạn một số trường hợp, không thay thế consistency khi yêu cầu mạnh.

Một chi tiết tinh vi: nếu Redis mất dữ liệu epoch do restart, persistence hoặc eviction, **không được tái sử dụng generation cũ một cách vô ý**. Metadata epoch phải có chính sách khôi phục tin cậy, namespace mới hoặc gắn với revision nguồn. Đây là một dạng ABA problem trong hệ phân tán.

## 9. Fencing, distributed lock và điều kiện put

Distributed lock có thể giảm số loader cùng nạp một key và giúp chống **cache stampede**, nhưng tự nó chưa đủ bảo vệ stale-fill.

Ví dụ process A giữ lock, bị pause rất lâu; lease hết hạn, process B nhận lock mới và cập nhật value. Khi A tỉnh lại, A vẫn có thể cố ghi value cũ **sau khi mất quyền sở hữu lock**.

Một **fencing token** tăng đơn điệu có thể được nơi nhận ghi dùng để từ chối thao tác cũ. Việc kiểm tra epoch ngay khi put là cơ chế phù hợp với ý tưởng này: loader giữ epoch cũ không thể ghi vào thế hệ mới.

**Phân biệt:**

- **Lock/single-flight:** chủ yếu hạn chế đồng thời và số lượt đọc nguồn.
- **Epoch/fencing/atomic guard:** kiểm soát tính hợp lệ của **thao tác ghi value vào cache**.
- **Data revision:** kiểm soát tính mới của chính snapshot từ nguồn.
- **TTL/eviction:** kiểm soát tuổi và dung lượng entry.

Tránh giữ distributed lock quá lâu trong khi chạy truy vấn DB chậm mà không có timeout, lease renewal và bảo vệ khi lease mất. Chọn độ phức tạp vừa đủ với freshness contract.

## 10. Các tình huống cần tránh khi triển khai

| Cách làm | Hậu quả | Biện pháp |
| --- | --- | --- |
| Chỉ evict sau commit | Loader cũ vẫn có thể put sau evict | Generation + guarded put |
| Kiểm epoch rồi put bằng hai lệnh | Race giữa check và put | Lua/CAS nguyên tử hoặc lock phù hợp |
| `SET NX` để chống stale | Loader cũ có thể thắng khi key đang trống | Revision/epoch guard |
| Chỉ dùng `@Cacheable(sync=true)` | Không xử lý mọi writer và L1/L2 | Guard theo phạm vi thực |
| Đọc từ replica lag sau epoch mới | Snapshot cũ có thể vào generation mới | Source đủ mới/requiredRevision |
| L1 không kiểm epoch mới | Local hit stale dù Redis đã update | Broadcast/TTL/version check |
| Xóa epoch metadata rồi dùng lại 0 | ABA, loader cũ có thể qua guard | Không tái sử dụng epoch |
| Retry liên tục vô hạn | Tăng p99 và DB QPS | Giới hạn retry, fallback có chính sách |
| Event duplicate gọi `INCR` vô điều kiện | Generation tăng thừa, RAM cao | Idempotency và revision nguồn |
| Dùng generation mà không TTL | Old keys tồn tại lâu, lãng phí bộ nhớ | Expiration và cleanup |

Trong Redis Cluster, các key của Lua script phải thuộc cùng hash slot. Với nhiều tenant, không dùng input không kiểm soát để tạo hash tag; tránh làm lộ token, email hoặc thông tin nhạy cảm trong cache key, log và metric.

## 11. Kiểm thử stale-fill bằng điều khiển thứ tự

Đừng chỉ tạo hai thread rồi sleep ngẫu nhiên: scheduler không đảm bảo race sẽ xuất hiện. Một test tốt **ép đúng thứ tự đọc cũ → commit/invalidate → put cũ**.

### 11.1. Timeline kiểm thử

~~~text
Given:
  DB rev10, cache trống, epoch18.
  Reader R1 đọc DB rev10 và dừng trước bước put.

When:
  Writer W1 commit DB rev11.
  Invalidation tăng epoch18 -> epoch19.
  R1 tiếp tục gọi guardedPut(expectedEpoch18).

Then:
  guardedPut trả REJECTED.
  Reader theo epoch19 không thấy rev10.
  Request sau đọc DB đủ mới và chỉ cache rev11.
~~~

Có thể dùng `CountDownLatch` trong test Java:

~~~java
CountDownLatch loadedOld = new CountDownLatch(1);
CountDownLatch allowFinish = new CountDownLatch(1);

ProductView pausedLoad(long id) throws InterruptedException {
    ProductView value = repository.loadFromPrimary(id);
    loadedOld.countDown();

    if (!allowFinish.await(5, TimeUnit.SECONDS)) {
        throw new AssertionError("Loader did not resume");
    }
    return value; // Caller thực hiện guardedPut.
}
~~~

Trong thread điều phối: đợi `loadedOld.await(...)` thành công, commit rev11 và xác nhận epoch đã tăng, rồi mới gọi `allowFinish.countDown()`. Chạy cả bản **không guard** để tái hiện lỗi và bản **có guard** để xác nhận lỗi được chặn.

Với Spring integration test, phải có **commit thật**. Test method `@Transactional` thường tự rollback ở cuối nên listener `@TransactionalEventListener(AFTER_COMMIT)` có thể không chạy. Dùng `TransactionTemplate` hoặc cấu hình test phù hợp.

### 11.2. Ma trận thử nghiệm

| Kịch bản | Hành vi kỳ vọng |
| --- | --- |
| Loader kết thúc trước invalidation | Entry cũ có thể được put trước, nhưng epoch mới không đọc nó |
| Loader kết thúc sau invalidation | Guard từ chối put vào thế hệ hiện hành |
| Hai loader cùng epoch | Không ghi sai revision; tải DB được kiểm soát |
| Writer cập nhật liên tục | Retry có giới hạn, không quay vòng vô hạn |
| Redis timeout lúc guard | Không coi timeout là ghi thành công |
| Epoch metadata biến mất | Không âm thầm dùng lại namespace cũ gây ABA |
| Replica lag sau commit | Không nhận rev thấp hơn requiredRevision |
| Callback cập nhật đảo thứ tự | Rev11 không ghi đè rev12 |
| Caffeine L1 ở JVM B không nhận event | Không stale vượt freshness SLO công bố |
| Writer crash sau DB commit | Outbox/replay hoặc cơ chế phục hồi nhất quán |
| Trùng event | Idempotent, không tăng generation tùy tiện |
| Hai tenant có cùng product ID | Không chia sẻ value/key sai tenant |
| Evict hot key giữa 200 request | Single-flight/rate limit giảm cache stampede |

Đừng chỉ assert rằng `evict` đã được gọi. Phải assert **giá trị trả về của API**, revision và trạng thái generation sau khi các thread hoàn tất, cùng tình huống nhiều JVM.

## 12. Đo ảnh hưởng vận hành

Một cơ chế guard có thể giảm stale nhưng tăng RTT tới Redis và số lần tải DB. Đánh giá dựa trên workload và mục tiêu bộ nhớ:

| Metric | Điều cần kiểm tra |
| --- | --- |
| `guarded_put_rejected_total` | Bao nhiêu loader bị từ chối vì epoch/revision đổi? |
| `cache_epoch_advanced_total` | Tần suất invalidation và duplicate event |
| `stale_read_over_slo_total` | Có trả dữ liệu cũ vượt cam kết không? |
| Hit/miss của Caffeine L1 và Redis L2 | Có đang giảm hiệu quả cache vì quá nhiều generation? |
| `db_reads_per_second` | Retry sau guard reject làm tải nguồn tăng bao nhiêu? |
| API p50/p95/p99 | Lợi ích latency có đủ bù chi phí metadata network? |
| `cache_load_duration_ms` | Loader chậm có tăng xác suất stale-fill không? |
| Redis script duration/errors | Guard có làm Redis nghẽn hoặc timeout? |
| Redis used memory, key count, heap/GC | Các generation cũ có chiếm quá nhiều dung lượng? |
| Commit → epoch visible lag | Sau commit, bao lâu reader không còn dùng generation cũ? |

Đo trong hai cấu hình: cache-aside + evict **không guard** và cache-aside + generation + guard, dùng cùng QPS, tỷ lệ write, hot key và TTL. Thử thêm nhiều JVM, Redis timeout, replica lag và một đợt quét key để xem eviction/dung lượng thay đổi thế nào.

Với metric, không dùng mỗi `productId` hoặc `eventId` làm label thường trực vì cardinality lớn. Dùng log/trace có giới hạn để tra một sự kiện cụ thể, tránh ghi token hoặc dữ liệu nhạy cảm.

## 13. Bài thực hành cuối

Xây một dịch vụ Spring Boot có:

~~~text
Product(id, tenantId, name, revision)
GET   /products/{id}
PATCH /products/{id}/name
~~~

Các bước:

1. **Viết cache-aside cơ bản** với Caffeine và Redis; đặt key theo tenant + product ID, TTL và giới hạn dung lượng phù hợp.
2. **Tái hiện stale-fill:** chặn loader ngay sau khi đọc rev10, cho writer commit rev11 và evict, rồi thả loader; xác nhận cache có thể sai khi chưa có guard.
3. **Thêm generation:** dùng epoch cho key logic, tạo data key theo generation, tăng epoch chỉ sau commit.
4. **Thêm atomic guarded put:** dùng Redis Lua hoặc cơ chế tương đương; loader cũ phải bị từ chối và retry có giới hạn.
5. **Đảm bảo snapshot đủ mới:** tạo case replica lag, so sánh `loadedRevision` với required revision hoặc đọc từ nguồn đủ mới.
6. **Thử nhiều instance:** đảm bảo Caffeine L1 không tiếp tục phục vụ generation cũ vượt hợp đồng, kể cả khi thông báo invalidation bị mất.
7. **Giám sát và báo cáo:** tỷ lệ stale-fill bị chặn, hit rate, API p95/p99, DB QPS, script latency, số key cũ và bộ nhớ.

### Câu hỏi tự đánh giá

- Vì sao `evict` sau commit không chặn được một loader đã đọc DB trước đó?
- `SET NX` có giúp nếu loader cũ ghi đầu tiên khi cache trống không?
- Tại sao cần atomic check-and-put thay vì kiểm tra epoch rồi `SET` rời rạc?
- Epoch cache khác revision của DB ở điểm nào?
- Nếu Redis epoch được reset về 0 trong khi loader giữ epoch 0, rủi ro gì xảy ra?
- Nếu epoch đã tăng nhưng DB replica còn rev cũ, vì sao chỉ kiểm tra epoch chưa đủ?
- Tại sao `@Cacheable(sync=true)` và lock trong một JVM không tự đồng bộ với JVM khác?
- Xóa Redis L2 có tự xóa Caffeine L1 đang giữ rev cũ không?
- Làm sao bảo đảm event invalidation không mất khi process crash ngay sau DB commit?
- Test dùng latch có kiểm chứng được hành vi hơn sleep ngẫu nhiên như thế nào?

**Kết luận:** Đối với stale-fill race, thứ tự evict đúng **chưa đủ**. Loader phải biết **thế hệ cache lúc bắt đầu**, và kết quả nạp chỉ được đưa vào cache hiện hành nếu qua **kiểm tra nguyên tử** ở nơi chia sẻ. Khi thêm revision của nguồn, invalidation sau commit, cơ chế chịu lỗi đa instance và các chỉ số vận hành, hệ thống DATA_CACHING có thể giảm độ trễ và tải nguồn mà vẫn kiểm soát tính đúng đắn, độ mới và dung lượng.
